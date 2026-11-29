# Giữ conversationId và phạm vi tenant độc lập

Một ứng dụng RAG hội thoại phải nhớ được người dùng đang trao đổi điều gì, đồng thời chỉ tìm kiếm dữ liệu mà người dùng có quyền xem. Hai yêu cầu này liên quan với nhau nhưng có phạm vi khác nhau: `conversationId` nhận diện một cuộc hội thoại và lịch sử của nó; `tenant scope` xác định tập dữ liệu được phép truy xuất theo tổ chức, người dùng, vai trò và chính sách quyền.

Nếu dùng `conversationId` thay cho `tenantId`, ứng dụng có thể truy xuất sai phạm vi dữ liệu khi người dùng mở nhiều cuộc hội thoại hoặc chuyển tenant. Nếu chỉ dựa vào `tenantId` để lưu lịch sử, nhiều người dùng và nhiều cuộc hội thoại trong cùng tenant có thể bị trộn nội dung. SPRING_AI_RAG cần duy trì hai định danh độc lập từ lúc nhận request, đọc session, truy xuất vector, tạo context, gọi tool đến khi trả citation.

Bài học này trình bày cách thiết kế định danh hội thoại, quản lý session trong Spring AI, xây dựng tenant scope từ danh tính đã xác thực, áp dụng metadata filter cho retrieval, bảo vệ cache và kiểm thử chống truy cập chéo tenant.

## 1. Phân biệt conversationId và tenant scope

`conversationId` là định danh của một cuộc hội thoại. Nó cho phép ứng dụng tìm đúng lịch sử trao đổi, duy trì ngữ cảnh qua nhiều lượt và quản lý vòng đời của cuộc hội thoại.

`tenantId` nhận diện tổ chức hoặc không gian dữ liệu mà người dùng đang hoạt động. Trong một hệ thống SaaS, một tenant thường tương ứng với một khách hàng doanh nghiệp. Một tenant có thể có nhiều người dùng, nhiều nhóm quyền và nhiều cuộc hội thoại.

Một tenant có thể chứa nhiều conversation; một người dùng có thể mở nhiều conversation trong cùng tenant. Do đó hai định danh không thể thay thế nhau.

| Thuộc tính | conversationId | tenant scope |
|---|---|---|
| Mục đích | Nhận diện một cuộc hội thoại | Xác định phạm vi dữ liệu được phép |
| Vòng đời | Theo cuộc hội thoại | Theo tổ chức và chính sách quyền |
| Số lượng | Một tenant có nhiều ID | Một tenant có nhiều conversation |
| Nguồn xác định | Server tạo hoặc ánh xạ từ request đã xác thực | Server lấy từ danh tính và quyền hiện tại |
| Được dùng cho | Đọc/ghi lịch sử, session, trạng thái lượt chat | Filter tài liệu, nguồn dữ liệu, tool, cache và citation |
| Có cấp quyền không? | Không | Là một phần của quyết định authorization |
| Có thể thay đổi giữa các request? | Giữ nguyên khi tiếp tục cùng cuộc hội thoại | Có thể thay đổi khi người dùng đổi tenant hoặc quyền |

Ví dụ:

~~~text
Tenant A
  User Alice
    conversationId = conv-01
    conversationId = conv-02
  User Bob
    conversationId = conv-03

Tenant B
  User Carol
    conversationId = conv-04
~~~

Alice có thể mở hai cuộc hội thoại khác nhau trong Tenant A. Hai cuộc hội thoại dùng lịch sử riêng nhưng cùng được giới hạn trong dữ liệu mà Alice được phép truy cập ở Tenant A.

Bob cùng tenant với Alice nhưng có thể có quyền tài liệu khác. Vì vậy, tenant scope đôi khi cần thêm user ID, role hoặc access group; chỉ tenantId có thể chưa đủ để mô tả toàn bộ quyền.

## 2. Ba lớp định danh cần tách riêng

Trong một ứng dụng thực tế, nên phân biệt ít nhất ba khái niệm:

1. **Principal identity:** người dùng hoặc service account đã được xác thực.
2. **Conversation identity:** cuộc hội thoại mà request đang tiếp tục.
3. **Retrieval scope:** phạm vi dữ liệu được phép tìm trong request hiện tại.

Ví dụ cấu trúc nội bộ:

~~~java
public record AuthenticatedPrincipal(
    String subjectId,
    String tenantId
) {}

public record ConversationRef(
    String conversationId,
    String sessionId,
    String ownerSubjectId,
    String tenantId
) {}

public record RetrievalScope(
    String tenantId,
    String subjectId,
    Set<String> roles,
    Set<String> accessGroups
) {}
~~~

Đây là các kiểu dữ liệu do ứng dụng định nghĩa. `sessionId` là ID lưu lịch sử mà Spring AI sử dụng; ứng dụng có thể ánh xạ nó từ `conversationId` công khai.

Một request có thể mang conversationId do client gửi, nhưng server phải kiểm tra ID đó thuộc tenant và principal hiện tại. RetrievalScope được tạo từ thông tin xác thực và authorization policy phía server. Không lấy tenantId từ câu hỏi, prompt hoặc metadata do model tự sinh.

### Không dùng conversationId làm bằng chứng quyền

