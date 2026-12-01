# Phân biệt gom thông báo, khử trùng lặp và tương quan sự kiện

Một sự cố có thể tạo ra hàng chục alert: nhiều replica cùng lỗi, nhiều metric cùng phản ánh một triệu chứng hoặc cùng một alert được gửi lại trong lúc vẫn firing. Nếu mọi alert đều tạo một notification riêng, đội trực sẽ phải đọc nhiều thông báo lặp và khó nhận ra tình huống chính cần xử lý. Tuy nhiên, gom mọi thứ thành một thông báo duy nhất cũng có thể che mất phạm vi hoặc trộn các sự cố không liên quan.

Ba cơ chế thường được nhắc cùng nhau nhưng giải quyết ba vấn đề khác nhau:

- **Gom thông báo (grouping):** đưa nhiều alert instance liên quan vào cùng một notification để người nhận có bức tranh tổng hợp.
- **Khử trùng lặp (deduplication):** nhận diện thông báo lặp của cùng trạng thái hoặc cùng nhóm đã được gửi, để tránh gửi lại không cần thiết.
- **Tương quan sự kiện (event correlation):** liên kết các alert, log, trace hoặc sự kiện khác nhau vì chúng có thể cùng thuộc một incident, có quan hệ thời gian hoặc quan hệ nhân quả.

Grouping thay đổi cách trình bày và gửi nhiều alert; deduplication kiểm soát việc gửi lặp; correlation giúp hiểu nhiều tín hiệu cùng kể về một sự cố. Dùng đúng từng cơ chế giúp giảm nhiễu mà vẫn giữ bằng chứng cần thiết cho điều tra.

Sau bài học này, bạn có thể:

- Phân biệt alert instance, notification group, notification và incident.
- Chọn labels phù hợp để tạo grouping key trong Alertmanager.
- Điều chỉnh group_wait, group_interval và repeat_interval theo hành vi cần có.
- Giải thích deduplication trong luồng gửi notification và giới hạn của việc giao nhận lặp.
- Thiết kế correlation key và cửa sổ tương quan cho nhiều tín hiệu.
- Phân biệt grouping, deduplication, correlation và inhibition.
- Kiểm thử các trường hợp nhiều alert cùng lúc, alert đến trễ, retry và sự cố độc lập.

## 1. Bốn đối tượng cần phân biệt

Trước khi cấu hình, hãy tách bốn khái niệm:

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Alert instance | Một trạng thái cảnh báo xác định bởi alertname và tập labels. | CheckoutHigh5xx tại service checkout, cluster prod-a. |
| Notification group | Tập alert instance có cùng grouping key theo route. | Nhiều replica checkout có lỗi trong cùng cluster. |
| Notification | Một lần gửi nội dung của group tới receiver. | Tin nhắn paging đầu tiên, cập nhật group hoặc nhắc lại. |
| Incident | Một tình huống vận hành cần điều tra, phối hợp hoặc khôi phục. | Payment provider gián đoạn làm checkout timeout và queue backlog tăng. |

Một incident có thể tạo nhiều alert instance và nhiều notification group. Một notification group cũng có thể chứa alert từ nhiều replica. Không nên mặc định một alert tương đương một incident hoặc một notification tương đương một alert.

~~~mermaid
flowchart TD
    A["Nhiều alert instance"] --> B["Grouping theo labels"]
    B --> C["Notification group"]
    C --> D["Dedup và chính sách gửi"]
    D --> E["Notification tới receiver"]
    A --> F["Correlation theo thời gian, topology và context"]
    F --> G["Một incident có thể liên quan nhiều group"]
    E --> G
~~~

Sơ đồ thể hiện hai luồng bổ trợ: grouping và dedup kiểm soát notification; correlation giúp liên kết các tín hiệu vào một incident. Một hệ thống quản lý incident có thể thực hiện correlation sau khi nhận notification, còn Alertmanager chủ yếu xử lý alert, group và delivery.

## 2. Gom thông báo (grouping)

Grouping gom các alert instance có chung một tập nhãn được chọn thành một notification group. Trong Alertmanager, tập nhãn này được khai báo bằng group_by trên route.

