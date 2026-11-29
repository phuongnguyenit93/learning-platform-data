# Kiểm chứng kết quả trước khi lưu dữ liệu hoặc thực hiện hành động

Trong ứng dụng Spring AI, model có thể phân loại yêu cầu, trích xuất trường dữ liệu, đề xuất thay đổi hoặc tạo một kế hoạch hành động. Tuy nhiên, response của model chỉ là dữ liệu do hệ thống AI sinh ra. Trước khi lưu nó vào cơ sở dữ liệu hoặc dùng nó để gửi thông báo, hoàn tiền, cập nhật hồ sơ hay gọi một dịch vụ bên ngoài, ứng dụng phải kiểm chứng kết quả bằng các quy tắc xác định.

Việc chuyển response thành DTO không chứng minh dữ liệu đúng. Structured output giúp tạo dữ liệu có hình dạng rõ ràng; validation kiểm tra cấu trúc và miền giá trị; service nghiệp vụ xác minh dữ kiện cùng quyền; transaction và cơ chế chống thực thi lặp bảo vệ thao tác ghi. Các lớp này cần phối hợp trước khi một kết quả AI được phép tạo tác động thật.

## 1. Model tạo đề xuất, ứng dụng quyết định

Một luồng tích hợp an toàn nên tách việc sinh đề xuất khỏi quyết định nghiệp vụ:

```mermaid
flowchart TD
    A[Request từ người dùng] --> B[Xác thực danh tính và quyền]
    B --> C[ChatClient / ChatModel]
    C --> D[Structured output hoặc response]
    D --> E[Kiểm tra schema và kiểu dữ liệu]
    E --> F[Kiểm tra miền giá trị]
    F --> G[Đối chiếu dữ liệu nguồn và quyền]
    G --> H[Đánh giá chính sách nghiệp vụ]
    H --> I{Có được phép tiếp tục?}
    I -->|Không| J[Từ chối hoặc yêu cầu bổ sung]
    I -->|Cần xác nhận| K[Hiển thị bản xem trước]
    K --> L[Người dùng có thẩm quyền xác nhận]
    L --> M[Transaction + idempotency]
    I -->|Được phép tự động| M
    M --> N[Commit và ghi audit/outbox]
    N --> O[Thực hiện tác động có kiểm soát]
```

Model không phải nơi cấp quyền, xác nhận giao dịch hoặc quyết định dữ liệu nào được phép ghi. Nó có thể đưa ra một đề xuất hữu ích, nhưng ứng dụng phải tự xác minh đề xuất dựa trên danh tính, dữ liệu nguồn và chính sách hiện hành.

Ví dụ, model có thể trích xuất từ yêu cầu khách hàng rằng cần hoàn tiền 500.000 đồng cho đơn hàng `ORD-1042`. Backend vẫn phải kiểm tra đơn hàng có thuộc khách hàng hiện tại không, đơn có đủ điều kiện hoàn tiền không, số tiền còn được hoàn là bao nhiêu và người dùng có quyền yêu cầu thao tác đó không.

## 2. Phân biệt các lớp kiểm chứng

Không nên gom tất cả kiểm tra vào một bước parse JSON. Mỗi lớp giải quyết một loại sai lệch:

| Lớp kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Parse/deserialize | Response có chuyển được sang kiểu Java không? | JSON hợp lệ, trường có kiểu tương thích |
| Schema validation | Có đủ trường và đúng cấu trúc không? | `orderId` không rỗng, `amount` là số |
| Domain validation | Giá trị có nằm trong miền hợp lệ không? | Số tiền dương, mã trạng thái thuộc allowlist |
| Source-of-truth verification | Dữ kiện có đúng với hệ thống chính không? | Đơn hàng tồn tại, số dư và trạng thái hiện tại |
| Authorization | Người gọi có quyền với tài nguyên/thao tác không? | Đơn thuộc đúng tenant và người dùng được phép yêu cầu hoàn tiền |
| Business policy | Thao tác có thỏa điều kiện nghiệp vụ không? | Đơn chưa hoàn tiền, số tiền không vượt mức được hoàn |
| Approval | Có cần người dùng hoặc người có thẩm quyền xác nhận không? | Hoàn tiền vượt ngưỡng cần quản lý duyệt |
| Execution safety | Thao tác có nguyên tử và chống lặp không? | Transaction, optimistic lock, idempotency key |

