# Token, cách tách token và ảnh hưởng của ngôn ngữ đầu vào

Trong ứng dụng Spring Boot tích hợp mô hình ngôn ngữ lớn (LLM) bằng Spring AI, nội dung gửi đến mô hình không được xử lý trực tiếp như một chuỗi ký tự thông thường. Trước khi mô hình tính toán, tokenizer chuyển văn bản thành một dãy **token ID**. Cách chia này ảnh hưởng đến giới hạn ngữ cảnh, chi phí sử dụng, độ trễ và khả năng đưa đủ lịch sử hội thoại vào một yêu cầu.

Hiểu token giúp ta thiết kế prompt, quản lý lịch sử chat và theo dõi mức sử dụng của `ChatModel` hoặc `ChatClient` chính xác hơn. Đặc biệt, số từ trong tiếng Việt không thể dùng để suy ra chính xác số token; kết quả phụ thuộc tokenizer của từng mô hình.

## 1. Token là gì?

Token là đơn vị mà tokenizer dùng để biểu diễn đầu vào cho mô hình. Một token có thể tương ứng với một từ ngắn, một phần của từ, dấu câu, khoảng trắng đi kèm ký tự, hoặc một đoạn byte được mã hóa. Token không nhất thiết trùng với từ trong từ điển hay một ký tự mà con người nhìn thấy.

Tokenizer thường có một bộ từ vựng (vocabulary). Mỗi mục trong bộ từ vựng được ánh xạ tới một số nguyên gọi là **token ID**. Chẳng hạn, một câu được biến thành dãy ID trước khi các lớp embedding và mạng neural xử lý nó. Khi sinh câu trả lời, mô hình dự đoán các token ID tiếp theo; bộ giải mã chuyển chúng trở lại văn bản.

Vì vậy, cần phân biệt các khái niệm sau:

| Khái niệm | Ý nghĩa | Vì sao không thể thay thế cho nhau |
|---|---|---|
| Ký tự | Đơn vị văn bản mà người đọc nhìn thấy, chẳng hạn `a`, `ế` hoặc `?` | Một ký tự có thể chiếm nhiều byte và một token có thể chứa nhiều ký tự |
| Byte | Đơn vị dữ liệu nhị phân, thường dùng để biểu diễn văn bản theo UTF-8 | Số byte phụ thuộc cách mã hóa; nó không phải số token |
| Từ | Đơn vị ngôn ngữ được phân tách theo quy ước của ngôn ngữ | Tokenizer có thể chia một từ thành nhiều token hoặc ghép phần từ với khoảng trắng |
| Token | Đơn vị trong từ vựng của tokenizer | Đây là đơn vị thường được dùng để tính cửa sổ ngữ cảnh và mức sử dụng mô hình |
| Token ID | Số nguyên đại diện cho một token trong một tokenizer cụ thể | ID chỉ có ý nghĩa trong bộ từ vựng tương ứng, không phải mã dùng chung giữa mọi mô hình |

Một prompt chat còn có thể chứa token biểu diễn vai trò, ranh giới thông điệp, chỉ dẫn định dạng hoặc lời gọi công cụ. Do đó, đếm từ trong phần câu hỏi của người dùng thường bỏ sót một phần đầu vào thực tế mà mô hình nhận được.

## 2. Tokenizer tách văn bản như thế nào?

Quy trình cụ thể khác nhau giữa các tokenizer, nhưng có thể hình dung qua các bước phổ biến sau:

1. **Chuẩn bị văn bản:** tokenizer xử lý chuỗi đầu vào theo quy tắc của nó. Một số hệ thống chuẩn hóa Unicode hoặc xử lý khoảng trắng; không nên giả định mọi tokenizer dùng cùng một quy tắc.
2. **Phân đoạn ban đầu:** văn bản có thể được chia theo khoảng trắng, dấu câu, chữ số hoặc các mẫu ký tự.
3. **Tách thành đơn vị con:** thuật toán tìm các đoạn phù hợp với bộ từ vựng. Các mô hình thường dùng phương pháp subword như Byte Pair Encoding (BPE), WordPiece hoặc Unigram, với cách học và chọn đoạn khác nhau.
4. **Ánh xạ sang ID:** mỗi đoạn được tìm thấy trong từ vựng trở thành một token ID. Một số tokenizer có cơ chế dự phòng ở mức byte hoặc ký tự để biểu diễn cả chuỗi hiếm.

