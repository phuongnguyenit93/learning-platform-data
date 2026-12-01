# Vai trò của SLI, SLO và ngân sách lỗi trong đánh giá tác động

Khi một dịch vụ thanh toán chậm và nhiều người dùng báo giao dịch thất bại, đội vận hành phải trả lời các câu hỏi khác nhau: **Dịch vụ thực sự đang tệ đi đến đâu? Những ai bị ảnh hưởng? Mức suy giảm đã vượt khả năng chấp nhận chưa? Cần phản ứng khẩn cấp hay tiếp tục theo dõi? Khi nào đủ bằng chứng để xác nhận khôi phục?**

Các chỉ số hạ tầng như CPU, bộ nhớ hoặc số pod đang chạy giúp chẩn đoán nhưng không trực tiếp trả lời tất cả những câu hỏi ấy. Trong thực hành Site Reliability Engineering (SRE), ba khái niệm **SLI (Service Level Indicator)**, **SLO (Service Level Objective)** và **error budget (ngân sách lỗi)** cung cấp một hệ quy chiếu để liên hệ đo lường kỹ thuật với trải nghiệm của người dùng và mức độ tin cậy mà dịch vụ hướng tới.

Trong chương **Tổng quan** của module **DEVOPS_INCIDENT_MANAGEMENT**, bộ ba này hỗ trợ từ phát hiện, phân cấp tác động, Incident Command, điều tra và giảm thiểu đến xác minh khôi phục, truyền thông, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nhưng có một giới hạn cần nhớ ngay từ đầu: **SLI/SLO và ngân sách lỗi là bằng chứng quan trọng, không phải bộ máy tự động quyết định mọi cấp SEV hoặc cho phép bỏ qua thiệt hại đối với người dùng**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Định nghĩa SLI, SLO, ngân sách lỗi và phân biệt chúng với SLA, metric hạ tầng, RTO, RPO.
2. Thiết kế SLI xuất phát từ **hành trình người dùng** và xác định rõ tử số, mẫu số, nguồn dữ liệu, phân đoạn cùng các trường hợp loại trừ.
3. Tính toán ngân sách lỗi theo SLO, cửa sổ thời gian và mẫu số yêu cầu phù hợp.
4. Giải thích **burn rate (tốc độ tiêu hao ngân sách lỗi)**, tính ví dụ cụ thể và nhận diện giới hạn khi lưu lượng không đều.
5. Dùng chỉ số cùng bằng chứng nghiệp vụ để đánh giá tác động, đề xuất SEV, chọn hành động giảm thiểu và xác minh khôi phục.
6. Xây dựng nguyên tắc cảnh báo, truyền thông và postmortem dựa trên dữ kiện thay vì chỉ nhìn một biểu đồ.

## 2. SLI, SLO và error budget là gì?

| Khái niệm | Câu hỏi trả lời | Diễn giải ngắn | Ví dụ |
|---|---|---|---|
| **SLI** | Dịch vụ hoạt động tốt tới mức nào theo quan sát thực tế? | Phép đo chất lượng của một luồng phục vụ, có định nghĩa cụ thể | Tỷ lệ thanh toán hợp lệ hoàn tất đúng trong thời gian cho phép |
| **SLO** | Chất lượng mong muốn là bao nhiêu, trong phạm vi và khoảng thời gian nào? | Mục tiêu nội bộ hoặc mục tiêu được đội ngũ thống nhất cho một SLI | Ít nhất 99,9% giao dịch hợp lệ thành công trong 30 ngày |
| **Error budget** | Được phép có bao nhiêu phần hoạt động không đạt mục tiêu trước khi vi phạm SLO? | Khoảng sai lệch cho phép bởi SLO trong cùng mẫu đo và cửa sổ | Với SLO 99,9%, phần không đạt tối đa tương ứng 0,1% mẫu đo |
| **Burn rate** | Ngân sách lỗi đang bị tiêu hao nhanh đến đâu so với mức được phân bổ? | Tỷ số giữa tỷ lệ lỗi thực đo và tỷ lệ lỗi cho phép | Tỷ lệ lỗi 2% so với giới hạn 0,1% → burn rate 20× |

Một cách nhớ:

> **SLI là nhiệt kế. SLO là mức chất lượng muốn duy trì. Error budget là khoảng dung sai so với mức đó. Burn rate cho biết khoảng dung sai bị sử dụng nhanh đến mức nào.**

SLI không phải lúc nào cũng là tỷ lệ phần trăm. Nó có thể là độ trễ, độ tươi dữ liệu hoặc một số đo khác. Tuy nhiên, để tính error budget dưới dạng tỷ lệ phần **đạt/không đạt**, cần định nghĩa rõ các đơn vị đo hợp lệ và tiêu chí **good** so với **bad**.

### 2.1. Ví dụ đầu tiên

Đối với dịch vụ checkout:

- Đơn vị đo: một yêu cầu thanh toán **hợp lệ** của người dùng.
- **Good event:** yêu cầu cho kết quả nghiệp vụ chính xác và hoàn tất trong thời gian mục tiêu.
- **Bad event:** yêu cầu hợp lệ không đạt điều kiện good, bao gồm lỗi server, timeout hoặc phản hồi nghiệp vụ sai theo định nghĩa SLI.
- **SLI:** good events / eligible events.
- **SLO:** SLI ≥ 99,9% trong cửa sổ 30 ngày.
- **Error budget:** tối đa 0,1% số eligible events trong cùng cửa sổ có thể là bad events.

Lưu ý: một request bị client hủy sau khi hệ thống đã ghi nhận giao dịch hoặc một lỗi do nhập sai thông tin thẻ có thể cần được phân loại riêng. **Thiết kế mẫu số và tiêu chí good/bad phải bám vào điều dịch vụ cam kết phục vụ**, không được tùy tiện loại các trường hợp bất lợi để làm đẹp SLI.

## 3. Bắt đầu từ trải nghiệm người dùng, không bắt đầu từ dashboard

Một SLI hữu ích xuất phát từ câu hỏi: **Người dùng đang cố hoàn tất công việc gì, điều kiện nào chứng tỏ dịch vụ đã giúp họ thành công?**

Ví dụ về những hành trình:

| Hành trình người dùng | Cách đo chất lượng thích hợp | Ví dụ điều kiện không đạt |
|---|---|---|
| Đăng nhập | Tỷ lệ phiên đăng nhập hợp lệ nhận được kết quả đúng trong thời gian mục tiêu | Lỗi 5xx, timeout, không cấp được phiên dù thông tin xác thực đúng |
| Thanh toán | Tỷ lệ giao dịch đủ điều kiện có kết quả rõ ràng, chính xác, đúng hạn | Giao dịch không hoàn tất, kết quả trạng thái sai, không xác định kết quả quá lâu |
| Tìm kiếm | Tỷ lệ truy vấn hợp lệ trả kết quả đúng định dạng trong ngưỡng độ trễ | Truy vấn timeout hoặc trả lỗi |
| Xử lý tác vụ bất đồng bộ | Tỷ lệ job được hoàn tất đúng trong thời hạn | Job treo, retry vô hạn, không hoàn tất trước deadline |
| Cập nhật báo cáo | Tỷ lệ bản cập nhật có dữ liệu đủ mới và đúng | Báo cáo cũ hơn ngưỡng cho phép |
| Lưu và đọc dữ liệu | Tỷ lệ thao tác được xác nhận bền vững và đọc lại chính xác | ACK thành công nhưng bản ghi không tồn tại hoặc sai |

Điểm nhấn ở đây là **kết quả nghiệp vụ**. API có thể trả HTTP 200 nhưng nội dung dữ liệu sai; một giao dịch có thể được ghi trong cơ sở dữ liệu nhưng người dùng không nhận được trạng thái. Nếu SLI chỉ đếm 5xx, những thất bại này có thể bị bỏ sót.

### 3.1. Metric hạ tầng vẫn có ích, nhưng có vai trò khác

Các metric CPU, bộ nhớ, số lượng replica, kết nối database, độ sâu hàng đợi và network packet loss rất hữu ích để **chẩn đoán nguyên nhân hoặc dự báo nguy cơ**. Chúng không nhất thiết là SLI trải nghiệm người dùng:

- CPU cao trên một node nhưng cân bằng tải vẫn hoạt động: chưa chứng minh người dùng bị ảnh hưởng.
- CPU bình thường nhưng logic tính tiền sai: người dùng đã chịu tác động lớn dù dashboard tài nguyên xanh.
- Queue depth tăng: có thể chỉ là đợt tải bình thường; cần biết **tuổi job**, khả năng xử lý và deadline nghiệp vụ.

Một chiến lược đo lường tốt kết hợp **SLI hướng người dùng** với metric hạ tầng để truy tìm nguyên nhân và chọn biện pháp giảm thiểu.

### 3.2. Chọn điểm đo thích hợp

Nguồn đo có thể gồm:

- **Từ client:** lỗi mà người dùng thực sự thấy, thời gian tải và khả năng thực hiện hành động. Cần xử lý tình huống client mất mạng, telemetry thất lạc hoặc phiên kết thúc sớm.
- **Tại ingress/API gateway:** bao phủ một phần lớn lưu lượng, dễ tính độ trễ và HTTP status; nhưng chưa chắc phát hiện sai nghiệp vụ phía sau.
- **Tại ứng dụng:** đo kết quả nghiệp vụ đúng nghĩa, ví dụ đơn hàng hoàn tất; cần bảo đảm phát sự kiện đầy đủ và không trùng.
- **Synthetic checks:** chủ động chạy hành trình mẫu để phát hiện tình huống không có lưu lượng. Cần phân biệt môi trường kiểm thử với tác động đến người thật.
- **Đối soát dữ liệu:** xác nhận trạng thái cuối cùng ở nguồn có thẩm quyền, nhất là thanh toán hoặc dữ liệu bất đồng bộ.

Không có điểm đo đơn lẻ nào luôn đủ. Khi có nhiều nguồn, cần biết chúng đo **cùng một đối tượng** hay các giai đoạn khác nhau của hành trình.

## 4. Ba họ SLI thường dùng trong ứng phó

### 4.1. Availability và success-rate SLI

Đây là tỷ lệ những tương tác hợp lệ hoàn tất với kết quả được xem là tốt.

~~~text
Success SLI = good_events / eligible_events
Error ratio = bad_events / eligible_events

Nếu mọi eligible event được phân loại thành đúng một trong good hoặc bad:
Error ratio = 1 - Success SLI
~~~

**Điều kiện quan trọng:** đẳng thức thứ hai chỉ đúng khi mọi đơn vị đủ điều kiện đều có phân loại và không bị đếm trùng. Các yêu cầu đang pending, bị mất telemetry, không rõ kết quả hoặc bị loại trừ cần có quy tắc rõ.

Ví dụ: trong 100.000 giao dịch hợp lệ, 99.850 đạt điều kiện good. SLI thành công là 99,85%, tỷ lệ bad là 0,15%. Nếu SLO yêu cầu 99,9%, mẫu đo này **không đạt SLO**.

### 4.2. Latency SLI

Độ trễ có thể được mô tả bằng phân vị p50, p95, p99 hoặc bằng **tỷ lệ yêu cầu đủ điều kiện đáp ứng trong một ngưỡng thời gian**.

Ví dụ về SLI dựa trên tỷ lệ:

~~~text
Latency SLI =
  số yêu cầu checkout hợp lệ hoàn tất đúng trong <= 800 ms
  / tổng số yêu cầu checkout hợp lệ

SLO minh họa: ít nhất 99% yêu cầu hợp lệ hoàn tất trong 800 ms,
trong cửa sổ 30 ngày.
~~~

Đếm tỷ lệ yêu cầu tốt giúp quy đổi trực tiếp thành error budget cho những yêu cầu vượt 800 ms. Còn phát biểu “p99 latency dưới 800 ms” là một cách mô tả chất lượng khác; **không nên tự quy đổi percentile thành số yêu cầu lỗi nếu thiếu dữ liệu phân phối và cách tính phù hợp**.

Phải quy định liệu request thất bại có được coi là bad trong latency SLI hay nằm trong SLI availability riêng. Nếu chỉ đo độ trễ của request thành công, có nguy cơ hệ thống vừa nhanh hơn trên các request còn lại vừa thất bại trên nhiều request khác.

### 4.3. Freshness, correctness và completion SLI

Đối với hệ thống dữ liệu và tác vụ bất đồng bộ:

- **Freshness:** tỷ lệ báo cáo/bản ghi có độ trễ cập nhật trong giới hạn, chẳng hạn mới không quá 10 phút.
- **Correctness:** tỷ lệ kết quả đúng sau kiểm tra đối chiếu hoặc nghiệp vụ.
- **Completion:** tỷ lệ job hoàn thành đúng trước deadline của công việc.

Ví dụ, SLO dữ liệu “99,5% thời điểm quan sát có báo cáo đủ mới, trong cửa sổ 7 ngày” sử dụng **các thời điểm kiểm tra** làm mẫu. Một SLO khác “99,5% batch hoàn thành trước thời hạn” sử dụng **batch đủ điều kiện** làm mẫu. Hai mục tiêu không dùng chung mẫu số; vì vậy cách tính error budget khác nhau.

## 5. Viết đặc tả SLI chính xác để tránh đánh giá sai tác động

Sự khác biệt một trường lọc có thể khiến SLI báo “tốt” khi người dùng đang gặp lỗi. Với mỗi SLI nên ghi:

| Thành phần | Câu hỏi phải trả lời | Ví dụ minh họa |
|---|---|---|
| **User journey** | Đang bảo vệ hành trình nào? | Checkout/payment confirmation |
| **Eligible population** | Đơn vị đo nào được tính? | Giao dịch hợp lệ từ người dùng tại production |
| **Good criteria** | Khi nào coi là đáp ứng kỳ vọng? | Kết quả đúng, chỉ một giao dịch, hoàn tất trong deadline |
| **Bad criteria** | Những thất bại nào được tính? | Timeout, lỗi server, kết quả không rõ quá hạn, sai trạng thái |
| **Exclusions** | Trường hợp nào loại và vì sao? | Truy vấn chủ động bị từ chối vì đầu vào không hợp lệ theo đặc tả |
| **Data source** | Lấy dữ liệu từ đâu, có thể mất/trễ mẫu không? | Event nghiệp vụ + gateway + kết quả đối soát |
| **Aggregation** | Tính trên request, giao dịch, phút hay chu kỳ batch? | Mỗi giao dịch hợp lệ |
| **Segments** | Cần tách theo nhóm nào? | Khu vực, tenant, phương thức thanh toán |
| **Window** | Khoảng thời gian nào? | Rolling 30 ngày |
| **Owner** | Ai cập nhật định nghĩa và đối chiếu số liệu? | Chủ dịch vụ checkout cùng SRE |

### 5.1. Các bẫy của mẫu số

**Bỏ sót yêu cầu không tới được backend.** Nếu gateway hoặc DNS gặp lỗi, các yêu cầu thất bại trước ứng dụng có thể không xuất hiện ở metric ứng dụng. SLI tại ứng dụng sẽ đánh giá cao hơn trải nghiệm thực. Có thể cần telemetry tại ingress, client hoặc synthetic probes.

**Loại trừ quá nhiều trường hợp.** Các lỗi nghiệp vụ có thể là do người dùng nhập sai thật, nhưng có thể cũng do logic validation hỏng. Chỉ loại khi có nguyên tắc được công bố, kiểm chứng và áp dụng nhất quán.

**Thiếu lưu lượng.** Tỷ lệ 100% thành công của 0 yêu cầu là **không xác định**; không nên coi nó là bằng chứng dịch vụ hoạt động. Cần theo dõi traffic drop, synthetic checks hoặc tín hiệu có tính độc lập.

**Đếm trùng do retry.** Một hành động người dùng có thể tạo nhiều request. SLI trên request và SLI trên giao dịch nghiệp vụ có thể cho kết quả khác. Với thanh toán, cần hiểu idempotency, trạng thái pending và số lần thử.

**Trễ telemetry.** Event hoàn tất có thể xuất hiện sau vài phút, khiến tỷ lệ gần thời gian thực tạm thời sai. Cần có chính sách xử lý dữ liệu đến muộn và đối chiếu sau.

### 5.2. Ví dụ PromQL minh họa

Giả sử ứng dụng xuất counter **service_requests_total** với các nhãn service, eligible và result, trong đó result chỉ có success/failure cho request đã xác định kết quả. Tỷ lệ lỗi 5 phút:

~~~promql
sum(rate(service_requests_total{
  service="checkout", eligible="true", result="failure"
}[5m]))
/
sum(rate(service_requests_total{
  service="checkout", eligible="true"
}[5m]))
~~~

Truy vấn thể hiện ý tưởng; cần điều chỉnh theo tên metric/nhãn thực tế và bảo đảm các series đếm cùng loại đối tượng. Khi mẫu số bằng 0, thiếu dữ liệu, ít traffic hoặc có trạng thái pending, phải xử lý rõ ràng thay vì ngầm hiểu giá trị thu được là chất lượng thực. Tỷ lệ lỗi của **request** cũng không tự chứng minh tỷ lệ lỗi của **giao dịch**.

## 6. Thiết lập SLO: mục tiêu và cửa sổ đo

Một SLO tốt gồm ít nhất: **SLI cụ thể + mức mục tiêu + phạm vi + cửa sổ đo**. Ví dụ:

> Trong các giao dịch thanh toán hợp lệ của người dùng production, ít nhất **99,9%** phải hoàn tất với trạng thái chính xác trong **30 ngày rolling**. Chỉ số được tính từ sự kiện nghiệp vụ đã đối chiếu; có dashboard cho từng khu vực và từng loại giao dịch trọng yếu.

SLO không nên được chọn tùy ý chỉ vì số 99,99% nghe có vẻ chuyên nghiệp. Cần cân nhắc:

1. **Kỳ vọng và mức chịu đựng của người dùng.** Ứng dụng xem ảnh có thể chấp nhận suy giảm khác hệ thống chuyển tiền hoặc báo cáo thời hạn pháp lý.
2. **Năng lực kiến trúc và lịch sử đo.** Đặt mục tiêu quá xa thực tế có thể biến mọi ngày thành trạng thái báo động, mất khả năng ưu tiên.
3. **Giá trị của cải tiến.** Mức tăng từ 99,9% lên 99,99% đòi hỏi giảm sai lệch cho phép mười lần, có thể tốn chi phí đáng kể.
4. **Phân đoạn và phụ thuộc.** SLO toàn cầu có thể cần các mục tiêu bổ sung cho hành trình/khách hàng quan trọng.
5. **Cửa sổ phù hợp.** 7 ngày phù hợp một số luồng vận hành, 30 ngày thường hữu ích để theo dõi xu hướng; cần thống nhất thay vì đổi cửa sổ khi kết quả xấu.

### 6.1. Rolling window và calendar window

- **Rolling window:** mỗi thời điểm tính lại trên khoảng thời gian liên tục phía trước, ví dụ 30 ngày gần nhất.
- **Calendar window:** tính theo kỳ cố định, ví dụ từ ngày đầu đến cuối tháng.

Cả hai đều có ưu nhược điểm. Rolling window tránh bước nhảy vào đầu tháng và phản ánh liên tục; calendar window thuận tiện báo cáo theo kỳ. Trong mọi trường hợp, phải thống nhất **thời điểm tính, dữ liệu đến muộn và cách xử lý các kỳ chồng nhau**.

### 6.2. Request-based và time-based SLO

**Request-based:** mỗi yêu cầu/giao dịch hợp lệ có trọng số như nhau, ngân sách lỗi phụ thuộc số lượng yêu cầu.

**Time-based:** mỗi khoảng thời gian đủ điều kiện hoặc mỗi lần kiểm tra có trọng số theo thiết kế, ví dụ tỷ lệ số phút mà dịch vụ vượt/ngã dưới ngưỡng cho phép.

Hai mô hình có thể phản ánh tác động khác nhau:

- Một đợt cao điểm có rất nhiều request lỗi trong 5 phút sẽ tiêu hao **nhiều ngân sách request-based**.
- SLO dựa trên từng phút có thể coi năm phút xấu là năm đơn vị không đạt, bất kể lưu lượng trong từng phút.

Chọn mô hình dựa trên điều người dùng quan tâm; **không đổi qua lại để có số liệu đẹp hơn**.

## 7. Tính ngân sách lỗi theo SLO

### 7.1. Công thức cho SLI tỷ lệ yêu cầu thành công

Nếu:

- \(N\) là tổng số yêu cầu/giao dịch hợp lệ trong cửa sổ.
- \(S\) là mục tiêu SLO biểu diễn dưới dạng tỷ lệ, ví dụ 0,999.
- \(B\) là số đơn vị bad tối đa tương ứng với ngân sách lỗi.

Thì:

\[
B = N(1 - S)
\]

Trong bài toán đếm nguyên, cần thống nhất quy tắc làm tròn cho ngưỡng và điều kiện so sánh. Với 1.000.000 yêu cầu và SLO 99,9%:

\[
B = 1.000.000 \times (1 - 0{,}999) = 1.000
\]

Nghĩa là trong **cùng cửa sổ và cùng mẫu số**, dịch vụ có ngân sách tương ứng **1.000 yêu cầu bad**. Nếu đã ghi nhận 600 yêu cầu bad thì còn:

\[
B_{\text{remaining}} = 1.000 - 600 = 400
\]

Phần ngân sách đã tiêu hao là \(600/1.000 = 60\%\); phần còn lại \(40\%\). Nếu có 1.050 bad events trên một triệu eligible events, SLI đạt 99,895%, thấp hơn SLO 99,9% và ngân sách đã vượt 50 đơn vị.

### 7.2. Bảng ví dụ trên cùng 1.000.000 yêu cầu hợp lệ

| SLO | Tỷ lệ bad cho phép | Ngân sách bad tương ứng | Khi có 600 bad |
|---|---:|---:|---|
| **99%** | 1% | 10.000 | Đã sử dụng 6% ngân sách |
| **99,9%** | 0,1% | 1.000 | Đã sử dụng 60% ngân sách |
| **99,95%** | 0,05% | 500 | Vượt ngân sách 100 |
| **99,99%** | 0,01% | 100 | Vượt ngân sách 500 |

Đây là phép tính số học, **không phải khuyến nghị mọi dịch vụ dùng cùng SLO**. Các tỷ lệ khác nhau thể hiện mức chấp nhận rủi ro khác nhau và phải được chọn theo mục tiêu sản phẩm.

### 7.3. Ngân sách lỗi phụ thuộc lưu lượng đối với request-based SLO

Với request-based SLO, tổng số eligible events trong một rolling window **thay đổi theo thời gian và lưu lượng**. Nếu chưa kết thúc cửa sổ, con số ngân sách từ dự báo lưu lượng chỉ là **ước tính để lập kế hoạch**. Việc dự đoán 1.000.000 yêu cầu rồi tuyên bố chính xác còn 400 bad “cho cả tháng” có thể sai khi lưu lượng thực tế khác dự báo.

Khi đo, nên tính từ **dữ liệu thực trong cùng cửa sổ**, đồng thời cung cấp dự báo nếu người điều phối cần ước lượng rủi ro. Không trừ số bad hôm nay khỏi ngân sách của một cửa sổ khác.

### 7.4. Ngân sách theo thời gian

Nếu SLO được định nghĩa trực tiếp là **99,9% số phút dịch vụ ở trạng thái tốt** trong cửa sổ giả định 30 ngày liên tục:

- Có \(30 \times 24 \times 60 = 43.200\) phút trong cửa sổ.
- Phần không đạt tương ứng \(43.200 \times 0,001 = 43,2\) phút.

Đây là cách minh họa một **SLO time-based với từng phút có trọng số theo thiết kế**, không phải phép chuyển đổi tự động từ mọi SLO request-based sang thời gian downtime. Chẳng hạn, nếu mỗi phút được phân loại good/bad trọn vẹn, ngân sách theo đơn vị phút nguyên còn phụ thuộc quy tắc phân loại và làm tròn.

## 8. Burn rate: tốc độ tiêu hao ngân sách lỗi

**Burn rate** so sánh tốc độ lỗi hiện tại với mức lỗi trung bình có thể chấp nhận theo SLO:

\[
\text{Burn rate} =
\frac{\text{Observed bad-event ratio}}{1 - \text{SLO target}}
\]

Với SLO 99,9%, tỷ lệ bad cho phép là 0,1% (= 0,001):

