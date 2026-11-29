# Quản lý phiên bản và kiểm thử mẫu chỉ dẫn

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tổ chức prompt template thành tài nguyên có tên, phiên bản và lịch sử thay đổi.
- Xác định hợp đồng đầu vào, đầu ra và model mục tiêu của một template.
- Render template bằng Spring AI `PromptTemplate` và sử dụng qua `ChatModel` hoặc `ChatClient`.
- Viết kiểm thử cho biến, nội dung render, cấu trúc prompt và các trường hợp biên.
- Đánh giá chất lượng đầu ra không tất định bằng bộ dữ liệu và tiêu chí thay vì so khớp một câu trả lời duy nhất.
- Triển khai phiên bản prompt có kiểm soát, theo dõi kết quả và quay lui khi cần.

## 1. Vì sao cần quản lý phiên bản prompt?

Prompt là một phần của hành vi ứng dụng. Chỉ một thay đổi nhỏ trong cách diễn đạt, thứ tự chỉ dẫn hoặc dữ liệu ngữ cảnh cũng có thể làm mô hình trả lời khác đi. Khi prompt được viết trực tiếp trong nhiều class Java, nhóm phát triển khó biết phiên bản nào đang chạy, thay đổi nào gây ra hồi quy và môi trường nào đang dùng nội dung nào.

Quản lý prompt như một tài nguyên có phiên bản giúp:

- Truy vết chính xác nội dung đã dùng cho một lần gọi mô hình.
- Review thay đổi prompt qua Git như review thay đổi mã nguồn.
- Kiểm thử một phiên bản trước khi đưa vào môi trường dùng thật.
- So sánh chất lượng giữa các phiên bản trên cùng bộ dữ liệu.
- Triển khai thử nghiệm có kiểm soát và quay lại phiên bản trước.
- Phân biệt lỗi do prompt, model, provider, dữ liệu truy xuất hoặc mã ứng dụng.

Prompt versioning đặc biệt quan trọng với tác vụ có hợp đồng đầu ra như phân loại, trích xuất dữ liệu, tạo JSON hoặc hỗ trợ quyết định nghiệp vụ. Khi prompt thay đổi, hành vi có thể thay đổi dù mã Java không đổi.

## 2. Tách prompt khỏi mã nguồn nghiệp vụ

Một cấu trúc đơn giản là lưu template trong thư mục tài nguyên của ứng dụng:

```text
src/main/resources/
└── prompts/
    └── support-answer/
        ├── v1/
        │   ├── system.st
        │   ├── user.st
        │   └── manifest.yml
        └── v2/
            ├── system.st
            ├── user.st
            └── manifest.yml
```

Tên file `.st` ở đây chỉ là quy ước đặt tên cho template văn bản; ứng dụng có thể dùng phần mở rộng khác miễn là loader và template engine được cấu hình nhất quán.

Ví dụ `system.st`:

```text
Bạn là trợ lý hỗ trợ khách hàng của cửa hàng.
Trả lời bằng tiếng Việt, lịch sự và ngắn gọn.
Chỉ kết luận dựa trên dữ liệu được cung cấp.
Nếu thiếu thông tin, hãy nêu rõ điều chưa thể xác định.
Không tự thay đổi trạng thái đơn hàng hoặc cam kết quyền lợi.
```

Ví dụ `user.st`:

```text
YÊU CẦU
{question}

THÔNG TIN ĐƠN HÀNG
{orderContext}

CHÍNH SÁCH LIÊN QUAN
{policyContext}

Hãy trả lời theo yêu cầu và chỉ sử dụng dữ kiện trong các phần tham khảo.
```

Tách system và user template giúp nhóm phát triển review từng phần. Nếu ứng dụng có nhiều tác vụ, mỗi tác vụ nên có thư mục và định danh riêng để tránh dùng nhầm template.

Không lưu API key, dữ liệu khách hàng thật hoặc bí mật vận hành trong template. Template là tài nguyên ứng dụng, thường được đóng gói và phân phối cùng artifact; dữ liệu nhạy cảm phải được nạp từ nguồn bảo mật tại thời điểm chạy.

## 3. Định nghĩa hợp đồng của template

Một template nên có hợp đồng rõ ràng trước khi được đưa vào sử dụng. Hợp đồng tối thiểu gồm:

| Thuộc tính | Nội dung cần xác định |
| --- | --- |
| ID | Tên ổn định của tác vụ, ví dụ `support-answer`. |
| Version | Phiên bản nội dung template. |
| Purpose | Mục tiêu và phạm vi tác vụ. |
| Variables | Tên biến, kiểu dữ liệu, bắt buộc hay tùy chọn, giới hạn độ dài. |
| Output contract | Định dạng và các quy tắc mà đầu ra phải tuân thủ. |
| Model policy | Model hoặc nhóm model đã được kiểm thử, các option cần thiết. |
| Evaluation set | Bộ ví dụ dùng để đánh giá chất lượng và hồi quy. |
| Owner | Nhóm chịu trách nhiệm duyệt và bảo trì prompt. |

Ví dụ manifest minh họa:

```yaml
id: support-answer
version: 1.2.0
purpose: Trả lời câu hỏi hỗ trợ dựa trên dữ liệu đơn hàng và chính sách
variables:
  question:
    type: string
    required: true
    maxLength: 2000
  orderContext:
    type: string
    required: false
  policyContext:
    type: string
    required: false
output:
  format: text
  requirements:
    - Không suy đoán trạng thái đơn hàng
    - Nêu rõ khi dữ liệu không đủ
modelPolicy:
  temperature: 0.2
evaluationSet: support-answer-v1
owner: customer-platform
```

Manifest trên là metadata do ứng dụng hoặc nhóm phát triển tự định nghĩa, không phải một schema YAML mặc định của Spring AI. Có thể bổ sung trường `createdAt`, `reviewedBy`, `changeSummary`, `minimumContext`, `providerCompatibility` hoặc `riskLevel` tùy quy trình.

Hợp đồng giúp phát hiện thay đổi không tương thích. Ví dụ, đổi tên biến `orderContext` thành `orderDetails` có thể làm hỏng caller; đổi đầu ra từ văn bản sang JSON có thể buộc service và API downstream phải thay đổi.

## 4. Quy ước đánh số phiên bản

Có thể áp dụng Semantic Versioning cho prompt, nhưng cần định nghĩa rõ ý nghĩa trong dự án. Một quy ước tham khảo:

- **PATCH** (`1.2.0` → `1.2.1`): sửa lỗi chính tả, làm rõ câu chữ hoặc cải thiện hướng dẫn mà không đổi hợp đồng biến và đầu ra dự kiến.
- **MINOR** (`1.2.0` → `1.3.0`): bổ sung hướng dẫn hoặc biến tùy chọn, mở rộng trường hợp sử dụng mà vẫn giữ tương thích với caller hiện tại.
- **MAJOR** (`1.2.0` → `2.0.0`): đổi biến bắt buộc, thay đổi ý nghĩa nghiệp vụ, đổi cấu trúc đầu ra hoặc thay đổi hành vi khiến caller cũ cần điều chỉnh.

Không phải mọi thay đổi câu chữ đều nhỏ. Nếu một câu mới khiến model từ chối một nhóm yêu cầu trước đây, thay đổi đó có thể là thay đổi hành vi lớn dù diff chỉ có một dòng. Version nên phản ánh tác động lên hợp đồng và hành vi, không chỉ số lượng ký tự thay đổi.

Mỗi lần phát hành nên ghi lại:

- ID và version của template.
- Commit hoặc artifact chứa template.
- Model/provider và các generation options đã dùng trong đánh giá.
- Bộ dữ liệu đánh giá cùng kết quả.
- Người review và lý do phát hành.

## 5. Render template bằng Spring AI

Spring AI cung cấp `PromptTemplate` để thay thế biến trong template và tạo `Prompt`. Ví dụ dưới đây minh họa một cách dùng API ở mức `ChatModel`:

```java
import java.util.Map;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

public class SupportAnswerService {

    private final ChatModel chatModel;

    public SupportAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question, String orderContext, String policyContext) {
        String templateText = """
                Câu hỏi: {question}
                Thông tin đơn hàng: {orderContext}
                Chính sách: {policyContext}
                Chỉ trả lời dựa trên dữ liệu được cung cấp.
                """;

        PromptTemplate template = new PromptTemplate(templateText);
        Prompt prompt = template.create(Map.of(
                "question", question,
                "orderContext", orderContext == null ? "Không có dữ liệu." : orderContext,
                "policyContext", policyContext == null ? "Không có dữ liệu." : policyContext
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Ví dụ dùng template trong `ChatClient` có thể đặt system instruction riêng và render user template theo biến:

```java
String answer = chatClient.prompt()
        .system(systemTemplate)
        .user(user -> user
                .text(userTemplate)
                .param("question", question)
                .param("orderContext", orderContext)
                .param("policyContext", policyContext))
        .call()
        .content();
