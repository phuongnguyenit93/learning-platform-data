# Giới hạn lưu thông điệp công cụ và dữ liệu đa phương thức

> **Chương:** Lưu trữ JDBC  
> **Phạm vi:** Spring AI Memory Advisors — xem xét ranh giới lưu trữ của `ChatMemoryRepository` dùng JDBC khi một lượt chat có **tool call**, **tool response**, hình ảnh, âm thanh hoặc dữ liệu đa phương thức; thiết kế cách khôi phục ngữ cảnh bằng `ChatMemory` và Advisor mà vẫn kiểm soát quyền riêng tư, chi phí và tính nhất quán.

## Mục tiêu học tập

Một chatbot hỏi đáp văn bản có thể hoạt động tốt khi ứng dụng lưu `UserMessage` và `AssistantMessage` vào cơ sở dữ liệu qua `ChatMemoryRepository`. Nhưng một ứng dụng thực tế còn có thể gọi công cụ lấy dữ liệu đơn hàng, xem ảnh người dùng tải lên, nhận bản ghi âm hoặc đọc kết quả OCR. Khi đó, câu hỏi “JDBC đã lưu lịch sử chưa?” cần được chia thành nhiều câu hỏi nhỏ hơn:

1. **Advisor đã chọn ghi những message nào?** Có bao gồm các thông điệp trung gian khi gọi tool hay chỉ những lượt trao đổi chính với người dùng?
2. **Repository có tuần tự hóa và khôi phục đầy đủ các trường của message không?** Role, text, metadata, tool call, tool result, media và tham chiếu tài nguyên có còn nguyên sau khi đọc lại?
3. **Dữ liệu gốc có tồn tại sau restart không?** Lưu một đường dẫn, URL hoặc mô tả ảnh không đồng nghĩa lưu được ảnh.
4. **Lịch sử có thể phát lại chính xác không?** Một lượt chat đã gọi tool có thể tạo tác dụng phụ; phát lại nội dung không đồng nghĩa được phép chạy tool lần nữa.
5. **Ai được truy xuất và dữ liệu được giữ trong bao lâu?** JDBC không tự thay thế phân quyền, kiểm soát chi phí hay chính sách xóa.

Sau bài này, bạn sẽ biết cách nhận diện các giới hạn, lập ma trận kiểm thử và thiết kế phần lưu bổ sung cho những nội dung mà cơ chế memory thông thường chưa đảm nhiệm.

## 1. Ba lớp cần phân biệt trước khi bàn về giới hạn

```mermaid
flowchart TD
    U["UserMessage: text / media"] --> C["ChatClient"]
    C --> A["Memory Advisor"]
    A <--> M["ChatMemory: API và chính sách cửa sổ"]
    M <--> R["ChatMemoryRepository: JDBC"]
    R <--> DB[("Cơ sở dữ liệu quan hệ")]
    C <--> L["ChatModel"]
    L <--> T["Tool execution, nếu có"]
    T -. "Audit riêng khi có yêu cầu nghiệp vụ" .-> E[("Tool event store")]
    U -. "Media gốc khi cần lưu" .-> O[("Object storage")]
```

| Thành phần | Điều nó chịu trách nhiệm | Điều không nên mặc định |
| --- | --- | --- |
| `ChatMemory` | Thao tác `add/get/clear` theo conversation ID; một implementation như `MessageWindowChatMemory` có thể giới hạn cửa sổ message | Mọi dữ liệu từng xuất hiện đều còn nguyên và tồn tại mãi |
| `ChatMemoryRepository` dùng JDBC | Đọc/ghi dữ liệu message qua JDBC, tùy khả năng biểu diễn của implementation/serializer | Tự lưu file ảnh/audio gốc, mọi sự kiện tool hoặc toàn bộ hồ sơ kiểm toán |
| `MessageChatMemoryAdvisor` | Kết nối lịch sử trong `ChatMemory` với vòng đời gọi `ChatClient` | Mặc nhiên ghi toàn bộ các thông điệp trung gian khi mô hình gọi tool |
| Tool calling | Chạy công cụ được khai báo và trả kết quả về luồng xử lý của model | Mọi tool invocation đều là một lượt chat đã được commit trong memory |
| Kho media / audit ứng dụng | Lưu dữ liệu gốc, dấu vết công cụ hoặc lịch sử đầy đủ khi sản phẩm thực sự cần | Dữ liệu tự đồng bộ với memory nếu không có cơ chế rõ ràng |

**Một câu hỏi, ba phép kiểm tra:** khi không tìm thấy một ảnh hoặc tool response trong JDBC, hãy xác định nó **chưa được Advisor ghi**, **đã được ghi nhưng serializer không bảo toàn**, hay **chỉ còn tham chiếu tới tài nguyên đã không còn truy cập được**. Ba nguyên nhân này đòi hỏi ba hướng xử lý khác nhau.

### 1.1. “Lưu bền vững” không có nghĩa “lưu đầy đủ”

JDBC giúp lưu dữ liệu ở một cơ sở dữ liệu tồn tại ngoài vòng đời tiến trình Java. Tuy vậy, việc dữ liệu còn hay mất cũng phụ thuộc:

- Thông điệp nào thực sự được `ChatMemory.add(...)` nhận.
- Quy tắc cắt bớt message của `MessageWindowChatMemory`.
- Cách serializer biểu diễn các loại `Message`.
- Schema, driver, transaction, cấu hình datasource và vòng đời dữ liệu.
- Các file hoặc URL ngoài cơ sở dữ liệu mà message tham chiếu tới.

