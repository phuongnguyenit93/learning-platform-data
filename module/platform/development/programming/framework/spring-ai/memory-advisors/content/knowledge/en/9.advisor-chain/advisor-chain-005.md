# Thứ tự xử lý yêu cầu đi vào và phản hồi đi ra

Khi một ứng dụng Spring AI dùng nhiều **Advisor** trên cùng **ChatClient**, thứ tự các Advisor quyết định ngữ cảnh mà mỗi thành phần nhìn thấy, Prompt cuối cùng được gửi đến mô hình và những gì xảy ra với phản hồi trước khi nó tới người dùng. Một sai lệch nhỏ có thể khiến hệ thống truy xuất tài liệu bằng câu hỏi chưa được bổ sung ngữ cảnh, ghi vào ChatMemory một phiên bản phản hồi khác với phản hồi hiển thị, hoặc ghi log những thông tin mà ứng dụng muốn che.

Bài học thuộc chương **Chuỗi Advisor** của **SPRING_AI_MEMORY_ADVISORS**. Trọng tâm là **thứ tự xử lý yêu cầu đi vào và phản hồi đi ra**, liên hệ với ChatMemory, ChatMemoryRepository, bộ nhớ cửa sổ, Vector Store, phân quyền, chi phí và tính nhất quán của ứng dụng hội thoại.

Sau bài học, bạn sẽ có thể đọc sơ đồ thực thi Advisor, lý giải vì sao thứ tự xử lý phản hồi ngược với yêu cầu trong chuỗi quanh lời gọi, cấu hình và quan sát chuỗi Advisor có chủ đích, cũng như kiểm tra các tình huống có streaming, gọi công cụ và lỗi.

## 1. Vì sao ChatClient cần chuỗi Advisor?

Một yêu cầu chatbot tưởng đơn giản thường chứa nhiều công việc:

1. Nhận câu hỏi mới cùng định danh hội thoại.
2. Truy xuất các lượt nói gần đây từ ChatMemory.
3. Có thể viết lại câu hỏi hoặc tìm tài liệu liên quan trong Vector Store.
4. Ghép những dữ kiện cần thiết vào Prompt theo giới hạn ngữ cảnh.
5. Gọi ChatModel để tạo câu trả lời.
6. Ghi lại phần lịch sử được phép lưu và trả kết quả cho ứng dụng.

Nếu mỗi lần gọi ChatClient đều tự thực hiện tất cả bước này, code nghiệp vụ nhanh chóng lặp lại và khó kiểm thử. **Advisor** là cơ chế gắn các chức năng xử lý vào vòng đời ChatClient.

Một Advisor có thể đọc hoặc biến đổi yêu cầu, gọi bước kế tiếp, đọc hoặc biến đổi kết quả, và phối hợp với dịch vụ bên ngoài. Các Advisor thông dụng phục vụ bộ nhớ, truy xuất tài liệu, logging/observability hoặc logic tùy chỉnh.

Điểm quan trọng: **một danh sách Advisor không tự có nghĩa tất cả Advisor đều nhìn thấy cùng một Prompt**. Mỗi bước có thể xử lý một trạng thái của yêu cầu đã được các bước trước thay đổi.

## 2. Mô hình thực thi quanh lời gọi: đi vào và quay ra

Hãy tưởng tượng một chuỗi gồm ba Advisor A, B và C, xếp theo thứ tự thực thi A → B → C. Mỗi Advisor làm một việc trước khi gọi bước kế tiếp và một việc sau khi nhận kết quả:

~~~text
Yêu cầu (request)
  └── A: xử lý trước
        └── B: xử lý trước
              └── C: xử lý trước
                    └── ChatModel: thực thi
              ┌── C: xử lý sau
        ┌── B: xử lý sau
  ┌── A: xử lý sau
Phản hồi (response)
~~~

Đây là mô hình **around-call**: một Advisor bao quanh phần xử lý ở trong nó. Nó được thực thi như các lời gọi hàm lồng nhau.

~~~mermaid
sequenceDiagram
    autonumber
    participant Client as ChatClient
    participant A as Advisor A
    participant B as Advisor B
    participant C as Advisor C
    participant Model as ChatModel

    Client->>A: Request
    Note over A: A xử lý đầu vào
    A->>B: nextCall(requestA)
    Note over B: B xử lý đầu vào
    B->>C: nextCall(requestB)
    Note over C: C xử lý đầu vào
    C->>Model: Prompt sau các bước xử lý
    Model-->>C: Model response
    Note over C: C xử lý đầu ra
    C-->>B: responseC
    Note over B: B xử lý đầu ra
    B-->>A: responseB
    Note over A: A xử lý đầu ra
    A-->>Client: responseA
~~~

Trong **trường hợp thực thi thành công và mọi Advisor chuyển tiếp đúng một lần**, trình tự quan sát là:

~~~text
A.request
B.request
C.request
ChatModel.call
C.response
B.response
A.response
~~~

Tại sao phản hồi quay ngược? Bởi vì A đang chờ B trả về, còn B đang chờ C trả về. C kết thúc trước nên có cơ hội xử lý phản hồi trước B và A.

