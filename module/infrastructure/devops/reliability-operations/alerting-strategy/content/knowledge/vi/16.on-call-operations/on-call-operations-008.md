# Theo dõi tải trực giữa các ca, đội và múi giờ

Một lịch trực có thể phủ đủ 24 giờ nhưng vẫn phân bổ công việc không công bằng. Một đội có thể nhận nhiều page hơn các đội khác; một ca đêm có thể phải xử lý phần lớn sự cố; hoặc một nhóm ở múi giờ khác liên tục nhận incident vào cuối ngày làm việc. Nếu chỉ nhìn số lượng notification, tổ chức khó biết ai thực sự đang chịu tải, ca nào thiếu người và liệu chính sách phân vùng thời gian có giúp giảm thời gian phản ứng hay chỉ chuyển gánh nặng từ nhóm này sang nhóm khác.

Trong module DEVOPS_ALERTING_STRATEGY, theo dõi tải trực là một phần của khả năng duy trì dịch vụ và sức khỏe vận hành. Mục tiêu là đo lượng công việc mà các ca, đội và vùng thời gian tiếp nhận; phát hiện mất cân bằng hoặc khoảng trống coverage; và dùng dữ liệu để điều chỉnh lịch, staffing, alert quality, escalation và handoff. Bài học này hướng dẫn cách xây dựng mô hình đo tải, chuẩn hóa dữ liệu sự kiện, so sánh giữa các ca và đội, tổ chức follow-the-sun, xử lý múi giờ và thiết lập review có trách nhiệm.

## 1. Tải trực không chỉ là số notification

Một notification được gửi không nhất thiết tạo ra một công việc riêng. Alertmanager có thể gửi lại cùng một group theo repeat interval; một incident có thể tạo nhiều alert; một page có thể được deduplicate ở paging service; và một sự cố kéo dài có thể được nhiều ca tiếp nhận liên tiếp. Ngược lại, một incident ít notification vẫn có thể chiếm nhiều giờ điều tra, phối hợp và khôi phục.

Vì vậy, cần phân biệt các đơn vị đo:

| Đơn vị | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| Notification | Một lần hệ thống gửi thông báo | Kênh gửi có đang quá ồn hoặc gửi lặp không? |
| Alert instance | Một điều kiện cảnh báo với tập labels cụ thể | Có bao nhiêu tín hiệu đang firing? |
| Page / interrupt | Một lần yêu cầu người trực chú ý ngay | Ca trực bị gián đoạn bao nhiêu lần? |
| Incident | Một sự cố được quản lý như một công việc thống nhất | Đội phải xử lý bao nhiêu sự cố thực tế? |
| Acknowledgement | Thời điểm người trực xác nhận đã nhận trách nhiệm | Page có được tiếp nhận đúng hạn không? |
| Engagement time | Thời gian người trực thực sự tham gia xử lý | Tải công việc chiếm bao nhiêu thời gian? |
| Handoff | Việc chuyển quyền theo dõi giữa ca hoặc đội | Công việc tồn đọng được chuyển giao có đầy đủ không? |

Một dashboard chỉ đếm notification có thể đánh giá sai tải. Ví dụ, một incident tạo 30 notification do repeat và cập nhật trạng thái không tương đương 30 incident độc lập. Cần lưu cả notification count lẫn incident count, sau đó chọn chỉ số phù hợp cho từng câu hỏi.

## 2. Xác định mục đích đo tải trước khi chọn metric

Theo dõi tải có thể phục vụ nhiều quyết định khác nhau:

- Phân bổ số người trực và độ dài ca.
- Xác định đội hoặc vùng thời gian thường xuyên bị quá tải.
- Phát hiện ca đêm hoặc cuối tuần nhận tỷ lệ sự cố cao.
- Đánh giá liệu alert noise, repeat notification hoặc routing sai có làm tăng gián đoạn.
- Kiểm tra follow-the-sun có chuyển giao incident đúng lúc không.
- Ước lượng nhu cầu staffing trong các đợt release, mùa cao điểm hoặc thay đổi kiến trúc.
- Đánh giá escalation policy có làm tăng số lần đánh thức không cần thiết không.

