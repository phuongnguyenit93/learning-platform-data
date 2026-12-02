# Tách quyền truy xuất chỉ đọc bằng VectorStoreRetriever theo phiên bản hỗ trợ

Trong một ứng dụng Spring AI, thành phần lập chỉ mục tài liệu cần thêm, cập nhật hoặc xóa dữ liệu trong vector store. Thành phần phục vụ truy vấn RAG thường chỉ cần tìm những `Document` gần với câu hỏi. Hai nhóm chức năng này có yêu cầu quyền hạn khác nhau.

Spring AI cung cấp `VectorStoreRetriever` để biểu diễn phần API truy xuất chỉ đọc. Service chỉ cần tìm kiếm có thể phụ thuộc vào interface này thay vì toàn bộ `VectorStore`. Cách tổ chức đó giúp giới hạn các thao tác mà service nhìn thấy trong mã nguồn, giảm phụ thuộc và thể hiện rõ trách nhiệm của từng thành phần.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần hiểu rõ phiên bản Spring AI đang dùng, vì `VectorStoreRetriever` xuất hiện từ dòng 1.0.0 và có thêm một overload tìm kiếm bằng vector tự tạo trong 2.1.0.

## 1. Phân biệt VectorStore và VectorStoreRetriever

`VectorStore` là abstraction quản lý kho vector. Nó hỗ trợ thêm tài liệu, xóa tài liệu và tìm kiếm tương đồng. `VectorStoreRetriever` là interface hẹp hơn, chỉ công bố các thao tác tìm kiếm tài liệu.

| Interface | Trách nhiệm | Các thao tác chính |
|---|---|---|
| `VectorStoreRetriever` | Đọc và truy xuất tài liệu | `similaritySearch(String)`, `similaritySearch(SearchRequest)`; thêm overload nhận `float[]` từ 2.1.0 |
| `VectorStore` | Quản lý dữ liệu và truy xuất | Các thao tác truy xuất kế thừa từ `VectorStoreRetriever`, cùng `add`, `delete` và các thao tác ghi khác |

Quan hệ kế thừa trong Spring AI:

```java
@FunctionalInterface
public interface VectorStoreRetriever {

    List<Document> similaritySearch(SearchRequest request);

    default List<Document> similaritySearch(String query) {
        return similaritySearch(
            SearchRequest.builder().query(query).build()
        );
    }

    // Spring AI 2.1.0+
    default List<Document> similaritySearch(
            float[] queryEmbedding, SearchRequest request) {
        throw new UnsupportedOperationException();
    }
}

public interface VectorStore
        extends DocumentWriter, VectorStoreRetriever {

    void add(List<Document> documents);

    void delete(List<String> idList);

    void delete(Filter.Expression filterExpression);
}
```

Đây là phần API cốt lõi để minh họa quan hệ giữa hai interface; các phiên bản mới có thể bổ sung phương thức. Vì `VectorStore` kế thừa `VectorStoreRetriever`, một bean triển khai `VectorStore` cũng có thể được inject qua kiểu `VectorStoreRetriever`.

Điểm quan trọng là service nhận `VectorStoreRetriever` chỉ thấy API tìm kiếm ở kiểu khai báo. Service không thể gọi `add()` hoặc `delete()` trực tiếp trên biến này nếu không đổi kiểu tham chiếu.

## 2. Phiên bản Spring AI hỗ trợ

`VectorStoreRetriever` được đánh dấu `Since: 1.0.0` trong API chính thức. Khi dùng Spring AI 1.0.0 trở lên, có thể khai báo dependency vào interface này và inject bean `VectorStore` hiện có.

| Phiên bản Spring AI | Khả năng liên quan |
|---|---|
| Trước 1.0.0 | Chưa có interface `VectorStoreRetriever` trong API công khai; có thể tạo interface truy xuất riêng của ứng dụng làm adapter |
| 1.0.0 trở lên | Có `VectorStoreRetriever` với tìm kiếm bằng chuỗi truy vấn hoặc `SearchRequest` |
| 2.1.0 trở lên | Bổ sung `similaritySearch(float[] queryEmbedding, SearchRequest request)` để tìm kiếm bằng vector truy vấn do ứng dụng tự tạo |

