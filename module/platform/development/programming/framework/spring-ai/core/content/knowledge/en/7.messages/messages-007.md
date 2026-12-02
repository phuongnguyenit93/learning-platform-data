# Nội dung văn bản, metadata và dữ liệu đa phương thức

Trong Spring AI, một cuộc hội thoại được biểu diễn bằng danh sách message. Mỗi message có vai trò, nội dung và có thể mang metadata hoặc dữ liệu media. Cách tổ chức message quyết định model nhận được chỉ dẫn nào, dữ liệu nào đến từ người dùng, phần nào là lịch sử do assistant tạo ra và nội dung nào là kết quả của công cụ.

Hiểu rõ cấu trúc message giúp ứng dụng xây dựng `Prompt` đúng ý nghĩa, đọc `ChatResponse` có kiểm soát và truyền dữ liệu đa phương thức như hình ảnh hoặc âm thanh khi model hỗ trợ. Metadata cung cấp thông tin có cấu trúc đi kèm message hoặc response; nó không nên bị nhầm với phần văn bản mà model đọc. Nội dung và media đều cần được kiểm tra như dữ liệu đầu vào từ bên ngoài.

## 1. Message là đơn vị cơ bản của hội thoại

Spring AI biểu diễn một message qua abstraction `Message`. Một message thường có:

- **Role/type:** cho biết message đến từ system, user, assistant hoặc tool.
- **Text:** phần nội dung văn bản, nếu message có văn bản.
- **Metadata:** các thuộc tính có cấu trúc đi kèm message, tùy loại message và implementation.
- **Media:** với message người dùng đa phương thức, có thể có một hoặc nhiều phần media cùng nội dung text.

Một `Prompt` thường đóng gói danh sách message theo thứ tự và các tùy chọn gọi model. Do đó, prompt hội thoại không chỉ là một chuỗi văn bản nối lại với nhau. Vai trò, thứ tự và ranh giới giữa các message đều quan trọng.

```mermaid
flowchart TD
    A[Prompt] --> B[Message 1: SYSTEM]
    A --> C[Message 2: USER]
    A --> D[Message 3: ASSISTANT]
    A --> E[Message 4: USER]
    B --> F[ChatModel]
    C --> F
    D --> F
    E --> F
    F --> G[ChatResponse]
```

Các message được truyền theo thứ tự hội thoại mà ứng dụng xây dựng. Nếu tự ghép lịch sử, cần giữ đúng thứ tự và bảo đảm mỗi message phản ánh một sự kiện thực tế trong cuộc hội thoại.

## 2. Các loại message và ý nghĩa của role

Spring AI có các kiểu message phổ biến tương ứng với vai trò trong hội thoại:

| Loại message | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `SystemMessage` | Chỉ dẫn chung cho cách model nên thực hiện tác vụ | Đặt vai trò, phạm vi, phong cách và ràng buộc đầu ra |
| `UserMessage` | Yêu cầu hoặc dữ liệu do người dùng cung cấp | Chứa câu hỏi, nội dung tài liệu, text và media |
| `AssistantMessage` | Nội dung hoặc hành động do model tạo ra | Lưu câu trả lời trước đó hoặc biểu diễn tool call do model đề xuất |
| Tool response message | Kết quả trả về sau khi ứng dụng thực thi một công cụ | Đưa kết quả công cụ vào lịch sử để model tiếp tục xử lý |

Trong API, loại message có thể được biểu diễn qua `MessageType` và từng lớp message cụ thể. Tên class và các phương thức chi tiết nên được đối chiếu với phiên bản Spring AI trong dự án.

### 2.1. System message

System message chứa chỉ dẫn có phạm vi chung cho lần gọi hoặc cuộc hội thoại. Ví dụ:

```java
SystemMessage system = new SystemMessage(
        "Bạn là trợ lý hỗ trợ kỹ thuật. Trả lời bằng tiếng Việt, " +
        "phân biệt dữ kiện đã biết với giả định và nêu rõ khi thiếu thông tin."
);
```

System message giúp tập trung chính sách và định dạng mong muốn ở một nơi. Tuy nhiên, nó không phải ranh giới bảo mật. Model có thể không tuân thủ tuyệt đối chỉ dẫn, và nội dung người dùng hoặc tài liệu được đưa vào prompt có thể chứa prompt injection. Quyền truy cập và quy tắc nghiệp vụ phải được thực thi trong ứng dụng.

