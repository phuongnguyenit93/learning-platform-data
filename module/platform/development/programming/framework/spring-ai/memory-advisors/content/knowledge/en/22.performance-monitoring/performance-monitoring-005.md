# Kiểm soát tăng trưởng số hội thoại và dung lượng kho lưu trữ

Một chatbot thử nghiệm có vài chục cuộc hội thoại thường hoạt động tốt với **ChatMemory** và repository lưu trong RAM. Nhưng khi triển khai cho hàng nghìn người dùng, số lượng conversation ID tăng mỗi ngày; ngoài Message của những lượt mới, hệ thống còn có thể lưu transcript đầy đủ, dữ kiện ngữ nghĩa trong **Vector Store**, sự kiện của **Session Memory**, log, trace và bản sao lưu. Nếu không đo lường và áp dụng vòng đời dữ liệu, ứng dụng có thể tăng chi phí lưu trữ ngay cả khi mỗi cuộc hội thoại chỉ giữ một cửa sổ nhỏ.

Bài học thuộc chương **Hiệu năng và giám sát** của module **SPRING_AI_MEMORY_ADVISORS**. Chúng ta sẽ thiết kế chỉ số theo dõi **số hội thoại đang hoạt động, số hội thoại mới, số Message, dung lượng kho lưu trữ và tốc độ tăng trưởng**, thực hành ước lượng dung lượng, quản lý retention/TTL, và bảo vệ tính nhất quán khi dọn dữ liệu. Những nguyên tắc này áp dụng cho **ChatClient**, **MessageChatMemoryAdvisor**, **ChatMemoryRepository**, bộ nhớ ngữ nghĩa qua Vector Store và kiến trúc mới dùng Session Memory.

**Mục tiêu chính:** kiểm soát tăng trưởng ở **toàn hệ thống**, không chỉ giới hạn vài Message trong một Prompt; giảm chi phí nhưng vẫn giữ đúng quyền riêng tư, khả năng truy xuất, thứ tự lượt và yêu cầu xóa của người dùng.

> **Bối cảnh phiên bản:** Spring AI 1.x dùng ChatMemory/ChatMemoryRepository và các Memory Advisor; theo tài liệu Spring AI hiện hành, nhóm API này được đánh dấu deprecated từ **2.1.0**, hướng thay thế là **Session Memory**. Session giữ event log và xây Prompt từ một active view. Bài trình bày cả hai mô hình và ghi rõ những chính sách không được mặc định là tính năng có sẵn của một repository.

## 1. Vấn đề tăng trưởng xuất hiện từ đâu?

Xét một ứng dụng hỗ trợ nhiều tổ chức:

~~~text
Ngày 1:
  100 người dùng
  150 conversation
  1.000 Message

Ngày 90:
  15.000 người dùng
  80.000 conversation
  2.000.000 Message
  350.000 Document/ký ức ngữ nghĩa
  nhiều bản sao transcript, log, backup
~~~

Những con số trên là **ví dụ giả định** để hình dung kích thước hệ thống, không phải benchmark của Spring AI.

Một lời gọi ChatClient có thể chạm nhiều nơi:

~~~mermaid
flowchart TD
    USER["User gửi câu hỏi"] --> API["API + quyền tenant/thread"]
    API --> CC["ChatClient / Advisor chain"]
    CC --> SHORT["ChatMemory: Message gần nhất"]
    SHORT <--> REP[("ChatMemoryRepository RAM/JDBC")]
    CC --> VSEARCH["Semantic retrieval"]
    VSEARCH <--> VECTOR[("Vector Store")]
    CC --> MODEL["ChatModel"]
    MODEL --> UI["Trả lời"]
    CC --> TRANSCRIPT[("Transcript nghiệp vụ nếu có")]
    CC --> EVENT[("Session event log nếu dùng")]
    CC --> OBS[("Metric, trace, audit")]
    REP --> BACKUP["Backup theo chính sách"]
    VECTOR --> BACKUP
    TRANSCRIPT --> BACKUP
~~~

**Mỗi mũi tên lưu trữ là một phạm vi tăng trưởng và lưu giữ có thể khác nhau.** Chỉ nhìn kích thước bảng ChatMemory sẽ bỏ sót Vector Store và transcript; chỉ nhìn token của ChatModel sẽ không cho biết ổ đĩa còn bao lâu sẽ đầy.

### Những kiểu tăng trưởng khác nhau

| Loại tăng trưởng | Nguyên nhân điển hình | Tác động |
| --- | --- | --- |
| **Số conversation** | Mỗi user tạo nhiều thread, các thread cũ không được đóng/xóa | Nhiều khóa, metadata, chỉ mục và quyền |
| **Số Message** | Mỗi turn có UserMessage, AssistantMessage, đôi khi tool Message | Nhiều bản ghi và chi phí đọc/ghi |
| **Dung lượng Message** | Prompt, câu trả lời, JSON tool và tài liệu dài | Tăng byte/Message dù số Message không tăng mạnh |
| **Session event log** | Lưu sự kiện xuyên nhiều turn, compaction chỉ đổi active view | Event vẫn chiếm dung lượng nếu không có retention |
| **Vector Store** | Lưu Message hoặc facts thành nhiều Document có embedding | Vector/index tăng, lưu trùng chunks, chi phí embedding |
| **Transcript đầy đủ** | UI/audit lưu lịch sử riêng | Một nội dung có thể xuất hiện ở nhiều kho |
| **Log/trace và backup** | Lưu dữ liệu thô hoặc snapshot trong thời gian dài | Dung lượng và phạm vi dữ liệu nhạy cảm tăng |

Vì thế cần theo dõi **số lượng, tốc độ tăng, kích thước và thời hạn lưu** ở từng kho, thay vì dùng một chỉ số “memory size” chung chung.

## 2. Phải phân biệt maxMessages với retention/TTL

Đây là nhầm lẫn quan trọng nhất.

**MessageWindowChatMemory** giới hạn số Message được giữ trong **một conversation ID**. Với hành vi hiện hành được Spring AI mô tả, khi vượt ngưỡng, Message cũ được loại theo **ranh giới turn**, đồng thời SystemMessage có quy tắc bảo toàn riêng. Default maxMessages thường là **20** nếu không cấu hình khác.

Ví dụ:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(20)
        .build();
~~~

Cấu hình này **không** đặt giới hạn:

- Tối đa **20 cuộc hội thoại** trong hệ thống.
- Tối đa **20 Message của toàn bộ tenant**.
- Xóa một conversation sau **20 ngày** không hoạt động.
- Tối đa **20 KB** hoặc **20.000 token**.
- Tổng dung lượng database tối đa **20 MB**.
- Tự xóa transcript, Vector Store hoặc backup.

Nếu có **100.000 conversation** và mỗi cuộc giữ tối đa 20 Message, hệ thống vẫn có thể quản lý tới khoảng **2.000.000 Message** ở kho ChatMemory, trước khi tính Message hệ thống, kích thước thực tế và các kho khác.

### Ba chính sách phải đặt tên rõ ràng

| Chính sách | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Window/active view** | Mô hình được đọc bao nhiêu lịch sử? | Tối đa 20 Message gần nhất |
| **Retention/TTL** | Dữ liệu được lưu bao lâu? | Xóa thread sau 90 ngày không hoạt động theo chính sách |
| **Quota/capacity** | Tenant hoặc hệ thống được dùng tối đa bao nhiêu? | Giới hạn số thread, dung lượng hoặc token |
| **Compaction** | Làm ngắn ngữ cảnh mà vẫn giữ ý chính ra sao? | Tóm tắt các lượt cũ, bảo toàn nguồn |
| **Archival** | Dữ liệu có được chuyển sang kho ít tốn kém? | Lưu transcript có quyền truy cập hạn chế |
| **Deletion** | Khi yêu cầu xóa, những nơi nào phải xóa? | ChatMemory, transcript, Vector Store, cache, backup theo chính sách |

Một cửa sổ 20 Message có thể giữ nguyên không giới hạn thời gian **nếu không có TTL/cleanup**; ngược lại, một transcript lưu 30 ngày có thể chứa hàng nghìn Message dù active Prompt chỉ lấy 10.

### Session Memory càng cần phân biệt log và view

Theo Spring AI 2.1, Session Memory lưu các **SessionEvent** trong event log và tạo **active view** cho Prompt. **EventFilter**, compaction hoặc giới hạn lượt làm ngắn phần được nạp vào mô hình nhưng **không đồng nghĩa xóa các event cũ khỏi log**. Vì vậy một session có thể có Prompt nhỏ trong khi event log vẫn tăng theo thời gian.

**Kết luận:** muốn kiểm soát dung lượng, cần retention trên **kho dữ liệu thật**, không chỉ một cấu hình giới hạn ngữ cảnh.

## 3. Những chỉ số tối thiểu cần theo dõi

Một dashboard hữu ích trả lời ít nhất bốn câu hỏi:

1. **Có bao nhiêu hội thoại?**
2. **Mỗi ngày có thêm bao nhiêu hội thoại và Message?**
3. **Dữ liệu đang chiếm bao nhiêu byte?**
4. **Với tốc độ hiện tại, khi nào sẽ chạm ngưỡng dung lượng/quota?**

| Chỉ số | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| conversations_total | conversation | Tổng thread chưa bị xóa theo chính sách ứng dụng |
| conversations_active | conversation | Thread có hoạt động trong cửa sổ thời gian đã định |
| conversations_created_daily | conversation/ngày | Tốc độ tạo thread mới |
| conversations_deleted_daily | conversation/ngày | Tốc độ dọn/xóa thread |
| messages_stored_total | Message | Quy mô Message ở kho được đo |
| messages_added_daily | Message/ngày | Mức phát sinh dữ liệu hội thoại |
| avg_messages_per_conversation | Message/conversation | Mật độ Message |
| p95_messages_per_conversation | Message/conversation | Kiểm tra phần đuôi phân bố, phát hiện thread bất thường |
| avg_bytes_per_message | byte/Message | Kích thước trung bình dữ liệu lưu |
| storage_bytes | byte | Dung lượng thực tế của bảng, chỉ mục hoặc collection |
| storage_growth_bytes_per_day | byte/ngày | Tốc độ tăng sau ghi mới và cleanup |
| retention_backlog | conversation/Message | Số mục đã hết hạn nhưng chưa được xử lý |
| deletion_failure_rate | tỷ lệ | Tần suất job xóa thất bại |
| memory_read_latency | thời gian | Thời gian tải lịch sử theo conversation ID |
| memory_write_latency | thời gian | Thời gian thêm/ghi Message |
| prompt_tokens | token | Kích thước ngữ cảnh gửi ChatModel |
| vector_documents_total | Document | Số mục được index trong Vector Store |
| embedding_write_rate | Document/ngày | Tốc độ phát sinh ký ức ngữ nghĩa |
| retrieval_latency | thời gian | Độ trễ tìm kiếm tương đồng |

**Mọi chỉ số phải có định nghĩa:** “active” là có Message trong 24 giờ, 7 ngày hay 30 ngày? “deleted” là đã đánh dấu xóa, đã xóa ChatMemory hay xóa khỏi mọi kho? “storage bytes” là payload hay cả index/backup? Nếu các nhóm đo khác nhau, dashboard có thể báo “giảm dung lượng” dù vẫn còn bản sao trong Vector Store.

### Phân phối quan trọng hơn một trung bình

Một tenant có 10.000 thread nhỏ và một thread chứa transcript rất lớn có thể có **trung bình** thấp nhưng vẫn gặp thời gian đọc và chi phí cao. Nên xem percentiles hoặc phân nhóm theo kích thước:

~~~text
0–10 Message
11–50 Message
51–200 Message
201–1.000 Message
Trên 1.000 Message
~~~

Các nhóm này là ví dụ để theo dõi **kho transcript/event**, không phải ngưỡng mặc định của MessageWindowChatMemory. Đừng suy ra mỗi conversation trong ChatMemory đều có thể giữ số Message tùy ý khi cửa sổ 20 đang hoạt động.

## 4. Không biến conversationId thành nhãn metric

Micrometer/Prometheus thường dùng **tags/labels** để phân nhóm chỉ số. Nếu đặt conversationId làm label, ứng dụng có thể tạo **một time series cho mỗi conversation**:

~~~text
SAI:
  chat_memory_messages{conversation_id="A", user_id="Lan"} 8
  chat_memory_messages{conversation_id="B", user_id="Lan"} 7
  chat_memory_messages{conversation_id="C", user_id="Minh"} 15
  ... thêm hàng triệu series

TỐT HƠN:
  app_memory_ops_total{operation="read", outcome="success"}
  app_memory_ops_total{operation="write", outcome="error"}
  app_memory_storage_bytes{backend="jdbc"}
~~~

Đây là **bảo vệ hiệu năng và quyền riêng tư** cùng lúc:

- Conversation ID, user ID, email là **giá trị có cardinality cao**; label động có thể gây nổ số chuỗi thời gian, bộ nhớ và chi phí hệ thống giám sát.
- Label có dữ liệu nhận dạng cũng dễ xuất hiện ở dashboard, truy vấn metrics, cảnh báo và export.
- Thay bằng tag có **tập giá trị nhỏ, được kiểm soát** như operation, backend, outcome, policy tier.

Đối với theo dõi theo tenant, có thể ghi **bảng tổng hợp quota/capacity theo tenant trong database có quyền truy cập**, hoặc phát số liệu tổng hợp cho một nhóm tenant hữu hạn đã cấu hình. **Không mặc định dùng raw tenantId làm Prometheus label** khi số tenant lớn hoặc biến động.

### Phân biệt metrics và traces

Spring AI cung cấp observability cho ChatClient/Advisor, ChatModel, EmbeddingModel và VectorStore thông qua hệ sinh thái Micrometer/Spring Boot. Các observation giúp đo thời gian và một số tham số của lời gọi, nhưng **không tự biến thành bộ giám sát dung lượng mọi kho memory**.

Thực tế nên kết hợp:

1. **Built-in observations** cho độ trễ ChatClient/ChatModel/VectorStore.
2. **Application metrics** cho số conversation, Message, cleanup và quota.
3. **Database metrics** cho dung lượng bảng, index, kết nối và I/O.
4. **Audit/trace giới hạn quyền** để điều tra một request cụ thể mà không đưa dữ liệu nhạy cảm vào label.

Không ghi nguyên văn UserMessage, AssistantMessage, Prompt, tool result hoặc retrieved Document vào metric hoặc trace theo mặc định.

## 5. Công thức ước lượng dung lượng lưu trữ

Mỗi kho có kích thước bản ghi khác nhau. Ta bắt đầu bằng một mô hình đơn giản để lập ngân sách:

~~~text
messagesPerDay = turnsPerDay × storedMessagesPerTurn

rawBytesPerDay = messagesPerDay × avgSerializedMessageBytes

estimatedStoragePerDay =
    rawBytesPerDay × storageOverheadFactor

estimatedLiveStorage =
    estimatedStoragePerDay × retentionDays
~~~

Trong đó:

- **turnsPerDay:** số lượt hỏi đáp mỗi ngày, không phải số HTTP request thất bại.
- **storedMessagesPerTurn:** thường từ UserMessage và AssistantMessage cuối, nhưng có thể tăng vì tool calls hoặc SessionEvent.
- **avgSerializedMessageBytes:** byte UTF-8 hoặc kích thước payload thực trên kho, không phải số ký tự.
- **storageOverheadFactor:** hệ số chỉ mục, metadata, page/row overhead, phiên bản hoặc bản sao, cần đo thực tế.
- **retentionDays:** thời gian lưu hiệu dụng nếu có cleanup hoạt động đúng.

Đây là **mô hình xấp xỉ**, không phải phép đo dung lượng vật lý. Một số DB giữ dung lượng cấp phát sau DELETE, có WAL/redo log, vacuum, replica và snapshot; lưu Vector Store còn cần tính kích thước vector, thuật toán index và nội dung Document.

### Bài toán giả định có số liệu

Giả sử:

~~~text
50.000 lượt hoàn tất / ngày
2 Message được ghi / lượt
Trung bình 2 KB dữ liệu tuần tự hóa / Message
Hệ số overhead giả định: 1,5
Retention: 30 ngày

Message mới/ngày = 50.000 × 2 = 100.000
Payload/ngày = 100.000 × 2 KB ≈ 200 MB
Ước lượng sau overhead/ngày ≈ 300 MB
Dung lượng live 30 ngày ≈ 9 GB
~~~

Nếu giữ **180 ngày** thay vì 30 ngày ở tốc độ không đổi, ước lượng thành khoảng **54 GB**. Đó chỉ là tính cho **kho Message đã chọn**, chưa cộng Vector Store, event log, transcript, backup, WAL, replica hoặc dự phòng tăng trưởng.

**Quan trọng:** giữ 30 ngày không có nghĩa phần ghi trước đó tự biến mất. Công thức giả định cleanup thực thi đúng và hoạt động ổn định; nếu không, storage có thể gần với tổng dữ liệu tạo từ ngày ứng dụng bắt đầu chạy.

## 6. Tăng trưởng số hội thoại và số Message không cùng tốc độ

Giả sử sản phẩm mỗi ngày tạo 1.000 thread mới, nhưng chỉ 100 thread được sử dụng tiếp sau một tuần. Nếu không đóng hoặc xóa thread, **số khóa hội thoại** có thể tăng nhanh dù phần lớn không còn hoạt động.

Một ước lượng đơn giản:

~~~text
threadsEndOfDay =
    threadsStartOfDay
    + createdToday
    - deletedToday
    - physicallyArchivedToday
~~~

Nếu “archived” chỉ đổi trạng thái còn dữ liệu vẫn ở kho cũ, **không được trừ archivedToday khỏi tổng dung lượng**. Phải phân biệt số thread **hiển thị cho người dùng**, số thread **active**, số thread **được lưu**, và số thread **đã xóa vật lý**.

### Nên đo theo cohort

