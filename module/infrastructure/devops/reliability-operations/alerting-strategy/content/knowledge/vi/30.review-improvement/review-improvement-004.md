# Đánh giá khả năng bỏ sót qua sự cố đã được xác nhận

Một hệ thống cảnh báo có thể hoạt động ổn định trong nhiều tuần nhưng vẫn bỏ sót đúng loại sự cố mà nó cần phát hiện. Dashboard có thể cho thấy service đã vi phạm SLO, khách hàng đã báo lỗi hoặc incident đã được xác nhận, trong khi không có page tương ứng. Nếu chỉ xem danh sách alert đã firing, đội ngũ sẽ không nhìn thấy những sự cố mà hệ thống cảnh báo đã không phát ra.

Đánh giá khả năng bỏ sót (missed incident review hoặc phân tích false negative) bắt đầu từ sự cố đã được xác nhận độc lập, sau đó dựng lại timeline và kiểm tra toàn bộ đường truyền cảnh báo. Mục tiêu là xác định vì sao tín hiệu không xuất hiện đúng lúc, không tới đúng người hoặc không tạo được phản ứng cần thiết; từ đó cải thiện metric, rule, ngưỡng, routing, grouping, inhibition, runbook và kiểm thử.

Bài học này thuộc phạm vi **DEVOPS_ALERTING_STRATEGY**: thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và ảnh hưởng tới người dùng. Việc review cần xem cả chất lượng phát hiện lẫn khả năng đưa cảnh báo tới đội trực.

Sau bài học, người học có thể:

- Xác định một incident đã xác nhận có thuộc phạm vi phát hiện của rule hay không.
- Phân biệt false negative của rule với lỗi thu thập metric, đánh giá, routing, suppression và notification delivery.
- Dựng timeline từ tác động người dùng tới lúc alert đáng lẽ phải firing và tới lúc đội trực được thông báo.
- Tìm điều kiện khiến rule bỏ sót như ngưỡng, cửa sổ, label, traffic thấp, thiếu dữ liệu hoặc sai SLI.
- Đánh giá coverage trên tập incident đã xác nhận mà không suy diễn từ một mẫu nhỏ.
- Chuyển phát hiện thành thay đổi có owner, test hồi quy và tiêu chí xác nhận hiệu quả.

## 1. False negative trong cảnh báo vận hành là gì?

Trong bối cảnh alerting, false negative là trường hợp một điều kiện thuộc phạm vi phát hiện đã định nghĩa xảy ra nhưng hệ thống không tạo ra cảnh báo cần thiết trong thời gian yêu cầu. Ví dụ, SLO checkout bị vi phạm đủ lâu để thỏa điều kiện page, nhưng rule không firing.

Không phải mọi incident đều tự động là false negative. Một incident có thể nằm ngoài phạm vi của rule, chưa đạt ngưỡng đã công bố hoặc thuộc loại rủi ro được theo dõi bằng quy trình khác. Review phải so sánh sự cố với mục tiêu, phạm vi và tiêu chí phát hiện đã được định nghĩa trước đó.

### Bốn kết quả cần phân biệt

| Kết quả | Điều đã xảy ra | Cách phân loại |
|---|---|---|
| Không có tín hiệu đầu vào | Metric không được scrape, instrumentation không ghi nhận hoặc SLI không đại diện tác động | Coverage/telemetry gap |
| Có tín hiệu nhưng rule không firing | Biểu thức, threshold, window, label hoặc trạng thái dữ liệu không thỏa | Detection false negative |
| Rule firing nhưng alert không tới đúng người | Route, grouping, inhibition, silence, receiver hoặc delivery bị lỗi | Notification/routing miss |
| Người trực nhận alert nhưng không hành động kịp | Nội dung thiếu ngữ cảnh, owner không rõ, runbook không dùng được hoặc escalation lỗi | Response/actionability gap |

Phân loại chính xác giúp sửa đúng lớp. Nếu rule đã firing nhưng notification bị route sai, thay threshold sẽ không giải quyết nguyên nhân. Nếu metric chưa từng được thu thập, chỉnh PromQL cũng không thể khôi phục tín hiệu.

### Phân biệt false negative và cảnh báo sớm hữu ích

Một rule có thể không page trong một sự kiện vì điều kiện chưa vượt ngưỡng, nhưng vẫn phát warning hoặc ticket hữu ích. Điều đó không nhất thiết là false negative nếu mục tiêu của rule là chỉ page khi tác động đạt mức đã định nghĩa. Ngược lại, nếu SLO page condition đã được thỏa mà chỉ có warning hoặc không có notification, cần xem đó là miss theo chính sách phản ứng.

