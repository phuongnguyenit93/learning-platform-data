# Giám sát latency, lỗi pipeline và tỷ lệ từ chối dự đoán

Sau khi một mô hình học máy được triển khai, việc theo dõi metric trên tập test không đủ để biết hệ thống đang hoạt động tốt hay không. Dịch vụ có thể trả kết quả đúng về mặt mô hình nhưng quá chậm, pipeline tiền xử lý có thể lỗi ở một nhóm đầu vào, hoặc mô hình có thể từ chối quá nhiều trường hợp vì độ tin cậy thấp. Nếu chỉ quan sát tỷ lệ HTTP 200, những vấn đề này dễ bị bỏ sót.

Giám sát vận hành cần kết hợp ba nhóm tín hiệu: **latency** cho biết hệ thống phản hồi nhanh hay chậm; **pipeline errors** cho biết lỗi phát sinh ở bước nào và ảnh hưởng bao nhiêu request; **prediction rejection rate** cho biết tỷ lệ trường hợp mô hình chủ động không đưa ra quyết định tự động. Tỷ lệ từ chối dự đoán là một tín hiệu chất lượng và chính sách quyết định, không mặc nhiên là lỗi máy chủ.

Bài học thuộc chương **Triển khai mô hình** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Giám sát đúng ba nhóm tín hiệu giúp phát hiện suy giảm sớm, định vị bottleneck, duy trì chất lượng dịch vụ và quyết định khi nào cần chuyển trường hợp khó sang người hoặc quy trình dự phòng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt giám sát hạ tầng, giám sát pipeline và giám sát hành vi dự đoán.
2. Định nghĩa latency end-to-end và latency theo từng giai đoạn.
3. Đọc p50, p95, p99 và hiểu vì sao trung bình không đủ.
4. Xây dựng SLI/SLO cho latency, tỷ lệ lỗi và khả năng xử lý request.
5. Phân loại lỗi theo giai đoạn: input, preprocessing, model, postprocessing và dependency.
6. Phân biệt lỗi kỹ thuật với quyết định từ chối dự đoán (abstention).
7. Tính rejection rate, coverage và selective risk.
8. Theo dõi rejection theo nhóm, phiên bản mô hình và mức độ tin cậy.
9. Thiết kế log, metric và trace có thể liên kết nhưng không làm lộ dữ liệu nhạy cảm.
10. Thiết lập cảnh báo dựa trên ngưỡng, baseline và xu hướng.
11. Chọn retry, timeout, fallback, backpressure và circuit breaker phù hợp.
12. Xây dựng quy trình phản ứng sự cố và kiểm tra sau triển khai.

## 2. Ba lớp cần quan sát

Một dịch vụ dự đoán có thể được nhìn theo ba lớp:

| Lớp | Câu hỏi chính | Ví dụ tín hiệu |
| --- | --- | --- |
| Hạ tầng và serving | Dịch vụ có sẵn sàng và đủ tài nguyên không? | CPU, RAM, GPU, queue depth, restart, HTTP status |
| Pipeline | Request đi qua các bước có thành công không? | validation error, feature error, timeout, model exception |
| Hành vi mô hình | Mô hình đưa ra quyết định có hữu ích không? | confidence, rejection rate, score distribution, delayed label metrics |

Ba lớp liên quan nhưng không thay thế nhau. CPU thấp không chứng minh mô hình dự đoán tốt. HTTP 200 không chứng minh pipeline tạo feature đúng. Rejection rate tăng có thể do dữ liệu đầu vào thay đổi, threshold được cấu hình khác hoặc một thành phần upstream bị lỗi.

## 3. Kiến trúc pipeline suy luận

Một request dự đoán thường đi qua các bước:

1. Nhận request và xác thực danh tính.
2. Parse payload và kiểm tra schema.
3. Làm sạch, chuẩn hóa hoặc chuyển đổi đầu vào.
4. Lấy feature từ feature store hoặc tính feature tại chỗ.
5. Chạy mô hình.
6. Hiệu chỉnh xác suất, áp dụng threshold hoặc chính sách từ chối.
7. Biến đổi kết quả thành response.
8. Ghi log, metric và trace.

Pipeline có thể gọi thêm database, feature store, object storage hoặc dịch vụ bên ngoài. Mỗi dependency tạo ra một điểm có thể tăng latency hoặc phát sinh lỗi. Vì vậy, cần đo thời gian và trạng thái ở từng bước thay vì chỉ đo toàn request.

## 4. Định nghĩa latency

