# Shadow evaluation, canary rollout và phương án quay lại mô hình trước

## 1. Vì sao không nên thay mô hình production trong một lần?

Một mô hình mới đạt ROC-AUC cao hơn trên offline test chưa chắc hoạt động tốt trong hệ thống thật. Production có thể có feature đến trễ, traffic theo giờ cao điểm, dữ liệu khác với tập huấn luyện, timeout từ feature store hoặc một nhóm người dùng chưa xuất hiện trong validation. Một thay đổi nhỏ ở preprocessing cũng có thể làm đầu vào của mô hình mới khác với đầu vào đã dùng khi đánh giá.

Nếu chuyển toàn bộ traffic sang mô hình mới ngay lập tức, một lỗi chưa được phát hiện có thể ảnh hưởng đồng thời đến tất cả người dùng. Vì vậy, triển khai mô hình nên được chia thành các bước có thể quan sát, kiểm soát và đảo ngược.

Ba kỹ thuật thường kết hợp với nhau:

- **Shadow evaluation:** gửi bản sao request production đến mô hình candidate để quan sát dự đoán và chi phí mà không dùng kết quả candidate để quyết định phục vụ người dùng.
- **Canary rollout:** chuyển một tỷ lệ nhỏ traffic thật sang candidate, giữ mô hình hiện tại làm baseline và theo dõi guardrails trước khi tăng tỷ lệ.
- **Rollback:** chuyển traffic trở lại phiên bản ổn định trước đó khi có dấu hiệu vi phạm ngưỡng chất lượng hoặc vận hành.

Shadow giúp kiểm tra candidate trong điều kiện traffic thực tế mà không thay đổi hành vi phục vụ. Canary kiểm tra candidate trong đường đi thực của một phần người dùng. Rollback giới hạn thời gian và phạm vi tác động nếu có lỗi.

Trong module **AI_MACHINE_LEARNING**, người học chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này nối kết quả đánh giá mô hình với vận hành production: giữ baseline, quan sát candidate, tăng traffic có kiểm soát, phát hiện sự cố và khôi phục phiên bản đã biết là ổn định.

Sau bài học, người học có thể:

1. Phân biệt shadow evaluation, canary rollout, A/B test và triển khai toàn bộ.
2. Thiết kế shadow traffic an toàn, không tạo side effect.
3. So sánh dự đoán candidate với baseline trên cùng request.
4. Chọn metric chất lượng và operational guardrails.
5. Xây dựng các giai đoạn canary và tiêu chí tăng traffic.
6. Theo dõi metric tức thời và metric cần nhãn đến trễ.
7. Nhận diện lỗi dữ liệu, latency, throughput, cost và subgroup.
8. Định nghĩa điều kiện dừng, rollback tự động và rollback thủ công.
9. Quản lý phiên bản model, feature schema, preprocessing và routing config.
10. Viết runbook và diễn tập khôi phục.
11. Đánh giá rủi ro khi rollback có thay đổi schema hoặc state.
12. Lập kế hoạch triển khai và giám sát mô hình sau phát hành.

## 2. Các thành phần trong một lần triển khai mô hình

Một deployment thường có các thành phần sau:

- **Stable model:** phiên bản đang phục vụ production và là baseline.
- **Candidate model:** phiên bản mới đang được đánh giá hoặc rollout.
- **Inference service:** nhận request, chuẩn hóa đầu vào, gọi model và trả kết quả.
- **Feature pipeline/store:** tạo hoặc truy xuất feature tại thời điểm dự đoán.
- **Traffic router:** quyết định request đi tới stable hay candidate.
- **Telemetry:** log, metric, trace và sự kiện phục vụ điều tra.
- **Model registry:** lưu artifact và metadata của từng phiên bản.
- **Rollout controller:** quản lý tỷ lệ traffic và các bước tăng/giảm.
- **Rollback target:** phiên bản ổn định trước đó đã được giữ sẵn và kiểm tra khả năng chạy.

Một request nên có thông tin truy vết đủ để biết:
- Model version nào đã tạo prediction.
- Feature schema và preprocessing version nào được dùng.
- Thời điểm tạo feature và thời điểm dự đoán.
- Routing cohort hoặc rollout stage.
- Prediction score và decision threshold tương ứng.
- Request có lỗi, timeout hoặc fallback hay không.

Không ghi dữ liệu cá nhân hoặc feature nhạy cảm vào log nếu không có cơ sở và quyền phù hợp. Có thể dùng request ID, version ID và thống kê tổng hợp để điều tra.

## 3. Phân biệt Shadow, Canary, A/B test và Full rollout

| Phương pháp | Candidate nhận traffic? | Candidate ảnh hưởng quyết định thật? | Mục đích chính |
| --- | --- | --- | --- |
| Offline evaluation | Không nhận request production | Không | Đánh giá trên dataset đã lưu |
| Shadow evaluation | Nhận bản sao request | Không | Kiểm tra hành vi, output và chi phí trong traffic thật |
| Canary rollout | Nhận một phần request thật | Có, trong cohort canary | Phát hiện lỗi và rủi ro với phạm vi nhỏ |
| A/B test | Nhận traffic được phân nhóm | Có | Ước lượng tác động của hai phương án lên outcome |
| Full rollout | Nhận toàn bộ traffic | Có | Thay thế phiên bản cũ sau khi đủ bằng chứng |

Shadow không phải A/B test vì người dùng không nhận kết quả candidate. Canary có thể dùng routing ngẫu nhiên hoặc theo hash để so sánh cohort, nhưng mục tiêu chính thường là kiểm tra an toàn phát hành. Nếu muốn kết luận nhân quả về business outcome, cần thiết kế thử nghiệm có randomization, power và phân tích phù hợp.

## 4. Shadow evaluation hoạt động như thế nào?

### 4.1. Sao chép request, không sao chép hành động

Trong shadow mode, request production được xử lý bởi stable model như bình thường. Một bản sao phù hợp của cùng input được gửi bất đồng bộ đến candidate.

Luồng tổng quát:

~~~text
                 +--------------------+
Client Request ->| Inference Gateway  |
                 +--------------------+
                           |
                 +---------+----------+
                 |                    |
                 v                    v
           Stable Model          Shadow Copy
                 |                    |
                 v                    v
           User Response        Candidate Model
                                      |
                                      v
                               Shadow Telemetry
                                      |
                                      v
                                Offline Analysis
~~~

Stable model vẫn quyết định response. Candidate chỉ tạo output để so sánh và đo hiệu năng.

### 4.2. Giữ nguyên snapshot đầu vào

