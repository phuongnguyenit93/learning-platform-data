# Theo dõi ChatClient, advisor, EmbeddingModel, ChatModel và VectorStore

## Vì sao cần quan sát từng thành phần của pipeline RAG?

Một request Retrieval-Augmented Generation (RAG) đi qua nhiều thành phần: ứng dụng gọi ChatClient, advisor điều phối retrieval và bổ sung context, EmbeddingModel biến query thành vector, VectorStore tìm Document, rồi ChatModel sinh câu trả lời. Một response chậm hoặc sai có thể bắt nguồn từ bất kỳ bước nào. Nếu chỉ đo tổng thời gian HTTP, nhóm vận hành biết request chậm nhưng không biết chậm ở retrieval, embedding, reranking hay model generation.

Quan sát pipeline (observability) kết hợp ba loại tín hiệu:

- **Metrics:** số liệu tổng hợp theo thời gian như số request, độ trễ, tỷ lệ lỗi, số token và số Document được truy xuất.
- **Distributed traces:** dấu vết của một request qua nhiều service và component, cho biết thứ tự, thời gian và quan hệ cha-con giữa các bước.
- **Logs có cấu trúc:** sự kiện chi tiết giúp giải thích một tình huống cụ thể, có liên kết với trace ID khi cần điều tra.

Spring AI tích hợp với Micrometer Observation để tạo instrumentation cho các hoạt động AI. Spring Boot Actuator, Micrometer và hệ thống tracing/exporter giúp thu thập, xuất và hiển thị các tín hiệu đó. Ứng dụng vẫn cần bổ sung observation cho các bước nghiệp vụ riêng như query routing, advisor tùy chỉnh, query rewrite, merge, reranking và tạo citation nếu instrumentation mặc định chưa tách chúng thành span độc lập.

Trong module **SPRING_AI_RAG**, mục tiêu là theo dõi được toàn bộ đường đi từ ChatClient đến advisor, EmbeddingModel, ChatModel và VectorStore, để trả lời: request đi qua bước nào, mỗi bước mất bao lâu, lỗi ở đâu, dùng bao nhiêu tài nguyên và dữ liệu nhạy cảm nào có nguy cơ xuất hiện trong telemetry.

## Phân biệt metrics, traces và logs

Ba tín hiệu phục vụ những câu hỏi vận hành khác nhau.

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Metrics | Hệ thống đang hoạt động ra sao trên nhiều request? | p95 ChatModel latency, retrieval error rate, token usage |
| Traces | Một request cụ thể đã đi qua đâu và mất bao lâu? | HTTP → RAG pipeline → VectorStore → ChatModel |
| Logs | Sự kiện hoặc lỗi cụ thể xảy ra với dữ liệu chẩn đoán nào? | Provider timeout, cache miss, invalid citation reference |

Metrics phù hợp để tạo dashboard, alert và nhận biết xu hướng. Traces giúp tìm request gây ra một đỉnh latency hoặc một lỗi hiếm. Logs cung cấp ngữ cảnh để điều tra nhưng không nên trở thành nơi lưu toàn bộ prompt và tài liệu.

Một trace có thể chứa nhiều span. Span cha đại diện cho thao tác RAG tổng thể; span con có thể đại diện cho retrieval, embedding, vector search, reranking và model call. Trace ID liên kết các log và span của cùng một request. Không dùng trace ID làm metric label vì mỗi request tạo một giá trị mới, khiến cardinality tăng không giới hạn.

## Micrometer Observation trong Spring AI

Micrometer Observation cung cấp API thống nhất để ghi nhận một thao tác. Một Observation có thể được kết nối với handler tạo metrics, tracing hoặc cả hai. Spring AI dùng cơ chế này để instrument các abstraction như ChatClient, ChatModel, EmbeddingModel và VectorStore tùy theo integration và phiên bản.

Các điểm quan sát thường gặp:

| Thành phần | Hoạt động cần theo dõi | Thông tin hữu ích |
|---|---|---|
| ChatClient | Một lần gọi prompt hoặc operation | Thời gian tổng, lỗi, advisor chain và model call liên quan |
| Advisor | Retrieval, memory, query transform hoặc context augmentation | Loại advisor, thời gian xử lý, số Document |
| EmbeddingModel | Tạo embedding cho query hoặc nội dung ingest | Số input, thời gian, lỗi và usage nếu provider cung cấp |
| ChatModel | Sinh câu trả lời | Provider/model, thời gian, lỗi, token usage và finish reason |
| VectorStore | Add, search hoặc delete Document | Loại operation, thời gian, số kết quả và lỗi backend |

