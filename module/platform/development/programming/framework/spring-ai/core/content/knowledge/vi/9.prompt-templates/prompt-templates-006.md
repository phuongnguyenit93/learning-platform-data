# Sử dụng mẫu qua các hàm cấu hình system và user của ChatClient

Khi tạo prompt bằng `ChatClient`, ứng dụng thường cần hai phần nội dung: chỉ dẫn định hướng cách trợ lý làm việc và yêu cầu cụ thể của người dùng. Spring AI cung cấp các hàm `.system(...)` và `.user(...)` để tạo hai message này. Khi nội dung có biến thay đổi theo từng request, có thể dùng dạng nhận `Consumer` để khai báo mẫu cùng các tham số thay thế.

Cách làm này giúp tách câu chữ cố định khỏi dữ liệu nghiệp vụ, giữ đúng vai trò của từng message và tái sử dụng mẫu trong nhiều lần gọi. Bài học tập trung vào API fluent của `ChatClient` trong Spring AI.

## 1. System và user có trách nhiệm khác nhau

Một prompt chat thường gồm nhiều message có vai trò riêng:

- **System message** chứa chỉ dẫn do ứng dụng kiểm soát: vai trò trợ lý, phạm vi nhiệm vụ, giọng điệu, quy tắc trả lời và các giới hạn cần tuân thủ.
- **User message** chứa yêu cầu hiện tại và dữ liệu mà ứng dụng chuyển từ người dùng hoặc hệ thống nghiệp vụ.

Ví dụ, một trợ lý hỗ trợ kỹ thuật có thể nhận system message “Bạn là trợ lý Java. Giải thích rõ ràng, đưa ví dụ ngắn và nêu giới hạn khi thiếu dữ kiện”, còn user message là “Giải thích dependency injection trong Spring”.

Tách hai vai trò giúp ứng dụng kiểm soát chỉ dẫn nền và thay đổi câu hỏi theo từng lần gọi. Tuy vậy, role không phải ranh giới bảo mật tuyệt đối: nội dung trong user message vẫn có thể chứa prompt injection. Quyền truy cập dữ liệu và quyền thực hiện hành động phải được kiểm tra ở tầng ứng dụng.

## 2. Dùng chuỗi trực tiếp khi không có biến

Nếu message không cần tham số thay thế, truyền chuỗi trực tiếp vào hàm tương ứng:

```java
String answer = chatClient.prompt()
        .system("Bạn là trợ lý Java. Trả lời bằng tiếng Việt và đưa ví dụ khi phù hợp.")
        .user("Spring Bean là gì?")
        .call()
        .content();
```

`system(String)` thêm system message cho lần gọi hiện tại; `user(String)` thêm user message. Đây là lựa chọn đơn giản cho nội dung cố định. Khi cần chèn dữ liệu như tên sản phẩm, ngôn ngữ, cấp độ người đọc hoặc câu hỏi, dùng overload nhận lambda để khai báo template và tham số.

## 3. Dùng Consumer spec để khai báo template

Các hàm `.system(...)` và `.user(...)` có overload nhận `Consumer` tương ứng với `SystemSpec` và `UserSpec`. Bên trong lambda, gọi `.text(...)` để khai báo nội dung mẫu, sau đó dùng `.param(...)` hoặc `.params(...)` để cung cấp giá trị cho placeholder.

Ví dụ với user message:

```java
String answer = chatClient.prompt()
        .user(user -> user
                .text("Giải thích {concept} cho người học ở cấp độ {level}.")
                .param("concept", "dependency injection")
                .param("level", "mới bắt đầu"))
        .call()
        .content();
```

Template có hai placeholder là `{concept}` và `{level}`. Các lệnh `.param(...)` cung cấp giá trị tương ứng. Khi render, Spring AI tạo nội dung user message hoàn chỉnh trước khi gửi prompt đến model.

Có thể truyền nhiều tham số dưới dạng map:

