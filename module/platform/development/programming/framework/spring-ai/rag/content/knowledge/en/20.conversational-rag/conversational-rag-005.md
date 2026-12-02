# Giới hạn lịch sử và tránh truy xuất bằng toàn bộ cuộc hội thoại

Trong ứng dụng **SPRING_AI_RAG**, câu hỏi hiện tại thường phụ thuộc vào những lượt trao đổi trước đó. Người dùng có thể hỏi “còn môi trường production thì sao?”, “so sánh với phương án vừa nói” hoặc “vậy thời hạn của nó là bao lâu?”. Nếu gửi riêng câu hỏi mới đến retriever, hệ thống có thể không biết đối tượng đang được nhắc đến. Nhưng nếu đưa toàn bộ cuộc hội thoại vào truy vấn tìm kiếm, truy vấn sẽ chứa nhiều chủ đề cũ, câu trả lời trước, lời chào, thông tin không còn liên quan và cả dữ liệu nhạy cảm.

Cách thiết kế phù hợp là quản lý lịch sử hội thoại như một nguồn ngữ cảnh riêng, có giới hạn và được chọn lọc. Lịch sử giúp hiểu ý định hiện tại, giải quyết tham chiếu và duy trì mạch trao đổi. Truy vấn retrieval nên được tạo từ câu hỏi hiện tại cùng phần lịch sử tối thiểu cần thiết. Bằng chứng để trả lời vẫn phải đến từ kho tri thức hoặc nguồn dữ liệu được phép, không mặc nhiên lấy các câu trả lời cũ của chat model làm sự thật.

Bài học này trình bày cách giới hạn lịch sử theo số lượt và ngân sách token, chọn thông tin liên quan, viết lại câu hỏi thành truy vấn độc lập, tách lịch sử khỏi bằng chứng RAG, tổ chức ChatMemory trong Spring AI và bảo vệ dữ liệu hội thoại.

## 1. Vì sao không nên truy xuất bằng toàn bộ cuộc hội thoại?

Một cuộc hội thoại dài có thể chứa nhiều chủ đề và mục tiêu khác nhau. Ví dụ, người dùng trao đổi về cấu hình embedding, sau đó hỏi về chính sách lưu log, rồi chuyển sang chi phí vận hành. Nếu ghép tất cả các lượt thành một chuỗi và dùng chuỗi đó làm query, embedding của truy vấn sẽ đại diện cho hỗn hợp chủ đề thay vì câu hỏi đang cần trả lời.

Những vấn đề thường gặp:

- **Nhiễu chủ đề:** các nội dung cũ làm thay đổi trọng tâm của truy vấn hiện tại.
- **Trọng số sai:** một chủ đề được thảo luận nhiều lượt có thể lấn át câu hỏi mới dù không còn liên quan.
- **Tham chiếu mơ hồ:** lịch sử có nhiều đối tượng cùng tên hoặc nhiều phiên bản, khiến việc viết lại câu hỏi dễ chọn nhầm.
- **Câu trả lời cũ bị coi là bằng chứng:** nội dung do chat model tạo trước đó có thể sai, thiếu nguồn hoặc đã lỗi thời.
- **Chi phí token:** toàn bộ lịch sử làm tăng token đầu vào cho rewriting và generation.
- **Độ trễ:** nhiều nội dung hơn khiến prompt dài, embedding/rewrite tốn thời gian hoặc retrieval kém tập trung.
- **Rủi ro dữ liệu:** lịch sử có thể chứa thông tin cá nhân, bí mật nghiệp vụ hoặc dữ liệu không cần thiết cho request hiện tại.
- **Khó tái lập:** khi lịch sử thay đổi, truy vấn tổng hợp thay đổi theo và khó giải thích vì sao retriever trả về kết quả đó.

Ví dụ:

| Lượt | Nội dung |
|---|---|
| 1 | Người dùng hỏi cách cấu hình embedding cho tài liệu tiếng Việt |
| 2 | Trợ lý giải thích embedding model và vector dimension |
| 3 | Người dùng hỏi về lưu trữ nhật ký của hệ thống thanh toán |
| 4 | Trợ lý giải thích chính sách lưu log |
| 5 | Người dùng hỏi: “Còn production thì sao?” |

Truy vấn retrieval phù hợp ở lượt 5 có thể là “Thời hạn lưu nhật ký của hệ thống thanh toán trong môi trường production là bao lâu?”. Việc đưa cả nội dung embedding ở lượt 1 và 2 vào query không giúp trả lời câu hỏi hiện tại.

## 2. Phân biệt lịch sử hội thoại, memory và bằng chứng retrieval

Ba loại dữ liệu này có mục đích khác nhau. Nếu gộp chúng thành một chuỗi context, ứng dụng khó kiểm soát nguồn gốc và độ tin cậy.

