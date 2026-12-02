# Tính đồng bộ của lời gọi embeddings và cách bố trí luồng thực thi

Trong Spring AI, `EmbeddingModel` cung cấp API để biến văn bản thành vector. Các phương thức phổ biến như `embed(text)`, `embed(texts)` hoặc `embedForResponse(texts)` là lời gọi đồng bộ: luồng đang gọi chờ cho đến khi model trả kết quả hoặc phát sinh lỗi. Đặc điểm này ảnh hưởng trực tiếp đến cách tổ chức service, controller, tác vụ nạp dữ liệu và giới hạn tải của ứng dụng.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần hiểu rõ điểm chờ này vì `VectorStore.add(...)` và `VectorStore.similaritySearch(...)` thường gọi embedding model bên trong. Nếu gọi các phương thức đó trong một request HTTP, luồng xử lý request sẽ chờ cả bước gọi model từ xa và bước truy cập vector store. Muốn tăng khả năng xử lý đồng thời, ứng dụng phải chủ động chọn batch, executor, giới hạn concurrency và cơ chế backpressure phù hợp.

## 1. Lời gọi EmbeddingModel là đồng bộ

`EmbeddingModel` là abstraction của Spring AI cho mô hình embedding. Ứng dụng truyền văn bản hoặc danh sách văn bản vào model và nhận vector tương ứng. Với API đồng bộ, trình tự thực thi có dạng:

```mermaid
sequenceDiagram
    participant App as Service
    participant Model as EmbeddingModel
    participant API as Embedding Provider
    App->>Model: embed(text)
    Model->>API: Gửi yêu cầu HTTP
    Note over App,API: Luồng gọi đang chờ phản hồi
    API-->>Model: Vector embedding
    Model-->>App: float[]
    Note over App: Tiếp tục xử lý
```

Ví dụ gọi trực tiếp:

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Service;

@Service
public class EmbeddingService {

    private final EmbeddingModel embeddingModel;

    public EmbeddingService(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public float[] embedOne(String text) {
        return embeddingModel.embed(text);
    }

    public List<float[]> embedBatch(List<String> texts) {
        return embeddingModel.embed(texts);
    }
}
```

Trong ví dụ, `embedOne` chỉ trả về sau khi lời gọi embedding hoàn tất. `embedBatch` nhận nhiều văn bản trong một lần gọi API Java; adapter/provider quyết định cách chia lô và gọi dịch vụ bên dưới. Không nên mặc định rằng một lần gọi `embed(List<String>)` luôn tương ứng chính xác với một HTTP request duy nhất.

Đồng bộ không có nghĩa là toàn bộ ứng dụng chỉ chạy được một tác vụ tại một thời điểm. Nhiều request vẫn có thể được xử lý trên nhiều luồng khác nhau. Tuy nhiên, mỗi luồng gọi `EmbeddingModel` sẽ bị giữ trong thời gian chờ kết quả. Nếu số request đồng thời tăng cao, các luồng và kết nối có thể bị chiếm dụng, làm tăng độ trễ hoặc gây quá tải dịch vụ embedding.

## 2. Điểm chờ trong pipeline VectorStore

Khi dùng `VectorStore`, ứng dụng thường không cần gọi `EmbeddingModel` trực tiếp. Adapter vector store dùng model đã cấu hình để tạo vector cho tài liệu lúc nạp và tạo vector cho câu hỏi lúc truy xuất.

```mermaid
flowchart TD
    subgraph ADD[Thêm tài liệu]
        A[Service gọi VectorStore.add] --> B[EmbeddingModel tạo embedding cho tài liệu]
        B --> C[VectorStore ghi nội dung, vector và metadata]
    end
    subgraph SEARCH[Tìm kiếm]
        D[Service gọi similaritySearch] --> E[EmbeddingModel tạo embedding cho câu hỏi]
        E --> F[Vector store truy vấn vector database]
        F --> G[Trả về Document phù hợp]
    end
```

| Thao tác | Các bước chính | Điểm chờ có thể xuất hiện |
|---|---|---|
| `vectorStore.add(documents)` | Tạo embedding cho nội dung, sau đó lưu tài liệu và vector | Gọi dịch vụ embedding; ghi vào database |
| `vectorStore.similaritySearch(request)` | Tạo embedding câu hỏi, sau đó tìm vector gần nhất | Gọi dịch vụ embedding; truy vấn database |
| `embeddingModel.embed(text)` | Gửi văn bản đến model và nhận vector | Gọi dịch vụ embedding |

Vì vậy, khi một controller gọi `vectorStore.add(...)`, luồng request thường chờ cho đến khi cả bước embedding và thao tác lưu hoàn tất. Tương tự, tìm kiếm chờ model tạo vector câu hỏi rồi chờ database trả kết quả. Thời gian phản hồi tổng thể bao gồm các bước này và phần xử lý ứng dụng.

Không nên gọi `embeddingModel.embed(text)` trước rồi tiếp tục gọi `vectorStore.add(document)` với cùng văn bản nếu adapter vector store tự tạo embedding. Làm như vậy thường tạo embedding hai lần, tăng độ trễ và chi phí. Chỉ tự gọi `EmbeddingModel` khi ứng dụng cần dùng vector cho một quy trình riêng hoặc tự quản lý bước lưu vector.

## 3. Bố trí luồng đồng bộ cho ứng dụng Spring MVC

Với ứng dụng Spring MVC có lưu lượng vừa phải, gọi trực tiếp từ service là cách đơn giản và dễ kiểm soát. Servlet request thread sẽ chờ lời gọi embedding hoàn tất rồi trả response.

```java
@RestController
@RequestMapping("/api/embeddings")
public class EmbeddingController {

