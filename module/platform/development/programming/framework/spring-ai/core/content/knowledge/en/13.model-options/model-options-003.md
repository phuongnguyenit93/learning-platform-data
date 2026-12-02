# Temperature và mức biến thiên trong quá trình sinh

Temperature là một tham số điều khiển cách mô hình chọn token tiếp theo khi sinh nội dung. Giá trị thấp thường làm phân phối xác suất tập trung hơn vào những token có điểm số cao, vì vậy đầu ra có xu hướng ổn định và ít biến thể hơn. Giá trị cao làm phân phối phẳng hơn, tạo thêm cơ hội cho những token ít có khả năng hơn và thường làm câu trả lời đa dạng hơn.

Trong Spring AI, có thể truyền temperature qua `ChatOptions` hoặc options riêng của provider khi tạo `Prompt` hay gọi `ChatClient`. Tham số này tác động đến quá trình lấy mẫu, không phải thước đo độ chính xác, độ thông minh hay độ dài câu trả lời. Temperature thấp không bảo đảm mô hình luôn đúng hoặc luôn tạo cùng một kết quả; temperature cao cũng không tự động làm câu trả lời sáng tạo và hữu ích hơn.

## 1. Temperature tác động vào quá trình sinh như thế nào?

LLM sinh câu trả lời từng token. Ở mỗi bước, mô hình tính điểm (logit) cho những token có thể xuất hiện tiếp theo. Hệ thống chuyển các điểm này thành phân phối xác suất rồi chọn token theo chiến lược decoding.

Temperature `T` điều chỉnh độ sắc của phân phối trước bước lấy mẫu. Với logit `z_i` của token `i`, một biểu diễn phổ biến là:

\[
p_i = \frac{\exp(z_i/T)}{\sum_j \exp(z_j/T)}
\]

- Khi `T` thấp hơn, chênh lệch giữa các logit được khuếch đại trước softmax. Token có logit cao chiếm xác suất lớn hơn; lựa chọn thường tập trung hơn.
- Khi `T` cao hơn, chênh lệch bị thu hẹp. Những token có điểm thấp hơn nhận thêm xác suất; kết quả có thể đa dạng hơn.
- Khi `T` tiến gần 0, nhiều hệ thống chuyển sang lựa chọn gần như ưu tiên token có xác suất cao nhất. Cách xử lý chính xác ở giá trị 0 là chi tiết triển khai của provider.

Hình minh họa dưới đây dùng ba logit giả định để cho thấy phân phối thay đổi theo temperature. Đây là ví dụ toán học đơn giản, không phải phân phối được đo từ một model cụ thể.

| Token tiếp theo | Logit giả định | T = 0,5 | T = 1,0 | T = 2,0 |
|---|---:|---:|---:|---:|
| A | 2,0 | 0,84 | 0,67 | 0,51 |
| B | 1,0 | 0,11 | 0,24 | 0,31 |
| C | 0,0 | 0,02 | 0,09 | 0,19 |

Ở temperature thấp, token A chiếm phần lớn xác suất. Khi temperature tăng, xác suất dành cho B và C tăng lên. Trong thực tế, mô hình có một tập token rất lớn và phân phối thay đổi sau mỗi token được sinh.

## 2. Temperature thấp, trung bình và cao

Có thể dùng các mức temperature như một điểm bắt đầu để thử nghiệm, nhưng cần tuân theo phạm vi và hành vi mà model/provider hỗ trợ.

| Mức tương đối | Đặc điểm thường gặp | Use case có thể phù hợp |
|---|---|---|
| Thấp | Ít biến thể hơn, thường ưu tiên lựa chọn có xác suất cao | Trích xuất, phân loại, tóm tắt theo tiêu chí, trả lời theo schema |
| Trung bình | Cân bằng giữa tính nhất quán và biến thể | Hỏi đáp tổng quát, giải thích, hỗ trợ người dùng |
| Cao | Nhiều lựa chọn ít phổ biến hơn, đầu ra có thể đa dạng | Brainstorm, gợi ý tiêu đề, viết nhiều cách diễn đạt |

Các nhãn thấp/trung bình/cao chỉ mang tính tương đối. Một giá trị cụ thể có thể tạo hành vi khác nhau giữa các model. Một số model hoặc endpoint không cho phép temperature, chỉ hỗ trợ một khoảng nhất định hoặc áp dụng giá trị mặc định riêng. Không sao chép cùng một con số giữa các provider mà không kiểm tra tài liệu của model đang dùng.

### 2.1. Temperature thấp không đồng nghĩa với độ chính xác cao

