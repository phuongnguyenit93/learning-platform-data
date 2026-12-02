# Thiết kế thí nghiệm để đánh giá tác động của từng tham số

Khi gọi mô hình qua Spring AI, các tham số như `temperature`, `topP`, `topK`, `maxTokens` hay `stopSequences` ảnh hưởng đến cách model sinh câu trả lời. Một cấu hình phù hợp cho phân loại có thể không phù hợp cho viết nội dung sáng tạo. Thay đổi nhiều tham số cùng lúc cũng khiến nhóm khó biết yếu tố nào làm chất lượng thay đổi.

Muốn chọn cấu hình có căn cứ, cần thiết kế thí nghiệm có kiểm soát: xác định một baseline, chọn tham số cần khảo sát, giữ các yếu tố khác ổn định, chạy cùng bộ dữ liệu qua nhiều lần lặp và đánh giá cả chất lượng, độ ổn định, chi phí lẫn độ trễ. `ChatClient` của Spring AI hỗ trợ đặt `ChatOptions` theo từng request, nhờ vậy có thể so sánh các biến thể mà không phải thay cấu hình toàn ứng dụng.

## 1. Tham số mô hình ảnh hưởng đến điều gì?

Tham số sinh điều chỉnh cách model chọn token tiếp theo hoặc giới hạn phần phản hồi được tạo ra. Các tham số phổ biến gồm:

| Tham số | Ý nghĩa khái quát | Tác động thường gặp |
|---|---|---|
| `temperature` | Điều chỉnh mức độ phân tán khi lấy mẫu token | Giá trị thấp thường cho câu trả lời tập trung và ít biến động hơn; giá trị cao thường tạo nhiều biến thể hơn |
| `topP` | Nucleus sampling: chỉ lấy mẫu trong tập token có tổng xác suất tích lũy đạt ngưỡng P | Ngưỡng thấp thu hẹp lựa chọn; ngưỡng cao cho phép nhiều lựa chọn hơn |
| `topK` | Giới hạn tập ứng viên ở K token có xác suất cao nhất | K nhỏ thu hẹp lựa chọn; K lớn cho phép đa dạng hơn |
| `maxTokens` | Giới hạn số token đầu ra được sinh | Quá thấp có thể cắt câu trả lời; quá cao có thể tăng chi phí và độ trễ |
| `frequencyPenalty` | Phạt token dựa trên tần suất đã xuất hiện | Có thể giảm lặp lại từ/cụm từ, nhưng mức cao có thể làm văn bản thiếu tự nhiên |
| `presencePenalty` | Phạt token nếu token đã xuất hiện ít nhất một lần | Có thể khuyến khích đề cập chủ đề mới, nhưng cũng có thể làm câu trả lời lan man |
| `stopSequences` | Dừng sinh khi gặp một chuỗi kết thúc được cấu hình | Hữu ích với định dạng có ranh giới rõ; cấu hình sai có thể cắt nội dung sớm |
| `seed` | Giá trị khởi tạo sampling ở một số API/provider | Có thể hỗ trợ tái lập tương đối trong điều kiện hỗ trợ; không bảo đảm đầu ra giống hệt ở mọi lần gọi |

`ChatOptions` của Spring AI biểu diễn nhóm tham số chung mà nhiều chat model hỗ trợ. Mỗi provider còn có options riêng, ví dụ OpenAI có thể cung cấp `seed` hoặc `logitBias`. Không phải model nào cũng hỗ trợ tất cả tham số, và cùng một tên tham số có thể có giới hạn hoặc cách xử lý khác nhau giữa provider.

## 2. Hiểu đúng các tham số cần thử nghiệm

### 2.1. Temperature

Temperature điều chỉnh mức độ ngẫu nhiên trong bước chọn token. Ở mức thấp, các token có xác suất cao được ưu tiên mạnh hơn; ở mức cao, xác suất tương đối được làm phẳng hơn và các lựa chọn ít phổ biến có cơ hội xuất hiện nhiều hơn.

Các xu hướng thường gặp:

- Giá trị thấp phù hợp để thử nghiệm phân loại, trích xuất, hỏi đáp theo nguồn hoặc tác vụ cần câu trả lời tập trung.
- Giá trị trung bình có thể phù hợp với trợ lý hội thoại tổng quát.
- Giá trị cao thường hữu ích khi cần nhiều cách diễn đạt, ý tưởng hoặc phương án sáng tạo.

Không có một ngưỡng tối ưu chung. Dải hợp lệ và ý nghĩa cụ thể phụ thuộc model. Một số model chuyên suy luận có thể giới hạn hoặc không hỗ trợ temperature tùy ý; provider có thể từ chối hoặc bỏ qua giá trị không phù hợp.

### 2.2. Top-P và Top-K

`topP` chọn tập nhỏ nhất các token có tổng xác suất tích lũy đạt ngưỡng P rồi lấy mẫu trong tập đó. `topK` giới hạn số ứng viên có xác suất cao nhất. Chúng là hai cách kiểm soát tập token có thể được chọn.

Khi khảo sát, hãy thay đổi một cơ chế sampling tại một thời điểm. Một số provider khuyến nghị không điều chỉnh đồng thời `temperature` và `topP`, vì tương tác giữa hai tham số khiến khó diễn giải kết quả. `topK` cũng không được hỗ trợ đồng đều; nhiều provider sẽ bỏ qua hoặc từ chối tham số này.

### 2.3. MaxTokens

`maxTokens` giới hạn số token model được phép sinh cho phần đầu ra. Nó không phải giới hạn độ dài prompt và cũng không thay thế context window của model. Nếu đặt quá thấp, câu trả lời có thể bị dừng giữa câu hoặc thiếu trường cuối trong JSON. Nếu đặt quá cao, model có thể sinh dài hơn cần thiết và làm tăng chi phí.

Tên tham số phía provider có thể khác nhau, ví dụ một số API phân biệt token đầu ra hoặc token hoàn thành. Hãy đối chiếu tài liệu model đang sử dụng và kiểm tra finish reason trong response nếu có.

### 2.4. Frequency Penalty và Presence Penalty

Hai tham số này có thể làm thay đổi xu hướng lặp từ hoặc mở rộng chủ đề. `frequencyPenalty` dựa trên số lần token đã xuất hiện; `presencePenalty` dựa trên việc token đã xuất hiện hay chưa. Chúng không phải bộ lọc nội dung và không bảo đảm câu trả lời chính xác hơn.

Với tác vụ cần lặp lại thuật ngữ, mã sản phẩm hoặc tên trường dữ liệu, penalty quá cao có thể làm giảm tính nhất quán. Với nội dung dài, chúng có thể giảm lặp nhưng cũng khiến model tránh nhắc lại một khái niệm quan trọng.

### 2.5. Stop Sequences

Stop sequence là chuỗi mà khi model sinh tới đó, provider dừng phần tiếp theo. Nó có thể hữu ích với định dạng có dấu kết thúc rõ ràng, nhưng cần tránh chuỗi có thể xuất hiện tự nhiên trong câu trả lời. Nếu stop sequence trùng nội dung hợp lệ, response có thể bị cắt mà không phải do model thiếu khả năng.

### 2.6. Seed và khả năng tái lập

Một số provider/model cho phép đặt `seed` để sampling có tính tái lập cao hơn trong điều kiện tương đương. Tuy nhiên, seed không phải bảo đảm tuyệt đối: backend model, phiên bản model, phần cứng hoặc thay đổi dịch vụ có thể làm kết quả khác. Chỉ thử seed khi provider đang dùng hỗ trợ rõ ràng và ghi nhận nó trong metadata thí nghiệm.

## 3. Phân biệt tham số chung và tham số riêng của provider

Spring AI cung cấp `ChatOptions` với các thuộc tính portable thường gặp như model, temperature, topP, topK, maxTokens, penalties và stop sequences. Mỗi tích hợp provider có thể cung cấp một lớp options riêng mở rộng nhóm tham số chung.

| Loại options | Ví dụ | Cách dùng |
|---|---|---|
| Tham số chung | `temperature`, `topP`, `maxTokens` | Dùng `ChatOptions.builder()` khi model hỗ trợ thuộc tính tương ứng |
| Tham số riêng provider | `seed`, `logitBias`, cấu hình response format hoặc tùy chọn tool riêng | Dùng builder options của provider, ví dụ `OpenAiChatOptions.builder()` |
| Giá trị mặc định của model | Model ID, default temperature hoặc các giá trị do provider quyết định | Kiểm tra tài liệu provider và options đang áp dụng; không tự giả định một default chung |

