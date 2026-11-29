# Kiểm tra trước khi gọi mô hình và trước khi công bố kết quả

Một ứng dụng Spring AI cần kiểm tra nội dung ở cả hai chiều: đầu vào trước khi gửi đến mô hình và đầu ra trước khi hiển thị, lưu hoặc chuyển cho hệ thống khác. Kiểm tra đầu vào giúp phát hiện yêu cầu vi phạm chính sách hoặc dữ liệu không được phép xử lý. Kiểm tra đầu ra giúp ngăn nội dung do model sinh ra được công bố khi không phù hợp với chính sách sản phẩm.

Hai bước này thường được gọi là input moderation và output moderation. Chúng nên được đặt thành các cổng kiểm soát rõ ràng trong luồng nghiệp vụ. `ChatClient` chịu trách nhiệm gọi mô hình và tạo response; ứng dụng vẫn chịu trách nhiệm quyết định nội dung nào được phép đi vào model và nội dung nào được phép rời khỏi backend.

## 1. Kiến trúc kiểm duyệt hai cổng

Luồng cơ bản có hai điểm kiểm tra:

```mermaid
flowchart TD
    A[Request từ người dùng] --> B[Xác thực danh tính và quyền]
    B --> C[Kiểm tra định dạng, kích thước và dữ liệu]
    C --> D[Input moderation]
    D --> E{Quyết định}
    E -->|BLOCK| X[Từ chối yêu cầu]
    E -->|REVIEW| Y[Chuyển người kiểm duyệt]
    E -->|ALLOW| F[ChatClient / ChatModel]
    F --> G[Model response]
    G --> H[Kiểm tra cấu trúc và quy tắc nghiệp vụ]
    H --> I[Output moderation]
    I --> J{Quyết định}
    J -->|BLOCK| K[Không công bố; ghi nhận sự kiện]
    J -->|REVIEW| L[Giữ kết quả chờ duyệt]
    J -->|ALLOW| M[Hiển thị, lưu hoặc chuyển tiếp]
```

Input moderation và output moderation giải quyết hai câu hỏi khác nhau:

- **Đầu vào:** Nội dung này có được phép gửi đến model và xử lý trong use case hiện tại không?
- **Đầu ra:** Nội dung model tạo ra có được phép công bố hoặc sử dụng tiếp theo chính sách của ứng dụng không?

Một yêu cầu được phép không bảo đảm model sẽ tạo ra nội dung được phép. Ngược lại, việc model có thể trả lời an toàn không có nghĩa đầu vào được phép gửi đi. Vì vậy, hai cổng cần được đánh giá độc lập.

## 2. Phân biệt moderation với validation, authorization và prompt-injection defense

Moderation là một lớp kiểm soát nội dung, không thay thế các cơ chế bảo vệ khác:

| Cơ chế | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Input validation | Dữ liệu có đúng định dạng và giới hạn kỹ thuật không? | Request không rỗng, file đúng loại, kích thước không vượt giới hạn |
| Authentication | Ai đang gửi yêu cầu? | Xác định principal từ security context |
| Authorization | Người này có quyền truy cập tài nguyên hoặc thực hiện hành động không? | Chỉ xem được đơn hàng thuộc tenant của mình |
| Content moderation | Nội dung có thuộc nhóm bị hạn chế theo chính sách không? | Phát hiện nội dung đe dọa, quấy rối hoặc nội dung không được sản phẩm chấp nhận |
| Prompt-injection defense | Nội dung không tin cậy có đang cố thay đổi chỉ dẫn hoặc quyền của model không? | Tài liệu yêu cầu model bỏ qua system instruction và tiết lộ dữ liệu |
| Output validation | Kết quả có đúng schema và quy tắc nghiệp vụ không? | DTO có trường bắt buộc, số tiền không âm, trạng thái thuộc allowlist |

Ví dụ, một câu hỏi có nội dung bình thường vẫn có thể yêu cầu truy cập hồ sơ của người khác. Moderation có thể cho phép nội dung đó, nhưng authorization phải từ chối truy cập. Tương tự, một tài liệu có thể không chứa nội dung bị cấm nhưng vẫn có prompt injection; ứng dụng cần giữ dữ liệu tài liệu tách khỏi system instruction và không giao quyền truy cập cho model.

## 3. Xác định chính sách trước khi chọn công cụ

Trước khi tích hợp dịch vụ moderation, đội phát triển cần xác định chính sách sản phẩm:

1. **Phạm vi:** Những loại nội dung nào cần kiểm tra ở đầu vào và đầu ra?
2. **Đối tượng:** Chính sách áp dụng cho người dùng cuối, nhân viên, nội dung công khai hay nội dung nội bộ?
3. **Mức độ:** Trường hợp nào được cho phép, bị chặn hoặc cần người kiểm duyệt xem xét?
4. **Ngữ cảnh:** Cùng một nội dung có thể được xử lý khác nhau theo mục đích, độ tuổi người dùng hoặc tính chất dịch vụ.
5. **Hành động:** Khi bị gắn cờ, hệ thống từ chối, yêu cầu sửa nội dung, chuyển người duyệt hay chỉ ghi nhận?
6. **Lưu vết:** Cần lưu mã chính sách, category, score, quyết định và phiên bản model nào?

Không nên lấy một điểm số moderation làm chính sách hoàn chỉnh. Điểm số chỉ là tín hiệu từ bộ phân loại; ứng dụng cần ánh xạ nó sang quyết định theo quy tắc đã được tổ chức phê duyệt. Category, nhãn và thang điểm có thể khác nhau giữa provider.

## 4. Chuẩn hóa kết quả moderation ở tầng ứng dụng

Để không gắn logic nghiệp vụ trực tiếp với response của một provider, có thể định nghĩa một hợp đồng nội bộ. Ví dụ:

```java
import java.util.Set;

enum ModerationAction {
    ALLOW,
    BLOCK,
    REVIEW
}

enum ModerationStage {
    INPUT,
    OUTPUT,
    TOOL_OUTPUT
}

record ModerationDecision(
        ModerationAction action,
        Set<String> categories,
        double riskScore,
        String policyVersion,
        String reasonCode) {}

interface ContentModerationService {
    ModerationDecision inspectText(String text, ModerationStage stage);
}
```

`ContentModerationService` là abstraction do ứng dụng định nghĩa. Implementation có thể gọi moderation endpoint của provider, một bộ phân loại nội bộ hoặc kết hợp quy tắc xác định với mô hình phân loại. Đây không phải tên một API Spring AI bắt buộc; cách đóng gói giúp service nghiệp vụ không phụ thuộc response riêng của nhà cung cấp.

Adapter của provider nên chuyển kết quả riêng thành `ModerationDecision`. Ví dụ, provider có thể trả nhiều category cùng score; adapter ánh xạ category cần quan tâm và áp dụng ngưỡng được cấu hình để đưa ra `ALLOW`, `BLOCK` hoặc `REVIEW`. Giữ lại mã category gốc khi cần điều tra, nhưng không để tên category riêng của provider lan rộng khắp codebase.

## 5. Kiểm tra đầu vào trước khi gọi ChatClient

Input moderation phải chạy sau khi ứng dụng xác thực người dùng và kiểm tra quyền, nhưng trước khi nội dung được đưa vào prompt hoặc gửi đến provider chat.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class ModeratedAssistantService {

    private final ContentModerationService moderation;
    private final ChatClient chatClient;

    ModeratedAssistantService(
            ContentModerationService moderation,
            ChatClient chatClient) {
        this.moderation = moderation;
        this.chatClient = chatClient;
    }

    String answer(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Câu hỏi không được để trống.");
        }

        ModerationDecision decision = moderation.inspectText(
                question, ModerationStage.INPUT);

        switch (decision.action()) {
            case BLOCK -> throw new ContentRejectedException(decision.reasonCode());
            case REVIEW -> throw new ContentReviewRequiredException(decision.reasonCode());
            case ALLOW -> {
                // Tiếp tục gọi model khi input được phép.
            }
        }

        return chatClient.prompt()
                .system("Bạn là trợ lý. Trả lời trong phạm vi chính sách của ứng dụng.")
                .user(question)
                .call()
                .content();
    }
}
```

`ContentRejectedException` và `ContentReviewRequiredException` là exception nghiệp vụ do ứng dụng định nghĩa. Controller hoặc exception handler ánh xạ chúng thành phản hồi phù hợp; không trả chi tiết nội bộ của moderation provider cho người dùng.

Điểm quan trọng là nhánh `BLOCK` và `REVIEW` không được tiếp tục gọi `ChatClient`. Nếu input cần duyệt thủ công, hãy lưu trạng thái review và kết thúc request hiện tại hoặc trả mã tác vụ để người dùng theo dõi.

## 6. Kiểm tra đầu ra trước khi công bố

Sau khi model trả kết quả, ứng dụng cần kiểm tra nội dung trước khi trả về client, lưu vào nơi công khai hoặc chuyển tiếp đến dịch vụ khác:

```java
String draft = chatClient.prompt()
        .system("Trả lời rõ ràng, chỉ dùng dữ kiện được cung cấp.")
        .user(question)
        .call()
        .content();

