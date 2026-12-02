# Đánh đổi giữa chất lượng, độ trễ, chi phí và quyền riêng tư

Khi tích hợp mô hình ngôn ngữ lớn (LLM) vào ứng dụng Spring Boot bằng Spring AI, chọn model không chỉ là tìm model trả lời hay nhất. Một model có thể cho kết quả tốt nhưng phản hồi chậm, tiêu tốn nhiều token hoặc yêu cầu gửi dữ liệu ra một dịch vụ bên ngoài. Một model nhỏ hơn có thể rẻ và nhanh hơn nhưng cần prompt rõ ràng, giới hạn phạm vi nhiệm vụ hoặc có bước kiểm tra bổ sung.

Quyết định phù hợp phụ thuộc vào loại công việc, mức độ quan trọng của kết quả, thời gian người dùng có thể chờ, ngân sách vận hành và chính sách dữ liệu của tổ chức. Spring AI cung cấp các API như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse` để ứng dụng làm việc với model; việc chọn provider và cấu hình vận hành vẫn cần được đánh giá theo từng hệ thống.

## 1. Bốn yếu tố cần cân nhắc

### 1.1. Chất lượng câu trả lời

Chất lượng không chỉ là câu trả lời nghe tự nhiên. Cần xác định tiêu chí theo nhiệm vụ cụ thể, chẳng hạn:

- **Độ đúng:** thông tin có chính xác và phù hợp với nguồn dữ liệu được phép sử dụng không?
- **Tuân thủ chỉ dẫn:** model có làm đúng yêu cầu, phạm vi và các ràng buộc trong prompt không?
- **Độ đầy đủ:** câu trả lời có bỏ sót bước, trường dữ liệu hoặc trường hợp biên quan trọng không?
- **Định dạng:** JSON, cấu trúc dữ liệu hoặc nội dung theo schema có hợp lệ không?
- **Ngôn ngữ và ngữ cảnh:** model có hiểu tiếng Việt, thuật ngữ chuyên ngành và ngữ cảnh của ứng dụng không?
- **An toàn:** model có từ chối phù hợp khi cần, tránh tiết lộ dữ liệu và xử lý nội dung không đáng tin cậy đúng cách không?

Model lớn hơn thường có lợi thế với nhiệm vụ phức tạp, nhưng kích thước không bảo đảm chất lượng cho mọi trường hợp. Model chuyên biệt hoặc model nhỏ được cung cấp ngữ cảnh phù hợp có thể làm tốt một tác vụ hẹp. Cần đo bằng dữ liệu đại diện cho ứng dụng thay vì dựa vào bảng xếp hạng tổng quát.

### 1.2. Độ trễ

Độ trễ là thời gian người dùng phải chờ để nhận được kết quả. Với ứng dụng chat, nên phân biệt:

- **Time to first token (TTFT):** thời gian từ lúc gửi yêu cầu đến khi nhận được phần nội dung đầu tiên.
- **Thời gian sinh:** thời gian model tiếp tục tạo các token sau token đầu tiên.
- **Tổng thời gian phản hồi:** thời gian từ lúc ứng dụng bắt đầu xử lý đến khi có kết quả hoàn chỉnh.
- **Độ trễ đầu cuối:** bao gồm cả xác thực, xử lý nghiệp vụ, truy xuất dữ liệu, gọi công cụ, mạng, hàng đợi provider và các lần thử lại.

Độ trễ thực tế không chỉ phụ thuộc model. Prompt dài, lịch sử chat lớn, tài liệu RAG, số lượng công cụ, tải hệ thống, vị trí địa lý của provider và mạng đều có thể làm yêu cầu chậm hơn. Vì thế, đo thời gian trong một lần gọi đơn lẻ chưa đủ để kết luận hiệu năng trong giờ cao điểm.

Streaming có thể cải thiện cảm nhận của người dùng vì nội dung bắt đầu xuất hiện sớm, dù tổng thời gian sinh có thể không giảm. Nếu ứng dụng cần kiểm tra toàn bộ kết quả trước khi hiển thị hoặc thực hiện một giao dịch, streaming cần được thiết kế cùng cơ chế xác nhận và xử lý lỗi.

### 1.3. Chi phí

Chi phí sử dụng model có thể bao gồm:

- Token đầu vào: system prompt, câu hỏi, lịch sử hội thoại, tài liệu truy xuất và mô tả công cụ.
- Token đầu ra: nội dung model sinh ra.
- Chi phí riêng của dữ liệu đa phương thức, prompt cache hoặc tính năng theo provider.
- Chi phí gọi embedding, reranking, tìm kiếm, công cụ bên ngoài và các dịch vụ phụ trợ trong một luồng RAG.
- Hạ tầng tự vận hành: máy chủ, GPU, lưu trữ, mạng, giám sát, cập nhật và nhân lực vận hành.

Đơn giá, cách làm tròn và cách tính token có thể khác theo model và provider. Không nên lấy số token của một model để suy ra chính xác chi phí ở model khác. Khi đánh giá một luồng hoàn chỉnh, hãy tính chi phí trên mỗi tác vụ thành công thay vì chỉ nhìn giá của một lần gọi model.

### 1.4. Quyền riêng tư và quản trị dữ liệu

Quyền riêng tư liên quan đến dữ liệu mà ứng dụng gửi đến model, cách provider xử lý dữ liệu đó và những người hoặc hệ thống có thể truy cập. Trước khi chọn dịch vụ, cần làm rõ:

- Dữ liệu có được dùng để huấn luyện hoặc cải thiện dịch vụ hay không, và có tùy chọn loại trừ nào?
- Provider lưu prompt, câu trả lời và metadata trong bao lâu?
- Dữ liệu được xử lý ở khu vực địa lý nào? Có yêu cầu về nơi lưu trữ hoặc chuyển dữ liệu xuyên biên giới không?
- Ai có thể truy cập dữ liệu, và có nhật ký kiểm toán phù hợp không?
- Dữ liệu có được mã hóa khi truyền và khi lưu trữ không?
- Có cơ chế xóa dữ liệu, kiểm soát quyền truy cập và xử lý sự cố phù hợp không?
- Hợp đồng, điều khoản dịch vụ và cấu hình tài khoản có đáp ứng yêu cầu của tổ chức không?

Không được suy ra chính sách lưu trữ hoặc sử dụng dữ liệu chỉ từ tên provider hay từ việc API có vẻ tương tự nhau. Cần kiểm tra điều khoản và cấu hình thực tế của dịch vụ đang dùng. Với dữ liệu nhạy cảm, quyền riêng tư là điều kiện bắt buộc phải đạt trước khi so sánh giá hoặc tốc độ.

## 2. Các đánh đổi thường gặp

Bốn yếu tố có liên hệ với nhau. Thay đổi prompt, model, provider hoặc kiến trúc có thể cải thiện một mặt nhưng làm tăng chi phí ở mặt khác.

| Quyết định | Lợi ích có thể có | Chi phí hoặc rủi ro cần xem xét |
|---|---|---|
| Dùng model lớn hơn | Xử lý tốt hơn một số tác vụ phức tạp, lập luận nhiều bước hoặc ngữ cảnh khó | Giá, độ trễ và lượng tài nguyên có thể cao hơn |
| Dùng model nhỏ hơn | Phản hồi nhanh và chi phí thấp hơn trong tác vụ hẹp | Có thể cần prompt, kiểm tra hoặc chuyển cấp sang model mạnh hơn |
| Tăng độ dài prompt | Cung cấp thêm chỉ dẫn và ngữ cảnh cần thiết | Tăng token đầu vào, thời gian xử lý và lượng dữ liệu được gửi đi |
| Thêm RAG | Đưa dữ liệu chuyên môn hoặc dữ liệu cập nhật vào ngữ cảnh | Tăng độ trễ, chi phí truy xuất và rủi ro đưa dữ liệu không liên quan vào prompt |
| Bật streaming | Người dùng nhận được phần đầu của câu trả lời sớm | Khó kiểm tra toàn bộ nội dung trước khi hiển thị; cần xử lý hủy và lỗi giữa luồng |
| Dùng provider bên ngoài | Có thể tiếp cận model được quản lý và mở rộng theo nhu cầu | Phụ thuộc mạng, điều khoản dữ liệu, vùng xử lý và tình trạng dịch vụ |
| Tự vận hành model | Kiểm soát tốt hơn hạ tầng và đường đi của dữ liệu | Cần GPU, nhân lực, bảo trì, cập nhật bảo mật và năng lực mở rộng |
| Thêm bước kiểm tra đầu ra | Giảm lỗi định dạng hoặc lỗi nghiệp vụ trước khi sử dụng | Tăng độ trễ và có thể phát sinh thêm lần gọi model hoặc dịch vụ |

Không có lựa chọn tối ưu cho mọi ứng dụng. Mục tiêu là tìm phương án đáp ứng ngưỡng chất lượng và quyền riêng tư, đồng thời giữ độ trễ và chi phí trong giới hạn vận hành.

## 3. Chọn model và provider theo nhiệm vụ

### 3.1. Phân loại yêu cầu

Trước khi chọn model, hãy chia yêu cầu thành các nhóm có đặc điểm tương tự:

| Nhóm tác vụ | Đặc điểm | Hướng đánh giá |
|---|---|---|
| Phân loại, gắn nhãn, trích xuất trường đơn giản | Đầu ra ngắn, quy tắc rõ, số lượng lớn | Ưu tiên độ ổn định, schema hợp lệ, chi phí trên mỗi bản ghi |
| Hỏi đáp theo tài liệu | Phụ thuộc chất lượng truy xuất và độ chính xác theo nguồn | Đo độ liên quan của tài liệu, mức hỗ trợ của câu trả lời và khả năng nêu nguồn |
| Trợ lý hội thoại | Có lịch sử, nhiều lượt và yêu cầu ngôn ngữ tự nhiên | Đo chất lượng tiếng Việt, khả năng giữ ngữ cảnh, TTFT và tổng thời gian |
| Lập luận hoặc tổng hợp phức tạp | Nhiều ràng buộc, nhiều bước và hậu quả sai sót cao | Đo độ đúng theo rubric, độ ổn định qua nhiều lần chạy và chi phí tác vụ thành công |
| Xử lý ảnh, âm thanh hoặc nội dung đa phương thức | Đầu vào có thể lớn và cách tính usage riêng | Kiểm tra hỗ trợ modality, chất lượng trên dữ liệu thật, giới hạn và giá của provider |

Một hệ thống có thể dùng nhiều model theo từng nhóm tác vụ. Ví dụ, model nhỏ xử lý phân loại ban đầu; yêu cầu khó hoặc không đủ tin cậy mới được chuyển đến model mạnh hơn hoặc nhân viên phụ trách.

### 3.2. Đặt điều kiện bắt buộc trước khi chấm điểm

Một số yêu cầu nên được xem là cổng kiểm soát:

1. Provider và vị trí xử lý dữ liệu được phép theo chính sách tổ chức.
2. Điều khoản lưu trữ, sử dụng dữ liệu và quyền truy cập đáp ứng yêu cầu.
3. Model hỗ trợ ngôn ngữ, định dạng, công cụ và phương thức đầu vào mà ứng dụng cần.
4. Có cơ chế xác thực, quản lý khóa, giám sát và xử lý lỗi phù hợp.

Chỉ các phương án qua được các điều kiện này mới nên được đưa vào vòng so sánh chất lượng, độ trễ và chi phí. Một phương án rẻ hoặc nhanh không thể bù cho việc vi phạm chính sách dữ liệu.

### 3.3. So sánh theo Pareto

Giả sử phương án A có chất lượng cao hơn nhưng chậm và đắt hơn phương án B. Nếu B đáp ứng ngưỡng chất lượng cho tác vụ, B có thể là lựa chọn phù hợp. Nếu tác vụ có hậu quả sai sót cao, phần cải thiện chất lượng của A có thể đáng với chi phí bổ sung.

Một phương án bị trội hoàn toàn khi có phương án khác đạt chất lượng bằng hoặc cao hơn, độ trễ bằng hoặc thấp hơn và chi phí bằng hoặc thấp hơn, trong khi cùng đáp ứng điều kiện quyền riêng tư. Những phương án còn lại tạo thành tập lựa chọn Pareto; nhóm sản phẩm chọn điểm phù hợp với mục tiêu và giới hạn của mình.

Không nên gộp mọi thứ thành một điểm số duy nhất ngay từ đầu. Trước tiên hãy áp dụng ngưỡng bắt buộc, sau đó mới dùng trọng số cho các tiêu chí có thể đánh đổi. Cách này giúp không che khuất một rủi ro nghiêm trọng bằng điểm số tốt ở tiêu chí khác.

## 4. Đo lường bằng dữ liệu thực tế

### 4.1. Xây dựng bộ kiểm thử đại diện

Tạo một tập yêu cầu phản ánh cách người dùng thực sự sử dụng ứng dụng. Với sản phẩm tiếng Việt, nên có câu có dấu, cách viết không chuẩn, thuật ngữ ngành, nội dung trộn ngôn ngữ, câu hỏi thiếu thông tin và trường hợp cần từ chối. Với RAG, bao gồm tài liệu đúng, tài liệu mâu thuẫn, tài liệu cũ và câu hỏi không có câu trả lời trong nguồn.

Mỗi trường hợp cần có tiêu chí chấm rõ ràng. Có thể chấm độ đúng, mức đầy đủ, tuân thủ định dạng, khả năng dẫn nguồn và hành vi an toàn. Với tác vụ quan trọng, nên có người đánh giá các mẫu đầu ra thay vì chỉ dùng một phép so khớp chuỗi chính xác.

### 4.2. Đo chất lượng và tính không tất định

LLM có thể trả lời khác nhau giữa các lần chạy, kể cả khi prompt giống nhau. Một lần chạy tốt không chứng minh model luôn đạt chất lượng đó. Hãy chạy lặp lại một số trường hợp, đo tỷ lệ thành công và xem các lỗi thường gặp. Khi so sánh, giữ nguyên bộ dữ liệu, prompt, giới hạn đầu ra và điều kiện gọi; ghi lại model cùng cấu hình sinh.

Các tham số như temperature hoặc top-p có thể ảnh hưởng mức đa dạng đầu ra. Thiết lập ít ngẫu nhiên hơn có thể giúp kết quả ổn định trong một số tác vụ, nhưng không bảo đảm câu trả lời luôn giống hệt nhau giữa các lần gọi hoặc giữa các phiên bản model. Không dùng kiểm thử exact-match làm tiêu chí duy nhất cho câu trả lời tự nhiên.

### 4.3. Đo độ trễ và chi phí

Đo trên nhiều yêu cầu ở các thời điểm khác nhau và báo cáo ít nhất p50 cùng p95. Với trải nghiệm streaming, đo thêm TTFT; với API trả kết quả hoàn chỉnh, đo tổng thời gian phản hồi. Ghi nhận timeout, lỗi provider, số lần thử lại và tỷ lệ yêu cầu bị hủy.

Với chi phí, thu thập usage đầu vào và đầu ra khi provider cung cấp, sau đó áp dụng bảng giá đúng model và thời điểm. Nếu có cache, công cụ, ảnh hoặc âm thanh, phải tính theo quy tắc riêng của provider. Một chỉ số hữu ích là:

```text
Chi phí trên mỗi tác vụ thành công
  = tổng chi phí của các lần gọi và dịch vụ phụ trợ
    / số tác vụ đạt tiêu chí thành công