Một conversationId ngẫu nhiên, khó đoán giúp giảm khả năng dò ID nhưng không phải cơ chế authorization. Người dùng có thể nhận được ID qua URL, log, lịch sử trình duyệt hoặc một liên kết được chia sẻ.

Mỗi thao tác đọc, ghi, đổi tên, liệt kê, export hoặc xóa conversation cần kiểm tra quyền sở hữu hoặc quyền tham gia. Nếu request gửi ID của cuộc hội thoại thuộc tenant khác, server phải từ chối trước khi đọc lịch sử.

### Không dùng tenantId làm khóa lịch sử duy nhất

Nếu memory store chỉ được khóa bằng tenantId, tất cả người dùng trong cùng tenant có thể đọc chung lịch sử. Điều đó chỉ phù hợp với một cuộc hội thoại cộng tác được thiết kế rõ ràng và có ACL thành viên.

Thông thường, lịch sử phải được khóa theo session riêng cho từng conversation, còn tenant scope được dùng để giới hạn dữ liệu truy xuất.

## 3. Mô hình dữ liệu cho conversation và session

Có thể duy trì một bảng quản lý conversation ở tầng ứng dụng:

| Cột | Ý nghĩa |
|---|---|
| conversation_id | ID công khai của cuộc hội thoại |
| session_id | ID session nội bộ dùng bởi Spring AI |
| tenant_id | Tenant sở hữu cuộc hội thoại |
| owner_subject_id | Người tạo hoặc chủ sở hữu |
| status | ACTIVE, ARCHIVED hoặc CLOSED |
| created_at | Thời điểm tạo |
| updated_at | Thời điểm hoạt động gần nhất |
| expires_at | Thời điểm hết hạn nếu có |

Các ràng buộc dữ liệu nên bảo đảm:

- conversation_id duy nhất theo chính sách của hệ thống.
- session_id không bị gắn với hai conversation khác nhau.
- Mọi thao tác truy vấn conversation đều có điều kiện tenant và owner/ACL.
- Không cho phép đổi tenant của một conversation đang tồn tại bằng cách cập nhật tùy ý.
- Có chính sách xóa hoặc lưu trữ khi conversation hết hạn.

Một lựa chọn là dùng UUID ngẫu nhiên cho conversationId và sessionId. Một lựa chọn khác là dùng conversationId công khai rồi ánh xạ sang sessionId nội bộ. Nếu kho memory chỉ nhận một ID, hãy bảo đảm ID đó duy nhất trên toàn hệ thống hoặc dùng một khóa lưu trữ riêng có namespace rõ ràng.

Ví dụ ràng buộc trong cơ sở dữ liệu:

~~~sql
CREATE TABLE conversation (
    conversation_id VARCHAR(64) PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL UNIQUE,
    tenant_id VARCHAR(64) NOT NULL,
    owner_subject_id VARCHAR(128) NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NULL
);

CREATE INDEX idx_conversation_owner
    ON conversation (tenant_id, owner_subject_id, status);
~~~

Đây là schema minh họa. Tùy nghiệp vụ, có thể cần bảng conversation_member để hỗ trợ cuộc hội thoại nhiều người, hoặc bảng tenant_user_role để quản lý quyền thành viên.

### Tra cứu conversation theo quyền

Không nên tải conversation chỉ bằng ID rồi mới kiểm tra ở một bước UI. Hãy dùng truy vấn có điều kiện quyền ngay từ repository:

~~~java
Conversation conversation =
    conversationRepository
        .findByConversationIdAndTenantIdAndOwnerSubjectId(
            conversationId,
            principal.tenantId(),
            principal.subjectId()
        )
        .orElseThrow(ConversationNotFoundException::new);
~~~

Tên repository method là ví dụ do ứng dụng định nghĩa. Với conversation cộng tác, thay điều kiện owner bằng kiểm tra thành viên hoặc policy tương ứng.

Trả về 404 thay vì tiết lộ conversation có tồn tại ở tenant khác hay không là một lựa chọn thường dùng để giảm khả năng dò ID. Quy tắc phản hồi cần nhất quán trong toàn bộ API.

## 4. Session Memory trong Spring AI 2.1.0

Từ Spring AI 2.1.0, API `ChatMemory`, các repository của nó và `MessageChatMemoryAdvisor` đã bị deprecated để chuyển sang Session Memory; các API deprecated dự kiến bị loại bỏ ở Spring AI 3.0.0. Với ứng dụng mới, nên ưu tiên `SessionService`, `SessionRepository` và `SessionAdvisors`.

Session đại diện cho một cuộc hội thoại liên tục. Nó có ID, thời điểm tạo, thời điểm hết hạn và metadata. Các message cùng tool event được lưu trong event log của session. ChatClient sử dụng advisor để đọc active view và ghi sự kiện của lượt hiện tại.

Luồng khái quát:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Xác thực principal"]
    B --> C["Resolve tenant scope"]
    C --> D["Kiểm tra conversation ownership"]
    D --> E["Lấy sessionId"]
    E --> F["SessionAdvisors"]
    F --> G["Đọc lịch sử đúng session"]
    G --> H["Retrieval với tenant filter"]
    H --> I["Tạo context và gọi model"]
    I --> J["Ghi sự kiện vào session"]
    J --> K["Trả câu trả lời"]
~~~

