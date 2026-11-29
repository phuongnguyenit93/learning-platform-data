# Phân tách câu hỏi nhiều ý thành truy vấn thành phần

Một câu hỏi RAG có thể chứa nhiều yêu cầu cần tra cứu ở các phần khác nhau của kho tri thức. Ví dụ: “So sánh quy trình cấp quyền và thu hồi quyền cho nhân viên nghỉ việc, nêu người phê duyệt, thời hạn xử lý và bằng chứng kiểm toán”. Một truy vấn embedding duy nhất có thể tìm được các đoạn nói chung về quản lý quyền, nhưng bỏ sót chi tiết về thời hạn, vai trò hoặc bằng chứng ở từng quy trình.

Phân tách câu hỏi (query decomposition) chuyển câu hỏi phức hợp thành một tập truy vấn thành phần nhỏ, mỗi truy vấn tập trung vào một ý cần bằng chứng. Trong Spring AI, `QueryExpander` là abstraction phù hợp cho bước này: nó nhận một `Query` và trả về `List<Query>`. `RetrievalAugmentationAdvisor` có thể chạy retrieval cho từng query, kết hợp các tài liệu rồi đưa tập bằng chứng hợp nhất sang bước tạo câu trả lời.

Phân tách tốt giúp tăng độ bao phủ của retrieval và làm rõ phần nào có bằng chứng, phần nào còn thiếu. Tuy nhiên, nếu chia quá nhỏ hoặc tạo truy vấn trùng lặp, số lượt tìm kiếm, lượng context và chi phí sẽ tăng. Vì vậy, cần giữ được ý định ban đầu, các điều kiện chung của câu hỏi và mối quan hệ giữa những truy vấn thành phần.

## 1. Nhận diện câu hỏi cần phân tách

Không phải câu hỏi dài nào cũng cần decomposition. Một câu hỏi có nhiều từ nhưng chỉ hỏi một thông tin có thể chỉ cần rewrite. Nên cân nhắc phân tách khi câu hỏi có một hoặc nhiều dấu hiệu:

- **Nhiều đối tượng:** hỏi về nhiều hệ thống, sản phẩm, nhóm, chính sách hoặc phiên bản.
- **Nhiều khía cạnh:** hỏi đồng thời nguyên nhân, quy trình, trách nhiệm, thời hạn, chi phí hoặc rủi ro.
- **Nhiều thao tác cần bằng chứng riêng:** so sánh, đánh giá, tổng hợp hoặc kiểm tra tuân thủ.
- **Nhiều điều kiện độc lập:** mỗi điều kiện có thể nằm trong một tài liệu hoặc nguồn dữ liệu khác nhau.
- **Quan hệ nhiều bước:** cần tìm một dữ kiện trước rồi mới dùng dữ kiện đó để đặt truy vấn tiếp theo.

Ví dụ, câu hỏi “Chính sách cấp quyền cho nhân viên mới quy định ai phê duyệt, bộ phận nào thực hiện và phải hoàn tất trong bao lâu?” có ba ý cần tra cứu: người phê duyệt, đơn vị thực hiện và thời hạn. Một truy vấn tổng quát có thể không lấy được bằng chứng cho cả ba.

Ngược lại, câu “Quy trình cấp quyền truy cập là gì?” chỉ có một mục tiêu chính. Có thể dùng truy vấn gốc hoặc một bước rewrite để diễn đạt rõ hơn; phân tách thành nhiều truy vấn không đem lại lợi ích rõ ràng.

## 2. Phân biệt decomposition với rewrite và multi-query expansion

Ba kỹ thuật thường bị gọi chung là “mở rộng truy vấn”, nhưng giải quyết các vấn đề khác nhau:

| Kỹ thuật | Mục tiêu | Ví dụ đầu ra |
|---|---|---|
| Query rewriting | Viết lại một câu hỏi để dễ tìm hơn, vẫn giữ một mục tiêu | “Thời hạn phê duyệt yêu cầu cấp quyền truy cập là bao lâu?” |
| Multi-query expansion | Tạo nhiều cách diễn đạt hoặc góc nhìn ngữ nghĩa cho cùng một mục tiêu | “Thời gian duyệt cấp quyền là bao lâu?”, “SLA phê duyệt quyền truy cập là gì?” |
| Query decomposition | Tách một câu hỏi có nhiều mục tiêu thành các truy vấn thành phần khác nhau | “Ai phê duyệt?”, “Bộ phận nào cấp quyền?”, “Thời hạn hoàn tất là bao lâu?” |

