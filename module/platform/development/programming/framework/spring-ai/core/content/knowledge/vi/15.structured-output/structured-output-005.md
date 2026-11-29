# Phân biệt JSON mode, JSON Schema và chỉ dẫn định dạng

Khi ứng dụng Spring Boot cần nhận dữ liệu từ mô hình dưới dạng JSON, có ba cách thường được nhắc đến: yêu cầu bằng prompt, bật JSON mode của provider và dùng JSON Schema để mô tả cấu trúc đầu ra. Chúng có mức ràng buộc khác nhau. Chỉ dẫn định dạng bằng ngôn ngữ tự nhiên hướng dẫn mô hình; JSON mode tập trung buộc đầu ra có cú pháp JSON hợp lệ theo khả năng của provider; JSON Schema mô tả các trường, kiểu dữ liệu và điều kiện cấu trúc mà đầu ra cần tuân theo.

Spring AI cung cấp `StructuredOutputConverter` và các API như `ChatClient.call().entity(...)` để chuyển nội dung mô hình thành kiểu Java. Cơ chế chuyển đổi này giúp ứng dụng làm việc thuận tiện với object, nhưng cần phân biệt nó với chế độ structured output được provider cưỡng chế ở tầng API. Dù dùng cách nào, backend vẫn phải kiểm tra dữ liệu và quy tắc nghiệp vụ trước khi sử dụng kết quả.

## 1. Vì sao cần phân biệt ba cách?

Giả sử một ứng dụng phân loại yêu cầu hỗ trợ thành JSON:

```json
{
  "summary": "Khách hàng hỏi về thời gian giao hàng.",
  "category": "DELIVERY",
  "priority": "NORMAL"
}
```

Ứng dụng cần parse kết quả và đưa các trường vào luồng xử lý ticket. Có ba câu hỏi riêng:

1. Mô hình có tạo ra văn bản mang cú pháp JSON hợp lệ không?
2. JSON có đúng cấu trúc mong đợi, gồm đúng tên trường và kiểu dữ liệu không?
3. Giá trị có đúng với dữ liệu nguồn và quy tắc nghiệp vụ không?

Một prompt có thể yêu cầu cả ba, nhưng chỉ là hướng dẫn. JSON mode chủ yếu giải quyết câu hỏi đầu tiên. JSON Schema có thể ràng buộc câu hỏi thứ hai ở mức cấu trúc nếu model và provider hỗ trợ. Câu hỏi thứ ba luôn cần được đánh giá hoặc xác thực ở ứng dụng.

## 2. Chỉ dẫn định dạng bằng prompt

Đây là cách đơn giản nhất: mô tả cấu trúc cần trả về trong system hoặc user message.

```text
Hãy phân loại yêu cầu hỗ trợ sau.

Chỉ trả về một JSON object với ba trường:
- summary: string, tóm tắt bằng tiếng Việt.
- category: một trong BILLING, DELIVERY, PRODUCT, OTHER.
- priority: một trong LOW, NORMAL, HIGH.

Không thêm Markdown, code fence hoặc văn bản bên ngoài JSON.
Nếu thiếu dữ liệu, chọn category OTHER và nêu điều còn thiếu trong summary.
```

Trong Spring AI, chỉ dẫn có thể được đặt trong `ChatClient`:

```java
String content = chatClient.prompt()
    .system("""
        Phân loại yêu cầu hỗ trợ.
        Chỉ trả về một JSON object hợp lệ, không thêm Markdown.
        category chỉ nhận BILLING, DELIVERY, PRODUCT hoặc OTHER.
        priority chỉ nhận LOW, NORMAL hoặc HIGH.
        """)
    .user(customerMessage)
    .call()
    .content();
```

Ưu điểm của cách này là dễ viết, linh hoạt và dùng được với hầu hết model hội thoại. Tuy nhiên, mô hình vẫn có thể:

