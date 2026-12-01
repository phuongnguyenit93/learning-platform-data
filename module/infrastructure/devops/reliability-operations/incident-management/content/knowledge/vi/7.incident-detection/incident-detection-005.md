# Liên hệ cảnh báo với SLO và tốc độ tiêu hao ngân sách lỗi

> **Chương:** Phát hiện sự cố  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Dùng chỉ số chất lượng dịch vụ nhìn từ phía người dùng để quyết định **khi nào cần cảnh báo, đánh thức người trực, mở incident, giảm thiểu và xác nhận khôi phục**, thay vì chỉ phản ứng với các ngưỡng CPU, bộ nhớ hoặc số lỗi tức thời.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **SLI**, **SLO**, **SLA** và **error budget**, liên hệ được mỗi khái niệm với các hành trình người dùng quan trọng.
2. Tính **tỷ lệ lỗi**, **ngân sách lỗi còn lại**, **burn rate** và mức tiêu hao ngân sách trong một khoảng thời gian từ dữ liệu minh họa.
3. Giải thích vì sao chỉ cảnh báo `error_rate > một_ngưỡng` hoặc `CPU > 90%` dễ tạo nhiễu hay bỏ sót sự cố; lựa chọn chiến lược **multi-window, multi-burn-rate** (MWMBR) phù hợp.
4. Thiết kế truy vấn PromQL và điều kiện cảnh báo nhiều cửa sổ, kèm kiểm tra mẫu số, lưu lượng thấp, telemetry thiếu và phạm vi người dùng.
5. Phân biệt đường **page khẩn**, **ticket/cảnh báo điều tra**, **theo dõi xu hướng**, rồi kết nối với quy trình phân cấp incident, Incident Command, truyền thông, khôi phục và postmortem.
6. Đề xuất hành động cải tiến SLO, cảnh báo và runbook khi tín hiệu phát hiện quá muộn, báo động quá nhiều hoặc không phản ánh tác động thực.

## 2. Vì sao ngưỡng cảnh báo hạ tầng chưa đủ?

Giả sử dịch vụ thanh toán có CPU 36%, bộ nhớ còn dư, tất cả pod đều `Ready` và API liên tục trả HTTP 202. Tuy nhiên, 2% thao tác checkout không được xác nhận trong 2 phút vì callback bị kẹt. Từ góc nhìn hạ tầng, hệ thống có thể trông khỏe; với người dùng, thao tác thanh toán quan trọng đang thất bại.

Ở chiều ngược lại, CPU 92% trong vài phút có thể là tải theo lô đã được thiết kế, không gây tăng độ trễ hoặc lỗi người dùng. Nếu mọi lần CPU tăng đều đánh thức on-call, nhân sự mất dần niềm tin vào hệ thống cảnh báo.

Để phân biệt **sự cố đang gây tác động** với **nguy cơ cần theo dõi**, ta cần một mục tiêu chất lượng có thể đo lường:

- **Tín hiệu triệu chứng:** người dùng có hoàn thành tác vụ đúng, nhanh và đầy đủ không?
- **Tín hiệu rủi ro:** tốc độ chất lượng suy giảm có khả năng tiêu hao mức sai lệch cho phép nhanh đến đâu?
- **Tín hiệu nguyên nhân:** hạ tầng, dependency, cấu hình hay thay đổi nào có thể giải thích triệu chứng?

SLO và burn rate chủ yếu giải quyết **hai câu hỏi đầu**. Metrics hạ tầng, logs và distributed traces hỗ trợ điều tra nguyên nhân. Các tín hiệu dự báo cạn dung lượng hoặc rủi ro an toàn vẫn cần tuyến cảnh báo riêng ngay cả trước khi SLO bị vi phạm.

## 3. SLI, SLO, SLA và error budget

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **SLI — Service Level Indicator** | Chất lượng thực tế đo bằng gì? | Tỷ lệ checkout hợp lệ hoàn tất đúng trong 2 phút |
| **SLO — Service Level Objective** | Chúng ta đặt mục tiêu đạt chất lượng bao nhiêu, trong khoảng nào? | Ít nhất 99,9% checkout hợp lệ đạt yêu cầu trong cửa sổ cuộn 30 ngày |
| **SLA — Service Level Agreement** | Cam kết chính thức với khách hàng/đối tác và hậu quả khi không đạt là gì? | Điều khoản hợp đồng về khả dụng, hỗ trợ hoặc tín dụng dịch vụ |
| **Error budget** | Có thể chấp nhận bao nhiêu thao tác không đạt SLO trong cửa sổ? | Với SLO 99,9%, tối đa 0,1% thao tác hợp lệ được phép không đạt |
| **Burn rate** | Ngân sách lỗi đang bị tiêu hao nhanh gấp bao nhiêu lần mức cho phép trung bình? | Với SLO 99,9%, tỷ lệ lỗi 1,5% tương đương burn rate 15× |

**Không đồng nhất SLO với SLA.** SLO là mục tiêu điều hành và đo độ tin cậy; SLA là cam kết theo hợp đồng/chính sách dịch vụ cụ thể. Một SLO nội bộ có thể nghiêm ngặt hơn SLA để phát hiện suy giảm trước khi vi phạm cam kết, nhưng không được suy diễn nghĩa vụ hợp đồng từ một con số SLO nội bộ.

### 3.1. Công thức với SLI dạng tỷ lệ thành công

Với mỗi thao tác hợp lệ được phân loại rõ ràng là `good` hoặc `bad`:

\[
\mathrm{SLI}=\frac{\mathrm{good}}{\mathrm{good}+\mathrm{bad}}
\]

\[
\mathrm{error\ rate}=1-\mathrm{SLI}
=\frac{\mathrm{bad}}{\mathrm{good}+\mathrm{bad}}
\]

Nếu SLO mục tiêu là \(S\), **tỷ lệ ngân sách lỗi** là:

\[
B=1-S
\]

Với tổng \(N\) thao tác hợp lệ trong cửa sổ đánh giá, số thao tác không đạt có thể chấp nhận theo phép tính đơn giản là:

\[
\mathrm{error\ budget\ (events)}=N(1-S)
\]

Một SLO 99,9% (\(S=0{,}999\)) trên **1.000.000 thao tác hợp lệ** tương ứng **1.000 thao tác không đạt**. Nếu đã có 650 thao tác không đạt, ngân sách còn khoảng 350 thao tác, **giả sử** tổng số thao tác xét trong cùng cửa sổ là 1.000.000. Với cửa sổ cuộn và lưu lượng liên tục thay đổi, ngân sách khả dụng cũng thay đổi theo mẫu số thực tế; đây không phải hạn mức cố định được cấp vào đầu tháng.

### 3.2. SLO theo thao tác và SLO theo thời gian khác nhau

**SLO dựa trên request/event:** ví dụ 99,9% thao tác checkout hợp lệ thành công trong 30 ngày. Error budget tính theo **số thao tác không đạt** trên tổng thao tác đủ điều kiện.

