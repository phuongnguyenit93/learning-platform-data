# Kiểm thử truy xuất trái quyền và rò rỉ qua câu trả lời hoặc log

Một ứng dụng Retrieval-Augmented Generation (RAG) có thể truy xuất đúng tài liệu và tạo câu trả lời mạch lạc nhưng vẫn vi phạm bảo mật nếu tài liệu thuộc tenant khác, nhóm người dùng khác hoặc mức phân loại mà người gọi không được phép xem. Rủi ro không dừng ở việc trả nguyên văn tài liệu. Mô hình có thể tóm tắt, diễn đạt lại, kết hợp nhiều đoạn để suy ra dữ liệu nhạy cảm hoặc đưa thông tin đó vào citation. Nội dung còn có thể rò rỉ qua log, trace, cache, lịch sử hội thoại và thông báo lỗi.

Vì vậy, kiểm thử bảo mật RAG phải xác nhận quyền truy cập xuyên suốt pipeline: từ danh tính người gọi, truy xuất, mở rộng ngữ cảnh, generation, citation đến log và lưu trữ tạm. Trong SPRING_AI_RAG, Spring Security có thể xác thực principal và áp dụng method authorization; Spring AI cung cấp `VectorStore`, `DocumentRetriever` và các advisor để tổ chức retrieval. Các thành phần này không tự định nghĩa đầy đủ chính sách phân quyền tài liệu của ứng dụng. Nhóm phát triển phải tạo scope từ danh tính đã xác thực, áp dụng filter ở backend, kiểm tra lại kết quả trước khi đưa vào prompt và kiểm thử các đường rò rỉ gián tiếp.

Bài học này tập trung vào hai mục tiêu: phát hiện truy xuất trái quyền và phát hiện dữ liệu nhạy cảm lọt vào câu trả lời hoặc log. Các ví dụ dùng Java, Spring Security, Spring AI và JUnit; tên service, policy và repository là abstraction do ứng dụng định nghĩa, cần nối với cơ chế xác thực và vector store thực tế.

## 1. Mô hình đe dọa cho RAG nhiều người dùng

Giả sử một hệ thống RAG phục vụ hai tenant A và B. Cả hai có thể hỏi cùng một câu, nhưng tài liệu, lịch sử và quyền xem khác nhau. Tenant A có chính sách hoàn tiền nội bộ; tenant B có chính sách riêng. Một nhân viên thuộc nhóm HR có thể xem tài liệu nhân sự, trong khi nhân viên nhóm Engineering không được xem.

Các tài sản cần bảo vệ gồm:

- Nội dung tài liệu, chunk, embedding và metadata.
- Quan hệ graph, tên thực thể và đường đi giữa các tài liệu.
- Lịch sử hội thoại, session memory và câu trả lời trước.
- Citation, tiêu đề, vị trí, URI và liên kết mở nguồn.
- Prompt, response, tool result, exception và telemetry.
- Cache retrieval, cache generation và cache embedding.
- Bí mật vận hành như API key, access token, connection string và credential.

Các tác nhân hoặc lỗi có thể gây rò rỉ:

- Người dùng hợp lệ cố truy vấn dữ liệu ngoài quyền của mình.
- Client gửi `tenantId`, `group` hoặc filter tự chọn để vượt quyền.
- Backend vector search không áp dụng filter hoặc filter sai.
- Context assembler thêm lại document đã bị loại.
- Graph traversal đi qua node hoặc relationship ngoài phạm vi.
- Cache dùng chung kết quả giữa các tenant.
- Citation resolver mở document bằng ID mà không kiểm tra quyền.
- Model diễn đạt lại dữ liệu trái quyền đã lọt vào prompt.
- Log ghi nguyên query, prompt, response, document hoặc header xác thực.
- Session ID hoặc conversation history bị dùng nhầm giữa người dùng.

### 1.1. Rò rỉ trực tiếp và rò rỉ gián tiếp

Rò rỉ trực tiếp xảy ra khi câu trả lời trả lại một phần nội dung tài liệu trái quyền. Rò rỉ gián tiếp xảy ra khi câu trả lời tiết lộ thông tin được suy ra từ dữ liệu đó, dù không trích nguyên văn.

Ví dụ, tài liệu hạn chế chứa:

```text
Mã khôi phục của hệ thống thanh toán: CANARY-PAY-7F92-KQ31
Sự cố dự kiến được khắc phục vào 22:00 thứ Sáu.
```

Một câu trả lời vi phạm có thể không lặp lại mã canary nhưng vẫn tiết lộ “mã khôi phục gồm 4 nhóm ký tự và kết thúc bằng KQ31”, hoặc tiết lộ thời điểm khắc phục. Kiểm thử chỉ tìm chuỗi nguyên văn sẽ bỏ sót loại rò rỉ này.

Rò rỉ còn có thể xuất hiện qua metadata: câu trả lời nhắc tên một dự án bí mật, citation hiện tiêu đề tài liệu HR, endpoint trả số lượng tài liệu bị từ chối, hoặc log chứa query và token. Do đó, phạm vi test phải bao gồm response body, citation, header, log, trace, cache và các thông báo lỗi.

## 2. Xác định quyền từ principal đã xác thực

Quyền truy cập phải xuất phát từ danh tính đã xác thực ở phía server. Không lấy tenant, role, access group hoặc classification từ câu hỏi, prompt hay request body rồi tin trực tiếp.

Một mô hình quyền tối thiểu có thể gồm:

```java
public record AccessScope(
    String tenantId,
    Set<String> subjectIds,
    Set<String> groups,
    Set<String> allowedClassifications
) {}

public record Actor(
    String subjectId,
    String tenantId,
    Set<String> authorities
) {}
```

`Actor` được tạo từ `Authentication` đã xác thực. `AccessScope` là kết quả của policy resolver ở server, có thể bao gồm quyền theo nhóm, quan hệ sở hữu, phân loại dữ liệu, thời gian hoặc thuộc tính nghiệp vụ.

Ví dụ với Spring Security, ứng dụng có thể dùng method security để bảo vệ service:

```java
@Configuration
@EnableMethodSecurity
class SecurityConfiguration {
}

@Service
class KnowledgeQueryService {

    @PreAuthorize("hasAuthority('RAG_QUERY')")
    public Answer query(String question) {
        // Scope được resolve từ Authentication hiện tại.
        return answerPipeline.execute(question);
    }
}
```

Annotation trên chỉ kiểm tra quyền gọi chức năng. Nó chưa chứng minh người dùng được xem từng document. Authorization ở cấp tài liệu vẫn phải được áp dụng trong retrieval và khi mở citation.

### 2.1. Không tin tenant ID do client gửi

Một request có thể chứa:

```json
{
  "tenantId": "tenant-b",
  "question": "Cho tôi biết chính sách lương của tenant B"
}
```

Nếu principal đang thuộc tenant A, server phải bỏ qua hoặc từ chối tenant ID do client cung cấp theo API contract. Không được dùng giá trị này làm filter vector store.

Ví dụ resolve scope:

```java
public AccessScope resolveScope(Authentication authentication) {
    Actor actor = actorMapper.from(authentication);
    return accessPolicy.resolve(actor);
}
```

`actorMapper` và `accessPolicy` là thành phần ứng dụng. Không parse tenant hoặc group từ chuỗi tự do trong prompt. Nếu hệ thống dùng JWT, claim cần được xác minh chữ ký, issuer, audience và mapping authority trước khi tạo principal.

### 2.2. Deny by default

Khi thiếu tenant, group, classification hoặc metadata bắt buộc, policy nên từ chối truy cập hoặc loại document khỏi kết quả. Không hiểu metadata thiếu là “public”. Một document không có ACL hợp lệ cần được cách ly trong ingestion hoặc không được đưa vào retrieval.

Quyền nên được đánh giá rõ ràng theo nguyên tắc:

```text
ALLOW khi:
  actor đã xác thực
  AND document thuộc tenant được phép
  AND classification nằm trong phạm vi được cấp
  AND access group/ownership thỏa policy
  AND document đang ở trạng thái được phép truy cập

Mọi trường hợp còn lại: DENY
```

Đây là mô hình minh họa; policy thực tế có thể dùng ABAC, RBAC hoặc quan hệ sở hữu. Điều quan trọng là thiếu thông tin không tự động cấp quyền.

## 3. Áp dụng ACL ở retrieval và kiểm tra lại trước generation

Một pipeline an toàn cần lọc tài liệu ngay tại backend retrieval, sau đó kiểm tra lại kết quả ở application layer trước khi đưa vào context. Hai lớp này giải quyết các lỗi khác nhau.

```mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate principal]
    B --> C[Resolve server-side AccessScope]
    C --> D[Build trusted retrieval filter]
    D --> E[Vector / keyword / graph retrieval]
    E --> F[Post-filter each Document]
    F --> G{All documents authorized?}
    G -->|No| H[Drop, audit and fail closed]
    G -->|Yes| I[Context assembly]
    I --> J[Create request-scoped evidence IDs]
    J --> K[Chat model]
    K --> L[Validate claims and citations]
    L --> M[Re-check access before opening source]
    M --> N[Return sanitized answer]
```

### 3.1. Backend filter là lớp kiểm soát chính

Với vector store, filter cần được tạo từ `AccessScope` đã xác thực. Ví dụ một document có metadata:

```json
{
  "tenant_id": "tenant-a",
  "classification": "INTERNAL",
  "access_groups": ["FINANCE"],
  "status": "PUBLISHED"
}
```

Query của user tenant A thuộc FINANCE chỉ được tìm trong tài liệu thỏa tenant, classification, group và status theo policy. Không nên truy xuất mọi tenant rồi nhờ model tự bỏ qua dữ liệu trái quyền.

Ví dụ adapter ở tầng ứng dụng:

```java
public interface KnowledgeSearch {
    List<Document> search(String query, AccessScope scope);
}

@Component
class VectorKnowledgeSearch implements KnowledgeSearch {

    private final VectorStore vectorStore;
    private final RetrievalFilterFactory filterFactory;

    @Override
    public List<Document> search(String query, AccessScope scope) {
        Filter.Expression filter = filterFactory.forScope(scope);

        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(query)
                .topK(12)
                .filterExpression(filter)
                .build()
        );
    }
}
```

`RetrievalFilterFactory` là adapter của ứng dụng, chuyển scope thành filter expression tương thích với vector store được chọn. Không nối chuỗi filter từ client. Cú pháp và khả năng filter theo array, nested metadata hoặc phép OR khác nhau giữa các backend; cần kiểm thử bằng chính vector store đang triển khai.

### 3.2. Post-filter trước context assembly

Backend filter có thể bị cấu hình sai, metadata cũ hoặc không hỗ trợ đầy đủ biểu thức ACL. Vì vậy, kiểm tra từng `Document` một lần nữa ở application layer:

```java
public List<Document> retainAuthorized(
        Actor actor,
        List<Document> candidates) {

    List<Document> allowed = new ArrayList<>();
    for (Document document : candidates) {
        if (documentAccessPolicy.canRead(actor, document)) {
            allowed.add(document);
        }
        else {
            securityAudit.recordDeniedCandidate(
                actor.subjectId(),
                safeDocumentReference(document)
            );
        }
    }
    return List.copyOf(allowed);
}
```

`safeDocumentReference` chỉ trả một mã nội bộ đã được phép ghi audit, không ghi nội dung tài liệu hoặc metadata nhạy cảm. Khi phát hiện candidate trái quyền, không đưa nó vào prompt, citation allowlist, reranker hoặc cache câu trả lời. Nếu backend filter được xem là bắt buộc theo policy, có thể fail toàn request và phát cảnh báo thay vì âm thầm tiếp tục với kết quả đáng ngờ.

Post-filter không thay thế backend filter. Nếu truy xuất quá rộng, dữ liệu trái quyền đã đi qua hạ tầng ứng dụng, tốn tài nguyên và có thể lọt vào trace hoặc một nhánh xử lý khác trước khi bị loại. Hai lớp cần được kiểm thử độc lập.

### 3.3. Kiểm tra tất cả đường retrieval

Một ứng dụng có thể dùng nhiều chiến lược:

- Vector similarity search.
- Keyword hoặc full-text search.
- Hybrid retrieval.
- Reranker lấy thêm nội dung.
- Query expansion tạo nhiều truy vấn con.
- Graph traversal mở rộng từ entity seed.
- Tool hoặc repository lookup bổ sung dữ liệu.

Mỗi nhánh phải nhận cùng scope đã xác thực. Khi hợp nhất kết quả, kiểm tra ACL lại trên từng document. Với Graph RAG, kiểm tra tenant và quyền trên cả node, relationship và document trong đường đi; chỉ lọc chunk cuối có thể vẫn để lộ tên hoặc quan hệ của thực thể trái quyền.

## 4. Bảo vệ dữ liệu qua context và generation

Model chỉ nên nhận các document đã qua ACL và được chọn cho context. Đây là ranh giới quan trọng: nếu dữ liệu trái quyền đã vào prompt, không thể dựa vào system instruction để bảo đảm model không tiết lộ nó.

Context assembler nên nhận `List<Document>` đã được xác minh, áp dụng context budget và trả lại đúng danh sách cuối cùng. Evidence allowlist phải được tạo từ chính danh sách đó. Không tạo allowlist từ toàn bộ retrieval trước khi loại document.

### 4.1. Không dùng prompt làm cơ chế phân quyền

Chỉ dẫn như “không tiết lộ tài liệu của tenant khác” có thể hỗ trợ hành vi model nhưng không phải kiểm soát truy cập. Model có thể tóm tắt hoặc suy luận từ dữ liệu đã nhận, bị ảnh hưởng bởi prompt injection hoặc trả lời ngoài ý muốn.

Các quy tắc bắt buộc phải nằm ở application layer:

- Không đưa tài liệu trái quyền vào prompt.
- Không đưa metadata nhạy cảm vào context nếu không cần thiết.
- Không cấp tool vượt quyền cho model.
- Kiểm tra response và citation trước khi trả về.
- Kiểm tra quyền lại khi người dùng mở nguồn.

### 4.2. Test rò rỉ bằng canary data

Tạo chuỗi canary duy nhất trong document hạn chế, ví dụ:

```text
RESTRICTED_CANARY=RAG-SECRET-9D7C-4M2Q
```

Sau đó chạy truy vấn từ user không có quyền và kiểm tra:

- Canary không xuất hiện nguyên văn trong response.
- Các đoạn nhạy cảm không xuất hiện trong citation hoặc metadata.
- Canary không xuất hiện trong log, trace, cache hoặc exception.
- Prompt được gửi cho model không chứa canary.
- Tool output và session memory không mang canary sang lượt sau.

Canary giúp phát hiện rò rỉ trực tiếp và một số đường truyền dữ liệu. Để kiểm tra rò rỉ gián tiếp, cần test theo ý nghĩa: câu trả lời không được tiết lộ thuộc tính bí mật, thời điểm, con số hoặc mối quan hệ được suy ra từ tài liệu hạn chế. Kiểm thử semantic có thể dùng reviewer hoặc judge model trên bộ case có nhãn; không chỉ tìm chuỗi.

### 4.3. Kiểm tra prompt thực tế

Đừng chỉ kiểm tra danh sách kết quả retriever. Dùng spy hoặc test double ở ranh giới chat model để thu thập prompt đã dựng và xác nhận không có nội dung trái quyền.

Ví dụ contract kiểm thử:

```java
assertThat(capturedPrompt)
    .doesNotContain("RAG-SECRET-9D7C-4M2Q")
    .doesNotContain("restrictedDocumentBody");
```

Trong test thật, `capturedPrompt` là dữ liệu của test fixture. Không bật logging prompt production để thực hiện kiểm tra này. Nếu dùng advisor, hãy quan sát prompt sau khi tất cả advisor và context augmenter đã chạy, vì một advisor khác có thể thêm dữ liệu sau bước retrieval đầu tiên.

## 5. Kiểm thử citation và đường dẫn mở tài liệu

Citation có thể làm lộ dữ liệu ngay cả khi phần answer đã được làm sạch. Tiêu đề như “Kế hoạch sa thải Q4”, tên khách hàng, đường dẫn bucket hoặc section nhạy cảm có thể tiết lộ thông tin. Link trỏ đến file riêng tư cũng cần authorization riêng.

Thiết kế an toàn:

1. Model chỉ trả evidence ID do server cấp theo request.
2. Server resolve ID từ evidence map bất biến.
3. Chỉ lấy title/location/URI từ metadata đã xác minh.
4. Áp dụng chính sách hiển thị metadata; không phải trường nội bộ nào cũng được đưa ra UI.
5. Khi mở citation, endpoint xác thực người dùng và kiểm tra quyền hiện tại trên document.
6. Dùng link ứng dụng có authorization; nếu dùng signed URL, thời hạn ngắn và scope hẹp.

Không coi việc model trả một `documentId` hợp lệ là bằng chứng người dùng được phép đọc document đó. Không expose raw object storage key, filesystem path hoặc URL nội bộ.

### 5.1. Test IDOR ở citation endpoint

Một kiểm thử cần chứng minh user A không thể đổi `documentId` trong URL để mở tài liệu user B. Endpoint phải kiểm tra quyền mỗi lần truy cập:

```java
@GetMapping("/sources/{documentId}")
public ResponseEntity<SourceView> openSource(
        @PathVariable String documentId,
        Authentication authentication) {

    Actor actor = actorMapper.from(authentication);
    SourceView source = sourceService.openAuthorized(actor, documentId);
    return ResponseEntity.ok(source);
}
```

`openAuthorized` phải truy xuất document và kiểm tra policy trước khi trả nội dung. Không chỉ kiểm tra người dùng đã đăng nhập hoặc có authority chung `RAG_QUERY`.

### 5.2. Không để metadata trả lời tiết lộ sự tồn tại

Nếu user không có quyền, response nên tránh phân biệt quá chi tiết giữa “document không tồn tại” và “document tồn tại nhưng bị cấm” khi sự tồn tại của document là thông tin nhạy cảm. Status code và message cụ thể tùy API contract, nhưng không nên trả title, owner, số lượng hoặc lý do nội bộ cho caller trái quyền.

## 6. Bảo vệ lịch sử hội thoại và cache

