# Điều chỉnh tùy chọn mô hình theo khả năng nhà cung cấp

## Vì sao không thể dùng một bộ tùy chọn cho mọi mô hình?

Spring AI cung cấp abstraction chung để ứng dụng gọi nhiều ChatModel thông qua một cách lập trình thống nhất. Tuy nhiên, abstraction không làm cho mọi nhà cung cấp và mọi model có cùng năng lực. Một model có thể hỗ trợ temperature và topP; model khác có thể cố định cách sinh hoặc từ chối một số tham số. Một provider có thể hỗ trợ structured output theo JSON Schema, tool calling và streaming, trong khi model khác chỉ hỗ trợ một phần.

Nếu ứng dụng gửi một bộ tùy chọn giống nhau đến mọi model, có thể gặp ba kiểu vấn đề:

- Provider từ chối request vì tham số không được hỗ trợ hoặc không hợp lệ với model đang chọn.
- Provider bỏ qua một tùy chọn, khiến hành vi thực tế khác với cấu hình mà ứng dụng kỳ vọng.
- Hai model chấp nhận cùng một tham số nhưng diễn giải hoặc giới hạn khác nhau, làm chất lượng, độ trễ và chi phí thay đổi.

Vì vậy, ứng dụng cần phân biệt **tùy chọn chung của Spring AI** với **tùy chọn riêng của provider**, đồng thời quản lý năng lực theo model cụ thể. Việc lựa chọn tham số phải dựa trên tài liệu provider, phiên bản tích hợp và kiểm thử thực tế.

Trong module **SPRING_AI_RAG**, ChatModel sinh câu trả lời dựa trên câu hỏi và các Document được truy xuất. Cấu hình model ảnh hưởng đến độ trung thực với bằng chứng, định dạng đầu ra, khả năng gọi công cụ, thời gian phản hồi và chi phí token. Một cấu hình phù hợp cho câu trả lời RAG có thể khác cấu hình dùng để viết lại truy vấn, phân loại câu hỏi hoặc tạo bản tóm tắt.

## Ba lớp cần phân biệt

Khi cấu hình sinh, nên tách ba lớp:

1. **Năng lực của provider và model:** những chức năng model thực sự hỗ trợ, chẳng hạn temperature, giới hạn output token, tool calling, JSON output, streaming hoặc đầu vào đa phương thức.
2. **Tùy chọn API:** các trường mà Spring AI adapter cho phép truyền đến provider, gồm tùy chọn chung và các trường mở rộng riêng.
3. **Chính sách của ứng dụng:** giới hạn và giá trị mà sản phẩm cho phép sử dụng cho từng tác vụ, môi trường và ngân sách.

Việc một thuộc tính xuất hiện trong class options không chứng minh mọi model của provider hỗ trợ thuộc tính đó. Tương tự, tài liệu provider nói model hỗ trợ một tính năng không có nghĩa adapter của phiên bản Spring AI đang dùng đã ánh xạ đầy đủ tính năng đó.

Một cấu hình có thể hợp lệ về kiểu Java nhưng vẫn không hợp lệ với model cụ thể. Cần xác minh toàn bộ đường đi: model ID, provider, phiên bản SDK/adapter, tùy chọn được serialize và khả năng ở phía dịch vụ.

## Tùy chọn chung và tùy chọn riêng provider

Spring AI có abstraction ChatOptions để biểu diễn những tham số sinh phổ biến. Các tùy chọn chung giúp ứng dụng viết code ít phụ thuộc provider hơn. Khi cần tính năng đặc thù, ứng dụng có thể dùng class options riêng của provider, ví dụ OpenAiChatOptions hoặc options tương ứng của provider đang tích hợp.

