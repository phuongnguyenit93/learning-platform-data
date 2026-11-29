# Đảm bảo thứ tự thông điệp khi đọc lại hội thoại

Một chatbot có thể lưu được toàn bộ nội dung vào cơ sở dữ liệu nhưng khi khởi động lại lại hiển thị câu trả lời trước câu hỏi. Tình huống nghiêm trọng hơn xảy ra khi lịch sử sai thứ tự được đưa vào Prompt: mô hình có thể hiểu một yêu cầu cũ là mới nhất, bỏ qua thay đổi của người dùng hoặc hiểu sai chuỗi gọi công cụ.

Bài học nằm trong chương **Lưu trữ JDBC** của **SPRING_AI_MEMORY_ADVISORS**. Mục tiêu là hiểu cách bảo đảm Message được đọc lại theo đúng trình tự, từ truy vấn JDBC và cơ chế cấp số thứ tự, đến việc phối hợp với ChatMemory, ChatMemoryRepository, Advisor và ChatClient. Những kiến thức này còn liên quan trực tiếp đến cửa sổ ngữ cảnh, truy xuất Vector Store, tính nhất quán, quyền riêng tư và chi phí vận hành.

## 1. “Đúng thứ tự” thực sự có nghĩa gì?

Xét một cuộc hội thoại gồm hai lượt hỏi đáp:

~~~text
1. USER:      Tôi muốn các ví dụ bằng Java.
2. ASSISTANT: Tôi sẽ dùng Java.
3. USER:      Giải thích Memory Advisor.
4. ASSISTANT: Memory Advisor đưa lịch sử vào yêu cầu mô hình.
~~~

Nếu ứng dụng đọc theo 3, 4, 1, 2, mô hình có thể coi lời xác nhận dùng Java là nội dung mới hơn câu hỏi về Advisor. Nếu nó đọc 1, 3, 2, 4, mối liên hệ giữa câu hỏi và câu trả lời cũng bị đứt đoạn.

Cần phân biệt các khái niệm sau:

| Loại thứ tự | Ý nghĩa | Vấn đề nếu nhầm lẫn |
| --- | --- | --- |
| **Thứ tự tiếp nhận** | Lượt A được ứng dụng nhận trước lượt B. | B xử lý nhanh hơn có thể được lưu trước A. |
| **Thứ tự logic** | Trình tự lượt mà sản phẩm muốn người dùng và mô hình thấy. | Dựa vào giờ hoàn tất thay vì thứ tự tiếp nhận. |
| **Thứ tự lưu vào DB** | Thời điểm transaction ghi/commit Message. | Các instance có thể commit đảo thứ tự. |
| **Thứ tự đọc lại** | Thứ tự trả về cho UI hoặc Prompt. | SQL thiếu ORDER BY tạo kết quả không được bảo đảm. |
| **Thứ tự trong lượt** | Câu hỏi, phản hồi trung gian, gọi tool và kết quả tool. | Kết quả tool có thể nằm trước lệnh gọi tương ứng. |

**Thứ tự đọc lại phải dựa trên thứ tự logic đã được ghi nhận.** Một câu lệnh SQL không thể tự khôi phục đúng thứ tự hội thoại nếu dữ liệu chưa từng ghi lại thông tin thứ tự cần thiết.

### Trường hợp hai yêu cầu xử lý song song

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant A as Yêu cầu A
    participant B as Yêu cầu B
    participant DB as JDBC Database
    User->>A: Gửi câu A trước
    User->>B: Gửi câu B sau
    A->>A: Mô hình xử lý chậm
    B->>B: Mô hình xử lý nhanh
    B->>DB: Ghi kết quả B
    A->>DB: Ghi kết quả A
    Note over DB: Thứ tự commit có thể là B rồi A
~~~

Nếu yêu cầu là “phải giữ A trước B”, việc chỉ sắp xếp theo thời gian hoàn thành là chưa đủ. Ứng dụng phải xác lập thứ tự logic khi tiếp nhận, hoặc điều phối mỗi cuộc hội thoại theo một luồng xử lý tuần tự.

## 2. Nguyên tắc SQL: không ORDER BY thì không có bảo đảm

Trong SQL, thứ tự vật lý của các hàng và thứ tự INSERT không phải là hợp đồng cho thứ tự kết quả SELECT. Một truy vấn như sau không bảo đảm trả Message theo đúng cuộc hội thoại:

~~~sql
-- Không nên dùng để phục hồi hội thoại có thứ tự:
SELECT message_id, role, content
FROM conversation_message
WHERE conversation_id = 'thread-7';
~~~