Ví dụ, checkout có 8 replica. Khi nhiều pod cùng phát alert CheckoutHighMemory, người trực có thể muốn nhận một notification cho service và cluster thay vì 8 notification riêng.

~~~yaml
route:
  receiver: platform-oncall
  group_by: ['alertname', 'service', 'cluster']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Nếu các alert có cùng alertname, service và cluster, chúng thuộc cùng group trên route này dù labels pod hoặc instance khác nhau. Các alert vẫn là các alert instance riêng; notification group chỉ gom chúng lại khi gửi.

### Chọn grouping labels

Một grouping key tốt phản ánh ranh giới mà người nhận cần xử lý cùng nhau.

| Label | Khi nên đưa vào group_by | Khi có thể bỏ khỏi group_by |
|---|---|---|
| alertname | Khi các loại triệu chứng khác nhau cần notification riêng. | Khi muốn gom nhiều loại alert của cùng dịch vụ vào một thông báo tổng hợp, và receiver hỗ trợ trình bày rõ từng alert. |
| service | Khi mỗi đội xử lý theo dịch vụ. | Khi một receiver phụ trách một nhóm dịch vụ và muốn gom theo phạm vi rộng hơn. |
| cluster / region | Khi cần phân biệt sự cố ở từng vùng triển khai. | Khi hành động và phạm vi xử lý giống nhau trên toàn bộ các cluster. |
| severity | Khi page và ticket phải được thông báo riêng. | Khi receiver cần một group có nhiều severity và template thể hiện rõ từng mức. |
| pod / instance | Khi người nhận cần một notification riêng cho từng replica. | Khi mục tiêu là gom các replica cùng dịch vụ hoặc cluster. |

Không có một danh sách group_by đúng cho mọi tổ chức. Hãy dựa trên ownership, ranh giới sự cố, receiver và cách đội trực muốn nhìn notification.

### Grouping quá rộng và quá hẹp

**Quá rộng:** nếu group_by chỉ có cluster, alert database, checkout và queue của cùng cluster có thể bị gom chung. Người trực phải đọc một notification có nhiều loại vấn đề không liên quan.

**Quá hẹp:** nếu group_by gồm alertname, service, cluster, pod, container và instance, mỗi replica có thể tạo group riêng. Grouping không còn giảm được notification khi scale.

Chọn số nhãn vừa đủ để các alert trong group có thể được xử lý như một nhóm. Các chiều cần thiết để hiểu phạm vi hoặc route có thể vẫn phải giữ trong alert labels dù không đưa tất cả vào group_by.

### Ý nghĩa của các tham số thời gian

| Tham số | Vai trò | Điều cần cân nhắc |
|---|---|---|
| group_wait | Chờ trước notification đầu tiên của một group mới. | Chờ đủ lâu để alert liên quan có cơ hội xuất hiện và được gom, nhưng không làm chậm page quan trọng quá mức. |
| group_interval | Chờ trước khi gửi cập nhật cho group đã được thông báo. | Tránh gửi cập nhật liên tục khi group thay đổi nhiều lần trong thời gian ngắn. |
| repeat_interval | Khoảng thời gian trước khi nhắc lại group vẫn còn firing. | Nhắc đủ để sự cố chưa được xử lý không bị quên, nhưng không tạo thông báo lặp quá dày. |

Ví dụ với group_wait 30 giây, các alert liên quan đến cùng group đến trong khoảng chờ ban đầu có thể xuất hiện chung trong notification đầu tiên. Một alert đến sau đó có thể được đưa vào lần cập nhật group tiếp theo theo group_interval.

repeat_interval không phải thời gian alert tự hết hạn. Alert vẫn firing cho đến khi điều kiện rule không còn đúng và trạng thái được cập nhật. repeat_interval chỉ điều khiển thời điểm nhắc lại notification của group còn hoạt động.

## 3. Khử trùng lặp (deduplication)

Deduplication nhận diện các lần gửi lặp của cùng trạng thái alert hoặc notification group. Mục đích là tránh gửi đi gửi lại cùng một nội dung khi không có thay đổi đáng kể.

