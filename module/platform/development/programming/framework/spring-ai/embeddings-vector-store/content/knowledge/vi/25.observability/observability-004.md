# Theo dõi số token, số lô, số tài liệu, lỗi và chi phí ước tính

Trong module **Spring AI Embeddings & Vector Store**, chất lượng truy xuất phụ thuộc vào cách ứng dụng xử lý tài liệu, chia chunk, tạo embedding và ghi dữ liệu vào vector store. Khi chạy thật, chỉ biết một lệnh lập chỉ mục thành công là chưa đủ. Nhóm vận hành cần biết đã xử lý bao nhiêu token, gửi bao nhiêu lô embedding, tạo bao nhiêu vector từ tài liệu, thời gian xử lý ra sao, có bao nhiêu lỗi và chi phí embedding đang tăng như thế nào.

Bài học này xây dựng cách quan sát các hoạt động đó bằng Micrometer, Spring Boot Actuator và hệ thống thu thập metric như Prometheus. Các ví dụ dùng `VectorStore` và `EmbeddingModel` của Spring AI, nhưng đặt phần ghi metric trong lớp dịch vụ của ứng dụng để có thể thay đổi vector store mà vẫn giữ cách theo dõi. Khi nhà cung cấp embedding cung cấp usage thực tế, hãy ghi nhận số token đó; nếu không, có thể dùng tokenizer phù hợp để ước tính và đánh dấu rõ nguồn số liệu.

## 1. Cần theo dõi những gì?

Một pipeline embedding thường có nhiều bước: nhận tài liệu, chia thành chunk, gửi các chunk đến embedding model, lưu vector và metadata, rồi phục vụ truy vấn tìm kiếm. Các chỉ số cần phản ánh được cả khối lượng, hiệu năng, lỗi và chi phí.

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Token | Token đầu vào | Khối lượng văn bản gửi đến embedding model |
| Lô | Số lô embedding | Số lần gọi xử lý một nhóm văn bản |
| Lô | Kích thước lô | Số chunk trong mỗi lô, giúp phát hiện lô quá lớn hoặc quá nhỏ |
| Tài liệu | Tài liệu nhận vào và chunk được lập chỉ mục | Phân biệt số tài liệu nguồn với số đơn vị thực sự được embedding |
| Hiệu năng | Thời gian xử lý lô | Theo dõi độ trễ khi embedding và ghi vector |
| Lỗi | Số lô thất bại, tỷ lệ lỗi | Phát hiện sự cố từ nhà cung cấp embedding hoặc vector store |
| Chi phí | Chi phí embedding ước tính | Quy đổi token theo bảng giá của model và nhà cung cấp |

Cần phân biệt ba đại lượng thường bị gọi chung là “số tài liệu”:

- **Tài liệu nguồn** là bản ghi đầu vào, ví dụ một file hướng dẫn.
- **Chunk** là phần văn bản sau khi chia nhỏ. Một tài liệu có thể tạo ra nhiều chunk.
- **Embedding request item** là một đoạn văn bản được gửi trong một request embedding. Trong pipeline đơn giản, mỗi chunk tương ứng một item; trong pipeline phức tạp, có thể có bước lọc, gộp hoặc tạo lại embedding.

Nếu chỉ đếm tài liệu nguồn, hệ thống có thể bỏ sót việc một thay đổi chunking làm số vector tăng gấp nhiều lần. Vì vậy nên ghi nhận cả số tài liệu nhận vào và số chunk gửi đi.

## 2. Đặt ranh giới đo lường

Để hiểu số liệu, cần xác định rõ một “lô” được tính ở đâu. Ở tầng lập chỉ mục, một lô có thể là danh sách `Document` mà ứng dụng đưa vào `VectorStore.add(...)`. Ở tầng nhà cung cấp, một lô là một request thực tế gửi đến embedding API. Hai con số có thể khác nhau vì vector store hoặc embedding client có thể tự chia nhỏ, gộp request hay retry.

Có hai vị trí đo lường bổ sung cho nhau:

1. **Tầng ứng dụng** đo số tài liệu/chunk được gửi vào thao tác lập chỉ mục, thời gian của thao tác, kết quả thành công và số lần thử ở cấp nghiệp vụ.
2. **Tầng embedding client** đo request thực tế đến nhà cung cấp, token usage do nhà cung cấp trả về, retry, giới hạn tốc độ và lỗi HTTP/API.

Đo ở tầng ứng dụng dễ gắn với tài liệu và luồng nghiệp vụ. Đo ở tầng client chính xác hơn cho usage và chi phí của nhà cung cấp. Nếu chỉ đo `VectorStore.add`, thời gian ghi nhận có thể bao gồm cả embedding, xử lý metadata và lưu vector; không nên diễn giải toàn bộ thời gian đó là thời gian riêng của model.

Với truy vấn tìm kiếm, câu hỏi cũng cần embedding. Vì vậy hãy phân biệt operation `index` và `search`: một bên xử lý nội dung để lập chỉ mục, bên còn lại tạo vector truy vấn. Nếu chỉ đo lúc ingest, báo cáo chi phí sẽ bỏ sót token phát sinh từ hoạt động tìm kiếm.

## 3. Chọn metric và nhãn có kiểm soát

Micrometer cung cấp các loại meter phù hợp cho từng chỉ số:

- `Counter` đếm tổng số lô, token, tài liệu, lỗi và chi phí tích lũy.
- `Timer` đo thời gian xử lý và cung cấp số lần ghi nhận cùng phân phối thời gian.
- `DistributionSummary` đo phân phối kích thước lô hoặc số token trên mỗi lô.
- `Gauge` phù hợp với giá trị tức thời như số tác vụ đang chờ, nếu ứng dụng thực sự có hàng đợi và quản lý được vòng đời đối tượng được đo.

Một bộ tên metric có thể dùng trong ứng dụng:

| Metric | Loại | Đơn vị hoặc cách đọc |
|---|---|---|
| `spring.ai.embedding.batch.count` | Counter | Số lần thử xử lý lô |
| `spring.ai.embedding.batch.documents` | DistributionSummary | Số chunk trong mỗi lô |
| `spring.ai.embedding.documents.submitted` | Counter | Tổng số chunk gửi vào bước lập chỉ mục |
| `spring.ai.embedding.documents.indexed` | Counter | Tổng số chunk được chấp nhận sau thao tác thành công |
| `spring.ai.embedding.tokens.input` | Counter | Tổng token đầu vào |
| `spring.ai.embedding.batch.duration` | Timer | Thời gian xử lý một lô |
| `spring.ai.embedding.batch.errors` | Counter | Số lô thất bại |
| `spring.ai.embedding.cost.estimated` | Counter | Chi phí ước tính tích lũy |

Các nhãn (tags) nên có số lượng giá trị hữu hạn, chẳng hạn `provider`, `model` và `operation`. Dùng tên model lấy từ cấu hình đã kiểm soát, không dùng nội dung tùy ý từ request.

Không đưa document ID, tenant ID, user ID, câu truy vấn, nội dung tài liệu, request ID hoặc thông báo exception vào metric tag. Các giá trị đó tạo cardinality rất cao, làm tăng chi phí lưu trữ metric và có thể để lộ dữ liệu. Khi cần điều tra một request cụ thể, dùng log hoặc trace có kiểm soát quyền truy cập và liên kết bằng trace ID.

## 4. Ghi nhận metric bằng Micrometer

Ví dụ dưới đây tạo một lớp nhỏ chuyên ghi nhận số liệu cho mỗi lô lập chỉ mục. Giá trị token được truyền vào cùng cờ xác định nguồn: token usage từ nhà cung cấp hoặc ước tính từ tokenizer. Giá tiền được truyền vào theo đơn giá USD cho một triệu token đầu vào; trong ứng dụng thực tế, đơn giá cần đến từ cấu hình bảng giá theo model và thời điểm áp dụng.

