# Kiến thức cần có và thứ tự học các thành phần

> **Chương:** Tổng quan  
> **Phạm vi:** Spring AI Memory Advisors — quản lý ngữ cảnh hội thoại với `ChatMemory`, `ChatMemoryRepository`, các `Advisor` tích hợp `ChatClient` và khả năng tìm lại ký ức liên quan bằng `VectorStore`.

## 1. Mục tiêu và bức tranh tổng thể

Một ứng dụng chat dùng mô hình ngôn ngữ thường gửi từng yêu cầu tới mô hình. Nếu chỉ gửi câu hỏi hiện tại, mô hình không tự biết người dùng đã nói gì ở những lượt trước. Ứng dụng phải chủ động chọn thông tin cần đưa vào yêu cầu tiếp theo. Trong Spring AI, các thành phần quản lý bộ nhớ hội thoại giúp tổ chức trách nhiệm này.

Sau bài học, bạn cần:

1. Xác định kiến thức Java, Spring Boot, Spring AI và LLM cần nắm trước khi học memory.
2. Phân biệt rõ `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `Advisor` và `VectorStore`.
3. Giải thích được luồng **đọc lịch sử → ghép ngữ cảnh → gọi mô hình → lưu lượt hội thoại**.
4. Biết thứ tự học và thực hành từ bộ nhớ trong tiến trình đến lưu trữ bền vững, rồi mới bổ sung truy xuất ngữ nghĩa.
5. Nhận diện sớm các vấn đề về tách biệt hội thoại, giới hạn context, chi phí, quyền riêng tư và tính nhất quán.

Ví dụ xuyên suốt: người dùng nhắn “Tôi đang học Spring Boot” rồi ở lượt sau hỏi “Tôi nên học gì tiếp?”. Muốn trả lời dựa trên sở thích đã nêu, ứng dụng phải truyền ngữ cảnh liên quan vào lần gọi mô hình thứ hai. Bộ nhớ giúp thực hiện điều đó, nhưng **bộ nhớ không đồng nghĩa với việc mô hình đã được huấn luyện lại**.

## 2. Cần biết gì trước khi học Spring AI Memory Advisors?

| Kiến thức nền | Cần hiểu đến mức nào? | Vì sao cần cho memory? |
| --- | --- | --- |
| **Java** | Class, interface, generic, collection, lambda, quản lý `null` và ngoại lệ; đọc được code sử dụng builder | `ChatMemory` và repository được sử dụng qua interface; cấu hình Advisor thường dùng builder và lambda |
| **Spring Boot / IoC** | `@Configuration`, `@Bean`, constructor injection, application properties, vòng đời bean | `ChatClient`, memory và repository thường được ghép thành các bean |
| **HTTP và trạng thái phiên** | Request độc lập, xác thực người dùng, session, ID và phân quyền truy cập | Mỗi lần gọi API cần xác định đúng cuộc hội thoại; tránh lấy nhầm lịch sử giữa hai người dùng |
| **Spring AI cơ bản** | `ChatModel`, `ChatClient`, `Prompt`, các loại `Message`, `Advisor` | Biết vị trí Advisor can thiệp vào yêu cầu trước và sau khi gọi mô hình |
| **LLM và context window** | Token, vai trò system/user/assistant, giới hạn đầu vào, chi phí theo token | Lịch sử dài làm tăng chi phí, độ trễ và nguy cơ vượt giới hạn ngữ cảnh |
| **Lưu trữ dữ liệu** | CRUD, khóa định danh, persistence, transaction ở mức cơ bản | `ChatMemoryRepository` chịu trách nhiệm lưu và đọc các thông điệp theo conversation ID |
| **Vector và embedding** *(học sau)* | Biểu diễn văn bản thành vector, tìm kiếm tương đồng, top-k và metadata | Cần khi muốn truy xuất ký ức liên quan thay vì luôn kèm toàn bộ lịch sử |

**Tự đánh giá nhanh:** nếu bạn có thể tạo một endpoint Spring Boot gọi `ChatClient`, giải thích vai trò của các message và truyền một ID xuyên suốt nhiều request thì đã đủ nền tảng để bắt đầu với memory dạng cửa sổ. Chưa cần biết vector database ngay từ đầu.

## 3. Bản đồ các thành phần và ranh giới trách nhiệm

| Thành phần | Vai trò chính | Không nên hiểu nhầm là |
| --- | --- | --- |
| `ChatModel` | Giao tiếp với mô hình AI, thực hiện suy luận từ ngữ cảnh nhận được | Nơi mặc định lưu toàn bộ lịch sử người dùng |
| `ChatClient` | API ứng dụng dùng để dựng prompt, áp dụng các Advisor rồi gọi `ChatModel` | Cơ chế persistence độc lập |
| `ChatMemory` | Trừu tượng để thêm, lấy và xóa các message theo conversation ID; có thể áp dụng chính sách chọn thông điệp | Một database cụ thể |
| `ChatMemoryRepository` | Trừu tượng cho lớp lưu trữ và truy xuất message | Thành phần tự quyết định cần gửi bao nhiêu lịch sử tới mô hình |
| `MessageWindowChatMemory` | Cách triển khai `ChatMemory` giữ một cửa sổ gồm số lượng message giới hạn | Công cụ bảo đảm giới hạn **token** chính xác |
| `MessageChatMemoryAdvisor` | Đọc/lưu memory và đưa lịch sử vào luồng hội thoại dưới dạng message | Một kho dữ liệu riêng |
| `PromptChatMemoryAdvisor` | Một cách tích hợp memory qua phần nội dung prompt, tùy trường hợp và phiên bản Spring AI | Lựa chọn luôn tương đương về cách xử lý vai trò message |
| `VectorStore` / `VectorStoreChatMemoryAdvisor` | Lưu và truy xuất thông tin có liên quan theo ngữ nghĩa để bổ sung ngữ cảnh | Bản sao đầy đủ, có thứ tự và thay thế mặc nhiên cho lịch sử hội thoại |

Sơ đồ phụ thuộc khái niệm:

```mermaid
flowchart LR
    U["Ứng dụng / người dùng"] --> C["ChatClient"]
    C --> A["Memory Advisor"]
    A <--> M["ChatMemory"]
    M <--> R["ChatMemoryRepository"]
    C --> L["ChatModel / LLM"]
    A -. "Có thể mở rộng" .-> V["VectorStore / truy xuất ngữ nghĩa"]
