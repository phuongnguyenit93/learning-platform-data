# Mô phỏng bão cảnh báo và đánh giá khả năng giảm nhiễu

Bài thực hành này đặt bạn vào vai người vận hành dịch vụ checkout trong một sự cố có nhiều tín hiệu cùng phát sinh. Mục tiêu là biến luồng cảnh báo dày đặc thành một số ít thông báo có người chịu trách nhiệm và có hành động rõ ràng. Bạn sẽ tạo dữ liệu sự cố mô phỏng, phân biệt tín hiệu gốc với triệu chứng, cấu hình grouping và inhibition, định tuyến theo đội trực, gắn runbook, rồi kiểm thử cả trường hợp giảm nhiễu thành công lẫn trường hợp có nguy cơ che khuất ảnh hưởng tới người dùng.

Trong phạm vi DEVOPS_ALERTING_STRATEGY, hãy đánh giá chất lượng cảnh báo dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Một hệ thống giảm được nhiều thông báo nhưng làm mất cảnh báo SLO quan trọng vẫn là một hệ thống cảnh báo kém.

## 1. Mục tiêu và điều kiện hoàn thành

Sau bài thực hành, bạn có thể:

- Phân biệt một alert instance, một notification group và một lần gửi thông báo tới người nhận.
- Nhận diện tín hiệu ảnh hưởng trực tiếp tới người dùng, tín hiệu nguyên nhân và tín hiệu triệu chứng.
- Chọn nhãn grouping đủ ổn định để gom các bản sao của cùng một sự cố mà vẫn giữ được ranh giới giữa dịch vụ, đội trực và mức độ nghiêm trọng.
- Viết inhibition rule có điều kiện rõ ràng, chỉ ức chế triệu chứng đã được bao phủ bởi cảnh báo nguyên nhân phù hợp.
- Định tuyến cảnh báo tới đội sở hữu dịch vụ và chuyển cảnh báo nghiêm trọng tới kênh xử lý sự cố.
- Kiểm thử đường đi từ lúc alert firing đến notification, xác nhận người nhận, thời gian gửi và runbook.
- Định lượng mức giảm thông báo, số alert bị ức chế và số cảnh báo ảnh hưởng người dùng vẫn được giữ lại.

Hoàn thành khi bạn có cấu hình có thể kiểm tra, bảng kết quả trước/sau, runbook ngắn và bằng chứng cho các ca kiểm thử chính. Không dùng số notification giảm làm tiêu chí duy nhất.

## 2. Kịch bản sự cố

Bạn vận hành dịch vụ checkout của một hệ thống thương mại điện tử. SLO khả dụng theo request là 99,9%. Với một SLO tính theo thời gian trong cửa sổ 30 ngày, ngân sách lỗi tương đương khoảng 43,2 phút gián đoạn; với SLO theo request, hãy tính ngân sách trên tổng số request hợp lệ. Trong bài này, tỷ lệ lỗi 5% so với ngân sách lỗi 0,1% tương ứng burn rate xấp xỉ 50 lần trong cửa sổ đang đo.

Một nhà cung cấp thanh toán bắt đầu timeout. Retry làm tăng tải, một số pod checkout không còn sẵn sàng và hàng đợi xử lý đơn bị dồn. Cùng lúc, một node có cảnh báo áp lực dung lượng đĩa. Các tín hiệu xuất hiện gần nhau nhưng không phải tất cả đều có cùng nguyên nhân hoặc cùng mức ảnh hưởng.

Mô phỏng gồm 16 alert instance:

| Alert | Số instance | Nhãn chính | Ý nghĩa |
|---|---:|---|---|
| CheckoutSLOBurnCritical | 1 | service=checkout, team=payments, severity=critical | Tỷ lệ lỗi checkout vượt ngưỡng, ảnh hưởng người dùng |
| CheckoutPodUnavailable | 12 | service=checkout, team=payments, severity=warning | Nhiều pod checkout không sẵn sàng; các instance khác nhau ở pod/instance |
| CheckoutQueueBacklogHigh | 1 | service=checkout, team=payments, severity=warning | Đơn chờ xử lý tăng cao |
| PaymentProviderTimeoutHigh | 1 | service=payment-provider, team=payments, severity=warning | Phụ thuộc thanh toán timeout |
| NodeDiskPressure | 1 | service=platform, team=platform, severity=warning | Tín hiệu hạ tầng cần đội nền tảng kiểm tra |
| **Tổng** | **16** | | |