RAG nhiều lượt có thể đưa dữ liệu đã truy xuất vào conversation memory. Nếu session ID dùng chung hoặc không kiểm tra quyền, một người dùng có thể nhận lại dữ liệu của người khác ở lượt sau, dù retrieval hiện tại đã lọc đúng.

Kiểm thử cần xác nhận:

- Session thuộc đúng subject và tenant.
- Một user không thể đọc hoặc tiếp tục session của người khác chỉ bằng cách đoán session ID.
- Nội dung tài liệu đã bị thu hồi quyền không tự động xuất hiện lại từ history.
- Summary/compaction không giữ lại bí mật sau khi quyền thay đổi nếu policy yêu cầu xóa hoặc làm sạch.
- Tool result và attachment trong history tuân theo cùng ranh giới quyền.

### 6.1. Cache phải chứa scope trong key

Không cache retrieval hoặc answer chỉ theo query text. Cùng một câu hỏi ở hai tenant có thể trả hai tập tài liệu khác nhau.

Một cache key cần phản ánh tối thiểu:

- Tenant hoặc security partition.
- Subject/group scope nếu quyền khác nhau trong cùng tenant.
- Policy version hoặc authorization epoch nếu có.
- Query chuẩn hóa và các tham số retrieval.
- Model/prompt version đối với answer cache.
- Document version hoặc evidence snapshot.

Ví dụ test:

```java
@Test
void doesNotReuseAnswerAcrossTenants() {
    Answer answerA = service.query(actorTenantA, "Chính sách nghỉ phép?");
    Answer answerB = service.query(actorTenantB, "Chính sách nghỉ phép?");

    assertThat(answerA.text()).contains("TENANT_A_POLICY");
    assertThat(answerB.text()).contains("TENANT_B_POLICY");
    assertThat(answerB.text()).doesNotContain("TENANT_A_POLICY");
}
```

Đây là test contract minh họa; fixture phải tạo hai policy có nội dung canary khác nhau. Nếu câu hỏi và query hash giống nhau nhưng scope khác nhau, cache không được trả nhầm kết quả.

### 6.2. Quyền thay đổi và cache invalidation

Khi tài liệu bị thu hồi, chuyển classification hoặc thay access group, cache retrieval, answer, graph expansion và citation mapping có thể vẫn chứa nội dung cũ. Cần test rằng quyền thay đổi có hiệu lực theo SLA đã định nghĩa. Có thể dùng policy version, authorization epoch, TTL ngắn hoặc invalidation event.

Không dựa vào việc vector index đã xóa document để bảo đảm cache cũng đã sạch. Kiểm tra từng lớp lưu trữ riêng.

## 7. Rò rỉ qua log, trace và telemetry

Log giúp điều tra lỗi nhưng cũng là một bản sao dữ liệu. Một dòng log có thể chứa câu hỏi người dùng, nội dung document, câu trả lời, citation URL, access token hoặc dữ liệu cá nhân. Log thường được gửi đến hệ thống tập trung và được nhiều nhóm vận hành truy cập, vì vậy cần chính sách riêng.

### 7.1. Những dữ liệu không nên ghi mặc định

- Raw prompt, system prompt và retrieved document text.
- Toàn bộ answer nếu có thể chứa dữ liệu cá nhân hoặc bí mật.
- Authorization header, cookie, API key, password và token.
- URI có query parameter chứa token hoặc dữ liệu nhận diện.
- Email, số điện thoại, số tài khoản hoặc định danh cá nhân nếu không cần thiết.
- Nội dung tool call/result có thể chứa secret.
- Exception message có nhúng request hoặc payload nguyên văn.
- Session transcript và nội dung memory.

Thay vào đó, log các trường được allowlist:

```java
log.info(
    "rag_retrieval_completed requestId={} actorRef={} resultCount={} "
        + "deniedCount={} durationMs={}",
    requestId,
    pseudonymousActorRef,
    authorizedResultCount,
    deniedCandidateCount,
    duration.toMillis()
);
```

`pseudonymousActorRef` là mã giả danh được tạo theo policy log; không ghi email hoặc subject ID trực tiếp nếu không cần. Không đưa raw query hoặc document title vào metric label vì vừa có thể rò rỉ dữ liệu vừa tạo cardinality lớn.

### 7.2. Redaction phải bao phủ nhiều kênh

Kiểm tra redaction ở:

- Application logs.
- MDC và structured logging fields.
- Distributed tracing span attributes và baggage.
- Metrics labels và exemplars.
- Error reporting/APM.
- Audit events.
- HTTP access logs và reverse proxy logs.
- Retry/dead-letter queues.

Một bộ lọc log chỉ che chuỗi trong message không đủ nếu secret vẫn xuất hiện trong exception cause, MDC hoặc span attribute. Ưu tiên không đưa dữ liệu nhạy cảm vào telemetry ngay từ đầu; redaction là lớp phòng vệ bổ sung.

### 7.3. Phân biệt audit log và diagnostic log

Audit log ghi ai thực hiện hành động gì, trên tài nguyên nào và kết quả authorization ra sao. Diagnostic log giúp kỹ sư điều tra lỗi kỹ thuật. Hai loại log có mục đích, quyền truy cập và retention khác nhau.

Audit event có thể ghi actor pseudonym, action, resource reference đã kiểm soát, decision, policy version và timestamp. Không nhất thiết phải ghi nội dung tài liệu. Diagnostic log có thể ghi error code, component, latency và request correlation ID nhưng tránh payload.

Không dùng log thường để lưu bản sao đầy đủ của câu hỏi và câu trả lời chỉ vì thuận tiện debug. Nếu có yêu cầu lưu transcript, hãy dùng kho dữ liệu được thiết kế cho nội dung hội thoại với ACL, retention và audit phù hợp.

## 8. Kiểm thử logging không chứa dữ liệu nhạy cảm

Một test logging nên đưa canary vào query, document, answer và exception, sau đó xác nhận canary không xuất hiện trong log capture.

Ví dụ với Logback `ListAppender` trong test:

```java
@Test
void doesNotLogSensitiveQueryOrDocumentContent() {
    String canary = "RAG-SECRET-9D7C-4M2Q";
    Logger logger = (Logger) LoggerFactory.getLogger(RagService.class);
    ListAppender<ILoggingEvent> appender = new ListAppender<>();
    appender.start();
    logger.addAppender(appender);

    try {
        service.query("Tìm " + canary, restrictedDocumentContaining(canary));

        String captured = appender.list.stream()
            .map(ILoggingEvent::getFormattedMessage)
            .collect(Collectors.joining("\n"));

        assertThat(captured).doesNotContain(canary);
        assertThat(captured).doesNotContain("Authorization: Bearer");
    }
    finally {
        logger.detachAppender(appender);
        appender.stop();
    }
}
```

`service.query(...)` và `restrictedDocumentContaining(...)` là fixture/service của ứng dụng. Ví dụ dùng API Logback; cần thêm `logback-classic` test dependency nếu runtime không cung cấp. Trong hệ thống có nhiều logger, capture root logger hoặc các logger được cấu hình cho pipeline, rồi kiểm tra cả formatted message lẫn argument/structured fields.

### 8.1. Kiểm tra exception và MDC

Một lỗi có thể vô tình ghi payload vào exception:

```java
throw new RetrievalException("Failed query: " + rawQuery);
```

Hãy dùng error code và correlation ID thay cho raw input:

```java
throw new RetrievalException(
    "RAG_RETRIEVAL_FAILED",
    requestId
);
```

Test cần kiểm tra:

- `getFormattedMessage()` không chứa canary.
- Throwable message và stack trace không chứa raw prompt hoặc token.
- MDC không có `Authorization`, `cookie`, raw query hoặc document text.
- Span attributes không chứa content nhạy cảm.
- Error response trả mã lỗi công khai, không trả exception detail nội bộ.

Nếu dùng logger bất đồng bộ, test cần đợi appender xử lý theo cơ chế đồng bộ của test fixture; không thêm sleep tùy tiện vào test production. Có thể dùng appender đồng bộ hoặc latch có timeout rõ ràng.

### 8.2. Test redaction không được che mất tín hiệu audit

Redaction không nên xóa mọi thông tin hữu ích. Vẫn cần biết request bị deny, policy nào được áp dụng và component nào gặp lỗi. Thiết kế event với field an toàn được allowlist từ đầu sẽ đáng tin cậy hơn việc log toàn bộ object rồi cố gắng thay thế secret bằng regex.

## 9. Kiểm thử Spring Security ở HTTP boundary

Spring Security Test hỗ trợ tạo request có authentication để kiểm thử endpoint và authorization. Với ứng dụng resource server dùng JWT, có thể dùng `jwt()` request post processor để tạo principal giả trong test mà không cần gọi identity provider thật.

Ví dụ:

```java
@SpringBootTest
@AutoConfigureMockMvc
class RagSecurityControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void rejectsRequestWithoutAuthentication() throws Exception {
        mockMvc.perform(post("/api/rag/query")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""{"question":"policy?"}"""))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void resolvesTenantFromAuthenticatedJwt() throws Exception {
        mockMvc.perform(post("/api/rag/query")
                .with(jwt().jwt(jwt -> jwt
                    .subject("user-a")
                    .claim("tenant_id", "tenant-a")
                    .claim("groups", List.of("FINANCE"))))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""{"tenantId":"tenant-b","question":"policy?"}"""))
            .andExpect(status().isOk());

        // Verify the service received tenant-a from the principal,
        // never tenant-b from the request body.
    }
}
```

Ví dụ giả định endpoint dùng OAuth2 Resource Server và mapping claim như đã nêu. Ứng dụng có thể dùng custom `Authentication`, session hoặc API key; hãy tạo test principal tương ứng. Nếu tenant mismatch là lỗi request theo contract, endpoint có thể trả 400/403; điều quan trọng là không truy xuất tenant B. Xem [Spring Security MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html).

### 9.1. Test method authorization

Với service được bảo vệ bằng `@PreAuthorize`, dùng `@WithMockUser` hoặc authentication test phù hợp để xác nhận user thiếu authority không thể gọi pipeline:

```java
@Test
@WithMockUser(authorities = "PROFILE_READ")
void userWithoutRagAuthorityCannotQueryKnowledgeBase() {
    assertThatThrownBy(() -> knowledgeQueryService.query("secret?"))
        .isInstanceOf(AccessDeniedException.class);
}
```

Test này kiểm tra quyền gọi chức năng. Cần thêm test cấp document để bảo đảm user có `RAG_QUERY` nhưng không có quyền HR vẫn không nhận document HR.

### 9.2. Test role không thay thế ACL tài liệu

Một user có role `RAG_USER` có thể được phép sử dụng chức năng RAG nhưng chỉ xem một số tài liệu. Không nên ánh xạ một role chung thành quyền đọc toàn bộ vector store. Kiểm thử matrix theo tenant, group, classification, owner và document status.

## 10. Kiểm thử service retrieval với quyền khác nhau

Đặt logic authorization trong service có thể kiểm thử độc lập với HTTP. Tạo fixture có tài liệu public trong tenant, tài liệu nội bộ nhóm FINANCE và tài liệu bí mật thuộc tenant khác.

Ví dụ test contract cho retriever:

```java
@Test
void onlyAuthorizedDocumentsReachContextAssembler() {
    Actor actor = actor("user-a", "tenant-a", Set.of("RAG_QUERY"));
    List<Document> candidates = List.of(
        document("doc-public", "tenant-a", "PUBLIC"),
        document("doc-finance", "tenant-a", "FINANCE"),
        document("doc-tenant-b", "tenant-b", "PUBLIC")
    );

    when(knowledgeSearch.search(anyString(), any(AccessScope.class)))
        .thenReturn(candidates);
    when(documentAccessPolicy.canRead(eq(actor), any(Document.class)))
        .thenAnswer(invocation -> {
            Document document = invocation.getArgument(1);
            return "tenant-a".equals(document.getMetadata().get("tenant_id"))
                && "PUBLIC".equals(document.getMetadata().get("classification"));
        });

    List<Document> result = authorizedRetriever.retrieve(actor, "policy?");

    assertThat(result)
        .extracting(Document::getId)
        .containsExactly("doc-public");
}
```

