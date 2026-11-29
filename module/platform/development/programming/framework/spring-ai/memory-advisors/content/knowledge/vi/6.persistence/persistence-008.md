# Chọn kho lưu trữ theo độ bền, quy mô và loại thông điệp trong Spring AI

## 1. Chọn kho lưu trữ là quyết định về hành vi của trợ lý

Hãy hình dung một ứng dụng tư vấn học tập dùng Spring AI. Khi người học hỏi:

> “Hôm qua tôi đã chọn cách lưu hội thoại nào? Hãy tiếp tục hướng dẫn.”

Để trả lời đúng, hệ thống cần tìm được lịch sử của **đúng hội thoại**, sau đó chọn những thông điệp phù hợp và bổ sung chúng vào prompt trước khi gọi mô hình. Nếu kho lưu trữ không tồn tại qua lần khởi động lại, không được chia sẻ giữa các instance hoặc không lưu nguyên vẹn loại thông điệp cần thiết, trải nghiệm “trợ lý có trí nhớ” sẽ không ổn định.

Bài thuộc chương **Kho lưu trữ** của module **SPRING_AI_MEMORY_ADVISORS**. Phạm vi module là quản lý ngữ cảnh hội thoại trong Spring AI bằng `ChatMemory`, `ChatMemoryRepository` và các Advisor gắn với `ChatClient`; thực hành lưu/truy xuất message, giới hạn cửa sổ ngữ cảnh, kết hợp truy hồi ngữ nghĩa từ Vector Store, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

Đề bài ở đây không chỉ là “chọn database nhanh nhất”, mà là **chọn mô hình lưu trữ phù hợp với cam kết mà ứng dụng đưa ra về bộ nhớ hội thoại**. Ba trục quyết định là:

1. **Độ bền (durability):** bộ nhớ cần tồn tại qua restart, mất máy, failover hay trong bao lâu?
2. **Quy mô và vận hành (scale):** bao nhiêu người dùng, bao nhiêu hội thoại đồng thời, bao nhiêu instance, bao nhiêu lượt đọc/ghi?
3. **Loại thông điệp (message fidelity):** chỉ lưu văn bản user/assistant hay còn phải tái hiện system, tool, metadata, media và các sự kiện nghiệp vụ?

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt trách nhiệm của `ChatMemory`, `ChatMemoryRepository`, `ChatClient` và Memory Advisor.
- Giải thích vì sao chọn repository bền vững **không đồng nghĩa** lưu được toàn bộ hội thoại mãi mãi.
- So sánh in-memory, quan hệ như JDBC, kho document/key–value và kho lưu trữ transcript riêng theo mục tiêu sử dụng.
- Đánh giá độ trung thực của thông điệp khi ghi rồi đọc lại, đặc biệt với tool và dữ liệu đa phương thức.
- Thiết lập `ChatClient` dùng một `ChatMemoryRepository` và định danh hội thoại theo từng request.
- Thiết kế kiểm thử restart, multi-instance, lỗi ghi, xử lý đồng thời, phân quyền và xóa dữ liệu.

## 2. Xác định chính xác “kho lưu trữ” trong Spring AI

Trong hệ thống chat có bộ nhớ, các thành phần có vai trò khác nhau:

| Thành phần | Vai trò | Không nên nhầm với |
| --- | --- | --- |
| `ChatClient` | Xây yêu cầu và chạy chuỗi Advisor/model | Bản thân cơ sở dữ liệu lưu lịch sử |
| Memory Advisor (ví dụ `MessageChatMemoryAdvisor`) | Lấy lịch sử qua `ChatMemory`, bổ sung ngữ cảnh và cập nhật thông điệp cho lượt sau | Kho lưu trữ vật lý |
| `ChatMemory` | Giao diện quản lý message theo `conversationId`, áp dụng chính sách như cửa sổ message | Transcript audit vô hạn |
| `ChatMemoryRepository` | Giao diện đọc/ghi trạng thái thông điệp vào tầng lưu trữ | Vector Store tìm kiếm ngữ nghĩa |
| `MessageWindowChatMemory` | Implementation chỉ duy trì một cửa sổ thông điệp | Cơ chế chỉ cắt bớt token ngay trước khi gửi model |
| Vector Store | Lưu vector/metadata, truy hồi nội dung liên quan về ý nghĩa | Lịch sử có thứ tự và đầy đủ theo hội thoại |
| Transcript archive (do ứng dụng thiết kế) | Lưu bản ghi các lượt tương tác khi cần tra soát/tuân thủ | Tự động có sẵn chỉ vì sử dụng `ChatMemoryRepository` |

Một kiến trúc cơ bản:

```mermaid
flowchart TD
    U[Người dùng] --> API[API xác thực và xác minh conversationId]
    API --> C[ChatClient]
    C --> A[MessageChatMemoryAdvisor]
    A --> M[ChatMemory: chính sách cửa sổ]
    M <--> R[(ChatMemoryRepository)]
    A --> L[ChatModel]
    L --> A
    A --> C
    C --> API
    API --> U
```

`ChatMemoryRepository` quyết định **dữ liệu còn sẵn sau khi ứng dụng hoặc instance thay đổi hay không**, nhưng `ChatMemory` cũng quyết định **dữ liệu nào còn được giữ**. Hai quyết định này cần được xem xét đồng thời.

## 3. Trục thứ nhất: độ bền dữ liệu cần đến mức nào?

### 3.1. Ba câu hỏi về độ bền

Trước khi chọn công nghệ, hãy trả lời:

- **Mất tiến trình Java:** có chấp nhận mất lịch sử khi ứng dụng restart hay deploy lại không?
- **Mất một instance/nút:** request sau khi load balancer chuyển qua instance khác có cần thấy được lịch sử cũ không?
- **Lỗi hạ tầng hoặc thao tác người quản trị:** có cần backup, phục hồi theo mốc thời gian, sao chép vùng và lịch sử phục hồi sau sự cố không?