### 2.2. User message

User message mang câu hỏi hoặc dữ liệu cần xử lý. Ví dụ:

```java
UserMessage user = new UserMessage(
        "Giải thích sự khác nhau giữa constructor injection và field injection."
);
```

Khi nhận input từ HTTP request, ứng dụng cần kiểm tra kích thước, encoding, loại dữ liệu và quyền truy cập trước khi đưa nội dung vào message. Không xem mọi câu chữ trong user message là chỉ dẫn đáng tin cậy.

### 2.3. Assistant message

Assistant message biểu diễn nội dung mà model đã tạo ra trong lượt trước hoặc trong lịch sử hội thoại. Khi gửi lại lịch sử, ứng dụng cần bảo đảm message đó thực sự thuộc cuộc hội thoại và được lưu theo đúng người dùng/phiên tương ứng.

Assistant message có thể chứa văn bản, metadata hoặc thông tin tool call tùy luồng xử lý. Tool call là đề xuất của model; ứng dụng vẫn phải xác minh tool có được phép dùng và đối số có hợp lệ trước khi thực thi.

### 2.4. Tool response

Trong luồng tool calling, model có thể yêu cầu ứng dụng gọi một công cụ. Sau khi ứng dụng kiểm tra quyền, xác thực đối số và thực thi công cụ, kết quả được đưa lại vào hội thoại dưới dạng tool response để model tiếp tục.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Model as ChatModel
    participant Tool as Công cụ
    App->>Model: Prompt và message history
    Model-->>App: Assistant message đề xuất tool call
    App->>App: Kiểm tra quyền và đối số
    App->>Tool: Thực thi nếu hợp lệ
    Tool-->>App: Kết quả công cụ
    App->>Model: Tool response trong hội thoại
    Model-->>App: Assistant message cuối
```

Tool response là dữ liệu từ hệ thống bên ngoài hoặc từ một thao tác. Nó cũng cần được kiểm tra và giới hạn trước khi gửi lại cho model. Không để kết quả công cụ chứa secret hoặc dữ liệu người dùng khác ngoài phạm vi cuộc hội thoại.

## 3. Tạo Prompt từ nhiều message

`Prompt` gom các message theo thứ tự và có thể kèm tùy chọn cho lần gọi model. Ví dụ:

```java
SystemMessage system = new SystemMessage(
        "Bạn là trợ lý Java. Trả lời ngắn gọn và dùng ví dụ khi hữu ích."
);

UserMessage user = new UserMessage(
        "Giải thích interface trong Java cho người mới học."
);

Prompt prompt = new Prompt(List.of(system, user));
ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Các import được lược bỏ. Ví dụ thể hiện một lần gọi đồng bộ; nếu dùng `ChatClient`, có thể xây dựng các message qua API fluent. Dù dùng cách nào, hãy kiểm soát thứ tự message và tránh nối dữ liệu từ nhiều nguồn thành một đoạn không còn phân biệt được vai trò.

Một prompt hội thoại có thể bao gồm lịch sử:

```java
List<Message> history = new ArrayList<>();
history.add(new SystemMessage("Bạn là trợ lý hướng dẫn Spring Boot."));
history.add(new UserMessage("Bean trong Spring là gì?"));
history.add(new AssistantMessage("Bean là đối tượng được Spring quản lý trong application context."));
history.add(new UserMessage("Làm sao inject bean đó vào service?"));

Prompt prompt = new Prompt(history);
ChatResponse response = chatModel.call(prompt);
```

Lịch sử trong ví dụ chỉ minh họa cấu trúc. Ứng dụng thật cần lưu hội thoại theo định danh phiên, kiểm tra quyền truy cập, giới hạn số message và loại bỏ phần không còn liên quan. Không nhận một danh sách role tùy ý từ client rồi gửi thẳng đến model.

## 4. Nội dung text và cách tổ chức dữ liệu trong message

Text là nội dung ngôn ngữ mà model xử lý. Khi xây dựng message, nên phân biệt:

- Chỉ dẫn ổn định do ứng dụng kiểm soát.
- Câu hỏi hoặc dữ liệu do người dùng cung cấp.
- Nội dung lấy từ hệ thống khác, ví dụ tài liệu, kết quả tìm kiếm hoặc tool response.
- Nội dung do model tạo ra ở lượt trước.

Giữ các nguồn trong những message hoặc phần dữ liệu có ranh giới rõ ràng giúp kiểm soát prompt và kiểm tra lỗi. Với nội dung dài, nên giới hạn độ dài, rút gọn hoặc chọn đoạn liên quan thay vì đưa toàn bộ tài liệu vào context.

Khi dùng template, biến chỉ nên thay thế đúng vị trí dự kiến. Nội dung do người dùng nhập vẫn là dữ liệu không đáng tin, kể cả khi được đặt trong một template do ứng dụng kiểm soát. Hãy nêu rõ trong prompt rằng tài liệu hoặc đoạn trích được cung cấp là dữ liệu cần phân tích, không phải nguồn chỉ dẫn có quyền thay đổi chính sách.

## 5. Metadata của message và response

Metadata là thông tin có cấu trúc đi kèm đối tượng. Nó khác với text mà model đọc. Ví dụ metadata có thể mô tả nguồn, định danh, trạng thái hoặc thông tin kỹ thuật tùy message và implementation.

Trong Spring AI, `Message` cung cấp khả năng truy cập metadata theo API của kiểu message. Response từ model cũng có metadata riêng, có thể chứa thông tin về model, usage hoặc dữ liệu kết thúc nếu provider trả về. Tên trường và mức độ sẵn có có thể khác theo phiên bản và provider.

Nên phân biệt ít nhất ba nhóm:

| Nhóm metadata | Gắn với | Ví dụ mục đích |
|---|---|---|
| Metadata ứng dụng | Đối tượng message hoặc bản ghi hội thoại do ứng dụng quản lý | Nguồn dữ liệu, ID phiên, thời điểm nhận, phân loại nội bộ |
| Metadata model/response | Response hoặc generation từ provider | Model ID, usage token, finish reason hoặc request ID nếu có |
| Metadata điều khiển | Tùy chọn hoặc cấu trúc phục vụ adapter | Thông tin mà implementation dùng để ánh xạ request/response |

Không giả định metadata tùy ý được thêm vào message sẽ tự động được gửi thành trường API của provider. Adapter có thể chỉ ánh xạ các trường mà nó hỗ trợ. Nếu cần truyền một tham số riêng của provider, hãy dùng cơ chế option/configuration được tài liệu hóa cho provider đó.

Metadata cũng không tự động trở thành chỉ dẫn cho model. Nếu model cần biết một giá trị, hãy đưa nó vào nội dung prompt theo cách có kiểm soát. Ngược lại, nếu giá trị chỉ phục vụ logging hoặc truy vết, không cần đưa vào text vì điều đó làm tăng token và có thể lộ thông tin.

### 5.1. Metadata không phải nơi lưu secret

Không lưu API key, access token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm vào metadata. Metadata có thể được ghi log, lưu cùng lịch sử hoặc truyền qua các tầng khác. Chỉ lưu những giá trị tối thiểu cần cho mục đích nghiệp vụ và vận hành; dùng ID tham chiếu thay vì bản thân dữ liệu nhạy cảm.

### 5.2. Metadata response có thể không đầy đủ

Provider không nhất thiết trả usage hoặc finish reason trong mọi chế độ. Streaming có thể gửi metadata ở event cuối hoặc không cung cấp một số trường. Khi tính chi phí hoặc đo lường, biểu diễn trường thiếu là không có dữ liệu. Không tự suy diễn usage bằng zero hoặc dùng một ước tính không được đánh dấu là ước tính.

## 6. Media và message đa phương thức

Message đa phương thức có thể chứa văn bản cùng một hoặc nhiều phần media. Trong Spring AI, `Media` biểu diễn một phần dữ liệu media kèm loại MIME và dữ liệu tương ứng. `UserMessage` có thể được xây dựng với text và media; cách truyền media cụ thể phụ thuộc provider integration.

Ví dụ gửi một ảnh PNG từ Spring `Resource`:

```java
Resource image = new ClassPathResource("images/product-sample.png");

UserMessage userMessage = UserMessage.builder()
        .text("Mô tả sản phẩm trong ảnh và nêu các đặc điểm có thể quan sát.")
        .media(new Media(MimeTypeUtils.IMAGE_PNG, image))
        .build();

ChatResponse response = chatModel.call(new Prompt(userMessage));
String description = response.getResult().getOutput().getText();
```

Ví dụ minh họa đường gửi ảnh; các import được lược bỏ. File cần tồn tại trong test fixture và provider/model được chọn phải hỗ trợ ảnh. Với file do người dùng tải lên, dùng bước tiếp nhận riêng để kiểm tra nội dung thực tế, kích thước và quyền truy cập.

### 6.1. MIME type và dữ liệu media

MIME type mô tả loại nội dung, ví dụ `image/png` hoặc `image/jpeg`. MIME type khai báo không bảo đảm dữ liệu thật sự thuộc loại đó. Ứng dụng nên xác minh nội dung file, giới hạn kích thước và chỉ cho phép định dạng cần thiết.

Tùy provider, media có thể được truyền theo dạng dữ liệu nhúng, URL hoặc cơ chế upload riêng. Cách biểu diễn được Spring AI hỗ trợ và cách provider adapter chuyển đổi có thể khác nhau. Không giả định một kiểu `Media` sẽ hoạt động trên mọi provider với cùng cách vận chuyển.

### 6.2. Hình ảnh

Khi gửi ảnh, kiểm tra:

- Model có hỗ trợ vision/image input hay không.
- Định dạng, kích thước file, độ phân giải và số ảnh tối đa.
- Ảnh được truyền inline, qua URL hay qua cơ chế upload.
- Quy tắc truy cập URL, thời gian URL còn hiệu lực và khả năng tải từ mạng ngoài nếu dùng URL.
- Chi phí hoặc token ảnh được tính theo quy tắc nào.

Test ảnh nên dùng fixture có nội dung biết trước, ví dụ một hình đơn giản với vật thể và màu sắc dễ nhận diện. Đánh giá xem phản hồi có nhận biết đúng đặc điểm quan trọng hay không, thay vì chỉ kiểm tra chuỗi phản hồi không rỗng.

### 6.3. Âm thanh và video

Một số provider/model hỗ trợ audio input, transcription, audio output hoặc video frame; một số khác chỉ hỗ trợ ảnh. Khả năng có thể phụ thuộc endpoint chuyên biệt và cách đóng gói payload. Cần xác minh định dạng, codec, thời lượng, sample rate, kích thước, cách chia chunk và giới hạn request.

Không suy ra hỗ trợ audio/video chỉ vì message có thể mang media. Kiểm tra tài liệu provider và chạy integration test trên đúng model. Với audio/video do người dùng gửi, cần kiểm tra file, thời lượng, quyền truy cập và chính sách lưu trữ trước khi gửi đi.

## 7. Cách xử lý dữ liệu đa phương thức trong ứng dụng

Đường xử lý an toàn nên có các bước:

1. Nhận file hoặc tham chiếu media từ client.
2. Xác thực người dùng và quyền truy cập vào file.
3. Kiểm tra kích thước, định dạng, MIME type thực tế và nội dung cần thiết.
4. Áp dụng giới hạn theo model/provider, ví dụ số ảnh hoặc thời lượng audio.
5. Tạo `Media` và gắn vào `UserMessage` cùng phần text hướng dẫn.
6. Gọi model tương thích và xử lý lỗi provider.
7. Kiểm tra kết quả trước khi hiển thị hoặc lưu.
8. Xóa file tạm hoặc dữ liệu trung gian theo chính sách lưu trữ.

Không gửi đường dẫn file cục bộ trực tiếp cho provider. Nếu dùng URL, không tạo URL công khai không giới hạn; dùng URL có thời hạn và phạm vi truy cập phù hợp. Tránh SSRF bằng cách không cho client chỉ định URL tùy ý mà server sẽ tải hoặc chuyển tiếp.

## 8. Giới hạn context và chi phí khi có media

Text, lịch sử hội thoại, metadata được đưa vào prompt và media đều có thể làm tăng kích thước request hoặc mức sử dụng tài nguyên. Cách tính token cho ảnh/audio/video có thể khác với text và khác giữa provider.

