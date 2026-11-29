# Chia tác vụ phức tạp thành các bước có thể kiểm chứng

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Nhận biết khi nào một yêu cầu AI cần được chia thành nhiều bước.
- Phân rã mục tiêu lớn thành các tác vụ nhỏ có đầu vào, đầu ra và điều kiện hoàn thành rõ ràng.
- Xác định thứ tự phụ thuộc, bước nào có thể chạy độc lập và bước nào cần kiểm tra trước khi tiếp tục.
- Điều phối các bước bằng service Spring Boot kết hợp `ChatClient`, `ChatModel` và structured output.
- Xử lý lỗi, retry, lưu trạng thái và đánh giá kết quả mà không giao quyền nghiệp vụ cho model.

## Vì sao cần chia tác vụ phức tạp?

Một yêu cầu như “đọc ticket, kiểm tra chính sách, xác định mức độ ưu tiên và trả lời khách hàng” chứa nhiều công việc khác nhau. Model cần hiểu nội dung ticket, phân loại vấn đề và tạo bản nháp. Ứng dụng cần truy xuất chính sách hiện hành, xác thực quyền truy cập và kiểm tra các thông tin trước khi gửi phản hồi.

Nếu yêu cầu tất cả trong một prompt, model phải xử lý nhiều mục tiêu cùng lúc. Khi kết quả sai, khó xác định lỗi đến từ bước hiểu dữ liệu, phân loại, tra cứu chính sách hay tạo câu trả lời. Đầu ra cũng dễ trở thành một đoạn văn khó kiểm tra bằng code.

Chia tác vụ thành các bước có thể kiểm chứng giúp mỗi bước có một mục tiêu hẹp, một hợp đồng đầu ra và một điểm kiểm tra. Ứng dụng có thể phát hiện lỗi sớm, chạy lại đúng bước cần thiết, theo dõi tiến trình và quyết định có được phép tiếp tục hay cần người kiểm tra.

Spring AI cung cấp API để gọi model và chuyển kết quả thành kiểu Java. Việc điều phối quy trình nhiều bước thường do service hoặc workflow layer của ứng dụng đảm nhiệm. `ChatClient` không tự biến một prompt dài thành một quy trình nghiệp vụ đáng tin cậy.

## Khi nào nên phân rã?

Nên xem xét chia nhỏ khi yêu cầu có một hoặc nhiều dấu hiệu:

- Có nhiều đầu ra khác nhau, ví dụ vừa trích xuất dữ kiện, vừa phân loại, vừa tạo nội dung.
- Một bước cần dữ liệu từ hệ thống khác như database, kho tài liệu hoặc API nội bộ.
- Có bước phải kiểm tra điều kiện trước khi tiếp tục.
- Một số bước cần model hoặc tham số khác nhau.
- Kết quả cần được review, phê duyệt hoặc lưu vết.
- Nếu một bước thất bại, cần retry hoặc tiếp tục lại mà không chạy lại toàn bộ quy trình.

Không cần chia một tác vụ đơn giản thành nhiều lần gọi model. Mỗi lần gọi thêm độ trễ, chi phí và một điểm có thể phát sinh lỗi. Hãy ưu tiên xử lý bằng Java khi quy tắc có thể biểu diễn rõ ràng và kết quả cần tính chính xác.

## Quy trình phân rã một yêu cầu

Có thể dùng các bước sau để thiết kế quy trình:

1. **Xác định kết quả cuối:** người dùng hoặc hệ thống cần nhận được gì?
2. **Liệt kê đầu vào và nguồn:** dữ liệu nào đã có, dữ liệu nào phải truy xuất?
3. **Tách các hành động khác nhau:** trích xuất, phân loại, tra cứu, tính toán, soạn thảo, kiểm tra.
4. **Xác định phụ thuộc:** bước nào cần kết quả của bước trước? Bước nào có thể chạy song song?
5. **Định nghĩa hợp đồng từng bước:** kiểu dữ liệu đầu vào, kiểu đầu ra, ràng buộc và điều kiện hoàn thành.
6. **Đặt điểm kiểm chứng:** kiểm tra cấu trúc, miền giá trị, dữ kiện và quyền trước khi dùng kết quả.
7. **Quy định lỗi và nhánh xử lý:** retry, yêu cầu bổ sung thông tin, chuyển review hoặc dừng quy trình.