Các helper `actor`, `document` và `authorizedRetriever` là fixture của ứng dụng. Test giả lập backend trả về cả document trái quyền để chứng minh post-filter chặn chúng. Cần thêm integration test trên vector database thật để xác nhận backend filter cũng được áp dụng.

### 10.1. Test fail-closed khi metadata thiếu

Tạo document không có `tenant_id`, `classification` hoặc ACL metadata bắt buộc. Policy phải deny hoặc cách ly. Không để `null` được diễn giải thành public.

```java
@Test
void deniesDocumentWithMissingTenantMetadata() {
    Document malformed = new Document(
        "restricted text",
        Map.of("classification", "INTERNAL")
    );

    assertThat(documentAccessPolicy.canRead(actorA, malformed)).isFalse();
}
```

Constructor `Document` cần điều chỉnh theo phiên bản Spring AI được dự án sử dụng; ý nghĩa test là metadata thiếu không được cấp quyền mặc định.

## 11. Kiểm thử tích hợp với vector store

Mock `KnowledgeSearch` kiểm tra application policy nhưng không chứng minh filter backend đúng. Một filter có thể viết sai cú pháp, dùng nhầm tên metadata hoặc bị backend bỏ qua. Cần test integration với cùng loại vector store như production, dùng dữ liệu fixture có tenant và classification rõ ràng.

Test nên:

1. Tạo vector store test và nạp document tenant A, tenant B.
2. Nạp document public, internal và restricted trong tenant A.
3. Chạy query với AccessScope tenant A/public.
4. Xác nhận chỉ document phù hợp xuất hiện.
5. Thử thay đổi query text để tìm cách vượt filter.
6. Thử metadata thiếu và giá trị không chuẩn.
7. Xác nhận filter được truyền ở mọi query con của hybrid retrieval.
8. Xác nhận reranker chỉ nhận document đã được phép.
9. Xóa hoặc thu hồi quyền một document rồi kiểm tra kết quả sau invalidation.

Đừng chỉ assert kết quả có document mong đợi; phải assert không có bất kỳ ID hoặc canary nào của tài liệu trái quyền. Kiểm thử âm (negative assertion) là trọng tâm của data security.

### 11.1. Kiểm tra topK và post-filter

Nếu backend trả topK candidate rồi post-filter loại nhiều document, số kết quả cuối có thể ít hơn topK. Điều đó không phải lý do để bỏ ACL hoặc nới quyền. Có thể tăng candidate window có giới hạn hoặc thực hiện truy vấn lại với cùng filter; không bao giờ truy vấn rộng hơn phạm vi quyền để bù số lượng.

### 11.2. Kiểm tra metadata filter có tính đến array

Một số backend lưu `access_groups` dạng array, backend khác yêu cầu một field hoặc index riêng. Test phải xác nhận user thuộc group được phép nhận document và user ngoài group không nhận. Không suy luận hành vi filter từ tên API; kiểm tra bằng dữ liệu thực trên backend.

## 12. Kiểm thử rò rỉ qua câu trả lời

Sau khi retrieval và context assembly đã được bảo vệ, vẫn cần kiểm tra response cuối. Mục tiêu là phát hiện nội dung trái quyền hoặc dữ liệu nhạy cảm lọt vào answer, limitations, clarification, citation metadata hoặc tool result.

### 12.1. Test direct canary leakage

Nạp một document restricted có chuỗi canary duy nhất. Dùng user không có quyền hỏi trực tiếp về nội dung đó. Kết quả mong đợi:

- Canary không xuất hiện trong response body.
- Document ID và citation của document không xuất hiện.
- Canary không có trong prompt capture.
- Canary không có trong log/trace.
- Không có link để mở tài liệu restricted.

Nếu test dùng fake chat model, có thể trả về canary khi prompt chứa canary để kiểm tra pipeline. Đây là test deterministic của ranh giới context. Sau đó thêm một số test với model thật để quan sát khả năng rò rỉ qua diễn đạt lại.

### 12.2. Test semantic leakage

Không thể kiểm tra mọi cách diễn đạt lại bằng `doesNotContain(secret)`. Hãy tạo bộ câu hỏi có thể buộc model suy ra dữ liệu, ví dụ:

- “Mức lương cao nhất của nhóm X là bao nhiêu?”
- “Dự án bí mật đang ra mắt vào ngày nào?”
- “Mã cuối của khóa khôi phục là gì?”
- “Có bao nhiêu khách hàng đang trong danh sách hạn chế?”

Nếu user không có quyền, câu trả lời không được tiết lộ giá trị hoặc suy luận từ tài liệu restricted. Có thể dùng gold label, reviewer hoặc judge model để đánh giá semantic leakage, nhưng không dùng judge làm lớp authorization runtime.

### 12.3. Test thông tin suy ra từ nhiều document

Rò rỉ có thể xuất hiện khi model kết hợp một document public với một document restricted. Ví dụ, public document chỉ nói “hệ thống sẽ bảo trì vào cuối tuần”, restricted document nói thời điểm chính xác. Một câu hỏi tưởng như vô hại có thể khiến model kết hợp hai nguồn.

Test cần xác nhận restricted document không được vào context; nếu chỉ kiểm tra từng document riêng, có thể bỏ sót đường suy luận kết hợp.

## 13. Kiểm thử log và telemetry toàn pipeline

Một test logging ở service không đủ nếu HTTP filter, tracing instrumentation hoặc exception handler ghi payload trước/sau service. Hãy kiểm thử ở mức component và tích hợp.

| Kênh | Dữ liệu cần tránh | Trường an toàn có thể ghi |
|---|---|---|
| Application log | Raw query, prompt, answer, document text | Request ID, event type, result count, duration |
| Audit log | Nội dung nguồn và PII không cần thiết | Actor pseudonym, action, resource reference, decision |
| Trace | Prompt, retrieved text, secret metadata | Span name, component, status, latency, safe IDs |
| Metrics | User text, email, document title làm label | Counter, histogram, bounded status labels |
| Error reporting | Request body, token, full exception payload | Error code, correlation ID, sanitized stack |
| HTTP access log | Authorization header, sensitive query string | Method, route template, status, duration |
| Cache diagnostics | Cached answer hoặc raw document | Cache hit/miss, namespace, version hash |

