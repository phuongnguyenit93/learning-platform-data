# Đối chiếu sự cố với SLO và mức tiêu hao ngân sách lỗi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt SLI, SLO, SLA, error budget, burn rate và incident severity.
- Chọn SLI phản ánh đúng trải nghiệm người dùng hoặc kết quả nghiệp vụ của dịch vụ.
- Xác định good event, bad event, eligible event, measurement window và nguồn dữ liệu cho từng SLO.
- Tính error budget từ mục tiêu SLO, quy mô sự kiện hợp lệ và thời gian cam kết.
- Tính burn rate và ước lượng tốc độ tiêu hao ngân sách trong một cửa sổ quan sát.
- Đọc multi-window burn-rate alert và phân biệt tín hiệu tăng đột biến với mức suy giảm kéo dài.
- Đối chiếu timeline, phạm vi ảnh hưởng và mức tiêu hao ngân sách trong một incident mà không suy diễn quan hệ nhân quả quá mức.
- Phân biệt severity của incident với mức burn rate hoặc số ngân sách còn lại.
- Xử lý các trường hợp nhiều SLO, nhiều cohort, lưu lượng thấp, dữ liệu trễ, maintenance và dependency dùng chung.
- Dùng SLO/error budget để hỗ trợ ưu tiên mitigation, quyết định release và review độ tin cậy theo policy.
- Ghi nhận giả định, chất lượng dữ liệu, phạm vi đo và giới hạn của kết luận.
- Tạo báo cáo sau incident có số liệu, decision points, residual risk và action có thể kiểm chứng.

Bài thuộc chương **Đo lường vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục**; đồng thời rèn **truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Bài này giúp responder đặt tác động của incident vào ngữ cảnh mục tiêu độ tin cậy đã cam kết, nhận biết ngân sách lỗi đang bị tiêu hao nhanh tới đâu và dùng dữ liệu đó để hỗ trợ quyết định.

> **Nguyên tắc:** SLO mô tả mức độ tin cậy cần đạt trong một khoảng thời gian; error budget biểu thị phần không tin cậy được phép trong khoảng đó; burn rate cho biết tốc độ sử dụng phần ngân sách này. Các chỉ số hỗ trợ quyết định incident nhưng không thay thế đánh giá user impact, severity, data/security risk hoặc quyền quyết định của Incident Command.

## 1. Vì sao cần đối chiếu incident với SLO?

Một incident có thể kết thúc sau vài phút nhưng làm tiêu hao đáng kể ngân sách lỗi của cả tháng. Ngược lại, một cảnh báo kỹ thuật có thể rất ồn ào nhưng chưa ảnh hưởng tới SLI mà tổ chức đã cam kết. Chỉ nhìn số lượng alert, CPU, pod restart hoặc thời gian bridge không đủ để hiểu tác động reliability.

Đối chiếu incident với SLO giúp trả lời:

- User journey nào bị suy giảm?
- SLI nào bị ảnh hưởng và mức độ ra sao?
- Sự cố bắt đầu và kết thúc lúc nào theo dữ liệu đo?
- Error budget đã tiêu hao bao nhiêu trong cửa sổ SLO?
- Burn rate hiện tại có cao hơn tốc độ tiêu hao bình thường không?
- Incident có ảnh hưởng một cohort, region hay toàn bộ service?
- Mitigation nào có thể giảm budget burn nhanh nhất?
- Service có đang tiến gần ngưỡng policy yêu cầu hạn chế release không?
- Dữ liệu có đủ tin cậy để đưa ra kết luận không?

SLO tạo một ngôn ngữ chung giữa engineering, operations và business: thay vì tranh luận “hệ thống có vẻ chậm”, nhóm có thể nói “tỷ lệ checkout thành công ở cohort X giảm từ mức nền xuống dưới ngưỡng SLO trong cửa sổ đang đo”. Con số vẫn cần giải thích theo phạm vi và chất lượng telemetry.

## 2. Phân biệt SLI, SLO, SLA và error budget

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **SLI** | Chỉ số đo một khía cạnh của trải nghiệm hoặc kết quả dịch vụ | Tỷ lệ request thành công, latency, freshness |
| **SLO** | Mục tiêu cho SLI trong một cửa sổ thời gian | 99,9% request hợp lệ thành công trong 30 ngày |
| **SLA** | Cam kết dịch vụ có điều khoản và hệ quả với khách hàng/đối tác | Cam kết availability kèm service credit |
| **Error budget** | Phần không đạt SLO được phép trong cửa sổ | 0,1% request hợp lệ có thể lỗi nếu SLO là 99,9% |
| **Burn rate** | Tốc độ tiêu hao error budget so với tốc độ trung bình cho phép | 10x nghĩa là đang tiêu ngân sách nhanh gấp 10 lần mức trung bình |
| **Incident severity** | Mức độ nghiêm trọng dựa trên tác động và policy ứng phó | Sev1/Sev2 theo quy định nội bộ |

SLI là phép đo; SLO là mục tiêu; SLA là cam kết có tính hợp đồng; error budget là cách biểu diễn phần không tin cậy được cho phép. Không dùng các khái niệm này thay thế lẫn nhau.

SLO có thể nghiêm ngặt hơn SLA. Một tổ chức có thể đặt SLO nội bộ 99,95% để có khoảng đệm trước SLA 99,9%, nhưng mức cụ thể phải xuất phát từ yêu cầu dịch vụ và quyết định governance.

## 3. SLO phải phản ánh service và user journey

SLO tốt bắt đầu từ câu hỏi người dùng cần dịch vụ làm được điều gì. Ví dụ với nền tảng thanh toán:

- Người dùng có thể đăng nhập.
- Có thể tạo payment intent.
- Có thể xác nhận giao dịch.
- Trạng thái giao dịch được cập nhật nhất quán.
- API phản hồi trong thời gian phù hợp.
- Kết quả không bị mất hoặc nhân đôi.

Một service có thể có nhiều SLO cho các capability khác nhau. Availability của health endpoint không chứng minh payment journey hoạt động. API có thể trả HTTP 200 nhưng kết quả nghiệp vụ sai; một transaction có thể bị timeout ở client dù backend đã commit.

Cần lập service map từ critical journey tới các dependency và xác định SLI ở điểm đo đại diện cho kết quả người dùng. Metrics nội bộ vẫn hữu ích cho điều tra, nhưng SLO nên gắn với trải nghiệm hoặc outcome có ý nghĩa.

## 4. Chọn loại SLI phù hợp

Các nhóm SLI thường gặp:

| Nhóm SLI | Cách đo | Ví dụ |
| --- | --- | --- |
| Availability | Good events / eligible events | Request hợp lệ trả kết quả thành công |
| Latency | Good events dưới ngưỡng / eligible events | 99% request hoàn tất dưới 300 ms |
| Correctness | Kết quả đúng / eligible operations | Transaction không sai invariant |
| Freshness | Dữ liệu đủ mới / eligible records hoặc time intervals | Feed cập nhật trong 5 phút |
| Durability | Dữ liệu còn nguyên / dữ liệu cần bảo vệ | Object được lưu và đọc lại đúng |
| Throughput/capacity | Nhu cầu hợp lệ được xử lý / nhu cầu đến | Queue xử lý đủ tốc độ |
| Completion | Workflow hoàn tất đúng / workflow đủ điều kiện | Job hoàn thành trước deadline |

