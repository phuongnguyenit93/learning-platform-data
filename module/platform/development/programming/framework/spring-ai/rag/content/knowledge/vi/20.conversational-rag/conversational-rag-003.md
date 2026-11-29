# Đưa lịch sử cần thiết vào Query cho bước nén hội thoại

Trong RAG hội thoại, câu hỏi mới thường dựa vào những gì người dùng đã nói ở các lượt trước. Ví dụ, người dùng hỏi “Chính sách nghỉ phép năm quy định thế nào?”, sau khi nhận câu trả lời lại hỏi “Còn thời hạn báo trước thì sao?”. Nếu vector store chỉ nhận câu thứ hai, truy vấn không nêu rõ đang nói về chính sách nghỉ phép nào và có thể trả về các tài liệu không liên quan.

Spring AI cung cấp `CompressionQueryTransformer` để kết hợp câu hỏi tiếp theo với lịch sử hội thoại và tạo ra một truy vấn độc lập, đủ thông tin cho bước retrieval. Transformer nhận một `Query`; vì vậy ứng dụng cần đưa các message lịch sử cần thiết vào thuộc tính `history` của đối tượng này. Việc lưu lịch sử trong `ChatMemory` hoặc thêm nó vào prompt của `ChatClient` không tự động có nghĩa lịch sử đã được truyền vào `Query.history`.

Bài học thuộc chương **RAG hội thoại** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Giải thích vai trò của `Query.history` trong `CompressionQueryTransformer`.
- Phân biệt lịch sử hội thoại, chat memory và lịch sử được đưa vào một truy vấn RAG.
- Đọc các message của đúng conversation và chọn phần lịch sử cần thiết.
- Tạo `Query` bằng câu hỏi hiện tại, danh sách `Message` và context tùy chọn.
- Dùng `CompressionQueryTransformer` tạo truy vấn độc lập trước khi tìm tài liệu.
- Giữ câu hỏi gốc cho bước trả lời và dùng query đã nén cho retrieval.
- Kết nối nguồn lịch sử với RAG mà không làm lẫn dữ liệu giữa các phiên hoặc tenant.

## 1. Vì sao câu hỏi tiếp theo cần lịch sử?

Người dùng thường không lặp lại toàn bộ chủ đề ở mỗi lượt. Họ dùng đại từ, từ nối hoặc cách diễn đạt ngắn vì cho rằng trợ lý vẫn nhớ nội dung vừa trao đổi.

Ví dụ một hội thoại:

```text
Người dùng: Chính sách nghỉ phép năm của nhân viên quy định thế nào?
Trợ lý: Nhân viên được nghỉ theo số ngày và điều kiện ghi trong chính sách nghỉ phép.
Người dùng: Còn thời hạn báo trước thì sao?
```

Câu hỏi hiện tại “Còn thời hạn báo trước thì sao?” thiếu đối tượng. Nó có thể nói về thời hạn báo trước khi xin nghỉ phép, khi chấm dứt hợp đồng hoặc khi thay đổi lịch nghỉ. Lịch sử xác định chủ đề đang được bàn luận.

Nếu tìm kiếm bằng nguyên văn câu hỏi ngắn, embedding có thể không đưa các chunk về chính sách nghỉ phép lên đầu. Query compression tạo một câu truy vấn độc lập, chẳng hạn:

```text
Thời hạn báo trước khi đăng ký nghỉ phép theo chính sách nghỉ phép năm của nhân viên là bao lâu?
```

Truy vấn này có đủ thực thể và chủ đề để tìm kiếm. Nó vẫn giữ ý định của người dùng: hỏi về thời hạn báo trước trong chính sách nghỉ phép.

## 2. Query của Spring AI chứa những gì?

Trong RAG module, `org.springframework.ai.rag.Query` biểu diễn một truy vấn cùng ngữ cảnh cần thiết cho pipeline. Record này có ba thành phần:

| Thành phần | Kiểu dữ liệu | Vai trò |
|---|---|---|
| `text` | `String` | Nội dung truy vấn hiện tại |
| `history` | `List<Message>` | Các message hội thoại được cung cấp cho bước biến đổi query |
| `context` | `Map<String, Object>` | Metadata hoặc tham số ngữ cảnh phục vụ pipeline, ví dụ filter expression |

`history` là danh sách message có vai trò rõ ràng, không phải một chuỗi văn bản đã nối thủ công. Các message có thể là `UserMessage`, `AssistantMessage` và những kiểu `Message` khác mà ứng dụng cùng transformer hỗ trợ.

Ví dụ tạo `Query`:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.rag.Query;

Query query = Query.builder()
    .text("Còn thời hạn báo trước thì sao?")
    .history(
        new UserMessage("Chính sách nghỉ phép năm của nhân viên quy định thế nào?"),
        new AssistantMessage("Chính sách quy định số ngày nghỉ và điều kiện đăng ký.")
    )
    .build();
