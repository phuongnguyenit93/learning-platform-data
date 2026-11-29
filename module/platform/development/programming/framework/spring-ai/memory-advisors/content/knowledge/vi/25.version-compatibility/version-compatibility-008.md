# Lập kế hoạch chuyển dữ liệu và kiểm thử khi nâng cấp cơ chế bộ nhớ

> **Chương:** Tương thích phiên bản  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — học quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; thực hành lưu/truy xuất thông điệp, giới hạn cửa sổ ngữ cảnh, kết hợp bộ nhớ ngữ nghĩa với Vector Store, kiểm soát quyền riêng tư, chi phí và tính nhất quán.

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **nâng phiên bản thư viện**, **nâng schema của cùng repository** và **chuyển hẳn cơ chế bộ nhớ**; biết trường hợp nào cần di chuyển dữ liệu.
2. Lập bảng kiểm kê các nguồn: Chat Memory, transcript, Session event log, Vector Store, summary, metadata, khóa phân vùng và chính sách xóa.
3. Giải thích thay đổi `sequence_id` trong JDBC Chat Memory Spring AI 2.0, vì sao dữ liệu 1.x cần migration và vấn đề thứ tự khi timestamp trùng.
4. Lập phương án chuyển `MessageChatMemoryAdvisor`/`ChatMemoryRepository` sang Session Memory của Spring AI 2.1+ mà không giả định hệ mới tự đọc bảng cũ.
5. Chuyển đổi message theo đúng **role, thứ tự, identity, thời gian, metadata có thể khôi phục**; ghi rõ những thông tin nguồn đã mất và không thể tự tái tạo.
6. Thiết kế mapping `publicConversationId` → `internalMemoryKey`/`sessionId`, phân quyền chủ sở hữu/tenant, idempotency và tombstone để không đọc hoặc ghi chéo.
7. Lựa chọn giữa cutover có đóng băng ghi, snapshot + change capture và dual-write có điều phối; giải thích rollback khi hai hệ tiếp tục có dữ liệu mới.
8. Xây kiểm thử từ đơn vị đến tích hợp hai JVM/replica: readback, schema, mapping, tool events, compaction, streaming, concurrency, bảo mật, latency và token budget.
9. Định nghĩa tiêu chí **go/no-go**, canary, metrics, đối soát trước/sau, backup, thời gian giữ rollback và quy trình xử lý sự cố.
10. Phân biệt chuyển dữ liệu kỹ thuật với đánh giá chất lượng câu hỏi nối tiếp; một model trả lời đúng không phải bằng chứng dữ liệu đã được lưu hoặc chuyển đầy đủ.

**Nguyên tắc:** Nâng cấp bộ nhớ không chỉ là thay tên Advisor hay dependency. Đây là thay đổi **hợp đồng dữ liệu và hành vi**: nguồn nào có thẩm quyền, điều gì được lưu, ai được đọc, history nào đi vào prompt và có thể khôi phục ra sao.

**Phạm vi phiên bản:** Nội dung tập trung Spring AI 1.x → 2.0.x và Chat Memory → Session Memory từ 2.1.0. Theo tài liệu chính thức của Spring AI 2.1.0, `ChatMemory`, các repository cũ và `MessageChatMemoryAdvisor` bị deprecated, dự kiến gỡ ở 3.0.0. `VectorStoreChatMemoryAdvisor` **không** nằm trong nhóm deprecated này. Với 2.1.0, Session JDBC hỗ trợ PostgreSQL, MySQL, MariaDB, SQL Server và H2; không tự giả định mọi backend Chat Memory cũ đều có Session counterpart. **Luôn kiểm tra bản Spring AI và Spring Boot đang resolve**, không dùng đoạn mã 2.1 trên runtime 1.x.

---

## 2. Nhận diện đúng ba loại thay đổi

### 2.1. Nâng dependency, giữ nguyên Chat Memory

Ví dụ từ một bản 1.x sang bản 2.0.x mà ứng dụng vẫn có:

~~~text
ChatClient
  -> MessageChatMemoryAdvisor
  -> MessageWindowChatMemory
  -> JdbcChatMemoryRepository
  -> SPRING_AI_CHAT_MEMORY
~~~

Vấn đề chính có thể là **schema và semantic thay đổi**. Spring AI 2.0 thêm `sequence_id` cho thứ tự ổn định theo hội thoại; cột `timestamp` vẫn được giữ làm dấu thời gian tạo message. Nếu bảng 1.x thiếu cột, chỉ thay JAR mà không migrate schema sẽ khiến repository không đọc/ghi đúng.

Không cần chuyển ngay sang Session Memory chỉ vì app được nâng từ 1.x lên 2.0.x; nhưng phải đánh giá cả package, artifact, config và Advisor order.

### 2.2. Chuyển từ Chat Memory sang Session Memory

~~~text
TRƯỚC (Chat Memory):
  ChatMemoryRepository
  -> SPRING_AI_CHAT_MEMORY
  -> Danh sách Message hiện hành / cửa sổ

SAU (Session Memory):
  SessionService + SessionRepository
  -> AI_SESSION
  -> AI_SESSION_INDEX
  -> AI_SESSION_EVENT
  -> Event log + active view / compaction
~~~

Hai hệ **không chia sẻ bảng**. Việc thêm `spring-ai-starter-model-session-jdbc` rồi đổi sang `SessionAdvisors` không tự chép hàng từ `SPRING_AI_CHAT_MEMORY`. Nếu cùng `conversationId` mà session mới chưa được import, assistant có thể như “quên” dù bảng cũ còn đủ các message đã lưu.

### 2.3. Thay backend nhưng giữ API

Chẳng hạn từ `InMemoryChatMemoryRepository` sang JDBC, hoặc từ Redis Chat Memory sang Session JDBC. Lúc này dữ liệu có thể chỉ ở heap (không khôi phục sau JVM chết), có TTL, eviction, serializer hoặc định dạng riêng. Kế hoạch phải tính **khả năng trích xuất có thật** của nguồn.

Chuyển backend không đồng nghĩa chuyển toàn bộ lịch sử. `MessageWindowChatMemory` chỉ giữ cửa sổ hiện hành; nếu cần transcript đầy đủ, phải lấy từ **kho transcript** có thẩm quyền, không sáng tạo message cũ chưa từng được lưu.

### 2.4. Bảng quyết định đầu tiên

| Tình huống | Nguồn hiện tại | Đích | Việc tối thiểu |
| --- | --- | --- | --- |
| 1.x JDBC → 2.0.x JDBC | `SPRING_AI_CHAT_MEMORY` | Cùng bảng, schema mới | Backup, thêm/backfill `sequence_id`, test order, metadata timestamp, rollback. |
| Chat Memory JDBC → Session JDBC 2.1 | Bảng Chat Memory | Ba bảng Session | Mapping ID, chuyển message thành session events, xác minh active view, cutover/rollback. |
| Chat Memory Redis/Neo4j/Mongo → Session JDBC | Kho Chat Memory khác | Session JDBC | Export theo API/source, kiểm tra fidelity/TTL/tool limitations, import theo event model. |
| InMemory → JDBC/Session | Heap JVM | DB bền | Nếu tiến trình còn sống, export có quyền; đã chết thì dữ liệu RAM thường không khôi phục. |
| Message window → memory có summary | Cửa sổ messages | Event log + compaction | Định nghĩa retention, source of truth, recall và đánh giá chất lượng. |
| Nâng Advisor chỉ để thay cách đặt order | Cùng repository | Cùng repository | Kiểm tra prompt/tool-loop behavior; không mặc nhiên là migration dữ liệu. |

---

## 3. Lập bản đồ tất cả nơi chứa ký ức

### 3.1. Khảo sát luồng dữ liệu trước khi viết migration script

~~~mermaid
flowchart TD
    U["User/tenant + publicConversationId"] --> ACL["Service kiểm tra quyền"]
    ACL --> Key["internalMemoryKey / sessionId"]
    Key --> Old["ChatMemoryRepository hiện tại"]
    Key --> New["SessionService đích"]
    Old --> W["Window messages hiện có"]
    New --> E["Session events + active view"]
    W --> T["Transcript riêng nếu có"]
    W --> S["Summary/job lập chỉ mục"]
    E --> S
    S --> V["Vector Store / semantic memory"]
    ACL --> D["Retention / delete / tombstone"]
    D --> Old
    D --> New
    D --> T
    D --> V
~~~

Một hệ thống có thể có nhiều bản sao dữ liệu:

- `ChatMemoryRepository` chứa các message mà Advisor/ChatMemory ghi.
- `TranscriptStore` do ứng dụng xây để hiển thị lịch sử đầy đủ.
- `SessionRepository` chứa session metadata và event log.
- Vector Store lưu `Document`, embeddings, chunks và metadata nguồn.
- Summary/long-term memory lưu những fact rút gọn, có thể khác transcript.
- Cache, queue/outbox, tool execution log, traces và backup có vòng đời riêng.

**Không** gọi mọi kho này là “memory” rồi chuyển chúng bằng một SQL duy nhất. Mỗi kho có mục đích, dữ liệu, quyền, retention, cách xóa và tiêu chí fidelity riêng.

### 3.2. Bảng kiểm kê migration manifest

| Trường nên thống kê | Ví dụ | Lý do |
| --- | --- | --- |
| Source/target version | `1.1.x → 2.1.0` | Xác định API và schema. |
| Repository type + location | JDBC PostgreSQL / Redis | Xác định khả năng export, backup. |
| Schema migration version | Flyway `V...` | Biết DB đã lên phiên bản nào. |
| Số conversation còn hiệu lực | Theo tenant/quyền | Định lượng phạm vi. |
| Số message/event | Tổng và theo conversation | Đối chiếu coverage. |
| Message types | USER/ASSISTANT/SYSTEM/TOOL | Phát hiện loại không hỗ trợ. |
| Thứ tự hiện có | `timestamp`/`sequence_id` | Dựng lại hội thoại đúng thứ tự. |
| Timestamps & metadata | Created at, redaction policy | Xác định có thể khôi phục gì. |
| TTL/retention | 30 ngày / xóa theo yêu cầu | Không hồi sinh dữ liệu đã hết hạn. |
| Dữ liệu dẫn xuất | Vector IDs, summary source IDs | Đối chiếu/xóa sau migration. |
| Cutover state | Old-only / migrating / new-only | Ngăn ghi hai hệ không kiểm soát. |
| Quyền & chủ sở hữu | ACL, tenant, share roles | Chống đọc chéo và mất quyền. |

Manifest nên là bảng **metadata kỹ thuật** được quản lý có quyền, không phải file chứa nguyên văn prompt hoặc secret. Nếu cần checksum để đối chiếu, tính từ dữ liệu trong môi trường được kiểm soát và tránh xuất giá trị có thể suy ngược nội dung nhạy cảm.

---

## 4. Xác định hợp đồng đích và mức độ “mất dữ liệu” chấp nhận được

### 4.1. Bốn chiều thành công

1. **Data fidelity:** Message được phép giữ đúng role, thứ tự, nội dung đã được chính sách cho phép, nguồn, thời gian và quan hệ giữa các lượt khi nguồn có đủ dữ liệu.
2. **Behavior fidelity:** Câu hỏi nối tiếp, lựa chọn active window và tool loop hoạt động đúng theo ý định, dù cách xây prompt thay đổi.
3. **Security fidelity:** Không thể đọc/ghi chéo tenant; không hồi sinh data đã xóa; metadata/vector cũng đúng quyền.
4. **Operational fidelity:** Sau restart/đổi replica, đọc lại dữ liệu đúng; latency, token, storage, lỗi và khả năng rollback nằm trong giới hạn.

Đừng đặt tiêu chí “mọi câu trả lời của model giống 100% bản cũ”. LLM có tính biến động. Tách **tính toàn vẹn dữ liệu** (so sánh deterministic) khỏi **chất lượng hội thoại** (evaluation dataset/tiêu chí semantic).

### 4.2. Điều không thể khôi phục nếu nguồn chưa từng lưu

Ví dụ:

- `MessageWindowChatMemory` đã evict các lượt cũ mà không có transcript riêng.
- Repository Chat Memory cũ không lưu assistant tool calls/`ToolResponseMessage` trong backend nhất định.
- Timestamp 1.x có độ chính xác thấp, hai message cùng thời điểm không có thứ tự xác định.
- Metadata hoặc media không được serializer cũ round-trip.
- Cache đã hết TTL, key in-memory đã mất sau restart.
- Message đã bị xóa theo yêu cầu hợp lệ.

Không tạo một event giả như thể tool call thật đã xảy ra chỉ để đạt “100% event count”. Ghi phạm vi **historical loss** và lý do vào báo cáo migration, không bịa dữ liệu hoặc phục hồi nội dung bị xóa trái policy.

### 4.3. Chọn nguồn có thẩm quyền

Nếu ứng dụng có transcript đầy đủ và Chat Memory chỉ giữ cửa sổ, cân nhắc dựng Session history từ transcript hợp lệ — **sau khi xác minh** cả hai nguồn có cùng conversation ownership và thứ tự. Khi transcript không ghi tool calls hoặc thông tin quan trọng, cần chính sách cho phần thiếu.

Với một lượt đã xảy ra trước đây, không nên nhập cả bản trong transcript lẫn bản trong Chat Memory thành hai sự kiện trùng nhau. Chọn **một nguồn canonical cho mỗi loại dữ liệu**, quy tắc hợp nhất ổn định, rồi đối chiếu.


---

## 5. Nâng JDBC Chat Memory 1.x → 2.0 mà giữ dữ liệu

### 5.1. Thay đổi thực tế cần kiểm tra

Tài liệu Spring AI 2.0 nêu:

- Bảng `SPRING_AI_CHAT_MEMORY` có thêm cột `sequence_id` kiểu số nguyên 64 bit (kiểu SQL phụ thuộc dialect) và index theo conversation/thứ tự.
- Thứ tự đọc được xác định bằng `sequence_id`, không còn dựa trực tiếp vào `timestamp`.
- `timestamp` vẫn được giữ và được đưa vào metadata khi đọc theo khóa `JdbcChatMemoryRepository.CONVERSATION_TS` dưới dạng `Instant`.
- Một message được đọc lại có metadata timestamp khác message vừa tạo từ code, nên phép so sánh `Message.equals` có thể cho kết quả khác dù cùng text/role.
- Bảng từ 1.x chưa có cột mới **phải được migrate** trước khi code repository mới sử dụng.

Đây là **schema migration cùng kiểu repository**, không phải chuyển sang Session Memory. Nếu ứng dụng đồng thời nâng Spring Boot/Spring AI, kiểm tra thay đổi artifact, Java package và cấu hình property, không chỉ DDL.

### 5.2. Các bước migration có kiểm soát

1. Chốt phiên bản nguồn/đích, DB dialect, migration tool và tập replica sẽ triển khai.
2. Ngừng hoặc điều phối write trong khoảng backfill để tránh insert mới thiếu `sequence_id` hoặc chạy hai phiên bản schema không tương thích.
3. Backup và kiểm tra khôi phục trên DB thử nghiệm.
4. Thêm cột `sequence_id` ở bước DDL có kiểm soát, **chưa** bật `NOT NULL` trước khi backfill dữ liệu cũ.
5. Xác định thứ tự theo từng conversation với dữ liệu thực có sẵn.
6. Backfill giá trị sequence, kiểm tra không null, uniqueness/order theo conversation.
7. Tạo index và ràng buộc theo script version đích; thử rollback application **trên bản sao**.
8. Deploy code tương thích và test read/write/response sau restart trên nhiều replica.
9. Chỉ đánh dấu migration hoàn tất khi đối soát không phát hiện lỗi.

### 5.3. SQL PostgreSQL minh họa từ hướng dẫn nâng cấp

~~~sql
-- MINH HỌA cho cơ sở dữ liệu thử nghiệm/bản sao đã backup.
-- Không tự chạy trên production chưa có kế hoạch locking/migration.

ALTER TABLE SPRING_AI_CHAT_MEMORY
    ADD COLUMN sequence_id BIGINT;

WITH ordered AS (
    SELECT
        ctid,
        ROW_NUMBER() OVER (
            PARTITION BY conversation_id
            ORDER BY "timestamp"
        ) - 1 AS seq
    FROM SPRING_AI_CHAT_MEMORY
)
UPDATE SPRING_AI_CHAT_MEMORY AS t
SET sequence_id = o.seq
FROM ordered AS o
WHERE t.ctid = o.ctid;

ALTER TABLE SPRING_AI_CHAT_MEMORY
    ALTER COLUMN sequence_id SET NOT NULL;

CREATE INDEX SPRING_AI_CHAT_MEMORY_CONVERSATION_ID_SEQUENCE_ID_IDX
    ON SPRING_AI_CHAT_MEMORY (conversation_id, sequence_id);
~~~

Script theo tài liệu là **mẫu một lần cho PostgreSQL**, không idempotent nếu chạy lại và không phải migration áp dụng nguyên vẹn cho MySQL/Oracle/SQLite. `ctid` là định danh vị trí dòng vật lý trong PostgreSQL dùng trong một thao tác, không phải khóa nghiệp vụ bền vững; khi backfill có write đồng thời, plan phải khóa/đóng băng phạm vi cần thiết.

**Điểm khó về timestamp:** Nếu nhiều message có cùng timestamp (đặc biệt DB có precision thấp), chỉ `ORDER BY "timestamp"` không thể phục hồi **thứ tự thời gian thực** đã mất. Thêm thứ tự phụ theo một ID/source sequence đáng tin nếu dữ liệu nguồn có nó; nếu không, ghi rõ các trường hợp `ORDER_AMBIGUOUS` và chấp nhận thứ tự xác định mang tính quy ước khi được phê duyệt, **không** khẳng định đã tái tạo chính xác lịch sử.

### 5.4. Các truy vấn đối chiếu read-only

~~~sql
-- Thống kê trước/sau khi backfill, dùng tài khoản đã cấp quyền.
SELECT COUNT(*) AS total_rows
FROM SPRING_AI_CHAT_MEMORY;

SELECT COUNT(*) AS missing_sequence
FROM SPRING_AI_CHAT_MEMORY
WHERE sequence_id IS NULL;

SELECT conversation_id, sequence_id, COUNT(*) AS duplicates
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id, sequence_id
HAVING COUNT(*) > 1;

-- Chỉ trên bản sao/test; xác định conversation có timestamp trùng.
SELECT conversation_id, "timestamp", COUNT(*) AS same_time
FROM SPRING_AI_CHAT_MEMORY
GROUP BY conversation_id, "timestamp"
HAVING COUNT(*) > 1;
~~~

Nếu lần kiểm tra chạy **trước khi thêm cột**, query `missing_sequence` không thể thực thi; sắp xếp test theo từng bước migration. Không in raw `content` và toàn bộ conversation IDs ra console/log sản xuất. Tính tỷ lệ/đếm ở phạm vi được phép; với một conversation cụ thể chỉ dùng ID sau authorization.

### 5.5. Thay đổi artifacts, packages và settings

Trong các mốc nâng cấp, tên module repository được chuẩn hóa. Ví dụ phù hợp 2.0.x:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-chat-memory-repository-jdbc</artifactId>
</dependency>
~~~

~~~properties
spring.ai.chat.memory.repository.jdbc.initialize-schema=never
~~~

Lựa chọn `never` trong production giả định Flyway/Liquibase đã quản lý schema. Mặc định `embedded` chỉ tự init embedded DB, không đủ để tự tạo bảng PostgreSQL. Không tự chuyển `always` trên DB production chứa dữ liệu chỉ để vượt lỗi thiếu cột.

Kiểm tra import đúng nhánh, ví dụ `JdbcChatMemoryRepository` ở `org.springframework.ai.chat.memory.repository.jdbc` trong các bản 2.0.x. Các class/package từng được đổi chỗ; dependency “trông tương tự” có thể gây compile error hoặc tạo bean khác.

### 5.6. Hợp đồng test cho nhánh 1.x → 2.0

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Schema | Có cột/index `sequence_id`, không còn null trong dữ liệu đã migrate. |
| Readback | Message theo conversation giữ count và thứ tự khả dụng, không lẫn tenant. |
| Timestamp | Thời gian nguồn không bị gán lại hàng loạt thành ngày migration. |
| Message metadata | Test so sánh bằng role/text/source thay vì mặc định `Message.equals`. |
| Advisor | ChatClient vẫn truyền đúng conversation ID, không sinh ID mới mỗi request. |
| Restart | Instance mới đọc được cùng dữ liệu đã commit. |
| Cùng lúc nhiều bản | Không để writer cũ và mới tranh nhau schema mà không có kế hoạch. |
| Rollback | Đã thử boot code cũ với schema mới trên bản sao; không tự giả định tương thích ngược. |

---

## 6. Khi chuyển sang Session Memory: thiết kế dữ liệu đích

### 6.1. Cấu trúc ba bảng Session JDBC

~~~text
AI_SESSION
  session_id / id, created_at, expires_at, metadata JSON,
  event_version và dữ liệu session.

AI_SESSION_INDEX
  session_id, attr_name, attr_value cho metadata được index.

AI_SESSION_EVENT
  event_id, session_id, seq, event_type, message_type,
  message_content, payload JSON, timestamp/metadata theo schema.
~~~

Tên cột chi tiết phụ thuộc script SQL **của version đang deploy**. Đừng viết DDL thủ công dựa vào sơ đồ minh họa này; dùng script chính thức hoặc migration copy đúng phiên bản để không thiếu constraint/index.

`AI_SESSION_EVENT` là **append-only** trong quá trình sử dụng bình thường: compact thêm boundary event chứ không sửa/xóa các event cũ. Khi xóa cả session hoặc hết hạn theo policy, repository có thể xóa cả event log. Session metadata và index phục vụ tra cứu; chúng **không tự chứng minh quyền sở hữu** khi caller truyền một session ID trái quyền.

### 6.2. Hai lớp view của Session

~~~mermaid
flowchart TD
    T["Session event log toàn bộ"] --> A["getEvents(id, EventFilter.all())"]
    T --> V["EventFilter.active() / getActiveMessages(id)"]
    V --> P["Prompt cho mô hình"]
    T --> R["Recall / audit / transcript có quyền"]
    C["COMPACTION boundary"] --> V
    C -.-> T
~~~

- `getEvents(id, EventFilter.all())` giúp truy cập toàn log (theo quyền), kể cả các events được compaction che khỏi active view.
- `getActiveMessages(id)` trả các message hiện tại để xây prompt.
- Window của Session có thể là `EventFilter.lastN` hoặc compaction theo turn; không thể coi `maxMessages(20)` của Chat Memory là tương đương tuyệt đối với “20 events” trong Session.
- `COMPACTION` và synthetic summary được Session tạo khi cần. **Không tự nhập các sự kiện này từ Chat Memory cũ** nếu nguồn chưa hề có chúng.

### 6.3. Bảng ánh xạ loại message/event

| Nguồn | Đích gợi ý | Cần lưu ý |
| --- | --- | --- |
| `UserMessage` | MESSAGE event mang UserMessage | Dữ liệu user đầu một turn, giữ đúng thứ tự. |
| `AssistantMessage` văn bản | MESSAGE event mang AssistantMessage | Một turn có thể có nhiều response/tool rounds; không tự ghép bừa. |
| `SystemMessage` | Thường đưa về cấu hình application; chỉ lưu nếu policy cho phép | Session Service mặc định không cho lưu SystemMessage; có opt-in. |
| Assistant có tool calls | MESSAGE event với message parts/tool call schema thích hợp | Chỉ nhập nếu nguồn thật sự có message loại đó. |
| `ToolResponseMessage` | MESSAGE event có tool correlation còn nguyên | Tránh tạo tool result giả hoặc lẻ cặp. |
| Summary đang có | Document/provenance hoặc sự kiện ứng dụng riêng | Không nhập như synthetic compaction mặc định nếu không rõ semantics. |
| Legacy metadata | Metadata session/event được allowlist | Không mặc định mọi metadata cũ được repository round-trip. |
| Source time | `SessionEvent.timestamp` khi có bằng chứng đáng tin | Thứ tự append dựa vào seq, không dựa vào timestamp. |