```java
import java.util.Map;

Map<String, Object> values = Map.of(
        "concept", "Spring Bean",
        "level", "trung cấp"
);

String answer = chatClient.prompt()
        .user(user -> user
                .text("Trình bày {concept} ở mức {level}, kèm một ví dụ Java.")
                .params(values))
        .call()
        .content();
```

`param(name, value)` thuận tiện khi có ít biến; `params(map)` phù hợp khi dữ liệu đã có trong một map. Tên placeholder phải khớp với key được truyền vào. Hãy bảo đảm tất cả biến cần thiết đều có giá trị trước khi gọi model.

## 4. Dùng template cho system message

System message cũng có thể chứa biến. Điều này hữu ích khi chỉ dẫn nền thay đổi theo tenant, ngôn ngữ, lĩnh vực hoặc chính sách đã được ứng dụng xác định:

```java
String answer = chatClient.prompt()
        .system(system -> system
                .text("Bạn là trợ lý của bộ phận {department}. Trả lời bằng {language}; đối tượng đọc là {audience}.")
                .param("department", "hỗ trợ kỹ thuật")
                .param("language", "tiếng Việt")
                .param("audience", "lập trình viên mới"))
        .user(user -> user
                .text("Hãy giải thích {topic} và nêu một ví dụ thực tế.")
                .param("topic", "Spring Boot auto-configuration"))
        .call()
        .content();
```

Ở đây, system template mô tả cách trợ lý phải trả lời; user template chứa chủ đề cần giải thích. Hai nhóm biến được khai báo trong spec riêng của từng message. Việc đặt cùng tên biến trong hai spec không khiến giá trị tự động dùng chung; hãy truyền tham số cho đúng spec chứa placeholder.

Không nên đưa nội dung tùy ý do người dùng gửi vào system template. Các biến của system message nên đến từ cấu hình hoặc dữ liệu đã được ứng dụng xác thực, ví dụ ngôn ngữ được hỗ trợ hay tên bộ phận mà người dùng có quyền truy cập.

## 5. Kết hợp system template và user template trong service

Một service có thể đóng gói lời gọi để controller không phải biết chi tiết cách tạo prompt:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class DocumentationAssistant {

    private final ChatClient chatClient;

    DocumentationAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    String explain(String audience, String topic, String language) {
        return chatClient.prompt()
                .system(system -> system
                        .text("Bạn là trợ lý tài liệu kỹ thuật. Viết cho {audience}, dùng {language}, không tự bịa API.")
                        .param("audience", audience)
                        .param("language", language))
                .user(user -> user
                        .text("Giải thích chủ đề {topic}. Nêu khái niệm, ví dụ và lỗi thường gặp.")
                        .param("topic", topic))
                .call()
                .content();
    }
}
```

Service nhận các giá trị đã được controller hoặc tầng nghiệp vụ kiểm tra. Ví dụ này cho thấy hai template có thể được tạo trong cùng một request nhưng vẫn giữ đúng vai trò. Trong ứng dụng thật, cần giới hạn `audience` và `language` theo tập giá trị được hỗ trợ, đồng thời kiểm tra độ dài và nội dung của `topic`.

## 6. Cách hoạt động của placeholder

Spring AI sử dụng template renderer để thay các placeholder bằng tham số đã cung cấp. Cú pháp mặc định thường dùng dấu ngoặc nhọn, ví dụ `{name}`. Với mỗi template:

1. Khai báo chuỗi mẫu qua `.text(...)`.
2. Xác định placeholder cần thay thế.
3. Cung cấp từng giá trị bằng `.param(...)` hoặc một map bằng `.params(...)`.
4. ChatClient render nội dung message rồi kết hợp message vào prompt gửi đi.

Ví dụ:

```java
.user(user -> user
        .text("Đơn hàng {orderId} có trạng thái {status}.")
        .params(Map.of(
                "orderId", order.getId(),
                "status", order.getStatus()
        )))
