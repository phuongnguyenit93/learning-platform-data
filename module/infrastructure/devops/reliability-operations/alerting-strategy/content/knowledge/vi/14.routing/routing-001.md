# Thiết kế cây định tuyến theo dịch vụ, đội và môi trường

Một cảnh báo chỉ có ích khi đến đúng người, qua đúng kênh và với mức phản ứng phù hợp. Nếu alert production của checkout bị gửi vào kênh staging, đội trực có thể bỏ lỡ sự cố. Nếu mọi cảnh báo đều đi tới một receiver chung, người nhận phải tự tìm owner. Nếu một alert khớp nhiều nhánh route ngoài dự kiến, nó có thể tạo notification trùng hoặc bị chuyển tới đội không chịu trách nhiệm.

Trong module DEVOPS_ALERTING_STRATEGY, cây định tuyến của Alertmanager kết nối labels trên alert với receiver và chính sách notification. Thiết kế tốt bắt đầu từ mô hình sở hữu dịch vụ, phân tách môi trường, mức độ nghiêm trọng và phạm vi tác động. Sau đó mới tổ chức route cha/con, thứ tự matcher, group labels, thời gian gửi và tuyến dự phòng.

Bài học này tập trung vào cách thiết kế một cây định tuyến dễ hiểu, có fallback rõ ràng và có thể kiểm thử bằng các bộ labels đại diện. Mục tiêu là khi một alert firing, người vận hành có thể xác định vì sao nó đi tới receiver đó và đội nào cần hành động.

## 1. Routing trả lời câu hỏi ai nhận cảnh báo

Prometheus đánh giá rule và gửi alert tới Alertmanager. Alertmanager dùng labels để chọn route, gom nhóm, áp dụng inhibition hoặc silence rồi chuyển notification tới receiver. Routing không xác định alert có đúng hay không; nó quyết định nơi thông báo được gửi sau khi alert đã được tạo.

Một luồng xử lý đơn giản:

~~~text
Prometheus alert rule
        |
        v
Alert labels
(service, team, environment, severity, region)
        |
        v
Alertmanager route tree
        |
        +--> chọn receiver
        +--> chọn group_by và thời gian gửi
        +--> áp dụng inhibition / silence
        |
        v
Notification receiver
        |
        v
On-call / ticket / chat / email
~~~

Cây route cần trả lời được:

- Alert thuộc môi trường nào: production, staging hay development?
- Dịch vụ nào đang phát cảnh báo và đội nào sở hữu dịch vụ?
- Severity yêu cầu page, ticket hay chỉ thông báo?
- Alert có cần tách theo region hoặc failure domain không?
- Nếu không khớp route cụ thể, receiver mặc định nào sẽ tiếp nhận?
- Nếu receiver chính lỗi, có tuyến dự phòng hoặc cơ chế escalation nào?

Không nên xem receiver mặc định là một nơi để gửi mọi alert không rõ owner rồi bỏ qua. Nó phải có người hoặc quy trình chịu trách nhiệm rà soát alert không khớp, nếu không fallback chỉ biến lỗi định tuyến thành một hàng đợi không ai xử lý.

## 2. Bắt đầu từ mô hình sở hữu và chính sách phản ứng

Trước khi viết YAML, hãy lập bảng ánh xạ giữa dịch vụ, môi trường, đội và mức phản ứng. Đây là hợp đồng vận hành mà cây route sẽ thực thi.

Ví dụ:

| Môi trường | Dịch vụ / đội | Severity | Receiver | Phản ứng |
|---|---|---|---|---|
| production | checkout / payments | page | payments-oncall | Đánh thức on-call, xác nhận nhanh |
| production | identity / identity | page | identity-oncall | Đánh thức đội Identity |
| production | mọi service có owner | warning | service-ticket | Tạo ticket hoặc gửi kênh vận hành |
| staging | mọi service | page/warning | staging-chat | Thông báo trong kênh thử nghiệm |
| development | mọi service | mọi mức | dev-notifications | Không gọi lịch trực production |
| mọi môi trường | alert không có owner hợp lệ | mọi mức | routing-fallback | Rà soát và sửa metadata |