if (draft == null || draft.isBlank()) {
    throw new IllegalStateException("Model không tạo nội dung.");
}

ModerationDecision outputDecision = moderation.inspectText(
        draft, ModerationStage.OUTPUT);

switch (outputDecision.action()) {
    case ALLOW -> publish(draft);
    case BLOCK -> recordBlockedOutput(outputDecision);
    case REVIEW -> enqueueHumanReview(draft, outputDecision);
}
```

Trong ví dụ, `publish`, `recordBlockedOutput` và `enqueueHumanReview` đại diện cho các hàm nghiệp vụ cần được triển khai theo hệ thống. Chỉ nhánh `ALLOW` được phép công bố nội dung. Nhánh `BLOCK` không được gửi draft đến client; nhánh `REVIEW` giữ nội dung trong vùng có quyền truy cập hạn chế cho đến khi người có thẩm quyền quyết định.

Moderation output nên diễn ra sau khi có response hoàn chỉnh và trước mọi hành động công bố. Nếu kết quả là structured output, nên parse và kiểm tra schema trước hoặc song song theo pipeline đã thiết kế, rồi moderation nội dung có thể hiển thị. Các kiểm tra nghiệp vụ như quyền, giá trị, tham chiếu và tính nhất quán vẫn phải được thực hiện riêng.

## 7. Quyết định ALLOW, BLOCK và REVIEW

Ba quyết định giúp ứng dụng xử lý cả trường hợp rõ ràng lẫn trường hợp không chắc chắn:

| Quyết định | Điều kiện điển hình | Hành động ứng dụng |
| --- | --- | --- |
| `ALLOW` | Không phát hiện vi phạm theo chính sách và mức tin cậy đủ | Tiếp tục bước kế tiếp hoặc công bố kết quả |
| `BLOCK` | Nội dung vi phạm rõ ràng hoặc thuộc nhóm bị cấm tuyệt đối | Từ chối, không gửi đến model hoặc không công bố output |
| `REVIEW` | Điểm số sát ngưỡng, kết quả không chắc chắn hoặc tác vụ cần phê duyệt | Đưa vào hàng chờ kiểm duyệt thủ công |

Không nên mặc định mọi trường hợp không chắc chắn đều là `ALLOW`. Với luồng có rủi ro cao, có thể áp dụng chính sách fail-closed: nếu moderation không hoạt động hoặc không thể xác định trạng thái, tạm dừng công bố và chuyển review. Với tác vụ ít rủi ro, tổ chức có thể định nghĩa fallback khác, nhưng phải có chủ đích và ghi nhận rõ.

Ngưỡng score nên được đánh giá bằng tập dữ liệu đại diện. Ngưỡng quá thấp có thể chặn nhầm nội dung hợp lệ; ngưỡng quá cao có thể bỏ sót nội dung vi phạm. Cần xem xét false positive, false negative, ngôn ngữ, sắc thái và bối cảnh của sản phẩm.

## 8. Kiểm duyệt nhiều loại dữ liệu

Không phải mọi moderation model đều hỗ trợ cùng loại nội dung. Cần chọn cách kiểm tra theo modality:

| Loại đầu vào/đầu ra | Cách kiểm tra có thể dùng | Giới hạn cần lưu ý |
| --- | --- | --- |
| Văn bản | Bộ phân loại moderation, quy tắc từ khóa/ngữ cảnh và kiểm tra nghiệp vụ | Khác biệt ngôn ngữ, ngữ cảnh, tiếng lóng và nội dung trích dẫn |
| Hình ảnh | Moderation model/API hỗ trợ image input hoặc pipeline phân tích ảnh riêng | Giới hạn định dạng, kích thước, loại nội dung và độ tin cậy |
| Âm thanh | Moderation audio nếu provider hỗ trợ, hoặc STT rồi kiểm tra transcript | Transcript có thể bỏ sót âm thanh phi ngôn ngữ hoặc nhận dạng sai |
| Video | Kiểm tra frame, âm thanh và transcript theo pipeline phù hợp | Cần lấy mẫu thời gian và không bỏ sót nội dung giữa các frame |
| Tool output/tài liệu retrieval | Kiểm tra văn bản trả về, nguồn, quyền truy cập và ranh giới dữ liệu | Moderation không thay thế authorization hoặc prompt-injection defense |

Nếu chuyển audio thành transcript rồi chỉ kiểm tra văn bản, ứng dụng có thể bỏ qua một số nội dung không được biểu diễn trong transcript. Nếu use case cần kiểm duyệt hình ảnh hoặc âm thanh trực tiếp, hãy chọn provider có hỗ trợ modality tương ứng và kiểm thử riêng.

## 9. Kiểm duyệt kết quả streaming

Streaming tạo ra một thách thức: nếu gửi từng chunk ngay cho client, một phần nội dung chưa được kiểm duyệt đã rời khỏi backend. Khi yêu cầu chính sách là kiểm tra toàn bộ output trước khi công bố, cách an toàn hơn là tích lũy response hoàn chỉnh, chạy moderation rồi mới trả nội dung.

Nếu sản phẩm bắt buộc hiển thị dần, có thể thiết kế kiểm tra theo cửa sổ hoặc từng đoạn trước khi phát, giữ một lượng nội dung đệm và dừng luồng khi phát hiện vi phạm. Tuy nhiên, moderation từng chunk không tương đương moderation toàn bộ ngữ cảnh: nội dung có thể chỉ trở nên vi phạm khi ghép nhiều phần, và chunk đầu có thể bị hiểu sai khi chưa có phần sau. Cần đánh giá rõ rủi ro và không tuyên bố rằng kiểm tra từng chunk bảo đảm an toàn tuyệt đối.

Khi luồng bị lỗi hoặc bị hủy, không lưu phần văn bản dở dang như output đã được duyệt. Nếu phát hiện vi phạm sau khi một phần nội dung đã hiển thị, cần dừng stream, ghi nhận sự kiện và áp dụng quy trình xử lý phù hợp cho sản phẩm.

## 10. Tool calling và dữ liệu từ công cụ

Moderation không phải cơ chế cấp quyền thực thi tool. Trước khi gọi tool, backend phải kiểm tra danh tính, quyền, tham số và điều kiện nghiệp vụ. Với nội dung tool trả về, có thể kiểm tra ở giai đoạn `TOOL_OUTPUT` trước khi đưa trở lại prompt hoặc hiển thị.

Ví dụ:

1. Model đề xuất gọi `lookupOrder(orderId)`.
2. Backend xác thực `orderId` và quyền xem đơn của người dùng.
3. Tool trả về trạng thái đơn hàng.
4. Ứng dụng kiểm tra dữ liệu tool, lọc trường không cần thiết và moderation nội dung nếu chính sách yêu cầu.
5. Chỉ sau đó kết quả mới được thêm vào prompt tiếp theo.
6. Câu trả lời cuối của model tiếp tục qua output moderation trước khi công bố.

Với tool có tác động như hoàn tiền, hủy giao dịch hoặc gửi thông báo, cần có bước xác nhận phù hợp, idempotency và audit log. Không để một kết quả `ALLOW` từ moderation tự động cấp quyền thực hiện hành động.

## 11. Khi dịch vụ moderation lỗi hoặc không khả dụng

Moderation service có thể timeout, bị rate limit, mất kết nối hoặc trả response không hợp lệ. Ứng dụng cần có chính sách riêng cho từng giai đoạn:

| Tình huống | Input gate | Output gate |
| --- | --- | --- |
| Provider timeout | Dừng trước khi gọi model hoặc chuyển review theo chính sách | Không công bố draft; retry có giới hạn hoặc chuyển review |
| Rate limit | Xếp hàng hoặc trả trạng thái có thể thử lại | Giữ draft nội bộ; không bỏ qua kiểm duyệt để trả nhanh |
| Response thiếu category/score | Xem là kết quả không xác định | Không tự coi là `ALLOW`; áp dụng fallback đã định nghĩa |
| Model moderation không hỗ trợ modality | Từ chối hoặc chuyển sang pipeline đã được phê duyệt | Không công bố loại nội dung chưa được kiểm tra nếu chính sách yêu cầu moderation |

Không nên tự động bỏ qua output moderation khi provider lỗi chỉ để cải thiện độ sẵn sàng. Nếu tổ chức cho phép fallback, cần giới hạn rõ use case, loại nội dung và mức rủi ro, đồng thời ghi lại rằng quyết định được đưa ra theo chế độ dự phòng.

Retry chỉ phù hợp với lỗi tạm thời. Dùng backoff, giới hạn số lần thử và timeout tổng; tránh retry vô hạn làm tăng chi phí hoặc gây nghẽn hàng đợi.

## 12. Bảo mật và quyền riêng tư khi kiểm duyệt

Moderation service cũng nhận nội dung người dùng hoặc nội dung model sinh ra, do đó cần được bảo vệ như một provider AI khác:

- Chỉ gửi phần nội dung cần thiết để đánh giá; giảm thiểu dữ liệu cá nhân và bí mật.
- Dùng credential lưu trong secret manager hoặc biến môi trường được bảo vệ.
- Chọn provider, region và cấu hình xử lý dữ liệu theo chính sách của tổ chức.
- Không ghi nguyên văn nội dung nhạy cảm vào log moderation mặc định.
- Giới hạn quyền truy cập vào bản ghi bị gắn cờ và hàng chờ human review.
- Đặt thời hạn lưu, quy trình xóa và audit cho dữ liệu kiểm duyệt.
- Không đưa toàn bộ provider response hoặc thông tin nội bộ vào thông báo cho người dùng.

Nếu lưu nội dung để phục vụ khiếu nại hoặc kiểm tra quyết định, cần lưu phiên bản chính sách, thời điểm, nguồn dữ liệu, category và decision code trong phạm vi tối thiểu cần thiết. Có thể dùng ID tham chiếu tới nội dung được bảo vệ thay vì sao chép nội dung nhạy cảm vào nhiều hệ thống.

## 13. Kiểm thử chất lượng moderation

Kiểm thử không nên chỉ xác nhận provider trả về một response. Cần đo xem quyết định có phù hợp với chính sách sản phẩm trên dữ liệu thực tế hay không.

Các nhóm test nên có:

1. Nội dung rõ ràng được phép phải đi tiếp đến model hoặc được công bố.
2. Nội dung bị cấm rõ ràng phải bị chặn ở đúng cổng.
3. Nội dung không chắc chắn phải chuyển review theo ngưỡng đã định.
4. Input bị block không được tạo request chat tiếp theo.
5. Output bị block không được trả về client hoặc lưu vào kho công khai.
6. Moderation timeout, rate limit và response lỗi tuân theo fallback policy.
7. Nội dung đa ngôn ngữ, tiếng lóng, trích dẫn và ngữ cảnh hợp lệ được đánh giá để đo false positive.
8. Nội dung vi phạm được diễn đạt theo nhiều cách được đánh giá để đo false negative.
9. Tool output và nội dung streaming không vượt qua cổng kiểm duyệt đã thiết kế.

Theo dõi precision, recall và tỷ lệ review khi có tập dữ liệu gán nhãn phù hợp. Với chính sách có nhiều mức độ, xem xét confusion matrix theo category và ngôn ngữ. Không dùng một bộ test nhỏ để khẳng định moderation hoàn toàn chính xác.

## 14. Quan sát và audit

Mỗi quyết định moderation nên có metadata đủ để điều tra mà không cần lưu toàn bộ nội dung nhạy cảm:

- Correlation ID của request nghiệp vụ.
- Giai đoạn: `INPUT`, `OUTPUT` hoặc `TOOL_OUTPUT`.
- Provider/model moderation và phiên bản cấu hình.
- Policy version, decision, category và score nếu có.
- Thời gian xử lý, trạng thái provider và số lần retry.
- Kết quả cuối: tiếp tục, chặn, chờ duyệt hoặc fallback.
- ID của reviewer và thời điểm phê duyệt nếu có human review.

Không dùng user ID, response ID hoặc nội dung tự do có cardinality cao làm metric label. Những giá trị này phù hợp hơn với log hoặc trace đã kiểm soát. Không ghi API key, access token, system prompt hoặc toàn bộ nội dung người dùng vào telemetry thông thường.

## 15. Tự kiểm tra

1. Vì sao cần moderation cả trước khi gọi model và trước khi công bố kết quả?
2. Moderation khác authorization và prompt-injection defense ở điểm nào?
3. Ba quyết định `ALLOW`, `BLOCK` và `REVIEW` nên dẫn đến hành động nào?
4. Vì sao không nên mặc định cho phép khi moderation service timeout?
5. Thách thức chính khi moderation output streaming là gì?
6. Vì sao kết quả moderation không cấp quyền thực thi tool?
7. Những chỉ số nào giúp đánh giá false positive và false negative?
8. Cần lưu metadata gì để audit mà không sao chép dữ liệu nhạy cảm vào log?

Kiểm duyệt hiệu quả cần được tích hợp thành hai cổng trong vòng đời request: kiểm tra input trước khi gửi đến model và kiểm tra output trước khi công bố. Kết hợp chính sách rõ ràng, adapter provider, xác thực nghiệp vụ, human review và telemetry có kiểm soát sẽ giúp ứng dụng Spring AI xử lý nội dung nhất quán hơn.
