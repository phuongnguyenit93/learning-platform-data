# Mất lịch sử sau khi khởi động lại hoặc chuyển bản sao ứng dụng

> **Chương:** Chẩn đoán lỗi  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — học quản lý ngữ cảnh hội thoại Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và Advisor tích hợp `ChatClient`; lưu/truy xuất message, giới hạn cửa sổ, dùng Vector Store cho bộ nhớ ngữ nghĩa, bảo vệ riêng tư, kiểm soát chi phí và tính nhất quán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mất dữ liệu lưu trữ thực sự** với **đọc sai hội thoại** hoặc **lịch sử đã bị cắt khỏi active window**.
2. Giải thích vì sao `InMemoryChatMemoryRepository` hoạt động trong một tiến trình JVM nhưng không bền qua restart và không chia sẻ giữa nhiều replica.
3. Kiểm tra đúng `ChatMemoryRepository`/`SessionRepository` đang được ứng dụng sử dụng khi Spring Boot auto-configuration, custom `@Bean` và nhiều profile cùng tồn tại.
4. Xác minh `conversationId` hoặc `sessionId` ổn định, duy nhất, được cấp phía server và được **kiểm tra quyền** trước khi truyền vào Advisor.
5. Cấu hình `JdbcChatMemoryRepository` với PostgreSQL hoặc kho chung khác để dữ liệu có thể tồn tại qua restart, chuyển pod và triển khai nhiều bản sao.
6. Xác định lỗi datasource, schema, migration, transaction, TTL, startup init và thay đổi phiên bản Spring AI.
7. Hiểu `MessageWindowChatMemory.maxMessages`, giới hạn lưu tool messages và sự khác biệt giữa memory phục vụ prompt với transcript đầy đủ.
8. Phân tích migration từ Chat Memory cũ sang Session Memory 2.1+: repository JDBC mới **không đọc bảng memory cũ** nếu chưa di chuyển dữ liệu.
9. Thiết kế test khởi động lại instance, đổi replica, đọc lại repository, mất network, retry và concurrent writes bằng dữ liệu giả lập.
10. Lập runbook khôi phục/ứng phó không làm lộ nội dung hội thoại trong logs hoặc vô tình xóa kho dữ liệu còn tốt.

**Nguyên tắc quan trọng:** Câu “bot quên cuộc nói chuyện trước” là một **triệu chứng**, không tự chứng minh database đã mất dữ liệu. Phải tìm câu trả lời cho ba câu hỏi theo thứ tự: **đã ghi vào đâu?** → **lúc đọc có dùng đúng khóa/kho không?** → **dữ liệu nào được phép hiện trong cửa sổ memory?**