Một cách phân tích hữu ích là gom theo **tháng tạo** rồi xem sau 7, 30 và 90 ngày còn bao nhiêu thread được dùng lại:

| Nhóm cohort | Mục đích |
| --- | --- |
| Conversation mới trong ngày | Đánh giá tốc độ sản sinh dữ liệu |
| Không hoạt động 7 ngày | Xác định cơ hội đưa vào trạng thái inactive |
| Không hoạt động 30 ngày | Dự báo retention/archival |
| Không hoạt động 90 ngày | Đối chiếu chính sách lưu và compliance |
| Active lâu năm | Phát hiện thread cực dài cần compaction hoặc phân kỳ |

Đừng tự xóa một thread chỉ vì nó “không hoạt động” nếu sản phẩm hoặc luật/hợp đồng yêu cầu lưu lâu hơn. Retention là **chính sách nghiệp vụ và pháp lý**, không phải chỉ một cron job.

## 7. Đo số conversation bằng dữ liệu nghiệp vụ của chính ứng dụng

Không nên giả định ChatMemoryRepository cung cấp đầy đủ thống kê **theo tenant, user, thời điểm tạo, thời điểm hoạt động và trạng thái xóa**. Những thông tin đó thường thuộc **bảng thread nghiệp vụ** do ứng dụng tự quản lý.

Ví dụ schema PostgreSQL **do ứng dụng tự thiết kế**, không phải schema mặc định của JdbcChatMemoryRepository:

~~~sql
CREATE TABLE chat_thread (
    tenant_id          UUID NOT NULL,
    thread_id          UUID NOT NULL,
    memory_key         UUID NOT NULL UNIQUE,
    status             VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    created_at         TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_activity_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    retention_until    TIMESTAMPTZ,
    policy_version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, thread_id)
);

CREATE INDEX idx_chat_thread_retention
ON chat_thread (retention_until, status);

CREATE INDEX idx_chat_thread_activity
ON chat_thread (status, last_activity_at);
~~~

Một hệ thống nhiều tenant còn cần bảng quyền thành viên/actor và cơ chế kiểm tra quyền trước khi tra memoryKey. Bảng ở đây chỉ minh họa phần **theo dõi vòng đời/capacity**, không phải giải pháp ACL đầy đủ.

### Một số truy vấn tổng hợp

~~~sql
-- Tổng số thread còn được quản lý theo trạng thái.
SELECT status, COUNT(*) AS thread_count
FROM chat_thread
GROUP BY status;

-- Số thread có hoạt động trong 7 ngày gần nhất.
SELECT COUNT(*) AS active_7d
FROM chat_thread
WHERE status = 'ACTIVE'
  AND last_activity_at >= CURRENT_TIMESTAMP - INTERVAL '7 days';

-- Số thread mới theo ngày (PostgreSQL).
SELECT DATE_TRUNC('day', created_at) AS day_bucket,
       COUNT(*) AS created_count
FROM chat_thread
WHERE created_at >= CURRENT_TIMESTAMP - INTERVAL '30 days'
GROUP BY DATE_TRUNC('day', created_at)
ORDER BY day_bucket;

-- Số thread đến hạn dọn theo chính sách lưu.
SELECT COUNT(*) AS retention_backlog
FROM chat_thread
WHERE status = 'ACTIVE'
  AND retention_until IS NOT NULL
  AND retention_until < CURRENT_TIMESTAMP;
~~~

Không nên chạy những truy vấn aggregate nặng trực tiếp mỗi lần người dùng mở dashboard. Với bảng rất lớn, có thể tổng hợp theo chu kỳ vào một bảng capacity snapshot và dùng các phép đo giảm tần suất.

**Không lấy số thread bằng COUNT(DISTINCT conversationId) trên mỗi Prompt.** Đó vừa là thao tác tốn kém khi dữ liệu lớn vừa không đáp ứng nhu cầu theo dõi metadata/ACL chính xác.

## 8. Đo dung lượng vật lý thay vì chỉ đếm hàng

Trong PostgreSQL, các hàm như **pg_relation_size** và **pg_total_relation_size** có thể dùng để đo dung lượng đã cấp phát cho một quan hệ. Ví dụ trên **bảng nghiệp vụ tự quản lý**:

~~~sql
SELECT
    pg_size_pretty(
        pg_total_relation_size('public.chat_thread')
    ) AS total_with_indexes,
    pg_total_relation_size('public.chat_thread')
        AS total_bytes;
~~~

Cần phân biệt:

- **Payload bytes:** tổng kích thước dữ liệu tuần tự hóa.
- **Table bytes:** dung lượng quan hệ được database cấp phát.
- **Index bytes:** chi phí chỉ mục để tăng tốc truy vấn.
- **Total relation bytes:** bảng, index và một số storage phụ trợ theo semantics PostgreSQL.
- **Database/cluster bytes:** nhiều bảng, WAL, replica, backup và filesystem.

Đo từ **cơ chế metrics/SQL dành cho backend được triển khai**, không giả định mọi hệ thống (Redis, MongoDB, Vector Store cloud) đều dùng câu SQL PostgreSQL.

Không dùng quyền DB sản xuất cao hơn mức cần thiết chỉ để cho một exporter đọc toàn bộ Message thô. Một service thống kê nên đọc **số liệu tổng hợp có quyền**.

## 9. Micrometer: đo thao tác bộ nhớ nhưng tránh metric cardinality cao

Có thể tạo một lớp đo số thao tác và thời gian gọi ChatMemory. Ví dụ độc lập với ChatClient, sử dụng **MeterRegistry** từ Micrometer:

~~~java
import java.util.function.Supplier;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class MemoryOperationMetrics {

    public enum Operation {
        READ, WRITE, CLEAR
    }

    private final MeterRegistry registry;

    public MemoryOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(
            Operation operation,
            String backend,
            Supplier<T> action) {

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
            sample.stop(Timer.builder("app.memory.operation.duration")
                    .tag("operation", operation.name().toLowerCase())
                    .tag("backend", backend)
                    .tag("outcome", outcome)
                    .register(registry));

            Counter.builder("app.memory.operation.total")
                    .tag("operation", operation.name().toLowerCase())
                    .tag("backend", backend)
                    .tag("outcome", outcome)
                    .register(registry)
                    .increment();
        }
    }
}
~~~

**Chú ý:**

- **backend** phải là tập giá trị nhỏ do server kiểm soát, ví dụ “jdbc”, “redis”, “in_memory”; không nhận nguyên một URL kết nối động hoặc chuỗi tùy ý từ request.
- Không gắn **conversationId, userId, tenantId, nội dung Message** vào các tag.
- Đoạn code bắt RuntimeException là một quy tắc đơn giản; trong hệ thống thật cần xác định trạng thái timeout/cancellation, lỗi checked, và outcome phù hợp.
- Timer đo thời gian thực hiện **action** được truyền vào; nó không tự đo tất cả Memory Advisor nếu code gọi ở vị trí không đúng.

Một service có thể dùng:

~~~java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class MeasuredMemoryReader {

    private final ChatMemory memory;
    private final MemoryOperationMetrics metrics;

    public MeasuredMemoryReader(
            ChatMemory memory,
            MemoryOperationMetrics metrics) {
        this.memory = memory;
        this.metrics = metrics;
    }

    public List<Message> get(String authorizedConversationId) {
        // Tầng nghiệp vụ phải kiểm tra quyền trước khi gọi get().
        return metrics.record(
                MemoryOperationMetrics.Operation.READ,
                "jdbc",
                () -> memory.get(authorizedConversationId)
        );
    }
}
~~~

Nếu ChatClient dùng **MessageChatMemoryAdvisor tự gọi ChatMemory**, service sẽ không đi qua MeasuredMemoryReader. Muốn đo toàn bộ đường Advisor, cần dùng **instrumented ChatMemory/repository wrapper**, custom Advisor phù hợp hoặc những observation có sẵn và đọc thêm số liệu từ backend. Không được nhìn một metric ở service rồi tưởng nó đã bao phủ mọi lần memory.get.

### Đừng để metric phá nghiệp vụ

Trong production, hệ thống giám sát không nên là điểm lỗi khiến ChatMemory không thể hoạt động, trừ khi có chính sách compliance/chargeback yêu cầu giao dịch phải ghi audit thành công. Cần thiết kế rõ hành vi khi metric exporter chậm hoặc registry gặp lỗi.

## 10. Gauge số conversation: tránh COUNT(*) ở mỗi lần scrape

Một Gauge trong Micrometer thường được đọc theo lịch thu thập của hệ thống giám sát. Nếu Gauge chạy **SELECT COUNT(*)** trên một bảng lớn trong từng lần scrape, số lượng instance và dashboard có thể vô tình tạo tải đáng kể cho database.

Cách phù hợp hơn là **tổng hợp định kỳ vào một snapshot** trong bộ nhớ tiến trình, rồi để Gauge đọc snapshot nhanh:

~~~java
import java.util.concurrent.atomic.AtomicLong;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ConversationCapacityMetrics {

    private final JdbcTemplate jdbc;
    private final AtomicLong activeCount = new AtomicLong(0);
    private final AtomicLong expiredCount = new AtomicLong(0);

    public ConversationCapacityMetrics(
            JdbcTemplate jdbc,
            MeterRegistry registry) {
        this.jdbc = jdbc;

        Gauge.builder(
                "app.chat.conversations.active",
                activeCount,
                AtomicLong::doubleValue)
                .register(registry);

        Gauge.builder(
                "app.chat.conversations.expired_pending",
                expiredCount,
                AtomicLong::doubleValue)
                .register(registry);
    }

    @Scheduled(fixedDelay = 60_000)
    public void refresh() {
        Long active = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM chat_thread
                WHERE status = 'ACTIVE'
                """,
                Long.class);

        Long expired = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM chat_thread
                WHERE status = 'ACTIVE'
                  AND retention_until IS NOT NULL
                  AND retention_until < CURRENT_TIMESTAMP
                """,
                Long.class);

        activeCount.set(active == null ? 0 : active);
        expiredCount.set(expired == null ? 0 : expired);
    }
}
~~~

**Phân biệt metric với nguồn sự thật:**

- Gauge trên chỉ là **bản chụp định kỳ**; có thể trễ theo lịch và thời gian truy vấn.
- Nếu refresh thất bại, giá trị cũ vẫn còn. Cần metric riêng cho **thời điểm refresh thành công cuối cùng** và cảnh báo dữ liệu đo bị stale.
- Mỗi instance dùng cùng database có thể cùng chạy truy vấn. Ứng dụng lớn nên cân nhắc **một aggregator chuyên trách** hoặc bảng tổng hợp.
- Số thread từ bảng nghiệp vụ không phải số Message vật lý trong ChatMemoryRepository.
- **@Scheduled** cần bật scheduling trong Spring Boot/Spring Framework; code không tự kích hoạt scheduler.
- Với bảng lớn, cần đo kế hoạch truy vấn/độ trễ thay vì giả định COUNT(*) rẻ mãi.

### Nếu có rất nhiều tenant

Có thể duy trì một **bảng capacity_daily** với khóa (tenant_id, date_bucket) trong database có ACL; dashboard quản trị truy vấn số liệu tổng hợp theo tenant sau khi xác minh quyền. Nếu có hàng chục nghìn tenant, không nên đẩy mọi raw tenantId thành label Prometheus động.

Khi cần cảnh báo theo nhóm, dùng tier hoặc nhóm capacity có **số giá trị hữu hạn**. Dữ liệu chi tiết theo tenant phù hợp hơn với bảng tổng hợp có quyền đọc, không phải hàng triệu metric series.

## 11. Thiết kế vòng đời trước khi chạy cleanup

Một chính sách retention cần nhiều điều kiện hơn câu “xóa mọi cuộc hội thoại cũ hơn 30 ngày”.

**Các câu hỏi phải trả lời:**

1. Thời hạn tính từ **thời điểm tạo**, **lần hoạt động cuối**, hay **lần người dùng yêu cầu giữ lại**?
2. Thread nhóm của nhiều thành viên có thời hạn khác thread cá nhân không?
3. Dữ liệu cần giữ để kiểm toán hoặc theo quy định có ngoại lệ không?
4. Người dùng có quyền **xuất dữ liệu** trước khi xóa không?
5. Sau khi đóng thread, nội dung còn được đọc vào Prompt không?
6. Thread đã xóa có thể được tạo lại với cùng ID không?
7. Phải xóa ở **ChatMemory, transcript, Vector Store, Session event log, cache, log và backup** nào?
8. Xóa ngay hay qua trạng thái **DELETING** có thể retry?
9. Có stream hoặc tool call đang chạy sẽ ghi dữ liệu trở lại không?
10. Kho có TTL gốc hay phải có application cleanup?

Một bảng chính sách minh họa:

| Loại hội thoại | Retention giả định | Sau thời hạn | Ngoại lệ |
| --- | --- | --- | --- |
| Session khách chưa đăng nhập | 1 ngày | Xóa dữ liệu tạm | Theo yêu cầu sản phẩm |
| Chat cá nhân | 90 ngày không hoạt động | Đóng và xóa theo quy trình | Nếu được phép lưu lâu hơn |
| Chat dự án tổ chức | 180 ngày sau khi đóng | Archive hoặc xóa | Theo chính sách quản trị |
| Chat cần lưu phục vụ kiểm toán | Theo nghĩa vụ đã xác minh | Kho bảo quản có quyền kiểm soát | Legal hold hoặc thời hạn pháp lý |
| Hội thoại thử nghiệm | 7–30 ngày | Dọn dữ liệu test | Không chứa dữ liệu production |

**Các thời hạn chỉ là ví dụ sản phẩm, không phải quy định pháp lý hay mặc định Spring AI.** Chính sách thật phải được phê duyệt phù hợp mục đích lưu trữ, quyền xóa và yêu cầu sản phẩm.

### “Inactive”, “archived” và “deleted” là ba trạng thái khác nhau

~~~text
ACTIVE:
  Được phép gửi Message theo chính sách.

INACTIVE:
  Không có hoạt động gần đây, có thể còn được xem lịch sử.

ARCHIVED:
  Không tiếp tục chat; dữ liệu có thể đã chuyển sang kho lưu dài hạn.

DELETING:
  Đang xóa qua nhiều kho; phải chặn request mới trái chính sách.

DELETED:
  Đã hoàn thành các bước xóa theo phạm vi được cam kết.
  Có thể vẫn có audit tối thiểu theo chính sách được phép.
~~~

**Một row được đặt trạng thái DELETED không chứng minh mọi byte đã biến mất.** Nếu bản sao ở Vector Store, snapshot hoặc backup còn tồn tại, cần báo đúng tình trạng và phạm vi đã xử lý.

## 12. TTL của backend: khả năng và những điều phải kiểm chứng

Một số repository có tùy chọn hết hạn bản ghi hoặc khóa ở mức lưu trữ:

- **InMemoryChatMemoryRepository** lưu trong tiến trình, không có ý nghĩa lưu bền vững sau restart.
- **JdbcChatMemoryRepository** dùng database quan hệ; lifecycle theo tenant/thread thường do ứng dụng/DB quản lý.
- **RedisChatMemoryRepository** có tùy chọn **timeToLive** trong các phiên bản hỗ trợ.
- **MongoChatMemoryRepository** có cấu hình **ttl** và cơ chế index tương ứng.
- **SessionRepository** giữ event log theo hợp đồng riêng; active view/compaction không tự là TTL.

Không nên mặc định TTL có cùng ngữ nghĩa: có backend hết hạn theo **khóa**, **Message/Document**, **thời gian tạo**, hoặc **thời gian cập nhật**. Đặc tính hết hạn cũng có thể bất đồng bộ.

| Câu hỏi cần kiểm chứng | Rủi ro |
| --- | --- |
| TTL gia hạn khi đọc hay khi ghi? | Thread được dùng thường xuyên vẫn hết hạn, hoặc tồn tại quá lâu |
| Xóa key hay từng Message? | Lịch sử có thể không đầy đủ |
| Hết hạn có xóa ACL/thread metadata không? | ID mồ côi hoặc luồng truy xuất khác vẫn còn |
| Vector Store được xóa theo không? | Ký ức ngữ nghĩa tồn tại ngoài ChatMemory |
| Replica và backup giữ bản sao bao lâu? | Kỳ vọng xóa không khớp |
| Đổi TTL khi deploy có hiệu lực ra sao? | Nhiều conversation hết hạn/được giữ bất ngờ |

Nếu chưa có **integration test trên backend thật** cho các câu hỏi này, bật TTL chưa thể coi là một chiến lược retention hoàn chỉnh.

## 13. Cleanup nhiều kho: trạng thái, retry và idempotency

Một thao tác:

~~~java
chatMemory.clear(conversationId);
~~~

chỉ áp dụng cho **ChatMemory tương ứng**. Nó **không tự xóa** transcript nghiệp vụ, Vector Store, Session log, backup hoặc dữ liệu đã chuyển tới nhà cung cấp ChatModel.

Một quy trình nhiều kho có thể là:

~~~mermaid
flowchart TD
    POLICY["Retention/đề nghị xóa hợp lệ"] --> ELIGIBLE["Tìm thread đến hạn, không bị hold"]
    ELIGIBLE --> MARK["Transaction: ACTIVE sang DELETING, tăng version"]
    MARK --> REJECT["Chặn request mới và commit của request cũ"]
    REJECT --> MEMORY["Xóa ChatMemory hoặc Session theo API"]
    MEMORY --> VECTOR["Xóa Document và embedding theo ID"]
    VECTOR --> TRANSCRIPT["Xóa transcript và cache theo chính sách"]
    TRANSCRIPT --> VERIFY["Xác minh các kho chính"]
    VERIFY --> DONE["Đánh dấu DELETED, ghi audit tối thiểu"]
    MEMORY -. "Lỗi" .-> RETRY["Retry idempotent, có giới hạn"]
    VECTOR -. "Lỗi" .-> RETRY
    RETRY --> MEMORY
