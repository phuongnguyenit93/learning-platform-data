# Phát hiện nhóm thử nghiệm không đại diện hoặc không có đủ lưu lượng

## 1. Vì sao nhóm thử nghiệm có thể dẫn tới kết luận sai?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Với Canary và progressive delivery, quyết định tăng traffic cần dựa trên dữ liệu của nhóm thử nghiệm. Nếu nhóm Canary không đại diện cho người dùng thực tế hoặc có quá ít request, các metric có thể trông tốt dù phiên bản mới vẫn có lỗi khi tiếp xúc với workload phổ biến.

Ví dụ, Canary nhận 5% traffic nhưng phần lớn request đến từ health check và người dùng nội bộ. Nhóm này không có giao dịch thanh toán, upload lớn hoặc tenant có dữ liệu phức tạp. Error rate thấp không chứng minh release an toàn cho toàn bộ production. Một tình huống khác: Canary có 200 request và không ghi nhận lỗi. Số liệu đó chưa đủ để kết luận xác suất lỗi rất thấp; một lỗi hiếm có thể chưa xuất hiện trong mẫu nhỏ.

Có hai vấn đề cần phát hiện riêng:

- **Không đại diện (unrepresentative cohort):** thành phần traffic, người dùng, tenant, thiết bị, region hoặc loại request trong nhóm thử nghiệm khác đáng kể với population mà release sẽ phục vụ.
- **Không đủ lưu lượng (insufficient sample):** số request, số người dùng độc lập, số sự kiện hoặc thời gian quan sát quá nhỏ để đánh giá guardrail với độ tin cậy cần thiết.

Một nhóm có thể vừa không đại diện vừa quá nhỏ. Cũng có thể nhóm lớn nhưng bị lệch về một phân khúc. Vì vậy, không chỉ nhìn traffic weight hoặc tổng request count; cần kiểm tra thành phần mẫu, mức độ độc lập, dữ liệu telemetry và độ nhạy của phép đo.

Sau bài học, bạn có thể:

- Xác định population, cohort và đơn vị phân nhóm phù hợp.
- Phát hiện sample ratio mismatch và traffic skew.
- So sánh cohort với traffic production theo phân khúc quan trọng.
- Tính mức lưu lượng và thời gian quan sát cần thiết.
- Hiểu confidence interval, statistical power và giới hạn của mẫu nhỏ.
- Phân biệt thiếu traffic với lỗi telemetry hoặc attribution.
- Thiết kế guardrail theo request, user, tenant, region và business outcome.
- Quyết định hold, extend, expand hoặc abort Canary dựa trên bằng chứng.
- Lập kế hoạch cho service có traffic thấp hoặc sự kiện hiếm.

## 2. Population, cohort và đơn vị thử nghiệm

Trước khi chia traffic, phải xác định release đang muốn đại diện cho ai hoặc điều gì.

- **Population:** toàn bộ tập người dùng, request, tenant hoặc workload mà phiên bản mới dự kiến phục vụ.
- **Cohort:** nhóm được gán vào một treatment, ví dụ stable hoặc Canary.
- **Unit of assignment:** đơn vị được dùng để phân nhóm, ví dụ user ID, tenant ID, device ID hoặc request ID.
- **Unit of analysis:** đơn vị được dùng để tính metric, ví dụ request, session, order hoặc user.
- **Exposure:** lần đầu hoặc số lần một unit thực sự tương tác với phiên bản mới.

Các đơn vị này không nhất thiết giống nhau. Nếu một user gửi 1.000 request, đếm cả 1.000 request như 1.000 quan sát độc lập có thể làm độ chắc chắn thống kê bị phóng đại vì các request cùng user có hành vi tương quan.

### 2.1. Chọn đơn vị phân nhóm phù hợp

| Đơn vị | Phù hợp khi | Rủi ro cần xem xét |
| --- | --- | --- |
| Request | Mỗi request độc lập và không cần giữ trạng thái giữa các lần gọi | Một user có thể đi qua cả stable và Canary |
| User/account | Cần trải nghiệm nhất quán qua nhiều session | User activity không đồng đều |
| Tenant/organization | Dữ liệu, quota và hành vi gắn với tenant | Số tenant có thể nhỏ; tenant size khác nhau |
| Session | Trải nghiệm cần nhất quán trong một phiên | Một user có thể đổi cohort giữa các session |
| Device/client | Lỗi phụ thuộc OS, app version hoặc thiết bị | Một user có nhiều device |

Chọn đơn vị theo cách hệ thống lưu trạng thái và theo outcome cần đo. Nếu checkout, session hoặc giỏ hàng cần nhất quán, randomize theo user/tenant thường phù hợp hơn randomize từng request. Nếu service stateless và request độc lập, request-level split có thể chấp nhận được.

### 2.2. Sticky assignment

