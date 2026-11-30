# Định tuyến theo team, service, environment và mức ưu tiên

Một cảnh báo đúng chỉ tạo ra giá trị khi tới được người có khả năng xử lý. Nếu mọi thông báo đều vào một kênh chung, đội trực phải phân loại thủ công. Nếu mỗi monitor tự chứa danh sách người nhận riêng, thay đổi đội sở hữu hoặc kênh trực dễ để lại những đường gửi cũ.

Định tuyến trong Datadog nên gắn bốn quyết định với nhau: ai sở hữu, dịch vụ nào liên quan, môi trường nào chịu tác động và mức phản ứng cần thiết. Team, service, environment và priority là dữ liệu đầu vào cho những quyết định đó; chúng cần có ý nghĩa thống nhất trước khi viết rule.

Bài học hướng dẫn thiết kế hợp đồng tag, ma trận định tuyến, Notification Rules, kênh Team và đường On-Call phù hợp. Ví dụ sử dụng các đội và dịch vụ giả định. Nội dung là bản thiết kế để điều chỉnh trong môi trường được phép, không tạo rule hay gửi thông báo tới một đích thật.

Sau bài học, bạn có thể:

- Phân biệt điều kiện monitor với đường gửi thông báo.
- Thiết kế tag team, service, env và quy ước mức ưu tiên.
- Đọc đúng tagset của notification và phạm vi rule.
- Hiểu cách nhiều Notification Rules cùng khớp.
- Phân biệt Team notification channel với On-Call paging.
- Chọn fallback có ý nghĩa khi thiếu ownership hoặc tag.
- Kiểm tra ALERT, WARN, NO DATA và recovery trên toàn đường định tuyến.
- Chuyển ownership mà không để lại đường gửi trùng hoặc bỏ sót.

## 1. Tách bốn lớp trong đường định tuyến

```mermaid
flowchart LR
    A["Monitor và nhóm phát hiện điều kiện"] --> B["Tagset và trạng thái notification"]
    B --> C["Notification Rules hoặc recipients trực tiếp"]
    C --> D["Kênh Team, integration hoặc On-Call Team"]
    D --> E["Người trực và quy trình phản ứng"]
```

Các lớp có trách nhiệm khác nhau:

| Lớp | Câu hỏi |
| --- | --- |
| Query và evaluation | Điều kiện nào đạt trên dữ liệu nào? |
| Metadata và nhóm | Cảnh báo thuộc service, env, team nào? |
| Notification routing | Đích nào nhận chuyển trạng thái này? |
| On-Call hoặc công cụ nhận | Người nào được gọi, theo lịch và escalation nào? |

Một dòng service trong body không tự đặt scope dữ liệu. Một tag team không tự tạo lịch trực. Một kênh Slack nhận tin cũng không tự có người nhận trách nhiệm.

Thiết kế cần nối được các lớp, đồng thời biết kiểm tra ở lớp nào khi thông báo đi sai.

## 2. Team, service và environment phục vụ những quyết định nào?

### 2.1. Team là ownership vận hành

Team nên chỉ ra đội chịu trách nhiệm ban đầu hoặc đội sở hữu tài nguyên được giám sát. Giá trị cần ổn định và có thể tìm được người duy trì.

Ví dụ:

```text
team:billing-platform
team:database-platform
team:network-operations
```

Một monitor của invoice-api thường cần tới đội sở hữu API trước. Nếu điều tra cho thấy database liên quan, đội đó phối hợp với Database Platform theo runbook. Không cần gửi mọi API alert tới mọi đội phụ thuộc từ đầu.

### 2.2. Service là đơn vị kỹ thuật cần quan sát

Service cần khớp tên dịch vụ mà hệ thống và Catalog đang dùng. Ví dụ:

```text
service:invoice-api
service:ledger-worker
service:billing-web
```

Team có thể sở hữu nhiều service. Một service có thể dùng nhiều dependency, nhưng không vì thế mà monitor phải gắn mọi service phụ thuộc vào cùng một key.

Định nghĩa “service của monitor” cần rõ: dịch vụ chịu ảnh hưởng hay thành phần phát metric? Với monitor database dùng chung, service có thể là dịch vụ hạ tầng, còn thông báo cần giải thích phạm vi workload liên quan riêng.

### 2.3. Environment xác định ngữ cảnh phản ứng

Một lỗi prod và một lỗi dev không nhất thiết có cùng cách gọi người. Tuy nhiên, staging phục vụ một đợt phát hành quan trọng có thể cần phản ứng riêng theo thỏa thuận.

Quy ước mẫu:

| Tag | Ý nghĩa thiết kế |
| --- | --- |
| env:prod | Phục vụ vận hành chính thức |
| env:staging | Môi trường tiền sản xuất theo quy định tổ chức |
| env:dev | Phát triển hoặc kiểm tra nội bộ |

Không dùng đồng thời prod, production và prd như thể rule tự hiểu chúng là một. Nếu có giá trị cũ, cần kế hoạch ánh xạ và kiểm tra.

### 2.4. Bốn trục phải dẫn tới hành động

Một policy chỉ ghi “prod gửi người trực, staging gửi Slack” có thể quá thô. Cần thêm ownership, trạng thái, priority và chức năng mà monitor đang bảo vệ.

Đừng chỉ phân loại theo tên môi trường mà bỏ qua một tác vụ nội bộ quan trọng hoặc một monitor prod không cần gọi ngoài giờ.

## 3. Priority khác trạng thái monitor

### 3.1. Trạng thái cho biết điều kiện, priority cho biết tầm quan trọng

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Monitor status | OK, WARN, ALERT, NO DATA | Kết quả và tình trạng theo quy tắc monitor |
| Monitor priority | P1 đến P5 | Mức quan trọng được gán cho monitor |
| Urgency của Page | HIGH, LOW hoặc DYNAMIC | Cách On-Call thông báo tới người trực |
| Quy ước routing tag | routing_priority:p1 | Dữ liệu tag do tổ chức dùng để khớp rule |