| Tỷ lệ bad quan sát được | Burn rate | Ý nghĩa |
|---|---:|---|
| **0,02%** | 0,2× | Đang tiêu hao chậm hơn tốc độ trung bình cho phép |
| **0,1%** | 1× | Đang tiêu hao đúng tốc độ trung bình cho phép |
| **0,5%** | 5× | Đang tiêu hao nhanh gấp 5 lần |
| **2%** | 20× | Đang tiêu hao nhanh gấp 20 lần |
| **10%** | 100× | Suy giảm rất nặng theo chỉ số đã định nghĩa |

**Burn rate 20× không có nghĩa 20% người dùng bị ảnh hưởng.** Nó chỉ nói tỷ lệ bad hiện tại gấp 20 lần ngưỡng bad của SLO. Với SLO 99,9%, burn rate 20× tương ứng tỷ lệ bad 2%, nếu việc đo và phân loại đúng.

### 8.1. Ví dụ: một đợt lỗi tiêu hao bao nhiêu ngân sách?

Giả sử thống kê hoàn chỉnh cho một cửa sổ 30 ngày có:

- Tổng số giao dịch hợp lệ: **1.000.000**.
- SLO thành công: **99,9%** → tổng ngân sách **1.000 bad transactions**.
- Trước đợt incident đang xét đã có **500 bad transactions**.
- Trong **10 phút** xảy ra incident, có **10.000 giao dịch hợp lệ**, trong đó **300 thất bại**.

Ta tính được:

1. **Tỷ lệ lỗi trong incident:** \(300 / 10.000 = 3\%\).
2. **Burn rate trong 10 phút:** \(3\% / 0,1\% = 30\times\).
3. **Ngân sách tiêu hao bởi incident:** \(300 / 1.000 = 30\%\) của tổng ngân sách trong cửa sổ.
4. **Ngân sách còn trước incident:** \(1.000 - 500 = 500\) đơn vị; riêng incident tiêu hao \(300/500 = 60\%\) phần còn lại ở thời điểm trước đó.
5. **Sau incident:** tổng bad là 800 trên toàn cửa sổ; còn 200 đơn vị, tương ứng 20% ngân sách ban đầu.

Đây là ví dụ **hồi cứu theo một cửa sổ đã có đủ tổng lưu lượng 1.000.000**. Trong sự cố đang diễn ra, chưa biết chắc tổng lưu lượng cuối kỳ; mức tiêu hao dự báo phải được ghi rõ là **ước tính**.

Tại sao trường hợp này khẩn cấp? Không chỉ vì burn rate 30×, mà còn vì **300 giao dịch thực của người dùng đã thất bại trong 10 phút** và phần ngân sách còn lại bị thu hẹp mạnh. IC cần kết hợp bằng chứng này với loại giao dịch, số khách hàng, khu vực và nguy cơ dữ liệu.

### 8.2. Liên hệ burn rate với thời gian: điều kiện áp dụng

Với một SLO được phân bổ đều trên 30 ngày (= 720 giờ), nếu **có thể giả định** đơn vị đo phân bố đều theo thời gian, tỷ lệ ngân sách bị tiêu hao trong khoảng \(t\) giờ xấp xỉ:

\[
\text{Fraction of budget consumed} \approx
\text{Burn rate} \times \frac{t}{720}
\]

Ví dụ, **14,4× trong 1 giờ** tương ứng \(14,4/720 = 2\%\) ngân sách 30 ngày **theo giả định phân bố đều**. Cách hình dung này hữu ích khi thiết kế cảnh báo.

Tuy nhiên, ở một dịch vụ có nhiều giao dịch vào giờ cao điểm, 1 giờ có thể chứa tỷ trọng lớn của toàn bộ yêu cầu trong 30 ngày. Khi đó, **không thể dùng tỉ lệ thời gian để tính chính xác số request-based budget đã mất**. Phải dùng số eligible/bad events thực và mẫu số cùng cửa sổ. Với time-based SLO, cần tính theo các khoảng thời gian và quy tắc phân loại đã chọn.

### 8.3. Burn rate khác tỷ lệ lỗi tức thời

Một tỷ lệ bad 1% có thể là **10×** nếu SLO 99,9%, nhưng chỉ là **1×** nếu SLO 99%. SLO định nghĩa ngữ cảnh để hiểu mức sai lệch. Ngược lại, hai dịch vụ cùng burn rate 10× có thể có ảnh hưởng tuyệt đối rất khác nhau nếu số người dùng, lượng yêu cầu và tính quan trọng của chức năng khác nhau.

Khi truyền thông incident, không chỉ thông báo “burn rate 30×”; nên diễn giải thêm **tỷ lệ lỗi, số giao dịch bị ảnh hưởng, phạm vi và xu hướng**.

## 9. Từ SLI và burn rate đến cảnh báo có hành động

Một cảnh báo tốt giúp đội trực biết khi nào cần kiểm tra hoặc huy động, đồng thời tránh tình trạng hàng trăm alert lặp lại trên cùng một sự cố.

### 9.1. Vì sao cần nhiều cửa sổ?

- **Cửa sổ ngắn** (ví dụ 5 phút) bắt nhanh sự cố tăng mạnh, nhưng dễ bị dao động hoặc outlier.
- **Cửa sổ dài** (ví dụ 1 giờ) phản ánh mức suy giảm bền hơn, nhưng phản ứng chậm nếu chỉ đợi đủ thời gian.
- **Multi-window burn-rate alerting** kết hợp hai khoảng quan sát để chỉ báo khi mức tiêu hao vừa đủ lớn, vừa có dấu hiệu đang tiếp diễn; cần thiết kế theo lượng dữ liệu và đặc điểm sản phẩm.

Ví dụ chính sách minh họa, **không phải ngưỡng áp dụng chung**:

| Mục đích | Cửa sổ dài | Cửa sổ ngắn | Ý định |
|---|---|---|---|
| Phát hiện tiêu hao cực nhanh | 1 giờ | 5 phút | Phản ứng nhanh khi cả mức xu hướng và trạng thái gần nhất đều nghiêm trọng |
| Phát hiện suy giảm kéo dài | 6 giờ | 30 phút | Không bỏ qua lỗi nhẹ hơn nhưng duy trì nhiều giờ |
| Theo dõi sai lệch dài hạn | 1–3 ngày | Một cửa sổ ngắn hơn tương ứng | Đưa vào công việc độ tin cậy trước khi ngân sách bị tiêu hết |

Một tổ chức có thể dùng mốc **14,4×** cho trường hợp burn mạnh như một tham số tham khảo, sau đó xác định policy notification/paging bằng dữ liệu thực. Tùy ngưỡng, cửa sổ và quy tắc kết hợp, hệ thống giám sát có thể đánh đổi giữa độ nhạy, độ trễ phát hiện và số lần báo giả.

### 9.2. Phân biệt page, ticket và dashboard

| Kênh xử lý | Khi nào thích hợp | Điều mong đợi |
|---|---|---|
| **Page on-call** | Tín hiệu có khả năng yêu cầu con người hành động ngay để giảm tác động hiện tại hoặc nguy cơ cấp bách | Có người nhận xử lý, xem runbook, xác minh tác động và mở incident nếu đủ tiêu chí |
| **Ticket/action item** | Sai lệch cần cải tiến trong ngày/tuần, ít cần phản ứng ngay | Có chủ sở hữu, mức ưu tiên và kế hoạch |
| **Dashboard/report** | Theo dõi xu hướng, phân tích và lập kế hoạch dung lượng/độ tin cậy | Dữ liệu đủ tin cậy và có ngữ cảnh |

Không nên đánh thức on-call chỉ vì một tỷ lệ nhỏ dao động trên lưu lượng cực thấp, cũng không nên làm mọi cảnh báo im lặng chỉ để giảm số lượng page. Việc chọn kênh phải dựa trên **khả năng hành động và hậu quả nếu không hành động**.

### 9.3. Ví dụ cấu hình logic cảnh báo

~~~yaml
# Mẫu minh họa ý tưởng, không phải cấu hình hợp lệ của một sản phẩm cụ thể.
slo:
  name: checkout_valid_payment_success
  target: 0.999
  window: rolling_30d
  good_event: eligible_payment_completed_correctly_and_on_time
  eligible_event: valid_payment_attempt

alert_policy:
  urgent_page:
    evaluate:
      - "burn_rate_1h >= 14.4"
      - "burn_rate_5m >= 14.4"
    combine: all
    additionally_check: traffic_volume_and_impact
    route_to: checkout_oncall
  sustained_degradation:
    evaluate:
      - "burn_rate_6h above team_defined_threshold"
      - "burn_rate_30m above team_defined_threshold"
    combine: all
    route_to: checkout_reliability_queue
