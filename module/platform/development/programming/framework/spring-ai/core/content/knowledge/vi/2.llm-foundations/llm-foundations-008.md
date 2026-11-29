# Phân biệt khả năng của mô hình với tính năng do framework cung cấp

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt khả năng vốn có của mô hình AI với tính năng của API nhà cung cấp, Spring AI và ứng dụng Spring Boot.
- Giải thích vì sao một tính năng thường cần nhiều lớp phối hợp mới hoạt động được trong ứng dụng.
- Phân tích các trường hợp streaming, structured output, tool calling, đa phương thức, context window, memory và RAG theo đúng lớp chịu trách nhiệm.
- Chọn mô hình và cách tích hợp dựa trên kiểm tra thực tế thay vì chỉ dựa vào tên tính năng hoặc quảng cáo của provider.

## Vì sao cần phân biệt các lớp?

Khi đọc tài liệu về một mô hình AI, ta thường thấy những mô tả như “hỗ trợ JSON”, “có thể dùng công cụ”, “nhận hình ảnh”, “hỗ trợ streaming” hoặc “có cửa sổ ngữ cảnh lớn”. Trong tài liệu framework, ta cũng có thể thấy những tên như `ChatClient`, prompt template, structured output, tool callback hay streaming API.

Hai nhóm mô tả này có liên quan nhưng không cùng ý nghĩa. Mô hình cung cấp năng lực suy luận và sinh đầu ra. Nhà cung cấp đưa năng lực đó ra một API cụ thể. Spring AI chuẩn hóa cách ứng dụng Java gửi yêu cầu và nhận phản hồi. Ứng dụng vẫn phải tổ chức dữ liệu, thực thi quy tắc nghiệp vụ và kiểm soát hành động.

Nếu gán nhầm tính năng của framework cho mô hình, đội phát triển có thể kỳ vọng mô hình tự lưu hội thoại, tự truy cập cơ sở dữ liệu hoặc tự thực thi mã Java. Nếu gán nhầm khả năng của mô hình cho framework, ta có thể cho rằng chỉ cần đổi một API là mọi model đều đọc được hình ảnh, gọi công cụ hay tạo kết quả đúng cấu trúc. Cả hai cách hiểu đều dễ dẫn đến thiết kế sai.

## Bốn lớp cần phân biệt

Một tính năng AI trong ứng dụng Spring Boot thường đi qua bốn lớp sau:

```mermaid
flowchart TB
    U[Người dùng hoặc client] --> A[Ứng dụng Spring Boot\nNghiệp vụ, dữ liệu, quyền truy cập]
    A --> S[Spring AI\nChatClient, ChatModel, Prompt, converter]
    S --> P[API và runtime của provider\nXác thực, giao thức, quota, transport]
    P --> M[Mô hình AI\nSinh nội dung, suy luận, xử lý modality]
    M --> P --> S --> A --> U
```

| Lớp | Chịu trách nhiệm chính | Ví dụ |
|---|---|---|
| Mô hình AI (model) | Năng lực được hình thành từ kiến trúc, dữ liệu huấn luyện và quá trình suy luận của model. | Sinh văn bản, nhận diện nội dung ảnh nếu là model đa phương thức, tạo yêu cầu gọi công cụ, xử lý ngữ cảnh trong giới hạn của model. |
| API và runtime của provider | Cách provider triển khai, cấu hình và công bố model qua dịch vụ. | Endpoint, xác thực, quota, rate limit, streaming transport, JSON schema mode, vùng xử lý dữ liệu và metadata usage. |
| Spring AI | Abstraction và cơ chế tích hợp trong hệ sinh thái Spring. | `ChatModel`, `ChatClient`, `Prompt`, `ChatResponse`, prompt template, ánh xạ media, streaming API và chuyển đầu ra thành đối tượng Java. |
| Ứng dụng | Quy tắc nghiệp vụ, dữ liệu, bảo mật và hành vi cuối cùng mà người dùng nhận được. | Phân quyền, lưu lịch sử, truy xuất tài liệu nội bộ, validate kết quả, quyết định có thực thi thao tác hay không. |

