# Yêu cầu độ dài, ngôn ngữ và định dạng câu trả lời

Một prompt có thể yêu cầu mô hình trả lời đúng chủ đề nhưng kết quả vẫn khó dùng nếu quá dài, sai ngôn ngữ hoặc không theo định dạng mà ứng dụng mong đợi. Khi thiết kế chỉ dẫn cho Spring AI, cần mô tả rõ ba thuộc tính của đầu ra: **độ dài**, **ngôn ngữ** và **định dạng**. Chúng nên được diễn đạt thành quy tắc cụ thể, có thể kiểm tra, thay vì những từ mơ hồ như “ngắn gọn”, “dễ hiểu” hoặc “trình bày đẹp”.

Trong `SPRING_AI_CORE`, chỉ dẫn thường được đặt trong system message hoặc prompt template, còn yêu cầu cụ thể của người dùng nằm trong user message. Ứng dụng có thể dùng `ChatClient` để ghép các message, giới hạn token đầu ra theo khả năng của provider và chuyển phản hồi thành kiểu dữ liệu có cấu trúc. Tuy vậy, chỉ dẫn bằng ngôn ngữ tự nhiên không phải bộ kiểm tra cứng: ứng dụng vẫn cần xác thực đầu ra trước khi hiển thị hoặc xử lý tiếp.

## 1. Ba thuộc tính cần xác định trước

Trước khi viết prompt, hãy xác định câu trả lời sẽ được dùng như thế nào.

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ yêu cầu rõ ràng |
|---|---|---|
| Độ dài | Người đọc cần bao nhiêu thông tin? Có giới hạn hiển thị hoặc token không? | “Viết 3–5 câu, tối đa 80 từ.” |
| Ngôn ngữ | Dùng ngôn ngữ nào, giọng điệu và thuật ngữ ra sao? | “Trả lời bằng tiếng Việt; giữ nguyên tên API và class Java.” |
| Định dạng | Ai hoặc thành phần nào sẽ đọc kết quả? | “Trả về đúng một JSON object theo schema đã cho, không thêm Markdown.” |

Ba thuộc tính có liên quan. Một câu trả lời JSON có thể bị giới hạn số trường và độ dài từng chuỗi; câu trả lời dành cho người dùng cuối có thể cần tiêu đề và bullet; phần tóm tắt cho giao diện di động có thể cần số câu cố định. Hãy chọn hợp đồng đầu ra dựa trên nơi sử dụng thực tế.

## 2. Yêu cầu độ dài có thể đo được

Các từ “ngắn”, “vừa đủ” hoặc “chi tiết” được hiểu khác nhau tùy mô hình và ngữ cảnh. Hãy chuyển chúng thành tiêu chí quan sát được:

- Số câu: “Tối đa 4 câu.”
- Số từ: “Khoảng 80–120 từ.”
- Số bullet: “Đưa ra đúng 3 gạch đầu dòng.”
- Số mục: “Chỉ gồm các trường `summary`, `status`, `nextStep`.”
- Độ dài trường: “Mỗi giá trị `summary` không quá 200 ký tự.”

Nên dùng một giới hạn chính và chỉ thêm giới hạn phụ khi giao diện hoặc nghiệp vụ cần. Ví dụ, yêu cầu “3–5 câu, tối đa 80 từ” có thể tạo ra ràng buộc hơi chặt với nội dung nhiều thuật ngữ; cần thử trên các đầu vào đại diện để xác nhận mô hình có thể đáp ứng.

### 2.1. Phân biệt từ, ký tự và token

Độ dài văn bản và giới hạn token là hai khái niệm khác nhau:

- **Ký tự** là đơn vị đo chiều dài chuỗi theo cách ứng dụng chọn, có thể tính theo UTF-16 code unit, code point hoặc grapheme.
- **Từ** phụ thuộc quy tắc tách từ của ngôn ngữ. Tiếng Việt có thể có dấu cách giữa các âm tiết trong một từ ghép, vì vậy bộ đếm từ đơn giản theo khoảng trắng không luôn phản ánh số từ theo ngôn ngữ học.
- **Token** là đơn vị mà tokenizer của model sử dụng. Một từ có thể gồm nhiều token; cùng một chuỗi có thể được token hóa khác nhau giữa các model.

Nếu API có giới hạn token đầu ra, hãy cấu hình giới hạn đó qua tùy chọn mà provider hỗ trợ. Đây là giới hạn tài nguyên và số token sinh, không đảm bảo câu trả lời có đúng một số từ hoặc số câu. Ngược lại, yêu cầu “không quá 100 từ” trong prompt là mục tiêu nội dung mà mô hình cố gắng tuân theo, không phải hard limit ở tầng API.