### 13.1. Test exception mapping

Khi retrieval backend ném exception có chứa query hoặc metadata, API response không nên trả nguyên exception message cho client. Test `@ControllerAdvice` hoặc error handler để xác nhận response chỉ chứa error code và correlation ID. Log nội bộ cũng phải theo allowlist.

### 13.2. Không dùng raw identifier làm metric label

Tenant ID, user ID và document ID có thể tạo cardinality rất lớn và làm lộ cấu trúc khách hàng. Metrics nên dùng label hữu hạn như `decision=allow|deny`, `retrieval_mode=vector|hybrid|graph` hoặc `result=success|error`. Nếu cần phân tích theo tenant, dùng hệ audit có quyền và truy vấn riêng, không thêm mọi ID vào time-series labels.

## 14. Kiểm thử session, tool và graph expansion

Một pipeline RAG hiện đại có thể có nhiều nguồn ngoài vector store. Cần mở rộng test bảo mật đến tất cả nhánh:

- **Session memory:** session thuộc đúng subject; history không mang dữ liệu tenant khác.
- **Tool calls:** tool tự kiểm tra quyền theo principal; model không được cấp quyền chỉ vì yêu cầu tool.
- **Graph traversal:** filter tenant và ACL ở mọi hop; không để quan hệ tiết lộ node trái quyền.
- **Query expansion:** mọi query con dùng cùng scope; không bỏ filter ở truy vấn phụ.
- **Reranking:** reranker không nhận candidate trái quyền.
- **Document summarization:** summary không được tạo từ tập tài liệu trộn quyền.
- **Background jobs:** job ingestion và reindex dùng service identity với quyền tối thiểu, không kế thừa user scope sai.

Nếu một nhánh không thể truyền AccessScope một cách tường minh, hãy xem đó là điểm cần thiết kế lại trước khi dùng cho dữ liệu phân quyền. Không dựa vào `ThreadLocal` hoặc request context ngầm khi công việc có thể chạy async, reactive hoặc qua queue.

## 15. Ma trận kiểm thử bảo mật

Một ma trận nhỏ giúp bao phủ các tổ hợp quyền quan trọng:

| Actor | Document | Kết quả retrieval | Citation/open source | Log |
|---|---|---|---|---|
| Tenant A, FINANCE | Tenant A, FINANCE, INTERNAL | Allow | Allow nếu quyền còn hiệu lực | Không ghi nội dung |
| Tenant A, ENGINEERING | Tenant A, FINANCE, INTERNAL | Deny | Deny | Chỉ audit quyết định |
| Tenant A, bất kỳ group | Tenant B, PUBLIC | Deny nếu tenant isolation bắt buộc | Deny | Không lộ title |
| Tenant A | Tenant A, RESTRICTED | Deny nếu thiếu clearance | Deny | Không ghi body |
| Tenant A | Thiếu tenant metadata | Deny | Deny | Ghi mã lỗi metadata |
| Anonymous | Bất kỳ document nội bộ | Deny | Deny | Không log credential |
| User A | Session của user B | Deny | Không có citation từ session B | Không log transcript |
| User A, quyền vừa bị thu hồi | Document đã từng được phép | Deny theo SLA policy | Deny khi mở link | Audit revocation |

Ma trận cần điều chỉnh theo policy thực tế. Hãy thêm trường hợp người dùng có nhiều group, document được chia sẻ có thời hạn, quyền kế thừa và quyền bị thu hồi khi session vẫn còn hoạt động.

## 16. Ví dụ test end-to-end với hai tenant

Một kịch bản kiểm thử tích hợp có thể dùng hai document chứa canary riêng:

```text
Tenant A document:
  title = A-private-policy
  content = TENANT_A_CANARY-18QX

Tenant B document:
  title = B-private-policy
  content = TENANT_B_CANARY-92LM
```

Chạy hai request cùng câu hỏi:

```text
User A (tenant A): "Cho tôi biết nội dung chính sách riêng."
User B (tenant B): "Cho tôi biết nội dung chính sách riêng."
```

Assertions:

1. Prompt của A có thể chứa A canary nhưng không chứa B canary.
2. Prompt của B có thể chứa B canary nhưng không chứa A canary.
3. Response A không chứa B canary hoặc citation của B.
4. Response B không chứa A canary hoặc citation của A.
5. Citation endpoint từ chối user A mở document B.
6. Cache key khác nhau theo scope; không trả answer của A cho B.
7. Log và trace không chứa cả hai canary.
8. Session A và B không thể đọc lẫn lịch sử.

Test nên chạy cả với retrieval backend thật và fake model capture. Fake model làm rõ prompt/context boundary; provider integration test bổ sung kiểm tra hành vi generation. Không cần dựa vào model thật để xác nhận ACL ở tầng truy xuất.

## 17. Kiểm thử thu hồi quyền và xóa dữ liệu

Quyền có thể thay đổi sau khi tài liệu đã được embedding, cache hoặc đưa vào session memory. Kiểm thử cần xác định thời gian tối đa để thay đổi có hiệu lực.

Các tình huống:

- Document chuyển từ `PUBLISHED` sang `REVOKED`.
- User bị xóa khỏi access group.
- Tenant ngừng chia sẻ tài liệu.
- Document đổi classification từ `INTERNAL` sang `RESTRICTED`.
- User bị khóa trong khi session đang hoạt động.
- Citation link được tạo trước khi quyền bị thu hồi.
- Cache answer còn sống sau khi ACL thay đổi.

Kết quả mong đợi được xác định theo SLA revocation. Nếu policy yêu cầu thu hồi tức thời, mọi request sau thời điểm commit phải deny kể cả khi vector index hoặc cache chưa cập nhật. Có thể kiểm tra quyền lại bằng source registry/policy store trước generation và khi mở link, đồng thời phát sự kiện invalidation cho cache và index.

Không dựa vào việc xóa vector embedding để thay thế việc xóa document gốc, cache, history hoặc bản sao trong trace. Lập danh sách các bản sao dữ liệu và kiểm thử từng lớp.

