# Thiết lập cảnh báo cho độ trễ, lỗi nhập liệu và dữ liệu chưa được cập nhật

## Bối cảnh

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, ứng dụng Spring AI dùng `EmbeddingModel` để chuyển văn bản thành vector và `VectorStore` để lưu trữ, tìm kiếm nội dung theo mức tương đồng ngữ nghĩa. Một hệ thống có thể vẫn trả HTTP 200 nhưng chất lượng phục vụ đã suy giảm: truy vấn mất nhiều giây, pipeline ingest liên tục loại bỏ tài liệu, hoặc vector store chưa nhận được phiên bản tài liệu mới nhất. Nếu chỉ theo dõi trạng thái tiến trình và số request, những vấn đề này có thể bị phát hiện muộn.

Cảnh báo vận hành cần tập trung vào các dấu hiệu ảnh hưởng trực tiếp đến người dùng và tính mới của tri thức. Bài này hướng dẫn xây dựng cảnh báo cho ba nhóm:

- **Độ trễ:** thời gian embedding, tìm kiếm vector và toàn bộ request vượt mục tiêu.
- **Lỗi nhập liệu (ingestion):** tài liệu hoặc chunk bị từ chối, lỗi parse, lỗi gọi embedding, lỗi ghi vector hoặc backlog tăng.
- **Dữ liệu chưa được cập nhật (freshness):** lần đồng bộ thành công quá lâu, watermark xử lý bị tụt hoặc partition không tiến triển.

Các ví dụ sử dụng Spring Boot Actuator, Micrometer và Prometheus. Tên metric trong ví dụ là metric tùy chỉnh do ứng dụng định nghĩa; cần thống nhất tên, đơn vị, label và semantics giữa code, Prometheus và dashboard. Các ngưỡng là giá trị minh họa, phải hiệu chỉnh theo SLO, lịch ingest và đặc điểm dữ liệu thực tế.

## 1. Xác định tín hiệu và mục tiêu cảnh báo

Trước khi viết rule, hãy xác định từng cảnh báo cần phát hiện điều gì và người nhận phải làm gì khi nó kích hoạt. Một cảnh báo tốt có bốn thuộc tính:

1. Có thể đo bằng một tín hiệu đáng tin cậy.
2. Gắn với ảnh hưởng cụ thể, chẳng hạn truy vấn chậm hoặc tài liệu mới chưa xuất hiện.
3. Có ngưỡng và khoảng thời gian đủ để phân biệt sự cố với dao động ngắn.
4. Có người hoặc nhóm chịu trách nhiệm cùng hướng xử lý ban đầu.

Không nên tạo cảnh báo cho mọi exception hoặc mọi metric. Quá nhiều cảnh báo ít giá trị khiến người trực vận hành bỏ qua cảnh báo quan trọng. Nên phân biệt cảnh báo cần hành động ngay (page) với cảnh báo cần điều tra trong giờ làm việc (ticket hoặc notification).

### 1.1. Xác định SLI và SLO

SLI (Service Level Indicator) là chỉ số phản ánh chất lượng thực tế. SLO (Service Level Objective) là mục tiêu đặt cho chỉ số đó trong một khoảng thời gian.

Ví dụ:

| Khía cạnh | SLI | SLO minh họa |
|---|---|---|
| Độ trễ truy vấn | p95 thời gian tìm kiếm vector | 95% truy vấn dưới 1 giây trong cửa sổ đánh giá |
| Độ tin cậy ingest | Tỷ lệ tài liệu ingest thất bại | Tỷ lệ lỗi dưới 1% trong 30 phút |
| Freshness | Độ trễ từ thời điểm nguồn cập nhật đến watermark đã xử lý | Dữ liệu đến trong vòng 15 phút sau khi nguồn phát sinh |
| Backlog | Số tài liệu đang chờ xử lý | Backlog không vượt ngưỡng trong thời gian kéo dài |

Các con số trên chỉ là ví dụ để minh họa cách đặt mục tiêu. Với một workload ingest theo lịch hàng đêm, cảnh báo dữ liệu cũ sau 15 phút có thể không phù hợp. Ngược lại, một kho tri thức hỗ trợ vận hành gần thời gian thực có thể cần ngưỡng ngắn hơn.

SLO nên được xác định theo nhu cầu người dùng và hợp đồng dữ liệu. Cảnh báo được kích hoạt khi tín hiệu cho thấy mục tiêu đang hoặc sắp bị vi phạm, thay vì chỉ vì một giá trị bất thường thoáng qua.

### 1.2. Phân biệt ba loại tín hiệu

