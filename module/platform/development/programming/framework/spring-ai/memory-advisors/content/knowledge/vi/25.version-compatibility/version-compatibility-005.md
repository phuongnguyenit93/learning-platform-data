# Đối chiếu hỗ trợ repository và hành vi loại bỏ thông điệp giữa các phiên bản

Khi nâng cấp Spring AI, hai dòng cấu hình trông giống nhau có thể tạo **hành vi lưu và đọc lịch sử khác nhau**. Ví dụ, một ứng dụng dùng JdbcChatMemoryRepository ở Spring AI 1.x có thể dựa vào timestamp để đọc lại Message; sang 2.0, schema cần cột **sequence_id** để bảo đảm thứ tự. Một ứng dụng dùng MessageWindowChatMemory có thể chỉ quan tâm **maxMessages**, trong khi ở Session Memory 2.1, giới hạn ngữ cảnh lại là một **cửa sổ đọc trên event log** chứ không phải thao tác loại Message khỏi bản ghi gốc.

Vấn đề không chỉ là đổi tên class. Nếu chọn sai repository, không kiểm tra loại Message được hỗ trợ, hoặc dùng tiêu chí xóa/loại bỏ lịch sử không tương thích, hệ thống có thể âm thầm mất tool calls, thay đổi thứ tự trả về, tăng dung lượng lưu trữ hoặc gửi Prompt không hợp lệ cho mô hình.

Bài thuộc chương **Tương thích phiên bản** của module **SPRING_AI_MEMORY_ADVISORS**. Phạm vi là quản lý ngữ cảnh hội thoại bằng **ChatMemory, ChatMemoryRepository, MessageChatMemoryAdvisor, ChatClient** và bộ nhớ ngữ nghĩa qua **Vector Store**, đồng thời kiểm soát **quyền riêng tư, chi phí và tính nhất quán**. Chúng ta sẽ đối chiếu khả năng lưu trữ giữa các bản Spring AI, hành vi eviction theo lượt, Session Memory, nâng cấp schema, kiểm thử hồi quy và phương án triển khai an toàn.

> **Điểm chốt phiên bản:** Thông tin về API mới trong bài đối chiếu với tài liệu Spring AI chính thức đến giai đoạn 2.1. Mọi kết luận về repository phải được xác nhận với **dependency/BOM và phiên bản thực sự chạy**. Bài này không mặc định bản 1.0, 1.1, 2.0 và 2.1 có cùng các phương thức, thuộc tính cấu hình hoặc hợp đồng lưu tool message.

## 1. Học xong cần nắm được điều gì?

1. Phân biệt **ChatMemory** (chính sách giữ Message), **ChatMemoryRepository** (nơi lưu Message), **Memory Advisor** (nạp/ghi qua ChatClient) và **Vector Store** (retrieval ngữ nghĩa).
2. Đọc bảng hỗ trợ repository **theo đúng phiên bản**, không dựa vào tên lớp còn xuất hiện trong tài liệu của dòng khác.
3. Giải thích vì sao **giới hạn maxMessages không giống xóa theo TTL**, và vì sao **EventFilter.lastN của Session Memory** cũng không giống maxMessages.
4. Nhận diện thay đổi **sequence_id** của JdbcChatMemoryRepository khi nâng cấp từ 1.x sang 2.0.
5. Biết những repository nào **âm thầm lọc tool-call messages**, và cách chứng minh bằng test readback.
6. Chọn đường migration hợp lý sang **Session Memory 2.1** mà không làm mất dữ liệu hoặc phá vỡ Prompt.
7. Thiết kế test kiểm tra **thứ tự, ranh giới turn, SystemMessage, stream, tool call, tenant isolation và xóa**.
8. Đưa ra quyết định rollout dựa trên **bằng chứng kiểm thử**, không chỉ một lần build thành công.

## 2. Định nghĩa: “tương thích repository” gồm nhiều chiều

Hai repository đều triển khai ChatMemoryRepository chưa chắc có hành vi y hệt đối với mọi dạng dữ liệu.

| Chiều kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| **Availability** | Module/starter có tồn tại ở version đang dùng? |
| **Durability** | Dữ liệu sống qua restart? Có dùng chung giữa instance? |
| **Message fidelity** | Có lưu đủ UserMessage, AssistantMessage, SystemMessage, tool calls, ToolResponseMessage và metadata? |
| **Read ordering** | Có giữ thứ tự tạo Message, kể cả nhiều Message cùng timestamp? |
| **Eviction semantics** | Cửa sổ có loại theo Message, lượt, hay active view? |
| **TTL/retention** | Hết hạn theo khóa, Message, timestamp hay quy trình riêng? |
| **Serialization** | Message/metadata đọc lại có giữ kiểu và cấu trúc không? |
| **Schema** | Có migration bắt buộc khi nâng thư viện? |
| **Concurrency** | Hai writer cùng conversation có thể ghi đè nhau không? |
| **Security** | Tenant/user/thread được phân quyền ở đâu? |
| **Observability** | Có xem được số Message, thời gian đọc/ghi và chi phí lưu không? |

Một bảng kiểm thử có thể đánh dấu **có module**, nhưng vẫn phải đánh dấu **chưa xác minh tool-message fidelity**. Không được kết luận “hỗ trợ đầy đủ” chỉ vì repository khởi tạo thành công.

### Ba tầng trong một ứng dụng sử dụng ChatClient

~~~mermaid
flowchart TD
    USER["Request có conversationId đã được cấp quyền"] --> CC["ChatClient"]
    CC --> ADV["MessageChatMemoryAdvisor"]
    ADV --> MEM["MessageWindowChatMemory"]
    MEM --> REPO[("ChatMemoryRepository: RAM / JDBC / NoSQL")]
    CC --> MODEL["ChatModel"]
    CC --> SEM["VectorStoreChatMemoryAdvisor / RAG"]
    SEM --> VS[("Vector Store với metadata và ACL")]
    REPO -. "Window eviction hoặc clear" .-> POLICY["Retention và quyền xóa"]
    VS -. "Lifecycle riêng" .-> POLICY
~~~

**MessageWindowChatMemory** định nghĩa chính sách cửa sổ; **repository** chịu trách nhiệm lưu và trả Message. Khi cửa sổ loại Message cũ, bản dữ liệu trong ChatMemory có thể đã thay đổi. Trong khi đó, một Document của Vector Store có thể vẫn còn, nếu không có quy trình xóa tương ứng.

## 3. Bản đồ thay đổi giữa các dòng Spring AI

Các mốc dưới đây mô tả **chứng cứ từ tài liệu chính thức**, không thay thế release notes của đúng patch version mà dự án dùng.

| Dòng phiên bản | Điểm cần lưu ý về memory/repository | Tác động khi nâng cấp |
| --- | --- | --- |
| **1.0.x** | ChatMemory, MessageWindowChatMemory, ChatMemoryRepository và JDBC/NoSQL; mô tả loại Message cũ và giữ SystemMessage; JDBC dựa trên timestamp | Chốt baseline hành vi bằng test trước khi nâng cấp; không tự suy ra turn-boundary chính xác từ mô tả ngắn |
| **1.1.x** | API ChatMemory tiếp tục được dùng; tài liệu phiên bản yêu cầu conversation ID khi gọi memory advisors | Soát default ID/hard-coded ID và kiểm thử tách hội thoại |
| **2.0.x** | Tài liệu mô tả rõ eviction ở **ranh giới turn**; JDBC có **sequence_id** mới và metadata thời điểm tạo; tool calling hoạt động qua ToolCallingAdvisor | Migration schema, bỏ workaround order, test tool loop và Prompt |
| **2.1.x** | ChatMemory, MessageWindowChatMemory, ChatMemoryRepository, MessageChatMemoryAdvisor và các repository liên quan **deprecated**, dự kiến loại khỏi 3.0; Session Memory là hướng thay thế | Chuyển mô hình từ Message list bị quản lý cửa sổ sang session event log và active view |
| **3.0 định hướng** | Tài liệu 2.1 công bố kế hoạch bỏ API deprecated ở 3.0 | Không nên xây tích hợp mới phụ thuộc dài hạn vào lớp đã deprecated |

**Không hiểu “deprecated” là đã bị xóa ngay:** trong 2.1, các API ChatMemory cũ vẫn hoạt động theo lộ trình chuyển tiếp, nhưng không phải lựa chọn chính cho phát triển mới. **VectorStoreChatMemoryAdvisor không thuộc nhóm deprecated này.**

### Các thay đổi nhỏ nhưng dễ làm hỏng ứng dụng

- **Conversation ID bắt buộc:** ở dòng 2.0, các memory advisors không còn dùng một mặc định chung; thiếu ChatMemory.CONVERSATION_ID gây lỗi thay vì vô tình dồn nhiều người vào thread “default”. Thay đổi này được ghi tại mốc **2.0.0-M6**.
- **PromptChatMemoryAdvisor bị loại:** sử dụng MessageChatMemoryAdvisor để chèn Message có cấu trúc thay vì nhúng lịch sử văn bản vào system prompt.
- **MongoDB read order:** release notes 2.0 ghi nhận sửa thứ tự truy xuất MongoChatMemoryRepository thành **oldest-to-newest**. Nếu trước đây ứng dụng tự reverse để chữa lỗi, phải bỏ workaround và test lại.
- **JDBC order:** 2.0 không chỉ đổi truy vấn mà thay đổi cả **schema vật lý**; nếu không migration cột sequence_id, ứng dụng dùng bảng 1.x có thể thất bại khi chạy.
- **Tool loop:** vị trí mặc định Memory Advisor so với ToolCallingAdvisor ảnh hưởng Message nào được đưa vào kho. Ở 2.0, default Memory Advisor bên **ngoài** tool loop để lưu lượt user/final assistant, còn Session Memory 2.1 chủ đích lưu các sự kiện tool có cấu trúc bên **trong** vòng lặp.

