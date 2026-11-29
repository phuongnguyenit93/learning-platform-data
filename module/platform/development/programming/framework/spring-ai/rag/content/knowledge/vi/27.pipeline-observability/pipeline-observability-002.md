# Liên kết trace giữa câu hỏi, bước truy xuất và phản hồi cuối

Một request RAG đi qua nhiều thành phần: API nhận câu hỏi, chuẩn hóa query, kiểm tra quyền, retriever gọi vector store, reranker sắp xếp kết quả, prompt composer ghép context, chat model sinh câu trả lời và các bước kiểm chứng kiểm tra citation. Khi chỉ có log rời rạc của từng thành phần, nhóm vận hành khó xác định câu trả lời cuối được tạo từ lần truy xuất nào, tài liệu nào đã được chọn hoặc độ trễ phát sinh ở bước nào.

Distributed tracing giải quyết vấn đề này bằng cách liên kết các hoạt động thuộc cùng một request trong một trace. Mỗi hoạt động quan trọng được biểu diễn bằng một span có thời gian bắt đầu/kết thúc, quan hệ cha-con và các thuộc tính mô tả. Nhờ vậy, người vận hành có thể đi từ câu hỏi đến các nhánh retrieval, lần gọi model và phản hồi cuối trong cùng một hành trình.

Trong module **SPRING_AI_RAG**, trace cần cho thấy mối quan hệ giữa câu hỏi, bước truy xuất, context thực tế đã đưa vào model và phản hồi được trả về. Bài học này trình bày cách tổ chức trace cho pipeline RAG, dùng observability của Spring AI cùng Micrometer và OpenTelemetry, truyền context qua xử lý bất đồng bộ, bổ sung thuộc tính nghiệp vụ, bảo vệ dữ liệu nhạy cảm và điều tra sự cố từ một trace hoàn chỉnh.

## 1. Vì sao cần liên kết trace xuyên suốt RAG?

Một câu trả lời sai có thể bắt nguồn từ nhiều lớp:

- Query normalization làm mất một điều kiện trong câu hỏi.
- ACL filter loại nhầm tài liệu người dùng được phép xem.
- Vector store trả về candidate không phù hợp.
- Reranker đưa nguồn cũ lên trước nguồn hiện hành.
- Context selector bỏ mất đoạn chứa ngoại lệ.
- Prompt composer không truyền citation metadata.
- Chat model sinh nội dung không được context hỗ trợ.
- Citation validator hoặc evaluator gặp lỗi.
- Cache trả về câu trả lời cũ mà không chạy retrieval.

Nếu các log chỉ ghi “retrieval completed” và “model response generated”, nhóm vận hành không biết bước nào đã làm thay đổi bằng chứng. Một trace tốt cho phép mở một request và xem thứ tự hoạt động, thời gian từng bước, số lượng candidate, các ID nguồn được chọn, model/provider, token usage và trạng thái kiểm chứng.

Tracing cũng giúp trả lời câu hỏi hiệu năng. Tổng latency có thể cao vì vector database chậm, embedding query chậm, reranking tốn thời gian, model phản hồi chậm hoặc nhiều nhánh retrieval chạy tuần tự ngoài ý muốn. Trace hiển thị khoảng thời gian và quan hệ phụ thuộc của từng span.

## 2. Phân biệt trace, span, log và metric

Bốn khái niệm thường được dùng cùng nhau nhưng có vai trò khác nhau:

| Thành phần | Trả lời câu hỏi | Ví dụ trong RAG |
|---|---|---|
| Trace | Toàn bộ hành trình của một request | Một câu hỏi từ API tới phản hồi cuối |
| Span | Một hoạt động trong hành trình | Vector search, rerank, model call |
| Log | Sự kiện hoặc thông tin chi tiết tại một thời điểm | Retrieval trả về 8 candidate |
| Metric | Xu hướng tổng hợp qua nhiều request | p95 latency, token/request, tỷ lệ lỗi |

Một trace gồm nhiều span. Span có thể có quan hệ cha-con hoặc liên kết với một span khác khi công việc không nằm trong cùng cây gọi trực tiếp. Log có thể mang trace ID và span ID để mở đúng trace. Metric thường tổng hợp theo operation, provider, model hoặc trạng thái có cardinality thấp.

Không nên dùng trace thay cho metric. Trace rất hữu ích để điều tra một request cụ thể nhưng tốn tài nguyên hơn nếu giữ mọi request trong thời gian dài. Metric cho biết xu hướng tổng thể; trace giúp giải thích một điểm bất thường.

## 3. Trace ID và span ID

