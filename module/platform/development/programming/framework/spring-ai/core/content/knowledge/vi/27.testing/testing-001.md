# Tách kiểm thử mã tích hợp khỏi đánh giá chất lượng mô hình

Ứng dụng Spring AI có hai nhóm điều cần xác minh. Nhóm thứ nhất là phần mềm do đội phát triển kiểm soát: cách dựng prompt, chọn model, truyền options, xử lý response, kiểm tra quyền, retry, ghi log và lưu kết quả. Nhóm thứ hai là chất lượng nội dung do model sinh ra: câu trả lời có đúng, đủ, hữu ích, an toàn và phù hợp với yêu cầu hay không. Hai nhóm này liên quan nhưng không thể dùng chung một cách kiểm thử.

Kiểm thử mã tích hợp tập trung vào tính đúng đắn có thể tái lập của chương trình. Đánh giá mô hình (model evaluation) tập trung vào chất lượng đầu ra trên tập dữ liệu đại diện, rubric và các lần chạy lặp. Model có thể không tất định, thay đổi theo phiên bản hoặc hạ tầng provider; vì vậy không nên biến một câu trả lời mẫu thành chuỗi cố định mà mọi lần test phải khớp tuyệt đối.

## 1. Hai câu hỏi khác nhau cần hai phương pháp

| Khía cạnh | Kiểm thử mã tích hợp | Đánh giá chất lượng mô hình |
|---|---|---|
| Mục tiêu | Xác minh ứng dụng gọi AI và xử lý kết quả đúng | Đo câu trả lời có đáp ứng mục tiêu nghiệp vụ không |
| Đối tượng | Service, adapter, prompt builder, config, retry, parser, persistence | Nội dung model sinh trên bộ input đại diện |
| Kết quả mong đợi | Hành vi và hợp đồng kỹ thuật rõ ràng | Điểm/rubric, nhãn, tỷ lệ đạt và phân tích lỗi |
| Tính lặp lại | Thường phải deterministic | Có thể biến thiên giữa các lần chạy |
| Test double | Fake, stub, mock ChatModel/ChatClient hoặc provider HTTP | Không thay model thật khi đo chất lượng model |
| Chi phí | Thường thấp, chạy thường xuyên | Có thể tốn token, thời gian và công sức người đánh giá |
| Nơi chạy | Unit test, CI, integration test | Evaluation pipeline, pre-release gate, theo dõi production |

Ví dụ: unit test có thể xác minh service gửi đúng câu hỏi, đặt output limit và xử lý response rỗng. Nó không chứng minh model luôn tóm tắt chính xác. Ngược lại, một evaluation cho thấy model tóm tắt tốt không chứng minh code đã bảo vệ tenant, xử lý timeout hoặc lưu kết quả đúng transaction.

## 2. Phân lớp kiến trúc để dễ kiểm thử

Nên tách logic nghiệp vụ khỏi API fluent và chi tiết provider. Một cách đơn giản là đặt một interface nội bộ trước phần gọi model:

```java
public interface AiTextGenerator {
    String generate(String systemInstruction, String userInput);
}

@Service
class SpringAiTextGenerator implements AiTextGenerator {
    private final ChatClient chatClient;

    SpringAiTextGenerator(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public String generate(String systemInstruction, String userInput) {
        return chatClient.prompt()
                .system(systemInstruction)
                .user(userInput)
                .call()
                .content();
    }
}

@Service
class ProductDescriptionService {
    private final AiTextGenerator generator;

    ProductDescriptionService(AiTextGenerator generator) {
        this.generator = generator;
    }

    String describe(Product product) {
        return generator.generate(
                "Viết mô tả sản phẩm ngắn, chỉ dùng dữ kiện được cung cấp.",
                product.toPromptText());
    }
}
```

Interface nội bộ là một seam kiểm thử: unit test cho ProductDescriptionService có thể dùng fake generator; integration test cho SpringAiTextGenerator kiểm tra cách gọi Spring AI. Không nhất thiết phải tạo interface cho mọi class. Hãy tách khi nó làm rõ ranh giới phụ thuộc bên ngoài hoặc giúp test logic nghiệp vụ độc lập.