**SLO dựa trên thời gian:** ví dụ hệ thống đáp ứng một kiểm thử khả dụng theo các khoảng đo hợp lệ trong 99,9% thời gian của 30 ngày. Khi định nghĩa rõ trạng thái `up/down` theo thời gian, 0,1% của 30 ngày xấp xỉ **43,2 phút**. Con số 43,2 phút **không thể tự động quy đổi** thành mức downtime tương đương cho SLO dựa trên request: một phút lúc cao điểm có thể ảnh hưởng rất nhiều người hơn một phút lúc thấp điểm.

Đừng trộn đơn vị của hai SLO khi tính ngân sách, burn rate hoặc báo cáo vi phạm.

### 3.3. Chọn cửa sổ mục tiêu

SLO cần nêu rõ:

- **Khoảng đánh giá:** ví dụ 7 ngày, 28 ngày, 30 ngày; cửa sổ cuộn hay kỳ lịch cố định.
- **Đơn vị hợp lệ:** request, giao dịch logic, phiên, job, khoảng đo synthetic hoặc phút dịch vụ, tùy mục tiêu.
- **Định nghĩa “good”:** bao gồm độ trễ, kết quả đúng, điều kiện hoàn thành và deadline nếu cần.
- **Quy tắc loại trừ:** lỗi nhập liệu hợp lệ, bot/test traffic, thao tác người dùng hủy trước khi gửi… phải thống nhất và kiểm toán được.
- **Nguồn đo:** client, gateway, service, domain events hay synthetic; cách xử lý dữ liệu đến muộn, mất telemetry và retry.

Thay đổi định nghĩa SLI/SLO giữa chừng sẽ khiến burn rate và xu hướng lịch sử khó so sánh. Mọi thay đổi phải có lý do, owner, thời điểm và ảnh hưởng đến khả năng đối chiếu.

## 4. Đo sự kiện đúng trước khi thiết kế cảnh báo

Một cảnh báo burn rate chỉ đáng tin nếu SLI thực sự phản ánh hành trình quan trọng. Hãy bắt đầu bằng bảng đặc tả:

| Hành trình | Điều kiện `good` | Điều kiện `bad` | Điểm đo | Lưu ý |
| --- | --- | --- | --- | --- |
| **Đăng nhập** | Tài khoản hợp lệ nhận session hoạt động trong hạn | Hệ thống từ chối nhầm, timeout, login loop | Client journey và auth completion event | Không tính mật khẩu sai hợp lệ là lỗi dịch vụ |
| **Checkout** | Thanh toán và đơn hàng có trạng thái cuối đúng trong 2 phút | Pending quá hạn, trạng thái không nhất quán hoặc xử lý sai | Domain event + đối soát | HTTP 202 chưa phải hoàn tất |
| **Tìm kiếm** | Kết quả hữu ích đến trong 800 ms | Timeout, dữ liệu sai hoặc vượt hạn | Client/API và kết quả nghiệp vụ | Chỉ p50/p95 không phản ánh đầy đủ tỷ lệ good |
| **Dữ liệu báo cáo** | Dữ liệu đầy đủ và mới không quá 5 phút | Quá hạn, thiếu bản ghi, sai watermark | Pipeline/domain measurement | Một job báo `SUCCESS` chưa chứng minh output đúng |
| **API công khai** | Yêu cầu hợp lệ trả kết quả đúng trong ngưỡng | Lỗi server, 429 do quá tải, timeout hoặc kết quả sai | Gateway và business validation | 4xx có thể là từ chối đúng hoặc lỗi do dịch vụ gây ra |

Ngưỡng thời gian ở bảng chỉ mang tính học tập, không phải giá trị mặc định.

### 4.1. Đếm theo thao tác logic, không đếm nhầm retry

Một người nhấn “Thanh toán” một lần có thể tạo 4 HTTP request do retry. Nếu đếm cả 4 làm 4 thao tác, tỷ lệ chất lượng bị bóp méo. Với checkout, tốt hơn nên có mã thao tác logic để xác định **một kết quả cuối** và quy tắc xử lý trùng lặp.

Đối với xử lý bất đồng bộ, không được đợi mãi đến lúc worker kết thúc mới ghi nhận thất bại: một job chưa có kết quả khi vượt deadline đã là một triệu chứng người dùng. Cần thiết kế phép đo xác định `bad` khi quá hạn, đồng thời tránh đếm lại khi job cuối cùng hoàn tất muộn.

### 4.2. Phân nhóm đủ sâu để không che sự cố

Theo dõi SLI tổng thể và các nhóm có khả năng lỗi độc lập: `service`, `region`, `route` chuẩn hóa, `app_version`, `platform`, `provider`, nhóm tenant quan trọng.

Ví dụ 98.000 thao tác qua provider A đạt 100%, còn 2.000 thao tác qua B chỉ đạt 70%. Toàn dịch vụ đạt 99,4%, nhưng **30% khách hàng sử dụng B** đang thất bại. Khi tính mức tác động, cần cả **tỷ lệ theo nhóm** lẫn **số thao tác/người dùng bị ảnh hưởng**.

Tránh đưa `user_id`, `session_id`, `request_id`, `trace_id`, email hoặc đường dẫn chứa ID cá nhân thành label của metric; chúng làm tăng cardinality và rủi ro lộ dữ liệu. Nếu cần điều tra cá nhân, dùng logs/traces có phân quyền, làm sạch trường nhạy cảm.

## 5. Tốc độ tiêu hao ngân sách lỗi — burn rate

### 5.1. Công thức cốt lõi

Với SLO mục tiêu \(S\), tỷ lệ lỗi quan sát được \(e\) trong một cửa sổ tương ứng:

\[
\boxed{\mathrm{burn\ rate}=\frac{e}{1-S}}
\]

Đặt \(S=99{,}9\%=0{,}999\), ngân sách lỗi theo tỷ lệ là \(0{,}1\%=0{,}001\).

| Tỷ lệ lỗi quan sát | Burn rate | Cách diễn giải |
| ---: | ---: | --- |
| 0,05% | 0,5× | Tiêu hao bằng một nửa tốc độ ngân sách lỗi trung bình cho phép |
| 0,1% | 1× | Đúng mức ngân sách lỗi trung bình |
| 0,6% | 6× | Nhanh gấp 6 lần mức cho phép |
| 1,44% | 14,4× | Nhanh gấp 14,4 lần mức cho phép |
| 1,5% | 15× | Nhanh gấp 15 lần mức cho phép |
| 3% | 30× | Nhanh gấp 30 lần mức cho phép |

**Ví dụ:** trong 10.000 checkout hợp lệ có 150 checkout không đạt; tỷ lệ lỗi là \(150/10.000=1{,}5\%\). Với SLO 99,9%, burn rate là \(0{,}015/0{,}001=15×\).

Điều này mô tả tốc độ suy giảm **được chuẩn hóa theo SLO**, giúp so sánh các cửa sổ và mục tiêu. Nó không tự nói có bao nhiêu người dùng bị ảnh hưởng, và không thay thế phân cấp severity.

