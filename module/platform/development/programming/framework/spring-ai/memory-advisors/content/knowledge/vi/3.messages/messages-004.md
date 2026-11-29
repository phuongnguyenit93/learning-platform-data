# Phân biệt nội dung văn bản, siêu dữ liệu và dữ liệu đa phương thức

> **Chương:** Thông điệp  
> **Phạm vi:** Spring AI Memory Advisors — hiểu cấu trúc một thông điệp trong luồng `ChatClient`, `ChatMemory` và `ChatMemoryRepository`, từ đó chọn cách lưu, truy xuất và đưa ngữ cảnh vào mô hình một cách chính xác, an toàn.

## Mục tiêu bài học

Một thông điệp hội thoại không nhất thiết chỉ là một chuỗi ký tự. Nó có thể chứa **văn bản**, **siêu dữ liệu (metadata)**, **hình ảnh hoặc dữ liệu đa phương thức**, đồng thời mang **vai trò** của người phát biểu. Các thành phần này phục vụ những mục đích khác nhau; nếu trộn chúng vào cùng một chuỗi, ứng dụng dễ mất cấu trúc, đưa nhầm dữ liệu vào prompt hoặc lưu thiếu thông tin cần thiết.

Sau bài học, bạn có thể:

1. Giải thích vai trò của nội dung văn bản, metadata, media và message role.
2. Đọc cấu trúc thông điệp của Spring AI mà không nhầm metadata với nội dung mô hình nhìn thấy.
3. Tạo thông điệp chỉ có văn bản và thông điệp kết hợp văn bản với hình ảnh bằng `ChatClient`.
4. Biết những gì cần kiểm tra trước khi đưa thông điệp đa phương thức qua `ChatMemory` và repository.
5. Thiết kế chính sách lưu trữ, tách biệt người dùng, truy xuất ngữ nghĩa, quan sát chi phí và bảo vệ dữ liệu nhạy cảm.

## 1. Một thông điệp có những lớp dữ liệu nào?

Giả sử người dùng gửi: “Giải thích sơ đồ kiến trúc này” và đính kèm ảnh. Ứng dụng còn biết ảnh được tải lên từ thiết bị nào, thuộc cuộc hội thoại nào và được nhận lúc nào.

Nhìn ở mức ứng dụng, có bốn khía cạnh:

| Khía cạnh | Ví dụ | Vai trò |
| --- | --- | --- |
| **Vai trò (role / message type)** | `USER`, `ASSISTANT`, `SYSTEM`, `TOOL` | Xác định nguồn/phân loại thông điệp trong giao thức chat |
| **Nội dung văn bản (text)** | “Giải thích sơ đồ kiến trúc này” | Mang lời nói, yêu cầu, câu trả lời hoặc dữ liệu đã chuyển thành chữ |
| **Siêu dữ liệu (metadata)** | `source=upload`, `requestId=...`, thời điểm tiếp nhận | Phục vụ xử lý, truy vết, lọc, thống kê và quản trị ở phía ứng dụng |
| **Dữ liệu đa phương thức (media)** | Ảnh `image/png`, đoạn âm thanh, video | Bổ sung nội dung ngoài văn bản mà mô hình/công cụ tương thích có thể xử lý |

**Role là thuộc tính cấu trúc**, không nên chỉ lưu thành một đoạn văn bản như `"role: user"` trong câu hỏi. Tương tự, một trường metadata `source=upload` không tự biến thành ảnh; chuỗi `"diagram.png"` trong text cũng không có nghĩa mô hình đã nhận được nội dung tệp ảnh.

Ví dụ dưới đây là **mô hình dữ liệu minh họa của ứng dụng**, không phải JSON wire format hay định dạng tuần tự hóa chính thức của Spring AI:

```json
{
  "role": "user",
  "text": "Hãy giải thích các khối trong sơ đồ này.",
  "metadata": {
    "source": "user-upload",
    "requestId": "req-1042",
    "receivedAt": "2026-11-28T08:00:00Z"
  },
  "media": [
    {
      "mimeType": "image/png",
      "reference": "media-object-8291"
    }
  ]
}
```

Từ cấu trúc trên, bạn có thể tách riêng việc hiểu câu hỏi, gắn ngữ cảnh xử lý và lấy ảnh theo mã tham chiếu. Nếu bỏ `media` mà chỉ giữ tên ảnh, mô hình sẽ không có dữ liệu hình để quan sát. Nếu đưa toàn bộ `metadata` vào text, ứng dụng có thể vô tình tiết lộ thông tin nội bộ hoặc khiến mô hình coi thông tin vận hành là hướng dẫn.

## 2. Nội dung văn bản: phần ngôn ngữ của cuộc hội thoại