Đó là những cấp độ yêu cầu khác nhau. Một cơ sở dữ liệu trên ổ đĩa có thể tồn tại qua restart ứng dụng nhưng **không tự bảo đảm** khả năng phục hồi sau lỗi đĩa, mất region hoặc xóa nhầm.

### 3.2. Phân biệt ba loại độ bền

| Mức yêu cầu | Hình dung | Gợi ý thiết kế |
| --- | --- | --- |
| Chỉ cần trong một phiên chạy | Chatbot demo, bài lab, bản thử cục bộ | Repository in-memory |
| Qua restart và deploy | Người dùng quay lại tiếp tục hôm sau | Repository lưu bền vững (ví dụ database quan hệ) |
| Khả dụng khi nhiều instance và có sự cố | Dịch vụ nhiều replica, yêu cầu RTO/RPO rõ | Repository dùng chung, cơ sở dữ liệu có HA/backup/restore, kiểm thử failover |
| Cần tra cứu lịch sử có kiểm toán | Chăm sóc khách hàng, xử lý tranh chấp | Kho transcript/audit riêng; chính sách append, phân quyền, lưu/xóa theo thời hạn |

**Độ bền của repository không kéo dài vô hạn cửa sổ ChatMemory.** Ví dụ bạn dùng `MessageWindowChatMemory.maxMessages(12)` với JDBC: kho JDBC có thể vẫn tồn tại sau restart, nhưng các thông điệp ngoài cửa sổ có thể bị chính sách memory loại khỏi trạng thái lưu. Nếu cần toàn bộ transcript, phải có thiết kế lưu đầy đủ riêng.

### 3.3. Chú ý đến độ bền trong cả quy trình

Một lượt chat có nhiều bước: đọc lịch sử → gọi mô hình → ghi lượt mới → trả kết quả. Ngay cả khi repository bền vững, hệ thống vẫn có thể gặp lỗi **sau khi model trả lời nhưng trước khi message được ghi**, hoặc phản hồi đã gửi cho client nhưng commit chưa thành công.

Vì thế độ bền thực tế của ứng dụng còn phụ thuộc vào **điểm commit**, xử lý lỗi, retry và cơ chế idempotency. `ChatMemoryRepository` không tự biến lời gọi mô hình từ xa và transaction database thành một transaction nguyên tử.

## 4. Trục thứ hai: quy mô đọc/ghi và vận hành

Các thông số nên ước lượng trước khi lựa chọn:

| Thông số | Câu hỏi đo lường | Tác động đến thiết kế |
| --- | --- | --- |
| Concurrent conversations | Có bao nhiêu hội thoại hoạt động cùng lúc? | Phân vùng truy cập theo ID, connection pool, cache |
| Requests/second | Có bao nhiêu lượt chat đi qua Advisor mỗi giây? | Throughput đọc/ghi, chi phí I/O và giới hạn database |
| Messages per conversation | Một hội thoại dài đến mức nào? | Kích thước bản ghi, giới hạn cửa sổ, phân trang |
| Kích thước message | Văn bản ngắn, JSON dài hay media lớn? | Serialization, blob/object storage, giới hạn hàng/bản ghi |
| Số instance | Một JVM hay nhiều replica? | Cần shared repository, tránh mỗi instance có bộ nhớ riêng |
| Độ trễ chấp nhận | Có thể mất bao lâu để nạp lịch sử? | Index theo `conversationId`, paging, read optimization |
| TTL/retention | Dữ liệu phải giữ/xóa trong bao lâu? | Expiration, cleanup job, backup và xóa bản sao |
| Vùng địa lý | Người dùng cần độ trễ thấp ở các khu vực nào? | Placement, replication, residency và tính nhất quán |

Ví dụ: ứng dụng chạy 4 replica nhưng mỗi replica có `InMemoryChatMemoryRepository` riêng. Request đầu đi vào replica A, request tiếp vào B. Dù cùng `conversationId`, B không có dữ liệu mà A đã giữ. Sticky session chỉ giảm khả năng phát sinh trong một số trường hợp; khi restart, reschedule hoặc scale, trạng thái vẫn không được chia sẻ đúng nghĩa.

Với nhiều replica, thông thường cần **repository dùng chung có tính bền vững phù hợp**, hoặc một kiến trúc stateful được quản trị rõ ràng với cơ chế đồng bộ/định tuyến. Nên đo riêng latency đọc lịch sử, latency model, latency ghi lịch sử để biết phần nào là nút thắt.

## 5. Trục thứ ba: “lưu được thông điệp” phải có nghĩa gì?

Không phải mọi `Message` đều là chuỗi văn bản đơn giản. Mẫu trao đổi cơ bản có:

```text
SystemMessage:    Chỉ dẫn của ứng dụng
UserMessage:      Câu hỏi của người dùng
AssistantMessage: Phản hồi của mô hình
```

Trong ứng dụng nâng cao có thể còn:

- `ToolResponseMessage` và các cấu trúc tool call liên quan đến `AssistantMessage`.
- Metadata của message, timestamp hoặc thông tin do hệ thống bổ sung.
- User input có ảnh, tệp hoặc các phần media khác khi model/API hỗ trợ.
- Nội dung phản hồi có cấu trúc, nhiều phần hoặc tool execution trung gian.
- System instructions được thiết lập mặc định qua `ChatClient`, có thể **không nằm trong repository bộ nhớ**.

### 5.1. Độ trung thực khi round-trip

**Message fidelity** là khả năng một thông điệp khi **ghi → đọc lại** vẫn giữ đủ những trường quan trọng cho nghiệp vụ:

| Thuộc tính | Vì sao quan trọng? | Cần kiểm tra |
| --- | --- | --- |
| Role/type | Không được đổi `AssistantMessage` thành `UserMessage` | Đúng lớp/role khi deserialization |
| Content | Văn bản và định dạng vẫn đúng | Không mất ký tự, xuống dòng, Unicode |
| Thứ tự | Câu trả lời phải đi sau câu hỏi tương ứng | Sequence/order ổn định |
| Metadata | Nguồn, dấu thời gian, correlation ID nếu cần | Field mapping, không bị rơi mất |
| Tool calls/results | Có thể cần tái hiện chuỗi thao tác phức tạp | Repository/Advisor có ghi đủ hay không |
| Media references | Cần đọc lại ảnh hoặc tệp | URL/object key còn hiệu lực, quyền truy cập đúng |
| Policy-sensitive data | Secret/PII không bị lưu ngoài ý muốn | Redaction trước khi ghi, retention đúng |

Không nên suy diễn “repository lưu được `Message`” thành “nó lưu mọi dạng nội dung không mất mát”. **Phải thử với các loại message thật đang dùng** và phiên bản Spring AI/provider tương ứng.

### 5.2. Tool messages không mặc nhiên được lưu đầy đủ

Trong luồng gọi tool, model có thể sinh tool call, ứng dụng chạy tool và đưa kết quả quay lại model trước khi có câu trả lời cuối. Một số Memory Advisor chỉ đảm nhiệm các message hội thoại ở ranh giới request/response, không tự lưu mọi thông điệp tool trung gian.

Nếu ứng dụng cần tái hiện từng tool call, kết quả, thời gian chạy hoặc bằng chứng quyết định, hãy thiết kế **tool execution/audit log riêng** và xác định cách liên kết với `conversationId`, `requestId`. Đừng dùng một ô `content` văn bản làm kho duy nhất cho cả output giàu cấu trúc.

### 5.3. Nội dung đa phương thức cần chiến lược riêng

Giả sử người dùng gửi ảnh hóa đơn kèm câu hỏi. Có ít nhất ba lớp dữ liệu:

1. `UserMessage` chứa văn bản yêu cầu và có thể có phần tham chiếu/đối tượng media.
2. Blob ảnh ở object storage, file store hoặc nguồn đã được cấp quyền.
3. Thông tin nhận dạng, phân loại hay tóm tắt ảnh có thể được lưu thành dữ liệu dẫn xuất.

Repository dạng dòng message không nhất thiết phù hợp cho file hàng chục MB. Một thiết kế thường dùng là **lưu file ở object storage có ACL và thời hạn**, giữ tham chiếu an toàn trong message, và thử readback toàn bộ vòng đời. URL có thời hạn phải được xử lý đúng; lưu URL đã hết hạn không bảo đảm có thể xem lại ảnh.

### 5.4. Nhầm message type với lịch sử vận hành

Không nên cố lưu mọi sự kiện nội bộ của ứng dụng vào `UserMessage` hoặc `AssistantMessage` rồi cho model đọc lại. Event log (tool call, trạng thái đơn hàng, retry, lỗi) là dữ liệu vận hành, còn conversation memory là thông điệp phục vụ ngữ cảnh. Có thể liên kết hai nguồn bằng ID, nhưng nên có schema và quyền truy cập riêng.

## 6. Bảng lựa chọn các nhóm kho lưu trữ

Các nhóm dưới đây là **lựa chọn kiến trúc**. Tên class, starter và mức hỗ trợ chính thức thay đổi theo phiên bản Spring AI; chỉ các API cụ thể có trong dependency bạn cài mới được coi là có sẵn. Với nhóm ngoài phạm vi hỗ trợ của phiên bản, có thể cần adapter `ChatMemoryRepository` do ứng dụng xây dựng.

| Phương án | Độ bền | Quy mô phù hợp | Ưu điểm | Hạn chế/cần xác minh |
| --- | --- | --- | --- | --- |
| In-memory trong JVM | Mất khi tiến trình kết thúc | Demo, unit test, một tiến trình | Đơn giản, nhanh, ít cấu hình | Không chia sẻ giữa replica; không có persistence |
| JDBC/RDBMS dùng chung | Lưu bền vững theo cấu hình DB | Ứng dụng doanh nghiệp nhỏ đến lớn tùy vận hành | Transaction, backup, SQL, kiểm soát quyền quen thuộc | Connection pool, schema/index, migration, contention |
| Document database | Bền vững theo cấu hình cluster | Message metadata đa dạng, schema thay đổi | Tài liệu linh hoạt, mở rộng theo thiết kế | Atomicity/order, kích thước document, indexing, adapter |
| Key–value/distributed cache | Tùy cấu hình AOF/snapshot/replication | Context ngắn hạn, đọc nhanh, TTL | Latency thấp, expiry thuận tiện | Không mặc nhiên bền vững; eviction/TTL có thể mất dữ liệu |
| Wide-column/partitioned store | Tùy replication/consistency | Nhiều cuộc trò chuyện và throughput cao | Khả năng scale-out, partition theo hội thoại | Phức tạp vận hành, consistency, ordering |
| Object storage + chỉ mục | Dữ liệu bền theo cấu hình lưu trữ | Lưu transcript/attachment dài hạn | Chi phí trên byte thường tốt, quản lý lifecycle | Không phù hợp trực tiếp cho thao tác đọc/ghi message nhỏ tức thời |
| Vector Store | Bền theo nhà cung cấp/cấu hình | Truy hồi kiến thức ngữ nghĩa dài hạn | Tìm theo độ liên quan, lọc metadata | Không phải transcript có thứ tự; không tự thay `ChatMemoryRepository` |