Temperature thấp có thể làm mô hình nhất quán hơn trong cách chọn token, nhưng nó không bổ sung kiến thức và không kiểm chứng sự thật. Nếu mô hình không có dữ liệu về chính sách đổi trả của cửa hàng, đặt temperature thấp không giúp nó biết chính sách hiện hành. Nó vẫn có thể đưa ra một câu trả lời sai nhưng diễn đạt rất chắc chắn.

Đối với tác vụ cần độ chính xác, hãy kết hợp temperature phù hợp với dữ liệu có nguồn, truy xuất tài liệu, schema, validation và kiểm tra nghiệp vụ. Nếu câu trả lời dựa trên dữ liệu nội bộ, backend phải truy xuất đúng dữ liệu và đưa phần liên quan vào ngữ cảnh.

### 2.2. Temperature cao không bảo đảm sáng tạo hữu ích

Temperature cao làm tăng cơ hội chọn những token ít phổ biến hơn, nhưng kết quả cũng có thể lặp ý, thiếu mạch lạc hoặc đi xa khỏi dữ kiện. Với tác vụ sáng tạo, cần đánh giá tính mới, mức phù hợp với thương hiệu, sự đa dạng giữa các phương án và việc tuân thủ ràng buộc nội dung.

## 3. Cấu hình temperature bằng ChatOptions