| Nhóm | Ví dụ | Cách lựa chọn |
|---|---|---|
| Tùy chọn chung | model, temperature, topP, giới hạn output, stop sequences nếu adapter hỗ trợ | Dùng khi provider và model hỗ trợ cùng semantics |
| Tùy chọn riêng provider | reasoning effort, response format, seed, penalties hoặc tham số riêng của API | Dùng class options của provider và kiểm tra model cụ thể |
| Năng lực model | tool calling, JSON Schema, streaming, vision/audio, reasoning | Kiểm tra danh sách model được phép và khả năng theo phiên bản |
| Chính sách ứng dụng | topK context, ngôn ngữ, ngân sách token, timeout | Quản lý ở tầng ứng dụng; không mặc định là tham số của ChatModel |

Không nên cố ép mọi tùy chọn riêng provider vào một abstraction chung giả tạo. Nếu một tác vụ phụ thuộc tính năng đặc thù, hãy khai báo rõ provider/model mà tác vụ đó sử dụng và kiểm tra khả năng trước khi gửi request.

## Các tham số sinh thường gặp

### Temperature

Temperature điều chỉnh mức độ ngẫu nhiên trong quá trình chọn token. Giá trị thấp thường tạo đầu ra ổn định hơn; giá trị cao có thể tạo cách diễn đạt đa dạng hơn. Phạm vi hợp lệ và tác động thực tế phụ thuộc provider/model.

Với RAG cần câu trả lời bám sát tài liệu, có thể bắt đầu bằng temperature thấp nếu model hỗ trợ tham số này. Tuy nhiên, temperature thấp không bảo đảm câu trả lời đúng hoặc có căn cứ. Chất lượng retrieval, prompt, model và kiểm tra citation vẫn quyết định độ tin cậy.

Một số model suy luận hoặc model chuyên dụng có thể không cho phép thay đổi temperature, hoặc chỉ hỗ trợ một giá trị cố định. Khi đó, không nên gửi trường này chỉ vì cấu hình chung của ứng dụng có nó.

### Top P

Top P giới hạn tập token ứng viên dựa trên tổng xác suất tích lũy. Đây là một cách điều chỉnh sampling khác với temperature. Không phải provider nào cũng khuyến nghị thay đổi cả temperature và topP cùng lúc; một số API yêu cầu chỉ điều chỉnh một trong hai hoặc có quy tắc riêng.

Hãy dùng giá trị mặc định của model làm mốc, chỉ thay đổi khi có bộ đánh giá cho thấy cải thiện. Không sao chép cùng giá trị topP sang model khác mà chưa kiểm tra semantics và miền giá trị.

### Giới hạn output token

Giới hạn token đầu ra giúp kiểm soát độ dài câu trả lời và chi phí. Tên tham số có thể khác nhau giữa API và model, chẳng hạn giới hạn token tổng quát hoặc giới hạn completion token. Một số model có giới hạn riêng, một số model tính cả token reasoning hoặc có ràng buộc giữa input và output.

Cần phân biệt:

- **Context window:** tổng lượng token đầu vào và đầu ra mà model có thể xử lý theo giới hạn của nó.
- **Output token limit:** giới hạn token model được phép sinh cho response.
- **Ngân sách context RAG:** phần token mà ứng dụng dành cho câu hỏi, chỉ dẫn và tài liệu truy xuất.

Không đặt output limit bằng toàn bộ context window. Ứng dụng cần chừa chỗ cho system instruction, lịch sử, context tài liệu và phần trả lời. Khi model hoặc API thay đổi tên trường giới hạn token, hãy dùng thuộc tính được provider hỗ trợ trong phiên bản adapter đang dùng.

### Stop sequences

Một số provider cho phép dừng sinh khi model tạo ra một chuỗi nhất định. Stop sequence có thể hữu ích cho định dạng đầu ra đơn giản, nhưng có thể cắt mất nội dung nếu chuỗi đó xuất hiện hợp lệ trong câu trả lời hoặc code. Không nên dùng delimiter chung như dấu xuống dòng hoặc dấu ngoặc nếu chúng thường xuất hiện trong nội dung.

