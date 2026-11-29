# saveAll thay thế toàn bộ thông điệp của một hội thoại

> **Chương:** Kho lưu trữ  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** Hiểu và thực hành hợp đồng `ChatMemoryRepository.saveAll` trong Spring AI, phân biệt ghi đè toàn bộ với thêm thông điệp, và bảo vệ tính nhất quán khi nhiều yêu cầu cùng thao tác với bộ nhớ.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích chính xác ý nghĩa của `saveAll(String conversationId, List<Message> messages)`: **thay toàn bộ tập thông điệp đang lưu cho một mã hội thoại** bằng danh sách mới.
2. Phân biệt `ChatMemoryRepository.saveAll`, `ChatMemory.add`, `findByConversationId` và `deleteByConversationId`.
3. Viết ví dụ Java cho thấy tin nhắn cũ bị thay thế, thứ tự của tin nhắn mới được bảo toàn và hội thoại khác không bị ảnh hưởng.
4. Hiểu vì sao `MessageWindowChatMemory` có thể sử dụng `saveAll` để ghi lại cửa sổ hội thoại sau khi tính toán nội dung cần giữ.
5. Nhận diện tình huống **lost update** khi hai luồng đọc rồi cùng ghi đè một cuộc hội thoại.
6. Thiết kế quyền truy cập, lưu trữ bền vững, giới hạn chi phí và kiểm thử phù hợp trước khi dùng thao tác thay thế dữ liệu trong hệ thống thật.

> **Lưu ý phiên bản:** Bài này trình bày API `ChatMemoryRepository` thuộc Spring AI 1.x/2.x vì đó là chủ đề của module. Tài liệu Spring AI ghi nhận `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` cùng các repository liên quan đã **deprecated từ 2.1.0**, dự kiến loại bỏ ở 3.0.0, để chuyển sang **Session Memory**. Khi bắt đầu ứng dụng mới hoặc nâng phiên bản, kiểm tra phiên bản và tài liệu migration trước khi chọn API.

## 2. Bối cảnh: lớp lưu trữ nằm ở đâu?

Spring AI thường tách trách nhiệm quản lý ngữ cảnh hội thoại thành những lớp:

| Lớp | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **ChatClient** | Tạo yêu cầu và gọi mô hình, có thể thông qua Advisor. | `chatClient.prompt().user(...).call()` |
| **Memory Advisor** | Lấy ngữ cảnh trước lời gọi, cập nhật bộ nhớ theo vòng đời ChatClient. | `MessageChatMemoryAdvisor` |
| **ChatMemory** | Quản lý bộ nhớ theo mã hội thoại và chính sách chọn/giữ message. | `MessageWindowChatMemory` |
| **ChatMemoryRepository** | Lưu và tìm tập message thuộc từng mã hội thoại. | `InMemoryChatMemoryRepository`, `JdbcChatMemoryRepository` |
| **Nguồn lưu trữ** | Chứa dữ liệu ở RAM, cơ sở dữ liệu hoặc backend khác. | RAM, JDBC, Redis và các backend được hỗ trợ |

Sơ đồ đơn giản:

~~~mermaid
flowchart TB
    App["Ứng dụng / ChatClient"] --> Advisor["Memory Advisor"]
    Advisor --> Mem["ChatMemory"]
    Mem --> Repo["ChatMemoryRepository"]
    Repo --> Store["RAM / cơ sở dữ liệu"]
    Mem --> Note["Chính sách cửa sổ / chọn thông điệp"]
~~~

Đối với một bộ nhớ theo cửa sổ, ứng dụng có thể gọi `ChatMemory.add` để “thêm hai tin mới”, nhưng phía trong `ChatMemory` có thể **đọc toàn bộ phần bộ nhớ đang giữ, tính danh sách mới và gọi repository.saveAll để thay thế danh sách cũ**. Đó là lý do `saveAll` có tên giống một lệnh lưu nhiều bản ghi, nhưng ý nghĩa phải được hiểu theo **hợp đồng của ChatMemoryRepository**, không suy từ tên.

## 3. Hợp đồng của ChatMemoryRepository

Trong API này, interface thuộc package `org.springframework.ai.chat.memory`. Những phương thức chính có dạng:

~~~java
public interface ChatMemoryRepository {

    List<String> findConversationIds();

    List<Message> findByConversationId(String conversationId);

    void saveAll(String conversationId, List<Message> messages);

    void deleteByConversationId(String conversationId);
}
~~~

Đây là đoạn trình bày chữ ký để học; dùng interface do thư viện Spring AI cung cấp trong dự án, không tự khai báo lại với cùng tên.

### 3.1. Ý nghĩa của saveAll

~~~java
void saveAll(String conversationId, List<Message> messages);
~~~

- **conversationId**: mã định danh cuộc hội thoại cần lưu.
- **messages**: **danh sách đầy đủ mong muốn sau thao tác**, theo thứ tự sử dụng làm ngữ cảnh.
- **Giá trị trả về**: `void`; phương thức không tự trả danh sách vừa lưu.
- **Hậu điều kiện ở mức hợp đồng**: các message cũ của `conversationId` được **thay thế** bằng tập `messages` được chấp nhận bởi repository đó.
- **Phạm vi**: nhắm vào **một** cuộc hội thoại xác định, không chủ định thay thế dữ liệu của các conversation ID khác.

Tài liệu Javadoc của Spring AI diễn đạt trực tiếp: `saveAll` **replaces all the existing messages** for the given conversation ID. Đây là khác biệt quyết định giữa `saveAll` và thao tác thêm lịch sử.

### 3.2. Ví dụ trước và sau

Giả sử repository đang chứa:

~~~text
Conversation A:
  [U1: "Tôi học Spring AI",
   A1: "Bắt đầu với ChatClient",
   U2: "Tiếp theo là gì?",
   A2: "Ta tìm hiểu Advisor"]

Conversation B:
  [U1: "Tôi học PostgreSQL",
   A1: "Ta bắt đầu từ SQL"]
~~~

Khi thực thi:

~~~java
repository.saveAll(
    "A",
    List.of(
        new UserMessage("Tôi chỉ cần phần ChatMemory"),
        new AssistantMessage("Ta bắt đầu từ ChatMemoryRepository")
    )
);
~~~

Trạng thái mong đợi:

~~~text
Conversation A:
  [U3: "Tôi chỉ cần phần ChatMemory",
   A3: "Ta bắt đầu từ ChatMemoryRepository"]

Conversation B:
  [U1: "Tôi học PostgreSQL",
   A1: "Ta bắt đầu từ SQL"]
~~~

**U1, A1, U2, A2 của A không còn trong tập message của A mà repository cung cấp**. Chúng không được tự động nối tiếp vào cuối danh sách mới. Dữ liệu B không thay đổi do thao tác nhắm vào A.

| Thao tác | Dữ liệu A trước | Dữ liệu A sau |
| --- | --- | --- |
| `saveAll("A", [U3, A3])` | `[U1, A1, U2, A2]` | `[U3, A3]` |
| Gọi lại cùng `saveAll("A", [U3, A3])` | `[U3, A3]` | `[U3, A3]` |
| `saveAll("A", [U4])` | `[U3, A3]` | `[U4]` |
| `deleteByConversationId("A")` | `[U4]` | Không còn lịch sử A |

Gọi lặp với **cùng một snapshot** thường mang lại cùng trạng thái nội dung cho hội thoại; nhưng điều đó không phải bảo đảm tính nguyên tử với yêu cầu đồng thời, không bảo đảm metadata phụ trợ như timestamp luôn bất biến, và cũng không tự tạo cơ chế chống retry ở mức nghiệp vụ.

### 3.3. saveAll khác add và delete như thế nào?

| API | Tầng | Ý nghĩa |
| --- | --- | --- |
| `repository.saveAll(id, messages)` | **ChatMemoryRepository** | **Thay thế** toàn bộ danh sách message đang lưu cho `id`. |
| `repository.findByConversationId(id)` | **ChatMemoryRepository** | Đọc danh sách message đang lưu của `id`. |
| `repository.deleteByConversationId(id)` | **ChatMemoryRepository** | Xóa cuộc hội thoại thuộc `id` ở tầng repository. |
| `memory.add(id, messages)` | **ChatMemory** | Thêm message mới **theo chính sách bộ nhớ**; triển khai có thể thực hiện read–process–saveAll. |
| `memory.get(id)` | **ChatMemory** | Lấy message mà chính sách bộ nhớ trả về. |
| `memory.clear(id)` | **ChatMemory** | Xóa bộ nhớ theo mã hội thoại. |

**Không có phương thức `repository.add(...)` phổ quát trong hợp đồng ChatMemoryRepository kể trên.** Nếu mục tiêu là duy trì bộ nhớ cho một lượt chat, dùng `ChatMemory.add` hoặc Memory Advisor thường rõ nghĩa hơn. Dùng `saveAll` trực tiếp khi cần chủ động thay thế snapshot có kiểm soát, ví dụ phục hồi hoặc chuẩn hóa một trạng thái bộ nhớ cụ thể.

## 4. Thực hành 1: ghi snapshot A, thay thế A, giữ nguyên B

Ví dụ sau sử dụng `InMemoryChatMemoryRepository`, cho phép quan sát hành vi mà **không cần gọi LLM**, không yêu cầu API key hoặc database.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class SaveAllReplacementDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        String alice = "student-alice-01";
        String bob = "student-bob-01";

        // Snapshot đầu tiên của hai cuộc hội thoại.
        repository.saveAll(alice, List.of(
                new UserMessage("Tôi học Java 21"),
                new AssistantMessage("Ta sẽ dùng Java 21")
        ));

        repository.saveAll(bob, List.of(
                new UserMessage("Tôi học Python"),
                new AssistantMessage("Ta sẽ dùng Python")
        ));

        // Cập nhật A bằng snapshot hoàn toàn mới:
        // đây là REPLACE, không phải APPEND.
        repository.saveAll(alice, List.of(
                new UserMessage("Tôi chuyển sang Kotlin"),
                new AssistantMessage("Ta sẽ dùng Kotlin")
        ));

        List<Message> aliceMessages =
                repository.findByConversationId(alice);

        List<Message> bobMessages =
                repository.findByConversationId(bob);

        System.out.println("Alice: " + aliceMessages.size());
        for (Message message : aliceMessages) {
            System.out.println(
                    message.getMessageType()
                    + ": "
                    + message.getText());
        }

        System.out.println("Bob: " + bobMessages.size());
    }
}
~~~

Kết quả kỳ vọng về nội dung:

~~~text
Alice: 2
USER: Tôi chuyển sang Kotlin
ASSISTANT: Ta sẽ dùng Kotlin
Bob: 2
~~~

Tùy kiểu biểu diễn `MessageType`, phần nhãn có thể được in khác đôi chút, nhưng **Alice không còn các message “Java 21”** trong kết quả `findByConversationId(alice)`. Danh sách của Bob vẫn có hai message ban đầu.

Điều cần tự quan sát khi chạy ví dụ:

1. Danh sách mới thay thế toàn bộ danh sách cũ của A, **kể cả khi số message mới nhỏ hơn**.
2. Thứ tự message được đọc cần phù hợp thứ tự đã lưu; không tự đảo câu hỏi và câu trả lời.
3. Hai conversation ID là hai phạm vi dữ liệu độc lập khi triển khai repository đúng hợp đồng.
4. Không có lệnh nào tương tác với `ChatModel`; đây thuần túy là hoạt động lưu trữ.

### 4.1. Vì sao phải truyền danh sách đầy đủ?

Một lỗi phổ biến:

~~~java
// SAI nếu bạn muốn giữ lại lịch sử cũ:
repository.saveAll(
        conversationId,
        List.of(new UserMessage("Tin nhắn mới")));
~~~

Tập dữ liệu sau lời gọi chỉ gồm tin nhắn mới (theo hành vi thay thế của repository). Lịch sử đã có trước đó bị thay thế.

Nếu bạn thực sự muốn tạo snapshot mới bằng lịch sử cũ cộng thêm một message, phải **xây dựng danh sách đầy đủ** trước khi gọi:

~~~java
List<Message> snapshot =
        new ArrayList<>(
                repository.findByConversationId(conversationId));

snapshot.add(new UserMessage("Tin nhắn mới"));

repository.saveAll(conversationId, snapshot);
~~~

Mã trên minh họa ý nghĩa của `saveAll`; cần thêm `import java.util.ArrayList;`. **Đừng dùng trực tiếp mẫu read–append–saveAll này như giải pháp đồng thời cho sản phẩm**: hai yêu cầu có thể đọc cùng snapshot cũ rồi thay thế lẫn nhau, gây mất message.

Nếu mục tiêu là thêm thông điệp theo chính sách bộ nhớ, dùng `ChatMemory.add`. Nếu mục tiêu là **giữ toàn bộ lịch sử pháp lý hoặc lịch sử thao tác bất biến**, nên thiết kế một kho append-only độc lập để lưu sự kiện, vì cửa sổ bộ nhớ có thể chủ động loại bỏ message cũ.

## 5. Vì sao MessageWindowChatMemory gọi saveAll?

Hãy xem vòng đời logic của `MessageWindowChatMemory.add(id, newMessages)`:

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng / Memory Advisor
    participant Mem as MessageWindowChatMemory
    participant Repo as ChatMemoryRepository

    App->>Mem: add(conversationId, newMessages)
    Mem->>Repo: findByConversationId(conversationId)
    Repo-->>Mem: oldMessages
    Note over Mem: Kết hợp lịch sử cũ + thông điệp mới
    Note over Mem: Áp dụng cửa sổ và chính sách loại bỏ
    Mem->>Repo: saveAll(conversationId, processedMessages)
    Repo-->>Mem: Đã lưu snapshot mới
    Mem-->>App: Hoàn tất
~~~

Bước `process` quan trọng. `MessageWindowChatMemory` cần tính toán cả danh sách phải được giữ sau khi thêm thông điệp mới, có thể loại bỏ message cũ. Sau đó nó **ghi đè** bằng `saveAll` để repository phản ánh đúng cửa sổ đã tính.

Có thể hình dung bằng mã giả:

~~~java
// MÃ GIẢ minh họa luồng xử lý, không phải mã nguồn đầy đủ:
List<Message> oldMessages =
        repository.findByConversationId(conversationId);

List<Message> newSnapshot =
        applyWindowPolicy(oldMessages, newMessages, maxMessages);

repository.saveAll(conversationId, newSnapshot);
~~~

`applyWindowPolicy` ở đây là **tên minh họa**, không phải API public cần gọi.

### 5.1. Ví dụ cửa sổ

Giả sử có ba lượt trao đổi, mỗi lượt gồm một `UserMessage` và một `AssistantMessage`:

~~~text
Cửa sổ trước khi thêm:
  U1: "Tôi học Java"
  A1: "Tốt, ta bắt đầu"
  U2: "Memory là gì?"
  A2: "Memory giữ ngữ cảnh"

Lượt mới:
  U3: "Repository dùng để làm gì?"
  A3: "Nó lưu trữ message"
~~~

Nếu chính sách chọn **4 message gần nhất** và các message tạo thành lượt hoàn chỉnh, snapshot sau xử lý có thể là:

~~~text
  U2: "Memory là gì?"
  A2: "Memory giữ ngữ cảnh"
  U3: "Repository dùng để làm gì?"
  A3: "Nó lưu trữ message"
~~~

`saveAll` lưu đúng snapshot này, khiến U1/A1 không còn thuộc phần ngữ cảnh được `MessageWindowChatMemory` giữ.

**Chi tiết theo phiên bản:** Spring AI có quy tắc giữ `SystemMessage` và tránh cắt ngang lượt hội thoại khi áp dụng cửa sổ ở các phiên bản mới. Vì vậy, `maxMessages(4)` không có nghĩa **luôn** lưu chính xác hai lượt gần nhất trong mọi cuộc hội thoại phức tạp; tool call, message hệ thống và ranh giới lượt có thể khiến số lượng thực tế khác. Bài này minh họa trường hợp đơn giản để hiểu quan hệ giữa chính sách cửa sổ và ghi đè snapshot.

### 5.2. saveAll không thay bộ lọc cửa sổ

`ChatMemoryRepository` chịu trách nhiệm lưu snapshot được chuyển vào; nó không mặc nhiên là nơi quyết định nên giữ bao nhiêu message hoặc có phải tóm tắt nội dung hay không.

Thay đổi `maxMessages`, chính sách loại bỏ hay bộ lọc lịch sử thuộc trách nhiệm của lớp `ChatMemory` hoặc logic ứng dụng. Thay `InMemoryChatMemoryRepository` bằng JDBC chỉ đổi **cơ chế lưu trữ**, không tự làm tăng cửa sổ hoặc giữ toàn bộ hội thoại mãi mãi.

