# Thiết lập điều kiện dừng vì an toàn trước khi kết luận hiệu quả nghiệp vụ

Một thử nghiệm A/B có thể cho thấy biến thể mới làm tăng tỷ lệ chuyển đổi, doanh thu hoặc mức sử dụng tính năng. Tuy nhiên, kết quả nghiệp vụ tích cực không có nghĩa thử nghiệm an toàn. Biến thể có thể đồng thời làm tăng lỗi thanh toán, kéo dài thời gian phản hồi, gây mất dữ liệu, tạo giao dịch trùng hoặc ảnh hưởng một nhóm khách hàng cụ thể. Nếu chỉ chờ đủ mẫu và kết luận chỉ số chính, tổ chức có thể tiếp tục gây tác động trong lúc thử nghiệm vẫn đang chạy.

Vì vậy, trước khi mở thử nghiệm, cần xác định **điều kiện dừng vì an toàn (safety stop conditions)** độc lập với tiêu chí kết luận hiệu quả nghiệp vụ. Các điều kiện này xác định khi nào phải tạm dừng nhận người tham gia, tắt biến thể, rollback hành vi hoặc kích hoạt quy trình incident. Mục tiêu là giới hạn tác động trước khi phân tích xem biến thể có tốt hơn hay không.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt chỉ số hiệu quả nghiệp vụ với chỉ số an toàn/guardrail.
2. Thiết lập ngưỡng dừng tuyệt đối, ngưỡng suy giảm tương đối và điều kiện theo thời gian/số mẫu.
3. Xác định các sự kiện nghiêm trọng cần dừng ngay, kể cả khi chưa đủ mẫu thống kê.
4. Phát hiện sample ratio mismatch, lỗi telemetry, sai phân nhóm và rò rỉ dữ liệu giữa các cohort.
5. Chọn hành động phù hợp: pause enrollment, tắt treatment, rollback feature flag hoặc triển khai, và mở incident.
6. Theo dõi an toàn liên tục mà không kết luận sai hiệu quả A/B do kiểm tra thống kê lặp lại.
7. Viết runbook có owner, ngưỡng, thời gian phản ứng và bằng chứng cần lưu.

## 1. Vì sao phải có điều kiện dừng an toàn?

### 1.1. Chỉ số hiệu quả không đại diện cho toàn bộ rủi ro

Giả sử thử nghiệm checkout mới có hai nhóm:

- **Control:** luồng checkout hiện tại.
- **Treatment:** luồng checkout mới.

Primary metric có thể là tỷ lệ hoàn tất đơn hàng. Guardrail có thể là tỷ lệ thanh toán thất bại, tỷ lệ tạo đơn trùng, p95 latency, lỗi HTTP 5xx và tỷ lệ khiếu nại. Treatment có thể làm nhiều người bắt đầu thanh toán hơn nhưng cũng làm tăng giao dịch thất bại. Nếu chỉ nhìn primary metric, nhóm phát hành có thể mở rộng một biến thể đang gây hại.

| Loại chỉ số | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Primary metric** | Thử nghiệm có đạt mục tiêu nghiệp vụ chính không? | Tỷ lệ hoàn tất checkout, doanh thu trên user, tỷ lệ đăng ký |
| **Secondary metric** | Biến thể ảnh hưởng thêm điều gì? | Giá trị đơn trung bình, số trang xem, thời gian hoàn tất |
| **Safety guardrail** | Có dấu hiệu gây hại hoặc làm hệ thống mất an toàn không? | Payment failure, giao dịch trùng, 5xx, crash, p95 latency, mất dữ liệu |
| **Operational guardrail** | Hạ tầng có còn đủ khả năng phục vụ không? | CPU, memory, queue lag, DB connection, error budget |
| **Data-quality guardrail** | Dữ liệu thử nghiệm có còn đáng tin không? | Sample ratio mismatch, thiếu exposure event, assignment leakage |

Primary metric trả lời liệu mục tiêu có được cải thiện; safety guardrail trả lời liệu có thể tiếp tục thử nghiệm mà không vượt mức rủi ro chấp nhận được. Hai nhóm chỉ số phải được thiết kế trước và đánh giá độc lập.

### 1.2. Không đợi đủ mẫu mới xử lý sự cố nghiêm trọng

Phân tích hiệu quả thường cần đủ số người tham gia, thời gian quan sát và phương pháp thống kê đã định trước. Điều kiện dừng an toàn có thể kích hoạt sớm hơn nhiều. Ví dụ:

- Một giao dịch bị ghi nhận sai số tiền hoặc lộ dữ liệu giữa hai tenant có thể đủ để dừng ngay.
- Tỷ lệ lỗi thanh toán tăng mạnh trong treatment có thể yêu cầu pause trước khi đạt cỡ mẫu của primary metric.
- Nếu telemetry bị mất, không thể kết luận hệ thống an toàn chỉ vì dashboard không hiển thị lỗi.

Không nên chờ p-value của primary metric hoặc báo cáo cuối kỳ mới phản ứng với rủi ro vận hành. An toàn là một cổng cho phép tiếp tục, không phải phần phụ của kết luận hiệu quả.

### 1.3. Dừng thử nghiệm không đồng nghĩa kết luận treatment kém hiệu quả