Tất cả alert trong ví dụ đều có nhãn cluster=prod-a. Các nhãn pod và instance chỉ có trên 12 alert CheckoutPodUnavailable. Giả định các alert đã được Prometheus hoặc bộ phát sự kiện kiểm thử gửi tới một Alertmanager chạy riêng trong môi trường lab.

Thứ tự phát sự kiện chính:

1. T+0: PaymentProviderTimeoutHigh bắt đầu firing.
2. T+2 phút: CheckoutSLOBurnCritical firing sau khi điều kiện tỷ lệ lỗi duy trì đủ thời gian.
3. T+3 phút: 12 instance CheckoutPodUnavailable firing.
4. T+4 phút: CheckoutQueueBacklogHigh firing.
5. T+5 phút: NodeDiskPressure firing.

Thứ tự này giúp cảnh báo SLO đã tồn tại khi các cảnh báo pod xuất hiện, vì vậy inhibition có thể được kiểm tra một cách rõ ràng. Ở phần kiểm thử, bạn sẽ đảo thứ tự để thấy điều gì xảy ra khi cảnh báo nguyên nhân đến muộn.

## 3. Chuẩn bị dữ liệu và đường cơ sở

Thực hiện trong namespace, cluster hoặc Alertmanager sandbox riêng. Không phát alert thử nghiệm vào Alertmanager production và không dùng webhook hay số điện thoại thật trong bài lab.

Chuẩn bị:

- Một bộ dữ liệu hoặc bộ phát sự kiện có thể tạo các alert với nhãn và thời điểm xác định.
- Một Prometheus rule file để kiểm tra cú pháp biểu thức và nhãn cảnh báo.
- Một Alertmanager config file để kiểm tra grouping, inhibition và routing.
- Một webhook sink cục bộ hoặc công cụ ghi nhận notification để quan sát receiver được gọi. Nếu chưa có sink, có thể kiểm tra cấu hình và route bằng công cụ dòng lệnh, sau đó ghi rõ phần gửi thực tế chưa được kiểm chứng.
- Dashboard hoặc truy vấn hiển thị error ratio, request volume, độ trễ, trạng thái pod và queue backlog.

Ghi lại đường cơ sở trước khi áp dụng giảm nhiễu. Nếu mỗi alert instance tạo một notification riêng, kịch bản tạo 16 notification. Đây là mốc so sánh giả định; hệ thống thực tế có thể đã có grouping mặc định.

Xác nhận các nhãn bắt buộc có mặt trên mọi alert:

| Nhãn | Mục đích |
|---|---|
| cluster | Tách sự cố giữa các cluster |
| team | Chọn đội chịu trách nhiệm nhận cảnh báo |
| service | Xác định dịch vụ bị ảnh hưởng và phạm vi inhibition |
| alertname | Nhận diện loại tín hiệu |
| severity | Chọn mức độ ưu tiên và chính sách gửi |

Các nhãn pod, instance, namespace hoặc region có thể bổ sung để điều tra. Không đưa mọi nhãn biến động vào group_by, nếu không mỗi pod hoặc instance có thể tạo một nhóm riêng và làm mất hiệu quả gom nhóm.

## 4. Kiểm tra tín hiệu SLO và triệu chứng

