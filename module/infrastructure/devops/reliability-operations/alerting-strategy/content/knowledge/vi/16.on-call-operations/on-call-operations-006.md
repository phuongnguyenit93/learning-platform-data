# Xử lý cảnh báo ngoài giờ dựa trên mức cần hành động

Một cảnh báo page chỉ có ích khi nó đưa người có trách nhiệm vào đúng thời điểm. Ngoài giờ làm việc, mỗi lần page đều làm gián đoạn thời gian nghỉ của người trực. Nếu mọi metric vượt ngưỡng đều đánh thức on-call, đội vận hành nhanh chóng mệt mỏi và có thể bỏ qua cả những page quan trọng. Ngược lại, nếu hệ thống trì hoãn mọi cảnh báo vào ban đêm, một sự cố đang làm người dùng không thể hoàn tất giao dịch có thể kéo dài mà không ai xử lý. Quyết định đúng phải dựa trên **mức cần hành động ngay**, tác động hiện tại và thời gian còn lại trước khi hậu quả trở nên nghiêm trọng.

Trong **DEVOPS_ALERTING_STRATEGY**, xử lý cảnh báo ngoài giờ là việc phân biệt cảnh báo cần người can thiệp ngay với cảnh báo có thể được ghi nhận, tạo ticket và xử lý trong giờ làm việc tiếp theo. Severity, urgency và actionability có liên hệ nhưng không đồng nghĩa. Một cảnh báo có thể nghiêm trọng về mặt kỹ thuật nhưng đã được hệ thống tự phục hồi và không cần người trực can thiệp; một tín hiệu có volume thấp vẫn có thể cần page nếu nó cho thấy hành trình quan trọng của người dùng đang thất bại. Bài học này đưa ra cách đánh giá có hệ thống để bảo vệ người dùng và sức khỏe của đội trực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt severity, urgency và actionability khi quyết định có page ngoài giờ hay không.
2. Đánh giá tác động hiện tại, tốc độ suy giảm SLO, thời gian có thể trì hoãn và khả năng tự phục hồi.
3. Xác định trường hợp cần page ngay, tạo ticket chờ giờ làm việc hoặc chỉ theo dõi.
4. Thiết kế chính sách ngoài giờ không làm giảm mức bảo vệ cho sự cố nghiêm trọng.
5. Viết nội dung page/ticket có hành động cụ thể, owner và thời hạn.
6. Dùng lịch trực, quiet hours, inhibition và notification routing đúng phạm vi.
7. Kiểm thử quyết định ngoài giờ bằng kịch bản thực tế và dữ liệu sự cố.

## 1. Ba khái niệm cần tách biệt

Quyết định có đánh thức người trực hay không nên dựa trên ba câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Severity** | Nếu điều kiện này xảy ra, mức độ nghiêm trọng theo chính sách dịch vụ là gì? | SLO checkout fast-burn, mất một region, hoặc queue backlog tăng |
| **Urgency** | Việc xử lý cần bắt đầu khi nào trước khi tác động tăng hoặc cơ hội khắc phục mất đi? | Người dùng đang không thanh toán được; error budget có thể cạn trong 30 phút |
| **Actionability** | Có hành động cụ thể mà một người trực có thể thực hiện ngay để giảm tác động hoặc ngăn tình hình xấu đi không? | Rollback theo runbook, chuyển traffic, khôi phục dependency hoặc điều phối incident |

Ba yếu tố này không thay thế nhau. Severity cao thường gợi ý urgency cao, nhưng cần xét trạng thái hiện tại. Một cảnh báo capacity dự báo đạt 85% sau 10 ngày có thể có severity cảnh báo trung bình và urgency thấp. Một lỗi thanh toán đang xảy ra ở một region có thể có volume nhỏ nhưng urgency cao nếu hành trình quan trọng bị chặn và người trực có thể chuyển traffic.