Khi một guardrail vi phạm, quyết định đầu tiên là bảo vệ người dùng và hệ thống. Kết quả thống kê về hiệu quả nghiệp vụ có thể chưa đủ mẫu hoặc không còn hợp lệ sau khi dừng sớm. Ghi nhận rõ trạng thái như `STOPPED_FOR_SAFETY`, không gắn nhãn `TREATMENT_LOSES` nếu chưa có phân tích hỗ trợ.

## 2. Thiết kế guardrail trước khi bắt đầu

### 2.1. Xác định rủi ro theo luồng nghiệp vụ

Bắt đầu từ hành trình người dùng và các dependency bị thay đổi. Với checkout, hãy lần theo:

1. Tải trang và lấy giỏ hàng.
2. Tính giá, thuế, khuyến mãi và phí vận chuyển.
3. Xác thực người dùng và kiểm tra quyền truy cập.
4. Tạo đơn hàng và giữ tồn kho.
5. Gọi payment provider.
6. Ghi trạng thái, phát message và gửi thông báo.

Mỗi bước có thể tạo ra một loại tác động khác nhau. Guardrail cần đo đúng chỗ: payment failure không nên chỉ dựa vào HTTP 200 của API; tạo đơn trùng cần kiểm tra idempotency hoặc đối soát order ID; tồn kho cần kiểm tra sai lệch số lượng; quyền truy cập cần kiểm tra sự kiện cross-tenant.

### 2.2. Chọn đơn vị phân tích và mẫu số

Mỗi guardrail phải có định nghĩa rõ:

- **Đơn vị:** user, tenant, session, request, order, payment attempt hay transaction.
- **Tử số:** số lỗi hoặc số sự kiện vi phạm.
- **Mẫu số:** số request đủ điều kiện, số đơn đã gửi thanh toán, số user đã exposure hoặc số giao dịch hoàn tất.
- **Cửa sổ thời gian:** 1 phút, 5 phút, 1 giờ, 1 ngày hoặc theo chu kỳ nghiệp vụ.
- **Phân đoạn:** treatment/control, region, client version, tenant tier, route hoặc payment provider.

Ví dụ, tỷ lệ thanh toán thất bại nên tính trên số payment attempt hợp lệ, không phải tổng số page view. Nếu treatment nhận traffic có đặc điểm khác control, so sánh tỷ lệ không cùng mẫu số có thể dẫn tới kết luận sai.

### 2.3. Đặt guardrail có thể hành động

Một guardrail hữu ích phải trả lời được ba câu hỏi:

1. **Khi nào vi phạm?** Có ngưỡng định lượng hoặc sự kiện cụ thể.
2. **Ai phải hành động?** Có owner và người trực.
3. **Làm gì khi vi phạm?** Pause enrollment, tắt treatment, rollback, mở incident hoặc điều tra trước khi tiếp tục.

Chỉ số “theo dõi trải nghiệm người dùng” quá chung chung. Có thể chuyển thành “p95 latency của `POST /checkout` ở treatment không tăng quá 15% so với control trong cửa sổ 10 phút, với ít nhất 500 request mỗi nhóm”; con số cần lấy từ SLO, baseline và mức rủi ro thực tế của dịch vụ.

### 2.4. Phân loại mức độ nghiêm trọng

| Mức | Ý nghĩa | Hành động điển hình |
| --- | --- | --- |
| **Critical** | Có thể gây mất dữ liệu, truy cập trái phép, sai giao dịch nghiêm trọng hoặc vi phạm bảo mật | Dừng ngay treatment/luồng liên quan, kích hoạt incident và điều tra |
| **High** | Guardrail vượt ngưỡng có tác động rõ tới người dùng hoặc SLO | Pause enrollment/promote, giảm exposure hoặc tắt treatment theo runbook |
| **Warning** | Có xu hướng xấu nhưng chưa vượt giới hạn dừng | Giữ nguyên tỷ lệ, tăng quan sát, điều tra và không mở rộng |
| **Data integrity** | Dữ liệu phân nhóm/đo lường không đáng tin | Tạm dừng kết luận; có thể pause thử nghiệm cho tới khi dữ liệu được xác minh |

Mức độ phải phản ánh tác động, khả năng đảo ngược và phạm vi. Một lỗi bảo mật nghiêm trọng không cần chờ xuất hiện nhiều lần; một biến động latency nhỏ có thể cần đủ mẫu và thời gian để tránh phản ứng với nhiễu ngẫu nhiên.

## 3. Các nhóm điều kiện dừng an toàn

### 3.1. Tính đúng đắn của giao dịch và dữ liệu

Đây thường là nhóm có mức nghiêm trọng cao:

- Giao dịch bị ghi sai số tiền, đơn vị tiền tệ hoặc trạng thái.
- Tạo đơn, thanh toán, hoàn tiền hoặc phát message trùng.
- Mất, ghi đè hoặc làm sai lệch dữ liệu.
- Dữ liệu giữa các tenant/user bị lẫn hoặc đọc chéo.
- Migration làm phiên bản cũ không thể đọc dữ liệu đã ghi.
- Số dư, tồn kho hoặc ledger không cân bằng.