Không nên tạo một chỉ số tổng hợp rồi dùng nó để trả lời mọi câu hỏi. Số page phù hợp để đo gián đoạn; incident count phản ánh khối lượng sự cố; engagement time phản ánh công sức; acknowledgement time phản ánh tốc độ tiếp nhận; coverage gap phản ánh rủi ro lịch trực. Các metric này bổ sung cho nhau.

Trước khi đo, hãy xác định phạm vi: đội, dịch vụ, ca, múi giờ, loại severity, khoảng thời gian và đơn vị sự kiện. Khi so sánh, dùng cùng định nghĩa và cùng bộ lọc để tránh kết luận sai.

## 3. Xây dựng mô hình dữ liệu sự kiện trực

Muốn phân tích tải theo ca, cần biết một sự kiện xảy ra lúc nào, thuộc đội nào, được ai tiếp nhận và incident được chuyển giao ra sao. Một bản ghi tối thiểu có thể gồm:

| Trường | Mục đích |
|---|---|
| incident_id | Khóa ổn định để đếm incident duy nhất |
| alert_fingerprint hoặc alert_group_id | Liên kết alert với incident |
| service | Dịch vụ chịu ảnh hưởng |
| owning_team | Đội chịu trách nhiệm |
| severity / priority | Mức độ và thứ tự xử lý |
| created_at | Thời điểm incident/page được tạo |
| first_notified_at | Lần đầu notification được gửi |
| acknowledged_at | Thời điểm được xác nhận |
| engaged_at / resolved_at | Thời điểm bắt đầu xử lý và kết thúc |
| primary_oncall | Người/role được phân công tại thời điểm đó |
| shift_id | Ca trực có trách nhiệm tiếp nhận |
| timezone | Múi giờ dùng để phân tích lịch |
| region | Phạm vi địa lý hoặc failure domain |
| handoff_from / handoff_to | Đội hoặc ca chuyển giao |
| deduplicated / repeat_count | Thông tin gửi lặp hoặc hợp nhất |
| outcome | Kết quả xử lý, false positive, actionable hoặc khác |

Không phải hệ thống nào cũng có đủ trường. Có thể bắt đầu với incident_id, owning_team, severity, timestamps, shift_id và outcome rồi bổ sung dần. Điều quan trọng là định nghĩa thống nhất cách gắn incident với ca trực, đặc biệt khi incident bắt đầu ở cuối ca nhưng được xử lý qua nhiều ca.

Dữ liệu người nhận cần được bảo vệ. Với báo cáo vận hành, ưu tiên phân tích ở cấp đội/ca và role; chỉ truy cập chi tiết cá nhân khi cần cho điều phối, coaching hoặc điều tra theo chính sách nội bộ. Không dùng dashboard tải trực như bảng xếp hạng hiệu suất cá nhân.

## 4. Chọn các metric nền tảng

Một bộ metric có thể chia thành bốn nhóm:

**Khối lượng và mức gián đoạn**

- Số page duy nhất trên mỗi ca.
- Số incident mới được tiếp nhận.
- Số alert group firing và số notification repeat.
- Số incident đồng thời.
- Tỷ lệ page ngoài giờ làm việc thông thường.

**Tốc độ tiếp nhận và xử lý**

- Median và p90 acknowledgement time.
- Thời gian từ page tới người đầu tiên xác nhận.
- Thời gian từ acknowledgement tới engagement.
- Thời gian xử lý và thời gian incident còn mở qua nhiều ca.
- Số lần escalation trước khi có người nhận.

**Tính liên tục của coverage**

- Số phút có primary on-call được phân công.
- Khoảng trống giữa ca.
- Tỷ lệ page được tiếp nhận bởi primary so với secondary.
- Số lần chuyển giao không có người nhận rõ.
- Số incident chưa có owner tại thời điểm đổi ca.

**Chất lượng tín hiệu và quy trình**

- Tỷ lệ page actionable.
- Tỷ lệ false positive hoặc alert không cần hành động.
- Notification bị deduplicate hoặc repeat.
- Alert không có owner/runbook hoặc rơi vào fallback.
- Incident tái mở hoặc phát sinh page lặp sau khi đã resolved.

