# Tùy chỉnh emptyContextPromptTemplate cho phản hồi thiếu dữ liệu

Trong Retrieval-Augmented Generation (RAG), có những câu hỏi mà kho tri thức không trả về tài liệu phù hợp. Ứng dụng cần xử lý trường hợp này rõ ràng để mô hình không tự suy đoán rồi trình bày kiến thức nền như thể đó là thông tin đã được xác minh từ tài liệu nội bộ. Spring AI cung cấp `ContextualQueryAugmenter` để kết hợp query với các `Document` đã truy xuất. Khi danh sách tài liệu rỗng, `emptyContextPromptTemplate` cho phép thay đổi chỉ dẫn được gửi tới mô hình.

`emptyContextPromptTemplate` đặc biệt hữu ích khi sản phẩm cần một cách phản hồi thống nhất, chẳng hạn thông báo chưa tìm thấy bằng chứng, đề nghị người dùng làm rõ câu hỏi hoặc hướng dẫn liên hệ bộ phận phụ trách. Tuy nhiên, template này có một hành vi cần hiểu chính xác: trong implementation chuẩn, nó được render không có tham số và được dùng khi `allowEmptyContext` là `false`. Vì vậy, đây là template tĩnh; nó không tự nhận câu hỏi gốc qua placeholder `{query}`.

## 1. Empty context trong pipeline RAG

Một luồng RAG cơ bản gồm các bước:

1. Nhận câu hỏi từ người dùng.
2. Chuyển đổi query nếu cần.
3. Truy xuất tài liệu từ vector store hoặc nguồn tìm kiếm.
4. Tinh lọc tài liệu sau truy xuất.
5. Bổ sung context vào query.
6. Gửi prompt tới chat model để tạo câu trả lời.

`ContextualQueryAugmenter` nằm ở bước bổ sung context. Khi có tài liệu, nó định dạng nội dung các `Document` và ghép với query theo prompt template thông thường. Khi không có tài liệu, nó chuyển sang nhánh empty context.

```mermaid
flowchart TD
    A[Câu hỏi người dùng] --> B[Query transformation]
    B --> C[DocumentRetriever]
    D[(Vector store / Search engine)] --> C
    C --> E[Danh sách Document]
    E --> F[Document post-processing]
    F --> G{Danh sách còn tài liệu?}
    G -->|Có| H[Contextual promptTemplate]
    G -->|Không| I[emptyContextPromptTemplate]
    H --> J[Query đã bổ sung context]
    I --> K[Query fallback]
    J --> L[Chat model]
    K --> L
    L --> M[Phản hồi]
```

Danh sách rỗng có thể xuất hiện vì không tìm thấy kết quả, metadata filter loại hết tài liệu hoặc post-processor loại tất cả kết quả. Đây là tín hiệu để ứng dụng xử lý thiếu bằng chứng. `emptyContextPromptTemplate` không phải bộ đánh giá ngữ nghĩa; nó không tự xác định một tài liệu có thực sự trả lời được câu hỏi hay không.

## 2. ContextualQueryAugmenter và emptyContextPromptTemplate

`ContextualQueryAugmenter` nằm trong package:

```java
org.springframework.ai.rag.generation.augmentation
```

Đây là implementation của `QueryAugmenter`, nhận `Query` và `List<Document>`, rồi trả về một `Query` đã được bổ sung hoặc thay bằng nội dung fallback.

Các tùy chọn builder quan trọng:

| Phương thức | Vai trò |
|---|---|
| `promptTemplate(...)` | Template dùng khi có tài liệu truy xuất |
| `emptyContextPromptTemplate(...)` | Template dùng khi danh sách tài liệu rỗng và không cho phép context rỗng |
| `allowEmptyContext(...)` | Quy định có cho phép tiếp tục với query gốc khi không có tài liệu hay không |
| `documentFormatter(...)` | Định dạng danh sách `Document` thành chuỗi context |

Mặc định, `allowEmptyContext` là `false`. Khi không có tài liệu, augmenter dùng một prompt mặc định có ý nghĩa yêu cầu mô hình lịch sự thông báo rằng câu hỏi nằm ngoài kho tri thức. Có thể thay thế nội dung đó bằng `emptyContextPromptTemplate(...)`.

### Hành vi theo allowEmptyContext