Với các sự kiện có hậu quả nghiêm trọng, có thể đặt điều kiện dừng ngay khi xác minh được một trường hợp. Cần phân biệt sự kiện thật với test data, retry hợp lệ hoặc lỗi từ hệ thống ngoài; nhưng việc xác minh không được kéo dài khiến tác động tiếp tục lan rộng.

### 3.2. Bảo mật và quyền riêng tư

Điều kiện dừng có thể gồm:

- User truy cập được tài nguyên của tenant khác.
- Response chứa dữ liệu nhạy cảm không thuộc người nhận.
- Token, session hoặc thông tin xác thực bị lộ.
- Authorization bị bypass do treatment.
- Log/trace thu thập dữ liệu vượt chính sách.
- Canary/A/B cohort làm lộ tính năng nội bộ hoặc preview endpoint cho người không có quyền.

Không chờ số lượng sự kiện lớn với lỗi phân quyền hoặc rò rỉ dữ liệu nghiêm trọng. Dừng phạm vi bị ảnh hưởng, bảo toàn bằng chứng và xử lý theo incident/security response process.

### 3.3. Độ tin cậy và trải nghiệm kỹ thuật

Các guardrail thường dùng:

- HTTP 5xx, timeout và tỷ lệ request thất bại.
- Crash, restart, OOMKill hoặc lỗi client.
- p95/p99 latency và thời gian hoàn tất workflow.
- Tỷ lệ retry, circuit breaker mở hoặc connection reset.
- Tỷ lệ request bị từ chối bất thường.
- Error budget burn rate của dịch vụ.

Nên phân biệt tác động chung với tác động riêng treatment. Nếu cả control và treatment cùng tăng lỗi do sự cố hạ tầng, không thể quy toàn bộ nguyên nhân cho biến thể. Tuy vậy, nếu dịch vụ vượt SLO hoặc có nguy cơ ảnh hưởng rộng, vẫn có thể cần dừng thử nghiệm để giảm tải và xử lý incident.

### 3.4. Capacity và dependency

Một biến thể có thể tăng số truy vấn, kích thước response hoặc số lần gọi downstream. Theo dõi:

- CPU throttling, memory pressure và OOM.
- Database connection, query latency, lock wait và replication lag.
- Queue backlog, consumer lag và retry/dead-letter rate.
- Cache miss, cache stampede và object storage throughput.
- API quota/rate limit của provider bên ngoài.
- Network egress, bandwidth và số kết nối.

Điều kiện dừng nên gắn với budget và khả năng chịu tải đã được xác định, không chỉ dựa trên phần trăm CPU đơn lẻ. Ví dụ database connection đạt 90% pool trong nhiều cửa sổ liên tiếp có thể là dấu hiệu phải ngừng tăng treatment trước khi hết connection.

### 3.5. Chất lượng dữ liệu thử nghiệm

Một thử nghiệm không còn đáng tin nếu:

- Sample ratio giữa control và treatment lệch bất thường so với phân bổ dự kiến.
- Exposure event bị thiếu hoặc ghi lặp.
- User/tenant được gán vào cả hai nhóm trong cùng một experiment khi thiết kế yêu cầu loại trừ.
- Assignment thay đổi giữa phiên hoặc giữa các request ngoài kế hoạch.
- Tracking/analytics pipeline bị trễ hoặc mất dữ liệu.
- Treatment/control dùng phiên bản đo lường khác nhau.

Đây không phải lúc nào cũng là sự cố gây hại trực tiếp cho người dùng, nhưng là điều kiện dừng **kết luận hiệu quả**. Tùy rủi ro, có thể tiếp tục phục vụ người dùng nhưng pause enrollment/analysis cho tới khi assignment và telemetry được khôi phục.

### 3.6. Tác động tới nhóm nhỏ bị che bởi trung bình

Một biến thể có thể an toàn với phần lớn người dùng nhưng gây lỗi nghiêm trọng cho một nhóm cụ thể, ví dụ:

- Một region hoặc phiên bản ứng dụng cũ.
- Tenant có dữ liệu lớn hoặc cấu hình đặc biệt.
- Người dùng dùng phương thức thanh toán nhất định.
- Nhóm có nhu cầu hỗ trợ tiếp cận hoặc ngôn ngữ riêng.

Phân đoạn guardrail theo các chiều rủi ro quan trọng. Không chỉ nhìn tỷ lệ tổng toàn hệ thống vì số lượng lớn ở nhóm bình thường có thể che khuất sự cố trong nhóm nhỏ.

## 4. Xây dựng ngưỡng dừng

### 4.1. Ngưỡng tuyệt đối

Ngưỡng tuyệt đối đặt giới hạn không được vượt, bất kể control có thay đổi hay không. Ví dụ:

- Không chấp nhận giao dịch sai số tiền.
- Không chấp nhận truy cập dữ liệu chéo tenant.
- Tỷ lệ 5xx của endpoint không vượt SLO đã công bố.
- Queue lag không vượt mức có thể phục hồi trước deadline nghiệp vụ.

Ngưỡng tuyệt đối phù hợp với yêu cầu an toàn hoặc SLO bắt buộc. Cần xác định cách đo và nguồn dữ liệu có thẩm quyền.

### 4.2. Ngưỡng suy giảm tương đối

