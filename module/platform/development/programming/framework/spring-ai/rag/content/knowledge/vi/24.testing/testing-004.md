# Kiểm thử retriever giả lập với tập Document xác định

Retriever là thành phần biến câu hỏi thành danh sách tài liệu có thể dùng làm bằng chứng cho câu trả lời RAG. Nếu mỗi lần kiểm thử đều gọi vector database thật, kết quả có thể thay đổi theo dữ liệu index, embedding provider, cấu hình metric, độ trễ hoặc trạng thái môi trường. Điều đó làm unit test khó lặp lại và khó xác định nguyên nhân khi thất bại.

Một cách kiểm thử ổn định là tạo trước một tập `Document` xác định rồi dùng mock hoặc fake để trả đúng tập đó theo từng kịch bản. Test có thể xác nhận ứng dụng gọi retriever với truy vấn phù hợp, xử lý đúng danh sách kết quả, giữ metadata và không đưa tài liệu ngoài phạm vi vào context. Với Spring AI, có thể mock `VectorStore` để kiểm tra `VectorStoreDocumentRetriever`, hoặc mock `DocumentRetriever` để tập trung kiểm thử service phía trên.

Test giả lập kiểm tra hợp đồng và luồng xử lý của ứng dụng. Nó không chứng minh embedding, similarity metric hay thuật toán tìm kiếm của backend vector hoạt động đúng. Những hành vi đó cần integration test riêng với vector store thật và dữ liệu kiểm thử được kiểm soát.

## Phạm vi cần kiểm thử

Trong Spring AI RAG, luồng retrieval thường có các bước:

1. Nhận câu hỏi hoặc `Query` từ tầng ứng dụng.
2. Chuyển truy vấn thành yêu cầu tìm kiếm cho `VectorStore`.
3. Áp dụng `topK`, similarity threshold và metadata filter.
4. Nhận danh sách `Document`.
5. Kiểm tra kết quả, metadata và quyền truy cập.
6. Chuyển tài liệu hợp lệ sang bước dựng context hoặc post-processing.

Nên chia test theo trách nhiệm:

| Loại test | Thành phần được kiểm tra | Có cần vector database thật? |
|---|---|---|
| Unit test `VectorStoreDocumentRetriever` | Cách retriever tạo search request và chuyển kết quả từ `VectorStore` | Không; mock `VectorStore` |
| Unit test service dùng retriever | Cách ứng dụng xử lý danh sách `Document`, rỗng, trùng, metadata và context | Không; mock `DocumentRetriever` hoặc dùng fake |
| Integration test adapter | Cách adapter gọi backend, lưu vector, filter metadata và trả kết quả | Có |
| Evaluation test | Chất lượng retrieval trên tập query/document có nhãn | Thường cần index thử nghiệm cố định |

Không nên dùng một test duy nhất để kết luận toàn bộ pipeline RAG hoạt động đúng. Mock ở ranh giới phù hợp giúp xác định lỗi thuộc tầng nào.

## Tạo tập Document fixture xác định

Fixture là dữ liệu kiểm thử được tạo trực tiếp trong mã nguồn hoặc tệp test resource. Một fixture tốt có ID ổn định, nội dung dễ nhận biết và metadata đủ để kiểm tra kết quả.

Ví dụ ba tài liệu:

| ID | Nội dung | Metadata đáng chú ý |
|---|---|---|
| `chunk-mfa-01` | Tài khoản quản trị phải bật MFA trước khi truy cập production. | `sourceId=policy-access-v3`, `section=4.2`, `tenantId=tenant-a` |
| `chunk-mfa-02` | Tài khoản dịch vụ có thể được miễn MFA nếu đáp ứng điều kiện phê duyệt. | `sourceId=policy-access-v3`, `section=4.3`, `tenantId=tenant-a` |
| `chunk-audit-01` | Nhóm kiểm toán kiểm tra tỷ lệ tài khoản quản trị đã bật MFA mỗi tháng. | `sourceId=audit-procedure-v2`, `section=7.1`, `tenantId=tenant-a` |