    private final EmbeddingService embeddingService;

    public EmbeddingController(EmbeddingService embeddingService) {
        this.embeddingService = embeddingService;
    }

    @PostMapping
    public EmbeddingResponse create(@RequestBody EmbeddingRequest request) {
        float[] vector = embeddingService.embedOne(request.text());
        return new EmbeddingResponse(vector.length);
    }

    public record EmbeddingRequest(String text) {}
    public record EmbeddingResponse(int dimensions) {}
}
```

Controller trả về số chiều để minh họa kết quả, tránh gửi toàn bộ vector ra client nếu nghiệp vụ không cần. Trong ứng dụng thực tế, nên kiểm tra nội dung đầu vào, giới hạn độ dài văn bản và xử lý ngoại lệ từ provider.

**Các trường hợp phù hợp với lời gọi đồng bộ trực tiếp:**

- Request chỉ xử lý một lượng văn bản nhỏ và người dùng cần kết quả ngay.
- Số request đồng thời nằm trong giới hạn thread pool, connection pool và hạn mức provider.
- Có timeout rõ ràng và ứng dụng có cách trả lỗi khi model không phản hồi.

Không nên để một request HTTP kéo dài để embedding hàng nghìn tài liệu. Với công việc nạp dữ liệu lớn, thường nên tạo job, xử lý ở background worker và cho client theo dõi trạng thái thay vì giữ kết nối HTTP mở suốt quá trình.

## 4. Batch embeddings để giảm overhead

Khi có nhiều văn bản độc lập, ưu tiên gom chúng thành batch thay vì gọi `embed` riêng lẻ từng phần tử. Batch có thể giảm số lần gọi mạng và tận dụng khả năng xử lý nhiều input của provider.

```java
List<String> texts = List.of(
    "Chính sách hoàn tiền trong vòng 30 ngày.",
    "Sản phẩm được bảo hành theo điều kiện của nhà sản xuất.",
    "Khách hàng có thể theo dõi trạng thái đơn hàng trên ứng dụng."
);

List<float[]> vectors = embeddingModel.embed(texts);
```

Kết quả chứa vector tương ứng với các văn bản đầu vào theo thứ tự được API hỗ trợ. Khi tự xử lý batch, hãy giữ mối liên hệ giữa từng văn bản, mã tài liệu và vector để lưu đúng bản ghi.

Nếu dùng `VectorStore`, có thể truyền nhiều `Document` vào `add`:

```java
List<Document> documents = List.of(
    new Document("Chính sách hoàn tiền trong vòng 30 ngày.",
        Map.of("sourceId", "refund-01", "category", "policy")),
    new Document("Sản phẩm được bảo hành theo điều kiện của nhà sản xuất.",
        Map.of("sourceId", "warranty-01", "category", "support"))
);

vectorStore.add(documents);
```

Adapter vector store có thể dùng chiến lược batching riêng để gửi nội dung tới model. Kích thước lô tối đa, giới hạn token, số input trong một request và cách chia batch phụ thuộc model/provider cùng phiên bản adapter. Cần kiểm tra giới hạn thực tế và cấu hình tương ứng; batch quá lớn có thể bị từ chối, vượt thời gian chờ hoặc tiêu tốn nhiều bộ nhớ.

Một quy trình nạp tài liệu dài thường gồm các bước:

1. Đọc và chuẩn hóa nguồn dữ liệu.
2. Chia tài liệu thành các chunk có kích thước phù hợp.
3. Gom các chunk thành batch theo giới hạn model.
4. Gọi `VectorStore.add(batch)` hoặc tạo embedding rồi lưu theo quy trình tùy chỉnh.
5. Ghi nhận kết quả, lỗi và trạng thái của từng nguồn.

Batching và chunking giải quyết hai vấn đề khác nhau. Chunking quyết định đơn vị nội dung nào được embedding; batching quyết định có bao nhiêu đơn vị được gửi trong một đợt xử lý. Một tài liệu có thể tạo ra nhiều chunk, sau đó các chunk được gom thành nhiều batch.

## 5. Xử lý đồng thời có giới hạn bằng TaskExecutor

Khi có nhiều tác vụ embedding độc lập, có thể chuyển lời gọi đồng bộ sang một executor chuyên dụng. Các lời gọi vẫn đồng bộ bên trong worker thread, nhưng request thread hoặc luồng điều phối có thể tiếp tục xử lý công việc khác.

Không nên tạo một thread mới cho mỗi văn bản hoặc dùng `parallelStream()` không giới hạn. Hãy dùng thread pool có số luồng và hàng đợi hữu hạn để kiểm soát lượng công việc đang chờ.

Ví dụ cấu hình executor:

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class EmbeddingExecutionConfig {

    @Bean("embeddingExecutor")
    public ThreadPoolTaskExecutor embeddingExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("embedding-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        return executor;
    }
}
```

Các con số `4`, `8` và `100` chỉ là cấu hình khởi đầu để minh họa. Cần điều chỉnh theo độ trễ provider, giới hạn request, số kết nối database, CPU, bộ nhớ và tải thực tế. `AbortPolicy` từ chối tác vụ khi worker và hàng đợi đều đã đầy; service hoặc tầng API phải xử lý tình huống bị từ chối thay vì để yêu cầu biến mất không được ghi nhận.

Service chạy tác vụ nền:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class AsyncIndexingService {

    private final VectorStore vectorStore;

    public AsyncIndexingService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Async("embeddingExecutor")
    public CompletableFuture<Void> addDocuments(List<Document> documents) {
        vectorStore.add(documents);
        return CompletableFuture.completedFuture(null);
    }
}
```

`@Async` cần được bật bằng `@EnableAsync` và phương thức phải được gọi qua Spring proxy, thường là từ một bean khác. Gọi một phương thức `@Async` từ phương thức khác trong cùng object (self-invocation) sẽ không đi qua proxy và có thể khiến lời gọi vẫn chạy đồng bộ. Nếu cần báo trạng thái job, hãy lưu trạng thái trước khi gửi tác vụ và cập nhật thành công/thất bại trong worker.

`CompletableFuture` ở đây giúp người gọi theo dõi kết quả bất đồng bộ. Bản thân `VectorStore.add` vẫn là lời gọi đồng bộ và chiếm một worker thread trong suốt thời gian embedding cùng ghi database. Khi executor đầy, cần trả phản hồi phù hợp, chẳng hạn từ chối tiếp nhận job hoặc yêu cầu thử lại sau; không tăng vô hạn kích thước hàng đợi.

## 6. Dùng trong ứng dụng WebFlux mà không chặn event-loop

WebFlux sử dụng event-loop để xử lý nhiều kết nối với số lượng luồng nhỏ. Nếu gọi `EmbeddingModel` đồng bộ hoặc gọi PGvector adapter dùng JDBC trực tiếp trên event-loop, luồng này sẽ bị giữ trong khi chờ mạng hoặc database. Một request chậm có thể ảnh hưởng đến nhiều request khác được xử lý trên cùng event-loop.

Nếu provider adapter hoặc vector store đang dùng là blocking, hãy chuyển toàn bộ đoạn blocking sang scheduler/executor dành riêng. Ví dụ với Reactor:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;

@Service
public class ReactiveSearchService {

    private final VectorStore vectorStore;
    private final Scheduler embeddingScheduler;

    public ReactiveSearchService(
            VectorStore vectorStore,
            Scheduler embeddingScheduler) {
        this.vectorStore = vectorStore;
        this.embeddingScheduler = embeddingScheduler;
    }

    public Mono<List<Document>> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .build();

        return Mono.fromCallable(() -> vectorStore.similaritySearch(request))
            .subscribeOn(embeddingScheduler);
    }
}
```

Tạo scheduler có giới hạn:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Configuration
public class ReactorEmbeddingConfig {

