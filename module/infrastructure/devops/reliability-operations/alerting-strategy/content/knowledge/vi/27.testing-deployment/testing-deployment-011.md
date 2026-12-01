# Xác minh khả năng kết thúc cảnh báo sau khi lỗi được khắc phục

Một cảnh báo firing đúng lúc chỉ chứng minh được nửa vòng đời. Khi lỗi đã được khắc phục, hệ thống còn phải nhận ra điều kiện đã phục hồi, chuyển alert về trạng thái bình thường, gửi thông báo resolved nếu kênh hỗ trợ và đóng incident tương ứng. Nếu chỉ kiểm thử lúc cảnh báo bắt đầu, đội vận hành có thể nhận page nhưng không biết khi nào an toàn để kết thúc xử lý; incident có thể treo mãi hoặc đóng quá sớm trong khi lỗi vẫn còn.

Bài học này thuộc chương **Kiểm thử và triển khai** của module `DEVOPS_ALERTING_STRATEGY` — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là kiểm thử toàn bộ vòng đời từ lúc điều kiện vi phạm, qua pending và firing, tới recovery, resolved notification và xác nhận incident đã đóng đúng cách.

Sau bài học, bạn có thể:

- Phân biệt trạng thái của alert rule với trạng thái notification và incident.
- Kiểm tra điều kiện phục hồi có thực sự đúng khi lỗi được khắc phục.
- Dùng `for` và `keep_firing_for` để giảm dao động nhưng không che giấu sự cố kéo dài.
- Phát hiện trường hợp mất metric hoặc No Data bị hiểu nhầm là dịch vụ khỏe.
- Kiểm thử resolved notification và việc đóng incident ở contact point/receiver.
- Xây dựng test case cho cả đường firing lẫn recovery trước khi triển khai.

## 1. Kiểm thử đủ cả vòng đời cảnh báo

Vòng đời cơ bản của một alert có thể được mô tả như sau:

```mermaid
stateDiagram-v2
  [*] --> Normal
  Normal --> Pending: Điều kiện bắt đầu đúng
  Pending --> Normal: Điều kiện hết trước thời gian for
  Pending --> Firing: Điều kiện duy trì đủ for
  Firing --> Recovering: Điều kiện bắt đầu phục hồi
  Recovering --> Firing: Điều kiện lỗi xuất hiện lại
  Recovering --> Normal: Hết thời gian giữ firing
  Firing --> Normal: Phục hồi ngay nếu không cấu hình giữ firing
  Normal --> [*]
```

Tên trạng thái hiển thị có thể khác giữa Prometheus, Grafana-managed alert rules và các phiên bản Grafana. Trong Prometheus, trạng thái thường được mô tả là inactive, pending và firing; Grafana có thể hiển thị thêm trạng thái recovering khi cấu hình thời gian giữ firing. Hãy kiểm tra state model của phiên bản đang triển khai. Điều cần xác minh là các chuyển đổi và hành vi thực tế, không phụ thuộc vào một nhãn giao diện duy nhất.

Một kiểm thử đầy đủ cần trả lời được các câu hỏi:

1. Điều kiện nào làm alert bắt đầu pending?
2. Điều kiện có duy trì đủ thời gian `for` để chuyển sang firing không?
3. Khi metric trở lại bình thường, alert có bắt đầu phục hồi không?
4. Alert còn giữ firing trong bao lâu theo cấu hình recovery?
5. Nếu lỗi xuất hiện lại trong thời gian recovery, alert có tiếp tục firing mà không tạo một vòng incident mới ngoài ý muốn không?
6. Khi alert thực sự resolved, contact point có gửi thông báo resolved không?
7. Hệ thống incident có nhận được sự kiện kết thúc đúng incident đã mở không?

Không đồng nhất ba việc sau:

| Việc | Ý nghĩa | Cách xác minh |
|---|---|---|
| Alert resolved | Điều kiện của alert không còn đúng và trạng thái trở về bình thường | Alert instances, state history, Prometheus `ALERTS` |
| Resolved notification | Hệ thống gửi thông báo rằng alert đã kết thúc | Notification log, integration test, receiver test |
| Incident closed | Nền tảng quản lý sự cố đóng incident đã mở | Incident timeline, trạng thái incident và dedup key |

Một alert có thể resolved nhưng không có thông báo resolved nếu integration tắt gửi thông báo kết thúc. Ngược lại, một thông báo đã được gửi tới webhook chưa chứng minh incident ở hệ thống đích đã đóng.

## 2. Xác định điều kiện phục hồi

Điều kiện firing phải mô tả lỗi có ý nghĩa; điều kiện hết lỗi phải phản ánh dịch vụ thực sự trở lại trạng thái chấp nhận được. Với một metric tỷ lệ lỗi, rule đơn giản có thể là:

```promql
api_error_ratio{service="checkout"} > 0.05
```

Khi tỷ lệ giảm xuống bằng hoặc thấp hơn 5%, biểu thức không còn trả về alert instance đó. Nhưng trước khi xem đây là phục hồi, hãy xác nhận metric được tính từ đúng mẫu số, có đủ traffic và phản ánh kết quả người dùng. Nếu request count về 0 hoặc metric biến mất, tỷ lệ có thể không còn tồn tại dù dịch vụ không hề khỏe.

Một điều kiện phục hồi tốt thường có các đặc điểm:

- Được xây dựng từ cùng SLI và cùng phạm vi service/route với điều kiện firing.
- Có đủ traffic hoặc tín hiệu synthetic để kết luận có thể phục vụ.
- Dữ liệu mới, không phải một giá trị cũ bị giữ lại hoặc cache sai.
- Được quan sát liên tục qua thời gian phục hồi đã chọn.
- Không bị làm sạch giả tạo bởi việc exporter, collector hoặc datasource ngừng gửi dữ liệu.

### Đừng coi mất metric là phục hồi

Nếu query không còn trả về series, Prometheus có thể không còn tạo alert instance từ biểu thức đó. Điều này có thể làm alert biến mất, dù nguyên nhân là mất telemetry. Với Grafana-managed rules, hành vi khi query trả về No Data hoặc lỗi thực thi còn phụ thuộc cấu hình xử lý No Data/Error của rule.

Vì vậy:

- Không chọn hành vi No Data là Normal một cách mặc định cho alert quan trọng.
- Cân nhắc Keep Last State hoặc trạng thái No Data/Alerting theo semantics và phiên bản Grafana; cấu hình này cần được kiểm thử.
- Có alert riêng cho datasource, scrape target, exporter và độ mới của metric.
- Với metric có thể biến mất, dùng phép kiểm tra vắng mặt như `absent()` hoặc `absent_over_time()` khi phù hợp.
- Kiểm tra `up`, heartbeat và synthetic probe để phân biệt dịch vụ khỏe với hệ thống giám sát mất dữ liệu.

Ví dụ phát hiện metric tỷ lệ lỗi không còn xuất hiện:

```promql
absent_over_time(
  api_error_ratio{service="checkout"}[5m]
)
```

Đây là tín hiệu telemetry bị thiếu, không phải bằng chứng dịch vụ đã phục hồi. Định tuyến nó tới owner của pipeline metric hoặc đội nền tảng để điều tra riêng.

## 3. Dùng `for` và `keep_firing_for` đúng mục đích

Hai khoảng thời gian thường bị nhầm:

- **`for`:** điều kiện phải liên tục đúng trong khoảng thời gian này trước khi alert chuyển từ pending sang firing. Nó lọc những đợt tăng ngắn.
- **`keep_firing_for`:** sau khi điều kiện không còn đúng, alert tiếp tục ở trạng thái firing trong khoảng thời gian này trước khi resolved. Nó giảm việc đóng/mở liên tục khi metric chập chờn hoặc dữ liệu tạm thời bị thiếu.