`MultiQueryExpander` của Spring AI tạo các biến thể truy vấn có ngữ nghĩa đa dạng. Thành phần này có thể giúp tìm thêm bằng chứng và cũng có thể hỗ trợ bài toán phức tạp, nhưng không bảo đảm mỗi query đầu ra tương ứng với một ý độc lập trong câu hỏi. Nếu yêu cầu cần một truy vấn cho từng ý cụ thể, hãy dùng `QueryExpander` tùy chỉnh với quy tắc phân rã rõ ràng.

Một ví dụ khác:

**Câu hỏi gốc:**

> Với nhân viên nghỉ việc, hệ thống thu hồi quyền truy cập như thế nào, ai chịu trách nhiệm, phải hoàn tất khi nào và cần lưu lại bằng chứng gì?

**Các truy vấn thành phần:**

1. Quy trình thu hồi quyền truy cập khi nhân viên nghỉ việc gồm những bước nào?
2. Vai trò nào chịu trách nhiệm khởi tạo, phê duyệt và thực hiện việc thu hồi quyền?
3. Thời hạn thu hồi quyền sau khi nhân viên nghỉ việc là bao lâu?
4. Nhật ký hoặc bằng chứng nào phải được lưu để chứng minh quyền đã được thu hồi?

Bốn truy vấn có mục tiêu khác nhau nhưng vẫn giữ điều kiện chung “nhân viên nghỉ việc”. Nếu bỏ điều kiện đó, truy vấn có thể tìm nhầm quy trình thu hồi quyền do thay đổi vai trò hoặc do sự cố bảo mật.

## 3. Nguyên tắc tạo truy vấn thành phần

### 3.1. Mỗi truy vấn chỉ nên hỏi một điều cần bằng chứng

Một truy vấn thành phần tốt có thể được trả lời bằng một nhóm tài liệu tương đối rõ. Tránh tạo truy vấn vẫn chứa nhiều ý độc lập, vì nó tiếp tục gặp vấn đề của câu hỏi gốc.

Ví dụ:

| Chưa tách đủ | Truy vấn thành phần rõ hơn |
|---|---|
| “Ai phê duyệt và thời hạn cấp quyền là bao lâu?” | “Vai trò nào phê duyệt yêu cầu cấp quyền?”; “Thời hạn xử lý yêu cầu cấp quyền là bao lâu?” |
| “Quy trình cấp và thu hồi quyền gồm những bước nào?” | “Quy trình cấp quyền gồm những bước nào?”; “Quy trình thu hồi quyền gồm những bước nào?” |
| “Chi phí, hiệu năng và rủi ro của phương án A so với B?” | “Chi phí của A và B là bao nhiêu?”; “Hiệu năng của A và B như thế nào?”; “Rủi ro của A và B là gì?” |

Không nên chia đến mức mỗi từ khóa trở thành một query. Truy vấn quá ngắn như “thời hạn”, “người duyệt” hoặc “bằng chứng” thiếu chủ đề và dễ lấy nhầm tài liệu.

### 3.2. Giữ điều kiện chung

Các thuộc tính như đối tượng, thời gian, môi trường, phiên bản, tenant hoặc loại quy trình cần được giữ trong những truy vấn có liên quan. Ví dụ, nếu câu hỏi nói về “tài khoản nhà thầu trên môi trường production”, không được tạo một subquery chỉ hỏi “quy trình thu hồi tài khoản” mà làm mất hai điều kiện đó.

Có thể mô hình hóa điều kiện chung thành một phần ngữ cảnh:

```text
Chủ đề chung: quản lý quyền truy cập
Đối tượng: tài khoản nhà thầu
Môi trường: production
Tình huống: nhân viên kết thúc hợp đồng

Truy vấn thành phần:
- Ai phê duyệt việc thu hồi quyền của tài khoản nhà thầu?
- Những hệ thống nào phải thu hồi quyền khi hợp đồng kết thúc?
- Thời hạn hoàn tất việc thu hồi quyền trên production là bao lâu?
```