Trước khi cấu hình Alertmanager, xác nhận cảnh báo SLO phản ánh ảnh hưởng thật tới người dùng. Ví dụ rule Prometheus sau giả định metric http_requests_total có nhãn service và code:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutSLOBurnCritical
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1e-9)
          ) > 0.05
        for: 2m
        labels:
          cluster: prod-a
          team: payments
          service: checkout
          severity: critical
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 5%"
          description: "Kiểm tra error ratio, request volume và phụ thuộc thanh toán."
          runbook_url: "https://runbooks.example/checkout"

      - alert: CheckoutPodUnavailable
        expr: |
          kube_deployment_status_replicas_available{namespace="prod", deployment="checkout"}
          <
          kube_deployment_spec_replicas{namespace="prod", deployment="checkout"}
        for: 3m
        labels:
          cluster: prod-a
          team: payments
          service: checkout
          severity: warning
        annotations:
          summary: "Số replica checkout sẵn sàng thấp hơn mong muốn"
          description: "Kiểm tra pod, node, rollout và sự phụ thuộc của checkout."
          runbook_url: "https://runbooks.example/checkout"
~~~

Đây là biểu thức minh họa, cần điều chỉnh theo tên metric, nhãn và cách định nghĩa SLI thực tế. Tỷ lệ lỗi chỉ có ý nghĩa khi có đủ request; hãy bổ sung điều kiện lưu lượng tối thiểu hoặc tín hiệu synthetic/blackbox để phát hiện trường hợp không có request. Không suy luận dịch vụ khỏe mạnh chỉ vì tỷ lệ lỗi không tăng khi traffic bằng không.

Với từng alert, trả lời ba câu hỏi:

1. Alert này chứng minh ảnh hưởng tới người dùng, nguyên nhân có khả năng gây ảnh hưởng hay chỉ là triệu chứng vận hành?
2. Người nhận cần làm gì trong 5 phút đầu sau khi nhận cảnh báo?
3. Nếu alert này bị ức chế, tín hiệu nào bảo đảm sự cố vẫn được phát hiện và xử lý?

CheckoutSLOBurnCritical là tín hiệu ảnh hưởng người dùng và phải tiếp tục được gửi. CheckoutPodUnavailable là triệu chứng có thể được ức chế khi cảnh báo SLO tương ứng đang firing. Queue backlog và timeout của nhà cung cấp vẫn cần hiển thị vì chúng bổ sung thông tin điều tra và có thể tiếp tục tồn tại sau khi pod đã phục hồi. NodeDiskPressure thuộc đội platform, không được gộp vào sự cố checkout chỉ vì xuất hiện cùng thời điểm.

## 5. Cấu hình grouping

Trong Alertmanager, cấu hình group_by theo cluster, team, service, alertname và severity. Cấu hình này gom 12 instance CheckoutPodUnavailable thành một notification group, đồng thời giữ riêng cảnh báo SLO, queue, nhà cung cấp thanh toán và node.

~~~yaml
route:
  receiver: default-oncall
  group_by:
    - cluster
    - team
    - service
    - alertname
    - severity
  group_wait: 20s
  group_interval: 5m
  repeat_interval: 4h
~~~

Ý nghĩa các khoảng thời gian:

- group_wait: đợi một khoảng ngắn trước notification đầu tiên để gom các alert đến gần nhau. Thời gian chờ quá dài làm chậm phản hồi; quá ngắn có thể gửi nhiều notification trước khi các tín hiệu liên quan xuất hiện.
- group_interval: khoảng chờ trước khi gửi cập nhật cho một group đã được gửi trước đó khi group có thay đổi.
- repeat_interval: khoảng thời gian trước khi nhắc lại một group vẫn firing. Giá trị này cần phù hợp với quy trình acknowledge và escalation; không dùng repeat_interval dài để che giấu một cảnh báo critical chưa được nhận xử lý.

Với 16 alert instance của kịch bản, grouping tạo 5 notification group:

| Notification group | Số alert instance |
|---|---:|
| CheckoutSLOBurnCritical | 1 |
| CheckoutPodUnavailable | 12 |
| CheckoutQueueBacklogHigh | 1 |
| PaymentProviderTimeoutHigh | 1 |
| NodeDiskPressure | 1 |
| **Tổng** | **16 instance / 5 group** |

Hệ số gom nhóm là 16 / 5 = 3,2 alert instance trên mỗi group. So với mốc một notification cho mỗi instance, số notification group giảm từ 16 xuống 5, tương đương 68,75%. Đây là mức giảm số lần gửi; các alert instance vẫn tồn tại và có thể xem được trong hệ thống giám sát.