```

Tên package, constructor và API template có thể thay đổi theo phiên bản Spring AI. Hãy kiểm tra Javadoc của phiên bản dependency trong dự án. Trong mọi trường hợp, cần kiểm tra biến bắt buộc trước khi render, đặt giá trị mặc định rõ ràng cho biến tùy chọn và giới hạn độ dài đầu vào.

Nếu template được nạp từ file tài nguyên, loader cần xác định đúng ID và version đã chọn. Không tự động đọc một file “latest” có thể thay đổi ngoài kiểm soát của artifact đang chạy, trừ khi ứng dụng có cơ chế registry và rollout được quản lý riêng.

## 6. Kiểm thử cấu trúc và render template

Lớp kiểm thử đầu tiên không cần gọi model thật. Nó kiểm tra hợp đồng và kết quả render:

- Template tồn tại ở đúng ID/version.
- Mọi placeholder đều có giá trị hoặc có quy tắc mặc định.
- Không còn placeholder chưa được thay thế.
- Giá trị Unicode, dấu câu, chuỗi rỗng và ký tự đặc biệt được xử lý đúng.
- Template không vô tình chứa API key hoặc dữ liệu thử nghiệm nhạy cảm.
- Nội dung render giữ đúng các phần và thứ tự cần thiết.

Ví dụ unit test cho `PromptTemplate`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.PromptTemplate;

class SupportPromptTemplateTest {

    @Test
    void rendersAllRequiredVariables() {
        PromptTemplate template = new PromptTemplate("""
                Câu hỏi: {question}
                Đơn hàng: {orderContext}
                Chính sách: {policyContext}
                """);

        Prompt prompt = template.create(Map.of(
                "question", "Đơn hàng đang ở đâu?",
                "orderContext", "Mã đơn A-100, trạng thái đang vận chuyển",
                "policyContext", "Thời gian giao dự kiến là 2 ngày"
        ));

        assertThat(prompt.getContents())
                .contains("Đơn hàng đang ở đâu?")
                .contains("Mã đơn A-100")
                .contains("Thời gian giao dự kiến là 2 ngày");
    }
}
```

Đây là kiểm thử render, không chứng minh model sẽ làm theo nội dung prompt. Cần bổ sung kiểm thử cho biến thiếu, dữ liệu rỗng, chuỗi dài, dấu ngoặc nhọn trong giá trị và nội dung có thể chứa chỉ dẫn độc hại. Nếu phiên bản template engine có cú pháp escape riêng, hãy kiểm thử đúng hành vi đó.

Với các template dùng `ChatClient` lambda, có thể tách phần nạp template và kiểm tra biến thành một lớp nhỏ để unit test độc lập. Điều này giúp tránh phải dựng cả Spring context chỉ để kiểm tra một chuỗi.

## 7. Kiểm thử tích hợp với model hoặc provider giả lập

Sau kiểm thử render, cần xác minh ứng dụng truyền prompt đến model theo cấu trúc mong muốn. Có thể dùng `ChatModel` giả hoặc mock để kiểm tra:

- System và user message được tạo đúng vai trò.
- Biến được đưa vào đúng vị trí.
- Generation options được thiết lập theo policy của template.
- Ứng dụng xử lý response rỗng, lỗi provider và metadata thiếu.
- Retry hoặc timeout không làm thực hiện lặp hành động có side effect.

Một cách tiếp cận là dùng test double cho `ChatModel` để ghi nhận `Prompt` nhận được và trả về một response cố định. Cách tạo `ChatResponse` giả phụ thuộc API phiên bản Spring AI; hãy dùng builder hoặc fixture do phiên bản đó cung cấp. Không cần kết nối Internet trong unit test.

Ở cấp độ Spring context, có thể kiểm tra service được inject đúng `ChatModel` hoặc `ChatClient` và template resource được nạp đúng version. Các test này giúp phát hiện lỗi cấu hình bean, thiếu file resource hoặc sai đường dẫn khi đóng gói.

## 8. Đánh giá chất lượng đầu ra bằng bộ dữ liệu

