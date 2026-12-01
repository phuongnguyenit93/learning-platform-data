# Bài thực hành: Thiết lập gom nhóm, khử trùng lặp và ức chế theo phụ thuộc

Trong bài lab này, bạn cấu hình Alertmanager để một đợt lỗi tạo ra số thông báo vừa đủ cho đội trực xử lý. Các cảnh báo cùng loại của nhiều instance được gom vào một nhóm; bản sao có cùng bộ nhãn được nhận diện là cùng một cảnh báo; triệu chứng ở dịch vụ phụ thuộc được ức chế khi đã có cảnh báo nguyên nhân gốc tương ứng.

Bài thực hành thuộc chương **Bài thực hành** của module `DEVOPS_ALERTING_STRATEGY`. Module tập trung thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Phần này đi sâu vào cách giảm nhiễu trong luồng thông báo bằng grouping, deduplication và inhibition.

## Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Phân biệt danh tính của một alert, nhóm thông báo và một lần gửi thông báo lặp lại.
- Chọn nhãn trong `group_by` để gom các instance có cùng ngữ cảnh xử lý mà vẫn giữ riêng các dịch vụ hoặc phụ thuộc khác nhau.
- Cấu hình `group_wait`, `group_interval` và `repeat_interval` theo độ trễ chấp nhận được của đội trực.
- Viết `inhibit_rules` theo quan hệ nguyên nhân - triệu chứng, với các nhãn khóa như `cluster`, `service` và `dependency`.
- Kiểm thử cả trường hợp phải gom/ức chế và trường hợp không được gom/ức chế.
- Giải thích vì sao alert bị ức chế vẫn có thể ở trạng thái firing.

## Bối cảnh lab

Một hệ thống thanh toán có dịch vụ `checkout` chạy trên hai instance và phụ thuộc vào cơ sở dữ liệu `orders-db`. Khi `orders-db` mất kết nối, Prometheus có thể phát hiện đồng thời:

1. `DependencyUnavailable`: cơ sở dữ liệu không sẵn sàng — đây là nguyên nhân gốc.
2. `ServiceDependencyFailure`: các yêu cầu từ `checkout` tới `orders-db` thất bại — đây là triệu chứng ở dịch vụ phụ thuộc.
3. `HighErrorRate` hoặc `HighLatency`: tỷ lệ lỗi hoặc độ trễ của `checkout` tăng — đây là tín hiệu tác động tới người dùng.

Nếu mỗi instance phát một thông báo riêng và mọi triệu chứng đều gọi đội trực, một sự cố cơ sở dữ liệu có thể tạo ra nhiều trang báo trùng lặp. Mục tiêu của lab là gửi thông báo nguyên nhân gốc tới đội phụ trách cơ sở dữ liệu, gom các instance cùng dịch vụ vào nhóm phù hợp và ức chế những triệu chứng đã được giải thích bởi nguyên nhân gốc.

Sơ đồ quan hệ cần dùng trong lab:

```mermaid
flowchart TD
    DB[orders-db unavailable] --> DEP[checkout dependency failures]
    DEP --> ERR[High error rate]
    DEP --> LAT[High latency]
    DB -. inhibits .-> DEP
    DOWN[checkout service down] -. inhibits .-> ERR
    DOWN -. inhibits .-> LAT
```

## 1. Chuẩn hóa nhãn trước khi cấu hình

Grouping và inhibition chỉ đáng tin cậy khi các alert dùng cùng quy ước nhãn. Trong lab, thống nhất các nhãn sau:

| Nhãn | Ý nghĩa | Yêu cầu |
|---|---|---|
| `cluster` | Cụm môi trường phát sinh sự cố | Bắt buộc trên mọi alert trong lab |
| `service` | Dịch vụ chịu ảnh hưởng | Bắt buộc trên alert cấp dịch vụ; alert phụ thuộc gốc có thể không có nhãn này |
| `dependency` | Thành phần mà dịch vụ phụ thuộc | Bắt buộc trên alert phụ thuộc và triệu chứng phụ thuộc |
| `team` | Đội nhận xử lý | Bắt buộc để định tuyến thông báo |
| `severity` | Mức độ nghiêm trọng | Dùng `critical` cho nguyên nhân gốc trong ví dụ, `warning` cho triệu chứng |
| `instance` | Instance hoặc pod phát hiện tín hiệu | Có thể khác nhau giữa các bản sao; không đưa vào `group_by` |

Giá trị của `dependency` phải là tên chuẩn giống nhau ở cả alert nguyên nhân và alert triệu chứng. Ví dụ, cả hai cùng ghi `dependency="orders-db"`; không dùng lúc `orders-db`, lúc `orders_db`.

Hai quy tắc cần nhớ:

- Alert có cùng toàn bộ bộ nhãn được Alertmanager xem là cùng một danh tính alert. Hai lần gửi cùng danh tính không tạo thành hai alert độc lập.
- Alert có bộ nhãn khác nhau vẫn có thể nằm trong cùng một notification group nếu các nhãn khác biệt không nằm trong `group_by`. Ví dụ, hai pod khác `instance` nhưng cùng `alertname`, `cluster`, `service`, `dependency`, `team` và `severity` sẽ được gom vào cùng nhóm.

Grouping không thay thế deduplication. Deduplication xử lý các bản sao của cùng danh tính alert; grouping gom nhiều alert có danh tính khác nhau vào một notification. Inhibition lại là quy tắc chặn thông báo của alert triệu chứng khi alert nguyên nhân đang firing và các nhãn khóa khớp nhau.

## 2. Chuẩn bị các alert mẫu

Trong Prometheus, tạo hoặc ánh xạ các quy tắc tương đương dưới đây. Các metric trong ví dụ là metric giả định của lab; khi áp dụng vào hệ thống thật, thay chúng bằng metric hoặc recording rule hiện có. Đảm bảo các chuỗi metric giữ lại nhãn `cluster`, `service` và `dependency` tương ứng.

```yaml
groups:
  - name: checkout-dependency
    rules:
      - alert: DependencyUnavailable
        expr: dependency_up{dependency="orders-db"} == 0
        for: 2m
        labels:
          severity: critical
          team: database
        annotations:
          summary: "Phụ thuộc {{ $labels.dependency }} không sẵn sàng"
          description: "Kiểm tra sức khỏe và kết nối tới {{ $labels.dependency }} trong cluster {{ $labels.cluster }}."

      - alert: ServiceDependencyFailure
        expr: service_dependency_error_ratio > 0.05
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "{{ $labels.service }} gặp lỗi khi gọi {{ $labels.dependency }}"
          description: "Tỷ lệ lỗi phụ thuộc vượt 5% trong 5 phút."

      - alert: ServiceDown
        expr: checkout_service_up == 0
        for: 1m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Dịch vụ checkout không sẵn sàng"
          description: "Kiểm tra các instance checkout trong cluster {{ $labels.cluster }}."

      - alert: HighErrorRate
        expr: service_http_error_ratio{service="checkout"} > 0.05
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "Tỷ lệ lỗi HTTP của {{ $labels.service }} tăng"
          description: "Tỷ lệ lỗi vượt 5% trong 5 phút."

      - alert: HighLatency
        expr: service_http_request_duration_seconds:p99{service="checkout"} > 1
        for: 5m
        labels:
          severity: warning
          team: payments
        annotations:
          summary: "Độ trễ p99 của {{ $labels.service }} tăng"
          description: "Độ trễ p99 vượt 1 giây trong 5 phút."
```

