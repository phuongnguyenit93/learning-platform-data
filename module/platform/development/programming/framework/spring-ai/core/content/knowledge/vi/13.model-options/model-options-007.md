# Các tùy chọn mở rộng như seed và điều chỉnh lặp khi được hỗ trợ

Ngoài các tùy chọn cơ bản như model, temperature và giới hạn token, nhiều chat model còn hỗ trợ các tham số điều khiển cách sinh nội dung. Hai nhóm thường gặp là **seed** để thiết lập trạng thái ban đầu cho bộ sinh số ngẫu nhiên và **penalty** để điều chỉnh xu hướng lặp lại token hoặc chủ đề.

Trong Spring AI, một số tùy chọn được chuẩn hóa qua `ChatOptions`, nhưng nhiều tùy chọn nâng cao chỉ có trong lớp options riêng của provider. Ví dụ, `OllamaChatOptions` có `seed`, `repeatPenalty` và `repeatLastN`; `OpenAiChatOptions` hỗ trợ `seed`, `frequencyPenalty` và `presencePenalty`. Không thể giả định một tham số có ở provider này sẽ tồn tại hoặc có cùng ý nghĩa ở provider khác.

Các ví dụ trong bài dựa trên Spring AI 2.1.x. Hãy kiểm tra phiên bản Spring AI, provider, model và runtime thực tế trước khi sử dụng một option.

## 1. Vị trí của các tùy chọn mở rộng trong Spring AI

`ChatOptions` là hợp đồng chung cho những tùy chọn tương đối phổ biến giữa các chat model, chẳng hạn model name, temperature, top-p, top-k, max tokens, stop sequences, frequency penalty và presence penalty. Các tùy chọn đặc thù được khai báo trong lớp riêng như `OllamaChatOptions` hoặc `OpenAiChatOptions`.

Có thể phân nhóm như sau:

| Nhóm | Ví dụ | Phạm vi |
|---|---|---|
| Tùy chọn chung | `temperature`, `topP`, `maxTokens` | Được biểu diễn qua `ChatOptions`, nhưng mức hỗ trợ vẫn tùy model |
| Penalty chung | `frequencyPenalty`, `presencePenalty` | Có trong `ChatOptions`; cách diễn giải và giới hạn có thể khác theo provider |
| Seed | `seed` | Thường nằm trong options riêng của provider; không phải thuộc tính chung của `ChatOptions` |
| Repetition penalty | `repeatPenalty`, `repeatLastN` | Tùy chọn riêng của một số runtime/model, ví dụ Ollama |

Sự phân chia này cho phép ứng dụng dùng phần API chung khi có thể, đồng thời vẫn truy cập được tính năng riêng khi provider hỗ trợ.

## 2. Seed là gì?

Khi model sinh token, quá trình chọn token tiếp theo thường có thành phần lấy mẫu xác suất. **Seed** là giá trị khởi tạo cho bộ sinh số giả ngẫu nhiên được dùng trong quá trình lấy mẫu.

Nếu giữ nguyên seed, prompt, model, cấu hình lấy mẫu và môi trường thực thi, một số provider có thể tạo ra kết quả giống nhau hoặc gần giống nhau giữa các lần chạy. Đây là công cụ hỗ trợ tái lập thí nghiệm và gỡ lỗi.

Tuy nhiên, seed không phải lời cam kết rằng mọi lần gọi đều luôn trả về văn bản giống hệt. Kết quả vẫn có thể thay đổi do:

- Model hoặc model revision đã thay đổi.
- Provider cập nhật runtime, thuật toán lấy mẫu hoặc phần cứng.
- Các tham số khác như temperature, top-p, top-k hoặc penalty khác nhau.
- Prompt, system message, lịch sử hội thoại hoặc dữ liệu truy xuất thay đổi.
- Tool trả dữ liệu khác nhau hoặc thứ tự tài liệu được đưa vào prompt thay đổi.
- Hệ thống phân tán hoặc backend không bảo đảm tính xác định tuyệt đối.

Do đó, seed nên được hiểu là một cách tăng khả năng tái lập trong phạm vi provider hỗ trợ, không phải chế độ deterministic tuyệt đối.

### 2.1. Seed trong Ollama