- Thêm lời dẫn hoặc code fence quanh JSON.
- Dùng sai tên trường hoặc sai kiểu dữ liệu.
- Trả enum ngoài danh sách.
- Bỏ trường bắt buộc hoặc thêm trường không mong muốn.
- Tạo JSON không hợp lệ khi câu trả lời bị cắt hoặc prompt mâu thuẫn.

Do đó, prompt-only phù hợp với đầu ra dùng để đọc hoặc thử nghiệm nhanh. Nếu backend cần parse, phải dùng parser và validation; không được coi lời nhắc “chỉ trả JSON” là bảo đảm định dạng.

## 3. JSON mode là gì?

JSON mode là chế độ đầu ra do một số API của provider cung cấp. Ứng dụng gửi yêu cầu ở chế độ JSON, provider cấu hình model để trả về nội dung có cú pháp JSON hợp lệ theo hợp đồng của API đó.

Một payload request ở dạng khái niệm có thể giống như sau:

```json
{
  "response_format": {
    "type": "json_object"
  }
}
```

Đây là minh họa cho một dạng API provider, không phải cấu hình Java dùng chung cho mọi Spring AI integration. Tên property, kiểu options và cách bật chế độ JSON phụ thuộc provider, model và phiên bản starter.

JSON mode giúp giảm lỗi cú pháp như dấu phẩy thừa hoặc văn bản giải thích nằm ngoài object. Tuy nhiên, nó thường không định nghĩa một schema cố định. JSON vẫn có thể:

- Thiếu `category` hoặc `priority`.
- Dùng `priority` dưới dạng số thay vì chuỗi.
- Có trường bổ sung mà ứng dụng không biết xử lý.
- Chứa giá trị enum không được nghiệp vụ cho phép.
- Có cú pháp hợp lệ nhưng nội dung sai.

Vì vậy, JSON mode không đồng nghĩa với JSON Schema. Prompt vẫn nên mô tả các trường mong đợi để model hiểu ý nghĩa dữ liệu; backend vẫn phải parse và kiểm tra kết quả.

### 3.1. Khi nào nên dùng JSON mode?

JSON mode hữu ích khi provider hỗ trợ nó và ứng dụng cần JSON có cú pháp hợp lệ nhưng chưa cần schema được cưỡng chế ở tầng API. Ví dụ, một tác vụ nội bộ tạo object linh hoạt với số trường thay đổi, hoặc một bước trung gian mà backend vẫn có logic kiểm tra riêng.

Trước khi bật, cần xác minh model cụ thể có hỗ trợ JSON mode. Một số provider chỉ hỗ trợ trên một số model hoặc endpoint. Một số API còn yêu cầu prompt phải nêu rõ nội dung JSON; nếu không, request có thể bị từ chối hoặc model không tạo được kết quả hữu ích.

## 4. JSON Schema là gì?

JSON Schema là một ngôn ngữ mô tả cấu trúc dữ liệu JSON. Schema có thể định nghĩa:

- Kiểu gốc của kết quả, ví dụ `object`, `array`, `string`, `number` hoặc `boolean`.
- Các trường được phép và kiểu của từng trường.
- Trường bắt buộc qua `required`.
- Tập giá trị cho phép bằng `enum`.
- Giới hạn số, độ dài chuỗi, số phần tử và cấu trúc lồng nhau.
- Có cho phép trường bổ sung hay không bằng `additionalProperties`.

Ví dụ schema cho kết quả phân loại ticket:

```json
{
  "type": "object",
  "properties": {
    "summary": {
      "type": "string"
    },
    "category": {
      "type": "string",
      "enum": ["BILLING", "DELIVERY", "PRODUCT", "OTHER"]
    },
    "priority": {
      "type": "string",
      "enum": ["LOW", "NORMAL", "HIGH"]
    }
  },
  "required": ["summary", "category", "priority"],
  "additionalProperties": false
}
```

Schema này mô tả cấu trúc mà ứng dụng mong muốn. Một số provider có chế độ structured output/JSON Schema native, có thể dùng schema để ràng buộc đầu ra ngay trong quá trình sinh. Mức hỗ trợ có thể chỉ bao gồm một tập con của JSON Schema; cần kiểm tra giới hạn về kiểu dữ liệu, trường lồng nhau, union, optional field, enum và các keyword được hỗ trợ.

