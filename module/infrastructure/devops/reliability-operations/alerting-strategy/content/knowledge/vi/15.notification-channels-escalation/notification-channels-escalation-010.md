# Xác định hành vi khi toàn bộ kênh chính bị gián đoạn

Một cảnh báo chỉ hữu ích khi nó đến được người có thể hành động. Một rule có thể phát hiện sự cố chính xác, Alertmanager có thể tạo notification đúng nội dung, nhưng nếu dịch vụ chat, nhà cung cấp paging, email gateway hoặc mạng di động bị gián đoạn thì đội trực vẫn có thể không nhận được thông tin. Tình huống nguy hiểm hơn xảy ra khi chính hệ thống thông báo gặp lỗi mà không có cảnh báo độc lập để phát hiện.

Vì vậy, thiết kế alerting cần xem đường truyền thông báo là một phần của hệ thống vận hành. Cần biết thông báo đi qua những thành phần nào, thành phần nào có thể hỏng cùng nhau, cách phát hiện việc gửi thất bại, kênh dự phòng nào thực sự độc lập và ai có trách nhiệm chuyển sang phương án khẩn cấp.

Trong **DEVOPS_ALERTING_STRATEGY**, bài học này tập trung vào tình huống kênh chính không còn khả dụng, cách xây dựng fallback, escalation khi không có acknowledgement và cách diễn tập để xác nhận người trực vẫn nhận được cảnh báo.

## 1. Xem toàn bộ đường truyền thông báo như một chuỗi phụ thuộc

Một notification thường đi qua nhiều bước:

1. Hệ thống metric hoặc event phát hiện điều kiện bất thường.
2. Alert rule được đánh giá và tạo alert instance.
3. Alertmanager hoặc hệ thống quản lý cảnh báo nhận alert.
4. Route chọn receiver theo service, owner, environment và severity.
5. Integration gửi payload tới provider như paging, chat, email hoặc webhook.
6. Provider chuyển tiếp qua ứng dụng, mạng hoặc thiết bị.
7. Người trực nhận thông báo, mở incident và xác nhận đã tiếp nhận.

Mỗi bước có thể thất bại theo cách khác nhau. Rule có thể không được đánh giá vì Prometheus ngừng hoạt động; Alertmanager có thể không truy cập được; webhook có thể trả lỗi; provider có thể nhận payload nhưng không gửi push; thiết bị có thể mất mạng; người trực có thể nhận được nhưng không acknowledgement.

Đừng coi trạng thái “API trả HTTP 200” là bằng chứng người trực đã nhận được cảnh báo. Nó có thể chỉ xác nhận một bước trung gian đã nhận yêu cầu. Cần phân biệt trạng thái của từng đoạn trong chuỗi.

### Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Bằng chứng phù hợp |
|---|---|---|
| Alert chưa được tạo | Rule hoặc nguồn dữ liệu không phát hiện/không đánh giá được | Rule evaluation, scrape health, dữ liệu metric |
| Notification chưa được tạo | Alert có nhưng route hoặc pipeline không tạo thông báo | Alertmanager state, route matching, notification logs |
| Provider không nhận | Yêu cầu gửi tới provider thất bại | HTTP response, timeout, API error, delivery log |
| Provider đã nhận nhưng chưa giao | Provider chấp nhận nhưng chưa chuyển tới thiết bị hoặc kênh cuối | Provider delivery status, queue, receipt |
| Đã giao nhưng chưa acknowledgement | Người trực có thể đã thấy nhưng chưa xác nhận | Delivery receipt và acknowledgement event |
| Đã acknowledgement | Có người nhận trách nhiệm phản hồi | On-call/incident system ghi nhận ack |

Các trạng thái này cần được theo dõi riêng để runbook chọn đúng hành động. Retry một webhook không giải quyết được trường hợp điện thoại của người trực mất sóng; gọi người trực không khắc phục được trường hợp Prometheus không tạo alert.

## 2. Xác định kênh chính và kênh dự phòng

Mỗi loại cảnh báo cần một kênh chính phù hợp với mức độ khẩn cấp và một phương án dự phòng đủ tin cậy. Kênh dự phòng phải được chọn theo khả năng hoạt động khi kênh chính gặp lỗi.