`OllamaChatOptions` cung cấp `seed(Integer)`. Theo tài liệu Ollama, giá trị seed cụ thể có thể giúp lặp lại quá trình sinh trong cùng điều kiện; giá trị mặc định `-1` có nghĩa là runtime tự chọn seed.

Ví dụ tạo request với seed cố định:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.ollama.api.OllamaChatOptions;

OllamaChatOptions options = OllamaChatOptions.builder()
    .model("llama3.2")
    .seed(42)
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(
    "Giải thích dependency injection trong Spring Boot bằng ba ý.",
    options
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Nếu chạy lại cùng prompt với cùng cấu hình và cùng model trong một runtime ổn định, hãy so sánh kết quả để kiểm tra mức độ tái lập thực tế. Đừng dựa vào seed mà bỏ qua việc ghi nhận model tag và phiên bản runtime.

### 2.2. Seed trong OpenAI integration

`OpenAiChatOptions` cũng cung cấp `seed` cho những model/API hỗ trợ. Tài liệu OpenAI mô tả tính năng này là best-effort: cùng seed và cùng tham số có thể cho kết quả ổn định hơn, nhưng không bảo đảm tuyệt đối. Một số model hoặc endpoint có thể không hỗ trợ seed.

Ví dụ:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("MODEL_NAME")
    .seed(42)
    .temperature(0.2)
    .build();
```

Thay `MODEL_NAME` bằng model được endpoint và tài khoản hỗ trợ. Nếu API trả lỗi tham số không hợp lệ hoặc thông báo model không hỗ trợ seed, hãy bỏ option này hoặc chọn model tương thích theo tài liệu provider.

## 3. Điều chỉnh hiện tượng lặp lại

Model có thể lặp lại một từ, cụm từ, câu hoặc chủ đề khi sinh văn bản dài. Một số provider cung cấp penalty để làm giảm xác suất chọn token đã xuất hiện. Có nhiều cơ chế khác nhau; không nên coi các tên có chữ penalty là tương đương.

### 3.1. Frequency penalty

`frequencyPenalty` điều chỉnh xác suất token dựa trên số lần token đó đã xuất hiện trong nội dung trước đó. Với API theo kiểu OpenAI, giá trị dương làm giảm xu hướng lặp lại token xuất hiện nhiều lần; giá trị âm có thể khuyến khích việc sử dụng lại.

Tham số này hữu ích khi câu trả lời có xu hướng lặp từ hoặc cụm từ. Nếu đặt quá cao, model có thể tránh dùng lại thuật ngữ cần thiết, khiến câu trả lời kỹ thuật thiếu nhất quán.

### 3.2. Presence penalty

`presencePenalty` quan tâm token đã xuất hiện hay chưa, thay vì số lần xuất hiện. Giá trị dương khuyến khích model đưa thêm nội dung hoặc chủ đề mới; giá trị âm có thể khuyến khích tiếp tục dùng lại các token đã có.

Presence penalty có thể giúp nội dung khám phá nhiều khía cạnh hơn, nhưng nếu đặt quá cao có thể khiến câu trả lời đi xa câu hỏi hoặc thêm chủ đề không cần thiết.

### 3.3. Repetition penalty

`repeatPenalty` là tùy chọn riêng của một số runtime, chẳng hạn Ollama. Nó điều chỉnh mức phạt cho token bị lặp trong một vùng ngữ cảnh được xác định bởi `repeatLastN`.

Trong Ollama, giá trị lớn hơn 1 thường phạt lặp mạnh hơn; giá trị nhỏ hơn 1 nới lỏng mức phạt. Giá trị mặc định thường là 1.1. Đây là quy tắc riêng của runtime và không nên suy rộng sang provider khác.

`repeatLastN` xác định số token gần nhất được xét khi áp dụng repetition penalty. Theo Ollama, giá trị `0` tắt cơ chế này, `-1` dùng toàn bộ context window, còn giá trị mặc định thường là 64.

Bảng so sánh:

| Tùy chọn | Dựa trên điều gì? | Mục tiêu thường gặp |
|---|---|---|
| `frequencyPenalty` | Số lần token đã xuất hiện | Giảm lặp token thường xuyên |
| `presencePenalty` | Token đã xuất hiện hay chưa | Khuyến khích đưa thêm nội dung mới |
| `repeatPenalty` | Cơ chế phạt token lặp của runtime | Hạn chế lặp trong vùng ngữ cảnh được xét |
| `repeatLastN` | Độ dài vùng token gần nhất | Xác định phạm vi áp dụng repetition penalty |

Không nên bật tất cả penalty ở mức cao cùng lúc. Các cơ chế có thể chồng lấn và khiến model tránh lặp cả những thuật ngữ, tên class, khóa JSON hoặc cụm từ cần được giữ nguyên.

## 4. Cấu hình seed và repetition penalty với Ollama

### 4.1. Cấu hình mặc định bằng application.yml

Với Spring AI 2.1.x, các property của Ollama chat nằm dưới `spring.ai.ollama.chat`:

```yaml
spring:
  ai:
    model:
      chat: ollama
    ollama:
      base-url: http://localhost:11434
      chat:
        model: llama3.2
        seed: 42
        repeat-penalty: 1.1
        repeat-last-n: 64
        temperature: 0.2
```

Các property trên đặt cấu hình mặc định cho lời gọi Ollama chat. Tên property có thể khác ở release train cũ; một số phiên bản 1.x dùng prefix `spring.ai.ollama.chat.options.*`. Không trộn cấu trúc cũ và mới trong cùng cấu hình.

### 4.2. Ghi đè theo từng request

Khi một nghiệp vụ cần seed hoặc repetition penalty riêng, có thể truyền `OllamaChatOptions` cùng `Prompt`:

```java
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.ollama.api.OllamaChatOptions;

OllamaChatOptions options = OllamaChatOptions.builder()
    .model("llama3.2")
    .seed(42)
    .repeatPenalty(1.15)
    .repeatLastN(64)
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(
    "Viết hướng dẫn ngắn về cách xử lý lỗi NullPointerException.",
    options
);

ChatResponse response = chatModel.call(prompt);
```

Các giá trị trong ví dụ chỉ là điểm bắt đầu để thử nghiệm, không phải cấu hình tối ưu cho mọi model. Hãy đánh giá trên dữ liệu và tác vụ của ứng dụng.

Khi gọi trực tiếp `ChatModel.call(Prompt)`, options được đặt trong `Prompt` thường được dùng làm bộ tùy chọn cho request và có thể thay thế cấu hình mặc định của model. Nếu cần giữ các giá trị mặc định khác, hãy bắt đầu từ options hiện có của model rồi tạo bản sao bằng `mutate()` nếu implementation hỗ trợ, sau đó chỉ thay đổi field cần thiết. Với `ChatClient`, cơ chế hợp nhất options theo request khác với lời gọi trực tiếp; hãy kiểm tra tài liệu phiên bản đang dùng.

## 5. Frequency và presence penalty với OpenAI integration

OpenAI integration cung cấp `OpenAiChatOptions` với `seed`, `frequencyPenalty` và `presencePenalty` cho những model/API hỗ trợ.

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("MODEL_NAME")
    .seed(42)
    .frequencyPenalty(0.2)
    .presencePenalty(0.1)
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(
    "Viết một đoạn giới thiệu ngắn về Spring Boot.",
    options
);

ChatResponse response = chatModel.call(prompt);
```

Các giá trị penalty trong API kiểu OpenAI thường nằm trong khoảng từ -2.0 đến 2.0. Hãy kiểm tra giới hạn của model và endpoint cụ thể; không áp dụng khoảng này cho `repeatPenalty` của Ollama.

### 5.1. Khi dùng OpenAI-compatible server

Một số server tương thích OpenAI như vLLM hoặc Ollama có thêm tham số riêng, chẳng hạn `repetition_penalty`, `repeat_penalty` hoặc `top_k`. Những tham số này không thuộc hợp đồng chung OpenAI và có tên khác nhau theo server.

Spring AI `OpenAiChatOptions` hỗ trợ `extraBody(Map<String, Object>)` để gửi thêm tham số mà server đích chấp nhận:

```java
import java.util.Map;
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("MODEL_NAME")
    .extraBody(Map.of(
        "repetition_penalty", 1.05,
        "top_k", 40
    ))
    .build();
```

Tên key phải theo đúng API của server. Ví dụ, một số cấu hình vLLM dùng `repetition_penalty`, trong khi Ollama native API dùng `repeat_penalty`. Spring AI chuyển tiếp các trường `extraBody` và không xác thực chúng; server có thể từ chối tham số không hỗ trợ hoặc bỏ qua tham số không nhận diện.

Nếu dùng Ollama native integration, nên ưu tiên `OllamaChatOptions.repeatPenalty(...)` thay vì gửi qua `extraBody`. Dùng `extraBody` khi thực sự cần một tham số riêng của server qua OpenAI-compatible endpoint.

## 6. Chọn giá trị và đánh giá ảnh hưởng

Không có bộ giá trị seed hoặc penalty phù hợp với mọi bài toán. Hãy bắt đầu từ mặc định của provider, thay đổi một tham số mỗi lần và đánh giá bằng tập prompt đại diện.

Một quy trình thử nghiệm:

1. Chọn một tập câu hỏi đại diện cho tác vụ, gồm câu ngắn, câu dài, yêu cầu liệt kê và nội dung kỹ thuật.
2. Lưu model, phiên bản, prompt, temperature, top-p, top-k và các options hiện tại làm baseline.
3. Cố định seed nếu provider hỗ trợ và dùng cùng input để so sánh.
4. Thay đổi một penalty ở mức nhỏ, giữ các tham số khác không đổi.
5. Đánh giá độ lặp, độ chính xác, tính đầy đủ, tính nhất quán của thuật ngữ và mức độ bám sát yêu cầu.
6. Chạy lại trên nhiều prompt khác nhau để tránh tối ưu quá mức cho một ví dụ.
7. Ghi lại cấu hình đã chọn cùng model/runtime version để có thể tái lập phép đo.

Nên đánh giá riêng những tác vụ cần lặp lại có chủ đích, ví dụ:

- Sinh mã nguồn có tên biến, tên class và API phải nhất quán.
- Sinh JSON có key cố định hoặc danh sách enum.
- Viết tài liệu kỹ thuật cần dùng lại thuật ngữ.
- Sinh nội dung sáng tạo, nơi lặp từ có thể làm văn bản nhàm chán.
- Tóm tắt tài liệu, nơi thuật ngữ và tên riêng phải được giữ chính xác.

Penalty quá mạnh có thể làm model né tránh từ khóa bắt buộc, đổi cách gọi cùng một khái niệm hoặc tạo ra nội dung thiếu tự nhiên. Đối với code và structured output, tính đúng cấu trúc quan trọng hơn việc tránh lặp từ.

## 7. Seed và khả năng tái lập trong kiểm thử

Seed hữu ích khi muốn so sánh hai cấu hình hoặc tái hiện một lỗi. Tuy nhiên, để một phép thử có ý nghĩa, cần lưu cả những thông tin khác:

- Provider và endpoint đang gọi.
- Tên model, model tag hoặc revision.
- Phiên bản Spring AI và phiên bản runtime/provider.
- Nội dung prompt, system message và thứ tự message.
- Toàn bộ options: seed, temperature, top-p, top-k, penalty, stop sequence và giới hạn token.
- Dữ liệu đầu vào, tài liệu truy xuất và kết quả tool nếu có.
- Thời điểm chạy và các metadata/finish reason mà provider trả về.

Không ghi API key, token xác thực hoặc dữ liệu cá nhân nhạy cảm vào log để phục vụ tái lập. Có thể lưu một mã cấu hình, model version và bản prompt đã được làm sạch theo chính sách dữ liệu.

Trong unit test, nên mock `ChatModel` để kiểm tra ứng dụng truyền đúng options. Integration test có thể dùng model/provider thật trong môi trường riêng để đánh giá hành vi. Seed không thay thế việc mock vì test nghiệp vụ vẫn cần kết quả ổn định và nhanh.

Đối với evaluation model, không nên chỉ so sánh văn bản đầu ra theo từng ký tự. Hãy kết hợp tiêu chí định lượng và đánh giá nội dung: số lần lặp không cần thiết, dữ kiện đúng, cấu trúc hợp lệ, thuật ngữ nhất quán và mức độ hoàn thành yêu cầu.

## 8. Các giới hạn và rủi ro khi dùng options nâng cao

- **Không được hỗ trợ**: model hoặc endpoint có thể từ chối option hoặc bỏ qua nó.
- **Khác biệt về thang đo**: `repeatPenalty` của Ollama không dùng cùng thang đo với `frequencyPenalty` hay `presencePenalty` kiểu OpenAI.
- **Kết quả không tất định**: seed chỉ tăng khả năng tái lập trong điều kiện provider hỗ trợ; model/runtime update có thể làm thay đổi output.
- **Tác dụng phụ lên nội dung**: penalty cao có thể làm mất thuật ngữ cần thiết, ảnh hưởng JSON hoặc mã nguồn.
- **Xung đột options**: kết hợp temperature, top-p, top-k và penalty quá mạnh có thể làm phân phối token khó dự đoán.
- **Tính di động**: lớp options riêng của provider làm mã phụ thuộc integration cụ thể; cần kiểm thử lại khi chuyển provider.
- **Chi phí và độ trễ**: seed thường không làm giảm chi phí; penalty cũng không bảo đảm câu trả lời ngắn hơn. Giới hạn token và prompt mới là những yếu tố cần đo trực tiếp.

Không dùng seed như cơ chế bảo mật hoặc nguồn ngẫu nhiên mật mã. Nếu nghiệp vụ cần giá trị ngẫu nhiên an toàn, hãy tạo giá trị đó bằng thư viện bảo mật phù hợp trong ứng dụng.

## 9. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không nhận ra `.seed(...)` | Đang dùng `ChatOptions` chung hoặc class options của provider khác | Dùng options chuyên biệt mà model integration hỗ trợ |
| Provider báo tham số không hợp lệ | Model/endpoint không hỗ trợ seed hoặc penalty | Kiểm tra tài liệu và bỏ option không được hỗ trợ |
| Kết quả vẫn khác nhau dù seed giống nhau | Model, prompt, runtime hoặc backend đã thay đổi | Ghi nhận toàn bộ môi trường và options; không kỳ vọng deterministic tuyệt đối |
| Văn bản trở nên gượng ép | Penalty đặt quá cao | Giảm penalty, thử từng tham số và đánh giá trên tập prompt rộng hơn |
| JSON hoặc code thiếu thuật ngữ lặp lại | Penalty làm giảm xác suất từ khóa cần thiết | Giảm/tắt penalty và kiểm tra structured output/schema |
| Repetition penalty không có tác dụng | Dùng nhầm property, sai endpoint hoặc model không hỗ trợ | Kiểm tra request thực tế và tài liệu provider/runtime |
| OpenAI-compatible server bỏ qua extraBody | Key không đúng tên hoặc server không hỗ trợ | Dùng đúng tên tham số theo server và kiểm tra response/log |

## 10. Tự kiểm tra kiến thức

1. Seed tác động vào phần nào của quá trình sinh token? Vì sao seed không bảo đảm đầu ra luôn giống nhau?
2. Phân biệt `frequencyPenalty`, `presencePenalty` và `repeatPenalty`.
3. Vì sao `seed` và `repeatPenalty` không thuộc nhóm tùy chọn chung của mọi chat model?
4. `repeatLastN` ảnh hưởng tới phạm vi áp dụng repetition penalty như thế nào?
5. Khi dùng Ollama, vì sao nên cấu hình `OllamaChatOptions` thay vì giả định `ChatOptions` có mọi thuộc tính?
6. Khi dùng OpenAI-compatible server, `extraBody` có ưu điểm và rủi ro gì?
7. Muốn tái lập một lỗi model, ngoài seed cần lưu những thông tin nào?
8. Vì sao penalty cao có thể làm giảm chất lượng mã nguồn hoặc JSON?

## Kết luận

`seed` giúp kiểm soát trạng thái lấy mẫu và hỗ trợ tái lập trong phạm vi provider cho phép. `frequencyPenalty` và `presencePenalty` là các tùy chọn chung được nhiều chat model hỗ trợ với ý nghĩa khác nhau; `repeatPenalty` và `repeatLastN` là ví dụ về tùy chọn riêng của Ollama. Hãy dùng đúng lớp options của provider, xác minh model có hỗ trợ, thay đổi từng tham số và đánh giá trên dữ liệu thực tế. Muốn tái lập một kết quả, cần ghi lại toàn bộ prompt, model, runtime và options chứ không chỉ seed.

## Tài liệu tham khảo

- [Spring AI 2.1.x – Chat Model API và ChatOptions](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.x – Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI 2.1.x – OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI API – OllamaChatOptions](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/ollama/api/OllamaChatOptions.html)
- [Spring AI API – ChatOptions](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/ChatOptions.html)
- [Ollama API – Generate / Chat options](https://docs.ollama.com/api)
