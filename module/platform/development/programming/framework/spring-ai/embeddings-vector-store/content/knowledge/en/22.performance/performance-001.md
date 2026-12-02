# Phân rã độ trễ thành đọc nguồn, tạo embeddings, ghi và truy vấn

Một pipeline RAG có thể cho kết quả đúng nhưng vẫn chậm vì thời gian xử lý bị phân tán qua nhiều hệ thống: đọc tệp hoặc tải nội dung từ xa, phân tích và chia chunk, gọi dịch vụ tạo embeddings, ghi vector vào kho lưu trữ, rồi tạo embedding cho câu hỏi và tìm kiếm các vector phù hợp. Nếu chỉ đo thời gian toàn bộ request, ta biết người dùng phải chờ bao lâu nhưng chưa biết công đoạn nào tạo ra phần lớn độ trễ.

Trong module Spring AI này, <code>EmbeddingModel</code> chịu trách nhiệm chuyển văn bản thành vector và <code>VectorStore</code> lưu trữ, lọc và tìm kiếm vector theo mức tương đồng ngữ nghĩa. Hai thành phần đó nằm giữa một quy trình rộng hơn gồm đọc nguồn, chuẩn bị tài liệu, ghi dữ liệu và truy xuất. Phân rã độ trễ giúp xác định đúng nút thắt, lựa chọn tối ưu phù hợp và kiểm chứng rằng thay đổi cải thiện trải nghiệm mà không làm giảm chất lượng truy xuất.

Bài học này xây dựng cách đo riêng từng giai đoạn của ingest và query, giải thích cách đọc số liệu khi Spring AI hoặc adapter gộp nhiều công đoạn vào một lời gọi, rồi đưa ra quy trình phân tích từ trace, metric và phép thử tải.

## 1. Hai luồng cần đo

Không nên xem ingest và query là cùng một request có cùng đặc tính. Ingest thường xử lý nhiều tài liệu, có thể chạy nền theo batch và chịu ảnh hưởng của kích thước nguồn. Query thường nằm trên đường phản hồi tương tác, xử lý một câu hỏi và có yêu cầu latency rõ ràng.

### 1.1. Luồng ingest

Một luồng nhập dữ liệu điển hình gồm:

1. Nhận job và chờ đến lượt xử lý.
2. Đọc nguồn: lấy tệp từ object storage, đọc filesystem, gọi connector hoặc tải nội dung web.
3. Phân tích và chuẩn hóa: giải mã định dạng, trích xuất văn bản, làm sạch nội dung.
4. Chia chunk và tạo metadata.
5. Tạo embeddings cho các chunk.
6. Ghi tài liệu/vector vào <code>VectorStore</code>.
7. Xác nhận trạng thái, cập nhật manifest hoặc checkpoint.

Có thể mô hình hóa thời gian của một job tuần tự như sau:

\[
T_{\text{ingest}} =
T_{\text{queue}} +
T_{\text{source}} +
T_{\text{parse}} +
T_{\text{chunk}} +
T_{\text{embedding}} +
T_{\text{write}} +
T_{\text{finalize}}
\]

Nếu các chunk được xử lý song song, tổng thời gian thực tế phụ thuộc đường găng của các nhánh, thời gian chờ tài nguyên và mức độ tranh chấp. Khi đó không thể cộng đơn giản thời gian CPU của mọi worker để suy ra thời gian người dùng phải chờ.

### 1.2. Luồng query

Một truy vấn tìm kiếm ngữ nghĩa thường có các bước:

1. Xác thực người dùng và xác định tenant/quyền truy cập.
2. Chuẩn bị câu hỏi, filter metadata và tham số tìm kiếm.
3. Tạo embedding cho câu hỏi.
4. Tìm vector gần nhất trong <code>VectorStore</code>.
5. Áp dụng ngưỡng điểm, lọc quyền bổ sung, sắp xếp hoặc rerank.
6. Chuẩn bị các đoạn tài liệu để chuyển sang bước tạo câu trả lời nếu ứng dụng có bước đó.

Một mô hình phân rã thường dùng:

\[
T_{\text{query}} =
T_{\text{auth}} +
T_{\text{query-embedding}} +
T_{\text{vector-search}} +
T_{\text{post-process}}
\]

Thời gian gọi LLM để sinh câu trả lời cần được đo thành giai đoạn riêng. Nếu gộp nó vào thời gian truy vấn vector, nhóm vận hành có thể tối ưu sai thành phần.