Spring AI cung cấp `ChatOptions` để truyền các tùy chọn chung đến `ChatModel`. Có thể gắn options trực tiếp vào `Prompt`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class ClassificationService {

    private final ChatModel chatModel;

    public ClassificationService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String classify(String message) {
        ChatOptions options = ChatOptions.builder()
            .temperature(0.1)
            .build();

        Prompt prompt = new Prompt(
            List.of(new UserMessage("Phân loại yêu cầu sau: " + message)),
            options
        );

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Trong ví dụ, service dùng temperature thấp làm điểm bắt đầu cho một tác vụ phân loại. Nó vẫn cần kiểm tra đầu vào và xác thực nhãn do model trả về. Nếu provider không hỗ trợ temperature hoặc không chấp nhận giá trị `0.1`, request có thể thất bại hoặc giá trị có thể bị bỏ qua theo cách tích hợp của provider.

Có thể đặt giá trị mặc định ở cấp client bằng `defaultOptions(...)`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.context.annotation.Bean;

@Bean
ChatClient classificationClient(ChatClient.Builder builder) {
    return builder
        .defaultOptions(ChatOptions.builder()
            .temperature(0.1)
            .build())
        .build();
}
```

Giá trị mặc định phù hợp khi các request thuộc cùng use case có yêu cầu tương tự. Nếu một tác vụ cần hành vi khác, có thể chỉ định options riêng cho request thay vì thay đổi cấu hình dùng chung.

## 4. Ghi đè temperature theo từng request bằng ChatClient

`ChatClient` cho phép cấu hình options trên từng lời gọi:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.stereotype.Service;

@Service
public class ContentAssistant {

    private final ChatClient chatClient;

    public ContentAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String createVariants(String productFacts) {
        return chatClient.prompt()
            .system("Tạo các cách diễn đạt đa dạng, không thêm dữ kiện sản phẩm.")
            .user("Viết ba cách giới thiệu ngắn dựa trên dữ liệu: " + productFacts)
            .options(ChatOptions.builder()
                .temperature(0.8)
                .build())
            .call()
            .content();
    }
}
```

Ở đây, request cụ thể dùng temperature cao hơn để khám phá nhiều cách diễn đạt. Tùy chọn request được áp dụng theo cơ chế hợp nhất options của Spring AI và provider. Các trường không được chỉ định có thể tiếp tục dùng mặc định; chi tiết này cần được kiểm tra theo phiên bản và adapter đang dùng.

Không nên cho người dùng cuối tự do truyền bất kỳ temperature nào vào backend. Nếu sản phẩm có thanh điều chỉnh mức sáng tạo, hãy ánh xạ các lựa chọn giao diện như “ổn định”, “cân bằng”, “đa dạng” sang những giá trị đã được kiểm thử và cho phép bởi provider.

## 5. Temperature và các tham số decoding khác

Temperature không phải tham số duy nhất ảnh hưởng đến lựa chọn token. Một số provider còn hỗ trợ top-p, top-k, frequency penalty, presence penalty hoặc stop sequences. Không phải model nào cũng hỗ trợ tất cả các tham số này.

| Tham số | Tác động khái quát | Quan hệ với temperature |
|---|---|---|
| Temperature | Điều chỉnh độ tập trung của phân phối xác suất | Trực tiếp thay đổi mức độ biến thiên của bước lấy mẫu |
| Top-p | Chỉ lấy mẫu từ nhóm token có tổng xác suất tích lũy đạt ngưỡng p | Cắt bớt phần đuôi phân phối trước khi chọn token |
| Top-k | Giới hạn lựa chọn vào k token có điểm cao nhất | Giới hạn tập ứng viên |
| Frequency penalty | Giảm xu hướng lặp token đã xuất hiện theo cách provider định nghĩa | Điều chỉnh khả năng lặp, không thay thế temperature |
| Presence penalty | Điều chỉnh xu hướng đưa chủ đề/token mới vào đầu ra theo cách provider định nghĩa | Tác động đến sự xuất hiện nội dung, không trực tiếp là độ sắc phân phối |
| Max output tokens | Giới hạn số token được sinh | Kiểm soát độ dài tài nguyên, không kiểm soát độ ngẫu nhiên |

Không nên đồng thời thay đổi nhiều tham số khi chưa có baseline. Nếu kết quả khác đi, sẽ khó xác định yếu tố nào tạo ra thay đổi. Hãy giữ cố định các tham số khác và điều chỉnh từng biến trong một thử nghiệm có kiểm soát.

## 6. Temperature bằng 0 có làm kết quả tất định không?

Không thể xem temperature bằng 0 là cam kết rằng mọi lần gọi sẽ trả cùng một chuỗi. Một số provider diễn giải giá trị 0 như cách chọn token có xác suất cao nhất, nhưng kết quả vẫn có thể thay đổi do:

- Model hoặc snapshot model được cập nhật ở phía provider.
- Hệ thống phục vụ phân tán, batching hoặc các thay đổi trong runtime.
- Cách triển khai decoding và xử lý các trường hợp có điểm số gần nhau.
- Prompt, lịch sử hội thoại, dữ liệu truy xuất hoặc thứ tự message thay đổi dù bề ngoài câu hỏi giống nhau.
- Provider không hỗ trợ chính xác cùng một ngữ nghĩa temperature giữa các model.

Vì vậy, hãy coi temperature thấp là cách giảm biến thiên trong một cấu hình cụ thể, không phải cơ chế đảm bảo tái lập tuyệt đối. Nếu cần tái hiện một kết quả để điều tra, hãy ghi nhận model ID/snapshot nếu có, phiên bản prompt, options, thời điểm, provider và dữ liệu đầu vào đã được phép lưu.

## 7. Chọn temperature theo use case

Hãy bắt đầu từ mục tiêu của tác vụ thay vì chọn một giá trị chung cho toàn bộ ứng dụng.

| Use case | Mục tiêu | Cách bắt đầu thử nghiệm |
|---|---|---|
| Phân loại ticket | Nhãn ổn định, dễ kiểm tra | Temperature thấp hoặc mặc định provider nếu model không hỗ trợ |
| Trích xuất trường từ văn bản | Kết quả nhất quán, theo schema | Temperature thấp; kết hợp structured output và validation |
| Tóm tắt tài liệu | Giữ nội dung chính, hạn chế thêm thắt | Thấp đến trung bình; đánh giá độ bao phủ và tính trung thành nguồn |
| Hỏi đáp có RAG | Bám sát tài liệu truy xuất | Thấp đến trung bình; kiểm tra trích dẫn và khả năng từ chối khi thiếu nguồn |
| Brainstorm | Nhiều phương án khác nhau | Trung bình đến cao; đánh giá tính đa dạng và mức phù hợp |
| Viết nội dung tiếp thị | Nhiều cách diễn đạt nhưng vẫn đúng dữ kiện | Trung bình đến cao; kiểm tra thương hiệu và tuyên bố sản phẩm |

Đây là hướng khởi đầu, không phải công thức tối ưu. Một model có thể hoạt động tốt ở mức khác; một số model suy luận có thể không cho phép điều chỉnh temperature hoặc yêu cầu giá trị cố định. Ưu tiên tài liệu của provider và kết quả đánh giá trên dữ liệu đại diện.

## 8. Đánh giá mức biến thiên bằng thử nghiệm lặp

Để biết temperature có phù hợp hay không, hãy chạy cùng một bộ đầu vào nhiều lần với các mức khác nhau trong môi trường kiểm soát. Giữ nguyên model, prompt, dữ liệu, tùy chọn còn lại và phiên bản provider nếu có thể.

Quy trình thử nghiệm:

1. Chuẩn bị tập input đại diện cho use case, gồm cả trường hợp thông thường và biên.
2. Chọn một vài mức temperature mà model hỗ trợ, bao gồm giá trị thấp và mức cao hơn để so sánh.
3. Chạy mỗi input nhiều lần ở mỗi mức; ghi lại cấu hình và kết quả.
4. Đánh giá bằng tiêu chí phù hợp: độ chính xác nhãn, schema hợp lệ, mức bám nguồn, tính đa dạng hoặc mức hữu ích.
5. So sánh tỷ lệ lỗi, độ ổn định và chi phí; chọn mức đáp ứng mục tiêu sản phẩm.

Ví dụ bảng ghi nhận thử nghiệm:

| Input | Temperature | Lần chạy | Kết quả | Đánh giá |
|---|---:|---:|---|---|
| Ticket A | 0,1 | 1 | DELIVERY | Đúng |
| Ticket A | 0,1 | 2 | DELIVERY | Đúng |
| Ticket A | 0,7 | 1 | DELIVERY | Đúng |
| Ticket A | 0,7 | 2 | OTHER | Sai |

Các hàng trên chỉ minh họa cách ghi nhận, không phải số liệu benchmark. Với phân loại, có thể đo accuracy, precision, recall và tỷ lệ kết quả không parse được. Với sáng tạo, có thể đánh giá độ đa dạng, tính liên quan, tính đúng dữ kiện và chấm điểm thủ công theo rubric. Không nên đánh giá độ biến thiên chỉ bằng việc hai chuỗi có giống hệt nhau hay không.

### 8.1. Ghi nhận đủ thông tin để so sánh

Một bản ghi thử nghiệm nên có:

- Provider và model ID/snapshot.
- Phiên bản prompt hoặc template.
- Temperature và mọi decoding option khác.
- Input hoặc mã định danh của input đã được xử lý an toàn.
- Thời điểm, số lần chạy, finish reason và usage nếu provider cung cấp.
- Kết quả đánh giá theo rubric hoặc nhãn chuẩn.

Không lưu secret hoặc dữ liệu cá nhân không cần thiết chỉ để tái hiện thử nghiệm. Nếu dữ liệu đầu vào nhạy cảm, dùng mã định danh, dữ liệu đã ẩn danh hoặc bộ dữ liệu tổng hợp.

## 9. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Temperature không có tác dụng | Provider/model bỏ qua hoặc không hỗ trợ tham số | Kiểm tra model capabilities và request thực tế |
| Request bị từ chối | Giá trị nằm ngoài khoảng cho phép hoặc model có giới hạn riêng | Dùng khoảng hợp lệ theo tài liệu provider |
| Temperature thấp nhưng kết quả vẫn khác | Model/runtime/provider thay đổi hoặc decoding không tất định tuyệt đối | Ghi model snapshot và options; đánh giá qua nhiều lần chạy |
| Temperature cao tạo nội dung thiếu chính xác | Phân phối rộng hơn khiến token ít phổ biến được chọn | Tăng kiểm tra nguồn, ràng buộc dữ liệu và đánh giá đầu ra |
| Câu trả lời bị cắt | Nhầm temperature với giới hạn độ dài hoặc `maxTokens` quá thấp | Điều chỉnh output token limit riêng biệt |
| So sánh hai mức không công bằng | Đồng thời đổi prompt, model hoặc tham số khác | Giữ cố định biến còn lại trong thử nghiệm |

## 10. Nguyên tắc vận hành

- Cấu hình temperature theo use case, không dùng một giá trị tùy tiện cho mọi tác vụ.
- Xác minh model/provider hỗ trợ tham số và khoảng giá trị trước khi gửi request.
- Dùng temperature thấp khi ưu tiên tính nhất quán, nhưng kết hợp nguồn dữ liệu, structured output và validation để tăng độ tin cậy.
- Dùng temperature cao khi cần khám phá nhiều cách diễn đạt, đồng thời đánh giá tính liên quan và độ đúng dữ kiện.
- Không coi temperature bằng 0 là cam kết tất định.
- Giữ cố định các tham số khác khi benchmark và chạy lặp trên bộ dữ liệu đại diện.
- Ghi nhận model, prompt, options và metadata cần thiết để quan sát thay đổi, đồng thời bảo vệ dữ liệu nhạy cảm.

Temperature là một nút điều chỉnh trong quá trình lấy mẫu token. Nó giúp thay đổi mức độ tập trung hay đa dạng của đầu ra, nhưng không thay thế việc thiết kế prompt, cung cấp dữ liệu đúng, kiểm tra kết quả và đánh giá chất lượng. Khi chọn temperature bằng thử nghiệm có kiểm soát cho từng use case, ứng dụng Spring AI có thể cân bằng tốt hơn giữa tính nhất quán và sự đa dạng của câu trả lời.