Hãy xác định rõ mục tiêu từng rule:

- Phát hiện tác động người dùng đang diễn ra.
- Phát hiện rủi ro trước khi SLO/SLA bị vi phạm.
- Phát hiện saturation có thể gây sự cố nếu không xử lý.
- Phát hiện mất telemetry hoặc lỗi trong chính hệ thống alerting.

Không dùng một tiêu chí chung để đánh giá tất cả loại rule.

## 2. Bắt đầu từ incident đã được xác nhận

Nguồn sự cố cần có bằng chứng độc lập với alert đang được đánh giá. Nếu chỉ dùng alert để chọn incident, những sự cố không có alert sẽ không bao giờ được đưa vào mẫu review.

Nguồn có thể dùng:

- Incident được incident commander hoặc quy trình vận hành xác nhận.
- Báo cáo người dùng, khách hàng hoặc bộ phận hỗ trợ có timestamp và phạm vi cụ thể.
- SLI/SLO dashboard cho thấy vi phạm có thể xác minh.
- Synthetic transaction hoặc business event ghi nhận hành trình thất bại.
- Log, trace hoặc dữ liệu giao dịch xác nhận lỗi.
- Báo cáo mất dữ liệu, job trễ SLA hoặc giao dịch sai đã được điều tra.

### Xác nhận chất lượng bằng chứng

Trước khi gọi một sự kiện là incident phù hợp để review, ghi lại:

1. Điều gì đã xảy ra với người dùng hoặc workload?
2. Bằng chứng nào xác nhận sự cố và thời điểm bắt đầu?
3. Phạm vi ảnh hưởng là service, region, tenant, endpoint hay loại job nào?
4. SLI/SLO hoặc SLA nào bị ảnh hưởng?
5. Sự cố kéo dài bao lâu và được phát hiện bằng cách nào?
6. Có workaround hoặc cơ chế tự phục hồi nào làm thay đổi tín hiệu không?

Không dùng thời điểm tạo ticket làm thời điểm bắt đầu tác động nếu khách hàng đã gặp lỗi trước đó. Cũng không dùng thời điểm incident được đóng làm thời điểm phục hồi nếu SLI hoặc backlog vẫn chưa trở lại bình thường.

### Xác định rule nào đáng lẽ phải phát hiện

Đọc mục tiêu và phạm vi rule đang tồn tại tại thời điểm incident. Kiểm tra:

- Rule được thiết kế cho service, region và workload nào?
- Metric và label nào được dùng?
- Điều kiện ngưỡng, cửa sổ và thời gian duy trì là gì?
- Rule có được bật trong environment đó không?
- Severity và kênh phản ứng dự kiến là gì?
- Có ngoại lệ hoặc maintenance window đã được phê duyệt không?

Không đánh giá một rule dựa trên định nghĩa mới sau khi incident đã xảy ra. Hãy giữ lại phiên bản cấu hình có hiệu lực lúc đó để tránh thay đổi tiêu chí theo kết quả đã biết.

## 3. Dựng timeline của toàn bộ đường truyền cảnh báo

Timeline là công cụ chính để phân biệt detection miss với notification miss. Thu thập timestamp từ nguồn metric, Prometheus, Alertmanager, notification receiver và hệ thống incident.

### Các mốc cần có

| Mốc | Ý nghĩa |
|---|---|
| T0 – Impact starts | Tác động người dùng hoặc workload bắt đầu theo bằng chứng độc lập |
| T1 – Metric changes | Metric nguồn bắt đầu phản ánh bất thường |
| T2 – Scrape/ingest | Sample tới Prometheus hoặc hệ thống quan sát |
| T3 – Rule evaluation | Prometheus đánh giá biểu thức |
| T4 – Pending begins | Alert instance bắt đầu pending nếu có cấu hình thời gian duy trì |
| T5 – Firing | Điều kiện tồn tại đủ lâu và alert chuyển firing |
| T6 – Alertmanager receives | Alert được Alertmanager tiếp nhận |
| T7 – Notification sent | Receiver gửi notification |
| T8 – Notification delivered | Kênh nhận xác nhận đã nhận thông báo nếu có delivery receipt |
| T9 – Human acknowledged | Người trực xác nhận tiếp nhận |
| T10 – Mitigation starts | Hành động giảm tác động bắt đầu |
| T11 – Service recovers | SLI/SLO và workload xác nhận phục hồi |

Không phải hệ thống nào cũng lưu đủ tất cả timestamp. Ghi rõ mốc nào lấy từ log, metric, event hay ước lượng; tránh trình bày thời điểm không có bằng chứng như sự thật chính xác.

### Ví dụ timeline