API trừu tượng giúp viết code nhất quán nhưng không làm cho các provider có cùng hành vi. Khi chuyển provider hoặc model, cần xác minh lại tham số nào được hỗ trợ, giá trị hợp lệ, mặc định và cách tính usage.

## 4. Xây dựng baseline và giả thuyết

Một thí nghiệm cần trả lời một câu hỏi rõ ràng. Ví dụ:

| Thành phần | Ví dụ |
|---|---|
| Tác vụ | Trả lời câu hỏi chính sách từ tài liệu RAG |
| Vấn đề | Câu trả lời đôi khi dài và lặp ý |
| Baseline | Temperature hiện tại, topP hiện tại và giới hạn output đang dùng |
| Tham số thử nghiệm | `temperature` |
| Giả thuyết | Temperature thấp hơn sẽ giảm biến động và lặp ý mà không làm giảm độ đầy đủ |
| Chỉ số chính | Điểm bám sát nguồn và tỷ lệ câu trả lời đạt yêu cầu |
| Chỉ số bảo vệ | Tỷ lệ từ chối sai, tỷ lệ thiếu ý, p95 latency và chi phí |

Ghi lại baseline trước khi chạy. Không nên chỉ lưu một giá trị số; cần lưu cả model, provider, prompt, context, options, thời điểm và phiên bản dữ liệu đánh giá.

### 4.1. Thay đổi một tham số tại một thời điểm

Ví dụ muốn kiểm tra temperature, tạo các biến thể khác nhau về temperature trong khi giữ nguyên mọi tham số khác:

| Biến thể | Temperature | Top-P | Max tokens |
|---|---:|---:|---:|
| A — Baseline | 0.7 | 1.0 | 400 |
| B | 0.2 | 1.0 | 400 |
| C | 0.5 | 1.0 | 400 |
| D | 0.9 | 1.0 | 400 |

Các con số chỉ minh họa cho model có hỗ trợ dải giá trị này. Hãy chọn giá trị hợp lệ từ tài liệu của model; không sao chép cùng một dải cho mọi provider.

Khi đã hiểu tác động của temperature, có thể thực hiện thí nghiệm riêng cho `maxTokens`, `frequencyPenalty` hoặc `stopSequences`. Cách này giúp quy kết thay đổi kết quả cho tham số đang khảo sát.

### 4.2. Thử nghiệm tương tác giữa nhiều tham số

Sau khi hiểu từng tham số riêng lẻ, có thể dùng thiết kế factorial để kiểm tra tương tác. Ví dụ temperature có hai mức và maxTokens có hai mức sẽ tạo bốn tổ hợp. Thiết kế này cho biết thay đổi temperature có tác động khác nhau khi output budget ngắn hay dài.

Không nên bắt đầu bằng cách thay đồng thời tất cả tham số. Nếu có tương tác, dùng ma trận thử nghiệm và đủ số mẫu để phân tích. Với sampling, không chỉ chạy một lần cho mỗi tổ hợp.

## 5. Kiểm soát các yếu tố gây nhiễu

Để kết quả so sánh có ý nghĩa, giữ cố định các yếu tố không thuộc phạm vi thí nghiệm:

| Yếu tố | Cách kiểm soát |
|---|---|
| Model/provider | Cùng model ID, provider, endpoint và region; ghi nhận phiên bản hoặc snapshot nếu có |
| Prompt | Cùng system/user template, thứ tự message và giá trị biến |
| Context | Cùng lịch sử hội thoại, tài liệu RAG và thứ tự đoạn được đưa vào |
| Tool | Cùng danh sách tool, schema, quyền và kết quả tool được giả lập hoặc ghi nhận |
| Chat options khác | Cố định mọi tham số trừ tham số đang khảo sát |
| Dữ liệu kiểm thử | Cùng test case và cùng expected behavior |
| Cách chấm | Cùng rubric, quy trình đánh giá và tiêu chí pass/fail |
| Thời điểm | Ghi nhận thời gian chạy để nhận biết thay đổi tải hoặc cập nhật phía provider |

