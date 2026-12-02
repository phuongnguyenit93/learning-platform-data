# Đặt thời gian quan sát tối thiểu và số mẫu tối thiểu trước khi quyết định

> **Phạm vi bài học:** Cổng kiểm soát (Quality Gates) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn xác định thời gian quan sát và cỡ mẫu tối thiểu trước khi tiếp tục, mở rộng, dừng hoặc rollback một bản phát hành. Nội dung phân biệt yêu cầu của Canary vận hành với thử nghiệm A/B, giải thích cách chọn đơn vị đo, baseline, MDE, mức ý nghĩa và statistical power, đồng thời xử lý seasonality, dữ liệu trễ, guardrail và các trường hợp phải dừng khẩn cấp.

## 1. Vì sao không nên quyết định rollout chỉ từ vài phút dữ liệu?

Khi triển khai v2 cho 5% traffic, dashboard có thể hiển thị error rate thấp trong vài phút đầu. Điều đó chưa chứng minh phiên bản mới an toàn. Có thể traffic quá ít, chưa đi qua giờ cao điểm, chưa xuất hiện loại giao dịch hiếm hoặc chưa đủ người dùng hoàn tất hành trình.

Ngược lại, một vài lỗi đầu tiên cũng chưa chắc phản ánh xu hướng dài hạn. Có thể chúng đến từ dữ liệu test, cache cold-start hoặc một dependency tạm thời. Quyết định dựa trên mẫu quá nhỏ dễ tạo ra hai loại sai lầm:

- **Promote quá sớm:** mở rộng bản phát hành khi chưa đủ bằng chứng, làm tăng blast radius nếu lỗi chỉ xuất hiện ở tải cao, nhóm người dùng đặc thù hoặc tác vụ chạy theo lịch.
- **Rollback quá sớm:** loại bỏ bản phát hành tốt vì một vài quan sát ngẫu nhiên hoặc do sample chưa đại diện.

Quality gate cần quy định trước hai điều kiện khác nhau:

1. **Minimum observation time:** khoảng thời gian tối thiểu để hệ thống đi qua những điều kiện vận hành cần quan sát.
2. **Minimum sample size:** số đơn vị quan sát hợp lệ tối thiểu để kết quả đủ sức hỗ trợ quyết định đã định nghĩa.

Hai điều kiện thường phải đạt đồng thời. Thời gian đủ nhưng mẫu quá ít vẫn chưa đủ bằng chứng. Mẫu đủ nhanh nhưng chưa trải qua chu kỳ tải/nghiệp vụ quan trọng cũng có thể chưa đủ an toàn.

~~~text
              Bắt đầu Canary / experiment
                         |
                         v
               Thu thập telemetry hợp lệ
                         |
              +----------+----------+
              |                     |
              v                     v
       Observation time       Sample size
          đạt chưa?             đạt chưa?
              |                     |
              +----------+----------+
                         |
                Cả hai đều đạt?
                    /       \
                  Chưa       Rồi
                   |          |
                   v          v
              Tiếp tục      Kiểm tra chất lượng
              quan sát      mẫu + guardrail
                                |
                      +---------+---------+
                      |                   |
                    PASS              Vi phạm/
                      |               dữ liệu lỗi
                      v                   |
                 Quyết định               v
                 promote/hold        stop/rollback/
                                    investigate
~~~

**Safety stop luôn có quyền ưu tiên.** Không cần chờ đủ thời gian hoặc đủ mẫu nếu có lỗi bảo mật, giao dịch sai, mất dữ liệu hoặc guardrail nghiêm trọng bị vi phạm.

## 2. Phân biệt thời gian quan sát và số mẫu

### 2.1. Minimum observation time

Thời gian quan sát là khoảng tối thiểu cần để phát hiện các hành vi phụ thuộc thời gian, ví dụ:

- Tải giờ cao điểm và giờ thấp điểm.
- Khác biệt giữa ngày làm việc và cuối tuần.
- Batch job, cron, billing hoặc reconciliation chạy theo lịch.
- Cache warm-up, connection pool warm-up và autoscaling.
- Thời gian hoàn tất một hành trình nghiệp vụ.
- Attribution window của conversion hoặc retention.
- Replication lag, queue backlog và tác vụ downstream.
- Chu kỳ token/session hoặc traffic theo timezone.

Một Canary chạy 15 phút có thể đủ để phát hiện startup failure và lỗi 5xx tức thời, nhưng không đủ để đánh giá job đối soát chạy mỗi đêm hoặc conversion cần 24 giờ mới quan sát được.

### 2.2. Minimum sample size

Cỡ mẫu là số đơn vị quan sát hợp lệ cần thu thập. Đơn vị này phải phù hợp với câu hỏi:

- Request nếu đánh giá latency hoặc tỷ lệ lỗi request.
- User nếu đánh giá conversion theo người dùng.
- Session nếu outcome được định nghĩa theo session.
- Order/transaction nếu đánh giá giao dịch.
- Tenant/cluster nếu treatment được áp dụng theo tenant hoặc cụm.

Không cộng tất cả request thành sample size cho một metric được randomize theo user nếu nhiều request thuộc cùng một user. Các request trong cùng user thường tương quan, nên không độc lập như các đơn vị randomization khác nhau.

### 2.3. Cả hai điều kiện đều có ý nghĩa

| Tình huống | Observation time | Sample size | Kết luận |
| --- | --- | --- | --- |
| 2 giờ, 30 request | Có thể chưa đủ | Quá ít | Tiếp tục thu thập nếu không có safety issue |
| 10 phút, 50.000 request | Có thể chưa bao phủ chu kỳ tải | Có thể đủ cho một số metric | Chưa tự động promote |
| 3 ngày, đủ user và đủ conversion | Có thể đạt | Đạt | Có thể phân tích theo kế hoạch |
| 7 ngày nhưng chỉ 20 conversion | Có thể đạt | Chưa đạt | Inconclusive hoặc cần thiết kế lại |
| 5 phút, lỗi thanh toán nghiêm trọng | Chưa đạt | Chưa đạt | Dừng ngay theo safety policy |

