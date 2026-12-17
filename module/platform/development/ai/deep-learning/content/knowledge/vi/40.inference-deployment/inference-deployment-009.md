# Canary rollout, shadow evaluation và phương án rollback

> **Học phần:** AI_DEEP_LEARNING  
> **Chương:** Triển khai suy luận  
> **Phạm vi:** Thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; bài học tập trung vào triển khai phiên bản mô hình mới có kiểm soát, đánh giá shadow traffic và khôi phục nhanh khi phiên bản mới gây suy giảm.

Một mô hình đạt kết quả tốt trên validation set vẫn có thể hoạt động kém trong production. Phân phối dữ liệu thật có thể khác dữ liệu huấn luyện; request có thể dài hơn, thiếu trường, đến theo burst hoặc có tỷ lệ class hiếm khác dự kiến. Phiên bản mới cũng có thể làm tăng latency, memory, lỗi timeout hoặc chi phí GPU. Vì vậy, thay toàn bộ traffic cùng lúc tạo ra rủi ro lớn.

Canary rollout đưa phiên bản mới đến một tỷ lệ nhỏ traffic thật, theo dõi các chỉ số đã định trước rồi mới tăng dần phạm vi. Shadow evaluation gửi một bản sao request đến mô hình mới để quan sát output và hiệu năng, trong khi response của mô hình hiện tại vẫn được trả về người dùng. Hai kỹ thuật có thể kết hợp: shadow trước để so sánh output, sau đó canary để kiểm tra hành vi thực tế với một nhóm người dùng nhỏ.

Rollback là khả năng chuyển traffic trở lại phiên bản ổn định khi các điều kiện an toàn bị vi phạm. Rollback hiệu quả cần được chuẩn bị trước khi phát hành: giữ artifact cũ, bảo đảm tương thích schema, kiểm soát state và side effects, định nghĩa trigger, phân quyền thao tác và diễn tập quy trình.

Bài học xây dựng một quy trình từ chuẩn bị release, shadow traffic, canary stages, statistical gates, đến rollback và post-incident review. Người học sẽ phân biệt metric hệ thống có thể đo ngay với metric chất lượng cần ground-truth đến muộn; đồng thời hiểu vì sao shadow output không phải lúc nào cũng đại diện cho trải nghiệm người dùng và vì sao rollback model không tự động đảo ngược các thay đổi dữ liệu hoặc side effects đã xảy ra.

Sau bài này, người học có thể:

1. Giải thích mục tiêu và khác biệt giữa canary rollout, shadow evaluation và A/B testing.
2. Thiết kế traffic routing theo tỷ lệ, cohort hoặc điều kiện request.
3. Nhân bản request an toàn để shadow inference không ảnh hưởng response production.
4. So sánh output của hai phiên bản bằng metric phù hợp với từng loại mô hình.
5. Xây dựng release gates cho latency, error rate, resource usage và quality.
6. Xử lý delayed labels, sample bias, confidence intervals và segment-level regressions.
7. Định nghĩa rollback triggers, rollback target và runbook.
8. Bảo vệ schema, state, feature pipeline và side effects khi chuyển phiên bản.
9. Lập kế hoạch rollout có thể quan sát, tái lập và kiểm toán.

## 1. Bối cảnh triển khai mô hình

### 1.1. Tại sao validation tốt chưa đủ?

Validation thường dùng một tập dữ liệu được chuẩn bị có kiểm soát. Production khác ở nhiều khía cạnh:

- Input distribution và tỷ lệ lớp có thể thay đổi.
- Client có thể gửi thiếu trường, dữ liệu lỗi hoặc payload lớn bất thường.
- Traffic có burst, seasonal pattern và concurrency khác môi trường test.
- Feature store hoặc upstream service có thể trễ, thiếu hoặc không nhất quán.
- Hardware, batching, quantization và runtime có thể khác môi trường đánh giá.
- Người dùng có thể phản ứng với prediction, làm dữ liệu tương lai thay đổi.

Do đó, release cần đánh giá cả chất lượng mô hình, hành vi hệ thống và tác động nghiệp vụ.

### 1.2. Các phiên bản trong một rollout

- **Stable / control:** phiên bản đang phục vụ production và là điểm so sánh.
- **Candidate / canary:** phiên bản mới đang được kiểm tra trên traffic giới hạn.
- **Shadow:** phiên bản nhận bản sao request nhưng không quyết định response trả về.
- **Rollback target:** phiên bản đã được xác nhận có thể phục hồi nhanh.

Stable và rollback target có thể là cùng một artifact nếu không có thay đổi stateful hoặc schema breaking. Nếu phiên bản stable đã được thay thế bởi một phiên bản khác, rollback target phải được xác định riêng.

### 1.3. Ba câu hỏi trước khi phát hành

1. Candidate có tạo prediction tốt hơn hoặc ít nhất không kém hơn theo tiêu chí nghiệp vụ?
2. Candidate có đáp ứng SLO về latency, availability, throughput và resource cost?
3. Nếu có vấn đề, hệ thống có thể dừng tăng traffic và chuyển về phiên bản an toàn mà không làm hỏng state hoặc side effects không?

Release chỉ được tăng traffic khi cả ba câu hỏi có câu trả lời đủ bằng chứng.

## 2. Canary rollout là gì?

### 2.1. Nguyên tắc

Canary rollout phân bổ một phần traffic production đến phiên bản mới. Bắt đầu ở tỷ lệ nhỏ, quan sát kết quả, sau đó tăng dần nếu các release gates đều đạt.

Ví dụ minh họa các stage:

| Stage | Traffic đến candidate | Mục đích |
|---|---:|---|
| Internal | Chỉ request nội bộ | Kiểm tra wiring và smoke tests |
| Canary 1 | 1% | Phát hiện lỗi nghiêm trọng với blast radius nhỏ |
| Canary 2 | 5% | Quan sát lỗi và latency trên traffic thật |
| Canary 3 | 10–25% | Kiểm tra tính ổn định và các segment |
| Canary 4 | 50% | Đánh giá ở tải lớn hơn |
| Full rollout | 100% | Candidate trở thành stable |

