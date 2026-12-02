# Kiểm thử thêm, tìm kiếm, lọc và xóa bằng SimpleVectorStore

Trong Spring AI, `VectorStore` cung cấp giao diện thống nhất để thêm tài liệu, tìm kiếm theo độ tương đồng ngữ nghĩa và quản lý vòng đời tài liệu đã lập chỉ mục. `SimpleVectorStore` là một implementation gọn, lưu dữ liệu trong bộ nhớ, phù hợp để học luồng xử lý, làm prototype và viết kiểm thử. Chủ đề này thuộc module **Spring AI Embeddings & Vector Store**: embedding chuyển văn bản thành vector, còn vector store lưu vector cùng nội dung và metadata để truy xuất theo ngữ nghĩa.

Bài học tập trung vào bốn thao tác có thể kiểm chứng: thêm `Document`, tìm kiếm theo câu hỏi, lọc kết quả bằng metadata và xóa tài liệu theo ID. Các ví dụ dùng API `VectorStore` để khi chuyển sang một vector store khác, phần lớn mã nghiệp vụ vẫn giữ nguyên.

## 1. Luồng dữ liệu cần kiểm thử

Một tài liệu được đưa vào vector store thường có ba phần:

- **ID**: định danh ổn định để nhận biết và xóa đúng tài liệu.
- **Text**: nội dung văn bản được dùng để tạo embedding và trả về trong kết quả.
- **Metadata**: thuộc tính có cấu trúc như tenant, loại tài liệu, trạng thái xuất bản hoặc nguồn dữ liệu; metadata hỗ trợ lọc kết quả.

Khi gọi `add`, Spring AI dùng `EmbeddingModel` để tạo embedding cho nội dung rồi lưu tài liệu cùng vector. Khi tìm kiếm, câu hỏi cũng được chuyển thành embedding. Vector store so sánh vector truy vấn với vector đã lưu, sau đó trả về tối đa `topK` tài liệu thỏa điều kiện tương đồng và bộ lọc.

```mermaid
flowchart TD
    A["Nguồn tài liệu"] --> B["Document: ID, text, metadata"]
    B --> C["EmbeddingModel"]
    C --> D["SimpleVectorStore"]
    E["Câu hỏi"] --> F["EmbeddingModel"]
    F --> G["Tìm kiếm vector"]
    D --> G
    G --> H["Lọc metadata và xếp hạng"]
    H --> I["Danh sách Document"]
    J["Danh sách ID cần xóa"] --> K["VectorStore.delete"]
    K --> D
```

Điểm cần phân biệt: tìm kiếm ngữ nghĩa trả lời câu hỏi “nội dung nào gần nghĩa với truy vấn”, còn metadata filter giới hạn tập tài liệu theo thuộc tính có cấu trúc. Hai cơ chế thường được kết hợp trong một lần tìm kiếm.

## 2. Khởi tạo SimpleVectorStore