Actionability không có nghĩa người trực chắc chắn biết nguyên nhân hoặc có thể tự sửa trong vài phút. Họ có thể cần bắt đầu điều tra, kích hoạt incident command hoặc thực hiện bước giảm thiểu an toàn. Tuy nhiên, page nên có lý do rõ ràng để cần một người hành động ngay.

## 2. Câu hỏi quyết định: có cần người làm việc ngay bây giờ?

Trước khi page ngoài giờ, hãy trả lời lần lượt:

1. **Tác động đã xảy ra chưa?** Có người dùng hoặc giao dịch đang bị ảnh hưởng, hay đây mới là dự báo rủi ro?
2. **Tác động có đáng kể không?** Phạm vi, chức năng, số người dùng, region và mức quan trọng của hành trình là gì?
3. **Tình hình có đang xấu đi nhanh không?** Error budget burn, latency, queue age hoặc số lỗi đang tăng theo tốc độ nào?
4. **Có thể chờ đến giờ làm việc không?** Nếu trì hoãn 4–8 giờ, hậu quả có vượt ngưỡng chấp nhận được không?
5. **Có hành động phù hợp ngay lúc này không?** Runbook có bước giảm thiểu, rollback, failover hoặc xác minh có người chịu trách nhiệm không?
6. **Tín hiệu có đủ tin cậy không?** Có nhiều nguồn xác nhận, dữ liệu freshness tốt và không phải một spike ngắn hoặc metric bị lỗi không?
7. **Tự động hóa đã xử lý chưa?** Hệ thống có retry, autoscaling, failover hoặc self-healing đã hoàn tất và đưa dịch vụ về trạng thái ổn định không?

Nếu người dùng đang chịu ảnh hưởng đáng kể, sự cố tiếp tục diễn tiến và có hành động cần thực hiện ngay, hãy page. Nếu chưa có tác động hiện tại, thời gian trì hoãn còn an toàn và có thể xử lý theo ticket, hãy tạo công việc cho ca tiếp theo. Nếu tín hiệu chưa đủ tin cậy, hãy xác minh bằng nguồn độc lập hoặc cảnh báo chất lượng dữ liệu; không biến sự không chắc chắn thành kết luận rằng dịch vụ khỏe.

## 3. Ma trận quyết định ngoài giờ

Bảng sau là khung tham khảo. Chính sách thực tế cần được service owner và đội trực thống nhất theo SLO, mức ảnh hưởng và khả năng phục hồi.

| Tình huống | Tác động hiện tại | Cần hành động ngay? | Xử lý ngoài giờ |
|---|---|---|---|
| Checkout production thất bại trên diện rộng, fast-burn | Cao, đang xảy ra | Có; cần giảm thiểu hoặc điều phối | Page primary on-call ngay |
| Một region không phục vụ request, traffic đang được failover thành công | Có nhưng đã được giảm thiểu; cần xác minh ổn định | Có thể cần xác nhận và theo dõi ngắn hạn | Page nếu failover chưa ổn định hoặc còn tác động; nếu đã ổn định, tạo ticket follow-up |
| CPU cao trong một pod, service SLI bình thường và autoscaling đã xử lý | Chưa thấy tác động người dùng | Thường không | Ghi nhận hoặc ticket giờ làm việc |
| Disk dự báo đầy trong 10 ngày, có dung lượng dự phòng | Rủi ro tương lai | Không cần đánh thức | Ticket có deadline và owner |
| Queue age tăng nhưng vẫn trong giới hạn xử lý, backlog đang giảm | Chưa vượt mục tiêu | Không, nếu xu hướng tiếp tục hồi phục | Theo dõi hoặc ticket tùy ngưỡng |
| Queue age vượt giới hạn và đơn hàng đang trễ | Có tác động nghiệp vụ | Có nếu cần tăng worker hoặc xử lý stuck jobs | Page đội sở hữu |
| Synthetic check thất bại một lần, lần sau thành công và SLI thực tế bình thường | Chưa xác nhận | Thường không | Ghi nhận; page nếu nhiều lần thất bại hoặc SLI xác nhận |
| Metric quan trọng ngừng cập nhật, không thể đánh giá SLO | Không rõ do thiếu dữ liệu | Có thể cần hành động ngay nếu không có tín hiệu thay thế cho critical service | Page đội telemetry nếu mất khả năng quan sát tạo rủi ro nghiêm trọng; nếu không, ticket theo policy |