Ranh giới giữa các lớp đôi khi phụ thuộc cách triển khai. Chẳng hạn streaming liên quan đến quá trình sinh của model, API của provider và kiểu trả về của Spring AI. Điều quan trọng là xác định mỗi lớp đóng góp phần nào, thay vì cố gán toàn bộ tính năng cho một thành phần duy nhất.

## Khả năng thuộc về mô hình AI

Model là thành phần thực hiện suy luận trên đầu vào và sinh đầu ra. Những khả năng sau thường được mô tả ở cấp model, dù mức độ hỗ trợ thực tế còn phụ thuộc phiên bản và cách provider cung cấp model.

### Sinh và hiểu ngôn ngữ

Một chat model có thể tiếp nhận message và sinh nội dung văn bản theo ngữ cảnh. Chất lượng trả lời, khả năng tuân theo chỉ dẫn, năng lực lập luận, kiến thức đã học, khả năng xử lý ngôn ngữ và mức độ ổn định là đặc tính cần đánh giá của model.

Spring AI có thể gửi một `Prompt` và nhận `ChatResponse`, nhưng framework không tạo ra năng lực lập luận của model. Nếu model không đủ tốt với tiếng Việt chuyên ngành hoặc thường nhầm lẫn một khái niệm, việc đổi từ `ChatModel` sang `ChatClient` không tự khắc phục được hạn chế đó.

### Context window

Context window là giới hạn lượng token mà model có thể tiếp nhận và xử lý trong một lần suy luận. Giới hạn này thường tính cả message đầu vào, lịch sử hội thoại, dữ liệu truy xuất và phần dành cho đầu ra, theo quy tắc của model hoặc provider.

Spring AI giúp ứng dụng xây dựng danh sách message và gửi chúng đi. Việc dùng `ChatClient` hoặc prompt template không làm tăng context window. Nếu tổng đầu vào vượt giới hạn, provider có thể từ chối, cắt bớt hoặc báo lỗi tùy dịch vụ.

Ứng dụng cần quyết định cách quản lý ngữ cảnh: chỉ giữ các lượt gần đây, tóm tắt phần cũ, truy xuất những đoạn liên quan hoặc từ chối yêu cầu quá lớn. Không nên mặc định rằng model có thể nhớ mọi nội dung từng được gửi trong các request trước.

### Khả năng đa phương thức

Một model đa phương thức có thể xử lý nhiều loại dữ liệu, chẳng hạn văn bản và hình ảnh, hoặc âm thanh và video trong các cấu hình được hỗ trợ. Đây là khả năng của model hoặc họ model. Model chỉ nhận văn bản sẽ không tự hiểu ảnh chỉ vì ứng dụng đính kèm một tệp ảnh vào request.

Provider phải công bố khả năng đó qua endpoint và định dạng payload phù hợp. Spring AI cung cấp cách biểu diễn message/media để adapter gửi dữ liệu theo giao thức của provider. Ứng dụng chịu trách nhiệm kiểm tra tệp, MIME type, kích thước và quyền sử dụng dữ liệu.

### Khả năng gọi công cụ

Một số model có thể tạo ra một yêu cầu gọi công cụ theo cấu trúc mà giao thức hội thoại quy định. Model có thể đề xuất tên công cụ và các tham số dựa trên mô tả được cung cấp. Điều đó không có nghĩa model đã chạy hàm Java hoặc có quyền truy cập hệ thống.

Model tạo ra *ý định gọi công cụ*. Provider API định nghĩa cách biểu diễn tool call. Spring AI có thể hỗ trợ đăng ký callback và điều phối vòng gọi. Ứng dụng cung cấp phần thực thi thật, xác thực tham số, kiểm tra quyền và quyết định có cho phép hành động hay không.

### Khả năng tạo đầu ra có cấu trúc

Model có thể được hướng dẫn tạo JSON hoặc một cấu trúc nhất định. Một số model/provider còn hỗ trợ chế độ sinh theo schema hoặc định dạng ràng buộc. Khả năng tuân thủ cấu trúc và mức độ chính xác phải được kiểm tra trên đúng model, đúng endpoint và bộ dữ liệu của ứng dụng.