### 2.1. Tách từ và tách từ con

Nếu một từ xuất hiện thường xuyên trong dữ liệu huấn luyện, tokenizer có thể lưu cả từ đó thành một token. Một từ hiếm hoặc một tên riêng có thể bị chia thành nhiều mảnh. Các mảnh này không nhất thiết là âm tiết, hình vị hay phần có ý nghĩa độc lập.

Ví dụ dưới đây chỉ minh họa khả năng phân đoạn, **không phải kết quả tokenizer chính xác của một mô hình cụ thể**:

```text
Văn bản:  Spring AI giúp ứng dụng gọi mô hình ngôn ngữ.

Một cách phân đoạn minh họa:
[Spring] [ AI] [ giúp] [ ứng] [ dụng] [ gọi] [ mô hình] [ ngôn ngữ] [.]

Một tokenizer khác có thể chia thành các mảnh nhỏ hơn hoặc ghép các mảnh khác nhau.
```

Với BPE, thuật toán thường bắt đầu từ các đơn vị nhỏ rồi liên tục gộp những cặp xuất hiện phổ biến trong dữ liệu huấn luyện. WordPiece cũng tạo các đơn vị từ con nhưng dùng tiêu chí chọn đơn vị khác. Unigram học một tập các mảnh ứng viên và chọn cách phân đoạn phù hợp theo mô hình xác suất. Không cần tự triển khai các thuật toán này khi gọi Spring AI; điều quan trọng là hiểu rằng bộ từ vựng và thuật toán là thành phần gắn với tokenizer của mô hình.

### 2.2. Khoảng trắng, dấu câu và ký tự đặc biệt

Khoảng trắng có thể được gắn vào token đứng trước hoặc token đứng sau. Vì thế, chuỗi `Spring AI` và `Spring  AI` (hai khoảng trắng) không nhất thiết có cùng cách mã hóa. Dấu câu, xuống dòng, dấu ngoặc, dấu nháy, URL và chuỗi định danh trong mã nguồn cũng có thể tạo ra các ranh giới token riêng.

Các nội dung như JSON, tên hàm, đường dẫn, mã nguồn và schema của công cụ thường có nhiều ký hiệu lặp lại. Chúng có thể tiêu thụ lượng token đáng kể dù số từ tự nhiên ít. Khi gửi yêu cầu có structured output hoặc tool calling, cần tính cả phần định dạng và mô tả công cụ mà provider đưa vào yêu cầu.

## 3. Vì sao ngôn ngữ đầu vào làm thay đổi số token?

Tokenizer được xây dựng từ dữ liệu và mục tiêu cụ thể. Những chuỗi xuất hiện thường xuyên trong dữ liệu huấn luyện thường có cách biểu diễn gọn hơn. Tên riêng, thuật ngữ chuyên ngành, ngôn ngữ ít xuất hiện trong dữ liệu hoặc cách viết lạ có thể bị chia thành nhiều token hơn.

### 3.1. Đặc điểm của tiếng Việt

Tiếng Việt thường viết các âm tiết cách nhau bằng dấu cách, trong khi một từ có thể gồm nhiều âm tiết. Ví dụ, cụm `mô hình ngôn ngữ` có ba nhóm âm tiết nhìn thấy được, nhưng không thể kết luận tokenizer sẽ tạo đúng ba token. Tokenizer có thể giữ nguyên một cụm phổ biến, chia từng âm tiết thành các mảnh, hoặc tách một âm tiết thành nhiều token.

Tiếng Việt cũng sử dụng nhiều dấu thanh và dấu phụ. Các chữ như `a`, `á`, `à`, `ả`, `ã`, `ạ` là những ký tự khác nhau trong văn bản. Cách biểu diễn Unicode có thể dùng một ký tự dựng sẵn hoặc ký tự cơ sở đi kèm dấu kết hợp. Hai chuỗi nhìn giống nhau có thể có dạng Unicode khác nhau; tokenizer và bước chuẩn hóa của nó quyết định chúng được xử lý ra sao.

Không có quy tắc chung rằng tiếng Việt luôn tốn nhiều token hơn tiếng Anh, hoặc ngược lại. Kết quả phụ thuộc model và tokenizer đang dùng, nội dung cụ thể, dấu câu, thuật ngữ, tên riêng và cách viết. Một câu dịch sát nghĩa sang ngôn ngữ khác có thể có số token khác đáng kể dù độ dài nhìn thấy tương đương.

