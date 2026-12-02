# Cảnh báo suy giảm truy xuất, lỗi nạp dữ liệu và tăng chi phí

Một hệ thống RAG có thể vẫn trả HTTP 200 nhưng chất lượng và độ tin cậy đã suy giảm. Retriever trả về ít tài liệu hữu ích hơn, parser bắt đầu lỗi với một loại file mới, queue ingestion bị ùn tắc hoặc chi phí model tăng nhanh dù lưu lượng người dùng không đổi. Nếu chỉ theo dõi uptime và exception rate, nhóm vận hành thường phát hiện vấn đề muộn, sau khi người dùng đã nhận câu trả lời thiếu bằng chứng hoặc hóa đơn tăng bất thường.

Cảnh báo vận hành RAG cần kết hợp ba miền: chất lượng truy xuất, độ tin cậy của ingestion và mức tiêu thụ tài nguyên. Mỗi miền có tín hiệu, cửa sổ đo và cách xử lý khác nhau. Một cảnh báo tốt phải chỉ ra điều gì đang bất thường, phạm vi ảnh hưởng, mức độ khẩn cấp và bước điều tra đầu tiên. Cảnh báo dựa trên một metric đơn lẻ hoặc ngưỡng tùy ý dễ tạo nhiều false positive và làm đội vận hành bỏ qua tín hiệu quan trọng.

Trong module **SPRING_AI_RAG**, bài học này hướng dẫn thiết kế metric, baseline và alert rule cho retrieval, ingestion và cost; tích hợp số liệu với Spring AI, Micrometer và nền tảng quan sát; phân loại mức độ sự cố; kiểm thử cảnh báo và xây dựng runbook để khắc phục có kiểm soát.

## 1. Mục tiêu của cảnh báo RAG

Alerting không chỉ phát hiện dịch vụ ngừng hoạt động. Với RAG, cần phát hiện cả trường hợp pipeline vẫn chạy nhưng không còn tạo ra kết quả hữu ích.

Ba câu hỏi vận hành chính:

- **Retrieval:** hệ thống còn tìm được bằng chứng phù hợp, đúng tenant và đủ mới cho câu hỏi không?
- **Ingestion:** tài liệu mới hoặc thay đổi có được parse, chunk, embed và index đúng hạn không?
- **Cost:** chi phí cho một request hoặc một kết quả thành công có tăng bất thường không?

Cần phân biệt cảnh báo về sức khỏe kỹ thuật và cảnh báo về chất lượng. Vector store có thể khỏe về latency và availability nhưng trả về candidate không liên quan. Ingestion worker có thể không có exception nhưng bỏ qua một loại file do parser trả về danh sách rỗng. Chi phí tổng có thể tăng chỉ vì traffic tăng, trong khi cost per successful answer vẫn ổn định.

Một hệ thống alerting nên hướng tới phát hiện sớm, định vị được phạm vi ảnh hưởng, ưu tiên theo tác động người dùng và cung cấp bước hành động cụ thể.

## 2. Thiết kế ba miền tín hiệu

Có thể tổ chức dashboard và alert theo ba miền:

| Miền | Điều cần bảo vệ | Tín hiệu chính |
|---|---|---|
| Retrieval quality | Câu hỏi nhận được evidence phù hợp và đủ coverage | Recall@K offline, relevance, empty result rate, evidence coverage, citation validity |
| Ingestion reliability | Nguồn mới được chuyển thành dữ liệu truy xuất được | Success/failure rate, queue lag, stage latency, freshness, dead-letter count |
| Cost and capacity | Chi phí nằm trong ngân sách với chất lượng chấp nhận được | Token usage, cost/request, cost/successful answer, embedding volume, storage, cache hit |

Không nên gộp ba miền thành một điểm RAG health duy nhất. Điểm tổng có thể che giấu việc một thành phần đang suy giảm nghiêm trọng trong khi hai thành phần còn lại bình thường.

Mỗi miền cần owner, SLO hoặc mục tiêu, dashboard, alert rule và runbook riêng. Các miền vẫn nên liên kết qua trace ID, model version, pipeline version và thời gian để điều tra nguyên nhân chung.

## 3. Phân biệt metric, SLI, SLO và alert

- **Metric** là số đo được thu thập, ví dụ số request retrieval trong một phút.
- **SLI (Service Level Indicator)** là chỉ số phản ánh mức dịch vụ thực tế, ví dụ tỷ lệ truy vấn trả về evidence đủ điều kiện.
- **SLO (Service Level Objective)** là mục tiêu cho SLI trong một khoảng thời gian, ví dụ 99% truy vấn thuộc tập use case xác định đạt yêu cầu.
- **Alert** là thông báo khi một điều kiện vận hành cần được chú ý đã xảy ra.

Không phải metric nào cũng nên có alert. Một metric có thể hữu ích để phân tích xu hướng nhưng không đủ ý nghĩa để đánh thức on-call. Alert nên gắn với tác động người dùng, nguy cơ vi phạm SLO, mất dữ liệu hoặc chi phí vượt ngân sách.

Ví dụ, tổng số chunk trong vector store giảm có thể chỉ là một đợt xóa tài liệu hợp lệ. Nếu không xét deletion event, tenant scope và ingestion generation, cảnh báo có thể sai. Metric cần có ngữ cảnh và điều kiện diễn giải.

## 4. Xác định SLI retrieval phù hợp

Retrieval quality có nhiều chiều và không thể đo đầy đủ bằng latency hoặc số lượng kết quả.

Một tập SLI có thể gồm:

| SLI | Ý nghĩa | Cách đo |
|---|---|---|
| Recall@K | Tỷ lệ evidence liên quan được tìm thấy trong top K | Tập query có relevance labels |
| Precision@K | Tỷ lệ kết quả top K thực sự liên quan | Tập query có relevance labels |
| MRR | Vị trí của kết quả liên quan đầu tiên | Tập query có relevance labels |
| nDCG@K | Chất lượng thứ tự xếp hạng với relevance nhiều mức | Tập query có relevance labels |
| Evidence coverage | Tỷ lệ yêu cầu bằng chứng được context cuối hỗ trợ | Requirement/evidence annotations hoặc evaluator đã hiệu chỉnh |
| Empty result rate | Tỷ lệ truy vấn không có candidate | Online proxy |
| Authorized result rate | Tỷ lệ truy vấn có ít nhất một kết quả được phép | Online proxy |
| Citation validity | Tỷ lệ citation trỏ tới nguồn hợp lệ | Validator |
| Retrieval latency | Thời gian lấy candidate | Timer/trace |

Recall@K và precision@K cần ground truth hoặc relevance judgments. Không thể suy ra chính xác hai chỉ số này chỉ từ số lượng Document trả về trong production. Empty result rate là proxy hữu ích nhưng không chứng minh chất lượng: trả về 10 tài liệu không liên quan vẫn không phải retrieval tốt.

Nên dùng offline evaluation định kỳ để đo chất lượng thật và online proxy để phát hiện thay đổi nhanh giữa các lần đánh giá.

## 5. Theo dõi suy giảm chất lượng truy xuất

Các tín hiệu online có thể chỉ ra retrieval đang thay đổi:

- Tỷ lệ query có zero candidate tăng.
- Tỷ lệ query có candidate nhưng không có candidate qua ACL tăng.
- Điểm similarity hoặc reranker score phân phối thay đổi.
- Tỷ lệ context selection bỏ hết candidate tăng.
- Evidence coverage giảm.
- Tỷ lệ câu trả lời bị đánh dấu insufficient evidence tăng.
- Citation validation fail tăng.
- Query latency hoặc vector store error tăng.
- Một nhóm query, ngôn ngữ, tenant hoặc loại tài liệu suy giảm riêng.

Không đặt một ngưỡng similarity toàn cục nếu các model, collection hoặc loại query có phân phối score khác nhau. Score có thể thay đổi khi embedding model, normalization, distance metric hoặc corpus thay đổi.

Hãy so sánh theo nhóm có ý nghĩa như retrieval strategy, model version, collection generation và use case. Không đưa raw query hoặc document title thành metric label vì cardinality và nguy cơ lộ dữ liệu.

## 6. Tách lỗi retrieval khỏi kết quả rỗng hợp lệ

Zero result không nhất thiết là lỗi. Người dùng có thể hỏi điều không tồn tại trong corpus hoặc không có quyền xem tài liệu phù hợp.

Nên phân biệt các outcome:

| Outcome | Ý nghĩa | Xử lý |
|---|---|---|
| RESULTS_FOUND | Có candidate | Đo relevance/coverage tiếp |
| NO_MATCH | Search thành công nhưng không tìm thấy candidate | Theo dõi theo query class |
| FILTERED_BY_ACL | Candidate bị loại theo quyền | Kiểm tra policy nếu tỷ lệ bất thường |
| FILTERED_BY_POLICY | Candidate bị loại bởi điều kiện nghiệp vụ | Theo dõi policy/version |
| RETRIEVAL_ERROR | Backend hoặc adapter lỗi | Alert kỹ thuật |
| TIMEOUT | Không hoàn tất trong deadline | Alert theo latency/error budget |
| BUDGET_EMPTY | Không còn token cho context | Kiểm tra prompt/history budget |

Không cộng tất cả outcome vào một retrieval failure duy nhất. Nếu NO_MATCH được coi như lỗi backend, hệ thống sẽ báo động sai khi có query ngoài phạm vi. Nếu RETRIEVAL_ERROR bị gộp vào zero result, sự cố backend có thể bị che giấu.

## 7. Đo freshness và độ trễ cập nhật corpus

Một tài liệu có thể đã được upload nhưng chưa xuất hiện trong retrieval. Cần đo thời gian từ khi nguồn được chấp nhận đến khi tài liệu sẵn sàng truy xuất.

Các mốc thời gian:

- source_received_at
- ingestion_started_at
- parse_completed_at
- chunk_completed_at
- embedding_completed_at
- index_committed_at
- retrieval_visible_at

Freshness lag có thể tính:

\[
L_{freshness} = t_{retrieval\_visible} - t_{source\_received}
\]

Theo dõi p50, p95 và p99 theo loại tài liệu hoặc ingestion path. Đừng chỉ đo thời gian worker chạy; một job có thể hoàn tất nhưng index chưa visible do eventual consistency hoặc refresh delay.

Nếu nghiệp vụ yêu cầu tài liệu phải truy xuất được trong một khoảng thời gian, hãy đặt SLO cho freshness. Cảnh báo khi p95/p99 vượt mục tiêu hoặc có document quá hạn chưa đạt READY.

## 8. Các metric cần có cho ingestion

Ingestion gồm nhiều stage nên cần đo từng stage và toàn pipeline:

| Stage | Metric gợi ý |
|---|---|
| Receive/upload | accepted count, rejected count, bytes |
| Queue | queue depth, oldest message age, enqueue/dequeue rate |
| Parse/OCR | success, failure, duration, empty extraction |
| Normalize | validation failure, unsupported format |
| Chunk | document count, chunk count, empty chunk count |
| Embed | request count, token usage, rate limit, latency |
| Vector upsert | success/failure, batch size, duration |
| Metadata commit | commit failure, orphan record count |
| Publish/visibility | indexing lag, ready count, stale count |

Một chỉ số tổng thể như ingestion success rate có thể hữu ích, nhưng cần có stage metrics để định vị lỗi. Ví dụ parse success giảm còn embedding success vẫn bình thường vì các tài liệu parse lỗi chưa bao giờ tới embedding stage.

Định nghĩa rõ denominator. parse_success_rate nên là số parse thành công chia cho số parse attempts hợp lệ, không phải chia cho tổng số file upload nếu một số file bị từ chối trước parse theo policy.

