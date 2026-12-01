# Thiết kế route, receiver và tuyến mặc định trong Alertmanager

Prometheus Alertmanager nhận các alert đã firing hoặc resolved, gom nhóm chúng thành notification và gửi đến hệ thống tiếp nhận phù hợp. Một alert có thể đến từ nhiều service, môi trường và đội sở hữu; nếu route tree hoặc receiver được thiết kế thiếu rõ ràng, cảnh báo có thể đi nhầm đội, bị gửi lặp hoặc rơi vào một kênh không ai theo dõi.

Trong **DEVOPS_ALERTING_STRATEGY**, định tuyến cần biến tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng thành thông báo có người chịu trách nhiệm. Bài này trình bày cách xây route tree, khai báo receiver, thiết kế tuyến mặc định, kết hợp matcher, grouping và thời gian gửi, xử lý alert không khớp route chuyên biệt, cùng cách kiểm thử toàn bộ đường đi từ alert đến người nhận.

## 1. Vai trò của Alertmanager trong đường đi của cảnh báo

Prometheus đánh giá alerting rule và tạo alert instance khi biểu thức thỏa điều kiện. Alertmanager tiếp nhận các alert này, xử lý grouping, deduplication, inhibition, silence và routing, sau đó gửi notification qua một hoặc nhiều integration.

Luồng cơ bản:

~~~mermaid
flowchart TD
    A[Prometheus alert rules] --> B[Alert instances]
    B --> C[Alertmanager]
    C --> D[Silence and inhibition]
    D --> E[Route tree]
    E --> F[Notification grouping]
    F --> G[Receiver]
    G --> H[Pager or on-call]
    G --> I[Ticket queue]
    G --> J[Webhook or email]
~~~

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
|---|---|
| Alert rule | Phát hiện triệu chứng và gắn labels/annotations |
| Alertmanager | Nhận alert, áp dụng silence/inhibition, routing và grouping |
| Route | Chọn nhánh xử lý dựa trên labels và cấu hình kế thừa |
| Receiver | Định nghĩa một hoặc nhiều integration đích |
| Integration | Gửi tới PagerDuty, webhook, email hoặc hệ thống khác |
| On-call platform | Chọn người đang trực, acknowledge và escalation |
| Ticketing system | Quản lý việc cần xử lý nhưng không cần page ngay |

Alertmanager không tự xác định đội sở hữu từ tên service nếu alert không mang nhãn phù hợp. Các labels như service, team, environment và severity phải được chuẩn hóa ở nguồn hoặc được bổ sung bởi một pipeline có kiểm soát.

## 2. Hiểu route tree và tuyến gốc

Mọi alert đi vào route gốc (root route). Route gốc xác định receiver mặc định cùng các chính sách grouping và thời gian gửi. Các route con chia alert thành những nhánh cụ thể hơn.

Ví dụ cấu trúc đơn giản:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: payments-oncall
      matchers:
        - team="payments"
        - severity="page"
    - receiver: payments-ticket
      matchers:
        - team="payments"
        - severity="ticket"
~~~

Trong ví dụ này, route gốc nhận mọi alert và đặt receiver mặc định là central-triage. Alert của payments có severity page được gửi đến payments-oncall; alert ticket của cùng team được gửi đến payments-ticket. Alert không khớp route con nào sẽ dùng receiver của route gốc.

Root route phải là điểm vào duy nhất của cây và không dùng matcher để thu hẹp nó. Các route con chỉ được xét trong phạm vi route cha đã khớp. Một route con có thể chứa route con sâu hơn để phân chia tiếp theo service, region hoặc loại phản hồi.

## 3. Tuyến mặc định là lưới an toàn

Receiver gốc không nên là một đích bỏ trống, địa chỉ cũ hoặc kênh không có người theo dõi. Nó là nơi tiếp nhận alert không khớp bất kỳ route con nào, ví dụ:

- Alert thiếu team hoặc severity.
- Team mới chưa có route riêng.
- Service mới được onboard nhưng routing config chưa cập nhật.
- Một label có giá trị ngoài danh mục đã quy định.
- Alert thuộc loại chưa được phân loại.