Để so sánh công bằng, stable và candidate nên nhận cùng một snapshot feature:
- Cùng entity/request ID.
- Cùng feature values tại thời điểm prediction.
- Cùng quy tắc xử lý missing values.
- Cùng đơn vị và schema.
- Cùng thông tin thời điểm.
- Cùng phiên bản dữ liệu nếu feature được truy xuất từ store.

Nếu stable và candidate tự truy vấn feature store ở hai thời điểm khác nhau, khác biệt prediction có thể đến từ dữ liệu thay đổi chứ không phải model.

### 4.3. Không tạo side effect từ shadow request

Candidate không được thực hiện hành động nghiệp vụ như:
- Gửi email hoặc thông báo.
- Chặn giao dịch.
- Tạo lệnh thanh toán.
- Ghi quyết định vào hệ thống hồ sơ chính.
- Kích hoạt workflow.
- Cập nhật trạng thái khách hàng.

Nếu inference service có side effect, cần tách phần tính prediction khỏi phần thực thi action. Shadow chỉ được gọi phần dự đoán và ghi telemetry cách ly.

### 4.4. Shadow phải có giới hạn tài nguyên

Bản sao traffic làm tăng tải. Cần:
- Giới hạn tỷ lệ request được mirror.
- Đặt timeout riêng.
- Dùng queue có bounded capacity.
- Bỏ shadow request khi queue đầy.
- Giới hạn concurrency.
- Theo dõi CPU, GPU, memory và feature-store calls.
- Bảo đảm shadow không làm chậm stable response.

Nếu candidate quá tải, drop shadow request thường an toàn hơn để ảnh hưởng đến request chính.

### 4.5. Đồng bộ và bất đồng bộ

Có thể gọi candidate đồng bộ rồi chờ kết quả, nhưng cách này thường tăng latency cho đường phục vụ. Shadow thường chạy bất đồng bộ:
1. Stable xử lý request.
2. Gateway trả response theo stable.
3. Bản sao được đưa vào queue.
4. Worker gọi candidate.
5. Output được ghi vào telemetry.

Cần bảo đảm queue và worker không tạo backpressure lên stable path.

## 5. Đánh giá gì trong Shadow mode?

Shadow không trực tiếp chứng minh business outcome tốt hơn, vì candidate chưa điều khiển hành động thực. Tuy vậy, nó giúp kiểm tra nhiều khía cạnh.

### 5.1. Prediction agreement

So sánh:
- Tỷ lệ hai model dự đoán cùng class.
- Chênh lệch probability hoặc score.
- Chênh lệch ranking.
- Tỷ lệ request candidate trả kết quả hợp lệ.
- Tỷ lệ candidate trả empty, NaN hoặc score ngoài miền.

Agreement cao không có nghĩa cả hai model đều đúng. Agreement thấp cũng không tự động là lỗi; candidate có thể thay đổi có chủ đích.

### 5.2. Chất lượng khi nhãn đã trưởng thành

Khi ground truth có sẵn, đánh giá trên cùng các request:
- ROC-AUC, Average Precision.
- Precision, recall, F1 tại threshold đã định.
- Log loss, Brier score nếu dùng xác suất.
- MAE, RMSE hoặc quantile loss cho regression.
- Business cost hoặc utility theo chính sách đã định.

Nhãn có thể đến sau nhiều giờ hoặc nhiều tuần. Phải liên kết label với request ID và định nghĩa label maturity trước khi tính metric.

### 5.3. Operational metrics

Theo dõi:
- Request success rate.
- Timeout và exception rate.
- p50, p95, p99 latency.
- Throughput.
- CPU/GPU/memory.
- Queue lag và dropped shadow requests.
- Feature retrieval latency và missing rate.
- Chi phí inference trên mỗi request.

Shadow candidate có thể tiêu tốn compute nhưng không tạo business value trực tiếp. Cần đặt ngân sách và giới hạn.

### 5.4. Phân tích khác biệt theo nhóm

Tính prediction agreement, error rate và metric theo:
- Nguồn traffic.
- Thiết bị hoặc nền tảng.
- Khu vực.
- Cohort khách hàng.
- Nhóm feature hoặc risk band.
- Thời gian trong ngày.

Chỉ so sánh nhóm có đủ support và tuân thủ chính sách dữ liệu. Metric trung bình có thể che giấu lỗi ở một nhóm nhỏ.

## 6. Giới hạn của Shadow evaluation

### 6.1. Candidate không quan sát được phản ứng của người dùng

Vì candidate không điều khiển response, shadow không đo được:
- Người dùng thay đổi hành vi khi nhận output mới.
- Tỷ lệ click hoặc conversion dưới candidate.
- Tác động của decision threshold mới lên quy trình review.
- Hiệu quả của một hành động can thiệp do candidate kích hoạt.

Muốn đo các tác động đó cần canary hoặc A/B test được thiết kế phù hợp.

### 6.2. Shadow không tự bảo đảm dữ liệu production sẽ ổn định

Một khoảng shadow ngắn có thể bỏ lỡ:
- Cao điểm theo mùa.
- Sự kiện bất thường.
- Nguồn traffic hiếm.
- Thay đổi hành vi sau một chiến dịch.
- Nhãn có độ trễ dài.

Chọn thời gian và sample coverage dựa trên chu kỳ vận hành, không chỉ dựa trên số giờ chạy.

### 6.3. Candidate có thể được đánh giá trong môi trường khác

Nếu shadow chạy trên phần cứng, runtime, feature cache hoặc network khác canary, latency đo được có thể không phản ánh deployment thật. Cần giữ môi trường gần production và ghi rõ các khác biệt.

### 6.4. Agreement không thay thế quality evaluation

Hai model có thể đồng ý 99% nhưng cùng mắc một lỗi hệ thống. Khi có label, phải đo metric độc lập. Khi chưa có label, chỉ nên kết luận về hành vi và vận hành, không tuyên bố candidate chính xác hơn.

## 7. Canary rollout hoạt động như thế nào?

### 7.1. Chuyển một phần traffic thật

Trong canary, một tỷ lệ request được route tới candidate và candidate response được sử dụng thật. Phần traffic còn lại tiếp tục dùng stable model.

Ví dụ các bước rollout minh họa:
- 1% traffic.
- 5%.
- 10%.
- 25%.
- 50%.
- 100%.

Đây không phải lịch bắt buộc. Tỷ lệ và thời gian giữ mỗi bước phụ thuộc traffic volume, mức độ rủi ro, độ trễ nhãn và mức độ quan trọng của hệ thống.

### 7.2. Giữ stable làm control

Ở mỗi stage, cần theo dõi stable và candidate trong cùng khoảng thời gian:
- Cùng metric definition.
- Cùng label maturity.
- Cùng cohort hoặc cách phân tầng.
- Cùng traffic source nếu có thể.
- Cùng thời điểm và điều kiện vận hành.

