# Kết quả

## Phân biệt một kết quả với nhiều phương án sinh

Một lần gọi mô hình chat có thể trả về một phương án trả lời hoặc nhiều phương án cho cùng một prompt. Trong Spring AI, mỗi phương án sinh được biểu diễn bằng một `Generation`; toàn bộ các phương án và metadata của lần gọi được chứa trong `ChatResponse`. Hiểu cấu trúc này giúp ứng dụng không nhầm nhiều candidate với nhiều lượt hội thoại, không coi các phần streaming là các câu trả lời độc lập và chọn cách xử lý phù hợp với khả năng của provider.

Thông thường, ứng dụng chỉ cần một câu trả lời và có thể đọc generation đầu tiên. Khi nghiệp vụ cần nhiều cách diễn đạt hoặc nhiều candidate để so sánh, ứng dụng phải xác nhận provider/model hỗ trợ số lượng lựa chọn mong muốn, đọc toàn bộ danh sách `getResults()` và quyết định rõ cách chọn hoặc trình bày chúng.

```mermaid
flowchart TD
    A[Ứng dụng tạo một Prompt] --> B[ChatModel.call]
    B --> C[Provider xử lý request]
    C --> D[ChatResponse]
    D --> E[Generation 1]
    D --> F[Generation 2]
    D --> G[Generation N]
    E --> H[Ứng dụng kiểm tra candidate]
    F --> H
    G --> H
    H --> I{Chính sách kết quả?}
    I -->|Một câu trả lời| J[Chọn một candidate]
    I -->|So sánh lựa chọn| K[Trình bày nhiều candidate]
    I -->|Không có kết quả hợp lệ| L[Xử lý lỗi hoặc yêu cầu lại]
```

### 1. Phân biệt Prompt, ChatResponse và Generation

Ba đối tượng có vai trò khác nhau:

| Đối tượng | Vai trò | Câu hỏi cần trả lời |
| --- | --- | --- |
| `Prompt` | Đầu vào của một lần gọi model, gồm message và options | Ứng dụng đã gửi yêu cầu gì? |
| `ChatResponse` | Phản hồi tổng thể của lần gọi, chứa danh sách generation và metadata | Lần gọi này trả về những gì và metadata nào? |
| `Generation` | Một phương án đầu ra do model sinh ra | Đây là một candidate trả lời nào? |

`ChatResponse.getResults()` cung cấp danh sách `Generation`. Một request thường trả về một phần tử, nhưng có thể có nhiều phần tử nếu provider và model hỗ trợ nhiều lựa chọn cho một lần gọi và request được cấu hình tương ứng.

Một `Generation` chứa đầu ra assistant, thường được truy cập qua `getOutput()`. Với câu trả lời văn bản, nội dung có thể lấy từ `getOutput().getText()`. Tùy provider, generation còn có metadata riêng; response tổng thể có metadata như thông tin model hoặc usage nếu provider trả về.

### 2. Một Generation là một phương án trả lời

Trường hợp phổ biến nhất là một prompt trả về một generation. Ví dụ gọi `ChatModel` trực tiếp:

```java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

ChatResponse response = chatModel.call(prompt);

if (response == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Model không trả về phương án nào.");
}

Generation generation = response.getResults().get(0);
String answer = generation.getOutput().getText();
```

Đoạn mã lấy phần tử đầu tiên sau khi kiểm tra danh sách không rỗng. Với một endpoint chỉ cần câu trả lời văn bản, có thể dùng `ChatClient`:

```java
String answer = chatClient.prompt()
    .user(question)
    .call()
    .content();
```

`content()` là cách lấy nội dung thuận tiện cho tác vụ đơn giản. Nếu ứng dụng cần xác minh số generation, metadata, usage hoặc trạng thái kết thúc, hãy lấy `ChatResponse` bằng `.chatResponse()` và kiểm tra trực tiếp.

Một generation rỗng hoặc không có text không nhất thiết là lỗi mạng. Model có thể trả về tool call, refusal, nội dung đa phương thức hoặc một trạng thái kết thúc khác. Ứng dụng cần xem loại output và metadata thay vì luôn giả định `getText()` sẽ chứa câu trả lời có thể hiển thị.

### 3. Nhiều Generation là nhiều candidate cho cùng một request

