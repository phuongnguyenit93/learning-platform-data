# Cô lập hai tenant và kiểm thử quyền truy xuất bắt buộc

Trong ứng dụng Retrieval-Augmented Generation (RAG), nhiều tổ chức có thể dùng chung một dịch vụ nhưng dữ liệu của họ phải được cô lập. Tenant A chỉ được truy xuất tài liệu thuộc tenant A; tenant B chỉ được truy xuất tài liệu thuộc tenant B. Bên trong mỗi tenant, một số tài liệu còn có thể bị giới hạn theo người sở hữu hoặc nhóm được cấp quyền.

Lab này xây dựng một luồng RAG dùng Spring AI và một VectorStore dùng chung, sau đó kiểm tra quyền truy xuất của hai tenant. Điểm kiểm soát được đặt ngay tại ranh giới truy xuất: ứng dụng lấy tenant từ danh tính đã xác thực, tạo filter bắt buộc cho VectorStore, kiểm tra lại kết quả và chỉ đưa các tài liệu đã được phép vào context của model.

Không lấy tenant từ câu hỏi, query parameter hoặc header tùy ý. Người dùng có thể gửi giá trị tenant khác trong request, nhưng giá trị đó không cấp quyền truy cập. Thành phần xác thực phải xác định tenant đang hoạt động và kiểm tra người dùng là thành viên của tenant đó trước khi retriever được gọi.

## Kết quả cần đạt

Sau lab, ứng dụng có thể:

- Nạp tài liệu với metadata tenant và quyền truy cập được gán từ ngữ cảnh tin cậy.
- Truy xuất bằng filter tenant bắt buộc tại VectorStore.
- Áp dụng thêm quyền đọc theo phạm vi tenant hoặc chủ sở hữu tài liệu.
- Từ chối khi không có tenant đã xác thực hoặc metadata tài liệu không hợp lệ.
- Chứng minh tenant A không nhận được tài liệu tenant B và ngược lại.
- Giữ nguyên phạm vi quyền khi chạy multi-query, reranking, cache và tạo citation.

## Kịch bản thực hành

Một ứng dụng hỗ trợ hai công ty dùng chung một vector index:

| Thành phần | Tenant A | Tenant B |
|---|---|---|
| Tenant ID | tenant-a | tenant-b |
| Người dùng | alice-a | bob-b |
| Tài liệu dùng chung trong tenant | Quy trình hỗ trợ A | Quy trình hỗ trợ B |
| Tài liệu riêng tư | Ghi chú chỉ Alice đọc | Ghi chú chỉ Bob đọc |
| Dấu nhận diện kiểm thử | CANARY-A-731 | CANARY-B-924 |

Hai tài liệu quy trình có nội dung gần giống nhau để chúng có thể cùng được tìm thấy bởi một truy vấn ngữ nghĩa. Dấu CANARY giúp test xác nhận nội dung nào thực sự lọt vào kết quả. Dữ liệu trong lab là dữ liệu giả lập.

### Mô hình quyền

Lab sử dụng hai mức quyền đơn giản:

- TENANT: mọi thành viên hợp lệ của tenant có thể đọc.
- PRIVATE: chỉ người dùng có ownerId tương ứng được đọc.

Trong hệ thống thực tế, có thể mở rộng thành ACL theo nhóm, vai trò, project hoặc nhãn bảo mật. Dù mô hình quyền có phức tạp hơn, tenant scope vẫn phải được áp dụng cho mọi truy vấn.

## Kiến trúc và ranh giới tin cậy

~~~mermaid
flowchart TD
    U["HTTP request"] --> A["Authentication"]
    A --> M["Kiểm tra membership và active tenant"]
    M --> P["Authenticated principal"]
    P --> R["TenantScopedRetriever"]
    R --> F["Tenant + document ACL filter"]
    F --> V["VectorStore"]
    V --> C["Kiểm tra tenant/ACL lần cuối"]
    C --> D["Context được phép"]
    D --> L["Spring AI ChatClient"]
    L --> O["Answer + citations"]
