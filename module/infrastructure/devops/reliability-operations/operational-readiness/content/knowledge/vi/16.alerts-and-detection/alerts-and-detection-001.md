# Xác định tình huống cần đánh thức người trực và tình huống chỉ cần theo dõi

Không phải mọi bất thường trong hệ thống đều cần đánh thức người trực. Một cảnh báo tốt giúp người vận hành biết khi nào dịch vụ đang gây tác động hoặc có nguy cơ sắp gây tác động cần con người can thiệp ngay; một tín hiệu theo dõi tốt giúp nhóm nhận ra xu hướng, điều tra trong giờ làm việc hoặc tạo công việc có kế hoạch. Nếu mọi metric vượt ngưỡng đều gửi page, người trực sẽ nhận quá nhiều thông báo, khó phân biệt sự cố thật và dần mất niềm tin vào hệ thống cảnh báo. Nếu ngưỡng page quá cao hoặc chỉ dựa trên lỗi đã xảy ra, nhóm có thể phát hiện quá muộn.

Mục tiêu của thiết kế alert là chuyển tín hiệu quan sát thành hành động phù hợp với mức độ khẩn cấp. Cần xem xét tác động người dùng, tốc độ suy giảm, phạm vi ảnh hưởng, khả năng tự phục hồi, thời gian còn lại trước khi vượt SLO và việc có hành động cụ thể nào cần người trực thực hiện hay không. Một page phải có lý do đánh thức con người ngay lúc đó; một cảnh báo theo dõi phải có nơi lưu, người sở hữu và thời điểm xem xét phù hợp.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, khả năng phân loại này là một phần của đánh giá readiness cho production. Dịch vụ cần chứng minh alert có owner, ngưỡng có cơ sở, định tuyến đến đúng người, runbook đủ dùng và cơ chế escalation hoạt động. Người đánh giá Operational Readiness Review (ORR) phải thấy được bằng chứng rằng hệ thống sẽ đánh thức người trực khi cần, đồng thời không biến mọi dao động bình thường thành sự cố khẩn cấp.

## Phân biệt tín hiệu, alert, page và công việc theo dõi

Các khái niệm này thường bị dùng lẫn nhau, nhưng mỗi loại phục vụ một mục đích khác nhau.

| Khái niệm | Ý nghĩa | Hành động mong đợi |
|---|---|---|
| Signal / telemetry | Metric, log, trace, event hoặc kết quả kiểm tra phản ánh trạng thái hệ thống | Thu thập, lưu trữ và phân tích |
| Detection rule | Điều kiện hoặc mô hình phát hiện một mẫu bất thường từ tín hiệu | Đánh giá trạng thái, thời lượng và phạm vi |
| Alert | Một sự kiện có ý nghĩa vận hành cần được ghi nhận và xử lý | Tạo incident, ticket, thông báo hoặc page tùy mức độ |
| Page | Thông báo khẩn đến người đang trực vì cần đánh giá hoặc hành động trong thời gian ngắn | Đánh thức người trực, xác nhận và bắt đầu xử lý |
| Ticket / work item | Công việc cần điều tra hoặc khắc phục nhưng không đòi hỏi phản ứng ngay lập tức | Đưa vào backlog, giao owner và deadline |
| Dashboard / watch signal | Tín hiệu dùng để quan sát xu hướng hoặc cung cấp ngữ cảnh | Theo dõi theo lịch hoặc trong quá trình điều tra |
| Notification | Thông báo thông tin, thay đổi hoặc kết quả không nhất thiết cần hành động | Đọc khi phù hợp, không mặc định đánh thức người trực |

Một alert có thể được cấu hình thành page hoặc ticket tùy mức độ. Không phải alert nào cũng phải đánh thức người trực. Một metric vượt ngưỡng có thể chỉ là dữ liệu đầu vào cho rule; chỉ khi điều kiện phản ánh rủi ro đủ cấp bách và có hành động phù hợp mới nên chuyển thành page.

### Câu hỏi quyết định cốt lõi

Trước khi tạo page, hãy trả lời bốn câu hỏi:

1. **Có tác động hoặc nguy cơ tác động đáng kể không?** Người dùng có đang không thực hiện được hành trình quan trọng, dữ liệu có nguy cơ mất/hỏng, hoặc SLO có thể bị vi phạm không?
2. **Có cần hành động ngay không?** Nếu đợi đến giờ làm việc tiếp theo, tác động có tăng đáng kể hoặc cơ hội giảm thiểu có mất đi không?
3. **Có người trực làm được điều gì cụ thể không?** Có bước điều tra, giảm tải, failover, rollback, cô lập hoặc escalation đã xác định không?
4. **Tín hiệu có đủ tin cậy không?** Điều kiện có phản ánh triệu chứng thật, có lọc nhiễu và đủ ngữ cảnh để tránh page do một mẫu đo lỗi không?

Nếu tác động thấp, không cần hành động ngay hoặc không có người nào có thể can thiệp, tín hiệu thường phù hợp với dashboard, ticket hoặc cảnh báo theo dõi. Nếu tác động nghiêm trọng, thời gian phản ứng quan trọng và người trực có hành động khả thi, page là lựa chọn phù hợp.

## Tiêu chí đánh thức người trực

Một page nên được tạo khi sự cố đang xảy ra hoặc có khả năng xảy ra sớm, việc phản ứng trong thời gian ngắn có thể giảm tác động, và người nhận có thể thực hiện hoặc điều phối hành động. Không cần chờ mọi người dùng bị ảnh hưởng; một dấu hiệu sớm có độ tin cậy cao cũng có thể cần page nếu thời gian còn lại để xử lý ngắn.

### Tác động đến người dùng hoặc nghiệp vụ

Những tình huống thường cần page:

- Hành trình nghiệp vụ cốt lõi không thể hoàn tất hoặc tỷ lệ thành công giảm rõ rệt.
- Availability, latency hoặc correctness đang vi phạm SLO với tốc độ tiêu thụ error budget đáng kể.
- Một region, tenant lớn hoặc nhóm người dùng quan trọng bị gián đoạn.
- Dữ liệu có nguy cơ mất, sai lệch, ghi trùng hoặc không thể đối soát.
- Hệ thống không thể xử lý giao dịch, message hoặc tác vụ cần hoàn tất trong thời hạn nghiệp vụ.
- Một dependency thiết yếu bị lỗi khiến dịch vụ không thể phục vụ chức năng chính.
- Có dấu hiệu xâm nhập, lộ credential, truy cập trái phép hoặc hành vi cần phối hợp incident response ngay.

Phạm vi nhỏ không tự động đồng nghĩa với mức độ thấp. Một tenant duy nhất có thể đại diện cho phần lớn doanh thu hoặc một giao dịch có thể có hậu quả nghiêm trọng. Phân loại theo tác động thực tế và nghĩa vụ của dịch vụ, không chỉ theo phần trăm request tổng thể.

### Tốc độ suy giảm và thời gian còn lại

Một chỉ số chưa vi phạm SLO vẫn có thể cần page nếu xu hướng cho thấy giới hạn sẽ bị vượt trước khi nhóm có thể xử lý. Ví dụ, dung lượng đĩa còn 15% nhưng tăng nhanh đến mức sẽ đầy trong vài giờ; queue age đang tăng theo cấp số nhân; chứng thư sắp hết hạn trong khi không có quy trình gia hạn tự động đáng tin cậy.

Ngược lại, CPU cao trong vài phút có thể không cần page nếu autoscaling đã xử lý, request success và latency vẫn ổn định, và không có hành động khẩn cấp nào cần con người. Tốc độ, xu hướng và tác động thường quan trọng hơn một giá trị tức thời.

### Cần con người can thiệp

Page có ý nghĩa khi người trực có thể làm điều gì đó: xác nhận sự cố, kích hoạt runbook, dừng rollout, giảm traffic, chuyển vùng, tăng capacity theo kế hoạch, tắt feature flag, liên hệ nhà cung cấp hoặc gọi incident commander. Nếu hệ thống tự phục hồi và không cần xác nhận, nên ghi nhận sự kiện và theo dõi kết quả; chỉ page nếu quá trình tự phục hồi thất bại hoặc tác động vượt ngưỡng.

Không page chỉ để “cho người trực biết” nếu không có hành động hoặc quyết định cần thiết. Những thông tin như deploy thành công, autoscaler thêm replica hoặc một node đã tự thay thế có thể được gửi qua notification hoặc dashboard.

### Mức độ tin cậy và khả năng phát hiện

Page cần tránh bị kích hoạt bởi một mẫu telemetry lỗi, một lần scrape thất bại hoặc một outlier đơn lẻ không có ý nghĩa. Có thể dùng cửa sổ đánh giá, `for` duration, nhiều tín hiệu độc lập, ngưỡng có hysteresis hoặc đối chiếu với baseline. Tuy nhiên, không đặt thời gian chờ quá dài cho lỗi nghiêm trọng vì sẽ làm chậm phát hiện.

Với các tình huống mất dữ liệu, bảo mật hoặc sai lệch nghiệp vụ, một sự kiện duy nhất có thể đủ nghiêm trọng để page. Khi đó, cần có kiểm soát chất lượng nguồn tín hiệu và đường xác minh khác để giảm false positive.

## Khi nào chỉ cần theo dõi hoặc tạo ticket?

Tín hiệu thường không cần page nếu chưa có tác động đáng kể, có thể chờ đến giờ làm việc, tự phục hồi trong giới hạn an toàn hoặc không có hành động khẩn cấp. Tuy nhiên, “không page” không có nghĩa là bỏ qua. Cần xác định nơi theo dõi, owner và điều kiện nâng mức nếu tình hình thay đổi.

Các tình huống thường phù hợp với watch/ticket:

- CPU, memory hoặc network tăng ngắn hạn nhưng SLI/SLO vẫn ổn định và còn headroom.
- Một replica restart nhưng deployment tự thay thế, số replica healthy vẫn đủ và không có tác động người dùng.
- Tỷ lệ cache miss tăng nhẹ nhưng latency và dependency load chưa có xu hướng xấu.
- Một batch job trễ nhưng vẫn còn trong cửa sổ hoàn tất và không ảnh hưởng downstream.
- Dung lượng tăng đều, còn đủ thời gian xử lý theo kế hoạch capacity.
- Một dependency tùy chọn suy giảm nhưng chức năng chính vẫn hoạt động theo chế độ suy giảm đã thiết kế.
- Một cảnh báo cấu hình hoặc chứng thư còn thời gian xử lý theo quy trình thông thường.
- Một lần retry hoặc timeout đơn lẻ đã tự phục hồi, không tạo xu hướng và không có side effect.
- Kết quả deploy hoặc autoscaling mang tính thông tin, không yêu cầu xác nhận ngoài quy trình chuẩn.

Watch signal cần có ngưỡng nâng cấp. Ví dụ, disk usage ở mức cần chú ý có thể tạo ticket, nhưng nếu dự báo đầy trước thời gian cấp thêm storage thì chuyển thành page. Một batch job trễ có thể chỉ cần ticket khi còn trong SLA, nhưng cần page nếu oldest job age vượt deadline nghiệp vụ.

### Watch không phải là trạng thái vô chủ

Mỗi tín hiệu theo dõi nên có owner, dashboard hoặc ticket queue, lịch review và điều kiện escalation. Nếu một metric liên tục vượt ngưỡng nhưng không ai xem hoặc không có kế hoạch xử lý, nó chỉ tạo nhiễu và có thể che khuất tín hiệu quan trọng hơn.