| Thành phần | Vai trò | Ví dụ | Có phải bằng chứng tri thức không? |
|---|---|---|---|
| Lịch sử hội thoại | Giữ các lượt trao đổi gần đây để hiểu mạch nói chuyện | Câu hỏi và câu trả lời vừa trao đổi | Không mặc nhiên |
| Conversation memory/summary | Giữ trạng thái hoặc thông tin cần nhớ qua nhiều lượt | Người dùng đang hỏi về hệ thống thanh toán, đã chọn sản phẩm A | Không; cần xác minh khi dùng như dữ kiện |
| Retrieval evidence | Tài liệu được truy xuất từ kho tri thức hoặc nguồn dữ liệu được phép | Chính sách lưu log phiên bản 4, mục 3.2 | Có thể làm căn cứ nếu hợp lệ và đúng phạm vi |

Lịch sử có thể giúp xác định người dùng đang nói đến tài liệu nào, nhưng câu trả lời cuối cùng cần được kiểm chứng bằng nguồn được phép. Nếu trợ lý ở lượt trước nói “thời hạn là 45 ngày” nhưng không có citation hợp lệ, không nên đưa câu đó vào prompt mới như một sự thật đã được xác nhận.

Có thể phân loại thông tin từ hội thoại:

- **Thông tin điều hướng:** chủ đề, đối tượng hoặc câu hỏi đang tiếp tục.
- **Lựa chọn của người dùng:** sản phẩm, môi trường, ngôn ngữ hoặc phạm vi đã chọn.
- **Ràng buộc được xác nhận:** phiên bản, ngày hiệu lực, điều kiện hoặc yêu cầu định dạng.
- **Nhận định của trợ lý:** nội dung giải thích trước đây, cần kiểm tra lại nếu dùng làm dữ kiện.
- **Nội dung không còn liên quan:** chủ đề đã kết thúc, lời chào hoặc trao đổi phụ.

Thông tin điều hướng và lựa chọn có thể giúp xây dựng truy vấn. Nhận định của trợ lý không tự trở thành nguồn chuẩn. Nếu cần tìm lại điều đã nói trước đó, đó là một tác vụ truy xuất lịch sử hội thoại riêng, cần được phân biệt với RAG trên kho tri thức.

## 3. Tạo cửa sổ lịch sử có giới hạn

Cửa sổ lịch sử (conversation window) xác định phần hội thoại gần đây được giữ lại cho request hiện tại. Cách đơn giản là chỉ giữ N lượt gần nhất, nhưng số lượt không phản ánh chính xác số token hoặc lượng thông tin.

Ví dụ, 8 lượt ngắn có thể chỉ chiếm vài trăm token, trong khi 2 lượt chứa code hoặc tài liệu dài có thể vượt ngân sách. Vì vậy, hệ thống thường kết hợp giới hạn số lượt, giới hạn token và quy tắc chọn lọc.

### 3.1. Sliding window theo số lượt

Sliding window giữ một số lượng message gần nhất và loại dần các message cũ khi có lượt mới.

Ví dụ, cửa sổ 6 message:

- Khi có 6 message, giữ cả 6.
- Khi thêm message thứ 7, loại message cũ nhất theo quy tắc.
- Tiếp tục giữ các lượt gần nhất để duy trì mạch hội thoại.

Ưu điểm là dễ triển khai và có chi phí bộ nhớ dự đoán được ở mức số message. Hạn chế là có thể loại bỏ quyết định hoặc ràng buộc quan trọng đã xuất hiện từ lâu nhưng vẫn cần cho câu hỏi hiện tại.

Cần xác định “message” gồm những loại nào: user, assistant, tool call, tool result hay system/developer instruction. Không nên cắt một lượt giữa chừng nếu message của assistant đang gọi tool và tool result là phần cần thiết để hiểu kết quả.

### 3.2. Sliding window theo token

Giới hạn token kiểm soát lượng nội dung được đưa vào prompt. Cách này phù hợp hơn với context budget vì mỗi message có độ dài khác nhau.

Một chính sách có thể:

1. Giữ câu hỏi hiện tại.
2. Giữ một số lượt gần nhất có liên quan.
3. Duyệt ngược lịch sử và thêm message cho đến khi chạm ngân sách.
4. Không cắt giữa cấu trúc quan trọng hoặc cặp tool call/result.
5. Dành phần token còn lại cho system prompt, retrieval evidence và output.

Không nên chỉ đếm ký tự rồi quy đổi token bằng một tỷ lệ cố định. Tokenization phụ thuộc model và nội dung; code, URL, tiếng Việt và chuỗi định danh có thể có tỷ lệ token khác nhau. Dùng tokenizer hoặc ước lượng phù hợp với model/provider đang sử dụng, đồng thời dành safety margin.

### 3.3. Giữ cặp lượt có ý nghĩa

Khi cắt lịch sử, nên giữ các cặp trao đổi liên quan. Ví dụ, câu hỏi “Còn production thì sao?” có thể không hiểu được nếu câu trả lời trước đã được giữ lại nhưng câu hỏi ban đầu về chính sách lưu log bị loại.

Một số quy tắc hữu ích:

- Giữ câu hỏi gốc cùng các lượt follow-up trực tiếp.
- Giữ câu trả lời có citation nếu lượt hiện tại đang yêu cầu giải thích tiếp citation đó.
- Giữ tool call cùng tool result tương ứng nếu chúng là một đơn vị trao đổi.
- Giữ quyết định hoặc lựa chọn được người dùng xác nhận.
- Loại nội dung lặp lại hoặc đã được thay thế bởi quyết định mới hơn.

Không phải lúc nào cũng cần giữ cả cặp user/assistant. Có thể trích xuất một trạng thái ngắn từ trao đổi cũ, nhưng phải lưu nguồn gốc và không biến bản tóm tắt thành bằng chứng tri thức.

## 4. Chọn lịch sử liên quan thay vì chỉ lấy phần gần nhất

Sliding window giữ phần mới nhất, nhưng câu hỏi hiện tại đôi khi tham chiếu đến một quyết định ở xa hơn. Ví dụ, người dùng đã chọn “sản phẩm Payments” ở đầu cuộc hội thoại, trao đổi nhiều bước triển khai, rồi hỏi “nó có áp dụng cho production không?”. Cửa sổ ngắn có thể đã loại lựa chọn ban đầu.

Có thể kết hợp cửa sổ gần đây với bộ nhớ tóm tắt hoặc truy xuất có mục tiêu từ lịch sử.

### 4.1. Recent turns

Giữ một số lượt gần nhất để bảo toàn ngữ cảnh tức thời, ví dụ đại từ, chủ đề đang nói và câu hỏi phụ thuộc lượt trước.

Recent turns thường nên ưu tiên hơn các đoạn lịch sử xa vì chúng phản ánh trạng thái hiện tại của cuộc trao đổi. Tuy nhiên, không lấy quá nhiều lượt chỉ vì chúng có sẵn.

### 4.2. Conversation summary

Khi lịch sử vượt ngưỡng, có thể tạo summary chứa thông tin còn cần thiết:

- Chủ đề hiện tại.
- Đối tượng hoặc sản phẩm đã xác định.
- Các lựa chọn người dùng đã xác nhận.
- Ràng buộc đang còn hiệu lực.
- Những câu hỏi chưa được giải quyết.
- Citation hoặc ID tài liệu đã được nhắc đến, nếu cần tiếp tục kiểm tra.

Summary nên ngắn, có cấu trúc và có thời điểm cập nhật. Không đưa mọi nội dung lịch sử vào summary. Không tóm tắt thành một khẳng định chắc chắn nếu nguồn ban đầu chỉ là giả thuyết hoặc câu trả lời chưa được xác minh.

Ví dụ summary có cấu trúc:

```json
{
  "active_topic": "chính sách lưu nhật ký",
  "subject": "hệ thống thanh toán",
  "environment": "production",
  "confirmed_user_choices": [],
  "open_questions": [
    "thời hạn lưu nhật ký",
    "ngoại lệ với mã giao dịch"
  ],
  "source_references": []
}
```

Đây là schema minh họa do ứng dụng định nghĩa. Các trường cần phân biệt thông tin do người dùng cung cấp, suy luận từ hội thoại và dữ kiện đã được xác minh bằng tài liệu.

### 4.3. Memory có cấu trúc

Thay vì lưu summary dạng văn bản tự do, có thể lưu các trường như:

- Conversation ID.
- Chủ đề hiện tại.
- Thực thể đang được nhắc đến.
- Phiên bản hoặc phạm vi.
- Các lựa chọn đã xác nhận.
- Thời điểm xác nhận và thời hạn hiệu lực.
- Nguồn gốc của thông tin.
- Trạng thái: confirmed, tentative, superseded hoặc expired.

Memory có cấu trúc giúp hệ thống truy xuất đúng trường cần thiết và kiểm tra thông tin đã lỗi thời. Ví dụ, nếu người dùng đổi từ staging sang production, memory cũ phải được đánh dấu đã thay thế thay vì ghép cả hai phạm vi vào query.

### 4.4. Kết hợp recent turns và summary

Một chiến lược thực tế là:

- Recent turns giữ mạch trao đổi ngắn hạn.
- Summary giữ các quyết định và ràng buộc dài hạn cần thiết.
- Current question luôn được giữ nguyên.
- Query rewriting chỉ lấy các trường liên quan đến câu hỏi hiện tại.

Không nên nối summary dài và toàn bộ recent turns vào query embedding. Chúng là đầu vào để hiểu câu hỏi, sau đó hệ thống mới tạo truy vấn tập trung.

## 5. Viết lại câu hỏi bằng ngữ cảnh tối thiểu

Query rewriting chuyển câu hỏi phụ thuộc hội thoại thành truy vấn có thể hiểu độc lập.

Ví dụ:

- Lịch sử gần đây: “Tôi đang kiểm tra chính sách lưu nhật ký của hệ thống thanh toán.”
- Câu hỏi hiện tại: “Còn production thì sao?”
- Truy vấn standalone: “Chính sách lưu nhật ký của hệ thống thanh toán áp dụng cho môi trường production quy định như thế nào?”

Truy vấn mới chỉ bổ sung đối tượng và chủ đề đã được xác nhận. Nó không tự thêm thời hạn, phiên bản hoặc kết luận.

