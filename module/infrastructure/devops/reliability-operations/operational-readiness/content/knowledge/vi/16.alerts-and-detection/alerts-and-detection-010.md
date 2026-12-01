# Rà soát cảnh báo không có hành động rõ ràng hoặc không còn phù hợp

Một cảnh báo chỉ có giá trị khi nó giúp một người hoặc một hệ thống thực hiện quyết định có ích. Nếu người nhận không biết cần kiểm tra điều gì, không có quyền hoặc công cụ để hành động, không thể xác định khi nào tình huống đã được xử lý, cảnh báo đó đang tạo thêm công việc thay vì giảm rủi ro. Cảnh báo cũng có thể từng hữu ích nhưng trở nên lỗi thời sau khi kiến trúc, SLO, dependency, cách trực hoặc quy trình vận hành thay đổi.

Rà soát alert là hoạt động định kỳ và theo sự kiện nhằm xác định rule nào cần giữ, sửa, hạ mức, gộp, chuyển thành ticket/watch hoặc ngừng sử dụng. Việc rà soát cần dựa trên bằng chứng về tác động, tần suất, chất lượng tín hiệu, khả năng hành động và phạm vi dịch vụ. Không nên xóa một alert chỉ vì nó ít firing; một cảnh báo hiếm có thể bảo vệ tình huống nghiêm trọng. Ngược lại, không nên giữ một page chỉ vì nó đã tồn tại lâu hoặc từng được tạo sau một incident.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, quản trị vòng đời alert là một phần của khả năng vận hành production. Dịch vụ cần chứng minh mỗi page có mục đích, owner, điều kiện kích hoạt, hành động và runbook; mỗi watch/ticket có nơi theo dõi; các rule lỗi thời được cập nhật hoặc loại bỏ có kiểm soát. Operational Readiness Review (ORR) nên kiểm tra cả chất lượng rule lẫn cách nhóm duy trì chúng sau khi bàn giao.

## Vì sao phải rà soát cảnh báo?

Alert được tạo theo trạng thái kiến trúc và quy trình tại một thời điểm. Sau đó, dịch vụ có thể thay đổi: một dependency được thay thế, một job chuyển sang nền tảng khác, SLO được điều chỉnh, autoscaling tự xử lý một loại spike, team owner đổi tên hoặc runbook chuyển vị trí. Nếu alert không được cập nhật, nó có thể tiếp tục báo một điều không còn đúng, gửi đến người không còn chịu trách nhiệm hoặc hướng dẫn người trực chạy một thao tác đã lỗi thời.

Rà soát định kỳ giúp:

- Giảm page không có hành động và page không cần phản ứng ngoài giờ.
- Phát hiện rule không còn phản ánh kiến trúc, SLI/SLO hoặc dependency hiện tại.
- Sửa routing, owner, severity, dashboard và runbook đã lỗi thời.
- Phân biệt tín hiệu gây nhiễu với tín hiệu cần thiết nhưng chưa được quan sát đúng.
- Tìm khoảng trống phát hiện từ những incident mà monitoring bỏ sót.
- Giảm cảnh báo trùng, cascade alert và notification không tạo thêm thông tin.
- Bảo đảm alert vẫn hoạt động sau thay đổi release, platform hoặc lịch trực.
- Tạo bằng chứng rằng dịch vụ có cơ chế quản trị cảnh báo trong suốt vòng đời.

Alert fatigue không chỉ đến từ số lượng page lớn. Một page hiếm nhưng luôn sai route, không có runbook hoặc không thể xác minh cũng làm giảm niềm tin của người trực. Chất lượng cần được đánh giá theo khả năng giúp giảm tác động, không chỉ theo số lượng alert đã cấu hình.

## Dấu hiệu một cảnh báo cần được rà soát

Một alert có thể cần rà soát khi có một hoặc nhiều dấu hiệu sau:

- Người nhận thường xuyên acknowledge nhưng không thực hiện hành động nào.
- Runbook chỉ nói “kiểm tra hệ thống”, không có bước xác minh hoặc điều kiện quyết định.
- Alert firing thường xuyên trong tình huống bình thường, sau đó tự resolve mà không cần can thiệp.
- Alert luôn firing trong một maintenance window hoặc sau một thay đổi đã được chấp nhận.
- Cùng một nguyên nhân tạo nhiều page từ các metric hoặc service liên quan.
- Rule gửi đến team, lịch trực hoặc paging destination không còn tồn tại.
- Service, endpoint, queue, database hoặc dependency trong nội dung alert đã bị thay thế.
- Ngưỡng được sao chép từ môi trường khác và không còn phù hợp với baseline/SLO hiện tại.
- Alert phụ thuộc metric không còn được instrument, bị đổi tên hoặc có cardinality/label sai.
- Alert chỉ đo tài nguyên nhưng không liên kết với tác động hoặc nguy cơ đến người dùng.
- Không ai xác định được owner, mục đích hoặc người phê duyệt của rule.
- Một incident thực tế xảy ra nhưng không có alert nào phát hiện đủ sớm.
- Một alert có độ nghiêm trọng cao nhưng không được kiểm thử firing, routing hoặc escalation.
- Cảnh báo được mute/silence kéo dài mà không có thời hạn hoặc kế hoạch xử lý.