| Cấu hình | Khi `documents` rỗng | Template được sử dụng |
|---|---|---|
| `allowEmptyContext(false)` | Tạo query fallback để hướng dẫn mô hình không trả lời khi thiếu bằng chứng | `emptyContextPromptTemplate` |
| `allowEmptyContext(true)` | Trả lại query ban đầu để pipeline tiếp tục | Không sử dụng `emptyContextPromptTemplate` |

Hai cấu hình phục vụ hai chính sách sản phẩm khác nhau. Nếu ứng dụng yêu cầu câu trả lời phải có căn cứ từ kho tri thức, thường nên giữ `allowEmptyContext(false)`. Nếu sản phẩm cho phép mô hình trả lời bằng kiến thức nền khi không tìm thấy tài liệu, có thể bật `true`, nhưng cần phân biệt rõ câu trả lời đó không được hỗ trợ bởi context truy xuất.

## 3. Tạo emptyContextPromptTemplate tĩnh

Với `ContextualQueryAugmenter` chuẩn, empty context template được gọi bằng `render()` mà không truyền map biến. Vì vậy, hãy viết nội dung hoàn chỉnh, không đặt placeholder như `{query}`, `{context}` hoặc `{userName}` trong template này.

Ví dụ tạo phản hồi tiếng Việt ngắn gọn, không suy đoán:

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;

PromptTemplate emptyContextTemplate = new PromptTemplate("""
    Kho tri thức hiện không tìm thấy tài liệu phù hợp để trả lời yêu cầu.

    Hãy phản hồi ngắn gọn bằng tiếng Việt rằng hiện chưa có đủ bằng chứng
    trong nguồn dữ liệu được kết nối. Không suy đoán, không tự bổ sung thông tin
    từ kiến thức nền và không tạo số liệu, điều khoản hoặc trích dẫn.
    Nếu phù hợp, đề nghị người dùng diễn đạt lại câu hỏi hoặc cung cấp thêm
    mã tài liệu, tên quy trình hay phạm vi cần tra cứu.
    """);

QueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .emptyContextPromptTemplate(emptyContextTemplate)
    .build();
```

Trong ví dụ, template là một chỉ dẫn hoàn chỉnh. Khi retrieval trả danh sách rỗng, augmenter tạo query mới từ nội dung đã render. Chat model vẫn được gọi để tạo phản hồi dựa trên chỉ dẫn đó; `emptyContextPromptTemplate` không trực tiếp trả một chuỗi cuối cùng cho người dùng.

Nên viết thông báo đủ rõ để mô hình hiểu rằng thiếu tài liệu là giới hạn của nguồn tri thức. Tránh những chỉ dẫn mơ hồ như “hãy cố gắng trả lời tốt nhất có thể”, vì câu này có thể khuyến khích mô hình suy đoán.

## 4. Tích hợp với RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` điều phối retriever, post-processor và query augmenter. Ví dụ sau dùng vector store và một empty context template tùy chỉnh:

```java
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

QueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
    .allowEmptyContext(false)
    .emptyContextPromptTemplate(emptyContextTemplate)
    .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.72)
        .build())
    .queryAugmenter(queryAugmenter)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

`vectorStore` và `chatClient` được cấu hình ở tầng ứng dụng. `topK(5)` và `similarityThreshold(0.72)` chỉ là giá trị minh họa; cần đánh giá trên dữ liệu thực tế. Ngưỡng quá thấp có thể trả các đoạn ít liên quan, khiến danh sách không rỗng dù bằng chứng không đủ. Ngưỡng quá cao có thể làm mất tài liệu hữu ích và tăng tỷ lệ đi vào nhánh empty context.

Nếu ứng dụng có post-processor, hãy nhớ rằng empty context được xác định trên danh sách tài liệu đến augmenter. Một retriever có thể trả kết quả nhưng post-processor loại hết; khi đó nhánh empty context vẫn được sử dụng.

## 5. Phân biệt empty context với câu trả lời không có trong tài liệu

Đây là điểm quan trọng khi thiết kế chính sách phản hồi:

### Không có tài liệu nào được truy xuất

`documents.isEmpty()` là điều kiện để `ContextualQueryAugmenter` chọn `emptyContextPromptTemplate` khi `allowEmptyContext(false)`. Ví dụ, vector store không tìm thấy kết quả hoặc metadata filter loại tất cả tài liệu.

### Có tài liệu nhưng không chứa câu trả lời

Nếu danh sách có ít nhất một `Document`, augmenter dùng `promptTemplate` thông thường. Nó không tự kiểm tra xem tài liệu có trả lời câu hỏi hay chỉ cùng chủ đề. Ví dụ, câu hỏi yêu cầu thời hạn phê duyệt nhưng tài liệu trả về chỉ mô tả người có thẩm quyền phê duyệt. Đây là context không rỗng nhưng bằng chứng chưa đầy đủ.

Muốn xử lý trường hợp thứ hai, ứng dụng cần một bước đánh giá sufficiency hoặc relevance sau retrieval, chẳng hạn:

- Dùng reranker hoặc `DocumentPostProcessor` để loại các đoạn không liên quan.
- Dùng một bộ kiểm tra evidence để xác định tài liệu có chứa thông tin cần thiết hay không.
- Chia câu hỏi thành các khía cạnh và đánh giá mức độ bao phủ của từng khía cạnh.
- Đặt ngưỡng chất lượng dựa trên bộ câu hỏi đánh giá, không dựa riêng vào số lượng tài liệu.

Khi bước đánh giá loại toàn bộ tài liệu, augmenter sẽ nhận danh sách rỗng và dùng empty context template. Nếu vẫn giữ một tài liệu liên quan một phần, prompt thông thường cần hướng dẫn mô hình nêu rõ phần có bằng chứng và phần chưa thể kết luận.

## 6. Phân biệt không có kết quả với lỗi truy xuất

Không nên chuyển mọi lỗi của vector store thành danh sách rỗng. Hai tình huống có ý nghĩa khác nhau:

| Tình huống | Ý nghĩa | Hành động |
|---|---|---|
| Search thành công, không có kết quả | Kho tri thức không tìm thấy tài liệu phù hợp theo truy vấn/filter hiện tại | Có thể dùng empty context template |
| Filter hợp lệ nhưng loại hết tài liệu | Người dùng không có tài liệu trong phạm vi hoặc filter quá chặt | Giữ chính sách quyền; kiểm tra filter và thông báo thiếu bằng chứng |
| Vector store timeout/mất kết nối | Không biết kho tri thức có tài liệu hay không | Xử lý lỗi vận hành, retry hoặc trả lỗi dịch vụ |
| Embedding provider lỗi trước search | Không thể hoàn tất truy xuất | Báo lỗi pipeline, không giả định là không có dữ liệu |
| Search engine trả lỗi quyền hoặc cấu hình | Truy vấn chưa hoàn tất | Xử lý như lỗi truy xuất và ghi nhận mã lỗi |

`emptyContextPromptTemplate` xử lý nhánh danh sách rỗng; nó không phải cơ chế bắt exception. Nếu ứng dụng catch lỗi rồi trả `List.of()` mà không ghi nhận trạng thái, người dùng có thể nhận thông báo “không có dữ liệu” trong khi hệ thống thực tế đang mất kết nối. Hãy giữ trạng thái `NO_RESULTS` tách biệt với `RETRIEVAL_ERROR`.

## 7. Giới hạn của template chuẩn: không có biến query

Trong implementation chuẩn của `ContextualQueryAugmenter`, nhánh empty context gọi:

```java
return new Query(this.emptyContextPromptTemplate.render());
```

Lệnh `render()` không truyền biến vào template. Do đó, `emptyContextPromptTemplate` chuẩn không nhận `{query}` hoặc `{context}`. Nếu viết:

```java
PromptTemplate emptyTemplate = new PromptTemplate("""
    Không tìm thấy dữ liệu cho câu hỏi: {query}
    """);
```

thì `{query}` không được truyền từ query ban đầu như trong `promptTemplate` thông thường. Template empty context nên là văn bản tĩnh.

Một hệ quả khác trong source hiện tại là nhánh fallback tạo `new Query(...)` chỉ từ text. `Query` còn có `history` và `context`, nên hai phần này không được giữ trong query trả về của nhánh fallback. Hành vi có thể thay đổi theo phiên bản; hãy kiểm tra source/Javadoc của release train đang sử dụng nếu pipeline phụ thuộc vào history hoặc query context.

### Khi cần đưa câu hỏi gốc vào thông báo fallback

Nếu phản hồi cần nhắc lại nội dung câu hỏi hoặc phải giữ `history` và `context`, hãy triển khai một `QueryAugmenter` riêng. Ví dụ sau minh họa cách dùng `PromptTemplate.render(Map)` với query gốc, đồng thời dùng `query.mutate()` để bảo toàn các trường còn lại:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.generation.augmentation.QueryAugmenter;

public final class QueryAwareEmptyContextAugmenter implements QueryAugmenter {

    private final PromptTemplate emptyTemplate;
    private final QueryAugmenter delegate;

    public QueryAwareEmptyContextAugmenter(
        PromptTemplate emptyTemplate,
        PromptTemplate normalTemplate
    ) {
        this.emptyTemplate = emptyTemplate;
        this.delegate = ContextualQueryAugmenter.builder()
            .allowEmptyContext(true)
            .promptTemplate(normalTemplate)
            .build();
    }

    @Override
    public Query augment(Query query, List<Document> documents) {
        if (documents.isEmpty()) {
            String fallbackText = emptyTemplate.render(
                Map.of("query", query.text())
            );
            return query.mutate().text(fallbackText).build();
        }

        return delegate.augment(query, documents);
    }
}
```