```

Tuyến cơ bản: **`ChatClient` → `MessageChatMemoryAdvisor` → `ChatMemory` → `ChatMemoryRepository`**. `MessageWindowChatMemory` là một cách hiện thực `ChatMemory`. `VectorStore` là bước mở rộng có mục đích, chỉ cần dùng khi bài toán cần nhớ thông tin liên quan vượt khỏi các lượt gần đây.

### 3.1. Điều gì xảy ra trong một lượt chat có memory?

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel

    U->>C: question + conversationId
    C->>A: Yêu cầu hiện tại
    A->>M: get(conversationId)
    M->>R: Đọc các message đã lưu
    R-->>M: Lịch sử
    M-->>A: Lịch sử theo chính sách memory
    A->>L: Lịch sử phù hợp + yêu cầu hiện tại
    L-->>A: Câu trả lời
    A->>M: add(conversationId, các message cần lưu)
    M->>R: Ghi các message
    A-->>C: Kết quả
    C-->>U: Câu trả lời
```

Sơ đồ minh họa luồng logic. Chi tiết về thời điểm, loại message được lưu và cách Advisor phối hợp với các Advisor khác phụ thuộc vào phiên bản Spring AI và cấu hình thực tế. Ý chính cần nắm là **đọc đúng cuộc hội thoại trước khi tạo ngữ cảnh và cập nhật bộ nhớ sau lượt tương tác**.

## 4. Thứ tự học đề xuất

Học theo từng lớp phụ thuộc; mỗi bước có một kết quả có thể quan sát, thay vì lắp toàn bộ công nghệ ngay trong lần đầu:

| Thứ tự | Nội dung | Kết quả phải tự làm được |
| --- | --- | --- |
| **0** | Java + Spring Boot + một `ChatModel` hoạt động | Gọi mô hình một lượt qua `ChatClient` |
| **1** | `Prompt`, `Message`, role, token và context | Giải thích tại sao câu hỏi thứ hai không tự có lịch sử |
| **2** | `ChatMemory` và `ChatMemoryRepository` | Lưu, đọc, xóa message theo ID; hiểu khác biệt giữa chính sách memory và nơi lưu |
| **3** | `MessageWindowChatMemory` | Giới hạn số message được giữ; quan sát thông tin cũ dần rời cửa sổ |
| **4** | `MessageChatMemoryAdvisor` với `ChatClient` | Chat nhiều lượt nhớ được nội dung trong cùng conversation ID |
| **5** | Repository bền vững và cô lập hội thoại | Lịch sử tồn tại sau restart; hai cuộc hội thoại không đọc nhầm dữ liệu |
| **6** | `VectorStore`, embedding và memory ngữ nghĩa | Tìm lại thông tin cũ liên quan dù nó không nằm trong cửa sổ gần nhất |
| **7** | Bảo mật, đánh giá chất lượng, chi phí và vận hành | Có kiểm thử về tách biệt người dùng, xóa dữ liệu, context budget và lỗi lưu trữ |

### Bước 0–1: Hiểu ứng dụng chat trước khi thêm bộ nhớ

Trước tiên, tạo một request đơn giản:

```java
String answer = chatClient.prompt()
    .user("Giải thích Dependency Injection trong Spring")
    .call()
    .content();
```

Sau đó gọi thêm một request chỉ chứa “Cho tôi ví dụ gần với công việc đang học”. Nếu request mới không mang lịch sử, câu hỏi này thiếu tham chiếu. Đây là vấn đề bộ nhớ hội thoại giải quyết.

Phải phân biệt:

- **Message** mang nội dung và vai trò (ví dụ: system, user, assistant; một số luồng còn có tool message).
- **Prompt** là ngữ cảnh thực tế được gửi tới mô hình; memory chỉ là **một phần** của prompt.
- **Context window** là giới hạn token của mô hình, không phải số message.
- **Conversation ID** là khóa ứng dụng dùng để nhóm các lượt; nó cần ổn định trong cùng một hội thoại và khác nhau giữa các hội thoại cần tách biệt.

### Bước 2: Học abstraction trước khi học database

Đặt hai câu hỏi: “Thông điệp nào được xem là bộ nhớ hiện tại?” và “Thông điệp được lưu ở đâu?”. `ChatMemory` giải quyết phía truy cập và chính sách memory; `ChatMemoryRepository` giải quyết phía lưu trữ.

Ví dụ, hai hệ thống có thể cùng sử dụng `MessageWindowChatMemory` với cửa sổ 10 message nhưng một hệ thống lưu trong RAM, hệ thống khác dùng repository có persistence. Chính sách chọn lịch sử vẫn tương tự, còn khả năng sống sót khi ứng dụng restart là khác nhau.

Thử thao tác `add`, `get`, `clear` bằng hai conversation ID khác nhau. Mục tiêu của bước này là hiểu đường đi của dữ liệu mà chưa có Advisor hay embedding.

### Bước 3: Giới hạn lịch sử bằng cửa sổ

`MessageWindowChatMemory` giúp kiểm soát độ dài lịch sử theo **số message**. Tùy cách ứng dụng gửi lượt, một tương tác thường có ít nhất một user message và một assistant message. Vì vậy, “10 message” không có nghĩa là “10 lượt hỏi đáp”, càng không có nghĩa là “10.000 token”. Một message có thể rất dài.

Khi cấu hình cửa sổ, cần quan sát việc loại bớt lịch sử cũ, xử lý system message theo quy tắc triển khai và tác động đến khả năng trả lời câu hỏi phụ thuộc vào dữ liệu xa hơn. Dù có cửa sổ, vẫn cần kiểm soát tổng token từ system prompt, tài liệu truy xuất, nội dung hiện tại và các nguồn khác.

### Bước 4: Để Advisor nối memory vào `ChatClient`

Đây là thời điểm thấy rõ giá trị của Spring AI Memory Advisors: ứng dụng không phải tự gọi `get` trước mỗi request, nối message bằng tay và gọi `add` sau mỗi phản hồi. Advisor tổ chức việc tích hợp đó.

