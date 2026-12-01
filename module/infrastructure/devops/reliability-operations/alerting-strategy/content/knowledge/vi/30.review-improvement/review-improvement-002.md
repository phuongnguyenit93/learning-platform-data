# Đo tỷ lệ cảnh báo dẫn đến hành động có ích

Một hệ thống cảnh báo tốt không chỉ phát hiện nhiều bất thường hoặc gửi notification thành công. Nó cần giúp người trực đưa ra quyết định đúng: điều tra một triệu chứng, giảm thiểu tác động, khôi phục dịch vụ, tạo công việc có owner hoặc thực hiện biện pháp phòng ngừa trước khi người dùng bị ảnh hưởng. Nếu phần lớn page chỉ được acknowledge rồi đóng mà không tạo ra hiểu biết hay hành động nào, đội vận hành đang trả chi phí chú ý cao nhưng nhận lại ít giá trị.

Với `DEVOPS_ALERTING_STRATEGY`, tỷ lệ cảnh báo dẫn đến hành động có ích (actionability rate) là một chỉ số để đánh giá chất lượng vận hành của alert. Chỉ số này cần được đo theo từng loại thông báo, service và severity; có định nghĩa rõ về “hành động có ích”; đồng thời phải được đọc cùng tỷ lệ phát hiện sự cố, độ trễ, mức nhiễu và tải trực. Mục tiêu là cải thiện tín hiệu và khả năng phản ứng, không tạo động lực để người trực bỏ qua cảnh báo khó xử lý hoặc hạ severity nhằm làm đẹp số liệu.

## 1. Cảnh báo có ích nghĩa là gì?

Một cảnh báo có ích cung cấp đủ thông tin để người nhận quyết định và thực hiện bước tiếp theo trong thời gian phù hợp. Nó có thể báo một sự cố đang ảnh hưởng người dùng, một xu hướng có nguy cơ làm cạn error budget, hoặc một vấn đề cần được giao thành công việc có owner.

Một alert có thể có ích theo nhiều cách:

- **Điều tra có định hướng:** người trực mở dashboard, log hoặc trace được liên kết, xác nhận triệu chứng và thu hẹp phạm vi.
- **Giảm thiểu tác động:** người trực rollback, chuyển traffic, giảm tải, bật fallback hoặc thực hiện biện pháp đã được phê duyệt.
- **Khởi tạo xử lý có trách nhiệm:** cảnh báo tạo ticket hoặc incident có owner, mức ưu tiên và thời hạn rõ ràng.
- **Ngăn sự cố:** cảnh báo sớm dẫn tới tăng capacity, sửa cấu hình, dừng một thay đổi rủi ro hoặc xử lý điểm yếu trước khi người dùng bị ảnh hưởng.
- **Hỗ trợ quyết định vận hành:** dữ liệu cảnh báo giúp đội trực xác nhận không cần rollback, tiếp tục deploy có điều kiện hoặc chuyển xử lý sang đúng đội phụ thuộc.

Không phải mọi lần người trực bấm acknowledge đều chứng minh cảnh báo có ích. Acknowledge chỉ xác nhận notification đã được nhận. Nếu người trực không điều tra, không có quyết định, không tạo công việc và không ghi nhận lý do, đó là acknowledgement chứ chưa phải hành động hữu ích.

Ngược lại, một cảnh báo không dẫn đến thay đổi production vẫn có thể có ích. Ví dụ, page báo tỷ lệ lỗi tăng khiến người trực kiểm tra và xác nhận một đợt retry hợp lệ không ảnh hưởng SLO; quyết định không rollback được ghi lại với bằng chứng. Việc xác minh và đưa ra quyết định có căn cứ là hành động. Tuy nhiên, nếu alert liên tục tạo page trong khi người trực chỉ acknowledge rồi đóng mà không kiểm tra, nó không nên được tính là hữu ích.

## 2. Phân biệt alert, notification, episode và incident

Muốn đo đúng, cần xác định đơn vị đếm. Một alert rule có thể tạo nhiều alert instance; Alertmanager có thể gom chúng thành một notification; một incident có thể nhận nhiều notification từ các rule khác nhau.

| Đối tượng | Ý nghĩa | Dùng để đo |
| --- | --- | --- |
| Alert rule | Định nghĩa điều kiện cảnh báo | Chất lượng của từng quy tắc |
| Alert instance | Một trạng thái cảnh báo với tập labels cụ thể | Số instance firing, flapping và độ ổn định identity |
| Alert episode | Một giai đoạn cảnh báo liên tục từ lúc bắt đầu firing đến khi resolve, được chuẩn hóa theo fingerprint hoặc group | Đơn vị chính để đánh giá có tạo hành động hữu ích không |
| Notification | Một thông báo được gửi qua page, email, chat hoặc ticket integration | Delivery, duplicate và tải thông báo |
| Incident | Một sự cố vận hành được điều phối, có tác động và timeline | Phát hiện, severity, response và khôi phục |
| Action record | Một hành động hoặc quyết định được ghi nhận, gắn với alert/incident | Bằng chứng về giá trị thực tế |

