# Giới hạn suy luận khi một thử nghiệm không ghi nhận lỗi

Một thử nghiệm chạy hết thời gian dự kiến, không ghi nhận request thất bại và không phát hiện dữ liệu sai có thể là tín hiệu tốt. Tuy nhiên, kết quả đó không chứng minh hệ thống không có lỗi hoặc xác suất lỗi bằng không. Nó chỉ cho biết trong phạm vi workload, thời gian quan sát, failure mode, môi trường và khả năng phát hiện của lần thử đó, không có sự kiện lỗi nào được ghi nhận.

Đây là một giới hạn quan trọng của kiểm thử độ tin cậy. Lỗi hiếm có thể không xuất hiện trong một mẫu nhỏ; workload có thể chưa chạm đúng điều kiện kích hoạt; các request trong cùng một đợt có thể phụ thuộc nhau; hoặc telemetry có thể bỏ sót lỗi. Một kết quả “zero failures” vì vậy cần đi kèm mẫu số, exposure, giả định thống kê và bằng chứng về chất lượng quan sát.

Bài học này thuộc chương **Thống kê và suy luận** của module **kiểm thử độ tin cậy**, tập trung vào **Giới hạn suy luận khi một thử nghiệm không ghi nhận lỗi**. Mục tiêu là diễn giải đúng kết quả không có lỗi quan sát được, ước lượng giới hạn trên của xác suất/tần suất lỗi, xác định cỡ mẫu và thời gian thử phù hợp, đồng thời nêu rõ điều gì chưa được kiểm chứng. Kết luận cần hỗ trợ đánh giá SLI/SLO và bằng chứng phục hồi theo RTO/RPO mà không biến “chưa thấy lỗi” thành “không thể lỗi”.

## 1. Zero failures có nghĩa gì?

Giả sử một bài test gửi 10.000 request và không có request nào thất bại. Kết luận trực tiếp có thể nói là:

- Đã quan sát 10.000 request theo workload và điều kiện đã khai báo.
- Không có request failure nào được hệ thống đo lường và phân loại ghi nhận trong mẫu đó.
- Tỷ lệ lỗi quan sát được trong mẫu là 0/10.000.

Kết luận chưa thể nói:
- Xác suất lỗi thực sự bằng 0.
- Mọi loại lỗi đều không thể xảy ra.
- Hệ thống sẽ không lỗi ở tải cao hơn hoặc trong thời gian dài hơn.
- Các request tương lai độc lập và có cùng phân phối với mẫu đã thử.
- Công cụ đo đã phát hiện mọi lỗi có thể có.
- SLO đã được chứng minh cho mọi môi trường, vùng và failure mode.

Tỷ lệ quan sát bằng 0 là một thống kê mô tả mẫu. Suy luận về xác suất lỗi của tổng thể cần một mô hình, một mức tin cậy và các giả định.

### 1.1. Mẫu số phải được nói rõ

“Không có lỗi” không có ý nghĩa định lượng nếu thiếu exposure. Các phát biểu sau khác nhau:

- 0 lỗi trong 100 request.
- 0 lỗi trong 1 triệu request.
- 0 lỗi trong 30 giờ chạy liên tục.
- 0 lỗi trong 10.000 device-hours.
- 0 lỗi trong 500 lần failover được thực hiện đúng kịch bản.

Mẫu số phù hợp phụ thuộc câu hỏi. Với request reliability, số logical operations có thể là mẫu số. Với component failure theo thời gian, device-hours hoặc service-hours có thể phù hợp hơn. Với failover, số lần chuyển đổi được thực hiện và số failure domain được thử mới là exposure quan trọng.

Không thay mẫu số bằng một con số lớn hơn chỉ vì hệ thống phát nhiều internal attempts. Một logical operation retry 5 lần vẫn không nhất thiết là 5 nghiệp vụ độc lập.

## 2. Phân biệt tỷ lệ lỗi quan sát và xác suất lỗi chưa biết

Gọi \(p\) là xác suất một phép thử Bernoulli độc lập có lỗi. Với \(n\) phép thử và \(x\) lỗi quan sát, tỷ lệ lỗi mẫu là:

\[
\hat p = \frac{x}{n}
\]