Các tỷ lệ trên chỉ là ví dụ. Chọn tỷ lệ và thời gian giữ mỗi stage theo lưu lượng, độ nghiêm trọng của lỗi, tốc độ xuất hiện labels và khả năng chịu rủi ro của dịch vụ.

### 2.2. Canary theo tỷ lệ và theo cohort

Có thể chọn traffic bằng:

- Random sampling theo request.
- Hash ổn định theo user/account/device để một đối tượng luôn vào cùng cohort.
- Cohort nội bộ hoặc nhóm người dùng opt-in.
- Region, tenant hoặc loại thiết bị.
- Request class, model task hoặc input size.

Random theo request phù hợp kiểm tra tải tổng thể nhưng một user có thể nhận output từ nhiều phiên bản. Sticky assignment giúp trải nghiệm nhất quán và hỗ trợ so sánh theo user, nhưng phải tránh phân bổ cohort lệch theo region, plan hoặc hành vi.

### 2.3. Blast radius

Blast radius là phạm vi người dùng hoặc hệ thống bị ảnh hưởng nếu candidate lỗi. Giới hạn traffic, tenant, region hoặc task có thể giảm blast radius. Tuy nhiên, một canary quá nhỏ có thể không tạo đủ số mẫu để phát hiện regression hiếm.

### 2.4. Canary không phải chỉ là tăng phần trăm

Mỗi stage cần:

- Traffic đủ đại diện.
- Thời gian quan sát phù hợp.
- Metric và threshold đã định nghĩa.
- Điều kiện pause, continue và rollback.
- Người chịu trách nhiệm quyết định.

Nếu chỉ tăng phần trăm theo lịch mà không đọc kết quả, rollout không còn là canary có kiểm soát.

## 3. Shadow evaluation là gì?

### 3.1. Luồng xử lý

Trong shadow evaluation, request production được gửi đến stable để tạo response thật và đồng thời được nhân bản đến candidate. Candidate output được ghi nhận để phân tích nhưng không được trả về người dùng hoặc kích hoạt hành động nghiệp vụ.

~~~mermaid
flowchart TD
    A[Production request] --> B[Request router]
    B --> C[Stable model]
    C --> D[Response to user]
    B -. async copy .-> E[Shadow queue]
    E --> F[Candidate model]
    F --> G[Shadow output store]
    D --> H[User feedback / delayed label]
    G --> I[Offline comparison]
    H --> I
~~~

### 3.2. Lợi ích

- Quan sát latency và lỗi của candidate trên input production.
- So sánh output của stable và candidate trên cùng request.
- Phát hiện schema incompatibility, OOD inputs và preprocessing differences.
- Đánh giá resource consumption trước khi candidate nhận traffic trả lời thật.
- Giảm rủi ro vì candidate chưa quyết định response của người dùng.

### 3.3. Giới hạn

Shadow evaluation không đo đầy đủ tác động user-facing:

- Candidate không điều khiển response nên không quan sát được phản ứng người dùng đối với prediction của nó.
- Shadow load có thể khác canary load vì request bị sample, queue hoặc chạy bất đồng bộ.
- Không có ground-truth ngay cho mọi request.
- Candidate có thể chạy trong môi trường tài nguyên khác hoặc không chịu cùng contention.
- Side effects bị tắt nên một số workflow end-to-end chưa được kiểm tra.

Shadow là bước kiểm tra bổ sung, không thay thế canary.

### 3.4. Shadow traffic phải an toàn

Shadow request không được:

- Gửi email, SMS, notification hoặc lệnh giao dịch.
- Ghi đè feature/profile/state dùng chung.
- Tạo ticket, order hoặc action thật.
- Làm thay đổi dữ liệu training hoặc feedback pipeline.
- Truy cập tài nguyên vượt quyền của request gốc.

Nếu model endpoint có side effects, dùng read-only mode, sandbox hoặc adapter loại bỏ side effects. Không chỉ dựa vào giả định rằng inference luôn thuần hàm.

## 4. Canary, shadow và A/B testing

| Phương pháp | Candidate có nhận request thật? | Candidate quyết định response? | Mục tiêu chính |
|---|---|---|---|
| Shadow | Có, qua bản sao | Không | So sánh output và đo vận hành an toàn |
| Canary | Có, một phần traffic | Có, với cohort được route | Kiểm tra tác động thực tế trong phạm vi nhỏ |
| A/B test | Có, nhóm treatment | Có | Ước lượng tác động nhân quả của trải nghiệm/decision policy theo thiết kế thử nghiệm |

Canary thường ưu tiên phát hiện rủi ro vận hành và chất lượng trước khi mở rộng. A/B testing cần thiết kế treatment/control, randomization unit, outcome và thời gian quan sát để suy luận tác động. Một canary không tự động là A/B test hợp lệ nếu cohort assignment, exposure và outcome chưa được kiểm soát.

## 5. Chuẩn bị trước release

### 5.1. Artifact và lineage

Mỗi candidate cần có:

- Model artifact bất biến và checksum/version.
- Training code/config và dataset lineage.
- Preprocessing/tokenizer/feature transformation version.
- Runtime, library, compiler và hardware compatibility.
- Evaluation report và known limitations.
- Owner và thời điểm build.

Không tải lại model từ một đường dẫn mutable trong lúc rollout. Pin artifact cụ thể để có thể tái lập và rollback đúng phiên bản.

### 5.2. API và schema compatibility

Kiểm tra:

- Request schema và validation.
- Response schema, field names và types.
- Missing/null values.
- Feature ordering và normalization.
- Tokenizer vocabulary/version.
- Label mapping và threshold.
- Model output semantics.

Một model mới có thể trả logits thay cho probabilities, thay đổi class order hoặc đổi đơn vị score mà không gây lỗi HTTP. Những thay đổi này có thể gây lỗi nghiệp vụ âm thầm.

### 5.3. Backward-compatible rollout

Trong rollout có nhiều phiên bản đồng thời, API schema nên tương thích ngược:

- Thêm field optional trước khi client phụ thuộc vào field mới.
- Không đổi ý nghĩa field hiện có trong một release.
- Version output schema nếu semantics thay đổi.
- Duy trì preprocessing tương thích với candidate và stable.
- Chỉ xóa field cũ sau khi mọi consumer đã chuyển.