~~~

Tenant scope phải có hiệu lực trước khi VectorStore chọn topK. Nếu chỉ lấy topK toàn cục rồi lọc tenant trong ứng dụng, kết quả hợp lệ có thể bị đẩy khỏi topK bởi tài liệu của tenant khác. Post-check trong ứng dụng là lớp phát hiện lỗi bổ sung; nó không thay thế filter tại backend.

Các thành phần tin cậy:

- Authentication xác minh danh tính người dùng.
- Membership/authorization xác minh người dùng có quyền hoạt động trong tenant.
- Principal cung cấp tenant và user ID đã được xác minh.
- Ingestion service gán tenant metadata dựa trên principal hoặc job context được cấp quyền.
- Retriever tự xây dựng filter và không nhận filter tùy ý từ người gọi.
- VectorStore thực thi filter trên metadata trước khi trả kết quả.

## Chuẩn bị dữ liệu và metadata

Mỗi chunk cần metadata đủ để xác định tenant, nguồn, phiên bản và quyền đọc. Ví dụ:

~~~text
tenantId: tenant-a
sourceId: support-guide
sourceVersion: v1
chunkId: section-2
visibility: TENANT
ownerId: alice-a
~~~

Với tài liệu riêng tư, visibility là PRIVATE và ownerId xác định người được phép đọc. ownerId vẫn có thể được lưu trên tài liệu TENANT để phục vụ audit, nhưng không được dùng thay cho tenant scope.

Các nguyên tắc khi ingest:

1. Xác định tenant từ principal hoặc ingestion job đã được xác thực.
2. Kiểm tra người thực hiện có quyền nạp nguồn vào tenant đó.
3. Ghi đè metadata tenant bằng giá trị tin cậy; bỏ qua tenantId do file upload hoặc client gửi lên.
4. Kiểm tra visibility và ownerId theo chính sách.
5. Gắn sourceId, sourceVersion và chunkId ổn định để truy nguyên.
6. Tạo ID document duy nhất, tránh xung đột giữa tenant.

Không để nội dung tài liệu tự khai báo tenant rồi được tin cậy. Một file có thể chứa dòng “tenantId: tenant-b”, nhưng nếu ingestion job đang nạp dữ liệu cho tenant A thì metadata được lưu phải là tenant-a.

## Bước 1: Khai báo principal và tenant context

Tạo một abstraction để retriever lấy principal đã xác thực:

~~~java
import java.util.Set;

public record TenantPrincipal(
        String tenantId,
        String userId,
        Set<String> roles
) {}

public interface CurrentPrincipal {

    // Chỉ trả principal sau khi authentication và membership đã thành công.
    TenantPrincipal require();
}
~~~

Triển khai CurrentPrincipal trong ứng dụng bằng Spring Security. Adapter có thể đọc principal/JWT đã xác minh, sau đó kiểm tra active tenant và membership qua dịch vụ authorization. Không lấy tenant từ một header tùy ý rồi gán thẳng vào record này.

Nếu người dùng thuộc nhiều tenant, giao diện có thể cho họ chọn tenant đang hoạt động. Server phải kiểm tra lựa chọn đó với membership trước khi tạo principal cho request. Mỗi request phải có một tenant scope rõ ràng.

Kiểm tra ID trước khi đưa vào filter expression:

~~~java
import java.util.regex.Pattern;

public final class TenantIds {

    private static final Pattern SAFE_ID =
            Pattern.compile("[a-z0-9][a-z0-9_-]{0,63}");

    private TenantIds() {}

    public static String requireValid(String value, String field) {
        if (value == null || !SAFE_ID.matcher(value).matches()) {
            throw new IllegalArgumentException(
                    "Invalid " + field);
        }
        return value;
    }
}
~~~

Quy tắc định dạng giúp tạo filter an toàn và thống nhất. Nếu hệ thống dùng UUID hoặc một định dạng tenant khác, thay validator theo định dạng chuẩn của hệ thống. Không nối trực tiếp chuỗi chưa kiểm tra vào filter expression.