### 2.2. Giới hạn độ dài ở hai tầng

Nên kết hợp hai cơ chế:

1. **Chỉ dẫn nội dung:** yêu cầu mô hình viết trong phạm vi độ dài phù hợp, ví dụ “Tối đa 5 câu, ưu tiên thông tin có ích nhất”.
2. **Giới hạn sinh:** cấu hình `maxTokens` hoặc tùy chọn tương đương của provider để kiểm soát lượng token đầu ra và chi phí.

Nếu đặt giới hạn token quá thấp, câu trả lời có thể bị cắt giữa câu hoặc JSON không hoàn chỉnh. Nếu đặt quá cao, prompt vẫn có thể yêu cầu câu trả lời ngắn nhưng hệ thống không có giới hạn tài nguyên đủ chặt. Hãy đo trên dữ liệu thật và theo dõi lý do kết thúc (finish reason) nếu provider cung cấp.

## 3. Chỉ định ngôn ngữ và cách dùng thuật ngữ

Không nên chỉ viết “trả lời bằng ngôn ngữ phù hợp”. Hãy nêu rõ ngôn ngữ đầu ra và các ngoại lệ cần thiết:

```text
Ngôn ngữ đầu ra: tiếng Việt.
Giọng điệu: rõ ràng, lịch sự, phù hợp với người dùng phổ thông.
Giữ nguyên tên class, method, package, annotation và thông báo lỗi bằng tiếng Anh.
Nếu phải dùng thuật ngữ chuyên môn, giải thích ngắn gọn ở lần xuất hiện đầu tiên.
Không tự dịch tên API hoặc tên trường JSON.
```

Với ứng dụng đa ngôn ngữ, ngôn ngữ có thể là biến theo request. Backend nên kiểm tra giá trị đó theo danh sách được hỗ trợ, thay vì đưa một chuỗi tùy ý vào system message. Ví dụ, ứng dụng có thể cho phép `vi`, `en` và `ja`, rồi ánh xạ mã ngôn ngữ sang tên đầy đủ.

Không nên giả định model luôn tuân theo ngôn ngữ yêu cầu trong mọi tình huống. Nếu câu trả lời có thể chứa nội dung trích dẫn, tên riêng, mã nguồn hoặc dữ liệu do người dùng cung cấp, hãy quy định phần nào được giữ nguyên và phần nào cần diễn giải. Với nội dung đa ngôn ngữ, kiểm thử cả trường hợp đầu vào và tài liệu tham khảo dùng ngôn ngữ khác đầu ra.

## 4. Chọn định dạng đầu ra phù hợp

Định dạng nên được chọn theo nơi tiêu thụ kết quả.

| Định dạng | Phù hợp khi | Chỉ dẫn mẫu |
|---|---|---|
| Văn bản thuần | Hiển thị nhanh trong giao diện đơn giản | “Chỉ trả lời bằng một đoạn văn, không dùng Markdown.” |
| Markdown | Cần tiêu đề, danh sách, bảng hoặc đoạn code cho người đọc | “Dùng một tiêu đề và tối đa 4 bullet; không tạo bảng.” |
| JSON | Kết quả được backend parse hoặc gửi sang dịch vụ khác | “Trả về JSON hợp lệ theo đúng schema; không thêm code fence.” |
| Kiểu dữ liệu Java | Ứng dụng muốn nhận object đã được chuyển đổi | Dùng structured output qua converter hoặc `.entity(...)` |

Chỉ dẫn định dạng cần tránh các yêu cầu mâu thuẫn. Ví dụ, “chỉ trả về JSON” không nên đi cùng “giải thích trước JSON bằng một đoạn văn”. Nếu cần giải thích cho người dùng và dữ liệu cho máy, hãy xác định rõ hai trường trong schema hoặc hai phần riêng theo hợp đồng.

## 5. Viết chỉ dẫn trong system message và user message

System message phù hợp để đặt các quy tắc ổn định của ứng dụng: vai trò, ngôn ngữ mặc định, độ dài, định dạng và các giới hạn. User message truyền nhiệm vụ cụ thể và dữ liệu của request.