### 1.3. Sơ đồ quan sát

~~~mermaid
flowchart TD
    A[Ingest job] --> Q[Queue wait]
    Q --> S[Read source]
    S --> P[Parse and normalize]
    P --> C[Chunk and metadata]
    C --> E[Create embeddings]
    E --> W[Write VectorStore]
    W --> F[Finalize and checkpoint]

    U[User query] --> AU[Auth and policy]
    AU --> QE[Query embedding]
    QE --> VS[Vector search]
    VS --> PP[Filter and rerank]
    PP --> R[Retrieved documents]
~~~

Mỗi cạnh cần có ranh giới đo rõ ràng. Ví dụ, nếu timer bắt đầu trước lúc tải tệp và kết thúc sau khi chia chunk, metric đó là thời gian đọc cộng phân tích; nó không thể được gọi là thời gian đọc nguồn.

## 2. Định nghĩa các mốc thời gian nhất quán

Trước khi thêm metric, hãy thống nhất chính xác thời điểm bắt đầu và kết thúc của từng giai đoạn. Nếu mỗi nhóm tự định nghĩa một cách, dashboard sẽ không thể so sánh giữa các phiên bản.

| Giai đoạn | Bắt đầu đo | Kết thúc đo | Điều cần phân biệt |
|---|---|---|---|
| Queue wait | Job được chấp nhận | Worker bắt đầu xử lý | Thời gian chờ lịch chạy, không phải thời gian đọc nguồn |
| Source read | Bắt đầu lấy byte hoặc nội dung | Đã nhận đủ dữ liệu nguồn | Thời gian mạng, storage và retry |
| Parse | Bắt đầu giải mã/trích xuất | Có văn bản chuẩn hóa | CPU parser, lỗi định dạng, bộ nhớ |
| Chunk | Bắt đầu chia văn bản | Hoàn thành danh sách chunk | Số chunk, kích thước và quy tắc overlap |
| Embedding | Gửi yêu cầu đến model | Nhận đủ vector | Queue nội bộ, mạng, provider và batch |
| Vector write | Bắt đầu gửi dữ liệu lưu | Adapter xác nhận hoàn tất | Pool wait, DB, index và batch |
| Query embedding | Bắt đầu mã hóa câu hỏi | Nhận query vector | Cache hit/miss và provider latency |
| Vector search | Bắt đầu truy vấn backend | Nhận danh sách kết quả | Filter, index, topK và truyền dữ liệu |
| Post-process | Bắt đầu xử lý kết quả | Có tập tài liệu cuối cùng | ACL bổ sung, threshold, rerank |

Một request có thể có nhiều lần thử. Nên ghi riêng thời gian của từng attempt và tổng thời gian của giai đoạn, đồng thời đếm số lần retry. Nếu chỉ ghi tổng thời gian, một lần gọi chậm do retry sẽ khó phân biệt với một lần gọi đơn lẻ thực sự chậm.

Dùng đồng hồ monotonic để đo khoảng thời gian trong một tiến trình. Không lấy hai timestamp wall-clock từ các máy khác nhau rồi trừ cho nhau nếu chưa xử lý sai lệch đồng hồ. Với distributed tracing, dựa vào span và quan hệ parent/child để đọc thời gian từng thành phần.

Cần phân biệt ba đại lượng:

- **Latency:** thời gian hoàn thành một thao tác hoặc request.
- **Throughput:** số tài liệu, chunk, batch hoặc query hoàn tất trong một đơn vị thời gian.
- **Queue depth / wait:** lượng công việc đang chờ và thời gian chờ trước khi được xử lý.

Một worker có thể có latency mỗi batch thấp nhưng throughput tổng thể kém vì chỉ chạy một batch tại một thời điểm. Ngược lại, tăng concurrency có thể nâng throughput nhưng làm latency p95 tăng do provider throttling hoặc connection pool bị bão hòa.

## 3. Chọn metric để trả lời câu hỏi vận hành

Không cần tạo hàng trăm metric ngay từ đầu. Hãy bắt đầu với một bộ đủ để trả lời: giai đoạn nào chậm, chậm với loại nguồn nào, khối lượng xử lý bao nhiêu và lỗi có tăng không.

### 3.1. Timer cho từng giai đoạn

Ví dụ tên metric:

| Metric | Ý nghĩa |
|---|---|
| <code>rag.stage.duration</code> | Thời gian thực hiện một giai đoạn |
| <code>rag.stage.items</code> | Số item đi qua giai đoạn |
| <code>rag.embedding.tokens</code> | Lượng token gửi đến model nếu provider cung cấp |
| <code>rag.embedding.batch.size</code> | Số văn bản trong một batch |
| <code>rag.vectorstore.documents</code> | Số document được ghi hoặc trả về |
| <code>rag.pipeline.failures</code> | Số lần thất bại theo giai đoạn và nhóm lỗi |
| <code>rag.pipeline.retries</code> | Số lần retry |
| <code>rag.queue.wait</code> | Thời gian chờ trước khi worker xử lý |

Timer nên cung cấp count, total time và phân phối latency. Theo dõi p50, p95, p99 cùng số lượng mẫu. Average có thể hữu ích để tính tổng tài nguyên, nhưng dễ che khuất một nhóm request rất chậm.

Ví dụ, p50 embedding là 180 ms và p95 là 1.4 s cho thấy đa số yêu cầu hoàn tất nhanh nhưng phần đuôi có vấn đề. Hãy xem thêm batch size, token count, provider response, retry và concurrency để tìm nguyên nhân.

### 3.2. Kích thước công việc đi cùng thời gian

Chỉ đo thời gian là chưa đủ. Một lần tạo embedding cho 8 chunk và một lần tạo embedding cho 128 chunk không thể so sánh trực tiếp. Gắn số lượng item, số ký tự hoặc token, số trang và kích thước byte vào log hoặc metric phù hợp.

Các phép đo hữu ích gồm:

- Thời gian mỗi batch và số văn bản trong batch.
- Thời gian trên mỗi chunk, nhưng phải ghi rõ đây là thời gian phân bổ hay thời gian thực.
- Số token mỗi request và tổng token mỗi phút.
- Byte tải về, số trang phân tích và số chunk sinh ra.
- Số document ghi thành công và số document trả về trong query.

Không nên tạo metric label từ <code>document_id</code>, <code>source_id</code>, URL đầy đủ, query text, tenant ID hoặc các giá trị có vô hạn khả năng. Cardinality cao làm tăng bộ nhớ và chi phí hệ thống metrics. Dùng log hoặc trace có kiểm soát để tra cứu ID cụ thể; metric chỉ dùng các nhãn phân loại có số lượng giới hạn như <code>stage</code>, <code>source_type</code>, <code>provider</code>, <code>outcome</code> hoặc <code>operation</code>.

### 3.3. Histogram và percentile

Percentile giúp nhìn thấy độ trễ của phần lớn request và phần đuôi. p95 = 900 ms có nghĩa 95% mẫu quan sát không vượt quá 900 ms trong khoảng thống kê; nó không có nghĩa mọi request đều hoàn thành dưới mức đó.

Chọn cửa sổ thời gian đủ mẫu. Một p99 tính từ vài request không đáng tin. Khi so sánh hai phiên bản, giữ nguyên tải, dataset, cache state, batch size và cửa sổ quan sát.

Không cộng p95 của các stage để tạo p95 end-to-end. Percentile là thuộc tính của phân phối; các percentile riêng có thể đến từ những request khác nhau. Hãy đo thêm timer end-to-end cho mỗi job/query và dùng trace của cùng một request để xác định stage nào đóng góp vào latency của request đó.

## 4. Đo bằng Micrometer trong Spring Boot

Spring Boot thường dùng Micrometer để đưa metric vào hệ thống quan sát. Ta có thể bao một ranh giới nghiệp vụ bằng Timer để ghi nhận cả trường hợp thành công và lỗi. Ví dụ sau dùng một helper nhỏ để tránh lặp lại logic bắt đầu/kết thúc timer.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@Component
public class StageMetrics {

    private final MeterRegistry registry;

    public StageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(String stage, Supplier<T> operation) {
        Timer.Sample sample = Timer.start(registry);
        try {
            return operation.get();
        } finally {
            sample.stop(Timer.builder("rag.stage.duration")
                    .tag("stage", stage)
                    .register(registry));
        }
    }

    public void record(String stage, Runnable operation) {
        record(stage, () -> {
            operation.run();
            return null;
        });
    }
}
~~~

Timer được dừng trong <code>finally</code>, vì vậy cả lần chạy thành công lẫn lần ném exception đều được tính vào phân phối thời gian. Hệ thống cần một metric riêng để đếm lỗi; timer tự nó không cho biết thao tác thất bại hay thành công.

Có thể đặt các ranh giới đo quanh phần code ứng dụng kiểm soát được:

~~~java
List<RawSource> rawSources = metrics.record(
        "source.read",
        () -> sourceReader.read(sourceId)
);

List<Document> documents = metrics.record(
        "document.parse_chunk",
        () -> documentProcessor.parseAndChunk(rawSources)
);

metrics.record(
        "vectorstore.add",
        () -> vectorStore.add(documents)
);
~~~

Đây là ví dụ cấu trúc; <code>RawSource</code>, <code>sourceReader</code> và <code>documentProcessor</code> là abstraction của ứng dụng. Khi áp dụng vào code thật, hãy đặt ranh giới timer đúng với thời điểm bắt đầu và kết thúc đã thống nhất ở phần trước. Nếu <code>parseAndChunk</code> bao gồm cả đọc file, hãy tách hai thao tác ở tầng implementation để đo riêng.

### 4.1. Phân biệt thời gian add với thời gian embedding và ghi vector

Một điểm dễ gây hiểu nhầm là lời gọi <code>VectorStore.add(documents)</code>. Với nhiều adapter, thao tác này tự gọi <code>EmbeddingModel</code> để tạo vector rồi mới ghi xuống backend. Vì vậy, timer quanh <code>add</code> có thể bao gồm cả embedding, serialization, network và ghi vector.

Nếu chỉ có timer <code>vectorstore.add</code>, hãy đặt tên và diễn giải nó là latency tổng của thao tác add. Không kết luận đó là thời gian ghi database thuần túy.

Để phân rã sâu hơn:

1. Đo lời gọi <code>EmbeddingModel</code> ở đúng bean/decorator mà adapter sử dụng.
2. Đo phần gửi lệnh và phản hồi từ backend bằng instrumentation của adapter, JDBC, HTTP client hoặc database.
3. Dùng trace để xem embedding span và database span nằm bên trong thao tác add như thế nào.
4. Kiểm tra adapter có thực hiện embedding theo batch, ghi theo batch hay flush/index bất đồng bộ không.

Một số kiến trúc tự gọi <code>EmbeddingModel.embed(...)</code> rồi gửi vector đến API lưu trữ cấp thấp. Trong kiến trúc đó có thể đo riêng embedding và write trực tiếp. Nhưng không gọi embed trước rồi tiếp tục gọi <code>VectorStore.add(documents)</code> nếu adapter lại tạo embedding lần nữa; thao tác đó làm tăng chi phí và khiến phép đo sai.

### 4.2. Đo riêng query embedding và vector search

Tương tự, <code>VectorStore.similaritySearch(searchRequest)</code> có thể tự tạo embedding cho câu hỏi trước khi truy vấn backend. Khi đó timer bên ngoài đo toàn bộ search flow, không chỉ thời gian truy vấn database.

Muốn phân rã query:

- Đo <code>EmbeddingModel</code> mà adapter dùng để tạo query vector.
- Dùng instrumentation của vector database hoặc adapter để đo thời gian thực thi tìm kiếm.
- Nếu adapter hỗ trợ API truy vấn bằng vector đã có sẵn, đo hai ranh giới riêng theo đúng API đó.
- Giữ thêm timer tổng quanh thao tác similarity search để biết latency người gọi thực sự trải nghiệm.

Không lấy thời gian tổng trừ đi p95 embedding để ước lượng p95 database. Các percentile không thể trừ như vậy. Dùng span con của cùng trace hoặc histogram riêng và phép đo backend.

### 4.3. Đếm số item và kích thước batch

Có thể ghi số item đi qua stage bằng Counter hoặc DistributionSummary. Ví dụ:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class BatchMetrics {

    private final DistributionSummary embeddingBatchSize;

    public BatchMetrics(MeterRegistry registry) {
        this.embeddingBatchSize = DistributionSummary
                .builder("rag.embedding.batch.size")
                .register(registry);
    }

    public void recordEmbeddingBatch(int itemCount) {
        embeddingBatchSize.record(itemCount);
    }
}
~~~

Nên tạo meter một lần khi khởi tạo hoặc để Micrometer quản lý meter theo registry; tránh tạo cấu hình meter khác nhau cho mỗi request. Nếu cần số lượng item thành công, hãy tăng Counter sau khi stage hoàn tất. Nếu cần theo dõi item lỗi, ghi riêng số item thất bại hoặc trạng thái batch.

## 5. Dùng trace để nhìn đường đi của một request

Metric trả lời câu hỏi “điều gì đang xảy ra trên diện rộng?”. Trace trả lời “request này đã đi qua những bước nào và chờ ở đâu?”. Một trace ingest có thể chứa các span như:

- <code>source.read</code>: tải nội dung từ storage hoặc connector.
- <code>document.parse</code>: giải mã và trích xuất.
- <code>document.chunk</code>: chia đoạn và tạo metadata.
- <code>embedding.create</code>: gọi provider để tạo vector.
- <code>vectorstore.write</code>: gửi dữ liệu đến kho vector.
- <code>pipeline.finalize</code>: cập nhật trạng thái và checkpoint.

Với query, tạo span cho xác thực, query embedding, vector search và post-process. Dùng parent/child span để giữ quan hệ giữa request và các lời gọi hạ tầng.

Nếu một stage gọi nhiều dịch vụ, span con giúp phân biệt thời gian xử lý trong ứng dụng với thời gian chờ bên ngoài. Ví dụ <code>embedding.create</code> có thể có span HTTP client bên dưới. Khi đó cần xác định rõ span nào đo tổng thời gian và span nào đo thời gian mạng để tránh cộng trùng.

Không đưa nội dung tài liệu, prompt, API key, access token hoặc URL có query chứa bí mật vào span attribute. Có thể ghi <code>source_type</code>, <code>provider</code>, <code>model_family</code>, batch size, số token và mã tương quan không nhạy cảm. Với mã nguồn hoặc document ID, dùng log được kiểm soát hoặc ID đã pseudonymize nếu cần tra cứu.

Khi bật instrumentation của Spring AI, Spring Boot, Micrometer hoặc adapter, hãy kiểm tra phiên bản và thành phần thực tế có phát observation hay không. Không giả định mọi vector store đều xuất cùng một tập span. Nếu thiếu ranh giới cần đo, bổ sung instrumentation tại service hoặc adapter do ứng dụng quản lý.

## 6. Phân tích riêng từng công đoạn

### 6.1. Đọc nguồn

Thời gian đọc nguồn có thể gồm DNS lookup, thiết lập TCP/TLS, xác thực connector, chờ storage, truyền byte và retry. Đo tổng thời gian đọc cùng kích thước dữ liệu, số lần gọi và số byte nhận được.

Dấu hiệu thường gặp:

- p95 tăng theo kích thước file: băng thông, tải file hoặc storage throughput có thể là nút thắt.
- Thời gian cao nhưng byte thấp: có thể đang chờ DNS, TLS, rate limit, connector hoặc metadata request.
- Chỉ một loại nguồn chậm: kiểm tra riêng connector, vùng lưu trữ, giới hạn API và vị trí mạng.
- Queue wait cao trong khi source read thấp: tăng tốc đọc nguồn không giải quyết được vấn đề; cần xem worker concurrency và lịch xử lý.

Tối ưu phù hợp có thể là đọc theo luồng, tái sử dụng kết nối, tải song song có giới hạn hoặc đặt worker gần storage. Không tải đồng thời không giới hạn: điều đó có thể làm cạn socket, băng thông và quota của nguồn.

### 6.2. Phân tích và chunking

Parser có thể tốn CPU và bộ nhớ, đặc biệt với PDF nhiều trang, DOCX lớn, HTML phức tạp hoặc file có cấu trúc bất thường. Đo thời gian parse riêng với chunking, đồng thời ghi số trang, số ký tự và số chunk.

Nếu parse chiếm phần lớn thời gian, hãy xem định dạng nào chậm, có bước OCR hay không, parser có chạy đồng bộ trên request thread hay không và có thể xử lý theo luồng hay không. Nếu chunking tạo quá nhiều đoạn nhỏ, số lần gọi embedding và số vector cần ghi sẽ tăng. Nếu chunk quá lớn, chi phí token và độ trễ mỗi request embedding có thể tăng, đồng thời chất lượng retrieval có thể giảm.

Không tối ưu chunk size chỉ dựa trên latency. Cần đo thêm recall/precision hoặc chỉ số đánh giá truy xuất của bộ dữ liệu đại diện để tránh đổi chất lượng lấy tốc độ mà không nhận ra.

### 6.3. Tạo embeddings

Đo thời gian mỗi request embedding, số văn bản, tổng token, kích thước batch, provider, model và số lần retry. Phân biệt thời gian chuẩn bị payload, thời gian chờ connection pool, thời gian gửi/nhận và thời gian provider xử lý nếu có dữ liệu tương ứng.

Các nguyên nhân thường gặp:

- Batch quá nhỏ khiến overhead mạng chiếm tỷ trọng lớn.
- Batch quá lớn làm tăng thời gian xử lý, kích thước payload hoặc vượt giới hạn provider.
- Tăng concurrency khiến provider throttling hoặc queue chờ tăng.
- Một số tài liệu dài tạo token count cao và kéo latency lên.
- Retry làm tăng tổng thời gian và có thể nhân tải lên provider.
- Cache embedding không có hiệu quả do khóa cache không ổn định hoặc nội dung thay đổi liên tục.

Thử nhiều batch size và mức concurrency trên cùng tập dữ liệu. Đo throughput, p95, lỗi, token và chi phí song song. Chọn cấu hình đạt mục tiêu throughput mà vẫn giữ latency và tỷ lệ lỗi trong giới hạn.

Nếu dùng cache, khóa phải phản ánh chính xác nội dung, model, cấu hình embedding và phiên bản chuẩn hóa. Không dùng kết quả của một model cho model khác hoặc tái sử dụng vector sau khi đổi preprocessing mà không có chính sách tương thích.

### 6.4. Ghi VectorStore

Thời gian ghi có thể bao gồm chuyển đổi document, serialize metadata/vector, chờ connection pool, network, transaction, index maintenance và xác nhận từ backend. Ghi số document trong batch, kích thước vector, kích thước metadata, số lần retry và số document thực sự được lưu.

Với PGvector, cần xem cả thời gian ở ứng dụng lẫn phía PostgreSQL: connection pool wait, transaction, lock, WAL, index và truy vấn ghi. Khi index hoặc vacuum đang bận, latency có thể khác biệt so với môi trường thử nghiệm nhỏ. Dùng công cụ quan sát PostgreSQL và kế hoạch thực thi cho truy vấn liên quan khi cần; timer của ứng dụng không thể tự giải thích thời gian trong database.

Tăng batch size có thể giảm overhead mỗi document nhưng làm transaction lớn hơn, giữ connection lâu hơn và tăng rủi ro khi batch thất bại. Thử nghiệm với kích thước tăng dần, đo cả latency và khả năng phục hồi. Nếu backend xác nhận ghi trước khi index cập nhật hoàn tất, hãy đo riêng thời gian đến khi dữ liệu có thể truy vấn và mô tả rõ semantics của chỉ số.

### 6.5. Truy vấn vector

Tách query embedding, thời gian backend search và post-process nếu adapter cho phép. Theo dõi <code>topK</code>, filter metadata, số kết quả trả về, thời gian pool wait, cache hit và kích thước tập dữ liệu.

Với PGvector, thời gian truy vấn phụ thuộc số vector, số chiều, index, cấu hình search, filter và phân bố dữ liệu. Một filter tenant có thể làm thay đổi số hàng ứng viên hoặc khả năng sử dụng index. So sánh query với cùng điều kiện filter và cùng topK; nếu bỏ filter để benchmark, kết quả có thể không phản ánh đường chạy production.

Nếu vector search nhanh nhưng query tổng chậm, xem query embedding, auth, pool wait, post-filter hoặc rerank. Nếu p95 search tăng khi dữ liệu lớn dần, kiểm tra kế hoạch truy vấn, index và cấu hình backend bằng dữ liệu gần với quy mô thật.

## 7. Đọc số liệu bằng một ví dụ

Giả sử một job ingest có các thời gian minh họa sau:

| Giai đoạn | Thời gian |
|---|---:|
| Queue wait | 15 ms |
| Đọc nguồn | 120 ms |
| Parse và chunk | 40 ms |
| Tạo embeddings | 600 ms |
| Ghi VectorStore | 180 ms |
| Finalize | 25 ms |
| **Tổng** | **980 ms** |

Trong ví dụ này, embedding chiếm phần lớn thời gian xử lý tuần tự. Nhóm có thể thử batch size, giảm overhead gọi provider hoặc giới hạn concurrency hợp lý. Tuy nhiên, cần đo lại p95 và throughput sau thay đổi; nếu provider bắt đầu throttling thì latency tổng có thể xấu đi dù batch lớn hơn.

Một query có thể có số liệu minh họa:

| Giai đoạn | Thời gian |
|---|---:|
| Auth và dựng filter | 20 ms |
| Query embedding | 210 ms |
| Vector search | 35 ms |
| Post-process | 15 ms |
| **Tổng** | **280 ms** |