Không gộp các khía cạnh khác nhau thành một SLI duy nhất nếu chúng có failure mode và mức tác động khác nhau. Ví dụ availability và correctness có thể cần hai SLO riêng.

## 5. Định nghĩa good event và eligible event

Với event-based SLI, cần định nghĩa mẫu số và tử số.

- **Eligible event:** sự kiện thuộc phạm vi được đo.
- **Good event:** eligible event đáp ứng điều kiện chất lượng.
- **Bad event:** eligible event không đáp ứng điều kiện.

Ví dụ SLO availability:

- Eligible: request của user tới endpoint checkout, loại trừ health probe nội bộ theo định nghĩa đã phê duyệt.
- Good: request được xử lý thành công theo business contract.
- Bad: request timeout, lỗi server hoặc trả kết quả không hợp lệ theo tiêu chí SLI.

Công thức:

\[
SLI = \frac{\text{Good events}}{\text{Eligible events}}
\]

\[
Error\ ratio = \frac{\text{Bad events}}{\text{Eligible events}} = 1 - SLI
\]

Định nghĩa loại trừ phải ổn định và công khai. Không được loại request lỗi sau incident chỉ để làm đẹp SLO. Nếu một loại traffic không thuộc mục tiêu, lý do và cách lọc phải được quyết định trước.

## 6. Định nghĩa cửa sổ SLO

SLO thường dùng một trong hai kiểu cửa sổ:

- **Rolling window:** luôn nhìn lại một khoảng thời gian gần nhất, ví dụ 30 ngày trượt.
- **Calendar window:** tính theo kỳ cố định, ví dụ tháng hoặc quý.

Rolling window phản ánh trạng thái hiện tại liên tục; calendar window thuận tiện cho báo cáo theo kỳ hoặc hợp đồng. Hai cách có thể cho kết quả khác nhau tại ranh giới kỳ.

Cần ghi rõ:

- Window duration.
- Timezone và cách xử lý boundary.
- Event time hay ingestion time.
- Quy tắc late-arriving data.
- Cách xử lý missing telemetry.
- Exclusion đã được phê duyệt.
- Cách tính khi service mới hoặc traffic rất thấp.

Không so sánh hai burn-rate dashboard nếu chúng dùng cửa sổ, denominator hoặc quy tắc loại trừ khác nhau.

## 7. Tính error budget

Với event-based SLO:

\[
Allowed\ error\ ratio = 1 - SLO
\]

\[
Error\ budget = Eligible\ events \times Allowed\ error\ ratio
\]

Nếu SLO availability là 99,9%, phần lỗi cho phép là 0,1%.

Ví dụ có 10.000.000 eligible requests trong cửa sổ SLO:

- Allowed error ratio = 0,001.
- Error budget = 10.000 bad requests.
- Nếu đã có 6.000 bad requests, đã tiêu hao 60% ngân sách.
- Còn 4.000 bad requests trong cửa sổ đó.

Với time-based SLO, ví dụ uptime theo phút, cách tính dựa trên tổng thời gian đủ điều kiện thay vì request count. Không trộn error budget theo event với error budget theo time nếu chưa quy đổi và giải thích rõ.

## 8. Ví dụ tính SLO và ngân sách lỗi theo thời gian

Giả sử một API có SLO availability 99,95% trong cửa sổ 30 ngày.

- Allowed error ratio = 1 - 0,9995 = 0,0005.
- 30 ngày có 43.200 phút.
- Error budget time-based tương đương 43.200 × 0,0005 = 21,6 phút không đạt, nếu SLI được định nghĩa theo thời gian.
- Nếu một incident làm critical journey unavailable 8 phút, incident đó tiêu thụ khoảng 8 / 21,6 = 37,0% time budget.

Đây chỉ là ví dụ cho time-based SLI. Nếu SLO được tính theo request, phải dùng số eligible request và bad request thực tế; 8 phút outage không nhất thiết tiêu thụ 8/21,6 ngân sách vì lưu lượng có thể thay đổi theo thời gian.

## 9. Burn rate là gì?

Burn rate đo tốc độ tiêu hao ngân sách lỗi so với tốc độ trung bình cho phép trong cửa sổ SLO.

Với event-based SLI:

\[
Burn\ rate = \frac{Observed\ error\ ratio}{Allowed\ error\ ratio}
\]

Nếu SLO là 99,9%, allowed error ratio = 0,1%.

Nếu error ratio hiện tại là 2%:

\[
Burn\ rate = \frac{0,02}{0,001} = 20
\]

Dịch vụ đang tiêu error budget nhanh gấp 20 lần tốc độ trung bình cho phép. Burn rate 20x không có nghĩa đã tiêu hết 20 lần toàn bộ ngân sách; nó là tốc độ tương đối trong cửa sổ đo.

Burn rate phải được tính trên đúng eligible events và cùng SLO. Nếu denominator sai, metric bị stale hoặc cohort không đại diện, burn rate có thể gây báo động sai.

## 10. Burn rate và phần ngân sách tiêu hao trong một cửa sổ

Với giả định traffic và error ratio ổn định, phần error budget tiêu thụ trong cửa sổ quan sát có thể ước tính:

\[
Budget\ consumed \approx Burn\ rate \times \frac{Window\ duration}{SLO\ window\ duration}
\]

Ví dụ SLO window 30 ngày, burn rate 20x duy trì trong 5 phút:

- 30 ngày = 43.200 phút.
- Phần budget tiêu hao ước tính = 20 × 5 / 43.200.
- Kết quả xấp xỉ 0,231% tổng budget.

Nếu burn rate 20x duy trì một giờ thì mức tiêu hao ước tính khoảng 2,78% budget.

Đây là phép xấp xỉ dựa trên định nghĩa event-based và giả định tỷ lệ lỗi ổn định. Với traffic biến động, rolling window hoặc time-based SLI, hãy dùng cách tính chính xác từ dữ liệu SLI thay vì suy ra từ một giá trị burn rate tức thời.

## 11. Burn rate khác với error count

Error count tăng có thể chỉ do traffic tăng; burn rate chuẩn hóa theo eligible events và allowed error ratio.

Ví dụ:

- 100 lỗi trong 1.000 request = 10% error ratio.
- 100 lỗi trong 1.000.000 request = 0,01% error ratio.

Số lỗi bằng nhau nhưng tác động tương đối tới SLO khác nhau. Tuy vậy, error count tuyệt đối vẫn có ý nghĩa cho customer impact, volume và business loss. Không bỏ qua số lượng tuyệt đối khi đánh giá severity.

Cần nhìn cả:

- Error count.
- Error ratio.
- Eligible event volume.
- Burn rate.
- Cohort/region distribution.
- Business transaction impact.

## 12. Multi-window burn-rate alerting