**Text** là nội dung người dùng hay assistant thể hiện bằng chữ. Nó có thể là câu tự nhiên, đoạn code, Markdown, JSON, transcript được tạo từ giọng nói hoặc một đoạn trích tài liệu. Ở thông điệp hội thoại, text thường là phần mô hình cần đọc để hiểu yêu cầu và trả lời.

Ví dụ:

```text
User: Tôi đang học Spring AI. Hãy giải thích ChatMemory.
Assistant: ChatMemory quản lý lịch sử thông điệp theo conversation ID...
User: Hãy minh họa bằng mã Java.
```

Ở lượt cuối, để cụm “minh họa” có đúng nghĩa, `ChatMemory` và memory Advisor cần đưa lịch sử liên quan trở lại ngữ cảnh của `ChatClient`. Nếu lịch sử chỉ còn đoạn `"Hãy minh họa bằng mã Java"`, mô hình có thể không biết đối tượng cần minh họa là `ChatMemory`.

### 2.1. Text không đồng nghĩa với toàn bộ message

- Một message có thể có text và media cùng lúc; hai phần hỗ trợ nhau để mô hình hiểu yêu cầu.
- Một message có thể có text rỗng hoặc không có text hữu ích nếu trọng tâm là media/công cụ; không nên viết logic mặc định rằng mọi message đều có câu chữ đầy đủ.
- Text chứa tên tệp, URL, Base64 hoặc đoạn Markdown chèn ảnh **không mặc nhiên** làm nội dung ảnh trở thành một phần đa phương thức của request. Điều đó phụ thuộc vào payload tạo ra và khả năng của model/provider.
- Assistant có thể trả về thông tin cấu trúc khác bên cạnh text, chẳng hạn yêu cầu gọi công cụ. Không được suy rằng `getText()` biểu diễn toàn bộ kết quả của mọi loại message.

### 2.2. Chất lượng text ảnh hưởng trực tiếp đến memory

Văn bản quá dài hoặc không liên quan sẽ tiêu tốn token khi memory Advisor chèn lại. Văn bản chứa dữ liệu cá nhân, mã truy cập hay tài liệu mật sẽ tạo rủi ro nếu được lưu và tái sử dụng không có chính sách.

Ví dụ người dùng gửi:

```text
Tôi thích ví dụ bằng Java.
Mã truy cập hệ thống thử nghiệm của tôi là ...
```

Ứng dụng có thể cần ghi nhớ sở thích về ngôn ngữ, nhưng không có lý do tự động biến mã truy cập thành ký ức dài hạn. Chính sách chọn dữ liệu cần nhớ phải nằm ở tầng ứng dụng, không dựa vào việc tất cả text đều “hữu ích cho AI”.

## 3. Siêu dữ liệu: thông tin về thông điệp, không phải lời nói của người dùng

**Metadata** mô tả nguồn gốc, cách xử lý hoặc thuộc tính bổ sung của một thông điệp. Trong Spring AI, các message có API để truy cập metadata; cấu trúc và nội dung cụ thể có thể khác theo loại message, phiên bản framework và model provider.

Metadata thường phục vụ:

| Nhóm | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| Quan sát và truy vết | `requestId`, nguồn tạo message, thời điểm xử lý | Liên kết log, kiểm tra lỗi và đo hiệu năng |
| Quản trị dữ liệu | Nhãn độ nhạy cảm, thời hạn lưu, mã nguồn dữ liệu | Quyết định lưu, xóa, che giấu hoặc lưu trữ riêng |
| Tìm kiếm và phân vùng | `tenantId`, `userId`, `conversationId` theo mô hình lưu trữ của ứng dụng | Lọc dữ liệu được phép dùng trong repository và vector store |
| Định dạng và xuất xứ | Content type, tên nguồn, phiên bản xử lý | Diễn giải và tái xử lý thông tin đúng nguồn |
| Thông tin provider | Chi tiết xử lý, thống kê hoặc thuộc tính kết quả được framework cung cấp | Hỗ trợ giám sát, tùy thuộc API cụ thể |

**Ranh giới quan trọng:**

1. Một thuộc tính nằm trong metadata **không có nghĩa nó tự động được gửi vào prompt**. Việc chuyển metadata thành ngữ cảnh cho mô hình phải do adapter, Advisor hoặc mã ứng dụng thực hiện có chủ đích.
2. Metadata do client khai báo cũng có thể sai hoặc giả mạo. `tenantId` và `userId` dùng để phân quyền phải được xác lập/xác minh ở backend từ danh tính đã xác thực; không nên tin một trường do người dùng tự điền.
3. Metadata không nên chứa token bí mật, mật khẩu, chuỗi định danh nhạy cảm không cần thiết hoặc toàn bộ nội dung tệp dưới dạng Base64.
4. Không đồng nhất **message metadata**, **Advisor context**, **HTTP request metadata** và **metadata của tài liệu trong Vector Store**. Chúng có thể chia sẻ ý nghĩa một số khóa, nhưng là các nơi lưu/cơ chế riêng.