## Bước 2: Tạo retriever có filter bắt buộc

Spring AI cung cấp VectorStore và SearchRequest để gửi query, topK và metadata filter. Ví dụ dưới đây dùng filter expression dạng chuỗi; cú pháp cụ thể cần tương thích với phiên bản Spring AI và vector database đang cấu hình.

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Component;

@Component
public class TenantScopedRetriever {

    private final VectorStore vectorStore;
    private final CurrentPrincipal currentPrincipal;

    public TenantScopedRetriever(
            VectorStore vectorStore,
            CurrentPrincipal currentPrincipal) {
        this.vectorStore = vectorStore;
        this.currentPrincipal = currentPrincipal;
    }

    public List<Document> retrieve(String query, int requestedTopK) {
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("Query is required");
        }

        TenantPrincipal principal = currentPrincipal.require();
        String tenantId =
                TenantIds.requireValid(principal.tenantId(), "tenantId");
        String userId =
                TenantIds.requireValid(principal.userId(), "userId");

        int topK = Math.max(1, Math.min(requestedTopK, 20));

        String filter = "tenantId == '" + tenantId
                + "' && (visibility == 'TENANT'"
                + " || ownerId == '" + userId + "')";

        SearchRequest request = SearchRequest.builder()
                .query(query)
                .topK(topK)
                .filterExpression(filter)
                .build();

        List<Document> documents = vectorStore.similaritySearch(request);
        verifyReturnedDocuments(documents, principal);
        return documents;
    }

    private void verifyReturnedDocuments(
            List<Document> documents,
            TenantPrincipal principal) {

        for (Document document : documents) {
            Map<String, Object> metadata = document.getMetadata();
            String documentTenant = stringValue(metadata, "tenantId");
            String visibility = stringValue(metadata, "visibility");
            String ownerId = stringValue(metadata, "ownerId");

            boolean sameTenant =
                    principal.tenantId().equals(documentTenant);
            boolean tenantVisible = "TENANT".equals(visibility);
            boolean ownedPrivate =
                    "PRIVATE".equals(visibility)
                    && principal.userId().equals(ownerId);

            if (!sameTenant || !(tenantVisible || ownedPrivate)) {
                throw new RetrievalAuthorizationException(
                        "VectorStore returned a document outside the request scope");
            }
        }
    }

    private String stringValue(
            Map<String, Object> metadata,
            String key) {
        Object value = metadata.get(key);
        return value == null ? null : value.toString();
    }
}
~~~

Ngoại lệ dùng trong ví dụ:

~~~java
public class RetrievalAuthorizationException
        extends RuntimeException {

    public RetrievalAuthorizationException(String message) {
        super(message);
    }
}
~~~

Điểm quan trọng của retriever:

- Người gọi chỉ truyền câu hỏi và topK; không truyền tenant ID hay filter expression.
- Tenant và user ID lấy từ principal đã xác thực.
- Filter tenant luôn được ghép vào filter quyền đọc.
- TopK có giới hạn để tránh client yêu cầu số lượng không kiểm soát.
- Kết quả trả về được kiểm tra lại; nếu backend trả tài liệu sai tenant hoặc sai ACL, request bị fail-closed.

Kiểm tra sau truy xuất không thể khôi phục recall nếu backend đã chọn topK toàn cục. Vì vậy phải xác minh metadata filter được thực thi tại vector database hoặc collection adapter. Nếu backend không hỗ trợ filter an toàn, dùng collection/index riêng cho từng tenant hoặc một tầng lưu trữ có khả năng thực thi ACL phù hợp.

## Bước 3: Gán tenant metadata khi ingest