### 5.2. Liên hệ burn rate với phần ngân sách có thể mất

Nếu SLO dùng cửa sổ **30 ngày**, và lưu lượng phân bố tương đối đồng đều, một khoảng lỗi dài \(t\) tại burn rate \(r\) tiêu hao xấp xỉ:

\[
\mathrm{budget\ consumed\ fraction}\approx
r\frac{t}{30\ \mathrm{ngày}}
\]

Ở burn rate 14,4× kéo dài 1 giờ:

\[
14{,}4\times \frac{1}{30\times24}=0{,}02=2\%
\]

Tức có thể tiêu hao khoảng **2% error budget trong một giờ** nếu tải phân bố đều. Ở 6× kéo dài 6 giờ, con số tương ứng là **5%**.

**Điều kiện quan trọng:** quy đổi theo thời gian trên đúng cho SLO đo bằng khoảng thời gian, hoặc là ước lượng cho SLO đo bằng request khi tốc độ request khá ổn định. Khi tải tăng mạnh theo giờ, muốn biết **ngân sách request thực sự đã dùng**, phải tính trực tiếp từ số thao tác `bad` trong cửa sổ SLO và mẫu số tương ứng.

Ví dụ, nếu 75% lượt checkout tháng diễn ra trong hai ngày cao điểm, một giờ lỗi ở hai ngày đó có thể đốt phần lớn ngân sách event mặc dù burn rate tính theo tỷ lệ lỗi không thay đổi. Vì vậy dashboard cần hiển thị **burn rate** và **số thao tác lỗi/ngân sách còn lại**.

### 5.3. Burn rate và error budget remaining trả lời hai câu hỏi khác nhau

- **Burn rate:** nếu lỗi giữ như hiện tại, độ tin cậy đang suy giảm nhanh tới mức nào?
- **Error budget remaining:** trong cửa sổ mục tiêu, còn bao nhiêu chỗ cho thao tác không đạt?
- **Severity/impact:** lỗi đang ảnh hưởng đến ai, nghiệp vụ nào, có thể gây hậu quả khó đảo ngược không?

Một dịch vụ đã gần hết ngân sách lỗi có thể cần thận trọng hơn với triển khai mới, dù burn rate tức thời đang thấp. Ngược lại, burn rate rất cao chỉ trong vài phút ở nhóm có 2 request có thể cần kiểm chứng thêm, trừ khi đó là giao dịch an toàn hoặc có rủi ro nghiêm trọng.

## 6. Vì sao một cửa sổ cảnh báo dễ gây nhiễu hoặc bỏ sót?

Giả sử đội trực đặt luật: “page ngay nếu error rate 5 phút vượt 1%”.

- **Nhiễu ngắn hạn:** vài request thất bại trong một phút do mạng client hoặc sự kiện ngẫu nhiên; tỷ lệ bật đỏ rồi tắt.
- **Bỏ sót suy giảm kéo dài:** error rate 0,4% có thể vượt xa error budget của SLO 99,9%, nhưng không bao giờ chạm ngưỡng cố định 1%.
- **Lưu lượng rất thấp:** 1 lỗi trên 2 request tạo tỷ lệ lỗi 50%, dù bằng chứng chưa đủ để kết luận outage diện rộng.
- **Lưu lượng không đồng đều:** một cao điểm có hàng nghìn lỗi tuyệt đối, nhưng cùng phần trăm với giờ thấp điểm; tác động khác nhau.
- **Sự cố đã hết:** tỷ lệ lỗi ở cửa sổ dài vẫn cao vì chứa dữ liệu quá khứ, gây page kéo dài sau khi đã phục hồi.
- **Dữ liệu đo mất:** query không trả chuỗi có thể bị hiểu nhầm là hết lỗi, hoặc một dashboard giữ lại số cuối cùng gây cảm giác xanh giả.

Một chiến lược tốt phải phát hiện **lỗi lớn đủ nhanh**, **lỗi nhỏ kéo dài đủ sớm**, đồng thời buộc tín hiệu phải còn hiện diện trước khi đánh thức on-call.

## 7. Cảnh báo nhiều cửa sổ, nhiều burn rate (MWMBR)

MWMBR là kỹ thuật so sánh burn rate trên **cửa sổ dài** và **cửa sổ ngắn** cùng lúc.

- **Cửa sổ dài:** tránh bị nhiễu bởi một đợt lỗi rất ngắn; phản ánh mức tiêu hao ngân sách đã tích lũy gần đây.
- **Cửa sổ ngắn:** yêu cầu hiện tượng **đang tiếp diễn**, giúp cảnh báo tự hết nhanh hơn sau khi phục hồi.
- **Ngưỡng burn rate khác nhau:** ngưỡng cao cho sự cố cấp bách, ngưỡng thấp hơn cho suy giảm kéo dài.

Với SLO 99,9% trong 30 ngày, có thể tham khảo cấu hình ví dụ sau:

| Mục đích | Burn rate vượt ngưỡng ở **cả hai** cửa sổ | Tỷ lệ lỗi tương ứng | Tác động ngân sách ước tính từ cửa sổ dài | Tuyến xử lý minh họa |
| --- | --- | --- | --- | --- |
| **Đánh thức người trực: suy giảm nhanh** | `> 14.4×` trên **1 giờ và 5 phút** | `> 1,44%` | Khoảng 2% ngân sách trong 1 giờ | Page/on-call |
| **Đánh thức hoặc escalate: suy giảm kéo dài** | `> 6×` trên **6 giờ và 30 phút** | `> 0,6%` | Khoảng 5% ngân sách trong 6 giờ | Page hoặc escalation theo dịch vụ |
| **Điều tra theo ticket: suy giảm chậm** | `> 1×` trên **3 ngày và 6 giờ** | `> 0,1%` | Khoảng 10% ngân sách trong 3 ngày | Ticket, điều tra và theo dõi |

Đây là **các thông số tham khảo cho SLO 30 ngày**, không phải tiêu chuẩn bắt buộc. Mọi ngưỡng phải được hiệu chỉnh theo hành trình, quy mô lưu lượng, lịch trực, tính nghiêm trọng của giao dịch và thực nghiệm nhiễu.

> Cặp 1 giờ/5 phút không có nghĩa lỗi phải tồn tại liên tục một giờ trước khi báo. Cửa sổ dài chứa dữ liệu gần nhất và có thể vượt ngưỡng trước đó tùy mức lỗi; cửa sổ ngắn giúp xác nhận hiện tại vẫn xấu.

### 7.1. Ví dụ diễn biến