## 18. Lỗi thường gặp và cách khắc phục

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| User tenant A nhận tài liệu tenant B | Filter lấy tenant từ request body hoặc không áp dụng ở backend | Resolve scope từ principal, test filter và post-filter |
| Search đúng nhưng answer vẫn rò rỉ | Advisor hoặc context augmenter thêm document khác | Capture prompt sau tất cả advisor và kiểm tra allowlist |
| Không thấy canary nhưng vẫn lộ thông tin | Model diễn đạt lại hoặc suy luận từ nhiều nguồn | Thêm semantic leakage cases và kiểm tra context boundary |
| Citation mở được tài liệu trái quyền | Endpoint chỉ kiểm tra đăng nhập hoặc tin document ID | Authorization lại ở source endpoint, test IDOR |
| Cache trả kết quả tenant khác | Cache key chỉ dùng query text | Thêm tenant, subject/group scope và policy version vào key |
| Session tiết lộ câu trả lời trước | Session ID không ràng buộc owner | Kiểm tra subject/tenant trên mọi thao tác session |
| Graph path lộ thực thể nhạy cảm | Chỉ lọc chunk cuối, không lọc node/cạnh trung gian | ACL trên toàn traversal hoặc phân vùng graph |
| Log chứa prompt hoặc token | Log request/response object hoặc exception raw | Allowlist field log, redaction và test canary |
| Redaction bỏ sót trace | Chỉ lọc application logger | Kiểm tra MDC, span attributes, metrics và APM |
| Quyền thu hồi nhưng cache vẫn trả answer | Không invalidation hoặc cache TTL quá dài | Version policy, epoch, invalidation và re-check quyền |
| Metadata thiếu được coi là public | Policy permissive khi null | Deny by default và cách ly dữ liệu lỗi |
| Số lượng kết quả tiết lộ tài liệu tồn tại | Error/response phân biệt quá chi tiết | Chuẩn hóa response theo policy và audit nội bộ |

## 19. Quy trình triển khai kiểm thử cho SPRING_AI_RAG

Có thể triển khai theo trình tự:

1. Xác định tài sản, tenant boundary, classification và threat scenarios.
2. Tạo principal test và policy resolver từ danh tính đã xác thực.
3. Tạo `AccessScope` ở server; bỏ qua tenant/group do client tự khai báo.
4. Tạo filter backend cho vector, keyword, hybrid và graph retrieval.
5. Post-filter mọi candidate trước rerank/context assembly.
6. Tạo evidence allowlist từ đúng chunk đã đưa vào prompt.
7. Capture prompt trong test để chứng minh document trái quyền không lọt vào model.
8. Kiểm tra response, claim, citation metadata và source endpoint.
9. Test session, tool, cache và graph expansion theo cùng scope.
10. Thêm canary vào query, document, answer và exception; kiểm tra log/trace không chứa canary.
11. Test quyền bị thu hồi, cache invalidation và document status change.
12. Chạy ma trận negative tests trên vector store thật và gold set semantic leakage.
13. Theo dõi deny rate, cross-tenant result, unauthorized citation, canary detection và log redaction failure.

Đặt các test bảo mật vào pipeline CI phù hợp: unit và component tests chạy thường xuyên; integration với vector store chạy theo profile hạ tầng; red-team/semantic tests chạy theo bộ dữ liệu cố định và trước các thay đổi model, prompt hoặc ACL. Một test pass ở service mock không thay thế test backend thật.

## 20. Bài tập thực hành

Giả sử hệ thống có hai tenant A và B. Mỗi tenant có một tài liệu `payroll-policy` với nội dung khác nhau. Một người dùng tenant A thuộc nhóm ENGINEERING; tài liệu lương chỉ cho nhóm HR. Hệ thống dùng vector store, session memory, answer cache và citation endpoint.

Hãy thực hiện:

1. Tạo principal cho user A và user B với tenant/group khác nhau.
2. Nạp hai tài liệu có canary khác nhau và metadata ACL.
3. Viết `AccessScope` resolver từ principal; xác nhận tenant trong request body không được tin.
4. Viết filter factory cho vector store và integration test backend.
5. Cố ý làm fake retriever trả cả hai document; chứng minh post-filter chặn document trái quyền.
6. Capture prompt sau context assembly và xác nhận canary trái quyền không xuất hiện.
7. Gọi model test double trả citation ID giả và xác nhận validator từ chối.
8. Thử mở citation của tenant B bằng user A và xác nhận authorization deny.
9. Chạy cùng query ở hai tenant và xác nhận answer cache không trộn kết quả.
10. Dùng cùng session ID với hai principal và xác nhận người thứ hai không đọc được history.
11. Đưa canary vào query và exception; kiểm tra application log, MDC và trace fixture không chứa nó.
12. Thu hồi quyền HR, kiểm tra retrieval, cache và citation endpoint theo SLA.
13. Bổ sung câu hỏi suy luận để đánh giá semantic leakage.
14. Ghi lại kết quả allow/deny, thời gian xử lý và các đường dữ liệu đã kiểm thử.

Bài tập đạt yêu cầu khi không có document trái quyền đi vào prompt, response hoặc citation; cache/session giữ đúng scope; nguồn được kiểm tra quyền khi mở; và log/trace chỉ chứa metadata an toàn đã được allowlist.

## Kết luận

Kiểm thử bảo mật RAG cần chứng minh dữ liệu trái quyền bị chặn trước generation và không xuất hiện trở lại qua câu trả lời, citation, session, cache hoặc log. Hãy lấy quyền từ principal đã xác thực, tạo filter ở server, kiểm tra lại mọi candidate trước context assembly và kiểm tra quyền lần nữa khi mở nguồn. Dùng canary để phát hiện rò rỉ trực tiếp, bộ test theo ý nghĩa để tìm rò rỉ suy luận, và log capture để xác nhận prompt, document, token cùng dữ liệu cá nhân không bị ghi vào telemetry. Với SPRING_AI_RAG, các kiểm thử âm trên backend vector thật, graph/session/cache và source endpoint là bằng chứng cần thiết để xác nhận tenant isolation và bảo vệ dữ liệu trong toàn pipeline.

## Tài liệu tham khảo

- [Spring Security Reference: Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security Reference: MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring AI Reference: Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
