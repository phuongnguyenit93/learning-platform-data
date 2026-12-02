# Nền tảng LLM

## Kiến thức trong mô hình, thời điểm cập nhật và thông tin bên ngoài

Mô hình ngôn ngữ lớn (LLM) tạo câu trả lời dựa trên những mẫu và mối liên hệ đã học trong quá trình huấn luyện, cùng với nội dung được cung cấp ở thời điểm suy luận. Vì vậy, cần phân biệt **kiến thức đã học trong mô hình**, **thời điểm dữ liệu huấn luyện kết thúc** và **thông tin bên ngoài được ứng dụng bổ sung**. Ba khái niệm này quyết định liệu một câu hỏi có thể được trả lời từ kiến thức nền của mô hình hay cần truy xuất dữ liệu mới.

Trong ứng dụng Spring Boot dùng Spring AI, `ChatModel` hoặc `ChatClient` gửi prompt đến model đã cấu hình. Bản thân lời gọi chat không tự làm cho model biết các sự kiện mới xảy ra, dữ liệu riêng của doanh nghiệp hoặc trạng thái hiện tại của một hệ thống. Muốn trả lời những câu hỏi đó, ứng dụng phải cung cấp nguồn dữ liệu phù hợp, chẳng hạn tài liệu được truy xuất, API nghiệp vụ hoặc công cụ được phép thực thi.

```mermaid
flowchart TD
    Q[Người dùng đặt câu hỏi] --> D{Thông tin cần thiết thuộc loại nào?}
    D -->|Kiến thức nền, ít thay đổi| K[Kiến thức đã học trong model]
    D -->|Tài liệu nội bộ hoặc tri thức đã lưu| R[Truy xuất nguồn dữ liệu]
    D -->|Trạng thái hoặc sự kiện hiện tại| T[Gọi API hoặc công cụ phù hợp]
    K --> P[Tạo prompt với ngữ cảnh thích hợp]
    R --> V[Kiểm tra quyền, nguồn và thời điểm]
    T --> V
    V --> P
    P --> M[ChatModel / ChatClient]
    M --> O[Kiểm tra và trình bày kết quả]
    O --> A[Câu trả lời cho người dùng]
```

Sơ đồ mô tả cách chọn nguồn tri thức trước khi gọi mô hình. Không phải mọi câu hỏi đều cần truy xuất hoặc gọi công cụ; nhưng khi câu trả lời phụ thuộc dữ liệu mới, ứng dụng cần xác định và cung cấp nguồn có thẩm quyền.

### 1. Kiến thức đã học nằm trong mô hình như thế nào?

Trong quá trình pretraining, LLM được huấn luyện trên tập dữ liệu lớn để dự đoán phần tiếp theo của chuỗi. Qua quá trình tối ưu, thông tin thống kê và các mối liên hệ trong dữ liệu được mã hóa gián tiếp vào các tham số của mạng nơ-ron. Đây thường được gọi là *parametric knowledge* (kiến thức tham số).

Kiến thức tham số không hoạt động giống một cơ sở dữ liệu có thể truy vấn chính xác từng bản ghi. Mô hình tạo văn bản bằng cách dự đoán token tiếp theo dựa trên phân bố đã học và ngữ cảnh hiện tại. Vì thế:

- Mô hình có thể giải thích khái niệm, tổng hợp kiến thức phổ biến và nhận ra nhiều mẫu ngôn ngữ hoặc lập luận.
- Mô hình có thể nhớ không chính xác tên riêng, con số, ngày tháng hoặc chi tiết ít xuất hiện trong dữ liệu.
- Mô hình có thể tạo ra một câu trả lời nghe hợp lý nhưng không được nguồn đáng tin cậy hỗ trợ.
- Việc một thông tin xuất hiện trong dữ liệu huấn luyện không đảm bảo mô hình sẽ tái hiện đúng thông tin đó trong mọi prompt.

Fine-tuning có thể điều chỉnh hành vi hoặc bổ sung một số năng lực và thông tin cho model. Tuy nhiên, fine-tuning không biến model thành kho dữ liệu trực tiếp cập nhật theo từng thay đổi của hệ thống nghiệp vụ. Khi dữ liệu cần chính xác, có thể kiểm tra nguồn gốc hoặc thay đổi thường xuyên, nên giữ dữ liệu trong hệ thống có thể truy vấn và cung cấp nó vào lúc chạy.