Các biểu thức trên nhằm minh họa luồng nhãn và quan hệ phụ thuộc. Nếu metric thực tế không có nhãn `service`, `cluster` hoặc `dependency`, hãy bổ sung nhãn ở metric/recording rule phù hợp trước khi kiểm thử inhibition. Đừng gán một giá trị cố định cho nhãn chỉ để làm cho quy tắc khớp nếu giá trị đó không phản ánh đúng đối tượng đang được đo.

## 3. Cấu hình grouping, định tuyến và inhibition

Tạo cấu hình Alertmanager mẫu sau. Thay URL webhook bằng endpoint nhận thông báo của môi trường lab. Có thể trỏ cả ba receiver tới cùng một webhook giả lập, miễn là webhook ghi lại tên receiver và payload để bạn quan sát kết quả.

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: platform-oncall
  group_by: ['alertname', 'cluster', 'service', 'dependency', 'team', 'severity']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: database-oncall
      matchers:
        - 'team="database"'
    - receiver: payments-oncall
      matchers:
        - 'team="payments"'

receivers:
  - name: platform-oncall
    webhook_configs:
      - url: 'http://alert-sink:8080/alerts'
        send_resolved: true
  - name: database-oncall
    webhook_configs:
      - url: 'http://alert-sink:8080/alerts'
        send_resolved: true
  - name: payments-oncall
    webhook_configs:
      - url: 'http://alert-sink:8080/alerts'
        send_resolved: true

inhibit_rules:
  - source_matchers:
      - 'alertname="DependencyUnavailable"'
      - 'severity="critical"'
    target_matchers:
      - 'alertname="ServiceDependencyFailure"'
      - 'severity="warning"'
    equal: ['cluster', 'dependency']

  - source_matchers:
      - 'alertname="ServiceDown"'
      - 'severity="critical"'
    target_matchers:
      - 'alertname=~"HighErrorRate|HighLatency"'
      - 'severity="warning"'
    equal: ['cluster', 'service']
```

### Vì sao chọn các giá trị này?

- `group_by` giữ riêng loại alert, cluster, dịch vụ, phụ thuộc, đội và severity. Nhãn `instance` bị bỏ khỏi khóa nhóm nên nhiều instance của cùng tín hiệu có thể xuất hiện trong một notification. Nếu đưa `instance` vào `group_by`, mỗi pod thường tạo một nhóm riêng và làm tăng số thông báo.
- `group_wait: 30s` cho các alert cùng nhóm một khoảng thời gian ngắn để đến trước lần gửi đầu tiên. Tăng giá trị này giúp gom tốt hơn khi tín hiệu đến lệch nhau, nhưng cũng làm chậm thông báo đầu tiên.
- `group_interval: 5m` là khoảng chờ trước khi gửi cập nhật cho một nhóm đã được thông báo. Giá trị này không phải thời gian chờ trước notification đầu tiên.
- `repeat_interval: 4h` giới hạn việc nhắc lại một nhóm vẫn firing nhưng không có thay đổi. Chọn khoảng lặp phù hợp với chính sách trực; Alertmanager có thể làm tròn thời gian lặp theo `group_interval`.
- Route theo `team` đưa nguyên nhân `DependencyUnavailable` tới `database-oncall` và các alert dịch vụ tới `payments-oncall`. Các route con kế thừa cấu hình grouping từ route cha.
- Quy tắc inhibition thứ nhất chỉ ức chế `ServiceDependencyFailure` khi `DependencyUnavailable` mức `critical` đang firing trong cùng `cluster` và cùng `dependency`.
- Quy tắc thứ hai ức chế `HighErrorRate` và `HighLatency` mức `warning` khi `ServiceDown` mức `critical` đang firing trong cùng `cluster` và `service`.

`equal` xác định các nhãn phải có cùng giá trị ở alert nguồn và alert đích. Trong Alertmanager, nếu một nhãn được liệt kê trong `equal` bị thiếu ở cả alert nguồn lẫn alert đích, hai alert vẫn có thể được xem là khớp ở nhãn đó. Vì vậy, hãy bắt buộc `cluster` và `dependency`/`service` có giá trị thực trên các alert liên quan; không để nhãn khóa rỗng hoặc thiếu.

Inhibition chỉ chặn notification của alert đích. Nó không xóa alert, không làm alert hết firing và không dừng việc Prometheus đánh giá rule. Alert đích vẫn có thể xuất hiện trong giao diện hoặc API của Alertmanager để phục vụ điều tra.

## 4. Kiểm tra cú pháp trước khi nạp cấu hình

Chạy lệnh từ thư mục chứa các file cấu hình:

```bash
amtool check-config alertmanager.yml
promtool check rules alert-rules.yml
```

Chỉ nạp cấu hình khi cả hai lệnh báo hợp lệ. Nếu lab dùng phiên bản Alertmanager khác môi trường đích, hãy xác nhận phiên bản đó hỗ trợ cú pháp `source_matchers` và `target_matchers` đang dùng. Khi kiểm tra lỗi YAML, chú ý thụt lề của `routes`, `receivers` và từng phần tử trong `inhibit_rules`.

## 5. Kiểm thử grouping và deduplication

Giả sử Alertmanager đang nghe tại `http://localhost:9093` và `amtool` đã được cấu hình trong PATH.