Không dùng bảng này như bộ quy tắc cứng cho mọi service. Ví dụ, một queue phục vụ giao dịch tài chính có thể cần page sớm hơn queue xử lý báo cáo. Một region ít traffic vẫn có thể cần page nếu đó là vùng duy nhất phục vụ một nhóm khách hàng quan trọng.

## 4. Liên hệ với SLO và error budget

SLO giúp định lượng mức suy giảm có thể chấp nhận và tốc độ cần phản ứng. Với SLO availability 99,9%, allowed error ratio là 0,1%. Burn rate so sánh tỷ lệ lỗi quan sát được với tỷ lệ lỗi cho phép:

$$
\text{Burn rate} = \frac{\text{Observed bad-event ratio}}{\text{Allowed bad-event ratio}}
$$

Burn rate lớn hơn 1 cho biết error budget đang bị tiêu thụ nhanh hơn tốc độ cho phép. Burn rate rất cao trong cửa sổ ngắn và dài thường là tín hiệu cần page, đặc biệt nếu hành trình người dùng đang bị ảnh hưởng.

Ví dụ với SLO 99,9%:

- Allowed bad ratio là 0,1%.
- Error ratio quan sát là 2,0%.
- Burn rate là 2,0% / 0,1% = 20x.

Nếu burn rate 20x duy trì, budget sẽ bị tiêu thụ nhanh. Người trực cần kiểm tra SLI, phạm vi, dependency và runbook. Nếu cùng lúc có request checkout thất bại, đây là ứng viên page rõ ràng. Nếu chỉ có một cửa sổ ngắn tăng do một spike vài request và cửa sổ dài vẫn ổn định, cần xem volume, synthetic check và điều kiện xác nhận trước khi page.

Đối với SLO dựa trên latency, hãy dùng tỷ lệ request vượt latency objective làm bad-event ratio. Với queue freshness hoặc job completion, bad event có thể là tác vụ vượt deadline. Cách tính phải theo định nghĩa SLI, không dùng một metric hạ tầng thay thế tác động người dùng nếu hai đại lượng không tương đương.

### Multi-window giúp xác nhận xu hướng

Một cửa sổ ngắn phản ứng nhanh nhưng dễ nhiễu; cửa sổ dài xác nhận xu hướng nhưng có thể chậm. Multi-window alerting thường yêu cầu cả hai cùng vượt ngưỡng trước khi page:

- Cửa sổ ngắn: xác nhận vấn đề đang xảy ra ngay lúc này.
- Cửa sổ dài: xác nhận mức tiêu thụ budget có ý nghĩa, không chỉ là spike thoáng qua.
- Traffic guard hoặc synthetic signal: bổ sung bằng chứng khi lưu lượng thấp.

Không nên tăng thời gian duy trì hoặc trì hoãn page chỉ vì đang ngoài giờ nếu điều đó khiến fast-burn vượt quá mục tiêu phản hồi. Thời gian ngoài giờ không làm chậm tốc độ tiêu thụ error budget.

## 5. Đánh giá khả năng tự phục hồi trước khi đánh thức người trực

Một số cảnh báo xuất hiện trong quá trình hệ thống tự xử lý: pod được thay thế, request retry, replica được scale, node được drain hoặc traffic được failover. Nếu cảnh báo chỉ phản ánh một trạng thái trung gian và hệ thống đã tự phục hồi an toàn, page ngay có thể tạo nhiễu.