Không dùng tổng số notification làm mẫu số duy nhất cho actionability. Một alert group có thể được nhắc lại nhiều lần, hoặc nhiều alert instance có thể cùng mô tả một sự cố. Nếu tính mỗi notification lặp như một cơ hội độc lập, một sự cố lớn sẽ làm sai lệch chỉ số.

Đối với page, nên tính theo alert episode hoặc incident-linked page group. Đối với warning tạo ticket, có thể tính theo alert episode hoặc work item được tạo. Hãy báo cáo riêng notification volume và duplicate rate để vẫn nhìn thấy chi phí do gửi lặp.

### Ví dụ phân biệt đơn vị

Giả sử một database outage làm 12 pod phát `DatabaseConnectionErrors`. Alertmanager gom các instance vào một group và gửi một page ban đầu, sau đó gửi hai notification nhắc lại. Người trực mở một incident, điều tra và rollback cấu hình kết nối.

- Có 12 alert instance.
- Có một alert group/episode ở cấp database cluster.
- Có ba notification delivery.
- Có một incident.
- Có một hành động giảm thiểu chính và một số bước điều tra.

Ở cấp episode, đây là một cảnh báo có ích. Ở cấp notification, cần báo cáo một page group với hai lần nhắc lại, không coi ba lần gửi là ba cảnh báo độc lập có ích.

## 3. Định nghĩa actionability rate

Actionability rate là tỷ lệ các alert episode đủ điều kiện đánh giá đã dẫn tới ít nhất một hành động hoặc quyết định vận hành có ích trong khoảng thời gian quy định.

\[
\text{Actionability rate} =
\frac{\text{Số alert episode dẫn đến hành động có ích}}{\text{Tổng alert episode đủ điều kiện đã được review}}
\times 100\%
\]

Trong đó:

- **Tử số:** episode có bằng chứng về hành động điều tra, giảm thiểu, giao việc có owner, hoặc quyết định phòng ngừa/tiếp tục có căn cứ.
- **Mẫu số:** episode đã được review và có đủ dữ liệu để phân loại theo chính sách.
- **Cửa sổ hành động:** khoảng thời gian sau notification đầu tiên mà hành động được xem là có liên quan, ví dụ trong ca trực hoặc trong 24 giờ đối với warning tạo ticket. Cửa sổ cần được định nghĩa theo severity và loại cảnh báo.

Ví dụ, trong một tuần có 80 page episode đủ điều kiện và tất cả đã được review. 52 episode dẫn tới hành động có ích, 18 episode là trùng lặp hoặc không cần hành động, 10 episode là false page. Actionability rate là `52 / 80 = 65%`. Trong một kỳ khác, giả sử chỉ có 60/80 episode được review và 39 episode trong số đó dẫn tới hành động có ích. Khi đó review coverage là `60 / 80 = 75%`, actionability rate trên tập đã review là `39 / 60 = 65%`. Không được âm thầm bỏ 20 episode chưa phân loại khỏi báo cáo.

### Công thức có review coverage

\[
\text{Review coverage} =
\frac{\text{Episode đã được phân loại}}{\text{Episode đủ điều kiện}}
\times 100\%
\]

\[
\text{Actionability rate}_{reviewed} =
\frac{\text{Episode có hành động có ích}}{\text{Episode đã được phân loại}}
\times 100\%
\]

Hai chỉ số phải xuất hiện cùng nhau. Actionability 90% trên 10% episode đã review không thể đại diện cho toàn bộ hệ thống. Nếu cần ước tính cho tập lớn, có thể lấy mẫu phân tầng và dùng trọng số theo xác suất lấy mẫu, nhưng phải công bố phương pháp và khoảng bất định.

## 4. Phân loại kết quả sau mỗi alert episode

Nên dùng một taxonomy thống nhất để người trực, Incident Commander và người review không tự diễn giải “có ích” theo cách khác nhau.

| Kết quả | Định nghĩa | Tính vào tử số? |
| --- | --- | --- |
| `MITIGATED` | Cảnh báo dẫn tới thao tác giảm thiểu hoặc khôi phục có bằng chứng | Có |
| `INVESTIGATED_CONFIRMED` | Cảnh báo dẫn tới điều tra xác nhận triệu chứng, phạm vi hoặc nguyên nhân và ghi kết quả | Có |
| `PREVENTED` | Cảnh báo sớm dẫn tới thay đổi phòng ngừa trước khi có tác động người dùng | Có |
| `WORK_CREATED` | Cảnh báo tạo ticket/work item có owner, ưu tiên và hạn xử lý phù hợp | Có, đối với warning/ticket theo chính sách |
| `DECISION_RECORDED` | Người trực xác minh và đưa ra quyết định vận hành có căn cứ, ví dụ tiếp tục deploy hoặc không rollback | Có nếu có bằng chứng và lý do |
| `ACK_ONLY` | Chỉ acknowledge, không có điều tra, quyết định hoặc công việc tiếp theo | Không |
| `DUPLICATE` | Không tạo thêm hành động vì một episode khác đã bao phủ cùng triệu chứng và cùng owner | Không |
| `NO_ACTION_NEEDED` | Đã kiểm tra nhưng tín hiệu không cần hành động theo mục đích thiết kế | Không; ghi lý do để cải tiến |
| `FALSE_POSITIVE` | Điều kiện cảnh báo không phản ánh vấn đề hoặc rủi ro đã định nghĩa | Không |
| `UNROUTABLE` | Không đến được owner/receiver cần thiết | Không; đây là lỗi delivery/routing |
| `UNREVIEWED` | Chưa có đủ thông tin để phân loại | Không đưa vào mẫu số đã review; vẫn phải tính vào review coverage |