Latency end-to-end là thời gian từ lúc hệ thống nhận request đến lúc response sẵn sàng được gửi cho caller. Cần thống nhất mốc bắt đầu và kết thúc, ví dụ:

\[
L_{e2e}=t_{response\_ready}-t_{request\_accepted}.
\]

Latency tổng có thể gồm:

\[
L_{e2e}=L_{queue}+L_{parse}+L_{feature}
+L_{model}+L_{policy}+L_{serialize}+L_{network}.
\]

Đây là phân rã khái niệm. Một số giai đoạn có thể chạy song song hoặc chồng lấp; khi đó tổng các span không nhất thiết bằng wall-clock end-to-end. Cần định nghĩa rõ span nào được cộng và span nào là thời gian con.

Không nhầm latency với throughput. Latency đo thời gian của một request; throughput đo số request hoặc đơn vị công việc xử lý được trong một khoảng thời gian.

## 5. Percentile latency: p50, p95 và p99

Latency thường có phân phối lệch phải: phần lớn request nhanh nhưng một số ít request rất chậm. Mean có thể che giấu đuôi phân phối.

- **p50:** một nửa request hoàn thành không quá thời gian này; gần với trải nghiệm điển hình.
- **p95:** 95% request hoàn thành không quá thời gian này; hữu ích để theo dõi tail latency.
- **p99:** 99% request hoàn thành không quá thời gian này; nhạy với các trường hợp chậm hiếm gặp.

Ví dụ, p50 = 35 ms, p95 = 180 ms và p99 = 900 ms cho thấy đa số request khá nhanh nhưng một nhóm nhỏ bị chậm nghiêm trọng. Báo cáo nên nêu cửa sổ đo, số lượng request và cách tính percentile.

Không gộp histogram từ các worker bằng cách lấy trung bình các percentile riêng lẻ. Hãy dùng histogram buckets có thể tổng hợp hoặc raw observations phù hợp để tính percentile trên phân phối kết hợp.

## 6. Đặt SLI và SLO cho dịch vụ dự đoán

Service Level Indicator (SLI) là chỉ số đo trải nghiệm hoặc độ tin cậy. Service Level Objective (SLO) là mục tiêu nội bộ cho SLI trong một cửa sổ thời gian.

Ví dụ một dịch vụ online có thể chọn:

| SLI | Ví dụ SLO minh họa | Cách diễn giải |
| --- | --- | --- |
| Request latency | p95 dưới 200 ms | 95% request trong cửa sổ nằm dưới ngưỡng |
| Availability | 99,9% request hợp lệ được xử lý | Không tính request bị caller gửi sai schema nếu chính sách đã định nghĩa rõ |
| Pipeline success | 99,5% request hợp lệ hoàn thành pipeline | Theo dõi lỗi nội bộ và dependency |
| Prediction availability | 98% request có kết quả hoặc trạng thái abstain hợp lệ | Abstain được ghi nhận riêng, không tự tính là lỗi kỹ thuật |

Các con số trên chỉ là ví dụ. SLO thực tế phải dựa trên nhu cầu sản phẩm, chi phí vi phạm, tải dự kiến và khả năng vận hành. Cần định nghĩa rõ mẫu số: tất cả request, request hợp lệ hay chỉ request đã đến bước dự đoán.

## 7. Đo latency theo từng giai đoạn

Đo riêng các span giúp định vị bottleneck:

- Request parsing và schema validation.
- Feature retrieval, database query và feature computation.
- Queue wait và batch formation.
- Model inference.
- Calibration, thresholding và rejection policy.
- Serialization và response transmission.

Nếu end-to-end latency tăng nhưng model inference span ổn định, nguyên nhân có thể nằm ở queue, feature store hoặc serialization. Nếu chỉ model span tăng, cần xem model version, batch size, phần cứng và input shape.

Các span phải dùng clock phù hợp và cùng quy ước đo. Với các bước chạy bất đồng bộ trên GPU, thời gian gọi hàm có thể chỉ phản ánh enqueue; cần đồng bộ hoặc dùng event/profiler phù hợp nếu muốn đo thời gian thực thi thiết bị.

## 8. Pipeline errors và phân loại lỗi

Nên phân loại lỗi theo nguyên nhân và giai đoạn thay vì gom tất cả thành “prediction failed”.