Khi \(x=0\), ta có \(\hat p=0\). Nhưng \(p\) là tham số chưa biết của quá trình sinh dữ liệu. Một mẫu không có lỗi vẫn có thể xuất hiện khi \(p\) dương, đặc biệt nếu \(n\) nhỏ hoặc lỗi hiếm.

Ví dụ:
- Nếu xác suất lỗi thực là 1%, một mẫu 20 request vẫn có khả năng không thấy lỗi.
- Nếu xác suất lỗi thực là 0,1%, cần nhiều request hơn đáng kể để có cơ hội quan sát lỗi.
- Nếu các request phụ thuộc vào cùng một node hoặc cùng một phiên bản, tăng số request không nhất thiết tăng lượng thông tin độc lập tương ứng.

Vì vậy, báo cáo cần phân biệt:
- observed failure rate: tỷ lệ lỗi trong mẫu.
- estimated failure probability: ước lượng theo mô hình.
- upper confidence bound: giới hạn trên ở mức tin cậy đã chọn.
- exposure: số request, giờ chạy, số node hoặc số lần thử.
- assumptions: các giả định dùng cho phép suy luận.

## 3. Giới hạn trên khi không thấy lỗi: mô hình nhị thức

Nếu mỗi trial là một phép thử Bernoulli độc lập, có cùng xác suất lỗi \(p\), xác suất không thấy lỗi trong \(n\) trial là:

\[
P(X=0 \mid p) = (1-p)^n
\]

Để tính giới hạn trên một phía ở mức tin cậy \(1-\alpha\), ta tìm \(p_u\) sao cho xác suất quan sát zero failures tại \(p_u\) bằng \(\alpha\):

\[
(1-p_u)^n = \alpha
\]

Suy ra:

\[
p_u = 1 - \alpha^{1/n}
\]

Ở mức tin cậy 95%, \(\alpha=0.05\). Với \(n\) đủ lớn và \(p\) nhỏ, có thể dùng gần đúng quy tắc ba:

\[
p_u \approx \frac{3}{n}
\]

Đây là giới hạn trên một phía xấp xỉ 95% cho xác suất lỗi trong mô hình nhị thức độc lập, đồng nhất. Nó không phải cam kết rằng xác suất lỗi nhỏ hơn giới hạn đó trong mọi điều kiện.

### 3.1. Ví dụ với 10.000 request không lỗi

Với \(n=10.000\), zero failures:

\[
p_u = 1 - 0.05^{1/10000}
\approx 0.0002995
\]

Theo quy tắc ba:

\[
p_u \approx \frac{3}{10000} = 0.0003
\]

Có thể diễn giải: dưới các giả định của mô hình, giới hạn trên một phía 95% xấp xỉ 0,03% lỗi mỗi trial. Không được diễn giải thành “xác suất lỗi bằng 0” hoặc “đã chứng minh lỗi dưới 0,03% trong mọi tải”.

### 3.2. Vì sao gọi là giới hạn tin cậy một phía?

Ta đang tìm một giá trị trên cho tham số lỗi phù hợp với dữ liệu zero failures ở mức tin cậy đã chọn. Đây là một phát biểu về phương pháp suy luận lặp lại trên nhiều mẫu, không phải xác suất hậu nghiệm rằng \(p\) nằm dưới giới hạn trong một mẫu cụ thể.

Báo cáo nên ghi rõ:
- Mức tin cậy: ví dụ 95%.
- Loại bound: one-sided upper confidence bound.
- Mô hình: binomial/Bernoulli.
- Số trial hợp lệ.
- Số failure được phát hiện.
- Các giả định về độc lập và cùng phân phối.

Không ghi “95% xác suất hệ thống không có lỗi”; cách nói đó sai nghĩa thống kê.

## 4. Cỡ mẫu cần thiết để giới hạn xác suất lỗi

Nếu muốn giới hạn xác suất lỗi không vượt \(p_0\) với confidence \(1-\alpha\), và quan sát zero failures, cần chọn \(n\) sao cho:

\[
(1-p_0)^n \leq \alpha
\]

Suy ra:

\[
n \geq \frac{\ln(\alpha)}{\ln(1-p_0)}
\]

Với confidence 95%, \(\alpha=0.05\).

Ví dụ muốn giới hạn xác suất lỗi dưới 0,1% trong mô hình độc lập:

\[
n \geq \frac{\ln(0.05)}{\ln(0.999)}
\approx 2994.2
\]