Có thể khai báo một bean `VectorStore` và để Spring inject `EmbeddingModel` đã được cấu hình trong ứng dụng:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class VectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
```

Dùng kiểu `VectorStore` ở nơi tiêu thụ giúp mã dịch vụ ít phụ thuộc implementation cụ thể. `SimpleVectorStore` vẫn có thể được chọn trong cấu hình ứng dụng hoặc cấu hình kiểm thử.

Implementation này giữ dữ liệu trong bộ nhớ của tiến trình và thường phù hợp với tập dữ liệu nhỏ, ví dụ minh họa hoặc kiểm thử. Khi ứng dụng khởi động lại, không nên giả định dữ liệu trong bộ nhớ vẫn còn. Với dữ liệu cần lưu bền vững, nhiều tiến trình truy cập hoặc vận hành ở quy mô lớn, hãy chọn vector store có cơ chế lưu trữ phù hợp, chẳng hạn PGvector trong hệ sinh thái Spring AI.

## 3. Thêm tài liệu bằng add

Tạo `Document` với ID rõ ràng và metadata có kiểu dữ liệu nhất quán:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeIndexer {

    private final VectorStore vectorStore;

    KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexGuides() {
        List<Document> documents = List.of(
            new Document(
                "kb-001",
                "Spring AI hỗ trợ tạo embedding và lưu vector để tìm kiếm ngữ nghĩa.",
                Map.of(
                    "tenantId", "tenant-a",
                    "category", "guide",
                    "status", "PUBLISHED"
                )
            ),
            new Document(
                "kb-002",
                "PGvector lưu vector trong PostgreSQL và hỗ trợ truy vấn tương đồng.",
                Map.of(
                    "tenantId", "tenant-a",
                    "category", "database",
                    "status", "PUBLISHED"
                )
            ),
            new Document(
                "kb-003",
                "Tài liệu nội bộ của tenant khác về quy trình vận hành.",
                Map.of(
                    "tenantId", "tenant-b",
                    "category", "guide",
                    "status", "PUBLISHED"
                )
            )
        );

        vectorStore.add(documents);
    }
}
```

`add` nhận một danh sách tài liệu. Spring AI tạo embedding cho nội dung trước khi implementation lưu chúng. Vì vậy, lỗi khi gọi embedding model, sai cấu hình thông tin xác thực hoặc giới hạn từ dịch vụ embedding cũng có thể khiến bước thêm tài liệu thất bại; kiểm thử tích hợp cần quan sát cả những lỗi này.

Hãy duy trì ID ổn định cho cùng một tài liệu nguồn. ID giúp đối chiếu bản ghi giữa hệ thống quản lý nội dung và vector store, hỗ trợ cập nhật hoặc xóa đúng mục. Nếu mỗi lần lập chỉ mục lại sinh ID ngẫu nhiên, dữ liệu cũ có thể tồn tại song song với dữ liệu mới và làm kết quả tìm kiếm lặp nội dung.

Metadata nên được thiết kế có chủ đích. Tên trường và kiểu giá trị phải nhất quán giữa lúc thêm tài liệu và lúc tạo filter. Ví dụ, `tenantId` là chuỗi thì biểu thức lọc phải so sánh với chuỗi; trường `status` cũng nên dùng một tập giá trị thống nhất như `DRAFT` và `PUBLISHED`.

## 4. Tìm kiếm theo độ tương đồng

Cách đơn giản nhất là gọi `similaritySearch` với một `SearchRequest`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeSearchService {

    private final VectorStore vectorStore;

    KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.65)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Hai tham số ảnh hưởng trực tiếp đến kết quả:

- `topK(5)` giới hạn số tài liệu được trả về tối đa là năm.
- `similarityThreshold(0.65)` đặt ngưỡng tương đồng tối thiểu theo cách implementation đánh giá điểm tương đồng.

Giá trị ngưỡng trong ví dụ chỉ để minh họa. Không có một ngưỡng phù hợp cho mọi embedding model và mọi miền dữ liệu. Ngưỡng quá thấp có thể đưa vào nhiều tài liệu ít liên quan; ngưỡng quá cao có thể loại bỏ cả tài liệu hữu ích. Hãy chọn ngưỡng bằng tập câu hỏi kiểm thử đại diện, sau đó đánh giá precision, recall hoặc mức hữu ích của kết quả theo tiêu chí ứng dụng.

Khi kiểm tra kết quả, đừng chỉ xác nhận danh sách không rỗng. Hãy kiểm tra ID tài liệu mong đợi, số lượng không vượt quá `topK`, nội dung có liên quan và hành vi khi truy vấn không có kết quả phù hợp. Nếu thứ tự kết quả quan trọng, hãy kiểm tra tài liệu liên quan nhất xuất hiện trước trong bộ dữ liệu kiểm thử có embedding xác định.

## 5. Lọc kết quả bằng metadata

Có thể kết hợp truy vấn ngữ nghĩa với biểu thức lọc metadata trong `SearchRequest`. Ví dụ sau chỉ tìm trong tài liệu thuộc `tenant-a`:

```java
List<Document> searchTenantGuides(String question) {
    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .similarityThreshold(0.60)
        .filterExpression("tenantId == 'tenant-a'")
        .build();

    return vectorStore.similaritySearch(request);
}
```

Có thể lọc theo nhiều trường, chẳng hạn chỉ lấy tài liệu đã xuất bản thuộc một nhóm nội dung:

```java
SearchRequest request = SearchRequest.builder()
    .query("Cách tìm kiếm tài liệu bằng embedding")
    .topK(5)
    .filterExpression(
        "tenantId == 'tenant-a' && status == 'PUBLISHED'"
    )
    .build();
```

Biểu thức phải tham chiếu đúng tên trường metadata đã lưu. Chuỗi được đặt trong dấu nháy đơn; giá trị số được biểu diễn theo cú pháp số của filter. Cần kiểm thử cả trường hợp metadata bị thiếu, sai kiểu hoặc có giá trị ngoài tập dự kiến, vì các trường hợp đó có thể làm tài liệu không khớp filter.

Trong ứng dụng nhiều tenant, filter tenant phải được áp dụng ở tầng dịch vụ dựa trên danh tính đã xác thực. Không lấy nguyên biểu thức filter từ request của trình duyệt và không cho phép người gọi tự chọn tenant tùy ý. Metadata filter giúp thu hẹp kết quả tìm kiếm, nhưng bản thân nó không thay thế cơ chế phân quyền. Nếu một đường gọi khác có thể truy vấn vector store mà bỏ qua filter, dữ liệu vẫn có nguy cơ bị lộ.

Khi giá trị filter đến từ đầu vào động, tránh nối trực tiếp chuỗi request vào biểu thức. Hãy kiểm tra giá trị theo miền hợp lệ hoặc dùng API biểu thức filter có kiểu của phiên bản Spring AI đang sử dụng. Điều này giúp tránh lỗi cú pháp và ngăn dữ liệu đầu vào làm thay đổi ý nghĩa điều kiện lọc.

## 6. Xóa tài liệu theo ID

Khi tài liệu nguồn bị gỡ bỏ hoặc cần lập chỉ mục lại, có thể xóa các ID tương ứng khỏi vector store:

```java
void removeDocuments(List<String> documentIds) {
    if (documentIds == null || documentIds.isEmpty()) {
        return;
    }

    vectorStore.delete(documentIds);
}
```

Ví dụ xóa một tài liệu:

```java
vectorStore.delete(List.of("kb-001"));
```

API nhận danh sách ID nên có thể xóa theo lô. Ở tầng nghiệp vụ, cần xác định rõ danh sách ID đến từ đâu và kiểm tra quyền của người yêu cầu trước khi gọi thao tác xóa. Nếu vector store trả về trạng thái xóa theo kiểu kết quả tùy chọn ở phiên bản đang dùng, hãy xử lý kết quả đó theo hợp đồng API thay vì mặc định mọi yêu cầu đều thành công.

Xóa khỏi vector store không tự động xóa bản ghi ở cơ sở dữ liệu nguồn, kho tệp hoặc hệ thống quản lý nội dung. Nếu nguồn dữ liệu vẫn còn và một tiến trình đồng bộ tiếp tục chạy, tài liệu có thể được thêm trở lại. Một quy trình gỡ bỏ hoàn chỉnh cần cập nhật nguồn dữ liệu, xóa hoặc đánh dấu bản ghi trong chỉ mục, rồi xác minh rằng truy vấn không còn trả về tài liệu đó.

## 7. Kiểm thử thêm, tìm kiếm, lọc và xóa

