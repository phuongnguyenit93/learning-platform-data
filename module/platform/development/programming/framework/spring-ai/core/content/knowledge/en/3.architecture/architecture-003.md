# Vai trò của Prompt, Message, Generation và ChatResponse

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot gọi mô hình AI thông qua các abstraction của Spring AI như `ChatModel` và `ChatClient`. Để hiểu dữ liệu đi qua các API này, cần phân biệt bốn khái niệm: `Message` mô tả một thông điệp trong hội thoại, `Prompt` đóng gói đầu vào gửi đến mô hình, `Generation` biểu diễn một phương án nội dung do mô hình tạo ra, còn `ChatResponse` là phản hồi tổng thể của lần gọi.

Các kiểu này tạo thành một luồng dữ liệu có cấu trúc. Hiểu đúng vai trò của chúng giúp ứng dụng xây dựng hội thoại, đọc kết quả, sử dụng metadata, xử lý nhiều phương án trả lời và phân biệt phản hồi hoàn chỉnh với dữ liệu streaming. Đây cũng là nền tảng để triển khai prompt template, structured output, đa phương thức, lựa chọn provider, xử lý lỗi và quan sát chất lượng đầu ra không tất định.

Sau bài học, người học có thể:

- Mô tả quan hệ giữa `Message`, `Prompt`, `Generation` và `ChatResponse`.
- Tạo `Prompt` từ các message có vai trò khác nhau và gửi qua `ChatModel`.
- Đọc nội dung cùng metadata của một hoặc nhiều `Generation` trong `ChatResponse`.
- Phân biệt kết quả hội thoại với prompt template, sự kiện streaming và lỗi khi gọi provider.
- Chọn mức abstraction phù hợp giữa `ChatModel` và `ChatClient` cho từng tác vụ.

## 1. Nhìn tổng thể luồng dữ liệu

Một yêu cầu chat thường bắt đầu từ các thông điệp được ứng dụng chuẩn bị. Spring AI gom các thông điệp cùng tùy chọn gọi mô hình thành một `Prompt`. `ChatModel` chuyển yêu cầu đến provider đã cấu hình và nhận về `ChatResponse`. Trong phản hồi có thể có một hoặc nhiều `Generation`; mỗi generation chứa nội dung do mô hình tạo, thường là một `AssistantMessage`, cùng metadata riêng.

```mermaid
flowchart LR
    A[System message] --> D[Prompt]
    B[User message] --> D
    C[Conversation history] --> D
    D --> E[ChatModel]
    E --> F[AI provider]
    F --> G[ChatResponse]
    G --> H[Generation 1..N]
    H --> I[AssistantMessage + metadata]
```

| Thành phần | Câu hỏi mà thành phần trả lời | Vai trò chính |
|---|---|---|
| `Message` | Ai đang nói và nội dung là gì? | Biểu diễn một phần của hội thoại. |
| `Prompt` | Ứng dụng đang gửi toàn bộ yêu cầu nào? | Gom message và tùy chọn gọi mô hình. |
| `Generation` | Mô hình đã tạo ra phương án trả lời nào? | Biểu diễn một kết quả sinh riêng lẻ. |
| `ChatResponse` | Lần gọi mô hình trả về những gì? | Gom các generation và metadata cấp phản hồi. |

Có thể hình dung `Prompt` là gói đầu vào và `ChatResponse` là gói đầu ra. `Message` là đơn vị nội dung ở phía hội thoại; `Generation` là đơn vị kết quả ở phía sinh nội dung. Chúng liên quan với nhau nhưng không thể dùng thay thế cho nhau.

## 2. Message: đơn vị thông điệp của hội thoại

`Message` là abstraction biểu diễn một thông điệp trong cuộc hội thoại với mô hình. Một message có nội dung và loại thông điệp (message type), qua đó cho biết vai trò của nội dung trong ngữ cảnh chat. Tùy loại message, nội dung có thể là văn bản, dữ liệu media hoặc thông tin phục vụ tương tác với công cụ.

### 2.1. Các vai trò thường gặp

Spring AI cung cấp các kiểu message phổ biến trong package `org.springframework.ai.chat.messages`:

| Kiểu message | Ý nghĩa trong hội thoại | Ví dụ sử dụng |
|---|---|---|
| `SystemMessage` | Chỉ dẫn hoặc bối cảnh do ứng dụng thiết lập cho mô hình. | Xác định vai trò trợ lý, phạm vi dữ liệu và cách xử lý khi thiếu căn cứ. |
| `UserMessage` | Nội dung do người dùng cung cấp. | Câu hỏi, yêu cầu, văn bản hoặc media cần phân tích. |
| `AssistantMessage` | Nội dung do mô hình trả lời hoặc thông điệp assistant trong lịch sử. | Câu trả lời trước đó hoặc yêu cầu gọi công cụ do mô hình đề xuất. |
| Tool response message | Kết quả mà ứng dụng trả lại sau khi thực thi công cụ được yêu cầu. | Kết quả tra cứu đơn hàng hoặc dữ liệu từ một dịch vụ nội bộ. |

Vai trò giúp provider hiểu cách diễn giải từng phần hội thoại. Một đoạn văn bản giống nhau có thể mang ý nghĩa khác khi được gửi dưới vai trò system, user hoặc assistant. Ví dụ, câu “Chỉ trả lời dựa trên tài liệu được cung cấp” đặt trong `SystemMessage` là chỉ dẫn của ứng dụng; nếu nằm trong `UserMessage`, đó là yêu cầu của người dùng và có mức ưu tiên khác tùy cách provider xử lý vai trò.

Không nên gộp mọi nội dung thành một chuỗi lớn rồi mất thông tin về vai trò. Tách message giúp giữ cấu trúc hội thoại, quản lý lịch sử và kiểm soát phần chỉ dẫn do ứng dụng đặt ra.

### 2.2. Tạo message và ghép thành Prompt

Ví dụ sau tạo một yêu cầu có system message và user message rồi gọi `ChatModel`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> messages = List.of(
    new SystemMessage("Bạn là trợ lý hỗ trợ khách hàng. Trả lời bằng tiếng Việt."),
    new UserMessage("Hãy giải thích thời gian giao hàng tiêu chuẩn.")
);

Prompt prompt = new Prompt(messages);
ChatResponse response = chatModel.call(prompt);
```

`SystemMessage` và `UserMessage` là hai implementation cụ thể của `Message`. Danh sách message được truyền vào `Prompt`, sau đó `ChatModel.call` gửi yêu cầu đến model được cấu hình. `ChatModel` là abstraction chung; cấu hình ứng dụng quyết định implementation/provider thực tế.

### 2.3. Lịch sử hội thoại là chuỗi message có thứ tự

Để duy trì ngữ cảnh nhiều lượt, ứng dụng thường gửi các message của những lượt trước cùng với yêu cầu hiện tại. Ví dụ:

```java
List<Message> conversation = List.of(
    new SystemMessage("Bạn là trợ lý tư vấn sản phẩm."),
    new UserMessage("Tôi cần một máy tính cho lập trình Java."),
    previousAssistantMessage,
    new UserMessage("Tôi nên ưu tiên bộ nhớ bao nhiêu?")
);

ChatResponse response = chatModel.call(new Prompt(conversation));
```

Trong ví dụ, `previousAssistantMessage` là message assistant được lưu từ lượt trước. Ứng dụng cần quản lý thứ tự và chỉ đưa vào lịch sử những nội dung thuộc đúng cuộc hội thoại, đúng người dùng và còn được phép sử dụng. Việc gửi lại lịch sử không có nghĩa mô hình tự nhớ các lượt trước; ứng dụng đang cung cấp lại ngữ cảnh trong yêu cầu mới.

Lịch sử dài có thể vượt giới hạn ngữ cảnh hoặc làm tăng chi phí token. Vì vậy, ứng dụng nên giới hạn số lượt, tóm tắt phần cũ khi phù hợp và loại bỏ dữ liệu không còn cần thiết. Tóm tắt do mô hình tạo cũng cần được kiểm tra nếu chứa thông tin ảnh hưởng đến quyết định sau đó.

### 2.4. Message có thể chứa media và metadata

Trong yêu cầu đa phương thức, `UserMessage` có thể mang nội dung văn bản cùng media, chẳng hạn hình ảnh. Điều này cho phép người dùng gửi câu hỏi và ảnh sản phẩm trong cùng một lượt. Khả năng xử lý thực tế phụ thuộc vào model và provider; không phải mọi model hỗ trợ cùng loại media hoặc cùng giới hạn kích thước.

Message cũng có thể mang metadata bổ sung. Metadata giúp truyền thông tin có cấu trúc hoặc thông tin phụ trợ theo API tương ứng. Không nên coi metadata tùy ý là chỉ dẫn bảo mật hay bằng chứng rằng nội dung đã được xác thực. Ứng dụng vẫn phải kiểm tra nguồn gốc, quyền truy cập và định dạng dữ liệu trước khi tạo message.

## 3. Prompt: gói yêu cầu gửi đến mô hình

`Prompt` đại diện cho đầu vào của một lần gọi chat. Nó thường bao gồm danh sách `Message` và có thể kèm `ChatOptions` để cấu hình cách sinh nội dung. Vì vậy, `Prompt` không đơn giản chỉ là một chuỗi văn bản. Nó giữ cấu trúc hội thoại và các tùy chọn mà abstraction chat cần chuyển đến model.

### 3.1. Prompt và PromptTemplate là hai khái niệm khác nhau

Tên gọi gần nhau dễ gây nhầm lẫn:

- `Prompt` là đối tượng yêu cầu đã được tạo để gửi đến `ChatModel`.
- `PromptTemplate` là công cụ tạo nội dung prompt từ một mẫu có biến. Template được điền dữ liệu trước khi tạo yêu cầu hoàn chỉnh.

Ví dụ dùng `PromptTemplate`:

```java
import java.util.Map;