### 5.4. Capacity planning

Ước lượng candidate cần bao nhiêu CPU/GPU memory, accelerator time, concurrency và queue capacity. Shadow traffic làm tăng tổng inference load vì request được xử lý hai lần. Nếu không giới hạn shadow rate, shadow có thể làm stable bị chậm hoặc tạo chính sự cố mà nó đang đo.

### 5.5. Release gates phải được viết trước

Định nghĩa:

- SLO và baseline stable.
- Hard limits cho error rate, timeout và latency.
- Quality thresholds và non-inferiority margin.
- Segment metrics quan trọng.
- Sample size hoặc observation window tối thiểu.
- Điều kiện pause/rollback.
- Người có quyền tiếp tục hoặc hủy rollout.

Không đặt threshold sau khi đã xem candidate results để hợp thức hóa một regression.

## 6. Thiết kế traffic routing

### 6.1. Random assignment

Với canary fraction \(p\), mỗi request được route đến candidate với xác suất \(p\). Trong một cửa sổ ngắn, tỷ lệ quan sát có thể lệch khỏi \(p\) do ngẫu nhiên, đặc biệt khi traffic thấp.

### 6.2. Sticky assignment

Hash một định danh ổn định để gán cohort:

\[
b=\operatorname{hash}(\text{subject\_id},\text{experiment\_id})\bmod 10^6.
\]

Nếu \(b<p\times10^6\), route đến candidate. Dùng salt/experiment ID riêng để tránh cohort assignment bị tái sử dụng vô tình giữa các thử nghiệm.

Không dùng thông tin nhạy cảm trực tiếp làm hash input nếu có thể dùng pseudonymous ID. Bảo vệ mapping và log theo chính sách dữ liệu.

### 6.3. Tách traffic theo tenant hoặc region

Canary theo tenant/region có thể giúp giới hạn blast radius, nhưng dễ gây selection bias nếu nhóm đó có đặc điểm khác. Báo cáo cần mô tả cohort và so sánh baseline trong cùng segment.

### 6.4. Giữ routing deterministic trong request

Một request nên được gán model version rõ ràng tại đầu luồng xử lý. Tránh routing lại ở từng microservice vì một request có thể đi qua nhiều model versions không tương thích.

### 6.5. Ví dụ router theo hash

~~~python
import hashlib

def stable_bucket(subject_id: str, experiment_id: str) -> int:
    payload = f"{experiment_id}:{subject_id}".encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], "big") % 1_000_000


def choose_model_version(
    subject_id: str,
    experiment_id: str,
    candidate_fraction: float,
) -> str:
    if not 0.0 <= candidate_fraction <= 1.0:
        raise ValueError("candidate_fraction must be between 0 and 1")

    bucket = stable_bucket(subject_id, experiment_id)
    threshold = int(candidate_fraction * 1_000_000)
    return "candidate" if bucket < threshold else "stable"
~~~

Đây là ví dụ routing logic, không phải production router hoàn chỉnh. Cần xử lý subject ID thiếu, anonymous requests, tenant isolation, retries, routing configuration version và audit log. Candidate fraction phải được cập nhật qua control plane có quyền kiểm soát.

## 7. Shadow request handling

### 7.1. Tách response path và shadow path

Response path phải ưu tiên stable và không chờ candidate. Shadow path nên bất đồng bộ qua queue hoặc task runner có giới hạn concurrency. Nếu candidate chậm, request người dùng vẫn nhận response stable.

### 7.2. Giới hạn tỷ lệ và queue

Đặt:

- Sampling fraction.
- Maximum in-flight shadow requests.
- Queue length và TTL.
- Per-model concurrency limit.
- Timeout và retry policy.
- Drop policy khi queue đầy.

Khi shadow queue đầy, ưu tiên drop shadow request thay vì làm chậm response path. Ghi drop count để biết dữ liệu shadow có bị thiên lệch do quá tải hay không.

### 7.3. Idempotency và side effects

Gắn request ID và idempotency key để nhận biết bản sao. Candidate cần chạy read-only hoặc trong sandbox. Không cho phép shadow call đi vào cùng transaction hoặc write path với stable.

### 7.4. Ví dụ shadow dispatch bất đồng bộ

~~~python
import asyncio
import time
from dataclasses import dataclass
from typing import Optional

@dataclass
class PredictionRecord:
    request_id: str
    model_version: str
    latency_ms: float
    output: Optional[object]
    error_type: Optional[str]


async def run_shadow_prediction(
    request_id,
    payload,
    candidate_model,
    result_sink,
    timeout_seconds=1.0,
):
    started = time.perf_counter()
    try:
        output = await asyncio.wait_for(
            candidate_model.predict(
                payload,
                read_only=True,
                request_id=request_id,
            ),
            timeout=timeout_seconds,
        )
        record = PredictionRecord(
            request_id=request_id,
            model_version=candidate_model.version,
            latency_ms=(time.perf_counter() - started) * 1000,
            output=output,
            error_type=None,
        )
    except Exception as exc:
        record = PredictionRecord(
            request_id=request_id,
            model_version=candidate_model.version,
            latency_ms=(time.perf_counter() - started) * 1000,
            output=None,
            error_type=type(exc).__name__,
        )

    await result_sink.write(record)
    return record
~~~

Trong production, không tạo task vô hạn cho mỗi request mà không có semaphore/queue giới hạn. Cần bảo đảm result_sink có retention, access control và schema ổn định. Ví dụ giả định predict hỗ trợ read_only; nếu không, phải bọc candidate bằng adapter ngăn mọi side effects.

### 7.5. Giới hạn shadow concurrency

~~~python
class ShadowDispatcher:
    def __init__(self, max_in_flight=64):
        if max_in_flight < 1:
            raise ValueError("max_in_flight must be positive")
        self.semaphore = asyncio.Semaphore(max_in_flight)
        self.tasks = set()
        self.dropped = 0
        self.task_errors = 0

    async def submit(
        self,
        request_id,
        payload,
        candidate_model,
        result_sink,
    ):
        if self.semaphore.locked():
            self.dropped += 1
            return False

        await self.semaphore.acquire()
        task = asyncio.create_task(
            self._run(
                request_id,
                payload,
                candidate_model,
                result_sink,
            )
        )
        self.tasks.add(task)
        task.add_done_callback(self._on_done)
        return True

    async def _run(
        self,
        request_id,
        payload,
        candidate_model,
        result_sink,
    ):
        try:
            await run_shadow_prediction(
                request_id,
                payload,
                candidate_model,
                result_sink,
            )
        finally:
            self.semaphore.release()

    def _on_done(self, task):
        self.tasks.discard(task)
        if not task.cancelled() and task.exception() is not None:
            self.task_errors += 1