Dùng constructor `Document` với ID, text và metadata giúp test không phụ thuộc vào ID tự sinh:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

final class RetrievalFixtures {

    private RetrievalFixtures() {}

    static List<Document> mfaDocuments() {
        return List.of(
                new Document(
                        "chunk-mfa-01",
                        "Tài khoản quản trị phải bật MFA trước khi truy cập production.",
                        Map.of(
                                "sourceId", "policy-access-v3",
                                "section", "4.2",
                                "tenantId", "tenant-a",
                                "language", "vi")),
                new Document(
                        "chunk-mfa-02",
                        "Tài khoản dịch vụ có thể được miễn MFA nếu đáp ứng điều kiện phê duyệt.",
                        Map.of(
                                "sourceId", "policy-access-v3",
                                "section", "4.3",
                                "tenantId", "tenant-a",
                                "language", "vi")),
                new Document(
                        "chunk-audit-01",
                        "Nhóm kiểm toán kiểm tra tỷ lệ tài khoản quản trị đã bật MFA mỗi tháng.",
                        Map.of(
                                "sourceId", "audit-procedure-v2",
                                "section", "7.1",
                                "tenantId", "tenant-a",
                                "language", "vi"))
        );
    }
}
~~~

Fixture nên đủ nhỏ để người đọc hiểu ngay mỗi tài liệu đại diện cho điều gì. Tránh dùng dữ liệu ngẫu nhiên hoặc gọi LLM để tạo nội dung trong lúc test, vì kết quả sẽ khó tái lập. Với các trường hợp đặc biệt, tạo fixture riêng thay vì sửa chung dữ liệu của nhiều test.

### Những thuộc tính cần cố định

- ID của từng `Document`.
- Text và ngôn ngữ.
- `sourceId`, phiên bản, section/page hoặc citation anchor.
- Tenant và metadata phân quyền cần kiểm tra.
- Thứ tự danh sách kết quả khi thứ tự là một phần hợp đồng.
- Trường hợp danh sách rỗng, thiếu metadata hoặc dữ liệu bất thường.

Không cần thêm vector embedding giả vào metadata nếu test chỉ kiểm tra việc truyền `Document`. Nếu đang kiểm thử thuật toán similarity do ứng dụng tự viết, hãy tạo vector số cố định và kiểm thử riêng.

## Mock VectorStore để kiểm thử VectorStoreDocumentRetriever

Spring AI cung cấp `VectorStoreDocumentRetriever` để dùng `VectorStore` làm nguồn lấy `Document`. Có thể mock `VectorStore.similaritySearch(SearchRequest)` bằng Mockito để trả một danh sách fixture đã xác định.

Ví dụ dưới đây dùng JUnit 5, Mockito và AssertJ. Các thư viện test này thường được cung cấp qua `spring-boot-starter-test` trong dự án Spring Boot:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

@ExtendWith(MockitoExtension.class)
class VectorStoreDocumentRetrieverTest {

    @Mock
    private VectorStore vectorStore;

    @Test
    void shouldReturnTheDocumentsProvidedByVectorStore() {
        List<Document> fixture = RetrievalFixtures.mfaDocuments();
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
                .thenReturn(fixture);

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(3)
                .similarityThreshold(0.65)
                .build();

        List<Document> actual = retriever.retrieve(
                new Query("Điều kiện MFA cho tài khoản quản trị là gì?"));

        assertThat(actual)
                .extracting(Document::getId)
                .containsExactly(
                        "chunk-mfa-01",
                        "chunk-mfa-02",
                        "chunk-audit-01");

        assertThat(actual.get(0).getMetadata())
                .containsEntry("sourceId", "policy-access-v3")
                .containsEntry("section", "4.2")
                .containsEntry("tenantId", "tenant-a");

        verify(vectorStore).similaritySearch(any(SearchRequest.class));
    }