Trong luồng Alertmanager, deduplication gắn với group và trạng thái notification đã được ghi nhận. Khi group chưa thay đổi và chưa đến thời điểm nhắc lại, hệ thống có thể không gửi lại notification. Khi alert mới được thêm, alert được resolve hoặc trạng thái group thay đổi, một notification cập nhật có thể được gửi theo chính sách.

### Ví dụ vòng đời notification

Giả sử CheckoutHigh5xx firing tại service checkout:

1. Alertmanager tạo group và gửi notification đầu tiên sau group_wait.
2. Alert tiếp tục firing nhưng group không thay đổi; không cần gửi lại cùng nội dung ngay lập tức.
3. Một alert instance khác cùng group xuất hiện; notification cập nhật có thể được gửi sau group_interval.
4. Group vẫn firing lâu dài; notification được nhắc lại theo repeat_interval.
5. Alert resolved; notification cập nhật trạng thái resolved có thể được gửi theo cấu hình receiver.

Đây là hành vi tổng quát; thời điểm cụ thể còn phụ thuộc route, trạng thái group, notification log, receiver và phiên bản Alertmanager.

### Deduplication không phải xóa alert

Deduplication không xóa alert instance khỏi Prometheus hoặc Alertmanager. Nó kiểm soát việc gửi notification. Người vận hành vẫn có thể xem các alert đang firing và trạng thái của chúng trong hệ thống.

Deduplication cũng không gộp hai alert có labels khác nhau thành một alert identity. Nếu hai pod tạo hai alert instance nhưng cùng grouping key, chúng có thể được gom vào cùng group; nếu cùng một group đã được gửi, dedup kiểm soát các lần gửi tiếp theo.

### Notification delivery có thể lặp

Không nên giả định mọi webhook hoặc tích hợp bên ngoài đều nhận đúng một lần. Mạng lỗi, timeout hoặc receiver xử lý thành công nhưng phản hồi bị mất có thể khiến sender retry và receiver thấy cùng một notification nhiều lần.

Nếu webhook tạo side effect như mở ticket hoặc kích hoạt workflow, receiver nên hỗ trợ idempotency:

- Dùng notification ID, group key hoặc fingerprint cùng trạng thái làm khóa đối chiếu phù hợp.
- Lưu trạng thái xử lý của khóa trong khoảng thời gian cần thiết.
- Nếu nhận lại cùng một sự kiện, trả kết quả đã xử lý thay vì tạo side effect lần nữa.
- Không dùng timestamp hiện tại làm khóa vì mỗi lần retry có thể mang timestamp khác.

Alertmanager dedup trong luồng notification không thay thế idempotency ở receiver. Hai lớp cần phối hợp nếu tích hợp có thể được retry.

## 4. Tương quan sự kiện (event correlation)

Correlation liên kết các sự kiện hoặc alert khác nhau vì chúng có thể thuộc cùng một tình huống vận hành. Nó giúp trả lời: những tín hiệu nào có khả năng cùng xuất phát từ một nguyên nhân, cùng ảnh hưởng một luồng người dùng hoặc cần được điều tra trong một incident?

Ví dụ, payment provider gặp sự cố có thể tạo ra:

- PaymentProviderTimeout tăng.
- CheckoutHigh5xx tăng.
- CheckoutLatencyHigh firing.
- QueueAgeHigh xuất hiện sau đó.
- Tỷ lệ thanh toán hoàn tất đúng hạn giảm.

Đây là các alert khác nhau, có thể thuộc nhiều group và nhiều đội sở hữu. Correlation có thể liên kết chúng vào một incident payment-provider degradation để điều phối điều tra chung.

### Các tín hiệu dùng để tương quan

- **Thời gian:** sự kiện xảy ra trong một cửa sổ gần nhau.
- **Topology/dependency:** các dịch vụ có quan hệ phụ thuộc trong cùng một luồng.
- **Phạm vi:** cùng region, cluster, tenant tier hoặc luồng nghiệp vụ.
- **Correlation context:** trace ID, incident ID, deployment ID hoặc mã tham chiếu được kiểm soát.
- **Quan hệ nhân quả:** một sự kiện có thể giải thích sự kiện khác theo chuỗi phụ thuộc đã biết.
- **Mẫu lịch sử:** các tín hiệu thường cùng xuất hiện trong một loại incident trước đây.