Ví dụ rule Prometheus:

```yaml
groups:
  - name: checkout-health
    rules:
      - alert: ApiErrorRatioHigh
        expr: api_error_ratio{service="checkout"} > 0.05
        for: 2m
        keep_firing_for: 3m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
          description: "Tỷ lệ lỗi lớn hơn 5% trong thời gian đánh giá."
```

Trong ví dụ, điều kiện phải duy trì 2 phút trước khi firing. Khi tỷ lệ lỗi trở về ngưỡng bình thường, alert giữ firing thêm tối đa 3 phút rồi mới resolved nếu điều kiện không tái xuất hiện. `for` và `keep_firing_for` là hai giai đoạn khác nhau; không cộng chúng thành một ngưỡng phát hiện duy nhất.

`keep_firing_for` không chứng minh dịch vụ đã khỏe trong suốt thời gian đó; nó chỉ trì hoãn kết thúc alert. Nó cũng không thay thế kiểm tra SLI hoặc synthetic transaction. Với một số loại lỗi, cần resolved ngay sau khi khôi phục vì downstream cần biết dịch vụ đã sẵn sàng; với lỗi dễ dao động, thời gian giữ firing có thể giúp tránh thông báo đóng/mở liên tục. Chọn theo tác động và thử bằng dữ liệu thực tế.

Khả năng hỗ trợ và cách cấu hình `keep_firing_for` phụ thuộc phiên bản Prometheus hoặc Grafana. Kiểm tra phiên bản rule evaluator trước khi dùng. Grafana-managed rules có thể cung cấp trường Keep firing for trong giao diện hoặc provisioning; không giả định cú pháp YAML của Prometheus áp dụng nguyên xi cho mọi định dạng rule Grafana.

### Phân biệt thời gian phục hồi với thời gian gửi thông báo

`group_wait`, `group_interval` và `repeat_interval` thuộc Notification policy/Alertmanager. Chúng điều khiển lúc gửi notification và nhắc lại, không thay đổi thời điểm alert rule chuyển sang firing hoặc resolved.

Ví dụ:

- `for: 2m`: điều kiện lỗi phải tồn tại 2 phút mới firing.
- `keep_firing_for: 3m`: sau khi điều kiện hết, giữ firing thêm tối đa 3 phút.
- `group_wait: 30s`: chờ gom alert trước notification đầu tiên.
- `group_interval: 5m`: thời gian tối thiểu giữa các notification cập nhật trong group.
- `repeat_interval: 4h`: khoảng nhắc lại khi group vẫn còn alert chưa resolved.

Không kéo dài `group_interval` để thay thế recovery hold. Một rule có thể đã resolved nhưng notification kết thúc được gửi theo nhịp xử lý group; cần kiểm tra thời gian thực tế tới receiver.

## 4. Kiểm thử bằng dữ liệu có cả lỗi và phục hồi

Một test chỉ có dữ liệu lỗi tăng mãi sẽ không chứng minh alert có thể kết thúc. Bộ dữ liệu phải đi qua ít nhất ba giai đoạn: bình thường, lỗi vượt ngưỡng đủ lâu để firing, rồi phục hồi và duy trì bình thường đủ lâu để resolved.

Ví dụ rule và test Prometheus:

```yaml
# rules.yml
groups:
  - name: checkout-health
    rules:
      - alert: ApiErrorRatioHigh
        expr: api_error_ratio{service="checkout"} > 0.05
        for: 2m
        keep_firing_for: 3m
        labels:
          severity: page
          team: payments
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
```

