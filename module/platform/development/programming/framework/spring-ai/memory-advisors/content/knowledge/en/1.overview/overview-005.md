# Mối liên hệ giữa ChatClient, Advisor, ChatMemory và kho lưu trữ

Trong một ứng dụng Spring AI, người dùng có thể hỏi “Tôi tên gì?” sau khi đã giới thiệu tên ở lượt trước. Để trả lời đúng, mô hình cần nhận lại thông tin của cuộc hội thoại. Bản thân mô hình ngôn ngữ thường không tự giữ trạng thái giữa hai yêu cầu API độc lập; ứng dụng có trách nhiệm chọn, lưu và đưa ngữ cảnh phù hợp vào từng yêu cầu.

Bốn thành phần **ChatClient**, **Advisor**, **ChatMemory** và **ChatMemoryRepository** phối hợp để giải quyết bài toán đó. Hiểu đúng ranh giới trách nhiệm giữa chúng giúp ta xây dựng hội thoại nhiều lượt, giới hạn cửa sổ ngữ cảnh, thay kho lưu trữ và kiểm soát quyền riêng tư mà không phải nhúng logic bộ nhớ vào mỗi lệnh gọi mô hình.

Bài học thuộc chương **Tổng quan** của **SPRING_AI_MEMORY_ADVISORS**. Trọng tâm là cách ChatMemory, ChatMemoryRepository và các Advisor gắn với ChatClient vận hành cùng nhau; đồng thời làm rõ khi nào nên kết hợp bộ nhớ hội thoại với Vector Store để truy xuất ngữ nghĩa.

## 1. Mỗi thành phần chịu trách nhiệm gì?

| Thành phần | Vai trò chính | Không nên nhầm với |
| --- | --- | --- |
| **ChatClient** | API cấp ứng dụng để tạo prompt, gọi mô hình và nhận phản hồi; cung cấp điểm gắn Advisor. | Cơ sở dữ liệu hội thoại hoặc bộ nhớ tự động. |
| **Advisor** | Lớp xử lý bao quanh yêu cầu/phản hồi ChatClient: đọc ngữ cảnh, bổ sung prompt, và có thể ghi lại tương tác. | Kho dữ liệu lưu lịch sử. |
| **ChatMemory** | API và chính sách quản lý thông điệp theo mã hội thoại: thêm, lấy, xóa; ví dụ chỉ giữ một cửa sổ các thông điệp gần nhất. | Toàn bộ lịch sử bất biến hoặc hệ thống truy xuất ngữ nghĩa. |
| **ChatMemoryRepository** | Tầng lưu trữ mà một cách triển khai ChatMemory sử dụng để đọc/ghi thông điệp: trong bộ nhớ tiến trình, JDBC hoặc cơ sở dữ liệu được hỗ trợ. | Thành phần tự quyết định thông điệp nào phải đưa vào prompt. |
| **Vector Store** (tùy chọn) | Lưu vector embedding, tìm các đoạn/nội dung liên quan theo ngữ nghĩa, phục vụ hồi tưởng dài hạn hoặc RAG. | Bản thay thế tương đương hoàn toàn cho lịch sử hội thoại có thứ tự. |

Có thể ghi nhớ mối quan hệ như sau:

- **ChatClient** là nơi ứng dụng bắt đầu một lượt trao đổi.
- **Advisor** là cầu nối tích hợp bộ nhớ vào vòng đời gọi mô hình.
- **ChatMemory** quyết định cách quản lý ngữ cảnh hội thoại.
- **ChatMemoryRepository** đảm nhận việc lưu và truy xuất những thông điệp mà ChatMemory quản lý.
- **Vector Store** có thể bổ sung khả năng tìm lại thông tin cũ theo *ý nghĩa* thay vì theo thứ tự thời gian.

### Sơ đồ các lớp

~~~mermaid
flowchart TD
    U["Người dùng / API ứng dụng"] --> C["ChatClient"]
    C --> A["Chuỗi Advisor"]
    A --> MA["Memory Advisor"]
    MA <--> M["ChatMemory"]
    M <--> R["ChatMemoryRepository"]
    R <--> DB[("Kho lưu trữ hội thoại")]
    A --> L["ChatModel / nhà cung cấp LLM"]
    L --> A
    A --> C
    C --> U
    MA -. "Hồi tưởng ngữ nghĩa (tùy chọn)" .-> VS[("Vector Store")]