```

Chỉ số này phản ánh cả trường hợp phải thử lại, chuyển model hoặc dùng bước xác minh bổ sung. Một model có giá mỗi token thấp nhưng thường xuyên tạo câu trả lời sai có thể có tổng chi phí cao hơn.

### 4.4. Đánh giá quyền riêng tư

Lập danh mục dữ liệu đi qua từng thành phần: ứng dụng, bộ truy xuất, log, provider và công cụ bên ngoài. Ghi rõ loại dữ liệu, mục đích, nơi xử lý, thời gian lưu và quyền truy cập. Dùng dữ liệu đã được phép cho kiểm thử; che hoặc thay thế thông tin cá nhân khi không cần dữ liệu thật.

Không đưa API key, mật khẩu, token truy cập hoặc bí mật hệ thống vào prompt. Tránh ghi toàn bộ prompt và câu trả lời vào log nếu chúng có thể chứa dữ liệu cá nhân hoặc thông tin kinh doanh. Log các chỉ số cần thiết như mã yêu cầu, model, thời gian, usage và mã lỗi; bảo vệ quyền truy cập và thời hạn lưu log.

## 5. Áp dụng trong ứng dụng Spring AI

### 5.1. Giữ lớp gọi model tách khỏi nghiệp vụ

`ChatClient` phù hợp để xây dựng prompt và thực hiện lời gọi theo API fluent. `ChatModel` là lớp trừu tượng thấp hơn cho tương tác chat với model. Có thể đặt việc chọn model, ghi nhận số liệu, timeout và xử lý lỗi sau một service riêng để nghiệp vụ không phụ thuộc trực tiếp vào chi tiết của từng provider.

Ví dụ dưới đây đo thời gian và đọc usage metadata sau một lời gọi đồng bộ:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;

public class AssistantService {
    private static final Logger log = LoggerFactory.getLogger(AssistantService.class);

    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        long startedAt = System.nanoTime();

        ChatResponse response = chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();

        long elapsedMs = (System.nanoTime() - startedAt) / 1_000_000;
        var usage = response.getMetadata().getUsage();

        if (usage != null) {
            log.info("modelCallMs={}, promptTokens={}, completionTokens={}, totalTokens={}",
                    elapsedMs,
                    usage.getPromptTokens(),
                    usage.getCompletionTokens(),
                    usage.getTotalTokens());
        } else {
            log.info("modelCallMs={}, usage=unavailable", elapsedMs);
        }

        return response.getResult().getOutput().getText();
    }
}
```