Chỉ yêu cầu “hãy trả lời bằng JSON” trong prompt không bảo đảm đầu ra luôn là JSON hợp lệ. Một model có thể thêm lời dẫn, thiếu trường hoặc trả về giá trị ngoài tập cho phép. Converter của framework có thể chuyển đổi nội dung, nhưng không biến một câu trả lời sai thành dữ liệu nghiệp vụ đúng.

## Tính năng thuộc về API và runtime của provider

Provider vận hành dịch vụ đưa model đến ứng dụng. Provider có thể cung cấp nhiều tính năng ở tầng API, và không phải tính năng nào cũng là năng lực nội tại của model.

- **Endpoint và giao thức:** đường dẫn API, định dạng request/response, cách truyền message và media.
- **Xác thực và giới hạn:** API key, quota, rate limit, giới hạn kích thước request, timeout và chính sách thanh toán.
- **Streaming transport:** endpoint có phát các event hoặc chunk trong khi model đang sinh câu trả lời hay chỉ trả kết quả cuối cùng.
- **Chế độ đầu ra ràng buộc:** API có nhận JSON schema, grammar hoặc cấu hình định dạng được hỗ trợ hay không.
- **Quản lý model:** tên model được phép dùng, phiên bản, alias, khu vực triển khai và chính sách thay đổi model.
- **Metadata:** số token, model thực tế được dùng, lý do kết thúc, request ID hoặc thông tin an toàn do dịch vụ trả về.
- **Chính sách dữ liệu:** nơi xử lý, thời gian lưu trữ, mục đích sử dụng dữ liệu và điều khoản của dịch vụ.

Hai provider có thể cùng cung cấp một họ model nhưng công bố tính năng khác nhau. Một model có khả năng nhận ảnh về mặt kỹ thuật nhưng endpoint cụ thể có thể không hỗ trợ ảnh, hoặc yêu cầu một định dạng media khác. Một provider cũng có thể áp dụng giới hạn thấp hơn giới hạn lý thuyết của model.

Vì vậy, khi tài liệu nói “model hỗ trợ X”, cần kiểm tra thêm provider có bật X trên endpoint đang dùng không, tài khoản có quyền sử dụng không và phiên bản Spring AI hiện tại có tích hợp được giao thức đó không.

## Tính năng do Spring AI cung cấp

Spring AI giúp mã ứng dụng làm việc với model theo các abstraction quen thuộc của Spring. Những abstraction này chuẩn hóa cách gọi và giảm mã kết nối riêng, nhưng không thay thế năng lực suy luận của model.

### `ChatModel` và `ChatClient`

`ChatModel` là abstraction để gửi prompt đến một chat model và nhận phản hồi. Implementation cụ thể kết nối với provider tương ứng.

`ChatClient` cung cấp API fluent để tạo yêu cầu, ghép system/user message, thiết lập tùy chọn, gọi đồng bộ hoặc streaming và lấy nội dung kết quả. `ChatClient` làm cho mã nghiệp vụ dễ đọc hơn; nó không phải model mới và không tự làm câu trả lời thông minh hơn.

```java
String answer = chatClient.prompt()
    .system("Bạn là trợ lý Java. Giải thích ngắn gọn bằng tiếng Việt.")
    .user("Dependency injection trong Spring là gì?")
    .call()
    .content();
```

Trong ví dụ này, Spring AI xây dựng và gửi request, còn nội dung giải thích do model được cấu hình phía sau `ChatClient` sinh ra.

### `Prompt` và prompt template

`Prompt` biểu diễn đầu vào cho model, thường gồm một hoặc nhiều message có vai trò khác nhau. Prompt template giúp tái sử dụng chỉ dẫn và thay các biến bằng dữ liệu tại thời điểm chạy.

```java
PromptTemplate template = new PromptTemplate("""
    Hãy giải thích {concept} cho người học ở mức {level}.
    Dùng tiếng Việt và đưa ra một ví dụ Java.
    """);

Prompt prompt = template.create(Map.of(
    "concept", "Spring Bean",
    "level", "mới bắt đầu"
));

ChatResponse response = chatModel.call(prompt);
```