## 4. Không được coi “1.x loại Message cũ” và “2.x loại theo lượt” là một

Tài liệu 1.0 mô tả MessageWindowChatMemory giữ tối đa một số Message, bỏ Message cũ và bảo toàn SystemMessage. Tài liệu 2.0 viết rõ hơn: **eviction diễn ra tại ranh giới lượt hội thoại**.

Một lượt thông thường bắt đầu ở **UserMessage** và bao gồm các phản hồi Assistant và tool cho đến trước UserMessage tiếp theo.

~~~text
S: SystemMessage
U: UserMessage
A: AssistantMessage
T: ToolResponseMessage

Lượt 1: U1, A1
Lượt 2: U2, A2[tool call], T2, A2-final
Lượt 3: U3, A3
~~~

Nếu chỉ lấy **N Message cuối** bằng thao tác cắt danh sách, Prompt có thể bắt đầu từ T2 và mất AssistantMessage chứa lời gọi tool tương ứng. Provider có thể từ chối một ToolResponseMessage mồ côi.

Ở Spring AI 2.0, tài liệu **Turn-boundary eviction** quy định khi điểm cắt rơi giữa lượt, thuật toán tiến tới **UserMessage kế tiếp**. Kết quả còn lại có thể **ít hơn maxMessages**, nhằm giữ trọn những lượt được giữ.

~~~mermaid
flowchart TD
    IN["History nhiều Message"] --> LIMIT["Tính vị trí cắt theo maxMessages"]
    LIMIT --> Q{"Điểm giữ đầu tiên là UserMessage?"}
    Q -- "Đúng" --> KEEP["Giữ từ đầu lượt này"]
    Q -- "Không" --> NEXT["Tiến tới UserMessage kế tiếp"]
    NEXT --> KEEP
    KEEP --> SYS["Áp dụng quy tắc bảo toàn SystemMessage"]
    SYS --> REPO["Ghi trạng thái cửa sổ qua ChatMemoryRepository"]
~~~

### Trường hợp một lượt dài hơn cả cửa sổ

Giả sử **maxMessages = 3**, nhưng một lượt gồm:

~~~text
U2
A2(toolCall=lookup)
T2(result)
A2(toolCall=verify)
T2b(result)
A2-final
~~~

Tài liệu 2.0 ghi rõ: nếu một lượt lớn hơn cửa sổ, **các Message không phải SystemMessage có thể bị loại hết** cho đến khi có UserMessage mới. Điều này khác hẳn trực giác “luôn còn đúng 3 Message cuối”.

Vì vậy:

1. Chọn maxMessages dựa trên **độ dài của một lượt đại diện** có tool calls.
2. Viết regression test cho các lượt nhiều Message, không chỉ U/A đơn giản.
3. Không khẳng định cùng một kết quả eviction cho bản 1.0 chỉ dựa vào tài liệu 2.0.
4. Phân biệt **Message window** với **full transcript** cần giữ để audit hoặc playback.

## 5. SystemMessage được xử lý khác User và Assistant

Theo mô tả ChatMemory của Spring AI, **SystemMessage được bảo toàn** khi loại Message cũ. Khi thêm SystemMessage mới, các SystemMessage trước đó được thay thế theo chính sách hiện hành.

Điều đó có hai hệ quả:

- **Cửa sổ không chỉ là List.takeLast(N)**: SystemMessage có vai trò đặc biệt; cần test SystemMessage mới thay thế cũ và được sắp vị trí phù hợp.
- **Không dùng SystemMessage trong memory làm kho chứa bí mật tĩnh:** một SystemMessage có thể đến từ cấu hình ứng dụng và có chính sách lifecycle khác Message hội thoại. Nếu tích hợp nhiều phiên bản, phải kiểm tra cách nạp system prompt và việc ghi hệ thống có được phép hay không.

Trong Session Memory 2.1, **system prompt được coi là cấu hình**. Mặc định DefaultSessionService **không cho lưu SystemMessage** nếu chưa bật cho phép lưu. Khi được cho phép, **SystemMessage mới nhất** là cấu hình có hiệu lực; compaction có quy tắc pin/thay thế khác với cửa sổ ChatMemory cũ.

### Bảng so sánh vai trò hệ thống

| Tiêu chí | MessageWindowChatMemory | Session Memory 2.1 |
| --- | --- | --- |
| Vai trò SystemMessage | Được ưu tiên bảo toàn qua eviction | Mặc định không lưu vào session, cung cấp qua code trên mỗi request |
| Thêm SystemMessage mới | Hành vi thay thế/giữ cái mới theo contract | Nếu cho lưu, latest stored system prompt thắng |
| Window | Có quy tắc riêng cho System | EventFilter/compaction có cách pin system khi được lưu |
| Migration | Kiểm tra Prompt không chứa hai system prompt trái nhau | Quyết định giữ prompt ở code hay opt-in lưu vào session |

**Không tự chuyển mọi SystemMessage 1.x vào SessionRepository.** Cần xét liệu chúng là cấu hình, dữ kiện hội thoại hay hướng dẫn có thể thay đổi; giữ nguyên không kiểm tra có thể tạo xung đột quyền và Prompt.

## 6. Repository có thể làm mất dữ liệu mà không ném lỗi

Trong các tài liệu hiện hành của Spring AI, những repository ChatMemory nhất định **lọc ToolResponseMessage và AssistantMessage có tool calls khi lưu**. Vì vậy một phép thử kiểu:

~~~java
repository.saveAll(conversationId, messages);
assertEquals(messages, repository.findByConversationId(conversationId));
~~~

có thể thất bại, hoặc, nguy hiểm hơn, ứng dụng **không kiểm tra readback** nên tưởng toàn bộ lượt gọi tool đã được lưu.

Điều phải phân biệt:

- **Runtime tool loop history**: các Message cần cho mô hình ở vòng gọi tool hiện tại.
- **Persisted chat memory**: những Message thực sự còn sau lưu/đọc lại.
- **Full audit transcript**: nếu cần, một log riêng hoặc Session Memory có hợp đồng lưu đầy đủ.
- **User-facing history**: có thể là bản đã lọc/tóm tắt phục vụ UI.

### Ma trận hỗ trợ Message theo loại repository

| ChatMemory repository | Lưu qua restart? | Tool-call Message theo tài liệu hiện hành | Điều cần kiểm thử |
| --- | --- | --- | --- |
| **InMemoryChatMemoryRepository** | Không | Phù hợp các test có Message trong RAM; xác minh theo version | get/add/clear, role, cửa sổ, concurrency trong một JVM |
| **JdbcChatMemoryRepository** | Có | **Không**: lọc Assistant tool calls và ToolResponseMessage khi save | Readback sau restart; sequence_id; DB dialect |
| **CassandraChatMemoryRepository** | Có | **Không**: tài liệu nêu lọc tool-call messages | TTL, time-series lưu các cửa sổ, read order |
| **MongoChatMemoryRepository** | Có | **Không**: tài liệu nêu lọc tool-call messages | Order sau bản sửa, TTL index, metadata |
| **Neo4jChatMemoryRepository** | Có | Không suy đoán đầy đủ, cần test backend/version | Quan hệ và message index, serialization |
| **RedisChatMemoryRepository** | Có theo chính sách Redis | Không suy đoán đầy đủ, cần test backend/version | Redis Stack/JSON, TTL, read order |
| **Cosmos DB external module** | Phụ thuộc module và cấu hình | Không coi là cam kết của Spring AI core | Version module riêng, công cụ quản lý schema, test contract |
| **Custom ChatMemoryRepository** | Phụ thuộc implementation | Phụ thuộc implementation | Test các loại Message thực tế và atomicity |

**Không dùng “lưu qua restart” làm đồng nghĩa “lưu mọi Message”.** JDBC/Mongo/Cassandra có thể bền vững cho Message được hỗ trợ nhưng vẫn cố ý bỏ qua một số Message tool.

### Tại sao mặc định MessageChatMemoryAdvisor ở ngoài tool loop lại hữu ích?

Theo tài liệu Tool Calling của Spring AI 2.0, Memory Advisor mặc định ở **HIGHEST_PRECEDENCE + 200**, ToolCallingAdvisor ở **+300**. Memory Advisor chạy một lần bên ngoài tool loop, chỉ ghi **UserMessage và AssistantMessage cuối**, không đưa những Message tool trung gian tới repository không hỗ trợ.

Đây là thiết kế **ổn với phần lớn chatbot hỏi đáp**, nhưng không phù hợp nếu yêu cầu hồi tưởng từng lệnh công cụ, audit chính xác hoặc phát lại toàn bộ lượt tool.

Cần full transcript? Phải chọn backend/hợp đồng hỗ trợ và vị trí Advisor phù hợp, hoặc sử dụng Session Memory 2.1 với **JdbcSessionRepository**. Không chỉ tăng maxMessages rồi giả định các tool messages sẽ xuất hiện.

## 7. Trước khi chọn repository: vẽ ma trận yêu cầu của ứng dụng

Ví dụ một trợ lý nội bộ:

| Yêu cầu nghiệp vụ | ChatMemory RAM | JDBC ChatMemory | Session JDBC 2.1 | Vector Store |
| --- | --- | --- | --- | --- |
| Hội thoại tạm không cần restart | Phù hợp | Có thể quá mức | Có thể dùng InMemorySession | Không cần thiết |
| Nhiều instance cùng truy cập | Không | Có, cần test concurrency | Có, cần điều phối theo session | Theo backend |
| Lưu U/A cơ bản | Có | Có | Có | Không nên dùng làm nguồn transcript |
| Lưu đầy đủ tool-call events | Cần test pipeline | Không | **Có**, theo session event log | Không phải transcript tool |
| Chọn context ít Message | Message window | Message window | EventFilter/active view | Retrieval topK, lọc quyền |
| Log đầy đủ không mất bởi window | Không nên dựa vào window | Không nên dựa vào window | Session event log với retention phù hợp | Không phù hợp cho audit thứ tự |
| TTL dữ liệu | Do app quản lý | Do app/DB | Do session lifecycle/app | Do Vector Store/app |
| Quyền tenant/thread | App phải kiểm tra | App phải kiểm tra | App phải kiểm tra | App phải lọc dữ liệu |

Không có repository nào **tự biến conversationId thành bằng chứng phân quyền**. Dù dữ liệu chỉ có ở một database, tất cả lệnh get/add/clear hoặc SessionService/VectorStore đều phải dùng ID được xác minh ở backend.

## 8. JDBC ChatMemory: thay đổi thứ tự đọc trong Spring AI 2.0

Đây là một trong những thay đổi **có ảnh hưởng trực tiếp đến database hiện hữu**.

### Trước nâng cấp: timestamp không đủ phân biệt thứ tự

Trong Spring AI 1.x, việc sắp Message dựa trên **timestamp**. Một số database có độ phân giải timestamp thấp; chẳng hạn cấu hình mặc định trên MySQL/MariaDB có thể lưu nhiều Message trong cùng một giây. Nếu hai Message có timestamp bằng nhau, SQL ORDER BY timestamp không tự tạo một thứ tự duy nhất.

~~~text
conversation = X
timestamp                   type
2026-11-28 10:00:00         USER
2026-11-28 10:00:00         ASSISTANT
2026-11-28 10:00:00         USER
2026-11-28 10:00:00         ASSISTANT

Nếu chỉ ORDER BY timestamp:
  database có thể trả bốn hàng theo thứ tự khác nhau.
~~~

Điều đó không chỉ ảnh hưởng giao diện: LLM có thể nhận Prompt với AssistantMessage đứng trước UserMessage tương ứng.

### Từ Spring AI 2.0: sequence_id

Release notes 2.0 công bố **sequence_id** theo conversation để xác định thứ tự logic Message, bên cạnh **timestamp** lưu thời điểm tạo. Repository còn bổ sung metadata:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.repository.jdbc.JdbcChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class JdbcTimestampReader {

    public static void printCreatedAt(ChatMemory memory, String id) {
        List<Message> messages = memory.get(id);

        for (Message message : messages) {
            Object value = message.getMetadata()
                    .get(JdbcChatMemoryRepository.CONVERSATION_TS);

            if (value instanceof Instant createdAt) {
                System.out.println(createdAt);
            }
        }
    }
}
~~~

Đây là ví dụ đọc **metadata**, không phải lời khuyên log nguyên văn Message hoặc thời điểm hội thoại trong production. Cần kiểm tra import theo version artifact thực tế; tên và namespace API không nên sao chép từ bài cho một dependency khác.

**Quan trọng cho test:** Message được đọc lại có thể chứa metadata thời điểm tạo, vì vậy so sánh **Message.equals** với một Message mới dựng trong test có thể khác ngay cả khi role/text giống nhau.

### Migration schema: không chỉ đổi dependency

Spring AI 2.0 yêu cầu bổ sung cột **sequence_id** và index tương ứng vào bảng **SPRING_AI_CHAT_MEMORY** khi nâng từ schema cũ. Nếu đã dùng Flyway/Liquibase, cần migration theo đúng dialect và kiểm tra dữ liệu trước/sau.

Ví dụ **định hướng PostgreSQL từ upgrade notes**, không thực thi trực tiếp trên production khi chưa backup và phân tích data:

~~~sql
-- PostgreSQL: minh họa hướng migration.
ALTER TABLE SPRING_AI_CHAT_MEMORY
ADD COLUMN sequence_id BIGINT;