Dùng deterministic hash trên một identifier ổn định hoặc lưu cohort assignment để một unit luôn được route về cùng version trong thời gian thử nghiệm. Cần kiểm tra:
- Identifier có ổn định và không bị tái sử dụng không?
- Anonymous user sau login có đổi cohort không?
- Retry có giữ nguyên cohort không?
- Một tenant có bị chia giữa hai version ngoài chủ đích không?
- Cache key, session store và cookie có giữ được assignment không?

Không dùng IP address làm đơn vị phân nhóm mặc định nếu nhiều người dùng chung NAT hoặc IP thay đổi thường xuyên.

## 3. Thế nào là một cohort đại diện?

Một cohort đại diện có thành phần và hành vi đủ gần với population mục tiêu ở các chiều có thể ảnh hưởng tới kết quả release. Không cần giống hệt mọi thuộc tính; cần xác định trước những chiều có liên quan tới logic, dependency, dữ liệu và hiệu năng.

### 3.1. Các chiều cần so sánh

| Chiều | Ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| Request type/route | Search, checkout, upload, report | Code path và dependency khác nhau |
| User/account tier | Free, paid, enterprise | Quyền, quota và traffic pattern khác nhau |
| Tenant size | Nhỏ, vừa, lớn | Dataset và concurrency khác nhau |
| Region/zone | APAC, EU, US | Latency, routing và dependency khác nhau |
| Device/client | Web, iOS, Android, app version | Protocol và payload khác nhau |
| Authentication | Anonymous, OAuth, SSO, MFA | Đường xác thực khác nhau |
| Data shape | Record ít/nhiều, legacy/new schema | Có thể kích hoạt lỗi tương thích |
| Traffic intensity | Low, normal, peak | Queue, cache và saturation khác nhau |
| Time pattern | Giờ cao điểm, cuối tuần, batch | Tác động theo thời điểm |
| Business outcome | Payment, order, refund, export | Lỗi có thể chỉ xuất hiện ở journey cụ thể |

### 3.2. So sánh mix thay vì chỉ tổng số

Ví dụ population có 60% search, 25% checkout và 15% upload. Canary lại có 90% search, 8% checkout và 2% upload. Tổng request có thể đủ lớn nhưng không đại diện cho các flow rủi ro cao.

Tính tỷ trọng từng phân khúc trong stable và Canary:

\[
Share_{segment} = \frac{Requests_{segment}}{Requests_{total}}
\]

So sánh chênh lệch tuyệt đối hoặc tỷ số giữa các share. Đặt ngưỡng sai lệch dựa trên mức ảnh hưởng của phân khúc; không dùng một ngưỡng chung cho mọi service.

### 3.3. Phân tầng (stratification)

Nếu traffic khác nhau theo region, client hoặc route, có thể phân tầng cohort theo các chiều quan trọng để bảo đảm mỗi nhóm có coverage phù hợp. Có thể chia Canary theo:
- Một tỷ lệ trong từng region.
- Một tỷ lệ trong từng route hoặc request class.
- Một số tenant thuộc các tier khác nhau.
- Các client version được hỗ trợ.

Không nhất thiết phải tăng Canary lên 5% tổng traffic nếu 5% đó vẫn không có phân khúc cần kiểm tra. Mục tiêu là exposure có kiểm soát và có tính đại diện.

### 3.4. Không ép đại diện khi có phân khúc rủi ro cao

Một số tenant hoặc workflow có thể quá quan trọng hoặc nhạy cảm để đưa vào Canary ngẫu nhiên. Có thể tạo cohort riêng với approval, dữ liệu test phù hợp hoặc rollout ring theo tenant. Ghi rõ nhóm nào đã được thử nghiệm và nhóm nào chưa được xác nhận.

## 4. Dấu hiệu cohort không đại diện

Một hoặc nhiều dấu hiệu sau cần làm dừng quyết định promote cho đến khi hiểu được nguyên nhân:

- Traffic mix của Canary khác xa stable ở route, region hoặc client.
- Canary chủ yếu nhận health check, synthetic traffic hoặc internal user.
- Một tenant lớn chiếm phần lớn request của Canary.
- Canary không có request tới endpoint hoặc dependency quan trọng.
- Tỷ lệ request authenticated/anonymous khác thường.
- Một client version hoặc device family bị thiếu.
- Cohort assignment thay đổi giữa các request của cùng user/session.
- Retry, cache hit hoặc bot traffic làm lệch request count.
- Traffic được route theo hash có skew do identifier không đều.
- Một nhóm có latency thấp vì chỉ nhận payload nhỏ hoặc cache warm.
- Traffic ở giờ thấp điểm nhưng release sẽ chạy qua peak.
- Canary không nhận batch, scheduled job hoặc event replay quan trọng.