`SessionAdvisors.session(sessionId)` đặt session ID cho một lần gọi ChatClient. Spring AI yêu cầu session ID ở mỗi request dùng session advisor; nếu thiếu, advisor ném lỗi thay vì dùng một session mặc định chung. Điều này ngăn nhiều người dùng vô tình ghi vào cùng lịch sử.

### Cấu hình SessionAdvisors

Ví dụ với Spring AI 2.1.0:

~~~java
@Bean
ChatClient chatClient(
        ChatModel chatModel,
        SessionService sessionService) {

    return ChatClient.builder(chatModel)
        .defaultAdvisors(
            SessionAdvisors.builder(sessionService).build()
        )
        .build();
}
~~~

Khi gọi:

~~~java
String answer = chatClient.prompt()
    .user("Xin nhắc lại điều kiện hoàn tiền.")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

`sessionId` phải được lấy từ conversation đã xác minh quyền sở hữu ở server. Không truyền thẳng ID tùy ý từ client vào advisor trước khi kiểm tra.

### Tạo session với metadata chủ sở hữu

Spring AI cho phép gắn metadata vào session khi tạo. Có thể lưu principal và tenant để hỗ trợ quản lý, liệt kê và kiểm toán:

~~~java
Session session = sessionService.create(
    CreateSessionRequest.builder()
        .timeToLive(Duration.ofDays(30))
        .metadata(
            SessionAttributes.PRINCIPAL_NAME,
            principal.subjectId()
        )
        .metadata("tenantId", principal.tenantId())
        .metadata(
            SessionAttributes.AGENT_NAME,
            "rag-support"
        )
        .build()
);
~~~

Các trường metadata là thông tin mô tả session. Việc lưu `tenantId` vào metadata không tự động áp dụng quyền cho retrieval hoặc bảo vệ mọi thao tác SessionService. Ứng dụng vẫn phải kiểm tra mapping conversation, principal và tenant ở mỗi request.

Nếu session đã tồn tại, metadata được truyền qua context khi tạo session không phải cách cập nhật tenant scope cho mỗi request. Tenant scope phải được resolve lại từ danh tính hiện tại và được kiểm tra với quyền sở hữu đã lưu.

## 5. Session ID và conversationId có cần giống nhau không?

Không bắt buộc. Có thể dùng cùng một UUID cho cả hai nếu ứng dụng chỉ có một lớp định danh và đã bảo đảm uniqueness toàn cục. Tuy nhiên, tách ID công khai khỏi session ID nội bộ giúp ứng dụng đổi storage hoặc thêm nhiều loại session mà không phải thay API client.

| Lựa chọn | Ưu điểm | Điều cần giữ |
|---|---|---|
| conversationId = sessionId | Ít bảng ánh xạ và dễ triển khai | ID duy nhất toàn hệ thống; vẫn phải kiểm tra quyền |
| conversationId ánh xạ sessionId | Tách API công khai khỏi storage nội bộ | Bảng mapping phải kiểm tra tenant/owner |
| Khóa vật lý có namespace tenant | Giảm va chạm khi store chỉ hỗ trợ khóa đơn | Tenant scope vẫn phải được xác minh độc lập |

Nếu dùng khóa vật lý dạng `tenantId:conversationId`, hãy coi đó là quy ước lưu trữ. Nó không thay thế RetrievalScope và không cho phép bỏ qua authorization. Không đưa tenantId do client gửi vào khóa trước khi server xác minh tenant hiện tại.

Với ứng dụng đa tenant, ID ngẫu nhiên toàn cục và bảng mapping có tenant/owner thường dễ kiểm soát hơn.

## 6. Tạo RetrievalScope từ danh tính đã xác thực

Tenant scope phải được xây dựng ở phía server sau khi Spring Security xác thực request. Nó có thể bao gồm:

- tenantId hiện tại.
- subject/user ID.
- role hoặc permission.
- access group mà người dùng là thành viên.
- classification level.
- project hoặc workspace được phép.
- thời hạn hoặc trạng thái truy cập nếu policy yêu cầu.

Ví dụ:

~~~java
public RetrievalScope resolveScope(Authentication authentication) {
    ApplicationPrincipal principal =
        (ApplicationPrincipal) authentication.getPrincipal();

    return authorizationService.resolveRetrievalScope(
        principal.subjectId(),
        principal.activeTenantId()
    );
}
~~~

Đây là code minh họa. `ApplicationPrincipal` và `authorizationService` là thành phần do ứng dụng định nghĩa.

Nếu người dùng có thể chuyển tenant, server phải xác minh họ là thành viên của tenant đích trước khi thay đổi active tenant. Không tin một trường `tenantId` trong JSON request chỉ vì người dùng đã đăng nhập.

### Tenant scope có thể chi tiết hơn tenantId

Hai người dùng trong cùng tenant có thể có quyền khác nhau. Ví dụ, nhóm nhân sự được xem chính sách nhân sự nhưng không được xem hồ sơ tài chính. Khi đó filter cần kết hợp tenant với access group hoặc classification:

~~~text
tenantId == 'tenant-a'
AND accessGroup IN ['support', 'public-policy']
AND status == 'PUBLISHED'
~~~

Biểu thức trên là mô tả logic. Cú pháp thực tế phải theo metadata filter được backend hỗ trợ.

## 7. Gắn tenant metadata khi nạp tài liệu

