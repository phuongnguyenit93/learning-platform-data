# InMemoryChatMemoryRepository và giới hạn khi khởi động lại hoặc chạy nhiều bản sao

## 1. Mục tiêu bài học

Trong ứng dụng sử dụng Spring AI Memory Advisors, `InMemoryChatMemoryRepository` là lựa chọn thuận tiện để thử nghiệm vì không cần cài đặt cơ sở dữ liệu. Nó lưu các thông điệp hội thoại ngay trong **bộ nhớ của tiến trình Java**. Khi triển khai ứng dụng nhiều bản sao hoặc khởi động lại tiến trình, đặc điểm này trở thành giới hạn quan trọng: cùng một `conversationId` có thể trả về những lịch sử khác nhau hoặc không còn lịch sử.

Sau bài học thuộc chương **Kho lưu trữ**, bạn có thể:

- Mô tả vai trò của `InMemoryChatMemoryRepository` trong chuỗi `ChatClient` → memory advisor → `ChatMemory` → `ChatMemoryRepository`.
- Tự cấu hình repository in-memory và `MessageWindowChatMemory`, đồng thời hiểu cấu hình mặc định của Spring AI.
- Chứng minh bằng code rằng repository mới không có dữ liệu từ repository cũ, kể cả khi dùng lại cùng `conversationId`.
- Giải thích hiện tượng mất ngữ cảnh khi restart, rolling deployment, chuyển pod hoặc tăng số bản sao.
- Phân biệt tính an toàn của cấu trúc dữ liệu trong RAM với tính nhất quán khi nhiều request cập nhật một hội thoại.
- Chọn kho dùng chung, kiểm soát dữ liệu nhạy cảm và đánh giá chi phí khi chuyển sang môi trường production.

**Phạm vi phiên bản:** Mã minh họa sử dụng API `ChatMemory` và `ChatMemoryRepository` của Spring AI 1.1.x/2.0.x. Từ **Spring AI 2.1.0**, `InMemoryChatMemoryRepository`, các repository chat memory khác và `MessageChatMemoryAdvisor` bị đánh dấu *deprecated*, dự kiến loại bỏ trong 3.0.0. Dự án mới nên cân nhắc **Session Memory**; lưu ý rằng `InMemorySessionRepository` cũng không chia sẻ dữ liệu giữa các tiến trình và không tồn tại qua restart.

## 2. Repository in-memory nằm ở đâu?

Mô hình ngôn ngữ thường không tự giữ lịch sử của một lượt gọi trước đó. Ứng dụng dùng Spring AI có thể bổ sung lịch sử phù hợp vào prompt thông qua các thành phần:

| Thành phần | Việc thực hiện | Điểm liên quan đến vòng đời dữ liệu |
| --- | --- | --- |
| `ChatClient` | Gửi prompt đến `ChatModel` | Được dùng lại qua nhiều HTTP request nhưng không tự tạo kho hội thoại bền vững. |
| `MessageChatMemoryAdvisor` | Lấy lại thông điệp và ghi lượt hội thoại qua `ChatMemory` | Cần `conversationId` phù hợp trên từng request. |
| `ChatMemory` | Quyết định thông điệp nào được giữ cho ngữ cảnh | `MessageWindowChatMemory` giới hạn số **message**, không giới hạn token. |
| `ChatMemoryRepository` | Ghi, đọc và xóa các thông điệp của một `conversationId` | Backend quyết định dữ liệu nằm ở đâu và có sống qua restart không. |
| `InMemoryChatMemoryRepository` | Lưu các danh sách message trong RAM, dùng `ConcurrentHashMap` | Mỗi instance repository sở hữu dữ liệu riêng trong tiến trình JVM tương ứng. |

```mermaid
flowchart TD
    A["HTTP: conversationId + message"] --> B["ChatClient"]
    B --> C["MessageChatMemoryAdvisor"]
    C --> D["MessageWindowChatMemory"]
    D --> E["InMemoryChatMemoryRepository"]
    E --> F["ConcurrentHashMap trong tiến trình JVM"]
    C --> G["ChatModel"]
    G --> C
    C --> H["Phản hồi HTTP"]
```

Trong cấu hình tự động của Spring AI, khi có các dependency/bean phù hợp và **không có repository khác** được khai báo, Spring AI có thể tạo `InMemoryChatMemoryRepository` làm `ChatMemoryRepository` mặc định và `MessageWindowChatMemory` làm `ChatMemory` mặc định. Vì vậy, ứng dụng chạy tốt ở máy cá nhân có thể đã dùng RAM ngay cả khi lập trình viên chưa từng viết `new InMemoryChatMemoryRepository()`.