Đặc biệt, việc chuyển từ `InMemoryChatMemoryRepository` sang một repository JDBC **không tự động** tạo ra cơ chế giữ toàn bộ transcript vĩnh viễn. Nếu chính sách memory loại thông điệp cũ khỏi tập lưu, repository bền vững cũng có thể chỉ còn giữ phần nằm trong cửa sổ.

## 2. Thông điệp công cụ là gì, và vì sao khó lưu hơn hội thoại đơn giản?

Giả sử người dùng hỏi:

> Đơn hàng ORD-104 đã giao chưa?

Mô hình có thể quyết định gọi một tool `getOrderStatus("ORD-104")`. Công cụ truy vấn hệ thống đơn hàng rồi trả lại trạng thái `DELIVERED`; mô hình mới tạo câu trả lời cuối cùng cho người dùng.

Luồng khái niệm:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as ChatClient / Advisor
    participant L as ChatModel
    participant T as Tool
    participant M as ChatMemory
    U->>C: Đơn ORD-104 đã giao chưa?
    C->>M: Đọc lịch sử
    C->>L: Prompt + tools có thể gọi
    L-->>C: Yêu cầu gọi getOrderStatus
    C->>T: getOrderStatus(ORD-104)
    T-->>C: DELIVERED
    C->>L: Kết quả công cụ
    L-->>C: Đơn hàng đã được giao
    C->>M: Lưu lượt theo phạm vi của Advisor
    C-->>U: Đơn hàng đã được giao
```

Trong thực tế, luồng có thể có nhiều tool call, nhiều bước model, streaming hoặc lỗi giữa chừng. **Bản ghi “user hỏi gì, assistant trả lời gì” không nhất thiết chứa toàn bộ các sự kiện trung gian đó.**

### 2.1. Phân biệt các loại thông điệp

| Thành phần | Ví dụ | Vai trò đối với lưu trữ |
| --- | --- | --- |
| `UserMessage` | “Đơn ORD-104 đã giao chưa?” | Thường là đầu vào chính cần nhớ cho hội thoại |
| Assistant tool call | Yêu cầu gọi `getOrderStatus`, tham số `ORD-104`, call ID | Sự kiện trung gian thể hiện công cụ nào được yêu cầu |
| Tool response | `{"status":"DELIVERED"}` | Dữ liệu trả về từ hệ thống ngoài; có thể thay đổi sau đó |
| `AssistantMessage` cuối | “Đơn hàng đã được giao.” | Câu trả lời người dùng nhìn thấy và thường là nội dung cần nhớ |
| Tool audit event | Tool nào chạy, khi nào, trạng thái thành công/thất bại, request ID | Dấu vết vận hành/nghiệp vụ; có thể cần một kho riêng |

Trong Spring AI, dữ liệu gọi tool có thể được biểu diễn bằng cấu trúc tool call trong assistant message và `ToolResponseMessage` cho kết quả công cụ. Những dữ liệu này có role, quan hệ và cấu trúc riêng. Không nên chuyển tất cả thành một chuỗi “assistant nói gì đó” nếu hệ thống cần phát lại hoặc phân tích chi tiết.

### 2.2. Giới hạn của Advisor và repository là hai chuyện khác nhau

**Lớp Advisor:** trong các triển khai/phiên bản Spring AI, memory Advisor có thể chỉ lưu những message chính của lượt hội thoại, thay vì toàn bộ trao đổi trung gian với tool. Vì vậy, một tool chạy thành công chưa chứng minh rằng memory Advisor đã ghi sự kiện tool call và tool response vào JDBC.

**Lớp repository:** ngay cả khi ứng dụng trực tiếp đưa một loại message công cụ vào `ChatMemory.add(...)`, khả năng lưu và dựng lại toàn bộ trường phụ thuộc serializer và implementation JDBC. Cần thử với các message thực tế và phiên bản dependency đang dùng.

**Lớp hệ thống công cụ:** repository lưu message không tự bảo đảm rằng cơ sở dữ liệu đơn hàng, dịch vụ thanh toán hoặc file ngoài vẫn giữ trạng thái như lúc tool chạy. Lưu `DELIVERED` vào memory chỉ phản ánh một kết quả đã được quan sát ở thời điểm cụ thể.

Vì vậy, không nên khẳng định “JDBC hỗ trợ đầy đủ tool messages” hoặc “JDBC không bao giờ lưu được tool messages” khi chưa xét **đường ghi**, **loại message** và **phiên bản**.

### 2.3. Vì sao không được chạy lại tool để “khôi phục ký ức”?

Một số tool chỉ đọc dữ liệu, nhưng nhiều tool tạo tác dụng phụ: đặt đơn, gửi email, chuyển tiền, cập nhật trạng thái hoặc tạo bản ghi.

Nếu khôi phục lịch sử bằng cách **thực thi lại** tool call đã xảy ra, ứng dụng có thể tạo hành động trùng. Ngay cả với tool chỉ đọc, dữ liệu hiện tại cũng có thể khác dữ liệu đã trả trước đó.

Khi cần audit, nên lưu **sự kiện đã xảy ra** với ID duy nhất, trạng thái, kết quả được phép giữ và dấu thời gian. Khi cần dữ liệu hiện tại, tạo một truy vấn mới có chủ đích. Không xem “replay prompt” và “replay side effect” là cùng một thao tác.

## 3. Ví dụ Java: ChatClient có memory và công cụ

Đoạn mã sau mô tả một dịch vụ hỏi trạng thái đơn hàng. Ví dụ sử dụng API kiểu builder thường gặp ở Spring AI; cần đối chiếu `@Tool`, starter, version của ChatClient và cơ chế tool execution trong dự án.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    @Tool(description = "Tra cứu trạng thái đơn hàng theo mã")
    public String getOrderStatus(String orderId) {
        // Demo: ứng dụng thật phải xác thực quyền xem đơn hàng
        // và gọi dịch vụ đơn hàng có kiểm soát.
        return "DELIVERED";
    }
}
```