Nếu so sánh candidate ở giờ cao điểm với stable ở giờ thấp điểm, khác biệt có thể do traffic chứ không phải model.

### 7.3. Cohort assignment ổn định

Nếu cùng một khách hàng liên tục chuyển giữa stable và candidate, trải nghiệm và dữ liệu outcome có thể bị nhiễu. Có thể gán cohort ổn định theo entity ID hoặc session ID bằng hash có salt/version.

Chọn đơn vị gán phù hợp:
- User-level nếu outcome ở cấp người dùng.
- Account-level nếu nhiều user thuộc cùng account.
- Device-level nếu thiết bị là đơn vị vận hành.
- Request-level nếu request độc lập và không tạo carryover.

Không dùng thuộc tính nhạy cảm làm khóa phân nhóm nếu không có cơ sở hợp lệ.

### 7.4. Canary không nhất thiết là 1% ngẫu nhiên

Với traffic thấp, 1% có thể chỉ tạo vài request mỗi ngày. Với hệ thống rủi ro cao, có thể chọn cohort có kiểm soát hoặc dùng replay/shadow trước. Quan trọng là xác định rõ population nào được tiếp xúc với candidate và giới hạn tác động.

## 8. Thiết kế traffic routing

### 8.1. Routing theo tỷ lệ

Traffic router có thể dùng:
- Weighted routing ở gateway/service mesh.
- Feature flag.
- Model alias trong inference service.
- Stable hash assignment.
- Explicit allowlist cho nhóm nội bộ.

Routing phải có thể thay đổi nhanh mà không cần build lại toàn bộ ứng dụng.

### 8.2. Hash-based cohort

Ví dụ minh họa dùng hash để một entity luôn được gán cùng cohort trong cùng experiment version.

~~~python
import hashlib


def assign_to_canary(entity_id, canary_percent, experiment_key):
    if not 0 <= canary_percent <= 100:
        raise ValueError("canary_percent must be between 0 and 100")

    payload = f"{experiment_key}:{entity_id}".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    bucket = int(digest[:8], 16) % 10000

    return bucket < int(canary_percent * 100)


for customer_id in ["customer-101", "customer-202", "customer-303"]:
    use_candidate = assign_to_canary(
        entity_id=customer_id,
        canary_percent=5,
        experiment_key="churn-model-v4",
    )
    print(customer_id, "candidate" if use_candidate else "stable")
~~~

Cùng experiment key và entity ID sẽ tạo assignment ổn định. Khi bắt đầu một experiment mới, dùng key mới để tránh cohort cũ ảnh hưởng ngoài ý muốn.

### 8.3. Kiểm tra routing trước khi mở traffic

Trước rollout, xác minh:
- Tỷ lệ thực tế gần tỷ lệ cấu hình.
- Stable và candidate có version đúng.
- Cohort assignment ổn định.
- Request retry không đổi cohort ngoài ý muốn.
- Fallback hoạt động.
- Logs có model version.
- Không có request bị xử lý hai lần ở downstream.
- Có kill switch hoặc route về stable.

### 8.4. Tránh contamination

Nếu cùng entity xuất hiện trong nhiều cohort hoặc một user nhận output từ cả hai model trong cùng quy trình, outcome có thể bị ảnh hưởng chéo. Dùng assignment theo đúng đơn vị độc lập và xác định cách xử lý entity đã có lịch sử.

## 9. Các giai đoạn rollout có kiểm soát

Một quy trình tham khảo:

| Giai đoạn | Candidate traffic | Điều kiện chuyển bước |
| --- | ---: | --- |
| Pre-production | 0% | Offline checks, integration, load test đạt |
| Shadow | 0% response traffic | Output hợp lệ, chi phí và latency chấp nhận được |
| Canary 1 | 1% | Không vi phạm hard guardrails, đủ sample |
| Canary 2 | 5% | Quality/operational metrics ổn định |
| Canary 3 | 10–25% | Không có subgroup hoặc drift bất thường |
| Canary 4 | 50% | Bằng chứng đủ cho phần lớn traffic |
| Full rollout | 100% | Có quyết định go/no-go và rollback readiness |
| Post-rollout | 100% | Theo dõi tăng cường sau phát hành |

Các tỷ lệ trên là ví dụ. Một dịch vụ có volume thấp có thể cần giữ mỗi stage lâu hơn; một hệ thống có hậu quả nghiêm trọng có thể cần cohort nhỏ hơn và phê duyệt riêng.

### 9.1. Không tăng traffic chỉ vì hết thời gian

Mỗi stage nên có:
- Minimum observation duration.
- Minimum request/sample count.
- Label maturity requirement.
- Metric gates.
- Owner xác nhận.
- Điều kiện rollback.

Nếu chưa đủ dữ liệu, giữ nguyên stage hoặc kết luận chưa đủ bằng chứng. Không tự động tăng traffic chỉ vì timer đã hết.

### 9.2. Thời gian quan sát phải bao phủ chu kỳ

Với dịch vụ có traffic theo giờ/ngày, cần quan sát đủ chu kỳ liên quan. Với outcome chậm như default, churn hoặc refund, cần chờ nhãn trưởng thành hoặc dùng guardrails proxy đã định trước trong thời gian chờ.

### 9.3. Tăng dần nhưng có thể giảm hoặc dừng

Rollout không chỉ có chiều tăng. Khi phát hiện metric xấu:
- Giữ nguyên tỷ lệ để điều tra nếu chưa vi phạm hard threshold.
- Giảm tỷ lệ nếu tín hiệu rủi ro tăng.
- Dừng rollout khi dữ liệu chưa đủ hoặc metric không ổn định.
- Rollback ngay nếu có hard failure hoặc nguy cơ gây hại.

## 10. Metric và Guardrails cho Canary

### 10.1. Model quality metrics

Chọn metric theo mục tiêu:
- Classification: PR-AUC, ROC-AUC, precision, recall, F1, log loss.
- Regression: MAE, RMSE, quantile loss.
- Ranking: NDCG, MAP hoặc metric theo top-K.
- Probability: Brier score, log loss, calibration error.
- Business: loss avoided, review rate, conversion hoặc cost nếu có đo lường hợp lệ.

Phải xác định metric nào có nhãn tức thời và metric nào cần chờ outcome.

### 10.2. Operational guardrails

Ít nhất nên theo dõi:
- Error/exception rate.
- Timeout rate.
- p95/p99 latency.
- Throughput và saturation.
- CPU/GPU/memory.
- Feature missing/stale rate.
- Queue lag.
- Cost per request.
- Fallback rate.