Các dấu hiệu này là lý do mở review, không tự động chứng minh alert phải bị xóa. Ví dụ, page lặp lại có thể do threshold sai, nhưng cũng có thể phản ánh một vấn đề vận hành thật chưa được khắc phục. Trước khi thay rule, phải xác định nguyên nhân và rủi ro nếu giảm khả năng phát hiện.

## Phân biệt alert không có hành động và alert không còn phù hợp

Hai nhóm có thể chồng lấp nhưng cần xử lý khác nhau.

| Nhóm | Dấu hiệu | Câu hỏi cần trả lời | Hướng xử lý thường gặp |
|---|---|---|---|
| Không có hành động rõ ràng | Người trực không biết làm gì, không có runbook hoặc không có quyết định cụ thể | Page có yêu cầu con người can thiệp ngay không? Hành động nào có thể giảm tác động? | Viết lại rule/runbook, chuyển sang watch/ticket hoặc retire nếu không còn giá trị |
| Không còn phù hợp | Service, metric, dependency, owner hoặc SLO đã thay đổi | Rule còn đo đúng rủi ro và gửi đến đúng người không? | Cập nhật signal, threshold, route, severity hoặc loại bỏ rule cũ |
| Trùng lặp | Nhiều alert mô tả cùng triệu chứng hoặc cùng nguyên nhân | Alert nào cung cấp thông tin độc lập và cần thiết? | Group, deduplicate, inhibit hoặc hợp nhất rule |
| Quá nhạy | Spike ngắn hoặc biến động bình thường gây firing | Cửa sổ, số mẫu và threshold có phản ánh tác động thật không? | Hiệu chỉnh cửa sổ, hysteresis, baseline hoặc mức thông báo |
| Quá chậm | Alert chỉ firing sau khi SLO đã bị vi phạm lâu | Có tín hiệu sớm đáng tin cậy và hành động giảm thiểu nào không? | Thêm burn-rate, trend hoặc capacity alert phù hợp |
| Không đáng tin | Metric thiếu, denominator thấp, scrape lỗi hoặc dữ liệu không nhất quán | Rule có phân biệt lỗi hệ thống với mất telemetry không? | Sửa instrumentation, thêm no-data handling hoặc tạm ngừng kết luận từ tín hiệu đó |
| Không có owner | Route không hoạt động hoặc team không chịu trách nhiệm | Ai chịu trách nhiệm nhận và xử lý? | Gán owner và xác minh routing trước khi tiếp tục page |

Alert không có hành động đôi khi nên chuyển thành ticket, nhưng chỉ khi việc trì hoãn không làm tăng đáng kể tác động. Alert lỗi thời đôi khi cần retire, nhưng trước đó phải xác minh không còn consumer hoặc tình huống rủi ro phụ thuộc vào nó.

## Tiêu chuẩn của một alert có thể hành động

Một page tốt phải cho người nhận biết được tình huống, lý do cần phản ứng ngay và bước đầu tiên có thể thực hiện. Dùng các tiêu chí sau để đánh giá.

### 1. Có triệu chứng hoặc rủi ro cụ thể

Tên và mô tả phải nói điều gì đang xảy ra, ở dịch vụ hoặc thành phần nào, trong môi trường/phạm vi nào. `High CPU` thường quá chung. Một mô tả hữu ích hơn là “orders-api đang thiếu CPU headroom và checkout latency có nguy cơ vi phạm SLO”. Alert không nhất thiết phải biết nguyên nhân gốc; nó cần nêu triệu chứng đáng tin cậy.

### 2. Có tác động hoặc thời gian cần phản ứng

Page phải liên kết với tác động người dùng, rủi ro dữ liệu/bảo mật, SLO hoặc một giới hạn sắp bị chạm. Nếu chỉ là xu hướng dài hạn có thể xử lý trong giờ làm việc, hãy cân nhắc ticket hoặc watch. Cần nêu lý do tại sao người trực phải được đánh thức lúc này.

### 3. Có hành động an toàn và khả thi

Runbook phải đưa ra bước xác minh và hành động có thể thực hiện bởi vai trò nhận page. Ví dụ: xác định release gây lỗi, pause rollout, chuyển traffic, giảm tải, bật chế độ suy giảm hoặc escalation đến owner dependency. Nếu người trực không có quyền thực hiện, phải chỉ rõ ai có quyền và cách liên hệ.

### 4. Có điều kiện thành công hoặc phục hồi

Người trực cần biết khi nào hành động đã có hiệu quả: error rate giảm, queue age ổn định, request success trở lại, dependency phục hồi hoặc business invariant được xác minh. Nếu không có tiêu chí resolve, alert có thể được đóng chỉ vì metric dao động xuống dưới ngưỡng trong chốc lát.

### 5. Có owner và đường escalation

Alert phải định tuyến đến team chịu trách nhiệm, có backup/escalation nếu không acknowledge và có người sở hữu nội dung rule. Một địa chỉ nhóm chung không đủ nếu không ai chịu trách nhiệm nhận việc.

### 6. Có bằng chứng và ngữ cảnh đủ dùng

