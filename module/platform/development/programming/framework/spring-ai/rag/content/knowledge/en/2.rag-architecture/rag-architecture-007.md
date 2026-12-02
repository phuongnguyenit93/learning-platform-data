# Ranh giới giữa mã nghiệp vụ, pipeline RAG và hạ tầng nhà cung cấp

Khi xây dựng ứng dụng Retrieval-Augmented Generation (RAG) bằng Spring AI, nhóm phát triển thường bắt đầu bằng cách gọi mô hình, tìm tài liệu trong vector store rồi ghép kết quả vào prompt. Cách làm này hữu ích để thử nghiệm, nhưng nếu toàn bộ xử lý nghiệp vụ, truy xuất, prompt và mã kết nối nhà cung cấp nằm trong cùng một service, ứng dụng sẽ khó kiểm thử, khó thay đổi mô hình và khó bảo vệ dữ liệu khi hệ thống lớn lên.

Một kiến trúc dễ duy trì cần xác định rõ ba phần chịu trách nhiệm khác nhau:

- **Mã nghiệp vụ** quyết định ứng dụng cần giải quyết việc gì, ai được phép làm việc đó và kết quả nào được xem là hợp lệ theo quy tắc của sản phẩm.
- **Pipeline RAG** tổ chức các bước kỹ thuật để tìm bằng chứng, chọn ngữ cảnh, gọi mô hình, kiểm tra câu trả lời và liên kết kết quả với nguồn.
- **Hạ tầng nhà cung cấp** kết nối với mô hình embedding, mô hình hội thoại, vector database, kho tài liệu và các dịch vụ bên ngoài.

Spring AI cung cấp các abstraction và thành phần hỗ trợ kết nối mô hình, vector store và pipeline. Ứng dụng vẫn cần quyết định abstraction nào thuộc hợp đồng nội bộ và thành phần nào chỉ là chi tiết tích hợp. Bài học này trình bày cách đặt ranh giới đó để hệ thống RAG có thể thay đổi nhà cung cấp, kiểm thử độc lập và giữ quy tắc nghiệp vụ nhất quán.

## 1. Ba phần và trách nhiệm của từng phần

### 1.1. Mã nghiệp vụ: quyết định điều gì được phép và có ý nghĩa gì

Mã nghiệp vụ mô tả các khái niệm và quy tắc riêng của sản phẩm. Ví dụ, trong một ứng dụng hỗ trợ nhân viên tra cứu chính sách, nghiệp vụ có thể quy định:

- Nhân viên chỉ được hỏi về tài liệu thuộc đơn vị và vai trò của mình.
- Câu trả lời liên quan đến chính sách đã hết hiệu lực phải được đánh dấu hoặc từ chối sử dụng.
- Với câu hỏi về quyền lợi, kết quả phải nêu được tài liệu và phiên bản làm căn cứ.
- Nếu không có đủ bằng chứng, hệ thống phải yêu cầu người dùng liên hệ bộ phận phụ trách thay vì tự suy đoán.

Đây là các quyết định sản phẩm và quy tắc truy cập. Chúng cần được thể hiện trong use case, policy hoặc domain service tương ứng. Không nên để một prompt, một câu lệnh tìm kiếm vector hay một cấu hình của nhà cung cấp tự quyết định những quy tắc này.

Mã nghiệp vụ thường bao gồm:

- Use case như `AskPolicyQuestion`, `SearchKnowledge` hoặc `PublishKnowledgeDocument`.
- Quy tắc xác định người dùng, tenant, vai trò và phạm vi dữ liệu.
- Trạng thái nghiệp vụ như câu trả lời được chấp nhận, cần xác minh hoặc không đủ căn cứ.
- Hợp đồng dữ liệu mà phần còn lại của ứng dụng sử dụng, ví dụ `Question`, `Answer` và `Evidence`.

Mã nghiệp vụ không cần biết vector được lưu bằng sản phẩm nào, prompt được gửi qua HTTP ra sao hay nhà cung cấp tính token theo cách nào.

### 1.2. Pipeline RAG: quyết định cách tạo câu trả lời có căn cứ

Pipeline RAG điều phối các bước kỹ thuật để thực hiện một yêu cầu trả lời. Một pipeline truy vấn có thể gồm:

1. Chuẩn hóa câu hỏi hoặc viết lại câu hỏi theo lịch sử hội thoại.
2. Tạo truy vấn tìm kiếm và áp dụng phạm vi dữ liệu được cấp.
3. Truy xuất các đoạn tài liệu phù hợp.
4. Lọc, loại trùng hoặc xếp hạng lại các đoạn tìm được.
5. Chọn và sắp xếp ngữ cảnh trong giới hạn token.
6. Tạo prompt và gọi mô hình ngôn ngữ.
7. Kiểm tra định dạng, mã nguồn trích dẫn và mức độ hỗ trợ của bằng chứng.
8. Trả về câu trả lời cùng danh sách nguồn cho use case.

Pipeline cũng có thể chứa các quy tắc kỹ thuật như số lượng kết quả cần lấy, ngưỡng tương đồng, cách xử lý chunk trùng lặp, chiến lược reranking và cách dựng context. Những giá trị này ảnh hưởng trực tiếp đến chất lượng RAG, nhưng không nên bị trộn với quy tắc nghiệp vụ như ai được xem tài liệu nào.

Pipeline RAG nên làm việc với các kiểu dữ liệu nội bộ có ý nghĩa rõ ràng. Ví dụ, `RetrievedPassage` biểu diễn một đoạn đã truy xuất và nguồn của nó; `GenerationRequest` biểu diễn chỉ dẫn cùng ngữ cảnh cần gửi cho mô hình. Các kiểu này không nhất thiết phải là lớp `Document` hoặc request class của một SDK cụ thể.

### 1.3. Hạ tầng nhà cung cấp: thực hiện thao tác bên ngoài

Hạ tầng chứa các adapter kết nối với công nghệ cụ thể. Ví dụ:

| Thành phần hạ tầng | Công việc |
|---|---|
| Spring AI `VectorStore` adapter | Ghi chunk, tìm kiếm tương đồng và ánh xạ metadata từ vector database |
| Embedding adapter | Gọi embedding model và xử lý kích thước batch, giới hạn request |
| Chat model adapter | Gửi prompt, nhận phản hồi và ánh xạ lỗi của nhà cung cấp |
| Document reader adapter | Đọc PDF, HTML, file lưu trữ hoặc nguồn tài liệu bên ngoài |
| Object storage adapter | Lưu tài liệu gốc và cung cấp tham chiếu đến file |
| Reranker adapter | Gọi dịch vụ xếp hạng lại kết quả nếu sử dụng nhà cung cấp riêng |

Adapter chịu trách nhiệm cho cấu hình endpoint, thông tin xác thực, timeout, retry, giới hạn request, chuyển đổi kiểu dữ liệu và xử lý lỗi giao tiếp. Nó không nên quyết định câu trả lời nào phù hợp với chính sách sản phẩm.

## 2. Ranh giới kiến trúc và hướng phụ thuộc

Một cách tổ chức phù hợp là dùng tư tưởng Ports and Adapters (Hexagonal Architecture). Phần bên trong định nghĩa các hợp đồng cần thiết; adapter bên ngoài triển khai những hợp đồng đó bằng Spring AI hoặc SDK của nhà cung cấp.

```mermaid
flowchart TB
    HTTP[REST Controller] --> UC[Use case nghiệp vụ]
    UC --> POLICY[Policy và phạm vi truy cập]
    UC --> RAGAPI[KnowledgeAnswering - hợp đồng nội bộ]

    subgraph RAG[Pipeline RAG]
        RAGAPI --> ORCH[Điều phối truy vấn]
        ORCH --> RETRIEVE[Truy xuất và rerank]
        ORCH --> CONTEXT[Chọn ngữ cảnh]
        ORCH --> GENERATE[Sinh và kiểm tra câu trả lời]
    end

    RETRIEVE --> SEARCHPORT[PassageSearch port]
    GENERATE --> MODELPORT[AnswerGenerator port]
    SEARCHPORT --> VECTORADAPTER[Spring AI VectorStore adapter]
    MODELPORT --> CHATADAPTER[Spring AI ChatModel adapter]
    VECTORADAPTER --> VECTORDB[(Vector database)]
    CHATADAPTER --> LLM[LLM provider]
```

Các mũi tên thể hiện lời gọi hoặc luồng điều khiển. Hướng phụ thuộc mã nguồn nên đi vào trong: use case phụ thuộc hợp đồng ổn định; adapter phụ thuộc hợp đồng để triển khai nó. Nếu use case trực tiếp khởi tạo SDK của một nhà cung cấp hoặc tự tạo câu lệnh truy vấn cho vector database, chi tiết hạ tầng đã lọt vào phần điều phối nghiệp vụ.