Ngưỡng tương đối so sánh treatment với control hoặc baseline:

\[
\text{Relative change} = \frac{M_T - M_C}{M_C} \times 100\%
\]

Trong đó (M_T) là giá trị metric của treatment, (M_C) là control. Với metric càng thấp càng tốt như latency hoặc error rate, giá trị dương thể hiện suy giảm nếu treatment cao hơn control.

Ví dụ p95 latency của control là 200 ms và treatment là 240 ms:

\[
\frac{240 - 200}{200} \times 100\% = 20\%
\]

Nếu policy đã duyệt giới hạn regression tối đa 10%, mức tăng 20% là tín hiệu vượt ngưỡng. Tuy nhiên, phải xem số mẫu, khoảng thời gian, phân bố request và sự khác biệt tải giữa hai nhóm.

### 4.3. Kết hợp ngưỡng, thời gian và số mẫu

Một điều kiện dừng vận hành có thể yêu cầu cả ba yếu tố:

1. Metric vượt ngưỡng.
2. Duy trì qua một số cửa sổ liên tiếp hoặc trong khoảng thời gian tối thiểu.
3. Có đủ mẫu để tránh phản ứng với một vài request bất thường.

Ví dụ minh họa:

```text
IF treatment_5xx_rate > control_5xx_rate + 1 percentage point
AND treatment_requests >= 500
AND condition persists for 2 consecutive 5-minute windows
THEN pause treatment enrollment and alert on-call
```

Các con số trên chỉ để minh họa cách diễn đạt. Không dùng trực tiếp cho production nếu chưa đối chiếu SLO, baseline, lưu lượng, severity và khả năng phát hiện lỗi. Với sự kiện critical như lộ dữ liệu hoặc ghi sai giao dịch, không chờ đủ mẫu hay hai cửa sổ liên tiếp.

### 4.4. Ngưỡng theo sự kiện nghiêm trọng

Một số điều kiện nên kích hoạt ngay:

| Sự kiện | Điều kiện dừng |
| --- | --- |
| Cross-tenant data exposure | Một trường hợp đã xác minh |
| Giao dịch sai số tiền hoặc ghi trùng gây thiệt hại | Một trường hợp đã xác minh hoặc ngưỡng incident theo policy |
| Lộ secret/token do treatment | Một trường hợp đã xác minh |
| Mất dữ liệu không thể khôi phục | Một trường hợp đã xác minh |
| Vi phạm compliance bắt buộc | Theo trigger và quy trình của tổ chức |

Với sự kiện nghiêm trọng, ưu tiên containment và bảo toàn bằng chứng. Điều tra nguyên nhân có thể tiếp tục sau khi đã dừng nguồn gây tác động.

## 5. Theo dõi thống kê mà không dừng sai vì nhiễu

### 5.1. Phân biệt safety monitoring với efficacy testing

Primary metric thường được dùng để kết luận treatment có cải thiện kết quả hay không. Nếu liên tục nhìn p-value và dừng ngay khi thấy có ý nghĩa thống kê mà không dùng phương pháp sequential phù hợp, xác suất kết luận dương tính giả có thể tăng.

Safety monitoring có mục tiêu khác: phát hiện nhanh tác động không chấp nhận được. Có thể dùng ngưỡng vận hành, kiểm tra theo cửa sổ, alert và quy trình incident; nhưng nếu dùng kiểm định thống kê lặp lại để kết luận guardrail, cần chọn phương pháp phù hợp với sequential monitoring như alpha-spending, confidence sequence hoặc thiết kế kiểm định tuần tự đã định trước.

Không nên dùng cùng một quy tắc “p-value nhỏ hơn 0,05 thì dừng” cho mọi safety metric. Với metric hiếm, tỷ lệ có thể dao động lớn; với sự kiện nghiêm trọng, một trường hợp đã xác minh có thể đủ để dừng mà không cần kiểm định thống kê.

### 5.2. Tránh peeking và thay đổi ngưỡng sau khi xem kết quả

Trước khi bắt đầu, ghi rõ:

- Metric và công thức tính.
- Baseline hoặc control group.
- Ngưỡng warning và stop.
- Số mẫu tối thiểu, cửa sổ quan sát và tần suất đánh giá.
- Phương pháp thống kê nếu có kiểm định tuần tự.
- Người có quyền dừng và hành động sau khi dừng.

Không hạ ngưỡng sau khi thấy kết quả không thuận lợi chỉ để giữ thử nghiệm chạy; cũng không nới ngưỡng để tránh dừng một release đang được kỳ vọng. Nếu cần thay đổi, ghi lý do, thời điểm, người duyệt và đánh giá lại tính hợp lệ của kết quả.

### 5.3. Sample ratio mismatch (SRM)

Nếu phân bổ dự kiến 50/50 nhưng số exposure thực tế là 65/35, cần điều tra trước khi diễn giải kết quả. Nguyên nhân có thể gồm:

- Assignment không ổn định hoặc randomization sai.
- Một nhóm bị loại khỏi tracking nhiều hơn.
- Bot/filter hoặc client version ảnh hưởng khác nhau.
- Một biến thể lỗi sớm khiến exposure event không được ghi.
- User/tenant bị gán lại giữa các nhóm.