JSON Schema kiểm tra cấu trúc. Nó không chứng minh rằng `summary` phản ánh đúng câu hỏi hoặc `priority` là quyết định nghiệp vụ chính xác. Ví dụ, giá trị `priority: "LOW"` hoàn toàn hợp lệ theo schema nhưng có thể sai nếu khách hàng báo mất hàng có giá trị cao.

## 5. So sánh ba phương pháp

| Tiêu chí | Chỉ dẫn định dạng trong prompt | JSON mode | JSON Schema / native structured output |
|---|---|---|---|
| Cách hoạt động | Hướng dẫn mô hình bằng văn bản | Bật chế độ JSON của provider | Gửi schema để provider/model ràng buộc cấu trúc nếu được hỗ trợ |
| Cú pháp JSON hợp lệ | Không bảo đảm | Thường được API bảo đảm trong điều kiện hỗ trợ | Thường được ràng buộc cùng schema |
| Tên và kiểu trường | Chỉ hướng dẫn | Không nhất thiết được ràng buộc | Có thể mô tả rõ trong schema |
| Enum và trường bắt buộc | Chỉ hướng dẫn | Không nhất thiết được ràng buộc | Có thể ràng buộc theo tập schema được hỗ trợ |
| Khả năng tương thích | Rộng | Phụ thuộc provider/model | Phụ thuộc provider/model và tập con schema |
| Validation nghiệp vụ | Ứng dụng phải làm | Ứng dụng phải làm | Ứng dụng vẫn phải làm |

Không có phương pháp nào loại bỏ hoàn toàn việc kiểm tra đầu ra. Chọn mức ràng buộc theo hậu quả nếu dữ liệu sai, năng lực của provider và chi phí tích hợp.

## 6. Dùng StructuredOutputConverter trong Spring AI

Spring AI có abstraction `StructuredOutputConverter<T>` để chuyển văn bản do model tạo thành một kiểu Java. `BeanOutputConverter<T>` có thể tạo chỉ dẫn định dạng từ một lớp Java và parse nội dung phản hồi thành object.

Ví dụ định nghĩa kiểu kết quả:

```java
public record TicketClassification(
    String summary,
    Category category,
    Priority priority
) {
    public enum Category {
        BILLING, DELIVERY, PRODUCT, OTHER
    }

    public enum Priority {
        LOW, NORMAL, HIGH
    }
}
```

Với `ChatClient`, có thể yêu cầu chuyển kết quả trực tiếp thành kiểu Java:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class TicketClassificationService {

    private final ChatClient chatClient;

    public TicketClassificationService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public TicketClassification classify(String customerMessage) {
        return chatClient.prompt()
            .system("""
                Phân loại yêu cầu hỗ trợ khách hàng.
                Viết summary bằng tiếng Việt.
                Chọn category và priority theo các enum trong kiểu kết quả.
                Không tự thêm dữ kiện không có trong yêu cầu.
                """)
            .user(customerMessage)
            .call()
            .entity(TicketClassification.class);
    }
}
```

`.entity(TicketClassification.class)` sử dụng cơ chế structured output conversion để hướng dẫn và chuyển đổi phản hồi thành object. Cơ chế này không nên bị nhầm với việc mọi provider đều đang bật native JSON Schema mode. Tùy converter và integration, định dạng có thể được hướng dẫn qua prompt rồi parse ở phía ứng dụng.

Nếu muốn điều khiển converter trực tiếp, có thể dùng `BeanOutputConverter`:

```java
import org.springframework.ai.converter.BeanOutputConverter;

BeanOutputConverter<TicketClassification> converter =
    new BeanOutputConverter<>(TicketClassification.class);

String formatInstructions = converter.getFormat();

String content = chatClient.prompt()
    .user(user -> user.text("""
        Phân loại yêu cầu sau:
        {customerMessage}

        {formatInstructions}
        """)
        .param("customerMessage", customerMessage)
        .param("formatInstructions", formatInstructions))
    .call()
    .content();