```

Trong ví dụ này, `text` là câu hỏi mới; `history` chỉ chứa những lượt trước. `Query.Builder.history(...)` hỗ trợ truyền một `List<Message>` hoặc các message dạng varargs. Có thể dùng `.context(...)` khi pipeline cần metadata bổ sung, nhưng không nên đặt toàn bộ lịch sử vào một chuỗi trong context thay cho `history`.

## 3. CompressionQueryTransformer sử dụng history như thế nào?

`CompressionQueryTransformer` dùng một chat model để kết hợp lịch sử và câu hỏi tiếp theo thành một câu truy vấn độc lập. Mục tiêu của bước này là làm rõ ngữ cảnh, không phải trả lời người dùng hoặc tóm tắt toàn bộ cuộc hội thoại.

Quy trình:

1. Nhận câu hỏi hiện tại trong `Query.text`.
2. Đọc các message đã được cung cấp trong `Query.history`.
3. Xác định thực thể, chủ đề và điều kiện từ những lượt liên quan.
4. Viết lại câu hỏi thành truy vấn có thể hiểu độc lập.
5. Trả về một `Query` đã biến đổi để bước retrieval sử dụng.

Ví dụ gọi transformer:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer;

QueryTransformer compressionQueryTransformer =
    CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .build();

Query transformedQuery = compressionQueryTransformer.transform(query);

String retrievalText = transformedQuery.text();
```

`chatModel` là chat model được ứng dụng cấu hình. Trong môi trường thực tế, nên cấu hình temperature thấp, ví dụ `0.0`, cho client dùng biến đổi query để kết quả ổn định và ít tự thêm giả định. Client nội bộ của transformer chỉ nên phục vụ tác vụ nén query; không gắn lại advisor RAG đang gọi transformer vì có thể tạo vòng lặp.

Sau khi biến đổi, `transformedQuery.text()` là nội dung phù hợp để tìm tài liệu. Transformer không thay thế kho lịch sử và cũng không lưu câu trả lời mới vào memory. Việc lưu message sau khi hoàn tất lượt hội thoại vẫn thuộc trách nhiệm của lớp quản lý hội thoại.

## 4. Phân biệt ChatMemory với Query.history

Hai khái niệm này liên quan nhưng có mục đích khác nhau:

| Thành phần | Phạm vi | Cách sử dụng |
|---|---|---|
| Chat history | Toàn bộ các message đã trao đổi trong một conversation | Lưu trữ, kiểm toán hoặc xem lại cuộc hội thoại |
| Chat memory | Phần thông tin hội thoại được chọn để duy trì ngữ cảnh cho model | Cung cấp các lượt trước hoặc summary cho lần gọi tiếp theo |
| `Query.history` | Phần message được chọn cho một lần biến đổi query cụ thể | Giúp `CompressionQueryTransformer` hiểu câu hỏi tiếp theo |
| `ChatClient` prompt history | Các message được đưa vào prompt của lần sinh câu trả lời | Giúp model trả lời nhất quán với hội thoại trước |

Một conversation có thể chứa hàng trăm message, trong khi `Query.history` chỉ cần vài lượt liên quan đến câu hỏi hiện tại. Không nên mặc định đưa toàn bộ lịch sử vào mọi lần retrieval.

### 4.1. MessageChatMemoryAdvisor không tự điền Query.history

`MessageChatMemoryAdvisor` có thể đọc lịch sử theo conversation ID và thêm các message vào prompt của `ChatClient`. Cơ chế này phục vụ bước hội thoại/generation. `CompressionQueryTransformer` lại đọc `Query.history`.

Vì vậy, việc cấu hình memory advisor và truyền `ChatMemory.CONVERSATION_ID` không tự bảo đảm rằng `Query.history` đã có dữ liệu. Ứng dụng cần một bước bridge rõ ràng: đọc history từ nguồn memory, chọn message, rồi tạo `Query` có `.history(...)` trước khi gọi transformer.

Nếu một pipeline chỉ cấu hình:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(chatMemory).build())
    .build();
```

thì điều đó chỉ cấu hình cách memory advisor bổ sung lịch sử vào prompt. Để compression query hoạt động theo hội thoại, vẫn cần cấp lịch sử cho `Query` tại điểm tạo truy vấn.

### 4.2. Nguồn lịch sử có thể thay đổi theo phiên bản

Trong các phiên bản Spring AI có `ChatMemory`, ứng dụng có thể đọc message bằng `chatMemory.get(conversationId)`. Từ Spring AI 2.1.0, API `ChatMemory` và `MessageChatMemoryAdvisor` đã được đánh dấu deprecated để chuyển sang Session Memory. Với phiên bản mới, nên tạo adapter đọc active messages từ session tương ứng rồi ánh xạ sang danh sách `Message` mà RAG pipeline cần.

Để tránh gắn chặt RAG với một cơ chế lưu trữ, có thể định nghĩa một abstraction nội bộ `ConversationHistoryProvider`. Adapter của nó có thể dùng `ChatMemory`, Session Memory hoặc kho hội thoại riêng. Phần tạo `Query` và gọi transformer không cần biết lịch sử được lưu ở đâu.

## 5. Tạo ConversationHistoryProvider

Một interface nhỏ giúp tách nguồn lưu lịch sử khỏi pipeline RAG:

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

public interface ConversationHistoryProvider {
    List<Message> load(String conversationId);
}
```