Alert nên dẫn đến dashboard, trace, log, SLO và release/config history phù hợp. Không nhồi payload nhạy cảm hoặc log lớn vào nội dung page. Người trực phải có quyền truy cập nguồn bằng chứng trong ca trực.

### 7. Có kiểm thử và được duy trì

Rule cần được kiểm thử firing, resolve, route và escalation. Runbook cần được thực hiện thử bởi người không phải tác giả. Có lịch review và trigger review khi kiến trúc hoặc quy trình thay đổi.

## Quy trình rà soát alert theo bằng chứng

Một review hiệu quả đi từ inventory đến quyết định, rồi kiểm chứng thay đổi. Không nên bắt đầu bằng việc xóa các rule ít firing vì số lần xuất hiện không phản ánh đầy đủ rủi ro.

### Bước 1: Lập inventory và xác định phạm vi

Thu thập các rule đang tồn tại từ monitoring platform, alert manager, paging provider, service catalog và repository cấu hình. Với mỗi rule, ghi:

- Alert ID/name, rule expression và nguồn metric/log/event.
- Service, component, environment, region và dependency liên quan.
- Severity, notification route, owner và escalation policy.
- Runbook, dashboard và tài liệu liên kết.
- Ngày tạo, ngày sửa gần nhất, người thay đổi và version/config revision.
- Trạng thái enabled, disabled, silenced hoặc deprecated.
- Các rule tương tự hoặc có cùng fingerprint/group.

Inventory cần bao gồm page, ticket alert, watch signal, no-data rule và các alert được tạo bởi nền tảng. Nếu chỉ xem repository mà bỏ qua rule cấu hình trực tiếp trên giao diện, nhóm có thể bỏ sót một cảnh báo production đang hoạt động.

### Bước 2: Thu thập lịch sử và bối cảnh

Xem lịch sử firing/resolved, notification, acknowledgement, escalation, incident và thay đổi liên quan. Chọn khoảng thời gian đủ đại diện cho chu kỳ workload. Với job chạy theo tháng hoặc mùa vụ, vài ngày dữ liệu không đủ để kết luận alert không còn cần thiết.

Thông tin hữu ích gồm:

- Số lần firing, số page và số notification.
- Thời lượng firing và số lần flapping.
- Tỷ lệ page được acknowledge và thời gian acknowledge.
- Số lần người trực thực hiện hành động theo runbook.
- Số lần page không có hành động hoặc được resolve tự động.
- Incident mà alert đã phát hiện hoặc bỏ sót.
- Số lần silence, thời gian silence và lý do.
- Thay đổi service, SLO, metric, dependency, ownership và lịch trực.

Không diễn giải “không có incident” là “alert vô ích”. Có thể rule chưa từng gặp điều kiện hiếm hoặc đã ngăn một sự cố trước khi tác động xảy ra. Cần kết hợp threat/risk model, lịch sử lỗi và kiểm thử giả lập.

### Bước 3: Đánh giá tính cần thiết

Hỏi liệu rủi ro mà alert bảo vệ còn tồn tại hay không. Nếu service đã chuyển khỏi database cũ, alert connection pool của database đó có thể retire sau khi xác nhận không còn workload. Nếu một lỗi hiếm có hậu quả nghiêm trọng, alert vẫn có thể cần giữ dù nhiều tháng không firing.

Xem xét:

- Rủi ro hoặc hành trình mà rule được thiết kế để bảo vệ.
- Mức độ quan trọng và tác động khi rule không tồn tại.
- Có tín hiệu khác phát hiện cùng rủi ro sớm hơn hoặc tốt hơn không.
- Có cơ chế tự phục hồi đã được kiểm chứng thay thế nhu cầu page không.
- Alert có phát hiện khoảng trống mà dashboard/SLO khác không bao phủ không.
- Rủi ro có thể được theo dõi bằng ticket, capacity review hoặc security process không.

Không retire alert bảo vệ rủi ro nghiêm trọng chỉ vì nó không có hành động thường xuyên. Có thể cần chuyển thành page theo điều kiện khác, kiểm thử định kỳ hoặc giữ như một cảnh báo bảo vệ hiếm gặp.

### Bước 4: Đánh giá actionability

Thực hiện walkthrough: giả sử alert firing ngay bây giờ, người trực sẽ làm gì trong 5 phút đầu? Họ có hiểu triệu chứng, biết dashboard, có quyền, có runbook và có thể xác định bước tiếp theo không? Nếu câu trả lời là không, ghi rõ thiếu sót.

Có thể dùng một bảng chấm đơn giản:

| Tiêu chí | Đạt khi | Nếu không đạt |
|---|---|---|
| Meaning | Tên và mô tả nêu rõ triệu chứng/phạm vi | Viết lại tên, description và labels |
| Urgency | Có lý do cần phản ứng trong ca trực | Hạ sang ticket/watch hoặc điều chỉnh điều kiện page |
| Action | Có bước an toàn, cụ thể và có quyền thực hiện | Viết runbook, xác định quyền hoặc chuyển owner |
| Owner | Có service/team owner và backup route | Gán owner, sửa routing và test escalation |
| Evidence | Có dashboard/log/trace hoặc truy vấn hữu ích | Bổ sung liên kết và kiểm tra quyền truy cập |
| Recovery | Có tiêu chí xác minh và resolve | Định nghĩa recovery condition/hysteresis |
| Test | Rule và route đã được thử | Bổ sung kiểm thử trước khi bật lại |