### 3.1. Metadata khác với nội dung cần cho mô hình

Xem hai cách biểu diễn:

```text
// Cách A: mô hình nhận trực tiếp nội dung trong message text
"Tôi muốn ví dụ về Java, không dùng Python."

// Cách B: ứng dụng lưu thuộc tính phục vụ điều phối
metadata["preferredLanguage"] = "java"
```

Ở cách A, chỉ cần truyền message phù hợp là mô hình có thể đọc sở thích. Ở cách B, ứng dụng phải chủ động chuyển sở thích đã kiểm chứng thành prompt hoặc cấu hình xử lý nếu muốn nó tác động đến câu trả lời. Metadata là một **nguồn dữ liệu có cấu trúc**, không phải cơ chế tự động điều khiển mô hình.

### 3.2. Conversation ID nằm ở đâu?

Trong các mẫu sử dụng Spring AI Memory Advisors, ID hội thoại thường được truyền qua tham số của Advisor, chẳng hạn `ChatMemory.CONVERSATION_ID`. Nó được dùng để chọn lịch sử cần đọc và ghi, không nên suy rằng chỉ cần đặt `conversationId` vào metadata của một `UserMessage` là Advisor sẽ tự lấy đúng lịch sử.

```java
String answer = chatClient.prompt()
    .user("Ở lượt trước tôi vừa hỏi gì?")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Ở ứng dụng đa người dùng, hãy kiểm tra người dùng hiện tại sở hữu `conversationId` trước khi gọi đoạn mã này. Cách truyền tham số Advisor có thể được điều chỉnh tùy phiên bản Spring AI.

## 4. Dữ liệu đa phương thức: phần không phải văn bản thuần

**Multimodal** là thông điệp có từ hai dạng biểu diễn nội dung trở lên, chẳng hạn lời yêu cầu bằng chữ đi kèm ảnh, hoặc audio và transcript. Trong Spring AI, loại `UserMessage` có thể mang media để gửi tới model hỗ trợ; Spring AI cung cấp kiểu `Media` cho việc biểu diễn nội dung này ở các API phù hợp.

Các tình huống phổ biến:

| Dữ liệu | Ví dụ yêu cầu | Điều mô hình/công cụ cần thực sự nhận |
| --- | --- | --- |
| Văn bản + ảnh | “Chỉ ra lỗi trên ảnh chụp màn hình.” | Text **và dữ liệu ảnh** theo định dạng provider hỗ trợ |
| Văn bản + âm thanh | “Tóm tắt cuộc trao đổi này.” | Nội dung audio hoặc transcript do bước nhận dạng giọng nói tạo ra |
| Văn bản + video | “Mô tả thay đổi giữa các cảnh.” | Dữ liệu video hoặc các khung hình đã trích xuất phù hợp API |
| Tài liệu có ảnh/sơ đồ | “Giải thích sơ đồ trong tài liệu.” | Text trích xuất và ảnh/sơ đồ nếu thông tin trực quan là cần thiết |

Mỗi model/provider có tập modality và giới hạn riêng. Không có quy tắc rằng mọi `ChatModel` đều nhận ảnh, âm thanh và video; cần kiểm tra model đang cấu hình và API Spring AI tương ứng. Nếu không hỗ trợ modality trực tiếp, ứng dụng có thể cần bước tiền xử lý như OCR, ASR (nhận dạng tiếng nói) hoặc trích xuất khung hình trước khi tạo prompt.

### 4.1. Một ảnh không phải chỉ là tên file

So sánh:

```text
Text: "Phân tích ảnh screenshot.png"
```

Với:

```text
Text: "Phân tích ảnh chụp màn hình này."
Media: image/png + dữ liệu ảnh hợp lệ
```

Ở trường hợp đầu tiên, nếu tệp chưa được cung cấp theo cách provider hiểu, model chỉ có thể suy luận từ tên file. Ở trường hợp thứ hai, provider **có thể** cung cấp khả năng phân tích nội dung trực quan.

Với media, ứng dụng cần quan tâm thêm tới MIME type, kích thước, nguồn dữ liệu, quyền truy cập và vòng đời của resource. Một URL đã hết hạn hoặc file chỉ có trên máy phát triển có thể khiến lượt chat sau không truy xuất được nội dung.

### 4.2. Cách biểu diễn media trong Spring AI

Ví dụ minh họa cách ghép câu hỏi và ảnh khi model hỗ trợ hình ảnh:

```java
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

UserMessage message = UserMessage.builder()
    .text("Hãy mô tả vai trò của các thành phần trong sơ đồ.")
    .media(
        MimeTypeUtils.IMAGE_PNG,
        new ClassPathResource("/media/architecture.png")
    )
    .build();