Một kết quả có thể vượt qua schema validation nhưng vẫn sai nghiệp vụ. Ví dụ `amount = 500000` là số dương hợp lệ, nhưng nếu đơn hàng chỉ còn được hoàn 200.000 đồng thì thao tác vẫn phải bị từ chối.

## 3. Chuyển kết quả ChatClient thành DTO

Với một tác vụ trích xuất, có thể định nghĩa record làm kiểu đầu ra:

```java
import java.math.BigDecimal;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

record RefundProposal(
        @NotBlank
        String orderId,

        @NotNull
        @DecimalMin("0.01")
        BigDecimal amount,

        @NotBlank
        @Size(max = 300)
        String reason) {}
```

Sau đó yêu cầu `ChatClient` chuyển response thành kiểu Java:

```java
RefundProposal proposal = chatClient.prompt()
        .system("""
                Trích xuất đề xuất hoàn tiền từ yêu cầu.
                Chỉ tạo các trường orderId, amount và reason.
                Không tự quyết định người dùng có quyền hoàn tiền.
                Không suy đoán giá trị không xuất hiện trong yêu cầu.
                """)
        .user(customerRequest)
        .call()
        .entity(RefundProposal.class);
```

`entity(RefundProposal.class)` giúp chuyển nội dung sang DTO. Tùy provider và cấu hình, Spring AI có thể dùng output converter hoặc cơ chế structured output được hỗ trợ. Không nên giả định mọi model đều thực thi JSON Schema theo cùng cách. Dù chuyển đổi thành công, vẫn phải chạy validation và kiểm tra nghiệp vụ.

## 4. Chạy Bean Validation sau khi chuyển đổi

Các annotation như `@NotBlank`, `@DecimalMin` và `@Size` chỉ tạo ra quy tắc. Ứng dụng phải gọi validator hoặc đi qua một điểm xử lý có kích hoạt Bean Validation.

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import java.util.Set;