Bảng này chỉ là ví dụ. Mỗi tổ chức cần thống nhất severity vocabulary, giờ trực, SLA xác nhận, chính sách escalation và nơi lưu ticket. Một route chỉ đúng khi labels thực tế và danh sách receiver được duy trì cùng với ownership của dịch vụ.

Hãy xác định ai chịu trách nhiệm cho từng service trước khi tạo route. Nếu nhiều dịch vụ cùng thuộc một đội, có thể dùng một receiver chung. Nếu một service có nhiều đội phụ trách theo region hoặc chức năng, cần xác định dimension bổ sung có thể phân biệt được owner.

## 3. Chuẩn hóa labels làm đầu vào cho cây route

Alertmanager định tuyến dựa trên labels. Vì vậy, schema label phải ổn định và được gắn nhất quán trên alert instance.

Một bộ labels thường hữu ích:

| Label | Ý nghĩa | Ví dụ |
|---|---|---|
| service | Dịch vụ logic phát cảnh báo | checkout |
| team | Mã đội sở hữu | payments |
| environment | Môi trường | production |
| severity | Mức phản ứng | page, warning, info |
| region | Vùng phục vụ hoặc triển khai | ap-southeast-1 |
| cluster | Cụm hạ tầng | prod-asia-01 |
| route_group | Luồng nghiệp vụ | payment, login, search |

Ví dụ một alert:

~~~yaml
labels:
  service: checkout
  team: payments
  environment: production
  severity: page
  region: ap-southeast-1
~~~

Nên dùng giá trị có tập hữu hạn, quy ước thống nhất và không thay đổi theo từng lần triển khai. Không dùng pod UID, request ID, email, URL động hoặc giá trị tùy ý của người dùng làm label định tuyến.

Labels có thể đến từ kết quả PromQL, phần labels trong alert rule và external labels của Prometheus. Cần hiểu nguồn nào cung cấp từng giá trị, tránh một label bị định nghĩa ở nhiều nơi với ý nghĩa khác nhau. Đặc biệt, alert rule có thể ghi đè label cùng tên từ biểu thức; hãy kiểm tra output labels thực tế trước khi đưa vào route.

### Metadata bắt buộc

Các label dùng để định tuyến nên có quy định rõ về tính bắt buộc:

- Alert production phải có environment.
- Alert cần page phải có severity hợp lệ.
- Alert do một đội sở hữu phải có team hoặc service có thể ánh xạ tới owner.
- Alert cần phân vùng phải có region hoặc cluster hợp lệ.
- Giá trị label phải nằm trong vocabulary đã thống nhất.

Nếu label bị thiếu, route cụ thể có thể không khớp. Một route fallback sẽ nhận alert đó, nhưng đội vận hành vẫn cần phát hiện metadata lỗi và sửa tại nguồn. Không tự suy đoán team từ tên pod hoặc service nếu không có bảng ownership được quản lý.

## 4. Hiểu cấu trúc cây route của Alertmanager

Cấu hình route có một root route và có thể chứa các route con. Root route là điểm bắt đầu cho mọi alert, cần có receiver mặc định và không được đặt matcher để lọc riêng một nhóm alert.

Ví dụ tối giản:

~~~yaml
route:
  receiver: platform-fallback
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'environment="production"'
      receiver: production-default

    - matchers:
        - 'environment="staging"'
      receiver: staging-chat
~~~

Alert được đánh giá từ root xuống các route con. Một route con chỉ được xét nếu route cha đã khớp. Khi route con khớp, Alertmanager tiếp tục đi sâu vào các route con của nó nếu có. Nếu không có route con nào phù hợp, cấu hình của route hiện tại được áp dụng.

Các thuộc tính như receiver, group_by, group_wait, group_interval và repeat_interval có thể được kế thừa từ route cha nếu route con không ghi đè. Vì vậy, route cha có thể định nghĩa chính sách chung, còn route con chỉ cần khai báo phần khác biệt.

Một route con không khai báo receiver sẽ dùng receiver kế thừa từ cha. Điều này hữu ích khi một nhánh chỉ muốn thay group_by hoặc thời gian gửi. Tuy nhiên, để tránh hiểu nhầm, hãy giữ cấu trúc cây ngắn và ghi rõ receiver tại các nhánh có chính sách gửi riêng.