Không nhất thiết dùng điểm số tổng hợp để quyết định. Một tiêu chí quan trọng như owner hoặc hành động an toàn không đạt có thể đủ để page chưa sẵn sàng.

### Bước 5: Kiểm tra chất lượng tín hiệu và ngưỡng

Xác minh metric còn tồn tại, đơn vị và label đúng, query không bị lỗi, denominator có ý nghĩa và dữ liệu đủ mới. So sánh firing với SLI/SLO, incident và hành vi thực tế. Đánh giá cửa sổ, `for` duration, threshold, hysteresis, no-data behavior và điều kiện resolve.

Nếu alert thường firing trong deploy bình thường, kiểm tra xem đó là tín hiệu cần page, một trạng thái expected hay một khoảng thời gian thiếu instrumentation. Nếu alert chỉ firing khi SLO đã vi phạm lâu, xem xét burn-rate hoặc leading indicator. Không sửa ngưỡng chỉ để giảm số page mà không kiểm tra missed detection.

### Bước 6: Phân tích trùng lặp và quan hệ nguyên nhân

Nhóm alert theo service, dependency, symptom, failure domain và incident. Xác định rule nào là triệu chứng gốc, rule nào là hậu quả hoặc cung cấp thông tin bổ sung. Có thể dùng grouping/dedup/inhibition thay vì xóa một rule có giá trị chẩn đoán.

Ví dụ, database unavailable có thể tạo page database, API 5xx, pool exhausted và worker lag. Một page chính có thể đủ để đánh thức người trực; các alert khác có thể được nhóm trong cùng incident để cung cấp bằng chứng. Nhưng nếu worker lag có deadline nghiệp vụ độc lập, không suppress nó chỉ vì database alert đang firing.

### Bước 7: Chọn quyết định và ghi lý do

Mỗi rule được gán một quyết định rõ ràng:

- Keep: giữ nguyên vì còn cần thiết và có thể hành động.
- Tune: sửa expression, threshold, window, labels, severity hoặc recovery condition.
- Rewrite: thiết kế lại vì signal/logic hiện tại không còn phù hợp.
- Re-route: đổi owner, paging target hoặc escalation.
- Merge/group: hợp nhất notification hoặc nhóm các alert liên quan.
- Downgrade: chuyển page thành ticket/watch/notification khi không cần phản ứng tức thời.
- Retire: ngừng rule sau khi xác minh rủi ro được bao phủ hoặc không còn tồn tại.
- Replace: thay bằng rule mới; cần kiểm tra khoảng trống phát hiện trong thời gian chuyển tiếp.

Ghi căn cứ, người phê duyệt, rủi ro còn lại, ngày hiệu lực và cách rollback thay đổi rule. Nếu chưa đủ bằng chứng, giữ trạng thái review pending và giao người thu thập dữ liệu thay vì tự động retire.

### Bước 8: Thực hiện thay đổi có kiểm soát

Sửa rule qua nguồn cấu hình được quản lý, review và version control theo quy trình của tổ chức. Tránh chỉnh trực tiếp trên giao diện production mà không đồng bộ về repository hoặc audit. Với thay đổi severity, route hoặc retire, xác định người phê duyệt và thời điểm có thể ảnh hưởng đến ca trực.

Nếu thay thế rule, có thể chạy song song rule cũ và mới trong một khoảng quan sát, nhưng cần tránh tạo page trùng. Dùng test receiver, shadow evaluation hoặc chế độ không gửi page nếu nền tảng hỗ trợ. Chỉ tắt rule cũ sau khi rule mới được xác minh và có đường quay lại.

### Bước 9: Kiểm thử và quan sát sau thay đổi

Kiểm thử cả firing lẫn resolve, route, dedup/group, escalation và runbook. Dùng test event hoặc môi trường an toàn để không đánh thức người trực ngoài lịch. Sau khi bật, theo dõi số page, false positive, incident detection và các tín hiệu rủi ro được bảo vệ.

### Bước 10: Cập nhật inventory và lịch review

Ghi version, owner, ngày review tiếp theo và trigger review. Cập nhật alert catalog, service catalog, runbook và ORR evidence. Một alert mới hoặc đã sửa phải có người chịu trách nhiệm duy trì.

## Các quyết định xử lý alert

### Giữ nguyên (Keep)

Giữ khi alert còn đo một rủi ro quan trọng, ngưỡng và route phù hợp, có hành động rõ và đã kiểm thử. Alert ít firing vẫn có thể giữ nếu nó bảo vệ sự cố hiếm nhưng nghiêm trọng. Ghi bằng chứng tại sao nó vẫn cần thiết.

### Hiệu chỉnh (Tune)

Tune khi mục tiêu alert còn đúng nhưng điều kiện hoặc cách gửi chưa phù hợp. Các thay đổi thường gặp:

- Điều chỉnh threshold theo SLO, baseline và capacity.
- Thêm cửa sổ duy trì, hysteresis hoặc minimum sample count.
- Sửa label, annotation, owner, severity và runbook URL.
- Thêm no-data handling hoặc kiểm tra scrape failure.
- Chuyển page thành ticket hoặc watch.
- Tách một rule quá rộng thành rule theo endpoint, region hoặc dependency.