| Nhóm lỗi | Ví dụ | Hành vi xử lý |
| --- | --- | --- |
| Input/client | JSON sai, thiếu field, kiểu dữ liệu sai | Trả lỗi 4xx có thông tin sửa request |
| Validation | Giá trị ngoài miền, schema version không hỗ trợ | Từ chối request có kiểm soát |
| Feature pipeline | Feature store timeout, feature thiếu | Retry có giới hạn hoặc fallback đã kiểm chứng |
| Model runtime | Model chưa load, lỗi tensor shape, CUDA OOM | Báo lỗi nội bộ, cô lập và cảnh báo |
| Policy/postprocess | Threshold config lỗi, mapping nhãn thiếu | Không phát hành quyết định sai; dùng fallback an toàn |
| Dependency/infra | Database, mạng, queue hoặc worker unavailable | Timeout, circuit breaker và phục hồi |
| Serialization/response | Kết quả không encode được | Ghi trace và trả lỗi server có correlation ID |

Một request bị từ chối do payload sai là lỗi đầu vào. Một request hợp lệ nhưng mô hình trả abstain theo chính sách là một kết quả nghiệp vụ khác. Phải giữ hai trường hợp riêng trong metric và báo cáo.

## 9. Error rate và cách tính

Định nghĩa error rate cần nói rõ loại request và loại lỗi:

\[
ErrorRate=\frac{N_{failed\_requests}}{N_{eligible\_requests}}.
\]

Có thể theo dõi riêng:

- Client error rate: request không hợp lệ hoặc không được phép.
- Pipeline failure rate: request hợp lệ nhưng pipeline không hoàn thành.
- Model execution error rate: lỗi trong model runtime.
- Dependency error rate: lỗi từ dịch vụ phụ thuộc.
- Timeout rate: request vượt deadline.
- Retry rate: tỷ lệ request cần retry.

Không đưa abstention vào pipeline failure rate nếu mô hình đã trả một trạng thái từ chối hợp lệ theo thiết kế. Tuy nhiên, rejection rate vẫn cần metric và SLO riêng nếu quyết định từ chối ảnh hưởng trải nghiệm sản phẩm.

## 10. Tỷ lệ từ chối dự đoán là gì?

Tỷ lệ từ chối dự đoán (prediction rejection rate hoặc abstention rate) là tỷ lệ request mà hệ thống không phát hành một nhãn quyết định tự động cuối cùng vì chính sách yêu cầu chuyển sang người, quy trình khác hoặc thu thập thêm thông tin.

Một mô hình có thể từ chối khi:

- Confidence thấp hơn ngưỡng.
- Khoảng cách giữa hai lớp đứng đầu quá nhỏ.
- Đầu vào nằm ngoài vùng dữ liệu đã biết.
- Feature quan trọng bị thiếu hoặc không đáng tin.
- Mẫu bị phát hiện là out-of-distribution.
- Quy tắc nghiệp vụ yêu cầu human review với trường hợp rủi ro cao.

Abstention là một hành động có chủ đích. Nó có thể giúp giảm lỗi tự động nhưng làm tăng số trường hợp cần xử lý thủ công. Do đó, cần xem đồng thời tỷ lệ từ chối, chất lượng trên các trường hợp được chấp nhận và tải của quy trình human review.

## 11. Rejection rate, coverage và selective risk

Giả sử trong một cửa sổ có N request hợp lệ đi đến bước ra quyết định; hệ thống chấp nhận tự động A request và từ chối R request, với N = A + R.

\[
RejectionRate=\frac{R}{N},
\qquad
Coverage=\frac{A}{N}=1-RejectionRate.
\]

Coverage ở đây là tỷ lệ request mà mô hình đưa ra quyết định tự động. Nó khác conformal prediction coverage đã học trong bài về prediction sets.

Khi có nhãn thật cho các trường hợp được chấp nhận, selective risk là tỷ lệ lỗi trên tập đã được mô hình chấp nhận:

\[
SelectiveRisk=
\frac{N_{errors\ among\ accepted}}{N_{accepted}}.
\]

Một hệ thống có thể giảm selective risk bằng cách từ chối nhiều trường hợp hơn. Vì vậy, chỉ báo accuracy trên các trường hợp được chấp nhận có thể gây hiểu nhầm nếu không báo rejection rate hoặc coverage cùng lúc.

## 12. Chính sách từ chối và threshold

Một chính sách đơn giản với phân loại nhị phân:

\[
\hat y =
\begin{cases}
1, & p(y=1\mid x)\geq t_1,\\
0, & p(y=1\mid x)\leq t_0,\\
abstain, & t_0 < p(y=1\mid x) < t_1.
\end{cases}
\]

Với t0 nhỏ hơn t1, vùng giữa là vùng không chắc chắn. Có thể chuyển các trường hợp trong vùng này sang chuyên gia hoặc một quy trình bổ sung.