Ghép repository đang được cung cấp qua cấu hình JDBC, memory cửa sổ và Advisor:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ConversationConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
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

Ví dụ giả định dự án đã cấu hình model provider, JDBC datasource, schema và một bean `ChatMemoryRepository` tương thích. Khi dùng starter tự cấu hình JDBC, không tự khai báo thêm repository trong RAM vì sẽ khiến kết quả kiểm thử không còn đại diện cho persistence.

Gọi model có tool và conversation ID:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
class OrderChatService {

    private final ChatClient client;
    private final OrderTools orderTools;

    OrderChatService(ChatClient client, OrderTools orderTools) {
        this.client = client;
        this.orderTools = orderTools;
    }

    String ask(String conversationId, String question) {
        return client.prompt()
            .user(question)
            .tools(orderTools)
            .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId
            ))
            .call()
            .content();
    }
}
```

Thử:

```java
String answer = orderChatService.ask(
    "orders-001",
    "Cho tôi biết đơn ORD-104 đã giao chưa."
);

List<Message> stored = chatMemory.get("orders-001");
```

Hai dòng cuối minh họa **hai dữ liệu phải kiểm tra độc lập**: câu trả lời hiển thị và lịch sử thực tế đọc từ memory. Mã này không ngụ ý mọi lời gọi đều chắc chắn kích hoạt tool; model có thể chọn không gọi. Cũng không được suy từ sự tồn tại của `stored` rằng toàn bộ tool call và tool response đã được lưu.

### 3.1. Cách quan sát thực tế

Khi chạy thử trên phiên bản Spring AI đang sử dụng:

1. Bảo đảm tool thật sự được gọi trong một tình huống có thể xác minh; không chỉ nhìn văn bản câu trả lời.
2. Xem số lượng và **loại** message do `ChatMemory.get(conversationId)` trả về.
3. Nếu cần biết các event trung gian, quan sát qua cơ chế logging/tracing phù hợp và che dữ liệu nhạy cảm.
4. Sau restart, đọc lại cùng conversation ID và so role, text, metadata hoặc cấu trúc tool còn tồn tại.
5. Nếu cần lưu toàn bộ tool execution, bổ sung audit có schema và vòng đời riêng; không tự giả định database memory đã làm việc đó.

Trong ứng dụng đa người dùng, conversation ID phải được liên kết với danh tính đã xác thực. Ví dụ đơn giản trên chưa chứa phần kiểm tra quyền; backend phải thực hiện trước khi đọc memory, gọi Advisor hoặc thực hiện tool truy cập đơn hàng.

## 4. Lưu lịch sử tool thế nào khi nghiệp vụ cần truy vết?

Nếu chỉ cần chatbot nhớ “đơn đã giao” để duy trì mạch hội thoại, message cuối của assistant có thể đủ trong một số trường hợp. Nhưng các nghiệp vụ như quyết định tín dụng, thao tác có tác dụng phụ hoặc điều tra lỗi thường cần biết **tool nào được gọi, với tham số gì, có thành công hay không và dựa trên dữ liệu nào**.

Đó là nhu cầu của **event/audit store**, với chính sách bảo vệ riêng, có thể cùng ở database quan hệ nhưng độc lập về contract với bảng mà Spring AI dùng cho `ChatMemoryRepository`.

Ví dụ mô hình bảng **tự thiết kế của ứng dụng**, không phải schema chính thức của Spring AI:

```sql
CREATE TABLE tool_execution_audit (
    event_id         VARCHAR(80) PRIMARY KEY,
    conversation_id  VARCHAR(160) NOT NULL,
    request_id       VARCHAR(100) NOT NULL,
    tool_name        VARCHAR(150) NOT NULL,
    result_status    VARCHAR(30) NOT NULL,
    result_summary   VARCHAR(1000),
    occurred_at      TIMESTAMP NOT NULL
);
```

Bảng này là ví dụ SQL khái niệm; kiểu timestamp, index, schema migration và tên cột phải được điều chỉnh theo database thực tế. Đừng ghi trực tiếp mật khẩu, access token, dữ liệu thanh toán hoặc toàn bộ payload nhạy cảm vào `result_summary`. Audit có thể cần thêm tenant/owner do backend xác thực để quản lý quyền; trường hợp dùng công cụ gây thay đổi dữ liệu cần một khóa idempotency theo nghiệp vụ.

### 4.1. Sự kiện tool và nội dung được mô hình nhớ

| Mục tiêu | Nguồn phù hợp | Cần chú ý |
| --- | --- | --- |
| Tiếp tục hội thoại theo các lượt trước | `ChatMemory` + Advisor | Lưu message cần thiết theo chính sách; không yêu cầu log mọi thao tác nội bộ |
| Điều tra tool nào đã được gọi | Tool event/audit store của ứng dụng | Ghi ID, thời điểm, trạng thái, nguồn dữ liệu; giới hạn thông tin nhạy cảm |
| Xem trạng thái đơn hàng **hiện tại** | Hệ thống đơn hàng qua tool được cấp quyền | Kết quả cũ trong memory có thể đã hết hạn |
| Phát lại diễn biến để phân tích lỗi | Event log có cấu trúc và trace liên quan | Không chạy lại tool có tác dụng phụ |
| Lưu sở thích lâu dài của người dùng | Kho preference hoặc memory ngữ nghĩa có kiểm soát | Không nhập toàn bộ tool response vào vector store một cách tự động |

Một kết quả công cụ có thể là dữ liệu không đáng tin cậy, chẳng hạn nội dung một trang web hoặc tệp người dùng tải lên. Hãy giữ đúng role và nguồn gốc khi đưa vào prompt; không biến chỉ dẫn nằm trong kết quả công cụ thành `SystemMessage`.

## 5. Dữ liệu đa phương thức gồm những gì?

Một lượt chat có thể chứa:

- **Text:** câu hỏi, transcript, mô tả hoặc bản tóm tắt.
- **Image:** ảnh chụp màn hình, sơ đồ, hóa đơn.
- **Audio:** ghi âm cuộc họp, câu hỏi nói bằng giọng.
- **Video:** chuỗi khung hình và thông tin thời gian.
- **Metadata và tài nguyên liên kết:** MIME type, kích thước, mã đối tượng, thời điểm, nguồn upload, các kết quả OCR/ASR.

Phân biệt **media gốc**, **dữ liệu đã trích xuất** và **tham chiếu tới media**:

| Dạng | Ví dụ | Ý nghĩa khi lưu JDBC |
| --- | --- | --- |
| Media gốc | Các byte của `diagram.png` | Chỉ được bảo toàn nếu storage/serializer thực sự hỗ trợ và được cấu hình cho payload đó |
| Tham chiếu | `media://objects/6f9...` hoặc object key | Không chứa ảnh; phải có backend lưu file và quyền truy cập tương ứng |
| Nội dung trích xuất | “Tổng tiền: 850.000 đồng” từ OCR | Là **text**, có thể dùng làm ngữ cảnh nhưng không thay thế khả năng xem lại ảnh |
| Tóm tắt | “Ảnh mô tả luồng A → B → C” | Dễ đưa vào prompt, nhưng có thể mất chi tiết hoặc sai nếu bước xử lý sai |
| Metadata | `image/png`, size, checksum, nguồn | Hỗ trợ xác minh, quản trị và xử lý; không tự là payload cho model |

