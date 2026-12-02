# Đối chiếu ChatMemory với SessionService, SessionRepository và SessionAdvisors trong Spring AI

## 1. Vì sao cần đối chiếu trước khi nâng phiên bản?

Một ứng dụng trợ lý học Java đang sử dụng `ChatClient`, `MessageChatMemoryAdvisor`, `MessageWindowChatMemory` và `JdbcChatMemoryRepository`. Sau khi cập nhật Spring AI, IDE xuất hiện các cảnh báo deprecated. Nhóm phát triển thử thay class `MessageChatMemoryAdvisor` bằng `SessionAdvisors`, khởi động lại và nhận thấy:

- Cuộc hội thoại cũ không xuất hiện trong lịch sử session mới.
- Một câu hỏi có tool call giờ được lưu dưới nhiều event hơn trước.
- Cửa sổ ngữ cảnh nhỏ đi nhưng tổng số record trong database không giảm.
- Một số phiên trước dùng MongoDB/Redis cho chat memory, trong khi starter session JDBC mới lại yêu cầu loại kho khác.
- Một custom Advisor đọc `chatMemory.get(conversationId)` không còn phản ánh nguồn dữ liệu mới.
- Việc “quên lịch sử” bằng compaction không thực sự xóa transcript trong event log.

Đó là các dấu hiệu **chuyển mô hình lưu trữ và điều phối**, không chỉ là đổi tên API. Nếu chuyển đổi bằng tìm–thay class hoặc thêm cả hai nhóm Advisor trên cùng một `ChatClient`, hệ thống có thể ghi trùng, đọc thiếu, phá thứ tự tool message hoặc gây lệch quyền truy cập.

Bài thuộc chương **Tương thích phiên bản**, đề mục **“Đối chiếu ChatMemory với SessionService, SessionRepository và SessionAdvisors”**, trong module **SPRING_AI_MEMORY_ADVISORS**. Mục tiêu module là học quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; thực hành lưu/truy xuất message, cửa sổ ngữ cảnh, bộ nhớ ngữ nghĩa Vector Store và kiểm soát quyền riêng tư, chi phí, tính nhất quán.

**Thông điệp chính:** `SessionService` không phải cách viết khác của `ChatMemory`, `SessionRepository` không phải một `ChatMemoryRepository` được đổi tên, còn `SessionAdvisors` là **cặp Advisor phối hợp ở hai cấp độ**: một cấp model round và một cấp toàn lượt ChatClient.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận diện API legacy và API Session Memory từ Spring AI 2.1.
2. Đối chiếu `ChatMemory.add/get/clear` với các thao tác `SessionService`, hiểu cả phần **không tương đương**.
3. Phân biệt **flat message list**, **append-only event log**, **active view** và **compaction boundary**.
4. Phân biệt trách nhiệm `SessionService`, `SessionRepository`, `SessionMemoryAdvisor` và `SessionTurnAdvisor`.
5. Viết cấu hình `ChatClient` mới với `SessionAdvisors.builder(sessionService)` và truyền session ID đúng cách.
6. Chuyển chiến lược cửa sổ `maxMessages` sang `EventFilter`/compaction với điều kiện tương đương có giới hạn.
7. Hiểu cách tool calls, tool results, stream và message filters khác với Memory Advisor legacy.
8. Xác định những backend và starter được hỗ trợ thực tế ở phiên bản đang dùng.
9. Lập kế hoạch chuyển dữ liệu cũ, kiểm thử hai môi trường và rollback mà không ghi trùng.
10. Định nghĩa chính sách authorization, TTL, delete, backup, concurrency và semantic memory riêng.

## 2. Mốc phiên bản: chính xác phần nào bị deprecated?

Theo tài liệu chính thức Spring AI **2.1.0**, các thành phần legacy sau được đánh dấu **deprecated từ 2.1.0 và dự kiến bị loại bỏ trong 3.0.0**:

- `ChatMemory`.
- `MessageWindowChatMemory`.
- `ChatMemoryRepository` và `InMemoryChatMemoryRepository`.
- `MessageChatMemoryAdvisor`.
- Các chat memory repositories JDBC, Cassandra, Neo4j, MongoDB và Redis cùng auto-configuration liên quan.

Spring AI 2.1 cung cấp Session Memory thay thế dựa trên `Session`, `SessionEvent`, `SessionService`, `SessionRepository` và các `SessionAdvisors`.

**Quan trọng:** deprecated không đồng nghĩa bị xóa ngay khi chạy 2.1. Các API legacy vẫn có thể hoạt động trong dòng tương thích; thời hạn loại bỏ ở 3.0 là **kế hoạch nêu trong tài liệu tại thời điểm đối chiếu**, không nên đoán kết quả của release chưa xác minh.

Một thành phần khác có tên gần giống nhưng **không thuộc nhóm deprecated ở thông báo trên** là `VectorStoreChatMemoryAdvisor`. Nó phục vụ truy hồi ký ức ngữ nghĩa từ Vector Store, không phải API lưu các lượt hội thoại tuần tự.

| Dòng được xét | ChatMemory/MessageChatMemoryAdvisor | Session Memory |
| --- | --- | --- |
| Spring AI 1.x | Đường memory được tài liệu dùng rộng rãi | Không suy rằng API 2.1 tồn tại |
| Spring AI 2.0.x | Chọn theo API thực tế của bản đã khóa | Không sao chép ví dụ 2.1 nếu chưa nâng |
| Spring AI 2.1.0 | Legacy còn hoạt động nhưng deprecated | API mới cho session/event log/advisors |
| Spring AI 2.1.x/SNAPSHOT | Đối chiếu changelog/Javadoc bản cụ thể | Có thể có chỉnh sửa; không coi SNAPSHOT là cam kết ổn định |
| Spring AI 3.0 (dự kiến theo roadmap) | Legacy được đánh dấu để loại bỏ | Phải xác minh khi release thực có mặt |

**Luôn xem Maven/Gradle dependency tree và BOM của dự án**, không suy phiên bản Spring AI chỉ từ phiên bản Spring Boot.

## 3. Bản đồ thay thế chính thức — và các điểm không có phép đổi 1:1

| API/khái niệm legacy | API Session Memory 2.1 | Điều kiện/khác biệt |
| --- | --- | --- |
| `ChatMemory` | `SessionService` + view của session | Service quản lý session và event, không chỉ message list |
| `ChatMemoryRepository` | `SessionRepository` | SPI lưu metadata session và append-only event log |
| `InMemoryChatMemoryRepository` | `InMemorySessionRepository` | Test/demo trong RAM; restart mất dữ liệu |
| `JdbcChatMemoryRepository` | `JdbcSessionRepository` | Schema/bảng khác, cần migrate dữ liệu cũ |
| `MessageWindowChatMemory` | `EventFilter.lastN(...)` và/hoặc compaction | Read-time window khác persistent view boundary |
| `chatMemory.add(id, message)` | `sessionService.appendMessage(id, message)` | **Session phải tồn tại**; append event thay vì read–modify–saveAll |
| `chatMemory.get(id)` | `sessionService.getActiveMessages(id)` | Chỉ giống mục đích đọc context; view semantics khác |
| Xem toàn transcript | `sessionService.getMessages(id)` / `getEvents(id)` | Đọc cả event từng bị compaction che |
| `chatMemory.clear(id)` | `sessionService.delete(id)` | Xóa session **và các event**; phải phân quyền |
| `ChatMemory.CONVERSATION_ID` | `MemoryAdvisor.CONVERSATION_ID` hoặc `SessionAdvisors.session(id)` | Key giữ nguyên giá trị |
| `MessageChatMemoryAdvisor.builder(memory)` | `SessionAdvisors.builder(sessionService)` | Trả về **hai Advisor** phối hợp |
| Nạp lịch sử trước model | `SessionMemoryAdvisor` | Hoạt động **mỗi model round** |
| Theo dõi toàn lượt/tool-loop | `SessionTurnAdvisor` | Hoạt động **mỗi ChatClient call**, xử lý compaction và tool-edge cases |
| Memory tùy biến qua `ChatMemory` | Custom `SessionRepository`/decorated `SessionService`/Advisor | Chọn điểm mở rộng theo nhiệm vụ mới |

**Không diễn giải bảng như danh sách lệnh sửa code tự động.** Ví dụ `getActiveMessages` không có nghĩa dữ liệu lưu cũ sẽ tự xuất hiện, và `delete` không xóa Vector Store, transcript ngoài session hay backup.

## 4. Kiến trúc trước và sau chuyển đổi

### Legacy ChatMemory

```mermaid
flowchart TD
    C1[ChatClient] --> A1[MessageChatMemoryAdvisor]
    A1 --> M1[ChatMemory: MessageWindowChatMemory]
    M1 --> R1[ChatMemoryRepository]
    R1 --> S1[(List Message theo conversationId)]
    A1 --> L1[ChatModel]
```

Khi Advisor cần history, nó đọc `ChatMemory.get(id)`; khi lưu thông điệp, `ChatMemory.add(id, ...)` áp dụng chính sách cửa sổ rồi ghi vào `ChatMemoryRepository`. Một repository hỗ trợ các method như `findByConversationId`, `saveAll` và `deleteByConversationId`.

### Session Memory

```mermaid
flowchart TD
    C2[ChatClient] --> T[SessionTurnAdvisor: toàn lượt]
    T --> TC[ToolCallingAdvisor: vòng tool]
    TC --> M2[SessionMemoryAdvisor: từng model round]
    M2 --> SS[SessionService]
    T --> SS
    SS --> R2[SessionRepository]
    R2 --> S2[(Session metadata)]
    R2 --> E2[(Append-only SessionEvent log)]
    E2 --> V[Active view: lọc và compaction]
    M2 --> L2[ChatModel]
```

Ở kiến trúc Session Memory, `SessionRepository` giữ log và metadata, `SessionService` cung cấp thao tác nghiệp vụ/query/compaction, còn Advisor phối hợp với `ChatClient`. **State nằm ở session**, không phải nằm trong một `ChatClient` cụ thể.

### Trách nhiệm không nên gộp

- `ChatClient` điều phối prompt/model; bản thân nó không phải database.
- `SessionTurnAdvisor` không tự nạp toàn bộ history thay `SessionMemoryAdvisor`.
- `SessionMemoryAdvisor` một mình không đảm nhiệm compaction và các trường hợp tool loop kết thúc không có model round.
- `SessionService` là API để truy cập session/event; không phải một ChatModel.
- `SessionRepository` là SPI lưu trữ, không phải nơi đặt toàn bộ chính sách prompt.