TicketClassification result = converter.convert(content);
```

`getFormat()` cung cấp chỉ dẫn định dạng do converter tạo ra; `convert(...)` parse văn bản thành kiểu Java. Nếu nội dung không phù hợp, quá trình chuyển đổi có thể thất bại. Ứng dụng cần bắt lỗi ở ranh giới service và trả trạng thái phù hợp, không giả định converter sẽ sửa được mọi đầu ra sai.

## 7. JSON Schema native và Spring AI

Khi provider hỗ trợ JSON Schema native, ứng dụng có thể gửi response format hoặc structured output options đặc thù của provider. Trong Spring AI, những tùy chọn này thường được biểu diễn bằng options của integration tương ứng, thay vì một cấu hình Java đồng nhất cho mọi provider.

Ví dụ khái niệm của request schema-constrained:

```json
{
  "response_format": {
    "type": "json_schema",
    "json_schema": {
      "name": "ticket_classification",
      "strict": true,
      "schema": {
        "type": "object",
        "properties": {
          "summary": { "type": "string" },
          "category": {
            "type": "string",
            "enum": ["BILLING", "DELIVERY", "PRODUCT", "OTHER"]
          },
          "priority": {
            "type": "string",
            "enum": ["LOW", "NORMAL", "HIGH"]
          }
        },
        "required": ["summary", "category", "priority"],
        "additionalProperties": false
      }
    }
  }
}
```

Payload này minh họa cấu trúc của một API hỗ trợ JSON Schema response format; không phải mọi provider đều dùng đúng tên trường hoặc cùng cấu trúc. Trong mã Java, hãy sử dụng response-format/options type do starter provider hiện tại cung cấp và kiểm tra tài liệu phiên bản tương ứng. Đừng truyền JSON Schema vào `ChatOptions` chung rồi kỳ vọng mọi adapter hiểu nó giống nhau.

Khi dùng native schema, cần kiểm tra:

1. Model ID có hỗ trợ structured output hay không.
2. Provider hỗ trợ những keyword JSON Schema nào.
3. Có yêu cầu schema strict, tên schema hoặc trường bắt buộc nào không.
4. Cách provider trả về refusal, lỗi schema hoặc nội dung bị giới hạn token.
5. Spring AI version đang dùng có ánh xạ đầy đủ response format của provider hay không.

Native JSON Schema thường phù hợp với luồng backend phụ thuộc mạnh vào cấu trúc, đặc biệt khi sai tên trường hoặc sai kiểu dữ liệu sẽ làm hỏng bước xử lý sau. Dù vậy, nó vẫn không thay thế validation nghiệp vụ.

## 8. Chọn phương pháp theo yêu cầu

| Tình huống | Lựa chọn khởi đầu | Lý do |
|---|---|---|
| Thử nghiệm prompt hoặc tạo JSON để con người đọc | Chỉ dẫn định dạng | Ít cấu hình, dễ thay đổi |
| Cần cú pháp JSON hợp lệ và provider có hỗ trợ | JSON mode | Giảm lỗi cú pháp mà không cần schema đầy đủ |
| Backend parse object có trường, enum và kiểu rõ ràng | JSON Schema native nếu khả dụng | Ràng buộc cấu trúc tốt hơn |
| Muốn chuyển văn bản model thành Java object trong Spring AI | `BeanOutputConverter` hoặc `.entity(Class)` | Tích hợp thuận tiện với kiểu dữ liệu ứng dụng |
| Provider không hỗ trợ JSON mode/schema | Prompt + converter + validation | Giữ khả năng tương thích, nhưng cần xử lý lỗi parse |

Có thể kết hợp các phương pháp. Ví dụ, dùng native JSON Schema để ràng buộc response, `ChatClient.entity(...)` hoặc converter để chuyển thành object, sau đó validate nghiệp vụ ở backend. Cần tránh tạo nhiều schema khác nhau cho cùng một DTO khiến hợp đồng giữa prompt, provider và code bị lệch.

## 9. Validation sau khi parse

Sau khi nhận object, ứng dụng vẫn phải kiểm tra các điều kiện mà schema không thể chứng minh:

- `summary` có phản ánh đúng nội dung yêu cầu không?
- `category` có phù hợp với dữ liệu nguồn và taxonomy của sản phẩm không?
- `priority` có đúng quy tắc xử lý ticket không?
- Có dữ liệu nhạy cảm hoặc nội dung ngoài phạm vi được phép không?
- Kết quả có đủ căn cứ để kích hoạt hành động tiếp theo không?

Ví dụ dùng Bean Validation cho các ràng buộc cơ bản:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record TicketClassification(
    @NotBlank
    @Size(max = 240)
    String summary,
    Category category,
    Priority priority
) {
    public enum Category {
        BILLING, DELIVERY, PRODUCT, OTHER
    }

    public enum Priority {
        LOW, NORMAL, HIGH
    }
}
```