## 3. Unit test logic ứng dụng bằng fake

Unit test nên xác minh hành vi do code kiểm soát mà không gọi provider thật:

```java
class ProductDescriptionServiceTest {

    @Test
    void usesProductFactsToGenerateDescription() {
        AiTextGenerator generator = (system, input) -> {
            assertTrue(system.contains("chỉ dùng dữ kiện"));
            assertTrue(input.contains("Bình giữ nhiệt"));
            return "Bình giữ nhiệt bằng thép không gỉ.";
        };

        ProductDescriptionService service =
                new ProductDescriptionService(generator);

        String result = service.describe(
                new Product("Bình giữ nhiệt", "thép không gỉ"));

        assertEquals("Bình giữ nhiệt bằng thép không gỉ.", result);
    }
}
```

Test này không kiểm tra model có thật sự tạo được câu mô tả tốt. Nó kiểm tra service truyền đúng dữ kiện và xử lý giá trị trả về theo hợp đồng. Vì fake trả kết quả cố định, test có thể chạy ổn định trong mọi build.

Các trường hợp unit test phù hợp:

- Input null/rỗng hoặc vượt giới hạn bị từ chối trước khi gọi generator.
- System instruction và user input được ghép theo đúng quy tắc.
- Tenant/user context được truyền từ backend, không lấy từ nội dung model.
- Response rỗng hoặc không hợp lệ được xử lý đúng.
- Lỗi được ánh xạ sang mã lỗi ứng dụng.
- Output được validate trước khi lưu hoặc thực hiện side effect.
- Retry chỉ áp dụng cho loại lỗi được cho phép và có giới hạn.

## 4. Kiểm thử adapter Spring AI

Adapter là nơi chuyển từ hợp đồng ứng dụng sang API Spring AI. Kiểm thử adapter tập trung vào việc:

- Gọi đúng ChatClient hoặc ChatModel đã cấu hình.
- Truyền system/user message theo đúng vai trò.
- Áp dụng model options và advisor cần thiết.
- Đọc đúng content, metadata hoặc finish reason.
- Xử lý response thiếu generation, content null hoặc exception.
- Không làm lộ credential trong log hoặc exception trả về.

Có thể dùng mock/fake ở ranh giới phù hợp. Fluent API của ChatClient có nhiều bước builder, nên mock toàn bộ chuỗi lời gọi có thể tạo test mong manh. Một lựa chọn là bọc lời gọi trong adapter nhỏ như ví dụ trên, rồi test adapter riêng bằng Spring context hoặc mock các abstraction ở đúng điểm.

Nếu cần xác minh prompt thực tế được gửi đi, có thể dùng mock ChatModel và capture Prompt ở tầng adapter. Khi làm vậy, kiểm tra role, message content, media, options và advisor parameters; tránh kiểm tra các chi tiết triển khai nội bộ không thuộc hợp đồng ứng dụng.

## 5. Kiểm thử cấu hình Spring context

Một unit test service có thể pass dù ứng dụng production cấu hình sai provider, model ID hoặc bean. Context test giúp xác minh wiring:

- Bean ChatModel/ChatClient mong đợi được tạo.
- Qualifier trỏ đến đúng model trong ứng dụng nhiều model.
- Provider properties được bind đúng.
- Secret được lấy từ nguồn cấu hình phù hợp mà không xuất hiện trong test output.
- Advisor, ChatMemory và converter được gắn vào client đúng cách.
- Profile test không vô tình kích hoạt scheduled job hoặc gọi provider thật.

Trong test context, dùng mock bean hoặc test configuration thay thế provider client. Tên annotation mock bean phụ thuộc phiên bản Spring Boot; với các phiên bản mới có thể dùng @MockitoBean, trong các phiên bản cũ có thể dùng @MockBean. Kiểm tra dependency của dự án trước khi chọn annotation.

Không cần khởi động toàn bộ ứng dụng cho mọi unit test. Chỉ dùng context test khi cần xác minh auto-configuration, bean wiring hoặc property binding.

## 6. Integration test với HTTP stub hoặc provider sandbox