Đoạn mã giả định ứng dụng đã cấu hình provider và `ChatClient.Builder` theo phiên bản Spring AI đang dùng. Tên và khả năng của metadata phụ thuộc phiên bản cùng provider; `usage` có thể không có. Trong ứng dụng thực tế, nên bổ sung mã model, loại tác vụ, mã tương quan và trạng thái thành công vào số liệu quan sát. Không ghi `question` hoặc nội dung phản hồi vào log nếu chưa có lý do nghiệp vụ và biện pháp bảo vệ phù hợp.

Đoạn đo trên thể hiện thời gian của lời gọi trong ứng dụng, không tách riêng thời gian mạng, thời gian hàng đợi hay thời gian sinh tại provider. Muốn phân tích sâu hơn, cần thêm tracing ở các bước truy xuất, tiền xử lý, gọi model và xử lý đầu ra.

### 5.2. Streaming và trải nghiệm người dùng

Với giao diện hội thoại, có thể dùng streaming để phát nội dung theo từng phần:

```java
import reactor.core.publisher.Flux;
import org.springframework.ai.chat.client.ChatClient;

public class StreamingAssistant {
    private final ChatClient chatClient;

    public StreamingAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> streamAnswer(String question) {
        return chatClient.prompt()
                .user(question)
                .stream()
                .content();
    }
}
```