Tên observation, tag và mức instrumentation cụ thể có thể thay đổi theo phiên bản Spring AI hoặc provider adapter. Khi nâng cấp, kiểm tra danh sách observation thực tế được phát ra trong phiên bản đang dùng và tránh giả định mọi advisor đều tự tạo span riêng.

ChatClient thường biểu diễn thao tác ở tầng ứng dụng; ChatModel biểu diễn lần gọi model phía dưới. Hai observation có thể cùng xuất hiện trong một trace. Không cộng thời gian của span cha và span con như hai khoảng thời gian độc lập vì chúng có thể chồng lấp.

## Bật Actuator và Micrometer

Với ứng dụng Spring Boot, thêm Actuator và registry phù hợp để xuất metrics. Ví dụ Maven dùng dependency management của Spring Boot để quản lý phiên bản:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>

    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
~~~

Dependency tracing bridge và exporter tùy thuộc backend quan sát đã chọn. Nếu chỉ cần metrics, registry Prometheus có thể đủ; nếu cần distributed tracing, cấu hình thêm bridge và exporter tương thích với Spring Boot version. Không khai báo phiên bản tùy ý khi dự án đã dùng Spring Boot BOM.

Cấu hình Actuator và sampling có thể bắt đầu như sau:

~~~properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.tracing.sampling.probability=0.1
management.metrics.distribution.percentiles-histogram.http.server.requests=true
~~~

Chỉ expose endpoint cần thiết. Trong production, bảo vệ endpoint metrics bằng network policy, authentication hoặc cấu hình management port riêng. Sampling probability 0.1 chỉ là ví dụ; chọn tỷ lệ theo lưu lượng, yêu cầu điều tra và chi phí. Có thể dùng tail sampling ở collector nếu cần ưu tiên giữ trace lỗi hoặc trace chậm.

Spring Boot auto-configuration thường cung cấp ObservationRegistry và kết nối các handler khi dependency tương thích có mặt. Với cấu hình thủ công, bảo đảm các component nhận cùng ObservationRegistry mà ứng dụng sử dụng. Nếu một integration tạo client riêng ngoài auto-configuration, kiểm tra xem nó có được nối vào registry hay không.

## Theo dõi ChatClient ở tầng ứng dụng

ChatClient là điểm vào thường thấy của luồng sinh câu trả lời. Quan sát ở tầng này cho biết một thao tác hỏi đáp kéo dài bao lâu và kết thúc với trạng thái nào. Observation ở tầng ChatModel cho biết phần thời gian dành riêng cho provider.

Ví dụ bọc operation của ứng dụng bằng Observation:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.chat.client.ChatClient;

public class ObservedAnswerService {

    private final ChatClient chatClient;
    private final ObservationRegistry observationRegistry;

    public ObservedAnswerService(
            ChatClient chatClient,
            ObservationRegistry observationRegistry) {
        this.chatClient = chatClient;
        this.observationRegistry = observationRegistry;
    }

    public String answer(String question) {
        return Observation.createNotStarted(
                        "rag.answer",
                        observationRegistry)
                .lowCardinalityKeyValue("rag.operation", "answer")
                .observe(() -> chatClient.prompt()
                        .user(question)
                        .call()
                        .content());
    }
}
~~~

Tên observation rag.answer là tên do ứng dụng định nghĩa. Nó tạo span/metric ở tầng use case; ChatClient và ChatModel có thể tạo các observation con nếu instrumentation tương ứng đã được bật. Không thêm câu hỏi nguyên văn làm tag.

Nếu ChatClient được gọi nhiều lần trong một request, có thể thêm một operation tag có tập giá trị hữu hạn như answer, rewrite hoặc summarize. Không dùng prompt template chứa dữ liệu người dùng làm tag. Nếu muốn phân biệt model profile, dùng ID đã cấu hình trong allowlist, không dùng giá trị tùy ý từ client.

## Theo dõi advisor và các bước RAG ở giữa

Advisor có thể thực hiện nhiều công việc: lấy lịch sử hội thoại, viết lại query, gọi retriever, ghép Document, rerank và bổ sung context. Một observation tổng của ChatClient không đủ để biết advisor nào gây chậm.