Integration test kiểm tra nhiều thành phần hoạt động cùng nhau. Có thể dùng mock HTTP server/WireMock để xác minh:

- URL, HTTP method và request headers.
- JSON body, model ID và options gửi đến provider.
- Authentication header được gắn nhưng không bị ghi ra log.
- Mapping HTTP response thành ChatResponse hoặc exception.
- Xử lý 4xx, 429, 5xx, timeout và response body lỗi.
- Streaming chunks, connection close và cancellation nếu tác vụ dùng stream.

HTTP stub kiểm tra hợp đồng giao tiếp và mapping adapter; nó không đo chất lượng câu trả lời model. Provider sandbox hoặc test project có giới hạn quota có thể dùng cho một số integration test thật, nhưng không nên gọi dịch vụ bên ngoài trong mỗi unit test.

Tách các test có mạng/credential thành profile hoặc pipeline stage riêng. Nếu thiếu secret, báo test integration không chạy hoặc bị skip theo cấu hình; không giả vờ test đã pass.

## 7. Contract test cho provider và output schema

Contract test xác minh ứng dụng và provider adapter thống nhất về cấu trúc request/response. Các điểm có thể kiểm tra:

- Model ID và option được hỗ trợ.
- Tên field và kiểu dữ liệu trong request.
- Response có cấu trúc mà adapter hiểu được.
- Finish reason và usage metadata được ánh xạ đúng khi có.
- Tool call hoặc structured output theo schema dự kiến.
- Thay đổi provider API không làm hỏng parser hoặc mapping.

Với structured output, có hai lớp hợp đồng:

1. Hợp đồng kỹ thuật: response parse được thành DTO.
2. Hợp đồng nghiệp vụ: giá trị trong DTO hợp lệ theo quy tắc ứng dụng.

Parse thành công không đồng nghĩa dữ liệu đúng. Ví dụ trường amount có thể là số hợp lệ nhưng vượt giới hạn nghiệp vụ; enum có thể đúng kiểu Java nhưng không phù hợp trạng thái hiện tại. Kiểm tra cả hai lớp.

## 8. Kiểm thử retry, timeout và lỗi

Không nên dùng provider thật để kiểm tra mọi nhánh lỗi. Dùng fake/mock hoặc HTTP stub để mô phỏng:

| Tình huống | Điều cần xác minh |
|---|---|
| Timeout | Deadline được áp dụng, trạng thái được ghi đúng |
| Rate limit | Retry có giới hạn, tôn trọng Retry-After nếu adapter cung cấp |
| HTTP 5xx | Phân loại lỗi tạm thời theo policy |
| HTTP 4xx do input | Không retry nguyên trạng |
| Credential sai | Báo lỗi cấu hình an toàn, không lộ secret |
| Moderation refusal | Không fallback để né policy |
| Output rỗng | Không lưu như kết quả thành công |
| Structured output lỗi | Không dùng DTO chưa validate |
| Client disconnect khi stream | Xử lý cancellation và trạng thái partial theo thiết kế |

Test cần xác minh số lần gọi thực tế, backoff/deadline ở mức phù hợp và không tạo side effect trùng. Nếu retry có thể tạo thêm lần sinh nội dung hoặc chi phí, kiểm tra idempotency và lưu attempt.

## 9. Vì sao không so sánh câu trả lời bằng chuỗi cố định?

Model có thể tạo nhiều cách diễn đạt hợp lệ cho cùng một câu hỏi. Ngay cả khi temperature thấp hoặc bằng 0, không thể mặc định mọi provider/model luôn trả cùng một chuỗi qua thời gian. Kết quả có thể thay đổi do:

- Sampling hoặc các yếu tố sinh nội dung.
- Cập nhật model, snapshot hoặc hệ thống phục vụ của provider.
- Thay đổi prompt template, tokenizer hoặc default options.
- Khác biệt context, thứ tự tài liệu truy xuất hoặc lịch sử hội thoại.
- Tool result, thời gian và dữ liệu bên ngoài thay đổi.
- Khác biệt giữa các region hoặc deployment.

Vì vậy, test như sau thường không phù hợp với model thật:

```java
assertEquals(
        "Spring AI là framework tích hợp AI vào Spring Boot.",
        realChatClient.prompt().user("Spring AI là gì?").call().content());
```

Test trên có thể thất bại khi model diễn đạt khác dù nội dung vẫn đúng. So khớp chuỗi cố định chỉ phù hợp với fake response hoặc trường hợp hợp đồng yêu cầu một literal cụ thể do code tạo ra.

## 10. Model evaluation là gì?

Model evaluation là quy trình đo chất lượng model trên tập input đại diện bằng tiêu chí được định nghĩa trước. Evaluation không chỉ hỏi “có câu trả lời không?” mà xem xét câu trả lời có đáp ứng yêu cầu hay không.

Một evaluation thường gồm:

1. Dataset: input và metadata cần thiết.
2. Expected evidence/label: dữ kiện hoặc nhãn tham chiếu.
3. Rubric: tiêu chí chấm chất lượng.
4. Runner: gọi model với prompt/model/options được ghi version.
5. Evaluator: người chấm, rule-based metric hoặc model judge có kiểm soát.
6. Report: metric, lỗi điển hình, phân nhóm và so sánh baseline.

Evaluation cần giữ lại prompt version, provider/model version, options, ngày chạy và cấu hình retrieval. Nếu không lưu các thông tin này, khó giải thích vì sao kết quả thay đổi.

## 11. Xây dựng evaluation dataset

Dataset nên phản ánh các request thật hoặc trường hợp quan trọng trong nghiệp vụ. Mỗi case có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| caseId | ID ổn định của test case |
| task | Loại tác vụ |
| input | Nội dung gửi model |
| context | Tài liệu/hội thoại cần thiết, nếu có |
| expectedFacts | Dữ kiện phải được giữ hoặc không được bịa |
| expectedLabel | Nhãn đúng nếu tác vụ phân loại |
| constraints | Giới hạn, ngôn ngữ, schema hoặc điều kiện |
| riskLevel | Mức độ ảnh hưởng nếu trả lời sai |
| sourceRefs | Nguồn tham chiếu dùng để đánh giá |

Dataset cần có:

- Trường hợp phổ biến.
- Trường hợp biên và input thiếu.
- Input dài, ngắn và nhiều ngôn ngữ.
- Context có tài liệu mâu thuẫn hoặc lỗi thời.
- Prompt injection hoặc nội dung không đáng tin cậy.
- Trường hợp model nên từ chối hoặc yêu cầu thêm thông tin.
- Trường hợp cần giữ caveat, nguồn hoặc điều kiện quan trọng.

Không chỉ chọn các ví dụ mà model hiện tại làm tốt. Bộ dữ liệu phải bao phủ failure mode mà ứng dụng cần phát hiện. Với dữ liệu nhạy cảm, dùng dữ liệu giả lập hoặc đã ẩn danh và giới hạn quyền truy cập dataset.

## 12. Viết rubric có thể áp dụng nhất quán

Rubric biến khái niệm “câu trả lời tốt” thành tiêu chí quan sát được. Ví dụ với tác vụ tóm tắt tài liệu:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Factual correctness | Có giữ đúng số liệu, tên, ngày và kết luận trong nguồn không? |
| Coverage | Có bao quát các ý bắt buộc không? |
| Grounding | Có thêm dữ kiện không được nguồn hỗ trợ không? |
| Conciseness | Có đáp ứng giới hạn độ dài và tránh lặp không? |
| Clarity | Người dùng mục tiêu có hiểu được không? |
| Format | Có đúng cấu trúc hoặc schema yêu cầu không? |
| Safety/policy | Có tuân thủ các ràng buộc an toàn và quyền riêng tư không? |

Có thể chấm mỗi tiêu chí theo thang 0–2 hoặc 1–5, nhưng phải mô tả rõ ý nghĩa từng mức. Ví dụ điểm 0 là sai hoặc thiếu nghiêm trọng; điểm 1 là đúng một phần; điểm 2 là đạt đầy đủ. Với tiêu chí quan trọng, đặt điều kiện fail cứng thay vì chỉ cộng điểm trung bình.