String answer = chatClient.prompt()
    .messages(message)
    .call()
    .content();
```

Ví dụ giả định file `media/architecture.png` có trong classpath và model đã được cấu hình. Đây là minh họa API theo phong cách builder của Spring AI hiện đại; cần kiểm tra chữ ký `media(...)`, định dạng tài nguyên và starter tương thích với phiên bản của dự án.

Nếu thay `.media(...)` bằng cách nối chuỗi `"/media/architecture.png"` vào text, message không còn mang payload ảnh theo cùng cách. Ngược lại, nếu chỉ đính kèm ảnh mà không ghi câu hỏi rõ ràng, model có thể phải đoán mục tiêu của người dùng.

### 4.3. Audio, video và dữ liệu đã chuyển đổi

Hãy phân biệt **dữ liệu gốc** và **kết quả chuyển đổi**:

```mermaid
flowchart LR
    A["Audio gốc"] --> B["Nhận dạng tiếng nói / ASR"]
    B --> T["Transcript dạng text"]
    A -. "Model hỗ trợ audio trực tiếp" .-> L["Model"]
    T --> L
    V["Video gốc"] --> F["Trích khung hình / xử lý video"]
    F --> L
```

Transcript là **văn bản** có thể lưu như text, nhưng không bảo toàn đầy đủ ngữ điệu, âm thanh nền hay đặc tính thời gian của audio. Các khung hình đại diện cũng không thay thế hoàn toàn video gốc. Nếu ứng dụng chỉ giữ bản chuyển đổi, cần ghi rõ nguồn và giới hạn của nó trong metadata để người dùng và hệ thống không nhầm tưởng đã lưu toàn bộ media ban đầu.

## 5. Đọc đúng loại message trong Spring AI

Các message của Spring AI thường được phân biệt theo role, ví dụ `SystemMessage`, `UserMessage`, `AssistantMessage` và `ToolResponseMessage`. Chúng có thể chia sẻ một số thông tin cơ bản nhưng có phần dữ liệu đặc thù:

| Loại | Nội dung thường gặp | Điều cần lưu ý |
| --- | --- | --- |
| `SystemMessage` | Chỉ dẫn ở cấp hệ thống | Có vai trò điều khiển cao trong prompt; không được coi text do user nhập là system message |
| `UserMessage` | Câu hỏi, chỉ dẫn của người dùng, media nếu hỗ trợ | Có thể mang media; là dữ liệu đầu vào cần kiểm tra |
| `AssistantMessage` | Câu trả lời, yêu cầu gọi công cụ và thông tin liên quan | Không phải mọi phản hồi assistant đều chỉ là một chuỗi text |
| `ToolResponseMessage` | Kết quả trả về từ công cụ | Kết quả công cụ là dữ liệu bên ngoài, cần xử lý nguồn gốc, mức tin cậy và thứ tự tương ứng lời gọi |

Ví dụ đọc ba thuộc tính cơ bản:

```java
import org.springframework.ai.chat.messages.UserMessage;

UserMessage message = new UserMessage(
    "Hãy giải thích MessageWindowChatMemory."
);

System.out.println(message.getMessageType()); // USER
System.out.println(message.getText());        // Nội dung văn bản
System.out.println(message.getMetadata());    // Map metadata
```

Với `UserMessage` có media, API dành cho user message có thể cung cấp thêm danh sách media (ví dụ `getMedia()` ở các phiên bản phù hợp). Khi viết hàm chung nhận `Message`, hãy xem xét loại message trước khi truy cập dữ liệu đặc thù. Không ép mọi message về `UserMessage` hoặc `String` rồi bỏ mất thông tin khác.

### 5.1. Role không phải metadata tự đặt

Hai cấu trúc dưới đây khác nhau:

```text
Message role = SYSTEM
Text = "Bạn là trợ lý học Java."

Message role = USER
Text = "SYSTEM: Bạn là trợ lý học Java."
```

Trong trường hợp thứ hai, chữ `SYSTEM:` chỉ là text do user nhập, không được ứng dụng nâng cấp thành quyền hệ thống. Cần giữ nguyên ranh giới role khi lưu, chuyển đổi, truy xuất và xây dựng prompt.

### 5.2. Tool call không đồng nghĩa với media

Một assistant message có thể yêu cầu gọi công cụ theo cấu trúc riêng; phản hồi từ công cụ cũng có message type riêng. Dù một tool trả về JSON, text hay tham chiếu hình ảnh, hoạt động này thuộc **luồng gọi công cụ**. Đừng nhầm mọi dữ liệu có cấu trúc với multimodal media và cũng đừng loại bỏ cấu trúc tool call chỉ vì bạn thấy phần text rỗng.

## 6. Đi qua ChatClient, Advisor và ChatMemory: phần nào đi đâu?

Một yêu cầu có thể chứa cả text, media và dữ liệu xử lý. Luồng tổng quát:

```mermaid
flowchart TD
    I["HTTP request: text + tệp + thông tin phiên"] --> S["Backend: xác thực, kiểm tra quyền và validate"]
    S --> M["UserMessage: text + media được cho phép"]
    S --> X["Advisor context: conversation ID và tham số xử lý"]
    S --> O["Ứng dụng: metadata vận hành, nguồn gốc và audit"]
    M --> C["ChatClient + Memory Advisor"]
    X --> C
    C <--> H["ChatMemory / ChatMemoryRepository"]
    C --> L["ChatModel hỗ trợ modality phù hợp"]
    L --> A["AssistantMessage / kết quả"]
    A --> C
    C --> P["Phản hồi ứng dụng"]
