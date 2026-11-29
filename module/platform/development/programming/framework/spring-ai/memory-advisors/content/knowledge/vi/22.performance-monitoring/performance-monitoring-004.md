# Tối ưu chỉ mục, kết nối và truy vấn theo mã hội thoại

## 1. Mục tiêu bài học

Một chatbot nhiều người dùng có thể trả lời chậm dù mô hình ngôn ngữ vẫn hoạt động bình thường. Trước mỗi lượt, ứng dụng cần nạp lịch sử thuộc đúng `conversationId`; sau khi có phản hồi, ứng dụng ghi lại message. Khi số conversation tăng, việc **tìm theo mã hội thoại**, **giữ đúng thứ tự message** và **quản lý kết nối backend** có thể trở thành nút thắt về độ trễ, chi phí và tính nhất quán.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **Hiệu năng và giám sát**, bài này tập trung vào tối ưu ba lớp: **chỉ mục**, **kết nối** và **truy vấn theo mã hội thoại**. Bạn sẽ học:

1. Phân tách latency của `ChatMemoryRepository` khỏi latency của LLM, RAG, tool và HTTP.
2. Hiểu chỉ mục JDBC `(conversation_id, sequence_id)`, đọc `EXPLAIN` và tránh tạo index trùng.
3. Cấu hình HikariCP cho workload nhiều pod; phân biệt pool wait với query execution time.
4. Chọn chiến lược truy vấn và kích thước cửa sổ không làm sai role, thứ tự hoặc ranh giới lượt.
5. So sánh index/TTL của Redis, MongoDB, Neo4j, Cassandra và bộ lọc metadata của Vector Store.
6. Dùng Micrometer để quan sát read/write latency mà không ghi nội dung nhạy cảm hoặc tạo metric có cardinality quá cao.
7. Lập benchmark, xác định SLO, phát hiện lost update và đánh giá hướng nâng cấp Session Memory.

**Lưu ý phiên bản:** `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` áp dụng cho nhánh Spring AI 1.1.x/2.0.x; từ **Spring AI 2.1.0** chúng bị đánh dấu *deprecated*, dự kiến bỏ ở 3.0.0. Dự án mới nên ưu tiên **Session Memory 2.1.0+**. Bài vẫn trình bày JDBC Chat Memory vì nhiều hệ thống đang dùng nó, đồng thời phân biệt rõ schema của Session JDBC ở phần cuối.

## 2. Truy vấn memory nằm ở đâu trong một lượt ChatClient?

```mermaid
sequenceDiagram
    participant U as User
    participant C as ChatClient
    participant A as Memory Advisor
    participant R as ChatMemoryRepository
    participant M as ChatModel
    U->>C: Question + conversationId hợp lệ
    C->>A: Request
    A->>R: findByConversationId(id)
    R-->>A: Messages theo thứ tự
    A->>M: Prompt + history
    M-->>A: Assistant response
    A->>R: saveAll(id, snapshot mới)
    R-->>A: Commit hoặc lỗi
    A-->>C: Response
    C-->>U: Answer
```

Đây là **mô hình khái niệm**, không ấn định mọi bước ghi ở cùng thời điểm cho mọi phiên bản, tool loop hay streaming. `MessageWindowChatMemory` cũ có thể thực hiện thêm một lần đọc khi xử lý `add`, vì nó cần lấy snapshot hiện có trước khi cắt cửa sổ và ghi lại.

| Công đoạn | Triệu chứng chậm | Cách đo phù hợp |
| --- | --- | --- |
| Kiểm tra quyền conversation | Query mapping user–conversation bị scan | DB plan của bảng mapping, timer authorization |
| Đọc history | Thiếu index, nhiều row, deserialize text lớn | Repository read P50/P95/P99, rows/bytes |
| Chờ kết nối | Pool hết connection, có request pending | Hikari pending/acquire/timeout |
| Dựng prompt | Nhiều message, token quá lớn | Message count, token estimator, CPU |
| ChatModel | Provider/model chậm, nhiều model rounds | Model latency, token usage, tool-call count |
| Ghi history | Snapshot lớn, delete/insert nhiều row hoặc lock contention | Repository write P95, transaction/lock wait |
| Vector/RAG | Embedding, ANN, filter metadata không phù hợp | Vector search latency và retrieval recall |

**Không tối ưu theo HTTP latency tổng rồi đoán database chậm.** Nếu mô hình mất 2 giây và repository đọc 5 ms, thay backend lưu trữ có thể không cải thiện trải nghiệm. Ngược lại, nếu Hikari chờ connection 800 ms trước khi đọc history, việc nâng model có thể không giúp gì.

## 3. Hợp đồng truy vấn theo `conversationId`

`ChatMemoryRepository` của API cũ có bốn thao tác:

```java
List<Message> history =
        repository.findByConversationId(conversationId);

repository.saveAll(conversationId, messages);
repository.deleteByConversationId(conversationId);

List<String> ids = repository.findConversationIds();
```