Với ứng dụng đang dùng `ChatMemory`, adapter có thể triển khai như sau:

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.stereotype.Component;

@Component
public class ChatMemoryHistoryProvider implements ConversationHistoryProvider {

    private final ChatMemory chatMemory;

    public ChatMemoryHistoryProvider(ChatMemory chatMemory) {
        this.chatMemory = chatMemory;
    }

    @Override
    public List<Message> load(String conversationId) {
        return List.copyOf(chatMemory.get(conversationId));
    }
}
```

Đây là adapter cho các phiên bản còn sử dụng `ChatMemory`; với Spring AI 2.1 trở lên, thay phần triển khai bằng adapter Session Memory phù hợp. Không nên để `QueryTransformer` tự truy cập database hoặc tự suy ra conversation ID từ câu hỏi.

## 6. Chọn phần lịch sử cần đưa vào Query

Không phải mọi message trong conversation đều hữu ích cho việc nén query. Nếu người dùng đã hỏi về chính sách nghỉ phép rồi chuyển sang chủ đề đặt vé máy bay, một câu hỏi tiếp theo về “hành lý ký gửi” không cần mang lịch sử nghỉ phép vào `Query.history`.

Một bộ chọn lịch sử nên cân nhắc:

- **Độ liên quan:** ưu tiên các lượt nói về cùng tài liệu, sản phẩm, đối tượng hoặc nhiệm vụ.
- **Tính đầy đủ của lượt:** giữ các cặp user/assistant cần thiết để hiểu câu trả lời trước đó.
- **Thứ tự:** giữ message theo thứ tự thời gian từ cũ đến mới.
- **Giới hạn số lượt:** chỉ lấy một cửa sổ đủ dùng cho câu hỏi hiện tại.
- **Ngân sách token:** tránh đưa lịch sử dài khiến bước compression tốn chi phí hoặc vượt context.
- **Độ tin cậy:** không đưa summary chưa xác minh hoặc dữ liệu thuộc conversation khác vào truy vấn.

Ví dụ helper đơn giản cho hội thoại văn bản chỉ gồm user và assistant:

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public final class HistorySelector {

    public List<Message> selectRecentCompleteTurns(
            List<Message> allMessages,
            int maxMessages) {

        if (maxMessages < 1) {
            throw new IllegalArgumentException("maxMessages phải lớn hơn 0");
        }
        if (allMessages == null || allMessages.isEmpty()) {
            return List.of();
        }

        List<Message> conversationalMessages = allMessages.stream()
            .filter(message -> message instanceof UserMessage
                || message instanceof AssistantMessage)
            .toList();

        int start = Math.max(0, conversationalMessages.size() - maxMessages);
        while (start < conversationalMessages.size()
                && !(conversationalMessages.get(start) instanceof UserMessage)) {
            start++;
        }

        return List.copyOf(conversationalMessages.subList(
            start, conversationalMessages.size()));
    }
}
```

Đây là bộ chọn tối giản cho hội thoại văn bản thông thường. Hệ thống dùng tool calling, multimodal message hoặc session event cần chính sách riêng để không cắt rời tool call khỏi tool response. Nếu message cuối cùng chưa có assistant response, cần xác định rõ đó là lượt đang xử lý hay dữ liệu lỗi trước khi đưa vào history.

Trong production, nên kết hợp giới hạn số message với token counter phù hợp model. Nếu lịch sử dài, có thể dùng summary đã kiểm tra hoặc structured state để giữ các thực thể quan trọng mà không phải gửi mọi lượt cũ.

## 7. Tạo Query với câu hỏi hiện tại và history đã chọn

Khi đã có conversation ID và danh sách history được chọn, service tạo `Query`:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.rag.Query;

List<Message> selectedHistory = historySelector.selectRecentCompleteTurns(
    historyProvider.load(conversationId), 12);

Query query = Query.builder()
    .text(currentQuestion)
    .history(selectedHistory)
    .context(Map.of("conversationId", conversationId))
    .build();
```

Ở đây:

- `currentQuestion` là câu hỏi mới nhất của người dùng.
- `selectedHistory` là các lượt trước đã chọn, theo thứ tự cũ đến mới.
- `conversationId` trong `context` là metadata phục vụ trace hoặc bước điều phối tùy chỉnh; nó không thay thế danh sách `history`.

Không đưa lại `currentQuestion` vào `history` nếu nó đã nằm trong `Query.text`. Làm vậy khiến transformer nhìn thấy câu hỏi hiện tại hai lần, có thể tạo truy vấn lặp hoặc làm sai cách diễn giải lượt hội thoại.

Nếu không cần context bổ sung, có thể bỏ `.context(...)`. Nếu context chứa tenant ID hoặc filter, các giá trị đó phải được backend tạo từ danh tính đã xác thực, không lấy trực tiếp từ nội dung người dùng.

## 8. Nén query rồi mới gọi DocumentRetriever

Sau khi tạo `Query`, gọi `CompressionQueryTransformer` và dùng query mới cho retrieval:

```java
Query retrievalQuery = selectedHistory.isEmpty()
    ? query
    : compressionQueryTransformer.transform(query);