Một số API/provider cho phép yêu cầu nhiều completion hoặc candidate từ cùng một prompt. Khi tính năng đó được hỗ trợ và cấu hình, `ChatResponse.getResults()` có thể chứa nhiều `Generation`:

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

ChatResponse response = chatModel.call(prompt);

List<String> candidates = response.getResults().stream()
    .map(Generation::getOutput)
    .map(AssistantMessage::getText)
    .filter(Objects::nonNull)
    .toList();
```

Mỗi phần tử trong `candidates` là một phương án được sinh từ lần gọi đó. Ứng dụng có thể hiển thị các phương án để người dùng chọn, so sánh chúng, hoặc áp dụng một quy tắc lựa chọn đã được định nghĩa.

Không nên giả định rằng `ChatResponse` luôn có nhiều generation chỉ vì ứng dụng muốn có nhiều lựa chọn. Mặc định thường là một phương án; việc yêu cầu nhiều phương án phụ thuộc API của provider, model, giới hạn tài khoản và options riêng của tích hợp. Spring AI cung cấp cấu trúc chung để đọc kết quả, nhưng không bảo đảm mọi provider hỗ trợ cùng một tham số số lượng candidate.

Với OpenAI-compatible API, một số model/API có tham số `n` để yêu cầu nhiều lựa chọn. Cần kiểm tra options class, model và API version đang dùng trước khi cấu hình. Không áp dụng một tên property hoặc builder method cho mọi provider; Anthropic, Gemini và các nền tảng khác có thể có giới hạn hoặc cơ chế riêng.

### 4. Đọc toàn bộ danh sách thay vì chỉ lấy phần tử đầu

Nếu nghiệp vụ cần nhiều phương án, hãy duyệt toàn bộ `getResults()` và giữ lại chỉ số candidate để giao diện có thể tham chiếu:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

public record AnswerCandidate(int index, String text) {}

public List<AnswerCandidate> toCandidates(ChatResponse response) {
    if (response == null || response.getResults() == null) {
        return List.of();
    }

    List<AnswerCandidate> candidates = new ArrayList<>();

    for (int i = 0; i < response.getResults().size(); i++) {
        Generation generation = response.getResults().get(i);
        String text = generation.getOutput().getText();

        if (text != null && !text.isBlank()) {
            candidates.add(new AnswerCandidate(i, text));
        }
    }

    return List.copyOf(candidates);
}
```

Ví dụ giả định ứng dụng chỉ chấp nhận candidate có văn bản. Với tool call, structured output hoặc media, cần mở rộng kiểu kết quả để giữ đúng loại nội dung và metadata thay vì loại bỏ các generation không có text.

Không nên dùng `getResult()` hoặc lấy index 0 ở mọi nơi khi yêu cầu nghiệp vụ là so sánh nhiều lựa chọn. Cách lấy phần tử đầu chỉ phù hợp khi ứng dụng đã quyết định rằng một candidate là đủ hoặc chính sách chọn candidate đầu tiên đã được chấp thuận.

### 5. Cấu hình số lượng candidate theo provider

Việc yêu cầu nhiều phương án thường được cấu hình bằng provider-specific option. Quy trình tổng quát:

1. Xác định provider starter và model đang được dùng.
2. Kiểm tra tài liệu API xem model có hỗ trợ nhiều lựa chọn trong một request hay không.
3. Tìm option tương ứng trong options class của provider và release Spring AI hiện tại.
4. Đặt giới hạn số candidate theo ngân sách và giới hạn provider.
5. Gọi model, sau đó xác minh số phần tử thực tế trong `ChatResponse.getResults()`.

Không có một property chung bảo đảm hoạt động giống nhau cho mọi `ChatModel`. `ChatOptions` chung có thể không biểu diễn đầy đủ tính năng nhiều candidate của từng provider; khi đó cần options class riêng. Nếu provider không hỗ trợ, có thể gọi model nhiều lần, nhưng mỗi lần là một request riêng với chi phí, độ trễ và khả năng cho kết quả khác nhau.

Gọi nhiều request độc lập không hoàn toàn tương đương với yêu cầu nhiều candidate trong cùng một request. Các request độc lập có thể có metadata, usage, trạng thái lỗi và correlation ID riêng; hệ thống cũng phải kiểm soát concurrency, rate limit và retry.

### 6. Không nhầm nhiều candidate với nhiều lượt hội thoại