Mọi chunk đưa vào vector store cần có metadata tenant đáng tin cậy. Metadata này phải được lấy từ nguồn ingestion đã được xác thực hoặc registry tài liệu, không lấy từ nội dung do người dùng cuối nhập vào.

Ví dụ:

~~~java
Document chunk = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata("tenantId", authorizedTenantId)
    .metadata("docId", sourceDocumentId)
    .metadata("sourceVersion", sourceVersion)
    .metadata("accessGroup", accessGroup)
    .metadata("status", "PUBLISHED")
    .build();

vectorStore.add(List.of(chunk));
~~~

Các trường có thể gồm:

| Metadata | Mục đích |
|---|---|
| tenantId | Phân vùng dữ liệu theo tenant |
| docId | Định danh tài liệu nguồn |
| chunkId | Định danh đoạn |
| accessGroup | Nhóm người dùng được phép xem |
| classification | Mức phân loại dữ liệu |
| status | Trạng thái xuất bản |
| sourceVersion | Phiên bản nội dung |
| effectiveFrom/effectiveTo | Khoảng hiệu lực |
| language | Ngôn ngữ tài liệu |

Không cho phép người dùng sửa metadata tenant của chunk chỉ bằng cách gửi một request cập nhật nội dung. Ingestion service cần xác minh quyền trên tài liệu nguồn, gán tenantId từ registry và áp dụng quy tắc khi upsert hoặc xóa.

## 8. Áp dụng tenant filter cho VectorStore

Spring AI cung cấp `SearchRequest.filterExpression` để lọc metadata khi truy xuất. Có thể dùng biểu thức text hoặc `FilterExpressionBuilder`.

Ví dụ:

~~~java
FilterExpressionBuilder filters =
    new FilterExpressionBuilder();

Filter.Expression tenantFilter = filters.and(
    filters.eq("tenantId", scope.tenantId()),
    filters.eq("status", "PUBLISHED")
).build();

SearchRequest searchRequest = SearchRequest.builder()
    .query(question)
    .topK(8)
    .filterExpression(tenantFilter)
    .build();

List<Document> documents =
    vectorStore.similaritySearch(searchRequest);
~~~

`scope.tenantId()` phải đến từ RetrievalScope do server tạo. Không nội suy trực tiếp giá trị tenant từ prompt hoặc body của request.

Nếu người dùng có access group khác nhau, có thể bổ sung điều kiện quyền bằng FilterExpressionBuilder theo schema metadata mà backend hỗ trợ. Hãy kiểm tra implementation cụ thể có hỗ trợ các phép toán và kiểu dữ liệu cần dùng hay không.

### Filter phải được áp dụng trước khi tạo context

Không truy xuất tất cả tenant rồi lọc bằng Java sau khi nhận kết quả. Khi đó dữ liệu ngoài quyền có thể đã đi vào:

- Bộ nhớ ứng dụng.
- Reranker.
- Log hoặc tracing.
- Cache.
- Prompt của model.
- Tool hoặc dịch vụ bên ngoài.

Hãy đẩy filter xuống vector store hoặc search backend để candidate generation chỉ xét dữ liệu được phép. Có thể kiểm tra tenant metadata lần nữa sau retrieval như một lớp phòng vệ bổ sung.

Nếu backend không hỗ trợ một filter quan trọng, ứng dụng phải chọn cách triển khai khác hoặc từ chối truy vấn. Không được âm thầm bỏ filter và tiếp tục tìm trên toàn bộ index.

## 9. Tách conversation memory khỏi knowledge retrieval

Lịch sử hội thoại và kho tri thức có mục đích khác nhau.

| Thành phần | Nội dung | Phạm vi |
|---|---|---|
| Session memory | Message, tool call, tool result và trạng thái hội thoại | Một session/conversation |
| Knowledge VectorStore | Chunk từ tài liệu nghiệp vụ, hướng dẫn, chính sách | Tenant và quyền tài liệu |
| Retrieval context | Các chunk được chọn cho request hiện tại | Tenant scope hiện tại |
| Conversation metadata | Chủ sở hữu, tenant, trạng thái và thời hạn | ACL của conversation |

Không đưa toàn bộ message hội thoại vào một vector index dùng chung rồi tìm kiếm mà thiếu filter session và tenant. Nếu cần semantic recall trên lịch sử, hãy lưu metadata sessionId, tenantId và owner/access group, sau đó lọc theo tất cả phạm vi cần thiết.

Một user có thể có quyền truy cập knowledge base của tenant nhưng không có quyền xem mọi cuộc hội thoại của đồng nghiệp. Ngược lại, một cuộc hội thoại có thể được chia sẻ trong nhóm nhưng không được phép truy xuất mọi tài liệu của tenant. Hai ACL cần được kiểm tra độc lập.

## 10. Dùng tenant scope với QuestionAnswerAdvisor hoặc RAG mô đun

Khi dùng advisor tự động, cần bảo đảm retriever bên trong nhận được filter từ request đã xác thực. Không cấu hình một filter tenant cố định trong singleton ChatClient nếu ứng dụng phục vụ nhiều tenant.

Có hai hướng:

1. Dùng advisor/retriever có thể nhận filter theo từng request và chỉ truyền giá trị từ server.
2. Tách retrieval thành service riêng, truyền RetrievalScope tường minh, rồi đưa Document đã lọc vào bước generation cùng session advisor.