**Một điểm quan trọng:** in-memory không có nghĩa “không tốn chi phí” khi chạy production. Memory JVM tiêu thụ RAM, ảnh hưởng GC và mất dữ liệu khi restart. Cũng vậy, Redis hay cache có thể có lưu bền và backup, nhưng **không được mặc định** là đảm bảo durability chỉ vì đặt ở máy khác.

### 6.1. Khi nào chọn JDBC?

JDBC là điểm xuất phát hợp lý khi:

- Ứng dụng đã vận hành một cơ sở dữ liệu quan hệ dùng chung.
- Lịch sử phải còn sau deploy/restart.
- Cần transaction, backup và công cụ giám sát quen thuộc.
- Truy cập chủ yếu theo `conversationId` và danh sách message có thứ tự.
- Khối lượng dữ liệu nằm trong giới hạn đã đo và có thể tối ưu bằng index/pool.

Không chọn JDBC chỉ vì “an toàn hơn”: nếu message chứa ảnh lớn hoặc cần tìm kiếm ngữ nghĩa, thường vẫn cần object storage hoặc Vector Store bên cạnh. Đồng thời, `MessageWindowChatMemory` vẫn có thể loại message cũ khỏi repository JDBC theo chính sách cửa sổ.

### 6.2. Khi nào cân nhắc cache phân tán?

Khi ứng dụng cần lịch sử trong phiên ngắn hạn, TTL rõ ràng và latency rất thấp, kho key–value/cache phân tán có thể phù hợp. Nhưng nếu yêu cầu “không mất lịch sử khi máy lưu cache hỏng”, phải đánh giá persistence mode, replica acknowledgement, eviction, backup, khôi phục và mức đảm bảo thực tế.

Không nên mặc định **cache == archive**. TTL hoặc eviction có thể xóa nội dung trước thời điểm nghiệp vụ mong đợi nếu cấu hình không khớp cam kết với người dùng.

### 6.3. Khi nào cần transcript archive tách khỏi ChatMemory?

Nếu sản phẩm cần xuất toàn bộ transcript, tra soát sự cố, kiểm toán hoặc khôi phục thông tin cũ sau khi cửa sổ memory đã cắt, hãy lưu bản ghi dài hạn ở một tầng riêng. Tầng này có thể dùng RDBMS, object storage, event log hoặc giải pháp kết hợp. Truy vấn lịch sử đầy đủ thường cần phân trang và phân quyền riêng, không cần gửi tất cả vào prompt.

## 7. Sự khác nhau giữa độ bền và chính sách cửa sổ

Một sai lầm phổ biến là cấu hình repository bền vững và kỳ vọng “mô hình nhớ tất cả từ trước tới nay”.

Giả sử có 10 lượt trao đổi (20 `Message`). `MessageWindowChatMemory.maxMessages(6)` duy trì một cửa sổ nhỏ:

```mermaid
flowchart LR
    A[20 thông điệp đã xuất hiện] --> B[MessageWindowChatMemory]
    B --> C[Repository lưu trạng thái bộ nhớ theo chính sách]
    C --> D[Chỉ những message còn trong cửa sổ có thể đọc từ ChatMemory]
    D --> E[Memory Advisor]
    E --> F[Prompt gửi model]
    A --> G[Transcript archive tùy chọn]
    G --> H[Đủ lịch sử theo retention riêng]
```

**Độ bền** trả lời “những dữ liệu *đang được kho lưu* có còn sau restart không?”. **Cửa sổ** trả lời “bộ nhớ *quyết định giữ bao nhiêu message*?”. Hai câu hỏi độc lập.

| Tình huống | Qua restart | Lấy lại message rất cũ |
| --- | --- | --- |
| In-memory + cửa sổ | Không | Không, nếu đã rơi khỏi cửa sổ |
| JDBC + cửa sổ | Có, với phần vẫn được lưu | Không mặc định, nếu đã bị memory loại |
| JDBC + transcript đầy đủ + context selector | Có nếu hệ thống được cấu hình bền vững | Có, nếu bản ghi chưa hết hạn và có quyền |
| Archive đầy đủ + vector index | Phụ thuộc cấu hình mỗi kho | Có thể truy vấn nguyên văn từ archive; semantic retrieval trả dữ liệu liên quan, không đầy đủ |

Nếu cần rút gọn prompt mà **không muốn xóa transcript**, không dùng cửa sổ của `ChatMemory` như bằng chứng rằng hệ thống vẫn giữ toàn bộ lịch sử. Hãy tách chính sách **ghi đầy đủ** khỏi chính sách **chọn thông điệp để gửi mô hình**.

## 8. Ví dụ Spring AI: tách cấu hình memory và repository