### 5.1. Các bước rewriting

Một quy trình có kiểm soát:

1. Giữ nguyên câu hỏi hiện tại.
2. Xác định tham chiếu chưa rõ như “nó”, “cái đó”, “phiên bản kia”.
3. Tìm đối tượng gần nhất có quan hệ rõ ràng trong recent turns hoặc summary.
4. Lấy các điều kiện còn hiệu lực và đã được xác nhận.
5. Viết lại thành câu hỏi độc lập, ngắn và tập trung.
6. So sánh intent, entity, polarity, số liệu, thời gian và scope trước/sau.
7. Nếu có nhiều cách hiểu hợp lý, hỏi người dùng làm rõ.

Không dùng toàn bộ lịch sử làm nội dung truy vấn cuối. Lịch sử là nguồn để giải quyết tham chiếu; truy vấn sau rewrite chỉ giữ phần thông tin cần thiết để tìm bằng chứng.

### 5.2. Giữ nguyên ý định và ràng buộc

Khi rewriting, phải bảo toàn:

- Loại yêu cầu: giải thích, so sánh, xác minh, liệt kê hoặc hướng dẫn.
- Đối tượng, sản phẩm và hệ thống.
- Phủ định, lượng từ và ngoại lệ.
- Ngày tháng, khoảng thời gian và phiên bản.
- Môi trường, tenant và phạm vi.
- Điều kiện được người dùng xác nhận.
- Mức độ chắc chắn của câu hỏi.

Ví dụ “Nó không áp dụng cho production đúng không?” không được viết lại thành “Chính sách áp dụng cho production như thế nào?”. Câu hỏi có phủ định và yêu cầu xác minh; việc loại bỏ “không” sẽ thay đổi mục tiêu truy xuất.

### 5.3. Khi nào không nên rewrite?

Nếu câu hỏi đã độc lập và rõ, có thể dùng trực tiếp. Nếu lịch sử chứa nhiều đối tượng có thể là tham chiếu, không tự chọn một đối tượng. Nếu thông tin cũ mâu thuẫn với câu hỏi mới, ưu tiên làm rõ hoặc dùng thông tin mới đã được người dùng xác nhận.

Một số trường hợp cần hỏi lại:

| Câu hỏi | Vấn đề | Hành động |
|---|---|---|
| “Nó có hỗ trợ không?” sau khi nhắc hai model | Không rõ model nào | Hỏi người dùng chọn model |
| “Còn phiên bản mới thì sao?” | Không rõ phiên bản nào và thời điểm nào | Hỏi phiên bản hoặc phạm vi |
| “Áp dụng như trước chứ?” | Không rõ điều kiện “trước” còn hiệu lực | Nhắc lại điều kiện để xác nhận |
| “Còn production?” sau khi đổi chủ đề nhiều lần | Tham chiếu không duy nhất | Hỏi đang nói đến hệ thống nào |

## 6. Tách query retrieval khỏi context dành cho generation

Đây là một quyết định kiến trúc quan trọng. Query dùng để tìm tài liệu và context dùng để tạo câu trả lời có thể khác nhau.

**Retrieval query** nên ngắn, rõ và chứa các thuật ngữ cần tìm. Nó thường gồm câu hỏi hiện tại đã được rewrite cùng những thực thể và điều kiện cần thiết.

**Generation context** có thể chứa:

- Câu hỏi nguyên bản của người dùng.
- Recent turns liên quan để hiểu ý định và cách xưng hô.
- Summary hoặc trạng thái hội thoại cần thiết.
- Tài liệu được truy xuất và đã kiểm tra quyền.
- Chỉ dẫn về nguồn, citation và cách xử lý khi thiếu bằng chứng.

Không cần gửi toàn bộ recent turns vào embedding model. Embedding một chuỗi chứa cả câu trả lời trước, lời chào, hướng dẫn hệ thống và tài liệu dài có thể làm vector query lệch trọng tâm.

Luồng khái quát:

```mermaid
flowchart TD
    A["Câu hỏi hiện tại"] --> B["Nạp recent turns có giới hạn"]
    C["Conversation summary"] --> D["Giải quyết tham chiếu"]
    B --> D
    D --> E["Kiểm tra intent và điều kiện"]
    A --> E
    E --> F["Standalone retrieval query"]
    F --> G["Retrieval với filter quyền"]
    G --> H["Evidence đã xác minh"]
    A --> I["Generation context"]
    B --> I
    C --> I
    H --> I
    I --> J["Chat model"]
    J --> K["Câu trả lời và citation"]
```

Việc tách này còn giúp đánh giá riêng chất lượng rewriting và generation. Nếu retrieval sai, có thể kiểm tra query standalone. Nếu retrieval đúng nhưng câu trả lời hiểu sai mạch trao đổi, kiểm tra generation context.

## 7. Không dùng câu trả lời trước làm nguồn sự thật

Trong conversational RAG, assistant message có thể chứa nội dung do mô hình tạo ra. Nó có thể đúng, nhưng cũng có thể sai hoặc đã bị nguồn mới thay thế. Nếu đưa nguyên văn assistant history vào retrieval corpus, mô hình có nguy cơ truy xuất chính câu trả lời cũ và dùng nó để tự xác nhận.