Ứng dụng có thể gọi validator sau khi chuyển đổi. Với record hoặc DTO được tạo bên ngoài Spring MVC, không nên giả định annotation tự chạy; cần gọi Bean Validation API hoặc validate qua một thành phần đã được cấu hình. Kiểm tra quan hệ nghiệp vụ, quyền và nguồn dữ liệu cần được viết riêng.

Không thực thi thanh toán, hủy đơn hoặc thay đổi dữ liệu chỉ vì JSON parse thành công. Đầu ra model vẫn là dữ liệu không đáng tin cậy và phải đi qua cùng kiểm tra quyền, xác nhận và quy tắc nghiệp vụ như dữ liệu đầu vào khác.

## 10. Xử lý lỗi và trường hợp đầu ra không hoàn chỉnh

Các lỗi thường gặp gồm:

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| JSON parse thất bại | Prompt-only không tuân thủ hoặc response bị cắt | Kiểm tra finish reason, giới hạn token và converter; retry có giới hạn nếu phù hợp |
| JSON hợp lệ nhưng thiếu trường | JSON mode không ràng buộc schema | Dùng schema phù hợp và kiểm tra trường bắt buộc |
| Enum không hợp lệ | Chỉ dẫn không rõ hoặc model/provider không hỗ trợ ràng buộc | Dùng enum trong schema và validate sau parse |
| Schema bị provider từ chối | Keyword hoặc cấu trúc không được hỗ trợ | Đối chiếu subset schema, model ID và API version |
| `.entity(...)` ném lỗi chuyển đổi | Văn bản không thể chuyển thành kiểu Java | Ghi nhận lỗi an toàn, kiểm tra nội dung và không sử dụng object một phần |
| Object hợp lệ nhưng sai nghiệp vụ | Schema chỉ ràng buộc cấu trúc | Kiểm tra dữ liệu nguồn và quy tắc nghiệp vụ |

Retry chỉ nên thực hiện có giới hạn và khi lỗi có khả năng khắc phục bằng cách sinh lại. Không retry vô hạn hoặc tự sửa JSON bằng thao tác chuỗi đơn giản như xóa code fence, dấu phẩy hoặc cắt phần văn bản tùy tiện; việc sửa có thể làm thay đổi ý nghĩa dữ liệu. Nếu phải phục hồi, hãy parse theo một quy trình có kiểm soát, ghi nhận rằng kết quả đã được sửa và vẫn chạy validation đầy đủ.

## 11. Bảo mật và ranh giới tin cậy

Schema không phải cơ chế phân quyền. Một JSON object có trường `accountId` hợp lệ không có nghĩa người dùng được phép truy cập tài khoản đó. Backend phải xác thực danh tính và quyền trước khi truy vấn hoặc thực hiện hành động.

Các nguyên tắc cần giữ:

1. Không để model quyết định quyền truy cập hoặc tenant hiện tại.
2. Không thực thi SQL, shell command, URL hoặc tool arguments chỉ vì chúng xuất hiện trong JSON hợp lệ.
3. Chỉ đưa dữ liệu người dùng được phép xem vào prompt.
4. Không yêu cầu model trả API key, token hoặc dữ liệu nhạy cảm không cần thiết.
5. Kiểm tra nội dung và các giá trị trước khi ghi database hoặc kích hoạt workflow.
6. Redact prompt, response và tool result khi ghi log.