Ở đây vector search chỉ chiếm một phần nhỏ. Tối ưu index PGvector có thể không cải thiện đáng kể latency tổng nếu query embedding mới là thành phần chi phối. Các số liệu trên chỉ minh họa cách đọc phép đo, không phải benchmark hay cam kết hiệu năng của Spring AI.

## 8. Ma trận chẩn đoán nhanh

| Triệu chứng | Nơi cần kiểm tra | Hướng xử lý có thể thử |
|---|---|---|
| Ingest chậm, source read cao | Storage, connector, DNS, mạng, retry | Đo byte và request; tái sử dụng kết nối; giới hạn tải song song |
| Parse cao, embedding thấp | Parser, OCR, định dạng, CPU/memory | Tách parser theo định dạng; xử lý nền; tối ưu bước trích xuất |
| Embedding cao, batch nhỏ | Network overhead, provider, batch size | Thử batch lớn hơn trong giới hạn; đo token và throughput |
| Embedding p95 cao, p50 ổn | Tài liệu dài, throttling, retry, concurrency | Phân nhóm theo token; giảm tranh chấp; kiểm tra retry và quota |
| Vector write cao | Connection pool, transaction, index, backend | Đo pool wait và DB time; thử batch; xem lock và index |
| Query tổng cao, search thấp | Query embedding, auth, post-process | Đo các span con; xem cache và filter construction |
| Search tăng theo dữ liệu | Index, dimension, filter, topK, query plan | Kiểm tra kế hoạch truy vấn và cấu hình index với dữ liệu thật |
| Throughput thấp nhưng latency thấp | Worker concurrency, queue, batch scheduling | Tăng worker có giới hạn; kiểm tra downstream capacity |
| p95 tăng khi tăng concurrency | Provider throttling, pool exhaustion, contention | Giảm concurrency; thêm backpressure; thử tải theo nấc |
| Dashboard báo nhanh nhưng người dùng chờ lâu | Queue, frontend/network, bước LLM hoặc serialization bị bỏ sót | Đo end-to-end tại ranh giới request và trace toàn luồng |

Đừng kết luận từ một biểu đồ đơn lẻ. Đối chiếu latency với số lượng công việc, kích thước dữ liệu, error rate, retry, queue depth và tải hệ thống tại cùng khoảng thời gian.

## 9. Thiết kế phép thử hiệu năng có thể lặp lại

Một phép thử có ý nghĩa phải cố định hoặc ghi lại những yếu tố ảnh hưởng kết quả:

- Dataset đại diện cho loại tài liệu và kích thước thực tế.
- Phiên bản ứng dụng, Spring AI, adapter, provider và model.
- Chunk size, overlap, metadata và filter.
- Batch size, worker concurrency và connection pool.
- Cache warm/cold, trạng thái index và kích thước VectorStore.
- TopK, filter và phân bố query.
- Vùng mạng, cấu hình máy, giới hạn CPU/memory và quota provider.

Nên chạy theo các pha: warm-up, tải ổn định, tăng tải theo nấc, giữ tải ở mức mục tiêu và kiểm tra sau khi dừng tải. Tách thử ingest khỏi query trước để xác định đặc tính từng luồng; sau đó thử hỗn hợp để phát hiện tranh chấp CPU, connection pool, provider quota và I/O.

Ghi p50/p95/p99, throughput, error rate, retry, queue wait và tài nguyên. Chạy đủ lâu để có số mẫu phù hợp, nhưng không dùng thời gian chạy dài để che giấu lỗi. Nếu provider hoặc dữ liệu ngoài không ổn định, ghi rõ giới hạn phép thử và lặp lại để xác nhận xu hướng.

Khi so sánh trước/sau, thay đổi một nhóm biến mỗi lần. Nếu cùng lúc thay batch size, chunk size, concurrency và index, sẽ khó biết yếu tố nào tạo ra cải thiện hoặc hồi quy.

## 10. Cảnh báo khi đọc và cộng số liệu

Có một số lỗi đo lường thường khiến kết luận sai:

1. **Đặt timer quá rộng:** timer source read thực tế bao gồm parse hoặc retry.
2. **Đếm trùng thời gian lồng nhau:** timer vectorstore add bao cả embedding; cộng thêm embedding timer sẽ đếm cùng một khoảng thời gian hai lần.
3. **Cộng percentile:** p95 từng stage không cộng thành p95 end-to-end.
4. **Không đo queue:** latency của worker thấp nhưng job vẫn chờ lâu trước khi bắt đầu.
5. **Không phân loại kích thước:** batch 10 và batch 500 được gộp chung một phân phối.
6. **Chỉ xem average:** một nhóm request chậm bị che bởi nhiều request nhanh.
7. **Trộn warm-up và steady state:** cache, connection pool và JIT làm kết quả ban đầu khác với tải ổn định.
8. **Gắn label có cardinality cao:** metric tăng không kiểm soát và dashboard khó hoạt động.
9. **Đo thời gian method trả về thay vì công việc hoàn tất:** với <code>CompletableFuture</code> hoặc pipeline reactive, thời gian tạo future không phải thời gian xử lý xong.
10. **Bỏ qua retry và lỗi:** chỉ đo request thành công có thể khiến hệ thống trông nhanh hơn thực tế.

Với xử lý bất đồng bộ, timer phải kết thúc khi stage thực sự hoàn tất. Với <code>CompletableFuture</code>, có thể gắn việc dừng timer vào <code>whenComplete</code>. Với reactive pipeline, dùng instrumentation tương thích Reactor và đảm bảo đo thời gian subscription đến terminal signal. Không gọi một timer quanh thao tác tạo publisher rồi xem đó là thời gian thực thi.

## 11. Quy trình tìm nút thắt trong production

Khi latency tăng, thực hiện theo trình tự có thể kiểm chứng:

1. Xác định luồng bị ảnh hưởng: ingest, query hay cả hai; xác định thời điểm bắt đầu và phạm vi người dùng/loại nguồn.
2. So sánh end-to-end p50/p95/p99 với baseline và kiểm tra số mẫu.
3. Mở trace của request chậm để tìm span dài nhất trên đường găng.
4. Đối chiếu metric của stage với batch size, token, byte, topK, retry và queue depth.
5. Kiểm tra tài nguyên và dependency: CPU, memory, network, pool, provider quota, database lock/index.
6. Đưa ra giả thuyết có thể đo, thay đổi một yếu tố trong môi trường thử nghiệm hoặc rollout giới hạn.
7. Đo lại cùng dataset và tải; kiểm tra cả latency, throughput, lỗi và chất lượng retrieval.
8. Giữ thay đổi khi đạt mục tiêu; nếu không, hoàn nguyên và ghi nhận kết quả để tránh lặp lại giả thuyết sai.

Đặt ngưỡng cảnh báo theo SLO của từng luồng và từng stage. Ví dụ, query tương tác có thể cần cảnh báo p95 theo cửa sổ ngắn, trong khi ingest nền cần theo dõi queue age và thời gian hoàn tất job. Chọn ngưỡng dựa trên baseline và yêu cầu sản phẩm; không dùng một con số latency chung cho mọi nguồn và mọi loại thao tác.

## 12. Checklist triển khai

- [ ] Có timer end-to-end riêng cho ingest job và query.
- [ ] Có ranh giới đo cho source read, parse/chunk, embedding, vector write và query.
- [ ] Đo queue wait, retry và thời gian từng attempt.
- [ ] Ghi số byte, số trang, số chunk, batch size và token count phù hợp.
- [ ] Phân biệt latency của <code>VectorStore.add</code> tổng với thời gian embedding và ghi backend.
- [ ] Xác minh adapter có tự tạo query embedding bên trong <code>similaritySearch</code> hay không.
- [ ] Dùng metric percentile và throughput; không chỉ xem average.
- [ ] Metric label có cardinality giới hạn và không chứa dữ liệu nhạy cảm.
- [ ] Trace có span theo giai đoạn và không ghi prompt, tài liệu hay credential.
- [ ] Phép thử hiệu năng dùng dataset, cấu hình, tải và cache state có thể lặp lại.
- [ ] Sau tối ưu, đánh giá lại latency, throughput, error rate và chất lượng retrieval.

Phân rã độ trễ giúp nhóm phát triển nhìn thấy chi phí thực của từng bước từ nguồn dữ liệu đến kết quả truy xuất. Khi đo đúng ranh giới, kết hợp timer với trace và kích thước công việc, ta có thể xác định liệu thời gian đang nằm ở đọc nguồn, xử lý tài liệu, tạo embeddings, ghi vector hay truy vấn. Với Spring AI, cần đặc biệt chú ý những adapter gộp embedding và thao tác vector vào cùng một lời gọi để không gán nhầm nguyên nhân. Các phép đo nhất quán và có thể lặp lại là cơ sở để tối ưu hiệu năng mà vẫn giữ chất lượng tìm kiếm ngữ nghĩa.
