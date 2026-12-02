# Chọn ngưỡng, cửa sổ quan sát và cỡ mẫu phù hợp

Sau khi triển khai một thay đổi, nhóm vận hành cần quyết định có thể tiếp tục mở rộng rollout hay phải tạm dừng, thu hẹp hoặc rollback. Một dashboard có nhiều biểu đồ chưa đủ để đưa ra quyết định nếu metric chưa có định nghĩa rõ, ngưỡng cảnh báo không gắn với mục tiêu dịch vụ, cửa sổ quan sát quá ngắn hoặc số lượng request quá ít để kết luận.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, quan sát thay đổi là quá trình so sánh hành vi trước và sau release, theo dõi tác động lên người dùng và dependency, rồi ra quyết định dựa trên bằng chứng. Ba yếu tố cần thiết là **ngưỡng (threshold)**, **cửa sổ quan sát (observation window)** và **cỡ mẫu (sample size)**. Chúng phải được thiết kế cùng nhau: ngưỡng cho biết điều gì được xem là bất thường, cửa sổ cho biết trong khoảng thời gian nào cần đánh giá, còn cỡ mẫu cho biết dữ liệu đã đủ để phân biệt tín hiệu với nhiễu hay chưa.

Bài này trình bày cách xây dựng baseline, chọn metric và guardrail, xác định ngưỡng tuyệt đối/tương đối, chọn cửa sổ theo traffic và chu kỳ nghiệp vụ, ước lượng cỡ mẫu, xử lý lưu lượng thấp và thiết kế quyết định tiếp tục hoặc rollback.

## 1. Quan sát thay đổi nhằm trả lời câu hỏi nào?

Một release có thể không làm process crash nhưng vẫn gây ra tác động xấu:

- Error rate tăng ở một endpoint nhưng tỷ lệ tổng thể gần như không đổi.
- p99 latency tăng dù latency trung bình vẫn tốt.
- Database connection pool bị bão hòa sau khi số replica tăng.
- Tỷ lệ thanh toán thành công giảm dù API health check vẫn xanh.
- Một nhóm tenant bị lỗi do dữ liệu hoặc cấu hình riêng.
- Queue lag tăng dần nhưng chưa vượt ngưỡng trong vài phút đầu.
- CPU và memory ổn định lúc đầu nhưng tăng sau khi cache đầy hoặc batch job chạy.

Vì vậy, quan sát sau deploy cần trả lời:

1. Hệ thống có tiếp tục đáp ứng SLO không?
2. Thay đổi có làm hành vi xấu đi so với baseline hoặc nhóm đối chứng không?
3. Tác động có tập trung ở một phiên bản, region, tenant hoặc loại request không?
4. Dữ liệu đã đủ đại diện để đưa ra kết luận chưa?
5. Có cần tiếp tục rollout, giữ nguyên tỷ lệ, điều tra hay rollback?
6. Có tác động chậm cần quan sát qua một chu kỳ nghiệp vụ không?

Không nên chỉ quan sát trạng thái Pod hoặc command deploy. Cần nối sự kiện release với metric kỹ thuật, metric nghiệp vụ và cohort đang nhận phiên bản mới.

## 2. Phân biệt health check, SLI, SLO và guardrail

Các khái niệm này có vai trò khác nhau:

- **Health check:** xác nhận instance có thể khởi động hoặc phục vụ theo điều kiện kỹ thuật cơ bản.
- **SLI (Service Level Indicator):** chỉ số đo trải nghiệm hoặc chất lượng dịch vụ, ví dụ tỷ lệ request thành công hoặc latency.
- **SLO (Service Level Objective):** mục tiêu đặt cho SLI trong một khoảng thời gian, ví dụ 99,9% request hợp lệ thành công trong 30 ngày.
- **Guardrail:** điều kiện giới hạn rủi ro khi triển khai, ví dụ error rate không tăng quá mức hoặc payment success không giảm vượt ngưỡng.

Health check đạt không chứng minh SLO đạt. SLO đạt trong toàn hệ thống cũng chưa chứng minh phiên bản mới không gây lỗi cho một cohort nhỏ, vì traffic của phiên bản cũ có thể làm loãng số liệu tổng.

### Metric phục vụ quyết định rollout

Nên chọn một tập metric nhỏ nhưng đại diện:

| Nhóm | Metric ví dụ | Câu hỏi |
|---|---|---|
| Reliability | Error rate, timeout, availability | Có nhiều request thất bại hơn không? |
| Latency | p50, p95, p99 | Người dùng có phải chờ lâu hơn không? |
| Saturation | CPU, memory, throttling, connection wait | Tài nguyên có gần bão hòa không? |
| Dependency | DB latency, cache hit, queue lag | Dependency có trở thành bottleneck không? |
| Business | Payment success, order completion, conversion | Luồng nghiệp vụ có bị ảnh hưởng không? |
| Data quality | Duplicate, missing, invalid state | Dữ liệu có sai hoặc thiếu không? |
| Security | Authorization failure, policy denial | Thay đổi có mở quyền hoặc chặn nhầm không? |

Metric cần gắn với hành vi có ý nghĩa. CPU thấp không luôn tốt nếu worker đang bị block chờ dependency; error rate thấp cũng không đủ nếu request quan trọng bị bỏ qua hoặc không được ghi nhận.

## 3. Xây dựng baseline trước khi triển khai

Baseline là dữ liệu tham chiếu để đánh giá thay đổi. Nếu không có baseline, nhóm khó phân biệt lỗi do release với biến động bình thường của traffic.

### Chọn khoảng baseline

Baseline nên đại diện cho:

- Các ngày trong tuần và giờ cao điểm liên quan.
- Request mix và tỷ lệ endpoint.
- Region, tenant hoặc loại khách hàng quan trọng.
- Batch, scheduler và tác vụ định kỳ.
- Mức tải tương đương với giai đoạn rollout.

Một baseline chỉ lấy từ 15 phút trước deploy có thể không đại diện cho chu kỳ trong ngày. Với hệ thống có seasonality, nên so sánh cùng khung giờ hoặc cùng ngày trong tuần khi dữ liệu đủ.

### Dùng median và percentile khi phân bố lệch

Latency và thời gian xử lý thường có phân bố lệch. Trung bình có thể bị ảnh hưởng bởi một số request rất chậm. Nên theo dõi median và percentile phù hợp, đặc biệt p95 hoặc p99 cho trải nghiệm tail latency.

Không so sánh p99 từ hai tập dữ liệu có cỡ mẫu rất khác nhau mà không xét độ bất định. Khi số request nhỏ, percentile cao có thể thay đổi mạnh chỉ vì vài quan sát.

### Baseline phải có cùng định nghĩa

Trước và sau release cần dùng cùng:

- Bộ lọc request hợp lệ.
- Quy tắc loại health check hoặc synthetic traffic.
- Đơn vị đo và aggregation interval.
- Timezone và ranh giới cửa sổ.
- Nhãn phiên bản và cohort.
- Quy tắc xử lý retry, timeout và duplicate.

Nếu định nghĩa metric thay đổi cùng lúc với release, chênh lệch có thể đến từ cách đo thay vì hành vi dịch vụ.

## 4. Gắn metric với release và cohort

Khi nhiều phiên bản chạy cùng lúc, metric tổng hợp có thể che khuất lỗi của phiên bản mới. Cần gắn telemetry với các nhãn có thể truy vết:

- Service và environment.
- Release ID hoặc version.
- Artifact digest hoặc build revision khi phù hợp.
- Deployment slot, canary cohort hoặc rollout stage.
- Region/zone.
- Endpoint hoặc operation.
- Loại tenant hoặc phân khúc đã được phép dùng làm dimension.

Không nên thêm user ID, order ID hoặc giá trị có cardinality rất cao vào metric label. Dùng trace/log có kiểm soát hoặc cohort ID đã được chuẩn hóa để điều tra chi tiết.

### So sánh cùng loại traffic

Nếu phiên bản mới nhận nhiều request nặng hơn, so sánh metric tổng thể có thể kết luận sai. Nên phân tầng theo endpoint, request class, region hoặc tenant segment để so sánh tương đương.

Cũng cần tránh Simpson's paradox: tỷ lệ tổng thể có thể cải thiện trong khi từng phân khúc đều xấu đi, hoặc ngược lại, chỉ vì tỷ trọng traffic giữa các nhóm thay đổi.

### Nhóm đối chứng

Nếu có thể, giữ một nhóm chưa nhận thay đổi trong thời gian quan sát. Nhóm đối chứng giúp phân biệt tác động của release với sự kiện bên ngoài như traffic tăng, provider chậm hoặc chiến dịch kinh doanh.

Nhóm đối chứng phải tương đồng về request mix và điều kiện. Nếu nhóm mới chỉ gồm tenant lớn còn nhóm cũ chỉ gồm tenant nhỏ, so sánh thô có thể gây sai lệch.

## 5. Định nghĩa metric trước khi chọn threshold

Một metric cần được định nghĩa đủ rõ để hai người tính ra cùng một kết quả.

Ví dụ error rate:

~~~text
error_rate = failed_eligible_requests / total_eligible_requests
~~~

Cần xác định failed request bao gồm loại lỗi nào: 5xx, timeout, lỗi nghiệp vụ, retry cuối cùng thất bại hay cả 4xx? Một request bị retry ba lần rồi thành công được tính một lần hay ba lần? Health check và bot traffic có được tính không?

Ví dụ payment success:

~~~text
payment_success_rate = successful_payment_attempts / eligible_payment_attempts
~~~

Cần định nghĩa eligible attempt, loại trừ giao dịch bị người dùng hủy có chủ đích hay không, và xử lý payment pending chưa có kết quả cuối thế nào.

### Mẫu định nghĩa metric

| Thuộc tính | Cần mô tả |
|---|---|
| Tên | Tên ổn định, có ý nghĩa |
| Numerator | Số sự kiện thành công/thất bại |
| Denominator | Tổng số cơ hội hợp lệ |
| Unit | Phần trăm, ms, count, bytes hoặc rate |
| Aggregation | Sum, ratio, percentile, max hoặc average |
| Dimensions | Version, endpoint, region, cohort |
| Exclusions | Health check, test traffic, canceled flow |
| Source | Application metric, gateway, database hoặc business event |
| Freshness | Độ trễ dữ liệu |
| Owner | Nhóm chịu trách nhiệm định nghĩa |

## 6. Chọn threshold tuyệt đối và tương đối

Có hai cách nhìn phổ biến.

### Ngưỡng tuyệt đối

Ngưỡng tuyệt đối gắn với giới hạn dịch vụ hoặc yêu cầu nghiệp vụ. Ví dụ:

- Error rate không vượt 1%.
- p95 latency không vượt 400 ms.
- Queue age không vượt 2 phút.
- Payment success không thấp hơn 97%.

Ưu điểm là dễ hiểu và gắn với SLO. Nhược điểm là không phải lúc nào cũng phát hiện suy giảm tương đối. Nếu baseline error rate là 0,05% và release tăng lên 0,5%, dịch vụ vẫn dưới ngưỡng 1% nhưng mức lỗi đã tăng gấp 10 lần.

### Ngưỡng tương đối