**Quan trọng:** Tính “in-memory” mô tả nơi dữ liệu nằm. Nó không đồng nghĩa với `conversationId` chỉ tồn tại trong một HTTP request. Nếu cùng một bean repository còn sống và cùng một ID được dùng, nhiều request liên tiếp trong **cùng tiến trình** vẫn có thể đọc lại nội dung đã lưu.

## 3. Tạo repository và memory theo cách tường minh

Mã cấu hình Spring Boot sau đây cho thấy rõ quan hệ giữa ba bean. Các import thuộc nhánh Spring AI có API `ChatMemory` (ví dụ 1.1.x/2.0.x); để có bean `ChatClient.Builder` cần thêm starter của nhà cung cấp mô hình và cấu hình `ChatModel` phù hợp.

```java
package com.example.memory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    // Một bean singleton được dùng chung bởi các request trong ứng dụng này.
    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Đây là cấu hình **tường minh** để học; nếu auto-configuration đã cung cấp repository in-memory như mong muốn, bạn không cần khai báo bean `chatMemoryRepository()` nữa. Đừng tạo `new InMemoryChatMemoryRepository()` trong từng controller method hoặc từng request, bởi mỗi lần khởi tạo sẽ tạo một kho trống mới.

Khi gọi `ChatClient`, truyền ID của cuộc hội thoại tại request:

```java
String answer = chatClient.prompt()
        .user(userText)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Ở các bản Spring AI mới của nhánh này, memory advisor yêu cầu một `conversationId` rõ ràng. Một bean `ChatClient` có thể phục vụ nhiều người dùng vì advisor dựa vào ID của từng lượt, nhưng **ID không tự xác thực quyền truy cập**. Máy chủ phải bảo đảm người gọi chỉ được dùng conversation thuộc về chính họ.

## 4. Thực hành: ba repository, một conversation ID