Nhiều generation là nhiều phương án được trả về từ cùng một prompt. Nhiều lượt hội thoại là chuỗi tương tác theo thời gian, trong đó mỗi lượt sau có thể dựa trên câu hỏi và câu trả lời trước.

| Đặc điểm | Nhiều Generation | Nhiều lượt hội thoại |
| --- | --- | --- |
| Đầu vào | Thường cùng một `Prompt` | Prompt thay đổi qua từng lượt |
| Mục đích | Tạo các phương án để so sánh hoặc chọn | Duy trì ngữ cảnh và tiếp tục trao đổi |
| Cấu trúc Spring AI | Nhiều phần tử trong `ChatResponse.getResults()` | Nhiều message trong lịch sử hội thoại |
| Quan hệ giữa kết quả | Các candidate cùng cấp cho một request | Lượt sau có thể phụ thuộc lượt trước |
| Cách hiển thị | Danh sách lựa chọn cho một câu hỏi | Dòng hội thoại theo thứ tự thời gian |

Nếu muốn model phản hồi một câu hỏi tiếp theo dựa trên candidate người dùng đã chọn, ứng dụng phải tạo request mới và đưa phần hội thoại cần thiết vào prompt. Chỉ việc nhận nhiều generation không tự tạo thành nhiều lượt hội thoại.

### 7. Không nhầm candidate với các phần streaming

Streaming chia phản hồi của một lần sinh thành các phần được phát ra theo thời gian. Một `Flux<ChatResponse>` có thể phát nhiều chunk hoặc delta cho cùng một phương án. Các chunk đó không mặc nhiên là nhiều generation độc lập.

| Hiện tượng | Ý nghĩa |
| --- | --- |
| `ChatResponse.getResults()` có nhiều phần tử | Có nhiều candidate trong response hoàn chỉnh |
| `stream(Prompt)` phát nhiều phần tử theo thời gian | Có nhiều event/chunk của quá trình sinh nội dung |
| Nhiều lần gọi `call(Prompt)` | Nhiều request riêng biệt |
| Lịch sử có nhiều `UserMessage` và `AssistantMessage` | Nhiều lượt hội thoại |

Khi streaming, cần dùng metadata và cơ chế ghép chunk phù hợp với provider. Không cộng số event của `Flux` để suy ra số candidate. Nếu provider hỗ trợ streaming nhiều candidate, ứng dụng cần phân biệt chunk theo định danh/index candidate được cung cấp trong metadata hoặc giao thức của provider.

### 8. Chọn candidate theo chính sách rõ ràng

Khi có nhiều candidate, thứ tự trong danh sách phản ánh thứ tự provider trả về, không nhất thiết là xếp hạng chất lượng. Không nên mặc định candidate đầu tiên là tốt nhất, đầy đủ nhất hoặc an toàn nhất.

Có một số chiến lược lựa chọn:

- **Người dùng chọn:** hiển thị các phương án cùng chỉ số và cho phép người dùng chọn câu phù hợp.
- **Quy tắc nghiệp vụ:** lọc theo schema, độ dài, từ khóa bắt buộc hoặc các điều kiện kiểm tra được.
- **Bộ đánh giá riêng:** chấm điểm candidate bằng tiêu chí hoặc evaluator đã xác định; cần kiểm tra độ tin cậy của bộ đánh giá.
- **Model-as-judge:** dùng một lần gọi model khác để so sánh; tăng chi phí và vẫn có thể mắc lỗi hoặc thiên lệch.
- **Chọn mặc định:** lấy candidate đầu tiên chỉ khi sản phẩm chấp nhận rõ hành vi này và có fallback khi candidate không hợp lệ.

Ví dụ lọc candidate theo một hợp đồng đơn giản:

```java
List<AnswerCandidate> validCandidates = candidates.stream()
    .filter(candidate -> candidate.text().length() <= 2000)
    .filter(candidate -> !containsDisallowedContent(candidate.text()))
    .toList();

if (validCandidates.isEmpty()) {
    throw new IllegalStateException("Không có candidate đáp ứng tiêu chí.");
}
```

`containsDisallowedContent` là hàm kiểm tra của ứng dụng, không phải API Spring AI. Các bộ lọc nên kiểm tra yêu cầu cụ thể và không dựa vào so khớp từ khóa đơn giản để tuyên bố nội dung an toàn tuyệt đối. Nếu candidate có tác động nghiệp vụ, phải xác minh dữ liệu và quyền ở phía server trước khi sử dụng.