Không thêm pod, instance hoặc request ID vào group_by nếu mục tiêu là gom các bản sao của cùng một alert. Ngược lại, không bỏ cluster, team hoặc service nếu việc bỏ chúng có thể gộp sự cố độc lập hoặc chuyển thông báo đến sai đội.

## 6. Cấu hình inhibition

Inhibition chỉ phù hợp khi một alert nguồn đang firing đủ mạnh để giải thích một alert đích cụ thể. Trong kịch bản này, CheckoutSLOBurnCritical có thể ức chế CheckoutPodUnavailable cùng cluster, service và team. Nó không được ức chế chính cảnh báo SLO, queue backlog, timeout của nhà cung cấp hay cảnh báo node.

Thêm rule sau vào phần inhibit_rules của Alertmanager:

~~~yaml
inhibit_rules:
  - source_matchers:
      - 'alertname = "CheckoutSLOBurnCritical"'
      - 'severity = "critical"'
    target_matchers:
      - 'alertname = "CheckoutPodUnavailable"'
    equal:
      - cluster
      - service
      - team
~~~

Đọc rule theo thứ tự:

- Nguồn phải là CheckoutSLOBurnCritical với severity critical.
- Đích chỉ là CheckoutPodUnavailable.
- Hai alert phải cùng cluster, service và team.
- Alert nguồn không bị ức chế bởi rule này; cảnh báo ảnh hưởng người dùng vẫn được gửi.

Không tạo rule tổng quát kiểu “critical ức chế mọi warning cùng cluster”. Rule quá rộng có thể che mất queue backlog, lỗi phụ thuộc hoặc triệu chứng của dịch vụ khác. Cũng không tạo cặp inhibition vòng tròn. Mỗi rule cần có lý do vận hành, phạm vi nhãn cụ thể và ca kiểm thử chứng minh alert nào được phép bị ức chế.

Chú ý: trong Alertmanager, các nhãn dùng trong equal cần được chuẩn hóa và luôn có mặt. Giá trị nhãn bị thiếu ở cả nguồn và đích có thể được xem như cùng giá trị rỗng, làm phạm vi khớp rộng hơn dự kiến. Hãy kiểm tra nhãn bắt buộc trước khi bật rule.

Với thứ tự sự kiện chính, cảnh báo SLO đã firing trước khi 12 alert pod xuất hiện. Inhibition loại các alert pod khỏi notification; CheckoutSLOBurnCritical, CheckoutQueueBacklogHigh, PaymentProviderTimeoutHigh và NodeDiskPressure vẫn được giữ lại. Kết quả còn 4 notification group chứa 4 alert instance có thông tin cần hành động. So với mốc 16 notification riêng lẻ, số group còn 4, giảm 75%.

## 7. Định tuyến tới đội trực

Định tuyến theo nhãn team để đội sở hữu dịch vụ nhận được cảnh báo. Cảnh báo critical tiếp tục được gửi tới kênh xử lý sự cố chung. Đặt continue: true trên route theo team để alert critical có thể tiếp tục khớp route severity và được gửi tới cả hai nơi.

~~~yaml
route:
  receiver: default-oncall
  group_by:
    - cluster
    - team
    - service
    - alertname
    - severity
  group_wait: 20s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'team = "payments"'
      receiver: payments-oncall
      continue: true
    - matchers:
        - 'team = "platform"'
      receiver: platform-oncall
      continue: true
    - matchers:
        - 'severity = "critical"'
      receiver: incident-pager

receivers:
  - name: default-oncall
    webhook_configs:
      - url: "http://127.0.0.1:9080/default"
        send_resolved: true
  - name: payments-oncall
    webhook_configs:
      - url: "http://127.0.0.1:9080/payments"
        send_resolved: true
  - name: platform-oncall
    webhook_configs:
      - url: "http://127.0.0.1:9080/platform"
        send_resolved: true
  - name: incident-pager
    webhook_configs:
      - url: "http://127.0.0.1:9080/incidents"
        send_resolved: true