Phần này chạy được với các lớp Spring AI model/memory mà không cần API key hoặc gọi mô hình. Ta tạo hai repository để mô phỏng **hai bản sao ứng dụng**, rồi tạo repository mới thứ ba để mô phỏng **khởi động lại** bản sao A.

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class InMemoryRepositoryDemo {

    private static ChatMemory newMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    public static void main(String[] args) {
        String id = "demo-conversation-01";

        ChatMemoryRepository repositoryA = new InMemoryChatMemoryRepository();
        ChatMemory memoryA = newMemory(repositoryA);

        ChatMemoryRepository repositoryB = new InMemoryChatMemoryRepository();
        ChatMemory memoryB = newMemory(repositoryB);

        memoryA.add(id, List.of(
                new UserMessage("Tên tôi là Lan."),
                new AssistantMessage("Chào Lan!")
        ));

        System.out.println("A có: " + memoryA.get(id).size()); // 2
        System.out.println("B có: " + memoryB.get(id).size()); // 0

        memoryB.add(id, List.of(
                new UserMessage("Tôi thích lập trình Java."),
                new AssistantMessage("Mình đã hiểu.")
        ));

        System.out.println("A sau khi B ghi: " + memoryA.get(id).size()); // 2
        System.out.println("B sau khi B ghi: " + memoryB.get(id).size()); // 2

        // Mô phỏng A đã restart: repository mới bắt đầu trống.
        ChatMemoryRepository repositoryAfterRestart =
                new InMemoryChatMemoryRepository();
        ChatMemory memoryAfterRestart = newMemory(repositoryAfterRestart);

        System.out.println("A mới sau restart: "
                + memoryAfterRestart.get(id).size()); // 0

        // Chỉ ảnh hưởng dữ liệu trên A cũ, không xóa dữ liệu trên B.
        memoryA.clear(id);
        System.out.println("B sau khi A clear: " + memoryB.get(id).size()); // 2
    }
}
```

Kết quả kỳ vọng của đoạn code:

```text
A có: 2
B có: 0
A sau khi B ghi: 2
B sau khi B ghi: 2
A mới sau restart: 0
B sau khi A clear: 2
```

**Vì sao?** `repositoryA`, `repositoryB` và `repositoryAfterRestart` là ba đối tượng với ba vùng dữ liệu độc lập. Chuỗi `id` chỉ là **khóa tra cứu bên trong một repository**; dùng cùng khóa ở hai repository không làm chúng liên thông.

Ví dụ mô phỏng restart bằng việc tạo repository mới ngay trong một JVM. Trong triển khai thật, restart ứng dụng làm tiến trình cũ ngừng chạy, toàn bộ RAM thuộc tiến trình đó bị giải phóng. Không có file, database hay dịch vụ khác nhận bản sao dữ liệu, nên repository mới được tạo khi startup không có lịch sử từ lần chạy trước.

### Thử nghiệm với một ứng dụng Spring Boot

Nếu có endpoint trò chuyện dùng cấu hình ở mục 3, hãy tạo một `conversationId` mới, gửi lần lượt câu “Mình tên Lan” và “Mình tên gì?” trong cùng một tiến trình. Sau đó:

1. **Restart ứng dụng** rồi gửi lại câu hỏi với ID cũ. Với repository in-memory mặc định, lịch sử đã mất; mô hình không có cơ sở để biết tên từ các lượt cũ.
2. **Mở hai instance** trên hai cổng khác nhau. Gửi câu giới thiệu tên đến A và câu hỏi tên đến B với **cùng ID**. B không nhận được lịch sử A vừa lưu.
3. **Gửi cả hai câu đến A** mà không restart. A vẫn có thể khôi phục lịch sử trong cửa sổ nếu bean repository đó chưa bị thay thế và chưa bị `clear`.

Phản hồi chính xác của LLM có tính xác suất; để kết luận chắc chắn, hãy đọc `chatMemory.get(id)` trên từng instance trong môi trường thử nghiệm hoặc dùng harness Java phía trên. Tránh coi việc mô hình đoán đúng tên là bằng chứng repository đã chia sẻ dữ liệu.

## 5. Chuyện gì xảy ra sau load balancer?

Giả sử dịch vụ chatbot chạy trên hai pod Spring Boot, cùng cấu hình và cùng một `conversationId`. Load balancer có thể chuyển các request của người dùng đến pod khác nhau:

```mermaid
flowchart TD
    U["Người dùng / conversationId=conv-42"] --> L["Load Balancer"]
    L --> A["Pod A - JVM A"]
    L --> B["Pod B - JVM B"]
    A --> MA["InMemoryChatMemoryRepository A"]
    B --> MB["InMemoryChatMemoryRepository B"]
    MA --> RA["RAM A: lịch sử riêng"]
    MB --> RB["RAM B: lịch sử riêng"]