Datadog hỗ trợ Monitor Priority P1–P5, với P1 cao nhất. [Notifications — Priority](https://docs.datadoghq.com/monitors/notify/#priority)

Một monitor P3 vẫn có thể ALERT. Một monitor P1 vẫn có thể WARN hoặc NO DATA. Priority không tự thay threshold và không tự nói mức tác động hiện tại.

### 3.2. Định nghĩa priority theo phản ứng

Một ma trận minh họa:

| Priority | Ý nghĩa do đội thống nhất | Phản ứng có thể thiết kế |
| --- | --- | --- |
| P1 | Tín hiệu quan trọng, cần phản ứng nhanh khi điều kiện nghiêm trọng | Đường On-Call và escalation phù hợp |
| P2 | Rủi ro lớn hoặc tác động đáng kể | Đường trực theo policy của đội |
| P3 | Cần xử lý có kế hoạch | Kênh sở hữu và theo dõi công việc |
| P4–P5 | Thông tin, xu hướng hoặc mức ít khẩn cấp hơn | Kênh ít gián đoạn, review định kỳ |

Đây là quy ước minh họa, không phải định nghĩa bắt buộc cho mọi tổ chức. Đội cần viết mục tiêu thời gian và hành động cụ thể nếu sử dụng các mức này.

### 3.3. Phân biệt Priority field và tag cùng tên

Notification Rules khớp tagset. Nếu rule sử dụng một tag biểu diễn priority, phải biết tag đó đến từ đâu và có đồng bộ với Priority field hay không.

Bài này dùng tag riêng:

```text
Monitor Priority: P1
Monitor tag: routing_priority:p1
```

routing_priority là quy ước của ví dụ, không phải field tự động do Datadog tạo. Hai giá trị phải được duy trì nhất quán nếu tổ chức chọn cách này.

Nếu routing trực tiếp theo Monitor Priority trong On-Call hoặc conditional variables, dùng cú pháp của lớp đó. Đừng mặc định đổi Priority field sẽ tự đổi mọi tag tùy chỉnh.

### 3.4. Tránh hai nguồn ưu tiên mâu thuẫn

Ví dụ một monitor có Priority P1 nhưng routing_priority:p4 có thể hiển thị quan trọng mà không đi đường trực như mong đợi.

Cách kiểm soát:

- Chọn nguồn ưu tiên chính.
- Nếu cần tag phụ, quy định cách đồng bộ.
- Kiểm tra cả khi tạo và khi đổi priority.
- Ghi rõ trường nào từng rule đang đọc.
- Thử giá trị thiếu hoặc không hợp lệ.

Không thêm một nhãn priority mới chỉ để tiện viết rule mà không có chủ sở hữu dữ liệu đó.

## 4. Monitor tags, data tags và notification tagset

### 4.1. Metadata không tự lọc dữ liệu

Monitor tags được quản lý riêng với tag do Agent hoặc integration gửi. Query vẫn cần scope dữ liệu đúng. [Configure Monitors — Add Metadata](https://docs.datadoghq.com/monitors/configuration/#add-metadata)

Ví dụ:

```text
Monitor tag: env:prod
Query: vẫn lấy cả prod và staging
```

Tag env:prod ở monitor không tự loại staging khỏi query. Nếu dùng metadata này để routing, có thể gửi cảnh báo của nhóm staging vào đường prod.

### 4.2. Tagset của notification gồm monitor và nhóm

Trong multi alert, Datadog khớp rule trên hợp của monitor tags và tags của nhóm phát cảnh báo. Nếu cùng key có nhiều giá trị, các giá trị đó đều được xét. [Notification Rules — How Matching Works](https://docs.datadoghq.com/monitors/notify/notification_rules/#how-matching-works)

Ví dụ:

```text
Monitor tags:
  team:billing-platform
  managed_by:observability

Firing group:
  service:invoice-api
  env:prod
  region:ap-southeast-1
```

Tagset phục vụ rule có cả ownership cố định lẫn ngữ cảnh của nhóm. Một monitor dùng chung có thể gửi khác nhau theo các group nếu dữ liệu và thiết kế hỗ trợ.

### 4.3. Đừng gắn một giá trị cố định sai cho monitor đa nhóm

Ví dụ nguy hiểm về logic:

```text
Monitor tag: env:prod
Firing group: env:staging
```

Tagset có thể chứa cả hai giá trị. Rule chọn env:prod vẫn có thể khớp, dù nhóm đang xem thuộc staging.

Nếu monitor theo nhiều environment, hãy để môi trường của nhóm được biểu diễn rõ và tránh metadata cố định mâu thuẫn. Tương tự, monitor theo service của nhiều đội không nên gắn team cố định sai cho mọi group.

### 4.4. Tag quản lý nên có quy ước riêng

Có thể dùng một tag quản lý như:

```text
managed_by:observability
```

Nó giúp giới hạn các rule kiểm tra chất lượng metadata hoặc những policy đang được đội quan sát duy trì.

Tag này chỉ là ví dụ thiết kế. Không tự gán cho mọi monitor trong tổ chức nếu chưa có quy ước quản lý tương ứng.

## 5. Thiết kế hợp đồng metadata trước khi tạo rule

Một hợp đồng minh họa:

| Trường | Bắt buộc theo policy mẫu | Nguồn và người duy trì |
| --- | --- | --- |
| team | Có ownership xác định | Đội sở hữu hoặc Catalog phù hợp |
| service | Có hoặc nằm trong group đúng | Chủ sở hữu dịch vụ |
| env | Có hoặc nằm trong group đúng | Quy ước environment |
| Priority field | Có cho monitor vận hành | Đội sở hữu cùng quy trình review |
| routing_priority | Nếu rule dùng tag này | Đồng bộ với Priority field theo policy |
| managed_by | Cho tập monitor thuộc policy | Đội quản lý observability |
| Runbook | Có cho đường trực quan trọng | Đội xử lý chính |

Hợp đồng cần ghi cả giá trị hợp lệ. Một tag team tồn tại nhưng trỏ tới đội không còn hoạt động chưa đủ bảo đảm ownership.

### 5.1. Service dùng chung nhiều environment

Nếu invoice-api có prod và staging, có thể dùng:

- Monitor riêng cho từng môi trường, metadata cố định khớp query.
- Một monitor theo nhóm env/service, routing dựa trên group.

Cả hai có thể phù hợp. Chọn theo khả năng hiểu query, policy và cách thay đổi cấu hình. Đừng dùng một monitor chung nếu mọi nhánh nội dung và routing trở nên khó kiểm chứng.

### 5.2. Ownership service có thể thay đổi

Catalog hoặc tài liệu sở hữu cần phản ánh đội đang có trách nhiệm vận hành. Tên repository hoặc người tạo monitor không luôn là đội xử lý hiện tại.

Một rule dựa theo service tốt cần có nơi duy trì mapping service → team. Nếu mapping này lỗi thời, rule đúng cú pháp vẫn gửi sai người.

### 5.3. Kiểm tra dữ liệu thiếu có chủ đích

Thiết kế trước cho các trường hợp:

```text
Thiếu team.
Service chưa có trong Catalog.
Team có tên nhưng chưa có notification channel.
Thiếu env.
routing_priority không hợp lệ hoặc không khớp Priority field.
Group mới chưa từng xuất hiện.
```

Fallback cần nói ai nhận trách nhiệm phân loại và sửa metadata, thay vì trở thành một hộp thư không ai theo dõi.

## 6. Notification Rules khớp và hợp người nhận

### 6.1. Một rule có scope và recipients

Notification Rules tập trung hóa việc chọn người nhận theo tag và điều kiện. Datadog khuyến nghị dùng chúng khi quản lý routing của nhiều monitor. [Notifications — Notification Recipients](https://docs.datadoghq.com/monitors/notify/#notification-recipients)

Một rule cần có:

- Tên nói rõ mục đích.
- Scope chính xác.
- Người sở hữu rule.
- Recipients hoặc cơ chế dynamic routing.
- Các điều kiện trạng thái nếu dùng.
- Cách xác minh coverage và kết quả gửi.

### 6.2. Cú pháp scope cần đúng lớp

Ví dụ:

```text
team:billing-platform AND env:prod
```

```text
team:billing-platform AND service:(invoice-api OR ledger-worker)
```

```text
team:billing-platform AND env:prod AND routing_priority:(p1 OR p2)
```

Notification Rule scope hỗ trợ AND, OR, NOT và wildcard dạng key:*. Partial wildcard như service:invoice-* không được hỗ trợ ở lớp này. [Notification Rules — Scope Syntax](https://docs.datadoghq.com/monitors/notify/notification_rules/#configure-the-scope)

Đừng sao một query hợp lệ trong Metrics Explorer, monitor search hoặc On-Call routing rồi mặc định nó hợp lệ ở Notification Rules.

### 6.3. Nhiều rule khớp sẽ cộng recipients

Notification Rules không phải chuỗi “rule đầu thắng rồi bỏ các rule sau”. Nếu nhiều rule cùng khớp, recipients được hợp và loại trùng.

Ví dụ:

| Rule | Scope | Recipients minh họa |
| --- | --- | --- |
| R1 | team:billing-platform | Kênh chat Billing |
| R2 | team:billing-platform AND env:prod AND routing_priority:(p1 OR p2) | On-Call Team Billing |
| R3 | team:billing-platform AND service:invoice-api | Kênh trao đổi Invoice |

Notification invoice-api/prod/p1 có thể tới cả ba đích. Đây có thể là thiết kế có chủ đích, nhưng không nên là bất ngờ.

### 6.4. Rule hẹp không ghi đè rule rộng

Thêm một rule “staging chỉ gửi chat” không tự vô hiệu một rule rộng đang gửi mọi Billing notification tới On-Call.

Cần sửa scope của rule rộng hoặc thiết kế lại việc phân lớp. Đừng trông chờ thứ tự hiển thị tạo ra cơ chế override không tồn tại.

### 6.5. Khác đích vẫn có thể gọi cùng một người nhiều lần

Deduplicate recipients giúp tránh trùng cùng đích theo cơ chế hệ thống. Nhưng hai đích khác nhau có thể cùng gọi một người hoặc cùng một đội.

Ví dụ, một rule gửi Datadog On-Call, rule khác gửi một integration paging bên ngoài mà cùng người trực nhận. Đây là hai đường phản ứng cần được thiết kế, không phải vấn đề chỉ giải quyết bằng loại trùng recipient string.

## 7. Ma trận định tuyến mẫu

### 7.1. Mục tiêu của policy

Giả sử Billing Platform sở hữu invoice-api và ledger-worker. Nhóm muốn:

- Mọi trạng thái liên quan tới dịch vụ của đội có một kênh theo dõi.
- Prod mức P1/P2 có đường On-Call.
- WARN có mức phản ứng khác ALERT theo policy downstream.
- Staging/dev không đi đường trực prod mặc định.
- Thiếu metadata được phát hiện và có người sửa.
- Recovery tới được đường nhận cần đóng vòng phản ứng.

### 7.2. Ma trận quyết định

| Ownership | Environment | Priority theo policy | Đích thiết kế |
| --- | --- | --- | --- |
| Billing Platform | Prod | P1/P2 | Kênh đội và On-Call Team |
| Billing Platform | Prod | P3–P5 | Kênh đội, theo dõi theo mức |
| Billing Platform | Staging/dev | Các mức bình thường của policy | Kênh đội |
| Chưa xác định đầy đủ | Trong tập được quản lý | Bất kỳ | Đích triage metadata được chỉ định |
| Service hạ tầng dùng chung | Theo scope | Theo hợp đồng sở hữu | Đội nền tảng chính và phối hợp khi có bằng chứng |

Ma trận này xác định nơi notification đi tới. On-Call Team còn cần policy riêng về urgency, lịch và escalation.

NO DATA cần được xem như một tình huống riêng để quyết định mức phản ứng. Mất tín hiệu quan trọng có thể cần đường trực; nó không tự trở thành ít khẩn cấp chỉ vì không phải ALERT.

### 7.3. Đặc tả rule mẫu

```text
R1 — Billing visibility
Scope:
  managed_by:observability AND team:billing-platform
Recipients:
  Kênh Team Billing Platform cho các chuyển trạng thái cần theo dõi.

R2 — Billing production high-priority lifecycle
Scope:
  managed_by:observability AND team:billing-platform
  AND env:prod AND routing_priority:(p1 OR p2)
Recipients:
  On-Call Team Billing theo policy đã kiểm thử,
  gồm đường nhận các trạng thái cần thiết để giữ vòng đời cảnh báo.

R3 — Managed monitor metadata gaps
Scope:
  managed_by:observability AND
  (NOT team:* OR NOT service:* OR NOT env:* OR NOT routing_priority:*)
Recipients:
  Kênh triage metadata có chủ sở hữu.
```

Đây là đặc tả để điền vào giao diện phù hợp, không phải YAML hay JSON API của Datadog. Các tên đích chưa đại diện cho recipient thực.

R3 chỉ phát hiện một số trường thiếu theo tagset. Nó không chứng minh team có tồn tại, service có owner hoặc priority field đồng bộ với tag.

### 7.4. Kết quả khớp dự kiến

| Notification | Rule dự kiến | Đích |
| --- | --- | --- |
| Billing/prod/invoice-api/p1 | R1, R2 | Kênh đội và On-Call |
| Billing/staging/invoice-api/p1 | R1 | Kênh đội |
| Billing/prod/ledger-worker/p3 | R1 | Kênh đội |
| Thiếu team trong tập managed | R3 nếu điều kiện đúng | Triage metadata |
| Billing/prod/p1 nhưng thiếu service | R1, R2, R3 | Vẫn có visibility, đồng thời cần sửa metadata |

Hàng cuối cho thấy rule kiểm tra dữ liệu thiếu không phải rule override. Đội cần quyết định có cho phép routing khẩn cấp tiếp tục khi thiếu một trường hay phải điều chỉnh scope chặt hơn.

### 7.5. Kiểm tra điều kiện bằng dữ liệu thật

Với từng hàng, ghi monitor tags, group tags, trạng thái và Priority field. Đừng chỉ nhìn tên monitor hoặc một tag service trên dashboard.

Nếu dùng monitor đa môi trường, tạo ca thử có group staging nhưng monitor metadata không gắn env:prod cố định. Đây là điểm cần xác minh trước khi mở rộng policy.

## 8. Team channel, integration handle và On-Call

### 8.1. Cùng tên đội nhưng khác loại đích

| Biểu diễn | Vai trò |
| --- | --- |
| team:billing-platform | Tag ownership dùng trong dữ liệu hoặc metadata theo thiết kế |
| @team-billing-platform | Đích notification tới channel đã cấu hình cho Team |
| @oncall-billing-platform | Đường tạo Page tới On-Call Team đã được onboard |
| @slack-billing-platform | Handle integration cụ thể nếu đã được cấu hình |

Không suy chỉ từ tên rằng mọi đích này có cùng hành vi.

Datadog Teams có thể gắn notification channel; mention @team-handle được chuyển tới channel đó. [Teams — Notification Channel](https://docs.datadoghq.com/account_management/teams/#send-notifications-to-a-specific-communication-channel)

Một team tag không có Team thực tương ứng có thể chỉ có ý nghĩa như tag. Cần kiểm tra Team, handle và notification channel thật.

### 8.2. Kênh chat không thay lịch trực

Một channel có nhiều thành viên không bảo đảm có người đang nhận trách nhiệm. Nếu yêu cầu cần paging, lịch trực hoặc escalation, cấu hình đường phù hợp.

Đội có thể dùng Datadog On-Call hoặc công cụ đã tích hợp theo quy trình của tổ chức. Nội dung bài không yêu cầu chuyển mọi hệ thống paging sang một sản phẩm.

### 8.3. Mention On-Call cần đủ vòng đời

Để tạo Page từ monitor, Datadog dùng handle với tiền tố oncall-. Khi monitor phục hồi, Page tự resolve nếu recovery notification có mention Team On-Call tương ứng. Nếu mention chỉ nằm trong is_alert, recovery có thể không đóng Page tự động. [On-Call Pages — Monitors](https://docs.datadoghq.com/incident_response/on-call/pages/#trigger-pages-from-monitors)

Đây là lý do routing cần kiểm tra cả ALERT và recovery. Một alert tới đúng người nhưng recovery đi đường khác vẫn là một thiết kế chưa hoàn chỉnh.

### 8.4. Đừng dùng người nhận trực tiếp để giả lập ownership dài hạn

Gửi thẳng tới một cá nhân có thể phù hợp trong thử nghiệm hoặc một trường hợp đã thống nhất. Với monitor vận hành lâu dài, thay đổi nhân sự dễ làm đường gửi lỗi thời.

Ưu tiên đích gắn với trách nhiệm và được đội duy trì. Sau đó kiểm tra ai thực sự nhận theo lịch và cấu hình downstream.

## 9. Dynamic routing theo Team hoặc Catalog

### 9.1. Cơ chế động khác với tự ghép chuỗi handle

Dynamic routing của Notification Rules dùng cấu hình Teams/Catalog để xác định channel. Tài liệu hiện nêu tính năng này ở Preview, nên khả năng sử dụng phụ thuộc tài khoản. [Notification Rules — Dynamic Routing](https://docs.datadoghq.com/monitors/notify/notification_rules/#dynamic-routing)

Các lựa chọn chính:

| Cách xác định | Dữ liệu cần có |
| --- | --- |
| Service-based | Service được định danh và có Team sở hữu trong Catalog |
| Team-based | Team được định danh và có channel phù hợp |
| Fallback recipients | Đích nhận khi không giải được mapping hoặc channel |

Các đích được tài liệu liệt kê cho cơ chế này gồm Slack, email, PagerDuty và Microsoft Teams. Không mặc định mọi đích khác tự được suy ra từ cùng một cấu hình.

### 9.2. Service-based phù hợp khi ownership được duy trì trong Catalog

Ví dụ:

```text
service:invoice-api
→ Catalog xác định owner Billing Platform
→ Notification channel của Team
```

Khi ownership chuyển đội, mapping và cấu hình channel cần được cập nhật. Điều này có thể giảm số rule tĩnh phải sửa, nhưng chỉ hiệu quả nếu Catalog có dữ liệu đúng.

Không coi một service tồn tại trong telemetry là đã chắc chắn có owner và channel trong Catalog.

### 9.3. Team-based phù hợp khi team tag là nguồn trách nhiệm rõ

Ví dụ:

```text
team:database-platform
→ Team tương ứng
→ Channel đã cấu hình
```

Nếu monitor theo service của nhiều đội, team tag cố định có thể không đại diện mọi group. Cần chọn nguồn ownership phù hợp thay vì chỉ chọn cơ chế dễ cấu hình nhất.

### 9.4. Fallback chỉ chạy khi đi vào đúng cơ chế

Giả sử một dynamic rule có scope:

```text
managed_by:observability AND env:prod AND service:*
```

Một notification có service nhưng lookup không ra owner có thể đi fallback của cơ chế động. Một notification thiếu hẳn service có thể không khớp scope, nên không đi vào rule để dùng fallback.

Cần kiểm tra hai lớp:

1. Notification có khớp rule không?
2. Sau khi khớp, recipient có được resolve không?

Đây là hai nguyên nhân khác nhau của việc không có người nhận.

### 9.5. Rà soát cấu hình vẫn cần thiết

Một routing rule cho notification thiếu tag không tự phát hiện mọi monitor thiếu metadata. Nó chỉ có cơ hội xử lý khi có notification tương ứng đi qua.

Do đó, rule R3 trong ví dụ không thay việc rà soát monitor metadata. Đội cần kiểm tra cả cấu hình chưa từng cảnh báo, service mới và mapping chưa có owner.

## 10. Routing theo Priority ở từng lớp

### 10.1. Notification Rules theo tag

Nếu tổ chức dùng routing_priority, scope có thể là:

```text
team:billing-platform AND env:prod AND routing_priority:(p1 OR p2)
```

Đây là phép khớp tag. Nó cần tag có giá trị đúng và được duy trì theo policy.

Tài liệu Datadog minh họa định tuyến tập trung theo team, service, env và priority tags. [Monitor Notification Rules — Tag-driven Routing](https://www.datadoghq.com/blog/monitor-notification-rules/)

Đừng dùng một ví dụ trong blog làm bằng chứng rằng mọi field và tag có cùng biểu diễn ở mọi lớp.

### 10.2. Conditional variables theo Priority field

Datadog hỗ trợ is_priority với P1 đến P5. Có thể dùng khi một monitor hoặc một nhóm monitor cần logic cục bộ dễ kiểm tra. [Notification Variables](https://docs.datadoghq.com/monitors/notify/variables/#conditional-variables)

Ví dụ minh họa cho monitor có group by env, cùng một đội sở hữu:

```text
Thông tin và bằng chứng của monitor ở đây.

@team-billing-platform

{{#is_exact_match "env.name" "prod"}}
  {{#is_priority 'P1'}}
    @oncall-billing-platform
  {{/is_priority}}
  {{#is_priority 'P2'}}
    @oncall-billing-platform
  {{/is_priority}}
{{/is_exact_match}}
```

Các handle là ví dụ cần thay bằng đích đã cấu hình. Env phải có trong ngữ cảnh biến của monitor. Đoạn này dùng Priority field và không đọc tag routing_priority.

Mention On-Call không bị khóa trong is_alert nên có thể còn hiện ở nhánh recovery nếu các điều kiện vẫn đúng. Dù vậy, phải thử mọi chuyển trạng thái liên quan.

### 10.3. Không trộn hai cơ chế mà không có lý do

Nếu Notification Rules đã thêm On-Call recipient và message còn có conditional handle tương tự, có thể tồn tại nhiều đường tới cùng một đội.

Chọn nơi quản lý policy chính. Chỉ giữ logic cục bộ khi có ngoại lệ rõ, chủ sở hữu và kiểm thử. Khi chuyển sang rule tập trung, rà soát handle cũ thay vì để cả hai tồn tại vô thời hạn.

### 10.4. Priority override cần được kiểm tra theo luồng

Datadog có thể override priority trong notification message. Nếu dùng, cần hiểu nó thay đổi giá trị nào và routing downstream đang đọc field hay tag nào.

Không giả định một override trong message tự đồng bộ tag tùy chỉnh routing_priority. Cách đơn giản là giảm số nguồn ưu tiên phải đồng bộ và kiểm tra kết quả notification thực tế.

## 11. On-Call routing trong Team

### 11.1. Đây là lớp downstream

Sau khi notification đã hướng tới một On-Call Team, Team đó có thể định tuyến theo priority, tags, monitor status hoặc giờ hỗ trợ.

Khác với Notification Rules cộng recipients, On-Call routing được cấu hình theo Team và xử lý từ trên xuống với fallback ở cuối. Cú pháp dùng các trường như tags.env, groups, priority và alert_status. [On-Call Routing Rules](https://docs.datadoghq.com/incident_response/on-call/routing_rules/)

Không đưa query tags.env:prod của lớp này sang Notification Rule scope rồi mặc định hai cú pháp tương đương.

### 11.2. Ví dụ dựa trên Monitor Priority

Một điều kiện On-Call minh họa:

```text
tags.env:prod AND priority:(1 OR 2)
```

Ở lớp này, priority là số 1–5 trong cú pháp được tài liệu mô tả. Nó khác chữ P1/P2 trong conditional variable và khác giá trị tag tùy chỉnh p1/p2.

Thiết kế minh họa của Team:

```text
Điều kiện cụ thể:
  Prod, priority 1 hoặc 2
Đích:
  Escalation policy của đội
Urgency:
  DYNAMIC hoặc mức đã thống nhất

Các điều kiện khác:
  Theo chính sách của Team

Cuối cùng:
  Fallback tới escalation policy đã được chỉ định
```

Đặc tả này chưa phải payload API.

### 11.3. Urgency không phải Monitor Priority

Với dynamic urgency từ monitor, WARN có thể được chuyển thành low urgency và ALERT thành high urgency theo cơ chế On-Call. [On-Call Pages — Dynamic Urgencies](https://docs.datadoghq.com/incident_response/on-call/pages/#monitors-and-dynamic-urgencies)

Vì vậy, một monitor P1 không nhất thiết nghĩa mọi trạng thái đều có cùng cách gọi người. Team cần kiểm tra hành vi của ALERT, WARN, NO DATA và recovery theo policy thực.

Đặc biệt, đừng suy cách ánh xạ mọi trạng thái từ tên hiển thị. Dùng notification/Page thực tế trong môi trường thử để xác nhận.

### 11.4. Giờ hỗ trợ phải gắn với mục tiêu phản ứng

Support hours có thể giữ notification escalation tới khung hỗ trợ tiếp theo hoặc bỏ qua rule để xét nhánh tiếp theo, tùy lựa chọn. Page được tạo và người được báo ngay không phải luôn cùng thời điểm.

Với tín hiệu yêu cầu phản ứng liên tục, đừng đặt giờ hỗ trợ giới hạn theo thói quen mà không kiểm tra đường ngoài giờ. Với tín hiệu có thể xử lý trong giờ làm việc, policy cần mô tả rõ điều gì xảy ra vào buổi tối hoặc cuối tuần.

Không dùng downtime của monitor để thay mọi logic giờ hỗ trợ khi mục tiêu vẫn cần giữ quan sát và đường phản ứng khác nhau.

## 12. Fallback thực sự và rule quá rộng

### 12.1. Một rule rộng không tự là “chỉ khi chưa có ai nhận”

Ví dụ:

```text
Scope: managed_by:observability
Recipient: central-triage
```

Trong Notification Rules, rule này có thể khớp mọi notification thuộc tập managed và thêm central-triage dù rule ownership đã khớp.

Nếu đó là visibility có chủ đích, đặt tên rõ. Nếu bạn muốn fallback chỉ khi không resolve được owner, cần một cơ chế hoặc điều kiện thực sự biểu diễn điều đó.

### 12.2. Ba loại fallback khác nhau

| Loại | Khi nào dùng | Cần kiểm tra |
| --- | --- | --- |
| Dynamic routing fallback | Rule đã khớp nhưng không giải được Team/channel | Đích có chủ sở hữu và không che lỗi mapping |
| Rule theo tag thiếu cụ thể | Notification thiếu trường bắt buộc | Chỉ xử lý lúc notification xuất hiện, không tự audit mọi monitor |
| On-Call fallback | Alert đã tới Team nhưng không đi nhánh cụ thể | Escalation policy cuối có thể xử lý |

Không gọi cả ba là “default receiver” rồi bỏ qua điều kiện kích hoạt.

### 12.3. Fallback không phải nơi giữ cảnh báo mãi mãi

Đội triage cần:

- Biết cảnh báo chưa được gán đúng vì thiếu gì.
- Có người nhận trách nhiệm xử lý ban đầu.
- Chuyển tới owner phù hợp.
- Sửa metadata hoặc mapping.
- Xác nhận lần tiếp theo đi đúng đường.

Nếu cảnh báo của cùng service luôn vào fallback, đó là lỗi cấu hình cần xử lý, không phải một policy ổn định.

## 13. Kiểm tra coverage và kết quả khớp

### 13.1. Dùng coverage như điểm bắt đầu

Trang Notification Rules có scope, coverage và recipients. Một monitor có Recipient Summary thể hiện các đích được thêm từ rule; màn hình edit còn có thể cho biết rule có thể khớp khi nhóm mới xuất hiện.

Coverage giúp tìm phạm vi, nhưng không thay thử từng trạng thái và group. Một rule hiện khớp một số monitor không chứng minh mọi service kỳ vọng đã có đủ tag.

### 13.2. Lập bộ ca thử theo policy

| Ca | Điều kiện | Kết quả mong muốn của policy mẫu |
| --- | --- | --- |
| T1 | Billing/prod/invoice-api/p1 ALERT | Kênh đội và đường On-Call |
| T2 | Billing/staging/invoice-api/p1 ALERT | Kênh đội, không đường prod |
| T3 | Billing/prod/ledger-worker/p3 ALERT | Kênh đội |
| T4 | Billing/prod/p1 WARN | Đúng đường lifecycle, urgency theo policy downstream |
| T5 | Billing/prod/p1 NO DATA | Chủ sở hữu tín hiệu mất nhận được theo thiết kế |
| T6 | T1 phục hồi | Page/công cụ nhận đóng vòng đúng |
| T7 | Thiếu team | Đích triage metadata hoặc fallback phù hợp |
| T8 | Service chưa có owner Catalog | Dynamic fallback nếu rule đã khớp |
| T9 | Group mới env:staging | Không bị metadata env:prod cố định kéo sai đường |
| T10 | Priority field P1, tag p4 | Phát hiện không nhất quán trước khi sử dụng |

Ghi recipients thực tế, trạng thái Page nếu có và cách hiển thị body. Đừng chỉ đánh dấu “tin đã đến Slack” cho toàn đường phản ứng.

### 13.3. Kiểm tra recovery tới đúng đích

Một chu kỳ đầy đủ:

```text
OK → ALERT
Người trực nhận đúng Page.
Người trực bắt đầu xử lý.
Monitor chuyển trạng thái phục hồi.
Recovery tới đường cần thiết.
Page được đóng theo cấu hình.
```

Nếu Page còn mở, kiểm tra mention trong recovery, routing rule và sự kiện downstream. Đừng Resolve thủ công rồi bỏ qua lỗi routing chưa được sửa.

### 13.4. Thử gửi là tác động thật

Test notification có thể gửi tới recipients đang cấu hình. Dùng monitor/kênh thử hoặc đích đã được phép, và kiểm tra cấu hình trước khi bấm chạy thử.

Kiểm tra đường gửi không thay kiểm tra query/evaluation. Ngược lại, monitor đánh giá đúng chưa bảo đảm người trực đã được gọi.

## 14. Tình huống: staging vô tình gọi người trực prod

### 14.1. Cấu hình ban đầu

Một monitor dùng chung group by env/service:

```text
Query có cả prod và staging.
Monitor tags có env:prod, team:billing-platform.
Rule prod high-priority gửi On-Call.
```

Một nhóm staging ALERT. Người trực prod nhận Page.

### 14.2. Phân tích đúng lớp

Cần ghi:

- Monitor query có scope gì?
- Group gây alert có env nào?
- Monitor tags có env cố định gì?
- Notification tagset cuối cùng có các giá trị nào?
- Những Notification Rules nào đã khớp?
- Có handle trực tiếp trong body không?

Nếu tagset chứa cả env:prod và env:staging, rule prod có thể khớp vì metadata cố định. Đây là vấn đề hợp đồng scope/metadata, không phải threshold staging quá thấp.

### 14.3. Sửa thiết kế

Các lựa chọn:

- Tách monitor theo environment và giữ metadata khớp query.
- Hoặc bỏ env cố định mâu thuẫn, dùng group env đúng và kiểm tra policy đa môi trường.

Sau đó thử lại prod, staging, NO DATA và recovery. Không chỉ tạo thêm một rule staging vì rule hẹp không tự hủy rule prod đã khớp.

### 14.4. Xác nhận không còn đường cũ

Kiểm tra cả Notification Rules và handles trong message. Nếu một handle On-Call còn tồn tại trực tiếp, staging có thể tiếp tục Page dù rule đã được sửa.

Đường định tuyến thực tế là tổng các cấu hình đang tham gia. Việc sửa một rule chưa đủ nếu còn một nguồn recipient khác.

## 15. Tình huống: chuyển service sang đội mới

### 15.1. Xác định những nơi ownership được dùng

Một lần chuyển invoice-api từ Billing Platform sang Finance Runtime có thể liên quan:

- Catalog owner.
- Team association.
- Monitor team tag.
- Rule tĩnh theo service hoặc team.
- Recipient trực tiếp trong body.
- Dynamic routing mapping.
- On-Call Team và escalation.
- Runbook, dashboard và nội dung notification.
- Công cụ nhận bên ngoài.

Không suy đổi một tag sẽ cập nhật tất cả các nơi.

### 15.2. Làm một thay đổi có thể kiểm tra

Chuẩn bị ma trận trước/sau:

| Nội dung | Trước | Sau |
| --- | --- | --- |
| Owner | Billing Platform | Finance Runtime |
| Kênh theo dõi | Kênh Billing | Kênh Finance Runtime |
| Đường trực | On-Call Billing | On-Call Finance Runtime |
| Runbook | Owner cũ | Owner mới xác nhận |
| Fallback | Đích cũ theo policy | Đích phù hợp sau chuyển |

Nếu dùng giai đoạn cùng nhận, ghi rõ mục đích và thời gian kết thúc. Hai đội cùng nhận vô thời hạn có thể tạo cảm giác “đội kia sẽ xử lý”.

### 15.3. Kiểm thử cả đường cũ và mới

Cần xác nhận:

1. Notification của service tới đội mới.
2. Recovery đóng vòng ở đường đã tạo cảnh báo.
3. Đội cũ không còn Page ngoài giai đoạn đã thỏa thuận.
4. Fallback không bị kích hoạt vì mapping chưa đủ.
5. Nội dung và runbook nói đúng owner.
6. Monitor cho service khác của đội cũ không bị ảnh hưởng.

Thay ownership là thay đổi hành vi vận hành, nên kết quả cần được quan sát trên các trường hợp cụ thể.

## 16. Chẩn đoán lỗi định tuyến

| Triệu chứng | Kiểm tra đầu tiên |
| --- | --- |
| Không có người nhận | Rule có khớp tagset không, recipients có resolve không? |
| Sai team | team/service mapping, group tags và monitor tags |
| Staging gọi trực prod | env cố định, rule rộng, handle trực tiếp |
| Nhiều đội cùng được gọi | Các rule cùng khớp, nhiều integration hoặc fallback rộng |
| Priority đổi nhưng routing không đổi | Rule đọc Priority field hay tag tùy chỉnh? |
| Chat tới nhưng không có Page | Đích Team channel khác On-Call handle |
| Page không đóng khi phục hồi | Recovery có nhắc đúng On-Call Team không? |
| Group mới đi sai đường | Rule could-match, tag của group mới, giá trị thiếu |
| Chỉ một số service không nhận | Owner Catalog hoặc notification channel thiếu |
| Triage nhận mọi alert | Rule rộng đang cộng recipients thay vì fallback thực |
| Ngoài giờ không gọi như dự kiến | Support hours, hold/skip và fallback downstream |
| Chuyển đội xong vẫn gọi đội cũ | Handle cũ, rule chồng, Catalog hoặc công cụ nhận |

Khi điều tra, giữ một notification cụ thể làm điểm neo. Ghi monitor, group, thời gian, tagset, rule khớp và recipients cuối cùng.

Không sửa nhiều tầng cùng lúc nếu chưa biết đường gửi nào tạo ra kết quả.

## 17. Triển khai policy từng phạm vi

### Bước 1: Chọn một tập monitor có ownership rõ

Bắt đầu với một team và một vài service có metadata đủ. Chưa cần áp policy rộng cho toàn tổ chức khi chưa kiểm chứng quy ước.

### Bước 2: Chuẩn hóa và ghi hợp đồng

Xác định team, service, env, nguồn Priority và cách biểu diễn tag phụ nếu dùng. Ghi ngoại lệ cho monitor đa nhóm hoặc hạ tầng dùng chung.

### Bước 3: Viết ma trận trước rule

Mỗi hàng phải nói recipients và vòng đời mong muốn. Nếu chưa trả lời NO DATA hoặc recovery đi đâu, policy chưa đủ để tạo rule hoàn chỉnh.

### Bước 4: Cấu hình và kiểm tra phạm vi

So scope, coverage, Recipient Summary và handles hiện có. Xác định nhiều rule cùng khớp là chủ đích hay dư thừa.

### Bước 5: Thử theo bộ ca

Dùng các nhóm môi trường, priority và trạng thái đã định. Xác nhận cả nhận tin, urgency và kết thúc chu kỳ downstream.

### Bước 6: Chuyển dần khỏi cấu hình cũ

Ghi nơi nào quản lý routing chính. Loại hoặc điều chỉnh đường cũ sau khi đường mới đã được kiểm chứng theo quy trình của đội.

### Bước 7: Theo dõi ngoại lệ

Theo dõi các cảnh báo vào fallback, service mới, ownership đổi và priority không nhất quán. Mỗi ngoại lệ cần có người sửa dữ liệu hoặc policy.

Không coi giảm số tin là kết quả duy nhất. Cần biết cảnh báo quan trọng còn tới đúng người và đúng thời điểm.

## 18. Bài thực hành

### Phần A: Thiết kế hợp đồng tag

Chọn hai team và ba service giả định. Ghi:

- Service nào thuộc team nào.
- Environment hợp lệ.
- Priority field.
- Có dùng routing_priority không.
- Monitor theo một env hay group nhiều env.
- Ai duy trì mapping và fallback.

Chỉ ra một monitor mà việc gắn team cố định có thể không đúng cho mọi nhóm.

### Phần B: Tính kết quả rule khớp

Cho các rule:

```text
A: team:billing-platform → Kênh Billing
B: team:billing-platform AND env:prod → On-Call Billing
C: service:invoice-api → Kênh Invoice
```

Notification có team:billing-platform, env:prod, service:invoice-api.

1. Những rule nào khớp?
2. Đích nào nhận?
3. Nếu thêm rule staging, có hủy kết quả của B không?
4. Nếu muốn prod P3 không đi On-Call, cần sửa policy ở đâu?

A, B và C cùng khớp. Rule mới không tự override các rule đã khớp. Cần làm scope và các tầng downstream phù hợp với ma trận mong muốn.

### Phần C: Phân biệt Priority

Một monitor có Priority field P1 và tag routing_priority:p4.

1. Conditional is_priority 'P1' đọc gì?
2. Rule scope routing_priority:(p1 OR p2) có đọc cùng field không?
3. On-Call priority:(1 OR 2) dùng biểu diễn nào?
4. Thiết kế kiểm tra nào giúp phát hiện sai lệch?

Ghi rõ nguồn ưu tiên của từng lớp thay vì chỉ nói “priority đang là P1”.

### Phần D: Fallback

Thiết kế cho ba trường hợp:

- Notification thiếu hẳn service tag.
- Có service nhưng Catalog chưa có owner.
- Đã tới On-Call Team nhưng không khớp nhánh cụ thể.

Giải thích vì sao cùng một fallback không tự bao phủ cả ba lớp.

### Phần E: Kiểm tra vòng đời

Trong môi trường thử được phép, lập bảng cho ALERT, WARN, NO DATA và recovery:

```text
Monitor/group:
Tagset:
Priority field:
Rule khớp:
Recipients:
Đích chat:
Đích Page:
Urgency nếu có:
Kết quả recovery:
Ngoại lệ:
```

Không dùng cảnh báo tới người trực sản xuất như một thử nghiệm bất ngờ.

### Phần F: Chuyển ownership

Một service chuyển team. Liệt kê mọi nơi cần kiểm tra và viết kết quả mong muốn trước/sau. Thêm ca thử bảo đảm service còn lại của đội cũ không bị chuyển nhầm.

## 19. Câu hỏi tự kiểm tra

1. Team, service và env khác nhau thế nào về ý nghĩa định tuyến?
2. Vì sao tag env:prod của monitor không tự lọc dữ liệu prod?
3. Notification tagset trong multi alert gồm những gì?
4. Nếu monitor tag và group tag có cùng key nhưng khác value, rủi ro nào xuất hiện?
5. Notification Rules có dừng sau rule đầu khớp không?
6. Vì sao rule staging không tự ghi đè một rule prod quá rộng?
7. Priority field, priority tag và Page urgency khác nhau ở đâu?
8. Team notification channel khác On-Call Team như thế nào?
9. Vì sao recovery cần đi đúng đường đã tạo Page?
10. Dynamic routing fallback có giúp khi notification không khớp scope không?
11. Một rule catch-all rộng có thật sự chỉ nhận phần chưa được route không?
12. Khi chuyển ownership, cần xác nhận những kết quả cụ thể nào?

Định tuyến có thể kiểm chứng cần metadata rõ, scope đúng và vòng đời thông báo hoàn chỉnh. Khi team, service, environment và priority được duy trì nhất quán, mỗi cảnh báo có đường tới người chịu trách nhiệm mà không cần dựa vào việc ai đó tình cờ đọc một kênh chung.