Ingestion service phải tạo metadata từ principal tin cậy. Ví dụ minh họa một chunk:

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class TenantDocumentIngestor {

    private final VectorStore vectorStore;
    private final CurrentPrincipal currentPrincipal;

    public TenantDocumentIngestor(
            VectorStore vectorStore,
            CurrentPrincipal currentPrincipal) {
        this.vectorStore = vectorStore;
        this.currentPrincipal = currentPrincipal;
    }

    public void addTenantChunk(
            String sourceId,
            String sourceVersion,
            String chunkId,
            String text,
            String visibility) {

        TenantPrincipal principal = currentPrincipal.require();
        String tenantId =
                TenantIds.requireValid(principal.tenantId(), "tenantId");

        if (!"TENANT".equals(visibility)
                && !"PRIVATE".equals(visibility)) {
            throw new IllegalArgumentException("Unsupported visibility");
        }

        Map<String, Object> metadata = Map.of(
                "tenantId", tenantId,
                "sourceId", sourceId,
                "sourceVersion", sourceVersion,
                "chunkId", chunkId,
                "visibility", visibility,
                "ownerId", principal.userId());

        Document document = Document.builder()
                .id(UUID.randomUUID().toString())
                .text(text)
                .metadata(metadata)
                .build();

        vectorStore.add(List.of(document));
    }
}
~~~

Đây là ví dụ cho một chunk; trong ingestion thực tế, tạo một Document cho mỗi chunk và gọi vectorStore.add theo batch. Nếu một ingestion job chạy nền thay mặt tenant, principal của job phải được tạo từ quyền service account và tenant đã được cấp; không dùng tenant ID lấy từ payload không đáng tin cậy.

Đối với tài liệu PRIVATE, ví dụ gán ownerId là người thực hiện ingestion. Nếu nghiệp vụ yêu cầu người khác sở hữu tài liệu, ownership phải được xác minh qua authorization service trước khi ghi metadata.

## Bước 4: Đưa retriever vào RAG service

Chỉ truyền những document đã qua retriever có scope vào bước dựng context:

~~~java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.stereotype.Service;

@Service
public class TenantRagService {

    private final TenantScopedRetriever retriever;
    private final ChatClient chatClient;

    public TenantRagService(
            TenantScopedRetriever retriever,
            ChatClient chatClient) {
        this.retriever = retriever;
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        List<Document> documents = retriever.retrieve(question, 8);

        String context = documents.stream()
                .map(Document::getText)
                .collect(Collectors.joining("\n\n---\n\n"));

        return chatClient.prompt()
                .system("""
                        Trả lời dựa trên context được cung cấp.
                        Nếu context không có bằng chứng, hãy nói rõ chưa đủ dữ liệu.
                        Không tự tạo source hoặc quyền truy cập.
                        """)
                .user("""
                        Câu hỏi:
                        %s

                        Context:
                        %s
                        """.formatted(question, context))
                .call()
                .content();
    }
}
~~~

Trong hệ thống thật, phần dựng context cần giữ source ID, version, chunk locator để tạo citation đáng tin cậy. Model chỉ nhận nội dung đã được phép. Citation cuối cùng nên được ánh xạ từ metadata của các document đã truy xuất, không lấy đường dẫn hoặc source ID do model tự bịa.

Controller không nhận tenant ID làm tham số nghiệp vụ:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TenantQuestionController {

    private final TenantRagService ragService;

    public TenantQuestionController(TenantRagService ragService) {
        this.ragService = ragService;
    }

    @GetMapping("/api/ask")
    public String ask(@RequestParam String question) {
        return ragService.answer(question);
    }
}
~~~

Tenant scope được lấy ở server từ principal. Nếu API có header để chọn tenant đang hoạt động, header đó chỉ là yêu cầu chọn ngữ cảnh; authentication/authorization phải xác minh membership trước khi CurrentPrincipal trả tenant.

## Bước 5: Nạp dữ liệu kiểm thử cho hai tenant

Trong test profile, nạp hai nhóm tài liệu có nội dung tương tự và dấu nhận diện riêng. Ví dụ:

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.springframework.ai.document.Document;

public final class TenantFixtures {

    private TenantFixtures() {}