Threshold không nên được chọn tùy ý chỉ vì confidence thấp. Cần xét:

- Chi phí false positive và false negative.
- Năng lực xử lý thủ công.
- Calibration của xác suất.
- Tỷ lệ và loại dữ liệu dự kiến.
- Rủi ro theo từng nhóm và yêu cầu pháp lý/nghiệp vụ.

Nếu xác suất chưa calibration, giá trị 0,8 không nhất thiết tương ứng với khoảng 80% dự đoán đúng trong nhóm có score đó.

## 13. Theo dõi rejection rate theo nhóm

Tỷ lệ từ chối tổng thể có thể che giấu khác biệt giữa các nhóm. Ví dụ, hệ thống từ chối 4% tổng request nhưng từ chối 18% request từ một khu vực hoặc nhóm thiết bị nhất định.

Nên phân tích:

- Rejection rate theo nhóm sản phẩm, khu vực, kênh, loại thiết bị hoặc nhóm nghiệp vụ.
- Rejection rate theo model version và policy version.
- Rejection rate theo loại lý do: confidence thấp, missing feature, OOD hoặc rule.
- Tỷ lệ chuyển human review và thời gian xử lý của nhóm đó.
- Selective risk trên các mẫu đã được chấp nhận theo nhóm, khi có nhãn.

Không tự động kết luận phân biệt đối xử chỉ từ chênh lệch rejection. Nhưng chênh lệch lớn là tín hiệu cần điều tra dữ liệu, calibration, feature quality, threshold và tác động thực tế. Cần bảo vệ dữ liệu nhạy cảm và tuân thủ quy định khi phân tích nhóm.

## 14. Theo dõi confidence và calibration

Confidence distribution giúp biết mô hình đang tự tin hơn hay kém tự tin hơn theo thời gian. Có thể theo dõi:

- Histogram hoặc quantile của confidence.
- Tỷ lệ score dưới/ngang/vượt các ngưỡng quyết định.
- Calibration curve theo cửa sổ thời gian.
- Brier score hoặc log loss khi đã có nhãn.
- Chênh lệch calibration theo nhóm.

Confidence cao không đồng nghĩa đúng. Một mô hình có thể tự tin sai khi dữ liệu drift hoặc preprocessing lỗi. Nếu confidence distribution thay đổi đột ngột, cần kiểm tra nguồn dữ liệu, model version, feature pipeline và policy configuration.

## 15. Data drift, concept drift và liên hệ với lỗi vận hành

Data drift là thay đổi phân phối đầu vào. Concept drift là thay đổi quan hệ giữa đầu vào và nhãn hoặc kết quả mục tiêu. Hai loại drift có thể làm latency, error rate hoặc rejection rate thay đổi gián tiếp.

Ví dụ:

- Feature mới có nhiều giá trị thiếu khiến preprocessing chậm hoặc lỗi.
- Chuỗi đầu vào dài hơn làm inference latency tăng.
- Nhóm request mới nằm ngoài vùng huấn luyện làm rejection tăng.
- Quan hệ giữa feature và nhãn thay đổi khiến selective risk tăng dù latency ổn định.

Giám sát drift cần kết hợp với chất lượng mô hình khi nhãn đến trễ. Không nên xem PSI hoặc một chỉ số phân phối là bằng chứng duy nhất rằng mô hình đã suy giảm; cần xem dữ liệu, nhãn, lỗi và tác động sản phẩm.

## 16. Logging, metrics và tracing

Ba tín hiệu quan sát có vai trò khác nhau:

- **Metrics:** chuỗi số theo thời gian để tổng hợp xu hướng, tỷ lệ và percentile.
- **Logs:** sự kiện chi tiết để điều tra một request hoặc lỗi.
- **Traces:** các span liên kết cho thấy request đi qua thành phần nào và mất thời gian ở đâu.

Nên dùng correlation ID hoặc trace ID xuyên suốt gateway, feature service, model server và postprocessor. Không dùng dữ liệu nhận dạng cá nhân làm label metric vì tạo cardinality cao và có thể vi phạm quyền riêng tư.

Log nên có timestamp UTC, request/trace ID, model version, pipeline version, policy version, stage, outcome, error code và thời gian xử lý. Chỉ lưu feature hoặc payload khi có căn cứ pháp lý, kiểm soát truy cập, masking và thời hạn lưu phù hợp.

## 17. Metric và dashboard tối thiểu

Một dashboard vận hành nên có:

| Nhóm | Metric gợi ý |
| --- | --- |
| Traffic | requests/sec, số request theo endpoint và model version |
| Latency | p50/p95/p99 end-to-end và theo stage |
| Reliability | success rate, pipeline failure rate, timeout rate |
| Dependency | feature store latency/error, queue wait, database latency |
| Resources | CPU, RAM, GPU utilization, VRAM, worker count |
| Model decisions | prediction count, rejection rate, reason distribution |
| Quality | confidence distribution, delayed-label error, selective risk |
| Human review | queue depth, wait time, completion rate |

Dashboard cần có filter theo environment, service, model version và region. Dùng cùng định nghĩa metric giữa dashboard và alert để tránh mỗi nhóm hiểu mẫu số khác nhau.

## 18. Alerting và phát hiện bất thường

Alert cần gắn với hành động cụ thể. Ví dụ:

- p95 latency vượt SLO trong nhiều cửa sổ liên tiếp.
- Pipeline failure rate tăng đột ngột.
- Timeout hoặc dependency errors tăng.
- Rejection rate vượt dải baseline đã xác định.
- Một rejection reason hoặc subgroup có thay đổi lớn.
- Human review queue vượt năng lực xử lý.
- CPU/VRAM gần giới hạn gây nguy cơ OOM hoặc queue growth.

Tránh alert trên một điểm dữ liệu đơn lẻ nếu metric biến động tự nhiên. Có thể dùng rolling window, burn rate của error budget, ngưỡng tối thiểu về số request và so sánh với baseline theo giờ/ngày. Cần phân biệt cảnh báo cần người xử lý ngay với cảnh báo thông tin.

## 19. Timeout, retry và backpressure

Timeout giới hạn thời gian một request được phép chiếm tài nguyên. Deadline nên được truyền xuyên các service và chia ngân sách cho từng bước. Nếu tổng deadline là 500 ms, không nên để một dependency tự retry nhiều lần khiến toàn request vượt xa giới hạn.

Retry chỉ phù hợp với lỗi tạm thời và thao tác an toàn để lặp lại. Dùng exponential backoff cùng jitter, giới hạn số lần thử và giữ idempotency key cho thao tác có side effect. Retry không sửa được lỗi dữ liệu hoặc schema.

Backpressure giới hạn tốc độ nhận việc khi queue hoặc worker quá tải. Có thể từ chối sớm, xếp hàng có giới hạn hoặc giảm concurrency. Không để queue tăng vô hạn vì điều đó làm p99 latency tăng và tiêu thụ bộ nhớ.

## 20. Fallback và circuit breaker

Fallback là hành vi dự phòng khi thành phần chính không sẵn sàng hoặc không thể đưa ra quyết định:

- Chuyển sang model version ổn định trước đó.
- Dùng rule-based baseline đã được phê duyệt.
- Chuyển request sang human review.
- Trả trạng thái tạm thời không có quyết định.

Không fallback sang mô hình cũ nếu feature schema hoặc semantics đã thay đổi mà không tương thích. Mọi fallback phải có policy, metric và log riêng.

Circuit breaker ngăn tiếp tục gọi một dependency đang lỗi liên tục. Nó thường có trạng thái closed, open và half-open để thử phục hồi. Cần giới hạn thời gian open, số probe và hành vi khi breaker mở.

## 21. Ví dụ Python: đo latency theo stage và phân loại lỗi

Ví dụ dưới đây minh họa cách đo thời gian từng stage và ghi lỗi theo stage. Trong hệ thống thật, metrics nên được gửi tới backend như Prometheus/OpenTelemetry thay vì chỉ in ra log.

~~~python
import time
from collections import defaultdict

stage_latency_seconds = defaultdict(list)
stage_error_count = defaultdict(int)

def run_stage(stage_name, operation):
    started = time.perf_counter()
    try:
        result = operation()
        return result
    except Exception:
        stage_error_count[stage_name] += 1
        raise
    finally:
        elapsed = time.perf_counter() - started
        stage_latency_seconds[stage_name].append(elapsed)

def predict_request(payload):
    validated = run_stage(
        "validation",
        lambda: validate_payload(payload),
    )
    features = run_stage(
        "feature_pipeline",
        lambda: build_features(validated),
    )
    scores = run_stage(
        "model_inference",
        lambda: model_predict(features),
    )
    decision = run_stage(
        "decision_policy",
        lambda: apply_policy(scores),
    )
    return decision
~~~

Đoạn ví dụ giữ danh sách thời gian trong bộ nhớ để minh họa. Trong production, cần dùng histogram thay vì lưu vô hạn mọi quan sát, gắn stage với trace ID trong trace backend và phân loại exception theo mã lỗi ổn định. Không ghi toàn bộ payload vào exception log.