~~~

Đây là **kiến trúc nghiệp vụ đề xuất**, không phải một transaction mặc định của Spring AI giữa JDBC, Redis, Vector Store và các nhà cung cấp bên ngoài.

### Tại sao cần DELETING?

Nếu worker xóa Message trong khi một stream còn đang chạy, stream đó có thể hoàn thành và **ghi Message trở lại sau clear**. Đặt DELETING trước bước xóa giúp:

- Chặn những request **mới** đọc/ghi trái chính sách.
- Tăng **epoch/version** để phát hiện request cũ không còn được commit.
- Cho phép retry khi một backend tạm thời gặp sự cố.
- Theo dõi tiến độ và lỗi ở từng kho dữ liệu.

Tuy nhiên, kiểm tra epoch và commit phải dùng cơ chế đồng bộ/transaction phù hợp. **Một kiểm tra duy nhất ở đầu request không đủ** để chặn request đã chạy trước khi bắt đầu dọn dữ liệu.

### Không tự viết SQL xóa schema do Spring AI quản lý theo phỏng đoán

Schema và cách lưu Message thay đổi theo repository/phiên bản. **Không nên trực tiếp DELETE trên một tên bảng/cột dự đoán** nếu ứng dụng không sở hữu và kiểm soát hợp đồng đó. Ưu tiên API ChatMemory.clear, SessionService hoặc API repository được hỗ trợ và kiểm tra kết quả.

Với **bảng chat_thread hoặc transcript do chính ứng dụng quản lý**, có thể thiết kế SQL/xử lý transaction riêng. Việc dọn kho nào phải được xác nhận từ cấu hình thực tế thay vì suy từ tên class.

## 14. Dọn theo batch để không khóa database quá lâu

Một cleanup job xóa hàng trăm nghìn conversation trong một transaction lớn có thể gây lock, tăng WAL, kéo dài replication lag và làm chậm request thường. Nên ưu tiên **batch có giới hạn**, tiến độ bền vững và nhiều lần chạy nhỏ.

Một quy trình có thể gồm:

1. Chọn số lượng thread đến hạn, dựa trên retention_until và index phù hợp.
2. Xác minh thread không thuộc trạng thái bảo lưu dữ liệu.
3. Đánh dấu DELETING và tăng policy_version trong transaction.
4. Commit nhanh trước khi gọi các kho khác.
5. Xóa theo danh sách memoryKey và Document ID đã được ứng dụng quản lý.
6. Cập nhật trạng thái từng bước; retry nếu mất kết nối hoặc timeout.
7. Xác minh và đánh dấu DELETED khi đã hoàn thành phạm vi cam kết.

Với PostgreSQL, **FOR UPDATE SKIP LOCKED** có thể giúp nhiều worker không claim trùng cùng một row đang bị khóa:

~~~sql
-- Truy vấn trên bảng chat_thread do ứng dụng sở hữu.
-- Chạy trong transaction, sau đó đổi trạng thái trước commit.
SELECT tenant_id, thread_id, memory_key, policy_version
FROM chat_thread
WHERE status = 'ACTIVE'
  AND retention_until IS NOT NULL
  AND retention_until < CURRENT_TIMESTAMP
ORDER BY retention_until
LIMIT 100
FOR UPDATE SKIP LOCKED;
~~~

**SELECT rồi commit mà không đổi trạng thái** sẽ khiến worker khác vẫn có thể chọn các row ấy sau khi khóa được thả. Cần claim atomically bằng transaction/row version. Nếu quy trình có bước gọi Vector Store qua network, **đừng giữ transaction DB dài** trong suốt cuộc gọi đó.

### Legal hold và retention exception

Schema ở mục 7 chưa có trường bảo lưu dữ liệu. Nếu cần, có thể mở rộng bằng migration trên **bảng do ứng dụng sở hữu**:

~~~sql
ALTER TABLE chat_thread
ADD COLUMN legal_hold BOOLEAN NOT NULL DEFAULT FALSE;

-- Khi claim cleanup:
-- AND legal_hold = FALSE
~~~

Nếu có yêu cầu xóa của người dùng đồng thời có nghĩa vụ giữ hồ sơ, hệ thống cần áp dụng **chính sách đã được xác minh** và thông báo đúng những phần có thể xóa. Không tự chọn ngoại lệ pháp lý từ một ví dụ kỹ thuật.

### Theo dõi trạng thái job dọn dữ liệu

Một bảng job riêng có thể có:

~~~text
job_id
tenant_id
thread_id
memory_key
policy_version
status = PENDING | IN_PROGRESS | RETRY | COMPLETED
attempt_count
next_attempt_at
last_error_code
created_at
finished_at
~~~

Không ghi nguyên văn Message trong last_error_code. Job cần **idempotent**, vì việc thử xóa một Document đã xóa hoặc memoryKey đã trống không nên gây lỗi nghiệp vụ hay xóa nhầm dữ liệu của thread khác.

## 15. DELETE không nhất thiết làm dung lượng ổ đĩa giảm ngay

Database quan hệ có thể giải phóng row cho việc ghi mới nhưng không lập tức thu nhỏ file dữ liệu. PostgreSQL dùng VACUUM cùng các cơ chế quản lý page, WAL và replication; mức dung lượng trả về filesystem tùy loại thao tác bảo trì.

Với Vector Store, sau khi xóa Document còn có thể cần:

- Xóa hoặc cập nhật những node trong index tìm kiếm gần đúng.
- Đợi backend xử lý garbage collection/compaction.
- Cập nhật replica và kiểm tra consistency của truy vấn.
- Tách thời gian “không thể truy xuất” khỏi thời gian “giải phóng storage vật lý”.
- Quản lý snapshot, backup và thời hạn bản sao.

Vì vậy cần đo đồng thời:

| Chỉ số | Điều nó nói lên |
| --- | --- |
| live_records | Số bản ghi đang có hiệu lực |
| expired_pending | Bao nhiêu bản ghi cần dọn |
| delete_success_rate | Job có xử lý thành công không |
| allocated_storage_bytes | Kho đã cấp phát bao nhiêu byte |
| reclaimable_storage_bytes | Dung lượng có thể tái sử dụng hoặc thu hồi, nếu backend hỗ trợ |
| query_no_longer_returns_deleted | Dữ liệu đã hết khả năng truy xuất theo phạm vi test |
| replica_lag/compaction_lag | Vì sao byte/Document chưa giảm ngay |

**Không nên kết luận cleanup thất bại chỉ vì file size chưa giảm ngay**, nhưng cũng không nên tuyên bố đã xóa hết chỉ vì ChatMemory.get trả rỗng trong khi Vector Store và transcript vẫn còn bản ghi.

## 16. Vector Store có tốc độ tăng trưởng riêng

Bộ nhớ ngữ nghĩa có thể lưu:

- Message cũ được embedding để hồi tưởng theo nghĩa.
- Sở thích/dữ kiện đã được user xác nhận.
- Summary của những quyết định hoặc lượt hội thoại.
- Tài liệu nội bộ chia thành nhiều chunk.

Nếu tất cả Message được embedding mà không deduplicate, **số Document có thể tiếp tục tăng theo mọi lượt**, dù MessageWindowChatMemory đã loại Message cũ khỏi cửa sổ.

### Công thức kích thước vector cơ bản

~~~text
rawVectorBytes =
    documentCount × embeddingDimensions × bytesPerDimension

estimatedVectorStorage =
    rawVectorBytes
    + metadataBytes
    + sourceTextBytes
    + indexOverheadBytes
    + replicaAndSnapshotBytes
~~~

Ví dụ nếu lưu vector float32 1.536 chiều:

~~~text
1 vector:  1.536 × 4 = 6.144 byte
100.000 vector: khoảng 614 MB tọa độ thô
1.000.000 vector: khoảng 6,1 GB tọa độ thô
~~~

Đây chỉ là **kích thước của tọa độ float32** theo đơn vị thập phân, chưa tính metadata, text, index ANN, bản sao và định dạng backend. Một số Vector Store có thể dùng kiểu số/độ chính xác khác, nên dung lượng thật phải đo từ provider đang sử dụng.

### Metric dành cho kho vector

| Metric | Mục đích |
| --- | --- |
| vector_documents_total | Số Document đang có thể truy xuất |
| embeddings_created_daily | Lượng ghi cần tạo embedding |
| index_storage_bytes | Dung lượng index, nếu backend cung cấp |
| avg_chunks_per_source | Phát hiện chunking quá mức |
| duplicate_document_rate | Phát hiện dữ liệu trùng |
| deleted_documents_pending | Theo dõi các thao tác xóa chưa hoàn tất |
| retrieval_latency_p95 | Tác động của index lên tìm kiếm |
| no_hit_rate | Tìm kiếm không có kết quả |
| stale_memory_rate | Ký ức tìm được nhưng đã lỗi thời |
| unauthorized_results_count | Phải bằng 0 theo bộ kiểm thử ACL |