### 4.1. Sample Ratio Mismatch (SRM)

SRM xảy ra khi tỷ lệ quan sát giữa các cohort khác đáng kể so với tỷ lệ phân bổ dự kiến. Ví dụ, cấu hình 10% Canary nhưng sau khi loại request không hợp lệ, dữ liệu chỉ ghi nhận 4% ở Canary và 96% ở stable.

SRM có thể đến từ:
- Routing rule hoặc hash không hoạt động như dự kiến.
- Một cohort có nhiều request bị drop trước instrumentation.
- Event logging chỉ hoạt động ở một version.
- Retry hoặc redirect làm một request bị đếm nhiều lần.
- User/tenant assignment không ổn định.
- Bộ lọc dữ liệu loại bỏ cohort không đồng đều.

SRM không tự chứng minh release có lỗi, nhưng làm cho phép so sánh không đáng tin. Kiểm tra assignment, routing, logging và denominator trước khi phân tích outcome.

### 4.2. Kiểm tra SRM

Với dữ liệu phân nhóm ngẫu nhiên và quan sát độc lập, có thể dùng kiểm định chi-square hoặc binomial test để so sánh observed count với expected count. Kiểm định cần dùng đúng đơn vị assignment và đúng tập đủ điều kiện tham gia. Nếu có stratification, tính expected count theo từng stratum.

Không áp dụng một p-value máy móc cho traffic có tính mùa vụ hoặc assignment không ngẫu nhiên. Hãy kiểm tra cả sai lệch thực tế và nguyên nhân kỹ thuật.

## 5. Phân biệt thiếu lưu lượng với thiếu telemetry

Không có metric không đồng nghĩa với không có lỗi. Trước khi kết luận Canary ít traffic, kiểm tra pipeline quan sát.

### 5.1. Những lớp cần xác minh

1. **Routing:** request có thực sự được gửi tới Canary không?
2. **Identity:** version label hoặc release ID có được gắn vào request không?
3. **Instrumentation:** app có emit metric/log/trace tương tự stable không?
4. **Collection:** collector có scrape hoặc nhận telemetry của Canary không?
5. **Transport:** exporter, network và queue telemetry có hoạt động không?
6. **Query:** dashboard có filter đúng namespace, version và time window không?
7. **Aggregation:** denominator có loại trùng hoặc loại request sai không?

### 5.2. Dấu hiệu telemetry bị thiếu

- Load balancer cho thấy traffic nhưng application metric bằng 0.
- Log có request nhưng metric counter không tăng.
- Canary không có label version hoặc release ID.
- Collector báo scrape error hoặc dropped samples.
- Dashboard dùng selector chỉ match stable deployment.
- Metric xuất hiện trễ hơn cửa sổ analysis.
- Trace sampling khác nhau giữa stable và Canary.

### 5.3. Đối chiếu nguồn độc lập

So sánh số request từ load balancer, ingress, application counter và tracing. Chênh lệch nhỏ có thể do retry, health check hoặc sampling; chênh lệch lớn cần được giải thích. Xác định nguồn nào là authoritative cho traffic assignment và nguồn nào chỉ là telemetry hỗ trợ.

Không dùng trace sample count làm request denominator nếu tracing có sampling. Không dùng số log line làm số request nếu log có thể bị drop hoặc ghi nhiều dòng cho một request.

## 6. Khi nào sample được xem là đủ?

Sample đủ khi có đủ thông tin để đánh giá các guardrail và mức thay đổi mà tổ chức quan tâm trong khoảng rủi ro chấp nhận được. Không có một request count cố định đúng cho mọi service.

Cần xác định theo từng metric:
- Denominator: số request, user, tenant, transaction hoặc job.
- Numerator: số lỗi hoặc sự kiện cần đo.
- Baseline rate và mức tăng tệ nhất có thể chấp nhận.
- Mức sai số hoặc confidence interval mong muốn.
- Statistical power nếu đang so sánh hai nhóm.
- Thời gian cần bao phủ để thấy chu kỳ workload.
- Phân khúc quan trọng cần có sample riêng.

### 6.1. Đừng gộp mọi metric vào một ngưỡng

Latency p95, error rate, crash rate, payment failure và duplicate order có phân phối khác nhau. Một Canary có 10.000 request có thể đủ để đánh giá latency tổng thể nhưng vẫn không đủ để đánh giá một sự kiện hiếm hoặc một tenant có traffic thấp.

### 6.2. Confidence interval

Một tỷ lệ lỗi quan sát được là ước lượng, không phải giá trị thật chắc chắn. Confidence interval biểu diễn mức không chắc chắn của ước lượng. Khi sample nhỏ, khoảng tin cậy rộng; không nên promote chỉ vì point estimate đang dưới threshold.