Ví dụ với `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductSummaryService {

    private final ChatClient chatClient;

    public ProductSummaryService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String summarize(String productFacts, String language) {
        return chatClient.prompt()
            .system(system -> system.text("""
                Bạn là trợ lý viết nội dung sản phẩm cho cửa hàng.

                Quy tắc đầu ra:
                - Ngôn ngữ: {language}.
                - Độ dài: 3 đến 5 câu, tối đa khoảng 90 từ.
                - Giọng điệu: rõ ràng, thân thiện, không phóng đại.
                - Định dạng: một đoạn văn thuần, không tiêu đề, không bullet.
                - Không thêm thông số hoặc cam kết không có trong dữ kiện.
                """)
                .param("language", language))
            .user(user -> user.text("""
                Hãy viết phần giới thiệu sản phẩm dựa trên dữ kiện sau:
                <product_facts>
                {facts}
                </product_facts>
                """)
                .param("facts", productFacts))
            .call()
            .content();
    }
}
```

Trong ứng dụng thực tế, `language` cần được kiểm tra và ánh xạ từ lựa chọn được hỗ trợ. `productFacts` phải được lấy từ nguồn dữ liệu mà người dùng có quyền xem. Dấu phân cách trong prompt giúp mô hình nhận diện vùng dữ liệu, nhưng không phải cơ chế bảo mật hoặc bảo đảm chống prompt injection.

## 6. Xác định hợp đồng JSON rõ ràng

Khi backend cần đọc kết quả, hãy mô tả schema cụ thể thay vì chỉ yêu cầu “trả về JSON”. Hợp đồng nên nêu:

- Tên trường và kiểu dữ liệu.
- Trường bắt buộc và trường có thể null.
- Giá trị enum được phép.
- Quy tắc về độ dài của chuỗi và số phần tử trong danh sách.
- Cách biểu diễn trường không có dữ liệu.
- Không có trường bổ sung nếu ứng dụng không cho phép.

Ví dụ yêu cầu JSON cho phần tóm tắt yêu cầu hỗ trợ:

```text
Trả về đúng một JSON object với cấu trúc:
{
  "language": "vi",
  "summary": "string",
  "category": "BILLING | DELIVERY | PRODUCT | OTHER",
  "priority": "LOW | NORMAL | HIGH",
  "nextStep": "string"
}

Quy tắc:
- Dùng tiếng Việt trong summary và nextStep.
- summary không quá 240 ký tự.
- nextStep không quá 160 ký tự.
- category và priority chỉ nhận một giá trị trong danh sách.
- Không thêm Markdown, code fence hoặc văn bản ngoài JSON.
- Nếu chưa đủ dữ kiện, chọn OTHER và mô tả thông tin còn thiếu.
```

Mô tả schema giúp tăng khả năng parse được kết quả, nhưng prompt đơn thuần không đảm bảo JSON luôn hợp lệ. Nếu provider hỗ trợ JSON mode hoặc constrained output/schema, nên dùng khả năng đó và vẫn xác thực kết quả ở backend.

## 7. Chuyển structured output thành kiểu Java

Spring AI `ChatClient` hỗ trợ chuyển nội dung mô hình thành một kiểu Java qua `.entity(Class<T>)`. Ví dụ định nghĩa record:

```java
public record SupportSummary(
    String language,
    String summary,
    Category category,
    Priority priority,
    String nextStep
) {
    public enum Category {
        BILLING, DELIVERY, PRODUCT, OTHER
    }

    public enum Priority {
        LOW, NORMAL, HIGH
    }
}
```