Có thể instrument các boundary mà ứng dụng kiểm soát. Ví dụ, bọc retrieval service:

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class ObservedPolicyRetriever {

    private final VectorStore vectorStore;
    private final ObservationRegistry registry;

    public ObservedPolicyRetriever(
            VectorStore vectorStore,
            ObservationRegistry registry) {
        this.vectorStore = vectorStore;
        this.registry = registry;
    }

    public List<Document> search(String query, int topK) {
        return Observation.createNotStarted("rag.retrieval", registry)
                .lowCardinalityKeyValue("rag.source", "policy")
                .lowCardinalityKeyValue("rag.search.mode", "vector")
                .observe(() -> vectorStore.similaritySearch(
                        SearchRequest.builder()
                                .query(query)
                                .topK(topK)
                                .build()));
    }
}
~~~

Ví dụ dùng một VectorStore trực tiếp để minh họa boundary retrieval. Trong ứng dụng dùng RetrievalAugmentationAdvisor hoặc QuestionAnswerAdvisor, đặt observation ở custom DocumentRetriever, QueryTransformer, QueryExpander hoặc DocumentPostProcessor tương ứng. Nếu component là implementation của Spring AI, không cần viết lại nó chỉ để đo; có thể dùng decorator hoặc adapter bao quanh interface.

Một pattern chung cho post-processor:

~~~java
public List<Document> process(Query query, List<Document> documents) {
    return Observation.createNotStarted("rag.rerank", registry)
            .lowCardinalityKeyValue("rag.stage", "post-retrieval")
            .observe(() -> delegate.process(query, documents));
}
~~~

Đây là đoạn minh họa phần thân decorator; delegate và registry được inject theo cấu trúc ứng dụng. Tách riêng retrieval và rerank giúp dashboard nhận ra trường hợp vector search nhanh nhưng reranker chậm, hoặc ngược lại.

Với advisor tùy chỉnh, nên tạo observation quanh đúng công việc của advisor và giữ trace cha-con trong cùng request context. Không tạo một span mới cho mỗi thao tác nhỏ không có giá trị chẩn đoán; quá nhiều span làm trace khó đọc và tăng chi phí lưu trữ.

## Theo dõi EmbeddingModel

EmbeddingModel được dùng trong ingest để chuyển nội dung thành vector và trong truy vấn để chuyển câu hỏi thành vector nếu ứng dụng dùng vector search. Cần phân biệt hai workload:

- **Embedding lúc ingest:** thường xử lý batch tài liệu lớn, có thể chạy bất đồng bộ; lỗi ảnh hưởng đến khả năng cập nhật index.
- **Embedding lúc query:** nằm trên đường đi của request người dùng, ảnh hưởng trực tiếp đến latency truy xuất.

Một observation có thể bao phủ lời gọi embedding:

~~~java
import java.util.List;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

import org.springframework.ai.embedding.EmbeddingModel;

public class ObservedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final ObservationRegistry registry;

    public ObservedEmbeddingService(
            EmbeddingModel embeddingModel,
            ObservationRegistry registry) {
        this.embeddingModel = embeddingModel;
        this.registry = registry;
    }

    public List<float[]> embed(List<String> texts) {
        return Observation.createNotStarted("rag.embedding", registry)
                .lowCardinalityKeyValue("rag.embedding.operation", "embed")
                .observe(() -> embeddingModel.embed(texts));
    }
}
~~~

Tên rag.embedding là custom observation. Nếu VectorStore tự gọi EmbeddingModel bên trong similaritySearch hoặc add, instrumentation của adapter có thể đã bao phủ embedding; không bọc thêm một lời gọi embedding không tồn tại trong code ứng dụng. Xác minh trace thực tế để tránh đo trùng hoặc hiểu sai đường đi.

Các metric hữu ích gồm số input, batch size, latency, lỗi, retry, quota và token/character usage nếu provider cung cấp. Với ingest, theo dõi thêm số Document chờ embedding, số batch hoàn tất và thời gian cập nhật index. Với query path, theo dõi riêng p95 embedding latency để nhận biết provider embedding làm chậm retrieval.

Không ghi text được embedding vào metric tag hoặc log mặc định. Text tài liệu có thể chứa bí mật, dữ liệu cá nhân hoặc nội dung thuộc tenant.