## 5. Flat message list khác append-only event log như thế nào?

Memory legacy có thể trông như sau:

```text
Conversation C:
  [User U1, Assistant A1, User U2, Assistant A2]

MessageWindowChatMemory(maxMessages=2):
  add U3, A3 -> repository có thể chỉ còn [U3, A3]
```

Trong Session Memory, một session có log:

```text
seq 1: SessionEvent(MESSAGE, User U1)
seq 2: SessionEvent(MESSAGE, Assistant A1)
seq 3: SessionEvent(MESSAGE, User U2)
seq 4: SessionEvent(MESSAGE, Assistant A2)
seq 5: SessionEvent(MESSAGE, User U3)
seq 6: SessionEvent(MESSAGE, Assistant A3)
```

Một **compaction** để giữ lượt gần nhất sẽ append một event `COMPACTION` định nghĩa active view, **không xóa seq 1–4 khỏi log**. Lần đọc active view có thể thấy U3/A3, trong khi `getEvents` vẫn thấy các event cũ.

| Câu hỏi | Legacy | Session |
| --- | --- | --- |
| Dữ liệu cơ bản | Danh sách message | Các event có ID, timestamp, type, metadata |
| Ghi thêm | Có thể đọc list, merge/cắt, `saveAll` | Append một hay nhiều events |
| Cắt context | `MessageWindowChatMemory` có thể thay list đã lưu | View filter hoặc compaction boundary |
| Xem lịch sử đã nằm ngoài context | Không chắc còn trong repository | Event log còn nếu session chưa bị xóa/hết hạn |
| Hỗ trợ non-message events | Không phải mục tiêu của ChatMemory API | Có thể append custom session events |
| Bộ nhớ công tác vs log nguồn | Có thể trùng nhau | Phân tách rõ log và active view |

**Append-only không có nghĩa bất tử.** `SessionService.delete(id)` xóa session cùng event, và expiry cleanup cũng có thể xóa. Ngoài ra có backup, cache, Vector Store ngoài phạm vi session.

## 6. SessionEvent chứa những gì?

`SessionEvent` đại diện một sự kiện trong vòng đời session, có:

- ID sự kiện: dùng cho correlation và retry.
- `sessionId`: khóa hội thoại.
- Loại sự kiện, ví dụ `MESSAGE` hoặc `COMPACTION`.
- Timestamp và metadata.
- Payload: có thể mang `Message` hoặc dữ liệu nghiệp vụ.
- Dấu hiệu synthetic trong những event do compaction/summarization tạo ra khi thích hợp.

Ví dụ khái niệm:

```text
Session id = "tenant-A:conversation-47"

Event e-001:
  type      = MESSAGE
  message   = UserMessage("Tôi chọn PostgreSQL")
  timestamp = ...
  metadata  = {...}

Event e-002:
  type      = MESSAGE
  message   = AssistantMessage("Đã ghi nhận")
  timestamp = ...

Event e-003:
  type      = COMPACTION
  payload   = CompactionBoundary(...)
```

**Các record minh họa không phải constructor Java của `SessionEvent`.** Dữ liệu event thực có thể chứa tool/media/reasoning parts theo schema phiên bản. Không tự serialise một JSON đơn giản rồi gọi đó là round-trip của `SessionRepository`.

## 7. Session là identity và metadata, không tự chứng minh ownership

`Session` giữ ID, `createdAt`, `expiresAt` và một map metadata. SessionService có thể tạo session với TTL; tài liệu Spring AI 2.1 mô tả default service TTL **60 ngày** nếu request không chỉ định khác.

Nhưng:

- `sessionId` **không** là mã bí mật cấp quyền.
- Metadata như `SessionAttributes.PRINCIPAL_NAME` phục vụ tìm kiếm theo chủ sở hữu khi ứng dụng gắn đúng.
- `findByMetadata(...)` không tự thay thế authorization.
- `expiresAt` là thời điểm hạn dùng; việc **xóa vật lý** session hết hạn cần một tiến trình gọi `deleteExpiredSessions(...)` nếu deployment không tự cấu hình cleanup.
- Nếu dùng `InMemorySessionRepository` trong pod, session không tự được chia sẻ giữa nhiều JVM.

Một ID của session trong module học có thể được namespaced theo tenant, ví dụ `tenantA:thread17`. ID namespace giảm nguy cơ đụng độ nhưng **vẫn phải kiểm tra principal/ownership** trước khi đọc, ghi, export và xóa.

## 8. Năm lớp trách nhiệm trên kiến trúc Session Memory

| Lớp | Trách nhiệm | Khi nào dùng trực tiếp |
| --- | --- | --- |
| `SessionRepository` | Lưu session metadata, event log và version, đọc event theo filter, xóa | Viết adapter storage/test contract backend |
| `DefaultSessionService` | Thực thi `SessionService` trên repository | Cấu hình core service |
| `SessionService` | Tạo/tìm/xóa session, append, đọc active/full, search, compact | Service nghiệp vụ và harness tùy biến |
| `SessionMemoryAdvisor` | Nạp active view và lưu user/tool/model messages trên mỗi model round | ChatClient memory integration |
| `SessionTurnAdvisor` | Bao toàn lượt, chuẩn bị session, giải quyết kết thúc tool không có model round và compaction | ChatClient turn lifecycle |
| `SessionAdvisors` | Builder ghép hai Advisor đúng thứ tự mặc định | Cấu hình tiêu chuẩn, ít lỗi order |

Đừng để controller gọi `SessionRepository.appendEvent` trực tiếp cho mỗi token stream nếu ứng dụng đã có `SessionAdvisors` tự ghi message. Khi đã dùng một owner ghi theo vòng đời, một writer thứ hai có thể tạo bản trùng hoặc tool sequence sai.

## 9. SessionService: các method quan trọng cần biết

Các phương thức trong `org.springframework.ai.session.SessionService` (Spring AI 2.1):

```java
Session create(CreateSessionRequest request);
Session findOrCreate(CreateSessionRequest request);
Session findById(String sessionId);
List<Session> findByMetadata(String name, String value);

void appendEvent(SessionEvent event);
void appendMessage(String sessionId, Message message);
boolean appendEvents(String sessionId,
                     List<SessionEvent> events,
                     long expectedVersion);

List<SessionEvent> getEvents(String sessionId);
List<SessionEvent> getEvents(String sessionId, EventFilter filter);
List<Message> getMessages(String sessionId);
List<Message> getActiveMessages(String sessionId);

long getEventVersion(String sessionId);
CompactionResult compact(String sessionId,
                         CompactionTrigger trigger,
                         CompactionStrategy strategy);

void delete(String sessionId);
int deleteExpiredSessions(Instant before);
List<SessionEvent> searchEvents(String sessionId, EventQuery query);
```

Đây là **danh sách chữ ký rút gọn cho mục đích học**, không phải mã thay thế file interface: các annotation nullability, default methods và imports được lược bỏ.

### Ba kiểu đọc phải phân biệt

- `getEvents(id)`: các sự kiện trong **toàn log**, không chỉ message.
- `getMessages(id)`: các message từ **toàn log**, bao gồm phần đã bị compaction che; không nên dùng nguyên danh sách cho prompt.
- `getActiveMessages(id)`: các message trong **active view**, dùng khi xây ngữ cảnh model theo chính sách session.

Với `EventFilter`, có thể giới hạn kiểu event, message type, số lượng/window, synthetic và active/full view theo mục đích. Không nhầm "đã bị che khỏi prompt" với "đã bị xóa".

## 10. SessionRepository không phải kho lưu list thay thế

`SessionRepository` có hợp đồng:

```text
save(Session) / saveIfAbsent(Session)
findById(sessionId)
findByMetadata(name, value)

appendEvent(SessionEvent)
appendEvents(sessionId, events, expectedVersion)
findEvents(sessionId, EventFilter)
getEventVersion(sessionId)

delete(sessionId)
deleteExpiredSessions(before)
```

Ở repository Session, event log là **append-only** trong vòng đời session. `appendEvent` có semantics idempotent theo ID event trong session; `appendEvents` dùng `expectedVersion` để ghi **một batch có điều kiện**.

Ngược lại, `ChatMemoryRepository.saveAll(conversationId, messages)` của legacy **thay toàn bộ list hiện có**. Dù cả hai đều “lưu lịch sử”, chúng khác lớn về consistency, replay và conflict handling.

### Vì sao không tự làm một adapter `ChatMemoryRepository` cho Session?

Adapter có thể dùng cho giai đoạn chuyển tiếp, nhưng cần xử lý rõ:

- List legacy không có event ID/metadata/timestamp tương ứng.
- `saveAll` theo kiểu replace không có phép tương đương tự nhiên trên append-only log.
- Cắt window legacy không có nghĩa xóa event nguồn.
- Cập nhật system message và tool-call parts phải giữ role/metadata.
- Hai writer có thể gây duplicate nếu gọi `appendMessage` dựa trên mỗi lần `saveAll`.

Không tuyên bố chỉ cần interface adapter là đã tương thích semantics.

## 11. SessionRepository và optimistic concurrency

Repository hỗ trợ:

```java
long observedVersion = sessionService.getEventVersion(sessionId);

// Sau khi đọc snapshot/phân tích các event và xây batch mới:
boolean appended = sessionService.appendEvents(
        sessionId, pendingEvents, observedVersion);

if (!appended) {
    // Session đã có writer khác: đọc lại version/log,
    // xây lại batch với bối cảnh mới, không retry mù.
}
```

`pendingEvents` là danh sách `SessionEvent` **do ứng dụng đã dựng hợp lệ**; đây là đoạn code minh họa transaction boundary, không phải ví dụ tạo event cụ thể.

### Bảo đảm được cung cấp

- Nếu version hiện tại không còn bằng `observedVersion`, batch **không được append**.
- Nếu đúng version, batch được append theo thứ tự trong một thao tác của repository.
- Các bước phục vụ compaction tận dụng cơ chế này.
- `appendEvent` hỗ trợ idempotency dựa trên event ID do caller kiểm soát khi retry.

### Những điều KHÔNG được tự suy