Một fallback hữu ích cần có owner, lịch theo dõi và runbook xử lý metadata/routing. Ví dụ central-triage có thể là queue của đội reliability hoặc platform operations, nơi người trực xác định owner và chuyển tiếp alert.

Không nên route mọi alert không khớp vào một mailbox không được kiểm tra. Nếu fallback không được giám sát, lỗi định tuyến chỉ bị che giấu và alert quan trọng có thể bị bỏ qua.

Cần theo dõi:
- Số alert đi vào root receiver.
- Tỷ lệ alert thiếu team, service hoặc severity.
- Top label values không khớp route chuyên biệt.
- Thời gian từ fallback notification đến khi được nhận ownership.
- Receiver delivery failures và retry.

Fallback rate tăng đột ngột thường là tín hiệu cấu hình route hoặc metadata bị lệch phiên bản.

## 4. Phân biệt route, receiver và integration

Ba khái niệm này thường bị trộn lẫn:

- **Route** quyết định alert nào được xử lý theo chính sách nào.
- **Receiver** là tên một đích logic được tham chiếu từ route.
- **Integration** là phương thức gửi notification được khai báo bên trong receiver.

Một receiver có thể chứa nhiều integration. Ví dụ receiver của một đội có thể gửi page đến paging platform và đồng thời gửi bản sao đến incident channel. Mỗi integration có thể có cấu hình riêng như endpoint, credential, template và tùy chọn gửi resolved notification.

Ví dụ receiver declarations:

~~~yaml
receivers:
  - name: central-triage
    webhook_configs:
      - url: https://notify.example.internal/alertmanager/triage

  - name: payments-oncall
    pagerduty_configs:
      - routing_key_file: /etc/alertmanager/secrets/payments-routing-key

  - name: payments-ticket
    webhook_configs:
      - url: https://tickets.example.internal/hooks/payments

  - name: platform-oncall
    pagerduty_configs:
      - routing_key_file: /etc/alertmanager/secrets/platform-routing-key
~~~

Các URL và file secret trong ví dụ là giá trị minh họa. Tên receiver được route tham chiếu phải trùng chính xác với tên khai báo trong danh sách receivers. Không đưa routing key, token, password hoặc webhook secret trực tiếp vào repository công khai hay alert labels.

Nếu receiver có cả paging và chat integration, cần quyết định rõ integration nào là nguồn hành động chính. Một thông báo chat không thay thế page nếu chính sách yêu cầu acknowledge và escalation.

## 5. Thiết kế labels làm đầu vào cho routing

Route thường match labels của alert. Vì vậy alert rule cần có nhãn ổn định, nhất quán và có ý nghĩa vận hành.

Một bộ nhãn phổ biến:

| Label | Ý nghĩa | Ví dụ |
|---|---|---|
| alertname | Tên triệu chứng | HighErrorRate |
| service | Dịch vụ bị ảnh hưởng | checkout-api |
| team | Đội sở hữu | payments |
| environment | Môi trường | production |
| severity | Mức phản hồi | page, ticket, info |
| region | Phạm vi địa lý | ap-southeast-1 |
| cluster | Cụm hạ tầng | prod-blue |

Ví dụ alert rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRate
        expr: service_error_ratio{service="checkout-api"} > 0.03
        for: 5m
        labels:
          service: checkout-api
          team: payments
          environment: production
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi checkout tăng cao"
          description: "Kiểm tra SLI, request volume và dependency của checkout."
          runbook_url: "https://runbooks.example/checkout"
~~~

Không dùng tên người trực, email cá nhân hoặc ID request làm routing label. Nhãn nên phản ánh ownership và phạm vi dịch vụ, không thay đổi theo từng request. Các chi tiết như pod, instance, trace ID có thể được giữ trên alert để điều tra nhưng thường không nên đưa vào group key nếu đội xử lý ở cấp service.

Service catalog có thể là nguồn chuẩn cho service/team mapping. Pipeline triển khai hoặc sinh rule cần kiểm tra team tồn tại và có receiver tương ứng trước khi publish cấu hình.