WITH ordered AS (
    SELECT ctid,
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

**Điều cần thận trọng:**

1. Câu SQL dùng **ctid** là chi tiết PostgreSQL, không chuyển nguyên sang MySQL/SQL Server/Oracle.
2. Nếu dữ liệu 1.x có nhiều timestamp bằng nhau mà không có **khóa thứ tự đáng tin**, migration có thể **không tái dựng được thứ tự gốc hoàn toàn**. Thực tế cần xác định tie-breaker hoặc chấp nhận giới hạn và thông báo.
3. Phải dự kiến thời gian index build, khóa, WAL, replication lag và phương án rollback phù hợp với cỡ dữ liệu.
4. Không để cả ứng dụng cũ lẫn mới cùng ghi schema một cách không kiểm soát trong thời gian triển khai.
5. Đo số Message, số conversation, thứ tự/role và dữ liệu timestamp trước và sau migration.
6. Dùng **schema script chính thức của version mới** hoặc migration đã review; không suy đoán tên cột từ code cũ.

### Tại sao test chỉ đếm Message là chưa đủ?

Giả sử 4 Message trước và sau migration vẫn đầy đủ về số lượng, nhưng thứ tự đọc thành:

~~~text
A1, U1, U2, A2
~~~

Test **count == 4** vẫn pass. Nên assert **role + nội dung + vị trí** và tạo fixture nhiều Message có timestamp trùng để phát hiện regression.

## 9. MongoDB: bản sửa read order có thể làm workaround cũ thành bug mới

Release notes Spring AI 2.0 ghi nhận **MongoChatMemoryRepository** trước đây có trường hợp trả thứ tự **newest-to-oldest**, sau đó đã sửa thành **oldest-to-newest** cho phù hợp các repository khác.

Một ứng dụng từng làm:

~~~java
// WORKAROUND CŨ: không áp dụng mù quáng sau khi nâng version.
List<Message> messages =
        chatMemoryRepository.findByConversationId(conversationId);

java.util.Collections.reverse(messages);
~~~

nếu giữ đoạn reverse sau bản sửa, lịch sử có thể bị đảo sai lần nữa.

Test đúng hơn:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.*;

class RepositoryOrderContractTest {

    // Test fixture phải cung cấp repository thật đang sử dụng.
    private ChatMemoryRepository repository;

    @Test
    void readsOldestToNewest() {
        String id = "order-test";

        List<Message> input = List.of(
                new UserMessage("U-1"),
                new AssistantMessage("A-1"),
                new UserMessage("U-2"),
                new AssistantMessage("A-2")
        );

        repository.saveAll(id, input);

        List<Message> actual = repository.findByConversationId(id);

        assertEquals(
                List.of("U-1", "A-1", "U-2", "A-2"),
                actual.stream().map(Message::getText).toList()
        );
    }
}
~~~

Đây là **sườn contract test**: repository chưa được inject, test không chạy độc lập. Khi dùng MongoDB/Redis/JDBC, hãy dựng fixture qua cùng đường ghi/đọc của backend thật, không dùng mock trả đúng thứ tự mà test đang kỳ vọng.

**Mỗi trường hợp của một repository cần test trên đúng patch version và schema đó**, vì việc sửa hành vi sort đôi khi là điểm breaking đối với workaround trong mã ứng dụng.

## 10. Hành vi TTL của Redis/Mongo/Cassandra là chuyện khác eviction

Không nên đồng nhất việc **loại Message do vượt maxMessages** với **tự xóa dữ liệu theo TTL**.

| Backend | Cơ chế được tài liệu mô tả | Rủi ro migration |
| --- | --- | --- |
| **Redis ChatMemory** | Redis Stack, RedisJSON, index; có tùy chọn time-to-live | Cần xác định TTL tính theo key/ghi, index và Redis persistence |
| **Mongo ChatMemory** | TTL có cấu hình theo giây, index cần được tạo/quản lý đúng | Thay TTL có thể tạo lại index; thời điểm xóa không đồng bộ với Prompt |
| **Cassandra ChatMemory** | Time-series lưu các cửa sổ, hỗ trợ TTL | Log các cửa sổ có thể giữ dữ liệu khác với view ChatMemory |
| **JDBC ChatMemory** | Không mặc định có TTL ứng dụng xuyên tenant | Cần cleanup/retention của ứng dụng hoặc DB |
| **InMemory ChatMemory** | Không lưu bền vững qua restart | Restart có thể làm mất context, không phải chiến lược xóa có audit |
| **Session JDBC** | Event log và chính sách delete/expiry của session | Compaction không xóa event log |

Ví dụ cấu hình Redis ChatMemory trên những bản có hỗ trợ:

~~~properties
spring.ai.chat.memory.repository.redis.time-to-live=24h
spring.ai.chat.memory.repository.redis.key-prefix=chat-memory:
~~~

Ví dụ Mongo ChatMemory trên bản có module tương ứng:

~~~properties
spring.ai.chat.memory.repository.mongo.ttl=86400
spring.ai.chat.memory.repository.mongo.create-indices=true
~~~

Các property thuộc **nhóm ChatMemory deprecated từ 2.1**, không phải property của JdbcSessionRepository. Khi đổi module/session, không được coi việc chuyển các dòng cấu hình trên sang project mới là đã có retention tương đương.

**Không dựa vào TTL để bảo đảm xóa toàn bộ dữ liệu cá nhân:** nếu transcript nghiệp vụ, Vector Store, log, backup hoặc SessionRepository khác còn bản sao, ChatMemory hết hạn chỉ là một phần của vòng đời.

## 11. Session Memory 2.1 thay đổi ý nghĩa của từ “giữ lịch sử”

Session Memory dùng:

- **SessionRepository** lưu event log.
- **SessionService** quản lý session, đọc view, thêm Message/event, compaction và delete.
- **SessionMemoryAdvisor** nạp active view vào Prompt và lưu Message qua từng vòng model.
- **SessionTurnAdvisor** quản lý ranh giới lượt ChatClient, ghi những kết quả tool đặc biệt và kích hoạt compaction.
- **EventFilter** quyết định phần nào của event log được trả ra khi đọc.
- **Compaction strategy** tạo một boundary và có thể tạo summary thay cho những event cũ trong **active view**.

Điểm quyết định là **event đã bị loại khỏi active view vẫn nằm trong log**, trừ khi session bị xóa theo chính sách lưu trữ.

~~~mermaid
flowchart TD
    IN["Session event log append-only"] --> READ["EventFilter"]
    IN --> COMP["Compaction: thêm boundary + summary"]
    COMP --> VIEW["Active view"]
    READ --> VIEW
    VIEW --> ADV["SessionMemoryAdvisor"]
    ADV --> MODEL["Prompt gửi ChatModel"]
    IN --> AUDIT["Đọc full log theo quyền"]
    IN --> DELETE["Delete/retention theo vòng đời session"]
~~~

### So sánh ngay tại điểm cắt

| Câu hỏi | MessageWindowChatMemory 2.0 | Session EventFilter.lastN 2.1 |
| --- | --- | --- |
| Đầu vào | Danh sách Message theo conversation | Chuỗi SessionEvent có ID/metadata |
| Điểm cắt | Để giữ tối đa số Message được cấu hình | Yêu cầu đọc N event cuối |
| Giữ trọn lượt | **Tiến tới đầu lượt kế tiếp**, có thể giữ ít hơn N Message | **Mở rộng lùi về đầu lượt hiện tại**, có thể trả hơn N event |
| Số kết quả | N là giới hạn trên cho các Message được giữ theo cửa sổ | N là số mục chọn ban đầu, có thể được mở rộng để trọn lượt |
| Kết quả lên kho | Loại Message khỏi cửa sổ được quản lý | Không xóa event trong log |
| Khi cần audit | Không đủ nếu chỉ dựa vào cửa sổ | Có full event log và chính sách retention riêng |
| Khi một lượt quá dài | Có thể loại hết Message không phải System | Window kéo về đầu lượt, tránh cắt tool pair |
| Khi làm ngắn Prompt | Thay đổi Message đang giữ trong ChatMemory | Thay đổi read view hoặc compact |
| Xóa vĩnh viễn | clear trên ChatMemory cụ thể | delete/expiry session theo API/policy |

**Hai cơ chế có thể tạo kết quả khác nhau ngay cả khi cùng đặt N = 5**. Đừng đổi maxMessages(5) thành EventFilter.lastN(5) rồi assert Message count và nội dung luôn bằng nhau.

### Ví dụ một lượt tool có bốn event

~~~text
U1 A1
U2 A2[tool call] T2[tool result] A2-final

MessageWindowChatMemory maxMessages=2:
  Điểm cắt rơi trong lượt U2
  Có thể không giữ Message không-System nào theo chính sách eviction

Session EventFilter.lastN(2):
  Bắt đầu chọn T2 và A2-final
  Mở rộng về U2
  Kết quả view: U2, A2[tool call], T2, A2-final
~~~

Chỉ nên xem ví dụ là **mô hình từ semantics tài liệu**; các chi tiết phụ thuộc event types, cách lưu tool message và trạng thái compaction. Với Session EventFilter, nếu filter loại UserMessage hoặc có preamble, tài liệu nêu trường hợp **không thể mở rộng về đầu lượt**; không nên tuyệt đối hóa mọi lastN đều hoàn nguyên một turn.

## 12. Compaction không giống eviction hay DELETE

Trong Session Memory, compaction có:

- **Trigger:** điều kiện khi history quá lớn, chẳng hạn số lượt/tokens.
- **Strategy:** quyết định phần lịch sử sẽ ở lại view, bị che bởi summary hoặc được pin.
- **COMPACTION boundary event:** chỉ ra các event có mặt trong view từ thời điểm đó.
- **Event log:** vẫn giữ những event trước boundary.

Ví dụ:

~~~text
Full log trước:
  U1 A1 U2 A2 U3 A3

Sau window compaction giữ 1 lượt:
  Full log: U1 A1 U2 A2 U3 A3 COMP_BOUNDARY
  Active view: U3 A3

Sau summary compaction:
  Full log: U1 A1 U2 A2 U3 A3 COMP_BOUNDARY SUMMARY
  Active view: SUMMARY U3 A3
~~~

Một summary có thể sai hoặc bỏ dữ kiện, do đó cần test **chất lượng lẫn cấu trúc**. Compaction không tự làm giảm byte đã lưu trong event log; nó giảm lượng **ngữ cảnh được nạp lại vào ChatModel**, với chi phí tính toán riêng.

### Câu lệnh Session API minh họa

Theo mapping migration từ Spring AI 2.1:

~~~java
// Spring AI 2.1, giả sử sessionService đã được cấu hình.
sessionService.findOrCreate(
        /* CreateSessionRequest của project/version */
        createSessionRequest
);

var activeMessages = sessionService.getActiveMessages(sessionId);

sessionService.appendMessage(sessionId, userMessage);

// Khi xóa toàn bộ session theo quyền và chính sách:
sessionService.delete(sessionId);
~~~

Đây là **ví dụ đường đi API**, không phải một class độc lập có thể copy compile: biến createSessionRequest, sessionService, sessionId và userMessage phải được tạo trong project tương ứng. Quan trọng là **không gọi chatMemory.clear** như thể nó tự xóa SessionRepository của 2.1.

## 13. Khởi tạo ChatClient theo hai kiến trúc khác nhau

### ChatMemory 1.x/2.0

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
        .maxMessages(20)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = client.prompt()
        .user("Hãy tiếp tục trao đổi trước.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .call()
        .content();
~~~

Ví dụ trên dùng một **repository in-memory** và ngữ cảnh theo conversation. Khi đổi sang JDBC, Mongo hoặc Redis, phải kiểm tra module/starter và data-source auto-configuration của version tương ứng, không chỉ đổi class trong import.

### Session Memory 2.1

~~~java
// Minh họa với Spring AI 2.1 và các bean/biến đã tạo.
// Các class Session nằm trong các artifact session/session-advisor.
SessionService sessionService = DefaultSessionService.builder()
        .sessionRepository(
                InMemorySessionRepository.builder().build())
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService)
                        .memory(m -> m.eventFilter(
                                EventFilter.lastN(20)))
                        .build())
        .build();

String answer = client.prompt()
        .user("Hãy tiếp tục trao đổi trước.")
        .advisors(SessionAdvisors.session(authorizedSessionId))
        .call()
        .content();
~~~

Đoạn thứ hai **không tương đương 1:1 về số Message được lưu hoặc eviction** với đoạn đầu. Nó tạo Session event log và dùng một cửa sổ đọc trên view, không xóa event đã bị lọc.

**Không thiết lập cả MessageChatMemoryAdvisor và SessionAdvisors trên cùng một hội thoại mà không có kế hoạch rõ**: hai pipeline có thể ghi trùng hoặc làm người dùng thấy “hai nguồn lịch sử” khác nhau.

## 14. Từ ChatMemoryRepository sang SessionRepository: bảng ánh xạ API

| ChatMemory | Session Memory 2.1 | Điểm cần thay đổi |
| --- | --- | --- |
| ChatMemory | SessionService | API khác, vòng đời khác |
| ChatMemoryRepository | SessionRepository | Đối tượng lưu từ Message list sang SessionEvent |
| InMemoryChatMemoryRepository | InMemorySessionRepository | Dành cho test/demo, dữ liệu mất khi restart |
| JdbcChatMemoryRepository | JdbcSessionRepository | Schema mới với session/event tables |
| MessageChatMemoryAdvisor | SessionAdvisors (Turn + Memory) | Hai advisor ở hai vị trí quanh tool loop |
| ChatMemory.CONVERSATION_ID | MemoryAdvisor.CONVERSATION_ID hoặc SessionAdvisors.session(id) | Cần explicit ID, key tương thích theo tài liệu |
| MessageWindowChatMemory.maxMessages | EventFilter.lastN / compaction | Không tương đương về lưu/xóa |
| ChatMemory.get(id) | SessionService.getActiveMessages(id) | Chỉ đọc active view, không phải toàn log |
| ChatMemory.add(id, messages) | SessionService.appendMessage(id, message) | Thêm theo event/Message, vòng đời session riêng |
| ChatMemory.clear(id) | SessionService.delete(id) | Xóa theo chính sách session, không đồng nghĩa xóa mọi kho phụ |

**Điều cần lưu ý về schema:** JdbcSessionRepository không dùng cùng bảng mặc định với JdbcChatMemoryRepository. Tài liệu 2.1 nêu các bảng **AI_SESSION**, **AI_SESSION_INDEX** và **AI_SESSION_EVENT**, có sequence DB cho event log. Chỉ thay class repository mà không chuyển dữ liệu cần thiết sẽ khiến session mới không tự thấy history ở bảng ChatMemory cũ.

### Session JDBC hỗ trợ những database nào?

Ở tài liệu Session JDBC 2.1 đang tham chiếu, dialect hỗ trợ **PostgreSQL, MySQL, MariaDB, Microsoft SQL Server và H2**. HSQLDB, Oracle và SQLite, cùng các SessionRepository thay thế cho Cassandra/Neo4j/MongoDB/Redis, được nêu là **kế hoạch trước 3.0**, không được coi là tính năng chắc chắn sẵn có trong dependency hiện tại.

Trong khi đó, **JDBC ChatMemory** hiện hành có danh sách dialect khác (ví dụ HSQLDB, Oracle). Bởi vậy “dự án hiện chạy Oracle với JdbcChatMemoryRepository” **không chứng minh** có thể chuyển ngay sang JdbcSessionRepository cùng dialect ở 2.1.