- Mỗi conversation chỉ có một request đang chạy.
- Một ChatModel chỉ được gọi một lần dù timeout.
- Tool side effect có exactly-once.
- Một user turn được append như một transaction đơn ngay cả khi model chưa trả lời.
- Nhiều service/bên ngoài cùng dùng một distributed transaction.

**Log version không thay orchestration theo conversation.** Tài liệu Session Advisors vẫn khuyến nghị **một ChatClient call tại một thời điểm trên cùng session**, đặc biệt với tool loop và các lượt đang đợi người dùng xác nhận.

## 12. Mẫu cấu hình legacy — dành để nhận diện trước khi đổi

Ví dụ theo ChatMemory API:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;

final class LegacyMemorySetup {

    static ChatClient create(ChatModel chatModel) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Gọi với conversation ID:

```java
String answer = legacyClient.prompt()
        .user("Tôi chọn PostgreSQL, hãy ghi nhớ.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedConversationId))
        .call()
        .content();
```

`legacyClient` và `authorizedConversationId` là biến đã được ứng dụng cung cấp, trong đó ID phải được phân quyền. `InMemoryChatMemoryRepository` phù hợp demo/test, **không dùng làm bằng chứng dữ liệu tồn tại qua restart**.

Đây là code **để so sánh**, không phải hướng khuyến nghị cho dự án mới dùng Spring AI 2.1 khi có thể chọn Session Memory.

## 13. Cấu hình Session Memory — core + advisors trong RAM

Đoạn sau theo ví dụ Spring AI **2.1.0**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

final class SessionMemorySetup {

    static ChatClient create(ChatModel chatModel) {
        SessionService sessions = DefaultSessionService.builder()
                .sessionRepository(
                        InMemorySessionRepository.builder().build())
                .build();

        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        SessionAdvisors.builder(sessions).build())
                .build();
    }
}
```

Gọi:

```java
String answer = sessionClient.prompt()
        .user("Tôi chọn PostgreSQL, hãy ghi nhớ.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
```

`SessionAdvisors.session(id)` truyền session ID vào context đúng cách. Một session chưa tồn tại được tạo **khi sử dụng lần đầu** theo integration. Không cần tự `sessionService.findOrCreate` trước mọi lời gọi `ChatClient` khi đã dùng hai Advisors tiêu chuẩn; tự tạo trước chỉ khi nghiệp vụ cần metadata/TTL rõ ngay từ đầu.

### Điều không tự có trong ví dụ

- Dữ liệu bền vững sau restart.
- Authorization cho session ID.
- Cửa sổ ngữ cảnh bị cắt đúng policy của sản phẩm.
- Migration các message legacy.
- Cleanup dữ liệu khi hết TTL.
- Vector Store semantic memory.

## 14. Có thể giữ context key cũ nhưng phải đổi tầng lưu

Spring AI 2.1 giữ tương thích **giá trị key**:

```java
ChatMemory.CONVERSATION_ID
MemoryAdvisor.CONVERSATION_ID
SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY
```

Các constant trên dùng cùng tên context key `"chat_memory_conversation_id"` trong tài liệu Session Advisors.

Vì thế một request legacy dùng:

```java
.advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID,
        authorizedConversationId))
```

có thể được Session Advisors nhận qua cùng key nếu các thành phần đều ở phiên bản tương thích. Tuy nhiên, khi viết code mới, dùng `SessionAdvisors.session(id)` hoặc `MemoryAdvisor.CONVERSATION_ID` để tránh phụ thuộc API deprecated.

**Đừng nhầm tương thích key với tương thích dữ liệu:** đổi Advisor không khiến `JdbcSessionRepository` đọc các bảng `JdbcChatMemoryRepository` cũ. Tài liệu chính thức nói rõ hai hệ này **không dùng chung bảng**.

## 15. Không có session ID mặc định để chia sẻ cho mọi người

Tài liệu Session Advisors yêu cầu session ID ở mỗi request. Thiếu ID, `SessionMemoryAdvisor` ném `IllegalStateException`; đây là một thay đổi an toàn vì default ID chung có thể trộn hội thoại của nhiều user.

```java
String answer = chatClient.prompt()
        .user("Tôi đã lựa chọn gì?")
        .advisors(SessionAdvisors.session(sessionId))
        .call()
        .content();
```

`sessionId` phải do lớp server xác thực hoặc cấp từ nguồn an toàn.

### Không dùng một ID chung

```java
// PHẢN MẪU khi dùng chung giữa nhiều người:
.advisors(SessionAdvisors.session("default"))
```

Nếu nhiều người dùng lưu vào cùng ID, toàn bộ message và tool events có thể bị trộn. Dù ID có UUID đủ dài, **kiến thức về ID không cấp quyền đọc**.

### Tenant ID và metadata

Nếu cần gắn owner, `Session` metadata có thể chứa `SessionAttributes.PRINCIPAL_NAME`. Việc ứng dụng lưu metadata chính xác giúp tìm session theo principal, nhưng **mọi thao tác đọc/ghi/xóa vẫn phải kiểm tra ownership ở service/API**.

## 16. Đối chiếu cửa sổ: maxMessages không phải EventFilter.lastN

Legacy:

```java
MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(20)
        .build();
```

Session Memory:

```java
SessionMemoryAdvisor.builder(sessionService)
        .eventFilter(EventFilter.lastN(20))
        .build();
```

Hai cấu hình **không tương đương tuyệt đối**:

| Tiêu chí | Legacy maxMessages(20) | Session EventFilter.lastN(20) |
| --- | --- | --- |
| Đối tượng giới hạn | Những `Message` còn ở memory | Những `SessionEvent` phù hợp filter |
| Thời điểm | Khi thêm và cắt memory list | Khi **đọc** view cho prompt |
| Log cũ | Có thể không còn trong repository | Vẫn còn trong event log |
| Tool events | Phụ thuộc Advisor placement và backend | Có thể gồm các vòng tool, đủ ID/metadata |
| Ranh giới lượt | Theo chính sách implementation/version | Window được mở rộng về đầu lượt |
| Bảo đảm token | Không; đếm message | Không; đếm event |
| Bảo đảm giới hạn record | Có thể cắt list | Không xóa record chỉ vì read filter |

Ví dụ: `EventFilter.lastN(20)` có thể trả hơn 20 events nếu cần mở rộng đến đầu của lượt chứa tool call. Không nên viết test khẳng định size luôn nhỏ hơn hoặc bằng 20 mà bỏ qua hợp đồng ranh giới lượt.

## 17. Compaction: giữ log, thu nhỏ active view

Một khác biệt lớn của Session Memory là **compaction có lưu dấu vết**:

```text
Trước:
  log:  U1 A1 U2 A2 U3 A3 U4 A4
  view: U1 A1 U2 A2 U3 A3 U4 A4

Sau compaction giữ hai lượt:
  log:  U1 A1 U2 A2 U3 A3 U4 A4 COMPACTION(boundary)
  view: U3 A3 U4 A4
```

`COMPACTION` event chứa boundary chỉ ra những event còn thuộc view. Với summarization, có thể append thêm những synthetic summary events để đại diện phần bị che.

**Khác với `MessageWindowChatMemory`, compaction không xóa event nguồn.** Để thực sự xóa session, dùng `SessionService.delete` và cả deletion workflow ngoài session nếu có Vector Store/cache/backup.

### Khi nào dùng read filter thay compaction?

- `EventFilter.lastN`: mỗi request dùng một read window, không thay persistent active view.
- `SessionService.compact`: ghi một boundary bền vững để **mọi lần đọc active view tiếp theo** dùng cùng phạm vi đã compact.
- `EventFilter` cho request: có thể thu hẹp thêm view cho lời gọi cụ thể.
- Summary compaction: tốn model call/chi phí nhưng giúp giữ các dữ kiện được tóm tắt trong prompt.

Không bật summarizer với API key/chi phí production nếu yêu cầu chỉ là test add/get. Các chiến lược lưu context cần được đánh giá về độ chính xác và rủi ro lộ dữ liệu.

## 18. Cấu hình SessionAdvisors với compaction theo lượt

Ví dụ trích từ mô hình API Spring AI 2.1:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.ai.session.compaction.TurnCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .compaction(
                                new TurnCountTrigger(20),
                                WindowCompactionStrategy.builder()
                                        .lastTurns(10)
                                        .build())
                        .build()
        )
        .build();
```

`chatModel` và `sessionService` là dependency đã cấu hình. Code này thiết lập trigger khi active view vượt **ngưỡng lượt** và giữ gần nhất 10 lượt (trong ranh giới chính sách).

### Tại sao cần thiết lập trigger và strategy cùng nhau?

`SessionTurnAdvisor` đòi cả trigger và strategy nếu sử dụng compaction. Chỉ đặt một trong hai có thể khiến builder `build()` từ chối. Trong kiến trúc tiêu chuẩn, `SessionAdvisors` tạo cặp Advisors; không phải tự thêm `MessageWindowChatMemory` bên ngoài để còn cắt một lần nữa.

### Async compaction

`asyncCompaction(true)` có thể chạy compaction sau khi response đã trả, giảm latency người dùng nhưng tạo cửa sổ thời gian trước khi active view được cập nhật. Tài liệu mô tả một phiên chạy compaction/session trong một Advisor và dùng optimistic version; **đó không phải khóa toàn cục cho mọi ChatClient call cùng session**.

## 19. SessionTurnAdvisor và SessionMemoryAdvisor khác nhau ở cấp nào?

Đây là điểm so sánh quan trọng nhất.

`SessionTurnAdvisor` đứng **ngoài ToolCallingAdvisor** và nhìn toàn bộ một `ChatClient` call. Nó:

- Tìm hoặc tạo session trước khi xử lý lượt.
- Bao quanh vòng tool calling.
- Hoàn thiện các trường hợp tool loop kết thúc không đi qua một model round sau đó, ví dụ `returnDirect`.
- Xử lý các tool calls từ lượt trước còn chưa có results theo policy.
- Kích hoạt compaction sau khi lượt kết thúc.

`SessionMemoryAdvisor` đứng **bên trong ToolCallingAdvisor**, chạy mỗi **model round**. Nó:

- Nạp active view và ghép prompt phù hợp với turn đang chạy.
- Ghi user message hoặc tool result của request vào event log.
- Ghi assistant reply của model, kể cả tool-call-bearing message theo chính sách.
- Dùng `MessageFilter` khi ghi, `EventFilter` khi đọc.
- Bảo vệ tính hợp lệ của tool call/result trong prompt.