Candidate có quality tốt hơn nhưng làm latency vượt SLO vẫn có thể không đủ điều kiện triển khai.

### 10.3. Business guardrails

Tùy sản phẩm, có thể theo dõi:
- False positive hoặc false negative ước lượng.
- Tỷ lệ chuyển review.
- Tỷ lệ giao dịch bị giữ.
- Tỷ lệ hủy hoặc hoàn tiền.
- Tỷ lệ khiếu nại.
- Tỷ lệ bỏ cuộc trong workflow.
- Tải vận hành của đội xử lý.

Không dùng metric proxy làm outcome thật nếu quan hệ giữa chúng chưa được xác minh.

### 10.4. Guardrail theo nhóm

Theo dõi metric cho các nhóm quan trọng:
- Coverage hoặc error rate.
- Precision/recall khi label đủ.
- Latency theo region/source.
- Feature missing rate.
- Prediction distribution.
- Review burden.

Nếu một nhóm có lỗi nghiêm trọng, metric tổng thể tốt không phải lý do để tiếp tục tăng traffic.

## 11. So sánh candidate và stable một cách công bằng

### 11.1. Paired comparison

Khi stable và candidate nhận cùng request trong shadow, có thể so sánh prediction trên cùng quan sát. Khi có label, tính metric trên cùng tập request có nhãn trưởng thành.

Paired comparison giúp giảm nhiễu do khác biệt giữa các mẫu, nhưng vẫn cần tính đến:
- Các request cùng user/group phụ thuộc.
- Label delay hoặc missing labels.
- Traffic selection.
- Model version và feature snapshot.

### 11.2. So sánh score và quyết định

Cần tách:
- Score/probability difference.
- Predicted label difference.
- Action difference tại threshold.
- Outcome difference sau hành động.

Hai model có thể có score khác nhưng cùng quyết định. Ngược lại, thay đổi nhỏ quanh threshold có thể làm tỷ lệ action thay đổi lớn.

### 11.3. Calibration và threshold

Nếu candidate được hiệu chỉnh xác suất khác stable, threshold cũ có thể không còn tương đương. Trước canary:
- Xác minh positive class và class order.
- Kiểm tra calibration.
- Xác định threshold theo chi phí.
- Đo action rate.
- Ghi calibrator version.

Không thay đồng thời model, calibrator, threshold và business policy mà không có kế hoạch phân tích riêng, vì khó xác định nguồn gây thay đổi.

### 11.4. Tránh kết luận sớm

Metric dao động mạnh khi sample nhỏ. Dùng confidence interval hoặc sequential monitoring có quy tắc phù hợp. Không liên tục xem p-value rồi dừng đúng lúc kết quả có lợi nếu không có thiết kế sequential đã định trước.

## 12. Delayed labels và đánh giá nhiều lớp thời gian

### 12.1. Hai loại tín hiệu

**Fast signals** có thể quan sát gần như ngay lập tức:
- Latency.
- Error rate.
- Feature availability.
- Prediction distribution.
- Action rate.

**Delayed signals** cần outcome:
- Fraud confirmed.
- Default.
- Churn.
- Refund.
- Customer retention.
- Human review result.

Fast signals giúp phát hiện lỗi vận hành, nhưng không thay thế quality metrics có nhãn.

### 12.2. Label maturity

Xác định thời điểm một outcome được xem là trưởng thành. Ví dụ churn chỉ được xác nhận sau 30 ngày không hoạt động; nếu đánh giá sau 5 ngày, nhiều nhãn chưa hoàn tất.

Không coi nhãn chưa có là negative. Theo dõi:
- Số mẫu đã mature.
- Tỷ lệ nhãn còn pending.
- Phân phối delay.
- Tỷ lệ missing outcome theo cohort.

### 12.3. Cohort-based evaluation

Gắn mỗi request vào cohort theo thời điểm phát sinh và model version. Khi label về sau, tính metric theo cohort gốc. Cách này tránh gán outcome cho model version hiện tại trong khi prediction được tạo bởi model cũ.

### 12.4. Tách monitoring khỏi kết luận nhân quả

Canary quan sát hệ thống trong điều kiện traffic thật. Nếu routing không ngẫu nhiên hoặc có spillover, chênh lệch business metric chưa chắc do model. Muốn kết luận tác động nhân quả, cần thiết kế phân nhóm và phân tích thử nghiệm phù hợp.

## 13. Điều kiện dừng và rollback

### 13.1. Hard rollback triggers

Một số tín hiệu có thể yêu cầu rollback ngay:
- Error rate vượt hard SLO.
- p99 latency vượt ngưỡng gây timeout dây chuyền.
- Candidate trả NaN/invalid output hàng loạt.
- Feature schema mismatch.
- Prediction service crash hoặc memory leak.
- Business action sai nghiêm trọng.
- Phát hiện rò rỉ dữ liệu hoặc vi phạm quyền truy cập.
- Một nhóm chịu tác động vượt ngưỡng rủi ro đã định.

Các ngưỡng phải được thiết lập theo hệ thống cụ thể và mức độ hậu quả.

### 13.2. Soft warning và pause

Không phải mọi metric xấu đều cần rollback ngay. Ví dụ:
- PR-AUC tạm thời thấp do label sample nhỏ.
- Prediction distribution thay đổi nhưng chưa có bằng chứng lỗi.
- Một subgroup có support thấp.
- Latency tăng nhẹ nhưng vẫn trong SLO.

Có thể pause rollout, giữ tỷ lệ hiện tại, thu thập thêm dữ liệu và điều tra.

### 13.3. Ngưỡng phải xác định trước

Một rollout plan cần ghi:
- Baseline window.
- Candidate window.
- Hard thresholds.
- Soft thresholds.
- Minimum sample count.
- Observation duration.
- Owner có quyền quyết định.
- Điều kiện resume.
- Điều kiện rollback.

Không điều chỉnh ngưỡng sau khi thấy kết quả chỉ để candidate vượt gate.

### 13.4. Ví dụ policy gate

Bảng dưới chỉ là ví dụ minh họa, không phải ngưỡng dùng chung:

| Metric | Gate ví dụ | Hành động |
| --- | --- | --- |
| Error rate | Tăng hơn 1 điểm phần trăm so với stable trong cửa sổ đủ mẫu | Pause hoặc rollback tùy mức |
| p99 latency | Vượt SLO trong 3 cửa sổ liên tiếp | Rollback |
| Invalid prediction | Trên 0,1% request | Rollback |
| Feature missing | Tăng hơn 2 điểm phần trăm | Pause và điều tra |
| Delayed quality metric | Giảm vượt ngưỡng đã đăng ký khi đủ nhãn | Không tăng traffic; xem xét rollback |
| Critical subgroup | Vi phạm hard safety/fairness guardrail | Dừng rollout |