import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = new PromptTemplate("""
    Hãy tóm tắt tài liệu sau trong tối đa {maxWords} từ.
    Tài liệu:
    {document}
    """);

Prompt prompt = template.create(Map.of(
    "maxWords", 100,
    "document", documentText
));

ChatResponse response = chatModel.call(prompt);
```

Template giúp tái sử dụng cấu trúc yêu cầu và tách phần cố định khỏi dữ liệu thay đổi. `template.create(...)` tạo ra `Prompt` đã có giá trị cho các biến. Nếu thiếu biến, sai tên biến hoặc dữ liệu không phù hợp, ứng dụng cần phát hiện sớm thay vì gửi một yêu cầu không đầy đủ.

Không nên chèn dữ liệu không tin cậy vào phần chỉ dẫn hệ thống một cách tùy tiện. Với nội dung người dùng hoặc tài liệu truy xuất, hãy xác định rõ đó là dữ liệu cần phân tích. Prompt có thể định hướng mô hình, nhưng không thay thế kiểm tra quyền và xác thực ở backend.

### 3.2. ChatOptions điều chỉnh cách gọi

`Prompt` có thể mang `ChatOptions`, dùng để biểu diễn các tùy chọn như model, temperature, giới hạn token đầu ra hoặc các tham số được provider hỗ trợ. Tên và phạm vi tham số có thể khác nhau giữa provider. Một số tùy chọn phổ biến được abstraction chuẩn hóa; một số khác chỉ có ở cấu hình riêng của provider.

Ví dụ, temperature ảnh hưởng mức độ đa dạng của đầu ra ở những model có hỗ trợ. Giá trị thấp thường hướng đến kết quả ít biến động hơn, nhưng không bảo đảm câu trả lời luôn đúng hoặc hoàn toàn giống nhau. Tham số giới hạn token có thể làm câu trả lời bị dừng trước khi hoàn tất. Ứng dụng cần xem metadata/lý do kết thúc khi có để phát hiện trường hợp đầu ra bị cắt ngắn.

Khi sử dụng `ChatClient`, ứng dụng có thể thiết lập tùy chọn mặc định hoặc tùy chọn cho từng yêu cầu theo API của phiên bản Spring AI đang dùng. Cần xác định rõ cấu hình mặc định, cấu hình theo request và cách provider ưu tiên khi hai nguồn cấu hình cùng cung cấp giá trị.

## 4. Generation: một phương án nội dung do mô hình tạo

`Generation` biểu diễn một kết quả sinh riêng lẻ trong phản hồi chat. Đầu ra của generation thường là một `AssistantMessage`, chứa nội dung assistant mà mô hình tạo ra. Generation còn có thể mang metadata riêng, chẳng hạn lý do kết thúc hoặc thông tin phụ thuộc provider.

Một generation không phải là một token, cũng không phải một message đầu vào. Nó là một phương án đầu ra của lần gọi. Nếu cấu hình yêu cầu nhiều phương án và provider hỗ trợ, một `ChatResponse` có thể chứa nhiều generation. Nếu chỉ có một phương án, danh sách thường chỉ có một phần tử.

Ví dụ đọc generation đầu tiên:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.Generation;

Generation generation = response.getResults().get(0);
AssistantMessage assistantMessage = generation.getOutput();
String answer = assistantMessage.getText();
```