~~~

Đây là **bản phác thảo chính sách**, không nên sao chép nguyên văn để triển khai. Các công cụ giám sát có cú pháp, ngữ nghĩa cửa sổ, timeout và cách tính khác nhau. Cần kiểm thử trên dữ liệu lịch sử và diễn tập để xác minh alert phát đúng trường hợp, không gây nhiễu và có đường escalation thật.

## 10. SLI/SLO hỗ trợ phân cấp SEV nhưng không tự quyết định SEV

**Severity (SEV)** đánh giá tác động và tính cấp bách của **incident hiện tại**. SLO đánh giá chất lượng dịch vụ trên một cửa sổ đo đã định nghĩa. Hai khái niệm có liên hệ nhưng không đồng nhất.

| Tình huống | Bằng chứng SLI/SLO | Những yếu tố khác phải xét | Quyết định cần cân nhắc |
|---|---|---|---|
| Thanh toán thất bại tăng nhanh ở mọi vùng | Tỷ lệ lỗi và burn rate rất cao | Luồng cốt lõi, số giao dịch, nguy cơ trạng thái tiền không rõ | Có thể cần SEV1 và Incident Command theo tiêu chí tổ chức |
| Tổng SLI vẫn đạt nhưng một khu vực không đăng nhập được | Tổng hợp che lỗi phân đoạn | Tác động nghiêm trọng với người dùng vùng đó | Mở/leo thang incident dù SLO tổng hợp chưa vi phạm |
| Một ứng dụng không có traffic lúc đêm, synthetic check thất bại | Không đủ request để tính tỷ lệ thành công thực | Khả năng toàn bộ chức năng đã ngừng, thời gian sẽ có người dùng quay lại | Xác minh qua probes và rủi ro; không coi 0 request là 100% tốt |
| SLO đã vi phạm do nhiều lỗi cũ nhưng hiện tại dịch vụ ổn | Ngân sách của cửa sổ đã âm | Chưa có tác động trực tiếp đang diễn ra | Ưu tiên cải tiến độ tin cậy, chưa chắc cần incident khẩn mới |
| Một giao dịch quan trọng bị ghi trùng dù SLI tổng thể 99,99% | Phần trăm vẫn nhìn tốt | Rủi ro tiền, dữ liệu, nghĩa vụ và uy tín | Có thể kích hoạt incident nghiêm trọng vì tác hại cụ thể |

SEV nên xét đồng thời **quy mô, mức suy giảm, tính quan trọng của chức năng, thời lượng, xu hướng lan rộng, dữ liệu và nghĩa vụ đối với người dùng**. Mỗi tổ chức cần định nghĩa ngưỡng và vai trò rõ, không có bảng “burn rate X luôn bằng SEV Y” dùng chung.

### 10.1. Hiệu ứng che khuất trong số liệu tổng hợp

Ví dụ một cửa sổ có:

- **Vùng A:** 1.000 giao dịch; 300 thất bại → tỷ lệ lỗi **30%**.
- **Các vùng còn lại:** 999.000 giao dịch; không có lỗi.
- **Toàn hệ thống:** 1.000.000 giao dịch; 300 thất bại → tỷ lệ lỗi **0,03%**, tức thành công **99,97%**.

Với SLO tổng thể 99,9%, dịch vụ vẫn **đạt SLO trên cửa sổ đó**, nhưng người dùng vùng A đang gặp tổn hại lớn. Vì vậy, đội vận hành phải quan sát phân đoạn theo khu vực, tenant, loại giao dịch hoặc hành trình có ý nghĩa. Nếu dùng mỗi SLI toàn cầu để quyết định không mở incident, tổ chức có thể bỏ mặc một nhóm người dùng bị lỗi nghiêm trọng.

### 10.2. Một mục tiêu đạt không có nghĩa người dùng an toàn

Một lỗi tính tiền, mất tính toàn vẹn dữ liệu, trả kết quả sai hoặc rủi ro bảo mật có thể chỉ chiếm một số rất nhỏ request nhưng hậu quả lớn. Error budget **không cho phép** dùng lập luận “vẫn còn dung sai 0,1% nên không cần xử lý” để bỏ qua các tác hại này.

Ngược lại, một SLO bị bỏ lỡ do lỗi đã kết thúc trong quá khứ có thể thúc đẩy việc dừng phát hành rủi ro, tăng ưu tiên sửa dài hạn hoặc xem lại kiến trúc, nhưng không nhất thiết tự động cần cuộc họp SEV1 ngay lúc này.

## 11. Dùng chỉ số trong Incident Command và vòng đời ứng phó

~~~mermaid
flowchart TD
    A["SLI xấu, burn rate tăng, synthetic check hoặc người dùng báo lỗi"] --> B["Triage: xác minh tín hiệu và phạm vi ảnh hưởng"]
    B --> C{"Tác động hoặc nguy cơ đủ cần incident?"}
    C -- "Chưa" --> D["Theo dõi, kiểm tra metric và tạo ticket cải tiến nếu cần"]
    C -- "Có" --> E["Khai báo, đánh giá SEV, chỉ định Incident Commander"]
    E --> F["Đặt mục tiêu giảm thiểu và tiêu chí khôi phục"]
    F --> G["Chọn biện pháp có kiểm soát: rollback, feature flag, failover..."]
    G --> H["Đo lại SLI theo phân đoạn và xác minh hành trình người dùng"]
    H --> I{"Đạt tiêu chí và ổn định?"}
    I -- "Không" --> J["Cập nhật phạm vi, giả thuyết, rủi ro và hành động"]
    J --> G
    I -- "Có" --> K["IC xác nhận phục hồi, giao xử lý hậu quả còn lại"]
    K --> L["Cập nhật khách hàng, postmortem, SLO/alert/runbook và diễn tập"]
~~~

Trong quy trình này:

1. **Phát hiện:** alert theo burn rate hoặc SLI giúp gọi người trực; ticket khách hàng và synthetic checks có thể bổ sung tín hiệu còn thiếu.
2. **Triage:** phân tách lỗi thật và lỗi đo; đối chiếu SLI toàn cầu với phân đoạn; xem xu hướng, hệ thống phụ thuộc, số người chịu tác động.
3. **Khai báo và phân cấp:** dùng dữ kiện định lượng để giải thích quyết định SEV, nhưng vẫn xét hậu quả dữ liệu và giá trị nghiệp vụ.
4. **Điều tra và giảm thiểu:** theo dõi SLI trước/sau từng biện pháp; đánh giá nếu có cải thiện thật hay chỉ thay đổi mẫu số.
5. **Xác nhận khôi phục:** SLI đạt mức chấp nhận, các hành trình và hậu quả dữ liệu được kiểm tra, có khoảng quan sát phù hợp.
6. **Học hỏi:** so sánh thời gian người dùng thực sự bị ảnh hưởng với thời gian alert/page; bổ sung chỉ số/guardrail nếu có điểm mù.

### 11.1. Incident Commander cần dashboard gì?

Một dashboard trong incident nên cho phép trả lời nhanh:

- SLI chính của hành trình bị ảnh hưởng: good/bad, lưu lượng đủ điều kiện và tổng số bad.
- Các phân đoạn quan trọng: vùng, khách hàng, loại giao dịch, phiên bản mới/cũ.
- Thời điểm bắt đầu suy giảm, thời điểm alert và thay đổi liên quan.
- Burn rate ở những cửa sổ đã thống nhất và ngân sách còn lại có định nghĩa rõ.
- Metric chẩn đoán: độ trễ, saturation, queue age, lỗi phụ thuộc, retry, DLQ.
- Bằng chứng khôi phục: synthetic checks, kết quả nghiệp vụ, dữ liệu pending/cần đối soát.

Không cần đổ tất cả metric vào một trang. Dashboard phục vụ IC phải ưu tiên **tác động, xu hướng, quyết định tiếp theo**; dashboard của người điều tra có thể chi tiết hơn.

## 12. Ví dụ tính toán đầy đủ: sự cố thanh toán và quyết định giảm thiểu

**Bối cảnh giả định:** Checkout có SLO thành công **99,9% trong cửa sổ 30 ngày** cho giao dịch hợp lệ. Hệ thống phân đoạn theo khu vực, lưu lịch sử deployment và có quy trình Incident Command.