Streaming giúp giao diện hiển thị phần trả lời sớm, nhưng ứng dụng cần xử lý người dùng ngắt kết nối, luồng phát lỗi giữa chừng và việc hoàn tất nội dung. Không nên thực hiện hành động có hậu quả như thanh toán, thay đổi quyền hoặc cập nhật dữ liệu chỉ vì một đoạn văn bản trung gian vừa được phát ra. Với tác vụ cần xác minh, hãy chờ kết quả hoàn chỉnh và kiểm tra trước khi thực hiện hành động.

### 5.3. Quản lý nhiều model hoặc provider

Có thể cấu hình nhiều client hoặc service tương ứng với các model khác nhau, rồi định tuyến theo loại tác vụ. Quy tắc định tuyến nên minh bạch và có thể quan sát, ví dụ:

- Tác vụ phân loại ngắn, rủi ro thấp dùng model tiết kiệm.
- Tác vụ tổng hợp phức tạp dùng model có chất lượng đã được kiểm chứng tốt hơn.
- Yêu cầu chứa dữ liệu nhạy cảm chỉ đi qua model/provider đã được phê duyệt.
- Khi kết quả không đạt schema hoặc mức tin cậy nghiệp vụ, chuyển sang bước xác minh hoặc hàng đợi nhân viên.