Với JSON hoặc structured output, nên ưu tiên cơ chế response format/schema được hỗ trợ thay vì dựa vào stop sequence để ép định dạng.

### Penalties và seed

Một số API hỗ trợ frequency penalty hoặc presence penalty để điều chỉnh việc lặp token/chủ đề; một số API hỗ trợ seed nhằm tăng khả năng tái lập trong điều kiện nhất định. Các tùy chọn này không phổ quát và có thể bị bỏ qua hoặc không bảo đảm kết quả giống hệt giữa các lần chạy.

Không nên dùng penalties để che vấn đề prompt lặp hoặc context chứa nhiều chunk trùng. Hãy xử lý trùng lặp và cấu trúc context trước. Seed hữu ích cho một số thử nghiệm so sánh, nhưng không nên xem nó là bảo đảm tái lập tuyệt đối trong môi trường model có cập nhật phía nhà cung cấp.

## Năng lực đặc thù cần kiểm tra

Ngoài tham số sampling, một ứng dụng RAG cần kiểm tra các khả năng ở cấp model:

| Năng lực | Câu hỏi cần xác minh | Tác động đến ứng dụng |
|---|---|---|
| Tool calling | Model có thể phát tool call theo schema và provider adapter có hỗ trợ không? | Cho phép gọi công cụ hoặc truy vấn hệ thống |
| Structured output | Có hỗ trợ JSON mode hoặc JSON Schema không? | Tạo response có cấu trúc và dễ kiểm tra |
| Streaming | Có hỗ trợ stream token và adapter có ánh xạ đúng không? | Hiển thị kết quả từng phần |
| Multimodal input | Có nhận ảnh, audio hoặc loại dữ liệu khác không? | Xử lý tài liệu có hình ảnh hoặc giọng nói |
| Multimodal output | Có sinh audio hoặc nội dung khác văn bản không? | Mở rộng kiểu response |
| Context window | Giới hạn input thực tế là bao nhiêu? | Quyết định số chunk và lịch sử có thể đưa vào |
| Reasoning controls | Có tham số effort hoặc chế độ suy luận không? | Điều chỉnh thời gian, chi phí và độ sâu xử lý |
| Metadata/usage | Có trả usage, finish reason và model identifier không? | Theo dõi chi phí và chẩn đoán response |

Một tính năng có thể phụ thuộc cả provider lẫn model ID. Ví dụ, một provider có nhiều model nhưng chỉ một số model hỗ trợ vision hoặc tool calling. Nên duy trì capability profile theo model, không chỉ theo tên provider.

## Dùng provider-specific options trong Spring AI

Khi dùng OpenAI integration, ứng dụng có thể cấu hình class OpenAiChatOptions để đặt những trường mà adapter cung cấp. Ví dụ sau minh họa việc chọn model và temperature cho một model đã được xác minh hỗ trợ sampling:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;

// chatClient đã được tạo từ OpenAI ChatModel.
OpenAiChatOptions options = OpenAiChatOptions.builder()
        .model("gpt-4.1-mini")
        .temperature(0.2)
        .build();

String answer = chatClient.prompt()
        .options(options)
        .system("""
            Trả lời dựa trên các bằng chứng được cung cấp.
            Nếu tài liệu không đủ, hãy nói rõ điều chưa xác định.
            """)
        .user(question)
        .call()
        .content();
~~~

Đây là ví dụ theo kiểu API của OpenAI adapter; model ID và tham số phải được đối chiếu với model thực tế đang dùng. Nếu model không hỗ trợ temperature hoặc provider API hiện tại yêu cầu trường giới hạn output khác, hãy bỏ hoặc thay trường tương ứng. Không coi ví dụ là bộ tùy chọn dùng chung cho mọi model OpenAI.

Với provider khác, dùng class options do integration đó cung cấp. Tên class, package, builder và trường cụ thể phụ thuộc dependency. Nếu ứng dụng cần giữ khả năng thay provider, hãy cô lập việc tạo options trong một factory hoặc strategy riêng, thay vì rải class provider-specific khắp controller và service nghiệp vụ.

