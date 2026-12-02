# ChatMemoryRepository và ranh giới với chính sách ChatMemory

> **Chương:** Kho lưu trữ  
> **Phạm vi:** Spring AI Memory Advisors — hiểu cách `ChatMemoryRepository` lưu và truy xuất thông điệp; cách `ChatMemory` quyết định lịch sử nào được giữ; và cách Advisor sử dụng lịch sử đó trong `ChatClient`.

## Mục tiêu học tập

Trong một ứng dụng AI nhiều lượt, “có lưu lịch sử” và “mô hình nhớ được lịch sử” là hai yêu cầu liên quan nhưng không giống nhau. Bạn có thể lưu hàng nghìn thông điệp vào database, song lời gọi mô hình tiếp theo vẫn không đọc được chúng nếu không có cơ chế đưa lịch sử vào prompt. Ngược lại, bạn có thể dùng một cửa sổ gồm vài thông điệp gần nhất để mô hình hội thoại tốt, nhưng mất toàn bộ lịch sử sau khi ứng dụng khởi động lại nếu nơi lưu chỉ nằm trong RAM.

Bài này giúp bạn:

1. Phân biệt **repository (nơi lưu và truy xuất thông điệp)**, **memory (API và chính sách bộ nhớ)**, **Advisor (cơ chế nối bộ nhớ vào lời gọi model)**.
2. Mô tả vòng đời đọc, cập nhật, giới hạn và xóa thông điệp theo `conversationId`.
3. Cấu hình `MessageWindowChatMemory` trên một `ChatMemoryRepository`, sau đó tích hợp với `MessageChatMemoryAdvisor`.
4. Hiểu vì sao **lưu bền vững** không đồng nghĩa **lưu toàn bộ lịch sử không giới hạn**, và vì sao bộ nhớ cửa sổ khác kho lưu hồ sơ hội thoại lâu dài.
5. Biết cách chọn nơi lưu, kiểm thử restart, xử lý đồng thời, quyền riêng tư, chi phí và tính nhất quán.

## 1. Ba trách nhiệm khác nhau trong một luồng chat

Hãy hình dung một ứng dụng tư vấn học tập. Người dùng nói “Tôi đang học Spring Boot”, rồi hỏi “Bước tiếp theo là gì?”. Ứng dụng phải quyết định **nên nhớ gì**, **lưu ở đâu** và **đưa gì vào lần gọi mô hình tiếp theo**.

| Lớp | Câu hỏi chính | Thành phần Spring AI | Ví dụ trách nhiệm |
| --- | --- | --- | --- |
| **Chính sách và API bộ nhớ** | Thông điệp nào còn thuộc memory của hội thoại này? | `ChatMemory`, chẳng hạn `MessageWindowChatMemory` | Thêm, đọc, xóa message; chỉ giữ một cửa sổ message theo cấu hình |
| **Lưu trữ** | Các message được ghi và đọc từ backend nào? | `ChatMemoryRepository` và implementation cụ thể | Lưu/truy xuất theo `conversationId` trong RAM hoặc database |
| **Tích hợp với mô hình** | Khi nào lấy history, chèn vào prompt và ghi lượt mới? | `MessageChatMemoryAdvisor` với `ChatClient` | Tự điều phối bộ nhớ trong một lời gọi chat |

`ChatClient` là API để ứng dụng gọi mô hình. `ChatModel` suy luận từ ngữ cảnh đã được gửi; bản thân việc tạo bean `ChatMemoryRepository` không khiến model tự truy cập database.

```mermaid
flowchart LR
    U["Ứng dụng: câu hỏi + conversationId"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A <--> M["ChatMemory: chính sách"]
    M <--> R["ChatMemoryRepository: lưu trữ"]
    C --> L["ChatModel / LLM"]
    R --> B[("RAM / Database")]
```

Sơ đồ thể hiện các quan hệ logic. Advisor có thể thực hiện xử lý trước/sau lời gọi, còn thời điểm cập nhật cụ thể tùy phiên bản và implementation. Ranh giới quan trọng là: **repository không quyết định lịch sử nên dài bao nhiêu**, còn **memory không tự quyết định mọi chi tiết vận hành của database**.

### Ví dụ dễ nhớ

- **Repository** giống hệ thống tủ hồ sơ và chức năng lưu/tìm hồ sơ.
- **Memory** giống quy tắc chọn hồ sơ nào còn được giữ trong tập thông tin hội thoại.
- **Advisor** giống người tự lấy hồ sơ thích hợp trước khi hỏi mô hình và cập nhật tập thông tin sau khi có phản hồi.

Ẩn dụ này chỉ giúp phân chia trách nhiệm; trên thực tế, một chính sách memory có thể **thay đổi dữ liệu mà repository đang lưu**, nên việc cấu hình cửa sổ cũng ảnh hưởng khả năng khôi phục những thông điệp cũ.

## 2. ChatMemoryRepository làm gì?