`WORK_CREATED` chỉ được tính là hữu ích khi ticket có owner, mô tả vấn đề, ưu tiên và hạn xử lý hợp lý. Một ticket rỗng tự động tạo cho mọi alert không chứng minh actionability. `INVESTIGATED_CONFIRMED` cần có kết quả điều tra; việc mở dashboard rồi đóng alert mà không ghi nhận gì không đủ bằng chứng.

### Ghi nhận một episode có nhiều hành động

Một episode có thể dẫn tới nhiều bước: điều tra, mở incident, rollback và theo dõi phục hồi. Với actionability rate, chỉ cần ít nhất một hành động hợp lệ để episode thuộc tử số. Không đếm từng bước thành nhiều episode. Số lượng và loại action vẫn có thể được báo cáo riêng để đánh giá chiều sâu phản ứng.

Nếu một alert episode dẫn tới hành động nhưng sau đó được xác định là không liên quan đến incident, reviewer cần xem bằng chứng. Hành động điều tra có thể vẫn có ích nếu nó giúp loại trừ một giả thuyết quan trọng; nhưng page không nên được tính là true positive của incident đó nếu quan hệ nhân quả không có căn cứ.

## 5. Tách actionability theo loại thông báo

Không nên gộp page, warning và thông báo thông tin vào một tỷ lệ chung. Chúng có kỳ vọng hành động khác nhau.

| Loại | Kỳ vọng | Hành động có ích điển hình | Cửa sổ đánh giá tham khảo |
| --- | --- | --- | --- |
| Page / urgent | Người trực cần phản ứng ngay | Xác nhận, điều tra, mở/nhận incident, giảm thiểu hoặc quyết định có căn cứ | Trong thời gian phản ứng theo severity, ví dụ vài phút đến một ca trực |
| Ticket / warning | Cần được owner xử lý có kế hoạch | Ticket có owner, ưu tiên, deadline, điều tra hoặc thay đổi phòng ngừa | Trong SLA xử lý ticket, ví dụ 1–3 ngày làm việc |
| Advisory / info | Cung cấp ngữ cảnh, xu hướng hoặc trạng thái | Được xem xét trong review, báo cáo hoặc quyết định vận hành định kỳ | Theo chu kỳ review đã định nghĩa |

Page không được xem là hữu ích chỉ vì người nhận phản hồi nhanh. Warning không nên bị coi là thất bại vì không đánh thức người trực nếu nó được thiết kế để tạo backlog work. Advisory không cần tạo ticket cho mọi lần phát; có thể đánh giá bằng tỷ lệ được xem xét và mức đóng góp vào quyết định định kỳ.

Nên có actionability rate riêng cho page, warning và advisory. Nếu cần một số tổng hợp cấp module, trình bày tỷ lệ theo từng nhóm và chỉ tính tổng có trọng số khi trọng số được giải thích rõ. Không để lượng warning lớn làm che tỷ lệ page hữu ích thấp.

## 6. Bằng chứng nào đủ để gọi là hành động có ích?

Một hành động cần có liên kết tới alert episode hoặc incident, người thực hiện, thời điểm, loại hành động và kết quả. Bằng chứng có thể là:

- Incident ID cùng timeline và vai trò người tham gia.
- Ticket ID có owner, priority, due date và trạng thái.
- Change/deploy ID hoặc rollback record.
- Runbook step được thực hiện và kết quả xác minh.
- Query, dashboard, log hoặc trace snapshot được tham chiếu trong incident record.
- Quyết định có người chịu trách nhiệm, lý do và dữ liệu hỗ trợ.
- Kết quả kiểm thử hoặc biện pháp phòng ngừa được tạo từ cảnh báo sớm.

Không cần lưu toàn bộ log hoặc payload nhạy cảm vào action record. Lưu tham chiếu có kiểm soát tới hệ thống nguồn, giữ correlation ID và quyền truy cập theo chính sách dữ liệu.

### Mẫu action record

```yaml
alert_episode_id: ae-checkout-2026-0418-0912
alertname: CheckoutHighErrorRatio
service: checkout
environment: production
region: ap-southeast-1
severity: page
first_firing_at: "2026-04-18T09:12:30Z"
notification_id: notif-78125
incident_id: INC-2026-041
action_outcome: MITIGATED
action_type: rollback
actor: oncall-commerce
action_at: "2026-04-18T09:18:00Z"
evidence_ref: "incident://INC-2026-041/timeline#rollback"
result: "Tỷ lệ lỗi giảm về dưới ngưỡng sau rollback"
reviewed_by: sre-reviewer
reviewed_at: "2026-04-18T12:00:00Z"
```