### 3.2. Những yếu tố thường làm số token thay đổi

| Yếu tố đầu vào | Tác động có thể xảy ra | Cách kiểm soát |
|---|---|---|
| Ngôn ngữ và tần suất xuất hiện trong dữ liệu | Từ hoặc cụm ít phổ biến có thể bị chia thành nhiều mảnh | Đo trên đúng mô hình và bộ dữ liệu thực tế |
| Dấu tiếng Việt và dạng Unicode | Chuỗi có dấu hoặc dạng chuẩn hóa khác có thể được phân đoạn khác | Giữ văn bản Unicode nhất quán; kiểm thử dữ liệu thực |
| Tên riêng và thuật ngữ chuyên ngành | Các phần hiếm có thể không nằm nguyên vẹn trong từ vựng | Tạo bảng thuật ngữ rõ ràng, tránh biến thể chính tả tùy tiện |
| Mã nguồn, JSON và URL | Dấu ngoặc, dấu gạch, dấu chấm và định danh có thể tạo nhiều token | Loại bỏ trường thừa; chỉ gửi schema và dữ liệu cần thiết |
| Khoảng trắng và xuống dòng | Thay đổi ranh giới hoặc token chứa khoảng trắng | Dùng định dạng ổn định, tránh khoảng trắng dư |
| Emoji và ký hiệu hiếm | Có thể được mã hóa thành nhiều token | Chỉ dùng khi chúng mang ý nghĩa cần thiết |
| Lịch sử hội thoại và chỉ dẫn hệ thống | Toàn bộ thông điệp được đưa vào prompt đều góp phần vào đầu vào | Giới hạn lịch sử, tóm tắt phần cũ và quản lý template |

### 3.3. Không ước lượng bằng một tỷ lệ cố định

Các quy tắc như “một token bằng một từ” hoặc “một token bằng bốn ký tự” chỉ có thể là ước lượng thô trong một số ngữ cảnh. Chúng không phải công thức đáng tin cậy cho mọi ngôn ngữ, tokenizer hay loại nội dung. Đặc biệt, không nên dùng số từ tách bằng dấu cách để dự đoán chính xác token tiếng Việt.

Nếu cần dự toán chi phí hoặc xác định prompt có vừa cửa sổ ngữ cảnh hay không, hãy dùng tokenizer tương ứng với model khi có thể, hoặc dùng số liệu usage do provider trả về. Khi chuyển provider hay phiên bản model, cần đo lại vì tokenizer, template chat và cách tính usage có thể thay đổi.

## 4. Token ảnh hưởng đến ứng dụng Spring AI ra sao?

Spring AI cung cấp các API như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse` để xây dựng và gửi yêu cầu đến model. Spring AI giúp ứng dụng làm việc với nhiều provider qua một lớp API thống nhất, nhưng không làm cho mọi provider dùng chung tokenizer. Việc tách token và cách tính usage thường do model hoặc provider thực hiện.

### 4.1. Cửa sổ ngữ cảnh

Cửa sổ ngữ cảnh là lượng token tối đa mà một model có thể xử lý trong một yêu cầu, theo giới hạn được công bố cho model đó. Đầu vào thường bao gồm chỉ dẫn hệ thống, lịch sử hội thoại, câu hỏi hiện tại, tài liệu truy xuất, mô tả công cụ và các thành phần định dạng. Phần đầu ra được sinh cũng cần nằm trong giới hạn tổng thể theo quy tắc của model.

Có thể lập ngân sách sơ bộ như sau:

```text
Ngân sách đầu vào khả dụng
  = giới hạn ngữ cảnh
  - ngân sách dành cho câu trả lời
  - chỉ dẫn và cấu trúc thông điệp
  - lịch sử hội thoại
  - tài liệu, schema và mô tả công cụ