Ngưỡng thực tế cần dựa trên SLO, baseline variance, sample size và chi phí sự cố.

## 14. Quy trình Rollback

### 14.1. Rollback là chuyển routing về phiên bản đã biết ổn định

Một rollback thông thường:
1. Dừng tăng traffic candidate.
2. Chuyển tỷ lệ candidate về 0%.
3. Route toàn bộ request về stable model.
4. Xác minh stable nhận traffic và trả kết quả hợp lệ.
5. Theo dõi error, latency, queue và downstream.
6. Giữ candidate artifact và logs để điều tra.
7. Thông báo incident owner và ghi thời điểm rollback.

Rollback routing nên thực hiện nhanh, có thể qua model alias hoặc feature flag.

### 14.2. Giữ sẵn phiên bản trước

Trước rollout, cần xác minh:
- Artifact stable vẫn tồn tại.
- Runtime tương thích.
- Model weights và tokenizer/preprocessor đủ.
- Feature schema được hỗ trợ.
- Dependency và container image còn khả dụng.
- Endpoint/alias có thể chuyển lại.
- Capacity stable đủ nhận toàn bộ traffic.

Không coi việc còn model file trong registry là đủ nếu runtime hoặc feature pipeline đã bị thay đổi.

### 14.3. Rollback không chỉ là đổi model file

Một prediction phụ thuộc vào nhiều thành phần:
- Model artifact.
- Feature transformation.
- Feature schema.
- Missing-value policy.
- Calibrator.
- Decision threshold.
- Runtime/library versions.
- Routing configuration.

Nếu chỉ rollback weights nhưng giữ preprocessing mới, stable có thể nhận input sai. Cần version hóa một release bundle hoặc manifest chứa các thành phần tương thích.

### 14.4. Rollback và schema migration

Nếu release mới thay đổi schema:
- Ưu tiên backward-compatible changes.
- Dùng expand-and-contract migration.
- Đọc được cả schema cũ và mới trong giai đoạn chuyển tiếp.
- Chỉ xóa field cũ sau khi rollback window kết thúc.
- Tránh migration không thể đảo ngược trong cùng lần phát hành model.

Nếu không thể rollback schema, cần một recovery plan khác và phải thử trước khi rollout.

### 14.5. Rollback và dữ liệu đã ghi

Nếu candidate đã tạo downstream writes hoặc business actions, route về model cũ không tự hoàn tác những hành động đó. Cần:
- Idempotency key.
- Audit trail.
- Compensation workflow nếu có thể.
- Xác định dữ liệu nào cần sửa.
- Không replay hành động có side effect mà không kiểm tra.

Shadow mode phải tránh vấn đề này bằng cách không thực thi action.

## 15. Fallback, Circuit Breaker và Fail-safe

### 15.1. Fallback model

Nếu candidate lỗi, có thể fallback về stable hoặc một heuristic đã kiểm chứng. Cần biết:
- Fallback có latency phù hợp không.
- Input schema có tương thích không.
- Fallback có đủ capacity không.
- Quyết định từ fallback có an toàn không.

### 15.2. Circuit breaker

Circuit breaker có thể ngừng gọi candidate khi error/timeout vượt ngưỡng:
- Closed: request đi tới candidate theo routing.
- Open: candidate bị ngắt, request về stable.
- Half-open: thử một lượng nhỏ request để xác minh candidate đã phục hồi.

Không để circuit breaker tự mở lại candidate vô hạn nếu chưa có kiểm tra hoặc phê duyệt.

### 15.3. Fail-open hay fail-closed

Lựa chọn phụ thuộc nghiệp vụ:
- Fail-open: nếu model không phản hồi, hệ thống tiếp tục bằng default/heuristic hoặc cho qua.
- Fail-closed: nếu model không phản hồi, hệ thống từ chối hoặc giữ giao dịch để review.

Ví dụ fraud prevention và hệ thống gợi ý nội dung có hậu quả khác nhau. Quy tắc fallback phải do risk owner xác định, không mặc định một hướng cho mọi sản phẩm.

## 16. Observability và Dashboard

### 16.1. Gắn version vào mọi prediction

Mỗi prediction event nên có:
- Request ID.
- Model version.
- Feature schema version.
- Preprocessing version.
- Calibrator/threshold version nếu có.
- Stable/candidate cohort.
- Shadow/canary stage.
- Prediction timestamp.
- Latency và status.
- Trace/correlation ID.

Dùng ID thay vì lưu raw sensitive features nếu không cần thiết.

### 16.2. Dashboard tối thiểu

Nên có các panel:
1. Traffic share theo model version.
2. Request success/error/timeout.
3. p50/p95/p99 latency.
4. Throughput và resource saturation.
5. Feature missing/stale rate.
6. Prediction distribution và action rate.
7. Shadow disagreement.
8. Quality metrics theo label maturity.
9. Metrics theo group/cohort.
10. Cost và queue lag.
11. Rollback/fallback events.

### 16.3. Alert phải có owner và hành động

Một alert hữu ích cần:
- Metric và threshold.
- Cửa sổ đo.
- Severity.
- Runbook link hoặc hướng xử lý.
- Người nhận.
- Điều kiện đóng alert.

Alert không có người xử lý hoặc không gắn hành động cụ thể dễ bị bỏ qua.

### 16.4. Theo dõi cả stable và candidate

Nếu chỉ dashboard candidate, không biết baseline có đang gặp vấn đề chung hay không. So sánh song song giúp phân biệt:
- Hệ thống downstream lỗi.
- Traffic thay đổi.
- Feature store lỗi.
- Candidate-specific regression.

## 17. Versioning và Release Manifest

Một release manifest nên mô tả đầy đủ bộ thành phần cần phát hành:

~~~yaml
release_id: churn-model-2026-12-15-v4
model:
  name: churn-risk
  version: 4.0.0
  artifact_digest: sha256:example-digest
preprocessing:
  version: 3.2.0
feature_schema:
  version: customer-features-v7
calibration:
  method: sigmoid
  version: calibration-v2
decision_policy:
  version: risk-threshold-v5
runtime:
  image_digest: sha256:runtime-example
traffic:
  stable_version: 3.4.1
  candidate_version: 4.0.0
  initial_candidate_percent: 1
rollback:
  target_version: 3.4.1
  enabled: true
~~~

Các digest trong ví dụ chỉ minh họa cấu trúc. Release thực tế phải dùng digest thật do artifact registry tạo ra.