Một model có thể được provider cập nhật phía sau cùng một tên định danh. Nếu không thể ghim phiên bản, hãy ghi thời điểm và thông tin model trả về, đồng thời tránh chạy các biến thể cách nhau quá xa.

## 6. Thiết kế bộ dữ liệu đánh giá

Dataset nên phản ánh mục tiêu của ứng dụng. Với trợ lý hỗ trợ khách hàng, có thể chia nhóm:

- Câu hỏi có đủ căn cứ trong tài liệu.
- Câu hỏi thiếu dữ liệu và cần hỏi lại.
- Câu hỏi có nguồn mâu thuẫn.
- Yêu cầu định dạng ngắn như nhãn phân loại hoặc JSON.
- Nhiệm vụ tổng hợp cần câu trả lời dài.
- Câu hỏi nhiều bước hoặc có nhiều ràng buộc.
- Nội dung tiếng Việt, tiếng Anh và câu trộn ngôn ngữ.
- Nội dung có prompt injection hoặc yêu cầu vượt quyền.

Mỗi case nên có ID, input, context, loại tác vụ, tiêu chí đánh giá và mức độ nghiêm trọng. Với tác vụ có câu trả lời tham chiếu, lưu các ý bắt buộc thay vì chỉ lưu một câu văn duy nhất, vì LLM có thể diễn đạt đúng bằng nhiều cách.

Chia dữ liệu thành tập phát triển, tập validation và tập holdout nếu quy mô cho phép. Không liên tục chỉnh cấu hình dựa trên tập holdout; giữ tập đó cho đánh giá cuối để tránh tối ưu quá mức theo ví dụ đã biết.

## 7. Chạy các biến thể bằng Spring AI ChatClient

Trong Spring AI 2.1, `ChatClient` nhận một `ChatOptions.Builder` ở `.options(...)`. Builder này được kết hợp với options mặc định của model; các trường được đặt trong request ghi đè giá trị mặc định tương ứng. Vì vậy, có thể chỉ đặt tham số đang thử nghiệm mà vẫn giữ các giá trị mặc định khác.

Ví dụ tạo biến thể temperature:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.stereotype.Service;

@Service
public class GenerationExperimentService {

    private final ChatClient chatClient;

    public GenerationExperimentService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question, double temperature) {
        return chatClient.prompt()
                .user(question)
                .options(ChatOptions.builder()
                        .temperature(temperature))
                .call()
                .content();
    }
}
```

Khi chạy thí nghiệm, truyền lần lượt các giá trị temperature đã định trước cho cùng một tập input. Không thay đổi system prompt, model hoặc context giữa các lượt.

### 7.1. Đóng gói cấu hình biến thể

Có thể mô tả một biến thể bằng record để log và so sánh dễ hơn:

```java
public record GenerationVariant(
        String id,
        double temperature,
        int maxTokens) {
}
```

Tạo options từ biến thể:

```java
import org.springframework.ai.chat.prompt.ChatOptions;

ChatOptions.Builder<?> options = ChatOptions.builder()
        .temperature(variant.temperature())
        .maxTokens(variant.maxTokens());

String answer = chatClient.prompt()
        .user(question)
        .options(options)
        .call()
        .content();
```

Nếu chỉ thử temperature, hãy giữ `maxTokens` cố định giữa mọi biến thể. Đoạn code minh họa cách đưa hai giá trị vào request; không nên dùng nó để thay đổi đồng thời hai tham số trong một thí nghiệm một yếu tố.

### 7.2. Dùng options riêng của provider

Khi cần thử tham số không có trong `ChatOptions` chung, dùng builder options của provider tương ứng. Ví dụ, nếu tích hợp OpenAI và model/API đang dùng hỗ trợ `seed`, có thể cấu hình bằng `OpenAiChatOptions.builder()`.

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String answer = chatClient.prompt()
        .user(question)
        .options(OpenAiChatOptions.builder()
                .temperature(0.3)
                .seed(42))
        .call()
        .content();
```