`saveAll` **thay toàn bộ snapshot message của conversation**, không phải append một message. `findByConversationId` cần trả các message thuộc **đúng ID**, theo đúng thứ tự hội thoại. Không nên gọi `findConversationIds()` rồi lọc thủ công từng ID chỉ để nạp lịch sử một conversation: thao tác liệt kê có thể đắt khi dữ liệu lớn.

Mẫu SQL biểu diễn một lần đọc của JDBC Chat Memory (SQL thực tùy database dialect):

```sql
SELECT *
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = :conversation_id
ORDER BY sequence_id ASC;
```

Dùng **bind parameter** từ `JdbcTemplate`/prepared statement thay vì nối chuỗi trực tiếp từ HTTP request. Không cần quét toàn bộ bảng để tìm một ID; và không nên dùng similarity search nếu yêu cầu chỉ là **khôi phục lịch sử chính xác**.

### Tại sao khóa chỉ mục phải chứa cả ID và thứ tự?

Một B-tree index ghép `(conversation_id, sequence_id)` phù hợp với:

```text
WHERE conversation_id = 'C42'
ORDER BY sequence_id ASC

Định vị các bản ghi của C42
   -> duyệt theo sequence_id tăng
   -> trả message từ cũ đến mới
```

Chỉ index `sequence_id` thường không giúp định vị một conversation cụ thể trong hàng triệu message. Chỉ index `conversation_id` có thể vẫn cần sort kết quả. Tính hiệu quả thực tế phụ thuộc độ chọn lọc của ID, số row, thống kê database và kích thước trang dữ liệu.

**Spring AI JDBC Chat Memory từ 2.0 đã có index ghép** tên `SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX`. Đừng thêm index trùng trên cùng cặp cột chỉ vì thấy truy vấn trên. Index mới làm tăng disk, write amplification và thời gian bảo trì.

## 4. JDBC: xác minh schema và index thay vì đoán

`JdbcChatMemoryRepository` hỗ trợ nhiều database bằng dialect riêng. Kể từ Spring AI **2.0**, cột `sequence_id` được thêm vào bảng `SPRING_AI_CHAT_MEMORY` để sắp message ổn định; cột `timestamp` vẫn được giữ để biết thời điểm tạo message. Trước đó một số database không có độ phân giải timestamp đủ nhỏ để xác định thứ tự nhiều message cùng giây.

Trên **PostgreSQL trong môi trường thử**, kiểm tra index hiện có:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = current_schema()
  AND lower(tablename) = 'spring_ai_chat_memory'
ORDER BY indexname;
```

Nếu bảng thuộc schema khác, thay `current_schema()` bằng schema thực tế. Kết quả kỳ vọng có index theo `conversation_id` và `sequence_id`. Với schema cũ tạo từ Spring AI 1.x, cần migration cột/index trước khi chạy phiên bản mới; không cho rằng application starter sẽ tự nâng bảng production.

### Ví dụ migration PostgreSQL theo upgrade notes Spring AI 2.0

```sql
-- Chỉ dùng cho schema CŨ đã được kiểm kê, backup và phê duyệt.
ALTER TABLE SPRING_AI_CHAT_MEMORY ADD COLUMN sequence_id BIGINT;

WITH ordered AS (
    SELECT ctid,
           ROW_NUMBER() OVER (
               PARTITION BY conversation_id
               ORDER BY "timestamp"
           ) - 1 AS seq
    FROM SPRING_AI_CHAT_MEMORY
)
UPDATE SPRING_AI_CHAT_MEMORY AS m
SET sequence_id = o.seq
FROM ordered AS o
WHERE m.ctid = o.ctid;

ALTER TABLE SPRING_AI_CHAT_MEMORY
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY (conversation_id, sequence_id);
```

**Đây không phải script chạy lặp lại hoặc áp dụng nguyên xi cho mọi database.** Phải kiểm tra cột/index đã tồn tại chưa, tình trạng timestamp trùng nhau, khối lượng DDL/backfill và yêu cầu rollback. Với bảng rất lớn, kế hoạch tạo index online/concurrently phải được lựa chọn theo DB và tải thực tế.

Nếu tổ chức dùng Flyway/Liquibase, ví dụ cấu hình:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`initialize-schema: never` có nghĩa Spring AI **không tự tạo schema**; migration phải chạy trước. Mặc định `embedded` chỉ tự khởi tạo trên loại database nhúng phù hợp.

## 5. Đọc `EXPLAIN` và kiểm tra truy vấn thực

Với dữ liệu thử đại diện, dùng PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = 'lab-conversation-042'
ORDER BY sequence_id ASC;
```

Đọc những tín hiệu chính:

- `Index Scan`/`Bitmap Scan`/`Seq Scan`: planner thực sự đã chọn cách truy cập nào?
- `actual rows` so với estimated rows: dữ liệu và thống kê có đúng phân bố không?
- `Buffers: shared hit/read`: bao nhiêu dữ liệu có trong cache và phải đọc từ storage?
- `Sort` và thời gian sort: index có giúp giữ thứ tự hay không?
- `actual time`: có khác biệt giữa conversation ít message và một conversation “hot” rất lớn không?