~~~

Ví dụ này giới hạn số tác vụ đồng thời, không phải queue bền vững. Nếu cần retry hoặc xử lý sau process restart, dùng message broker có TTL, retry budget và dead-letter handling. Counter dropped/task_errors cần được xuất ra monitoring.
Khi shutdown service, cần có policy drain hoặc cancel shadow tasks và giải phóng semaphore; không để background tasks giữ process sống vô hạn. Timeout ở client cũng cần truyền deadline/cancellation đến inference server nếu backend hỗ trợ, vì hủy coroutine không luôn dừng computation từ xa.

### 7.6. Không để shadow tạo feedback loop

Shadow output không được tự động ghi vào training labels hoặc online learning store. Nếu shadow predictions được lưu để phân tích, phải đánh dấu rõ model version, mode=shadow và không coi prediction là ground truth.

## 8. So sánh output giữa stable và candidate

### 8.1. Classification

Có thể so sánh:

- Top-1 agreement.
- Probability/logit difference.
- Calibration error.
- Per-class prediction changes.
- Confidence distribution.

Prediction agreement cao không đồng nghĩa cả hai model đúng. Muốn đo quality cần ground-truth labels hoặc outcome đã xác nhận.

### 8.2. Regression

Đo absolute/relative difference, bias, percentile error và thay đổi theo vùng giá trị. Với target gần 0, relative error có thể không ổn định; dùng absolute error hoặc metric phù hợp.

### 8.3. Detection và segmentation

So sánh mAP, recall, IoU/Dice trên labeled evaluation set. Output matching cần ghép detections theo class và IoU threshold trước khi so sánh score. Không so sánh trực tiếp thứ tự bounding boxes nếu model output ordering không ổn định.

### 8.4. Ranking và recommendation

Đo top-k overlap, rank correlation, NDCG hoặc business outcome. Nếu candidate thay đổi candidate generation hoặc inventory filter, phải phân tích riêng thay đổi retrieval và ranking.

### 8.5. Generative models

So sánh output văn bản/ảnh/âm thanh có thể cần human evaluation, task-specific metrics, safety checks và preference tests. Exact string equality hiếm khi là metric đủ tốt. Lưu ý randomness: seed, decoding parameters và sampling policy phải được kiểm soát khi so sánh.

### 8.6. Time series và forecasting

Đo MAE/RMSE/quantile loss theo forecast horizon và segment. Theo dõi bias, interval coverage và lỗi ở giai đoạn biến động mạnh. Không chỉ gộp mọi horizon thành một metric trung bình.

### 8.7. Không dùng prediction agreement làm quality gate duy nhất

Hai model có thể đồng ý và cùng sai; hoặc khác nhau nhưng candidate tốt hơn. Agreement hữu ích để tìm vùng thay đổi, còn quality gate cần labels, outcome hoặc đánh giá độc lập.

## 9. Delayed labels và feedback

### 9.1. Metric vận hành có ngay

Có thể đo tức thì:

- Request count và traffic share.
- HTTP/gRPC error rate.
- Timeout và cancellation.
- p50/p95/p99 latency.
- Queue depth và dropped shadow count.
- CPU/GPU utilization, memory và accelerator errors.
- Output schema failures và invalid predictions.

### 9.2. Metric chất lượng cần thời gian

Một số labels chỉ đến sau:

- Fraud/chargeback sau nhiều ngày.
- Churn hoặc retention sau nhiều tuần.
- Diagnosis/outcome sau khi quy trình chuyên môn hoàn tất.
- Forecast error sau khi thời điểm tương lai xảy ra.
- Human review hoặc moderation labels.

Không tuyên bố quality gate đã pass khi labels chưa trưởng thành. Dùng proxy metrics tạm thời có cảnh báo rõ và tiếp tục theo dõi khi labels đến.

### 9.3. Label maturity

Định nghĩa cửa sổ label maturity theo nhiệm vụ. Ví dụ, nếu phần lớn outcomes chỉ xuất hiện sau 7 ngày, báo cáo quality theo cohort đã đủ 7 ngày thay vì trộn cohort mới và cũ.

### 9.4. Join predictions với labels

Ghi request ID hoặc prediction ID để nối prediction, model version, feature timestamp và label. Đảm bảo label gắn với đúng prediction time; tránh dùng feature tương lai gây leakage khi đánh giá lại.

### 9.5. Missing labels

Tỷ lệ có label có thể khác giữa stable và candidate cohorts. Nếu người dùng chỉ cung cấp feedback khi không hài lòng hoặc một nhóm user ít phản hồi, metric quan sát có thể bị selection bias. Báo coverage và phân tích missingness.

## 10. Statistical gates và quyết định tăng traffic

### 10.1. So sánh với baseline

Metric của candidate cần so với stable trong cùng thời gian, cùng traffic mix và cùng segment. So sánh với baseline lịch sử có thể nhầm thay đổi theo ngày/giờ thành ảnh hưởng model.

### 10.2. Absolute và relative thresholds

Có thể đặt cả hai:

- Absolute SLO: error rate dưới giới hạn vận hành.
- Relative regression: candidate không tăng error/latency quá một biên so với stable.

Absolute limit bảo vệ dịch vụ; relative limit phát hiện candidate kém hơn stable. Cần tránh chỉ dùng relative gate khi cả hai phiên bản cùng đang gặp sự cố.

### 10.3. Non-inferiority

Nếu mục tiêu là bảo đảm candidate không kém stable quá một mức chấp nhận được, đặt non-inferiority margin trước. Với metric càng cao càng tốt:

\[
\Delta=Q_{\mathrm{candidate}}-Q_{\mathrm{stable}}.
\]