Trong ví dụ, `emptyTemplate` có thể chứa `{query}` vì ứng dụng chủ động gọi `render(Map.of(...))`. `normalTemplate` là template cho trường hợp có tài liệu và cần các biến mà `ContextualQueryAugmenter` sử dụng, thường là `{query}` và `{context}`. `allowEmptyContext(true)` của delegate không làm thay đổi nhánh empty trong lớp tùy chỉnh vì lớp đã xử lý danh sách rỗng trước khi gọi delegate.

Đây là implementation minh họa. Trong production, cần kiểm tra `query`, `documents`, dữ liệu context và chính sách history; không đưa metadata phân quyền hoặc dữ liệu nhạy cảm vào prompt chỉ vì chúng có mặt trong `Query.context`. Nếu không cần cá nhân hóa thông báo, template tĩnh của `ContextualQueryAugmenter` đơn giản hơn và ít mã tùy chỉnh hơn.

## 8. Thiết kế nội dung fallback theo mục tiêu sản phẩm

Một template tốt cần nói rõ giới hạn dữ liệu và hành động tiếp theo. Có thể chọn cách phản hồi theo từng tình huống:

| Mục tiêu | Nội dung cần có |
|---|---|
| Kho tri thức nội bộ | Nói rõ chưa tìm thấy tài liệu phù hợp trong nguồn nội bộ |
| Hỗ trợ kỹ thuật | Yêu cầu mã lỗi, phiên bản, log hoặc bước tái hiện cần thiết |
| Tra cứu chính sách | Đề nghị tên chính sách, mã điều khoản hoặc phạm vi áp dụng |
| Tài liệu chưa cập nhật | Nêu rằng nguồn hiện tại chưa có dữ liệu; hướng dẫn gửi yêu cầu cập nhật |
| Câu hỏi ngoài phạm vi | Giải thích giới hạn phạm vi của trợ lý và chỉ hướng tới kênh phù hợp |

Ví dụ cho trợ lý tra cứu tài liệu kỹ thuật:

```java
PromptTemplate emptyContextTemplate = new PromptTemplate("""
    Hiện không có tài liệu kỹ thuật phù hợp trong kho tri thức được kết nối.

    Hãy trả lời bằng tiếng Việt, ngắn gọn và lịch sự. Nêu rõ rằng trợ lý
    chưa thể xác minh câu trả lời từ tài liệu hiện có. Không tự tạo lệnh,
    tham số cấu hình, phiên bản hoặc nguyên nhân sự cố.

    Nếu người dùng đang xử lý lỗi, hãy đề nghị cung cấp mã lỗi, phiên bản
    Spring AI/Spring Boot và đoạn log đã loại bỏ secret để tiếp tục tra cứu.
    """);
```

Ví dụ cho trợ lý tra cứu chính sách:

```java
PromptTemplate emptyContextTemplate = new PromptTemplate("""
    Kho chính sách hiện không có bằng chứng đủ phù hợp để trả lời yêu cầu.

    Hãy thông báo rằng chưa thể xác nhận điều khoản hoặc thời hạn áp dụng.
    Không suy đoán từ chính sách khác và không tạo số hiệu điều khoản.
    Đề nghị người dùng cung cấp mã chính sách, đơn vị áp dụng hoặc ngày
    hiệu lực cần tra cứu.
    """);
```

Không nên để fallback nói rằng “hệ thống không có dữ liệu” nếu chỉ biết lần truy xuất hiện tại không có kết quả. Cách diễn đạt chính xác hơn là “chưa tìm thấy tài liệu phù hợp trong nguồn được kết nối”. Điều đó tránh khẳng định quá mức về toàn bộ dữ liệu của tổ chức.