Điều kiện chung có thể được lặp trong từng truy vấn để embedding và retriever hiểu được ngữ cảnh. Các điều kiện phân quyền như tenant hoặc access scope phải được áp dụng bằng metadata filter do server tạo; không dựa vào câu chữ do LLM sinh để bảo vệ dữ liệu.

### 3.3. Giữ quan hệ giữa các ý

Một câu hỏi so sánh cần giữ cùng tiêu chí cho các đối tượng. Nếu người dùng yêu cầu so sánh A và B về chi phí, truy vấn thành phần cần thu thập chi phí của cả A và B hoặc tạo cặp truy vấn đối xứng. Nếu chỉ tạo query cho A, câu trả lời cuối có thể thiếu căn cứ cho B.

Với câu hỏi có quan hệ nhân quả hoặc phụ thuộc, không phải lúc nào cũng nên chạy song song. Ví dụ “Dựa trên phiên bản chính sách mới nhất, quy trình hiện tại có tuân thủ không?” cần xác định phiên bản có hiệu lực trước, sau đó mới đối chiếu quy trình. Có thể chia thành các giai đoạn tuần tự thay vì tạo các query độc lập.

## 4. Quy trình decomposition trong RAG

Một pipeline điển hình gồm các bước:

1. Nhận câu hỏi gốc và ngữ cảnh hội thoại được phép sử dụng.
2. Xác định câu hỏi có bao nhiêu ý cần bằng chứng độc lập.
3. Tạo danh sách truy vấn thành phần, giữ điều kiện và phạm vi chung.
4. Kiểm tra query rỗng, trùng lặp, ngoài phạm vi hoặc vượt giới hạn số lượng.
5. Chạy retrieval cho từng query.
6. Hợp nhất kết quả, loại tài liệu trùng và giữ thông tin nguồn.
7. Xếp hạng hoặc lọc lại tập bằng chứng hợp nhất.
8. Tổng hợp câu trả lời theo từng ý, nêu rõ phần thiếu bằng chứng.

```mermaid
flowchart TD
    A[Câu hỏi nhiều ý] --> B[Phân tích ý định và điều kiện chung]
    B --> C[QueryExpander]
    C --> D[Kiểm tra và chuẩn hóa subqueries]
    D --> E[Truy vấn thành phần 1]
    D --> F[Truy vấn thành phần 2]
    D --> G[Truy vấn thành phần N]
    H[(Vector store / nguồn dữ liệu)] --> E
    H --> F
    H --> G
    E --> I[DocumentJoiner]
    F --> I
    G --> I
    I --> J[Khử trùng lặp và rerank]
    J --> K[ContextAugmenter]
    K --> L[LLM tổng hợp theo từng ý]
    L --> M[Câu trả lời và citations]
```

Trong Spring AI, `RetrievalAugmentationAdvisor` có thể điều phối bước query expansion, retrieval song song và document joining. Nếu cần logic phân rã chuyên biệt hoặc truy vấn phụ thuộc nhau, có thể tự điều phối các module thay vì buộc toàn bộ luồng vào một advisor.

## 5. QueryExpander trong Spring AI

`QueryExpander` thuộc package:

```java
org.springframework.ai.rag.preretrieval.query.expansion
```

Interface này nhận một `Query` và trả về `List<Query>`. Đây là hợp đồng chung cho cả multi-query expansion và decomposition:

```java
public interface QueryExpander extends Function<Query, List<Query>> {

    List<Query> expand(Query query);
}
```

Một `Query` có thể chứa nội dung câu hỏi, lịch sử hội thoại và context. Khi tạo query con, cần giữ lại các thông tin chung có ý nghĩa với bước retrieval tiếp theo. Nếu ứng dụng lưu metadata filter hoặc tenant scope trong context, không được vô tình bỏ chúng khi tạo query mới.

### 5.1. Dùng MultiQueryExpander

Spring AI cung cấp `MultiQueryExpander`, sử dụng LLM để tạo nhiều biến thể truy vấn có ngữ nghĩa đa dạng:

```java
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;

MultiQueryExpander expander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(4)
    .build();

List<Query> queries = expander.expand(
    new Query("Làm thế nào để triển khai ứng dụng Spring Boot?")
);
```

Mặc định, `MultiQueryExpander` bao gồm truy vấn gốc trong danh sách kết quả. Có thể tắt bằng `includeOriginal(false)` nếu chỉ muốn dùng các biến thể được tạo:

```java
MultiQueryExpander expander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(4)
    .includeOriginal(false)
    .build();
```

`numberOfQueries` cấu hình số lượng query mở rộng mà expander yêu cầu tạo; số query thực tế dùng để retrieval còn phụ thuộc lựa chọn có giữ truy vấn gốc hay không và hành vi của phiên bản đang dùng. Có thể tùy chỉnh `promptTemplate(...)` để điều chỉnh cách tạo biến thể. Khi dùng cho decomposition, cần hướng dẫn mô hình tạo các câu hỏi tập trung vào các khía cạnh khác nhau, tránh chỉ diễn đạt lại cùng một ý.

Lưu ý: `MultiQueryExpander` là công cụ mở rộng truy vấn tổng quát. Nếu cần bảo đảm mỗi phần của câu hỏi phức hợp đều có một subquery riêng, hãy kiểm tra đầu ra hoặc triển khai `QueryExpander` chuyên biệt.

### 5.2. Tùy chỉnh QueryExpander cho decomposition

Với bài toán nhiều ý, có thể tạo một bộ phân tích trả về các truy vấn nguyên tử. Ví dụ dưới đây tách phần lập kế hoạch thành một interface riêng để dễ thay bằng luật nghiệp vụ, LLM hoặc một dịch vụ phân tích:

```java
public interface SubQuestionPlanner {
    List<String> decompose(String originalQuestion);
}

public class AtomicQueryExpander implements QueryExpander {

    private final SubQuestionPlanner planner;

    public AtomicQueryExpander(SubQuestionPlanner planner) {
        this.planner = planner;
    }

    @Override
    public List<Query> expand(Query original) {
        List<String> parts = planner.decompose(original.text());

        LinkedHashSet<String> uniqueParts = parts.stream()
            .map(String::trim)
            .filter(text -> !text.isBlank())
            .collect(Collectors.toCollection(LinkedHashSet::new));

        if (uniqueParts.isEmpty()) {
            return List.of(original);
        }

        return uniqueParts.stream()
            .map(text -> original.mutate().text(text).build())
            .toList();
    }
}
```

`SubQuestionPlanner` là interface do ứng dụng định nghĩa, không phải API của Spring AI. Nó có thể gọi LLM với đầu ra có cấu trúc hoặc áp dụng quy tắc cho các loại câu hỏi đã biết. Ví dụ prompt cho planner nên yêu cầu:

- Tìm tất cả ý hỏi cần bằng chứng riêng.
- Tạo một truy vấn ngắn, tự đủ nghĩa cho mỗi ý.
- Lặp lại điều kiện chung cần thiết trong từng truy vấn.
- Giữ đúng đối tượng, thời gian, phiên bản và phạm vi câu hỏi.
- Không thêm giả định hoặc tạo yêu cầu mà người dùng không nêu.
- Loại các ý trùng nhau và giới hạn số lượng subquery.
- Trả về truy vấn gốc nếu không có lý do rõ ràng để phân tách.

`original.mutate().text(text).build()` giúp tạo query con dựa trên query gốc. Nếu hệ thống dùng history hoặc context, cần xác nhận chúng được giữ lại và không làm mất filter bảo mật. Không tạo lại query chỉ từ text nếu điều đó làm rơi tenant, quyền hoặc dữ liệu hội thoại cần thiết.

## 6. Tích hợp QueryExpander với RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` nhận một `QueryExpander`, một `DocumentRetriever` và một `DocumentJoiner`. Khi có query expander, advisor mở rộng câu hỏi thành nhiều query, thực hiện retrieval cho từng query song song bằng task executor rồi hợp nhất các tài liệu.

Ví dụ với `MultiQueryExpander`:

```java
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;

MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryExpander(queryExpander)
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.60)
        .build())
    .documentJoiner(new ConcatenationDocumentJoiner())
    .taskExecutor(taskExecutor)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

Đoạn mã minh họa API của Spring AI 2.x hiện hành; kiểm tra package và chữ ký builder theo release train đang dùng. `chatClientBuilder` được dùng để cấu hình model tạo query; nên đặt temperature thấp để các truy vấn sinh ra ổn định. `taskExecutor` là executor do ứng dụng cấu hình để kiểm soát số tác vụ retrieval chạy đồng thời. Nếu không cung cấp query expander, advisor thực hiện một truy vấn đơn.

`ConcatenationDocumentJoiner` kết hợp các danh sách `Document` lấy từ nhiều query. Joiner có thể loại bản ghi trùng; hành vi xếp hạng và giữ điểm số phụ thuộc implementation. Khi cần hợp nhất điểm theo thứ hạng hoặc giữ provenance chi tiết, chọn hoặc triển khai `DocumentJoiner` phù hợp.

### 6.1. Hợp nhất tài liệu thủ công

Nếu muốn điều khiển từng bước, có thể gọi `QueryExpander` và `DocumentRetriever` riêng rồi chuyển kết quả cho `DocumentJoiner`:

```java
Query original = new Query(question);
List<Query> subQueries = queryExpander.expand(original);

Map<Query, List<List<Document>>> resultsByQuery = new LinkedHashMap<>();
for (Query subQuery : subQueries) {
    List<Document> documents = documentRetriever.retrieve(subQuery);
    resultsByQuery.put(subQuery, List.of(documents));
}

List<Document> mergedDocuments = documentJoiner.join(resultsByQuery);
```

Kiểu dữ liệu `Map<Query, List<List<Document>>>` cho phép joiner biểu diễn kết quả từ nhiều nguồn cho mỗi query. Trong ví dụ chỉ có một retriever nên danh sách nguồn chứa một `List<Document>`. Nếu có nhiều nguồn, có thể thêm kết quả của từng retriever vào danh sách tương ứng. Với retrieval song song, dùng executor có giới hạn thay vì tạo không giới hạn tác vụ.

## 7. Thiết kế decomposition cho câu hỏi so sánh và tổng hợp

### Câu hỏi so sánh

Với câu hỏi “So sánh phương án A và B về chi phí, hiệu năng và rủi ro”, cần bảo đảm truy vấn phủ đủ cả hai phương án và cả ba tiêu chí. Có thể tạo ma trận:

| Tiêu chí | Truy vấn thành phần |
|---|---|
| Chi phí | Chi phí triển khai và vận hành của A là bao nhiêu? |
| Chi phí | Chi phí triển khai và vận hành của B là bao nhiêu? |
| Hiệu năng | Các chỉ số hiệu năng của A là gì? |
| Hiệu năng | Các chỉ số hiệu năng của B là gì? |
| Rủi ro | Những rủi ro chính của A là gì? |
| Rủi ro | Những rủi ro chính của B là gì? |

Sau retrieval, câu trả lời cuối cần so sánh theo từng tiêu chí và chỉ nêu kết luận khi có bằng chứng cho cả hai phương án. Nếu chỉ tìm được chi phí của A mà không có dữ liệu của B, phải nêu rõ phần so sánh chưa đủ căn cứ.

### Câu hỏi nhiều bước phụ thuộc nhau

Ví dụ: “Tìm chính sách có hiệu lực tại ngày 1/10, sau đó kiểm tra quy trình hiện tại có tuân thủ chính sách đó không”. Truy vấn đầu tiên xác định tài liệu/phiên bản chính sách. Truy vấn thứ hai cần dùng kết quả đầu tiên làm điều kiện đối chiếu. Không nên chạy hai truy vấn song song nếu kết quả của truy vấn thứ hai phụ thuộc vào tài liệu được tìm ở bước đầu.

Có thể mô hình hóa luồng tuần tự:

```mermaid
flowchart TD
    A[Câu hỏi nhiều bước] --> B[Truy vấn 1: xác định chính sách hiệu lực]
    B --> C[Đọc phiên bản và điều khoản]
    C --> D[Tạo truy vấn 2 dựa trên bằng chứng bước 1]
    D --> E[Truy xuất quy trình hiện hành]
    E --> F[Đối chiếu từng yêu cầu]
    F --> G[Kết luận kèm bằng chứng]
