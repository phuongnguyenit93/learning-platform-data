# Chọn ngưỡng, cửa sổ đo và điều kiện khôi phục phù hợp

Một cảnh báo hữu ích cần phát hiện đúng lúc dịch vụ đang gây ảnh hưởng hoặc sắp vượt giới hạn an toàn, đồng thời giúp người trực biết khi nào tình trạng đã được khắc phục. Nếu ngưỡng quá nhạy, hệ thống phát nhiều cảnh báo ngắn hạn và người trực dần bỏ qua chúng. Nếu ngưỡng quá rộng hoặc cửa sổ đo quá dài, sự cố kéo dài trước khi được phát hiện. Nếu điều kiện khôi phục giống hệt điều kiện kích hoạt, cảnh báo có thể liên tục bật/tắt khi metric dao động quanh ranh giới.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, thiết kế cảnh báo là một phần của khả năng quan sát, phát hiện sự cố và bàn giao trực vận hành. Bài học này hướng dẫn cách chọn tín hiệu phản ánh tác động người dùng, xác định ngưỡng theo SLI/SLO và năng lực dịch vụ, chọn cửa sổ đo phù hợp, dùng thời gian duy trì và hysteresis để chống flapping, thiết kế điều kiện recovery rõ ràng và kiểm chứng toàn bộ vòng đời cảnh báo trước Operational Readiness Review (ORR).

## 1. Cảnh báo cần trả lời câu hỏi vận hành nào?

Một alert rule không chỉ là phép so sánh metric với một con số. Nó là một quyết định vận hành: tín hiệu nào cho thấy cần hành động, ai cần phản hồi, trong bao lâu và khi nào có thể xem sự cố đã được giải quyết.

Với mỗi cảnh báo, cần trả lời:

- **Tác động nào đang xảy ra?** Người dùng không thể hoàn thành hành trình, latency vượt SLO, dữ liệu bị trễ hay tài nguyên sắp cạn?
- **Tín hiệu nào chứng minh điều đó?** SLI, error budget burn, queue age, saturation, dependency error hay một điều kiện an toàn?
- **Ngưỡng được chọn dựa trên đâu?** SLO, baseline, capacity test, hợp đồng hoặc giới hạn kỹ thuật?
- **Đo trong khoảng thời gian nào?** Một spike vài giây có cần page không hay phải kéo dài vài phút?
- **Cần phản ứng ở mức nào?** Page on-call ngay, tạo ticket, thông báo nhóm hay chỉ ghi nhận?
- **Khi nào cảnh báo được recovery?** Metric phải xuống dưới ngưỡng bao lâu, và cần xác nhận chức năng đã phục hồi không?
- **Người nhận phải làm gì?** Runbook, dashboard và owner có sẵn không?

Alert tốt thường gắn với triệu chứng hoặc rủi ro có thể hành động. Metric nguyên nhân như CPU cao có thể giúp điều tra, nhưng nếu CPU tăng mà người dùng vẫn được phục vụ bình thường thì không phải lúc nào cũng cần page. Ngược lại, tỷ lệ checkout thất bại có thể tăng dù CPU thấp; cảnh báo cần ưu tiên tín hiệu tác động đó.

### 1.1. Phân biệt metric, SLI, SLO và alert

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Metric | Số đo về hệ thống hoặc hoạt động. | CPU utilization, request count, latency histogram. |
| SLI | Chỉ số đo chất lượng dịch vụ người dùng nhận được. | Tỷ lệ request hợp lệ thành công, latency của API checkout. |
| SLO | Mục tiêu chất lượng cần đạt trong cửa sổ đánh giá. | 99,9% request checkout thành công trong 30 ngày. |
| Error budget | Phần lỗi cho phép theo SLO trong cửa sổ. | Với SLO 99,9%, ngân sách lỗi là 0,1% sự kiện đủ điều kiện. |
| Alert | Quy tắc phát hiện điều kiện cần hành động. | Error budget burn vượt ngưỡng trong nhiều cửa sổ đo. |
| Recovery condition | Quy tắc xác định điều kiện đã ổn định trở lại. | Burn rate thấp hơn ngưỡng recovery liên tục 10 phút. |

Một metric kỹ thuật có thể là tín hiệu cảnh báo, nhưng không nên mặc định mọi metric đều là SLI. SLI cần phản ánh cách người dùng cảm nhận chất lượng và phải có định nghĩa về event đủ điều kiện, success, latency, exclusion và measurement point.

## 2. Chọn tín hiệu trước khi chọn ngưỡng

Ngưỡng chỉ có ý nghĩa khi tín hiệu được đo đúng. Trước khi quyết định `> 80%` hoặc `p95 > 500 ms`, cần xác định metric có phản ánh đúng service, route, tenant, region và hành trình hay không.

### 2.1. Ưu tiên tín hiệu tác động người dùng

Các nhóm tín hiệu thường dùng:

| Nhóm | Ví dụ | Khi nào cần cảnh báo |
|---|---|---|
| Availability / success | Tỷ lệ request thành công, transaction hoàn tất. | Hành trình quan trọng thất bại vượt mục tiêu. |
| Latency | p95/p99, timeout, thời gian hoàn tất workflow. | Người dùng phải chờ lâu hơn SLO hoặc deadline nghiệp vụ. |
| Traffic | Request rate, throughput, số giao dịch. | Tải bất thường hoặc traffic giảm về 0 ngoài dự kiến. |
| Errors | 5xx, exception, failed job, payment failure. | Tỷ lệ lỗi hoặc số lỗi tuyệt đối gây tác động. |
| Saturation | Queue age, connection pool pending, disk headroom. | Năng lực sắp cạn hoặc backlog đe dọa SLO. |
| Freshness / consistency | Consumer lag, replication lag, dữ liệu cũ. | Dữ liệu vượt freshness objective hoặc invariant bị vi phạm. |
| Security / safety | Unauthorized access, key disable, backup deletion. | Hành động hoặc trạng thái cần phản ứng ngay theo policy. |