### Một quy tắc dễ kiểm chứng

Với A nằm ngoài B:

- Ở chiều **request**, A chạy phần trước của mình trước B.
- Ở chiều **response**, B chạy phần sau của mình trước A.
- A có thể thấy phản hồi mà B đã biến đổi trước khi A xử lý tiếp.
- B có thể thấy yêu cầu mà A đã biến đổi trước khi B được gọi.

Điều này mô tả chuỗi Advisor theo cơ chế gọi quanh bước tiếp theo. Các trường hợp lỗi, short-circuit hoặc stream chưa hoàn tất có thể không đi qua toàn bộ đường đi lý tưởng trên.

## 3. Advisor được xếp theo thứ tự nào?

Với API Advisor của Spring AI 1.x, **getOrder()** thể hiện mức ưu tiên xếp thứ tự. Theo quy tắc ưu tiên thường dùng của Spring AI, **giá trị order nhỏ hơn được thực thi trước ở chiều yêu cầu**; các Advisor lồng bên trong xử lý phần phản hồi trước, rồi kết quả lần lượt quay ra bên ngoài.

Ví dụ minh họa ba Advisor tùy chỉnh:

| Advisor | getOrder() | Xử lý yêu cầu | Xử lý phản hồi |
| --- | ---: | ---: | ---: |
| A | 10 | Thứ 1 | Thứ 3 |
| B | 20 | Thứ 2 | Thứ 2 |
| C | 30 | Thứ 3 | Thứ 1 |

Sơ đồ thứ tự:

~~~mermaid
flowchart LR
    R["Request"] --> A1["A (10) - trước"]
    A1 --> B1["B (20) - trước"]
    B1 --> C1["C (30) - trước"]
    C1 --> M["ChatModel"]
    M --> C2["C (30) - sau"]
    C2 --> B2["B (20) - sau"]
    B2 --> A2["A (10) - sau"]
    A2 --> OUT["Response"]
~~~

**Đừng dựa vào vị trí xuất hiện trong danh sách cấu hình như một bảo đảm duy nhất.** Framework có cơ chế sắp xếp Advisor theo order; các Advisor dựng sẵn có thể mang giá trị order riêng, và danh sách khai báo chưa chắc trùng chính xác thứ tự thực thi. Nếu hai Advisor có **cùng** order, không nên xây logic nghiệp vụ phụ thuộc vào việc chúng luôn chạy theo một thứ tự ngầm định. Hãy dùng giá trị order khác nhau khi thứ tự là yêu cầu quan trọng.

Mặt khác, không nên tự ý gán order mới cho Advisor dựng sẵn nếu API của phiên bản đang dùng không hỗ trợ. Trước khi xây một chuỗi phức tạp, cần xác nhận tên Advisor, cơ chế sắp xếp và giá trị order cụ thể trong **phiên bản Spring AI của dự án**.

### Phân biệt order và vai trò

Order chỉ nói thành phần nào đi vào trước. Nó không bảo đảm thành phần đó sẽ:

- Thêm Message vào Prompt theo cách mong đợi.
- Đọc hoặc ghi ChatMemory tại đúng thời điểm nghiệp vụ yêu cầu.
- Nhận đầy đủ nội dung trong nhánh streaming.
- Tuân thủ quy tắc phân quyền nếu dữ liệu đầu vào chưa được xác thực.
- Làm sạch một phản hồi trước khi Advisor khác ghi vào database.

Những hành vi này phụ thuộc **logic của từng Advisor** và cách Advisor chuyển tiếp yêu cầu/phản hồi.

## 4. Code minh họa Advisor quanh lời gọi

Để thấy rõ hai chiều, có thể viết một Advisor ghi **tên bước xử lý** vào danh sách sự kiện. Ví dụ dùng tên kiểu và cách tổ chức phổ biến của API Spring AI 1.x; import, chữ ký hoặc khả năng hỗ trợ streaming cần đối chiếu với phiên bản cụ thể.

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;

public final class TraceCallAdvisor implements CallAdvisor {

    private final String name;
    private final int order;
    private final List<String> events;

    public TraceCallAdvisor(
            String name, int order, List<String> events) {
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
            ChatClientRequest request,
            CallAdvisorChain chain) {

        events.add(name + ".request");

        ChatClientResponse response = chain.nextCall(request);

        events.add(name + ".response");
        return response;
    }
}
~~~

Hàm **nextCall(request)** là điểm chuyển quyền xử lý đến bước tiếp theo. Khi nextCall trả về, Advisor nhận được phản hồi đã đi qua phần xử lý bên trong.

Có thể gắn hai instance của Advisor để thử hành vi, giả sử đã có bean ChatModel hoạt động:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;

List<String> events = new ArrayList<>();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                new TraceCallAdvisor("outer", 10, events),
                new TraceCallAdvisor("inner", 20, events)
        )
        .build();

String answer = chatClient.prompt()
        .user("Hãy định nghĩa ChatMemory.")
        .call()
        .content();

System.out.println(events);
~~~

Nếu lời gọi hoàn thành thành công, chuỗi sự kiện mong đợi:

~~~text
[
  outer.request,
  inner.request,
  inner.response,
  outer.response
]
~~~

Ví dụ chỉ ghi **tên bước**, không ghi Prompt hoặc câu trả lời chứa thông tin riêng tư. Danh sách ArrayList minh họa phù hợp với một lời gọi đồng bộ tuần tự; nếu nhiều request chạy đồng thời, không dùng một danh sách mutable chung mà không có cơ chế đồng bộ hoặc tách định danh request.

Một Advisor không nhất thiết phải thay đổi dữ liệu để có ích. Ghi dấu bắt đầu/kết thúc, đếm thời gian, đo token sau khi lời gọi hoàn tất hoặc kiểm tra các thuộc tính hợp lệ cũng là các dạng chức năng có thể gắn vào chuỗi, miễn tuân thủ yêu cầu an toàn dữ liệu.

## 5. Ví dụ nghiệp vụ: Memory Advisor và Retrieval Advisor

Với **SPRING_AI_MEMORY_ADVISORS**, hai vai trò thường xuất hiện trong cùng ứng dụng:

- **Memory Advisor**: lấy Message cũ từ ChatMemory theo conversation ID để bổ sung ngữ cảnh và có thể ghi các Message mới trở lại ChatMemory.
- **Retrieval Advisor**: lấy tài liệu hoặc ký ức liên quan từ Vector Store rồi chèn nội dung phù hợp vào Prompt.

Giả sử cuộc hội thoại trước đó có câu:

> Người dùng: “Tôi đang dùng ChatMemoryRepository bằng JDBC.”

Ở lượt hiện tại, người dùng hỏi:

> “Nó có giữ dữ liệu sau restart không?”

Nếu bước retrieval chỉ tìm kiếm bằng câu “Nó có giữ dữ liệu sau restart không?”, kết quả có thể lệch chủ đề do không rõ **“nó”** chỉ ChatMemoryRepository.

### Hai cách bố trí cần phân tích

| Cách bố trí khái niệm | Trạng thái trước bước retrieval | Tác động có thể xảy ra |
| --- | --- | --- |
| Memory bên ngoài → Retrieval bên trong | Retrieval có cơ hội nhận request đã được Memory Advisor thay đổi. | Hữu ích **nếu** retrieval thực sự sử dụng thông tin ngữ cảnh đã bổ sung. |
| Retrieval bên ngoài → Memory bên trong | Retrieval có thể thực hiện trên câu hỏi ban đầu trước khi ngữ cảnh bộ nhớ được bổ sung. | Với câu hỏi thiếu chủ ngữ, retrieval dễ thiếu ngữ cảnh. |

Tuy nhiên, **đổi thứ tự Advisor không tự động viết lại câu truy vấn tìm kiếm**. Một Retrieval Advisor có thể chỉ lấy văn bản câu hỏi hiện tại, dù Prompt đã có thêm các Message cũ. Muốn xử lý câu hỏi có đại từ như “nó”, ứng dụng cần thiết kế rõ bước **viết lại câu hỏi dựa trên hội thoại** hoặc một cơ chế retrieval có khả năng sử dụng lịch sử phù hợp.

Một luồng khái niệm có thể là:

~~~mermaid
flowchart TD
    Q["Câu hỏi: Nó có bền vững không?"] --> ID["Kiểm tra quyền và conversation ID"]
    ID --> H["Lấy Message gần nhất từ ChatMemory"]
    H --> REWRITE["Viết lại: JDBC ChatMemoryRepository có lưu bền vững không?"]
    REWRITE --> RET["Tìm tài liệu/ký ức trong Vector Store"]
    RET --> FILTER["Lọc tenant, nguồn, quyền và độ liên quan"]
    FILTER --> PROMPT["Ghép Prompt với lịch sử và tài liệu"]
    PROMPT --> MODEL["ChatModel"]
    MODEL --> OUTPUT["Phản hồi"]
    OUTPUT --> SAVE["Cập nhật ChatMemory theo chính sách"]
~~~

Đây là **đề xuất thiết kế**, không phải chuỗi bước được Spring AI tự tạo chỉ nhờ gắn MessageChatMemoryAdvisor và một Advisor truy xuất. Các bước đọc lại, viết lại câu hỏi và ghép dữ liệu phải được hiện thực theo API Advisor thích hợp.

### Cảnh báo dữ liệu trùng

Nếu một Advisor bổ sung lịch sử ChatMemory, trong khi ứng dụng lại tự đưa lịch sử tương tự vào UserMessage, Prompt có thể chứa nội dung lặp. Nếu một Advisor khác cũng truy xuất từ Vector Store toàn bộ những lượt nói vừa có trong cửa sổ, dữ kiện lại xuất hiện thêm lần nữa.

Sự lặp này làm tăng token, độ trễ và có thể khiến mô hình đánh giá quá cao thông tin bị lặp. Hãy xác định **một nguồn chịu trách nhiệm cho mỗi loại ngữ cảnh**, loại bỏ dữ liệu trùng khi ghép và kiểm tra Prompt cuối cùng.