Metric cần gắn với quyết định. Nếu không ai biết phải làm gì khi một chỉ số tăng, nó có thể chỉ làm dashboard phức tạp hơn.

## 5. Chuẩn hóa tải theo thời lượng coverage

Đếm 12 page trong một ca 12 giờ và 12 page trong một ca 8 giờ không có nghĩa tải như nhau. Có thể chuẩn hóa số page hoặc incident theo giờ coverage:

`page_rate = unique_pages / covered_hours`

`incident_rate = new_incidents / covered_hours`

Ví dụ:

| Ca | Thời lượng coverage | Page duy nhất | Page/giờ |
|---|---:|---:|---:|
| Ca A | 12 giờ | 18 | 1,50 |
| Ca B | 8 giờ | 10 | 1,25 |
| Ca C | 8 giờ | 4 | 0,50 |

Ca A có tổng page cao nhất và cũng có rate cao nhất. Tuy nhiên, page rate không cho biết độ phức tạp hoặc thời gian xử lý. Một ca có 4 incident nghiêm trọng kéo dài nhiều giờ có thể nặng hơn ca có 18 page ngắn đã được tự động phục hồi.

Khi chuẩn hóa, dùng thời lượng coverage thực tế, không chỉ thời lượng ca trên lịch. Nếu người trực được thay thế giữa ca, có khoảng trống hoặc có thêm secondary hỗ trợ, ghi nhận rõ. Đối với ca có nhiều người trực song song, có thể đo theo covered person-hours hoặc theo role coverage, nhưng phải định nghĩa mẫu số nhất quán.

## 6. Đếm incident duy nhất và loại bỏ nhiễu notification

Để đo số sự cố, hãy đếm incident_id duy nhất thay vì số lần gửi. Nếu hệ thống chưa có incident ID, có thể tạo khóa tương quan dựa trên incident management system hoặc logic grouping đã được kiểm chứng. Alert fingerprint có thể giúp liên kết alert instance nhưng không luôn tương đương incident: một incident có thể chứa nhiều fingerprint và cùng fingerprint có thể xuất hiện lại ở các sự cố khác nhau theo thời gian.

Một quy trình làm sạch dữ liệu có thể:

1. Gộp notification repeat thuộc cùng alert group và incident.
2. Liên kết alert liên quan với incident ID khi incident được tạo.
3. Phân biệt page mới với cập nhật của incident đang mở.
4. Giữ lại số lần repeat như metric riêng để đo notification noise.
5. Ghi nhận incident được mở lại hoặc tái phát sau khi đã đóng.
6. Phân loại page bị hủy, false positive hoặc test notification.

Không xóa các lần repeat khỏi dữ liệu gốc. Chúng vẫn hữu ích để đo noise và kiểm tra repeat_interval. Chỉ tách chúng khỏi phép đếm incident duy nhất khi tính tải.

Ví dụ, một incident có 12 notification trong 2 giờ có thể được tính là một incident, 12 notification và một page ban đầu nếu chỉ có một lần đánh thức. Nếu mỗi repeat tạo một lần đánh thức mới, cần đo riêng số interrupt thực tế.

## 7. Đo tải theo ca và thời điểm trong ngày

Để so sánh các ca, cần định nghĩa ranh giới ca rõ ràng và gắn mỗi incident với ca có trách nhiệm tiếp nhận ban đầu. Có thể phân loại:

- Ca ngày, ca tối và ca đêm.
- Ngày thường, cuối tuần và ngày nghỉ.
- Ca ngắn, ca dài và ca có overlap.
- Ca theo vùng địa lý hoặc đội trực.
- Ca có primary và secondary song song.

Không chỉ gán incident theo thời điểm tạo. Một incident được tạo trước lúc đổi ca nhưng chỉ được acknowledge sau đó có thể cho thấy handoff hoặc coverage issue. Nên lưu cả shift_at_created, shift_at_first_page, shift_at_acknowledged và shift_at_engaged nếu cần phân tích sâu.