### 2.2. Chọn đúng scope và denominator

Một error ratio phải có denominator phù hợp. Nếu tính 5xx trên toàn bộ request, traffic health check hoặc endpoint nội bộ có thể làm loãng lỗi của hành trình quan trọng. Nếu chỉ đo một route nhưng traffic rất thấp, một request lỗi có thể làm tỷ lệ nhảy lên 100%.

Hãy ghi rõ:

- Service, route, operation và môi trường.
- Request/event nào được tính vào denominator.
- Loại lỗi nào được tính là failure.
- Traffic từ synthetic check, health check hoặc internal client có được loại trừ không.
- Có phân biệt tenant/tier/region hay không.
- Mẫu tối thiểu cần có trước khi dùng tỷ lệ.
- Cách xử lý traffic bằng 0 hoặc metric bị thiếu.

Không tạo label có cardinality không giới hạn như user ID, request ID hoặc raw URL. Dùng route template, service, region, priority class hoặc nhóm tenant đã được kiểm soát.

### 2.3. Không chỉ dùng tỷ lệ khi lưu lượng thấp

Một tỷ lệ 100% lỗi từ một request trong một cửa sổ 5 phút có thể gây page giả nếu service chỉ nhận một request. Có thể kết hợp điều kiện tỷ lệ với số lượng lỗi tối thiểu hoặc traffic tối thiểu. Tuy nhiên, với hành trình critical, một lỗi duy nhất cũng có thể cần cảnh báo nếu nó biểu thị mất chức năng hoặc giao dịch không an toàn.

Ví dụ, quy tắc có thể cần cả hai điều kiện:

- Error ratio lớn hơn ngưỡng trong cửa sổ đo.
- Số request đủ điều kiện hoặc số lỗi tuyệt đối vượt mức tối thiểu.

Đối với low-traffic service, synthetic probe hoặc kiểm tra transaction định kỳ có thể cung cấp tín hiệu bổ sung. Không nên chỉ tăng cửa sổ lên nhiều giờ để làm tỷ lệ ổn định nếu điều đó khiến phát hiện quá chậm.

## 3. Chọn ngưỡng dựa trên SLO và baseline

Ngưỡng cảnh báo nên bắt nguồn từ mục tiêu dịch vụ, dữ liệu lịch sử, thử nghiệm tải và giới hạn an toàn. Một con số phổ biến trên Internet không thể thay thế hiểu biết về workload và hậu quả khi vượt ngưỡng.

### 3.1. Ngưỡng tuyệt đối

Ngưỡng tuyệt đối so sánh metric với một giá trị cố định, ví dụ:

- Disk free dưới 15%.
- Queue age lớn hơn 5 phút.
- p95 latency vượt 800 ms.
- Connection pool pending lớn hơn 20.

Loại ngưỡng này dễ hiểu và phù hợp với giới hạn vật lý hoặc hợp đồng rõ ràng. Nhưng nó có thể không thích hợp nếu tải thay đổi theo mùa, dung lượng khác nhau giữa instance hoặc metric bình thường có biến động lớn.

### 3.2. Ngưỡng theo tỷ lệ hoặc tỷ số

Ngưỡng theo tỷ lệ có thể đo error ratio, utilization, cache miss rate hoặc mức tiêu thụ quota. Cần kiểm tra denominator, khoảng thời gian và mẫu tối thiểu.

Ví dụ:

\[
Error\ ratio = \frac{Failed\ eligible\ requests}{All\ eligible\ requests}
\]

Nếu SLO success là 99,9%, error ratio mục tiêu tối đa là 0,1% trong cửa sổ SLO. Không nên đặt alert đơn giản ở `error ratio > 0,1%` trên từng cửa sổ ngắn mà không cân nhắc độ nhiễu và mức tiêu thụ error budget.

### 3.3. Ngưỡng động theo baseline

Dynamic threshold có thể dùng baseline theo giờ/ngày, seasonal pattern, rolling average hoặc mô hình thống kê để phát hiện bất thường. Ví dụ request rate thường tăng mạnh vào 12:00 và 20:00; một ngưỡng cố định có thể tạo cảnh báo không cần thiết.

Khi dùng ngưỡng động, cần ghi:

- Baseline được học từ khoảng thời gian nào và có đủ đại diện không.
- Cách xử lý mùa vụ, ngày lễ, chiến dịch hoặc thay đổi traffic hợp lệ.
- Biên độ sai lệch và thời gian duy trì trước khi alert.
- Cách tránh baseline học theo sự cố kéo dài.
- Cách đánh giá false positive/false negative.
- Fallback khi dữ liệu lịch sử không đủ hoặc mô hình không khả dụng.

Dynamic threshold không tự động tốt hơn threshold cố định. Với giới hạn an toàn như disk exhaustion, queue maximum hoặc key expiry, một ngưỡng tuyệt đối vẫn cần thiết. Có thể kết hợp anomaly detection để phát hiện thay đổi bất thường và hard threshold để bảo vệ giới hạn.

### 3.4. Ngưỡng theo capacity test

Capacity test có thể cho biết latency bắt đầu tăng nhanh tại mức concurrency nào, connection pool cạn ở đâu hoặc queue không còn drain được khi arrival rate vượt mức nào. Alert nên đặt đủ sớm để có thời gian scale, giảm tải hoặc shed traffic trước khi chạm giới hạn.

Ví dụ, nếu load test cho thấy database connection pool bắt đầu timeout khi active connection đạt 90% max, warning có thể đặt thấp hơn để nhóm có thời gian xử lý. Ngưỡng thực tế cần tính số replica, connection khác dùng chung database và burst/failover scenario.