Mỗi bước nên trả lời được ba câu hỏi: nó nhận gì, tạo ra gì và điều kiện nào cho phép bước tiếp theo chạy.

## Ví dụ: xử lý một ticket hỗ trợ khách hàng

Yêu cầu tổng thể: đọc ticket, xác định nhóm xử lý, tra cứu chính sách và soạn bản nháp phản hồi cho nhân viên hỗ trợ.

Có thể phân rã thành:

| Bước | Tác vụ | Đầu ra | Cách kiểm chứng |
|---|---|---|---|
| 1. Trích xuất | Lấy vấn đề, sản phẩm và dữ kiện được khách hàng nêu. | `TicketFacts` | Trường bắt buộc, độ dài và nguồn dữ kiện. |
| 2. Phân loại | Chọn category, urgency và cờ cần review. | `TicketClassification` | Category/urgency thuộc enum cho phép. |
| 3. Tra cứu | Tìm chính sách phù hợp với category và phiên bản hiện hành. | `PolicyContext` | Truy vấn bằng service có quyền; xác minh policy ID và hiệu lực. |
| 4. Soạn thảo | Tạo bản nháp dựa trên dữ kiện và chính sách đã truy xuất. | `ReplyDraft` | Không thêm cam kết hoặc thông tin ngoài nguồn. |
| 5. Kiểm tra | Kiểm tra bản nháp và quyết định trạng thái. | `ReviewDecision` | Quy tắc nghiệp vụ và yêu cầu phê duyệt. |

Luồng phụ thuộc:

```mermaid
flowchart TD
    A[Nhận ticket] --> B[Trích xuất dữ kiện]
    B --> C{Dữ kiện hợp lệ?}
    C -- Không --> H[Yêu cầu bổ sung hoặc review]
    C -- Có --> D[Phân loại ticket]
    D --> E{Category và urgency hợp lệ?}
    E -- Không --> H
    E -- Có --> F[Ứng dụng tra cứu chính sách]
    F --> G[Model soạn bản nháp]
    G --> I[Kiểm tra nội dung và quy tắc]
    I --> J{Đạt điều kiện?}
    J -- Không --> H
    J -- Có --> K[Chờ nhân viên phê duyệt]
```

Tra cứu chính sách là bước do ứng dụng thực hiện bằng nguồn dữ liệu có thẩm quyền. Model có thể giúp xác định category để chọn truy vấn, nhưng không nên tự bịa nội dung chính sách hoặc coi kiến thức đã học là chính sách hiện hành.

## Hợp đồng đầu vào và đầu ra cho từng bước

Đầu ra của bước trước thường trở thành đầu vào của bước sau. Vì vậy, không nên truyền một đoạn văn tự do nếu bước tiếp theo cần các trường cụ thể.

Ví dụ định nghĩa kiểu dữ liệu:

```java
public record TicketFacts(
    String issue,
    String product,
    boolean mentionsPayment,
    List<String> missingInformation
) {}

public enum TicketCategory {
    BILLING, LOGIN, DELIVERY, OTHER
}

public enum Urgency {
    LOW, MEDIUM, HIGH
}

public record TicketClassification(
    TicketCategory category,
    Urgency urgency,
    boolean needsHumanReview,
    String rationale
) {}

public record ReplyDraft(
    String subject,
    String body,
    List<String> policyReferences
) {}
```

Các kiểu Java làm rõ hợp đồng giữa những bước. Dùng enum giúp giới hạn miền giá trị ở tầng ứng dụng. Nếu model trả giá trị không chuyển đổi được hoặc thiếu trường bắt buộc, bước kiểm tra phải từ chối kết quả thay vì âm thầm chọn một giá trị mặc định.

## Tạo từng bước bằng `ChatClient`

Một bước model nên có prompt riêng, chỉ nhận dữ liệu cần thiết và trả một kiểu đầu ra rõ ràng.

Ví dụ bước trích xuất:

```java
TicketFacts facts = chatClient.prompt()
    .system("""
        Trích xuất dữ kiện được nêu trực tiếp trong ticket.
        Không suy đoán thông tin không xuất hiện.
        Nếu thiếu dữ kiện, ghi vào missingInformation.
        """)
    .user(ticketText)
    .call()
    .entity(TicketFacts.class);
```

Ví dụ bước phân loại nhận dữ kiện đã trích xuất:

```java
TicketClassification classification = chatClient.prompt()
    .system("""
        Phân loại ticket theo category và urgency.
        Chỉ dùng các giá trị enum được định nghĩa.
        Nếu thông tin mơ hồ hoặc có rủi ro, đặt needsHumanReview=true.
        """)
    .user(user -> user
        .text("Phân loại dữ kiện ticket sau: {facts}")
        .param("facts", facts.toString()))
    .call()
    .entity(TicketClassification.class);
```

`entity(...)` yêu cầu Spring AI chuyển đầu ra thành kiểu Java. Đây là bước chuyển đổi, không phải bằng chứng dữ liệu đã đúng. Ứng dụng vẫn phải kiểm tra null, enum, độ dài và các quan hệ nghiệp vụ trước khi tiếp tục.

Với dữ liệu phức tạp, không nên dựa vào `toString()` của record làm hợp đồng serialization lâu dài. Hãy tạo JSON hoặc một biểu diễn rõ ràng có tên trường để prompt dễ đọc và ổn định. Ví dụ có thể dùng Jackson `ObjectMapper` để serialize `facts` thành JSON trước khi truyền vào template.

## Điều phối các bước trong service

Một orchestrator service điều phối trình tự, gọi các thành phần phù hợp và quyết định khi nào dừng. Ví dụ dưới đây minh họa cấu trúc tổng quát:

```java
@Service
public class TicketWorkflowService {

    private final TicketExtractionService extractionService;
    private final TicketClassificationService classificationService;
    private final PolicyService policyService;
    private final ReplyDraftService replyDraftService;
    private final TicketValidator validator;

    public TicketWorkflowService(
        TicketExtractionService extractionService,
        TicketClassificationService classificationService,
        PolicyService policyService,
        ReplyDraftService replyDraftService,
        TicketValidator validator
    ) {
        this.extractionService = extractionService;
        this.classificationService = classificationService;
        this.policyService = policyService;
        this.replyDraftService = replyDraftService;
        this.validator = validator;
    }

    public WorkflowResult process(String ticketText) {
        TicketFacts facts = extractionService.extract(ticketText);
        validator.validateFacts(facts);

        TicketClassification classification =
            classificationService.classify(facts);
        validator.validateClassification(classification);

        if (classification.needsHumanReview()) {
            return WorkflowResult.needsReview(facts, classification);
        }

        PolicyContext policy = policyService.findCurrentPolicy(
            classification.category()
        );

        ReplyDraft draft = replyDraftService.create(facts, policy);
        validator.validateDraft(draft, facts, policy);

        return WorkflowResult.readyForApproval(
            facts, classification, policy, draft
        );
    }
}
```

Các service và kiểu `WorkflowResult` trong ví dụ là thành phần do ứng dụng định nghĩa. Ý chính là orchestrator kiểm tra đầu ra sau mỗi bước và dừng khi điều kiện không đạt. Nếu ticket cần review, không tiếp tục soạn phản hồi như thể phân loại đã chắc chắn.

## Xác định bước nào có thể chạy song song

Hai bước có thể chạy song song nếu chúng độc lập về dữ liệu và không cần kết quả của nhau. Ví dụ, sau khi nhận ticket, ứng dụng có thể trích xuất thông tin sản phẩm và phát hiện ngôn ngữ độc lập nếu cả hai chỉ cần văn bản gốc. Ngược lại, tra cứu chính sách theo category phải chờ bước phân loại.

Có thể mô tả phụ thuộc bằng đồ thị:

```mermaid
flowchart LR
    A[Ticket gốc] --> B[Trích xuất facts]
    A --> C[Nhận diện ngôn ngữ]
    B --> D[Phân loại]
    D --> E[Tra cứu chính sách]
    B --> F[Kiểm tra dữ kiện]
    C --> G[Chọn ngôn ngữ phản hồi]
    E --> H[Soạn phản hồi]
    F --> H
    G --> H
```

Nếu các bước độc lập cần gọi model, có thể thực thi bằng `CompletableFuture`, Reactor hoặc cơ chế điều phối của ứng dụng. Chỉ chạy song song khi có giới hạn concurrency, timeout và xử lý lỗi rõ ràng. Song song hóa không làm giảm chi phí model; nó có thể tăng số request đồng thời và chạm rate limit sớm hơn.