| Diễn biến | Kết quả có thể quan sát | Quyết định vận hành |
| --- | --- | --- |
| 2 phút lỗi nặng rồi tự phục hồi | Burn rate 5 phút vọt cao; burn rate 1 giờ có thể tăng nhưng chưa vượt 14,4× | Không nhất thiết phát page nhanh; theo dõi tác động thật, nhất là giao dịch quan trọng |
| 20 phút lỗi rất nặng | Cả 1 giờ và 5 phút có khả năng vượt 14,4× | Page kịp thời khi cả hai vượt, xác minh tác động và mở incident nếu phù hợp |
| Lỗi 0,8% kéo dài nhiều giờ | Cặp 6 giờ/30 phút có thể vượt 6×, cặp 1 giờ/5 phút không đạt 14,4× | Phát hiện suy giảm kéo dài thay vì bỏ sót do ngưỡng cấp bách quá cao |
| Sự cố vừa khôi phục | Cửa sổ ngắn trở lại dưới ngưỡng trước cửa sổ dài | Alert có thể tự resolve sau khi ngắn hạn hồi phục; vẫn cần đánh giá backlog và kết quả nghiệp vụ |
| Không còn telemetry | Cả hai query có thể không có mẫu hoặc trả NaN | Dùng cảnh báo chất lượng đo và synthetic, không mặc định xanh |

### 7.2. Chọn cửa sổ theo SLO

Nếu SLO là 7 ngày hoặc 28 ngày, không sao chép nguyên cặp ngưỡng của SLO 30 ngày một cách máy móc. Có thể thiết kế từ **phần ngân sách chấp nhận tiêu hao** và **thời gian phát hiện cần thiết**:

\[
r=\frac{\text{phần ngân sách muốn cảnh báo}}{\text{độ dài cửa sổ dài}/\text{độ dài cửa sổ SLO}}
\]

Chẳng hạn với 30 ngày, muốn phát hiện khi nguy cơ mất khoảng 2% ngân sách trong một giờ thì \(r=0{,}02/(1/720)=14{,}4×\). Sau đó chọn cửa sổ ngắn (thường một phần nhỏ của cửa sổ dài) để xác nhận suy giảm vẫn còn, và kiểm chứng trên dữ liệu thật.

Một hệ thống có tải lệch mạnh cần dùng thêm **số thao tác lỗi tuyệt đối** và các quy tắc khẩn cho giao dịch hiếm nhưng rủi ro cao; chỉ công thức thời gian chưa đủ.

## 8. Xây dựng metric và PromQL

### 8.1. Mô hình metric mẫu

Giả sử một counter Prometheus:

```text
journey_outcomes_total{
  service="checkout-api",
  journey="checkout",
  result="good|bad",
  region="region-a|region-b"
}
```

**Hợp đồng dữ liệu:**

1. Mỗi checkout hợp lệ được tính đúng **một lần** khi biết kết quả cuối, hoặc được kết luận `bad` nếu quá deadline.
2. `good` là thao tác hoàn tất đúng và trong thời gian mục tiêu; `bad` bao gồm timeout, lỗi nghiệp vụ hoặc kết quả không đạt.
3. Kết quả `good` và `bad` loại trừ nhau; không đếm trùng do retry hay sau khi event đến muộn.
4. Series cho các nhãn cần thiết phải được khởi tạo nhất quán; nếu chỉ tạo series `bad` khi lần đầu có lỗi, truy vấn `bad` có thể không xuất hiện trước đó.
5. Mỗi instance xuất counter đúng phạm vi; phép `rate()` nên thực hiện trên counter theo instance **trước** khi `sum()` để xử lý reset.

Các tên metric/label chỉ dùng để minh họa; phải thay bằng instrumentation thực tế, đặc biệt nếu SLI dựa trên transaction logic hoặc batch bất đồng bộ.

### 8.2. Tỷ lệ lỗi trên từng cửa sổ

```promql
# Checkout error ratio trong 5 phút (trên toàn service).
sum(
  rate(journey_outcomes_total{journey="checkout",result="bad"}[5m])
)
/
sum(
  rate(journey_outcomes_total{journey="checkout"}[5m])
)
```

```promql
# Error ratio theo region trong 1 giờ.
sum by (service, region) (
  rate(journey_outcomes_total{journey="checkout",result="bad"}[1h])
)
/
sum by (service, region) (
  rate(journey_outcomes_total{journey="checkout"}[1h])
)
```

Để xem **burn rate** theo SLO 99,9%, chia error ratio cho \(0{,}001\):

```promql
(
  sum(
    rate(journey_outcomes_total{journey="checkout",result="bad"}[1h])
  )
  /
  sum(
    rate(journey_outcomes_total{journey="checkout"}[1h])
  )
) / 0.001
```

### 8.3. Ví dụ rule alerting 1 giờ và 5 phút

Rule minh họa dưới đây giữ cùng label `service`, `journey` giữa cửa sổ dài và ngắn:

```yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutFastErrorBudgetBurn
        expr: |
          (
            (
              sum by (service, journey) (
                rate(journey_outcomes_total{
                  journey="checkout",result="bad"
                }[1h])
              )
              /
              sum by (service, journey) (
                rate(journey_outcomes_total{
                  journey="checkout"
                }[1h])
              )
            ) > 14.4 * 0.001
          )
          and on (service, journey)
          (
            (
              sum by (service, journey) (
                rate(journey_outcomes_total{
                  journey="checkout",result="bad"
                }[5m])
              )
              /
              sum by (service, journey) (
                rate(journey_outcomes_total{
                  journey="checkout"
                }[5m])
              )
            ) > 14.4 * 0.001
          )
        labels:
          severity: page
          team: checkout-oncall
        annotations:
          summary: "Checkout SLO đang tiêu hao ngân sách lỗi nhanh"
          description: "Kiểm tra SLI, lưu lượng, cohort và runbook trước khi điều phối."
```

Đây là rule **minh họa cho Prometheus**, chưa đủ để triển khai production. Trước khi sử dụng cần kiểm tra syntax và evaluation với phiên bản Prometheus cụ thể, danh sách label, ngưỡng số mẫu, missing data, cấu hình phân nhóm cảnh báo và tuyến thông báo. Cần bổ sung nguồn liên kết dashboard/runbook và xác định `team` theo hệ thống trực thực tế.

**Lưu ý về `and on(service, journey)`:** chỉ các chuỗi cùng `service`/`journey` vượt ngưỡng trên **cả hai cửa sổ** mới khớp. Nếu tính theo `region`, phải giữ label `region` nhất quán ở cả hai vế và trong phép nối; nếu không sẽ gộp nhầm vùng khỏe với vùng lỗi.

### 8.4. Cảnh báo suy giảm kéo dài

Để tạo tuyến cảnh báo thứ hai, thay ngưỡng và cửa sổ:

- Cặp dài **6 giờ** và ngắn **30 phút**.
- Ngưỡng burn rate **6×**, tương đương error ratio **0,006** cho SLO 99,9%.
- Định tuyến theo mức khẩn cấp và thực tế vận hành, tránh phát page trùng cho cùng một sự cố.

```text
slow_burn =
  (error_ratio_6h > 0.006)
  AND
  (error_ratio_30m > 0.006)

fast_burn =
  (error_ratio_1h > 0.0144)
  AND
  (error_ratio_5m > 0.0144)

critical_page = fast_burn OR slow_burn
```

Đây là pseudocode để diễn giải logic; cần quy ước cách alert manager **group, deduplicate và inhibit** các cảnh báo cùng incident, và tránh làm người trực nhận nhiều page độc lập từ một triệu chứng.