Service yêu cầu đầu ra theo kiểu đó:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class SupportClassificationService {

    private final ChatClient chatClient;

    public SupportClassificationService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public SupportSummary classify(String customerMessage) {
        return chatClient.prompt()
            .system("""
                Phân loại yêu cầu hỗ trợ khách hàng.
                Viết summary và nextStep bằng tiếng Việt.
                summary tối đa 240 ký tự; nextStep tối đa 160 ký tự.
                Chỉ chọn enum trong schema được cung cấp.
                Nếu thiếu căn cứ, dùng category OTHER.
                """)
            .user(customerMessage)
            .call()
            .entity(SupportSummary.class);
    }
}
```

Spring AI sử dụng cơ chế structured output conversion để hướng dẫn mô hình và chuyển kết quả thành object. Cơ chế cụ thể phụ thuộc converter, provider và phiên bản thư viện. `.entity(...)` không thay thế validation nghiệp vụ: ứng dụng vẫn cần kiểm tra null, độ dài chuỗi, enum, quan hệ giữa các trường và những điều kiện quan trọng trước khi dùng dữ liệu.

Nếu cần kiểm soát chặt schema, hãy cân nhắc JSON Schema hoặc structured output mà provider hỗ trợ. Kiểm tra tài liệu provider để biết giới hạn về nested object, enum, optional field và các kiểu dữ liệu được hỗ trợ.

## 8. Kết hợp chỉ dẫn với tùy chọn sinh

Chỉ dẫn bằng ngôn ngữ tự nhiên kiểm soát nội dung và cách trình bày. Tùy chọn model kiểm soát một phần hành vi sinh và tài nguyên. Hai lớp này bổ trợ cho nhau:

| Cấu hình | Tác động chính | Không đảm bảo |
|---|---|---|
| Temperature | Mức độ ngẫu nhiên trong lấy mẫu ở provider hỗ trợ | Không đảm bảo câu trả lời đúng hoặc đúng số từ |
| Max output tokens | Giới hạn lượng token đầu ra | Không đảm bảo câu hoàn chỉnh hoặc JSON hợp lệ khi giới hạn quá thấp |
| Stop sequences | Có thể dừng sinh khi gặp chuỗi chỉ định nếu provider hỗ trợ | Không thay thế parser hoặc validation |
| System/user instruction | Hướng dẫn nội dung, ngôn ngữ và định dạng | Không phải bộ kiểm tra cứng |
| Structured output / JSON schema | Ràng buộc cấu trúc đầu ra ở mức provider/converter hỗ trợ | Không đảm bảo nội dung nghiệp vụ đúng |

Không nên dùng temperature để điều khiển độ dài. Muốn giới hạn độ dài, hãy đặt chỉ dẫn rõ và cấu hình giới hạn token phù hợp. Muốn định dạng JSON, hãy dùng schema hoặc JSON mode khi có thể và xác thực sau khi parse.

## 9. Xử lý trường hợp không thể đáp ứng yêu cầu

Một prompt có thể chứa yêu cầu xung đột hoặc dữ liệu không đủ. Ví dụ: yêu cầu giải thích đầy đủ một chính sách phức tạp trong một câu hoặc yêu cầu JSON có trường bắt buộc mà nguồn không có dữ liệu.

Hãy chỉ dẫn cách xử lý trường hợp này:

- Nếu dữ liệu không đủ, nêu rõ thiếu thông tin nào hoặc dùng giá trị trạng thái được quy định trong schema.
- Nếu có nhiều yêu cầu độ dài mâu thuẫn, ưu tiên giới hạn đã định nghĩa cho use case và lược bỏ chi tiết ít quan trọng.
- Nếu không thể tạo định dạng hợp lệ, không tự bịa dữ liệu để lấp trường bắt buộc; trả trạng thái lỗi hoặc yêu cầu làm rõ theo hợp đồng.
- Nếu nội dung vượt giới hạn, tóm tắt các điểm quan trọng nhất và cho biết phần nào bị lược bỏ khi điều đó cần thiết.

Đối với JSON, nên định nghĩa trường `status` hoặc `needsMoreInformation` để biểu diễn trường hợp thiếu dữ kiện, thay vì buộc model điền nội dung suy đoán.

## 10. Kiểm tra đầu ra ở backend

Sau khi nhận câu trả lời, ứng dụng nên xác thực các điều kiện có thể kiểm tra bằng code:

1. Đầu ra có rỗng hoặc null không?
2. Có parse được JSON hoặc chuyển đổi thành kiểu Java không?
3. Các trường bắt buộc có mặt và đúng kiểu không?
4. Chuỗi có vượt giới hạn ký tự hoặc số phần tử có vượt giới hạn không?
5. Enum có thuộc tập giá trị cho phép không?
6. Nội dung có chứa dữ liệu không được phép tiết lộ hoặc chỉ dẫn nguy hiểm không?
7. Kết quả có đủ căn cứ để thực hiện bước nghiệp vụ tiếp theo không?

Ví dụ kiểm tra object sau khi chuyển đổi:

```java
public SupportSummary validate(SupportSummary result) {
    if (result == null) {
        throw new IllegalStateException("Model returned no structured result");
    }

    if (result.summary() == null || result.summary().isBlank()) {
        throw new IllegalStateException("summary must not be blank");
    }

    if (result.summary().length() > 240) {
        throw new IllegalStateException("summary exceeds 240 characters");
    }

    if (result.nextStep() != null && result.nextStep().length() > 160) {
        throw new IllegalStateException("nextStep exceeds 160 characters");
    }

    return result;
}
```

Đây là validation cấu trúc và độ dài, không đánh giá được tính đúng đắn của phân loại. Các quyết định quan trọng vẫn cần kiểm tra theo dữ liệu nghiệp vụ và quyền của người dùng. Nếu đầu ra không hợp lệ, có thể thử sửa định dạng có giới hạn hoặc yêu cầu model tạo lại, nhưng phải có số lần retry tối đa và không lặp vô hạn.

## 11. Kiểm thử độ dài, ngôn ngữ và định dạng

Không nên chỉ kiểm thử một prompt bằng một câu hỏi cố định. Hãy chuẩn bị bộ dữ liệu đại diện gồm câu hỏi ngắn, dài, thiếu thông tin, đa ngôn ngữ, có ký tự đặc biệt và có nội dung dễ làm prompt vượt giới hạn.

| Thuộc tính | Cách kiểm thử |
|---|---|
| Độ dài | Đếm ký tự hoặc từ theo quy tắc của ứng dụng; kiểm tra số bullet, số trường và trường hợp output bị cắt |
| Ngôn ngữ | Xác minh ngôn ngữ chính của nội dung; kiểm tra tên API, mã nguồn và tên riêng được giữ nguyên |
| Định dạng | Parse JSON, kiểm tra schema, kiểm tra Markdown hoặc regex cho hợp đồng văn bản |
| Tính nhất quán | Chạy nhiều lần với cùng input; đo tỷ lệ đáp ứng ràng buộc thay vì đòi chuỗi giống hệt |
| Thiếu dữ liệu | Xác minh model nêu thiếu thông tin hoặc trả trạng thái đã định nghĩa, không tự điền dữ kiện |

Với đầu ra không tất định, đánh giá tỷ lệ đáp ứng và mức độ sai lệch qua nhiều lần chạy. Có thể dùng một bộ đánh giá riêng để xem chất lượng ngôn ngữ, tính hữu ích và mức độ tuân thủ chỉ dẫn. Không dùng duy nhất một phép so sánh chuỗi chính xác làm tiêu chí cho nội dung sinh tự do.

## 12. Mẫu chỉ dẫn có thể tái sử dụng

Một mẫu ngắn có thể được dùng làm điểm bắt đầu cho nhiều use case:

```text
VAI TRÒ
Bạn là trợ lý {role} của ứng dụng.