SRM không tự chứng minh treatment gây hại, nhưng là dấu hiệu dữ liệu thử nghiệm có thể bị lệch. Pause kết luận hiệu quả, kiểm tra assignment và logging; nếu ảnh hưởng đang xảy ra với người dùng, đánh giá thêm việc dừng treatment.

### 5.4. Telemetry mất hoặc chậm

Dashboard không có lỗi có thể vì không có lỗi, nhưng cũng có thể vì event pipeline bị hỏng. Đặt guardrail cho chính hệ thống đo lường:

- Tỷ lệ exposure event nhận được so với request đủ điều kiện.
- Độ trễ ingest và freshness của dashboard.
- Tính đầy đủ của version/cohort tag.
- Số lượng event trùng hoặc không có assignment ID.
- Trạng thái pipeline metrics/logs/traces.

Khi mất telemetry quan trọng, không tiếp tục mở rộng treatment dựa trên giả định mọi thứ vẫn an toàn. Có thể pause enrollment hoặc quay về Stable cho tới khi quan sát được khôi phục.

## 6. Xác định hành động khi điều kiện dừng bị kích hoạt

### 6.1. Các cấp độ hành động

Không phải mọi cảnh báo đều cần rollback toàn bộ dịch vụ. Chọn hành động tương ứng với loại rủi ro:

| Hành động | Khi dùng | Tác động |
| --- | --- | --- |
| **Hold / freeze ramp-up** | Warning, thiếu dữ liệu hoặc cần quan sát thêm | Giữ nguyên tỷ lệ hiện tại, không mở rộng exposure |
| **Pause enrollment** | Cần ngăn thêm người tham gia trong khi điều tra | Không gán user/tenant mới vào experiment; người đã tham gia có thể vẫn ở treatment tùy thiết kế |
| **Disable treatment** | Biến thể có regression hoặc lỗi an toàn | Request mới quay về control/Stable theo routing/flag policy |
| **Rollback application release** | Lỗi nằm trong code/deployment hoặc treatment không thể tắt an toàn bằng flag | Quay workload về revision/artifact trước theo runbook |
| **Emergency containment** | Lộ dữ liệu, sai giao dịch, bảo mật hoặc sự cố diện rộng | Chặn luồng, giới hạn truy cập, kích hoạt incident và bảo toàn bằng chứng |

Pause enrollment không tự đưa user đang ở treatment về control. Nếu muốn dừng hoàn toàn exposure, cần tắt treatment hoặc thay routing/flag. Phải xác định hành vi này trước khi chạy thử nghiệm.

### 6.2. Chọn scope dừng

Phạm vi dừng có thể là:

- Một flag/variant.
- Một route hoặc loại request.
- Một tenant, region hoặc client version.
- Toàn bộ experiment.
- Toàn bộ release/service nếu sự cố vượt khỏi phạm vi thử nghiệm.

Không thu hẹp scope chỉ để giữ chỉ số tổng đẹp nếu có nguy cơ an toàn lan rộng. Ngược lại, không cần rollback toàn bộ service nếu lỗi đã được cô lập rõ ở một biến thể và biện pháp giới hạn phạm vi đủ an toàn.

### 6.3. Ai có quyền dừng?

Người trực SRE/Operations hoặc incident commander cần có quyền thực hiện hành động containment theo runbook. Không nên yêu cầu chờ product owner phê duyệt mới được tắt treatment đang gây hại nghiêm trọng. Product/service owner tham gia đánh giá tiếp tục, sửa lỗi và mở lại thử nghiệm sau khi điều kiện an toàn được xác nhận.

Quyền dừng khẩn cấp nên tách khỏi quyền mở rộng rollout. Người có quyền tắt không mặc nhiên có quyền mở treatment cho toàn bộ khách hàng.

## 7. Tích hợp điều kiện dừng với feature flag và deployment

### 7.1. Feature flag là công tắc hành vi

Nếu treatment được điều khiển bằng feature flag, runbook có thể đặt cờ về OFF hoặc giới hạn cohort về 0 khi guardrail vi phạm. Cần xác minh:

- Flag có được đọc nhất quán ở tất cả replica không?
- Cache TTL và thời gian propagation là bao lâu?
- Giá trị mặc định khi flag provider mất kết nối là gì?
- Có nhánh code OFF thực sự an toàn không?
- Các request đang xử lý và background worker có dừng theo cờ không?
- Flag có vô tình ảnh hưởng control group hoặc dịch vụ khác không?

Tắt flag không hoàn tác database migration, message đã phát, giao dịch đã ghi hoặc side effect ngoài hệ thống. Nếu lỗi nằm trong code hoặc hạ tầng, cần rollback deployment hoặc biện pháp containment khác.

### 7.2. Phân biệt A/B assignment và Canary routing

A/B testing phân nhóm đối tượng để đo tác động của các biến thể; Canary deployment giới hạn phần traffic hoặc instance nhận phiên bản phần mềm mới nhằm giảm rủi ro phát hành. Hai cơ chế có thể phối hợp nhưng không đồng nghĩa:

- A/B có thể chạy hai biến thể trong cùng một version ứng dụng qua feature flag.
- Canary có thể route một tỷ lệ request tới image mới mà không phải thử nghiệm hiệu quả nghiệp vụ.
- Một A/B experiment có thể chỉ chạy trên nhóm user đã được Canary release cho phép.
- Nếu cả router và feature flag cùng chia tỷ lệ, cần tính scope hợp thành để biết thực tế bao nhiêu người nhận treatment.

### 7.3. Ví dụ pseudocode cho safety controller

```text
on_safety_evaluation(experiment):
    if confirmed_critical_security_or_data_event:
        disable_treatment_for_affected_scope()
        open_incident()
        preserve_evidence()
        return STOPPED_FOR_SAFETY

    if telemetry_is_stale_or_assignment_is_invalid:
        freeze_ramp_up()
        alert_experiment_owner()
        return PAUSED_FOR_DATA_QUALITY

    if guardrail_breached_for_required_window_and_sample:
        disable_treatment()
        notify_on_call()
        record_before_after_configuration()
        return STOPPED_FOR_SAFETY

    return CONTINUE_WITH_CURRENT_ALLOCATION
```

Đây là pseudocode mô tả quy trình, không phải code chạy trực tiếp. Điều kiện critical có thể dừng ngay; các ngưỡng định lượng cần cửa sổ và mẫu tối thiểu theo policy. Bộ điều khiển phải có quyền tối thiểu, audit log và hành vi an toàn khi chính nó hoặc telemetry gặp lỗi.

### 7.4. Ví dụ bảng guardrail cho checkout

| Guardrail | Ngưỡng minh họa | Hành động |
| --- | --- | --- |
| Giao dịch sai số tiền | Một trường hợp đã xác minh | Tắt treatment ngay, mở incident và đối soát |
| Cross-tenant exposure | Một trường hợp đã xác minh | Dừng ngay phạm vi liên quan, kích hoạt security incident |
| Payment failure rate | Cao hơn control 1 điểm phần trăm trong 2 cửa sổ 5 phút, đủ mẫu | Pause/tắt treatment theo runbook |
| p95 checkout latency | Cao hơn control 15% liên tục 10 phút, đủ mẫu | Freeze ramp-up; tắt treatment nếu vượt ngưỡng stop |
| Database connection | Vượt 90% pool trong nhiều cửa sổ hoặc đạt ngưỡng hard limit | Dừng tăng traffic, giảm/tắt treatment và bảo vệ dependency |
| Exposure event completeness | Thấp hơn mức tối thiểu đã duyệt hoặc ingest stale | Pause kết luận và không promote |
| Sample ratio mismatch | Sai lệch vượt ngưỡng kiểm tra SRM đã định trước | Pause phân tích, điều tra assignment/logging |

Các ngưỡng chỉ để minh họa cách viết policy. Hãy lấy ngưỡng từ SLO, baseline, khả năng chịu lỗi, mức độ nghiêm trọng và yêu cầu nghiệp vụ của dịch vụ.

## 8. Quy trình giám sát trong suốt thử nghiệm

### 8.1. Trước khi mở traffic

1. Xác định giả thuyết, primary metric và secondary metrics.
2. Liệt kê safety/operational/data-quality guardrails.
3. Xác định đơn vị randomization, exposure event và mẫu số.
4. Định nghĩa ngưỡng warning, stop, thời gian và sample minimum.
5. Chỉ định owner, on-call, người có quyền dừng và người duyệt mở lại.
6. Kiểm thử thao tác pause, disable treatment và rollback ở staging.
7. Kiểm tra dashboard, alert, telemetry freshness và audit.
8. Xác nhận rollback không làm hỏng dữ liệu hoặc các workflow đang chạy.

### 8.2. Trong thử nghiệm

- Theo dõi guardrail theo treatment/control và phân đoạn quan trọng.
- Kiểm tra lỗi critical theo thời gian thực, không đợi báo cáo efficacy.
- Theo dõi sample ratio, exposure completeness và assignment consistency.
- Giữ nguyên tỷ lệ nếu chưa đủ mẫu hoặc có warning.
- Không mở rộng khi telemetry stale hoặc dependency gần giới hạn.
- Khi stop, ghi lại thời điểm, scope, trigger, actor và cấu hình trước/sau.

### 8.3. Sau khi dừng

- Xác nhận treatment không còn nhận request mới theo phạm vi đã dừng.
- Kiểm tra user/session đang hoạt động và background job.
- Đối soát dữ liệu, giao dịch, queue và side effect phát sinh.
- Bảo toàn log, trace, metrics, assignment và audit event.
- Thông báo chủ dịch vụ, sản phẩm, SRE và các nhóm liên quan theo incident policy.
- Đánh giá liệu dữ liệu thử nghiệm còn hợp lệ để phân tích hay phải loại bỏ.
- Chỉ mở lại sau khi nguyên nhân được khắc phục, guardrail được kiểm tra và có quyết định mới.

## 9. Tình huống thực tế

### Tình huống A — Primary metric tăng nhưng payment failure cũng tăng

Treatment làm tỷ lệ bắt đầu checkout tăng 8%, nhưng payment failure rate cao hơn control 2 điểm phần trăm trong ba cửa sổ liên tiếp và đã đủ mẫu tối thiểu.