### 8.5. Tránh alert gây hiểu lầm khi không có dữ liệu

Nếu một luồng giao dịch không có request trong cửa sổ, tỷ lệ lỗi không có ý nghĩa. Với Prometheus, mẫu số có thể bằng 0, series `bad` có thể không tồn tại, hoặc metric mất hoàn toàn; các kết quả có thể là vô cực, `NaN` hoặc **không có chuỗi** tùy biểu thức và trạng thái ingestion.

Đội vận hành nên bổ sung:

- **Traffic floor / số mẫu tối thiểu:** ví dụ `increase(journey_outcomes_total[5m])` ở mức đủ để tỷ lệ có ý nghĩa; giá trị cụ thể phải hiệu chuẩn theo dịch vụ.
- **Giám sát xuất metric:** `up`, tuổi mẫu cuối, collector/exporter, reset hoặc ngắt telemetry.
- **Synthetic end-to-end:** phát hiện sự cố trong thời gian ít lưu lượng, khi không có người dùng thật để đo SLI.
- **Lối escalation riêng** cho lỗi correctness, giao dịch lặp, mất dữ liệu hoặc các hành trình hiếm nhưng có tác động lớn.
- **Nguồn đo độc lập:** domain outcome, RUM, support/đối tác để tránh một exporter hỏng tạo dashboard xanh giả.

Không nên tự thêm điều kiện “phải có 1.000 request” vào mọi cảnh báo: điều đó có thể khiến dịch vụ ít traffic hoặc sự cố nguy hiểm bị bỏ sót. Mỗi hành trình cần chiến lược rõ cho dữ liệu thưa.

## 9. Chuyển burn rate thành hành động vận hành

Ngưỡng cảnh báo là **tín hiệu điều phối**, chưa phải kết luận severity. Cách chuyển tuyến nên phản ánh mức tác động và trách nhiệm của đội trực.

| Tình huống | Tín hiệu | Hành động phù hợp |
| --- | --- | --- |
| **Chất lượng giảm mạnh và còn tiếp diễn** | Burn rate cao ở cửa sổ ngắn + dài; lượng request đáng kể | Page on-call, xác minh tác động, cân nhắc mở incident và phân vai |
| **Suy giảm vừa phải kéo dài** | Slow burn vượt ngưỡng nhiều giờ | Điều tra trong thời gian phù hợp SLO; escalate nếu nhóm trọng yếu hoặc đe dọa budget |
| **Ngân sách lỗi gần cạn nhưng hiện đã ổn** | Error budget remaining thấp, burn rate ngắn hạn thấp | Rà soát thay đổi/rủi ro, ưu tiên reliability work; không tự coi là outage đang diễn ra |
| **Một giao dịch có rủi ro cao** | Có bằng chứng thanh toán trùng, mất dữ liệu, sai phân quyền | Escalate theo quy trình chuyên biệt dù chưa có tỷ lệ lỗi đủ mẫu |
| **Hạ tầng sắp cạn tài nguyên** | Disk gần đầy, kết nối DB sắp bão hòa, queue tăng nhanh | Cảnh báo dự báo và giảm nguy cơ trước tác động; không chờ SLO hỏng |
| **Telemetry thiếu hoặc probe dừng** | Không có mẫu, exporter không gửi dữ liệu, synthetic không chạy | Xử lý khoảng mù đo lường; dùng kiểm chứng từ nguồn độc lập |
| **Một cohort nhỏ hỏng nghiêm trọng** | SLI toàn cục có vẻ bình thường, SLI vùng/provider bị lỗi | Đánh giá chính nhóm bị ảnh hưởng, số người và mức độ quan trọng |

**Không suy luận severity từ burn rate một mình.** Một số tổ chức đặt ngưỡng SEV1/SEV2 theo chức năng, số người, tổn thất, thời gian và khả năng workaround. Nếu chưa có policy cụ thể, ghi rõ tác động đã xác minh, ước lượng còn chưa chắc và người có quyền quyết định.

### 9.1. Mẫu payload cảnh báo có thể hành động

```text
Alert: CheckoutFastErrorBudgetBurn
Service / environment: checkout-api / production
SLI: checkout được xác nhận đúng trong 2 phút
SLO: 99,9% trong 30 ngày
Observed: 1h error ratio 1,5%; 5m error ratio 1,5%
Burn rate: 15x trên cả 1h và 5m
Volume: 12.000 thao tác/1h; 180 không đạt (minh họa)
Affected cohort: provider-b / region-a (cần xác minh)
First seen: <timestamp có timezone>
Owner: <on-call / incident commander nếu đã mở>
Links: <dashboard SLI> <trace/log search> <runbook> <status>
Next action: xác nhận tác động và kiểm tra callback backlog
```

Tránh đưa tên khách hàng, dữ liệu thẻ, token, email hoặc thông tin nhận dạng vào nội dung alert dùng chung. Những dữ liệu cần điều tra riêng phải qua công cụ có phân quyền phù hợp.

## 10. Những trường hợp đặc biệt dễ thiết kế sai

### 10.1. Dịch vụ lưu lượng thấp

Dịch vụ chỉ có 4 giao dịch hợp lệ mỗi giờ, trong đó 2 giao dịch lỗi, sẽ có error rate 50% và burn rate 500× đối với SLO 99,9%. Con số **to về tỷ lệ**, nhưng không tự chứng minh ảnh hưởng hàng nghìn người.

Các phương án:

1. Kèm **số giao dịch lỗi**, tổng số mẫu và độ chắc chắn khi phát cảnh báo.
2. Dùng **synthetic** đều đặn trên hành trình thiết yếu để có phép đo bổ sung độc lập.
3. Với nghiệp vụ trọng yếu, dùng **event-based escalation** (một giao dịch sai hoặc mất dữ liệu có thể đã đủ nghiêm trọng).
4. Xem xét SLO theo thời gian, batch hoặc tần suất công việc khi event-based SLO không đại diện tốt; phải định nghĩa mục tiêu mới cẩn thận, không đổi cho đẹp số liệu.
5. Cân nhắc lấy khoảng đánh giá dài hơn hoặc điều kiện xác thực nhiều điểm đo, nhưng không trì hoãn ứng phó khi có bằng chứng rủi ro cao.

### 10.2. Traffic giảm đột ngột

Nếu người dùng không thể mở trang để gửi request, error rate phía server có thể **giảm xuống 0** vì không còn request. Phải kết hợp:

- Tỷ lệ hoàn tất **toàn hành trình** và số hành trình bắt đầu.
- RUM, lỗi client, tỷ lệ bỏ cuộc, synthetic từ bên ngoài.
- Request rate so với baseline theo giờ/ngày, sau khi xem xét yếu tố nghiệp vụ.
- DNS/TLS/CDN, mạng của người dùng và tình trạng telemetry.

“Không thấy lỗi” có thể nghĩa là **không có dữ liệu quan sát**.