Nó có thể tình cờ trả đúng trong một lần thử, rồi thay đổi khi có chỉ mục mới, thay kế hoạch thực thi hoặc phân trang.

Nếu ứng dụng có trường seq_no ghi lại vị trí của Message, truy vấn nên xác định thứ tự tường minh:

~~~sql
SELECT seq_no, role, content
FROM conversation_message
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
ORDER BY seq_no ASC;
~~~

Ở đây seq_no là một số tăng dần **trong phạm vi một hội thoại**. Khi dùng thiết kế này, các Message của cùng conversation ID phải không có hai vị trí seq_no giống nhau. Thứ tự phát lại được suy ra từ giá trị này, không dựa vào vị trí vật lý của hàng.

**Lưu ý về Spring AI:** bảng conversation_message và cột seq_no trong bài là **ví dụ thiết kế transcript riêng**, không phải tên bảng hay cột mặc định được bảo đảm của JdbcChatMemoryRepository. Khi dùng repository JDBC do Spring AI cung cấp, hãy kiểm tra khả năng lưu/đọc đúng thứ tự qua API ChatMemory và phiên bản thực tế của ứng dụng; đừng tự giả định cấu trúc bên trong framework.

### Vì sao created_at chưa đủ?

Nhiều ứng dụng muốn dùng thời điểm tạo Message làm thứ tự:

~~~sql
ORDER BY created_at ASC, message_id ASC;
~~~

Thêm message_id làm tiêu chí phụ có thể giúp kết quả **ổn định** khi timestamp trùng, nhưng chưa chắc giúp nó **đúng logic**. Hai yêu cầu có thể cùng mốc thời gian; đồng hồ giữa các instance có thể lệch; transaction có thể commit theo thứ tự khác lúc sinh timestamp. ID ngẫu nhiên cũng không mang ý nghĩa trước–sau.

Khi nghiệp vụ cần trình tự xác định, hãy lưu khóa thứ tự rõ ràng, ví dụ seq_no hoặc cặp (turn_no, position_in_turn). Timestamp có ích cho hiển thị và quan sát, không nên là cơ chế duy nhất quyết định nghĩa của cuộc trò chuyện.

## 3. Lược đồ minh họa cho transcript có thứ tự

Một hệ thống cần giữ lịch sử đầy đủ để hiển thị hoặc kiểm toán có thể thiết kế kho transcript riêng, độc lập với chính sách cửa sổ của ChatMemory.

| Trường dữ liệu | Mục đích |
| --- | --- |
| tenant_id | Phân vùng dữ liệu theo tenant. |
| conversation_id | Xác định thread hội thoại. |
| seq_no | Vị trí của Message trong luồng hội thoại. |
| message_id | ID ổn định để phát hiện ghi trùng khi retry. |
| role | Vai trò USER, ASSISTANT, SYSTEM hoặc TOOL theo giao thức ứng dụng. |
| content | Nội dung hoặc tham chiếu tới payload được phép lưu. |
| created_at | Thời gian ghi nhận, hỗ trợ giám sát và hiển thị. |
| turn_id, tool_call_id (khi cần) | Liên kết các Message trong một lượt hoặc một lần gọi công cụ. |

Ví dụ DDL sau dùng **PostgreSQL**. Đây là **lược đồ tùy chỉnh của ứng dụng**, không đại diện cho schema mặc định của Spring AI:

~~~sql
CREATE TABLE conversation_cursor (
    tenant_id       VARCHAR(100) NOT NULL,
    conversation_id VARCHAR(150) NOT NULL,
    next_seq        BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, conversation_id),
    CHECK (next_seq >= 1)
);

CREATE TABLE conversation_message (
    tenant_id       VARCHAR(100) NOT NULL,
    conversation_id VARCHAR(150) NOT NULL,
    seq_no          BIGINT NOT NULL,
    message_id      VARCHAR(100) NOT NULL,
    role            VARCHAR(30) NOT NULL,
    content         TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, conversation_id, seq_no),
    UNIQUE (tenant_id, conversation_id, message_id),
    CHECK (seq_no >= 1),
    FOREIGN KEY (tenant_id, conversation_id)
        REFERENCES conversation_cursor (tenant_id, conversation_id)
);
~~~

Khóa chính ghép đảm bảo một conversation không có hai Message chiếm cùng vị trí. Ràng buộc UNIQUE cho message_id giúp phát hiện trùng lặp, nhưng **không tự xử lý idempotency** khi có timeout hoặc retry; ứng dụng vẫn phải quy định cách nhận biết một yêu cầu đã được lưu thành công.