| Câu hỏi | SessionTurnAdvisor | SessionMemoryAdvisor |
| --- | --- | --- |
| Chạy khi nào? | Mỗi `ChatClient` call | Mỗi lần model được gọi trong loop |
| Đọc history đưa model? | Không phải nhiệm vụ chính | Có |
| Ghi UserMessage/assistant thường? | Không trực tiếp như memory Advisor | Có |
| Quản lý compaction? | Có | Không |
| Xử lý `returnDirect` không có model round cuối? | Có | Một mình có thể thiếu |
| Chỉ dùng riêng có đủ lịch sử? | Không | Có history nhưng thiếu compaction/edge cases |
| Cách sử dụng khuyến nghị | Đi cùng memory Advisor | Đi cùng turn Advisor qua SessionAdvisors |

**Không coi SessionTurnAdvisor là “ChatMemoryAdvisor thứ hai” rồi chỉ chọn một trong hai.** Đây là hai tầng trách nhiệm khác nhau.

## 20. Vì sao thứ tự Advisor khác mô hình legacy?

Spring AI 2.1 mô tả order mặc định:

| Advisor | Order | Vị trí |
| --- | --- | --- |
| `SessionTurnAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | Ngoài tool loop |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | Bản thân loop |
| `SessionMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 1000` | Bên trong, theo model round |

Giá trị **nhỏ hơn** chạy trước ở chiều request, và phần xử lý response quay ngược ra ngoài.

```mermaid
sequenceDiagram
    participant C as ChatClient
    participant T as SessionTurnAdvisor
    participant L as ToolCallingAdvisor
    participant M as SessionMemoryAdvisor
    participant S as SessionService
    participant A as ChatModel
    participant Tool as Tool Handler
    C->>T: Lượt user
    T->>S: findOrCreate(session)
    T->>L: Bắt đầu tool loop
    L->>M: Model round 1
    M->>S: Read view, append user
    M->>A: Prompt + history
    A-->>M: Assistant(toolCall)
    M->>S: Append assistant tool call
    M-->>L: Tool request
    L->>Tool: Execute tool
    Tool-->>L: Tool result
    L->>M: Model round 2
    M->>S: Append tool result, read view
    M->>A: Prompt với tool result
    A-->>M: Assistant final
    M->>S: Append final answer
    M-->>L: Response
    L-->>T: End tool loop
    T->>S: Compact if triggered
    T-->>C: Final response
```

Sơ đồ mô tả đường thành công, không mô phỏng mọi trường hợp fail, pause hoặc returnDirect. **Đừng gán cùng order cho hai custom Advisors rồi dựa vào thứ tự liệt kê**; nếu dùng Advisor tự viết, phải kiểm tra order thực theo phiên bản.

## 21. Tool calling: session giữ phần trung gian nhiều hơn

Legacy `MessageChatMemoryAdvisor` ở order mặc định thường **nằm ngoài tool loop**. Nó có thể lưu user và assistant cuối, không thấy các message trung gian:

```text
Legacy memory:
  User("Tìm lịch")
  Assistant("Đã tìm lịch ngày mai")
```

Session Memory chạy `SessionMemoryAdvisor` trong loop, nên log có thể lưu:

```text
Session events:
  User("Tìm lịch")
  Assistant(toolCall: calendar.search)
  ToolResponse(calendar.search: ...)
  Assistant("Đã tìm lịch ngày mai")
```

Điều này giúp audit/replay và hiểu tool rounds, nhưng đồng thời:

- Tốn thêm dung lượng/serialization.
- Lưu tool results có thể chứa dữ liệu riêng tư.
- Nếu tool result không có counterpart, prompt có thể bị provider từ chối.
- Summary/context window phải giữ nguyên lượt và quan hệ tool call/result.
- Khi tool tạo side effect, replay event không được hiểu là cần chạy tool lần nữa.

**Điểm kiểm thử:** Không so sánh số message giữa legacy và session như thể cùng một storage contract. So sánh kết quả nghiệp vụ và tính hợp lệ của prompt/tool sequence.

## 22. Cách hệ Session Memory bảo vệ tính hợp lệ của tool-call history

Tài liệu Session Memory 2.1 mô tả:

1. Window đọc mở rộng về **đầu lượt** để không cắt ngang một tool sequence.
2. Guard ở read path loại bỏ các tool-call messages còn thiếu tool results trực tiếp tương ứng hoặc tool results mồ côi.
3. Write path luôn giữ các tool call và tool result cần thiết ngay cả khi `MessageFilter` tùy biến không chấp nhận một số loại message thường.
4. `SessionTurnAdvisor` có thể bổ sung result mô tả khi tool call từ lượt cũ bị bỏ dở, để model lần sau không nhận một tool call không được trả lời.

Các điều này làm Session Memory có khả năng theo dõi vòng tool tốt hơn mặc định legacy. **Nhưng không thay thế nghiệp vụ idempotency:** tool có thể đã thực hiện side effect dù log chưa có result vì lỗi/network timeout.

Nếu cùng session có nhiều request cùng lúc, một request mới có thể hiểu một tool call đang chạy là “bỏ dở” và thêm kết quả giả trong khi tool thật trả về sau. Vì vậy **serialize mỗi session** khi nghiệp vụ cần tính hợp lệ của một hội thoại đang thực thi.

## 23. MessageFilter và EventFilter: cùng chữ “filter” nhưng khác chiều

`EventFilter` dùng khi **đọc** event đã lưu:

```java
SessionMemoryAdvisor.builder(sessionService)
        .eventFilter(EventFilter.lastN(50))
        .build();
```

`MessageFilter` dùng khi **ghi** message vào log:

```java
SessionMemoryAdvisor.builder(sessionService)
        .messageFilter(MessageFilter.skipEmptyMessages())
        .build();
```

| Điểm | EventFilter | MessageFilter |
| --- | --- | --- |
| Thời điểm | Đọc history cho prompt/API | Trước khi persist một message |
| Đối tượng | `SessionEvent` đã tồn tại | `Message` đang được ghi |
| Loại trừ | Dữ liệu còn trong log nhưng không thấy ở view truy vấn | Message bị loại không được lưu vào log |
| Dùng để | lastN, types, active view, synthetic | skip empty, data policy theo message |
| Cẩn trọng | Lọc tool result có thể làm orphan tool call trong view | Filter nhầm có thể mất một phần lịch sử |

### Ví dụ lọc ghi có chính sách

```java
SessionMemoryAdvisor memory = SessionMemoryAdvisor
        .builder(sessionService)
        .messageFilter(
                MessageFilter.skipEmptyMessages())
        .build();
```

Đây là default behavior hữu ích: một assistant message rỗng hoàn toàn (không text, tool call, media) thường không nên phát lại vào prompt, vì một số provider không chấp nhận. Nếu thay MessageFilter tùy biến, nên **compose** với `skipEmptyMessages()` nếu vẫn muốn giữ protection đó.

**Đừng nhầm `MessageFilter` với kiểm duyệt dữ liệu nhạy cảm của tổ chức:** không được cho rằng một filter text đơn giản đã đáp ứng mọi yêu cầu retention và privacy.

## 24. Context keys mới ngoài session ID

Spring AI 2.1 mô tả những context keys:

| Hằng số | Ý nghĩa |
| --- | --- |
| `SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY` | Session ID đang dùng; cùng giá trị key conversation |
| `SESSION_METADATA_CONTEXT_KEY` | Metadata khi tạo session lần đầu |
| `EVENT_FILTER_CONTEXT_KEY` | EventFilter riêng cho request |
| `REQUEST_EVENT_ID_CONTEXT_KEY` | ID event đã lưu user/tool request khi có |
| `RESPONSE_EVENT_IDS_CONTEXT_KEY` | Các ID event assistant trong response context |

Ví dụ một lời gọi có read filter riêng:

```java
String answer = chatClient.prompt()
        .user("Tóm tắt bối cảnh ngắn.")
        .advisors(a -> a
                .param(
                        SessionMemoryAdvisor.SESSION_ID_CONTEXT_KEY,
                        authorizedSessionId)
                .param(
                        SessionMemoryAdvisor.EVENT_FILTER_CONTEXT_KEY,
                        EventFilter.lastN(5)))
        .call()
        .content();
```

**Lưu ý:** các context key không tự xác thực quyền. Khi session đã tồn tại, metadata gửi mới từ request sẽ không tùy tiện thay ownership ban đầu. Và ở đường streaming, các chunk trung gian không tự mang `RESPONSE_EVENT_IDS_CONTEXT_KEY`; phải quan sát aggregate/final response hoặc repository theo contract thật.

## 25. Tạo session có chủ đích trước khi dùng: metadata và TTL

Trong một service cần kiểm soát thông tin session ngay lúc tạo:

```java
import java.time.Duration;
import java.util.Map;

import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.Session;
import org.springframework.ai.session.SessionAttributes;
import org.springframework.ai.session.SessionService;

Session session = sessionService.findOrCreate(
        CreateSessionRequest.builder()
                .id(authorizedSessionId)
                .timeToLive(Duration.ofDays(7))
                .metadata(Map.of(
                        SessionAttributes.PRINCIPAL_NAME,
                        authenticatedPrincipalName,
                        "tenantId", authenticatedTenantId))
                .build());
```

Các biến `authenticatedPrincipalName`, `authenticatedTenantId` và `authorizedSessionId` phải lấy từ lớp server đã xác thực. Không chấp nhận metadata owner do user gửi để tự gán quyền đọc session của người khác.

### Những điều cần biết

- `create` và `findOrCreate` khác nhau: một bên yêu cầu session mới, một bên chấp nhận đã tồn tại.
- Metadata của một session đã có không tự bị thay bởi `findOrCreate` theo cùng request.
- Default TTL của `DefaultSessionService` theo tài liệu 2.1 là 60 ngày nếu không cấu hình khác; tránh mặc định đó phù hợp mọi tổ chức.
- `expiresAt` không tự dọn dữ liệu ngay trên mọi backend; `deleteExpiredSessions(Instant)` cần lịch chạy vận hành.
- Không đặt secret/token vào metadata vì có thể xuất hiện trong DB/log/index.

## 26. Lệnh appendMessage cần session tồn tại

Nếu bạn dùng `SessionService` trực tiếp:

```java
sessionService.findOrCreate(
        CreateSessionRequest.builder()
                .id(sessionId)
                .build());