Overload nhận `float[]` trong 2.1.0 có implementation mặc định ném `UnsupportedOperationException`. Mỗi vector store phải chủ động hỗ trợ phương thức này. Vì vậy, chỉ dùng nó sau khi xác nhận implementation đang triển khai có hỗ trợ; không suy luận khả năng này chỉ từ việc ứng dụng đang chạy Spring AI 2.1.x.

Với `similaritySearch(String)` hoặc `similaritySearch(SearchRequest)` có query text, vector store cần embedding model để chuyển câu hỏi thành vector truy vấn. Ứng dụng chỉ đọc vẫn cần cấu hình model, credentials và kết nối mạng tương ứng. Nếu đã tự tạo vector truy vấn, overload nhận `float[]` trong 2.1.0 có thể bỏ qua embedding model của vector store, nhưng vector truy vấn phải được tạo bởi cùng model và cùng cấu hình với vector đã lưu.

Spring AI 2.1 được xây dựng trên Spring Boot 4.2; Spring AI 2.0 được xây dựng trên Spring Boot 4.1. Khi nâng cấp, hãy chọn Spring AI BOM tương thích với dòng Spring Boot của ứng dụng và không trộn các artifact khác phiên bản. Nếu chỉ cần API truy xuất chỉ đọc thông thường, không cần nâng cấp lên 2.1 chỉ vì `VectorStoreRetriever`: interface đã có từ 1.0.0.

## 3. Inject VectorStoreRetriever vào service chỉ đọc

Khi Spring Boot đã cấu hình một bean `VectorStore`, có thể inject bean đó qua interface `VectorStoreRetriever` vì `VectorStore` là subtype của interface này.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStoreRetriever retriever;

    public KnowledgeSearchService(VectorStoreRetriever retriever) {
        this.retriever = retriever;
    }

    public List<Document> search(String question) {
        return retriever.similaritySearch(question);
    }

    public List<Document> searchAccessPolicies(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("category == 'access-control'")
            .build();

        return retriever.similaritySearch(request);
    }
}
```

Service chỉ nhận interface truy xuất và không có phương thức thêm hoặc xóa tài liệu. Bean `VectorStore` được cấu hình qua starter hoặc `@Bean` vẫn có thể được sử dụng theo kiểu này; không cần tạo thêm một database vector khác chỉ để có interface đọc.

Nếu ứng dụng có nhiều vector store, hãy dùng `@Qualifier` để chọn đúng bean:

```java
import org.springframework.beans.factory.annotation.Qualifier;

public KnowledgeSearchService(
        @Qualifier("policyVectorStore") VectorStoreRetriever retriever) {
    this.retriever = retriever;
}
```

Tên qualifier phải khớp với tên bean thực tế. Nếu có nhiều bean cùng kiểu và không chỉ định qualifier hoặc `@Primary`, Spring có thể báo lỗi không xác định được bean cần inject.

## 4. Điều chỉnh truy vấn bằng SearchRequest

`similaritySearch(String)` là cách gọi ngắn khi chỉ cần truyền câu hỏi. Khi cần điều khiển kết quả, dùng `SearchRequest`:

```java
SearchRequest request = SearchRequest.builder()
    .query("Nhân viên được cấp quyền truy cập như thế nào?")
    .topK(5)
    .similarityThreshold(0.72)
    .filterExpression("category == 'access-control'")
    .build();

List<Document> documents = retriever.similaritySearch(request);
```

Các thuộc tính thường dùng:

- `query`: văn bản được embedding để tìm các vector gần nhất.
- `topK`: số kết quả tối đa muốn nhận. Giá trị mặc định của `SearchRequest` là 4.
- `similarityThreshold`: ngưỡng tương đồng từ 0 đến 1. Giá trị mặc định là 0.0, nghĩa là chấp nhận mọi kết quả mà vector store trả về theo tiêu chí tìm kiếm của nó.
- `filterExpression`: điều kiện lọc theo metadata của `Document`, chẳng hạn `category`, `source` hoặc `department`.

Ngưỡng tương đồng và cách tính điểm có thể phụ thuộc vector store, loại khoảng cách và cấu hình index. Hãy đánh giá ngưỡng bằng tập truy vấn có nhãn thay vì mặc định rằng một giá trị như 0.7 luôn có cùng ý nghĩa trên mọi backend.

Metadata filter giúp thu hẹp tập ứng viên. Ví dụ, `category == 'access-control'` chỉ tìm trong nhóm tài liệu có metadata tương ứng. Nếu tạo filter từ dữ liệu người dùng, cần xác thực và kiểm tra giá trị đầu vào; không ghép chuỗi tùy ý vào filter expression.

### Tìm kiếm bằng vector truy vấn tự tạo từ Spring AI 2.1.0

Khi ứng dụng đã tính vector truy vấn trước, có thể dùng overload mới mà không yêu cầu vector store tự gọi embedding model:

```java
float[] queryEmbedding = embeddingModel.embed(question);

