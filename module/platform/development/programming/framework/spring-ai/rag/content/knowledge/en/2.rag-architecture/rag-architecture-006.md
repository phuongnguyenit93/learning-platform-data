# Phân biệt RAG cơ bản, RAG nâng cao và RAG mô đun

Retrieval-Augmented Generation (RAG) kết hợp khả năng truy xuất tri thức bên ngoài với mô hình ngôn ngữ lớn (LLM). Thay vì chỉ dựa vào kiến thức đã học trong quá trình huấn luyện, ứng dụng tìm những nội dung liên quan từ nguồn dữ liệu được quản lý, đưa chúng vào ngữ cảnh và yêu cầu mô hình tạo câu trả lời dựa trên bằng chứng.

Trong Spring AI, ứng dụng có thể kết nối mô hình embedding, vector store và chat model thông qua các abstraction như `EmbeddingModel`, `VectorStore`, `Document` và `ChatClient`. Tuy nhiên, việc sử dụng các thành phần này chưa tự động quyết định kiến trúc RAG. Nhóm phát triển còn phải chọn cách truy xuất, điều phối các bước, kiểm tra quyền, quản lý nguồn dẫn và đánh giá chất lượng.

Ba cách gọi **RAG cơ bản**, **RAG nâng cao** và **RAG mô đun** mô tả ba cách tổ chức và phát triển giải pháp. Chúng hữu ích để lựa chọn mức độ phức tạp phù hợp, nhưng không phải ba chuẩn kỹ thuật có ranh giới tuyệt đối. Đặc biệt, “nâng cao” nói về kỹ thuật và khả năng của pipeline, còn “mô đun” nói về cách chia thành phần và điều phối chúng. Một hệ thống có thể vừa nâng cao vừa mô đun; một hệ thống mô đun cũng có thể chỉ triển khai RAG cơ bản.

## 1. RAG cơ bản: một luồng truy xuất rồi sinh câu trả lời

RAG cơ bản thường dùng một pipeline tuyến tính:

1. Nhận câu hỏi của người dùng.
2. Chuyển câu hỏi thành embedding.
3. Tìm các đoạn gần nhất trong vector store.
4. Ghép các đoạn tìm được vào prompt cùng câu hỏi.
5. Gọi LLM để tạo câu trả lời.

Tài liệu được chuẩn bị trước bằng cách trích xuất văn bản, chia thành chunk, tạo embedding và lưu cùng metadata. Khi có câu hỏi, ứng dụng thực hiện truy xuất trên chỉ mục đó.

```mermaid
flowchart TD
    A[Câu hỏi] --> B[Embedding truy vấn]
    B --> C[Vector search]
    D[(Vector store)] --> C
    C --> E[Chọn top K đoạn]
    E --> F[Ghép context và prompt]
    F --> G[LLM]
    G --> H[Câu trả lời]
```

### Đặc điểm

- Luồng xử lý dễ hiểu, dễ triển khai và dễ quan sát.
- Thường chỉ dùng một truy vấn, một lần tìm kiếm và một lần sinh câu trả lời.
- Phù hợp với kho tri thức tương đối đồng nhất, câu hỏi trực tiếp và yêu cầu truy xuất không quá phức tạp.
- Có ít bước trung gian nên độ trễ và chi phí thường thấp hơn các pipeline nhiều tầng.

Ví dụ, một ứng dụng hỏi đáp quy trình nội bộ có thể lấy năm chunk gần nhất theo câu hỏi, đưa chúng vào prompt và yêu cầu mô hình trả lời kèm mã nguồn. Với bộ tài liệu nhỏ, nội dung rõ ràng và cách hỏi ổn định, cách làm này có thể đáp ứng tốt.

### Ví dụ với Spring AI

Đoạn mã sau minh họa phần cốt lõi: truy xuất các `Document` liên quan rồi đưa nội dung vào `ChatClient`.