Đây là schema minh họa, không phải định dạng bắt buộc của Prometheus hoặc Alertmanager. Các ID và thời điểm là dữ liệu giả. Khi triển khai, dùng định danh có thể tra cứu trong công cụ nội bộ và không ghi thông tin cá nhân không cần thiết.

## 7. Đo các chỉ số bổ sung để tránh hiểu sai

Actionability rate không thể đứng một mình. Một đội có thể tăng tỷ lệ bằng cách chỉ gửi page cho những vấn đề dễ xử lý, nhưng bỏ sót sự cố nghiêm trọng. Cần đọc cùng các chỉ số sau:

| Chỉ số | Công thức hoặc cách đo | Câu hỏi trả lời |
| --- | --- | --- |
| Review coverage | Episode được review / episode đủ điều kiện | Bao nhiêu cảnh báo đã được phân loại? |
| Actionability rate | Episode có hành động có ích / episode đã review | Bao nhiêu cảnh báo dẫn tới hành động hữu ích? |
| Acknowledgement rate | Page được acknowledge / page được gửi thành công | Có người nhận notification không? |
| Time to acknowledge | Thời điểm ack trừ thời điểm gửi | Người trực xác nhận nhanh tới đâu? |
| Time to first action | Hành động đầu tiên trừ thời điểm notification | Bao lâu mới có công việc thực tế? |
| Time to mitigation | Thời điểm giảm thiểu trừ thời điểm impact start hoặc page | Bao lâu tác động được giảm? |
| Duplicate notification rate | Notification lặp không thêm thông tin / tổng notification | Grouping và repeat policy có gây nhiễu không? |
| False page rate | Page không phản ánh điều kiện cần page / page đã review | Có bao nhiêu page không đáng đánh thức? |
| Page burden | Page episode hoặc notification trên service-day/ca trực | Tải trực có bền vững không? |
| Incident detection coverage | Incident đủ điều kiện được alert phát hiện đúng hạn / incident đủ điều kiện | Cảnh báo có bỏ sót sự cố không? |
| SLO detection coverage | Vi phạm SLO có alert phù hợp trong ngân sách phát hiện / tổng vi phạm được xác nhận | Alert có bảo vệ cam kết dịch vụ không? |

Phân biệt acknowledgement rate với actionability rate. Ack rate cao có thể đi cùng actionability thấp nếu người trực bấm acknowledge để dừng escalation nhưng không làm gì tiếp. Time to acknowledge nhanh cũng không chứng minh vấn đề được xử lý nhanh; cần đo time to first action và time to mitigation.

## 8. Tính tỷ lệ đúng cách: ví dụ thực tế

Giả sử trong một tháng, hệ thống có 120 page episode đủ điều kiện. Tất cả đã được review:

| Kết quả review | Số episode |
| --- | ---: |
| MITIGATED | 28 |
| INVESTIGATED_CONFIRMED | 16 |
| PREVENTED | 5 |
| DECISION_RECORDED | 7 |
| WORK_CREATED | 4 |
| ACK_ONLY | 18 |
| DUPLICATE | 17 |
| NO_ACTION_NEEDED | 10 |
| FALSE_POSITIVE | 12 |
| UNROUTABLE | 3 |
| **Tổng** | **120** |

Nếu chính sách cho page tính bốn nhóm đầu và `WORK_CREATED` chỉ khi có ticket ưu tiên cao được owner nhận, số episode có hành động hữu ích là `28 + 16 + 5 + 7 + 4 = 60`. Actionability rate là `60 / 120 = 50%`.

Một cách nhìn khác:

- Acknowledgement có thể gồm cả các episode hữu ích và `ACK_ONLY`; không được dùng ack làm tử số.
- `DUPLICATE` làm tăng page burden nhưng không tạo thêm action.
- `FALSE_POSITIVE` và `UNROUTABLE` cần được xử lý theo nguyên nhân khác nhau.
- `NO_ACTION_NEEDED` có thể là kết quả đúng nếu cảnh báo giúp xác minh an toàn, nhưng nếu xảy ra thường xuyên thì rule có thể đang quá nhạy hoặc mục tiêu alert chưa rõ.

Nếu có 20 episode chưa review, tổng đủ điều kiện là 140. Khi đó review coverage là `120 / 140 = 85,7%`. Báo cáo cần ghi cả actionability 50% trên tập đã review và review coverage 85,7%; không được bỏ 20 episode chưa review khỏi dashboard mà không nêu rõ.

## 9. Gắn hành động với đúng cảnh báo

Một incident có thể có nhiều alert, nhiều notification và nhiều đội. Nếu tất cả hành động được gắn vào mọi alert trong incident, actionability sẽ bị thổi phồng.

Nên xác định quan hệ:

- **Primary alert:** cảnh báo đầu tiên hoặc cảnh báo chính dẫn tới mở incident/điều phối.
- **Contributing alert:** bổ sung bằng chứng hoặc phát hiện một chiều ảnh hưởng khác và dẫn tới hành động riêng.
- **Duplicate alert:** không thêm thông tin hoặc hành động ngoài những gì primary alert đã cung cấp.
- **Unrelated alert:** xuất hiện cùng thời gian nhưng không có quan hệ nhân quả hoặc hành động chung.

Một action record nên tham chiếu một hoặc nhiều alert episode cụ thể. Nếu một hành động xử lý nhiều triệu chứng, ghi một incident action với danh sách episode liên quan và đánh dấu primary/contributing. Khi tính actionability, mỗi episode chỉ được tính tối đa một lần vào tử số, dù có nhiều action records.

### Tránh đếm trùng khi Alertmanager grouping

Nếu một group notification chứa năm alert instance cùng service và một incident, có thể đánh giá ở cấp group episode. Cần giữ mapping từ group key tới các alert fingerprint để biết rule nào đóng góp. Nếu chỉ đếm notification, các lần repeat có thể bị tính lặp; nếu chỉ đếm alert instance, một sự cố nhiều pod có thể chi phối tỷ lệ.

Báo cáo nên có ít nhất hai lát cắt:

1. **Episode actionability:** tỷ lệ group/episode dẫn tới hành động.
2. **Rule contribution:** rule nào là primary, contributing, duplicate hoặc unrelated trong các incident.

Điều này giúp cải thiện rule cụ thể mà không làm mất góc nhìn trải nghiệm của người trực.

## 10. Thu thập dữ liệu từ toàn bộ đường cảnh báo

Muốn tính actionability, cần một chuỗi sự kiện có thể liên kết. Có thể bắt đầu từ các event sau:

| Event | Trường tối thiểu |
| --- | --- |
| `alert_firing` | fingerprint, alertname, labels, service, severity, startsAt |
| `notification_sent` | notification ID, group key, receiver, sentAt, delivery result |
| `notification_failed` | notification ID, receiver, error category, attempt |
| `acknowledged` | notification/episode ID, actor, timestamp |
| `incident_linked` | episode ID, incident ID, link type (primary/contributing) |
| `action_recorded` | episode/incident ID, action type, actor, timestamp, evidence reference, result |
| `ticket_created` | episode ID, ticket ID, owner, priority, due date |
| `resolved` | fingerprint/episode ID, resolvedAt, resolution reason |
| `review_classified` | episode ID, outcome, reviewer, reviewedAt, rationale |

Không nhất thiết phải xây một hệ thống event bus mới. Có thể tích hợp webhook từ Alertmanager, paging provider, incident tool và ticket system vào kho dữ liệu hiện có. Điều quan trọng là có khóa liên kết ổn định và không dựa vào việc tìm chuỗi tên gần giống trong mô tả tự do.

### Khóa liên kết

Các trường thường hữu ích:

- `alert_fingerprint`: định danh alert instance ổn định theo labels.
- `alert_group_key`: định danh nhóm notification.
- `alert_episode_id`: ID do hệ thống phân tích tạo cho một giai đoạn firing.
- `notification_id`: ID riêng cho từng lần gửi.
- `incident_id`: mã sự cố.
- `action_id` hoặc `ticket_id`: ID của hành động/work item.
- `service`, `environment`, `region`, `team`, `severity`: chiều phân tích.

Không đưa `user_id`, nội dung request, token hoặc payload nhạy cảm vào labels và event analytics nếu không cần thiết. Dùng ID đã được kiểm soát, phân quyền và retention phù hợp.

## 11. Dashboard actionability cho đội vận hành

Dashboard cần trả lời được ba câu hỏi: cảnh báo nào đang hữu ích, cảnh báo nào đang tạo tải không cần thiết, và thay đổi gần đây có cải thiện khả năng phản ứng hay không.

Các panel gợi ý:

1. Actionability rate theo tuần/tháng, tách page, warning và advisory.
2. Review coverage và số episode chưa phân loại.
3. Phân bố outcome: mitigated, investigated, prevented, work created, ack only, duplicate, false positive và unroutable.
4. Actionability theo service, alertname, team, region và severity.
5. Time to acknowledge, time to first action và time to mitigation p50/p90/p95.
6. Page burden theo service-day và ca trực.
7. Duplicate notification rate và số notification trên mỗi incident.
8. Incident detection coverage và SLO detection coverage.
9. Xu hướng trước/sau khi thay threshold, `for`, grouping, inhibition hoặc routing.
10. Danh sách alert episode có actionability thấp kéo dài, kèm owner và quyết định review.

Không chỉ hiển thị một gauge actionability tổng. Một tỷ lệ cao có thể che một service có page burden rất lớn hoặc một severity quan trọng bị bỏ sót. Cho phép drill down từ số liệu tổng tới episode, incident và action record có quyền truy cập phù hợp.

### Cảnh báo cho chính chất lượng alerting

Có thể tạo cảnh báo nội bộ khi:

- Review coverage giảm dưới mức tối thiểu.
- Actionability page giảm liên tục trong nhiều kỳ.
- `ACK_ONLY` hoặc `DUPLICATE` tăng bất thường.
- Một service có page burden tăng mạnh mà incident detection không cải thiện.
- Alert firing không có owner hoặc notification không tới receiver.
- Incident nghiêm trọng không có alert episode liên quan trong thời hạn phát hiện.

Không page người trực chỉ vì actionability dashboard giảm trong một tuần nếu chưa có bằng chứng sự cố; thường nên tạo ticket review cho owner của hệ thống cảnh báo. Mục tiêu của chỉ số là kích hoạt cải tiến có trách nhiệm, không tạo thêm alert storm.

## 12. Phân tích nguyên nhân actionability thấp

Khi một alert có tỷ lệ hành động thấp, cần xác định nó thất bại ở bước nào.

| Dấu hiệu | Nguyên nhân có thể | Hướng cải thiện |
| --- | --- | --- |
| Nhiều `ACK_ONLY` | Người nhận bấm ack nhưng thiếu runbook, owner hoặc bước tiếp theo | Viết lại summary/description, bổ sung runbook và escalation rõ |
| Nhiều `DUPLICATE` | Grouping/dedup chưa tốt hoặc nhiều rule mô tả cùng triệu chứng | Chọn group key, inhibition và ranh giới owner phù hợp |
| Nhiều `FALSE_POSITIVE` | Threshold nhạy, query window không phù hợp, thiếu volume floor | Hiệu chỉnh SLI, ngưỡng, `for` hoặc điều kiện dữ liệu |
| Nhiều `NO_ACTION_NEEDED` | Cảnh báo chỉ phản ánh dao động bình thường hoặc không có quyết định cần thiết | Chuyển thành dashboard/advisory, sửa mục đích hoặc loại bỏ rule |
| Nhiều `UNROUTABLE` | Thiếu nhãn team/service hoặc route/receiver sai | Chuẩn hóa labels và kiểm thử routing |
| Hành động diễn ra quá muộn | `for` dài, scrape/evaluation chậm, query window rộng hoặc paging lỗi | Đo từng chặng, giảm latency phù hợp và kiểm thử end-to-end |
| Ticket được tạo nhưng không xử lý | Ticket thiếu owner, priority, deadline hoặc không gắn workflow | Bắt buộc owner và SLA; rà soát tích hợp ticket |
| Actionability cao nhưng incident bị bỏ sót | Chỉ đo alert đã gửi, không tính incident không được cảnh báo | Kết hợp incident detection coverage và postmortem |

Không vội xóa một alert có actionability thấp. Nó có thể là cảnh báo bảo vệ một rủi ro hiếm nhưng rất nghiêm trọng. Trước tiên, xem severity, hậu quả nếu bỏ sót và khả năng phát hiện thay thế. Có thể chuyển page thành ticket hoặc sửa ngưỡng nếu mục tiêu hành động đã thay đổi, nhưng cần đánh giá coverage trước và sau.

## 13. Thiết kế review sau ca trực và incident

Người trực thường nhớ rõ alert nào giúp họ xử lý nhanh và alert nào làm họ mất thời gian. Hãy biến phản hồi đó thành dữ liệu có cấu trúc, không chỉ dựa vào khảo sát cảm tính.

### Review ngắn sau mỗi page

Khi incident đã ổn định, người trực ghi:

1. Alert episode nào là primary, contributing, duplicate hoặc unrelated?
2. Alert có mô tả đúng triệu chứng và phạm vi không?
3. Người nhận có biết bước đầu tiên cần làm không?
4. Alert có dẫn tới điều tra, quyết định, mitigation hoặc work item không?
5. Runbook và dashboard có đúng, truy cập được và cập nhật không?
6. Có thể giảm page lặp mà vẫn giữ coverage không?

Không bắt người trực điền biểu mẫu dài trong lúc incident đang diễn ra. Có thể ghi tạm timeline và bổ sung phân loại sau khi phục hồi. Với page lặp, có thể tổng hợp theo incident thay vì yêu cầu review từng notification.

### Review định kỳ theo owner

Mỗi service owner nên xem danh sách alert có actionability thấp hoặc page burden cao theo chu kỳ. SRE/alert platform team xem xu hướng toàn module, kiểm tra các rule không có owner, các route lỗi và các thay đổi gần đây. Những cảnh báo bảo vệ rủi ro hiếm cần được review riêng với người chịu trách nhiệm SLO hoặc risk owner.

## 14. Tránh tạo động lực sai từ KPI

Nếu actionability rate trở thành mục tiêu thưởng/phạt đơn giản, đội ngũ có thể vô tình làm giảm khả năng phát hiện:

- Hạ severity từ page xuống warning để page hữu ích tăng.
- Tắt hoặc silence các alert khó xử lý.
- Không ghi nhận false positive hoặc duplicate để tránh ảnh hưởng tỷ lệ.
- Gắn mọi alert vào một incident để làm tăng tử số.
- Tạo ticket tự động không có owner rồi tính là hành động.
- Chỉ review các alert dễ có kết quả tốt, bỏ qua episode khó phân loại.
- Tăng ngưỡng để giảm page mà không đánh giá incident bị bỏ sót.