Ngưỡng tương đối so sánh với baseline hoặc control group. Ví dụ:

- Error rate tăng hơn 20% so với baseline.
- p95 latency tăng hơn 15%.
- Tỷ lệ hoàn tất giao dịch giảm hơn 2 điểm phần trăm.
- Queue lag tăng liên tục trong ba cửa sổ.

Ngưỡng tương đối nhạy với thay đổi, nhưng có thể tạo cảnh báo khi baseline vốn đã xấu hoặc gần bằng 0.

### Kết hợp hai loại ngưỡng

Thường nên dùng cả hai:

- Ngưỡng tuyệt đối bảo vệ SLO và giới hạn rủi ro.
- Ngưỡng tương đối phát hiện suy giảm so với trạng thái trước release.
- Ngưỡng theo cohort phát hiện lỗi tập trung ở phiên bản mới.
- Điều kiện nghiêm trọng tức thời dừng rollout ngay, không chờ đủ mẫu thống kê.

Ví dụ: dừng rollout nếu error rate của cohort mới vượt 1% hoặc tăng hơn 50% so với control trong cửa sổ đủ mẫu. Ngưỡng cụ thể cần dựa trên SLO, baseline, mức độ nghiêm trọng và khả năng chịu lỗi.

## 7. Phân biệt phần trăm tương đối và điểm phần trăm

Hai cách diễn đạt thường bị nhầm:

- Tăng từ 2% lên 3% là tăng **1 điểm phần trăm**.
- Mức tăng tương đối là (3% - 2%) / 2% = **50%**.

Nếu conversion giảm từ 10% xuống 9%, mức giảm là 1 điểm phần trăm hoặc 10% tương đối.

Khi viết threshold, phải nói rõ đang dùng relative change hay percentage-point change. Nếu không, nhóm có thể hiểu sai mức độ nghiêm trọng và mở rộng rollout quá sớm hoặc rollback không cần thiết.

## 8. Ngưỡng phải xét baseline và độ bất định

Một chênh lệch quan sát được chưa chắc là tác động thật. Với cỡ mẫu nhỏ, tỷ lệ có thể dao động nhiều. Với cỡ mẫu lớn, một chênh lệch rất nhỏ có thể có ý nghĩa thống kê nhưng không có ý nghĩa vận hành.

Cần xem:

- Baseline rate hoặc phân bố.
- Cỡ mẫu ở mỗi cohort.
- Độ bất định hoặc khoảng tin cậy.
- Mức thay đổi tối thiểu có ý nghĩa nghiệp vụ.
- Mức độ nghiêm trọng của sự cố.
- Số lần kiểm tra đã thực hiện.

Không nên chỉ dựa vào p-value hoặc một đường threshold cứng mà bỏ qua tác động thực tế.

### Khoảng tin cậy cho tỷ lệ

Với tỷ lệ thành công/thất bại, khoảng tin cậy cho biết độ bất định quanh tỷ lệ ước lượng. Khi số mẫu ít hoặc tỷ lệ gần 0/1, khoảng tin cậy Wald đơn giản có thể không phù hợp; Wilson hoặc exact interval thường ổn định hơn.

Nếu không có lỗi nào trong N request độc lập, không thể kết luận xác suất lỗi bằng 0. Quy tắc gần đúng “rule of three” cho biết cận trên 95% của tỷ lệ lỗi xấp xỉ 3/N. Ví dụ 0 lỗi trong 1.000 request vẫn tương ứng với cận trên gần 0,3%, chưa đủ chứng minh lỗi hiếm hơn 0,01%.

Giả định độc lập có thể không đúng nếu request đến theo burst, cùng tenant hoặc cùng session. Khi đó cần xem clustering và phân bố thực tế.

## 9. Chọn observation window

Observation window là khoảng dữ liệu được dùng để đánh giá một quyết định. Một cửa sổ quá ngắn dễ phản ứng với nhiễu; quá dài làm chậm phát hiện sự cố và giữ rollout ở trạng thái rủi ro lâu hơn.

### Chọn theo loại tín hiệu

| Tín hiệu | Cửa sổ thường cần xem xét | Lý do |
|---|---|---|
| Crash/startup failure | Theo event, gần thời gian thực | Cần phát hiện ngay |
| 5xx/timeout | Cửa sổ ngắn và liên tục | Tác động có thể tăng nhanh |
| CPU/memory saturation | Nhiều cửa sổ ngắn và xu hướng | Phân biệt spike với quá tải kéo dài |
| p95/p99 latency | Đủ request trong mỗi cửa sổ | Percentile cần cỡ mẫu phù hợp |
| Queue lag | Theo xu hướng và tuổi message | Backlog có thể tích lũy dần |
| Payment/order completion | Bao phủ thời gian hoàn tất giao dịch | Kết quả nghiệp vụ có độ trễ |
| Refund/chargeback | Theo chu kỳ dài hơn | Sự kiện xuất hiện trễ |
| Batch/scheduler | Bao phủ ít nhất một chu kỳ liên quan | Tác vụ chưa chạy thì chưa có dữ liệu |

Các khoảng thời gian như 5 phút, 15 phút hoặc 1 giờ chỉ là ví dụ. Không có cửa sổ chuẩn cho mọi dịch vụ.

### Warm-up và startup period

Sau khi deploy, instance có thể cần nạp cache, JIT compile, mở connection hoặc đồng bộ dữ liệu. Nếu đánh giá ngay trong warm-up, nhóm có thể rollback do một spike có thể dự đoán.

Tuy nhiên, không nên bỏ qua mọi metric trong startup. Crash loop, lỗi cấu hình, thiếu secret hoặc không kết nối được dependency cần được phát hiện ngay. Có thể định nghĩa riêng startup gate và steady-state observation window.

