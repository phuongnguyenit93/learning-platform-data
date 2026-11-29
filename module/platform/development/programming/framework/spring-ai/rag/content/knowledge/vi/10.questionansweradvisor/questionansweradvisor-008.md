# Lấy tài liệu đã truy xuất từ ngữ cảnh hoặc metadata phản hồi theo API

Trong ứng dụng Retrieval-Augmented Generation (RAG) dùng Spring AI, `QuestionAnswerAdvisor` tìm các `Document` liên quan trong `VectorStore`, ghép nội dung của chúng vào prompt rồi để mô hình ngôn ngữ tạo câu trả lời. Sau khi nhận phản hồi, ứng dụng thường cần lấy lại chính các tài liệu đã được truy xuất để hiển thị nguồn, dựng citation, ghi trace, kiểm tra bằng chứng hoặc lưu lịch sử truy vấn.

Không nên phân tích chuỗi prompt để tìm lại tài liệu. `QuestionAnswerAdvisor` đã cung cấp danh sách `Document` qua API của advisor: trong `ChatClientResponse.context()` và trong metadata của `ChatResponse`. Cả hai đường đều sử dụng hằng số `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`. Hằng số này giúp tránh hardcode tên key và làm rõ rằng giá trị nhận được là danh sách `Document` mà vector store trả về.

Bài học này trình bày cách cấu hình advisor, lấy tài liệu từ hai loại response, kiểm tra kiểu dữ liệu an toàn, phân biệt danh sách tài liệu với chuỗi context trong prompt, xử lý streaming và sử dụng dữ liệu truy xuất cho citation, logging và đánh giá mà không làm lộ nội dung ngoài phạm vi quyền truy cập.

## 1. QuestionAnswerAdvisor lưu tài liệu truy xuất ở đâu?

Khi `QuestionAnswerAdvisor` chạy, nó thực hiện các bước chính:

1. Đọc câu hỏi người dùng từ request của `ChatClient`.
2. Tạo `SearchRequest` từ cấu hình advisor và câu hỏi hiện tại.
3. Áp dụng filter expression nếu request có cung cấp.
4. Gọi `VectorStore.similaritySearch(...)` để lấy các `Document` liên quan.
5. Đưa danh sách `Document` vào advisor context với key `RETRIEVED_DOCUMENTS`.
6. Ghép nội dung text của các document vào prompt tại placeholder `question_answer_context`.
7. Chuyển request đã bổ sung context đến các advisor tiếp theo và mô hình chat.
8. Khi response đi ngược qua advisor chain, đưa danh sách tài liệu truy xuất vào metadata của `ChatResponse`.

```mermaid
flowchart TD
    A[ChatClient request] --> B[QuestionAnswerAdvisor]
    B --> C[VectorStore similarity search]
    C --> D[List<Document>]
    D --> E[Advisor context: RETRIEVED_DOCUMENTS]
    D --> F[Ghép text vào question_answer_context]
    F --> G[Chat model]
    G --> H[ChatResponse]
    E --> I[ChatClientResponse.context]
    H --> J[ChatResponse metadata]
    I --> K[Ứng dụng lấy Document]
    J --> K
```

Có hai dạng dữ liệu cần phân biệt:

- **Danh sách `Document`:** các tài liệu gốc mà vector store trả về, được lưu trong advisor context và response metadata.
- **Chuỗi `question_answer_context`:** nội dung text được advisor ghép vào prompt để mô hình đọc. Chuỗi này không giữ đầy đủ cấu trúc `Document`, ID và metadata của từng phần theo cùng cách với danh sách gốc.

`QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` là key dành cho danh sách tài liệu. `question_answer_context` là placeholder trong prompt template. Không dùng hai tên này thay thế cho nhau.

## 2. Khai báo dependency và cấu hình advisor

Để dùng `QuestionAnswerAdvisor`, dự án cần dependency vector store advisor tương thích với phiên bản Spring AI đang sử dụng. Khi dự án quản lý phiên bản bằng Spring AI BOM, có thể khai báo artifact mà không tự đặt một phiên bản riêng:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
```

Package phổ biến trong dòng Spring AI 1.x là:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
```

Tên package và API cần được xác nhận theo phiên bản dependency thực tế. Không trộn artifact hoặc ví dụ của các phiên bản Spring AI khác nhau trong cùng dự án.

Có thể cấu hình advisor với `VectorStore` và một `SearchRequest` mặc định:

```java
@Bean
QuestionAnswerAdvisor questionAnswerAdvisor(VectorStore vectorStore) {
    return QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(6)
            .similarityThreshold(0.70)
            .build())
        .build();
}

@Bean
ChatClient knowledgeChatClient(
        ChatClient.Builder builder,
        QuestionAnswerAdvisor questionAnswerAdvisor) {
    return builder
        .defaultAdvisors(questionAnswerAdvisor)
        .build();
}
```

`topK` và `similarityThreshold` ở đây là giá trị minh họa. Cần đánh giá chúng với embedding model, vector store, kích thước chunk và bộ câu hỏi của ứng dụng SPRING_AI_RAG. Advisor thực hiện retrieval trong quá trình gọi `ChatClient`; danh sách kết quả chỉ có sau khi advisor đã chạy.

## 3. Cách thứ nhất: lấy Document từ ChatClientResponse.context()

`ChatClientResponse` chứa `ChatResponse` và context của quá trình thực thi advisor chain. Khi cần đọc dữ liệu do advisor tạo ra, đây là đường truy cập trực tiếp đến advisor context.

Ví dụ gọi `chatClientResponse()`:

```java
ChatClientResponse clientResponse = chatClient.prompt()
    .user(question)
    .call()
    .chatClientResponse();

Object value = clientResponse.context().get(
    QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS
);
```

Giá trị dưới key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` là danh sách `Document` được `QuestionAnswerAdvisor` truy xuất. Cách này hữu ích khi ứng dụng cần đọc context của advisor chain, đặc biệt khi có nhiều advisor cùng bổ sung dữ liệu trong một lần gọi.

### 3.1. Chuyển Object thành List<Document> an toàn

Map context có kiểu tổng quát `Map<String, Object>`. Vì vậy, khi đọc dữ liệu, nên kiểm tra kiểu trước khi ép kiểu. Một hàm tiện ích có thể dùng lại:

```java
static List<Document> getRetrievedDocuments(Map<String, Object> context) {
    Object value = context.get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);

    if (value == null) {
        return List.of();
    }

    if (!(value instanceof List<?> items)) {
        throw new IllegalStateException(
            "RETRIEVED_DOCUMENTS không phải một danh sách"
        );
    }

    List<Document> documents = new ArrayList<>();
    for (Object item : items) {
        if (!(item instanceof Document document)) {
            throw new IllegalStateException(
                "Danh sách retrieved documents chứa phần tử sai kiểu"
            );
        }
        documents.add(document);
    }

    return List.copyOf(documents);
}
```

Hàm trả về danh sách rỗng khi advisor không đặt key, ví dụ request không đi qua `QuestionAnswerAdvisor` hoặc advisor không có kết quả phù hợp với cách triển khai. Nếu key tồn tại nhưng giá trị sai kiểu, hàm báo lỗi rõ ràng để tránh che giấu thay đổi contract.

Sử dụng:

```java
ChatClientResponse clientResponse = chatClient.prompt()
    .user(question)
    .call()
    .chatClientResponse();

List<Document> documents = getRetrievedDocuments(
    clientResponse.context()
);
```

Sau bước này, ứng dụng có thể đọc `Document.getId()`, `Document.getText()` và `Document.getMetadata()` theo API của phiên bản đang dùng. Không cần đọc lại prompt đã được advisor ghép để khôi phục ID hoặc metadata.

### 3.2. Khi nào nên dùng context?

Ưu tiên `ChatClientResponse.context()` khi:

- Cần truy cập dữ liệu mà advisor đã thêm vào execution context.
- Có nhiều advisor và cần phân biệt dữ liệu theo key do từng advisor định nghĩa.
- Cần phối hợp một advisor tiếp theo để ghi trace hoặc đánh giá dựa trên context chung.
- Muốn làm việc trực tiếp với `ChatClientResponse` thay vì chỉ lấy phần metadata của chat response.

Context phản ánh quá trình thực thi advisor chain. Nó không phải lịch sử hội thoại lâu dài hoặc một kho lưu trữ bền vững. Nếu cần lưu tài liệu đã truy xuất để kiểm toán hoặc tái hiện câu trả lời, ứng dụng phải chủ động ghi lại những trường cần thiết vào hệ thống lưu trữ phù hợp.

## 4. Cách thứ hai: lấy Document từ ChatResponse.getMetadata()

Nếu ứng dụng cần `ChatResponse` để đọc nội dung model, usage hoặc metadata của phản hồi, có thể lấy danh sách tài liệu từ metadata của response.

```java
ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();