## 6. Thực hành 2: dùng ChatMemory.add và quan sát repository

Ví dụ tiếp theo cho thấy lời gọi `add` có thể dẫn đến việc thay thế snapshot trong repository mà ứng dụng không trực tiếp gọi `saveAll`.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class MemoryWindowDemo {

    public static void main(String[] args) {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(4)
                .build();

        String id = "student-01";

        memory.add(id, List.of(
                new UserMessage("Tôi học Java"),
                new AssistantMessage("Ta dùng Java")
        ));

        memory.add(id, List.of(
                new UserMessage("Tôi muốn học Spring AI"),
                new AssistantMessage("Ta bắt đầu từ ChatClient")
        ));

        memory.add(id, List.of(
                new UserMessage("Tiếp theo là Memory?"),
                new AssistantMessage("Đúng, hãy học ChatMemory")
        ));

        List<Message> current =
                repository.findByConversationId(id);

        System.out.println("Messages retained: " + current.size());
        current.forEach(message ->
                System.out.println(message.getText()));
    }
}
~~~

Với các lượt đơn giản và cửa sổ 4 message, ví dụ có thể giữ bốn message của hai lượt sau, loại bỏ lượt “Tôi học Java”. `ChatMemory.get(id)` cũng có thể dùng để xem phần bộ nhớ đang được quản lý.

**Phân biệt vai trò:**

- `memory.add(id, ...)` thể hiện ý định **thêm message mới vào bộ nhớ**. Nó chịu trách nhiệm chính sách cửa sổ.
- `repository.saveAll(id, snapshot)` thể hiện ý định **thay toàn bộ snapshot đã lưu**. Nó thực thi hợp đồng ở lớp lưu trữ.

Không nên gọi trực tiếp `saveAll` chỉ để “thêm một câu chat” nếu bạn đã dùng một `ChatMemory` hoặc Memory Advisor quản lý cùng hội thoại.

## 7. Danh sách rỗng và xóa hội thoại

Một câu hỏi hay gặp: 

~~~java
repository.saveAll(conversationId, List.of());
~~~

Theo ý nghĩa thay thế, đây là một **snapshot không có message**. Nhưng thao tác ghi danh sách rỗng **không đồng nghĩa về mọi mặt** với:

~~~java
repository.deleteByConversationId(conversationId);
~~~

Khác biệt có thể nằm ở việc repository còn giữ một bản ghi/khóa hội thoại rỗng, kết quả của `findConversationIds()`, metadata, sự kiện audit hoặc cách xử lý transaction. Vì vậy:

- Muốn thay nội dung của một hội thoại bằng một snapshot rỗng: xem hành vi của triển khai `saveAll` cụ thể trước khi dùng.
- Muốn **xóa cuộc hội thoại** ở tầng repository: sử dụng `deleteByConversationId`.
- Muốn xóa qua abstraction `ChatMemory`: dùng `memory.clear(conversationId)`; với `MessageWindowChatMemory`, hành vi này ủy quyền việc xóa sang repository.
- Muốn xóa dữ liệu người dùng theo chính sách quyền riêng tư: cần xử lý thêm bản sao lưu, log, chỉ mục Vector Store, lịch sử nghiệp vụ và các hệ thống ngoài repository nếu chúng có lưu dữ liệu liên quan.

Đừng thử nghiệm xóa trên dữ liệu thật. Trong môi trường bài học, nên sử dụng dữ liệu giả và repository in-memory.

## 8. Lưu trữ bền vững: các repository có cùng hợp đồng nhưng khác thực thi

Về mặt API, `saveAll` có cùng ý nghĩa thay thế. Về chi tiết thực hiện, từng repository có thể khác nhau.

| Backend | Đặc điểm cần hiểu | Lưu ý khi dùng saveAll |
| --- | --- | --- |
| **InMemoryChatMemoryRepository** | Lưu trong bộ nhớ của tiến trình, thuận tiện cho demo. | Dữ liệu mất khi restart; không đại diện cho transaction đa tiến trình. |
| **JdbcChatMemoryRepository** | Lưu message trong cơ sở dữ liệu quan hệ; có thứ tự message theo cột lưu trữ. | Cần schema/migration phù hợp; xem transaction, metadata, các kiểu message được hỗ trợ. |
| **Redis/Mongo/Neo4j/Cassandra** khi phiên bản và starter hỗ trợ | Đặc tính lưu trữ, thời hạn sống và chỉ mục khác nhau. | Xác minh giới hạn và cách triển khai replacement, loại message, atomicity, TTL, nhất quán. |
| **Repository tự triển khai** | Do ứng dụng tự quyết định cách lưu/truy xuất. | Bắt buộc duy trì hợp đồng thay thế, cách ly theo ID và thử nghiệm đồng thời. |

Ví dụ khi dùng JDBC: thao tác cập nhật có thể yêu cầu xóa các bản ghi cũ của ID rồi ghi các bản ghi mới theo thứ tự. **Không suy ra rằng mọi hệ quản trị và cấu hình đều có transaction bảo đảm nguyên tử chỉ từ chữ ký `void saveAll(...)`.** Phải kiểm tra triển khai và cấu hình giao dịch thực tế.

Một số repository/phiên bản của Spring AI có **giới hạn với message chứa tool calls** hoặc `ToolResponseMessage`, có thể lọc chúng khi lưu. Nếu sản phẩm cần lịch sử chính xác của vòng gọi công cụ, hãy kiểm tra tài liệu của backend và cân nhắc Session Memory. Không nên giả định `saveAll` ghi được mọi loại `Message` theo cùng một cách trên mọi repository.

### 8.1. Điểm lưu ý về timestamp và thứ tự