sessionService.appendMessage(
        sessionId,
        new UserMessage("Tôi chọn PostgreSQL."));

List<Message> active =
        sessionService.getActiveMessages(sessionId);
```

Cách này khác `chatMemory.add(id, message)` trong legacy: `SessionService.appendMessage` ghi **event mới** cho session hiện có, không tự tính “số message còn lại trong window” và thay repository list.

### Chỉ một owner cho cùng một message

Nếu `ChatClient` đã gắn `SessionAdvisors`, đừng tự `appendMessage(sessionId, user)` trước khi gọi `chatClient.prompt().user(user)` rồi cho Advisor ghi lại cùng user. Đó là **double-write**.

Trường hợp thật sự cần ghi event ngoài ChatClient (ví dụ workflow do ứng dụng điều phối), phải xác định rõ ranh giới: event nào đã được ghi, event nào do Advisor còn trách nhiệm và cách chống trùng bằng ID/idempotency.

## 27. Đọc full history và active history với một ví dụ

Giả sử session đã có:

```text
Log:
  U1 A1 U2 A2 U3 A3 [COMPACTION giữ lượt 3]

Active view:
  U3 A3
```

Khi đó:

```java
List<Message> view = sessionService.getActiveMessages(sessionId);
List<Message> allMessages = sessionService.getMessages(sessionId);
List<SessionEvent> fullEvents = sessionService.getEvents(sessionId);
```

- `view` dùng khi xây prompt theo active view.
- `allMessages` phản ánh message trong log, gồm phần đã covered và synthetic summary nếu có.
- `fullEvents` gồm các event không phải message như compaction boundary.

**Không dùng `allMessages` làm prompt mặc định**: khi có compaction, bạn có thể vô tình đưa dữ liệu cũ và summary cùng lúc, phá token budget và semantics view.

### EventFilter.lastN là phép đọc, không làm log ngắn đi

```java
List<SessionEvent> latest =
        sessionService.getEvents(sessionId, EventFilter.lastN(10));
```

Một lần đọc có window không xóa mười nghìn event còn lại; xóa dữ liệu cần gọi API deletion với chính sách/authorization riêng.

## 28. Session recall là tìm kiếm keyword, không đồng nghĩa Vector Store

Spring AI 2.1 có `SessionService.searchEvents(id, EventQuery)`:

```java
List<SessionEvent> found =
        sessionService.searchEvents(
                sessionId,
                EventQuery.keyword("PostgreSQL"));
```

Đây là **keyword search trên log** trong phạm vi session, không tự động embedding/query ANN. Nó có thể tìm message cũ đã bị compaction che khỏi active view.

Khác với:

```java
vectorStore.similaritySearch(
        SearchRequest.builder()
                .query("database đã chọn")
                .topK(5)
                .build());
```

Phép thứ hai là semantic search bằng embedding/vector database; cần filter tenant/conversation và authorization riêng.

### Ba mức “nhớ”

1. **Active view:** model thấy trực tiếp trong prompt gần đây.
2. **Session recall:** tra message cũ trong log theo keyword hoặc công cụ recall, đưa dữ kiện quay lại khi cần.
3. **Vector semantic memory:** tra tri thức/ký ức dẫn xuất theo độ gần embedding, có chi phí và quyền riêng.

Không tự động coi `SessionService` là vector database hoặc xóa `VectorStoreChatMemoryAdvisor` chỉ vì đã chuyển sang Session Memory. Hai hướng phục vụ nhu cầu khác nhau.

## 29. SessionRecallTools và rủi ro truyền ID vào tool context

Session Memory hỗ trợ công cụ `SessionRecallTools` để model tìm kiếm các message đã bị che khỏi active view qua `conversation_search`.

Khác biệt quan trọng: **Advisor context** và **tool context** không tự đồng nhất.

Với `SessionAdvisors.session(sessionId)`, Session Advisors biết ID. Nhưng tool cần ID ở tool context, nếu không nó có thể không biết session nào phải tra cứu. Tài liệu mô tả hai cách:

- Truyền ID vào tool context cho từng call.
- Bật `sessionIdInToolContext(true)` trên `SessionAdvisors`/`SessionTurnAdvisor`.

### Cảnh báo quyền riêng tư

Nếu bật `sessionIdInToolContext(true)`, **mọi tool trong lượt** có thể thấy session ID, kể cả MCP tools nhận metadata tương ứng. Đây không phải lựa chọn bảo mật mặc định nên nó **tắt theo mặc định**.

Với ứng dụng đa tenant, xem session ID là metadata có thể nhạy cảm, không đưa vào mọi tool một cách vô thức. Tool vẫn phải kiểm tra quyền theo principal/tenant đáng tin, không dùng session ID làm bằng chứng sở hữu.

## 30. Session Memory và tool-call confirmation/pause

Những workflow phức tạp có thể dừng để người dùng xác nhận một tool call. Log session giữ event của tool call và quyết định/resume.

Nếu một lượt trước kết thúc còn open tool call mà lượt mới bắt đầu, `SessionTurnAdvisor` có thể ghi một tool result mô tả **chưa có kết quả được ghi**, để prompt mới không có orphan tool call. Điều này **không chứng minh tool chưa hề chạy**: có thể có side effect thực nhưng result chưa được lưu do lỗi.

### Hậu quả khi viết migration

- Không dựa vào số lượng message legacy để suy số lượng event mới.
- Không di chuyển chỉ final assistant text mà bỏ sót tool-call linkage nếu ứng dụng muốn replay phiên tool.
- Kiểm tra behavior khi `returnDirect` hoặc tool-call limit kết thúc loop.
- Serialize request per session nếu tool đang chạy hoặc đang chờ xác nhận.
- Tool effect như đặt lịch/gửi email phải có idempotency ở tool service.

`SessionService` không phải transactional coordinator cho các side effect ngoài database.

## 31. Streaming: đừng suy kết quả từ UI hiển thị

`SessionMemoryAdvisor` và `SessionTurnAdvisor` đều hỗ trợ đường `.stream()`; tài liệu 2.1 mô tả đọc/ghi session được thực thi qua `Scheduler` phù hợp thay vì chặn model streaming thread.

Tuy nhiên:

```text
Model emits:
  chunk 1, 2, 3

Browser displays:
  full text

Client disconnects/cancels before final callback:
  SessionService có thể chưa append assistant final
```

**Các trường hợp cần test riêng:** `onComplete`, `onError`, downstream cancel, storage write fail, stream/tool response aggregation, và readback sau commit.

`RESPONSE_EVENT_IDS_CONTEXT_KEY` không nằm trên **từng streamed chunk**, nên không thể dùng nó để suy rằng mỗi delta đã có event ID persist.

### Không tự subscribe thêm lần thứ hai

`Flux` lạnh có thể gọi model hai lần khi controller vừa `subscribe()` để log vừa trả Flux cho framework subscribe. Điều này có thể tạo hai lượt memory song song dù code “chỉ gọi ChatClient một lần” ở source.

Cách đúng là dùng Reactor `doOnNext/doFinally` trên cùng publisher để quan sát, không tạo một subscription riêng không kiểm soát.

## 32. Dữ liệu cũ không tự di chuyển sang bảng Session

Đây là điều kiện bắt buộc của migration.

Legacy JDBC thường lưu ở cấu trúc như:

```text
SPRING_AI_CHAT_MEMORY
  conversation_id
  content / type / timestamp ... (tùy schema)
```

Session JDBC sử dụng các bảng riêng:

```text
AI_SESSION
  session metadata, expiry, event_version

AI_SESSION_INDEX
  indexed session metadata

AI_SESSION_EVENT
  ordered SessionEvent log
```

Thêm `spring-ai-starter-model-session-jdbc` và thay Advisor không tự chạy quá trình **copy/transformation** từ legacy table sang session event log.

### Kế hoạch dữ liệu

1. Kiểm kê tất cả legacy conversation IDs và owner/tenant.
2. Kiểm tra có transcript đầy đủ hay chỉ có `MessageWindowChatMemory` đã bị cắt.
3. Xác định message type hỗ trợ (User/Assistant/System/Tool).
4. Chọn session ID namespace và owner metadata.
5. Chuyển từng message hiện còn thành `SessionEvent` với ID ổn định; giữ chronology.
6. Quyết định có giữ historical timestamps/source event IDs không, trong phạm vi API cho phép.
7. Đánh dấu phiên bản/mốc cutover, tránh ghi trùng khi chuyển.
8. Đọc lại session mới và đối chiếu role/text/order/tool relations.
9. Kiểm tra hệ thống cũ đã ngừng ghi trước khi chuyển owner sang Session Advisors.
10. Duy trì lộ trình rollback có bảo vệ dữ liệu phát sinh sau cutover.

**Không thể khôi phục những message đã bị legacy window xóa từ lâu nếu không có nguồn transcript/backup hợp lệ.** Session Memory không tái tạo dữ liệu chưa tồn tại.

## 33. Một migration không nên thay toàn bộ hệ thống trong một bước

```mermaid
flowchart TD
    P[Preflight: BOM, backend, schema, policy] --> I[Inventory legacy IDs + ownership]
    I --> B[Backfill session events trong kho mới]
    B --> V[Verify order, role, data scope]
    V --> G{Coverage đạt?}
    G -->|Chưa| R[Fix importer hoặc định nghĩa phần dữ liệu thiếu]
    R --> B
    G -->|Đạt| C[Chặn ghi cũ/thiết lập cutover]
    C --> N[Chuyển ChatClient sang SessionAdvisors]
    N --> T[Canary test + monitoring]
    T --> D{Pass?}
    D -->|Không| X[Rollback có đối chiếu event mới]
    D -->|Có| S[Kiểm tra retention, backup, decommission legacy]
```

### Bốn khối công việc song song về mặt kế hoạch

- **Schema & storage:** chọn SessionRepository hỗ trợ, tạo bảng/index.
- **Prompt behavior:** so sánh history được gửi model trước/sau.
- **Tool & streaming:** test các vòng, cancellation và response persist.
- **Governance:** quyền riêng tư, session TTL, xóa/backup, dữ liệu tạm.

Không cần chạy hai bộ Memory Advisors trên **cùng request** để “chắc ăn”: chúng có thể cùng nạp history và cùng ghi U/A. Có thể chạy canary riêng biệt trên client/kho khác nhau **có kiểm soát**, nhưng phải định nghĩa owner và quyền đọc chính xác.

## 34. Cẩn thận với dual-write trong migration

Một ý tưởng nguy hiểm:

```java
ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build(),
                SessionAdvisors.builder(sessionService).build()
        )
        .build();