**topK không giới hạn Document lưu trong index.** topK chỉ là giới hạn số kết quả mà một truy vấn tìm kiếm yêu cầu trả.

### Giảm tăng trưởng ký ức ngữ nghĩa

- Chỉ lưu **facts được phép giữ lâu dài**; không index mọi câu do assistant đoán ra.
- Không tạo embedding cho từng delta streaming.
- Gắn sourceId, tenant, scope, owner, updatedAt và version để hỗ trợ lifecycle.
- Dùng khóa định danh fact để thay thế hoặc xóa bản cũ khi user cập nhật.
- Khử trùng lặp Document, chunk overlap và những nội dung giống nhau.
- Lưu ID Document/vector từ khi ghi để có thể xóa **đúng phạm vi**.
- Đo chất lượng retrieval, tránh lưu quá nhiều rồi tăng topK vô hạn.

Một Document có similarity score cao vẫn có thể lỗi thời hoặc không được phép xem. Giữ ít hơn nhưng **có nguồn và phân quyền rõ** thường có giá trị hơn chỉ tăng số embedding.

## 17. Quota: ngăn tăng trưởng trước khi dữ liệu được ghi

Retention dọn dữ liệu đã tồn tại. **Quota** giúp tránh tạo dữ liệu vượt giới hạn ngay từ đầu.

| Quota theo tenant/thread | Giá trị giả định | Kiểm tra tại |
| --- | --- | --- |
| max_active_conversations | 5.000 thread | Tạo thread mới |
| max_new_conversations_per_day | 300 thread/ngày | Tạo thread |
| max_stored_bytes | 10 GB | Ghi/import và capacity ledger |
| max_message_size | 64 KB text | Nhận Message mới |
| max_vector_documents_per_thread | 1.000 Document | Lập chỉ mục |
| max_retrieval_topK | 10 | Xây SearchRequest |
| max_context_tokens | Theo model và tier | Trước ChatModel |
| max_parallel_streams | 2–5 per user | Bắt đầu stream |

Các giá trị là **ví dụ nghiệp vụ**, không phải mặc định của Spring AI.

### Quota cần tính đúng khi nhiều instance cùng ghi

Nếu tenant đang có 4.999/5.000 thread, hai request đồng thời có thể cùng vượt qua SELECT COUNT(*) rồi cùng INSERT. Một kiểm tra không có cơ chế atomic có thể cho kết quả 5.001 thread.

Giải pháp có thể dùng:

- **Quota ledger/counter** được cập nhật trong transaction tạo thread.
- Lock/compare-and-swap hoặc ràng buộc DB phù hợp.
- **Idempotency key** để retry không tự tạo thêm thread.
- Đối soát quota với thống kê thực tế khi có thất bại giữa chừng.

Không dùng biến AtomicLong trong một JVM làm nguồn quota chính của hệ thống nhiều instance.

### Khi chạm quota không được tùy tiện xóa dữ liệu

Có thể từ chối tạo thread mới, đề nghị chủ sở hữu archive thread cũ, giảm lượng ký ức mới được index hoặc điều chỉnh gói dung lượng theo chính sách. **Không được xóa hội thoại của user khác** hoặc nới quyền truy xuất chỉ để hệ thống ở dưới ngưỡng.

Thay đổi **Prompt window** có thể giảm token nhưng không tương đương giảm dung lượng vật lý. Hãy chọn đúng biện pháp cho đúng loại quota.

## 18. Capacity planning: dự báo thời điểm chạm ngưỡng

Giả sử kho lưu có ngân sách **80 GB** và hiện đã dùng **50 GB**; trong 14 ngày gần đây, mức tăng ròng trung bình là **0,75 GB/ngày** sau cleanup.

~~~text
headroom = 80 - 50 = 30 GB

daysToLimit = 30 / 0,75 = 40 ngày

Nếu thêm safety buffer 10 GB:
usableHeadroom = (80 - 10) - 50 = 20 GB
daysToSafetyLimit ≈ 26,7 ngày
~~~

Ví dụ là phép dự báo tuyến tính **giản lược**. Thực tế, mức tăng có thể dao động theo onboarding, chiến dịch, chu kỳ hoạt động, sự kiện bất thường, compaction và đợt batch import.

Nên xem **trung bình trượt 7 ngày**, **30 ngày**, percentiles theo ngày, và tốc độ tăng ròng theo từng kho. Không dùng một ngày cao đột biến làm dự báo dài hạn duy nhất.

### Một bộ cảnh báo hợp lý

| Cảnh báo | Ý nghĩa | Phản ứng gợi ý |
| --- | --- | --- |
| Storage > 70% ngân sách | Cảnh báo sớm | Soát tăng trưởng và backlog |
| Storage > 85% | Nguy cơ cao | Kiểm tra retention, kế hoạch mở rộng |
| Days-to-capacity < 30 | Cần chuẩn bị | Dự báo lại theo cohort và quota |
| Cleanup backlog tăng 3 ngày liên tục | Dọn dữ liệu không theo kịp | Xem lỗi, batch size, throughput |
| Delete failure rate bất thường | Dữ liệu đến hạn có thể còn tồn tại | Điều tra backend và retry |
| Memory read p95 tăng | Hiệu năng truy vấn giảm | Phân tích index, kích thước thread, I/O |
| Vector index bytes tăng mạnh | Chunks/embedding có thể trùng | Kiểm tra duplicate và ingestion |
| Metric snapshot stale | Dashboard không phản ánh thực tế | Khôi phục aggregator trước khi ra quyết định |

**Ngưỡng chỉ mang tính minh họa.** Chọn ngưỡng dựa vào thời gian mở rộng hạ tầng, SLO, quy trình incident và tốc độ tăng thực tế. Không để hệ thống tự động xóa dữ liệu chưa hết hạn chỉ vì vượt 85% dung lượng.

### Phân biệt tăng trưởng gộp và tăng trưởng ròng

~~~text
grossWritesPerDay = mọi dữ liệu được ghi mới
deletionsPerDay = dữ liệu hết hạn được dọn
netGrowthPerDay = tăng thực tế sau ghi, dọn và hiệu ứng backend
~~~

Nếu gross write 1 GB/ngày còn cleanup chỉ xóa 0,3 GB/ngày, dung lượng hợp lệ có thể vẫn tăng. Nếu cleanup “xóa 1 GB payload” nhưng database chưa thu hồi không gian vật lý, **net allocated growth** vẫn có thể khác dự báo trên payload.

Vì thế dashboard tốt nên có **logical data size** và **physical allocated size**, không chỉ một biểu đồ GB chung.

## 19. Theo dõi độ trễ khi lượng dữ liệu tăng

Dung lượng là vấn đề lưu trữ, nhưng tăng trưởng còn ảnh hưởng **độ trễ và chi phí** trong một lượt ChatClient:

~~~text
1. Xác thực tenant/user và phân quyền thread.
2. ChatMemory.get(conversationId) hoặc đọc Session active view.
3. Vector Store similaritySearch nếu có.
4. Ghép Prompt và gọi ChatModel.
5. Ghi Message/SessionEvent mới.
6. Ghi transcript/metric/audit theo chính sách.
~~~

Khi database có nhiều bản ghi, các bước đọc/ghi có thể chậm. Khi history hoặc retrieval dài, bước gọi ChatModel thường tốn thêm token.

~~~mermaid
sequenceDiagram
    autonumber
    participant API as API/ACL
    participant MEM as ChatMemory
    participant V as Vector Store
    participant LLM as ChatModel
    participant DB as Repository

    API->>API: authz_duration
    API->>MEM: Đọc history
    MEM->>DB: Query Message theo key
    DB-->>MEM: Kết quả
    MEM-->>API: memory_read_duration
    API->>V: similaritySearch nếu cần
    V-->>API: retrieval_duration
    API->>LLM: call/stream
    LLM-->>API: model_duration + usage
    API->>DB: Ghi lượt mới
    DB-->>API: memory_write_duration
~~~

Một Timer trên toàn bộ endpoint chỉ cho biết request chậm, **không chỉ ra bước nào chậm**. Đo riêng memory read, retrieval, model và write để xác định nút thắt.

| Dấu hiệu | Khả năng | Hướng điều tra |
| --- | --- | --- |
| memory_read p95 tăng | Index, query plan, connection pool | Kiểm tra I/O và index |
| model latency tăng | Prompt dài hoặc provider chậm | Đo token, độ dài RAG/tool |
| retrieval p95 tăng | Chỉ mục vector lớn/filter phức tạp | Kiểm tra backend và topK |
| write p95 tăng | Transaction, lock hoặc job cleanup | Đo lock wait, WAL, throughput |
| Chỉ một số thread chậm | Outlier trong transcript/history | Đo phân phối p95/p99 |
| Sau deploy tăng độ trễ | Thay schema/window/index | So sánh baseline trước và sau |

**maxMessages nhỏ chỉ giảm một phần ngữ cảnh**, không sửa mọi vấn đề latency. Một Message đơn lẻ chứa JSON rất lớn vẫn có thể tốn token; số conversation lớn có thể làm database chậm dù Prompt của từng thread ngắn.