Template là cơ chế tạo nội dung đầu vào của framework. Nó không huấn luyện model, không bổ sung kiến thức mới vào trọng số và không bảo đảm model hiểu đúng mọi giá trị được chèn vào.

### `ChatResponse` và chuyển đổi đầu ra

`ChatResponse` cung cấp kết quả do model trả về cùng metadata mà provider cung cấp. Spring AI có thể hỗ trợ converter để chuyển nội dung sang kiểu Java, ví dụ qua API `entity()` của `ChatClient`.

```java
public record ProductAnswer(String name, String category, List<String> features) {}

ProductAnswer answer = chatClient.prompt()
    .system("Trả lời theo các trường của ProductAnswer.")
    .user("Mô tả ngắn một chiếc bàn phím cơ.")
    .call()
    .entity(ProductAnswer.class);
```

Ở đây có ba việc khác nhau: model tạo nội dung, provider truyền nội dung về, Spring AI chuyển nội dung thành đối tượng Java. Ứng dụng vẫn cần validate `name`, `category` và `features` trước khi lưu hoặc sử dụng.

### Streaming API

Spring AI có thể biểu diễn luồng nội dung qua kiểu reactive, chẳng hạn `Flux<String>`. Điều này giúp ứng dụng xử lý các phần văn bản khi chúng đến.

```java
Flux<String> chunks = chatClient.prompt()
    .user("Giải thích ngắn về Spring Boot.")
    .stream()
    .content();
```

Để luồng này có dữ liệu tăng dần, model/runtime phải sinh được các phần đầu ra và API provider phải cung cấp streaming cho request đó. Spring AI ánh xạ luồng từ provider thành API mà ứng dụng có thể tiêu thụ. Nếu provider hoặc model configuration không hỗ trợ streaming cho request, chỉ gọi `.stream()` không thể tự tạo ra khả năng đó.

## Phân tích các tính năng thường dễ nhầm lẫn

| Tính năng nhìn thấy trong ứng dụng | Model đóng góp | Provider/API đóng góp | Spring AI và ứng dụng đóng góp |
|---|---|---|---|
| Sinh câu trả lời | Năng lực hiểu chỉ dẫn và sinh văn bản. | Cung cấp endpoint, model ID, xác thực và giới hạn. | `ChatModel`/`ChatClient` gửi prompt; ứng dụng quyết định cách hiển thị và sử dụng câu trả lời. |
| Streaming | Sinh nội dung theo từng phần trong quá trình suy luận. | Truyền chunk/event qua endpoint streaming. | Spring AI cung cấp luồng reactive; ứng dụng chuyển tiếp đến client và xử lý hủy kết nối. |
| Structured output | Tạo nội dung theo cấu trúc đã yêu cầu; một số model hỗ trợ ràng buộc tốt hơn. | Có thể cung cấp chế độ JSON/schema có ràng buộc. | Converter ánh xạ sang kiểu Java; ứng dụng validate dữ liệu và quy tắc nghiệp vụ. |
| Đọc hình ảnh | Năng lực thị giác của model đa phương thức. | Endpoint nhận media và quy định định dạng, giới hạn. | Spring AI biểu diễn media; ứng dụng kiểm tra tệp và quyền truy cập. |
| Tool calling | Sinh yêu cầu gọi công cụ với tên và tham số. | Giao thức biểu diễn tool call và kết quả tool. | Spring AI hỗ trợ điều phối callback; ứng dụng cài đặt hàm, xác thực và cấp quyền. |
| Hội thoại nhiều lượt | Xử lý các message được gửi trong request hiện tại. | Nhận chuỗi message theo giao thức. | Ứng dụng lưu lịch sử, chọn message cần gửi; Spring AI có thể cung cấp abstraction tích hợp memory. |
| RAG | Đọc và tổng hợp ngữ cảnh được đưa vào prompt. | Cung cấp model và có thể cả dịch vụ embedding/vector riêng. | Ứng dụng hoặc thành phần retrieval tìm tài liệu; Spring AI cung cấp abstraction tích hợp; quyền truy cập tài liệu do ứng dụng kiểm soát. |