### 5.1 Gửi cùng một alert hai lần

Gửi cùng bộ nhãn hai lần:

```bash
amtool alert add --alertmanager.url=http://localhost:9093 alertname=HighErrorRate cluster=prod-a service=checkout dependency=orders-db team=payments severity=warning instance=checkout-1
amtool alert add --alertmanager.url=http://localhost:9093 alertname=HighErrorRate cluster=prod-a service=checkout dependency=orders-db team=payments severity=warning instance=checkout-1
```

Hai lần gửi có cùng toàn bộ nhãn nên đại diện cho cùng một alert. Kết quả mong đợi là Alertmanager chỉ duy trì một alert với danh tính đó; không có hai bản ghi độc lập chỉ vì lệnh được gửi hai lần.

### 5.2 Gửi alert từ instance thứ hai

Gửi thêm alert có cùng ngữ cảnh nhưng khác `instance`:

```bash
amtool alert add --alertmanager.url=http://localhost:9093 alertname=HighErrorRate cluster=prod-a service=checkout dependency=orders-db team=payments severity=warning instance=checkout-2
```

Lần này có hai alert riêng vì nhãn `instance` khác nhau. Tuy nhiên, `instance` không nằm trong `group_by`, nên sau `group_wait` bạn kỳ vọng một notification group chứa hai alert của `checkout`. Kiểm tra danh sách alert bằng:

```bash
amtool alert query --alertmanager.url=http://localhost:9093
```

Quan sát payload ở webhook nhận thông báo để xác nhận một nhóm có hai alert. Nếu thấy hai notification tách biệt, kiểm tra route có ghi đè `group_by` hay không và xác nhận các nhãn trong khóa nhóm thực sự giống nhau.

### 5.3 Đổi dịch vụ để kiểm tra ranh giới nhóm

Gửi một alert tương tự nhưng dùng `service=catalog`. Alert này phải tạo nhóm khác vì `service` là một phần của `group_by`. Làm tương tự với `cluster=prod-b`; alert ở cluster khác cũng phải tách nhóm. Việc tách nhóm giúp đội trực biết rõ phạm vi ảnh hưởng và tránh gộp các sự cố độc lập vào một thông báo.

## 6. Kiểm thử inhibition theo phụ thuộc

### 6.1 Xác nhận nguyên nhân gốc ức chế triệu chứng

Gửi alert triệu chứng trước, sau đó gửi alert nguyên nhân gốc:

```bash
amtool alert add --alertmanager.url=http://localhost:9093 alertname=ServiceDependencyFailure cluster=prod-a service=checkout dependency=orders-db team=payments severity=warning instance=checkout-1
amtool alert add --alertmanager.url=http://localhost:9093 alertname=DependencyUnavailable cluster=prod-a dependency=orders-db team=database severity=critical instance=orders-db-1
```

Kết quả mong đợi:

- `DependencyUnavailable` được gửi tới receiver `database-oncall`.
- `ServiceDependencyFailure` vẫn hiện là firing nhưng không phát notification riêng trong thời gian alert nguồn còn firing và nhãn khóa khớp.
- Một alert `ServiceDependencyFailure` ở `cluster=prod-b` không bị ức chế bởi alert nguồn ở `cluster=prod-a`, kể cả khi cùng `dependency=orders-db`.

Thử lại với `dependency=inventory-db` ở alert đích. Alert đó cũng không bị ức chế bởi nguồn `orders-db`, vì giá trị `dependency` không khớp.

### 6.2 Xác nhận dịch vụ ngừng hoạt động ức chế triệu chứng

Gửi một alert `HighErrorRate` cho `checkout`, rồi gửi `ServiceDown` cùng cluster và service:

```bash
amtool alert add --alertmanager.url=http://localhost:9093 alertname=HighErrorRate cluster=prod-a service=checkout team=payments severity=warning instance=checkout-1
amtool alert add --alertmanager.url=http://localhost:9093 alertname=ServiceDown cluster=prod-a service=checkout team=payments severity=critical instance=checkout-1
```

`ServiceDown` phải được thông báo tới `payments-oncall`; `HighErrorRate` bị ức chế trong khi nguồn còn firing. Nếu đổi `service` của alert đích thành `catalog`, alert đó không được ức chế. Quy tắc tương tự áp dụng cho `HighLatency`.

### 6.3 Kiểm tra trường hợp nguồn không còn firing

Khi `DependencyUnavailable` được resolve, inhibition tương ứng không còn hiệu lực. Nếu `ServiceDependencyFailure` vẫn firing, Alertmanager có thể gửi notification theo trạng thái nhóm và lịch cập nhật của nhóm. Xác nhận điều này trong môi trường lab bằng cách resolve alert nguồn qua luồng dữ liệu hoặc API đang dùng, sau đó quan sát notification tiếp theo. Không kết luận rằng triệu chứng đã được khắc phục chỉ vì notification của nó từng bị ức chế.

## 7. Bảng kết quả mong đợi

| Tình huống | Kết quả mong đợi | Lý do |
|---|---|---|
| Cùng bộ nhãn được gửi hai lần | Một alert identity | Deduplication nhận diện cùng alert |
| Hai instance khác nhau, cùng các nhãn trong `group_by` | Một notification group, chứa hai alert | `instance` không nằm trong khóa nhóm |
| Khác `service` hoặc `cluster` | Nhóm riêng | Nhãn khác nhau trong `group_by` |
| `DependencyUnavailable` và `ServiceDependencyFailure` cùng `cluster`, `dependency` | Triệu chứng bị ức chế | Khớp inhibition rule thứ nhất |
| Khác `cluster` hoặc `dependency` | Không bị ức chế | Nhãn khóa không khớp |
| `ServiceDown` và alert triệu chứng cùng `cluster`, `service` | `HighErrorRate`/`HighLatency` bị ức chế | Khớp inhibition rule thứ hai |
| Alert nguồn được resolve, alert đích vẫn firing | Alert đích có thể được thông báo lại | Điều kiện inhibition không còn đúng |