```java
import java.time.Duration;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class EmbeddingMetrics {

    private final MeterRegistry registry;

    public EmbeddingMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordBatch(
            String provider,
            String model,
            String operation,
            int documentCount,
            long inputTokens,
            boolean tokenCountEstimated,
            Duration duration,
            boolean success,
            double inputUsdPerMillionTokens) {

        if (documentCount < 0 || inputTokens < 0) {
            throw new IllegalArgumentException("Counts must not be negative");
        }
        if (inputUsdPerMillionTokens < 0) {
            throw new IllegalArgumentException("Price must not be negative");
        }

        Counter.builder("spring.ai.embedding.batch.count")
            .tag("provider", provider)
            .tag("model", model)
            .tag("operation", operation)
            .register(registry)
            .increment();

        if ("index".equals(operation)) {
            Counter.builder("spring.ai.embedding.documents.submitted")
                .tag("provider", provider)
                .tag("model", model)
                .tag("operation", operation)
                .register(registry)
                .increment(documentCount);

            DistributionSummary.builder("spring.ai.embedding.batch.documents")
                .tag("provider", provider)
                .tag("model", model)
                .tag("operation", operation)
                .register(registry)
                .record(documentCount);
        }

        Counter.builder("spring.ai.embedding.tokens.input")
            .tag("provider", provider)
            .tag("model", model)
            .tag("operation", operation)
            .tag("source", tokenCountEstimated ? "tokenizer_estimate" : "provider_usage")
            .register(registry)
            .increment(inputTokens);

        Timer.builder("spring.ai.embedding.batch.duration")
            .tag("provider", provider)
            .tag("model", model)
            .tag("operation", operation)
            .register(registry)
            .record(duration);

        if (success && "index".equals(operation)) {
            Counter.builder("spring.ai.embedding.documents.indexed")
                .tag("provider", provider)
                .tag("model", model)
                .tag("operation", operation)
                .register(registry)
                .increment(documentCount);
        } else if (!success) {
            Counter.builder("spring.ai.embedding.batch.errors")
                .tag("provider", provider)
                .tag("model", model)
                .tag("operation", operation)
                .register(registry)
                .increment();
        }

        double estimatedUsd =
            inputTokens * inputUsdPerMillionTokens / 1_000_000d;

        Counter.builder("spring.ai.embedding.cost.estimated")
            .baseUnit("USD")
            .tag("provider", provider)
            .tag("model", model)
            .tag("operation", operation)
            .tag("source", tokenCountEstimated ? "tokenizer_estimate" : "provider_usage")
            .register(registry)
            .increment(estimatedUsd);
    }
}
```

Lớp này đếm mỗi lần gọi là một lần thử xử lý lô. Với operation `index`, `documents.submitted` được tăng trước khi biết kết quả; `documents.indexed` chỉ tăng khi thao tác hoàn tất thành công. Operation `search` vẫn ghi nhận lô, token và thời gian nhưng không làm tăng metric tài liệu được lập chỉ mục. Nếu một vector store có thể ghi một phần rồi mới phát sinh lỗi, không nên coi toàn bộ số chunk trong lô là thất bại chắc chắn. Khi cần số liệu chính xác theo từng tài liệu, hãy dùng kết quả xác nhận của tầng lưu trữ hoặc một quy trình đối soát riêng.

Các giá trị `provider`, `model` và `operation` trong ví dụ phải được lấy từ cấu hình hoặc enum nội bộ. Chỉ cho phép các giá trị hợp lệ như `index` và `search`; không chuyển nguyên chuỗi do người dùng gửi vào tag. Trong hệ thống thực, có thể tạo helper dùng chung để chuẩn hóa và giới hạn các tag này.

## 5. Gắn metric với thao tác lập chỉ mục

Ở tầng dịch vụ, có thể chia danh sách chunk thành các lô theo giới hạn ứng dụng rồi gọi `VectorStore.add`. Một `TokenEstimator` đại diện cho tokenizer tương ứng với model; nếu provider trả usage thực tế, adapter ở tầng embedding client nên cung cấp số liệu đó thay thế ước tính.