## Theo dõi ChatModel

ChatModel thường là bước tốn chi phí và có độ trễ đáng kể trong RAG. Observation cần giúp phân biệt thời gian chờ provider, lỗi rate limit, timeout, lỗi cấu hình và lỗi parse response.

Các trường có giá trị chẩn đoán:

- Provider và model profile đã được cấu hình.
- Operation type, chẳng hạn answer hoặc rewrite.
- Thời gian gọi, trạng thái thành công/thất bại và loại lỗi.
- Input/output token usage nếu response/provider cung cấp.
- Finish reason và trạng thái structured output.
- Số lần retry, timeout và fallback model nếu có.

Có thể lấy usage từ metadata của ChatResponse khi provider trả dữ liệu usage. Không phải mọi provider đều cung cấp đầy đủ token usage hoặc finish reason; khi thiếu, ghi trạng thái unavailable thay vì ước đoán chính xác. Ước lượng token bằng tokenizer chỉ nên được ghi rõ là estimate.

Không chỉ đo tổng thời gian ChatModel. Với streaming, theo dõi thời gian đến token đầu tiên (time to first token), thời gian stream hoàn tất và lỗi xảy ra giữa stream. Một request có thể bắt đầu stream nhanh nhưng kéo dài lâu mới hoàn tất.

## Theo dõi VectorStore

VectorStore có thể thực hiện add, similarity search và delete. Những thao tác này có ảnh hưởng khác nhau:

- **Add:** ingest và cập nhật index; theo dõi batch size, thời gian embedding/indexing, lỗi và số Document thành công.
- **Similarity search:** query path; theo dõi latency, topK, số kết quả, filter mode và no-result rate.
- **Delete:** vòng đời dữ liệu; theo dõi số Document bị xóa, lỗi và thời gian phản ánh thay đổi trong index.

Ví dụ bọc similarity search:

~~~java
public List<Document> search(String query, int topK) {
    return Observation.createNotStarted("rag.vectorstore.search", registry)
            .lowCardinalityKeyValue("vectorstore.operation", "search")
            .lowCardinalityKeyValue("vectorstore.backend", "primary")
            .observe(() -> vectorStore.similaritySearch(
                    SearchRequest.builder()
                            .query(query)
                            .topK(topK)
                            .build()));
}
~~~

Tên observation và tag trong ví dụ do ứng dụng đặt. Spring AI integration có thể đã phát observation cho VectorStore; custom wrapper chỉ nên dùng khi cần phân tách nghiệp vụ hoặc adapter chưa cung cấp đủ tín hiệu. Tránh đếm cùng một thao tác hai lần trong dashboard.

Ngoài latency, theo dõi kết quả rỗng, số Document trả về, lỗi filter, timeout và tình trạng backend. Không đưa raw query, Document ID hoặc filter chứa thông tin riêng tư vào metric label. Có thể ghi số lượng và loại filter thay vì giá trị filter.

## Thiết kế trace cho một request RAG

Một trace dễ đọc có thể có cấu trúc:

~~~text
HTTP POST /api/rag/answers
└── rag.answer
    ├── rag.query_transform
    ├── rag.retrieval
    │   ├── spring.ai.embedding
    │   └── spring.ai.vectorstore
    ├── rag.document_merge
    ├── rag.rerank
    ├── rag.context_format
    └── spring.ai.chat.client
        └── spring.ai.chat
~~~

Tên span Spring AI cụ thể phụ thuộc phiên bản và integration; các span rag.* là ví dụ custom của ứng dụng. Một số vector store adapter thực hiện embedding nội bộ, một số ứng dụng gọi embedding riêng. Trace phải phản ánh đường đi thật, không thêm span giả chỉ để khớp sơ đồ.

Với parallel retrieval, nhiều span con có thể chạy đồng thời. Tổng thời gian của span cha không bằng tổng thời gian cộng dồn của các span con. Khi phân tích latency, xem timeline và critical path để xác định nhánh nào quyết định thời điểm hoàn tất.

Trace nên giữ các thuộc tính có giá trị vận hành như operation, provider tier, source type, search mode và kết quả thành công/thất bại. Chỉ thêm model ID hoặc source ID khi tập giá trị được giới hạn và không chứa thông tin nhạy cảm.

## Metrics nên có cho dashboard RAG

Một dashboard vận hành nên chia theo component và theo toàn pipeline.