- **Metric:** dùng để đo xu hướng và tính tỷ lệ, percentile, backlog hoặc tuổi dữ liệu.
- **Log:** giải thích một lần ingest hoặc truy vấn cụ thể thất bại ở đâu, với mã lỗi nào.
- **Trace:** cho biết thời gian được tiêu tốn ở bước parse, embedding, ghi vector, truy vấn hoặc bước gọi dịch vụ khác.

Metric thường kích hoạt cảnh báo; log và trace giúp điều tra nguyên nhân. Không đưa văn bản tài liệu, câu hỏi người dùng hoặc vector vào label metric.

## 2. Đo độ trễ trong pipeline embedding và truy xuất

Một request RAG hoặc tìm kiếm ngữ nghĩa có thể trải qua nhiều bước:

~~~text
HTTP request
   |
   v
Validate / normalize query
   |
   v
EmbeddingModel
   |
   v
VectorStore similarity search
   |
   v
Post-filter / authorization
   |
   v
Response
~~~

Đo riêng từng bước giúp xác định nơi phát sinh chậm trễ. Nếu chỉ đo thời gian HTTP tổng, không thể biết nguyên nhân đến từ nhà cung cấp embedding, database, filter hay phần xử lý trong ứng dụng.

Các metric hữu ích:

| Metric | Ý nghĩa | Loại đo |
|---|---|---|
| `rag_embedding_call_duration_seconds` | Thời gian gọi mô hình embedding | Timer/histogram |
| `rag_vector_search_duration_seconds` | Thời gian tìm kiếm trong VectorStore | Timer/histogram |
| `rag_query_pipeline_duration_seconds` | Tổng thời gian xử lý truy vấn | Timer/histogram |
| `rag_embedding_requests_total` | Số lần gọi mô hình theo outcome | Counter |
| `rag_vector_search_requests_total` | Số lần tìm kiếm theo outcome | Counter |

Với Timer của Micrometer, Prometheus có thể nhận các series histogram như `_bucket`, `_count` và `_sum` khi cấu hình histogram phù hợp. Percentile p95 có thể tính từ histogram bucket. Cần bật histogram cho các timer cần cảnh báo percentile; client-side percentile không thay thế được histogram tổng hợp giữa nhiều instance.

### 2.1. Ghi nhận Timer bằng Micrometer

Ví dụ đo thời gian tìm kiếm vector:

~~~java
@Service
public class MeasuredVectorSearch {

    private final VectorStore vectorStore;
    private final MeterRegistry meterRegistry;

    public MeasuredVectorSearch(
            VectorStore vectorStore,
            MeterRegistry meterRegistry) {
        this.vectorStore = vectorStore;
        this.meterRegistry = meterRegistry;
    }

    public List<Document> search(SearchRequest request) {
        Timer.Sample sample = Timer.start(meterRegistry);
        String outcome = "success";

        try {
            return vectorStore.similaritySearch(request);
        }
        catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("rag.vector.search")
                .description("Time spent searching the vector store")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                    Duration.ofMillis(250),
                    Duration.ofMillis(500),
                    Duration.ofSeconds(1),
                    Duration.ofSeconds(2))
                .register(meterRegistry));
        }
    }
}
~~~

Đây là ví dụ minh họa cách đo một ranh giới trong ứng dụng. Trong code thực tế, có thể tạo Timer một lần khi khởi tạo bean và dùng lại thay vì đăng ký lại ở mỗi lần gọi. Nếu cần tag như backend hoặc operation, chỉ dùng giá trị có số lượng hữu hạn. Không gắn query text, document ID, request ID hoặc tenant ID tùy ý vào tag.

Cần đo riêng thời gian gọi embedding model. Nếu `VectorStore` tự thực hiện embedding cho truy vấn, hãy đặt instrumentation ở adapter hoặc quan sát Spring phù hợp để không đo trùng một lần gọi. Nếu ứng dụng tự gọi `EmbeddingModel` rồi truyền vector sang bước khác, Timer nên bao quanh chính lời gọi mô hình đó.

### 2.2. Chọn percentile và cửa sổ thời gian

Độ trễ trung bình dễ che khuất một nhóm request rất chậm. p95 thể hiện mức mà 95% request hoàn thành không vượt qua; p99 hữu ích cho hệ thống có lưu lượng lớn hoặc yêu cầu nghiêm ngặt. Nên xem cả p50, p95 và p99 trên dashboard, nhưng chỉ tạo cảnh báo cho percentile có thể dẫn đến hành động rõ ràng.

Một cảnh báo p95 thường cần:
- Cửa sổ đủ dài để có mẫu đại diện, ví dụ 5 phút.
- Khoảng `for` để tránh kích hoạt vì một đợt tăng ngắn.
- Điều kiện lưu lượng tối thiểu để percentile không bị diễn giải từ vài request.
- Phân tách theo service hoặc operation, không phân tách theo từng request.