**Không coi mọi `Seq Scan` là lỗi**: với bảng nhỏ, sequential scan có thể tối ưu. Cần đo trên tập dữ liệu có đủ số conversation/row và xem query plan trước–sau thay đổi, không ép `Index Scan` bằng mọi giá.

`EXPLAIN ANALYZE` **thực thi truy vấn**; chỉ chạy ở môi trường được phép đo. Không lấy dữ liệu người dùng thật để trình diễn, và không chạy thử `DELETE/UPDATE` trên production bằng `EXPLAIN ANALYZE` khi chưa có quy trình kiểm soát.

### Lỗi `LIMIT` rất dễ làm mất ngữ cảnh

Ví dụ **sai về ngữ nghĩa khi muốn recent window**:

```sql
SELECT *
FROM SPRING_AI_CHAT_MEMORY
WHERE conversation_id = :id
ORDER BY sequence_id ASC
LIMIT 10;
```

Query này trả **10 message cũ nhất**, không phải 10 message mới nhất. Nếu tự xây repository read-only tối ưu recent, có thể chọn `ORDER BY sequence_id DESC LIMIT n` rồi sắp lại ascending **trước khi dựng prompt**. Nhưng còn phải giữ `SystemMessage`, ranh giới lượt và tool-call/tool-result; không thay SQL của repository tích hợp mà bỏ qua contract.

## 6. Chỉ mục không giải quyết chi phí ghi snapshot

`MessageWindowChatMemory` không chỉ đọc rồi append một row. Nó quản lý cửa sổ bằng logic:

```text
old = repository.findByConversationId(id)
next = addAndTrimByWindow(old, newMessages)
repository.saveAll(id, next)
```

`addAndTrimByWindow` là **pseudocode**. Vì `saveAll` thay snapshot, việc ghi có thể serialize và lưu lại nhiều message cũ. Với một số JDBC dialect, việc thay snapshot gây thêm delete/insert, transaction log và index updates.

| Thiết kế | Rủi ro hiệu năng | Biện pháp |
| --- | --- | --- |
| `maxMessages` quá lớn | Nhiều row/bytes đọc và ghi lặp, prompt tokens tăng | Dùng cửa sổ phù hợp; tách transcript đầy đủ |
| Message chứa tool JSON rất dài | I/O, serialize/deserialize và token tăng | Giới hạn payload, lưu nguồn nghiệp vụ riêng |
| Cùng conversation có quá nhiều ghi song song | Lock contention, last-writer-wins | Tuần tự hóa theo conversation hoặc version/CAS |
| Một controller đọc history, advisor cũng đọc | I/O nhân đôi, có thể hai snapshot khác nhau | Đo trực tiếp tại SPI; tránh đọc lặp không cần thiết |
| Tự sửa `saveAll` thành append | Snapshot trùng message sau mỗi lượt | Giữ đúng contract hoặc chuyển sang Session event log |
| Chỉ nhớ vài message nhưng muốn audit đầy đủ | Memory window đã loại message gốc | Lưu audit/transcript riêng hoặc Session Memory |

**`maxMessages(10)` không phải giới hạn 10 lượt hoặc 10.000 token.** Một message dài cũng có thể vượt ngân sách model. Tối ưu database phải đi cùng kiểm soát token và số lượng dữ liệu đưa vào prompt.

## 7. Connection pool cho JDBC: đừng tăng vô hạn

Với Spring Boot, HikariCP thường được lựa chọn khi có dependency tương ứng. `JdbcChatMemoryRepository` dùng `DataSource`; pool cấp connection cho các thao tác I/O database.

Ví dụ cấu hình **minh họa, không phải giá trị tối ưu sẵn cho mọi môi trường**:

```yaml
spring:
  datasource:
    hikari:
      pool-name: chat-memory-pool
      maximum-pool-size: 12
      minimum-idle: 4
      connection-timeout: 3000
      max-lifetime: 1800000
  ai:
    chat:
      memory:
        repository:
          jdbc:
            initialize-schema: never
```

`connection-timeout` và `max-lifetime` của Hikari tính bằng **mili giây**. Tài khoản, password, JDBC URL nên được cấp từ cấu hình bảo mật bên ngoài; không hard-code credentials trong tài liệu, source hoặc log.

### Tính tổng connection của toàn bộ cluster

```text
potentialAppConnections
    = podCount × maximumPoolSizePerPod

databaseConnectionBudget
    >= potentialAppConnections
       + batchJobs
       + otherServices
       + admin/backup reserves
```

Ví dụ 4 pod, mỗi pod có `maximum-pool-size=12`, ứng dụng có thể mở tối đa **48 connection**. Nếu DB có 60 connection trống sau dự phòng, tăng lên 50/pod sẽ đẩy nhu cầu lên 200 và làm tình trạng chậm/timeout tệ hơn.

**Không giữ một DB transaction hoặc row lock xuyên thời gian chờ LLM nhiều giây** chỉ để quản lý memory. Kết nối nên được trả về pool sau thao tác database ngắn; tránh phương án chống race khiến connection bị giữ khi đang chờ model/provider.