## 9. Phát hiện lỗi ingestion theo stage

Các failure mode khác nhau cần alert khác nhau:

- Parser exception tăng sau khi triển khai phiên bản parser mới.
- OCR trả nội dung rỗng cho một loại scan.
- Chunker tạo zero chunk từ tài liệu có nội dung.
- Embedding provider trả rate limit hoặc dimension mismatch.
- Vector upsert lỗi do schema hoặc collection không tương thích.
- Metadata commit thất bại sau khi vector đã được ghi.
- Worker crash khiến message bị redeliver liên tục.
- Poison message tích lũy trong dead-letter queue.
- Một tenant có batch thất bại nhiều hơn các tenant khác.

Alert nên chứa stage, error_code, pipeline_version, provider và batch outcome ở dạng nhãn có cardinality giới hạn. Document ID và job ID có thể nằm trong log/trace có kiểm soát, không dùng làm metric label.

Không alert từng exception riêng lẻ nếu một batch có thể phát sinh hàng nghìn lỗi giống nhau. Hãy gom theo stage/error class và cửa sổ thời gian, đồng thời giữ một số mẫu log để điều tra.

## 10. Queue lag và backlog

Queue depth cao có thể là dấu hiệu worker không theo kịp nguồn vào, nhưng số lượng message không phản ánh thời gian chờ nếu tốc độ xử lý thay đổi.

Theo dõi ít nhất:

- Queue depth.
- Tuổi message cũ nhất.
- Enqueue rate.
- Dequeue/processing rate.
- Số job đang chạy.
- Retry count.
- Dead-letter count.
- Thời gian hoàn thành batch.

Oldest message age thường hữu ích hơn queue depth khi đặt cảnh báo freshness. Một queue có 10.000 message nhưng worker xử lý nhanh có thể ổn; một queue chỉ có 20 message nhưng message cũ đã chờ nhiều giờ có thể vi phạm SLA.

Nếu queue lag tăng liên tục, kiểm tra worker concurrency, provider rate limit, batch size, downstream capacity và poison message. Không tăng concurrency ngay nếu downstream đang bị rate limit; điều đó có thể làm sự cố nặng hơn.

## 11. Theo dõi tính toàn vẹn của index

Một pipeline có thể báo ingestion success nhưng index vẫn không nhất quán. Cần theo dõi các quan hệ giữa source, metadata, chunk và vector.

Các chỉ số hoặc phép reconciliation:

- Document READY nhưng không có chunk.
- Chunk có lineage nhưng thiếu vector record.
- Vector record không có lineage.
- Vector dimension khác manifest.
- Source revision mới nhưng index còn revision cũ.
- Document đã revoke nhưng vẫn truy xuất được.
- Metadata ACL version chậm hơn policy source.
- Chunk count lệch manifest dự kiến.
- Duplicate chunk hoặc duplicate vector ID tăng.

Đây thường là metric từ job reconciliation định kỳ, không phải metric realtime của từng request. Alert khi chênh lệch vượt ngưỡng hoặc tồn tại lâu hơn thời gian đồng bộ cho phép.

Một orphan record không nhất thiết phải xóa tự động. Có thể thuộc batch đang chạy. Reconciliation nên xét generation ID và checkpoint trước khi phân loại orphan.

## 12. Theo dõi chi phí theo từng operation

Chi phí RAG không chỉ là chi phí answer generation. Một request có thể tiêu tốn tài nguyên ở nhiều operation:

- Query rewriting.
- Query embedding.
- Multi-query retrieval.
- Reranking.
- Answer generation.
- Evaluation hoặc fact checking.
- Retry và fallback.
- Ingestion parsing/OCR.
- Document embedding và re-embedding.
- Vector storage và network/compute.

Nên gắn token usage và cost attribution với operation type, model/provider và pipeline version. Nếu không tách, nhóm vận hành có thể chỉ thấy tổng chi phí tăng mà không biết nguyên nhân đến từ answer generation, ingestion backlog hay evaluator chạy quá thường xuyên.

Với provider tính phí theo token, ước lượng:

\[
C_{model} =
T_{input} \times P_{input}
+
T_{output} \times P_{output}
\]

Trong đó giá phải lấy từ cấu hình billing có version và đơn vị phù hợp. Một số provider có giá theo request, cached token, batch, image hoặc model tier; công thức cần mở rộng theo bảng giá thực tế.

## 13. Chọn đơn vị chi phí có ý nghĩa

Theo dõi tổng chi phí là chưa đủ vì chi phí có thể tăng do lưu lượng tăng. Nên có các đơn vị chuẩn hóa:

| Chỉ số | Cách diễn giải |
|---|---|
| Cost per request | Chi phí trung bình cho mỗi request |
| Cost per successful answer | Chi phí trên mỗi câu trả lời đạt điều kiện chất lượng |
| Cost per tenant | Phân bổ chi phí theo tenant |
| Cost per 1,000 queries | So sánh giữa giai đoạn có lưu lượng khác nhau |
| Embedding cost per document | Chi phí nạp một tài liệu |
| Reindex cost | Chi phí rebuild một generation |
| Cost per covered requirement | Chi phí để hỗ trợ một yêu cầu bằng chứng |

Cost per successful answer thường phản ánh hiệu quả hơn cost per request, vì request bị lỗi hoặc bị abstain vẫn tiêu tốn tài nguyên nhưng không tạo kết quả được chấp nhận.

Không nên tối ưu cost bằng cách làm giảm chất lượng hoặc bỏ qua evaluator bắt buộc. Cần xem cost cùng retrieval quality, answer quality, citation validity và latency.

## 14. Phát hiện chi phí tăng bất thường

Một số tín hiệu cost:

- Input token/request tăng sau thay đổi prompt.
- Output token/request tăng do câu trả lời dài hơn.
- Query rewrite hoặc multi-query fan-out tăng.
- Retry rate tăng làm số lần gọi model tăng.
- Embedding token tăng do re-ingestion lặp.
- Evaluation calls tăng do policy chạy trên mọi request.
- Cache hit rate giảm.
- Model fallback chuyển sang model đắt hơn.
- Storage hoặc vector count tăng ngoài dự kiến.
- Cost per successful answer vượt ngân sách.

Để phát hiện bất thường, dùng baseline theo giờ/ngày, ngày trong tuần hoặc loại workload. Không dùng một ngưỡng tổng chi phí cố định nếu traffic có tính mùa vụ. Một đợt import lớn đã được lên lịch cũng có thể làm embedding cost tăng hợp lệ; cần đưa maintenance window hoặc batch budget vào hệ thống alert.

## 15. Xây dựng baseline và ngưỡng cảnh báo

Ngưỡng nên dựa trên mục tiêu dịch vụ, lịch sử và mức tác động. Có thể dùng ba loại:

- **Static threshold:** ngưỡng cố định, phù hợp cho giới hạn cứng như dead-letter queue phải bằng zero hoặc budget tối đa.
- **Baseline/anomaly:** so sánh với mức bình thường theo chu kỳ, phù hợp cho latency, token/request và cost.
- **SLO/error budget:** cảnh báo khi tốc độ tiêu thụ error budget đe dọa mục tiêu trong cửa sổ thời gian.

Ví dụ:

| Tín hiệu | Cách đặt ngưỡng |
|---|---|
| Retrieval timeout rate | Tỷ lệ lỗi vượt ngưỡng trong 5–10 phút |
| Evidence coverage | Giảm so với baseline trên tập query đủ lớn |
| Ingestion oldest age | Vượt freshness SLO |
| Dead-letter count | Tăng liên tục hoặc vượt số lượng cho phép |
| Cost per successful answer | Vượt budget trong nhiều cửa sổ |
| Embedding rate limit | Tăng đồng thời với queue lag |

Các con số cụ thể phải được hiệu chỉnh theo lưu lượng, corpus, model và SLA. Không sao chép ngưỡng minh họa vào production mà chưa có baseline.

## 16. Dùng nhiều cửa sổ thời gian và hysteresis

Một spike ngắn có thể không cần đánh thức on-call. Ngược lại, một suy giảm nhỏ nhưng kéo dài có thể tiêu thụ error budget nghiêm trọng.

Có thể dùng:

- Cửa sổ ngắn để phát hiện sự cố đột ngột.
- Cửa sổ dài để xác nhận xu hướng.
- Hysteresis để tránh alert liên tục bật/tắt quanh ngưỡng.
- Minimum sample count để tránh kết luận từ quá ít request.
- Cooldown hoặc grouping để gom cùng một sự cố.

Ví dụ, cảnh báo khi error rate vượt ngưỡng ở cả cửa sổ 5 phút và 30 phút, hoặc khi một SLO burn-rate vượt mức đã định. Với metric có volume thấp, dùng count/age thay vì tỷ lệ phần trăm không ổn định.

Không dùng for quá dài đến mức cảnh báo tới sau khi người dùng đã chịu ảnh hưởng đáng kể. Thời gian xác nhận phải cân bằng giữa false positive và thời gian phát hiện.

## 17. Phân cấp mức độ nghiêm trọng

Một phân loại tham khảo:

| Severity | Tác động | Ví dụ |
|---|---|---|
| Critical | Dịch vụ chính ngừng hoặc rủi ro dữ liệu nghiêm trọng | Retrieval toàn hệ thống không hoạt động; ACL bị bỏ qua |
| High | Nhiều request hoặc tenant bị ảnh hưởng | Evidence coverage giảm mạnh; ingestion backlog vượt SLA |
| Medium | Một stage hoặc một nhóm workload suy giảm | Parser lỗi với một định dạng; cost tăng ở một model |
| Low/Info | Cần theo dõi hoặc điều chỉnh | Baseline thay đổi sau release, chưa có tác động người dùng |

Severity phải phản ánh tác động, không chỉ mức metric vượt ngưỡng. Ví dụ vector store latency tăng nhẹ có thể Medium; vector store unavailable cho toàn bộ production có thể Critical.

Cảnh báo security như dữ liệu ngoài ACL xuất hiện trong retrieval cần quy trình incident riêng, không gộp vào cảnh báo chất lượng thông thường.

## 18. Thiết kế alert cho retrieval quality

Một alert retrieval có thể kết hợp proxy và quality evaluation:

- retrieval_error_ratio tăng.
- retrieval_empty_ratio tăng trên nhóm query có corpus coverage đã biết.
- evidence_coverage_ratio giảm trên tập query được gán requirement.
- citation_invalid_ratio tăng.
- retrieval_latency_p95 vượt SLO.
- authorized_result_ratio giảm bất thường.

Để giảm false positive:

1. Loại các query test, health check và workload ngoài phạm vi.
2. Phân nhóm theo collection, strategy và model version.
3. Yêu cầu sample count tối thiểu.
4. So sánh cùng tập query chuẩn trong offline evaluation.
5. Phân biệt NO_MATCH với backend error.
6. Xem xét các thay đổi corpus, ACL và deletion event đã được lên lịch.

Nếu offline Recall@K giảm nhưng online error rate bình thường, có thể là chất lượng embedding, chunking hoặc ranking. Nếu online empty rate tăng cùng vector timeout, nhiều khả năng là lỗi hạ tầng. Alert nên gợi ý những chiều cần đối chiếu.

## 19. Thiết kế alert cho ingestion reliability

Các alert quan trọng:

- Tỷ lệ parse/embedding/upsert failure vượt ngưỡng.
- Tuổi message cũ nhất vượt freshness objective.
- Dead-letter queue tăng hoặc có message tồn tại quá lâu.
- Ingestion throughput thấp hơn source arrival rate kéo dài.
- Document ở trạng thái PROCESSING quá thời hạn.
- Batch không tạo checkpoint READY.
- Reconciliation phát hiện orphan/missing vector vượt ngưỡng.
- Một pipeline version mới làm failure rate tăng đột ngột.