Với hệ thống ít request, có thể dùng thời gian tối đa hoặc tỷ lệ request vượt ngưỡng trong một cửa sổ dài hơn thay vì dựa riêng vào p95.

## 3. Theo dõi lỗi nhập liệu và pipeline ingest

Pipeline ingest thường gồm:

~~~text
Source / upload / connector
          |
          v
Validate and parse
          |
          v
Normalize and chunk
          |
          v
EmbeddingModel
          |
          v
VectorStore.add / update / delete
          |
          v
Commit watermark and report success
~~~

Một tài liệu có thể thất bại ở từng giai đoạn. Nếu chỉ đếm lỗi HTTP, hệ thống có thể bỏ sót job chạy nền thất bại hoặc tài liệu bị từ chối trước khi vào pipeline.

### 3.1. Phân loại lỗi

Nên phân loại lỗi theo giai đoạn và nguyên nhân ổn định:

| Giai đoạn | Ví dụ lỗi | Hành động ban đầu |
|---|---|---|
| Validate | Định dạng không hỗ trợ, thiếu trường bắt buộc, file rỗng | Kiểm tra hợp đồng nguồn và phản hồi cho bên gửi |
| Parse | File hỏng, parser timeout, không trích xuất được văn bản | Kiểm tra file, parser và giới hạn kích thước |
| Chunk | Nội dung vượt giới hạn, cấu trúc không xử lý được | Kiểm tra preprocessing và cấu hình chunker |
| Embedding | Timeout, rate limit, lỗi xác thực, vector sai chiều | Kiểm tra provider, retry policy, model spec |
| VectorStore | Mất kết nối, schema không tương thích, lỗi ghi | Kiểm tra database, migration, dimensions và dung lượng |
| Commit/state | Ghi vector thành công nhưng không cập nhật trạng thái nguồn | Kiểm tra transaction, idempotency và checkpoint |

Tách lỗi dữ liệu đầu vào (permanent/rejected) khỏi lỗi hạ tầng có thể retry. Một file sai định dạng thường không tự hết lỗi sau khi retry; lỗi timeout từ nhà cung cấp có thể hồi phục. Nếu gộp chúng vào một tỷ lệ duy nhất, nhóm vận hành khó biết cần sửa dữ liệu hay khôi phục dịch vụ.

### 3.2. Đếm kết quả ingest

Có thể tạo Counter cho số tài liệu xử lý theo outcome:

~~~java
@Component
public class IngestionMetrics {

    private final MeterRegistry registry;

    public IngestionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSuccess(String dataset) {
        Counter.builder("rag.ingest.documents")
            .tag("dataset", dataset)
            .tag("outcome", "success")
            .register(registry)
            .increment();
    }

    public void recordFailure(String dataset, String stage, String reason) {
        Counter.builder("rag.ingest.documents")
            .tag("dataset", dataset)
            .tag("outcome", "failure")
            .tag("stage", stage)
            .tag("reason", reason)
            .register(registry)
            .increment();
    }
}
~~~

Các giá trị `dataset`, `stage`, `reason` phải thuộc danh mục hữu hạn đã định nghĩa. Ví dụ reason có thể là `invalid_format`, `parse_timeout`, `provider_rate_limit`, `vector_store_unavailable`. Không dùng exception message làm label vì nội dung có thể chứa dữ liệu riêng tư và tạo cardinality không giới hạn.

Với một pipeline có retry, hãy quyết định Counter đếm lần thử hay tài liệu cuối cùng. Có thể tạo hai metric riêng: số lần thử xử lý và số tài liệu kết thúc thành công/thất bại. Nếu một tài liệu retry ba lần rồi thành công, tỷ lệ tài liệu thất bại cuối cùng phải phản ánh thành công; metric retry vẫn cho biết hệ thống đang chịu áp lực.

### 3.3. Theo dõi backlog và tuổi job

Tỷ lệ lỗi không phát hiện được trường hợp queue ngừng tiêu thụ nhưng không có job nào kết thúc để tạo thêm lỗi. Vì vậy, cần theo dõi:
- Số job đang chờ.
- Tuổi của job cũ nhất.
- Số job đang retry hoặc chuyển sang dead-letter queue.
- Tốc độ tiếp nhận so với tốc độ xử lý.
- Thời gian từ lúc nguồn gửi tài liệu đến lúc hoàn thành ghi vector.