Nên kiểm thử hành vi qua giao diện `VectorStore`, đồng thời tạo một instance `SimpleVectorStore` mới cho mỗi bài kiểm thử để tránh dữ liệu từ test trước ảnh hưởng test sau. Với unit test, có thể cung cấp một `EmbeddingModel` giả có kết quả xác định và không gọi dịch vụ bên ngoài. Embedding giả phải trả vector có cùng số chiều cho tài liệu và truy vấn, đồng thời tạo được các quan hệ gần/xa phù hợp với tình huống đang kiểm tra.

Ví dụ kiểm thử filter bằng JUnit và AssertJ, giả sử fixture đã thêm tài liệu của hai tenant vào vector store:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SimpleVectorStoreFilterTest {

    @Autowired
    private EmbeddingModel embeddingModel;

    private VectorStore vectorStore;

    @BeforeEach
    void setUp() {
        vectorStore = SimpleVectorStore.builder(embeddingModel).build();
        vectorStore.add(List.of(
            new Document(
                "kb-001",
                "Spring AI hỗ trợ tìm kiếm vector.",
                Map.of("tenantId", "tenant-a")
            ),
            new Document(
                "kb-003",
                "Tài liệu vận hành của tenant khác.",
                Map.of("tenantId", "tenant-b")
            )
        ));
    }

    @Test
    void returnsOnlyDocumentsForRequestedTenant() {
        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("Spring AI và vector")
                .topK(10)
                .similarityThreshold(0.0)
                .filterExpression("tenantId == 'tenant-a'")
                .build()
        );

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(document ->
            assertThat(document.getMetadata().get("tenantId"))
                .isEqualTo("tenant-a")
        );
    }
}
```

Trong test profile, hãy đăng ký một `EmbeddingModel` giả có kết quả xác định để ví dụ không gọi dịch vụ bên ngoài. Mỗi lần chạy `setUp` tạo một store mới và thêm tối thiểu một tài liệu thuộc `tenant-a`, một tài liệu thuộc `tenant-b`. Việc kiểm tra từng kết quả bảo đảm filter thực sự giới hạn dữ liệu, thay vì chỉ kiểm tra truy vấn có trả về một tài liệu bất kỳ.

Kiểm thử xóa nên xác minh trạng thái sau thao tác:

```java
@Test
void removesDocumentById() {
    vectorStore.delete(List.of("kb-001"));

    List<Document> remaining = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("Spring AI embedding vector store")
            .topK(10)
            .similarityThreshold(0.0)
            .build()
    );

    assertThat(remaining)
        .noneMatch(document -> document.getId().equals("kb-001"));
}
```

Để kiểm thử đầy đủ vòng đời, hãy bổ sung các tình huống sau:

| Tình huống | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Thêm một tài liệu | Gọi `add` với một `Document` có ID xác định | Tìm kiếm có thể trả về tài liệu đó |
| Thêm nhiều tài liệu | Gọi `add` với danh sách nhiều phần tử | Các tài liệu hợp lệ đều được lập chỉ mục |
| Tìm kiếm | Truy vấn nội dung gần nghĩa với tài liệu đã thêm | Tài liệu phù hợp xuất hiện trong giới hạn `topK` |
| Ngưỡng tương đồng | So sánh truy vấn phù hợp và truy vấn không liên quan | Tài liệu dưới ngưỡng bị loại |
| Lọc metadata | Dùng filter theo tenant hoặc trạng thái | Mọi kết quả đều thỏa điều kiện filter |
| Xóa theo ID | Xóa một ID rồi tìm kiếm lại | ID đã xóa không còn trong kết quả |
| Xóa theo lô | Xóa nhiều ID trong một lần gọi | Không còn tài liệu thuộc các ID đã xóa |
| Metadata không hợp lệ | Thử thiếu trường hoặc sai kiểu dữ liệu | Hành vi được xác định và xử lý rõ ràng |

Trong kiểm thử tích hợp, có thể dùng embedding model thật để xác nhận cấu hình Spring, kết nối nhà cung cấp embedding và quá trình lập chỉ mục hoạt động cùng nhau. Tuy nhiên, test phụ thuộc mạng hoặc dịch vụ tính phí nên được tách khỏi unit test chạy thường xuyên. Bộ test dùng embedding giả giúp kiểm tra logic thêm, tìm kiếm, filter và delete nhanh, ổn định; test tích hợp xác nhận khả năng kết nối với hạ tầng thật.

## 8. Lỗi thường gặp và cách xử lý

**Tài liệu đã thêm nhưng không tìm thấy.** Kiểm tra embedding model có được inject đúng không, nội dung có được thêm thành công không, ngưỡng tương đồng có quá cao không và truy vấn có cùng ngữ cảnh ngôn ngữ với tài liệu không. Trong test, dùng embedding giả xác định để phân biệt lỗi logic với biến động từ mô hình thật.

**Filter luôn trả về danh sách rỗng.** Đối chiếu chính xác tên metadata, kiểu dữ liệu, chữ hoa/chữ thường và giá trị thực tế khi thêm tài liệu. Kiểm tra cú pháp biểu thức filter bằng một trường hợp đơn giản trước khi ghép nhiều điều kiện.

**Kết quả chứa tài liệu thuộc tenant khác.** Xác minh filter được gắn vào mọi đường tìm kiếm, tenant được lấy từ ngữ cảnh xác thực và không có API nào cho phép bỏ qua lớp dịch vụ áp dụng phân quyền. Viết kiểm thử khẳng định mọi kết quả đều thuộc tenant hiện tại.

**Xóa xong nhưng tài liệu xuất hiện lại.** Kiểm tra tiến trình đồng bộ, nguồn dữ liệu gốc và tác vụ lập chỉ mục định kỳ. Xóa vector chỉ xử lý bản sao trong vector store; nguồn còn tồn tại có thể được lập chỉ mục trở lại.

**Kết quả thay đổi sau khi đổi embedding model.** Vector của tài liệu và vector truy vấn phải được tạo trong cùng không gian embedding, tương thích về model và số chiều. Khi thay model, cần lập chỉ mục lại dữ liệu bằng model mới thay vì so sánh vector được tạo từ các không gian khác nhau.

**Bộ nhớ tăng theo thời gian.** SimpleVectorStore giữ dữ liệu trong bộ nhớ và phù hợp với dữ liệu nhỏ. Nếu số lượng tài liệu tăng liên tục, cần đo mức sử dụng bộ nhớ và thời gian tìm kiếm; khi vượt giới hạn vận hành, chuyển sang vector store chuyên dụng có khả năng lưu trữ và mở rộng phù hợp.

## 9. Quy trình thực hành đề xuất

Có thể hoàn thành bài thực hành theo trình tự sau:

1. Cấu hình `EmbeddingModel` và khai báo bean `SimpleVectorStore`.
2. Tạo ít nhất ba `Document` có ID khác nhau, trong đó có hai tenant và nhiều giá trị category.
3. Gọi `add`, sau đó tìm kiếm bằng một câu hỏi diễn đạt lại nội dung tài liệu.
4. Thay đổi `topK` và `similarityThreshold` để quan sát số lượng, mức liên quan của kết quả.
5. Thêm filter theo `tenantId`, rồi xác nhận mọi kết quả đều thuộc tenant được yêu cầu.
6. Xóa một ID và tìm kiếm lại; tiếp tục thử xóa nhiều ID trong cùng một lần gọi.
7. Chạy lại các test với một store mới để bảo đảm kết quả không phụ thuộc trạng thái từ lần chạy trước.

Khi hoàn thành, người học cần giải thích được vai trò của ID, text và metadata trong `Document`; mô tả cách `add` và `similaritySearch` phối hợp với `EmbeddingModel`; phân biệt `topK`, ngưỡng tương đồng và metadata filter; đồng thời xác minh được thao tác xóa bằng cách tìm kiếm lại. Đây là nền tảng để chuyển từ `SimpleVectorStore` sang các vector store bền vững như PGvector và tiếp tục đánh giá chất lượng truy xuất trong ứng dụng Spring AI.