### 12.1. Dữ kiện trước và trong sự cố

Trước giờ cao điểm, dashboard cho thấy:

- Cửa sổ 30 ngày đã ghi nhận nhiều request; nhóm dùng số liệu thực để theo dõi budget và dự báo khoảng còn lại.
- Một rollout cấu hình timeout bắt đầu lúc **09:00**.
- Từ **09:05**, giao dịch checkout lỗi nhiều hơn ở một khu vực.
- Từ **09:08**, alert nhiều cửa sổ xác nhận xu hướng vượt ngưỡng và on-call nhận page.
- Trong 10 phút phân tích, có **10.000 giao dịch đủ điều kiện**, **300 bad events** → tỷ lệ lỗi **3%**, burn rate **30×** theo SLO 99,9%.
- Support xác nhận người dùng không hoàn tất được đơn; một số giao dịch phía client timeout nhưng trạng thái phía nhà cung cấp thanh toán chưa rõ.

**Tác động vận hành** đã đủ đáng quan tâm dù chưa biết root cause. Phân loại SEV cần dựa vào số người/giao dịch bị ảnh hưởng, vai trò của checkout, phân đoạn khu vực và nguy cơ giao dịch trùng.

### 12.2. Một timeline ra quyết định

| Thời gian (UTC+7) | Hoạt động | Bằng chứng và mục tiêu |
|---|---|---|
| **09:00** | Cấu hình timeout mới được triển khai | Deployment event để tương quan, chưa tự kết luận nguyên nhân |
| **09:05** | Tỷ lệ thất bại bắt đầu tăng tại khu vực A | SLI theo khu vực và event nghiệp vụ |
| **09:08** | Burn-rate alert và phản ánh khách hàng | On-call xác minh tác động, ước lượng phạm vi |
| **09:11** | Khai báo incident, gán SEV theo chính sách; chỉ định IC | Ưu tiên giảm ảnh hưởng và bảo vệ giao dịch chưa rõ trạng thái |
| **09:15** | Communications lead gửi bản cập nhật đầu tiên | Nêu phạm vi đã biết, hướng dẫn an toàn, mốc cập nhật tiếp |
| **09:21** | Technical lead đề xuất rollback sau khi kiểm tra tương thích | Ghi rủi ro, người thao tác và tiêu chí dừng |
| **09:26** | Rollback hoàn tất | Theo dõi SLI ngắn/dài và cả kết quả giao dịch đầu cuối |
| **09:35** | SLI và thử nghiệm nghiệp vụ cải thiện rõ | Tiếp tục quan sát; chưa tự đóng vì giao dịch pending |
| **09:44** | Giao dịch mới ổn định ở các khu vực kiểm tra; chưa còn tín hiệu lỗi mới | IC xác nhận restored đối với luồng mới với bằng chứng cụ thể |
| **10:10** | Nhóm đối soát tiếp tục xử lý giao dịch pending | Hậu quả còn lại có chủ sở hữu, cập nhật cho support |
| **Sau đó** | Postmortem và action items | Sửa kiểm thử timeout, canary, alert và runbook |

Thời gian, số đo và trạng thái là **dữ liệu minh họa**, không phải báo cáo thực tế.

### 12.3. Giải thích SLI cho người ngoài nhóm SRE

Thay vì nói riêng “burn rate 30×”, communications lead có thể chuyển dữ kiện thành:

> **09:15 (UTC+7) – Đang xử lý.** Chúng tôi đã xác nhận một phần người dùng tại khu vực A gặp lỗi khi hoàn tất thanh toán từ khoảng 09:05. Trong khoảng đo gần nhất, tỷ lệ giao dịch thất bại của luồng bị ảnh hưởng tăng đáng kể. Đội kỹ thuật đã bắt đầu biện pháp giảm thiểu và đang kiểm tra các giao dịch có trạng thái chưa rõ. Chúng tôi sẽ cập nhật tình hình tiếp vào **09:30 (UTC+7)** hoặc sớm hơn nếu có thay đổi lớn.

Thông điệp được xây trên **tác động đã xác minh và tình trạng hành động**, không suy đoán nguyên nhân hoặc hứa giờ sửa xong chưa có cơ sở. Nếu có hướng dẫn không thử lại giao dịch chưa rõ trạng thái, cần được đội thanh toán xác nhận an toàn trước khi công bố.

### 12.4. Dùng chỉ số để xác minh khôi phục

Đội có thể kết luận luồng thanh toán mới restored khi:

1. Tỷ lệ good events của checkout ở các khu vực bị ảnh hưởng trở lại mức chấp nhận đã thống nhất.
2. Độ trễ thực, trạng thái nghiệp vụ và giao dịch thử an toàn đạt tiêu chí.
3. Không còn dấu hiệu phát sinh giao dịch trùng hoặc lỗi mới liên quan tới biện pháp khôi phục.
4. Số giao dịch pending và backlog có số liệu, chủ sở hữu cùng kế hoạch đối soát.
5. Dịch vụ duy trì ổn định trong khoảng quan sát phù hợp với đặc tính hệ thống.

**Không cần đợi SLO rolling 30 ngày quay lại ngưỡng 99,9% để tuyên bố luồng hiện tại đã phục hồi.** Một incident có thể đã hết ảnh hưởng nhưng SLO của cửa sổ vẫn vi phạm do lỗi trong quá khứ. Ngược lại, SLO rolling vẫn đạt không đủ để khẳng định một luồng hiện tại đã hồi phục nếu còn tác động tới một phân khúc.

## 13. Xác minh khôi phục: SLO dài hạn và trạng thái hiện tại khác nhau

Đây là điểm dễ gây nhầm nhất khi dùng SLI/SLO trong incident.

**SLO đánh giá chất lượng qua một cửa sổ**; một lần khôi phục phải dựa trên **bằng chứng hiện tại** của hành trình người dùng. Ví dụ, sự cố 30 phút làm SLO 30 ngày tụt xuống 99,8%. Sau rollback, mọi giao dịch mới đều đúng và ổn định; SLO 30 ngày vẫn thấp hơn mục tiêu trong nhiều ngày vì phần lịch sử xấu chưa ra khỏi cửa sổ rolling. Điều đó không có nghĩa dịch vụ vẫn đang hỏng.

Tương tự, một dịch vụ có SLO 30 ngày 99,95% nhưng ngay lúc này phát sinh lỗi ghi hàng loạt cần ứng cứu. Chờ đến khi SLO 30 ngày vi phạm mới mở incident là phản ứng quá muộn.

### 13.1. Checklist bằng chứng

| Câu hỏi | Dữ liệu cần xem | Sai lầm tránh |
|---|---|---|
| Luồng chính hoạt động lại chưa? | Success SLI ở cửa sổ phù hợp, synthetic check, nghiệp vụ đầu cuối | Chỉ dựa vào CPU hoặc HTTP 200 |
| Mọi phân khúc quan trọng đã phục hồi? | SLI theo vùng/tenant/phương thức | Chỉ dựa vào tỷ lệ toàn hệ thống |
| Dữ liệu có còn hậu quả? | Giao dịch pending, replay queue, đối soát, DLQ | Đóng incident khi 5xx hết nhưng dữ liệu chưa ổn |
| Có tái phát sau thay đổi? | Quan sát đủ thời gian, metric phụ thuộc và retry | Công bố restored ngay sau rollback |
| Còn việc cần bàn giao? | Ticket, bug/problem, action owner, giờ cập nhật | Mất phần việc khi người trực hết ca |

SLI tốt **hỗ trợ** xác minh, không thay thế kiểm tra tính đúng đắn của dữ liệu và kết quả người dùng.

## 14. SLA, RTO, RPO và error budget: những ràng buộc bổ sung