### 9. Kiểm tra nội dung và metadata của từng candidate

Một candidate có thể chứa văn bản, tool call hoặc nội dung khác. Trước khi hiển thị hay xử lý, cần kiểm tra:

1. Generation có tồn tại và output có đúng kiểu tác vụ không?
2. Text có rỗng hoặc vượt giới hạn không?
3. Có metadata thể hiện finish reason, refusal hoặc trạng thái chưa hoàn tất không?
4. Nếu là structured output, dữ liệu có parse được và đạt schema không?
5. Nếu có tool call, tên công cụ và tham số có nằm trong allowlist và được phân quyền không?
6. Nếu có nhiều candidate, có candidate trùng lặp hoặc không khác biệt đáng kể không?

`ChatResponse` có metadata cấp response; `Generation` có thể có metadata riêng. Tập trường thực tế phụ thuộc provider và phiên bản tích hợp. Không giả định mọi provider trả finish reason, usage hoặc ranking cho từng candidate. Nếu metadata không có, biểu diễn là chưa biết thay vì tự suy ra.

Với structured output, nên chuyển từng candidate sang kiểu dữ liệu có cấu trúc rồi validate riêng. Không lấy candidate đầu tiên parse thành công rồi bỏ qua việc ghi nhận những candidate còn lại nếu nghiệp vụ cần so sánh tất cả.

### 10. Chi phí và độ trễ khi tạo nhiều phương án

Nhiều candidate thường làm tăng lượng nội dung sinh ra và có thể tăng chi phí. Một request yêu cầu nhiều lựa chọn không nhất thiết có giá đúng bằng số candidate nhân với một request đơn; cách tính phụ thuộc provider, token usage, model và API. Tuy nhiên, ứng dụng nên dự trù rằng tổng output token và thời gian xử lý có thể tăng.

Nếu phải gọi nhiều request riêng, chi phí và độ trễ có thể tăng theo số request; gọi song song giảm thời gian chờ tổng thể trong một số trường hợp nhưng tăng tải đồng thời và có thể chạm rate limit. Cần giới hạn số candidate, concurrency, timeout và ngân sách cho mỗi người dùng hoặc tác vụ.

Ghi nhận những số liệu có thể quan sát:

- Số candidate được yêu cầu và số candidate thực tế nhận được.
- Số candidate hợp lệ sau validation.
- Token usage ở cấp response hoặc từng candidate nếu provider cung cấp.
- Thời gian hoàn tất và thời gian đến phần nội dung đầu tiên khi streaming.
- Số lần retry, lỗi provider và request bị hủy.
- Chi phí ước tính theo dữ liệu usage có sẵn.

Không tự gán usage bằng 0 khi provider không trả metadata. Phân biệt “không có dữ liệu usage” với “request không sử dụng token”.

### 11. Xử lý trường hợp provider trả ít hoặc không trả candidate

Số candidate thực tế có thể ít hơn số lượng ứng dụng yêu cầu do giới hạn model, lỗi một phần hoặc cách provider xử lý request. Cần định nghĩa hành vi cho các trường hợp:

| Trường hợp | Cách xử lý |
| --- | --- |
| Không có generation | Trả lỗi có thể quan sát hoặc kích hoạt quy trình thử lại có giới hạn nếu lỗi tạm thời |
| Chỉ có một generation dù yêu cầu nhiều | Dùng một kết quả nếu nghiệp vụ cho phép, hoặc báo thiếu số lựa chọn |
| Một số generation không có text | Kiểm tra output type và metadata; không tự coi mọi trường hợp là lỗi |
| Candidate không parse được | Loại khỏi tập hợp lệ hoặc chuyển review theo chính sách |
| Provider từ chối request | Phân loại lỗi; không retry vô hạn |
| Stream bị hủy giữa chừng | Đánh dấu candidate chưa hoàn tất và không trình bày như kết quả hoàn chỉnh |

Không tự động gọi thêm request để bù candidate thiếu nếu chưa tính đến chi phí, rate limit và khả năng tạo nội dung khác. Nếu cần bù, áp dụng số lần thử tối đa và lưu dấu vết các request riêng.