Object value = response.getMetadata().get(
    QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS
);
```

`QuestionAnswerAdvisor` sao chép danh sách tài liệu đã truy xuất vào metadata của `ChatResponse` khi response đi qua advisor. Giá trị vẫn là danh sách `Document`, không phải chuỗi text đã ghép vào prompt.

Có thể dùng lại hàm chuyển đổi an toàn bằng cách viết một overload nhận `Object`:

```java
static List<Document> getRetrievedDocuments(Object value) {
    if (value == null) {
        return List.of();
    }
    if (!(value instanceof List<?> items)) {
        throw new IllegalStateException(
            "RETRIEVED_DOCUMENTS không phải một danh sách"
        );
    }

    List<Document> result = new ArrayList<>();
    for (Object item : items) {
        if (!(item instanceof Document document)) {
            throw new IllegalStateException(
                "Phần tử trong RETRIEVED_DOCUMENTS không phải Document"
            );
        }
        result.add(document);
    }
    return List.copyOf(result);
}
```

Sau đó:

```java
List<Document> documents = getRetrievedDocuments(
    response.getMetadata().get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS)
);
```

Trong một số phiên bản, kiểu generic của `ChatResponseMetadata.get(...)` có thể cho phép gán trực tiếp sang `List<Document>`, như ví dụ trong tài liệu Spring AI. Việc kiểm tra `Object` vẫn hữu ích khi viết code dùng chung hoặc khi muốn xử lý trường hợp advisor không được cấu hình.

### 4.1. Khi nào nên dùng response metadata?

Đường này phù hợp khi phần xử lý sau model cần cả phản hồi và nguồn đã dùng:

- Tạo kết quả API gồm câu trả lời cùng danh sách citation.
- Lưu usage, model response và các document liên quan vào trace.
- Chấm điểm câu trả lời dựa trên các đoạn tài liệu đã truy xuất.
- Kiểm tra xem câu trả lời có tham chiếu đến đúng nguồn được cung cấp hay không.

Metadata của `ChatResponse` còn chứa các thông tin khác về model response, chẳng hạn model, usage hoặc thông tin nhà cung cấp tùy implementation. Không nhầm các trường đó với danh sách tài liệu của advisor. Hãy dùng đúng key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` để lấy nguồn.

## 5. So sánh hai cách truy cập

| Tiêu chí | `ChatClientResponse.context()` | `ChatResponse.getMetadata()` |
|---|---|---|
| Đối tượng nhận được | Context của advisor chain | Metadata của chat response |
| Key lấy tài liệu | `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` | `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` |
| Giá trị | `List<Document>` | `List<Document>` |
| Dùng khi | Cần dữ liệu do advisor chia sẻ trong quá trình thực thi | Cần xử lý phản hồi model và nguồn cùng nhau |
| Cách lấy từ ChatClient | `.call().chatClientResponse()` | `.call().chatResponse()` |
| Có thể lấy text model response không? | Qua `clientResponse.chatResponse()` | Có trực tiếp `ChatResponse` |

Hai đường truy cập được `QuestionAnswerAdvisor` hỗ trợ. Chọn kiểu response phù hợp với nhu cầu của phần xử lý tiếp theo. Không cần gọi `ChatClient` hai lần để lấy cả hai dạng; `ChatClientResponse` đã chứa `ChatResponse` và context. Nếu cần cả hai, gọi `.chatClientResponse()` rồi đọc `clientResponse.chatResponse()` cùng `clientResponse.context()`.

Ví dụ lấy cả câu trả lời và tài liệu từ một lần gọi:

```java
ChatClientResponse clientResponse = chatClient.prompt()
    .user(question)
    .call()
    .chatClientResponse();

ChatResponse chatResponse = clientResponse.chatResponse();
List<Document> documents = getRetrievedDocuments(
    clientResponse.context()
);
```

`ChatResponse` và `ChatClientResponse` là hai lớp response khác nhau. `ChatClientResponse` bao quanh chat response cùng advisor context; nó không phải metadata của nhà cung cấp.

## 6. Không nhầm tài liệu truy xuất với chuỗi context trong prompt

Mặc định, `QuestionAnswerAdvisor` sử dụng prompt template có hai placeholder quan trọng:

- `query`: câu hỏi người dùng.
- `question_answer_context`: nội dung context được ghép từ các `Document` truy xuất.

Ví dụ cấu trúc prompt:

```text
{query}

Context information is below:
---------------------
{question_answer_context}
---------------------

Given the context information, answer the user question.
```

Advisor thường lấy `Document.getText()` của từng document và nối chúng thành một chuỗi để điền vào `question_answer_context`. Chuỗi này phục vụ generation. Nó không phải một danh sách có cấu trúc và có thể không chứa ID, metadata, score hoặc vị trí nguồn theo cách ứng dụng cần.

Không nên dùng các cách sau để lấy tài liệu:

- Tách chuỗi prompt theo dấu phân cách rồi đoán đâu là ranh giới document.
- Tìm tiêu đề hoặc URL trong câu trả lời của mô hình rồi coi đó là nguồn chính thức.
- Đọc `question_answer_context` từ nội dung prompt và tự tạo lại ID.
- Giả định `ChatResponse.getMetadata()` của mọi model provider tự chứa tài liệu nếu không có advisor.

Hãy lấy danh sách qua `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`. Dùng text prompt để hiểu mô hình đã nhận phần context được trình bày như thế nào; dùng danh sách `Document` để xử lý nguồn và metadata.

### 6.1. Khi tùy chỉnh prompt template

Có thể cung cấp `PromptTemplate` riêng cho `QuestionAnswerAdvisor` để thay đổi cách hiển thị context. Template tùy chỉnh vẫn cần placeholder `query` và `question_answer_context` để advisor điền câu hỏi và nội dung truy xuất.

Ví dụ về nội dung template:

```text
Câu hỏi:
{query}

Các đoạn tài liệu tham khảo:
---------------------
{question_answer_context}
---------------------

Chỉ sử dụng tài liệu tham khảo làm căn cứ. Nếu thiếu bằng chứng,
hãy nêu rõ rằng chưa đủ thông tin để kết luận.
```

Tùy chỉnh template không thay đổi key lấy danh sách `Document`. Ứng dụng vẫn dùng `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` trong context hoặc response metadata. Cũng cần phân biệt `PromptTemplate` của advisor với template renderer dùng để dựng prompt ban đầu của `ChatClient`; chúng tham gia ở các bước khác nhau.

## 7. Dùng tài liệu truy xuất để tạo citation

Sau khi lấy được `List<Document>`, ứng dụng có thể ánh xạ metadata thành cấu trúc nguồn riêng cho API hoặc giao diện.

Ví dụ một DTO citation:

```java
public record SourceReference(
    String documentId,
    String title,
    String sourceUri,
    String location,
    String excerpt
) {}
```

Hàm ánh xạ:

```java
List<SourceReference> toSources(List<Document> documents) {
    return documents.stream()
        .map(document -> {
            Map<String, Object> metadata = document.getMetadata();

            return new SourceReference(
                Objects.toString(metadata.get("document_id"), null),
                Objects.toString(metadata.get("title"), "Tài liệu tham khảo"),
                Objects.toString(metadata.get("source_uri"), null),
                Objects.toString(metadata.get("page_number"), null),
                document.getText()
            );
        })
        .toList();
}
```

Đây là ví dụ ánh xạ với schema metadata do ứng dụng quy ước. Tên trường, kiểu dữ liệu và cách định vị nguồn phải khớp với dữ liệu thật đã được reader và transformer lưu. Với PDF có thể dùng số trang; HTML dùng URL và heading; spreadsheet dùng sheet cùng phạm vi dòng. Không tự tạo URI hoặc số trang nếu metadata không có.

Danh sách retrieved documents là danh sách ứng viên mà advisor dùng làm context. Không phải mọi đoạn đều hỗ trợ trực tiếp mọi nhận định trong câu trả lời. Nếu cần citation theo từng câu, ứng dụng phải kiểm tra quan hệ giữa phát biểu và bằng chứng, hoặc yêu cầu mô hình trả về mã nguồn trong một định dạng được kiểm tra. Việc tài liệu xuất hiện trong danh sách truy xuất không tự động chứng minh câu trả lời đã trích dẫn chính xác tài liệu đó.

## 8. Lọc trùng và giữ thứ tự nguồn