`SessionEvent` có ID, timestamp, session ID và metadata. `JdbcSessionRepository` serialize message content/payload gồm `MessagePart` và những loại tool/media mới tốt hơn Chat Memory cũ, nhưng **nó không thể khôi phục tool events mà backend cũ chưa từng lưu**.

### 6.4. Chọn chiến lược session ID

Hai lựa chọn hợp lệ:

1. Dùng lại internal conversation key cũ làm session ID, **nếu** không có va chạm xuyên tenant, policy cho phép và app có mapping/ACL đúng.
2. Sinh session ID mới và lưu mapping versioned giữa public conversation, legacy key và target session ID.

Ví dụ schema mapping **do ứng dụng tự tạo**, không phải bảng Spring AI:

~~~sql
CREATE TABLE app_memory_migration_mapping (
    tenant_id           VARCHAR(128) NOT NULL,
    public_conversation UUID NOT NULL,
    legacy_memory_key   VARCHAR(255) NOT NULL,
    target_session_id   VARCHAR(255) NOT NULL,
    migration_state     VARCHAR(24) NOT NULL,
    source_version      VARCHAR(32) NOT NULL,
    migrated_at         TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, public_conversation),
    UNIQUE (target_session_id)
);
~~~

Nếu đã có bảng conversation với ID mapping chuẩn, nên **mở rộng bảng/bản ghi hiện có** hoặc dùng bảng migration có lifecycle riêng, không duy trì hai nguồn quyền mâu thuẫn. Trường `tenant_id` là điều kiện phân vùng, còn quyền owner/membership phải được kiểm tra ở service khi đọc/ghi. Bảng trên là minh họa để thảo luận, cần constraint/index/rollback theo DB thực tế.


---

## 7. Xây trình chuyển đổi có thể kiểm thử và chạy lại an toàn

### 7.1. Tách export, normalize, import và verify

~~~mermaid
flowchart LR
    S["Nguồn có quyền / snapshot"] --> E["Exporter"]
    E --> N["Normalizer: thứ tự, role, policy"]
    N --> V{"Validate"}
    V -->|FAIL| Q["Quarantine + báo cáo, không import mù"]
    V -->|PASS| I["Importer: tạo session + append events"]
    I --> R["Readback toàn event log"]
    R --> C["Compare source snapshot vs target"]
    C --> M["Mark migrated / retry có kiểm soát"]
~~~

Mỗi giai đoạn cần input/output có schema, version và checksum/manifest. Chỉ chuyển **các message đã được phép giữ** vào target. Không log raw user text dưới dạng `INFO` để hỗ trợ debugging. Trong một sự cố, chạy lại một conversation phải **không** nhân đôi event đã chuyển.

### 7.2. Chuẩn hóa một record nguồn

Một record trung gian **minh họa**:

~~~text
tenantId        = "tenant-test"
publicId        = "public-conversation-uuid"
legacyKey       = "legacy-internal-key"
targetSessionId = "target-session-uuid"
sourceStore     = "jdbc-chat-memory"
sourceVersion   = "2.0.2"
sourceOrdinal   = 17
sourceRole      = "ASSISTANT"
sourceCreatedAt = "2026-01-15T08:30:10Z" (chỉ nếu có nguồn tin cậy)
message         = Message object đã deserialize/được phép
policyVersion   = "privacy-v3"
deleted         = false
~~~

`sourceOrdinal` phải là thứ tự có thể xác nhận theo từng hội thoại, không tự lấy timestamp ngẫu nhiên để gán thứ tự. Record của source không hỗ trợ media/tool hoặc đã hết hạn phải được **loại đúng chính sách** và ghi lý do không kèm nội dung thô.

### 7.3. Java minh họa import message vào SessionService 2.1

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.SessionAttributes;
import org.springframework.ai.session.SessionEvent;
import org.springframework.ai.session.SessionService;

// Các record/service dưới đây thuộc ứng dụng, không phải Spring AI.
record ImportedMessage(
        String stableEventId,
        Instant createdAt,
        Message message
) {}

record AuthorizedMigration(
        String targetSessionId,
        String principalId,
        String tenantId,
        List<ImportedMessage> messages
) {}

final class SessionHistoryImporter {

    private final SessionService sessions;

    SessionHistoryImporter(SessionService sessions) {
        this.sessions = sessions;
    }

    void importVerifiedSnapshot(AuthorizedMigration source) {
        Objects.requireNonNull(source);

        // Chỉ caller migration đã kiểm tra owner/tenant mới tạo
        // AuthorizedMigration; không lấy session ID từ user payload.
        sessions.findOrCreate(
                CreateSessionRequest.builder()
                        .id(source.targetSessionId())
                        .timeToLive(Duration.ofDays(30))
                        .metadata(
                                SessionAttributes.PRINCIPAL_NAME,
                                source.principalId()
                        )
                        .metadata(
                                "tenantId",
                                source.tenantId()
                        )
                        .build()
        );

        // Đầu vào ĐÃ được validate có thứ tự, loại Message và
        // không chứa các dữ liệu bị policy cấm persist.
        for (ImportedMessage item : source.messages()) {
            SessionEvent event = SessionEvent.builder()
                    .id(item.stableEventId())
                    .sessionId(source.targetSessionId())
                    .timestamp(item.createdAt())
                    .message(item.message())
                    .metadata("migrationOrigin", "chat-memory")
                    .build();

            sessions.appendEvent(event);
        }
    }
}
~~~

**Đây là ví dụ về API nhập event**, không phải công cụ migration production hoàn chỉnh. `AuthorizedMigration` và `ImportedMessage` là kiểu của ứng dụng, còn pipeline phía trước phải xác thực mapping, nguồn thời gian, role, dữ liệu nhạy cảm, trạng thái xóa, thứ tự và quyền. Nếu source không có timestamp tin cậy, không nên chế một thời điểm lịch sử có độ chính xác giả; dùng thời điểm import có gắn provenance hoặc một chiến lược rõ ràng và test.

**Lưu ý hiệu lực TTL:** `CreateSessionRequest.timeToLive(Duration.ofDays(30))` ở đây chỉ minh họa, **không** có nghĩa mọi hội thoại được phép tăng retention thêm 30 ngày khi import. Trong triển khai thật, tính thời hạn còn lại từ chính sách và thời điểm nguồn đã được phép; trường hợp hết hạn phải bỏ qua/xóa theo policy, không được tạo session mới sống lâu hơn vô căn cứ.

### 7.4. Event ID ổn định cho idempotent retry

`JdbcSessionRepository` trong Spring AI 2.1 có cơ chế: append một `SessionEvent` với **cùng event ID** đã commit trong cùng session sẽ là no-op; dùng ID đó ở session khác phải bị từ chối. Nhưng nếu mỗi lần chạy import lại gọi `SessionEvent.builder()` với ID UUID ngẫu nhiên mới, retry vẫn tạo **event trùng nội dung**.

Cần xây `stableEventId` từ source identity + ordinal đã được đảm bảo không đổi, hoặc quản lý một bảng mapping migration cấp ID trước lần append đầu:

~~~text
source = ("jdbc-legacy", legacyKey, sourceOrdinal=17)
  -> stableEventId = "migration-generated-uuid-stored-once"

retry cùng sourceOrdinal
  -> đọc lại stableEventId đã cấp
  -> appendEvent với đúng ID đó
  -> repository xử lý như replay/no-op.
~~~

Không tính UUID theo raw prompt, không dùng hash message text làm khóa duy nhất: hai message hợp lệ có thể có cùng nội dung, và hash raw text tạo thêm dữ liệu nhạy cảm. Nếu dùng UUIDv5 từ một namespace, nguồn gồm stable ID + ordinal phải được đánh giá không rò identity, và vẫn cần kiểm soát va chạm/nguồn quyền.

### 7.5. Không coi append idempotent là toàn bộ transaction

Từng `appendEvent` trong vòng lặp có thể commit trước khi event sau gặp lỗi. Với ID ổn định, retry có thể tiếp tục; tuy nhiên, một session **một nửa đã import** không nên được mở cho traffic mới.

Giữ state ở bảng mapping hoặc migration control:

~~~text
DISCOVERED
  -> SNAPSHOT_READY
  -> IMPORTING
  -> VALIDATING
  -> READY_FOR_CUTOVER
  -> NEW_ACTIVE
  -> FINALIZED

Bất kỳ lỗi:
  -> FAILED_NEEDS_REVIEW (không route user vào session dở dang)
~~~

Cần transition nguyên tử ở service DB/lock theo conversation, không chỉ lưu một flag trong RAM. Khi retry, kiểm tra session metadata/ownership hiện hữu trước append; `findOrCreate` trả session đã tồn tại, **không tự xác minh** nó đúng tenant. Nếu target session ID đã thuộc actor khác, dừng và báo vi phạm nghiêm trọng.

### 7.6. Batch append và optimistic concurrency

SessionService 2.1 có `getEventVersion(sessionId)` và `appendEvents(sessionId, events, expectedVersion)`. Batch append yêu cầu version chưa thay đổi và trả `false` nếu có concurrent writer (theo contract). Nếu import dùng batch:

1. Đọc version.
2. Đọc trạng thái session/ACL và các event ID đã có.
3. Chuẩn bị batch gồm event IDs ổn định.
4. Append với expected version.
5. Nếu trả `false`, đọc lại và tính batch còn thiếu, không tự retry mù với danh sách có thể đã lỗi thời.

Đừng tự tách một transaction batch thành nhiều write mà vẫn báo “nguyên tử toàn bộ”. Với khối lượng lớn, có thể import theo batch có checkpoint; phải định nghĩa cách xử lý trạng thái partial và readback sau từng batch.

---

## 8. Phân quyền, riêng tư và chính sách xóa trong migration

### 8.1. ID không phải bằng chứng quyền

`ChatMemory.CONVERSATION_ID` và `MemoryAdvisor.CONVERSATION_ID` là khóa định danh history. Không đưa trực tiếp giá trị từ request JSON hoặc từ mô hình vào API đọc kho mới.

Một tầng ứng dụng:

~~~text
AuthenticatedPrincipal + tenant
  -> ConversationAccessService.requireReadable/requireWritable(publicId)
  -> app_conversation (owner, members, status)
  -> internalLegacyKey hoặc targetSessionId
  -> ChatMemory / SessionService
~~~

Chuyển đổi mapping không được vô tình cấp một user mới quyền đọc lịch sử cũ chỉ vì ID giống nhau. Với chat được chia sẻ, xác minh READ/WRITE/DELETE tách riêng, nhất là khi Advisor ghi User/Assistant messages ở lượt mới.

### 8.2. Metadata không thay authorization

Session JDBC index `SessionAttributes.PRINCIPAL_NAME`; ứng dụng có thể cấu hình index thêm `tenantId` để tìm session. Nhưng truy vấn theo metadata **không phải ACL hoàn chỉnh**. Nếu actor thuộc nhiều tenant, quyền có thể bị thu hồi, hoặc một session được share, phải kiểm tra nguồn quyền nghiệp vụ trước khi đọc event log hay active view.

~~~text
Session metadata có:
  principalName = "user-123"
  tenantId      = "tenant-A"

Điều đó KHÔNG thay thế:
  actor hiện tại có quyền READ/WRITE trên publicConversationId?
  session còn ACTIVE, chưa bị delete/tombstone?
~~~

### 8.3. Không được hồi sinh dữ liệu đã xóa

Một snapshot tạo hôm qua có thể chứa conversation mà người dùng vừa yêu cầu xóa. Một worker import chạy hôm nay nếu chỉ đọc snapshot sẽ **hồi sinh** dữ liệu bị xóa trong Session mới.

Giải pháp:

- Xác định watermark snapshot và chuỗi delete/tombstone events đến thời điểm cutover.
- Trước mỗi import và trước publish session, kiểm tra trạng thái conversation tại nguồn có thẩm quyền.
- Khi delete đang cạnh tranh với import, dùng version fencing hoặc lock để quyết định ai thắng.
- Chặn write của indexing job đến muộn vào Vector Store/summary.
- Xóa mọi bản dẫn xuất theo source/version khi policy yêu cầu.
- Không phục hồi message đã bị retention policy loại bỏ chỉ để đạt tỷ lệ đếm cao.

### 8.4. Không sửa nội dung lịch sử để “tối ưu” bí mật một cách âm thầm

Trong quá trình import, có thể áp dụng `MemoryWritePolicy`/DLP để loại/redact dữ liệu không nên lưu ở target. Nhưng việc này là **chuyển đổi có chủ đích**, không phải sao chép byte-for-byte. Cần lưu:

- Version policy đã dùng.
- Số lượng allowed/redacted/dropped/rejected theo kiểu dữ liệu.
- Trạng thái cần người có quyền review khi message không hỗ trợ.
- Tác động tới chất lượng câu hỏi nối tiếp.
- Cơ chế xóa bản gốc nếu phạm vi/chính sách đòi hỏi.

Không log bản trước/sau với raw secret. Tránh dùng một LLM tóm tắt lịch sử nhạy cảm để migration mà chưa có phê duyệt về dữ liệu được gửi provider.

### 8.5. Mã hóa, sao lưu và quyền vận hành

Backup, snapshot hoặc export trung gian là **bản sao của dữ liệu người dùng**. Phải mã hóa lúc lưu và truyền khi chính sách yêu cầu, giới hạn quyền migration account, TTL ngắn, audit truy cập và kế hoạch purge sau khi hoàn tất.

Một tài khoản DBA có quyền đọc bảng không tự cho phép nhóm vận hành export toàn bộ cuộc trò chuyện sang CI log. Khi dùng dataset thật trong staging, cần kiểm soát dữ liệu hoặc ẩn danh theo chính sách.


---

## 9. Chọn chiến lược cutover và đồng bộ dữ liệu

### 9.1. Phương án A — Đóng băng write, backfill rồi đổi tuyến

~~~mermaid
flowchart LR
    F["Tạm dừng write theo conversation"] --> S["Snapshot nhất quán"]
    S --> I["Import vào Session"]
    I --> V["Readback + so sánh"]
    V --> C{"Đạt ngưỡng?"}
    C -->|Có| N["Route conversation sang Session"]
    C -->|Không| O["Giữ tuyến cũ, điều tra"]
    N --> W["Mở write trên target"]
~~~

**Ưu điểm:** Dễ lập luận nhất về thứ tự và không mất các messages phát sinh trong lúc migration.

**Nhược điểm:** Có cửa sổ read-only hoặc tạm gián đoạn chat; phải xử lý stream/tool loops và job đang chạy trước khi chốt snapshot.

Phù hợp khi downtime nhỏ có thể chấp nhận, conversation count vừa phải, hoặc muốn giảm rủi ro hơn tối ưu thời gian chuyển.

### 9.2. Phương án B — Snapshot + change capture/outbox

~~~text
T0: ghi nhận migration watermark W0
T1: chụp dữ liệu source đúng snapshot
T2: backfill đến W0
T3: nhận các writes/deletes sau W0 qua outbox/CDC đáng tin
T4: replay phần delta vào Session theo thứ tự/idempotency
T5: chặn write ngắn, drain delta đến cutover watermark W1
T6: verify, rồi chuyển tuyến
~~~

Kế hoạch này chỉ đúng nếu **có nguồn delta** cung cấp đủ dữ liệu và thứ tự. `ChatMemoryRepository.saveAll` theo hợp đồng thay toàn bộ danh sách message; bảng legacy có thể chỉ giữ window, không phải append-only event log. Một CDC ghi nhận thay đổi rows có thể không đủ để dựng **tất cả user turns đã từng xảy ra**, đặc biệt với eviction hoặc xóa/ghi lại window.

Nếu yêu cầu full history, cần outbox/transcript event source được thiết kế từ trước. Không gọi “CDC sẽ phục hồi mọi lịch sử” khi source không lưu mọi message.

### 9.3. Phương án C — Dual-write có điều phối

Một luồng user mới đi qua **một** service kiểm soát ghi, rồi ghi cả old và new:

~~~mermaid
flowchart TD
    U["Một user turn có turnId/idempotency"] --> A["AuthorizedConversationService"]
    A --> O["Old ChatMemory write"]
    A --> N["Session event append"]
    O --> J["Write journal / trạng thái đối soát"]
    N --> J
    J --> C["Đối soát và retry phần thiếu"]
~~~

**Cảnh báo:** Dual-write vào hai database/kiểu lưu trữ thường không có một transaction ACID bao cả model call và hai writes. Một bên có thể thành công, bên kia fail. Không mặc định gọi hai API và tiếp tục trả success là đã đồng bộ hoàn toàn.

Thiết kế cần:

- `turnId`/`eventId` ổn định, lưu từ tầng ứng dụng trước khi ghi.
- Journal/outbox ghi trạng thái theo từng backend.
- Chính sách một nguồn authoritative tại mỗi giai đoạn.
- Retry phía đích có idempotency và thứ tự.
- Quy tắc khi old/new khác nhau, nhất là eviction và tool events.
- Hành động xóa/thu hồi quyền được truyền và xử lý **ưu tiên** để tránh data resurrection.
- Giới hạn thời gian dual-write; không để “chạy song song mãi” vì khó audit và tăng chi phí.

### 9.4. Cẩn thận với replay câu trả lời của mô hình

Để chuyển history, **không** gọi lại ChatModel cho các câu hỏi cũ nhằm “tạo lại phản hồi”. Điều đó:

- Có thể sinh câu trả lời khác lịch sử thật.
- Có thể chạy lại tool gây side effects như gửi email, chuyển tiền, ghi DB.
- Có chi phí token và quyền dữ liệu không cần thiết.
- Làm mất provenance: dữ liệu mới tạo bị giả như lời đã nói trước đây.

Migration nên **chuyển sự kiện đã được lưu**, không tái chạy nghiệp vụ. Chỉ dùng fake model và nguồn dữ liệu giả cho kiểm thử hành vi của hệ mới.

### 9.5. So sánh ba phương án

| Tiêu chí | Freeze + backfill | Snapshot + CDC/outbox | Dual-write |
| --- | --- | --- | --- |
| Độ phức tạp | Thấp–trung bình | Cao | Cao |
| Cửa sổ gián đoạn | Có | Thường ngắn | Có thể rất ngắn |
| Yêu cầu nguồn delta | Không | Có, đầy đủ và có thứ tự | Journal và idempotency |
| Rủi ro trùng/mất event | Thấp nếu kiểm soát writer | Phụ thuộc delta & watermark | Phụ thuộc xử lý partial write |
| Khả năng rollback | Dễ hơn trước khi mở write mới | Cần replay delta ngược | Cần xác định nguồn authoritative |
| Phù hợp | Lần chuyển đầu, tải vừa | Nhiều conversation, cần ít downtime | Hệ có outbox/observability tốt |

Không có chiến lược “tốt nhất” độc lập với sản phẩm. Ưu tiên phương án ít rủi ro nhất đáp ứng SLO gián đoạn, khả năng backfill và chính sách dữ liệu.

---

## 10. Lập playbook theo pha và checkpoint

### Pha 0 — Khảo sát và chốt phạm vi

- Ghi version Spring AI, Spring Boot, Java, JDBC driver, starter, các bean Memory/Session/Vector Store.
- Chốt backend/source schema và nơi lưu transcript có hay không.
- Kiểm kê các writer: ChatClient, ChatModel trực tiếp, tool callbacks, batch jobs, summary/index workers.
- Phân loại dữ liệu: private, shareable, expired, tombstoned, tool-only, media và nội dung chưa được policy hỗ trợ.
- Chốt cấp quyền: ai duyệt migration, ai có quyền đọc/ghi, ai có quyền khôi phục.
- Chốt SLO: downtime, tỷ lệ lỗi, latency, token/cost và thời hạn rollback.

**Checkpoint:** Có migration manifest, bộ data fixtures và tiêu chí go/no-go được duyệt.

### Pha 1 — Chuẩn bị target và dự phòng

- Tạo backup/restore drill trên DB nguồn; xác nhận backup **có thể khôi phục** chứ không chỉ file tồn tại.
- Áp dụng schema Session JDBC theo script version đích bằng Flyway/Liquibase.
- Đặt `spring.ai.session.repository.jdbc.initialize-schema=never` trong production sau migration.
- Kiểm tra `JdbcSessionRepository` được Boot auto-config từ đúng `DataSource`, không vô tình sử dụng `InMemorySessionRepository` hoặc custom bean.
- Kiểm tra SessionService TTL mặc định 60 ngày có phù hợp retention không; nếu không, truyền policy cụ thể.
- Tạo mapping/journal/tombstone service và metric chẩn đoán không lưu raw content.

**Checkpoint:** Một session giả có thể tạo, append, readback, xóa, và sống qua restart/đổi replica.

### Pha 2 — Dry-run trên bản sao

- Snapshot dữ liệu nguồn theo quyền và chính sách.
- Dùng importer chuyển một tập conversation đại diện, bao gồm nhiều tenant, lịch sử dài, timestamp trùng, dữ liệu thiếu trường và message types khác nhau.
- Kiểm tra role/order, event IDs, metadata, TTL, active view và các trường hợp không thể chuyển.
- Chạy lại importer trên cùng snapshot; không được tăng số event sau lần thứ hai.
- Thử rollback schema/app **trên bản sao**, không thay production.
- Chạy bài test câu hỏi nối tiếp với fake model/evaluation corpus.

**Checkpoint:** Các chỉ số coverage, mismatch và latency nằm trong ngưỡng đã định.

### Pha 3 — Backfill production có giới hạn

- Chọn cohort canary (ví dụ các conversation test do tổ chức sở hữu, được phép xử lý).
- Giới hạn batch size/rate để tránh làm cạn DB pool hoặc áp lực I/O.
- Khóa theo conversation khi cần để không trộn backfill với live write.
- Checkpoint sau từng batch, retry bằng stable event IDs và trạng thái migration.
- Ưu tiên tombstone/deletion events; không ghi thêm vào session đã bị xóa.
- Không mở route người dùng tới target đang ở `IMPORTING`.

**Checkpoint:** Có readback và trạng thái `READY_FOR_CUTOVER` cho từng conversation thuộc cohort.

### Pha 4 — Canary và chuyển tuyến

- Feature flag dựa trên **conversation migration state**, không random theo request.
- Nếu conversation đang old-only, mọi lượt của nó tiếp tục dùng old backend.
- Chỉ chuyển cùng một conversation sang new-only khi đã xác minh snapshot/delta.
- Sau cutover, tạo/đọc đúng `sessionId` có quyền; test memory và tool loop thật với dữ liệu giả/canary.
- Giám sát error, storage, cost, latency, chất lượng câu nối tiếp, cross-tenant denials.
- Tăng tỷ lệ canary theo cohort sau mỗi lần review metrics.

**Checkpoint:** Không có data-loss/security regression, rollback còn khả thi.

### Pha 5 — Hoàn tất hoặc rollback có kiểm soát

- Chốt watermark final, xác minh mọi conversation thuộc phạm vi đã chuyển hoặc có báo cáo ngoại lệ.
- Không xóa source/backup vội; giữ theo thời hạn rollback và retention hợp lệ.
- Nếu rollback cần khôi phục event mới từ Session, hãy dùng **reverse migration** có thiết kế/test, không chỉ đổi feature flag.
- Đóng dual-write/outbox khi không còn dùng, để tránh event đến muộn ghi lại source đã xóa.
- Cập nhật runbook vận hành và tests regression sau khi deployment ổn định.

**Checkpoint:** Báo cáo release có bằng chứng đối soát, quyết định go/no-go, số ngoại lệ, tình trạng backup/xóa và chủ sở hữu vận hành.