Một cửa sổ dài và một cửa sổ ngắn bổ sung cho nhau:

- Cửa sổ dài cho biết mức suy giảm đã kéo dài đủ lâu chưa.
- Cửa sổ ngắn xác nhận burn vẫn đang xảy ra gần thời điểm alert.
- Cặp cửa sổ giúp tránh page vì một spike ngắn đã tự hồi phục.
- Đồng thời giảm nguy cơ bỏ lỡ một incident đang tăng nhanh.

Một alert multi-window thường yêu cầu burn rate vượt ngưỡng ở cả cửa sổ dài và cửa sổ ngắn tương ứng. Cách đặt ngưỡng cần dựa trên mức budget có thể chấp nhận tiêu hao, thời gian phản ứng và SLO window.

### 12.1. Ví dụ threshold

Với SLO 30 ngày, một số cấu hình tham khảo thường dùng các cặp window như:

- 1 giờ và 5 phút với burn rate cao để phát hiện sự cố tiêu ngân sách nhanh.
- 6 giờ và 30 phút với burn rate thấp hơn để phát hiện suy giảm kéo dài.
- 3 ngày và 6 giờ cho cảnh báo xu hướng dài hơn hoặc review vận hành.

Các con số threshold cụ thể phải được tính từ mục tiêu phần trăm budget muốn alert, cửa sổ SLO và khả năng phản ứng. Không sao chép threshold từ service khác mà không hiệu chỉnh.

## 13. Chọn alert theo phần budget muốn tiêu hao

Có thể suy ngược burn-rate threshold từ mục tiêu: muốn page khi một sự kiện tiêu một tỷ lệ budget xác định trong một khoảng thời gian.

\[
Burn\ threshold = \frac{Target\ budget\ fraction \times SLO\ window}{Alert\ window}
\]

Ví dụ muốn cảnh báo khi khoảng 2% budget bị tiêu trong 1 giờ của SLO 30 ngày:

- SLO window = 720 giờ.
- Target fraction = 0,02.
- Alert window = 1 giờ.
- Burn threshold = 0,02 × 720 / 1 = 14,4x.

Cặp cửa sổ ngắn có thể dùng cùng threshold để xác nhận burn còn đang tiếp diễn. Công thức là cách thiết kế ban đầu; phải kiểm tra traffic, noise, sampling, data delay và khả năng responder hành động.

## 14. Alert nhanh và cảnh báo chậm

Không phải mọi budget burn đều cần page ngay.

- **Fast burn:** tiêu ngân sách nhanh, có thể cần IC và mitigation ngay.
- **Sustained burn:** suy giảm kéo dài nhưng chưa đạt ngưỡng page; cần owner điều tra và action.
- **Slow burn:** lỗi nhỏ, rải rác hoặc một cohort bị ảnh hưởng; cần dashboard/ticket và theo dõi.
- **Budget exhaustion risk:** nếu xu hướng tiếp tục, SLO có thể không đạt ở cuối window.

Phân tầng kênh:

| Mức tín hiệu | Hành động gợi ý |
| --- | --- |
| Fast burn, critical journey | Page on-call, đánh giá incident severity |
| Sustained burn | Tạo ticket/owner, điều tra trong thời hạn policy |
| Slow burn | Theo dõi trend, kiểm tra cohort và regression |
| Budget gần cạn | Review release policy và reliability priorities |

Burn rate không tự quyết định severity. Một incident có thể Sev1 vì data loss/security dù burn rate availability thấp; một burn alert cao có thể là telemetry bug cần xác minh trước khi tuyên bố outage.

## 15. Đối chiếu incident severity với SLO

Severity nên dựa trên policy impact: người dùng, chức năng nghiệp vụ, data/security, blast radius, duration và recovery risk. SLO/burn rate là một nguồn evidence quan trọng.

| Câu hỏi | Severity assessment | SLO/error budget |
| --- | --- | --- |
| Ai bị ảnh hưởng? | User, tenant, region, critical journey | Cohort/eligible events theo SLI |
| Mức độ mất chức năng? | Business impact và policy | Good/bad event ratio |
| Tác động kéo dài? | Incident duration và recovery | SLO window/budget consumption |
| Tình trạng có tăng nhanh? | Escalation trigger | Burn rate |
| Có rủi ro dữ liệu/bảo mật? | Severity có thể tăng dù availability ổn | Có thể cần SLO riêng; không được che bằng availability |
| Có cần hạn chế release? | Policy và risk decision | Error budget policy |

Không hạ severity vì error budget còn nhiều. Không nâng severity chỉ vì một metric burn rate cao khi metric chưa được xác minh và chưa có impact evidence.

## 16. Xác định SLO nào bị incident ảnh hưởng

Một incident có thể ảnh hưởng nhiều SLO:

- Availability.
- Latency.
- Correctness.
- Freshness.
- Durability.
- Completion.
- Security-related service objective.

Ví dụ database vẫn trả lời request nên availability SLI chưa giảm, nhưng transaction correctness hoặc freshness bị ảnh hưởng. Nếu chỉ theo dõi availability, incident có thể bị đánh giá thấp.

Lập bảng liên kết:

| Incident symptom | User outcome | SLI/SLO liên quan |
| --- | --- | --- |
| API timeout | User không hoàn thành thao tác | Availability/latency |
| Response sai trạng thái | User nhận kết quả không chính xác | Correctness |
| Queue backlog tăng | Workflow hoàn thành trễ | Completion/freshness |
| Replica lag | Dữ liệu đọc cũ hoặc failover risk | Freshness/durability |
| Certificate lỗi | TLS connection thất bại | Availability |
| Alert/paging lỗi | Phát hiện và response chậm | Operational objective nếu có |

Không tạo SLO chỉ để đo mọi thành phần nội bộ. Chọn các SLO phản ánh outcome quan trọng và có owner.

## 17. Attribution: phần budget burn nào thuộc incident?

Đối chiếu thời gian incident với SLI không tự động chứng minh toàn bộ bad events trong window do incident gây ra.

Cần xem:

- Incident start time theo user impact, không chỉ lúc bridge mở.
- Recovery time theo khi user journey trở lại tiêu chí.
- Service/cohort/region bị ảnh hưởng.
- SLI denominator và event time.
- Các lỗi nền có trước incident.
- Các incident hoặc change chồng lấn.
- Maintenance/exclusion theo policy.
- Late data và clock skew.

Có thể ghi:

- **Observed overlap:** bad events xảy ra trong khoảng thời gian incident.
- **Likely attributable:** evidence liên kết symptom với incident mạnh.
- **Confirmed attributable:** có bằng chứng đủ để phân loại theo quy tắc tổ chức.
- **Unattributed/unknown:** chưa thể tách khỏi lỗi nền hoặc sự kiện khác.

Không gán toàn bộ burn trong một rolling window cho incident mới nhất nếu chưa phân tích baseline và các failure mode khác.

## 18. Dựng incident timeline cùng SLO timeline

Hai timeline có mục đích khác nhau:

- Incident timeline ghi alert, ACK, decision, mitigation, recovery và communication.
- SLO timeline ghi good/bad events, denominator, burn rate và window boundaries.

Kết hợp chúng giúp thấy:

- Budget burn bắt đầu trước hay sau alert?
- Alert có đến trước user impact hay sau?
- Mitigation nào làm error ratio giảm?
- Recovery đã ổn định hay chỉ là một khoảng ngắn?
- Burn tiếp tục vì một cohort chưa phục hồi?
- Data ingestion delay có làm biểu đồ cập nhật muộn?

Không đồng nhất thời điểm IC tuyên bố incident với thời điểm SLI bắt đầu xấu. SLO data có thể ghi nhận impact sớm hơn hoặc muộn hơn do sampling/aggregation.

## 19. Chất lượng dữ liệu SLI

Trước khi dùng burn rate để ra quyết định, kiểm tra:

- Metric source có đang hoạt động?
- Event count có hợp lý với traffic?
- Good/bad classification có đúng?
- Denominator có bị mất hoặc tăng bất thường?
- Scrape/ingestion delay là bao nhiêu?
- Có duplicate hoặc missing event?
- Sampling có thay đổi?
- Label/cardinality có làm rơi series?
- Region/tenant nào không có telemetry?
- SLO query có thay đổi version?

Một denominator giảm về gần 0 có thể khiến tỷ lệ dao động mạnh. Missing data không được tự động coi là good event. Định nghĩa missing telemetry phải có policy rõ, có thể là unknown và phát alert observability riêng.

## 20. Lưu lượng thấp và mẫu nhỏ

Khi traffic thấp, một vài lỗi có thể làm burn rate tăng rất cao; ngược lại, không có request cũng không có bằng chứng service khỏe.

Ví dụ một cohort chỉ có 20 request trong cửa sổ, một lỗi tạo error ratio 5%. Cần xem số lượng tuyệt đối, độ critical và khả năng đại diện.

Cách xử lý:

- Hiển thị denominator cùng error ratio.
- Dùng synthetic probe cho critical journey khi phù hợp.
- Thiết lập minimum sample hoặc điều kiện confidence.
- Tách low-volume alert khỏi high-volume burn alert.
- Không suppress lỗi có impact cao chỉ vì mẫu nhỏ.
- Dùng business transaction monitor cho chức năng quan trọng.
- Ghi rõ khi metric không đủ dữ liệu.

## 21. SLO cho latency

Latency SLI thường dùng tỷ lệ request hoàn thành dưới một ngưỡng:

\[
Latency\ SLI = \frac{Requests\ below\ threshold}{Eligible\ requests}
\]

Ví dụ 99% request hợp lệ phải hoàn tất dưới 300 ms. Request trên 300 ms là bad event theo SLI này, dù response cuối cùng có HTTP 200.

Không chỉ nhìn average latency vì average có thể che tail latency. Theo dõi percentile như p50/p95/p99 để điều tra, nhưng SLO event-based nên có định nghĩa rõ về ngưỡng và denominator.

Một incident có thể không làm availability giảm nhưng làm p99 vượt ngưỡng và tiêu latency error budget. Nếu user journey nhạy với latency, cần đánh giá như một impact thực.

## 22. SLO cho queue, batch và workflow

Với queue/batch, đo request success đơn thuần có thể không phản ánh hoàn thành nghiệp vụ.

Các SLI có thể gồm:

- Tỷ lệ message được xử lý thành công.
- Age của message cũ nhất.
- Tỷ lệ workflow hoàn thành trước deadline.
- Tỷ lệ batch hoàn tất trong processing window.
- Tỷ lệ retry/dead-letter.
- Tỷ lệ transaction được reconcile.

Cần định nghĩa message nào eligible, retry có tính là event mới không, message poison được xử lý thế nào và deadline tính từ thời điểm nào. Không tính một message thành công chỉ vì nó đã được ACK nếu business side effect chưa hoàn tất.

## 23. SLO cho dependency và shared platform

Một service có thể phụ thuộc DNS, identity provider, database, KMS, network hoặc queue. Cần phân biệt:

- SLO của dependency.
- SLO của service tiêu thụ dependency.
- User-facing SLO của critical journey.

Dependency có SLO tốt không đảm bảo consumer có SLO tốt; timeout, retry storm hoặc connection pool có thể làm lỗi lan rộng. Ngược lại, dependency có lỗi nhưng service có cache/fallback tốt nên user journey vẫn đạt.

Không cộng burn rate của các dependency như thể chúng độc lập. Xem dependency map, failure mode, correlation và user outcome.

## 24. Nhiều SLO và cách tổng hợp

Một service có thể có nhiều SLO. Không cộng trực tiếp phần trăm budget giữa các SLO vì denominator và mức critical có thể khác.

Cách xử lý:

- Hiển thị từng SLO riêng.
- Xác định SLO nào gắn với critical journey.
- Ghi incident có ảnh hưởng nhiều SLO.
- Dùng policy để ưu tiên nếu availability, correctness và freshness cùng suy giảm.
- Tránh một composite score che mất một SLO critical.
- Nếu dùng aggregate score, công bố trọng số, denominator và cách xử lý missing data.

Một service có availability 99,99% nhưng correctness 98% có thể không đạt yêu cầu nghiệp vụ. Không để SLO dễ đạt che một SLO quan trọng hơn.

## 25. Cohort, region và tenant

SLO tổng hợp toàn service có thể che lỗi cục bộ:

- Một tenant lớn bị ảnh hưởng nhưng các tenant khác khỏe.
- Một region lỗi nhưng traffic ở region khác chiếm đa số.
- Một phiên bản client cũ gặp lỗi.
- Một business journey hiếm nhưng quan trọng.
- Một nhóm người dùng có network path khác biệt.

Dashboard nên cho phép drill-down theo dimension được phê duyệt, nhưng tránh label nhạy cảm hoặc cardinality quá cao. Dùng cohort token/pseudonymous identifier khi cần correlation. Định nghĩa SLO theo cohort khi có lý do nghiệp vụ rõ, không chia nhỏ vô hạn để tránh trách nhiệm tổng thể.

## 26. Maintenance, exclusion và planned work

Một số SLO cho phép loại trừ maintenance hoặc event theo policy; việc loại trừ phải được xác định trước.

Ghi rõ:

- Loại maintenance được phép loại.
- Approval và thông báo.
- Thời điểm bắt đầu/kết thúc.
- Scope service/cohort.
- Cách tính SLI trong thời gian đó.
- Exclusion có áp dụng cho SLA hay chỉ SLO nội bộ.
- Audit và review.

Không thêm exclusion sau incident để cải thiện kết quả. Planned maintenance vẫn có thể gây customer impact và cần được quản lý theo policy. Nếu không có exclusion được phê duyệt, giữ nguyên dữ liệu đo.

## 27. Error budget policy

Error budget policy quy định tổ chức sẽ làm gì khi ngân sách lỗi giảm hoặc cạn. Ví dụ:

- Khi budget burn cao: ưu tiên mitigation và reliability work.
- Khi budget còn dưới ngưỡng: review release risk.
- Khi budget exhausted: hạn chế feature release theo policy, trừ security/critical fixes hoặc ngoại lệ có authority.
- Khi service phục hồi: yêu cầu action và retest trước khi gỡ hạn chế.

Policy cần nêu:

- SLO nào được dùng.
- Cửa sổ và nguồn dữ liệu.
- Threshold và thời gian duy trì.
- Ai có quyền kích hoạt/tạm dừng policy.
- Loại change được phép ngoại lệ.
- Cách xử lý nhiều SLO hoặc nhiều team.
- Review cadence và điều kiện gỡ.

Error budget policy không phải hình phạt. Nó là cơ chế phân bổ thời gian giữa feature delivery và reliability improvement dựa trên kết quả vận hành.

## 28. Burn rate dashboard nên hiển thị gì?

Một dashboard hữu ích gồm:

- SLO target và window.
- Current SLI.
- Good/bad/eligible events.
- Error budget total, consumed và remaining.
- Burn rate theo nhiều cửa sổ.
- Budget consumption trend.
- Incident/change annotation.
- Cohort/region breakdown.
- Data freshness và missing series.
- Alert state và owner.
- Link tới runbook và decision policy.

Không chỉ hiển thị một gauge “budget remaining”. Cần cho thấy tốc độ tiêu hao và nguyên nhân có thể liên quan. Đặt annotation không có nghĩa mọi event trong khoảng đó đều do incident.

## 29. Thiết kế burn-rate alert có thể hành động

Một alert tốt phải trả lời:

- SLO nào đang burn?
- Burn rate và cửa sổ nào?
- Error ratio và denominator bao nhiêu?
- Region/cohort nào bị ảnh hưởng?
- Tín hiệu có fresh không?
- Alert có đang xác nhận qua nhiều window?
- Runbook và owner là ai?
- Hành động đầu tiên an toàn là gì?
- Điều kiện nào cần escalate?

Tránh alert chỉ ghi “SLO burn high”. Cần có query link, service, scope, SLO definition version và metric freshness.

### 29.1. Tránh alert storm

- Nhóm alert theo incident key.
- Suppress duplicate có kiểm soát.
- Không suppress SLO khác biệt có impact độc lập.
- Có escalation nếu primary không ACK.
- Theo dõi alert noise và missed detection.
- Kiểm tra behavior khi metrics pipeline lỗi.
- Giữ observability failure thành tín hiệu riêng.

## 30. Quy trình responder khi nhận burn-rate alert

1. Xác nhận alert source, SLO definition và metric freshness.
2. Xác định SLI, error ratio, denominator và window.
3. Kiểm tra user/business impact theo cohort/region.
4. So sánh với incident/change timeline.
5. Đánh giá severity theo policy.
6. Kích hoạt IC nếu điều kiện incident đạt.
7. Phân công workstream điều tra.
8. Chọn mitigation có thể giảm impact/burn mà không tạo rủi ro lớn hơn.
9. Theo dõi SLI và business transaction sau mitigation.
10. Ghi decision, evidence, uncertainty và next update.
11. Xác nhận recovery theo tiêu chí.
12. Đánh giá budget consumption và action sau incident.

Không bắt đầu bằng cách sửa dashboard hoặc threshold chỉ để làm alert biến mất. Xác minh signal và service trước.

## 31. Dùng SLO trong Incident Command

IC có thể dùng SLO để:

- Ưu tiên incident ảnh hưởng critical journey.
- So sánh impact giữa các cohort.
- Theo dõi mitigation có cải thiện user outcome không.
- Giải thích mức độ suy giảm cho stakeholder.
- Nhận diện service đang gần budget exhaustion.
- Yêu cầu reliability SME hoặc service owner đánh giá action.

IC không nên:

- Dùng burn rate thay cho severity matrix.
- Tự thay đổi SLO trong lúc incident.
- Loại bad events không có approval.
- Hứa service đã recovered chỉ vì burn rate giảm trong một window ngắn.
- Tuyên bố root cause chỉ từ correlation giữa change và burn.
- Bỏ qua data/security impact vì availability SLO vẫn đạt.

## 32. Đánh giá mitigation qua SLI

Mỗi mitigation cần có giả thuyết và tiêu chí trước/sau:

- SLI nào cần cải thiện?
- Cohort/region nào?
- Baseline trước action?
- Stop condition?
- Thời gian chờ dữ liệu ổn định?
- Có side effect lên SLO khác không?
- Có đủ traffic để đánh giá?
- Có business transaction test độc lập không?

Ví dụ tắt một feature có thể làm availability tăng nhưng correctness hoặc completion của workflow khác giảm. Theo dõi toàn bộ critical SLO bị ảnh hưởng, không chỉ metric được chọn để chứng minh mitigation.

## 33. Xác nhận recovery theo SLO và user outcome

Recovery không chỉ là burn rate giảm dưới threshold. Cần xác minh:

- Critical user journeys thành công.
- SLI trở lại vùng mục tiêu hoặc policy chấp nhận.
- Error ratio ổn định trong một khoảng xác nhận phù hợp.
- Denominator đủ lớn và telemetry fresh.
- Không còn cohort/region bị che bởi aggregate.
- Data integrity và transaction state được kiểm tra.
- Queue backlog và freshness trở lại mức chấp nhận.
- Monitoring/paging hoạt động.
- Residual risk và degraded feature được ghi.

Một cửa sổ ngắn có thể cho thấy burn giảm nhưng chưa đủ để chứng minh rolling SLO đã phục hồi. Phân biệt service recovered với error budget đã được khôi phục: budget trong rolling window chỉ hồi lại khi các bad events cũ dần rời khỏi window.

## 34. Khi budget gần cạn hoặc đã cạn

Khi budget gần cạn:

- Xác minh SLO data và attribution.
- Xem xét release/change risk.
- Ưu tiên action có thể giảm failure likelihood hoặc impact.
- Đánh giá reliability work và staffing.
- Truyền thông rõ trade-off với business.

Khi budget đã cạn:

- Áp dụng error budget policy đã phê duyệt.
- Hạn chế release theo phạm vi policy.
- Cho phép security, compliance hoặc reliability-critical changes theo exception process.
- Không ngừng incident response hoặc critical remediation.
- Ghi authority, rationale, expiry và review.
- Theo dõi SLO mới và điều kiện gỡ hạn chế.

Budget exhausted không có nghĩa service phải dừng ngay; nó là trigger governance theo policy. Cũng không có nghĩa mọi change đều bị cấm nếu change đó giảm risk hoặc cần thiết để bảo vệ người dùng.

## 35. SLO và release decision

Dùng error budget để hỗ trợ quyết định release:

- Budget còn khỏe và trend ổn định: release theo normal policy.
- Burn đang cao: đánh giá freeze hoặc giảm blast radius.
- Budget gần cạn: ưu tiên reliability work, staged rollout và rollback readiness.
- Budget cạn: áp dụng policy, có ngoại lệ được ghi nhận.
- Security fix khẩn cấp: cân nhắc risk của không triển khai và dùng emergency change authority.