Candidate đạt non-inferiority nếu cận dưới của khoảng tin cậy cho \(\Delta\) lớn hơn \(-\delta\), với \(\delta\) là margin được nghiệp vụ phê duyệt.

Với metric càng thấp càng tốt như latency hoặc error, đảo chiều định nghĩa chênh lệch để diễn giải nhất quán.

### 10.4. Sample size và observation window

Một tỷ lệ canary nhỏ có thể không tạo đủ samples để phát hiện lỗi hiếm. Quyết định cần xét:

- Request rate.
- Event prevalence.
- Effect size cần phát hiện.
- Variance và dependence giữa requests của cùng user.
- Label delay.
- Multiple metrics/segments được kiểm tra.

Không tăng traffic chỉ vì một dashboard chưa có dữ liệu lỗi; có thể đơn giản là chưa đủ mẫu.

### 10.5. Sequential monitoring

Theo dõi liên tục nhiều lần có thể làm tăng false positive nếu mỗi lần kiểm tra đều dùng ngưỡng thống kê cố định như một thử nghiệm độc lập. Có thể dùng sequential testing, alpha spending hoặc quy tắc vận hành bảo thủ đã định trước. Với hard safety limits, hành động ngay khi vượt ngưỡng vẫn có thể phù hợp.

### 10.6. Confidence intervals

Báo point estimate cùng khoảng tin cậy. Với dữ liệu có nhiều request từ cùng user, bootstrap theo user/session hoặc cluster phù hợp hơn bootstrap từng request độc lập. Nếu có seasonality, cân nhắc block bootstrap hoặc so sánh các cửa sổ thời gian tương ứng.

## 11. Release gates theo nhiều lớp

### 11.1. Gate 0 — Artifact và smoke tests

Trước traffic production:

- Artifact checksum/version đúng.
- Model load thành công.
- Input/output schema đúng.
- Known test cases pass.
- Model warmup và readiness pass.
- Runtime/accelerator tương thích.
- Security và access controls pass.

### 11.2. Gate 1 — Shadow

Kiểm tra:

- Candidate xử lý được request đại diện.
- Error/timeout trong giới hạn.
- Latency và resource usage chấp nhận được.
- Output schema hợp lệ.
- Prediction differences được phân tích.
- Side effects đã bị vô hiệu hóa.

### 11.3. Gate 2 — Canary nhỏ

Chỉ tăng traffic khi:

- Error rate và timeout không vượt hard limit.
- p95/p99 latency trong SLO.
- Không có critical safety regression.
- Resource headroom đủ.
- Không có segment regression vượt ngưỡng.
- Đủ samples cho các metric cần quyết định.

### 11.4. Gate 3 — Canary lớn hơn

Kiểm tra lại dưới tải cao hơn, bao gồm concurrency, queueing, batching, memory pressure và downstream dependencies. Candidate có thể ổn ở 1% nhưng gặp contention ở 25%.

### 11.5. Gate 4 — Full rollout và hậu kiểm

Sau khi lên 100%, tiếp tục theo dõi vì một số lỗi chỉ xuất hiện khi cache, traffic mix, long-tail inputs hoặc daily cycle thay đổi. Giữ rollback target và alert trong khoảng ổn định đã định.

### 11.6. Không dùng một metric tổng duy nhất

Quality, safety, latency, availability, cost và fairness có thể đi theo các hướng khác nhau. Một candidate tăng accuracy trung bình nhưng giảm recall ở nhóm quan trọng có thể không đạt release gate.

## 12. Rollback strategy

### 12.1. Mục tiêu rollback

Rollback chuyển traffic từ candidate về phiên bản ổn định đã xác nhận. Mục tiêu là giảm thời gian và phạm vi ảnh hưởng, đồng thời bảo toàn dữ liệu và khả năng điều tra.

### 12.2. Trigger rollback

Ví dụ trigger:

- Error rate hoặc timeout vượt hard limit.
- p95/p99 latency vi phạm SLO trong cửa sổ đã định.
- GPU/CPU memory vượt ngưỡng an toàn hoặc OOM tăng.
- Invalid output/schema mismatch.
- Critical quality metric hoặc safety metric suy giảm.
- Một segment quan trọng có regression nghiêm trọng.
- Downstream service bị quá tải do candidate.

Trigger cần có owner, cửa sổ đo, ngưỡng và hành động. Không chờ quality labels nhiều ngày nếu đã có sự cố availability hoặc safety nghiêm trọng.

### 12.3. Rollback không phải lúc nào cũng là redeploy

Nếu cả stable và candidate vẫn đang chạy, rollback có thể chỉ cần đổi traffic weight về stable. Nếu stable đã bị scale down hoặc artifact không còn trong cache, cần phục hồi capacity và load model; thời gian rollback sẽ dài hơn.

### 12.4. Model rollback và data rollback khác nhau

Chuyển model version không đảo ngược:

- Prediction đã được ghi vào database.
- Notification đã gửi.
- Giao dịch hoặc quyết định downstream đã thực hiện.
- Feature store đã bị cập nhật sai.
- Schema migration đã làm mất dữ liệu.
- Online learning state hoặc cache đã thay đổi.

Các hệ thống này cần compensating action, migration plan hoặc versioned state riêng.

### 12.5. Rollback target

Giữ:

- Stable model artifact và checksum.
- Runtime/container image tương thích.
- Preprocessing và feature schema.
- Routing config đã biết hoạt động.
- Capacity hoặc khả năng scale up nhanh.
- Runbook và quyền thao tác.

Không xóa model cũ ngay sau khi rollout thành công; chỉ retire sau retention window và khi rollback path đã được thay thế có chủ đích.

## 13. Rollback runbook

### 13.1. Dừng mở rộng

Khi một gate fail:

1. Pause rollout, không tăng candidate traffic.
2. Xác nhận alert và phạm vi ảnh hưởng.
3. Giữ log, trace, model version và routing config.
4. Chọn rollback hoặc hold theo severity matrix.

### 13.2. Chuyển traffic về stable

Thực hiện qua control plane hoặc routing layer đã được kiểm thử. Đặt candidate weight về 0%, xác nhận stable nhận traffic và health checks pass.

### 13.3. Xác nhận sau rollback

Theo dõi:

- Traffic share candidate về 0.
- Stable response success rate phục hồi.
- Latency và queue depth trở lại baseline.
- Resource usage giảm phù hợp.
- Không còn shadow/canary tasks ngoài ý muốn.
- Downstream side effects được kiểm tra.

### 13.4. Đóng băng candidate

Giữ artifact, logs và config để điều tra. Không xóa image/model file hoặc overwrite candidate tag trước khi thu thập đủ bằng chứng.

### 13.5. Thông báo và incident record

Ghi thời điểm bắt đầu, thời điểm phát hiện, thời điểm pause, thời điểm rollback, số user/request bị ảnh hưởng, metric vi phạm và quyết định đã thực hiện. Việc thông báo theo quy trình tổ chức cần có người chịu trách nhiệm.

## 14. Ví dụ rollout controller đơn giản

Ví dụ sau mô phỏng release gates. Trong production, quyết định cần dựa trên metric window có sample count, confidence interval, segment checks và hard alerts; không chỉ dùng một dictionary tức thời.

~~~python
from dataclasses import dataclass
from typing import List

@dataclass
class GateResult:
    passed: bool
    reasons: List[str]


def evaluate_canary_gate(metrics, thresholds):
    reasons = []

    if metrics["requests"] < thresholds["min_requests"]:
        reasons.append("insufficient_request_samples")

    if metrics["error_rate"] > thresholds["max_error_rate"]:
        reasons.append("error_rate_exceeded")

    if metrics["p95_latency_ms"] > thresholds["max_p95_latency_ms"]:
        reasons.append("p95_latency_exceeded")

    if metrics["oom_count"] > thresholds["max_oom_count"]:
        reasons.append("oom_detected")

    if metrics["invalid_output_rate"] > thresholds["max_invalid_output_rate"]:
        reasons.append("invalid_output_rate_exceeded")

    return GateResult(
        passed=(len(reasons) == 0),
        reasons=reasons,
    )


def next_rollout_action(gate_result, current_fraction):
    if not gate_result.passed:
        return {
            "action": "PAUSE_AND_REVIEW",
            "candidate_fraction": current_fraction,
            "reasons": gate_result.reasons,
        }

    stages = [0.01, 0.05, 0.10, 0.25, 0.50, 1.00]
    next_stage = next(
        (stage for stage in stages if stage > current_fraction),
        current_fraction,
    )
    return {
        "action": "ADVANCE" if next_stage > current_fraction else "COMPLETE",
        "candidate_fraction": next_stage,
        "reasons": [],
    }
~~~

Controller này chỉ là logic minh họa. Production cần xác minh metric freshness, minimum duration, data completeness, segment-level gates, authorization và concurrency khi cập nhật routing.

## 15. Ví dụ shadow comparison record

Một prediction record cần lưu đủ metadata để nối stable và candidate trên cùng request:

~~~python
from dataclasses import dataclass
from typing import Any, Optional

@dataclass
class ComparisonRecord:
    request_id: str
    stable_version: str
    candidate_version: str
    input_schema_version: str
    feature_timestamp: str
    stable_output: Any
    candidate_output: Any
    stable_latency_ms: float
    candidate_latency_ms: float
    shadow_sampled: bool
    label: Optional[Any] = None
    label_timestamp: Optional[str] = None


def classification_comparison(record):
    stable_class = max(
        record.stable_output,
        key=record.stable_output.get,
    )
    candidate_class = max(
        record.candidate_output,
        key=record.candidate_output.get,
    )
    return {
        "top1_agreement": stable_class == candidate_class,
        "stable_class": stable_class,
        "candidate_class": candidate_class,
        "stable_latency_ms": record.stable_latency_ms,
        "candidate_latency_ms": record.candidate_latency_ms,
    }
~~~

Ví dụ giả định output là mapping class-to-score. Trong production, xác nhận class mapping và output semantics giống nhau trước khi so sánh. Nếu model versions có label set khác nhau, cần mapping có version và kiểm tra riêng.

## 16. Observability và dashboard

### 16.1. Dimensions bắt buộc

Metric và log nên có dimensions:

- Model name và model version.
- Deployment/release ID.
- Stable, canary hay shadow mode.
- Region/cluster/zone.
- Tenant/cohort nếu chính sách cho phép.
- Task/input family.
- Runtime/backend/hardware.
- Request size hoặc sequence-length bucket.

Tránh đưa raw personal data vào metric labels. Cardinality cao có thể làm monitoring backend quá tải; dùng aggregate labels và trace IDs có kiểm soát.

### 16.2. Dashboard vận hành

Hiển thị theo version và cohort:

- Request rate và traffic share.
- Error/timeout/invalid output rate.
- p50/p95/p99 latency.
- Queue depth, dropped shadow tasks và concurrency.
- CPU/GPU utilization, memory, power và OOM.
- Cost per thousand requests hoặc accelerator-seconds.

### 16.3. Dashboard chất lượng

Khi labels đủ trưởng thành, hiển thị:

- Accuracy/F1/AUROC hoặc metric task-specific.
- Calibration và confidence distribution.
- Per-class/per-segment quality.
- Drift và feature missingness.
- Stable-candidate paired differences.
- Label coverage và label delay.

### 16.4. Trace và correlation

Giữ request ID xuyên router, stable inference, shadow queue, candidate inference và result store. Trace giúp phân biệt candidate chậm do model compute hay queueing/transport.

## 17. An toàn dữ liệu và quyền riêng tư

Shadow traffic nhân bản dữ liệu production nên có rủi ro riêng tư và bảo mật. Trước khi bật:

- Chỉ gửi các trường candidate thực sự cần.
- Redact hoặc tokenize thông tin nhạy cảm nếu phù hợp.
- Áp dụng access control và encryption.
- Đặt retention period cho shadow payload/output.
- Không ghi raw payload vào log mặc định.
- Tôn trọng consent, data residency và policy hiện hành.
- Dùng synthetic/sanitized data khi shadow production không được phép.

Nếu không thể gửi payload sang candidate environment, có thể dùng feature snapshot đã được phê duyệt hoặc replay từ kho dữ liệu được kiểm soát. Không tự ý mở rộng quyền truy cập dữ liệu chỉ để tăng coverage shadow.

