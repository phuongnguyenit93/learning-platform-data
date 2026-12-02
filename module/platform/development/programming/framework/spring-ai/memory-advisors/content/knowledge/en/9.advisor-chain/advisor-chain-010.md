# Kiểm soát thứ tự khi nhiều Advisor cùng sửa prompt

> **Chương:** Chuỗi Advisor  
> **Phạm vi:** Spring AI Memory Advisors — phối hợp `ChatClient` với `ChatMemory`, `ChatMemoryRepository`, Advisor thêm lịch sử hội thoại, Advisor truy xuất từ `VectorStore` và các Advisor xử lý đầu vào/đầu ra. Trọng tâm là **thứ tự thực thi**, **tác động dây chuyền lên prompt**, **phạm vi dữ liệu được ghi nhớ** và **cách chứng minh cấu hình đang chạy đúng**.

## Mục tiêu bài học

Một ứng dụng chat có thể cần nhiều bước trước khi gọi mô hình: xác minh câu hỏi, tải lịch sử hội thoại, tìm tài liệu liên quan, bổ sung hướng dẫn định dạng và ghi số liệu quan sát. Nếu nhiều Advisor cùng thay đổi prompt, kết quả phụ thuộc vào **Advisor nào nhìn thấy phiên bản nào của request**. Việc cấu hình đủ các Advisor chưa bảo đảm chúng phối hợp đúng.

Sau bài học, bạn có thể:

1. Giải thích `CallAdvisor`, `StreamAdvisor`, `ChatClientRequest`, `ChatClientResponse` và cơ chế gọi tiếp trong chuỗi.
2. Nêu chính xác quy tắc `getOrder()`: **giá trị nhỏ thực thi trước trên đường request; thứ tự ngược lại trên đường response**.
3. Biết vì sao thứ tự khai báo trong `defaultAdvisors(...)` không nên được dùng thay cho chính sách `getOrder()`.
4. Nhận diện xung đột khi memory, RAG, biến đổi câu hỏi, kiểm soát dữ liệu và logging cùng sửa/đọc prompt.
5. Viết Advisor có order tường minh và kiểm tra trình tự bằng sự kiện quan sát được.
6. Tổ chức quyền riêng tư, ngân sách token, xử lý lỗi và tính nhất quán trong một pipeline gồm nhiều Advisor.

**Ví dụ xuyên suốt:** người dùng từng nói “Tôi đang học Spring Boot” rồi hỏi “Tôi nên học tiếp phần nào?”. Ứng dụng dùng memory để lấy câu trước, RAG để tìm giáo trình và một Advisor khác để buộc câu trả lời có ví dụ Java. Nếu RAG tìm kiếm dựa trên câu hỏi mơ hồ trước khi thấy ngữ cảnh, nó có thể tìm tài liệu sai. Nếu hai Advisor cùng chèn lịch sử, prompt có thể dài và trùng lặp. Cần biết đường đi của request thay vì chỉ xem câu trả lời cuối.

## 1. Advisor Chain hoạt động ra sao?

`ChatClient` tạo một yêu cầu bao gồm prompt, các tùy chọn và ngữ cảnh xử lý. Framework đưa yêu cầu qua chuỗi Advisor. Mỗi Advisor có thể:

- Đọc hoặc biến đổi `ChatClientRequest` trước khi gọi thành phần kế tiếp.
- Dùng **Advisor context** để chuyển dữ liệu xử lý cho Advisor khác.
- Gọi `chain.nextCall(request)` trong luồng đồng bộ hoặc `chain.nextStream(request)` trong luồng streaming.
- Kiểm tra, biến đổi phản hồi khi lệnh gọi phía trong trả về.
- Chặn hoặc kết thúc sớm một lời gọi theo chính sách của Advisor, với trách nhiệm cung cấp phản hồi phù hợp.

Advisor ở cuối chuỗi do framework cung cấp thực hiện lời gọi tới `ChatModel`. Ở Spring AI 1.x/2.x, các interface trọng tâm gồm:

| Kiểu | Vai trò |
| --- | --- |
| `CallAdvisor` | Bao quanh một lần gọi đồng bộ bằng `adviseCall(request, chain)` |
| `StreamAdvisor` | Xử lý đường reactive/streaming qua `adviseStream(request, chain)` |
| `CallAdvisorChain` | Cho phép gọi bước kế tiếp bằng `nextCall(request)` |
| `StreamAdvisorChain` | Cho phép tiếp tục luồng bằng `nextStream(request)` |
| `ChatClientRequest` | Dữ liệu yêu cầu đang được Advisor xử lý, gồm prompt và context |
| `ChatClientResponse` | Dữ liệu phản hồi được chuyển ngược qua chuỗi |
| `getOrder()` | Khai báo thứ tự ưu tiên cho một Advisor |

Các API cụ thể của Spring AI có thay đổi giữa các bản phát hành. Ví dụ, phiên bản 1.0 đổi tên một số interface quanh chuỗi Advisor; không sao chép ví dụ của bản milestone cũ khi dự án dùng bản ổn định mới.

## 2. Quy tắc quan trọng nhất: order nhỏ chạy trước

Trong Spring AI, các Advisor được sắp theo giá trị trả về từ `getOrder()` theo cơ chế ưu tiên của Spring. **Giá trị càng nhỏ, ưu tiên càng cao và càng chạy sớm trên đường request**.

Ví dụ tự quy ước ba Advisor:

| Advisor | `getOrder()` | Trình tự đi vào mô hình | Trình tự đi ra từ mô hình |
| --- | ---: | ---: | ---: |
| A — kiểm tra đầu vào | 100 | 1 | 3 |
| B — thêm memory | 200 | 2 | 2 |
| C — thêm tri thức RAG | 300 | 3 | 1 |