Bảng trên mô tả trách nhiệm điển hình. Tính năng thực tế có thể phụ thuộc vào phiên bản Spring AI, adapter, provider và model đang dùng.

## Ví dụ: cùng một yêu cầu, nhiều lớp phối hợp

Giả sử ứng dụng hỗ trợ nhân viên tra cứu trạng thái đơn hàng bằng ngôn ngữ tự nhiên. Người dùng hỏi: “Đơn hàng A102 đã được giao chưa?”. Hệ thống cần trả lời dựa trên dữ liệu thật.

Model có thể hiểu câu hỏi và tạo yêu cầu gọi công cụ `findOrderStatus` với mã `A102`. Nhưng model không biết trạng thái hiện tại trong cơ sở dữ liệu và cũng không có quyền tự truy cập database.

Provider truyền tool call theo giao thức của API. Spring AI có thể nhận yêu cầu đó và điều phối callback đã đăng ký. Ứng dụng thực thi hàm tra cứu, kiểm tra người dùng có quyền xem đơn hàng A102 hay không, rồi trả kết quả công cụ vào vòng hội thoại. Model tiếp tục tạo câu trả lời dựa trên kết quả đó.

Luồng xử lý có thể mô tả như sau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng
    participant S as Spring AI
    participant P as Provider API
    participant M as Model
    participant D as Database
    U->>A: Hỏi trạng thái đơn hàng A102
    A->>S: Tạo prompt và khai báo tool
    S->>P: Gửi request cùng mô tả tool
    P->>M: Chuyển request đến model
    M-->>P: Đề xuất gọi findOrderStatus(A102)
    P-->>S: Trả tool call
    S->>A: Điều phối callback
    A->>A: Xác thực danh tính và quyền xem đơn
    A->>D: Truy vấn trạng thái đơn hàng
    D-->>A: Kết quả giao hàng
    A-->>S: Trả kết quả tool
    S->>P: Gửi kết quả để model hoàn tất câu trả lời
    P->>M: Chuyển kết quả tool
    M-->>P: Sinh câu trả lời
    P-->>S: Phản hồi cuối
    S-->>A: Nội dung câu trả lời
    A-->>U: Hiển thị kết quả