### 12. Ví dụ service trả về danh sách phương án

Service có thể chuẩn hóa response thành DTO của ứng dụng:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

public record CandidateView(int index, String text) {}

public record CandidateResponse(List<CandidateView> candidates) {}

@Service
public class CandidateService {

    private final ChatModel chatModel;

    public CandidateService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public CandidateResponse generate(Prompt prompt) {
        ChatResponse response = chatModel.call(prompt);

        if (response == null || response.getResults().isEmpty()) {
            return new CandidateResponse(List.of());
        }

        List<CandidateView> candidates = new ArrayList<>();
        for (int index = 0; index < response.getResults().size(); index++) {
            Generation generation = response.getResults().get(index);
            String text = generation.getOutput().getText();

            if (text != null && !text.isBlank()) {
                candidates.add(new CandidateView(index, text));
            }
        }

        return new CandidateResponse(List.copyOf(candidates));
    }
}
```

Đoạn mã minh họa việc chuyển danh sách generation thành DTO. Nó chỉ phù hợp với tác vụ văn bản; ứng dụng thực tế cần xử lý output đa phương thức hoặc tool call theo đúng hợp đồng riêng. Việc yêu cầu số candidate phải được cấu hình bằng options mà provider/model hỗ trợ trước khi gọi; service không thể tạo thêm candidate chỉ bằng cách duyệt `getResults()`.

### 13. Kiểm thử một và nhiều phương án

Unit test nên dùng response cố định để xác minh cách ứng dụng xử lý số lượng generation:

| Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- |
| Response có một generation | Trả một candidate |
| Response có nhiều generation | Giữ đủ candidate theo thứ tự provider trả về |
| Response không có generation | Trả danh sách rỗng hoặc lỗi theo hợp đồng service |
| Generation có text rỗng | Không hiển thị như câu trả lời hợp lệ |
| Candidate vượt giới hạn | Validation loại bỏ hoặc chuyển xử lý phù hợp |
| Provider không hỗ trợ nhiều lựa chọn | Ứng dụng không giả định sẽ có nhiều kết quả |
| Candidate có structured output sai schema | Parse/validation phát hiện lỗi riêng cho candidate đó |
| Streaming phát nhiều chunk | Ghép chunk đúng giao thức, không đếm chúng như candidate riêng |

Integration test với provider thật cần xác minh số generation thực tế, giới hạn số lựa chọn và usage theo tài liệu provider. Kết quả sinh không tất định, vì vậy không nên so sánh nguyên văn nội dung candidate giữa các lần chạy. Hãy kiểm tra số lượng, cấu trúc, trạng thái và các quy tắc nghiệp vụ có thể xác minh.

### 14. Checklist trước khi xử lý nhiều phương án

- [ ] Đã xác định tác vụ cần một kết quả hay nhiều candidate.
- [ ] Provider/model thực tế hỗ trợ số candidate mong muốn.
- [ ] Đã cấu hình options theo tài liệu của đúng provider và release.
- [ ] Đọc toàn bộ `ChatResponse.getResults()` khi cần nhiều phương án.
- [ ] Không nhầm candidate với chunk streaming hoặc lượt hội thoại.
- [ ] Có chính sách chọn, xếp hạng hoặc để người dùng lựa chọn.
- [ ] Mỗi candidate được kiểm tra nội dung, schema và trạng thái.
- [ ] Đã giới hạn chi phí, token, concurrency và thời gian xử lý.
- [ ] Đã xử lý trường hợp thiếu candidate, output rỗng hoặc lỗi một phần.
- [ ] Metadata usage được ghi nhận đúng, kể cả khi provider không cung cấp.

### Tóm tắt

`ChatResponse` chứa danh sách `Generation`; mỗi generation là một phương án đầu ra cho request. Một lần gọi thường trả một phương án, còn nhiều phương án chỉ có khi provider/model hỗ trợ và request được cấu hình phù hợp. Hãy duyệt toàn bộ `getResults()` khi cần nhiều candidate, kiểm tra từng output và chọn kết quả bằng chính sách rõ ràng. Nhiều generation khác với nhiều lượt hội thoại và khác với các chunk của streaming. Việc tạo nhiều phương án cũng cần kiểm soát chi phí, độ trễ, giới hạn provider và cách xử lý kết quả không hợp lệ.