| Kênh | Điểm mạnh | Rủi ro thường gặp | Vai trò phù hợp |
|---|---|---|---|
| Paging app / push notification | Có lịch trực, acknowledgement và escalation | Push bị chặn, ứng dụng lỗi, mất Internet hoặc provider gián đoạn | Kênh chính cho page nếu có SLA và theo dõi |
| Voice call / PSTN | Có thể đến thiết bị không mở ứng dụng chat | Nhà mạng, SIM, vùng phủ sóng hoặc tổng đài lỗi | Dự phòng cho cảnh báo khẩn |
| SMS | Phổ biến, ít phụ thuộc ứng dụng chat | Trễ, lọc tin, giới hạn vùng và phụ thuộc nhà mạng | Kênh dự phòng hoặc xác nhận |
| Email | Dễ lưu vết, hỗ trợ nội dung dài | Hộp thư, spam filter, mail gateway hoặc SSO lỗi | Ticket, digest hoặc thông báo không khẩn |
| Chat / collaboration | Trao đổi và phối hợp nhanh | SaaS outage, đăng nhập, mạng hoặc bot integration lỗi | Phối hợp incident, không nên là kênh duy nhất cho page |
| Webhook / incident platform | Có thể tạo incident và workflow | Token hết hạn, API lỗi, queue hoặc provider lỗi | Tự động hóa và điều phối |
| Out-of-band phone tree | Có thể hoạt động độc lập với hệ thống chat | Danh bạ cũ, thiếu người dự phòng, thao tác thủ công | Phương án khẩn cấp khi các kênh tự động thất bại |

Không phải mọi kênh khác tên đều độc lập. Ví dụ, chat và email có thể cùng phụ thuộc một identity provider; paging app và chat app có thể cùng phụ thuộc Internet trên điện thoại; SMS và voice có thể cùng phụ thuộc một nhà mạng. Khi chọn dự phòng, hãy xác định các điểm lỗi chung.

### Kênh chính và kênh dự phòng theo mức phản ứng

Một quy ước tham khảo:

| Mức phản ứng | Kênh chính | Dự phòng |
|---|---|---|
| Page / khẩn cấp | Paging app hoặc voice call qua on-call provider | SMS hoặc gọi trực tiếp theo phone tree độc lập |
| Ticket / cần xử lý sớm | Incident platform hoặc ticket queue | Email tới nhóm sở hữu và dashboard theo dõi |
| Warning / theo dõi | Chat đội và dashboard | Email digest hoặc backlog |
| Thông tin | Dashboard hoặc bản tin | Lưu trong incident/change record |

Mapping thực tế phải dựa trên chính sách trực, thời gian phản hồi cam kết và khả năng của từng provider. Với cảnh báo khẩn, không nên để một kênh chat duy nhất quyết định việc người trực có được đánh thức hay không.

## 3. Kiểm tra tính độc lập của kênh dự phòng

Một kênh dự phòng chỉ hữu ích nếu nó không bị ảnh hưởng bởi cùng nguyên nhân với kênh chính. Hãy lập sơ đồ phụ thuộc cho từng đường gửi.

Ví dụ, hai đường gửi có thể trông độc lập ở cấp ứng dụng nhưng cùng phụ thuộc:

- Cùng một Internet gateway hoặc DNS resolver.
- Cùng một identity provider hoặc tài khoản SSO.
- Cùng một cloud region hoặc control plane.
- Cùng một nhà cung cấp notification ở phía sau.
- Cùng một điện thoại, SIM hoặc thiết bị của người trực.
- Cùng một secret store hoặc credential rotation job.

### Ví dụ ma trận failure domain

| Đường gửi | Provider | Mạng cuối | Xác thực | Điểm lỗi chung cần xem |
|---|---|---|---|---|
| Chat bot | Collaboration SaaS | Internet | SSO / bot token | SaaS, DNS, SSO |
| Paging push | On-call SaaS | Internet / push service | App token | Provider, push service, thiết bị |
| SMS | SMS gateway | Nhà mạng di động | API key | SMS provider, carrier |
| Voice call | Voice provider | PSTN / carrier | API credential | Voice provider, carrier |
| Phone tree | Danh bạ và người điều phối | Mạng điện thoại | Danh bạ/quy trình | Danh bạ cũ, carrier, thiếu người thay thế |