Nếu một watch alert lặp lại nhiều lần, hãy quyết định một trong ba hướng: sửa nguyên nhân, chuyển thành page khi rủi ro thực sự cấp bách, hoặc bỏ rule nếu nó không dẫn đến hành động và không còn giá trị. Không giữ alert tồn tại chỉ vì “đã cấu hình từ lâu”.

## Ma trận phân loại theo tác động, khẩn cấp và hành động

Có thể đánh giá một tín hiệu theo ba trục: impact, urgency và actionability. Mức tin cậy của tín hiệu là một điều kiện bổ sung để quyết định cách phát thông báo.

| Tình huống | Impact | Urgency | Actionability | Phân loại thường phù hợp |
|---|---|---|---|---|
| API checkout lỗi diện rộng và giao dịch thất bại | Cao | Ngay lập tức | Có: giảm rollout, failover hoặc xử lý dependency | Page |
| Error budget burn tăng nhanh, có nguy cơ hết budget trước khi xử lý trong giờ làm việc | Cao | Cao | Có: điều tra và giảm tác động | Page |
| Database primary không khả dụng, failover tự động chưa hoàn tất | Cao | Ngay lập tức | Có: xác nhận failover và điều phối phục hồi | Page |
| Phát hiện truy cập trái phép hoặc nghi lộ secret | Rất cao | Ngay lập tức | Có: cô lập, thu hồi credential và gọi Security | Page theo security incident policy |
| Disk tăng nhanh, dự báo đầy trong khoảng ngắn | Trung bình đến cao | Cao | Có: dọn dẹp an toàn hoặc tăng dung lượng | Page nếu thời gian còn lại ngắn; nếu không tạo ticket ưu tiên |
| CPU cao ngắn hạn nhưng autoscaling và SLO vẫn ổn | Thấp hiện tại | Thấp | Không cần hành động ngay | Watch/dashboard |
| Một Pod restart nhưng replica thay thế healthy | Thấp | Thấp | Có thể điều tra sau | Watch hoặc ticket nếu lặp lại |
| Batch trễ nhưng còn trong SLA và backlog ổn định | Thấp | Thấp | Có: theo dõi và điều tra theo lịch | Watch/ticket |
| Chứng thư còn thời gian gia hạn theo quy trình chuẩn | Trung bình | Chưa khẩn cấp | Có: tạo việc theo lịch | Ticket |
| Job định kỳ thất bại nhưng có retry và deadline còn xa | Tùy nghiệp vụ | Trung bình | Có: theo dõi retry, xử lý nếu không phục hồi | Watch/ticket; page khi vượt deadline hoặc retry cạn |

Ma trận chỉ là hướng dẫn. Mức độ cuối cùng phải dựa trên tier dịch vụ, hành trình nghiệp vụ, SLO, hợp đồng và quy trình incident của tổ chức. Một cảnh báo có thể đổi phân loại khi tình hình tiến triển: watch ban đầu trở thành page khi tác động lan rộng hoặc thời gian còn lại giảm.

## Sử dụng SLI, SLO và error budget để quyết định page

Cảnh báo dựa trên SLO thường phản ánh trực tiếp chất lượng mà người dùng nhận được. Thay vì page khi CPU vượt một ngưỡng cố định, nhóm có thể page khi tỷ lệ request không đạt SLI tăng đủ nhanh để tiêu thụ error budget ở mức nguy hiểm.

### SLI và SLO

SLI là chỉ số đo một khía cạnh của trải nghiệm, ví dụ availability, latency, correctness hoặc freshness. SLO là mục tiêu cho SLI trong một cửa sổ thời gian. Error budget là phần lỗi hoặc thời gian gián đoạn có thể chấp nhận theo SLO.

Ví dụ, nếu SLO availability là 99,9% trong cửa sổ 30 ngày, error budget tương ứng là 0,1% số sự kiện đủ điều kiện hoặc khoảng 43,2 phút trong 30 ngày nếu SLI được định nghĩa theo thời gian. Cách tính thực tế phụ thuộc SLI là request-based hay time-based, loại traffic được tính và quy tắc loại trừ.

### Error budget burn rate

Burn rate cho biết tốc độ tiêu thụ error budget so với tốc độ tương ứng nếu dùng đều trong cửa sổ SLO. Burn rate cao nghĩa là hệ thống đang tiêu budget nhanh hơn bình thường và có thể hết budget trước khi kỳ đo kết thúc.

Một cách diễn giải đơn giản:

\[
BurnRate = \frac{ObservedErrorRate}{AllowedErrorRate}
\]

Nếu SLO cho phép error rate 0,1% và error rate quan sát là 1,44%, burn rate là 14,4 lần. Nếu duy trì tốc độ đó, error budget 30 ngày có thể bị tiêu thụ trong khoảng 50 giờ. Đây là phép tính minh họa; hệ thống thực tế cần tính theo đúng SLI, traffic đủ điều kiện và cửa sổ đánh giá.

### Multi-window, multi-burn-rate alerting

Một cửa sổ dài giúp phát hiện xu hướng đủ bền vững; một cửa sổ ngắn giúp xác nhận sự cố vẫn đang xảy ra. Kết hợp hai cửa sổ giúp giảm page do một spike ngắn trong khi vẫn phát hiện burn nhanh.

Một mô hình tham khảo thường dùng các cặp cửa sổ như 1 giờ với 5 phút cho burn nhanh, 6 giờ với 30 phút cho burn trung bình, và 3 ngày với 6 giờ cho burn kéo dài. Các hệ số burn rate và điều kiện AND giữa cửa sổ phải được hiệu chỉnh theo SLO, lưu lượng, thời gian phản ứng và mức độ quan trọng. Không sao chép nguyên ngưỡng mẫu cho mọi dịch vụ.

Nguyên tắc thiết kế:

- Page khi cửa sổ dài cho thấy mức tiêu thụ budget đáng kể và cửa sổ ngắn xác nhận tình trạng vẫn đang tiếp diễn.
- Dùng ticket hoặc review khi budget bị tiêu thụ chậm, có xu hướng nhưng chưa cần hành động ngoài giờ.
- Tách SLO theo hành trình hoặc nhóm người dùng quan trọng nếu một chỉ số tổng có thể che giấu tác động cục bộ.
- Không page theo burn rate khi traffic quá thấp để SLI có ý nghĩa; kết hợp synthetic check hoặc tín hiệu khác.
- Định nghĩa cách xử lý khi telemetry bị thiếu, scrape ngừng hoặc dữ liệu SLI không đáng tin.

### Không dùng CPU hoặc memory thay cho trải nghiệm người dùng

CPU, memory, disk, connection pool và queue depth là tín hiệu saturation hoặc nguyên nhân tiềm năng. Chúng hữu ích để cảnh báo sớm, nhưng không tự chứng minh người dùng đang gặp lỗi. Một CPU cao có thể là hoạt động bình thường; một CPU thấp có thể đi cùng deadlock hoặc dependency timeout.

Ưu tiên page dựa trên triệu chứng người dùng hoặc SLO. Dùng saturation alert để page khi nó cho thấy nguy cơ sắp ảnh hưởng SLO và có hành động cụ thể cần thực hiện, ví dụ dung lượng sắp đầy, pool cạn hoặc queue age sẽ vượt deadline. Nếu chưa có nguy cơ khẩn cấp, chuyển thành watch/ticket.

## Thiết kế ngưỡng và điều kiện kích hoạt

Ngưỡng alert cần dựa trên baseline, SLO, capacity, thời gian tự phục hồi và hành động của người trực. Không chọn một giá trị chỉ vì dashboard hiện tại đang dùng nó.

### Static threshold

Ngưỡng cố định phù hợp khi có giới hạn rõ ràng, chẳng hạn dung lượng storage, số connection tối đa, certificate expiry hoặc queue age theo SLA. Cần chọn ngưỡng cảnh báo trước giới hạn cuối cùng đủ lâu để người trực xử lý.

Ví dụ, nếu storage cần nhiều giờ để mở rộng, alert không nên chỉ kích hoạt khi filesystem đã gần đầy. Hãy dự báo thời gian đến khi đầy dựa trên tốc độ tăng, đồng thời có ngưỡng dự phòng cho biến động. Với connection pool, page khi số connection đang dùng cao kéo dài và request bắt đầu chờ hoặc timeout, không nhất thiết page ngay khi utilization chạm một tỷ lệ cố định.

### Rate, ratio và percentile

Đối với request error, dùng tỷ lệ hoặc số lượng trong cửa sổ phù hợp. Một lỗi tuyệt đối có thể là bình thường ở traffic lớn, nhưng một lỗi trong traffic rất nhỏ có thể làm tỷ lệ tăng mạnh. Kết hợp số lượng mẫu tối thiểu, tỷ lệ lỗi và SLI/SLO để tránh page do mẫu quá ít.

Latency nên dùng percentile như p95/p99 cùng với throughput và tỷ lệ request đủ điều kiện. Trung bình có thể che giấu tail latency. Tuy nhiên, percentile ở traffic thấp có thể không ổn định; cần đủ mẫu hoặc synthetic probe.

### Hysteresis và thời gian duy trì

Nếu rule bật/tắt liên tục quanh một ngưỡng, người trực nhận nhiều page trùng lặp. Hysteresis dùng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau; `for` duration yêu cầu điều kiện tồn tại liên tục trong một khoảng trước khi firing. Chọn khoảng thời gian theo mức độ nghiêm trọng:

- Lỗi nghiêm trọng, mất dữ liệu hoặc bảo mật có thể cần kích hoạt ngay.
- Lỗi availability có thể dùng cửa sổ ngắn đủ xác nhận nhiều mẫu.
- Saturation có thể cần duy trì trong một khoảng để loại bỏ spike bình thường.
- Xu hướng capacity có thể được tính từ tốc độ tăng và thời gian còn lại thay vì một ngưỡng tức thời.

Khi điều kiện phục hồi, có thể cần giữ trạng thái resolved ổn định trong một khoảng trước khi gửi thông báo đóng. Tránh tạo page mới cho mỗi lần metric dao động quanh ngưỡng.

### Anomaly detection

Phát hiện bất thường có thể so sánh tín hiệu với baseline theo giờ, ngày trong tuần hoặc mùa vụ. Cách này hữu ích với workload có chu kỳ, nhưng cần tránh học nhầm sự cố kéo dài thành trạng thái bình thường. Anomaly alert nên có độ tin cậy, ngưỡng tác động và điều kiện hành động rõ ràng. Nếu không, dùng nó như watch signal hoặc đầu vào cho rule dựa trên SLO.

## Severity, routing và escalation

Severity mô tả mức độ tác động và mức ưu tiên phản ứng; priority có thể mô tả thứ tự xử lý trong backlog. Cần định nghĩa rõ trong quy trình tổ chức để người nhận hiểu cùng một ý nghĩa.

Một phân loại tham khảo:

| Mức | Mô tả | Kênh thường dùng | Kỳ vọng phản ứng |
|---|---|---|---|
| SEV-1 / Critical | Dịch vụ cốt lõi gián đoạn diện rộng, mất dữ liệu hoặc rủi ro bảo mật nghiêm trọng | Page ngay, gọi incident commander và các owner cần thiết | Phản ứng tức thì theo incident process |
| SEV-2 / High | Chức năng quan trọng suy giảm đáng kể, SLO burn nhanh hoặc có nguy cơ lan rộng | Page người trực service và escalation theo policy | Xác nhận nhanh, điều tra và giảm tác động |
| SEV-3 / Moderate | Tác động giới hạn, có workaround hoặc chưa cần hành động ngoài giờ | Ticket/notification; page nếu có deadline hoặc điều kiện tăng mức | Xử lý theo ca hoặc giờ làm việc |
| SEV-4 / Low | Bất thường nhỏ, thông tin hoặc cải thiện vận hành | Dashboard/backlog | Theo dõi và xử lý theo kế hoạch |