Tuy nhiên, “có autoscaling” không đủ để bỏ qua cảnh báo. Cần kiểm tra kết quả:

- SLI đã trở lại mục tiêu chưa?
- Queue backlog có giảm và thời gian chờ có nằm trong giới hạn không?
- Replica mới đã healthy và nhận traffic ổn định chưa?
- Failover có hoàn tất, không gây lỗi thứ cấp và không làm cạn capacity ở vùng còn lại không?
- Error budget burn đã giảm trên cả cửa sổ ngắn và dài chưa?
- Có cảnh báo độc lập về hành động tự động thất bại hoặc lặp lại liên tục không?

Có thể dùng một khoảng xác nhận ngắn cho tình huống đã biết có self-healing, nhưng khoảng đó phải được đo và giới hạn. Nếu tự phục hồi thất bại, kéo dài quá thời hạn hoặc tác động người dùng tiếp tục, chuyển sang page theo policy. Đừng dùng thời gian duy trì dài để che giấu một automation không đáng tin cậy.

## 6. Phân biệt page, ticket và theo dõi

Một chính sách ngoài giờ nên có ít nhất ba kết quả:

| Kết quả | Khi dùng | Yêu cầu |
|---|---|---|
| **Page ngay** | Có tác động đáng kể đang diễn ra, thời gian chờ không an toàn và cần người xử lý | Owner on-call, ack timeout, escalation và runbook |
| **Ticket cho ca tiếp theo** | Có vấn đề cần xử lý nhưng có thể trì hoãn an toàn tới giờ làm việc | Owner, mức ưu tiên, deadline, bằng chứng và bước tiếp theo |
| **Theo dõi / ghi nhận** | Tín hiệu chưa yêu cầu hành động hoặc đã tự phục hồi và không còn tác động | Dashboard, ngưỡng tái kích hoạt và cách kiểm tra nếu tái diễn |

Ticket ngoài giờ không được trở thành nơi chứa sự cố nghiêm trọng chỉ vì không muốn đánh thức người trực. Ngược lại, page không nên dùng cho mọi việc có thể cải thiện. Cần nói rõ lý do tại sao hành động phải bắt đầu ngay hoặc tại sao có thể chờ.

### Ví dụ ticket có thể chờ

- Disk còn 30% dung lượng và tốc độ tăng dự báo đầy sau 10 ngày.
- Một cảnh báo latency nhẹ chỉ xuất hiện ở một operation không critical; SLO tổng thể vẫn đạt.
- Một node được thay thế thành công, service khỏe và không có tác động kéo dài; cần review capacity trong ngày làm việc.
- Một cảnh báo certificate sắp hết hạn trong 14 ngày, có đủ thời gian xử lý theo quy trình.

### Ví dụ cần page

- Người dùng không thể đăng nhập hoặc thanh toán trên production.
- Error budget đang bị tiêu thụ nhanh và cửa sổ ngắn/dài đều xác nhận.
- Failover chưa hoàn tất, region còn lại sắp chạm giới hạn capacity.
- Queue vượt deadline nghiệp vụ và có giao dịch đang bị giữ.
- Hệ thống mất khả năng quan sát một critical path trong lúc đã có dấu hiệu sự cố và không có tín hiệu thay thế.

## 7. Severity không được hạ chỉ vì đang ngoài giờ

Severity nên được gán theo tác động và policy dịch vụ. Thời gian trong ngày ảnh hưởng cách tổ chức người nhận, nhưng không thay đổi bản chất sự cố.

Ví dụ, nếu checkout production có severity page theo policy thì 02:00 sáng vẫn phải đi tới on-call. Không chuyển thành ticket chỉ vì văn phòng đóng cửa. Nếu cùng một cảnh báo chỉ là dự báo capacity còn nhiều ngày, nó vẫn có thể là ticket dù xảy ra trong giờ làm việc.

Cần tách hai quyết định:

1. **Classification:** sự cố có mức độ nghiêm trọng nào dựa trên tác động và SLO?
2. **Scheduling:** người nhận nào đang trực và kênh nào được dùng ở thời điểm hiện tại?

Không viết rule kiểu “nếu giờ ngoài hành chính thì severity=warning” cho mọi alert. Cách đó làm mất tín hiệu khẩn cấp và tạo khoảng trống bảo vệ người dùng.

## 8. Xây dựng chính sách theo service và hành trình

Mỗi service có khả năng chấp nhận trì hoãn khác nhau. Hãy ghi rõ:

- Các hành trình người dùng critical và SLO tương ứng.
- Những loại sự cố luôn cần page, bất kể thời điểm.
- Các tín hiệu có thể tự phục hồi và thời hạn xác nhận cho phép.
- Những cảnh báo có thể chuyển thành ticket ngoài giờ.
- Owner, lịch trực, backup và escalation path.
- Runbook nêu rõ hành động an toàn, điều kiện dừng và khi nào cần incident commander.
- Những trường hợp không đủ dữ liệu phải được xử lý như thế nào.

Ví dụ chính sách cho service checkout:

| Alert | Điều kiện | Ngoài giờ |
|---|---|---|
| Checkout fast burn | Burn rate cao trên cửa sổ ngắn và dài, request thất bại | Page ngay |
| Checkout latency SLO | Slow ratio vượt mức nghiêm trọng và traffic đủ lớn | Page |
| Payment dependency timeout | Timeout tăng, checkout SLI cũng xấu | Page |
| Pod restart | Pod thay thế thành công, SLI bình thường | Theo dõi hoặc ticket |
| Disk capacity forecast | Dự báo đầy trong hơn 7 ngày | Ticket ca tiếp theo |
| Synthetic check đơn lẻ | Một lần fail, các lần sau pass, SLI bình thường | Theo dõi; page nếu thất bại liên tiếp hoặc có xác nhận độc lập |

Các ngưỡng và thời gian trong bảng cần được điều chỉnh theo SLO thực tế, traffic, business calendar và khả năng xử lý.

## 9. Dùng quiet hours và notification routing cẩn thận

Một số nền tảng hỗ trợ lịch trực, quiet hours, time intervals hoặc lịch notification theo múi giờ. Chúng giúp thay đổi người nhận và kênh theo thời gian, nhưng không nên được dùng để mute toàn bộ cảnh báo nghiêm trọng.

Một thiết kế phù hợp có thể:

- Chuyển page tới người đang trực ngoài giờ thay vì gửi tới nhóm làm việc ban ngày.
- Gửi ticket và warning vào queue để xử lý trong giờ làm việc.
- Giữ page cho critical alert và sự cố có tác động hiện tại.
- Áp dụng quiet hours cho thông báo thông tin hoặc nhắc lại không khẩn, theo policy.
- Bảo đảm có fallback khi lịch trực trống hoặc người nhận không ack.

Với Alertmanager, route và time intervals có thể điều khiển receiver hoặc thời gian notification tùy phiên bản/cấu hình. Chúng không tự biết người dùng có bị ảnh hưởng hay hành động nào là an toàn. Việc phân loại page/ticket cần nằm trong rule/policy có ý nghĩa vận hành; lịch on-call nên được quản lý bởi nền tảng có roster và acknowledgement.

Không đặt một mute interval bao phủ tất cả severity ngoài giờ. Nếu cần bảo trì có kế hoạch, dùng silence hoặc mute có phạm vi, người phê duyệt, thời hạn hết hiệu lực và kiểm tra các alert critical vẫn có đường xử lý.

## 10. Ví dụ policy phân loại ngoài giờ

Đoạn YAML dưới đây là schema minh họa cho một policy nội bộ; nó không phải cấu hình chuẩn có thể nạp trực tiếp vào Alertmanager. Hệ thống triển khai cần ánh xạ các trường sang alert labels, routing và on-call integration thực tế.