Mỗi lần tune cần kiểm tra trade-off giữa false positive và missed detection. Không kéo dài `for` duration chỉ để hết flapping nếu nó làm page đến sau thời điểm có thể giảm tác động.

### Gộp hoặc nhóm (Merge/Group)

Gộp khi nhiều rule tạo page trùng cho cùng một triệu chứng hoặc cùng một failure domain. Giữ lại metric và annotation có giá trị chẩn đoán trong nhóm. Đảm bảo grouping key không quá rộng đến mức gộp các sự cố độc lập.

### Hạ mức (Downgrade)

Chuyển page thành ticket/watch khi tín hiệu không cần người trực hành động ngay. Việc hạ mức phải có owner và deadline, không được biến một rủi ro thật thành việc không ai xử lý. Có thể đặt điều kiện nâng mức nếu tình trạng kéo dài, tác động tăng hoặc thời gian đến giới hạn giảm.

### Ngừng sử dụng (Retire)

Retire khi thành phần hoặc rủi ro không còn tồn tại, rule đã được thay thế đầy đủ, metric không còn được hỗ trợ hoặc alert không còn giá trị vận hành. Trước khi retire:

1. Xác minh service/dependency không còn hoạt động hoặc rủi ro đã được bao phủ bằng rule khác.
2. Kiểm tra lịch job, traffic theo mùa và consumer ít xuất hiện.
3. Xác nhận owner của hệ thống liên quan.
4. Ghi lý do, ngày retire, approver và phương án khôi phục rule nếu cần.
5. Tắt rule theo quy trình, theo dõi hệ thống và xác nhận không có khoảng trống phát hiện.
6. Xóa cấu hình hoặc metric cũ chỉ khi không còn consumer khác phụ thuộc.

Tắt rule trước rồi mới điều tra có thể tạo blind spot. Với alert bảo vệ rủi ro nghiêm trọng, cần có rule thay thế hoặc chấp nhận rủi ro được phê duyệt trước khi ngừng.

## Những trường hợp đặc biệt cần thận trọng

### Alert hiếm nhưng hậu quả nghiêm trọng

Một cảnh báo về mất dữ liệu, quorum loss, backup failure hoặc truy cập trái phép có thể không firing trong nhiều tháng. Tần suất thấp không phải lý do retire. Đánh giá xác suất, tác động, khả năng phát hiện khác và kiểm thử định kỳ. Có thể giữ alert nhưng cải thiện test và runbook.

### Alert phụ thuộc metric đã đổi tên

Metric có thể được đổi tên trong release hoặc instrumentation mới. Nếu query trả về no data, không được coi là trạng thái khỏe. Cần kiểm tra metric discovery, scrape target, label schema và alert evaluation. Có thể tạo monitoring-gap alert riêng để phát hiện mất tín hiệu.

### Alert đã bị silence lâu ngày

Silence là biện pháp tạm thời cho maintenance hoặc tình huống đã biết. Silence kéo dài có thể che lỗi thật. Kiểm tra creator, lý do, matcher, ngày hết hạn và alert có firing trong thời gian silence hay không. Nếu rule không còn cần thiết, retire theo quy trình; không dùng silence vô thời hạn như cách thay thế review.

### Alert không có hành động vì tự động hóa đã xử lý

Nếu hệ thống tự phục hồi một cách đáng tin cậy, page có thể được chuyển thành event/watch. Tuy nhiên, cần theo dõi kết quả tự phục hồi và page khi cơ chế đó thất bại, lặp quá mức hoặc làm cạn capacity. Không bỏ cảnh báo chỉ vì automation đã được triển khai; cần một tín hiệu giám sát automation.

### Alert về capacity dài hạn

Capacity forecast có thể cần người xem xét nhưng không nhất thiết cần page lúc nửa đêm. Chuyển thành ticket hoặc planning alert có deadline dựa trên thời gian cần bổ sung capacity. Chỉ page khi thời gian đến giới hạn nhỏ hơn lead time xử lý hoặc có nguy cơ tác động dịch vụ trước ca làm việc tiếp theo.

### Alert bảo mật và tuân thủ

Không hạ mức hoặc retire security alert chỉ dựa trên số false positive mà chưa phối hợp với Security owner. Cần hiểu threat model, nguồn phát hiện, yêu cầu điều tra và quy trình incident response. Nếu rule gây nhiễu, cải thiện enrichment, correlation và confidence thay vì làm mất khả năng phát hiện.

## Đo chất lượng alert và hiệu quả review

Số lượng alert giảm không đồng nghĩa chất lượng tăng. Cần theo dõi đồng thời mức nhiễu, khả năng phát hiện và kết quả xử lý.

Các chỉ số có thể dùng:

- **Actionable page rate:** tỷ lệ page dẫn đến điều tra hoặc hành động có ý nghĩa.
- **No-action page rate:** tỷ lệ page được acknowledge/resolve mà không có hành động, kèm phân loại nguyên nhân.
- **False-positive rate:** tỷ lệ firing không phản ánh điều kiện rủi ro dự kiến sau khi review.
- **Missed-detection count:** incident thực tế mà rule hiện tại không phát hiện đúng hạn.
- **Duplicate page rate:** số page trùng hoặc cùng một nguyên nhân trong một incident.
- **Stale rule count:** số rule quá hạn review, không có owner hoặc tham chiếu runbook lỗi.
- **Routing failure rate:** tỷ lệ page không đến đúng người hoặc escalation không hoạt động.
- **Detection latency:** thời gian từ khi điều kiện bắt đầu đến khi alert phát hiện.
- **Acknowledgement/escalation time:** thời gian người trực nhận và chuyển cấp.
- **Review completion:** tỷ lệ rule được review đúng chu kỳ và action được đóng đúng hạn.
- **Coverage:** tỷ lệ hành trình/SLO/rủi ro quan trọng có cơ chế phát hiện phù hợp.

Các chỉ số cần có định nghĩa thống nhất. Một page không có hành động có thể vẫn hữu ích nếu người trực xác minh rằng hệ thống tự phục hồi và không cần can thiệp; do đó, phân loại nguyên nhân quan trọng hơn đếm thô. Không tối ưu actionable rate bằng cách giảm page quá mức và làm tăng missed detection.

### Cân bằng false positive và missed detection

False positive làm mất thời gian và giảm niềm tin; missed detection làm sự cố kéo dài hoặc không được phát hiện. Threshold quá nhạy có thể tăng false positive, còn threshold quá cao hoặc cửa sổ quá dài có thể làm tăng missed detection/detection latency.

Khi thay đổi rule, hãy hỏi:

- Tình huống nào có thể không còn được phát hiện sau thay đổi?
- Có tín hiệu độc lập nào vẫn bảo vệ cùng rủi ro không?
- Có thể chạy rule mới ở chế độ shadow để so sánh không?
- Cần kiểm thử synthetic/fault injection nào để xác nhận detection?
- Thời gian quan sát có bao phủ workload theo chu kỳ không?
- Ai chấp nhận rủi ro còn lại nếu alert bị hạ mức hoặc retire?

## Lịch rà soát và trigger review

Không có một chu kỳ duy nhất phù hợp cho mọi alert. Tần suất cần dựa trên severity, mức độ quan trọng, tốc độ thay đổi và lịch sử chất lượng.

Một cách tổ chức tham khảo:

- Page cho dịch vụ trọng yếu: review sau incident, sau thay đổi lớn và theo chu kỳ quản trị được quy định.
- Alert gắn với SLO: review khi SLO, SLI, traffic mix hoặc error budget policy thay đổi.
- Capacity/forecast alert: review cùng chu kỳ capacity planning và khi có thay đổi tăng trưởng.
- Dependency alert: review khi dependency được thay thế, đổi quota, endpoint hoặc owner.
- Watch/ticket: review trong backlog hoặc service review theo lịch.
- Security alert: review theo quy trình và chu kỳ do Security owner quy định.

Ngoài lịch định kỳ, các sự kiện nên kích hoạt review:

- Deploy thay đổi metric, endpoint, schema, queue hoặc service topology.
- Đổi team owner, lịch trực, paging provider hoặc escalation policy.
- SLO/SLA, business criticality hoặc hành trình người dùng thay đổi.
- Incident có alert không phát hiện, phát hiện muộn hoặc tạo quá nhiều page.
- Thay đổi autoscaling, self-healing, failover hoặc cơ chế tự động hóa.
- Runbook, dashboard hoặc service catalog được di chuyển/đổi tên.
- Rule bị silence nhiều lần hoặc không có người nhận trong nhiều ca.
- Thay đổi nền tảng monitoring, metric schema hoặc alert manager.

Alert phải có `next_review_date` hoặc trigger rõ ràng. Nếu không thể review đúng hạn, owner cần ghi nhận lý do và rủi ro tạm thời; không để rule trôi khỏi quản trị.

## Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Alert owner | Duy trì ý nghĩa, rule, threshold, route, runbook và lịch review |
| Service owner | Chịu trách nhiệm coverage cho SLI/SLO và rủi ro vận hành của dịch vụ |
| On-call/SRE | Cung cấp phản hồi từ ca trực, phân loại page có/không có hành động và xác minh runbook |
| Observability/platform team | Duy trì pipeline metric, alert engine, routing platform và chuẩn cấu hình |
| Security owner | Phê duyệt thay đổi liên quan đến phát hiện bảo mật và escalation |
| Incident commander | Đưa ra phản hồi về phát hiện, correlation và nhu cầu trong incident |
| Change/release owner | Đánh giá tác động của thay đổi release đến alert và telemetry |
| ORR reviewer | Kiểm tra bằng chứng, owner, test và rủi ro còn lại trước bàn giao |

Một alert có thể có nhiều người tham gia nhưng cần một owner chính chịu trách nhiệm cuối cùng. Team platform có thể vận hành hệ thống alert, nhưng service owner vẫn cần chịu trách nhiệm về điều kiện phát hiện và hành động của dịch vụ.

## Ví dụ rà soát một cảnh báo không còn phù hợp