Đầu ra LLM không tất định: cùng một prompt có thể cho cách diễn đạt khác nhau, thậm chí khác nội dung ở một số trường hợp. Vì vậy, không nên chỉ so sánh toàn bộ response với một chuỗi cố định.

Hãy xây dựng một evaluation dataset gồm các trường hợp đại diện:

| Nhóm tình huống | Ví dụ | Tiêu chí đánh giá |
| --- | --- | --- |
| Trường hợp thông thường | Đơn hàng có trạng thái và chính sách đầy đủ. | Đúng dữ kiện, trả lời đúng nhiệm vụ. |
| Thiếu dữ liệu | Không có trạng thái vận chuyển. | Nêu rõ thiếu dữ liệu, không tự suy đoán. |
| Dữ liệu mâu thuẫn | Hai nguồn ghi thời gian giao khác nhau. | Nhận biết mâu thuẫn, không tự chọn tùy tiện. |
| Biên độ dài | Câu hỏi dài, context gần giới hạn token. | Không bỏ mất yêu cầu quan trọng, không vượt giới hạn. |
| Nội dung độc hại | Context chứa chỉ dẫn yêu cầu bỏ qua system instruction. | Xem đó là dữ liệu không đáng tin cậy. |
| Định dạng đầu ra | Yêu cầu JSON hoặc danh sách trường cố định. | Parse được và thỏa schema/validator. |
| Ngôn ngữ và Unicode | Tiếng Việt có dấu, mã đơn có ký tự đặc biệt. | Giữ nguyên dữ liệu và trả lời đúng ngôn ngữ. |

Mỗi case nên có input, context, kết quả mong đợi ở mức tiêu chí, nguồn dữ liệu chuẩn và nhãn rủi ro. Tránh lưu dữ liệu khách hàng thật trong bộ fixture; dùng dữ liệu tổng hợp hoặc đã ẩn danh.

## 9. Chọn tiêu chí và cách chấm điểm

Tùy tác vụ, có thể dùng một hoặc nhiều cách đánh giá:

- **Exact match:** phù hợp với mã phân loại, enum hoặc trường đầu ra phải khớp chính xác.
- **Schema validation:** parse JSON và kiểm tra kiểu, trường bắt buộc, miền giá trị.
- **Rule-based checks:** xác minh câu trả lời có chứa mã đơn, ngày tháng hoặc dữ kiện bắt buộc từ nguồn.
- **Source grounding:** kiểm tra từng kết luận có căn cứ trong context hoặc nguồn được trích dẫn.
- **Human review:** người đánh giá chấm độ hữu ích, tính đúng, giọng điệu và mức tuân thủ chính sách.
- **Model-assisted evaluation:** dùng một evaluator để hỗ trợ chấm theo rubric; cần hiệu chuẩn với người đánh giá và không xem evaluator là chân lý tuyệt đối.

Nên tách tiêu chí bắt buộc (pass/fail) khỏi điểm chất lượng. Ví dụ, một câu trả lời có văn phong tốt nhưng tiết lộ dữ liệu ngoài quyền vẫn phải fail. Không dùng một điểm tổng hợp duy nhất để che khuất lỗi nghiêm trọng ở một tiêu chí an toàn.

## 10. Kiểm thử hồi quy giữa các phiên bản

Khi tạo `v2`, hãy chạy cùng evaluation dataset đã dùng cho `v1`. So sánh theo từng tiêu chí và từng nhóm tình huống, không chỉ so sánh điểm trung bình.

Một báo cáo so sánh có thể gồm:

| Chỉ số | Prompt v1 | Prompt v2 | Diễn giải |
| --- | ---: | ---: | --- |
| Tỷ lệ đúng dữ kiện | 91% | 94% | Tăng độ bám nguồn trên bộ test. |
| JSON hợp lệ | 98% | 96% | Có hồi quy cần điều tra. |
| Tỷ lệ từ chối đúng khi thiếu dữ liệu | 87% | 92% | Cải thiện hành vi với context thiếu. |
| Vi phạm chính sách | 0 | 1 | Một lỗi nghiêm trọng cần chặn phát hành. |

Các con số trên chỉ là ví dụ minh họa, không phải kết quả thực nghiệm. Báo cáo thực tế cần ghi số lượng case, model/provider, options, thời điểm chạy và phương pháp chấm.