### 2. Thời điểm cập nhật và giới hạn kiến thức

*Knowledge cutoff* thường chỉ mốc thời gian mà dữ liệu huấn luyện của một model được cho là không bao gồm thông tin sau đó. Cách công bố mốc này tùy nhà cung cấp và model; có trường hợp mốc chỉ mang tính ước lượng hoặc không được công bố rõ.

Không nên nhầm lẫn các mốc sau:

| Khái niệm | Ý nghĩa | Điều không thể suy ra |
| --- | --- | --- |
| Thời điểm kết thúc dữ liệu huấn luyện | Mốc dữ liệu huấn luyện được dùng để xây dựng model | Model biết chính xác mọi sự kiện trước mốc đó |
| Ngày phát hành model | Ngày nhà cung cấp công bố hoặc đưa model ra sử dụng | Model đã được huấn luyện đến ngày phát hành |
| Ngày gọi API | Thời điểm ứng dụng gửi yêu cầu | Model tự biết mọi thay đổi đang diễn ra ở thời điểm này |
| Thời điểm cập nhật dữ liệu bên ngoài | Lần gần nhất nguồn dữ liệu được cập nhật | Mọi bản sao hoặc cache của ứng dụng cũng đã mới tương ứng |

Ví dụ, một model được phát hành trong tháng 10 không nhất thiết có dữ liệu huấn luyện đến tháng 10. Ngược lại, ngay cả khi model có kiến thức về một sự kiện đã xảy ra trước cutoff, model vẫn có thể trả lời sai hoặc thiếu chi tiết. Cutoff là giới hạn về thời gian của dữ liệu huấn luyện, không phải cam kết về độ chính xác của từng sự kiện.

Thông tin cutoff nên được lấy từ tài liệu chính thức của đúng nhà cung cấp và đúng phiên bản model khi có công bố. Không suy đoán cutoff dựa trên tên model, ngày phát hành, câu trả lời của chính model hoặc ngày hiện tại. Nếu không có thông tin đáng tin cậy, hãy ghi nhận là chưa xác định.

### 3. Phân loại câu hỏi theo độ mới của dữ liệu

Trước khi chọn cách gọi model, hãy xác định câu trả lời phụ thuộc loại thông tin nào:

| Loại thông tin | Ví dụ | Nguồn phù hợp |
| --- | --- | --- |
| Kiến thức nền, ít thay đổi | Giải thích dependency injection, nguyên lý HTTP, cách hoạt động của transformer | Kiến thức trong model; tài liệu kỹ thuật nếu cần độ chính xác cao |
| Kiến thức có thể thay đổi theo phiên bản | Cấu hình phiên bản Spring AI, chữ ký API, chính sách của một thư viện | Tài liệu chính thức đúng phiên bản, changelog hoặc kho mã nguồn |
| Dữ liệu nội bộ | Quy trình công ty, trạng thái đơn hàng, hợp đồng hoặc tài liệu dự án | Hệ thống dữ liệu nội bộ đã phân quyền |
| Thông tin thời sự hoặc hiện tại | Giá hiện tại, tỷ giá, thời tiết, lịch sự kiện, tình trạng dịch vụ | API hoặc nguồn cập nhật có timestamp |
| Trạng thái cần thao tác | Tạo đơn, đặt lịch, kiểm tra tồn kho, cập nhật hồ sơ | Công cụ hoặc API nghiệp vụ có xác thực và kiểm soát quyền |

Một câu hỏi có thể kết hợp nhiều loại. Chẳng hạn, “Giải thích cách hoạt động của lãi suất và cho biết lãi suất hiện tại của ngân hàng X” gồm phần kiến thức nền và phần dữ liệu hiện tại. Có thể dùng model để giải thích khái niệm, đồng thời lấy con số từ nguồn cập nhật rồi đưa kết quả có nguồn vào prompt.

### 4. Bổ sung thông tin bên ngoài bằng RAG

Retrieval-Augmented Generation (RAG) là cách truy xuất tài liệu liên quan rồi bổ sung nội dung đó vào ngữ cảnh trước khi yêu cầu LLM trả lời. Thay vì kỳ vọng model đã ghi nhớ mọi tài liệu, ứng dụng tìm những đoạn phù hợp từ kho dữ liệu và cung cấp chúng cùng câu hỏi.