### Bao phủ chu kỳ nghiệp vụ

Một release ảnh hưởng đến báo cáo hàng ngày cần được quan sát qua thời điểm job chạy. Một thay đổi thanh toán cần đủ thời gian để callback và settlement xuất hiện. Một thay đổi scheduler có thể cần quan sát ít nhất một lần chạy theo lịch.

Không nên chấp nhận release chỉ vì metric tương tác trong vài phút đầu tốt nếu rủi ro chính nằm ở tác vụ chạy hàng giờ hoặc hàng ngày.

## 10. Rolling window, fixed window và cumulative window

### Fixed window

Chia dữ liệu thành các khoảng rời nhau, ví dụ 5 phút mỗi cửa sổ. Dễ báo cáo và so sánh, nhưng sự cố ở ranh giới có thể bị chia làm hai cửa sổ.

### Rolling window

Cửa sổ trượt cập nhật liên tục, ví dụ luôn xét 10 phút gần nhất. Phản ứng nhanh nhưng các lần đánh giá liên tiếp có dữ liệu chồng lặp và không độc lập.

### Cumulative window

Tích lũy từ thời điểm bắt đầu rollout đến hiện tại. Hữu ích để theo dõi tổng thể, nhưng lỗi mới có thể bị pha loãng bởi nhiều dữ liệu tốt trước đó.

Có thể dùng kết hợp: rolling window cho cảnh báo tức thời, fixed window cho gate theo giai đoạn và cumulative window cho báo cáo release. Phải ghi rõ loại cửa sổ khi hiển thị metric để người đọc hiểu đúng.

## 11. Chọn cỡ mẫu cho tỷ lệ

Cỡ mẫu là số quan sát hợp lệ cần có để ước lượng một tỷ lệ hoặc phát hiện mức thay đổi mong muốn với độ bất định chấp nhận được.

Với tỷ lệ nhị phân như thành công/thất bại, một công thức gần đúng để ước lượng một tỷ lệ với sai số biên E ở mức tin cậy đã chọn là:

~~~text
n ≈ z² × p × (1 - p) / E²
~~~

Trong đó:

- n là số quan sát cần có.
- z là hệ số theo mức tin cậy, ví dụ khoảng 1,96 cho 95% hai phía.
- p là tỷ lệ dự kiến.
- E là sai số biên tuyệt đối, tính theo tỷ lệ.

Ví dụ, muốn ước lượng tỷ lệ lỗi quanh 2% với sai số biên 0,5 điểm phần trăm ở mức tin cậy 95%:

~~~text
p = 0.02
E = 0.005
z = 1.96

n ≈ 1.96² × 0.02 × 0.98 / 0.005²
  ≈ 3,012 observations
~~~

Đây là ước lượng cho một tỷ lệ dưới các giả định đơn giản. Nó không tự động là cỡ mẫu phù hợp cho mọi phép so sánh rollout. Nếu mẫu không độc lập, có nhiều nhóm, nhiều metric hoặc tỷ lệ rất thấp, cần điều chỉnh phương pháp.

### Chọn p khi chưa biết baseline

Nếu chưa có ước lượng p, dùng p = 0,5 tạo cỡ mẫu lớn nhất cho công thức tỷ lệ đơn giản. Nhưng trong vận hành, thường có baseline lịch sử để chọn giá trị phù hợp hơn. Không nên dùng một p tùy ý nếu có dữ liệu thực tế.

## 12. Cỡ mẫu để so sánh hai tỷ lệ

Khi so sánh conversion hoặc error rate giữa cohort mới và nhóm đối chứng, cỡ mẫu phụ thuộc:

- Baseline rate.
- Mức chênh lệch tối thiểu muốn phát hiện.
- Mức ý nghĩa thống kê.
- Statistical power.
- Tỷ lệ phân bổ giữa các nhóm.
- Mức tương quan hoặc clustering theo tenant/session.
- Số metric và số lần phân tích.

Với hai nhóm có kích thước bằng nhau, công thức gần đúng cho mỗi nhóm có thể biểu diễn:

~~~text
n_per_group ≈
  [ z_(1-alpha/2) × sqrt(2 × p_bar × (1-p_bar))
    + z_(1-beta) × sqrt(p1 × (1-p1) + p2 × (1-p2)) ]²
  / (p2 - p1)²
~~~

Trong đó p1 và p2 là hai tỷ lệ dự kiến, p_bar là trung bình của chúng, alpha là xác suất false positive mục tiêu và 1-beta là power.

Ví dụ minh họa: baseline conversion 5%, nhóm mới kỳ vọng 6%, alpha 5% hai phía và power 80%. Ước lượng đơn giản cần khoảng 8.000 quan sát mỗi nhóm. Đây chỉ là con số lập kế hoạch; công cụ thống kê phù hợp nên được dùng khi quyết định thử nghiệm có ý nghĩa lớn.

Nếu chỉ có 500 quan sát mỗi nhóm, không nên kết luận “không có khác biệt” chỉ vì chưa thấy kết quả có ý nghĩa thống kê. Có thể dữ liệu chưa đủ để phát hiện mức thay đổi 1 điểm phần trăm.

### Mức thay đổi tối thiểu có ý nghĩa

Cỡ mẫu phải gắn với mức thay đổi mà nhóm thực sự quan tâm. Nếu chỉ cần phát hiện conversion giảm 5 điểm phần trăm, cần ít mẫu hơn so với việc phát hiện giảm 0,2 điểm phần trăm.