Với tỷ lệ lỗi hiếm, nếu quan sát 0 lỗi trong n request độc lập, quy tắc gần đúng “rule of three” cho biết cận trên 95% của tỷ lệ lỗi xấp xỉ:

\[
p_{upper} \approx \frac{3}{n}
\]

Ví dụ 0 lỗi trong 300 request vẫn tương thích với tỷ lệ lỗi thật gần 1% ở cận trên 95%. 0 lỗi trong 3.000 request cho cận trên xấp xỉ 0,1%. Đây là xấp xỉ cho sự kiện nhị phân và quan sát độc lập; nếu request cùng user/tenant có tương quan, cần tính clustering hoặc dùng đơn vị phân tích phù hợp.

### 6.3. Ước lượng sample size cho một tỷ lệ

Nếu muốn ước lượng một tỷ lệ p với sai số biên E ở confidence level đã chọn, công thức gần đúng cho tỷ lệ độc lập là:

\[
n \approx \frac{z^2 p(1-p)}{E^2}
\]

Trong đó z là quantile của phân phối chuẩn tương ứng với confidence level. Khi chưa biết p, có thể dùng p = 0,5 để có ước lượng bảo thủ cho một tỷ lệ. Công thức này ước lượng một tỷ lệ; so sánh stable và Canary cần tính sample size cho hai nhóm theo effect size và statistical power.

### 6.4. Power và minimum detectable effect

Khi so sánh hai cohort, phải quyết định mức thay đổi nhỏ nhất cần phát hiện (MDE) và xác suất phát hiện nếu thay đổi đó thực sự tồn tại (power). Nếu muốn phát hiện một mức tăng error rate rất nhỏ, cần sample lớn hơn. Với traffic thấp, không thể đạt mọi MDE trong một release window; khi đó phải chấp nhận chưa đủ bằng chứng hoặc chọn phương án kiểm soát rủi ro khác.

### 6.5. Sample độc lập và clustering

Nếu 10.000 request đến từ 20 tenant, dữ liệu có thể ít đa dạng hơn 10.000 request từ hàng nghìn tenant. Request cùng user hoặc tenant thường có tương quan. Khi đó sample size hiệu dụng nhỏ hơn số request thô. Có thể phân tích theo user/tenant, dùng cluster-aware method hoặc điều chỉnh design effect theo đặc tính dữ liệu.

## 7. Thời gian quan sát và tính mùa vụ

Đủ request count nhưng chỉ trong vài phút có thể bỏ lỡ:
- Giờ cao điểm và thấp điểm.
- Batch job chạy theo giờ/ngày.
- Cuối tuần hoặc ngày làm việc.
- Thời gian token/session hết hạn.
- Cache cold start và cache refresh.
- Retry sau timeout.
- Delayed event, queue replay hoặc reconciliation.
- Quy trình thanh toán, refund hoặc settlement kéo dài.

Chọn observation window đủ dài để bao phủ hành vi cần kiểm tra. Với service có traffic thấp, có thể cần nhiều giờ hoặc nhiều ngày. Tuy nhiên, không kéo dài Canary vô hạn mà không có owner, expiry và capacity budget.

### 7.1. Hai điều kiện đồng thời

Một gate có thể yêu cầu cả:
- Minimum sample: số request/user/transaction tối thiểu.
- Minimum duration: thời gian quan sát tối thiểu.

Chỉ promote khi cả hai điều kiện đạt và telemetry hợp lệ. Nếu sample đạt nhanh nhưng thời gian chưa đủ để bao phủ peak, tiếp tục quan sát. Nếu hết thời gian mà sample chưa đủ, chuyển sang hold/insufficient evidence theo policy.

### 7.2. Traffic theo chu kỳ

So sánh cùng thời điểm trong ngày/tuần nếu có seasonal effect. Nếu stable và Canary chạy song song, dùng concurrent control group để giảm ảnh hưởng của biến động chung. Với traffic quá thấp để có concurrent control đủ mạnh, so sánh trước/sau cần điều chỉnh seasonality và ghi rõ độ bất định.

## 8. Phân tích phân khúc và Simpson's paradox

Metric tổng có thể che giấu một phân khúc bị lỗi. Ví dụ Canary nhận nhiều request dễ xử lý và ít request phức tạp, khiến latency tổng thấp hơn stable dù latency trong từng phân khúc lại cao hơn. Đây là dạng đảo chiều do thay đổi cơ cấu mẫu, thường được gọi là Simpson's paradox.

### 8.1. Phân tích theo strata

Ít nhất nên phân tích các chiều ảnh hưởng tới code path:
- Route/endpoint.
- Region/zone.
- Client type/version.
- User/tenant tier.
- Payload size hoặc operation type.
- Auth mode.
- Dependency/backend.

### 8.2. So sánh trong cùng phân khúc