Manifest giúp:
- Biết chính xác candidate đang chạy.
- Khôi phục đúng bundle.
- So sánh release.
- Điều tra regression.
- Tránh dùng nhầm calibrator hoặc schema.
- Kiểm toán lịch sử thay đổi.

## 18. Runbook cho Canary và Rollback

### 18.1. Trước rollout

- Xác nhận offline evaluation đạt.
- Kiểm tra artifact và manifest.
- Kiểm tra feature schema.
- Chạy integration/load test.
- Xác minh stable rollback target.
- Kiểm tra routing và kill switch.
- Thiết lập dashboard/alerts.
- Xác định owner và escalation.
- Chốt gates và thời gian quan sát.
- Kiểm tra quyền truy cập log và dữ liệu.

### 18.2. Khi canary đang chạy

- Kiểm tra traffic share thực tế.
- Theo dõi hard guardrails.
- So sánh stable/candidate trên cùng cửa sổ.
- Kiểm tra subgroup.
- Theo dõi feature freshness.
- Kiểm tra label maturity.
- Không tăng traffic nếu chưa đủ sample.
- Ghi mọi quyết định pause/resume.

### 18.3. Khi cần rollback

- Kích hoạt kill switch hoặc chuyển candidate weight về 0.
- Xác minh stable nhận toàn bộ traffic.
- Kiểm tra response và downstream health.
- Theo dõi fallback/error/latency sau rollback.
- Lưu logs và release manifest của candidate.
- Mở incident và chỉ định owner.
- Ghi thời gian phát hiện, thời gian rollback và phạm vi ảnh hưởng.
- Không xóa artifact candidate trước khi điều tra xong.

### 18.4. Sau rollback

- Xác định nguyên nhân gốc.
- Tái hiện lỗi bằng traffic replay hoặc test phù hợp.
- Bổ sung regression test.
- Sửa candidate và tạo version mới.
- Chạy lại offline/shadow trước lần canary tiếp theo.
- Chỉ resume khi điều kiện được phê duyệt.

## 19. Ví dụ mã giả cho quyết định rollout

Ví dụ dưới đây minh họa cách tách hard guardrail khỏi quality gate. Đây không phải controller production hoàn chỉnh; hệ thống thật cần xử lý cửa sổ thời gian, sample count, confidence interval, quyền phê duyệt và trạng thái routing.

~~~python
from dataclasses import dataclass


@dataclass
class CanaryMetrics:
    request_count: int
    error_rate: float
    p99_latency_ms: float
    invalid_prediction_rate: float
    feature_missing_rate: float
    quality_delta: float | None


@dataclass
class RolloutPolicy:
    min_requests: int
    max_error_rate: float
    max_p99_latency_ms: float
    max_invalid_prediction_rate: float
    max_feature_missing_rate: float
    min_quality_delta: float


def evaluate_canary(metrics, policy):
    hard_failures = []

    if metrics.error_rate > policy.max_error_rate:
        hard_failures.append("error_rate")

    if metrics.p99_latency_ms > policy.max_p99_latency_ms:
        hard_failures.append("p99_latency")

    if (
        metrics.invalid_prediction_rate
        > policy.max_invalid_prediction_rate
    ):
        hard_failures.append("invalid_prediction")

    if hard_failures:
        return {
            "decision": "ROLLBACK",
            "reasons": hard_failures,
        }

    if metrics.request_count < policy.min_requests:
        return {
            "decision": "HOLD",
            "reasons": ["insufficient_sample"],
        }

    if metrics.feature_missing_rate > policy.max_feature_missing_rate:
        return {
            "decision": "PAUSE",
            "reasons": ["feature_missing_rate"],
        }

    if metrics.quality_delta is None:
        return {
            "decision": "HOLD",
            "reasons": ["quality_label_not_mature"],
        }

    if metrics.quality_delta < policy.min_quality_delta:
        return {
            "decision": "HOLD",
            "reasons": ["quality_gate_not_met"],
        }

    return {
        "decision": "ELIGIBLE_TO_ADVANCE",
        "reasons": [],
    }


policy = RolloutPolicy(
    min_requests=10000,
    max_error_rate=0.01,
    max_p99_latency_ms=250,
    max_invalid_prediction_rate=0.001,
    max_feature_missing_rate=0.02,
    min_quality_delta=-0.005,
)

observed = CanaryMetrics(
    request_count=15000,
    error_rate=0.002,
    p99_latency_ms=180,
    invalid_prediction_rate=0.0,
    feature_missing_rate=0.008,
    quality_delta=0.003,
)

print(evaluate_canary(observed, policy))
~~~

### 19.1. Cách đọc

- Hard failures có thể kích hoạt rollback ngay.
- Chưa đủ request thì giữ stage, không tự tăng traffic.
- Feature missing tăng có thể yêu cầu pause và điều tra.
- Chưa có label trưởng thành thì chưa thể kết luận quality gate.
- ELIGIBLE_TO_ADVANCE chỉ có nghĩa đủ điều kiện xem xét bước tiếp theo; không tự động tăng traffic.

Trong ví dụ, quality_delta được quy ước sao cho số dương luôn biểu thị candidate tốt hơn stable. Nếu metric gốc càng thấp càng tốt (ví dụ MAE hoặc log loss), cần đảo chiều chênh lệch trước khi đưa vào gate để phép so sánh nhất quán.

### 19.2. Vì sao cần thêm kiểm soát trong production?

Controller thực tế cần:
- Metric aggregation theo cửa sổ.
- Minimum duration và sample size.
- Confidence interval hoặc sequential test phù hợp.
- Group-level gates.
- Manual approval cho release rủi ro cao.
- Idempotent routing update.
- Audit log.
- Circuit breaker.
- Rollback confirmation.
- Chống alert flapping và retry storm.

## 20. Các tình huống sự cố điển hình