## 20. Quyền riêng tư trong metric, cleanup và backup

Observability phải giúp vận hành mà không tự biến thành kho dữ liệu dễ rò rỉ:

1. **Không dùng conversationId, userId, email và raw tenantId biến động làm metric label.**
2. Không log nguyên văn Prompt, Message, kết quả tool hoặc Document retrieval chỉ để tính dung lượng.
3. Khi cần số liệu theo tenant, dùng kho tổng hợp có **ACL và audit truy cập**.
4. Dữ liệu cleanup phải đến từ mapping tenant/thread/memoryKey của server, không lấy khóa tự khai trong HTTP body.
5. Không xóa conversation khác tenant chỉ vì cùng thread ID hiển thị.
6. Đặt retention cho metrics, trace, audit và backup theo đúng mục đích.
7. Dùng dữ liệu giả, thống kê aggregate hoặc byte count để kiểm thử, tránh đưa dữ liệu production vào môi trường test.
8. Không đưa toàn bộ dữ liệu Message vào Prompt mô hình để “làm báo cáo dung lượng” nếu chưa xác minh quyền.

Khi người dùng yêu cầu xóa, cần xem xét phạm vi:

~~~text
Thread metadata
  -> ChatMemoryRepository hoặc SessionRepository
  -> Transcript của ứng dụng
  -> Document và embedding trong Vector Store
  -> Cache và dữ liệu tạm
  -> Audit/log/backup theo retention được phép
~~~

**ChatMemory.clear** chỉ tác động tới kho ChatMemory tương ứng, không tự xóa tất cả các nguồn trên. Với Session Memory, việc giới hạn active view cũng không đồng nghĩa đã xóa event log.

Ở thread nhóm, một thành viên có quyền chat không mặc nhiên được quyền xóa toàn bộ bộ nhớ. Bảo mật đường xóa quan trọng không kém đường đọc.

## 21. Tính nhất quán khi nhiều request đồng thời

Cùng conversation ID không khiến các request được xử lý tuần tự:

~~~text
T0: Request A đọc history version 5.
T1: Request B cũng đọc history version 5.
T2: B xử lý nhanh, ghi Message trước.
T3: A hoàn tất sau, ghi Message sau B.
~~~

Nếu dùng retention/clear:

~~~text
T0: A đọc history version 5.
T1: Cleanup đánh dấu DELETING, tăng version 6.
T2: Cleanup xóa Message của key.
T3: A hoàn tất và cố ghi Message vào key cũ.
~~~

Để chặn T3 phải kiểm tra version/epoch và quyền tại **ranh giới commit** với transaction hoặc cơ chế điều phối phù hợp. Kiểm tra quyền ở đầu request là chưa đủ nếu trạng thái bị thay đổi trong lúc streaming/tool đang chạy.

| Thiết kế | Ưu điểm | Điều cần kiểm chứng |
| --- | --- | --- |
| Request song song | Độ trễ tốt | UI chấp nhận thứ tự hoàn tất khác thứ tự gửi? |
| Hàng đợi theo conversation | Mạch hội thoại tuyến tính | Nhiều instance, timeout, queue length |
| Optimistic concurrency/versioning | Phát hiện ghi từ trạng thái cũ | Retry, rollback và atomic commit |

Không nên chỉ dùng **synchronized** trong một service khi chạy nhiều instance, vì lock cục bộ không bảo vệ database chung.

Nếu cần cam kết xóa có hiệu lực ngay, chính sách epoch/ACL phải được thực thi tại **mọi đường ghi**: Memory Advisor, service tự lưu, tool, indexer Vector Store và background cleanup.

## 22. Unit test cho metric bằng dữ liệu xác định

Để không phụ thuộc LLM hay database thật, có thể test **MemoryOperationMetrics** bằng SimpleMeterRegistry:

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class MemoryOperationMetricsTest {

    @Test
    void recordsSuccessWithLowCardinalityTags() {
        try (SimpleMeterRegistry registry =
                     new SimpleMeterRegistry()) {

            var metrics = new MemoryOperationMetrics(registry);

            String value = metrics.record(
                    MemoryOperationMetrics.Operation.READ,
                    "jdbc",
                    () -> "history-ready"
            );

            assertEquals("history-ready", value);

            double count = registry.get(
                    "app.memory.operation.total")
                    .tags(
                            "operation", "read",
                            "backend", "jdbc",
                            "outcome", "success")
                    .counter()
                    .count();

            assertEquals(1.0, count);
        }
    }

    @Test
    void recordsErrorAndPropagatesIt() {
        try (SimpleMeterRegistry registry =
                     new SimpleMeterRegistry()) {

            var metrics = new MemoryOperationMetrics(registry);

            assertThrows(
                    IllegalStateException.class,
                    () -> metrics.record(
                            MemoryOperationMetrics.Operation.WRITE,
                            "jdbc",
                            () -> {
                                throw new IllegalStateException(
                                        "test error");
                            })
            );

            double count = registry.get(
                    "app.memory.operation.total")
                    .tags(
                            "operation", "write",
                            "backend", "jdbc",
                            "outcome", "error")
                    .counter()
                    .count();

            assertEquals(1.0, count);
        }
    }
}
~~~

Test xác nhận metric có các tag hữu hạn và lỗi được ném lên caller. Nó không chứng minh toàn bộ MessageChatMemoryAdvisor hoặc Session Memory đã được instrument, cũng chưa kiểm tra timeout/cancel và các hành vi ngoài phạm vi callback.

### Test snapshot Gauge từ database của ứng dụng

Tạo dữ liệu fixture:

~~~text
Alpha: 3 thread ACTIVE và 1 thread INACTIVE.
Beta: 2 thread ACTIVE và 1 thread DELETING.
Một thread ACTIVE có retention_until trong quá khứ.
~~~

Kiểm tra:

- Số thread ACTIVE đúng **5**.
- Retention backlog đếm đúng thread ACTIVE đã đến hạn.
- Thread DELETING không bị job claim lần nữa như ACTIVE.
- Một lần refresh thành công cập nhật Gauge.
- DB lỗi khi refresh **không được báo 0 như thể mọi thread đã bị xóa**.
- Dashboard có metric về thời điểm snapshot thành công gần nhất.

Test này đánh giá **bảng chat_thread do ứng dụng sở hữu**, không phải phép đếm trực tiếp số Message của JdbcChatMemoryRepository.

## 23. Kiểm thử dọn dữ liệu và quota

Cleanup là một tính năng có thể **phá hủy dữ liệu**, nên cần kiểm thử tính đúng phạm vi, idempotency, quyền truy cập và request đồng thời.

| Kịch bản | Kết quả cần chứng minh |
| --- | --- |
| Thread còn thời hạn lưu | Không được dọn |
| Thread hết hạn, không bị hold | Được claim DELETING theo chính sách |
| Thread có legal hold | Không được claim |
| Hai cleanup worker cùng chạy | Không cùng claim một thread ở một thời điểm |
| Xóa Vector Store thất bại | Job RETRY, không báo DELETED thành công |
| Retry xóa memoryKey đã trống | Không chạm dữ liệu thread khác |
| Dọn Alpha | Không ảnh hưởng memoryKey của Beta |
| Clear khi stream còn chạy | Không được ghi lại dữ liệu trái mong đợi |
| Hai request tạo thread sát quota | Không vượt giới hạn do race |
| Client retry request tạo thread | Không tạo hai thread nếu cùng idempotency key |
| Bật TTL trên Redis/Mongo | Hành vi đúng theo backend/phiên bản |
| Session active view ngắn | Không hiểu nhầm event log đã bị xóa |
| Xóa Document vector | Không còn truy xuất trong phạm vi filter hợp lệ |
| Backup và snapshot | Tuân thủ thời hạn giữ và phạm vi xóa được công bố |
| Lỗi Metric Registry | Không làm thay đổi dữ liệu nghiệp vụ |

### Kiểm thử tải theo quy mô

Một kế hoạch thử nghiệm:

1. **100 conversation:** đo baseline latency và dung lượng.
2. **10.000 conversation:** quan sát index, tạo thread và tốc độ ghi Message.
3. **100.000 conversation:** đo p95 read/write và storage growth.
4. **Nhiều thread quá hạn:** chạy cleanup theo batch, đo lock wait, backlog và throughput.
5. **Nhiều instance:** thử hai request cùng conversation, thử clear trong lúc đang gọi model.
6. **Có Vector Store:** tạo thêm Document, quan sát index bytes và retrieval latency.
7. **Có streaming:** đo active streams và ghi sau complete/error/cancel.

Đây là **mốc của bài thực hành**, không phải benchmark hay cam kết hiệu năng. Kết quả phụ thuộc database, máy chủ, model, số Message, loại workload và các backend đã chọn.