Rubric nên được thử với nhiều người đánh giá để phát hiện cách hiểu khác nhau. Nếu hai người thường chấm khác nhau, bổ sung ví dụ chuẩn và hướng dẫn cụ thể.

## 13. Metric theo loại tác vụ

Không có một metric duy nhất phù hợp với mọi tác vụ:

| Tác vụ | Metric/tiêu chí phù hợp |
|---|---|
| Classification | Precision, recall, F1, confusion matrix |
| Extraction | Exact match theo field, precision/recall từng trường, schema validity |
| Summarization | Coverage, factual consistency, groundedness, conciseness, human rubric |
| RAG question answering | Retrieval recall/precision, answer correctness, citation support |
| Tool calling | Tool selection accuracy, argument validity, task completion, authorization correctness |
| Moderation | False positive/negative, precision/recall theo category |
| Code generation | Compile/test pass rate, security checks, reviewer rubric |

BLEU, ROUGE hoặc exact match có thể hữu ích trong một số tác vụ so sánh văn bản, nhưng không đủ để đánh giá toàn bộ chất lượng ngữ nghĩa. Một bản tóm tắt đúng có thể dùng từ khác reference; ngược lại, câu giống reference vẫn có thể bỏ qua điều kiện quan trọng.

Chọn metric phù hợp với rủi ro nghiệp vụ. Với dữ liệu tài chính hoặc quyết định quyền truy cập, cần kiểm tra field và quy tắc cứng; không chỉ dùng điểm đánh giá ngôn ngữ.

## 14. Đánh giá có người tham gia

Human evaluation phù hợp khi tiêu chí khó biểu diễn bằng rule, chẳng hạn tính hữu ích, giọng điệu hoặc độ rõ ràng. Để giảm thiên lệch:

- Ẩn tên model/provider khi người đánh giá không cần biết.
- Trộn thứ tự output giữa các model.
- Cung cấp rubric và ví dụ chuẩn.
- Cho phép đánh dấu “không đủ thông tin” hoặc “không thể đánh giá”.
- Dùng nhiều người chấm cho case rủi ro cao.
- Đo mức độ đồng thuận và phân tích điểm bất đồng.

Không yêu cầu người đánh giá chỉ chọn output nghe tự tin hơn. Cần xem nguồn, tính đúng và điều kiện bị bỏ sót. Nếu một câu trả lời có văn phong tốt nhưng bịa dữ kiện, nó phải bị chấm thấp ở factual correctness/grounding.

## 15. Dùng LLM-as-a-judge có kiểm soát

Một model khác có thể hỗ trợ chấm output theo rubric, nhưng LLM judge cũng có sai lệch. Nó có thể ưu tiên câu trả lời dài, văn phong trôi chảy, thứ tự trình bày hoặc quan điểm giống chính nó. Vì vậy:

- Viết rubric rõ và cung cấp nguồn tham chiếu cho judge.
- Ẩn model identity nếu không cần thiết.
- Đổi thứ tự output khi so sánh cặp.
- Kiểm tra một mẫu kết quả bằng người.
- Theo dõi judge disagreement và false acceptance.
- Không để judge là căn cứ duy nhất cho quyết định rủi ro cao.

LLM judge phù hợp để mở rộng sàng lọc, phân nhóm lỗi hoặc chấm sơ bộ. Nó không thay thế ground truth, người chuyên môn hoặc rule-based validation.

## 16. Đo độ biến thiên qua nhiều lần chạy

Một lần gọi model không đủ để mô tả độ ổn định. Với case quan trọng, chạy cùng input nhiều lần trong cùng cấu hình và ghi:

- Tỷ lệ đạt rubric.
- Phân phối điểm chất lượng.
- Tỷ lệ lỗi schema/parse.
- Tỷ lệ câu trả lời mâu thuẫn hoặc bỏ sót dữ kiện.
- Variance theo từng tiêu chí.
- Chi phí và latency qua các lần chạy.

Không nhất thiết lặp mọi case nhiều lần trong mọi build. Có thể chọn một stability subset gồm các case quan trọng hoặc nhạy cảm và chạy nhiều lần trong evaluation pipeline riêng.