Một câu hỏi có thể làm vector store trả về nhiều chunk từ cùng tài liệu hoặc các chunk gần như trùng nhau. Khi hiển thị danh sách nguồn, có thể nhóm theo `document_id` hoặc `source_uri`, nhưng cần giữ liên kết tới từng chunk nếu citation cần vị trí chính xác.

Ví dụ:

```java
Map<String, List<Document>> byDocument = documents.stream()
    .collect(Collectors.groupingBy(document ->
        Objects.toString(
            document.getMetadata().get("document_id"),
            "unknown"
        ),
        LinkedHashMap::new,
        Collectors.toList()
    ));
```

`LinkedHashMap` giúp giữ thứ tự xuất hiện của key theo thứ tự stream trong ví dụ tuần tự. Nếu xử lý song song hoặc backend không bảo đảm thứ tự, cần lưu rank rõ ràng từ lớp retrieval nếu muốn hiển thị thứ hạng chính xác. Không tự sắp xếp theo tên tài liệu rồi gọi đó là thứ tự similarity.

Không loại trùng chỉ bằng cách so sánh `document_id` nếu nhiều chunk khác nhau trong cùng tài liệu chứa các bằng chứng bổ sung. Có thể nhóm nguồn ở giao diện nhưng vẫn giữ từng chunk ID và vị trí cho citation.

## 9. Xử lý trường hợp không có tài liệu hoặc thiếu metadata

Ứng dụng cần xác định rõ các trường hợp sau:

| Trường hợp | Cách xử lý |
|---|---|
| Không có key `RETRIEVED_DOCUMENTS` | Advisor không chạy hoặc context không có dữ liệu; trả danh sách rỗng và ghi nhận cấu hình nếu cần |
| Key tồn tại với danh sách rỗng | Không có document nào được truy xuất; xử lý như thiếu bằng chứng |
| Giá trị không phải `List` | Báo lỗi contract hoặc ghi nhận advisor/context không đúng kỳ vọng |
| Danh sách chứa phần tử sai kiểu | Báo lỗi rõ ràng; không ép kiểu mù quáng |
| Document thiếu `document_id` hoặc nguồn | Không tạo citation giả; đánh dấu metadata không đầy đủ |
| Document thiếu thông tin vị trí | Có thể dẫn nguồn ở cấp tài liệu nếu có URI hợp lệ; không tự tạo số trang |
| Advisor không được đăng ký | Không giả định kết quả retrieval sẽ tự xuất hiện trong response |

Một danh sách rỗng không đồng nghĩa vector database bị lỗi. Có thể truy vấn không có kết quả phù hợp do `topK`, similarity threshold hoặc filter. Nếu cần phân biệt lỗi provider với trường hợp không có bằng chứng, hãy theo dõi lỗi retrieval ở tầng vector store và trạng thái kết quả riêng.

## 10. Lấy tài liệu trong luồng streaming

Với `.stream()`, `ChatClient` có thể phát ra nhiều response trong quá trình mô hình tạo nội dung. Mỗi response trung gian không nhất thiết có đầy đủ metadata của advisor. Theo hành vi được tài liệu Spring AI mô tả, với `QuestionAnswerAdvisor`, response mang finish reason mới là response có metadata chứa danh sách tài liệu truy xuất trong luồng streaming.

Có thể bắt đầu luồng bằng:

```java
Flux<ChatClientResponse> responseStream = chatClient.prompt()
    .user(question)
    .stream()
    .chatClientResponse();
```

Khi xử lý stream, hãy:

1. Phát các phần nội dung model theo cơ chế streaming của ứng dụng.
2. Nhận diện response kết thúc theo finish reason/API của phiên bản đang dùng.
3. Đọc `context()` hoặc `chatResponse().getMetadata()` trên response kết thúc để lấy `RETRIEVED_DOCUMENTS`.
4. Hoàn tất citation và trace khi đã có response chứa metadata cần thiết.

Không nên giả định response đầu tiên của stream đã có danh sách document. Nếu giao diện cần hiển thị nguồn ngay khi bắt đầu generation, có thể thực hiện retrieval tách riêng trước khi mở luồng chat, hoặc dùng một luồng xử lý riêng để công bố trạng thái nguồn. Khi đó phải bảo đảm retrieval và generation dùng cùng câu hỏi, filter, cấu hình và snapshot dữ liệu để tránh danh sách nguồn hiển thị khác với context thực sự đã gửi cho mô hình.