### Không nhầm khả năng readback với tính đúng của vòng tool

Session Memory JDBC hỗ trợ lưu các Message type, bao gồm tool-call chain, nhưng ứng dụng vẫn cần:

- Đúng **tool-call ID** và ToolResponseMessage tương ứng.
- Thứ tự event hợp lệ sau reconnect/restart.
- Quyền tenant và session ID an toàn.
- Chính sách **một turn tại một thời điểm trên cùng session** theo tài liệu ChatClient Integration.
- Cơ chế xóa/retention không cho request cũ ghi lại sau clear.

Một repository hỗ trợ full tool messages vẫn có thể bị **race condition** nếu ứng dụng cho hai request thao tác trên cùng session đồng thời mà không điều phối.

## 15. Bộ contract test bắt buộc trước khi đổi repository

Một migration đáng tin phải chứng minh các **bất biến nghiệp vụ** trên cả bản cũ và bản mới.

| Bất biến | Điều cần xác nhận |
| --- | --- |
| **Tách conversation** | Đọc/ghi/xóa ID A không ảnh hưởng B |
| **Thứ tự** | U1, A1, U2, A2 vẫn đọc đúng thứ tự |
| **Role/type** | User/Assistant/System/tool được lưu đúng contract |
| **Window semantics** | Eviction không cắt hỏng các turn được giữ |
| **Message fidelity** | Không âm thầm bỏ loại Message mà sản phẩm yêu cầu |
| **Timestamp metadata** | Kiểu dữ liệu/thời điểm tạo có ý nghĩa |
| **Restart** | Kho bền vững đọc lại đúng sau restart |
| **Schema migration** | Instance mới đọc được bảng đã nâng cấp |
| **Concurrency** | Hai writer không gây mất dữ liệu trái chính sách |
| **Deletion** | Clear/delete đúng tenant/thread |
| **TTL** | Hết hạn theo đặc tính backend đã kiểm chứng |
| **Prompt** | Memory Advisor đưa đúng Message tới ChatModel |
| **Tool chain** | Assistant tool call và tool response giữ liên kết |
| **Session view** | EventFilter/compaction không tự xóa event log |

Contract test cần chạy ở **hai tầng**: (1) repository độc lập; (2) ChatClient + Memory Advisor với ChatModel stub. Nếu chỉ test một tầng, lỗi thứ tự Advisor hoặc cấu hình sai repository có thể lọt qua.

~~~mermaid
flowchart LR
    FIX["Fixture Message/Event"] --> TEST["Shared contract test"]
    TEST --> INM["In-memory"]
    TEST --> JDBC["JDBC Testcontainers"]
    TEST --> NOSQL["Mongo / Redis / Cassandra"]
    TEST --> SESSION["SessionRepository"]
    INM --> ASSERT["Assertion theo capability matrix"]
    JDBC --> ASSERT
    NOSQL --> ASSERT
    SESSION --> ASSERT
    ASSERT --> RPT["Báo cáo PASS / unsupported / blocker"]
~~~

**Không assert mọi repository đều phải lưu tool messages** khi tài liệu nói rõ loại repository không hỗ trợ. Dùng một capability catalog:

~~~text
jdbc-chat-memory:
  basicMessages: REQUIRED
  toolMessages: DOCUMENTED_UNSUPPORTED
  ordering: REQUIRED
  persistence: REQUIRED

jdbc-session-memory:
  basicMessages: REQUIRED
  toolMessages: REQUIRED
  ordering: REQUIRED
  persistence: REQUIRED
  activeView: REQUIRED
~~~

Đây là **định dạng riêng của test catalog**, không phải YAML config mặc định của Spring AI.

## 16. Test ranh giới lượt với MessageWindowChatMemory

Với Spring AI 2.0 có contract turn-boundary, một test chỉ có U/A đơn giản cũng phân biệt được “lấy N Message cuối” và “giữ trọn lượt”.

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.*;

class TurnBoundaryWindowTest {

    @Test
    void keepsWholeTurnsNotLastThreeArbitraryMessages() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(3)
                .build();

        String id = "window-contract-test";

        memory.add(id, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));

        memory.add(id, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")
        ));

        List<Message> actual = memory.get(id);

        assertEquals(
                List.of("U2", "A2"),
                actual.stream().map(Message::getText).toList()
        );
        assertTrue(actual.get(0) instanceof UserMessage);
        assertTrue(actual.get(1) instanceof AssistantMessage);
    }
}
~~~

Nếu cắt đúng ba Message cuối một cách máy móc, kết quả là **A1, U2, A2**, bắt đầu giữa lượt. Theo contract turn-boundary, **A1** không nên còn nếu **U1** đã bị loại.

**Không chạy test này trên 1.0 rồi mặc định thất bại chứng minh bug** khi chưa xác minh chính sách cửa sổ của patch version ấy. Mục đích là tạo **đặc tả kỳ vọng sau migration**.

### Test với lượt có tool call

Dùng fixture Message cấu trúc thực của version đang chạy:

~~~text
S
U1
A1

U2
A2(toolCall id=call-1)
T2(tool result id=call-1)
A2-final
~~~

Đặt maxMessages để điểm cắt rơi vào T2/A2. Kỳ vọng cửa sổ **không bắt đầu bằng T2**, không giữ ToolResponseMessage mồ côi, và tôn trọng SystemMessage.

Với repository **không hỗ trợ tool messages**, test qua save/readback có thể thấy tool call/response biến mất. Khi đó phải đánh dấu **backend không đạt full-transcript requirement**, không sửa assertion để bỏ dữ liệu thiếu mà không giải thích.

## 17. Test SystemMessage mới thay thế cũ

SystemMessage có chính sách đặc biệt và dễ sai khi tích hợp hai nguồn system prompt.

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

import static org.junit.jupiter.api.Assertions.*;

class SystemMessageWindowTest {

    @Test
    void newestSystemMessageReplacesOlderOne() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String id = "system-contract-test";

        memory.add(id, List.of(
                new SystemMessage("System version 1"),
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));

        memory.add(id, List.of(
                new SystemMessage("System version 2"),
                new UserMessage("U2"),
                new AssistantMessage("A2")
        ));

        List<Message> actual = memory.get(id);
        List<String> systemTexts = actual.stream()
                .filter(SystemMessage.class::isInstance)
                .map(Message::getText)
                .toList();

        assertEquals(
                List.of("System version 2"),
                systemTexts
        );
    }
}
~~~

Test nhấn vào **SystemMessage mới nhất**, không khóa cứng số Message còn lại sau eviction. Một test riêng nên đặt maxMessages nhỏ để xác minh SystemMessage được bảo toàn theo contract.

Khi chuyển sang Session Memory, mặc định **không ghi SystemMessage event** chỉ để số Message khớp ChatMemory; hãy cấp system prompt từ cấu hình ứng dụng, rồi kiểm tra Prompt cuối có một bộ chỉ dẫn hợp lệ.

## 18. Contract test cho thứ tự trên JDBC, MongoDB và Redis

| Case | Fixture | Assertion |
| --- | --- | --- |
| 4 Message U/A | U1, A1, U2, A2 | Read oldest-to-newest |
| Timestamp trùng | Nhiều Message cùng một giây | Thứ tự vẫn đúng với JDBC 2.0 |
| Re-save | Lưu/đọc rồi thêm Message | Không đảo Message cũ |
| Timestamp metadata | get sau ghi JDBC 2.0 | Instant hợp lệ |
| MongoDB | Cùng fixture U/A | Không reverse kết quả của bản đã sửa |
| Restart | Repository instance mới | Dữ liệu bền vững còn đúng |
| Tool calls | Assistant tool call + ToolResponse | Theo capability matrix |
| Clear | Xóa A, đọc lại A và B | A rỗng, B không đổi |
| Concurrent | Hai writer cùng key | Theo consistency contract của app |

### Đừng vô tình kiểm thử mock thay cho backend

Một test như:

~~~java
when(repository.findByConversationId(id))
        .thenReturn(expectedMessages);
~~~

chỉ chứng minh mock trả dữ liệu đã cấu hình. Nó **không chứng minh JDBC/Mongo/Redis có thứ tự đúng**. Dùng database thật trong integration test, ví dụ PostgreSQL Testcontainers hoặc backend NoSQL có phiên bản tương ứng.

### Test schema cũ và mới

1. Tạo schema + fixture theo 1.x trong một database thử nghiệm.
2. Ghi nhiều conversation và nhiều Message cùng timestamp.
3. Chụp số hàng, type, text và thứ tự có thể tái dựng.
4. Chạy migration sequence_id.
5. Dùng repository 2.0 đọc lại.
6. Khởi tạo repository instance mới để test durability.
7. Ghi thêm Message và kiểm tra sequence tiếp nối hợp lệ.
8. Clear một conversation, xác minh ID khác không bị ảnh hưởng.
9. Kiểm tra metadata timestamp không làm fail assertion dựa vào Message.equals cũ.
10. Nếu dữ liệu cũ có timestamp tie không thể phân biệt, **nêu rõ giới hạn phục hồi**, không khẳng định thứ tự chính xác đã được tái dựng.

Với dataset lớn, thực hành trên bản sao đã ẩn danh, kiểm tra index build, lock, replication và rollback plan; không chạy migration chưa thử trên production.

## 19. Session Memory: test full log khác active view

Với Session Memory 2.1, cùng một session có thể có **event log không mất dữ liệu** nhưng **active view được rút gọn** sau khi compact:

~~~text
Full log:
  U1 A1
  U2 A2[tool call] T2 A2-final
  U3 A3

EventFilter.lastN(2):
  U3 A3