```

Đoạn này chỉ là **phản mẫu kiến trúc**, không nên copy như code hoàn chỉnh; các overload `defaultAdvisors` nhận List/Advisor theo phiên bản có thể không nhận hai loại cùng cách trên. Vấn đề chính là **hai hệ thống cùng chủ động nạp/ghi lịch sử**.

Hệ quả:

- Prompt có thể chứa history trùng lặp.
- Một user request bị lưu hai lần ở hai hệ hoặc lặp trong cùng event log.
- Một bên ghi assistant trước khi bên kia fail.
- Tool messages có thể khác nhau vì vị trí Advisor trong loop.
- Rollback khó xác định nguồn nào là chính.

### Nếu bắt buộc shadow migration

Hãy thiết kế **out-of-band copier/shadow read** có kiểm tra ID/turn ownership, không gắn hai memory Advisors như những writer ngang quyền trong cùng chain. Nếu doanh nghiệp cần dual-write, phải có idempotency/transactional outbox, xác minh side effects và reconciliation đầy đủ — vượt khỏi cấu hình mặc định.

## 35. Kho Session JDBC: các backend hiện hỗ trợ và giới hạn

Theo tài liệu Spring AI **2.1.0**:

- `spring-ai-session-jdbc` hỗ trợ **PostgreSQL, MySQL, MariaDB, Microsoft SQL Server và H2**.
- `spring-ai-starter-model-session-jdbc` mang JDBC starter và auto-configuration.
- `spring-ai-session` chứa core service/repository.
- `spring-ai-session-advisor` tích hợp `ChatClient`.
- Những repository session cho Cassandra, Neo4j, MongoDB, Redis và một số dialect khác **được lên kế hoạch**, không tự coi đã có trên chính 2.1.0.

Một hệ legacy đang chạy MongoDB/Redis có thể **không có bản thay thế session repository 1:1** trên version cụ thể. Có ba hướng:

1. Duy trì API legacy trong thời gian được hỗ trợ, lên lịch migration.
2. Triển khai `SessionRepository` tương thích contract trên backend hiện dùng.
3. Chuyển sang một backend session được hỗ trợ, ví dụ JDBC, kèm migration dữ liệu và kiểm thử.

Không chọn giải pháp chỉ dựa vào tên lớp “Repository”. Phải kiểm tra schema, transaction, message/tool serialization, SLA và công cụ backup.

## 36. Khai báo JDBC starter đúng dòng

Maven (dự án phải có Spring AI BOM và DataSource được cấu hình riêng):

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>
```

Ví dụ cấu hình dành cho **môi trường phát triển**, khi muốn auto-init schema:

```properties
spring.ai.session.repository.jdbc.initialize-schema=always
```

**Không tự bật `always` ở production** nếu tổ chức dùng Flyway/Liquibase hoặc policy migrations có kiểm soát. Spring AI cung cấp schema scripts cho dialect tương ứng, có thể đưa chúng vào migration tool theo cách quản trị của dự án.

### Cấu hình thủ công nếu không dùng starter

```java
import org.springframework.ai.session.SessionRepository;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.jdbc.JdbcSessionRepository;

SessionRepository repo = JdbcSessionRepository.builder()
        .dataSource(dataSource)
        .build();

SessionService sessionService = DefaultSessionService.builder()
        .sessionRepository(repo)
        .build();
```

`dataSource` là dependency JDBC đã cấu hình. Nếu đã có bean auto-configured, đừng tạo thêm một `SessionService` dùng repository khác mà không chủ ý; ChatClient có thể ghi vào bean A trong khi diagnostics đọc bean B.

## 37. Session expired không có nghĩa dữ liệu đã bị xóa ngay

Một session có `expiresAt` nhưng không nên ngầm coi TTL đồng nghĩa physical deletion tức thì.

```java
int deletedCount = sessionService.deleteExpiredSessions(
        java.time.Instant.now());
```

Tài liệu Spring AI 2.1 nói rõ việc cleanup này **không được tự gọi mặc định bởi method**, nên deployment cần scheduler/maintenance phù hợp.

### Kịch bản lỗi

```text
Session expiresAt=2026-12-01T00:00:00Z
Server date=2026-12-02
JDBC still holds AI_SESSION_EVENT rows
No cleanup job has run.
```

Trong trường hợp này, người quản trị có thể tưởng rằng TTL đã bảo đảm xóa mọi bản ghi. Nhưng expiry là điều kiện, còn deletion là một thao tác vận hành riêng. Cần đo tuổi oldest-expired session, thời điểm cleanup cuối, lỗi cleanup và backup retention.

**Xóa session không tự xóa các mẩu ký ức đã được ghi sang Vector Store**, không xóa logs/cache/provider data hoặc backup; phải có deletion workflow theo data lineage.

## 38. Session Memory và bảo mật đa tenant

Mỗi request phải có session ID đã được phê duyệt từ server. Ở tầng API:

```text
HTTP request
  -> Authenticate principal
  -> Resolve tenant
  -> Verify session owner / permission
  -> Build sessionId đã được phép
  -> SessionAdvisors.session(sessionId)
  -> ChatClient.call/stream
```

**Chỉ có metadata `SessionAttributes.PRINCIPAL_NAME` không tạo security boundary.** Repository cung cấp tìm kiếm theo metadata để ứng dụng có thể liệt kê session; service phải kiểm tra quyền khi sử dụng.

### Những điều cần test

- User A không đọc được session của B dù biết ID.
- User A không xóa/append vào session của B.
- Tenant A và tenant B không chia sẻ raw ID dẫn tới collision.
- Một request thiếu ID fail closed.
- Tool context không gửi session ID cho MCP tool ngoài ý muốn.
- Event search chỉ đọc session đã được xác thực.
- Debug logs không in toàn bộ prompt/session events.
- Deletion cleanup không làm lộ dữ liệu người dùng.

Nếu ChatClient nằm sau một proxy hoặc service khác, xác thực không được chỉ dựa vào header user ID chưa được tin cậy.

## 39. Concurrency: append-only không tự bảo đảm đúng thứ tự turn

So với kiểu `findByConversationId` → `saveAll`, append-only version checking giúp giảm một số lost updates khi các writer áp dụng contract đúng.

Nhưng hãy xét:

```text
T0: U1 bắt đầu tool call, chờ xác nhận
T1: U2 được gửi cùng session trước khi U1 kết thúc
T2: SessionTurnAdvisor thấy tool call cũ chưa có result
T3: Tool thật của U1 trả về
```

U2 có thể gây sự kiện “no result recorded” cho một tool call tưởng đã bỏ dở; kết quả thật đến sau trở thành phần trùng hoặc không hợp lệ. Log version giúp ngăn một số race, **nhưng không biết turn nào còn đang chạy**.

Chính tài liệu Session Advisors khuyến nghị **mỗi session chỉ có một call đang chạy** để đảm bảo tool-call integrity.

### Cách thực thi

- Queue tuần tự theo `sessionId` hoặc lock/lease phù hợp distributed deployment.
- Idempotency key cho mỗi user turn.
- Version-based state transition khi điều phối.
- Không chỉ dùng `synchronized` trong một JVM nếu chạy nhiều replica.
- Có timeout/cancel semantics rõ cho stream và pause.
- Test hai request có thời gian hoàn thành đảo ngược.

## 40. Tính nhất quán khi model hoặc repository lỗi

Trong `SessionMemoryAdvisor`, request user/tool result có thể được append **trước** khi model trả response; assistant output append sau khi có response hợp lệ. Đây vẫn là **hai thời điểm ghi**.

Vì vậy:

| Lỗi | Hệ quả có thể thấy |
| --- | --- |
| Session create/find lỗi | Không thể nạp history hoặc bắt đầu theo flow |
| Append request lỗi | Model có thể chưa được gọi qua advisor chain |
| Model timeout sau append user | Log có U nhưng không có assistant cuối |
| Model thành công, append assistant lỗi | Model đã tạo output nhưng event reply chưa được xác nhận |
| Streaming cancel trước callback final | UI có delta nhưng event assistant có thể thiếu |
| Tool side effect xong nhưng final model lỗi | Tool đã thay đổi thế giới, log có thể thiếu final reply |
| Async compaction lỗi | User call có thể thành công, view compaction chưa thay |
| HTTP response gửi lỗi sau session append | Log có thể đầy đủ dù browser chưa nhận |

Session Memory cải thiện event integrity, nhưng không tự tạo distributed ACID transaction bao trùm ChatModel, tools, repository và UI.

### Không coi mọi timeout là FAILED chắc chắn

Nếu DB hoặc provider timeout sau khi đã commit/hoàn tất, trạng thái thực có thể chưa biết. Với ứng dụng cần exactly-once effects, phải có request/turn ledger, event IDs, reconciliation và policy retry độc lập.

## 41. Một ma trận kiểm thử tương thích cho migration

| Case | Cấu hình | Kỳ vọng cần xác minh |
| --- | --- | --- |
| C1 | Legacy message list U1/A1 | Đọc đúng ở legacy |
| C2 | Session event log U1/A1 | Đọc đúng ở `getActiveMessages` |
| C3 | Nâng client nhưng chưa chuyển bảng | Không ngộ nhận session đã có legacy history |
| C4 | Backfill data sang SessionRepository | Role, order, owner và text khớp |
| C5 | Session mới không có metadata owner | API từ chối đọc nếu không rõ quyền |
| C6 | Hai users dùng cùng raw session ID | Không trộn dữ liệu |
| C7 | ChatClient không truyền session ID | Advisor ném lỗi theo 2.1 |
| C8 | `EventFilter.lastN(2)` | Window theo **lượt**, không cắt tool pair |
| C9 | Compaction giữ 2 lượt | View ngắn, log cũ vẫn còn |
| C10 | `SessionService.delete(id)` | Session/event không còn trong active store |
| C11 | Session expired | Cleanup job mới xóa theo policy |
| C12 | SessionMemoryAdvisor alone | Có history, không tự có compaction/returnDirect result |
| C13 | SessionTurnAdvisor alone | Không có memory history đầy đủ |
| C14 | SessionAdvisors combined | Tool rounds và compaction đúng |
| C15 | Tool call + tool response | Không có orphan tool call ở prompt |
| C16 | Tool `returnDirect` | Result được ghi theo SessionTurnAdvisor contract |
| C17 | Tool result thiếu | Read guard xử lý theo policy |
| C18 | Stream complete | Assistant event/readback hợp lệ |
| C19 | Stream cancel/error | Không giả assistant hoàn chỉnh |
| C20 | Concurrent turns same ID | Có serialization/expected-version behavior |
| C21 | Vector semantic memory tồn tại | Không nhầm session search với vector retrieval |
| C22 | Delete session, vector còn | Deletion workflow riêng phát hiện |
| C23 | Missing/blank assistant | MessageFilter đúng policy |
| C24 | Custom EventFilter | Không làm mất log data |
| C25 | JDBC session DB restart | Dữ liệu tồn tại; in-memory thì không |
| C26 | Backup restore từ trước cutover | Phải replay quyền xóa/cutover và reconcile |
| C27 | Upgrade SNAPSHOT/patch | API/build/tests theo BOM thực chạy |