Chọn mức thay đổi quá nhỏ có thể làm thời gian quan sát và chi phí thử nghiệm tăng rất lớn mà không giúp quyết định sản phẩm tốt hơn.

## 13. Cỡ mẫu cho latency percentile và tail behavior

Latency thường được đánh giá bằng p50, p95 và p99. Để ước lượng percentile cao, cần nhiều request hơn so với việc ước lượng trung bình.

Ví dụ trực quan:

- Với 1.000 request, chỉ khoảng 10 request nằm trong 1% chậm nhất.
- Với 10.000 request, khoảng 100 request nằm trong 1% chậm nhất.
- Với 100.000 request, khoảng 1.000 request nằm trong 1% chậm nhất.

Đây là số lượng kỳ vọng theo percentile, không phải bảo đảm về độ chính xác. Phân bố, burst, tương quan request và cách tính percentile đều ảnh hưởng kết quả.

### Tránh so sánh percentile từ mẫu quá nhỏ

Nếu mỗi cohort chỉ có vài trăm request, p99 có thể phản ánh một hoặc hai request bất thường. Nên:

- Đặt minimum request count cho mỗi cửa sổ.
- Xem cả p95, p99 và histogram.
- So sánh cùng request class.
- Xem số lượng quan sát ở tail.
- Dùng histogram bucket phù hợp với SLO.
- Không dùng average thay cho tail latency nếu SLO liên quan người dùng chậm nhất.

Với hệ thống có lưu lượng thấp, có thể dùng synthetic test hoặc load test bổ sung, nhưng phải phân biệt kết quả test với traffic thật.

## 14. Cỡ mẫu cho lỗi hiếm và sự kiện nghiêm trọng

Một số lỗi có tỷ lệ rất thấp nhưng hậu quả lớn, ví dụ mất dữ liệu, giao dịch trùng hoặc truy cập trái phép. Không thể chỉ dựa vào số lượng request để quyết định bỏ qua.

Nếu không quan sát thấy lỗi trong N quan sát độc lập, rule of three ước lượng cận trên 95% khoảng 3/N. Muốn cận trên nhỏ hơn 0,1%, cần xấp xỉ 3.000 quan sát không có lỗi. Muốn nhỏ hơn 0,01%, cần khoảng 30.000 quan sát.

Nhưng với sự kiện nghiêm trọng, một sự cố duy nhất có thể đủ để dừng rollout ngay. Cỡ mẫu là công cụ hiểu độ bất định, không phải lý do trì hoãn phản ứng với mất dữ liệu, lỗi bảo mật hoặc sai lệch tài chính.

### Đếm event thay vì chỉ tỷ lệ

Với lỗi hiếm, theo dõi cả số lượng tuyệt đối và tỷ lệ. Một lỗi trong 10 request là 10%; một lỗi trong 1 triệu request là 0,0001%. Cùng một số event có ý nghĩa khác nhau tùy denominator và mức độ nghiêm trọng.

Tuy nhiên, không nên làm nhẹ một sự cố nghiêm trọng chỉ vì tỷ lệ tổng thấp. Phân loại theo severity và tác động là bắt buộc.

## 15. Cửa sổ quan sát phải đủ mẫu và đủ thời gian

Cỡ mẫu và thời gian là hai điều kiện khác nhau:

- Có thể đạt đủ 10.000 request trong một phút ở giờ cao điểm nhưng chưa bao phủ batch job.
- Có thể quan sát cả một ngày nhưng chỉ có vài chục giao dịch hợp lệ.
- Một job chạy mỗi đêm có thể chưa xuất hiện dù cửa sổ đã đủ dài về thời gian.

Một gate có thể yêu cầu đồng thời:

~~~text
window_duration >= minimum_duration
eligible_sample_count >= minimum_sample_size
data_freshness <= maximum_lag
all_required_segments_present == true
~~~

Nếu một điều kiện chưa đạt, trạng thái nên là **insufficient evidence** hoặc **hold**, không phải pass.

### Cửa sổ theo traffic

Với API có traffic cao, có thể dùng cửa sổ ngắn hơn nhưng vẫn cần minimum sample. Với dịch vụ B2B ít giao dịch, cần cửa sổ dài hơn hoặc rollout theo tenant để thu thập đủ dữ liệu.

Cửa sổ phải tính đến traffic distribution. Một cohort 5% theo số tài khoản có thể tạo 40% request nếu các tài khoản được chọn có tải lớn.

## 16. Sequential monitoring và việc nhìn dữ liệu liên tục

Trong rollout, nhóm thường xem dashboard nhiều lần. Nếu liên tục kiểm tra p-value hoặc khoảng tin cậy theo cách của một phép thử cố định, xác suất false positive có thể tăng do repeated peeking.

Các cách kiểm soát:

- Định trước các thời điểm/gate đánh giá.
- Dùng sequential testing hoặc alpha-spending khi cần quyết định thống kê liên tục.
- Dùng control chart hoặc alert rule phù hợp cho vận hành.
- Tách cảnh báo tức thời khỏi kết luận experiment.
- Ghi lại số lần phân tích và các metric đã xem.
- Không thay đổi threshold sau khi thấy kết quả chỉ để hợp thức hóa rollout.

Không phải mọi quyết định vận hành đều cần p-value. Error budget burn, SLO violation, crash loop hoặc data integrity failure có thể được xử lý theo rule tức thời.

### Rolling window không làm các phép đo độc lập

Hai cửa sổ trượt liên tiếp có thể chia sẻ hầu hết request. Không nên coi chúng như hai thí nghiệm độc lập để nhân đôi bằng chứng. Khi cần suy luận thống kê, phải xét cách lấy mẫu và phụ thuộc thời gian.

## 17. Ngưỡng theo SLO và error budget