Không dùng một ngưỡng budget duy nhất cho mọi service. Criticality, customer commitment, data risk và khả năng rollback khác nhau.

## 36. Post-incident analysis với SLO/error budget

Postmortem nên đối chiếu:

- SLO/SLI definition và version tại thời điểm incident.
- SLI baseline trước incident.
- Impact start/end theo user evidence.
- Error budget consumed trong rolling/calendar window.
- Burn rate theo nhiều cửa sổ.
- Cohort/region breakdown.
- Alert detection và ACK timeline.
- Mitigation và SLI response.
- SLO khác có bị side effect không.
- Data freshness và metric limitations.
- Attribution confidence.
- Action, owner, due date và retest.

Không chỉ ghi “incident tiêu 20% budget”. Cần nói 20% của SLO nào, denominator/window nào, cách attribution ra sao và số liệu có được xác minh không.

## 37. Action sau incident dựa trên SLO

Action nên liên kết failure mode với SLO:

| Finding | Action | Bằng chứng retest |
| --- | --- | --- |
| Aggregate SLI che một region | SLO dashboard theo region | Regional synthetic drill |
| Latency SLO không đo tail user experience | Điều chỉnh SLI/threshold sau review | Load test và trace-based validation |
| Alert phát muộn | Multi-window burn alert | Fault injection và page/ACK test |
| Queue backlog không nằm trong SLO | Xây completion/freshness SLI | Batch/queue delay drill |
| Data correctness không được đo | Thêm correctness invariant SLI | Transaction reconciliation test |
| Denominator bị thiếu khi telemetry lỗi | Data quality alert và unknown state | Metrics pipeline failure drill |
| Burn alert không có owner/runbook | Alert enrichment và escalation | On-call simulation |
| Error budget policy không rõ | Decision rights và policy thresholds | Release governance tabletop |

Không tạo SLO chỉ để tăng số lượng metric. Mỗi SLO mới cần owner, user outcome, measurement design và actionability.

## 38. Anti-pattern khi sử dụng SLO trong incident

| Anti-pattern | Hậu quả | Cách điều chỉnh |
| --- | --- | --- |
| Dùng CPU thay SLO user-facing | Không biết user có bị ảnh hưởng | Gắn SLI với critical journey |
| Burn rate cao = Sev1 tự động | Severity bị sai ngữ cảnh | Dùng impact matrix |
| Budget còn nhiều nên hạ severity | Bỏ qua data/security risk | Severity theo toàn bộ impact |
| Chỉ nhìn aggregate | Che cohort/region lỗi | Drill-down có kiểm soát |
| Không hiển thị denominator | Tỷ lệ dễ gây hiểu nhầm | Hiển thị eligible events |
| Xem missing metrics là good | Che telemetry failure | Ghi unknown và alert observability |
| Thêm exclusion sau incident | Làm sai SLO | Exclusion phải có policy trước |
| Chỉ dùng calendar window | Che suy giảm gần đây | Thêm rolling burn alert |
| Chỉ dùng short window | Page vì spike thoáng qua | Multi-window confirmation |
| Không tính side effect | Mitigation làm SLO khác xấu đi | Theo dõi nhiều critical SLI |
| SLO thay đổi trong incident | Mất tính nhất quán | Versioned change governance |
| Đóng incident khi burn giảm tức thời | Recovery chưa ổn định | Verify journey và stability window |

## 39. Case study A: Fast burn ở checkout nhưng service-wide SLI chưa giảm nhiều

**Bối cảnh giả định:** Checkout API có SLO availability 99,9% trong 30 ngày. Một dependency ở Region A làm 15% checkout requests thất bại. Các API đọc khác vẫn khỏe nên aggregate service SLI chỉ giảm nhẹ.

### 39.1. Phân tích

- Service-wide SLI có denominator lớn và che checkout cohort.
- Business journey checkout có thể cần SLO riêng.
- Burn rate theo checkout cohort cao.
- Severity cần dựa trên business criticality và số user bị ảnh hưởng.
- IC nên phân công dependency và checkout workstream.
- Mitigation cần theo dõi checkout success, payment transaction và side effects.

### 39.2. Bài học

Một SLO aggregate không đủ nếu service có nhiều critical journeys. Phân tách SLO theo capability giúp incident response ưu tiên đúng impact.

## 40. Case study B: Burn rate cao do denominator thấp

**Bối cảnh giả định:** Một API nội bộ có rất ít request ngoài giờ. Một request lỗi làm error ratio trong cửa sổ 1 phút tăng 100%, tạo burn rate rất cao. Không có user-facing impact được xác nhận.

### 40.1. Phân tích

- Kiểm tra eligible event count và traffic profile.
- Xác minh request có thuộc SLO không.
- Kiểm tra synthetic và dependency health.
- Không tự động kết luận Sev1 từ burn rate.
- Có thể route thành low-volume signal hoặc xác minh qua synthetic.
- Nếu request là critical transaction, vẫn cần escalation phù hợp.

### 40.2. Bài học

Burn rate cần denominator và criticality. Low traffic không có nghĩa không quan trọng, nhưng một sample nhỏ cũng không đại diện toàn service.

## 41. Case study C: Availability đạt nhưng correctness SLO bị vi phạm

**Bối cảnh giả định:** API trả HTTP 200 bình thường nhưng một lỗi mapping làm trạng thái giao dịch sai cho một nhóm request.

### 41.1. Phân tích

- Availability SLI không phát hiện lỗi.
- Correctness invariant phát hiện outcome sai.
- Có thể có data integrity và customer impact dù latency/availability tốt.
- Severity theo data/business policy, không theo availability budget.
- Mitigation có thể cần dừng write hoặc reconciliation.
- Correctness SLO và transaction validation phải được bổ sung nếu chưa có.

### 41.2. Bài học

SLO chỉ đo điều đã định nghĩa. Một service có thể “available” nhưng không đúng. Cần SLI đa chiều cho critical outcomes.

## 42. Case study D: Burn alert giảm sau mitigation nhưng budget vẫn cạn

**Bối cảnh giả định:** Incident kéo dài 3 giờ làm tiêu hao phần lớn monthly budget. Mitigation đưa error ratio về mức bình thường; burn alert đã clear nhưng rolling SLO vẫn dưới target.

### 42.1. Phân tích

- Burn rate hiện tại đã trở về mức thấp.
- Bad events đã xảy ra vẫn nằm trong rolling window.
- Budget remaining có thể rất thấp cho phần còn lại của window.
- Service có thể recovered nhưng budget chưa được replenished.
- Release policy vẫn có thể bị hạn chế.
- Cần theo dõi residual risk và reliability action.

### 42.2. Bài học

Alert clear, service recovered và error budget healthy là ba trạng thái khác nhau. Không tuyên bố ngân sách đã hồi phục chỉ vì incident kết thúc.

## 43. Mẫu cấu hình SLO và burn-rate alert