Với Message đa phương thức hoặc công cụ, chỉ có cột content dạng TEXT có thể không đủ. Khi thiết kế repository thực, cần giữ lại những metadata và mối liên kết mà ChatModel/Advisor cần để tái tạo Message hợp lệ.

## 4. Cấp số thứ tự an toàn khi ghi đồng thời

Một cách cấp vị trí thường gặp nhưng dễ lỗi là:

~~~sql
SELECT COALESCE(MAX(seq_no), 0) + 1
FROM conversation_message
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId;
~~~

Nếu hai transaction đọc cùng lúc, cả hai có thể nhận seq_no = 8. Chúng sẽ tranh cùng vị trí: một transaction lỗi khóa duy nhất hoặc, nếu thiếu ràng buộc, hai Message mang cùng vị trí.

Để tránh lỗi này, ứng dụng cần cơ chế cấp seq_no **nguyên tử trong phạm vi conversation ID**. Một cách là dùng hàng cursor được khóa trong transaction.

~~~sql
BEGIN;

-- PostgreSQL: tạo cursor của hội thoại mới, nếu chưa có.
INSERT INTO conversation_cursor (
    tenant_id, conversation_id, next_seq
)
VALUES (:tenantId, :conversationId, 1)
ON CONFLICT (tenant_id, conversation_id) DO NOTHING;

-- Giữ khóa cursor tới cuối transaction.
SELECT next_seq
FROM conversation_cursor
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
FOR UPDATE;

-- Lưu với giá trị next_seq vừa lấy: :reservedSeq.
INSERT INTO conversation_message (
    tenant_id, conversation_id, seq_no, message_id, role, content
)
VALUES (
    :tenantId, :conversationId, :reservedSeq,
    :messageId, :role, :content
);

UPDATE conversation_cursor
SET next_seq = next_seq + 1
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId;

COMMIT;
~~~

SELECT ... FOR UPDATE, INSERT và UPDATE phải ở **cùng một transaction**. Nếu ghi thất bại, cần rollback toàn bộ thao tác. ON CONFLICT là cú pháp PostgreSQL; database khác có cách khởi tạo cursor và khóa tương ứng.

Cách này bảo đảm **các lần cấp số thứ tự** không va chạm trên cùng cursor, kể cả khi có nhiều instance dùng chung database. Nhưng nó không tự bảo đảm request A đến trước sẽ được cấp số trước B: B có thể lấy khóa trước. Muốn giữ thứ tự tiếp nhận, cần hàng đợi/điều phối hoặc gán turn_no ở bước tiếp nhận đã được tuần tự hóa.

### Ghi nhiều Message trong một lượt

Một lượt có tool call có thể gồm:

~~~text
USER:            Tra phiên bản dự án.
ASSISTANT/tool-call: Gọi công cụ đọc thông tin.
TOOL:            Kết quả từ công cụ.
ASSISTANT:       Phiên bản hiện tại là ...
~~~

Nếu các bước trên được lưu độc lập và xen kẽ với lượt khác, việc chỉ sắp theo lúc INSERT có thể tạo lịch sử khó hiểu. Có thể dùng cặp **turn_no + position_in_turn**, hoặc cấp các seq_no theo một quy tắc tuần tự bảo đảm cấu trúc tool call và kết quả trả về.

Nếu một lượt chưa hoàn thành, cần quy định trạng thái chờ/đã hoàn tất và cách phát lại những Message hợp lệ, thay vì tùy ý đưa một chuỗi gọi tool dở dang vào Prompt.

## 5. Đọc lại có thứ tự bằng JdbcTemplate

Với bảng transcript minh họa ở trên, reader sau sử dụng ORDER BY seq_no trực tiếp trong câu truy vấn:

~~~java
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderedConversationReader {

    private final JdbcTemplate jdbc;

    public OrderedConversationReader(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record StoredMessage(
            long sequence, String role, String content) {}

    public List<StoredMessage> read(
            String tenantId, String conversationId) {

        return jdbc.query("""
                SELECT seq_no, role, content
                FROM conversation_message
                WHERE tenant_id = ?
                  AND conversation_id = ?
                ORDER BY seq_no ASC
                """,
                (rs, rowNum) -> new StoredMessage(
                        rs.getLong("seq_no"),
                        rs.getString("role"),
                        rs.getString("content")
                ),
                tenantId, conversationId);
    }
}
~~~

Đây là reader **của kho transcript do ứng dụng xây dựng**, không phải class có thể đưa thẳng vào ChatMemoryRepository của Spring AI. Nếu muốn tự triển khai ChatMemoryRepository, cần đáp ứng toàn bộ hợp đồng API của phiên bản framework, bao gồm cách chuyển Message, clear, ghi/đọc, xử lý phiên và dữ liệu đặc biệt.

### Phân quyền trước khi đọc

Điều kiện tenant_id giúp giữ dữ liệu tenant riêng, nhưng **WHERE tenant_id = ? không thay thế được phân quyền nghiệp vụ**. Ứng dụng phải lấy tenant và người dùng từ ngữ cảnh xác thực, kiểm tra quyền đọc conversation, rồi mới gọi reader. Conversation ID là khóa tra cứu, không phải bằng chứng sở hữu.

Sử dụng placeholder JDBC giúp tách tham số khỏi cú pháp SQL. Khi phân trang hoặc chọn thứ tự động, không ghép trực tiếp tên cột do client cung cấp vào ORDER BY nếu không có danh sách giá trị được phép.

### Phân trang một lịch sử dài

Đối với giao diện hiển thị transcript dài, keyset pagination thường tiện hơn OFFSET:

~~~sql
SELECT seq_no, role, content
FROM conversation_message
WHERE tenant_id = :tenantId
  AND conversation_id = :conversationId
  AND seq_no > :afterSeq
ORDER BY seq_no ASC
LIMIT :pageSize;
~~~

Lưu seq_no cuối trang làm con trỏ cho lượt kế tiếp. Khi có xóa hoặc cập nhật đồng thời, ứng dụng vẫn cần quy định người dùng đang xem dữ liệu ở một thời điểm cố định (snapshot) hay một lịch sử đang thay đổi.

## 6. Kết nối với ChatMemoryRepository, ChatMemory và Advisor

Trong Spring AI, mối quan hệ khái niệm là:

~~~mermaid
flowchart TD
    U["Người dùng gửi yêu cầu"] --> C["ChatClient"]
    C --> A["Memory Advisor"]
    A --> M["ChatMemory"]
    M <--> R["ChatMemoryRepository dùng JDBC"]
    R <--> DB[("Cơ sở dữ liệu quan hệ")]
    A --> L["ChatModel"]
    L --> A
    A --> C
    C --> U
    DB -. "Tùy thiết kế ứng dụng" .-> T[("Kho transcript đầy đủ")]
~~~

ChatClient điều phối một lời gọi mô hình. Memory Advisor có thể truy xuất các Message cũ từ ChatMemory và đưa vào Prompt, rồi cập nhật bộ nhớ sau khi có phản hồi. ChatMemoryRepository phụ trách tầng lưu trữ của một triển khai ChatMemory.

Dùng repository JDBC giúp lưu dữ liệu bền vững giữa các lần khởi động hoặc giữa nhiều instance cùng dùng một database. Tuy nhiên, database bền vững **không tự động sửa thứ tự logic** nếu Message đã được ứng dụng lưu sai thứ tự, hoặc nếu các thread dùng chung ID.

### Cấu hình Spring AI minh họa

Đoạn code sau giả định đã có bean ChatMemoryRepository JDBC phù hợp với phiên bản Spring AI 1.x mà dự án đang dùng:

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
public class ConversationMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository jdbcRepository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(jdbcRepository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

Dependency starter, thiết lập datasource, bean JDBC repository và cơ chế khởi tạo schema phụ thuộc phiên bản Spring AI đang dùng. Nếu ứng dụng đồng thời có nhiều ChatMemoryRepository bean, cần chọn rõ bean JDBC mong muốn, tránh vô tình dùng repository in-memory.

Một lời gọi ChatClient có thể truyền mã hội thoại nhất quán:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "tenant-7:user-42:thread-17";

String answer = chatClient.prompt()
        .user("Tiếp tục ví dụ Java ở lượt trước.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Giá trị ID trong ví dụ chỉ để minh họa. Ứng dụng thực tế phải tạo/kiểm tra ID theo người dùng và tenant đã xác thực, không cho client tùy ý đọc lịch sử của người khác.

## 7. Cần kiểm tra ba vị trí thứ tự khác nhau

Ngay cả khi lược đồ JDBC lưu đúng thứ tự, ứng dụng vẫn có thể tạo Prompt sai nếu Advisor và phần ghép lịch sử không thống nhất.

**Vị trí 1 — Thứ tự khi ghi.** Kiểm tra các Message có đúng seq_no, turn_no, role, tool_call_id và định danh hội thoại không. Với repository framework, kiểm tra qua hành vi API và tích hợp thực tế thay vì giả định tên cột.

**Vị trí 2 — Thứ tự khi đọc ChatMemory.** Gọi ChatMemory.get(conversationId) và đối chiếu Message trả về. Lưu ý một MessageWindowChatMemory có thể chỉ trả các Message gần nhất, vì đó là chủ đích của chính sách cửa sổ.

**Vị trí 3 — Thứ tự trong Prompt được gửi.** Memory Advisor có thể bổ sung lịch sử bằng Message có role hoặc bằng mẫu văn bản, tùy loại Advisor. Kiểm tra cuối cùng phải xác nhận Prompt không đảo Message, không trộn conversation và không chứa hai bản lịch sử khi ứng dụng vừa thêm thủ công vừa bật Memory Advisor.

Thử nghiệm chỉ dùng câu hỏi “Tôi tên gì?” rồi quan sát LLM trả lời đúng **không chứng minh** thứ tự lưu/đọc đúng: mô hình có thể tình cờ đoán được hoặc nhận dữ kiện từ nguồn khác.

## 8. Độ bền JDBC và cửa sổ thông điệp là hai khái niệm độc lập

Giả sử cấu hình MessageWindowChatMemory chỉ giữ bốn Message gần nhất:

~~~text
1. USER:      Tôi ưu tiên ví dụ Java.
2. ASSISTANT: Tôi sẽ dùng Java.
3. USER:      Tôi muốn lưu ChatMemory bằng JDBC.
4. ASSISTANT: JDBC cho phép lưu bền vững.
5. USER:      Giải thích khả năng mở rộng.
6. ASSISTANT: Nhiều instance có thể dùng chung database.
~~~

Sau khi vượt ngưỡng, cửa sổ có thể chỉ còn Message 3–6. Thông tin “ưu tiên Java” không còn trong ChatMemory.get, **dù repository đang dùng JDBC**.

Vì vậy:

- **JDBC** giải quyết nơi và độ bền của dữ liệu được quản lý.
- **MessageWindowChatMemory** quyết định cửa sổ Message nào còn được quản lý.
- **ChatMemory.get** không mặc nhiên là API lấy toàn bộ transcript bất biến từ đầu cuộc hội thoại.
- **Kho transcript riêng** có thể phục vụ kiểm toán hoặc giao diện muốn đọc đầy đủ, với chính sách lưu giữ và phân quyền riêng.

Đừng tăng maxMessages vô hạn chỉ để giữ mọi dữ kiện. Giới hạn cửa sổ theo số Message chưa chắc tương ứng với giới hạn token, và việc gửi lại toàn bộ lịch sử sẽ tăng chi phí mô hình.

### Bổ sung bộ nhớ ngữ nghĩa khi cần

Nếu một dữ kiện quan trọng đã ra khỏi cửa sổ, ứng dụng có thể truy xuất từ transcript, kho thuộc tính có cấu trúc hoặc **Vector Store**:

~~~mermaid
flowchart LR
    Q["Câu hỏi mới"] --> M["ChatMemory: lượt gần nhất có thứ tự"]
    Q --> V["Vector Store: tìm dữ kiện liên quan"]
    V --> F["Lọc tenant, nguồn, thời gian, quyền"]
    M --> P["Ghép Prompt theo ngân sách token"]
    F --> P
    P --> L["ChatModel"]
    L --> A["Câu trả lời"]
~~~

Vector Store trả kết quả theo **mức độ tương đồng ngữ nghĩa**, không theo thứ tự seq_no của cuộc hội thoại. Không nên coi một tập kết quả similarity search là chuỗi Message có thứ tự. Hãy đưa chúng vào phần ngữ cảnh tham khảo với nguồn và thời điểm, đồng thời giữ đúng vai trò của các Message đang thuộc hội thoại gần đây.

## 9. Nhiều instance, retry và thứ tự hoàn tất

Một ứng dụng production có thể có nhiều instance cùng truy cập JDBC. Các vấn đề cần kiểm tra:

| Sự cố | Hậu quả | Biện pháp |
| --- | --- | --- |
| Hai instance cùng dùng MAX(seq_no)+1 | Va chạm vị trí hoặc lỗi khóa duy nhất | Cấp sequence trong transaction có khóa phù hợp |
| Yêu cầu B hoàn tất trước A | Thứ tự ghi không khớp thứ tự nhận | Chọn thứ tự logic và điều phối theo conversation |
| Timeout sau COMMIT rồi retry | Message bị chèn hai lần | Idempotency key/message_id ổn định |
| Chỉ ghi một phần của chuỗi tool | Message không hợp lệ khi phát lại | Trạng thái lượt và ranh giới ghi rõ ràng |
| Cache của instance A chưa cập nhật | Đọc lịch sử khác instance B | Đồng bộ/invalidation, repository chia sẻ |
| Khởi động lại với cấu hình khác | Đọc khác thứ tự hoặc khác số Message | Đồng bộ phiên bản, schema, maxMessages và Advisor |

Không nên giữ một khóa database mở **trong suốt thời gian chờ LLM trả lời** nếu có thể tránh được. Thay vào đó, ứng dụng có thể gán turn_no lúc tiếp nhận, lưu trạng thái đang xử lý rồi hoàn thiện phản hồi bằng các transaction ngắn, kết hợp cơ chế kiểm soát cạnh tranh và idempotency rõ ràng.

Cũng cần xem xét thao tác ChatMemory.clear(conversationId). Nếu yêu cầu A đã đọc lịch sử, người dùng nhấn xóa, rồi A trả lời và ghi Message sau khi clear, thông điệp cũ có thể xuất hiện lại. Muốn việc xóa có hiệu lực ngay theo sản phẩm, cần điều phối theo conversation hoặc dùng epoch/version và từ chối ghi của lượt thuộc thế hệ cũ.

## 10. Bảo toàn Message đa dạng và quan hệ giữa công cụ

Thông điệp thực tế không luôn chỉ gồm UserMessage và AssistantMessage dạng văn bản. Với ChatModel hỗ trợ công cụ hoặc đa phương thức, một lượt có thể chứa:

- UserMessage với nội dung/cấu trúc người dùng gửi.
- AssistantMessage yêu cầu gọi tool, kèm thông tin liên kết tương ứng.
- ToolResponseMessage chứa kết quả công cụ.
- AssistantMessage tổng hợp câu trả lời cuối cùng.

Nếu lưu vào cột content một chuỗi đã nối, ứng dụng có thể mất vai trò, tool_call_id, loại dữ liệu hoặc thứ tự nội bộ. Khi phục hồi Prompt, những chi tiết này có thể quyết định việc mô hình có xử lý đúng hay không.

**Khi xây ChatMemoryRepository tùy chỉnh**, cần kiểm tra hợp đồng Message hiện hành của Spring AI và khả năng chuyển đổi đầy đủ từng loại Message. Ví dụ DDL chỉ để minh họa vấn đề ORDER BY; nó không phải định dạng đầy đủ cho mọi Message do Spring AI hỗ trợ.

## 11. Quyền riêng tư, bảo mật và chi phí truy vấn

Khi đọc lại một lịch sử sai tenant nhưng đúng thứ tự, ứng dụng vẫn đang rò rỉ dữ liệu. Do đó, thứ tự và phân quyền phải được kiểm tra đồng thời.

| Yêu cầu | Hướng thực hiện |
| --- | --- |
| Xác thực/ủy quyền | Lấy tenant, user từ phiên xác thực, xác minh quyền truy cập thread |
| Phân vùng dữ liệu | Điều kiện truy vấn luôn gắn với tenant_id và conversation_id |
| Log | Không in transcript, Prompt hoặc nội dung nhạy cảm nguyên văn khi vận hành |
| Thời hạn lưu | Xác định chính sách cho ChatMemoryRepository, transcript, Vector Store và backup |
| Hiệu năng | Có index hỗ trợ bộ lọc tenant/thread và seq_no, đo kế hoạch truy vấn thực tế |
| Chi phí mô hình | Chỉ đưa Message và kết quả retrieval cần thiết vào Prompt, đo token |
| Prompt injection | Nội dung Message và tài liệu truy xuất vẫn là dữ liệu nguồn, không tự chuyển thành chỉ dẫn hệ thống |

Với lược đồ ví dụ, khóa chính (tenant_id, conversation_id, seq_no) cũng hỗ trợ kiểu truy vấn lọc thread và ORDER BY seq_no. Nhưng cần dùng EXPLAIN và số liệu thực để đánh giá chi phí, vì hiệu năng còn phụ thuộc kích thước bảng, phân bố khóa, truy vấn thực tế và cấu hình DB.

Một đoạn lịch sử có thứ tự đúng nhưng quá dài có thể vượt giới hạn context và tăng chi phí. Với mô hình chỉ cần các lượt gần nhất, có thể lấy N Message cuối theo thứ tự giảm dần, LIMIT N, rồi đảo lại theo thứ tự tăng dần ở tầng ứng dụng, đồng thời xử lý trường hợp có Message tool hoặc hệ thống đặc biệt.

## 12. Kiểm thử: xác minh thứ tự bằng dữ liệu thật

Để kiểm tra reader JDBC tùy chỉnh, hãy cố ý ghi các Message có seq_no khác thứ tự INSERT rồi kiểm tra kết quả đọc. Khi dùng lược đồ ở phần 3, cần có hàng conversation_cursor phù hợp trước khi chèn các Message.

Ví dụ một đoạn kiểm thử trong môi trường đã cấu hình repository và dữ liệu fixture:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;

import org.junit.jupiter.api.Test;

class OrderedConversationReaderTest {

    // Reader phải được inject từ test context thật.
    private OrderedConversationReader reader;

    @Test
    void readBackRespectsStoredSequence() {
        // Fixture đã chèn seq_no = 3, 1, 2 cho thread-7.
        List<OrderedConversationReader.StoredMessage> messages =
                reader.read("tenant-1", "thread-7");

        assertEquals(
                List.of(1L, 2L, 3L),
                messages.stream()
                        .map(OrderedConversationReader.StoredMessage::sequence)
                        .toList()
        );
    }
}
~~~

Đây là **sườn kiểm thử** để làm rõ assertion, chưa thể chạy độc lập nếu chưa có test context, bean reader và fixture. Khi kiểm thử tích hợp thực sự, cần xác minh cả transaction và ràng buộc khóa tại database.

Ở tầng Spring AI, kiểm tra thêm công khai qua ChatMemory:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class JdbcChatMemoryReadback {

    public static List<String> example(
            ChatMemoryRepository jdbcRepository, String conversationId) {

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(jdbcRepository)
                .maxMessages(20)
                .build();

        memory.add(conversationId, List.of(
                new UserMessage("Hãy dùng Java."),
                new AssistantMessage("Tôi sẽ dùng Java."),
                new UserMessage("Giải thích JDBC repository.")
        ));

        return memory.get(conversationId).stream()
                .map(message -> message.getText())
                .toList();
    }
}
~~~

Ví dụ mô tả đường đi API, **chưa kiểm thử khởi động lại**. Để xác minh độ bền và thứ tự sau restart, hãy ghi với một ChatMemory, tạo đối tượng/tiến trình mới trỏ tới cùng JDBC repository và kiểm tra Message đọc lại từ đó.

### Ma trận kiểm tra thực tế

| Tình huống | Điều phải đúng |
| --- | --- |
| SELECT chạy nhiều lần trên cùng dữ liệu | Thứ tự Message ổn định |
| INSERT đảo trình tự | Reader vẫn ORDER BY theo khóa thứ tự |
| Hai conversation ID dùng cùng số seq_no | Không trộn hai hội thoại |
| Hai tenant cùng conversation ID | Không rò rỉ Message qua tenant |
| Ghi đồng thời nhiều instance | Không cấp trùng vị trí; tuân thủ thứ tự logic đã chọn |
| Retry sau timeout | Không ghi thêm bản Message trùng |
| Restart ứng dụng | JDBC đọc lại cùng thứ tự các Message còn lưu |
| Cửa sổ vượt maxMessages | ChatMemory trả các Message còn trong cửa sổ theo chính sách |
| Tool call nhiều Message | Role và liên kết tool được giữ chính xác |
| Clear giữa yêu cầu đang chạy | Không tái xuất hiện dữ liệu cũ nếu sản phẩm đã cam kết quên |
| Truy xuất Vector Store | Dữ kiện ngữ nghĩa không bị giả làm lịch sử hội thoại tuần tự |

## 13. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| Reload làm đảo câu hỏi và câu trả lời | SQL thiếu ORDER BY hoặc dữ liệu thứ tự sai | Kiểm tra SELECT thực tế và khóa thứ tự đã ghi |
| Hai Message có cùng seq_no | Hai transaction cấp MAX+1 đồng thời | Kiểm tra constraint, transaction, khóa cursor |
| AssistantMessage đứng trước UserMessage | Ghi theo thứ tự hoàn tất thay vì thứ tự logic | Kiểm tra turn_no và lúc gán vị trí |
| Đọc ra lịch sử người khác | Lọc thiếu tenant hoặc ID bị dùng chung | Kiểm tra quyền và WHERE cho từng thread |
| Sau restart không còn lịch sử | Vẫn dùng repository in-memory, sai datasource hoặc schema | Kiểm tra bean repository và kết nối DB |
| Chỉ còn các lượt gần đây | MessageWindowChatMemory giới hạn cửa sổ | Kiểm tra maxMessages và kho transcript riêng |
| Bot quên dữ kiện dù JDBC vẫn có DB | Dữ kiện đã bị loại khỏi ChatMemory hoặc không đưa vào Prompt | Kiểm tra ChatMemory.get, Advisor và Prompt |
| Dữ liệu lặp sau retry | Không có idempotency key, hoặc lịch sử được ghép hai lần | Kiểm tra message_id và cơ chế thêm lịch sử |
| Sau clear Message cũ xuất hiện lại | Yêu cầu trước clear vẫn ghi sau clear | Kiểm tra phiên bản/epoch và xử lý đồng thời |
| Truy vấn lịch sử chậm | Thiếu index hoặc lấy toàn bộ transcript | EXPLAIN, phân trang và giới hạn Message cần đọc |

## 14. Thực hành tổng hợp

Hãy thử xây một chatbot Spring AI có ChatClient, MessageChatMemoryAdvisor, ChatMemory và JDBC ChatMemoryRepository. Nếu cần giữ toàn bộ lịch sử riêng với bộ nhớ cửa sổ, bổ sung bảng transcript tùy chỉnh như ví dụ trong bài.

**Giai đoạn A — Kiểm tra khả năng đọc lại**

1. Tạo hai conversation ID và gửi ba lượt hỏi đáp theo thứ tự đã biết.
2. Gọi ChatMemory.get với từng ID; ghi lại role và nội dung các Message.
3. Khởi động lại ứng dụng, dùng cùng database, cùng cấu hình repository và đọc lại Message.
4. Giảm maxMessages, vượt giới hạn rồi kiểm tra các Message cũ còn tồn tại trong ChatMemory hay không.

**Giai đoạn B — Kiểm tra thứ tự SQL và cạnh tranh**

1. Tạo transcript mẫu với seq_no, khóa ghép tenant/conversation/sequence.
2. Chèn các Message theo thứ tự vật lý 3, 1, 2; truy vấn với ORDER BY seq_no và đối chiếu kết quả 1, 2, 3.
3. Thử hai transaction cùng thêm Message vào một thread, xác minh không trùng seq_no.
4. Mô phỏng request A đến trước nhưng request B trả lời xong trước; xác định thứ tự mà sản phẩm yêu cầu.
5. Bổ sung điều phối theo thread hoặc turn_no/position_in_turn để việc phát lại tuân thủ thứ tự đó.

**Giai đoạn C — Quyền riêng tư và chi phí**

1. Dùng tài khoản khác tenant để thử truy vấn cùng conversation ID; đảm bảo từ chối truy cập.
2. Đo số token và độ trễ khi cửa sổ giữ 4, 12 hoặc 20 Message.
3. Nếu có Vector Store, thử hồi tưởng dữ kiện cũ và kiểm tra bộ lọc tenant/nguồn/thời điểm.
4. Gọi clear khi một yêu cầu còn đang xử lý, kiểm tra cơ chế ngăn ghi dữ liệu cũ sau xóa.

### Câu hỏi tự đánh giá

1. Vì sao không thể dựa vào thứ tự INSERT khi đọc lại Message?
2. Sắp theo created_at và message_id khác gì sắp theo seq_no do ứng dụng cấp?
3. Điều gì xảy ra nếu hai transaction cùng dùng MAX(seq_no)+1?
4. Khóa cursor theo conversation ID giải quyết điều gì, và còn thiếu gì để bảo đảm thứ tự tiếp nhận?
5. Vì sao cần phân biệt thứ tự trong một lượt gọi tool với thứ tự các lượt?
6. JDBC ChatMemoryRepository có đồng nghĩa giữ toàn bộ transcript vĩnh viễn không?
7. Vì sao cần kiểm tra cả dữ liệu lưu, ChatMemory.get và Prompt thực tế?
8. Vì sao kết quả từ Vector Store không thể được xem như chuỗi Message tuần tự?
9. Thao tác clear và yêu cầu đang chạy có thể tạo lỗi gì?
10. Phân quyền và conversation ID liên quan thế nào đến việc đọc lịch sử đúng thứ tự?

**Ghi nhớ:** JDBC giải quyết khả năng lưu trữ bền vững, còn **thứ tự hội thoại** phải được thiết kế từ lúc ghi và kiểm chứng ở cả lúc đọc. Hãy ghi khóa thứ tự rõ ràng, cấp phát an toàn khi đồng thời, dùng ORDER BY khi khôi phục transcript, giữ đúng role và các mối liên kết của Message, rồi xác minh ChatMemory và Advisor thực sự đưa ngữ cảnh đúng vào Prompt. Đồng thời phải tách biệt lịch sử đầy đủ, cửa sổ MessageWindowChatMemory và kết quả retrieval từ Vector Store để tránh sai ngữ cảnh, vượt chi phí hoặc truy xuất sai quyền.