## 5. Thứ tự route và ý nghĩa của continue

Thứ tự route con rất quan trọng khi các matcher có thể chồng lấn. Theo mặc định, sau khi một route con khớp, Alertmanager không tiếp tục xét các route anh em tiếp theo ở cùng cấp. Nếu route đó có `continue: true`, quá trình xét các route cùng cấp được tiếp tục.

Hãy đặt các route cụ thể trước route tổng quát. Ví dụ, route riêng cho checkout nên nằm trước route page chung của production.

~~~yaml
route:
  receiver: platform-fallback
  routes:
    - matchers:
        - 'environment="production"'
      receiver: production-default
      routes:
        - matchers:
            - 'service="checkout"'
            - 'severity="page"'
          receiver: checkout-oncall

        - matchers:
            - 'team="payments"'
            - 'severity="page"'
          receiver: payments-oncall

        - matchers:
            - 'severity="page"'
          receiver: platform-oncall
~~~

Ở nhánh production, một alert checkout page khớp route checkout-oncall trước. Vì route này không đặt continue true, các route anh em tiếp theo không được xét cho alert đó. Alert page khác của production có thể rơi vào route page chung.

Nếu một alert cần gửi tới nhiều receiver, có thể dùng continue có chủ đích:

~~~yaml
route:
  receiver: platform-fallback
  routes:
    - matchers:
        - 'environment="production"'
        - 'severity="page"'
      receiver: service-oncall
      continue: true

    - matchers:
        - 'environment="production"'
        - 'severity="page"'
      receiver: incident-coordination
~~~

Trong ví dụ, alert production/page có thể được gửi tới cả service-oncall và incident-coordination. Điều này tạo nhiều notification có chủ đích; hãy xác nhận cả hai receiver đều cần nhận cùng alert và không tạo hai incident độc lập. Nếu không cần gửi nhiều nơi, đừng bật continue chỉ để “chắc chắn” alert được xử lý.

Không dùng continue để bù cho một cây route khó hiểu. Trước khi thêm, hãy mô tả rõ alert nào cần đi qua nhiều nhánh, vì sao cần nhiều receiver và hệ thống nhận sẽ deduplicate như thế nào.

## 6. Thiết kế cây theo thứ tự môi trường, đội và severity

Một cấu trúc dễ quản lý thường chia theo môi trường trước, sau đó theo owner/service và cuối cùng là severity hoặc loại xử lý. Ví dụ:

~~~yaml
route:
  receiver: routing-fallback
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

  routes:
    - matchers:
        - 'environment="production"'
      receiver: production-default
      routes:
        - matchers:
            - 'team="payments"'
            - 'severity="page"'
          receiver: payments-oncall
          group_by: ["alertname", "service", "region"]
          group_wait: 10s
          group_interval: 2m
          repeat_interval: 1h

        - matchers:
            - 'team="identity"'
            - 'severity="page"'
          receiver: identity-oncall
          group_by: ["alertname", "service", "region"]
          group_wait: 10s

        - matchers:
            - 'severity="warning"'
          receiver: production-tickets

    - matchers:
        - 'environment="staging"'
      receiver: staging-chat
      group_wait: 2m
      group_interval: 10m
      repeat_interval: 8h

    - matchers:
        - 'environment="development"'
      receiver: dev-notifications
~~~

Cấu hình này thể hiện một số quyết định:

- Root route có receiver fallback cho alert không khớp nhánh cụ thể.
- Production được tách khỏi staging và development.
- Page của Payments và Identity đi tới lịch trực tương ứng.
- Warning production đi tới ticket receiver.
- Staging và development không đánh thức lịch trực production.
- Checkout/Payments có chính sách grouping và thời gian gửi riêng.

Ví dụ chỉ là khung tham khảo. Nếu một service chưa có team label hoặc severity không nằm trong vocabulary, alert sẽ không khớp route chuyên biệt và có thể đi tới receiver kế thừa hoặc fallback. Cần có kiểm tra metadata để tránh trường hợp đó bị bỏ qua.

## 7. Khi nào định tuyến theo service, khi nào theo team?

Service và team là hai chiều khác nhau:

- Service xác định hệ thống hoặc chức năng có SLI/SLO.
- Team xác định người chịu trách nhiệm xử lý.
- Một team có thể sở hữu nhiều service.
- Một service có thể có nhiều nhóm xử lý theo vùng hoặc thành phần.

Có thể chọn một trong hai hướng:

**Định tuyến trực tiếp theo team:** phù hợp khi alert luôn có team label đáng tin cậy và ownership được quản lý tập trung. Cây route gọn hơn khi số đội tăng.

**Định tuyến theo service:** phù hợp khi muốn ánh xạ service sang owner trong Alertmanager hoặc khi service có chính sách riêng. Tuy nhiên, cây route có thể dài nếu phải khai báo từng service.

Một mô hình kết hợp thường thực tế: dùng service-specific route cho ngoại lệ quan trọng, sau đó dùng team route chung cho phần còn lại. Ví dụ checkout cần receiver Payments với group_by theo region, trong khi các service khác thuộc Payments dùng receiver chung.

Không nên để service label và team label mâu thuẫn. Nếu service=checkout nhưng team=identity, cần xác định route nào có quyền ưu tiên và phát hiện metadata sai. Một route cụ thể theo service đặt trước route tổng quát theo team có thể xử lý ngoại lệ, nhưng cần có test chứng minh.

## 8. Tách production và non-production rõ ràng

Môi trường thường quyết định kênh nhận và mức phản ứng. Một alert staging không nên vô tình tới receiver production chỉ vì nó có severity page. Ngược lại, một alert production thiếu environment không được âm thầm gửi vào kênh phát triển.

Các nguyên tắc:

- Đặt matcher environment ở nhánh cấp cao.
- Định nghĩa receiver riêng cho production, staging và development.
- Có fallback cho environment thiếu hoặc không hợp lệ.
- Không để route staging kế thừa receiver page production.
- Dùng vocabulary chuẩn như production, staging, development.
- Kiểm tra external labels và alert rule labels để tránh giá trị môi trường bị ghi đè.

Có thể tạo route riêng cho alert thiếu environment nếu hệ thống có cách biểu diễn rõ. Tuy nhiên, matcher trên giá trị rỗng có thể khớp cả label bị thiếu; cần hiểu semantics matcher và kiểm thử trước khi áp dụng. Một cách bền vững hơn là kiểm tra metadata tại nguồn và có dashboard/cảnh báo riêng cho alert không có environment.

Nếu các môi trường dùng Alertmanager độc lập, việc phân tách ở hạ tầng có thể là lớp bảo vệ bổ sung. Dù vậy, labels và route vẫn cần nhất quán để notification tới đúng nơi.

## 9. Chọn receiver và thiết kế fallback

Receiver là tên cấu hình cho một hoặc nhiều integration gửi notification. Tên receiver nên phản ánh mục đích vận hành, ví dụ payments-oncall, production-tickets, staging-chat hoặc routing-fallback.

Một ví dụ khai báo receiver:

~~~yaml
receivers:
  - name: routing-fallback
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/routing-fallback-url
        send_resolved: true

  - name: payments-oncall
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/payments-oncall-url
        send_resolved: true

  - name: identity-oncall
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/identity-oncall-url
        send_resolved: true

  - name: production-tickets
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/production-ticket-url
        send_resolved: true

  - name: staging-chat
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/staging-chat-url
        send_resolved: true

  - name: dev-notifications
    webhook_configs:
      - url_file: /etc/alertmanager/secrets/dev-notifications-url
        send_resolved: true
~~~

Các đường dẫn URL file chỉ là ví dụ; cần xác nhận integration và trường cấu hình được hỗ trợ bởi phiên bản Alertmanager đang chạy. Không commit webhook URL, token hoặc credential trực tiếp vào repository. Dùng secret store, file secret được mount hoặc cơ chế quản lý credential của nền tảng.

Fallback receiver cần có owner và quy trình rà soát. Một alert rơi vào fallback có thể do team label thiếu, service mới chưa được thêm route hoặc severity sai chính tả. Hãy theo dõi số alert vào fallback và xử lý metadata/route, thay vì để fallback trở thành nơi nhận mặc định lâu dài cho mọi loại alert.

## 10. Thiết kế group_by phù hợp với receiver