Một quy trình RAG điển hình gồm:

1. **Nạp dữ liệu:** thu thập tài liệu, chuẩn hóa định dạng, chia thành các đoạn (chunk) và giữ metadata như mã tài liệu, phiên bản, quyền truy cập, thời điểm cập nhật.
2. **Tạo biểu diễn:** chuyển các đoạn thành embedding và lưu trong vector store; có thể kết hợp tìm kiếm từ khóa hoặc bộ lọc metadata.
3. **Truy xuất:** chuyển câu hỏi thành truy vấn, tìm các đoạn liên quan và áp dụng bộ lọc quyền truy cập.
4. **Tạo prompt:** đặt các đoạn được chọn vào phần ngữ cảnh, phân biệt rõ dữ liệu tham khảo với chỉ dẫn của hệ thống.
5. **Sinh câu trả lời:** gọi model qua Spring AI và yêu cầu câu trả lời bám sát nội dung được cung cấp.
6. **Kiểm tra và dẫn nguồn:** giữ liên kết từ đoạn trích về tài liệu gốc để ứng dụng có thể hiển thị nguồn và thời điểm cập nhật.

Spring AI cung cấp các abstraction cho embedding, `VectorStore` và các thành phần hỗ trợ retrieval-augmented generation. Cách cấu hình cụ thể phụ thuộc phiên bản Spring AI và vector store đang sử dụng. Về mặt kiến trúc, application service nên điều phối việc truy xuất và tạo prompt; không nên để model tự quyết định quyền truy cập tài liệu.

Ví dụ prompt có ngữ cảnh truy xuất:

```java
String context = retrievedDocuments.stream()
    .map(doc -> "Nguồn: " + doc.source()
        + " | Cập nhật: " + doc.updatedAt()
        + "\nNội dung: " + doc.text())
    .collect(Collectors.joining("\n\n"));

String answer = chatClient.prompt()
    .system("Trả lời dựa trên ngữ cảnh được cung cấp. "
        + "Nếu ngữ cảnh không đủ, hãy nói rõ điều chưa biết. "
        + "Không tự tạo nguồn hoặc dữ kiện.")
    .user("Ngữ cảnh tham khảo:\n" + context
        + "\n\nCâu hỏi: " + question)
    .call()
    .content();
```

Đoạn mã minh họa điểm nối giữa kết quả truy xuất và `ChatClient`; `retrievedDocuments` là dữ liệu do tầng retrieval cung cấp, không phải API cố định của Spring AI. Trong ứng dụng thực tế, cần escape hoặc phân tách nội dung tài liệu, giới hạn kích thước ngữ cảnh và giữ metadata nguồn ở cấu trúc riêng để có thể kiểm tra trước khi hiển thị.

RAG giúp đưa thông tin mới hoặc riêng tư vào ngữ cảnh mà không phải huấn luyện lại model. Tuy nhiên, chất lượng câu trả lời còn phụ thuộc độ đầy đủ của kho dữ liệu, cách chia đoạn, chất lượng truy xuất, quyền truy cập và khả năng model sử dụng đúng ngữ cảnh. Nếu không tìm thấy tài liệu phù hợp, ứng dụng nên thể hiện rõ giới hạn thay vì yêu cầu model tự điền phần còn thiếu.

### 5. Bổ sung dữ liệu trực tiếp bằng API hoặc tool calling

RAG phù hợp khi cần tìm và tổng hợp nội dung từ một tập tài liệu. Khi câu hỏi cần trạng thái mới nhất hoặc cần thực hiện một thao tác, ứng dụng có thể gọi API nghiệp vụ hay cung cấp công cụ cho model sử dụng.

Ví dụ, câu hỏi “Đơn hàng 123 hiện đang ở trạng thái nào?” cần truy vấn hệ thống quản lý đơn hàng. Model không thể suy ra trạng thái thực tế từ kiến thức tham số. Ứng dụng có thể:

- Tự gọi service đơn hàng sau khi xác thực người dùng, sau đó đưa kết quả vào prompt để model diễn giải.
- Đăng ký một tool chỉ cho phép tra cứu đơn hàng mà người dùng hiện tại có quyền xem; model đề xuất gọi tool và ứng dụng thực thi theo cơ chế đã cấu hình.