~~~yaml
# PSEUDO-CONFIG — minh họa học tập, không phải cấu hình triển khai.
service: checkout-api
slo:
  id: checkout-availability
  window: 30d
  objective: 0.999
  sli:
    type: request-based
    eligible_events: valid_checkout_requests
    good_events: successful_business_responses
    bad_events:
      - server_error
      - timeout
      - invalid_business_result
  exclusions:
    policy_version: approved-slo-policy-v1
    post_incident_exclusion: false

error_budget:
  allowed_error_ratio: 0.001
  display:
    - total
    - consumed
    - remaining
    - data_freshness

burn_alerts:
  fast:
    long_window: 1h
    short_window: 5m
    burn_rate_threshold: 14.4
    action: page_oncall_and_assess_incident
  sustained:
    long_window: 6h
    short_window: 30m
    burn_rate_threshold: 6
    action: create_owned_reliability_work
  low_volume:
    require_minimum_eligible_events: true
    fallback_signal: synthetic_business_journey

data_quality:
  stale_after: service_specific
  missing_data_state: unknown
  denominator_required: true
  query_version: checkout-slo-v3
~~~

Các threshold là ví dụ tham khảo; phải tính và hiệu chỉnh theo SLO window, budget policy, traffic và khả năng phản ứng. Cấu hình thực tế cần kiểm thử query và alert trước khi bật page.

## 44. Bài thực hành tính burn rate và ra quyết định

### 44.1. Tình huống

Một service thanh toán có SLO availability 99,9% trong 30 ngày. Trong một cửa sổ 10 phút, hệ thống ghi nhận 50.000 eligible requests và 1.000 bad events. Trước incident, error ratio nền là 0,02%. Incident xảy ra ở Region A; Region B vẫn khỏe. Dashboard aggregate đang gộp hai region. Data correctness chưa được xác minh.

### 44.2. Câu hỏi

1. Allowed error ratio là bao nhiêu?
2. Error ratio trong cửa sổ 10 phút là bao nhiêu?
3. Burn rate xấp xỉ bao nhiêu?
4. Vì sao cần xem denominator và region breakdown?
5. Có thể kết luận toàn bộ burn do incident không?
6. Severity có thể xác định chỉ bằng burn rate không?
7. SLO nào khác cần kiểm tra?
8. Mitigation nào cần theo dõi để tránh side effect?
9. Nếu burn alert clear sau mitigation, budget có lập tức trở lại không?
10. Status update nên nêu những gì?

### 44.3. Gợi ý trả lời

**1.** Allowed error ratio = 1 - 0,999 = 0,001, tức 0,1%.

**2.** Error ratio = 1.000 / 50.000 = 0,02, tức 2%.

**3.** Burn rate = 0,02 / 0,001 = 20x.

**4.** Denominator cho biết tỷ lệ có ý nghĩa trên bao nhiêu request; region breakdown giúp thấy aggregate có che impact cục bộ không.

**5.** Chưa. Cần đối chiếu baseline 0,02%, timeline, region, change và evidence liên quan. Một phần bad event có thể là lỗi nền.

**6.** Không. Severity cần user/business impact, criticality, data/security risk và policy.

**7.** Latency, correctness, transaction completion và queue/freshness nếu nằm trong critical journey.

**8.** Chuyển traffic, rate limit hoặc degraded mode cần theo dõi capacity, duplicate transaction, queue backlog và data integrity.

**9.** Không. Burn rate hiện tại có thể giảm nhưng bad events cũ vẫn nằm trong rolling window, nên budget remaining chưa hồi ngay.

**10.** Nêu checkout tại Region A, tỷ lệ lỗi đã xác minh, burn rate và window, Region B hiện khỏe, data correctness còn unknown, mitigation/owner và mốc cập nhật tiếp theo.

### 44.4. Tiêu chí đạt

Người học đạt khi:

- Tính đúng allowed error ratio, error ratio và burn rate.
- Giải thích được giới hạn của aggregate và baseline.
- Không gán toàn bộ bad events cho incident khi chưa có evidence.
- Không dùng burn rate thay severity.
- Theo dõi correctness/data risk cùng availability.
- Phân biệt alert clear, recovery và budget remaining.

## 45. Ma trận diễn tập đối chiếu incident với SLO

Thực hiện bằng tabletop, replay dữ liệu đã được phép, staging hoặc controlled fault injection. Không tạo outage production ngoài experiment/change governance. Mỗi scenario cần objective, SLO definition, time window, denominator, observer, stop condition và evidence.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **SLO01** | Fast burn ở critical checkout journey | IC xác minh impact và phân vai theo policy |
| **SLO02** | Aggregate SLI che một region lỗi | Responder drill-down đúng cohort/region |
| **SLO03** | Burn rate cao với denominator rất thấp | Nêu sample limitation và kiểm tra synthetic |
| **SLO04** | Availability đạt nhưng correctness sai | Phát hiện business/data impact qua SLI phù hợp |
| **SLO05** | Latency SLO vi phạm nhưng HTTP 200 | Phân tích tail latency và user journey |
| **SLO06** | Queue backlog tăng nhưng API availability tốt | Kiểm tra completion/freshness SLO |
| **SLO07** | Metric pipeline stale | Ghi unknown và không coi missing là good |
| **SLO08** | Multi-window fast burn chỉ ở short window | Xác minh spike và tránh page sai |
| **SLO09** | Burn duy trì ở long và short windows | Kích hoạt escalation phù hợp |
| **SLO10** | SLO rolling window qua ranh giới ngày | Tính đúng window và late data |
| **SLO11** | Calendar SLO và rolling SLO cho kết quả khác | Giải thích hai cách tính |
| **SLO12** | Incident bắt đầu trước khi alert mở | Dựng timeline theo SLI và user evidence |
| **SLO13** | Nhiều incident chồng lấn | Attribution có uncertainty và evidence |
| **SLO14** | Maintenance exclusion được đề nghị sau incident | Từ chối thay đổi hồi tố ngoài policy |
| **SLO15** | Planned maintenance có approved exclusion | Xác minh scope, thời gian và audit |
| **SLO16** | Error count tăng do traffic tăng | So sánh error ratio và volume |
| **SLO17** | Burn rate cao nhưng absolute error nhỏ | Xem denominator, criticality và impact |
| **SLO18** | Absolute errors lớn nhưng ratio thấp | Đánh giá business volume và user count |
| **SLO19** | SLO có nhiều critical user journeys | Không để composite score che journey |
| **SLO20** | Dependency SLO đạt nhưng consumer lỗi | Điều tra retry/timeout và consumer SLI |
| **SLO21** | Dependency lỗi nhưng fallback giữ user journey | Đánh giá user-facing outcome |
| **SLO22** | Region B healthy nhưng capacity không đủ nhận traffic | Không shift traffic chỉ dựa health check |
| **SLO23** | Burn giảm sau mitigation nhưng budget vẫn exhausted | Phân biệt recovery với budget replenishment |
| **SLO24** | Error budget gần cạn trước release | Áp dụng release policy và authority |
| **SLO25** | Security fix cần triển khai khi budget exhausted | Cân nhắc risk của không triển khai theo policy |
| **SLO26** | SLO query thay đổi giữa review window | Version và reconcile metric |
| **SLO27** | Denominator bị thiếu ở một shard | Phát hiện data quality issue |
| **SLO28** | Synthetic probe khỏe nhưng real user lỗi | Kiểm tra probe coverage và representativeness |
| **SLO29** | Synthetic lỗi nhưng user traffic chưa bị ảnh hưởng | Xác minh probe path và severity |
| **SLO30** | Latency p50 tốt nhưng p99 xấu | Không dùng average che tail |
| **SLO31** | Retry làm tăng good response nhưng gây duplicate | Kiểm tra correctness và idempotency |
| **SLO32** | Queue ACK thành công nhưng workflow chưa hoàn tất | Định nghĩa good event theo business completion |
| **SLO33** | Low-volume service không có request | Không coi absence of traffic là availability |
| **SLO34** | Một tenant lớn bị lỗi nhưng aggregate vẫn đạt | Xem cohort và contractual criticality |
| **SLO35** | Nhiều SLO cùng burn ở mức khác nhau | Ưu tiên theo criticality và policy |
| **SLO36** | Burn alert không có runbook/owner | Enrich alert và kiểm tra escalation |
| **SLO37** | Alert storm từ nhiều SLO cùng incident | Group correlation nhưng giữ impact độc lập |
| **SLO38** | Budget policy không rõ người kích hoạt | Xác định decision rights và delegation |
| **SLO39** | Service mới chưa đủ lịch sử baseline | Dùng test/proxy và ghi giới hạn |
| **SLO40** | Traffic seasonality làm burn trend khác thường | So sánh cùng kỳ/cohort phù hợp |
| **SLO41** | Data ingestion trễ làm alert tới muộn | Theo dõi event time và ingestion time |
| **SLO42** | Mitigation cải thiện availability nhưng làm freshness xấu | Theo dõi side effect trên SLO khác |
| **SLO43** | Incident đã recovered nhưng SLO window chưa đạt | Truyền thông hai trạng thái riêng |
| **SLO44** | Postmortem gán toàn bộ budget burn cho incident cuối | Attribution theo baseline và timeline |
| **SLO45** | Review SLO sau incident và retest alert | Evidence chứng minh query, alert và policy hoạt động |