```java
List<Document> documents = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);

String context = documents.stream()
    .map(Document::getText)
    .collect(Collectors.joining("\n\n"));

String answer = chatClient.prompt()
    .system("Trả lời dựa trên ngữ cảnh. Nếu thiếu bằng chứng, hãy nói rõ.")
    .user("Câu hỏi: " + question + "\n\nNgữ cảnh:\n" + context)
    .call()
    .content();
```

Đây là ví dụ rút gọn về luồng cơ bản. Ứng dụng thực tế cần gắn metadata nguồn, kiểm soát quyền truy cập ngay trong truy vấn, giới hạn token và xử lý trường hợp không tìm thấy tài liệu. Tên phương thức hoặc cách cấu hình tìm kiếm có thể thay đổi theo phiên bản Spring AI và vector store adapter.

### Giới hạn thường gặp

Một lần tìm kiếm tương đồng có thể không tìm được nội dung nếu câu hỏi dùng cách diễn đạt khác tài liệu, chứa mã lỗi hoặc tên định danh chính xác. Các chunk gần nhau về ngữ nghĩa cũng có thể thiếu phần định nghĩa hoặc điều kiện nằm ở đoạn khác. Kết quả truy xuất có thể lẫn nội dung cũ, trùng lặp hoặc ngoài phạm vi người dùng được phép xem.

Nếu prompt nhận quá nhiều đoạn, mô hình có thể bỏ qua bằng chứng quan trọng hoặc vượt ngân sách token. Nếu chỉ dẫn trả lời không yêu cầu dẫn nguồn và không có bước kiểm tra đầu ra, câu trả lời có thể nghe hợp lý nhưng không được tài liệu hỗ trợ. Những giới hạn này là lý do để cân nhắc các kỹ thuật RAG nâng cao.

## 2. RAG nâng cao: cải thiện truy vấn, truy xuất và sử dụng bằng chứng

RAG nâng cao bổ sung một hoặc nhiều kỹ thuật để xử lý câu hỏi khó, dữ liệu không đồng nhất hoặc yêu cầu độ tin cậy cao. Không có một danh sách tính năng bắt buộc để một hệ thống được gọi là “nâng cao”. Điểm cốt lõi là pipeline giải quyết rõ những điểm yếu đã quan sát được của RAG cơ bản.

### 2.1. Cải thiện câu hỏi trước khi truy xuất

Người dùng thường đặt câu hỏi ngắn, dùng đại từ hoặc dựa vào nội dung hội thoại trước đó. Có thể xử lý bằng các kỹ thuật:

- **Query rewriting:** viết lại câu hỏi thành truy vấn rõ nghĩa và độc lập hơn, nhưng vẫn giữ ý định ban đầu.
- **Multi-query retrieval:** tạo nhiều cách diễn đạt cho cùng một câu hỏi, tìm kiếm với từng truy vấn rồi hợp nhất kết quả.
- **Query decomposition:** tách câu hỏi nhiều phần thành các truy vấn nhỏ, chẳng hạn câu hỏi cần so sánh hai chính sách ở hai phiên bản.
- **Routing:** xác định câu hỏi thuộc kho dữ liệu, miền nghiệp vụ hoặc công cụ nào trước khi truy xuất.

Các bước này có thể tăng khả năng tìm đúng tài liệu, nhưng thêm lời gọi mô hình và có nguy cơ làm lệch ý câu hỏi. Nên giữ câu hỏi gốc, ghi nhận truy vấn đã biến đổi và đánh giá xem bước bổ sung có cải thiện Recall@k hoặc chất lượng câu trả lời hay không.

### 2.2. Kết hợp nhiều chiến lược truy xuất

Vector search tìm nội dung gần nhau về ngữ nghĩa. Tìm kiếm từ khóa như BM25 lại có lợi thế với mã định danh, tên hàm, thuật ngữ hiếm hoặc cụm từ chính xác. Hybrid search kết hợp hai loại tín hiệu này, sau đó hợp nhất và xếp hạng kết quả.