EventFilter.lastN(4):
  Nếu điểm cắt rơi giữa lượt U2,
  có thể mở rộng ngược về UserMessage U2.

Sau compaction:
  Full log vẫn có các event cũ và boundary.
  Active view chỉ chứa summary/pinned/recent events.
~~~

Các bài test cần phân biệt rõ **hai hình thức đọc**:

~~~java
// Spring AI 2.1; sessionService đã được cấu hình.
var allEvents = sessionService.getEvents(
        sessionId, EventFilter.all());

var activeEvents = sessionService.getEvents(
        sessionId, EventFilter.active());

var recentEvents = sessionService.getEvents(
        sessionId, EventFilter.lastN(5));
~~~

**allEvents** chứa các event của log; **activeEvents** là view; **lastN** đặt một cửa sổ đọc có thể mở rộng theo turn. Tùy loại filter, event trả về không nhất thiết đều là MESSAGE.

### Bài test compaction cần chứng minh

1. Trước compaction: lưu ID và nội dung của các event đã commit.
2. Thực hiện compaction với trigger đã được cấu hình.
3. Đọc full log bằng EventFilter.all().
4. Assert các event cũ vẫn còn, **không bị sửa ID hoặc content**.
5. Assert boundary và summary event được thêm theo strategy khi có thay đổi.
6. Đọc EventFilter.active() và assert chỉ chứa view hợp lệ.
7. Nếu có tool calls, không để lại ToolResponseMessage mồ côi.
8. Chạy lại compaction để test idempotency/expected version theo contract.
9. Restart JdbcSessionRepository và đọc lại all/active.
10. Nếu xóa session, test API delete riêng; không gán xóa cho EventFilter.

EventFilter.lastN(5) là **read-side filter**, không phải lệnh xóa năm event khỏi kho. Khi quan sát storage bytes, nó không nhất thiết làm database nhỏ lại.

## 20. Session JDBC: lưu và phát lại tool chain đầy đủ

Một lượt tool điển hình:

~~~text
U1: "Đơn hàng của tôi đến đâu?"
A1: toolCall(id="c-42", toolName="lookupOrder")
T1: toolResult(id="c-42", status="DELIVERING")
A2: "Đơn hàng đang vận chuyển."
~~~

Với JdbcSessionRepository, khi đọc lại cần giữ:

- Tool call và tool response có **cùng ID liên kết**.
- Role/type của từng Message.
- Thứ tự User → Assistant tool call → tool response → Assistant cuối.
- Event ID ổn định sau restart.
- View rút gọn không bắt đầu từ tool response mồ côi.
- Một tool result trễ không tự chuyển sang session khác.

Ngược lại, JdbcChatMemoryRepository hiện hành **lọc tool messages khi ghi**, nên không thể dùng nó để kiểm thử replay đầy đủ rồi giả định lỗi là do JUnit.

### Hai Advisor của Session Memory có vai trò khác nhau

SessionAdvisors trong Spring AI 2.1 bao gồm:

- **SessionTurnAdvisor:** bên ngoài vòng tool, mặc định ở order **HIGHEST_PRECEDENCE + 200**. Nó quản lý ranh giới một ChatClient call và compaction.
- **SessionMemoryAdvisor:** bên trong vòng tool, mặc định ở order **HIGHEST_PRECEDENCE + 1000**. Nó xử lý từng vòng gọi model và nạp/lưu dữ liệu session.

Đường **returnDirect** hoặc vòng tool kết thúc mà không có một vòng gọi model tiếp theo được SessionTurnAdvisor xử lý theo contract để lưu những kết quả cần thiết. Khi migrate, cần kiểm thử **call(), stream(), returnDirect, tool-call limits, cancel, retry và error**.

### Một session vẫn cần điều phối request đồng thời

Tài liệu Session 2.1 khuyến cáo **mỗi session chỉ có một ChatClient call đang chạy tại một thời điểm**. Nếu nhiều request cùng thao tác trên một session, event có thể bị interleave hoặc tool call chưa được trả kết quả bị hiểu là một bước dở dang đã bỏ.

Đừng coi event_version của repository là phép màu giúp hai lần gọi model đồng thời suy luận tuần tự. Ứng dụng có thể cần queue theo session, transaction/lock hoặc optimistic concurrency kèm retry và cần test ở hai instance.

## 21. Cùng một số N, hai cửa sổ có thể đưa nội dung khác nhau vào Prompt

Giả sử lịch sử:

~~~text
System: "Bạn là trợ lý lập trình."
U1: "Dự án dùng Java 21"
A1: "Đã rõ"
U2: "Chạy test Gradle"
A2: toolCall(runTests)
T2: "BUILD FAILED"
A2-final: "Có một bài kiểm thử thất bại"
U3: "Phân tích lỗi đó"
A3: "Tôi sẽ xem nguyên nhân"
~~~

Nếu cắt **bốn Message cuối** bằng phép lấy đuôi danh sách:

~~~text
T2
A2-final
U3
A3
~~~

Prompt thiếu AssistantMessage đã yêu cầu tool, có thể bị provider từ chối.

Nếu dùng **MessageWindowChatMemory 2.0** với maxMessages làm điểm cắt rơi giữa lượt U2, nó loại lượt dở dang và giữ toàn bộ U3/A3 (và SystemMessage theo chính sách), nhưng **BUILD FAILED có thể không còn trong cửa sổ**.

Nếu dùng **EventFilter.lastN(4)** trên Session event log và điểm cắt nằm ở lượt U2, bộ lọc **mở rộng lùi** tới UserMessage U2, giữ lại cặp tool call/response và thông tin BUILD FAILED. Như vậy active view có thể dài hơn bốn Message/event.

| Yêu cầu sản phẩm | Chính sách nên cân nhắc |
| --- | --- |
| Cần hard cap số Message trong ChatMemory | MessageWindowChatMemory với turn-aware eviction |
| Cần giữ mọi event để audit | Session event log với retention |
| Cần Prompt chứa đầy đủ lượt khi chọn cửa sổ | EventFilter theo turn, không cắt Message đơn lẻ |
| Cần giới hạn token thực | Budget estimator/model limits + compaction, không chỉ maxMessages |
| Cần hồi tưởng dài hạn | RAG/semantic memory với filter quyền và nguồn |
| Cần tiết kiệm lưu trữ | Lifecycle/TTL/xóa dữ liệu thật, không chỉ read-side filter |

Cùng N **không bảo đảm cùng số Message hoặc cùng câu trả lời**. Migration test phải so sánh **bất biến** thay vì đòi Prompt từng byte giống nhau.

## 22. Vector Store không phải ChatMemoryRepository

VectorStoreChatMemoryAdvisor và các RAG Advisor chọn tài liệu theo **độ tương đồng ngữ nghĩa**, không phải danh sách Message có thứ tự thời gian. Khi chuyển sang Session Memory:

- Vector Store **không tự trở thành SessionRepository**.
- Embedding không giữ đầy đủ role, tool-call ID hay chronology.
- Một Document có thể chứa metadata tenant, thread, owner, source, updatedAt và version; phải filter quyền trước khi đưa vào Prompt.
- **topK** giới hạn số kết quả retrieval, không giới hạn Message/window/session log.
- TTL, clear hoặc delete ở ChatMemory/Session **không tự xóa** embedding hay transcript riêng.

~~~mermaid
flowchart TD
    REQ["Question của tenant/user"] --> ACL["Xác thực và phân quyền"]
    ACL --> SESSION["Session Memory: chronological view"]
    ACL --> SEARCH["Vector Store: semantic retrieval + metadata filter"]
    SESSION --> PROMPT["Ghép Prompt có role và nguồn"]
    SEARCH --> PROMPT
    PROMPT --> LLM["ChatModel"]
    SESSION --> RETAIN["Session retention/delete"]
    SEARCH --> VECLIFE["Vector Document lifecycle"]
    RETAIN -. "Không tự xóa" .-> VECLIFE
~~~

Nếu ứng dụng vẫn phải hỗ trợ client 1.x trong giai đoạn chuyển đổi, cần xác định **nguồn sự thật** cho transcript và nguồn ký ức ngữ nghĩa. Tránh lập chỉ mục lại một fact nhiều lần khi copy dữ liệu từ ChatMemory cũ sang session mới, vì retrieval có thể trả các bản trùng và tăng token.

## 23. Checklist đối chiếu khi nâng một backend lưu trữ

Đối với mỗi repository hiện tại, trả lời đầy đủ:

| Câu hỏi | Khi câu trả lời là “chưa rõ” |
| --- | --- |
| Artifact và API có tồn tại ở target BOM? | Dừng migration, xác minh dependency |
| Backend/dialect được target hỗ trợ? | Chưa được triển khai cùng DB |
| Schema có cần migrate? | Chụp schema và tạo bản upgrade script có test |
| Các Message type có được lưu đủ? | Contract test save/readback |
| Read order sau migration có đúng? | Fixture timestamp trùng, test thứ tự |
| SystemMessage có hành vi tương thích? | Test system prompt mới và cũ |
| Eviction có giữ trọn turn? | Test window nhiều lượt/tool |
| Có lưu tất cả tool calls? | Test full tool transcript + provider compatibility |
| Dữ liệu còn sau restart? | Recreate repository, readback |
| Đổi cửa sổ có xóa dữ liệu cũ? | Đọc full log trước/sau |
| Clear/delete có tác động đúng scope? | Negative test tenant/thread |
| TTL có cùng semantics? | Backend integration test theo clock/time |
| Multi-instance có nhất quán? | Stress + deterministic concurrency test |
| Metrics/billing/retention thay đổi? | So sánh baseline trước/sau upgrade |