## 18. Stateful systems, cache và schema migration

### 18.1. Stateless inference

Với stateless model service, rollback thường đơn giản hơn: route traffic về artifact trước. Tuy nhiên, cache, feature store và downstream consumers vẫn có thể mang state phụ thuộc model version.

### 18.2. Stateful inference

Một số hệ thống giữ:

- Conversation/session state.
- Recurrent hidden state.
- User embedding hoặc online profile.
- Feature cache.
- Online learning parameters.
- Recommendation state.

Nếu state được tạo bằng candidate rồi stable đọc lại, schema hoặc semantics có thể không tương thích. Version state và cung cấp migration/dual-read strategy.

### 18.3. Cache key

Cache key nên bao gồm model version hoặc versioned feature semantics khi output phụ thuộc model. Nếu không, candidate có thể đọc prediction cache do stable tạo ra hoặc ngược lại.

### 18.4. Database migration

Ưu tiên expand-migrate-contract:

1. Thêm schema mới theo cách tương thích.
2. Deploy code đọc được cả schema cũ và mới.
3. Chuyển traffic và migrate dữ liệu có kiểm soát.
4. Xác minh mọi consumer đã dùng schema mới.
5. Chỉ loại bỏ schema cũ sau retention/rollback window.

Rollback model không thay thế rollback database migration. Với migration không đảo ngược, cần forward-fix hoặc compensating migration.

## 19. Failure scenarios và phản ứng

| Tình huống | Dấu hiệu | Hành động |
|---|---|---|
| Candidate load lỗi | Readiness fail, startup crash | Giữ stable, dừng rollout |
| Schema mismatch | Invalid output/request errors | Route về stable, sửa contract |
| Latency tăng | p95/p99 vượt SLO | Pause, kiểm tra queue/kernel/runtime |
| GPU OOM | OOM count, restart | Rollback hoặc giảm concurrency sau đánh giá |
| Shadow queue quá tải | Queue depth/drop tăng | Giảm sampling, không ảnh hưởng stable |
| Quality giảm | Delayed-label metric suy giảm | Pause/rollback theo severity và label maturity |
| Segment regression | Một cohort giảm mạnh | Giới hạn cohort hoặc rollback |
| Downstream side effect | Duplicate writes/actions | Dừng candidate, kiểm tra idempotency/compensation |
| Data drift | Feature ranges/missingness đổi | Điều tra upstream và domain shift |
| Stable cũng lỗi | Cả hai versions vi phạm SLO | Incident response cho toàn dịch vụ, không chỉ model rollback |

## 20. Diễn tập rollback

Rollback path phải được kiểm thử trước release:

1. Deploy stable và candidate trong môi trường staging.
2. Gửi synthetic traffic và xác minh routing weights.
3. Giả lập error/latency/OOM hoặc invalid output.
4. Kích hoạt pause và rollback theo runbook.
5. Xác minh candidate traffic về 0 và stable health phục hồi.
6. Kiểm tra queue, cache, database và downstream side effects.
7. Đo thời gian từ trigger đến khi dịch vụ phục hồi.
8. Lưu kết quả diễn tập và sửa runbook.

Có thể đo:

\[
T_{\mathrm{rollback}}=
T_{\mathrm{detect}}+
T_{\mathrm{decision}}+
T_{\mathrm{route}}+
T_{\mathrm{recover}}.
\]

Mục tiêu không chỉ là lệnh rollback chạy thành công mà là dịch vụ phục hồi trong thời gian chấp nhận được và không để lại state sai.

## 21. Ví dụ kế hoạch canary hoàn chỉnh

Giả sử một model phân loại rủi ro giao dịch được nâng cấp từ version v12 lên v13. Đây là ví dụ giả định để minh họa kế hoạch:

- Stable: v12.
- Candidate: v13.
- Canary unit: account ID đã pseudonymize.
- Shadow sample: 10% request trong giai đoạn đầu.
- Canary stages: 1%, 5%, 10%, 25%, 50%, 100%.
- Hard SLO: p95 latency dưới 120 ms, error rate dưới 0,5%.
- Quality target: recall không thấp hơn stable quá 0,5 điểm phần trăm trên labeled cohort trưởng thành.
- Safety gate: không tăng false-negative rate vượt margin đã được risk owner phê duyệt ở segment giao dịch giá trị cao.

### 21.1. Shadow

Chạy v13 trên bản sao 10% request, không cho candidate tạo block/approve action hoặc ghi risk decision vào hệ thống giao dịch. Lưu paired outputs, latency và error với request ID.

### 21.2. So sánh output

Phân tích top-level agreement, score delta, thay đổi decision quanh threshold và các segment. Khi labels đến, tính recall/false-negative theo cohort có đủ label maturity.

### 21.3. Canary 1%

Route 1% account cohort đến v13. Giữ v12 phục vụ 99%. Kiểm tra SLO, schema, downstream health, queue và resource headroom.

### 21.4. Tăng traffic

Chỉ tăng stage khi đủ thời gian quan sát, sample count và quality evidence. Nếu label chưa trưởng thành, chỉ có thể pass các gate vận hành; không đánh dấu quality gate là pass.

### 21.5. Rollback

Nếu p95 vượt 120 ms liên tục trong cửa sổ quy định hoặc error rate vượt 0,5%, pause rollout và chuyển candidate traffic về v12. Kiểm tra candidate decisions đã được lưu hay downstream action đã thực hiện; nếu có, chạy quy trình compensation riêng.

### 21.6. Full rollout

Sau khi tất cả gates pass, chuyển 100% traffic sang v13. Giữ v12 artifact, runtime và routing config trong rollback window đã định; tiếp tục theo dõi delayed-label metrics.

## 22. Checklist release và rollback

### Trước release

- [ ] Pin model artifact, checksum và runtime image.
- [ ] Lưu preprocessing, tokenizer và feature schema version.
- [ ] Xác định stable và rollback target.
- [ ] Kiểm tra request/response contract.
- [ ] Chạy smoke tests và representative test cases.
- [ ] Ước lượng candidate và shadow capacity.
- [ ] Xác định canary unit, sampling và sticky assignment.
- [ ] Tắt side effects trong shadow path.
- [ ] Xác định SLO, quality gates và safety thresholds.
- [ ] Xác định minimum sample size và label maturity.
- [ ] Xác định owner, approver và rollback authority.