```mermaid
flowchart LR
    U["ChatClient request"] --> A["A: order 100"]
    A --> B["B: order 200"]
    B --> C["C: order 300"]
    C --> L["ChatModel"]
    L -. "response" .-> C
    C -. "response" .-> B
    B -. "response" .-> A
    A -. "response" .-> U
```

Nhìn theo stack, diễn biến đồng bộ tương đương:

```text
request:
  A.before
    B.before
      C.before
        ChatModel.call

response:
      C.after
    B.after
  A.after
```

**Bẫy phổ biến:** “Advisor A chạy đầu tiên” có nghĩa A xử lý request trước tiên, **nhưng A cũng xử lý response sau cùng** nếu mỗi Advisor đều thực hiện logic cả trước và sau lời gọi `nextCall`. Không thể chỉ đặt một Advisor ở đầu chuỗi và kỳ vọng nó luôn chạy đầu tiên ở cả hai chiều.

### 2.1. Các hằng số Spring Ordered

- `Ordered.HIGHEST_PRECEDENCE` có giá trị nhỏ nhất, tương ứng ưu tiên cao nhất.
- `Ordered.LOWEST_PRECEDENCE` có giá trị lớn nhất, tương ứng ưu tiên thấp nhất.
- Giá trị càng lớn thì thực thi càng muộn trên đường request.
- **Nếu hai Advisor có cùng order, không được dựa vào trình tự tương đối của chúng.** Hãy gán giá trị khác nhau khi thứ tự thực sự ảnh hưởng đến kết quả.

Ví dụ, các giá trị `100`, `200`, `300` là con số minh họa do ứng dụng tự chọn; chúng không phải order mặc định của mọi Advisor có sẵn trong Spring AI. Muốn biết vị trí của một Advisor built-in, hãy xem `getOrder()` thực tế và khả năng cấu hình order theo phiên bản.

### 2.2. Thứ tự đăng ký không phải hợp đồng thứ tự chạy

Đoạn sau thể hiện thứ tự **khai báo**:

```java
ChatClient chatClient = builder
    .defaultAdvisors(advisorA, advisorB, advisorC)
    .build();
```

Nếu các Advisor có order tương ứng 300, 100, 200 thì trình tự request vẫn là **B → C → A** sau khi chain sắp theo `getOrder()`. Không sửa vấn đề thứ tự bằng cách đổi chỗ các đối số nếu giá trị order chưa thay đổi.

Thêm Advisor vào từng request hoặc qua `defaultAdvisors(...)` cũng không tạo ra một “chuỗi độc lập” ở ngoài cơ chế sắp xếp chung. Hãy kiểm tra toàn bộ tập Advisor có hiệu lực ở lời gọi thực tế, gồm các Advisor được Spring Boot hoặc framework tự đăng ký trong phiên bản đang dùng.

## 3. Hai Advisor cùng sửa prompt: tác động có tính dây chuyền

Giả sử prompt bắt đầu bằng:

```text
User: "Giải thích ChatMemory"
```

Advisor A thêm phần “Hãy trả lời bằng tiếng Việt”; Advisor B thêm “Kèm ví dụ Java”. Nếu cả hai **giữ nội dung đang có** và cùng áp dụng phép nối theo thứ tự, kết quả là:

```text
Sau A:
  Giải thích ChatMemory
  Hãy trả lời bằng tiếng Việt.

Sau B:
  Giải thích ChatMemory
  Hãy trả lời bằng tiếng Việt.
  Kèm ví dụ Java.
```

Nhưng nếu B tái tạo prompt từ một bản câu hỏi ban đầu hoặc ghi đè toàn bộ user message, câu do A thêm có thể biến mất. Thứ tự cũng quyết định:

1. Advisor tìm kiếm RAG dùng **câu hỏi ban đầu** hay một câu hỏi đã được biên tập thêm lịch sử.
2. Advisor giới hạn token đếm ngữ cảnh **trước** hay **sau** khi các nguồn memory/RAG được chèn.
3. Advisor kiểm duyệt có kiểm tra nội dung mới được bổ sung từ database hay chỉ kiểm tra text người dùng.
4. Advisor logging/metrics quan sát prompt ở giai đoạn nào.
5. Advisor lưu memory ghi **câu gốc** hay nội dung đã biến đổi, tùy implementation.

**Bài học:** muốn kiểm soát chuỗi phải xác định rõ từng Advisor **đọc trường nào**, **sửa trường nào**, **đòi hỏi dữ liệu từ bước trước nào**, và **có tác động phụ gì sau response**.

### 3.1. Tránh sửa lại từ bản request cũ

Mẫu sai về mặt ý tưởng:

```java
// MÃ MINH HỌA CÁCH LÀM SAI — có nguy cơ làm mất thay đổi trước đó.
ChatClientRequest original = requestCapturedAtStart;
return original.mutate()
    .prompt(newPromptBuiltFromOriginal)
    .build();
```

Nếu `requestCapturedAtStart` được giữ từ trước khi các Advisor khác chạy, Advisor này có thể đánh mất message hoặc context mới. Với những thay đổi tuần tự, hãy xây phiên bản tiếp theo **từ request hiện tại mà Advisor nhận được**; chỉ sửa phần mình sở hữu và giữ lại các trường không liên quan.

Nguyên tắc thiết kế:

- Ưu tiên thêm message hoặc phần ngữ cảnh có nguồn rõ ràng thay vì xóa toàn bộ prompt rồi tạo lại.
- Không nâng văn bản đến từ người dùng, vector store hoặc tool thành `SystemMessage` chỉ để tăng “độ ưu tiên”.
- Giữ role và thứ tự message khi thêm lịch sử hội thoại.
- Chỉ đưa nội dung phù hợp, đã được phân quyền vào prompt; một Advisor sửa prompt không nên tự bỏ qua kiểm soát quyền.