Với `JdbcChatMemoryRepository` trong các phiên bản Spring AI 2.x, tài liệu nêu cơ chế giữ thứ tự oldest-to-newest bằng `sequence_id` và metadata timestamp cho từng message. Các hệ lưu trữ khác có thể dùng cơ chế tương đương nhưng không nhất thiết giống nhau.

Để tái tạo ngữ cảnh đúng, **thứ tự message phải được giữ**, đặc biệt khi có nhiều lời gọi user/assistant hoặc tool. Nếu ứng dụng dựng snapshot mới, hãy tránh biến danh sách đã được sắp thứ tự thành một tập không bảo đảm thứ tự, và kiểm tra metadata quan trọng có được bảo toàn trong quá trình ghi/đọc hay không.

## 9. Tính nhất quán: saveAll dễ gây mất cập nhật khi có hai yêu cầu song song

Đây là rủi ro quan trọng của thao tác thay thế snapshot.

Giả sử repository đang lưu:

~~~text
T0: [U1, A1]
~~~

Hai request độc lập cùng thao tác trên ID `lesson-17`:

~~~mermaid
sequenceDiagram
    participant X as Request X
    participant Repo as ChatMemoryRepository
    participant Y as Request Y

    X->>Repo: findByConversationId(id)
    Repo-->>X: [U1, A1]
    Y->>Repo: findByConversationId(id)
    Repo-->>Y: [U1, A1]
    Note over X: Tạo [U1, A1, U2, A2]
    Note over Y: Tạo [U1, A1, U3, A3]
    X->>Repo: saveAll(id, [U1, A1, U2, A2])
    Y->>Repo: saveAll(id, [U1, A1, U3, A3])
    Note over Repo: Trạng thái cuối: [U1, A1, U3, A3]
    Note over Repo: U2/A2 bị mất khỏi snapshot hiện tại
~~~

Đây là tình huống **lost update**: lần save thứ hai thay thế snapshot của lần save thứ nhất vì nó được tính từ bản đọc cũ.

**Dù một repository dùng cấu trúc dữ liệu an toàn giữa các thread, điều đó không chứng minh toàn bộ chuỗi đọc → xử lý → ghi là nguyên tử.** Tương tự, một DB transaction chỉ bao từng câu lệnh chưa tự giải quyết xung đột giữa hai snapshot đã được tính từ cùng một phiên bản cũ.

### 9.1. Một số chiến lược

1. **Tuần tự hóa theo conversation ID:** mọi lượt của cùng hội thoại được đưa vào một hàng đợi/lock logic; các hội thoại khác vẫn có thể xử lý song song. Trong hệ nhiều instance cần một cơ chế phối hợp trên phạm vi hệ thống, không chỉ `synchronized` của một JVM.
2. **Optimistic locking / versioning:** lưu số phiên bản của snapshot, chỉ chấp nhận ghi khi version hiện tại bằng version đã đọc; nếu xung đột, đọc lại và xác định cách gộp hoặc thử lại. `ChatMemoryRepository.saveAll` thông thường **không có tham số version**; muốn làm vậy cần lớp lưu trữ/logic riêng.
3. **Giao dịch và kiểm soát khóa ở database:** dùng khả năng transaction/lock phù hợp với schema và trường hợp triển khai.
4. **Event log append-only làm nguồn chuẩn:** ghi từng lượt dưới dạng sự kiện có ID duy nhất; phần ChatMemory là cửa sổ suy ra từ log. Cách này hỗ trợ truy vết, tái tạo và chống ghi trùng khi retry.

Đối với dịch vụ chỉ xử lý một hội thoại tuần tự, `saveAll` đơn giản có thể đủ. Đối với ứng dụng nhiều người dùng có khả năng gửi câu hỏi liên tiếp hoặc retry tự động, cần quyết định rõ chiến lược trước khi dựa vào trạng thái cuối.

### 9.2. Retry, duplicate và các thao tác nhạy cảm

`saveAll` với cùng danh sách có tính “ghi trạng thái mong muốn” nên thuận tiện cho việc lặp lại cùng snapshot. Tuy nhiên, nếu một tiến trình khác ghi message mới giữa hai lần thử, việc retry snapshot cũ vẫn có thể **ghi đè dữ liệu mới**. Hãy gắn idempotency key và phiên bản dữ liệu khi workflow có retry quan trọng.

Với thao tác phục hồi, xóa, compact hoặc thay snapshot hàng loạt, nên kiểm tra:

- Conversation ID đúng và thuộc tenant/người dùng được phép.
- Snapshot mới đã được dựng đủ, đúng thứ tự và hợp lệ.
- Có chính sách backup/khôi phục khi dữ liệu có giá trị.
- Có khóa hoặc điều kiện version để tránh ghi chồng các lượt đang hoạt động.
- Có quan sát lỗi mà không làm lộ nội dung người dùng.

## 10. saveAll trong ChatClient và Memory Advisor

Khi dùng `MessageChatMemoryAdvisor`, ứng dụng thường **không cần tự gọi `saveAll`**. Advisor đọc lịch sử qua `ChatMemory` và cập nhật bộ nhớ theo quá trình gọi ChatClient. Nếu `ChatMemory` là `MessageWindowChatMemory`, luồng `add` bên dưới có thể kết thúc bằng `repository.saveAll`.

Ví dụ cấu hình một ChatClient cho Spring Boot (đã có ChatModel được cấu hình):

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantMemoryConfig {

    @Bean
    ChatMemoryRepository repository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder,
                          ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();
    }
}
~~~

Gọi với conversation ID nhất quán:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;

public class CourseAssistant {

    private final ChatClient chatClient;