### Đo đúng triệu chứng

Spring Boot Actuator/Micrometer có các nhóm metric `jdbc.connections.*` và `hikaricp.*` khi `DataSource`/pool được hỗ trợ:

| Metric | Câu hỏi trả lời |
| --- | --- |
| `jdbc.connections.active` | Bao nhiêu connection đang được mượn? |
| `jdbc.connections.idle` | Bao nhiêu connection còn rảnh? |
| `jdbc.connections.max` | Pool tối đa bao nhiêu? |
| `hikaricp.connections.pending` | Có bao nhiêu thread/request đang chờ connection? |
| `hikaricp.connections.acquire` | Lấy connection mất bao lâu? |
| `hikaricp.connections.timeout` | Có bao nhiêu lần chờ pool quá hạn? |

Tên, tag và đơn vị có thể khác theo Spring Boot/Hikari/Micrometer; kiểm tra thực tế ở `/actuator/metrics` trước khi đặt dashboard. Nếu pending tăng nhưng DB CPU cao và truy vấn scan chậm, **tối ưu SQL/index trước**, rồi mới cân nhắc kích thước pool. Nếu connection idle nhiều nhưng ChatClient tổng chậm, rất có thể nút thắt là ChatModel hoặc tool.

## 8. Gắn Micrometer vào ChatMemoryRepository

Để có số liệu độc lập với LLM, có thể bọc `ChatMemoryRepository` bằng một decorator ghi thời gian từng thao tác, **không ghi nội dung hoặc mã hội thoại làm metric tag**.

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

### Ví dụ Java: đo read/save/delete/list

```java
package com.example.memorymonitoring;

import java.util.List;
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class TimedChatMemoryRepository
        implements ChatMemoryRepository {

    private final ChatMemoryRepository delegate;
    private final MeterRegistry registry;
    private final String storeType;

    public TimedChatMemoryRepository(
            ChatMemoryRepository delegate,
            MeterRegistry registry,
            String storeType) {
        this.delegate = delegate;
        this.registry = registry;
        this.storeType = storeType;
    }

    private <T> T measured(String operation, Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";
        try {
            return action.get();
        }
        catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("app.chat.memory.repository")
                    .description("Chat memory repository I/O duration")
                    .tag("operation", operation)
                    .tag("store", storeType)
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }

    @Override
    public List<Message> findByConversationId(String id) {
        return measured("read",
                () -> delegate.findByConversationId(id));
    }

    @Override
    public void saveAll(String id, List<Message> messages) {
        measured("save", () -> {
            delegate.saveAll(id, messages);
            return null;
        });
    }

    @Override
    public void deleteByConversationId(String id) {
        measured("delete", () -> {
            delegate.deleteByConversationId(id);
            return null;
        });
    }

    @Override
    public List<String> findConversationIds() {
        return measured("list_ids", delegate::findConversationIds);
    }
}
```

`storeType` chỉ chứa giá trị hữu hạn như `jdbc`, `redis`, `neo4j` hoặc `inmemory`. **Không gắn `conversationId`, user ID, raw SQL, prompt hoặc message text thành metric tag**: vừa lộ dữ liệu, vừa làm tăng cardinality rất lớn.

Đây là **decorator ứng dụng**; khi cấu hình Spring Boot cần tạo đúng một bean `ChatMemoryRepository` được `MessageWindowChatMemory` sử dụng, không khai báo đồng thời một repository auto-configured và một wrapper không có qualifier rồi gây ambiguous bean hoặc vòng phụ thuộc. Nếu runtime đã có instrumentation phù hợp thì có thể dùng nó thay vì bọc thêm.

Để đo số message một lần đọc (không log text):

```java
List<Message> loaded = repository.findByConversationId(memoryKey);

io.micrometer.core.instrument.DistributionSummary
        .builder("app.chat.memory.messages.read")
        .description("Messages returned per repository read")
        .register(registry)
        .record(loaded.size());
```

`Timer` quanh repository đo cả chờ pool, query và deserialize. Cần phối hợp với SQL metrics/query plan để biết yếu tố nào gây chậm; một timer tổng không tự chỉ ra root cause.

## 9. Truy vấn an toàn theo mã hội thoại: khóa dữ liệu và quyền

`conversationId` là **khóa phân vùng**, không phải một access token. Tối ưu truy vấn không được bỏ bước kiểm tra người gọi có quyền đọc conversation đó.

```mermaid
flowchart TD
    R["Request + publicConversationId"] --> A["Xác thực tenant và subject"]
    A --> O["Kiểm tra owner trong bảng nghiệp vụ"]
    O --> K["memoryKey nội bộ"]
    K --> M["ChatMemory.get(memoryKey)"]
    M --> C["ChatClient + Memory Advisor"]
```

Bảng mapping sau là **thiết kế của ứng dụng**, không phải bảng có sẵn trong Spring AI:

```sql
CREATE TABLE app_conversation_registry (
    tenant_id VARCHAR(80) NOT NULL,
    owner_subject VARCHAR(160) NOT NULL,
    public_id VARCHAR(80) NOT NULL,
    memory_key VARCHAR(160) NOT NULL UNIQUE,
    PRIMARY KEY (tenant_id, owner_subject, public_id)
);
```

Truy vấn server-side có thể dùng primary key:

```sql
SELECT memory_key
FROM app_conversation_registry
WHERE tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject
  AND public_id = :requested_id;
```

`trusted_tenant`/`trusted_subject` lấy từ authentication trên server; `requested_id` do client gửi **không tự chứng minh quyền sở hữu**. Khi có memory key duy nhất, repository stock chỉ cần query `conversation_id = memoryKey`. Không thêm điều kiện `tenant_id` trực tiếp vào `SPRING_AI_CHAT_MEMORY` nếu schema gốc **không có cột đó**.

Đối với các thao tác list/export/delete/reset, vẫn phải tra quyền riêng. Không truy vấn toàn bộ `findConversationIds()` rồi lọc quyền ở client.

## 10. Cache: tối ưu sai dễ gây stale context hoặc lẫn người dùng

Một cache có thể giảm query latency nhưng phá correctness nếu không đồng bộ với `saveAll` và `deleteByConversationId`.

| “Tối ưu” dễ gây lỗi | Hậu quả | Cách đúng |
| --- | --- | --- |
| Cache theo `"default"` dùng chung | Rò rỉ lịch sử giữa người dùng | Key tách tenant/owner/conversation và đã xác thực |
| Cache lịch sử rất lâu | Lượt sau không thấy lượt vừa commit | Invalidate/update sau mỗi save/clear, hoặc không cache |
| Mỗi pod cache local không đồng bộ | Hai pod nhìn thấy hai snapshot khác nhau | Distributed invalidation hoặc không cache |
| Controller tự đọc history, advisor lại đọc | Hai lần I/O, có thể hai phiên bản history | Giảm đọc thừa, quan sát tại repository |
| `LIMIT 10` sau `ORDER BY ASC` | Nhận message cũ nhất, không phải mới nhất | Nếu custom read, chọn recent đúng và sắp lại role/turn |
| Thêm index trùng index có sẵn | Tăng chi phí ghi và disk | Xem catalog index, đo query plan trước |

Với một chatbot mà câu hỏi hiện tại thường phụ thuộc lời nhắn liền trước, **đọc chính xác từ repository có index tốt** đôi khi đơn giản và đáng tin hơn caching toàn bộ conversation. Nếu buộc phải cache, cần version và invalidation liên pod phù hợp.

## 11. Redis: index, TTL và giới hạn truy vấn

`RedisChatMemoryRepository` của Spring AI 2.x dùng **Redis Stack** (RedisJSON và Redis Query Engine), lưu message JSON và duy trì search index; không chỉ là một map `GET/SET`.

Ví dụ property:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          redis:
            index-name: chat-memory-idx
            key-prefix: chat-memory:
            time-to-live: 24h
            initialize-schema: true
            max-messages-per-conversation: 1000
```

Những điểm cần kiểm tra:

- Index có được tạo thành công, đúng prefix và metadata fields cần tìm không?
- Query theo `conversationId` có dùng index hiệu quả khi số message tăng?
- `max-messages-per-conversation` là **giới hạn đọc của repository**, không đồng nghĩa `MessageWindowChatMemory.maxMessages`.
- `time-to-live` làm dữ liệu hết hạn **theo thời gian**, khác cắt cửa sổ theo số message; không đặt TTL ngắn chỉ để giảm latency nếu sản phẩm yêu cầu giữ lịch sử.
- Redis eviction/persistence/HA và connection của Redis client phải được benchmark thật; latency thấp không tự bảo đảm durability.

`RedisChatMemoryRepository` và auto-config đã deprecated từ Spring AI 2.1.0. Trước khi đầu tư nhiều vào index của API cũ, cần đánh giá lộ trình Session Memory.

## 12. MongoDB, Neo4j và Cassandra: tối ưu theo backend

| Backend | Cơ chế / index liên quan | Điều cần chú ý |
| --- | --- | --- |
| **MongoDB** | Collection `ai_chat_memory`; `create-indices=true` tạo index cho `conversationId`/`timestamp` và TTL index khi cấu hình | Mặc định `create-indices=false`, chỉ đặt `ttl` không đủ nếu TTL index chưa tồn tại |
| **Neo4j** | Repository tự bảo đảm index theo conversation ID và message index; custom labels hợp lệ cũng được tạo index | Kiểm tra query plan với công cụ Neo4j, không tạo graph index trùng tùy tiện |
| **Cassandra** | Time-series schema; đọc message theo conversation và thứ tự thời gian; TTL | Thiết kế partition phù hợp, tránh scan toàn cluster, kiểm tra hot partitions/tombstones |
| **JDBC** | `(conversation_id, sequence_id)` và datasource pool | Thiếu schema migration, pool chờ hoặc snapshot lớn |

MongoDB ví dụ:

```yaml
spring:
  ai:
    chat:
      memory:
        repository:
          mongo:
            create-indices: true
            ttl: 30d