| Thuật ngữ | Trả lời câu hỏi gì? | Liên hệ với SLI/SLO khi incident |
|---|---|---|
| **SLA (Service Level Agreement)** | Đơn vị cung cấp đã cam kết điều gì với khách hàng/đối tác? | Có thể liên quan nghĩa vụ thông báo, mức dịch vụ hoặc bồi hoàn; không mặc nhiên giống SLO nội bộ |
| **RTO (Recovery Time Objective)** | Mục tiêu cần khôi phục chức năng sau gián đoạn trong khoảng thời gian nào? | Hướng dẫn chuẩn bị khôi phục; không phải chứng cứ hệ thống đã thực sự restored |
| **RPO (Recovery Point Objective)** | Nếu phải khôi phục dữ liệu, mức mất dữ liệu tối đa theo thời gian được hoạch định là bao nhiêu? | Đặt giới hạn khi chọn backup/failover; không tự động chấp nhận mất dữ liệu của mọi loại giao dịch |
| **SLI/SLO** | Chất lượng đang đo và mục tiêu trong cửa sổ là gì? | Định lượng suy giảm và so với mục tiêu |
| **Error budget** | Dung sai so với SLO còn/đã tiêu hao bao nhiêu? | Cung cấp ngữ cảnh rủi ro và ưu tiên công việc độ tin cậy |

Ví dụ: đội có RTO 30 phút trong kế hoạch khôi phục thảm họa, SLO availability 99,9% và SLA hỗ trợ phản hồi trong 15 phút. Ba con số không có nghĩa “mọi incident phải là SEV1 nếu kéo dài 15 phút”, cũng không cho phép hứa khôi phục đúng 30 phút nếu tình hình thực tế chưa có căn cứ.

**SLA** là cam kết theo điều khoản cụ thể; **SLO** thường là mục tiêu chất lượng mà đội dùng để điều hành. Một tổ chức có thể đặt SLO nội bộ cao hơn SLA để có biên an toàn nhưng cách triển khai phụ thuộc sản phẩm.

## 15. Sai lệch số liệu và tác dụng phụ của chỉ số

Không thể đánh giá tác động tốt nếu dữ liệu thiếu hoặc cách sử dụng chỉ số tạo ra hành vi sai.

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ đo API 5xx | Không thấy lỗi nghiệp vụ, dữ liệu sai hoặc timeout phía client | Bổ sung SLI theo hành trình, trạng thái thực |
| Không phân đoạn người dùng | Lỗi nghiêm trọng ở một vùng bị che bởi số liệu toàn cầu | Theo dõi theo khu vực/tenant/luồng có ý nghĩa |
| Coi 0 traffic là 100% thành công | Bỏ qua sự cố DNS, kết nối hoặc thiếu telemetry | Synthetic checks, traffic-drop signal và kiểm tra nguồn đo |
| Dùng ngân sách dự báo như số chính xác | Kết luận sai khi lưu lượng biến động | Phân biệt số liệu hoàn chỉnh, rolling thực và dự báo |
| Đổi mẫu số/cửa sổ sau khi có sự cố | Làm chỉ số thiếu nhất quán và khó so sánh | Chốt định nghĩa, ghi lại phiên bản SLI/SLO và lý do thay đổi |
| Gán SEV tự động chỉ theo burn rate | Bỏ qua rủi ro dữ liệu, tác động nghiệp vụ hoặc ngược lại báo động quá mức | Kết hợp chỉ số với đánh giá ảnh hưởng thực tế |
| Đóng incident khi SLO rolling vẫn thấp hoặc vừa nhích lên | Nhầm mục tiêu dài hạn với trạng thái hiện tại | Xác minh bằng SLI gần thời gian thực, end-to-end và dữ liệu |
| Phạt nhóm vì error budget âm hoặc số incident cao | Khuyến khích không khai báo, giấu lỗi hoặc loại trừ mẫu đo bất lợi | Dùng số liệu để học hỏi và ưu tiên cải tiến hệ thống |
| Chỉ nhìn tỷ lệ lỗi, bỏ qua số lượng | Không đánh giá được tác động tuyệt đối trong lưu lượng lớn | Ghi cả số bad events, eligible events và nhóm bị ảnh hưởng |

### 15.1. Khi SLI có lỗi thu thập dữ liệu

Trong một số sự cố, chính hệ thống giám sát bị ảnh hưởng. Cần đánh dấu **chất lượng số liệu không chắc chắn**, sử dụng nguồn thay thế như synthetic checks, log có kiểm chứng, đối soát giao dịch hoặc phản ánh hỗ trợ. Không báo “0 lỗi” khi exporter ngừng gửi mẫu; đây có thể là **không có dữ liệu**, khác hoàn toàn “không có lỗi”.

## 16. Postmortem: biến độ lệch SLO thành bài học

Sau khôi phục, nhóm cần phân tích không chỉ **số ngân sách lỗi mất đi**, mà cả lý do vì sao hệ thống, đo lường và phối hợp không ngăn được hậu quả.

Một postmortem không đổ lỗi có thể gồm:

1. **Phạm vi người dùng và SLI:** điều gì hỏng, khi nào, bao nhiêu good/bad, phân đoạn ảnh hưởng.
2. **Ngân sách và burn rate:** cách đo, cửa sổ, mức tiêu hao và độ tin cậy của dữ liệu.
3. **Timeline:** bắt đầu ảnh hưởng, alert, phản ánh hỗ trợ, khai báo, quyết định, mitigation, restored và xử lý tồn đọng.
4. **Cơ chế lỗi/điều kiện góp phần:** thay đổi, kiểm thử, giám sát, quy trình phân cấp, đường rollback.
5. **Điều hiệu quả và chưa hiệu quả:** alert có báo quá muộn/ồn không, IC có dữ kiện quyết định không, khách hàng nhận đúng thông tin không.
6. **Action items:** có người sở hữu, hạn xử lý và bằng chứng kiểm chứng.

Ví dụ một kết luận có ích:

> Chỉ số checkout tổng hợp chưa phát hiện rõ lỗi ở khu vực A do tỷ trọng lưu lượng nhỏ. Synthetic check tại khu vực này thiếu đường thanh toán hoàn chỉnh. Quy tắc cảnh báo theo tỷ lệ lỗi toàn cầu chỉ kích hoạt sau khi support nhận nhiều ticket. Cần bổ sung SLI phân đoạn, kiểm tra đầu cuối và diễn tập đường escalation.

Kết luận ấy có thể dẫn tới:

| Action item | Người sở hữu theo vai trò | Tiêu chí kiểm chứng |
|---|---|---|
| Bổ sung SLI giao dịch thành công theo vùng | Nhóm checkout/SRE | Replay dữ liệu giả định phát hiện 30% lỗi ở vùng A |
| Cải tiến alert nhiều cửa sổ và điều kiện low-traffic | Observability/on-call | Kiểm thử lịch sử giảm nhiễu và bắt đúng tình huống |
| Thêm canary và điều kiện tự dừng rollout | Release engineering | Diễn tập rollout lỗi tự dừng trước khi mở rộng |
| Cập nhật runbook về giao dịch pending và idempotency | Payment operations/on-call | Diễn tập đối soát mà không tạo giao dịch trùng |
| Chuẩn hóa bản cập nhật khách hàng | Communications/support | Diễn tập có thông điệp phù hợp trong thời gian mục tiêu |

**Không đổ lỗi không có nghĩa bỏ qua trách nhiệm:** người sở hữu cải tiến phải làm việc, kiểm chứng và cập nhật tiến độ. Tránh diễn đạt đơn giản “người trực không xem dashboard” khi dashboard không có chỉ số cần thiết hoặc quy trình escalation còn thiếu.

## 17. Mẫu runbook vận hành theo SLI/SLO

~~~text
RUNBOOK: Checkout SLI degradation / excessive error-budget burn

Điều kiện kích hoạt:
- Multi-window burn-rate alert hoặc SLI người dùng giảm nghiêm trọng.
- Synthetic check xác nhận thất bại hoặc support báo tác động.

1. Xác minh:
   - Kiểm tra eligible events, good/bad, traffic và freshness của metric.
   - Phân đoạn theo vùng, tenant, payment method.
   - Đối chiếu giao dịch end-to-end, trạng thái provider, queue.

2. Đánh giá tác động:
   - Người dùng nào, luồng nào, thời điểm bắt đầu, dữ liệu có nguy cơ không?
   - Có incident hiện hữu không? Gán SEV và chỉ định IC khi đủ tiêu chí.

3. Giảm thiểu:
   - Kiểm tra deployment/config gần nhất; chọn rollback, feature flag
     hoặc phương án phù hợp sau khi đánh giá an toàn và tính tương thích.
   - Ghi người thao tác, thời điểm, rủi ro, điều kiện dừng và rollback.