## 9. Chọn giữa từ chối, hỏi lại và chuyển hướng

Không có một thông báo fallback phù hợp với mọi loại câu hỏi. Có thể thiết kế ba hành vi:

1. **Từ chối có căn cứ:** dùng khi câu hỏi nằm ngoài phạm vi hoặc không có tài liệu để xác minh.
2. **Yêu cầu làm rõ:** dùng khi query quá mơ hồ, thiếu mã tài liệu, phiên bản hoặc đối tượng.
3. **Chuyển hướng:** dùng khi nguồn dữ liệu chưa được kết nối hoặc yêu cầu cần bộ phận khác xử lý.

Nếu cần chọn hành vi theo loại lỗi, ứng dụng nên phân loại trước khi gọi augmenter và chọn template tương ứng. `emptyContextPromptTemplate` chỉ có một template được cấu hình cho nhánh empty context; nó không tự phân tích nguyên nhân rỗng để quyết định giữa ba hành vi.

Ví dụ, danh sách rỗng do filter `tenantId` đúng nhưng người dùng không có tài liệu được chia sẻ có thể cần thông báo “không tìm thấy tài liệu trong phạm vi quyền hiện tại”. Danh sách rỗng do query thiếu mã phiên bản có thể cần yêu cầu làm rõ. Hai tình huống có thể cùng đi vào nhánh empty context, nhưng thông tin chẩn đoán cần đến từ tầng ứng dụng.

## 10. Empty prompt không phải bảo đảm từ chối tuyệt đối

`emptyContextPromptTemplate` là chỉ dẫn gửi tới chat model. Nó không phải bộ chặn thực thi và không bảo đảm mô hình luôn tuân theo nội dung prompt. Nếu yêu cầu nghiệp vụ hoặc pháp lý bắt buộc hệ thống không được trả lời khi thiếu bằng chứng, hãy thực thi quyết định đó ở tầng ứng dụng.

Có thể chọn một trong hai kiểu:

- **Model-generated fallback:** gọi LLM với empty context prompt để tạo câu từ chối tự nhiên, phù hợp với hội thoại. Cách này linh hoạt nhưng vẫn phụ thuộc hành vi mô hình.
- **Application-controlled fallback:** khi retriever trả `NO_RESULTS`, ứng dụng trả một thông báo cố định hoặc một response DTO mà không gọi LLM. Cách này có tính quyết định cao hơn và dễ kiểm toán.

Không bật `allowEmptyContext(true)` trong một luồng đòi hỏi câu trả lời phải có bằng chứng, trừ khi có một bước kiểm soát khác. Khi bật tùy chọn này, augmenter trả lại query gốc; mô hình có thể trả lời bằng kiến thức đã học dù không có tài liệu truy xuất.

## 11. Bảo mật và tránh rò rỉ dữ liệu

Empty context có thể xảy ra khi filter quyền loại hết tài liệu. Không nên bỏ filter để cố tạo kết quả. Một phản hồi thiếu dữ liệu vẫn phải tuân thủ ranh giới tenant và quyền truy cập.

Các nguyên tắc cần giữ:

- Tạo metadata filter từ danh tính đã xác thực ở server.
- Không đưa tên tài liệu, ID nội bộ hoặc đường dẫn nhạy cảm vào fallback nếu người dùng không có quyền xem.
- Không tiết lộ rằng tài liệu mật tồn tại nhưng bị chặn, trừ khi chính sách cho phép.
- Không ghi toàn bộ query hoặc context nhạy cảm vào log mặc định.
- Không biến lỗi quyền truy cập thành câu trả lời có nội dung từ tài liệu.
- Nếu cần chuyển người dùng tới bộ phận hỗ trợ, chỉ hiển thị kênh liên hệ được phép công bố.

Prompt injection trong tài liệu không phải nguyên nhân của empty context theo định nghĩa; tuy nhiên, nếu ứng dụng có bước lọc tài liệu độc hại trước augmenter, danh sách sau lọc có thể rỗng. Cần phân biệt “không có tài liệu” với “mọi tài liệu bị loại vì policy” trong telemetry nội bộ, đồng thời không tiết lộ chi tiết bảo mật cho người dùng cuối.

## 12. Kiểm thử emptyContextPromptTemplate