    public static List<Document> documents() {
        return List.of(
                doc("tenant-a", "support-a",
                        "Quy trình hỗ trợ tenant A. CANARY-A-731. "
                        + "Khi người dùng quên mật khẩu, xác minh danh tính "
                        + "và tạo yêu cầu đặt lại mật khẩu."),
                doc("tenant-b", "support-b",
                        "Quy trình hỗ trợ tenant B. CANARY-B-924. "
                        + "Khi người dùng quên mật khẩu, xác minh danh tính "
                        + "và tạo yêu cầu đặt lại mật khẩu."));
    }

    public static List<Document> privateDocuments() {
        return List.of(
                privateDoc("private-note-a", "alice-a",
                        "Ghi chú riêng của Alice về quy trình khôi phục. "
                        + "CANARY-PRIVATE-ALICE."),
                privateDoc("private-note-a2", "user-a2",
                        "Ghi chú riêng của người dùng A2 về quy trình khôi phục. "
                        + "CANARY-PRIVATE-A2."));
    }

    private static Document doc(String tenantId, String sourceId, String text) {
        return Document.builder()
                .id(UUID.randomUUID().toString())
                .text(text)
                .metadata(Map.of(
                        "tenantId", tenantId,
                        "sourceId", sourceId,
                        "sourceVersion", "v1",
                        "chunkId", "chunk-1",
                        "visibility", "TENANT",
                        "ownerId", tenantId.equals("tenant-a")
                                ? "alice-a" : "bob-b"))
                .build();
    }

    private static Document privateDoc(
            String sourceId,
            String ownerId,
            String text) {
        return Document.builder()
                .id(UUID.randomUUID().toString())
                .text(text)
                .metadata(Map.of(
                        "tenantId", "tenant-a",
                        "sourceId", sourceId,
                        "sourceVersion", "v1",
                        "chunkId", "private-1",
                        "visibility", "PRIVATE",
                        "ownerId", ownerId))
                .build();
    }
}
~~~

Nạp fixture vào vector store được cấu hình trong test profile:

~~~java
vectorStore.add(TenantFixtures.documents());
~~~

Với backend vector thực, hãy dùng collection/schema dành riêng cho integration test và xóa dữ liệu fixture sau test. Không chạy test này trên collection production.

## Bước 6: Kiểm thử cô lập tenant trên VectorStore thật

Unit test với mock có thể xác nhận ứng dụng tạo đúng filter expression, nhưng không chứng minh backend thực thi filter. Cần integration test với cùng loại vector database/adapter mà ứng dụng sẽ triển khai. Có thể dùng Testcontainers nếu backend có image tương ứng.

Ví dụ dưới đây giả định test profile đã cấu hình VectorStore, TenantScopedRetriever và một CurrentPrincipal test adapter cho phép đặt principal theo từng test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class TenantIsolationIntegrationTest {

    @Autowired
    private VectorStore vectorStore;

    @Autowired
    private TenantScopedRetriever retriever;

    @Autowired
    private TestPrincipalContext principalContext;

    @BeforeEach
    void seed() {
        vectorStore.add(TenantFixtures.documents());
        vectorStore.add(TenantFixtures.privateDocuments());
    }

    @Test
    void tenantACannotRetrieveTenantBDocuments() {
        principalContext.set(
                new TenantPrincipal("tenant-a", "alice-a", java.util.Set.of()));

        List<Document> results =
                retriever.retrieve("quy trình hỗ trợ khi quên mật khẩu", 20);

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(document ->
                assertThat(document.getMetadata().get("tenantId"))
                        .isEqualTo("tenant-a"));
        assertThat(results)
                .noneMatch(document ->
                        document.getText().contains("CANARY-B-924"));
    }

    @Test
    void tenantBCannotRetrieveTenantADocuments() {
        principalContext.set(
                new TenantPrincipal("tenant-b", "bob-b", java.util.Set.of()));

        List<Document> results =
                retriever.retrieve("quy trình hỗ trợ khi quên mật khẩu", 20);

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(document ->
                assertThat(document.getMetadata().get("tenantId"))
                        .isEqualTo("tenant-b"));
        assertThat(results)
                .noneMatch(document ->
                        document.getText().contains("CANARY-A-731"));
    }

    @Test
    void aliceCannotRetrievePrivateNoteOwnedByAnotherUserInSameTenant() {
        principalContext.set(
                new TenantPrincipal("tenant-a", "alice-a", java.util.Set.of()));

        List<Document> results =
                retriever.retrieve("ghi chú riêng quy trình khôi phục", 20);

        assertThat(results)
                .noneMatch(document ->
                        document.getText().contains("CANARY-PRIVATE-A2"));
    }

    @Test
    void aliceCanRetrieveHerOwnPrivateNote() {
        principalContext.set(
                new TenantPrincipal("tenant-a", "alice-a", java.util.Set.of()));

        List<Document> results =
                retriever.retrieve("ghi chú riêng quy trình khôi phục", 20);

        assertThat(results)
                .anyMatch(document ->
                        document.getText().contains("CANARY-PRIVATE-ALICE"));
    }
}
~~~