Ví dụ service retrieval:

~~~java
public List<Document> retrieve(
        String question,
        RetrievalScope scope) {

    FilterExpressionBuilder filters =
        new FilterExpressionBuilder();

    Filter.Expression expression = filters.and(
        filters.eq("tenantId", scope.tenantId()),
        filters.in(
            "accessGroup",
            scope.accessGroups().toArray(String[]::new)
        )
    ).build();

    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .filterExpression(expression)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

Đây là skeleton minh họa; overload của `in` và cách ánh xạ collection cần theo phiên bản Spring AI cùng backend đang dùng. Nếu backend không hỗ trợ kiểu điều kiện này, có thể tạo filter tương ứng qua native client.

Sau khi retrieval đã hoàn tất với scope được xác minh, phần generation có thể sử dụng session riêng:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

Ví dụ này minh họa riêng hai trách nhiệm: retrieval service nhận tenant scope; SessionAdvisors nhận sessionId. Trong ứng dụng hoàn chỉnh, context đã lọc cần được bổ sung vào prompt theo template hoặc advisor phù hợp.

## 11. Kết hợp nhiều retriever và hybrid search

Nếu RAG dùng vector search, lexical search, SQL hoặc API nghiệp vụ, mọi nhánh phải nhận cùng retrieval scope đã được xác thực.

Ví dụ:

~~~mermaid
flowchart TD
    A["Authenticated principal"] --> B["Authorization service"]
    B --> C["RetrievalScope"]
    C --> D1["Vector retriever + tenant filter"]
    C --> D2["Lexical retriever + tenant filter"]
    C --> D3["Business API + authorization"]
    D1 --> E["Fusion và deduplication"]
    D2 --> E
    D3 --> E
    E --> F["Reranker"]
    F --> G["Context builder"]
    G --> H["ChatModel"]
~~~

Các lỗi thường gặp:

- Vector branch có tenant filter nhưng lexical branch tìm toàn index.
- SQL query lọc tenant nhưng tool API không kiểm tra tenant.
- Reranker nhận candidate trước khi kiểm tra quyền.
- DocumentJoiner hợp nhất kết quả của hai tenant do ID không đủ namespace.
- Citation resolver lấy nguồn theo docId nhưng không xác minh tenant.
- Fallback khi một retriever lỗi chuyển sang tìm kiếm toàn cục.

Fusion không phải nơi áp dụng quyền lần đầu. Mỗi retriever phải chỉ trả dữ liệu đã được phép. Có thể kiểm tra lại provenance sau fusion để phát hiện lỗi adapter.

## 12. Bảo vệ cache theo conversation và tenant

Cache trong RAG có thể lưu embedding query, danh sách candidate, context, câu trả lời hoặc kết quả tool. Cache key phải phản ánh mọi yếu tố làm thay đổi quyền và kết quả.

Ví dụ thành phần cache key:

~~~text
tenantId
+ authorizationScopeFingerprint
+ indexVersion
+ retrievalStrategy
+ normalizedQueryHash
~~~

Nếu câu trả lời phụ thuộc lịch sử, cần thêm session/conversation identity hoặc version của session view:

~~~text
tenantId
+ authorizationScopeFingerprint
+ sessionId
+ sessionEventVersion
+ promptVersion
+ modelVersion
~~~

Không dùng riêng query text làm cache key. Hai tenant hỏi cùng một câu có thể có tài liệu và câu trả lời khác nhau. Ngay cả trong cùng tenant, hai người dùng có access group khác nhau cũng có thể có kết quả khác.

Không chia sẻ cache chứa conversation memory giữa các session. Khi quyền của người dùng thay đổi, cache theo authorization scope cũ phải hết hiệu lực hoặc được tái kiểm tra.

## 13. Kiểm soát tool và nguồn dữ liệu bên ngoài

Tool được gọi trong một conversation có thể truy cập dữ liệu nghiệp vụ. Mỗi tool phải nhận tenant scope từ context đáng tin cậy và xác minh quyền trước khi đọc hoặc ghi.

Các nguyên tắc:

- Không lấy tenantId từ lời nhắc của model.
- Không coi conversationId là tenant authorization.
- Truyền scope qua một context object được server tạo.
- Tool tự xác minh quyền ở service sở hữu dữ liệu.
- Không cho model tự thay đổi tenant hoặc access group.
- Với thao tác ghi, kiểm tra quyền và trạng thái tài nguyên trước khi thực hiện.
- Ghi audit event với principal, tenant, conversation và tool action.
- Giới hạn dữ liệu trả về cho model ở mức cần thiết.

Nếu bật tính năng đưa session ID vào tool context, hãy cân nhắc rằng mọi tool trong lượt gọi có thể nhìn thấy session ID và MCP server có thể nhận nó như request metadata. Chỉ bật khi các tool thực sự cần thông tin đó và được tin cậy.

## 14. Session metadata và quyền sở hữu trong Spring AI

Trong Session Memory 2.1.0, Session không có một thuộc tính owner riêng. Chủ sở hữu được lưu trong metadata, theo quy ước `SessionAttributes.PRINCIPAL_NAME`. Session repository hỗ trợ tìm session theo metadata principal; JDBC repository mặc định index principal name.

Có thể bổ sung tenantId vào metadata và cấu hình repository index thuộc tính tenant nếu cần tìm danh sách session theo tenant:

~~~java
JdbcSessionRepository repository =
    JdbcSessionRepository.builder()
        .dataSource(dataSource)
        .indexedAttributes(Set.of("tenantId"))
        .build();
~~~

Tài liệu Spring AI mô tả `indexedAttributes` là các metadata key được index bổ sung ngoài principal name. Kiểu builder và dependency cần theo phiên bản Spring AI đang dùng.

Tuy nhiên, index metadata chỉ giúp truy vấn nhanh. Nó không tự áp dụng authorization. Repository vẫn là nơi lưu session; ứng dụng chịu trách nhiệm xác minh session có thuộc tenant và principal hiện tại trước khi gọi advisor hoặc trả lịch sử.

Không nên chỉ gọi `sessionService.findById(sessionId)` với ID từ client rồi trả nội dung. Hãy kết hợp kiểm tra mapping conversation và quyền truy cập ở application service.

## 15. EventFilter không phải tenant filter

Session Memory có các bộ lọc sự kiện:

- `EventFilter` quyết định event nào trong session được đọc vào prompt.
- `MessageFilter` quyết định message nào được lưu vào session.

Hai bộ lọc này điều khiển lịch sử hội thoại. Chúng không giới hạn tài liệu trong VectorStore.

Ví dụ, `EventFilter.lastN(10)` có thể giới hạn số lượt lịch sử được đưa vào prompt. Nó không có nghĩa là chỉ truy xuất 10 tài liệu hoặc chỉ truy xuất tài liệu thuộc tenant hiện tại.

Tương tự, `MessageFilter` có thể ngăn lưu một số message theo chính sách, nhưng không thay thế việc kiểm tra quyền trên dữ liệu nghiệp vụ.

Hãy đặt tên biến rõ ràng như `sessionEventFilter` và `tenantDocumentFilter` để tránh dùng nhầm hai loại filter.

## 16. Lưu ý về ChatMemory ở các phiên bản cũ

Trong các phiên bản Spring AI trước 2.1.0, ứng dụng có thể dùng `ChatMemory` và `MessageChatMemoryAdvisor`. Conversation ID phải được truyền cho mỗi lần gọi advisor qua `ChatMemory.CONVERSATION_ID`; không nên dùng một ID mặc định chung.

Ví dụ kiểu API cũ:

~~~java
String answer = chatClient.prompt()
    .user(question)
    .advisors(a ->
        a.param(ChatMemory.CONVERSATION_ID, conversationId)
    )
    .call()
    .content();
~~~

Giá trị conversationId vẫn phải được server resolve sau khi kiểm tra quyền. Tenant filter vẫn phải được tạo riêng cho retriever.

Từ Spring AI 2.1.0, ChatMemory API và MessageChatMemoryAdvisor đã deprecated để chuyển sang Session Memory. Khi nâng cấp, có thể ánh xạ conversationId cũ sang Session ID mới và giữ bảng mapping tenant/owner. Không chuyển mọi message vào một session chung theo tenant.

## 17. Xử lý request đồng thời trong cùng conversation

Hai request đồng thời cùng ghi vào một session có thể làm message của hai lượt chat xen kẽ. Tài liệu Session Memory Spring AI 2.1.0 nêu rõ một session chỉ nên có một call đang chạy tại một thời điểm; ứng dụng cần serialize các call theo session.

Có thể dùng:

- Hàng đợi theo sessionId.
- Distributed lock theo sessionId nếu nhiều instance cùng phục vụ.
- Trạng thái turn đang chạy và cơ chế từ chối hoặc chờ request tiếp theo.
- Optimistic concurrency khi ứng dụng ghi event tùy chỉnh.

Không khóa theo tenant vì các conversation khác nhau trong cùng tenant có thể chạy đồng thời. Khóa theo conversation/session giúp giữ đúng thứ tự của lịch sử.

Ví dụ:

~~~text
Tenant A
  conversation-01: request được xử lý tuần tự
  conversation-02: có thể chạy song song với conversation-01
  conversation-03: có thể chạy song song với conversation-01

Tenant B
  conversation-04: độc lập với các conversation của Tenant A
~~~

SessionRepository có thể thread-safe nhưng điều đó không đồng nghĩa hai lượt chat đồng thời trên cùng session có thứ tự ngữ nghĩa đúng.

## 18. Vòng đời, TTL và xóa dữ liệu

Conversation và tenant knowledge có vòng đời khác nhau.

Khi người dùng đóng conversation:

- Có thể archive session.
- Có thể xóa session theo chính sách.
- Có thể giữ audit metadata theo thời hạn.
- Không tự động xóa knowledge document dùng chung của tenant.

Khi tenant bị xóa hoặc hết hợp đồng:

- Thu hồi quyền truy cập tenant ngay.
- Xóa hoặc cách ly tài liệu trong vector và lexical index theo chính sách.
- Xóa session thuộc tenant.
- Xóa cache, bản sao context và dữ liệu trung gian.
- Xử lý log, export và bản sao lưu theo retention policy.

Session TTL chỉ quản lý thời hạn của session. Nó không tự xóa tài liệu tenant trong vector store hoặc cache của ứng dụng. Cần một quy trình cleanup có thể kiểm tra và chạy lại an toàn.

Nếu dùng Spring AI Session JDBC, session và event được lưu trong các bảng riêng. Ứng dụng cần gọi cơ chế dọn session hết hạn theo lịch; không giả định mọi session expired sẽ tự động bị xóa ngay lập tức.

## 19. Chọn cách phân vùng vector store

Có ba hướng phổ biến:

| Cách phân vùng | Đặc điểm | Phù hợp |
|---|---|---|
| Shared index + metadata filter | Một index chứa nhiều tenant, truy vấn lọc theo tenant | Nhiều tenant, dữ liệu có schema chung, cần tối ưu vận hành |
| Namespace/collection theo tenant | Mỗi tenant có vùng dữ liệu riêng trong cùng backend | Cần phân vùng rõ hơn nhưng vẫn dùng chung hạ tầng |
| Database/cluster riêng | Tách hạ tầng lưu trữ theo tenant | Yêu cầu cô lập cao, dữ liệu nhạy cảm hoặc chính sách hợp đồng đặc biệt |

Shared index giảm chi phí quản lý nhưng phụ thuộc vào việc mọi truy vấn đều áp dụng filter chính xác. Namespace hoặc collection riêng giúp giảm rủi ro truy xuất chéo do quên filter, nhưng cần quản lý nhiều vùng dữ liệu. Database/cluster riêng tăng mức cô lập nhưng tăng chi phí vận hành.

Không có một lựa chọn đúng cho mọi hệ thống. Hãy căn cứ vào yêu cầu bảo mật, số tenant, kích thước dữ liệu, khả năng filter của backend, quy định lưu trữ và chi phí.

Dù chọn phương án nào, vẫn cần kiểm tra quyền ở application layer. Việc dùng namespace riêng không có nghĩa conversationId có thể bỏ qua authorization.

## 20. Quan sát và kiểm toán

Một trace của request RAG hội thoại nên liên kết được các thành phần nhưng không để lộ dữ liệu nhạy cảm.

Thông tin hữu ích:

| Trường | Mục đích |
|---|---|
| requestId | Theo dõi một HTTP request |
| principalRef | Định danh chủ thể đã xác thực theo dạng an toàn |
| tenantRef | Tenant đang hoạt động |
| conversationRef | ID hội thoại hoặc giá trị đã băm |
| sessionRef | Session nội bộ |
| authorizationDecision | Kết quả kiểm tra quyền |
| retrievalScopeVersion | Phiên bản policy hoặc fingerprint scope |
| indexVersion | Phiên bản knowledge index |
| retrievedChunkIds | Các chunk được chọn |
| retrievalFilterApplied | Xác nhận filter đã được áp dụng |
| cachePartition | Phạm vi cache |
| toolName | Tool được gọi |
| latencyByStage | Độ trễ từng bước |
| resultStatus | Thành công, từ chối, partial hoặc lỗi |

Không ghi toàn bộ conversation history, prompt hoặc nội dung tài liệu vào log mặc định. Nếu cần lưu để điều tra, hãy dùng cơ chế truy cập có kiểm soát, che dữ liệu và thời hạn lưu phù hợp.

Khi phát hiện retrieval chéo tenant, cần có đủ dấu vết để xác định request nào, retriever nào và filter nào đã được sử dụng.

## 21. Lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Hai người dùng thấy cùng lịch sử | Dùng tenantId hoặc một ID mặc định làm conversation ID | Cấp session riêng và xác minh owner |
| Người dùng đoán được conversationId và đọc lịch sử người khác | Coi ID ngẫu nhiên là authorization | Kiểm tra tenant/owner/ACL ở mọi endpoint |
| Câu hỏi trong tenant A trả tài liệu tenant B | Thiếu filter hoặc lấy tenant từ client | Tạo RetrievalScope phía server và lọc trước retrieval |
| Memory đúng tenant nhưng knowledge sai tenant | Chỉ kiểm tra session ownership | Áp dụng tenant filter độc lập cho mọi retriever |
| Vector search đã lọc nhưng lexical search không lọc | Chỉ bảo vệ một nhánh hybrid | Truyền cùng scope cho tất cả retriever |
| Citation dẫn đến nguồn ngoài quyền | Resolve citation theo docId mà không kiểm tra tenant | Xác minh quyền trước khi trả nguồn |
| Cache trả câu trả lời của tenant khác | Cache key chỉ có query text | Thêm tenant và authorization scope vào cache key |
| Hai lượt chat bị xen kẽ | Concurrent call trên cùng session | Serialize theo sessionId |
| Đổi tenant nhưng vẫn dùng session cũ | Không kiểm tra lại mapping và quyền | Xác minh conversation/session theo tenant hiện tại |
| Xóa conversation nhưng vẫn còn dữ liệu liên quan | Chỉ xóa session, bỏ qua cache và dữ liệu phụ | Dùng lifecycle cleanup theo từng loại dữ liệu |
| EventFilter bị dùng như ACL | Nhầm filter lịch sử với filter tài liệu | Tách session filter và tenant document filter |
| Metadata tenant bị người dùng sửa | Tin metadata từ client hoặc file nạp | Gán tenant từ ingestion authorization phía server |

## 22. Bài thực hành: hai tenant, hai cuộc hội thoại

Tạo một ứng dụng thử nghiệm có hai tenant:

- Tenant A: chứa tài liệu chính sách hoàn tiền và giao hàng của Công ty A.
- Tenant B: chứa tài liệu chính sách hoàn tiền và bảo hành của Công ty B.

Tạo hai người dùng, mỗi người có quyền trong một tenant. Mỗi người mở ít nhất hai cuộc hội thoại.

Thực hiện:

1. Xác thực user A và resolve RetrievalScope của Tenant A.
2. Tạo conversationId và sessionId riêng cho cuộc hội thoại thứ nhất.
3. Lưu principal và tenantId vào metadata session.
4. Nạp tài liệu Tenant A với metadata tenantId tương ứng.
5. Tạo conversation thứ hai cho cùng user A và xác nhận lịch sử độc lập.
6. Xác thực user B, tạo session riêng và nạp tài liệu Tenant B.
7. Gửi cùng một câu hỏi về thời hạn hoàn tiền ở cả hai tenant.
8. Xác nhận mỗi câu trả lời chỉ dùng tài liệu thuộc tenant tương ứng.
9. Thử gửi conversationId của user A trong request của user B; yêu cầu server từ chối trước khi đọc history.
10. Thử thay tenantId trong body request; xác nhận server bỏ qua giá trị đó và dùng tenant scope từ authentication.
11. Thử hybrid retrieval và kiểm tra mọi nhánh có cùng tenant filter.
12. Thử cache bằng cùng query ở hai tenant; xác nhận cache không trả chéo.
13. Gửi hai request đồng thời vào cùng session; xác nhận chúng được tuần tự hóa.
14. Xóa conversation thứ nhất và kiểm tra session/event đã được xử lý theo retention policy, knowledge base tenant vẫn còn.
15. Xóa tenant thử nghiệm và xác nhận quy trình cleanup xóa dữ liệu theo chính sách.

Bài thực hành đạt khi:

- Mỗi conversation giữ lịch sử riêng.
- Một tenant có thể có nhiều conversation.
- Tenant scope được resolve từ principal đã xác thực.
- Không thể đọc session chỉ bằng cách biết conversationId.
- Vector, lexical, tool, cache và citation đều tuân thủ cùng authorization scope.
- Hai lượt trên cùng session không xen kẽ.
- Việc xóa conversation không xóa nhầm knowledge dùng chung của tenant.

## 23. Checklist trước khi phát hành RAG hội thoại đa tenant

- [ ] conversationId và tenantId là hai trường độc lập.
- [ ] Mỗi conversation có session ID riêng hoặc mapping duy nhất.
- [ ] Conversation ID không được xem là credential hoặc authorization token.
- [ ] Server kiểm tra tenant, owner hoặc participant trước khi đọc/ghi session.
- [ ] Tenant scope được tạo từ danh tính và policy đã xác thực.
- [ ] Không nhận tenantId từ prompt hoặc model output.
- [ ] Session metadata lưu principal và tenant khi cần quản lý.
- [ ] SessionRepository metadata index được cấu hình đúng nếu cần tìm theo tenant.
- [ ] Mọi Document có tenant metadata đáng tin cậy từ ingestion.
- [ ] Mọi retriever và hybrid branch áp dụng cùng retrieval scope.
- [ ] Filter được thực hiện trước khi candidate đi vào context/reranker.
- [ ] Citation resolver kiểm tra nguồn và quyền trước khi trả link.
- [ ] Cache key chứa tenant và authorization scope.
- [ ] Tool không tự nhận tenant hoặc quyền từ model.
- [ ] Request đồng thời trên cùng session được tuần tự hóa.
- [ ] EventFilter không bị dùng thay cho tenant ACL.
- [ ] TTL và cleanup bao phủ session, cache, vector và dữ liệu phụ.
- [ ] Có kiểm thử IDOR và truy xuất chéo tenant.
- [ ] Trace hỗ trợ điều tra mà không làm lộ nội dung nhạy cảm.
- [ ] Đã xác định chính sách lưu trữ và xóa dữ liệu theo tenant.

`conversationId` giữ đúng mạch hội thoại; tenant scope giới hạn những gì cuộc hội thoại được phép biết. Trong SPRING_AI_RAG, hãy resolve session sau khi kiểm tra quyền sở hữu, resolve RetrievalScope từ principal ở mỗi request và áp dụng scope đó cho tất cả nguồn dữ liệu. Khi hai phạm vi được giữ độc lập, ứng dụng có thể duy trì nhiều cuộc hội thoại trong cùng tenant, hỗ trợ nhiều tenant trên cùng hạ tầng và giảm nguy cơ rò rỉ lịch sử hoặc tài liệu giữa các khách hàng.

## 24. Tài liệu tham khảo

- Spring AI 2.1.0 — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI 2.1.0 — Session Concepts: https://docs.spring.io/spring-ai/reference/api/session/concepts.html
- Spring AI 2.1.0 — ChatClient Integration: https://docs.spring.io/spring-ai/reference/api/session/chat-client.html
- Spring AI 2.1.0 — JDBC Session Repository: https://docs.spring.io/spring-ai/reference/api/session/jdbc.html
- Spring AI 2.1.0 — Chat Memory and migration notes: https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI 2.1.0 — Vector Databases and Metadata Filters: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI 2.1.0 — ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html