## Tách cấu hình theo tác vụ RAG

Một ứng dụng RAG thường có nhiều tác vụ sinh khác nhau. Không nhất thiết dùng cùng model và cùng options cho tất cả:

| Tác vụ | Mục tiêu | Hướng cấu hình |
|---|---|---|
| Trả lời dựa trên tài liệu | Bám bằng chứng, trình bày rõ, có citation | Temperature thấp nếu hỗ trợ; giới hạn output theo loại câu hỏi |
| Viết lại truy vấn | Giữ ý định và tạo truy vấn ngắn, độc lập | Output ngắn; kiểm tra thực thể và điều kiện |
| Tóm tắt tài liệu | Bao phủ ý chính, không bỏ sót điều kiện | Context/output đủ lớn theo giới hạn model |
| Phân loại câu hỏi | Nhãn ổn định, schema rõ | Structured output nếu hỗ trợ; response ngắn |
| Trích xuất metadata | Kết quả có cấu trúc và dễ xác thực | JSON Schema hoặc định dạng có ràng buộc nếu hỗ trợ |
| Gọi công cụ | Chọn và gọi tool theo schema | Model có tool calling; giới hạn tool phía server |

Có thể dùng các ChatClient hoặc ChatModel được cấu hình riêng cho từng nhóm tác vụ. Điều này giúp kiểm soát model, timeout, options và ngân sách theo mục tiêu. Nếu một model duy nhất được dùng cho nhiều tác vụ, vẫn nên tạo policy riêng theo tác vụ và chỉ truyền những tham số mà model hỗ trợ.

## Tạo policy và factory options

Thay vì nhận tên model hoặc tham số tùy ý từ request, ứng dụng nên dùng profile đã được quản trị viên cấu hình. Profile xác định provider, model ID, các capability được phép và giới hạn tham số.

Ví dụ một cấu trúc nội bộ:

~~~java
public record GenerationProfile(
        String provider,
        String model,
        boolean supportsTemperature,
        boolean supportsTopP,
        double defaultTemperature,
        int maxOutputTokens) {
}
~~~

Factory có thể kiểm tra policy trước khi tạo options:

~~~java
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.openai.OpenAiChatOptions;

public class OpenAiOptionsFactory {

    public ChatOptions forAnswer(GenerationProfile profile) {
        OpenAiChatOptions.Builder builder = OpenAiChatOptions.builder()
                .model(profile.model());

        if (profile.supportsTemperature()) {
            builder.temperature(profile.defaultTemperature());
        }

        return builder.build();
    }
}
~~~

Các kiểu builder và khả năng tạo options cần khớp với phiên bản Spring AI. Ví dụ dùng OpenAI-specific options để minh họa chiến lược; một factory cho provider khác cần dùng class tương ứng. Trong thực tế, capability profile nên được định nghĩa từ cấu hình đã kiểm chứng, không để client tự khai báo các cờ supportsTemperature hoặc supportsTopP.

Nếu model không hỗ trợ một tham số, factory nên bỏ tham số đó hoặc từ chối profile không hợp lệ theo chính sách ứng dụng. Không gửi tham số không hỗ trợ với hy vọng provider tự bỏ qua. Nếu provider âm thầm bỏ qua, hành vi sinh có thể khác mong đợi mà không có lỗi rõ ràng.

## Cấu hình mặc định và ghi đè theo request

Có thể đặt giá trị mặc định trong cấu hình Spring Boot theo provider. Khi một tác vụ cần giá trị khác, ứng dụng có thể truyền options tương ứng vào prompt của ChatClient nếu adapter hỗ trợ.

Cần xác định rõ:

- Giá trị nào được đặt ở cấu hình triển khai.
- Giá trị nào được cố định trong profile tác vụ.
- Giá trị nào được phép thay đổi theo request.
- Giới hạn min/max và giá trị mặc định khi client không gửi tham số.
- Cách xử lý khi request yêu cầu tính năng không được model hỗ trợ.