SearchRequest request = SearchRequest.builder()
    .topK(5)
    .similarityThreshold(0.70)
    .filterExpression("category == 'access-control'")
    .build();

List<Document> documents = retriever.similaritySearch(queryEmbedding, request);
```

Phương thức này bỏ qua trường query text trong `SearchRequest`; request chỉ cung cấp topK, threshold và metadata filter. Vector phải có số chiều hợp lệ, chỉ chứa giá trị hữu hạn và được tạo trong cùng không gian embedding với vector đã lập chỉ mục. Backend không hỗ trợ overload này sẽ ném `UnsupportedOperationException`.

## 5. Tách service ghi và service đọc

Một cách tổ chức phổ biến là để service lập chỉ mục phụ thuộc vào `VectorStore`, còn service truy vấn phụ thuộc vào `VectorStoreRetriever`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexer {

    private final VectorStore vectorStore;

    public KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(List<Document> documents) {
        vectorStore.add(documents);
    }

    public void deleteByIds(List<String> ids) {
        vectorStore.delete(ids);
    }
}
```

Service lập chỉ mục có API cần thiết để thêm và xóa tài liệu. `KnowledgeSearchService` ở phần trước chỉ phụ thuộc vào `VectorStoreRetriever`. Cách chia này làm rõ trách nhiệm và giúp review dễ nhận ra thành phần nào có quyền thực hiện thao tác thay đổi dữ liệu.

Trong một Spring ApplicationContext, cả hai service có thể sử dụng cùng một backend và cùng một bean `VectorStore`. Việc khai báo kiểu interface khác nhau giới hạn các phương thức mà từng service sử dụng ở thời điểm biên dịch.

## 6. Phân biệt giới hạn interface với quyền bảo mật thực tế

`VectorStoreRetriever` là ranh giới API ở tầng mã nguồn, không tự tạo ra một ranh giới bảo mật ở database. Trong triển khai thông thường, đối tượng thực tế được inject vẫn là một implementation của `VectorStore`; mã khác có thể nhận bean `VectorStore` hoặc thực hiện cast nếu có tham chiếu đến cùng đối tượng.

Nếu yêu cầu chỉ là tránh để service truy vấn gọi nhầm thao tác ghi, phụ thuộc vào `VectorStoreRetriever` là một thiết kế phù hợp. Nếu yêu cầu là tài khoản chạy truy vấn không thể thay đổi dữ liệu ngay cả khi mã ứng dụng gọi nhầm API, cần áp dụng quyền ở tầng database hoặc tách dịch vụ với credentials riêng.

Với PostgreSQL và PGvector, có thể tạo role dành cho ứng dụng truy vấn và chỉ cấp quyền `SELECT` trên bảng vector:

```sql
CREATE ROLE rag_reader LOGIN;

GRANT CONNECT ON DATABASE knowledge TO rag_reader;
GRANT USAGE ON SCHEMA public TO rag_reader;
GRANT SELECT ON TABLE public.vector_store TO rag_reader;
```

Thay database, schema và tên bảng theo cấu hình thực tế của PGvector. Cấu hình thông tin xác thực cho role bằng secret manager hoặc cơ chế xác thực do môi trường triển khai cung cấp. Role truy vấn không được là thành viên của role ghi, chủ sở hữu bảng hoặc role có quyền `INSERT`, `UPDATE`, `DELETE` hay DDL. Quản trị viên có thể cấp quyền cho bảng mới bằng default privileges nếu cần.