Để hạn chế:

- Không dùng actionability rate như KPI cá nhân của người trực.
- Báo cáo song song review coverage, incident detection coverage, missed SEV1/SEV2, SLO và page burden.
- Giữ outcome `UNREVIEWED` và `UNSCORABLE` hiển thị, không xóa khỏi báo cáo.
- Yêu cầu bằng chứng cho `MITIGATED`, `PREVENTED`, `WORK_CREATED` và `DECISION_RECORDED`.
- Review độc lập một mẫu episode, nhất là các trường hợp bị phân loại `FALSE_POSITIVE` hoặc `DUPLICATE`.
- Theo dõi số alert bị silence, rule bị disable và thay đổi threshold cùng kỳ actionability.
- Đặt guardrail: không chấp nhận cải thiện actionability nếu incident coverage hoặc SLO detection giảm.

Chỉ số tốt cần giúp đội học và cải thiện hệ thống, không khiến người trực có lý do che giấu cảnh báo.

## 15. Thử nghiệm cải tiến có kiểm soát

Khi đã xác định nguyên nhân actionability thấp, thay đổi từng nhóm yếu tố để biết điều gì tạo ra khác biệt.

### Ví dụ các giả thuyết

| Giả thuyết | Thay đổi thử nghiệm | Kết quả cần theo dõi |
| --- | --- | --- |
| Alert thiếu ngữ cảnh nên người trực chỉ ack | Bổ sung service, region, symptom, dashboard và runbook | Actionability, time to first action, ack-only rate |
| Nhiều page trùng cùng incident | Group theo service/region/cluster và chỉnh repeat interval | Duplicate rate, page burden, incident coverage |
| Spike ngắn tạo page giả | Điều chỉnh query window, volume floor hoặc `for` | False page rate, detection latency, missed incidents |
| Route không đúng owner | Chuẩn hóa team label và route test | Unroutable rate, time to acknowledge |
| Warning không tạo công việc | Tích hợp ticket có owner, priority và due date | Work-created rate, ticket completion và backlog |
| Cảnh báo đến sau tác động | Tối ưu scrape/evaluation/query và receiver | p95 detection latency, SLO detection coverage |

### So sánh trước và sau

Giữ nguyên định nghĩa episode, outcome, cửa sổ hành động và cohort khi so sánh. Nếu thay đổi đồng thời threshold, grouping, routing và runbook, khó xác định yếu tố nào cải thiện kết quả. Có thể triển khai shadow hoặc canary cho một service/region trước, rồi so sánh với baseline trong cùng điều kiện traffic.

Một thay đổi chỉ được coi là cải thiện khi:

- Actionability tăng hoặc page burden giảm theo mục tiêu đã định.
- Incident detection coverage không giảm ngoài giới hạn chấp nhận.
- Không có incident nghiêm trọng bị bỏ sót do threshold/`for` mới.
- Time to first action và time to mitigation không xấu đi.
- Route, acknowledgement và runbook vẫn hoạt động.

Nếu actionability tăng vì số page giảm nhưng một incident SEV1 không còn được cảnh báo, thay đổi đó là regression. Cần rollback hoặc thiết kế lại rule.

## 16. Ví dụ xuyên suốt: cảnh báo checkout có thực sự hữu ích?

Đội Commerce có cảnh báo `CheckoutHighErrorRatio` dựa trên tỷ lệ HTTP 5xx và burn rate SLO. Trong tháng, họ ghi nhận 40 alert episode page:

| Outcome | Số episode |
| --- | ---: |
| MITIGATED | 9 |
| INVESTIGATED_CONFIRMED | 7 |
| PREVENTED | 2 |
| DECISION_RECORDED | 3 |
| ACK_ONLY | 6 |
| DUPLICATE | 5 |
| NO_ACTION_NEEDED | 3 |
| FALSE_POSITIVE | 3 |
| UNROUTABLE | 1 |
| UNREVIEWED | 1 |
| **Tổng** | **40** |

Theo chính sách page, bốn nhóm đầu là hành động có ích. Tử số là `9 + 7 + 2 + 3 = 21`. Trong 40 episode đủ điều kiện, có 39 episode được review, nên review coverage là `97,5%`. Actionability rate trên tập đã review là `21 / 39 = 53,8%`; nếu báo cáo tỷ lệ hành động đã được xác nhận trên toàn bộ episode đủ điều kiện và tạm coi episode chưa review là chưa có bằng chứng, tỷ lệ bảo thủ là `21 / 40 = 52,5%`. Phải ghi rõ cách chọn mẫu số và không coi `UNREVIEWED` là false positive.

Nhóm phân tích:

1. Sáu episode `ACK_ONLY` thiếu runbook và summary không nói rõ hành động đầu tiên. Họ bổ sung liên kết dashboard, truy vấn lỗi theo region và hướng dẫn kiểm tra deploy gần nhất.
2. Năm episode `DUPLICATE` xuất hiện từ nhiều pod. Họ điều chỉnh grouping theo service/region, giữ pod trong chi tiết để điều tra.
3. Ba `FALSE_POSITIVE` tập trung ở traffic thấp. Họ bổ sung volume floor và synthetic transaction cho luồng thanh toán.
4. Một `UNROUTABLE` do thiếu nhãn team. Họ sửa metadata và thêm kiểm thử route vào CI.
5. Hai episode `PREVENTED` dẫn tới dừng một đợt rollout trước khi lỗi lan rộng. Nhóm giữ cảnh báo này dù chưa có incident người dùng, vì nó đã tạo hành động phòng ngừa có bằng chứng.

Sau một tháng canary, actionability tăng lên 68%, duplicate rate giảm và time to first action ngắn hơn. Tuy nhiên, nhóm cũng xác nhận incident detection coverage và SLO không suy giảm, không có SEV1 bị bỏ sót. Khi đó, có cơ sở để mở rộng thay đổi. Nếu chỉ nhìn actionability mà không kiểm tra coverage, kết luận có thể sai.

## 17. Mẫu quy trình review và dữ liệu báo cáo

Một quy trình review có thể vận hành theo tuần hoặc sau mỗi incident lớn:

1. Thu thập alert episode, notification, incident, ticket và action records.
2. Chuẩn hóa fingerprint, group key, service, severity, owner và thời gian.
3. Gộp notification repeat vào đúng episode; liên kết episode với incident.
4. Phân loại primary, contributing, duplicate và unrelated.
5. Ghi outcome và evidence cho từng episode đã review.
6. Tính review coverage, actionability, ack-only, duplicate, false page, routing và latency.
7. Phân tích theo alertname/service/severity và so với SLO, incident coverage.
8. Chọn một vài thay đổi có giả thuyết, owner và guardrail.
9. Kiểm thử trong staging/shadow/canary.
10. Review kết quả sau thay đổi và quyết định giữ, chỉnh hoặc rollback.

Ví dụ cấu trúc báo cáo:

```yaml
period: "2026-04"
service: checkout
severity: page
eligible_episodes: 40
reviewed_episodes: 39
review_coverage: 0.975
useful_action_episodes: 21
actionability_rate_reviewed: 0.5385
ack_only_episodes: 6
duplicate_episodes: 5
false_positive_episodes: 3
unroutable_episodes: 1
unreviewed_episodes: 1
incident_detection_coverage: 0.95
missed_sev1: 0
time_to_first_action_p95_seconds: 180
owner: commerce-sre
```

Các giá trị trên là ví dụ. Actionability `21/39` trên episode đã review là khoảng 53,85%, còn `21/40` là tỷ lệ hành động đã được xác nhận trên toàn bộ episode đủ điều kiện khi episode chưa review chưa có bằng chứng để đưa vào tử số. Báo cáo phải ghi rõ mẫu số, hiển thị review coverage và số `UNREVIEWED`; không trộn hai tỷ lệ trong cùng dashboard mà không ghi nhãn.

## 18. Checklist đo actionability

- [ ] Đã định nghĩa đơn vị đo là alert episode/group, notification hay incident; không trộn các đơn vị.
- [ ] Đã định nghĩa “hành động có ích” và outcome taxonomy cho page, warning và advisory.
- [ ] Acknowledge được tách khỏi điều tra, mitigation, preventive action và quyết định có căn cứ.
- [ ] Tử số, mẫu số, cửa sổ hành động và quy tắc loại trừ được công bố.
- [ ] Review coverage được báo cáo cùng actionability rate.
- [ ] Mỗi action record có actor, timestamp, outcome và evidence reference.
- [ ] Episode được liên kết với incident/ticket bằng ID ổn định; duplicate không bị đếm thành incident mới.
- [ ] Có chỉ số bổ sung về ack rate, time to first action, mitigation, duplicate, false page và page burden.
- [ ] Incident detection coverage và SLO detection coverage được dùng làm guardrail.
- [ ] Dashboard tách theo service, alertname, team, region và severity.
- [ ] Có review sau ca trực/incident và owner chịu trách nhiệm cải tiến rule.
- [ ] Thử nghiệm có baseline, giả thuyết, canary, tiêu chí rollback và đánh giá sau thay đổi.
- [ ] Không dùng actionability rate như KPI cá nhân hoặc động lực để silence/hạ severity cảnh báo khó xử lý.

Đo tỷ lệ cảnh báo dẫn đến hành động có ích giúp đội vận hành biết tín hiệu nào thực sự hỗ trợ quyết định và tín hiệu nào chỉ tiêu tốn sự chú ý. Chỉ số đáng tin cậy cần một đơn vị đếm nhất quán, outcome có bằng chứng, review coverage minh bạch và guardrail về phát hiện sự cố/SLO. Khi dùng dữ liệu đó để cải thiện ngưỡng, nội dung, grouping, routing và runbook theo từng bước có kiểm soát, hệ thống cảnh báo sẽ hữu ích hơn cho người trực mà vẫn giữ được khả năng phát hiện những sự cố quan trọng.