## 4. Ví dụ Java: tự kiểm tra thứ tự request và response

Để hiểu chắc cơ chế order, trước tiên viết một Advisor **chỉ ghi sự kiện** và không sửa prompt. Điều này tách vấn đề thứ tự thực thi khỏi yếu tố model có thể tạo câu trả lời khác nhau.

### 4.1. Tạo CallAdvisor có getOrder rõ ràng

```java
import java.util.List;

import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

final class TraceOrderAdvisor implements CallAdvisor {
    private final String name;
    private final int order;
    private final List<String> events;

    TraceOrderAdvisor(String name, int order, List<String> events) {
        this.name = name;
        this.order = order;
        this.events = events;
    }

    @Override
    public String getName() {
        return name;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        events.add("before:" + name);
        ChatClientResponse response = chain.nextCall(request);
        events.add("after:" + name);
        return response;
    }
}
```

Ở đây:

- `getOrder()` quyết định thứ tự, không phụ thuộc thứ tự code được liệt kê trong cấu hình.
- `chain.nextCall(request)` chuyển request tới Advisor tiếp theo hoặc mô hình.
- Phần trước `nextCall` chạy trên chiều request; phần sau chạy khi response đi ngược lên.
- Ví dụ không log prompt, token, tên người dùng hay dữ liệu riêng tư; chỉ ghi tên Advisor và hướng thực thi.

### 4.2. Cấu hình ba Advisor với order khác nhau

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.ai.chat.client.ChatClient;

List<String> events = new CopyOnWriteArrayList<>();

TraceOrderAdvisor first = new TraceOrderAdvisor("A", 100, events);
TraceOrderAdvisor second = new TraceOrderAdvisor("B", 200, events);
TraceOrderAdvisor third = new TraceOrderAdvisor("C", 300, events);

ChatClient client = ChatClient.builder(chatModel)
    // Đảo thứ tự đăng ký có chủ ý để chứng minh getOrder() mới quyết định.
    .defaultAdvisors(third, first, second)
    .build();

String answer = client.prompt()
    .user("Giải thích Spring AI Advisor Chain trong hai câu.")
    .call()
    .content();

System.out.println(events);
```

Khi lời gọi đồng bộ hoàn thành bình thường và các Advisor đều tiếp tục chuỗi, log sự kiện kỳ vọng:

```text
[before:A, before:B, before:C, after:C, after:B, after:A]
```

Nếu model phát sinh lỗi ở phía trong và exception được truyền ra, các dòng `after` ở ví dụ đơn giản có thể không xuất hiện vì chúng nằm sau `nextCall`. Trong mã quan sát thực tế, cân nhắc `try/finally` để ghi sự kiện kết thúc ngay cả khi có lỗi, không nhầm sự kiện `after` với việc mọi tác vụ đã thành công.

### 4.3. Một kiểm tra đơn vị hữu ích

Mục tiêu không phải assert nội dung tiếng Việt mà LLM sinh ra. Hãy assert **trình tự**:

```java
List<String> expected = List.of(
    "before:A",
    "before:B",
    "before:C",
    "after:C",
    "after:B",
    "after:A"
);

// Sau khi gọi client bằng ChatModel giả lập hoặc môi trường kiểm thử:
assertThat(events).containsExactlyElementsOf(expected);
```

Đoạn assert minh họa phong cách AssertJ; cần có dependency test phù hợp. Có thể dùng một fake `ChatModel` trả kết quả xác định để phép thử không tốn phí gọi LLM. Đây là kiểm thử giá trị vì nó xác nhận **hợp đồng thứ tự**, thay vì chỉ lặp lại cấu hình trong code.

## 5. Ví dụ Java: Advisor thực sự bổ sung nội dung vào prompt

Một Advisor tùy biến có thể sử dụng interface `BaseAdvisor` của các phiên bản Spring AI phù hợp để xử lý phương thức `before(...)` và `after(...)`. Ví dụ sau lấy user text từ **request hiện tại**, bổ sung yêu cầu mới rồi trả về request đã cập nhật:

```java
import org.springframework.ai.chat.client.advisor.api.AdvisorChain;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

final class AppendInstructionAdvisor implements BaseAdvisor {
    private final String name;
    private final int order;
    private final String instruction;

    AppendInstructionAdvisor(String name, int order, String instruction) {
        this.name = name;
        this.order = order;
        this.instruction = instruction;
    }

    @Override
    public String getName() {
        return name;
    }

    @Override
    public int getOrder() {
        return order;
    }

    @Override
    public ChatClientRequest before(
            ChatClientRequest request, AdvisorChain chain) {
        String currentText = request.prompt()
            .getUserMessage()
            .getText();

        String augmented = currentText
            + "\n\nYêu cầu trình bày bổ sung: " + instruction;

        return request.mutate()
            .prompt(request.prompt().augmentUserMessage(augmented))
            .build();
    }

    @Override
    public ChatClientResponse after(
            ChatClientResponse response, AdvisorChain chain) {
        return response;
    }
}
```

Sử dụng:

```java
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        new AppendInstructionAdvisor("language", 100,
            "Trả lời bằng tiếng Việt."),
        new AppendInstructionAdvisor("examples", 200,
            "Kèm ví dụ Java ngắn.")
    )
    .build();