Thời gian gần nhau là bằng chứng gợi ý, không đủ để khẳng định quan hệ nhân quả. Một đợt tăng traffic có thể làm CPU, latency và queue cùng tăng nhưng chưa chắc là cùng một lỗi. Hãy kết hợp thời gian với topology, phạm vi và dấu hiệu tác động.

### Correlation key và cửa sổ tương quan

Một correlation key có thể là tập thuộc tính chuẩn hóa như service, region, dependency và một incident/change identifier. Ví dụ:

~~~text
service=checkout
region=ap-southeast-1
dependency=payment-provider
change_id=deploy-2026-12-01-042
~~~

Correlation key nên ổn định trong phạm vi cần liên kết và không chứa dữ liệu cá nhân hoặc bí mật. Không dùng request_id hoặc user_id làm metric labels để tạo correlation. Nếu cần liên kết một trace hoặc giao dịch cụ thể, hãy dùng trace context hoặc mã tham chiếu trong hệ thống log/trace được phân quyền.

Cửa sổ tương quan quyết định các sự kiện cách nhau bao lâu vẫn có thể được xem là liên quan. Cửa sổ quá ngắn bỏ lỡ chuỗi sự cố có độ trễ; quá dài có thể gộp các sự cố độc lập. Hãy chọn dựa trên thời gian lan truyền trong dependency graph và độ trễ của telemetry.

## 5. So sánh ba cơ chế trong cùng một ví dụ

Giả sử checkout chạy trên hai cluster, mỗi cluster có nhiều pod. Một đợt lỗi payment provider làm một số pod timeout, tỷ lệ 5xx và queue age tăng.

| Cơ chế | Đầu vào | Kết quả | Câu hỏi được giải quyết |
|---|---|---|---|
| Grouping | Nhiều alert instance cùng alertname, service và cluster. | Một notification group cho mỗi phạm vi cluster phù hợp. | Có thể trình bày các alert liên quan trong ít notification hơn không? |
| Deduplication | Notification lặp của group đã được gửi và chưa đến thời điểm nhắc lại. | Bỏ qua lần gửi lặp hoặc chỉ gửi khi group thay đổi/đến hạn. | Có cần gửi lại cùng nội dung ngay lúc này không? |
| Correlation | Payment timeout, 5xx, latency và queue age ở cùng dependency, thời gian và region. | Liên kết nhiều alert/group thành một incident có ngữ cảnh chung. | Những tín hiệu khác nhau nào có thể thuộc cùng một sự cố? |

Grouping không chứng minh các alert có cùng nguyên nhân. Deduplication không xác định nguyên nhân chung. Correlation không nhất thiết gộp notification hoặc ngăn gửi notification. Một hệ thống có thể dùng cả ba cùng lúc.

## 6. Phân biệt với inhibition và silence

Hai cơ chế khác thường bị nhầm với grouping và dedup:

| Cơ chế | Hành vi | Ví dụ |
|---|---|---|
| Inhibition | Không gửi notification của alert đích khi alert nguồn có trạng thái phù hợp và các nhãn equal khớp. | CheckoutUnavailable page đang firing thì ức chế các ticket chi tiết cùng cluster. |
| Silence | Tạm thời bỏ qua notification khớp matcher trong khoảng thời gian đã định. | Tạm dừng alert của một cluster trong cửa sổ bảo trì đã phê duyệt. |

Inhibition dựa trên quan hệ giữa alert đang hoạt động; silence dựa trên matcher và thời hạn do người vận hành tạo. Cả hai kiểm soát notification nhưng không tương đương deduplication. Không dùng inhibition hoặc silence để che một alert chỉ vì notification của nó đã được group.

## 7. Cấu hình grouping thực tế trong Alertmanager

Một cấu hình minh họa:

~~~yaml
route:
  receiver: default
  group_by: ['alertname', 'service', 'cluster']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: checkout-oncall
      matchers:
        - team="checkout"
        - severity="page"
    - receiver: checkout-ticket
      matchers:
        - team="checkout"
        - severity="ticket"
~~~

Các receiver default, checkout-oncall và checkout-ticket cần được khai báo trong cấu hình đầy đủ. Cú pháp matcher và các tùy chọn cần kiểm tra theo phiên bản Alertmanager triển khai.

Với cấu hình này:

- Các alert có cùng alertname, service và cluster có thể vào cùng group trên route tương ứng.
- Alert page và ticket đi tới receiver khác nhau theo labels.
- Group được gửi lần đầu sau group_wait.
- Cập nhật của group được điều tiết theo group_interval.
- Group còn firing được nhắc lại theo repeat_interval.

Lưu ý route con có thể kế thừa hoặc ghi đè cấu hình từ route cha. Nếu route con đặt group_by hoặc thời gian khác, hành vi grouping có thể khác. Hãy kiểm tra cây route hoàn chỉnh thay vì chỉ đọc một đoạn YAML.

### Trường hợp muốn tắt aggregation

Trong Alertmanager, group_by với nhãn đặc biệt '...' được dùng để tắt aggregation, khiến mỗi alert được gửi trong group riêng. Cách này có thể phù hợp khi mỗi alert cần xử lý độc lập, nhưng có thể làm số notification tăng mạnh khi nhiều replica cùng lỗi.

Không dùng group_by: ['...'] chỉ để “giữ đầy đủ chi tiết”. Có thể giữ labels chi tiết trong alert và template trong khi vẫn group theo service/cluster để kiểm soát số notification.

## 8. Thiết kế correlation cho incident

Correlation thường được thực hiện trong hệ thống incident management, event processor hoặc lớp tích hợp sau Alertmanager. Hãy xác định rõ tín hiệu nào có thể liên kết và bằng chứng cần có.

Một quy trình cơ bản:

1. **Chuẩn hóa event:** chuyển alert thành sự kiện có tên, thời gian, service, severity, region/cluster và source.
2. **Xác định phạm vi:** chỉ xét các event có cùng service, dependency hoặc vùng ảnh hưởng phù hợp.
3. **Áp dụng cửa sổ thời gian:** tìm event xuất hiện trong khoảng có ý nghĩa theo độ trễ của hệ thống.
4. **Kiểm tra topology:** xác định các thành phần có quan hệ phụ thuộc trong luồng.
5. **Tính mức tin cậy:** phân biệt correlation mạnh, correlation gợi ý và chỉ trùng thời gian.
6. **Liên kết incident:** gắn các alert/group vào incident chung khi đủ bằng chứng.
7. **Giữ chi tiết gốc:** lưu tham chiếu tới từng alert và timeline để người điều tra xem được bằng chứng riêng.
8. **Cập nhật khi có bằng chứng mới:** tách incident nếu phát hiện các sự cố độc lập hoặc điều chỉnh liên kết nếu giả thuyết ban đầu sai.

### Ví dụ timeline

| Thời điểm tương đối | Sự kiện | Diễn giải |
|---|---|---|
| T+0 | PaymentProviderTimeout tăng ở region A. | Tín hiệu đầu tiên tại dependency. |
| T+2 phút | CheckoutHigh5xx firing ở region A. | Triệu chứng lan tới request của người dùng. |
| T+4 phút | CheckoutLatencyHigh firing. | Độ trễ tăng cùng phạm vi. |
| T+7 phút | QueueOldestAgeHigh firing. | Tác vụ bất đồng bộ bị tồn đọng. |
| T+9 phút | Synthetic payment flow thất bại. | Bằng chứng độc lập về tác động luồng người dùng. |

Correlation có thể tạo một incident “Payment provider degradation - region A” và liên kết năm tín hiệu. Alert vẫn giữ trạng thái, labels và lịch sử riêng; incident là lớp điều phối chung.

## 9. Chọn grouping key và correlation key khác nhau