Trong Spring AI, tool calling cho phép mô hình yêu cầu ứng dụng gọi một chức năng đã đăng ký. Ứng dụng thực thi chức năng đó và gửi kết quả lại vào hội thoại để model tạo phản hồi. Tool call không có nghĩa model tự truy cập hệ thống hoặc tự có quyền thực hiện mọi thao tác.

Ví dụ minh họa một hàm tra cứu ở tầng ứng dụng:

```java
public OrderStatusResult getOrderStatus(String orderId, User user) {
    Order order = orderService.findVisibleOrder(orderId, user);
    return new OrderStatusResult(
        order.getId(),
        order.getStatus(),
        order.getUpdatedAt()
    );
}
```

Hàm này thể hiện nơi ứng dụng kiểm tra quyền và lấy trạng thái có timestamp. Nếu được đăng ký thành tool cho model, vẫn cần xác thực tham số, giới hạn quyền, kiểm soát số lần gọi và kiểm tra kết quả. Với thao tác ghi dữ liệu hoặc có tác động bên ngoài, nên có quy trình xác nhận phù hợp trước khi thực thi.

### 6. Thời điểm cập nhật, nguồn gốc và độ tin cậy

Một câu trả lời dựa trên dữ liệu bên ngoài chỉ hữu ích khi biết dữ liệu đến từ đâu và được cập nhật khi nào. Ứng dụng nên giữ các metadata cần thiết cùng nội dung được truy xuất:

- **Nguồn:** tên hệ thống, URL, mã tài liệu hoặc định danh bản ghi.
- **Thời điểm dữ liệu:** thời điểm sự kiện xảy ra hoặc dữ liệu có hiệu lực.
- **Thời điểm cập nhật:** lần gần nhất nguồn hoặc bản ghi được cập nhật.
- **Thời điểm truy xuất:** lúc ứng dụng lấy dữ liệu.
- **Phiên bản:** phiên bản tài liệu hoặc schema khi có ý nghĩa.
- **Phạm vi:** điều kiện lọc, khu vực, đơn vị tiền tệ hoặc đối tượng mà dữ liệu áp dụng.

Phân biệt *event time* (thời điểm sự kiện xảy ra) và *retrieval time* (thời điểm truy xuất). Ví dụ, API trả một báo cáo lúc 10:05 nhưng báo cáo phản ánh dữ liệu đến 09:00. Ghi nhận 10:05 là “thời điểm dữ liệu” sẽ khiến người dùng hiểu nhầm rằng số liệu đã được cập nhật đến 10:05.

Độ tin cậy không chỉ phụ thuộc ngày cập nhật. Cần xem xét nguồn có thẩm quyền cho loại thông tin đó hay không, phạm vi có khớp câu hỏi hay không, dữ liệu có đầy đủ không và các nguồn có mâu thuẫn không. Một trang vừa được cập nhật vẫn có thể không phải nguồn chính thức.

Khi có nhiều nguồn:

1. Ưu tiên nguồn chính thức hoặc hệ thống sở hữu dữ liệu gốc.
2. So sánh phạm vi, đơn vị, thời điểm hiệu lực và phiên bản trước khi đối chiếu giá trị.
3. Không âm thầm chọn một con số khi các nguồn mâu thuẫn đáng kể.
4. Trình bày sự khác biệt và thời điểm của từng nguồn, hoặc yêu cầu xác minh nếu chưa thể kết luận.

Với dữ liệu được cache, cần có chính sách TTL và quy tắc vô hiệu hóa phù hợp. TTL ngắn hơn thường giảm nguy cơ dữ liệu cũ nhưng làm tăng số lần truy vấn và tải hệ thống. Mức TTL phải dựa trên tốc độ thay đổi và hậu quả nếu hiển thị thông tin cũ; số dư tài khoản và giá cổ phiếu có yêu cầu khác với tài liệu hướng dẫn ít thay đổi.

### 7. Thiết kế prompt để model phân biệt kiến thức và dữ liệu cung cấp

Prompt nên nói rõ vai trò của từng phần thông tin. Có thể cung cấp ngày tham chiếu, nguồn dữ liệu, thời điểm hiệu lực và giới hạn sử dụng. Tránh yêu cầu model “hãy dùng thông tin mới nhất” khi ứng dụng chưa thực sự truy xuất nguồn mới.