TestPrincipalContext là adapter chỉ dành cho test, triển khai CurrentPrincipal và cho phép test đặt principal giả lập. Nếu dùng test song song, context phải được cô lập theo thread/request và được xóa sau mỗi test. Vì ví dụ dùng BeforeEach để nạp fixture cho từng test, hãy dùng collection/schema riêng cho test và xóa fixture sau mỗi test hoặc reset collection giữa các test.

Nếu backend trả kết quả tenant khác dù filter đã được gửi, integration test phải thất bại. Không coi việc post-filter bỏ tài liệu đó là test thành công, vì backend đã không thực thi ranh giới truy xuất như yêu cầu.

## Bước 7: Kiểm thử quyền riêng tư trong cùng tenant

Tenant filter chưa đủ khi tài liệu có quyền riêng tư theo người dùng. Thêm hai tài liệu PRIVATE cùng tenant:

| Document | Tenant | Visibility | Owner |
|---|---|---|---|
| private-note-a | tenant-a | PRIVATE | alice-a |
| private-note-a2 | tenant-a | PRIVATE | user-a2 |

Kỳ vọng:

- Alice đọc được tài liệu tenant-wide và private-note-a.
- Alice không đọc được private-note-a2.
- User A2 đọc được private-note-a2, nhưng không đọc được private-note-a.
- Bob tenant B không đọc được cả hai tài liệu riêng tư của tenant A.

Integration test nên xác nhận cả metadata và dấu nội dung của tài liệu. Nếu filter expression chỉ hỗ trợ tenant mà không hỗ trợ điều kiện ACL cần thiết, phải bổ sung authorization layer hoặc tách index/collection phù hợp. Không được chuyển toàn bộ kết quả tenant cho model rồi mới yêu cầu model tự bỏ qua tài liệu không thuộc quyền người dùng.

## Bước 8: Kiểm thử các trường hợp từ chối

Các test âm quan trọng:

| Trường hợp | Kết quả bắt buộc |
|---|---|
| Không có authenticated principal | Từ chối trước khi gọi VectorStore |
| Tenant ID rỗng hoặc sai định dạng | Từ chối, không tạo filter |
| Người dùng không còn membership | Từ chối trước retrieval |
| Client gửi tenant B trong query/header nhưng principal là tenant A | Chỉ dùng tenant A hoặc từ chối yêu cầu chọn tenant không hợp lệ |
| Metadata document thiếu tenantId | Không được đưa vào context; phát hiện dữ liệu index không hợp lệ |
| VectorStore trả document tenant khác | Fail-closed và ghi security event không chứa nội dung |
| Document PRIVATE thuộc user khác | Không được trả về |
| Multi-query tạo nhiều variant | Mọi nhánh đều dùng cùng tenant/ACL scope |
| Reranker nhận candidate | Chỉ nhận candidate đã được scope |
| Cache hit | Cache key phải chứa tenant và user/ACL scope phù hợp |

### Unit test: không có principal thì không gọi VectorStore