    @Bean(destroyMethod = "dispose")
    public Scheduler embeddingScheduler() {
        return Schedulers.newBoundedElastic(
            8, 100, "embedding-blocking"
        );
    }
}
```

Ví dụ trên chuyển cả lời gọi embedding lẫn truy vấn PGvector sang scheduler vì `similaritySearch` thực hiện hai bước blocking. Controller WebFlux có thể trả `Mono<List<Document>>` mà không gọi `.block()` trên event-loop.

Đóng gói một lời gọi blocking trong `Mono` không biến provider thành API non-blocking. Nó chỉ chuyển điểm chờ sang worker thread để event-loop không bị chặn. Nếu dùng driver reactive và provider có API bất đồng bộ thực sự, có thể thiết kế pipeline reactive xuyên suốt; cần xác nhận khả năng cụ thể của adapter đang sử dụng.

## 7. Chọn cách chạy theo loại công việc

| Loại công việc | Cách bố trí phù hợp | Lý do |
|---|---|---|
| Tạo embedding cho một câu ngắn trong request MVC | Gọi đồng bộ trong service | Luồng đơn giản, độ trễ dễ quan sát và trả kết quả ngay |
| Tạo embedding cho danh sách nhỏ | Batch `embed(List<String>)` | Giảm overhead gọi riêng từng input |
| Nạp nhiều tài liệu vào vector store | `VectorStore.add(batch)` với batch size phù hợp | Adapter có thể tận dụng batching và lưu theo nhóm |
| Nạp dữ liệu lớn hoặc chạy định kỳ | Background worker với executor hữu hạn hoặc job queue | Không giữ request HTTP lâu và có thể quản lý tiến độ |
| WebFlux gọi adapter đồng bộ/JDBC | Offload toàn bộ đoạn blocking sang scheduler riêng | Bảo vệ event-loop khỏi thao tác chờ |
| Nhiều request embedding đồng thời | Executor có giới hạn, rate limit và backpressure | Kiểm soát tải lên provider và database |

Không có một cấu hình duy nhất phù hợp mọi hệ thống. Hãy bắt đầu bằng batch vừa phải và concurrency thấp, đo thời gian phản hồi, tỷ lệ lỗi và giới hạn provider rồi mới tăng dần.

## 8. Giới hạn concurrency, backpressure và rate limit

Thread pool hữu hạn là lớp bảo vệ đầu tiên. Nếu số tác vụ đang chạy và số tác vụ chờ vượt khả năng xử lý, ứng dụng cần có hành vi rõ ràng: từ chối, trì hoãn, hoặc ghi nhận vào hàng đợi bền vững. Hàng đợi vô hạn chỉ chuyển quá tải thành tăng bộ nhớ và thời gian chờ.

- **Giới hạn worker:** đặt số luồng tối đa dựa trên quota của provider và khả năng kết nối database. Nhiều worker hơn không luôn làm tăng throughput; có thể gây rate limit hoặc tranh chấp tài nguyên.
- **Giới hạn hàng đợi:** chọn dung lượng đủ hấp thụ dao động ngắn. Khi đầy, từ chối hoặc tạo backpressure để caller biết hệ thống đang quá tải.
- **Giới hạn tốc độ:** nếu provider quy định số request hoặc token mỗi phút, dùng rate limiter hoặc cơ chế điều tiết tương ứng. Giới hạn concurrency và giới hạn tốc độ là hai cơ chế khác nhau.
- **Batch vừa phải:** tăng batch có thể giảm overhead nhưng cũng làm tăng thời gian xử lý, bộ nhớ và mức độ ảnh hưởng khi một batch thất bại.
- **Timeout:** cấu hình timeout kết nối và phản hồi của HTTP client theo provider adapter. Không để worker chờ vô hạn khi dịch vụ bên ngoài không phản hồi.
- **Retry có kiểm soát:** chỉ retry lỗi tạm thời như timeout, giới hạn tốc độ hoặc lỗi dịch vụ phù hợp; dùng exponential backoff và jitter. Không retry vô hạn lỗi xác thực, input không hợp lệ hoặc lỗi cấu hình.

Nếu một tác vụ nền có giá trị nghiệp vụ và không được mất khi ứng dụng restart, không nên chỉ dựa vào `@Async` và hàng đợi trong bộ nhớ. Hãy lưu job trong database hoặc dùng message broker, có trạng thái, số lần thử, thời điểm thử lại và dead-letter handling. Executor trong ứng dụng phù hợp với công việc ngắn và có thể khôi phục; queue bền vững phù hợp với ingestion quan trọng hoặc kéo dài.

## 9. Quản lý lỗi và tính nhất quán dữ liệu

Lời gọi đồng bộ thường truyền exception về caller khi provider không thể tạo embedding. Trong tác vụ bất đồng bộ, lỗi có thể được giữ trong `CompletableFuture` và chỉ xuất hiện khi caller kiểm tra hoặc kết hợp future. Do đó, cần có nơi xử lý lỗi rõ ràng cho cả hai kiểu.

Với pipeline nạp dữ liệu, nên ghi nhận `sourceId`, batch ID, số lượng chunk, trạng thái và thông tin lỗi có thể dùng để chẩn đoán. Khi một batch thất bại, xác định liệu có thể thử lại toàn bộ batch hay cần chia nhỏ để tìm input lỗi. Tránh log API key, nội dung nhạy cảm hoặc toàn bộ dữ liệu người dùng.

Không nên mở một transaction database dài trước khi gọi embedding provider từ xa. Thời gian chờ mạng có thể kéo dài và giữ connection/lock không cần thiết. Nếu tự điều khiển các bước, có thể tạo embedding trước rồi mở transaction ngắn để lưu vector và metadata. Khi dùng `VectorStore.add`, transaction nội bộ và cách adapter kết hợp embedding với ghi dữ liệu phụ thuộc implementation; hãy kiểm tra hành vi của adapter và không giả định có một transaction phân tán bao trùm cả provider lẫn database.

Để tránh lưu trùng khi retry, nên có định danh ổn định cho tài liệu và chunk, cùng chiến lược upsert hoặc xóa phiên bản cũ phù hợp với vector store. Nếu xử lý song song, thứ tự hoàn thành có thể khác thứ tự đầu vào; dùng ID để liên kết kết quả thay vì dựa vào thứ tự hoàn thành của thread.

## 10. Theo dõi hiệu năng và chọn cấu hình

Đo riêng thời gian của các giai đoạn để biết nút thắt nằm ở provider, executor hay database. Các chỉ số hữu ích gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| Embedding latency | Thời gian từ lúc gửi yêu cầu đến khi nhận vector |
| Queue wait time | Thời gian tác vụ chờ được worker xử lý |
| Active workers | Số worker đang thực thi lời gọi embedding hoặc vector store |
| Queue depth | Số tác vụ đang chờ trong executor |
| Batch size và token count | Khối lượng dữ liệu xử lý trong mỗi đợt |
| Provider error / 429 rate | Tần suất lỗi và bị giới hạn tốc độ |
| Vector store latency | Thời gian ghi hoặc truy vấn PGvector |
| Cost per document / query | Chi phí embedding theo đơn vị nghiệp vụ |

Một cách tinh chỉnh an toàn là chạy thử với batch nhỏ và ít worker, ghi nhận latency p50/p95, throughput, tỷ lệ lỗi và queue depth. Sau đó tăng một tham số mỗi lần. Nếu tăng worker làm queue wait giảm nhưng lỗi 429 tăng, cần giảm concurrency hoặc thêm rate limiter. Nếu embedding nhanh nhưng lưu PGvector chậm, kiểm tra index, batch ghi và connection pool thay vì tăng worker gọi model.

Không nên log toàn bộ vector trong production. Vector thường lớn, khó đọc và ít hữu ích hơn metadata vận hành; hãy log mã nguồn, batch ID, số chiều, model, thời gian, số lượng input và trạng thái xử lý.

## 11. Lỗi thường gặp khi bố trí luồng thực thi

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Request HTTP phản hồi chậm | Luồng request đang chờ embedding và database | Đo riêng từng bước; dùng batch hoặc chuyển ingestion dài sang background job |
| WebFlux bị giảm throughput | Lời gọi `EmbeddingModel`/JDBC chạy trên event-loop | Offload toàn bộ đoạn blocking sang scheduler có giới hạn hoặc dùng adapter non-blocking thực sự |
| Nhiều lỗi 429 | Concurrency hoặc tốc độ gửi vượt quota provider | Giảm worker, giới hạn tốc độ, batch hợp lý và retry có backoff |
| Bộ nhớ tăng liên tục | Hàng đợi quá lớn hoặc nạp quá nhiều tài liệu cùng lúc | Giới hạn queue, batch size và số job đồng thời |
| Embedding bị tạo hai lần | Gọi `embed` thủ công rồi gọi `VectorStore.add` cho cùng nội dung | Để vector store tạo embedding hoặc dùng vector tự tạo cho một quy trình lưu tùy chỉnh |
| Kết quả batch gắn sai tài liệu | Ghép kết quả dựa trên thứ tự hoàn thành của các task song song | Giữ ID ổn định và liên kết từng vector với input tương ứng |
| Job mất khi ứng dụng restart | Chỉ dùng executor trong bộ nhớ cho công việc quan trọng | Lưu job bền vững hoặc dùng message broker và cơ chế khôi phục |

## 12. Ghi nhớ

- API `EmbeddingModel` thông thường là đồng bộ; luồng gọi chờ kết quả từ provider.
- `VectorStore.add` và `similaritySearch` thường gọi embedding model bên trong, nên cũng có điểm chờ đồng bộ.
- Batch giúp giảm overhead; chunking quyết định đơn vị nội dung được embedding, còn batching quyết định số input gửi trong một đợt.
- Executor hữu hạn và rate limiter giúp kiểm soát concurrency, queue và quota của provider.
- Trong WebFlux, phải chuyển lời gọi đồng bộ và JDBC ra khỏi event-loop.
- Tác vụ nền quan trọng cần trạng thái và hàng đợi bền vững; `@Async` đơn thuần không bảo đảm job được giữ qua lần restart.

Khi bố trí đúng luồng thực thi, ứng dụng có thể tận dụng API đơn giản của `EmbeddingModel` mà vẫn kiểm soát được độ trễ, tải đồng thời, chi phí và độ tin cậy của pipeline embeddings trong Spring AI.