~~~

Mũi tên hai chiều giữa ChatMemory và repository thể hiện thao tác đọc/ghi. Đường đến Vector Store là nhánh mở rộng có thể thiết kế riêng; một ứng dụng chỉ sử dụng MessageWindowChatMemory không bắt buộc có Vector Store.

Điểm dễ nhầm nhất: **có ChatClient chưa có nghĩa là đã có bộ nhớ**. Nếu ứng dụng không tự truyền lịch sử vào prompt và cũng không gắn Advisor quản lý bộ nhớ, hai lời gọi ChatClient độc lập vẫn có thể là hai cuộc trao đổi không liên quan.

## 2. Một lượt trò chuyện đi qua hệ thống như thế nào?

Giả sử cùng một người dùng gửi hai tin nhắn:

1. “Tôi tên là Minh, tôi đang học Spring AI.”
2. “Tôi đang học công nghệ gì?”

Khi dùng cùng một mã hội thoại (conversation ID), Advisor có thể đọc lại lượt đầu để gửi kèm lượt thứ hai.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant CC as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel

    User->>CC: Câu hỏi mới + conversationId
    CC->>A: Yêu cầu gọi mô hình
    A->>M: get(conversationId)
    M->>R: Đọc thông điệp của hội thoại
    R-->>M: Các thông điệp đã lưu
    M-->>A: Cửa sổ ngữ cảnh
    A->>L: Prompt gồm ngữ cảnh + câu hỏi mới
    L-->>A: Phản hồi của mô hình
    A->>M: add(conversationId, lượt trao đổi)
    M->>R: Ghi cập nhật bộ nhớ
    A-->>CC: Phản hồi
    CC-->>User: Câu trả lời
~~~

Đây là luồng **khái niệm** phổ biến của một Memory Advisor; thứ tự và chi tiết ghi nhận tin nhắn có thể thay đổi theo loại Advisor, phiên bản Spring AI hoặc cơ chế streaming.

Cần phân biệt rõ ba việc diễn ra:

**Trước khi gọi mô hình**, Advisor xác định hội thoại qua conversation ID, đọc các thông điệp phù hợp từ ChatMemory rồi đưa chúng vào yêu cầu gửi tới mô hình. Việc đưa vào có thể dưới dạng các message có vai trò (system/user/assistant) hoặc một đoạn văn bản ngữ cảnh trong prompt, tùy Advisor.

**Trong khi gọi mô hình**, ChatClient chuyển yêu cầu đã được Advisor xử lý tới ChatModel. Mô hình chỉ nhìn thấy những gì thực sự có trong yêu cầu hiện tại; không tự truy vấn repository của ứng dụng.

**Sau khi nhận phản hồi**, Memory Advisor cập nhật ChatMemory với lượt trao đổi theo cơ chế của nó. ChatMemory áp dụng chính sách quản lý thông điệp rồi sử dụng repository để lưu dữ liệu. Ở lượt hỏi tiếp theo, các thông điệp còn nằm trong cửa sổ có thể được đưa vào prompt.

Ví dụ này cho thấy tại sao **conversation ID phải ổn định** giữa các lượt thuộc một hội thoại. Nếu lượt đầu dùng mã A còn lượt sau dùng mã B, việc truy xuất sẽ theo hai vùng lịch sử khác nhau.

## 3. Ranh giới giữa ChatMemory và ChatMemoryRepository

### ChatMemory quản lý thông điệp theo hội thoại

Ở mức API, các thao tác cốt lõi thường được thể hiện bằng:

~~~java
chatMemory.add(conversationId, messages);  // Thêm thông điệp
chatMemory.get(conversationId);            // Lấy ngữ cảnh đang được quản lý
chatMemory.clear(conversationId);          // Xóa bộ nhớ của hội thoại
~~~

Biến conversationId là khóa logic phân biệt từng luồng trò chuyện. Danh sách messages gồm các thông điệp có vai trò, chẳng hạn người dùng và trợ lý; không nên giả định mọi lời gọi công cụ, suy luận trung gian hoặc metadata đều được lưu tự động.