    @Test
    void shouldBuildSearchRequestFromTheIncomingQueryAndSettings() {
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
                .thenReturn(List.of());

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(4)
                .similarityThreshold(0.72)
                .build();

        String queryText = "Cách kiểm tra tuân thủ MFA?";
        retriever.retrieve(new Query(queryText));

        ArgumentCaptor<SearchRequest> captor =
                ArgumentCaptor.forClass(SearchRequest.class);
        verify(vectorStore).similaritySearch(captor.capture());

        SearchRequest request = captor.getValue();
        assertThat(request.getQuery()).isEqualTo(queryText);
        assertThat(request.getTopK()).isEqualTo(4);
        assertThat(request.getSimilarityThreshold()).isEqualTo(0.72);
    }

    @Test
    void shouldReturnAnEmptyListWhenVectorStoreHasNoMatches() {
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
                .thenReturn(List.of());

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(5)
                .similarityThreshold(0.7)
                .build();

        List<Document> actual = retriever.retrieve(
                new Query("Chính sách không tồn tại trong fixture"));

        assertThat(actual).isEmpty();
    }
}
~~~

Test thứ nhất kiểm tra retriever trả lại đúng các `Document` do vector store giả lập cung cấp và metadata còn nguyên. Test thứ hai dùng `ArgumentCaptor` để kiểm tra nội dung query, `topK` và threshold mà retriever chuyển xuống `VectorStore`. Test thứ ba xác nhận trường hợp không có kết quả được xử lý như danh sách rỗng.

Tên package, builder và getter cần khớp phiên bản Spring AI trong dự án. Ở các phiên bản khác nhau, API có thể thay đổi; hãy điều chỉnh import hoặc cách tạo retriever theo dependency thực tế. Mục tiêu của test vẫn giữ nguyên: mock đúng ranh giới `VectorStore`, cố định đầu vào/đầu ra và kiểm tra search request được tạo.

### Giới hạn của test dùng mock VectorStore

Trong ví dụ trên, Mockito trả về fixture bất kể search request có `topK` hay threshold nào. Do đó:

- Test chứng minh retriever đã chuyển query và cấu hình đúng.
- Test chứng minh ứng dụng xử lý đúng các `Document` trả về.
- Test không chứng minh backend thật lọc threshold chính xác.
- Test không chứng minh embedding gần nghĩa sẽ được xếp hạng đúng.
- Test không chứng minh metadata filter được thực thi đúng trong database.

Không nên viết assertion rằng tài liệu dưới threshold bị loại nếu mock luôn trả danh sách cố định. Muốn kiểm tra hành vi đó, hãy dùng fake có logic rõ ràng hoặc integration test với backend.

## Mock DocumentRetriever để kiểm thử service phía trên

Nhiều ứng dụng không gọi `VectorStoreDocumentRetriever` trực tiếp ở mọi nơi. Service nghiệp vụ thường phụ thuộc vào abstraction `DocumentRetriever`. Khi kiểm thử service, mock abstraction này để tập trung vào logic của service và không kéo chi tiết vector store vào test.

Ví dụ service dựng context:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.DocumentRetriever;

public class EvidenceContextService {

    private final DocumentRetriever retriever;

    public EvidenceContextService(DocumentRetriever retriever) {
        this.retriever = retriever;
    }

    public List<Document> findEvidence(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        return retriever.retrieve(new Query(question));
    }
}
~~~

Test service với fixture cố định:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.argThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.DocumentRetriever;

@ExtendWith(MockitoExtension.class)
class EvidenceContextServiceTest {

    @Mock
    private DocumentRetriever retriever;

    @Test
    void shouldPassTheQuestionAndReturnRetrievedEvidence() {
        List<Document> fixture = RetrievalFixtures.mfaDocuments();
        when(retriever.retrieve(any(Query.class))).thenReturn(fixture);

        var service = new EvidenceContextService(retriever);
        List<Document> actual = service.findEvidence(
                "Điều kiện miễn MFA cho tài khoản dịch vụ?");

        assertThat(actual)
                .extracting(Document::getId)
                .containsExactly(
                        "chunk-mfa-01",
                        "chunk-mfa-02",
                        "chunk-audit-01");

        verify(retriever).retrieve(argThat(
                query -> query.text().equals(
                        "Điều kiện miễn MFA cho tài khoản dịch vụ?")));
    }
}
~~~