Do đó cần ít nhất 2.995 trial không lỗi để đạt bound theo giả định này. Đây là cỡ mẫu thống kê; nó không bảo đảm test đã bao phủ các failure mode hoặc workload thực tế.

### 4.1. Ví dụ với mục tiêu lỗi hiếm hơn

| Mục tiêu giới hạn \(p_0\) | Confidence một phía | Số trial zero-failure xấp xỉ |
|---:|---:|---:|
| 1% | 95% | 299 |
| 0,1% | 95% | 2.995 |
| 0,01% | 95% | 29.956 |
| 0,001% | 95% | 299.572 |

Các số trên được làm tròn lên từ công thức nhị thức. Cỡ mẫu tăng nhanh khi mục tiêu lỗi nhỏ hơn. Với failure rất hiếm, chỉ chạy vài nghìn request thường không đủ để đưa ra kết luận chặt về xác suất lỗi.

### 4.2. Cỡ mẫu không thay thế thiết kế thử nghiệm

Một triệu request trên cùng một node, cùng một loại dữ liệu và cùng một failure mode không chứng minh độ tin cậy của mọi node, vùng, dependency hoặc đường phục hồi. Cần kết hợp:
- Số logical operations.
- Số node/replica và failure domain được bao phủ.
- Workload mix.
- Thời gian chạy.
- Số lần fault injection hợp lệ.
- Các điều kiện tải và cấu hình.
- Chất lượng telemetry và oracle.

## 5. Khi nào dùng mô hình Poisson và exposure theo thời gian?

Một số câu hỏi reliability không tự nhiên biểu diễn bằng xác suất lỗi trên mỗi request. Ví dụ: “Trong 1.000 service-hours, có bao nhiêu lần process crash?” hoặc “Tần suất lỗi component trên mỗi device-hour là bao nhiêu?”

Nếu sự kiện được mô hình hóa bằng một quá trình Poisson với rate không đổi \(\lambda\), số sự kiện \(N(T)\) trong exposure \(T\) có phân phối:

\[
N(T) \sim \operatorname{Poisson}(\lambda T)
\]

Khi không quan sát sự kiện nào:

\[
P(N(T)=0 \mid \lambda)=e^{-\lambda T}
\]

Giới hạn trên một phía ở mức tin cậy \(1-\alpha\) là:

\[
\lambda_u = \frac{-\ln(\alpha)}{T}
\]

Ở mức 95%:

\[
\lambda_u \approx \frac{2.996}{T}
\]

Nếu quan sát 0 crash trong 1.000 service-hours, giới hạn trên 95% theo mô hình này xấp xỉ 0,002996 crash/service-hour.

### 5.1. Chọn exposure đúng

Exposure \(T\) phải có đơn vị rõ:
- Service-hours.
- Node-hours.
- Device-hours.
- Transaction-hours.
- Request-hours nếu mô hình có ý nghĩa phù hợp.

Nếu có 10 replica chạy trong 100 giờ, tổng exposure có thể là 1.000 node-hours khi các replica đều được quan sát đầy đủ và có thể xem là đơn vị exposure phù hợp. Nhưng không tự động cộng giờ nếu các node chịu cùng một failure domain và lỗi tương quan mạnh.

### 5.2. Giả định Poisson cần được kiểm tra

Mô hình rate không đổi có thể không phù hợp khi:
- Hazard tăng theo tuổi thiết bị.
- Lỗi tập trung trong rollout hoặc peak traffic.
- Có burst do một dependency.
- Nhiều sự kiện cùng xuất phát từ một incident.
- Workload thay đổi mạnh theo thời gian.
- Hệ thống có trạng thái degraded hoặc repair process.

Nếu rate thay đổi, có thể cần phân tầng theo thời gian/trạng thái, mô hình survival hoặc mô hình khác. Không dùng công thức Poisson chỉ vì dữ liệu là số đếm.

## 6. Request trials và time exposure trả lời câu hỏi khác nhau