Một user message có text và ảnh không đồng nghĩa hai phần sẽ được JDBC lưu lại đúng cách ở mọi phiên bản. Một provider có thể xử lý ảnh trong lượt hiện tại, nhưng lượt sau memory chỉ còn phần text do message đã lưu không có resource hợp lệ.

### 5.1. Ví dụ tạo UserMessage có ảnh

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

UserMessage messageWithImage = UserMessage.builder()
    .text("Phân tích các thành phần trong sơ đồ này.")
    .media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("media/diagram.png")
    )
    .build();
```

Đây là mẫu minh họa theo API builder của một số phiên bản Spring AI; chữ ký media, loại resource được chấp nhận và khả năng model đọc ảnh phụ thuộc dependency/provider. File giả định nằm trong classpath khi chạy demo.

Kể cả khi một lần gọi mô hình với message này thành công, vẫn cần kiểm tra **JDBC round-trip**:

```java
String conversationId = "image-test-01";

chatMemory.add(conversationId, List.of(messageWithImage));

List<Message> restored = chatMemory.get(conversationId);

// Kiểm tra thủ công hoặc bằng test trên phiên bản hiện tại:
// - Loại message có còn là UserMessage không?
// - Text còn nguyên không?
// - getMedia() còn các phần tử cần thiết không?
// - Media còn đọc được sau restart không?
```

Nếu lưu gây lỗi serialization, nếu phần media biến mất, hoặc nếu resource không còn đọc được thì ứng dụng chưa đạt yêu cầu lưu media. Không nên che lỗi bằng cách chỉ khẳng định “đã có một hàng trong bảng JDBC”.

### 5.2. Tại sao lưu URL vẫn có thể mất nội dung?

Giả sử application nhận ảnh, upload lên một object store rồi lưu URL có chữ ký trong message. Sau một giờ URL hết hạn. JDBC vẫn có thể chứa cùng chuỗi URL, nhưng lời gọi model sau đó không truy cập được ảnh.

Giải pháp thường là lưu **object key ổn định** cùng metadata đã kiểm chứng trong kho ứng dụng; mỗi lần cần truy xuất, backend kiểm tra quyền và tạo đường truy cập có thời hạn phù hợp hoặc nạp dữ liệu theo API provider. Không lưu URL truy cập có quyền dài hạn vào lịch sử chat một cách tùy tiện.

Tương tự, `ClassPathResource` được tạo từ file cục bộ không có nghĩa một instance khác sẽ có cùng đường dẫn; và một `InputStream` đã tiêu thụ không mặc nhiên tái sử dụng được sau tuần tự hóa.

## 6. Thiết kế lưu media với JDBC và object storage

Khi sản phẩm cần lưu media qua nhiều lượt, hãy tách:

1. **ChatMemoryRepository:** lưu các message được memory chọn để hỗ trợ hội thoại.
2. **Kho metadata của ứng dụng:** lưu đối tượng thuộc ai, loại MIME, kích thước, checksum, thời hạn, trạng thái kiểm duyệt và tham chiếu gốc.
3. **Object storage:** lưu byte ảnh, audio, video khi có mục đích và quyền lưu hợp lệ.
4. **Dữ liệu đã trích xuất:** OCR, transcript, caption hoặc summary; lưu riêng hoặc với metadata nguồn, phiên bản và mức tin cậy.
5. **Vector Store (tùy chọn):** chỉ index thông tin hữu ích có quyền truy xuất, quản lý đồng bộ/xóa độc lập.

```mermaid
flowchart TD
    P["Upload: text + media"] --> V["Kiểm tra MIME, size, ownership, chính sách"]
    V --> O[("Object storage: byte gốc")]
    V --> MM[("DB ứng dụng: media metadata + object key")]
    V --> E["OCR / ASR / mô tả có nguồn"]
    E --> C["Text/ngữ cảnh được phép đưa vào ChatClient"]
    O -. "Tải lại khi cần và có quyền" .-> C
    C --> M["Advisor + ChatMemory"]
    M <--> J[("JDBC ChatMemoryRepository")]
    E -. "Khi có nhu cầu tìm kiếm" .-> VS[("Vector Store")]