Test này xác nhận service chuyển đúng câu hỏi và trả lại evidence từ retriever. Nếu service có thêm logic lọc, nhóm, sắp xếp hoặc giới hạn context, hãy tạo test riêng cho từng quy tắc với fixture có kết quả mong đợi rõ ràng. Không cần mock lại các thành phần nội bộ không liên quan đến hành vi đang kiểm tra.

## Fake retriever khi muốn kiểm soát nhiều kịch bản

Mock phù hợp khi cần xác minh lời gọi và đối số. Fake phù hợp khi muốn một đối tượng thay thế có hành vi đơn giản, xác định và tái sử dụng trong nhiều test.

Ví dụ fake triển khai `DocumentRetriever`:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.DocumentRetriever;

public class FixedDocumentRetriever implements DocumentRetriever {

    private final List<Document> documents;
    private Query lastQuery;

    public FixedDocumentRetriever(List<Document> documents) {
        this.documents = List.copyOf(documents);
    }

    @Override
    public List<Document> retrieve(Query query) {
        this.lastQuery = query;
        return documents;
    }

    public Query lastQuery() {
        return lastQuery;
    }
}
~~~

Fake trên luôn trả cùng một danh sách và ghi lại query cuối cùng. Nó hữu ích cho test service hoặc context builder. Nếu test chạy song song trên cùng instance, không dùng trạng thái `lastQuery` dùng chung; tạo fake mới cho từng test hoặc dùng mock có captor.

Có thể tạo nhiều kịch bản bằng cách truyền các fixture khác nhau:

| Kịch bản | Fixture | Điều cần xác nhận |
|---|---|---|
| Có kết quả | Ba Document MFA | Context có đủ bằng chứng và giữ citation metadata |
| Không có kết quả | Danh sách rỗng | Service trả trạng thái không có bằng chứng |
| Một kết quả | Một Document cụ thể | Không giả định danh sách luôn có nhiều phần tử |
| Metadata thiếu | Document thiếu `sourceId` hoặc `section` | Validation phát hiện dữ liệu không đủ để dẫn nguồn |
| Khác tenant | Có Document của `tenant-a` và `tenant-b` | Tài liệu ngoài phạm vi không đi vào context |
| Kết quả lặp | Hai phần tử có cùng ID | Quy tắc deduplication hoạt động nếu sản phẩm yêu cầu |
| Nhiều nguồn | Document từ nhiều `sourceId` | Context và citation giữ đúng từng nguồn |

## Kiểm thử metadata filter và tenant isolation

Một mock trả về fixture không tự thực thi metadata filter. Nếu fixture chứa tài liệu của nhiều tenant, test có thể kiểm tra tầng ứng dụng không chuyển tài liệu ngoài phạm vi sang context. Tuy nhiên, kiểm tra này không thay thế integration test xác nhận backend thực thi filter.

Ví dụ hàm lọc phòng vệ ở tầng ứng dụng:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;

public List<Document> retainTenantDocuments(
        List<Document> documents,
        String authenticatedTenantId) {

    return documents.stream()
            .filter(document -> authenticatedTenantId.equals(
                    document.getMetadata().get("tenantId")))
            .toList();
}
~~~

`authenticatedTenantId` phải đến từ security context phía máy chủ. Không lấy tenant ID từ query text hoặc metadata do người dùng gửi. Trong hệ thống thực tế, filter nên được áp dụng ngay tại retriever/vector store để tránh lấy dữ liệu không được phép; kiểm tra phòng vệ sau retrieval chỉ là lớp bổ sung.