Đối với test session, dùng `InMemorySessionRepository` cho unit test nhanh; thêm `JdbcSessionRepository`/backend thật cho contract test persistence, version và concurrency.

## 42. Ví dụ test SessionService trong RAM không dùng model

Một test JUnit 5 đơn giản:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.session.CreateSessionRequest;
import org.springframework.ai.session.DefaultSessionService;
import org.springframework.ai.session.InMemorySessionRepository;
import org.springframework.ai.session.SessionService;

class SessionServiceBasicsTest {

    @Test
    void appendReadAndDelete() {
        SessionService service = DefaultSessionService.builder()
                .sessionRepository(
                        InMemorySessionRepository.builder().build())
                .build();

        String id = "test-session-42";

        service.findOrCreate(
                CreateSessionRequest.builder().id(id).build());

        service.appendMessage(id, new UserMessage("Xin chào"));
        assertEquals(1, service.getActiveMessages(id).size());
        assertEquals(1, service.getMessages(id).size());

        service.delete(id);

        assertNull(service.findById(id));
        assertTrue(service.getEvents(id).isEmpty());
    }
}
```

Bài test này xác nhận **API SessionService cơ bản**, không kiểm tra model/Advisor streaming, tool loop, JDBC hay tính nguyên tử xuyên provider.

### Cách tránh flaky test

- Tạo repository mới cho mỗi test, không dùng static state.
- Gắn session ID riêng cho fixture.
- Dùng fake ChatModel có output xác định khi test Advisor.
- Không assert timestamp sinh tự động bằng equality đến mili/nano nếu không cố định clock.
- Khi test async compaction, chờ trạng thái view/trigger bằng bounded await, không dùng `Thread.sleep` tùy ý.
- Với JDBC, dùng DB/container test có cleanup theo scope.

## 43. Integration test SessionAdvisors với ChatClient

Mục tiêu: chứng minh hai Advisors đã gắn đúng và storage nhận lượt.

```text
Arrange:
  SessionService trên InMemorySessionRepository
  Fake ChatModel trả "A1", rồi "A2"
  ChatClient.defaultAdvisors(SessionAdvisors.builder(service).build())
  sessionId = "test-advisors"

Act:
  call1: User("U1") -> model A1
  call2: User("U2") -> model A2

Assert:
  getActiveMessages(sessionId):
    U1, A1, U2, A2 (theo policy/filter)
  SessionEvents có event IDs ổn định.
  Không có duplicated messages trong prompt lượt 2.
  session khác không bị tác động.
```

### Thử tool loop

Dùng fake tool + fake model:

```text
User U1
  Model round 1 -> Assistant(toolCall)
  Tool -> ToolResponse
  Model round 2 -> Assistant("Xong")
```

Assert log có đúng role/order/tool IDs và prompt round 2 hợp lệ. Khi một tool `returnDirect`, xác minh SessionTurnAdvisor lưu result dù không có thêm model round.

**Nếu chỉ unit test SessionMemoryAdvisor riêng**, đừng suy rằng đã kiểm thử compaction hoặc cleanup toàn lượt. Phải test cặp Advisors đúng hành vi sản phẩm.

## 44. Kiểm thử compaction không xóa dữ liệu cũ

Một bài lab cho session:

```text
Session events:
  U1, A1, U2, A2, U3, A3, U4, A4

Trigger:
  more than 3 turns

Strategy:
  keep last 2 turns

Expected:
  getActiveMessages(id): U3, A3, U4, A4
  getEvents(id): vẫn chứa U1,A1,U2,A2 và COMPACTION event
  getMessages(id): còn các message từ toàn log
```

Ví dụ lời gọi tường minh:

```java
CompactionResult result = sessionService.compact(
        sessionId,
        new TurnCountTrigger(3),
        WindowCompactionStrategy.builder()
                .lastTurns(2)
                .build());