```java
import java.time.Duration;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

interface TokenEstimator {
    long countInputTokens(List<Document> documents);
}

final class InstrumentedIndexer {

    private final VectorStore vectorStore;
    private final TokenEstimator tokenEstimator;
    private final EmbeddingMetrics metrics;

    InstrumentedIndexer(
            VectorStore vectorStore,
            TokenEstimator tokenEstimator,
            EmbeddingMetrics metrics) {
        this.vectorStore = vectorStore;
        this.tokenEstimator = tokenEstimator;
        this.metrics = metrics;
    }

    void indexBatch(List<Document> chunks) {
        long estimatedTokens = tokenEstimator.countInputTokens(chunks);
        long startedAt = System.nanoTime();
        boolean success = false;

        try {
            vectorStore.add(chunks);
            success = true;
        } finally {
            Duration elapsed =
                Duration.ofNanos(System.nanoTime() - startedAt);

            metrics.recordBatch(
                "provider-configured",
                "embedding-model-configured",
                "index",
                chunks.size(),
                estimatedTokens,
                true,
                elapsed,
                success,
                0.10
            );
        }
    }
}
```

Đơn giá `0.10` trong ví dụ chỉ là số minh họa, không phải giá của một nhà cung cấp cụ thể. Thay nó bằng cấu hình theo model đang dùng. Metric chi phí giữ tag `source` để phân biệt chi phí tính từ tokenizer với chi phí tính từ usage provider. Ở tầng indexer, số token ước tính được ghi cho cả lần thử thất bại; điều đó biểu thị chi phí dự kiến của lần thử, chưa khẳng định provider đã tính phí. Khi cần đối soát khoản bị tính thực tế, dùng usage và trạng thái thanh toán từ provider. Nếu ứng dụng có retry ở tầng HTTP, lời gọi `vectorStore.add` có thể phát sinh nhiều request provider. Khi đó metric ở lớp indexer đếm một lô nghiệp vụ, còn adapter client phải đếm từng lần gọi thực tế để đối soát token và chi phí.

Đoạn mã cũng giả định `chunks` đã được chia và lọc trước khi gọi. Vì vậy, `chunks.size()` là số đơn vị văn bản gửi vào vector store, không phải số tài liệu nguồn. Nếu cần thống kê cả tài liệu nguồn, ghi thêm metric tại bước tiếp nhận tài liệu với một tên riêng như `spring.ai.embedding.source.documents.received`.

Đối với tìm kiếm, có thể dùng cùng lớp metric với `operation = "search"`, ghi số token của câu truy vấn và thời gian gọi `similaritySearch`. Số kết quả trả về nên được ghi bằng metric riêng nếu dashboard cần theo dõi chất lượng hoặc độ rộng truy xuất.

## 6. Đếm token chính xác và token ước tính

Token không đồng nghĩa với số từ, số ký tự hay số chunk. Một chuỗi văn bản có thể được tách thành số token khác nhau tùy tokenizer và model. Vì vậy, cách đáng tin cậy nhất là lấy usage do nhà cung cấp trả về sau request, nếu API và phiên bản tích hợp có cung cấp.

Khi không có usage thực tế, tokenizer tương thích với model có thể ước tính số token trước khi gửi. Số liệu này hữu ích để so sánh xu hướng giữa các lần chạy, nhưng cần được đánh dấu là ước tính. Không cộng lẫn hai nguồn mà không giữ thông tin nguồn, vì dashboard sẽ khiến người xem hiểu nhầm độ chính xác.

Nên phân biệt thêm các trường hợp:

- **Token dự kiến**: tính trước khi gửi request bằng tokenizer.
- **Token được provider báo cáo**: usage trả về cho request đã xử lý.
- **Token của request lỗi hoặc retry**: cần lấy từ từng lần gọi nếu provider có ghi nhận usage tính phí; không suy ra từ số lô nghiệp vụ.
- **Token truy vấn**: phát sinh trong lúc người dùng tìm kiếm, cần tính vào tổng chi phí vận hành.