Không chọn một con số chung cho mọi release. Gate phải dựa trên loại thay đổi, mức rủi ro, traffic, chu kỳ nghiệp vụ và hậu quả nếu lỗi lọt production.

## 3. Phân biệt Canary operational gate với A/B experiment gate

Hai loại gate có thể cùng dùng thời gian và sample, nhưng câu hỏi và phương pháp khác nhau.

| Tiêu chí | Canary vận hành | Thử nghiệm A/B |
| --- | --- | --- |
| Câu hỏi chính | Bản phát hành có ổn định và an toàn để tăng traffic không? | Biến thể có tạo ra tác động nhân quả lên outcome không? |
| Đơn vị mẫu | Request, transaction, job, node hoặc workload | User, account, tenant hoặc đơn vị randomization |
| Chỉ số | 5xx, latency, saturation, crash, queue lag, business guardrail | Primary metric, secondary metric, guardrail |
| Thời gian | Đủ tải/chu kỳ vận hành và warm-up | Đủ observation window/attribution window |
| Sample size | Đủ để đánh giá ngưỡng reliability/error/latency | Tính theo baseline, MDE, alpha, power và allocation |
| Quyết định | Promote, hold, rollback, investigate | Promote, iterate, stop, inconclusive |
| Safety stop | Bắt buộc và có thể xảy ra ngay | Bắt buộc; không cần chờ ý nghĩa thống kê |

Canary thường không cần chứng minh một thay đổi sản phẩm tạo ra lift thống kê như A/B test. Nó cần bằng chứng rằng phiên bản mới không làm suy giảm độ tin cậy vượt ngưỡng chấp nhận. A/B test cần thiết kế thống kê để so sánh treatment với control và tránh nhầm tương quan với tác động.

Có thể dùng cả hai: Canary kiểm tra an toàn của artifact trước, sau đó A/B test đánh giá hành vi sản phẩm. Không thay một gate bằng gate còn lại.

## 4. Xác định mục tiêu trước khi tính mẫu

Trước khi chọn thời gian và sample size, ghi rõ:

1. **Quyết định cần hỗ trợ:** tăng traffic, bật feature flag, promote biến thể hay rollback.
2. **Primary metric:** chỉ số chính quyết định thành công.
3. **Guardrail:** chỉ số không được vượt ngưỡng xấu.
4. **Đơn vị quan sát/randomization:** request, user, order, tenant hay job.
5. **Baseline:** mức metric hiện tại trước release.
6. **MDE hoặc ngưỡng vận hành:** thay đổi nhỏ nhất có ý nghĩa cần phát hiện hoặc ngưỡng cần bảo vệ.
7. **Observation window:** thời gian đo outcome.
8. **Stopping rule:** điều kiện dừng đã định trước.
9. **Phân bổ traffic:** control/treatment hoặc stable/canary.
10. **Data quality checks:** SRM, missing event, duplicate, late data và instrumentation.

Nếu không xác định được metric hoặc đơn vị mẫu, không thể chọn cỡ mẫu có ý nghĩa. Một con số như “1000 request” không nói lên nhiều điều nếu chưa biết mục tiêu là phát hiện error rate 1%, conversion lift 10% hay latency regression ở p99.

## 5. Chọn baseline và MDE

### 5.1. Baseline

Baseline là mức metric tham chiếu trước thay đổi. Ví dụ:

- Checkout success rate: 92%.
- Payment error rate: 0,4%.
- HTTP 5xx rate: 0,2%.
- p95 latency: 350 ms.
- Job completion within SLA: 99,5%.

Baseline nên lấy từ khoảng thời gian đủ đại diện và cùng điều kiện so sánh. Cần kiểm tra traffic mix, region, weekday, campaign và thay đổi upstream. Baseline của staging không thay thế baseline production nếu tải và dữ liệu khác nhau đáng kể.

### 5.2. Minimum Detectable Effect

MDE là mức khác biệt nhỏ nhất mà thiết kế muốn có khả năng phát hiện. MDE phải có ý nghĩa thực tế, không chỉ chọn để làm cỡ mẫu nhỏ.

Ví dụ baseline conversion 10%:

- MDE tuyệt đối 1 điểm phần trăm: từ 10% lên 11%.
- MDE tương đối 10%: cũng từ 10% lên 11%.
- MDE tuyệt đối 0,5 điểm phần trăm: từ 10% lên 10,5%, tương ứng lift tương đối 5%.

MDE nhỏ hơn thường cần nhiều mẫu hơn. Nếu một cải thiện nhỏ không đủ bù chi phí hoặc rủi ro triển khai, không cần thiết kế để phát hiện một thay đổi nhỏ đến mức không có ý nghĩa nghiệp vụ.

### 5.3. Ngưỡng vận hành khác MDE

Trong Canary, có thể đặt ngưỡng như:

- Error rate không vượt baseline quá 0,3 điểm phần trăm.
- p95 latency không tăng quá 10%.
- Payment failure không tăng vượt mức tuyệt đối được phê duyệt.
- Queue lag không vượt 2 phút.

Đây là guardrail/threshold, không nhất thiết là MDE thống kê của A/B test. Phải ghi rõ metric là tỷ lệ tuyệt đối, chênh lệch điểm phần trăm hay thay đổi tương đối.

## 6. Tính cỡ mẫu cho A/B test

Với metric tỷ lệ như conversion, cỡ mẫu phụ thuộc vào baseline \(p_1\), mức cần phát hiện \(p_2\), alpha và power.