```

Đây là cách tư duy để phân bổ ngân sách; giới hạn và cách tính chính xác cần đối chiếu tài liệu của model/provider. Nếu prompt vượt giới hạn, yêu cầu có thể bị từ chối, bị cắt hoặc thất bại tùy cách tích hợp. Không nên đợi đến khi provider báo lỗi mới xử lý.

### 4.2. Chi phí và độ trễ

Nhiều dịch vụ tính phí đầu vào và đầu ra theo token, với đơn giá có thể khác nhau theo model. Một prompt dài làm tăng lượng token đầu vào; câu trả lời dài làm tăng lượng token đầu ra. Một số provider còn có cách tính riêng cho prompt được cache, công cụ hoặc dữ liệu đa phương thức.

Số token cũng có thể ảnh hưởng đến độ trễ vì model phải tiếp nhận và xử lý nhiều đầu vào hơn, sau đó có thể sinh nhiều token hơn. Tuy nhiên, thời gian phản hồi còn phụ thuộc model, tải hệ thống, mạng, cấu hình sinh và provider; không thể suy ra chính xác độ trễ chỉ từ số token.

### 4.3. Lịch sử hội thoại và prompt template

Trong ứng dụng hội thoại, nếu gửi lại toàn bộ lịch sử ở mỗi lượt, số token đầu vào thường tăng theo thời gian. Một template có vẻ ngắn trong mã Java cũng có thể tạo prompt dài khi chèn tài liệu, dữ liệu người dùng hoặc lịch sử vào các biến. Cần đánh giá nội dung cuối cùng được gửi đi, không chỉ nhìn vào chuỗi template ban đầu.

Với ứng dụng hỏi đáp trên tài liệu, số đoạn truy xuất (top-k), độ dài mỗi đoạn và phần trùng lặp ảnh hưởng trực tiếp đến ngân sách token. Tăng số đoạn không phải lúc nào cũng tăng chất lượng; tài liệu dài hoặc ít liên quan có thể chiếm chỗ của câu hỏi và chỉ dẫn quan trọng.

## 5. Theo dõi usage token bằng Spring AI

Sau khi gọi `ChatClient`, ứng dụng có thể đọc metadata từ `ChatResponse` để ghi nhận mức sử dụng mà provider trả về. Ví dụ dưới đây minh họa cách lấy số token của prompt và phần sinh:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class AssistantService {
    private static final Logger log = LoggerFactory.getLogger(AssistantService.class);

    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        ChatResponse response = chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();

        var usage = response.getMetadata().getUsage();
        if (usage != null) {
            log.info("promptTokens={}, completionTokens={}, totalTokens={}",
                    usage.getPromptTokens(),
                    usage.getCompletionTokens(),
                    usage.getTotalTokens());
        } else {
            log.debug("Provider không trả usage metadata cho yêu cầu này");
        }

        return response.getResult().getOutput().getText();
    }
}
```

Đoạn mã giả định ứng dụng đã cấu hình provider và `ChatClient.Builder` theo hướng dẫn của phiên bản Spring AI đang sử dụng. `getUsage()` có thể không có dữ liệu nếu provider hoặc model không cung cấp usage metadata. Hãy kiểm tra kiểu dữ liệu và API cụ thể của phiên bản dependency trong dự án; không tự thay số token ước lượng vào trường usage thực tế.

Các trường thường gặp:

- `promptTokens`: token đầu vào được provider ghi nhận.
- `completionTokens`: token được sinh cho câu trả lời.
- `totalTokens`: tổng token theo cách tính của provider.

Tên trường và chi tiết thống kê có thể khác theo phiên bản hoặc provider. Khi so sánh hai model, hãy ghi kèm tên model, provider và thời điểm đo để tránh coi các số liệu khác hệ thống là hoàn toàn tương đương.

## 6. Thực hành quản lý ngân sách token

Một quy trình thực tế cho ứng dụng Spring AI có thể gồm các bước sau:

1. **Xác định model đích:** ghi rõ provider, model và phiên bản. Tìm giới hạn ngữ cảnh, giới hạn đầu ra và cách tính phí trong tài liệu tương ứng.
2. **Tạo bộ dữ liệu đại diện:** gồm tiếng Việt có dấu, câu tiếng Anh, nội dung trộn ngôn ngữ, tên riêng, thuật ngữ, JSON, mã nguồn và hội thoại dài.
3. **Đo trên yêu cầu thực tế:** gọi model qua `ChatClient`, thu thập usage metadata khi có và so sánh với bộ đếm chính thức của provider nếu cần dự toán trước khi gọi.
4. **Đặt ngân sách:** dành phần token cho câu trả lời, chỉ dẫn, lịch sử và tài liệu truy xuất. Chừa khoảng dự phòng cho template hoặc schema có thể thay đổi.
5. **Giảm nội dung ít giá trị:** loại bỏ lịch sử trùng lặp, giới hạn số đoạn truy xuất, tóm tắt các lượt cũ và chỉ đưa vào những trường dữ liệu cần thiết.
6. **Đo lại khi thay đổi:** thay model, provider, prompt template, công cụ hoặc cấu trúc dữ liệu đều có thể làm số token thay đổi.