Khi muốn lưu lịch sử hội thoại đúng theo các role, hãy bắt đầu với `MessageChatMemoryAdvisor`. Chỉ tìm hiểu `PromptChatMemoryAdvisor` khi bạn hiểu vì sao một trường hợp cần biểu diễn lịch sử trong prompt và đã kiểm tra khác biệt của phiên bản đang dùng.

Một yêu cầu luôn phải xác định được conversation ID. Nếu bỏ qua, cấu hình mặc định hoặc ID dùng chung có thể khiến lịch sử không được tách biệt như mong muốn; đây là lỗi thiết kế quan trọng trong hệ thống nhiều người dùng.

### Bước 5: Lưu bền vững và quản lý vòng đời dữ liệu

Bộ nhớ trong RAM phù hợp cho demo và kiểm thử cục bộ. Trong môi trường nhiều instance hoặc cần khôi phục sau restart, chọn `ChatMemoryRepository` có cơ chế lưu bền vững phù hợp với hạ tầng. Khi chuyển repository, cần kiểm tra cấu hình schema, cách gán ID, các hoạt động đồng thời và chính sách lưu giữ/xóa dữ liệu.

Không coi “dữ liệu còn trong database” là đủ: phải xác thực chủ sở hữu conversation trước khi đọc/xóa, có đường xóa theo yêu cầu người dùng và biết dữ liệu có xuất hiện trong log, trace, bản sao lưu hay không.

### Bước 6: Bổ sung bộ nhớ ngữ nghĩa khi có nhu cầu

Một cửa sổ chỉ ưu tiên những gì mới nói gần đây. Ví dụ, người dùng từng nêu một quy ước quan trọng cách đây nhiều buổi, nhưng thông tin ấy không còn trong các message gần nhất. Truy xuất ngữ nghĩa sử dụng embedding và `VectorStore` để tìm lại đoạn liên quan dựa trên câu hỏi hiện tại.

Để học bước này, trước tiên nắm: cách tạo embedding, lưu metadata, tìm kiếm tương đồng, top-k, ngưỡng liên quan và lọc theo quyền truy cập. Tiếp đó khảo sát `VectorStoreChatMemoryAdvisor` nếu phiên bản Spring AI đang dùng hỗ trợ API này. Cần kiểm chứng rõ **nội dung nào được đưa vào vector store**, phạm vi tìm kiếm theo người dùng/cuộc hội thoại, và cách đồng bộ/xóa dữ liệu. Truy xuất ngữ nghĩa bổ sung ngữ cảnh; nó không bảo đảm mọi kết quả đều đúng hoặc cập nhật.

### Bước 7: Đánh giá hệ thống như một tính năng có trạng thái

Đến đây, mở rộng từ “demo nhớ tên” thành bài toán sản phẩm: phân quyền, privacy, chi phí, tỷ lệ truy xuất đúng, tính nhất quán khi có hai yêu cầu đồng thời, xử lý lỗi repository và khả năng kiểm thử. Những chủ đề này cần học trước khi triển khai nhiều người dùng thật.

## 5. Ví dụ tích hợp tối thiểu từ đầu đến cuối

Ví dụ sau minh họa cấu trúc phổ biến của Spring AI với `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`. Dự án cần có Spring Boot, một model provider đã cấu hình và các dependency Spring AI tương thích. Tên package, cách tạo bean tự động và một số API builder có thể thay đổi giữa các phiên bản; hãy đối chiếu với phiên bản dependency đang sử dụng.

### 5.1. Khai báo repository, memory và client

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
class ConversationConfig {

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
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
            .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
            .build();
    }
}
```

Trong ví dụ, `InMemoryChatMemoryRepository` chỉ lưu dữ liệu trong tiến trình đang chạy. Giá trị `maxMessages(10)` là giới hạn về **số thông điệp**, không phải tổng số token. Nếu auto-configuration của dự án đã tạo sẵn repository, chọn một cách khai báo bean rõ ràng để tránh trùng bean.

### 5.2. Gửi conversation ID cùng mỗi lượt hỏi

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {
    private final ChatClient chatClient;

    public ConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}
```

Ví dụ sử dụng:

```java
conversationService.ask("session-A", "Tôi đang học Spring Boot.");
conversationService.ask("session-A", "Tôi đang học gì?");
conversationService.ask("session-B", "Tôi đang học gì?");
```

**Kết quả mong đợi:** lượt thứ hai của `session-A` có cơ hội sử dụng thông tin ở lượt đầu; `session-B` không được nhìn thấy câu “Tôi đang học Spring Boot” của `session-A`. Nội dung câu trả lời của LLM không tất định, vì vậy khi kiểm tra phải kết hợp xác minh dữ liệu lưu trữ và tính tách biệt, thay vì chỉ so khớp nguyên văn câu trả lời.

Trong ứng dụng thật, ID ví dụ phải được thay bằng ID do server cấp và ràng buộc với chủ sở hữu đã xác thực. Không tin một ID bất kỳ do client gửi lên nếu chưa kiểm tra quyền truy cập. Khi cần xóa lịch sử, xác thực quyền rồi gọi `clear(conversationId)` qua `ChatMemory` hoặc xóa theo cơ chế phù hợp của repository.

## 6. Khi nào học và chọn Advisor nào?

| Nhu cầu | Điểm khởi đầu phù hợp | Lý do |
| --- | --- | --- |
| Chat độc lập, không cần nhớ lượt cũ | `ChatClient` + `ChatModel` | Đơn giản, ít dữ liệu trạng thái |
| Nhớ các lượt gần nhất với role message | `MessageChatMemoryAdvisor` + `MessageWindowChatMemory` | Lộ trình cơ bản, dễ kiểm chứng |
| Muốn kiểm soát việc đưa memory vào văn bản prompt | Tìm hiểu `PromptChatMemoryAdvisor` | Cần hiểu trade-off về cấu trúc prompt và cách gắn vai trò |
| Cần giữ hội thoại qua restart | Repository có persistence | Chính sách memory và nơi lưu là hai vấn đề riêng |
| Cần tìm sự kiện cũ liên quan theo ý nghĩa | Kết hợp `VectorStore` và cơ chế truy xuất memory phù hợp | Cửa sổ theo thời gian có thể đã bỏ mất thông tin |
| Cần trả lời từ tài liệu/tri thức bên ngoài | RAG với retriever/Advisor phù hợp | Tri thức tham chiếu và lịch sử chat là hai nguồn ngữ cảnh khác nhau |

Không nên gắn nhiều memory Advisor cùng một lúc chỉ vì chúng đều có chữ “memory”. Mỗi Advisor có thể thêm ngữ cảnh hoặc thực hiện ghi dữ liệu; dùng chồng lấn thiếu chủ đích có thể tạo thông tin lặp, tăng token và làm khó truy vết. Hãy xác định nguồn dữ liệu, thứ tự Advisor và trách nhiệm của từng thành phần trước khi kết hợp.

## 7. Bộ nhớ cửa sổ và bộ nhớ ngữ nghĩa khác nhau ra sao?

Giả sử lịch sử gồm 30 lượt chat. Một chi tiết sở thích của người dùng xuất hiện ở lượt thứ 2, nhưng câu hỏi hiện tại ở lượt 30 mới nhắc lại chủ đề liên quan.

| Tiêu chí | Cửa sổ message | Truy xuất ngữ nghĩa |
| --- | --- | --- |
| Chọn dữ liệu | Theo giới hạn và quy tắc giữ message gần đây | Theo độ tương đồng ngữ nghĩa và bộ lọc truy xuất |
| Ưu điểm | Dễ hiểu, thuận tiện giữ diễn tiến hội thoại gần nhất | Có thể tìm sự kiện liên quan nằm xa trong lịch sử |
| Hạn chế | Quên thông tin cũ khi ra khỏi cửa sổ | Có thể bỏ sót hoặc trả về kết quả không liên quan; cần embedding và index |
| Thứ tự hội thoại | Phù hợp với ngữ cảnh liên tiếp | Kết quả tìm kiếm thường cần sắp xếp/biên tập để dùng làm ngữ cảnh |
| Kiểm soát riêng tư | Phân vùng theo conversation ID ở repository | Cần phân vùng/metadata filter ở cả lúc ghi và lúc truy xuất |
| Chi phí | Token lịch sử, lưu trữ message | Thêm chi phí embedding, index, tìm kiếm và token đoạn truy xuất |