## 8. Xử lý các lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
|---|---|---|
| Mỗi pod vẫn tạo một notification | `instance`, `pod` hoặc `container` còn nằm trong `group_by`; route con ghi đè grouping | Bỏ nhãn định danh instance khỏi khóa nhóm nếu mục tiêu là gom theo dịch vụ; kiểm tra cấu hình route thực tế |
| Alert của hai dịch vụ bị gom chung | Thiếu nhãn `service` hoặc không đưa `service` vào `group_by` | Chuẩn hóa nhãn `service` và thêm vào khóa nhóm |
| Inhibition không hoạt động | Alert nguồn không firing; tên alert/matcher sai; nhãn `cluster`, `dependency` hoặc `service` không giống nhau | Kiểm tra alert đang hoạt động và so sánh chính xác các nhãn ở nguồn/đích |
| Alert không liên quan bị ức chế | Nhãn trong `equal` thiếu ở cả hai phía hoặc khóa quá rộng | Bắt buộc nhãn khóa có giá trị; thêm đúng nhãn thể hiện ranh giới phụ thuộc |
| Nguyên nhân gốc cũng bị ức chế | Viết matcher nguồn/đích quá rộng hoặc tạo quy tắc inhibition ngược chiều | Chỉ định danh alert nguyên nhân cụ thể ở `source_matchers`, triệu chứng ở `target_matchers` |
| Notification đầu tiên đến chậm | `group_wait` quá dài hoặc alert phải chờ đủ thời gian `for` ở Prometheus | Đo riêng thời gian `for` và `group_wait`; giảm có chủ đích nếu ảnh hưởng người dùng cần được báo sớm |
| Notification lặp lại quá nhiều | `repeat_interval` quá ngắn hoặc alert liên tục thay đổi trạng thái/nhãn | Điều chỉnh lịch nhắc và ổn định nhãn; không dùng repeat interval để che một alert chập chờn |

## 9. Tiêu chí hoàn thành

Lab đạt yêu cầu khi bạn chứng minh được tất cả điểm sau:

- [ ] Cấu hình vượt qua `amtool check-config` và rule vượt qua `promtool check rules`.
- [ ] Hai lần gửi cùng bộ nhãn không tạo hai alert identity.
- [ ] Hai instance khác nhau được gom thành một notification group theo `alertname`, `cluster`, `service`, `dependency`, `team` và `severity`.
- [ ] Khác cluster hoặc service tạo nhóm độc lập.
- [ ] `DependencyUnavailable` chỉ ức chế triệu chứng có cùng cluster và dependency.
- [ ] `ServiceDown` chỉ ức chế tín hiệu lỗi/độ trễ của cùng cluster và service.
- [ ] Alert bị ức chế vẫn được quan sát ở trạng thái firing; khi nguồn được resolve, triệu chứng còn firing có thể được thông báo lại.
- [ ] Bạn giải thích được trade-off giữa giảm số notification, độ trễ thông báo đầu tiên và khả năng nhìn thấy từng instance.

## 10. Câu hỏi tự đánh giá

1. Nếu thêm `instance` vào `group_by`, số notification thay đổi thế nào khi một dịch vụ có 20 pod?
2. Vì sao hai alert khác `instance` không phải là duplicate, dù chúng có thể nằm trong cùng một notification group?
3. Vì sao `equal: ['cluster', 'dependency']` an toàn hơn chỉ dùng `equal: ['cluster']` trong tình huống có nhiều phụ thuộc?
4. Điều gì có thể xảy ra nếu cả alert nguồn và alert đích đều thiếu nhãn `dependency` được khai báo trong `equal`?
5. Khi nào nên giữ lại notification của `HighErrorRate` dù `DependencyUnavailable` đang firing, ví dụ khi triệu chứng cho thấy mức ảnh hưởng người dùng vượt ngưỡng nghiêm trọng hơn?

Khi áp dụng vào hệ thống thật, hãy chọn khóa nhóm theo đơn vị mà một người trực có thể xử lý cùng lúc, và chỉ tạo inhibition khi có quan hệ nguyên nhân - triệu chứng đủ chắc chắn. Mọi quy tắc ức chế cần có kiểm thử âm để chứng minh rằng sự cố ở cluster, dịch vụ hoặc phụ thuộc khác vẫn được thông báo.