## 6. Cách matcher kết hợp trong route

Một route có thể có nhiều matcher. Tất cả matcher trong cùng route phải đúng để route khớp; có thể hiểu chúng kết hợp bằng AND.

Ví dụ:

~~~yaml
- receiver: payments-production-page
  matchers:
    - team="payments"
    - environment="production"
    - severity="page"
~~~

Alert chỉ khớp khi đồng thời thuộc team payments, môi trường production và severity page.

Các toán tử thường dùng:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| = | Bằng chính xác | severity="page" |
| != | Khác giá trị | environment!="staging" |
| =~ | Khớp regex | severity=~"page|ticket" |
| !~ | Không khớp regex | team!~"legacy|unknown" |

Regex matcher được neo toàn chuỗi. Ví dụ team=~"pay|catalog" khớp giá trị pay hoặc catalog. Nếu cần nhiều điều kiện OR phức tạp, có thể dùng regex hoặc tạo các route riêng.

Matcher phủ định cần chú ý khi label bị thiếu. Trong Alertmanager, label không tồn tại được xem như giá trị rỗng khi đánh giá matcher. Vì vậy team!="payments" cũng có thể khớp alert thiếu label team. Nếu cần chỉ nhận team có giá trị, thêm điều kiện team=~".+" hoặc tạo route riêng cho metadata thiếu.

## 7. Sắp xếp route cụ thể trước route tổng quát

Alertmanager duyệt các route con theo thứ tự khai báo. Khi một route khớp, mặc định các sibling route tiếp theo không được xét, trừ khi route đó đặt continue: true.

Ví dụ dễ gây lỗi:

~~~yaml
routes:
  - receiver: all-production
    matchers:
      - environment="production"

  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"
~~~

Alert payments production page sẽ khớp route all-production đầu tiên. Vì continue mặc định là false, route payments-oncall phía sau không được xét.

Sắp xếp lại:

~~~yaml
routes:
  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"

  - receiver: all-production
    matchers:
      - environment="production"
~~~

Route chuyên biệt đứng trước route tổng quát. Không nên kỳ vọng Alertmanager tự chọn matcher “cụ thể nhất”; thứ tự cấu hình quyết định kết quả.

## 8. Dùng continue để gửi đến nhiều nơi có chủ đích

continue: true cho phép Alertmanager tiếp tục xét các route cùng cấp tiếp theo sau khi route hiện tại khớp. Đây là cơ chế fan-out, phù hợp khi một alert cần đến nhiều đích vì những mục đích khác nhau.

Ví dụ mọi alert production cần được gửi đến kênh audit, đồng thời vẫn đến đội sở hữu:

~~~yaml
routes:
  - receiver: production-audit
    matchers:
      - environment="production"
    continue: true

  - receiver: payments-oncall
    matchers:
      - team="payments"
      - severity="page"
~~~

Alert payments production page sẽ khớp production-audit, sau đó tiếp tục xét route payments-oncall. Nếu route audit không có continue: true, route payments phía sau sẽ không được xét khi route audit đã khớp.

Chỉ bật continue khi fan-out là yêu cầu rõ ràng. Nếu nhiều route gửi đến cùng một người hoặc cùng một paging service, người trực có thể nhận duplicate notification. Hãy kiểm tra số lần gửi và mục đích từng integration trong test.

## 9. Route cha, route con và kế thừa cấu hình

Route con chỉ được xét nếu alert khớp route cha. Điều kiện của cha và con cùng phải đúng. Các thuộc tính không khai báo ở route con được kế thừa từ route cha, chẳng hạn receiver và chính sách grouping/thời gian gửi.

Ví dụ:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: production-triage
      matchers:
        - environment="production"
      routes:
        - receiver: payments-oncall
          matchers:
            - team="payments"
            - severity="page"
        - receiver: catalog-oncall
          matchers:
            - team="catalog"
            - severity="page"
~~~