Tên mức và thời gian phản ứng là ví dụ. Tổ chức cần dùng taxonomy hiện có và xác định tiêu chí theo tier dịch vụ. Không tự động gán severity chỉ từ tên alert; cùng một lỗi có thể có mức độ khác nhau tùy phạm vi và hành trình bị ảnh hưởng.

### Định tuyến đến đúng owner

Alert nên mang metadata đủ để định tuyến: service, team owner, environment, region, severity, component và runbook link. Người nhận đầu tiên phải biết mình có trách nhiệm xác nhận, xử lý hay chuyển tiếp. Nếu alert không có owner hoặc route không còn hoạt động, đó là lỗi readiness.

Định tuyến nên có:

- Primary on-call cho dịch vụ hoặc domain.
- Secondary/backup on-call khi primary không phản hồi.
- Escalation đến service owner hoặc incident commander theo mức độ.
- Security, database, network, cloud hoặc vendor contact khi dependency thuộc phạm vi họ.
- Cơ chế fallback khi lịch trực, paging provider hoặc tích hợp notification bị lỗi.

Không gửi mọi alert đến một nhóm chung nếu nhóm đó không có quyền hoặc kiến thức để xử lý. Alert liên quan đến dependency nên định tuyến theo owner thực tế và giữ service owner trong vòng thông tin khi tác động người dùng của dịch vụ bị ảnh hưởng.

### Acknowledgement và escalation timer

Page cần có trạng thái được gửi, delivered, acknowledged, assigned và resolved. Acknowledgement có nghĩa người trực đã nhận trách nhiệm điều tra; nó không đồng nghĩa sự cố đã được xử lý. Nếu không có acknowledgement trong khoảng thời gian theo policy, hệ thống cần escalation sang người dự phòng hoặc incident commander.

Escalation phải được kiểm thử. Một cấu hình có ba cấp nhưng số điện thoại sai hoặc lịch trực trống vẫn là một quy trình không hoạt động. Kiểm tra cả ngày nghỉ, múi giờ, thay đổi ca trực và trường hợp người trực không thể truy cập paging application.

## Correlation, deduplication, grouping và inhibition

Một sự cố có thể kích hoạt hàng trăm alert cùng lúc. Nếu mỗi alert tạo một page riêng, người trực sẽ bị quá tải và khó thấy nguyên nhân gốc. Cần nhóm các tín hiệu có cùng service, dependency, incident hoặc failure domain.

- **Deduplication:** gộp các alert trùng cùng fingerprint trong một khoảng thời gian.
- **Grouping:** nhóm nhiều alert liên quan thành một notification hoặc incident có ngữ cảnh.
- **Inhibition:** tạm suppress alert phụ khi một alert nguyên nhân hoặc cấp cao hơn đã firing.
- **Silence/maintenance window:** tạm ngừng thông báo cho phạm vi đã xác định trong một khoảng có chủ sở hữu và thời hạn.
- **Correlation:** liên kết alert với deploy, thay đổi cấu hình, dependency event, region hoặc trace.

Ví dụ, khi một region mất kết nối database, có thể xuất hiện alert API 5xx, connection pool exhausted, queue backlog và worker lag. Alert gốc ở database/region có thể là page chính; các alert phụ nên được nhóm hoặc inhibit nếu chúng chỉ là hậu quả đã biết. Tuy nhiên, không suppress tín hiệu độc lập có thể chỉ ra một tác động khác hoặc mức độ nghiêm trọng lớn hơn.

Silence không được dùng để che giấu một alert chưa xử lý. Mỗi silence cần có lý do, người tạo, phạm vi, thời hạn tự hết và cách theo dõi trong thời gian bị suppress. Maintenance window phải được công bố và không nên suppress alert bảo mật hoặc data integrity nếu policy yêu cầu tiếp tục phát hiện.

## Ví dụ phân loại theo tình huống

### API trả lỗi 5xx tăng

Nếu tỷ lệ lỗi tăng trên hành trình quan trọng, có đủ request mẫu và SLO burn nhanh, page service on-call. Kèm endpoint, region, release version, error class, request rate, link dashboard và runbook. Nếu chỉ có một spike ngắn đã tự hết và không ảnh hưởng SLO, ghi nhận watch event hoặc notification.

### CPU cao nhưng người dùng chưa bị ảnh hưởng

Nếu CPU tăng trong vài phút, autoscaling đã thêm replica và latency/error vẫn trong SLO, theo dõi. Nếu CPU duy trì cao, headroom cạn, queue tăng hoặc dự báo sẽ vi phạm SLO trước khi scale hoàn tất, chuyển thành page vì cần người trực kiểm tra capacity hoặc giảm tải.

### Queue backlog tăng

Không chỉ page theo queue depth. Đánh giá oldest message age, tốc độ đến/được xử lý, deadline nghiệp vụ và khả năng backlog tự giảm. Nếu queue tăng nhưng consumer vẫn bắt kịp trong SLA, watch. Nếu oldest message age sắp vượt deadline hoặc backlog tiếp tục tăng đến mức không thể phục hồi, page owner của pipeline.

### Chứng thư sắp hết hạn

Một chứng thư còn đủ thời gian để quy trình gia hạn chuẩn xử lý thường tạo ticket có deadline. Nếu gia hạn tự động thất bại và thời gian còn lại ngắn hơn thời gian xử lý/escalation, page. Với chứng thư đã hết hạn gây lỗi TLS, page theo tác động người dùng.

### Một replica restart

Một lần restart có thể là sự kiện thông tin nếu replica được thay thế và capacity vẫn đủ. Restart loop, nhiều replica đồng thời restart hoặc restart làm mất quorum/availability cần page. Phân biệt event đơn lẻ với xu hướng và blast radius.

### Job định kỳ thất bại