### 10.3. Lỗi trả HTTP 200 nhưng sai kết quả

Cảnh báo burn rate sẽ bỏ sót nếu định nghĩa `good` đơn thuần là “HTTP 2xx”. Với thanh toán, cần kết quả cuối và đối soát; với báo cáo, cần độ mới và completeness; với xác thực, cần session dùng được.

Nếu ứng dụng xử lý bất đồng bộ, đo theo **deadline từng thao tác logic** và xử lý kết quả đến muộn. Không để job pending tự biến mất khỏi mẫu số: như vậy hệ thống có thể cải thiện SLI ảo khi càng nhiều job bị treo.

### 10.4. Nhiều SLO của cùng dịch vụ

Một dịch vụ có thể có:

- SLO availability của API.
- SLO độ trễ của hành trình quan trọng.
- SLO correctness của thanh toán.
- SLO freshness của dữ liệu.

Mỗi SLO có định nghĩa và ngân sách riêng. **Không cộng hoặc lấy trung bình burn rate của các SLO khác nhau** để tạo một số “sức khỏe tổng hợp” không rõ nghĩa. Dashboard nên hiển thị từng mục tiêu và cảnh báo theo hành trình, sau đó deduplicate theo incident.

### 10.5. Thay đổi đột ngột, canary và cửa sổ ngắn

Lỗi canary 1% traffic có thể không đủ đẩy global SLI qua ngưỡng, dù **100% người dùng trong cohort canary** thất bại. Nên có quality gate riêng cho canary/rollout, theo số mẫu tối thiểu và hậu quả của chức năng đang thử. Không dùng alert global làm bảo vệ duy nhất trước khi tăng rollout.

### 10.6. Burn rate trở về bình thường không có nghĩa khôi phục đầy đủ

Cửa sổ 5 phút có thể về mức tốt sau rollback, nhưng queue còn hàng nghìn message, giao dịch đã treo chưa được đối soát hoặc dữ liệu vẫn cũ. Muốn đóng incident cần **bằng chứng khôi phục từ phía người dùng** và xử lý tác động tồn đọng, không chỉ thấy biểu thức alert resolve.

## 11. Quy trình dùng cảnh báo SLO trong Incident Management

```mermaid
flowchart TD
    A[SLI và SLO được instrument] --> B[Cảnh báo burn rate / tác động đặc biệt]
    B --> C[On-call kiểm tra mẫu số, phạm vi, telemetry]
    C --> D{Có tác động hoặc rủi ro đáng kể?}
    D -- Có --> E[Phân cấp mức độ / kích hoạt Incident Command]
    D -- Chưa rõ --> F[Kiểm tra synthetic, logs, traces, phản ánh người dùng]
    F --> D
    E --> G[Chỉ định owner điều tra, giảm thiểu, truyền thông]
    G --> H[Thực hiện rollback / failover / workaround an toàn]
    H --> I[Theo dõi burn rate, SLI theo cohort, backlog và correctness]
    I --> J{Khôi phục thực tế và ổn định?}
    J -- Chưa --> G
    J -- Có --> K[Chốt timeline, truyền thông, postmortem và cải tiến runbook]
```

### 11.1. Những câu hỏi trong 10 phút đầu

1. **Cảnh báo nào?** SLI/SLO nào, ngưỡng burn rate, cặp cửa sổ và thời điểm bắt đầu?
2. **Dữ liệu đáng tin không?** Tử số/mẫu số, số mẫu, exporter, metric reset, sampling, synthetic, khoảng thời gian đo?
3. **Ai bị ảnh hưởng?** Hành trình, vùng, platform, phiên bản, provider, tenant group; có bao nhiêu giao dịch sai/thất bại?
4. **Đang diễn ra hay quá khứ?** Burn rate ở cửa sổ ngắn còn xấu không, traffic có tụt, có phản ánh người dùng mới không?
5. **Điều gì vừa đổi?** Deploy, feature flag, cấu hình, certificate, dependency, traffic route, lịch batch.
6. **Chủ thể điều phối?** Ai là on-call, service owner, Incident Commander, đầu mối truyền thông và đối tác?
7. **Giảm thiểu an toàn nào có thể làm ngay?** Rollback, giảm rollout, tắt feature, chuyển đường, chống retry trùng, kiểm soát queue.
8. **Điều kiện xác nhận khôi phục?** SLI theo nhóm, synthetic, kết quả nghiệp vụ, tình trạng pending/backlog, correctness, freshness.

**10 phút là khung thực hành**, không phải SLA phản ứng chung. Với nguy cơ mất dữ liệu, tài chính hay an toàn, cần escalation theo chính sách ngay cả khi chưa đủ dữ liệu để tính burn rate.

### 11.2. Incident Commander dùng SLO như thế nào?

- Đưa ra **tóm tắt tác động** thay vì chỉ nói “đang có alert 14,4×”.
- Phân công người điều tra **đường đi kỹ thuật** và người theo dõi **SLI/budget** để biết giảm thiểu có hiệu quả không.
- Kiểm soát thời điểm các quyết định thay đổi hệ thống, rollback hoặc failover; ghi timeline.
- Giao đầu mối **truyền thông** có cùng thông tin mức ảnh hưởng và độ chắc chắn.
- Sau khi biện pháp làm burn rate giảm, vẫn kiểm tra **tác động tồn** và điều kiện chấm dứt incident.
- Đưa thời điểm phát hiện, cảnh báo có kích hoạt đúng, nhiễu và điểm mù vào **postmortem không đổ lỗi**.

### 11.3. Ví dụ thông điệp nội bộ

```text
Chúng ta đã xác nhận tỷ lệ checkout không hoàn tất đúng hạn
tăng từ khoảng 09:12, tập trung ở provider B tại region-a.
SLI 1 giờ và 5 phút đều không đạt ngưỡng cảnh báo nhanh.
Nhóm vận hành đang kiểm tra luồng callback và giao dịch pending.
Chưa có bằng chứng toàn bộ provider hoặc toàn hệ thống bị ảnh hưởng.
Bản cập nhật tiếp theo: [thời điểm, timezone].
```

Thông báo tới khách hàng cần ngôn ngữ dễ hiểu về **triệu chứng, phạm vi, workaround đã kiểm tra và thời điểm cập nhật**; không cần công bố thuật ngữ burn rate nếu không có ích cho người đọc. Không khẳng định nguyên nhân trước khi có bằng chứng.

## 12. Case study: checkout tiêu hao error budget nhanh

### 12.1. Bối cảnh giả định

Dịch vụ checkout có SLO **99,9% thao tác thanh toán hợp lệ được xác nhận đúng trong 2 phút, trong cửa sổ cuộn 30 ngày**. Bình thường có khoảng 12.000 thao tác hợp lệ/giờ. Sau một thay đổi callback, thao tác ở một provider bắt đầu pending quá hạn. Cảnh báo HTTP 5xx vẫn xanh vì API trả HTTP 202.

Tất cả số liệu, thời điểm và ngưỡng ở ví dụ này **chỉ phục vụ học tập**.