Ví dụ: “Tôi thích ví dụ bằng Java” có thể được nhắc lại từ vector store khi người dùng hỏi “Giải thích Strategy Pattern bằng ngôn ngữ phù hợp với tôi”. Tuy nhiên, nếu vector store trả về ghi chú của một tài khoản khác, đây là lỗi cô lập dữ liệu nghiêm trọng. Phải lọc theo quyền ở tầng truy xuất, không chỉ nhờ prompt dặn mô hình bỏ qua nội dung ngoài phạm vi.

## 8. Các tình huống dễ nhầm và cách chẩn đoán

| Triệu chứng | Nguyên nhân nên kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Lượt sau không nhớ lượt trước | Conversation ID thay đổi, Advisor chưa được gắn, memory bị xóa | Theo dõi ID và kiểm tra cấu hình `defaultAdvisors` / Advisor theo request |
| Người dùng A nhận thông tin của B | Dùng ID mặc định/chung, thiếu kiểm tra quyền, truy xuất vector thiếu filter | Gán ID theo chủ sở hữu và xác minh phân quyền trước mọi thao tác |
| Nhớ quá ít dù tăng cửa sổ | Message dài, giới hạn token, prompt hoặc tài liệu khác chiếm nhiều chỗ | Đo tổng token và chất lượng ngữ cảnh thay vì chỉ tăng `maxMessages` |
| Restart làm mất lịch sử | Đang dùng in-memory repository | Chuyển sang backend lưu bền vững và thử khởi động lại |
| Cùng một thông tin xuất hiện nhiều lần trong prompt | Nhiều Advisor cùng chèn lịch sử/ký ức hoặc ứng dụng tự nối thêm thủ công | Kiểm kê nguồn ngữ cảnh, chọn một đường chèn phù hợp |
| Truy xuất ngữ nghĩa “nhớ sai” | Đoạn index không rõ nguồn, embedding/relevance chưa phù hợp, dữ liệu cũ | Thêm metadata, filter, đánh giá top-k, phiên bản hóa/cập nhật/xóa |
| Hội thoại bất thường khi nhiều request đồng thời | Các lượt của một conversation ghi/đọc chồng nhau | Thiết kế tuần tự hóa hoặc kiểm soát cạnh tranh cho từng conversation |

**Lưu ý:** không kết luận memory đúng chỉ vì LLM trả lời có vẻ hợp lý. Mô hình có thể suy đoán. Cần kiểm tra ID, các message trong repository, ngữ cảnh được gửi đi (sau khi loại bỏ dữ liệu nhạy cảm khi quan sát), và kết quả của các thử nghiệm có kiểm soát.

## 9. Bốn bài thực hành theo thứ tự

### Bài thực hành A — Một người dùng, hai hội thoại

1. Tạo `ChatClient` có `MessageChatMemoryAdvisor` và in-memory repository.
2. Gọi hai lượt với ID `conversation-A`: “Tên tôi là An” và “Tôi tên gì?”.
3. Gọi câu hỏi tương tự với ID `conversation-B`.
4. Đọc lại memory cho từng ID để kiểm tra không có message của hội thoại kia.

**Tiêu chí đạt:** A có lịch sử tương ứng; B không chứa thông tin từ A; nếu câu trả lời LLM chưa như kỳ vọng, vẫn xác định được lỗi nằm ở lưu trữ, ghép ngữ cảnh hay bản thân suy luận.

### Bài thực hành B — Giới hạn cửa sổ

Đặt `maxMessages(6)`, gửi nhiều lượt có thông tin khác nhau và quan sát các message còn lưu/được dùng. So sánh với `maxMessages(12)`. Ghi lại chênh lệch về độ dài prompt, khả năng nhớ chi tiết cũ và chi phí suy luận nếu có công cụ đo token.

**Tiêu chí đạt:** giải thích được vì sao tăng số message chưa chắc giúp tiết kiệm token hay giữ được mọi thông tin quan trọng.

### Bài thực hành C — Persistence và quyền truy cập