## 11. Dùng dữ liệu truy xuất cho logging và đánh giá

Danh sách tài liệu là bằng chứng quan trọng để phân tích chất lượng RAG. Có thể dùng nó cho:

- **Citation:** ánh xạ mã nguồn về tài liệu, phiên bản và vị trí.
- **Trace:** ghi ID document/chunk, số lượng kết quả, thời gian retrieval và cấu hình tìm kiếm.
- **Đánh giá retrieval:** so sánh các chunk được truy xuất với tập bằng chứng chuẩn để tính Recall@K, Precision@K, MRR hoặc nDCG.
- **Đánh giá câu trả lời:** kiểm tra phát biểu quan trọng có được hỗ trợ bởi một hay nhiều document không.
- **Gỡ lỗi:** phát hiện chunk sai phiên bản, thiếu metadata, trùng lặp hoặc ngoài phạm vi truy cập.

Không nên ghi toàn bộ text tài liệu vào log mặc định. Thông tin có thể được ghi ở dạng tối thiểu như `document_id`, `chunk_id`, rank, số ký tự, phiên bản, mã nguồn và trạng thái citation. Nếu cần lưu excerpt để đánh giá, hãy áp dụng che dữ liệu, giới hạn thời gian lưu và kiểm soát quyền truy cập.

Đặc biệt, không đưa `tenant_id`, access group hoặc metadata nội bộ nhạy cảm vào response công khai chỉ vì chúng có trong `Document`. Hãy ánh xạ sang DTO được phép hiển thị và kiểm tra quyền trước khi tạo URL nguồn.

## 12. Bảo mật: nguồn truy xuất không tự quyết định quyền truy cập

`QuestionAnswerAdvisor` truy xuất tài liệu theo cấu hình `VectorStore` và filter expression. Danh sách được trả về phản ánh kết quả tìm kiếm của advisor; việc lấy được danh sách không có nghĩa ứng dụng đã xác minh mọi tài liệu có thể hiển thị cho mọi người dùng.

Các nguyên tắc cần giữ:

- Tạo filter từ danh tính và quyền đã xác thực ở phía máy chủ.
- Áp dụng filter ngay trong retrieval, trước khi nội dung được đưa vào prompt.
- Không nhận tenant hoặc access group từ client rồi dùng trực tiếp làm filter.
- Kiểm tra quyền trước khi mở URI hoặc hiển thị excerpt.
- Không ghi nội dung hạn chế vào log, trace hoặc telemetry không có cùng chính sách bảo vệ.
- Xem nội dung tài liệu là dữ liệu tham khảo không đáng tin cậy, không phải chỉ thị điều khiển mô hình.

Nếu dùng runtime filter parameter, key `QuestionAnswerAdvisor.FILTER_EXPRESSION` là key dành cho filter của advisor. Cú pháp biểu thức và khả năng hỗ trợ phụ thuộc vector store. Không trộn key filter với `RETRIEVED_DOCUMENTS`; một key điều khiển truy vấn, key còn lại chứa kết quả.

## 13. Các lỗi thường gặp và cách khắc phục

| Biểu hiện | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `context().get(...)` trả `null` | Advisor chưa chạy, không có trong chain hoặc key sai | Kiểm tra advisor được đăng ký và dùng hằng số `RETRIEVED_DOCUMENTS` |
| Metadata response không có tài liệu | Không dùng `QuestionAnswerAdvisor`, hoặc dùng response trước khi advisor hoàn tất | Kiểm tra chain và kiểu response được lấy |
| Lấy được chuỗi thay vì `List<Document>` | Đọc nhầm prompt placeholder hoặc key context khác | Dùng `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` |
| `ClassCastException` | Ép kiểu trực tiếp khi giá trị null hoặc không đúng kiểu | Kiểm tra `instanceof List<?>` và từng phần tử |
| Danh sách rỗng | Không có kết quả, filter quá chặt hoặc threshold cao | Kiểm tra search request, filter và index |
| Citation thiếu trang hoặc URI | Reader/transformer không lưu metadata vị trí | Kiểm tra schema metadata trước khi lập chỉ mục |
| Stream không có tài liệu ở chunk đầu | Metadata chỉ xuất hiện ở response kết thúc | Đọc response mang finish reason |
| Hiển thị nguồn của tenant khác | Filter hoặc bước kiểm tra quyền bị thiếu | Dừng trả nguồn, sửa access filter và kiểm thử phân tách tenant |