SLO cung cấp ngữ cảnh để đặt guardrail. Nếu error budget đang gần cạn, nhóm có thể chọn rollout thận trọng hơn hoặc yêu cầu bằng chứng mạnh hơn.

Ví dụ:

- SLO availability 99,9% tương ứng error budget 0,1% trong cửa sổ SLO.
- Nếu release làm tăng error rate và tiêu thụ budget nhanh, cần pause rollout.
- Burn rate có thể cho biết tốc độ tiêu thụ error budget trong cửa sổ ngắn và dài.

Một alert burn rate thường kết hợp cửa sổ ngắn để phát hiện sự cố nhanh và cửa sổ dài để tránh phản ứng quá mức với spike ngắn. Ngưỡng cụ thể phụ thuộc SLO và chính sách vận hành.

Không dùng SLO toàn tháng làm ngưỡng duy nhất cho canary 5 phút. Một release có thể gây lỗi lớn trong cohort mới nhưng chưa đủ thời gian để làm SLO tháng vượt mục tiêu.

## 18. Chọn ngưỡng theo severity và khả năng phục hồi

Không phải metric nào cũng nên có cùng chính sách phản ứng.

### Severity 0: sự cố không thể chấp nhận

Ví dụ:

- Truy cập trái phép hoặc authorization bị bypass.
- Mất dữ liệu hoặc giao dịch tài chính sai.
- Ghi trùng gây tác dụng phụ không thể đảo ngược.
- Migration phá hủy dữ liệu.

Một sự kiện đã xác minh có thể đủ để dừng rollout ngay.

### Severity 1: suy giảm dịch vụ nghiêm trọng

Ví dụ:

- Error rate tăng mạnh.
- p99 latency vượt SLO liên tục.
- Payment/order completion giảm đáng kể.
- Queue lag tăng đến mức không thể phục hồi trong thời gian cho phép.

Có thể yêu cầu một cửa sổ ngắn đủ mẫu hoặc xác nhận từ nhiều tín hiệu, nhưng không trì hoãn nếu tác động đang lan rộng.

### Severity 2: suy giảm nhẹ hoặc chưa rõ nguyên nhân

Ví dụ:

- CPU tăng nhẹ nhưng chưa có saturation.
- p95 latency dao động quanh baseline.
- Một metric phụ thay đổi nhưng business guardrail ổn định.

Có thể giữ rollout ở tỷ lệ hiện tại, thu thập thêm dữ liệu và điều tra trước khi quyết định.

### Severity 3: tín hiệu thông tin

Ví dụ:

- Cache warm-up tạo spike ngắn đã dự đoán.
- Số replica thay đổi trong rollout.
- Một metric không ảnh hưởng SLO thay đổi nhỏ.

Ghi nhận và theo dõi, không nhất thiết dừng rollout.

## 19. Low traffic: khi không thể đạt đủ cỡ mẫu

Một dịch vụ nội bộ hoặc B2B có thể chỉ có vài giao dịch mỗi giờ. Chờ đủ mẫu thống kê có thể kéo dài nhiều ngày.

Một số lựa chọn:

- Rollout theo từng tenant hoặc nhóm khách hàng có đại diện.
- Dùng synthetic transaction để kiểm tra đường kỹ thuật.
- Chạy load test trên môi trường tương đương.
- Dùng shadow traffic nếu không tạo side effect.
- Kéo dài cửa sổ quan sát qua chu kỳ nghiệp vụ.
- Dùng leading indicator như validation error, dependency call failure hoặc queue lag.
- Giữ rollback nhanh và phạm vi rollout nhỏ.
- Yêu cầu xác nhận thủ công từ owner nghiệp vụ cho luồng rủi ro cao.

Synthetic traffic không thay thế hoàn toàn hành vi thật. Nó có thể không phản ánh dữ liệu, quyền, thiết bị hoặc thói quen người dùng production. Phải đánh dấu riêng nguồn synthetic và không trộn vào conversion metric.

### Chuyển sang đánh giá theo cohort

Khi tổng traffic thấp, có thể đánh giá từng tenant hoặc nhóm tài khoản. Tuy nhiên, mỗi tenant có workload khác nhau; cần chọn cohort đại diện và ghi rõ giới hạn kết luận.

Không nên mở rộng cho toàn bộ khách hàng chỉ vì một tenant pilot thành công nếu tenant đó có cấu hình hoặc dữ liệu đặc biệt.

## 20. Kết hợp metric kỹ thuật và nghiệp vụ

Một release có thể cải thiện một metric nhưng làm xấu metric khác. Ví dụ cache giúp latency giảm nhưng dữ liệu stale tăng; retry làm tỷ lệ thành công cuối cùng tăng nhưng duplicate side effect cũng tăng.

Nên xác định:

- **Primary metric:** chỉ số chính phản ánh mục tiêu thay đổi.
- **Guardrail metrics:** chỉ số không được suy giảm vượt ngưỡng.
- **Diagnostic metrics:** dùng để tìm nguyên nhân khi có vấn đề.
- **Safety metrics:** dữ liệu, quyền truy cập và tác dụng phụ cần bảo vệ nghiêm ngặt.

Ví dụ với thay đổi checkout:

| Loại | Metric |
|---|---|
| Primary | Checkout completion rate |
| Guardrail | Payment success, duplicate charge, p95 latency |
| Diagnostic | Provider timeout, DB connection wait, retry count |
| Safety | Authorization failure, amount mismatch, duplicate order |

Không nên tối ưu primary metric bằng cách làm xấu guardrail. Nếu checkout completion tăng nhưng duplicate charge cũng tăng, release không đạt.