So sánh stable và Canary trong từng stratum trước khi tổng hợp. Nếu mix khác nhau, có thể chuẩn hóa theo trọng số population:

\[
Metric_{standardized} = \sum_i w_i \times Metric_i
\]

Trong đó w_i là tỷ trọng phân khúc trong population mục tiêu, không phải tỷ trọng tùy ý của Canary. Cần chọn metric có thể tổng hợp hợp lệ; percentile không thể cộng hoặc lấy trung bình đơn giản từ các percentile con. Với p95, nên dùng histogram/bucket hoặc dữ liệu phân phối phù hợp để tính percentile tổng.

### 8.3. Tránh phân tích quá nhiều chiều tùy tiện

Chọn trước các phân khúc quan trọng dựa trên rủi ro và product behavior. Nếu thử rất nhiều slice sau khi xem dữ liệu, khả năng tìm thấy chênh lệch ngẫu nhiên tăng. Ghi rõ exploratory finding và xác nhận lại bằng mẫu mới hoặc phân tích đã định trước.

## 9. Traffic weight không đồng nghĩa với sample đại diện

Cấu hình 5% traffic chỉ mô tả cách routing phân phối theo một tiêu chí. Nó không bảo đảm:
- 5% user duy nhất được chọn.
- Mỗi route có 5% request vào Canary.
- Mỗi region có 5% exposure.
- 5% transaction có cùng giá trị hoặc rủi ro.
- Canary nhận đủ traffic trong toàn bộ observation window.

### 9.1. Request-based versus user-based split

Request-based split có thể đưa cùng user qua hai version. User-based split tạo trải nghiệm ổn định hơn nhưng phân phối request không nhất thiết đúng 5%. Ghi rõ tỷ lệ đang đo là request share, user share, tenant share hay transaction share.

### 9.2. Sticky sessions và routing

Session affinity có thể làm phân phối request lệch nếu một số session phát sinh nhiều request. Hash key có thể lệch nếu một vài identifier chiếm phần lớn traffic. Đối chiếu configured weight với actual routed requests theo version.

### 9.3. Traffic mirroring

Traffic mirroring có thể giúp kiểm tra behavior và compatibility bằng cách gửi bản sao request tới phiên bản thử nghiệm. Tuy nhiên, mirror traffic không tương đương cohort thực:
- Response của bản mirror thường không trả về user.
- Side effect có thể bị thực thi hai lần nếu hệ thống không cô lập.
- Dữ liệu nhạy cảm cần được bảo vệ.
- Mirror không đo trực tiếp trải nghiệm user hoặc business conversion.
- Load mirror có thể làm thay đổi capacity của backend.

Dùng mirror để kiểm tra một số loại behavior, không coi đó là bằng chứng thay thế hoàn toàn Canary thực.

## 10. Kiểm tra data quality và attribution

Trước khi chạy statistical analysis, bảo đảm dữ liệu được ghi nhận đúng.

### 10.1. Denominator

Định nghĩa chính xác request đủ điều kiện. Loại health check, bot, retry duplicate hoặc internal test chỉ khi policy đã quy định trước. Không thay đổi filter sau khi thấy kết quả vì có thể làm metric bị thiên lệch.

### 10.2. Numerator

Định nghĩa error event rõ ràng: HTTP 5xx, timeout, validation failure, payment decline do system, duplicate write hay business rejection hợp lệ. Không gộp mọi 4xx thành lỗi hệ thống nếu đó là input invalid bình thường.

### 10.3. Version attribution

Mỗi request/transaction cần gắn release/version thực sự xử lý nó. Nếu request đi qua gateway, service mesh, worker và downstream, xác định component nào đang chạy phiên bản mới. Tránh chỉ gắn label từ ingress nếu worker xử lý event lại thuộc release khác.

### 10.4. Delayed outcomes

Một request có thể tạo event hoặc transaction được hoàn tất sau vài phút/giờ. Không đóng sample window trước khi outcome đủ trưởng thành. Ghi rõ event-time, processing-time và lateness.

### 10.5. Duplicate và missing events

Kiểm tra idempotency key, event ID và duplicate instrumentation. So sánh counts giữa source và sink; nếu telemetry pipeline drop hoặc duplicate event, tỷ lệ lỗi có thể sai.

## 11. Guardrail cho Canary và progressive delivery

Mỗi stage cần gate định lượng và điều kiện dữ liệu hợp lệ. Một gate tốt không chỉ có threshold mà còn định nghĩa sample, time window, cohort coverage và behavior khi metric thiếu.

### 11.1. Ví dụ gate khái niệm