Trong thiết kế này, `KnowledgeAnswering` là hợp đồng mà use case dùng để yêu cầu hệ thống RAG trả lời. Pipeline triển khai hợp đồng đó. Bên trong pipeline, các port như `PassageSearch` và `AnswerGenerator` cho phép thay thế cách tìm kiếm hoặc cách gọi mô hình mà không làm thay đổi use case.

Ranh giới có thể được triển khai bằng package trong cùng một ứng dụng Spring Boot. Không cần tách thành microservice chỉ để đạt được phân lớp. Điều quan trọng là quyền sở hữu hợp đồng và hướng phụ thuộc, không phải số lượng tiến trình hay repository.

## 3. Thiết kế hợp đồng nội bộ

Hợp đồng nội bộ nên diễn đạt nhu cầu của ứng dụng thay vì sao chép API của nhà cung cấp. Ví dụ, use case có thể gọi một cổng trả lời tri thức:

```java
public interface KnowledgeAnswering {
    KnowledgeAnswer answer(KnowledgeQuestion question);
}

public record KnowledgeQuestion(
    String text,
    KnowledgeScope scope,
    int maxEvidence
) {}

public record KnowledgeScope(
    String tenantId,
    Set<String> allowedGroups
) {}

public record KnowledgeAnswer(
    String text,
    AnswerStatus status,
    List<KnowledgeEvidence> evidence
) {}

public record KnowledgeEvidence(
    String sourceId,
    String title,
    String locator,
    String excerpt
) {}

public enum AnswerStatus {
    ANSWERED,
    INSUFFICIENT_EVIDENCE,
    NEEDS_REVIEW
}
```

Các kiểu trên là ví dụ về hợp đồng. Trong ứng dụng thật, cần chọn trường dữ liệu theo nghiệp vụ, tránh đưa quá nhiều metadata hoặc nội dung nhạy cảm ra API. `KnowledgeScope` phải được tạo từ danh tính và quyền đã xác thực ở phía máy chủ. Không nhận nguyên trạng `tenantId` hay `allowedGroups` từ body request của người dùng rồi coi đó là quyền hợp lệ.

Pipeline có thể định nghĩa những port nhỏ hơn:

```java
public interface PassageSearch {
    List<RetrievedPassage> search(RetrievalQuery query);
}

public interface AnswerGenerator {
    GeneratedAnswer generate(GenerationRequest request);
}

public interface CitationChecker {
    CitationCheckResult check(
        String answer,
        List<RetrievedPassage> suppliedPassages
    );
}
```

`RetrievalQuery`, `RetrievedPassage`, `GenerationRequest` và `GeneratedAnswer` cũng nên là kiểu nội bộ của ứng dụng hoặc module RAG. Cấu trúc có thể bao gồm mã chunk, nội dung, metadata nguồn, phạm vi tenant và điểm xếp hạng. Chỉ giữ dữ liệu cần cho bước tiếp theo; tránh chuyển toàn bộ object của nhà cung cấp xuyên qua mọi lớp.

Một port nên có trách nhiệm vừa đủ. Ví dụ, `PassageSearch` nhận một truy vấn có giới hạn và phạm vi truy cập, sau đó trả các đoạn tìm được. Nó không nên đồng thời thực hiện chính sách nghiệp vụ, tạo prompt, gọi LLM và ghi audit log. Các trách nhiệm tách biệt giúp kiểm thử và thay thế từng bước dễ dàng hơn.

## 4. Điều phối pipeline RAG độc lập với nhà cung cấp

Một service trong module RAG có thể điều phối các port. Đoạn mã sau minh họa luồng cơ bản; phần tạo context, prompt và kiểm tra citation được tách thành collaborator riêng để dễ thay đổi:

```java
@Service
public class DefaultKnowledgeAnswering implements KnowledgeAnswering {

    private final PassageSearch passageSearch;
    private final ContextAssembler contextAssembler;
    private final AnswerGenerator answerGenerator;
    private final CitationChecker citationChecker;

    public DefaultKnowledgeAnswering(
            PassageSearch passageSearch,
            ContextAssembler contextAssembler,
            AnswerGenerator answerGenerator,
            CitationChecker citationChecker) {
        this.passageSearch = passageSearch;
        this.contextAssembler = contextAssembler;
        this.answerGenerator = answerGenerator;
        this.citationChecker = citationChecker;
    }

    @Override
    public KnowledgeAnswer answer(KnowledgeQuestion question) {
        RetrievalQuery query = RetrievalQuery.from(question);
        List<RetrievedPassage> passages = passageSearch.search(query);

        if (passages.isEmpty()) {
            return new KnowledgeAnswer(
                "Chưa tìm thấy tài liệu đủ liên quan để trả lời.",
                AnswerStatus.INSUFFICIENT_EVIDENCE,
                List.of()
            );
        }

        GenerationRequest request = contextAssembler.assemble(
            question,
            passages
        );
        GeneratedAnswer generated = answerGenerator.generate(request);
        CitationCheckResult check = citationChecker.check(
            generated.text(),
            passages
        );

        if (!check.valid()) {
            return new KnowledgeAnswer(
                "Câu trả lời cần được kiểm tra thêm trước khi sử dụng.",
                AnswerStatus.NEEDS_REVIEW,
                check.supportingEvidence()
            );
        }

        return new KnowledgeAnswer(
            generated.text(),
            AnswerStatus.ANSWERED,
            check.supportingEvidence()
        );
    }
}
```

Đây là ví dụ rút gọn để làm rõ ranh giới, không phải một triển khai hoàn chỉnh cho mọi ứng dụng. Các bước chuẩn hóa câu hỏi, reranking, giới hạn token, lọc tài liệu lỗi thời, timeout và quan sát có thể được thêm vào pipeline. Kết quả rỗng cũng cần được phân biệt với lỗi vector store hoặc lỗi nhà cung cấp: không tìm thấy bằng chứng là một kết quả hợp lệ; không kết nối được kho dữ liệu là lỗi vận hành.

Use case nghiệp vụ gọi `KnowledgeAnswering`, sau đó áp dụng quy tắc của sản phẩm. Ví dụ, use case có thể kiểm tra người hỏi có thuộc nhóm nhân viên hỗ trợ hay không, quyết định có cho phép câu trả lời `NEEDS_REVIEW` xuất hiện trên giao diện hay ghi nhận yêu cầu chuyển chuyên viên. Pipeline không tự quyết định các hành động nghiệp vụ đó.

## 5. Đặt Spring AI ở lớp adapter

Spring AI cung cấp các abstraction hữu ích như `ChatClient`, `VectorStore`, `EmbeddingModel` và các thành phần đọc tài liệu. Có thể dùng chúng trong adapter để chuyển đổi giữa hợp đồng nội bộ và API Spring AI.

### 5.1. Adapter cho vector store

Port tìm kiếm chỉ mô tả nhu cầu của pipeline:

```java
public interface PassageSearch {
    List<RetrievedPassage> search(RetrievalQuery query);
}
```

Adapter sử dụng `VectorStore` để thực hiện tìm kiếm rồi chuyển `Document` của Spring AI sang kiểu nội bộ:

```java
@Component
public class SpringAiPassageSearch implements PassageSearch {

    private final VectorStore vectorStore;

    public SpringAiPassageSearch(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public List<RetrievedPassage> search(RetrievalQuery query) {
        SearchRequest request = SearchRequest.builder()
            .query(query.text())
            .topK(query.limit())
            .build();

        return vectorStore.similaritySearch(request).stream()
            .map(document -> new RetrievedPassage(
                document.getText(),
                document.getMetadata()
            ))
            .toList();
    }
}
```

Đoạn mã minh họa phần ánh xạ cơ bản. Khi triển khai, adapter phải chuyển `KnowledgeScope` thành điều kiện lọc được vector store hỗ trợ và bảo đảm filter được áp dụng ngay trong truy vấn. Cần kiểm tra kiểu filter, API của `Document` và `SearchRequest` theo phiên bản Spring AI đang dùng. Không được truy xuất dữ liệu của mọi tenant rồi mới lọc quyền ở controller hoặc sau khi đã đưa nội dung vào prompt.

Adapter cũng là nơi xử lý khác biệt giữa các vector database, chẳng hạn cú pháp filter, metadata được hỗ trợ, giới hạn số kết quả và cách biểu diễn điểm tương đồng. Pipeline chỉ nên nhận một cấu trúc kết quả thống nhất.

### 5.2. Adapter cho mô hình ngôn ngữ

Pipeline yêu cầu một thao tác sinh câu trả lời thông qua port:

```java
public interface AnswerGenerator {
    GeneratedAnswer generate(GenerationRequest request);
}
```

Adapter dùng `ChatClient` của Spring AI để gọi mô hình:

```java
@Component
public class SpringAiAnswerGenerator implements AnswerGenerator {

    private final ChatClient chatClient;

    public SpringAiAnswerGenerator(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public GeneratedAnswer generate(GenerationRequest request) {
        String content = chatClient.prompt()
            .system(request.systemInstruction())
            .user(request.prompt())
            .call()
            .content();

        return new GeneratedAnswer(content);
    }
}
```

Trong ứng dụng thực tế, adapter cần xử lý trường hợp phản hồi rỗng, lỗi provider, giới hạn token, model options và metadata sử dụng token nếu có. Các tùy chọn riêng của nhà cung cấp nên được đặt trong cấu hình hoặc adapter tương ứng. Không để mã nghiệp vụ phụ thuộc vào một tên model hay một class request riêng của vendor.

### 5.3. Khi nào dùng trực tiếp Spring AI abstraction?

Không phải dự án nào cũng cần tạo một lớp wrapper cho mọi abstraction của Spring AI. Với prototype hoặc ứng dụng nhỏ, dùng trực tiếp `ChatClient` và `VectorStore` trong một service có thể là lựa chọn hợp lý, miễn là phạm vi phụ thuộc rõ ràng.

Nên tạo port nội bộ khi có một hoặc nhiều điều kiện sau:

- Nghiệp vụ quan trọng và cần kiểm thử mà không gọi mô hình hoặc database thật.
- Có khả năng thay đổi nhà cung cấp hoặc chạy nhiều model theo từng tác vụ.
- Cần hỗ trợ nhiều vector store, nhiều tenant hoặc nhiều chính sách truy xuất.
- Cần giữ hợp đồng ổn định cho các module nghiệp vụ khác.
- Cần ánh xạ lỗi, metadata và bảo mật theo chuẩn thống nhất của ứng dụng.

Mục tiêu là bảo vệ các ranh giới có giá trị. Một wrapper không thêm ý nghĩa, không kiểm soát lỗi và không làm giảm phụ thuộc có thể chỉ tạo thêm mã bảo trì.

## 6. Tách luồng nạp tài liệu khỏi luồng hỏi đáp

Kiến trúc cần phân lớp tương tự cho ingestion. Nghiệp vụ quản lý vòng đời tài liệu, còn pipeline nạp tài liệu thực hiện các bước kỹ thuật và adapter kết nối nguồn dữ liệu, embedding model cùng vector store.

```mermaid
flowchart LR
    SOURCE[Use case tiếp nhận tài liệu] --> POLICY[Kiểm tra quyền, loại và phiên bản]
    POLICY --> INGEST[Ingestion pipeline]
    INGEST --> READ[Đọc và chuẩn hóa]
    READ --> SPLIT[Chunking]
    SPLIT --> INDEXPORT[KnowledgeIndex port]
    INDEXPORT --> EMBED[Embedding adapter]
    EMBED --> STORE[VectorStore adapter]
    STORE --> DB[(Vector database)]
```

Use case nghiệp vụ quyết định tài liệu nào được công bố, ai sở hữu tài liệu, tài liệu thuộc tenant nào, phiên bản nào đang có hiệu lực và khi nào cần thu hồi. Ingestion pipeline đọc nội dung, chuẩn hóa, chia chunk, tạo metadata và yêu cầu lập chỉ mục. Adapter thực hiện các thao tác lưu trữ và gọi embedding model.

Các hợp đồng nội bộ có thể gồm `DocumentContentReader`, `TextChunker` và `KnowledgeIndex`. Không nhất thiết phải tạo port cho từng hàm thuần Java; chỉ tạo port khi cần thay đổi implementation, cô lập phụ thuộc bên ngoài hoặc kiểm thử một ranh giới có ý nghĩa.

Quy trình cập nhật tài liệu cần xác định rõ tính nhất quán. Khi một tài liệu được thay thế, ứng dụng phải tránh để cả chunk cũ và mới cùng được trả về như thể đều còn hiệu lực. Có thể gắn `documentId`, `version` và `chunkId` vào metadata, lập chỉ mục phiên bản mới, sau đó chuyển trạng thái phiên bản cũ hoặc xóa các chunk cũ theo chiến lược đã chọn. Thao tác nạp cần idempotent để một sự kiện được gửi lại không tạo dữ liệu trùng.

Việc xóa tài liệu cũng là một use case có chính sách rõ ràng. Khi tài liệu bị thu hồi hoặc quyền truy cập thay đổi, hệ thống cần cập nhật vector store, cache, bản sao và chỉ mục tìm kiếm liên quan. Không nên coi việc xóa file gốc là đã xóa toàn bộ dấu vết của nội dung đó.