`ChatMemoryRepository` là abstraction cho **lưu trữ thông điệp hội thoại theo conversation ID**. Một implementation chịu trách nhiệm ánh xạ message thành dữ liệu backend, đọc lại và xóa dữ liệu cho cuộc hội thoại tương ứng.

Một số thao tác điển hình của API repository trong các phiên bản Spring AI có `ChatMemoryRepository`:

| Thao tác repository | Ý nghĩa khái niệm |
| --- | --- |
| `findByConversationId(conversationId)` | Truy xuất các message đã lưu cho một ID |
| `saveAll(conversationId, messages)` | Ghi tập message của cuộc hội thoại theo semantics của implementation |
| `deleteByConversationId(conversationId)` | Xóa các message của ID khỏi kho thuộc repository đó |
| `findConversationIds()` | Liệt kê các ID hội thoại mà repository quản lý, nếu API/implementation đang dùng hỗ trợ |

**Lưu ý phiên bản:** các API repository, constructor/builder, định dạng lưu và hỗ trợ database có thể thay đổi theo bản Spring AI. Hãy đối chiếu chữ ký trên dependency đang dùng, đặc biệt trước khi gọi các phương thức repository trực tiếp.

Đối với ứng dụng chat thông thường, hãy ưu tiên thao tác qua `ChatMemory.add/get/clear`. Gọi thẳng API repository phù hợp hơn cho công cụ quản trị, import/export, chẩn đoán hoặc adapter lưu trữ khi bạn hiểu rõ contract. Việc tự ghi các record bằng repository có thể bỏ qua chính sách cửa sổ và phá vỡ kỳ vọng của lớp `ChatMemory` nếu thực hiện tùy tiện.

### 2.1. Repository quản lý dữ liệu, không quản lý ý nghĩa hội thoại

Một repository tốt phải lưu và dựng lại đúng dữ liệu message mà contract yêu cầu, phân vùng theo khóa và cung cấp tính bền vững/phản hồi lỗi phù hợp với backend.

Nhưng repository thông thường **không tự**:

- Quyết định chỉ nên giữ 10 message mới nhất vì model có giới hạn context.
- Chọn ký ức nào có liên quan ngữ nghĩa với câu hỏi hiện tại.
- Biến tất cả lịch sử thành prompt cho model.
- Kiểm tra người gọi có thực sự sở hữu conversation ID hay không.
- Định nghĩa thời gian lưu dữ liệu cá nhân, quy trình duyệt nội dung hay quyền được xóa.
- Bảo đảm tính nguyên tử giữa giao dịch database và một lời gọi LLM ở bên ngoài.

Những yêu cầu trên cần được đáp ứng ở tầng memory, Advisor và ứng dụng, kèm cơ chế vận hành từ hệ thống lưu trữ khi cần.

### 2.2. Repository lưu “message”, không chỉ lưu một chuỗi text

Lịch sử hội thoại có thể chứa `UserMessage`, `AssistantMessage`, `SystemMessage` và thông điệp từ công cụ. Bên cạnh text, một số message còn mang metadata, tool call hoặc tham chiếu media. Implementation repository phải xác định khả năng tuần tự hóa/khôi phục các kiểu dữ liệu này.

Không giả định rằng một backend hỗ trợ lưu text chắc chắn bảo toàn mọi ảnh, âm thanh, tool call, metadata tùy biến hoặc resource bên ngoài. Nếu ứng dụng dùng message đa phương thức, cần thử **save → readback → restart → readback** cho những trường dữ liệu thật sự quan trọng.

## 3. ChatMemory làm gì, và đâu là chính sách?

`ChatMemory` là interface phía ứng dụng sử dụng để quản lý memory. Các thao tác thường dùng là:

```java
// Giả định đã có biến ChatMemory chatMemory và các import phù hợp.
String conversationId = "study-001";

chatMemory.add(conversationId, List.of(
    new UserMessage("Tôi đang học Spring Boot.")
));

List<Message> history = chatMemory.get(conversationId);

chatMemory.clear(conversationId);
```

Thông qua `ChatMemory`, ứng dụng không phải biết backend là RAM, JDBC hay một giải pháp lưu trữ khác. Quan trọng hơn, memory implementation có thể áp dụng chính sách chọn/giới hạn message khi ghi hoặc lấy thông tin.

### 3.1. Chính sách phổ biến: MessageWindowChatMemory

`MessageWindowChatMemory` giới hạn một **cửa sổ số lượng message**. Giả sử một triển khai được cấu hình tối đa 4 message và các message đều là user/assistant bình thường:

| Thời điểm | Các message trong ví dụ | Tập gần nhất mong muốn |
| --- | --- | --- |
| Sau lượt 1 | U1, A1 | U1, A1 |
| Sau lượt 2 | U1, A1, U2, A2 | U1, A1, U2, A2 |
| Sau lượt 3 | U1, A1, U2, A2, U3, A3 | U2, A2, U3, A3 |