~~~yaml
after_hours_policy:
  timezone: "UTC"
  decisions:
    - name: "critical-user-impact"
      when:
        severity: "page"
        user_impact: "confirmed"
        action_required_now: true
      outcome:
        notification: "page"
        target: "service-oncall"
        acknowledgement_timeout: "5m"
        escalation: "service-escalation-chain"

    - name: "fast-slo-burn"
      when:
        slo_burn: "fast"
        short_and_long_windows_confirm: true
      outcome:
        notification: "page"
        target: "service-oncall"
        acknowledgement_timeout: "5m"

    - name: "safe-to-defer"
      when:
        user_impact: "none_confirmed"
        defer_window_safe: true
        action_required_now: false
      outcome:
        notification: "ticket"
        target: "service-backlog"
        due: "next-business-window"

    - name: "insufficient-evidence"
      when:
        telemetry_confidence: "low"
      outcome:
        notification: "verify"
        target: "telemetry-oncall-or-triage"
        require_independent_signal: true
~~~

Trong policy thực tế, định nghĩa user impact, defer window safe và telemetry confidence phải có tiêu chí đo được hoặc người chịu trách nhiệm xác nhận. Không để một hệ thống tự gán “không có tác động” chỉ vì metric không có dữ liệu.

## 11. Nội dung thông báo phải giải thích vì sao cần page ngoài giờ

Người trực nhận page lúc nửa đêm cần biết tại sao việc này không thể chờ tới sáng. Một thông báo có thể hành động nên có:

| Trường | Nội dung |
|---|---|
| Summary | Triệu chứng, service và phạm vi |
| User impact | Tác động đã xác nhận hoặc rủi ro đang được kiểm tra |
| Observed signal | Giá trị hiện tại, ngưỡng và cửa sổ |
| SLO context | SLO, burn rate hoặc deadline bị vi phạm |
| Why now | Vì sao cần hành động trước giờ làm việc tiếp theo |
| First action | Bước xác minh hoặc giảm thiểu đầu tiên trong runbook |
| Owner | Service/team và người đang trực |
| Escalation | Ack timeout và người tiếp theo |
| Links | Dashboard, logs/traces, runbook và incident |

Ví dụ:

~~~text
[PAGE] Checkout fast burn - production / region-a

User impact: request checkout đang thất bại; 3.8% request lỗi trong 5 phút.
SLO context: allowed bad ratio 0.1%; burn rate 38x.
Why now: error budget đang bị tiêu thụ nhanh; trì hoãn tới giờ làm việc tiếp theo
có thể kéo dài gián đoạn giao dịch.
First action: kiểm tra dashboard checkout và dependency payment; làm theo
bước mitigation trong runbook.
Owner: Commerce Platform On-call.
Ack: 5 phút; nếu chưa ack, page secondary.
~~~

Ví dụ ticket:

~~~text
[TICKET] Disk capacity forecast - production / reporting-worker

Observed: dung lượng trống 30%; xu hướng hiện tại dự báo chạm ngưỡng sau 10 ngày.
User impact: chưa ghi nhận ảnh hưởng tới SLI.
Why it can wait: còn đủ thời gian xử lý trong ca làm việc kế tiếp theo capacity plan.
Action: kiểm tra growth trend, retention và lịch mở rộng volume.
Owner: Data Platform.
Due: trước ngày làm việc kế tiếp.
~~~

Không phóng đại tác động để làm page có vẻ khẩn cấp. Nếu chưa xác nhận người dùng bị ảnh hưởng, hãy nói rõ điều đó và nêu lý do page dựa trên rủi ro hoặc thời gian cần phản ứng.

## 12. Tổ chức bàn giao từ ngoài giờ sang giờ làm việc

Nếu một cảnh báo được xử lý hoặc theo dõi ngoài giờ, ca sau cần nhận đủ ngữ cảnh:

- Alert nào vẫn firing hoặc đã resolved nhưng còn follow-up?
- Ai đã ack và đang sở hữu incident?
- Tác động người dùng đã xác nhận ở phạm vi nào?
- Các giả thuyết nào đã kiểm tra, kết quả ra sao?
- Có silence, maintenance window hoặc workaround nào đang hiệu lực?
- Ticket nào được tạo, owner và deadline là gì?
- Điều kiện nào sẽ kích hoạt page lại trước khi công việc bắt đầu?

Không đóng incident chỉ vì đã đến giờ làm việc. Cũng không để ticket không có owner hoặc deadline. Handover cần có người nhận xác nhận, nhất là khi một workaround đang che triệu chứng hoặc một alert vẫn firing.

## 13. Tránh alert fatigue mà không làm giảm bảo vệ

Mục tiêu không phải giảm số page bằng mọi giá. Mục tiêu là chỉ đánh thức người trực khi có lý do vận hành rõ ràng, đồng thời bảo đảm mọi page quan trọng được nhận và xử lý.

Các biện pháp giảm nhiễu phù hợp:

- Dùng SLI/SLO và multi-window burn rate để phân biệt spike ngắn với suy giảm có ý nghĩa.
- Group alert liên quan để người trực nhận được một thông báo có ngữ cảnh.
- Dùng inhibition cho alert phụ thuộc khi đã có sự cố nguồn rõ ràng.
- Dùng thời gian xác nhận ngắn cho tín hiệu nhiễu, nhưng không làm chậm fast-burn quá mục tiêu.
- Chuyển warning và capacity forecast có thể trì hoãn thành ticket có owner/deadline.
- Sửa metric thiếu dữ liệu, nhãn cardinality cao và rule tạo page không có hành động.
- Review các page không có hành động, page bị decline và incident không được ack.

Không dùng silence dài hạn để xử lý alert noisy mà chưa sửa rule. Silence có thể làm mất cảnh báo khi điều kiện trở nên nghiêm trọng. Mỗi silence cần lý do, owner, phạm vi và thời hạn.

## 14. Theo dõi chất lượng chính sách ngoài giờ

Đo lường giúp xác định policy có hoạt động tốt hay không:

| Chỉ số | Ý nghĩa |
|---|---|
| After-hours page rate | Số page ngoài giờ theo service, severity và tuần |
| Actionable page ratio | Tỷ lệ page dẫn tới một hành động hoặc điều phối có ý nghĩa |
| No-action page ratio | Tỷ lệ page được ack nhưng không cần thao tác, điều tra hay quyết định nào |
| Time to acknowledge | Thời gian từ page tới ack hợp lệ |
| Time to mitigate | Thời gian tới khi tác động người dùng được giảm |
| Deferred ticket completion | Tỷ lệ ticket ngoài giờ được xử lý trong hạn ở ca tiếp theo |
| Missed/late critical incident | Sự cố nghiêm trọng bị trì hoãn hoặc phát hiện muộn do policy |
| Repeat page rate | Số page lặp lại cho cùng nguyên nhân hoặc cùng incident |
| On-call load | Số lần đánh thức và thời gian gián đoạn theo người/ca |

Không diễn giải no-action page ratio một cách đơn giản. Một page có thể không cần thay đổi hệ thống nhưng vẫn cần xác minh, điều phối hoặc quyết định không rollback. Review timeline và feedback của người trực để phân biệt page sai với page đã giúp xác nhận an toàn.

Khi giảm page, luôn kiểm tra song song số sự cố bị bỏ lỡ, thời gian phát hiện và tác động người dùng. Một policy chỉ giảm số lần đánh thức nhưng làm tăng thời gian gián đoạn là policy thất bại.

## 15. Kịch bản kiểm thử quyết định ngoài giờ

Hãy mô phỏng các tình huống trong môi trường thử nghiệm hoặc tabletop exercise:

1. **Fast burn thật:** error budget bị tiêu thụ nhanh trên cửa sổ ngắn và dài; page phải đến primary.
2. **Spike ngắn:** một vài request lỗi nhưng SLI dài hạn bình thường; xác nhận rule không tạo page không cần thiết.
3. **Tự phục hồi thành công:** pod restart, SLI trở lại bình thường trong thời hạn cho phép; ticket hoặc theo dõi theo policy.
4. **Tự phục hồi thất bại:** lỗi tiếp tục sau thời gian xác nhận; page phải được phát.
5. **Capacity có thể trì hoãn:** disk dự báo đầy sau nhiều ngày; ticket có deadline.
6. **Traffic thấp:** tỷ lệ lỗi tăng nhưng volume nhỏ; kiểm tra synthetic signal và phạm vi người dùng.
7. **No-data critical:** không thể đánh giá SLO của hành trình quan trọng; xác nhận có đường cảnh báo telemetry riêng.
8. **Alert phát lúc đổi ca:** người trực mới nhận đúng incident và trạng thái ack.
9. **Primary không ack:** secondary nhận page theo escalation policy.
10. **Receiver lỗi:** delivery failure được phát hiện qua kênh độc lập.
11. **Page bị resolve trước ack:** page/escalation đang chờ được xử lý theo policy.
12. **Ticket tới ca sau:** ticket có owner, deadline, bằng chứng và bước tiếp theo; người nhận xác nhận.

Ghi lại timestamp, quyết định page/ticket, bằng chứng dùng để quyết định, người nhận và kết quả. So sánh với policy đã công bố; nếu hai người có kinh nghiệm đánh giá cùng một kịch bản nhưng chọn kết quả khác nhau, tiêu chí cần rõ hơn.

## 16. Checklist trước khi phát hành policy ngoài giờ

- [ ] Severity được xác định theo tác động và SLO, không thay đổi chỉ vì ngoài giờ.
- [ ] Có tiêu chí actionability và urgency rõ ràng cho từng loại alert.
- [ ] Page chỉ phát khi cần người xử lý hoặc điều phối trong thời gian ngắn.
- [ ] Ticket có owner, deadline và bằng chứng đủ để ca sau xử lý.
- [ ] Fast-burn và critical user journey luôn có đường page phù hợp.
- [ ] Tự phục hồi chỉ được chờ trong giới hạn đã đo và có điều kiện thất bại rõ.
- [ ] Traffic thấp, no-data và telemetry freshness được xử lý riêng.
- [ ] Lịch trực, primary, secondary và escalation chain đã được xác minh.
- [ ] Quiet hours không mute critical page hoặc làm mất đường fallback.
- [ ] Notification nêu rõ “why now”, tác động, first action và runbook.
- [ ] Handover sang giờ làm việc có owner, trạng thái và deadline.
- [ ] Đo after-hours page rate cùng missed incidents và time to mitigate.
- [ ] Đã chạy tabletop hoặc test end-to-end cho các kịch bản trọng yếu.

## Kết luận

Xử lý cảnh báo ngoài giờ cần dựa trên mức cần hành động ngay, không chỉ dựa vào việc một metric vượt ngưỡng hoặc đồng hồ đã qua giờ làm việc. Hãy đánh giá tác động người dùng, tốc độ suy giảm SLO, thời gian có thể trì hoãn, độ tin cậy của tín hiệu và hành động mà người trực có thể thực hiện. Page các sự cố cần can thiệp ngay; chuyển cảnh báo an toàn để trì hoãn thành ticket có owner và deadline; theo dõi riêng các tín hiệu chưa đủ bằng chứng. Severity không được hạ chỉ vì ngoài giờ, và quiet hours không được chặn page critical. Một policy tốt vừa bảo vệ người dùng đúng lúc vừa giúp đội trực duy trì sự tỉnh táo và khả năng phản ứng lâu dài.