Backlog tăng liên tục có thể báo hiệu worker thiếu tài nguyên, nhà cung cấp embedding bị throttling hoặc VectorStore chậm. Một backlog lớn nhưng được xử lý nhanh có thể không cần page; tuổi job vượt SLA thường là tín hiệu tốt hơn.

## 4. Đo độ mới của dữ liệu (data freshness)

Freshness là khoảng thời gian từ lúc dữ liệu nguồn được tạo hoặc cập nhật đến lúc phiên bản đó có thể được truy xuất trong hệ thống. Cần xác định rõ mốc thời gian đang đo. Thời điểm job bắt đầu không chứng minh dữ liệu đã có trong VectorStore; nên ghi nhận watermark sau khi mọi bước cần thiết hoàn tất.

Có hai kiểu workload phổ biến:

- **Batch theo lịch:** ví dụ đồng bộ tài liệu mỗi giờ. Theo dõi thời điểm lần chạy thành công gần nhất và so với lịch dự kiến cùng grace period.
- **Streaming hoặc ingest liên tục:** theo dõi event-time watermark hoặc độ trễ của partition. Chỉ số nên phản ánh dữ liệu nguồn mới nhất đã được xử lý hoàn chỉnh.

### 4.1. Ghi nhận thời điểm cập nhật thành công

Với batch, có thể duy trì gauge timestamp của lần ingest hoàn tất gần nhất cho mỗi dataset:

~~~java
@Component
public class DatasetFreshness {

    private final AtomicLong lastSuccessEpochSeconds =
        new AtomicLong(0);

    public DatasetFreshness(MeterRegistry registry) {
        Gauge.builder(
                "rag.dataset.last_success_timestamp",
                lastSuccessEpochSeconds,
                AtomicLong::get)
            .description("Unix timestamp of the last completed dataset ingestion")
            .tag("dataset", "knowledge-base")
            .register(registry);
    }

    public void markCompleted(Instant completedAt) {
        lastSuccessEpochSeconds.set(completedAt.getEpochSecond());
    }
}
~~~

Trong triển khai thật, state cần được cập nhật sau khi ghi vector và checkpoint đã commit thành công. Nếu có nhiều instance, gauge trong bộ nhớ của một instance không đủ đại diện cho toàn bộ dataset; hãy đọc timestamp từ trạng thái bền vững hoặc xuất metric từ một nguồn thống nhất. Không cập nhật timestamp thành công chỉ vì job được khởi chạy.

Với streaming, nên lưu watermark đã xử lý cho từng partition. Độ trễ được tính từ thời điểm hiện tại đến watermark của partition. Nếu một partition bị kẹt, metric tổng hợp phải phản ánh partition chậm nhất, thay vì chỉ lấy partition mới nhất.

### 4.2. Xác định lịch và grace period

Giả sử dữ liệu nguồn được đồng bộ mỗi 30 phút. Một cảnh báo có thể bắt đầu khi lần cập nhật thành công gần nhất cũ hơn 45 phút, gồm chu kỳ 30 phút và 15 phút grace. Nếu job có thể chạy lâu, cần tính thêm thời gian xử lý bình thường.

Không đặt freshness threshold giống nhau cho tất cả dataset. Ví dụ:
- Tài liệu chính sách cập nhật theo ngày có thể chấp nhận tuổi dữ liệu nhiều giờ.
- Danh mục sản phẩm có thể cần cập nhật trong vài phút.
- Dữ liệu sự kiện streaming có thể cần watermark không trễ quá một khoảng ngắn.
- Dataset không có lịch cập nhật trong ngày nghỉ cần áp dụng calendar hoặc maintenance window.

Một dataset không có thay đổi mới không nhất thiết là dữ liệu stale. Hãy phân biệt “nguồn không có dữ liệu mới” với “pipeline chưa xử lý dữ liệu mới”. Có thể theo dõi heartbeat từ nguồn hoặc watermark nguồn để biết hệ thống có nhận được tín hiệu hoạt động hay không.

## 5. Ví dụ cảnh báo Prometheus

Ví dụ dưới đây giả định ứng dụng xuất các metric đã mô tả:
- `rag_vector_search_duration_seconds_bucket` là histogram thời gian tìm kiếm.
- `rag_ingest_documents_total` là counter theo dataset và outcome.
- `rag_dataset_last_success_timestamp_seconds` là gauge Unix timestamp của lần ingest hoàn tất.
- `rag_ingest_partition_watermark_timestamp_seconds` là gauge watermark đã xử lý theo dataset và partition.

Tên metric Prometheus thực tế phải khớp với exporter đang sử dụng. Nếu tên Micrometer được chuyển đổi hoặc thêm hậu tố khác, hãy kiểm tra endpoint `/actuator/prometheus` trước khi áp dụng rule.