Trong ứng dụng chỉ đọc, schema nên được tạo trước bởi quy trình migration hoặc ứng dụng quản trị. Với PGvector, đặt `spring.ai.vectorstore.pgvector.initialize-schema: false` để ứng dụng truy vấn không cần quyền tạo extension hoặc bảng khi khởi động. Tài khoản đọc chỉ cần quyền kết nối, sử dụng schema và đọc bảng cần thiết.

Một filter metadata như `tenantId == 'tenant-a'` không tự thay thế quyền database. Giá trị tenant phải được lấy từ danh tính đã xác thực ở phía server; không tin giá trị tenant do client tự gửi. Nếu cần cách ly tenant ở mức dữ liệu, hãy kết hợp kiểm soát truy vấn với quyền database hoặc row-level security phù hợp.

## 7. Dùng retriever trong luồng RAG

Trong RAG, retriever lấy các tài liệu liên quan rồi chuyển nội dung đó cho chat model để tạo câu trả lời. Service RAG không cần thao tác quản lý dữ liệu vector:

```java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeAnswerService {

    private final VectorStoreRetriever retriever;
    private final ChatClient chatClient;

    public KnowledgeAnswerService(
            VectorStoreRetriever retriever,
            ChatClient.Builder chatClientBuilder) {
        this.retriever = retriever;
        this.chatClient = chatClientBuilder.build();
    }

    public String answer(String question) {
        List<Document> documents = retriever.similaritySearch(question);

        String context = documents.stream()
            .map(Document::getText)
            .collect(Collectors.joining("\n\n"));

        return chatClient.prompt()
            .system("Trả lời dựa trên ngữ cảnh sau. Nếu ngữ cảnh không đủ, hãy nói rõ.\n\n"
                + context)
            .user(question)
            .call()
            .content();
    }
}
```

Đây là ví dụ rút gọn cho luồng truy xuất rồi sinh câu trả lời. Ứng dụng thực tế nên giới hạn số tài liệu, kiểm tra trường hợp không có kết quả, giữ thông tin nguồn để trích dẫn và xử lý ngữ cảnh dài trước khi gửi cho chat model.

### VectorStoreRetriever và VectorStoreDocumentRetriever là hai abstraction khác nhau

Spring AI còn có `VectorStoreDocumentRetriever` trong package `org.springframework.ai.rag.retrieval.search`. Đây là một adapter thuộc RAG retrieval API, triển khai `DocumentRetriever` và cung cấp builder với `vectorStore`, `topK`, `similarityThreshold` cùng `filterExpression`.

Hai abstraction phục vụ các lớp khác nhau:

| Thành phần | Package | Vai trò |
|---|---|---|
| `VectorStoreRetriever` | `org.springframework.ai.vectorstore` | Interface lõi chỉ đọc, cung cấp `similaritySearch` |
| `VectorStoreDocumentRetriever` | `org.springframework.ai.rag.retrieval.search` | Adapter cho pipeline RAG, nhận `Query` và triển khai `DocumentRetriever` |

Nếu service chỉ cần tìm kiếm trực tiếp trong vector store, `VectorStoreRetriever` là dependency nhỏ gọn. Nếu đang xây dựng pipeline RAG theo abstraction `DocumentRetriever`, hãy cân nhắc `VectorStoreDocumentRetriever` và API của phiên bản tương ứng.

## 8. Dùng interface truy xuất riêng khi phiên bản chưa hỗ trợ

Nếu dự án đang dùng Spring AI trước 1.0.0 và chưa có `VectorStoreRetriever`, có thể tạo một interface thuộc ứng dụng để giới hạn API mà service truy vấn nhìn thấy:

```java
import java.util.List;

import org.springframework.ai.document.Document;

public interface KnowledgeRetriever {
    List<Document> search(String query);
}
```

Adapter triển khai interface này bằng API tìm kiếm của `VectorStore` trong phiên bản đang dùng:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Component;

@Component
public class VectorStoreKnowledgeRetriever implements KnowledgeRetriever {

    private final VectorStore vectorStore;