---

## 11. Chuyển tuyến an toàn bằng trạng thái conversation

### 11.1. Không random theo từng request

Một lỗi nghiêm trọng:

~~~text
Request 1 conversation-X -> old ChatMemory
Request 2 conversation-X -> new SessionMemory
Request 3 conversation-X -> old ChatMemory

Hai kho không có cùng lịch sử; bot lúc nhớ lúc quên.
~~~

Cách phù hợp hơn:

~~~text
app_conversation:
  publicConversationId
  tenantId, owner
  legacyMemoryKey
  targetSessionId
  memoryBackend = OLD | NEW
  migrationState = DISCOVERED | IMPORTING | READY | ACTIVE | ...
  stateVersion
  deletedAt
~~~

Cấu hình route **sticky theo conversation** và có version/fencing ở server, không phụ thuộc cookie hay load balancer. Nếu một request bắt đầu ở OLD nhưng trong lúc nó gọi model, route chuyển NEW, callback ghi OLD đến muộn có thể làm sai watermark. Vì vậy phải drain/đóng băng các lượt đang chạy trước cutover hoặc có journal và fencing cho writes sau đó.

### 11.2. Ví dụ pseudocode của router

~~~java
// PSEUDOCODE: các class là nghiệp vụ của ứng dụng.
Answer reply(AuthenticatedActor actor, PublicConversationId id,
             String question) {

    AuthorizedRoute route = accessService
            .requireWritableAndResolveRoute(actor, id);

    if (route.deleted() || route.migrating()) {
        throw new ConversationTemporarilyUnavailable();
    }

    return switch (route.backend()) {
        case OLD -> legacyChatService.reply(route.legacyKey(), question);
        case NEW -> sessionChatService.reply(route.sessionId(), question);
    };
}
~~~

`AuthorizedRoute` phải bất biến cho phạm vi request, nhưng muốn chặn write đến muộn cần một version/state check có thẩm quyền trước commit. Không đưa lựa chọn backend vào prompt hoặc cho model quyết định “đọc DB nào”.

### 11.3. Rollback không phải chỉ đổi flag

Sau cutover, Session có thể đã nhận:

~~~text
Old snapshot đến W0:
  User #1, Assistant #1, ... User #10, Assistant #10

New Session sau W0:
  User #11, ToolCall, ToolResult, Assistant #11
  User #12, Assistant #12
~~~

Nếu chỉ đổi backend từ NEW về OLD, hai lượt 11–12 không tồn tại ở legacy Chat Memory; nếu cố chuyển ngược có thể không giữ đủ tool messages. Do đó:

- **Rollback trước mở write mới:** có thể đơn giản hơn nếu source vẫn nguyên và đã ngăn live writes.
- **Rollback sau mở write mới:** cần reverse replay cho dữ liệu có thể biểu diễn và chính sách cho tool events không hỗ trợ, hoặc giữ NEW và sửa lỗi thay vì quay lại OLD.
- **Rollback schema:** không được tự động drop các bảng/cột chứa dữ liệu mới; dùng migration đảo được kiểm thử.
- **Rollback quyền/retention:** không hồi sinh source đã bị delete.

Nếu không có reverse path đáng tin, ghi rõ “no automatic rollback after cutover” và chọn chiến lược giảm thiểu khác, ví dụ read-only/sửa forward.


---

## 12. Cấu hình ứng dụng đích theo đúng Spring AI 2.1

### 12.1. Starter Session JDBC

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
~~~

`spring-ai-starter-model-session-jdbc` bao gồm Session API/Advisor, JDBC session repository và Spring Boot JDBC integration theo tài liệu 2.1.0. Nó **không** làm bảng Chat Memory legacy trở thành Session events. App cũng cần database driver và `DataSource` đúng backend.

Spring AI 2.1 được phát hành cùng dòng tương thích Spring Boot 4.2 theo upgrade notes, còn Spring AI 2.0 tương ứng Spring Boot 4.1; vì vậy kiểm tra cả Java/Spring Boot/bom thay vì nâng một dependency Spring AI riêng lẻ.

### 12.2. Cấu hình schema và retention tách biệt

~~~yaml
# application-prod.yml: sau khi migration schema đã được kiểm chứng.
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  ai:
    session:
      time-to-live: 30d
      repository:
        jdbc:
          initialize-schema: never
~~~

**Giải thích:**

- `spring.ai.session.repository.jdbc.initialize-schema` mặc định `embedded`. Trên PostgreSQL/MySQL không thể mặc định tin rằng bảng tự xuất hiện.
- `always` phù hợp khởi tạo môi trường development khi đã kiểm tra script; production dùng migration versioned và `never`.
- `spring.ai.session.time-to-live` mặc định là 60 ngày cho session được service tạo nếu không có TTL riêng. Ví dụ `30d` là lựa chọn **minh họa**, không phải yêu cầu Spring AI hoặc tiêu chuẩn privacy.
- Session được tạo mới có thời hạn; một job `deleteExpiredSessions(...)` cần được ứng dụng lập lịch nếu muốn quét session hết hạn, không suy rằng tất cả tự động biến mất đúng phút hết hạn.
- Legacy property `spring.ai.chat.memory.repository.jdbc.initialize-schema` **không** cấu hình Session JDBC.

Không in password, toàn bộ `Environment` hoặc connection string chứa credentials trong log khi xác minh.

### 12.3. ChatClient trước và sau

~~~java
// BEFORE — Spring AI Chat Memory 1.x/2.0.x
ChatClient oldClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build()
        )
        .build();

String oldAnswer = oldClient.prompt()
        .user("Nhắc lại câu hỏi trước.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, legacyMemoryKey
        ))
        .call()
        .content();
~~~

~~~java
// AFTER — Spring AI 2.1; SessionService được auto-config từ JDBC.
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;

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
// Đã kiểm tra quyền và mapping trước khi gọi:
String sessionId = conversationAccessService
        .requireAuthorizedSessionId(actor, publicConversationId);

String answer = sessionChatClient.prompt()
        .user("Nhắc lại câu hỏi trước.")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
~~~

`conversationAccessService` thuộc ứng dụng, phải truy vấn owner/tenant/capability và trạng thái migration. `SessionAdvisors.session(sessionId)` chỉ truyền context, **không** tự chứng minh user có quyền trên session.

Nếu đã có session ID hợp lệ, cần xác minh SessionService đọc đúng target. Nếu dùng ID mới chưa tồn tại, Session Advisor có thể tạo session rỗng ngay lần đầu, khiến bot quên mà không báo “migration chưa xong”. Không để một ID target chưa có state `ACTIVE` đi tới endpoint người dùng.

### 12.4. Kiểm soát custom beans và auto-configuration

Một ứng dụng có thể đã tự tạo `SessionService`/`SessionRepository`, khiến auto-configuration JDBC nhường quyền. Vì vậy, smoke test phải xác nhận:

- `SessionService` bean nào đang được inject vào `ChatClient`.
- `SessionRepository` có phải backend JDBC dự kiến hay in-memory.
- `DataSource`/database/schema/tenant configuration đúng.
- Các decorator `SessionService` về privacy/authorization có thực sự được áp dụng.
- `SessionTurnAdvisor`/`SessionMemoryAdvisor` được lắp theo đúng thứ tự với `ToolCallingAdvisor`; không đăng ký hai bộ advisor ghi trùng event.
- Streaming path, controller khác, background job có dùng cùng policy không.

Tương tự, có dependency JDBC cũ cũng không đảm bảo `MessageWindowChatMemory.builder()` sẽ dùng repository JDBC nếu ứng dụng dựng một instance với default in-memory.

### 12.5. Trường hợp backend chưa có Session counterpart

Trong 2.1.0, Session JDBC có hỗ trợ các database được công bố; các Session repository cho Redis, Cassandra, Neo4j, MongoDB hoặc dialect chưa được hỗ trợ trong bản đó là **kế hoạch**, không phải API đã chắc chắn sẵn có.

Nếu hệ cũ dùng backend chưa có đích:

1. Chuyển Session sang JDBC được hỗ trợ, có kế hoạch vận hành DB.
2. Hoặc tự triển khai `SessionRepository` tuân contract và kiểm thử repository SPI.
3. Hoặc trì hoãn chuyển sang Session cho đến khi backend cần thiết có hỗ trợ ổn định và được xác minh.

Không giả định một artifact “dự kiến trước 3.0” đã có ở bản 2.1.0 đang chạy.

---

## 13. Kiểm chứng dữ liệu: coverage, thứ tự và semantic

### 13.1. Đừng chỉ so tổng số message

Một import có 100% tổng số message vẫn có thể:

- Gán messages của tenant A vào session tenant B.
- Đảo thứ tự user/assistant trong cùng conversation.
- Lưu lặp một message và bỏ sót một message khác (tổng count vẫn bằng).
- Tạo session mới hết TTL hoặc có owner sai.
- Nhân đôi nội dung transcript + memory ở cùng lượt.
- Import nội dung đã yêu cầu xóa.
- Đưa system prompt cũ chứa secret vào log/Session không phù hợp policy.

Vì vậy, đối soát theo **tenant + conversation + source ordinal/ID + role + provenance + trạng thái** trước khi xem count tổng.

### 13.2. Canonical snapshot và fingerprint

Một record canonical dùng để so sánh trong môi trường migration có quyền:

~~~text
CanonicalMessage {
    sourceStore
    tenantId
    publicConversationId
    sourceOrdinal
    sourceMessageType
    sourceCreatedAt?        // chỉ nếu đáng tin
    normalizedAllowedBody  // chỉ lưu tạm trong vùng an toàn
    sourceVersion
    redactionPolicyVersion
}
~~~

Hàm normalize phải thống nhất handling Unicode, xuống dòng, metadata được phép, tool payload và media. Đừng dùng `Message.toString()` cho canonicalization vì có thể thay theo version, rò content hoặc không ổn định. Có thể dùng checksum/HMAC bên trong vùng xử lý dữ liệu có quyền để so sánh; chỉ xuất **kết quả match/mismatch**, tránh đưa raw content hoặc hash có thể bị dictionary attack của dữ liệu nhạy cảm vào metrics công khai.

### 13.3. Một công thức đối soát theo conversation

~~~text
expected = số record nguồn đã được policy cho phép chuyển
actual   = số message events đã import tương ứng source IDs

missing   = expected source IDs không có ở target
extra     = target imported IDs không có ở manifest
duplicate = cùng source ID có nhiều target events
orderBad  = sourceOrdinal tăng nhưng target seq không tăng
roleBad   = MessageType không đúng theo mapping
contentBad= fingerprint normalized allowed content khác
securityBad = owner/tenant hoặc trạng thái xóa không khớp
~~~

Không đếm `COMPACTION` events và synthetic summary như “message nguồn đã chuyển” khi tính coverage. Những events do target sinh sau cutover cần phân loại riêng bằng provenance và watermark, nếu không số event mới làm sai tỷ lệ import.

### 13.4. Sample evidence có phân tầng

Nên có ít nhất:

- Conversation chỉ một user message, chưa có assistant response.
- Một hội thoại có nhiều lượt dài, bị legacy window cắt.
- Hai conversations có nội dung giống hệt nhưng khác owner/tenant.
- Timestamp trùng từ nguồn JDBC 1.x.
- SystemMessage nếu nguồn thực sự lưu.
- Assistant lặp nội dung; bảo đảm stable event ID dựa trên source ordinal chứ không hash text.
- History có tool calls và tool results **nếu có nguồn full transcript đáng tin**.
- Source event đã deleted hoặc retention expired.
- Session được target compaction sau import.
- Request đang stream, bị cancel hoặc lỗi ghi trong cutover.
- Hai request đồng thời cùng conversation, hai replica khác nhau.

Sampling chỉ là một lớp; phải có **báo cáo coverage đầy đủ** theo metadata toàn cohort và kiểm thử bất biến quan trọng. Không thể dựa vào “20 hội thoại ngẫu nhiên trả lời trông ổn” để cam kết migration an toàn.

