# Xây dựng ChatMemoryRepository cho hệ lưu trữ chưa được hỗ trợ

> **Chương:** Tùy biến bộ nhớ  
> **Phạm vi:** Spring AI Memory Advisors — hiện thực `ChatMemoryRepository` cho một database, dịch vụ lưu trữ hoặc hệ thống nội bộ chưa có adapter phù hợp; kết nối với `ChatMemory`, `MessageWindowChatMemory` và Advisor trên `ChatClient`. Bài học nhấn mạnh tính đúng đắn của hợp đồng đọc/ghi, tuần tự hóa message, cô lập cuộc hội thoại, độ bền, chi phí và nhất quán.

## Mục tiêu học tập

Spring AI cung cấp các abstraction giúp ứng dụng gọi mô hình không cần biết dữ liệu chat được giữ trong RAM, cơ sở dữ liệu quan hệ hay một hệ lưu trữ khác. Tuy nhiên, một dự án có thể phải lưu lịch sử hội thoại trong một dịch vụ nội bộ, một kho document tùy biến, một hệ thống theo chính sách của doanh nghiệp hoặc một backend chưa được cung cấp starter/implementation sẵn.

Khi đó, **tùy biến không có nghĩa chỉ viết một phương thức `save(...)`**. Nếu đọc sai thứ tự, ghi kiểu append khi memory yêu cầu thay snapshot, làm mất metadata hoặc dùng chung conversation ID giữa các tenant, lời gọi ChatClient có thể hoạt động bề ngoài nhưng trả ngữ cảnh sai hoặc rò dữ liệu.

Sau bài, bạn có thể:

1. Phân biệt trách nhiệm của `ChatMemoryRepository` với chính sách `ChatMemory` và hành vi của memory Advisor.
2. Hiểu bốn thao tác thường có trong interface repository: `findByConversationId`, `saveAll`, `deleteByConversationId` và `findConversationIds`.
3. Xây adapter theo kiến trúc **Spring AI interface → codec → store-specific client** mà không để logic ChatClient phụ thuộc nhà cung cấp lưu trữ.
4. Quyết định cách biểu diễn role, text, metadata, tool calls, media reference và phiên bản schema.
5. Triển khai ghi **thay thế tập history** theo conversation, thay vì append vô điều kiện.
6. Viết test cho readback, restart, cửa sổ, concurrent writes, retry, xóa, phân quyền và dữ liệu phức tạp.
7. Biết lúc nào adapter custom đáng làm và lúc nào nên dùng repository được hỗ trợ sẵn hoặc một kho transcript riêng.

**Lưu ý API:** ví dụ hướng tới họ API Spring AI sử dụng `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor` và `ChatMemory.CONVERSATION_ID`. Package, chữ ký method, bộ mã hóa và tên bean có thể thay đổi theo phiên bản. Trước khi biên dịch với một release cụ thể, hãy đối chiếu interface và starter tương ứng. Các interface `ConversationStorage` và `MessageCodec` trong bài do **ứng dụng tự tạo**, không phải API có sẵn của Spring AI.

## 1. Bài toán điển hình: doanh nghiệp có kho lưu trữ riêng

Giả sử ứng dụng trợ lý hỗ trợ lập trình đã có:

```text
ChatClient
  └── MessageChatMemoryAdvisor
        └── MessageWindowChatMemory
              └── InMemoryChatMemoryRepository
```

Đây là cấu hình dễ bắt đầu, nhưng khi ứng dụng restart, history của bộ nhớ trong tiến trình không còn. Doanh nghiệp muốn dùng một dịch vụ lưu trữ nội bộ tên giả định **Conversation Storage API**. Dịch vụ cung cấp các thao tác lấy tài liệu theo khóa, thay tài liệu nguyên tử, xóa theo khóa và liệt kê khóa quản trị.

Không cần viết lại `ChatClient` hoặc xây memory Advisor từ đầu. Ta có thể thay tầng repository:

```mermaid
flowchart TD
    U["Câu hỏi + conversationId"] --> C["ChatClient"]
    C <--> A["MessageChatMemoryAdvisor"]
    A <--> M["ChatMemory / MessageWindowChatMemory"]
    M <--> R["CustomChatMemoryRepository"]
    R <--> E["MessageCodec: Message ↔ StoredMessage"]
    R <--> S["ConversationStorage adapter"]
    S <--> X[("Hệ lưu trữ chưa được Spring AI hỗ trợ")]
    C <--> L["ChatModel"]
```

Lợi ích của cách tách này:

- Phần gọi model và logic hội thoại tiếp tục dùng abstraction Spring AI.
- Việc thay đổi backend chỉ ảnh hưởng repository, codec và client hạ tầng.
- Có thể kiểm thử contract repository riêng mà không gọi LLM thật.
- Chính sách cửa sổ, quyền truy cập và retention vẫn được thiết kế ở lớp phù hợp.

**Điểm cần tránh:** thấy backend có chức năng “append event” rồi giả định append đó phù hợp trực tiếp với `saveAll(...)`. Memory API có thể gửi lại **toàn bộ tập message cần giữ** để repository lưu, chứ không chỉ gửi message mới nhất.

## 2. Ba tầng có trách nhiệm khác nhau

| Tầng | Trách nhiệm | Điều không tự đảm bảo |
| --- | --- | --- |
| `ChatMemoryRepository` | Lưu, đọc, xóa và liệt kê tập message theo conversation ID | Cắt token, tóm tắt lịch sử, xác thực người dùng |
| `ChatMemory` | API `add/get/clear` và chính sách memory; ví dụ cửa sổ số message | Một bản transcript đầy đủ vĩnh viễn |
| Memory Advisor | Ghép history vào prompt, cập nhật memory trong vòng đời `ChatClient` | Mọi lời gọi tool hoặc media đều được lưu nguyên vẹn |
| Conversation registry của ứng dụng | Owner, tenant, trạng thái `ACTIVE/DELETING`, thời hạn lưu | Tự hoạt động chỉ nhờ có `conversationId` |
| Kho transcript / audit riêng | Lịch sử nghiệp vụ đầy đủ nếu cần, có retention và ACL | Thay thế trực tiếp memory nếu không có chính sách chọn context |

**Ví dụ:** `MessageWindowChatMemory.maxMessages(10)` cho phép memory quyết định chỉ giữ 10 message gần nhất. Repository sẽ lưu tập message do memory gửi. Nếu tổ chức cần giữ 3 năm transcript, phải thiết kế kho transcript có chính sách riêng, không dùng repository memory như bằng chứng rằng toàn bộ message cũ chưa bao giờ bị loại.

### 2.1. Một lời gọi được xử lý qua đâu?