Ngoài ra, ứng dụng có thể:

- Lọc metadata theo tenant, quyền, loại tài liệu, phiên bản hoặc thời gian hiệu lực.
- Dùng parent-child retrieval: tìm chunk nhỏ để định vị chính xác, rồi lấy thêm phần cha hoặc các chunk lân cận để phục hồi ngữ cảnh.
- Dùng reranker để chấm điểm lại danh sách ứng viên dựa trên cả câu hỏi và nội dung từng đoạn.
- Dùng contextual compression để rút gọn kết quả, giữ phần liên quan trực tiếp và giảm lượng token gửi đến LLM.

Ví dụ, với câu hỏi “Mã lỗi AUTH-403 được xử lý ở đâu?”, vector search có thể tìm các đoạn nói về xác thực và quyền truy cập, còn BM25 có thể tìm chính xác chuỗi `AUTH-403`. Kết hợp hai kết quả giúp giảm khả năng bỏ sót tài liệu có chứa mã lỗi cụ thể.

### 2.3. Chọn ngữ cảnh có kiểm soát

Sau truy xuất, pipeline nâng cao có thể loại bản sao, kiểm tra phiên bản, xếp hạng lại và chọn nội dung theo ngân sách token. Mục tiêu không phải đưa càng nhiều đoạn vào prompt càng tốt, mà là đưa đúng bằng chứng cần thiết.

Mỗi đoạn nên giữ thông tin để truy ngược về tài liệu gốc, ví dụ `documentId`, `chunkId`, tiêu đề, trang, phiên bản và URI. Ứng dụng có thể gắn mã `[S1]`, `[S2]` vào từng đoạn để mô hình dẫn nguồn. Sau khi sinh, ứng dụng kiểm tra mã nguồn có tồn tại trong tập bằng chứng hay không và ánh xạ chúng về liên kết nguồn đã được lưu.

### 2.4. Sinh câu trả lời có kiểm chứng

RAG nâng cao có thể thêm các bước sau khi LLM trả lời:

- Kiểm tra câu trả lời có được hỗ trợ bởi các đoạn truy xuất hay không.
- Phát hiện mã dẫn nguồn không tồn tại hoặc nguồn không liên quan.
- Yêu cầu mô hình trả lời “không đủ thông tin” khi bằng chứng không đáp ứng câu hỏi.
- Tách câu trả lời thành các nhận định nhỏ để kiểm tra mức độ hỗ trợ theo từng nhận định.
- Chuyển câu hỏi có rủi ro cao sang quy trình duyệt của con người.

Không nên xem một điểm số do LLM tự đánh giá là bằng chứng chắc chắn về tính đúng đắn. Cần kết hợp bộ câu hỏi có đáp án tham chiếu, bằng chứng kỳ vọng, đánh giá thủ công theo mẫu và các chỉ số truy xuất, dẫn nguồn, tính đúng sự thật.

### 2.5. Luồng RAG nâng cao điển hình

```mermaid
flowchart TD
    A[Câu hỏi và lịch sử được phép dùng] --> B[Viết lại hoặc tách truy vấn]
    B --> C[Router chọn nguồn]
    C --> D[Vector search]
    C --> E[Keyword search]
    F[(Các kho dữ liệu)] --> D
    F --> E
    D --> G[Hợp nhất kết quả]
    E --> G
    G --> H[Lọc metadata và quyền]
    H --> I[Rerank, khử trùng lặp, nén ngữ cảnh]
    I --> J[LLM tạo câu trả lời có dẫn nguồn]
    J --> K[Kiểm tra bằng chứng và citations]
    K --> L[Phản hồi hoặc chuyển duyệt]
```