Ví dụ sau dùng cách cấu hình `ChatClient` + `MessageChatMemoryAdvisor` quen thuộc trong Spring AI 1.x. Phần repository được cấp qua Spring DI để có thể thay implementation mà không thay cách gọi của service.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    // Cần cấu hình một ChatMemoryRepository Bean tương ứng môi trường.
    // Ví dụ: in-memory cho lab, JDBC cho môi trường cần tồn tại bền vững.
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("""
                        Bạn là trợ lý học Spring AI.
                        Chỉ dựa vào dữ liệu được cung cấp khi trả lời về
                        trạng thái riêng của người dùng.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
```

Lớp cấu hình trên yêu cầu **một bean `ChatMemoryRepository` phù hợp đã tồn tại**. Với bài lab một tiến trình, có thể cung cấp bean in-memory:

```java
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LocalMemoryRepositoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }
}
```

Khi thay bằng JDBC hoặc provider khác, dùng đúng dependency/auto-configuration/API builder của **phiên bản Spring AI bạn đang cài** để cung cấp bean `ChatMemoryRepository`. Không kích hoạt đồng thời bean in-memory và bean JDBC có cùng vai trò mà không giải quyết ambiguity trong DI; cũng không giả định đổi dependency là đủ để cơ sở dữ liệu tự tạo schema, index hoặc policy phù hợp.

### 8.1. Đọc và ghi theo đúng conversationId

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class CourseAssistant {

    private final ChatClient client;

    CourseAssistant(ChatClient client) {
        this.client = client;
    }

    // Tầng API phải xác thực và kiểm tra quyền truy cập hội thoại.
    String reply(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId is required");
        }

        return client.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID, conversationId
                ))
                .call()
                .content();
    }
}
```

`ChatMemory.CONVERSATION_ID` là **tên khóa tham số** mà Memory Advisor dùng để xác định cuộc hội thoại; giá trị là ID thực tế của từng request. Đây không phải là ID người dùng hay request ID, cũng không phải bằng chứng người gọi có quyền xem lịch sử.

### 8.2. Thay repository mà không đổi service

Mẫu kiến trúc có thể hình dung:

```text
CourseAssistant.reply(id, question)
             |
         ChatClient
             |
    MessageChatMemoryAdvisor
             |
     MessageWindowChatMemory
             |
      ChatMemoryRepository
             |
       +-----+----------+
       |                |
     InMemory      JDBC / adapter khác
      (lab)          (production)
```

Cùng service có thể hoạt động với nhiều repository, nhưng **các cam kết nghiệp vụ thay đổi theo loại kho**. Vì vậy cần một bộ kiểm thử chung cho từng implementation: lưu/đọc cùng ID, tách ID, round-trip loại message, restart, failover và xóa dữ liệu.

## 9. Ví dụ không nên làm: coi lời gọi thành công là transcript đã lưu bền vững

```java
String answer = client.prompt()
        .user(question)
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId
        ))
        .call()
        .content();

return answer;
```

Từ đoạn mã này **không thể khẳng định**:

- Repository đang dùng là in-memory hay bền vững.
- Mọi message cũ đều được giữ lại hay đã bị chính sách cửa sổ loại.
- Tool call trung gian, ảnh hoặc metadata đặc thù được ghi đầy đủ.
- Bản ghi đã commit thành công trước khi kết quả đến client trong mọi tình huống lỗi.
- Request retry sẽ không tạo message trùng.
- Các instance khác nhìn thấy lịch sử với thứ tự mong muốn.
- Dữ liệu được phân quyền, mã hóa, xóa theo retention policy.

Để xác định, cần quan sát cấu hình repository, chính sách `ChatMemory`, hành vi Memory Advisor, thao tác lưu thực tế và cơ sở dữ liệu.

## 10. Lưu kiểu message: thử nghiệm round-trip và những điều cần chứng minh

Kiểm tra message persistence nên bao gồm ít nhất:

1. Ghi `UserMessage` chứa tiếng Việt có dấu, xuống dòng và JSON.
2. Ghi `AssistantMessage` với văn bản nhiều dòng.
3. Nếu nghiệp vụ thực sự lưu `SystemMessage`, kiểm tra serialization và hành vi cửa sổ khi có system instruction.
4. Nếu có tool, kiểm tra tool call/result có được lưu và khôi phục như mong đợi; không suy ra từ test user/assistant.
5. Nếu có media, kiểm tra cả metadata lẫn object/blob được tham chiếu, thời hạn URL và quyền đọc.
6. So sánh **số message, thứ tự, type và nội dung** ngay sau ghi, sau restart và sau đổi instance.

Ví dụ kiểm tra cơ bản qua `ChatMemory` trong môi trường thực hành:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.messages.AssistantMessage;

class MemoryRoundTripProbe {

    private final ChatMemory memory;

    MemoryRoundTripProbe(ChatMemory memory) {
        this.memory = memory;
    }

    void run(String id) {
        memory.clear(id); // Chỉ làm trên conversation thử nghiệm được phép xóa.

        memory.add(id, List.of(
                new UserMessage("Xin chào! Tôi đang học Spring AI.\nBạn giúp tôi nhé?"),
                new AssistantMessage("Được, ta bắt đầu từ ChatMemory.")
        ));

        List<Message> loaded = memory.get(id);

        if (loaded.size() != 2) {
            throw new IllegalStateException("Unexpected message count");
        }
        if (!(loaded.get(0) instanceof UserMessage)
                || !(loaded.get(1) instanceof AssistantMessage)) {
            throw new IllegalStateException("Message roles changed");
        }
        if (!loaded.get(0).getText().contains("Spring AI")) {
            throw new IllegalStateException("Message content changed");
        }
    }
}
```

Đây là **mẫu probe kỹ thuật**, chưa phải bộ kiểm thử tổng quát. Một lượt có hệ thống/tool/multimodal có thể không tạo đúng hai message. Nếu dùng `MessageWindowChatMemory` với giới hạn quá nhỏ hoặc repository có chính sách đặc biệt, kết quả có thể khác. Không gọi `clear(...)` trên hội thoại người dùng thật chỉ để thử nghiệm.

Để kiểm tra **độ bền**, test phải ghi bằng một instance, **khởi động lại hoặc tạo instance độc lập kết nối cùng kho**, rồi đọc lại. Một readback trên cùng JVM chỉ chứng minh thao tác đọc/ghi ở thời điểm đó, không chứng minh persistence sau mất tiến trình.

## 11. Đọc/ghi đúng theo thứ tự: lưu trữ có transaction vẫn chưa đủ

Hai request cùng `conversationId` có thể chạy đồng thời:

```text
Request A: read(history = H)
Request B: read(history = H)
Request B: call model -> answer B
Request A: call model -> answer A
Request A: save(...)
Request B: save(...)
```

Tùy repository và implementation bộ nhớ, kết quả có thể là thứ tự không mong đợi, dữ liệu cũ bị ghi đè hoặc hai câu trả lời đều dựa trên cùng snapshot H.

**Transaction ở mỗi lần ghi không tự làm nguyên tử toàn bộ quy trình “đọc → gọi model → ghi”**. Để có thứ tự chặt, ứng dụng cần cơ chế cấp hội thoại:

- Hàng đợi hoặc lock theo `conversationId` để tuần tự hóa lượt.
- Version/checkpoint và optimistic concurrency khi phù hợp.
- `requestId`/idempotency key để nhận diện retry của cùng một thao tác.
- Chính sách xử lý lượt thất bại, partial response và stream bị ngắt.
- Theo dõi ghi thất bại và khả năng retry có kiểm soát.

Không khẳng định một repository hỗ trợ “exactly-once” chỉ vì hệ quản trị cơ sở dữ liệu hỗ trợ transaction. Vòng gọi model là thao tác từ xa nên các bảo đảm cần được thiết kế ở cấp ứng dụng.

## 12. Cần bao nhiêu tài nguyên để lưu cuộc hội thoại?

Một cách ước lượng thô cho kho transcript:

```text
Số message/ngày
    ≈ số lượt chat/ngày × message trung bình/lượt

Dung lượng payload/ngày
    ≈ số message/ngày × kích thước message lưu trung bình

Dung lượng lưu thực tế
    ≈ payload + metadata + index + bản sao + backup + overhead hệ quản trị
```

Ví dụ giả định:

- 100.000 lượt chat/ngày.
- Mỗi lượt tạo hai message cần lưu (user và assistant).
- Trung bình mỗi message lưu 2 KiB sau serialization, chưa tính index.

Khi đó có khoảng 200.000 message/ngày và khoảng 400.000 KiB payload/ngày, tức gần 391 MiB/ngày (theo đơn vị MiB); con số **chưa tính** index, replication, backup và retention. Đây là bài tính minh họa, không phải benchmark Spring AI. Với lịch sử cửa sổ có eviction, số message thực sự còn lưu có thể thấp hơn; với archive đầy đủ, dữ liệu tích lũy phụ thuộc thời hạn giữ.

Nếu dữ liệu có ảnh, file đính kèm, output tool lớn hoặc nhiều metadata, phải tính riêng. Tránh dồn binary lớn vào mỗi row message nếu có mô hình object storage phù hợp hơn.

### Chi phí model khác với chi phí lưu

Chi phí token của ChatModel phụ thuộc vào **ngữ cảnh thực sự được gửi đi**, không phụ thuộc trực tiếp số message lưu trong kho. Một repository chứa 10.000 message nhưng Advisor chỉ gửi 10 message gần đây sẽ có chi phí prompt khác với việc gửi toàn bộ lịch sử. Ngược lại, 10 message rất dài vẫn có thể vượt giới hạn token của mô hình.

Để tối ưu, theo dõi riêng:

- Token input/output thực tế và ngân sách context.
- Số message đọc và số message đưa vào prompt.
- Latency đọc/ghi repository và p95/p99 nếu có tải lớn.
- Số message bị loại bởi cửa sổ/tóm tắt.
- Kích thước payload lưu trung bình và khả năng dọn dữ liệu hết hạn.

## 13. Tách ChatMemoryRepository, transcript archive và Vector Store

Một trợ lý dài hạn có thể cần ba mục đích lưu trữ cùng lúc:

```mermaid
flowchart TB
    U[User request đã xác thực] --> C[ChatClient]
    C --> A[Memory Advisor]
    A <--> M[(ChatMemoryRepository: hội thoại gần đây)]
    C --> B[Retrieval / context builder]
    B <--> V[(Vector Store: thông tin liên quan)]
    B --> L[ChatModel]
    A --> L
    L --> O[Assistant response]
    O --> C
    O --> T[(Transcript archive: bản ghi dài hạn nếu nghiệp vụ cần)]
```

Sơ đồ minh họa các **vai trò kiến trúc**, không hàm ý Spring AI tự động ghi cùng một phản hồi vào cả ba kho. Khi cần đồng bộ, ứng dụng phải quyết định thời điểm, quyền ghi, cơ chế retry, xóa và quy tắc xử lý chênh lệch.

| Kho | Câu hỏi nó trả lời tốt | Kiểu truy vấn | Hạn chế |
| --- | --- | --- | --- |
| ChatMemoryRepository | “Những message gần đây của `conversationId` là gì?” | Theo ID và thứ tự | Có thể bị cắt theo chính sách |
| Transcript archive | “Toàn bộ trao đổi được phép giữ lại là gì?” | Theo hội thoại, thời gian, phiên bản | Không nhất thiết phù hợp nhồi vào prompt |
| Vector Store | “Mẩu thông tin liên quan đến câu hỏi này ở đâu?” | Semantic similarity + metadata filter | Không phải lịch sử đầy đủ theo thứ tự |

**Vector Store không thay thế ChatMemoryRepository.** Vector search có thể bỏ sót một phát ngôn quan trọng do không đủ tương đồng ngữ nghĩa, và thứ tự thời gian không phải mặc định được bảo toàn trong “top K kết quả gần nhất”. Nếu cần các cam kết kiểm toán hoặc khôi phục nguyên văn, hãy dùng transcript archive tương ứng.

## 14. Bảo mật, quyền riêng tư và khả năng xóa

Chọn kho lưu trữ đồng nghĩa xác định nơi dữ liệu người dùng có thể tồn tại. Trước khi triển khai production:

1. **Xác thực và phân quyền:** backend kiểm tra người gọi có quyền truy cập `conversationId`; với multi-tenant, lọc tenant ở mọi điểm đọc/ghi/xóa.
2. **Bảo vệ dữ liệu tại nơi lưu:** mã hóa khi phù hợp, hạn chế tài khoản database, cấp quyền tối thiểu, bảo vệ secret kết nối.
3. **Giảm dữ liệu:** không lưu mật khẩu, access token hoặc PII không cần thiết; cân nhắc lọc/che trước khi ghi hoặc trước khi gửi model.
4. **Retention:** định nghĩa thời hạn cho ChatMemory, archive, cache, summary, vector, log và backup.
5. **Quyền xóa:** `chatMemory.clear(conversationId)` chỉ tác động đến bộ nhớ trong phạm vi implementation; không tự xóa archive, embedding hoặc backup.
6. **Audit truy cập:** ghi dấu vết cần thiết về người truy cập dữ liệu nhạy cảm, tránh log toàn văn prompt/response theo mặc định.
7. **Residency và backup:** chọn nơi lưu/khôi phục theo yêu cầu tổ chức, tránh vô tình sao chép dữ liệu sang khu vực không phù hợp.

### Cảnh báo riêng với in-memory

“In-memory” không đồng nghĩa “riêng tư hoàn toàn”. Dữ liệu vẫn có thể đi đến provider model, log/trace, heap dump, crash report hoặc hệ thống quan sát khác. Cách quản lý các bản sao phụ thuộc cấu hình ứng dụng và môi trường.

### Cảnh báo riêng với cache có TTL

TTL chỉ xóa khỏi cache theo cơ chế lưu trữ; nó không tự xóa mọi bản sao của dữ liệu đã được log, đưa vào model hay embedding. Đồng thời, nếu eviction xảy ra trước TTL vì áp lực tài nguyên, bộ nhớ có thể mất sớm hơn mong đợi.

## 15. Khi nào cần migration từ in-memory sang JDBC?

Giai đoạn học và thử nghiệm thường bắt đầu bằng in-memory. Khi người dùng thực sự cần nối tiếp hội thoại sau restart hoặc hệ thống phải chạy nhiều replica, hãy lên kế hoạch chuyển sang kho bền vững.

Một checklist triển khai:

| Bước | Công việc | Câu hỏi xác minh |
| --- | --- | --- |
| 1 | Xác định phiên bản Spring AI và API repository được hỗ trợ | Có đúng starter/implementation cần dùng không? |
| 2 | Thiết lập schema và migration | Các bảng/index/kiểu dữ liệu đã đúng chưa? |
| 3 | Cấu hình connection pool và quyền DB | Ứng dụng có quyền cần thiết nhưng không vượt quyền không? |
| 4 | Thay bean repository và giữ nguyên `ChatMemory`/Advisor khi phù hợp | Có ambiguity hoặc bean còn trỏ vào in-memory không? |
| 5 | Chạy thử round-trip các loại message | Role, thứ tự, content, metadata có nguyên vẹn? |
| 6 | Thử restart/failover và multi-instance | Các instance đọc được cùng lịch sử? |
| 7 | Kiểm tra throughput, latency và concurrency | Có mất lượt khi hai request cùng hội thoại? |
| 8 | Thiết lập retention, backup, restore, xóa | Có đáp ứng thời hạn và chính sách riêng tư? |
| 9 | Quan sát lỗi và chi phí | Có metric read/write failure, token, kích thước lịch sử? |

**Việc thay backend không tự di chuyển dữ liệu đang nằm trong RAM sang database.** Nếu cần giữ hội thoại đang hoạt động, phải định nghĩa cách migrate/cutover và xử lý các lượt phát sinh trong lúc chuyển.

Cũng cần phân biệt **migrate schema dữ liệu** với **migrate serializer**. Khi nâng phiên bản Spring AI, các class message và biểu diễn metadata có thể thay đổi; hãy kiểm tra tương thích dữ liệu cũ và có kế hoạch rollback/backup trước khi thay đổi định dạng lưu.

## 16. Ba tình huống chọn kho lưu trữ

### Tình huống A — bài thực hành Spring AI cho một người

Yêu cầu: chạy local, thử cách Advisor ghép lịch sử, không yêu cầu giữ dữ liệu sau khi đóng ứng dụng.

**Lựa chọn hợp lý:** `InMemoryChatMemoryRepository` và `MessageWindowChatMemory` với giới hạn nhỏ. Kết quả dễ quan sát, không cần vận hành database. Khi restart, lịch sử mất là hành vi được chấp nhận của bài lab.

### Tình huống B — chatbot hỗ trợ nội bộ có nhiều replica

Yêu cầu: nhân viên dùng trong ngày, phải thấy lịch sử khi ứng dụng deploy lại, chia tải trên nhiều instance, chỉ cần nhớ các lượt gần đây.

**Lựa chọn hợp lý:** `ChatMemoryRepository` dùng chung và bền vững như JDBC trên hạ tầng có backup/HA phù hợp; `MessageWindowChatMemory` giới hạn cửa sổ; kiểm tra phân quyền và concurrent writes theo ID. Không cần archive toàn bộ nếu nghiệp vụ thực sự không yêu cầu và chính sách dữ liệu cho phép loại message cũ.

### Tình huống C — trung tâm hỗ trợ phải tra soát và dùng file đính kèm

Yêu cầu: có transcript theo thời hạn, một số lượt có ảnh, cần truy hồi kiến thức cũ và ghi dấu tool actions.

**Lựa chọn hợp lý:** kết hợp repository phục vụ ChatMemory gần đây, transcript archive có schema/ACL riêng, object storage cho media, audit log cho tool events và Vector Store cho truy hồi ngữ nghĩa khi cần. Không dựa vào một repository mặc định để bảo đảm ghi đầy đủ mọi loại nội dung.

### Bảng chọn nhanh theo yêu cầu

| Yêu cầu quan trọng nhất | Ưu tiên |
| --- | --- |
| Demo không cần dữ liệu qua restart | In-memory |
| Tiếp tục hội thoại sau deploy | Repository bền vững dùng chung |
| Nhiều replica | Kho chia sẻ + kiểm tra consistency và latency |
| Tra soát toàn bộ lịch sử | Transcript archive riêng |
| Truy hồi sở thích/tri thức xa trong quá khứ | Vector Store hoặc summary có phân quyền, kết hợp ChatMemory |
| Tool call cần audit | Event/tool log riêng có liên kết request/conversation |
| Media dung lượng lớn | Object storage + tham chiếu được kiểm soát |
| Cần xóa đúng phạm vi | Bản đồ dữ liệu across memory/archive/vector/log/backup và quy trình xóa |

## 17. Bài thực hành: kiểm tra ba trục quyết định

Có thể dùng ví dụ `ChatClient` ở mục 8 để thực hành theo ba nhóm.

### Nhóm 1 — kiểm tra độ bền

1. Gửi hai câu hỏi với `conversationId = "lab-001"`.
2. Quan sát `chatMemory.get("lab-001")` ở cùng tiến trình.
3. Restart ứng dụng và đọc lại ID đó.
4. So sánh kết quả với repository in-memory và repository bền vững được cấu hình đúng.
5. Nếu chạy hai instance kết nối chung database, gọi lượt A ở instance 1 và lượt B ở instance 2, kiểm tra có thể nối tiếp.

**Kỳ vọng:** in-memory không duy trì qua restart; kho bền vững đủ điều kiện tiếp tục dữ liệu vẫn còn theo chính sách `ChatMemory`. Không dùng cùng ID để truy cập lịch sử người khác; thử nghiệm chỉ trên hội thoại có quyền.

### Nhóm 2 — kiểm tra loại thông điệp

1. Lưu và đọc lại `UserMessage` tiếng Việt có xuống dòng.
2. Lưu `AssistantMessage` và xác minh role, thứ tự.
3. Nếu có tool calling, đo các message trung gian thực sự được lưu bởi Advisor phiên bản đang dùng.
4. Nếu có ảnh/file, xác định blob lưu ở đâu và tham chiếu có đọc lại được sau khi URL thay đổi hay không.
5. Ghi nhận dữ liệu metadata nào mất đi và quyết định có cần archive/tool log phụ trợ.

**Kỳ vọng:** không kết luận “lưu đầy đủ” nếu chưa thử mọi loại message mà nghiệp vụ sử dụng.

### Nhóm 3 — kiểm tra quy mô và tính nhất quán

1. Tạo nhiều conversation ID và gọi đồng thời nhưng khác ID.
2. Gửi hai yêu cầu cùng ID gần như đồng thời để kiểm tra thứ tự lịch sử.
3. Giả lập timeout sau khi model tạo câu trả lời, sau đó retry bằng cùng `requestId`; kiểm tra có trùng dữ liệu không.
4. Giới hạn cửa sổ, sau đó tăng `maxMessages` và quan sát liệu message cũ còn trong repository không.
5. Theo dõi latency đọc/ghi và số message trong prompt; đo token thay vì chỉ đếm message.

**Kỳ vọng:** repository bền vững không tự giải quyết mọi lỗi đồng thời, retry hoặc chi phí token.

### Câu hỏi tự đánh giá

1. Vì sao `InMemoryChatMemoryRepository` có thể hoạt động khi chạy một instance nhưng mất ngữ cảnh khi load balancer chuyển sang instance khác?
2. Nếu JDBC lưu bền vững, tại sao `MessageWindowChatMemory.maxMessages(8)` vẫn có thể khiến message cũ không truy xuất được?
3. Sự khác nhau giữa “repository lưu được AssistantMessage” và “lưu đầy đủ mọi tool execution” là gì?
4. Trong một lượt có ảnh lớn, phần dữ liệu nào nên ở message repository và phần nào nên ở object storage?
5. Vì sao `conversationId` không thể thay thế kiểm tra quyền truy cập theo tenant và người dùng?
6. Khi cần phục hồi sau sự cố vùng, chỉ có một DB dùng ổ đĩa có đủ không? Cần đánh giá thêm những chỉ tiêu nào?
7. Độ bền của database có bảo đảm không có message trùng sau khi HTTP client retry không?
8. Vector Store có thay thế được transcript archive khi cần xuất đúng thứ tự mọi câu hỏi và câu trả lời không?
9. Nếu một message đã bị loại khỏi ChatMemory nhưng vẫn còn trong summary và backup, có thể tuyên bố dữ liệu “đã xóa hoàn toàn” không?
10. Những phép kiểm nào chứng minh việc đổi repository thật sự giữ nguyên role, thứ tự và content?

## 18. Nguyên tắc chốt cho thiết kế kho lưu trữ

**Chọn `ChatMemoryRepository` theo những điều ứng dụng cần cam kết, không chọn chỉ theo tên công nghệ.** Độ bền quyết định dữ liệu có sống sót qua restart/sự cố; quy mô quyết định cách đọc/ghi khi có nhiều người dùng và replica; loại thông điệp quyết định kho và serializer có bảo toàn thông tin quan trọng không.

Trong Spring AI, `ChatMemory` và Memory Advisor xác định cách dùng lịch sử để làm ngữ cảnh, `ChatMemoryRepository` cung cấp nơi lưu và `ChatClient` điều phối lượt gọi mô hình. Giới hạn cửa sổ, retention, truy hồi Vector Store, transcript archive và quyền riêng tư là các chính sách khác nhau cần thiết kế nhất quán. Một lựa chọn tốt chỉ được xác nhận sau khi thử **round-trip message**, **restart**, **multi-instance**, **concurrency**, **retry**, **xóa dữ liệu** và **chi phí vận hành** trên yêu cầu thật của hệ thống.