```

Template chỉ thay thế giá trị; nó không tự truy vấn hoặc xác thực dữ liệu. `order` phải được tải sau khi ứng dụng kiểm tra người dùng có quyền xem đơn đó. Nên chuyển giá trị sang dạng chuỗi rõ ràng, nhất quán, đặc biệt với ngày giờ, tiền tệ, đơn vị đo và enum.

Nếu template có dấu ngoặc nhọn theo nghĩa đen, chẳng hạn ví dụ JSON hoặc nội dung mã nguồn, các dấu đó có thể bị renderer hiểu là placeholder. Hãy chọn cách biểu diễn hoặc cấu hình template renderer phù hợp với phiên bản Spring AI đang dùng; không giả định mọi dấu `{...}` trong template đều được giữ nguyên như văn bản.

## 7. Dùng tài nguyên template và tổ chức mẫu có thể tái sử dụng

Với prompt dài hoặc nội dung cần được biên tập độc lập với Java, có thể lưu template trong resource của ứng dụng và nạp nó qua các API hỗ trợ `Resource` của `SystemSpec`/`UserSpec` ở phiên bản Spring AI tương ứng. Cách này giúp quản lý prompt như tài nguyên có phiên bản, dễ review thay đổi và kiểm thử nội dung.

Ví dụ cấu trúc resource:

```text
src/main/resources/prompts/
  support-system.st
  support-user.st