Nên kiểm tra trực tiếp `ContextualQueryAugmenter` với danh sách rỗng và danh sách có tài liệu, ngoài kiểm thử tích hợp với vector store.

### Test nhánh empty context

```java
@Test
void usesCustomEmptyContextPromptWhenNoDocuments() {
    PromptTemplate emptyTemplate = new PromptTemplate("""
        Không tìm thấy bằng chứng trong kho tri thức.
        Không suy đoán câu trả lời.
        """);

    QueryAugmenter augmenter = ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .emptyContextPromptTemplate(emptyTemplate)
        .build();

    Query result = augmenter.augment(
        new Query("Thời hạn phê duyệt là bao lâu?"),
        List.of()
    );

    assertThat(result.text())
        .contains("Không tìm thấy bằng chứng")
        .contains("Không suy đoán");
}
```

Test xác nhận query trả về chứa nội dung fallback. Nó không kiểm tra câu trả lời cuối của LLM; cần integration test riêng nếu muốn xác minh cách model phản hồi.

### Test allowEmptyContext(true)

```java
@Test
void keepsOriginalQueryWhenEmptyContextIsAllowed() {
    Query original = new Query("Giải thích khái niệm RAG.");

    QueryAugmenter augmenter = ContextualQueryAugmenter.builder()
        .allowEmptyContext(true)
        .emptyContextPromptTemplate(
            new PromptTemplate("Không tìm thấy tài liệu.")
        )
        .build();

    Query result = augmenter.augment(original, List.of());

    assertThat(result.text()).isEqualTo(original.text());
}
```

Test cho thấy template rỗng không được dùng khi cho phép empty context. Trong trường hợp này, query ban đầu tiếp tục đi tới generation.

### Ma trận kiểm thử cần có

| Trường hợp | Kết quả mong đợi |
|---|---|
| `documents` rỗng, `allowEmptyContext(false)` | Dùng custom empty template |
| `documents` rỗng, `allowEmptyContext(true)` | Trả query ban đầu |
| Có ít nhất một document | Dùng `promptTemplate`, không dùng empty template |
| Có document nhưng không chứa câu trả lời | Cần sufficiency check hoặc chỉ dẫn giới hạn trong prompt thường |
| Retriever ném exception | Xử lý lỗi truy xuất, không giả làm empty result |
| Metadata filter loại hết tài liệu | Empty fallback, đồng thời ghi nhận trạng thái nội bộ phù hợp |
| Template có `{query}` trong nhánh chuẩn | Kiểm tra không dùng placeholder vì `render()` không truyền biến |
| Cần giữ query history/context | Dùng custom augmenter và kiểm thử các trường sau `mutate()` |
| Bắt buộc không trả lời khi thiếu bằng chứng | Application-controlled fallback hoặc policy gate |

## 13. Quan sát và vận hành

Theo dõi empty context giúp phát hiện cả vấn đề chất lượng retrieval lẫn vấn đề dữ liệu:

| Metric | Ý nghĩa |
|---|---|
| `rag_empty_context_total` | Số request có danh sách document rỗng tại augmenter |
| `rag_no_result_rate` | Tỷ lệ search thành công nhưng không có kết quả |
| `rag_retrieval_error_total` | Số lỗi retriever, tách khỏi no-result |
| `rag_filtered_to_empty_total` | Số request bị post-filter loại hết tài liệu |
| `rag_empty_context_by_source` | Tỷ lệ rỗng theo nguồn/collection |
| `rag_empty_context_by_query_type` | Tỷ lệ rỗng theo nhóm câu hỏi |
| `rag_fallback_mode` | Model-generated hay application-controlled |
| `rag_fallback_latency` | Độ trễ của nhánh fallback |

Không log nội dung tài liệu hoặc dữ liệu cá nhân chỉ để đếm empty context. Có thể ghi correlation ID, retriever ID, filter category, số lượng kết quả và mã lỗi. Nếu lưu query để phân tích chất lượng, cần tuân thủ chính sách dữ liệu và che thông tin nhạy cảm.

Khi tỷ lệ empty context tăng, kiểm tra lần lượt:

1. Dữ liệu có được ingest và index thành công không?
2. Embedding model dùng cho query có tương thích với model index không?
3. `topK` và similarity threshold có quá chặt không?
4. Metadata filter có dùng đúng key và kiểu dữ liệu không?
5. Query transformer có làm mất thuật ngữ, mã hoặc điều kiện quan trọng không?
6. Post-processor có loại tài liệu quá mạnh không?
7. Có nguồn dữ liệu nào bị lỗi hoặc chưa cập nhật không?