```yaml
# rules_test.yml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: alert fires and resolves after recovery hold
    interval: 1m
    input_series:
      - series: 'api_error_ratio{service="checkout"}'
        values: '0 0.08 0.08 0.08 0.01 0.01 0.01 0.01 0.01'

    alert_rule_test:
      - eval_time: 0m
        alertname: ApiErrorRatioHigh
        exp_alerts: []

      - eval_time: 3m
        alertname: ApiErrorRatioHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: page
              team: payments
            exp_annotations:
              summary: "Tỷ lệ lỗi checkout vượt ngưỡng"

      - eval_time: 6m
        alertname: ApiErrorRatioHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: page
              team: payments
            exp_annotations:
              summary: "Tỷ lệ lỗi checkout vượt ngưỡng"

      - eval_time: 8m
        alertname: ApiErrorRatioHigh
        exp_alerts: []
```

Chuỗi mẫu thể hiện: phút 0 bình thường; phút 1 tới 3 tỷ lệ lỗi vượt ngưỡng; từ phút 4 tỷ lệ trở lại 1%. Ở phút 3, alert đã đủ `for: 2m` và phải firing. Ở phút 6, alert vẫn nằm trong `keep_firing_for: 3m`; tới phút 8, alert phải resolved. Các mốc được chọn để tránh kiểm tra đúng ranh giới thời gian có thể khác nhau giữa cách đánh giá rule và lịch evaluation.

Chạy kiểm tra bằng:

```bash
promtool check rules rules.yml
promtool test rules rules_test.yml
```

Ví dụ cần được chạy bằng phiên bản `promtool` tương thích với Prometheus đang triển khai. Nếu phiên bản chưa hỗ trợ `keep_firing_for`, test sẽ báo lỗi parse; không bỏ qua lỗi đó mà hãy xác định cách triển khai recovery phù hợp với phiên bản hoặc nâng cấp có kiểm soát.

## 5. Bổ sung các trường hợp recovery quan trọng

Một test case đơn lẻ không đủ bao phủ hành vi khi metric dao động hoặc telemetry biến mất. Nên có các trường hợp sau:

| Kịch bản | Diễn biến dữ liệu | Kết quả mong đợi |
|---|---|---|
| Lỗi ngắn hơn `for` | Vượt ngưỡng rồi phục hồi trước khi hết pending period | Không firing, không gửi page |
| Lỗi kéo dài | Vượt ngưỡng liên tục đủ `for` | Firing đúng một alert instance |
| Phục hồi ổn định | Điều kiện hết và duy trì hết quá `keep_firing_for` | Alert resolved |
| Dao động trong recovery | Điều kiện hết rồi xuất hiện lại trước khi hết thời gian giữ firing | Alert tiếp tục firing; không gửi resolved rồi mở lại ngoài ý muốn |
| Metric biến mất | Series bị stale hoặc query trả No Data | Không được coi là dịch vụ khỏe; telemetry alert hoặc No Data policy xử lý |
| Metric trở lại nhưng lỗi còn | Series xuất hiện lại với giá trị vẫn vượt ngưỡng | Alert tiếp tục hoặc chuyển firing theo state model đã cấu hình |
| Một route phục hồi, route khác còn lỗi | Một alert instance bình thường, instance khác vẫn firing | Chỉ instance phục hồi được resolved |
| Label thay đổi | `service`, `region` hoặc label định tuyến thay đổi giữa hai lần đánh giá | Phát hiện instance cũ resolved và instance mới tạo; không nhầm là cùng alert đã phục hồi |
| Datasource lỗi | Query lỗi thực thi hoặc timeout | Trạng thái Error được xử lý riêng, không giả định Normal |
| Triển khai rollback | Phiên bản rule mới bị rollback sau khi phát hiện lỗi | Rule cũ hoạt động và state transition đúng |

### Kiểm tra cùng một alert instance

Grafana/Prometheus xác định alert instance dựa trên alert name và tập label. Nếu label thay đổi, hệ thống có thể coi đó là instance cũ kết thúc và instance mới bắt đầu. Ví dụ, thêm `pod` hoặc `build_id` vào labels có thể tạo ra nhiều instance mới khi workload rollout. Trong kiểm thử recovery, giữ tập label ổn định để xác nhận đúng instance chuyển từ firing sang resolved.