    public CourseAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        // Thực tế: phải kiểm tra người dùng có quyền
        // với conversationId trước khi gọi ChatClient.
        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .call()
                .content();
    }
}
~~~

**Không tự động gọi `repository.saveAll` lần nữa sau mỗi `chatClient.call()` nếu Memory Advisor đã quản lý bộ nhớ**. Việc đó có thể ghi đè snapshot mới bằng một danh sách cũ hoặc trùng quy trình ghi.

Khi xử lý `stream()`, phản hồi có thể kết thúc bình thường, lỗi hoặc bị hủy. Thời điểm Advisor lưu message phụ thuộc triển khai/phiên bản; không được giả định bộ nhớ luôn có nội dung hoàn chỉnh nếu người dùng ngắt luồng giữa chừng. Điều này đặc biệt cần quan tâm nếu có cơ chế saveAll/retry ở tầng lưu trữ.

## 11. Bộ nhớ hội thoại, lịch sử đầy đủ và Vector Store

Ba khái niệm sau phục vụ các nhu cầu khác nhau:

| Nhu cầu | Cách tổ chức thường phù hợp |
| --- | --- |
| Giữ một phần hội thoại gần đây để mô hình hiểu ngữ cảnh | `ChatMemory` có cửa sổ, kết hợp Memory Advisor và repository. |
| Bảo toàn tất cả lượt trao đổi để audit, lịch sử giao diện hoặc khôi phục | Một hệ lưu lịch sử đầy đủ, tách khỏi chính sách eviction của ChatMemory. |
| Nhắc lại các chi tiết liên quan trong lịch sử dài bằng nghĩa gần đúng | Vector Store/embedding và bộ lọc truy xuất phù hợp. |

`repository.saveAll` **chỉ thay thế các message trong repository đang thao tác**. Nó không tự động làm mới embedding, xóa các vector tương ứng, sửa lịch sử nghiệp vụ độc lập hay đồng bộ bộ nhớ cache của các hệ khác.

Ví dụ, người học ban đầu chọn Java 17 rồi sau đó chọn Java 21. Sau khi cửa sổ ChatMemory bị thay bằng snapshot mới, dữ liệu “Java 17” có thể **vẫn còn trong Vector Store** nếu trước đó đã lập chỉ mục và không có chính sách cập nhật/xóa. Khi truy xuất, có thể xuất hiện thông tin mâu thuẫn. Thiết kế cần có thời điểm cập nhật, trạng thái phiên bản, lọc quyền, ưu tiên thông tin mới và quy trình đồng bộ khi xóa.

Về chi phí, bản thân `saveAll` không sinh token đầu ra từ LLM, nhưng có chi phí ghi lưu trữ, chuyển/serialize danh sách và có thể ghi lại nhiều message mỗi lần. Token và độ trễ mô hình phát sinh khi lịch sử hoặc tài liệu truy xuất được đưa vào prompt. Cửa sổ giới hạn **số message** không trực tiếp giới hạn **số token**.

## 12. Bảo mật, quyền riêng tư và kiểm soát dữ liệu

Thay thế toàn bộ hội thoại là thao tác mạnh. Cần xử lý như một phép ghi nhạy cảm:

### 12.1. Xác thực và phân quyền theo conversation ID

Không nhận trực tiếp một ID từ trình duyệt rồi gọi:

~~~java
repository.saveAll(userProvidedConversationId, messages);
~~~

nếu chưa kiểm tra người dùng có quyền sửa cuộc hội thoại đó.

Dòng chảy an toàn hơn:

~~~mermaid
flowchart TD
    Req["Yêu cầu thay đổi bộ nhớ"] --> Auth["Xác thực user / tenant"]
    Auth --> Owner{"Có quyền sửa hội thoại?"}
    Owner -->|Không| Reject["Từ chối, không gọi saveAll"]
    Owner -->|Có| Validate["Kiểm tra conversation ID + snapshot"]
    Validate --> Version["Kiểm tra phiên bản / thứ tự ghi nếu cần"]
    Version --> Save["repository.saveAll(verifiedId, messages)"]
    Save --> Read["Kiểm tra trạng thái / ghi metric phù hợp"]
~~~

Mã hội thoại duy nhất hoặc khó đoán là cần thiết nhưng **không thay cho phân quyền**. Trong môi trường nhiều tenant, repository thông thường chỉ có `conversationId`, nên ứng dụng phải xác nhận ánh xạ ID ↔ user/tenant bằng nguồn dữ liệu có thẩm quyền.

### 12.2. Tính toàn vẹn và giới hạn dữ liệu

Trước khi thay snapshot:

- Kiểm tra `conversationId` hợp lệ, không null/rỗng và thuộc phạm vi cho phép.
- Kiểm tra danh sách message và các phần tử, tránh null hoặc kiểu không được backend hỗ trợ.
- Bảo toàn thứ tự, vai trò `SYSTEM`/`USER`/`ASSISTANT`/`TOOL` tương ứng với nghiệp vụ.
- Áp dụng giới hạn kích thước, retention và giới hạn token ở tầng đưa dữ liệu vào prompt.
- Xác định riêng cách đối xử với system message hoặc tool data; không để dữ liệu từ người dùng được tự nâng thành chỉ thị hệ thống.

### 12.3. Không log nguyên văn lịch sử

Nội dung trong `List<Message>` có thể chứa tên, thông tin học tập, thông tin nội bộ hoặc dữ liệu cá nhân. Khi cần quan sát, ưu tiên các metric như:

~~~text
conversation_id_hash=...    replacement_message_count=12
repository=jdbc              duration_ms=18
result=success               version=42
~~~