## 21. Quyết định rollout: proceed, hold, rollback

Một quy trình rõ ràng nên có ít nhất ba kết quả.

### Proceed

Tiếp tục mở rộng khi:

- Minimum duration đạt.
- Minimum sample size đạt.
- Dữ liệu mới đủ freshness.
- Guardrails kỹ thuật và nghiệp vụ đạt.
- Không có sự cố severity cao.
- Cohort và request mix đủ đại diện.
- Dependency còn capacity.

### Hold

Giữ nguyên tỷ lệ khi:

- Chưa đủ mẫu.
- Dữ liệu telemetry bị trễ hoặc thiếu.
- Metric xung đột nhau.
- Một phân khúc chưa được quan sát.
- Có tín hiệu bất thường chưa rõ nguyên nhân.
- Chưa qua chu kỳ batch hoặc nghiệp vụ cần thiết.

Hold là trạng thái có chủ đích. Không tăng rollout chỉ vì pipeline đã chờ lâu.

### Rollback hoặc disable

Rollback/disable khi:

- Guardrail nghiêm trọng bị vi phạm.
- Có dấu hiệu mất dữ liệu, sai giao dịch hoặc lỗi bảo mật.
- Error rate/latency vượt ngưỡng trong điều kiện đủ mẫu.
- Sự cố tập trung ở phiên bản mới và có quan hệ thời gian rõ.
- Hệ thống không còn đủ capacity để tiếp tục.
- Một dependency đang chịu tác động dây chuyền.

Với lỗi nghiêm trọng, không cần chờ đạt sample size. Dừng tác động trước, điều tra sau.

~~~mermaid
flowchart TD
    A[Release bắt đầu nhận traffic] --> B[Thu thập metric theo version/cohort]
    B --> C{Có safety incident nghiêm trọng?}
    C -->|Có| R[Disable hoặc rollback ngay]
    C -->|Không| D{Đủ thời gian, mẫu và dữ liệu mới?}
    D -->|Không| H[Hold tỷ lệ hiện tại]
    H --> B
    D -->|Có| E{Guardrails đạt?}
    E -->|Không| F[Pause và điều tra]
    F --> G{Tác động vượt ngưỡng rollback?}
    G -->|Có| R
    G -->|Không| H
    E -->|Có| I{Còn phân khúc/chu kỳ chưa quan sát?}
    I -->|Có| H
    I -->|Không| P[Proceed sang nấc rollout tiếp theo]
~~~

## 22. Ví dụ tính toán cho checkout-service

Giả sử checkout-service triển khai phiên bản mới cho một cohort. Baseline có:

- Payment success rate: 98%.
- Error rate: 0,4%.
- p95 latency: 320 ms.
- Duplicate charge: 0 trong dữ liệu quan sát gần đây.

Nhóm đặt mục tiêu phát hiện payment success giảm từ 98% xuống 96% hoặc thấp hơn, đồng thời không chấp nhận bất kỳ duplicate charge đã xác minh nào.

### Định nghĩa guardrail

- Payment success: không giảm quá 2 điểm phần trăm so với baseline.
- Error rate: không vượt 1% và không tăng quá 50% tương đối so với baseline khi đủ mẫu.
- p95 latency: không vượt 450 ms trong cửa sổ đủ request.
- Duplicate charge: bất kỳ event đã xác minh nào đều kích hoạt pause/disable để điều tra.

Các ngưỡng này là ví dụ minh họa, không phải tiêu chuẩn chung.

### Cỡ mẫu

Nếu mục tiêu là ước lượng một tỷ lệ quanh 98% với sai số biên 0,5 điểm phần trăm ở mức tin cậy 95%, công thức tỷ lệ đơn giản cho kết quả:

~~~text
p = 0.98
E = 0.005
z = 1.96

n ≈ 1.96² × 0.98 × 0.02 / 0.005²
  ≈ 3,012 eligible payment attempts
~~~

Đây là số mẫu để ước lượng tỷ lệ với sai số biên giả định. Để so sánh hai cohort và phát hiện mức giảm cụ thể với power định trước, cần tính cỡ mẫu cho hai tỷ lệ, thường lớn hơn hoặc khác đáng kể.

### Cửa sổ quan sát

Nếu cohort tạo được 3.000 payment attempt trong 30 phút, nhóm có thể đã đạt số mẫu cho ước lượng tỷ lệ, nhưng vẫn cần kiểm tra callback, retry và settlement nếu các luồng đó có độ trễ.

Nếu chỉ có 200 attempt mỗi giờ, nhóm cần kéo dài cửa sổ và giữ rollout ở tỷ lệ hiện tại. Không kết luận pass chỉ vì không có lỗi trong 10 phút đầu.

### Quyết định

- Không có duplicate charge, metric đủ mẫu và guardrail đạt: có thể mở rộng nấc tiếp theo.
- Dữ liệu chưa đủ hoặc callback chưa hoàn tất: hold.
- Có duplicate charge đã xác minh: disable/rollback ngay và điều tra dữ liệu.
- Error rate tăng nhưng chỉ ở một provider region: giữ rollout, phân tầng và kiểm tra dependency trước khi quyết định.

## 23. Thiết kế dashboard và release report

Dashboard phục vụ quyết định cần cho thấy:

- Thời điểm deploy, thời điểm bắt đầu rollout và các nấc traffic.
- Version/digest đang nhận traffic.
- Baseline và control group.
- Metric theo cohort và phân khúc.
- Threshold, observed value và trạng thái gate.
- Observation window và sample count.
- Data freshness và ingestion lag.
- SLO/error budget context.
- Các event cảnh báo và quyết định đã đưa ra.

### Hiển thị trạng thái đủ rõ