~~~yaml
canary_gate:
  stage: 5_percent
  minimum_duration: 15m
  minimum_requests:
    total: 5000
    per_critical_route: 300
  minimum_unique_units:
    users: 500
    tenants: 20
  representativeness:
    check_sample_ratio: true
    check_route_mix: true
    check_region_coverage: true
    max_share_deviation: 5_percentage_points
  guardrails:
    server_error_rate: "within_slo"
    p95_latency: "within_slo"
    critical_business_failure: 0
  telemetry:
    required: true
    max_data_delay: 2m
  on_insufficient_sample: hold
  on_invalid_telemetry: hold
  on_critical_failure: abort
~~~

Đây là policy minh họa, không phải schema manifest của một rollout controller. Các số 15 phút, 5.000 request, 500 user và 20 tenant chỉ là ví dụ để diễn giải; cần chọn theo traffic, MDE, SLO, mức rủi ro và tính tương quan của workload. Ngưỡng max share deviation cũng phải được đánh giá theo từng phân khúc, không dùng một ngưỡng chung mà không kiểm tra.

### 11.2. Phân biệt pass, fail và insufficient evidence

- **Pass:** sample và telemetry hợp lệ; các guardrail đã định trước đạt.
- **Fail:** có guardrail bị vi phạm hoặc lỗi nghiêm trọng.
- **Insufficient evidence:** sample quá nhỏ, cohort lệch, telemetry lỗi hoặc observation window chưa đủ.

Không biến insufficient evidence thành pass. Không kết luận fail chỉ vì traffic thấp nếu chưa có lỗi; giữ trạng thái hold để thu thập thêm bằng chứng.

### 11.3. Critical guardrail

Một số sự kiện có thể yêu cầu abort ngay, ví dụ duplicate payment, data corruption hoặc security boundary violation. Không chờ đủ sample nếu đã quan sát được một sự kiện có mức độ nghiêm trọng đã định trước.

### 11.4. Metric theo version

Tách metric stable và Canary theo version/release ID. Với traffic share, dùng số request thực tế đã route. Với error rate, dùng numerator và denominator tương ứng. Với latency, so sánh phân phối và cùng loại request, tránh chỉ so một p95 tổng.

## 12. Quyết định khi không đủ lưu lượng

Nếu Canary không đạt minimum sample trong observation window, có một số lựa chọn. Chọn dựa trên risk và khả năng tăng thông tin, không dựa vào mong muốn kết thúc release nhanh.

### 12.1. Hold và kéo dài có giới hạn

Giữ traffic weight hiện tại, tiếp tục thu thập đến deadline đã đặt. Xác định owner, maximum observation window và budget tài nguyên. Nếu tới deadline vẫn thiếu sample, kết thúc stage với trạng thái insufficient evidence và yêu cầu quyết định mới.

### 12.2. Mở rộng cohort có kiểm soát

Có thể tăng traffic hoặc thêm phân khúc để thu thập sample nhanh hơn nếu:
- Guardrail hiện tại không có dấu hiệu fail.
- Stable capacity đủ để nhận lại traffic.
- Dependency và connection budget đủ.
- Cohort mới được chọn có tính đại diện.
- Có approval và rollback trigger rõ.

Không tăng traffic chỉ để đạt sample count nếu chính việc mở rộng làm tăng blast radius vượt mức chấp nhận.

### 12.3. Dùng test bổ sung

Khi production traffic thấp, bổ sung:
- Load test với request mix đại diện.
- Synthetic transaction theo critical journey.
- Contract/integration test.
- Replay dữ liệu đã ẩn danh và được phép sử dụng.
- Shadow traffic có kiểm soát side effect.
- Test riêng theo tenant/client/region hiếm.

Các phương pháp này bổ sung bằng chứng nhưng không hoàn toàn thay thế production cohort vì có thể khác data shape, concurrency, external dependency hoặc user behavior.

### 12.4. Chọn chiến lược phù hợp hơn

Nếu không thể có sample đủ lớn trong thời gian hợp lý, cân nhắc rollout theo ring hoặc tenant có kiểm soát, Blue-Green với smoke test và rollback nhanh, hoặc Rolling Update có batch nhỏ cùng guardrail mạnh. Ghi rõ mức bất định còn lại và quyết định chấp nhận rủi ro.

## 13. Quyết định khi cohort không đại diện

Nếu cohort bị lệch, không chỉ kéo dài thời gian vì thêm request từ cùng phân khúc không giải quyết được thiếu coverage.

Các bước:
1. Xác định chiều bị thiếu hoặc bị overrepresented.
2. Kiểm tra routing key và assignment logic.
3. Kiểm tra SRM, filters, logging và attribution.
4. Chọn cách phân tầng hoặc bổ sung cohort.
5. Đặt minimum sample cho từng critical stratum.
6. Chạy lại observation window hoặc tạo stage mới.
7. So sánh theo strata và population weights.
8. Chỉ promote khi nhóm có coverage phù hợp với risk.