Các giá trị chỉ là ví dụ về dạng log; phải tránh để hash/ID có thể trở thành con đường truy xuất dữ liệu vượt quyền. Không ghi toàn bộ prompt, token bí mật hoặc nội dung riêng tư vào log chỉ để chứng minh `saveAll` hoạt động.

## 13. Kiểm thử hợp đồng thay thế bằng JUnit

Một kiểm thử cấp đơn vị với repository in-memory có thể xác nhận ba điều cốt lõi: **thay toàn bộ**, **giữ thứ tự**, **không làm ảnh hưởng hội thoại khác**.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class ChatMemoryRepositorySaveAllTest {

    @Test
    void saveAllReplacesOnlyTheSelectedConversation() {
        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        repository.saveAll("alice", List.of(
                new UserMessage("Java 17"),
                new AssistantMessage("Đã nhớ Java 17"),
                new UserMessage("Giải thích Advisor")
        ));

        repository.saveAll("bob", List.of(
                new UserMessage("Python")
        ));

        // Snapshot mới của Alice chỉ gồm hai message.
        repository.saveAll("alice", List.of(
                new UserMessage("Java 21"),
                new AssistantMessage("Đã nhớ Java 21")
        ));

        List<Message> alice =
                repository.findByConversationId("alice");

        List<Message> bob =
                repository.findByConversationId("bob");

        assertEquals(2, alice.size());
        assertEquals("Java 21", alice.get(0).getText());
        assertEquals("Đã nhớ Java 21", alice.get(1).getText());

        assertEquals(1, bob.size());
        assertEquals("Python", bob.get(0).getText());
    }
}
~~~

Đây là **mã kiểm thử minh họa** cho API được trình bày. Không được coi kiểm thử một repository in-memory là bằng chứng về transaction, tương thích tool message hoặc tính bền vững của JDBC/Redis.

Nếu xây dựng repository riêng hoặc triển khai production, cần bổ sung các loại kiểm thử:

| Tình huống | Điều phải xác minh |
| --- | --- |
| Lưu hai snapshot liên tiếp cho cùng ID | Chỉ snapshot sau cùng được đọc về trong luồng tuần tự. |
| Hai ID khác nhau | Không trộn message hoặc metadata giữa hai hội thoại. |
| Danh sách rỗng và xóa | Hành vi của `saveAll(id, List.of())` và `deleteByConversationId(id)`, bao gồm `findConversationIds`. |
| Khởi động lại | Repository bền vững có đọc lại dữ liệu đúng không? |
| Tool/system message | Loại message và metadata có giữ đúng theo backend không? |
| Hai yêu cầu đồng thời | Có lost update hoặc thứ tự không xác định không? |
| Sự cố giữa chừng | Có snapshot dở dang hay rollback theo thiết kế không? |
| Phân quyền tenant | Không thể thay nội dung của hội thoại không thuộc quyền truy cập. |

Theo phạm vi **STEP 4**, bài này mới soạn nội dung và ví dụ. Việc biên dịch, chạy test trên dự án cụ thể và vòng QA học thuật được xử lý ở bước chuyên trách tiếp theo.

## 14. Sai lầm thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Mỗi lần gửi message mới thì mất hết lịch sử cũ | Gọi `saveAll(id, List.of(newMessage))` và tưởng nó append. | Dùng `ChatMemory.add` hoặc dựng snapshot đầy đủ một cách có kiểm soát. |
| Sau khi tăng maxMessages vẫn không thấy các message đã bị loại | Cửa sổ trước đó đã ghi đè repository bằng snapshot rút gọn. | Thiết kế kho lịch sử dài hạn riêng nếu phải phục hồi dữ liệu cũ. |
| Lượt hỏi–đáp biến mất khi nhắn đồng thời | Hai luồng cùng đọc snapshot cũ rồi `saveAll` đè nhau. | Tuần tự hóa theo conversation ID hoặc dùng version/transaction phù hợp. |
| Không tìm được lịch sử sau restart | Dùng `InMemoryChatMemoryRepository`. | Chuyển sang repository bền vững, kiểm tra migration và schema. |
| `saveAll` thành công nhưng thiếu tool messages | Backend/phiên bản lọc hoặc không hỗ trợ các loại message đó. | Kiểm tra hỗ trợ của repository và lựa chọn Session Memory khi phù hợp. |
| Xóa `ChatMemory` nhưng thông tin cũ vẫn truy xuất qua Vector Store | Các kho dữ liệu độc lập chưa được đồng bộ. | Thiết kế xóa và cập nhật trên từng kho. |
| Người dùng A có thể thay bộ nhớ B | Backend nhận ID từ client mà không kiểm tra quyền. | Phân quyền bằng user/tenant trước khi gọi repository. |
| Thấy khác biệt giữa `saveAll(id, [])` và delete | Cách triển khai danh sách rỗng/khóa hội thoại khác nhau. | Dùng API xóa khi muốn xóa hội thoại; kiểm thử backend cụ thể. |
| Token tăng dù cửa sổ giới hạn số message | Một message rất dài hoặc ngữ cảnh RAG được chèn thêm. | Giới hạn token thực tế và lọc/trích ngữ cảnh trước khi gọi mô hình. |

## 15. Bài thực hành: thay snapshot bộ nhớ có kiểm soát

**Bối cảnh:** một trợ lý học Spring AI lưu ngữ cảnh của các buổi học. Người học A chuyển sang chương mới và muốn thay bộ nhớ hiện hành bằng hai message khởi tạo của chương. Người học B vẫn đang ở chương cũ.

### Yêu cầu