Khi chuyển provider, cần kiểm tra lại tokenizer, giới hạn ngữ cảnh, định dạng structured output, tool calling, hỗ trợ streaming, cách tính usage, timeout và chính sách dữ liệu. API trừu tượng của Spring AI giúp thay đổi tích hợp thuận tiện hơn, nhưng không bảo đảm các model có hành vi hoặc tính năng giống nhau.

Fallback cũng cần tuân thủ chính sách dữ liệu. Không tự động gửi lại prompt chứa thông tin nhạy cảm đến một provider dự phòng chưa được phê duyệt chỉ vì provider chính đang lỗi. Nếu không có phương án dự phòng phù hợp, ứng dụng nên trả lỗi có kiểm soát hoặc chuyển yêu cầu sang người phụ trách.

## 6. Giảm chi phí và độ trễ mà vẫn giữ chất lượng

Các biện pháp sau thường có thể cải thiện hiệu quả mà không cần đổi model ngay:

1. **Rút gọn prompt:** bỏ chỉ dẫn trùng lặp, ví dụ không cần thiết và trường dữ liệu không dùng. Giữ lại các ràng buộc ảnh hưởng trực tiếp đến kết quả.
2. **Quản lý lịch sử:** chỉ giữ các lượt còn liên quan, tóm tắt phần cũ và đặt giới hạn theo ngân sách token.
3. **Tối ưu RAG:** truy xuất đoạn liên quan, loại bỏ bản sao, giới hạn số đoạn và chỉ đưa phần cần thiết vào prompt.
4. **Giới hạn đầu ra:** yêu cầu cấu trúc và độ dài phù hợp với nhiệm vụ; tránh sinh giải thích dài khi ứng dụng chỉ cần một nhãn hoặc vài trường.
5. **Dùng cache có chọn lọc:** chỉ cache kết quả khi dữ liệu đầu vào, quyền truy cập và thời hạn hiệu lực cho phép. Không dùng chung cache giữa người dùng nếu có nguy cơ lộ dữ liệu.
6. **Giảm gọi lại:** kiểm tra đầu vào, schema và điều kiện nghiệp vụ trước khi gọi model; thiết kế retry có giới hạn và chỉ thử lại lỗi tạm thời phù hợp.
7. **Định tuyến theo độ khó:** dùng model tiết kiệm cho tác vụ đơn giản, chuyển cấp khi có dấu hiệu không đạt tiêu chí. Theo dõi tỷ lệ chuyển cấp để tránh tiết kiệm giả tạo.
8. **Theo dõi theo nhóm tác vụ:** so sánh p95 latency, chi phí trên tác vụ thành công và tỷ lệ lỗi riêng cho từng nhóm thay vì gộp tất cả.