```mermaid
sequenceDiagram
    participant App as Backend
    participant Advisor as Memory Advisor
    participant Memory as ChatMemory
    participant Repo as Custom Repository
    participant Store as Storage Service
    participant Model as ChatModel

    App->>App: Xác thực owner, trạng thái conversation
    App->>Advisor: Prompt + conversationId
    Advisor->>Memory: get(conversationId)
    Memory->>Repo: findByConversationId(id)
    Repo->>Store: Read document by ID
    Store-->>Repo: Serialized messages
    Repo-->>Memory: List<Message>
    Memory-->>Advisor: Lịch sử theo chính sách
    Advisor->>Model: Prompt + history
    Model-->>Advisor: Assistant response
    Advisor->>Memory: add(id, messages) theo implementation
    Memory->>Repo: saveAll(id, tập messages cần giữ)
    Repo->>Store: Thay snapshot
    Store-->>Repo: Commit thành công
    Advisor-->>App: Kết quả
```

Sơ đồ mô tả luồng logic đồng bộ bình thường. Thời điểm Advisor lưu user/assistant có thể khác theo phiên bản, và streaming/tool calling có vòng đời riêng. Không xem việc nhận được câu trả lời LLM là bằng chứng repository đã commit.

## 3. Hợp đồng ChatMemoryRepository cần giữ nguyên

Trong các phiên bản Spring AI hỗ trợ abstraction này, interface repository thường có bốn thao tác:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

// Chữ ký minh họa hợp đồng của những bản Spring AI có API tương ứng.
interface ChatMemoryRepositoryContract {
    List<String> findConversationIds();
    List<Message> findByConversationId(String conversationId);
    void saveAll(String conversationId, List<Message> messages);
    void deleteByConversationId(String conversationId);
}
```

`ChatMemoryRepositoryContract` ở trên chỉ nhắc lại chữ ký cho dễ học; **khi triển khai hãy implement interface `ChatMemoryRepository` thật** từ dependency, không tạo thêm interface độc lập thay nó.

| Method | Ý nghĩa | Quy tắc thiết kế |
| --- | --- | --- |
| `findByConversationId(id)` | Lấy các message của một hội thoại | Trả đúng ID, đúng thứ tự, đúng loại message; ID chưa có nên trả danh sách rỗng theo contract cần kiểm tra |
| `saveAll(id, messages)` | Lưu **tập message hiện tại** cho ID | Hỗ trợ thay tập đã lưu, kể cả khi list mới ngắn hơn list cũ |
| `deleteByConversationId(id)` | Xóa memory của ID | Xóa đúng phạm vi, xử lý gọi lặp an toàn |
| `findConversationIds()` | Liệt kê các ID mà repository quản lý | Có thể cần index/phân trang nội bộ; không cấp trực tiếp cho người dùng thường |

### 3.1. Vì sao saveAll không được biến thành append?

Giả sử memory cửa sổ chỉ giữ 4 message:

```text
Lần 1: saveAll(C1, [U1, A1])
Lần 2: saveAll(C1, [U1, A1, U2, A2])
Lần 3: saveAll(C1, [U2, A2, U3, A3])
```

Nếu backend mỗi lần **append toàn bộ list**, kết quả sau lần 3 có thể chứa:

```text
[U1, A1,
 U1, A1, U2, A2,
 U2, A2, U3, A3]
```

Kho đã có bản trùng và còn giữ U1/A1 dù chúng không nằm trong snapshot cuối. Lượt tiếp theo khi `findByConversationId` đọc lại, history có thể sai và cửa sổ hoạt động không như kỳ vọng.

**Điều cần triển khai:** thay thế **toàn bộ tập hiện tại của một conversation** một cách đủ nguyên tử theo khả năng backend, không coi lời gọi `saveAll` là “thêm delta”. Nếu backend chỉ hỗ trợ append event, adapter phải tự vật hóa snapshot đúng contract hoặc chọn mô hình lưu khác.

### 3.2. Các bất biến tối thiểu

Với một ID hợp lệ `C1`:

1. `findByConversationId("C1")` sau `saveAll("C1", xs)` trả về một tập message tương đương `xs` theo thứ tự đã quy định.
2. `saveAll("C1", ys)` tiếp theo thay thế `xs` bằng `ys`, không cộng dồn.
3. Cập nhật `C1` không làm thay đổi dữ liệu `C2`.
4. `deleteByConversationId("C1")` không xóa `C2`.
5. Lưu rồi khởi động lại ứng dụng vẫn đọc được dữ liệu nếu backend được thiết kế bền vững.
6. Không có message chỉ đọc được một nửa nếu ghi snapshot thất bại giữa chừng.
7. Dữ liệu không hỗ trợ serialization phải báo lỗi rõ ràng, không silently drop field.

Những bất biến này quan trọng hơn việc adapter dùng NoSQL, HTTP, object storage hay loại client nào.

## 4. Thiết kế schema lưu trữ độc lập với class Java nội bộ

Không nên serialize thẳng mọi đối tượng `Message` sang chuỗi bằng Java native serialization rồi coi đó là định dạng dữ liệu lâu dài. Các class framework có thể thay đổi, payload có thể chứa loại phức tạp và việc deserialization không kiểm soát có thể tạo rủi ro bảo mật.

Một schema khái niệm cho mỗi conversation:

```json
{
  "conversationId": "conv-42",
  "schemaVersion": 1,
  "revision": 7,
  "messages": [
    {
      "position": 0,
      "type": "USER",
      "text": "Tôi đang học Spring AI.",
      "metadata": {}
    },
    {
      "position": 1,
      "type": "ASSISTANT",
      "text": "Ta bắt đầu từ ChatMemory.",
      "metadata": {}
    }
  ]
}
```

Đây là **định dạng do ứng dụng tự thiết kế**, không phải schema chính thức của một repository Spring AI.

### 4.1. Các trường nên xác định rõ

| Trường | Vai trò | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| `conversationId` | Khóa chọn history | Nhầm giữa các hội thoại |
| `schemaVersion` | Diễn giải payload đúng bản codec | Không đọc được dữ liệu sau nâng cấp |
| `revision` | Theo dõi bản snapshot đang có | Ghi đè bản mới bằng bản cũ |
| `position` | Thứ tự message trong snapshot | User/assistant có thể bị đảo |
| `type` | `USER`, `ASSISTANT`, `SYSTEM`, `TOOL`… tùy hỗ trợ | Không tái dựng đúng role |
| `text` | Nội dung văn bản | Không giữ được prompt liên quan |
| `metadata` | Thuộc tính quan trọng được phép lưu | Mất thông tin, hoặc vô tình chứa dữ liệu nhạy cảm |
| `toolCalls/toolResponses` | Quan hệ call ID, tên công cụ, kết quả nếu được hỗ trợ | Mất cấu trúc/tool chronology |
| `mediaRefs` | Tham chiếu và thuộc tính media | URL/file có thể hết hạn hoặc không có quyền |

Không phải hệ thống nào cũng cần lưu mọi trường. Nhưng một codec không hỗ trợ một loại message phải **từ chối có giải thích** thay vì tự xóa phần không hiểu. Nếu sản phẩm chỉ dùng text, có thể bắt đầu với codec text-only để học, sau đó mở rộng theo nhu cầu.

### 4.2. Conversation ID có nên là khóa vật lý?

Có thể lưu theo ID nội bộ không đoán được và gắn owner/tenant ở **registry phân quyền**. Nếu nhiều tenant dùng chung backend, không cho hai tenant tạo cùng một khóa vật lý bằng một mã ID cục bộ giống nhau. Có thể dùng ID duy nhất toàn cục hoặc namespace/partition theo tenant do server xác thực.

Backend lưu memory **không tự xác thực** rằng người yêu cầu `C1` có quyền đọc `C1`. Conversation ID là khóa truy xuất, không phải token ủy quyền. Phân quyền phải thực thi trước `ChatMemory.get/add/clear` hoặc trước khi đưa ID vào Advisor.

## 5. Thiết kế adapter theo ba hợp đồng tách biệt

Ví dụ triển khai với một backend có khả năng thay thế nguyên tử một document theo ID. Ta tách rõ:

1. `ConversationStorage`: các thao tác gắn với backend.
2. `MessageCodec`: chuyển đổi giữa message của Spring AI và payload lưu trữ.
3. `CustomChatMemoryRepository`: triển khai contract Spring AI và gọi hai phần trên.

### 5.1. Data transfer object (DTO) của ứng dụng

```java
import java.util.List;