    public VectorStoreKnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Override
    public List<Document> search(String query) {
        return vectorStore.similaritySearch(query);
    }
}
```

Các service truy vấn chỉ phụ thuộc `KnowledgeRetriever`. Khi nâng cấp lên Spring AI 1.0.0 trở lên, có thể chuyển adapter sang `VectorStoreRetriever` nếu phù hợp. Cần đối chiếu chữ ký phương thức `similaritySearch` với đúng phiên bản cũ vì API vector store đã thay đổi qua các dòng phát hành.

## 9. Kiểm thử và các lỗi thường gặp

Có thể kiểm tra dependency injection bằng một Spring Boot test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class RetrieverConfigurationTest {

    @Autowired
    VectorStoreRetriever retriever;

    @Test
    void shouldExposeReadOnlyRetrieverBean() {
        assertThat(retriever).isNotNull();
    }
}
```

Test trên xác nhận Spring có thể inject bean qua interface truy xuất. Kiểm thử tích hợp nên gọi tìm kiếm trên vector store thử nghiệm để xác nhận kết nối, embedding model, metadata filter và kết quả.

| Hiện tượng | Nguyên nhân có thể gặp | Cách xử lý |
|---|---|---|
| Không tìm thấy bean `VectorStoreRetriever` | Chưa có bean `VectorStore`, thiếu starter hoặc auto-configuration chưa được kích hoạt | Kiểm tra dependency, datasource, embedding model và điều kiện auto-configuration |
| Có nhiều bean `VectorStoreRetriever` | Ứng dụng có nhiều vector store | Dùng `@Qualifier` hoặc đánh dấu bean mặc định bằng `@Primary` |
| Service đọc gọi được API ghi | Service đang inject `VectorStore` thay vì interface chỉ đọc | Đổi constructor dependency sang `VectorStoreRetriever` |
| Tài khoản đọc vẫn ghi được database | Chỉ giới hạn kiểu Java, database credentials vẫn có quyền ghi | Dùng role database chỉ có `SELECT`, kiểm tra quyền kế thừa |
| Lỗi quyền khi ứng dụng khởi động | PGvector cố khởi tạo schema bằng tài khoản đọc | Tạo schema qua migration và tắt `initialize-schema` ở ứng dụng đọc |
| `UnsupportedOperationException` khi truyền `float[]` | Vector store implementation không hỗ trợ overload mới | Dùng `similaritySearch(SearchRequest)` hoặc chọn backend hỗ trợ, sau khi xác nhận phiên bản |
| Kết quả truy xuất không đúng | Sai embedding model, metadata filter, threshold hoặc dữ liệu index | Kiểm tra cấu hình embedding, phiên bản index và tập truy vấn đánh giá |

## 10. Quy trình triển khai

1. Kiểm tra Spring AI version và xác nhận `VectorStoreRetriever` có trong API (từ 1.0.0).
2. Cấu hình một bean `VectorStore` bằng starter hoặc Java configuration.
3. Inject `VectorStoreRetriever` vào các service chỉ tìm kiếm; dùng `VectorStore` cho service lập chỉ mục và quản lý tài liệu.
4. Dùng `SearchRequest` để kiểm soát `topK`, threshold và metadata filter.
5. Nếu cần giới hạn quyền thật sự, dùng database role chỉ đọc và tách credentials khỏi tiến trình ghi.
6. Với PGvector, chuẩn bị schema bằng migration và tắt schema initialization trong ứng dụng đọc.
7. Kiểm thử injection, tìm kiếm, filter và quyền database; đánh giá chất lượng truy xuất trên tập câu hỏi đại diện.
8. Chỉ dùng overload tìm kiếm bằng vector tự tạo từ Spring AI 2.1.0 khi implementation đã xác nhận hỗ trợ.

`VectorStoreRetriever` giúp mô tả chính xác quyền truy xuất mà một service cần. Khi kết hợp interface này với quyền database phù hợp, ứng dụng có thể tách rõ luồng đọc và luồng ghi, đồng thời giảm nguy cơ một thành phần truy vấn vô tình thay đổi dữ liệu đã lập chỉ mục.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.x API – VectorStoreRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStoreRetriever.html)
- [Spring AI 2.1.x API – VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI 2.1.x API – VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Spring AI – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1.0 – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrading/spring-ai-2-1.html)