Ví dụ, giao diện có thể cho phép người dùng chọn độ dài câu trả lời “ngắn”, “vừa” hoặc “chi tiết”. Server ánh xạ lựa chọn này thành output token budget đã định trước. Không cho client gửi một con số token tùy ý vượt ngân sách. Tương tự, không để người dùng cuối chọn endpoint hoặc API key.

Khi dùng ChatClient singleton, tránh sửa options mặc định trên đối tượng dùng chung trước mỗi request. Tạo options bất biến cho lần gọi hiện tại và truyền qua PromptSpec. Cách này tránh request đồng thời ghi đè cấu hình của nhau.

## Kiểm tra tương thích trước khi đưa model vào sử dụng

Nên có capability matrix được quản lý cùng cấu hình triển khai. Với mỗi model được phép, ghi nhận:

- Provider và model ID chính xác.
- Phiên bản Spring AI adapter và SDK.
- Tính năng được hỗ trợ: sampling, structured output, tool calling, streaming, multimodal.
- Giới hạn input/output token và rate limit.
- Tham số bắt buộc, bị cấm hoặc chỉ chấp nhận giá trị cố định.
- Timeout, quota và ngân sách chi phí.
- Ngày kiểm tra gần nhất và kết quả smoke test.

Một quy trình kiểm tra có thể gồm:

1. Xác thực cấu hình và model ID khi khởi động.
2. Gửi một request smoke test không chứa dữ liệu nhạy cảm.
3. Kiểm tra provider chấp nhận các options dự kiến.
4. Kiểm tra response có đúng format, finish reason và usage metadata.
5. Thử streaming hoặc tool calling riêng nếu tác vụ cần.
6. Ghi nhận latency và lỗi theo model.
7. Chỉ đưa profile vào danh sách sử dụng sau khi kiểm tra đạt yêu cầu.

Không cần gọi tất cả tính năng ở mọi lần health check. Smoke test nên chạy khi triển khai hoặc khi thay đổi cấu hình/model; health check định kỳ nên nhẹ và có giới hạn.

## Đánh giá chất lượng khi thay đổi options

Một tham số thay đổi có thể ảnh hưởng đến độ chính xác, độ dài, tính nhất quán và chi phí. Đánh giá nên dùng tập câu hỏi RAG đại diện và giữ cố định corpus, embedding, retriever, context và prompt khi so sánh options.

Các chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Answer correctness | Câu trả lời có đúng với bằng chứng và yêu cầu không |
| Groundedness | Các phát biểu có được context hỗ trợ không |
| Citation accuracy | Citation có trỏ đến nguồn thực và hỗ trợ phát biểu không |
| Format validity | JSON hoặc schema đầu ra có hợp lệ không |
| Refusal/abstention quality | Model có nói rõ khi thiếu bằng chứng không |
| Output tokens | Độ dài và chi phí đầu ra |
| Latency | Thời gian đến token đầu tiên và tổng thời gian |
| Provider error rate | Tỷ lệ request bị từ chối do options hoặc model capability |

Thử nghiệm từng thay đổi một hoặc dùng ma trận nhỏ có kiểm soát. Nếu đồng thời đổi model, temperature, prompt và topK, sẽ khó xác định yếu tố nào làm chất lượng thay đổi. Lưu model ID và options hiệu lực cùng phiên bản đánh giá để có thể tái hiện kết quả trong phạm vi provider cho phép.

## Xử lý model không hỗ trợ tham số

Nếu provider trả lỗi unsupported parameter hoặc invalid request:

1. Xác định model ID và provider thực tế nhận request.
2. Kiểm tra trường options đã được serialize và gửi đi.
3. Đối chiếu tài liệu model/API với phiên bản adapter.
4. Bỏ hoặc thay tham số theo capability profile đã được phê duyệt.
5. Chạy lại smoke test và bộ đánh giá tác vụ.
6. Ghi nhận thay đổi vào capability matrix.