| Tình huống | Dấu hiệu | Phản ứng ban đầu |
| --- | --- | --- |
| Feature schema mismatch | Candidate trả lỗi hoặc missing tăng | Pause/rollback, kiểm tra schema và preprocessing |
| Model artifact sai | Prediction bất thường hoặc load failure | Route về stable, xác minh digest |
| Latency tăng | p95/p99 vượt SLO | Giảm/rollback traffic, kiểm tra runtime và feature calls |
| GPU/CPU saturation | Queue lag, timeout tăng | Hạ candidate traffic, giới hạn concurrency |
| Candidate quá tự tin | Calibration/log loss xấu khi nhãn về | Không tăng traffic, kiểm tra calibrator và prevalence |
| Subgroup regression | Error hoặc action rate tăng ở nhóm | Pause, phân tích cohort và dữ liệu |
| Delayed label degradation | Outcome metric xấu sau vài tuần | Đánh giá cohort, giữ stable hoặc rollback theo policy |
| Stable không đủ capacity | Rollback gây saturation | Chuẩn bị capacity và load test rollback trước |
| Schema migration không tương thích | Stable không đọc được dữ liệu mới | Dừng rollout, dùng compatibility layer hoặc recovery plan |
| Shadow ảnh hưởng stable | Latency stable tăng khi mirror bật | Drop shadow traffic, tách resource và queue |

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng shadow output để quyết định user action | Shadow không còn là quan sát an toàn | Chỉ stable được điều khiển response trong shadow |
| Shadow tạo side effect | Gửi trùng thông báo hoặc ghi trùng dữ liệu | Tách prediction khỏi action, dùng read-only path |
| Mirror toàn bộ traffic không giới hạn | Tăng tải và làm hại stable | Sampling, queue bound, timeout và drop policy |
| So sánh hai model trên feature snapshot khác nhau | Không biết chênh lệch do model hay data | Dùng cùng request/feature snapshot |
| Coi prediction agreement là quality | Hai model có thể cùng sai | Đánh giá với label trưởng thành |
| Canary không có stable control | Khó phân biệt drift với candidate regression | Theo dõi stable và candidate song song |
| Chia cohort theo request khi outcome theo user | Spillover và đổi model liên tục | Gán theo đơn vị outcome phù hợp |
| Tăng traffic theo lịch cố định | Bỏ qua sample và guardrails | Chỉ advance khi đủ gate |
| Chỉ xem metric tổng thể | Che giấu subgroup regression | Audit theo group/cohort |
| Dùng metric proxy thay outcome mà không nêu rõ | Kết luận chất lượng sai | Tách fast signals và delayed labels |
| Không giữ rollback artifact | Không thể khôi phục nhanh | Giữ release bundle ổn định |
| Rollback model nhưng không rollback preprocessing | Input/output không tương thích | Version hóa bundle đầy đủ |
| Rollback sau schema migration không tương thích | Stable không chạy được | Expand-and-contract và thử rollback |
| Không diễn tập rollback | Runbook có thể không hoạt động | Game day và kiểm tra kill switch |
| Xóa candidate logs sau rollback | Mất bằng chứng điều tra | Giữ artifact, logs và manifest theo retention policy |

## 22. Checklist trước khi Canary

- [ ] Offline evaluation và data leakage audit đã đạt.
- [ ] Candidate artifact có version/digest.
- [ ] Preprocessing, feature schema, calibrator và threshold tương thích.
- [ ] Stable rollback target còn khả dụng.
- [ ] Stable đủ capacity nếu nhận lại 100% traffic.
- [ ] Shadow evaluation đã chạy đủ chu kỳ phù hợp.
- [ ] Candidate không tạo side effect trong shadow.
- [ ] Routing cohort ổn định và đúng đơn vị.
- [ ] Có kill switch và fallback đã thử.
- [ ] Hard/soft guardrails được xác định trước.
- [ ] Minimum sample, observation duration và label maturity được xác định.
- [ ] Dashboard theo model version và cohort đã sẵn sàng.
- [ ] Có metric quality, operational và subgroup.
- [ ] Log không chứa dữ liệu nhạy cảm không cần thiết.
- [ ] Owner, approver và incident channel được xác định.
- [ ] Runbook rollback đã được diễn tập.

## 23. Checklist sau Rollout hoặc Rollback

### Sau full rollout

- [ ] Traffic share candidate đạt mục tiêu.
- [ ] Error, latency và resource nằm trong SLO.
- [ ] Quality metrics được cập nhật khi labels mature.
- [ ] Group/segment metrics không có regression nghiêm trọng.
- [ ] Feature freshness và schema ổn định.
- [ ] Model, calibrator và threshold versions được ghi nhận.
- [ ] Stable artifact vẫn được giữ trong rollback window.
- [ ] Có lịch review sau phát hành.

### Sau rollback

- [ ] Candidate traffic về 0%.
- [ ] Stable nhận traffic và response hợp lệ.
- [ ] Downstream systems khỏe mạnh.
- [ ] Queue và retry không gây backlog.
- [ ] Business actions đã phát sinh được kiểm tra.
- [ ] Logs, traces, manifest và artifacts được lưu.
- [ ] Incident có owner và timeline.
- [ ] Root cause và regression test được ghi nhận.
- [ ] Candidate chỉ được phát hành lại qua một release mới có kiểm soát.

## 24. Bài tập tự luyện

### Bài 1 — Phân biệt Shadow và Canary

Một candidate nhận bản sao 20% request, tạo prediction nhưng không ảnh hưởng response. Sau đó nhóm route 5% user thật sang candidate.

1. Giai đoạn đầu là shadow hay canary?
2. Giai đoạn sau là gì?
3. Giai đoạn nào đo được tác động trực tiếp của candidate response?
4. Vì sao shadow không chứng minh business uplift?

### Bài 2 — Shadow gây tăng tải

Stable p99 latency tăng từ 120 ms lên 230 ms sau khi bật mirror traffic 100%. Candidate queue lag tăng liên tục.

1. Nêu hai nguyên nhân có thể.
2. Phản ứng an toàn ban đầu là gì?
3. Nêu ba cơ chế giảm ảnh hưởng lên stable.
4. Vì sao không nên đợi candidate hoàn tất mọi shadow request?

### Bài 3 — Chọn cohort

Một hệ thống có nhiều giao dịch cho cùng một tài khoản. Outcome được tính theo tài khoản trong 30 ngày.

1. Nên gán canary theo request hay account?
2. Vì sao assignment không ổn định có thể gây contamination?
3. Cần ghi những ID/version nào để nối outcome về đúng model?
4. Nếu account đã được gán stable, các request tiếp theo nên xử lý thế nào trong cùng experiment?

### Bài 4 — Canary gate

Một canary có:
- 20.000 request.
- Error rate 0,2%.
- p99 latency 180 ms, SLO 250 ms.
- Invalid prediction 0,02%.
- Feature missing 0,5%.
- Quality chưa có vì label chưa mature.

1. Có vi phạm hard guardrail nào nếu policy cho phép error tối đa 1%, invalid tối đa 0,1%?
2. Có thể kết luận quality tốt không?
3. Quyết định hợp lý là advance, hold hay rollback?
4. Cần chờ hoặc kiểm tra thêm điều gì?

### Bài 5 — Delayed labels

Candidate canary 10% trong 2 ngày. Fraud labels cần 14 ngày mới trưởng thành.