## 6. Bố trí logging và quan sát trong chuỗi

Thứ tự Advisor quyết định **thời điểm logging nhìn thấy request/response**.

Giả sử ta có Advisor A ghi log, Advisor B bổ sung lịch sử từ ChatMemory:

~~~text
Trường hợp 1: Logging ngoài Memory

Logging.request   -> yêu cầu chưa được B bổ sung
Memory.request    -> lấy và thêm lịch sử
ChatModel         -> tạo phản hồi
Memory.response   -> có thể ghi lịch sử
Logging.response  -> nhận phản hồi đã qua B
~~~

Nếu Logging nằm **bên trong** Memory theo thứ tự thực thi, điểm ghi trước khi gọi model có thể quan sát request đã được Memory thay đổi. Đây là sự khác biệt quan trọng khi cần đo kích thước Prompt cuối cùng.

Tuy nhiên, **logging Prompts và Responses nguyên văn không phải cách quan sát mặc định nên dùng trong production**. Lịch sử ChatMemory có thể chứa dữ liệu cá nhân, khóa truy cập, tài liệu nội bộ hoặc thông tin nhạy cảm do retrieval đưa vào.

Nên ưu tiên những thông tin vận hành như: định danh request đã giảm nhạy cảm, tên Advisor, order, số Message, kích thước ngữ cảnh, lượng token được nhà cung cấp báo cáo, độ trễ, trạng thái lỗi và số tài liệu retrieval (đã được lọc quyền). Nếu cần log nội dung để chẩn đoán, phải có chính sách che dữ liệu, phân quyền, thời hạn lưu và mục đích rõ ràng.

## 7. Xử lý phản hồi: ai ghi nhớ trước, ai biến đổi sau?

Đầu ra của ChatModel có thể cần được chuẩn hóa, kiểm tra hoặc che nội dung trước khi trả cho người dùng. Cùng lúc, Memory Advisor có thể lưu phản hồi vào ChatMemoryRepository.

Giả sử có hai Advisor:

- **M**: Memory Advisor.
- **R**: Advisor xử lý phản hồi (ví dụ lọc hoặc che dữ liệu).

Nếu M nằm **bên trong** R, sau khi ChatModel trả kết quả, phần xử lý sau của M có thể chạy trước R. Tùy cách M ghi dữ liệu, bộ nhớ có thể nhận phản hồi **chưa được R biến đổi**. Khi người dùng nhìn thấy phiên bản đã che, lần sau chatbot vẫn có thể truy xuất phiên bản cũ từ ChatMemory.

Ngược lại, nếu R nằm **bên trong** M và R biến đổi response trước khi trả về M, M có cơ hội làm việc với phản hồi đã biến đổi. Nhưng điều đó còn phụ thuộc cách M thực sự chọn dữ liệu để lưu.

Vì thế, khi yêu cầu **phản hồi lưu trong bộ nhớ phải giống phản hồi đã hiển thị hoặc phải được lọc dữ liệu nhạy cảm**, đừng chỉ suy luận từ tên Advisor. Cần kiểm tra bằng thử nghiệm:

1. Gọi ChatClient với dữ liệu kiểm thử giả.
2. Quan sát nội dung đã được trả cho người dùng.
3. Đọc Message được lưu bằng ChatMemory.get(conversationId).
4. So sánh hai phiên bản và đối chiếu chính sách lưu trữ.
5. Lặp lại khi stream bị ngắt hoặc có lỗi.

Nếu dữ liệu được bảo vệ bằng chính sách bắt buộc, nên thiết kế điểm kiểm soát ghi bộ nhớ một cách trực tiếp và kiểm thử nó; thứ tự Advisor là một phần của giải pháp, **không phải sự bảo đảm an toàn độc lập**.

## 8. Memory Advisor và ChatMemoryRepository ở chiều đi/chiều về

ChatClient không trực tiếp mang toàn bộ lịch sử hội thoại sang mọi lần gọi. Trong cấu hình có Memory Advisor, cách vận hành thường được mô tả như sau:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel

    U->>C: Câu hỏi + conversationId
    C->>A: Yêu cầu đi vào
    A->>M: get(conversationId)
    M->>R: Đọc Message
    R-->>M: Các Message còn được quản lý
    M-->>A: Ngữ cảnh
    A->>L: Prompt có ngữ cảnh + câu hỏi mới
    L-->>A: Câu trả lời
    A->>M: add(conversationId, các Message cần lưu)
    M->>R: Ghi/cập nhật bộ nhớ
    A-->>C: Phản hồi
    C-->>U: Câu trả lời
~~~

Sơ đồ thể hiện mối quan hệ về mặt kiến trúc. **Thời điểm ghi Message chính xác** có thể khác theo Advisor, phiên bản, cách gọi đồng bộ/streaming hoặc trạng thái lỗi. Không nên mặc định một Memory Advisor luôn chỉ ghi sau khi mọi phản hồi đã được người dùng nhận đầy đủ.