Routing quyết định receiver; grouping quyết định alert nào được gom thành notification group trong route. Hai phần này nên được thiết kế cùng nhau.

Ví dụ:

- On-call theo service và region: group_by có thể gồm alertname, service, region.
- Kênh ticket theo service: group_by có thể gồm alertname, service, environment.
- Kênh nền tảng nhận nhiều service: group_by có thể gồm alertname, team hoặc cluster nếu những chiều đó giúp người nhận xử lý.
- Một notification tổng hợp toàn hệ thống: chỉ dùng khóa rộng khi template vẫn liệt kê rõ từng service và phạm vi.

Không nên group theo pod, container ID hoặc request ID nếu chúng tạo quá nhiều notification. Ngược lại, bỏ region khi đội trực cần failover theo vùng có thể làm mất thông tin quan trọng.

Group labels phải tồn tại trong alert output. Nếu PromQL đã tổng hợp bỏ region, việc thêm region vào group_by không thể khôi phục nó. Kiểm tra label đầu ra trước khi kiểm thử route.

## 11. Điều chỉnh thời gian gửi theo mức phản ứng

Các thuộc tính thời gian thường được kế thừa từ route cha và có thể ghi đè ở route con:

- `group_wait`: thời gian chờ trước notification đầu tiên của một group mới.
- `group_interval`: khoảng chờ trước notification cập nhật tiếp theo khi group thay đổi.
- `repeat_interval`: khoảng thời gian nhắc lại nếu group vẫn firing.

Ví dụ, page production có thể dùng group_wait ngắn để thông báo nhanh; staging có thể chờ lâu hơn để gom nhiều alert thử nghiệm. Tuy nhiên, các thời gian này không thay thế `for` của Prometheus. Tổng độ trễ còn gồm scrape interval, rule evaluation interval, thời gian Pending, group_wait và độ trễ receiver.

Không nên đặt repeat_interval quá ngắn khiến người trực nhận lặp thông báo mà không có thông tin mới. Cũng không nên đặt quá dài nếu một page vẫn firing và cần nhắc lại theo chính sách. Chọn thời gian dựa trên severity, khả năng acknowledgement và cơ chế escalation.

## 12. Định tuyến theo severity mà không làm mất owner

Severity thường quyết định kênh và tốc độ phản ứng, còn team/service quyết định ai sở hữu vấn đề. Cây route cần kết hợp cả hai.

Ví dụ:

~~~yaml
routes:
  - matchers:
      - 'team="payments"'
      - 'severity="page"'
    receiver: payments-oncall

  - matchers:
      - 'team="payments"'
      - 'severity="warning"'
    receiver: payments-ticket

  - matchers:
      - 'team="payments"'
      - 'severity="info"'
    receiver: payments-chat
~~~

Nếu alert có severity=page nhưng thiếu team, nó không khớp nhánh Payments. Fallback phải tiếp nhận và giúp phát hiện lỗi metadata. Không nên định tuyến mọi page thiếu owner vào một lịch trực ngẫu nhiên.

Hãy dùng một vocabulary severity hữu hạn và được kiểm tra. Ví dụ page, warning, info. Không trộn critical, urgent, P1 và page nếu không có ánh xạ chính thức. Một label severity sai chính tả có thể khiến alert đi vào route mặc định hoặc receiver không phù hợp.

## 13. Route nhiều receiver và tránh gửi trùng

Một số cảnh báo cần tới cả đội sở hữu và nhóm điều phối sự cố. Có thể sử dụng continue ở route phù hợp hoặc một integration receiver có nhiều cấu hình gửi. Quyết định này cần phân biệt:

- Gửi cùng một alert tới hai kênh của cùng một đội.
- Gửi tới đội sở hữu và nhóm incident coordination.
- Gửi tới on-call và tạo ticket đồng thời.
- Gửi tới receiver dự phòng khi receiver chính lỗi.

`continue: true` cho phép tiếp tục xét các route anh em sau khi route hiện tại khớp. Nó không phải cơ chế failover nếu receiver chính thất bại. Nếu cần hai nhóm nhận cùng alert, cấu hình rõ cả hai route và bảo đảm receiver xử lý notification trùng có chủ đích. Nếu cần fallback khi receiver không phản hồi, dùng cơ chế escalation/notification policy của hệ thống nhận hoặc nền tảng on-call phù hợp.