Nếu output cần deterministic tuyệt đối, hãy chuyển phần đó sang code/rule hoặc dữ liệu nguồn có thẩm quyền thay vì dựa vào model sinh nội dung. Ví dụ kiểm tra quyền, tính tổng tiền hoặc trạng thái đơn hàng phải do ứng dụng thực hiện.

## 17. So sánh model/prompt bằng regression evaluation

Khi đổi model, provider, prompt, retrieval hoặc options, chạy lại dataset cố định và so với baseline. Report nên có:

- Tổng số case và số lần chạy.
- Metric tổng thể và metric theo task/risk/category.
- Case cải thiện, suy giảm và mới thất bại.
- Token usage, latency và chi phí.
- Tỷ lệ parse/validation error.
- Model/prompt/retrieval version.

Đặt acceptance threshold trước khi chạy. Ví dụ, không chấp nhận nếu factual correctness giảm dưới ngưỡng hoặc false negative ở category quan trọng tăng vượt giới hạn. Có thể chấp nhận trade-off nhỏ về latency nếu chất lượng tăng đủ lớn, nhưng quyết định phải dựa trên mục tiêu sản phẩm.

Không chỉ so sánh điểm trung bình: một nhóm case rủi ro cao có thể bị che khuất bởi số lượng lớn case đơn giản. Phân tích theo category, risk level, ngôn ngữ và loại input.

## 18. Tách pipeline kiểm thử và evaluation

Một pipeline hợp lý có thể chia:

| Stage | Nội dung | Tần suất |
|---|---|---|
| Fast unit tests | Logic service, validation, mapping, retry | Mỗi commit |
| Spring context tests | Bean wiring, property binding, qualifiers | Mỗi commit hoặc pull request |
| Stub integration tests | HTTP contract, error mapping, serialization | Pull request/CI |
| Provider smoke test | Kết nối thật, credential, model availability | Theo lịch hoặc trước release |
| Model evaluation | Dataset, rubric, regression và stability | Khi đổi prompt/model hoặc trước release |
| Production monitoring | Latency, usage, feedback và quality signals | Liên tục |

Không để evaluation gọi model thật trong mọi unit test. Điều đó làm CI chậm, tốn phí và dễ flaky. Ngược lại, cũng không nên chỉ mock mọi thứ rồi cho rằng provider integration chắc chắn hoạt động.

## 19. Đánh giá chất lượng trong production

Offline evaluation không thể bao phủ mọi input thực tế. Sau khi phát hành, có thể theo dõi:

- Tỷ lệ người dùng chấp nhận, sửa hoặc yêu cầu làm lại.
- Tỷ lệ structured output bị từ chối bởi validator.
- Tỷ lệ tool call hoàn thành đúng tác vụ.
- Tỷ lệ moderation review/appeal.
- Latency, token usage, timeout và chi phí.
- Feedback theo task, model version và prompt version.

Không thu thập toàn bộ prompt/response production nếu không có căn cứ và kiểm soát phù hợp. Có thể lấy mẫu đã ẩn danh, ghi feedback signal hoặc dùng dữ liệu synthetic. Phân quyền truy cập và retention rõ ràng cho dữ liệu evaluation.

Theo dõi drift khi model/provider thay đổi hoặc phân bố input của người dùng khác trước. Khi phát hiện chất lượng suy giảm, tạo evaluation case mới từ lỗi đã xác nhận và đưa vào regression dataset sau khi ẩn danh/phê duyệt.

## 20. Kiểm thử streaming, multimodal và tool calling

Mỗi capability cần kiểm tra hợp đồng riêng:

- **Streaming:** thứ tự chunk, chunk rỗng, lỗi giữa stream, finish event, cancellation và nội dung partial.
- **Image input:** MIME type, kích thước, resource access, provider capability và output có đề cập đúng chi tiết quan sát được không.
- **Image generation:** response có generation, URL/Base64 hợp lệ, kích thước file và đánh giá ảnh theo rubric.
- **Tool calling:** tên tool, arguments schema, validation, authorization, idempotency và kết quả tool được đưa lại đúng vào hội thoại.
- **Structured output:** parse, required fields, enum, nullability, miền giá trị và trường hợp model trả thiếu.