Các bước trong sơ đồ là những lựa chọn thiết kế. Một hệ thống không nhất thiết phải dùng tất cả. Nếu query rewriting không cải thiện bộ đánh giá, hoặc reranking chỉ tăng chi phí mà không tăng độ chính xác, nên bỏ bước đó.

## 3. RAG mô đun: chia pipeline thành các thành phần có trách nhiệm rõ ràng

RAG mô đun (Modular RAG) tổ chức hệ thống thành những thành phần có giao diện và trách nhiệm riêng. Thay vì viết một luồng lớn chứa toàn bộ logic truy xuất và sinh câu trả lời, ứng dụng chia thành các module có thể thay thế, kiểm thử và phối hợp theo nhu cầu.

Một cách phân chia thường gặp:

| Module | Trách nhiệm |
|---|---|
| Ingestion | Tiếp nhận, trích xuất, chuẩn hóa và quản lý vòng đời tài liệu |
| Chunking và enrichment | Chia đoạn, gắn metadata, bổ sung tiêu đề hoặc ngữ cảnh |
| Indexing | Tạo embedding và ghi vào vector store hoặc chỉ mục tìm kiếm |
| Query understanding | Phân tích ý định, viết lại hoặc tách câu hỏi |
| Routing | Chọn nguồn dữ liệu, retriever hoặc workflow phù hợp |
| Retrieval | Tìm kiếm vector, từ khóa hoặc hybrid search |
| Reranking | Xếp hạng lại và loại kết quả kém liên quan |
| Context assembly | Kiểm tra quyền, khử trùng lặp, giới hạn token và gắn mã nguồn |
| Generation | Tạo câu trả lời từ câu hỏi và ngữ cảnh |
| Validation | Kiểm tra dẫn nguồn, mức hỗ trợ và chính sách phản hồi |
| Evaluation và observability | Thu thập metric, trace, chi phí và kết quả đánh giá |

Không nhất thiết mỗi dòng phải là một microservice. Ban đầu, các module có thể là các class hoặc Spring bean trong cùng một ứng dụng. Ranh giới module nên dựa trên trách nhiệm, hợp đồng dữ liệu và lý do thay đổi; tách service chỉ khi có nhu cầu triển khai, mở rộng, cô lập lỗi hoặc quản trị độc lập.

### 3.1. Hợp đồng giữa các module

Các module cần trao đổi dữ liệu qua cấu trúc ổn định. Ví dụ, kết quả truy xuất có thể mang danh sách chunk cùng điểm xếp hạng, metadata nguồn, phiên bản và thông tin phạm vi truy cập. Module tạo ngữ cảnh nhận những kết quả đó và trả về prompt context cùng ánh xạ mã dẫn nguồn.

Một số hợp đồng logic có thể được biểu diễn bằng interface Java:

```java
public interface QueryPlanner {
    RetrievalPlan plan(String question, UserContext userContext);
}

public interface Retriever {
    List<RetrievedChunk> retrieve(RetrievalPlan plan);
}

public interface Reranker {
    List<RetrievedChunk> rerank(
        String question,
        List<RetrievedChunk> candidates
    );
}

public interface ContextAssembler {
    GroundedContext assemble(
        List<RetrievedChunk> chunks,
        UserContext userContext
    );
}
```

Đây là các interface minh họa cho thiết kế của ứng dụng, không phải API có sẵn của Spring AI. Kiểu dữ liệu `RetrievalPlan`, `RetrievedChunk`, `UserContext` và `GroundedContext` cần được định nghĩa theo miền nghiệp vụ. Hợp đồng nên thể hiện rõ lỗi, timeout, phiên bản dữ liệu, nguồn và thông tin quyền truy cập cần thiết.

### 3.2. Điều phối pipeline

Khi đã có module, một thành phần điều phối (orchestrator) quyết định thứ tự gọi chúng. Có ba kiểu thường gặp:

- **Pipeline cố định:** luôn chạy các bước theo một thứ tự xác định. Dễ kiểm thử và phù hợp khi hầu hết câu hỏi có cùng quy trình.
- **Pipeline có nhánh điều kiện:** router chọn retriever hoặc nhánh xử lý theo loại câu hỏi, quyền, nguồn dữ liệu hay kết quả trung gian.
- **Điều phối theo tác nhân (agentic):** LLM hoặc bộ lập kế hoạch chọn bước tiếp theo, có thể lặp truy xuất, gọi công cụ hoặc yêu cầu làm rõ. Cần giới hạn số vòng, thời gian, công cụ và quyền để kiểm soát hành vi.

Ví dụ, câu hỏi về chính sách nhân sự có thể được định tuyến tới kho tài liệu HR; câu hỏi về trạng thái đơn hàng cần gọi hệ thống nghiệp vụ; câu hỏi kết hợp hai miền có thể chạy hai nhánh rồi hợp nhất kết quả. Router phải dựa trên danh tính và chính sách phía máy chủ, không cho người dùng tự chỉ định một nguồn mà họ không có quyền truy cập.

### 3.3. Sơ đồ kiến trúc mô đun

```mermaid
flowchart TB
    Q[Câu hỏi] --> O[Orchestrator]
    O --> P[Query planner]
    P --> R[Router]
    R --> V[Vector retriever]
    R --> K[Keyword retriever]
    R --> T[Business tool]
    V --> M[Result merger]
    K --> M
    T --> M
    M --> X[Reranker]
    X --> C[Context assembler]
    C --> G[Generator]
    G --> Z[Validator]
    Z --> A[Phản hồi]
    I[Ingestion và indexing] --> VS[(Vector store)]
    VS --> V
    E[Evaluation và observability] -. đo lường .-> O
    E -. đo lường .-> G
    E -. đo lường .-> Z
```

Điểm mạnh của cấu trúc này là có thể thay một retriever hoặc reranker mà ít ảnh hưởng đến các module còn lại, miễn là hợp đồng không đổi. Có thể kiểm thử riêng router, truy xuất, lắp ghép ngữ cảnh và validator bằng dữ liệu giả lập hoặc bộ fixture cố định.

## 4. So sánh ba cách tiếp cận

| Tiêu chí | RAG cơ bản | RAG nâng cao | RAG mô đun |
|---|---|---|---|
| Trọng tâm | Luồng retrieve rồi generate đơn giản | Tăng chất lượng truy vấn, truy xuất và câu trả lời | Chia trách nhiệm và điều phối thành phần |
| Luồng xử lý | Thường tuyến tính | Có thể nhiều bước và nhiều chiến lược | Có thể tuyến tính, có nhánh hoặc agentic |
| Truy xuất | Thường một vector search | Hybrid, multi-query, filter, rerank, parent-child… | Một hoặc nhiều retriever được đóng gói thành module |
| Khả năng thay thế | Thường gắn chặt trong service | Phụ thuộc cách triển khai | Cao hơn nhờ hợp đồng module rõ ràng |
| Độ phức tạp | Thấp | Tăng theo số kỹ thuật bổ sung | Tăng theo số module và cách điều phối |
| Độ trễ và chi phí | Thường thấp | Có thể tăng do nhiều lượt tìm kiếm hoặc gọi model | Phụ thuộc workflow được lắp ghép |
| Kiểm thử | Tập trung vào toàn luồng | Cần kiểm thử từng kỹ thuật và tác động tổng thể | Có thể kiểm thử module riêng và tích hợp |
| Phù hợp | Hỏi đáp đơn giản, dữ liệu đồng nhất | Câu hỏi khó, nhiều nguồn hoặc yêu cầu chính xác cao | Sản phẩm có nhiều workflow, nguồn dữ liệu và nhóm phát triển |