Nếu job tự retry và vẫn còn trước deadline nghiệp vụ, watch/ticket. Nếu job là bước bắt buộc cho thanh toán, đối soát hoặc gửi dữ liệu theo thời hạn và retry đã cạn hoặc deadline sắp bị lỡ, page owner và các bên phụ thuộc.

### Security detection

Một cảnh báo bảo mật có độ tin cậy cao về credential bị lộ, privilege escalation hoặc truy cập trái phép thường cần page theo security incident policy, ngay cả khi SLI availability vẫn bình thường. Alert phải định tuyến đến Security/on-call phù hợp, kèm bằng chứng an toàn và quy trình cô lập/thu hồi. Không đưa secret hoặc dữ liệu nhạy cảm vào nội dung page.

## Thiết kế nội dung alert để người trực hành động được

Một page nên trả lời ngay: điều gì xảy ra, dịch vụ nào bị ảnh hưởng, tại sao cần hành động ngay và người trực nên bắt đầu ở đâu.

Nội dung tối thiểu nên có:

- **Tên ngắn và triệu chứng:** mô tả điều đang hỏng, không chỉ tên metric.
- **Severity và urgency:** mức độ, thời điểm phát hiện và lý do cần page.
- **Service/owner/environment:** dịch vụ, nhóm chịu trách nhiệm, production/staging và region.
- **Impact:** endpoint, tenant, user journey hoặc dữ liệu bị ảnh hưởng nếu xác định được.
- **Evidence:** metric hiện tại, baseline, cửa sổ đánh giá, SLO burn rate hoặc số mẫu.
- **Recent changes:** release/config change gần đây nếu có dữ liệu tương quan.
- **Runbook:** liên kết đến hướng dẫn điều tra và giảm tác động.
- **Dashboard/trace/log:** liên kết đến nguồn bằng chứng với bộ lọc phù hợp.
- **Escalation:** nhóm hoặc vai trò cần liên hệ nếu bước đầu không hiệu quả.

Tránh tên alert chung như `High CPU` nếu không nói service và tác động. Tên tốt hơn có thể là `orders-api: checkout latency SLO burn is critical`. Nội dung không nên nhồi toàn bộ log; hãy cung cấp liên kết đến nơi có thể điều tra an toàn.

### Một alert nên dẫn đến một hành động rõ

Runbook cần nói cách xác minh triệu chứng, kiểm tra phạm vi, hành động an toàn đầu tiên, điều kiện dừng, cách escalation và tiêu chí phục hồi. Nếu không có hành động phù hợp, xem xét chuyển alert thành watch hoặc ticket. Nếu alert chỉ yêu cầu “kiểm tra hệ thống”, nó chưa đủ cụ thể để đánh thức người trực.

## Ví dụ rule và routing

Ví dụ Prometheus dưới đây minh họa một rule page dựa trên tỷ lệ lỗi cao duy trì trong một khoảng. Ngưỡng `0.05` và thời gian `5m` chỉ là giá trị giả định; phải thay bằng điều kiện theo SLO, baseline và lưu lượng của dịch vụ.

```yaml
groups:
  - name: service-symptoms
    rules:
      - alert: OrdersApiHighErrorRatio
        expr: |
          (
            sum(rate(http_requests_total{service="orders-api",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="orders-api"}[5m]))
          ) > 0.05
          and
          sum(rate(http_requests_total{service="orders-api"}[5m])) > 1
        for: 5m
        labels:
          severity: page
          service: orders-api
          team: commerce-platform
        annotations:
          summary: "Orders API error ratio is elevated"
          description: "5xx ratio has remained above the configured threshold. Check the service SLO dashboard and current release."
          runbook_url: "https://runbooks.example.invalid/orders-api/high-error-ratio"
```

Rule mẫu này có giới hạn: phép chia cần xử lý trường hợp denominator bằng 0, metric label phải phù hợp instrumentation và tỷ lệ 5xx không đại diện cho mọi lỗi nghiệp vụ. Trong production, nên dùng recording rule, SLI đã chuẩn hóa, điều kiện mẫu tối thiểu và burn-rate alert nếu có SLO. URL `.invalid` chỉ là placeholder, không phải runbook thật.

Một ví dụ routing khái niệm:

```yaml
route:
  receiver: platform-watch
  routes:
    - matchers:
        - severity="page"
        - team="commerce-platform"
      receiver: commerce-platform-oncall
      continue: false
    - matchers:
        - severity="ticket"
      receiver: operations-backlog
receivers:
  - name: commerce-platform-oncall
  - name: operations-backlog
```

Đây là cấu trúc minh họa, không phải cấu hình hoàn chỉnh cho Alertmanager hoặc một paging provider cụ thể. Hệ thống thật cần khai báo endpoint, receiver, grouping, repeat interval, escalation và chính sách bảo vệ thông tin. Kiểm thử route end-to-end để xác nhận page đến đúng người trực.

## Kiểm thử alert trước khi đưa production