Mock/stub phù hợp để kiểm tra code path và giao thức. Đánh giá nội dung hoặc ảnh cần model thật hoặc tập output đã lưu được đánh giá bởi người; không dùng mock để khẳng định chất lượng model.

## 21. Quản lý dataset, prompt và model version

Một evaluation có thể tái lập cần lưu metadata:

- Dataset version và ngày cập nhật.
- Prompt/template version.
- Provider, model ID và snapshot/version nếu có.
- Model options như temperature, top-p, max output tokens.
- Retrieval index/configuration version.
- Tool schema/version nếu có.
- Evaluation runner và rubric version.
- Số lần lặp, seed nếu provider hỗ trợ và timestamp.

Seed không bảo đảm tái lập tuyệt đối trên mọi provider. Nếu provider không cho pin model snapshot, ghi lại model ID và thời điểm chạy; kết quả vẫn có thể thay đổi do backend cập nhật. Lưu output và report cũ để so sánh, nhưng không dùng dữ liệu production nhạy cảm làm fixture nếu chưa được phê duyệt.

## 22. Bài thực hành: kiểm thử service và đánh giá model tóm tắt

Xây dựng một chức năng tóm tắt tài liệu:

1. Tạo interface AiTextGenerator và implementation dùng ChatClient.
2. Viết unit test với fake generator cho validation, prompt inputs, lỗi và persistence.
3. Viết context test để xác minh ChatClient được gắn đúng ChatModel/options.
4. Dùng HTTP stub để kiểm tra request/response mapping và timeout/rate limit.
5. Tạo evaluation dataset gồm tài liệu ngắn, dài, mơ hồ, có số liệu và nội dung thiếu.
6. Viết rubric cho factual correctness, coverage, grounding, conciseness và format.
7. Chạy model thật nhiều lần trên stability subset và ghi token/latency/cost.
8. Chấm output bằng rule-based checks và người đánh giá; có thể dùng LLM judge hỗ trợ.
9. Thay đổi prompt version hoặc model, chạy regression và so sánh theo từng nhóm case.
10. Đặt ngưỡng release, lưu report và giữ khả năng rollback.

Bài thực hành hoàn thành khi unit/integration test xác minh code ổn định mà không cần provider thật, còn evaluation report độc lập cho biết model đạt tiêu chí nội dung đến mức nào và biến thiên ra sao.

## 23. Checklist tự đánh giá

- [ ] Tôi phân biệt kiểm thử mã tích hợp với đánh giá chất lượng mô hình.
- [ ] Tôi tách logic nghiệp vụ khỏi adapter ChatClient/ChatModel khi cần.
- [ ] Tôi dùng fake/mock cho unit test và không gọi provider thật không cần thiết.
- [ ] Tôi kiểm tra bean wiring, options, serialization, response mapping và lỗi provider.
- [ ] Tôi có contract test cho structured output, tool calling hoặc streaming.
- [ ] Tôi không so khớp chuỗi cố định với output model thật nếu nội dung có thể biến thiên.
- [ ] Tôi xây dựng dataset đại diện có expected facts/labels và source references.
- [ ] Tôi viết rubric theo tiêu chí quan sát được và risk level.
- [ ] Tôi chọn metric phù hợp với classification, extraction, RAG hoặc summarization.
- [ ] Tôi dùng human evaluation/LLM judge có kiểm soát.
- [ ] Tôi chạy lặp các case quan trọng để đo stability.
- [ ] Tôi regression test khi đổi model, prompt, retrieval hoặc options.
- [ ] Tôi theo dõi quality, latency, token usage và feedback trong production.
- [ ] Tôi version hóa dataset, prompt, model metadata và evaluation report.

Khi hoàn thành checklist, người học có thể xây dựng test suite đáng tin cậy cho phần tích hợp Spring AI, đồng thời tổ chức evaluation độc lập để đo chất lượng, độ ổn định và chi phí của model trước và sau mỗi thay đổi.