Nếu chat và paging cùng ngừng do DNS hoặc identity provider, SMS/voice qua provider độc lập có thể là dự phòng tốt hơn. Nhưng nếu SMS và voice cùng đi qua một gateway, chúng không phải hai failure domain riêng. Ghi lại giả định và kiểm tra bằng diễn tập thực tế.

## 4. Phát hiện kênh chính bị gián đoạn

Không thể kích hoạt fallback nếu hệ thống không biết kênh chính đã lỗi. Cần theo dõi cả khả năng gọi API lẫn kết quả giao thông báo.

Các tín hiệu hữu ích:

- Tỷ lệ lỗi API của provider.
- Số lần timeout, retry và độ trễ gửi.
- Tuổi của notification cũ nhất trong hàng đợi.
- Số notification đang pending hoặc dead-letter.
- Tỷ lệ delivery receipt thành công.
- Tỷ lệ acknowledgement trong thời gian mục tiêu.
- Heartbeat/canary alert đi qua cùng pipeline như alert thật.
- Trạng thái provider, webhook và credential.

Một health check chỉ gọi endpoint trạng thái của provider có thể thành công trong khi luồng gửi notification thực tế bị lỗi. Nên có canary end-to-end: tạo một cảnh báo kiểm thử, gửi qua kênh, xác nhận thiết bị hoặc hộp thư kiểm thử nhận được và ghi nhận receipt. Canary phải được đánh dấu rõ để không bị hiểu là sự cố thật.

### Phân biệt provider outage và không có người acknowledgement

Hai tình huống cần hành động khác nhau:

- **Delivery failure:** provider không nhận hoặc không chuyển thông báo. Kích hoạt retry có giới hạn và chuyển sang kênh dự phòng.
- **No acknowledgement:** thông báo có thể đã tới nhưng chưa có người nhận trách nhiệm. Kích hoạt escalation tới người trực tiếp theo hoặc incident coordinator.

Không đợi hết thời gian acknowledgement mới chuyển kênh nếu đã có bằng chứng provider đang lỗi. Ngược lại, không kết luận provider outage chỉ vì một người chưa bấm acknowledgement; cần xem delivery receipt và thử đường gửi.

## 5. Thiết kế hành vi khi kênh chính lỗi

Một chính sách fallback nên xác định rõ điều kiện kích hoạt, hành động, giới hạn retry, kênh thay thế và người chịu trách nhiệm.

Ví dụ luồng:

~~~text
Alert firing
    |
    v
Primary channel send
    |
    +-- Delivery accepted and acknowledged --> Continue incident workflow
    |
    +-- Provider/API failure
    |       |
    |       v
    |   Retry within bounded policy
    |       |
    |       +-- Recovered --> Record delivery and continue
    |       |
    |       +-- Still failing --> Send via independent fallback
    |                                  |
    |                                  v
    |                             Notify on-call / duty manager
    |
    +-- Delivered but no acknowledgement
            |
            v
        Escalate to next on-call level
            |
            v
        If no response, invoke phone tree / incident commander
~~~

### Điều kiện kích hoạt fallback

Có thể kích hoạt fallback khi:

- API gửi trả lỗi liên tục hoặc timeout vượt ngưỡng.
- Notification không được provider chấp nhận trong thời gian quy định.
- Queue notification tăng và tuổi thông báo vượt giới hạn.
- Canary end-to-end thất bại ở kênh chính.
- Provider công bố sự cố ảnh hưởng trực tiếp tới delivery.

Nên dùng nhiều bằng chứng nếu có thể. Một lỗi đơn lẻ có thể do mạng tạm thời. Tuy nhiên, với page nghiêm trọng, không nên retry quá lâu trước khi dùng đường dự phòng. Ngưỡng cụ thể cần được định nghĩa theo mục tiêu thời gian thông báo.