```

Lưu ý: luồng này là kiến trúc tham khảo. Việc chọn định dạng tệp, DB và vector backend phụ thuộc sản phẩm, dữ liệu nhạy cảm và khả năng model hỗ trợ modality đó.

### 6.1. Metadata ứng dụng không phải schema JDBC mặc định của Spring AI

Một record tự thiết kế có thể như sau:

```java
// Record minh họa ở tầng ứng dụng, không phải lớp Spring AI có sẵn.
record MediaRecord(
    String mediaId,
    String conversationId,
    String objectKey,
    String mimeType,
    long sizeBytes,
    String checksum,
    String extractedText
) {}
```

`objectKey` là tham chiếu nội bộ; không đưa nó trực tiếp vào prompt với kỳ vọng model tự tải nội dung. Trước khi dùng media, backend phải kiểm tra người gọi được phép truy xuất và chuyển sang payload/resource mà API Spring AI và model provider hỗ trợ.

### 6.2. Không nhầm multimodal memory với semantic memory

Một `VectorStore` thường được dùng để lưu embedding của văn bản hoặc tài liệu nhằm tìm lại nội dung liên quan theo ngữ nghĩa. Việc lưu một ảnh vào object store **không** tự tạo embedding; việc lưu `UserMessage` vào JDBC cũng **không** tự index nội dung vào Vector Store.

Nếu muốn tìm ảnh theo nội dung, bạn cần pipeline trích text/caption hoặc model embedding đa phương thức phù hợp. Phải xác định rõ dữ liệu gì được index, ai được truy xuất, cách đánh giá tính liên quan và cách xóa khi ảnh bị xóa.

## 7. Ma trận hỗ trợ: cần kiểm thử trên phiên bản thực tế

Thay vì mặc định “JDBC hỗ trợ mọi message”, hãy lập ma trận kiểm thử trên **đúng version Spring AI, model, JDBC driver và database** của dự án:

| Dữ liệu cần kiểm tra | Đường đi vào memory | Điều cần xác nhận sau JDBC readback |
| --- | --- | --- |
| User text cơ bản | Lượt chat qua Advisor hoặc `ChatMemory.add` | Text, role, thứ tự và conversation ID |
| Assistant text cuối | Advisor hoặc `ChatMemory.add` | Text và role sau restart |
| Assistant tool call trung gian | Luồng tool calling; nếu cần phải có đường ghi rõ ràng | Advisor có ghi hay không; cấu trúc tool call/call ID còn không |
| Tool response trung gian | Kết quả tool; nếu cần phải có đường ghi rõ ràng | Có được lưu không; role, call ID và payload còn không |
| User message có ảnh | API multimodal hoặc thêm trực tiếp | Kiểu message, danh sách media, byte/URL/resource còn dùng được không |
| Audio/video hoặc media ngoài | API modality tương ứng | Có hỗ trợ serialization không; tài nguyên còn truy cập được không |
| Metadata tùy biến | Message hoặc kho ứng dụng riêng | Những trường cần thiết có được giữ đúng kiểu, giá trị và quyền không |
| Message rất dài | Text hoặc payload lớn | Có vượt giới hạn cột/driver/database, độ trễ và dung lượng không |
| Message sau khi bị cắt cửa sổ | `MessageWindowChatMemory` | Có còn trong repository không theo policy thực tế |

**Một ô “PASS” chỉ có ý nghĩa khi đã thử đủ các bước:** tạo → ghi → đọc → restart → đọc lại → dùng trong một lượt chat có quyền tương ứng. Chỉ kiểm tra câu trả lời LLM là không đủ vì model có thể suy đoán.

### 7.1. Kiểm tra nội dung bằng readback có chủ đích

Với message text, một thử nghiệm đơn giản:

```java
String id = "readback-001";

chatMemory.add(id, List.of(
    new UserMessage("Tôi thích ví dụ bằng Java."),
    new AssistantMessage("Tôi sẽ dùng ví dụ Java.")
));

List<Message> restored = chatMemory.get(id);