### 3.5. Bảng chọn phương pháp

| Tín hiệu | Cách chọn ngưỡng phù hợp | Lưu ý |
|---|---|---|
| Error ratio / availability | SLO và error budget burn. | Dùng eligible event và xử lý low traffic. |
| Latency | SLO percentile hoặc deadline nghiệp vụ. | Histogram phải có bucket phù hợp; p99 cần đủ mẫu. |
| Disk / storage | Hard limit, tốc độ tăng và thời gian đến khi đầy. | Cảnh báo sớm theo growth rate, không đợi disk full. |
| Queue age | Freshness/deadline của công việc. | Age thường phản ánh tác động rõ hơn depth đơn lẻ. |
| CPU / memory | Capacity test, saturation và headroom. | Dùng nhiều tín hiệu, không page chỉ vì CPU cao thoáng qua. |
| Dependency quota | Quota hợp đồng và rate tiêu thụ. | Ước tính thời gian đến khi hết quota. |
| Certificate expiry | Thời gian cần cho renewal và rollout. | Có nhiều mốc warning/page; xác định owner. |
| Replication lag | Freshness objective và recovery tolerance. | Dùng sequence/offset nếu timestamp không đáng tin. |

## 4. Cửa sổ đo và thời gian duy trì

Cửa sổ đo (evaluation window) là khoảng dữ liệu được dùng để tính điều kiện alert. Thời gian duy trì (hold duration hoặc `for`) là khoảng thời gian điều kiện phải tiếp tục đúng trước khi alert chuyển sang firing. Hai khái niệm này liên quan nhưng không giống nhau.

### 4.1. Cửa sổ ngắn và dài

- **Cửa sổ ngắn:** phản ứng nhanh với spike, phù hợp phát hiện sự cố đột ngột nhưng dễ nhiễu.
- **Cửa sổ dài:** làm mượt dao động, phù hợp xu hướng kéo dài nhưng có thể phát hiện chậm.
- **Nhiều cửa sổ:** kết hợp cửa sổ ngắn và dài để xác nhận vừa có tác động gần đây vừa có xu hướng đủ nghiêm trọng.

Ví dụ, error ratio có thể được tính trên 5 phút để phát hiện thay đổi nhanh và 1 giờ để xác nhận tác động kéo dài. Alert có thể chỉ firing khi cả hai điều kiện cùng vượt ngưỡng. Cách kết hợp cụ thể phụ thuộc traffic, SLO và khả năng phản ứng.

### 4.2. Evaluation interval và scrape interval

Trong hệ thống metric, scrape interval là chu kỳ thu thập dữ liệu; evaluation interval là chu kỳ đánh giá rule. Nếu scrape mỗi 60 giây nhưng alert cần phát hiện spike 20 giây, hệ thống có thể không quan sát đủ dữ liệu. Nếu evaluation quá dày so với dữ liệu, có thể tạo nhiều lần tính toán nhưng không tăng độ chính xác.

Chọn các khoảng này theo:

- Tốc độ thay đổi của tín hiệu.
- Độ trễ thu thập và ingest metric.
- Chi phí query và cardinality.
- Thời gian người trực cần để hành động.
- Mức độ nghiêm trọng khi phát hiện muộn.

### 4.3. `for` / hold duration

Thời gian duy trì giúp tránh page do một spike ngắn. Ví dụ `for: 5m` yêu cầu điều kiện alert đúng liên tục 5 phút trước khi firing. Nếu metric dao động và điều kiện bị reset thường xuyên, alert có thể không bao giờ firing dù vấn đề lặp lại. Vì vậy, không nên chọn hold duration chỉ để làm giảm số cảnh báo.

Với hard safety limit, thời gian duy trì có thể ngắn hoặc không cần nếu vượt ngưỡng gây nguy hiểm ngay. Với saturation có thể tự hồi phục, cần thời gian đủ để phân biệt spike với tình trạng kéo dài. Với SLO burn rate, nhiều cửa sổ có thể thay cho một `for` dài.

### 4.4. Tính độ trễ phát hiện

Thời gian từ khi sự cố bắt đầu đến khi alert firing có thể gồm:

\[
Detection\ delay \approx Data\ collection\ delay + Evaluation\ delay + Hold\ duration + Notification\ delay
\]

Đây là mô hình ước lượng. Cần đo thực tế từ lúc tín hiệu bắt đầu vi phạm đến lúc on-call nhận được page. Nếu detection delay dài hơn thời gian người dùng có thể chịu đựng hoặc recovery objective, phải điều chỉnh cửa sổ hoặc cơ chế phát hiện.

## 5. Dùng error budget burn rate để cảnh báo SLO

Với SLO dựa trên tỷ lệ success, error budget là phần failure được phép trong cửa sổ đánh giá. Burn rate mô tả tốc độ tiêu thụ error budget so với tốc độ tiêu thụ đều đặn trong toàn bộ cửa sổ SLO.

### 5.1. Công thức

Nếu SLO success là \(S\), error allowance là:

\[
E = 1 - S
\]

Với error ratio quan sát được \(e\), burn rate là:

\[
Burn\ rate = \frac{e}{E}
\]

Ví dụ SLO 99,9% có error allowance 0,1% (0,001). Nếu error ratio trong cửa sổ đo là 1,44%, burn rate là 14,4 lần tốc độ tiêu thụ budget cho phép.

Burn rate cao không chỉ cho biết error ratio lớn; nó cho biết nếu tình trạng tiếp diễn thì error budget sẽ cạn nhanh đến mức nào.

### 5.2. Ví dụ tiêu thụ budget

Giả sử SLO được tính trong 30 ngày, tức 720 giờ, và burn rate ổn định ở mức 14,4. Trong một giờ, phần error budget tiêu thụ xấp xỉ:

\[
14.4 \times \frac{1}{720} = 2\%
\]

Điều này giải thích tại sao một burn rate cao trong cửa sổ ngắn có thể cần page ngay cả khi tổng error ratio trong tháng chưa lớn. Con số minh họa dựa trên SLO 30 ngày; nếu cửa sổ SLO khác, tỷ lệ tiêu thụ budget sẽ khác.

### 5.3. Multi-window, multi-burn-rate alert

Một mô hình thường dùng kết hợp cửa sổ dài và cửa sổ ngắn:

- Cửa sổ dài chứng minh vấn đề đủ kéo dài để có tác động đáng kể.
- Cửa sổ ngắn xác nhận vấn đề vẫn đang xảy ra gần thời điểm hiện tại.
- Cả hai cùng vượt burn-rate threshold thì mới firing.

Ví dụ tham khảo cho SLO 30 ngày:

| Mức | Cửa sổ dài | Cửa sổ ngắn | Burn rate minh họa | Ý nghĩa |
|---|---:|---:|---:|---|
| Fast burn | 1 giờ | 5 phút | 14,4x | Tiêu thụ khoảng 2% budget trong 1 giờ nếu duy trì. |
| Sustained burn | 6 giờ | 30 phút | 6x | Tiêu thụ khoảng 5% budget trong 6 giờ nếu duy trì. |
| Slow burn | 24 giờ | 2 giờ | 3x | Tiêu thụ khoảng 10% budget trong 24 giờ nếu duy trì. |

Đây là các mức tham khảo, không phải ngưỡng bắt buộc. Cần điều chỉnh theo độ nghiêm trọng, mức độ phản ứng có thể thực hiện, traffic và error budget policy. Với hành trình critical, có thể cần alert trực tiếp khi một invariant bị vi phạm dù burn rate chưa đủ mẫu.

### 5.4. Alert theo error budget khác alert theo lỗi tuyệt đối

Một API có thể có 10 lỗi trong 5 phút nhưng traffic rất thấp, dẫn đến tỷ lệ lỗi lớn. Một API khác có 1.000 lỗi nhưng traffic tăng gấp 100 lần và tỷ lệ lỗi vẫn nằm trong SLO. Cần xem cả tỷ lệ, số lượng tuyệt đối, user impact và business criticality.

Không nên dùng burn rate duy nhất cho mọi loại cảnh báo. Ví dụ disk sắp đầy, certificate sắp hết hạn hoặc backup bị xóa cần rule riêng vì chúng không phải SLI request success.

## 6. Chọn cửa sổ cho từng loại tín hiệu

Không có một cửa sổ đo tối ưu cho mọi metric. Cửa sổ phải phù hợp với dynamics của tín hiệu và thời gian phản ứng cần thiết.

| Tín hiệu | Cửa sổ thường cân nhắc | Lý do |
|---|---|---|
| API error ratio | 5 phút và 1 giờ; có thể thêm 6 giờ. | Phát hiện spike và xác nhận burn kéo dài. |
| API latency percentile | 5–15 phút cùng SLO window dài hơn. | Cân bằng độ nhạy và số mẫu. |
| CPU saturation | 5–10 phút cùng queue/latency. | Tránh page do spike ngắn; giữ cảnh báo nếu kéo dài. |
| Memory / OOM risk | 5 phút, growth rate và dự báo đến ngưỡng. | OOM có thể xảy ra nhanh nếu leak hoặc burst. |
| Disk capacity | 5–15 phút và rate of change. | Cần dự đoán thời gian đến khi đầy. |
| Queue age | 1–5 phút hoặc theo deadline công việc. | Một message chờ quá lâu có thể vi phạm freshness. |
| Consumer lag | 5–15 phút cùng slope và oldest event age. | Lag ngắn có thể tự hồi phục; xu hướng tăng kéo dài cần hành động. |
| Certificate expiry | Nhiều mốc theo ngày/giờ. | Thời gian gia hạn, phê duyệt và rollout dài hơn cửa sổ metric thông thường. |
| Backup freshness | Theo lịch backup và RPO. | Một lần bỏ lỡ có thể làm vi phạm recovery objective. |
| Security event | Gần real-time theo severity. | Một số hành vi cần phản ứng ngay, không chờ cửa sổ dài. |

Các khoảng thời gian chỉ mang tính tham khảo. Ví dụ queue xử lý giao dịch có deadline 30 giây không thể dùng cửa sổ 15 phút để phát hiện tác động; batch hàng đêm có thể cần cửa sổ dài hơn và alert theo completion deadline.

## 7. Thiết kế điều kiện khôi phục và hysteresis

Điều kiện firing xác định khi nào cảnh báo bắt đầu. Điều kiện recovery xác định khi nào có thể xem tình trạng đã ổn định. Nếu dùng cùng một ngưỡng cho cả hai phía, metric dao động quanh ngưỡng có thể làm alert liên tục mở/đóng (flapping).

### 7.1. Hysteresis

Hysteresis tạo khoảng cách giữa ngưỡng kích hoạt và ngưỡng khôi phục.

Ví dụ:

- Firing khi queue age lớn hơn 300 giây liên tục 3 phút.
- Recovery chỉ khi queue age thấp hơn 120 giây liên tục 10 phút.

Khoảng cách giữa 300 và 120 giây giúp hệ thống không chuyển trạng thái chỉ vì metric vừa giảm nhẹ xuống 299 giây rồi lại tăng. Thời gian recovery dài hơn giúp xác nhận backlog thực sự đã drain.

### 7.2. Recovery hold-down

Recovery hold-down yêu cầu metric nằm trong vùng an toàn đủ lâu trước khi chuyển alert sang resolved. Thời gian này nên phản ánh khả năng tái phát và độ trễ của tín hiệu.