Cần có alert theo stage để định vị. Một cảnh báo tổng ingestion failed không đủ thông tin cho runbook.

Với tài liệu quan trọng, có thể theo dõi freshness theo source class hoặc business priority. Không để một batch dữ liệu thử nghiệm làm che khuất việc tài liệu chính sách có SLA cao bị chậm.

## 20. Thiết kế alert cho cost

Cost alert nên có cả absolute budget và normalized cost:

- Tổng cost theo ngày/giờ vượt ngân sách.
- Cost per successful answer tăng so với baseline.
- Token input/request tăng sau prompt release.
- Số model calls/request tăng ngoài dự kiến.
- Retry/evaluation calls tăng.
- Embedding cost per document tăng.
- Cache hit rate giảm và kéo theo model usage tăng.
- Model fallback dùng tier đắt hơn.
- Một tenant vượt budget đã thỏa thuận.

Khi alert cost kích hoạt, không tự động giảm model hoặc bỏ evaluator nếu điều đó ảnh hưởng yêu cầu chất lượng hoặc bảo mật. Hãy xác định operation tạo chi phí, mức ảnh hưởng và chính sách budget trước khi điều chỉnh.

Có thể có guardrail để giới hạn request hoặc tạm dừng batch ingestion theo tenant/workload, nhưng phải có fallback và thông báo trạng thái rõ ràng.

## 21. Tích hợp Spring AI và Micrometer

Spring AI cung cấp observability dựa trên Micrometer cho nhiều thành phần như ChatClient, ChatModel, EmbeddingModel và VectorStore ở các implementation được hỗ trợ. Các observation và metric này giúp đo thời gian, operation và một số usage metadata do provider cung cấp.

Tuy nhiên, metric mặc định không thể biết đầy đủ khái niệm nghiệp vụ như evidence coverage, freshness theo document, cost per successful answer hoặc ingestion batch completeness. Ứng dụng cần bổ sung custom metrics tại ranh giới nghiệp vụ.

Một bộ metric convention có thể gồm:

~~~text
rag.retrieval.requests
rag.retrieval.errors
rag.retrieval.empty
rag.retrieval.duration
rag.context.selected.documents
rag.context.selected.tokens
rag.evidence.coverage
rag.citation.invalid
rag.ingestion.documents
rag.ingestion.failures
rag.ingestion.stage.duration
rag.ingestion.queue.age
rag.ingestion.deadletter
rag.model.tokens
rag.model.calls
rag.cost.estimated
rag.cost.successful_answer
~~~

Tên trên là convention minh họa của ứng dụng, không khẳng định là tên metric mặc định do Spring AI xuất ra. Cần kiểm tra observation và metric thực tế của phiên bản Spring AI đang dùng.

## 22. Ghi custom metric với MeterRegistry

Có thể dùng MeterRegistry để ghi counter và timer cho các operation nghiệp vụ. Ví dụ:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public class RetrievalMetrics {

    private final Counter requests;
    private final Counter emptyResults;
    private final Counter errors;
    private final Timer duration;

    public RetrievalMetrics(MeterRegistry registry) {
        this.requests = registry.counter("rag.retrieval.requests");
        this.emptyResults = registry.counter("rag.retrieval.empty");
        this.errors = registry.counter("rag.retrieval.errors");
        this.duration = registry.timer("rag.retrieval.duration");
    }

    public void recordSuccess(Duration elapsed, int resultCount) {
        requests.increment();
        duration.record(elapsed);

        if (resultCount == 0) {
            emptyResults.increment();
        }
    }

    public void recordFailure(Duration elapsed) {
        requests.increment();
        errors.increment();
        duration.record(elapsed);
    }
}
~~~

Đây là ví dụ tối giản. Production thường cần tag có giới hạn như strategy, provider, collection_group hoặc outcome; không đưa raw query, document ID, user ID hay trace ID vào tag.

Nếu cần phân biệt NO_MATCH, FILTERED_BY_ACL và RETRIEVAL_ERROR, nên dùng outcome tag có tập giá trị hữu hạn hoặc counter riêng. Đảm bảo mọi request đều được tính vào denominator đúng một lần, tránh vừa record success vừa record failure.

## 23. Đo ingestion stage và queue age

Một stage có thể được đo bằng Timer, Counter và Gauge. Ví dụ:

~~~java
import io.micrometer.core.instrument.MeterRegistry;

import java.time.Duration;

public class IngestionStageMetrics {

    private final MeterRegistry registry;

    public IngestionStageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordStage(
            String stage,
            String outcome,
            Duration duration) {

        registry.counter(
            "rag.ingestion.stage.completed",
            "stage", stage,
            "outcome", outcome
        ).increment();

        registry.timer(
            "rag.ingestion.stage.duration",
            "stage", stage
        ).record(duration);
    }
}
~~~

stage và outcome phải là giá trị hữu hạn được kiểm soát trong code, ví dụ parse, chunk, embed, upsert và success, failure, skipped. Không dùng exception message hoặc tên file làm tag.

Queue age có thể được đo bằng Gauge hoặc tính từ timestamp của message cũ nhất. Với Gauge, cần quản lý vòng đời object được tham chiếu; không đăng ký Gauge với object tạm thời rồi để nó bị garbage collected. Nếu broker đã xuất metric queue lag, ưu tiên dùng số đo có thẩm quyền của broker.

## 24. Tính cost từ usage metadata

Cost attribution nên dựa trên usage thực tế do provider trả về khi có thể. Nếu usage không có, có thể ước lượng nhưng phải đánh dấu đó là estimated và ghi rõ nguồn giá.

Một record cost nội bộ có thể gồm:

- Operation type.
- Provider và model ID.
- Input token, output token hoặc embedding token.
- Cached token nếu provider phân biệt.
- Retry count.
- Price schedule version.
- Currency và billing unit.
- Request/trace reference.
- Tenant scope đã pseudonymize nếu cần phân bổ.

Không đưa tenant_id cardinality cao vào metric label. Có thể tổng hợp cost theo tenant trong billing table hoặc analytics store có kiểm soát, sau đó chỉ xuất metric theo nhóm workload hoặc budget tier.

Nếu giá provider thay đổi, phải version hóa price schedule. Nếu không, báo cáo chi phí lịch sử có thể bị tính lại bằng giá mới và làm sai xu hướng.

## 25. Định nghĩa alert rule có thể hành động

Một alert rule cần có:

- Tên ổn định.
- Điều kiện và cửa sổ thời gian.
- Severity.
- Scope ảnh hưởng.
- Owner/team nhận.
- Dashboard hoặc trace query liên quan.
- Runbook link.
- Hành động đầu tiên.
- Điều kiện clear hoặc recovery.

Ví dụ mô tả alert:

~~~yaml
alert: RagIngestionFreshnessBreached
expr: rag_ingestion_oldest_message_age_seconds > 1800
for: 10m
labels:
  severity: high
  service: spring-ai-rag
annotations:
  summary: "RAG ingestion queue is older than the freshness objective"
  description: "The oldest pending ingestion message has exceeded 30 minutes."
  runbook: "runbooks/rag/ingestion-freshness.md"
~~~

Đây là ví dụ cú pháp Prometheus alert rule; metric name và threshold phải khớp hệ thống thực tế. Không dùng YAML này nếu metric chưa được instrument hoặc đơn vị không phải giây.

Alert nên mô tả tác động. “Metric X lớn hơn 10” ít hữu ích hơn “tài liệu mới chưa truy xuất được trong hơn 30 phút”.

## 26. Alert theo SLO và error budget

Với SLO có lưu lượng đủ lớn, multi-window burn-rate alert giúp phát hiện khi error budget đang bị tiêu thụ quá nhanh.

Ví dụ SLI có thể là tỷ lệ request retrieval hoàn tất trong latency mục tiêu và có outcome kỹ thuật hợp lệ. Với quality SLI, có thể dùng tập query có nhãn hoặc một luồng đánh giá online được hiệu chỉnh.

Không nên đưa một evaluator model chưa được hiệu chỉnh thành nguồn chân lý duy nhất cho SLO. Nếu model judge thay đổi, tỷ lệ pass có thể thay đổi dù chất lượng thật không đổi.

Thiết kế burn-rate cần:

1. Xác định SLO và measurement window.
2. Xác định error budget.
3. Tính burn rate trên cửa sổ ngắn và dài.
4. Chọn ngưỡng theo mức độ khẩn cấp.
5. Kiểm tra sample count và độ tin cậy của SLI.
6. Kiểm thử với dữ liệu lịch sử trước khi bật paging.

Nếu traffic thấp, tỷ lệ phần trăm có thể biến động mạnh. Dùng số lỗi tuyệt đối, oldest age hoặc synthetic query phù hợp thay vì alert theo tỷ lệ trên vài request.

## 27. Tránh cardinality explosion

Metrics backend thường tạo time series theo mọi tổ hợp label. Nếu label chứa giá trị không giới hạn, số series có thể tăng rất nhanh.

Không dùng các trường sau làm metric label:

- Raw query hoặc query hash duy nhất cho mỗi request.
- Document ID, chunk ID hoặc source URI.
- User ID, conversation ID hoặc request ID.
- Exception message.
- Prompt text hoặc model response.
- Timestamp hoặc batch ID tùy ý.

Có thể dùng label có tập giá trị nhỏ:

- operation: retrieve, rerank, generate, evaluate.
- provider: một trong các provider cấu hình.
- model_family: nhóm model được quản lý.
- outcome: success, failure, no_match, timeout.
- stage: parse, chunk, embed, upsert.
- strategy: semantic, keyword, hybrid.

Chi tiết high-cardinality nên nằm trong trace hoặc event store có retention và quyền truy cập phù hợp. Metric chỉ giữ aggregate và dimension cần cho dashboard/alert.

## 28. Alert grouping, deduplication và routing

Một sự cố backend có thể kích hoạt hàng nghìn alert từ nhiều request. Alertmanager hoặc hệ thống tương đương nên nhóm theo service, environment, provider, stage và severity.

Ví dụ:

- Vector store unavailable có thể tạo nhiều retrieval timeout; gom thành một incident theo provider/cluster.
- Embedding provider rate limit có thể làm queue lag, ingestion freshness và cost retry cùng tăng; liên kết các alert thành một incident có nguyên nhân chung.
- Một parser release lỗi có thể chỉ ảnh hưởng PDF scan; nhóm theo parser version và file class.

Không group quá rộng đến mức che khuất tenant hoặc workload quan trọng. Nếu cần phân vùng tác động, dùng dimension đã kiểm soát và bảo vệ quyền truy cập.

Routing theo severity và owner. Critical/High có thể paging on-call; Medium tạo ticket hoặc thông báo nhóm; Info chỉ cập nhật dashboard. Cần có escalation nếu alert không được acknowledge trong thời gian quy định.

## 29. Thiết kế dashboard hỗ trợ alert

Dashboard nên cho thấy trạng thái và nguyên nhân, không chỉ nhiều biểu đồ.

Một dashboard tổng quan có thể chia:

**Retrieval**

- Request rate, error rate và p95/p99 latency.
- Empty/no-match và authorized result rate.
- Evidence coverage, citation validity.
- Candidate count, selected count và score distribution.

**Ingestion**

- Accepted/processed/failed documents.
- Queue depth và oldest message age.
- Stage success rate và duration.
- Dead-letter count, retry rate và freshness lag.
- Reconciliation mismatch.

**Cost**