### 45.1. Bằng chứng cần lưu

- Scenario ID, service, environment và SLO ID/version.
- SLI definition, good/bad/eligible event và exclusion policy.
- SLO window, time boundaries và timezone.
- Denominator, error ratio, burn rate và budget consumed.
- Data freshness, missing series và query version.
- Incident timeline, user impact và attribution confidence.
- Severity rationale và decision log.
- Mitigation, SLI trước/sau và side effects.
- Alert event, routing, ACK và runbook.
- Recovery criteria và residual budget.
- Observer result, finding, owner và retest evidence.

## 46. Chỉ số đánh giá chất lượng đo lường

| Chỉ số | Mục đích | Giới hạn |
| --- | --- | --- |
| SLO attainment | Đo mức đạt mục tiêu trong window | Không cho biết nguyên nhân |
| Error budget consumed | Đo phần budget đã sử dụng | Phụ thuộc denominator và window |
| Burn rate | Đo tốc độ tiêu budget | Spike/low-volume có thể gây nhiễu |
| Time to detect | Đo thời gian phát hiện impact | Phụ thuộc telemetry coverage |
| Time to acknowledge | Đo responder ACK | Không phản ánh chất lượng quyết định |
| Time to mitigate | Đo thời gian giảm impact | Chưa chứng minh recovery |
| Time to verified recovery | Đo tới khi user/data criteria đạt | Cần tiêu chí rõ |
| SLO data freshness | Theo dõi độ trễ telemetry | Không thay thế completeness |
| Eligible event coverage | Đo độ phủ denominator | Coverage cao chưa chắc đúng |
| False-positive/negative rate | Đánh giá alert quality | Cần test đại diện |
| Cohort SLO coverage | Phát hiện blind spot theo nhóm | Cần kiểm soát privacy/cardinality |
| Budget policy compliance | Đo thực thi governance | Không nên tối ưu chỉ để tuân thủ hình thức |
| Multi-window alert precision | Đánh giá alert có hành động | Cần xem missed detection |
| Post-incident attribution quality | Đánh giá evidence liên kết burn với incident | Attribution có thể vẫn uncertain |
| SLO action retest rate | Đo cải tiến được kiểm chứng | Ticket closed không phải bằng chứng |

## 47. Checklist đối chiếu incident với SLO

### Định nghĩa và dữ liệu

- [ ] SLO/SLI đúng service, capability và version.
- [ ] Good, bad và eligible event được định nghĩa.
- [ ] Window, timezone và late-data policy rõ.
- [ ] Denominator, freshness và missing data được kiểm tra.
- [ ] Cohort/region/tenant phù hợp với impact.
- [ ] Exclusion có policy và approval từ trước.

### Incident và burn rate

- [ ] Incident timeline được đối chiếu với SLI timeline.
- [ ] Error ratio, burn rate và budget consumed được tính đúng.
- [ ] Long/short window được đọc cùng nhau.
- [ ] Severity dựa trên user/business/data/security impact.
- [ ] Attribution có mức độ chắc chắn và evidence.
- [ ] Low-volume và overlapping incident được xử lý rõ.

### Mitigation và recovery

- [ ] Mitigation có giả thuyết tác động tới SLI.
- [ ] Theo dõi side effect trên các SLO khác.
- [ ] Recovery được xác nhận bằng critical user journey.
- [ ] Data correctness/freshness được kiểm tra khi liên quan.
- [ ] Burn alert clear không bị nhầm với budget healthy.
- [ ] Residual budget và release policy được ghi.

### Post-incident

- [ ] Postmortem nêu SLO ID, window và denominator.
- [ ] Không gán toàn bộ budget burn khi chưa có attribution.
- [ ] Finding có owner, deadline và retest.
- [ ] SLO/alert query có version và review owner.
- [ ] Error budget policy được áp dụng nhất quán.
- [ ] Action cải tiến có bằng chứng đo lường.

## Tổng kết

Đối chiếu incident với SLO giúp nhóm hiểu tác động reliability theo ngôn ngữ của người dùng và mục tiêu dịch vụ. SLI đo outcome; SLO đặt mục tiêu; error budget lượng hóa phần không đạt được phép; burn rate cho biết tốc độ tiêu ngân sách. Khi incident xảy ra, responder cần xác minh định nghĩa SLI, denominator, window, freshness, cohort và attribution trước khi dùng số liệu để quyết định.

Chuỗi thực hành hiệu quả là **xác nhận user impact → xác định SLO/SLI liên quan → kiểm tra dữ liệu và denominator → tính error ratio/burn rate/budget consumed → đánh giá severity theo policy → điều phối mitigation → xác minh user/data recovery → review residual budget và release policy → postmortem/action/retest**. Burn rate hỗ trợ ưu tiên nhưng không thay severity; alert clear không đồng nghĩa budget đã hồi phục; và SLO aggregate không được phép che một critical journey đang thất bại.