Điểm cần nhớ là hai cột cuối không tạo thành một thang xếp hạng. RAG nâng cao có thể được viết trong một service lớn, còn RAG mô đun có thể chỉ gồm các module đơn giản gọi một vector search. Thiết kế tốt phụ thuộc vào vấn đề cần giải quyết và khả năng vận hành của nhóm.

## 5. Chọn cách tiếp cận theo nhu cầu

Hãy bắt đầu bằng một RAG cơ bản khi câu hỏi trực tiếp, dữ liệu có cấu trúc tương đối đồng nhất, một vector store đáp ứng tốt và nhóm chưa có số liệu cho thấy cần thêm bước. Xây dựng bộ câu hỏi đại diện và lưu lại các chunk kỳ vọng để đo chất lượng truy xuất.

Chuyển sang kỹ thuật nâng cao khi có bằng chứng về một giới hạn cụ thể. Nếu bỏ sót mã lỗi hoặc tên sản phẩm, thử hybrid search. Nếu câu hỏi phụ thuộc hội thoại, đánh giá query rewriting. Nếu kết quả đúng nhưng thiếu ngữ cảnh, thử parent-child retrieval. Nếu có nhiều đoạn liên quan nhưng thứ tự kém, đo tác động của reranking. Mỗi thay đổi nên được so sánh trên cùng bộ đánh giá để xác định mức cải thiện và chi phí phát sinh.

Đầu tư vào cấu trúc mô đun khi hệ thống có nhiều miền dữ liệu, nhiều chiến lược truy xuất, nhiều workflow hoặc nhiều nhóm cần phát triển độc lập. Module hóa cũng hữu ích khi cần thay provider, kiểm thử riêng hoặc mở rộng một phần pipeline. Nếu ứng dụng chỉ có một luồng nhỏ ổn định, tạo quá nhiều abstraction có thể làm việc đọc và vận hành khó hơn.

Một bảng quyết định rút gọn:

| Nhu cầu quan sát được | Hướng thử nghiệm |
|---|---|
| Câu hỏi đơn giản, truy xuất đã đủ tốt | Giữ RAG cơ bản |
| Thiếu kết quả chứa từ khóa chính xác | Thử hybrid search |
| Câu hỏi dài hoặc có nhiều ý | Thử query decomposition |
| Kết quả có liên quan nhưng xếp hạng kém | Thử reranker |
| Cần truy xuất nhiều kho dữ liệu | Thêm router và hợp nhất kết quả |
| Nhiều nhóm cần thay đổi các bước độc lập | Thiết kế module với hợp đồng rõ ràng |
| Cần quyết định bước tiếp theo linh hoạt | Cân nhắc điều phối có nhánh hoặc agentic, kèm giới hạn rõ ràng |

## 6. Áp dụng các cách tiếp cận trong Spring AI

Spring AI cung cấp các abstraction giúp hiện thực hóa từng phần của pipeline:

| Abstraction hoặc thành phần | Vai trò |
|---|---|
| `Document` | Mang nội dung chunk và metadata |
| `EmbeddingModel` | Tạo vector cho tài liệu hoặc truy vấn |
| `VectorStore` | Lưu và tìm kiếm vector cùng metadata |
| `SearchRequest` | Mô tả yêu cầu tìm kiếm như truy vấn, số kết quả và bộ lọc được hỗ trợ |
| `ChatClient` | Gửi prompt tới chat model và nhận phản hồi |
| Advisor | Đóng gói các bước bổ sung vào luồng tương tác với `ChatClient`, tùy advisor và cấu hình |

Với RAG cơ bản, một service có thể gọi `VectorStore`, lắp ghép context và dùng `ChatClient`. Với RAG nâng cao, service bổ sung query rewriting, hybrid retrieval, reranking hoặc kiểm tra citations theo kết quả đánh giá. Với RAG mô đun, mỗi trách nhiệm được đóng gói thành Spring bean riêng; một orchestrator gọi các bean theo pipeline hoặc nhánh điều kiện.

Ví dụ, có thể tổ chức package theo trách nhiệm:

```text
rag/
  ingestion/
    DocumentLoader
    DocumentNormalizer
    ChunkingService
    IndexingService
  query/
    QueryPlanner
    QueryRouter
    RetrievalService
    RerankingService
  context/
    ContextAssembler
    CitationMapper
  generation/
    AnswerGenerator
    AnswerValidator
  orchestration/
    RagOrchestrator
```

Đây là gợi ý tổ chức mã nguồn, không phải cấu trúc package bắt buộc của Spring AI. Advisor có thể giúp giảm mã điều phối cho các luồng phổ biến. Khi cần logic phân nhánh, nhiều nguồn, quyền truy cập phức tạp hoặc kiểm tra chuyên biệt, service điều phối tường minh thường giúp thể hiện quy tắc nghiệp vụ rõ hơn. Cần kiểm tra API và khả năng của adapter theo phiên bản Spring AI đang dùng.

## 7. Bảo mật và vận hành ở cả ba cách tiếp cận

Mức độ phức tạp của RAG không làm thay đổi các nguyên tắc bảo vệ dữ liệu:

- Xác thực người dùng và xác định quyền ở phía máy chủ; áp dụng filter trong truy vấn hoặc tại lớp truy xuất đáng tin cậy trước khi nội dung được đưa vào prompt.
- Không dùng metadata do client tự khai báo làm căn cứ duy nhất để quyết định quyền đọc.
- Xem nội dung tài liệu truy xuất là dữ liệu không đáng tin cậy. Prompt injection trong tài liệu không được phép điều khiển công cụ hoặc ghi đè chỉ dẫn hệ thống.
- Giữ liên kết từ câu trả lời tới chunk và tài liệu nguồn; kiểm tra mã citations trước khi trả kết quả.
- Khi tài liệu thay đổi hoặc bị thu hồi, cập nhật chỉ mục và vô hiệu hóa cache tương ứng.
- Giới hạn nội dung nhạy cảm trong log, trace và dữ liệu đánh giá; đặt quyền xem và thời gian lưu phù hợp.

Với RAG nâng cao hoặc mô đun, số lần gọi retriever, LLM và công cụ có thể tăng. Cần đo độ trễ và chi phí theo từng bước, đặt timeout, giới hạn số vòng lặp, retry có kiểm soát và ngân sách token. Một workflow agentic cần giới hạn công cụ được phép gọi và kiểm tra quyền ở từng hành động, vì quyết định định tuyến không thể thay thế kiểm soát truy cập.

## 8. Đánh giá để biết độ phức tạp có tạo ra giá trị

So sánh các kiến trúc bằng cùng một tập câu hỏi và dữ liệu. Mỗi câu hỏi nên có đáp án tham chiếu hoặc tiêu chí chấm, tài liệu/chunk được kỳ vọng và phạm vi quyền của người hỏi. Theo dõi tối thiểu:

- **Chất lượng truy xuất:** Recall@k, MRR hoặc nDCG; tỷ lệ không tìm thấy bằng chứng.
- **Chất lượng câu trả lời:** độ liên quan, tính đúng sự thật, mức hỗ trợ từ nguồn và khả năng thừa nhận thiếu dữ liệu.
- **Dẫn nguồn:** nguồn có tồn tại, mở được, đúng phiên bản và thực sự hỗ trợ nhận định hay không.
- **Hiệu năng:** độ trễ từng bước và toàn yêu cầu, tỷ lệ timeout, lỗi, retry và mức sử dụng cache.
- **Chi phí:** token embedding, token đầu vào/đầu ra, số lần gọi model, reranker, công cụ và chi phí lưu trữ.
- **Bảo mật:** truy xuất chéo tenant, truy cập trái phép, dữ liệu nhạy cảm xuất hiện trong prompt/log và khả năng xóa dữ liệu đã thu hồi.