Ở đây:

- `response.getResults()` trả về danh sách các generation.
- `generation.getOutput()` lấy message assistant được tạo ra.
- `assistantMessage.getText()` lấy phần văn bản của message.

Trong ứng dụng thực tế, cần kiểm tra danh sách kết quả có phần tử trước khi truy cập phần tử đầu tiên. Không giả định mọi phản hồi đều có nội dung văn bản: một kết quả có thể chứa yêu cầu gọi công cụ, nội dung đa phương thức hoặc trạng thái đặc biệt tùy model và tác vụ.

### 4.1. Một phản hồi có thể có nhiều Generation

Khi model/provider hỗ trợ sinh nhiều phương án, `ChatResponse` có thể chứa nhiều `Generation`. Mỗi phần tử là một ứng viên độc lập để ứng dụng đánh giá hoặc lựa chọn. Ví dụ, một tác vụ gợi ý tiêu đề có thể yêu cầu nhiều phương án rồi hiển thị cho người dùng chọn.

```java
for (Generation candidate : response.getResults()) {
    AssistantMessage message = candidate.getOutput();
    String candidateText = message.getText();
    // Đưa candidateText qua bước đánh giá hoặc hiển thị phù hợp.
}
```

Khả năng sinh nhiều phương án và tham số điều khiển số phương án phụ thuộc provider/model. Nếu ứng dụng yêu cầu tính năng này, cần xác nhận provider đang dùng hỗ trợ nó. Không nên mặc định danh sách có đúng số phần tử yêu cầu; provider có thể giới hạn, bỏ qua hoặc không hỗ trợ tham số tương ứng.

### 4.2. Metadata của Generation

Metadata cấp generation cung cấp thông tin về kết quả cụ thể. Tùy provider và model, thông tin này có thể bao gồm finish reason (lý do kết thúc), dữ liệu bộ lọc nội dung hoặc thông tin bổ sung khác. Ví dụ về lý do kết thúc có thể là mô hình đã hoàn tất, đạt giới hạn token, yêu cầu gọi công cụ hoặc bị bộ lọc nội dung chặn. Tên và cách biểu diễn cụ thể tùy provider.

Ứng dụng nên dùng metadata để hiểu trạng thái đầu ra. Chẳng hạn, nếu kết quả kết thúc do giới hạn token, nội dung có thể chưa đầy đủ; nếu có yêu cầu gọi công cụ, bước tiếp theo có thể là thực thi công cụ theo quyền backend rồi gửi kết quả trở lại mô hình. Metadata không chứng minh câu trả lời đúng, và giá trị không được provider hỗ trợ có thể không xuất hiện.

## 5. ChatResponse: phản hồi tổng thể của lần gọi

`ChatResponse` là đối tượng kết quả mà `ChatModel.call(Prompt)` trả về. Nó gom danh sách `Generation` và metadata ở cấp phản hồi. Metadata tổng thể có thể cung cấp thông tin như model, mã phản hồi, mức sử dụng token hoặc thông tin provider khác, tùy implementation.

Phân biệt metadata của hai cấp:

| Cấp metadata | Gắn với | Ví dụ thông tin |
|---|---|---|
| Generation metadata | Một phương án đầu ra cụ thể | Finish reason, bộ lọc nội dung hoặc chi tiết riêng của generation. |
| ChatResponse metadata | Toàn bộ phản hồi của request | Model, response ID, usage token hoặc dữ liệu tổng hợp do provider cung cấp. |

Ví dụ đọc cả nội dung và metadata:

```java
ChatResponse response = chatModel.call(prompt);

if (response.getResults().isEmpty()) {
    throw new IllegalStateException("Model không trả về generation nào");
}

Generation first = response.getResults().get(0);
String answer = first.getOutput().getText();

var responseMetadata = response.getMetadata();
var generationMetadata = first.getMetadata();

// Sử dụng metadata để ghi nhận model, usage hoặc finish reason
// nếu provider có cung cấp các trường tương ứng.
```

Đoạn mã minh họa cách truy cập hai cấp metadata; tên trường cụ thể cần đối chiếu với API Spring AI và provider đang cấu hình. Không phải provider nào cũng trả về đầy đủ mọi trường. Ứng dụng nên xử lý trường hợp metadata vắng mặt thay vì giả định luôn có usage, model ID hoặc finish reason.

### 5.1. Vì sao không chỉ lấy String?