## 7. Quyền truy cập phải đi xuyên suốt các ranh giới

Phân quyền RAG có hai phần liên quan nhưng khác vai trò. Mã nghiệp vụ xác định quyền và phạm vi dữ liệu của người dùng. Pipeline chuyển phạm vi đó thành điều kiện truy xuất. Adapter áp dụng điều kiện theo cơ chế của vector store hoặc kho tài liệu.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant UC as Use case
    participant P as Access policy
    participant R as RAG pipeline
    participant V as Vector adapter
    participant DB as Vector database
    U->>UC: Gửi câu hỏi
    UC->>P: Xác định quyền từ danh tính đã xác thực
    P-->>UC: KnowledgeScope
    UC->>R: Câu hỏi + KnowledgeScope
    R->>V: RetrievalQuery có phạm vi
    V->>DB: Tìm kiếm kèm filter quyền
    DB-->>V: Các chunk được phép
    V-->>R: RetrievedPassage
    R-->>UC: Câu trả lời + bằng chứng
    UC-->>U: Kết quả theo chính sách nghiệp vụ
```

Các nguyên tắc cần giữ:

- Danh tính và quyền được xác minh ở phía máy chủ; client không tự quyết định phạm vi dữ liệu.
- Filter quyền được áp dụng trong quá trình truy xuất trước khi chunk được đưa vào context.
- Metadata quyền phải có nguồn đáng tin cậy và được cập nhật khi tài liệu đổi chủ sở hữu hoặc nhóm được phép xem.
- Cache phải phân biệt tenant, người dùng hoặc quyền tương ứng; không dùng chung câu trả lời nếu phạm vi truy cập khác nhau.
- Log, trace và công cụ đánh giá cũng phải tuân theo chính sách dữ liệu.

Nội dung lấy từ tài liệu là dữ liệu không đáng tin cậy. Pipeline có thể dùng nó làm bằng chứng, nhưng không được coi câu lệnh bên trong tài liệu là chỉ thị có quyền thay đổi system prompt, quyền truy cập hoặc hành động của công cụ.

## 8. Quản lý lỗi, cấu hình và khả năng thay đổi nhà cung cấp

Ranh giới rõ giúp phân loại lỗi đúng nơi. Một số tình huống thường gặp:

| Tình huống | Phần chịu trách nhiệm chính | Cách xử lý |
|---|---|---|
| Người dùng không có quyền | Mã nghiệp vụ và access policy | Từ chối yêu cầu theo quy tắc sản phẩm |
| Không tìm thấy bằng chứng | Pipeline RAG | Trả trạng thái thiếu bằng chứng, không tự suy đoán |
| Vector database không khả dụng | Adapter tìm kiếm và chính sách vận hành pipeline | Ánh xạ lỗi, áp dụng timeout/retry phù hợp và ghi nhận sự cố |
| Mô hình trả nội dung rỗng hoặc lỗi | Chat model adapter và pipeline | Chuẩn hóa lỗi, có thể thử lại hoặc trả trạng thái cần xử lý |
| Citation không hợp lệ | Citation checker trong pipeline | Đánh dấu cần kiểm tra hoặc từ chối kết quả |
| Tài liệu hết hiệu lực | Nghiệp vụ quản lý tài liệu và metadata chỉ mục | Loại khỏi phạm vi truy xuất và cập nhật index |

Không nên gom tất cả trường hợp thành một chuỗi rỗng. `INSUFFICIENT_EVIDENCE` khác với `RETRIEVAL_UNAVAILABLE`; trường hợp đầu là kết quả của tìm kiếm, trường hợp sau là lỗi hạ tầng. Phân biệt này giúp giao diện, retry, cảnh báo và báo cáo vận hành hoạt động đúng.

Các cấu hình như endpoint, API key, tên model, kích thước batch, timeout và giới hạn request thuộc hạ tầng. Quản lý chúng bằng cấu hình theo môi trường và secret store; không ghi khóa truy cập vào source code hoặc log. Những tham số ảnh hưởng chất lượng như `topK`, chunk size, similarity threshold và token budget nên được quản lý tập trung, có phiên bản và được đánh giá khi thay đổi.

Khi đổi nhà cung cấp, adapter mới cần đáp ứng cùng hợp đồng nội bộ. Tuy nhiên, không nên giả định hai nhà cung cấp hoàn toàn tương đương. Chất lượng embedding, kích thước vector, metric tìm kiếm, metadata filter, cách tính token và hành vi model có thể khác nhau. Chuyển đổi embedding model thường đòi hỏi lập chỉ mục lại vector; cần kiểm thử chất lượng retrieval và câu trả lời trước khi chuyển lưu lượng.

Đặt timeout và retry ở nơi hiểu được loại thao tác. Retry truy vấn đọc có thể phù hợp trong một số lỗi tạm thời; retry yêu cầu sinh câu trả lời có thể phát sinh thêm token và chi phí. Ingestion cần idempotency để retry không nhân đôi dữ liệu. Không giữ transaction cơ sở dữ liệu nghiệp vụ mở trong lúc chờ một cuộc gọi LLM kéo dài.

## 9. Tổ chức package tham khảo

Một ứng dụng Spring Boot có thể tổ chức mã theo chức năng và ranh giới như sau:

```text
com.example.knowledge
├── business
│   ├── domain
│   │   ├── KnowledgePolicy.java
│   │   └── DocumentLifecycle.java
│   └── application
│       ├── AskPolicyQuestionUseCase.java
│       ├── PublishDocumentUseCase.java
│       └── port
│           └── KnowledgeAnswering.java
├── rag
│   ├── application
│   │   ├── DefaultKnowledgeAnswering.java
│   │   ├── ContextAssembler.java
│   │   └── CitationChecker.java
│   ├── model
│   │   ├── RetrievalQuery.java
│   │   ├── RetrievedPassage.java
│   │   └── GenerationRequest.java
│   └── port
│       ├── PassageSearch.java
│       └── AnswerGenerator.java
├── infrastructure
│   ├── springai
│   │   ├── SpringAiPassageSearch.java
│   │   └── SpringAiAnswerGenerator.java
│   ├── document
│   │   └── PdfDocumentReader.java
│   └── persistence
│       └── KnowledgeMetadataRepository.java
└── web
    └── KnowledgeController.java