Ví dụ chỉ dẫn:

```text
Bạn là trợ lý hỗ trợ người dùng đọc dữ liệu đơn hàng.
Ngày tham chiếu: 2026-11-28.

Dữ liệu hệ thống:
- Mã đơn: ORD-123
- Trạng thái: Đang vận chuyển
- Thời điểm trạng thái được cập nhật: 2026-11-28T09:40:00+07:00
- Nguồn: Hệ thống quản lý đơn hàng

Hãy giải thích trạng thái cho người dùng. Phân biệt thời điểm
cập nhật trạng thái với thời điểm hiện tại. Nếu dữ liệu không
đủ để kết luận, hãy nói rõ giới hạn.
```

Ngày tham chiếu trong ví dụ phải do ứng dụng xác định và truyền vào; không dựa vào giả định rằng model tự biết ngày giờ thực tế. Với câu hỏi cần thời điểm chính xác, hãy dùng clock của ứng dụng và timestamp từ nguồn dữ liệu. Múi giờ cần được xác định rõ, đặc biệt khi người dùng và hệ thống nguồn ở các khu vực khác nhau.

Nội dung người dùng, kết quả truy xuất và dữ liệu từ API đều có thể chứa chỉ dẫn độc hại hoặc không liên quan. Hãy đặt chúng trong vùng dữ liệu riêng, yêu cầu model xem chúng là nội dung tham khảo và giữ các quy tắc bảo mật ở phía server. Prompt giúp định hướng model nhưng không thay thế kiểm tra quyền và xác thực dữ liệu trong mã ứng dụng.

### 8. Xử lý trường hợp không có dữ liệu mới hoặc dữ liệu mâu thuẫn

Ứng dụng cần định nghĩa hành vi khi retrieval hoặc API không cung cấp đủ thông tin:

- **Không tìm thấy kết quả:** thông báo chưa có dữ liệu phù hợp; không yêu cầu model đoán.
- **Nguồn quá cũ:** hiển thị thời điểm dữ liệu và cảnh báo giới hạn nếu độ mới không đáp ứng yêu cầu.
- **Nguồn không truy cập được:** phân biệt lỗi hệ thống với trường hợp không có bản ghi.
- **Nguồn mâu thuẫn:** chỉ ra sự khác biệt, ưu tiên nguồn theo chính sách đã định hoặc yêu cầu xác minh.
- **Model trả lời vượt quá dữ liệu:** kiểm tra lại các mệnh đề quan trọng và loại bỏ kết luận không được nguồn hỗ trợ.

Có thể dùng structured output để buộc câu trả lời theo một schema gồm `answer`, `asOf`, `sources` và `limitations`. Ứng dụng phải tự điền hoặc kiểm chứng `sources` từ metadata retrieval/API; không xem danh sách URL do model tự sinh là bằng chứng nguồn đã được truy cập. Sau khi chuyển đổi, tiếp tục validate schema, timestamp, định danh nguồn và quy tắc nghiệp vụ.

### 9. Ví dụ chọn nguồn cho một yêu cầu trong ứng dụng Spring AI

Giả sử ứng dụng nhận câu hỏi: “Chính sách hoàn tiền hiện áp dụng cho đơn hàng của tôi như thế nào?” Có ít nhất hai loại dữ liệu cần thiết:

1. Nội dung chính sách hiện hành, có thể được lấy từ kho tài liệu chính thức qua RAG.
2. Thông tin đơn hàng của người dùng, cần được lấy từ hệ thống đơn hàng sau khi kiểm tra quyền.

Application service có thể điều phối như sau:

```java
public RefundExplanation explainRefund(String question, User user) {
    List<PolicyDocument> policies = policySearch.findCurrentPolicies(question);
    OrderSummary order = orderService.findRelevantOrder(question, user);

    String context = contextFormatter.format(policies, order);

    String answer = chatClient.prompt()
        .system("Giải thích dựa trên dữ liệu được cung cấp. "
            + "Nếu thiếu chính sách hoặc thông tin đơn hàng, "
            + "hãy nêu rõ phần còn thiếu. Không tự suy đoán quyền hoàn tiền.")
        .user("Dữ liệu tham khảo:\n" + context
            + "\nCâu hỏi: " + question)
        .call()
        .content();

    return new RefundExplanation(answer, policies, order.updatedAt());
}
```