Một công thức xấp xỉ cho hai nhóm có kích thước bằng nhau, kiểm định hai phía, là:

\[
n \approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+
z_{1-\beta}\sqrt{p_1(1-p_1)+p_2(1-p_2)}
\right]^2
}{
(p_2-p_1)^2
}
\]

Trong đó:

- \(n\): số đơn vị mẫu cần cho mỗi nhóm.
- \(p_1\): baseline rate.
- \(p_2\): rate mục tiêu theo MDE.
- \(\bar p=(p_1+p_2)/2\).
- \(\alpha\): xác suất false positive chấp nhận.
- \(1-\beta\): statistical power.
- \(z\): quantile của phân phối chuẩn tương ứng.

Công thức này là xấp xỉ cho hai tỷ lệ độc lập. Khi dùng allocation không đều, cluster randomization, repeated measures hoặc metric liên tục, cần dùng phương pháp/công cụ phù hợp với thiết kế.

### 6.1. Ví dụ minh họa

Giả sử:

- Baseline checkout conversion: 10%.
- MDE: tăng lên 11%.
- Alpha hai phía: 5%.
- Power: 80%.
- Allocation: 50/50.
- Randomization unit: user độc lập.

Cỡ mẫu xấp xỉ khoảng **14.700 user mỗi nhóm** (tổng khoảng 29.400 user). Đây chỉ là ví dụ tính gần đúng; thiết kế thật cần tính bằng công cụ thống kê đã được tổ chức chấp nhận, xác nhận giả định và cộng thêm phần dự phòng cho dữ liệu không hợp lệ.

Nếu treatment chỉ nhận 10% traffic trong khi control nhận 90%, số user cần ở hai nhóm không còn cân bằng; thời gian để treatment đạt mẫu có thể dài hơn đáng kể.

### 6.2. Alpha và power

- Alpha 5% thường được dùng làm mức false positive tham chiếu cho một kiểm định, nhưng không phải quy tắc bắt buộc cho mọi bài toán.
- Power 80% hoặc 90% là xác suất phát hiện hiệu ứng ở mức MDE nếu hiệu ứng đó thực sự tồn tại theo giả định.
- Power thấp làm tăng nguy cơ bỏ sót hiệu ứng thật.
- Nhiều metric/segment cùng kiểm định làm tăng rủi ro false positive nếu không điều chỉnh.

Không chọn alpha, power hoặc MDE sau khi đã xem kết quả chỉ để đạt p-value mong muốn.

### 6.3. Metric liên tục

Với latency, thời gian xử lý hoặc giá trị đơn hàng, cỡ mẫu còn phụ thuộc độ biến thiên \(\sigma\) của metric. Một công thức xấp xỉ hai nhóm bằng nhau là:

\[
n \approx
\frac{2(z_{1-\alpha/2}+z_{1-\beta})^2\sigma^2}{\Delta^2}
\]

Trong đó \(\Delta\) là khác biệt nhỏ nhất cần phát hiện. Latency thường có phân phối lệch và đuôi dài; cần cân nhắc log transform, bootstrap, quantile method hoặc phương pháp robust phù hợp. Không mặc định công thức mean difference trực tiếp áp dụng cho p99.

## 7. Cỡ mẫu cho Canary và reliability gate

Canary thường cần đánh giá tỷ lệ lỗi hoặc mức suy giảm vận hành. Cỡ mẫu nên được gắn với ngưỡng rủi ro cần phát hiện.

### 7.1. Ví dụ không thấy lỗi không có nghĩa không có rủi ro

Nếu quan sát \(n\) request độc lập và không thấy lỗi, quy tắc gần đúng “rule of three” cho giới hạn trên 95% của error probability là:

\[
p_{upper} \approx \frac{3}{n}
\]

Ví dụ:

- 100 request không lỗi: giới hạn trên gần 3%.
- 1.000 request không lỗi: giới hạn trên gần 0,3%.
- 3.000 request không lỗi: giới hạn trên gần 0,1%.
- 30.000 request không lỗi: giới hạn trên gần 0,01%.

Đây là xấp xỉ cho trường hợp zero observed events và các quan sát độc lập, không thay thế phân tích đầy đủ. Nó cho thấy vì sao 50 request thành công không đủ để khẳng định error rate thấp hơn 0,1%.

Nếu lỗi có mức độ nghiêm trọng cao, không đợi đến khi đủ hàng chục nghìn request mới phản ứng. Dùng safety signal và kiểm soát blast radius.

### 7.2. Sample theo loại request

Tổng request có thể che lấp lỗi ở một luồng hiếm. Ví dụ 100.000 request health/profile không giúp đánh giá 20 giao dịch refund nếu release thay đổi refund flow.

Chia sample theo operation/risk:

- Checkout create.
- Payment authorize/capture/refund.
- Inventory reserve/release.
- Login/token refresh.
- Read/write database.
- Background job và replay.

Mỗi luồng quan trọng cần có synthetic test hoặc sample đủ đại diện. Không coi số request tổng là bằng chứng cho mọi endpoint.

### 7.3. Error budget và SLO

Nếu service có SLO error budget, Canary gate có thể so sánh error ratio hoặc burn rate của version mới với stable và giới hạn release. Cần xác định cửa sổ thời gian, traffic tối thiểu và cách xử lý low-volume service.

Một tỷ lệ 5xx bằng 0 trên 10 request không có cùng độ tin cậy với 0 trên 100.000 request. Dashboard phải hiển thị cả numerator, denominator và confidence/uncertainty khi phù hợp.

## 8. Xác định minimum observation window

Observation window không nên chỉ là một số phút mặc định. Hãy xây dựng từ chu kỳ cần quan sát.