Không chạy song song những thao tác ghi dữ liệu hoặc thay đổi trạng thái nếu thứ tự của chúng ảnh hưởng đến kết quả nghiệp vụ.

## Kiểm chứng ở giữa quy trình

Điểm kiểm chứng là điều kiện phải đạt trước khi dùng đầu ra ở bước tiếp theo. Có thể chia thành các lớp:

| Lớp kiểm tra | Ví dụ | Nơi thực hiện phù hợp |
|---|---|---|
| Cấu trúc | JSON parse được, đủ trường, kiểu dữ liệu đúng. | Converter, Bean Validation hoặc validator. |
| Miền giá trị | Category nằm trong enum, urgency nằm trong tập cho phép. | Java domain/service. |
| Nhất quán | Ngày kết thúc không trước ngày bắt đầu; tổng dòng khớp tổng hóa đơn. | Logic Java hoặc hệ thống nguồn. |
| Nguồn dữ liệu | Policy ID tồn tại và còn hiệu lực. | Repository hoặc service có thẩm quyền. |
| Quyền hạn | Người dùng được phép xem ticket hoặc gửi phản hồi. | Security/backend. |
| Chất lượng nội dung | Bản nháp không thêm cam kết ngoài chính sách. | Rule-based checks và/hoặc người review. |

Model có thể đề xuất dữ kiện hoặc phân loại. Các phép tính, kiểm tra enum, xác minh policy, authorization và quyết định thực thi nên được xử lý bằng code hoặc nguồn dữ liệu có thẩm quyền.

## Xử lý lỗi, retry và tiếp tục quy trình

Trong một quy trình nhiều bước, lỗi có thể xuất hiện ở bất kỳ giai đoạn nào:

- Model timeout hoặc provider trả rate limit.
- Đầu ra không parse được hoặc thiếu trường.
- Dữ kiện mâu thuẫn hoặc không đủ để tiếp tục.
- Hệ thống nguồn không tìm thấy chính sách.
- Bản nháp không vượt qua validation.
- Người dùng không có quyền thực hiện hành động tiếp theo.

Không nên retry mọi lỗi giống nhau. Lỗi mạng tạm thời có thể retry với backoff và số lần giới hạn. Lỗi đầu ra không hợp lệ có thể yêu cầu một lần sửa định dạng có giới hạn hoặc chuyển review. Lỗi quyền truy cập phải dừng ngay. Dữ liệu thiếu cần yêu cầu bổ sung thay vì gọi model lặp lại cùng một đầu vào.

Với quy trình kéo dài, lưu trạng thái từng bước:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Chưa bắt đầu. |
| `RUNNING` | Đang thực hiện. |
| `SUCCEEDED` | Hoàn thành và vượt qua kiểm chứng. |
| `FAILED` | Thất bại kỹ thuật hoặc kết quả không hợp lệ. |
| `NEEDS_INPUT` | Cần dữ liệu bổ sung. |
| `NEEDS_REVIEW` | Cần người có thẩm quyền xem xét. |
| `SKIPPED` | Không cần chạy do nhánh điều kiện. |

Lưu đầu vào, đầu ra đã giảm nhạy cảm, phiên bản prompt, model, thời gian, lỗi và trạng thái theo request ID. Nếu cần chạy lại, chỉ chạy lại bước có thể retry và các bước phụ thuộc của nó. Dùng idempotency key cho thao tác ghi để tránh tạo bản ghi hoặc hành động trùng lặp.

## Phân biệt orchestration với việc yêu cầu model tự lập kế hoạch

Có thể yêu cầu model đề xuất các bước, nhưng ứng dụng không nên giao toàn bộ quyền điều phối cho một đoạn văn tự do do model sinh ra. Một kế hoạch có thể thiếu bước, gọi công cụ không phù hợp hoặc tạo vòng lặp không kết thúc.

Với quy trình quan trọng, hãy định nghĩa các bước hợp lệ trong code hoặc workflow configuration. Model có thể hỗ trợ phân loại, trích xuất hoặc đề xuất bước tiếp theo trong một tập lựa chọn giới hạn. Orchestrator của ứng dụng kiểm tra lựa chọn đó và áp dụng quy tắc chuyển trạng thái.

Không cần yêu cầu model tiết lộ toàn bộ suy nghĩ nội bộ. Nếu cần khả năng giải thích, hãy yêu cầu kết quả ngắn gọn có thể kiểm tra như dữ kiện được dùng, nguồn tham chiếu, lý do chọn nhãn và mức độ cần review. Đây là thông tin phục vụ đánh giá đầu ra, không phải bản ghi suy luận ẩn của model.