void validateProposal(RefundProposal proposal, Validator validator) {
    if (proposal == null) {
        throw new InvalidModelOutputException("Model không trả về đề xuất.");
    }

    Set<ConstraintViolation<RefundProposal>> violations =
            validator.validate(proposal);

    if (!violations.isEmpty()) {
        throw new InvalidModelOutputException("Đề xuất không đạt schema validation.");
    }
}
```

Trong code thực tế, `InvalidModelOutputException` là exception nghiệp vụ do ứng dụng định nghĩa. Có thể ghi nhận tên trường và mã lỗi validation để chẩn đoán, nhưng tránh đưa toàn bộ nội dung nhạy cảm vào log. Không nhất thiết trả thông báo chi tiết của validator cho người dùng cuối.

Nếu dùng `@Valid` trong controller hoặc service, hãy xác nhận validation thực sự được kích hoạt ở vị trí đó. Đối với DTO vừa được model tạo trong service, gọi `Validator.validate(...)` trực tiếp là cách tường minh.

## 5. Kiểm tra miền giá trị và chuẩn hóa

Schema validation thường chưa đủ. Ứng dụng nên kiểm tra các quy tắc về miền giá trị và biểu diễn dữ liệu:

- Số tiền phải dùng `BigDecimal`, không dùng `double` cho phép tính tài chính.
- Mã trạng thái, loại tác vụ và category phải thuộc tập giá trị cho phép.
- Ngày giờ phải có múi giờ hoặc quy ước rõ ràng; không tự diễn giải ngày mơ hồ.
- ID phải có định dạng hợp lệ, nhưng định dạng hợp lệ không chứng minh bản ghi tồn tại.
- Chuỗi cần giới hạn độ dài, chuẩn hóa theo quy tắc nghiệp vụ và xử lý ký tự điều khiển.
- Danh sách cần giới hạn số phần tử và loại bỏ phần tử trùng nếu hợp đồng yêu cầu.
- URL, email hoặc mã định danh cần được parse và kiểm tra theo chính sách đích.

Không nên “sửa cho hợp lệ” một giá trị quan trọng bằng cách tự làm tròn, đổi đơn vị hoặc đoán phần bị thiếu. Nếu model đưa ra số tiền không rõ đơn vị, ứng dụng nên yêu cầu làm rõ hoặc từ chối thay vì tự giả định là VND.

## 6. Đối chiếu dữ liệu nguồn có thẩm quyền

Các dữ kiện quan trọng phải được xác minh từ nguồn dữ liệu chính của ứng dụng. Model không nên là nguồn sự thật cho trạng thái tài khoản, quyền sở hữu, số dư hoặc lịch sử giao dịch.

Ví dụ, khi nhận `RefundProposal`, backend phải:

1. Lấy principal và tenant từ security context đã xác thực.
2. Truy vấn đơn hàng theo cả `orderId` và tenant/user scope.
3. Đọc trạng thái hiện tại và số tiền còn có thể hoàn từ database hoặc service nghiệp vụ.
4. Kiểm tra đề xuất không vượt số tiền còn được hoàn.
5. Kiểm tra đơn hàng không bị hủy, đóng hoặc đã hoàn toàn bộ theo chính sách.
6. Kiểm tra người gọi có quyền yêu cầu hoặc phê duyệt thao tác.

Không dùng `userId`, `tenantId` hoặc vai trò do model sinh ra để quyết định quyền. Những giá trị này phải đến từ authentication/authorization context đáng tin cậy.

## 7. Ví dụ service tạo bản xem trước thay vì hoàn tiền ngay

Một cách thiết kế an toàn là để model tạo đề xuất, sau đó backend tạo bản xem trước từ dữ liệu đã xác minh:

```java
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

record RefundPreview(
        String orderId,
        BigDecimal requestedAmount,
        BigDecimal refundableAmount,
        String reason,
        boolean confirmationRequired) {}

@Service
class RefundProposalService {

    private final ChatClient chatClient;
    private final Validator validator;
    private final OrderRepository orderRepository;
    private final RefundPolicy refundPolicy;

    RefundProposalService(
            ChatClient chatClient,
            Validator validator,
            OrderRepository orderRepository,
            RefundPolicy refundPolicy) {
        this.chatClient = chatClient;
        this.validator = validator;
        this.orderRepository = orderRepository;
        this.refundPolicy = refundPolicy;
    }

