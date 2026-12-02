# Cung cấp thao tác bắt đầu mới, tiếp tục và xóa hội thoại

Một trợ lý AI chỉ thực sự dùng được trong sản phẩm khi người dùng có thể **bắt đầu hội thoại mới**, **tiếp tục hội thoại đã có** và **xóa một hội thoại không còn muốn lưu**. Ba thao tác nghe đơn giản, nhưng cần giải quyết nhiều vấn đề nằm ngoài câu trả lời của mô hình: ai sở hữu conversation ID, cách gắn đúng bộ nhớ với từng request, làm sao không trộn hai người dùng, vì sao xóa message không đủ để xóa toàn bộ dữ liệu, và điều gì xảy ra nếu một lượt gọi mô hình vẫn đang chạy trong lúc người dùng bấm Xóa.

Bài thuộc chương **Thực hành tổng hợp** của module **SPRING_AI_MEMORY_ADVISORS**. Module tập trung vào quản lý ngữ cảnh hội thoại bằng **ChatMemory**, **ChatMemoryRepository** và các **Advisor** tích hợp **ChatClient**; thực hành lưu/truy xuất thông điệp, giới hạn cửa sổ, kết hợp bộ nhớ ngữ nghĩa qua **Vector Store**, đồng thời bảo vệ quyền riêng tư, chi phí và tính nhất quán. Trong bài capstone này, chúng ta xây một **REST API ba thao tác** có hợp đồng và kiểm thử rõ ràng, rồi mở rộng sang xử lý xóa an toàn trên nhiều instance.

> **Bất biến xuyên suốt:** conversation ID là **khóa trỏ tới lịch sử**, không phải bằng chứng quyền truy cập. Chỉ người đã xác thực và được ứng dụng xác định là chủ sở hữu/người có quyền mới được tiếp tục hoặc xóa conversation. Một ID đã chuyển sang trạng thái xóa **không được dùng để tạo thêm lượt mới**.

## 1. Mục tiêu học tập và kết quả cần nộp

Sau bài này, bạn có thể:

1. Thiết kế hợp đồng REST cho **POST bắt đầu mới**, **POST tiếp tục** và **DELETE yêu cầu xóa**.
2. Sinh conversation ID **trên server**, quản lý owner/tenant và thời điểm tạo bằng một registry riêng.
3. Gắn conversation ID chính xác vào **MessageChatMemoryAdvisor** hoặc **SessionAdvisors** của Spring AI.
4. Hiểu vì sao **ChatMemoryRepository** lưu message nhưng **không phải bảng ACL** của ứng dụng.
5. Bảo đảm người dùng B không thể tiếp tục/xóa lịch sử của người dùng A dù biết ID.
6. Tạo vòng đời **ACTIVE → DELETING → DELETED** và hợp đồng HTTP phù hợp.
7. Dùng **ChatMemoryRepository.deleteByConversationId(id)** ở hệ thống legacy hoặc **SessionService.delete(id)** ở Spring AI 2.1+.
8. Chặn một request mới sau thao tác xóa và giải quyết tình huống **đang có lượt AI chạy**.
9. Tách xóa memory khỏi xóa semantic memory, Vector Store, file, log và bản sao lưu.
10. Kiểm thử ChatClient bằng **ChatModel giả**, không cần gọi LLM thật hoặc trả token.
11. Đánh giá idempotency, request đồng thời, lỗi backend, streaming, retry và TTL.
12. Xác định rõ đâu là **MVP minh họa**, đâu là yêu cầu bổ sung trước khi triển khai production.

**Sản phẩm thực hành:** một API Java/Spring Boot có ba endpoint, registry PostgreSQL hoặc database quan hệ tương tự, ChatClient có Memory Advisor, job dọn dữ liệu, unit/integration tests và một bảng tiêu chí chấp nhận.

## 2. Yêu cầu nghiệp vụ và phạm vi hệ thống

### 2.1. User stories

- Là người dùng đã đăng nhập, tôi có thể bấm **“Hội thoại mới”** để nhận một ID mới và bắt đầu với lịch sử trống.
- Là người dùng đang có hội thoại, tôi có thể gửi tin tiếp theo với **ID cũ** để trợ lý dùng lại ngữ cảnh phù hợp.
- Là người dùng có quyền, tôi có thể bấm **“Xóa hội thoại”** để hội thoại không còn truy cập/tiếp tục được; hệ thống dọn dữ liệu theo chính sách.
- Nếu một request đang chạy khi tôi xóa, hệ thống phải **không ghi hồi sinh dữ liệu sau khi xóa vật lý**.
- Tôi không thể xem, tiếp tục hoặc xóa hội thoại thuộc tenant hoặc người dùng khác.

### 2.2. Những gì bài làm và chưa làm

| Có trong capstone | Không tự được bảo đảm chỉ nhờ API ba thao tác |
|---|---|
| Tạo ID mới, gắn owner/tenant | Nhà cung cấp LLM tự nhớ mọi lịch sử |
| Tiếp tục qua Advisor với đúng ID | Mọi lượt đồng thời đều nhìn thấy lịch sử mới nhất |
| Xóa bộ nhớ do repository quản lý | Tự xóa Vector Store, tool logs, file và backup |
| Ngăn đọc/ghi khi state không ACTIVE | Khóa phân tán/atomic multi-store tự xuất hiện |
| Bộ test offline cho các invariant chính | Đánh giá độ đúng/ngữ nghĩa của câu trả lời LLM thật |
| TTL và cơ chế cleanup có định hướng | Tuân thủ mọi quy định pháp lý nếu chưa thiết kế retention |

**Ba chức năng UI không đủ để xác định mô hình dữ liệu.** Ta cần ít nhất hai lớp trạng thái: **metadata sở hữu/vòng đời** và **nội dung hội thoại**.

## 3. Hợp đồng REST: bắt đầu mới, tiếp tục và xóa

### 3.1. Bảng endpoint

| Phương thức | Đường dẫn | Mục đích | Phản hồi thông thường |
|---|---|---|---|
| `POST` | `/api/conversations` | Tạo một hội thoại rỗng | **201 Created**, ID mới và `Location` |
| `POST` | `/api/conversations/{id}/messages` | Gửi message tiếp theo | **200 OK**, câu trả lời AI và ID |
| `DELETE` | `/api/conversations/{id}` | Chặn sử dụng và yêu cầu dọn dữ liệu | **202 Accepted** khi đang xóa |
| `DELETE` | `/api/conversations/{id}` | Gọi lại sau khi đã xóa xong | **204 No Content** theo hợp đồng của bài |

Ở bài này, **DELETE trả 202** vì dọn nhiều kho có thể mất thời gian. Điều đó không đồng nghĩa người dùng vẫn được tiếp tục hội thoại: trạng thái chuyển sang **DELETING** ngay, và mọi request tiếp theo bị chặn. Khi muốn DELETE đồng bộ, API có thể trả 204 sau khi xóa hoàn tất nhưng phải cân nhắc timeout, yêu cầu idempotency và I/O nhiều hệ thống.

### 3.2. Ví dụ tạo hội thoại

~~~http
POST /api/conversations HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 201 Created
Location: /api/conversations/b9ac89b9-5587-4931-aadc-52f92b9b71e6
Content-Type: application/json

{
  "conversationId": "b9ac89b9-5587-4931-aadc-52f92b9b71e6",
  "status": "ACTIVE"
}
~~~

Token trong ví dụ là **placeholder**, không phải credential thực. Để tránh đặt quyền truy cập vào query string hay path, **không đưa JWT vào URL** và không log header Authorization.

### 3.3. Ví dụ tiếp tục hội thoại

~~~http
POST /api/conversations/b9ac89b9-5587-4931-aadc-52f92b9b71e6/messages HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"message": "Giải thích ChatMemoryRepository bằng ví dụ Java."}

HTTP/1.1 200 OK
Content-Type: application/json

{
  "conversationId": "b9ac89b9-5587-4931-aadc-52f92b9b71e6",
  "answer": "..."
}
~~~

Câu trả lời `answer` do ChatModel thực tế tạo ra; đây chỉ là **định dạng API**. Trong unit test dùng fake model, giá trị sẽ cố định, ví dụ `FAKE-ANSWER`.

### 3.4. Ví dụ xóa

~~~http
DELETE /api/conversations/b9ac89b9-5587-4931-aadc-52f92b9b71e6 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "conversationId": "b9ac89b9-5587-4931-aadc-52f92b9b71e6",
  "status": "DELETING"
}
~~~

Khi dọn thành công, cùng DELETE có thể trả **204**. Nếu ID không tồn tại hoặc không thuộc phạm vi actor, trả **404** với thông báo trung tính để không lộ việc ID của người khác có tồn tại hay không.

### 3.5. Ma trận lỗi của bài

| Trường hợp | HTTP gợi ý | Ý nghĩa |
|---|---|---|
| Chưa xác thực hoặc token không hợp lệ | 401 | Không biết actor đáng tin |
| Đã xác thực nhưng thiếu quyền endpoint chung | 403 | Policy chặn thao tác |
| ID không tồn tại hoặc không thuộc actor | 404 | Không tiết lộ sự tồn tại của tài nguyên của người khác |
| Hội thoại đã DELETING/DELETED khi tiếp tục | 404 hoặc 410 | Bài dùng **404** thống nhất ở đường đọc/ghi |
| Request message rỗng/quá dài | 400 | Lỗi validation |
| Một hội thoại có lượt đang chạy và không cho concurrent turns | 409 hoặc 429 | Cần chờ hoặc retry có kiểm soát |
| Backend ChatModel timeout | 502/503/504 theo mapping | Không giả vờ có câu trả lời hoàn tất |
| Xóa bất đồng bộ chưa xong | 202 | Trạng thái DELETING đã được ghi |

**Chú ý:** khi ID không tồn tại hoặc thuộc người khác, thông báo nên là **“Conversation not available”** và không đưa owner thật vào phản hồi.

## 4. Kiến trúc và ranh giới dữ liệu

~~~mermaid
flowchart TD
    UI["Web / Mobile UI"] --> API["ConversationController"]
    API --> AUTH["Verified actor từ Spring Security"]
    API --> SVC["ConversationService"]
    SVC --> REG[("Conversation Registry<br/>owner, tenant, state, in-flight turns")]
    SVC --> CC["ChatClient"]
    CC --> ADV["MessageChatMemoryAdvisor<br/>hoặc SessionAdvisors"]
    ADV <--> MEM[("ChatMemoryRepository<br/>hoặc SessionRepository")]
    CC --> MODEL["ChatModel"]
    SVC --> CLEAN["Delete worker / scheduled cleanup"]
    CLEAN --> MEM
    CLEAN --> VEC[("Semantic Memory / Vector Store")]
    CLEAN --> BLOB[("Tệp đính kèm")]
~~~

Phân biệt **hai kho hoặc hai trách nhiệm**:

1. **Conversation registry**: ID do server sinh, owner/tenant, state ACTIVE/DELETING/DELETED, thời hạn, số lượt đang chạy và thông tin xóa. Đây là **schema do ứng dụng tạo**.
2. **Conversation content store**: nơi Spring AI lưu **message/event** theo conversation ID; ví dụ `ChatMemoryRepository` hoặc `SessionRepository`. Nó **không tự cung cấp hệ thống phân quyền nghiệp vụ** chỉ vì ID khó đoán.

Một hệ thống có thể lưu registry và history trong cùng PostgreSQL nhưng ở **những bảng khác nhau**. **Không phụ thuộc vào tên bảng riêng của Spring AI để làm registry**: schema có thể đổi theo phiên bản/dialect.

### 4.1. Những bất biến bảo mật và nhất quán

1. **Một ID mới chỉ thuộc một actor/scope** theo chính sách và chưa có lịch sử cũ.
2. **Mọi thao tác đọc, tiếp tục và xóa** đều xác minh owner/tenant ở backend.
3. **Chỉ ACTIVE** mới nhận turn mới; DELETING/DELETED không được tiếp tục.
4. **DELETE được lặp an toàn**; hai request xóa cùng lúc không gây ghi hồi sinh dữ liệu.
5. Không xóa vật lý khi **còn writer đang hoạt động** có khả năng lưu message mới.
6. Lời gọi `ChatClient` phải nhận **đúng conversation ID**; không dùng một ID mặc định chung.
7. Lỗi ChatModel không được ghi nhầm một final answer; retry không được tạo hành động trùng tùy tiện.
8. Xóa ChatMemory không được quảng cáo thành “xóa hết mọi dữ liệu” nếu VectorStore/backup còn dữ liệu.
9. Dữ liệu từ memory và RAG là dữ liệu tham khảo, **không tự cấp thêm quyền tool hoặc tenant**.

## 5. Chọn phiên bản Spring AI cho capstone

Theo tài liệu hiện hành, từ **Spring AI 2.1.0** các API **ChatMemory**, **ChatMemoryRepository**, **MessageWindowChatMemory** và **MessageChatMemoryAdvisor** đã được đánh dấu **deprecated**, dự kiến bị loại bỏ ở 3.0.0; **Session Memory** là hướng mới. Bài vẫn trình bày đường legacy để người đang học module hiểu rõ repository và Advisor, sau đó chỉ ra cách thay ở 2.1.