Với pipeline có chunk overlap, cùng một phần nội dung có thể xuất hiện trong nhiều chunk. Tổng token embedding vì thế có thể cao hơn số token của văn bản nguồn. Đây là hành vi có thể dự đoán từ cấu hình chunking và nên được theo dõi để đánh giá tác động của `chunkSize` và `chunkOverlap`.

## 7. Ước tính chi phí embedding

Nếu nhà cung cấp tính phí theo số token đầu vào, công thức ước tính cho một model là:

\[
\text{Chi phí} =
\frac{\text{Số token đầu vào}}{1\,000\,000}
\times
\text{Đơn giá cho một triệu token}
\]

Ví dụ, một đợt lập chỉ mục có 2.400.000 token và đơn giá cấu hình là 0,10 USD cho một triệu token:

\[
\frac{2\,400\,000}{1\,000\,000} \times 0{,}10
= 0{,}24\ \text{USD}
\]

Nếu có nhiều model hoặc nhà cung cấp, tính riêng theo từng model rồi cộng các khoản có cùng đơn vị tiền tệ. Không cộng trực tiếp USD với VND. Nếu bảng giá thay đổi, lưu phiên bản hoặc thời điểm hiệu lực của đơn giá để có thể giải thích vì sao chi phí của cùng một lượng token khác nhau giữa hai giai đoạn.

Công thức trên chỉ phù hợp khi giá được tính theo token đầu vào. Một số dịch vụ có thể tính theo số request, kích thước vector, loại model, mức sử dụng tối thiểu hoặc chính sách riêng. Hãy đưa các thành phần đó vào mô hình chi phí nếu nhà cung cấp áp dụng. Chi phí lưu trữ vector, truy vấn database, network và logging cũng là các khoản riêng; không gộp chúng vào metric chi phí embedding nếu chưa có cách đo tương ứng.

Với model có giá theo triệu token, metric `spring.ai.embedding.cost.estimated` là Counter tích lũy. Dashboard có thể hiển thị tổng chi phí theo model trong một khoảng thời gian bằng cách lấy chênh lệch counter trong khoảng đó. Để lập hóa đơn hoặc đối soát, so sánh ước tính với báo cáo usage của nhà cung cấp và giữ lại nguồn dữ liệu gốc.

## 8. Theo dõi lỗi và thời gian xử lý

Một lô thất bại có thể đến từ nhiều nguyên nhân: timeout, giới hạn tốc độ, lỗi xác thực, model không khả dụng, dữ liệu đầu vào quá dài, lỗi serialize hoặc lỗi khi vector store ghi dữ liệu. Metric tổng số lỗi cho biết xu hướng, còn log và trace giúp xác định nguyên nhân.

Nên ghi nhận các thông tin trong log có cấu trúc:

- operation: `index` hoặc `search`;
- provider và model;
- kích thước lô;
- thời gian thực hiện;
- loại lỗi đã chuẩn hóa;
- số lần retry;
- trace ID để nối các bước trong cùng một luồng xử lý.

Không dùng exception message làm metric tag vì mỗi thông báo có thể khác nhau. Hãy dùng nhóm lỗi hữu hạn như `timeout`, `rate_limit`, `authentication`, `invalid_input`, `provider_error` và `vector_store_error`. Nội dung exception đầy đủ có thể ghi trong log có phân quyền, sau khi loại bỏ token xác thực, dữ liệu cá nhân và nội dung tài liệu.

Đối với Timer, theo dõi p50, p95 và p99 thay vì chỉ xem thời gian trung bình. Trung bình có thể che khuất một số ít request rất chậm. Nên quan sát riêng thời gian ở tầng embedding client và thời gian toàn bộ thao tác lập chỉ mục để biết độ trễ đến từ nhà cung cấp hay từ quá trình lưu vector.

## 9. Xuất metric bằng Spring Boot Actuator

Trong ứng dụng Spring Boot, có thể dùng Actuator cùng registry Micrometer phù hợp với hệ thống giám sát. Ví dụ cấu hình Prometheus:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Tùy phiên bản Spring Boot và cách quản lý dependency, hãy để Spring Boot dependency management chọn phiên bản tương thích cho Actuator và Micrometer.