```

Với order 100 trước 200, Advisor `examples` nhìn thấy request đã được Advisor `language` biến đổi. Ví dụ tập trung vào một user message dạng text; với multimodal message hoặc prompt có nhiều role, việc tái tạo text cần được thiết kế cẩn thận để không làm mất media, metadata hay chỉ dẫn hệ thống.

**Lưu ý:** các API `BaseAdvisor` và `Prompt.augmentUserMessage(...)` phụ thuộc phiên bản Spring AI. Đây là mẫu để hiểu phương pháp biến đổi request; khi triển khai, hãy kiểm tra chữ ký thực tế và thử prompt có nhiều message để xác nhận dữ liệu giữ nguyên.

### 5.1. Phần nào thuộc message, phần nào thuộc Advisor context?

| Loại dữ liệu | Nơi phù hợp | Vì sao |
| --- | --- | --- |
| Câu hỏi của người dùng | `UserMessage` trong prompt | Model cần đọc |
| Lịch sử chat phù hợp | Các `Message` qua memory Advisor | Giữ role, nội dung và diễn tiến hội thoại |
| Tài liệu RAG đã kiểm tra quyền | Context hoặc message mà RAG Advisor thêm vào prompt | Cho model nguồn tri thức ngoài |
| `conversationId` | Tham số/context của Advisor theo API | Dùng để chọn memory cần đọc/ghi |
| `requestId`, số đo latency, flag xử lý | Advisor context hoặc tầng quan sát | Điều phối và truy vết; thường không cần cho model |
| Quyền sở hữu cuộc hội thoại | Backend xác thực và ACL | Không nên dựa vào chỉ dẫn trong prompt để cấp quyền |

Advisor context và metadata của message là những cơ chế khác nhau. Nếu một Advisor cần truyền dữ liệu nội bộ sang Advisor sau, ưu tiên cơ chế context tương ứng với phiên bản thay vì chèn thông tin vận hành vào user text rồi buộc model nhìn thấy.

## 6. Chuỗi Memory Advisor và RAG Advisor

Khi kết hợp `MessageChatMemoryAdvisor` với `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor`, hai nguồn ngữ cảnh đi vào prompt:

1. **Lịch sử hội thoại** từ `ChatMemory` / `ChatMemoryRepository`, thường truy xuất theo `conversationId`.
2. **Tài liệu liên quan** từ `VectorStore` hay hệ thống RAG, truy xuất theo câu hỏi hoặc truy vấn đã biến đổi.

Ví dụ khái niệm:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build(),
        QuestionAnswerAdvisor.builder(vectorStore).build()
    )
    .build();

String answer = chatClient.prompt()
    .user("Tôi nên học phần nào tiếp theo?")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Giả định `chatMemory`, `vectorStore`, `chatModel` đã được cấu hình đúng. Lời gọi trên **chỉ thể hiện cách đăng ký**; để biết trình tự thực thi phải xét `getOrder()` của từng instance. Không mặc định phần đứng trước trong mã Java luôn được thực thi trước.

### 6.1. Tình huống RAG chạy trước Memory

Người dùng hỏi “Nó có yêu cầu prerequisite nào?” sau một cuộc chat về Spring Boot. Nếu RAG chạy trước khi câu hỏi được diễn giải cùng lịch sử, tìm kiếm có thể chỉ dựa trên từ “nó” và trả tài liệu không liên quan.

Tuy nhiên, việc đưa toàn bộ lịch sử vào prompt trước RAG cũng **chưa chắc** làm truy vấn tìm kiếm tốt hơn: RAG Advisor có thể vẫn lấy đúng text của câu hỏi hiện tại để tìm kiếm, hoặc có chính sách query riêng. Khi cần câu hỏi độc lập ngữ cảnh, thiết kế rõ **bước viết lại truy vấn** có dùng history và truyền kết quả tới retriever.

### 6.2. Tình huống Memory chạy trước RAG

Ưu điểm tiềm năng là những Advisor sau có thể thấy context được bổ sung. Mặt trái: nếu retriever sử dụng nguyên prompt đã kéo dài, nội dung lịch sử có thể làm nhiễu embedding hoặc tăng lượng dữ liệu đưa vào tìm kiếm. Bạn cần xác định **trường nào RAG thật sự dùng làm query** và đánh giá bằng dữ liệu thực.

### 6.3. Hai Advisor cùng chèn cùng một thông tin

Nếu có cả `MessageChatMemoryAdvisor` và một memory Advisor truy xuất ngữ nghĩa từ `VectorStore`, một sở thích cũ của người dùng có thể xuất hiện từ cả history gần đây lẫn kết quả tìm kiếm. Kèm thêm `QuestionAnswerAdvisor` lấy tài liệu trùng nội dung, prompt có nguy cơ chứa nhiều bản gần giống nhau.

Hậu quả:

- Tăng số token và chi phí.
- Mô hình có thể xem dữ liệu lặp là bằng chứng mạnh hơn thực tế.
- Khó xác định câu trả lời đang dựa vào nguồn nào.
- Các bản cập nhật cũ mới mâu thuẫn có thể gây lỗi ngữ cảnh.

Chọn nguồn theo vai trò, đặt quy tắc deduplication/ưu tiên dữ liệu mới có nguồn gốc rõ ràng và đo chất lượng truy xuất. Thứ tự Advisor chỉ là một phần của bài toán; **dữ liệu được truy xuất và cách ghép prompt** quan trọng không kém.

## 7. Một pipeline mẫu: xác thực, memory, RAG, budget và response

Không có thứ tự duy nhất tối ưu cho mọi ứng dụng. Một thiết kế tham khảo:

```mermaid
flowchart TD
    HTTP["HTTP request"] --> AUTH["Backend: xác thực + kiểm tra quyền sở hữu conversation"]
    AUTH --> A["Advisor A: chuẩn hóa/đánh dấu yêu cầu (order 100)"]
    A --> B["Advisor B: memory theo conversation (order 200)"]
    B --> C["Advisor C: tìm nguồn tri thức (order 300)"]
    C --> D["Advisor D: kiểm soát nội dung/token trước model (order 400)"]
    D --> MODEL["ChatModel"]
    MODEL --> D
    D --> C
    C --> B
    B --> A
    A --> RESPONSE["Ứng dụng trả response"]