| Thời điểm | Sự kiện |
|---|---|
| 14:02 | Checkout bắt đầu có giao dịch thất bại tăng |
| 14:03 | Error ratio trên dashboard vượt SLO threshold |
| 14:03 | Rule chuyển pending vì điều kiện bắt đầu thỏa |
| 14:08 | Rule đáng lẽ chuyển firing sau 5 phút nhưng không có alert firing |
| 14:10 | Hỗ trợ khách hàng mở incident sau nhiều báo cáo |
| 14:14 | Đội trực xác nhận sự cố bằng synthetic transaction |
| 14:20 | Giảm traffic tới dependency đang lỗi |
| 14:31 | Tỷ lệ giao dịch thành công phục hồi |

Trong ví dụ này, cần kiểm tra rule evaluation và dữ liệu đầu vào từ 14:03 tới 14:08. Nếu Prometheus không có series do scrape gap, đó là telemetry gap. Nếu series có đầy đủ nhưng expression không trả kết quả, đó là detection miss. Nếu alert firing nhưng không có notification, review chuyển sang Alertmanager và delivery.

### Tính độ trễ phát hiện

Detection latency = thời điểm alert firing trừ thời điểm impact bắt đầu.

Notification latency = thời điểm notification được giao trừ thời điểm alert firing.

Acknowledgement latency = thời điểm người trực ack trừ thời điểm notification được giao.

Các phép tính chỉ có ý nghĩa khi timestamp cùng múi giờ và có độ chính xác đủ dùng. Nếu đồng hồ giữa service, Prometheus và notification provider lệch nhau, ghi nhận sai lệch và dùng timestamp đã đồng bộ hoặc khoảng thời gian thay vì một giá trị giả chính xác.

## 4. Kiểm tra theo từng lớp: tín hiệu, rule, routing và phản ứng

### Lớp 1: Instrumentation và metric nguồn

Hỏi:

- Service có xuất metric cần thiết không?
- Metric có đúng đơn vị, kiểu counter/gauge/histogram và label không?
- Instrumentation có bị bỏ qua ở một code path hoặc endpoint không?
- Sample có bị mất, trễ, reset hoặc scrape sai target không?
- Metric có đại diện đúng user journey và failure mode không?

Một API có thể trả HTTP 200 nhưng business operation thất bại trong payload. Nếu SLI chỉ đếm HTTP status, rule sẽ không phát hiện loại lỗi nghiệp vụ đó. Tương tự, một batch job có thể process message nhưng ghi dữ liệu sai; throughput cao không chứng minh kết quả đúng.

### Lớp 2: PromQL và rule evaluation

Hỏi:

- Expression có trả về series tại thời điểm incident không?
- Aggregation có loại bỏ region, tenant hoặc status quan trọng không?
- Rate/increase có cửa sổ phù hợp và xử lý counter reset không?
- Threshold có quá cao hoặc thời gian duy trì quá dài không?
- Traffic floor có loại bỏ luồng ít lưu lượng nhưng quan trọng không?
- Có label mismatch khiến vector matching không tạo kết quả không?
- Recording rule phụ thuộc có được đánh giá và lưu dữ liệu đúng lúc không?

### Lớp 3: Alertmanager

Nếu alert instance đã firing:

- Prometheus có gửi alert tới Alertmanager không?
- Alert có bị group vào notification khác khiến người nhận khó nhận ra không?
- Inhibition rule có ức chế alert không đúng phạm vi không?
- Silence có matcher quá rộng hoặc còn hiệu lực không?
- Route matcher có khớp labels thực tế không?
- Receiver có đúng đội và đúng kênh không?

### Lớp 4: Notification delivery

- Receiver có nhận request không?
- Webhook, email, chat hoặc paging provider có trả lỗi không?
- Có rate limit, quota, credential expiry hoặc provider outage không?
- Retry có được thực hiện và có giới hạn không?
- Delivery receipt có xác nhận notification đã tới đích không?

### Lớp 5: Phản ứng của con người

- Notification có đủ thông tin về impact, owner và runbook không?
- Có người nhận đang trực và có quyền hành động không?
- Escalation có chạy nếu page không được ack không?
- Runbook có hướng dẫn xác minh và mitigation an toàn không?
- Incident command có rõ ràng khi nhiều đội cùng tham gia không?

Một incident có thể có nhiều gap ở nhiều lớp. Ghi từng gap riêng và xác định gap nào làm chậm phát hiện, gap nào làm chậm phản ứng.

## 5. Các nguyên nhân phổ biến khiến rule bỏ sót

### Ngưỡng không phản ánh SLO hoặc user impact