| Câu hỏi | Đơn vị exposure có thể phù hợp | Mô hình thường xem xét |
|---|---|---|
| Một request có lỗi không? | Logical request | Bernoulli/binomial |
| Một giao dịch có thất bại không? | Logical transaction | Binomial, nếu trial phù hợp |
| Process crash bao nhiêu lần? | Process-hours/node-hours | Poisson nếu rate phù hợp |
| Thời gian đến lần lỗi đầu tiên? | Time-to-event | Survival analysis |
| Failover thành công bao nhiêu lần? | Failover attempts | Binomial theo từng loại scenario |
| Queue có mất message không? | Logical messages/acknowledged messages | Binomial hoặc kiểm tra invariant |
| Có mất acknowledged writes sau recovery? | Số write được xác nhận và recovery event | Durability audit, không chỉ tỷ lệ request |

Một request success không nhất thiết chứng minh durability sau failover. Với RPO, cần biết những write nào đã được xác nhận trước sự cố và những write nào còn tồn tại sau recovery.

## 7. Thời gian chạy không lỗi và dữ liệu bị kiểm duyệt

Trong thử nghiệm chạy dài hạn, có thể một instance chưa hỏng khi test kết thúc. Ta biết nó đã sống ít nhất đến thời điểm kết thúc, nhưng không biết thời gian đến failure thực sự.

Đây là một quan sát **right-censored** trong survival analysis.

Ví dụ:
- Instance bắt đầu chạy tại thời điểm 0.
- Test kết thúc ở giờ 200.
- Instance vẫn hoạt động.
- Thời gian đến failure của instance không được quan sát; chỉ biết nó lớn hơn 200 giờ.

Không được coi instance này có lifetime chính xác là 200 giờ rồi tính trung bình time-to-failure như thể nó đã hỏng tại đó.

### 7.1. Survival function

Survival function biểu diễn xác suất một đơn vị còn sống sau thời gian \(t\):

\[
S(t)=P(T>t)
\]

Trong đó \(T\) là thời gian đến sự kiện. Với dữ liệu có censoring, Kaplan–Meier có thể ước lượng survival curve mà không giả định một phân phối lifetime cụ thể, với điều kiện censoring không mang tính thông tin theo mô hình sử dụng.

Cần ghi:
- Start time và end time của từng đơn vị.
- Failure time nếu có.
- Censoring time và lý do dừng.
- Cohort/version/hardware.
- Failure definition nhất quán.

### 7.2. Zero failure trong long-running test

Nếu không có failure trong một đợt soak test, có thể báo cáo:
- Số instance và tổng instance-hours.
- Workload và trạng thái tải.
- Số lần restart/maintenance chủ động.
- Censoring và thời điểm kết thúc.
- Failure modes đã được quan sát hoặc inject.
- Giới hạn trên của failure rate nếu mô hình Poisson hợp lý.

Không suy ra MTBF chính xác từ một đợt chạy không lỗi mà không nêu mô hình và giả định. Nếu dùng mô hình exponential với hazard không đổi, zero failures vẫn chỉ tạo ra một bound rộng phụ thuộc tổng exposure.

## 8. Độc lập và tương quan làm giảm lượng thông tin

Công thức nhị thức đơn giản giả định mỗi trial độc lập và có cùng xác suất lỗi. Trong hệ thống phân tán, điều kiện này thường không đúng hoàn toàn.

Ví dụ:
- 10.000 request đi qua cùng một process.
- Một process có bug trạng thái nội bộ ảnh hưởng toàn bộ request.
- Các request trong cùng một burst dùng cùng connection pool.
- Một dependency outage ảnh hưởng đồng thời nhiều request.
- Một zone failure làm nhiều replica mất kết nối cùng lúc.

Các request trong cùng một nhóm có thể tương quan. Khi đó, 10.000 request không tương đương 10.000 lần thử độc lập.

### 8.1. Clustered trials

Nếu request được gom thành các cluster theo node, run, tenant hoặc time window, cần xem xét mức tương quan nội cluster. Một cách mô tả gần đúng trong một số thiết kế là design effect:

\[
DE = 1 + (m-1)\rho
\]

Trong đó:
- \(m\) là kích thước cluster trung bình.
- \(\rho\) là intracluster correlation coefficient.

Cỡ mẫu hiệu dụng gần đúng có thể là:

\[
n_{\text{eff}} \approx \frac{n}{DE}
\]

Đây là một cách hiệu chỉnh minh họa, không phải công thức áp dụng cho mọi hệ thống. Cần ước lượng \(\rho\), cấu trúc cluster và phương pháp phân tích phù hợp. Không được tự ý giảm mẫu số bằng một hệ số tùy chọn rồi tuyên bố đã sửa tương quan.