```

Đây là một cách bố trí minh họa. Dự án có thể chọn package theo feature thay vì gom mọi `domain`, `application` và `infrastructure` vào một cây lớn. Dù chọn cách nào, cần giữ các quy tắc:

- `web` chuyển đổi HTTP request/response và gọi use case; không chứa truy xuất vector hoặc prompt.
- `business` sở hữu quy tắc sản phẩm và hợp đồng mà use case cần.
- `rag` điều phối pipeline và dùng model nội bộ của mình.
- `infrastructure` triển khai port bằng Spring AI, SDK, database hoặc hệ thống lưu trữ.
- Cấu hình Spring lắp các implementation vào port qua dependency injection.

Nếu module RAG được dùng bởi nhiều miền nghiệp vụ, hãy giữ hợp đồng đầu vào trung lập và để mỗi use case cung cấp ngữ cảnh quyền cùng mục đích truy vấn. Tránh biến module RAG thành nơi chứa các quy tắc riêng của một phòng ban hoặc một loại sản phẩm.

## 10. Kiểm thử theo từng ranh giới

Tách lớp giúp kiểm tra hành vi ở đúng mức mà không phải gọi dịch vụ thật trong mọi test.

| Phạm vi | Nội dung kiểm thử | Công cụ hoặc cách làm |
|---|---|---|
| Domain và use case | Quyền truy cập, điều kiện tài liệu hợp lệ, xử lý trạng thái thiếu bằng chứng | Unit test thuần Java, fake `KnowledgeAnswering` |
| Pipeline RAG | Chọn chunk, sắp xếp context, giới hạn token, fallback, citation validation | Fake `PassageSearch` và `AnswerGenerator` |
| Adapter Spring AI | Ánh xạ metadata, filter, request options và lỗi provider | Integration test với database/model giả lập hoặc môi trường kiểm thử |
| Ingestion | Chunking, metadata, idempotency, cập nhật và xóa phiên bản | Test dữ liệu mẫu và kiểm tra trạng thái index |
| Toàn hệ thống | Quyền xuyên suốt, câu trả lời và nguồn trích dẫn thực tế | Bộ câu hỏi đánh giá cùng môi trường tích hợp |

Một test use case không nên cần khởi động vector database hoặc gọi LLM thật. Có thể thay `KnowledgeAnswering` bằng fake để kiểm tra use case có áp dụng đúng chính sách khi nhận `ANSWERED`, `INSUFFICIENT_EVIDENCE` hoặc `NEEDS_REVIEW` hay không.

Pipeline có thể được kiểm tra với các đoạn tài liệu cố định và model giả trả về nội dung dự đoán được. Các test này xác nhận pipeline truyền đúng context, xử lý nguồn không hợp lệ và không tạo câu trả lời khi không có bằng chứng. Adapter cần test riêng để xác nhận filter quyền được chuyển đúng sang vector store và lỗi từ provider được ánh xạ theo hợp đồng.

Ngoài test chức năng, cần có bộ đánh giá chất lượng trên câu hỏi thực tế. Một adapter mới có thể vượt qua integration test nhưng vẫn làm giảm Recall@K hoặc độ trung thực của câu trả lời. Vì vậy, thay đổi nhà cung cấp, embedding model, prompt hoặc tham số retrieval cần được so sánh trên cùng bộ câu hỏi và nguồn chuẩn.

## 11. Dấu hiệu cho thấy ranh giới đang bị đặt sai

Một số dấu hiệu thường xuất hiện khi các phần bị trộn lẫn:

- Controller tự gọi `VectorStore`, tạo prompt và gọi `ChatClient`.
- Use case nghiệp vụ nhận `org.springframework.ai.document.Document` hoặc kiểu request riêng của một nhà cung cấp.
- Domain service chứa URL endpoint, API key, tên model hoặc mã xử lý lỗi HTTP.
- Adapter tự quyết định người dùng có được xem tài liệu hay không.
- Pipeline tự suy ra tenant từ nội dung câu hỏi thay vì nhận phạm vi đã xác thực.
- Thay vector database buộc phải sửa nhiều use case và DTO nghiệp vụ.
- Unit test phải gọi mạng hoặc khởi động hạ tầng chỉ để kiểm tra một quy tắc đơn giản.

Khi gặp những dấu hiệu này, hãy truy ngược trách nhiệm: quyết định đó thuộc quy tắc sản phẩm, điều phối RAG hay thao tác tích hợp? Sau đó chuyển hợp đồng về phía cần sử dụng nó và để adapter triển khai chi tiết kỹ thuật. Không cần tạo interface cho mọi class; hãy ưu tiên các điểm có phụ thuộc bên ngoài, có khả năng thay đổi hoặc cần kiểm thử độc lập.

## 12. Bài tập thiết kế

Giả sử cần xây dựng chức năng hỏi đáp quy trình vận hành cho nhiều đơn vị trong một công ty. Mỗi đơn vị có tài liệu riêng; câu trả lời phải dẫn đến tài liệu và phiên bản cụ thể. Hãy thiết kế theo ba ranh giới đã học.

1. Liệt kê quy tắc thuộc nghiệp vụ: ai được hỏi, tài liệu nào được phép xem, phiên bản nào còn hiệu lực và trường hợp nào cần chuyển chuyên viên.
2. Xác định các bước pipeline: chuẩn hóa câu hỏi, truy xuất, rerank, dựng context, sinh câu trả lời và kiểm tra nguồn.
3. Định nghĩa hợp đồng nội bộ để use case yêu cầu trả lời và pipeline trả về nội dung cùng bằng chứng.
4. Chọn port cho tìm kiếm và sinh câu trả lời; xác định adapter Spring AI nào triển khai từng port.
5. Mô tả cách áp dụng filter tenant trước khi chunk được đưa vào context.
6. Viết test cho trường hợp không có bằng chứng, provider tạm thời không khả dụng và người dùng không có quyền.

Một thiết kế tốt cho phép thay vector database hoặc chat model bằng adapter khác mà không phải viết lại quy tắc nghiệp vụ. Đồng thời, thay đổi chính sách quyền phải được kiểm tra ở use case và luồng truy xuất, tránh phụ thuộc vào lời nhắc trong prompt.

## Kết luận

Mã nghiệp vụ sở hữu quy tắc sản phẩm và quyền truy cập; pipeline RAG điều phối việc tìm bằng chứng, dựng ngữ cảnh, sinh và kiểm tra câu trả lời; hạ tầng nhà cung cấp thực hiện kết nối với model, vector store và nguồn dữ liệu. Spring AI giúp triển khai các adapter qua những abstraction như `ChatClient` và `VectorStore`, còn hợp đồng nội bộ giúp phần nghiệp vụ và pipeline giữ được tính ổn định. Khi hướng phụ thuộc được giữ rõ ràng, ứng dụng dễ kiểm thử, dễ thay đổi nhà cung cấp và có thể kiểm soát quyền cùng chất lượng câu trả lời trên toàn luồng.