Nếu label cần thay đổi theo môi trường hoặc vùng, hãy giữ chúng ổn định trong suốt một vòng đời alert. Tránh dùng timestamp, request ID hoặc giá trị thay đổi liên tục làm label định tuyến.

## 6. Xác minh resolved notification tại Contact point

Rule resolved không tự động đảm bảo người nhận sẽ nhận được thông báo kết thúc. Tùy loại integration, Grafana Contact point có tùy chọn tắt thông báo resolved; Alertmanager receiver có cấu hình `send_resolved`. Cần xác minh tùy chọn này cho từng integration đang sử dụng.

Ví dụ với Alertmanager webhook receiver:

```yaml
receivers:
  - name: payments-oncall
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/payments-webhook-url
        send_resolved: true
```

Với Grafana-managed Contact point, kiểm tra tùy chọn gửi resolved message của integration trong phiên bản đang dùng. Nếu integration không hỗ trợ resolved notification, cần ghi rõ hành vi đó và xác định cách đóng incident ở hệ thống đích.

Khi test, hãy kiểm tra cả payload firing và resolved:

- Cả hai payload có cùng alert identity hoặc dedup key phù hợp.
- Resolved payload có trạng thái kết thúc và timestamp chính xác.
- `service`, `team`, `environment`, `severity` và các label định tuyến vẫn nhất quán.
- Summary/description không tiếp tục khẳng định sự cố đang diễn ra sau khi đã phục hồi.
- Receiver thực sự nhận được thông báo resolved, không chỉ nhận notification firing.

Một số notification policy gom nhiều alert vào cùng group. Khi một alert instance resolved nhưng các alert khác vẫn firing, notification có thể là bản cập nhật group chứa cả trạng thái đang hoạt động và đã kết thúc. Chỉ khi toàn bộ alert trong group kết thúc, hệ thống mới có thể gửi thông báo group resolved theo cấu hình integration. Hãy test cả trường hợp một instance resolved và trường hợp toàn group resolved.

## 7. Xác minh incident được đóng đúng cách

Incident platform thường liên kết sự kiện firing và resolved bằng alert fingerprint, dedup key hoặc incident key. Nếu hai sự kiện không dùng cùng định danh, hệ thống có thể mở incident mới thay vì cập nhật incident cũ; incident ban đầu sẽ bị treo.

Hãy xác nhận:

1. Notification firing tạo đúng một incident hoặc cập nhật incident hiện có theo quy tắc dedup.
2. Resolved notification mang cùng dedup key hoặc identity mà integration yêu cầu.
3. Incident được chuyển sang trạng thái resolved/closed theo cấu hình của nền tảng đích.
4. Ack (xác nhận đã nhận) không bị nhầm với resolved (đã hết lỗi).
5. Nếu alert firing trở lại trong thời gian recovery, incident được tiếp tục hoặc mở lại theo chính sách đã định.
6. Timeline ghi nhận cả thời điểm bắt đầu, acknowledge, recovery và đóng incident.

Không đóng incident chỉ vì người trực đã acknowledge. Acknowledge chỉ xác nhận có người tiếp nhận; lỗi có thể vẫn tồn tại. Cũng không dùng thao tác resolve thủ công làm bằng chứng cho khả năng tự phục hồi của rule. Nếu có quy trình đóng thủ công, hãy kiểm thử riêng và giữ lại nguồn sự thật của trạng thái kỹ thuật.

## 8. Kiểm thử trong Grafana trước khi triển khai

Với Grafana-managed alert rules, hãy dùng Preview/Run queries để kiểm tra kết quả truy vấn và điều kiện alert với dữ liệu mẫu. Sau đó kiểm tra state history hoặc Alert instances để xác nhận các bước pending, firing, recovering và normal theo phiên bản.

Một quy trình kiểm thử trong môi trường staging:

1. Tạo alert rule tương đương production nhưng trỏ tới datasource và receiver thử nghiệm.
2. Cung cấp dữ liệu bình thường và xác nhận trạng thái Normal.
3. Đưa metric vượt ngưỡng; xác nhận Pending và sau đủ pending period chuyển Alerting/Firing.
4. Khôi phục metric; xác nhận thời gian giữ firing và thời điểm chuyển Normal/Resolved.
5. Cho metric dao động trở lại ngưỡng lỗi trong recovery period; xác nhận alert không phát resolved sớm.
6. Làm datasource mất dữ liệu có kiểm soát; xác nhận No Data/Error được xử lý riêng.
7. Kiểm tra notification log và receiver test để xác nhận firing và resolved đều được gửi.
8. Xác nhận incident đích được đóng và không tạo incident trùng.

Grafana có thể cung cấp Test rule, Preview, state history, notification history hoặc các màn hình tương đương tùy phiên bản và loại rule. Nếu giao diện không mô phỏng được toàn bộ thời gian hoặc trạng thái, dùng dữ liệu test có timestamp, Prometheus rule unit tests và integration test với receiver giả lập.

Không dùng contact point production để thử thông báo resolved giả. Hãy dùng kênh thử nghiệm có thể kiểm soát, nhưng giữ cùng cấu trúc label, policy và integration behavior với production để kết quả có ý nghĩa.

## 9. Kiểm thử đường notification end-to-end

Kiểm thử rule chỉ xác nhận alert state. Kiểm thử contact point chỉ xác nhận integration có thể gửi. Để chứng minh vòng đời hoạt động, cần nối các bước thành một kịch bản:

```mermaid
sequenceDiagram
  participant M as Metric / Datasource
  participant R as Rule evaluator
  participant P as Notification policy
  participant C as Contact point
  participant I as Incident platform
  M->>R: Metric vượt ngưỡng
  R->>R: Pending rồi Firing
  R->>P: Alert firing + labels
  P->>C: Chọn receiver
  C->>I: Trigger incident
  M->>R: Metric phục hồi ổn định
  R->>R: Recovery hold rồi Resolved
  R->>P: Resolved notification
  P->>C: Gửi cập nhật kết thúc
  C->>I: Resolve cùng incident
```

Trong test integration, receiver giả lập nên ghi lại payload, thời gian nhận, trạng thái và dedup key. Test cần chứng minh:

- Có một sự kiện firing tới đúng receiver.
- Không gửi resolved trước khi recovery hold kết thúc.
- Có một sự kiện resolved sau khi điều kiện phục hồi ổn định.
- Sự kiện resolved cập nhật đúng incident đã mở.
- Nếu lỗi tái diễn, hành vi reopen/retrigger đúng chính sách.
- Nếu receiver tạm thời không khả dụng, retry hoặc cảnh báo delivery failure hoạt động theo thiết kế.

Nếu notification provider xử lý bất đồng bộ, hãy chờ theo điều kiện sự kiện thay vì dùng một khoảng sleep cố định trong test. Đặt timeout tối đa rõ ràng và lưu log khi test hết hạn.

## 10. Triển khai thay đổi recovery an toàn

Thay đổi `for`, `keep_firing_for`, No Data behavior hoặc resolved notification có thể ảnh hưởng trực tiếp thời gian đội trực nhận và đóng incident. Trước khi triển khai production:

1. Ghi rõ mục tiêu thay đổi: giảm flapping, giảm thời gian page hay tránh resolve sai.
2. Kiểm thử dữ liệu lịch sử hoặc replay để so sánh thời điểm firing và resolved trước/sau.
3. Chạy unit test cho cả điều kiện firing, phục hồi, dao động và mất telemetry.
4. Kiểm tra contact point có gửi resolved và incident provider có xử lý đúng dedup key.
5. Triển khai staging với receiver thử nghiệm, theo dõi ít nhất một vòng đời đầy đủ.
6. Triển khai production theo đợt nếu có thể, quan sát thời gian từ metric phục hồi tới alert resolved và incident closed.
7. Nếu alert resolve quá sớm hoặc treo quá lâu, rollback về rule/configuration đã biết tốt và ghi nhận dữ liệu cần điều chỉnh.