## 22. Ví dụ Python: rejection rate và selective risk

Ví dụ sau tính coverage, rejection rate và selective risk từ xác suất dự đoán và nhãn thật. Threshold và quy tắc từ chối cần được chọn trên validation trước khi dùng trên test hoặc dữ liệu vận hành.

~~~python
import numpy as np
from sklearn.metrics import accuracy_score

def evaluate_with_abstention(y_true, probabilities, threshold=0.60):
    probabilities = np.asarray(probabilities)
    y_true = np.asarray(y_true)

    confidence = probabilities.max(axis=1)
    accepted = confidence >= threshold
    rejected = ~accepted

    predicted = probabilities.argmax(axis=1)
    coverage = accepted.mean()
    rejection_rate = rejected.mean()

    if accepted.any():
        selective_risk = 1.0 - accuracy_score(
            y_true[accepted],
            predicted[accepted],
        )
    else:
        selective_risk = np.nan

    return {
        "coverage": float(coverage),
        "rejection_rate": float(rejection_rate),
        "selective_risk": float(selective_risk),
        "accepted_count": int(accepted.sum()),
        "rejected_count": int(rejected.sum()),
    }
~~~

Đây là chính sách minh họa cho phân loại nhiều lớp dựa trên maximum class probability. Nó giả định confidence có ý nghĩa và threshold đã được chọn hợp lệ. Với xác suất chưa calibration hoặc chi phí lớp không cân xứng, cần chọn policy phù hợp hơn. Khi accepted_count bằng 0, selective risk không xác định và phải báo riêng thay vì gán bằng 0.

## 23. Ví dụ Python: endpoint có trạng thái abstain rõ ràng

Một API nên phân biệt dự đoán được chấp nhận, abstain và lỗi kỹ thuật. Ví dụ logic thuần Python:

~~~python
def serve_prediction(payload, model, threshold=0.60):
    try:
        validated = validate_payload(payload)
        features = build_features(validated)
        probabilities = model.predict_proba(features)[0]
    except InvalidInputError as exc:
        return {
            "status": "invalid_input",
            "error_code": "INPUT_SCHEMA_INVALID",
        }
    except FeatureServiceUnavailable:
        return {
            "status": "unavailable",
            "error_code": "FEATURE_SERVICE_UNAVAILABLE",
        }
    except Exception:
        # Ghi exception chi tiết ở server với trace ID; không trả stack trace.
        return {
            "status": "error",
            "error_code": "PREDICTION_PIPELINE_FAILED",
        }

    confidence = float(max(probabilities))
    if confidence < threshold:
        return {
            "status": "abstained",
            "reason": "LOW_CONFIDENCE",
            "confidence": confidence,
        }

    return {
        "status": "predicted",
        "label": int(probabilities.argmax()),
        "confidence": confidence,
    }
~~~

Các exception tùy chỉnh trong ví dụ cần được định nghĩa trong ứng dụng. API thật nên thêm request ID, model/policy version và schema version; chỉ trả thông tin lỗi đủ cho caller xử lý, còn chi tiết nội bộ lưu trong log có kiểm soát. Abstain không nên trả cùng error code với model crash.

## 24. Điều tra sự cố và lỗi thường gặp

### 24.1. Quy trình điều tra

1. Xác định thời điểm bắt đầu và phạm vi ảnh hưởng.
2. Kiểm tra traffic, p50/p95/p99 latency, timeout và error rate.
3. So sánh theo endpoint, model version, region và pipeline stage.
4. Dùng trace để tìm span chậm hoặc dependency lỗi.
5. Kiểm tra rejection rate, confidence distribution và reason code.
6. Đối chiếu thay đổi gần đây: model, feature schema, policy, dữ liệu, hạ tầng.
7. Chọn hành động giảm tác động: rollback, fallback, giảm tải hoặc chuyển human review.
8. Xác nhận SLI phục hồi và ghi nhận nguyên nhân gốc.
9. Sau sự cố, bổ sung test, dashboard hoặc alert để ngăn tái diễn.