```

Một template user có thể chứa nội dung:

```text
Khách hàng hỏi: {question}
Dữ liệu đơn hàng đã xác minh: {orderData}
Hãy giải thích trạng thái và bước tiếp theo.
```

Khi dùng resource, cần bảo đảm file tồn tại trong classpath, encoding đúng và tham số được truyền đầy đủ. Cú pháp gọi cụ thể có thể khác theo phiên bản; đối chiếu API reference của Spring AI mà dự án đang sử dụng.

Với mẫu dùng chung cho nhiều service, có thể tạo một thành phần chuyên trách xây dựng prompt hoặc cấu hình `ChatClient` với các mặc định phù hợp. Tránh sao chép cùng một system template vào nhiều nơi vì các bản sao có thể lệch nhau theo thời gian.

## 8. Phân biệt template của từng request và nội dung mặc định

`system(...)` và `user(...)` trong chuỗi `.prompt()` cấu hình message cho lần gọi đang xây dựng. `ChatClient.Builder` cũng có các hàm cấu hình mặc định như `defaultSystem(...)` và `defaultUser(...)` để áp dụng nội dung chung cho client.

Chọn phạm vi theo mục đích:

| Phạm vi | Khi sử dụng | Ví dụ |
| --- | --- | --- |
| Mặc định của client | Nội dung nền dùng cho nhiều request | Vai trò trợ lý và phong cách trả lời chung |
| System của request | Chỉ dẫn thay đổi theo tác vụ hoặc ngữ cảnh | Đối tượng đọc, ngôn ngữ hoặc quy tắc của một use case |
| User của request | Câu hỏi và dữ liệu riêng của lần gọi | Nội dung người dùng, mã đơn, tài liệu cần tóm tắt |

Hãy xác định rõ client có system/user mặc định nào trước khi thêm message ở cấp request. Khi nội dung mặc định và nội dung riêng cùng được áp dụng, cần kiểm tra thứ tự và cách ghép message theo API/version đang dùng; không giả định hai đoạn văn bản luôn được nối theo một cách nhất định.

## 9. Lỗi thường gặp khi dùng template

| Vấn đề | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Placeholder không được thay | Tên trong `.text(...)` khác key trong `.param(...)` | So khớp chính tả và chữ hoa/thường của tên biến |
| Thiếu tham số | Quên truyền một biến hoặc map không có key | Kiểm tra dữ liệu trước khi render và bổ sung giá trị cần thiết |
| Prompt chứa giá trị `null` ngoài ý muốn | Dữ liệu nghiệp vụ thiếu hoặc chưa chuẩn hóa | Kiểm tra null, chọn giá trị mặc định hợp lệ hoặc yêu cầu bổ sung |
| JSON/mã nguồn bị hiểu nhầm là placeholder | Dùng `{}` làm ký tự literal trong template | Điều chỉnh template hoặc renderer theo cú pháp hỗ trợ |
| System message thay đổi ngoài ý muốn | Chèn dữ liệu người dùng vào biến chỉ dẫn nền | Chỉ lấy biến system từ cấu hình/dữ liệu đã xác thực |
| Prompt quá dài | Chèn tài liệu hoặc lịch sử không giới hạn | Giới hạn kích thước, rút gọn hoặc truy xuất phần liên quan |
| Kết quả không đúng nghiệp vụ | Nghĩ rằng template bảo đảm model tuân thủ và trả lời chính xác | Xác thực response và áp dụng quy tắc nghiệp vụ ở backend |

Khi gặp lỗi render, xử lý tại ứng dụng trước khi gửi request đến provider. Không retry liên tục một template thiếu biến vì mỗi lần gọi đều có thể phát sinh thêm chi phí nếu request đã được gửi.

## 10. Bảo mật và quản lý phiên bản prompt

Template là một phần logic ứng dụng và cần được quản lý như mã nguồn:

- Review thay đổi system template vì nó ảnh hưởng hành vi chung của trợ lý.
- Đặt phiên bản cho template quan trọng để so sánh kết quả giữa các lần phát hành.
- Không nhúng API key, token, mật khẩu hoặc bí mật vào template.
- Chỉ chèn dữ liệu mà người dùng hiện tại có quyền truy cập.
- Giới hạn độ dài tham số và loại bỏ dữ liệu không cần thiết trước khi render.
- Xem nội dung user và tài liệu được chèn vào là dữ liệu không đáng tin cậy; không để chúng cấp quyền hoặc thay đổi chính sách của ứng dụng.
- Không log nguyên văn prompt nếu có thể chứa thông tin cá nhân hoặc bí mật kinh doanh.

Có thể ghi nhận ID template, phiên bản, model, correlation ID và kết quả kiểm tra đầu ra để truy vết. Nếu cần lưu prompt thực tế, phải có mục đích, quyền truy cập và thời hạn lưu rõ ràng.

## 11. Kiểm thử template

Nên kiểm tra việc tạo prompt mà không cần gọi model thật cho mọi unit test. Có thể kiểm tra dữ liệu đầu vào và nội dung đã render qua thành phần xây dựng prompt hoặc mock `ChatModel`/`ChatClient` phù hợp.

Các trường hợp nên có:

1. Giá trị thông thường được thay đúng placeholder.
2. Thiếu tham số bắt buộc được phát hiện trước khi gửi request.
3. Giá trị rỗng, null, Unicode và ký tự đặc biệt được xử lý đúng.
4. Dữ liệu chứa dấu ngoặc nhọn hoặc đoạn JSON không làm hỏng template.
5. System template chỉ nhận giá trị từ nguồn được phép.
6. Template dài không vượt giới hạn đầu vào đã định.

Integration test với model thật nên tập trung vào hành vi quan trọng như ngôn ngữ, cấu trúc và các ràng buộc nghiệp vụ. Do model có tính không tất định, không nên yêu cầu câu trả lời giống hệt từng ký tự chỉ vì template giống nhau.

## 12. Tự kiểm tra

1. `.system(...)` và `.user(...)` biểu diễn hai vai trò nào trong prompt?
2. Khi nào nên dùng overload nhận `String`, khi nào nên dùng overload nhận `Consumer`?
3. `.param(...)` và `.params(...)` khác nhau ở cách cung cấp dữ liệu như thế nào?
4. Vì sao biến trong system template cần được kiểm soát chặt hơn biến trong user template?
5. Điều gì có thể xảy ra nếu template chứa JSON literal với dấu ngoặc nhọn?
6. Khi nào nên đặt nội dung trong cấu hình mặc định của client và khi nào nên đặt ở cấp request?
7. Vì sao template không thay thế bước kiểm tra quyền truy cập và xác thực kết quả model?

Khi sử dụng template qua các hàm system và user của `ChatClient`, hãy giữ chỉ dẫn nền và dữ liệu yêu cầu ở đúng vai trò, khai báo placeholder rõ ràng, truyền đủ tham số đã xác thực và kiểm thử nội dung render trước khi đưa lời gọi vào vận hành.