    RefundPreview propose(String requestText, AuthenticatedUser user) {
        RefundProposal proposal = chatClient.prompt()
                .system("Trích xuất đề xuất hoàn tiền; không quyết định quyền hoặc điều kiện hoàn tiền.")
                .user(requestText)
                .call()
                .entity(RefundProposal.class);

        validateProposal(proposal, validator);

        Order order = orderRepository
                .findByIdAndTenantId(proposal.orderId(), user.tenantId())
                .orElseThrow(() -> new ResourceNotFoundException("Không tìm thấy đơn hàng."));

        BigDecimal refundable = refundPolicy.refundableAmount(order, user);
        if (proposal.amount().compareTo(refundable) > 0) {
            throw new BusinessRuleViolationException("Số tiền đề xuất vượt mức được hoàn.");
        }

        return new RefundPreview(
                order.getId(),
                proposal.amount(),
                refundable,
                proposal.reason(),
                refundPolicy.requiresConfirmation(order, proposal.amount(), user)
        );
    }
}
```

Các kiểu `AuthenticatedUser`, `OrderRepository`, `RefundPolicy`, `Order` và exception trong ví dụ là thành phần nghiệp vụ giả định của ứng dụng. Điểm chính là quyền và số tiền được xác minh bằng backend. `RefundPreview` chỉ là bản xem trước; phương thức này chưa thực hiện hoàn tiền.

## 8. Xác nhận của người dùng trước hành động có tác động

Với thao tác có ảnh hưởng đến tiền, dữ liệu cá nhân, quyền truy cập hoặc giao tiếp bên ngoài, nên tách đề xuất khỏi xác nhận:

1. Model tạo đề xuất.
2. Backend xác minh schema, dữ liệu nguồn, quyền và chính sách.
3. Backend tạo một bản xem trước bất biến hoặc có version.
4. Giao diện hiển thị rõ đối tượng, số tiền, nội dung và tác động.
5. Người dùng có thẩm quyền xác nhận đúng đề xuất đó.
6. Backend kiểm tra lại điều kiện tại thời điểm thực thi rồi mới ghi nhận.

Không coi câu “được rồi” trong một transcript cũ là xác nhận cho mọi hành động tương lai. Confirmation phải gắn với một proposal cụ thể, người dùng cụ thể, thời hạn và phiên bản dữ liệu cụ thể. Nếu dữ liệu nguồn thay đổi sau khi hiển thị preview, yêu cầu xác nhận lại hoặc từ chối thực hiện.

Đối với thao tác ít rủi ro, ứng dụng có thể cho phép tự động thực hiện sau khi qua các kiểm tra xác định. Mức tự động hóa phải dựa trên chính sách đã phê duyệt và phạm vi tác động, không dựa vào mức tự tin mà model tự khai báo.

## 9. Transaction, khóa và kiểm tra lại trước khi ghi

Giữa lúc tạo preview và lúc người dùng xác nhận, trạng thái đơn hàng có thể thay đổi. Vì vậy, không dùng kết quả kiểm tra cũ làm căn cứ duy nhất để thực hiện thao tác.

Trong transaction thực thi, backend cần:

- Tải lại bản ghi trong đúng tenant và phạm vi quyền.
- Khóa bản ghi hoặc dùng optimistic locking/version để phát hiện cập nhật đồng thời.
- Tính lại số tiền/điều kiện được phép từ dữ liệu mới nhất.
- Kiểm tra proposal chưa hết hạn, chưa bị thu hồi và chưa được thực hiện.
- Ghi thay đổi và audit record trong cùng transaction database khi có thể.
- Chỉ phát sự kiện ra ngoài sau khi transaction commit thành công.

Ví dụ, nếu hai request đồng thời cùng hoàn một phần đơn hàng, cả hai không được dựa trên cùng một giá trị `refundableAmount` cũ rồi vượt tổng số tiền được phép. Cần khóa phù hợp, optimistic version hoặc cập nhật có điều kiện trong database.

## 10. Idempotency để tránh thực hiện lặp

Retry mạng, client gửi lại request hoặc người dùng bấm nút nhiều lần có thể khiến một hành động được gửi nhiều lần. Với thao tác tạo giao dịch hoặc gọi dịch vụ ngoài, hãy dùng idempotency key hoặc khóa nghiệp vụ duy nhất.

Một idempotency key nên:

- Được tạo hoặc xác nhận ở backend theo proposal và người dùng.
- Có phạm vi tenant và loại hành động rõ ràng.
- Được lưu với ràng buộc unique ở database hoặc nơi có tính nhất quán phù hợp.
- Trả lại kết quả đã có nếu cùng key được gửi lại.
- Không phụ thuộc vào chuỗi ngẫu nhiên do model tự sinh.

Không retry thao tác không idempotent chỉ vì client không nhận được response. Timeout có thể xảy ra sau khi hệ thống đích đã thực hiện thành công. Trước khi thử lại, cần tra trạng thái bằng idempotency key hoặc transaction reference.

## 11. Giao dịch ngoài hệ thống và Transactional Outbox

Database transaction không thể tự bảo đảm một API bên ngoài như cổng thanh toán hoặc email service cũng rollback cùng lúc. Một cách phổ biến là ghi thay đổi nghiệp vụ và một outbox event trong cùng transaction:

```mermaid
flowchart TD
    A[Đã xác thực proposal và confirmation] --> B[Database transaction]
    B --> C[Cập nhật trạng thái nghiệp vụ]
    B --> D[Ghi outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox worker đọc event]
    F --> G[Gọi payment/email/external API]
    G --> H[Cập nhật trạng thái gửi và retry có kiểm soát]