Đây là ví dụ minh họa nguyên tắc cửa sổ; quy tắc cụ thể khi có system message hoặc message khác phụ thuộc implementation. Một message có thể rất dài nên **4 message không tương đương 4 lượt hay 4.000 token**.

**Điểm cần hiểu sâu:** nếu implementation `ChatMemory` cắt bớt message cũ rồi cập nhật tập message lưu trong repository, thì **message bị loại khỏi cửa sổ cũng có thể không còn trong repository đó**. Chuyển từ repository RAM sang database không tự biến kho này thành bản lưu toàn bộ hội thoại vĩnh viễn.

Nếu sản phẩm cần cả:

1. **History đầy đủ để tra cứu/audit theo chính sách hợp lệ**; và
2. **Memory ngắn gọn để gửi cho model**,

thì cần thiết kế hai trách nhiệm dữ liệu rõ ràng, ví dụ kho transcript bền vững riêng và `ChatMemory` làm cửa sổ hoạt động. Hai nguồn phải có quy tắc đồng bộ, xóa và phân quyền; không tự coi một repository có cửa sổ là hồ sơ lịch sử đầy đủ.

### 3.2. Một repository, nhiều chính sách memory

Về kiến trúc, có thể sử dụng cùng loại repository với các `ChatMemory` cấu hình khác nhau. Chẳng hạn một ứng dụng muốn cửa sổ 8 message và ứng dụng khác muốn 20 message.

Tuy nhiên, **không nên cho hai memory instance có chính sách khác nhau cùng sửa một conversation ID trên cùng repository mà không có thiết kế phối hợp**. Một bên có thể ghi tập message đã cắt ngắn, khiến bên còn lại không thể khôi phục lịch sử như kỳ vọng. Quy tắc của kho dữ liệu dùng chung và cách cập nhật message cần được kiểm chứng trên implementation đang dùng.

## 4. Vòng đời một lượt chat: ai đọc, ai ghi?

Khi bật `MessageChatMemoryAdvisor`, ứng dụng thường truyền `conversationId` vào lời gọi `ChatClient`. Về mặt logic, Advisor lấy history từ `ChatMemory` trước khi tạo ngữ cảnh, rồi cập nhật memory theo kết quả xử lý.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Advisor as Memory Advisor
    participant Memory as ChatMemory
    participant Repo as ChatMemoryRepository
    participant LLM as ChatModel

    App->>Advisor: question + conversationId
    Advisor->>Memory: get(conversationId)
    Memory->>Repo: đọc message
    Repo-->>Memory: dữ liệu đã lưu
    Memory-->>Advisor: history theo chính sách
    Advisor->>LLM: prompt chứa câu hỏi + history
    LLM-->>Advisor: assistant response
    Advisor->>Memory: add(conversationId, message phù hợp)
    Memory->>Repo: ghi message theo chính sách
    Advisor-->>App: response
```

Một repository có thể đọc/ghi thành công mà Advisor vẫn không được sử dụng: ví dụ khi `ChatClient` không gắn memory Advisor, hoặc một đoạn code khác gọi trực tiếp `ChatModel`. Ngược lại, Advisor có thể được gắn đúng nhưng không có lịch sử nếu ứng dụng dùng conversation ID khác ở mỗi lượt.

Vì vậy, khi đánh giá “memory có hoạt động không?”, cần kiểm tra riêng ba tầng:

- **Tầng repository:** backend đang lưu những message nào?
- **Tầng memory:** `get(conversationId)` hiện trả về những message nào theo chính sách?
- **Tầng Advisor/model:** request thực sự chứa lịch sử nào, và model đã phản hồi ra sao?

Không suy luận trạng thái kho dữ liệu chỉ dựa trên việc model đưa ra câu trả lời có vẻ đúng; model có thể suy đoán từ câu hỏi hiện tại.

## 5. Ví dụ Java: thay nơi lưu mà giữ chính sách memory

Mục đích của ví dụ là chỉ ra **ranh giới dependency**. Cả `ChatMemory` và Advisor đều phụ thuộc vào abstraction; bạn có thể chuyển từ repository RAM sang repository bền vững mà vẫn giữ cấu trúc gọi `ChatClient`.

### 5.1. Bản thử nghiệm dùng InMemoryChatMemoryRepository

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(8)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
            .build();
    }
}
```

Ở đây:

- `ChatMemoryRepository` quy định cách truy cập kho lưu; `InMemoryChatMemoryRepository` chỉ giữ dữ liệu trong tiến trình, phù hợp cho demo và một số kiểm thử.
- `MessageWindowChatMemory` quy định giới hạn cửa sổ 8 message. Chính sách này không do repository trong RAM quyết định.
- `MessageChatMemoryAdvisor` giúp `ChatClient` đưa lịch sử vào yêu cầu và thực hiện cập nhật memory theo luồng.
- Khả năng giữ lịch sử sau khi restart phụ thuộc backend và policy, không phụ thuộc việc Advisor được gắn thành công.