### 8.2. Cách tăng tính đa dạng của exposure

- Chạy trên nhiều instance và failure domain.
- Lặp lại qua nhiều cửa sổ thời gian.
- Dùng nhiều workload seed và data distribution.
- Bao phủ cold start, warm state và trạng thái sau failover.
- Kiểm tra nhiều dependency và topology.
- Phân tích riêng theo node, region, tenant class và version.

Đa dạng hóa không tự làm các trial độc lập, nhưng giúp phát hiện các failure mode bị che bởi một môi trường hoặc cohort duy nhất.

## 9. Không có lỗi có thể do chưa kích hoạt đúng điều kiện

Một thử nghiệm không ghi nhận lỗi có thể chỉ vì test chưa chạm vào điều kiện làm lỗi xuất hiện.

Ví dụ:
- Test concurrency thấp hơn ngưỡng gây lock contention.
- Workload không có hot key nên không thấy starvation.
- Fault injector áp dụng vào node không nằm trên request path.
- Dependency delay chưa vượt timeout.
- Chưa có failover thực sự.
- Test không chạy đủ lâu để resource leak tích lũy.
- Không có message redelivery nên không kiểm tra idempotency.
- Data set không tạo được transaction conflict.

Vì vậy, “zero failures” phải đi cùng **coverage evidence**:
- Scenario nào đã chạy?
- Fault nào đã được áp dụng và xác minh?
- Mức tải đạt được là bao nhiêu?
- Thời gian exposure thực tế?
- State và boundary nào được kiểm tra?
- Oracle có thể phát hiện loại lỗi nào?

Một fault injection không được xác minh không thể được tính như một lần thử thành công của failure mode đó.

## 10. Khả năng phát hiện lỗi của instrumentation

Zero failures quan sát được chỉ đáng tin nếu hệ thống đo có thể phát hiện lỗi.

Các lỗ hổng thường gặp:
- Client timeout nhưng server vẫn commit.
- Metrics collector mất sample trong khoảng incident.
- Trace sampling bỏ qua request lỗi.
- Assertion chỉ kiểm tra HTTP 200 mà không đối soát dữ liệu.
- Retry che lỗi attempt đầu và chỉ báo kết quả cuối.
- Health check thành công nhưng business journey chưa phục hồi.
- Log bị drop khi disk đầy.
- Clock skew làm sự kiện rơi ngoài cửa sổ truy vấn.
- Dashboard query lọc nhầm status hoặc label.
- Load generator không ghi nhận dropped iteration.

### 10.1. Dùng nhiều oracle độc lập

Tùy bài test, có thể kết hợp:
- Client-side request/operation result.
- Server-side application metrics và logs.
- Database commit/audit record.
- Queue publish/consume/ack audit.
- External dependency test audit.
- Invariant checker và reconciliation.
- Fault controller state.
- Distributed trace hoặc event timeline.

Các nguồn cần được liên kết bằng Run ID, logical operation ID và correlation ID. Nhiều dashboard đọc cùng một metric không phải là nhiều nguồn độc lập.

### 10.2. Kiểm tra cả false negative và false positive

- **False negative:** lỗi thực xảy ra nhưng hệ thống đo không phát hiện.
- **False positive:** hệ thống đo báo lỗi dù operation thực tế thành công theo contract.

Một bài kiểm thử telemetry nên xác minh rằng các lỗi chủ động được tạo ra đều xuất hiện trong oracle tương ứng, đồng thời response hợp lệ không bị phân loại nhầm. Nếu chưa xác minh detector, zero events có thể phản ánh blind spot.

## 11. SLO và zero failures

SLI/SLO cần được diễn giải theo đúng cửa sổ và mẫu số.

Ví dụ, SLO availability 99,9% trong một cửa sổ có thể cho phép một tỷ lệ request lỗi nhất định. Một test không thấy lỗi trong 10.000 request cho thấy sample rate 100%, nhưng không chứng minh SLO 99,99% cho mọi cửa sổ production.

Cần ghi:
- SLI definition.
- Good events và valid events.
- Exclusion rules.
- Measurement window.
- Sample size/exposure.
- Confidence bound hoặc interval.
- Workload representativeness.
- Data gaps và censoring.