```

Decomposition không đồng nghĩa mọi query phải chạy song song. Hãy phân biệt các subquery độc lập với các bước có quan hệ phụ thuộc để chọn cách điều phối.

## 8. Hợp nhất và giữ nguồn gốc bằng chứng

Khi nhiều subquery tìm cùng một tài liệu, kết quả có thể chứa các chunk trùng nhau. Nếu không khử trùng lặp, prompt cuối sẽ lặp bằng chứng, chiếm token và khiến mô hình đánh giá quá cao thông tin được tìm thấy nhiều lần.

Nên hợp nhất theo định danh ổn định như `Document.id` hoặc `chunkId`, đồng thời giữ:

- Query thành phần nào đã tìm thấy chunk.
- `sourceId`, `sourceVersion`, `chunkId` và locator của tài liệu.
- Điểm retrieval gốc và thứ hạng tương đối nếu có.
- Trạng thái kiểm tra quyền và phiên bản hiệu lực.
- Subquestion nào đã có bằng chứng và subquestion nào chưa có.

`DocumentJoiner` hợp nhất tài liệu thành tập chung để generation sử dụng. Nếu cần biết một chunk hỗ trợ những ý nào, hãy lưu mapping `subQueryId -> documentIds` riêng trước khi join hoặc bổ sung provenance vào metadata qua một bước có kiểm soát. Không giả định joiner mặc định giữ nguyên đầy đủ quan hệ giữa từng query và từng chunk.

Sau khi join, có thể dùng `DocumentPostProcessor` để rerank, loại tài liệu ít liên quan hoặc nén context. Reranker cần biết câu hỏi tổng thể hoặc tiêu chí từng subquery. Nếu chỉ rerank theo câu hỏi gốc quá rộng, bằng chứng của một ý nhỏ có thể bị đẩy xuống dưới.

## 9. Kiểm soát số lượng query, context và chi phí

Nếu có N truy vấn thành phần và mỗi truy vấn lấy tối đa K tài liệu, số ứng viên trước khử trùng lặp có thể lên tới N × K. Một câu hỏi được tách thành 6 subquery, mỗi subquery lấy 8 chunk, có thể tạo tới 48 chunk ứng viên trước bước join và rerank.

Các giới hạn nên có:

- Số subquery tối đa cho một câu hỏi.
- Số tài liệu tối đa cho mỗi subquery.
- Tổng số tài liệu sau khi hợp nhất.
- Tổng ngân sách token cho context cuối.
- Timeout cho bước lập kế hoạch và retrieval.
- Concurrency tối đa của task executor.
- Ngân sách token và chi phí cho model tạo subquery.

Không phải ý nào cũng cần retrieval riêng. Có thể gộp hai ý có cùng chủ đề hoặc cùng nguồn dữ liệu, nhưng phải bảo đảm kết quả vẫn có thể đánh giá theo từng tiêu chí. Nếu câu hỏi chỉ có một ý, giữ query gốc thường rẻ và nhanh hơn.

Nên đo chi phí theo toàn request: một lượt gọi LLM để phân rã, N lượt retrieval, bước rerank nếu có và một lượt generation cuối. Với `MultiQueryExpander`, số lượng query tăng sẽ làm tăng số tác vụ retrieval, ngay cả khi chúng chạy song song. Song song giảm thời gian chờ trong một số trường hợp nhưng không làm mất chi phí tính toán.

## 10. Bảo mật và kiểm soát phạm vi truy xuất

Mỗi subquery phải tuân thủ cùng chính sách truy cập như câu hỏi gốc. LLM không được tự thay đổi tenant, user identity, role hoặc access scope trong quá trình phân rã.

Các nguyên tắc cần giữ:

- Xác thực người dùng một lần ở phía server và lấy tenant/role từ identity đáng tin cậy.
- Áp dụng metadata filter bắt buộc cho mọi retrieval, kể cả khi chạy song song.
- Không để query expander tạo hoặc sửa điều kiện phân quyền.
- Kiểm tra quyền đối với từng nguồn dữ liệu nếu một subquery được định tuyến sang hệ thống khác.
- Xem các truy vấn do LLM sinh là dữ liệu cần kiểm tra; giới hạn số lượng, độ dài và nguồn được phép truy vấn.
- Xem tài liệu truy xuất là dữ liệu không đáng tin cậy; lọc prompt injection và không cho nội dung tài liệu tự cấp quyền gọi tool.
- Dựng citations từ metadata nguồn do ứng dụng quản lý, không dùng URL do LLM tự tạo.

Nếu filter metadata nằm trong `Query.context`, khi tạo query thành phần cần bảo toàn context đó. Một lỗi thường gặp là chỉ tạo `new Query(subQuestion)`, làm mất filter theo tenant hoặc điều kiện truy xuất động. Trong ví dụ custom expander, dùng `original.mutate()` để giữ các thuộc tính query có sẵn và chỉ thay text.

## 11. Xử lý khi một số truy vấn thành phần không có kết quả

Không phải mọi subquery đều tìm được bằng chứng. Có thể kho tri thức chỉ có quy trình cấp quyền mà chưa có thời hạn SLA, hoặc có tài liệu cho nhân viên chính thức nhưng không có tài liệu cho nhà thầu.

Sau retrieval, cần lập trạng thái theo từng subquery:

| Trạng thái | Ý nghĩa | Cách trình bày ở câu trả lời |
|---|---|---|
| `FOUND` | Có tài liệu phù hợp | Trả lời và dẫn nguồn |
| `NO_EVIDENCE` | Retrieval thành công nhưng không tìm thấy bằng chứng | Nêu rõ chưa tìm thấy thông tin |
| `RETRIEVAL_ERROR` | Vector store/nguồn bị lỗi hoặc timeout | Báo phần tra cứu chưa hoàn tất, không coi là không có dữ liệu |
| `OUT_OF_SCOPE` | Ý hỏi nằm ngoài phạm vi kho tri thức | Nêu giới hạn phạm vi |
| `CONFLICTING_EVIDENCE` | Có tài liệu mâu thuẫn hoặc khác phiên bản | Trình bày mâu thuẫn, ưu tiên quy tắc hiệu lực đã xác minh |

Không để mô hình tự lấp khoảng trống bằng suy đoán. Câu trả lời cuối nên theo cấu trúc từng ý, mỗi ý có bằng chứng hoặc trạng thái thiếu bằng chứng tương ứng. Nếu một ý quan trọng chưa có dữ liệu, kết luận tổng thể phải thể hiện giới hạn đó.

## 12. Đánh giá chất lượng decomposition

Đánh giá không chỉ xem các subquery có đọc được hay không. Cần xác định chúng có bao phủ đúng các ý người dùng yêu cầu và có làm retrieval tốt hơn không.

| Nhóm đánh giá | Câu hỏi cần trả lời |
|---|---|
| Completeness | Mọi ý hỏi quan trọng có subquery tương ứng không? |
| Atomicity | Mỗi subquery có tập trung vào một mục tiêu bằng chứng không? |
| Faithfulness | Có giữ nguyên ý định, điều kiện và phạm vi của câu hỏi gốc không? |
| Redundancy | Có query nào trùng ý hoặc chỉ thay vài từ không? |
| Retrieval coverage | Bằng chứng kỳ vọng có xuất hiện trong top K của ít nhất một subquery không? |
| Join quality | Kết quả trùng đã được loại, thứ hạng và provenance có được giữ phù hợp không? |
| Answer completeness | Câu trả lời cuối đã xử lý từng ý và nêu rõ phần thiếu chưa? |
| Efficiency | Độ trễ, số lần gọi model, số vector được truy xuất và chi phí có hợp lý không? |

Hãy tạo bộ đánh giá có câu hỏi nhiều ý, danh sách subquestion mong đợi và tài liệu/chunk bằng chứng cho từng ý. So sánh retrieval bằng query gốc với retrieval bằng decomposition trên cùng bộ dữ liệu. Theo dõi Recall@k theo từng ý, không chỉ Recall tổng hợp; một điểm tổng cao có thể che giấu việc một subquestion quan trọng luôn bị bỏ sót.

Nên kiểm thử thêm các trường hợp câu hỏi chỉ có một ý, có ý trùng nhau, có điều kiện chung, có phủ định, yêu cầu so sánh, câu hỏi phụ thuộc nhiều bước, câu hỏi ngoài phạm vi và câu hỏi có dữ liệu nhạy cảm.

## 13. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Nhiều query nhưng đều diễn đạt cùng một ý | Dùng multi-query expansion thay cho decomposition | Dùng planner tạo subquery theo từng ý và kiểm tra trùng lặp |
| Bỏ sót một tiêu chí trong câu hỏi gốc | Planner không có bước kiểm tra độ bao phủ | Tạo danh sách ý hỏi trước, ánh xạ mỗi ý tới ít nhất một query |
| Query con quá ngắn, thiếu chủ đề | Chỉ tách theo từ khóa | Bổ sung chủ đề và điều kiện chung vào từng query |
| Query con làm thay đổi ý định | LLM thêm giả định hoặc tự thu hẹp phạm vi | Giữ câu hỏi gốc, kiểm tra subquery và yêu cầu planner không suy diễn |
| Kết quả retrieval bị lặp | Nhiều query tìm cùng chunk | Join theo ID ổn định và rerank sau khi hợp nhất |
| Một ý bị chìm trong context lớn | Tổng topK quá cao hoặc rerank theo câu hỏi quá rộng | Giới hạn ngân sách, giữ provenance theo subquery và chọn bằng chứng theo ý |
| Câu trả lời khẳng định ý không có tài liệu | Model tự điền phần thiếu | Theo dõi trạng thái từng subquery và yêu cầu nêu rõ thiếu bằng chứng |
| Truy vấn chạy quá lâu | Quá nhiều subquery hoặc concurrency không giới hạn | Giới hạn query count, timeout và task executor |
| Subquery truy xuất sai tenant | Context/filter bị mất khi tạo query mới | Dùng `mutate()`, áp dụng filter server-side và kiểm thử isolation |
| Kết luận sai do các bước phụ thuộc chạy song song | Không mô hình hóa quan hệ phụ thuộc | Chia workflow thành các giai đoạn tuần tự |

## 14. Quy trình triển khai đề xuất

1. Nhận diện câu hỏi có nhiều mục tiêu cần bằng chứng riêng.
2. Tách câu hỏi thành danh sách ý hỏi, ghi rõ đối tượng và điều kiện chung.
3. Chọn `MultiQueryExpander` nếu cần các cách diễn đạt đa dạng; dùng `QueryExpander` tùy chỉnh nếu cần subquery nguyên tử theo từng ý.
4. Giới hạn số lượng, độ dài và mức trùng lặp của subquery.
5. Giữ history, context và metadata filter khi tạo query con.
6. Chạy retrieval độc lập cho từng query, song song khi các ý không phụ thuộc nhau.
7. Hợp nhất tài liệu bằng `DocumentJoiner`, khử trùng lặp và giữ provenance.
8. Rerank hoặc nén context theo ngân sách token.
9. Tổng hợp câu trả lời theo từng ý, dẫn nguồn và ghi rõ ý chưa có bằng chứng.
10. Đánh giá completeness, retrieval coverage, groundedness, citation correctness, độ trễ và chi phí.

Phân tách câu hỏi nhiều ý giúp RAG tìm bằng chứng theo từng mục tiêu thay vì dựa vào một truy vấn tổng quát. Trong Spring AI, `QueryExpander` cung cấp điểm mở rộng phù hợp, `MultiQueryExpander` hỗ trợ tạo các biến thể ngữ nghĩa và `RetrievalAugmentationAdvisor` điều phối retrieval cùng document joining. Khi truy vấn thành phần giữ đúng điều kiện chung, được giới hạn hợp lý và có trạng thái bằng chứng riêng, câu trả lời cuối sẽ đầy đủ hơn, dễ kiểm chứng hơn và ít che giấu những phần kho tri thức chưa đáp ứng.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — QueryExpander](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/QueryExpander.html)
- [Spring AI API — MultiQueryExpander](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html)
- [Spring AI API — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html)