Với một giao diện hỏi đáp đơn giản, ứng dụng có thể chỉ cần phần văn bản. Tuy nhiên, nếu luôn rút `ChatResponse` thành `String` quá sớm, ứng dụng sẽ bỏ qua thông tin hữu ích:

- Không còn biết provider/model nào tạo ra kết quả.
- Khó theo dõi usage token và ước lượng chi phí.
- Không kiểm tra được finish reason hoặc trạng thái đầu ra.
- Không thể lựa chọn giữa nhiều generation nếu có.
- Có thể bỏ sót tool call hoặc nội dung không phải văn bản.

Vì vậy, hãy giữ `ChatResponse` ở những tầng cần quan sát, đánh giá hoặc ra quyết định. Chỉ chuyển thành chuỗi tại ranh giới mà sản phẩm thực sự chỉ cần văn bản, chẳng hạn một API trả lời đơn giản cho giao diện.

### 5.2. ChatClient có thể che bớt cấu trúc phản hồi

`ChatClient` cung cấp API fluent để xây dựng yêu cầu và đọc kết quả thuận tiện. Ví dụ:

```java
String answer = chatClient.prompt()
    .system("Bạn là trợ lý kỹ thuật Spring Boot.")
    .user("Giải thích dependency injection.")
    .call()
    .content();
```

`content()` phù hợp khi ứng dụng chỉ cần nội dung văn bản của phương án trả lời mặc định. Khi cần truy cập cấu trúc phản hồi, có thể lấy `ChatResponse` từ response spec:

```java
ChatResponse response = chatClient.prompt()
    .system("Bạn là trợ lý kỹ thuật Spring Boot.")
    .user("Giải thích dependency injection.")
    .call()
    .chatResponse();
```

Sự tiện lợi của `ChatClient` không làm thay đổi ý nghĩa của các đối tượng nền tảng. Phía dưới, yêu cầu vẫn được biểu diễn thành prompt và kết quả vẫn có cấu trúc response/generation. Hãy dùng `.content()` khi cần chuỗi; dùng `ChatResponse` khi cần metadata, nhiều kết quả hoặc logic xử lý nâng cao.

## 6. Kết nối các thành phần trong một vòng hội thoại

Một vòng chat cơ bản có thể được mô tả bằng các bước:

1. Ứng dụng xác thực người dùng và chuẩn bị dữ liệu cần thiết.
2. Ứng dụng tạo `SystemMessage`, `UserMessage` và các message lịch sử phù hợp.
3. Các message được ghép thành `Prompt`, có thể kèm `ChatOptions`.
4. `ChatModel` gửi prompt đến provider đã cấu hình.
5. Provider trả kết quả; Spring AI ánh xạ kết quả thành `ChatResponse`.
6. Ứng dụng đọc `Generation`, `AssistantMessage` và metadata cần thiết.
7. Ứng dụng xác thực đầu ra, lưu lịch sử nếu được phép và quyết định phản hồi tiếp theo.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Spring Boot App
    participant M as ChatModel
    participant P as AI Provider
    U->>A: Gửi câu hỏi
    A->>A: Tạo Message và Prompt
    A->>M: call(Prompt)
    M->>P: Chuyển yêu cầu
    P-->>M: Nội dung sinh và metadata
    M-->>A: ChatResponse
    A->>A: Kiểm tra Generation và đầu ra
    A-->>U: Trả lời đã xử lý