Mỗi gate có thể dùng các trạng thái:

- **PASS:** đủ dữ liệu và đạt điều kiện.
- **FAIL:** điều kiện bị vi phạm.
- **HOLD:** chưa đủ mẫu/thời gian hoặc cần điều tra.
- **NOT APPLICABLE:** metric không áp dụng cho release này.
- **STALE:** dữ liệu quá cũ hoặc pipeline telemetry lỗi.

Không dùng màu xanh khi metric chưa có dữ liệu. “Không có lỗi được ghi nhận” khác với “đã chứng minh không có lỗi”.

### Release report

Lưu lại:

- Release ID và artifact digest.
- Cohort và tỷ lệ traffic.
- Baseline period và observation window.
- Metric definition và threshold version.
- Sample size thực tế.
- Observed result và khoảng bất định nếu có.
- Guardrail status.
- Quyết định proceed/hold/rollback.
- Người hoặc automation đưa ra quyết định.
- Link tới dashboard, trace và incident liên quan.

## 24. Các sai lệch khi chọn threshold và sample size

- **Ngưỡng quá rộng:** lỗi đã ảnh hưởng người dùng nhưng chưa kích hoạt cảnh báo.
- **Ngưỡng quá chặt:** biến động bình thường gây pause liên tục.
- **Chỉ dùng ngưỡng tương đối:** baseline xấu khiến mức suy giảm nghiêm trọng vẫn lọt.
- **Chỉ dùng ngưỡng tuyệt đối:** suy giảm lớn so với baseline nhưng chưa vượt SLO.
- **Không phân biệt điểm phần trăm:** hiểu sai mức tăng/giảm.
- **Cửa sổ quá ngắn:** kết luận từ spike hoặc sample nhỏ.
- **Cửa sổ quá dài:** phát hiện chậm và kéo dài phạm vi ảnh hưởng.
- **Không xét data freshness:** dashboard chưa nhận đủ event mới.
- **Dùng aggregate toàn hệ thống:** lỗi của cohort mới bị traffic cũ che khuất.
- **Không tính cỡ mẫu:** tỷ lệ dao động được xem như tín hiệu thật.
- **Chỉ xem p-value:** bỏ qua mức tác động thực tế và SLO.
- **Peeking liên tục:** tăng false positive khi kiểm tra lặp theo cách không được thiết kế.
- **Dùng synthetic traffic như traffic thật:** làm sai conversion và business metric.
- **Không theo dõi chu kỳ nghiệp vụ:** job hoặc callback trễ chưa được quan sát.
- **Không có trạng thái HOLD:** pipeline buộc phải chọn pass hoặc fail khi dữ liệu chưa đủ.
- **Dùng sample size làm lý do chờ khi có sự cố nghiêm trọng:** kéo dài tác động không cần thiết.

## 25. Checklist trước khi bắt đầu rollout

### Metric và baseline

- [ ] Metric có numerator, denominator, unit và source rõ ràng.
- [ ] Baseline đại diện cho traffic và chu kỳ liên quan.
- [ ] Metric được gắn release/version/cohort.
- [ ] Có phân tầng theo endpoint, region hoặc tenant khi cần.
- [ ] Có primary metric, diagnostic metric và safety guardrail.
- [ ] Định nghĩa metric không thay đổi giữa baseline và rollout.

### Threshold

- [ ] Có ngưỡng tuyệt đối gắn với SLO.
- [ ] Có ngưỡng tương đối so với baseline/control khi phù hợp.
- [ ] Phân biệt relative percentage và percentage-point.
- [ ] Threshold có owner và lý do nghiệp vụ.
- [ ] Severity cao có rule dừng tức thời.
- [ ] Có ngưỡng riêng cho cohort hoặc dependency quan trọng.

### Observation window và sample

- [ ] Cửa sổ bao phủ warm-up và chu kỳ nghiệp vụ cần thiết.
- [ ] Có minimum duration và minimum sample count.
- [ ] Có data freshness/ingestion lag gate.
- [ ] Cỡ mẫu phù hợp với mức thay đổi muốn phát hiện.
- [ ] Percentile cao có đủ quan sát.
- [ ] Có cách xử lý low traffic và cohort nhỏ.
- [ ] Có policy cho repeated monitoring/sequential decision.

### Quyết định và audit

- [ ] Định nghĩa rõ proceed, hold và rollback.
- [ ] Không yêu cầu đủ mẫu trước khi xử lý safety incident nghiêm trọng.
- [ ] Dashboard hiển thị version, cohort, baseline và sample count.
- [ ] Release report lưu threshold và observation window.
- [ ] Quyết định có owner hoặc automation identity.
- [ ] Có kế hoạch điều tra và rollback trước khi mở rộng.

## Kết luận

Chọn threshold, observation window và sample size là một quyết định thống nhất. Threshold phải phản ánh SLO, baseline và mức tác động có ý nghĩa; observation window phải bao phủ đủ thời gian, traffic và chu kỳ nghiệp vụ; sample size phải đủ để đánh giá mức thay đổi mong muốn với độ bất định có thể chấp nhận.

Trong rollout, hãy đo theo version và cohort, kết hợp metric kỹ thuật với business guardrail, theo dõi data freshness và cho phép trạng thái HOLD khi chưa đủ bằng chứng. Với sự cố nghiêm trọng như mất dữ liệu, giao dịch sai hoặc lỗi bảo mật, dừng tác động ngay thay vì chờ đủ mẫu. Khi các điều kiện và quyết định được định nghĩa trước release, nhóm có thể mở rộng có kiểm soát và giải thích rõ vì sao một phiên bản được tiếp tục, giữ lại hoặc rollback.