Không đổi định nghĩa SLI sau khi thấy kết quả để làm tỷ lệ tốt hơn. Nếu một số lỗi được loại khỏi denominator, phải có lý do theo contract và áp dụng nhất quán.

### 11.1. Error budget không phải cỡ mẫu

Error budget là phần không đáp ứng SLO được phép trong một cửa sổ. Cỡ mẫu thống kê cho biết lượng quan sát cần để ước lượng một tham số với độ bất định nhất định. Hai khái niệm liên quan nhưng không thay thế nhau.

Một test có zero failures có thể tiêu thụ 0 observed error budget trong mẫu, nhưng chưa chứng minh error rate production bằng 0. Ngược lại, một test có vài lỗi có thể vẫn nằm trong SLO nhưng cần điều tra xem lỗi có tập trung ở một failure mode quan trọng hay không.

## 12. Đo độ tin cậy của failover khi không thấy lỗi

Một failover test không ghi nhận request failure là tín hiệu tốt, nhưng cần biết:
- Có thực sự chuyển quyền hoặc traffic không?
- Failure domain nào được tác động?
- Số lần failover hợp lệ?
- Có request nào pending hoặc timeout nhưng bị bỏ khỏi mẫu?
- Có acknowledged write nào mất sau recovery?
- Replication lag và data reconciliation ra sao?
- Stable recovery window dài bao lâu?
- Có thử failback và node cũ quay lại không?

### 12.1. Failover attempts là đơn vị exposure riêng

Nếu chạy 1 triệu request trong một lần failover, đó không phải 1 triệu lần chứng minh failover thành công. Đó là một lần chuyển đổi với nhiều request được quan sát trong cùng sự kiện.

Báo cáo nên tách:
- Số lần failover scenario được thực hiện.
- Số lần hoàn tất trong RTO.
- Số request trong cửa sổ chuyển đổi.
- Số request lỗi/timeout.
- Số acknowledged writes trước fault.
- Số write còn lại sau recovery.
- Số duplicate/missing side effects.
- Số lần failback và stable window.

Một lần failover thành công không chứng minh xác suất failover thành công rất cao. Cần nhiều lần thử trên các failure mode và điều kiện khác nhau, đồng thời ghi nhận tính phụ thuộc giữa các lần.

## 13. Phát hiện lỗi hiếm: xác suất quan sát ít nhất một lỗi

Nếu mỗi trial độc lập có xác suất lỗi \(p\), xác suất thấy ít nhất một lỗi trong \(n\) trial là:

\[
P(X \geq 1)=1-(1-p)^n
\]

Ví dụ, nếu \(p=0.001\):
- 100 trial: xác suất thấy ít nhất một lỗi khoảng 9,5%.
- 1.000 trial: khoảng 63,2%.
- 3.000 trial: khoảng 95,0%.

Điều này giải thích vì sao một test ngắn có thể không thấy lỗi dù lỗi tồn tại. Nếu muốn có xác suất 95% phát hiện ít nhất một lỗi khi xác suất mỗi trial là \(p\), chọn:

\[
n \geq \frac{\ln(1-0.95)}{\ln(1-p)}
\]

Công thức này nói về xác suất phát hiện ít nhất một lỗi nếu \(p\) đã biết. Nó khác với việc dùng zero failures để đặt giới hạn trên cho \(p\). Hai câu hỏi không được trộn lẫn.

## 14. Dừng test khi không thấy lỗi: fixed sample và sequential testing

Nếu chạy đến một cỡ mẫu đã định trước rồi phân tích, đó là fixed-sample design. Nếu liên tục xem kết quả và dừng ngay khi thấy zero failures hoặc khi bound đạt mong muốn, việc lặp lại kiểm tra có thể làm mức sai số thống kê khác với mức đã khai báo.

Không nên:
- Kiểm tra confidence interval mỗi phút rồi dừng đúng lúc kết quả vừa đẹp.
- Chạy lại nhiều lần và chỉ báo cáo lần không lỗi.
- Tăng sample size sau khi thấy lỗi mà không ghi quy tắc.
- Bỏ các lần chạy không thuận lợi khỏi báo cáo tổng hợp.