4. Xác minh khôi phục:
   - SLI theo phân đoạn ở ngưỡng chấp nhận; giao dịch mẫu an toàn thành công.
   - Không có lỗi mới, giao dịch trùng hoặc backlog không kiểm soát.
   - Đủ khoảng quan sát và có phương án xử lý hậu quả còn lại.

5. Truyền thông / kết thúc:
   - Cập nhật tình trạng, điều đã xác nhận và thời điểm cập nhật tiếp.
   - IC xác nhận restored; bàn giao ticket, dữ liệu và action items.
   - Postmortem, cập nhật SLI/alert/runbook và diễn tập lại.

Nguồn cần điền theo hệ thống thực:
- SLI/SLO dashboard, nguồn metric, deployment history, traces,
  support tickets, on-call roster, provider status, change policy.
~~~

Runbook cần ghi rõ trường hợp **dữ liệu SLI không đầy đủ** và đường thay thế; đồng thời không yêu cầu người trực “đợi hết ngân sách lỗi” mới xử lý. Khi bảo trì runbook, hãy kiểm tra quyền truy cập, độ chính xác của đường dẫn và tình huống tác động tới dữ liệu.

## 18. Bài tập áp dụng

### Bài tập A — Tính ngân sách lỗi

Trong một cửa sổ đo hoàn chỉnh có **2.000.000 yêu cầu hợp lệ**, SLO là **99,95%**. Đội ghi nhận **750 yêu cầu bad**.

**Yêu cầu:** Tính ngân sách lỗi, số đơn vị còn và phần trăm đã dùng.

**Đáp án tham khảo:** Tỷ lệ lỗi cho phép \(1-0,9995=0,0005\). Ngân sách \(2.000.000 \times 0,0005 = 1.000\) bad. Đã dùng 750/1.000 = **75%**; còn **250 bad**, tương ứng **25%** ngân sách.

### Bài tập B — Tính burn rate

Một SLO thành công **99,9%**. Trong 5 phút, có 20.000 yêu cầu đủ điều kiện và 400 bad.

**Yêu cầu:** Tính tỷ lệ bad và burn rate; giải thích liệu kết quả tự động có nghĩa SEV1 không.

**Đáp án tham khảo:** Tỷ lệ bad = 400/20.000 = **2%**; burn rate = 2%/0,1% = **20×**. Đây là dấu hiệu suy giảm nhanh; **SEV1 hay không còn phải xét phạm vi, hành trình, rủi ro dữ liệu và tiêu chí tổ chức**. Cần xác minh đo lường và tác động.

### Bài tập C — SLO tổng thể đạt nhưng người dùng vẫn khổ sở

Trong 1.000.000 giao dịch, một vùng có 1.000 giao dịch và 250 thất bại. Các vùng khác không có lỗi. SLO tổng thể 99,9%.

**Yêu cầu:** Vì sao vẫn có thể mở incident?

**Đáp án tham khảo:** Tỷ lệ bad toàn cầu = 250/1.000.000 = **0,025%**, SLI toàn cầu **99,975%** vẫn trên 99,9%. Nhưng vùng bị ảnh hưởng có tỷ lệ thất bại **25%**. Nên xem SLI theo vùng và tác động thực, mở hoặc leo thang incident nếu đạt tiêu chí.

### Bài tập D — Dashboard 100% nhưng không có traffic

Trong 15 phút, metric tỷ lệ thành công hiển thị “100%” vì không nhận được request nào; support báo nhiều khách hàng không thể truy cập trang.

**Yêu cầu:** Dữ liệu nào còn thiếu và phản ứng phù hợp?

**Đáp án tham khảo:** Mẫu số có thể là 0, metric có thể thiếu và những request lỗi đã không tới backend. Kiểm tra client/ingress/DNS, synthetic probes, telemetry freshness và phản ánh support. Không kết luận dịch vụ khỏe từ tỷ lệ vô nghĩa; đánh giá incident dựa trên bằng chứng tác động.

### Bài tập E — SLO rolling còn âm sau khôi phục

Sự cố đã chấm dứt, 100% kiểm tra nghiệp vụ mới thành công, nhưng SLI rolling 30 ngày vẫn thấp hơn mục tiêu do đợt lỗi hôm trước.

**Yêu cầu:** Có được công bố restored không? Cần làm gì thêm?

**Đáp án tham khảo:** Có thể **nếu** hành trình người dùng đã hoạt động đúng, ổn định và hậu quả được xử lý/bàn giao theo tiêu chí. Cần phân biệt restored hiện tại với SLO window vẫn vi phạm; tiếp tục postmortem và công việc tăng độ tin cậy, tránh công bố “mọi hậu quả đã xong” nếu còn dữ liệu tồn.

### Bài tập F — Burn rate cao trong giờ cao điểm

SLO request-based 99,9%. Trong một giờ cao điểm, 50.000 giao dịch hợp lệ, trong đó 1.000 bad. Có người áp dụng công thức “20× trong một giờ chỉ dùng 2,78% ngân sách 30 ngày”.

**Yêu cầu:** Giải thích cách tính nào chính xác.

**Đáp án tham khảo:** Tỷ lệ bad 1.000/50.000 = **2%**, burn rate **20×**. Nhưng để biết tỷ lệ **error budget request-based của 30 ngày** đã bị tiêu hao, cần số eligible events thực tế **trong toàn cửa sổ đó**. Công thức 20/720 ≈ 2,78% chỉ là minh họa khi đơn vị đo phân bố đều theo thời gian; lưu lượng cao điểm khiến giả định ấy có thể sai rất xa.

## 19. Checklist dành cho người trực và Incident Commander

Khi đánh giá tác động bằng SLI/SLO và ngân sách lỗi, hãy tự kiểm tra:

- [ ] **Hành trình người dùng** và điều kiện good/bad đã được định nghĩa rõ?
- [ ] **Mẫu số eligible** có tính đầy đủ, không loại trừ trường hợp bất lợi hoặc đếm trùng?
- [ ] Metric có **dữ liệu mới và đủ lưu lượng**? Nếu không, đã dùng nguồn xác minh khác?
- [ ] SLI được xem **theo vùng, tenant, hành trình, phiên bản** khi cần?
- [ ] SLO có **target, phạm vi và cửa sổ đo thống nhất**?
- [ ] Error budget được tính từ **cùng mẫu và cửa sổ**; đâu là số liệu thực, đâu là dự báo?
- [ ] Burn rate được diễn giải bằng **tỷ lệ lỗi, số người/giao dịch bị ảnh hưởng và xu hướng**?
- [ ] Việc gán SEV đã xem **an toàn dữ liệu, hậu quả nghiệp vụ và khả năng lan rộng**, ngoài SLO?
- [ ] Đã phân biệt **mục tiêu khôi phục hiện tại** với kết quả SLO rolling dài hạn?
- [ ] Biện pháp giảm thiểu có người thực hiện, rủi ro, kiểm chứng trước/sau và phương án hoàn tác?
- [ ] Trạng thái restored được xác nhận bằng **SLI, kiểm tra nghiệp vụ và hậu quả còn tồn**?
- [ ] Truyền thông nói đúng điều đã biết/chưa biết, hướng dẫn an toàn và mốc cập nhật tiếp?
- [ ] Postmortem có xem xét chất lượng chỉ số, alert, runbook, trách nhiệm và bài diễn tập tiếp theo?

Hãy nhớ trình tự suy nghĩ khi nhìn vào một biểu đồ đỏ:

> **SLI:** Người dùng thực sự đang trải nghiệm chất lượng nào?  
> **SLO:** Chất lượng đó lệch khỏi mục tiêu đã thống nhất tới đâu?  
> **Error budget và burn rate:** Mức lệch đang tiêu hao khả năng chấp nhận rủi ro nhanh đến mức nào?  
> **Incident management:** Cần hành động nào ngay để bảo vệ người dùng và chứng minh dịch vụ đã khôi phục?

Sức mạnh của SLI, SLO và ngân sách lỗi nằm ở việc chuyển những cảm nhận mơ hồ về “hệ thống đang chậm” thành **bằng chứng định lượng có ngữ cảnh**. Khi kết hợp với phản ánh khách hàng, dữ liệu nghiệp vụ, đánh giá rủi ro và điều phối Incident Command, chúng giúp đội DevOps/SRE quyết định đúng mức độ khẩn cấp, giảm thiệt hại an toàn và học hỏi để dịch vụ đáng tin cậy hơn sau mỗi sự cố.