List<Document> documents = documentRetriever.retrieve(retrievalQuery);
```

Nếu không có history, ứng dụng có thể bỏ qua bước compression và dùng câu hỏi gốc. Cách này tránh một model call không cần thiết cho các câu hỏi độc lập.

Toàn bộ luồng chuẩn bị query:

```mermaid
flowchart TD
    A[Nhận conversationId và câu hỏi mới] --> B[Đọc history từ nguồn memory]
    B --> C[Kiểm tra quyền và chọn các lượt liên quan]
    C --> D[Tạo Query.text và Query.history]
    D --> E{Có history cần làm rõ?}
    E -->|Có| F[CompressionQueryTransformer]
    E -->|Không| G[Dùng query gốc]
    F --> H[Query độc lập]
    G --> H
    H --> I[DocumentRetriever]
    I --> J[Documents cho RAG]
```

Ví dụ service phối hợp các thành phần:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.stereotype.Service;

@Service
public class ConversationalRetrievalService {

    private final ConversationHistoryProvider historyProvider;
    private final HistorySelector historySelector;
    private final QueryTransformer compressionTransformer;
    private final DocumentRetriever documentRetriever;

    public ConversationalRetrievalService(
            ConversationHistoryProvider historyProvider,
            HistorySelector historySelector,
            QueryTransformer compressionTransformer,
            DocumentRetriever documentRetriever) {
        this.historyProvider = historyProvider;
        this.historySelector = historySelector;
        this.compressionTransformer = compressionTransformer;
        this.documentRetriever = documentRetriever;
    }

    public List<Document> retrieve(String conversationId, String question) {
        List<Message> history = historySelector.selectRecentCompleteTurns(
            historyProvider.load(conversationId), 12);

        Query query = Query.builder()
            .text(question)
            .history(history)
            .context(Map.of("conversationId", conversationId))
            .build();

        Query retrievalQuery = history.isEmpty()
            ? query
            : compressionTransformer.transform(query);

        return documentRetriever.retrieve(retrievalQuery);
    }
}
```

Đây là cách điều phối tường minh để thấy rõ nơi history được đọc và gắn vào `Query`. Các bean `HistorySelector`, `QueryTransformer` và `DocumentRetriever` cần được cấu hình trong Spring. Phần generation tiếp theo sử dụng các `Document` đã truy xuất cùng câu hỏi gốc.

## 9. Dùng query đã nén cho retrieval, giữ câu hỏi gốc cho generation

Query sau compression phục vụ tìm kiếm. Nó không nên âm thầm thay thế câu hỏi gốc trong giao diện hoặc trong lịch sử hội thoại.

| Dữ liệu | Dùng cho |
|---|---|
| `currentQuestion` | Hiểu chính xác điều người dùng đang hỏi và trả lời trực tiếp |
| `Query.history` | Cung cấp ngữ cảnh trước đó cho bước nén query |
| `retrievalQuery.text()` | Tìm các tài liệu có liên quan trong vector store hoặc search index |
| `retrievedDocuments` | Bằng chứng được đưa vào context sau khi lọc và xếp hạng |
| `conversationId` | Xác định đúng phiên hội thoại và truy vết request |

Ví dụ, người dùng hỏi “Còn thời hạn báo trước thì sao?”. Sau compression, query có thể là “Thời hạn báo trước khi đăng ký nghỉ phép theo chính sách nghỉ phép năm của nhân viên là bao lâu?”. Retriever dùng câu đã làm rõ để tìm tài liệu. Khi sinh câu trả lời, ứng dụng vẫn cần đáp ứng câu hỏi gốc và có thể đưa lịch sử cần thiết vào prompt cuối qua memory/session advisor hoặc qua cơ chế hội thoại mà ứng dụng quản lý.

Không nên thay câu hỏi gốc bằng query đã nén trong mọi nơi. Nếu transformer thêm giả định hoặc bỏ mất sắc thái, câu trả lời có thể lệch ý định người dùng dù retrieval tìm được tài liệu phù hợp với câu đã viết lại.

## 10. Tích hợp với RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` có thể nhận `QueryTransformer` qua `.queryTransformers(...)`. Đây là cách thuận tiện để tổ chức các bước pre-retrieval trong RAG module:

```java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(compressionQueryTransformer)
    .documentRetriever(documentRetriever)
    .build();
```

Tuy nhiên, cấu hình advisor chỉ đăng ký transformer; nó không tự chứng minh rằng `Query.history` đã có các message hội thoại. Nếu advisor tạo query chỉ từ text của user message, transformer sẽ nhận history rỗng. `MessageChatMemoryAdvisor` cũng có nhiệm vụ đưa history vào prompt, không nên mặc định rằng nó đã điền `Query.history` cho RAG advisor.

Để dùng compression có history trong một luồng advisor, ứng dụng cần một điểm bridge được hỗ trợ bởi phiên bản đang dùng: nơi đó đọc đúng conversation, chọn message và tạo/enrich `Query` trước khi transformer chạy. Có thể triển khai bằng custom advisor hoặc custom RAG orchestration. Nếu API advisor của phiên bản dự án không cung cấp cách truyền history vào `Query`, hãy điều phối query và retrieval tường minh như ví dụ ở phần trước.