Có thể bật các endpoint cần thiết trong cấu hình:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

Endpoint `/actuator/prometheus` cung cấp metric theo định dạng Prometheus khi registry được cấu hình. Endpoint `metrics` hữu ích khi kiểm tra một meter trong môi trường phát triển. Trong môi trường production, chỉ mở endpoint giám sát trong mạng hoặc qua cơ chế xác thực phù hợp; không công khai dữ liệu vận hành cho người dùng không có quyền.

Tên metric Micrometer thường được chuyển đổi theo quy tắc của registry khi xuất ra Prometheus. Ví dụ, tên dạng dấu chấm có thể xuất hiện với dấu gạch dưới và Counter có hậu tố `_total`. Hãy kiểm tra tên thực tế tại endpoint trước khi viết dashboard hoặc alert rule.

## 10. Dashboard và cảnh báo

Một dashboard vận hành nên trả lời được các câu hỏi: lượng token có tăng bất thường không, model nào tiêu tốn nhiều nhất, kích thước lô có ổn định không, thời gian xử lý có tăng không, tỷ lệ lỗi có vượt ngưỡng không và chi phí ước tính có gần giới hạn ngân sách không.

Các biểu đồ nên có:

1. Token đầu vào theo thời gian, phân nhóm theo provider, model và operation.
2. Số lô và số chunk được lập chỉ mục theo thời gian.
3. Phân phối kích thước lô để phát hiện lô quá nhỏ hoặc vượt mức mong muốn.
4. p50, p95 và p99 của thời gian embedding và thời gian lập chỉ mục.
5. Tỷ lệ lô lỗi trên tổng số lô, kèm phân nhóm lỗi.
6. Chi phí ước tính theo model và tổng chi phí theo ngày hoặc tháng.
7. Tỷ lệ giữa tài liệu nguồn và chunk để nhận biết thay đổi từ cấu hình chunking.

Ví dụ biểu thức PromQL sau minh họa cách xem tốc độ token theo model; tên metric thực tế cần đối chiếu với endpoint Prometheus của ứng dụng:

```promql
sum by (model) (
  rate(spring_ai_embedding_tokens_input_total[5m])
)
```

Tỷ lệ lỗi có thể được tính từ tốc độ tăng của counter lỗi chia cho tốc độ tăng của counter lô. Cần xử lý trường hợp không có request trong khoảng thời gian đó để tránh phép chia không xác định. Khi tạo cảnh báo, nên kết hợp tỷ lệ lỗi với số lượng request tối thiểu để tránh cảnh báo chỉ vì một lỗi đơn lẻ ở lưu lượng rất thấp.

Các cảnh báo hữu ích gồm: tỷ lệ lỗi tăng kéo dài, p95 vượt mục tiêu dịch vụ, token tăng nhanh bất thường, chi phí ước tính vượt ngân sách ngày, hoặc lượng tài liệu chờ lập chỉ mục tăng liên tục. Ngưỡng cụ thể cần dựa trên lưu lượng nền, SLA và ngân sách của ứng dụng.

## 11. Kiểm thử việc ghi metric