```

| Thứ tự | Request / hành động | Instance xử lý | Hậu quả với in-memory repository |
| --- | --- | --- | --- |
| 1 | “Tôi học Spring AI” | A | A ghi thông điệp; B vẫn trống. |
| 2 | “Tôi đang học gì?” | B | B không tìm thấy thông điệp ở bước 1. |
| 3 | “Hãy nhắc lại câu đầu” | A | A có thể tìm lại bước 1, tùy cửa sổ memory. |
| 4 | Rolling deployment thay pod A | A mới | A mới bắt đầu với repository rỗng. |
| 5 | Load balancer chuyển đến B | B | B vẫn chỉ có lịch sử do B trực tiếp lưu. |

Hiện tượng thường gặp là chatbot **lúc nhớ, lúc quên**. Nếu B cũng có những lượt riêng, cùng `conversationId` thậm chí có thể cho **hai phiên bản lịch sử khác nhau**. Số lượng pod tăng không làm vùng nhớ của các repository hợp nhất.

### Sticky session có giải quyết được không?

Sticky session/session affinity giúp load balancer cố gắng đưa cùng một người dùng về một instance. Cách này có thể **giảm tần suất** chuyển nhầm pod nhưng vẫn có các vấn đề:

- Pod bị crash, restart, thay thế hoặc autoscale xuống sẽ làm mất lịch sử ở pod đó.
- Triển khai rolling update tạo pod mới với RAM rỗng.
- Mất kết nối, thay đổi cookie/định tuyến, hoặc yêu cầu từ thiết bị khác có thể được gửi sang instance khác.
- Một cuộc hội thoại có thể tồn tại lâu hơn phiên kết nối mà load balancer đang theo dõi.

Vì vậy sticky session chỉ là biện pháp giảm triệu chứng cho hệ thống ngắn hạn; nó không tạo được lưu trữ bền vững hoặc khả năng đọc lịch sử từ mọi replica.

## 6. Tính thread-safe không đồng nghĩa với consistency ở cấp hội thoại

Theo tài liệu Spring AI, `InMemoryChatMemoryRepository` dùng `ConcurrentHashMap`. Cấu trúc này hỗ trợ nhiều thread thao tác với map mà không làm hỏng cấu trúc nội bộ. Tuy nhiên, logic cập nhật của `MessageWindowChatMemory` có thể là chuỗi **đọc lịch sử → thêm message → cắt cửa sổ → ghi lại snapshot**. Các thao tác này không tự trở thành một transaction duy nhất chỉ nhờ dùng map thread-safe.

Một trường hợp cạnh tranh có thể xảy ra ngay trong cùng một JVM:

```text
T0: Repository có [U1, A1]
T1: Request X đọc [U1, A1]
T2: Request Y đọc [U1, A1]
T3: X ghi [U1, A1, U2, A2]
T4: Y ghi [U1, A1, U3, A3]
Kết quả có thể mất lượt [U2, A2] dù X đã gửi thành công.
```

Đây là ví dụ về nguy cơ khi ứng dụng cho phép **nhiều lượt đồng thời trên cùng một `conversationId`**. Cách xử lý phụ thuộc hạ tầng và yêu cầu:

- Ở phạm vi một tiến trình, có thể xếp hàng/tuần tự hóa các lượt theo `conversationId`.
- Với nhiều bản sao, khóa cục bộ trong JVM không đủ; cần cơ chế điều phối dùng chung hoặc ghi có kiểm soát phiên bản/transaction phù hợp repository.
- Xác định thứ tự các lượt chat ngay ở tầng nghiệp vụ, xử lý retry và tránh ghi trùng khi request timeout.
- Kiểm tra cả đọc và xóa đồng thời: `clear(id)` ở request này không nên vô tình bị một request chậm khác ghi lại dữ liệu đã xóa.

Chuyển từ RAM sang một database dùng chung giải quyết **vị trí lưu trữ**, nhưng không tự động giải quyết mọi xung đột đọc–sửa–ghi. Hai vấn đề cần được thiết kế và kiểm thử riêng.

## 7. Vòng đời dữ liệu, giới hạn RAM và chi phí

| Đặc điểm | `InMemoryChatMemoryRepository` | Ảnh hưởng vận hành |
| --- | --- | --- |
| Nơi lưu | Heap/RAM của JVM chứa bean repository | Không dùng chung giữa các JVM, pod hoặc container. |
| Khởi động lại | Không có cơ chế khôi phục tích hợp | Lịch sử mất sau restart/deploy thay thế tiến trình. |
| Lưu dài hạn | Không ghi vào ổ đĩa hay DB theo mặc định | Không đáp ứng yêu cầu audit, phục hồi sau sự cố hoặc lịch sử bền vững. |
| Giới hạn số message | Do `ChatMemory` như `MessageWindowChatMemory` quyết định | Mặc định cửa sổ 20 message; `maxMessages` không giới hạn byte/token trên mỗi message. |
| Hết hạn tự động | Không có TTL bền vững hay chính sách eviction thời gian được bảo đảm bởi repository cơ bản | Cần chủ động `clear`, chính sách vòng đời hoặc thay backend hỗ trợ TTL. |
| Số lượng conversation | Tăng theo các ID được lưu và chưa được xóa | Có thể tiêu thụ nhiều heap và gây áp lực GC khi tải tăng. |
| Độ trễ lưu cục bộ | Thường thấp, không phải gọi dịch vụ mạng | Thích hợp cho demo/unit test; lợi ích này đánh đổi bằng khả năng mất/chia cắt dữ liệu. |

Ví dụ dung lượng **ước tính đơn giản**: 2.000 conversation × 10 message/conversation × 4 KiB dữ liệu văn bản = khoảng **80.000 KiB (78 MiB) payload**. Heap thực còn tốn thêm bộ nhớ cho object Java, `String`, danh sách, metadata và các cấu trúc quản lý; dung lượng có thể lớn hơn nhiều. Nếu một message chứa JSON dài hoặc dữ liệu media, chi phí bộ nhớ còn tăng.

**`maxMessages(10)` không giới hạn RAM ở mức “10 message toàn hệ thống”.** Giới hạn áp dụng cho **từng conversation** trong chiến lược window. Một ứng dụng có hàng chục nghìn `conversationId` vẫn giữ nhiều dữ liệu nếu không có chính sách xóa. Mỗi message có thể chiếm lượng byte rất khác nhau.

Về chi phí mô hình, memory in-memory miễn phí về mặt truy vấn database bên ngoài nhưng lịch sử được advisor gửi lại cho LLM vẫn tiêu tốn **token, độ trễ và chi phí API**. Cần quan sát cả tổng số conversation, kích thước memory lẫn token usage.

## 8. Khi nào nên dùng và khi nào nên đổi kho?

| Bối cảnh | In-memory phù hợp? | Lựa chọn nên cân nhắc |
| --- | --- | --- |
| Bài học Java, demo trên máy cá nhân | **Có** | Giữ đơn giản để tập trung vào `ChatMemory` và advisor. |
| Unit test hoặc test tích hợp cô lập | **Có** | Tạo repository mới ở mỗi bài test để tránh dữ liệu cũ ảnh hưởng. |
| Chatbot dùng trong một buổi demo, chấp nhận mất lịch sử | Có, nếu yêu cầu được nêu rõ | Có thể dùng một instance, có phương án reset đơn giản. |
| Ứng dụng nội bộ cần giữ hội thoại sau deploy | **Không đủ** | Repository bền vững như JDBC/database dùng chung. |
| Nhiều pod/replica xử lý cùng conversation | **Không đủ** | Kho được mọi replica truy cập, với kiểm soát cạnh tranh ghi. |
| Quy định phải lưu và truy xuất lịch sử đầy đủ | **Không đủ** | Kho chat history/event log riêng hoặc Session Memory phù hợp. |
| Tìm lại thông tin ngữ nghĩa rất cũ | Chỉ giải quyết một phần ngữ cảnh gần | Bổ sung vector store và lưu dữ liệu gốc có quyền truy cập. |

### Với hệ thống còn dùng `ChatMemory` (API cũ)

Chọn một `ChatMemoryRepository` bền vững, ví dụ `JdbcChatMemoryRepository` kết nối đến PostgreSQL dùng chung giữa các instance. Spring AI có starter `spring-ai-starter-model-chat-memory-repository-jdbc` và cấu hình tự động khi đủ dependency/DataSource:

```groovy
dependencies {
    implementation "org.springframework.ai:spring-ai-starter-model-chat-memory-repository-jdbc"
}
```

Ví dụ định tuyến dữ liệu:

```mermaid
flowchart TD
    U["Người dùng / conversationId"] --> LB["Load balancer"]
    LB --> A["Pod A: ChatClient + Memory"]
    LB --> B["Pod B: ChatClient + Memory"]
    A --> DB[("PostgreSQL dùng chung / chat memory")]
    B --> DB