Khi thêm một kỹ thuật, so sánh kết quả trước và sau trên cùng bộ kiểm thử. Chẳng hạn, reranker có thể tăng nDCG nhưng làm độ trễ p95 tăng đáng kể; multi-query có thể tăng Recall@k nhưng cũng làm tăng chi phí embedding và tìm kiếm. Nhóm cần xác định ngưỡng chấp nhận cho sản phẩm thay vì chỉ tối ưu một chỉ số riêng lẻ.

Không log toàn bộ tài liệu và prompt theo mặc định chỉ để tiện debug. Có thể dùng correlation ID, định danh tài liệu, số lượng chunk, thời gian xử lý, điểm số và trạng thái để quan sát pipeline; chỉ lưu nội dung khi có mục đích rõ ràng và chính sách cho phép.

## 9. Những sai lầm khi lựa chọn kiến trúc

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Cho rằng RAG nâng cao luôn tốt hơn | Tăng độ trễ và chi phí mà chất lượng không cải thiện | Thêm kỹ thuật theo lỗi đo được và giữ lại khi có lợi ích |
| Đồng nhất RAG mô đun với microservices | Hệ thống phân tán phức tạp quá sớm | Bắt đầu bằng module trong cùng ứng dụng; tách service khi có lý do vận hành |
| Module hóa mọi hàm nhỏ | Nhiều abstraction nhưng hợp đồng và trách nhiệm không rõ | Chia theo lý do thay đổi và ranh giới nghiệp vụ |
| Để agent tự quyết định mọi bước | Khó dự đoán, khó giới hạn chi phí và quyền | Dùng router/pipeline xác định khi đủ; giới hạn vòng lặp và tool khi dùng agent |
| Chỉ đánh giá câu trả lời cuối | Không biết lỗi đến từ dữ liệu, truy xuất hay sinh | Đo riêng từng giai đoạn và lưu bằng chứng kỳ vọng |
| Chỉ dựa vào điểm tương đồng | Có thể lấy nhầm phiên bản hoặc nội dung ngoài quyền | Kết hợp kiểm tra metadata, quyền, hiệu lực và mức hỗ trợ của nguồn |

## 10. Quy trình tiến hóa có kiểm soát

Một lộ trình thực tế thường bắt đầu từ RAG cơ bản, sau đó cải thiện theo số liệu:

1. Xây dựng pipeline đơn giản, kiểm soát vòng đời tài liệu, metadata và quyền truy cập.
2. Tạo bộ câu hỏi đại diện, gán nhãn bằng chứng và đo chất lượng truy xuất cùng câu trả lời.
3. Xác định lỗi nổi bật: thiếu từ khóa, thiếu ngữ cảnh, xếp hạng kém, dữ liệu cũ hay dẫn nguồn sai.
4. Thử một kỹ thuật nâng cao phù hợp với lỗi đó; đo lại chất lượng, độ trễ và chi phí.
5. Khi số lượng workflow hoặc nguồn dữ liệu tăng, tách trách nhiệm thành module và xác định hợp đồng giữa chúng.
6. Chỉ thêm điều phối động hoặc agentic khi workflow thực sự cần lựa chọn linh hoạt và có thể giới hạn hành động.
7. Theo dõi liên tục chất lượng, bảo mật, độ trễ và chi phí khi dữ liệu, mô hình hoặc chính sách thay đổi.

RAG cơ bản cung cấp nền tảng dễ hiểu và dễ kiểm soát. RAG nâng cao bổ sung kỹ thuật để cải thiện những điểm yếu cụ thể của truy vấn, truy xuất và sinh câu trả lời. RAG mô đun giúp tổ chức các khả năng đó thành thành phần có thể phối hợp và thay thế. Lựa chọn phù hợp là lựa chọn giải quyết được nhu cầu thực tế, có thể đo lường và vận hành ổn định trong giới hạn dữ liệu, độ trễ và ngân sách của ứng dụng Spring AI.