Ví dụ, connection pool có thể giảm pending trong 30 giây sau khi một batch kết thúc rồi lại bão hòa. Nếu recovery ngay, on-call nhận notification resolved rồi firing lặp lại. Một khoảng xác nhận 5–10 phút có thể phù hợp hơn, nhưng phải dựa trên dữ liệu và mức độ ảnh hưởng.

### 7.3. Ngưỡng recovery có thể khác theo hướng

Với metric càng thấp càng xấu như disk free, firing khi free space dưới 10%; recovery khi free space trên 18% và duy trì 10 phút. Với metric càng cao càng xấu như latency, firing trên 800 ms; recovery dưới 600 ms trong một khoảng ổn định.

Với SLO burn rate, recovery có thể yêu cầu cả cửa sổ ngắn và dài xuống dưới ngưỡng recovery. Không nên resolve chỉ vì cửa sổ ngắn vừa giảm nếu cửa sổ dài vẫn cho thấy budget đang bị tiêu thụ nhanh.

### 7.4. Recovery cần xem cả chức năng

Metric có thể hồi phục trước khi người dùng thực sự sử dụng được dịch vụ. Ví dụ:

- CPU giảm nhưng request vẫn lỗi do connection pool chưa phục hồi.
- API success tăng nhưng queue chứa giao dịch cũ vẫn chưa xử lý.
- Database primary hoạt động nhưng replica lag còn vượt freshness target.
- Certificate mới được cài nhưng một số client vẫn dùng trust store cũ.
- Backup job xanh trở lại nhưng bản backup lỗi trước đó chưa được thay thế.

Với cảnh báo nghiêm trọng, recovery nên kết hợp metric kỹ thuật với synthetic check, queue drain, data invariant hoặc xác nhận từ owner. Alert có thể chuyển sang resolved khi điều kiện kỹ thuật đã đạt, nhưng incident vẫn mở cho đến khi các việc phục hồi nghiệp vụ hoàn tất.

## 8. Chống alert flapping và nhiễu

Flapping xảy ra khi alert chuyển liên tục giữa firing và resolved do tín hiệu dao động, dữ liệu đến trễ hoặc rule thiếu ổn định. Flapping làm người trực nhận quá nhiều notification và khó nhận biết sự cố mới.

Các biện pháp:

- Dùng cửa sổ đo phù hợp và hold duration vừa đủ.
- Áp dụng hysteresis giữa firing và recovery threshold.
- Dùng moving average hoặc percentile khi tín hiệu có spike ngắn.
- Kết hợp điều kiện tỷ lệ với số mẫu tối thiểu.
- Tránh alert theo từng replica nếu vấn đề cần đánh giá ở cấp service; vẫn giữ alert instance-level cho failure cục bộ có ý nghĩa.
- Dùng grouping, deduplication và inhibition để tránh page trùng từ cùng một sự cố.
- Xử lý missing data rõ ràng, không mặc định dữ liệu thiếu là zero.
- Kiểm tra độ trễ scrape/ingest và clock skew.
- Không tự động thay threshold dựa trên baseline đã bị sự cố làm sai lệch.

### 8.1. Grouping và deduplication

Nhiều replica có thể cùng phát cảnh báo khi một dependency chung bị lỗi. Alertmanager hoặc hệ thống tương đương có thể nhóm theo service, cluster, region hoặc incident key. Cần giữ đủ thông tin để người trực biết phạm vi ảnh hưởng mà không nhận hàng trăm page giống nhau.

### 8.2. Inhibition và dependency alerts

Nếu một sự cố lớn ở database khiến nhiều API cùng lỗi, có thể ưu tiên cảnh báo database hoặc service dependency gốc và giảm page trùng ở symptom downstream. Tuy nhiên, inhibition không được che mất tác động người dùng hoặc làm mất cảnh báo độc lập. Cần ghi rõ quan hệ phụ thuộc, thời hạn và điều kiện bỏ inhibition.

### 8.3. Maintenance và silencing

Silence dùng cho maintenance đã biết hoặc một khoảng điều tra được kiểm soát. Mỗi silence cần owner, lý do, scope, thời gian hết hạn và liên kết change/incident. Không tạo silence vô thời hạn để làm dashboard xanh. Cảnh báo security hoặc data integrity có thể cần chính sách khác với alert hiệu năng thông thường.

## 9. Hành vi khi dữ liệu metric bị thiếu

Không có dữ liệu không đồng nghĩa với giá trị bằng 0 hoặc hệ thống khỏe. Metric có thể mất do exporter chết, scrape lỗi, network partition, label thay đổi hoặc service không nhận traffic.

Với mỗi alert, xác định:

- Khi không có sample, rule chuyển `No Data`, giữ trạng thái trước hay coi là lỗi?
- Có dead-man's switch hoặc heartbeat để phát hiện pipeline metric ngừng hoạt động không?
- Low-traffic service có khoảng không dữ liệu bình thường không?
- Missing data kéo dài bao lâu trước khi cần cảnh báo?
- Có nguồn telemetry thay thế hoặc synthetic probe không?
- Khi metrics backend lỗi, ai được thông báo và kênh dự phòng là gì?

Ví dụ, request rate bằng 0 có thể bình thường vào ban đêm đối với một batch service, nhưng có thể là dấu hiệu nghiêm trọng với API cần phục vụ liên tục. Cần kết hợp service schedule, expected traffic và heartbeat.

## 10. Ví dụ thiết kế alert rule

Các ví dụ dưới đây minh họa cách diễn đạt rule và metric. Cú pháp cụ thể tùy Prometheus, Alertmanager hoặc nền tảng quan sát đang dùng.

### 10.1. Error ratio theo SLI