// Kiểu ứng dụng tự tạo, không phải các class trong Spring AI.
record StoredMessage(
    int position,
    int schemaVersion,
    String messageType,
    String payload
) {}

record StoredConversation(
    String conversationId,
    long revision,
    List<StoredMessage> messages
) {}
```

Ở đây `payload` được biểu diễn là `String` cho ví dụ; nó có thể là JSON có schema/version rõ ràng hoặc một kiểu lưu phù hợp backend. **Đừng bỏ metadata/tool/media khi chuyển đổi chỉ vì ví dụ dùng text.**

### 5.2. Backend adapter

```java
import java.util.List;
import java.util.Optional;

// API do ứng dụng định nghĩa. Implementation gọi dịch vụ lưu trữ thực.
interface ConversationStorage {

    Optional<StoredConversation> load(String conversationId);

    // Thay snapshot của MỘT conversation, không append.
    void replace(String conversationId, List<StoredMessage> messages);

    void delete(String conversationId);

    List<String> listConversationIds();
}
```

Hợp đồng `replace(...)` cần được hiện thực đủ nguyên tử để một lần đọc không thấy tài liệu bị ghi nửa chừng. Nếu backend chỉ có thao tác thêm/xóa nhiều bản ghi riêng lẻ, cần cơ chế transaction, staging + pointer, versioned snapshot hoặc phương án tương đương.

Việc đặt API phía sau interface giúp kiểm thử repository bằng fake store trong bộ nhớ mà không phải mở kết nối tới backend thật. Dù vậy, fake store **không chứng minh** tính bền vững, transaction hoặc độ nhất quán của backend sản xuất.

### 5.3. Codec tùy chỉnh

```java
import org.springframework.ai.chat.messages.Message;

// API do ứng dụng định nghĩa.
interface MessageCodec {
    StoredMessage encode(int position, Message message);
    Message decode(StoredMessage stored);
}
```

Đây là điểm bảo đảm role, text, metadata, tool messages và media references được mã hóa/giải mã theo contract. Codec phải có test round-trip độc lập; không nên “lưu Object bất kỳ rồi tự đoán type khi đọc”.

## 6. Hiện thực CustomChatMemoryRepository

Mẫu dưới đây minh họa một implementation của Spring AI repository. Các tên package/method được trình bày theo họ API tương ứng; kiểm tra interface thật của dependency khi tích hợp.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

public final class CustomChatMemoryRepository
        implements ChatMemoryRepository {

    private final ConversationStorage storage;
    private final MessageCodec codec;

    public CustomChatMemoryRepository(
            ConversationStorage storage, MessageCodec codec) {
        this.storage = Objects.requireNonNull(storage);
        this.codec = Objects.requireNonNull(codec);
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        String id = requiredId(conversationId);

        return storage.load(id)
            .map(stored -> stored.messages().stream()
                .sorted(Comparator.comparingInt(StoredMessage::position))
                .map(codec::decode)
                .toList())
            .orElseGet(List::of);
    }

    @Override
    public void saveAll(String conversationId, List<Message> messages) {
        String id = requiredId(conversationId);
        Objects.requireNonNull(messages, "messages");

        List<StoredMessage> encoded = new ArrayList<>(messages.size());
        for (int i = 0; i < messages.size(); i++) {
            encoded.add(codec.encode(i,
                Objects.requireNonNull(messages.get(i), "message")));
        }

        // Yêu cầu storage thay toàn bộ tập dữ liệu của ID này.
        storage.replace(id, List.copyOf(encoded));
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        storage.delete(requiredId(conversationId));
    }

    @Override
    public List<String> findConversationIds() {
        return List.copyOf(storage.listConversationIds());
    }

    private static String requiredId(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException(
                "conversationId không được null hoặc rỗng");
        }
        return id;
    }
}
```

### 6.1. Phân tích từng đoạn quan trọng

- **`requiredId(...)`:** chặn ID rỗng; đây là kiểm tra đầu vào, **không** phải kiểm tra owner/tenant.
- **`storage.load(id)`:** lấy một snapshot đúng ID; nếu không tìm thấy, trả danh sách rỗng.
- **`sorted(position)`:** khôi phục thứ tự message. Trong production nên validate position duy nhất/liên tục, không chỉ sắp xếp rồi chấp nhận mọi dữ liệu lỗi.
- **`codec.decode(...)`:** trả lại các kiểu `Message` có đúng role/metadata, không chỉ text.
- **`storage.replace(...)`:** thực hiện thay thế tập đã lưu; một list ngắn hơn phải làm những message ngoài list không còn được đọc lại.
- **`findConversationIds()`:** có thể gây scan tốn tài nguyên nếu backend thiếu index. Phải thiết kế theo contract, không expose endpoint liệt kê toàn hệ thống cho người dùng.

### 6.2. Mẫu này chưa có giải pháp đồng thời hoàn chỉnh

`ChatMemoryRepository.saveAll(id, messages)` không mang một tham số `expectedRevision` tiêu chuẩn. Nếu hai request cùng gọi `saveAll` với snapshot cũ, một lần ghi có thể ghi đè lần kia dù `ConversationStorage.replace` thực hiện nguyên tử.

Trong hệ thống có nhiều request cùng conversation, cần bổ sung cơ chế **tuần tự hóa theo ID**, điều phối ở tầng service, khóa/transaction phù hợp hoặc một memory implementation nâng cao có quản lý version. Không tự tuyên bố đã có optimistic concurrency chỉ vì DTO lưu trường `revision`.