Theo dõi các chỉ số vận hành sau triển khai như số alert mở lại trong thời gian ngắn, thời gian từ recovery tới resolved, tỷ lệ resolved notification thất bại, incident không đóng dù alert đã resolved và alert bị resolve do mất dữ liệu. Những tín hiệu này cho biết recovery policy có phù hợp với thực tế hay không.

## 11. Các lỗi kiểm thử thường gặp

- **Chỉ test firing:** không phát hiện alert bị treo hoặc không gửi resolved. Luôn có giai đoạn phục hồi trong test.
- **Coi query rỗng là khỏe:** mất metric có thể làm alert biến mất. Tạo kiểm tra No Data và telemetry riêng.
- **Nhầm `for` với recovery hold:** `for` trì hoãn firing; `keep_firing_for` trì hoãn resolved. Kiểm thử hai giai đoạn độc lập.
- **Dùng `group_wait` để kéo dài firing:** group wait chỉ ảnh hưởng notification đầu tiên, không thay đổi state của rule.
- **Không gửi resolved từ integration:** alert state bình thường nhưng incident vẫn mở. Bật và test resolved message.
- **Dedup key thay đổi giữa firing và resolved:** incident cũ không được đóng. Giữ identity ổn định.
- **Label thay đổi khi rollout:** instance cũ kết thúc và instance mới xuất hiện, dễ bị hiểu nhầm là một alert đã hồi phục. Kiểm tra fingerprint và tập label.
- **Đóng incident khi mới acknowledge:** xác nhận tiếp nhận không có nghĩa lỗi đã hết. Chỉ resolve theo bằng chứng phục hồi hoặc quy trình thủ công có kiểm soát.
- **Không test group có nhiều alert:** một instance resolved nhưng group vẫn có alert firing. Kiểm thử cả partial và full group resolution.
- **Dùng receiver production để thử:** tạo page giả và gây nhiễu đội trực. Dùng staging/test receiver với routing tương đương.

## 12. Checklist xác minh khả năng kết thúc cảnh báo

- [ ] Có test cho Normal → Pending → Firing và đường phục hồi về Normal/Resolved.
- [ ] `for` và `keep_firing_for` được kiểm tra độc lập bằng dữ liệu có timestamp.
- [ ] Điều kiện recovery dùng đúng SLI, phạm vi và lượng dữ liệu hợp lệ.
- [ ] Metric biến mất, No Data và datasource Error không bị coi là dịch vụ khỏe.
- [ ] Có test lỗi tái diễn trong recovery period.
- [ ] Label và fingerprint ổn định trong suốt vòng đời alert instance.
- [ ] Contact point/integration cho phép gửi resolved notification.
- [ ] Resolved notification tới đúng receiver với cùng identity/dedup key.
- [ ] Incident được đóng đúng; acknowledge không bị coi là resolve.
- [ ] Có test cho partial group resolution và full group resolution.
- [ ] Notification delivery failure và retry được quan sát.
- [ ] Đã chạy một vòng đời đầy đủ trên staging trước khi triển khai production.
- [ ] Có chỉ số theo dõi thời gian recovery, resolve và incident close sau triển khai.

Khả năng kết thúc cảnh báo chỉ được xác minh khi toàn bộ chuỗi hoạt động: metric phản ánh phục hồi thật, rule chuyển trạng thái đúng thời điểm, notification resolved được gửi tới đúng contact point và incident đích được đóng theo đúng định danh. Kiểm thử cả chiều mở lẫn chiều kết thúc giúp đội trực tin tưởng rằng một cảnh báo không chỉ biết báo sự cố mà còn biết kết thúc khi dịch vụ thực sự khỏe trở lại.