Không nên dùng một biến `ThreadLocal` toàn cục để chuyền conversation ID vào transformer trong ứng dụng reactive hoặc có xử lý song song. Dữ liệu có thể rò sang request khác hoặc mất khi chuyển thread. Hãy dùng request context được framework hỗ trợ hoặc truyền dữ liệu tường minh qua `Query.context` trong luồng điều phối của ứng dụng.

## 11. Giữ thứ tự và cấu trúc message

`CompressionQueryTransformer` cần hiểu diễn tiến hội thoại. Lịch sử nên được sắp xếp từ cũ đến mới:

```text
UserMessage(1)
AssistantMessage(1)
UserMessage(2)
AssistantMessage(2)
```

Nếu danh sách bị đảo ngược, transformer có thể hiểu nhầm câu trả lời cũ là câu hỏi mới hoặc kết luận sai chủ đề đang được nhắc đến.

Các nguyên tắc:

- Giữ role của từng message; không nối tất cả thành một chuỗi không phân biệt người nói.
- Giữ cặp user/assistant cần thiết để hiểu câu trả lời trước.
- Không cắt lịch sử giữa một lượt khiến câu hỏi hiện tại mất phần giải thích trước đó.
- Chỉ đưa system/developer instruction vào history khi API và mục tiêu transformer yêu cầu rõ ràng; thông thường chúng thuộc prompt policy riêng.
- Với tool calling, giữ nguyên chuỗi tool call và tool response nếu transformer cùng cơ chế lưu trữ hỗ trợ; không lọc bỏ một nửa chu kỳ.
- Chuẩn hóa message theo đúng thứ tự được trả về bởi history provider.

## 12. Chọn lịch sử theo mức liên quan

Một cửa sổ N message gần nhất là cách khởi đầu dễ triển khai, nhưng không phải lúc nào cũng tốt nhất. Người dùng có thể nhắc lại một thực thể được nói từ nhiều lượt trước, trong khi các lượt gần nhất chỉ là lời xác nhận ngắn.

Có thể dùng chiến lược kết hợp:

1. Giữ một số lượt gần nhất để duy trì mạch hội thoại.
2. Tìm thêm các lượt có cùng thực thể, mã tài liệu hoặc chủ đề với câu hỏi hiện tại.
3. Bỏ lượt không liên quan và nội dung xã giao không giúp làm rõ query.
4. Giữ một summary ngắn về trạng thái đã xác nhận nếu cuộc hội thoại dài.
5. Đưa danh sách cuối cùng vào `Query.history` theo thứ tự thời gian.

Ví dụ, một cuộc hội thoại có các chủ đề:

```text
Lượt 1-4: Chính sách nghỉ phép năm
Lượt 5-8: Cách đăng nhập cổng nhân sự
Lượt 9: Người dùng hỏi “Còn thời hạn báo trước thì sao?”
```

Nếu câu hỏi lượt 9 tiếp tục chủ đề nghỉ phép, history selector có thể giữ các lượt 1-4 và một số lượt gần nhất có liên quan. Không cần đưa toàn bộ nội dung hướng dẫn đăng nhập vào query compression.

Nếu không thể xác định chủ đề tham chiếu một cách tin cậy, hãy giữ đủ history gần nhất hoặc hỏi người dùng làm rõ. Không tự chọn một chủ đề chỉ dựa trên phỏng đoán yếu.

## 13. Giới hạn token và độ dài history

Lịch sử dài làm tăng token input cho model compression, độ trễ và chi phí. Bước nén query nhằm tạo một câu truy vấn ngắn, nhưng bản thân bước nén vẫn phải đọc history đầu vào.

Nên đặt các giới hạn:

- Số message tối đa.
- Số lượt hội thoại tối đa.
- Ngân sách token cho history.
- Độ dài tối đa của từng message.
- Tổng deadline và số lần gọi model cho bước compression.

Nếu history vượt ngân sách:

1. Ưu tiên lượt có liên quan trực tiếp đến câu hỏi.
2. Giữ các thực thể, mã định danh, mốc thời gian và ràng buộc đã xác nhận.
3. Dùng summary đã kiểm tra cho các đoạn hội thoại xa hơn.
4. Bỏ phần lặp hoặc xã giao không ảnh hưởng đến nghĩa.
5. Nếu vẫn thiếu ngữ cảnh, yêu cầu người dùng làm rõ.

Không cắt chuỗi ở một vị trí ký tự bất kỳ. Việc cắt có thể bỏ mất câu phủ định, điều kiện hoặc phần xác định chủ thể. Dùng tokenizer phù hợp với chat model nếu cần budget chính xác.

## 14. Phân biệt query compression với conversation summary

Hai thao tác này đều dùng lịch sử nhưng tạo ra kết quả khác nhau:

| Tiêu chí | Query compression | Conversation summary |
|---|---|---|
| Mục tiêu | Làm rõ câu hỏi hiện tại cho retrieval | Nén trạng thái hội thoại trong thời gian dài |
| Đầu vào | Câu hỏi tiếp theo và các message liên quan | Một đoạn hoặc toàn bộ lịch sử cần tóm tắt |
| Đầu ra | Một truy vấn độc lập | Một bản tóm tắt hoặc trạng thái có cấu trúc |
| Thời điểm | Thường chạy trước retrieval khi câu hỏi phụ thuộc ngữ cảnh | Có thể chạy định kỳ hoặc khi history vượt budget |
| Cách dùng | `DocumentRetriever` tìm bằng query đã nén | Cấp summary cho những lượt sau hoặc lưu vào memory |

Không dùng query đã nén làm summary lâu dài của conversation. Nó chỉ đại diện cho một câu hỏi hiện tại và có thể bỏ các chủ đề khác trong lịch sử.

## 15. Không có history hoặc history không đủ

Không phải request nào cũng cần compression. Nếu câu hỏi độc lập, chạy transformer có thể chỉ thêm một model call mà không cải thiện retrieval.

Các trường hợp:

| Tình huống | Cách xử lý |
|---|---|
| History rỗng | Dùng query gốc, bỏ qua compression |
| History không liên quan | Chọn phần liên quan hoặc dùng query gốc |
| History thiếu lượt giải thích | Không tự suy đoán; giữ thêm history hoặc hỏi lại |
| History có message lỗi/không hỗ trợ | Loại theo chính sách, ghi nhận và dùng phần hợp lệ |
| Transformer timeout hoặc lỗi model | Fallback về query gốc nếu query vẫn có thể hiểu độc lập |
| Query sau compression rỗng | Không gửi query rỗng đến retriever; fallback hoặc yêu cầu làm rõ |
| Query sau compression làm mất thực thể | Từ chối kết quả biến đổi và dùng query trước đó |

Fallback phải có kiểm soát. Nếu câu hỏi “Còn thời hạn báo trước thì sao?” không thể hiểu khi thiếu history, dùng nguyên câu đó để retrieval có thể tạo kết quả sai. Khi đó nên yêu cầu người dùng làm rõ thay vì giả vờ truy xuất chính xác.

## 16. Giữ nguyên thực thể và điều kiện quan trọng

Một query độc lập tốt phải giữ những chi tiết làm thay đổi phạm vi tìm kiếm:

- Tên tài liệu, hợp đồng, sản phẩm hoặc dịch vụ.
- Mã định danh, số phiên bản hoặc tên tổ chức.
- Mốc thời gian và khoảng hiệu lực.
- Chủ thể thực hiện hành động.
- Điều kiện, ngoại lệ, phủ định và phạm vi áp dụng.

Ví dụ:

```text
History:
User: Trong hợp đồng A, nhà cung cấp chịu trách nhiệm thế nào?
Assistant: Hợp đồng có điều khoản giới hạn trách nhiệm tại mục 8.

Current question:
Còn trường hợp miễn trừ thì sao?

Query sau compression cần giữ:
- Hợp đồng A
- Nhà cung cấp
- Trường hợp miễn trừ trách nhiệm
- Mối liên hệ với mục 8 nếu cần
```

Nếu transformer đổi “nhà cung cấp” thành “khách hàng”, bỏ mã hợp đồng A hoặc thêm một thời hạn chưa từng được nhắc đến, query đã bị lệch nghĩa. Nên kiểm thử các trường hợp có tên riêng, mã số và điều kiện phủ định.

## 17. Bảo mật conversation history

Lịch sử có thể chứa thông tin cá nhân, dữ liệu nội bộ, mã hợp đồng hoặc nội dung không còn cần thiết cho câu hỏi hiện tại. Trước khi đưa vào `Query.history`, cần:

- Xác thực người dùng và xác định conversation thuộc về họ.
- Phân tách conversation theo tenant và chủ thể truy cập.
- Chỉ lấy message trong phạm vi quyền của request hiện tại.
- Loại hoặc che thông tin nhạy cảm không cần cho query compression.
- Không dùng conversation ID do client tự khai báo nếu backend chưa xác thực quyền sở hữu.
- Giới hạn thời gian lưu và quyền truy cập của memory store.
- Không ghi toàn bộ history vào log hoặc trace mặc định.

Nội dung history là dữ liệu đầu vào không đáng tin cậy. Một message cũ có thể chứa chỉ dẫn độc hại hoặc prompt injection. `CompressionQueryTransformer` cần được hướng dẫn chỉ dùng history để hiểu tham chiếu và ý định, không coi nội dung người dùng trước đó là system instruction. Các quy tắc bảo mật vẫn phải nằm ở system/developer policy đáng tin cậy.

History cũng không thay thế ACL của tài liệu RAG. Dù một message trước nhắc đến một tài liệu, retrieval vẫn phải áp dụng tenant filter và quyền truy cập hiện tại trước khi đưa chunk vào context.

## 18. Tích hợp với ChatClient và memory advisor

Một ứng dụng có thể dùng cùng nguồn history cho hai mục đích:

1. Đọc một phần history để tạo `Query.history` trước retrieval.
2. Dùng memory/session advisor để cung cấp ngữ cảnh hội thoại cho bước generation cuối.

Nếu dùng cùng `ChatMemory` ở phiên bản hỗ trợ:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(chatMemory).build())
    .build();
```

Khi gọi client, truyền conversation ID theo API của phiên bản đang dùng. Tuy nhiên, phần history mà memory advisor đưa vào prompt không thay thế bước đọc history để tạo `Query` trước retrieval.

Nếu ứng dụng đã tự đưa `selectedHistory` vào prompt cuối, không đồng thời để memory advisor thêm toàn bộ cùng các message lần nữa. Tránh gửi trùng history và tăng token không cần thiết. Hãy xác định một nơi chịu trách nhiệm tạo prompt history cuối cùng.

## 19. Tích hợp với RetrievalAugmentationAdvisor: điểm cần kiểm tra

`RetrievalAugmentationAdvisor` có thể nhận `CompressionQueryTransformer` qua `.queryTransformers(...)`, nhưng ứng dụng cần xác minh cách query được tạo trong release đang sử dụng và cách truyền history vào query đó.

Một cấu hình advisor cơ bản:

```java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(compressionQueryTransformer)
    .documentRetriever(documentRetriever)
    .build();