Grouping key tối ưu cho cách gửi notification. Correlation key tối ưu cho việc liên kết các sự kiện vào incident. Hai key có thể chia sẻ một số trường nhưng không cần giống hệt nhau.

| Tiêu chí | Grouping key | Correlation key |
|---|---|---|
| Mục tiêu | Giảm số notification và trình bày các alert cùng nhóm. | Liên kết các sự kiện có thể thuộc cùng incident. |
| Phạm vi | Alert labels theo route. | Alert, event, log, trace, topology và change context. |
| Thành phần thường dùng | alertname, service, cluster, severity. | service, dependency, region, thời gian, deployment/change ID. |
| Thời gian | group_wait, group_interval, repeat_interval. | Correlation window và logic quan hệ sự kiện. |
| Kết quả | Notification group. | Incident hoặc nhóm sự kiện có quan hệ. |
| Rủi ro khi quá rộng | Notification chứa nhiều alert không liên quan. | Incident bị gộp nhầm nhiều sự cố độc lập. |

Không đưa correlation key nhiều giá trị vào labels chỉ để tiện join nếu nó làm cardinality tăng mạnh. Có thể giữ context trong event payload hoặc hệ thống trace/incident chuyên dụng.

## 10. Kiểm thử grouping, dedup và correlation

Kiểm thử cần chứng minh ba cơ chế hoạt động riêng biệt và không làm mất cảnh báo cần thiết.

| Tình huống | Kết quả mong đợi |
|---|---|
| 10 pod cùng phát một alert trong cùng cluster | Grouping tạo số notification phù hợp với group_by, không gửi 10 tin riêng nếu mục tiêu là một group. |
| Alert mới cùng group đến sau notification đầu tiên | Notification cập nhật được gửi theo group_interval. |
| Group không đổi và chưa đến repeat_interval | Không gửi lại cùng notification chỉ vì rule tiếp tục firing. |
| Group vẫn firing khi đến repeat_interval | Notification được nhắc lại theo chính sách. |
| Một alert được resolve | Group cập nhật trạng thái; không giữ alert như đang firing. |
| Hai alert khác service nhưng cùng cluster | Không bị gom chung nếu service nằm trong group_by. |
| Payment timeout và checkout 5xx xuất hiện gần nhau, cùng region | Correlation có thể liên kết nếu topology và phạm vi hỗ trợ giả thuyết chung. |
| Hai sự cố độc lập xảy ra cùng thời điểm | Không gộp chỉ dựa trên timestamp; giữ hai incident nếu không có quan hệ đủ tin cậy. |
| Webhook receiver timeout sau khi đã xử lý | Retry không tạo side effect lặp nếu receiver hỗ trợ idempotency. |
| Alert nguồn page firing | Inhibition chỉ ức chế target cùng phạm vi theo equal labels. |

### Quy trình kiểm tra

1. Tạo một tập alert giả lập với labels khác nhau theo pod, service và cluster.
2. Quan sát notification group và xác nhận grouping key thực tế.
3. Gửi lại cùng trạng thái group để kiểm tra dedup và notification log.
4. Thêm alert vào group, resolve một alert và quan sát notification cập nhật.
5. Chờ hoặc mô phỏng đến repeat_interval để kiểm tra nhắc lại.
6. Phát các event khác nhau nhưng cùng dependency/time window để kiểm tra correlation.
7. Phát event độc lập trong cùng thời gian để kiểm tra không correlation nhầm.
8. Thử receiver retry và xác minh idempotency.
9. Kiểm tra inhibition và silence không che alert độc lập.

Dùng staging hoặc receiver test cho các lần thử gửi thông báo. Ghi lại group key, labels, notification timestamp, receiver và correlation decision để có thể giải thích vì sao hai alert được gom, bị dedup hoặc liên kết vào cùng incident.

## 11. Chỉ số đánh giá chất lượng

Theo dõi hiệu quả giảm nhiễu bằng kết quả vận hành, không chỉ bằng số notification đã giảm:

- **Notifications per incident:** số notification trung bình gắn với một incident.
- **Duplicate delivery rate:** tỷ lệ delivery lặp tới receiver.
- **Group size:** số alert instance trong mỗi notification group.
- **Unrelated alerts per group:** số alert không cùng mục đích xử lý bị gom chung.
- **Correlation precision:** tỷ lệ event được liên kết thực sự thuộc cùng incident theo đánh giá sau sự cố.
- **Correlation recall:** tỷ lệ event liên quan được hệ thống liên kết đúng.
- **Missed correlation:** các alert cùng incident nhưng bị tách rời khiến điều tra chậm.
- **Time to detect / acknowledge / mitigate:** thời gian phát hiện, xác nhận và giảm tác động.
- **Suppressed important alerts:** cảnh báo cần hành động bị dedup, inhibition hoặc silence ngoài dự kiến.

Nếu số notification giảm nhưng thời gian nhận ra incident tăng, grouping có thể quá rộng hoặc correlation làm mất tín hiệu quan trọng. Nếu nhiều notification vẫn lặp, xem lại group_by, repeat_interval, receiver retry và idempotency.

## 12. Lỗi thường gặp

- Cho rằng grouping hợp nhất alert identity; thực tế nó gom notification group.
- Dùng group_by quá rộng khiến các loại sự cố khác nhau nằm chung một thông báo.
- Dùng group_by quá hẹp, giữ pod/instance không cần thiết khiến số notification tăng theo replica.
- Đặt group_wait quá dài làm chậm page đầu tiên.
- Đặt group_interval quá ngắn khiến notification cập nhật liên tục.
- Đặt repeat_interval quá ngắn gây mệt mỏi cho đội trực hoặc quá dài khiến sự cố kéo dài bị quên.
- Coi dedup là bảo đảm webhook chỉ nhận đúng một lần.
- Không làm receiver idempotent nên retry tạo nhiều ticket hoặc workflow.
- Correlate chỉ theo timestamp mà không xét dependency và phạm vi.
- Gộp các incident độc lập vì cùng service hoặc cùng cluster.
- Nhầm inhibition với deduplication và vô tình che alert cần hành động.
- Không giữ tham chiếu đến alert gốc nên mất khả năng điều tra timeline.

## 13. Checklist trước khi triển khai

- [ ] Đã xác định rõ mục tiêu: grouping notification, dedup delivery hay correlation incident.
- [ ] Alert labels ổn định và có đủ service, team, severity, cluster/region cần thiết.
- [ ] group_by phản ánh đúng ranh giới xử lý của receiver.
- [ ] group_wait, group_interval và repeat_interval phù hợp với thời gian phản ứng.
- [ ] Các route con không vô tình ghi đè grouping hoặc timing ngoài dự kiến.
- [ ] Alert instance vẫn có thể xem riêng dù được gửi chung trong một group.
- [ ] Receiver có idempotency phù hợp với khả năng retry.
- [ ] Correlation key không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- [ ] Correlation xét thời gian, topology, phạm vi và bằng chứng thay vì chỉ timestamp.
- [ ] Incident giữ liên kết tới alert/event gốc và timeline.
- [ ] Inhibition và silence có điều kiện giới hạn rõ ràng.
- [ ] Đã kiểm thử alert cùng group, alert đến trễ, resolve, repeat và receiver retry.
- [ ] Đã kiểm thử hai sự cố độc lập xảy ra đồng thời để tránh correlation nhầm.
- [ ] Có chỉ số đánh giá duplicate, group size, correlation precision và missed correlation.

## Kết luận

Grouping gom nhiều alert instance thành notification group; deduplication kiểm soát việc gửi lại notification của cùng trạng thái; event correlation liên kết các sự kiện khác nhau vào một bức tranh incident chung. Hãy chọn group_by theo ranh giới xử lý, đặt các khoảng chờ và nhắc lại theo yêu cầu trực, bảo vệ receiver trước delivery retry và tương quan sự kiện dựa trên thời gian cùng topology. Ba cơ chế cần phối hợp nhưng không thay thế nhau; giữ được alert gốc và bằng chứng correlation giúp đội trực giảm nhiễu mà vẫn hiểu đúng sự cố.