### 6.3. Phải cân nhắc kích thước snapshot

Khi mỗi lần `saveAll` thay cả document, backend có thể gửi lại nhiều byte. Với memory window nhỏ đây thường là đánh đổi chấp nhận được; với history hàng nghìn message, hiệu năng, kích thước document, giới hạn API và write amplification có thể trở thành vấn đề.

Hãy đo kích thước serialized snapshot, số lần ghi mỗi lượt, độ trễ p95/p99 và chi phí. Nếu cần transcript dài, tổ chức nó riêng thành event log/append-only có ID và retention phù hợp, thay vì âm thầm thay contract `saveAll` của memory repository.

## 7. Codec: chọn hỗ trợ tường minh, không đánh mất dữ liệu âm thầm

Để minh họa, ta có thể viết codec **chỉ chấp nhận message văn bản thuần không metadata**. Cách này cố ý giới hạn chức năng: phù hợp với test ban đầu, **không** hỗ trợ media, tool call, metadata tùy biến hoặc mọi trường của message hiện đại.

### 7.1. Ví dụ text-only codec có kiểm tra giới hạn

```java
import java.util.Objects;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class TextOnlyMessageCodec implements MessageCodec {

    @Override
    public StoredMessage encode(int position, Message message) {
        Objects.requireNonNull(message, "message");

        if (message.getMetadata() != null
                && !message.getMetadata().isEmpty()) {
            throw new UnsupportedOperationException(
                "Text-only codec không hỗ trợ metadata");
        }

        if (message instanceof UserMessage user) {
            if (user.getMedia() != null && !user.getMedia().isEmpty()) {
                throw new UnsupportedOperationException(
                    "Text-only codec không hỗ trợ media");
            }
            return new StoredMessage(position, 1, "USER",
                Objects.requireNonNull(user.getText()));
        }

        if (message instanceof AssistantMessage assistant) {
            if (assistant.getToolCalls() != null
                    && !assistant.getToolCalls().isEmpty()) {
                throw new UnsupportedOperationException(
                    "Text-only codec không hỗ trợ tool calls");
            }
            return new StoredMessage(position, 1, "ASSISTANT",
                Objects.requireNonNull(assistant.getText()));
        }

        throw new UnsupportedOperationException(
            "Loại message chưa hỗ trợ: " + message.getMessageType());
    }

    @Override
    public Message decode(StoredMessage stored) {
        if (stored.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Schema version chưa hỗ trợ: " + stored.schemaVersion());
        }

        return switch (stored.messageType()) {
            case "USER" -> new UserMessage(stored.payload());
            case "ASSISTANT" -> new AssistantMessage(stored.payload());
            default -> throw new IllegalArgumentException(
                "Loại message chưa hỗ trợ: " + stored.messageType());
        };
    }
}
```

**Cảnh báo quan trọng:** đây là codec **được giới hạn có chủ đích**. Nếu một phiên bản Spring AI tự thêm metadata mặc định hoặc có các cấu trúc message khác, codec có thể từ chối chính những message đó; cần kiểm tra bằng test trước khi dùng. Điều này tốt hơn việc báo đã ghi thành công nhưng thực chất đánh mất metadata/tool/media.

Đừng sử dụng codec này trong ứng dụng có ảnh, âm thanh, tool calling hoặc yêu cầu giữ metadata. Với ứng dụng thực tế, hãy xây codec có schema tường minh cho từng loại message được hỗ trợ và test round-trip trước/sau nâng cấp.

### 7.2. Chiến lược production codec

Một codec hoàn chỉnh nên:

1. Phân biệt rõ `USER`, `ASSISTANT`, `SYSTEM`, `TOOL` và những loại version hiện hành hỗ trợ.
2. Giữ text, metadata được phép lưu, role, thứ tự và cấu trúc tool call/result cần thiết.
3. Với media, lưu tham chiếu ổn định và metadata phù hợp; không coi đường dẫn tạm hoặc stream đã đóng là payload bền vững.
4. Có `schemaVersion` rõ ràng, bảng chuyển đổi dữ liệu cũ và kiểm thử compatibility.
5. Không deserialize object tùy ý từ dữ liệu không đáng tin bằng cơ chế mở rộng type nguy hiểm.
6. Kiểm soát dung lượng, MIME, độ sâu JSON, ký tự và loại dữ liệu đầu vào.
7. Từ chối dữ liệu không thể khôi phục đúng thay vì tự đổi sang một role/text khác.

Với JSON, có thể dùng Jackson cùng DTO đã định nghĩa schema và whitelist các loại message được phép. Không bật polymorphic default typing rộng rãi để khôi phục mọi Java class từ payload không tin cậy.

## 8. Fake store để kiểm tra contract trước khi nối backend thật

Để kiểm tra implementation mà không chạy dịch vụ lưu trữ, tạo một fake store trong bộ nhớ:

```java
import java.util.List;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

// Chỉ dùng cho unit test / demo.
final class FakeConversationStorage implements ConversationStorage {

    private final ConcurrentMap<String, StoredConversation> values =
        new ConcurrentHashMap<>();

    @Override
    public Optional<StoredConversation> load(String id) {
        return Optional.ofNullable(values.get(id));
    }

    @Override
    public void replace(String id, List<StoredMessage> messages) {
        values.compute(id, (key, previous) -> {
            long nextRevision =
                previous == null ? 1 : previous.revision() + 1;
            return new StoredConversation(
                id, nextRevision, List.copyOf(messages));
        });
    }

    @Override
    public void delete(String id) {
        values.remove(id);
    }

    @Override
    public List<String> listConversationIds() {
        return List.copyOf(values.keySet());
    }
}
```

Fake store này hỗ trợ thay snapshot theo khóa và là công cụ kiểm thử nhanh. Nhưng nó có giới hạn:

- Dữ liệu mất khi ứng dụng dừng.
- Không chứng minh backend thật có atomic replace/transaction như vậy.
- Không cung cấp phân quyền, encryption, TTL hay backup.
- Số `revision` tăng không ngăn hai request dùng snapshot cũ ghi chồng nhau.
- Thứ tự `findConversationIds()` không được đảm bảo vì đây là map.

Khi thay bằng client thật, giữ cùng bộ contract test và bổ sung test integration. Không chỉ thay tên implementation rồi kết luận persistence đã đạt yêu cầu.

### 8.1. Ví dụ kiểm tra replace, không append