Khi điều tra, hãy ghi nhận phiên bản Spring AI, loại response đang lấy (`content`, `chatResponse` hay `chatClientResponse`), advisor được cấu hình, key được truy cập, số document và metadata cần thiết. Những thông tin này giúp phân biệt lỗi API, lỗi cấu hình advisor và lỗi retrieval.

## 14. Ví dụ service hoàn chỉnh: trả lời kèm danh sách nguồn

Ví dụ dưới đây kết hợp `ChatClientResponse.context()` với một DTO nguồn đơn giản. Các kiểu `AnswerWithSources` và `SourceReference` là kiểu của ứng dụng:

```java
public record AnswerWithSources(
    String answer,
    List<SourceReference> sources
) {}

public record SourceReference(
    String documentId,
    String title,
    String sourceUri,
    String location
) {}

public AnswerWithSources ask(String question) {
    ChatClientResponse clientResponse = chatClient.prompt()
        .user(question)
        .call()
        .chatClientResponse();

    List<Document> documents = getRetrievedDocuments(
        clientResponse.context()
    );

    ChatResponse chatResponse = clientResponse.chatResponse();
    String answer = chatResponse.getResult()
        .getOutput()
        .getText();

    List<SourceReference> sources = documents.stream()
        .map(document -> {
            Map<String, Object> metadata = document.getMetadata();
            return new SourceReference(
                Objects.toString(metadata.get("document_id"), null),
                Objects.toString(metadata.get("title"), "Tài liệu tham khảo"),
                Objects.toString(metadata.get("source_uri"), null),
                Objects.toString(metadata.get("page_number"), null)
            );
        })
        .toList();

    return new AnswerWithSources(answer, sources);
}
```

Đây là ví dụ minh họa luồng xử lý; getter của `ChatResponse`, kiểu metadata và schema nguồn cần được điều chỉnh theo phiên bản Spring AI cùng hợp đồng API của ứng dụng. Trong triển khai thật, cần xử lý trường hợp `chatResponse`, generation hoặc output rỗng; loại bỏ URI không hợp lệ; kiểm tra quyền truy cập; và xác minh citation có thực sự hỗ trợ câu trả lời. Không trả toàn bộ metadata nội bộ cho client.

## 15. Quy trình lựa chọn API

Khi cần lấy tài liệu đã truy xuất từ `QuestionAnswerAdvisor`, có thể dùng quy tắc sau:

1. Nếu chỉ cần chuỗi câu trả lời, `.call().content()` là đủ nhưng không trả danh sách nguồn cho phần xử lý tiếp theo.
2. Nếu cần `ChatResponse` cùng metadata của phản hồi, dùng `.call().chatResponse()` rồi đọc `getMetadata()`.
3. Nếu cần cả `ChatResponse` và dữ liệu advisor chain, dùng `.call().chatClientResponse()` rồi đọc `context()`; response này cũng chứa `chatResponse()`.
4. Luôn dùng `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` để truy cập danh sách `Document`.
5. Kiểm tra kiểu dữ liệu và trường hợp key không tồn tại trước khi xử lý.
6. Dùng metadata nguồn đã xác minh để dựng citation, không parse prompt hoặc tin URL do mô hình tự sinh.
7. Với streaming, lấy tài liệu từ response kết thúc theo semantics của phiên bản Spring AI.

## Kết luận

`QuestionAnswerAdvisor` đưa danh sách `Document` đã truy xuất vào advisor context và metadata của `ChatResponse` bằng key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`. Ứng dụng có thể lấy danh sách qua `.call().chatClientResponse().context()` hoặc `.call().chatResponse().getMetadata()`. `question_answer_context` chỉ là placeholder chứa text được ghép vào prompt, không thay thế danh sách document có cấu trúc. Khi đã lấy được tài liệu, hãy kiểm tra kiểu, metadata, quyền và vị trí nguồn trước khi dựng citation, trace hoặc đánh giá câu trả lời. Cách tiếp cận này giúp ứng dụng SPRING_AI_RAG truy vết được bằng chứng mà `QuestionAnswerAdvisor` đã cung cấp cho mô hình.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/index.html)
- [Spring AI Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API: QuestionAnswerAdvisor](https://docs.spring.io/spring-ai/docs/1.0.x/api/org/springframework/ai/chat/client/advisor/vectorstore/QuestionAnswerAdvisor.html)