```

`create-indices=true` có thể thay đổi index/TTL khi startup; cần xem quy trình migration và ảnh hưởng production. Với MongoDB/Cassandra ở API Chat Memory cũ, **tool-call messages và ToolResponseMessage có thể bị lọc khi save**, vì vậy một benchmark chỉ báo “truy vấn nhanh” là chưa đủ.

Không dùng câu SQL `EXPLAIN (ANALYZE, BUFFERS)` của PostgreSQL cho Neo4j, MongoDB hay Cassandra; dùng profiler tương ứng và kiểm chứng cùng bộ dữ liệu giả.

## 13. Vector Store theo conversationId: metadata filter không phải B-tree Chat Memory

`VectorStoreChatMemoryAdvisor` truy xuất các `Document` gần nghĩa theo `conversationId` thay vì nạp danh sách `Message` theo thứ tự. Nó thường yêu cầu backend vector hỗ trợ filter metadata `conversationId`; một số hệ thống chỉ có thể filter field được khai báo hoặc index.

| Nhu cầu | Cơ chế thích hợp | Chú ý hiệu năng và bảo mật |
| --- | --- | --- |
| “Đọc lại câu vừa nói trong conversation X” | Chat Memory / Session Memory | Exact key và role/order |
| “Tìm sở thích đã nói từ lâu” | Semantic Vector Store | Embedding + metadata filter tenant/owner/conversation |
| “Tìm tài liệu hướng dẫn kỹ thuật” | RAG + Vector Store | Source/version/ACL + nearest-neighbor |
| “Lấy tiến độ học hiện tại” | API/DB nghiệp vụ | Query theo người dùng đã xác thực |

Ví dụ một pipeline semantic memory **do ứng dụng tự index**, có metadata tenant/owner:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> retrieveMyMemories(
        VectorStore store,
        String trustedTenant,
        String trustedOwner,
        String authorizedConversationId,
        String query) {

    var b = new FilterExpressionBuilder();
    var scope = b.and(
            b.and(
                    b.eq("tenantId", trustedTenant),
                    b.eq("ownerSubject", trustedOwner)),
            b.eq("conversationId", authorizedConversationId))
            .build();

    return store.similaritySearch(SearchRequest.builder()
            .query(query)
            .topK(4)
            .similarityThreshold(0.70d)
            .filterExpression(scope)
            .build());
}
```

`tenantId` và `ownerSubject` ở ví dụ này là **metadata ứng dụng tự gắn cho Document**, không mặc nhiên tồn tại trong những Document do `VectorStoreChatMemoryAdvisor` tích hợp tạo ra. Đừng bỏ filter rồi hy vọng mô hình không tiết lộ nội dung tenant khác. Đánh giá hiệu năng truy hồi phải đi kèm **recall, phân quyền và tính đúng nguồn**, không chỉ đo P95.

`topK(4)` giới hạn số Document trả về, **không** giới hạn token hoặc chi phí embedding. Mỗi Document vẫn có thể rất dài. Với mô hình lớn, chi phí và latency thường bị tác động bởi prompt tokens, kích thước index và bộ lọc metadata.

## 14. Benchmark đúng: số liệu, tải và tiêu chí chấp nhận

Một benchmark phải có dataset giả và quy tắc đo rõ ràng. Gợi ý tạo 10.000 conversation với các nhóm:

- Phần lớn có 4–20 message; một số conversation “hot” chứa 100–500 message.
- Payload ngắn 100–300 byte, vừa 2–4 KiB, dài 32–64 KiB.
- Hai tenant giả, nhiều conversation per user để kiểm thử isolation.
- Các request read-heavy, write-heavy, concurrent cùng ID và concurrent khác ID.
- Có thời gian warm-up; giữ cùng CPU/DB/pool/index khi so sánh.

| Workload thử | Tỷ lệ minh họa | Chỉ số cần ghi |
| --- | ---: | --- |
| Read by existing ID | 60% | P50/P95/P99, rows/bytes, plan |
| `saveAll` snapshot | 25% | Write P95, lock wait, I/O |
| Cold/new ID | 10% | First read, insert, cache |
| Delete/reset | 5% | Delete latency và tác động index |

**Tỷ lệ trên chỉ là ví dụ**, không phải phân bố thực tế của mọi chatbot. Tăng concurrency có kiểm soát (1, 10, 50, 100…), đo throughput thành công, error rate, pool wait và DB CPU/IOPS. Nếu tổng throughput khác nhau lớn, so p95 trực tiếp có thể gây hiểu lầm.

### Báo cáo giả định để luyện đọc, không phải benchmark thật

| Metric | Baseline giả định | Sau tối ưu giả định |
| --- | ---: | ---: |
| Repository read P95 | 85 ms | 19 ms |
| Repository write P95 | 115 ms | 79 ms |
| Hikari acquire P95 | 35 ms | 5 ms |
| DB CPU | 76% | 51% |
| Sai conversation/thiếu message | Không được phép | Không được phép |