Giả sử metric có `http_requests_total` với label `service`, `route` và `status`. Có thể tính error ratio trên 5 phút:

```promql
sum(rate(http_requests_total{
  service="checkout",
  route="/checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  service="checkout",
  route="/checkout"
}[5m]))
```

Trong production, cần xác định rõ status nào là failure, loại trừ health check phù hợp và xử lý denominator bằng 0. Rule có thể kết hợp error ratio với request volume hoặc dùng SLO burn-rate query.

### 10.2. Latency percentile

Với histogram metric, p95 có thể được tính:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      route="/checkout"
    }[5m])
  )
)
```

Ngưỡng phải lấy từ latency SLO hoặc deadline nghiệp vụ. Cần đảm bảo histogram bucket đủ độ phân giải quanh ngưỡng; nếu không, percentile có thể không chính xác.

### 10.3. Alert rule có hold duration

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: checkout:error_ratio:rate5m > 0.02
        for: 5m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: Checkout error ratio vượt ngưỡng
          runbook_url: https://runbooks.example.internal/checkout-errors
```

Ví dụ `2%` chỉ để minh họa cú pháp. Ngưỡng thực tế cần dựa trên SLO, traffic và multi-window burn rate. Alert này cũng cần recovery policy riêng nếu nền tảng cho phép cấu hình threshold/hold duration khi resolve.

### 10.4. Firing và recovery với hysteresis

Ví dụ queue age:

```yaml
queue_age_alert:
  firing:
    threshold_seconds: 300
    evaluation_window: 3m
    hold_duration: 2m
  recovery:
    threshold_seconds: 120
    hold_duration: 10m
  action:
    severity: warning
    owner: order-processing-oncall
```

Rule minh họa tách ngưỡng firing và recovery. Nếu công cụ không hỗ trợ recovery threshold riêng, có thể dùng state machine, composite alert hoặc automation có kiểm soát để đạt hysteresis. Không nên triển khai logic resolve riêng mà không có audit và test.

### 10.5. Cảnh báo disk theo thời gian đến khi đầy

Chỉ cảnh báo disk free dưới một tỷ lệ có thể không đủ nếu dung lượng tăng nhanh. Ước lượng thời gian còn lại:

\[
Time\ to\ full \approx \frac{Available\ capacity}{Observed\ consumption\ rate}
\]

Nếu còn 100 GB và mức sử dụng tăng 10 GB/giờ, thời gian đến khi đầy xấp xỉ 10 giờ. Cần dùng smoothing và xử lý tốc độ âm/dao động; alert khi thời gian còn lại nhỏ hơn lead time cần mở rộng storage hoặc dọn dẹp an toàn.

## 11. Phân loại severity và hành động

Ngưỡng không tự quyết định severity. Severity phụ thuộc tác động, phạm vi, thời gian và khả năng xử lý trước khi SLO bị vi phạm.

| Severity tham khảo | Điều kiện | Hành động |
|---|---|---|
| Page / Critical | Tác động lớn đang xảy ra, SLO burn nhanh, data integrity hoặc security risk cần phản ứng ngay. | Page on-call, mở incident và dùng runbook. |
| Warning | Rủi ro đang tăng nhưng chưa gây tác động nghiêm trọng hoặc còn thời gian xử lý. | Thông báo owner, tạo task/ticket hoặc xử lý trong ca. |
| Info | Sự kiện quan sát, thay đổi trạng thái hoặc xu hướng cần biết. | Ghi nhận dashboard/log, không page. |

Severity phải gắn với người nhận và thời gian phản hồi kỳ vọng. Một warning không có owner hoặc không có quy trình follow-up sẽ dễ bị bỏ quên. Một page không có hành động cụ thể có thể tạo alert fatigue.

## 12. Quy trình chọn ngưỡng và cửa sổ cho một alert mới

### Bước 1: Xác định hành trình và tác động

Ghi service, route/workflow, người dùng bị ảnh hưởng và kết quả không đạt. Chọn symptom phản ánh tác động trực tiếp nếu có.

### Bước 2: Định nghĩa metric/SLI

Xác định numerator, denominator, đơn vị, scope, exclusion, aggregation và cách xử lý missing data. Kiểm tra metric có đủ mẫu và có thể quan sát liên tục không.

### Bước 3: Thu thập baseline

Xem dữ liệu bình thường qua ngày/tuần, giờ cao điểm, release, batch, failover và mùa vụ. Dùng load test/capacity test để xác định vùng bắt đầu suy giảm.

### Bước 4: Liên kết SLO và error budget

Với SLI có SLO, tính error allowance và burn rate. Xác định mức tiêu thụ budget nào cần page, warning hoặc theo dõi.

### Bước 5: Chọn evaluation window

Chọn cửa sổ ngắn/dài theo tốc độ tín hiệu, traffic và detection objective. Đảm bảo collection/evaluation interval đủ độ phân giải.

### Bước 6: Chọn hold duration

Định nghĩa thời gian duy trì để loại spike không có ý nghĩa, đồng thời bảo đảm detection delay vẫn nằm trong mục tiêu.

### Bước 7: Chọn recovery condition

Đặt ngưỡng recovery thấp hơn/khác firing threshold nếu cần hysteresis; thêm recovery hold-down và functional check cho alert quan trọng.

### Bước 8: Chọn severity, owner và routing

Xác định ai nhận, kênh nào, giờ trực, escalation và runbook. Nhóm các alert cùng nguyên nhân nhưng không che symptom độc lập.

### Bước 9: Kiểm thử rule

Replay dữ liệu lịch sử hoặc inject metric test để đo false positive, false negative, detection delay, recovery delay và flapping. Thử cả missing data và low traffic.

### Bước 10: Review và hiệu chỉnh