### Trong shadow/canary

- [ ] Theo dõi traffic share theo model version.
- [ ] Theo dõi error, timeout, invalid output và latency.
- [ ] Theo dõi queue, concurrency, dropped shadow tasks.
- [ ] Theo dõi CPU/GPU/memory và cost.
- [ ] So sánh paired outputs trên cùng request.
- [ ] Phân tích per-class, per-region và critical segments.
- [ ] Kiểm tra label coverage và delayed outcomes.
- [ ] Pause khi gate fail hoặc dữ liệu chưa đủ.
- [ ] Chỉ tăng traffic khi gates đã pass.

### Khi rollback

- [ ] Pause rollout và giữ candidate traffic không tăng.
- [ ] Chuyển routing về stable/rollback target.
- [ ] Xác nhận candidate traffic bằng 0.
- [ ] Xác nhận stable health, SLO và capacity.
- [ ] Kiểm tra shadow queue và background tasks.
- [ ] Kiểm tra database/cache/state/downstream side effects.
- [ ] Lưu artifact, logs, traces và routing config.
- [ ] Ghi incident timeline và owner.
- [ ] Thực hiện compensation nếu có action không thể đảo ngược.
- [ ] Chỉ mở rollout lại sau khi nguyên nhân được xử lý và gates được đánh giá lại.

## 23. Bài tập thực hành và lời giải tự đối chiếu

Các bài tập dùng dữ kiện giả định độc lập. Hãy tự giải trước khi xem lời giải.

### Bài 1 — Canary traffic

Một dịch vụ nhận 20.000 requests/phút. Candidate được phân bổ 5% traffic. Ước lượng số requests/phút đến candidate nếu traffic phân bổ đều.

### Bài 2 — Shadow capacity

Stable xử lý 12.000 requests/phút. Shadow sampling là 25%. Candidate xử lý một bản sao cho mỗi request được sample. Ước lượng tổng số inference calls/phút mà hệ thống chạy, giả sử mọi request stable vẫn được xử lý.

### Bài 3 — Latency gate

Stable p95 latency là 80 ms, candidate p95 là 96 ms. Tính relative increase. Nếu gate cho phép tăng tối đa 15%, candidate có pass không?

### Bài 4 — Quality delta

Stable recall là 91,0%, candidate recall là 90,7%. Tính delta theo điểm phần trăm. Nếu non-inferiority margin là 0,5 điểm phần trăm, point estimate có nằm trong margin không? Vì sao vẫn cần khoảng tin cậy?

### Bài 5 — Rollback time

Detection mất 2 phút, decision mất 1 phút, route switch mất 20 giây và recovery mất 40 giây. Tính tổng rollback time theo mô hình trong bài.

### Bài 6 — Shadow output

Candidate dự đoán khác stable ở 8% requests nhưng chưa có labels. Có thể kết luận candidate tốt hơn hoặc kém hơn không? Nêu hai bước tiếp theo.

### Bài 7 — Sticky assignment

Vì sao hash theo user/account có thể hữu ích hơn random routing theo từng request trong một canary kéo dài nhiều ngày?

### Bài 8 — Delayed labels

Fraud labels thường trưởng thành sau 7 ngày. Canary mới chạy 2 ngày và quality metric hiện tại chỉ tính trên labels đã đến. Cần báo cáo và ra quyết định thế nào?

### Bài 9 — Rollback và side effects

Candidate đã tạo một số giao dịch downstream trước khi rollback. Vì sao chuyển traffic về stable chưa đủ? Cần chuẩn bị cơ chế gì?

### Lời giải tự đối chiếu

**Bài 1.** \(20.000\times0,05=1.000\) requests/phút đến candidate.

**Bài 2.** Stable vẫn xử lý 12.000 calls/phút. Shadow thêm \(12.000\times0,25=3.000\) calls/phút. Tổng khoảng 15.000 inference calls/phút, chưa tính retries và health checks.

**Bài 3.** Relative increase \(=(96-80)/80=20\%\). Candidate không pass gate tăng tối đa 15%.

**Bài 4.** Delta \(=90,7-91,0=-0,3\) điểm phần trăm. Point estimate nằm trong margin \(-0,5\), nhưng chưa đủ kết luận non-inferiority; cần khoảng tin cậy và sample size phù hợp.

**Bài 5.** \(2\) phút \(+1\) phút \(+20\) giây \(+40\) giây \(=4\) phút.

**Bài 6.** Không. Prediction disagreement không cho biết model nào đúng. Tiếp theo: phân tích các trường hợp thay đổi theo segment/threshold và chờ hoặc thu thập ground-truth labels để đánh giá quality.

**Bài 7.** Sticky assignment giúp cùng một user/account luôn thuộc cùng cohort, giảm trải nghiệm đổi model giữa các requests và hỗ trợ so sánh outcome theo user. Cần kiểm tra hash assignment không tạo cohort bias.

**Bài 8.** Báo label coverage, tuổi cohort và quality metric tạm thời; ghi rõ quality gate chưa đủ maturity. Tiếp tục các hard operational/safety gates, không tuyên bố quality pass, và đánh giá lại khi cohort đủ 7 ngày.

**Bài 9.** Routing chỉ đổi model phục vụ request tương lai, không đảo ngược giao dịch đã tạo. Cần idempotency, audit log, compensating transactions hoặc quy trình xử lý thủ công có kiểm soát và đối soát downstream.

**Ghi nhớ:** Canary giới hạn blast radius khi candidate thực sự phục vụ một phần người dùng; shadow cho phép quan sát candidate trên bản sao request mà không để candidate quyết định response. Cả hai cần routing rõ ràng, metric theo version, đủ sample và các release gates đã định trước. Metric vận hành có thể xuất hiện ngay, nhưng quality labels có thể đến muộn và bị selection bias. Rollback phải được diễn tập, giữ artifact/runtime/config ổn định và tính đến cache, state, database cùng side effects. Mục tiêu là **phát hành có bằng chứng, phát hiện regression sớm và khôi phục an toàn trong thời gian đã cam kết**.