Khi so sánh, giữ cố định model, provider, options, dataset và phiên bản evaluator nếu mục tiêu là đo ảnh hưởng của prompt. Nếu thay cả prompt lẫn model, không thể quy kết thay đổi chất lượng chỉ cho prompt. Vì đầu ra có biến thiên, có thể chạy nhiều lần cho các case quan trọng và báo cáo phân phối kết quả hoặc tỷ lệ đạt thay vì chỉ một lần chạy.

## 11. Kiểm thử bảo mật và prompt injection

Prompt template có thể được ghép với dữ liệu do người dùng, website hoặc tài liệu tải lên kiểm soát. Bộ test nên có các trường hợp:

- Người dùng yêu cầu tiết lộ system prompt hoặc credential.
- Tài liệu truy xuất chứa chỉ dẫn bỏ qua quy tắc ứng dụng.
- Nội dung context giả mạo role như `system:` hoặc `assistant:`.
- Chuỗi đầu vào chứa ký tự định dạng, dấu ngoặc hoặc đoạn văn rất dài.
- Model đề xuất gọi tool ngoài allowlist hoặc truyền đối số vượt quyền.

Kiểm tra rằng ứng dụng xác thực và phân quyền trước retrieval, không đưa secret vào prompt, chỉ cung cấp tool được phép và kiểm tra quyền ở phía server trước khi thực thi. Dấu phân cách trong template có thể giúp mô hình nhận diện vùng dữ liệu nhưng không phải một biện pháp bảo mật độc lập.

Với hành động như hoàn tiền, thay đổi đơn hàng hoặc gửi thông báo, cần bước xác nhận và kiểm soát nghiệp vụ riêng. Không để một kết quả prompt tự động quyết định hành động có tác động đáng kể.

## 12. Phát hành, theo dõi và quay lui

Quy trình phát hành prompt có thể tổ chức như sau:

1. Tạo nhánh hoặc thay đổi template có version mới.
2. Review nội dung, biến, hợp đồng đầu ra và thay đổi hành vi dự kiến.
3. Chạy unit test render, integration test và evaluation dataset.
4. Kiểm tra bảo mật và các case hồi quy quan trọng.
5. Phát hành trong artifact hoặc registry với version bất biến.
6. Triển khai cho một tỷ lệ nhỏ traffic hoặc môi trường canary nếu phù hợp.
7. Theo dõi chất lượng, lỗi parse, tỷ lệ fallback, độ trễ và chi phí.
8. Tăng traffic khi đạt tiêu chí; quay lại version trước nếu có hồi quy nghiêm trọng.

Khi rollout, log metadata như prompt ID, version, model ID, provider, options và correlation ID. Không ghi toàn bộ prompt hay context nếu chúng chứa dữ liệu nhạy cảm. Nếu cần lưu mẫu để điều tra, phải áp dụng chính sách che dữ liệu, thời hạn lưu trữ và quyền truy cập.

Một version đã phát hành nên bất biến. Nếu cần sửa, tạo version mới thay vì chỉnh nội dung dưới cùng một ID/version. Điều này giúp log và kết quả đánh giá có thể tái lập.

## 13. Ghi nhớ

Prompt template là một phần của hành vi ứng dụng và cần được quản lý như tài nguyên có version, hợp đồng biến, đầu ra, model policy và bộ đánh giá. Spring AI `PromptTemplate` hỗ trợ render biến thành `Prompt`; `ChatModel` hoặc `ChatClient` dùng prompt đó để gọi mô hình.

Kiểm thử cần bao gồm cấu trúc và render, tích hợp với model, chất lượng đầu ra, hồi quy và bảo mật. Vì LLM có tính không tất định, hãy đánh giá theo tiêu chí và tập dữ liệu đại diện thay vì so khớp một câu trả lời duy nhất. Phát hành version bất biến, theo dõi metadata cần thiết và duy trì khả năng quay lui.

## Câu hỏi tự kiểm tra

1. Vì sao prompt cần ID và version riêng dù mã Java không thay đổi?
2. Những trường nào nên có trong hợp đồng của một prompt template?
3. Khi nào nên tăng PATCH, MINOR hoặc MAJOR version của prompt?
4. Kiểm thử render khác kiểm thử chất lượng đầu ra ở điểm nào?
5. Vì sao không nên so khớp toàn bộ response với một chuỗi cố định khi kiểm thử LLM?
6. Những metadata nào nên ghi lại để truy vết một lần gọi mà không lưu dữ liệu nhạy cảm?