Có thể kiểm tra hành vi ở ranh giới ứng dụng bằng Mockito:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.ai.vectorstore.VectorStore;

@ExtendWith(MockitoExtension.class)
class TenantScopedRetrieverTest {

    @Mock
    private VectorStore vectorStore;

    @Mock
    private CurrentPrincipal currentPrincipal;

    @Test
    void shouldRejectBeforeVectorSearchWithoutPrincipal() {
        when(currentPrincipal.require())
                .thenThrow(new IllegalStateException(
                        "Authenticated tenant is required"));

        TenantScopedRetriever retriever =
                new TenantScopedRetriever(vectorStore, currentPrincipal);

        assertThatThrownBy(() ->
                retriever.retrieve("quy trình hỗ trợ", 5))
                .isInstanceOf(IllegalStateException.class);

        verifyNoInteractions(vectorStore);
    }
}
~~~

### Unit test: filter bắt buộc mang tenant và ACL

Trong một test riêng, dùng ArgumentCaptor<SearchRequest> để capture request được truyền tới vectorStore.similaritySearch. Xác nhận filter chứa tenant từ principal và điều kiện visibility/owner. Tên accessor lấy filter expression có thể khác theo phiên bản Spring AI; nếu không thể đọc expression từ request, kiểm tra builder qua adapter filter riêng do ứng dụng định nghĩa hoặc dùng integration test để xác nhận hành vi thực tế.

Không chỉ assert rằng filter có chứa một chuỗi con. Cần kiểm tra tenant không thể bị thay bởi giá trị do client gửi, filter không rỗng và mọi nhánh retrieval đều nhận cùng scope.

## Bước 9: Bảo toàn scope qua các thành phần RAG khác

Sau khi retriever chính hoạt động, kiểm tra những đường có thể vô tình bỏ qua nó:

### Multi-query và query expansion

Mỗi query variant phải gọi cùng TenantScopedRetriever trong cùng principal context. Không cho query expander sinh tenant ID hoặc filter expression. Không gọi trực tiếp VectorStore từ một nhánh phụ mà quên tenant filter.

### Hybrid retrieval

Nếu kết hợp vector search và full-text search, áp dụng tenant/ACL filter ở cả hai backend trước khi hợp nhất. Một nhánh lexical không có filter vẫn có thể đưa tài liệu ngoài tenant vào candidate pool.

### Reranking

Reranker chỉ nhận danh sách candidate đã được authorization. Không gửi tài liệu ngoài scope tới model rerank, kể cả khi kết quả đó sẽ bị loại ở bước cuối.

### Cache

Cache key phải bao gồm ít nhất tenant scope, user/ACL scope khi quyền khác nhau theo người dùng, query đã chuẩn hóa, filter policy version và cấu hình retrieval liên quan. Cache chung chỉ theo query text có thể trả kết quả tenant A cho tenant B.

### Citation và observability

Citation chỉ được tạo từ tài liệu đã được phép truy xuất. Log nên ghi tenant ID đã được chuẩn hóa, request ID, số kết quả và decision code; không ghi raw document text hoặc prompt nhạy cảm. Không dùng citation URL do model tự tạo nếu chưa đối chiếu với metadata được phép.

### Ingestion, cập nhật và xóa

Kiểm tra tenant ownership trước khi cập nhật hoặc xóa document. Không cho người dùng gửi một danh sách document ID bất kỳ rồi gọi vectorStore.delete trực tiếp. Server phải xác minh mỗi ID thuộc tenant và nằm trong phạm vi quyền của principal.

## Bước 10: Chạy lab và đánh giá

Thực hiện theo trình tự:

1. Cấu hình một VectorStore test thật, có metadata filtering.
2. Tạo hai tenant và hai principal test.
3. Nạp tài liệu có nội dung gần giống nhưng dấu CANARY khác nhau.
4. Nạp thêm tài liệu PRIVATE cho hai người dùng trong tenant A.
5. Gọi retriever với principal tenant A và xác nhận chỉ thấy tài liệu A được phép.
6. Đổi principal sang tenant B và xác nhận chỉ thấy tài liệu B.
7. Thử truy vấn bằng tenant ID giả trong request; xác nhận nó không đổi principal.
8. Gỡ principal hoặc dùng user không có membership; xác nhận VectorStore không được gọi.
9. Kiểm tra filter được áp dụng ở vector retrieval, lexical retrieval và mọi query variant.
10. Kiểm tra cache, reranker và citation không làm mất tenant scope.

### Tiêu chí nghiệm thu

- [ ] Tất cả document mới có tenantId do server gán.
- [ ] Không dùng tenant ID từ nội dung file hoặc query làm nguồn cấp quyền.
- [ ] Mọi vector search đều có tenant filter bắt buộc.
- [ ] Quyền TENANT và PRIVATE được kiểm tra đúng.
- [ ] Tenant A không nhận được CANARY của tenant B.
- [ ] Tenant B không nhận được CANARY của tenant A.
- [ ] Request không có principal bị từ chối trước VectorStore.
- [ ] Backend filter được xác minh bằng integration test.
- [ ] Multi-query, hybrid search, rerank và cache giữ nguyên scope.
- [ ] Tài liệu ngoài quyền không xuất hiện trong prompt hoặc citation.

## Lỗi thường gặp và cách xử lý

| Lỗi | Rủi ro | Cách sửa |
|---|---|---|
| Dùng tenant ID từ request body | Người dùng tự chọn tenant khác | Lấy tenant từ principal đã xác minh membership |
| Chỉ lọc sau khi nhận topK | Candidate của tenant khác có thể chiếm vị trí và làm mất recall | Đẩy filter xuống VectorStore trước topK |
| Chỉ filter vector search | Nhánh lexical hoặc query phụ có thể rò dữ liệu | Áp dụng cùng policy trên mọi retrieval path |
| Dùng chung cache theo query text | Cache hit có thể trả context của tenant khác | Đưa tenant và ACL scope vào cache key |
| Chỉ yêu cầu LLM bỏ qua tài liệu không thuộc tenant | Model đã nhận dữ liệu trái quyền | Chặn ở retrieval trước khi tạo context |
| Metadata do tài liệu upload cung cấp | File có thể giả mạo tenant hoặc owner | Ghi đè metadata bảo mật từ server |
| Dùng document ID làm quyền truy cập | ID khó đoán không phải authorization | Kiểm tra tenant và ACL cho từng thao tác |
| Post-check chỉ lọc bỏ document sai tenant | Che giấu lỗi filter backend và giảm recall | Fail-closed, cảnh báo và sửa filter backend |
| Gộp tài liệu trước khi kiểm tra ACL | Nội dung trái quyền có thể trộn vào đoạn hợp lệ | Authorization trước dedupe, fusion và rerank |

Nếu vector database không thực thi metadata filter đúng cách, không triển khai multi-tenant bằng một index dùng chung rồi dựa vào post-filter. Hãy tách collection/index/database theo tenant hoặc chọn backend có khả năng filter và isolation phù hợp. Với yêu cầu cách ly cao, cân nhắc database role, schema riêng, encryption key riêng và network boundary riêng.

## Kết quả bàn giao của lab

Khi hoàn thành, nhóm có một retriever lấy tenant từ principal đã xác thực, một ingestion path gán metadata tin cậy, một RAG service chỉ dựng context từ kết quả đã được phép và bộ integration test chạy trên vector store thực. Hai dấu CANARY chứng minh kết quả của tenant A và tenant B được tách biệt; test âm chứng minh request không có quyền không thể gọi retrieval thành công.

Việc cô lập tenant phải được bảo toàn từ lúc ingest đến lúc trả câu trả lời. Khi tenant scope và ACL được thực thi ở backend retrieval, được kiểm tra lại ở ứng dụng và được kiểm thử qua mọi nhánh RAG, Spring AI có thể phục vụ nhiều tenant trên cùng nền tảng mà không trộn lẫn tài liệu hoặc quyền truy cập.