### 24.2. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ theo dõi mean latency | Bỏ lỡ tail latency | Theo dõi p50/p95/p99 |
| Chỉ đo end-to-end | Không biết stage gây chậm | Gắn span và stage metrics |
| Gộp abstain vào server error | Sai lệch error rate | Tách decision status khỏi technical failure |
| Chỉ báo accuracy trên accepted cases | Không thấy mô hình từ chối bao nhiêu | Báo coverage và rejection rate cùng selective risk |
| Threshold thay đổi không version hóa | Khó giải thích rejection spike | Ghi policy version và effective time |
| Metric label có request/user ID | Cardinality và rủi ro riêng tư cao | Dùng trace/log riêng với kiểm soát truy cập |
| Retry vô hạn | Queue và latency tăng | Deadline, backoff, jitter và giới hạn |
| Fallback không kiểm tra schema | Có thể phát hành dự đoán sai | Kiểm tra tương thích và version |
| Alert trên một request đơn lẻ | Nhiều cảnh báo nhiễu | Rolling window, minimum volume và burn rate |
| Không xem theo nhóm | Bỏ qua nhóm có rejection/error cao | Phân tích subgroup phù hợp và bảo vệ dữ liệu |

### 24.3. Vận hành liên tục

Giám sát không kết thúc khi dashboard được tạo. Cần định kỳ kiểm tra định nghĩa metric, độ đầy đủ của telemetry, alert routing, quyền truy cập log và khả năng khôi phục. Khi model hoặc policy thay đổi, cần gắn version mới để so sánh trước/sau.

Với nhãn đến trễ, lưu prediction record có model version, timestamp, policy outcome và khóa liên kết đã khử định danh. Khi nhãn được xác nhận, tính lại chất lượng theo cohort thời gian và theo nhóm. Cần tuân thủ chính sách lưu trữ và xóa dữ liệu.

## 25. Bài tập, đáp án và checklist

Các số liệu dưới đây là **giả định để luyện tập**, không phải kết quả của một hệ thống thực tế.

### Bài A — Đọc tail latency

Một dịch vụ có p50 = 40 ms, p95 = 220 ms và p99 = 1.100 ms trong cửa sổ 15 phút.

1. Vì sao mean latency có thể không phản ánh vấn đề?
2. Cần xem những span nào để định vị bottleneck?
3. Khi nào cần kiểm tra queue depth và dependency latency?

### Bài B — Phân biệt lỗi và abstain

Trong 10.000 request hợp lệ đi vào pipeline, có 150 request gặp pipeline exception. Trong 9.850 request hoàn thành pipeline và đến bước ra quyết định, có 850 request bị từ chối do confidence thấp.

1. Pipeline failure rate là bao nhiêu?
2. Rejection rate là bao nhiêu trên số request đã đến bước ra quyết định?
3. Vì sao không nên gộp 850 abstain vào technical error?

### Bài C — Coverage và selective risk

Một mô hình nhận 8.000 trong 10.000 request. Trong số accepted, có 240 dự đoán sai.

1. Coverage là bao nhiêu?
2. Rejection rate là bao nhiêu?
3. Selective risk trên accepted cases là bao nhiêu?
4. Vì sao cần báo cả ba chỉ số?

### Bài D — Rejection chênh lệch theo nhóm

Rejection rate của nhóm A là 3%, nhóm B là 16%. Nhóm B cũng có tỷ lệ feature missing cao hơn.

1. Cần điều tra những thành phần nào?
2. Có thể kết luận ngay là threshold không công bằng không?
3. Nên theo dõi thêm metric nào?

### Bài E — Timeout và retry

Một request có deadline 400 ms. Feature service thường mất 100 ms nhưng đôi khi timeout; nhóm triển khai retry 5 lần, mỗi lần chờ 300 ms.

1. Vì sao retry policy này không phù hợp?
2. Cần áp dụng deadline và backoff như thế nào?
3. Khi nào circuit breaker hữu ích?

### Bài F — Thiết kế alert

Rejection rate tăng từ 5% lên 14% trong một giờ sau khi phát hành model version mới.

1. Những dimension nào cần so sánh?
2. Làm thế nào phân biệt thay đổi dữ liệu với thay đổi policy?
3. Hành động giảm rủi ro nào có thể được cân nhắc?

### Gợi ý đáp án

**Bài A.**

1. Một nhóm request rất chậm có thể bị che khuất bởi mean; p99 cho thấy tail latency lớn.
2. Queue, parsing, feature retrieval, model inference, policy và serialization.
3. Khi tail latency tăng nhưng model span không tăng, hoặc khi worker bị dồn việc và dependency phản hồi chậm.

**Bài B.**

1. 150 / 10.000 = 1,5%.
2. 850 / 9.850 ≈ 8,63%.
3. Abstain là trạng thái quyết định có chủ đích; pipeline exception là lỗi kỹ thuật. Hai loại cần hành động và SLO khác nhau.

**Bài C.**