| Nhóm | Metric | Mục đích |
|---|---|---|
| ChatClient | Request count, duration, error rate | Sức khỏe thao tác hỏi đáp |
| Advisor | Duration theo loại advisor, số Document qua mỗi bước | Tìm bước trung gian gây chậm |
| EmbeddingModel | Batch size, duration, error, usage | Theo dõi embedding query và ingest |
| ChatModel | Duration, token usage, rate-limit/timeout | Theo dõi latency và chi phí sinh |
| VectorStore | Search/add/delete duration, result count, error | Sức khỏe index và truy xuất |
| RAG quality | No-result rate, citation validity, evidence status | Chất lượng bằng chứng |
| Resource | Cache hit, queue depth, concurrency | Áp lực hạ tầng |

Các phân vị p50, p95 và p99 hữu ích hơn chỉ có trung bình. Trung bình có thể che một nhóm request rất chậm. Với histogram, chọn bucket phù hợp với SLA và latency thực tế của từng component.

Một số metric nghiệp vụ nên được tạo ở tầng ứng dụng, ví dụ số Document sau rerank, số token context ước lượng, citation reference không hợp lệ hoặc trạng thái SUFFICIENT/PARTIAL/INSUFFICIENT. Không phải mọi chỉ số chất lượng đều có sẵn trong instrumentation mặc định của Spring AI.

## Cardinality và cách chọn tag

Metric label phải có tập giá trị hữu hạn. Nếu mỗi câu hỏi hoặc mỗi người dùng tạo một tag value mới, backend metrics có thể phát sinh hàng triệu time series.

**Tag thường phù hợp:**

- operation: answer, rewrite, embed, search.
- component: chat-client, chat-model, vector-store.
- provider hoặc model profile từ allowlist cấu hình.
- source type: policy, api-reference, operations.
- search mode: vector, keyword, hybrid.
- outcome: success, error, timeout.
- cache result: hit, miss.

**Không dùng làm metric tag:**

- Raw question, prompt hoặc completion.
- Tenant ID, user ID, email hoặc conversation ID.
- Document ID, chunk ID hoặc source URI riêng.
- Trace ID, request ID hoặc exception message.
- Filter metadata có chứa giá trị nghiệp vụ.

Trace có thể chứa một số thuộc tính có cardinality cao hơn metrics, nhưng vẫn phải tuân thủ chính sách dữ liệu và sampling. Không mặc định trace là nơi an toàn để lưu raw prompt hoặc Document text.

## Bảo vệ prompt, context và dữ liệu nhạy cảm

Observability có thể vô tình tạo thêm một bản sao của dữ liệu RAG trong hệ thống telemetry. Prompt có thể chứa tài liệu nội bộ, thông tin cá nhân, secret hoặc nội dung do người dùng cung cấp. Khi bật capture input/output để debug, dữ liệu có thể được xuất đến collector hoặc SaaS bên ngoài.

Các nguyên tắc:

- Giữ tắt việc capture prompt, completion, embedding input hoặc vector query nếu không có nhu cầu được phê duyệt.
- Kiểm tra cấu hình include-input/include-output của phiên bản Spring AI đang dùng trước khi bật.
- Ưu tiên log metadata an toàn, số lượng, độ dài và trạng thái thay cho nội dung.
- Redact secret, token, email, số định danh và dữ liệu cá nhân trước khi ghi log.
- Giới hạn quyền truy cập dashboard, trace backend và log store.
- Đặt retention và deletion policy cho telemetry.
- Mã hóa đường truyền đến collector và giới hạn service account.
- Không gửi trace chứa dữ liệu nhạy cảm đến nhà cung cấp chưa được phê duyệt.

Một số phiên bản Spring AI có các thuộc tính cấu hình để kiểm soát việc đưa prompt/completion, embedding input hoặc query/response của VectorStore vào observation. Tên property và mặc định có thể thay đổi theo module và version; xác minh tài liệu của dependency đang triển khai. Không bật capture chỉ để làm dashboard chi tiết hơn.

Nếu cần điều tra một request cụ thể, dùng request ID hoặc trace ID đã được cấp, rồi truy xuất log có quyền kiểm soát. Không dùng raw query làm nhãn metrics hoặc lưu toàn bộ context trong mọi trace.

## Logs có cấu trúc và liên kết trace

Log nên mô tả sự kiện với các trường ổn định:

~~~json
{
  "event": "rag_retrieval_completed",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "operation": "search",
  "sourceType": "policy",
  "searchMode": "hybrid",
  "candidateCount": 18,
  "selectedCount": 5,
  "durationMs": 84,
  "outcome": "success"
}
~~~

Đây là ví dụ minh họa; trace ID phải được lấy từ tracing context hiện hành. Không tự sinh một ID rồi gọi nó là trace ID nếu nó không liên kết với trace backend.

Không ghi raw query, nội dung Document hoặc tenant ID vào log trên. Nếu cần đối chiếu request, dùng ID nội bộ có kiểm soát và lưu mapping ở hệ thống được bảo vệ. Exception message từ provider cũng có thể chứa endpoint, request fragment hoặc dữ liệu nhạy cảm; cần lọc trước khi log.

## Alert dựa trên hành vi pipeline

Alert nên phản ánh ảnh hưởng tới người dùng và khả năng vận hành, không chỉ một metric tăng đơn lẻ.

Ví dụ tín hiệu cần cảnh báo:

- ChatModel error rate hoặc timeout tăng vượt ngưỡng trong một cửa sổ thời gian.
- p95/p99 answer latency vượt SLA.
- VectorStore search failure hoặc no-result rate tăng bất thường.
- Embedding backlog tăng liên tục hoặc ingest batch thất bại.
- Token usage hoặc chi phí theo request tăng vượt baseline.
- Tỷ lệ citation invalid hoặc evidence insufficient thay đổi bất thường.
- Cache hit rate giảm mạnh sau một lần deploy hoặc policy change.

Nên kết hợp điều kiện theo thời gian và số mẫu tối thiểu để tránh alert do vài request lẻ. Một no-result rate tăng có thể là thay đổi corpus hoặc traffic, không nhất thiết là sự cố backend; đối chiếu trace và deployment event trước khi kết luận.

Alert cho dữ liệu rò rỉ hoặc authorization failure cần ưu tiên cao, nhưng metric chỉ là tín hiệu phát hiện. Khi có dấu hiệu Document ngoài scope, giữ trace/log có kiểm soát để điều tra và áp dụng quy trình incident response của hệ thống.

## Kiểm thử instrumentation

Instrumentation cũng cần được kiểm tra. Một service có thể trả kết quả đúng nhưng không phát observation do dùng registry khác hoặc wrapper không được gọi.

Có thể kiểm tra theo các lớp:

1. Unit test cho custom observation wrapper: operation được gọi, kết quả trả về không đổi và exception được ghi nhận.
2. Integration test với ObservationRegistry/MeterRegistry test: xác minh observation được phát và duration/counter xuất hiện.
3. Kiểm tra endpoint Actuator metrics trong môi trường test.
4. Kiểm tra trace được export đến collector ở môi trường staging.
5. Kiểm tra tag không chứa query, tenant ID, document ID hoặc nội dung prompt.
6. Kiểm tra lỗi vẫn kết thúc span và không làm mất exception gốc.
7. Kiểm tra parallel retrieval tạo span con trong cùng trace.

Không assert cứng tên metric nội bộ của mọi provider nếu version có thể thay đổi. Với custom metric do ứng dụng sở hữu, có thể định nghĩa tên và tag ổn định rồi kiểm thử trực tiếp. Với built-in observation, dùng contract/version của dependency và kiểm tra tín hiệu được phát trong runtime.

## Ví dụ thêm metric nghiệp vụ

Micrometer MeterRegistry có thể tạo counter cho số kết quả retrieval hoặc số lần citation validation thất bại. Ví dụ:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public class RagRetrievalMetrics {

    private final Counter retrievalEmpty;
    private final Counter citationRejected;

    public RagRetrievalMetrics(MeterRegistry registry) {
        this.retrievalEmpty = Counter.builder("rag.retrieval.empty")
                .description("Successful retrievals with no documents")
                .register(registry);

        this.citationRejected = Counter.builder("rag.citation.rejected")
                .description("Responses rejected by citation validation")
                .register(registry);
    }

    public void recordEmptyRetrieval() {
        retrievalEmpty.increment();
    }

    public void recordRejectedCitation() {
        citationRejected.increment();
    }
}
~~~