Có thể dùng `SimpleMeterRegistry` trong unit test để xác nhận thao tác nghiệp vụ tạo đúng metric mà không cần chạy Prometheus. Ví dụ dưới đây kiểm tra bộ ghi nhận một lô thành công:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class EmbeddingMetricsTest {

    @Test
    void recordsBatchDocumentsTokensAndEstimatedCost() {
        var registry = new SimpleMeterRegistry();
        var metrics = new EmbeddingMetrics(registry);

        metrics.recordBatch(
            "provider-a",
            "embedding-model-a",
            "index",
            20,
            100_000,
            true,
            Duration.ofMillis(800),
            true,
            0.10
        );

        assertThat(registry.get("spring.ai.embedding.batch.count")
            .tag("provider", "provider-a")
            .tag("model", "embedding-model-a")
            .counter()
            .count()).isEqualTo(1.0);

        assertThat(registry.get("spring.ai.embedding.documents.indexed")
            .tag("operation", "index")
            .counter()
            .count()).isEqualTo(20.0);

        assertThat(registry.get("spring.ai.embedding.tokens.input")
            .tag("source", "tokenizer_estimate")
            .counter()
            .count()).isEqualTo(100_000.0);

        assertThat(registry.get("spring.ai.embedding.cost.estimated")
            .tag("model", "embedding-model-a")
            .counter()
            .count()).isEqualTo(0.01);
    }
}
```

Ngoài trường hợp thành công, cần kiểm tra lô lỗi làm tăng `batch.errors` nhưng không tăng `documents.indexed`; số token ước tính và số token provider báo cáo có tag nguồn khác nhau; metric phân biệt `index` với `search`; và giá trị đơn giá bằng không không tạo chi phí dương. Với integration test, xác nhận endpoint Prometheus xuất hiện các meter cần thiết và tên metric khớp với cấu hình dashboard.

Một kiểm thử quan trọng khác là cardinality: chạy nhiều request với document ID, tenant ID và query khác nhau nhưng xác nhận số meter không tăng theo các giá trị đó. Đây là cách phát hiện sớm việc vô tình đưa dữ liệu biến thiên vào tag.

## 12. Diễn giải số liệu và hành động tối ưu

Khi số token tăng nhưng số tài liệu nguồn không đổi, kiểm tra chunk size, overlap, nội dung trùng lặp và việc lập chỉ mục lại. Nếu số lô tăng nhưng số chunk không đổi, kích thước lô có thể đang nhỏ đi hoặc ứng dụng chia request quá mức. Nếu p95 tăng đồng thời tỷ lệ lỗi tăng, kiểm tra giới hạn tốc độ, retry và tình trạng nhà cung cấp trước khi tăng concurrency.

Nếu chi phí tăng nhanh, phân rã theo model và operation để biết chi phí đến từ ingest hay truy vấn. Các hướng tối ưu thường gồm loại bỏ nội dung trùng lặp, chỉ lập chỉ mục phần tài liệu thay đổi, điều chỉnh chunk size và overlap bằng dữ liệu đánh giá, chọn model phù hợp với yêu cầu chất lượng, và giới hạn số lần retry. Mỗi thay đổi cần được đánh giá đồng thời với chất lượng truy xuất; giảm token nhưng làm mất nội dung quan trọng không phải là tối ưu tốt.

Khi thay embedding model, cần lập chỉ mục lại vector theo không gian embedding mới và theo dõi giai đoạn chuyển đổi riêng. Không cộng số liệu giữa các model như thể chất lượng hoặc chi phí của chúng tương đương. Giữ nhãn model và phiên bản bảng giá giúp giải thích thay đổi sau mỗi lần nâng cấp.

## 13. Quy trình thực hành

1. Thêm Actuator và Micrometer registry vào ứng dụng Spring AI.
2. Xác định ranh giới đo ở tầng indexer và tầng embedding client.
3. Tạo metric cho token, số lô, kích thước lô, số chunk, thời gian, lỗi và chi phí ước tính.
4. Đánh dấu token là số liệu provider báo cáo hay số liệu tokenizer ước tính.
5. Gắn metric với thao tác `VectorStore.add` và `similaritySearch`, phân biệt `index` và `search`.
6. Viết unit test bằng `SimpleMeterRegistry` để kiểm tra cả trường hợp thành công và thất bại.
7. Xuất metric qua Prometheus, tạo dashboard và đặt cảnh báo theo SLA cùng ngân sách.
8. So sánh chi phí ước tính với usage thực tế từ nhà cung cấp và điều chỉnh mô hình giá khi cần.

Sau bài học, người học có thể giải thích sự khác nhau giữa tài liệu nguồn, chunk và embedding request item; chọn đúng loại meter cho từng đại lượng; phân biệt token thực tế với token ước tính; tính chi phí theo model; và dùng dashboard để phát hiện bất thường về hiệu năng, lỗi hoặc ngân sách. Đây là nền tảng để vận hành pipeline embedding và vector search có thể quan sát, kiểm soát và tối ưu theo dữ liệu thực tế.