```

Các order trên **chỉ là giả định** để giải thích thứ tự. Các Advisor built-in có order mặc định riêng và các interface điều chỉnh order theo phiên bản; không thể đảm bảo pipeline hình vẽ chỉ bằng cách liệt kê chúng theo đúng thứ tự trong `defaultAdvisors(...)`.

### 7.1. Vì sao quyền truy cập đặt trước pipeline?

Nếu `MessageChatMemoryAdvisor` đọc history theo ID trước khi backend kiểm tra chủ sở hữu, các message của người khác có thể đã bị đưa vào prompt. Tương tự, một RAG Advisor thiếu filter tenant/user có thể lấy dữ liệu không thuộc quyền. Chỉ thêm một Advisor “dặn LLM không tiết lộ” sau khi đã truy xuất dữ liệu không giải quyết lỗi quyền truy cập.

Nên xác thực ở service/controller, xác minh quyền với `conversationId` và áp dụng filter backend trong vector store. Advisor bảo vệ nội dung có thể là một lớp bổ sung nhưng không thay thế kiểm soát truy cập dữ liệu.

### 7.2. Vì sao kiểm soát token nên quan sát cuối đường request?

Giả sử Advisor giới hạn độ dài chạy **trước** memory và RAG; nó đo prompt gốc chỉ 100 token. Sau đó memory thêm 3.000 token, RAG thêm 5.000 token. Phép đo ban đầu không cho biết prompt cuối có vượt giới hạn model hay ngân sách chi phí hay không.

Muốn đo **toàn bộ** đầu vào, hãy đo sau khi các bước thêm ngữ cảnh hoàn thành và trước lời gọi model. Nếu cần cắt ngắn, quy tắc cắt phải tôn trọng role, nguồn dữ liệu và thông tin quan trọng; tránh xóa tùy tiện system message hoặc tool-call/response tương ứng.

### 7.3. Vì sao output guardrail cũng liên quan order?

Advisor có order thấp nằm ngoài lớp, nên trên đường response nó chạy **sau** các Advisor có order cao. Nếu output guardrail phải kiểm tra **phản hồi cuối cùng đã được các Advisor phía trong xử lý**, việc đặt nó ở lớp ngoài có thể hợp lý. Nếu một Advisor khác còn sửa response phía ngoài guardrail, kết quả cuối lại chưa chắc đã được guardrail nhìn thấy.

Hãy kiểm tra đường response thật. Khi cả đầu vào và đầu ra đều cần kiểm soát ở những vị trí khác nhau, có thể cần hai Advisor có order khác nhau hoặc thiết kế phối hợp thông qua Advisor context.

## 8. Lỗi và short-circuit làm thay đổi đường đi

Advisor không nhất thiết phải gọi bước tiếp theo. Một Advisor có thể từ chối yêu cầu hoặc trả phản hồi theo chính sách của nó. Khi đó:

```text
Request -> A -> B (chặn, không gọi nextCall)
Không gọi C và không gọi ChatModel.
Response của B -> A -> caller
```

Những hệ quả cần tính tới:

- Advisor phía trong B không có cơ hội sửa prompt hay ghi metrics.
- Memory Advisor nằm phía trong B có thể không thấy lượt bị chặn; memory nằm bên ngoài có thể có hành vi khác. Phải kiểm tra chính sách lưu lượt bị từ chối.
- Một exception có thể bỏ qua logic sau `nextCall` nếu Advisor không xử lý bằng `try/finally`.
- Tự gọi `nextCall` hai lần có thể gây hai lần model invocation, tăng phí hoặc lặp tool có tác dụng phụ. Chỉ làm vậy khi chủ đích thuật toán rõ ràng và đã xử lý idempotency.

Trong ví dụ `TraceOrderAdvisor`, mỗi `adviseCall` gọi `nextCall` đúng một lần rồi trả về response. Đó là điểm khởi đầu an toàn cho Advisor đơn giản.

### 8.1. Một Advisor sửa cùng lúc request và response

Một lớp “A” có thể:

1. Thêm chỉ dẫn vào request.
2. Gọi chuỗi tiếp theo.
3. Chỉnh định dạng response khi nó trở về.

Do cơ chế stack, nếu B chạy bên trong A và cũng chỉnh response, thứ tự chỉnh response là **B rồi A**. Nếu hai Advisor đều buộc JSON hoặc thay nội dung trả về bằng một bản tóm tắt khác, Advisor ngoài có thể ghi đè kết quả phía trong. Hãy ghi rõ ai sở hữu định dạng kết quả và tránh nhiều bước độc lập cùng “sửa toàn bộ câu trả lời”.

## 9. Tool Calling Advisor cũng tham gia thứ tự chuỗi

Trong các phiên bản Spring AI mới, `ToolCallingAdvisor` có thể được `ChatClient` tự đăng ký để xử lý vòng lặp gọi công cụ. Một lượt người dùng đôi khi làm mô hình gọi tool rồi quay lại mô hình nhiều lần. Vị trí của Advisor so với vòng lặp này rất quan trọng:

- **Advisor nằm ngoài vòng lặp** thường quan sát/bao một request người dùng và phản hồi sau khi tool loop hoàn tất.
- **Advisor nằm bên trong vòng lặp** có thể chạy ở từng lần trao đổi giữa model và tool, tùy cách triển khai.
- Nếu memory Advisor vô tình chạy trong mỗi lần lặp, có thể phát sinh hành vi lưu/ghép context khác kỳ vọng.
- Nếu một Advisor kiểm tra response chỉ nằm ngoài loop, nó có thể không quan sát từng đoạn tool response trung gian.

Một số phiên bản Spring AI có tham số cấu hình order cho `ToolCallingAdvisor`; không áp một giá trị mặc định từ bài viết khác vào mọi phiên bản. Kiểm tra cấu hình thực tế nếu hệ thống có tools, đặc biệt khi muốn audit từng tool call hoặc thêm điều kiện kiểm tra ở mỗi vòng.

**Lưu ý về nâng cấp:** trong tài liệu Spring AI 2.1, `MessageChatMemoryAdvisor` được đánh dấu deprecated để hướng tới các Session Advisors. Các dự án dùng 1.x/2.0 có thể vẫn dùng cách cũ; khi chuyển sang session API, cần kiểm tra lại vị trí và ngữ nghĩa ghi bộ nhớ, không chỉ đổi tên lớp.

## 10. Streaming và Call API phải được kiểm tra riêng

Luồng `call()` và `stream()` có hệ thống interface tương ứng, nhưng bạn không nên tự cho rằng một Advisor chỉ triển khai `CallAdvisor` sẽ được chạy theo đúng cách trong streaming.

| Khía cạnh | Đồng bộ | Streaming |
| --- | --- | --- |
| Interface điển hình | `CallAdvisor` | `StreamAdvisor` |
| Gọi bước tiếp theo | `nextCall(request)` | `nextStream(request)` |
| Phản hồi | Một kết quả | Dòng các phần phản hồi |
| Trường hợp cần kiểm tra | Gọi tiếp/short-circuit, exception, thứ tự | Subscription, kết thúc/hủy dòng, aggregation, retry, ghi memory |
| Tác động với memory | Lưu lượt sau xử lý theo Advisor | Thời điểm/điều kiện lưu có thể khác khi stream bị ngắt |

Một Advisor cần vận hành ở cả hai chế độ nên triển khai API phù hợp và có kiểm thử tương ứng. Đừng chặn thread hoặc gom toàn bộ dòng thành một chuỗi trong mọi trường hợp chỉ để tái sử dụng mã đồng bộ, vì điều đó có thể làm mất lợi thế streaming hoặc thay đổi đặc tính độ trễ.

Nếu người dùng đóng kết nối giữa chừng, phải xác định ứng dụng xem lượt chat đã hoàn thành chưa, đoạn nào cần lưu vào `ChatMemoryRepository` và cách tránh ghi một câu trả lời bị cắt như một response hoàn chỉnh.

## 11. Quan sát trình tự mà không làm lộ dữ liệu

Khi một câu trả lời không đúng ngữ cảnh, hãy quan sát **đường đi** thay vì chỉ suy đoán:

| Cần biết | Dấu hiệu có thể ghi nhận an toàn |
| --- | --- |
| Advisor nào chạy | `getName()` và `getOrder()` |
| Thứ tự chiều request/response | Marker trước/sau `nextCall` |
| Cửa sổ memory thay đổi ra sao | Số message được lấy/ghi; tên/loại message |
| RAG truy xuất gì | Số kết quả, nguồn ID được phép, score/range phù hợp |
| Prompt dài bao nhiêu | Token hoặc độ dài ước tính trước/sau các bước |
| Có lời gọi model/tool lặp không | Số lần gọi, request ID, trạng thái và độ trễ |
| Có response bị chặn không | Mã trạng thái và lý do đã giảm dữ liệu nhạy cảm |

Tránh log nguyên văn history, prompt, tệp media, PII, token bí mật hoặc toàn bộ kết quả tool. Nếu cần debug nội dung trong môi trường kiểm thử, dùng dữ liệu giả và giới hạn truy cập log. Với môi trường thật, ưu tiên metric/tracing đã được kiểm soát.

### 11.1. Kiểm tra prompt cuối, không chỉ prompt đầu

Một Advisor logging ở order 50 có thể nhìn thấy request **trước** memory và RAG. Logger chạy ở order 500 có thể thấy request đã được bổ sung history và tài liệu. Hai logger nhìn thấy số token khác nhau nhưng không có logger nào nhất thiết báo sai.

Muốn biết chính xác request đi vào model, cần điểm quan sát gần cuối đường request, đồng thời tránh đưa nội dung nhạy cảm vào logs. Nếu logging Advisor có logic sau `nextCall`, hãy nhớ chiều response đi theo thứ tự ngược.

### 11.2. Xem toàn bộ tập Advisor hiệu lực

Hệ thống có thể có:

- Advisor mặc định khai báo khi tạo `ChatClient`.
- Advisor được thêm riêng cho một lần `prompt().advisors(...)`.
- Advisor được cấu hình/đăng ký tự động bởi framework hoặc tích hợp công cụ.
- Advisor tùy biến dùng chung giữa nhiều service.

Khi thấy trình tự khác mong đợi, kiểm tra các nguồn này và `getOrder()` thực tế, đừng chỉ xem danh sách trong một đoạn cấu hình.

## 12. Những xung đột thứ tự thường gặp

| Tình huống | Sai lệch có thể xảy ra | Hướng khắc phục |
| --- | --- | --- |
| Hai Advisor cùng order | Trình tự tương đối không ổn định | Đặt order khác nhau; dùng test sự kiện |
| RAG dùng câu hỏi “nó là gì?” trước bước viết lại truy vấn | Truy xuất tài liệu sai chủ đề | Thiết kế query rewriting dùng history trước retrieval; kiểm tra query thật |
| Cắt token trước memory/RAG | Prompt cuối vẫn vượt budget | Đo/ngân sách sau khi ghép mọi nguồn cần thiết |
| Hai Advisor cùng nối lịch sử | Prompt lặp và tốn token | Xác định một nguồn chịu trách nhiệm history; khử trùng lặp có chủ đích |
| Một Advisor tạo prompt mới từ bản cũ | Mất message do Advisor trước thêm | Dùng request hiện tại và sửa đúng phần sở hữu |
| Guardrail chạy sai vị trí trên chiều response | Phản hồi cuối bị biến đổi sau kiểm tra | Xem chiều đảo ngược và đặt guardrail phù hợp |
| Logger đặt trước bước che dữ liệu | Log vô tình ghi nội dung nhạy cảm | Không log raw prompt; che dữ liệu trước các sink quan sát |
| Advisor bất ngờ không chạy | Bước trước short-circuit hoặc ném lỗi | Ghi dấu vết trước/sau, xác định nơi dừng |
| Tool loop tạo nhiều lần gọi model | Chi phí tăng hoặc bộ nhớ/tool event không như mong đợi | Kiểm tra vị trí relative với ToolCallingAdvisor |
| Tự ghi `ChatMemory.add` trong khi memory Advisor cũng ghi | Duplicate message, cửa sổ tràn nhanh | Quy định một nơi ghi mỗi lượt; kiểm thử readback |
| Hai request cùng conversation chạy song song | History thiếu lượt trước hoặc sai thứ tự | Tuần tự hóa theo ID hoặc thiết kế kiểm soát cạnh tranh |
| Dữ liệu RAG/memory bị trộn tenant | Lộ ngữ cảnh của người khác | Phân quyền trước truy xuất và lọc ở backend; không giao cho prompt |

## 13. Thiết kế thứ tự cho an toàn, chi phí và tính nhất quán

### 13.1. Quyền riêng tư

Khi sử dụng `ChatMemory` và `VectorStore`, mỗi lần truy xuất phải biết ai là chủ sở hữu dữ liệu. Backend phải xác thực người dùng và kiểm tra quyền của `conversationId` trước khi gọi client. Bộ lọc vector store cần dùng `tenantId`/`userId` do server xác nhận. Không dựa vào một Advisor chạy cuối để “xóa” bí mật vốn đã lọt vào một prompt trước đó.

Nếu một Advisor thêm metadata như `userId` vào prompt, điều đó không thay thế ACL. Metadata nội bộ dùng để điều phối nên lưu trong context hoặc dữ liệu nghiệp vụ tương ứng, không tự động trình bày cho mô hình.

### 13.2. Ngân sách context và chi phí

Chi phí tăng khi memory, retrieval và tools cùng thêm dữ liệu. Một budget cần tính cả system instructions, history, câu hỏi hiện tại, RAG chunks, tool responses và phần token dự kiến cho câu trả lời.

Một chính sách tham khảo:

1. Xác định giới hạn token của model và ngân sách chi phí cho mỗi lượt.
2. Hạn chế số message bằng `MessageWindowChatMemory` nhưng không coi số message là số token.
3. Giới hạn số đoạn RAG, kích thước và mức liên quan; lọc nguồn theo quyền.
4. Ưu tiên bỏ trùng và nội dung không cần thiết trước khi cắt message có giá trị.
5. Đặt một bước kiểm tra tổng hợp **sau** các bước bổ sung ngữ cảnh cần thiết.
6. Theo dõi số lần model/tool được gọi khi chuỗi có retry hoặc loop.

### 13.3. Tính nhất quán khi ghi memory

Memory Advisor có thể ghi history sau khi model trả lời. Một Advisor khác có thể chặn lời gọi, sửa response hoặc ném lỗi. Hãy quyết định rõ:

- Có lưu câu hỏi bị từ chối hay không?
- Nếu model đã trả lời nhưng response bị lọc, memory lưu câu nào?
- Nếu ghi vào repository thất bại sau khi đã xử lý, API báo trạng thái nào?
- Khi stream bị ngắt, có lưu response chưa hoàn chỉnh không?
- Nếu retry cùng `turnId`, làm sao tránh hai bản ghi?

Các quyết định này phụ thuộc vị trí Advisor, implementation memory, repository và chính sách ứng dụng. Không có order nào tự tạo transaction bao phủ LLM, database và tool ngoài.

## 14. Thực hành theo thứ tự

### Bài A — Chứng minh getOrder quyết định thứ tự

1. Tạo ba `TraceOrderAdvisor` với order `300`, `100`, `200` nhưng đăng ký theo thứ tự `C, A, B`.
2. Gửi một request qua `call()` bằng model giả lập.
3. Xác minh log là `before:A, before:B, before:C, after:C, after:B, after:A`.
4. Đổi giá trị order của A và C, chạy lại và so sánh.
5. Thử hai Advisor cùng order; ghi nhận rằng cấu hình như vậy **không có hợp đồng thứ tự ổn định**.

**Tiêu chí đạt:** giải thích được vì sao đăng ký theo danh sách không thay thế `getOrder()`, và vì sao chiều response đảo ngược.

### Bài B — Quan sát hai Advisor cùng sửa prompt

1. Tạo Advisor thêm chỉ dẫn tiếng Việt và Advisor thêm yêu cầu ví dụ Java.
2. Dùng một điểm quan sát kiểm thử để ghi lại **user text sau từng bước**, với dữ liệu giả.
3. Đổi order và so kết quả cuối; nếu cả hai nối thêm nội dung, giải thích khác biệt về vị trí các đoạn.
4. Tạo một biến thể cố tình dựng prompt từ bản cũ và quan sát nội dung bị mất.
5. Sửa biến thể để luôn dùng request mới nhất và giữ nguyên dữ liệu của bước trước.

**Tiêu chí đạt:** chỉ ra được cơ chế gây mất dữ liệu hoặc ghi đè khi nhiều Advisor cùng biến đổi prompt.

### Bài C — Kết hợp memory và RAG

1. Lưu một lượt trước đó “Tôi đang học Spring Boot” theo conversation ID A.
2. Gửi câu “Tôi nên học gì tiếp theo?” với memory Advisor và một RAG Advisor.
3. Quan sát history được đưa vào prompt và câu truy vấn RAG thực sự dùng.
4. Thử bước viết lại truy vấn dựa trên history trước truy xuất; so chất lượng tài liệu tìm được.
5. Thử conversation ID B khác và bảo đảm không có dữ liệu của A bị truy xuất.

**Tiêu chí đạt:** chứng minh việc ghép history và việc tạo query truy xuất là hai trách nhiệm riêng; phân quyền có hiệu lực.

### Bài D — Kiểm soát token và chỗ đặt guardrail

1. Tạo memory gồm vài message dài và RAG trả nhiều đoạn tài liệu giả.
2. Đo độ dài/ngân sách trước khi các Advisor thêm ngữ cảnh, rồi sau khi hoàn tất.
3. Đặt Advisor kiểm tra budget ở hai vị trí khác nhau để thấy khác biệt.
4. Tạo hai Advisor xử lý response, quan sát chiều chạy ngược.
5. Xác định vị trí guardrail hợp lý để kiểm tra phiên bản response mà ứng dụng sẽ trả.

**Tiêu chí đạt:** có bằng chứng điểm đo cuối bao quát các nguồn ngữ cảnh và hiểu guardrail phụ thuộc thứ tự chiều response.

### Bài E — Chặn sớm, exception và streaming

1. Thêm một Advisor chặn request theo điều kiện kiểm thử; quan sát các bước nào không chạy.
2. Giả lập `nextCall` ném exception, kiểm tra sự kiện ghi bằng `finally`.
3. Thử `stream()` với Advisor có hỗ trợ `StreamAdvisor`.
4. Ngắt luồng khi chưa hoàn tất và xem chính sách lưu memory thực tế.
5. Đọc `ChatMemory.get(id)` để biết message nào đã được ghi, không suy từ phần văn bản streaming đã hiển thị.

**Tiêu chí đạt:** mô tả rõ trường hợp Advisor không tiếp tục chuỗi, exception và stream hủy giữa chừng.

## 15. Câu hỏi tự kiểm tra

1. Vì sao `getOrder()=100` được thực thi trước `getOrder()=200` trên chiều request nhưng sau nó trên chiều response?
2. Hai Advisor cùng `getOrder()` có được bảo đảm chạy theo thứ tự đăng ký trong `defaultAdvisors(...)` không?
3. Nếu một Advisor không gọi `chain.nextCall(request)`, những gì xảy ra với các Advisor phía trong?
4. Vì sao không được tái tạo prompt từ bản request cũ khi các Advisor trước đã chỉnh sửa?
5. Kết hợp `MessageChatMemoryAdvisor` và `QuestionAnswerAdvisor` có thể gây trùng ngữ cảnh thế nào?
6. Tại sao thêm memory trước RAG chưa chắc làm câu truy vấn RAG hiểu đúng đại từ “nó”?
7. Nếu cần cắt token theo tổng context, Advisor kiểm tra nên quan sát ở đâu trên chiều request?
8. Một output guardrail đặt ở order thấp sẽ quan sát response lúc nào so với các Advisor khác?
9. Đặt `ToolCallingAdvisor` ở vị trí khác có thể thay đổi số lần Advisor quan sát một lượt chat như thế nào?
10. Vì sao `call()` chạy đúng không chứng minh `stream()` cũng có cùng hành vi?
11. Vì sao kiểm tra quyền sở hữu conversation phải xảy ra trước khi memory/RAG truy xuất dữ liệu?
12. Bạn sẽ xác minh thứ tự bằng test như thế nào mà không phụ thuộc nội dung LLM?
13. Trường hợp nào cần lưu một câu trả lời đã bị Advisor bên ngoài chặn/sửa, và ai quyết định?

**Ghi nhớ:** `Advisor Chain` là một chuỗi xử lý **có thứ tự theo `getOrder()`**: **giá trị nhỏ chạy trước trên request, chạy sau trên response**. Khi nhiều Advisor cùng sửa prompt, hãy khai báo rõ ai sở hữu từng phần nội dung, dùng request mới nhất, tránh order trùng khi có phụ thuộc, quan sát prompt sau các bước memory/RAG, kiểm thử cả lời gọi đồng bộ lẫn streaming và bảo vệ quyền truy xuất ngay từ backend. Chọn thứ tự đúng giúp ngữ cảnh hội thoại trong Spring AI được bổ sung có kiểm soát, tiết kiệm token và nhất quán hơn khi lưu và truy xuất qua `ChatMemoryRepository`.

## Tài liệu tham khảo

- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): order, vòng đời request/response, CallAdvisor/StreamAdvisor và các ví dụ Advisor tùy biến.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `defaultAdvisors(...)`, tham số Advisor và tích hợp Memory/RAG.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): vị trí Advisor quanh vòng lặp tool calling.

*Tên lớp, trạng thái deprecated và cơ chế tự đăng ký có thể thay đổi theo phiên bản Spring AI; luôn đối chiếu tài liệu đúng version trước khi triển khai.*