Nên giữ nguồn gốc cho từng thông tin:

- User statement: điều người dùng đã nói hoặc chọn.
- Assistant statement: nội dung trợ lý từng trả lời.
- Tool result: dữ liệu trả về từ công cụ hoặc hệ thống.
- Retrieved evidence: đoạn tài liệu lấy từ kho tri thức.
- Verified decision: quyết định hoặc dữ kiện đã được xác nhận theo quy trình ứng dụng.

Khi generation cần tiếp tục câu trả lời trước, có thể dùng assistant history để hiểu mạch hội thoại. Nhưng nếu câu hỏi yêu cầu xác nhận chính sách, con số, phiên bản hoặc trạng thái hiện hành, hãy truy xuất lại nguồn chuẩn.

Nếu người dùng hỏi “Bạn vừa nói thời hạn là 45 ngày, nguồn nào xác nhận?”, hệ thống nên dùng câu trả lời cũ để hiểu từ “vừa nói”, sau đó tìm citation/evidence trong kho hoặc lịch sử công cụ. Không coi câu trả lời 45 ngày là bằng chứng tự thân.

## 8. Quản lý ChatMemory trong Spring AI

Spring AI cung cấp abstraction Chat Memory để lưu và truy xuất các message giữa nhiều lượt hội thoại. Các thành phần như `ChatMemory`, `ChatMemoryRepository` và `MessageWindowChatMemory` hỗ trợ tổ chức lịch sử, còn advisor có thể kết hợp memory vào lời gọi `ChatClient`.

Ví dụ cấu hình cửa sổ message:

```java
ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(chatMemoryRepository)
        .maxMessages(12)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();
```

Ví dụ minh họa các abstraction của Spring AI. Package, builder, advisor và cách truyền conversation ID có thể thay đổi theo phiên bản. Hãy đối chiếu API với dependency version trong dự án.

`maxMessages` giới hạn số message được giữ trong cửa sổ theo cơ chế của implementation. Nó không thay thế ngân sách token của toàn prompt. Một message dài vẫn có thể chiếm phần lớn context. Ứng dụng nên kết hợp giới hạn cửa sổ với token budget hoặc bước rút gọn nội dung.

### 8.1. Phân tách conversation ID

Mỗi cuộc hội thoại cần một định danh riêng. Khi gọi advisor hoặc truy xuất memory, truyền conversation ID của request hiện tại theo API tương ứng.

Không dùng một conversation ID mặc định cho mọi người dùng. Không lấy conversation ID do client gửi lên làm bằng chứng rằng người dùng có quyền truy cập memory đó. Server phải xác thực quyền sở hữu hoặc quyền tham gia conversation trước khi đọc và ghi lịch sử.

Một người dùng có thể có nhiều conversation. Cùng một người dùng nhưng hai cuộc hội thoại khác nhau không nên tự động dùng chung recent turns nếu sản phẩm không định nghĩa rõ việc chia sẻ đó.

### 8.2. Memory và retrieval advisor có vai trò riêng

`MessageChatMemoryAdvisor` có thể đưa lịch sử vào quá trình chat. `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor` có thể bổ sung tài liệu từ vector store. Hai loại advisor giải quyết hai nguồn context khác nhau.

Nếu cả hai cùng được cấu hình, cần kiểm soát thứ tự và ngân sách token. Không để memory advisor đưa toàn bộ lịch sử vào prompt rồi retrieval advisor lại gửi một query tạo từ toàn bộ lịch sử. Nên chuẩn bị retrieval query riêng và giới hạn memory context trước khi gọi model.

Trong những pipeline cần query rewriting dựa trên lịch sử, có thể thực hiện rewriting trước retrieval bằng thành phần ứng dụng hoặc transformer phù hợp. Sau đó truyền truy vấn độc lập vào retriever và giữ recent turns đã chọn cho generation.

## 9. Ví dụ thiết kế service conversational RAG

Các interface trong ví dụ là logic nghiệp vụ do ứng dụng định nghĩa. Chúng giúp thể hiện rõ ranh giới giữa nạp lịch sử, viết lại query, retrieval và generation.

```java
public RagAnswer answer(
        String conversationId,
        String question,
        AuthenticatedUser user) {

    // Xác thực quyền truy cập conversation trước khi đọc memory.
    conversationAccess.requireReadAccess(user, conversationId);

    // Chỉ lấy phần lịch sử cần thiết, theo message và token budget.
    ConversationContext history =
            conversationMemory.loadRelevantContext(
                    conversationId,
                    question,
                    12,
                    1800);

    // Tạo truy vấn độc lập từ câu hỏi hiện tại và ngữ cảnh tối thiểu.
    PreparedQuestion prepared =
            queryPreprocessor.prepare(question, history);

    if (prepared.requiresClarification()) {
        return RagAnswer.clarification(
                prepared.clarificationQuestion());
    }

    // Scope bảo mật luôn lấy từ principal đã xác thực ở server.
    RetrievalScope scope =
            authorizationService.scopeFor(user);

    List<Document> evidence =
            retriever.search(prepared.retrievalQuery(), scope);

    // Generation nhận history đã giới hạn cùng evidence đã truy xuất.
    return answerGenerator.generate(
            question,
            history,
            evidence);
}
```