### 13.5. Readback sau commit và từ JVM khác

Để xác nhận persistence thật:

1. Import conversation giả K vào JDBC Session.
2. Đọc lại từ `SessionService.getEvents(K, EventFilter.all())`.
3. Dừng JVM importer/app A, giữ nguyên PostgreSQL.
4. Khởi động app B mới trỏ cùng datasource/schema.
5. Đọc lại events bằng `SessionService`/`SessionRepository` instance mới.
6. Kiểm tra event IDs, order, message types và marker giả.
7. Gọi ChatClient B với SessionAdvisors và cùng K; kiểm tra prompt có history hợp lệ.
8. Test conversation khác/tenant khác không thể truy xuất K dù biết ID.

**Không** dùng cùng object `InMemorySessionRepository` xuyên “restart giả” để tuyên bố JDBC bền.

---

## 14. Unit test và integration test importer

### 14.1. Unit test idempotent append trong Spring AI 2.1

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.EventFilter;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionEvent;
import org.springframework.ai.session.SessionService;

class SessionEventReplayTest {

    @Test
    void sameEventIdInSameSessionIsNotDuplicated() {
        SessionService service = DefaultSessionService.builder()
                .sessionRepository(
                        InMemorySessionRepository.builder().build()
                )
                .build();

        String sessionId = "migration-fixture-001";
        service.create(
                CreateSessionRequest.builder()
                        .id(sessionId)
                        .timeToLive(Duration.ofDays(1))
                        .build()
        );

        SessionEvent event = SessionEvent.builder()
                .id("stable-fixture-event-001")
                .sessionId(sessionId)
                .message(new UserMessage("DEMO_LEGACY_MESSAGE"))
                .build();

        service.appendEvent(event);
        service.appendEvent(event); // Cùng event ID.

        assertEquals(
                1,
                service.getEvents(sessionId, EventFilter.all()).size()
        );
    }
}
~~~

Test này chứng minh **semantics retry bằng cùng event ID** của `InMemorySessionRepository` theo API 2.1. Nó **không chứng minh** JDBC transaction, thứ tự multi-turn, permission checks hoặc idempotency của tool side effects; cần integration tests khác.

### 14.2. Test target session ownership

Một test service nên thử:

~~~text
actor A / tenant A:
  resolve(publicId-A) -> session-A
  getActiveMessages(session-A) -> chỉ A

actor B / tenant A:
  resolve(publicId-A) -> DENY nếu không được share

actor C / tenant B:
  resolve(publicId-A) -> DENY

migration worker tạo session target:
  session metadata tenant == nguồn
  mapping lookup == owner/tenant đã kiểm tra
  session target ID không đụng session khác
~~~

Không gọi trực tiếp `SessionService.getEvents(untrustedId)` từ controller. Nếu một session được chia sẻ read-only, cần kiểm tra WRITE riêng khi người dùng muốn tiếp tục chat vì advisor có thể ghi event mới.

### 14.3. Test thứ tự và mạch turn

Với fixture:

~~~text
Turn 1:
  USER "Hãy giải thích JDBC"
  ASSISTANT "JDBC là..."