Không giả định Alertmanager tự chuyển sang route anh em khi webhook receiver lỗi. Routing được xác định từ labels và cây route; retry và lỗi giao nhận là vấn đề khác với chọn route.

## 14. Lịch hoạt động và maintenance window

Alertmanager hỗ trợ active time intervals và mute time intervals trên route trong các phiên bản có tính năng này. Chúng điều khiển thời điểm route được phép gửi notification hoặc bị tạm mute; chúng không thay đổi trạng thái alert và không thay thế silence cho một đợt bảo trì cụ thể.

Ví dụ về mặt ý tưởng:

~~~yaml
time_intervals:
  - name: business-hours
    time_intervals:
      - weekdays: ["monday:friday"]
        times:
          - start_time: "09:00"
            end_time: "17:00"
        location: "Asia/Ho_Chi_Minh"

route:
  receiver: production-tickets
  routes:
    - matchers:
        - 'severity="warning"'
      receiver: business-hours-ticket
      active_time_intervals:
        - business-hours
~~~

Cấu hình thời gian phải được kiểm tra theo schema của phiên bản Alertmanager và múi giờ vận hành. Không đặt lịch giờ làm việc cho page critical nếu chính sách yêu cầu on-call 24/7. Nếu route không active, cần hiểu notification sẽ được xử lý theo semantics của phiên bản và cấu hình; không dùng lịch để che một page cần phản ứng ngay.

Với bảo trì cụ thể, silence có matcher và endsAt rõ thường phù hợp hơn một mute interval lặp lại. Hãy tránh tạo lịch mute quá rộng làm suppression cảnh báo độc lập.

## 15. Các lỗi thường gặp khi thiết kế cây route

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Root route không có receiver phù hợp | Alert không có nơi nhận mặc định | Đặt fallback receiver có owner |
| Route production và staging chồng lấn | Alert đi nhầm kênh hoặc gửi nhiều nơi | Tách nhánh environment rõ ràng |
| Route tổng quát đặt trước route cụ thể | Nhánh chuyên biệt không được xét | Đặt route cụ thể trước route catch-all |
| Dùng continue không có chủ đích | Một alert đi qua nhiều receiver và tạo notification/incident trùng | Chỉ bật khi cần nhiều nơi nhận |
| Thiếu team/service label | Route owner không khớp | Chuẩn hóa metadata và theo dõi fallback |
| Severity vocabulary không thống nhất | Page có thể rơi vào default route | Dùng tập giá trị chuẩn và kiểm tra rule |
| Group_by quá rộng | Nhiều tình huống khác nhau bị gom | Thêm service/region/alertname khi cần |
| Group_by quá chi tiết | Quá nhiều notification | Loại pod/instance nếu không có hành động riêng |
| Cho rằng continue là failover | Receiver lỗi nhưng không có tuyến thay thế | Dùng retry/escalation ở lớp receiver hoặc on-call |
| Không kiểm thử route tree | Matcher hợp lệ nhưng chọn sai receiver | Test bằng bộ labels đại diện trước rollout |

Một cây route tốt không nhất thiết phải có nhiều cấp. Mỗi cấp cần biểu diễn một quyết định thực: môi trường, owner, severity hoặc phạm vi xử lý. Nếu một route không thay đổi receiver, group policy hoặc thời gian gửi, hãy xem xét liệu nó có cần thiết hay không.

## 16. Kiểm thử route bằng bộ labels đại diện

Trước khi triển khai, tạo test cases cho những tình huống phổ biến và các trường hợp biên:

| Bộ labels | Receiver kỳ vọng | Lý do |
|---|---|---|
| production, checkout, payments, page | payments-oncall | Page của dịch vụ thanh toán |
| production, identity, identity, page | identity-oncall | Page của dịch vụ Identity |
| production, checkout, payments, warning | production-tickets hoặc payments-ticket theo policy | Warning không cần đánh thức page |
| staging, checkout, payments, page | staging-chat | Không gửi page staging tới on-call production |
| development, identity, identity, warning | dev-notifications | Thông báo môi trường phát triển |
| production, service mới, team hợp lệ, page | Receiver team hoặc fallback theo thiết kế | Xác nhận service chưa có route riêng |
| production, checkout, team thiếu, page | routing-fallback | Metadata không đầy đủ |
| environment thiếu, severity page | routing-fallback | Không suy đoán môi trường |