**Không dùng một bảng “repository supported” duy nhất làm quyết định rollout.** Hỗ trợ module, hỗ trợ loại Message, hỗ trợ dialect, nhất quán, TTL và lifecycle là các trục độc lập.

## 24. Kế hoạch migration từng bước: giảm rủi ro mất lịch sử

Một lộ trình nâng cấp có thể tổ chức thành năm giai đoạn.

### Giai đoạn A — Chụp baseline của hệ thống đang chạy

1. Ghi lại Spring AI BOM, Spring Boot, Java version, tên starter và model provider.
2. Xác định **repository đang thực sự được inject**, không chỉ class trong file cấu hình.
3. Kiểm tra database dialect, schema, index, số conversation và loại Message đang được lưu.
4. Xác định cách ứng dụng sinh **conversationId** và kiểm tra quyền tenant/thread.
5. Lưu mẫu lịch sử **đã ẩn danh** có U/A, SystemMessage, tool calls, timestamps và metadata.
6. Đo các chỉ số: Prompt tokens, memory read/write latency, storage bytes, error rate.
7. Viết một capability matrix và bộ contract test **cho bản hiện tại**.

Đừng mặc định repository auto-configured là in-memory nếu ứng dụng đã khai báo một JDBC/NoSQL bean. Ngược lại, khi đổi starter nhưng quên bean, một ứng dụng có thể vô tình fallback về in-memory và **mất dữ liệu sau restart**.

### Giai đoạn B — Nâng riêng schema và chạy read-only tests

Đối với **JDBC ChatMemory 1.x → 2.0**, thực hiện migration sequence_id trên bản sao dữ liệu, thử khởi động repository phiên bản mới và đọc lại. Chỉ sau khi đã bảo đảm thứ tự/metadata mới cho phép ứng dụng mới ghi.

Với **MongoDB**, tập trung kiểm tra loại bỏ workaround reverse và version của query/index. Với **Redis/Mongo/Cassandra**, đo TTL thực trên những bản cũ và mới.

**Không chạy hai version có schema không tương thích cùng ghi dữ liệu trong một khoảng chuyển tiếp dài** mà không có một kế hoạch tương thích hai chiều đã kiểm thử.

### Giai đoạn C — Migrate ChatMemory sang Session Memory

Nếu ứng dụng đang sử dụng MessageChatMemoryAdvisor và cần đường dài hạn:

1. Tạo SessionService + SessionRepository của version mục tiêu.
2. Chọn **JdbcSessionRepository** nếu cần lưu bền vững với backend đang được hỗ trợ.
3. Thiết kế chính sách **session ID đã phân quyền**, event metadata và retention.
4. Xây đường **import** transcript hợp lệ từ ChatMemory cũ sang session mới (nếu muốn giữ lịch sử).
5. Xác minh role, thứ tự, conversation ID, SystemMessage và tool-call fidelity sau import.
6. Không tự giả tạo ToolResponseMessage nếu bản cũ đã không lưu chúng; ghi nhận dữ liệu thiếu.
7. Cấu hình SessionAdvisors cho ChatClient và chọn EventFilter/compaction phù hợp.
8. Chạy lại các test call, stream, tool, concurrent request, clear/delete và Vector Store.
9. Đặt **một nguồn ghi chính** cho mỗi thread để không ghi trùng giữa hai hệ thống.

Việc thay **artifact dependency** không tự chuyển dữ liệu từ bảng SPRING_AI_CHAT_MEMORY sang AI_SESSION_EVENT. Bước chuyển dữ liệu là **quy trình application migration** với transaction, mapping và xác minh riêng.

### Giai đoạn D — Shadow test hoặc triển khai canary

Có thể chọn một số thread thử nghiệm đã đồng ý hoặc dữ liệu test để so sánh:

~~~mermaid
flowchart TD
    START["Nhóm thread canary đã cấp quyền"] --> OLD["Đọc lịch sử từ kho cũ"]
    START --> NEW["Đọc active view từ session mới"]
    OLD --> DIFF["So sánh role, order, coverage, metadata"]
    NEW --> DIFF
    DIFF --> TEST{"Invariant đạt?"}
    TEST -- "Không" --> HOLD["Dừng mở rộng, điều tra migration"]
    TEST -- "Có" --> CANARY["Tăng tỷ lệ rollout có kiểm soát"]
    CANARY --> MON["Theo dõi errors, tokens, latency, data size"]
    MON --> GO{"SLO và integrity đạt?"}
    GO -- "Không" --> HOLD
    GO -- "Có" --> FULL["Chuyển toàn bộ và khóa nguồn ghi cũ"]
~~~

**Không gửi Prompt bí mật sang hai nhà cung cấp mô hình chỉ để “shadow” mà chưa có quyền hoặc căn cứ xử lý dữ liệu phù hợp.** Shadow compare có thể dùng repository readback và ChatModel stub với dữ liệu giả, không cần nhân đôi dữ liệu thực ra bên ngoài.

### Giai đoạn E — Kết thúc migration và phương án rollback

- Xác định mốc **ngừng ghi vào kho cũ**.
- Giữ backup/snapshot đúng retention được phê duyệt, không giữ mãi.
- Xác nhận quyền delete/clear áp dụng trên cả những kho còn tồn tại.
- Kiểm tra không còn bean/auto-config cũ chạy ngoài ý muốn.
- Theo dõi errors, tốc độ tăng storage, read latency và Prompt tokens.
- Đặt tiêu chí rollback trước rollout: **số Message sai thứ tự, tool pairs bị mất, cross-tenant leak, lỗi schema, latency vượt SLO**.
- Nếu rollback sau khi Session Memory đã ghi event mới, cần xác định có thể chuyển ngược các event đó không; **rollback code không đồng nghĩa rollback dữ liệu**.

## 25. Các rủi ro dữ liệu cần đưa vào checklist

### 25.1. Conversation ID là khóa kỹ thuật, không phải bằng chứng quyền

Từ 2.0, các Memory Advisor yêu cầu ID tường minh. Tuy điều này tránh một default ID dùng chung, nó **không tự bảo đảm user chỉ dùng ID của mình**.

Code không an toàn:

~~~java
// KHÔNG AN TOÀN: không dùng client-provided id khi chưa kiểm quyền.
var result = chatClient.prompt()
        .user(request.question())
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID,
                request.conversationId()))
        .call()
        .content();
~~~

Đường đúng là:

~~~text
Authenticated principal + requested threadId
  -> Verify tenant membership và ACL READ/WRITE
  -> Resolve opaque memory/session ID do server quản lý
  -> ChatClient + Memory/Session Advisor
  -> Kho đã chọn + Vector Store filter đúng scope
~~~

Khi migrate, không đổi memoryKey thành userId/email hoặc tenantId đơn thuần. Một người có thể có nhiều thread; một thread nhóm có thể có nhiều thành viên. Cần mapping ổn định và phân quyền **theo thread/action**.

### 25.2. Clear không tự xóa tất cả nguồn ký ức

Xóa ChatMemory không tự xóa SessionRepository, Vector Store, transcript riêng, log hoặc backup. Xóa Session cũng không tự xóa Document được embedding từ hội thoại.

Nếu đưa ký ức cũ từ ChatMemory sang Session Memory, sau khi user yêu cầu xóa phải xử lý **cả kho mới lẫn bất kỳ kho cũ nào còn được giữ** theo phạm vi đã công bố.

### 25.3. Request đang chạy có thể viết vào kho cũ sau cutover

Giả sử người dùng hỏi ở thời điểm A, rồi migration chuyển thread sang Session lúc B, nhưng request cũ hoàn tất ở C và ghi vào ChatMemory cũ. Kết quả là dữ liệu bị phân đôi:

~~~text
A: Request R chạy với oldChatMemory, chưa hoàn tất
B: Thread chuyển trạng thái CURRENT_STORE = SESSION
C: R hoàn tất và ghi oldChatMemory
D: Lượt sau chỉ đọc Session -> "mất" R
~~~

Để tránh, cần **version/epoch hoặc fencing** ở ranh giới commit và trạng thái migration rõ ràng. Chỉ đổi một cờ routing khi request đang chạy không đủ bảo đảm tính nhất quán.

### 25.4. Metadata trong các kho khác nhau có thể mang dữ liệu nhạy cảm

JDBC ChatMemory mới có timestamp trong metadata, SessionEvent còn có event ID/time/session metadata. Tránh log nguyên văn Message, tenant ID, token, prompt hay tool args chỉ để debug migration. Dùng metric **cardinality thấp** và audit có quyền.

## 26. Các lỗi thường gặp khi đối chiếu và nâng cấp

| Hiện tượng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| Khởi động bản 2.0 với JDBC schema 1.x bị lỗi | Chưa có sequence_id/index | Soát schema và upgrade notes |
| Readback JDBC khác thứ tự trước đó | Timestamp ties / thiếu tie-breaker | Test fixture và migration order |
| Test Message.equals thất bại dù text giống | Có metadata timestamp mới | So role/text/tool links, metadata riêng |
| MongoDB bị đảo thứ tự | Workaround reverse từ bản cũ còn tồn tại | Bỏ reverse và test oldest-to-newest |
| Tool call không có trong history sau restart | JDBC/Mongo/Cassandra ChatMemory lọc tool Message | Capability matrix, chọn Session JDBC khi cần |
| Cửa sổ còn ít Message hơn maxMessages | Turn-boundary eviction | Test điểm cắt giữa turn |
| lastN của Session trả nhiều hơn N event | Window kéo về turn start | Không assert hard cap theo count |
| Session database vẫn tăng sau compaction | Compaction chỉ thay active view | Theo dõi log/retention riêng |
| Ứng dụng 2.1 vẫn dùng ChatMemory được | API deprecated nhưng chưa bị loại | Lập kế hoạch migrate trước 3.0 |
| Cấu hình Session không đọc history cũ | Không có data migration | So bảng Session và ChatMemory riêng |
| Oracle/HSQLDB không chạy Session JDBC | Dialect target chưa có theo tài liệu | Xác minh bảng hỗ trợ đúng version |
| Mất lịch sử sau restart | Bị fallback về in-memory | Kiểm tra bean/repository được inject |
| ChatClient lặp Message trong Prompt | Gắn cả Memory và Session Advisor hoặc sai tool-loop order | Soát Advisor chain, model stub |
| Tool result mồ côi | Cắt Message thô hoặc filter sai loại | Whole-turn test và tool ID assertions |
| Session cùng thread có Message đan xen | Hai call chạy đồng thời | Serialize theo session và test race |
| Token tăng sau migration | lastN mở rộng giữ cả lượt hoặc summary/retrieval thêm | Đo Prompt cuối, token budget |
| Lộ dữ liệu tenant khác | ID và Vector filter không được kiểm quyền | ACL trước repository/search |
| Clear ở kho cũ nhưng session vẫn nhớ | Hai kho có lifecycle riêng | Xóa/retention theo phạm vi dữ liệu |