1. 8.000 / 10.000 = 80%.
2. 20%.
3. 240 / 8.000 = 3%.
4. Coverage/rejection thể hiện mức tự động hóa; selective risk thể hiện lỗi trong phần hệ thống đã chấp nhận. Chỉ báo risk thấp có thể che giấu việc từ chối quá nhiều.

**Bài D.**

1. Feature generation, missingness, nguồn dữ liệu, calibration, model version, threshold và chính sách xử lý.
2. Không. Cần xác định nguyên nhân, chất lượng dữ liệu, tác động và yêu cầu nghiệp vụ trước khi kết luận.
3. Missing feature rate, confidence distribution, selective risk, coverage, human review time và các chỉ số theo nhóm.

**Bài E.**

1. Năm lần chờ 300 ms đã vượt deadline 400 ms, làm tăng queue và request vô ích.
2. Truyền deadline xuyên service, giới hạn số retry, exponential backoff với jitter và chỉ retry lỗi tạm thời/idempotent.
3. Khi dependency liên tục lỗi, breaker ngăn tạo thêm request làm quá tải và cho phép probe phục hồi có kiểm soát.

**Bài F.**

1. Model version, policy version, input source, region, subgroup, rejection reason và feature missingness.
2. So sánh score/confidence trên cùng cohort, kiểm tra thay đổi threshold/config và phân phối feature.
3. Rollback nếu có bằng chứng regression, tăng human review tạm thời, chuyển fallback đã kiểm chứng hoặc giảm tải; phải theo dõi hậu quả của hành động.

### Checklist

**Latency và serving**

- [ ] Đã định nghĩa latency end-to-end và mốc đo.
- [ ] Có p50/p95/p99 theo cửa sổ và số request.
- [ ] Có latency theo stage, queue và dependency.
- [ ] Đã ghi batch size, concurrency và workload.
- [ ] SLO có mẫu số và quy tắc loại trừ rõ ràng.

**Lỗi pipeline**

- [ ] Lỗi được phân loại theo stage và error code ổn định.
- [ ] Tách client error, pipeline failure, timeout và dependency error.
- [ ] Retry có giới hạn, backoff, jitter và idempotency phù hợp.
- [ ] Có deadline, backpressure, fallback và circuit breaker khi cần.
- [ ] Có correlation ID/trace ID để điều tra request.

**Từ chối dự đoán và chất lượng**

- [ ] Abstention được ghi riêng với lỗi kỹ thuật.
- [ ] Báo rejection rate và coverage cùng selective risk.
- [ ] Theo dõi confidence distribution và calibration khi có nhãn.
- [ ] Phân tích rejection theo reason, model/policy version và subgroup.
- [ ] Theo dõi human review queue và thời gian xử lý.

**Bảo mật và vận hành**

- [ ] Log không lưu payload nhạy cảm ngoài chính sách cho phép.
- [ ] Metric label tránh ID có cardinality cao.
- [ ] Alert có ngưỡng, cửa sổ, minimum volume và người nhận rõ ràng.
- [ ] Có quy trình rollback, incident review và kiểm tra sau phát hành.
- [ ] Model, pipeline, feature schema và policy đều được version hóa.

Ghi nhớ:

- Latency cần được đo end-to-end và theo stage; p95/p99 giúp thấy các request chậm ở đuôi phân phối.
- Pipeline errors cần phân loại theo nguyên nhân và giai đoạn để chọn hành động khắc phục đúng.
- Abstention là quyết định có chủ đích, không mặc nhiên là lỗi kỹ thuật.
- Rejection rate phải được xem cùng coverage và selective risk; giảm lỗi trên accepted cases có thể đổi bằng việc từ chối nhiều hơn.
- Theo dõi theo model version, policy version, reason và subgroup để phát hiện thay đổi ẩn.
- Timeout, retry, backpressure, fallback và circuit breaker cần phối hợp theo deadline của request.
- Metrics, logs và traces bổ sung cho nhau; bảo vệ dữ liệu và tránh cardinality cao.
- Sau triển khai cần kết hợp tín hiệu vận hành với nhãn đến trễ để đánh giá chất lượng mô hình và tác động thực tế.

Trong module **AI_MACHINE_LEARNING**, giám sát latency, lỗi pipeline và tỷ lệ từ chối dự đoán biến hoạt động serving thành một quy trình có thể đo lường và điều tra. Khi các tín hiệu kỹ thuật và hành vi mô hình được tách biệt, nhóm vận hành có thể phát hiện bottleneck, xử lý sự cố đúng nguyên nhân và duy trì quyết định tự động trong giới hạn rủi ro đã xác định.