Một triển khai quan trọng là **MessageWindowChatMemory**. Thay vì để prompt phình to vô hạn, nó áp dụng giới hạn theo **số lượng message** được giữ lại trong bộ nhớ. Ví dụ, giới hạn 20 message không tương đương 20 lượt hỏi đáp: một lượt thường tạo ít nhất một thông điệp người dùng và một thông điệp trợ lý; cách xử lý system message và các message đặc biệt còn phụ thuộc chính sách triển khai.

Giới hạn theo số message cũng **không phải giới hạn token**. Một message có thể chỉ dài vài từ hoặc chứa hàng nghìn token. Khi cần kiểm soát ngân sách token thực tế, ứng dụng vẫn cần đo kích thước prompt, thiết lập giới hạn đầu ra và cân nhắc tóm tắt hoặc cắt ngữ cảnh theo token.

### Repository quản lý nơi lưu dữ liệu

ChatMemoryRepository tách quyết định “giữ nội dung gì” khỏi quyết định “lưu ở đâu”. Với cùng một ChatMemory và Advisor, có thể chọn repository phù hợp hạ tầng:

| Repository / cách lưu | Đặc điểm | Tình huống dùng |
| --- | --- | --- |
| Trong bộ nhớ tiến trình | Thiết lập nhanh, không cần DB; nội dung thường mất khi tiến trình dừng và không chia sẻ giữa nhiều instance. | Học tập, kiểm thử, bản demo. |
| JDBC / cơ sở dữ liệu quan hệ | Lưu bền vững, chia sẻ giữa các instance nếu cùng kết nối DB; cần cấu hình schema, kết nối và vận hành. | Ứng dụng nhiều phiên, cần giữ hội thoại sau khi khởi động lại. |
| Kho lưu trữ được triển khai riêng | Có thể bổ sung mã hóa, TTL, phân vùng tenant, chính sách lưu trữ hoặc tích hợp dữ liệu có sẵn. | Hệ thống có yêu cầu lưu giữ, phân quyền hoặc hiệu năng đặc thù. |

**Thay repository không tự biến cửa sổ ngữ cảnh thành lịch sử dài hạn.** Nếu ChatMemory chỉ giữ các message gần nhất, dữ liệu cũ có thể bị loại khỏi bộ nhớ đang quản lý tùy chính sách. Muốn có kho lưu trữ bản ghi đầy đủ để kiểm toán hoặc phục hồi, nên thiết kế một luồng lưu trữ lịch sử riêng, với mục đích và thời hạn lưu rõ ràng.

Cũng cần phân biệt “lưu bền vững” với “được đưa vào prompt”: hàng nghìn message nằm trong DB không có nghĩa tất cả sẽ được gửi tới mô hình ở mọi lượt.

## 4. Gắn Memory Advisor với ChatClient