Mỗi trace có một trace ID để nhận diện toàn bộ hành trình. Mỗi span có một span ID riêng. Span con giữ cùng trace ID và tham chiếu parent span ID.

Ví dụ:

~~~text
trace_id = 4bf92f3577b34da6a3ce929d0e0e4736

span: api.request
  span_id = 00f067aa0ba902b7
  parent = none

span: rag.pipeline
  span_id = b7ad6b7169203331
  parent = 00f067aa0ba902b7

span: vector.search
  span_id = 3c1a8e9d71d0a002
  parent = b7ad6b7169203331

span: chat.model
  span_id = 1f6c7b4a8a20e100
  parent = b7ad6b7169203331
~~~

Các ID trên chỉ là ví dụ định dạng. Trong hệ thống thực tế, thư viện tracing tạo ID và quản lý quan hệ span. Ứng dụng không nên tự tạo UUID rồi gọi đó là trace ID nếu muốn tương thích với distributed tracing.

Trace ID dùng để liên kết hoạt động trong một request. Conversation ID dùng để nhóm nhiều lượt hội thoại. Request ID hoặc interaction ID có thể dùng cho nghiệp vụ hoặc support. Ba định danh này có vòng đời khác nhau và không nên thay thế cho nhau.

## 4. Thiết kế cây span cho một request RAG

Một trace nên phản ánh các ranh giới xử lý có ý nghĩa. Cây span tham khảo:

~~~text
HTTP POST /chat
└── rag.pipeline
    ├── request.normalize
    ├── conversation.load
    ├── security.authorize
    ├── query.rewrite
    ├── retrieval
    │   ├── vector.search
    │   ├── keyword.search
    │   └── result.merge
    ├── rerank
    ├── context.select
    ├── prompt.compose
    ├── chat.client
    │   ├── advisor.retrieval
    │   └── chat.model
    ├── answer.validate
    ├── citation.validate
    └── response.serialize
~~~

Không phải pipeline nào cũng có tất cả bước. Hãy tạo span cho những ranh giới có thể đo, lỗi hoặc cần điều tra. Không tạo span cho từng phép nối chuỗi hay từng dòng code nhỏ vì trace sẽ quá dày và khó đọc.

Nếu retrieval có ba nhánh chạy song song, mỗi nhánh nên là một span con của retrieval orchestration. Nếu reranker phụ thuộc kết quả merge, nó nên bắt đầu sau các nhánh search. Cây span giúp nhìn thấy cả thời gian chờ và mức song song.

## 5. Chọn ranh giới span theo trách nhiệm

Một span nên đại diện cho một operation có tên rõ và thời gian đo được. Ví dụ:

- retrieval: toàn bộ quá trình tìm candidate.
- vector search: một lần query vector store.
- rerank: sắp xếp candidate theo query.
- context selection: chọn evidence theo budget.
- prompt composition: tạo message cuối.
- chat model: gọi model và nhận response.
- answer validation: kiểm tra claim hoặc relevancy.
- citation validation: xác minh nguồn trích dẫn.

Tên span nên ổn định giữa các request. Không đưa query text, document ID hoặc user ID vào span name. Những giá trị biến thiên nên là attribute có kiểm soát hoặc lưu trong hệ thống chi tiết riêng.

Một operation có thể có span con do framework tự instrument. Ví dụ, ChatClient span có thể chứa advisor span và model span. Tránh tạo một custom span trùng tên và trùng phạm vi với span framework nếu không có mục đích bổ sung.

## 6. Liên kết câu hỏi với các nhánh retrieval

Một trace cần cho biết truy vấn nào được dùng để tìm tài liệu. Với query rewriting hoặc multi-query retrieval, một câu hỏi gốc có thể tạo ra nhiều truy vấn con.

Có thể ghi:

- Query operation type: original, rewritten hoặc expansion.
- Số lượng query con.
- Query version hoặc rewrite strategy.
- Query hash thay cho raw query nếu nội dung nhạy cảm.
- Top K, similarity threshold và filter category.
- Số candidate trả về.
- Provider hoặc vector store được gọi.
- Thời gian và trạng thái từng nhánh.

Ví dụ:

~~~text
rag.pipeline
└── retrieval
    ├── retrieval.query.original
    │   └── vector.search
    ├── retrieval.query.expansion.1
    │   └── vector.search
    ├── retrieval.query.expansion.2
    │   └── vector.search
    └── result.merge
~~~

Tên nhánh có thể dùng ordinal hoặc operation type ổn định. Không đưa nguyên văn truy vấn con vào tên span. Nếu cần xem query gốc trong quá trình điều tra, hãy dùng kho debug có kiểm soát quyền và retention thay vì ghi trực tiếp vào mọi trace.