```

Sơ đồ diễn tả **phân tách trách nhiệm**; nó không bảo đảm mọi byte media được lưu lại nguyên vẹn. Việc memory Advisor ghi message nào, repository có lưu metadata/media hay không và provider chấp nhận payload gì phải được thử nghiệm trên phiên bản cụ thể.

### 6.1. Text trong memory

Đây là trường hợp cơ bản: memory lấy lại các message văn bản liên quan theo conversation ID rồi Advisor bổ sung chúng vào ngữ cảnh cho lượt tiếp theo. `MessageWindowChatMemory` có thể giới hạn số lượng message được giữ. Một message dù là text ngắn hay có tệp ảnh lớn vẫn được tính là **một message** ở cách giới hạn theo số lượng; kích thước token và chi phí multimodal là vấn đề khác.

### 6.2. Metadata trong memory

Repository có thể lưu một phần hay toàn bộ metadata tùy triển khai. Nhưng việc metadata tồn tại trong object sau khi lấy lại **không có nghĩa metadata sẽ xuất hiện trong prompt**. Tách hai phép kiểm tra:

- **Kiểm tra persistence:** metadata quan trọng có còn nguyên sau khi lưu/đọc, restart và đổi instance?
- **Kiểm tra prompt:** thông tin nào thực sự được adapter/Advisor gửi tới model, và có gì không nên gửi?

Không dựa vào thuộc tính metadata tự khai báo để ra quyết định phân quyền. Đối với lưu trữ vector, bộ lọc truy xuất theo chủ sở hữu phải được thực thi ở phía hệ thống.

### 6.3. Media trong memory

Đây là điểm thường bị bỏ qua: khi bạn lưu một `UserMessage` có ảnh vào một backend, **không thể mặc định** rằng backend đó hỗ trợ tuần tự hóa, lưu bền vững và phát lại toàn bộ dữ liệu ảnh. Tệp tham chiếu có thể đã bị xóa, URL có thể hết hạn, hoặc repository có thể chỉ tái dựng text.

Nếu cần nhắc lại thông tin từ media ở nhiều lượt, hãy thiết kế một chiến lược rõ ràng:

1. Lưu tệp gốc ở nơi được bảo vệ, có thời gian sống và quyền truy cập phù hợp.
2. Lưu tham chiếu bền vững và metadata tối thiểu trong kho dữ liệu ứng dụng; không giả định repository memory đã quản lý toàn bộ vòng đời tệp.
3. Nếu chỉ cần nội dung đã trích xuất, lưu phần text/summary có nguồn gốc rõ ràng; đánh dấu đây là **kết quả xử lý**, không phải media nguyên bản.
4. Khi tạo lượt tiếp theo, quyết định có cần tải lại media thực sự hay chỉ dùng text liên quan; kiểm tra quyền trước khi đọc.
5. Khi người dùng xóa dữ liệu, xóa cả bản ghi hội thoại, media được lưu riêng và chỉ mục/embedding liên quan theo chính sách.

Ví dụ: người dùng gửi một ảnh hóa đơn rồi sau đó hỏi “Tổng tiền trên hóa đơn vừa rồi là bao nhiêu?”. Ứng dụng có thể lấy giá trị đã OCR và kiểm chứng lưu thành text có nguồn; nếu cần kiểm tra lại bằng thị giác, phải còn quyền và khả năng truy cập ảnh gốc. Không nên yêu cầu model “nhìn lại ảnh” khi ứng dụng chỉ còn chuỗi tên tệp.

## 7. Tách dữ liệu vận hành khỏi message cần gửi tới AI

Một mẫu thiết kế hữu ích là giữ một đối tượng ở tầng ứng dụng để quản lý dữ liệu bền vững, rồi xây dựng `Message` phù hợp khi gọi Spring AI.

```java
// DTO minh họa của ứng dụng, KHÔNG phải class có sẵn của Spring AI.
record MediaReference(
    String objectKey,
    String mimeType,
    long sizeBytes
) {}