```

`CompactionResult` có các thông tin về sự kiện bị covered/preserved và trạng thái unchanged. Kỳ vọng cụ thể dựa trên số lượt không synthetic, ranh giới tool và cách trigger tính ngưỡng.

**Không xóa những message cũ bằng cách ép `getActiveMessages` trả rỗng.** Đó chỉ là thay view, không phải policy xóa dữ liệu.

## 45. VectorStoreChatMemoryAdvisor không bị thay bằng SessionAdvisors

Hai Advisor có mục đích khác:

- `SessionAdvisors` lưu **cấu trúc tiến trình hội thoại** theo event, mang history gần nhất và tool rounds.
- `VectorStoreChatMemoryAdvisor` truy hồi **ký ức ngữ nghĩa liên quan**, sử dụng embedding/Vector Store để tìm document.
- Vector Store cần lifecycle document, metadata filter tenant/conversation, quy tắc không lưu dữ liệu nhạy cảm, re-embedding khi đổi model và deletion riêng.

Có thể thiết kế hệ dùng **cả Session Memory lẫn semantic memory**, nhưng phải tránh:

- Nạp cùng nội dung hai lần vào prompt.
- Truy hồi vector không filter theo tenant/user.
- Tự ghi semantic fact từ mỗi U/A mà không có policy retention.
- Giả định `sessionService.delete(id)` tự xóa vectors.
- Cho `SessionRecallTools` và vector search cùng trả dữ liệu dài vượt token budget.

**Session keyword recall không bằng semantic retrieval.** Người học cần tách hai lớp để tối ưu relevance, chi phí và quyền riêng tư.

## 46. Checklist khi chuyển đổi production

| Hạng mục | Trạng thái phải được chứng minh |
| --- | --- |
| Spring AI BOM đúng | Có API Session 2.1 tương thích Spring Boot |
| Deprecated list đã kiểm kê | Không còn phụ thuộc legacy không chủ đích |
| `spring-ai-session` và advisor module | Đúng dependency |
| Session storage đã chọn | In-memory cho test, JDBC/backend phù hợp production |
| JDBC schema | Có AI_SESSION/INDEX/EVENT và migration kiểm soát |
| Legacy data migration | Đã import hoặc khai báo không khả dụng |
| Owner/tenant mapping | Có authorization trước read/write/delete |
| Session ID | Bắt buộc, không dùng shared default |
| Session TTL/cleanup | Có scheduler và retention policy |
| Active view | Đúng EventFilter/window/compaction |
| Tool calls/results | Không orphan, không nhân side effects |
| Turn ordering | Serialize session hoặc policy concurrency rõ |
| Stream complete/error/cancel | Persist semantics theo contract |
| Tracing/event IDs | Quan sát request/response không log PII |
| Async compaction | Có failure handling và visibility policy |
| Vector Store | Truy hồi bảo mật và xóa độc lập |
| Backups | Restore không hồi sinh dữ liệu đã xóa |
| Rollback | Có cách reconcile turn mới sau cutover |
| CI tests | Unit SessionService + integration ChatClient/backend |
| Documentation | User/ops biết behavior mới và giới hạn |

## 47. Bài thực hành chuyển đổi có kiểm chứng

### Bước 1 — ghi nhận hiện trạng

Liệt kê trong tài liệu kiến trúc (không sửa repo ngoài phạm vi bài) Spring AI BOM, ChatMemory implementation, repository, maxMessages, loại ChatModel, tool calls, streaming, dữ liệu lưu và số lượng conversations.

### Bước 2 — xác định khả năng lưu trữ mới

Dùng `InMemorySessionRepository` trong test. Nếu chạy production, đối chiếu `JdbcSessionRepository` hoặc adapter custom, không mặc định Mongo/Redis session store đã tồn tại ở 2.1.0.

### Bước 3 — cấu hình SessionService

Tạo `DefaultSessionService.builder().sessionRepository(...).build()`. Kiểm tra `findOrCreate`, `appendMessage`, `getActiveMessages`, `getMessages`, `delete` theo phạm vi test.

### Bước 4 — thay Advisor

Thay `MessageChatMemoryAdvisor` bằng `SessionAdvisors.builder(sessionService).build()` trên client dành riêng cho test. Không để hai nhóm Advisor cùng ghi history trong một chain.

### Bước 5 — truyền session ID

Dùng `.advisors(SessionAdvisors.session(sessionId))`. Thử thiếu ID để xác minh fail closed. Thử cùng raw ID ở hai tenant và bảo đảm security layer chặn/namespace đúng.

### Bước 6 — test hai lượt đơn giản

Dùng fake ChatModel. Assert U1,A1,U2,A2 theo active view và `getEvents`. Xác minh câu hỏi lượt sau chỉ có history một lần.

### Bước 7 — test cửa sổ

Dùng `EventFilter.lastN` để hiểu read filter, rồi cấu hình compaction `TurnCountTrigger` + `WindowCompactionStrategy.lastTurns`. So sánh active view và toàn log trước/sau.

### Bước 8 — test tool loop

Cho model gọi một tool test rồi trả final text. Đọc `SessionEvent` để kiểm tra tool call/result pairing, không chỉ final assistant string.

### Bước 9 — test streaming

Dùng Flux giả phát ba chunks rồi complete/error/cancel. Kiểm tra commit và event IDs; không lưu partial thành assistant hoàn chỉnh nếu policy không cho phép.

### Bước 10 — test storage bền vững

Dùng JDBC repository test, restart service/bean, xác nhận session/event còn. Test database version concurrency và schema upgrade, không dùng RAM như bằng chứng durability.

### Bước 11 — kiểm tra migration history

Backfill một conversation legacy chỉ chứa U/A, kiểm tra order/role, ghi nhận những message đã bị eviction không thể khôi phục. Thử request mới sau import.

### Bước 12 — kiểm tra deletion và rollback

Xóa session test, xác minh event log trong kho active không còn; kiểm tra Vector Store/cache riêng. Lập runbook restore từ backup trước cutover nhưng phải apply deletion events/ledger trước khi phục vụ.

### Bước 13 — đo token và chi phí

So sánh prompt token giữa legacy 20 messages và Session Memory có tool rounds/lastN/compaction. Nếu dùng summarizer, đo thêm model cost và tính đúng sai của summary.

### Bước 14 — bàn giao

Tài liệu hóa mọi khác biệt chưa tương đương, cách truy vết bằng session event ID, chính sách retention và kiểm thử regression cho những bản Spring AI nâng cấp tiếp theo.

## 48. Các lỗi hay gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Thay Advisor xong “mất” history | Kho mới không đọc legacy table | Migration/dual-read plan, không giả định tự chuyển |
| Session chỉ tồn tại một lần gọi | In-memory repository khác instance/pod | Chọn backend bền vững |
| `getActiveMessages` thiếu message | EventFilter, compaction, write filter | So sánh `getEvents`/`getMessages` |
| Session có mọi message nhưng prompt quá dài | Không cấu hình window/compaction | TokenCountTrigger/strategy và budget |
| Cắt tool call mất tool result | Filter custom sai hoặc backend serialization | Test tool pairing/read guard |
| Tool `returnDirect` thiếu result | Chỉ gắn SessionMemoryAdvisor | Dùng cả SessionTurnAdvisor |
| Không có memory nhưng chỉ gắn SessionTurnAdvisor | Turn advisor không nạp history | Gắn SessionMemoryAdvisor |
| Missing session ID | `SessionAdvisors.session(id)` chưa được truyền | Truyền ID đã phân quyền mỗi request |
| Hai người thấy chung history | Dùng ID chung/không check ownership | Namespaced ID + authorization |
| Session event bị ghi hai lần | Manual append cộng SessionAdvisors tự ghi | Một owner ghi |
| Context lặp trong prompt | Gắn legacy + session memory cùng chain | Không dual memory advisor |
| Data không bị xóa khi quá TTL | Thiếu cleanup `deleteExpiredSessions` | Scheduler và retention monitoring |
| DB có bảng cũ mà không có session | Starter mới tạo schema riêng | AI_SESSION/INDEX/EVENT, import |
| MongoDB repo cũ không chạy với Session | Backend thay thế chưa hỗ trợ trong release | Custom SessionRepository hoặc migrate backend |
| Read-after-write lúc load balance bị thiếu | InMemory repo/pod khác hoặc replication | Backend và topology |
| Async compaction lỗi nhưng chat OK | Best-effort compaction | Metric/log và retry policy |
| Khi stream stop có user nhưng không có assistant | Cancellation trước aggregate | Reactor terminal signal và readback |
| `appendEvents` trả false | Stale expectedVersion | Reload/rebuild batch |
| Tool chạy hai lần sau retry | Không có idempotency phía tool | Tool request IDs và status |
| Custom `ChatMemory` không nâng được | Semantics list replace khác event append | Thiết kế Session adapter |
| Vector memory còn dữ liệu cũ sau xóa session | Kho độc lập | Deletion workflow và lineage |
| Build fail sau upgrade | Dependency/BOM/package chưa đồng bộ | Javadoc 2.1 stable + dependency tree |

## 49. Câu hỏi tự đánh giá

1. Vì sao không thể coi `SessionService` chỉ là `ChatMemory` đổi tên?
2. `ChatMemoryRepository.saveAll` khác `SessionRepository.appendEvent` thế nào?
3. Thành phần legacy nào deprecated từ Spring AI 2.1.0?
4. `VectorStoreChatMemoryAdvisor` có thuộc danh sách deprecated này không?
5. `SessionAdvisors` tạo bao nhiêu Advisor và trách nhiệm của mỗi Advisor?
6. Vì sao `SessionMemoryAdvisor` chạy trong tool loop, còn `SessionTurnAdvisor` chạy ngoài?
7. Nếu chỉ gắn `SessionTurnAdvisor`, chuyện gì xảy ra với history?
8. Nếu chỉ gắn `SessionMemoryAdvisor`, chuyện gì thiếu với `returnDirect` hoặc compaction?
9. `EventFilter.lastN(20)` khác `MessageWindowChatMemory.maxMessages(20)` thế nào?
10. Compaction có xóa các `SessionEvent` đã covered không?
11. `getMessages` và `getActiveMessages` khác nhau ở phạm vi nào?
12. Vì sao `sessionService.delete(id)` không xóa ký ức ở Vector Store?
13. Key `ChatMemory.CONVERSATION_ID` có thể tiếp tục hoạt động với Session Advisors vì sao?
14. Giữ nguyên context key có đồng nghĩa dữ liệu legacy tự được migrate không?
15. Mục đích của `SessionAttributes.PRINCIPAL_NAME` là gì?
16. `findByMetadata` có thay thế authorization không?
17. Tại sao session ID thiếu phải fail closed?
18. Mục đích của `appendEvents(..., expectedVersion)` là gì?
19. Optimistic version có đủ để cho hai ChatClient calls/tool loops cùng session chạy đồng thời không?
20. Vì sao Session event log có thể chứa nhiều record hơn flat memory legacy?
21. Cách nào tìm lại message cũ đã bị compaction che khỏi prompt?
22. Session recall có dùng embedding/vector search không?
23. Khi bật `sessionIdInToolContext(true)`, dữ liệu ID có thể bị truyền đến đâu?
24. Phiên bản 2.1.0 hỗ trợ những dialect `JdbcSessionRepository` nào?
25. Tại sao cần scheduler xóa session đã hết `expiresAt`?
26. Khi model stream bị cancel, sự kiện assistant đã được ghi chưa?
27. Nếu migrate repository nhưng không migrate dữ liệu, hệ thống thấy gì?
28. Vì sao chạy hai Memory Advisors trên cùng ChatClient có thể gây lặp?
29. Vì sao rollback cần xử lý session events được tạo sau cutover?
30. Các kiểm thử nào cần có trước khi tắt legacy repository?

## 50. Kết luận: chuyển tư duy từ danh sách message sang session event lifecycle

**Sự khác biệt cốt lõi giữa hai API không nằm ở cách đặt tên.** `ChatMemory` và `ChatMemoryRepository` giải quyết lưu/truy xuất danh sách thông điệp theo conversation ID, có thể áp một cửa sổ được ghi lại như trạng thái mới. `SessionService` và `SessionRepository` quản lý **identity session, event log, version và active view**; compaction giúp ngữ cảnh gọn đi trong khi event nguồn vẫn có thể được tra cứu lại.

**`SessionAdvisors` là một cặp phối hợp.** `SessionTurnAdvisor` làm việc ở ranh giới toàn lượt và xử lý compaction/tool-edge cases; `SessionMemoryAdvisor` nạp history và lưu request/response theo từng model round. Chỉ gắn một trong hai không tương đương cấu hình chuẩn; gắn thêm Memory Advisor legacy trên cùng request lại gây nguy cơ hai owner ghi.

Khi nâng lên Spring AI 2.1+, hãy **khóa BOM, chọn SessionRepository thực có hỗ trợ, kiểm tra session ID đã được phân quyền, chuyển dữ liệu cũ bằng kế hoạch riêng, định nghĩa window/compaction, test tool/stream/concurrency và quản lý retention/deletion**. Không tuyên bố migration hoàn thành chỉ vì IDE không còn cảnh báo deprecated.

Trong module **SPRING_AI_MEMORY_ADVISORS**, mục tiêu cuối không phải dùng API mới bằng mọi giá, mà là **giữ đúng lịch sử, tránh lộ dữ liệu, bảo toàn tính hợp lệ của tool messages và có thể phục hồi qua các lần nâng phiên bản**.

## Tài liệu tham khảo chính thức

- [Spring AI 2.1 – Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): kiến trúc session, event log, module/starter, in-memory và JDBC.
- [Spring AI 2.1 – ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, order, tool loop, context keys, `MessageFilter`/`EventFilter`.
- [Spring AI 2.1 – Session Concepts](https://docs.spring.io/spring-ai/reference/api/session/concepts.html): metadata, event types, active view, turns.
- [Spring AI 2.1 – Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html): trigger/strategy, window theo lượt, compaction boundary và summary.
- [Spring AI 2.1 – Event Filtering](https://docs.spring.io/spring-ai/reference/api/session/event-filter.html): filter khi đọc, active vs full log, lastN window.
- [Spring AI 2.1 – Recall](https://docs.spring.io/spring-ai/reference/api/session/recall.html): `searchEvents`, `EventQuery` và `SessionRecallTools`.
- [Spring AI 2.1 – JDBC Repository](https://docs.spring.io/spring-ai/reference/api/session/jdbc.html): các bảng `AI_SESSION`, `AI_SESSION_EVENT`, dialects, serialization và transaction.
- [Spring AI 2.1 – Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): event types, version checking và custom Advisors/services.
- [Spring AI – Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): API legacy, deprecation và sự khác biệt với Vector Store memory.
- [Spring AI – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thông báo deprecated từ 2.1.0 và lộ trình 3.0.
- [Spring AI – Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): bảng mapping và lưu ý hai hệ JDBC không dùng chung tables; cần đối chiếu stable release với tài liệu SNAPSHOT.
- [Spring AI 2.1 Javadoc – SessionService](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionService.html): method thực.
- [Spring AI 2.1 Javadoc – SessionRepository](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/SessionRepository.html): append, event version, delete, expiry.
- [Spring AI 2.1 Javadoc – SessionAdvisors](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/session/advisor/SessionAdvisors.html): package, builder và helper truyền session ID.
- [Spring AI – Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vị trí Memory Advisor legacy và tool loop.

*Các đoạn code minh họa API Spring AI 2.1.0 hoặc API legacy có phân biệt rõ. Người học cần kiểm tra BOM, Java/Spring Boot version và Javadoc của release thực dùng; những tính năng mới ở SNAPSHOT không tự được coi là có trong production. Nội dung local được viết trong STEP 4, còn Content QA học thuật và integration/compile tests thuộc STEP 6 của quy trình.*