~~~

Các URL trên chỉ là địa chỉ webhook sink cục bộ để minh họa. Hãy thay bằng receiver giả lập trong sandbox của bạn khi kiểm tra gửi notification; không đưa token, mật khẩu hoặc endpoint production vào tài liệu hay cấu hình lab.

Kết quả định tuyến mong đợi:

| Alert | Receiver mong đợi | Lý do |
|---|---|---|
| CheckoutSLOBurnCritical | payments-oncall và incident-pager | Đội sở hữu dịch vụ xử lý, đồng thời kích hoạt luồng sự cố critical |
| CheckoutQueueBacklogHigh | payments-oncall | Tín hiệu checkout cần điều tra |
| PaymentProviderTimeoutHigh | payments-oncall | Phụ thuộc thanh toán thuộc phạm vi đội payments |
| NodeDiskPressure | platform-oncall | Hạ tầng do đội platform sở hữu |
| CheckoutPodUnavailable khi SLO critical đang firing | Không gửi notification riêng | Bị inhibition; thông tin ảnh hưởng vẫn có trong alert SLO |

Kiểm tra cả route mặc định. Alert thiếu team hoặc có team không được khai báo phải đi vào receiver mặc định và được ghi nhận là lỗi chất lượng nhãn cần sửa. Không để alert rơi vào trạng thái không có receiver.

## 8. Runbook cho notification

Mỗi alert có khả năng đánh thức người trực phải dẫn tới một runbook đủ ngắn để bắt đầu xử lý. Runbook của checkout có thể dùng cấu trúc sau:

### Runbook: Checkout error budget burn

**Tín hiệu kích hoạt:** CheckoutSLOBurnCritical firing, error ratio vượt 5% trong cửa sổ 5 phút và duy trì đủ 2 phút.

**Ảnh hưởng cần xác nhận:** Tỷ lệ checkout thất bại, số request bị ảnh hưởng, vùng/cluster liên quan, độ trễ và trạng thái thanh toán. Kiểm tra dashboard SLO và synthetic checkout trước khi kết luận mức độ ảnh hưởng.

**Các bước 5 phút đầu:**

1. Xác nhận alert còn firing và đối chiếu thời điểm bắt đầu với dashboard error ratio.
2. Kiểm tra PaymentProviderTimeoutHigh, tỷ lệ timeout theo dependency và thay đổi gần nhất của dịch vụ.
3. Kiểm tra pod, rollout, queue backlog và phân bố lỗi theo cluster/region.
4. Nếu có tương quan với lần phát hành gần nhất, đánh giá rollback theo quy trình release của đội.
5. Nếu phụ thuộc thanh toán là nguyên nhân, áp dụng phương án fallback hoặc giới hạn retry đã được phê duyệt trong runbook dịch vụ.
6. Ghi nhận người điều phối, phạm vi ảnh hưởng, hành động đã thử và thời điểm cập nhật tiếp theo.

**Điều kiện escalation:** Không có người nhận acknowledge trong thời hạn trực quy định; ảnh hưởng lan sang cluster khác; error ratio tiếp tục tăng; hoặc ngân sách lỗi bị tiêu thụ nhanh hơn ngưỡng xử lý của đội. Chuyển incident-pager và gọi đội sở hữu dependency theo danh bạ trực hiện hành.

**Điều kiện kết thúc:** Error ratio trở lại trong ngưỡng, synthetic checkout thành công liên tục trong khoảng xác nhận của đội, queue backlog giảm ổn định, alert đã resolved và dashboard SLO không còn cho thấy burn bất thường. Ghi lại nguyên nhân, thời gian ảnh hưởng và việc cần làm sau sự cố.

**Liên kết:** Đặt URL runbook thực tế vào annotation runbook_url của alert. Kiểm tra URL có thể mở được từ môi trường của người trực và nội dung không yêu cầu quyền truy cập mà họ không có.

## 9. Kiểm thử đường truyền cảnh báo

Chạy kiểm tra cú pháp trước khi gửi alert. Ví dụ với Prometheus và Alertmanager:

~~~sh
promtool check rules checkout-alerts.yml
amtool check-config alertmanager.yml
~~~

Nếu phiên bản công cụ có hỗ trợ kiểm thử route, kiểm tra route với các bộ nhãn đại diện cho payments critical, payments warning, platform warning và alert thiếu team. Sau đó gửi bộ alert mô phỏng vào Alertmanager sandbox hoặc dùng webhook sink giả lập để ghi lại receiver, group key, thời gian và danh sách alert trong mỗi notification.

Thực hiện ma trận kiểm thử:

| Ca kiểm thử | Dữ liệu đầu vào | Kết quả bắt buộc |
|---|---|---|
| T1 – Bão pod có SLO | 1 CheckoutSLOBurnCritical và 12 CheckoutPodUnavailable cùng cluster/service/team | SLO critical vẫn được gửi; 12 alert pod bị ức chế |
| T2 – Pod bất thường nhưng chưa có SLO | 12 CheckoutPodUnavailable, không có CheckoutSLOBurnCritical | Một group pod được gửi tới payments-oncall; không bị ức chế |
| T3 – Queue độc lập | CheckoutSLOBurnCritical và CheckoutQueueBacklogHigh | Cảnh báo queue vẫn được gửi; inhibition không che queue |
| T4 – Dependency | PaymentProviderTimeoutHigh | Được gửi tới payments-oncall |
| T5 – Hạ tầng | NodeDiskPressure với team=platform | Được gửi tới platform-oncall |
| T6 – Critical routing | CheckoutSLOBurnCritical với team=payments | Được gửi tới cả payments-oncall và incident-pager |
| T7 – Nhãn thiếu | Alert không có team hoặc service | Đi vào receiver mặc định hoặc bị phát hiện là dữ liệu không hợp lệ; không được âm thầm mất |
| T8 – Nguồn đến muộn | Pod alert được gửi trước; SLO critical chỉ firing sau đó | Notification pod đầu tiên có thể đã được gửi; inhibition chỉ áp dụng khi nguồn đã firing, không thu hồi notification đã giao |
| T9 – Khôi phục | Alert nguồn resolved, alert pod vẫn firing | Pod alert không còn bị inhibition và được xử lý theo route bình thường |
| T10 – Nhắc lại | Một alert critical duy trì firing qua repeat_interval | Nhắc lại theo chính sách và vẫn có escalation/acknowledgement phù hợp |

Ở T8, hãy quan sát group_wait. Nếu pod alert được gửi sau 20 giây nhưng cảnh báo SLO chỉ xuất hiện sau 2 phút, notification pod đầu tiên đã đến người trực trước khi inhibition có hiệu lực. Có thể điều chỉnh group_wait hoặc thời điểm/điều kiện alert nguồn, nhưng không kéo dài thời gian chờ một cách tùy tiện để đổi lấy ít thông báo hơn. Cần cân bằng thời gian phát hiện, thời gian gửi và mức độ nhiễu.

Ở T9, xác nhận alert pod còn firing được gửi lại theo route. Điều này giúp phát hiện tình huống inhibition che triệu chứng trong khi nguyên nhân đã được giải quyết nhưng dịch vụ vẫn chưa phục hồi.

Với mỗi lần chạy, lưu lại:

- Thời điểm alert bắt đầu firing, thời điểm notification được gửi và thời điểm receiver ghi nhận.
- Group key và nhãn đã dùng để grouping.
- Alert nào bị inhibition, alert nguồn nào kích hoạt inhibition và nhãn equal đã khớp.
- Receiver thực tế, số lần gửi, trạng thái resolved và lỗi giao nhận nếu có.
- Link runbook và hành động mà người nhận cần thực hiện.

## 10. Đánh giá mức giảm nhiễu

Tính các chỉ số từ log mô phỏng:

| Chỉ số | Kết quả mong đợi của kịch bản | Cách diễn giải |
|---|---:|---|
| Alert instance đầu vào | 16 | Tổng tín hiệu firing trước grouping/inhibition |
| Notification group sau grouping | 5 | 12 alert pod được gom thành một group |
| Alert pod bị inhibition | 12 | Triệu chứng được bao phủ bởi SLO critical |
| Notification group còn lại | 4 | SLO, queue, dependency và node vẫn hiển thị |
| Giảm group so với baseline 16 notification riêng | 75% | Chỉ đúng với giả định baseline một notification cho mỗi instance |
| Cảnh báo ảnh hưởng người dùng bị mất | 0 | CheckoutSLOBurnCritical vẫn được gửi |

Đánh giá thêm chất lượng vận hành:

- **Độ bao phủ:** mọi tín hiệu SLO critical và mọi tín hiệu độc lập cần hành động có notification hoặc có đường xử lý đã xác định.
- **Tính chính xác của inhibition:** chỉ 12 CheckoutPodUnavailable bị ức chế trong T1; queue, dependency và node không bị che.
- **Độ trễ:** notification critical được gửi trong giới hạn thời gian đã thống nhất, tính cả group_wait và độ trễ của receiver.
- **Định tuyến:** receiver thực tế khớp team sở hữu; critical đi tới cả đội dịch vụ và luồng sự cố.
- **Khả năng hành động:** notification có summary, mô tả ảnh hưởng, nhãn điều tra và runbook có thể truy cập.
- **Khả năng phục hồi:** khi nguồn inhibition resolved, triệu chứng còn tồn tại được gửi lại; khi alert resolved, receiver nhận được trạng thái resolved nếu cấu hình hỗ trợ.

Không coi một alert bị ức chế là alert đã resolved. Inhibition chỉ thay đổi việc gửi notification; trạng thái alert và dữ liệu điều tra vẫn cần được giữ trong hệ thống. Nếu số notification giảm nhưng thời gian phát hiện tăng, cảnh báo SLO bị mất, hoặc đội nhận không biết phải làm gì, hãy xem cấu hình là chưa đạt.

## 11. Bàn giao kết quả và dọn dẹp

Hoàn tất một bản ghi thực hành gồm:

1. Bộ rule và Alertmanager config đã được kiểm tra cú pháp.
2. Bảng 16 alert instance đầu vào, 5 group sau grouping và 4 group sau inhibition.
3. Log chứng minh CheckoutSLOBurnCritical vẫn được gửi và 12 alert pod bị ức chế đúng phạm vi.
4. Kết quả T1–T10, bao gồm trường hợp nguồn inhibition đến muộn và trường hợp nguồn resolved.
5. Runbook, receiver đích và thời gian notification thực tế.
6. Các nhãn hoặc rule cần chuẩn hóa trước khi áp dụng vào môi trường thật.

Sau khi lưu bằng chứng, xóa alert thử nghiệm khỏi sandbox, dừng webhook sink và khôi phục cấu hình lab về trạng thái ban đầu. Không thay đổi alert production trong bước dọn dẹp.

## 12. Câu hỏi tự đánh giá

1. Vì sao 12 alert pod có thể được gom thành một group nhưng vẫn cần giữ nhãn pod trong payload để điều tra?
2. Nếu bỏ service khỏi danh sách equal trong inhibition, những alert nào có thể bị ức chế nhầm?
3. Vì sao không nên ức chế CheckoutSLOBurnCritical khi CheckoutPodUnavailable đang firing?
4. Nếu notification pod đã được gửi trước khi SLO critical firing, inhibition có thể làm gì và không thể làm gì?
5. Khi nào group_wait 20 giây là quá dài đối với một cảnh báo ảnh hưởng trực tiếp tới người dùng?
6. Cần kiểm tra điều gì khi một alert thiếu team nhưng vẫn có severity critical?
7. Làm thế nào chứng minh grouping giảm số lần đánh thức người trực mà không làm giảm khả năng phát hiện sự cố?

Một thiết kế đạt yêu cầu phải giải thích được từng alert đi đâu, vì sao nó được gửi hoặc bị ức chế, ai chịu trách nhiệm xử lý và bằng chứng nào cho thấy người dùng vẫn được bảo vệ bởi cảnh báo SLO.