```

Outbox worker cần dùng event ID hoặc idempotency key khi gọi hệ thống đích. Nếu worker chạy lại sau lỗi, hệ thống đích không được thực hiện tác động hai lần. Đây là cơ chế độ tin cậy cho tích hợp bất đồng bộ; không phải tính năng tự động do Spring AI cung cấp.

## 12. Không để model tự điều khiển đích hoặc quyền của hành động

Nếu model đề xuất một hành động, backend cần ánh xạ đề xuất sang API hẹp đã định nghĩa. Không cho model tự tạo SQL, shell command, URL tùy ý hoặc tên service đích rồi thực thi trực tiếp.

Ví dụ, thay vì cho model trả về URL cần gọi, hãy định nghĩa enum hành động:

```java
enum SupportAction {
    LOOKUP_ORDER,
    CREATE_SUPPORT_TICKET,
    REQUEST_REFUND
}

record ActionProposal(
        SupportAction action,
        String referenceId,
        String explanation) {}
```

Backend dùng `switch` trên enum để gọi service đã đăng ký. Mỗi nhánh kiểm tra quyền, tham số, tenant và chính sách riêng. Nếu action không thuộc allowlist hoặc trường không hợp lệ, dừng xử lý.

Tool calling cũng tuân theo nguyên tắc này. Model đề xuất tool call; callback/backend xác thực arguments và principal trước khi thực thi. Nội dung moderation hoặc structured output hợp lệ không thay thế authorization.

## 13. Xử lý output thiếu, sai hoặc mâu thuẫn

Không phải mọi response đều có thể chuyển thành hành động. Ứng dụng cần định nghĩa cách xử lý:

| Tình huống | Hành động phù hợp |
| --- | --- |
| JSON không parse được | Đánh dấu output không hợp lệ; có thể yêu cầu tạo lại có giới hạn nếu tác vụ cho phép |
| Thiếu trường bắt buộc | Yêu cầu bổ sung thông tin hoặc từ chối đề xuất |
| Giá trị ngoài miền | Chặn trước khi truy vấn/ghi dữ liệu |
| ID không tồn tại | Không tự thay bằng ID gần giống; yêu cầu làm rõ hoặc trả lỗi |
| Dữ kiện mâu thuẫn với database | Dùng nguồn có thẩm quyền và ghi nhận sự không khớp |
| Người dùng không có quyền | Từ chối, không tiết lộ dữ liệu tồn tại hay không nếu chính sách không cho phép |
| Model trả nội dung rỗng hoặc response bị cắt | Không lưu như kết quả hoàn chỉnh |
| Chính sách cần phê duyệt | Chuyển sang trạng thái chờ xác nhận/duyệt |

Không nên bắt exception rồi thay bằng giá trị mặc định có vẻ hợp lệ. Ví dụ, không chuyển `amount` thiếu thành `0` rồi tiếp tục như thể model đã đề xuất không hoàn tiền. Hãy giữ trạng thái lỗi rõ ràng để tầng gọi quyết định.

## 14. Lưu dấu vết nguồn gốc và audit

Khi một bản ghi được tạo hoặc cập nhật dựa trên AI, nên lưu đủ thông tin để giải thích quyết định sau này:

- Request ID/correlation ID của luồng nghiệp vụ.
- Provider, model và phiên bản prompt/template.
- ID proposal và schema version.
- Trạng thái parse, validation và business policy.
- Nguồn dữ liệu đã đối chiếu và version của bản ghi liên quan.
- Người dùng hoặc dịch vụ đã xác nhận; thời điểm xác nhận.
- Idempotency key, transaction ID và trạng thái thực thi.
- Quyết định cuối: allow, reject, review hoặc executed.

Không mặc định lưu toàn bộ prompt, response hoặc dữ liệu cá nhân vào audit log. Có thể lưu ID tham chiếu và mã lý do, còn nội dung nhạy cảm nằm trong kho được bảo vệ với quyền truy cập và thời hạn lưu riêng. Không ghi API key, access token hoặc secret vào log.

## 15. Kiểm thử ranh giới giữa AI và nghiệp vụ

Test cần chứng minh rằng output sai không thể tạo tác động thật. Nên có các nhóm sau:

1. **Schema:** response đúng DTO, thiếu trường, sai kiểu, JSON lỗi và response rỗng.
2. **Domain:** số âm, số vượt giới hạn, ngày không hợp lệ, enum ngoài allowlist và chuỗi quá dài.
3. **Source of truth:** ID không tồn tại, dữ liệu đã thay đổi, trạng thái đơn không còn hợp lệ.
4. **Authorization:** user khác tenant, user không có quyền và quyền bị thu hồi sau khi tạo preview.
5. **Confirmation:** chưa xác nhận, xác nhận proposal cũ, proposal hết hạn và dữ liệu thay đổi sau preview.
6. **Concurrency:** hai yêu cầu cùng thao tác trên một bản ghi và xung đột version.
7. **Idempotency:** cùng key được gửi nhiều lần chỉ tạo một tác động.
8. **External effects:** outbox được gửi lại mà không gửi trùng giao dịch hoặc thông báo.
9. **Provider failures:** timeout, rate limit, lỗi parse và model trả kết quả không đầy đủ.
10. **Audit:** quyết định và nguồn gốc được ghi nhận nhưng không làm lộ secret hoặc dữ liệu không cần thiết.

Unit test nên mock `ChatClient` hoặc ranh giới model để tạo các DTO đầu vào xác định. Kiểm thử chính sách nghiệp vụ bằng dữ liệu cố định, không phụ thuộc model thật. Integration test với provider thật chỉ cần kiểm tra khả năng chuyển đổi và chất lượng theo rubric; không dùng một response không tất định làm bằng chứng duy nhất rằng quy trình ghi dữ liệu an toàn.

## 16. Tự kiểm tra

1. Vì sao chuyển response thành DTO không có nghĩa dữ liệu đã đúng nghiệp vụ?
2. Phân biệt schema validation, source-of-truth verification và authorization.
3. Những dữ kiện nào cần truy vấn lại từ hệ thống có thẩm quyền trước khi thực hiện hoàn tiền?
4. Vì sao cần tạo preview và yêu cầu xác nhận riêng cho hành động có tác động lớn?
5. Transaction và optimistic locking giúp xử lý thay đổi đồng thời như thế nào?
6. Idempotency key bảo vệ hệ thống trước retry và request lặp ra sao?
7. Transactional Outbox giải quyết vấn đề nào khi cần gọi dịch vụ bên ngoài?
8. Vì sao không nên để model tự tạo URL, SQL hoặc command rồi thực thi trực tiếp?
9. Những thông tin nào cần lưu để audit mà không ghi toàn bộ dữ liệu nhạy cảm?

Kết quả do model tạo ra chỉ nên trở thành đầu vào cho quy trình nghiệp vụ sau khi đã qua parse, validation, đối chiếu nguồn, authorization và policy check. Với hành động có tác động, cần xác nhận phù hợp, kiểm tra lại dữ liệu trong transaction và chống thực thi lặp. Cách tổ chức này cho phép Spring AI hỗ trợ quyết định mà vẫn giữ quyền kiểm soát dữ liệu và tác động ở backend.