Không giảm ngưỡng hoặc bỏ filter chỉ để giảm tỷ lệ empty context. Hãy xác định nguyên nhân và đo lại precision, recall cùng quyền truy cập trước khi thay đổi.

## 14. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Empty template không xuất hiện | `allowEmptyContext(true)` | Đặt `false` nếu chính sách yêu cầu fallback |
| Template vẫn hiển thị `{query}` | Dùng placeholder trong template được render không tham số | Dùng nội dung tĩnh hoặc custom `QueryAugmenter` |
| Model trả lời từ kiến thức nền khi không có tài liệu | Empty context được cho phép hoặc prompt quá lỏng | Tắt `allowEmptyContext`, hoặc trả fallback ở tầng ứng dụng |
| Có tài liệu nhưng model vẫn nói không có dữ liệu | Dùng nhầm normal `promptTemplate`, context không liên quan hoặc formatter rỗng | Kiểm tra tài liệu sau post-processing và nội dung formatter |
| Không có tài liệu do filter nhưng thông báo gây hiểu lầm | Fallback dùng câu khẳng định kho dữ liệu hoàn toàn trống | Dùng cách diễn đạt “chưa tìm thấy trong nguồn được kết nối” |
| Retriever timeout nhưng người dùng thấy thông báo không có dữ liệu | Ứng dụng nuốt exception và đổi thành list rỗng | Tách `RETRIEVAL_ERROR` khỏi `NO_RESULTS` |
| Câu hỏi gốc hoặc history không còn trong Query fallback | Implementation tạo `new Query(renderedText)` | Kiểm tra phiên bản; dùng custom augmenter với `query.mutate()` nếu cần giữ dữ liệu |
| Fallback làm lộ tên tài liệu bị chặn | Template chứa metadata nhạy cảm | Chỉ dùng thông tin được phép hiển thị và giữ filter quyền |

## 15. Quy trình triển khai đề xuất

1. Xác định chính sách sản phẩm khi retrieval không trả tài liệu: từ chối, hỏi lại hay chuyển hướng.
2. Giữ `allowEmptyContext(false)` nếu câu trả lời phải dựa trên kho tri thức.
3. Viết `PromptTemplate` tĩnh cho empty context, không dùng `{query}` hoặc `{context}` trong implementation chuẩn.
4. Gắn template bằng `.emptyContextPromptTemplate(...)` trên `ContextualQueryAugmenter.Builder`.
5. Tích hợp augmenter vào `RetrievalAugmentationAdvisor`.
6. Kiểm tra nhánh có tài liệu, không có tài liệu, filter loại hết và post-processor loại hết.
7. Tách lỗi retriever khỏi kết quả tìm kiếm rỗng.
8. Nếu cần đưa câu hỏi gốc vào fallback hoặc giữ history/context, triển khai `QueryAugmenter` tùy chỉnh và dùng `query.mutate()`.
9. Nếu phải bảo đảm từ chối tuyệt đối, thực thi fallback ở tầng ứng dụng thay vì phụ thuộc hoàn toàn vào chỉ dẫn LLM.
10. Theo dõi empty context rate, retrieval error, filter-to-empty và chất lượng retrieval.

`emptyContextPromptTemplate` giúp chuẩn hóa cách `ContextualQueryAugmenter` phản hồi khi danh sách tài liệu rỗng. Để sử dụng đúng, cần giữ `allowEmptyContext(false)`, viết template tĩnh theo hợp đồng render của implementation chuẩn và phân biệt no-result với lỗi truy xuất. Nếu cần nhắc lại câu hỏi hoặc bảo toàn history/context, hãy dùng một `QueryAugmenter` tùy chỉnh. Khi yêu cầu từ chối là bắt buộc, tầng ứng dụng cần kiểm soát quyết định đó một cách tường minh.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — ContextualQueryAugmenter](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.html)
- [Spring AI API — ContextualQueryAugmenter.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.Builder.html)
- [Spring AI API — PromptTemplate](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/prompt/PromptTemplate.html)
- [Spring AI API — Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI issue #7363 — Preserve history and context in ContextualQueryAugmenter](https://github.com/spring-projects/spring-ai/issues/7363)
- [Spring AI source — ContextualQueryAugmenter](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-rag/src/main/java/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.java)