### 5.1. Cảnh báo p95 vector search

~~~yaml
groups:
  - name: rag-latency
    rules:
      - alert: RagVectorSearchP95High
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, service) (
              rate(rag_vector_search_duration_seconds_bucket[5m])
            )
          ) > 1.5
          and
          sum by (service) (
            rate(rag_vector_search_duration_seconds_count[5m])
          ) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Vector search p95 latency is high"
          description: "Service {{ $labels.service }} has p95 vector search latency above 1.5 seconds for 10 minutes."
          runbook: "Check vector store latency, database load, index health and query filters."
~~~

Trong ví dụ, cảnh báo chỉ kích hoạt khi p95 vượt 1,5 giây liên tục 10 phút và có lưu lượng đủ lớn. Các giá trị cần được điều chỉnh theo SLO. Nếu metric không có label `service`, hãy bỏ label đó khỏi phép tổng hợp.

Nên có cảnh báo riêng cho embedding provider latency nếu đây là bước do ứng dụng gọi trực tiếp. Điều đó giúp phân biệt nhà cung cấp chậm với vector store chậm.

### 5.2. Cảnh báo tỷ lệ ingest thất bại

~~~yaml
groups:
  - name: rag-ingestion
    rules:
      - alert: RagIngestionFailureRateHigh
        expr: |
          (
            sum by (dataset) (
              rate(rag_ingest_documents_total{outcome="failure"}[5m])
            )
            /
            clamp_min(
              sum by (dataset) (
                rate(rag_ingest_documents_total[5m])
              ),
              0.001
            )
          ) > 0.05
          and
          sum by (dataset) (
            rate(rag_ingest_documents_total[5m])
          ) > 0.01
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Ingestion failure rate is high"
          description: "Dataset {{ $labels.dataset }} has an ingestion failure rate above 5%."
          runbook: "Inspect failure stage and reason, provider errors, parser logs and vector store health."
~~~

Rule dùng tỷ lệ để tránh cảnh báo khi chỉ có một lỗi đơn lẻ trên lưu lượng rất thấp. Với dataset ít tài liệu, có thể dùng cảnh báo theo số lỗi tuyệt đối hoặc theo từng batch thay vì rate. Cần bảo đảm Counter tăng đúng một lần cho mỗi kết quả cuối cùng nếu muốn tỷ lệ phản ánh tỷ lệ tài liệu.

### 5.3. Cảnh báo batch không cập nhật

~~~yaml
groups:
  - name: rag-freshness
    rules:
      - alert: RagDatasetNotUpdated
        expr: |
          time() - rag_dataset_last_success_timestamp_seconds{dataset="knowledge-base"} > 5400
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Knowledge base has not been updated"
          description: "The last completed ingestion for knowledge-base is older than 90 minutes."
          runbook: "Check scheduler, source availability, ingestion queue and the last successful checkpoint."
~~~

Rule này giả định dataset được cập nhật theo lịch đủ thường xuyên để 90 phút là bất thường. Nếu lịch chạy mỗi ngày, hãy tăng ngưỡng và thêm grace phù hợp. Có thể tạo rule riêng cho từng dataset với SLA khác nhau.

### 5.4. Cảnh báo partition bị tụt watermark

~~~yaml
groups:
  - name: rag-stream-freshness
    rules:
      - alert: RagIngestionWatermarkLagHigh
        expr: |
          time() -
          min by (dataset) (
            rag_ingest_partition_watermark_timestamp_seconds
          ) > 900
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "An ingestion partition is behind"
          description: "At least one partition in dataset {{ $labels.dataset }} has a watermark older than 15 minutes."
          runbook: "Identify the delayed partition, inspect consumer lag and retry/dead-letter queue."
~~~

Phép `min by (dataset)` lấy watermark cũ nhất trong các partition đang được xuất metric; do đó một partition chậm có thể kích hoạt cảnh báo. Nếu partition bị mất metric hoàn toàn, phép tổng hợp không tự phát hiện series biến mất. Cần thêm cảnh báo cho partition dự kiến nhưng không có telemetry, hoặc kiểm tra heartbeat/consumer membership.

### 5.5. Cảnh báo telemetry bị mất

Một cảnh báo freshness sẽ không kích hoạt nếu metric timestamp không còn được xuất. Hãy theo dõi sự hiện diện của metric hoặc trạng thái scrape, ví dụ:

~~~yaml
- alert: RagFreshnessMetricMissing
  expr: absent(rag_dataset_last_success_timestamp_seconds{dataset="knowledge-base"})
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Freshness metric is missing"
    description: "No last-success timestamp is available for knowledge-base."
    runbook: "Check application scrape target, metric registration and dataset instrumentation."