| Hiện tượng cần quan sát | Window cần cân nhắc |
| --- | --- |
| Startup/readiness/crash | Từ lúc Pod start đến khi warm-up ổn định |
| HTTP error/latency | Qua đủ request và các loại route quan trọng |
| Peak traffic | Bao phủ giờ cao điểm hoặc peak cycle |
| Ngày trong tuần | Ít nhất một chu kỳ ngày làm việc/cuối tuần phù hợp |
| Billing/reconciliation | Bao phủ thời điểm job chạy và hoàn tất |
| Conversion | Exposure cộng attribution window |
| Queue processing | Đủ thời gian xử lý backlog/visibility timeout/retry |
| Replication | Đủ thời gian quan sát lag và consistency |
| Token/session | Theo dõi đủ các luồng refresh/expiry quan trọng |
| Autoscaling | Bao phủ scale-up/scale-down và stabilization |

Không phải release nào cũng cần chờ một tuần. Một thay đổi chỉ ảnh hưởng startup của service stateless có thể cần window ngắn hơn thay đổi payment/billing theo lịch. Lý do chọn window phải được ghi trong release plan.

### 8.1. Seasonality và weekday/weekend

Traffic và hành vi có thể khác giữa thứ Hai và Chủ nhật, ngày lễ và ngày thường, đầu tháng và cuối tháng. Nếu metric phụ thuộc chu kỳ đó, window phải bao phủ chu kỳ có ý nghĩa hoặc thiết kế so sánh có kiểm soát.

Nếu chỉ có một ngày quan sát, không khẳng định kết quả đại diện cho cả tuần. Có thể tiếp tục Canary với traffic giới hạn trong thời gian dài hơn hoặc bổ sung synthetic/load test cho chu kỳ hiếm.

### 8.2. Warm-up và cold-start

Ngay sau deploy, v2 có thể có:

- Cache chưa warm.
- JIT/runtime compilation.
- Connection pool chưa đạt mức ổn định.
- Autoscaler chưa điều chỉnh xong.
- Model/config tải lần đầu.
- DNS/TLS connection setup.

Cần tách warm-up window khỏi steady-state observation. Không loại bỏ mọi lỗi đầu tiên như “cold start” nếu người dùng thật vẫn chịu tác động; cần quyết định trước liệu warm-up là một phần chất lượng release hay chỉ là giai đoạn đo riêng.

### 8.3. Late-arriving data

Với conversion, payment reconciliation hoặc event pipeline, outcome có thể đến muộn. Observation window phải tính cả:

- Thời gian người dùng tạo outcome.
- Attribution window.
- Event ingestion delay.
- Queue processing delay.
- Watermark/ETL completion.
- Quy tắc deduplicate.

Không khóa kết quả khi dữ liệu cần thiết còn đang đến. Ghi riêng thời điểm exposure end và data lock.

## 9. Chọn đơn vị mẫu và tránh đếm trùng

### 9.1. Đơn vị randomization phải khớp đơn vị phân tích

Nếu A/B test randomize theo user, phân tích primary nên giữ user theo assignment. Một user có thể tạo nhiều session và nhiều request; không đếm từng request như user độc lập.

Nếu randomize theo tenant, tenant mới là đơn vị độc lập chính. Nhiều user trong một tenant có thể có hành vi tương quan.

### 9.2. Clustered observations

Khi các quan sát trong cùng cluster tương quan, cỡ mẫu danh nghĩa có thể đánh giá quá cao lượng thông tin. Có thể cần design effect:

\[
DE = 1 + (m-1)\rho
\]

Trong đó:

- \(m\): số quan sát trung bình mỗi cluster.
- \(\rho\): intraclass correlation (ICC).
- Cỡ mẫu hiệu dụng gần đúng bằng \(n_{raw}/DE\).

Ví dụ nhiều request/user hoặc nhiều user/tenant có tương quan thì không thể coi mọi request là độc lập. Cần dùng cluster-robust analysis, randomization unit phù hợp hoặc thiết kế theo cluster.

### 9.3. Assignment và exposure

- **Assignment:** đơn vị được gán vào nhánh.
- **Exposure:** đơn vị thực sự nhận/nhìn thấy hành vi thử nghiệm.
- **Outcome:** kết quả sau exposure.

Không tính user chưa exposure vào mẫu treatment theo cách làm sai denominator. Phải tuân thủ analysis plan đã định trước, thường giữ phân tích intention-to-treat làm primary và dùng exposure analysis như diagnostic khi phù hợp.

### 9.4. Duplicate và missing

Deduplicate theo business/event ID, kiểm tra assignment join, loại dữ liệu test và ghi rõ exclusion. Nếu exposure event thiếu ở một version, sample size nhìn thấy có thể sai và so sánh không đáng tin.

## 10. Allocation và tốc độ đạt mẫu

Thời gian đạt sample size phụ thuộc traffic đủ điều kiện và tỷ lệ phân bổ.

Ví dụ:

- 100.000 eligible users/ngày.
- Canary/treatment nhận 5%.
- Khoảng 5.000 user/ngày vào treatment trước khi tính exclusions.
- Nếu cần 14.700 treatment users, tối thiểu khoảng 3 ngày trong điều kiện traffic ổn định.

Thời gian thực tế dài hơn nếu có user không đủ điều kiện, thiếu exposure, event trễ hoặc phân bổ không đều. Cần tính theo unique eligible units chứ không lấy tổng request/ngày.

### 10.1. Traffic thấp

Nếu service chỉ có vài trăm giao dịch/ngày, sample size lớn có thể mất nhiều tuần. Các lựa chọn:

- Giữ Canary nhỏ trong thời gian dài hơn.
- Dùng synthetic test cho lỗi kỹ thuật có thể mô phỏng.
- Dùng shadow traffic cho kiểm tra read-only/không side effect.
- Chọn metric vận hành nhạy hơn nhưng vẫn có ý nghĩa.
- Mở rộng cohort có kiểm soát nếu blast radius chấp nhận được.
- Dùng thiết kế thống kê phù hợp với low-volume/rare events.