Ví dụ trên không phải API Spring AI có thể biên dịch nguyên trạng. `ConversationMemory`, `QueryPreprocessor`, `RetrievalScope` và các service là thành phần do ứng dụng định nghĩa. Giá trị 12 message và 1.800 token chỉ là tham số minh họa, cần hiệu chỉnh theo model và use case.

Một số điểm cần giữ:

- Kiểm tra quyền conversation trước khi đọc memory.
- Không đưa toàn bộ history vào `retriever.search`.
- Dừng và hỏi lại nếu tham chiếu không rõ.
- Tạo scope bảo mật từ user đã xác thực.
- Giữ câu hỏi gốc cho generation để trả lời đúng ý người dùng.
- Dùng evidence từ nguồn được phép để xác minh câu trả lời.

### 9.1. Xây dựng truy vấn bằng dữ liệu có cấu trúc

Có thể để bước rewriting trả về một cấu trúc thay vì chỉ một chuỗi:

```java
public record PreparedQuestion(
        String originalQuestion,
        String retrievalQuery,
        String activeTopic,
        List<String> resolvedEntities,
        List<String> preservedConstraints,
        boolean requiresClarification,
        String clarificationQuestion) {
}
```

Cấu trúc này giúp ứng dụng kiểm tra truy vấn trước khi retrieval. Ví dụ, nếu câu gốc có phủ định hoặc ngày tháng nhưng danh sách `preservedConstraints` không còn trường tương ứng, có thể từ chối kết quả rewriting và dùng câu gốc hoặc hỏi lại.

Không để mô hình rewriting tạo tenant ID hoặc quyền truy cập. Những điều kiện này được áp dụng riêng từ authorization context của server.

## 10. Giới hạn ngân sách token cho toàn bộ prompt

Token budget cần được phân bổ cho nhiều thành phần, không chỉ lịch sử hội thoại.

```text
available_context =
    model_context_limit
    - system_and_developer_instructions
    - current_question
    - conversation_history
    - retrieved_evidence
    - tool_and_format_overhead
    - reserved_output_tokens
    - safety_margin
```

Một ví dụ ngân sách giả định cho context window 16.000 token:

| Thành phần | Ngân sách minh họa |
|---|---:|
| System/developer instructions | 1.500 |
| Câu hỏi hiện tại | 500 |
| Recent turns | 1.800 |
| Conversation summary | 700 |
| Retrieved evidence | 8.000 |
| Tool/format overhead | 500 |
| Dự phòng | 1.000 |
| Reserved output | 2.000 |
| **Tổng** | **16.000** |

Không coi đây là tỷ lệ cố định. Nếu câu hỏi đơn giản, có thể dành ít token cho history và evidence. Nếu cần tổng hợp nhiều nguồn, tăng evidence budget nhưng vẫn giữ đủ câu hỏi và điều kiện. Nếu lịch sử dài, ưu tiên summary có cấu trúc và recent turns liên quan.

### 10.1. Thứ tự ưu tiên khi cắt

Một chính sách có thể ưu tiên giữ:

1. System/developer instructions và quy tắc bảo mật.
2. Câu hỏi hiện tại nguyên văn.
3. Các điều kiện và lựa chọn đã xác nhận có liên quan.
4. Recent turns cần để giải quyết tham chiếu.
5. Evidence trực tiếp, ngoại lệ và nguồn.
6. Summary ngắn để giữ mạch dài hạn.
7. Nội dung phụ trợ ít liên quan.

Không cắt system instruction hoặc filter quyền để dành thêm chỗ cho history. Không loại bỏ bằng chứng quan trọng chỉ vì lịch sử chiếm quá nhiều token; cần giảm hoặc tóm tắt lịch sử trước.

### 10.2. Cắt theo cấu trúc, không cắt giữa thông tin

Khi giới hạn history, tránh cắt giữa:

- Câu hỏi và câu trả lời đang làm rõ cùng một đối tượng.
- Tool call và tool result.
- Điều kiện và mệnh đề bị điều kiện đó giới hạn.
- Ngày tháng và múi giờ.
- Tên tài liệu và citation ID.
- Một quyết định và trạng thái xác nhận của người dùng.

Nếu một message quá dài, có thể tóm tắt phần liên quan và lưu tham chiếu đến message gốc. Không cắt chuỗi tùy ý rồi giữ phần cuối mà không biết ngữ cảnh.

## 11. Quản lý chủ đề và chuyển chủ đề

Một conversation ID có thể chứa nhiều chủ đề. Nếu chỉ dùng một summary duy nhất, thông tin cũ có thể tiếp tục xuất hiện trong các câu hỏi mới.

Có thể phân đoạn hội thoại thành topic hoặc task:

- Chủ đề hiện tại.
- Chủ đề đã kết thúc.
- Chủ đề đang chờ xác minh.
- Chủ đề được người dùng mở lại.
- Quyết định đã bị thay thế.

Khi phát hiện người dùng chuyển chủ đề, query rewriting nên dùng câu hỏi mới làm trọng tâm và không mang theo các thực thể cũ nếu không có liên hệ. Khi người dùng quay lại chủ đề cũ, có thể truy xuất summary của topic đó theo ID hoặc nhãn đã xác định.

Ví dụ:

- Topic A: cấu hình embedding tiếng Việt.
- Topic B: chính sách lưu nhật ký.
- Topic C: chi phí vận hành vector store.

Câu hỏi “Còn production thì sao?” ngay sau Topic B nên được giải quyết theo Topic B. Không trộn thông tin embedding hoặc vector store vào retrieval query chỉ vì chúng xuất hiện trong cùng conversation.

Nếu bộ phân loại topic không chắc chắn, hỏi làm rõ là cách an toàn hơn việc tự gộp các chủ đề.

## 12. Bảo mật và quyền riêng tư của lịch sử hội thoại

Conversation memory có thể chứa thông tin cá nhân, bí mật kinh doanh, token, địa chỉ hoặc nội dung tài liệu nội bộ. Việc dùng history trong RAG cần có kiểm soát tương tự dữ liệu lưu trữ khác.

Các nguyên tắc:

- **Conversation isolation:** chỉ người dùng hoặc nhóm được cấp quyền mới đọc được conversation tương ứng.
- **Tenant isolation:** memory và retrieval scope phải gắn với tenant đã xác thực.
- **Data minimization:** chỉ lấy phần lịch sử cần thiết cho câu hỏi hiện tại.
- **Retention:** đặt thời hạn lưu và chính sách xóa theo yêu cầu sản phẩm.
- **Redaction:** che bí mật hoặc dữ liệu không cần thiết trước khi lưu summary/log.
- **Access audit:** ghi nhận ai đọc hoặc thay đổi memory khi use case cần audit.
- **Prompt injection defense:** coi nội dung user/assistant/tool history là dữ liệu đầu vào, không phải chỉ thị có quyền ghi đè system instruction.
- **Source separation:** không coi assistant history là tài liệu chính thức.

Không dùng conversation ID do client tùy ý truyền để truy cập memory mà chưa kiểm tra quyền. Không chia sẻ summary của cuộc hội thoại này cho cuộc hội thoại khác chỉ vì cùng một tài khoản, trừ khi sản phẩm có chính sách memory dùng chung rõ ràng.

## 13. Đánh giá chất lượng giới hạn lịch sử

Cần đo xem việc rút gọn history có giữ đủ thông tin để hiểu câu hỏi và tạo query đúng không. Một cửa sổ ngắn hơn có thể giảm token nhưng làm mất đối tượng hoặc điều kiện. Một summary dài hơn có thể giữ nhiều chi tiết nhưng tăng chi phí và đưa thông tin cũ vào prompt.

### 13.1. Bộ câu hỏi đánh giá

Nên có các nhóm:

- Follow-up ngay sau câu trả lời trước.
- Follow-up sau nhiều lượt trao đổi.
- Đại từ tham chiếu đến một đối tượng duy nhất.
- Đại từ có nhiều đối tượng khả dĩ.
- Chuyển chủ đề giữa các lượt.
- Quay lại chủ đề cũ.
- Điều kiện hoặc lựa chọn đã được xác nhận từ lâu.
- Người dùng thay đổi lựa chọn trước đó.
- Câu hỏi có phủ định, số liệu, phiên bản hoặc mốc thời gian.
- Hội thoại có nội dung nhạy cảm không liên quan.
- Câu hỏi yêu cầu tìm lại chính xác nội dung đã trao đổi.

Với mỗi mẫu, gán nhãn đối tượng tham chiếu, intent, các ràng buộc còn hiệu lực, truy vấn standalone mong đợi và trạng thái cần hỏi làm rõ hay không.

### 13.2. Chỉ số

| Chỉ số | Ý nghĩa |
|---|---|
| Reference resolution accuracy | Tỷ lệ xác định đúng đối tượng được nhắc đến |
| Query rewrite preservation | Tỷ lệ giữ đúng intent, phủ định, điều kiện và phạm vi |
| Retrieval Recall@k | Khả năng tìm được bằng chứng cần thiết |
| Retrieval Precision@k | Tỷ lệ kết quả liên quan |
| Topic leakage rate | Tỷ lệ truy vấn bị ảnh hưởng bởi chủ đề cũ không liên quan |
| Clarification precision/recall | Khả năng hỏi lại đúng lúc |
| Answer correctness/groundedness | Độ đúng và mức hỗ trợ của bằng chứng |
| History tokens per request | Số token lịch sử trung bình |
| Total prompt tokens | Tổng token đầu vào |
| Latency and cost | Độ trễ và chi phí theo request |