Các import/API trong ví dụ minh họa phong cách Spring AI có `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`. Cần kiểm tra starter, constructor và builder trên phiên bản thực tế; nếu auto-configuration đã cung cấp bean repository, tránh khai báo trùng.

### 5.2. Truyền conversation ID ở mỗi lượt

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class StudyChatService {

    private final ChatClient chatClient;

    StudyChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String ask(String conversationId, String question) {
        return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}
```

Ví dụ:

```java
chatService.ask("study-001", "Tôi đang học Spring Boot.");
chatService.ask("study-001", "Tôi đang học gì?");
chatService.ask("study-002", "Tôi đang học gì?");
```

Trong luồng đúng, `study-002` không tự được phép đọc lịch sử `study-001`. Nhưng phân tách ID **chưa phải một hệ thống phân quyền hoàn chỉnh**: backend phải xác thực ai sở hữu từng ID trước khi gọi Advisor hoặc đọc/xóa repository.

### 5.3. Chuyển sang repository bền vững

Khi cần lưu qua restart, cấu hình một implementation `ChatMemoryRepository` dựa trên backend bền vững được hỗ trợ trong phiên bản Spring AI của dự án, chẳng hạn JDBC khi starter/schema phù hợp đã được cài đặt.

Thay đổi kiến trúc sẽ tập trung vào bean repository:

```text
TRƯỚC:
ChatMemoryRepository -> InMemoryChatMemoryRepository

SAU:
ChatMemoryRepository -> implementation có persistence (ví dụ JDBC)

GIỮ NGUYÊN VỀ Ý TƯỞNG:
MessageWindowChatMemory(maxMessages = 8)
       -> MessageChatMemoryAdvisor
       -> ChatClient
```

Bạn phải cấu hình datasource, schema migration/initialization, bean repository và kết nối đến backend trên đúng phiên bản đang sử dụng. Không có một đoạn cấu hình JDBC duy nhất tương thích mọi Spring AI release, mọi RDBMS và mọi cách dùng auto-configuration.

**Quan sát cần đạt:** cùng một `conversationId`, dữ liệu thuộc cửa sổ còn tồn tại sau khi khởi động lại dịch vụ; các message đã bị policy loại bỏ trước đó không đột nhiên quay trở lại chỉ vì đổi sang database.

## 6. Chọn repository theo yêu cầu vận hành

| Khía cạnh | In-memory repository | Repository bền vững (ví dụ JDBC) |
| --- | --- | --- |
| Dữ liệu sau restart | Thường mất vì lưu theo tiến trình | Có thể giữ nếu database hoạt động và dữ liệu chưa bị xóa |
| Chia sẻ giữa nhiều instance | Không chia sẻ tự nhiên giữa các tiến trình | Có thể chia sẻ khi các instance dùng chung backend |
| Mức độ thiết lập | Đơn giản | Cần cấu hình kết nối, schema, migration và tài nguyên vận hành |
| Độ trễ | Chủ yếu là thao tác trong bộ nhớ | Có I/O mạng/đĩa, pool kết nối và contention |
| Sao lưu, phục hồi | Không phải thế mạnh | Có thể áp dụng cơ chế backup, restore và vận hành của backend |
| Chính sách cửa sổ | Do `ChatMemory` áp dụng | **Vẫn do `ChatMemory` áp dụng** |
| Phân quyền hội thoại | Ứng dụng phải kiểm tra | Ứng dụng vẫn phải kiểm tra; có thể bổ sung bảo vệ ở tầng DB |
| Mục đích phù hợp | Demo, thử nghiệm cục bộ, hội thoại không cần lưu bền | Dịch vụ cần phục hồi và vận hành lâu dài |

**Không chọn backend chỉ theo nhãn “persistent”.** Một hệ thống thật còn cần biết:

1. Có những loại message nào cần lưu: text, role, metadata, tool call, đa phương thức?
2. Dữ liệu cần giữ bao lâu; có quy định xóa hoặc không được lưu dữ liệu nhạy cảm không?
3. Lượng hội thoại và mức ghi/đọc đồng thời dự kiến?
4. Backend hỗ trợ tính nhất quán, transaction, backup/restore và schema migration đến đâu?
5. Cần cô lập `tenantId`/`userId` ở tầng nào, và ứng dụng sẽ thực thi quyền truy cập ra sao?
6. Cần theo dõi dung lượng, độ trễ, lỗi truy cập và chi phí lưu trữ như thế nào?

Nếu một backend hỗ trợ TTL thì TTL của bản ghi có thể phục vụ chính sách giữ dữ liệu; tuy nhiên TTL thuộc **vòng đời lưu trữ**, không thay thế giới hạn cửa sổ message của `ChatMemory`. Tương tự, giới hạn `maxMessages` không thay thế yêu cầu xóa theo thời hạn hoặc quyền riêng tư.

## 7. Sự khác biệt giữa persistence và hồ sơ lịch sử đầy đủ

Đây là nhầm lẫn quan trọng nhất trong chủ đề repository.

Một ứng dụng có thể muốn:

- **Bộ nhớ tác nghiệp:** một tập message nhỏ để mô hình trả lời dựa trên vài lượt gần nhất.
- **Lịch sử giao tiếp:** toàn bộ những lượt được phép lưu, phục vụ tra cứu, hỗ trợ khách hàng hoặc kiểm toán theo chính sách.

Hai yêu cầu có vòng đời khác nhau. Nếu chỉ sử dụng `MessageWindowChatMemory` với giới hạn 8 message và một repository bền vững, không thể tự khẳng định database sẽ luôn chứa **mọi** lượt từ ngày đầu.

Ví dụ giả định một memory implementation ghi tập thông điệp sau khi áp dụng cửa sổ:

```mermaid
flowchart TD
    A["Tạo lượt U5 / A5"] --> B["ChatMemory đọc các message đang giữ"]
    B --> C["Ghép lượt mới"]
    C --> D["Áp dụng maxMessages = 8"]
    D --> E["ChatMemoryRepository lưu tập message kết quả"]
    E --> F["Những message bị loại có thể không còn ở repository này"]
    C -. "Nếu cần audit" .-> G["Kho transcript đầy đủ, có chính sách riêng"]
```

Sơ đồ minh họa cơ chế cần xem xét, không thay thế việc kiểm tra implementation và phiên bản thực tế.

### 7.1. Nếu cần kho transcript riêng

Thiết kế nên nêu rõ:

| Nguồn dữ liệu | Nội dung và mục đích | Ai được đọc? | Quy trình xóa |
| --- | --- | --- | --- |
| `ChatMemoryRepository` | Các message để memory chính sách sử dụng trong chat | Ứng dụng qua memory/Advisor, theo quyền hội thoại | Theo `ChatMemory.clear` và chính sách vận hành |
| Kho transcript nghiệp vụ | Các lượt được phép lưu để tra cứu/kiểm toán | Nhóm chức năng được phân quyền cụ thể | Theo thời hạn lưu, yêu cầu xóa, ràng buộc pháp lý |
| Object store (nếu có media) | Ảnh, âm thanh, video gốc hoặc tài nguyên lớn | Người dùng và dịch vụ có quyền với tài nguyên | Xóa/thu hồi quyền, kiểm soát bản sao |
| `VectorStore` (nếu dùng) | Những đoạn văn bản/embedding phục vụ tìm kiếm ngữ nghĩa | Retrieval có bộ lọc tenant/người dùng | Xóa/cập nhật embedding và metadata liên quan |

Có nhiều bản sao dữ liệu hơn cũng có nghĩa có thêm trách nhiệm về đồng bộ, bảo mật và xóa đúng phạm vi. Không tạo kho transcript đầy đủ nếu sản phẩm không có mục đích rõ ràng hoặc người dùng không được thông báo/chấp thuận theo yêu cầu áp dụng.

## 8. Repository không thay thế ChatMemory và Advisor

Ba thao tác sau có mục đích khác nhau:

```java
// Đọc history theo chính sách memory:
List<Message> visibleHistory = chatMemory.get(conversationId);

// Ghi một lượt mới qua API memory:
chatMemory.add(conversationId, List.of(
    new UserMessage("Tôi học Java."),
    new AssistantMessage("Bạn có thể bắt đầu với Spring Boot.")
));

// Xóa memory của cuộc hội thoại:
chatMemory.clear(conversationId);
```

Lấy được dữ liệu từ repository không chứng minh dữ liệu ấy đã được đưa vào một `ChatClient` cụ thể. Nếu muốn Advisor tự phối hợp lịch sử, cần gắn Advisor và truyền đúng conversation ID. Nếu tự viết luồng ghép lịch sử, phải chọn một nơi chịu trách nhiệm ghi thông điệp của lượt hiện tại.

### 8.1. Tránh ghi trùng trong hệ thống có Advisor

Ví dụ lỗi:

```java
chatMemory.add(conversationId, List.of(new UserMessage(question)));

String answer = advisedChatClient.prompt()
    .user(question)
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(new AssistantMessage(answer)));
```

Nếu `advisedChatClient` đã gắn `MessageChatMemoryAdvisor` phụ trách lưu các lượt tương ứng, việc service lại tự ghi có thể tạo message trùng và làm chính sách cửa sổ hoạt động sai kỳ vọng. Repository chỉ lưu những gì được yêu cầu; nó không tự nhận biết hai message giống nhau là một lượt duy nhất cần khử trùng.

Có thể kết hợp hai cách có kiểm soát, ví dụ nhập message đã kiểm chứng bằng `ChatMemory.add` trước khi mở cuộc chat, sau đó để Advisor quản lý các lượt mới. Nhưng cần định nghĩa rõ ownership và idempotency của job import.

### 8.2. Repository không đồng nghĩa Vector Store

`ChatMemoryRepository` lưu các **message hội thoại** để truy xuất theo ID. `VectorStore` thường lưu các đoạn văn bản/tài liệu cùng embedding và metadata để truy xuất theo **độ liên quan ngữ nghĩa**. Dù đều giữ dữ liệu lâu dài, chúng giải quyết các câu hỏi khác nhau:

- “Các message của `conversation-123` là gì?” → repository/memory.
- “Đoạn thông tin cũ nào liên quan tới câu hỏi về Spring Boot?” → truy xuất ngữ nghĩa từ vector store.

Tự thêm message vào `ChatMemoryRepository` không bảo đảm thông tin ấy được embedding/index vào `VectorStore`. Ngược lại, đưa một tài liệu vào `VectorStore` không có nghĩa nó trở thành một lượt user/assistant có thứ tự trong `ChatMemory`. Khi kết hợp memory cửa sổ và bộ nhớ ngữ nghĩa, cần quản lý nguồn gốc, tính cập nhật, lọc quyền và chi phí của cả hai nguồn.

## 9. Nhất quán dữ liệu và yêu cầu đồng thời

Repository là nơi lưu; nhưng bản thân interface không bảo đảm mọi thao tác qua memory sẽ được thực thi theo một transaction bao phủ cả network, LLM và database.

### 9.1. Hai yêu cầu cùng cập nhật một conversation

Xét:

```text
T1: đọc history = [U1, A1]
T2: đọc history = [U1, A1]
T1: model sinh A2, cập nhật theo history + [U2, A2]
T2: model sinh A3, cập nhật theo history + [U3, A3]
```

T2 đã tạo câu trả lời mà không nhìn thấy U2/A2. Với một số cách cài đặt đọc–sửa–ghi, cập nhật sau cũng có thể làm mất dữ liệu vừa ghi trước đó nếu thiếu kiểm soát cạnh tranh. Repository bền vững **không tự** biến các lượt chat chạy song song thành một chuỗi hội thoại đúng thứ tự.

Các lựa chọn xử lý gồm:

- Tuần tự hóa các request trên mỗi `conversationId` bằng hàng đợi hoặc khóa phù hợp.
- Sử dụng phiên bản bản ghi/optimistic concurrency khi backend và thiết kế hỗ trợ.
- Dùng transaction ở tầng database cho các thao tác có thể bao bọc bằng transaction, đồng thời nhận thức rằng lời gọi LLM vẫn ở bên ngoài.
- Thiết kế retry có idempotency key để không tạo hai bản ghi cho cùng một lượt.

Chọn cơ chế theo số lượng instance, mức độ nhất quán yêu cầu và khả năng hỗ trợ của backend.

### 9.2. Model trả lời nhưng lưu thất bại

Một cuộc hội thoại có thể thành công ở bước model nhưng thất bại ở bước lưu repository. Nếu API đã trả câu trả lời cho người dùng trong khi memory chưa cập nhật, lượt sau có thể “quên” thông tin mới.

Ứng dụng phải chọn một chính sách có thể quan sát được, chẳng hạn đánh dấu lượt chưa đồng bộ, retry có kiểm soát, hoặc trả lỗi phù hợp khi cam kết lưu lịch sử là điều kiện bắt buộc. Đừng mặc định Spring AI tự rollback lời gọi LLM nếu transaction database lỗi. Ở luồng streaming, cần xác định thế nào là một lượt hoàn tất và thời điểm lưu theo phiên bản Advisor.

### 9.3. Thay backend cần thử khả năng khôi phục

Khi chuyển từ in-memory sang JDBC hoặc backend khác, nên thử:

1. Tạo conversation mới, gửi hai lượt và ghi nhận lịch sử.
2. Restart ứng dụng, dùng lại ID để lấy history.
3. Gửi thêm nhiều lượt đến khi vượt `maxMessages`; xác minh policy thực tế trên backend.
4. Chạy hai instance cùng backend, xác nhận cùng quyền truy cập và chính sách.
5. Giả lập backend mất kết nối hoặc trả lỗi ghi; quan sát phản hồi của ứng dụng và trạng thái dữ liệu.
6. Xóa conversation, kiểm tra dữ liệu có còn trong các bản sao hoặc chỉ mục liên quan hay không.

## 10. Quyền riêng tư, phân vùng và vòng đời lưu trữ

**Conversation ID là khóa tra cứu, không phải cơ chế phân quyền.** Một người dùng biết hoặc đoán được ID của người khác không được phép đọc history ấy. Trước khi gọi `ChatMemory.get/add/clear` hoặc truyền ID vào Advisor, backend cần xác minh chủ sở hữu/cuộc hội thoại theo danh tính đã xác thực.

Ví dụ một bảng quyền sở hữu ở tầng ứng dụng:

| userId được xác thực | conversationId | Quyền |
| --- | --- | --- |
| user-A | conv-A1 | đọc/ghi/xóa theo chính sách của A |
| user-A | conv-A2 | độc lập với conv-A1 |
| user-B | conv-B1 | chỉ dữ liệu của B |

Trường hợp nhiều tenant, một ID có thể cần được định danh duy nhất trong phạm vi tenant; thiết kế khóa, truy vấn và bộ lọc phải bảo đảm không trộn dữ liệu. Không nhận `userId`/`tenantId` từ metadata do client tự khai báo làm sự thật để cấp quyền.

### 10.1. Cần bảo vệ dữ liệu gì?

- **Nội dung message:** lời nói, code, tài liệu được trích, thông tin nhận dạng cá nhân, dữ liệu nội bộ.
- **Metadata:** thông tin nguồn, thời gian, conversation ID và các thuộc tính có thể liên kết với người dùng.
- **Media:** ảnh, tệp ghi âm hoặc tài nguyên liên kết, kể cả khi repository chỉ giữ một đường dẫn.
- **Bản sao:** logs, trace, backup, transcript nghiệp vụ, bản nhúng trong vector store.

Áp dụng phân quyền theo nhu cầu, mã hóa khi lưu/truyền, hạn chế dữ liệu nhạy cảm trong logs, thời hạn lưu và quy trình xóa có thể kiểm chứng. `ChatMemory.clear(id)` chỉ xử lý phạm vi của memory/repository tương ứng; nó không chứng minh mọi bản sao ở nơi khác đã bị xóa.

### 10.2. Chi phí và dung lượng

Repository bền vững có chi phí đọc/ghi, lưu trữ, backup và vận hành. Memory dài cũng có thể tăng token khi Advisor đưa nhiều message vào prompt. Đây là **hai loại chi phí khác nhau**:

| Chi phí | Phụ thuộc chính | Cách kiểm soát |
| --- | --- | --- |
| Lưu trữ | Số/lượng message còn lưu, metadata, loại backend, replication | Retention, policy phù hợp, dung lượng, nén và backup |
| Truy xuất repository | I/O, index, latency, connection pool, tải đồng thời | Thiết kế khóa, index, pool, đo độ trễ |
| Lời gọi LLM | Số token lịch sử, system prompt, tài liệu, đầu vào đa phương thức | Context budget, cửa sổ, tóm tắt/truy xuất có chọn lọc |
| Vector memory (nếu có) | Embedding, lưu index, tìm kiếm và token dữ liệu truy xuất | Chỉ index dữ liệu hữu ích, metadata filter, vòng đời cập nhật/xóa |

Tăng `maxMessages` có thể tăng chi phí LLM nhưng không nhất thiết liên quan tuyến tính đến dung lượng database. Ngược lại, giữ transcript dài hạn không bắt buộc đồng nghĩa với việc gửi toàn bộ transcript vào mọi lượt model.

## 11. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xác minh |
| --- | --- | --- |
| Có database nhưng chat không nhớ lượt trước | `ChatClient` không có memory Advisor hoặc không ghép history thủ công | Kiểm tra cấu hình client và nội dung request gửi model |
| Gửi hai lượt nhưng không thấy history | Conversation ID không ổn định, lưu lỗi hoặc đang dùng repository khác | So ID, bean instance, kết quả `get` và logs lỗi có che dữ liệu nhạy cảm |
| Restart xong mất lịch sử | Vẫn dùng repository RAM, hoặc dữ liệu bị xóa theo policy/TTL | Kiểm tra bean thực tế, kết nối backend và readback sau restart |
| Database không có tất cả lượt cũ | Cửa sổ memory loại message; TTL/retention cũng có thể ảnh hưởng | Đối chiếu cấu hình memory với bản ghi repository và kỳ vọng lưu trữ |
| Model nhớ quá ít dù DB có dữ liệu | Lịch sử bị cắt, Advisor không gửi đủ hoặc model có giới hạn context | Kiểm tra dữ liệu từ memory và prompt thực tế |
| Thông điệp xuất hiện nhiều lần | Service tự ghi cùng lượt trong khi Advisor cũng ghi; retry trùng | Kiểm kê nơi gọi `add` và logic idempotency |
| Dữ liệu của người dùng A xuất hiện trong chat B | Dùng chung ID hoặc thiếu kiểm tra quyền | Tạo thử hai chủ sở hữu, thử truy cập chéo và xác minh backend từ chối |
| Lượt chat đồng thời làm mất/sai thứ tự message | Read–modify–write chồng lấn | Chạy thử concurrent requests theo cùng ID, đo/version hóa bản ghi |
| Lưu được text nhưng mất ảnh/tool metadata | Repository không hỗ trợ phần payload hoặc tài nguyên ngoài đã hết hạn | Thử tuần tự hóa/readback từng loại message và file tham chiếu |
| Xóa memory nhưng vector search vẫn trả dữ liệu cũ | Chưa xóa chỉ mục và bản sao ngoài repository | Kiểm tra toàn bộ luồng delete/retention cho từng nguồn dữ liệu |

Khi chẩn đoán, tránh log nguyên văn toàn bộ prompt hoặc memory của người dùng thật. Có thể ghi các chỉ số không nhạy cảm như ID đã băm/phân quyền, số message, loại message, độ dài, latency, trạng thái truy vấn và mã lỗi.

## 12. Bài thực hành có kiểm chứng

### Bài A — Thay repository, giữ nguyên chính sách

1. Cấu hình `MessageWindowChatMemory` với `maxMessages(6)` và `InMemoryChatMemoryRepository`.
2. Gửi vài lượt qua `ChatClient` có `MessageChatMemoryAdvisor`.
3. Đọc history bằng `ChatMemory.get(conversationId)` để xác minh role và số lượng message.
4. Thay bằng repository bền vững được hỗ trợ trên phiên bản Spring AI của dự án, giữ nguyên memory và Advisor.
5. Restart ứng dụng; gửi thêm lượt, xác minh history và ảnh hưởng của giới hạn 6 message.

**Tiêu chí đạt:** chỉ rõ điều gì thay đổi khi đổi nơi lưu và điều gì không thay đổi trong chính sách cửa sổ.

### Bài B — Chứng minh persistence khác full history

Tạo một conversation với nhiều hơn 6 message, sử dụng `maxMessages(6)`. Sau mỗi lượt, lưu lại số message được `ChatMemory.get` trả về. Quan sát dữ liệu repository theo cơ chế quản trị phù hợp. Nếu cần lưu transcript đầy đủ, thiết kế thêm kho riêng và nêu rõ ai có quyền truy cập và bao lâu dữ liệu được giữ.

**Tiêu chí đạt:** giải thích được vì sao “dùng database” chưa đủ để cam kết giữ toàn bộ lịch sử, cũng như cách phân biệt dữ liệu trong cửa sổ với transcript nghiệp vụ.

### Bài C — Kiểm tra cô lập dữ liệu

Tạo hai tài khoản A và B cùng dùng dịch vụ. Cho A có `conv-A`, B có `conv-B`; backend chỉ cho truy cập ID do mỗi tài khoản sở hữu. Thử gửi `conv-A` từ phiên đăng nhập của B để xác minh việc kiểm tra quyền xảy ra trước khi đọc repository hoặc gọi Advisor. Nếu dùng Vector Store, kiểm tra thêm bộ lọc tenant và chủ sở hữu.

**Tiêu chí đạt:** backend từ chối request vượt quyền, ngay cả khi ID chính xác; dữ liệu không thể bị lộ qua API lấy history, xóa memory hay truy xuất vector.

### Bài D — Kiểm tra lỗi và đồng thời

Gửi hai yêu cầu gần như cùng lúc vào một ID, quan sát thứ tự và dữ liệu được lưu. Thử một lần repository không thể ghi (môi trường kiểm thử có kiểm soát), xác định ứng dụng phản hồi gì và có trạng thái chưa đồng bộ hay không. Sau đó thử retry với cùng định danh lượt nếu ứng dụng có cơ chế idempotency.

**Tiêu chí đạt:** mô tả được một chiến lược bảo vệ thứ tự hội thoại, một chiến lược xử lý lỗi ghi, và giới hạn của giao dịch database so với lời gọi model.

## 13. Câu hỏi tự kiểm tra

1. `ChatMemoryRepository` khác `ChatMemory` về trách nhiệm như thế nào?
2. Vì sao tạo bean repository không tự làm `ChatModel` ghi nhớ lịch sử?
3. `MessageWindowChatMemory.maxMessages(8)` giới hạn số message, số lượt hay số token?
4. Dùng repository bền vững có chắc chắn giữ tất cả message từng được gửi không? Vì sao?
5. Khi cần vừa memory cửa sổ vừa bản transcript lưu dài hạn, nên tách trách nhiệm dữ liệu ra sao?
6. Vì sao hai memory instance có chính sách khác nhau dùng chung repository/conversation ID có thể mâu thuẫn?
7. Chuyển từ in-memory repository sang JDBC cần kiểm thử những khía cạnh nào ngoài việc khởi động ứng dụng?
8. Vì sao cùng conversation ID chưa đủ để bảo đảm quyền truy cập?
9. Nếu một lượt LLM trả lời xong nhưng repository ghi thất bại, hệ thống cần biểu diễn và xử lý tình trạng đó ra sao?
10. Khác biệt giữa kho lưu message và bộ nhớ ngữ nghĩa dựa trên `VectorStore` là gì?

**Ghi nhớ:** `ChatMemoryRepository` trả lời câu hỏi **“lưu và đọc message ở đâu?”**; `ChatMemory` trả lời **“memory đang giữ và trả về những message nào?”**; Advisor trả lời **“khi nào lấy memory, đưa vào prompt và cập nhật sau lượt chat?”**. Việc thay backend giúp thay đổi khả năng lưu bền vững, nhưng không tự thay chính sách cửa sổ, quyền truy cập, ngân sách token hoặc yêu cầu nhất quán. Thiết kế đúng ranh giới này là nền tảng để triển khai Spring AI Memory Advisors an toàn và có thể vận hành lâu dài.