| Mốc | SLI / burn rate | Tín hiệu khác | Hành động |
| --- | --- | --- | --- |
| **09:00** | Tỷ lệ lỗi gần 0,05% (0,5×) | Synthetic E2E bình thường | Không có incident |
| **09:05** | Thay đổi callback được triển khai | Change marker ghi nhận | Theo dõi rollout |
| **09:12** | Lỗi bắt đầu tăng trong nhóm provider B | HTTP 5xx không tăng; log callback có lỗi xác thực | Chưa kết luận nguyên nhân |
| **09:18** | 5 phút gần nhất có 1.000 thao tác, 15 không đạt: **1,5%=15×** | Synthetic provider B thất bại | Kiểm tra SLI theo cohort |
| **09:25** | Khi tổng hợp giờ gần nhất, 12.000 thao tác và 180 không đạt: **1,5%=15×** | Hai cửa sổ đều vượt 14,4× | Page, mở luồng incident theo tác động |
| **09:31** | Cảnh báo vẫn active | Traces/logs khoanh vùng callback, provider xác nhận không đổi API | IC phân công rollback an toàn và đầu mối đối soát |
| **09:40** | Burn rate 5 phút bắt đầu giảm; SLI cohort cải thiện | Retry đã kiểm soát, consumer xử lý lại sự kiện | Tiếp tục kiểm tra backlog |
| **10:10** | Các cửa sổ ngắn quay về ngưỡng bình thường | Synthetic qua, đối soát giao dịch pending hoàn tất theo quy trình | Xác nhận khôi phục và cập nhật cho người dùng |

Với giả định traffic đều **12.000 thao tác/giờ trong 30 ngày**, tổng là khoảng **8.640.000 thao tác**, ngân sách lỗi ở SLO 99,9% tương ứng **8.640 thao tác không đạt**. Riêng 180 thao tác không đạt trong một giờ chiếm khoảng **2,08%** ngân sách giả định này. Nếu traffic tháng khác dự kiến, phải tính lại ngân sách bằng số liệu thực thay vì dùng 8.640 cố định.

### 12.2. Những gì mỗi tín hiệu đóng góp

| Tín hiệu | Giúp trả lời |
| --- | --- |
| **SLI kết quả checkout** | Người dùng không nhận xác nhận đúng hạn với tỷ lệ bao nhiêu? |
| **Burn rate trên 1 giờ và 5 phút** | Mức suy giảm đủ nhanh và vẫn đang diễn ra để page chưa? |
| **Cohort provider/region** | Ai bị ảnh hưởng, điều gì bị metric global che? |
| **Logs/traces** | Callback lỗi ở bước nào, có retry/timeout và dependency nào? |
| **Synthetic / đối soát** | Người dùng từ ngoài vào có hoàn thành được luồng và giao dịch tồn đã đúng chưa? |
| **Support/đối tác** | Triệu chứng thực tế, trường hợp chưa giải quyết và yêu cầu truyền thông? |

### 12.3. Quyết định trong incident

- **Mở incident:** mức độ dựa trên chức năng thanh toán trọng yếu, số giao dịch, khả năng tính phí trùng và thời gian pending; burn rate là tín hiệu kỹ thuật hỗ trợ.
- **Giảm thiểu:** khôi phục cấu hình callback/rollback có kiểm soát, xử lý idempotency trước khi replay, không yêu cầu khách hàng thanh toán lại khi trạng thái chưa rõ.
- **Xác nhận:** SLI provider B phục hồi đủ lâu, synthetic chạy qua, tổng giao dịch pending giảm, các giao dịch tồn được đối soát và có phương án chăm sóc trường hợp chưa hoàn tất.
- **Hậu kiểm:** cải tiến instrument kết quả cuối checkout, kiểm soát rollout, cảnh báo theo provider, bổ sung câu hỏi triage và drill mô phỏng lỗi callback. Postmortem tập trung vào giới hạn hệ đo và quyết định kỹ thuật, không truy lỗi cá nhân.

## 13. Các bẫy và cách khắc phục

| Bẫy | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng CPU/5xx thay cho SLI | Bỏ qua lỗi nghiệp vụ và trải nghiệm | Đo hành trình, kết quả cuối, độ trễ, correctness và freshness |
| Chọn SLO tùy ý 100% hoặc quá thấp | Error budget không giúp ra quyết định | Thống nhất mục tiêu với nhu cầu người dùng, rủi ro và năng lực thực tế |
| Đếm retry như thao tác mới | Bóp méo tử số/mẫu số | Dùng transaction logic, idempotency và xử lý kết quả cuối |
| Chỉ có 5 phút error rate | Nhiễu tức thời hoặc bỏ sót lỗi vừa phải kéo dài | Dùng cặp cửa sổ ngắn/dài và các burn rate khác nhau |
| Sao chép ngưỡng 30 ngày cho SLO 7 ngày | Tiêu hao ngân sách lệch mục tiêu cảnh báo | Tính từ cửa sổ SLO và phần ngân sách cần bảo vệ |
| Chỉ xem burn rate toàn dịch vụ | Che lỗi theo provider, region, app version | Theo dõi cohort quan trọng và số lỗi tuyệt đối |
| Bắt buộc số mẫu lớn cho mọi luồng | Bỏ sót giao dịch hiếm nhưng nguy hiểm | Tách luật cho correctness/security và synthetic |
| Không theo dõi telemetry health | Dashboard rỗng có thể bị hiểu là không lỗi | Alert mất dữ liệu, kiểm tra exporter/probe và nguồn độc lập |
| Cộng gộp ngân sách SLO khác đơn vị | Sai kết luận về độ tin cậy | Theo dõi từng SLI/SLO và budget riêng |
| Page trùng fast/slow/cohort | Đánh thức nhiều đội vì cùng một incident | Group/deduplicate/inhibit tại Alertmanager, có owner rõ |
| Alert resolve được coi là hết incident | Backlog, dữ liệu sai và người dùng bị ảnh hưởng vẫn tồn tại | Kiểm tra phục hồi nghiệp vụ, SLI và hành trình thực |
| Dùng burn rate làm severity cố định | Đánh giá sai mức tác động/rủi ro | Kết hợp số người, chức năng, hậu quả, thời gian và policy |

## 14. Bài thực hành: xây chiến lược cảnh báo cho API thanh toán

### 14.1. Dữ liệu giả định

Dịch vụ `checkout` đặt SLO 99,9% thao tác hợp lệ hoàn tất đúng hạn trong 30 ngày. Trong 30 ngày gần nhất có **1.000.000** thao tác hợp lệ. Trước giờ phát sinh sự cố đã ghi nhận **600** thao tác không đạt.

Gần đây:

- Trong 1 giờ, có **12.000** thao tác hợp lệ, **180** thao tác không đạt.
- Trong 5 phút mới nhất, có **1.000** thao tác hợp lệ, **15** thao tác không đạt.
- Một API `GET /health` vẫn trả 200 và CPU dưới 40%.
- 90% thao tác lỗi thuộc nhóm provider B, còn provider A gần như bình thường.
- Hàng đợi callback có một số giao dịch pending quá hạn.