JSON mode và JSON Schema có thể giảm lỗi định dạng, nhưng không loại bỏ prompt injection, hallucination hoặc lỗi nghiệp vụ.

## 12. Kiểm thử từng tầng

Nên tách kiểm thử để biết lỗi xuất phát từ đâu:

| Tầng | Nội dung kiểm tra | Cách kiểm thử |
|---|---|---|
| Prompt | Mô hình nhận đúng yêu cầu và schema/hướng dẫn | Unit test prompt builder hoặc template variables |
| JSON mode/schema | Provider chấp nhận response format | Integration test riêng theo model/provider |
| Converter | Văn bản JSON chuyển thành đúng Java type | Unit test với JSON mẫu hợp lệ và không hợp lệ |
| Bean Validation | Trường bắt buộc, độ dài và enum | Unit test validator |
| Nghiệp vụ | Phân loại, quyền và điều kiện hành động | Unit test service với dữ liệu giả |
| Model quality | Nội dung có đúng và bám dữ liệu không | Evaluation trên tập input đại diện, chạy nhiều lần |

Ví dụ test converter độc lập với provider:

```java
import org.junit.jupiter.api.Test;
import org.springframework.ai.converter.BeanOutputConverter;
import static org.assertj.core.api.Assertions.assertThat;

class TicketClassificationConverterTest {

    @Test
    void shouldConvertValidJson() {
        BeanOutputConverter<TicketClassification> converter =
            new BeanOutputConverter<>(TicketClassification.class);

        TicketClassification result = converter.convert("""
            {
              "summary": "Khách hỏi thời gian giao hàng.",
              "category": "DELIVERY",
              "priority": "NORMAL"
            }
            """);

        assertThat(result.category())
            .isEqualTo(TicketClassification.Category.DELIVERY);
        assertThat(result.priority())
            .isEqualTo(TicketClassification.Priority.NORMAL);
    }
}
```

Test này kiểm tra khả năng chuyển đổi JSON mẫu thành kiểu Java. Nó không chứng minh provider thật sẽ luôn tạo JSON đúng hoặc nội dung phân loại chính xác. Integration test và quality evaluation cần được chạy riêng, với model ID và cấu hình được ghi nhận.

## 13. Checklist lựa chọn

- [ ] Xác định đầu ra dùng cho người đọc hay được backend parse.
- [ ] Nếu chỉ cần hướng dẫn định dạng, mô tả rõ cấu trúc và vẫn parse/validate.
- [ ] Nếu cần cú pháp JSON hợp lệ, kiểm tra JSON mode của provider và model.
- [ ] Nếu cần ràng buộc trường, kiểu, enum và required, kiểm tra JSON Schema native.
- [ ] Nếu muốn object Java, chọn converter hoặc `.entity(Class)` và hiểu cơ chế chuyển đổi đang dùng.
- [ ] Xác thực cấu trúc và quy tắc nghiệp vụ sau khi parse.
- [ ] Xử lý refusal, output rỗng, response bị cắt và lỗi converter.
- [ ] Kiểm thử riêng prompt, provider format, converter và nghiệp vụ.
- [ ] Không coi JSON hợp lệ là bằng chứng dữ liệu đúng hoặc được phép thực thi.

JSON mode, JSON Schema và chỉ dẫn định dạng giải quyết các mức vấn đề khác nhau. Prompt mô tả mong muốn; JSON mode tập trung vào cú pháp; JSON Schema ràng buộc cấu trúc theo khả năng của provider; Spring AI converter giúp chuyển kết quả thành kiểu Java. Kết hợp đúng các lớp này và luôn validate ở backend sẽ tạo ra luồng structured output dễ kiểm thử, an toàn và phù hợp với yêu cầu của ứng dụng Spring Boot.