Nếu cần quyết định theo thời gian thực, dùng sequential design hoặc stopping rule được định nghĩa trước, có kiểm soát alpha/error spending hoặc phương pháp phù hợp. Với reliability engineering, đôi khi mục tiêu là operational evidence hơn là hypothesis test; dù vậy, stopping rule vẫn cần minh bạch.

### 14.1. Rerun không xóa lần chạy trước

Nếu run đầu có failure và run thứ hai không lỗi, không được thay kết quả đầu bằng kết quả thứ hai. Ghi cả hai, điều kiện khác nhau, thay đổi đã thực hiện và lý do rerun. Sau fix, run mới là evidence về build/config mới; nó không làm sự kiện cũ biến mất.

## 15. Multiple comparisons và chọn lọc kết quả

Một test suite có thể đo hàng trăm metric, nhiều endpoint và nhiều cửa sổ. Nếu chỉ chọn metric không lỗi để báo cáo, kết luận sẽ bị thiên lệch.

Cần:
- Xác định primary SLI và acceptance criteria trước test.
- Phân biệt metric chính và exploratory metric.
- Báo cáo toàn bộ failure event theo taxonomy.
- Ghi số lượng so sánh hoặc scenario đã xem xét khi phù hợp.
- Không chọn riêng node, region hoặc time window thuận lợi.
- Không gộp các failure mode khác nhau thành một tỷ lệ chung nếu mẫu số không tương đương.

Nếu một trong nhiều invariant quan trọng bị vi phạm, trung bình tốt ở các metric khác không làm test pass.

## 16. Phân tầng kết quả thay vì chỉ báo một con số tổng

Một zero-failure result tổng thể có thể che failure mode hiếm trong một nhóm nhỏ. Nên phân tầng theo:
- Build/version.
- Node/replica/failure domain.
- Region/zone.
- Workload class và priority.
- Request type/operation.
- Dependency.
- Normal, peak và degraded load.
- Cold start/warm state.
- Trước, trong và sau failover.
- Fault type/intensity.

Phân tầng làm giảm kích thước mỗi nhóm và tăng độ bất định; nhưng nó cho biết phạm vi mà evidence thực sự hỗ trợ. Đừng gộp các nhóm khác nhau chỉ để tăng mẫu số.

## 17. Ví dụ: 0 lỗi trong soak test 72 giờ

Một service chạy 72 giờ trên 3 replica, không ghi nhận process crash. Có thể tính exposure danh nghĩa là:

\[
T = 3 \times 72 = 216 \text{ replica-hours}
\]

Nếu xem crash là một quá trình Poisson có rate không đổi, giới hạn trên một phía 95% khi zero events là:

\[
\lambda_u = \frac{2.996}{216}
\approx 0.0139 \text{ crash/replica-hour}
\]

Con số này khá rộng. Nó không chứng minh service có MTBF rất dài. Hơn nữa, ba replica cùng một cluster có thể chịu chung dependency hoặc failure domain, nên exposure không hoàn toàn độc lập.

Báo cáo hữu ích cần thêm:
- Workload rate và mix trong 72 giờ.
- Peak windows đã bao phủ.
- Memory/connection/queue trends.
- Số lần restart chủ động và maintenance.
- Node/zone diversity.
- Collector gaps.
- Failure modes đã inject.
- Có hay không state leak hoặc latency drift.

Không có crash là một kết quả; không có resource leak hoặc degradation dần là các kết quả khác cần metric riêng.

## 18. Ví dụ: 0 lỗi trong 5.000 lần reservation

Một test chạy 5.000 logical reservation operations và không có invariant violation. Nếu mỗi operation độc lập và cùng xác suất vi phạm \(p\), bound 95% theo quy tắc ba là:

\[
p_u \approx \frac{3}{5000}=0.0006
\]

Có thể nói giới hạn trên xấp xỉ 0,06% mỗi trial theo mô hình. Nhưng nếu 5.000 operation chỉ dùng một stock key, một database node và cùng một execution window, kết quả không chứng minh mọi hot key hoặc failover condition đều có cùng xác suất.

Cần bổ sung:
- Nhiều hot-key ratio.
- Nhiều data partitions.
- Concurrency và burst profile.
- Retry/timeout-after-commit.
- Database failover và redelivery.
- Ledger reconciliation.
- Kiểm tra các reservation được xác nhận có còn tồn tại sau recovery.