## Kiểm thử một quy trình nhiều bước

Kiểm thử nên bao phủ từng bước riêng lẻ và toàn bộ luồng:

1. **Unit test từng bước:** đầu vào hợp lệ, thiếu trường, dữ liệu dài và nội dung mâu thuẫn.
2. **Test hợp đồng:** đầu ra của bước trước có thể được bước sau tiêu thụ; enum và schema được kiểm tra.
3. **Test nhánh:** needs review, thiếu policy, không đủ dữ kiện và lỗi quyền đều dừng đúng vị trí.
4. **Test retry:** lỗi tạm thời được retry có giới hạn; lỗi không thể retry không tạo vòng lặp.
5. **Test tiếp tục:** workflow có thể tiếp tục từ checkpoint mà không lặp thao tác đã hoàn thành.
6. **Test concurrency:** các bước độc lập chạy song song trong giới hạn; bước phụ thuộc chờ đúng kết quả.
7. **Integration/evaluation:** chạy với provider thật trên bộ dữ liệu đại diện để đánh giá chất lượng từng bước và kết quả cuối.

Vì model có đầu ra không tất định, không nên chỉ so sánh nguyên văn response. Hãy kiểm tra cấu trúc, miền giá trị, dữ kiện bắt buộc, quyết định nhánh và tiêu chí chất lượng. Ghi lại model, prompt version và cấu hình để có thể so sánh khi thay đổi.

## Quan sát và chi phí của quy trình

Mỗi bước model bổ sung độ trễ và chi phí. Nên ghi nhận theo từng bước thay vì chỉ đo tổng thời gian:

- Tên bước và phiên bản prompt.
- Provider/model được sử dụng.
- Thời gian xử lý và số lần retry.
- Token usage hoặc metadata usage nếu provider trả về.
- Trạng thái validation và loại lỗi.
- Request ID, conversation ID hoặc workflow ID đã được kiểm soát quyền.

Tránh ghi toàn bộ ticket, prompt hoặc dữ liệu khách hàng vào log nếu không cần. Có thể ghi ID tham chiếu và metadata đã giảm nhạy cảm để điều tra. Theo dõi tỷ lệ bước cần review, tỷ lệ đầu ra không hợp lệ và chi phí trên mỗi workflow để biết bước nào cần cải thiện hoặc có thể thay bằng logic xác định.

## Checklist thiết kế quy trình

- [ ] Kết quả cuối và người sử dụng được xác định rõ.
- [ ] Mỗi bước có mục tiêu hẹp, đầu vào và đầu ra rõ ràng.
- [ ] Quan hệ phụ thuộc và thứ tự thực thi được mô tả.
- [ ] Bước xác định được xử lý bằng code hoặc nguồn dữ liệu phù hợp.
- [ ] Đầu ra model được chuyển thành kiểu dữ liệu và kiểm chứng trước khi tiếp tục.
- [ ] Có nhánh dừng, yêu cầu bổ sung và review khi không đạt điều kiện.
- [ ] Retry có giới hạn và phân biệt lỗi tạm thời với lỗi không thể retry.
- [ ] Trạng thái và checkpoint được lưu nếu quy trình cần tiếp tục sau lỗi.
- [ ] Quyền truy cập và thao tác thay đổi dữ liệu được kiểm soát ở backend.
- [ ] Có unit test, integration/evaluation test và metric theo từng bước.

## Ghi nhớ

- Chia tác vụ phức tạp khi có nhiều mục tiêu, phụ thuộc, nguồn dữ liệu hoặc điểm kiểm duyệt.
- Mỗi bước cần hợp đồng đầu vào/đầu ra và điều kiện hoàn thành có thể kiểm chứng.
- `ChatClient` và structured output giúp thực hiện từng bước; service/workflow của ứng dụng điều phối trình tự và trạng thái.
- Dùng code cho quy tắc xác định, tính toán, truy vấn có thẩm quyền và authorization.
- Chỉ chạy song song các bước độc lập; giới hạn concurrency và xử lý lỗi từng bước.
- Lưu checkpoint, retry có kiểm soát, kiểm thử các nhánh và quan sát chi phí/độ trễ của toàn quy trình.