Nếu một phân khúc không có traffic trong production, ghi rõ nó chưa được kiểm chứng. Dùng test chuyên biệt hoặc rollout ring có approval cho phân khúc đó.

## 14. Quan sát sau khi tăng traffic

Sau khi promote stage, tiếp tục kiểm tra representativeness và sample sufficiency. Traffic mix có thể thay đổi khi tỷ lệ Canary tăng hoặc khi cohort được mở rộng.

Theo dõi:
- Configured traffic weight và actual request share.
- Unique user/tenant exposure.
- Request mix theo route/region/client.
- Error numerator/denominator theo version.
- p95/p99 latency theo route và payload class.
- Connection pool, queue lag và downstream saturation.
- Business outcomes và delayed event.
- SRM và missing telemetry.
- Data freshness và event duplication.

Mỗi stage cần có thời gian ổn định sau khi tăng weight vì cache, connection pool và worker có thể cần warmup. Không cộng dồn metric của nhiều stage nếu population hoặc điều kiện traffic đã thay đổi mà không điều chỉnh phân tích.

## 15. Quy trình chẩn đoán từng bước

Khi dashboard báo Canary thiếu sample hoặc không đại diện:

1. **Freeze promotion:** giữ stage hiện tại trong lúc điều tra.
2. **Check routing:** xác minh traffic thực tế tới từng version.
3. **Check assignment:** xác minh unit có sticky và phân bổ đúng.
4. **Check SRM:** so expected với observed cohort counts.
5. **Check mix:** so route, region, client, tenant và request class.
6. **Check telemetry:** đối chiếu LB, ingress, app metrics, logs và traces.
7. **Check data quality:** denominator, duplicate, filter và delayed event.
8. **Check sample:** request, unique units, event count, duration và confidence interval.
9. **Choose action:** hold, extend, repair instrumentation, rebalance cohort, expand safely hoặc abort.
10. **Record decision:** lưu bằng chứng, owner, deadline và lý do.

Không thay đổi routing, filter và threshold cùng lúc vì sẽ khó xác định thay đổi nào làm kết quả khác đi. Ghi từng thay đổi và tạo stage/evaluation window mới khi cần.

## 16. Ví dụ phân tích cohort bị lệch

Một service API có traffic theo request mix:
- Search: 70%.
- Checkout: 20%.
- Upload: 10%.

Canary nhận 10% traffic nhưng observed mix là:
- Search: 95%.
- Checkout: 4%.
- Upload: 1%.

Canary có 20.000 request và error rate tổng là 0,2%, thấp hơn stable 0,5%. Tuy nhiên, checkout là flow có rủi ro cao nhất và chỉ có 800 request; upload chỉ có 200 request. Kết quả tổng có thể bị chi phối bởi search.

Cần:
1. Kiểm tra route weight có áp dụng đồng đều không.
2. Kiểm tra retry hoặc client compatibility có làm request checkout/upload rơi khỏi Canary không.
3. So sánh error và latency trong từng route.
4. Xác định minimum sample cho checkout và upload.
5. Nếu traffic đủ an toàn, điều chỉnh cohort để có exposure theo route.
6. Giữ stage cho đến khi critical route có đủ bằng chứng.
7. Nếu upload traffic quá thấp, chạy upload test riêng và ghi rõ production evidence chưa đủ.

Không thể kết luận release an toàn cho checkout/upload chỉ vì tổng Canary request lớn và error rate thấp.

## 17. Ví dụ phân tích sample nhỏ

Canary nhận 300 request và không có lỗi. Một người đề xuất promote vì observed error rate bằng 0%.

Dùng rule of three:

\[
p_{upper} \approx \frac{3}{300} = 1\%
\]

Điều này có nghĩa mẫu 300 request vẫn chưa loại trừ được tỷ lệ lỗi thật gần 1% ở cận trên 95% theo xấp xỉ. Nếu SLO yêu cầu error rate thấp hơn nhiều, sample này chưa đủ.

Nếu Canary nhận 3.000 request không lỗi:

\[
p_{upper} \approx \frac{3}{3.000} = 0,1\%
\]

Độ bất định giảm nhưng vẫn phải xem request có độc lập, đại diện, bao phủ critical route và đủ thời gian không. Nếu 3.000 request đều đến từ một tenant hoặc một loại request, sample vẫn không đại diện.

## 18. Bài thực hành: quyết định hold hay promote Canary

Một service checkout triển khai Canary ở 5%. Sau 20 phút, dashboard ghi nhận:
- Stable: 40.000 request.
- Canary: 1.200 request.
- Canary error rate: 0,1%.
- Stable error rate: 0,4%.
- Canary có 95% request từ một region.
- Stable có 45% request từ region đó.
- Canary có 90% request là search/read-only.
- Checkout chỉ có 80 request ở Canary.
- Metric payment failure đến trễ khoảng 10 phút.
- Load balancer ghi nhận 5% traffic weight đã cấu hình.