Báo cáo nên cho thấy cả khối lượng lẫn kết quả. Ví dụ, ca đêm có ít incident hơn nhưng p90 acknowledgement cao hơn; điều này có thể phản ánh staffing, sleep disruption, dependency vào đội ban ngày hoặc độ khó liên hệ specialist. Không kết luận nguyên nhân chỉ từ một metric.

## 8. Theo dõi tải giữa các đội

Các đội có thể sở hữu số dịch vụ, mức độ quan trọng và lưu lượng khác nhau. So sánh raw page count giữa đội A và đội B có thể không công bằng nếu một đội vận hành 3 dịch vụ nội bộ còn đội kia phụ trách 20 dịch vụ customer-facing.

Có thể phân tích theo nhiều chiều:

- Incident trên mỗi service-week hoặc service-month.
- Page trên mỗi covered on-call hour.
- Engagement hours theo đội.
- Số incident nghiêm trọng và số incident đồng thời.
- Tỷ lệ alert actionable.
- Tỷ lệ page chuyển escalation.
- Tỷ lệ incident được bàn giao sang đội khác.
- Tải phát sinh từ dependency dùng chung.

Khi so sánh, tách sự cố do dịch vụ sở hữu khỏi sự cố do dependency hoặc nền tảng dùng chung. Một đội có thể nhận nhiều page vì một dependency trung tâm bị lỗi; cần xác định trách nhiệm tiếp nhận và công sức xử lý thay vì tính toàn bộ tải cho đội đầu tiên nhận notification.

Nếu một incident cần nhiều đội, có thể ghi primary owner và participating teams. Đừng cộng toàn bộ incident như các sự cố độc lập cho từng đội mà không phân biệt shared engagement; nếu không, tổng số toàn tổ chức sẽ bị đếm trùng.

## 9. Phân tích tải theo múi giờ

Múi giờ ảnh hưởng tới giờ thức, giờ làm việc, ngày nghỉ và khả năng phối hợp. Một đội ở Asia/Ho_Chi_Minh có thể nhận page trong giờ làm việc khi một đội ở America/Los_Angeles đang ngủ; ngược lại, sự cố xảy ra vào ban đêm của nhóm này có thể trùng giờ làm việc của nhóm khác.

Lưu ý quan trọng:

- Lưu timestamp sự kiện dưới dạng UTC hoặc định dạng có offset rõ ràng.
- Lưu IANA timezone của ca trực, ví dụ `Asia/Ho_Chi_Minh`, `Europe/Berlin`, `America/Los_Angeles`.
- Chuyển đổi sang giờ địa phương khi phân tích ca và thời gian nghỉ.
- Không dùng một offset cố định như UTC+7 cho các vùng có daylight saving time.
- Ghi nhận ngày nghỉ địa phương, cuối tuần và lịch thay đổi giờ mùa hè.
- Phân biệt timezone của người trực với timezone của dịch vụ hoặc region.

Không nên chuyển mọi sự kiện sang một múi giờ duy nhất rồi bỏ mất timezone gốc. UTC giúp sắp xếp và đối chiếu hệ thống; timezone IANA giúp diễn giải lịch trực theo địa phương.

## 10. Daylight saving time và ranh giới ca

Ở những vùng có daylight saving time (DST), đồng hồ địa phương có thể nhảy tiến hoặc lùi. Khi chuyển sang giờ mùa hè, một số giờ địa phương không tồn tại; khi trở lại giờ chuẩn, một khoảng giờ có thể xuất hiện hai lần. Nếu lịch chỉ lưu “01:30” mà không lưu timezone và offset, hệ thống có thể không biết đó là lần xuất hiện nào.

Để tránh sai lệch:

- Dùng timezone IANA thay vì chỉ lưu tên thành phố hoặc UTC offset.
- Lưu thời điểm bắt đầu/kết thúc ca bằng timestamp có offset hoặc UTC.
- Khi hiển thị giờ địa phương bị lặp, nêu rõ offset hoặc nhãn DST.
- Xác nhận cách công cụ lịch xử lý ca đi qua thời điểm chuyển DST.
- Kiểm tra lịch trực, escalation timer và quiet hours trước mỗi lần chuyển DST.
- Không tự động cộng/trừ một giờ vào lịch thủ công nếu chưa xác minh quy tắc của timezone.