Sau khi chạy thật, review số lần firing, actionable rate, thời gian phản hồi, alert bị bỏ qua và sự cố không được phát hiện. Thay đổi threshold cần có owner, lý do và audit.

## 13. Kiểm thử cảnh báo và recovery

Không thể xác nhận alert chỉ bằng cách đọc YAML hoặc nhìn thấy rule ở dashboard. Cần chứng minh từ metric đến notification và trạng thái resolved.

Các tình huống nên thử:

- Metric vượt firing threshold trong thời gian ngắn hơn hold duration: alert không page ngoài dự kiến.
- Metric vượt threshold đủ lâu: alert firing đúng thời gian.
- Metric dao động quanh firing threshold: không flapping quá mức.
- Metric xuống dưới recovery threshold: alert chỉ resolved sau recovery hold-down.
- Cửa sổ dài vẫn vi phạm dù cửa sổ ngắn đã hồi phục: alert không resolve sớm nếu policy yêu cầu.
- Traffic thấp hoặc denominator bằng 0: rule xử lý đúng.
- Metric mất hoặc scrape lỗi: No Data/dead-man behavior đúng.
- Notification route sai hoặc receiver unavailable: có fallback/escalation.
- Silence/maintenance hết hạn: alert hoạt động trở lại.
- Alert được group/inhibit: không mất thông tin tác động độc lập.

### 13.1. Chỉ số chất lượng cảnh báo

Theo dõi:

- Precision/actionable rate: tỷ lệ cảnh báo cần hành động thực sự.
- False positive rate: cảnh báo không phản ánh vấn đề cần xử lý.
- False negative: sự cố xảy ra nhưng không có alert phù hợp.
- Detection delay: thời gian từ lúc bắt đầu vi phạm đến lúc notification đến người trực.
- Recovery delay: thời gian từ lúc hệ thống ổn định đến khi alert resolved.
- Flap count: số lần firing/resolved lặp trong một sự kiện.
- Acknowledgement/response time và escalation rate.
- Số alert không có owner/runbook hoặc không có hành động.

Không tối ưu bằng cách giảm số alert đơn thuần. Mục tiêu là phát hiện đúng, đủ sớm và có thể hành động.

## 14. Bằng chứng cần đưa vào hồ sơ ORR

| Nhóm | Bằng chứng | Điều reviewer cần xác minh |
|---|---|---|
| SLI definition | Công thức, scope, numerator/denominator và exclusions. | Metric phản ánh đúng hành trình người dùng. |
| SLO/error budget | SLO target, window và burn-rate policy. | Ngưỡng alert có căn cứ từ mục tiêu dịch vụ. |
| Threshold rationale | Baseline, capacity test, hợp đồng hoặc hard limit. | Giá trị không được chọn tùy tiện. |
| Window design | Scrape/evaluation interval, short/long window và hold duration. | Độ trễ phát hiện phù hợp với rủi ro. |
| Recovery policy | Recovery threshold, hysteresis, hold-down và functional check. | Alert không resolve quá sớm hoặc flapping. |
| Missing data | No Data, heartbeat và dead-man behavior. | Telemetry outage không bị hiểu nhầm là hệ thống khỏe. |
| Severity/routing | Severity, owner, receiver, escalation và runbook. | Cảnh báo đến đúng người có thể hành động. |
| Test evidence | Replay/injection test, notification test và recovery test. | Rule hoạt động ở cả firing lẫn resolved. |
| Alert quality | Actionable rate, false positive, detection/recovery delay. | Cảnh báo có chất lượng và được hiệu chỉnh. |
| Change governance | Rule owner, version, approval và review date. | Ngưỡng được quản lý như cấu hình vận hành. |

Evidence nên ghi thời điểm, môi trường, rule version, dashboard/query reference, người kiểm tra và giới hạn. Không đưa credential hoặc dữ liệu nhạy cảm vào alert annotation.

### 14.1. Mẫu alert specification

```yaml
alert:
  id: ALT-CHECKOUT-ERROR-01
  name: CheckoutFastBurn
  service: checkout
  symptom: checkout_success_sli_degradation
  sli:
    numerator: eligible_failed_requests
    denominator: eligible_requests
    slo_success: 0.999
    window: 30d
  trigger:
    type: multi_window_burn_rate
    long_window: 1h
    short_window: 5m
    burn_rate_threshold: 14.4
    hold_duration: 1m
  recovery:
    burn_rate_threshold: 2
    hold_duration: 10m
    require_synthetic_check: true
  severity: page
  owner: checkout-oncall
  runbook: runbooks/checkout-fast-burn
  missing_data: alert_on_telemetry_gap
  reviewed_at: "2026-12-01"
```

Đây là mẫu minh họa, không phải rule hoàn chỉnh cho mọi hệ thống. Cần định nghĩa cách tính burn rate cho cả hai cửa sổ, xử lý low traffic, query source, grouping, routing và cách xác minh synthetic check. Recovery threshold minh họa phải được hiệu chỉnh theo chính sách SLO và công cụ alert.

## 15. Duy trì và hiệu chỉnh cảnh báo

Ngưỡng có thể trở nên lỗi thời khi traffic, kiến trúc, SLO, capacity hoặc dependency thay đổi. Mỗi alert cần owner và chu kỳ review phù hợp.

Các trigger để review lại:

- Thay đổi SLO, hành trình hoặc định nghĩa eligible event.
- Thay đổi traffic pattern, tenant mix hoặc seasonality.
- Scale số replica, connection pool, queue hoặc storage.
- Thay dependency, quota, timeout hoặc retry policy.
- Thay metric instrumentation, label, histogram bucket hoặc scrape interval.
- Alert thường xuyên false positive, flapping hoặc không phát hiện incident.
- Thay on-call ownership, severity hoặc runbook.
- Sau incident, postmortem hoặc game day phát hiện gap.