NGÔN NGỮ
Trả lời bằng {language}. Giữ nguyên tên API, tên class và mã định danh.

ĐỘ DÀI
Viết {minSentences} đến {maxSentences} câu, tối đa {maxWords} từ.
Ưu tiên thông tin quan trọng nhất; không lặp lại câu hỏi.

ĐỊNH DẠNG
{formatInstruction}

NGUỒN VÀ GIỚI HẠN
Chỉ sử dụng dữ liệu được cung cấp. Nếu thiếu căn cứ, nêu rõ điều còn thiếu.
Không tự tạo số liệu, chính sách hoặc cam kết.

YÊU CẦU CỤ THỂ
{task}
```

Khi dùng mẫu này, ứng dụng cần kiểm tra `role`, `language`, các giới hạn và `formatInstruction` theo danh sách được cho phép. Không nên để người dùng cuối tự đặt system instruction hoặc ghi đè các quy tắc bảo mật của ứng dụng.

## 13. Quy trình thiết kế chỉ dẫn đầu ra

1. Xác định người hoặc hệ thống sẽ tiêu thụ kết quả.
2. Chọn định dạng: văn bản thuần, Markdown, JSON hoặc kiểu Java.
3. Quy định ngôn ngữ, giọng điệu và cách xử lý thuật ngữ.
4. Đặt giới hạn độ dài theo đơn vị phù hợp; phân biệt số từ/ký tự với token.
5. Đặt chỉ dẫn ổn định trong system message và nhiệm vụ cụ thể trong user message.
6. Cấu hình giới hạn token và các tùy chọn provider phù hợp.
7. Parse, validate và kiểm tra nghiệp vụ ở backend trước khi sử dụng kết quả.
8. Đánh giá trên bộ dữ liệu đại diện và theo dõi tỷ lệ tuân thủ qua nhiều lần chạy.

Một chỉ dẫn tốt biến mong muốn “câu trả lời dễ dùng” thành hợp đồng đầu ra có thể quan sát và kiểm thử. Spring AI cung cấp cách ghép message, truyền tham số và chuyển đổi structured output; ứng dụng vẫn chịu trách nhiệm xác thực dữ liệu và bảo đảm kết quả đáp ứng yêu cầu của sản phẩm.