Mọi tối ưu cần được kiểm thử lại trên bộ dữ liệu đại diện. Một prompt ngắn hơn có thể làm mất ràng buộc quan trọng; cache có thể trả dữ liệu cũ; giới hạn đầu ra quá thấp có thể cắt mất thông tin cần thiết.

## 7. Ví dụ quyết định cho một trợ lý hỗ trợ khách hàng

Giả sử một ứng dụng Spring Boot hỗ trợ nhân viên tra cứu chính sách và soạn câu trả lời cho khách hàng. Hệ thống có ba loại yêu cầu:

- Tra cứu câu hỏi thường gặp từ tài liệu đã được duyệt.
- Tổng hợp nhiều điều khoản hoặc xử lý trường hợp ngoại lệ.
- Xử lý yêu cầu có thông tin cá nhân hoặc dữ liệu giao dịch.

Nhóm phát triển có thể đánh giá các phương án như sau:

| Loại yêu cầu | Phương án cần thử nghiệm | Tiêu chí quyết định |
|---|---|---|
| Câu hỏi thường gặp | Model tiết kiệm kết hợp RAG từ tài liệu đã duyệt | Trả lời có căn cứ, đúng nguồn, TTFT thấp và chi phí phù hợp |
| Trường hợp nhiều điều khoản | Model mạnh hơn kết hợp RAG và bước kiểm tra | Độ đúng, khả năng nêu điểm chưa chắc chắn và tỷ lệ cần nhân viên xác nhận |
| Dữ liệu cá nhân hoặc giao dịch | Chỉ dùng provider hoặc hạ tầng đã được phê duyệt cho loại dữ liệu đó | Đạt yêu cầu quyền riêng tư, phân quyền, lưu trữ và kiểm toán trước khi xét các tiêu chí khác |