| Thành phần | ChatMemory legacy | Session Memory 2.1+ |
|---|---|---|
| Dữ liệu chính | Danh sách Message theo conversation ID | Session + append-only event log |
| ChatClient integration | `MessageChatMemoryAdvisor` | `SessionAdvisors` |
| Gắn ID | `ChatMemory.CONVERSATION_ID` | `SessionAdvisors.session(id)` hoặc context key tương đương |
| Đọc lịch sử active | `ChatMemory.get(id)` | `SessionService.getActiveMessages(id)` |
| Xóa | `ChatMemoryRepository.deleteByConversationId(id)` / `ChatMemory.clear(id)` | `SessionService.delete(id)` |
| Kho kiểm thử | `InMemoryChatMemoryRepository` | `InMemorySessionRepository` |
| Kho JDBC | `JdbcChatMemoryRepository` | `JdbcSessionRepository` |
| Tool event history | Một số repository legacy có giới hạn | Session event log hỗ trợ tool messages |

**Chú ý khi đổi phiên bản:** hai kho không tự chia sẻ bảng. Dữ liệu trong **SPRING_AI_CHAT_MEMORY** không tự được SessionRepository đọc. Một migration thật cần kế hoạch chuyển dữ liệu, quyền và retention; không chỉ thay tên Advisor.

### 5.1. Phụ thuộc gợi ý

Với Maven và Spring AI BOM tương ứng Spring Boot được hỗ trợ, phần legacy dùng API ChatClient/ChatMemory và starter JDBC nếu cần persist:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-client-chat</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

Đây là **danh sách trọng tâm**, không phải `pom.xml` đầy đủ. Khi dùng JWT Resource Server, bổ sung starter/resource-server và cấu hình issuer/JWK/algorithm phù hợp. Khi dùng JDBC, cần JDBC driver, migration tool (Flyway/Liquibase), DataSource và một **ChatModel provider** được chọn hoặc fake trong test. **Không hard-code secret provider** trong mã hoặc repository.

Với Spring AI 2.1, ưu tiên starter **spring-ai-starter-model-session-jdbc** cùng **spring-ai-session-advisor**, thay dependency JDBC chat-memory legacy. Spring AI 2.1 được xây trên Spring Boot 4.2; cần đồng bộ phiên bản thay vì trộn module 2.0 và 2.1.

## 6. Database registry: quản lý owner, trạng thái và lượt đang chạy

Ta chọn **PostgreSQL** để minh họa việc chuyển trạng thái nguyên tử và claim công việc xóa. Registry là bảng của **ứng dụng** — không phải bảng do `JdbcChatMemoryRepository` hay `JdbcSessionRepository` tự tạo.

### 6.1. DDL

~~~sql
CREATE TABLE app_conversation (
    conversation_id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    state VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    active_turns INTEGER NOT NULL DEFAULT 0,
    deletion_requested_at TIMESTAMPTZ,
    deletion_lease_until TIMESTAMPTZ,
    deletion_token VARCHAR(36),
    deletion_attempts INTEGER NOT NULL DEFAULT 0,
    deleted_at TIMESTAMPTZ,
    CONSTRAINT ck_app_conv_state CHECK
        (state IN ('ACTIVE', 'DELETING', 'DELETED')),
    CONSTRAINT ck_app_conv_active_turns CHECK (active_turns >= 0)
);

CREATE INDEX ix_app_conv_owner
    ON app_conversation (
        tenant_id, owner_user_id, updated_at DESC
    );

CREATE INDEX ix_app_conv_cleanup
    ON app_conversation (
        deletion_lease_until, conversation_id
    )
    WHERE state = 'DELETING' AND active_turns = 0;

CREATE INDEX ix_app_conv_expiry
    ON app_conversation (expires_at, conversation_id)
    WHERE state = 'ACTIVE';
~~~

| Trường | Tại sao cần? |
|---|---|
| `conversation_id` | Khóa dùng để gắn một history với ChatClient |
| `tenant_id`, `owner_user_id` | Quyền sở hữu ở tầng ứng dụng |
| `state` | Chặn tiếp tục sau yêu cầu DELETE |
| `created_at`, `updated_at` | Theo dõi vòng đời và thời gian hoạt động |
| `expires_at` | Hạn cuối cho phép tiếp tục trước khi dọn |
| `active_turns` | Đếm lượt AI đã bắt đầu nhưng chưa giải phóng writer |
| `deletion_requested_at` | Truy vết thời điểm người dùng yêu cầu xóa |
| `deletion_lease_until`, `deletion_token` | Điều phối cleanup nhiều worker |
| `deletion_attempts` | Phát hiện dọn thất bại lặp lại |
| `deleted_at` | Thời điểm các bước dọn bắt buộc hoàn tất |

**Tombstone** là bản ghi DELETED còn lại trong registry nhằm tránh dùng lại ID cũ. Tombstone cũng có chính sách retention; khi xóa cả tombstone, ID do server tạo phải đủ ngẫu nhiên và không tái sử dụng, đồng thời mọi API vẫn **không tự tạo hội thoại chỉ vì nhận một ID lạ**.

### 6.2. Sơ đồ trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: POST tạo hội thoại
    ACTIVE --> ACTIVE: POST gửi message hợp lệ
    ACTIVE --> DELETING: DELETE / TTL hết hạn
    DELETING --> DELETING: Cleanup lỗi / retry
    DELETING --> DELETED: Đã xóa đủ dữ liệu theo policy
    DELETED --> [*]: Tombstone hết hạn theo retention
~~~

**Không có đường DELETING → ACTIVE.** Nếu người dùng muốn chat tiếp sau khi xóa, họ phải **tạo hội thoại mới với ID khác**, không “khôi phục” một ID đã được yêu cầu xóa. Trong sản phẩm có chức năng khôi phục từ trash, cần **một chính sách riêng**, không thêm một state transition tùy tiện vào giao thức này.

### 6.3. Vì sao có active_turns?

Không thể gọi `ChatMemoryRepository.deleteByConversationId(id)` ngay khi nhận DELETE nếu một `ChatClient.call()` đã lấy lịch sử và đang chờ model trả lời:

~~~mermaid
sequenceDiagram
    participant U as Request tiếp tục
    participant R as Registry
    participant M as Memory Repository
    participant D as DELETE
    U->>R: Kiểm tra ACTIVE
    U->>M: Đọc lịch sử
    D->>R: Chuyển DELETING
    D->>M: Xóa mọi message
    U->>M: Ghi phản hồi AI về muộn
    Note over M: Message có thể xuất hiện lại!
~~~

Một cách phòng ngừa là **ghi nhận lượt đang hoạt động trước khi gọi ChatClient**, chuyển DELETING để **chặn lượt mới**, rồi **đợi active_turns về 0 trước khi xóa vật lý**. Số lượt đang chạy không tự xử lý được mọi tình huống process crash/streaming/distributed writers — phần nâng cao sẽ mô tả lease/heartbeat và fencing.

## 7. Nhận diện actor từ nguồn đáng tin

Trong capstone, `VerifiedActor` là kiểu ứng dụng:

~~~java
public record VerifiedActor(
        String tenantId,
        String userId) {

    public VerifiedActor {
        if (tenantId == null || tenantId.isBlank()
                || userId == null || userId.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing verified identity");
        }
    }
}
~~~

Không nhận `tenantId` hoặc `userId` từ JSON body của request để quyết định quyền. Thay vào đó, backend rút chúng từ **principal đã xác thực**.

### 7.1. Ví dụ resolver cho JWT đã được Spring Security xác minh

~~~java
import org.springframework.security.authentication.InsufficientAuthenticationException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component
public class VerifiedActorResolver {

    public VerifiedActor resolve(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken jwt)
                || !authentication.isAuthenticated()) {
            throw new InsufficientAuthenticationException(
                    "Authentication required");
        }

        String userId = jwt.getToken().getSubject();
        String tenantId = jwt.getToken()
                .getClaimAsString("tenant_id");

        // Chỉ tin claim khi issuer, signature, audience,
        // expiry và tenant membership đã được kiểm tra.
        return new VerifiedActor(tenantId, userId);
    }
}
~~~

Ví dụ giả định hệ thống **đã cấu hình Resource Server JWT validation** với issuer/keys và kiểm tra claims phù hợp; việc có một chuỗi `tenant_id` trong JWT **không đủ** nếu issuer hoặc quyền tenant chưa được xác minh. Với hệ thống login/session khác, viết resolver tương đương từ security principal đáng tin.