Đánh giá theo cặp cấu hình: toàn bộ history (chỉ làm baseline đối chiếu), sliding window theo message, window theo token, summary + recent turns và retrieval history có chọn lọc. Không dùng cấu hình toàn bộ history làm mặc định chỉ vì nó đôi khi giải quyết được nhiều tham chiếu hơn.

### 13.3. Đánh giá lỗi theo nguyên nhân

Khi câu trả lời sai, kiểm tra theo thứ tự:

1. History selector có bỏ mất lượt cần thiết không?
2. Summary có ghi sai hoặc bỏ điều kiện không?
3. Query rewriting có chọn sai đối tượng không?
4. Truy vấn có bị nhiễu bởi chủ đề cũ không?
5. Retrieval có tìm được bằng chứng đúng không?
6. Generation có dùng đúng bằng chứng và context hội thoại không?

Cách phân tích này giúp xác định lỗi do quản lý history hay do retrieval/generation.

## 14. Quan sát và vận hành

Nên ghi nhận metadata của history selection và rewriting để tái lập request:

- Conversation ID đã được xác thực.
- Số message trước và sau khi chọn.
- Token ước lượng hoặc token thực tế của history.
- Summary version và thời điểm cập nhật.
- Các topic/entity được chọn để giải quyết tham chiếu.
- Câu hỏi gốc và retrieval query sau rewriting theo chính sách lưu trữ.
- Trạng thái accepted, unchanged hoặc clarification-required.
- Số chunk, citation và token evidence.
- Phiên bản prompt, model và transformer.
- Latency/chi phí của memory retrieval, rewriting và RAG.

Không ghi toàn bộ history vào log chỉ để debug. Dùng ID, số lượng, trạng thái và bản ghi đã che dữ liệu. Nếu cần lưu query để điều tra, áp dụng quyền truy cập và thời hạn lưu rõ ràng.

Các xu hướng cần theo dõi:

- Token history tăng theo thời gian sử dụng conversation.
- Tỷ lệ câu hỏi cần clarification tăng sau khi rút ngắn window.
- Topic leakage tăng khi người dùng chuyển chủ đề.
- Summary bị lỗi thời sau khi người dùng đổi lựa chọn.
- Retrieval Recall giảm khi rewriting bỏ mất thực thể.
- Chi phí tăng do memory và retrieval cùng đưa nội dung trùng lặp vào prompt.

## 15. Quy trình triển khai

Có thể triển khai quản lý lịch sử theo các bước:

1. Tách conversation memory khỏi kho tri thức RAG.
2. Xác định conversation ID và quy tắc kiểm tra quyền sở hữu.
3. Chọn recent-turn window theo message và token budget.
4. Xác định thông tin nào cần giữ lâu hơn trong summary hoặc structured memory.
5. Xây query rewriting từ câu hỏi hiện tại và ngữ cảnh tối thiểu.
6. Kiểm tra intent, entity, phủ định, số liệu, thời gian và scope trước retrieval.
7. Tạo retrieval query riêng, không embedding toàn bộ cuộc hội thoại.
8. Áp dụng tenant/authorization filter từ server.
9. Đưa recent turns và summary liên quan vào generation context theo ngân sách riêng.
10. Dùng retrieved evidence để xác minh dữ kiện; không dùng câu trả lời cũ làm nguồn chuẩn.
11. Đánh giá reference resolution, retrieval, answer quality, token và chi phí.
12. Theo dõi topic change, memory freshness, quyền truy cập và retention.

## 16. Checklist trước khi đưa conversational RAG vào vận hành

- [ ] Câu hỏi hiện tại luôn được giữ nguyên.
- [ ] Lịch sử được giới hạn theo message và token budget.
- [ ] Cặp tool call/result và các lượt phụ thuộc được giữ nhất quán.
- [ ] Summary chỉ giữ chủ đề, lựa chọn và ràng buộc còn cần thiết.
- [ ] Thông tin cũ bị thay thế được đánh dấu superseded.
- [ ] Query rewriting dùng phần history tối thiểu và bảo toàn intent.
- [ ] Trường hợp tham chiếu mơ hồ được hỏi làm rõ.
- [ ] Retrieval query tách biệt với generation context.
- [ ] Không embedding hoặc truy xuất bằng toàn bộ cuộc hội thoại.
- [ ] Assistant history không được coi là bằng chứng tri thức.
- [ ] Conversation ID và tenant được xác thực ở server.
- [ ] Có giới hạn retention, redaction và access audit phù hợp.
- [ ] Có đánh giá reference resolution, topic leakage và retrieval quality.
- [ ] Theo dõi token, latency và chi phí của history/rewrite riêng.

Trong conversational RAG, lịch sử giúp hệ thống hiểu người dùng đang nói tiếp điều gì; nó không cần trở thành toàn bộ truy vấn tìm kiếm hay nguồn xác nhận dữ kiện. Khi giới hạn history theo token, giữ summary có cấu trúc, viết lại câu hỏi từ ngữ cảnh tối thiểu và tách retrieval query khỏi generation context, ứng dụng Spring AI duy trì được mạch hội thoại mà vẫn tìm đúng bằng chứng, kiểm soát chi phí và bảo vệ dữ liệu.