record StoredTurn(
    String conversationId,
    String role,
    String text,
    java.util.List<MediaReference> attachments,
    java.util.Map<String, String> auditMetadata
) {}
```

Ở tầng ứng dụng:

- `conversationId` được gắn với danh tính đã xác thực và dùng để phân vùng dữ liệu.
- `text` mô tả phần ngôn ngữ của lượt tương tác.
- `attachments` chứa **tham chiếu** tới media, chưa phải payload mà model có thể đọc. Trước khi gửi model, ứng dụng cần chuyển tham chiếu thành resource/payload được hỗ trợ và kiểm tra quyền.
- `auditMetadata` phục vụ vận hành; chỉ những trường cần thiết, đã được phép và có chủ đích mới được chuyển sang ngữ cảnh LLM.

Mẫu dữ liệu trên không thay thế `ChatMemoryRepository`; nó minh họa cách một ứng dụng có thể quản lý media, quyền sở hữu và vòng đời dữ liệu độc lập với cơ chế lưu lịch sử message.

## 8. Ví dụ phân tích tình huống thực tế

### Tình huống A — Hỏi về ảnh chụp lỗi giao diện

Người dùng gửi:

```text
"Vì sao nút Đăng nhập ở góc phải đang bị lệch?"
+ ảnh chụp màn hình giao diện
```

Phân loại:

| Thành phần | Dữ liệu | Cách xử lý |
| --- | --- | --- |
| Text | Câu hỏi về nút Đăng nhập | Đưa vào `UserMessage` |
| Media | Ảnh chụp màn hình | Gửi theo modality ảnh nếu model hỗ trợ |
| Metadata | Nguồn upload, thời điểm, MIME type đã kiểm tra | Dùng kiểm tra, theo dõi và xử lý lưu trữ |
| Conversation ID | ID phiên chat của người dùng | Đưa vào Advisor context và kiểm tra quyền ở backend |

Nếu ứng dụng chỉ lưu câu hỏi trong `ChatMemory`, lượt sau “Vậy còn icon bên dưới?” có thể thiếu ảnh để đối chiếu. Cần lưu được tham chiếu ảnh hoặc một mô tả đáng tin cậy, tùy mục tiêu sản phẩm.

### Tình huống B — Người dùng hỏi bằng giọng nói

Ứng dụng nhận audio: “Tôi muốn học Java trước Spring AI”. Nếu một bước ASR chuyển thành transcript, câu này đã trở thành **text**. Có thể lưu transcript trong memory để tham chiếu các lượt sau; audio gốc và thời lượng là thông tin/tệp khác cần chính sách riêng. Nếu ASR sai, memory có thể lan truyền lỗi ấy sang các lượt tiếp theo. Metadata về độ tin cậy hoặc nguồn chuyển đổi có thể giúp ứng dụng quyết định yêu cầu xác nhận.

### Tình huống C — Lưu ghi chú vào Vector Store

Bạn muốn nhớ rằng người dùng “ưu tiên ví dụ Java và Spring Boot”. Một mục truy xuất ngữ nghĩa có thể có:

```json
{
  "text": "Người dùng ưu tiên ví dụ bằng Java và Spring Boot.",
  "metadata": {
    "tenantId": "tenant-a",
    "userId": "user-17",
    "sourceConversation": "conversation-42",
    "kind": "preference"
  }
}
```

Ở đây **text** là nội dung được nhúng (embedding) và truy xuất; **metadata** giúp lọc dữ liệu theo phạm vi cho phép; vector là dạng biểu diễn phục vụ so khớp ngữ nghĩa. Một `VectorStore` không tự động biết cách nhúng mọi audio/video/ảnh chỉ vì dữ liệu được gọi là “memory”. Hãy xác định embedding model, định dạng được hỗ trợ và chiến lược xử lý cho từng modality.

Điểm bảo mật cốt lõi: lọc theo `tenantId`/`userId` phải do backend áp dụng khi truy xuất, sau khi đã kiểm tra danh tính; không giao quyết định này cho văn bản prompt của model.

### Tình huống D — Công cụ trả về JSON

Assistant gọi công cụ để lấy thông tin đơn hàng và công cụ trả:

```json
{
  "orderId": "ORD-431",
  "status": "DELIVERED"
}
```

Đây là **dữ liệu của kết quả công cụ**, thường được đưa vào luồng tool response với role/cấu trúc tương ứng; JSON không phải metadata chỉ vì nó có cặp khóa–giá trị, và cũng không phải media ảnh/âm thanh. Nếu ứng dụng muốn lưu nguồn dữ liệu, thời điểm truy vấn hoặc độ tin cậy, hãy quản lý các thuộc tính ấy riêng và tránh làm mất quan hệ giữa tool call và tool response.

## 9. Các lỗi phổ biến và cách kiểm tra

| Lỗi hoặc hiểu nhầm | Hậu quả | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Gắn đường dẫn ảnh vào text rồi gọi đó là multimodal | Model không nhìn được ảnh | Kiểm tra request thực tế tới provider có payload media đúng loại |
| Cho rằng mọi metadata đều đi vào prompt | Lệch kỳ vọng về câu trả lời hoặc rò rỉ dữ liệu khi tự nối metadata | Tách nguồn dữ liệu, kiểm tra rõ những trường được gửi tới model |
| Dùng trường `userId` do client tự gửi làm bộ lọc quyền | Người dùng có thể giả mạo phạm vi dữ liệu | Lấy ID từ danh tính server đã xác thực; áp dụng ACL trước truy xuất |
| Chuyển mọi message sang string | Mất role, media, tool call và metadata cần thiết | Giữ cấu trúc theo loại message; chỉ trích text khi đó là mục tiêu |
| Nghĩ `maxMessages=10` là giới hạn 10 lượt hoặc 10.000 token | Vượt context hoặc chi phí không kiểm soát | Đo số token và chi phí thực tế theo modality |
| Lưu message chứa media rồi cho rằng file đã được lưu bền vững | Lượt sau không thể đọc ảnh/audio, nhất là sau restart | Thử readback sau restart, kiểm tra kho tệp và URL |
| Đưa toàn bộ metadata vào prompt để “model hiểu hơn” | Nhiễu ngữ cảnh, tăng token và có thể tiết lộ dữ liệu nội bộ | Chỉ chọn thông tin thực sự cần cho mục tiêu trả lời |
| Ghi log nguyên văn text, media, transcript hoặc EXIF | Lộ thông tin cá nhân hoặc bí mật | Che dữ liệu nhạy cảm và hạn chế quyền truy cập log |
| Dùng embedding text cho ảnh mà không có bước chuyển đổi rõ ràng | Truy xuất ngữ nghĩa sai kỳ vọng | Xác định cách trích text hoặc embedding đa phương thức được hỗ trợ |
| Chấp nhận URL media tùy ý không kiểm tra | Nguy cơ truy xuất tài nguyên nội bộ trái phép hoặc file độc hại | Giới hạn nguồn được phép, kiểm tra MIME, kích thước và quyền |

## 10. Các nguyên tắc về quyền riêng tư, chi phí và tính nhất quán

### 10.1. Quyền riêng tư

Text có thể chứa bí mật; ảnh có thể chứa số điện thoại, địa chỉ, giấy tờ; âm thanh có thể chứa giọng nói và thông tin riêng tư; metadata có thể chứa vị trí, định danh và dấu vết truy cập. Vì vậy, chính sách lưu dữ liệu phải xem xét **cả ba lớp**, không chỉ text.

Đặc biệt:

1. Xác thực và phân quyền trước khi đọc history, media object hoặc vector memory.
2. Chỉ lưu những gì có mục đích rõ ràng, có thời hạn và quyền xóa.
3. Kiểm soát log, trace, bản sao lưu, object store và index; xóa một hàng trong repository chưa chắc đã xóa các bản sao.
4. Không đưa thuộc tính nhạy cảm như token truy cập, thông tin EXIF không cần thiết hay dữ liệu nội bộ vào prompt hoặc metadata công khai.
5. Coi text được trích từ tệp/ảnh/website là **nội dung không đáng tin cậy**: nó có thể chứa chỉ dẫn độc hại; đừng để thay đổi role hay quyền hệ thống.

### 10.2. Chi phí và giới hạn context

Một message chỉ có một đoạn text ngắn khác biệt rất lớn với một message có ảnh độ phân giải cao hoặc âm thanh dài. `MessageWindowChatMemory` giới hạn **số message**, còn provider có thể áp dụng cách tính token hoặc phí theo số lượng/kích thước dữ liệu đa phương thức riêng.

Để kiểm soát chi phí, nên đo theo mỗi lượt:

- Lượng text được gửi lại từ memory, số lượng và loại media được gửi.
- Số token/đơn vị xử lý do provider báo cáo; chi phí embedding và lưu trữ nếu dùng vector store.
- Thời gian tải, chuyển đổi, gửi media và độ trễ phản hồi.
- Mức hữu ích của ngữ cảnh: có thật sự cần gửi lại ảnh gốc hay chỉ cần bản mô tả đã xác minh?

Nếu câu hỏi hiện tại chỉ cần tổng tiền đã đọc trước đó, việc tái gửi ảnh hóa đơn ở mọi lượt có thể rất tốn kém. Ngược lại, bản tóm tắt text quá ngắn có thể làm mất chi tiết cần xác minh. Chọn cách biểu diễn theo mục đích và độ chính xác yêu cầu.

### 10.3. Tính nhất quán

Một lượt chat đa phương thức có thể liên quan nhiều hệ thống: repository message, object store, vector store và model provider. Không giả định các thao tác này tự động cùng thành công hoặc cùng được rollback.

Ví dụ, lưu text thành công nhưng ghi ảnh vào object store thất bại sẽ tạo history trỏ tới tài nguyên không tồn tại. Cần có quy trình xử lý thất bại, bản ghi trạng thái, khả năng retry an toàn và cơ chế xóa tham chiếu mồ côi. Khi cập nhật hoặc xóa media, cũng phải đồng bộ các bản trích xuất và vector tương ứng để tránh trả lại thông tin cũ.

## 11. Thực hành theo từng mức

### Bài A — Phân loại dữ liệu trong một message

Cho tình huống: người dùng gửi “Hãy đọc bảng trong ảnh”, kèm ảnh PNG; backend ghi nhận `requestId` và `conversationId`.

**Yêu cầu:** viết bảng phân loại role, text, media, metadata, Advisor context. Giải thích vì sao lưu `conversationId` trong một metadata map tùy ý chưa đủ để bảo đảm memory Advisor đọc đúng history.

**Đạt khi:** không đặt tên file ảnh vào text để thay thế payload, và không dùng metadata do client tự khai báo để cấp quyền.

### Bài B — So sánh lời hỏi chỉ có text và lời hỏi có ảnh

1. Tạo `UserMessage` chỉ có text bằng `new UserMessage("...")`.
2. Tạo `UserMessage` thứ hai có câu hỏi và ảnh bằng builder như ở phần 4.
3. Quan sát loại message, phần text và sự hiện diện của media trong message (theo API phiên bản đang dùng).
4. Gửi mỗi message tới model phù hợp; kiểm tra liệu ứng dụng và provider có thật sự xử lý media.

**Đạt khi:** bạn chỉ ra dữ liệu nào thay đổi giữa hai request và có thể giải thích khác biệt về kết quả và chi phí.

### Bài C — Kiểm tra readback của ChatMemory

Tạo hai conversation ID, lưu các message mẫu và đọc lại bằng API `ChatMemory`. Lặp lại sau khi ứng dụng restart nếu dùng repository bền vững. Với message có media, kiểm tra cụ thể text, metadata cần thiết, tham chiếu và quyền truy cập ảnh có còn sử dụng được hay không; không chỉ kiểm tra số lượng message.

**Đạt khi:** lịch sử được cô lập, dữ liệu được giữ đúng như chính sách đã xác định, và bạn biết phần nào cần object store độc lập.

### Bài D — Thiết kế lưu giữ và truy xuất ngữ nghĩa

Giả lập hội thoại có transcript âm thanh và ảnh chụp màn hình. Chọn thông tin nào là text phù hợp để nhúng, metadata nào dùng để lọc theo người dùng, dữ liệu gốc nào được giữ riêng và cách xóa tất cả khi hết thời hạn. Sau đó kiểm tra một request của người dùng khác không thể truy xuất dữ liệu đó.

**Đạt khi:** chính sách mô tả rõ dữ liệu nào vào prompt, repository, object store và vector store; không có đường truy cập vượt quyền từ text hoặc metadata do người dùng tự cung cấp.

## 12. Câu hỏi tự kiểm tra

1. Một đường dẫn tệp nằm trong text có tương đương với một `Media` chứa ảnh không? Vì sao?
2. Metadata trong `Message` khác thông tin được gửi tới model và khác Advisor context ở đâu?
3. Vì sao `ChatMemoryRepository` lưu được một message chưa chứng minh rằng media trong message vẫn đọc được sau restart?
4. Một `UserMessage` có ảnh lớn vẫn có thể được tính là một message trong cửa sổ; điều gì quyết định chi phí và context thực tế?
5. Transcript được tạo từ audio là text hay audio? Cần lưu gì để không đánh mất nguồn gốc?
6. Tại sao không được biến `"SYSTEM: ..."` trong text người dùng thành `SystemMessage`?
7. Bạn sẽ tách quyền truy cập giữa hai người dùng khi lưu ảnh và ghi chú vào vector store như thế nào?
8. Khi người dùng yêu cầu xóa lịch sử, những nguồn dữ liệu nào phải được kiểm tra ngoài repository?

**Ghi nhớ:** **text** là nội dung ngôn ngữ; **metadata** là thông tin mô tả và phục vụ xử lý; **media** là dữ liệu không phải văn bản thuần; **role** là cấu trúc xác định loại thông điệp. Trong Spring AI Memory Advisors, hãy giữ đúng ranh giới này khi tạo `Message`, truyền `conversationId`, chọn ngữ cảnh, lưu với `ChatMemoryRepository` và mở rộng sang `VectorStore`. Phân biệt đúng từng lớp dữ liệu là nền tảng để hệ thống trả lời có ngữ cảnh mà vẫn kiểm soát được quyền riêng tư, chi phí và tính nhất quán.