~~~

Đây là cảnh báo về khả năng quan sát. Nó giúp phân biệt “dữ liệu cũ” với “không có dữ liệu đo”. Cần kết hợp với alert scrape target down để biết ứng dụng có đang được Prometheus scrape hay không.

## 6. Định nghĩa cảnh báo lỗi đầu vào và backlog

Ngoài tỷ lệ ingest thất bại, nên theo dõi các loại lỗi dữ liệu đầu vào có thể lặp lại. Ví dụ, một đợt phát hành parser mới khiến hàng loạt PDF không đọc được. Tỷ lệ lỗi tổng tăng cho biết có vấn đề, còn nhãn `stage` và `reason` giúp xác định khu vực lỗi.

Có thể tạo metric riêng cho tài liệu bị từ chối do validation:

~~~java
Counter.builder("rag.ingest.rejected")
    .tag("dataset", dataset)
    .tag("reason", "unsupported_format")
    .register(meterRegistry)
    .increment();
~~~

Một rule minh họa cho lỗi đầu vào:

~~~yaml
- alert: RagInputRejectionsDetected
  expr: |
    sum by (dataset, reason) (
      increase(rag_ingest_rejected_total[10m])
    ) >= 10
  for: 2m
  labels:
    severity: warning
  annotations:
    summary: "Many input documents were rejected"
    description: "Dataset {{ $labels.dataset }} rejected at least 10 documents for reason {{ $labels.reason }} in 10 minutes."
    runbook: "Review source format, schema changes and recent parser/validator deployments."
~~~

Ngưỡng tuyệt đối phù hợp khi một lượng lớn file lỗi là bất thường. Với dataset có lưu lượng khác nhau, dùng tỷ lệ hoặc ngưỡng riêng theo dataset. Một lỗi validation có thể là hành vi dự kiến nếu người dùng gửi file không hỗ trợ; cảnh báo chỉ nên phát khi tỷ lệ hoặc số lượng vượt mức bình thường.

Nếu pipeline sử dụng queue, hãy xuất gauge như `rag_ingest_queue_depth` và `rag_ingest_oldest_message_age_seconds`. Ví dụ rule:

~~~yaml
- alert: RagIngestionBacklogOld
  expr: rag_ingest_oldest_message_age_seconds > 900
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Ingestion queue contains old work"
    description: "The oldest pending ingestion message is older than 15 minutes."
    runbook: "Check worker capacity, provider rate limits and vector store availability."
~~~

Queue depth tăng trong vài phút có thể bình thường khi ingest hàng loạt. Tuổi job cũ nhất thường phản ánh trực tiếp hơn việc SLA xử lý bị vi phạm. Nên kết hợp cả hai: backlog tăng nhanh và tuổi job vượt ngưỡng sẽ cho tín hiệu mạnh hơn một metric riêng lẻ.

## 7. Phân cấp cảnh báo và tránh alert fatigue

Không phải mọi vấn đề đều cần đánh thức người trực. Có thể chia mức độ:

| Mức | Ví dụ | Kênh xử lý |
|---|---|---|
| Critical / page | Dataset quan trọng không cập nhật vượt SLA; truy vấn gần như không hoạt động | On-call ngay |
| Warning | p95 tăng kéo dài; tỷ lệ ingest lỗi tăng nhưng pipeline vẫn hoạt động | Nhóm vận hành nhận notification/ticket |
| Info | Một lần retry, một file bị từ chối theo chính sách, cache miss tăng nhẹ | Dashboard hoặc log |

Dùng `for` để yêu cầu điều kiện kéo dài trước khi cảnh báo firing. Dùng `keep_firing_for` nếu hệ thống hỗ trợ và cần tránh trạng thái chập chờn khi metric vừa trở lại bình thường. Không đặt `for` quá dài khiến cảnh báo đến sau khi người dùng đã chịu ảnh hưởng đáng kể.

Cảnh báo cần có:
- Tên ngắn và mô tả chỉ rõ dataset/service bị ảnh hưởng.
- Giá trị hiện tại, ngưỡng và khoảng thời gian vi phạm.
- Runbook có bước kiểm tra đầu tiên.
- Owner hoặc team nhận cảnh báo.
- Severity và nhãn dùng để định tuyến.

Dùng Alertmanager hoặc nền tảng tương đương để nhóm các cảnh báo cùng nguyên nhân, deduplicate và áp dụng silence trong maintenance window. Không tạo một notification cho mỗi tài liệu lỗi; hãy gom theo dataset, stage hoặc reason. Tuy nhiên, log chi tiết của từng tài liệu vẫn cần có correlation ID để điều tra.