Dưới đây là một cấu hình mẫu cho các phiên bản Spring AI 1.x cung cấp các API tương ứng. Ứng dụng cần có starter của ChatModel đang dùng và các dependency Spring AI phù hợp; đường dẫn package, bean tự cấu hình và tên API nên được đối chiếu với phiên bản thực tế của dự án.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiMemoryConfig {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        // Phù hợp để minh họa; không lưu bền vững qua lần khởi động lại.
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
    ChatClient chatClient(ChatModel chatModel, ChatMemory chatMemory) {
        return ChatClient.builder(chatModel)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

Ở cấu hình trên:

1. InMemoryChatMemoryRepository giữ dữ liệu trong bộ nhớ tiến trình.
2. MessageWindowChatMemory dùng repository đó và áp dụng giới hạn 20 message.
3. MessageChatMemoryAdvisor nối ChatMemory vào vòng đời yêu cầu/phản hồi.
4. ChatClient được gắn Advisor mặc định nên các lời gọi qua bean này có thể sử dụng bộ nhớ, **miễn là truyền conversation ID đúng cách**.

Một service gọi ChatClient có thể viết như sau:

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ChatClient chatClient;

    public ConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String authenticatedUserId, UUID threadId, String question) {
        // authenticatedUserId phải lấy từ thông tin đăng nhập đã xác thực.
        // Ứng dụng cần kiểm tra threadId có thuộc quyền truy cập của người dùng.
        String conversationId = authenticatedUserId + ":" + threadId;

        return chatClient.prompt()
                .user(question)
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
~~~

**Vai trò của conversation ID:** nó là khóa tra cứu bộ nhớ, không phải cơ chế xác thực. ID nên gắn với đúng phiên và người dùng/tenant. Ứng dụng phải kiểm tra quyền sở hữu hội thoại trước khi gọi service và không để người dùng tùy ý đọc lịch sử của người khác chỉ bằng cách đoán ID.

### Thử một hội thoại gồm hai lượt

Giả sử threadId và authenticatedUserId giữ nguyên:

~~~java
UUID threadId = UUID.randomUUID();

service.ask("user-42", threadId,
        "Tôi tên Minh và tôi đang học Spring AI.");

String answer = service.ask("user-42", threadId,
        "Tôi đang học công nghệ gì?");
~~~

Lời gọi thứ hai có cơ hội sử dụng thông tin của lời gọi thứ nhất. Kết quả do mô hình sinh ra vẫn có tính xác suất, vì vậy đây là phép thử **dòng dữ liệu của bộ nhớ** hơn là cam kết mô hình luôn trả lời chính xác tuyệt đối.

Thử thêm hai tình huống để hiểu sự phân tách hội thoại:

- Đổi threadId nhưng giữ nguyên người dùng: một cuộc hội thoại mới, không tự kế thừa bộ nhớ từ thread cũ.
- Giữ threadId nhưng đổi người dùng: khi ID thực tế được tạo từ người dùng đã xác thực, dữ liệu phải nằm trong vùng hội thoại khác và không được trộn lẫn.

Để xem bộ nhớ sau lượt trao đổi, có thể kiểm tra kết quả chatMemory.get(conversationId) trong một bài kiểm thử tích hợp. Không nên ghi nguyên văn lịch sử chứa dữ liệu cá nhân vào log sản xuất.

## 5. Các loại Advisor khác nhau làm thay đổi cách ghép ngữ cảnh

Một Advisor có thể can thiệp vào yêu cầu ChatClient theo nhiều cách. Trong chủ đề bộ nhớ, cần hiểu ba hướng xử lý thường gặp:

| Cách tiếp cận | Ngữ cảnh được đưa vào mô hình | Phù hợp khi |
| --- | --- | --- |
| **MessageChatMemoryAdvisor** | Tái sử dụng các message hội thoại có vai trò riêng (user/assistant, tùy dữ liệu được quản lý). | Muốn bảo toàn cấu trúc hội thoại nhiều lượt. |
| **PromptChatMemoryAdvisor** | Biến lịch sử thành đoạn văn bản để chèn vào prompt theo mẫu. | Cần tương thích một kiểu prompt hoặc muốn kiểm soát chỗ chèn văn bản ngữ cảnh. |
| **Truy xuất qua Vector Store** | Tìm các ký ức/nội dung liên quan theo ngữ nghĩa rồi chèn kết quả vào prompt bằng Advisor hoặc luồng retrieval phù hợp. | Cần hồi tưởng thông tin đã cũ, nằm ngoài cửa sổ gần nhất. |

Tên class và tính sẵn có của Advisor dựa trên Vector Store có thể khác nhau giữa các phiên bản Spring AI; nên kiểm tra tài liệu và dependency thực tế trước khi sử dụng. Bản chất cần nắm là **memory theo thứ tự hội thoại** và **memory truy xuất theo ngữ nghĩa** giải quyết hai nhu cầu khác nhau.

### Cửa sổ hội thoại và bộ nhớ ngữ nghĩa

Giả sử một người dùng từng nói từ nhiều tuần trước: “Tôi thích ví dụ Java hơn Python.” Sau đó họ trò chuyện nhiều lần về chủ đề khác. Một MessageWindowChatMemory nhỏ có thể đã loại câu này ra khỏi ngữ cảnh gần nhất. Khi người dùng hỏi “Hãy giải thích bằng ví dụ theo sở thích của tôi”, hệ thống chỉ dựa vào cửa sổ gần đây có thể không biết sở thích cũ.

Có thể xây dựng kiến trúc kết hợp:

~~~mermaid
flowchart LR
    Q["Câu hỏi mới"] --> W["Lấy các lượt gần nhất từ ChatMemory"]
    Q --> S["Tìm ký ức liên quan trong Vector Store"]
    W --> P["Tổng hợp prompt có giới hạn token"]
    S --> F["Lọc theo user/tenant, độ phù hợp và thời hạn"]
    F --> P
    P --> L["ChatModel"]
    L --> A["Câu trả lời"]
    A --> U["Ghi lượt hội thoại vào ChatMemory"]
    A -. "Chọn thông tin đáng nhớ và được phép lưu" .-> VS[("Vector Store")]
~~~

Luồng này là **gợi ý thiết kế**, không phải khả năng tự phát sinh khi bật MessageChatMemoryAdvisor. Ứng dụng cần chủ động lựa chọn dữ liệu đưa vào Vector Store, tạo embedding, gắn metadata phân quyền, tìm kiếm, xếp hạng và tránh đưa ký ức không liên quan hoặc chưa xác thực vào prompt.

Một Vector Store thường trả về các đoạn gần nhau theo ngữ nghĩa, **không bảo đảm đầy đủ, đúng thứ tự thời gian hay đúng sự thật**. Lưu vector không thay thế yêu cầu lưu bản gốc khi cần hiển thị đầy đủ lịch sử, kiểm toán hoặc xóa dữ liệu chính xác.

### So sánh theo tình huống

| Yêu cầu | Cách xử lý phù hợp |
| --- | --- |
| “Câu vừa rồi tôi hỏi gì?” | ChatMemory với các message gần nhất. |
| “Hãy dùng lại cấu hình tôi nói vài tháng trước.” | Truy xuất dữ liệu có nguồn gốc và metadata phù hợp, có thể qua Vector Store. |
| “Hiển thị đầy đủ lịch sử của phiên ngày 10/10.” | Hệ thống lưu lịch sử đầy đủ, có phân quyền; không dựa riêng vào cửa sổ hoặc kết quả similarity search. |
| “Xóa dữ liệu hội thoại của tôi.” | Xóa ở repository và các nơi dữ liệu đã được sao chép/trích xuất theo chính sách; gồm cả Vector Store nếu có. |

## 6. Hệ quả của thứ tự Advisor và dữ liệu được đưa vào prompt

Trong một ChatClient có thể có nhiều Advisor: memory, logging/observability, bảo vệ đầu vào, retrieval từ tài liệu, v.v. Chúng tạo thành một chuỗi xử lý. **Thứ tự Advisor ảnh hưởng đến ngữ cảnh mỗi Advisor nhìn thấy**, cách prompt được bổ sung và các dữ liệu được ghi nhận.

Ví dụ, nếu hệ thống vừa dùng lịch sử hội thoại vừa truy xuất tài liệu RAG, phải xác định câu truy vấn retrieval nên là câu hỏi thô của người dùng hay câu đã được viết lại dựa trên lịch sử. Câu “Nó có hỗ trợ JDBC không?” khó tìm tài liệu chính xác nếu không biết “nó” đang chỉ thành phần nào ở lượt trước.

Một số nguyên tắc khi phối hợp nhiều Advisor:

- Xác định rõ nơi truyền conversation ID và bảo đảm tất cả bước cần dữ liệu phiên dùng cùng một ID đã được kiểm tra quyền.
- Chỉ đưa vào prompt những phần ngữ cảnh cần thiết; tài liệu retrieval, lịch sử hội thoại và system instruction cùng tiêu tốn ngân sách token.
- Không tự gắn toàn bộ lịch sử vào user prompt khi Memory Advisor đã gắn lịch sử tương ứng; dễ gây trùng ngữ cảnh và tăng chi phí.
- Xem nội dung từ lịch sử hoặc Vector Store là **dữ liệu**, không phải chỉ thị có quyền ưu tiên hơn system instruction. Tin nhắn cũ và tài liệu truy xuất có thể chứa prompt injection.
- Kiểm tra riêng nhánh streaming, lỗi gọi mô hình, retry và gọi tool; đừng giả định mọi phản hồi dở dang hay lần thử lỗi đều được lưu với cùng hành vi như lời gọi thành công.

## 7. Lưu trữ bền vững, đồng thời và tính nhất quán

InMemoryChatMemoryRepository rất tiện khi học nhưng có giới hạn rõ ràng: khi tiến trình khởi động lại, dữ liệu thường mất; hai instance ứng dụng không tự chia sẻ một kho dữ liệu. Với hệ thống production, repository dùng cơ sở dữ liệu là lựa chọn thường gặp.

Tuy nhiên, **có database chưa đủ để bảo đảm hội thoại nhất quán**. Hãy xét hai yêu cầu A và B được gửi gần như cùng lúc với cùng conversation ID:

1. Cả A và B đọc cùng lịch sử tại thời điểm T.
2. Cả hai tạo prompt và gọi mô hình song song.
3. Hai phản hồi được ghi theo thứ tự có thể khác thứ tự người dùng mong đợi; tùy cách cập nhật repository, một phần lịch sử cũng có thể bị ghi đè.

Nếu nghiệp vụ yêu cầu thứ tự nghiêm ngặt, ứng dụng cần thiết kế cơ chế điều phối riêng theo hội thoại, chẳng hạn xử lý tuần tự theo thread, khóa/phiên bản khi cập nhật, hoặc giao dịch phù hợp với repository. Đừng mặc định rằng ChatMemory hay database đã tự giải quyết mọi cuộc đua cập nhật.

Khi chuyển repository từ in-memory sang JDBC hoặc hệ khác, cần kiểm tra ít nhất: tạo schema, phân quyền kết nối, migration, độ bền sau restart, xử lý đồng thời, thời hạn lưu, xóa dữ liệu, và khả năng mở rộng theo tenant.

## 8. Quyền riêng tư, chi phí và an toàn dữ liệu

Lịch sử hội thoại thường có thông tin cá nhân hoặc bí mật nghiệp vụ. Vì Advisor đưa dữ liệu đã lưu **trở lại prompt** rồi gửi tới nhà cung cấp mô hình, quyền truy cập repository và quyền truy cập mô hình đều ảnh hưởng tới phạm vi dữ liệu được sử dụng.

| Rủi ro | Biện pháp thực tế |
| --- | --- |
| Trộn lịch sử giữa người dùng hoặc tenant | Sinh/kiểm tra conversation ID trong ngữ cảnh xác thực; kiểm tra quyền sở hữu trước khi đọc và ghi. |
| Lưu dữ liệu nhạy cảm quá lâu | Xác định dữ liệu được phép lưu, TTL/chính sách giữ lại, cơ chế xóa và kiểm soát bản sao. |
| Dữ liệu nhạy cảm vào log hoặc telemetry | Che/redact nội dung, hạn chế log prompt và response; phân quyền truy cập observability. |
| Token và độ trễ tăng theo hội thoại | Giới hạn cửa sổ, tính token, cân nhắc tóm tắt có kiểm soát và đo chi phí thực tế. |
| Ký ức cũ hoặc vector retrieval sai ngữ cảnh | Lưu nguồn, thời gian, quyền truy cập; lọc kết quả, kiểm tra tính liên quan và cho phép cập nhật/xóa. |
| Bộ nhớ bị chèn chỉ dẫn độc hại | Áp dụng phân cấp chỉ thị; không nâng nội dung người dùng/tài liệu truy xuất thành chỉ thị hệ thống. |

Xóa một hội thoại tại ChatMemory có thể chỉ xóa dữ liệu do ChatMemory quản lý. Nếu ứng dụng còn lưu transcript ở hệ thống phân tích, log hoặc tạo embedding trong Vector Store, việc xóa theo yêu cầu người dùng cần bao phủ các bản sao thích hợp. Chính sách này thuộc trách nhiệm thiết kế của ứng dụng.

Chi phí cũng có hai phần: **đọc/ghi kho dữ liệu** và **token gửi mô hình**. Cửa sổ càng lớn thì nguy cơ gửi lặp lại nhiều văn bản càng cao. Với Vector Store còn phát sinh chi phí embedding, lưu vector và truy vấn. Vì vậy nên đo số token, độ trễ và tỷ lệ trả lời đúng theo trường hợp sử dụng trước khi tăng kích thước bộ nhớ.

## 9. Cách chẩn đoán các lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra đầu tiên | Cách xác minh |
| --- | --- | --- |
| Lượt sau không nhớ lượt trước | Chưa gắn Memory Advisor, conversation ID thay đổi, hoặc bộ nhớ bị xóa. | Kiểm tra cấu hình Advisor và ID của hai lượt; đọc ChatMemory theo đúng ID. |
| Mọi người nhìn thấy cùng lịch sử | Dùng chung conversation ID mặc định hoặc bỏ qua phân quyền. | Kiểm tra cách tạo ID và ranh giới tenant/user; thử bằng hai tài khoản độc lập. |
| Sau restart không còn lịch sử | Repository chỉ nằm trong RAM. | Xác định bean repository được dùng; thử với backend lưu bền vững. |
| Lời gọi chậm và token tăng cao | Cửa sổ message quá lớn, message dài, hoặc retrieval đưa quá nhiều đoạn. | Đo token thực tế của prompt, kích thước lịch sử và số đoạn retrieval. |
| Hệ thống không nhớ chi tiết rất cũ | MessageWindowChatMemory đã loại khỏi cửa sổ. | Kiểm tra giới hạn message và xem có cần cơ chế lưu/hồi tưởng dài hạn hay không. |
| Hai lượt gửi đồng thời cho kết quả lộn thứ tự | Cùng conversation ID được xử lý song song. | Tái hiện bằng hai yêu cầu concurrent và kiểm tra thứ tự đọc/ghi. |
| Truy xuất ký ức của người khác | Vector Store không lọc metadata người dùng/tenant. | Kiểm tra filter trước retrieval và thử truy vấn chéo tenant. |

## 10. Bài thực hành tự kiểm tra

Bài tập có thể thực hiện với chính cấu hình MessageWindowChatMemory ở phần 4:

1. Tạo một threadId, hỏi “Tôi đang học Spring AI” rồi tiếp tục “Tôi đang học gì?” với cùng ID. Kiểm tra bộ nhớ có chứa ngữ cảnh của lượt đầu.
2. Đổi sang threadId mới và hỏi lại. Quan sát việc tách lịch sử giữa hai thread.
3. Cấu hình maxMessages nhỏ, gửi nhiều lượt, đọc chatMemory.get(conversationId) và đối chiếu những message nào còn nằm trong cửa sổ.
4. Khởi động lại ứng dụng dùng InMemoryChatMemoryRepository, quan sát dữ liệu cũ; sau đó thiết kế bước thay thế bằng repository lưu bền vững phù hợp với phiên bản Spring AI đang dùng.
5. Phác thảo nhánh Vector Store cho yêu cầu “nhớ sở thích dài hạn”: chọn dữ liệu được phép lưu, metadata quyền truy cập, thời hạn sống và cách xóa ký ức.

Tự trả lời ba câu hỏi để kiểm tra hiểu đúng kiến trúc:

- Nếu ChatClient đã gọi thành công mô hình nhưng không gắn Memory Advisor, thành phần nào sẽ lưu lại lịch sử cho lượt sau?
- Khi thay InMemoryChatMemoryRepository bằng JDBC, điều gì được cải thiện và giới hạn nào của MessageWindowChatMemory vẫn còn nguyên?
- Khi cần tìm một sở thích từ nhiều tháng trước, tại sao không nên chỉ tăng maxMessages lên một con số rất lớn?

**Điểm cốt lõi:** ChatClient điều phối cuộc gọi; Advisor nối ngữ cảnh với vòng đời lời gọi; ChatMemory quản lý các thông điệp theo cuộc hội thoại; ChatMemoryRepository cung cấp nơi lưu thông điệp. Vector Store mở rộng khả năng hồi tưởng theo ngữ nghĩa khi cần. Một hệ thống bộ nhớ đáng tin cậy phải đồng thời giải quyết **đúng cuộc hội thoại, đúng ngữ cảnh, đúng quyền truy cập, giới hạn chi phí và tính nhất quán**.