Turn 2:
  USER "Cho ví dụ PostgreSQL"
  ASSISTANT (tool call #X)
  TOOL_RESPONSE (đúng tool call #X)
  ASSISTANT "Đây là ví dụ..."
~~~

Kỳ vọng:

- Events được đọc theo `seq` của target, không sắp theo `timestamp`.
- `UserMessage` mở đầu turn.
- Tool result không đứng trước assistant tool call tương ứng.
- Không có assistant/tool event giả nếu nguồn thiếu.
- Compaction/window không cắt giữa một tool call và kết quả trong active view.
- Bộ câu hỏi nối tiếp sau cutover có thể truy xuất antecedent phù hợp policy.

Nếu nguồn legacy chỉ chứa hai message text mỗi turn, target phải thể hiện chính sự thật đó, không tự thêm tool calls vì model hiện nay có khả năng dùng tool.

### 14.4. Test dữ liệu thiếu và lỗi

| Đầu vào/lỗi | Kỳ vọng của importer |
| --- | --- |
| Message null hoặc role không nhận diện | REJECT/quarantine, không ghi raw dưới role bất kỳ. |
| Source timestamp vắng | Dùng chính sách provenance, không tạo timestamp “lịch sử” giả. |
| Timestamp cùng giá trị, thứ tự mơ hồ | Gắn trạng thái ambiguous; xác định thứ tự theo nguồn khác nếu có. |
| Event ID trùng với session khác | Fail/alert, không lặng lẽ coi là replay. |
| Session target đã tồn tại thuộc owner khác | Dừng, không append. |
| Một event không serialize được | Dừng batch/checkpoint; không ghi payload thô vào log. |
| JDBC timeout sau một số event | Retry có stable IDs, readback và checkpoint. |
| Delete xảy ra trong import | Tombstone thắng; không publish session. |
| Re-run importer toàn snapshot | Không tăng số imported message events. |
| Compaction chạy trong import | Theo policy, không làm mất thứ tự/event nguồn; tốt nhất chặn trước publish. |


---

## 15. Ma trận kiểm thử trước khi chuyển lưu lượng

### 15.1. Phủ đủ các ranh giới

| Nhóm | Kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| Build | Bản Spring AI/Boot target và imports | Compile đúng API/Starter của phiên bản đích. |
| Schema 1.x → 2.0 | Backfill `sequence_id` | Không null/trùng thứ tự trong conversation; timestamp còn đúng. |
| Schema Session 2.1 | Chạy migration ba bảng target | Đúng constraints/index, không tự xóa bảng legacy. |
| Runtime | Các bean repository và datasource | Đúng JDBC backend, không fallback in-memory. |
| Conversation mapping | Public ID và key ở hai replica | Cùng hội thoại → cùng session, khác tenant → khác scope. |
| Import cơ bản | User/assistant text | Role, thứ tự và content được phép khớp manifest. |
| Timestamps | Vắng, trùng hoặc precision thấp | Có đánh dấu ambiguity, không tự bịa chronology. |
| Tool events | Có nguồn dữ liệu cấu trúc | Giữ tool-call/response correlation; không tạo event giả. |
| Legacy tool limitation | Chỉ có text window | Không báo đã phục hồi tool calls chưa từng lưu. |
| System messages | Có system prompt | Không lưu tự động khi policy chưa opt-in. |
| Retry importer | Chạy lại cùng snapshot | Event count không tăng, không xuất hiện ID trùng. |
| Partial import | Hỏng sau event N | Không publish session chưa hoàn tất; retry từ checkpoint. |
| Concurrency | Hai writes cùng session | Không lost update trái contract; expectedVersion được xử lý. |
| Security | Cross-user và cross-tenant | Từ chối trước khi đọc memory; metadata đúng quyền. |
| Delete race | Snapshot cũ có session đã xóa | Tombstone chặn import/reindex và publish. |
| TTL | Session mới có retention phù hợp | Không gia hạn dữ liệu không được phép. |
| Compaction | Active view ngắn hơn full log | Full log còn các events cần; không cắt giữa một turn. |
| Streaming | Hoàn tất, lỗi, hủy | Không báo message đã commit khi chưa có readback. |
| Replica/restart | Process A nhập, process B đọc | Cùng DB + key trả đúng event IDs/thứ tự. |
| Rollback | Trước và sau target writes | Phục hồi theo kế hoạch, không mất lượt mới. |
| Semantic memory | Vector Store, embedding/index version | Không double-index, không lộ nguồn ngoài quyền. |
| Chi phí | Token, p95 latency, storage | Trong budget của release. |

### 15.2. Fault injection trên dữ liệu giả lập

1. JDBC Session timeout sau khi đã commit một số events: retry dùng ID cũ, không nhân đôi.
2. Worker import bị kill và restart: checkpoint cho phép tiếp tục.
3. Hai worker lấy cùng conversation: lock/fencing chặn double-publish.
4. Một target session ID đã thuộc user khác: fail security, không append.
5. Xóa xảy ra sau snapshot nhưng trước publish: target không ACTIVE.
6. Phần delta từ outbox bị trễ: không route nếu chưa qua cutover watermark.
7. Stream còn chạy khi route chuyển: drain/fence để tránh write đến kho cũ sau cutover.
8. Một replica trỏ sai schema hoặc in-memory: smoke test không đạt.
9. Một message có media/metadata không serialize được: quarantine, không ghi raw vào log.
10. Compaction chạy giữa import: không làm mất thứ tự; tốt hơn chặn đến sau publish.

### 15.3. Hai phép thử độc lập: persistence và hành vi

**Kiểm thử persistence:** Ghi/import vào JDBC Session rồi đọc lại bằng `getEvents(sessionId, EventFilter.all())` từ một **JVM khác** sau khi process trước đã dừng; so sánh type, role, ordered source IDs, timestamp và metadata.

**Kiểm thử hành vi:** Với `ChatClient` mới có `SessionAdvisors`, dùng fake ChatModel để xác minh active history được đưa vào prompt đúng; sau đó chạy bộ câu hỏi nối tiếp có đáp án nhãn.

Một model trả lời đúng không chứng minh database bền, còn database có events không chứng minh đúng Memory Advisor đã được lắp. Cần cả hai phép thử.

### 15.4. Corpus câu hỏi nối tiếp

~~~text
Turn 1: "Tôi học PostgreSQL với JdbcTemplate."
Turn 2: "Hãy giải thích rollback."
Turn 3: "Ví dụ trước đang dùng DB nào?"
Expected: "PostgreSQL".

Turn 1: "Ứng dụng của tôi lưu ngữ cảnh bằng ChatMemory."
Turn 2: "Cửa sổ chỉ giữ 10 message."
Turn 3: "Điều gì xảy ra khi vượt 10?"
Expected: "Eviction theo policy, không tự lưu full transcript".
~~~

Chạy cùng test fixtures ở bản cũ/mới; đo groundedness, precision của tham chiếu, phản hồi sai ngữ cảnh và token usage. LLM có thể cho output khác; đánh giá semantic theo ngưỡng, không bắt byte-for-byte bằng nhau.

---

## 16. Canary, metric và điều kiện go/no-go

### 16.1. Những metric cần theo dõi

| Tín hiệu | Mục đích |
| --- | --- |
| `migration_conversations_total{state}` | Tiến độ theo cohort và trạng thái. |
| `migration_imported_events_total` | Số events đã ghi và readback. |
| `migration_replay_noop_total` | Số event ID được retry thành công, không trùng. |
| `migration_mismatch_total{type}` | Count/role/order/metadata/security mismatch. |
| `memory_write_error_total` | Ghi Session/ChatMemory thất bại. |
| `session_append_conflict_total` | ExpectedVersion conflict. |
| `memory_read_latency` | p95/p99 legacy so với target. |
| `chat_model_token_usage` | Chi phí do context và tool rounds. |
| `cross_tenant_violation_total` | Truy xuất dữ liệu trái quyền. |
| `deleted_data_resurrection_total` | Dữ liệu đã xóa xuất hiện lại. |

Không gắn conversationId, user email, prompt hoặc text chunk thành metric labels. Các lỗi nghiêm trọng như cross-tenant violation và hồi sinh dữ liệu đã xóa là **tín hiệu stop rollout**, không được trung bình hóa với tỷ lệ thành công chung.

### 16.2. Mẫu tiêu chí release

| Điều kiện | GO | NO-GO |
| --- | --- | --- |
| Security | Không đọc/ghi trái quyền trong test và canary. | Một vi phạm ACL hoặc retention. |
| Data | 100% record bắt buộc chuyển đã readback; ngoại lệ được duyệt. | Missing/extra/duplicated events không giải thích được. |
| Order | Đúng source ordinal; ambiguity được báo rõ. | Sai turn/tool correlation. |
| Idempotence | Import lại không tăng imported count. | Replay sinh duplicate. |
| Availability | Error rate đáp ứng SLO đã chốt. | Mất kết nối/timeout vượt ngưỡng. |
| Latency | p95 dưới ngưỡng của service. | Tăng mà không có giải pháp. |
| Cost | Token/DB/storage trong budget. | Tool loop/compaction làm chi phí bùng tăng. |
| Rollback | Đã thử cho đúng giai đoạn cutover. | Không biết xử lý events mới trên target. |

Các ngưỡng p95, lỗi và chi phí là **do sản phẩm đặt**, không phải giá trị mặc định Spring AI. Canary nên theo **conversation cố định**, không random một request sang OLD rồi request tiếp sang NEW. Thứ tự rollout gợi ý: fixtures → hội thoại nội bộ được phép → cohort nhỏ → nhóm tenant đã review → toàn bộ dữ liệu còn hiệu lực.


---

## 17. Kiểm tra riêng semantic memory và Vector Store

### 17.1. Session Memory không di chuyển embeddings

`VectorStoreChatMemoryAdvisor` không thuộc nhóm deprecated `MessageChatMemoryAdvisor` ở Spring AI 2.1. Khi chuyển Chat Memory sang Session, những `Document`, embeddings, summaries và metadata trong Vector Store **vẫn thuộc vòng đời riêng**.

~~~mermaid
flowchart TD
    L["Legacy Chat Memory"] --> M["Session migration"] --> S["Session events"]
    L --> V[("Vector Store đang có")]
    S --> I["Index worker có policy"] --> N[("Vector Store phiên bản mới")]
    V --> C["Đối chiếu sourceId/sourceVersion"]
    N --> C
    C --> R["Retriever với ACL + indexVersion"]
~~~

Nếu hai pipeline cũ/mới đều index cùng một message trong giai đoạn dual-write, kết quả similarity search có thể chứa **hai bản trùng**, chiếm `topK` và tăng token cost.

### 17.2. Provenance cho semantic memory

Các trường **do ứng dụng tự quy định**:

~~~text
tenantId
sourceConversationId
sourceEventId
sourceVersion
originBackend = legacy | session
policyVersion
visibility = active | deleted
embeddingModelVersion
indexVersion
~~~

Không giả định mọi backend Spring AI tự tạo các trường này. Nếu vector documents cũ thiếu source IDs, không thể suy ngược chính xác event gốc từ embedding; phải reindex từ nguồn text đã được phép hoặc ghi rõ hạn chế.

### 17.3. Chuyển embedding model là migration khác

Đổi embedding model có thể thay dimension, normalization và similarity score. Không trộn vector không tương thích trong cùng index. Nếu cần reindex:

1. Tạo collection/index version mới, đúng chiều vector và metric.
2. Reindex **chỉ** dữ liệu chưa xóa, có quyền và metadata nguồn.
3. Ghi idempotency theo sourceId + indexVersion.
4. Chạy shadow retrieval và đo Recall@K/groundedness bằng corpus đã cho phép.
5. Xác minh tenant filter và deleted-source handling ở cả hai indexes.
6. Chuyển retriever sang index mới theo cohort, có cách quay về.
7. Dọn index cũ theo retention/rollback policy.

### 17.4. Không nhập summary thành lời người dùng

Summary hay fact trong Vector Store **không phải** UserMessage/AssistantMessage nguyên văn. Nếu lấy summary đưa thành USER event, target có thể trình bày thông tin tóm tắt như một lời user thật đã nói. Giữ provenance và xử lý semantic memory qua retriever phù hợp, không làm sai transcript.

---

## 18. Runbook xử lý lỗi sau cutover

### 18.1. Bot báo “quên cuộc hội thoại”

~~~mermaid
flowchart TD
    A["User báo mất context"] --> B["Xác minh quyền + publicConversationId"]
    B --> C{"Route OLD hay NEW?"}
    C -->|OLD| D["Kiểm tra legacy repository/key"]
    C -->|NEW| E{"Session đã ACTIVE và mapping đúng?"}
    E -->|Không| F["Dừng route tới target chưa sẵn sàng"]
    E -->|Có| G{"Full event log có imported events?"}
    G -->|Không| H["Đối chiếu importer/checkpoint/datasource"]
    G -->|Có| I{"Active view có đủ messages?"}
    I -->|Không| J["Kiểm tra window/compaction/TTL"]
    I -->|Có| K["Kiểm tra SessionAdvisors/tool loop/prompt"]
~~~

Không restore database trước khi biết route dùng ID nào, source là gì và Session có event hay chưa. Một target session trống và một legacy DB còn dữ liệu là bằng chứng migration/routing chưa đầy đủ, không phải tự động là mất bản gốc.

### 18.2. Duplicate sau retry

**Triệu chứng:** Run importer lần hai làm số message events tăng.

**Nguyên nhân có thể:** Importer sinh `SessionEvent.id` mới, dùng source ordinal không ổn định hoặc merge từ hai nguồn bị chồng lấn.

**Cách xử lý:** Dừng publish cohort ảnh hưởng, kiểm tra stable ID mapping và journal, đối soát với manifest. Không xóa ngẫu nhiên một event đã nằm trong append-only log có compaction references. Với target chưa active, có thể thiết kế tái tạo session từ snapshot đúng sau review; với target đã active, cần chiến lược sửa forward bảo vệ những lượt mới.

### 18.3. Sai thứ tự sau backfill 1.x → 2.0

Nếu timestamp nguồn có độ chính xác thấp và bị trùng, SQL không thể đoán chính xác ai nói trước. Ưu tiên tìm source ordinal/transcript; nếu không có, ghi `ORDER_AMBIGUOUS`, chọn chính sách xử lý đã duyệt, không dùng LLM tự diễn giải thứ tự và gắn nhãn “đã khôi phục nguyên trạng”.

### 18.4. Rollback sau khi NEW đã có lượt mới

Quay flag về OLD mà không replay các lượt mới sẽ tạo “mất lịch sử” lần hai. Nếu legacy không lưu đầy đủ tool call/result, reverse migration có thể không toàn vẹn. Có thể giữ target read-only và sửa forward thay vì rollback; quyết định này cần nằm trong kế hoạch phát hành trước khi bật canary.

### 18.5. Báo cáo sự cố không chứa raw nội dung

Giữ: version app, repository class, schema version, manifest ID, checkpoint, counts, mismatch types, cutover watermark, route state, retry count, loại lỗi và quyết định xử lý. Không dump toàn bộ prompt, event payload hoặc secrets vào logging/incident chat không đủ quyền.

---

## 19. Tám bài thực hành

### Bài A — Kiểm kê trước migration

Tạo hai tenant giả, mỗi tenant hai conversations, một hội thoại hết hạn và một hội thoại bị xóa. Lập manifest có source, owner/tenant, retention, số messages được phép, target, trạng thái.

**Đạt khi:** Báo cáo phạm vi có thể đối soát mà không cần thông tin người dùng thật.

### Bài B — Backfill sequence_id

Dùng PostgreSQL test với schema nguồn Spring AI 1.x và timestamp trùng. Backup, thêm/backfill `sequence_id` theo migration 2.0, kiểm tra null/duplicate/order và tình huống không thể tái dựng chronology.

**Đạt khi:** Không tự xóa dữ liệu hoặc tuyên bố timestamp trùng có thứ tự chắc chắn.

### Bài C — Import một conversation sang Session

Chuẩn bị `SessionService` JDBC và mapping target. Chuyển các User/Assistant messages của fixture thành `SessionEvent` có ID ổn định; readback theo `EventFilter.all()` và so role/order, kiểm tra owner/TTL.

**Đạt khi:** Chạy import hai lần không sinh duplicate.

### Bài D — Retry sau partial failure

Giả lập 5 messages, importer chết sau 3 events. Restart và retry bằng journal cùng stable IDs, kiểm tra count cuối = 5. Thử target ID trùng session của tenant khác.

**Đạt khi:** Session chưa hoàn tất không được public và không trộn dữ liệu.

### Bài E — Canary có target writes và rollback

Chuyển một conversation giả OLD → NEW, gửi thêm hai lượt mới, sau đó giả lập quyết định rollback. Lập cách reverse replay hoặc repair-forward mà không chạy lại tool.

**Đạt khi:** Không đổi flag mù và làm mất messages mới.

### Bài F — Tool, compaction và streaming

Dùng nguồn transcript thật sự có tool call/result giả lập; import đúng thứ tự, chạy compaction và so full log/active view. Thử stream cancel trước final message.

**Đạt khi:** Không tạo tool events giả, không báo assistant response đã persist khi chưa commit.

### Bài G — Vector Store và yêu cầu quên

Index hai phiên bản của một nguồn với `sourceEventId`. Phát hiện duplicate, thử query cross-tenant, xóa conversation khi index job còn chạy và xác minh tombstone chặn upsert đến muộn.

**Đạt khi:** Không có tài liệu ngoài quyền và không hồi sinh dữ liệu đã xóa.

### Bài H — Hai JVM, một PostgreSQL

Import ở process A, tắt A, khởi động B với cùng DB, đọc lại event IDs/roles/thứ tự và chạy câu nối tiếp qua SessionAdvisors. Thử profile B trỏ sai DB để kiểm chứng smoke test thất bại.

**Đạt khi:** Tính bền được chứng minh bằng vòng đời app khác nhau, không dùng chung in-memory bean.


---

## 20. Các sai lầm nâng cấp dễ gây mất dữ liệu

**“Đổi dependency là dữ liệu tự chuyển.”**  
Không. `spring-ai-starter-model-session-jdbc` tạo repository/SessionService mới; nó không tự import từ `SPRING_AI_CHAT_MEMORY`.

**“JDBC là bền, migration chắc chắn không mất dữ liệu.”**  
Backend bền vẫn có thể bị ghi vào schema khác, table chưa đúng DDL, transaction rollback, lỗi `sequence_id` hoặc xóa do script/retention.

**“Có `sequence_id` là thứ tự quá khứ đã được khôi phục chính xác.”**  
Không khi nguồn chỉ có timestamp trùng và không có ordinal đáng tin. Backfill tạo một thứ tự cho target, không thể tái tạo dữ kiện chưa được lưu.

**“`MessageWindowChatMemory` là kho transcript đầy đủ.”**  
Không. Nó quản lý ngữ cảnh cửa sổ; messages cũ bị evict có thể đã biến mất khỏi repository. Nếu cần full transcript, tìm nguồn riêng.

**“Mọi tool call sẽ được Session import lại.”**  
Không nếu repository legacy đã bỏ qua chúng. Session hỗ trợ lưu dạng event nhưng không tạo được sự kiện chưa từng tồn tại ở nguồn.

**“Có thể nhập summary như một UserMessage gốc.”**  
Không. Summary là dữ liệu dẫn xuất, cần provenance riêng; biến nó thành lời user nguyên văn là làm sai lịch sử.

**“Session mới có cùng ID là được phép truy cập.”**  
Không. Conversation ID/session ID chỉ là khóa. Tầng service vẫn phải kiểm tra principal, tenant, owner/membership, READ/WRITE và trạng thái.

**“Gọi `findOrCreate` nghĩa là session hiện hữu đúng owner.”**  
Không. Nếu target ID đã tồn tại, service có thể trả session đó; importer phải kiểm tra metadata/mapping và quyền trước append.

**“Mỗi lần retry có random event ID vẫn idempotent.”**  
Không. `appendEvent` no-op chỉ khi ID đã commit **và ID được tái sử dụng** đúng session; event ID mới sẽ là một event mới.

**“Đọc active view không thấy tức full log đã xóa.”**  
Không. Compaction che các event khỏi prompt nhưng giữ chúng trong event log cho đến khi session bị xóa/expired theo policy.

**“Dual-write có transaction tự động giữa hai kho và model.”**  
Không. Cần journal/checkpoint và xử lý partial writes; các hệ khác nhau không mặc nhiên có một distributed transaction.

**“Feature flag chia 50% request là canary thích hợp.”**  
Không với hội thoại nhiều lượt: cùng một conversation có thể nhảy giữa old/new và “quên”. Route theo conversation/cohort cố định.

**“Rollback chỉ cần chuyển route về old.”**  
Sai nếu target đã nhận các lượt mới. Cần reverse replay hoặc phương án sửa forward/read-only phù hợp.

**“Có thể tái chạy model để tạo lại câu trả lời cũ.”**  
Không. Câu trả lời có thể khác và tool có thể thực hiện side effect lần nữa.

**“Chuyển Session là Vector Store tự chuyển theo.”**  
Không. Semantic indexing, embeddings, version, ACL và yêu cầu xóa là pipeline riêng.

**“Import dữ liệu đã bị xóa để đạt đủ 100%.”**  
Đây là vi phạm chính sách. Data coverage chỉ tính những records **còn được phép chuyển**, và tombstone phải chặn tác vụ đến muộn.

**“Unit test InMemorySessionRepository đủ chứng minh production persistence.”**  
Không. Cần JDBC integration test với JVM/replica mới đọc cùng dữ liệu đã commit.

**“Chất lượng câu trả lời giống trước là đã chuyển thành công.”**  
Chưa chắc. LLM có thể đoán đúng khi không có history; phải readback source/target deterministic và test ACL.

---

## 21. Checklist phát hành migration

### 21.1. Trước khi viết code

- [ ] Đã chốt nguồn và target versions của Spring AI, Spring Boot, JDK, database driver và BOM.
- [ ] Biết rõ là nâng schema Chat Memory hay chuyển hẳn sang Session.
- [ ] Xác định đúng legacy starter, Session starter, Java packages và properties theo phiên bản.
- [ ] Đã kiểm kê mọi repository, transcript, Vector Store, summary, cache, queue và backup.
- [ ] Có manifest conversation, source/target IDs, counts, version và trạng thái.
- [ ] Có owner/tenant/ACL và quy định READ/WRITE/DELETE/SHARE.
- [ ] Chọn canonical source cho từng kiểu event, không nhập trùng transcript và memory.
- [ ] Ghi rõ lịch sử đã evict, tool events thiếu, timestamp mơ hồ và media không hỗ trợ.
- [ ] Chốt retention, deleted/tombstoned records, policy redaction, consent/căn cứ xử lý.
- [ ] Xác định downtime, budget, SLO và rollback window có người phê duyệt.

### 21.2. Chuẩn bị schema và importer

- [ ] Backup nguồn đã được thử restore, không chỉ kiểm tra file backup tồn tại.
- [ ] 1.x → 2.0: backfill `sequence_id` đã kiểm tra null/duplicate/order theo conversation.
- [ ] Session JDBC có đúng `AI_SESSION`, `AI_SESSION_INDEX` và `AI_SESSION_EVENT` theo migration version.
- [ ] Không bật schema init `always` bừa bãi trên production chứa dữ liệu.
- [ ] Runtime `SessionService` trỏ đúng `JdbcSessionRepository`, không fallback in-memory.
- [ ] Mapping public conversation → legacy key/target session ID bền, không va chạm tenant.
- [ ] Importer xác minh owner, tenant, TTL, trạng thái xóa trước khi tạo/ghi.
- [ ] Chuẩn hóa role/order/timestamp/metadata có provenance; không bịa tool events.
- [ ] Stable event IDs được cấp và lưu bền, retry không nhân đôi.
- [ ] Quản lý partial import bằng checkpoint/journal, không public session dở.
- [ ] Đã đánh giá `SystemMessage`: để cấu hình hay opt-in lưu đúng policy.
- [ ] Đã kiểm tra serializer và các message/media/tool types thực tế.
- [ ] Có cơ chế ngăn live writes/compaction hoặc version fencing trong lúc import.

### 21.3. Kiểm thử và cutover

- [ ] Có unit test importer, replay, lỗi input, cross-tenant và deletion race.
- [ ] Có integration test JDBC và hai JVM/replica khác nhau.
- [ ] So sánh role, source ordinal, event IDs, counts, metadata và version.
- [ ] Phân biệt full event log với active view khi kiểm tra Session.
- [ ] Có fake ChatModel test việc lắp Advisor và prompt assembly.
- [ ] Có corpus câu hỏi nối tiếp để đánh giá chất lượng thực tế.
- [ ] Đã thử tool loop, concurrent appends, stream cancel/error và compaction.
- [ ] Vector Store metadata/filter/sourceVersion được kiểm tra riêng.
- [ ] Có kế hoạch không double-index khi cả old/new pipeline hoạt động.
- [ ] Cutover theo conversation cố định, không random request.
- [ ] Drain hoặc fence các requests đang chạy trước chuyển tuyến.
- [ ] Canary chỉ tăng sau khi đạt data/security/performance thresholds.
- [ ] Vi phạm quyền hoặc hồi sinh dữ liệu đã xóa là tín hiệu stop-release.

### 21.4. Sau khi cutover

- [ ] Đã đối soát mọi conversation thuộc phạm vi và báo cáo ngoại lệ.
- [ ] Theo dõi latency p95/p99, token usage, DB storage, errors và import mismatch.
- [ ] Không ghi raw prompt/history/metadata nhạy cảm vào metrics hoặc debug logs.
- [ ] Đã thử rollback sau khi target có events mới hoặc ghi rõ không hỗ trợ auto rollback.
- [ ] Bản cũ còn được bảo vệ/quản lý theo retention trong khoảng rollback.
- [ ] Sau deadline, dọn legacy jobs/index/caches/exports theo chính sách.
- [ ] Đã xác nhận xóa các bản backup/export trung gian đúng thời hạn.
- [ ] Cập nhật runbook, sơ đồ nguồn dữ liệu và test hồi quy cho lần nâng tiếp theo.
- [ ] Không tuyên bố dữ liệu đã “hoàn toàn xóa” nếu vẫn còn bản sao theo retention có hiệu lực.

---

## 22. Câu hỏi tự đánh giá

1. Phân biệt nâng schema 1.x → 2.0 với đổi ChatMemory → Session Memory 2.1 theo vị trí lưu trữ.
2. `sequence_id` giải quyết vấn đề gì của cột `timestamp` trong JDBC Chat Memory?
3. Tại sao backfill từ timestamp trùng không thể cam kết thứ tự thực đã xảy ra?
4. Bảng `SPRING_AI_CHAT_MEMORY` có tự được `JdbcSessionRepository` đọc hay không?
5. Session JDBC 2.1 cần ba bảng chính nào?
6. `SessionEvent` khác `Message` về ID, timestamp, event type và metadata ra sao?
7. Sự khác biệt giữa `getActiveMessages` và `getEvents(id, EventFilter.all())` là gì?
8. Compaction có xóa message đã lưu trong Session event log không?
9. Vì sao không nên dùng window Chat Memory làm nguồn full transcript?
10. Vì sao tool calls bị loại trong legacy repository không thể được tái tạo bằng migration?
11. Một import record có thể chứa những trường nào để giữ provenance, quyền và thứ tự?
12. `findOrCreate` có chứng minh session tồn tại thuộc tenant đúng không?
13. Vì sao stable event ID quan trọng khi importer retry?
14. Khi `appendEvents` trả false do version thay đổi, nên làm gì?
15. Làm sao ngăn target session đang `IMPORTING` được đưa vào ChatClient?
16. Snapshot + CDC liệu có khôi phục các messages đã bị window eviction hay không?
17. Dual-write hai kho có tự có một transaction ACID bao model call không?
18. Vì sao rollback sau khi Session đã nhận events mới khó hơn trước cutover?
19. Tại sao không gọi lại model để tạo ra assistant responses lịch sử?
20. Cách nào phát hiện một conversation của tenant B bị nhập vào session của tenant A?
21. Vì sao cần tách data fidelity khỏi behavioral fidelity?
22. Kế hoạch test nào chứng minh dữ liệu sống qua restart một JVM thật?
23. Làm sao kiểm thử một stream bị hủy giữa chừng mà không báo write success giả?
24. Dữ liệu đã tombstone sau snapshot có được import để đạt đủ count không?
25. `VectorStoreChatMemoryAdvisor` có tự bị deprecated khi Session Memory thay Chat Memory không?
26. Chuyển embedding model có cần reindex và đánh giá lại retrieval không?
27. Trong canary nên route theo request ngẫu nhiên hay theo conversation? Vì sao?
28. Metric label nào nên tránh vì có PII hoặc cardinality rất cao?
29. Một trường hợp vi phạm cross-tenant trong canary có thể bỏ qua vì tỷ lệ nhỏ không?
30. Khi không thể reverse migrate tool events mới về legacy backend, nên chọn rollback thế nào?

**Gợi ý đối chiếu:** (1) thêm cột cùng bảng so với đổi sang ba bảng Session; (2) thứ tự ổn định theo conversation; (3) nguồn thiếu thông tin; (4) không; (5) `AI_SESSION`, `AI_SESSION_INDEX`, `AI_SESSION_EVENT`; (6) event có identity, session, time và type; (7) active prompt view so với full log; (8) không; (9) eviction; (10) dữ liệu chưa từng được lưu; (11) source ID, ordinal, role, time đáng tin, policy; (12) không; (13) replay no-op; (14) read/recalculate/retry có giới hạn; (15) trạng thái bền và router kiểm tra; (16) không nếu nguồn không lưu; (17) không; (18) dữ liệu mới chỉ ở target; (19) có thể khác và tool side effects; (20) ACL + mapping test; (21) dữ liệu khác chất lượng model; (22) hai process khác nhau cùng DB; (23) terminal signal + readback; (24) không; (25) không; (26) có thể, tùy dimension/model; (27) theo conversation để không đổi backend giữa các lượt; (28) email/UUID/prompt; (29) không, stop signal; (30) sửa forward/readonly hoặc reverse replay được thiết kế, không đổi flag mù.

---

## 23. Tài liệu chính thức để đối chiếu theo phiên bản

- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): biến động API, dependency, Boot compatibility, thông báo deprecated.
- [Spring AI — 2.0 Upgrade Notes](https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html): `sequence_id`, timestamp metadata, schema migration PostgreSQL, thay đổi module/package và Advisor order.
- [Spring AI — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): bảng ánh xạ Chat Memory → Session, tên starter/API, lưu ý các kho không chia sẻ bảng. Đường dẫn bản SNAPSHOT chỉ làm tài liệu tham khảo; hãy chọn nhánh 2.1.0 ổn định tương ứng build.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemoryRepository`, `MessageWindowChatMemory`, JDBC/Redis và các giới hạn tool messages.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view, SessionService và SessionAdvisors.
- [Spring AI — Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): `SessionEvent`, ordering, TTL, turn, idempotency và optimistic concurrency.
- [Spring AI — Session JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): ba bảng, dialect/schema scripts, `initialize-schema`, constraints và append semantics.
- [Spring AI — Session ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, context key, tool-loop behavior.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): custom events, decorators, ứng dụng SessionService.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): document/index, metadata filter, cleanup và lưu trữ embedding.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vòng tool và lịch sử hội thoại.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): profile, precedence, secrets và environment.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/reference/how-to/data-initialization.html): quản lý schema, migration Flyway/Liquibase.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): tích hợp DB test tách khỏi JVM app.
- [OWASP — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): kiểm tra quyền theo object trước khi đọc hoặc chuyển hội thoại.

### Ghi nhớ trọng tâm

**Một đợt nâng cấp cơ chế bộ nhớ chỉ hoàn thành khi có bằng chứng dữ liệu đã chuyển đúng, được đọc đúng và vẫn thuộc đúng người có quyền.** Với Spring AI, 1.x → 2.0 JDBC cần migration `sequence_id`, còn Chat Memory → Session Memory 2.1 là chuyển dữ liệu giữa **hai mô hình lưu trữ khác nhau**, không chỉ đổi tên Advisor. Hãy kiểm kê nguồn canonical, giữ provenance/role/thứ tự, không bịa những events đã mất, dùng event IDs ổn định và checkpoint để retry, kiểm tra retention/tombstone, triển khai cutover theo conversation, đo canary và chuẩn bị rollback **trước** khi mở ghi lên target. Cuối cùng, tách kiểm thử readback/restart, bảo mật và chất lượng câu hỏi nối tiếp; đừng lấy một câu trả lời đúng của model làm bằng chứng duy nhất.