## 8. Dashboard phục vụ điều tra

Dashboard nên giúp người trực trả lời nhanh ba câu hỏi: người dùng có bị ảnh hưởng không, pipeline đang kẹt ở bước nào, và dữ liệu nào chưa được cập nhật?

Một dashboard cho Spring AI embeddings/vector store có thể gồm:

| Khu vực | Panel đề xuất |
|---|---|
| Query service | Request rate, error rate, p50/p95/p99 latency |
| Embedding provider | Request count, latency, timeout, rate limit, token usage |
| Vector store | Search latency, operation errors, connection pool, database/index health |
| Ingestion | Documents success/failure, rejected inputs theo reason, stage duration |
| Queue | Queue depth, oldest message age, retry và dead-letter count |
| Freshness | Last successful update, watermark lag theo dataset/partition |
| SLO | Error budget burn, tỷ lệ request trong latency objective |

Dashboard nên dùng cùng label và định nghĩa với alert rule. Đường biểu diễn có thể drill down từ dataset sang log/trace thông qua trace ID hoặc correlation ID. Tránh label có cardinality cao trong metric; thông tin chi tiết nên nằm trong log hoặc trace.

## 9. Kiểm thử cảnh báo trước khi đưa vào vận hành

Cảnh báo chưa được thử nghiệm có thể sai metric name, sai đơn vị hoặc không bao giờ kích hoạt. Trước khi bật paging, hãy xác minh:

1. Metric xuất hiện trên endpoint scrape và có đúng tên, đơn vị, label.
2. Histogram có bucket đủ chi tiết quanh ngưỡng latency cần đo.
3. Counter tăng đúng trong cả success, rejected và failure.
4. Timestamp freshness được cập nhật sau khi dữ liệu đã commit vào vector store.
5. Một dataset hoặc partition ngừng cập nhật sẽ làm freshness rule chuyển sang pending rồi firing theo thời gian dự kiến.
6. Khi dữ liệu hoạt động trở lại, alert tự chuyển về resolved.
7. Metric biến mất hoặc target down được phát hiện riêng.
8. Alert có owner, severity, runbook và được gửi tới đúng kênh.
9. Maintenance window và silence không che mất sự cố kéo dài ngoài thời gian bảo trì.
10. Các nhãn không chứa query text, nội dung tài liệu, secret hoặc ID có cardinality cao.

Có thể dùng Prometheus rule unit testing với `promtool test rules` để kiểm tra điều kiện và thời gian firing bằng dữ liệu mẫu. Nên đưa rule vào CI cùng file test, để thay đổi metric hoặc biểu thức không âm thầm làm mất cảnh báo.

Một bài kiểm thử freshness cần mô phỏng cả hai trường hợp: nguồn không có dữ liệu mới theo lịch hợp lệ và pipeline có dữ liệu mới nhưng không xử lý được. Chúng cần được phân biệt để tránh cảnh báo giả.

## 10. Runbook xử lý ba nhóm sự cố

### Độ trễ tăng

1. Xem p95/p99 tổng và từng bước: embedding, vector search, post-filter.
2. Kiểm tra request rate, error rate và số request đồng thời.
3. Nếu embedding chậm, kiểm tra provider latency, rate limit, retry và mạng.
4. Nếu vector search chậm, kiểm tra database load, connection pool, index, query filter và kích thước topK.
5. Kiểm tra thay đổi gần đây ở model, chunking, index hoặc cấu hình.
6. Sau khi xử lý, xác nhận p95 trở lại mục tiêu và alert resolved.

### Lỗi ingest tăng

1. Phân nhóm theo stage và reason; xác định lỗi dữ liệu hay lỗi hạ tầng.
2. Kiểm tra log theo correlation ID của job và tài liệu.
3. Kiểm tra parser, định dạng file, giới hạn kích thước và schema nguồn.
4. Kiểm tra embedding provider, rate limit và dimensions.
5. Kiểm tra VectorStore, migration, database connection và transaction.
6. Xác nhận retry không tạo vector hoặc tài liệu trùng; xử lý dead-letter queue có kiểm soát.
7. Chạy lại một tập tài liệu mẫu và xác minh trạng thái ingest cuối cùng.

### Dữ liệu chưa được cập nhật

1. Xác định dataset, lịch cập nhật và SLA freshness tương ứng.
2. Kiểm tra heartbeat nguồn, lịch scheduler và lần chạy gần nhất.
3. Kiểm tra queue depth, oldest message age và watermark từng partition.
4. Xác định job đang chờ, retry, dead-letter hay đã ghi vector nhưng chưa commit checkpoint.
5. Kiểm tra quyền truy cập nguồn, lỗi parser, embedding provider và vector store.
6. Sau khi khôi phục, xác minh dữ liệu mới có thể được tìm thấy bằng truy vấn đại diện.
7. Cập nhật watermark chỉ sau khi xác nhận các thay đổi đã được ghi thành công.