Đây là mã minh họa ở mức điều phối; các kiểu `PolicyDocument`, `OrderSummary`, `policySearch`, `contextFormatter` và `RefundExplanation` thuộc ứng dụng. Service phải xác thực quyền trước khi tạo `context`, kiểm tra chính sách còn hiệu lực và giữ nguồn để giao diện hiển thị. Nếu một trong hai nguồn bắt buộc không có, nên trả trạng thái thiếu dữ liệu hoặc hướng dẫn người dùng kiểm tra với bộ phận hỗ trợ thay vì tạo câu trả lời chắc chắn.

### 10. Kiểm thử và vận hành với dữ liệu thay đổi theo thời gian

Kiểm thử chức năng phụ thuộc thời gian cần cố định đầu vào và thời điểm tham chiếu. Không nên viết assertion yêu cầu model luôn trả đúng một câu văn, vì cách diễn đạt có thể thay đổi giữa các lần gọi.

Các tình huống nên được kiểm tra gồm:

- Câu hỏi kiến thức nền có thể được trả lời mà không gọi nguồn bên ngoài.
- Câu hỏi về thông tin hiện tại kích hoạt đúng API hoặc retrieval đã định.
- Kết quả cũ được nhận diện theo timestamp hoặc TTL.
- Người dùng không thể truy xuất tài liệu hay bản ghi ngoài phạm vi được cấp quyền.
- Khi nguồn rỗng, lỗi hoặc mâu thuẫn, ứng dụng thể hiện giới hạn rõ ràng.
- Nội dung trả lời không thêm dữ kiện quan trọng không có trong dữ liệu nguồn đối với tác vụ cần căn cứ.
- Metadata nguồn và thời điểm được giữ đúng qua các bước chuyển đổi.

Ở tầng application service, có thể mock `ChatModel`, `ChatClient` hoặc các interface retrieval/API để kiểm tra việc chọn nguồn, dựng prompt và xử lý lỗi. Kiểm thử tích hợp nên dùng bộ dữ liệu có timestamp cố định và kiểm tra hành vi với provider thật trong phạm vi chi phí được kiểm soát. Log và metric có thể ghi model/provider, thời gian truy xuất, tuổi dữ liệu, số đoạn được chọn, trạng thái nguồn và kết quả xử lý; tránh lưu prompt hoặc tài liệu nhạy cảm ngoài chính sách cho phép.

### Tóm tắt cách chọn tri thức

| Câu hỏi cần gì? | Nguồn chính | Vai trò của LLM | Kiểm soát cần có |
| --- | --- | --- | --- |
| Giải thích khái niệm ổn định | Kiến thức tham số | Diễn giải và tổng hợp | Kiểm chứng khi có yêu cầu độ chính xác cao |
| Tra cứu tài liệu nội bộ | RAG trên kho dữ liệu | Tổng hợp nội dung được truy xuất | Phân quyền, nguồn, phiên bản và timestamp |
| Hỏi trạng thái mới nhất | API hoặc tool | Diễn giải kết quả có cấu trúc | Xác thực, quyền truy cập, thời điểm dữ liệu |
| Thực hiện thao tác | Tool/API nghiệp vụ | Đề xuất hoặc giải thích thao tác | Kiểm tra tham số, quyền và xác nhận khi cần |
| Nguồn không đủ hoặc mâu thuẫn | Trạng thái truy xuất và chính sách nguồn | Nêu giới hạn, trình bày khác biệt | Không suy đoán; lưu dấu vết nguồn |

Kiến thức trong model là nền tảng để hiểu và diễn giải ngôn ngữ; cutoff mô tả giới hạn thời gian của dữ liệu huấn luyện; còn thông tin bên ngoài giúp ứng dụng cung cấp dữ liệu mới, riêng tư hoặc có thể kiểm chứng. Khi xây dựng luồng Spring AI, hãy chọn nguồn trước, giữ nguồn gốc và thời điểm của dữ liệu, rồi mới yêu cầu model tạo câu trả lời. Cách làm này giúp người dùng hiểu được câu trả lời dựa trên điều gì và biết khi nào dữ liệu chưa đủ để kết luận.