**Hành động:** không tăng treatment. Nếu ngưỡng stop đã được định trước bị vượt, tắt treatment hoặc đưa traffic về control theo runbook. Lưu số liệu và điều tra payment provider, request payload, retry và idempotency. Không tuyên bố treatment thắng chỉ vì primary metric tăng.

### Tình huống B — Một trường hợp lộ dữ liệu tenant

Trong treatment, một user nhìn thấy thông tin của tenant khác. Tỷ lệ chuyển đổi vẫn tốt và chỉ có một báo cáo.

**Hành động:** dừng ngay treatment ở phạm vi liên quan, kích hoạt security incident, bảo toàn request/trace và xác định phạm vi dữ liệu bị ảnh hưởng. Không chờ thêm mẫu hoặc kiểm định thống kê. Sau khi containment, đánh giá nghĩa vụ thông báo và xử lý theo chính sách tổ chức.

### Tình huống C — p95 tăng nhẹ nhưng sample còn ít

Treatment có p95 cao hơn control 12%, nhưng mỗi nhóm mới có 40 request và không có lỗi nghiêm trọng.

**Hành động:** giữ tỷ lệ hiện tại hoặc pause ramp-up theo policy; kiểm tra tải, route mix và telemetry. Chưa kết luận regression chắc chắn nếu ngưỡng yêu cầu số mẫu tối thiểu chưa đạt. Nếu có SLO hard limit bị vi phạm thì xử lý theo ngưỡng tuyệt đối bất kể sample nhỏ.

### Tình huống D — Dashboard không có lỗi vì event pipeline bị ngắt

Exposure event và error event không được ingest trong 15 phút. Dashboard vẫn hiển thị đường lỗi phẳng.

**Hành động:** coi đây là mất khả năng quan sát, không phải bằng chứng an toàn. Pause enrollment hoặc đưa treatment về trạng thái an toàn theo policy; khôi phục pipeline, xác minh khoảng dữ liệu bị thiếu và không dùng dữ liệu không đầy đủ để kết luận efficacy.

### Tình huống E — Sample ratio mismatch

Experiment dự kiến 50/50 nhưng exposure log là 72/28. Treatment vẫn có conversion cao hơn.

**Hành động:** pause kết luận hiệu quả, kiểm tra randomization, identity, deduplication, event loss và client version. Nếu assignment sai làm người dùng nhận biến thể ngoài scope, dừng treatment và sửa routing trước khi khởi động lại.

### Tình huống F — Kill switch không đồng bộ giữa replica

Flag đã chuyển OFF nhưng một số Pod vẫn xử lý treatment do cache chưa hết hạn.

**Hành động:** kiểm tra propagation, cache TTL và kết nối flag provider. Nếu cần containment tức thì, dùng cơ chế routing hoặc chặn ở tầng có hiệu lực nhanh hơn; xác minh toàn bộ replica và background worker đã ngừng nhánh treatment. Không coi API update flag thành công là bằng chứng mọi process đã nhận giá trị mới.

## 10. Runbook dừng thử nghiệm vì an toàn

| Bước | Việc cần làm | Bằng chứng/đầu ra |
| --- | --- | --- |
| 1. Nhận diện trigger | Alert, report, metric hoặc sự kiện critical | Trigger, thời điểm và nguồn dữ liệu |
| 2. Đánh giá scope | Variant, route, tenant, region hay toàn experiment | Phạm vi bị ảnh hưởng và mức độ nghiêm trọng |
| 3. Containment | Pause enrollment, disable treatment, route về control hoặc rollback | Trạng thái flag/router/deployment sau thao tác |
| 4. Xác minh | Gửi request kiểm thử, kiểm tra replica, traffic và background job | Bằng chứng treatment đã ngừng nhận traffic mới |
| 5. Bảo toàn bằng chứng | Lưu metrics, logs, traces, assignment và audit | Incident/change record có liên kết |
| 6. Đánh giá tác động | Đối soát dữ liệu, giao dịch, tenant và side effect | Danh sách ảnh hưởng và hành động khắc phục |
| 7. Quyết định tiếp theo | Sửa lỗi, rollback code, forward-fix hoặc kết thúc experiment | Owner và quyết định được ghi nhận |
| 8. Mở lại có kiểm soát | Chỉ sau khi test guardrail và approval mới đạt | Change ID mới hoặc revision policy mới |

Mẫu ghi nhận sự kiện:

```text
Experiment ID:
Service / environment:
Control / treatment version:
Safety trigger:
Metric / event / threshold:
Observation window and sample count:
Affected scope:
Action: HOLD / PAUSE / DISABLE / ROLLBACK / INCIDENT
Actor and timestamp:
Approver / incident commander:
Traffic or flag state before / after:
Data and side-effect checks:
Evidence links:
Reopen criteria:
```

## 11. Checklist thiết kế safety stop

### Trước thử nghiệm

- [ ] Primary metric và mục tiêu nghiệp vụ được định nghĩa riêng với safety guardrails.
- [ ] Mỗi guardrail có đơn vị, tử số, mẫu số, cửa sổ và phân đoạn rõ.
- [ ] Sự kiện critical có trigger dừng ngay, không chờ đủ mẫu.
- [ ] Ngưỡng warning/stop dựa trên SLO, baseline và mức rủi ro.
- [ ] Có sample minimum, observation window và phương pháp sequential nếu cần.
- [ ] Có kiểm tra SRM, exposure completeness, assignment và telemetry freshness.
- [ ] Có owner, on-call, người có quyền dừng và hành động cụ thể.
- [ ] Đã thử pause, disable, rollback và xác minh propagation.
- [ ] Đã đánh giá dữ liệu, migration, queue và side effect khi dừng treatment.