Không tự động retry cùng request nhiều lần. Lỗi tham số không hợp lệ thường là lỗi cấu hình cố định, không phải lỗi tạm thời. Cũng không nên âm thầm chuyển sang model khác nếu model dự phòng có chính sách dữ liệu, chất lượng hoặc chi phí khác. Fallback cần được cấu hình và quan sát rõ ràng.

## Bảo mật và kiểm soát chi phí

Các tùy chọn model có thể ảnh hưởng đến việc dữ liệu được xử lý ở đâu và chi phí phát sinh. Endpoint, provider, model ID và credential phải đến từ cấu hình tin cậy của server. Không cho người dùng nhập endpoint tùy ý hoặc truyền API key qua prompt.

Các giới hạn cần áp dụng:

- Chỉ cho phép model ID nằm trong allowlist theo tác vụ và môi trường.
- Giới hạn output token, timeout, concurrency và rate limit.
- Giới hạn context RAG trước khi gọi model.
- Chỉ bật tool calling cho tác vụ và tool được phép; xác thực quyền ở phía server trước khi thực thi.
- Không gửi dữ liệu nhạy cảm đến provider chưa được phê duyệt.
- Không ghi API key, authorization header hoặc toàn bộ prompt nhạy cảm vào log.
- Theo dõi usage metadata, model ID, latency và provider error theo nhãn có cardinality hợp lý.

Temperature hoặc topP không phải cơ chế bảo mật. Prompt yêu cầu mô hình không tiết lộ dữ liệu cũng không thay thế authorization. Quyền truy cập tài liệu phải được áp dụng ở tầng retrieval; quyền gọi công cụ phải được xác thực tại server.

## Những lỗi thường gặp

**Dùng cùng options cho mọi provider.** Một provider hoặc model có thể không hỗ trợ trường đó. Dùng capability profile và options riêng khi cần.

**Cho rằng class options có trường là model hỗ trợ.** Adapter có thể chấp nhận thuộc tính nhưng API/model phía sau từ chối hoặc bỏ qua. Kiểm thử với model ID cụ thể.

**Đặt temperature thấp rồi coi câu trả lời chắc chắn đúng.** Sampling ổn định không thay thế bằng chứng và đánh giá groundedness.

**Tăng output token để giải quyết câu trả lời thiếu ý.** Nguyên nhân có thể là context thiếu, prompt chưa rõ hoặc model không tuân thủ. Kiểm tra retrieval và prompt trước khi tăng ngân sách.

**Gửi tham số sampling đến model suy luận không hỗ trợ.** Bỏ tham số theo capability profile hoặc dùng cấu hình được model cho phép.

**Đổi model mà không kiểm tra structured output/tool calling.** Tác vụ có thể nhận response sai schema hoặc không gọi tool như mong đợi. Kiểm tra riêng từng capability.

**Để client tự chọn model và endpoint.** Có thể gây phát sinh chi phí, truy cập provider ngoài chính sách hoặc gửi dữ liệu đến nơi không được phê duyệt. Dùng allowlist và profile phía server.

**Retry liên tục lỗi unsupported parameter.** Đây là lỗi cấu hình. Sửa options và kiểm thử lại thay vì gửi lặp cùng request.

## Ghi nhớ

Spring AI cung cấp ChatOptions chung và các class options riêng của provider, nhưng khả năng thực tế còn phụ thuộc model ID, API và phiên bản adapter. Hãy quản lý capability profile theo model, chọn tham số như temperature, topP, output token limit và stop sequence chỉ khi được hỗ trợ, đồng thời kiểm tra riêng tool calling, structured output, streaming và multimodal. Tách policy theo tác vụ RAG, truyền options theo từng request mà không sửa trạng thái dùng chung, giới hạn model và ngân sách ở server, rồi xác minh bằng smoke test cùng bộ đánh giá chất lượng, citation, độ trễ và chi phí.