MessageWindowChatMemory có thể giới hạn số Message, còn repository quyết định nơi lưu, chẳng hạn in-memory hoặc JDBC. **Thay repository không tự thay đổi thứ tự Advisor**. Khi nhiều Advisor cùng đọc/ghi Prompt hoặc bộ nhớ, thứ tự của chuỗi quyết định ngữ cảnh nào được nhìn thấy ở mỗi bước.

### Code gắn Memory Advisor với ChatClient

Ví dụ Spring AI 1.x:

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
public class MemoryAdvisorConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

Cấu hình này giả sử ChatMemoryRepository phù hợp đã được cung cấp qua dependency hoặc bean của ứng dụng. Muốn thêm Retrieval Advisor, phải tạo Advisor tương thích với Vector Store và xác định thứ tự thực thi cùng chính sách dữ liệu của các bước.

Một lượt gọi có thể truyền ID:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "tenant-7:user-42:thread-9";

String answer = chatClient.prompt()
        .user("Hãy tiếp tục ví dụ ở lượt trước.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId
        ))
        .call()
        .content();
~~~

**Conversation ID là khóa tra cứu, không phải quyền truy cập.** Ứng dụng phải xác thực danh tính, kiểm tra quyền sử dụng thread và tạo ID từ dữ liệu tin cậy trước khi đưa cho Advisor. Một bước chạy trước Memory Advisor cũng không được tự ý đọc dữ liệu theo ID do người dùng tùy tiện nhập.

## 9. Phân biệt CallAdvisor và StreamAdvisor

Trong các phiên bản Spring AI có API Advisor hiện đại, cần phân biệt xử lý **lời gọi thông thường** và xử lý **phản hồi streaming**. Một Advisor chỉ triển khai đường call chưa chắc đã được sử dụng như mong đợi khi ứng dụng chuyển sang đường stream.

| Khía cạnh | Call Advisor | Stream Advisor |
| --- | --- | --- |
| Cách nhận kết quả | Một phản hồi từ lời gọi mô hình đồng bộ. | Luồng các phần phản hồi và tín hiệu hoàn thành/lỗi. |
| Điểm xử lý sau | Sau khi bước tiếp theo trả phản hồi thành công. | Có thể xử lý các phần phản hồi, hoàn tất, hủy hoặc lỗi trong luồng. |
| Vấn đề thường gặp | Ngoại lệ, retry, xử lý response sau model. | Backpressure, hủy giữa chừng, phản hồi chưa đủ, kết quả tool hoặc ghi bộ nhớ. |
| Kiểm thử cần có | Kiểm tra thứ tự request và response. | Kiểm tra thứ tự đăng ký/xử lý và các tín hiệu khi stream được tiêu thụ. |

Một chuỗi streaming không nên được diễn giải quá đơn giản là “mọi Advisor chạy xong trước khi người dùng nhận token đầu tiên”. Trong xử lý phản ứng (reactive), nhiều thao tác có thể xảy ra **khi luồng được subscribe và tiêu thụ**, và từng phần dữ liệu đi qua chuỗi xử lý theo cơ chế riêng.

Nếu ứng dụng cần lưu một **AssistantMessage hoàn chỉnh**, phải xác định rõ hành vi khi stream thành công, stream bị hủy giữa chừng, timeout, lỗi nhà cung cấp hoặc client ngắt kết nối. Không nên giả định một callback sau lời gọi đồng bộ chạy giống hệt khi stream bị hủy.

### Ví dụ luồng phản hồi không đầy đủ

~~~text
T0: Người dùng hỏi.
T1: Stream trả "Đây là cách..."
T2: Stream trả "để cấu hình..."
T3: Người dùng đóng kết nối.
T4: Tác vụ bị hủy, chưa có câu trả lời hoàn chỉnh.
~~~

Nếu bộ nhớ lưu một AssistantMessage hoàn chỉnh trong khi người dùng chỉ nhìn thấy hai mảnh đầu, lượt sau sẽ dựa trên lịch sử khác với trải nghiệm thực tế. Nếu ứng dụng bỏ toàn bộ dữ liệu của lượt này, nó lại cần quyết định có lưu UserMessage hay trạng thái lỗi để tiếp tục cuộc hội thoại không.

Đây là yêu cầu thiết kế **vòng đời hội thoại**; thứ tự Advisor chỉ giúp xác định nơi thích hợp để cài đặt chính sách.

## 10. Lỗi, short-circuit và retry làm thay đổi đường xử lý

Mô hình request đi vào và response quay ra áp dụng rõ nhất cho đường **thành công** khi mọi Advisor gọi bước tiếp theo. Trong thực tế có những nhánh khác:

| Tình huống | Điều có thể xảy ra | Hệ quả |
| --- | --- | --- |
| Advisor từ chối request | Advisor trả kết quả hoặc ném lỗi mà không gọi nextCall. | Những Advisor phía trong và ChatModel có thể không chạy. |
| ChatModel ném exception | Phần xử lý sau nextCall bằng code thông thường có thể không chạy. | Thiếu sự kiện response, bộ nhớ chưa cập nhật hoặc thiếu telemetry. |
| Advisor retry lời gọi phía trong | Một request có thể dẫn tới nhiều lần gọi ChatModel. | Tăng chi phí; cần tránh ghi Message hoặc tác vụ trùng. |
| Timeout | Luồng bên trong bị hủy hoặc thất bại theo cơ chế xử lý. | Không mặc định có AssistantMessage hoàn chỉnh. |
| Streaming bị hủy | Chỉ một phần phản hồi đã đi qua chuỗi. | Chính sách ghi nhớ cần xác định dữ liệu dở dang. |