## 27. Bài thực hành tổng hợp

Xây một project kiểm thử Spring AI Memory Advisor có **hai nhánh cấu hình**: ChatMemory trên dòng cũ và Session Memory trên dòng mới. Thực hiện trên **hai project/test module hoặc hai lần build riêng** nếu API/starter không thể tồn tại đồng thời; không cố import tất cả class ở nhiều version khác nhau trong cùng một build.

### Giai đoạn A — Baseline ChatMemory

1. Tạo ChatMemory với MessageWindowChatMemory và InMemoryChatMemoryRepository.
2. Cấu hình ChatClient bằng MessageChatMemoryAdvisor.
3. Tạo history U1/A1, U2/A2, U3/A3; ghi lại Message count.
4. Đặt maxMessages nhỏ để điểm cắt rơi giữa lượt.
5. Chạy test SystemMessage mới thay thế SystemMessage cũ.
6. Thêm một lượt tool (fixture đúng API), kiểm tra toàn vẹn khi eviction.

### Giai đoạn B — Repository contract

1. Tạo JdbcChatMemoryRepository với PostgreSQL test container.
2. Dùng một conversation chứa Message có timestamp gần nhau.
3. Ghi và đọc lại, assert thứ tự chính xác.
4. Thử Assistant tool calls và ToolResponseMessage; ghi lại kết quả theo contract backend.
5. Nếu có Mongo/Redis/Cassandra, chạy cùng fixture trên các backend tương ứng.
6. Kiểm tra TTL và thứ tự readback, kể cả sau restart.

### Giai đoạn C — Upgrade schema 1.x sang 2.0

1. Ghi fixture bằng schema/bản 1.x ở một database thử nghiệm.
2. Chụp row counts và thứ tự có thể xác định từ dữ liệu cũ.
3. Áp dụng migration sequence_id đã review.
4. Đọc lại bằng JdbcChatMemoryRepository 2.0.
5. Test Message metadata timestamp có thể là Instant.
6. So sánh order, Message count và thao tác ghi Message mới.
7. Thử xóa một conversation và giữ nguyên conversation khác.

### Giai đoạn D — Session Memory 2.1

1. Dùng InMemorySessionRepository để làm quen SessionService và EventFilter.
2. Cấu hình SessionAdvisors trong ChatClient với sessionId được phép.
3. Thử EventFilter.lastN(2) trên một lượt tool có nhiều Message.
4. Kiểm chứng filter có thể trả hơn 2 event để giữ cả turn.
5. Thực hiện window/summary compaction, so sánh full log và active view.
6. Dùng JdbcSessionRepository, đọc lại event sau restart.
7. Kiểm tra liên kết tool-call/tool-response và delete session.
8. Test hai request cùng session, quyết định cơ chế tuần tự hóa phù hợp.

### Giai đoạn E — Security, cost và rollout

1. Tạo tenant Alpha/Beta, kiểm thử ID không thể bị giả mạo.
2. Tìm từ Vector Store với filter scope được phép; không để lọt Document Beta cho Alpha.
3. Khi clear/migrate, đảm bảo late writer không ghi vào kho cũ.
4. Đo Prompt tokens trước/sau khi đổi window/compaction.
5. Đo dung lượng thực tế của JDBC ChatMemory, JDBC Session và Vector Store.
6. Viết báo cáo khả năng hỗ trợ repository và quyết định go/no-go theo từng backend.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Matrix hỗ trợ theo version | Tên artifact, dialect, tool-message support |
| Không mất role/thứ tự U/A | Test readback |
| Không cắt tool pair | Test turn-boundary và Session window |
| Không đảo MongoDB order | Test backend sau khi bỏ workaround |
| JDBC 2.0 schema hợp lệ | Migration test sequence_id |
| Timestamp metadata được xử lý | Assertion Instant và Message equality |
| Full log khác active view đúng | Test EventFilter/compaction |
| Không lẫn tenant | ACL/Vector Store negative tests |
| Không chia đôi dữ liệu khi cutover | In-flight writer test |
| Có rollback/cutover plan | Checklist áp dụng và giám sát |
| Không đếm token bằng Message count | Đo token thực/ước lượng có hiệu chỉnh |

## 28. Câu hỏi tự đánh giá

1. ChatMemory, ChatMemoryRepository và Memory Advisor khác nhau về trách nhiệm như thế nào?
2. Vì sao repository “có JDBC” chưa đủ chứng minh nó lưu mọi Message?
3. JdbcChatMemoryRepository có những hạn chế nào với ToolResponseMessage?
4. Vì sao dòng 2.0 thêm sequence_id thay vì chỉ tiếp tục ORDER BY timestamp?
5. Timestamp trùng nhau tạo rủi ro gì khi backfill sequence_id từ dữ liệu 1.x?
6. Vì sao test Message.equals có thể thay đổi sau khi nâng JDBC?
7. Workaround reverse của MongoDB có thể gây lỗi thế nào sau khi upgrade?
8. maxMessages của ChatMemory và EventFilter.lastN của Session khác nhau ra sao?
9. Khi điểm cắt nằm giữa lượt tool, tại sao không được giữ ToolResponseMessage mồ côi?
10. Vì sao một lượt dài hơn maxMessages có thể khiến cửa sổ không còn Message không-System?
11. Session event log có mất event cũ sau compaction không?
12. Làm sao đọc full log khác active view trong Session Memory?
13. Vì sao Session Memory có hai Advisor ở hai vị trí khác nhau quanh tool loop?
14. Những loại backend nào được JdbcSessionRepository hỗ trợ ở tài liệu 2.1?
15. Vì sao migration không chỉ là thay dependency/starter?
16. Một thread vẫn đang có request chạy có thể làm dữ liệu phân đôi sau cutover thế nào?
17. ChatMemory.clear có xóa embedding trong Vector Store không?
18. Vì sao session ID không phải bằng chứng người gọi có quyền xem lịch sử?
19. Có nên chạy cùng một contract test trên nhiều repository không, và điều gì phải khác theo capability?
20. Khi chọn migration go/no-go, nên dựa vào những test và metric nào?

## Tài liệu tham khảo chính thức

- Spring AI 1.0 — Chat Memory: https://docs.spring.io/spring-ai/reference/1.0/api/chat-memory.html
- Spring AI 1.1 — ChatClient: https://docs.spring.io/spring-ai/reference/1.1/api/chatclient.html
- Spring AI 2.0 — Chat Memory và turn-boundary eviction: https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html
- Spring AI 2.0 — Upgrade Notes (sequence_id, Mongo read order, memory advisors): https://docs.spring.io/spring-ai/reference/2.0/upgrade-notes.html
- Spring AI — Chat Memory (hiện hành): https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI — Session JDBC Repository: https://docs.spring.io/spring-ai/reference/api/session/jdbc.html
- Spring AI — Session Event Filtering: https://docs.spring.io/spring-ai/reference/api/session/event-filter.html
- Spring AI — Session Compaction: https://docs.spring.io/spring-ai/reference/api/session/compaction.html
- Spring AI — Session ChatClient Integration: https://docs.spring.io/spring-ai/reference/api/session/chat-client.html
- Spring AI — Migrating to Session Memory: https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html
- Spring AI — Upgrading to 2.1: https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html

Khi đọc tài liệu, **chọn phiên bản trong URL hoặc selector** cho khớp dependency. Một trang reference không chỉ là bộ API “phổ quát”: các ví dụ 2.1 không nên áp vào artifact 1.0, và kế hoạch hỗ trợ backend trong tương lai không được coi là đã phát hành.

## Tổng kết

**Đối chiếu repository và hành vi loại bỏ Message là một bài toán tương thích ngữ nghĩa, không chỉ tương thích class.** Spring AI 2.0 bổ sung thứ tự JDBC bằng sequence_id và mô tả cửa sổ ChatMemory loại ở ranh giới lượt; một số repository ChatMemory bền vững vẫn không lưu tool-call Message. Spring AI 2.1 chuyển trọng tâm sang Session Memory, dùng event log với active view và compaction không xóa log, vì thế cùng một con số N có thể trả số lượng và nội dung khác so với maxMessages. Muốn nâng cấp an toàn, hãy chốt phiên bản/dialect, lập capability matrix, migration schema và kiểm thử readback, tool, thứ tự, SystemMessage, concurrent request, retention và phân quyền tenant. Chỉ chuyển production khi bộ test trên backend thật xác nhận đủ bất biến và có phương án rollback dữ liệu phù hợp; như vậy ứng dụng vừa duy trì ngữ cảnh chính xác, vừa kiểm soát riêng tư, chi phí và tính nhất quán.