### Trong thử nghiệm

- [ ] Theo dõi treatment và control riêng biệt.
- [ ] Phân đoạn theo region, tenant tier, client version và luồng quan trọng.
- [ ] Không tăng exposure khi warning, thiếu mẫu hoặc telemetry stale.
- [ ] Dừng ngay khi sự kiện critical đã xác minh.
- [ ] Ghi nhận actor, trigger, scope, timestamp và trạng thái trước/sau.

### Sau khi dừng

- [ ] Treatment không còn nhận traffic mới ngoài scope được phép.
- [ ] Dữ liệu và side effect được đối soát.
- [ ] Bằng chứng được bảo toàn theo retention policy.
- [ ] Kết quả efficacy được đánh dấu chưa kết luận nếu dữ liệu không hợp lệ.
- [ ] Có tiêu chí, người duyệt và kế hoạch rõ ràng trước khi mở lại.

## 12. Bài tập thực hành

### Bài tập 1 — Tách primary metric và guardrail

Một experiment thay đổi quy trình đăng ký. Primary metric là tỷ lệ hoàn tất đăng ký. Hãy đề xuất ít nhất năm guardrail thuộc kỹ thuật, dữ liệu, bảo mật và trải nghiệm.

**Gợi ý:** HTTP 5xx, p95 latency, tỷ lệ xác minh email thất bại, tạo tài khoản trùng, cross-tenant exposure, crash rate và exposure event completeness. Chọn metric có thể đo và có owner hành động.

### Bài tập 2 — Viết điều kiện dừng định lượng

Control có payment failure rate 2%. Policy cho phép treatment cao hơn tối đa 0,5 điểm phần trăm trong điều kiện đủ mẫu. Hãy viết một điều kiện stop có cửa sổ thời gian và số mẫu tối thiểu; giải thích vì sao đây là ví dụ cần hiệu chỉnh theo dịch vụ.

**Gợi ý:** có thể mô tả treatment vượt 2,5% trong hai cửa sổ liên tiếp, mỗi nhóm đủ số payment attempt tối thiểu đã định. Cần kiểm tra baseline, độ biến động, SLO và mức thiệt hại thực tế trước khi áp dụng.

### Bài tập 3 — Xử lý sự kiện critical

Một request treatment trả dữ liệu của tenant khác cho người dùng. Experiment mới có 30 exposure và primary metric chưa có ý nghĩa thống kê. Hãy nêu hành động ngay và bằng chứng cần lưu.

**Gợi ý:** dừng ngay treatment trong scope liên quan, kích hoạt security incident, bảo toàn request/trace, xác định dữ liệu và tenant bị ảnh hưởng. Không chờ đủ mẫu.

### Bài tập 4 — Phân biệt SRM với hiệu quả

Experiment phân bổ dự kiến 50/50 nhưng log exposure là 60/40. Treatment có conversion cao hơn 5%. Có thể kết luận treatment thắng không? Hãy nêu thứ tự điều tra.

**Gợi ý:** chưa kết luận. Kiểm tra randomization, assignment stability, exposure logging, client/version filtering, bot traffic và event loss. Xác minh tỷ lệ trước khi phân tích lại.

### Bài tập 5 — Chọn hành động khi telemetry stale

Flag provider vẫn báo treatment ON, nhưng dashboard guardrail đã ngừng cập nhật 20 phút. Hãy quyết định giữ, tăng hay dừng exposure và giải thích.

**Gợi ý:** không tăng exposure khi không thể quan sát an toàn. Pause enrollment/ramp-up hoặc đưa treatment về trạng thái an toàn theo policy; xác minh trạng thái flag trên replica và khôi phục telemetry trước khi tiếp tục.

## Ghi nhớ

- Hiệu quả nghiệp vụ và an toàn là hai câu hỏi độc lập; primary metric tốt không bù được guardrail vi phạm.
- Thiết lập safety stop trước khi mở thử nghiệm, gồm ngưỡng, cửa sổ, số mẫu, owner và hành động.
- Sự kiện critical như lộ dữ liệu, sai giao dịch hoặc mất dữ liệu có thể yêu cầu dừng ngay, không chờ ý nghĩa thống kê.
- Theo dõi cả lỗi kỹ thuật, capacity, dependency, quyền riêng tư, dữ liệu và chất lượng assignment/telemetry.
- SRM hoặc telemetry stale làm kết quả không đáng tin; không kết luận efficacy từ dữ liệu thiếu hoặc lệch.
- Pause enrollment, disable treatment, rollback deployment và incident containment là các hành động khác nhau; chọn đúng scope.
- Tắt flag không tự hoàn tác migration, giao dịch, message hoặc side effect đã phát sinh.
- Chỉ mở lại thử nghiệm sau khi nguyên nhân được xử lý, guardrail được kiểm chứng và có quyết định được ghi nhận.