```

Vòng xử lý trên cũng là nơi ứng dụng tích hợp các chức năng khác. Prompt template tạo dữ liệu đầu vào; structured output chuyển nội dung sang kiểu dữ liệu; streaming phát các phần kết quả theo thời gian; bộ kiểm tra xác thực kết quả; hệ thống quan sát ghi nhận metadata. Các chức năng này dùng cùng mô hình dữ liệu nền tảng nhưng có quy trình xử lý riêng.

## 7. Phân biệt ChatResponse với streaming và lỗi

`ChatResponse` thường được hiểu là phản hồi của một lần gọi hoàn tất theo API đồng bộ. Với streaming, `StreamingChatModel` phát một luồng các phần phản hồi theo thời gian (thường qua `Flux<ChatResponse>`). Các phần phát ra trong luồng có thể chỉ chứa nội dung tăng dần, chưa phải câu trả lời cuối cùng đã hoàn chỉnh.

Ví dụ:

```java
Flux<ChatResponse> stream = streamingChatModel.stream(prompt);
```

Ứng dụng có thể trích nội dung từ các phần để hiển thị dần. Nếu cần lưu câu trả lời cuối cùng, phân tích JSON hoặc thực hiện hành động nghiệp vụ, hãy chờ luồng kết thúc bình thường rồi kiểm tra kết quả đầy đủ. Không coi mỗi sự kiện streaming là một `Generation` độc lập hoàn chỉnh.

Lỗi gọi provider cũng cần được phân biệt với một `ChatResponse` có nội dung. Timeout, lỗi xác thực, rate limit hoặc lỗi mạng có thể được biểu diễn qua exception hoặc cơ chế lỗi của luồng reactive, tùy API và provider. Ứng dụng cần xử lý các lỗi đó ở ranh giới gọi mô hình. Một phản hồi không có generation, generation có nội dung rỗng và một request phát sinh exception là những tình huống khác nhau, cần được quan sát và xử lý rõ ràng.

## 8. Những lưu ý khi sử dụng trong ứng dụng thực tế

### Giữ đúng ranh giới trách nhiệm

- `Message` giữ vai trò và nội dung của từng phần hội thoại.
- `Prompt` đóng gói yêu cầu và tùy chọn gửi đến model.
- `Generation` mô tả từng phương án nội dung mà model tạo ra.
- `ChatResponse` giữ toàn bộ kết quả và metadata của lần gọi.

Đừng đặt logic nghiệp vụ vào giả định rằng mô hình luôn trả lời theo một cấu trúc hoặc một vai trò nhất định. Hãy kiểm tra danh sách kết quả, loại nội dung, trường bắt buộc và quyền sử dụng dữ liệu trước khi xử lý tiếp.

### Quản lý lịch sử và dữ liệu nhạy cảm

Chỉ đưa vào `Prompt` các message cần thiết cho tác vụ. Lịch sử có thể chứa thông tin cá nhân hoặc bí mật do người dùng cung cấp; cần áp dụng chính sách lưu trữ, che dữ liệu và quyền truy cập phù hợp. Không đưa toàn bộ lịch sử của một tài khoản vào mọi yêu cầu nếu không có lý do nghiệp vụ.

### Không coi metadata là bằng chứng về độ chính xác

Usage token, model ID, finish reason hoặc response ID giúp đo lường và điều tra. Chúng không chứng minh nội dung sinh ra là đúng. Với câu trả lời liên quan đến chính sách, giá, tồn kho hoặc giao dịch, ứng dụng phải đối chiếu nguồn dữ liệu có thẩm quyền và xác thực quy tắc nghiệp vụ.

### Chú ý khác biệt giữa provider

Spring AI chuẩn hóa các abstraction để giảm phụ thuộc vào SDK riêng của nhà cung cấp. Tuy nhiên, cách provider hỗ trợ role, media, nhiều generation, options, metadata và tool calling có thể khác nhau. Khi đổi provider/model, cần kiểm tra lại hành vi của `Prompt`, mapping message và dữ liệu trả về; không dựa vào việc mã biên dịch thành công để kết luận tính năng tương đương.

## 9. Checklist đọc và xử lý một ChatResponse

- [ ] Prompt chứa đúng message, đúng vai trò và đúng thứ tự hội thoại.
- [ ] Tùy chọn gọi mô hình phù hợp với model/provider đã cấu hình.
- [ ] Ứng dụng xử lý được trường hợp `ChatResponse` không có generation.
- [ ] Mỗi generation được đọc qua output message và kiểm tra loại nội dung phù hợp.
- [ ] Nếu có nhiều generation, ứng dụng xác định rõ cách lựa chọn hoặc đánh giá.
- [ ] Metadata cấp generation và cấp response được phân biệt; trường có thể vắng mặt được xử lý an toàn.
- [ ] Streaming chỉ được coi là hoàn tất khi luồng kết thúc bình thường.
- [ ] Exception, timeout, rate limit và lỗi provider được xử lý riêng với phản hồi hợp lệ.
- [ ] Nội dung quan trọng được kiểm chứng trước khi lưu, hiển thị hoặc dùng cho hành động nghiệp vụ.

Khi hiểu rõ `Message`, `Prompt`, `Generation` và `ChatResponse`, người phát triển có thể đọc được cấu trúc vào/ra của Spring AI thay vì chỉ nhìn một chuỗi văn bản. Đây là cơ sở để xây dựng ứng dụng Spring Boot có hội thoại rõ ràng, quản lý kết quả có chủ đích, khai thác metadata và xử lý an toàn các tình huống phát sinh từ mô hình AI.