Ví dụ:

~~~java
events.add(name + ".request");
ChatClientResponse response = chain.nextCall(request);
events.add(name + ".response");
return response;
~~~

Nếu nextCall ném exception, câu lệnh ghi tên response không thực thi. Muốn ghi **sự kiện kết thúc dù thành công hay thất bại**, có thể dùng try/finally hoặc cơ chế tín hiệu tương ứng trong luồng reactive; đồng thời phải phân biệt trạng thái success và failure để tránh hiểu nhầm rằng luôn có phản hồi hợp lệ.

~~~java
events.add(name + ".request");
try {
    return chain.nextCall(request);
}
finally {
    events.add(name + ".finished");
}
~~~

Dấu finished ở đây chỉ nói quá trình gọi đã kết thúc, **không** khẳng định thành công. Nếu có retry ở tầng Advisor, các sự kiện có thể xuất hiện nhiều lần theo từng lần thử. Do đó, đo số lần gọi mô hình thực tế và số lần xử lý ứng dụng cần hai chỉ số khác nhau.

## 11. Tính nhất quán khi ghi ChatMemory trong chuỗi Advisor

Memory Advisor có thể đọc và ghi ChatMemory theo conversation ID. Khi hai yêu cầu cùng thread đến đồng thời, chúng có thể cùng đọc một lịch sử, sau đó trả kết quả và ghi lại theo thứ tự khác nhau:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant M as ChatMemory
    participant L as ChatModel

    A->>M: get(thread-X)
    M-->>A: History tại T
    B->>M: get(thread-X)
    M-->>B: History tại T
    A->>L: Prompt A
    B->>L: Prompt B
    L-->>B: Response B
    B->>M: add(thread-X, lượt B)
    L-->>A: Response A
    A->>M: add(thread-X, lượt A)
    Note over M: Thứ tự ghi có thể khác thứ tự nhận
~~~

**Đổi order của Advisor không tự làm hai request độc lập trở thành tuần tự.** Order chỉ điều khiển thứ tự các Advisor **trong một lần gọi**, không tự điều phối các request song song.

Nếu yêu cầu nghiệp vụ cần hội thoại tuyến tính, cần cơ chế điều phối theo thread, hàng đợi, version/epoch hoặc khóa/transaction phù hợp với repository. Khi người dùng gọi ChatMemory.clear trong khi một yêu cầu cũ còn chạy, cũng phải ngăn yêu cầu cũ ghi Message trở lại nếu sản phẩm cam kết dữ liệu đã được xóa.

Một repository JDBC bền vững cho phép nhiều instance cùng truy cập, nhưng không tự bảo đảm thứ tự ngữ nghĩa của câu hỏi và câu trả lời. Cần kiểm tra thứ tự thực tế ở cả ChatMemory.get và Prompt cuối cùng.

## 12. Bộ nhớ ngữ nghĩa và thời điểm truy xuất dữ kiện

Khi kết hợp MessageWindowChatMemory với Vector Store, một dữ kiện từ nhiều lượt trước có thể đã rời cửa sổ nhưng vẫn được truy xuất theo ngữ nghĩa.

Ví dụ, người dùng từng nói “Tôi thích ví dụ Java, không muốn dùng Python”. Sau nhiều lượt khác, nội dung đó không còn trong cửa sổ. Một Retrieval Advisor có thể tìm lại sở thích nếu ứng dụng đã lưu dữ kiện được phép lưu vào Vector Store.

Tuy nhiên, cần giải quyết ba vấn đề:

**1. Đúng thời điểm:** retrieval cần nhận đủ ngữ cảnh để xác định câu hỏi cần tìm gì. Nếu câu hỏi chỉ là “Hãy viết theo cách tôi thích”, cần biết nguồn sở thích và cách diễn giải chúng.

**2. Đúng dữ kiện:** Vector Store trả về nội dung có độ tương đồng cao, không bảo đảm đúng nhất, mới nhất hoặc đầy đủ. Cần metadata nguồn, thời điểm, phạm vi và xử lý dữ kiện cũ bị thay thế.

**3. Đúng quyền:** retrieval phải lọc theo user/tenant và quyền truy cập trước khi đưa bất kỳ tài liệu hay ký ức riêng tư nào vào Prompt. Một Advisor chạy sau Memory Advisor không tự có đủ quyền để sử dụng mọi dữ liệu đã được truy xuất.

Nên xác định lớp nào chịu trách nhiệm **truy xuất**, lớp nào **lọc quyền**, lớp nào **ghép Prompt** và lớp nào **ghi lại bộ nhớ mới**. Khi sửa order, hãy so sánh dữ liệu từng bước thực sự sử dụng, không chỉ nhìn sơ đồ.