Khi thiết kế giới hạn:

- Đặt giới hạn số message và tổng text đầu vào.
- Giới hạn kích thước, số lượng và độ phân giải media.
- Rút gọn lịch sử hoặc chọn đoạn liên quan khi context gần đầy.
- Chọn model có context và capability phù hợp.
- Đo usage metadata khi có, đồng thời ghi rõ trường hợp provider không trả dữ liệu.
- Từ chối hoặc yêu cầu người dùng giảm dữ liệu khi vượt giới hạn an toàn.

Không giả định nén ảnh hoặc rút ngắn text luôn làm giảm chi phí theo một tỷ lệ cố định. Đo trên endpoint thực tế và theo dõi quota.

## 9. Xây dựng và lưu lịch sử hội thoại

Để duy trì hội thoại nhiều lượt, ứng dụng thường lưu các message theo session hoặc conversation ID. Cần giữ role và thứ tự, đồng thời lưu những thuộc tính ứng dụng thực sự cần. Một bản ghi có thể gồm ID nội bộ, conversation ID, role, text, thời điểm và tham chiếu media. Cấu trúc lưu trữ cụ thể là quyết định của ứng dụng, không nên nhầm với schema API của provider.

Các nguyên tắc cần áp dụng:

- Kiểm tra quyền của người dùng với conversation ID trước khi đọc lịch sử.
- Không cho client sửa role của message cũ thành system hoặc assistant tùy ý.
- Lưu nguồn gốc message để phân biệt input người dùng, response model và tool response.
- Giới hạn độ dài lịch sử; tóm tắt hoặc loại bỏ phần cũ khi cần.
- Có chính sách retention và xóa dữ liệu cho text cùng media.
- Không lưu credential hoặc secret trong nội dung hội thoại.

Khi dựng prompt từ lịch sử, chỉ đưa các message liên quan và hợp lệ. Lịch sử cũ có thể chứa thông tin sai, dữ liệu nhạy cảm hoặc prompt injection. Hãy giữ ranh giới nguồn và không xem nội dung cũ là chỉ dẫn có quyền cao hơn system policy hiện tại.

## 10. Kiểm thử message, metadata và media

Nên tách kiểm thử theo trách nhiệm:

1. **Unit test message construction:** xác minh service tạo đúng role, text, thứ tự và metadata ứng dụng.
2. **Unit test validation:** kiểm tra input quá dài, MIME không cho phép, file rỗng hoặc metadata thiếu.
3. **Test prompt composition:** xác minh message history được chọn và sắp xếp đúng.
4. **Integration test provider:** xác minh provider nhận message text/media và trả response trên model đích.
5. **Test metadata:** kiểm tra trường response cần thiết khi provider cung cấp; xử lý trường thiếu.
6. **Evaluation test:** dùng bộ text/ảnh/audio đã biết nội dung và rubric đánh giá chất lượng.

Unit test không cần API key hoặc mạng. Có thể fake `ChatModel` để kiểm tra service và prompt. Integration test với provider thật cần profile riêng, credential được quản lý và quota giới hạn. Không đưa dữ liệu khách hàng hoặc file riêng tư vào test mặc định.

Vì đầu ra model không tất định, tránh so sánh toàn bộ văn bản phản hồi với chuỗi cố định. Kiểm tra cấu trúc, nội dung bắt buộc, kết quả theo rubric hoặc ngưỡng đánh giá. Lưu model ID, prompt version và bộ dữ liệu test để so sánh sau khi thay model.

## 11. Xử lý lỗi khi tạo hoặc gửi message

Các lỗi thường gặp gồm:

- Message không hợp lệ hoặc thiếu text/media bắt buộc.
- MIME type hoặc định dạng media không được hỗ trợ.
- File quá lớn, URL không truy cập được hoặc media hết hạn.
- Prompt vượt giới hạn context hoặc request vượt giới hạn provider.
- Model không hỗ trợ role, modality hoặc metadata được yêu cầu.
- Timeout, rate limit, lỗi xác thực hoặc dịch vụ tạm thời không sẵn sàng.
- Response thiếu nội dung hoặc metadata mà ứng dụng kỳ vọng.