Một ca được thiết kế là 8 giờ theo giờ đồng hồ thực tế có thể hiển thị thành 7 hoặc 9 giờ địa phương quanh thời điểm chuyển DST. Báo cáo tải nên dùng elapsed time thực tế để tính rate, đồng thời giữ local schedule để đánh giá sự công bằng và trải nghiệm ca trực.

## 11. Tổ chức follow-the-sun giữa các vùng

Follow-the-sun chuyển trách nhiệm xử lý theo vùng thời gian để mỗi khu vực có thể tiếp nhận trong giờ hoạt động phù hợp. Mô hình này chỉ hiệu quả khi có overlap, quy tắc ownership và handoff rõ ràng.

Một vòng chuyển giao minh họa:

~~~text
Asia team
  | xử lý trong giờ địa phương
  v
Handoff: incident state + owner + next action
  |
  v
Europe team
  | tiếp nhận và cập nhật tiến độ
  v
Handoff: unresolved risks + escalation trigger
  |
  v
Americas team
  | tiếp tục xử lý trong giờ địa phương
  v
Handoff về Asia
~~~

Cần thống nhất:

- Ai là primary owner của incident tại từng thời điểm.
- Đội nào chịu trách nhiệm khi hai vùng đang overlap.
- Handoff tối thiểu gồm trạng thái, impact, hành động đã thử, next action, deadline và escalation trigger.
- Cách xử lý incident có mức severity cao khi đội nhận bàn giao chưa phản hồi.
- Kênh liên lạc đồng bộ và bất đồng bộ.
- Quy tắc chuyển lại owner nếu sự cố liên quan chuyên môn đặc thù của một đội.

Không chuyển incident chỉ vì giờ địa phương của đội hiện tại kết thúc. Nếu chưa có đội nhận xác nhận, đội đang giữ trách nhiệm cần tiếp tục theo quy trình fallback đã thống nhất hoặc escalation tới duty manager.

## 12. Đo chất lượng handoff giữa ca và đội

Một handoff tốt giảm việc lặp lại điều tra và tránh mất thông tin. Có thể đo:

- Tỷ lệ handoff có owner nhận xác nhận.
- Thời gian từ lúc gửi handoff tới lúc được acknowledge.
- Số incident không có next action hoặc deadline.
- Số lần đội nhận phải hỏi lại dữ kiện đã có.
- Số incident bị mất cập nhật hoặc không có owner trong khoảng chuyển ca.
- Số lần escalation do không liên hệ được đội nhận.
- Thời gian từ handoff tới hành động tiếp theo.

Một bản ghi handoff nên có incident ID, service, severity, impact, current state, timeline, việc đã thử, kết quả, rủi ro còn lại, next action, owner mới, deadline và kênh liên hệ. Với incident đang firing hoặc đang tiêu thụ error budget nhanh, cần có xác nhận trực tiếp thay vì chỉ gửi ghi chú trong ticket.

Đừng đo handoff chỉ bằng việc có một message được gửi. Handoff chỉ hoàn tất khi người nhận hiểu trạng thái, xác nhận trách nhiệm và biết hành động kế tiếp.

## 13. Xây chỉ số tải có trọng số một cách thận trọng

Đôi khi số incident không phản ánh độ nặng. Một page P1 có thể cần nhiều người trong nhiều giờ, trong khi một warning tự phục hồi chỉ mất vài phút. Có thể xây một chỉ số tải nội bộ có trọng số để so sánh xu hướng, nhưng phải công khai cách tính và không dùng trọng số tùy ý làm thước đo hiệu suất cá nhân.

Ví dụ mô hình đơn giản:

`weighted_load = (page_count × w_page) + (incident_hours × w_time) + (escalation_count × w_escalation)`

Trong đó các trọng số `w_page`, `w_time` và `w_escalation` được tổ chức hiệu chỉnh dựa trên mục đích phân bổ staffing. Đây không phải chuẩn phổ quát và không thay thế dữ liệu thành phần.

Một cách khác là theo dõi riêng ba trục: số lần gián đoạn, giờ engagement và số incident đồng thời. Cách này dễ giải thích hơn một điểm tổng hợp. Nếu dùng weighted score, hãy luôn hiển thị công thức, đơn vị, cửa sổ thời gian và phân phối các thành phần.