Ngưỡng được chọn từ baseline hạ tầng thay vì kết quả người dùng. Ví dụ CPU chưa cao nhưng dependency đã timeout; hoặc error ratio chỉ vượt threshold khi phần lớn người dùng đã thất bại. Đánh giá lại metric và ngưỡng theo SLI/SLO, không chỉ theo tài nguyên.

### Cửa sổ và thời gian duy trì quá dài

Rule có thể dùng rate window dài cộng thêm thời gian duy trì dài, khiến detection latency vượt thời gian phản ứng cho phép. Cần tính tổng độ trễ từ scrape interval, evaluation interval, query window, thời gian duy trì và notification.

### Traffic floor loại bỏ trường hợp quan trọng

Điều kiện tối thiểu về request rate giúp tránh ratio không ổn định khi mẫu nhỏ. Tuy nhiên, một endpoint ít traffic như reset password, admin operation hoặc giao dịch có giá trị cao vẫn có thể cần page khi một request quan trọng thất bại. Cân nhắc synthetic check hoặc event-based SLI thay vì dùng traffic floor chung.

### Aggregation che mất phân khúc

Tỷ lệ lỗi toàn cầu có thể thấp dù một region hoặc tenant lớn bị lỗi hoàn toàn. Kiểm tra aggregation và phân rã theo failure domain có ý nghĩa. Tránh chỉ dùng average nếu percentile, max hoặc tỷ lệ theo phân khúc mới thể hiện tác động.

### Label mismatch và vector matching

PromQL có thể không ghép hai vector vì một bên giữ label khác. Recording rule có thể tạo series nhưng alert expression không trả kết quả. Kiểm tra label set thực tế và quy tắc matching nếu sử dụng.

### No data bị hiểu nhầm là khỏe

Nếu metric biến mất, alert dựa trên metric đó có thể không có series để đánh giá. No data không đồng nghĩa với zero error. Thiết kế cảnh báo riêng cho scrape failure, exporter down và telemetry missing.

### Rule không được nạp hoặc evaluation lỗi

Rule file có thể không được nạp sau deploy, group bị lỗi evaluation hoặc query quá nặng. Kiểm tra trang rules, log Prometheus, evaluation failures và thời gian thực thi group.

### Suppression quá rộng

Silence, inhibition hoặc grouping có thể làm notification cần thiết bị ẩn hoặc bị gộp vào thông báo khó nhận biết. Review matcher, label equality, thời hạn silence và các alert bị ức chế tại thời điểm incident.

### Sai ownership hoặc receiver

Alert đã firing nhưng route tới đội không sở hữu service, receiver đã ngừng hoạt động hoặc escalation không có người dự phòng. Đây là notification/actionability gap, không phải false negative của expression.

## 6. Đối chiếu incident với metric và PromQL

### Xác minh dữ liệu đầu vào theo khoảng thời gian

Trong Prometheus, truy vấn lại metric nguồn ở khoảng thời gian incident. Kiểm tra:

- Sample có tồn tại liên tục không?
- Counter có reset hoặc scrape gap không?
- Label có thay đổi sau rollout không?
- Metric có đại diện đúng request/job bị lỗi không?
- Có sự khác biệt giữa các region, tenant hoặc phiên bản không?

Nếu dữ liệu lịch sử đã hết retention hoặc không được lưu ở hệ thống khác, ghi rõ giới hạn. Không suy ra rằng metric không tồn tại chỉ vì hiện tại không còn query được dữ liệu cũ.

### So sánh biểu thức hiện tại với biến thể kiểm tra

Giả sử rule hiện tại dùng:

~~~promql
service:http_error_ratio:rate5m{service="checkout"} > 0.05
~~~

Để kiểm tra tác động theo region, có thể truy vấn metric nguồn với phân rã:

~~~promql
sum by (service, region) (
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Biểu thức thứ hai là truy vấn điều tra, không tự động là rule thay thế. Nó có thể cho thấy một region vượt ngưỡng dù tỷ lệ toàn service vẫn thấp. Trước khi dùng để sửa rule, xác minh label, mẫu số, traffic và định nghĩa SLI.

### Kiểm tra sample thấp và sự kiện ít lưu lượng

Ratio có thể dao động mạnh khi request volume thấp. Nếu chỉ dùng traffic floor, một endpoint ít gọi có thể không bao giờ firing. Cân nhắc:

- Synthetic transaction chạy đều và đại diện user journey.
- SLI theo event cho thao tác quan trọng.
- Alert riêng cho số lượng lỗi tuyệt đối khi mỗi lỗi đều có tác động lớn.
- Điều kiện theo tenant hoặc region với baseline phù hợp.

Không hạ traffic floor hoặc threshold một cách máy móc. Thay đổi phải dựa trên mức độ tổn hại và kiểm thử cả lúc traffic thấp lẫn cao.

## 7. Đánh giá coverage qua tập incident đã xác nhận

Một incident đơn lẻ có thể chỉ ra một lỗ hổng, nhưng không đủ để kết luận coverage của toàn bộ hệ thống. Hãy xây tập incident đại diện theo service và failure mode.

### Tạo tập review

Mỗi bản ghi nên có:

- Incident ID hoặc tham chiếu nội bộ.
- Service, environment, region và workload.
- Failure mode và user impact.
- SLI/SLO hoặc SLA liên quan.
- Thời điểm bắt đầu và kết thúc tác động.
- Rule đáng lẽ phải phát hiện.
- Alert có firing không, firing lúc nào và route tới đâu.
- Phân loại kết quả và mức độ chắc chắn.
- Hành động cải tiến và trạng thái kiểm thử.

Không đưa thông tin cá nhân hoặc dữ liệu nhạy cảm vào labels hay báo cáo nếu không cần thiết. Dùng mã tham chiếu và dữ liệu tổng hợp theo chính sách truy cập.

### Confusion matrix cho cảnh báo

Khi có tập sự kiện được gắn nhãn và định nghĩa rõ, có thể dùng ma trận:

| | Incident/risk được xác nhận | Không có incident/risk tương ứng |
|---|---|---|
| Alert phát hiện | True positive | False positive hoặc early warning cần review |
| Không có alert | False negative nếu thuộc phạm vi rule | True negative trong tập quan sát |

Trong vận hành thực tế, ô true negative khó xác định vì không phải mọi thời điểm đều có nhãn đầy đủ. Vì vậy, không nên tính accuracy tổng thể từ dữ liệu alert đơn thuần. Hãy tập trung vào incident đã xác nhận, test dương tính và review có bằng chứng.

### Các tỷ lệ hữu ích

Detection coverage trên tập incident đủ điều kiện:

Coverage = số incident đủ điều kiện được phát hiện / tổng số incident đủ điều kiện đã review.

Miss rate:

Miss rate = số incident đủ điều kiện bị bỏ sót / tổng số incident đủ điều kiện đã review.

Detection delay:

Detection delay = thời điểm alert firing trừ thời điểm impact bắt đầu.

Giá trị detection delay dương nghĩa là alert firing sau khi tác động đã bắt đầu. Giá trị âm nghĩa là alert firing trước impact được xác nhận. Hãy giữ định nghĩa nhất quán trong báo cáo và không gọi một alert sớm là false positive chỉ vì nó đi trước tác động người dùng.

Chỉ đưa vào mẫu số những incident mà rule có trách nhiệm phát hiện. Ghi riêng incident ngoài phạm vi, dữ liệu thiếu và trường hợp không đủ bằng chứng. Không loại một incident khó giải thích chỉ để cải thiện coverage.

### Phân nhóm để tìm lỗ hổng

Phân tích miss theo:

- Service và team owner.
- Failure mode: latency, error, saturation, data integrity, dependency, availability.
- Region, tenant, environment hoặc phiên bản.
- Loại metric: counter, gauge, histogram, business event.
- Nguyên nhân gap: instrumentation, PromQL, threshold, no data, routing, suppression, delivery.
- Severity dự kiến và kênh phản ứng.

Nhóm hóa giúp nhận ra nhiều incident có cùng một nguyên nhân thiết kế, thay vì sửa từng alert riêng lẻ.

## 8. Ví dụ: incident checkout bị bỏ sót do aggregation toàn cục

Một incident đã xác nhận cho thấy checkout tại region-a thất bại gần như hoàn toàn trong 12 phút. Region-b và region-c vẫn hoạt động bình thường. Rule hiện tại tính error ratio theo toàn service, sau đó page khi tỷ lệ vượt 5% trong 5 phút.

Do lưu lượng region-b và region-c lớn hơn, error ratio toàn cục chỉ đạt 2,1%, không vượt ngưỡng. Dashboard theo region cho thấy region-a có tỷ lệ lỗi 68%, synthetic transaction thất bại và khách hàng không thể hoàn tất checkout.

**Kết quả review:** metric nguồn có đủ dữ liệu; Prometheus scrape bình thường; recording rule aggregation đã bỏ label region; alert expression không tạo firing instance. Đây là detection false negative do phạm vi aggregation.

**Cải tiến:** tạo recording rule theo service và region; giữ thêm SLI tổng hợp toàn service; thiết kế alert cho region có traffic đủ đại diện và synthetic check cho hành trình thiết yếu. Bổ sung test trong đó một region lỗi nhưng các region khác khỏe.

**Xác nhận:** replay dữ liệu hoặc unit test cho thấy rule mới firing theo region-a, không page sai khi một vài request lỗi ở region traffic thấp và vẫn giữ cảnh báo tổng thể. Sau triển khai, theo dõi canary trước khi mở rộng.

## 9. Ví dụ: metric có tín hiệu nhưng notification không tới người trực

Một sự cố database làm pool connection của API cạn. Prometheus alert đã chuyển sang firing và trang Alerts hiển thị đúng labels. Tuy nhiên, không có page được gửi.

Timeline cho thấy Alertmanager nhận alert nhưng một inhibition rule đang ức chế các alert có label category là database-dependent khi DatabaseUnavailable firing. Một số alert nguồn và target đều thiếu label cluster do instrumentation không nhất quán. Khi cluster nằm trong danh sách equal, hai nhãn cùng thiếu có thể được xem như cùng giá trị rỗng; inhibition vì vậy áp dụng rộng hơn failure domain dự kiến và che cả một alert user impact.

**Kết quả review:** Prometheus detection đúng; gap nằm ở inhibition/routing. Đây không phải false negative của PromQL, nhưng là missed notification và vẫn là lỗ hổng của hệ thống cảnh báo.

**Cải tiến:** chuẩn hóa label cluster ở nguồn; giới hạn inhibition cho cảnh báo triệu chứng cấp thấp cùng database/cluster; giữ cảnh báo user impact; bổ sung test cho label thiếu, label khác cluster và source resolve. Kiểm thử route bằng receiver thử nghiệm và xác nhận alert tới đúng đội.

## 10. Phân tích nguyên nhân mà không quy lỗi cá nhân

Một missed incident thường là kết quả của nhiều điều kiện:

- SLI chưa phản ánh đúng hành trình người dùng.
- Metric thiếu phân rã theo region hoặc tenant.
- Ngưỡng được chọn từ baseline không đại diện.
- Rule có thời gian duy trì dài để giảm nhiễu nhưng không được cân đối với mục tiêu phản ứng.
- Telemetry gap không có alert riêng.
- Routing và ownership chưa đồng bộ.
- Runbook thiếu bước xác minh hoặc escalation.

Review nên tập trung vào điều kiện hệ thống và quyết định thiết kế tại thời điểm đó. Hỏi:

- Thông tin nào đội ngũ có khi thiết kế rule?
- Giả định nào đã không còn đúng?
- Hệ thống có cơ chế nào để phát hiện khi giả định sai?
- Test nào có thể đã bắt được gap trước khi triển khai?
- Thay đổi nhỏ nhất nào làm giảm xác suất lặp lại?

Tránh câu hỏi quy kết như "Ai quên tạo alert?". Thay bằng "Điều kiện nào khiến failure mode này không có tín hiệu được thu thập hoặc không được route?".

## 11. Chuyển kết quả review thành hành động cải tiến

Mỗi finding cần có owner, mức ưu tiên, hạn hoàn thành và tiêu chí kiểm chứng.

| Finding | Hành động có thể thực hiện | Bằng chứng hoàn tất |
|---|---|---|
| SLI không phản ánh business failure | Bổ sung business event hoặc synthetic check | Test giao dịch lỗi tạo đúng tín hiệu |
| Aggregation che một region | Recording rule và alert theo region | Test một region lỗi, region khác khỏe |
| Threshold/for phát hiện quá muộn | Hiệu chỉnh window/threshold theo SLO | Replay incident cho detection delay đạt mục tiêu |
| Telemetry gap không được cảnh báo | Thêm scrape/exporter missing alert | Test mất target kích hoạt alert riêng |
| Inhibition che user impact | Thu hẹp matcher và equality labels | Test source/target, cluster khác nhau và source resolve |
| Route sai team | Sửa ownership label và notification policy | Test receiver nhận đúng alert |
| Runbook không có hành động | Bổ sung xác minh, mitigation, stop condition và escalation | Diễn tập hoàn thành theo tiêu chí |

### Ưu tiên hành động

Ưu tiên theo:

1. Mức độ tổn hại nếu miss lặp lại.
2. Khả năng xảy ra và phạm vi failure mode.
3. Thời gian cần để sửa và triển khai.
4. Khả năng kiểm chứng bằng test hoặc replay.
5. Rủi ro tạo false positive hoặc page noise sau thay đổi.

Một thay đổi làm tăng coverage nhưng tạo quá nhiều page giả cũng cần được hiệu chỉnh. Mục tiêu là phát hiện đáng tin cậy và có thể hành động, không phải tăng số lượng alert.

## 12. Kiểm thử hồi quy bằng incident đã xác nhận

Incident đã xảy ra là nguồn test giá trị. Hãy chuyển timeline, metric và failure mode thành test có thể chạy lại.

### Các cách kiểm thử

- Prometheus rule unit test: cung cấp input series theo thời gian và xác nhận recording/alert rule output.
- Historical replay: phát lại dữ liệu metric đã lưu trong môi trường thử nghiệm nếu dữ liệu và công cụ cho phép.
- Synthetic test: tạo giao dịch hoặc request có kiểm soát để xác nhận business SLI.
- Fault injection: tạo lỗi dependency, latency, timeout hoặc scrape failure trong staging.
- Alertmanager route test: gửi alert giả lập để kiểm tra grouping, inhibition và receiver.
- Notification delivery test: xác nhận receiver và escalation tới endpoint thử nghiệm.

### Ma trận test hồi quy

| Tình huống | Kết quả mong đợi |
|---|---|
| Một region lỗi, các region khác khỏe | Alert theo region firing; aggregate không che miss |
| Traffic thấp nhưng giao dịch quan trọng thất bại | Synthetic hoặc event-based signal phát hiện |
| Counter reset trong incident | Rate không tạo kết quả sai hoặc bỏ sót |
| Scrape target mất | Alert telemetry missing firing |
| Recording rule thiếu series đầu vào | Có trạng thái no data hoặc telemetry alert rõ ràng |
| Source inhibition firing cùng cluster | Chỉ alert thứ cấp phù hợp bị ức chế |
| Source inhibition khác cluster | Alert của failure domain độc lập vẫn được gửi |
| Route thiếu team label | Fallback được kiểm soát và có thể phát hiện |
| Notification provider lỗi | Delivery failure được ghi nhận và escalation/fallback hoạt động |
| Alert firing nhưng chưa có ack | Escalation tới người hoặc đội dự phòng |

### Test không được chỉ kiểm tra alertname

Một test tốt xác nhận:

- Alert có firing đúng thời điểm.
- Labels chứa service, region, severity và team chính xác.
- Annotations có summary, impact và runbook phù hợp.
- Alertmanager group và inhibition đúng phạm vi.
- Receiver thử nghiệm nhận được notification.
- Resolved event được gửi khi điều kiện hồi phục.
- Không có alert quan trọng nào bị che trong các trường hợp biên.

Không gửi page thật khi chạy test. Dùng môi trường staging hoặc receiver thử nghiệm đã được xác nhận không gọi người trực.

## 13. Đo hiệu quả sau cải tiến

Sau khi sửa rule, tiếp tục theo dõi trong giai đoạn observe/canary và sau promotion.

Các chỉ số:

- Coverage trên tập incident đủ điều kiện.
- Miss rate theo failure mode.
- Detection delay hoặc lead time.
- False positive và page không có hành động hữu ích.
- Notification delivery success và acknowledgement latency.
- Số incident được phát hiện qua nguồn độc lập nhưng không có alert tương ứng.
- Tỷ lệ finding hoàn tất và số finding quá hạn.

Không đặt mục tiêu coverage 100% nếu định nghĩa incident hoặc telemetry không đầy đủ. Hãy nêu rõ tập mẫu, thời gian, phạm vi service và giới hạn đo. Với failure mode hiếm, kết hợp incident thực tế với fault injection và replay.

### Kiểm tra lại giả định theo chu kỳ

Rule có thể mất hiệu lực khi:

- Service thay đổi kiến trúc hoặc dependency.
- Traffic profile thay đổi.
- SLO được điều chỉnh.
- Label hoặc metric instrumentation thay đổi.
- Team ownership hoặc routing thay đổi.
- Hệ thống giám sát thay đổi retention, scrape interval hoặc evaluation interval.

Đưa review rule vào quy trình sau incident, sau thay đổi lớn và review định kỳ. Mỗi rule quan trọng nên có owner chịu trách nhiệm xác nhận mục tiêu, dữ liệu và runbook vẫn còn đúng.

## 14. Sai lầm thường gặp

- Chỉ review alert đã firing: bỏ qua chính các incident không có alert. Bắt đầu từ nguồn incident độc lập.
- Gọi mọi incident là false negative: xác định phạm vi và điều kiện rule trước khi phân loại.
- Chỉ xem Prometheus expression: bỏ qua routing, inhibition, silence, receiver và escalation.
- Chỉ sửa threshold: telemetry, SLI hoặc label có thể mới là nguyên nhân.
- Dùng dữ liệu hiện tại để suy ra quá khứ: cấu hình và metric có thể đã thay đổi sau incident; lưu lại phiên bản có hiệu lực lúc đó.
- Tính coverage từ alert count: mẫu số phải là incident đủ điều kiện được review.
- Coi không có alert là true negative: có thể là telemetry missing hoặc chưa có incident được xác nhận.
- Bỏ qua failure mode ít traffic: ratio và traffic floor có thể che lỗi ở endpoint quan trọng.
- Không kiểm thử inhibition và silence: alert có thể firing nhưng không được thông báo.
- Tăng độ nhạy mà không đo page load: sửa false negative có thể tạo false positive và quá tải đội trực.
- Không gắn owner cho finding: review kết thúc nhưng lỗ hổng vẫn tồn tại.
- Không chạy hồi quy: cùng failure mode có thể bị bỏ sót lần nữa sau một lần refactor.

## 15. Checklist review một incident bị bỏ sót

### Xác nhận incident

- [ ] Incident có bằng chứng độc lập và timestamp đáng tin cậy.
- [ ] User impact, service, region, tenant và SLO/SLA được xác định.
- [ ] Rule đáng lẽ phát hiện đã được xác định theo cấu hình tại thời điểm incident.
- [ ] Phạm vi của rule và điều kiện firing được ghi lại.

### Dựng timeline và phân loại gap

- [ ] Có mốc impact, metric, scrape, evaluation, pending, firing và notification.
- [ ] Đã kiểm tra instrumentation và dữ liệu nguồn.
- [ ] Đã kiểm tra PromQL, labels, threshold, window và thời gian duy trì.
- [ ] Đã kiểm tra Alertmanager route, grouping, inhibition và silence.
- [ ] Đã kiểm tra receiver, provider delivery và acknowledgement.
- [ ] Đã phân biệt detection miss, notification miss và response gap.

### Cải tiến và xác nhận

- [ ] Finding có nguyên nhân hệ thống và bằng chứng.
- [ ] Hành động có owner, mức ưu tiên và hạn hoàn thành.
- [ ] Có test hồi quy từ incident hoặc fault mode tương ứng.
- [ ] Đã kiểm thử routing và delivery bằng receiver an toàn.
- [ ] Đã chạy observe/canary sau thay đổi.
- [ ] Coverage, miss rate và detection delay được đo lại.
- [ ] Runbook và ownership được cập nhật.

## 16. Tự kiểm tra

**Tình huống A:** Incident đã xác nhận, dashboard cho thấy SLO vi phạm. Prometheus không có alert instance và metric nguồn cũng không có sample trong khoảng thời gian đó. Đây là lỗi gì?

Trả lời mong đợi: trước hết là telemetry/instrumentation gap. Chưa đủ bằng chứng để kết luận PromQL sai vì rule không có dữ liệu đầu vào. Cần xác định scrape, exporter và instrumentation.

**Tình huống B:** Alert đã firing trong Prometheus nhưng không có page; Alertmanager cho thấy alert bị inhibition. Đây có phải false negative của rule không?

Trả lời mong đợi: không phải detection false negative của rule. Đây là notification/suppression miss nếu inhibition che alert cần gửi. Vẫn là lỗ hổng của alerting system và cần sửa matcher/equality phù hợp.

**Tình huống C:** Error ratio toàn service không vượt ngưỡng nhưng một region có lỗi gần như toàn bộ. Nên kiểm tra điều gì?

Trả lời mong đợi: aggregation và phân rã theo region, traffic distribution, SLI theo failure domain và synthetic signal. Aggregate toàn cục có thể che một vùng bị lỗi.

**Tình huống D:** Sau khi giảm threshold, coverage tăng nhưng page giả cũng tăng mạnh. Có thể coi cải tiến thành công không?

Trả lời mong đợi: chưa. Cần cân bằng coverage, detection delay và page actionability; review baseline, window, traffic floor, SLI và phân loại severity, sau đó kiểm thử lại bằng cả incident dương tính và trường hợp bình thường.

## Kết luận

Đánh giá khả năng bỏ sót phải bắt đầu từ incident đã được xác nhận độc lập, dựng timeline và lần theo toàn bộ đường truyền từ metric tới người trực. Hãy phân biệt lỗi dữ liệu, lỗi rule, lỗi routing/suppression, lỗi delivery và khoảng trống trong phản ứng. Dùng tập incident đủ điều kiện, replay và test hồi quy để chứng minh thay đổi có cải thiện coverage và detection delay mà không tạo page noise không kiểm soát. Mỗi finding cần có owner, hành động và bằng chứng hoàn tất để cùng một failure mode không tiếp tục bị bỏ sót.