## 7. Theo dõi candidate, rerank và context selection

Một lỗi RAG thường xảy ra giữa candidate set và context cuối. Trace cần ghi được các mốc số lượng:

| Giai đoạn | Thuộc tính gợi ý |
|---|---|
| Retrieval | candidate.count |
| ACL filtering | authorized.count, filtered.count |
| Deduplication | unique.count, duplicate.count |
| Reranking | reranked.count, reranker.model |
| Context selection | selected.count, selected.token_estimate |
| Evidence coverage | requirement.count, requirement.covered_count |
| Prompt composition | prompt.input_token_estimate |

Có thể ghi ID của các chunk được chọn dưới dạng high-cardinality attribute nếu backend tracing, retention và quyền truy cập cho phép. Với corpus lớn, nên lưu context manifest ở kho riêng và ghi manifest ID vào trace. Manifest chứa document ID/version, chunk ID, citation locator, thứ tự và lý do chọn; trace chỉ giữ tham chiếu.

Không nên ghi toàn bộ nội dung chunk vào span. Một trace chứa văn bản nguồn có thể trở thành bản sao dữ liệu nhạy cảm và làm tăng mạnh dung lượng telemetry.

## 8. Liên kết context thực tế với phản hồi cuối

Điểm quan trọng là trace phải cho biết response được tạo từ context nào. Chỉ ghi retrieval candidate IDs chưa đủ nếu sau đó reranker, selector hoặc prompt composer thay đổi tập dữ liệu.

Nên tạo một context manifest sau bước selection. Manifest có thể gồm:

- Request/trace reference.
- Query hoặc query hash.
- Document ID và source version.
- Chunk ID.
- Citation locator.
- Thứ tự đưa vào prompt.
- Token estimate.
- Selection reason.
- ACL/policy version.
- Hash của nội dung đã chọn nếu cần phát hiện thay đổi.

Sau khi generation hoàn tất, ghi manifest ID cùng response metadata: model, prompt version, finish reason, usage và số citation được tạo. Như vậy, điều tra viên có thể lần từ câu trả lời về đúng evidence set.

Nếu context được thay đổi giữa selection và generation, manifest phải phản ánh message thực tế gửi đi. Không tạo manifest từ candidate list trước rerank rồi coi đó là context cuối.

## 9. Trace xuyên qua các service

Một hệ thống RAG có thể gọi nhiều service: API gateway, application service, identity service, vector database, reranker, model gateway và observability collector.

Distributed tracing dùng propagation header, phổ biến là W3C Trace Context với traceparent và tracestate. Khi service A gọi service B, instrumentation truyền context để span phía B tiếp tục cùng trace.

~~~text
Client
  |
  | traceparent
  v
API Gateway
  |
  | propagated context
  v
RAG Application
  |
  +----> Vector DB
  |
  +----> Reranker Service
  |
  +----> Model Gateway
             |
             v
          LLM Provider
~~~

Mỗi service cần instrumentation và exporter tương thích. Nếu một downstream service không hỗ trợ propagation, trace sẽ bị đứt tại ranh giới đó. Có thể ghi một correlation key hoặc span link theo khả năng hệ thống, nhưng không nên giả vờ rằng các log rời rạc cùng request ID tự tạo thành distributed trace.

Không truyền thông tin bí mật qua baggage hoặc tracing header. Trace context là metadata phục vụ liên kết, không phải nơi chuyển token xác thực hoặc dữ liệu người dùng.

## 10. Correlation ID, request ID và conversation ID

Các ID thường dùng:

| Định danh | Phạm vi | Mục đích |
|---|---|---|
| trace ID | Một hành trình phân tán | Liên kết span qua service |
| span ID | Một operation | Xác định bước cụ thể |
| request ID | Một lần gọi API | Hỗ trợ support và log |
| conversation ID | Nhiều lượt hội thoại | Nhóm lịch sử hội thoại |
| user/tenant ID | Chủ thể và phạm vi dữ liệu | Authorization, partitioning |
| document/chunk ID | Nguồn evidence | Provenance và citation |

Không dùng conversation ID làm trace ID vì một conversation có thể kéo dài nhiều request. Không dùng user ID làm trace ID vì một người có thể tạo nhiều trace và ID có thể là dữ liệu định danh.

Có thể ghi request ID và conversation ID dưới dạng trace attribute với chính sách bảo vệ phù hợp. Với user/tenant ID, nên dùng định danh nội bộ đã pseudonymize hoặc hash theo chính sách; không đưa chúng vào metric label có cardinality cao.