### Giới hạn retry và chống gửi trùng

Retry vô hạn có thể làm hàng đợi tắc và tạo notification trùng khi provider phục hồi. Chính sách nên có:

- Số lần retry tối đa hoặc thời gian retry tối đa.
- Backoff tăng dần và jitter nếu provider hỗ trợ.
- Idempotency key hoặc incident/alert ID ổn định khi gửi lại.
- Ghi nhận trạng thái từng lần gửi và provider response.
- Dead-letter hoặc hàng đợi lỗi để điều tra sau khi quá số lần thử.
- Quy tắc ngừng retry khi notification đã được xác nhận.

Fallback cần dùng cùng incident ID để người nhận biết các thông báo qua nhiều kênh thuộc một sự cố. Tránh tạo incident mới mỗi lần đổi kênh.

## 6. Hiểu giới hạn của Alertmanager và cấu hình route

Alertmanager quản lý grouping, inhibition, silence và gửi notification tới các receiver đã cấu hình. Receiver có thể chứa một hoặc nhiều integration. Tuy nhiên, việc có hai receiver hoặc dùng continue=true không tự tạo ra cơ chế “thử kênh A, nếu delivery thất bại mới dùng kênh B”.

continue=true điều khiển việc tiếp tục xét các sibling route phù hợp sau khi route hiện tại khớp. Nó thường tạo fan-out tới nhiều nhánh; nó không phải điều kiện kiểm tra delivery của receiver trước khi chọn nhánh tiếp theo.

Tương tự, Alertmanager có thể retry notification theo hành vi của phiên bản và integration khi gửi thất bại, nhưng route tree không phải một bộ điều phối failover theo acknowledgement. Cần xác minh hành vi retry cụ thể của phiên bản đang dùng và xây dựng fallback delivery/escalation ở notification gateway hoặc on-call platform nếu cần điều kiện theo trạng thái giao nhận.

### Ví dụ fan-out có chủ đích

~~~yaml
route:
  receiver: operations-default
  routes:
    - matchers:
        - severity="page"
        - environment="production"
      receiver: primary-oncall
      continue: true
    - matchers:
        - severity="page"
        - environment="production"
      receiver: secondary-notification
~~~

Ví dụ trên gửi tới cả hai nhánh phù hợp theo semantics route và receiver. Nó có thể phù hợp khi chính sách muốn đồng thời gửi paging và một bản ghi vào incident channel. Nó không có nghĩa secondary chỉ chạy sau khi primary thất bại.

### Ví dụ dùng một gateway để quản lý failover

~~~yaml
receivers:
  - name: oncall-notification-gateway
    webhook_configs:
      - url: https://notify-gateway.example.invalid/alerts
        send_resolved: true
~~~

Gateway có thể nhận alert group, áp dụng retry, kiểm tra delivery receipt, gửi qua provider chính và chuyển sang provider dự phòng khi điều kiện được thỏa mãn. Endpoint ở đây chỉ là địa chỉ minh họa. Gateway phải được triển khai với HA, queue bền vững, xác thực, idempotency và giám sát độc lập. Nếu gateway là một điểm lỗi đơn, nó chỉ chuyển rủi ro từ provider sang gateway.

## 7. Escalation khi đã gửi nhưng không có acknowledgement

Delivery và acknowledgement là hai mốc khác nhau. Một thông báo được provider chấp nhận chưa có nghĩa người trực đã nhận trách nhiệm. Escalation policy cần nêu rõ:

- Ai là người nhận đầu tiên theo lịch trực?
- Sau bao lâu không acknowledgement thì chuyển cấp?
- Chuyển tới primary tiếp theo, secondary, team lead hay duty manager?
- Khi nào cần incident commander?
- Nếu cả provider chính và provider dự phòng lỗi, ai khởi động phone tree?
- Ai xác nhận rằng có người đang điều phối sự cố?

Ví dụ escalation ladder:

| Mốc | Điều kiện | Hành động |
|---|---|---|
| T0 | Alert page firing | Gửi tới primary on-call qua paging provider |
| T0 + 2 phút | Provider báo delivery failure | Gửi SMS/voice qua provider độc lập và báo duty manager |
| T0 + 5 phút | Đã giao nhưng chưa acknowledgement | Escalate tới secondary on-call |
| T0 + 8 phút | Chưa có acknowledgement | Gọi team lead hoặc incident commander |
| T0 + 10 phút | Các kênh tự động đều không khả dụng | Kích hoạt phone tree/out-of-band procedure |

Thời gian trên chỉ là ví dụ. Mục tiêu phải dựa trên mức độ nghiêm trọng, SLO và chính sách trực. P1 có thể cần escalation nhanh hơn cảnh báo ticket. Không nên dùng một lịch cố định cho mọi mức.

### Acknowledgement phải có ý nghĩa

Ack nên ghi nhận người nhận trách nhiệm, thời điểm và incident ID. Một phản hồi tự động từ bot hoặc provider không nên được coi là acknowledgement của người trực. Sau ack, incident vẫn cần được theo dõi tới khi có mitigation và recovery.

Nếu người trực ack nhưng không có cập nhật trong thời gian quy định, escalation có thể chuyển sang điều phối hoặc yêu cầu cập nhật tiến độ. Không nên tự động coi ack là sự cố đã được xử lý.

## 8. Quy trình out-of-band khi mọi kênh chính đều hỏng

Out-of-band là đường liên lạc hoạt động độc lập với hạ tầng hoặc dịch vụ đang gặp lỗi. Đây là phương án cuối cùng khi chat, email, paging hoặc notification gateway không còn đáng tin cậy.

Một quy trình out-of-band nên có:

1. **Danh sách liên hệ khẩn cấp:** primary, secondary, duty manager, incident commander và đội nền tảng.
2. **Phone tree:** thứ tự gọi, thời gian chờ và người chịu trách nhiệm gọi tiếp nếu không liên lạc được.
3. **Kênh bridge dự phòng:** số hội nghị hoặc phòng họp khẩn đã được kiểm tra, không chỉ phụ thuộc chat SaaS đang lỗi.
4. **Thông tin tối thiểu:** incident ID, triệu chứng, mức độ, phạm vi, thời điểm và hành động cần thực hiện.
5. **Người điều phối:** một người xác nhận ai đã nhận, ai đang xử lý và đội nào cần tham gia.
6. **Quy trình khi danh bạ hoặc mạng điện thoại lỗi:** điểm liên lạc thay thế, số văn phòng hoặc người quản lý trực.
7. **Ghi chép sau khi khôi phục:** cập nhật incident record, delivery failure và thời gian từng bước.

Danh bạ phải được lưu ở nơi có thể truy cập khi SSO hoặc hệ thống tài liệu chính gặp sự cố. Bản sao ngoại tuyến cần được kiểm soát quyền truy cập, cập nhật định kỳ và bảo vệ dữ liệu cá nhân. Không lưu số điện thoại hoặc thông tin nhạy cảm trong repository công khai hay alert labels.

## 9. Bảo vệ thông tin và chống lạm dụng kênh dự phòng

Khi gửi qua nhiều kênh, payload cần đủ thông tin để hành động nhưng không chứa bí mật hoặc dữ liệu người dùng không cần thiết.

- Chỉ gửi incident ID, service, environment, severity, triệu chứng và liên kết nội bộ cần thiết.
- Không đưa token, mật khẩu, secret, thông tin xác thực hoặc dữ liệu cá nhân vào SMS, email subject hay push preview.
- Liên kết dashboard/runbook phải yêu cầu xác thực phù hợp; nội dung nhạy cảm nên nằm trong hệ thống có kiểm soát.
- Giới hạn quyền tạo hoặc mở rộng silence và thay đổi receiver.
- Ghi lại người kích hoạt fallback, thời điểm, lý do và kênh đã dùng.
- Bảo vệ API key, webhook secret và credential của provider trong secret manager.
- Cảnh báo khi credential sắp hết hạn hoặc webhook liên tục bị từ chối.