Ví dụ dùng metric không có tag động. Nếu cần phân nhóm, chỉ thêm tag với tập giá trị nhỏ và được kiểm soát, chẳng hạn source type hoặc operation. Counter không thay thế trace; nó cho biết tần suất sự kiện trên toàn hệ thống, còn trace giúp điều tra từng lần.

Với latency, dùng Timer hoặc Observation thay vì tự cộng thời gian bằng log. Timer hỗ trợ histogram/percentile khi được cấu hình phù hợp. Tránh tạo một metric name riêng cho mỗi model ID hoặc tenant; dùng một metric chung cùng tag có cardinality được giới hạn.

## Phân tích một tình huống chậm

Giả sử p95 của endpoint RAG tăng từ 1,8 giây lên 4,5 giây. Quy trình điều tra:

1. Dashboard xác nhận mức tăng theo thời gian và xem có ảnh hưởng đến mọi request hay chỉ một source/model profile.
2. Chọn trace chậm trong khoảng thời gian đó.
3. Xem span cha rag.answer và các span con để xác định critical path.
4. Nếu vectorstore.search tăng, kiểm tra backend, filter, index và query mode.
5. Nếu rerank tăng, xem candidate count, concurrency và provider latency.
6. Nếu chat model tăng, kiểm tra provider status, token input/output, rate limit và retry.
7. Đối chiếu deployment, prompt version, corpus update và thay đổi cấu hình.
8. Sau khi xử lý, xác nhận p95 trở về mức mục tiêu và error rate không tăng.

Không kết luận ChatModel chậm chỉ vì span ChatModel có thời gian dài nhất nếu trace cho thấy nhiều lần retry hoặc chờ queue trước đó. Phân tích timeline, span event và số lần gọi để tìm nguyên nhân thực tế.

## Những lỗi thường gặp

**Chỉ đo thời gian HTTP tổng.** Không biết bước nào gây chậm. Tạo observation ở các boundary retrieval, embedding, rerank và generation.

**Cho rằng mọi advisor tự có span riêng.** Instrumentation phụ thuộc component và version. Bọc các advisor/custom stage cần theo dõi bằng Observation.

**Đếm trùng cùng một operation.** Wrapper và built-in observation cùng ghi một metric có thể làm số liệu sai. Xem trace thực tế và phân biệt metric tầng ứng dụng với tầng model.

**Đưa raw prompt hoặc query vào metric tag.** Cardinality tăng và có thể lộ dữ liệu. Dùng tag hữu hạn, không nhạy cảm.

**Cộng thời gian span cha và span con.** Các khoảng thời gian lồng nhau bị tính hai lần. Phân tích timeline và critical path.

**Bật capture nội dung để debug mặc định.** Prompt và Document có thể chứa dữ liệu nhạy cảm. Giữ capture tắt, chỉ bật theo quy trình được phê duyệt và có redaction.

**Chỉ theo dõi ChatModel.** Lỗi có thể nằm ở embedding, VectorStore, advisor hoặc cache. Theo dõi các thành phần trên toàn pipeline.

**Không kiểm tra instrumentation sau nâng cấp.** Observation name hoặc tag có thể thay đổi theo version. Chạy smoke test telemetry sau khi cập nhật dependency.

**Dùng trace như log lưu trữ vô hạn.** Trace có chi phí và có thể chứa dữ liệu nhạy cảm. Sampling, retention và access control phải được cấu hình.

## Ghi nhớ

Spring AI sử dụng Micrometer Observation để hỗ trợ quan sát ChatClient, ChatModel, EmbeddingModel và VectorStore; advisor hoặc stage nghiệp vụ tùy chỉnh cần được instrument tại boundary phù hợp nếu chưa có span riêng. Metrics cho biết xu hướng và tỷ lệ lỗi, traces cho thấy đường đi cùng critical path của một request, còn logs có cấu trúc hỗ trợ điều tra. Hãy theo dõi latency, error, token usage, số Document và kết quả retrieval; giới hạn tag ở tập giá trị nhỏ; giữ prompt, completion và dữ liệu nguồn khỏi telemetry mặc định; đồng thời kiểm tra instrumentation sau mỗi thay đổi version. Khi các tín hiệu được liên kết đúng, nhóm vận hành có thể xác định thành phần gây chậm hoặc lỗi và tối ưu pipeline RAG dựa trên dữ liệu thực tế.

## Tài liệu tham khảo

- [Spring AI Reference – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI Reference – Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Spring Boot Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html)