```

Mọi instance phải cùng dùng một backend, cùng schema và chính sách ID. Khởi động lại A không xóa nội dung trên database. Cần quản lý credentials, connection pool, migration, backup/restore và quy trình kiểm soát cạnh tranh. **Lưu ý:** `JdbcChatMemoryRepository` của API cũ không lưu đầy đủ các message tool call/tool response; nếu ứng dụng cần transcript công cụ, hãy dùng Session Memory hoặc thiết kế lưu sự kiện phù hợp.

Với MongoDB, Redis, Cassandra hoặc Neo4j, mức hỗ trợ từng loại message, TTL và tính bền vững phụ thuộc backend cùng cấu hình thực tế. “Dùng Redis” không tự bảo đảm sống qua restart nếu persistence của Redis chưa được bật hoặc dữ liệu đã hết TTL.

### Với ứng dụng Spring AI 2.1.0 trở lên

Session Memory thay `ChatMemory` bằng `SessionService` và `SessionRepository`. Nó lưu diễn biến cuộc trò chuyện dạng log sự kiện và dựng *view* cho prompt, tách việc lưu toàn bộ hoạt động ra khỏi giới hạn cửa sổ ngữ cảnh. Để có dữ liệu dùng chung và bền vững trong triển khai nhiều replica, chọn **`JdbcSessionRepository`** (starter `spring-ai-starter-model-session-jdbc`) cùng `DataSource` trung tâm khi được hỗ trợ.

```groovy
dependencies {
    implementation "org.springframework.ai:spring-ai-starter-model-session-jdbc"
}
```

Ví dụ tích hợp Session Memory của nhánh 2.1.0:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SessionChatConfiguration {
    @Bean
    ChatClient chatClient(ChatModel model, SessionService sessions) {
        return ChatClient.builder(model)
                .defaultAdvisors(SessionAdvisors.builder(sessions).build())
                .build();
    }
}
```