Thay đổi threshold cần được review như thay đổi production config: có lý do, owner, phiên bản, approval phù hợp, kiểm thử và khả năng rollback. Không tự động nới ngưỡng để giảm page khi chưa đánh giá rủi ro phát hiện muộn.

## 16. Điều kiện nghiệm thu cho ngưỡng, cửa sổ và recovery

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| ALERT-SLI-01 | Alert quan trọng gắn với symptom/SLI và scope rõ. | SLI definition, query và route/operation mapping. |
| ALERT-THR-02 | Threshold có căn cứ từ SLO, baseline, capacity test hoặc hard limit. | Threshold rationale và dữ liệu hỗ trợ. |
| ALERT-WIN-03 | Evaluation window, scrape/evaluation interval và hold duration đáp ứng detection objective. | Rule config và đo detection delay. |
| ALERT-BURN-04 | SLO alert có error budget/burn-rate policy phù hợp. | SLO calculation, multi-window query và test. |
| ALERT-REC-05 | Recovery condition có hysteresis/hold-down phù hợp và không resolve sớm. | Recovery test và alert state history. |
| ALERT-DATA-06 | Low traffic, denominator zero và missing data có hành vi được định nghĩa. | No Data/dead-man test. |
| ALERT-ROUTE-07 | Severity, owner, notification route và escalation hoạt động. | Test notification, receiver acknowledgement và runbook. |
| ALERT-QUAL-08 | False positive, flapping và actionable rate được review. | Alert quality report hoặc game day result. |
| ALERT-GOV-09 | Rule có owner, version, approval và lịch review. | Repository/change record và ownership metadata. |
| ALERT-ORR-10 | Người trực có thể xác minh firing, recovery và hành động tiếp theo. | Runbook exercise và ORR evidence register. |

Ngưỡng, cửa sổ và recovery duration phải được xác định theo SLO và đặc tính dịch vụ. Không lấy các con số ví dụ trong bài làm chuẩn chung. Tiêu chí chỉ đạt khi rule được thử với dữ liệu và routing thực tế trong môi trường phù hợp.

## 17. Những lỗi thường gặp

**Chọn threshold theo con số phổ biến.** Một ngưỡng CPU 80% hoặc error ratio 1% không có ý nghĩa nếu không liên kết với SLO, baseline và capacity. Hãy ghi rationale.

**Dùng cửa sổ quá ngắn.** Spike nhỏ tạo nhiều page. Xem xét hold duration, multi-window và mức tác động.

**Dùng cửa sổ quá dài.** Phát hiện muộn hơn recovery objective. Đo detection delay và điều chỉnh.

**Dùng `for` dài để che flapping.** Điều kiện có thể liên tục reset và không bao giờ firing. Tìm nguyên nhân dao động, thêm hysteresis hoặc cải thiện tín hiệu.

**Resolve ngay khi metric vừa xuống dưới firing threshold.** Hệ thống có thể chưa ổn định. Dùng recovery threshold và hold-down.

**Không xử lý low traffic.** Một request lỗi làm error ratio 100%. Kết hợp sample minimum hoặc synthetic check theo mức quan trọng.

**Coi No Data là zero.** Telemetry pipeline có thể chết nhưng dashboard trông như không có lỗi. Định nghĩa missing-data behavior và heartbeat.

**Chỉ cảnh báo CPU.** CPU không phản ánh mọi bottleneck. Kết hợp latency, queue, connection pool, dependency và SLO.

**Alert không có owner/runbook.** Người nhận không biết hành động. Gắn routing và hướng dẫn xử lý.

**Silence vô thời hạn.** Cảnh báo có thể bị che sau maintenance. Mỗi silence cần owner, lý do và expiry.

**Chỉ test firing, không test recovery.** Alert có thể không resolve hoặc flapping. Kiểm tra cả state transition và notification.

## 18. Checklist thực hành trước ORR

- [ ] Mỗi alert quan trọng gắn với symptom, hành trình và owner.
- [ ] SLI có numerator, denominator, scope, exclusions và missing-data behavior rõ.
- [ ] Threshold có căn cứ từ SLO/error budget, baseline, capacity test hoặc hard limit.
- [ ] Low traffic và sample minimum được xử lý phù hợp.
- [ ] Scrape interval, evaluation interval và cửa sổ đo đủ độ phân giải.
- [ ] Hold duration cân bằng giữa noise và detection delay.
- [ ] SLO alert dùng burn rate/multi-window phù hợp khi cần.
- [ ] Recovery threshold và recovery hold-down có hysteresis để chống flapping.
- [ ] Alert quan trọng có functional/synthetic check hoặc business invariant khi phù hợp.
- [ ] No Data, heartbeat và telemetry pipeline failure có hành vi được định nghĩa.
- [ ] Severity, routing, escalation, owner và runbook được xác minh.
- [ ] Grouping/inhibition không che mất tác động độc lập.
- [ ] Silence có owner, scope, lý do và thời hạn.
- [ ] Đã thử firing, recovery, flapping, low traffic, missing data và notification route.
- [ ] Có theo dõi actionable rate, false positive, detection delay và recovery delay.
- [ ] Rule có version, approval, review date và change history.
- [ ] Evidence ghi môi trường, query/rule version, timestamp, kết quả và giới hạn.

Một hệ thống cảnh báo sẵn sàng khi ngưỡng phản ánh đúng rủi ro của dịch vụ, cửa sổ đo phát hiện đủ sớm, điều kiện recovery xác nhận trạng thái ổn định và notification đến đúng người có thể hành động. Những quy tắc này cần được thử ở cả chiều firing lẫn recovery, theo dõi chất lượng trong vận hành và hiệu chỉnh khi SLO, traffic hoặc kiến trúc thay đổi.