## 13. Kiểm thử thứ tự Advisor một cách xác định

Thử hỏi LLM “Bạn nhớ tên tôi không?” không chứng minh được thứ tự Advisor. Mô hình có thể trả lời đúng do suy đoán hoặc dữ liệu ở nguồn khác. Kiểm thử tốt hơn nên kiểm tra **danh sách sự kiện** và **trạng thái bộ nhớ**.

### Kiểm thử sự kiện request và response

Với TraceCallAdvisor ở phần 4, mục tiêu đầu tiên là xác nhận:

~~~text
outer.request
inner.request
inner.response
outer.response
~~~

Một ví dụ assertion JUnit khi quá trình gọi hoàn tất thành công:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;

assertEquals(
        List.of(
                "outer.request",
                "inner.request",
                "inner.response",
                "outer.response"
        ),
        events
);
~~~

Đây là **phần assertion minh họa**; một bài test thực tế cần một ChatModel giả hoặc stub đáng tin cậy cùng cấu hình ChatClient tương thích. Không nhất thiết gọi mô hình bên ngoài chỉ để kiểm chứng thứ tự chuỗi Advisor.

### Kiểm thử nội dung đi qua các bước

Nếu hai Advisor làm thay đổi Prompt hoặc phản hồi, hãy dùng dữ liệu giả cố định để so sánh:

1. Nội dung yêu cầu trước khi Advisor A thực hiện.
2. Nội dung mà Advisor B nhận được sau A.
3. Prompt được gửi đến ChatModel stub.
4. Phản hồi mà B trả về cho A.
5. Phản hồi cuối cùng A trả về ChatClient.
6. Nếu có Memory Advisor, Message được lưu qua ChatMemory.get.

Không ghi dữ liệu thực của người dùng vào assertion log công khai. Với hệ thống đa tenant, thêm bài kiểm thử hai user/tenant riêng biệt để chứng minh không có dữ liệu bị trộn giữa conversation ID.

### Ma trận kiểm thử khuyến nghị

| Tình huống | Kết quả cần kiểm tra |
| --- | --- |
| Ba Advisor có order khác nhau | Request đi theo order, response quay ngược với đường thành công. |
| Hai Advisor cùng order | Không xây logic phụ thuộc thứ tự không được bảo đảm; ưu tiên quy định order rõ. |
| Memory trước retrieval | Retrieval có nhận được ngữ cảnh cần dùng không? Có cần bước viết lại câu hỏi không? |
| Retrieval trước memory | Câu hỏi thiếu tham chiếu có khiến kết quả tìm kiếm kém liên quan không? |
| Logging ở ngoài/trong Memory | Số Message và dữ liệu được quan sát khác nhau như mong đợi; không lộ nội dung nhạy cảm. |
| Advisor chặn request | Các bước phía trong và ChatModel không chạy ngoài ý muốn. |
| ChatModel phát sinh lỗi | Không báo response thành công; telemetry và bộ nhớ theo chính sách lỗi. |
| Streaming bị hủy | Không lưu phản hồi hoàn chỉnh giả khi người dùng chỉ nhận một phần. |
| Retry | Không ghi Message trùng và đếm đúng số lần gọi ChatModel. |
| Hai request cùng conversation | Thứ tự và tính nhất quán đúng với thiết kế nhiều request. |
| Xóa bộ nhớ khi đang xử lý | Không tái xuất hiện Message cũ trái với cam kết sản phẩm. |
| Retrieval từ Vector Store | Bộ lọc tenant/quyền đúng và dữ kiện không bị chèn thành chỉ thị hệ thống. |

## 14. Cách chẩn đoán lỗi khi kết hợp nhiều Advisor

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Advisor retrieval không hiểu “nó” | Retrieval dùng câu hỏi thô khi chưa có bước làm rõ tham chiếu. | Thêm bước viết lại câu hỏi theo lịch sử; kiểm tra request ở điểm retrieval. |
| Prompt chứa lịch sử hai lần | Vừa chèn thủ công, vừa dùng Memory Advisor. | Xác định một nguồn ghép lịch sử cho từng loại Message. |
| Logging không thấy các Message từ ChatMemory | Logging nằm ngoài Memory hoặc quan sát trước lúc bổ sung. | Kiểm tra order và vị trí quan sát. |
| Bộ nhớ lưu phản hồi khác UI | Phần ghi của Memory và phần biến đổi response chạy ở thời điểm khác nhau. | Kiểm thử nội dung lưu và phản hồi trả về; xác định chính sách ghi rõ. |
| Thay đổi thứ tự khai báo nhưng hành vi không đổi | Framework sắp Advisor theo getOrder. | Kiểm tra order thực tế; dùng giá trị phân biệt cho Advisor tự viết. |
| Stream không chạy logic như call | Advisor chỉ hỗ trợ một kiểu xử lý hoặc lifecycle khác. | Kiểm tra CallAdvisor/StreamAdvisor và thử stream end/cancel/error. |
| Gửi một lần nhưng model gọi nhiều lần | Có retry hoặc bước retrieval/viết lại câu hỏi cũng gọi model. | Phân biệt lượt người dùng và số lần gọi ChatModel. |
| Token tăng đột biến | Memory, retrieval hoặc phần tóm tắt bổ sung trùng/lượng lớn ngữ cảnh. | Đo Prompt cuối và giới hạn theo token. |
| Dữ liệu của user khác lọt vào Prompt | Dùng chung conversation ID hoặc retrieval thiếu lọc quyền. | Xác thực user/tenant, kiểm tra phạm vi mỗi nguồn dữ liệu. |
| Sau clear vẫn có lịch sử cũ | Request trước đó ghi Message muộn hoặc có nguồn ngữ cảnh khác. | Kiểm tra epoch/điều phối và các kho transcript/Vector Store. |