Ví dụ, một trợ lý nội bộ có thể gửi chỉ dẫn hệ thống, 8 lượt hội thoại, câu hỏi mới và 4 đoạn tài liệu. Nếu chỉ đếm câu hỏi mới, nhóm phát triển sẽ đánh giá thấp đáng kể lượng token đầu vào. Cần đo cả yêu cầu hoàn chỉnh sau khi ghép các thành phần.

Một số nguyên tắc hữu ích:

- Giữ nguyên dấu tiếng Việt và chính tả của dữ liệu. Không xóa dấu hoặc đổi ngôn ngữ chỉ vì nghĩ rằng cách đó chắc chắn tiết kiệm token; cần đo cả chi phí lẫn chất lượng câu trả lời.
- Giới hạn lịch sử theo ngân sách và mức liên quan. Có thể tóm tắt các lượt cũ, nhưng cần giữ lại quyết định, thực thể và ràng buộc còn hiệu lực.
- Với RAG, chọn đoạn tài liệu liên quan và tránh gửi nhiều bản sao của cùng nội dung.
- Dùng prompt template có cấu trúc ổn định, tránh thêm chỉ dẫn dài bị lặp ở mọi lượt nếu có thể quản lý ở cấp phù hợp.
- Theo dõi phân vị usage và chi phí theo tính năng hoặc loại yêu cầu để phát hiện prompt tăng kích thước bất thường.
- Không ghi toàn bộ prompt hoặc dữ liệu nhạy cảm vào log chỉ để đếm token. Ưu tiên log số liệu usage, mã yêu cầu và thông tin model cần thiết.

## 7. Token trong đầu vào đa phương thức

Với model đa phương thức, đầu vào không chỉ có văn bản. Hình ảnh, âm thanh và video có thể được chuyển thành biểu diễn nội bộ hoặc đơn vị tính riêng theo provider. Một ảnh độ phân giải cao, âm thanh dài hoặc video có nhiều khung hình có thể tiêu thụ ngân sách đáng kể dù phần văn bản đi kèm rất ngắn.

Vì vậy, bộ đếm token văn bản không đủ để dự toán mọi yêu cầu đa phương thức. Khi dùng khả năng đa phương thức qua Spring AI, cần xem tài liệu của model/provider về cách tính dữ liệu ảnh, âm thanh và video, đồng thời theo dõi usage thực tế nếu metadata hỗ trợ.

## 8. Kiểm tra mức hiểu

Giả sử ứng dụng Spring Boot gửi một câu hỏi tiếng Việt đến model, kèm lịch sử chat và ba đoạn tài liệu được truy xuất. Câu hỏi chỉ dài hai dòng nhưng provider báo lượng token đầu vào cao hơn dự kiến.

Khi phân tích, hãy kiểm tra lần lượt:

- Prompt hoàn chỉnh có bao gồm system message, lịch sử, tài liệu, schema hoặc mô tả công cụ nào?
- Các đoạn tiếng Việt, tên riêng và thuật ngữ có bị tokenizer chia thành nhiều mảnh không?
- Có nội dung trùng lặp, khoảng trắng hoặc trường JSON không cần thiết không?
- Số liệu usage đến từ đúng model/provider đang chạy không?
- Nếu thay model, tokenizer và cách tính usage có thay đổi không?

Không thể kết luận nguyên nhân chỉ từ độ dài nhìn thấy của câu hỏi. Hãy đối chiếu nội dung yêu cầu đã tạo, metadata usage và tài liệu của model.

## Kết luận

Token là đơn vị biểu diễn đầu vào và đầu ra mà LLM xử lý. Tokenizer quyết định cách chia văn bản thành các mảnh và ánh xạ chúng thành token ID; vì vậy, số token phụ thuộc ngôn ngữ, cách viết, nội dung và model cụ thể. Với Spring AI, hãy quản lý ngân sách trên toàn bộ prompt, theo dõi usage từ `ChatResponse` khi provider hỗ trợ, và kiểm thử bằng dữ liệu tiếng Việt thực tế trước khi ước lượng chi phí hoặc giới hạn ngữ cảnh.