Đối với invariant quan trọng, không nên chấp nhận một bound xác suất lỗi dương chỉ vì nó nhỏ; tiêu chí có thể yêu cầu zero observed violations và điều tra mọi violation.

## 19. Mẫu báo cáo zero-failure có thể kiểm toán

~~~yaml
experiment_id: REL-ZERO-FAILURE-007
scenario: reliability-under-representative-load
build: service-build-2026.12.10
environment: isolated-reliability-test

observation:
  start_utc: "2026-12-10T00:00:00Z"
  end_utc: "2026-12-10T08:00:00Z"
  logical_operations: 10000
  observed_failures: 0
  excluded_operations: 0
  data_gaps: false

workload:
  normal_rps: 150
  peak_rps: 400
  operation_mix: checkout-and-read
  concurrency_profile: burst-and-steady

coverage:
  nodes: 3
  zones: 2
  fault_scenarios_executed:
    - dependency-latency
    - connection-reset
    - controlled-failover
  fault_application_verified: true

inference:
  model: binomial
  assumptions:
    - independent_trials
    - common_failure_probability
    - representative_sampling
  confidence_level: 0.95
  observed_rate: 0.0
  one_sided_upper_bound: 0.0002995
  method: exact_clopper_pearson_zero_event

instrumentation:
  client_results_complete: true
  server_metrics_complete: true
  transaction_audit_complete: true
  collector_gaps: 0
  invariant_checks: 10000

limitations:
  - Correlated failures across replicas may reduce effective exposure
  - Untested failure modes are outside this conclusion
  - Production workload may differ from the test profile

outcome:
  observed_result: ZERO_FAILURES
  statistical_claim_scope: tested-profile-only
  slo_evidence: supportive-not-universal-proof
  next_action: extend-failure-domain-coverage
~~~

Các giá trị chỉ minh họa. Bound phải được tính lại từ số trial hợp lệ và phương pháp đã chọn. Không copy một con số từ ví dụ sang báo cáo thực tế.

## 20. Checklist trước khi kết luận từ zero failures

- [ ] Đã định nghĩa chính xác failure event và success event.
- [ ] Đã ghi số logical operations và exposure có đơn vị.
- [ ] Đã tách logical operations khỏi internal attempts/retries.
- [ ] Đã xác định mô hình binomial, Poisson hoặc survival phù hợp.
- [ ] Đã nêu confidence level và loại bound/interval.
- [ ] Đã kiểm tra giả định độc lập, cùng phân phối và rate ổn định.
- [ ] Đã đánh giá cluster, burst và common-cause failures.
- [ ] Đã xác minh workload, topology và failure mode coverage.
- [ ] Đã xác minh fault injector thực sự áp dụng đúng target.
- [ ] Đã kiểm tra collector gaps, sampling và false negatives.
- [ ] Đã đối soát logical operation, transaction và side effect.
- [ ] Đã ghi censoring, excluded data và stopping rule.
- [ ] Đã phân tầng theo node, region, version và workload class khi cần.
- [ ] Đã báo cáo giới hạn suy luận và phạm vi không được kiểm chứng.
- [ ] SLI/SLO, RTO/RPO và recovery stable window có evidence tương ứng.
- [ ] Không dùng zero observed failures để tuyên bố xác suất lỗi bằng không.

## 21. Ghi nhớ

Không ghi nhận lỗi trong một thử nghiệm chỉ cho biết không thấy lỗi trong mẫu và điều kiện đã quan sát. Để suy luận về xác suất hoặc tần suất lỗi, cần có exposure rõ, mô hình phù hợp, confidence level, giả định độc lập/rate ổn định và instrumentation đủ khả năng phát hiện.

Với trial độc lập, zero failures có thể tạo giới hạn trên nhị thức; với sự kiện theo thời gian, mô hình Poisson có thể phù hợp nếu rate đủ ổn định; với lifetime có censoring, cần phương pháp survival. Các công thức không bù được workload thiếu đại diện, fault chưa thực sự được inject, tương quan giữa request hoặc telemetry bị mất.

Báo cáo đáng tin phải nói rõ điều gì đã được thử, điều gì không thấy, giới hạn thống kê là bao nhiêu và điều gì vẫn chưa biết. Chỉ kết hợp zero-failure evidence với coverage, invariant checks, SLI/SLO và recovery evidence mới tạo được cơ sở vững hơn cho quyết định reliability.