Không nên lấy số page hoặc weighted score làm bằng chứng một cá nhân làm việc tốt hay kém. Tải phụ thuộc vào service ownership, chất lượng alert, severity, lịch release, độ phức tạp incident và cơ hội được hỗ trợ.

## 14. Đánh giá mức bận và khả năng tiếp nhận incident đồng thời

Một ca có thể có số page vừa phải nhưng nhiều incident chồng lấn. Để hiểu mức bận, theo dõi:

- Số incident đang mở đồng thời.
- Số incident page-level chưa có acknowledgement.
- Tổng thời gian engagement trong ca.
- Thời gian bị gián đoạn bởi các page mới.
- Số incident phải chuyển sang secondary hoặc incident commander.
- Tỷ lệ incident có nhiều đội tham gia.

Có thể tính occupancy sơ bộ:

`engagement_occupancy = engaged_minutes / available_oncall_minutes`

Ví dụ, nếu một primary có 180 phút engagement trong ca 8 giờ, occupancy là 37,5%. Chỉ số này là ước lượng: thời gian engagement có thể chồng lấn khi xử lý nhiều incident song song, và “available minutes” cần trừ thời gian nghỉ hoặc nhiệm vụ khác theo quy ước. Không cộng thời gian của nhiều người vào cùng mẫu số một cách thiếu nhất quán.

Occupancy thấp không tự động chứng minh lịch trực đang dư người; người trực vẫn cần sẵn sàng cho sự cố bất ngờ. Occupancy cao kéo dài có thể là dấu hiệu thiếu staffing, alert noise hoặc incident kéo dài. Kết hợp occupancy với incident concurrency, page rate, response time và phản hồi của đội.

## 15. Phát hiện mất cân bằng và ngưỡng xem xét

Không nên dùng một ngưỡng cố định áp dụng cho mọi đội. Có thể đặt các tín hiệu review như:

- Page rate của một ca cao hơn đáng kể baseline của chính đội trong nhiều tuần.
- Một vùng nhận phần lớn page ngoài giờ trong khi các vùng khác có tải thấp.
- Một đội thường xuyên nhận incident từ service không thuộc ownership.
- Số incident đồng thời vượt khả năng tiếp nhận đã thống nhất.
- Tỷ lệ page không actionable tăng sau thay đổi alert rules.
- p90 acknowledgement tăng trong ca đêm hoặc cuối tuần.
- Handoff không được xác nhận hoặc incident thường xuyên không có owner.
- Một service tạo nhiều notification repeat nhưng không có thay đổi tình trạng.

Hãy so sánh với baseline cùng loại ca, cùng mùa vụ và cùng coverage. Một đợt release lớn hoặc sự cố nền tảng có thể làm tải tăng ngắn hạn; cần xem xu hướng nhiều tuần và sự kiện giải thích trước khi thay đổi staffing.

Khi có dấu hiệu mất cân bằng, tìm nguyên nhân theo thứ tự: alert quality, routing/ownership, service reliability, capacity, lịch trực, staffing và quy trình handoff. Chuyển thêm người vào lịch có thể cần thiết, nhưng sửa một rule gây page lặp hoặc route sai đội đôi khi giảm tải nhanh hơn.

## 16. Dashboard tải trực nên trình bày những gì?

Một dashboard hữu ích nên cho phép xem tổng thể và drill-down:

| Khu vực dashboard | Nội dung |
|---|---|
| Tổng quan tổ chức | Incident mới, page duy nhất, engagement hours và incident đồng thời |
| Theo đội | Page/coverage hour, incident count, acknowledgement p50/p90, escalation |
| Theo ca | Tải ngày/tối/đêm, cuối tuần, giờ bắt đầu và kết thúc |
| Theo timezone | Tải theo giờ địa phương, DST transition, overlap và coverage gap |
| Theo service | Top service tạo page, alert actionable, notification repeat |
| Handoff | Incident chưa nhận, thời gian acknowledge, thiếu next action |
| Chất lượng cảnh báo | False positive, no-owner, fallback route, suppression và repeat |
| Coverage | Primary/secondary assignment, khoảng trống và ca có staffing thấp |