Kiểm tra cả trường hợp nhiều route cùng khớp để xác minh continue. Nếu alert phải đi tới hai receiver, test cần xác nhận cả hai nhận được notification và không tạo incident ngoài dự kiến.

Có thể dùng công cụ Alertmanager:

~~~bash
amtool check-config alertmanager.yml
amtool config routes show --config.file=alertmanager.yml
amtool config routes test --config.file=alertmanager.yml service=checkout team=payments environment=production severity=page
~~~

Cú pháp và flags cần đối chiếu với phiên bản amtool đang triển khai. Route test nên được chạy với nhiều bộ labels, không chỉ một alert mẫu. Kiểm tra cả receiver, group labels và thời gian gửi được kế thừa hoặc ghi đè.

## 17. Rollout và theo dõi thay đổi routing

Một thay đổi cây route có thể ảnh hưởng đồng thời nhiều dịch vụ. Hãy triển khai theo từng bước:

1. Ghi lại cây route hiện tại, receiver và chính sách thời gian.
2. Kiểm kê labels đang được phát bởi alert rules.
3. Xây bảng ownership và receiver đích.
4. Viết route mới, đặt fallback và kiểm tra matcher overlap.
5. Chạy amtool check-config và route tests trong staging.
6. Gửi alert thử nghiệm tới receiver thử nghiệm.
7. Triển khai cấu hình theo cơ chế reload được hỗ trợ.
8. Theo dõi alert tới receiver nào, số lượng fallback, notification failures và acknowledgement.
9. Mở rộng theo service hoặc môi trường sau khi kết quả đúng.
10. Giữ bản cấu hình trước đó và quy trình rollback đã kiểm tra.

Sau rollout, theo dõi:

- Số alert đi vào fallback.
- Số notification tới từng receiver.
- Alert page không được acknowledgement đúng hạn.
- Notification gửi trùng do route overlap hoặc continue.
- Alert staging/development đi nhầm receiver production.
- Các service không có owner hoặc team label không hợp lệ.
- Thời gian từ firing đến notification và acknowledgement.

Nếu alert production đi sai nơi, ưu tiên khôi phục route đã biết hoạt động và kiểm tra labels thực tế. Không chỉnh sửa hàng loạt alert rule chỉ để làm route mới khớp nếu chưa hiểu nguồn metadata.

## 18. Checklist review cây định tuyến

Trước khi chấp nhận cấu hình, hãy xác nhận:

- Root route có receiver mặc định và không có matcher lọc riêng?
- Mỗi môi trường có nhánh và receiver phù hợp?
- Service/team ownership có nguồn chuẩn và được cập nhật?
- Severity dùng vocabulary thống nhất?
- Route cụ thể đứng trước route tổng quát?
- continue chỉ được bật khi cần nhiều receiver?
- Fallback có owner và được theo dõi?
- Group_by giữ đủ service/region/alertname nhưng không tạo cardinality quá lớn?
- Thời gian group_wait/group_interval/repeat_interval phù hợp với mức phản ứng?
- Lịch active/mute không che page cần xử lý 24/7?
- Secret của receiver được quản lý ngoài file cấu hình công khai?
- Đã kiểm tra route tree và test nhiều bộ labels?
- Đã thử notification thực tế và xác nhận đúng đội?
- Có kế hoạch rollback và người chịu trách nhiệm sau triển khai?

Cây định tuyến là bản đồ trách nhiệm của hệ thống cảnh báo. Khi môi trường, dịch vụ, đội và severity được chuẩn hóa; route được sắp xếp theo mức cụ thể; fallback có người tiếp nhận; và mọi nhánh được kiểm thử bằng labels thực tế, cảnh báo sẽ đến đúng nơi với mức phản ứng phù hợp. Điều đó giúp người trực bắt đầu xử lý nhanh hơn, giảm thông báo sai kênh và duy trì trách nhiệm rõ ràng khi hệ thống mở rộng.