Alert phải được kiểm thử như một phần của dịch vụ, không chỉ được merge vào repository. Kiểm thử cần xác nhận rule firing đúng, không firing trong trường hợp bình thường, routing đúng, page có thể được acknowledge và runbook hữu ích.

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Lỗi người dùng thật | Tạo lỗi có kiểm soát trong môi trường test hoặc dùng synthetic scenario | SLI rule phát hiện trong cửa sổ mục tiêu và page đúng owner nếu đạt tiêu chí |
| Spike ngắn | Tạo một đợt lỗi ngắn dưới thời gian xác nhận | Rule không tạo page nhiễu nếu chưa đủ điều kiện |
| Sự cố kéo dài | Duy trì lỗi vượt ngưỡng trong môi trường test | Alert firing và escalation theo policy |
| Traffic thấp | Giảm traffic hoặc không có request | Không chia cho zero hoặc page sai do tỷ lệ không đủ mẫu; có kiểm tra no-data riêng |
| Telemetry mất | Dừng scrape/exporter hoặc làm gián đoạn pipeline | Phát hiện monitoring gap theo mức độ quan trọng; không nhầm “không có dữ liệu” với “không có lỗi” |
| Nhiều alert cùng nguyên nhân | Mô phỏng dependency failure | Group/dedup/inhibit hoạt động, vẫn giữ alert gốc và tín hiệu độc lập |
| Routing | Gửi test alert theo từng severity/team | Đến đúng primary on-call, backup và escalation target |
| Không acknowledge | Để test page không được xác nhận trong môi trường diễn tập | Escalation timer chuyển đến người dự phòng đúng hạn |
| Maintenance/silence | Tạo silence có thời hạn và phạm vi hẹp | Chỉ alert được phép bị suppress; silence tự hết và có audit |
| Runbook | Người trực không phải tác giả thực hiện theo alert | Tìm được dashboard, xác định triệu chứng và thực hiện bước an toàn |
| Resolve | Khôi phục điều kiện sau khi alert firing | Alert chuyển resolved đúng cách, không lặp page liên tục |
| Security alert | Dùng test event theo quy trình Security | Page đến đúng security responder, nội dung không lộ dữ liệu nhạy cảm |

Không thử gửi page thật ngoài lịch diễn tập nếu chưa thông báo người trực. Có thể dùng test receiver hoặc test schedule để tránh làm gián đoạn ca trực. Sau test, thu hồi silence/test route và xác nhận cấu hình production trở lại đúng trạng thái.

## Đo chất lượng hệ thống cảnh báo

Một hệ thống cảnh báo tốt cần được đo và cải tiến. Chỉ đếm số alert không cho biết chúng có hữu ích hay không.

Các chỉ số có thể theo dõi:

- Số page theo service, severity, ca trực và thời gian.
- Tỷ lệ page có hành động thực tế (actionable page rate).
- Tỷ lệ false positive và page lặp lại cùng nguyên nhân.
- Số page không có owner hoặc runbook hợp lệ.
- Thời gian từ tín hiệu đến page (detection latency).
- Thời gian acknowledge và escalation.
- Tỷ lệ page được xử lý bởi primary so với backup/escalation.
- Số sự cố người dùng phát hiện trước monitoring (missed detection).
- Số alert watch/ticket quá hạn hoặc không được xem xét.
- Tỷ lệ rule có test và review gần đây.
- Mức độ bao phủ SLO và hành trình nghiệp vụ quan trọng.

MTTA (Mean Time to Acknowledge) đo thời gian đến khi người trực xác nhận; MTTD (Mean Time to Detect) đo thời gian đến khi hệ thống hoặc nhóm phát hiện; MTTR có nhiều cách định nghĩa nên tổ chức cần thống nhất điểm bắt đầu và kết thúc. Không dùng MTTA thấp làm bằng chứng duy nhất rằng incident response tốt: acknowledge nhanh nhưng không có hành động giảm tác động vẫn không giải quyết sự cố.

### Alert fatigue và cải tiến

Nếu người trực thường xuyên bỏ qua, mute hoặc acknowledge hàng loạt alert mà không điều tra, đó là dấu hiệu chất lượng cảnh báo kém hoặc khối lượng trực không bền vững. Review định kỳ để:

- Gộp alert trùng và sửa rule gây false positive.
- Chuyển tín hiệu không khẩn cấp từ page sang ticket/watch.
- Bổ sung page cho các sự cố người dùng phát hiện trước monitoring.
- Sửa ngưỡng dựa trên SLO, baseline và kết quả diễn tập.
- Xóa rule không còn owner hoặc không còn hành động.
- Cập nhật runbook, dashboard và escalation contact.
- Đánh giá khối lượng page theo ca và điều chỉnh phân công trực.

Không giảm page chỉ để làm số liệu đẹp. Nếu có quá nhiều page, cần tìm nguyên nhân gốc: metric sai, rule thiếu ngữ cảnh, dependency tạo cascade, thiếu tự động hóa hoặc dịch vụ thực sự không ổn định.

## Runbook cho page và quy trình escalation

Một page nên dẫn đến runbook tương ứng. Runbook không cần lặp lại toàn bộ kiến trúc; nó cần giúp người trực xác định triệu chứng, phạm vi, bước an toàn và người cần gọi.

Runbook cho một alert nên có:

1. Điều kiện kích hoạt và ý nghĩa của alert.
2. Service owner, primary/secondary on-call và escalation contact.
3. Dashboard, log, trace và truy vấn đã được kiểm tra quyền truy cập.
4. Các bước xác nhận tác động người dùng và phạm vi region/tenant.
5. Các thay đổi gần đây cần kiểm tra: release, config, migration, dependency.
6. Hành động giảm tác động đã được phê duyệt, ví dụ pause rollout, giảm traffic hoặc bật chế độ suy giảm.
7. Điều kiện không được thực hiện và cách dừng an toàn.
8. Tiêu chí phục hồi và thời gian quan sát sau hành động.
9. Cách escalation đến incident commander, Security, database, network hoặc vendor.
10. Cách ghi timeline, quyết định và bằng chứng.

Escalation policy cần quy định khi nào gọi backup, khi nào chuyển incident commander và khi nào mở incident cấp cao hơn. Người trực không nên phải tự tìm số liên hệ hoặc tự đoán ai có quyền quyết định giữa sự cố.

## Tích hợp vào Operational Readiness Review

ORR cần kiểm tra rằng các tín hiệu quan trọng đã được phân loại đúng, route hoạt động và người trực có thể xử lý. Người đánh giá nên hỏi:

1. Những hành trình và SLI nào phải đánh thức người trực khi suy giảm?
2. Điều kiện page dựa trên impact, urgency và actionability hay chỉ dựa trên ngưỡng hạ tầng?
3. Những tín hiệu nào chỉ cần watch/ticket và có owner/lịch review không?
4. Alert có severity, service owner, team route và runbook link không?
5. SLO/error budget burn có được dùng để phát hiện suy giảm đủ nhanh không?
6. Có phân biệt thiếu telemetry với trạng thái không có lỗi không?
7. Deduplication, grouping, inhibition và maintenance silence có giới hạn/audit không?
8. Primary, secondary và escalation contact có được kiểm tra theo lịch trực thực tế không?
9. Người trực có quyền truy cập dashboard, log, trace, runbook và thao tác giảm tác động không?
10. Alert rule, route, acknowledgement và escalation đã được diễn tập end-to-end chưa?
11. Có metric về false positive, actionable rate, missed detection và alert fatigue không?
12. Ai review alert định kỳ và xử lý alert không còn owner hoặc không còn hữu ích?

Bằng chứng có thể gồm alert inventory, SLO alert rules, routing configuration, lịch trực, test page record, acknowledgement/escalation exercise, runbook, dashboard và kết quả review alert. Bằng chứng cần gắn với release, service, môi trường và thời điểm kiểm tra.

Nếu alert không có owner, không đến được người trực hoặc không có cách hành động khi page, đó là khoảng trống readiness. Nếu một tín hiệu chỉ mang tính xu hướng nhưng đang page ngoài giờ, cần điều chỉnh severity hoặc chuyển thành ticket có deadline. Không đánh dấu đạt chỉ vì dashboard có nhiều biểu đồ hoặc alert rule đã tồn tại.

## Checklist xác định page hay watch

- [ ] Mỗi page phản ánh tác động người dùng, rủi ro nghiêm trọng hoặc SLO burn cần phản ứng nhanh.
- [ ] Page có hành động cụ thể mà người trực có thể thực hiện hoặc điều phối.
- [ ] Tín hiệu có đủ độ tin cậy, cửa sổ và số mẫu; lỗi nghiêm trọng không bị trì hoãn quá lâu.
- [ ] Watch/ticket có owner, dashboard/backlog, lịch review và điều kiện nâng mức.
- [ ] SLI/SLO và error budget được dùng để đánh giá tác động dịch vụ.
- [ ] Saturation alert được gắn với nguy cơ và thời gian còn lại trước khi ảnh hưởng SLO.
- [ ] Alert có severity, service, environment, owner, impact và runbook link.
- [ ] Routing đến primary/secondary on-call và escalation target đã được kiểm thử.
- [ ] Dedup/group/inhibit giảm page trùng mà không che tín hiệu độc lập.
- [ ] Silence có lý do, owner, phạm vi, thời hạn và audit; không suppress kiểm soát bắt buộc.
- [ ] No-data/monitoring failure được xử lý rõ ràng.
- [ ] Có kiểm thử firing, resolve, routing, acknowledgement, escalation và runbook.
- [ ] Có chỉ số false positive, actionable page rate, detection latency và missed detection.
- [ ] Có owner review alert và loại bỏ rule không còn giá trị.
- [ ] Bằng chứng ORR thể hiện người trực có thể nhận, hiểu và hành động với page.

Mục không áp dụng cần ghi lý do. Mục đạt phải có bằng chứng kiểm thử hoặc cấu hình thực tế. Một watch alert không có owner cũng là vấn đề vận hành; một page không có hành động là dấu hiệu thiết kế chưa hoàn chỉnh.

## Những sai lầm thường gặp

- **Page mọi metric vượt ngưỡng:** tạo alert fatigue và làm mất ưu tiên. Chỉ page khi tác động, urgency và hành động phù hợp.
- **Chỉ page khi đã có lỗi diện rộng:** có thể phát hiện quá muộn. Dùng burn rate, trend và thời gian còn lại để nhận biết nguy cơ sớm.
- **Dùng CPU/memory thay cho SLI:** tài nguyên cao không nhất thiết đồng nghĩa người dùng bị ảnh hưởng. Kết hợp triệu chứng, saturation và SLO.
- **Không phân biệt watch với page:** mọi tín hiệu đều đi cùng một route. Tạo mức severity và kênh phù hợp.
- **Watch không có owner:** cảnh báo theo dõi tồn tại nhưng không ai xem. Giao owner, deadline và điều kiện escalation.
- **Ngưỡng không có cửa sổ hoặc hysteresis:** alert bật/tắt liên tục. Dùng thời gian duy trì và ngưỡng phục hồi hợp lý.
- **Không xử lý traffic thấp hoặc no-data:** tỷ lệ lỗi có thể sai khi mẫu nhỏ, còn mất telemetry có thể bị hiểu là không có lỗi. Tách điều kiện dữ liệu không đủ.
- **Page không có runbook:** người trực phải tự tìm cách xử lý khi sự cố xảy ra. Gắn hướng dẫn và dashboard cụ thể.
- **Routing sai hoặc lịch trực trống:** alert firing nhưng không ai nhận. Kiểm thử end-to-end và backup escalation.
- **Suppress quá rộng:** silence che cả lỗi độc lập hoặc kéo dài vô hạn. Giới hạn phạm vi, thời hạn và audit.
- **Chỉ đo MTTA:** acknowledge nhanh không chứng minh tác động được giảm. Theo dõi cả hành động, phục hồi và SLO.
- **Không review alert cũ:** service thay đổi nhưng rule và owner không đổi. Đánh giá định kỳ và sau incident.
- **Coi không có alert là hệ thống khỏe:** monitoring pipeline có thể đang hỏng. Theo dõi chính hệ thống phát hiện và đường gửi page.

Một hệ thống cảnh báo sẵn sàng vận hành phân biệt rõ việc cần đánh thức người trực với việc chỉ cần theo dõi, dựa trên tác động, thời gian phản ứng, khả năng hành động và độ tin cậy của tín hiệu. Khi page được định tuyến đúng, có runbook và được kiểm thử; còn watch signal có owner và lịch xem xét, nhóm có thể phản ứng nhanh với sự cố thực sự mà không làm người trực kiệt sức vì nhiễu.