Cho phép lọc theo service, team, severity, region, shift type và khoảng thời gian. Hiển thị cả số tuyệt đối lẫn rate chuẩn hóa. Nếu chỉ có biểu đồ phần trăm, người xem có thể không biết mẫu số nhỏ đến mức nào.

Đặt chú thích cho release, maintenance, outage lớn và thay đổi roster để tránh diễn giải sai biến động. Mỗi dashboard nên ghi rõ định nghĩa metric và nguồn dữ liệu.

## 17. Ví dụ tính tải giữa ba đội và ba múi giờ

Giả sử một tuần có ba nhóm trực với thời lượng coverage khác nhau:

| Đội / timezone | Covered hours | Unique pages | Incidents | Engagement hours |
|---|---:|---:|---:|---:|
| Asia / Asia-Ho_Chi_Minh | 168 | 42 | 18 | 24 |
| Europe / Europe-Berlin | 168 | 28 | 15 | 20 |
| Americas / America-Los_Angeles | 168 | 35 | 17 | 31 |

Page rate:

- Asia: 42 / 168 = 0,25 page/coverage-hour.
- Europe: 28 / 168 ≈ 0,167 page/coverage-hour.
- Americas: 35 / 168 ≈ 0,208 page/coverage-hour.

Engagement occupancy sơ bộ trên tổng coverage hours:

- Asia: 24 / 168 ≈ 14,3%.
- Europe: 20 / 168 ≈ 11,9%.
- Americas: 31 / 168 ≈ 18,5%.

Các con số này chưa đủ để kết luận đội Americas quá tải. Cần kiểm tra severity, incident complexity, số người cùng trực, giờ địa phương, số incident đồng thời và việc một incident có được tính cho nhiều đội hay không. Nếu Americas có nhiều incident dài do một dependency dùng chung, cần xem lại ownership và hỗ trợ liên đội.

Mục đích của phép tính là tìm câu hỏi cần điều tra: tại sao Asia có nhiều page hơn, tại sao Americas có nhiều engagement hours hơn, và liệu phân bổ incident theo timezone có tương ứng với mức độ sẵn sàng của các đội không.

## 18. Quy trình review tải trực định kỳ

Một review hàng tuần hoặc hàng tháng có thể theo trình tự:

1. Xác nhận dữ liệu incident, page, shift và timezone đầy đủ.
2. Tách notification repeat khỏi incident duy nhất.
3. Tính page/coverage hour, incident rate và engagement time.
4. Phân tích theo đội, ca, ngày nghỉ và múi giờ.
5. Xem incident đồng thời, escalation và handoff chưa hoàn tất.
6. Đối chiếu các đợt release, maintenance và sự cố lớn.
7. Xác định nguyên nhân tăng tải: alert noise, routing, reliability, staffing hoặc handoff.
8. Chọn hành động có owner và thời hạn, ví dụ sửa rule, cập nhật ownership, bổ sung overlap hoặc thay đổi roster.
9. Theo dõi tác động trong chu kỳ tiếp theo.
10. Ghi lại quyết định và lý do để tránh thay đổi lịch chỉ dựa trên một tuần bất thường.

Review nên có đại diện của các đội và người quản lý lịch trực. Nếu một nhóm thường xuyên nhận việc ngoài ownership, cần sửa routing hoặc thỏa thuận trách nhiệm thay vì chỉ tăng số người trong roster.

## 19. Nguyên tắc công bằng, riêng tư và bền vững

Dữ liệu tải trực có thể ảnh hưởng đến lịch làm việc và đánh giá con người. Cần dùng nó có trách nhiệm:

- So sánh các nhóm có phạm vi, thời lượng coverage và loại service tương đương.
- Công khai định nghĩa metric và mục đích sử dụng.
- Không dùng số page thô để xếp hạng cá nhân.
- Phân biệt tải do service reliability với tải do quy trình hoặc routing.
- Giới hạn truy cập dữ liệu cá nhân và thời gian lưu theo chính sách.
- Cho đội trực cơ hội giải thích các đợt tải bất thường.
- Đưa feedback về fatigue, thời gian nghỉ và khả năng phục hồi vào review.
- Kiểm tra phân bổ ca đêm, cuối tuần và ngày lễ qua nhiều chu kỳ, không chỉ một tuần.
- Thiết kế backup/secondary để một người không phải xử lý nhiều incident nghiêm trọng cùng lúc.