- Cost theo operation/model.
- Input/output/embedding token.
- Cost per request và successful answer.
- Cache hit rate, retry calls và model fallback.
- Budget consumption theo ngày/tenant tier.

Dashboard nên có filter environment, model version, pipeline version, collection generation và workload class. Tránh filter theo raw user/document ID trên dashboard metric; dùng trace hoặc công cụ điều tra có kiểm soát cho từng request.

## 30. Runbook khi alert retrieval suy giảm

Khi alert retrieval quality kích hoạt:

1. Xác định thời điểm bắt đầu và phạm vi collection/tenant/use case.
2. Kiểm tra vector store availability, timeout và latency.
3. So sánh candidate count, empty rate và authorized result rate.
4. Kiểm tra embedding model/version, dimension và collection generation.
5. Kiểm tra thay đổi corpus, chunking, metadata filter và ACL.
6. Mở trace mẫu và context manifest để xem candidate nào bị loại.
7. Chạy tập query chuẩn để đo Recall@K, nDCG hoặc evidence coverage.
8. Kiểm tra reranker và query rewrite version.
9. Nếu có release gần đây, cân nhắc rollback cấu hình hoặc index generation.
10. Xác nhận metric phục hồi và quality evaluation đạt lại mục tiêu.

Không tăng top K ngay nếu nguyên nhân là ACL filter sai hoặc embedding dimension không tương thích. Tăng candidate có thể tăng chi phí và lộ rộng dữ liệu mà không khôi phục chất lượng.

## 31. Runbook khi ingestion lỗi hoặc backlog tăng

Khi alert ingestion kích hoạt:

1. Xác định queue, tenant, source class và pipeline version bị ảnh hưởng.
2. Kiểm tra oldest message age, enqueue/dequeue rate và worker concurrency.
3. Xem stage nào có failure rate hoặc latency tăng.
4. Kiểm tra parser/OCR, embedding provider, vector store và metadata database.
5. Xem retry và dead-letter queue; xác định poison message.
6. Kiểm tra quota, rate limit và credential rotation.
7. Xác minh checkpoint và idempotency trước khi replay batch.
8. Giảm tốc độ nhận batch hoặc điều chỉnh concurrency theo capacity downstream.
9. Replay job lỗi có giới hạn và theo dõi duplicate/orphan records.
10. Chạy reconciliation và synthetic retrieval sau khi backlog được xử lý.

Không xóa dead-letter message để làm dashboard sạch. Cần giữ payload tối thiểu theo policy hoặc reference tới source, xác định nguyên nhân và có quyết định retry/quarantine rõ ràng.

## 32. Runbook khi chi phí tăng

Khi alert cost kích hoạt:

1. So sánh tổng cost với request volume và cost per successful answer.
2. Phân rã theo operation, provider, model và workload.
3. Kiểm tra input/output token trung bình và phân phối.
4. Kiểm tra retry, multi-query fan-out, evaluation frequency và fallback.
5. Kiểm tra cache hit rate và prompt/context size.
6. Đối chiếu thay đổi prompt, model, chunking hoặc ingestion batch.
7. Xác định cost tăng do traffic hợp lệ hay inefficiency.
8. Áp dụng budget guardrail đã được phê duyệt.
9. Đo lại quality, latency và citation sau khi tối ưu.
10. Cập nhật forecast và cảnh báo budget.

Không hạ model hoặc bỏ bước kiểm chứng chỉ để giảm hóa đơn mà chưa đánh giá tác động. Có thể ưu tiên cache an toàn, giảm duplicate retrieval, giới hạn fan-out, rút gọn context không cần thiết hoặc điều chỉnh batch size.

## 33. Kiểm thử alert trước khi production

Alert rule cần được kiểm thử giống code. Các trường hợp nên có:

- Metric tăng qua ngưỡng và giữ đủ thời gian.
- Metric chỉ spike ngắn rồi phục hồi.
- Traffic thấp không đủ sample.
- Metric bị thiếu hoặc exporter ngừng hoạt động.
- Một tenant/workload suy giảm nhưng phần còn lại bình thường.
- Parser hoặc model release mới làm failure rate tăng.
- Cost tăng do traffic tăng hợp lệ.
- Cost per successful answer tăng dù request rate ổn định.
- Queue lag tăng nhưng worker throughput vẫn cao.
- Dead-letter tăng do một poison message lặp lại.
- Recovery xảy ra và alert tự clear đúng cách.

Có thể dùng rule unit tests hoặc replay dữ liệu lịch sử trong môi trường staging. Không thử nghiệm bằng cách cố tình gây sự cố trên production nếu chưa có kế hoạch kiểm soát.

Cần kiểm tra cả routing, grouping, escalation, silence và runbook link. Một alert đúng metric nhưng gửi sai đội vẫn là alert vận hành thất bại.

## 34. Kiểm soát alert fatigue

Quá nhiều alert làm giảm khả năng phản ứng. Các dấu hiệu alert fatigue:

- Cùng một sự cố phát nhiều alert trùng.
- Alert không có hành động rõ.
- Ngưỡng kích hoạt liên tục do traffic thấp.
- Alert không tự clear sau recovery.
- Cảnh báo không gắn owner hoặc runbook.
- Nhiều alert Medium paging như Critical.
- Đội vận hành thường xuyên mute toàn bộ nhóm alert.

Nên review định kỳ:

- Tỷ lệ alert actionable.
- False positive và false negative đã biết.
- Thời gian acknowledge và resolve.
- Số alert trùng trên một incident.
- Alert bị silence lâu.
- Alert không có runbook.
- Sự cố người dùng gặp nhưng không có alert tương ứng.

Sau mỗi incident, cập nhật rule và runbook dựa trên bằng chứng. Không chỉ tăng threshold để giảm số thông báo; điều đó có thể che sự cố thật.

## 35. Bảo mật và quyền riêng tư trong telemetry