Giả sử dịch vụ `orders-api` có page `LegacyWorkerQueueHigh` khi queue của worker cũ vượt một ngưỡng cố định. Sáu tháng trước, worker đã được chuyển sang managed queue và autoscaling consumer. Rule cũ vẫn firing mỗi khi queue legacy exporter không scrape được; page được gửi đến một team đã đổi tên. Người trực thường acknowledge rồi đóng vì dashboard không còn dữ liệu hữu ích.

Nhóm review không xóa ngay. Họ:

1. Xác minh worker cũ đã ngừng hoạt động và không còn producer/consumer nào ghi vào queue legacy.
2. Kiểm tra lịch sử firing và xác nhận page phát sinh do exporter target không còn tồn tại, không phải backlog nghiệp vụ.
3. Kiểm tra rủi ro queue hiện tại được bao phủ bởi metric `oldest_message_age`, consumer lag và SLO của hành trình xử lý đơn hàng.
4. Xác minh alert mới có owner, runbook, routing và test firing/resolution.
5. Chạy alert mới ở chế độ test/shadow trong thời gian đại diện và đối chiếu với queue behavior.
6. Xin service owner và platform owner phê duyệt retire rule cũ.
7. Tắt rule cũ, cập nhật inventory, gỡ route cũ và theo dõi alert mới.
8. Xác nhận không có khoảng trống phát hiện trong các chu kỳ job liên quan.

Kết quả là page cũ được retire có kiểm soát, alert mới tập trung vào tuổi message và tác động nghiệp vụ. Nếu chỉ xóa rule cũ mà không thay thế coverage, nhóm có thể bỏ sót backlog thật.

## Ví dụ: chuyển một page không cần đánh thức người trực thành ticket

Một alert `DiskUsageAbove70Percent` firing hàng ngày trên volume log. Log có lifecycle policy, tốc độ tăng ổn định và dự báo còn nhiều ngày trước khi đạt giới hạn. Người trực không có hành động ngoài giờ; team platform xử lý capacity theo lịch hàng tuần.

Review cho thấy ngưỡng 70% không phản ánh nguy cơ tức thời. Nhóm chuyển tín hiệu thành ticket khi dung lượng vượt ngưỡng planning, đồng thời bổ sung alert page dựa trên dự báo thời gian đến khi đầy nhỏ hơn lead time mở rộng storage. Runbook mới hướng dẫn kiểm tra growth rate, retention policy, dung lượng còn lại và điều kiện page. Như vậy, thông tin capacity vẫn được quản lý nhưng người trực chỉ bị đánh thức khi cần hành động khẩn cấp.

## Mẫu hồ sơ rà soát alert

YAML dưới đây minh họa một bản ghi review. Đây không phải schema bắt buộc của một công cụ cụ thể; tổ chức có thể ánh xạ sang alert catalog hoặc hệ thống change management.

```yaml
alert_review:
  alert_id: "orders-api-legacy-queue-high"
  service: "orders-api"
  owner: "commerce-platform"
  reviewed_at: "YYYY-MM-DD"
  reviewer: "oncall-and-observability"
  current_state:
    severity: "page"
    route: "legacy-team-oncall"
    runbook: "legacy-queue-runbook"
    last_firing_at: "YYYY-MM-DDTHH:MM:SSZ"
    firing_count_window: "review-window"
  assessment:
    risk_still_exists: false
    signal_valid: false
    action_clear: false
    owner_valid: false
    runbook_valid: false
    duplicate_or_related_alerts:
      - "orders-api-oldest-message-age"
  decision:
    action: "retire"
    reason: "Legacy worker and queue are no longer used"
    replacement_alert: "orders-api-oldest-message-age"
    approver: "service-owner"
    effective_date: "YYYY-MM-DD"
  verification:
    replacement_test: "passed"
    routing_test: "passed"
    coverage_gap_check: "passed"
  follow_up:
    owner: "observability-owner"
    next_review_date: "YYYY-MM-DD"
```

Các tên, trạng thái và ngày trong ví dụ là giá trị thay thế. Trong hồ sơ thật, chỉ đặt `risk_still_exists: false` khi có bằng chứng về việc thành phần hoặc rủi ro đã được loại bỏ. Nếu rule mới thay thế rule cũ, phải lưu liên kết và kết quả kiểm thử của rule mới.

## Tích hợp rà soát alert vào Operational Readiness Review

ORR cần xác minh rằng alert không chỉ tồn tại mà còn có thể duy trì trong vận hành. Người đánh giá nên kiểm tra:

1. Có inventory đầy đủ các page, ticket, watch, no-data và security alert không?
2. Mỗi page có triệu chứng, tác động, urgency và hành động rõ ràng không?
3. Alert có owner, route, backup escalation và runbook đang hoạt động không?
4. Có rule nào trỏ đến service, metric, team hoặc dashboard đã bị loại bỏ không?
5. Các alert trùng có được grouping/dedup/inhibition phù hợp không?
6. Silence có owner, lý do, phạm vi và thời hạn không?
7. Có lịch sử page không có hành động, false positive hoặc incident bị bỏ sót được review không?
8. Có quy trình hạ mức, thay thế và retire alert an toàn không?
9. Thay đổi alert được version control, review và kiểm thử như thay đổi production khác không?
10. Có metric theo dõi alert fatigue, routing failure, detection latency và stale rule không?
11. Có trigger review sau deploy, incident, đổi SLO, dependency hoặc ownership không?
12. Các finding từ review có owner, deadline và bằng chứng đóng không?