Không giảm sample target tùy tiện chỉ để hoàn tất release nhanh. Nếu không đủ dữ liệu, kết luận đúng có thể là “chưa đủ bằng chứng”.

### 10.2. Phân bổ không đều

Nếu Canary 5% và stable 95%, sample Canary tích lũy chậm. Tăng traffic có thể giúp đạt mẫu nhanh hơn nhưng cũng tăng blast radius. Traffic ramp phải dựa trên guardrail và risk tolerance, không chỉ tốc độ thu mẫu.

## 11. Stopping rule và kiểm soát việc xem kết quả liên tục

### 11.1. Fixed-horizon

Với fixed-horizon, nhóm xác định trước sample size và/hoặc thời điểm kết thúc. Phân tích chính được thực hiện khi đạt kế hoạch. Không dừng ngay khi p-value vừa vượt ngưỡng mong muốn sau mỗi lần xem dashboard.

Việc peeking liên tục với kiểm định fixed-horizon có thể làm tăng false positive. Nếu cần xem liên tục để ra quyết định, dùng thiết kế sequential hoặc alpha-spending đã được xác định trước.

### 11.2. Sequential testing

Sequential design cho phép kiểm tra dữ liệu theo các mốc hoặc liên tục với quy tắc điều chỉnh phù hợp. Cần:

- Chọn phương pháp trước khi chạy.
- Xác định lịch look/alpha spending hoặc boundary.
- Đặt minimum exposure/time.
- Ghi điều kiện stop for efficacy, futility và safety.
- Dùng đúng phương pháp phân tích đã đăng ký.

Không gọi một dashboard p-value cập nhật mỗi phút là sequential testing nếu không có phương pháp điều chỉnh.

### 11.3. Safety stop

Safety stop có thể xảy ra bất cứ lúc nào:

- Payment capture/refund sai.
- Data corruption hoặc mất dữ liệu.
- Security/authorization regression.
- 5xx hoặc latency vượt ngưỡng nghiêm trọng.
- Queue backlog gây mất SLA.
- Dependency bị quá tải.
- Business invariant bị vi phạm.

Safety stop là quyết định bảo vệ hệ thống, không phải kết luận thống kê treatment thua. Ghi rõ lý do, thời điểm, phạm vi và dữ liệu đã thu được.

### 11.4. Futility stop

Có thể dừng vì xác suất đạt mục tiêu quá thấp hoặc chi phí thu mẫu không còn hợp lý, nhưng phải có tiêu chí đã định trước. Không dùng futility stop tùy tiện sau khi nhìn thấy xu hướng bất lợi.

## 12. SRM và chất lượng mẫu trước khi quyết định

Sample Ratio Mismatch (SRM) xảy ra khi tỷ lệ assignment quan sát được khác đáng kể tỷ lệ phân bổ dự kiến. Ví dụ cấu hình 50/50 nhưng dữ liệu chỉ có 60/40.

Nguyên nhân có thể gồm:

- Randomization/eligibility bug.
- Assignment event bị mất.
- Exposure chỉ ghi nhận ở một nhánh.
- Filtering khác nhau giữa variants.
- Client/app version khác nhau.
- Identity merge hoặc cookie reset.
- Traffic routing không theo allocation.
- Bot/test traffic không được lọc nhất quán.

Trước khi quyết định:

- So sánh assignment count theo unit.
- Kiểm tra SRM theo phân tầng đã định trước.
- Đối chiếu exposure coverage.
- Kiểm tra missing/duplicate và event lag.
- Xác nhận denominator và attribution window.
- Kiểm tra traffic mix giữa control/treatment.
- Điều tra mọi mismatch chưa giải thích.

Nếu SRM nghiêm trọng chưa được giải thích, kết quả A/B không nên được diễn giải như một so sánh nhân quả bình thường.

## 13. Guardrail và release gate theo nhiều metric

Không chỉ primary metric cần đủ mẫu. Guardrail cũng phải có dữ liệu đủ để phát hiện mức rủi ro mà tổ chức quan tâm.

Ví dụ checkout:

| Metric | Loại | Điều kiện |
| --- | --- | --- |
| Checkout success rate | Primary/business | Cải thiện hoặc không suy giảm quá margin đã định |
| Payment error rate | Critical guardrail | Không vượt threshold an toàn |
| p95 latency | Operational guardrail | Không tăng quá ngưỡng |
| 5xx ratio | Operational guardrail | Không vượt baseline + tolerance |
| Queue lag | Operational guardrail | Trong SLA |
| Duplicate capture | Safety invariant | Bằng 0; bất kỳ trường hợp xác nhận nào cũng cần xử lý |
| CPU/memory saturation | Capacity guardrail | Không có nguy cơ cạn tài nguyên |

Không phải mọi metric đều cần cùng cỡ mẫu. Rare event như duplicate capture cần business invariant và đối soát, không chỉ chờ một tỷ lệ thống kê. p95 cần đủ request và histogram ổn định; conversion cần đủ user và attribution window.

### 13.1. Multiple comparisons

Nếu theo dõi 20 metric và chỉ chọn metric có kết quả đẹp, xác suất tìm thấy một khác biệt ngẫu nhiên tăng. Xác định primary metric trước; phân biệt secondary/exploratory; điều chỉnh multiple testing khi mục tiêu suy luận yêu cầu.

### 13.2. Guardrail không được “bù trừ”

Một conversion lift không bù cho payment error vượt ngưỡng an toàn. Nếu critical guardrail bị vi phạm, không promote chỉ vì primary metric tốt.

## 14. Cấu hình quality gate cho Canary

Ví dụ YAML minh họa một gate cho checkout:

~~~yaml
qualityGate:
  service: checkout
  environment: production
  release: rel-2026-11-30-04
  canary:
    initialTrafficPercent: 5
    minimumObservation:
      duration: 30m
      coverPeakWindow: true
    minimumSamples:
      unit: request
      total: 3000
      perCriticalRoute:
        - route: /checkout
          minimum: 1000
        - route: /payment/capture
          minimum: 500
  metrics:
    errorRate:
      maxAbsolute: 0.005
      compareWithStable: true
    p95Latency:
      maxRegressionPercent: 10
    paymentDuplicate:
      maxCount: 0
  decisions:
    promoteRequires:
      - observationTimePassed
      - sampleRequirementsPassed
      - dataQualityPassed
      - guardrailsPassed
    safetyStopOverridesAll: true
~~~

Đây là schema minh họa do bài học định nghĩa, không phải cấu hình chuẩn của Kubernetes hoặc Argo Rollouts. Các số 30 phút, 3.000 request và threshold phải được thay bằng yêu cầu thực tế dựa trên baseline, risk class và traffic.

### 14.1. Cách diễn giải

- \`minimumObservation.duration\`: thời gian tối thiểu; chưa đủ thì chưa promote.
- \`coverPeakWindow\`: yêu cầu đi qua peak window đã chọn.
- \`minimumSamples.total\`: tổng mẫu hợp lệ.
- \`perCriticalRoute\`: tránh tổng request che endpoint quan trọng ít traffic.
- \`compareWithStable\`: so sánh Canary với stable cùng thời điểm.
- \`safetyStopOverridesAll\`: safety condition có thể dừng ngay.

Không dùng một threshold 0,5% cho mọi service. Nếu baseline vốn là 0,8%, threshold tuyệt đối này có thể luôn fail; nếu baseline 0,01%, nó có thể quá lỏng. Cần định nghĩa threshold tuyệt đối và regression tương đối/điểm phần trăm rõ ràng.

## 15. Tự động hóa gate và quan sát theo version

Một controller/pipeline có thể đánh giá gate định kỳ:

~~~text
for each rollout step:
    collect canary and stable telemetry

    if critical_safety_violation:
        abort rollout immediately
        route traffic to stable
        record incident
        stop

    if observation_window_not_complete:
        hold current traffic weight
        continue observation

    if sample_size_not_complete:
        hold current traffic weight
        continue collecting

    if data_quality_failed:
        hold and investigate
        do not promote

    if operational_guardrails_failed:
        abort or rollback according to policy

    if all_gates_pass:
        promote to next traffic step
~~~

Metric phải phân biệt release/version và route/region. So sánh Canary với stable cần cửa sổ thời gian tương đương và traffic mix đủ tương đồng. Nếu stable không nhận traffic cùng thời điểm hoặc chỉ có vài mẫu, kết luận chênh lệch có thể không đáng tin.

### 15.1. Tính toán sample từ metric đúng

Với request-level error rate:

- Numerator: số request lỗi.
- Denominator: tổng request hợp lệ.
- Unit: request, nếu các request được xem là đơn vị phù hợp cho mục tiêu vận hành.
- Window: khoảng quan sát cố định.
- Grouping: version, region, route và status class.

Với A/B conversion:

- Numerator: số user đạt outcome.
- Denominator: số user được phân nhóm theo analysis plan.
- Unit: user/tenant theo randomization.
- Window: attribution window sau exposure.
- Grouping: variant và segment đã định trước.

Không dùng cùng một query/count cho hai loại câu hỏi.

### 15.2. Hold không có nghĩa hệ thống đứng yên

Khi gate chưa đạt, pipeline có thể giữ traffic ở mức hiện tại, không tăng thêm. Canary vẫn tiếp tục phục vụ giới hạn để thu thập dữ liệu. Nếu có nguy cơ an toàn, chuyển sang abort/rollback thay vì tiếp tục hold.

### 15.3. Truy vấn PromQL để kiểm tra sample và error ratio

Ví dụ đếm request hợp lệ trong cửa sổ 30 phút theo version và route:

~~~promql
sum by (service_version, route) (
  increase(http_server_requests_total{
    service="checkout",
    environment="production"
  }[30m])
)
~~~

Ví dụ tính error ratio theo version và route:

~~~promql
sum by (service_version, route) (
  rate(http_server_requests_total{
    service="checkout",
    environment="production",
    status_class=~"5xx"
  }[5m])
)
/
sum by (service_version, route) (
  rate(http_server_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
~~~

Tên metric và label là ví dụ; cần thay bằng schema thực tế của Prometheus/exporter. Query đếm request chỉ phù hợp cho operational gate có đơn vị request. Không dùng nó làm số user cho A/B test. Với route không có traffic, mẫu số có thể bằng 0; gate phải xử lý trạng thái no-data riêng, không diễn giải thành error ratio bằng 0. Dùng numerator, denominator, version và route cùng cửa sổ thời gian để người review thấy rõ sample đang đạt hay chưa.

## 16. Áp dụng gate cho Rolling Update, Blue-Green và Recreate

### 16.1. Rolling Update

Trong Rolling Update, v1/v2 cùng phục vụ trong thời gian thay Pod. Cần:

- Theo dõi sample theo version, không chỉ tổng Deployment.
- Không đánh giá v2 khi số Pod mới chưa đủ hoặc chưa warm.
- Đặt minimum observation sau khi v2 bắt đầu nhận traffic ổn định.
- Theo dõi request lỗi theo route và dependency.
- Chỉ tiếp tục rollout khi gate cho wave hiện tại đạt.

Nếu rollout thay từng Pod rất nhanh, có thể không đủ thời gian quan sát từng bước. Cấu hình rollout pause hoặc controller có analysis gate nếu nền tảng hỗ trợ.

### 16.2. Blue-Green

Sau khi chuyển route sang Green, giữ Blue trong thời gian rollback. Minimum observation bắt đầu từ thời điểm Green nhận traffic thực tế, không phải lúc image được deploy.

Cần đủ mẫu ở Green và bao phủ các luồng quan trọng trước khi xóa Blue. Nếu Green chưa đạt sample/time, giữ traffic ở mức kiểm soát hoặc quay về Blue theo policy.

### 16.3. Recreate

Recreate dừng v1 trước khi v2 phục vụ, nên không có stable version đồng thời để so sánh trực tiếp. Gate cần dựa vào:

- Smoke/synthetic test trước khi mở traffic.
- Readiness và dependency check.
- Minimum observation sau khi v2 nhận traffic.
- Error/latency/business guardrail so với baseline lịch sử.
- Rollback/forward recovery plan.

Với Recreate, không nên chờ đủ mẫu mới xử lý lỗi nghiêm trọng. Mở traffic có kiểm soát và dừng ngay khi safety gate fail.

## 17. Runbook quyết định tiếp tục, giữ hoặc rollback

### Trước rollout

- Xác định release risk class và blast radius.
- Chọn primary metric, guardrail và owner.
- Chọn đơn vị mẫu và nguồn dữ liệu.
- Tính sample size hoặc ngưỡng reliability cần phát hiện.
- Xác định minimum observation window và lý do.
- Ghi stopping rule, safety threshold và sequential/fixed-horizon method.
- Xác định route, region, peak window và cohort.
- Xác minh telemetry, version labels, denominator và data quality.
- Chuẩn bị stable baseline và rollback path.

### Trong quan sát

1. Bắt đầu tính window từ lúc candidate thực sự nhận traffic.
2. Thu thập numerator/denominator theo version/route/region.
3. Theo dõi sample hợp lệ và missing/duplicate.
4. Kiểm tra SRM nếu là experiment.
5. Theo dõi guardrail liên tục.
6. Giữ traffic weight khi chưa đủ time hoặc sample.
7. Dừng ngay nếu safety condition bị vi phạm.
8. Ghi timestamp và release/config revision ở mỗi bước.

### Khi gate chưa đạt

- Nếu chỉ thiếu sample/time và không có safety issue: giữ traffic hiện tại, tiếp tục thu thập.
- Nếu dữ liệu không hợp lệ: hold, sửa instrumentation và đánh giá lại window/data lock.
- Nếu metric có uncertainty lớn: ghi inconclusive, không tuyên bố winner.
- Nếu traffic thấp không thể đạt sample hợp lý: thiết kế lại gate hoặc bổ sung kiểm thử; không tự hạ target.
- Nếu guardrail nghiêm trọng fail: abort/rollback theo runbook.

### Khi gate đạt

- Xác nhận sample, window và data quality đều đạt.
- Xem xét primary metric cùng guardrail.
- Ghi decision và người phê duyệt.
- Tăng traffic theo nấc tiếp theo, không nhảy thẳng 100% nếu risk yêu cầu.
- Bắt đầu observation window mới nếu bước traffic mới làm thay đổi điều kiện tải.
- Giữ rollback window và tiếp tục quan sát sau promote.

## 18. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ đặt thời gian mà không đặt sample | Window đủ nhưng dữ liệu quá ít | Dùng hai gate độc lập |
| Chỉ đặt sample mà không đặt thời gian | Không thấy peak, batch hoặc seasonality | Xác định observation window theo chu kỳ |
| Đếm request thay user trong A/B | Phóng đại sample và làm sai uncertainty | Dùng randomization unit làm đơn vị phân tích |
| Dùng tổng request che route hiếm | Luồng payment/refund không đủ mẫu | Gate theo critical route/operation |
| Dừng fixed-horizon khi p-value vừa đẹp | Tăng false positive do peeking | Dùng stopping rule đã đăng ký |
| Giảm MDE sau khi xem kết quả | Thay đổi thiết kế theo dữ liệu | Chốt MDE trước experiment |
| Coi 0 lỗi trên 20 request là an toàn | Confidence còn rất thấp | Đặt sample theo ngưỡng rủi ro |
| Chờ đủ mẫu dù có giao dịch sai | Blast radius tiếp tục tăng | Safety stop ưu tiên |
| Không chờ late event | Conversion/payment outcome bị thiếu | Watermark và data lock |
| Không kiểm tra SRM | Assignment/measurement bias | Kiểm tra sample ratio và exposure |
| So Canary với baseline khác thời điểm | Confounding bởi traffic/seasonality | So stable đồng thời và phân tầng phù hợp |
| Gộp nhiều metric rồi chọn metric tốt | False positive và cherry-picking | Primary/secondary/exploratory rõ |
| Promote 100% ngay khi gate vừa đạt | Bỏ qua rủi ro ở traffic lớn | Ramp theo nấc và quan sát lại |
| Không lưu lý do chọn window/sample | Khó audit và tái lập | Ghi assumptions, formula, owner và version |

## 19. Bài thực hành: thiết kế quality gate cho Canary checkout

### Mục tiêu

- Phân biệt observation window và sample size.
- Chọn đúng đơn vị mẫu cho operational metric và A/B metric.
- Xác định baseline, MDE, alpha và power.
- Đặt gate theo critical route và guardrail.
- Mô phỏng thiếu mẫu, late event, SRM và safety stop.
- Quyết định promote, hold hoặc rollback dựa trên bằng chứng.

### Điều kiện lab

- Kubernetes cluster hoặc rollout simulator.
- Checkout v1 stable và v2 candidate.
- Metric theo version/region/route.
- Dashboard request rate, error ratio, p95 latency và business outcomes.
- Experiment fixture control/treatment nếu thực hành A/B.
- Bộ dữ liệu có duplicate/missing/late event.
- Không thay đổi threshold trên production trong lab.

### Thực hành A — Xác định gate

1. Lấy baseline checkout success và payment error từ dữ liệu giả lập.
2. Chọn critical route: /checkout và /payment/capture.
3. Chọn observation window bao phủ warm-up và peak window.
4. Chọn minimum request cho từng route theo mục tiêu error rate.
5. Ghi guardrail và safety stop.
6. Tạo quality gate config có owner và release ID.

### Thực hành B — Mô phỏng thiếu thời gian và thiếu mẫu

1. Chạy Canary 5% trong 10 phút nhưng chỉ có 100 request.
2. Xác nhận gate giữ traffic và chưa promote.
3. Tiếp tục đến đủ sample nhưng chưa qua peak window.
4. Xác nhận vẫn chưa promote nếu peak window là điều kiện bắt buộc.
5. Hoàn tất window và sample, kiểm tra data quality.
6. Chỉ khi tất cả gate PASS mới tăng traffic.

### Thực hành C — Tính mẫu cho A/B

1. Chọn baseline conversion 10%.
2. Chọn MDE tuyệt đối 1 điểm phần trăm.
3. Chọn alpha và power theo policy lab.
4. Dùng công cụ thống kê tính sample mỗi arm.
5. Tính thời gian đạt mẫu theo traffic eligible và allocation.
6. Thay allocation từ 50/50 sang 90/10 và quan sát thời gian treatment đạt mẫu.
7. Ghi rõ user là randomization unit; không dùng request count thay thế.

### Thực hành D — Safety stop và data quality

1. Mô phỏng duplicate payment capture.
2. Xác nhận safety stop kích hoạt ngay dù sample/time chưa đạt.
3. Mô phỏng missing exposure ở treatment.
4. Kiểm tra data quality gate hold kết quả.
5. Mô phỏng SRM 60/40 khi allocation là 50/50.
6. Điều tra nguyên nhân trước khi phân tích outcome.

### Thực hành E — Quyết định và audit

1. Thu đủ sample và observation window.
2. Xem primary metric, guardrail và uncertainty.
3. Chọn promote/hold/rollback/inconclusive.
4. Ghi timestamp, sample count, denominator, query và release ID.
5. Nếu promote, tăng traffic một nấc và bắt đầu quan sát ở điều kiện mới.
6. Nếu rollback, lưu lý do và kiểm tra metric phục hồi theo version.

### Nhật ký lab

| Mốc | Observation time | Sample | Data quality | Guardrail | Quyết định |
| --- | --- | --- | --- | --- | --- |
| Start | 0 | 0 | Chưa có | Chưa đủ dữ liệu | Start 5% |
| Early | 10 phút | 100 | PASS | PASS | Hold |
| Sample met | 20 phút | Đạt target | PASS | PASS | Hold nếu chưa qua peak |
| Window met | 30 phút | Đạt target | PASS | PASS | Review |
| Safety event | Bất kỳ | Bất kỳ | Có thể PASS | Fail nghiêm trọng | Abort |
| Final | Đủ window | Đủ mẫu | PASS | PASS | Promote/hold theo plan |

Các con số trong bảng chỉ minh họa. Trong lab thực tế, ghi mẫu hợp lệ theo từng route/arm, timestamp, traffic weight, release version và lý do quyết định.

## 20. Tự kiểm tra kiến thức

1. Vì sao minimum observation time và minimum sample size là hai điều kiện khác nhau?
2. Canary vận hành và A/B test trả lời hai câu hỏi khác nhau như thế nào?
3. MDE là gì và vì sao cần chọn trước khi chạy thử nghiệm?
4. Baseline conversion 10%, MDE tăng lên 11% có nghĩa là tăng bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối?
5. Vì sao 0 lỗi trên 100 request chưa chứng minh error rate dưới 0,1%?
6. Nếu randomize theo user, vì sao không thể coi mọi request của user là sample độc lập?
7. Khi nào observation window cần bao phủ cuối tuần hoặc batch job?
8. Vì sao fixed-horizon experiment không nên dừng ngay khi p-value vừa đạt ngưỡng?
9. SRM là gì và vì sao cần điều tra trước khi kết luận?
10. Nếu payment duplicate xuất hiện sau 5 phút, có cần chờ đủ sample/time mới rollback không?
11. Vì sao Canary 5% vẫn có thể ảnh hưởng dữ liệu dùng chung?
12. Khi nào kết luận phù hợp là inconclusive thay vì promote hoặc rollback?

**Gợi ý đối chiếu:** (1) một đo chu kỳ thời gian, một đo lượng thông tin quan sát; (2) Canary kiểm tra an toàn vận hành, A/B đánh giá tác động giữa biến thể; (3) mức hiệu ứng nhỏ nhất có ý nghĩa muốn phát hiện; (4) tăng 1 điểm phần trăm, tương đương lift tương đối 10%; (5) giới hạn trên gần đúng 3% theo rule of three; (6) các request cùng user tương quan và randomization unit là user; (7) khi outcome/traffic/job có chu kỳ theo lịch; (8) peeking tùy ý làm tăng false positive; (9) tỷ lệ assignment quan sát lệch allocation, có thể chỉ ra lỗi phân nhóm/đo lường; (10) không, safety stop ưu tiên; (11) request nhỏ vẫn có thể ghi database/event dùng chung; (12) khi sample/time/data quality chưa đủ hoặc uncertainty quá lớn để hỗ trợ quyết định.

---

**Nguyên tắc vận hành:** quyết định rollout cần đồng thời có thời gian quan sát phù hợp, đủ mẫu đúng đơn vị, dữ liệu hợp lệ và guardrail đạt. Chốt baseline, MDE, stopping rule và ngưỡng an toàn trước khi bắt đầu; giữ traffic khi chỉ thiếu bằng chứng, nhưng dừng ngay khi có rủi ro nghiêm trọng.