## 11. Spring AI hỗ trợ observability ở đâu?

Spring AI xây dựng observability trên hệ sinh thái Spring và Micrometer. Các thành phần cốt lõi có instrumentation cho metrics và tracing, gồm:

- ChatClient và advisor.
- ChatModel.
- EmbeddingModel ở các implementation/provider được hỗ trợ.
- VectorStore.

Khi ChatClient gọi call hoặc stream, observation ở tầng ChatClient đo thời gian thực hiện và truyền tracing context. Advisor có observation riêng để đo thời gian thực thi trong chuỗi advisor. ChatModel có observation cho lời gọi model; VectorStore có observation cho các thao tác như query, add, upsert và delete.

Điều này giúp có sẵn trace cho nhiều phần của pipeline mà không phải tự tạo span cho từng operation framework. Tuy nhiên, nghiệp vụ RAG như query rewriting, evidence coverage, context manifest hoặc citation validation vẫn có thể cần custom observation.

Chi tiết instrumentation và thuộc tính có thể thay đổi theo phiên bản Spring AI, Spring Boot và provider. Hãy đối chiếu với reference tương ứng dependency đang dùng.

## 12. Bật Micrometer tracing trong Spring Boot

Trong ứng dụng Spring Boot, có thể dùng Actuator cùng tracing bridge và exporter OpenTelemetry. Dependency version nên được quản lý bởi Spring Boot dependency management hoặc BOM tương thích.

Ví dụ Maven dependency:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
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

Bridge chuyển abstraction tracing của Micrometer sang OpenTelemetry. Exporter gửi trace tới collector hoặc backend tương thích OTLP. Có thể dùng backend như Jaeger, Tempo hoặc nền tảng quan sát nội bộ.

Ví dụ cấu hình minh họa:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.10
  otlp:
    tracing:
      endpoint: http://otel-collector:4318/v1/traces
~~~

Endpoint và sampling probability cần được cấu hình theo môi trường. Trong production, không nên gửi trace tới endpoint thử nghiệm hoặc dùng sampling 100% cho mọi request có lưu lượng lớn nếu chưa đánh giá chi phí và dữ liệu.

## 13. Quan sát mặc định của ChatClient và ChatModel

Spring AI ghi nhận observation cho ChatClient khi gọi call hoặc stream. Observation này đo thời gian operation và truyền tracing context. Các thuộc tính có thể cho biết loại operation, provider framework, chế độ streaming và advisor được cấu hình.

ChatModel ghi nhận operation gọi model, thời gian thực thi và token usage khi provider cung cấp. Các thông tin hữu ích có thể gồm:

- Model được yêu cầu và model phản hồi.
- Provider/system.
- Operation name.
- Input/output token usage.
- Response finish reason nếu được hỗ trợ.
- Thời gian gọi model.
- Trạng thái lỗi.

Tên observation và key cụ thể phụ thuộc phiên bản. Hãy dùng tên trong Spring AI observability reference của phiên bản đang chạy thay vì hard-code một danh sách thuộc tính cũ.

Không bật ghi prompt hoặc completion chỉ để có trace phong phú hơn. Nội dung prompt và câu trả lời thường chứa dữ liệu người dùng, tài liệu nội bộ hoặc thông tin nhạy cảm.

## 14. Quan sát VectorStore và EmbeddingModel

Spring AI instrument các thao tác VectorStore thông qua Micrometer. Trace có thể cho thấy query, add, upsert hoặc delete, hệ quản trị vector, top K và các thông tin truy vấn được hỗ trợ.

Đối với retrieval, các thuộc tính hữu ích gồm:

- Operation type.
- Vector database/provider.
- Top K.
- Similarity threshold.
- Filter metadata ở dạng an toàn.
- Số document trả về nếu instrumentation/provider cung cấp.
- Duration và error.

EmbeddingModel observation giúp đo thời gian và token usage của thao tác embedding ở các provider được hỗ trợ. Khi một request RAG tạo embedding cho query, span này có thể nằm dưới trace của request nếu context propagation được duy trì.

Không phải mọi provider đều cung cấp cùng mức instrumentation. Nếu vector store hoặc embedding adapter tùy chỉnh không phát observation, có thể bọc lời gọi bằng custom Observation để đo thời gian và trạng thái.

## 15. Thuộc tính low-cardinality và high-cardinality

Micrometer phân biệt thuộc tính có cardinality thấp và cao:

- **Low-cardinality:** có số lượng giá trị hữu hạn, phù hợp cho metric và trace.
- **High-cardinality:** có thể có rất nhiều giá trị, thường chỉ nên gắn với trace.