Bằng chứng có thể gồm alert inventory, review record, lịch sử firing, incident links, actionability assessment, runbook test, routing test, change diff, approval và dashboard chất lượng alert. Bằng chứng cần gắn với service, môi trường, thời điểm và phiên bản rule.

Nếu page không có hành động, không có owner hoặc không đến được người trực, đó là khoảng trống readiness. Nếu một alert cũ được retire, cần chứng minh rủi ro đã hết hoặc được rule khác bao phủ. Không đánh dấu đạt chỉ vì số lượng alert giảm.

## Checklist rà soát và quyết định

- [ ] Inventory bao phủ page, ticket, watch, no-data, security và alert cấu hình ngoài repository.
- [ ] Mỗi alert có mục đích, service, owner, severity, route và runbook.
- [ ] Lịch sử firing, acknowledge, action, incident, silence và escalation đã được xem xét.
- [ ] Khoảng thời gian review bao phủ chu kỳ workload và job liên quan.
- [ ] Rủi ro mà alert bảo vệ vẫn tồn tại hoặc đã có coverage thay thế.
- [ ] Page có triệu chứng, impact, urgency và hành động an toàn rõ ràng.
- [ ] Tín hiệu, metric, label, threshold, window và no-data behavior còn hợp lệ.
- [ ] Alert trùng hoặc liên quan được group/deduplicate/inhibit đúng cách.
- [ ] Watch/ticket có owner, deadline, lịch review và điều kiện nâng mức.
- [ ] Silence có lý do, phạm vi, owner và thời hạn; không thay thế việc retire.
- [ ] Quyết định keep/tune/rewrite/re-route/merge/downgrade/retire có căn cứ và approver.
- [ ] Rule thay thế đã được test trước khi tắt rule cũ.
- [ ] Firing, resolve, routing, escalation và runbook đã được kiểm thử.
- [ ] Thay đổi được version control và có phương án khôi phục cấu hình nếu cần.
- [ ] Alert catalog, runbook, service catalog và ORR evidence đã cập nhật.
- [ ] Finding có owner, deadline, mức rủi ro và tiêu chí đóng.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng. Nếu chưa đủ dữ liệu để đánh giá alert hiếm, giữ rule hoặc lên kế hoạch kiểm thử thay vì retire dựa trên tần suất thấp. Nếu thay đổi làm giảm coverage, phải có quyết định chấp nhận rủi ro theo đúng thẩm quyền.

## Những sai lầm thường gặp

- **Xóa alert ít firing:** có thể bỏ mất cơ chế phát hiện sự cố hiếm nhưng nghiêm trọng. Đánh giá rủi ro, lịch workload và test trước khi retire.
- **Giữ alert chỉ vì từng hữu ích:** kiến trúc và owner đã thay đổi khiến rule trở thành nhiễu. Review theo sự kiện và cập nhật inventory.
- **Đếm page mà không xem hành động:** số page giảm không chứng minh chất lượng tăng. Theo dõi actionability và missed detection cùng lúc.
- **Hạ severity để giảm alert fatigue:** có thể trì hoãn xử lý sự cố thật. Xác định tác động và thời gian phản ứng trước khi đổi route.
- **Tắt rule cũ trước khi kiểm thử rule mới:** tạo khoảng trống phát hiện. Chạy song song/shadow hoặc kiểm thử thay thế trước khi retire.
- **Chỉ xem repository:** bỏ sót alert cấu hình trực tiếp trên monitoring platform. Đối chiếu inventory từ mọi nguồn đang gửi page.
- **Không kiểm tra route và runbook:** rule đúng nhưng người nhận không thể xử lý. Test end-to-end với người trực.
- **Dùng silence vô thời hạn:** che lỗi mà không giải quyết nguyên nhân. Đặt owner, thời hạn và review silence.
- **Gộp alert quá rộng:** che các sự cố độc lập có tác động khác nhau. Thiết kế grouping key theo failure domain và giữ tín hiệu độc lập.
- **Chỉ tối ưu false positive:** làm threshold quá cao và tăng missed detection. Đánh giá cả precision, detection latency và coverage.
- **Không cập nhật owner sau tái cơ cấu:** page đến nhóm không còn trực. Đồng bộ service catalog và lịch on-call.
- **Retire alert cùng lúc xóa metric dùng chung:** dashboard hoặc rule khác có thể phụ thuộc metric. Kiểm tra consumer trước khi dọn instrumentation.
- **Đóng review mà không có follow-up:** vấn đề được ghi nhận nhưng không ai xử lý. Giao owner, deadline và tiêu chí xác minh.

Rà soát alert có chất lượng là hoạt động quản trị rủi ro liên tục. Mỗi page cần có lý do đánh thức người trực, một hành động khả thi và tiêu chí xác minh; mỗi tín hiệu theo dõi cần có owner và lịch xem xét. Khi rule không còn phù hợp, nhóm cần thay thế hoặc retire bằng quy trình có bằng chứng để giữ coverage. Nhờ đó, hệ thống cảnh báo duy trì được khả năng phát hiện sự cố mà không làm người trực bị quá tải bởi những thông báo không tạo ra quyết định hữu ích.