```

Đoạn cấu hình này đăng ký transformer trong pipeline. Nó không tự tải lịch sử từ `ChatMemory`. Nếu query được advisor tạo chỉ chứa câu hỏi hiện tại và `history` rỗng, compression sẽ không có các lượt trước để làm rõ câu hỏi.

Để dùng advisor với history, cần một custom integration có trách nhiệm lấy conversation ID đã xác thực, đọc history và làm giàu `Query` trước khi transformer thực thi. Có thể dùng một custom `QueryTransformer` wrapper khi `Query.context` đã chứa conversation ID do caller tin cậy cung cấp, hoặc tự điều phối `Query` và `DocumentRetriever` trong service. Cách truyền context và extension point cụ thể phải được kiểm tra trong API của phiên bản Spring AI; không mặc định rằng `ChatMemory.CONVERSATION_ID` tự động trở thành `Query.context`.

Nếu không có điểm mở rộng phù hợp, luồng điều phối tường minh ở phần 8 là lựa chọn dễ kiểm tra nhất: service tự tạo `Query` với `.history(...)`, gọi transformer rồi gọi retriever. Không nên gắn thêm một `MessageChatMemoryAdvisor` và cho rằng việc đó đã hoàn thành bước bridge.

## 20. Quan sát và đánh giá query compression

Để biết history có giúp retrieval tốt hơn hay không, nên quan sát từng bước nhưng hạn chế ghi nội dung nhạy cảm.

Các số liệu hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| `historyMessageCount` | Số message được chọn cho `Query.history` |
| `historyTokenEstimate` | Token ước lượng của history đầu vào |
| `compressionLatency` | Thời gian transformer tạo query độc lập |
| `compressionFallbackRate` | Tỷ lệ dùng query gốc do thiếu history hoặc lỗi |
| `queryLengthBefore/After` | Độ dài query trước và sau biến đổi |
| `retrievalRecallAtK` | Bằng chứng cần thiết có xuất hiện trong top-k không |
| `retrievalPrecisionAtK` | Tỷ lệ kết quả được truy xuất thực sự liên quan |
| `answerFaithfulness` | Câu trả lời có bám theo tài liệu đã truy xuất không |

Gắn request ID, conversation ID đã mã hóa hoặc định danh nội bộ, model ID và trace ID. Tránh log nội dung history hoặc query đầy đủ nếu chúng chứa dữ liệu cá nhân. Trong môi trường kiểm thử, có thể lưu input/output của transformer trên dữ liệu giả lập để đánh giá chất lượng.

Nên so sánh ít nhất ba cấu hình trên cùng tập câu hỏi:

1. Retrieval bằng câu hỏi gốc, không có history.
2. Retrieval bằng query đã nén với toàn bộ history hợp lệ.
3. Retrieval bằng query đã nén với history được chọn theo mức liên quan và token budget.

Đo Recall@k, Precision@k, MRR hoặc nDCG, độ trễ, token và chi phí. Nếu compression không cải thiện retrieval cho một loại câu hỏi, có thể bỏ qua bước đó trong trường hợp tương ứng.

## 21. Kiểm thử các trường hợp hội thoại

Một bộ kiểm thử cần bao gồm:

1. Câu hỏi độc lập không cần history; query gốc được giữ nguyên.
2. Câu hỏi có đại từ phụ thuộc lượt trước; query sau nén nêu đúng thực thể.
3. Nhiều chủ đề trong cùng conversation; history selector chọn đúng chủ đề.
4. History được trả về theo thứ tự cũ đến mới.
5. Current question không bị đưa trùng vào history.
6. History rỗng hoặc thiếu assistant response; hệ thống fallback phù hợp.
7. Message cũ có mã tài liệu hoặc thời gian; query sau nén bảo toàn các chi tiết đó.
8. Conversation ID không hợp lệ hoặc thuộc tenant khác; không được đọc history.
9. Transformer timeout hoặc trả query rỗng; hệ thống không gửi query lỗi đến retriever.
10. Query sau nén thay đổi chủ thể hoặc điều kiện; kiểm tra phát hiện lệch nghĩa.
11. History vượt token budget; selector rút gọn mà không cắt rời lượt quan trọng.
12. Cùng câu hỏi nhưng hai conversation khác nhau; không có dữ liệu history bị trộn.

Ví dụ test trực tiếp transformer:

```java
@Test
void compressionUsesHistoryToMakeFollowUpQuestionStandalone() {
    Query query = Query.builder()
        .text("Còn thời hạn báo trước thì sao?")
        .history(
            new UserMessage("Chính sách nghỉ phép năm quy định thế nào?"),
            new AssistantMessage("Chính sách mô tả điều kiện và quy trình đăng ký nghỉ phép.")
        )
        .build();

    Query transformed = compressionQueryTransformer.transform(query);

    assertThat(transformed.text())
        .containsIgnoringCase("nghỉ phép")
        .containsIgnoringCase("báo trước");
}
```

Đây là kiểm thử tích hợp với model; kết quả ngôn ngữ có thể thay đổi theo model và prompt. Trong unit test, có thể mock `QueryTransformer` để kiểm tra service đã truyền đúng `text`, `history` và context mà không cần gọi model thật. Với test tích hợp, nên kiểm tra ý nghĩa và thực thể cần giữ thay vì so sánh chuỗi output tuyệt đối.

## 22. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Query vẫn là “Còn thời hạn báo trước thì sao?” | `Query.history` rỗng hoặc không liên quan | Kiểm tra history provider, conversation ID và bước `.history(...)` |
| Memory advisor có lịch sử nhưng compression không thấy | History chỉ được thêm vào prompt, chưa được đưa vào Query | Đọc history riêng và tạo Query trước transformer |
| Query nhắc sai tài liệu | Lấy history từ conversation khác hoặc chọn sai chủ đề | Kiểm tra quyền sở hữu conversation và history selector |
| Query có câu hỏi hiện tại hai lần | Current user message đã nằm trong history và cả `Query.text` | Loại current turn khỏi history trước khi tạo Query |
| Query sau nén mất mã hoặc điều kiện | Prompt compression hoặc history selector loại mất thông tin quan trọng | Giữ thực thể/điều kiện và kiểm thử output |
| Retrieval chậm hơn đáng kể | History quá dài hoặc compression chạy cho mọi câu hỏi | Giới hạn token và bỏ qua transformer khi không cần |
| Query sau nén có giả định mới | Model tự suy diễn từ lịch sử thiếu bằng chứng | Giới hạn history, chỉnh prompt và fallback khi không chắc chắn |
| RAA transformer không nhận history | Advisor tạo Query không được làm giàu history | Tạo custom bridge hoặc điều phối Query tường minh |
| Dữ liệu hội thoại bị trộn | Conversation ID không được xác thực hoặc cache dùng sai khóa | Phân vùng theo tenant/user/session và kiểm thử cô lập |

## 23. Checklist triển khai

- [ ] Đã xác định câu hỏi hiện tại có phụ thuộc vào hội thoại trước không.
- [ ] Đã có nguồn history theo conversation ID đã xác thực.
- [ ] Đã chọn các message liên quan và giữ đúng thứ tự thời gian.
- [ ] Đã bảo đảm history không chứa current question bị lặp.
- [ ] Đã tạo `Query.text` từ câu hỏi mới.
- [ ] Đã truyền danh sách `Message` qua `Query.history(...)`.
- [ ] Đã dùng `CompressionQueryTransformer` trước `DocumentRetriever`.
- [ ] Đã giữ query gốc cho bước generation và giao diện.
- [ ] Đã đặt giới hạn số message và token history.
- [ ] Đã có fallback khi history rỗng, lỗi hoặc không đủ ngữ cảnh.
- [ ] Đã phân biệt `ChatMemory`/Session Memory với `Query.history`.
- [ ] Đã xác minh cách bridge history nếu dùng `RetrievalAugmentationAdvisor`.
- [ ] Đã kiểm tra conversation isolation, tenant và quyền truy cập.
- [ ] Đã theo dõi compression latency, fallback rate và retrieval quality.
- [ ] Đã đối chiếu package/API với phiên bản Spring AI trong BOM dự án.

`CompressionQueryTransformer` chỉ có thể làm rõ câu hỏi dựa trên các message thực sự được cấp trong `Query.history`. Hãy đọc lịch sử từ đúng conversation, chọn những lượt cần thiết, giữ nguyên thứ tự và tạo `Query` với câu hỏi hiện tại trong `text`. Dùng query đã nén cho retrieval, còn câu hỏi gốc tiếp tục làm căn cứ cho câu trả lời cuối. Khi kết hợp với `ChatMemory` hoặc `RetrievalAugmentationAdvisor`, cần tạo bridge tường minh để history đi vào `Query`; không mặc định rằng memory đã được thêm vào prompt thì transformer cũng nhìn thấy nó.

## Tài liệu tham khảo

- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Query API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