Fallback có thể làm tăng số lượng thông báo. Cần chống loop, fan-out vô hạn và duplicate incident. Mỗi lần chuyển kênh nên giữ cùng correlation/incident ID và ghi trạng thái trong một nguồn sự thật.

## 10. Theo dõi sức khỏe của chính hệ thống alerting

Hệ thống alerting cần tự giám sát bằng những tín hiệu độc lập:

| Thành phần | Tín hiệu cần theo dõi | Cách phát hiện |
|---|---|---|
| Rule evaluation | Evaluation duration, missed evaluations, rule errors | Prometheus self-metrics và rule health |
| Alertmanager | Cluster health, notification errors, pending notifications | Metrics, logs và HA status |
| Notification gateway | Queue depth, oldest message age, retry count, dead-letter | Gateway metrics và synthetic probe |
| Provider | API availability, delivery latency, rejection rate | Provider status, API response và receipt |
| On-call schedule | Lịch trực thiếu người, token hoặc integration lỗi | Kiểm tra schedule và test notification |
| End device | Canary receipt hoặc acknowledgement | Thiết bị/tài khoản thử nghiệm được quản lý |

Không gửi cảnh báo duy nhất về notification provider qua chính provider đó. Nếu provider ngừng hoạt động, thông báo về lỗi của provider cũng sẽ bị mất. Dùng một kênh độc lập hoặc kiểm tra bên ngoài để phát hiện.

### Canary end-to-end

Một canary có thể chạy theo lịch:

1. Tạo alert kiểm thử với nhãn riêng như alert_type=notification_canary.
2. Gửi qua route và receiver giống kênh production nhưng tới tài khoản/đội kiểm thử.
3. Xác nhận provider chấp nhận và chuyển thông báo.
4. Ghi nhận delivery receipt hoặc acknowledgement từ người kiểm thử/thiết bị kiểm thử.
5. Đo độ trễ từ lúc tạo alert tới lúc nhận.
6. Nếu quá thời hạn, gửi tín hiệu lỗi qua một đường giám sát độc lập.

Canary cần tránh tạo page thật hoặc làm sai thống kê SLO. Dùng nhãn rõ ràng, receiver kiểm thử và lịch chạy được công bố.

## 11. Diễn tập kênh chính bị gián đoạn

Không thể chứng minh fallback hoạt động chỉ bằng cách đọc cấu hình. Cần diễn tập có kiểm soát:

### Kịch bản A: Chat SaaS không truy cập được

- Tạo alert thử và xác nhận chat receiver thất bại.
- Kiểm tra paging/voice vẫn nhận được cảnh báo.
- Xác nhận incident được ghi nhận ở nguồn khác.
- Kiểm tra người trực biết cách mở bridge dự phòng.

### Kịch bản B: Paging provider trả lỗi

- Dùng môi trường kiểm thử hoặc endpoint mô phỏng lỗi provider.
- Xác nhận retry có giới hạn và không tạo duplicate vô hạn.
- Kiểm tra SMS/voice hoặc provider thứ hai được kích hoạt.
- Xác nhận trạng thái delivery failure được ghi lại.

### Kịch bản C: Provider nhận nhưng người trực không acknowledgement

- Gửi tới tài khoản thử nghiệm không ack.
- Xác nhận escalation theo lịch và đúng thời hạn.
- Kiểm tra secondary và duty manager nhận được thông báo.
- Xác nhận ack của người tiếp theo dừng escalation phù hợp.

### Kịch bản D: Toàn bộ kênh tự động bị gián đoạn

- Thực hiện tabletop exercise hoặc mô phỏng có kiểm soát, không gây outage thật.
- Yêu cầu người điều phối dùng phone tree và bridge out-of-band.
- Kiểm tra danh bạ, số điện thoại, quyền truy cập và thứ tự liên hệ.
- Ghi lại thời gian để liên hệ được một người có trách nhiệm.

Sau mỗi diễn tập, cập nhật runbook, danh bạ, receiver và escalation policy. Một kênh dự phòng không được thử trong thời gian dài có thể đã lỗi mà không ai biết.

## 12. Checklist thiết kế và vận hành

### Thiết kế