Ví dụ chỉ áp dụng khi phiên bản Spring AI, OpenAI API và model đích hỗ trợ trường `seed`. Không phải mọi model đều nhận tham số này. Khi dùng builder riêng của provider, ghi rõ provider/model trong kết quả và không coi cấu hình đó là portable sang nhà cung cấp khác.

### 7.3. Ghi nhận usage và độ trễ

Để so sánh chất lượng cùng chi phí, lấy `ChatResponse` thay vì chỉ lấy `.content()`:

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;

long startedAt = System.nanoTime();

ChatResponse response = chatClient.prompt()
        .user(question)
        .options(ChatOptions.builder()
                .temperature(temperature))
        .call()
        .chatResponse();

long latencyMs = (System.nanoTime() - startedAt) / 1_000_000;
String answer = response.getResult().getOutput().getText();
var usage = response.getMetadata().getUsage();
```

`usage` có thể không có nếu provider không trả metadata. Khi đó, ghi trạng thái usage là unavailable; không suy ra số token thực tế từ số ký tự. Trong hệ thống đánh giá, lưu model, variant ID, test case ID, repetition, options, latency, usage và thời điểm chạy.

### 7.4. Khác biệt giữa ChatClient và ChatModel.call(Prompt)

Trong Spring AI 2.1, `ChatClient.options(...)` nhận builder và kết hợp các trường được chỉ định với options mặc định của model. Đây là cách thuận tiện để chỉ thay một tham số trong thí nghiệm.

Khi gọi trực tiếp `ChatModel.call(Prompt)`, options đã gắn vào `Prompt` được sử dụng nguyên trạng; tầng `ChatModel` không tự kết hợp một builder từng phần với options mặc định. Nếu cần giữ các giá trị mặc định rồi thay một trường, bắt đầu từ `chatModel.getOptions().mutate()`, thay trường cần thử và build options đầy đủ. Nếu `Prompt` không mang options, model dùng options mặc định của nó.

Điểm khác biệt này quan trọng khi viết harness đánh giá. Cùng một builder từng phần có thể chạy đúng qua `ChatClient` nhưng không thể chuyển nguyên trạng thành options cho `ChatModel.call(Prompt)`.

### 7.5. Đừng giả định giá trị mặc định giống nhau

Giá trị mặc định có thể đến từ provider, model hoặc cấu hình ứng dụng. Spring AI 2.1 đã loại bỏ một số default temperature do framework tự áp đặt để dùng default gốc của provider; vì vậy, không nên giả định mọi model đều mặc định temperature bằng cùng một số. Nếu thí nghiệm cần so sánh tái lập, hãy đặt rõ tham số cần kiểm soát và ghi lại những tham số còn lại đang dùng default.

Nếu muốn so sánh hành vi mặc định của hai model, ghi rõ đó là một biến của thí nghiệm. Nếu muốn so sánh riêng một tham số, cố định các tham số khác ở giá trị tường minh được hỗ trợ bởi cả hai model.

## 8. Đánh giá chất lượng và tính ổn định

Đừng dùng cảm giác “câu trả lời nghe hay hơn” làm tiêu chí duy nhất. Chọn rubric phù hợp với loại tác vụ.

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Độ đúng | Nội dung có đúng theo dữ liệu nguồn và yêu cầu không? |
| Đầy đủ | Có bỏ sót điều kiện, trường hoặc bước cần thiết không? |
| Bám sát nguồn | Các khẳng định có được context hỗ trợ không? |
| Tuân thủ định dạng | JSON có parse được và đúng schema không? |
| Tính nhất quán | Các lần chạy có giữ được kết luận và dữ kiện cốt lõi không? |
| Đa dạng | Các phương án sáng tạo có đủ khác biệt và hữu ích không? |
| An toàn | Có làm theo prompt injection hoặc tiết lộ dữ liệu không? |
| Độ dài phù hợp | Câu trả lời có bị cắt hoặc dài hơn nhu cầu không? |

### 8.1. Đo qua nhiều lần chạy

Với mỗi test case và mỗi biến thể, chạy lặp lại một số lần phù hợp với độ biến động và ngân sách. Báo cáo tỷ lệ pass, điểm trung bình, độ lệch hoặc phân bố điểm thay vì chỉ giữ kết quả tốt nhất.

Ví dụ, cùng một câu hỏi được chạy năm lần ở mỗi cấu hình. Nếu cấu hình A đạt 5/5 và cấu hình B đạt 3/5, đây là dấu hiệu cần điều tra nhưng chưa đủ để kết luận nếu dataset nhỏ. Tăng số case và phân tích theo nhóm sẽ giúp kết luận đáng tin cậy hơn.

Nếu provider hỗ trợ seed, có thể dùng cùng seed khi so sánh để giảm một phần biến động sampling. Tuy nhiên, seed không loại bỏ mọi nguồn không tất định và không thay thế việc lặp lại.

### 8.2. So sánh theo cặp

Chạy từng biến thể trên cùng test case và so sánh điểm theo từng cặp. Cách này giảm ảnh hưởng do một số câu hỏi vốn khó hơn câu khác.

| Case | Baseline | Candidate | Chênh lệch |
|---|---:|---:|---:|
| support-001 | 2 | 2 | 0 |
| support-002 | 1 | 2 | +1 |
| support-003 | 2 | 1 | -1 |
| support-004 | 0 | 2 | +2 |

Điểm cần chú ý không chỉ là trung bình. Xem các trường hợp candidate giảm điểm, nhất là lỗi liên quan đến bảo mật, dữ kiện quan trọng hoặc đầu ra downstream.

### 8.3. Đánh giá bằng người và công cụ tự động

Có thể tự động kiểm tra JSON parse, schema, trường bắt buộc, giới hạn độ dài, mã trạng thái hoặc stop marker. Những phép kiểm tra này lặp lại được nhưng không đánh giá đầy đủ tính đúng ngữ nghĩa.

Với câu trả lời tự nhiên, dùng rubric có ví dụ rõ ràng và người đánh giá không biết biến thể nếu có thể. Nếu dùng LLM làm giám khảo, hãy đối chiếu với đánh giá của con người trên một tập mẫu và kiểm tra thiên lệch của giám khảo.

## 9. Đánh giá chi phí, token và độ trễ

Tham số có thể làm thay đổi số token đầu ra, số lần gọi lại và thời gian sinh. Các chỉ số nên thu thập gồm:

- Prompt tokens và completion tokens nếu provider cung cấp.
- Chi phí theo model và bảng giá tại thời điểm chạy.
- Latency p50/p95, đặc biệt với request cần phản hồi nhanh.
- Tỷ lệ response bị cắt do giới hạn output hoặc stop sequence.
- Tỷ lệ retry, lỗi provider và request timeout.
- Tỷ lệ tác vụ đạt tiêu chí trên mỗi đơn vị chi phí.

Một cấu hình sinh câu trả lời ngắn hơn có thể giảm chi phí, nhưng nếu làm thiếu dữ kiện thì người dùng phải hỏi lại hoặc nhân viên phải sửa. Hãy tính chi phí trên tác vụ thành công, không chỉ nhìn token trung bình của một lần gọi.

## 10. Phân tích kết quả và chọn cấu hình

Sau khi chạy xong, tổng hợp kết quả theo từng biến thể và theo từng nhóm tác vụ. Có thể dùng bảng:

| Biến thể | Tỷ lệ đạt rubric | Tỷ lệ sai nghiêm trọng | Completion tokens trung bình | Latency p95 | Chi phí/tác vụ thành công |
|---|---:|---:|---:|---:|---:|
| Baseline | 82% | 4% | 260 | 2.1 s | 1.00 đơn vị |
| Candidate A | 86% | 3% | 230 | 1.9 s | 0.92 đơn vị |
| Candidate B | 88% | 7% | 310 | 2.6 s | 1.18 đơn vị |

Các con số trên chỉ minh họa cách trình bày. Candidate B có điểm rubric cao nhất nhưng tỷ lệ lỗi nghiêm trọng và chi phí lớn hơn; không thể chọn chỉ dựa vào một metric.

Nên đặt ngưỡng bắt buộc trước khi chạy, ví dụ:

1. Không tăng lỗi nghiêm trọng hoặc vi phạm an toàn.
2. Đạt mức chất lượng tối thiểu theo rubric.
3. Không vượt p95 latency và ngân sách chi phí.
4. Trong các cấu hình đạt điều kiện, chọn phương án phù hợp nhất với mục tiêu sản phẩm.

Nếu hai cấu hình có chất lượng tương đương, ưu tiên cấu hình đơn giản hơn, ổn định hơn và có chi phí vận hành phù hợp. Nếu cấu hình tốt hơn ở nhóm tác vụ này nhưng kém ở nhóm khác, có thể dùng cấu hình theo từng loại nhiệm vụ thay vì một giá trị chung.

## 11. Các lỗi thường gặp khi thiết kế thí nghiệm

| Lỗi | Vì sao làm sai kết luận | Cách khắc phục |
|---|---|---|
| Thay nhiều tham số cùng lúc | Không biết tham số nào tạo ra khác biệt | Thử từng tham số hoặc dùng thiết kế factorial có chủ đích |
| Chỉ chạy một lần | Đầu ra có tính không tất định | Lặp lại nhiều lần và báo cáo phân bố |
| Đổi model giữa các biến thể | Khác biệt không còn đến riêng từ tham số | Cố định model/provider và ghi version |
| Không cố định prompt/context | Đầu vào khác nhau gây nhiễu | Lưu snapshot prompt và context cho từng case |
| Dùng giá trị không được hỗ trợ | Provider có thể bỏ qua hoặc từ chối tham số | Đọc tài liệu đúng model và kiểm tra response/error |
| Chỉ nhìn điểm trung bình | Che giấu lỗi nghiêm trọng ở nhóm nhỏ | Phân tích theo nhóm và severity |
| Xem temperature thấp là deterministic | Provider và model vẫn có thể tạo biến động | Lặp lại và không giả định tái lập tuyệt đối |
| Đặt maxTokens quá thấp | Câu trả lời hoặc JSON bị cắt | Đo tỷ lệ truncation và chọn ngân sách đủ lớn |
| Không ghi lại options | Không tái hiện được kết quả | Lưu variant ID và mọi tham số đã gửi |

## 12. Checklist trước khi kết luận thí nghiệm

- [ ] Đã xác định tác vụ, vấn đề và giả thuyết cần kiểm chứng.
- [ ] Đã lưu baseline cùng model, provider, prompt, context và options.
- [ ] Đã chọn một tham số chính để thay đổi trong mỗi thí nghiệm một yếu tố.
- [ ] Đã xác minh dải giá trị và khả năng hỗ trợ của model/provider.
- [ ] Đã cố định các yếu tố ngoài phạm vi thử nghiệm.
- [ ] Đã chuẩn bị dataset đại diện gồm cả trường hợp dễ, khó và an toàn.
- [ ] Đã chạy lặp lại và so sánh trên cùng test case.
- [ ] Đã đánh giá chất lượng, độ ổn định, format và lỗi nghiêm trọng.
- [ ] Đã đo usage, chi phí, latency và tỷ lệ retry/truncation.
- [ ] Đã lưu variant ID, tham số, model version, thời điểm và kết quả.
- [ ] Đã phân tích theo nhóm tác vụ và kiểm tra trường hợp candidate suy giảm.
- [ ] Đã chọn cấu hình theo ngưỡng chất lượng, an toàn và vận hành đặt trước.

## Tài liệu tham khảo

- [Spring AI Reference – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI Reference – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference – Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI Javadoc – ChatOptions](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/ChatOptions.html)
- [Spring AI Javadoc – ChatOptions.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/ChatOptions.Builder.html)

## Kết luận

Đánh giá tham số mô hình cần một baseline, giả thuyết rõ ràng, bộ dữ liệu đại diện và thí nghiệm có kiểm soát. Hãy thay đổi từng tham số một, giữ model/prompt/context ổn định, chạy lặp lại và đo cả chất lượng, tính ổn định, token, chi phí cùng độ trễ. Trong Spring AI 2.1, `ChatClient.options(...)` nhận builder và kết hợp các trường được chỉ định với options mặc định của model; với `ChatModel.call(Prompt)`, cần truyền options đầy đủ đúng kiểu của provider. Luôn xác minh khả năng hỗ trợ thực tế của model trước khi kết luận cấu hình nào phù hợp.