Alert phải khớp environment production mới vào được nhánh production. Alert payments page sẽ đến payments-oncall. Alert production khác không khớp route con sẽ dùng receiver production-triage của route cha. Alert staging không đi vào nhánh production và sẽ dùng root receiver hoặc nhánh staging nếu có.

Khi thay đổi receiver hoặc group_by ở route cha, các route con có thể bị ảnh hưởng qua kế thừa. Vì vậy review cần xem toàn bộ đường từ root đến route cuối, không chỉ một block YAML riêng lẻ.

## 10. Ví dụ một route tree có fallback rõ ràng

Ví dụ dưới đây xử lý metadata thiếu trước, sau đó đến route chuyên biệt và cuối cùng để root receiver làm fallback:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: metadata-triage
      matchers:
        - team=""
      continue: false

    - receiver: payments-oncall
      matchers:
        - team="payments"
        - severity="page"

    - receiver: payments-ticket
      matchers:
        - team="payments"
        - severity="ticket"

    - receiver: platform-oncall
      matchers:
        - severity="page"

    - receiver: platform-ticket
      matchers:
        - severity="ticket"
~~~

Hành vi mong đợi:

- Alert thiếu team vào metadata-triage.
- Payments page vào payments-oncall.
- Payments ticket vào payments-ticket.
- Page của team khác vào platform-oncall.
- Ticket của team khác vào platform-ticket.
- Alert có severity không được hỗ trợ hoặc thiếu severity không khớp các route con và dùng central-triage.

Root receiver không phải route “ít quan trọng”. Nó bảo vệ các trường hợp chưa được phân loại và phải được giám sát như một queue vận hành thực sự.

## 11. Khai báo receiver cho các loại phản hồi

Một hệ thống thường cần nhiều loại receiver:

| Receiver | Mục đích | Đích ví dụ |
|---|---|---|
| central-triage | Fallback và metadata chưa phân loại | Webhook của đội platform triage |
| team-oncall | Page khẩn cấp | Paging service |
| team-ticket | Việc cần xử lý có hạn | Ticket queue |
| audit | Lưu hoặc quan sát alert production | Incident/audit channel |
| non-production | Thông báo môi trường test/staging | Chat channel hoặc digest |

Một receiver có thể có nhiều integration. Ví dụ gửi page đến paging service và đồng thời gửi bản tóm tắt vào incident channel. Cần quyết định integration nào chịu trách nhiệm xác nhận và escalation.

Không gửi page trực tiếp tới toàn bộ thành viên của một team nếu paging platform có thể chọn primary on-call. Lịch trực, escalation và acknowledgement nên được quản lý tại hệ thống paging chuyên dụng.

## 12. Grouping và thời gian gửi notification

Routing chọn receiver; grouping quyết định alert nào được gom vào cùng notification group. Các tham số thời gian phổ biến:

| Tham số | Vai trò |
|---|---|
| group_by | Labels dùng để tạo notification group |
| group_wait | Thời gian chờ trước notification đầu tiên của nhóm mới |
| group_interval | Khoảng chờ giữa các notification cập nhật của nhóm |
| repeat_interval | Khoảng thời gian nhắc lại khi alert vẫn còn firing |

Ví dụ:

~~~yaml
route:
  receiver: central-triage
  group_by: [alertname, service, environment, cluster, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Các giá trị chỉ mang tính minh họa. Page critical có thể cần group_wait ngắn; ticket có thể chờ lâu hơn để gom ngữ cảnh. repeat_interval cần phù hợp với group_interval và phiên bản Alertmanager đang dùng.

Không đưa request ID, trace ID hoặc container ID vào group_by vì chúng có thể tạo quá nhiều nhóm nhỏ. Giữ nhãn instance trong từng alert nếu cần điều tra, nhưng group theo đơn vị xử lý như service, cluster, region hoặc team.

## 13. Phân biệt routing với inhibition và silence

Ba cơ chế có liên quan nhưng giải quyết vấn đề khác nhau:

- **Routing:** chọn receiver và chính sách notification.
- **Inhibition:** chặn notification của alert đích khi alert nguồn cùng phạm vi đang firing.
- **Silence:** tạm ngừng notification cho alert khớp matcher trong khoảng thời gian xác định.

Ví dụ, DatabaseDown có thể inhibition HighApiLatency cùng service và region. Nhưng alert DatabaseDown vẫn đi qua route để đến database owner. Silence một service trong maintenance window cũng không thay đổi receiver; nó chỉ ngăn notification trong phạm vi và thời gian silence.

Không dùng silence để thay routing sai. Nếu alert đến sai đội, sửa labels hoặc route. Không dùng inhibition để che một alert độc lập chỉ vì nó xuất hiện cùng lúc với alert khác.

## 14. Receiver và route phải có fallback khi cấu hình sai

Một route có thể không khớp do:

- Label bị thiếu hoặc giá trị không thống nhất.
- Team slug thay đổi nhưng route chưa cập nhật.
- Severity ngoài danh mục.
- Service mới chưa được thêm route.
- Route cha không khớp nên route con không được xét.
- Route tổng quát đứng trước route chuyên biệt.
- Receiver name bị gõ sai hoặc receiver chưa được khai báo.

Cần kiểm tra hai lớp:

1. **Config validation:** mọi receiver được tham chiếu đều được khai báo; cấu hình YAML và matcher hợp lệ.
2. **Behavior validation:** label set thực tế đi tới receiver đúng, và alert không khớp route con được root receiver tiếp nhận.

Root receiver giúp xử lý alert không khớp. Nhưng receiver name sai trong cấu hình thường là lỗi validation, không nên chờ đến production mới phát hiện.

Đối với team mới, có thể sinh route và receiver từ service catalog qua pipeline cấu hình. Nếu dùng dispatcher động, cần kiểm soát endpoint, authentication, retry và idempotency; không biến một label tùy ý thành URL có thể gọi tự do.

## 15. Kiểm thử cấu hình và route matching

Trước khi triển khai, cần kiểm tra cấu hình bằng phiên bản amtool tương thích với Alertmanager đang chạy.

Ví dụ:

~~~bash
amtool check-config alertmanager.yml
~~~

Các phiên bản có hỗ trợ route test có thể dùng lệnh route testing của amtool. Kiểm tra trợ giúp của phiên bản đang cài để xác nhận cú pháp và tùy chọn. Không chỉ kiểm tra YAML parse được; cần kiểm tra receiver reference, matcher và route tree.

Bộ label set mẫu:

~~~text
alertname=HighErrorRate
service=checkout-api
team=payments
environment=production
severity=page
region=ap-southeast-1
~~~

Test matrix:

| Label set/kịch bản | Receiver mong đợi |
|---|---|
| payments + production + page | payments-oncall |
| payments + production + ticket | payments-ticket |
| catalog + production + page | platform-oncall nếu chưa có route catalog riêng |
| team thiếu + page | metadata-triage |
| team lạ + page | platform-oncall theo fallback severity |
| severity thiếu | central-triage |
| severity không hợp lệ | central-triage |
| staging + team payments + page | payments-oncall nếu route team không giới hạn environment; nếu cần khác, thêm matcher environment |
| Production page cần audit fan-out | production-audit và receiver owner khi audit route có continue: true |

Cần xác định rõ route có giới hạn environment hay không. Nếu route payments-oncall chỉ dành cho production, thêm matcher environment="production" và tạo route staging riêng hoặc để staging dùng fallback.

## 16. Kiểm thử delivery end-to-end

Route test chỉ chứng minh logic chọn receiver. Nó không chứng minh integration có thể gửi notification, credential hợp lệ hoặc paging platform có người trực.

Một kiểm thử end-to-end nên xác nhận:

1. Alert thử được gửi tới Alertmanager.
2. Route dự kiến được match.
3. Notification group được tạo đúng.
4. Receiver gọi đúng integration.
5. Endpoint nhận được payload.
6. Paging platform tạo incident/page hoặc ticket system tạo ticket.
7. Người trực thử nghiệm có thể acknowledge.
8. Resolved notification được xử lý theo cấu hình.
9. Delivery failure được ghi nhận và có cơ chế retry/fallback phù hợp.

Thử trong staging hoặc dùng receiver test để tránh tạo page production không chủ đích. Với webhook, xác minh HTTP status, timeout, retry và khả năng xử lý duplicate. Với paging, kiểm tra service/routing key, schedule, escalation policy và test user.

## 17. Runbook khi alert đến sai nơi hoặc không đến nơi

Khi notification không tới receiver mong đợi:

1. Lấy alert payload và ghi lại toàn bộ labels.
2. Kiểm tra alert có được Alertmanager tiếp nhận không.
3. Kiểm tra silence hoặc inhibition có áp dụng không.
4. Duyệt route tree từ root, xác định route cha và route con đầu tiên khớp.
5. Kiểm tra thứ tự sibling route và continue.
6. Xác nhận receiver được chọn có tên đúng và đã khai báo.
7. Kiểm tra receiver integration, credential, endpoint và log delivery.
8. Kiểm tra fallback root receiver có nhận alert không.
9. Nếu alert vào fallback, xác minh team/service/severity label và cập nhật metadata hoặc route.
10. Chạy config validation và route tests sau khi sửa.
11. Gửi alert thử end-to-end và xác nhận người nhận acknowledge.
12. Ghi nguyên nhân và thêm test để tránh tái diễn.

Nếu page critical không được giao, dùng quy trình incident/escalation dự phòng của tổ chức. Không chờ đến lần alert tiếp theo mới xác minh receiver.

## 18. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Root receiver là mailbox không ai theo dõi | Alert không khớp route bị bỏ quên | Dùng central triage có owner và đo fallback rate |
| Route tổng quát đứng trước route chuyên biệt | Alert đến sai receiver | Sắp xếp route cụ thể trước |
| Receiver được tham chiếu nhưng chưa khai báo | Config validation thất bại | Kiểm tra receiver names trong pipeline |
| Team/severity labels không chuẩn hóa | Matcher không khớp | Dùng service catalog và schema labels |
| Bật continue không chủ đích | Gửi nhiều notification trùng | Chỉ dùng cho fan-out được thiết kế |
| Grouping chứa nhãn động | Quá nhiều notification group | Group theo service/cluster/team |
| Dùng silence để sửa routing | Alert tiếp tục bị định tuyến sai sau maintenance | Sửa route hoặc labels |
| Chỉ test route, không test integration | Cấu hình đúng nhưng notification không tới người | Test delivery end-to-end |
| Fallback rate không được theo dõi | Route lỗi kéo dài mà không ai nhận ra | Dashboard và alert cho fallback volume |

## 19. Checklist trước khi triển khai route và receiver

- [ ] Root route có receiver mặc định và receiver đó có owner theo dõi.
- [ ] Tất cả receiver được tham chiếu đều khai báo đúng tên.
- [ ] Mỗi receiver có integration, endpoint và credential được quản lý an toàn.
- [ ] Alert labels service/team/environment/severity được chuẩn hóa.
- [ ] Matcher trong route phản ánh đúng owner và mức phản hồi.
- [ ] Các route chuyên biệt đứng trước route tổng quát.
- [ ] continue chỉ bật khi cần fan-out rõ ràng.
- [ ] Route cha/con và cấu hình kế thừa đã được review.
- [ ] Alert thiếu hoặc không hợp lệ có fallback phù hợp.
- [ ] Grouping và thời gian gửi phù hợp với mức độ khẩn cấp.
- [ ] Root fallback rate và delivery failures được theo dõi.
- [ ] Config validation và route matching tests đã đạt.
- [ ] Đã kiểm thử receiver delivery, acknowledge và resolved notification.
- [ ] Có runbook xử lý alert sai receiver và receiver failure.

Một thiết kế Alertmanager đáng tin cậy bắt đầu từ labels rõ ràng, route tree có thứ tự và receiver được khai báo đầy đủ. Root receiver là tuyến mặc định bảo vệ những alert chưa được phân loại; route chuyên biệt đưa page và ticket đến đúng đội; kiểm thử end-to-end chứng minh notification thực sự tới được người có trách nhiệm.