Trong phương thức xử lý một request, với `chatClient` đã được inject và `conversationId` do máy chủ quản lý:

```java
String reply = chatClient.prompt()
        .user(userText)
        .advisors(SessionAdvisors.session(conversationId))
        .call()
        .content();
```

*Ghi chú:* Đây là ví dụ định hướng migration, không đặt chung với cấu hình `ChatMemory` trong một ứng dụng thực hành. Tên import và dependency phải khớp chính xác phiên bản Spring AI đang sử dụng. Bảng dữ liệu của JDBC Chat Memory cũ và JDBC Session mới **khác nhau**; chuyển starter không tự động chuyển lịch sử cũ. Nếu dữ liệu cũ cần được bảo toàn, phải lập kế hoạch migration riêng.

Ngay cả trong Session Memory, `InMemorySessionRepository` vẫn là kho trong RAM, mất dữ liệu khi restart và không dùng chung giữa các replica. **Tên API “Session” không thay thế được yêu cầu chọn backend bền vững.**

## 9. Quyền riêng tư và phân vùng conversation

Lưu trong RAM không đồng nghĩa dữ liệu không nhạy cảm: nội dung chat có thể xuất hiện trong heap dump, crash dump, log lỗi, công cụ debug hoặc ảnh chụp bộ nhớ. Repository trong RAM cũng không tự thực hiện mã hóa, che giấu thông tin cá nhân hay chính sách bảo vệ dữ liệu.

Những biện pháp cần thiết:

1. **Phân quyền server-side:** Gắn `conversationId` với danh tính đã xác thực và tenant; kiểm tra quyền khi đọc, ghi, xóa. Không sử dụng một ID cố định như `default` cho mọi người dùng.
2. **Giới hạn thông tin lưu:** Tránh lưu API key, mật khẩu, số thẻ hoặc token bảo mật trong message. Lọc hoặc thay thế dữ liệu nhạy cảm theo yêu cầu nghiệp vụ.
3. **Thiết kế retention:** Xác định khi nào `chatMemory.clear(id)` hoặc cơ chế xóa dữ liệu ở backend được gọi; có kế hoạch xóa theo yêu cầu người dùng và chính sách lưu trữ.
4. **Log/metrics phù hợp:** Theo dõi số ID, số message, thời gian phản hồi, memory heap và lỗi truy xuất ở mức tổng hợp; tránh ghi nguyên văn hội thoại vào telemetry.
5. **Dữ liệu nhất quán khi scale:** Với nhiều replica, bảo đảm mỗi request chỉ sử dụng kho dữ liệu chung và danh tính conversation được kiểm tra trước khi gửi đến mô hình.

Vector Store có thể bổ sung khả năng nhớ ngữ nghĩa dài hạn nhưng không tự giải quyết vấn đề **phân quyền conversation, thứ tự thông điệp và replay lịch sử đầy đủ**. Trước khi truy xuất vector theo ngữ nghĩa, hệ thống cũng phải lọc theo quyền người dùng/tenant.

## 10. Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm chứng và sửa |
| --- | --- | --- |
| Chatbot nhớ ở request 1–2 rồi quên sau deploy | Repository nằm trong RAM của tiến trình cũ | Xem thời điểm pod restart; chuyển sang kho bền vững khi cần giữ hội thoại. |
| Cùng ID nhưng lúc nhớ lúc không | Load balancer chuyển request giữa các instance có map riêng | Ghi instance ID trong log kỹ thuật và so sánh `chatMemory.get(id).size()` theo từng instance. |
| Bật sticky session thì đỡ lỗi nhưng vẫn mất khi scale | Phụ thuộc RAM trên một pod | Chuyển sang repository dùng chung; không dựa vào định tuyến để bảo toàn dữ liệu. |
| Sau restart repository rỗng dù không gọi `clear` | Tất cả đối tượng Java của tiến trình đã được tạo lại | Đây là hành vi mong đợi của in-memory; dùng JDBC/session store bền vững. |
| Gọi cùng một ID trong hai `ChatMemory` không thấy dữ liệu | Hai memory sử dụng hai repository khác nhau | Kiểm tra vòng đời bean và object repository được inject. |
| Một lượt chat bị biến mất khi hai request chạy song song | Race giữa thao tác đọc–cập nhật–ghi danh sách | Tuần tự hóa theo conversation hoặc dùng cơ chế transaction/version phù hợp. |
| Heap tăng dần và GC thường xuyên | Nhiều conversation chưa xóa, message dài, data đa phương thức | Thống kê tổng conversation/message/byte, giảm dữ liệu lưu và áp dụng retention. |
| Dữ liệu của hai người dùng bị lẫn | Dùng chung `conversationId`, thiếu kiểm tra quyền | Tạo ID theo người dùng/tenant và chặn truy xuất không được phép. |
| Sau khi thêm JDBC vẫn quên lịch sử cũ | Không có quá trình chuyển dữ liệu RAM sang JDBC | Chỉ dữ liệu mới được ghi vào kho chung; lịch sử đã mất trong RAM không thể tự phục hồi. |