Một lịch phủ đủ giờ nhưng khiến một nhóm liên tục nhận ca đêm hoặc handoff vào giờ bất tiện vẫn có thể không bền vững. Công bằng không nhất thiết là mọi đội nhận số page bằng nhau; đó là phân bổ có cân nhắc tới năng lực, ownership, thời gian địa phương, độ phức tạp và khả năng nghỉ ngơi.

## 20. Kiểm thử mô hình đo tải trước khi dùng cho quyết định staffing

Trước khi dùng dashboard để điều chỉnh roster, kiểm tra các tình huống:

- Một incident tạo nhiều notification repeat: incident count chỉ tăng một, notification count tăng theo thực tế.
- Một incident kéo dài qua hai ca: xác định cách tính owner ban đầu và engagement theo từng ca.
- Một incident có nhiều đội tham gia: không đếm thành nhiều incident độc lập ở cấp tổ chức.
- Page tới secondary sau timeout: ghi đúng người/role đã tiếp nhận và thời điểm escalation.
- Ca đi qua nửa đêm: phân loại theo shift_id, không chỉ theo ngày lịch.
- Ca ở timezone có DST: elapsed hours và local schedule được phân biệt.
- Handoff không được acknowledge: phát hiện khoảng trống ownership.
- Alert bị deduplicate: không nhầm notification với interrupt hoặc incident.
- Incident được mở lại: xác định đây là reopen hay sự cố mới theo incident policy.
- Service chuyển owner: lịch sử tải vẫn gắn với ownership tại thời điểm sự kiện.

Đối chiếu một số incident với timeline nguồn để xác nhận dữ liệu tổng hợp. Nếu kết quả dashboard không thể giải thích bằng lịch trực, incident record và notification history, chưa nên dùng nó làm cơ sở thay đổi staffing.

## 21. Checklist quản lý tải trực giữa các ca và múi giờ

**Dữ liệu và định nghĩa**

- Có phân biệt notification, alert instance, page và incident?
- Có incident ID và shift ID ổn định?
- Timestamp được lưu theo UTC và timezone IANA?
- Có ghi owner, severity, acknowledgement, engagement và handoff?
- Notification repeat và incident reopen được phân loại rõ?

**Phân tích tải**

- Có page/coverage hour và incident rate?
- Có engagement time và incident concurrency?
- Có phân tích riêng ca ngày/đêm, cuối tuần và ngày nghỉ?
- Có so sánh theo team/service với mẫu số phù hợp?
- Có phân biệt tải shared incident và tải do ownership riêng?

**Coverage và handoff**

- Primary/secondary có được phân công xuyên suốt?
- Có overlap và owner nhận handoff rõ ràng?
- Có kiểm tra DST, giờ địa phương và lịch nghỉ?
- Có fallback khi đội nhận không acknowledge?
- Incident đang mở có next action, deadline và escalation trigger?

**Quản trị và cải tiến**

- Có review định kỳ với đại diện các đội?
- Có giải thích cho đợt tải bất thường?
- Có dùng metric để cải thiện hệ thống thay vì xếp hạng cá nhân?
- Có giới hạn truy cập và lưu dữ liệu phù hợp?
- Mỗi hành động cải tiến có owner và thời hạn?

Theo dõi tải trực giữa các ca, đội và múi giờ giúp tổ chức nhìn thấy khối lượng thực tế phía sau các notification. Khi phân biệt page với incident, chuẩn hóa theo coverage time, tính đến engagement và handoff, lưu timestamp cùng timezone đúng cách và review ở cấp đội với bối cảnh phù hợp, lịch trực có thể được điều chỉnh dựa trên bằng chứng. Kết quả mong muốn là coverage liên tục, phân bổ công việc công bằng hơn và khả năng phản ứng bền vững khi hệ thống gặp sự cố.