Với Spring AI, biểu thức filter được cấu hình theo API của `VectorStore` adapter. Hãy kiểm tra request được gửi xuống có filter mong muốn, sau đó chạy integration test với backend thật để xác nhận filter thực sự loại tài liệu của tenant khác. Một unit test chỉ kiểm tra chuỗi filter không thể chứng minh cơ chế phân quyền trong database.

## Kiểm thử thứ tự, deduplication và giới hạn kết quả

Không phải service nào cũng được phép sắp xếp lại kết quả. Nếu thứ tự retriever là thứ hạng relevance, việc đổi thứ tự có thể làm thay đổi context. Khi thứ tự là một phần hợp đồng, dùng assertion `containsExactly` để xác nhận cả phần tử lẫn vị trí. Nếu chỉ quan tâm tập ID, dùng assertion không phụ thuộc thứ tự và nêu rõ lý do.

Khi ứng dụng có quy tắc deduplicate, hãy xác định khóa trùng:

- `Document.id` nếu cùng một chunk được trả nhiều lần.
- `sourceId + section` nếu nhiều bản sao đại diện cùng một vị trí nguồn.
- `contentHash` nếu muốn phát hiện nội dung trùng giữa các nguồn.

Không tự động gộp hai tài liệu chỉ vì text giống nhau; chúng có thể khác phiên bản, quyền truy cập, attribution hoặc thẩm quyền. Test phải phản ánh chính sách deduplication của sản phẩm.

Nếu ứng dụng giới hạn số tài liệu sau retrieval, test các biên `0`, `1`, đúng giới hạn và vượt giới hạn. Cũng cần xác nhận metadata citation còn nguyên sau khi chọn hoặc sắp xếp lại.

## Kiểm thử trường hợp lỗi và dữ liệu bất thường

Ngoài trường hợp thành công, cần xác định hành vi với:

- `VectorStore` trả `null` nếu adapter hoặc mock được cấu hình sai. Ứng dụng nên phát hiện lỗi hợp đồng thay vì âm thầm coi như không có kết quả.
- `Document` thiếu ID hoặc text rỗng.
- Metadata thiếu `sourceId`, URI, version hoặc section cần cho citation.
- Lỗi timeout hoặc exception từ vector store.
- Kết quả chứa nội dung đã hết hiệu lực.
- Kết quả có metadata sai kiểu hoặc giá trị không hợp lệ.

Không phải mọi lỗi đều nên chuyển thành danh sách rỗng. Danh sách rỗng có nghĩa truy vấn không tìm thấy kết quả; timeout hoặc lỗi kết nối có nghĩa retrieval chưa hoàn tất. Phân biệt hai trường hợp giúp hệ thống không tạo câu trả lời “không có tài liệu” khi thực tế database đang lỗi.

Ví dụ test exception được truyền đúng:

Đặt phương thức này trong `VectorStoreDocumentRetrieverTest` ở trên; `vectorStore` là field mock của lớp test đó.

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.mockito.ArgumentMatchers.any;

import org.junit.jupiter.api.Test;
import org.springframework.ai.rag.Query;
import org.springframework.ai.vectorstore.SearchRequest;

@Test
void shouldPropagateVectorStoreFailure() {
    when(vectorStore.similaritySearch(any(SearchRequest.class)))
            .thenThrow(new IllegalStateException("Vector store unavailable"));

    var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(3)
            .similarityThreshold(0.7)
            .build();

    assertThatThrownBy(() -> retriever.retrieve(
            new Query("Tìm tài liệu MFA")))
            .isInstanceOf(IllegalStateException.class)
            .hasMessage("Vector store unavailable");
}
~~~

Tùy chính sách resilience, exception có thể được chuyển thành lỗi miền hoặc retry có giới hạn ở tầng service. Test cần xác nhận đúng hành vi đã chọn, tránh retry vô hạn hoặc biến lỗi hạ tầng thành kết quả rỗng.

## Kiểm thử tính ổn định và độc lập

Test retriever giả lập nên chạy nhanh và cho cùng kết quả ở mọi lần chạy. Để đạt điều đó:

1. Không gọi embedding API, LLM provider hoặc vector database thật trong unit test.
2. Không dùng thời gian hiện tại, UUID ngẫu nhiên hoặc dữ liệu sinh ngẫu nhiên trong expected result.
3. Không phụ thuộc thứ tự của `HashMap` hoặc collection không bảo đảm thứ tự.
4. Tạo fixture mới cho từng test nếu test có thể thay đổi metadata/list.
5. Không chia sẻ mock hoặc fake có trạng thái giữa các test chạy song song.
6. Chỉ stub lời gọi cần thiết; verify những tương tác thuộc hợp đồng.
7. Giữ test tập trung vào hành vi quan sát được thay vì chi tiết private của implementation.

Nếu muốn kiểm tra ranking của một retriever tự viết, dùng các vector hoặc điểm số cố định. Định nghĩa rõ công thức và expected order. Không giả lập similarity bằng cách dựa vào kết quả ngẫu nhiên từ một model embedding trong unit test.

## Từ unit test đến integration test

Sau khi unit test xác nhận ứng dụng xử lý đúng fixture, cần một số integration test nhỏ với vector store thật để kiểm tra adapter và backend:

| Nội dung | Unit test giả lập | Integration test |
|---|---|---|
| Tạo `SearchRequest` | Có | Có thể quan sát qua hành vi |
| Xử lý danh sách `Document` | Có | Có |
| Embedding và dimension | Không | Có |
| Similarity metric và ranking | Không | Có |
| Metadata filter thực thi trong backend | Không | Có |
| Kết nối, schema và index | Không | Có |
| Tenant isolation ở tầng database | Không đủ | Phải kiểm tra |
| Hiệu năng với dữ liệu lớn | Không | Cần benchmark riêng |

Integration test nên dùng namespace/schema hoặc collection riêng, dữ liệu fixture có ID xác định và dọn dữ liệu sau test. Không dùng index production. Khi cần tái lập ranking, cố định embedding model, revision, metric, chunking, dữ liệu và tham số tìm kiếm.

Một bộ kiểm thử phù hợp thường có nhiều unit test nhanh và một số integration test tập trung vào các hành vi backend mà mock không thể chứng minh. Nếu thay vector database hoặc embedding model, chạy lại integration/evaluation suite tương ứng.

## Checklist kiểm thử retriever giả lập

- Dùng fixture `Document` có ID và metadata xác định.
- Mock `VectorStore` khi kiểm tra `VectorStoreDocumentRetriever`.
- Capture `SearchRequest` để xác nhận query, topK và similarity threshold.
- Xác nhận thứ tự và ID kết quả theo đúng hợp đồng.
- Kiểm tra metadata provenance và citation không bị mất.
- Kiểm tra danh sách rỗng và lỗi từ vector store.
- Mock `DocumentRetriever` hoặc dùng fake khi kiểm thử service phía trên.
- Tạo fixture khác tenant để kiểm tra dữ liệu ngoài phạm vi không vào context.
- Kiểm tra deduplication, giới hạn số kết quả và metadata thiếu nếu ứng dụng có các quy tắc đó.
- Không tuyên bố mock test đã xác minh embedding, ranking hoặc metadata filter của backend.
- Bổ sung integration test với vector store thật cho similarity, filter, index và tenant isolation.
- Giữ unit test deterministic, độc lập và không gọi dịch vụ bên ngoài.

Kiểm thử retriever bằng tập `Document` xác định giúp nhóm phát triển kiểm soát đầu vào, kết quả và các trường hợp biên mà không phụ thuộc trạng thái của vector database. Mock `VectorStore` phù hợp để kiểm tra cách `VectorStoreDocumentRetriever` tạo search request; mock hoặc fake `DocumentRetriever` phù hợp để kiểm tra service và context builder. Khi ranh giới test được xác định rõ và integration test xác minh các hành vi backend, pipeline Spring AI RAG có thể được thay đổi an toàn hơn mà vẫn giữ được tính lặp lại và khả năng truy nguyên lỗi.