```

Nếu model tạo đúng tên tool và tham số nhưng ứng dụng không có callback tương ứng, thao tác vẫn không thể hoàn thành. Nếu callback truy vấn database mà không kiểm tra quyền, ứng dụng có thể để lộ dữ liệu. Model chỉ tham gia diễn giải và đề xuất; ứng dụng nắm quyền thực thi.

## Memory và RAG không đồng nghĩa với trí nhớ của model

Model thường xử lý ngữ cảnh có trong request hiện tại. Khi một request mới không gửi lại lịch sử, không nên giả định model vẫn nhớ cuộc trò chuyện trước đó. Trọng số đã huấn luyện của model cũng không phải bộ nhớ riêng cho dữ liệu của từng người dùng.

Để tạo trải nghiệm hội thoại nhiều lượt, ứng dụng cần lưu message hoặc một bản tóm tắt vào kho lưu trữ rồi đưa phần liên quan vào prompt ở lượt tiếp theo. Spring AI có thể cung cấp abstraction để kết nối cơ chế chat memory, nhưng việc chọn nơi lưu, thời hạn lưu, phân tách tenant và quyền đọc vẫn là quyết định của ứng dụng.

RAG (Retrieval-Augmented Generation) cũng hoạt động theo cách tương tự. Một thành phần retrieval tìm những đoạn tài liệu phù hợp, sau đó ứng dụng đưa các đoạn đó vào ngữ cảnh để model tổng hợp. Model không tự biết nội dung trong kho tài liệu nội bộ chỉ vì ứng dụng đã kết nối Spring AI. Việc tìm kiếm, lọc theo quyền, cập nhật chỉ mục và xác định nguồn trích dẫn cần được thiết kế riêng.

Embedding model và chat model cũng là hai vai trò khác nhau. Embedding model biến văn bản thành vector để hỗ trợ tìm kiếm tương đồng; chat model sinh câu trả lời. Một số provider cung cấp cả hai, nhưng không nên mặc định một chat model bất kỳ có thể thay thế embedding model.

## Các giới hạn không thể giải quyết chỉ bằng framework

Một số vấn đề nằm ngoài phạm vi của abstraction tích hợp:

- **Model không biết dữ liệu riêng của ứng dụng:** cần truy xuất dữ liệu phù hợp và đưa vào ngữ cảnh, đồng thời kiểm tra quyền truy cập.
- **Model có thể trả lời sai hoặc bịa thông tin:** cần nguồn dữ liệu đáng tin cậy, validation, đánh giá chất lượng và thiết kế phản hồi khi thiếu căn cứ.
- **Model không tự có quyền nghiệp vụ:** server phải xác thực người dùng, phân quyền và kiểm tra mọi hành động.
- **Model có giới hạn ngữ cảnh và modality:** framework không thể tự mở rộng context window hoặc biến model chỉ nhận văn bản thành model đọc hình ảnh.
- **Đầu ra có thể thay đổi:** cùng một prompt có thể sinh câu trả lời khác nhau; cần đánh giá theo tiêu chí và mức chấp nhận được.
- **Dịch vụ có thể lỗi hoặc bị giới hạn:** ứng dụng cần timeout, giới hạn đồng thời, xử lý rate limit và chính sách retry phù hợp.

Framework có thể cung cấp abstraction và điểm mở rộng để triển khai các biện pháp trên. Nó không thể bảo đảm chất lượng dữ liệu, quyền truy cập hoặc độ đúng của kết quả nếu ứng dụng không thiết kế các quy tắc đó.

## Cách kiểm tra một tính năng thuộc lớp nào

Khi thấy một tuyên bố như “model hỗ trợ JSON” hoặc “Spring AI hỗ trợ tool calling”, hãy kiểm tra lần lượt:

1. **Model thực hiện được phần nào?** Model có thực sự nhận được loại dữ liệu này, tạo được cấu trúc mong muốn hoặc phát sinh tool call trong các tình huống thử nghiệm không?
2. **Provider công bố phần nào?** Endpoint, tài khoản và phiên bản model có bật tính năng đó không? Có giới hạn request, schema, media hoặc streaming nào không?
3. **Spring AI tích hợp ra sao?** Phiên bản đang dùng có adapter/API phù hợp không? Cấu hình và kiểu dữ liệu nào cần thiết? Có khác biệt giữa các provider không?
4. **Ứng dụng còn phải làm gì?** Có cần lưu lịch sử, truy xuất dữ liệu, validate, phân quyền, xác nhận hành động hoặc xử lý lỗi không?
5. **Đã kiểm thử đầu cuối chưa?** Chạy đúng model, endpoint, adapter và cấu hình triển khai; không kết luận chỉ từ một đoạn demo hoặc tài liệu của lớp khác.

Một ma trận tương thích nhỏ giúp ghi lại kết quả trước khi phát triển sâu:

| Yêu cầu | Model | Provider/API | Spring AI version/adapter | Kết quả thử nghiệm |
|---|---|---|---|---|
| Sinh tiếng Việt chuyên ngành | Cần đánh giá chất lượng | Model có sẵn trên endpoint | Có `ChatModel` tương ứng | Ghi bộ prompt và tiêu chí chấm |
| Streaming | Sinh được từng phần | Endpoint hỗ trợ stream | Adapter ánh xạ được thành `Flux` | Kiểm tra chunk, timeout và hủy kết nối |
| Structured output | Tuân thủ schema ở mức yêu cầu | Có hoặc không có chế độ schema | Converter hỗ trợ kiểu đích | Kiểm tra JSON sai, thiếu trường và giá trị biên |
| Đọc ảnh | Model hỗ trợ vision | Endpoint nhận đúng media | Adapter hỗ trợ `Media` | Thử MIME type, kích thước và ảnh khó đọc |
| Tool calling | Sinh tool call phù hợp | API hỗ trợ giao thức tool | Có cơ chế đăng ký/điều phối tool | Kiểm tra tham số sai và quyền thực thi |

Ma trận này nên được cập nhật khi đổi model, provider, starter hoặc phiên bản Spring AI. Việc một tính năng hoạt động với provider A không chứng minh nó sẽ hoạt động tương tự với provider B.

## Lựa chọn thiết kế trong ứng dụng Spring Boot

Để giữ ranh giới rõ ràng, có thể tổ chức ứng dụng theo các nguyên tắc sau:

- Đặt lời gọi `ChatClient` hoặc `ChatModel` trong service chuyên trách, không để controller phụ thuộc vào chi tiết provider.
- Đưa prompt template và quy tắc tạo ngữ cảnh vào vị trí có thể review, quản lý phiên bản và kiểm thử.
- Xem response và structured output là dữ liệu đầu vào cần validation trước khi đi vào nghiệp vụ.
- Để phần thực thi tool nằm ở application service có kiểm tra quyền, không giao quyền quyết định cho nội dung model sinh ra.
- Quản lý lịch sử hội thoại và dữ liệu truy xuất bằng kho lưu trữ phù hợp; phân tách theo người dùng hoặc tenant.
- Đưa API key và cấu hình nhạy cảm vào secret manager hoặc biến môi trường; giới hạn dữ liệu gửi đến provider.
- Theo dõi provider, model, thời gian xử lý, usage và loại lỗi; tránh ghi nội dung nhạy cảm vào log.
- Khi đổi model hoặc provider, chạy lại bộ đánh giá prompt, structured output, streaming và tool calling có liên quan.

Không cần tạo một tầng trừu tượng mới cho mọi tính năng. Hãy tách trách nhiệm khi điều đó giúp kiểm soát thay đổi, bảo mật, kiểm thử hoặc lựa chọn provider. Mục tiêu là biết rõ ai chịu trách nhiệm cho dữ liệu và hành động ở từng bước.

## Bài tập tự kiểm tra

Với mỗi phát biểu dưới đây, hãy xác định lớp chịu trách nhiệm chính và giải thích những lớp khác cần phối hợp:

1. “Model có thể đọc ảnh hóa đơn và nhận ra tổng tiền.”
2. “Ứng dụng nhận từng phần câu trả lời qua `Flux<String>`.”
3. “Hệ thống nhớ người dùng đã hỏi gì ở tuần trước.”
4. “Model đề xuất gọi hàm tra cứu số dư tài khoản.”
5. “Kết quả được chuyển thành `TicketSummary` và không chứa giá trị `urgency` ngoài tập cho phép.”

Gợi ý phân tích:

- (1) Năng lực thị giác thuộc model; provider phải nhận ảnh và Spring AI phải ánh xạ media đúng cách.
- (2) `Flux<String>` là cách Spring AI biểu diễn luồng; provider cần hỗ trợ streaming và model/runtime cần tạo đầu ra theo từng phần.
- (3) Đây là memory do ứng dụng hoặc hệ thống lưu trữ quản lý; lịch sử liên quan phải được đưa lại vào ngữ cảnh khi cần.
- (4) Model tạo tool call; provider truyền tool call; Spring AI có thể điều phối; ứng dụng thực thi sau khi xác thực và phân quyền.
- (5) Model tạo nội dung, converter chuyển thành `TicketSummary`, còn validation và tập giá trị được phép thuộc quy tắc của ứng dụng.

## Ghi nhớ

- Model cung cấp năng lực suy luận và sinh đầu ra; provider cung cấp API và runtime; Spring AI chuẩn hóa tích hợp; ứng dụng chịu trách nhiệm nghiệp vụ, dữ liệu và bảo mật.
- `ChatClient`, `ChatModel`, `Prompt`, template, streaming API và converter là các thành phần tích hợp, không phải bằng chứng rằng model có một năng lực mà nó chưa hỗ trợ.
- Streaming, structured output, tool calling và đa phương thức thường cần nhiều lớp phối hợp.
- Memory, RAG, phân quyền và thực thi hành động cần logic hoặc hạ tầng của ứng dụng; model không tự có dữ liệu hay quyền truy cập.
- Luôn kiểm tra khả năng ở đúng model, endpoint, provider, adapter và phiên bản Spring AI; sau đó xác minh bằng kiểm thử đầu cuối.