```java
import java.util.List;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ConversationStorage store = new FakeConversationStorage();
MessageCodec codec = new TextOnlyMessageCodec();
ChatMemoryRepository repo = new CustomChatMemoryRepository(store, codec);

repo.saveAll("C1", List.of(
    new UserMessage("U1"),
    new AssistantMessage("A1")
));

List<Message> first = repo.findByConversationId("C1");
// Kỳ vọng: [U1, A1] theo đúng role và thứ tự.

repo.saveAll("C1", List.of(new UserMessage("U2")));

List<Message> second = repo.findByConversationId("C1");
// Kỳ vọng: chỉ còn [U2], KHÔNG phải [U1, A1, U2].

repo.deleteByConversationId("C1");
// Kỳ vọng: repo.findByConversationId("C1").isEmpty() == true
```

Đây là kiểm thử ý tưởng trong môi trường Java; muốn tự động hóa, đặt vào JUnit và assert cụ thể cả số message, role lẫn text. Nếu codec từ chối metadata mặc định do version thêm vào, điều chỉnh codec hoặc tạo test fixture phù hợp **sau khi xác nhận thông tin cần giữ**, không tắt kiểm tra để che lỗi.

## 9. Đưa repository custom vào Spring Boot và ChatClient

Khi backend adapter đã triển khai xong, có thể cung cấp bean `ChatMemoryRepository` để memory sử dụng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CustomMemoryConfiguration {

    @Bean
    ChatMemoryRepository customChatMemoryRepository(
            ConversationStorage storage,
            MessageCodec codec) {
        return new CustomChatMemoryRepository(storage, codec);
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(10)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

Các bean `ConversationStorage` và `MessageCodec` là thành phần **ứng dụng phải tự cung cấp**. Trong một demo text-only có thể đăng ký `FakeConversationStorage` và `TextOnlyMessageCodec`, còn production thay `ConversationStorage` bằng client của hệ lưu trữ thật và codec hỗ trợ đầy đủ dữ liệu cần lưu.

**Lưu ý auto-configuration:** nếu một Spring AI starter đã tạo bean repository khác, phải giải quyết lựa chọn bean rõ ràng (loại bỏ auto-config không cần thiết, điều kiện bean, `@Qualifier` hoặc cấu hình tương ứng). Không để `ChatMemory` vô tình dùng repository RAM trong khi bạn tưởng đang dùng adapter mới.

### 9.1. Gọi ChatClient theo conversation ID

```java
import org.springframework.ai.chat.memory.ChatMemory;

String answer = chatClient.prompt()
    .user("Hãy giải thích MessageWindowChatMemory.")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Với memory Advisor, `conversationId` chọn lịch sử của lời gọi này. Nó phải được cấp/bảo vệ bởi backend. Không dùng một ID mặc định chung cho nhiều người, không cho client tự chọn ID của người khác để đọc.

### 9.2. Một người chỉ được có một nơi ghi mỗi lượt

Khi dùng `MessageChatMemoryAdvisor`, tránh:

```java
// CÓ NGUY CƠ LẶP: service tự ghi cùng lượt đã do Advisor quản lý.
chatMemory.add(conversationId, List.of(
    new UserMessage(question)));

String answer = advisedClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(
    new AssistantMessage(answer)));
```

Nếu vừa tự ghi vừa để Advisor ghi, các message có thể bị nhân đôi trong history và nhanh làm đầy cửa sổ. Tương tự, đừng tự gọi `.messages(chatMemory.get(id))` trên một client đã có memory Advisor, vì có thể chèn history vào prompt hai lần.

## 10. Kiểm soát đồng thời: vấn đề khó nhất của adapter custom

Hãy xét hai lời gọi cùng `conversationId = C1`:

```text
T1: find(C1) -> [U1, A1]
T2: find(C1) -> [U1, A1]

T1: tính response A2 cho U2
T2: tính response A3 cho U3, chưa nhìn thấy U2/A2

T1: saveAll(C1, [U1, A1, U2, A2])
T2: saveAll(C1, [U1, A1, U3, A3])

Sau cùng C1 có thể mất U2/A2.
```

`ConversationStorage.replace(...)` có thể bảo đảm mỗi snapshot được thay **nguyên tử**, nhưng việc đọc–sửa–ghi gồm nhiều bước vẫn có thể bị lost update. Đây là lý do không thể dùng từ “atomic” một cách chung chung.

### 10.1. Các hướng giải quyết

| Hướng | Cách tiếp cận | Giới hạn |
| --- | --- | --- |
| Một lượt đang xử lý trên mỗi conversation | Per-conversation gate/queue ở service | Cần hỗ trợ đa instance nếu scale ngang |
| Optimistic locking | Lưu `revision`; dùng compare-and-set khi ghi | Interface `saveAll` không có expected version; cần đổi cách phối hợp |
| Transaction/lock ở backend | Thực thi thao tác read-modify-write dưới lock phù hợp | Không thể giữ lock DB lâu trong khi gọi LLM |
| Event log có sequence | Ghi event một lần theo `turnId` rồi materialize snapshot | Tăng độ phức tạp và vẫn cần đúng contract repository |
| Tái thử an toàn sau conflict | Đọc lại dữ liệu mới, xác định hành vi tiếp theo | Không nên tự gọi lại tool/model nếu có tác dụng phụ |

**Thiết kế thực dụng:** với history tuyến tính, thường dễ bắt đầu bằng **một lượt đang chạy cho mỗi conversation** ở tầng điều phối, rồi hỗ trợ đa instance khi cần. Một `synchronized` trong bean repository không đủ nếu ứng dụng chạy nhiều process và không giải quyết việc hai model invocation đã chạy song song từ history cũ.

### 10.2. Xóa hội thoại trong khi model còn chạy

Một trình tự gây lỗi:

```text
T1: Advisor đọc C1 và gọi model.
T2: Người dùng yêu cầu xóa C1 -> trạng thái DELETING.
T2: repository.deleteByConversationId(C1) thành công.
T1: Model hoàn thành và Advisor gọi saveAll(C1, ...).
=> C1 có thể xuất hiện lại.
```

Backend phải chặn ghi khi trạng thái `DELETING/DELETED`, hoặc drain/cancel in-flight requests trước khi xóa hoàn tất. Có thể cần tombstone, version/fencing token hay cơ chế điều phối transaction ở mức ứng dụng. Không chỉ kiểm tra ACL ở đầu request rồi cho phép write vô điều kiện sau nhiều giây.

## 11. Lưu trữ bền vững, lỗi và retry

Một adapter nối backend mới cần phân biệt **nhận request** với **dữ liệu đã commit**:

- API ngoài có thể nhận lệnh ghi bất đồng bộ và trả acknowledgment trước khi dữ liệu được lập chỉ mục.
- Dịch vụ có thể timeout sau khi đã ghi thành công.
- Mạng có thể ngắt khiến client không biết thao tác thay snapshot đã commit hay chưa.
- Một lỗi ở bước serialize phải xảy ra **trước** khi ghi một nửa message.
- Lưu thành công nhưng đọc lại ngay có thể không thấy dữ liệu nếu backend dùng eventual consistency.

### 11.1. Chỉ báo lỗi khi không thể bảo đảm kết quả

`saveAll(...)` trả `void` trong interface nhưng không có nghĩa được phép nuốt exception. Nếu backend ghi thất bại, adapter phải trả lỗi rõ ràng và cho caller quyết định retry/compensation, thay vì log rồi giả vờ thành công.

Không biến lỗi của store thành “không có history” bằng cách trả `List.of()` trên mọi exception của `findByConversationId(...)`. Làm vậy sẽ khiến model trả lời mà không có lịch sử, có thể dẫn tới sai ngữ cảnh hoặc rò dữ liệu trong những tình huống truy xuất chéo khó chẩn đoán.

### 11.2. Idempotency của thao tác lưu

Một lệnh thay snapshot với cùng payload có thể được chạy lại an toàn hơn append, nhưng nghiệp vụ không tự đạt exactly-once. Một HTTP retry có thể khiến model/tool chạy hai lần và tạo các message khác nhau cho cùng lượt.

Nếu cần chính xác, dùng `turnId`/request ID, trạng thái lượt đã commit và cơ chế chống chạy đồng thời một key nghiệp vụ. Các tác vụ tool có tác dụng phụ phải sử dụng idempotency riêng của hệ thống đích.

### 11.3. Backup/restore và schema migration

Một hệ lưu trữ bền vững chỉ đáng tin khi có chiến lược khôi phục:

1. Backup snapshot và dữ liệu mã hóa theo chính sách.
2. Khôi phục thử vào môi trường độc lập.
3. Đọc lại các message viết bởi codec/schema version cũ.
4. Đối chiếu role, metadata, thứ tự, conversation ID và nội dung cần giữ.
5. Thử trường hợp deployment mới còn đọc dữ liệu cũ.
6. Không tự nạp lại message đã xóa bởi người dùng từ backup mà bỏ qua retention hoặc tombstone.

Quyền riêng tư và yêu cầu xóa phải được áp dụng cả khi chuyển dữ liệu/migration; một backup kỹ thuật không đồng nghĩa được phép giữ vô hạn.

## 12. Phân quyền và bảo mật cho custom repository

`ChatMemoryRepository` là một abstraction lưu trữ, **không phải service phân quyền**. Interface `findByConversationId(id)` chỉ nhận ID, không mang sẵn một principal/tenant đáng tin. Do vậy ứng dụng phải tổ chức:

1. **Conversation registry:** owner/tenant, trạng thái được phép đọc/ghi, thời hạn và quyền xóa.
2. **Backend authorization:** kiểm tra trước khi truy xuất `ChatMemory` hoặc đưa ID vào memory Advisor.
3. **Storage isolation:** bảo đảm key và namespace không va chạm giữa tenant; cân nhắc credential/partition phù hợp.
4. **Encryption:** mã hóa đường truyền và dữ liệu lưu, quản lý khóa theo chính sách.
5. **Data minimization:** loại bớt trường nhạy cảm, hạn chế thời hạn lưu, không serialize access token để tiện debug.
6. **Observability:** ghi trạng thái, latency, lỗi, count message; tránh log nguyên văn prompt/history.
7. **Input safety:** validate ID, kích thước payload, định dạng codec; không chạy deserialize tùy ý.

### 12.1. Ví dụ service kiểm tra quyền

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class SecureStudyAssistant {
    private final ChatClient client;
    private final ConversationAccess access;

    SecureStudyAssistant(ChatClient client, ConversationAccess access) {
        this.client = client;
        this.access = access;
    }

    String ask(String authenticatedUserId,
               String conversationId,
               String question) {
        access.requireWritableByOwner(
            authenticatedUserId, conversationId);

        return client.prompt()
            .user(question)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}

// Do ứng dụng định nghĩa, không phải Spring AI.
interface ConversationAccess {
    void requireWritableByOwner(String userId, String conversationId);
}
```

`authenticatedUserId` phải do hệ thống xác thực phía server cung cấp; không chấp nhận một chuỗi `userId` do client tự khai báo để cấp quyền. Tầng kiểm tra phải xét owner/tenant và trạng thái như `ACTIVE`, `DELETING`, `DELETED`.

**Ranh giới bổ sung:** nếu repository custom được sử dụng bởi các luồng batch/import hoặc job nội bộ, các luồng đó cũng cần chính sách quyền và tránh trộn dữ liệu nhiều tenant. Không dựa vào một controller duy nhất để bảo đảm mọi caller đều đã kiểm tra.

## 13. Media, tool messages và giới hạn tuần tự hóa

Memory repository không mặc định là kho lưu byte ảnh/âm thanh, event tool hay bản transcript kiểm toán đầy đủ.

| Dữ liệu | Nhu cầu lưu | Khuyến nghị |
| --- | --- | --- |
| `UserMessage` văn bản | Text, role và metadata phù hợp | Codec round-trip có schema version |
| `AssistantMessage` văn bản | Text, role; tool calls nếu có | Không bỏ trường tool call khi message chứa chúng |
| `SystemMessage` | Nếu được memory policy gửi vào repository | Quy định được phép lưu hay không; giữ nguồn/role |
| `ToolResponseMessage` | Tool call ID, tên công cụ và response tương ứng | Test riêng; không biến tất cả thành assistant text |
| User message có ảnh | Text, MIME, media reference hoặc payload | Thường cần object storage riêng và cơ chế truy cập hợp lệ |
| Audio/video | Payload lớn và metadata thời gian | Không mặc định serializer JSON của message sẽ giữ byte gốc |
| RAG/vector memory | Embedding, metadata nguồn và quyền | `VectorStore` có vòng đời riêng, không tự đồng bộ với repository |

Khi dùng `MessageChatMemoryAdvisor`, Advisor có thể chỉ ghi các message cần duy trì hội thoại, **không phải toàn bộ tool events trung gian**. Vì vậy cần phân biệt:

- **Advisor có gửi message đó vào ChatMemory không?**
- **ChatMemory có chuyển nó tới repository không?**
- **Codec và backend có giữ nguyên mọi trường không?**

Nếu muốn lưu transcript đầy đủ hoặc audit tool execution, hãy thiết kế event store độc lập thay vì lạm dụng `ChatMemoryRepository`. Không replay lại các tool có tác dụng phụ chỉ vì muốn tái tạo history.

## 14. Test contract: điều kiện để đánh dấu adapter đã sẵn sàng

Một repository custom không nên được đánh giá chỉ bằng việc hai lượt chat có vẻ “nhớ nhau”. Cần một bộ kiểm thử tái sử dụng trên fake store và backend thật.

| Nhóm | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| Rỗng | `findByConversationId("new")` | Danh sách rỗng, không lẫn dữ liệu |
| Ghi/đọc | `saveAll(id, [U1,A1])` rồi `find` | Giữ đúng role, text, thứ tự và metadata hỗ trợ |
| **Replace** | `saveAll(id, [U1,A1])` rồi `saveAll(id, [U2])` | Chỉ còn U2, không append |
| Phân vùng | Ghi C1/C2, xóa C1 | C2 không bị ảnh hưởng |
| List | Ghi/xóa vài conversation, gọi `findConversationIds` | Các ID phản ánh trạng thái đã commit theo contract |
| Window | `MessageWindowChatMemory.maxMessages(4)` rồi gửi nhiều lượt | Snapshot sau trim được phản ánh đúng |
| Round-trip loại phức tạp | Tool calls, metadata, media refs | Bảo toàn hoặc báo unsupported rõ ràng |
| Restart | Ghi rồi restart process/kết nối | History còn khi backend cam kết bền vững |
| Failure | Backend timeout hoặc ghi lỗi giữa chừng | Không đọc được trạng thái nửa ghi; không báo thành công giả |
| Đồng thời | Hai request cùng ID | Có chiến lược xử lý/quan sát lost update |
| Retry | Chạy lại cùng lệnh/lượt logic | Không nhân đôi theo contract/idempotency nghiệp vụ |
| Quyền | User B thử đọc/xóa ID của A | Backend từ chối trước khi truy xuất |
| Retention | Hết hạn/xóa conversation, có in-flight request | Không tái xuất hiện dữ liệu sau cleanup |
| Upgrade | Codec/schema version cũ | Dữ liệu được đọc/migrate hoặc báo lỗi có kiểm soát |
| Tải | Nhiều conversation, message lớn, peak traffic | Latency, CPU, I/O và chi phí đạt SLO |

### 14.1. Test JUnit cho replace semantics

Ví dụ khái niệm cho một bài kiểm tra tích hợp:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

class RepositoryContractTest {

    private final ChatMemoryRepository repo =
        new CustomChatMemoryRepository(
            new FakeConversationStorage(),
            new TextOnlyMessageCodec());

    @Test
    void saveAllMustReplaceSnapshot() {
        repo.saveAll("c-test", List.of(
            new UserMessage("U1"),
            new AssistantMessage("A1")));

        assertThat(repo.findByConversationId("c-test"))
            .hasSize(2);

        repo.saveAll("c-test", List.of(
            new UserMessage("U2")));

        assertThat(repo.findByConversationId("c-test"))
            .hasSize(1);
        assertThat(repo.findByConversationId("c-test").get(0).getText())
            .isEqualTo("U2");
    }
}
```

Ví dụ dùng JUnit 5 và AssertJ; cần các dependency test phù hợp. Để chạy trên backend thật, thay `FakeConversationStorage` bằng adapter integration và cô lập dữ liệu test theo ID/ngữ cảnh.

### 14.2. Không bỏ qua kiểm thử dữ liệu không được hỗ trợ

Một test quan trọng khác:

```text
GIVEN UserMessage chứa ảnh và text
WHEN  codec chỉ hỗ trợ text
THEN  saveAll phải từ chối rõ ràng trước khi commit
AND   snapshot cũ vẫn còn nguyên

GIVEN AssistantMessage có tool calls
WHEN  codec chưa hỗ trợ tool call
THEN  không ghi một AssistantMessage chỉ còn text mà làm mất call ID
```

Nếu hệ thống quyết định hỗ trợ những loại đó, hãy thêm DTO/codec tương ứng rồi kiểm thử byte/metadata, quyền truy cập media, liên kết call ID và khả năng đọc lại sau restart.

## 15. Vận hành: đo chi phí và giới hạn tăng trưởng

Một custom repository phải có chỉ số riêng, không chỉ dựa vào tổng thời gian gọi model:

| Metric | Ý nghĩa |
| --- | --- |
| `repository.find.latency` / `save.latency` | Backend đọc/ghi chậm ở mức nào |
| `repository.errors` | Timeout, serialization, permission, conflict |
| Kích thước snapshot đã mã hóa | Chi phí network/storage và nguy cơ vượt giới hạn |
| Số message theo conversation | Đánh giá policy cửa sổ và bản trùng |
| Tần suất `saveAll` mỗi lượt | Phát hiện write amplification |
| Số request đồng thời cùng ID | Đánh giá khả năng lost update |
| Số bản ghi cần migration | Theo dõi thay đổi codec/schema |
| Backlog của cleanup/retention | Dữ liệu nào còn sau deadline hoặc yêu cầu xóa |
| Tỷ lệ readback sau restart thành công | Độ bền thật, không chỉ acknowledgment |

### 15.1. Dự trù chi phí

Tổng chi phí có thể gồm:

```text
chi phí hệ lưu trữ
  = dung lượng snapshot
    + số lần read/write
    + replication / backup
    + băng thông
    + CPU/serialization
    + quản trị / monitoring / migration

chi phí AI
  = token history đưa vào prompt
    + token câu hỏi/đáp
    + embedding/vector retrieval (nếu có)
    + tool/model calls thêm
```

Đổi từ repository RAM sang kho bền vững có thể tăng độ trễ và chi phí I/O, nhưng bản thân việc lưu bền vững **không** làm context LLM dài hơn nếu chính sách `ChatMemory` không đổi. Ngược lại, tăng `maxMessages` có thể làm token prompt tăng dù backend rất nhanh.

### 15.2. Khi nào không nên tự viết repository?

Nên ưu tiên adapter có sẵn khi:

- Hệ lưu trữ được hỗ trợ chính thức và đáp ứng yêu cầu durability, retention và bảo mật.
- Đội ngũ chưa có năng lực kiểm thử serializer, concurrency và migration.
- Nhu cầu chỉ là demo hoặc thử nghiệm ngắn hạn, chưa có ràng buộc nghiệp vụ về persistence.
- Rủi ro nâng cấp và chi phí vận hành adapter custom lớn hơn lợi ích tích hợp backend riêng.

Viết adapter custom phù hợp khi có yêu cầu thật như data residency, hệ lưu trữ độc quyền, chính sách lưu chuẩn hóa, tích hợp hạ tầng sẵn có hoặc đảm bảo vận hành mà adapter hiện tại không đáp ứng. Quyết định dựa trên **contract và SLO**, không chỉ sở thích database.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Triển khai `saveAll` bằng append | Bản trùng tăng và cửa sổ không trim được | Thay snapshot đúng contract |
| `find` trả message không đúng thứ tự | Model hiểu sai tiến trình hội thoại | Lưu position/sequence và validate |
| Trả `List.of()` khi DB timeout | Model trả lời thiếu ngữ cảnh nhưng không báo lỗi | Phân biệt not-found với storage failure |
| Ghi codec chỉ có text nhưng nhận media/tool | Mất nội dung và call ID | Fail-fast hoặc mở rộng codec có test |
| Dùng Java native serialization không version | Khó nâng cấp/khôi phục và có rủi ro | DTO/schema version, whitelist type |
| Hai `saveAll` đồng thời | Lost update | Điều phối theo conversation, version/lock có thiết kế |
| Sử dụng ID chung giữa tenant | Lẫn memory và rò dữ liệu | ID/namespace duy nhất, ACL trước Advisor |
| Test bằng RAM rồi kết luận đã durable | Mất dữ liệu khi restart | Integration test trên backend thật |
| Không xử lý `deleteByConversationId` | Memory còn dù user đã xóa | Xóa đúng ID, cleanup các kho liên quan |
| `findConversationIds` scan toàn hệ thống vô hạn | Chậm, tốn phí hoặc lộ ID | Index, job quản trị và quyền truy cập |
| Gắn cả custom repo và in-memory repo | Spring inject nhầm bean | Cấu hình bean rõ ràng |
| Vừa tự ghi `add` vừa để Advisor ghi | Trùng message | Một nơi sở hữu việc ghi mỗi lượt |
| Cleanup chạy khi stream còn in-flight | History xuất hiện lại sau xóa | Trạng thái DELETING, chặn ghi và đối soát |

## 17. Năm bài thực hành

### Bài A — Hiện thực adapter cho một backend giả lập

1. Viết `ConversationStorage` và `MessageCodec` theo ví dụ.
2. Tạo `CustomChatMemoryRepository` và `FakeConversationStorage`.
3. Ghi/đọc hai conversation độc lập với các message text.
4. Thử `saveAll` lần hai bằng list ngắn hơn và kiểm tra không append.
5. Xóa một conversation, kiểm tra conversation còn lại không thay đổi.

**Tiêu chí đạt:** các contract cơ bản chạy đúng; thiếu ID trả list rỗng, ghi thay snapshot và xóa theo ID.

### Bài B — Thay fake store bằng dịch vụ lưu trữ thật

1. Chọn một backend chưa có adapter phù hợp với dependency hiện tại.
2. Hiện thực `load/replace/delete/listConversationIds` trên client thật.
3. Thiết lập schema/index theo khóa conversation và revision.
4. Ghi message, restart ứng dụng/client, đọc lại và so role/text/thứ tự.
5. Mô phỏng timeout hoặc mất kết nối khi replace; kiểm tra không có snapshot nửa ghi.

**Tiêu chí đạt:** chứng minh durability và atomic replace trong môi trường backend thật, không chỉ in-memory test.

### Bài C — Kiểm thử window và codec phức tạp

1. Cấu hình `MessageWindowChatMemory.maxMessages(4)` trên repository custom.
2. Thêm ba cặp user/assistant theo từng lượt, đọc lại memory.
3. Xác minh các message rời cửa sổ không còn trong snapshot được memory yêu cầu lưu.
4. Thử gửi message có metadata, tool call hoặc media vào text-only codec; ghi nhận lỗi unsupported.
5. Mở rộng codec cho một loại message cần thiết, rồi viết test round-trip trước/sau restart.

**Tiêu chí đạt:** hiểu cửa sổ cắt message, repository thay snapshot và codec không bỏ dữ liệu âm thầm.

### Bài D — Đồng thời, retry và xóa

1. Tạo hai request cùng `conversationId`, cho chúng đọc một snapshot ban đầu.
2. Điều khiển thứ tự ghi để tái hiện lost update.
3. Bổ sung per-conversation coordination hoặc version protocol phù hợp.
4. Thử request xóa khi một lượt model đang chạy; chặn ghi sau `DELETING`.
5. Retry thao tác xóa và lưu, xác minh không xuất hiện dữ liệu đã xóa.

**Tiêu chí đạt:** adapter và tầng ứng dụng cùng đảm bảo snapshot không bị ghi đè ngoài chính sách; không đánh đồng atomic write với atomic conversation.

### Bài E — Quyền riêng tư và kiểm soát chi phí

1. Tạo hai người dùng A/B và gắn owner với hai conversation ở registry backend.
2. Cho B thử đọc/xóa ID của A; kiểm tra từ chối trước khi gọi memory.
3. Ghi một số message dài, đo kích thước snapshot, số lần write và độ trễ.
4. Thử thay `maxMessages` và so chi phí I/O với token prompt.
5. Xóa conversation, xác minh repository và các bản sao ở vector/media/transcript theo policy.

**Tiêu chí đạt:** cô lập đúng dữ liệu giữa người dùng; có metric để đánh giá trade-off và quy trình xóa có thể xác minh.

## 18. Câu hỏi ôn tập

1. Tại sao có thể thay `ChatMemoryRepository` mà không cần thay `ChatClient`?
2. `ChatMemory` và `ChatMemoryRepository` phân chia trách nhiệm thế nào?
3. Bốn method cơ bản của `ChatMemoryRepository` giải quyết những thao tác gì?
4. Vì sao `saveAll` phải thay tập message thay vì append tất cả mỗi lần?
5. Làm thế nào giữ đúng role và thứ tự message khi lưu vào một document store?
6. Vì sao codec text-only nên từ chối tool message/media thay vì bỏ các phần không hiểu?
7. `schemaVersion` và `revision` khác nhau ở mục đích nào?
8. Nếu backend replace nguyên tử, vì sao hai request cùng conversation vẫn có thể lost update?
9. `findByConversationId` nên làm gì khi không có ID và khi backend timeout?
10. Ai chịu trách nhiệm kiểm tra owner/tenant trước khi truyền conversation ID tới Advisor?
11. Thêm custom repository vào Spring Boot cần chú ý điều gì khi starter đã auto-config một repository khác?
12. Vì sao test bằng fake store không đủ để tuyên bố hệ thống durable?
13. Thao tác `ChatMemory.clear(id)` có xóa transcript, tool audit, media và `VectorStore` không?
14. Cần kiểm tra gì khi xóa conversation trong lúc model đang xử lý?
15. Nếu `MessageWindowChatMemory.maxMessages(10)`, điều gì quyết định số token thực tế gửi đến model?
16. Bạn sẽ chọn build adapter custom hay dùng repository được hỗ trợ sẵn theo những tiêu chí nào?

**Ghi nhớ:** custom `ChatMemoryRepository` không chỉ là cầu nối giữa Spring AI và database. Nó là một **hợp đồng dữ liệu**: đọc đúng ID/role/thứ tự, ghi **thay snapshot**, xóa đúng phạm vi, giữ định dạng có version và báo lỗi trung thực. Hãy tách backend client khỏi codec, kiểm thử round-trip và restart trước khi đưa vào `MessageWindowChatMemory` và Advisor; đồng thời thiết kế quyền truy cập, đồng thời, retry, retention và giới hạn chi phí ở tầng ứng dụng. Khi ranh giới giữa `ChatMemoryRepository`, `ChatMemory` và `ChatClient` rõ ràng, bạn có thể tích hợp hệ lưu trữ mới mà không đánh đổi tính đúng đắn và an toàn của ngữ cảnh hội thoại.