**Yêu cầu:**

1. Tính error budget ban đầu cho 1.000.000 thao tác và ngân sách còn lại nếu 600 thao tác không đạt trước đó **không trùng** các lỗi mới, với giả định tổng 1.000.000 đã bao gồm toàn bộ dữ liệu đang xét.
2. Tính error rate và burn rate trên cửa sổ 1 giờ và 5 phút.
3. Cho biết cặp cửa sổ có vượt 14,4× hay không và tại sao cần kiểm tra thêm số mẫu/cohort.
4. Đề xuất một đường cảnh báo khẩn và một đường xử lý suy giảm kéo dài.
5. Mô tả bốn bước xác minh tác động và hai biện pháp giảm thiểu an toàn.
6. Nêu điều kiện đóng incident, dữ liệu cần cho postmortem và một cải tiến runbook.

### 14.2. Gợi ý lời giải và cách hiểu

**Câu 1:** Với SLO 99,9% trên 1.000.000 thao tác, ngân sách lỗi bằng **1.000 thao tác**. Nếu đã có 600 lỗi trước cửa sổ sự cố, ngân sách còn lại trước sự cố là 400. Nếu cộng thêm **180 lỗi trong giờ vừa qua** và các lỗi này nằm trong cùng tổng 1.000.000 thao tác mà chưa tính trước đó, tổng lỗi là 780 và ngân sách còn **220**. Phải kiểm tra ranh giới thời gian, tránh đếm lỗi của 5 phút mới nhất thêm lần nữa vì **15 lỗi nằm trong 180 lỗi của 1 giờ**.

**Câu 2:**

\[
e_{1h}=\frac{180}{12\,000}=1{,}5\%,\qquad
e_{5m}=\frac{15}{1\,000}=1{,}5\%
\]

\[
r_{1h}=r_{5m}=\frac{0{,}015}{0{,}001}=15\times
\]

**Câu 3:** Cả hai cửa sổ vượt 14,4×, nên **đủ điều kiện theo logic fast burn tham khảo**. Tuy nhiên cần xem timestamps, chất lượng metric, lỗi tập trung provider B, SLI kết quả nghiệp vụ và nguy cơ tính phí trùng trước khi quyết định severity.

**Câu 4:** Fast burn 1h/5m vượt 14,4× định tuyến page; slow burn 6h/30m vượt 6× định tuyến theo mức khẩn đã hiệu chỉnh, có cơ chế gộp cảnh báo cùng incident. Bổ sung rule riêng cho thanh toán sai và mất telemetry.

**Câu 5:** Kiểm tra số giao dịch/khách hàng liên quan, SLI theo provider, traces/logs callback, synthetic và đối soát; cân nhắc rollback cấu hình callback hoặc dừng rollout có kiểm soát, xử lý/replay an toàn với idempotency. Không retry thanh toán mù quáng.

**Câu 6:** Đóng incident khi SLI theo cohort và synthetic qua trong cửa sổ đại diện, lỗi mới không tiếp diễn, các giao dịch pending được xử lý hoặc có owner theo dõi rõ, đối soát không phát hiện kết quả trùng/sai và truyền thông đã cập nhật. Postmortem ghi thời điểm tác động, phát hiện, page, giảm thiểu, phục hồi; bổ sung runbook kiểm tra provider B và backlog.

### 14.3. Câu hỏi mở rộng

Giả sử một dịch vụ khóa học nội bộ chỉ xử lý **3 yêu cầu quan trọng mỗi ngày** và một yêu cầu thất bại. Burn rate theo SLO 99,9% sẽ rất cao. Có nên tự động page theo cùng rule 5 phút/1 giờ với checkout?

**Gợi ý:** Không nên áp dụng máy móc. Cần xem độ tin cậy của phép đo, tầm quan trọng của giao dịch và deadline, dùng synthetic hoặc chỉ số batch phù hợp, thiết kế đường escalation khi một hành động trọng yếu thất bại và không đánh đồng tỷ lệ 33,3% từ 3 mẫu với outage diện rộng.

## 15. Checklist triển khai cảnh báo dựa trên SLO

- [ ] Đã chọn các hành trình trọng yếu từ góc nhìn người dùng và có owner cho từng SLO.
- [ ] SLI có định nghĩa thao tác hợp lệ, `good`, `bad`, deadline và quy tắc retry/pending.
- [ ] SLO có mục tiêu, cửa sổ đo, nguồn dữ liệu, quy tắc ngoại lệ và lịch sử thay đổi.
- [ ] Error budget được tính đúng đơn vị; không nhầm số request lỗi với phút downtime.
- [ ] Dashboard hiển thị cả **SLI**, **error budget remaining**, **burn rate**, **tổng số lỗi** và số lượng thao tác.
- [ ] Có chiến lược cửa sổ ngắn/dài cho lỗi cấp bách và lỗi nhỏ kéo dài, hiệu chỉnh theo SLO thực.
- [ ] Có cách phân nhóm sự cố theo vùng, phiên bản, provider hoặc hành trình quan trọng.
- [ ] Đã kiểm tra dữ liệu ít/mất, counter reset, telemetry delay và điều kiện không có request.
- [ ] Có tuyến riêng cho mất dữ liệu, correctness/security, dữ liệu cũ, giao dịch trùng và capacity.
- [ ] Cảnh báo có ngữ cảnh, owner, dashboard, log/trace, runbook và cơ chế deduplicate.
- [ ] Quy trình incident định nghĩa rõ người quyết định severity, Incident Commander, truyền thông và nhịp cập nhật.
- [ ] Điều kiện khôi phục kiểm tra trải nghiệm và kết quả nghiệp vụ, bao gồm backlog/tác động tồn đọng.
- [ ] Runbook đã được diễn tập với ca lỗi tức thời, suy giảm kéo dài, lỗi ở một cohort và mất telemetry.
- [ ] Sau incident, postmortem xem xét nhiễu, thời gian phát hiện, điểm mù SLI, action item có owner và cách xác minh cải tiến.

## 16. Ghi nhớ

**SLO xác định mức chất lượng mà người dùng cần; error budget lượng hóa phần sai lệch có thể chấp nhận; burn rate cho biết sự sai lệch đang tiêu hao ngân sách nhanh như thế nào.** Kết hợp burn rate trên cửa sổ ngắn và dài giúp phát hiện suy giảm cấp bách lẫn lỗi kéo dài với ít nhiễu hơn ngưỡng kỹ thuật đơn lẻ. Nhưng công thức chỉ có giá trị khi phép đo phản ánh **thành công thực sự**, mẫu số đáng tin và nhóm bị ảnh hưởng không bị che khuất. Cảnh báo tốt dẫn đến một hành động rõ ràng: xác minh tác động, điều phối Incident Command khi cần, giảm thiểu an toàn, thông báo nhất quán và chỉ đóng incident khi trải nghiệm người dùng cùng hậu quả tồn đọng đã được xác nhận khôi phục.