Không tuyên bố “đã tăng tốc 4 lần” nếu không chứng minh truy vấn/số row/connection plan trên cùng tải, cùng dữ liệu và cùng môi trường. Việc tối ưu **không được đánh đổi phân quyền hoặc tính nhất quán**.

Một SLO thử như “repository read P95 dưới 30 ms” chỉ có ý nghĩa nếu đó là mục tiêu do tổ chức đặt cho workload/hạ tầng cụ thể. Theo dõi P99, write failure và số message mất/đảo thứ tự bên cạnh p95.

## 15. Concurrency: index nhanh không ngăn lost update

`MessageWindowChatMemory` trên API cũ thường thực hiện `findByConversationId → process → saveAll`. Hai request cùng ID có thể đọc snapshot cũ rồi ghi đè:

```text
S0 = [U0,A0]
Request R1 đọc S0        Request R2 đọc S0
R1 ghi S0+[U1,A1]        R2 ghi S0+[U2,A2]
=> Repository cuối có thể chỉ còn U2/A2.
```

Đây là **lost update**, không phải vấn đề thiếu index. Một transaction trong một `saveAll` không bao phủ cả quá trình đọc–gọi LLM–ghi. Pool lớn cũng không làm các lượt cùng conversation được tuần tự hóa.

Những hướng xử lý:

1. **Single-flight theo memory key**: một conversation chỉ có một turn xử lý, conversation khác có thể song song.
2. **Queue phân vùng theo key** cho nhiều pod; cần idempotency và xử lý retry.
3. **CAS/version ở tầng dữ liệu tùy chỉnh**: phát hiện snapshot lỗi thời, từ chối hoặc sinh lại trên lịch sử mới.
4. **Session Memory** theo event log, không ghi đè toàn snapshot, nhưng vẫn phải điều phối thứ tự turn nếu R2 phải biết R1.

Tránh giữ row lock/connection xuyên toàn bộ cuộc gọi LLM nhiều giây. Nếu dùng streaming, khóa quanh thao tác tạo `Flux` không đủ vì publisher bắt đầu xử lý khi subscriber đến.

## 16. Spring AI 2.1.0+: tối ưu truy vấn Session Memory

**Session Memory** lưu sự kiện trong event log **append-only**, dựng `active view` theo nhu cầu và dùng `SessionRepository`. JDBC Session Repository có schema khác Chat Memory cũ:

| Bảng | Mục đích |
| --- | --- |
| `AI_SESSION` | Session ID, thời gian tạo/hết hạn, metadata JSON và `event_version` |
| `AI_SESSION_EVENT` | Các event có `seq` do DB gán, kiểu event/message, nội dung và payload |
| `AI_SESSION_INDEX` | Metadata attributes được index, gồm principal name mặc định |

Chỉ mục quan trọng:

- `(session_id, seq)` phục vụ đọc event theo thứ tự và recent `lastN`.
- `(session_id, event_type, seq)` giúp tìm compaction boundary.
- `AI_SESSION_INDEX` hỗ trợ `findByMetadata` cho những thuộc tính đã khai báo index; không phải scan toàn bộ JSON.
- `event_version` được dùng khi `appendEvents(..., expectedVersion)`, tránh hai batch update boundary cùng trên một version.

Ví dụ cấu hình Session JDBC (đã có schema do migration quản lý):

```yaml
spring:
  ai:
    session:
      time-to-live: 60d
      repository:
        jdbc:
          initialize-schema: never
          indexed-attributes:
            - app.courseId
```

`app.courseId` là metadata **tự định nghĩa của ứng dụng**, chỉ cần index nếu thực sự có truy vấn theo field này và dữ liệu được phép. Spring AI tự index `SessionAttributes.PRINCIPAL_NAME`. Không khai báo index tất cả metadata khi không có nhu cầu.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String response = client.prompt()
        .user(question)
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`chatModel`, `sessionService` và `authorizedSessionId` phải được ứng dụng cấu hình và phân quyền. JDBC Session Repository có thể lấy window với `ORDER BY seq DESC LIMIT` và khôi phục trọn ranh giới lượt theo index, thay vì ghi đè snapshot như Chat Memory cũ.

**Không tự di chuyển dữ liệu bằng cách đổi tên `SPRING_AI_CHAT_MEMORY` thành `AI_SESSION_EVENT`.** Schema và semantics khác nhau; migration cần xuất dữ liệu, chuyển thành SessionEvents phù hợp, kiểm chứng và có rollback. Session Memory không tự bảo đảm authentication, không loại bỏ nhu cầu đo DB/pool latency.