1. Vì sao không nên kết luận recall sau 2 ngày?
2. Có thể theo dõi những fast signals nào?
3. Làm sao gắn label về sau với model version đã tạo prediction?
4. Có thể tăng traffic chỉ dựa trên latency và error rate không?

### Bài 6 — Rollback bundle

Candidate dùng model v4, feature schema v7, preprocessing v3 và threshold v5. Stable dùng model v3, schema v6, preprocessing v2 và threshold v4. Sau rollback chỉ đổi model weights về v3 nhưng giữ schema v7.

1. Vì sao có thể lỗi?
2. Những thành phần nào cần rollback đồng bộ?
3. Expand-and-contract migration giúp gì?
4. Cần test gì trước khi rollout?

### Bài 7 — Viết quyết định rollout

Sau shadow:
- Candidate không có lỗi inference.
- p99 tăng 8% nhưng vẫn trong SLO.
- Prediction disagreement 12%.
- Offline quality tốt hơn baseline.
- Chưa có label production mature.

Viết một quyết định ngắn gồm:
1. Có đủ điều kiện vào canary không?
2. Cần giới hạn gì ở stage đầu?
3. Metric nào là hard guardrail?
4. Điều kiện nào phải đạt trước khi tăng traffic?

---

## 25. Đáp án tự đối chiếu

**Bài 1.**

- Giai đoạn đầu là shadow vì candidate nhận bản sao và không điều khiển response.
- Giai đoạn sau là canary vì một phần user thật nhận response từ candidate.
- Canary đo tác động trực tiếp hơn vì output candidate đi vào hành vi hệ thống.
- Shadow không quan sát phản ứng người dùng hoặc outcome do candidate action tạo ra.

**Bài 2.**

- Mirror có thể làm tăng inference compute, feature-store calls, network traffic hoặc queue contention; worker có thể chậm khiến backlog tăng.
- Giảm hoặc tắt shadow mirroring để bảo vệ stable path, đồng thời giữ log và điều tra.
- Sampling traffic, bounded queue/drop policy, concurrency limit, timeout riêng và resource isolation.
- Shadow không được phép làm chậm response stable; bỏ một số bản sao an toàn hơn làm suy giảm dịch vụ chính.

**Bài 3.**

- Nên gán theo account vì outcome và đơn vị độc lập nằm ở cấp account.
- Nếu request cùng account đi qua model khác nhau, hành vi và outcome có thể bị trộn; phân tích không còn rõ exposure.
- Ghi account/cohort ID, request ID, model version, feature schema, prediction timestamp và experiment key.
- Giữ account trong cohort đã gán cho toàn bộ thời gian experiment, trừ khi protocol định nghĩa khác.

**Bài 4.**

- Error 0,2% nhỏ hơn 1%; invalid 0,02% nhỏ hơn 0,1%; p99 180 ms nhỏ hơn SLO 250 ms. Không có hard violation theo các ngưỡng đã nêu.
- Không. Quality chưa có nhãn trưởng thành nên chưa thể kết luận.
- HOLD: giữ stage và không tăng traffic cho tới khi đủ sample/label hoặc đạt quality gate đã định trước.
- Kiểm tra label maturity, feature missing, subgroup, thời gian quan sát và confidence interval khi quality metric có dữ liệu.

**Bài 5.**

- Nhiều fraud cases chưa được xác nhận nên recall tính từ nhãn chưa đầy đủ có thể bị sai.
- Error, latency, timeout, feature missing, prediction distribution, action rate, resource và queue lag.
- Gắn request ID và model version vào prediction event; khi label về, join với event/cohort ban đầu.
- Không nên tăng chỉ dựa trên operational metrics nếu quality là gate bắt buộc. Có thể giữ hoặc tăng theo policy rủi ro đã định trước, nhưng phải nói rõ chưa có bằng chứng quality.

**Bài 6.**

- Model v3 có thể mong schema v6 hoặc preprocessing v2; schema v7 có thể thiếu/đổi đơn vị/thay semantics.
- Model, preprocessing, feature schema, calibrator, threshold, runtime và routing config phải khớp thành một release bundle.
- Expand-and-contract giữ tương thích ngược trong thời gian chuyển tiếp để phiên bản cũ vẫn đọc được schema.
- Test load artifact, schema contract, prediction parity, integration, capacity và rollback end-to-end.

**Bài 7.**

Một quyết định hợp lý:

“Candidate đủ điều kiện xem xét canary nhỏ vì shadow không phát hiện lỗi inference và p99 vẫn trong SLO, nhưng chưa có nhãn production trưởng thành để xác nhận chất lượng. Bắt đầu ở 1% traffic theo cohort ổn định, giới hạn concurrency và theo dõi error, timeout, p99, invalid output, feature missing cùng subgroup. Không tăng traffic nếu hard guardrail vi phạm hoặc quality metric chưa đủ dữ liệu theo protocol. Chỉ chuyển bước sau khi sample/observation window đạt yêu cầu và quality trên nhãn mature không kém baseline vượt ngưỡng đã định.”

## 26. Ghi nhớ

- **Shadow evaluation** chạy candidate trên bản sao request, không để candidate điều khiển response hoặc tạo side effect.
- Shadow giúp kiểm tra hành vi, output, latency, resource và prediction disagreement trong traffic thực.
- Shadow không thay thế quality evaluation có nhãn và không đo trực tiếp phản ứng người dùng.
- **Canary rollout** chuyển một phần traffic thật sang candidate trong khi stable tiếp tục phục vụ phần còn lại.
- Cohort assignment phải ổn định theo đơn vị phù hợp với outcome để giảm contamination.
- Tăng traffic theo gate, sample size và thời gian quan sát; không chỉ theo lịch.
- Theo dõi model quality, operational SLO, business guardrails và subgroup metrics.
- Phân biệt fast signals với delayed labels; không coi label chưa trưởng thành là negative.
- Đặt hard rollback triggers, soft warnings, owner và runbook trước khi rollout.
- Rollback phải khôi phục cả model, preprocessing, feature schema, calibrator, threshold và routing config tương thích.
- Giữ stable artifact và capacity đủ để nhận lại toàn bộ traffic.
- Diễn tập rollback, lưu audit trail và điều tra nguyên nhân trước khi phát hành candidate mới.

Triển khai mô hình an toàn là một chuỗi quyết định có thể quan sát và đảo ngược. Shadow giúp phát hiện khác biệt mà không thay đổi response; canary giới hạn phạm vi người dùng chịu tác động; rollback khôi phục phiên bản ổn định khi guardrail bị vi phạm. Ba bước chỉ có ý nghĩa khi dữ liệu, metric, routing, version và trách nhiệm vận hành được ghi nhận rõ ràng.