- [ ] Có sơ đồ từ alert source tới người nhận cuối cùng.
- [ ] Đã xác định kênh chính và kênh dự phòng theo severity.
- [ ] Kênh dự phòng có failure domain đủ độc lập.
- [ ] Có điều kiện kích hoạt fallback rõ ràng.
- [ ] Retry có giới hạn, backoff và chống duplicate.
- [ ] Delivery failure và no acknowledgement được xử lý khác nhau.
- [ ] Có escalation ladder và người chịu trách nhiệm từng bước.
- [ ] Có phone tree hoặc out-of-band procedure.
- [ ] Danh bạ có thể truy cập khi hệ thống chính lỗi.

### Vận hành

- [ ] Theo dõi lỗi provider, queue, delivery latency và acknowledgement.
- [ ] Canary end-to-end được chạy và có owner.
- [ ] Alert về notification pipeline đi qua kênh độc lập.
- [ ] Credential và webhook được kiểm tra hạn sử dụng.
- [ ] Payload không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- [ ] Có quy trình kết thúc fallback và trở về kênh chính sau phục hồi.
- [ ] Có lịch diễn tập và ghi nhận kết quả.

## 13. Bài tập tự kiểm tra

Một đội dùng chat SaaS làm kênh chính cho cảnh báo warning và một paging provider làm kênh chính cho page. Cả hai integration dùng cùng DNS resolver và identity provider nội bộ. Một sự cố DNS khiến chat bot không gửi được và paging provider không xác thực được API. Đội có SMS gateway do nhà cung cấp khác vận hành và một phone tree ngoại tuyến.

**Câu hỏi 1:** Vì sao chat và paging không phải hai đường dự phòng độc lập trong tình huống này?

**Đáp án:** Vì cả hai cùng phụ thuộc DNS resolver và identity provider. Một lỗi ở các thành phần dùng chung có thể làm cả hai kênh thất bại.

**Câu hỏi 2:** Khi provider báo lỗi gửi page, có nên đợi đủ thời gian acknowledgement mới dùng SMS không?

**Đáp án:** Không. Delivery failure đã là bằng chứng kênh chính không hoạt động. Áp dụng retry có giới hạn rồi kích hoạt SMS/voice theo thời gian fallback đã định nghĩa; không chờ ack timeout của người trực.

**Câu hỏi 3:** Nếu SMS đã được giao nhưng primary on-call không acknowledgement, bước tiếp theo là gì?

**Đáp án:** Escalate tới secondary on-call hoặc duty manager theo policy. Delivery receipt không thay thế acknowledgement.

**Câu hỏi 4:** Nếu cả SMS gateway và paging provider đều lỗi, đội cần làm gì?

**Đáp án:** Kích hoạt phone tree/out-of-band procedure, dùng danh bạ đã lưu độc lập, chỉ định người điều phối và ghi lại các lần liên hệ trong incident record sau khi hệ thống phục hồi.

**Câu hỏi 5:** Có nên gửi token webhook hoặc dữ liệu khách hàng trong SMS để người trực xử lý nhanh hơn không?

**Đáp án:** Không. Gửi thông tin tối thiểu và liên kết tới hệ thống nội bộ có xác thực; không đưa secret hoặc dữ liệu cá nhân vào kênh có khả năng hiển thị trên màn hình khóa.

## Ghi nhớ

Đường truyền cảnh báo là một phụ thuộc vận hành cần được giám sát và diễn tập. Hãy phân biệt alert generation, provider acceptance, delivery receipt và acknowledgement. Kênh dự phòng phải độc lập với failure domain của kênh chính; fallback cần có điều kiện kích hoạt, retry giới hạn, chống duplicate và incident ID ổn định. Khi delivery thất bại, chuyển kênh sớm theo policy; khi đã giao nhưng chưa ack, escalation tới cấp tiếp theo. Nếu mọi kênh tự động đều lỗi, dùng phone tree và quy trình out-of-band đã được kiểm tra. Không gửi secret hoặc dữ liệu nhạy cảm qua notification, và không coi cấu hình hợp lệ là bằng chứng delivery end-to-end đã hoạt động.