## 17. Các lỗi thường gặp, test và bài tập

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Read chậm khi nhiều conversation | Index thiếu/sai, thống kê planner cũ | `pg_indexes`, `EXPLAIN`, row estimates |
| Message đảo thứ tự | Thiếu `sequence_id` hoặc truy vấn ORDER BY sai | Test thứ tự sau restart/migration |
| Hikari pending cao | Pool nhỏ, query chậm, transaction giữ connection | JDBC/DB metrics, lock duration |
| Tăng pool rồi DB CPU vọt | Quá nhiều query chạy song song | Tính pod × pool; tối ưu SQL trước |
| Mongo TTL không hoạt động | Chưa có TTL index | `create-indices` và index catalog |
| Redis trả thiếu message | TTL hoặc max-messages-per-conversation | Kiểm tra policy và số row thực |
| Neo4j scan chậm | Index/label khác query | Graph profiler và schema |
| Vector search chậm hoặc sai scope | Metadata filter/index không đúng | Kiểm tra filter ở backend trước LLM |
| Hai request thành công nhưng mất một lượt | Lost update `saveAll` | Test concurrent same ID, queue/CAS |
| Một user thấy history người khác | Dùng ID chung, cache sai, thiếu ACL | Test cross-tenant trước memory retrieval |

### Bài tập 1 — Kiểm tra index và query plan

Tạo bảng/test data từ đúng Spring AI BOM, kiểm tra index `(conversation_id, sequence_id)`. Chạy `EXPLAIN (ANALYZE, BUFFERS)` cho một ID ít message và một ID “hot”, ghi actual rows, buffers và thời gian. Giải thích vì sao `Seq Scan` đôi khi là quyết định hợp lý trên bảng nhỏ.

### Bài tập 2 — Tính connection pool nhiều pod

Có 5 pod, mỗi pod `maximum-pool-size=16`. Tính nhu cầu kết nối tối đa từ ứng dụng (80), thêm batch jobs và admin reserve. Đề xuất cách giảm pool wait bằng tối ưu query/index trước khi tăng pool.

### Bài tập 3 — Gắn metrics không có dữ liệu nhạy cảm

Bọc repository test bằng `TimedChatMemoryRepository`, gọi read/save/delete và giả lập một lỗi. Kiểm tra `operation`, `store`, `outcome` nhưng không có `conversationId`/user IDs trong metrics.

### Bài tập 4 — Thử bảo mật khi tối ưu cache

Tạo hai tenant có cùng public ID giả nhưng memory key nội bộ khác nhau. Cache/bộ lọc quyền phải không lẫn message; kiểm tra trực tiếp dữ liệu trước khi gọi LLM.

### Bài tập 5 — So sánh Chat Memory và Session Memory

Trên môi trường test, so `MessageWindowChatMemory.maxMessages(12)` với Session JDBC window/active view. Đo P95 truy vấn, số message/event đọc, dữ liệu sau restart, tool transcript và hành vi concurrent same ID. Đừng chỉ chọn giải pháp theo tốc độ mà bỏ qua correctness.

### Checklist go/no-go

- [ ] Schema và index đúng **phiên bản/dialect** đang chạy, không tạo index trùng.
- [ ] Truy vấn theo ID giữ đúng role/thứ tự và không quét toàn bộ conversation khác.
- [ ] Đã quan sát query plans trên dataset thử phù hợp, có số liệu P50/P95/P99.
- [ ] Pool được tính theo **tổng số pod**, có ngân sách kết nối DB dự phòng.
- [ ] Metrics tách repository, pool, model, RAG và tool.
- [ ] Không có metric labels chứa conversation ID, user ID hoặc nội dung nhạy cảm.
- [ ] Quyền sở hữu conversation được kiểm tra trước khi đọc/write/delete memory.
- [ ] TTL và metadata index của Redis/Mongo/Neo4j/Vector Store đã được kiểm chứng.
- [ ] Có test concurrency, restart, multi-pod và các message types cần thiết.
- [ ] Cửa sổ message/token không làm mất mạch hội thoại hoặc tăng chi phí vô hạn.
- [ ] Đã xem xét Session Memory và migration riêng nếu dùng Spring AI 2.1.0+.

## 18. Kết luận và tài liệu tham khảo

**Tối ưu bộ nhớ hội thoại không phải chỉ thêm index hoặc tăng kết nối.** Hiệu quả đến từ việc truy vấn theo **conversation ID đã phân quyền**, tận dụng **chỉ mục đúng cột lọc và thứ tự**, chọn pool theo **tổng tải của các instance**, đo rõ thời gian read/write và tránh các thay đổi làm mất lịch sử hoặc trộn dữ liệu người dùng. Với Spring AI 2.1.0+, Session Memory đưa ra event log và các index riêng; việc đo đạc, quản lý quyền và tính nhất quán vẫn là yêu cầu bắt buộc.

Tài liệu tham khảo chính thức:

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, repository, conversation ID và deprecation.
- [Spring AI — Chat Memory Repositories](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/integrations/stores/chat-memory-repositories.html): JDBC, Redis, MongoDB, Neo4j và Cassandra; schema/index/TTL.
- [Spring AI — Upgrading to 2.0](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): `sequence_id`, index theo `conversation_id` và migration.
- [Spring AI — JDBC Session Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): `AI_SESSION_EVENT`, `AI_SESSION_INDEX`, index theo `session_id` và `seq`.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, Session Advisors.
- [Spring Boot — SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): `DataSource`, connection pools và HikariCP.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `jdbc.connections` và `hikaricp`.
- [Spring AI — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filter, embedding và `similaritySearch`.