1. Tạo `InMemoryChatMemoryRepository` và hai conversation ID riêng cho A, B.
2. Dùng `saveAll` tạo ít nhất ba message cho A và hai message cho B; đọc bằng `findByConversationId`.
3. Dùng `saveAll` thay A bằng đúng hai message của chương mới, rồi xác nhận toàn bộ message cũ của A không còn trong snapshot trả về, B không thay đổi.
4. Gọi `saveAll` với cùng snapshot thêm lần nữa và quan sát dữ liệu nội dung; giải thích vì sao phép thay snapshot lặp vẫn có thể gây vấn đề nếu có luồng khác ghi xen giữa.
5. Tạo `MessageWindowChatMemory` với cửa sổ nhỏ và thêm từng lượt bằng `memory.add`; so sánh việc **thêm theo chính sách** với **thay thế trực tiếp**.
6. Giả lập hai yêu cầu cùng ID đọc một snapshot rồi lần lượt save hai snapshot khác nhau. Chỉ ra lịch sử đã bị mất và đề xuất một cách quản lý thứ tự.
7. Nêu chính sách kiểm tra quyền của user/tenant trước khi thay dữ liệu; kiểm tra riêng trường hợp danh sách rỗng và xóa hội thoại trên backend đã chọn.

### Tiêu chí hoàn thành

Người học đạt khi có thể giải thích và chứng minh bằng dữ liệu trả từ repository rằng:

- `saveAll` mang **ngữ nghĩa replace**, không phải append.
- Một lệnh ghi chỉ nhắm vào conversation ID đã chỉ định.
- `MessageWindowChatMemory` có thể dùng `saveAll` để ghi lại cửa sổ đã xử lý.
- Thay snapshot không tự bảo đảm an toàn khi có hai luồng cùng đọc–ghi hoặc khi retry.
- Lưu trữ bộ nhớ cho prompt phải được phân biệt với kho lịch sử đầy đủ, Vector Store và dữ liệu nghiệp vụ chuẩn.

## 16. Câu hỏi tự kiểm tra

**1. `saveAll("A", [M3])` có giữ lại M1 và M2 cũ của A không?**

Không. Trong hợp đồng `ChatMemoryRepository`, danh sách mới **thay thế** toàn bộ message cũ của A. Nếu muốn giữ M1/M2, chúng phải thuộc snapshot được lưu hoặc được quản lý bằng cơ chế thêm phù hợp.

**2. Vì sao `ChatMemory.add` có thể làm repository chạy `saveAll`?**

Vì một triển khai như `MessageWindowChatMemory` cần đọc lịch sử, bổ sung message mới, áp dụng chính sách cửa sổ và ghi lại **toàn bộ phần còn giữ**.

**3. Có thể dùng `saveAll` trực tiếp để append cho từng lượt chat không?**

Không theo đúng nghĩa append. Phải có snapshot đầy đủ mới giữ được lịch sử, và cách read–modify–save dễ bị lost update khi có yêu cầu đồng thời. Khi dùng ChatMemory/Advisor, nên để lớp đó quản lý hành vi thêm.

**4. `saveAll(id, List.of())` có luôn tương đương `deleteByConversationId(id)` không?**

Không nên giả định. Cần kiểm tra tác động lên khóa hội thoại, danh sách ID và metadata của repository cụ thể. Nếu mục tiêu là xóa hội thoại, ưu tiên API delete.

**5. Vì sao `maxMessages` không phải giới hạn token?**

Vì message là đơn vị dữ liệu hội thoại, còn token phụ thuộc độ dài và cách mã hóa nội dung. Một message có thể tốn rất nhiều token.

**6. Một thao tác `saveAll` an toàn với thread có bảo đảm hai lượt chat song song không mất dữ liệu không?**

Không. Tính an toàn của **một phép ghi** khác với tính nguyên tử của **cả chuỗi đọc–xử lý–ghi**. Cần cơ chế tuần tự, version hoặc giao dịch tương ứng.

**7. `saveAll` có xóa lịch sử cùng nội dung đã lưu trong Vector Store không?**

Không. Vector Store và các kho lịch sử độc lập có vòng đời riêng, phải được đồng bộ theo chính sách của ứng dụng.

**8. Dùng Spring AI 2.1 trở lên có điều gì cần kiểm tra?**

API ChatMemory/ChatMemoryRepository đã deprecated từ 2.1.0, dự kiến loại bỏ ở 3.0.0. Cần xem Session Memory và tài liệu migration cho ứng dụng mới hoặc khi nâng cấp.

## 17. Tóm tắt kiến thức

`ChatMemoryRepository.saveAll(conversationId, messages)` nghĩa là **“hãy lưu danh sách message này làm trạng thái đầy đủ hiện tại của hội thoại được chỉ định”**. Nó là thao tác **thay thế snapshot** ở lớp lưu trữ, không phải thao tác thêm một hoặc nhiều tin nhắn vào cuối hội thoại.

Nhờ hợp đồng này, `MessageWindowChatMemory` có thể ghi lại một cửa sổ ngữ cảnh đã qua xử lý. Nhưng khi ứng dụng tự gọi `saveAll`, cần đặc biệt chú ý quyền truy cập conversation ID, loại và thứ tự message, tính bền vững, mất cập nhật khi ghi đồng thời, nội dung còn tồn tại trong các kho khác, và chi phí khi đưa ngữ cảnh vào mô hình.

**Nguồn tra cứu chính thức:**

- [ChatMemoryRepository Javadoc — Spring AI 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/ChatMemoryRepository.html): chữ ký và hợp đồng thay thế toàn bộ thông điệp.
- [Chat Memory — Spring AI Reference](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): lớp bộ nhớ, repository, cửa sổ, Advisor, lưu trữ và hướng chuyển Session Memory.
- [Upgrade Notes — Spring AI Reference](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi API và thông báo deprecated khi nâng phiên bản.