Thay repository trong RAM bằng một implementation có persistence được Spring AI hỗ trợ trong dự án. Tạo hội thoại, khởi động lại dịch vụ, đọc lại lịch sử. Mô phỏng một người dùng khác cố gọi cùng ID, rồi kiểm tra server từ chối khi người đó không sở hữu hội thoại.

**Tiêu chí đạt:** dữ liệu tồn tại sau restart nhưng vẫn được cô lập; có cơ chế xóa theo chủ sở hữu và vòng đời lưu giữ đã xác định.

### Bài thực hành D — Truy xuất ký ức liên quan

Tạo một tập ghi chú hội thoại nhỏ với metadata `userId`, `conversationId` và thời điểm. Index qua embedding vào vector store, rồi đặt câu hỏi liên quan tới một ghi chú cũ nằm ngoài cửa sổ. So sánh câu trả lời khi có và không có truy xuất, ghi lại trường hợp trả về kết quả sai hoặc không liên quan.

**Tiêu chí đạt:** chỉ các ghi chú thuộc phạm vi được phép mới có thể được truy xuất; bạn giải thích được lúc nào cần kết hợp memory cửa sổ với memory ngữ nghĩa và cách xóa/chỉnh sửa dữ liệu đã index.

## 10. Quy tắc thiết kế trước khi đưa vào sản phẩm

1. **Định danh:** sinh conversation ID riêng và kiểm tra `tenantId`/`userId` ở backend. Không dùng một ID mặc định cho toàn hệ thống nhiều người dùng.
2. **Giới hạn ngữ cảnh:** thiết lập ngân sách token cho system prompt, lịch sử, dữ liệu truy xuất, câu hỏi hiện tại và phần token dành cho câu trả lời. Giới hạn số message chỉ là một công cụ hỗ trợ.
3. **Chính sách lưu:** xác định loại dữ liệu được ghi, thời gian giữ, phương thức cập nhật và thao tác xóa. Không coi mọi câu người dùng gửi là thông tin nên nhớ lâu dài.
4. **Quyền riêng tư:** hạn chế dữ liệu nhạy cảm trong memory, log và tracing; kiểm soát quyền truy xuất và xóa ở cả repository lẫn vector store.
5. **Tính nhất quán:** xử lý lượt chat đồng thời, lỗi ghi giữa chừng, retry và trường hợp model đã trả lời nhưng lưu memory thất bại. Kiểm thử theo các tình huống thực tế.
6. **Đo lường:** theo dõi số message, token đầu vào/đầu ra, latency, chi phí lưu trữ/embedding, kết quả truy xuất và các trường hợp memory nhiễu.
7. **Tính tương thích:** giữ version Spring AI và các starter nhất quán; kiểm tra tên class, package, builder, cấu hình backend và thứ tự thực thi Advisor trên đúng phiên bản đang triển khai.

## 11. Tự kiểm tra trước khi chuyển sang bài chuyên sâu

Trả lời được các câu hỏi dưới đây là dấu hiệu bạn đã sẵn sàng:

- Vì sao gọi `ChatClient` hai lần liên tiếp chưa đồng nghĩa với một cuộc hội thoại có trí nhớ?
- `ChatMemory` khác `ChatMemoryRepository` ở trách nhiệm nào?
- Vì sao `maxMessages(10)` không bảo đảm prompt nằm trong giới hạn 10.000 token?
- Advisor đã loại bỏ những thao tác thủ công nào khi thêm history vào `ChatClient`?
- Cách bảo đảm hai người dùng không thể đọc chéo lịch sử nếu họ đoán được cùng một conversation ID?
- Trong tình huống nào cần bổ sung `VectorStore`, và bộ nhớ ngữ nghĩa có những sai lệch gì?
- Nếu model trả lời xong nhưng repository không ghi thành công, hệ thống phát hiện và khôi phục như thế nào?

**Thứ tự nên ghi nhớ:** `ChatModel/ChatClient` → `Message/Prompt` → `ChatMemory` → `ChatMemoryRepository` → `MessageWindowChatMemory` → `MessageChatMemoryAdvisor` → repository bền vững → memory ngữ nghĩa với `VectorStore` → bảo mật, chi phí và tính nhất quán. Học xong từng lớp, hãy chạy thử và quan sát dữ liệu thật trước khi chuyển sang lớp tiếp theo.