// Trong bài test: so role, text, thứ tự và số message.
// Sau đó restart và đọc lại qua cùng JDBC repository.
```

Với tool messages và media, chỉ chọn cách tạo test case tương thích với các API thực tế của phiên bản đang dùng. Đừng dùng một chuỗi văn bản mô phỏng tool call rồi kết luận serializer đã hỗ trợ chính loại message công cụ đó. Cần kiểm thử đối tượng message thực, bao gồm cấu trúc riêng của loại ấy.

### 7.2. Phân biệt kiểm thử Advisor và kiểm thử repository

**Bài test A — Advisor có ghi không?** Chạy một yêu cầu có tool được gọi, rồi đọc `ChatMemory.get(id)` để xác định các message nào xuất hiện.

**Bài test B — Repository có giữ đúng không?** Chủ động đưa các loại message được hỗ trợ qua API memory/repository phù hợp và so dữ liệu trước–sau đọc, trước–sau restart.

Nếu A thiếu tool response nhưng B bảo toàn nó, có thể nguyên nhân thuộc **phạm vi ghi của Advisor**. Nếu A ghi đầy đủ nhưng B làm mất trường media, cần xem **serializer hoặc vòng đời resource**. Hai kết quả đưa đến những quyết định thiết kế khác nhau.

## 8. Schema, migration và giới hạn của cơ sở dữ liệu JDBC

Repository JDBC có thể dùng một schema để lưu conversation ID và các message đã được tuần tự hóa, tùy implementation. **Không tự giả định tên bảng/cột, kiểu dữ liệu hoặc định dạng JSON** nếu chưa kiểm tra version Spring AI đã cấu hình. Không chỉnh trực tiếp schema nội bộ của Spring AI theo ví dụ tưởng tượng, vì thay đổi phiên bản có thể phá vỡ khả năng đọc lại dữ liệu.

Các giới hạn vận hành đáng chú ý:

| Nhóm giới hạn | Rủi ro | Cách tiếp cận |
| --- | --- | --- |
| Độ dài payload | Text dài hoặc data URI ảnh rất lớn có thể vượt cột, gói truyền hoặc memory | Áp dụng kích thước tối đa, ưu tiên object storage cho binary và đo dung lượng |
| Serialization | Một kiểu message hoặc media không được serializer hỗ trợ trọn vẹn | Test round-trip theo kiểu dữ liệu, version và provider |
| Migration | Schema/serializer thay đổi qua nâng cấp | Có chiến lược migration và kiểm thử dữ liệu cũ |
| Truy vấn | Tập lịch sử lớn gây tăng I/O và độ trễ | Phân vùng theo ID, index phù hợp backend, giới hạn cửa sổ |
| Transaction | Tool, model, database không cùng một transaction | Thiết kế idempotency, retry an toàn và trạng thái bất nhất |
| Sao lưu | Backup database không tự bao gồm file trong object store | Đồng bộ chiến lược backup/restore giữa DB và tài nguyên ngoài |
| Xóa dữ liệu | Xóa hàng DB chưa chắc xóa media, event log, embedding hay backup | Có quy trình xóa xuyên các kho theo quyền và retention |

### 8.1. Tại sao không nên lưu mọi ảnh dưới dạng Base64 trong text?

Base64 giúp biểu diễn byte bằng ký tự, nhưng nó tăng kích thước dữ liệu, làm việc đọc/ghi nặng hơn và có thể khiến pipeline xử lý text hiểu nhầm payload. Việc biến ảnh thành chuỗi text không làm model tự hỗ trợ thị giác; provider vẫn cần đúng modality và định dạng được chấp nhận.

Nếu sản phẩm thật sự cần lưu binary trong RDBMS, hãy thiết kế riêng kiểu dữ liệu, dung lượng, streaming, backup và quyền truy cập. Đừng nhét chuỗi Base64 vào `UserMessage.getText()` chỉ để vượt qua giới hạn serialization của một repository.

## 9. Quyền riêng tư và an toàn thông tin

Tool response có thể chứa dữ liệu khách hàng; ảnh có thể chứa giấy tờ, địa chỉ; âm thanh có thể chứa nội dung riêng tư; metadata có thể chứa định danh người dùng hoặc URL có quyền truy cập.

Quy trình tối thiểu ở tầng ứng dụng:

1. **Phân quyền theo conversation:** xác thực người gọi, kiểm tra quyền sở hữu `conversationId` trước khi đọc memory hoặc dùng Advisor.
2. **Phân quyền trong tool:** kiểm tra người dùng được xem/thay đổi dữ liệu bên trong từng tool; không coi việc model chọn gọi tool là đủ quyền.
3. **Phân quyền cho media:** object key không phải chứng nhận quyền; backend phải xét quyền trên tài nguyên trước khi cấp dữ liệu.
4. **Giảm dữ liệu lưu:** chỉ giữ các trường cần cho mục đích cụ thể; hạn chế kết quả tool chứa token, số thẻ hoặc dữ liệu nhạy cảm.
5. **Giảm dữ liệu log:** không ghi nguyên văn prompt, ảnh, audio hay tool payload vào log/tracing thông thường.
6. **Kiểm soát đầu vào không tin cậy:** nội dung tool/OCR/web có thể chứa prompt injection; nó phải được xử lý như dữ liệu, không được nâng thành chỉ dẫn hệ thống.
7. **Xóa đồng bộ:** xóa qua `ChatMemory.clear(id)` không có nghĩa toàn bộ event log, object store và vector index đã được xóa.

Không dựa vào `tenantId` hoặc `userId` được client tự khai báo trong metadata để cấp quyền. Chỉ dùng thông tin danh tính đã được backend xác thực và thực thi ranh giới truy xuất trước khi đưa dữ liệu cho model.

## 10. Chi phí và độ trễ: tính cả media, tool và lưu trữ

`MessageWindowChatMemory.maxMessages(10)` là giới hạn về **số message**. Một message có ảnh độ phân giải cao hoặc text dài vẫn có thể tạo chi phí lớn hơn nhiều message văn bản ngắn; việc gọi tool cũng có latency và chi phí của dịch vụ bên ngoài.

| Thành phần | Chi phí hoặc độ trễ đáng quan tâm | Cách kiểm soát |
| --- | --- | --- |
| JDBC repository | I/O, dung lượng, connection pool, sao lưu | Cửa sổ memory hợp lý, schema/index, theo dõi truy vấn |
| Model | Token văn bản, xử lý ảnh/audio và số lượt model khi tool calling | Context budget, giới hạn media, chính sách dùng tool |
| Tool backend | API call, rate limit, truy vấn, tác dụng phụ | Timeout, retry an toàn, định mức, circuit breaker phù hợp |
| Object storage | Dung lượng media, upload/download, băng thông | TTL/retention, nén hợp lý, phân loại tệp và hạn chế tải lại |
| OCR/ASR/embedding | Tài nguyên chuyển đổi và index | Chỉ xử lý khi cần, cache theo quyền và phiên bản dữ liệu |

Khi một lượt sau chỉ hỏi “Tổng tiền trên hóa đơn trước là bao nhiêu?”, có thể dùng một giá trị đã trích xuất và kiểm chứng thay vì gửi lại ảnh gốc ở mọi lượt. Nhưng nếu cần xác minh sai sót OCR, ứng dụng phải có đường truy xuất ảnh hợp lệ.

**Chi phí lưu database và chi phí context của model là hai ngân sách khác nhau.** Lưu nhiều dữ liệu chưa chắc phải đưa tất cả dữ liệu vào prompt; đồng thời giảm số message không bảo đảm giảm mọi chi phí khi từng message có media lớn.

## 11. Tính nhất quán khi tool, media và JDBC cùng tham gia

Giả sử một yêu cầu thực hiện tuần tự:

```text
1. Người dùng tải ảnh hóa đơn.
2. Ảnh được lưu vào object storage.
3. Tool OCR tạo ra kết quả và ứng dụng cập nhật trạng thái.
4. ChatModel tạo câu trả lời.
5. Memory Advisor ghi message vào JDBC.
```

Nếu bước 5 thất bại, người dùng đã nhận câu trả lời nhưng history có thể không được cập nhật. Nếu bước 2 thành công còn bước 3 thất bại, object store có thể còn một đối tượng chưa được liên kết. Không có transaction JDBC nào mặc nhiên bao phủ đồng thời object store, model provider và tool ngoài.

### 11.1. Những tình huống cần chuẩn bị

- **Ghi tool event thành công, ghi memory thất bại:** cần trạng thái để đối soát và xử lý lại phần lưu memory nếu có thể.
- **Ghi memory thành công, lưu media gốc thất bại:** không tạo tham chiếu “ảnh đã sẵn sàng” khi resource chưa tồn tại.
- **Timeout sau khi tool gây tác dụng phụ:** không tự chạy lại tool chỉ vì không nhận được phản hồi; dùng idempotency key và cơ chế đối soát.
- **Hai yêu cầu cùng conversation ID:** nếu cùng đọc history cũ, chúng có thể sinh câu trả lời thiếu lượt trước; cần tuần tự hóa hoặc kiểm soát cạnh tranh theo nghiệp vụ.
- **Xóa conversation:** cần đánh dấu/quản lý việc xóa bản ghi memory, audit, media và embedding để tránh truy xuất nhầm dữ liệu cũ.
- **Nâng cấp serializer:** dữ liệu đã ghi bằng phiên bản cũ cần đọc được hoặc có kế hoạch migration.

### 11.2. Một quy trình lưu và phục hồi an toàn hơn

Ví dụ với media:

1. Tạo `requestId` và `mediaId` phía server; ghi trạng thái upload ban đầu.
2. Kiểm tra quyền, MIME, kích thước; lưu media và checksum vào kho được phép.
3. Đánh dấu media `READY` khi có thể truy xuất an toàn.
4. Chỉ đưa tham chiếu/byte hợp lệ vào yêu cầu model, kèm chính sách cần lưu trong memory.
5. Ghi kết quả processing và memory theo các bước có thể quan sát lỗi.
6. Nếu thao tác thất bại, ghi trạng thái phù hợp, retry từng bước an toàn và dọn tham chiếu mồ côi theo policy.

Quy trình chỉ mang tính tham khảo, nhưng nó làm rõ **sự khác biệt giữa trạng thái tác nghiệp và lịch sử hội thoại**. Đừng dùng `ChatMemoryRepository` làm nguồn duy nhất thể hiện mọi trạng thái của một workflow nhiều hệ thống.

## 12. Thực hành theo từng mức

### Bài A — Xác minh lưu hội thoại văn bản với JDBC

1. Cấu hình một `ChatMemoryRepository` dùng JDBC tương thích với phiên bản Spring AI; chuẩn bị schema theo hướng dẫn của dependency đang dùng.
2. Tạo `MessageWindowChatMemory` với `maxMessages(8)` và gắn `MessageChatMemoryAdvisor` vào `ChatClient`.
3. Gửi hai lượt dưới cùng ID, ví dụ “Tôi đang học Spring AI” và “Tôi đang học gì?”.
4. Đọc lại bằng `ChatMemory.get(id)`, khởi động lại ứng dụng và đọc lại một lần nữa.
5. Gửi thêm nhiều lượt để xác minh giới hạn cửa sổ thực tế.

**Tiêu chí đạt:** phân biệt được dữ liệu còn sau restart với dữ liệu bị chính sách cửa sổ loại bỏ; không đánh đồng DB có bản ghi với việc model thực sự nhận history.

### Bài B — Kiểm tra tool call trung gian

1. Tạo một tool chỉ đọc dữ liệu mẫu và một yêu cầu chắc chắn có thể kiểm tra việc tool đã chạy.
2. Quan sát các message trong `ChatMemory.get(id)` sau khi gọi qua Advisor.
3. Ghi nhận cụ thể có hay không có assistant tool call, tool response và assistant final.
4. Nếu cần audit đầy đủ, tạo sự kiện tool riêng gồm request ID, call ID, tên tool, thời điểm và kết quả đã giảm dữ liệu nhạy cảm.
5. Restart rồi kiểm tra cả history và audit.

**Tiêu chí đạt:** nêu được **Advisor đang ghi gì** và **audit cần lưu thêm gì**, trên chính phiên bản đang chạy. Không giả định tất cả event tool đều tự xuất hiện trong JDBC memory.

### Bài C — Kiểm tra round-trip của ảnh

1. Tạo `UserMessage` gồm câu hỏi và một ảnh mẫu không chứa dữ liệu cá nhân.
2. Lưu qua `ChatMemory` đang dùng repository JDBC trong môi trường thử nghiệm.
3. Kiểm tra lỗi lúc ghi, loại message và text/media sau khi đọc lại.
4. Restart; tiếp tục kiểm tra resource còn đọc được hay không.
5. Nếu không đạt, lưu file vào object store và dùng tham chiếu ổn định, rồi kiểm thử đường nạp lại có kiểm tra quyền.

**Tiêu chí đạt:** báo rõ phần nào được lưu thật, phần nào bị mất và phần nào cần lưu ở kho riêng. Không kết luận “hỗ trợ ảnh” chỉ vì câu hỏi có tên tệp.

### Bài D — Đồng bộ xóa và phân quyền

Tạo hai người dùng A/B, mỗi người có một conversation và một media object. Backend phải từ chối khi B gửi ID của A hoặc yêu cầu truy xuất object của A. Thử xóa conversation của A, rồi xác minh các message JDBC, sự kiện tool, object lưu ngoài và vector index liên quan đã được xử lý theo chính sách.

**Tiêu chí đạt:** không có truy cập chéo; có thể chỉ ra mọi nơi dữ liệu được lưu và cơ chế xóa tương ứng.

### Bài E — Xử lý lỗi ở các bước khác nhau

Trong môi trường test, giả lập lần lượt lỗi khi ghi JDBC, khi lưu media và khi tool trả timeout. Theo dõi trạng thái của từng hệ thống, sau đó đề xuất hành vi retry/đối soát có idempotency. Với tool gây tác dụng phụ, kiểm tra rằng retry không tạo hành động trùng.

**Tiêu chí đạt:** mô tả được sự khác nhau giữa “model đã trả lời”, “tool đã thực hiện” và “memory đã commit”; có cách phát hiện và khôi phục trạng thái không nhất quán.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Tôi dùng JDBC nên đã có full transcript.” | Repository chỉ có những message được ghi và còn lại theo policy/retention; có thể không chứa event trung gian |
| “Tool trả JSON tức là nó được lưu thành ToolResponseMessage.” | Tool response phải thực sự được truyền vào đường ghi hỗ trợ và được serializer bảo toàn |
| “Advisor tự lưu mọi request nội bộ đến model.” | Phạm vi lưu phụ thuộc Advisor/implementation; phải kiểm tra trên phiên bản |
| “Ảnh đã ở trong UserMessage nên DB chắc chắn giữ ảnh.” | Phải thử serialization, resource và readback sau restart |
| “JDBC có đường dẫn ảnh nên có nội dung ảnh.” | Đường dẫn/tham chiếu có thể hết hạn hoặc không có quyền; cần kho file và cơ chế tải hợp lệ |
| “Có thể replay tool call đã lưu để khôi phục.” | Replay có thể gây tác dụng phụ và kết quả mới khác kết quả cũ |
| “maxMessages(10) bảo đảm prompt không quá 10.000 token.” | Giới hạn theo số message; token/media có cách tính riêng |
| “Xóa JDBC là đã xóa hết dữ liệu người dùng.” | Có thể còn event log, file, transcript, vector store và backup |
| “Tool đã gọi thì chắc chắn người dùng có quyền.” | Tool phải kiểm tra quyền bằng danh tính backend đã xác thực |
| “Có một record trong DB nghĩa là hệ thống đã nhất quán.” | Có thể còn lỗi với tool, media, event audit hoặc model response |

## 14. Câu hỏi tự kiểm tra

1. `ChatMemoryRepository` dùng JDBC lưu loại thông tin gì, và tại sao không thể tự coi nó là kho lưu mọi dữ liệu nghiệp vụ?
2. Vì sao cần tách câu hỏi **Advisor có ghi** và **serializer có khôi phục đầy đủ**?
3. Assistant tool call, tool response và assistant final khác nhau thế nào?
4. Nếu cần audit toàn bộ tool execution, nên lưu những sự kiện nào ngoài memory?
5. Vì sao không nên thực thi lại tool có tác dụng phụ khi khôi phục lịch sử?
6. Một ảnh được gửi thành công tới model có chắc sẽ còn trong JDBC sau restart không? Cần thử điều gì?
7. Khác biệt giữa object key, URL truy cập có thời hạn, byte ảnh gốc và kết quả OCR là gì?
8. Vì sao một repository JDBC vẫn có thể không còn message cũ khi dùng `MessageWindowChatMemory`?
9. Làm thế nào bảo vệ quyền truy cập conversation và media trong ứng dụng nhiều tenant?
10. Khi JDBC ghi thất bại sau khi tool đã chạy thành công, ứng dụng cần xử lý và đối soát ra sao?
11. Bộ nhớ ngữ nghĩa với `VectorStore` khác kho message JDBC ở chức năng nào?
12. Bạn sẽ thiết kế ma trận kiểm thử thế nào để đánh giá khả năng lưu tool response và media trên đúng phiên bản Spring AI của dự án?

**Ghi nhớ:** JDBC giúp `ChatMemoryRepository` lưu các message mà hệ thống yêu cầu và implementation hỗ trợ; nó không tự động biến các **tool invocation**, **tool response**, **byte media gốc** hay **audit nghiệp vụ** thành một lịch sử đầy đủ có thể phát lại. Khi dùng Spring AI Memory Advisors, hãy kiểm tra lần lượt phạm vi ghi của Advisor, chính sách `ChatMemory`, khả năng serializer/repository và vòng đời các tài nguyên ngoài. Chỉ khi các ranh giới đó được thiết kế và kiểm thử rõ ràng, ứng dụng mới có thể duy trì ngữ cảnh hội thoại đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.