Ví dụ:

| Thuộc tính | Phân loại thường phù hợp |
|---|---|
| operation = query | Low |
| provider = pgvector | Low |
| model family = embedding-vX | Low nếu tập giá trị giới hạn |
| outcome = success/error | Low |
| trace ID | High |
| request ID | High |
| document ID | High |
| conversation ID | High |
| raw query text | High và có thể nhạy cảm |
| chunk ID list | High và có thể lớn |

Không đưa trace ID, request ID, user ID hoặc raw query vào metric tag. Nếu mỗi request tạo một giá trị mới, số time series tăng nhanh và làm metrics backend quá tải.

Với high-cardinality attribute, chỉ ghi những gì thực sự giúp điều tra, giới hạn kích thước và áp dụng retention phù hợp. Nếu một danh sách chunk ID quá dài, lưu manifest ngoài trace rồi chỉ ghi manifest ID.

## 16. Tạo custom observation cho bước nghiệp vụ

Các observation có sẵn không nhất thiết biết ý nghĩa nghiệp vụ của query rewrite, evidence selection hoặc citation validation. Có thể dùng Micrometer Observation để bao quanh các bước này.

Ví dụ:

~~~java
import java.util.function.Supplier;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public class RagPipelineTracer {

    private final ObservationRegistry observationRegistry;

    public RagPipelineTracer(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public <T> T observeRetrieval(
            String tenantScope,
            String strategy,
            Supplier<T> operation) {

        return Observation.createNotStarted(
                "rag.retrieval",
                observationRegistry)
            .lowCardinalityKeyValue("rag.strategy", strategy)
            .highCardinalityKeyValue("rag.tenant.scope", tenantScope)
            .observe(operation);
    }
}
~~~

Đây là ví dụ minh họa sử dụng API Micrometer Observation; kiểu dữ liệu, tên operation và thuộc tính là do ứng dụng chọn. Với tenant scope có số lượng lớn, nên cân nhắc pseudonymize hoặc bỏ khỏi trace nếu không cần thiết. Không dùng tenant ID tùy ý làm low-cardinality tag.

Có thể tạo observation riêng cho:

- rag.query.rewrite
- rag.context.select
- rag.prompt.compose
- rag.answer.validate
- rag.citation.validate

Nên thống nhất naming convention và thuộc tính chung để dashboard và trace query dễ dùng. Tránh tạo operation name động từ query hoặc document title.

## 17. Ghi nhận số lượng và kết quả mà không ghi nội dung nhạy cảm

Trace nên chứa metadata đủ để giải thích pipeline, không nhất thiết phải chứa raw prompt hoặc context.

Một tập thuộc tính có ích:

~~~text
rag.request.mode = "conversational"
rag.retrieval.strategy = "hybrid"
rag.retrieval.top_k = 20
rag.retrieval.candidate_count = 20
rag.retrieval.authorized_count = 17
rag.context.selected_count = 6
rag.context.token_estimate = 4200
rag.evidence.requirement_count = 3
rag.evidence.covered_count = 3
rag.response.citation_count = 4
rag.response.validation = "passed"
~~~

Các key ở trên là convention do ứng dụng định nghĩa, không phải key mặc định của Spring AI. Nên phân biệt low-cardinality outcome với các ID có cardinality cao. Count và duration nên được ghi thành giá trị đo của metric; model family, provider, strategy và outcome có thể làm nhãn metric nếu tập giá trị được giới hạn. Request-specific manifest ID thích hợp hơn cho trace.

Nếu cần điều tra nội dung cụ thể, hãy dùng một hệ thống evidence/debug riêng với quyền truy cập, retention và audit. Trace chỉ nên tham chiếu đến record đó.

## 18. Truyền tracing context qua xử lý bất đồng bộ

RAG có thể chạy nhiều retrieval branch song song, gọi model theo stream hoặc đưa tác vụ sang executor. Nếu tracing context không được truyền, span con có thể trở thành trace mới hoặc bị tách khỏi parent.

Các tình huống cần chú ý:

- CompletableFuture và custom Executor.
- @Async method.
- Reactor Mono/Flux.
- Message broker và background worker.
- Streaming SDK sử dụng thread pool riêng.
- Batch embedding hoặc indexing.

Trong Spring, nên dùng cơ chế context propagation được hỗ trợ bởi Micrometer/Spring Boot và cấu hình executor phù hợp. Với Reactor, cần bảo đảm context được truyền theo Reactor Context thay vì dựa vào ThreadLocal thuần túy. Với executor tùy chỉnh, có thể cần TaskDecorator hoặc context-aware executor.

Không giả định mọi async boundary tự động truyền context. Hãy viết integration test kiểm tra trace ID và parent span của các operation chạy bất đồng bộ. Nếu một tác vụ được xử lý sau thời điểm request kết thúc, có thể dùng span link hoặc correlation reference thay vì ép nó thành child span kéo dài quá lâu.

## 19. Trace cho retrieval song song và background ingestion

Khi nhiều truy vấn con chạy song song, chúng nên có cùng trace ID nhưng span ID khác nhau và cùng parent orchestration span.

~~~text
rag.retrieval
  ├── search.semantic
  ├── search.keyword
  └── search.metadata
       |
       v
  result.merge
       |
       v
  rerank
~~~

Thời gian retrieval tổng thể không nhất thiết bằng tổng thời gian các nhánh vì chúng có thể chạy đồng thời. Trace UI giúp nhìn rõ khoảng thời gian overlap.

Background ingestion thường là một workflow độc lập, không phải child span của request upload nếu nó chạy sau khi HTTP request kết thúc. Có thể lưu ingestion job ID và source document ID trong trace attributes, đồng thời tạo trace riêng cho job. Nếu cần liên kết với request upload, dùng span link hoặc correlation ID theo mô hình hỗ trợ của tracing SDK.

Không giữ một span HTTP mở trong nhiều phút chỉ để chờ ingestion bất đồng bộ nếu API đã trả job ID. Tách lifecycle request và job giúp đo latency, retry và trạng thái chính xác.

## 20. Liên kết trace với log

Khi log có trace ID và span ID, điều tra viên có thể đi từ một log line đến đúng trace. Trong Spring Boot với Micrometer Tracing, các trường correlation thường được tích hợp vào logging context khi bridge được cấu hình.

Ví dụ log có cấu trúc:

~~~json
{
  "timestamp": "2026-11-28T10:30:00Z",
  "level": "INFO",
  "message": "retrieval completed",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "3c1a8e9d71d0a002",
  "requestId": "req-7f12",
  "operation": "rag.retrieval",
  "candidateCount": 20,
  "selectedCount": 6
}
~~~

Đây là ví dụ cấu trúc log. Không ghi raw query, prompt, document text hoặc access token chỉ để tiện tìm kiếm. Log nên chứa event name, status, duration, counts và các ID được bảo vệ.

Không tự tạo trace ID khác trong log nếu tracing context hiện tại đã có ID. Nếu cần request ID cho support, lưu nó thành trường riêng.

## 21. Theo dõi model usage và chi phí trên trace

Một trace RAG có thể chứa nhiều model operation: query rewriting, embedding, reranking bằng model, answer generation và evaluation. Cần phân biệt token usage theo operation để biết chi phí đến từ đâu.

Có thể ghi:

- Model/provider cho từng operation.
- Input/output token usage.
- Số lần gọi.
- Batch size.
- Retry count.
- Duration.
- Finish reason.
- Estimated cost theo bảng giá/config version nếu ứng dụng tính được.

Không cộng token usage của mọi span rồi coi đó là token generation duy nhất. Query rewrite, embedding và evaluator cũng tiêu thụ tài nguyên riêng. Một request có thể gọi nhiều model, nên cost attribution cần giữ operation type và model.

Không nên lưu giá tiền thành metric label. Có thể ghi cost estimate vào trace hoặc tổng hợp theo model/operation trong metrics và billing analytics.

## 22. Bảo mật dữ liệu trong trace

Trace có thể chứa query, document ID, tenant, model metadata và đôi khi cả prompt/completion. Đây là dữ liệu vận hành nhưng vẫn có thể nhạy cảm.

Nguyên tắc:

- Mặc định không xuất prompt và completion.
- Không ghi raw query nếu không cần.
- Không ghi nội dung Document hoặc vector payload.
- Không ghi API key, bearer token hoặc secret.
- Pseudonymize user/tenant identifier nếu cần.
- Hạn chế quyền xem trace.
- Đặt retention theo mục đích và phân loại dữ liệu.
- Bảo vệ exporter, collector và backend.
- Áp dụng redaction trước khi export nếu instrumentation có thể thu thập dữ liệu nhạy cảm.
- Audit truy cập trace trong môi trường có dữ liệu nhạy cảm.

Spring AI mặc định không xuất prompt/completion content trong observation vì kích thước và rủi ro riêng tư. Các property cho phép bật logging nội dung cần được quản lý chặt và chỉ bật tạm thời trong môi trường kiểm soát, với dữ liệu đã được phê duyệt.

Trace backend thường có quyền truy cập rộng cho đội vận hành. Không đưa vào trace bất kỳ nội dung nào mà toàn bộ người có quyền xem telemetry không được phép đọc.

## 23. Sampling và retention

Không phải request nào cũng cần lưu trace đầy đủ. Sampling giúp cân bằng chi phí, hiệu năng và khả năng điều tra.

Một chiến lược có thể:

- Giữ tỷ lệ nhỏ request bình thường.
- Giữ trace có lỗi hoặc exception.
- Giữ trace latency cao.
- Giữ trace có outcome evaluation fail.
- Tăng sampling tạm thời trong thời gian điều tra.
- Rút ngắn retention cho trace có thuộc tính nhạy cảm.

Head sampling quyết định từ đầu trace có được lấy mẫu hay không. Tail sampling có thể quyết định sau khi thấy trạng thái hoặc latency, nhưng cần collector và cấu hình phù hợp. Không phải mọi backend đều hỗ trợ tail sampling giống nhau.

Sampling không được dùng để bỏ qua audit bắt buộc. Nếu nghiệp vụ cần lưu một sự kiện bảo mật hoặc giao dịch, hãy dùng audit log chuyên dụng; tracing không phải kho audit bất biến.

## 24. Đọc trace để chẩn đoán câu trả lời sai

Khi người dùng báo một câu trả lời sai, điều tra theo trình tự:

1. Tìm trace bằng request ID hoặc interaction ID.
2. Xác nhận trace thuộc đúng tenant và request.
3. Kiểm tra query gốc và query rewrite metadata.
4. Xem retrieval candidate count và nhánh search.
5. Kiểm tra ACL filtering và số candidate được phép.
6. Xem rerank order và context selection.
7. Mở context manifest để xác nhận evidence thực tế.
8. Kiểm tra prompt version và model operation metadata.
9. Xem token usage, finish reason và model errors.
10. Kiểm tra answer/citation validation.
11. Đối chiếu response metadata với nguồn được chọn.
12. Phân loại lỗi ở retrieval, context assembly, generation hoặc validation.

Ví dụ: retrieval tìm đúng tài liệu, nhưng context selection loại chunk chứa ngoại lệ vì budget. Trace sẽ cho thấy candidate ID có mặt nhưng không có trong selected evidence manifest. Khi đó, lỗi nằm ở selection policy; đổi model có thể không giải quyết được nguyên nhân.

## 25. Đọc trace để chẩn đoán latency

Tổng thời gian request có thể được phân tích theo span:

| Span | Duration | Diễn giải |
|---|---:|---|
| request.normalize | 5 ms | Chuẩn hóa input |
| vector.search | 180 ms | Truy vấn vector store |
| keyword.search | 75 ms | Truy vấn full-text |
| result.merge | 12 ms | Hợp nhất |
| rerank | 240 ms | Xếp hạng lại |
| prompt.compose | 8 ms | Ghép context |
| chat.model | 1.850 ms | Sinh câu trả lời |
| citation.validate | 45 ms | Kiểm tra citation |

Số liệu là ví dụ. Nếu hai search span chạy song song, không cộng duration của chúng để suy ra tổng retrieval wall-clock. Xem timeline và parent-child relationship để hiểu thời gian thực.

Một span dài không luôn có nghĩa thành phần đó chậm bất thường. Có thể nó bao gồm thời gian chờ queue, retry hoặc network. Cần xem child span, event và error attribute để tìm phần chiếm thời gian.

## 26. Xử lý lỗi và trạng thái span

Khi operation thất bại, span nên ghi trạng thái lỗi và loại lỗi phù hợp. Không bắt exception rồi đánh dấu span thành công chỉ để trace không đỏ.

Nên phân loại:

- Retrieval timeout.
- Vector store unavailable.
- Authorization denied.
- Reranker failure.
- Prompt budget exceeded.
- Model rate limit.
- Model timeout.
- Output truncated.
- Citation validation failed.
- Evaluation failed.
- Client cancellation.

Một request có thể trả fallback thành công dù một nhánh retrieval lỗi. Trace nên phản ánh trạng thái từng nhánh và outcome cuối; không đánh dấu toàn bộ pipeline là thất bại nếu fallback là hành vi được thiết kế, nhưng cũng không che giấu lỗi ở child span.

Với exception, ghi exception type và error code. Tránh đưa exception message chứa raw query, URL có credential hoặc payload nhạy cảm vào trace.

## 27. Kiểm tra trace propagation bằng integration test

Unit test cho một service không đủ để xác minh trace qua HTTP, async executor và model adapter. Nên có integration test với tracer/exporter in-memory hoặc test observation handler.

Các điều kiện có thể kiểm tra:

- Request HTTP tạo trace root.
- RAG pipeline span là child của request span.
- Retrieval và vector query nằm trong cùng trace.
- ChatClient và ChatModel span được liên kết đúng.
- Async branch giữ trace ID và có parent/link hợp lệ.
- Error span ghi trạng thái lỗi.
- Log correlation chứa trace ID.
- Không có raw prompt/completion trong attributes khi logging content tắt.

Không nên assert span ID cụ thể vì ID được tạo ngẫu nhiên. Hãy kiểm tra trace ID bằng nhau, quan hệ parent, operation name và các thuộc tính ổn định.

## 28. Cấu hình Spring AI observability an toàn

Các property cụ thể phụ thuộc phiên bản Spring AI. Với các phiên bản hiện hành, các tùy chọn liên quan nội dung thường có dạng:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
      observations:
        log-prompt: false
        log-completion: false
    vectorstore:
      observations:
        log-query-response: false
~~~

Đây là ví dụ cấu hình. Cần xác minh prefix và property có trong phiên bản dependency của ứng dụng; một số property đã được đổi tên qua các release. Giữ logging nội dung ở trạng thái tắt trong production trừ khi có phê duyệt và biện pháp bảo vệ cụ thể.

Spring AI ghi observation metadata ngay cả khi prompt/completion content không được xuất. Vì vậy, có thể xây dựng trace có giá trị từ duration, operation, provider, token usage, counts và IDs được bảo vệ mà không lưu nguyên văn nội dung.

## 29. Giới hạn của tracing

Tracing cho biết hoạt động đã diễn ra và quan hệ thời gian giữa chúng; nó không tự chứng minh chất lượng nội dung.

Một trace có thể cho thấy vector search trả về 10 document, nhưng không chứng minh 10 document đó có liên quan. Một trace có thể ghi model trả về 1.200 output token, nhưng không chứng minh câu trả lời đúng. Một citation ID trong attribute cũng không chứng minh citation trỏ tới đoạn hỗ trợ claim.

Cần kết hợp tracing với:

- Retrieval evaluation và relevance judgments.
- Evidence coverage.
- Faithfulness/fact checking.
- Citation validation.
- ACL tests.
- Golden query regression.
- Human review cho trường hợp rủi ro cao.

Trace cung cấp khả năng tái hiện đường đi của dữ liệu. Evaluator và test dataset mới đánh giá nội dung có đạt tiêu chí hay không.

## 30. Checklist triển khai

- Mỗi request RAG có trace context được khởi tạo từ HTTP boundary.
- Trace ID và span ID do tracing framework quản lý.
- Span tree phản ánh query, retrieval, rerank, selection, generation và validation.
- Các nhánh retrieval song song có quan hệ parent/link phù hợp.
- ChatClient, ChatModel, advisor và VectorStore observations được bật.
- Custom observation chỉ bao quanh bước nghiệp vụ cần thiết.
- Request ID và conversation ID được phân biệt với trace ID.
- Query và document provenance được liên kết bằng context manifest.
- Low-cardinality và high-cardinality attributes được phân loại đúng.
- Không dùng trace ID, user ID hoặc raw query làm metric label.
- Async executor và Reactor context propagation được kiểm thử.
- Log có trace ID/span ID để mở đúng trace.
- Token usage được gắn với đúng model operation.
- Error status và finish reason được ghi nhận.
- Prompt/completion và vector response content mặc định không được xuất.
- Exporter, collector và backend có quyền truy cập cùng retention phù hợp.
- Sampling giữ được tỷ lệ trace lỗi/latency cao theo mục tiêu.
- Có integration test xác minh trace propagation.
- Có runbook dùng trace để điều tra lỗi retrieval, context và generation.
- Chất lượng nội dung được đánh giá bằng evaluator/test riêng, không suy ra từ trace.

Liên kết trace giữa câu hỏi, bước truy xuất và phản hồi cuối giúp nhóm vận hành nhìn thấy một request RAG như một hành trình có cấu trúc. Spring AI đã instrument nhiều thành phần thông qua Micrometer, còn ứng dụng bổ sung observation cho các bước nghiệp vụ như query rewrite, context selection và citation validation. Khi trace ID được truyền xuyên service, context manifest liên kết response với evidence thực tế, thuộc tính được phân loại đúng và nội dung nhạy cảm không bị xuất mặc định, việc điều tra chất lượng, latency và chi phí trở nên có căn cứ hơn.

## Tài liệu tham khảo

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html)
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/)
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/)