**Phạm vi phiên bản:** Các ví dụ chính dành cho Spring AI Chat Memory API 1.x–2.0.x. Từ Spring AI 2.1.0, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` đã deprecated, dự kiến gỡ ở 3.0; Spring AI khuyến nghị Session Memory. Ví dụ Session được nêu riêng và **không áp dụng lẫn tên starter, bảng hoặc property** với Chat Memory. Kiểm tra dependency thực tế và tài liệu của nhánh phát hành đang dùng.

---

## 2. Mô tả lỗi bằng ba tình huống dễ nhầm

### 2.1. Tình huống A — Chạy một JVM, restart là quên

~~~text
10:00 - Instance A khởi động.
10:01 - user: "Tôi dùng PostgreSQL cho ví dụ tiếp theo."
10:02 - user: "Database của tôi là gì?"
        bot: "PostgreSQL."

10:05 - Restart instance A.
10:06 - user gửi tiếp bằng ĐÚNG conversationId.
        bot: "Bạn chưa cho biết database."
~~~

Nguyên nhân khả dĩ nhất nếu chưa cấu hình repository khác: Spring AI đang dùng `InMemoryChatMemoryRepository`, dữ liệu nằm trong bản đồ Java của tiến trình vừa mất. Nhưng phải **kiểm tra bean và nơi lưu thật**, vì cũng có thể application kết nối đến một H2 memory database mới hoặc một datasource khác sau restart.

### 2.2. Tình huống B — Có hai replica, lúc nhớ lúc quên

~~~text
request #1 -> Pod A -> InMemory repository A -> ghi history.
request #2 -> Pod A -> còn nhớ.
request #3 -> Pod B -> InMemory repository B -> không thấy history A.
request #4 -> Pod A -> lại nhớ history A.
~~~

Người dùng tưởng “random” vì load balancer đổi instance. `ChatMemory` bean `@Singleton` trong mỗi pod **không** có nghĩa các pod dùng chung một heap. Sticky session có thể che lỗi một thời gian, nhưng một lần scale, rolling deployment hoặc pod chết sẽ lại làm lộ vấn đề.

### 2.3. Tình huống C — JDBC còn dữ liệu nhưng vẫn “quên”

~~~text
Request đầu: conversationId = "conv-7f9e"
  -> JDBC lưu 4 messages.

Request sau restart:
  conversationId = "conv-a318" (ứng dụng vừa sinh ID mới)
  -> JDBC lookup trả rỗng.

Database:
  conv-7f9e vẫn chứa 4 messages.
~~~

Đây là **đọc sai khóa**, không phải mất dữ liệu. Tương tự, có thể khác `tenantId`, schema, datasource URL, profile hoặc bị ACL từ chối. Không tự xóa/khởi tạo lại database khi chưa biết nguyên nhân.

### 2.4. Bảng phân loại triệu chứng

| Hiện tượng quan sát | Giả thuyết đầu tiên | Bằng chứng cần thu |
| --- | --- | --- |
| Chỉ mất sau restart | RAM repo, H2 in-memory, DB/volume thay đổi. | Repository class, JDBC URL, readback cùng ID. |
| Chỉ mất khi sang pod B | Per-process memory, backend/scope khác nhau. | Pod identity, backend endpoint, count theo một key giả. |
| Restart xong dùng ID mới | ID không bền, web session/cookie đổi. | Mapping public ID → internal key trước/sau. |
| DB còn hàng nhưng model không nhớ | Sai key, sai schema, window, Advisor chưa chạy. | Query theo đúng ID, bean wiring, số message trong prompt. |
| Một số lượt cũ mất, lượt mới còn | Window eviction/compaction/TTL. | `maxMessages`, TTL, active view, event log. |
| Assistant mất nhưng UserMessage còn | Write lỗi/cancel, policy reject, commit khác nhau. | Readback và trạng thái từng lần write. |
| Tool call không hiện lại trong Chat Memory JDBC | Repository cũ không lưu loại tool message đó. | Message type, Session event log nếu cần. |
| Mất đúng sau nâng version | Config/migration/schema/API khác. | Dependency tree đã resolve, migration history, bảng old/new. |
| Người này thấy lịch sử người khác | Key dùng chung hoặc lỗi quyền — sự cố bảo mật. | Tạm ngăn truy cập, rà soát key & ACL, không log raw. |

---

## 3. Bản đồ dữ liệu: nơi lưu và nơi được đọc

### 3.1. Chat Memory cũ có hai tầng trách nhiệm

~~~mermaid
flowchart TD
    U["User gửi câu hỏi + conversationId"] --> API["API xác thực, kiểm tra quyền"]
    API --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> G["ChatMemory.get(conversationId)"]
    G --> M["MessageWindowChatMemory"]
    M --> R{"ChatMemoryRepository bean thực tế"}
    R --> RAM["InMemoryChatMemoryRepository (heap từng JVM)"]
    R --> JDBC["JdbcChatMemoryRepository (DB)"]
    R --> OTHER["Redis/Cassandra/MongoDB/Neo4j..."]
    A --> L["ChatModel tạo phản hồi"]
    L --> W["ChatMemory.add(conversationId, messages)"]
    W --> M
~~~

- `ChatMemory` quản lý **ngữ cảnh hội thoại** mà model nhìn thấy, bao gồm cắt window theo policy.
- `ChatMemoryRepository` là kho mà `ChatMemory` thực sự dùng để lưu và đọc messages.
- `MessageChatMemoryAdvisor` gắn việc nạp/ghi memory vào `ChatClient`.
- `ChatClient` và `ChatModel` **không tự nhớ** hội thoại giữa các request.

`MessageWindowChatMemory` là một implementation bộ nhớ có cửa sổ, **không đồng nghĩa** nó chỉ lưu RAM. Nó có thể dùng repository in-memory hoặc JDBC tùy cách dựng bean. Vì vậy câu “đã dùng MessageWindowChatMemory” **không đủ** để biết history có bền không.

### 3.2. Câu hỏi cho từng tầng

| Tầng | Cần kiểm tra | Điều không được suy đoán |
| --- | --- | --- |
| HTTP/API | Có nhận đúng public conversation ID? Actor được phép? | Cookie hiện tại đồng nghĩa ID cũ vẫn tồn tại. |
| ChatClient | Có gắn Memory Advisor thực sự? | `ChatClient.builder` tự thêm memory nếu chưa cấu hình. |
| Advisor | Có truyền `ChatMemory.CONVERSATION_ID` đúng lượt? | Mọi request dùng ID giống nhau nếu frontend không gửi. |
| ChatMemory | `maxMessages` và eviction là gì? | Message không nằm trong window chắc chắn bị xóa khỏi mọi kho. |
| Repository | Loại bean gì, nguồn dữ liệu nào, cấu trúc bảng? | Có JDBC starter thì chắc chắn ứng dụng đang dùng JDBC. |
| Hạ tầng | Pod/DB/volume/Redis endpoint nào? | Hai replica cùng biến môi trường nghĩa là cùng database thực tế. |
| LLM | Prompt có lịch sử hợp lệ hay không? | Model “nhớ” nghĩa là đã persist, model “quên” nghĩa là DB trống. |

### 3.3. Đừng đồng nhất memory với transcript đầy đủ

Một sản phẩm có thể có **hai mục đích khác nhau**:

- *Conversation context*: vài lượt gần đây để câu trả lời nối tiếp hợp lý.
- *Chat transcript*: toàn bộ tin nhắn dùng cho lịch sử hiển thị, audit, xuất dữ liệu hoặc hỗ trợ.

`MessageWindowChatMemory` có thể giữ tối đa một số message và loại lượt cũ khỏi window. Nếu UI cần xem cả năm học của học viên, phải có transcript store riêng hoặc Session event log thích hợp. Dùng bảng memory-window làm kho lịch sử vĩnh viễn là một lựa chọn kiến trúc có thể gây “mất lịch sử” dù repository hoạt động đúng.

---

## 4. Nguyên nhân số một: repository in-memory

### 4.1. Mặc định dễ bị bỏ qua

Theo Spring AI reference, nếu không có repository khác được cấu hình, Spring Boot có thể auto-configure:

~~~java
ChatMemoryRepository repository =
        new InMemoryChatMemoryRepository();
~~~

Nó dùng `ConcurrentHashMap` trong **một JVM**. Các thuộc tính:

| Thuộc tính | InMemoryChatMemoryRepository |
| --- | --- |
| Độ bền qua restart | Không. |
| Chia sẻ giữa nhiều JVM/pod | Không. |
| Thích hợp | Demo, test unit, phát triển local. |
| Snapshot/backup bền vững tự động | Không. |
| Tăng số replica giải quyết lỗi | Không, thường làm lỗi lộ rõ hơn. |
| Sticky load balancing giải quyết triệt để | Không. |

Không cần tìm “thời điểm dữ liệu bị xóa” trong DB, vì với lựa chọn này **chưa từng có JDBC write**. Restart làm các object Java cũ không còn tồn tại.

### 4.2. Ví dụ cấu hình gây hiểu nhầm

~~~java
@Bean
ChatMemory chatMemory() {
    // Không truyền chatMemoryRepository từ JDBC.
    return MessageWindowChatMemory.builder()
            .maxMessages(20)
            .build();
}
~~~

Nếu builder không được cấp repository bền vững, nó sử dụng repository in-memory theo cơ chế mặc định của version tương ứng. Thêm JDBC dependency ở POM **không sửa** bean đã dựng thủ công theo cách này.

Với Boot auto-configuration, một `@Bean ChatMemoryRepository` tự định nghĩa cũng có thể khiến auto-configuration của JDBC repository không còn được dùng. Cần kiểm tra bean được chọn lúc runtime, không suy theo số dependency.

### 4.3. Cách kiểm tra mà không log tin nhắn

Kiểm tra loại bean `ChatMemoryRepository` (class), số bean, profile và datasource đã được khởi tạo. Chỉ log **tên class và mã cấu hình tĩnh đã được phép**; không log `Message.getText()`, raw `conversationId` hay `repository.findConversationIds()`.

Một phép test đơn giản: ghi `UserMessage` giả vào một key thử nghiệm và đọc lại **trên cùng instance**. Nếu test đó pass nhưng sau khi restart test fail và runtime repository là in-memory, nguyên nhân được xác nhận mà không cần đọc dữ liệu sản xuất.


---

## 5. Sai conversationId: dữ liệu còn, lookup trả rỗng

`ChatMemory.get(conversationId)` chỉ đọc **đúng khóa được truyền vào**. Nếu mỗi request tạo một ID khác, repository JDBC vẫn có dữ liệu nhưng model không nhận được history.

Các nguyên nhân hay gặp:

- Controller gọi `UUID.randomUUID()` cho **mỗi message** thay vì mỗi conversation mới.
- Frontend chỉ lưu ID trong bộ nhớ JavaScript; reload làm mất ID.
- ID phụ thuộc HTTP session/cookie nên đổi sau đăng nhập lại, restart, chuyển domain hoặc hết hạn.
- Request đầu dùng public conversation ID, request sau dùng internal key, hoặc prefix tenant thay đổi.
- Streaming endpoint và blocking endpoint tạo key theo hai quy tắc khác nhau.
- Session của user thực sự đã thay hoặc quyền bị thu hồi: ứng dụng cố ý không cấp khóa cũ.

~~~java
// SAI: tạo conversation mới cho mỗi lời gọi.
String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                UUID.randomUUID().toString()
        ))
        .call()
        .content();
~~~

Thiết kế đúng hơn:

~~~text
POST /conversations
  -> xác thực actor và tenant
  -> sinh publicConversationId + internalMemoryKey
  -> ghi mapping bền (owner, tenant, status)

POST /conversations/{publicConversationId}/messages
  -> kiểm tra WRITE permission
  -> tra internalMemoryKey
  -> truyền key vào ChatMemory.CONVERSATION_ID
~~~

`conversationId` là khóa phân vùng, **không phải chứng cứ sở hữu**. ID cố định `"default"` cho mọi người có thể rò rỉ lịch sử; ID ngẫu nhiên cũng không thay quyền.

### 5.1. Checklist đối chiếu khóa trước/sau restart

1. Public conversation ID có còn nguyên không?
2. Server sinh ID khi tạo conversation hay khi gửi mỗi message?
3. Mapping tenant/owner còn tồn tại không?
4. Internal key hai replica nhận được có bằng nhau không?
5. Repository class, schema và datasource có giống nhau không?
6. Nếu DB có hàng dưới key cũ, tại sao request dùng key mới?
7. Có code tự fallback sang “tạo conversation mới” khi SELECT lỗi hoặc bị từ chối quyền không?

Không log raw history/ID người dùng để debug. Dùng conversation **giả**, metric count hoặc audit đã phân quyền.

---

## 6. JDBC Chat Memory: cấu hình persistence bền vững

### 6.1. Starter cho API Chat Memory cũ

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
~~~

Cần thêm JDBC driver/DataSource phù hợp runtime; phải xác minh bean `ChatMemoryRepository` là `JdbcChatMemoryRepository`, không bị một `@Bean InMemoryChatMemoryRepository` khác thay.

### 6.2. Configuration YAML

~~~yaml
# application-local.yml: database thử nghiệm mới.
spring:
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/learning}
    username: ${DB_USER:learning_app}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: always
~~~

`spring.ai.chat.memory.repository.jdbc.initialize-schema` có `embedded` (mặc định), `always`, `never`. Mặc định `embedded` chỉ tự chạy script trên DB nhúng, **không** tự tạo bảng PostgreSQL. `always` phù hợp local/dev với DB mới. Trong production, dùng migration có version (Flyway/Liquibase), đảm bảo bảng đã sẵn sàng rồi:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
~~~

Đừng bật `always` để “chữa” một kho production đang có dữ liệu mà chưa kiểm tra migration. Không thêm mật khẩu thật vào YAML hoặc log.

### 6.3. ChatClient với repository đã cấu hình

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
class MemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repo) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repo)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

Đoạn code dựa vào `ChatMemoryRepository` bean do Boot cấu hình đúng JDBC. Đảm bảo không có custom bean `new InMemoryChatMemoryRepository()` khác trong application context, và kiểm tra `@Qualifier`/`@Primary` nếu có nhiều repository beans.

### 6.4. Truyền internal key đã cấp quyền

~~~java
// accessService là service ứng dụng có kiểm tra owner/tenant/WRITE.
String memoryKey = accessService.requireMemoryKeyForWrite(
        authenticatedActor, publicConversationId
);

String answer = chatClient.prompt()
        .user(question)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, memoryKey
        ))
        .call()
        .content();
~~~

Không dùng `UUID.randomUUID()` trong mỗi lần `answer()` hoặc lưu user key trong mutable field singleton. Các built-in Memory Advisor ở Spring AI 1.0.8+/2.x yêu cầu ID tường minh; không có `DEFAULT_CONVERSATION_ID`.

### 6.5. Đo readback thay vì hỏi model có nhớ không

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

List<Message> before =
        repository.findByConversationId(testMemoryKey);

// Restart JVM với CÙNG datasource, tạo repository instance mới.

List<Message> after =
        repository.findByConversationId(testMemoryKey);
~~~

Nếu đã commit và chưa bị xóa/evict, các message hợp lệ phải xuất hiện ở `after`. Nếu `before` đã rỗng, kiểm tra code có gọi `add/saveAll` và transaction có commit không.

~~~sql
-- SQL read-only trên DB đã xác minh và key thử nghiệm đã bind.
SELECT COUNT(*) AS stored_messages
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = :boundTestMemoryKey;
~~~

Kiểm tra tên database, schema/search_path, quyền kết nối. Không dùng `DROP`, `TRUNCATE` hoặc xuất raw content để kiểm tra nguyên nhân. Trên PostgreSQL, identifier không quote được chuyển thành lowercase.

### 6.6. Schema 1.x khác 2.0+

Từ 2.0, `JdbcChatMemoryRepository` có cột `sequence_id` quyết định thứ tự message; cột `timestamp` là thời điểm tạo. Nâng từ 1.x cần migration/backfill phù hợp, không tự xóa bảng để sửa schema. Đọc [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html), chạy thử trên bản sao giả và chuẩn bị rollback.


---

## 7. Docker, H2 và Kubernetes: JDBC chưa chắc bền

### 7.1. So sánh database URLs

~~~text
jdbc:h2:mem:learning
  -> database trong RAM của process, restart mất.

jdbc:h2:file:/path/learning
  -> file DB; chỉ bền nếu đường dẫn/volume được giữ.

jdbc:postgresql://db-service:5432/learning
  -> dữ liệu tại PostgreSQL; cần xác minh PostgreSQL có volume
     bền, đúng database/schema và cấu hình backup.
~~~

H2 `file` ghi trong filesystem container ephemeral có thể mất khi pod/container bị thay. PostgreSQL cũng không bền nếu data directory nằm trên storage có thể bị hủy. Ngay cả với database server bên ngoài, môi trường dev/test và prod có thể trỏ sang DB khác nhau.

### 7.2. Sơ đồ replica dùng chung backend

~~~mermaid
flowchart TD
    LB["Load balancer"] --> A["Pod A"]
    LB --> B["Pod B"]
    A -.-> RAMA["InMemory A: heap riêng"]
    B -.-> RAMB["InMemory B: heap riêng"]
    A --> P[("PostgreSQL bền chung")]
    B --> P
~~~

Chỉ những đường nối đến **cùng backend bền vững và cùng namespace** mới chia sẻ history. Sticky session có thể làm test “lúc nào cũng nhớ” khi request đi vào pod A, nhưng không giải quyết restart, autoscaling, rolling deployment và node failure.

### 7.3. Các biến cấu hình cần đối chiếu giữa pod

- `SPRING_PROFILES_ACTIVE`: một replica dùng profile `test` và H2?
- `DB_URL`: cùng hostname nhưng khác DB name, port, cluster hoặc service?
- Secrets/config maps: có rollout đồng đều không?
- Database `search_path`/schema hoặc quyền read/write khác nhau không?
- Thư viện JDBC starter/chat memory có cùng version không?
- Một replica có custom bean in-memory, một replica không?
- Kết nối của query kiểm tra đang vào read replica bị lag?
- Với Redis: host, database/index, key prefix và TTL có thống nhất?
- Một replica có chủ động gọi `clear` hoặc cleanup policy riêng?

**Không** log toàn bộ `Environment` hay `DataSource` có password. Xuất báo cáo metadata đã allowlist (repo class, build version, logical DB alias, schema name, config checksum không chứa secrets) qua kênh admin.

### 7.4. Readiness chưa chứng minh repository ghi được

Ứng dụng có thể startup thành công nhưng:

1. Bảng chưa được tạo do `initialize-schema=embedded` trên PostgreSQL.
2. DB login có quyền SELECT mà không có INSERT/DELETE.
3. Connection pool bị cạn hoặc timeout chỉ khi tải tăng.
4. Transaction rollback sau exception bị nuốt ở tầng Advisor/service.
5. Schema khác version; SQL lỗi khi truy xuất.
6. Memory repo đọc từ endpoint khác nơi vừa ghi.

Muốn xác minh độ bền, dùng **probe viết/đọc trên một conversation thử nghiệm đã cấp quyền**, thực hiện sau thời điểm commit; không dựa duy nhất vào `/actuator/health` hoặc “HTTP 200”.

---

## 8. Kiểm tra bean và auto-configuration thực tế

### 8.1. Dependency tồn tại chưa đủ

Spring AI có thể auto-configure `InMemoryChatMemoryRepository` khi không có repository khác. Nếu ứng dụng tự định nghĩa một `ChatMemoryRepository`, điều kiện auto-configuration của starter JDBC có thể không tạo bean bạn kỳ vọng.

Ví dụ dễ bị bỏ sót:

~~~java
@Configuration
class DemoMemoryConfig {
    @Bean
    ChatMemoryRepository demoRepository() {
        return new InMemoryChatMemoryRepository();
    }
}
~~~

Đã thêm dependency JDBC mà code vẫn inject `demoRepository` thì history vẫn mất sau restart. Hãy kiểm tra các `@Bean`/`@Primary`/`@Qualifier` và các condition của Boot thay vì sửa file datasource theo suy đoán.

### 8.2. Test loại repository mà không in nội dung

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertInstanceOf;

@SpringBootTest
class RepositoryWiringTest {

    @Autowired
    ChatMemoryRepository repository;

    @Test
    void productionProfileUsesDurableRepository() {
        assertInstanceOf(JdbcChatMemoryRepository.class, repository);
    }
}
~~~

**Kiểm tra package theo Javadoc của version đã resolve** trước khi biên dịch: Spring AI có thay đổi tổ chức module trong các nhánh, và tên đầy đủ của `JdbcChatMemoryRepository` có thể khác nơi IDE import tự động. Bài test là **mẫu ý tưởng**, không thay thế test DB ghi/đọc và không nên giả định dùng `@SpringBootTest` với profile development đã đại diện production.

Khi cần test độc lập với package, kiểm tra `repository.getClass()` (cẩn thận với proxy class) hoặc bean definition/auto-config report. Chỉ dùng tên class trong diagnostic admin có kiểm soát, không in messages.

### 8.3. Kiểm tra cấu hình ChatClient

`ChatClient` dùng `MessageChatMemoryAdvisor` **chỉ khi đã đăng ký**. Nếu một request gọi client không có Advisor, nó vẫn trả lời bình thường nhưng không lấy history/ghi history theo cơ chế đó.

Ví dụ hai bean khác nhau:

~~~java
@Bean
ChatClient normalClient(ChatModel model) {
    return ChatClient.builder(model).build(); // Không có memory.
}

@Bean
ChatClient rememberedClient(ChatModel model, ChatMemory memory) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
}
~~~

Khi trước restart controller dùng `rememberedClient`, sau deployment lại inject `normalClient`, người dùng có thể thấy bot quên dù DB còn các messages. Kiểm tra service wiring, qualifiers và luồng request thực tế, không suy rằng mọi `ChatClient` tự có memory.

### 8.4. Kiểm tra đường ChatModel trực tiếp

`ChatModel.call(...)` là stateless. Nếu ứng dụng chuyển từ `ChatClient` qua `ChatModel` trực tiếp mà không tự dựng prompt bằng `chatMemory.get(id)` và ghi phản hồi bằng `chatMemory.add(id, ...)`, lời gọi sẽ không nhớ. Đây là lỗi **đường tích hợp**, không phải database.

Một test nên phân biệt cả hai code paths bằng fake ChatModel và repository test. Không “chữa” bằng cách gửi toàn bộ lịch sử từ frontend vì mất kiểm soát quyền, chi phí token và tính nhất quán.

---

## 9. Cửa sổ memory, xóa lịch sử và TTL

### 9.1. Eviction có thể là hành vi đúng

`MessageWindowChatMemory.maxMessages(10)` giữ một cửa sổ tối đa 10 messages, mặc định là 20 theo tài liệu hiện hành. Khi vượt giới hạn, các messages cũ bị loại theo quy tắc window; các `SystemMessage` được bảo toàn theo cách triển khai tương ứng. Những bản hiện hành còn **cắt theo ranh giới turn** để tránh giữ một câu trả lời mà bỏ câu hỏi tương ứng.

~~~text
Lượt 1: User nói "Tôi tên là An."
...
Lượt 15: User hỏi "Bạn còn nhớ tên tôi chứ?"

MessageWindowChatMemory(maxMessages=10):
  Lượt 1 có thể đã rời cửa sổ.
  DB JDBC vẫn hoạt động, request có ID đúng.
  Model không còn thấy thông tin tên.
~~~

Đây không nhất thiết là “mất sau restart”; có thể restart trùng thời điểm khi window vừa thay đổi hoặc compaction chạy. Phải đọc chính sách memory và dữ liệu tồn tại **ở nguồn có thẩm quyền**, không dựa vào câu trả lời model.

### 9.2. Đừng dùng cửa sổ như transcript đầy đủ

Với Chat Memory cũ, repo có thể chỉ giữ cửa sổ được `MessageWindowChatMemory` ghi lại; các messages đã bị evict **không mặc định còn trong repository này**. Nếu sản phẩm cần xem đủ mọi tin nhắn, dùng transcript/event log có mục đích riêng, retention và quyền phù hợp.

Trong Session Memory 2.1+, event log giữ các events của session, còn *active view* có thể ngắn do compaction. Đọc active view không chứng minh các event cũ đã bị xóa; xem mục 10.

### 9.3. Phân biệt TTL với window size

`maxMessages` hạn chế số message, **không** là TTL. Nếu dùng Redis memory với `time-to-live` hoặc database có retention job, key có thể hết hạn giữa hai lần request:

~~~text
10:00: lưu conversation-A, TTL 24h.
10:10: còn history.
Ngày kế tiếp: key hết hạn, repo trả rỗng.
~~~

Đây là dữ liệu hết hạn theo chính sách, không phải do pod đổi. Chẩn đoán:

- Chính sách TTL đang bật ở đâu: Redis repository, bảng ứng dụng, session, database job, cache?
- TTL được tính từ create hay có refresh khi write?
- Redis có persistence config phù hợp (RDB/AOF hoặc dịch vụ managed), eviction policy và memory pressure?
- Prefix, DB index và quyền truy xuất có giống giữa các replica?

**Lưu ý:** Redis Stack Chat Memory có thể có TTL nhưng không đồng nghĩa Redis tự bền qua restart nếu hạ tầng Redis không được cấu hình persistence đúng. Một Redis cache transient có thể “dùng chung giữa các pod” nhưng vẫn mất dữ liệu khi Redis restart.

### 9.4. Một tác vụ xóa có thể là nguyên nhân thật

Kiểm tra các đường:

- `chatMemory.clear(conversationId)`.
- `repository.deleteByConversationId(conversationId)`.
- Cleanup job theo retention/đóng tài khoản.
- API người dùng xóa hội thoại.
- Test fixtures dùng chung database và dọn dẹp dữ liệu.
- Deploy script hoặc migration vô tình `TRUNCATE`/drop table.
- Vector Store cleanup không liên quan trực tiếp nhưng làm semantic recall “quên”.

Một operation xóa hợp lệ phải có kiểm tra quyền và audit metadata. Không tự vô hiệu hóa retention hay khôi phục dữ liệu đã bị xóa có chủ đích chỉ vì một người báo “bot quên”.


---

## 10. Spring AI 2.1+: Session Memory và “mất” dữ liệu khi migration

### 10.1. Hai hệ lưu trữ không cùng bảng

Từ Spring AI 2.1, `ChatMemory` và `MessageChatMemoryAdvisor` bị deprecated; `SessionService` và Session Advisors là hướng được khuyến nghị. Session Memory ghi lịch sử thành một **append-only event log** có active view, thay vì một cửa sổ messages duy nhất theo conversation ID.

| API Chat Memory cũ | API Session mới |
| --- | --- |
| `ChatMemoryRepository` | `SessionRepository` |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` |
| `SPRING_AI_CHAT_MEMORY` | `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT` |
| `MessageChatMemoryAdvisor` | `SessionMemoryAdvisor`/`SessionTurnAdvisor` từ `SessionAdvisors` |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` hoặc `SessionAdvisors.session(id)` |
| `ChatMemory.get(id)` | `SessionService.getActiveMessages(id)` |
| `ChatMemory.clear(id)` | `SessionService.delete(id)`, theo policy |

**Không có migration dữ liệu tự động** từ bảng `SPRING_AI_CHAT_MEMORY` sang `AI_SESSION_EVENT` chỉ vì bạn thay dependency. Sau deploy, session service đọc bảng mới rỗng thì bot “quên”, dù mọi hàng Chat Memory cũ còn nguyên.

### 10.2. JDBC Session starter và cấu hình

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
~~~

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    session:
      repository:
        jdbc:
          # Production: migration quản lý bảng, không tự chạy schema.
          initialize-schema: never
~~~

Ở database PostgreSQL dev mới, có thể dùng `initialize-schema=always` theo tài liệu; mặc định là `embedded`. Tên property Session **khác** Chat Memory: `spring.ai.session.repository.jdbc.initialize-schema`. Nếu đặt nhầm `spring.ai.chat.memory.repository.jdbc.initialize-schema`, nó không cấu hình JDBC Session.

### 10.3. ChatClient với SessionAdvisors

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

@Bean
ChatClient sessionChatClient(
        ChatModel model,
        SessionService sessionService
) {
    return ChatClient.builder(model)
            .defaultAdvisors(
                    SessionAdvisors.builder(sessionService).build()
            )
            .build();
}
~~~

~~~java
// sessionKey đã được kiểm tra quyền ở server và mapping bền.
String answer = sessionChatClient.prompt()
        .user("Tiếp tục câu hỏi trước.")
        .advisors(SessionAdvisors.session(sessionKey))
        .call()
        .content();
~~~

`SessionService` có thể tạo session chưa tồn tại trong đường tích hợp `SessionAdvisors`, nên nếu dùng session ID mới sau restart, ứng dụng có thể tạo một session **trống** mà không báo lỗi. Vì vậy, cần kiểm tra mapping public ID → session ID và bảng `AI_SESSION` trước khi kết luận dữ liệu cũ đã mất.

### 10.4. Active view khác full event log

~~~text
AI_SESSION_EVENT:
  User 1, Assistant 1, User 2, Assistant 2, ...
  [Compaction event] ...
  User 18, Assistant 18

Active view:
  chỉ một số lượt gần đây hoặc summary cần thiết.
~~~

`SessionService.getActiveMessages(id)` trả active view theo chính sách; nó không tự xuất toàn bộ event log. Một bước compaction **không xóa các event cũ** khỏi log, nên nếu user hỏi chi tiết xa nhưng active view không chứa, bot có thể “quên” dù session vẫn bền.

Khi chẩn đoán, so sánh:

1. Session còn tồn tại không?
2. Full event log còn event không, theo một công cụ admin được phân quyền?
3. Active view đang chứa bao nhiêu message?
4. Compaction/window/summary có loại antecedent không?
5. Session TTL/`expires_at` có hết hạn không?

**Không đưa full event log vào prompt chỉ để chữa triệu chứng.** Cần chính sách recall có nguồn và giới hạn token, và chỉ đọc theo quyền.

### 10.5. Migration giữ dữ liệu cần kế hoạch

Nếu phải chuyển từ Chat Memory cũ:

- Giữ backup bảng cũ và mapping owner/conversation ID.
- Xác định xem chỉ cần context gần đây hay transcript đầy đủ.
- Đọc messages từ nguồn cũ theo đúng owner/tenant; kiểm tra các loại message có thể bị kho cũ bỏ qua.
- Tạo session events mới theo **thứ tự và role hợp lệ**, bảo toàn provenance/time khi API cho phép.
- Kiểm tra readback trên SessionService và active view.
- Đánh dấu/truy vết tiến độ migration, dùng idempotency và rollback.
- Không tự xóa bảng cũ khi chưa xác minh việc chuyển dữ liệu, chính sách retention và quyền truy cập.

---

## 11. Runbook chẩn đoán trong 15 phút đầu

Con số thời gian trong tiêu đề là cách **ưu tiên thứ tự hành động**, không phải cam kết sự cố sẽ được xử lý trong thời hạn cố định.

### 11.1. Nhánh quyết định theo bằng chứng

~~~mermaid
flowchart TD
    A["User báo bot quên sau restart/replica"] --> B["Xác minh user có quyền + public conversation ID"]
    B --> C{"Runtime repo là InMemory?"}
    C -->|Có| D["Nguyên nhân: chỉ RAM từng process; chuyển kho bền"]
    C -->|Không| E{"Cùng internal key và cùng datasource/schema?"}
    E -->|Không| F["Sửa mapping/config/profile, không xóa dữ liệu"]
    E -->|Có| G{"Repository readback có message đã commit?"}
    G -->|Không| H["Kiểm tra write, transaction, TTL, DELETE, migration"]
    G -->|Có| I{"Memory Advisor/Session active view chứa message?"}
    I -->|Không| J["Kiểm tra wiring, window, compaction, tool types"]
    I -->|Có| K["Kiểm tra prompt, token budget, query/response behavior"]
~~~

### 11.2. Bảng bằng chứng ít dữ liệu

| Bằng chứng | Thu từ đâu? | Không nên thu |
| --- | --- | --- |
| Build/profile, replica identity | Deployment metadata đã kiểm duyệt. | Toàn bộ env vars có secrets. |
| Runtime repository implementation | Bean metadata/Actuator được phân quyền. | Raw messages. |
| DataSource alias/schema | Metadata DB đã allowlist. | Password, full JDBC URL chứa credential. |
| Public ID → internal key nhất quán | Mapping service theo quyền/fixture. | Danh sách tất cả user IDs. |
| Read/write outcome count | Metrics + repository test ID. | Toàn bộ SQL bind values hoặc prompt. |
| Message count sau restart | Repository test readback. | Toàn bộ nội dung của khách hàng khác. |
| Memory window/Session active view count | Memory/Session service theo quyền. | Full event log vào DEBUG. |
| Error class/correlation ID | Structured logs đã lọc. | Exception chứa request payload. |

### 11.3. Thứ tự hành động an toàn

1. **Bảo toàn hiện trạng.** Tạm dừng migration/reset/cleanup tự động có nguy cơ ghi xóa thêm dữ liệu trong khi chưa xác định nguồn gốc. Không tự khởi động lại thêm nếu có dữ liệu chỉ trong RAM chưa được xuất theo một chính sách hợp lệ.
2. **Khoanh phạm vi.** Chỉ một conversation, một user, một pod hay mọi user sau release?
3. **Xác nhận quyền.** Không dùng internal key của người khác trong công cụ debug, không lộ nội dung qua log.
4. **Kiểm tra repo runtime.** In-memory, JDBC, Session JDBC, Redis...? Có dùng đúng bean không?
5. **Kiểm tra key.** So sánh mapping trên hai request/instance theo test hoặc audit được phép.
6. **Kiểm tra backend.** Cùng host/schema, có hàng và đúng version không? Có write commit không?
7. **Kiểm tra active memory.** Window, TTL, compaction và role/tool messages.
8. **Thử trên fixture.** Viết/đọc một marker giả trong conversation dành riêng cho kiểm thử, trước/sau restart.
9. **Khôi phục có kiểm soát.** Nếu dữ liệu đã bị xóa, chỉ restore từ nguồn/backup hợp lệ theo chính sách; không bịa history.
10. **Thêm regression test.** Tách test persistence, test authorization và test chất lượng câu trả lời.

### 11.4. Điều kiện báo đã xử lý xong

Một incident không nên đóng chỉ vì chatbot trả lời đúng **một lần**. Tiêu chí xác nhận:

- Runtime dùng kho dự kiến.
- Một conversation thử nghiệm giữ cùng key sau restart và chuyển replica.
- Đã đối chiếu kết quả commit/readback trong backend thực.
- Memory/Session active view nhận đúng dữ liệu cần theo chính sách.
- Không đọc/ghi chéo tenant, không vi phạm retention/xóa.
- Metrics/alert đủ để phát hiện tái diễn.
- Có kết quả regression test và root cause được ghi lại không chứa nội dung riêng tư.

---

## 12. Lỗi ghi chưa commit, cancellation và retry

### 12.1. “Có câu trả lời” không chứng minh “đã lưu”

~~~text
User gửi câu hỏi -> ChatModel trả lời -> UI hiển thị
                                        -> ghi AssistantMessage lỗi JDBC
Lượt tiếp theo -> repository chỉ còn UserMessage hoặc rỗng.
~~~

Ở streaming, user có thể nhận các chunks trước khi callback tổng hợp hoặc bước ghi memory cuối hoàn tất. Nếu client hủy giữa chừng, `onComplete` có thể không xảy ra; tùy Advisor/Session policy, assistant message cuối không được ghi.

**Không dùng response của model làm bằng chứng persistence.** Kiểm tra status của write, exception và readback sau commit.

### 12.2. Những nguyên nhân write failure

| Nguyên nhân | Dấu hiệu | Cách xác minh |
| --- | --- | --- |
| DB permission thiếu INSERT/DELETE | SQL permission denied. | Kiểm tra role trên DB test, không tăng quyền bừa bãi. |
| Cột/schema sai version | SQL column not found / constraint fail. | Đối chiếu migration, build version, DDL. |
| `conversation_id` dài hơn schema hỗ trợ | Truncation/SQL data exception. | Kiểm tra DDL thực, độ dài internal key. |
| Transaction rollback-only | Response đã tạo nhưng DB không commit. | Transaction/DB readback và error metrics. |
| Retry gọi nhiều vòng | Duplicated/misordered turns. | Request/turn ID, idempotency. |
| Connection pool cạn | Timeout hoặc request lỗi khi tải tăng. | HikariCP/DB metrics, pool settings. |
| Write vào DB A, read DB B | Không thấy dữ liệu dù insert thành công. | So config, host, replication lag/schema. |
| Filter policy chặn content | Message bị drop/reject có chủ đích. | Policy outcomes không chứa raw content. |
| Client cancel khi streaming | Partial answer không lưu như message đầy đủ. | Reactor terminal signal, memory readback. |

### 12.3. JDBC Chat Memory repository không lưu đủ tool messages

Trong tài liệu hiện hành, `JdbcChatMemoryRepository` **không hỗ trợ lưu tool call messages**: assistant messages chứa tool calls và `ToolResponseMessage` có thể bị lọc khi `saveAll`, không hiện lại khi `findByConversationId`. Nếu tình huống “bot quên kết quả tool ở lượt trước”, hãy phân biệt **loại message không hỗ trợ** với mất database.

Nếu ứng dụng yêu cầu tái dựng toàn bộ tool workflow, cân nhắc Session Memory JDBC trên 2.1+ và kiểm thử event log. Không tự sửa schema chat memory cũ rồi khẳng định đã support typed tool events nếu code repository vẫn bỏ qua chúng.

### 12.4. Concurrent writes có thể gây mất cập nhật

`ChatMemoryRepository.saveAll(id, messages)` theo hợp đồng **thay thế toàn bộ danh sách** của conversation. Với `MessageWindowChatMemory`, một lần `add` có thể đọc history, ghép message và ghi lại cửa sổ. Hai request cùng conversation chạy song song có thể cùng đọc snapshot H rồi ghi hai phiên bản khác nhau, dẫn đến mất cập nhật.

~~~text
Request A đọc H
Request B đọc H
Request A ghi H + A
Request B ghi H + B
Kết quả cuối có thể thiếu A.
~~~

Đây là vấn đề đồng thời, không phải restart. Nếu yêu cầu thứ tự lượt mạnh, cần queue/lock per conversation, optimistic versioning hoặc Session event append contract phù hợp; không giữ transaction DB trong suốt lời gọi model dài.


---

## 13. Observability: đủ chứng cứ mà không lộ nội dung

| Metric đề xuất | Ý nghĩa | Không log |
| --- | --- | --- |
| `memory_read_total` | Số lần đọc theo backend/outcome. | Raw conversation ID, email. |
| `memory_read_message_count` | Số message đọc được sau window. | Message text. |
| `memory_write_total` | Ghi thành công hoặc thất bại. | Prompt/SQL bind values. |
| `memory_read_latency_ms` | Thời gian repository read. | User ID trong metric label. |
| `memory_miss_total` | Lookup rỗng cho key hợp lệ. | Tất cả conversation UUID. |
| `session_compaction_total` | Active view được rút ngắn. | Full event log. |
| `memory_write_conflict_total` | Race/version conflict. | Raw transaction payload. |
| `memory_access_denied_total` | Bị từ chối quyền. | Content của tài nguyên trái quyền. |

Một dòng chẩn đoán đủ dùng với fixture có thể như sau:

~~~text
event=memory.read
backend=jdbc
outcome=empty
replica=pod-B
schemaVersion=2
messageCount=0
traceId=server-generated-id
content=omitted
~~~

`SimpleLoggerAdvisor` ghi request/response nếu DEBUG, nhưng formatter mặc định có thể ghi raw history/RAG/tool payload. Chỉ bật ở môi trường có quyền với formatter allowlist; các cấu hình Spring AI Observability cũng cần tắt log prompt/completion content nếu không có nhu cầu hợp lệ. **Không** ghi `repository.findConversationIds()` hoặc `ChatMemory.get(id)` nguyên văn vào log.

### 13.1. Tách hai phép kiểm tra

- **Persistence test:** Ghi marker giả, kiểm tra commit/readback trong repository sau khi restart JVM.
- **Behavior test:** Gửi câu nối tiếp qua ChatClient, kiểm tra Advisor đưa history vào prompt theo policy.

Nếu chỉ test behavior, bot có thể trả lời đúng do suy luận chung chứ không phải memory. Nếu chỉ test persistence, ChatClient có thể vẫn không gắn Advisor. Cần cả hai.

---

## 14. Unit test minh họa giới hạn in-memory

### 14.1. Hai wrapper trong một JVM có thể thấy cùng repository

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class InMemoryLifetimeTest {

    @Test
    void sharedObjectOnlyProvesWithinProcessVisibility() {
        ChatMemoryRepository sameObject =
                new InMemoryChatMemoryRepository();

        ChatMemory memoryA = MessageWindowChatMemory.builder()
                .chatMemoryRepository(sameObject)
                .build();

        ChatMemory memoryB = MessageWindowChatMemory.builder()
                .chatMemoryRepository(sameObject)
                .build();

        String id = "fixture-memory-01";
        memoryA.add(id, new UserMessage("DEMO_CONTEXT_42"));

        assertEquals("DEMO_CONTEXT_42",
                memoryB.get(id).get(0).getText());
    }

    @Test
    void newInMemoryRepositoryIsEmpty() {
        String id = "fixture-memory-02";

        ChatMemory before = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .build();
        before.add(id, new UserMessage("DEMO_CONTEXT_42"));

        // Đây là object mới, KHÔNG phải restart JVM thật.
        ChatMemory after = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .build();

        assertEquals(0, after.get(id).size());
    }
}
~~~

Test đầu chứng minh hai wrapper **dùng chung đúng object repository** trong một JVM; nó **không** chứng minh hai JVM cùng thấy dữ liệu. Test thứ hai mô phỏng object mới và lý do `InMemoryChatMemoryRepository` không bền; nó không thay thế kiểm thử thực tế sau restart.

### 14.2. Smoke test loại repository Spring Boot

~~~java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class RuntimeMemoryRepositoryTest {

    @Autowired
    ChatMemoryRepository repository;

    @Test
    void expectedJdbcBeanIsSelected() {
        assertInstanceOf(
                JdbcChatMemoryRepository.class,
                repository
        );
    }
}
~~~

Phải dùng đúng Spring profile và dependencies của deployment cần kiểm tra. Một proxy/bean qualifier có thể cần cách xác minh khác. Test class type không chứng minh database đúng URL, transaction commit hoặc độ bền sau restart.

### 14.3. Test việc cấp internal memory key

Tầng service cần bảo đảm:

~~~text
resolve(user-A, conversation-X) lần 1 -> key K
resolve(user-A, conversation-X) lần 2 -> key K
resolve(user-B, conversation-X)       -> từ chối theo ACL
resolve(user-A, conversation-Y)       -> key khác K
~~~

Đây là unit/integration test của `ConversationAccessService`, độc lập ChatModel. Nếu cùng conversation mà ID đổi sau mỗi request, hãy sửa tầng mapping trước khi đổi JDBC.


---

## 15. Integration test: restart hai tiến trình và đổi replica

### 15.1. Một test bền phải tạo vòng đời mới

~~~mermaid
sequenceDiagram
    participant T as Test orchestrator
    participant A as App process A
    participant D as PostgreSQL test
    participant B as App process B
    T->>A: Start (cùng DB test)
    T->>A: Ghi marker theo key K
    A->>D: Commit messages của K
    T->>A: Readback thành công
    A->>D: SELECT by K
    D-->>T: Marker tồn tại
    T->>A: Stop JVM A
    T->>B: Start JVM B với cùng DB/key K
    B->>D: SELECT by K
    D-->>B: Marker như trước
    B-->>T: Readback PASS
~~~

Để chứng minh persistence, **không được** giữ bean ChatMemoryRepository cũ giữa hai lượt “restart” của bài test: như vậy chỉ chứng minh RAM object vẫn tồn tại.

### 15.2. Testcontainers hoặc DB kiểm thử riêng

Quy trình chuẩn:

1. Khởi động PostgreSQL test (ví dụ Testcontainers), không dùng DB sản xuất.
2. Chạy migration schema đúng version.
3. Khởi động app A, xác nhận `JdbcChatMemoryRepository` và cấu hình datasource.
4. Dùng conversation key giả được cấp quyền, ghi hai hoặc ba messages.
5. Đọc lại **repository**, xác minh role/order/marker sau commit.
6. Tắt hoàn toàn JVM A nhưng **giữ nguyên PostgreSQL**.
7. Khởi động JVM B với datasource/schema và conversation key như cũ.
8. Đọc lại từ repository B, xác minh dữ liệu trước đó.
9. Gửi câu nối tiếp qua ChatClient B, xác minh Advisor lấy đúng history.
10. Thử profile sai DB hoặc sai key có chủ đích; test phải phát hiện là FAIL.
11. Dọn chỉ fixture theo quyền, không reset bảng dùng chung.

Nếu muốn kiểm tra **database restart**, đó là phép thử khác: storage của PostgreSQL cần volume bền, backup, và test có chủ đích sau khi DB process cũng restart.

### 15.3. Read-after-commit qua hai replica đang chạy

~~~text
App A: add(UserMessage("DEMO_A")) vào key K.
App B: get(K) sau commit -> thấy DEMO_A.

App B: add(UserMessage("DEMO_B")) vào key K.
App A: get(K) -> thấy dữ liệu theo policy hiện hành.
~~~

Sau khi test tuần tự pass, mới thử hai write đồng thời để phát hiện lost update. JDBC repository bền không tự bảo đảm thứ tự ở hai request cùng conversation. Đặt expectation rõ ràng cho `MessageWindowChatMemory` eviction, conflict và retry.

### 15.4. Test backend mất kết nối

Tạo kịch bản PostgreSQL không truy cập được:

- App nên báo write failure, không tuyên bố đã lưu khi `saveAll` lỗi.
- Không fallback sang in-memory một cách im lặng khi durability là yêu cầu.
- Retry có idempotency, tránh ghi trùng hoặc đảo thứ tự.
- Không đưa secret hoặc toàn bộ payload vào exception logs.
- Khi kết nối hồi phục, kiểm tra readback sau commit, không dựa vào HTTP status cũ.

### 15.5. Không dùng một tập request ngẫu nhiên thiếu kiểm soát

Một test load với nhiều người cùng truy cập có thể vô tình lẫn phân quyền, gây trùng ID hoặc xóa fixture. Sử dụng các actor/tenant giả có resource mapping rõ, ghi event IDs dùng cho cleanup, đánh dấu test namespace và cô lập test DB. Không dùng một ID mặc định cố định chung giữa nhiều tests chạy song song.

---

## 16. Runbook sửa và khôi phục theo nguyên nhân

### 16.1. Khi nguyên nhân là InMemory

- Chuyển cấu hình sang repository bền dùng chung theo requirements.
- Chạy test process A → B với cùng DB.
- Nếu JVM cũ **vẫn chạy** và policy cho phép, cân nhắc export các message cần thiết qua admin service đã phân quyền trước khi stop.
- Nếu JVM đã chết và không có backup/snapshot, không hứa khôi phục được nội dung chỉ nằm trong RAM.
- Không kỳ vọng thêm dependency JDBC sẽ tự di chuyển dữ liệu từ map trong heap.
- Nếu sản phẩm cần transcript đầy đủ, thiết kế transcript store riêng thay vì chỉ dựa vào window.

### 16.2. Khi dữ liệu còn trong DB

Đối chiếu **trước khi restore**:

1. Đúng database/schema/cluster chưa?
2. Cùng internal memory key trước và sau restart chưa?
3. Conversation có bị thu hồi quyền hoặc đánh dấu deleted không?
4. Runtime Memory Advisor đúng bean chưa?
5. `maxMessages`, TTL, compaction đã loại message theo policy chưa?
6. Ghi đã commit chưa; có transaction rollback không?

Nếu sai key, sửa mapping/điểm cấp ID có thể làm history trở lại mà **không cần thao tác dữ liệu**. Restore từ backup quá sớm có thể làm mất message mới.

### 16.3. Khi nâng từ Chat Memory sang Session Memory

Giữ bản backup kho cũ, quyết định cần chuyển loại history nào, và thực hiện migration có xác minh owner/tenant, role, timestamp, thứ tự và sự hỗ trợ tool events. Test readback theo `SessionService` và active view. Không sao chép SQL rows giữa `SPRING_AI_CHAT_MEMORY` và `AI_SESSION_EVENT` như thể hai schema có cùng semantic.

### 16.4. Khi dữ liệu đã bị xóa có chủ đích

Không tự khôi phục từ backup vì một request báo “bot quên” nếu conversation đã được yêu cầu xóa hợp lệ. Tôn trọng retention, privacy, tombstone, và mọi kho dẫn xuất (transcript, Session event log, Vector Store, summary, cache). Phải phân biệt incident lỗi lưu trữ với **hành vi đúng của yêu cầu quên**.

### 16.5. Phương án giảm thiểu trong lúc sửa

Có thể tạm thời hạn chế tính năng “chat liên tục” hoặc báo trạng thái memory unavailable khi backend down, thay vì giả là hệ thống vẫn lưu. Không bật sticky session như một giải pháp duy nhất cho mất dữ liệu và không chuyển sang in-memory fallback mà không có cảnh báo, vì nó làm trạng thái người dùng khó dự đoán.


---

## 17. Ma trận chẩn đoán nhiều nguyên nhân

| Kịch bản test | Lỗi quan sát | Kết luận được phép | Cần làm |
| --- | --- | --- | --- |
| In-memory, restart một JVM | Không thấy marker sau restart. | Heap không bền. | Shared durable repository. |
| In-memory, đổi pod | A thấy, B không thấy. | Hai heap không chia sẻ. | DB/Redis/Session backend chung. |
| JDBC, ID thay đổi | DB có dữ liệu dưới ID cũ. | Sai mapping/key, không nhất thiết mất data. | Ổn định ID và kiểm tra quyền. |
| JDBC, sai schema | Query ở schema A có dữ liệu, app đọc B. | Sai datasource/search_path. | Đồng bộ config/migration. |
| PostgreSQL chưa init table | SQL báo bảng không tồn tại. | Mặc định `embedded` không tạo bảng PG. | Migration hoặc init hợp lệ ở dev. |
| Nâng Spring AI 1.x → 2.0 | Lỗi `sequence_id` thiếu. | Schema chưa đúng version. | Backfill migration, không xóa bảng. |
| Nâng Chat Memory → Session 2.1 | Bảng cũ có row, session mới rỗng. | Chưa chuyển dữ liệu sang bảng mới. | Migration theo event model. |
| H2 `mem` | Restart mất messages. | Database nhúng chỉ sống trong process. | File/DB ngoài và storage bền. |
| H2 `file` trong pod | Pod mới mất file. | Local filesystem không bền xuyên pod. | Persistent volume hoặc backend ngoài. |
| Redis chung, có TTL | Đến hạn key biến mất. | Chính sách hết hạn. | Review TTL/retention, không mặc định là crash. |
| Redis restart mất dữ liệu | Tùy RDB/AOF/managed config. | Durability backend chưa đáp ứng. | Cấu hình/kiểm tra persistence, backup. |
| `MessageWindowChatMemory` nhỏ | Chỉ nhớ vài lượt mới. | Eviction theo policy. | Điều chỉnh window/summary/recall. |
| Session active view ngắn | Event log vẫn có lịch sử. | Compaction không phải mất log. | Kiểm tra active view và recall. |
| Assistant response không lưu | User thấy text nhưng repository thiếu. | Write callback/transaction/error có thể lỗi. | Commit/readback và stream terminal. |
| Tool messages bị bỏ khỏi JDBC Chat Memory | Message types không xuất hiện. | Giới hạn API cũ, không nhất thiết dữ liệu đã bị mất ở nơi khác. | Session Memory/structured event log. |
| Hai write cùng conversation | Một lượt bị ghi đè. | Race từ replace-all hoặc policy. | Queue/optimistic version. |
| API không có Memory Advisor | Model trả lời nhưng history không tự lưu. | Wiring/integration sai. | Gắn đúng Advisor hoặc manual memory. |
| Client có key đúng nhưng không có quyền | Trả denied/không đọc history. | Hành vi bảo mật đúng. | Không bypass ACL để “khôi phục”. |

**Không dùng một nguyên nhân cho mọi triệu chứng.** Bằng chứng cần tối thiểu một test readback có commit và đối chiếu key/backend, sau đó mới kiểm tra prompt/model.

---

## 18. Bài thực hành có hướng dẫn

### Bài A — Tái hiện lỗi restart với InMemory

1. Dựng `MessageWindowChatMemory` với `InMemoryChatMemoryRepository`.
2. Dùng key `fixture-A` ghi một UserMessage giả.
3. Đọc lại trong cùng JVM và xác minh thấy marker.
4. Tạo repository **mới** và xác minh rỗng.
5. Giải thích vì sao bước 4 chỉ mô phỏng chứ chưa phải test restart hai JVM.
6. Đề xuất test integration có app process A/B và backend bền.

**Đạt khi:** Phân biệt rõ RAM lifecycle với dữ liệu bền.

### Bài B — Sửa lỗi sinh conversation ID

1. Dựng một service lỗi tạo UUID mới mỗi lần chat.
2. Gửi hai câu với cùng public conversation ID.
3. Ghi nhận internal key do service chọn trong test fixture.
4. Sửa để mapping key được tạo khi conversation ra đời và lưu bền.
5. Gửi lại hai câu và kiểm tra cùng key.
6. Thêm test actor B không được đọc conversation của A.

**Đạt khi:** Không có ID mới trên mỗi message, không dùng ID chung cho các user, và có ACL.

### Bài C — Cấu hình PostgreSQL Chat Memory

1. Tạo PostgreSQL test riêng, schema phù hợp version.
2. Cài `spring-ai-starter-model-chat-memory-repository-jdbc` cùng driver.
3. Cấu hình datasource và schema init theo môi trường.
4. Assert runtime `ChatMemoryRepository` là JDBC.
5. Ghi User/Assistant message giả, xác minh readback.
6. Dừng JVM, khởi động instance mới với cùng DB.
7. Đọc lại đúng key, so sánh role/thứ tự.

**Đạt khi:** Chứng minh history tồn tại qua một **vòng đời JVM thật**.

### Bài D — Chuyển replica với Kubernetes hoặc hai process

1. Khởi động A/B cùng database.
2. Ghi từ A, đọc từ B sau commit.
3. Ghi tiếp từ B, đọc từ A.
4. Cố ý chỉnh B sang DB/schema khác để kiểm tra test báo sai backend.
5. Trả config đúng và lặp lại test.
6. Thử hai write đồng thời, giải thích vì sao cần concurrency policy.

**Đạt khi:** Không dựa vào sticky session, không trộn key, có bằng chứng cross-instance readback.

### Bài E — Chẩn đoán window/TTL

1. Đặt `maxMessages(6)`, gửi nhiều lượt ngắn.
2. So sánh tổng lượt đã diễn ra với số message còn trong window.
3. Thử Redis/Session TTL giả lập trong môi trường test.
4. Kiểm tra khác biệt giữa eviction, expiration và explicit delete.
5. Không gọi message bị evict là “đã mất khỏi mọi kho”.

**Đạt khi:** Phân biệt policy đúng với lỗi lưu trữ.

### Bài F — Migration từ Chat Memory sang Session Memory

1. Dùng dữ liệu giả trong `SPRING_AI_CHAT_MEMORY`.
2. Đổi ứng dụng test sang `spring-ai-starter-model-session-jdbc`.
3. Xác nhận các bảng `AI_SESSION`/`AI_SESSION_EVENT` là kho riêng.
4. Lập kế hoạch chuyển messages đã được phép sang event log đúng role/thứ tự.
5. Kiểm tra session/active view, không copy raw rows mù quáng.
6. Viết test không lẫn tenant và test không mất dữ liệu khi restart.

**Đạt khi:** Không nghĩ đổi starter sẽ tự đọc bảng Chat Memory cũ.

### Bài G — Sự cố streaming và write lỗi

1. Dùng fake streaming model phát hai chunks rồi cancel hoặc lỗi.
2. Đo terminal signal, memory write outcome và readback.
3. Cho DB fail đúng thời điểm save, không bắt exception rồi giả success.
4. Thử retry an toàn với request ID.
5. Kiểm tra transcript/Session policy cho partial response.

**Đạt khi:** Phân biệt text UI đã thấy với AssistantMessage đã commit.

---

## 19. Những hiểu lầm cần tránh

**“Dùng MessageWindowChatMemory tức là đã có persistence.”** Không. Độ bền phụ thuộc repository của nó.

**“Thêm starter JDBC vào Maven là đã dùng JDBC.”** Chưa chắc. Auto-configuration, custom bean và runtime DataSource quyết định.

**“H2 là SQL database nên không thể mất sau restart.”** H2 `mem` nằm trong process; H2 `file` cần đường lưu bền.

**“Tăng số replica để history đáng tin hơn.”** Với repository per-process, tăng replica có thể làm lỗi dễ xuất hiện hơn.

**“Sticky session giải quyết hoàn toàn.”** Không. Nó không bảo vệ khi instance bị thay hoặc user được route sang pod khác.

**“Bot quên tức bảng đã trống.”** Có thể sai key, window, TTL, sai bean, API không gắn Advisor hoặc model không dùng thông tin.

**“SQL query thấy hàng tức user được phép đọc hàng đó.”** Không. Admin chẩn đoán phải kiểm tra ACL, không dùng trực tiếp internal key của người khác.

**“Một HTTP 200 chứng minh đã lưu memory.”** Không. Write sau model hoặc streaming callback có thể lỗi.

**“Nâng Spring AI là tự chuyển dữ liệu memory.”** Không. Session 2.1 và Chat Memory cũ dùng bảng và contract khác.

**“Compaction làm mất Session event log.”** Không. Nó thay đổi active view nhưng không tự xóa các event đã ghi.

**“MessageWindowChatMemory giữ đầy đủ tool workflow.”** Không. Repository JDBC cũ có giới hạn typed tool messages.

**“Dùng Redis chung thì luôn bền.”** Redis cần TTL, eviction, persistence/managed durability đúng.

**“Có thể sửa nhanh bằng DROP/CREATE bảng.”** Đây có thể phá dữ liệu còn tốt; cần backup, migration và nguyên nhân rõ ràng.

---

## 20. Checklist vận hành và nghiệm thu

- [ ] Có phân biệt “DB mất dữ liệu”, “lookup sai key” và “active view không chứa”.
- [ ] Runtime bean `ChatMemoryRepository` hoặc `SessionRepository` đúng backend dự kiến.
- [ ] Không dùng `InMemoryChatMemoryRepository` ở môi trường yêu cầu persistence.
- [ ] Không có một custom bean in-memory vô tình override auto-config JDBC.
- [ ] `ChatClient` thực sự gắn Memory/Session Advisor trên mọi code path cần history.
- [ ] Mỗi conversation có ID ổn định được tạo khi bắt đầu hội thoại và lưu mapping bền.
- [ ] Mỗi ID được kiểm tra owner/tenant/quyền trước khi đọc/ghi.
- [ ] Không có ID mặc định chung hoặc sinh UUID cho mỗi message.
- [ ] Tất cả replica trỏ cùng backend/schema/namespace dự kiến.
- [ ] Hạ tầng DB có storage bền, backup và restore test.
- [ ] Database schema đúng version; migration từ 1.x → 2.0 có `sequence_id`.
- [ ] JDBC schema init không thay migration production.
- [ ] Đã kiểm tra readback sau commit trên key giả trước khi restart.
- [ ] Đã kiểm tra readback qua **hai JVM/replica độc lập**.
- [ ] Đã thử database fail/timeout và không trả “đã lưu” giả.
- [ ] Window size, turn eviction, TTL, Session compaction/active view được hiểu đúng.
- [ ] Nếu cần full transcript, có kho đáp ứng ngoài MessageWindowChatMemory.
- [ ] Session Memory JDBC dùng bảng đúng và migration từ Chat Memory cũ có kiểm chứng.
- [ ] Tool messages được lưu trong kho phù hợp nếu nghiệp vụ cần audit.
- [ ] Concurrent writes/retry được kiểm soát bằng version/idempotency/queue khi cần.
- [ ] Có metric backend/read/write outcome, không log raw messages.
- [ ] Log và tracing không lộ secret, prompt hoặc conversation key ngoài quyền.
- [ ] Quy trình xóa/tombstone/retention không bị bypass vì người dùng báo “bot quên”.
- [ ] Có runbook và tests regression được thực thi sau thay dependency/deployment.


## 21. Câu hỏi tự đánh giá

1. Vì sao `InMemoryChatMemoryRepository` có thể hoạt động cả ngày nhưng mất dữ liệu khi restart một JVM?
2. Hai `ChatMemory` instances dùng chung một in-memory repository object có chứng minh khả năng chia sẻ giữa hai pod không?
3. Tại sao một conversation ID mới sau restart có thể làm bot quên dù database vẫn còn messages?
4. `MessageWindowChatMemory` có mặc định lưu JDBC hay không?
5. Cần kiểm tra những bean/config nào khi đã thêm JDBC starter mà vẫn thấy in-memory?
6. `spring.ai.chat.memory.repository.jdbc.initialize-schema=embedded` có tự tạo bảng PostgreSQL không?
7. Vì sao production nên quản lý schema qua Flyway/Liquibase thay vì tự bật `always` tùy tiện?
8. `SPRING_AI_CHAT_MEMORY` và `AI_SESSION_EVENT` thuộc cùng một repository hay không?
9. Vì sao nâng từ Spring AI 1.x sang 2.0 có thể gây lỗi cột `sequence_id`?
10. Vì sao chuyển sang Session Advisors không tự đọc toàn bộ lịch sử Chat Memory cũ?
11. H2 `mem` và H2 `file` khác nhau ở độ bền nào?
12. Vì sao H2 file ở container ephemeral vẫn có nguy cơ mất khi pod thay?
13. Sticky sessions có phải giải pháp persistence khi scale lên nhiều replicas không?
14. Cần đối chiếu gì giữa hai pods trước khi tuyên bố JDBC repository bị lỗi?
15. Vì sao `maxMessages(10)` không có nghĩa database phải nhớ toàn bộ mọi lượt đã từng diễn ra?
16. Session compaction có xóa các event cũ khỏi full event log không?
17. TTL khác giới hạn message và khác explicit delete thế nào?
18. Lúc AssistantMessage có tool calls không hiện lại trong JDBC Chat Memory cũ, nên kiểm tra điều gì?
19. Tại sao response HTTP thành công không bảo đảm write của memory đã commit?
20. Vì sao query SQL thấy row dưới một conversation ID không tự cho người debug quyền đọc nội dung của user đó?
21. `ChatMemoryRepository.saveAll` có thể liên quan lost update khi hai request cùng conversation chạy song song ra sao?
22. Hai bước kiểm thử nào phải tách biệt để biết repository bền và ChatClient thật sự dùng history?
23. Một integration test restart hợp lệ cần tách vòng đời những thành phần nào?
24. Nếu người dùng đã yêu cầu xóa conversation hợp lệ, có nên restore từ backup chỉ vì một câu báo “bot quên” không?
25. Khi gặp lỗi “lúc nhớ lúc quên” trên Kubernetes, bước xác minh đầu tiên nào ít rủi ro và giàu thông tin?

**Gợi ý đối chiếu:** (1) ConcurrentHashMap thuộc heap process; (2) không; (3) lookup sai key; (4) không, tùy repository; (5) ChatMemoryRepository bean, ChatMemory builder, ChatClient Advisor, datasource/profile; (6) không; (7) migration có version và an toàn dữ liệu; (8) không; (9) schema mới yêu cầu backfill; (10) bảng và event model khác; (11) mem mất theo process, file phụ thuộc lưu trữ; (12) volume không bền; (13) không; (14) backend, schema, key, build/config; (15) window eviction; (16) không; (17) thời gian hết hạn/số message/xóa có chủ đích; (18) giới hạn lưu tool message của repo cũ; (19) write có thể lỗi/cancel; (20) ACL riêng; (21) replace-all từ snapshot khác nhau; (22) readback repository và kiểm tra Advisor trong ChatClient; (23) JVM A/B độc lập, giữ DB cùng vòng đời cho phép thử app restart; (24) không, tôn trọng policy; (25) runtime repository implementation và backend/key bằng fixture có quyền.

---

## 22. Nguồn tham khảo chính thức

Đọc tài liệu theo đúng version Spring AI/Spring Boot được resolve trong build của dự án:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): default in-memory repository, `MessageWindowChatMemory`, JDBC/Redis repositories, conversation ID bắt buộc, tool-message limitations và migration sang Session.
- [Spring AI — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách cấu hình `MessageChatMemoryAdvisor` và truyền conversation ID theo request.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): vị trí Advisor trong chain, call/stream behavior và observability.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): cột `sequence_id`, migration JDBC Chat Memory và thay đổi default conversation ID.
- [Spring AI — JDBC Chat Memory Repository Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/repository/jdbc/JdbcChatMemoryRepository.html): `findByConversationId`, `saveAll`, `deleteByConversationId` và repository contract.
- [Spring AI — ChatMemoryRepository Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): `saveAll` thay thế messages của conversation.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): SessionService, append-only events, in-memory vs JDBC, active view và compaction.
- [Spring AI — Session JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): starter JDBC, `AI_SESSION`/`AI_SESSION_INDEX`/`AI_SESSION_EVENT`, schema initialization và indexed attributes.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, session ID, tool rounds và active view.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics và traces cho ChatClient/Advisor/model/Vector Store.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property precedence, profiles, environment variables.
- [Spring Boot — SQL Database Initialization](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html): schema initialization và Flyway/Liquibase.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): chạy integration test với backend độc lập có vòng đời kiểm soát.

### Ghi nhớ trọng tâm

**Mất lịch sử sau restart hoặc chuyển replica phải được chẩn đoán ở cả ba tầng: backend lưu trữ, khóa hội thoại và ngữ cảnh thực sự được đưa vào prompt.** `InMemoryChatMemoryRepository` không tồn tại qua restart hay chia sẻ giữa JVM; JDBC/Session repository có thể bền nếu datasource/schema/storage và mapping ID đúng. Ngược lại, một database còn đủ hàng vẫn có thể cho cảm giác “quên” vì sai key, thiếu Advisor, window eviction, TTL, compaction, tool-message limitations hoặc write chưa commit. Hãy kiểm chứng bằng **readback sau commit và phép thử trên hai vòng đời ứng dụng**, không bằng suy đoán từ câu trả lời model, và luôn tôn trọng phân quyền cùng yêu cầu xóa dữ liệu.