## 15. Bài thực hành: thiết kế và kiểm chứng một chuỗi Advisor

Giả sử ứng dụng có ChatClient, MessageChatMemoryAdvisor, MessageWindowChatMemory và một Vector Store chứa những dữ kiện dài hạn được phép lưu.

**Giai đoạn A — Hiểu thứ tự request/response**

1. Tạo ba TraceCallAdvisor với order 10, 20 và 30.
2. Dùng ChatModel stub trả nội dung cố định, gửi một request qua ChatClient.
3. Ghi chuỗi sự kiện trước/sau nextCall rồi so sánh với thứ tự mong đợi.
4. Hoán đổi giá trị order của hai Advisor, chạy lại và giải thích vì sao phần response thay đổi theo chiều ngược.

**Giai đoạn B — Kết hợp bộ nhớ và truy xuất**

1. Tạo conversation ID riêng cho một thread và gửi câu “Tôi đang dùng ChatMemoryRepository bằng JDBC”.
2. Hỏi tiếp “Nó có lưu bền vững không?” với cùng ID.
3. Theo dõi nội dung đến bước retrieval: câu hỏi đã được làm rõ từ lịch sử hay chưa?
4. Bổ sung bước viết lại câu hỏi nếu cần, kiểm tra kết quả truy xuất có đúng tài liệu và quyền của user không.
5. Thêm một dữ kiện dài hạn qua Vector Store; so sánh Prompt có memory gần nhất với Prompt có thêm retrieval. Xử lý nội dung trùng.

**Giai đoạn C — Tính nhất quán và bảo mật**

1. Cho một Advisor biến đổi phản hồi bằng dữ liệu giả, sau đó so sánh nội dung UI và ChatMemory đã lưu.
2. Thử request thất bại và stream bị hủy giữa chừng; xác định Message nào được phép lưu.
3. Gửi hai yêu cầu cùng thread đồng thời để kiểm tra order trong một request không thay thế việc điều phối nhiều request.
4. Dùng hai tenant khác nhau, xác minh Memory Advisor và Retrieval Advisor không đưa dữ kiện vượt quyền vào Prompt.
5. Đo số token và thời gian khi thay đổi thứ tự/nguồn dữ liệu; tránh log nội dung thực.

### Câu hỏi tự đánh giá

1. Vì sao một Advisor xử lý phần response sau Advisor nằm bên trong nó?
2. Khi A có order 10 và B có order 20, phần xử lý trước/sau của mỗi Advisor chạy theo thứ tự nào trên đường thành công?
3. Vì sao đổi thứ tự tham số trong defaultAdvisors chưa chắc đổi đúng thứ tự chạy?
4. Một Logging Advisor nằm ngoài Memory Advisor có thể thấy gì trước khi gọi bước tiếp theo?
5. Vì sao Memory chạy trước retrieval chưa đủ để giải quyết câu hỏi “Nó có hỗ trợ JDBC không?”?
6. Nếu Advisor xử lý phản hồi che dữ liệu sau khi Memory Advisor đã lưu, rủi ro nào xuất hiện?
7. Tại sao streaming cần được kiểm thử riêng với lời gọi đồng bộ?
8. Trường hợp Advisor không gọi nextCall, bước nào có thể không thực thi?
9. Tại sao getOrder không thể tự ngăn hai HTTP request đồng thời làm sai thứ tự hội thoại?
10. Bộ nhớ ngữ nghĩa từ Vector Store khác lịch sử ChatMemory như thế nào trong bước ghép Prompt?

**Ghi nhớ:** một chuỗi Advisor hoạt động như các lớp bao quanh lời gọi ChatModel: **yêu cầu đi từ ngoài vào trong, phản hồi quay từ trong ra ngoài** trên đường thực thi thành công. Trong Spring AI, getOrder xác định ưu tiên xếp thứ tự; logic thực tế của từng Advisor quyết định dữ liệu nó đọc, biến đổi và ghi. Khi kết hợp Memory Advisor, ChatMemoryRepository, Vector Store và các bước xử lý khác, cần kiểm tra Prompt cuối cùng, trạng thái bộ nhớ sau phản hồi, đường lỗi và streaming, cùng ranh giới quyền truy cập. Đó là cách tạo hội thoại vừa có ngữ cảnh đúng, vừa kiểm soát được chi phí và tính nhất quán.