Alert payload và dashboard có thể chứa tenant, document ID, query hoặc thông tin chi phí. Chỉ đưa dữ liệu cần thiết vào thông báo.

Nguyên tắc:

- Không gửi raw prompt, document text hoặc model completion qua alert.
- Không đưa API key, token hoặc credential vào label/annotation.
- Pseudonymize tenant/principal khi cần phân tích.
- Giới hạn quyền truy cập dashboard và alert channel.
- Đặt retention cho metric, trace và event.
- Dùng error code thay vì exception message chứa payload.
- Audit truy cập dashboard có dữ liệu nhạy cảm.
- Tách audit/security incident khỏi cảnh báo chất lượng thông thường.

Một alert có thể được chuyển tiếp qua email, chat hoặc paging provider; vì vậy nội dung nên được coi là dữ liệu có thể lan ra nhiều hệ thống. Hãy giữ thông báo ngắn, có mã sự cố và link tới hệ thống nội bộ được bảo vệ.

## 36. Ví dụ ma trận alert

Bảng dưới đây minh họa cách kết hợp điều kiện, severity và hành động:

| Alert | Điều kiện tham khảo | Severity | Hành động đầu tiên |
|---|---|---|---|
| RetrievalBackendUnavailable | Error/timeout cao liên tục | Critical | Kiểm tra vector store/provider |
| RetrievalEmptyRateHigh | Empty rate tăng trên cohort đủ sample | Medium/High | Kiểm tra corpus, filter và query distribution |
| EvidenceCoverageDrop | Coverage giảm so với baseline | High | Chạy golden query và mở context manifest |
| CitationInvalidRateHigh | Citation validator fail tăng | High | Kiểm tra source mapping và prompt |
| IngestionFreshnessBreached | Oldest age vượt freshness SLO | High | Kiểm tra queue và worker |
| IngestionDeadLetterGrowing | DLQ tăng liên tục | Medium/High | Phân loại poison message |
| ParserFailureSpike | Parse error tăng sau release | Medium/High | So sánh parser version và file class |
| EmbeddingRateLimited | Rate limit cùng queue lag tăng | Medium | Kiểm tra quota và concurrency |
| RagCostBudgetBurn | Cost burn vượt ngân sách | High | Phân rã operation/model |
| CostPerSuccessfulAnswerAnomaly | Cost normalized tăng kéo dài | Medium/High | Kiểm tra token, retry và cache |

Điều kiện và severity phải được hiệu chỉnh theo SLO, workload và mức tác động. Bảng không thay thế alert rule thực tế.

## 37. Quy trình triển khai

Có thể triển khai theo thứ tự:

1. Xác định owner và SLI/SLO cho retrieval, ingestion và cost.
2. Chuẩn hóa outcome code và denominator cho từng metric.
3. Bật instrumentation sẵn có của Spring AI/Micrometer.
4. Bổ sung custom counters, timers và gauges cho nghiệp vụ.
5. Thu thập usage metadata để phân bổ token và cost theo operation.
6. Xây dựng baseline theo model, collection, workload và thời gian.
7. Thiết kế alert static, anomaly hoặc SLO burn-rate phù hợp.
8. Phân cấp severity, owner, routing và runbook.
9. Kiểm thử alert với dữ liệu lịch sử và tình huống mô phỏng.
10. Triển khai dashboard cùng trace link và context manifest reference.
11. Theo dõi false positive, alert fatigue và thời gian khắc phục.
12. Review ngưỡng sau release hoặc thay đổi provider/model.

Nên bắt đầu với một số alert có tác động cao: retrieval backend error, evidence coverage drop, ingestion freshness breach và cost per successful answer anomaly. Sau khi có baseline ổn định, mở rộng dần theo từng workload.

## 38. Checklist trước khi phát hành

- Retrieval, ingestion và cost có SLI/SLO hoặc mục tiêu rõ ràng.
- Offline retrieval quality được đo bằng tập query có relevance labels.
- Online proxy không bị diễn giải nhầm thành Recall@K hoặc Precision@K.
- NO_MATCH, FILTERED_BY_ACL, RETRIEVAL_ERROR và TIMEOUT được phân biệt.
- Có metric cho candidate, authorized result, evidence coverage và citation validity.
- Ingestion có metric theo stage, queue age, throughput và dead-letter.
- Freshness được đo từ source receipt tới retrieval visibility.
- Cost được phân rã theo operation, model/provider và workload.
- Có cost per successful answer và budget guardrail.
- Giá model và usage được version hóa.
- Metric label chỉ dùng tập giá trị có cardinality giới hạn.
- Raw query, document ID và user ID không được đưa vào metric label.
- Alert có severity, owner, action, runbook và recovery condition.
- Ngưỡng được hiệu chỉnh bằng baseline và sample count.
- Có cửa sổ thời gian, hysteresis và grouping phù hợp.
- Có dashboard cho retrieval, ingestion và cost.
- Alert rule đã được kiểm thử với spike, sustained failure và recovery.
- Routing và escalation đã được xác minh.
- Telemetry không làm lộ prompt, tài liệu hoặc secret.
- Alert fatigue được review sau incident và theo lịch.

Cảnh báo RAG có giá trị khi kết nối được tín hiệu kỹ thuật với tác động lên bằng chứng, độ mới của corpus và chi phí cho kết quả hữu ích. Spring AI cùng Micrometer cung cấp nền tảng instrumentation cho model, embedding và vector store; ứng dụng bổ sung metric nghiệp vụ cho evidence coverage, ingestion freshness và cost attribution. Khi outcome được phân loại rõ, ngưỡng dựa trên baseline/SLO, alert có owner và runbook, nhóm vận hành có thể phát hiện suy giảm sớm và khắc phục đúng lớp thay vì phản ứng bằng cách tăng top K, tăng concurrency hoặc giảm model một cách thiếu căn cứ.

## Tài liệu tham khảo

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Boot — Metrics and Monitoring](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Meter Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Google SRE — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