## 11. Checklist kiểm chứng trước khi triển khai

Hãy tạo một thử nghiệm có thể lặp lại trên môi trường không chứa dữ liệu khách hàng:

- **Một instance:** Gửi hai lượt với cùng ID rồi xác minh lịch sử được đọc đúng từ `ChatMemory`.
- **Hai instance:** Gửi lượt đầu đến A, lượt sau đến B. Nếu còn dùng in-memory, quan sát B không có lịch sử A.
- **Restart:** Ghi message, khởi động lại ứng dụng và truy xuất cùng ID. Với repository in-memory mới, kết quả phải rỗng.
- **Xóa:** Gọi `clear(id)` ở A và đọc lại ở B để thấy việc xóa không lan giữa hai kho riêng.
- **Concurrency:** Gửi hai request đồng thời vào một ID, kiểm tra có mất lượt hoặc đảo thứ tự không.
- **Cửa sổ và token:** Tăng số conversation, thử các message dài và kiểm tra kích thước heap; `maxMessages` không phải giới hạn byte/token.
- **Đổi backend:** Dùng lại cùng kịch bản với JDBC/session store chia sẻ; thử restart từng instance, rolling deployment, quyền truy cập và backup/restore.

Khi chạy thử với LLM, xác định `conversationId` trên server và đo số message bằng `chatMemory.get(id)` hoặc repository tương ứng. Có thể thêm các chỉ số `instanceId`, `conversationId` đã hash (nếu cần), `storedMessageCount`, `backendType` và `restartCount` để khoanh vùng lỗi mà không ghi nội dung nhạy cảm.

### Câu hỏi tự kiểm tra

1. Vì sao cùng một `conversationId` không giúp hai pod dùng chung lịch sử nếu cả hai đều dùng `InMemoryChatMemoryRepository`?
2. `ConcurrentHashMap` giải quyết điều gì và vì sao nó chưa bảo đảm mọi lượt hội thoại được ghi theo đúng thứ tự?
3. Nếu `maxMessages(10)` nhưng ứng dụng phục vụ 100.000 conversation, liệu mức dùng heap có chắc nhỏ không?
4. Sticky session giảm được triệu chứng nào, và vì sao rolling deployment vẫn gây mất ngữ cảnh?
5. Trong Spring AI 2.1.0+, vì sao chuyển sang `InMemorySessionRepository` chưa đủ để đáp ứng yêu cầu lưu qua restart?

## 12. Kết luận và tài liệu tham khảo

`InMemoryChatMemoryRepository` hữu ích để học, demo và kiểm thử riêng biệt: cấu hình ít, tốc độ nhanh và dễ đọc lại message theo ID. Giới hạn nền tảng là **dữ liệu gắn với vòng đời và phạm vi của một repository trong một JVM**. Khi sản phẩm cần bảo toàn lịch sử sau restart hoặc phục vụ đồng nhất qua nhiều bản sao, hãy chọn repository bền vững được chia sẻ, thiết kế phân quyền và đồng bộ các lượt cập nhật. Với Spring AI 2.1.0+, Session Memory cùng JDBC Session Repository là hướng phát triển được Spring AI khuyến nghị.

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): repository mặc định, `InMemoryChatMemoryRepository`, `MessageWindowChatMemory`, `conversationId`, ví dụ JDBC.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cấu hình `ChatClient` và memory advisor trên từng request.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, `InMemorySessionRepository`, `JdbcSessionRepository` và cách lưu lịch sử theo log.
- [Spring AI — Upgrade Notes 2.1.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): deprecation và thay đổi từ Chat Memory sang Session Memory.