Không tăng watermark thủ công chỉ để làm cảnh báo biến mất. Watermark phải phản ánh dữ liệu thực sự đã được xử lý và có thể truy xuất; nếu cập nhật sai, dashboard sẽ báo hệ thống khỏe trong khi dữ liệu vẫn cũ.

## 11. Lỗi thiết kế cảnh báo thường gặp

- **Chỉ theo dõi HTTP status:** job nền và lỗi ingest theo tài liệu có thể không xuất hiện trong tỷ lệ lỗi API.
- **Chỉ theo dõi latency trung bình:** tail latency có thể vi phạm SLO dù trung bình vẫn thấp.
- **Không đo từng bước:** khó xác định embedding provider hay vector store là nguồn gây chậm.
- **Cảnh báo theo một lỗi đơn lẻ:** tạo nhiễu khi có retry hoặc input không hợp lệ theo chính sách.
- **Không phân biệt lỗi retry được và lỗi vĩnh viễn:** retry vô hạn làm backlog tăng và che nguyên nhân.
- **Đo thời điểm bắt đầu job thay vì hoàn tất:** freshness có thể báo mới dù vector chưa được ghi.
- **Lấy watermark mới nhất của mọi partition:** một partition bị kẹt có thể bị che bởi partition khỏe.
- **Không cảnh báo metric biến mất:** rule freshness không thể phát hiện khi instrumentation ngừng xuất metric.
- **Dùng label là nội dung hoặc ID tùy ý:** gây rò rỉ dữ liệu và cardinality bùng nổ.
- **Không có runbook và owner:** cảnh báo được gửi nhưng không ai biết bước xử lý tiếp theo.
- **Ngưỡng dùng chung cho mọi dataset:** lịch cập nhật và mức quan trọng khác nhau dẫn tới cảnh báo giả hoặc phát hiện muộn.

## 12. Bài tập thực hành

Triển khai một bộ cảnh báo tối thiểu cho môi trường thử nghiệm:

1. Thêm Timer cho thời gian embedding, vector search và tổng pipeline; bật histogram cho các timer cần tính p95.
2. Thêm Counter cho tài liệu ingest thành công, thất bại và bị từ chối; dùng stage/reason có danh mục hữu hạn.
3. Thêm metric backlog và tuổi job cũ nhất nếu pipeline chạy qua queue.
4. Ghi timestamp lần ingest hoàn tất và watermark cho partition nếu xử lý streaming.
5. Tạo Prometheus rules cho p95 latency, ingestion failure rate, freshness lag và metric bị mất.
6. Đặt ngưỡng dựa trên SLO, tần suất cập nhật nguồn và grace period.
7. Tạo dashboard gồm query service, provider, vector store, ingest và freshness.
8. Tạo runbook cho ba nhóm sự cố và định tuyến cảnh báo đến owner phù hợp.
9. Dùng dữ liệu mô phỏng để kích hoạt từng cảnh báo; xác minh pending, firing và resolved.
10. Viết báo cáo nêu metric, công thức, ngưỡng, thời gian giữ, mức severity, owner và hành động xử lý.

### Tiêu chí hoàn thành

- Độ trễ được đo ở từng bước quan trọng và có percentile phù hợp.
- Lỗi đầu vào được phân biệt với lỗi parser, provider và vector store.
- Counter phản ánh đúng đơn vị đếm và outcome cuối cùng.
- Freshness dựa trên thời điểm dữ liệu thực sự có thể truy xuất.
- Batch schedule và streaming watermark có ngưỡng riêng.
- Có cảnh báo cho backlog hoặc partition không tiến triển.
- Có cảnh báo khi metric quan trọng biến mất.
- Alert rule đã được kiểm tra với dữ liệu mẫu.
- Mỗi cảnh báo có owner, severity, runbook và kênh nhận.
- Không có dữ liệu nhạy cảm hoặc label cardinality cao trong metric.

Khi hoàn thành, nhóm vận hành có thể phát hiện sớm truy vấn chậm, ingest thất bại và tri thức bị cũ; đồng thời biết nên kiểm tra thành phần nào để khôi phục dịch vụ. Các cảnh báo cần được rà soát định kỳ theo lưu lượng, SLO và lịch cập nhật nguồn để tiếp tục phản ánh đúng mức độ ảnh hưởng của hệ thống.