## 24. Bảng xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Số conversation tăng dù ít người dùng | Mỗi request tạo thread mới hoặc chưa có retention | Kiểm tra mapping thread/memoryKey |
| maxMessages = 20 nhưng DB vẫn tăng | Nhiều conversation, transcript/session/vector lưu riêng | Đo số key và từng kho |
| Session Prompt ngắn nhưng DB lớn | Compaction chỉ đổi active view | Kiểm tra log và retention |
| DELETE xong nhưng file DB không giảm | Chưa reclaim vật lý | Đo live rows, VACUUM/index maintenance |
| Vector Store phình to | Index mọi Message/chunk trùng | Deduplicate, version và chính sách ghi |
| memory_read p95 tăng | Index, query plan, connection pool | Đo DB I/O và slow query |
| Model tốn nhiều token dù lịch sử ít Message | Message dài hoặc tool/RAG output lớn | Đo Prompt cuối |
| Cleanup backlog tăng | Job lỗi, batch nhỏ hoặc ghi mới nhanh | Đo queue, failure rate và tốc độ dọn |
| TTL hết hạn bất ngờ | TTL dựa trên create/write thay vì last-read | Kiểm chứng semantics |
| Dữ liệu quay lại sau clear | Stream cũ commit muộn | Version/epoch và điều phối |
| Metrics quá tải | Tag conversationId/userId có cardinality cao | Loại tag, dùng aggregate |
| Quota vượt | Kiểm tra và tạo không atomic | Counter transaction/lock/idempotency |
| Lịch sử mất sau restart | Repository in-memory hoặc mapping không bền | Dùng kho bền vững |
| ChatMemory rỗng nhưng model còn “nhớ” | Vector Store hoặc transcript khác còn dữ liệu | Kiểm tra đường retrieval và deletion |
| Tenant thấy số liệu tenant khác | Dashboard/cache tổng hợp thiếu ACL | Phân quyền data/report |
| Dự báo storage sai | Snapshot stale, chỉ đo payload hoặc tăng trưởng có mùa vụ | Đo freshness và physical bytes |

## 25. Bài thực hành tích hợp

Xây một chatbot Spring AI có **ChatClient**, **ChatMemory/ChatMemoryRepository**, bảng **chat_thread do ứng dụng quản lý**, và tùy chọn **Vector Store** lưu ký ức dài hạn.

### Giai đoạn A — Đo tăng trưởng

1. Cấu hình MessageWindowChatMemory với maxMessages = 20.
2. Tạo 20 thread giả, mỗi thread có nhiều lượt hỏi đáp.
3. Đếm số conversation và số Message đang được quản lý.
4. Tạo thêm 1.000 thread chỉ có ít Message, quan sát vì sao số key/dung lượng vẫn tăng.
5. Nếu có transcript đầy đủ, đối chiếu số Message transcript và ChatMemory.

### Giai đoạn B — Micrometer và snapshot

1. Thêm MemoryOperationMetrics để đo thao tác read/write/clear.
2. Tạo bảng chat_thread cùng created_at, last_activity_at, retention_until.
3. Viết truy vấn tổng hợp, tạo Gauge snapshot với tần suất hợp lý.
4. Đảm bảo metric không dùng conversationId hoặc email làm tag.
5. Bật observability có sẵn của Spring AI cho ChatClient/ChatModel/VectorStore và so sánh độ trễ các tầng.

### Giai đoạn C — Dung lượng và retention

1. Đo avgSerializedMessageBytes từ dữ liệu giả bằng byte UTF-8.
2. Ước lượng kích thước nếu lưu 30 ngày và 180 ngày.
3. Thêm trạng thái DELETING/DELETED và job cleanup theo batch.
4. Khi cần xóa ChatMemory, dùng API được hỗ trợ; không trực tiếp xóa schema framework theo suy đoán.
5. Nếu dùng Vector Store, kiểm tra Document ID, metadata và thao tác xóa tương ứng.
6. Đo retention backlog, delete latency và allocated bytes sau cleanup.

### Giai đoạn D — Quyền riêng tư và tính nhất quán

1. Tạo tenant Alpha/Beta có thread ID giống nhau nhưng memoryKey tách biệt.
2. Chạy cleanup chỉ trên Alpha, xác minh dữ liệu Beta không thay đổi.
3. Cho hai worker claim batch song song, xác nhận không xử lý trùng.
4. Mô phỏng stream cũ hoàn tất khi cleanup đang chạy, kiểm tra epoch/version trước commit.
5. Thử quota 5 thread với hai request tạo đồng thời, xác nhận không vượt 5.
6. Test quyền CLEAR riêng với quyền WRITE trên một thread nhóm.

### Giai đoạn E — Dự báo và tối ưu

1. Tạo báo cáo dung lượng live so với allocated theo từng kho.
2. Tính days-to-capacity từ tốc độ tăng ròng và safety buffer.
3. Tăng quy mô thread, đo p95 memory read/write.
4. Thử giảm RAG topK và loại Document trùng; đo lại độ trễ và token.
5. Tính thêm storage của snapshot, replica, backup và chỉ mục.
6. Viết runbook cho tình huống cleanup backlog tăng hoặc dung lượng gần chạm ngưỡng.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Phân biệt window/retention/quota | Có test riêng cho từng chính sách |
| Đo conversation, Message và bytes | SQL và dashboard có định nghĩa |
| Metric an toàn | Không có ID cá nhân/high-cardinality tag |
| Có dự báo headroom | Báo cáo chứa net growth và safety margin |
| Cleanup đúng tenant | Negative test chéo tổ chức |
| Không phục hồi memory sau clear | Test in-flight request/epoch |
| Xóa idempotent | Retry không phá dữ liệu |
| Vector Store có lifecycle | ID nguồn, version và test xóa |
| Quota atomic | Test concurrency + idempotency |
| Job không làm nghẽn DB | Đo batch size, lock wait và latency |

## 26. Câu hỏi tự đánh giá

1. Vì sao maxMessages = 20 không đồng nghĩa hệ thống chỉ lưu 20 Message?
2. Sự khác nhau giữa active view, retention và quota là gì?
3. Session Memory compaction có xóa event log hay không?
4. Số conversation tăng ảnh hưởng storage thế nào dù mỗi thread ngắn?
5. Cần đo payload, table/index và backup bytes khác nhau như thế nào?
6. Vì sao không đặt COUNT(*) vào một Gauge bị gọi ở mỗi scrape?
7. Tại sao không dùng raw conversationId và userId làm metric labels?
8. Khi Gauge refresh lỗi, vì sao không nên gán số conversation bằng 0?
9. DELETE có chắc làm file DB nhỏ lại ngay không?
10. topK có hạn chế số Document được lưu trong Vector Store không?
11. Tính kích thước vector cần cộng những thành phần nào?
12. Vì sao cleanup cần trạng thái DELETING và policy_version?
13. FOR UPDATE SKIP LOCKED giải quyết điều gì, và vì sao SELECT xong không đổi trạng thái là chưa đủ?
14. Hai request tạo thread khi quota gần đầy có thể gây race gì?
15. ChatMemory.clear có tự xóa transcript và embedding không?
16. Cần làm gì khi một thread thuộc diện legal hold?
17. Vì sao chỉ nhìn prompt_tokens không biết toàn bộ chi phí lưu trữ?
18. Retention backlog là gì và vì sao cần cảnh báo?
19. Nếu model chậm nhưng memory_read p95 ổn, nên điều tra gì?
20. Những test nào chứng minh cleanup không xóa nhầm dữ liệu của tenant khác?

## Tài liệu tham khảo

- Spring AI — Chat Memory: https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI — Observability: https://docs.spring.io/spring-ai/reference/observability/
- Spring AI — ChatClient API: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI — Vector Stores: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Micrometer — Concepts: https://docs.micrometer.io/micrometer/reference/concepts.html
- PostgreSQL — Monitoring Database Activity: https://www.postgresql.org/docs/current/monitoring.html

Những bảng, cột và quy trình SQL cleanup/quota trong bài là **thiết kế minh họa do ứng dụng tự sở hữu**, không phải schema mặc định của Spring AI. Cần kiểm tra hợp đồng API theo phiên bản dự án, xác minh quy tắc retention và test trên backend thật bằng dữ liệu giả trước khi dùng trong production.

## Tổng kết

**Kiểm soát tăng trưởng bộ nhớ hội thoại là quản lý toàn bộ vòng đời dữ liệu, không chỉ giảm maxMessages.** Hãy theo dõi số thread, số Message, tốc độ ghi, dung lượng thực tế của ChatMemoryRepository, transcript, Session log, Vector Store và backup; dự báo headroom theo tăng trưởng ròng và đặt quota cho những nguồn tăng nhanh. Sử dụng metric cardinality thấp, truy vấn tổng hợp được tối ưu và cảnh báo backlog. Định nghĩa retention/TTL riêng với active view, dọn theo batch có trạng thái DELETING, xử lý legal hold và request đang chạy, rồi xác minh kết quả trên từng kho. Khi kết hợp **phân quyền tenant/thread, tính nhất quán và chi phí token/lưu trữ**, chatbot Spring AI có thể mở rộng số lượng cuộc hội thoại có kiểm soát mà không làm mất dữ kiện cần thiết hoặc giữ dữ liệu vượt phạm vi được phép.