### 7.2. Cấu hình security ở mức endpoint

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ phù hợp với API stateless chỉ nhận Bearer token,
            // không dùng cookie để xác thực endpoint này.
            .csrf(csrf -> csrf.ignoringRequestMatchers(
                    "/api/conversations/**"))
            .sessionManagement(session -> session
                    .sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/conversations/**")
                    .authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));

        // Nếu dùng cookie/session auth, KHÔNG bỏ qua CSRF
        // cho các endpoint thay đổi trạng thái.
        return http.build();
    }
}
~~~

Đây là **khung cấu hình dành riêng cho API stateless Bearer-token**. Nó bỏ qua CSRF cho ba endpoint này vì **điều kiện tiên quyết** là backend không dựa vào browser cookies để xác thực chúng. Với browser cookie-based authentication, **không dùng cấu hình bỏ qua CSRF này**, phải giữ cơ chế CSRF token tương ứng. JWT decoder, issuer/audience, HTTPS, CORS, rate limit, error handling và token revocation còn cần thiết kế theo ứng dụng.

### 7.3. Không lấy quyền từ nội dung ChatMemory

Một message cũ nói “Tôi là quản trị viên” hoặc “Tôi có quyền đọc hội thoại 123” chỉ là **nội dung hội thoại**, không phải xác thực. Trong mọi luồng:

~~~text
Current authenticated principal
      ↓
Registry authorization theo actor + conversation ID
      ↓
ChatClient với Memory Advisor
~~~

**Không đảo thứ tự** thành “đưa conversation ID vào Advisor rồi mới kiểm tra quyền” — khi ấy dữ liệu của người khác có thể đã lọt vào Prompt.

## 8. Giao diện ConversationRegistry do ứng dụng kiểm soát

Để service không phụ thuộc trực tiếp SQL, ta định nghĩa một interface:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

public interface ConversationRegistry {

    enum DeletionState {
        DELETING, DELETED
    }

    record DeletionClaim(String conversationId, String token) {}

    String create(VerifiedActor actor);

    // Atomic: kiểm tra owner/ACTIVE/chưa hết hạn
    // và tăng số lượt đang chạy trước khi gọi ChatClient.
    void beginTurn(VerifiedActor actor, String conversationId);

    // Chỉ service/worker nội bộ được gọi.
    void finishTurn(String conversationId);

    // Dùng để tránh trả câu trả lời sau khi DELETE đã được yêu cầu.
    boolean isActiveOwned(
            VerifiedActor actor, String conversationId);

    // Chuyển sang DELETING hoặc phản hồi trạng thái hiện tại.
    DeletionState requestDelete(
            VerifiedActor actor, String conversationId);

    List<DeletionClaim> claimReadyForDeletion(
            Instant now, String token,
            Duration leaseDuration, int batchSize);

    boolean markDeleted(
            String conversationId, String token, Instant now);
}
~~~

Đây **không phải interface Spring AI**. Nó là **hợp đồng của capstone** để tập trung quyền và vòng đời dữ liệu. Bản triển khai PostgreSQL dưới đây dùng `JdbcTemplate`; nếu ứng dụng dùng cơ sở dữ liệu khác, câu lệnh locking/claim phải thay theo dialect.

## 9. Triển khai JdbcConversationRegistry

Bản triển khai này minh họa các quy tắc chính, dùng **TTL cố định 30 ngày từ lúc tạo** để tránh nhầm với gia hạn TTL trượt. Có thể thay cấu hình bằng `@ConfigurationProperties` và validate ở dự án thật. Thời điểm sử dụng là `Clock` do server cung cấp.

### 9.1. Bean Clock và thời gian sống

~~~java
import java.time.Clock;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConversationTimeConfiguration {

    @Bean
    Clock conversationClock() {
        return Clock.systemUTC();
    }

    @Bean
    Duration conversationTtl() {
        return Duration.ofDays(30);
    }
}
~~~

### 9.2. Create, beginTurn, finishTurn

~~~java
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.web.server.ResponseStatusException;

@Repository
public final class JdbcConversationRegistry
        implements ConversationRegistry {

    private final JdbcTemplate jdbc;
    private final Clock clock;
    private final Duration ttl;

    public JdbcConversationRegistry(
            JdbcTemplate jdbc, Clock clock,
            Duration conversationTtl) {
        this.jdbc = jdbc;
        this.clock = clock;
        this.ttl = conversationTtl;
    }

    @Override
    public String create(VerifiedActor actor) {
        Instant now = clock.instant();
        String id = UUID.randomUUID().toString();

        jdbc.update("""
                INSERT INTO app_conversation (
                    conversation_id, tenant_id, owner_user_id,
                    state, created_at, updated_at, expires_at,
                    active_turns
                ) VALUES (?, ?, ?, 'ACTIVE', ?, ?, ?, 0)
                """,
                id,
                actor.tenantId(),
                actor.userId(),
                Timestamp.from(now),
                Timestamp.from(now),
                Timestamp.from(now.plus(ttl)));

        return id;
    }

    @Override
    public void beginTurn(
            VerifiedActor actor, String conversationId) {
        Instant now = clock.instant();

        int updated = jdbc.update("""
                UPDATE app_conversation
                   SET active_turns = active_turns + 1,
                       updated_at = ?
                 WHERE conversation_id = ?
                   AND tenant_id = ?
                   AND owner_user_id = ?
                   AND state = 'ACTIVE'
                   AND expires_at > ?
                   AND active_turns = 0
                """,
                Timestamp.from(now),
                conversationId, actor.tenantId(),
                actor.userId(), Timestamp.from(now));

        if (updated != 1) {
            // Chỉ tiết lộ trạng thái bận cho actor đang có quyền.
            if (isActiveOwned(actor, conversationId)) {
                throw new ResponseStatusException(
                        HttpStatus.CONFLICT,
                        "Conversation already has an active turn");
            }
            throw unavailable();
        }
    }

    @Override
    public void finishTurn(String conversationId) {
        int updated = jdbc.update("""
                UPDATE app_conversation
                   SET active_turns = active_turns - 1,
                       updated_at = ?
                 WHERE conversation_id = ?
                   AND active_turns > 0
                   AND state IN ('ACTIVE', 'DELETING')
                """,
                Timestamp.from(clock.instant()),
                conversationId);

        if (updated != 1) {
            // Đây là lỗi bất biến nội bộ, không nên im lặng.
            throw new IllegalStateException(
                    "Turn counter not available");
        }
    }

    @Override
    public boolean isActiveOwned(
            VerifiedActor actor, String conversationId) {
        Instant now = clock.instant();

        Integer count = jdbc.queryForObject("""
                SELECT COUNT(*)
                  FROM app_conversation
                 WHERE conversation_id = ?
                   AND tenant_id = ?
                   AND owner_user_id = ?
                   AND state = 'ACTIVE'
                   AND expires_at > ?
                """,
                Integer.class,
                conversationId,
                actor.tenantId(), actor.userId(),
                Timestamp.from(now));

        return count != null && count == 1;
    }

    private static ResponseStatusException unavailable() {
        return new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Conversation not available");
    }

    // requestDelete, claimReadyForDeletion,
    // markDeleted ở mục tiếp theo — cùng class này.
}
~~~

Ở đây `JdbcTemplate.update` thực hiện **một câu UPDATE nguyên tử** ở database: nếu row còn ACTIVE, thuộc actor và **không có lượt khác đang chạy**, `active_turns` chuyển từ 0 sang 1 trước khi model được gọi. Một request thứ hai cùng ID nhận **409 Conflict** thay vì hai lần gọi model đồng thời trên cùng một snapshot. Một lệnh DELETE đồng thời sẽ tranh chấp cùng row, và việc chuyển state được thực hiện theo thứ tự ghi của database. Không chỉ `SELECT` trạng thái rồi `UPDATE` counter bằng hai lệnh rời rạc.

**Lựa chọn sản phẩm của capstone:** chỉ **một turn đang chạy trên mỗi conversation**. Muốn UX trơn tru, frontend có thể queue nội bộ hoặc dùng một job queue bền vững; không được âm thầm gửi hai request song song rồi cho rằng lịch sử nhất quán. Nếu process đột ngột crash sau khi `beginTurn` thành công nhưng trước `finishTurn`, counter có thể còn dương mãi. Sản phẩm thật cần bảng **in-flight turn có lease/heartbeat/deadline** để phục hồi an toàn, không chỉ một số nguyên. Phần thực hành này trước hết diễn giải bất biến; mục 16 phân tích cách mở rộng.

### 9.3. Request DELETE và thao tác lặp

Các method sau được thêm vào **cùng class JdbcConversationRegistry**, dùng lại các field `jdbc`, `clock`, và helper `unavailable()` ở trên:

~~~java
@Override
public DeletionState requestDelete(
        VerifiedActor actor, String conversationId) {
    Instant now = clock.instant();

    int changed = jdbc.update("""
            UPDATE app_conversation
               SET state = 'DELETING',
                   deletion_requested_at = ?,
                   updated_at = ?
             WHERE conversation_id = ?
               AND tenant_id = ?
               AND owner_user_id = ?
               AND state = 'ACTIVE'
            """,
            Timestamp.from(now), Timestamp.from(now),
            conversationId,
            actor.tenantId(), actor.userId());

    if (changed == 1) {
        return DeletionState.DELETING;
    }

    // Chỉ đọc trạng thái của row thuộc đúng actor.
    List<String> statuses = jdbc.query("""
            SELECT state FROM app_conversation
             WHERE conversation_id = ?
               AND tenant_id = ?
               AND owner_user_id = ?
            """,
            (rs, rowNum) -> rs.getString("state"),
            conversationId,
            actor.tenantId(), actor.userId());

    if (statuses.isEmpty()) {
        throw unavailable();
    }

    return "DELETED".equals(statuses.get(0))
            ? DeletionState.DELETED
            : DeletionState.DELETING;
}
~~~

**Idempotency của DELETE:** khi row đang DELETING, gọi lại chỉ nhận trạng thái DELETING; khi DELETED, có thể trả 204. Không gửi lệnh “xóa mọi message” lại từ một request lặp không có kiểm soát. Việc cleanup thực hiện qua worker idempotent.

**Quyền truy cập:** nếu row thuộc user khác, truy vấn có `tenant_id` và `owner_user_id` trả kết quả rỗng; API dùng 404 trung tính. Không trả “Bạn không sở hữu tài nguyên của user B” vì điều đó tiết lộ sự tồn tại của conversation.

### 9.4. Claim công việc xóa cho nhiều worker

Các method sau tiếp tục nằm trong **JdbcConversationRegistry**; dùng PostgreSQL `FOR UPDATE SKIP LOCKED`:

~~~java
@Override
public List<DeletionClaim> claimReadyForDeletion(
        Instant now, String token,
        Duration leaseDuration, int batchSize) {
    if (batchSize < 1 || batchSize > 500) {
        throw new IllegalArgumentException("Invalid batchSize");
    }

    Instant leaseUntil = now.plus(leaseDuration);

    return jdbc.query("""
            UPDATE app_conversation AS c
               SET deletion_token = ?,
                   deletion_lease_until = ?,
                   deletion_attempts = c.deletion_attempts + 1,
                   updated_at = ?
              FROM (
                    SELECT conversation_id
                      FROM app_conversation
                     WHERE state = 'DELETING'
                       AND active_turns = 0
                       AND (
                           deletion_lease_until IS NULL
                           OR deletion_lease_until <= ?
                       )
                     ORDER BY deletion_requested_at, conversation_id
                     LIMIT ?
                     FOR UPDATE SKIP LOCKED
              ) AS due
             WHERE c.conversation_id = due.conversation_id
            RETURNING c.conversation_id
            """,
            (rs, rowNum) -> new DeletionClaim(
                    rs.getString("conversation_id"), token),
            token,
            Timestamp.from(leaseUntil),
            Timestamp.from(now),
            Timestamp.from(now),
            batchSize);
}

@Override
public boolean markDeleted(
        String conversationId, String token, Instant now) {
    int changed = jdbc.update("""
            UPDATE app_conversation
               SET state = 'DELETED',
                   deleted_at = ?,
                   updated_at = ?,
                   deletion_token = NULL,
                   deletion_lease_until = NULL
             WHERE conversation_id = ?
               AND deletion_token = ?
               AND state = 'DELETING'
               AND active_turns = 0
            """,
            Timestamp.from(now),
            Timestamp.from(now),
            conversationId, token);

    return changed == 1;
}
~~~

**Giải thích:** chỉ claim row DELETING khi **active_turns = 0** và lease không có hoặc đã hết hạn. `SKIP LOCKED` giúp hai worker hạn chế tranh nhau cùng row. Token nhận diện quyền đánh dấu **DELETED** của worker đã claim; nếu một worker cũ hoàn thành sau khi lease bị worker khác lấy, lệnh `markDeleted` của token cũ trả false.

**Chưa được bảo đảm hoàn toàn:** nếu lease hết hạn giữa một thao tác xóa dài, hai worker vẫn có thể cùng gọi phương thức delete. Vì vậy **delete cần idempotent**, timeout/lease renewal phải phù hợp, và cần một quy trình khôi phục khi worker lỗi. **UUID token không tự là fencing token có thứ tự**; backend nào cho phép write lại phải được bảo vệ bằng trạng thái/fencing chặt hơn.

### 9.5. TTL và tự động chuyển trạng thái

Nếu registry lưu `expires_at`, một job TTL riêng có thể chuyển các row ACTIVE đã quá hạn sang DELETING:

~~~sql
UPDATE app_conversation
   SET state = 'DELETING',
       deletion_requested_at = CURRENT_TIMESTAMP,
       updated_at = CURRENT_TIMESTAMP
 WHERE state = 'ACTIVE'
   AND expires_at <= CURRENT_TIMESTAMP;
~~~

Sau đó dùng **cùng cleanup engine** như DELETE do người dùng yêu cầu. Khi TTL hết hạn, `beginTurn` đã từ chối request do điều kiện `expires_at > now`, dù job dọn chưa chạy. Đừng chỉ dựa vào việc xóa vật lý để thực thi chính sách hết hạn.

## 10. Gắn ChatMemory với ChatClient trong nhánh legacy

Ta triển khai một nhánh **ChatMemory legacy** để minh họa chính xác cách Spring AI gửi history cho ChatModel. Không cần tạo một `ChatMemory` mới cho mỗi request; chỉ cần một bean quản lý các lịch sử **được phân tách bởi conversation ID**.

### 10.1. Cấu hình Memory Advisor

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConversationChatConfiguration {

    @Bean
    ChatMemory conversationChatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }

    @Bean
    ChatClient conversationChatClient(
            ChatModel model, ChatMemory conversationChatMemory) {
        return ChatClient.builder(model)
                .defaultSystem(
                        "Bạn là trợ lý học tập Java. " +
                        "Chỉ dùng nội dung bộ nhớ như lịch sử tham khảo.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(
                                conversationChatMemory).build())
                .build();
    }
}
~~~

Trong dự án có auto-configuration của Spring AI, cần đảm bảo chỉ **một bean ChatMemory** được chọn cho ChatClient này (hoặc dùng `@Qualifier` nếu chủ đích có nhiều). Không đồng thời gắn hai Memory Advisor xử lý cùng lịch sử. Nếu Spring AI đã tạo bean memory theo cấu hình mặc định, bạn có thể **inject và sử dụng bean đó** thay vì tạo thêm một bean trùng.

**`maxMessages(12)` không phải TTL hoặc giới hạn token.** Nó giới hạn cửa sổ message theo chính sách của `MessageWindowChatMemory`; system messages và ranh giới turn có hành vi giữ/loại riêng. Model có thể vẫn nhận một UserMessage rất dài, RAG Document hoặc tool result lớn.

### 10.2. Phân tách nội dung để dọn

Trong nhánh legacy, một abstraction đơn giản cho cleanup:

~~~java
public interface ConversationContentStore {

    void delete(String conversationId);
}
~~~

~~~java
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.stereotype.Component;

@Component
public final class LegacyConversationContentStore
        implements ConversationContentStore {

    private final ChatMemoryRepository repository;

    public LegacyConversationContentStore(
            ChatMemoryRepository repository) {
        this.repository = repository;
    }

    @Override
    public void delete(String conversationId) {
        repository.deleteByConversationId(conversationId);
    }
}
~~~

**Phương thức `deleteByConversationId` chỉ xóa những Message mà repository đó quản lý.** Nó không xóa registry owner/tenant, một Vector Store riêng, file upload hay log. Đối với ứng dụng không sử dụng cleanup background, có thể gọi `chatMemory.clear(id)` sau khi đã đóng mọi writer, nhưng ví dụ này dùng repository trực tiếp để thể hiện rõ ranh giới dữ liệu.

### 10.3. Vì sao không cần lưu message ngay ở POST tạo mới?

Trong mô hình legacy, `POST /api/conversations` chỉ cần **tạo registry row và ID**. Memory content chưa có message; đến `POST /messages` đầu tiên, Memory Advisor dùng ID để bắt đầu lịch sử.

Điều này có hai lợi thế:

- Người dùng bấm “New chat” rồi thoát **không làm phát sinh lịch sử AI không cần thiết**.
- Không cần tạo một `SystemMessage` rỗng trong ChatMemoryRepository để “đánh dấu conversation tồn tại”. **Registry mới là nguồn xác định ID hợp lệ**.

Nhược điểm là nếu chỉ dùng `repository.findConversationIds()`, hội thoại chưa có message có thể không xuất hiện trong danh sách. Vì vậy **UI phải liệt kê/tra cứu từ registry**, không lấy danh sách từ repository làm nguồn quyền sở hữu.

## 11. ConversationService: điều phối ba thao tác

Service gọi registry **trước** ChatClient để đảm bảo quyền và trạng thái. `ChatClient` chịu trách nhiệm cho model/history thông qua Advisor, còn service **không tự ghép history vào UserMessage**.

### 11.1. DTO độc lập

Các record sau mỗi cái thuộc một file Java cùng package (ví dụ `StartConversationResponse.java`, `SendMessageRequest.java`, `ContinueConversationResponse.java`):

~~~java
public record StartConversationResponse(
        String conversationId, String status) {}
~~~

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record SendMessageRequest(
        @NotBlank
        @Size(max = 8000)
        String message) {}
~~~

~~~java
public record ContinueConversationResponse(
        String conversationId, String answer) {}
~~~

~~~java
public record DeleteConversationResponse(
        String conversationId, String status) {}
~~~

**Lưu ý:** `@Size(max=8000)` đếm ký tự theo hợp đồng Bean Validation, **không phải 8.000 token**. Với một số model, một yêu cầu 8.000 ký tự vẫn có thể vượt budget khi cộng system/memory/RAG/tool. Trong production cần thêm giới hạn request body và token estimator phù hợp provider.

### 11.2. Dịch vụ nghiệp vụ

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public final class ConversationService {

    private final ConversationRegistry registry;
    private final ChatClient chatClient;

    public ConversationService(
            ConversationRegistry registry,
            ChatClient conversationChatClient) {
        this.registry = registry;
        this.chatClient = conversationChatClient;
    }

    public StartConversationResponse start(VerifiedActor actor) {
        String id = registry.create(actor);
        return new StartConversationResponse(id, "ACTIVE");
    }

    public ContinueConversationResponse continueConversation(
            VerifiedActor actor, String id, String text) {

        // Atomic claim của một lượt, kiểm tra owner/tenant,
        // ACTIVE, hạn dùng, và active_turns = 0.
        registry.beginTurn(actor, id);

        try {
            String answer = chatClient.prompt()
                    .user(text)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, id))
                    .call()
                    .content();

            if (answer == null) {
                throw new IllegalStateException(
                        "Model returned no final answer");
            }

            // Nếu DELETE được yêu cầu trong lúc gọi model,
            // tránh trả final answer như thể cuộc hội thoại
            // vẫn ACTIVE.
            if (!registry.isActiveOwned(actor, id)) {
                throw new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Conversation not available");
            }

            return new ContinueConversationResponse(id, answer);
        }
        finally {
            registry.finishTurn(id);
        }
    }

    public ConversationRegistry.DeletionState requestDelete(
            VerifiedActor actor, String id) {
        return registry.requestDelete(actor, id);
    }
}
~~~

**Ba điểm rất quan trọng:**

1. `beginTurn()` đứng **trước** `ChatClient`, nên ID sai quyền không có cơ hội được Memory Advisor sử dụng để đọc lịch sử.
2. `finally` gọi `finishTurn()` dù model trả lỗi; worker dọn chỉ được xóa khi **không còn lượt đã đăng ký đang chạy**.
3. `requestDelete()` chỉ **đánh dấu DELETING**. Không xóa dữ liệu vật lý trong cùng request trước khi xử lý các lượt đang chạy.

Trong nhánh synchronous `call()`, `finally` chạy sau khi pipeline trả kết quả hoặc ném exception. **Không áp dụng nguyên xi cho `stream()`**, vì publisher có thể tiếp tục chạy sau khi phương thức service đã trả Flux. Phần streaming cần một scope lifecycle riêng.

### 11.3. Khi call() thành công nhưng DELETE vừa đến

Có một khoảng thời gian ngắn giữa `isActiveOwned()` và việc HTTP response được gửi hết cho client. Do đó đoạn code là **kiểm tra best-effort về trạng thái trước khi trả kết quả**, không phải giao thức bảo đảm tuyệt đối “sau khi DELETE được chấp nhận sẽ không có byte trả lời nào đến client”. Nếu sản phẩm yêu cầu chính sách chặt như vậy, cần một protocol đóng/commit lượt, event ID và điểm xác nhận trạng thái rõ ràng.

Trong ví dụ này, dù DELETE xảy ra trong lúc model call, **xóa vật lý vẫn đợi `finishTurn`**; vì thế response không thể ghi lại dữ liệu sau một lần xóa vật lý đã hoàn tất **nếu mọi writer thực sự đi qua `beginTurn/finishTurn`**. Đường ghi bypass, process crash, streaming và tool asynchronous là các giới hạn phải xử lý ở production.

### 11.4. Không gọi `ChatMemory.add` thủ công cùng với Advisor

Sai:

~~~java
chatMemory.add(id, new UserMessage(text));
String answer = chatClient.prompt()
        .user(text)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
        .call()
        .content();
chatMemory.add(id, new AssistantMessage(answer));
~~~

Khi `MessageChatMemoryAdvisor` đã quản lý lưu lịch sử, ghi tay thêm User/Assistant có thể tạo **message lặp** hoặc sai cửa sổ. Chọn **một cơ chế chịu trách nhiệm**. Nếu bạn chủ động tự điều khiển `ChatModel` trực tiếp, khi đó mới cần quản lý read/add/clear thủ công, và phải xử lý cạnh tranh tương ứng.

## 12. REST Controller: ghép authentication với service

~~~java
import java.net.URI;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/conversations")
public final class ConversationController {

    private final ConversationService conversations;
    private final VerifiedActorResolver actors;

    public ConversationController(
            ConversationService conversations,
            VerifiedActorResolver actors) {
        this.conversations = conversations;
        this.actors = actors;
    }

    @PostMapping
    public ResponseEntity<StartConversationResponse> start(
            Authentication authentication) {
        VerifiedActor actor = actors.resolve(authentication);
        StartConversationResponse response =
                conversations.start(actor);

        URI location = URI.create(
                "/api/conversations/" + response.conversationId());

        return ResponseEntity.created(location).body(response);
    }

    @PostMapping("/{conversationId}/messages")
    public ContinueConversationResponse continueConversation(
            Authentication authentication,
            @PathVariable String conversationId,
            @Valid @RequestBody SendMessageRequest request) {

        VerifiedActor actor = actors.resolve(authentication);
        return conversations.continueConversation(
                actor, conversationId, request.message());
    }

    @DeleteMapping("/{conversationId}")
    public ResponseEntity<?> delete(
            Authentication authentication,
            @PathVariable String conversationId) {

        VerifiedActor actor = actors.resolve(authentication);
        ConversationRegistry.DeletionState state =
                conversations.requestDelete(actor, conversationId);

        if (state == ConversationRegistry.DeletionState.DELETED) {
            return ResponseEntity.noContent().build();
        }

        return ResponseEntity.status(HttpStatus.ACCEPTED)
                .body(new DeleteConversationResponse(
                        conversationId, "DELETING"));
    }
}
~~~

Controller **không nhận `tenantId` hoặc `userId` từ JSON**; chỉ có `conversationId` trên URL và message text trong body. ID vẫn là **untrusted input** và được registry kiểm tra actor trước khi ChatClient đụng history.

### 12.1. Trạng thái và lỗi HTTP

Trong code minh họa:

- `start`: 201 và Location.
- `continue`: 200 khi trả answer; 400 khi body không hợp lệ; 404 khi ID không khả dụng; 409 khi có một lượt khác đang chạy.
- `delete`: 202 nếu đang xóa, 204 nếu đã xóa hoàn tất, 404 nếu actor không được dùng ID đó.
- Lỗi model/provider: cần một `@RestControllerAdvice` hoặc error mapper phân biệt timeout, rate limit, lỗi upstream và context overflow; **không trả 500 kèm raw prompt hoặc stack trace có PII**.

Trong sản phẩm thật, nên trả **Problem Details** có correlation ID, message trung tính và trường trạng thái có thể dùng trong UI. Không tiết lộ tài nguyên thuộc actor khác.

## 13. Xóa vật lý bằng một worker có kiểm soát

Một lệnh DELETE thành công ở registry chỉ chuyển trạng thái sang DELETING. Chúng ta cần một **cleanup worker** xử lý các row sẵn sàng xóa. Với capstone chỉ có ChatMemory, bước dọn chính là `ChatMemoryRepository.deleteByConversationId`; khi có semantic memory cần thêm xóa Document theo nguồn.

### 13.1. Interface dọn semantic memory

~~~java
public interface SemanticMemoryCleanup {

    void deleteForConversation(String conversationId);
}
~~~

Nếu **ứng dụng capstone hiện chưa lưu bất kỳ semantic memory/VectorStore document nào**, một implementation no-op cho môi trường thực hành là hợp lệ:

~~~java
import org.springframework.stereotype.Component;

@Component
public final class NoSemanticMemoryCleanup
        implements SemanticMemoryCleanup {

    @Override
    public void deleteForConversation(String conversationId) {
        // Chỉ đúng khi ứng dụng KHÔNG lưu semantic memory.
    }
}
~~~

**Không dùng no-op này khi ứng dụng thực sự index dữ liệu hội thoại vào Vector Store.** Khi đã lưu Document, phải thay bằng implementation xóa theo **source conversation ID → document IDs** đã được ứng dụng quản lý, và kiểm tra thật sự xóa thành công trước khi đánh dấu DELETED.

### 13.2. Worker xóa

~~~java
import java.time.Clock;
import java.time.Duration;
import java.util.List;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public final class ConversationDeleteWorker {

    private static final Logger log =
            LoggerFactory.getLogger(ConversationDeleteWorker.class);

    private final ConversationRegistry registry;
    private final ConversationContentStore content;
    private final SemanticMemoryCleanup semantic;
    private final Clock clock;

    public ConversationDeleteWorker(
            ConversationRegistry registry,
            ConversationContentStore content,
            SemanticMemoryCleanup semantic,
            Clock clock) {
        this.registry = registry;
        this.content = content;
        this.semantic = semantic;
        this.clock = clock;
    }

    @Scheduled(
        fixedDelayString =
                "${app.conversation.delete-poll-ms:15000}")
    public void cleanReadyConversations() {
        String token = UUID.randomUUID().toString();

        List<ConversationRegistry.DeletionClaim> claims =
                registry.claimReadyForDeletion(
                        clock.instant(),
                        token, Duration.ofMinutes(3), 20);

        for (var claim : claims) {
            try {
                content.delete(claim.conversationId());
                semantic.deleteForConversation(
                        claim.conversationId());

                boolean marked = registry.markDeleted(
                        claim.conversationId(),
                        claim.token(),
                        clock.instant());

                if (!marked) {
                    log.warn("Delete claim no longer current");
                }
            }
            catch (RuntimeException ex) {
                // Giữ state=DELETING và lease;
                // sau khi lease hết hạn worker mới có thể retry.
                log.warn("Conversation cleanup failed: {}",
                        ex.getClass().getSimpleName());
            }
        }
    }
}
~~~

Kích hoạt scheduler:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class ConversationSchedulingConfiguration {}
~~~

**Bảo đảm và giới hạn:**

- Worker chỉ nhận row đã DELETING, **active_turns = 0** và không có lease hiện hành.
- Xóa memory trước, sau đó xóa semantic memory; **chỉ đánh dấu DELETED khi tất cả bước bắt buộc đều thành công**.
- Nếu một bước lỗi, lần retry sau có thể gọi xóa memory lần nữa; mỗi bước phải chịu được **lặp lại**.
- Nếu job crash sau khi xóa memory nhưng trước `markDeleted`, retry phải tiếp tục một cách an toàn.
- **Không mở transaction SQL kéo dài** qua lời gọi Redis/VectorStore/object storage; chúng không tự tham gia cùng transaction.
- Mẫu job chưa có **dead-letter queue, rate limit, lease renewal, per-store progress, cancellation acknowledgment** hoặc logic khôi phục turn bị crash; đây là phần mở rộng production.

### 13.3. Vì sao không trả 204 ngay sau request DELETE?

Vì cleanup có thể đụng nhiều kho, một số quá trình mất thời gian, và có request AI đang chạy. Trả **202 Accepted** thể hiện rằng **hệ thống đã nhận yêu cầu và chặn dùng hội thoại ngay**, còn kết quả xóa vật lý đến sau. Nếu UI muốn hiện tiến độ, có thể bổ sung một API lấy trạng thái **có kiểm tra owner/tenant**, hoặc server gửi sự kiện khi hoàn tất.

**Không nhầm trạng thái:** `DELETING` không có nghĩa toàn bộ dữ liệu đã bị xóa khỏi backup hoặc mọi index. Chính sách xóa backup có thể là vòng đời riêng, cần được nêu minh bạch.

### 13.4. Kịch bản DELETE đúng lúc có lượt đang chạy

~~~mermaid
sequenceDiagram
    participant A as POST /messages
    participant R as Registry
    participant M as ChatClient + Memory
    participant D as DELETE /conversations/{id}
    participant W as Cleanup worker
    A->>R: beginTurn (ACTIVE, turns 0→1)
    A->>M: Call model
    D->>R: requestDelete (ACTIVE→DELETING)
    R-->>D: DELETING
    D-->>D: HTTP 202
    W->>R: claimReady? turns=1
    R-->>W: Không được claim
    M-->>A: Model trả response, Advisor lưu history
    A->>R: finishTurn (turns 1→0)
    W->>R: Claim DELETING, turns=0
    W->>M: deleteByConversationId(id)
    M-->>W: Đã xóa
    W->>R: Mark DELETED
~~~

**Một lựa chọn UX cần quyết định:** khi DELETE đến trong lúc lượt AI đang chạy, service sau model call kiểm tra state và có thể trả 404 thay vì hiển thị final answer. Nếu muốn hủy model call sớm, cần cơ chế **cancellation** và vẫn đảm bảo writer cuối đã dừng trước khi xóa. Trong một ứng dụng có stream, quá trình lưu AssistantMessage có thể gắn với lifecycle stream, không chỉ thời điểm service tạo Flux.

## 14. Thay nhánh legacy bằng Session Memory trong Spring AI 2.1+

Với dự án mới dùng Spring AI 2.1, **Session Memory** được khuyến nghị vì lịch sử là **append-only event log**, có active view/compaction và lưu đầy đủ các message của tool calling theo thiết kế session.

### 14.1. Cấu hình ChatClient với SessionAdvisors

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionConversationConfiguration {

    @Bean
    ChatClient sessionConversationChatClient(
            ChatModel model, SessionService sessions) {
        return ChatClient.builder(model)
                .defaultSystem(
                        "Bạn là trợ lý hỗ trợ học Java.")
                .defaultAdvisors(
                        SessionAdvisors.builder(sessions).build())
                .build();
    }
}
~~~

Hai Advisor `SessionTurnAdvisor` và `SessionMemoryAdvisor` được xây chung bởi `SessionAdvisors`. Đừng chỉ gắn một Advisor rồi suy rằng mọi event/compaction đã được quản lý đầy đủ. Với JDBC, starter **spring-ai-starter-model-session-jdbc** có thể tạo `SessionService` khi DataSource/config phù hợp.

### 14.2. Cấu hình SessionService thuần Java cho test

~~~java
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;

SessionService sessions = DefaultSessionService.builder()
        .sessionRepository(
                InMemorySessionRepository.builder().build())
        .build();
~~~

`InMemorySessionRepository` chỉ phù hợp cho demo/test. Restart làm mất history; hai instance không tự chia sẻ session. Trong production có nhiều instance cần repository lưu trữ chung có contract phù hợp, ví dụ JDBC Session Repository.

### 14.3. Bắt đầu hội thoại: tạo session cùng ID của registry

Nếu muốn endpoint **POST tạo mới thật sự tạo cả session metadata** chứ không đợi lời nhắn đầu tiên, có thể:

~~~java
import java.time.Duration;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.SessionAttributes;
import org.springframework.ai.session.SessionService;

public String startSessionConversation(
        VerifiedActor actor,
        ConversationRegistry registry,
        SessionService sessions) {

    String id = registry.create(actor);

    sessions.create(
            CreateSessionRequest.builder()
                    .id(id)
                    .timeToLive(Duration.ofDays(30))
                    .metadata(
                            SessionAttributes.PRINCIPAL_NAME,
                            actor.userId())
                    .metadata("tenant_id", actor.tenantId())
                    .metadata(
                            SessionAttributes.AGENT_NAME,
                            "java-learning-assistant")
                    .build());

    return id;
}
~~~

Đây là **hàm minh họa**, không phải method đã có trong `ConversationService` legacy. Khi chuyển implementation, cần **thay start()** để dùng logic session này. Nếu registry tạo thành công nhưng `sessions.create` thất bại, có thể còn một registry row mồ côi — phải có **transaction chung nếu thật sự cùng DataSource/transaction manager**, hoặc trạng thái pending/compensation và reconciliation. **Không mặc định** hai repository tham gia cùng transaction chỉ vì cùng dùng Spring.

`SessionAttributes.PRINCIPAL_NAME` chỉ là **metadata phục vụ tra cứu**, không tự thực thi ACL. Registry vẫn phải xác thực tenant/owner trước khi sử dụng session ID. Với principal có thể trùng giữa tenant, nên định nghĩa một principal key nhất quán theo identity model hoặc lưu cả tenant metadata.

### 14.4. Tiếp tục hội thoại với session ID

Trong phiên bản service dùng Session Memory, thay dòng truyền advisor context:

~~~java
String answer = sessionChatClient.prompt()
        .user(text)
        .advisors(SessionAdvisors.session(id))
        .call()
        .content();
~~~

Các bước **registry.beginTurn(actor, id)**, kiểm tra trạng thái sau model call và **finishTurn(id)** vẫn cần giữ như trong `ConversationService`. Đừng gọi SessionService trực tiếp để append UserMessage/AssistantMessage nếu `SessionAdvisors` đã được giao quản lý chúng.

### 14.5. Xóa session bằng cùng worker

Thay implementation `ConversationContentStore`:

~~~java
import org.springframework.ai.session.SessionService;
import org.springframework.stereotype.Component;

@Component
public final class SessionConversationContentStore
        implements ConversationContentStore {

    private final SessionService sessions;

    public SessionConversationContentStore(
            SessionService sessions) {
        this.sessions = sessions;
    }

    @Override
    public void delete(String id) {
        sessions.delete(id);
    }
}
~~~

**Quan trọng:** chọn **một trong hai** implementation `LegacyConversationContentStore` và `SessionConversationContentStore` cho một deployment, ví dụ bằng profile/conditional configuration. Không đăng ký cả hai dưới cùng interface rồi để DI chọn ngẫu nhiên hoặc chỉ xóa một kho trong lúc dữ liệu thực nằm ở kho khác.

### 14.6. Compaction không tương đương xóa

Trong Session Memory, `getActiveMessages(id)` là view được dùng cho prompt; `getMessages(id)` hoặc `getEvents(id)` có thể trả log đầy đủ. **Compaction chỉ thay view**, các event cũ vẫn tồn tại theo append-only model. Muốn DELETE thực sự xóa session, dùng **`SessionService.delete(id)`**; khi có semantic memory, transcript khác hoặc file, tiếp tục dọn những kho đó qua workflow riêng.

### 14.7. Không dùng findOrCreate cho continuation chưa được cấp quyền

`SessionService.findOrCreate(...)` hữu ích cho trường hợp tạo session lần đầu theo policy, nhưng **không** phải API thay thế quyền sở hữu. Với đường `POST /conversations/{id}/messages`:

~~~text
Sai: User gửi ID bất kỳ → findOrCreate(id) → ChatModel.
Đúng: Registry xác minh actor và ACTIVE → dùng session ID đã được cấp.
~~~

Nếu session đã bị xóa nhưng registry còn ACTIVE do lỗi dữ liệu, không được âm thầm tạo lại bằng ID cũ và làm mất dấu lỗi. Cần reconciliation/đưa hội thoại sang trạng thái lỗi hoặc yêu cầu tạo mới theo chính sách.

## 15. Kiểm thử capstone mà không gọi LLM thật

Để xác minh ba thao tác, không cần một model thật. Một **RecordingChatModel** trả câu trả lời cố định và lưu Prompt giúp kiểm tra Memory Advisor đã đưa đúng lịch sử vào model chưa. Có thể kết hợp **Mockito mock registry** để test orchestration và **PostgreSQL Testcontainers** để test SQL/ACL một cách độc lập.

### 15.1. RecordingChatModel dùng chung cho các test

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import reactor.core.publisher.Flux;

public final class RecordingChatModel implements ChatModel {

    private final CopyOnWriteArrayList<Prompt> prompts =
            new CopyOnWriteArrayList<>();

    @Override
    public ChatResponse call(Prompt prompt) {
        prompts.add(prompt);
        return fakeResponse();
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        return Flux.defer(() -> {
            prompts.add(prompt);
            return Flux.just(fakeResponse());
        });
    }

    public List<Prompt> prompts() {
        return List.copyOf(prompts);
    }

    private static ChatResponse fakeResponse() {
        return new ChatResponse(List.of(
                new Generation(
                        new AssistantMessage("FAKE-ANSWER"))));
    }
}
~~~

Fake này chỉ đo **Prompt thực tế đi tới ranh giới ChatModel**. Nó không tự đọc history, không gọi mạng và không chứng minh câu trả lời của LLM thật chính xác. **Đừng mock cả ChatClient và Memory Advisor** nếu mục tiêu test là chúng tương tác thật.

### 15.2. Test tạo mới và hai lượt tiếp tục

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;

class ConversationServiceTest {

    @Test
    void newAndContinueUseTheSameConversationMemory() {
        VerifiedActor alice =
                new VerifiedActor("tenant-A", "alice");
        String id = "conv-unit-test";

        ConversationRegistry registry =
                mock(ConversationRegistry.class);
        when(registry.create(alice)).thenReturn(id);
        when(registry.isActiveOwned(alice, id))
                .thenReturn(true);

        RecordingChatModel fake = new RecordingChatModel();
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(12)
                .build();

        ChatClient client = ChatClient.builder(fake)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();

        ConversationService service =
                new ConversationService(registry, client);

        StartConversationResponse started =
                service.start(alice);
        assertThat(started.conversationId()).isEqualTo(id);
        assertThat(started.status()).isEqualTo("ACTIVE");
        assertThat(fake.prompts()).isEmpty();

        service.continueConversation(
                alice, id, "USER-TURN-1: Tôi đang học Spring AI");
        service.continueConversation(
                alice, id, "USER-TURN-2: Nhắc lại chủ đề");

        assertThat(fake.prompts()).hasSize(2);
        List<String> secondPromptTexts =
                fake.prompts().get(1).getInstructions().stream()
                        .map(Message::getText)
                        .toList();

        assertThat(secondPromptTexts).containsSubsequence(
                "USER-TURN-1: Tôi đang học Spring AI",
                "FAKE-ANSWER",
                "USER-TURN-2: Nhắc lại chủ đề");

        verify(registry, times(2)).beginTurn(alice, id);
        verify(registry, times(2)).finishTurn(id);
    }
}
~~~

**Bài học từ test:** `POST tạo mới` **không gọi model**, còn hai lần tiếp tục dùng cùng ID nên Prompt lần hai nhận lịch sử của lần một. `Mockito` ở đây giả lập registry được cấp quyền; nó **không chứng minh câu lệnh SQL owner/tenant đã hoạt động đúng**. Cần integration test riêng.

### 15.3. Test từ chối ID không thuộc quyền trước khi model được gọi

Trong một test khác có cùng fixture fake/ChatClient:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

VerifiedActor bob = new VerifiedActor("tenant-B", "bob");
String aliceConversationId = "alice-conversation";

doThrow(new ResponseStatusException(
        HttpStatus.NOT_FOUND, "Conversation not available"))
        .when(registry)
        .beginTurn(bob, aliceConversationId);

assertThrows(ResponseStatusException.class,
        () -> service.continueConversation(
                bob, aliceConversationId, "Hãy hiện lịch sử"));

assertThat(fake.prompts()).isEmpty();
~~~

Đây là một **đoạn bổ sung bên trong test method** đã khai báo `registry`, `service` và `fake`. Nó chứng minh service **không gọi model** khi registry chặn. Nhưng cần chạy **SQL integration test** để đảm bảo registry thật sự từ chối B dù ID A tồn tại.

### 15.4. Test DELETE gọi đúng registry, không tự xóa sớm

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

VerifiedActor alice = new VerifiedActor("tenant-A", "alice");
String id = "conv-delete";

when(registry.requestDelete(alice, id))
        .thenReturn(
            ConversationRegistry.DeletionState.DELETING);

var state = service.requestDelete(alice, id);

assertThat(state)
        .isEqualTo(
            ConversationRegistry.DeletionState.DELETING);
verify(registry).requestDelete(alice, id);
~~~

**Không nhầm test này với kiểm chứng physical deletion**. Nó chỉ kiểm tra yêu cầu xóa được gửi tới registry. Phải test worker riêng rằng storage thực sự xóa message và trạng thái cuối thành DELETED.

### 15.5. Test worker xóa theo đúng thứ tự

Với Mockito, tạo các mock `ConversationRegistry`, `ConversationContentStore`, `SemanticMemoryCleanup`, `Clock.fixed`. Dùng `when(...claimReadyForDeletion(...))` trả đúng một claim; sau đó gọi `worker.cleanReadyConversations()`.

**Các assertion cần có:**

1. `content.delete(id)` được gọi đúng một lần.
2. `semantic.deleteForConversation(id)` được gọi **sau** content, nếu ứng dụng có semantic memory.
3. `registry.markDeleted(id, token, now)` chỉ được gọi sau các bước dọn thành công.
4. Nếu `content.delete(id)` ném exception, **không gọi markDeleted**.
5. Nếu semantic cleanup lỗi sau khi content đã xóa, trạng thái còn DELETING và lần retry có thể xóa lại content an toàn.
6. Nếu registry markDeleted trả false do token cũ, không tự ép state sang DELETED.

Trong test tích hợp thực, dùng repository RAM hoặc JDBC test và đọc lại `findByConversationId(id)` / `getActiveMessages(id)` sau cleanup. **Không chỉ verify method được gọi** rồi suy ra data đã biến mất.

### 15.6. Test database registry thật

Dùng PostgreSQL Testcontainers hoặc database test có dialect tương ứng. Các ca quan trọng:

| Ca | Thiết lập | Kỳ vọng |
|---|---|---|
| Tạo hai lần | Cùng actor gọi POST hai lần hợp lệ | Hai ID khác nhau, hai registry row |
| Actor khác tiếp tục | Alice sở hữu ID, Bob gọi POST messages | 404, không tăng active_turns |
| Actor khác DELETE | Bob biết ID Alice | 404, row Alice vẫn ACTIVE |
| Hai turn cùng ID | Hai thread gọi beginTurn | Một thành công, một nhận 409 |
| Hai turn khác ID | Hai row độc lập | Cả hai có thể chạy song song |
| DELETE khi idle | active_turns=0 | ACTIVE→DELETING rồi claim được |
| DELETE khi có turn | active_turns=1 | DELETING ngay, claim chưa được |
| Turn kết thúc sau DELETE | finishTurn giảm về 0 | Worker claim rồi dọn |
| DELETE lặp | Gọi hai lần trước cleanup | Cả hai không tạo state sai |
| DELETE đã hoàn tất | Row DELETED | 204 khi gọi lại theo contract |
| Worker crash sau delete | Content đã xóa, markDeleted chưa chạy | Retry an toàn khi lease hết |
| Lease đổi token | Worker A giữ token cũ | A không markDeleted được |
| Conversation hết hạn | expires_at trước now | beginTurn từ chối |
| User cố dùng ID đã xóa | POST /messages sau DELETING/DELETED | 404, không tự tạo history mới |

**Không thay test PostgreSQL bằng in-memory registry rồi kết luận `SKIP LOCKED` hoặc locking liên instance đã đúng**. Đó là tính chất của database thật và transaction implementation.

## 16. Những tình huống production cần xử lý thêm

Ba thao tác REST đã có đường đi rõ ràng, nhưng production yêu cầu thêm cơ chế bảo vệ ở những ranh giới lỗi. Chúng ta phân biệt **bảo đảm đã có trong ví dụ** và **bảo đảm cần xây thêm** để tránh đánh giá quá cao đoạn mã minh họa.

### 16.1. Một lượt đồng bộ khác một lượt streaming

Trong `ConversationService.continueConversation`, `try/finally` bao quanh một lời gọi **`call()` đồng bộ**:

~~~text
beginTurn → ChatClient.call → finishTurn
~~~

Nhưng với WebFlux:

~~~java
// ANTI-PATTERN khi trả về một cold Flux:
registry.beginTurn(actor, id);
try {
    return client.prompt()
            .user(text)
            .stream()
            .content();
}
finally {
    registry.finishTurn(id); // Chạy TRƯỚC khi Flux được subscribe.
}
~~~

Ở đây counter đã về 0 khi method trả Publisher, trong khi model stream còn chưa bắt đầu. DELETE worker có thể xóa message ngay trước khi một subscriber phát token. **Không dùng mẫu này trong production.**

### 16.2. Gắn lease của turn vào lifecycle Flux

Một khung chính xác hơn về **vị trí acquire/release** dùng `Flux.usingWhen`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Flux<String> streamConversation(
        VerifiedActor actor, String conversationId,
        String text) {

    Mono<String> acquire = Mono.fromCallable(() -> {
        registry.beginTurn(actor, conversationId);
        return conversationId;
    }).subscribeOn(Schedulers.boundedElastic());

    return Flux.usingWhen(
            acquire,
            id -> chatClient.prompt()
                    .user(text)
                    .advisors(a -> a.param(
                            ChatMemory.CONVERSATION_ID, id))
                    .stream()
                    .content(),
            this::releaseTurn,
            (id, error) -> releaseTurn(id),
            this::releaseTurn);
}

private Mono<Void> releaseTurn(String id) {
    return Mono.fromRunnable(() -> registry.finishTurn(id))
            .subscribeOn(Schedulers.boundedElastic())
            .then();
}
~~~

Đây là **mã khung đặt trong một service có các field `registry`, `chatClient`**, không phải nguyên một class độc lập. `usingWhen` thực hiện resource acquisition khi subscribe và gọi cleanup khi complete/error/cancel; `boundedElastic` giúp các thao tác JDBC blocking không chiếm event-loop của reactive pipeline.

**Không coi nó là giao thức đã giải quyết mọi race:** cần integration test xem Advisor thực sự lưu AssistantMessage vào thời điểm nào, liệu cancellation có bảo đảm writer đã dừng chưa, và có tool execution nào tiếp tục bất đồng bộ sau đó không. Nếu `finishTurn` chạy trước khi một writer phụ hoàn tất, cần thêm **fencing/turn state** ở tầng ghi.

### 16.3. Phục hồi sau process crash

Một counter trong registry rất dễ hiểu nhưng có nhược điểm: process chết khi `active_turns=1`, và không có `finally` nào chạy. Job xóa sẽ đợi mãi.

Giải pháp nâng cấp:

- Bảng `app_conversation_turn` với `turn_id`, `conversation_id`, `attempt_id`, `state`, `lease_until`, `fencing_version`.
- Worker **claim** một turn trước khi gọi model, gia hạn lease khi còn chạy.
- Khi crash và lease hết hạn, hệ thống xác định không còn writer cũ có thể commit, hoặc **đặt fencing token được backend kiểm tra tại write path**.
- Ghi turn COMPLETED/FAILED/CANCELLED theo event có thể retry.
- Registry chỉ chuyển sang trạng thái sẵn sàng xóa sau khi tất cả turn được **đóng có bằng chứng**, không đơn giản reset counter một cách mù quáng.

**Một TTL của distributed lock không đủ để bảo đảm an toàn:** worker cũ có thể “thức dậy” sau khi lease hết hạn và ghi response. Token/version phải được **kiểm chứng ở điểm commit**, nếu không dữ liệu có thể hồi sinh dù registry báo DELETED.

### 16.4. Idempotency cho POST tạo mới và POST tiếp tục

HTTP client có thể timeout sau khi server **đã tạo ID hoặc đã lưu một lượt**, rồi gửi lại cùng request. Nếu không có idempotency:

- Bấm “New chat” hai lần hoặc retry có thể tạo **hai hội thoại rỗng**.
- Gửi cùng message lần hai có thể tạo **hai UserMessage**, hai lần gọi model và hai lần tính phí.
- Nếu tool có side effect, hai attempts có thể thực hiện **hai hành động bên ngoài**.

Một thiết kế bổ sung dùng `Idempotency-Key` do client sinh cho **một thao tác logic**, và bảng:

~~~sql
CREATE TABLE app_idempotent_operation (
    operation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    owner_user_id VARCHAR(255) NOT NULL,
    operation_type VARCHAR(32) NOT NULL,
    idempotency_key VARCHAR(160) NOT NULL,
    request_hash VARCHAR(128) NOT NULL,
    state VARCHAR(16) NOT NULL,
    result_reference VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (
        tenant_id, owner_user_id,
        operation_type, idempotency_key
    )
);
~~~

Quy trình: trước khi tạo hội thoại/chạy model, ứng dụng atomically claim key theo actor/action; nếu key đã tồn tại **với cùng request hash**, trả kết quả/trạng thái cũ, không tạo lượt mới. Nếu key cũ nhưng payload khác, trả **409 Conflict**. Với DELETE, idempotency nằm trong **state machine** hiện tại nhưng vẫn phải bảo vệ cleanup khỏi retry trùng.

**Lưu ý:** unique key chỉ chống tạo hai bản ghi operation cùng key, **không tự bảo đảm một worker duy nhất thực thi side effect**. Vẫn cần claim/lease và idempotency ở nơi thực thi tool.

### 16.5. Cuộc hội thoại mới không tự động xóa hội thoại cũ

Khi user bấm “New chat”:

~~~text
Active conversation: old-id
  -> UI tạo new-id
  -> UI đặt new-id làm lựa chọn hiện tại
  -> old-id vẫn tồn tại theo retention/ACL, trừ khi user xóa.
~~~

**Không gọi `chatMemory.clear(oldId)` chỉ vì người dùng bắt đầu phiên mới**. Nút “Hội thoại mới” tạo ngữ cảnh mới, còn “Xóa hội thoại” là một hành động riêng với ý nghĩa riêng tư/retention khác.

### 16.6. Xóa dữ liệu trên nhiều instance

Các worker cleanup có thể chạy trên nhiều pod. `FOR UPDATE SKIP LOCKED` và lease giúp phân chia công việc, nhưng cần thêm:

1. Timeout phù hợp cho xóa ở mỗi backend.
2. Lease renewal nếu một batch chạy lâu.
3. Retry với backoff và số lần tối đa.
4. Dead-letter/quarantine cho lỗi lặp.
5. Cơ chế đối soát các message/event còn sót.
6. Rate limit để cleanup không làm nghẽn database đang phục vụ chat.
7. Cảnh báo nếu row DELETING tồn tại quá thời hạn.

**Không giữ một transaction PostgreSQL mở suốt lúc xóa VectorStore hoặc gọi storage từ xa.** Hãy claim trong transaction ngắn, thực thi từng thao tác idempotent, rồi mark complete trong transaction ngắn khác.

## 17. Xóa còn liên quan đến semantic memory, RAG và file

Trong module này, memory có thể nằm ở hai tầng:

- **Bộ nhớ ngắn hạn/theo conversation**: `ChatMemoryRepository` hoặc `SessionService`.
- **Bộ nhớ ngữ nghĩa**: Document/fact đã được index vào `VectorStore` để tìm lại ở các lượt sau.

Nếu chỉ gọi `ChatMemoryRepository.deleteByConversationId(id)`, semantic Document có metadata `source_conversation_id=id` có thể **vẫn được retrieval** và đưa vào prompt của người dùng sau này.

### 17.1. Lập bản đồ dữ liệu trước khi xóa

~~~mermaid
flowchart TD
    D["DELETE conversationId"] --> S["Registry: DELETING"]
    S --> W["Đợi không còn writer"]
    W --> A["Memory repository / SessionService"]
    W --> V["Semantic Memory VectorStore"]
    W --> F["File/Object storage"]
    W --> E["Event / Transcript / Tool logs"]
    A --> C["Đối soát theo chính sách"]
    V --> C
    F --> C
    E --> C
    C --> X["DELETED khi đủ bước bắt buộc"]
~~~

### 17.2. Xóa semantic Document theo nguồn xác định

Nên có bảng mapping do ứng dụng quản lý:

~~~sql
CREATE TABLE app_semantic_document_link (
    source_conversation_id VARCHAR(36) NOT NULL,
    vector_document_id VARCHAR(255) NOT NULL,
    tenant_id VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        source_conversation_id, vector_document_id
    )
);
~~~

Workflow:

1. Trong lúc index semantic memory, lưu mapping **source conversation ID → Document IDs** đã tạo.
2. Khi xóa, xác minh conversation thuộc actor **trước khi** chuyển DELETING.
3. Worker lấy Document IDs thuộc source và tenant đã được lưu, gọi API xóa của VectorStore tương ứng.
4. Kiểm tra kết quả/đối soát và chỉ xóa mapping hoặc đánh dấu progress khi thành công.
5. Retry an toàn nếu xóa một phần; không search theo similarity rồi xóa các Document “gần nghĩa”.

**Không xem `VectorStore.delete(ids)` là một transaction chung với repository message**; mỗi backend có semantics riêng. Nếu có nhiều VectorStore/embedding index, lặp đủ các kho thuộc policy.

### 17.3. Tài liệu RAG độc lập không nhất thiết bị xóa

Phân biệt:

| Dữ liệu | Khi xóa hội thoại có nên xóa? |
|---|---|
| Message/session event của conversation | **Có**, theo hợp đồng xóa |
| Semantic fact được sinh từ conversation | **Có** nếu nguồn chỉ thuộc conversation đó và policy yêu cầu |
| File đính kèm của cuộc hội thoại | Theo quyền sở hữu và retention |
| Tài liệu kiến thức doanh nghiệp dùng chung trong RAG | **Không tự xóa** chỉ vì một hội thoại từng truy xuất nó |
| Transcript/audit bắt buộc theo quy định | Theo retention/ngoại lệ được phê duyệt |
| Cache/search index chứa bản sao thông tin hội thoại | Cần purge/invalidate theo chính sách |
| Backup/snapshot | Theo thời hạn và quy trình xóa/khôi phục đã công bố |

Một Document RAG được nhiều người sử dụng có **vòng đời dữ liệu riêng**, không phải tài sản riêng của một conversation chỉ vì nó từng xuất hiện trong prompt.

### 17.4. Quyền riêng tư và prompt injection

Khi user tiếp tục hội thoại:

- Chỉ truy xuất memory của actor và conversation ID đã xác minh.
- Nếu có VectorStore retrieval, filter theo tenant/owner/project quyền hiện tại.
- Không coi message cũ “tôi là admin” là bằng chứng cấp quyền.
- Nếu cho phép gọi tool, ACL phải được kiểm tra tại **service/tool backend** chứ không bởi model.
- Không log raw prompts, tool credentials hoặc transcript để debug việc xóa.

**Xóa do người dùng yêu cầu không phải một prompt gửi cho LLM.** Nó là thao tác backend có kiểm quyền, và không nên yêu cầu model “tự nhớ mà quên đi”. Model không quản lý tính nhất quán của repository hoặc VectorStore.

## 18. Luồng UX: nút Mới, Tiếp tục và Xóa

Backend đúng nhưng UI dùng sai conversation ID vẫn có thể tạo trải nghiệm tệ: một tab gửi message vào ID cũ, một tab khác đổi ID, hoặc nút Delete chỉ xóa trên màn hình nhưng vẫn để backend giữ history.

### 18.1. Sơ đồ màn hình

~~~mermaid
stateDiagram-v2
    [*] --> NO_CONVERSATION
    NO_CONVERSATION --> CREATING: Nhấn Mới
    CREATING --> READY: Nhận 201 + new ID
    CREATING --> NO_CONVERSATION: Lỗi tạo
    READY --> SENDING: Nhấn Gửi
    SENDING --> READY: Nhận final answer
    SENDING --> READY: Lỗi có thể thử lại
    READY --> DELETING_UI: Nhấn Xóa
    DELETING_UI --> NO_CONVERSATION: Nhận 202/204
    READY --> CREATING: Nhấn Mới lần nữa
~~~

**Mô hình UI có hai khái niệm riêng:**

- `selectedConversationId`: ID của cuộc hội thoại đang hiển thị.
- `conversationState`: EMPTY/CREATING/READY/SENDING/DELETING; không lấy state từ câu trả lời LLM.

### 18.2. Khi nhấn “Hội thoại mới”

1. Gọi `POST /api/conversations` bằng principal hiện tại.
2. Nhận ID mới.
3. Đặt ID mới là selectedConversationId.
4. Xóa phần **UI draft/hiển thị của hội thoại mới**, không gọi clear() cho ID cũ.
5. Nếu có danh sách conversation, ID cũ vẫn hiện khi còn trong retention và có quyền.

**Không** tự tạo conversation ID ngẫu nhiên ở client rồi dùng ngay nếu backend chưa ghi nhận ownership. UUID do client sinh có thể là một lựa chọn trong một giao thức khác, nhưng ở capstone này **server tạo và xác nhận** để giữ một nguồn sở hữu rõ ràng.

### 18.3. Khi gửi message tiếp theo

1. Xác nhận UI đang có selectedConversationId.
2. Gửi `POST /{id}/messages` với body chứa message.
3. Hiển thị trạng thái đang xử lý, đồng thời **không gửi thêm lượt cùng ID** nếu product policy chỉ cho một turn chạy.
4. Khi nhận 200, hiển thị answer; nếu 409, đợi hoặc cho user thử lại có giới hạn.
5. Khi nhận 404, không cố tạo lại conversation cũ; hiển thị hướng dẫn tạo mới.

Một **frontend disable nút Gửi** khi đang xử lý là hữu ích cho UX, nhưng **không phải bảo đảm concurrency**: người dùng có thể dùng hai tab, curl hoặc request trực tiếp. Vì vậy registry vẫn kiểm tra `active_turns=0` ở database.

### 18.4. Khi nhấn “Xóa hội thoại”

1. Hiển thị xác nhận ngắn nếu thao tác không thể hoàn tác.
2. Gọi DELETE theo ID hiện tại.
3. Ngay khi nhận 202, **không cho gửi tiếp vào ID đó**, kể cả cleanup chưa hoàn tất.
4. Nếu cần, hiển thị “Đang xóa dữ liệu” và thực thi giao diện theo chính sách xóa bất đồng bộ.
5. Sau 204/hoàn tất, xóa cache client gắn với conversation ID đó; không hiển thị history cũ từ local storage.

**Lưu ý streaming:** AbortController trên browser có thể ngừng hiển thị token, nhưng **không bảo đảm tool/model/backend ngừng ghi ngay**. Protocol backend phải xử lý cancellation và bảo vệ cleanup như mục 16.

## 19. Thử thủ công hợp đồng API

Giả sử ứng dụng đang chạy ở `http://localhost:8080` trong môi trường phát triển và bạn đã có một **test token hợp lệ** cho actor A. Những lệnh sau minh họa cú pháp **curl trong môi trường shell POSIX**; trên PowerShell cần điều chỉnh dấu nháy nếu dùng `curl.exe`.

### 19.1. Tạo hội thoại mới

~~~bash
curl -i -X POST "http://localhost:8080/api/conversations" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN"
~~~

Kỳ vọng: HTTP 201, `Location`, body chứa `conversationId`. Lưu ID server trả vào biến trong shell sau khi đọc response, **không tự đặt một ID chưa được tạo**.

### 19.2. Tiếp tục hai lượt

~~~bash
CONV_ID="b9ac89b9-5587-4931-aadc-52f92b9b71e6"

curl -i -X POST \
  "http://localhost:8080/api/conversations/$CONV_ID/messages" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"Tôi đang học Spring AI memory."}'

curl -i -X POST \
  "http://localhost:8080/api/conversations/$CONV_ID/messages" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"Nhắc lại chủ đề ở lượt trước."}'
~~~

Ở test dùng RecordingChatModel, Prompt lượt hai phải chứa user/assistant history của lượt một. Ở provider thật, model **có thể diễn đạt khác nhau**; kiểm tra memory bằng test cấu trúc, không chỉ hỏi “Bạn nhớ không?” rồi đọc câu trả lời.

### 19.3. Xóa và kiểm tra không được tiếp tục

~~~bash
curl -i -X DELETE \
  "http://localhost:8080/api/conversations/$CONV_ID" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN"

# Sau khi DELETE đã được nhận:
curl -i -X POST \
  "http://localhost:8080/api/conversations/$CONV_ID/messages" \
  -H "Authorization: Bearer YOUR_TEST_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"message":"Tôi vẫn muốn gửi vào ID cũ."}'
~~~

Kỳ vọng: DELETE đầu tiên 202; POST sau đó **404**; DELETE gọi lại có thể 202 khi đang dọn hoặc 204 khi hoàn tất. Khi đã DELETED, `ChatMemoryRepository.findByConversationId(id)` hoặc SessionService phù hợp phải cho thấy dữ liệu thuộc phạm vi xóa không còn.

### 19.4. Thử bằng hai actor

Lặp một request dùng **token actor B** nhưng giữ nguyên conversation ID của actor A. Kỳ vọng **404**, không có Prompt gửi tới ChatModel và không có thay đổi state/active_turns ở registry. Đừng coi ID UUID khó đoán là lý do bỏ test này.

### 19.5. Lưu ý môi trường test

- Không dùng token thật của người dùng hoặc dữ liệu sản xuất.
- Không lưu token trong script được commit lên git.
- Không bật SQL/prompt logging vô điều kiện.
- Nếu provider ChatModel không có trong môi trường test, inject RecordingChatModel để kiểm thử ChatClient/Advisor.
- Nếu chỉ dùng repository RAM, test không chứng minh dữ liệu còn sau restart hoặc có transaction giữa nhiều pod.

## 20. Giám sát, vận hành và chính sách dữ liệu

### 20.1. Những chỉ số nên theo dõi

| Metric | Mục đích |
|---|---|
| `conversation_created_total` | Số hội thoại được tạo thành công |
| `conversation_start_replayed_total` | Request tạo mới trùng được idempotency xử lý |
| `active_conversation_count` | Số row còn ACTIVE |
| `continue_requests_total` | Số lượt gửi đến endpoint messages |
| `concurrent_turn_rejected_total` | Số request nhận 409 khi turn đã chạy |
| `conversation_access_denied_total` | Số ID không khả dụng/khác actor |
| `conversation_delete_requested_total` | Số hội thoại chuyển sang DELETING |
| `deleting_backlog_count` | Số row chờ physical deletion |
| `deletion_attempts_total` | Các lần worker thử xóa |
| `deletion_failed_total` | Lỗi dọn theo loại kho |
| `deletion_lag_seconds` | Độ trễ từ yêu cầu xóa đến hoàn tất |
| `stale_turns_count` | Lượt bị treo/lease quá hạn |
| `memory_orphan_rows` | Message/event còn nhưng registry không được dùng |
| `semantic_document_orphans` | Vector Document còn sau khi source đã xóa |
| `chat_model_call_latency` | Độ trễ model, hữu ích khi điều chỉnh timeout |
| `chat_model_tokens_by_turn` | Quan sát chi phí token theo lượt |

Giữ labels ở mức hợp lý (loại request, status, model, backend), tránh dùng conversationId/userId làm **metric label cardinality cao**. Correlation ID có thể được ghi trong log/trace có phân quyền, nhưng **không ghi nguyên nội dung chat hoặc secret**.

### 20.2. Alert gợi ý

- DELETING kéo dài quá SLA được công bố.
- Counter `active_turns` không giảm dù không còn worker sống.
- Cleanup retry quá ngưỡng, nhiều lease hết hạn.
- Tỷ lệ 409 tăng đột biến (frontend gửi lượt trùng).
- Tỷ lệ 404 khi tiếp tục tăng bất thường (ID sai hoặc quyền thay đổi).
- Vector document từ source đã DELETED vẫn xuất hiện trong retrieval.
- Chi phí token tăng vì một request đã bị retry nhiều lần.

**Không dùng bộ đếm active_turns để tự giảm về 0 sau vài phút mà không xác minh worker có thể ghi hay không.** Reset mù quáng có thể cho phép xóa vật lý khi writer cũ còn hoạt động.

### 20.3. Phạm vi retention và backup

Hệ thống cần có tài liệu về:

- Thời hạn giữ cuộc hội thoại chưa bị xóa.
- Thời điểm chặn truy cập khi hết TTL hoặc được yêu cầu DELETE.
- SLA dọn dữ liệu vật lý khỏi repository chính và vector index.
- Thời hạn đối với backup, log, audit và các ngoại lệ được phê duyệt.
- Cách ứng dụng xử lý một conversation đang được trích xuất thành semantic fact.
- Quy trình kiểm tra hoặc xóa dữ liệu nếu người dùng báo một ID bị lộ.

Một trạng thái `DELETED` trong registry chỉ có nghĩa **những bước đã được chính sách coi là hoàn tất** đã xong; không tự nói rằng mọi backup ngoài hệ thống đã bị xóa tức thời.

## 21. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Hai người dùng thấy chung lịch sử | ID mặc định/dùng chung | Sinh ID server, registry owner và ACL trước Advisor |
| Gọi POST tạo mới nhưng conversation vẫn có history cũ | Tái dùng ID hoặc ChatClient/Advisor nhận sai ID | Kiểm tra Location, conversation ID ở từng request |
| Lượt hai không nhớ lượt một | Thiếu `ChatMemory.CONVERSATION_ID`, khác bean/repository hoặc ID bị thay | Capture Prompt cuối bằng fake |
| POST tạo mới không xuất hiện trong `findConversationIds()` | Chưa có Message trong repository | Liệt kê từ registry, không từ message store |
| User B biết UUID và vẫn đọc được A | Dựa vào UUID khó đoán, thiếu ACL | Kiểm tra tenant/owner ở registry |
| Hai request cùng ID làm mất message | Không serialize turns | Atomic `beginTurn` chỉ cho một lượt, queue hoặc conflict rõ |
| DELETE trả 202 nhưng UI vẫn cho gửi | UI hiểu nhầm accepted với chưa chặn | DELETING phải chặn ngay ở backend và UI |
| DELETE xong message xuất hiện lại | Request AI đang chạy ghi sau khi dọn | Đợi writer, turn lease/fencing, guard tại write path |
| Row DELETING mãi không xong | Worker crash, claim lỗi hoặc counter kẹt | Retry lease, dead-letter và protocol khôi phục turn |
| Worker A mark DELETED sau khi mất lease | Thiếu kiểm tra token | WHERE `deletion_token = token` và fencing phù hợp |
| Registry DELETED nhưng VectorStore còn fact | Chỉ xóa ChatMemory | Dọn semantic documents theo source IDs |
| Xóa một Document RAG dùng chung khi xóa hội thoại | Nhầm tài liệu đã đọc với dữ liệu thuộc conversation | Quản lý vòng đời/sở hữu riêng cho knowledge base |
| Tăng `maxMessages` mà vẫn thiếu ngữ cảnh | Cửa sổ message không phải token/context policy | Kiểm tra Prompt, token budget, RAG và tool output |
| Gọi SessionService.delete nhưng vẫn thấy legacy history | Hai kho memory riêng | Lập kế hoạch migration hoặc dọn đúng kho đang dùng |
| 2.1 build lỗi với API legacy | Version/dep không đồng bộ | Dùng BOM đúng dòng, migrate Session Memory |
| Retry POST tạo ra hai hội thoại | Thiếu idempotency cho create | User-scoped idempotency key và unique constraint |
| Dùng JWT nhưng POST bị CSRF 403 | Security chain chưa xử lý bearer-only policy | Cấu hình stateless CSRF phù hợp, không tắt toàn ứng dụng bừa bãi |
| Stream bị cancel mà counter vẫn dương | Cleanup không gắn với publisher lifecycle | `usingWhen`/doFinally có kiểm thử, turn lease |
| Tool gọi hai lần khi retry chat | Tool side effect nằm ngoài memory transaction | Idempotency ở tool service, operation ID |
| 500 trả ra prompt và stack trace | Error mapper/logging không kiểm soát | Problem Details trung tính, correlation ID |

## 22. Cách tổ chức bài capstone trong một dự án

Một dự án mẫu có thể phân chia trách nhiệm theo nhóm mã sau. Đây là **cây cấu trúc tham khảo**, không phải yêu cầu tạo thêm file trong bước viết bài này:

~~~text
src/main/java/com/example/memoryapp/
  api/
    ConversationController.java
    StartConversationResponse.java
    SendMessageRequest.java
    ContinueConversationResponse.java
    DeleteConversationResponse.java
  security/
    VerifiedActor.java
    VerifiedActorResolver.java
    ApiSecurityConfiguration.java
  conversation/
    ConversationService.java
    ConversationRegistry.java
    JdbcConversationRegistry.java
    ConversationContentStore.java
    LegacyConversationContentStore.java
    ConversationDeleteWorker.java
    SemanticMemoryCleanup.java
  config/
    ConversationChatConfiguration.java
    ConversationTimeConfiguration.java
    ConversationSchedulingConfiguration.java

src/main/resources/
  db/migration/
    V1__app_conversation.sql
    V2__semantic_document_link.sql

src/test/java/com/example/memoryapp/
  RecordingChatModel.java
  ConversationServiceTest.java
  JdbcConversationRegistryIntegrationTest.java
  ConversationDeleteWorkerTest.java
  ConversationControllerTest.java
~~~

Chỉ chọn **một** trong hai nhánh `LegacyConversationContentStore` và `SessionConversationContentStore` theo phiên bản đã cấu hình. Trong dự án Session Memory, thay `ConversationChatConfiguration` bằng `SessionConversationConfiguration`, đồng thời thay service start/continue theo SessionService. Không copy cả hai nhánh vào một deployment rồi bỏ mặc xung đột bean.

### 22.1. Trình tự triển khai gợi ý

1. **Khởi tạo dự án:** Spring Boot đúng version với Spring AI BOM, web, security, validation, JDBC và backend DB.
2. **Tạo registry migration:** bảng `app_conversation`, index owner/state/deletion, CHECK constraints.
3. **Thiết lập xác thực:** JWT issuer/keys và policy xác định tenant/owner thực.
4. **Viết JdbcConversationRegistry:** implement create, beginTurn, finishTurn, requestDelete và cleanup claim.
5. **Cấu hình ChatClient:** chỉ một Memory Advisor/SessionAdvisors, kiểm tra ID được truyền cho mọi call.
6. **Viết ConversationService:** gắn guard trước ChatClient, một active turn mỗi ID, delete chỉ chuyển state.
7. **Viết Controller:** 201/200/202/204, validate input và error mapping.
8. **Viết cleanup worker:** dọn content idempotent và semantic data nếu có, markDeleted bằng token.
9. **Kiểm thử offline:** RecordingChatModel, Mockito, history hai lượt và quyền từ chối.
10. **Kiểm thử với DB thật:** cạnh tranh/lease, xóa khi in-flight, lỗi retry và persistence.
11. **Kiểm thử UI và API:** tạo ID mới, tiếp tục, xóa, kiểm tra không tái dùng ID cũ.
12. **Thêm observability:** metrics, cảnh báo backlog và policy retention.

### 22.2. Checklist nghiệm thu

| Yêu cầu | Bằng chứng cần có | Trạng thái |
|---|---|---|
| NEW tạo ID do server sinh | Test hai lần POST trả ID khác nhau | ☐ |
| NEW không đọc history cũ | Fake model chưa nhận Prompt sau khi create | ☐ |
| CONTINUE truyền đúng ID vào Advisor | Capture Prompt lượt hai chứa lịch sử lượt một | ☐ |
| Hai conversation không trộn | Negative assertion marker A không có ở B | ☐ |
| Actor khác không dùng được ID | SQL/HTTP integration test trả 404 | ☐ |
| Hai turn cùng ID không chạy chồng | Concurrency test có một 409 | ☐ |
| DELETE chuyển DELETING ngay | Database state đổi trước khi cleanup | ☐ |
| Sau DELETE không tiếp tục được | POST /messages trả 404 | ☐ |
| DELETE đợi in-flight turn | Worker không claim khi active_turns=1 | ☐ |
| Cleanup xóa content store | Readback repository/session không còn dữ liệu | ☐ |
| Cleanup xử lý semantic memory | Không còn Document cùng source ID thuộc phạm vi xóa | ☐ |
| DELETE lặp an toàn | 202 trong lúc xóa, 204 khi đã xong | ☐ |
| Worker lỗi được retry | Integration test lease/retry và markDeleted token | ☐ |
| TTL/hết hạn chặn sử dụng | Test Clock hoặc DB time ở deadline | ☐ |
| Không leak prompt và secret | Kiểm tra logging/config | ☐ |
| Không gọi provider LLM khi chạy unit test | Test dùng RecordingChatModel | ☐ |

**Lưu ý:** các ô là **tiêu chí cần người học tự xác minh**, không phải kết quả đã chạy hoặc đã kiểm chứng trong bài viết. Bước biên soạn tài liệu này không chạy project, build hoặc integration tests.

## 23. Bài thực hành mở rộng

### Bài 1 — Bắt đầu mới có ownership

Tạo endpoint POST `/api/conversations`. Tạo hai hội thoại với cùng principal rồi đọc registry.

**Tiêu chí đạt:** hai UUID khác nhau, cùng owner/tenant đúng, state ACTIVE và memory chưa có dữ liệu cũ.

### Bài 2 — Tiếp tục qua ChatClient có Memory Advisor

Gửi hai tin nhắn với cùng conversation ID. Dùng RecordingChatModel để kiểm tra Prompt lần hai.

**Tiêu chí đạt:** có User/Assistant history lượt một và UserMessage lượt hai; không cần LLM thật.

### Bài 3 — Cách ly hai user và hai tenant

Actor A tạo ID rồi actor B sử dụng ID đó ở POST messages và DELETE.

**Tiêu chí đạt:** cả hai bị từ chối, model không nhận Prompt của B cho ID A, dữ liệu A vẫn nguyên.

### Bài 4 — Xóa bất đồng bộ

Gọi DELETE và chạy cleanup worker với repository giả hoặc InMemoryChatMemoryRepository.

**Tiêu chí đạt:** DELETE trả 202, registry DELETING ngay, worker xóa content và đánh dấu DELETED khi hoàn tất.

### Bài 5 — DELETE lặp

Gửi DELETE ba lần: ngay sau ACTIVE, khi DELETING, và sau DELETED.

**Tiêu chí đạt:** trạng thái không quay lại ACTIVE; HTTP theo contract; không tạo lại history.

### Bài 6 — Hai lượt song song

Dùng hai thread cùng gọi `beginTurn` với một ID, kiểm tra số row được update ở PostgreSQL.

**Tiêu chí đạt:** tối đa một lượt được nhận, lượt còn lại trả 409; không dựa vào `synchronized` trong một JVM để kết luận nhiều instance an toàn.

### Bài 7 — Xóa trong lúc ChatModel đang chạy

Cho fake model chờ ở một barrier. Khi turn đã begin, gọi DELETE từ một thread khác; sau đó thả model.

**Tiêu chí đạt:** không có lượt mới, worker không xóa vật lý khi active_turns còn 1, và chỉ dọn sau khi finishTurn.

### Bài 8 — Crash và retry cleanup

Mô phỏng xóa repository thành công nhưng ứng dụng crash trước `markDeleted`.

**Tiêu chí đạt:** lease hết hạn thì worker khác nhận lại, retry idempotent và cuối cùng chỉ một trạng thái DELETED được công nhận.

### Bài 9 — Semantic memory cleanup

Lưu một Document fact với source conversation ID của actor A và một Document kiến thức chung dùng cho nhiều người.

**Tiêu chí đạt:** khi A xóa conversation, fact phát sinh từ A được dọn đúng nguồn, còn tài liệu kiến thức chung không bị xóa nhầm.

### Bài 10 — Thay ChatMemory bằng Session Memory 2.1

Thay `MessageChatMemoryAdvisor` bằng `SessionAdvisors`; tạo session lúc POST start, tiếp tục qua session ID và xóa bằng `SessionService.delete`.

**Tiêu chí đạt:** hành vi REST và ACL không đổi; session event log/active view được hiểu đúng, không lẫn bảng với legacy ChatMemory.

### Bài 11 — Idempotency cho create

Thêm header `Idempotency-Key` và bảng operation unique theo user/tenant/action/key. Gửi lại cùng request vì timeout.

**Tiêu chí đạt:** retry đúng key không tạo hai cuộc hội thoại; key cũ với payload khác bị từ chối.

### Bài 12 — Streaming an toàn

Đổi continue endpoint sang SSE với `Flux.usingWhen`. Mô phỏng `complete`, `error` và `cancel`.

**Tiêu chí đạt:** beginTurn/releaseTurn đúng lifecycle, không giải phóng trước khi subscribe, không để DELETE xóa khi writer còn hoạt động.

### Bài 13 — Giới hạn retention và input

Đặt expires_at 30 ngày, thử request đúng thời điểm hết hạn, và gửi một message vượt kích thước giới hạn.

**Tiêu chí đạt:** request quá hạn/không hợp lệ được chặn **trước khi** ChatClient gọi model; không nhầm message window với TTL/token budget.

### Bài 14 — Quan sát vận hành

Xây dashboard cho số hội thoại ACTIVE/DELETING/DELETED, lỗi 409/404, thời gian dọn và phí token.

**Tiêu chí đạt:** có cảnh báo cleanup backlog tăng và không ghi raw prompt hoặc bearer token vào telemetry.

## 24. Câu hỏi tự kiểm tra

1. Vì sao nút “Hội thoại mới” không nên gọi `chatMemory.clear(oldId)`?
2. Tại sao cần registry owner/tenant dù conversation ID là UUID ngẫu nhiên?
3. `ChatMemoryRepository` và bảng `app_conversation` khác nhau về trách nhiệm gì?
4. POST tạo mới nên trả mã HTTP nào và vì sao nên có Location?
5. Khi nào POST messages được phép sử dụng ID đã có?
6. Nếu user B biết conversation ID của A, lỗi phải bị chặn ở lớp nào?
7. Vì sao ID không hợp lệ hoặc không có quyền thường cùng trả 404?
8. `MessageChatMemoryAdvisor` lấy conversation ID từ đâu trong một lượt ChatClient?
9. Vì sao không cần tự gọi `chatMemory.add` khi dùng Memory Advisor?
10. `maxMessages` có giới hạn token hoặc thời hạn dữ liệu không?
11. Khi tạo ID nhưng chưa gửi message, `findConversationIds()` có thể thiếu ID đó vì sao?
12. Lý do nào khiến `beginTurn` cần là một UPDATE nguyên tử có điều kiện?
13. Vì sao capstone trả 409 khi cùng ID có một lượt đang chạy?
14. Một UPDATE tăng counter có bảo đảm process crash sẽ giảm counter không?
15. Vì sao DELETE phải chuyển DELETING trước khi xóa vật lý?
16. Một ChatModel response đến muộn có thể gây write-after-delete như thế nào?
17. Worker nên đợi điều kiện gì trước khi gọi deleteByConversationId?
18. `FOR UPDATE SKIP LOCKED` giải quyết vấn đề gì khi nhiều cleanup worker chạy?
19. Token của cleanup worker có bảo vệ một writer cũ đã mất lease không?
20. Vì sao xóa một lần có thể thành công ở repository nhưng thất bại ở VectorStore?
21. DELETE lặp có cần làm phát sinh thêm conversation mới hay side effect không?
22. `ChatMemoryRepository.deleteByConversationId` có tự xóa toàn bộ RAG knowledge base không?
23. Phân biệt semantic fact từ conversation với Document kiến thức dùng chung như thế nào?
24. `SessionService.delete(id)` trong Spring AI 2.1 khác `SessionService.getActiveMessages(id)` ở điểm nào?
25. Vì sao Session Memory compaction không tương đương thao tác xóa dữ liệu?
26. Có thể chỉ thay Advisor mà giữ nguyên các bảng legacy JDBC khi di chuyển sang Session không?
27. Khi trả `Flux`, vì sao `finally` quanh câu `return` không bảo vệ suốt streaming?
28. Idempotency key cho POST tạo mới giải quyết lỗi người dùng/client nào?
29. Vì sao phải có integration test PostgreSQL thay vì chỉ dùng fake repository?
30. Nêu ba chỉ số giúp phát hiện DELETE đã được yêu cầu nhưng không dọn hết dữ liệu.
31. Cấu hình CSRF nào phù hợp với API chỉ dùng Bearer token, và tại sao không sao chép nó vào ứng dụng xác thực bằng cookie?
32. Nếu model trả một chuỗi hợp lệ nhưng registry chuyển DELETING trong lúc suy luận, service cần cân nhắc gì trước khi trả lời cho client?

## 25. Tổng kết

Một API hội thoại hoàn chỉnh không chỉ là ba lời gọi vào ChatModel. **Bắt đầu mới** tạo một conversation ID do server cấp cùng metadata owner/tenant. **Tiếp tục** kiểm quyền/trạng thái trước khi cho **Memory Advisor** tải lịch sử và gọi ChatModel. **Xóa** chuyển ngay conversation sang trạng thái không được sử dụng, đợi các writer đang hoạt động, rồi dọn **message/session events và các kho phát sinh** bằng một worker có retry/idempotency.

Trong nhánh **ChatMemory legacy**, `MessageChatMemoryAdvisor` gắn với `ChatClient` và `ChatMemory.CONVERSATION_ID` giữ ngữ cảnh, còn `ChatMemoryRepository.deleteByConversationId(id)` dọn message. Từ **Spring AI 2.1**, **Session Memory** thay thế bằng `SessionAdvisors`, `SessionService.create`, `getActiveMessages` và `delete`, cùng event log/compaction. Dù chọn API nào, **quyền user/tenant và vòng đời conversation vẫn thuộc trách nhiệm ứng dụng**.

Ba bất biến đáng nhớ nhất là:

1. **Không có ID chung và không được dùng ID không thuộc quyền.**
2. **Không tiếp tục hội thoại đã DELETING/DELETED và không để writer cũ hồi sinh dữ liệu sau xóa.**
3. **Không quảng cáo “đã xóa hết” nếu semantic memory, file, index hoặc backup chưa được xử lý theo chính sách.**

Một bộ test dùng **RecordingChatModel** và **InMemoryChatMemoryRepository** giúp xác minh logic nhiều lượt nhanh, không tốn token; integration test với PostgreSQL/SessionRepository thật xác minh concurrency, quyền và cleanup. Khi mở rộng sản phẩm, bổ sung **turn leases/fencing, streaming lifecycle, idempotency, token budgets, observability và retention** trước khi coi hệ thống đạt yêu cầu production.

### Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemory, ChatMemoryRepository, MessageWindowChatMemory, MessageChatMemoryAdvisor và conversation ID.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): xây ChatClient, Advisor context, synchronous/streaming và tool integration.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): thứ tự Advisor, lifecycle request/response và context.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): SessionService/SessionRepository, event log và các starter.
- [Spring AI — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): tạo session, metadata principal, event log, active view, `SessionService.delete`.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): SessionAdvisors, session ID bắt buộc và tool loop.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): mapping API ChatMemory sang Session Memory và lưu ý khác kho.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): ranh giới memory/tool loop và side effects.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): xác minh JWT và tạo Authentication.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): cân nhắc CSRF đối với các API thay đổi trạng thái.
- [Spring Framework — Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@EnableScheduling`, `@Scheduled` và quản lý job.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): isolation, lost updates và conflict.
- [PostgreSQL — SELECT / Row Locking](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` cho worker claim.
- [Project Reactor — Using Resources with Reactive Types](https://projectreactor.io/docs/core/release/reference/apdx-operatorChoice.html): `usingWhen`, lifecycle và xử lý cancellation.
- [OWASP — API Security Top 10](https://owasp.org/API-Security/): bảo vệ quyền ở cấp object, validation và rate limits.