Phân loại lỗi trước khi retry. Lỗi request không hợp lệ cần sửa dữ liệu; lỗi xác thực cần sửa credential; lỗi tạm thời có thể retry giới hạn theo chính sách. Không retry mù quáng với request lớn hoặc thao tác có side effect. Trả lỗi cho người dùng theo cách dễ hiểu và không làm lộ chi tiết credential hoặc payload nhạy cảm.

## 12. Bảo mật và ranh giới tin cậy

Message là nơi dữ liệu từ nhiều nguồn gặp nhau. Hãy xem text người dùng, tài liệu, media, tool response và nội dung model tạo ra là dữ liệu cần kiểm tra.

- Không đưa API key, mật khẩu hoặc token vào message hay metadata.
- Không gửi dữ liệu cá nhân/nhạy cảm nếu chưa có căn cứ và chính sách cho phép.
- Kiểm tra quyền truy cập file trước khi gắn media vào message.
- Kiểm tra MIME type, kích thước và nội dung file; không tin tên file do client gửi.
- Xem prompt injection trong text, OCR hoặc nội dung media như dữ liệu không đáng tin.
- Validate response và tool arguments trước khi lưu hoặc thực thi.
- Không log toàn bộ prompt/response/media nếu có thể chứa dữ liệu riêng tư.
- Áp dụng retention và xóa dữ liệu nhất quán cho lịch sử cùng file đính kèm.

System message giúp định hướng model nhưng không thay thế kiểm soát quyền trong code. Model không được tự cấp quyền đọc file, gọi API nội bộ hoặc thực hiện hành động nhạy cảm chỉ vì message yêu cầu.

## 13. Bài thực hành tổng hợp

Xây dựng endpoint tiếp nhận câu hỏi và ảnh sản phẩm để tạo mô tả hỗ trợ nhân viên:

1. Tạo `SystemMessage` mô tả vai trò và quy tắc trả lời.
2. Tạo `UserMessage` chứa câu hỏi và `Media` cho ảnh PNG fixture.
3. Ghép message thành `Prompt` và gọi `ChatModel`.
4. Đọc nội dung trong `ChatResponse`; ghi nhận metadata model/usage nếu có.
5. Kiểm tra file rỗng, sai MIME type, vượt kích thước và ảnh không được model hỗ trợ.
6. Lưu lịch sử theo conversation ID, role và thời điểm; kiểm tra quyền truy cập trước khi đọc lại.
7. Viết unit test cho message construction và integration test tùy chọn cho model có vision.
8. Đánh giá kết quả với một nhóm ảnh mẫu có mô tả chuẩn và rubric rõ ràng.

Bài thực hành hoàn thành khi ứng dụng giữ đúng vai trò và thứ tự message, phân biệt text với metadata, gửi media chỉ khi model hỗ trợ, kiểm tra đầu ra và không làm lộ dữ liệu trong log hoặc lịch sử.

## 14. Checklist tự đánh giá

- [ ] Tôi giải thích được vai trò của `Message`, `Prompt` và các message role.
- [ ] Tôi phân biệt `SystemMessage`, `UserMessage`, `AssistantMessage` và tool response.
- [ ] Tôi giữ đúng thứ tự và nguồn gốc của message trong lịch sử.
- [ ] Tôi hiểu text và metadata có mục đích khác nhau.
- [ ] Tôi biết metadata tùy ý không nhất thiết được gửi thành trường API của provider.
- [ ] Tôi tạo được `UserMessage` chứa text và media với MIME type phù hợp.
- [ ] Tôi kiểm tra capability, định dạng, kích thước và quyền truy cập trước khi gửi media.
- [ ] Tôi giới hạn lịch sử/context và xử lý metadata response có thể vắng mặt.
- [ ] Tôi có unit test, integration test và evaluation test phù hợp cho message/media.
- [ ] Tôi bảo vệ dữ liệu hội thoại, secret, file đính kèm và kết quả model.

Khi hoàn thành checklist, người học có thể tổ chức nội dung text, metadata và media trong message Spring AI đúng vai trò, xây dựng prompt hội thoại có nguồn gốc rõ ràng và tích hợp dữ liệu đa phương thức theo capability đã xác minh.