Hãy trả lời:

1. Tổng request Canary có đủ để kết luận release an toàn không?
2. Cohort có đại diện theo region và route không?
3. SRM có thể được kết luận chỉ từ 5% configured weight và 1.200/40.000 observed count không? Cần thêm dữ liệu gì?
4. Payment metric trễ ảnh hưởng quyết định thế nào?
5. Nên hold, extend, expand hay abort?
6. Cần kiểm tra telemetry/routing nào?
7. Điều kiện nào phải đạt trước khi promote stage tiếp theo?

### Hướng giải quyết tham khảo

Không promote chỉ dựa vào error rate tổng. Canary có mix lệch rõ: 95% tập trung ở một region so với 45% stable; search/read-only chiếm 90%, còn checkout chỉ có 80 request. Payment failure metric chưa trưởng thành vì dữ liệu trễ 10 phút. Đây là cả vấn đề representativeness và insufficient evidence.

Giữ stage ở 5% trong khi kiểm tra routing và attribution. So sánh request đủ điều kiện ở cùng time window, loại health check/internal traffic theo filter đã định trước và xác minh request share thực tế theo từng route/region. Đợi payment outcome đủ trưởng thành. Xác định minimum checkout transaction sample và unique user/tenant cần thiết. Nếu có thể tăng coverage ở checkout mà không vượt blast radius, thêm cohort có kiểm soát và theo dõi riêng. Nếu không đủ traffic trong deadline, kết thúc evaluation với trạng thái insufficient evidence, dùng test bổ sung hoặc đề xuất rollout strategy khác.

Chỉ promote khi telemetry hợp lệ, cohort coverage đạt yêu cầu, critical route có sample đủ, payment outcome đã trưởng thành và guardrail theo từng stratum đạt. Nếu xuất hiện payment failure nghiêm trọng hoặc data integrity issue, abort theo policy dù tổng sample chưa đủ.

## 19. Checklist thiết kế và đánh giá cohort

### Trước Canary

- [ ] Xác định population, unit of assignment và unit of analysis.
- [ ] Chọn stable assignment hoặc sticky cohort phù hợp.
- [ ] Xác định route, region, client, tenant và data strata quan trọng.
- [ ] Định nghĩa request đủ điều kiện và filter trước khi xem kết quả.
- [ ] Đặt minimum sample và minimum duration theo metric.
- [ ] Xác định MDE, confidence level và power khi so sánh.
- [ ] Xác định critical event có thể abort ngay.

### Trong Canary

- [ ] So configured weight với actual routed traffic.
- [ ] Kiểm tra SRM và assignment consistency.
- [ ] So sánh mix theo route, region, client và tenant.
- [ ] Kiểm tra telemetry freshness, dropped samples và attribution.
- [ ] Theo dõi numerator, denominator và unique units.
- [ ] Phân tích theo strata trước khi xem metric tổng.
- [ ] Đợi delayed outcome trưởng thành.
- [ ] Giữ stage khi sample hoặc telemetry chưa đủ.

### Trước khi promote hoặc đóng stage

- [ ] Sample đạt cho từng metric và critical stratum.
- [ ] Cohort đại diện hoặc các phân khúc chưa đại diện được ghi rõ.
- [ ] Confidence interval/MDE phù hợp với rủi ro.
- [ ] Không có SRM hoặc data quality issue chưa giải thích.
- [ ] Guardrail đạt trong observation window cần thiết.
- [ ] Stable đủ capacity để nhận lại traffic.
- [ ] Quyết định có owner, timestamp và evidence.

## 20. Nguyên tắc vận hành

Canary chỉ cung cấp bằng chứng hữu ích khi nhóm thử nghiệm có thành phần phù hợp với population và có đủ sample để đánh giá các guardrail. Traffic weight là cấu hình routing, không phải bằng chứng cohort đại diện. Tổng request count cũng không thay thế unique user/tenant, coverage theo critical route và thời gian quan sát.

Hãy định nghĩa population, đơn vị phân nhóm, denominator, numerator, strata, minimum sample, minimum duration và MDE trước khi release. Kiểm tra SRM, routing, telemetry và data attribution trước khi so sánh metric. Phân tích theo phân khúc để tránh metric tổng che giấu lỗi. Với sample nhỏ, thể hiện độ bất định bằng confidence interval; không xem zero observed errors là zero risk.

Khi thiếu bằng chứng, giữ stage hoặc kết thúc với trạng thái insufficient evidence theo deadline. Chỉ mở rộng cohort khi blast radius, capacity và rollback đã được kiểm soát. Nếu traffic production không thể tạo sample cần thiết, dùng test bổ sung hoặc rollout ring có giới hạn và ghi rõ phần rủi ro chưa được xác nhận.