Không thể kết luận model nào thắng nếu chưa có dữ liệu kiểm thử và chính sách của tổ chức. Hãy chạy cùng một tập yêu cầu qua các phương án đủ điều kiện, đánh giá đầu ra theo rubric, đo p50/p95 và tính chi phí trên tác vụ thành công. Với các trường hợp liên quan đến tiền, quyền lợi hoặc cam kết với khách hàng, nên có bước xác nhận của nhân viên trước khi gửi câu trả lời hoặc thực hiện thay đổi.

## 8. Danh sách kiểm tra trước khi đưa vào vận hành

- [ ] Đã xác định các nhóm tác vụ và tiêu chí chất lượng tương ứng.
- [ ] Đã kiểm thử với dữ liệu tiếng Việt và tình huống thực tế, gồm cả trường hợp model cần từ chối.
- [ ] Đã đo chất lượng qua nhiều lần chạy, không dựa vào một câu trả lời mẫu.
- [ ] Đã đo TTFT, tổng thời gian, p50, p95, timeout và tỷ lệ lỗi.
- [ ] Đã tính token, chi phí model và chi phí dịch vụ phụ trợ trên mỗi tác vụ thành công.
- [ ] Đã xác minh điều khoản dữ liệu, vùng xử lý, thời gian lưu và quyền truy cập của provider.
- [ ] Đã phân loại dữ liệu, giảm thiểu dữ liệu gửi đi và bảo vệ log.
- [ ] Đã kiểm tra giới hạn, streaming, structured output và khả năng của công cụ trên đúng model/provider.
- [ ] Đã đặt giới hạn retry, timeout, định tuyến và fallback phù hợp với chính sách dữ liệu.
- [ ] Đã có giám sát sau triển khai và quy trình đánh giá lại khi model hoặc provider thay đổi.

## Kết luận

Chọn model cho Spring AI là bài toán cân bằng giữa chất lượng, độ trễ, chi phí và quyền riêng tư theo từng loại tác vụ. Hãy đặt yêu cầu dữ liệu và bảo mật làm điều kiện bắt buộc, sau đó đo chất lượng trên bộ kiểm thử đại diện, theo dõi TTFT cùng p95 latency và tính chi phí trên tác vụ thành công. Spring AI giúp tổ chức lời gọi qua `ChatModel` và `ChatClient`, nhưng mỗi model/provider vẫn có giới hạn, cách tính usage, hành vi và chính sách dữ liệu riêng cần được xác minh trước khi vận hành.
