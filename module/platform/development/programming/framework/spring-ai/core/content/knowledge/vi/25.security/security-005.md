# Giảm dữ liệu cá nhân, thông tin mật và dữ liệu không cần thiết

Ứng dụng Spring AI có thể gửi nội dung người dùng, lịch sử hội thoại, tài liệu truy xuất và dữ liệu từ hệ thống nghiệp vụ đến model. Những dữ liệu này đôi khi chứa tên, email, số điện thoại, địa chỉ, mã khách hàng, thông tin tài chính, bí mật kinh doanh hoặc credential. Nếu đưa toàn bộ dữ liệu vào prompt, lưu mọi message vô thời hạn hoặc ghi nguyên response vào log, ứng dụng sẽ tạo ra nhiều bản sao dữ liệu nhạy cảm hơn mức cần thiết.

Nguyên tắc giảm thiểu dữ liệu (data minimization) yêu cầu chỉ thu thập, sử dụng, gửi và lưu những dữ liệu phù hợp với mục đích cụ thể. Trong ứng dụng Spring AI, nguyên tắc này cần được áp dụng xuyên suốt từ lúc nhận request, xây prompt, truy xuất Memory/RAG, gọi tool/provider, stream response đến logging và lưu trữ.

Mục tiêu không phải loại bỏ mọi ngữ cảnh khiến model không thể làm việc. Mục tiêu là cung cấp đủ thông tin cho nhiệm vụ, loại bỏ trường không cần thiết, thay dữ liệu định danh bằng tham chiếu phù hợp khi có thể và giữ thông tin cần xác thực ở backend có kiểm soát.

Sau bài học, bạn có thể:

- Nhận diện dữ liệu cá nhân, dữ liệu nhạy cảm, thông tin mật và secret trong luồng AI.
- Xác định mục đích và tập trường tối thiểu trước khi tạo prompt.
- Chuyển entity nghiệp vụ thành context DTO chỉ chứa dữ liệu cần thiết.
- Redact, pseudonymize, aggregate hoặc loại bỏ dữ liệu trước khi gửi provider.
- Giảm dữ liệu trong Memory, RAG, Tool Calling và request đa phương thức.
- Quản lý API key, token và credential ở backend.
- Hạn chế dữ liệu nhạy cảm trong log, trace, metric và output.
- Đặt retention, access control và quy trình xóa dữ liệu phù hợp.
- Kiểm thử để xác nhận dữ liệu không cần thiết không rời khỏi ranh giới ứng dụng.

## 1. Data minimization trong ứng dụng AI

Data minimization là nguyên tắc thiết kế dữ liệu: mỗi thành phần chỉ nhận những thông tin cần để hoàn thành nhiệm vụ được giao. Nguyên tắc này áp dụng cho dữ liệu gửi đến model cũng như dữ liệu nội bộ mà ứng dụng thu thập, lưu hoặc chia sẻ.

Ví dụ, người dùng hỏi: “Đơn hàng này đang ở trạng thái nào và dự kiến giao khi nào?”. Để trả lời, ứng dụng có thể chỉ cần:

- Mã tham chiếu đơn hàng đã được kiểm tra quyền.
- Trạng thái hiện tại.
- Ngày giao dự kiến.
- Một ghi chú vận chuyển đã được lọc nếu thực sự cần.

Model thường không cần tên đầy đủ, số điện thoại, email, địa chỉ nhà, phương thức thanh toán hoặc toàn bộ lịch sử mua hàng của khách. Nếu câu trả lời cần gửi email, backend có thể lấy địa chỉ email sau khi model tạo nội dung, kiểm tra quyền và thực hiện thao tác bằng service riêng.

### 1.1. Phân biệt các nhóm dữ liệu

| Nhóm | Ví dụ | Cách xử lý thường dùng |
|---|---|---|
| Dữ liệu cá nhân | Tên, email, số điện thoại, địa chỉ, mã định danh có thể liên kết đến một người | Chỉ dùng khi mục đích yêu cầu; giảm, ẩn hoặc thay bằng tham chiếu |
| Dữ liệu cá nhân nhạy cảm | Dữ liệu sức khỏe, sinh trắc học, thông tin tài chính hoặc các nhóm nhạy cảm theo luật áp dụng | Kiểm soát chặt mục đích, quyền, cơ sở xử lý và nơi truyền |
| Thông tin mật của tổ chức | Chiến lược, hợp đồng, giá nội bộ, mã nguồn riêng, kế hoạch kinh doanh | Chỉ đưa phần cần thiết vào model/provider được phê duyệt |
| Secret/credential | API key, access token, refresh token, private key, mật khẩu, connection string | Không đưa vào prompt, output, log hoặc dữ liệu hội thoại |
| Dữ liệu kỹ thuật | Request ID, model ID, thời gian xử lý, số token | Ưu tiên metadata tối thiểu; tránh gắn định danh trực tiếp khi không cần |
| Dữ liệu công khai | Tài liệu công bố, thông tin sản phẩm công khai | Vẫn kiểm tra nguồn, bản quyền và tính cần thiết |

Một trường dữ liệu không tự động an toàn chỉ vì nó không phải tên hoặc email. Mã đơn hàng, ID nội bộ, địa chỉ IP hoặc tổ hợp thuộc tính có thể nhận diện một người khi kết hợp với dữ liệu khác.

### 1.2. Dữ liệu cần cho model khác với dữ liệu cần cho backend

Backend có thể cần đầy đủ hồ sơ để xác thực quyền và thực hiện nghiệp vụ. Model thường chỉ cần một bản chiếu nhỏ của hồ sơ đó.

| Backend cần | Model cần trong ví dụ tra cứu đơn |
|---|---|
| Customer entity đầy đủ | Không cần entity gốc |
| Customer ID và tenant ID | Có thể chỉ cần mã tham chiếu ngẫu nhiên theo request |
| Email, số điện thoại | Thường không cần |
| Địa chỉ giao hàng chi tiết | Thường không cần nếu chỉ hỏi trạng thái |
| Order status và ETA | Cần nếu câu hỏi yêu cầu |
| Lịch sử thanh toán | Không cần nếu không liên quan |
| Quyền truy cập và audit fields | Backend tự kiểm tra, không nhờ model quyết định |

Không truyền object ORM hoặc DTO API đầy đủ trực tiếp vào prompt bằng cách gọi toString() hay serialize toàn bộ object. Hãy tạo context riêng cho AI với danh sách trường được cho phép.

## 2. Xác định mục đích trước khi lấy dữ liệu

Trước khi thêm một trường vào prompt, hãy trả lời:

1. Model cần thực hiện nhiệm vụ gì?
2. Trường dữ liệu này giúp nhiệm vụ đó như thế nào?
3. Có thể dùng giá trị tổng hợp, rút gọn hoặc tham chiếu thay thế không?
4. Có thể giữ dữ liệu tại backend và chỉ gửi kết quả xử lý không?
5. Model/provider nào được phép nhận dữ liệu này?
6. Dữ liệu có cần được lưu sau khi request hoàn tất không?

Một bảng purpose-to-field giúp tránh đưa dữ liệu theo thói quen:

| Mục đích | Trường cần thiết | Trường thường loại bỏ |
|---|---|---|
| Giải thích trạng thái đơn | Status, ETA, mã tham chiếu | Email, số điện thoại, địa chỉ đầy đủ, phương thức thanh toán |
| Soạn email chăm sóc khách hàng | Loại vấn đề, ngữ cảnh hỗ trợ, tone | Email thật, token, lịch sử tài chính không liên quan |
| Phân loại ticket | Nội dung đã lọc, nhóm sản phẩm, mức ưu tiên | Tên, số điện thoại, chữ ký email, thông tin đăng nhập |
| Tóm tắt cuộc họp | Nội dung cần tóm tắt, vai trò hoặc speaker label cần thiết | Địa chỉ cá nhân, thông tin nền không liên quan, metadata file không cần |
| Phân tích xu hướng | Số liệu tổng hợp, khoảng thời gian, nhóm sản phẩm | Dòng dữ liệu cá nhân chi tiết nếu aggregate là đủ |

Mục đích phải cụ thể. “Cải thiện câu trả lời” không đủ để biện minh cho việc gửi toàn bộ hồ sơ khách hàng hoặc toàn bộ lịch sử hội thoại.

## 3. Các kỹ thuật giảm dữ liệu

Không có một kỹ thuật phù hợp cho mọi trường hợp. Chọn cách xử lý dựa trên việc model có cần biết giá trị thật hay không.

| Kỹ thuật | Cách làm | Ví dụ | Giới hạn |
|---|---|---|---|
| Exclusion | Bỏ trường không cần thiết | Không gửi email khi phân loại ticket | Có thể thiếu ngữ cảnh nếu bỏ nhầm |
| Redaction | Che hoặc xóa một phần giá trị | 0901234567 thành [PHONE_REDACTED] | Không thể khôi phục từ nội dung đã che |
| Masking | Chỉ giữ một phần giá trị | ****5678 | Phần còn lại vẫn có thể nhận diện nếu kết hợp dữ liệu |
| Pseudonymization | Thay định danh bằng token/alias có thể ánh xạ lại ở nơi được kiểm soát | customer-42 thành [CUSTOMER_1] | Bảng ánh xạ vẫn là dữ liệu nhạy cảm |
| Aggregation | Gộp nhiều bản ghi thành thống kê | Tổng số ticket theo tuần | Nhóm quá nhỏ có thể làm lộ cá nhân |
| Generalization | Giảm độ chính xác | Tuổi cụ thể thành nhóm tuổi, địa chỉ thành tỉnh/thành | Có thể làm giảm độ chính xác của tác vụ |
| Truncation | Chỉ giữ phần cần thiết | 3 message gần nhất thay vì toàn bộ lịch sử | Có thể mất ngữ cảnh cũ |
| Transformation | Chuyển sang đặc trưng nghiệp vụ | Ngày sinh thành nhóm đủ điều kiện tuổi | Phải kiểm tra phép biến đổi không làm sai ý nghĩa |

### 3.1. Redaction và masking

Redaction thay giá trị bằng placeholder không mang thông tin nhận diện:

~~~text
Trước:
Khách hàng Nguyễn Văn A, email a@example.com, gọi từ số 0901234567.

Sau:
Khách hàng [CUSTOMER_REDACTED], email [EMAIL_REDACTED],
gọi từ [PHONE_REDACTED].
~~~

Masking giữ một phần để phục vụ đối chiếu:

~~~text
Số điện thoại kết thúc bằng ****5678.
~~~

Chỉ giữ phần cuối khi tác vụ thực sự cần phân biệt hai hồ sơ. Nếu không cần, hãy loại bỏ cả giá trị.

### 3.2. Pseudonymization

Pseudonymization thay định danh trực tiếp bằng một mã tham chiếu. Ví dụ, nhiều message trong một request có thể dùng [CUSTOMER_1] để model hiểu chúng nói về cùng một đối tượng mà không biết tên thật.

Token cần được tạo và quản lý ở backend. Nếu cần ánh xạ lại, giữ bảng mapping trong storage riêng có kiểm soát quyền, mã hóa và thời hạn ngắn. Không đưa bảng mapping vào prompt hoặc log.

Không dùng email hoặc ID tuần tự làm pseudonym. Token ngẫu nhiên theo request hoặc scope có giới hạn sẽ giảm khả năng liên kết dữ liệu giữa các lần xử lý. Nếu cùng một token được dùng lâu dài ở nhiều hệ thống, nó vẫn có thể trở thành định danh có thể liên kết.

### 3.3. Pseudonymization không phải anonymization

Pseudonymized data vẫn có thể được liên kết lại với một người thông qua bảng mapping hoặc dữ liệu phụ trợ. Chỉ gọi dữ liệu là anonymized khi việc nhận diện lại đã được loại bỏ theo tiêu chuẩn và bối cảnh áp dụng. Không đổi tên trường hoặc thay ID rồi mặc định dữ liệu đã vô danh.

## 4. Tạo AI context riêng thay vì gửi entity gốc

Một cách thực tế là chuyển entity nghiệp vụ sang DTO chỉ chứa trường đã được phê duyệt.

Ví dụ entity nội bộ:

~~~java
public record Customer(
    UUID id,
    String fullName,
    String email,
    String phone,
    String streetAddress,
    String paymentReference
) {}

public record Order(
    UUID id,
    UUID customerId,
    String status,
    LocalDate estimatedDelivery,
    String internalNote
) {}
~~~

Context gửi đến model:

~~~java
public record OrderAiContext(
    String orderReference,
    String status,
    LocalDate estimatedDelivery
) {}

public OrderAiContext toAiContext(Order order, String requestScopedReference) {
    return new OrderAiContext(
        requestScopedReference,
        order.status(),
        order.estimatedDelivery()
    );
}
~~~

Service kiểm tra quyền trước, rồi tạo context:

~~~java
public String explainOrder(
        UUID orderId,
        Principal principal,
        String question) {

    Order order = orderService.requireAccessible(orderId, principal);
    String safeReference = referenceService.createRequestScopedReference();
    OrderAiContext context = toAiContext(order, safeReference);

    String prompt = """
        Giải thích trạng thái đơn hàng dựa trên dữ liệu sau.
        Chỉ nêu trạng thái và ngày giao dự kiến.
        Nếu thiếu dữ liệu, hãy nói rõ là chưa có thông tin.

        Dữ liệu:
        - Mã tham chiếu: %s
        - Trạng thái: %s
        - Ngày dự kiến: %s

        Câu hỏi: %s
        """.formatted(
            context.orderReference(),
            context.status(),
            context.estimatedDelivery(),
            question
        );

    return chatClient.prompt()
        .user(prompt)
        .call()
        .content();
}
~~~

Ví dụ này minh họa ranh giới dữ liệu. Trong code thực tế, câu hỏi người dùng vẫn phải được xử lý như nội dung không đáng tin; nếu có thể chứa thông tin cá nhân, hãy chạy qua sanitizer phù hợp trước khi đưa vào prompt. Không đưa entity Customer vào hàm định dạng prompt.

### 4.1. Dùng allowlist cho context

Allowlist xác định trường nào được phép đi vào prompt. Cách này an toàn hơn denylist vì một trường mới thêm vào entity không tự động xuất hiện trong AI context.

Khi thay đổi entity nghiệp vụ, review cần kiểm tra:

- Trường mới có được thêm vào AI DTO không?
- Nếu có, mục đích sử dụng là gì?
- Có cần redaction hoặc generalization không?
- Provider hiện tại có được phép xử lý trường đó không?
- Test có xác nhận trường không cần thiết không bị gửi không?

Không serialize entity bằng Jackson rồi xóa vài field sau đó. Tạo DTO nhỏ từ đầu giúp kiểm soát rõ ràng hơn.

## 5. Sanitize nội dung tự do trước khi tạo prompt

Nội dung tự do như câu hỏi, email được dán vào, transcript hoặc ghi chú hỗ trợ có thể chứa PII và secret mà schema không thể phát hiện. Một pipeline sanitization có thể:

1. Chuẩn hóa encoding và giới hạn kích thước.
2. Phát hiện pattern nhạy cảm phổ biến.
3. Áp dụng DLP hoặc bộ phát hiện theo miền nghiệp vụ.
4. Redact hoặc pseudonymize giá trị theo policy.
5. Kiểm tra kết quả sau biến đổi.
6. Chỉ chuyển phần đã được phê duyệt vào prompt.

Ví dụ interface:

~~~java
public record SanitizedText(
    String value,
    Set<String> redactionTypes
) {}

public interface AiInputSanitizer {
    SanitizedText sanitize(String input);
}
~~~

Service sử dụng:

~~~java
SanitizedText safeQuestion = inputSanitizer.sanitize(request.question());

String answer = chatClient.prompt()
    .user(safeQuestion.value())
    .call()
    .content();
~~~

AiInputSanitizer là abstraction do ứng dụng định nghĩa. Implementation có thể kết hợp pattern detector, DLP service, dictionary nội bộ và rule theo loại dữ liệu. Không nên coi một regex đơn giản là bộ phát hiện PII đầy đủ.

### 5.1. Regex chỉ phù hợp với một số mẫu rõ ràng

Regex có thể phát hiện một số dạng email, số điện thoại hoặc mã định danh theo quy ước cụ thể. Nó thường bỏ sót:

- Tên người và địa chỉ viết tự do.
- Số điện thoại có dấu cách, dấu gạch hoặc mã quốc gia.
- Dữ liệu bị chia qua nhiều dòng hoặc ký tự Unicode tương tự.
- Secret có định dạng riêng của từng hệ thống.
- Thông tin nhạy cảm được diễn đạt gián tiếp.

Với dữ liệu rủi ro cao, cần DLP/PII detection phù hợp, rule theo miền, kiểm thử false positive/false negative và review thủ công khi cần. Sanitization cũng không thay thế quyền truy cập và kiểm soát mục đích.

### 5.2. Giữ ngữ nghĩa sau khi redact

Redaction quá mạnh có thể làm model không hiểu nhiệm vụ. Ví dụ, thay tất cả số bằng [NUMBER] có thể làm mất số lượng, ngày giao hoặc giá trị cần phân tích.

Hãy phân loại trường:

- Số liệu nghiệp vụ cần giữ nguyên nếu cần cho tính toán.
- Số tài khoản hoặc mã định danh cần che nếu không liên quan.
- Ngày có thể generalize thành tháng/tuần nếu độ chính xác ngày không cần.
- Tên người có thể thay bằng vai trò như “khách hàng”, “nhân viên hỗ trợ”.

Sau khi biến đổi, kiểm tra rằng model vẫn có đủ dữ liệu để hoàn thành nhiệm vụ và không thể suy ra thông tin đã bị loại bỏ từ context còn lại.

## 6. Giữ secret ở backend

Secret bao gồm API key của provider, access token, refresh token, private key, mật khẩu, connection string và signing key. Những giá trị này không cần thiết để model trả lời; chúng là credential của hạ tầng.

Quy tắc:

- Không chèn secret vào system prompt, user prompt hoặc tool description.
- Không lưu secret trong Memory hoặc RAG index.
- Không đưa secret vào structured output schema.
- Không log request header, environment variable hoặc raw exception có thể chứa credential.
- Lấy credential từ secret manager hoặc cơ chế quản lý secret của môi trường triển khai.
- Giới hạn scope, thời hạn và quyền của credential.
- Xoay vòng credential khi nghi ngờ bị lộ.

Ví dụ cấu hình:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

Biến môi trường là ví dụ cho cấu hình runtime; trong production có thể dùng secret manager hoặc cơ chế cấp credential của nền tảng. Không commit giá trị thật vào YAML, Docker image, log hoặc repository.

### 6.1. Tool không nên nhận secret qua model arguments

Giả sử model cần gửi email. Tool schema chỉ nên nhận nội dung, loại template và tham chiếu nghiệp vụ cần thiết:

~~~java
@Tool(description = "Gửi email đã được người dùng phê duyệt")
public SendResult sendApprovedEmail(
        @ToolParam String recipientReference,
        @ToolParam String subject,
        @ToolParam String body) {
    // Backend tra địa chỉ từ reference, kiểm tra quyền và gửi qua mail service.
}
~~~

Ví dụ này mô tả ranh giới thiết kế. Model không nhận mật khẩu SMTP, OAuth refresh token hoặc địa chỉ người nhận nếu không cần. Backend ánh xạ recipientReference sang địa chỉ thật, kiểm tra người dùng có quyền gửi và áp dụng bước xác nhận phù hợp.

Không để model tự tạo URL callback chứa token hoặc yêu cầu người dùng dán secret vào hội thoại.

## 7. Giảm dữ liệu trong Memory

Memory lưu lịch sử để duy trì ngữ cảnh. Nếu mọi message gốc được lưu vô thời hạn, ứng dụng có thể tạo một kho PII và secret ngoài dự kiến.

Các biện pháp:

- Chỉ lưu message cần cho tính liên tục của hội thoại.
- Redact secret và PII trước khi ghi vào memory store.
- Giới hạn số message hoặc dùng summary đã được lọc.
- Đặt retention theo mục đích và loại conversation.
- Ràng buộc conversation ID với người dùng/tenant đã xác thực.
- Kiểm tra quyền trước khi đọc hoặc xóa memory.
- Không đưa memory của tenant khác vào prompt.
- Xác định cách xử lý khi người dùng yêu cầu xóa hoặc sửa dữ liệu.

### 7.1. Summary cũng cần được giảm dữ liệu

Tóm tắt lịch sử không tự động an toàn hơn bản gốc. Summary có thể giữ nguyên tên, email, sức khỏe, số tài khoản hoặc bí mật kinh doanh. Trước khi lưu summary, chạy policy minimization giống như message mới.

Nếu cần nhớ sở thích như “muốn câu trả lời ngắn”, lưu preference đó thay vì toàn bộ cuộc hội thoại đã dẫn đến preference.

### 7.2. Memory không phải secret vault

Không lưu API key, mật khẩu hoặc token xác thực trong conversation memory với lý do “để model nhớ”. Credential phải nằm trong hệ thống quản lý secret, được service có quyền truy cập khi thực hiện tác vụ.

## 8. Giảm dữ liệu trong RAG

RAG có thể đưa nội dung từ nhiều tài liệu vào prompt. Rủi ro xuất hiện ở cả giai đoạn ingestion và retrieval.

### 8.1. Ingestion

Khi đưa tài liệu vào index:

- Chỉ thu thập tài liệu được phép sử dụng cho use case.
- Loại bỏ header/footer, chữ ký, thông tin cá nhân không cần và dữ liệu trùng.
- Phân loại tài liệu theo mức độ mật.
- Gắn metadata ACL, tenant, nguồn và thời hạn hiệu lực.
- Không index credential, secret hoặc file cấu hình chứa token.
- Đặt retention và quy trình xóa trên cả document, chunk và vector.

### 8.2. Retrieval

Khi truy xuất:

- Áp dụng ACL/tenant filter trước khi đưa chunk vào prompt.
- Chỉ lấy số chunk cần thiết.
- Giảm metadata xuống các trường model cần.
- Redact PII trong đoạn trích nếu không cần để trả lời.
- Giữ source ID nội bộ để backend tạo citation sau khi xác minh quyền.
- Không gửi toàn bộ tài liệu chỉ vì một đoạn nhỏ liên quan.

Ví dụ, model có thể nhận [DOC_1] cùng đoạn chính sách liên quan. Backend giữ ánh xạ [DOC_1] sang document ID thật và tạo link/citation sau khi kiểm tra người dùng có quyền xem nguồn.

### 8.3. Quyền truy cập phải được kiểm tra trước prompt

Không dựa vào prompt kiểu “chỉ sử dụng tài liệu mà người dùng có quyền xem”. Model không phải authorization engine. Retrieval layer phải lọc tài liệu theo principal/tenant trước khi tạo context.

## 9. Giảm dữ liệu trong Tool Calling và MCP

Tool calling giúp model yêu cầu ứng dụng đọc hoặc thực hiện thao tác. Tool schema, arguments và result đều có thể làm lộ dữ liệu.

Thiết kế tool theo nguyên tắc:

- Chỉ công bố tool cần cho use case.
- Mô tả tham số tối thiểu và không chứa secret.
- Dùng reference thay vì ID nhạy cảm nếu có thể.
- Backend kiểm tra quyền và validate arguments.
- Tool trả về summary hoặc các trường cần thiết, không trả toàn bộ database row.
- Loại bỏ PII không liên quan khỏi tool result trước khi đưa lại model.
- Giới hạn số bản ghi, thời gian và payload.

Với MCP, áp dụng cùng nguyên tắc cho tools, resources và prompts từ server. Khám phá capability không có nghĩa là phải đưa tất cả capability hoặc toàn bộ resource vào model context. Chỉ kết nối server đã được phê duyệt và giới hạn quyền theo nhiệm vụ.

Ví dụ: tool tra cứu đơn hàng chỉ trả status và estimatedDelivery; email, địa chỉ và payment reference vẫn nằm trong hệ thống nghiệp vụ. Nếu cần gửi email, một tool riêng thực hiện hành động sau khi backend xác thực người nhận.

## 10. Dữ liệu đa phương thức cũng cần minimization

Ảnh, audio và video có thể chứa dữ liệu không thể nhìn thấy trong text:

| Loại dữ liệu | Thông tin có thể bị lộ | Biện pháp |
|---|---|---|
| Ảnh | EXIF/GPS, khuôn mặt, biển số, màn hình, tài liệu ở nền | Loại metadata không cần, crop vùng liên quan, blur nội dung ngoài phạm vi |
| Audio | Tên, số điện thoại, giọng nói, nội dung nền, thông tin cuộc họp | Cắt đoạn liên quan, lọc transcript, giới hạn thời lượng |
| Video | Khuôn mặt, địa điểm, biển số, màn hình và âm thanh nền | Chọn frame cần thiết, giảm độ phân giải, tắt track không dùng |
| PDF/document scan | Chữ ký, số tài khoản, metadata tác giả, nội dung ẩn | Trích phần cần thiết, kiểm tra metadata và redaction |

Không gửi toàn bộ media nếu chỉ cần một vùng ảnh hoặc một đoạn audio. Với ảnh, kiểm tra EXIF và metadata trước khi gửi. Với audio/video, giới hạn thời lượng và chọn track cần thiết.

Transcript được tạo từ audio vẫn có thể chứa PII. Áp dụng sanitizer lên transcript trước khi đưa vào prompt hoặc Memory nếu dữ liệu nhận diện không cần cho nhiệm vụ.

## 11. Streaming: dữ liệu đã gửi không thể thu hồi

Với streaming, mỗi chunk có thể được gửi đến client ngay khi model sinh. Nếu một chunk chứa thông tin nhạy cảm, việc dừng stream sau đó không thu hồi được dữ liệu đã gửi.

Hãy cân nhắc:

- Chỉ stream nội dung đến client đã được xác thực và có quyền.
- Không stream prompt, tool arguments, provider metadata hoặc internal reasoning.
- Không ghi raw chunks vào log mặc định.
- Nếu cần DLP/output validation trước khi hiển thị, buffer một phần hoặc toàn bộ output trước khi gửi.
- Với nội dung rủi ro cao, dùng structured output hoặc response hoàn chỉnh rồi validate trước khi trả.
- Khi phát hiện vi phạm trong lúc stream, dừng gửi tiếp và ghi nhận sự cố; không giả định dữ liệu đã gửi có thể xóa.

Streaming giảm thời gian chờ nhưng tạo trade-off với khả năng kiểm tra toàn bộ output trước khi phát. Chọn cách trả kết quả theo mức độ nhạy cảm và hậu quả nếu model tiết lộ dữ liệu.

## 12. Output minimization và chống rò rỉ

Model có thể lặp lại PII từ prompt, Memory, RAG hoặc tool result. Trước khi lưu hoặc trả output, ứng dụng nên:

- Kiểm tra output có chứa secret hoặc PII ngoài mục đích không.
- Loại bỏ trường nội bộ không cần thiết khỏi structured response.
- Xác minh citation/source ID và quyền truy cập.
- Không trả tool result thô nếu chỉ cần một câu giải thích.
- Không để model tự tạo hoặc tiết lộ credential.
- Áp dụng DLP/output policy phù hợp với rủi ro.

Nếu model cần tạo email, chỉ yêu cầu nội dung email. Backend thêm địa chỉ nhận sau khi kiểm tra quyền và sự đồng ý cần thiết. Nếu model cần phân tích hồ sơ, chỉ trả phần kết luận cần cho người dùng, không đính kèm dữ liệu nguồn ngoài phạm vi.

Không coi output filter là biện pháp duy nhất. Nếu secret đã được đưa vào prompt, model có thể tiết lộ nó dù có hướng dẫn không được tiết lộ. Biện pháp tốt nhất là không đưa secret vào context từ đầu.

## 13. Logging, tracing và metrics không được trở thành bản sao dữ liệu

Log và trace thường được gửi đến nhiều hệ thống khác nhau. Nếu ghi prompt/response đầy đủ, các hệ thống quan sát sẽ trở thành nơi lưu dữ liệu nhạy cảm thứ hai.

Ưu tiên ghi metadata tối thiểu:

- Request ID và loại tác vụ.
- Model/provider và phiên bản cấu hình.
- Thời gian xử lý, số token hoặc usage ở mức cần thiết.
- Kết quả policy check (pass/blocked) và số trường đã redact.
- Error category và status.
- Tool name hoặc document reference đã được pseudonymize khi cần.

Tránh ghi:

- API key, access token, refresh token, password.
- Raw prompt và toàn bộ response mặc định.
- Transcript, ảnh, audio hoặc nội dung file.
- PII và dữ liệu nghiệp vụ chi tiết không cần cho chẩn đoán.
- Bảng ánh xạ pseudonym về danh tính thật.

Nếu cần sample nội dung để debug, phải có mục đích, quyền truy cập, redaction, thời hạn lưu và quy trình phê duyệt. Không đưa request ID, user ID hoặc email làm label metric có cardinality cao.

## 14. Retention, deletion và quyền truy cập

Giảm dữ liệu không chỉ là giảm prompt. Dữ liệu đã lưu cũng cần vòng đời rõ ràng.

| Kho dữ liệu | Câu hỏi cần trả lời |
|---|---|
| Conversation Memory | Lưu bao lâu? Ai được đọc? Xóa theo conversation hay theo người dùng? |
| RAG source và chunks | Xóa tài liệu gốc có xóa hết chunk, embedding và cache liên quan không? |
| Pseudonym mapping | Ai có quyền ánh xạ lại? Khi nào mapping hết hạn? |
| Provider request/response | Provider lưu bao lâu và theo điều khoản nào? |
| Application logs/traces | Có redaction không? Retention và quyền truy cập ra sao? |
| Generated output | Có chứa dữ liệu cá nhân hoặc bí mật được sao chép từ nguồn không? |
| Backups | Quy trình xóa có áp dụng ngay hay theo chu kỳ backup? |

Thiết lập retention theo mục đích và yêu cầu pháp lý/hợp đồng áp dụng. Không mặc định mọi dữ liệu phải lưu vô thời hạn để phục vụ “cải thiện AI”.

Quy trình xóa cần tính đến bản sao trong database, cache, vector index, object storage, log và backup theo khả năng của hệ thống. Xác định rõ dữ liệu nào có thể xóa trực tiếp, dữ liệu nào cần đánh dấu tombstone và thời điểm backup hết hạn.

## 15. Kiểm tra provider và luồng dữ liệu bên ngoài

Trước khi gửi dữ liệu cho model provider, cần hiểu:

- Provider và model nào nhận request.
- Khu vực xử lý dữ liệu và nơi lưu trữ.
- Provider có lưu prompt/response không và trong bao lâu.
- Dữ liệu có được dùng cho training hoặc cải thiện dịch vụ theo điều khoản nào.
- Có lựa chọn retention, zero data retention hoặc enterprise policy không.
- Subprocessor và dịch vụ trung gian nào có thể nhận dữ liệu.
- Dữ liệu nào được gửi khi bật tracing hoặc gateway logging.

Không giả định mọi provider có cùng chính sách. Đọc điều khoản, cấu hình tài khoản và hợp đồng áp dụng cho deployment cụ thể. Nếu không thể xác minh provider có được phép nhận loại dữ liệu đó hay không, hãy giảm dữ liệu hoặc không gửi dữ liệu đó cho tới khi có quyết định phù hợp.

## 16. Kiểm thử data minimization

Kiểm thử cần xác nhận dữ liệu được phép đi qua và dữ liệu phải bị loại bỏ không xuất hiện ở bất kỳ boundary nào.

### 16.1. Unit test sanitizer và mapper

Dùng dữ liệu giả có marker rõ ràng:

~~~java
@Test
void removesEmailAndPhoneFromPromptInput() {
    String input =
        "Liên hệ khách hàng test-person@example.invalid qua số 0900000000";

    SanitizedText result = sanitizer.sanitize(input);

    assertThat(result.value())
        .doesNotContain("test-person@example.invalid")
        .doesNotContain("0900000000")
        .contains("[EMAIL_REDACTED]")
        .contains("[PHONE_REDACTED]");
}
~~~

Test mapper cần xác nhận AI context không chứa field bị loại khỏi allowlist:

~~~java
@Test
void orderContextContainsOnlyRequiredFields() {
    OrderAiContext context = mapper.toAiContext(order, "order-ref-1");

    assertThat(context.orderReference()).isEqualTo("order-ref-1");
    assertThat(context.status()).isEqualTo("IN_TRANSIT");
    assertThat(context.estimatedDelivery()).isEqualTo(expectedDate);
    // DTO không có tên, email, số điện thoại hoặc payment reference.
}
~~~

### 16.2. Kiểm tra ranh giới provider

Mock ChatModel hoặc ChatClient ở service test và capture prompt được gửi. Dùng marker duy nhất cho email, token giả, địa chỉ và mã tài khoản; xác nhận marker nhạy cảm không xuất hiện trong prompt.

Kiểm tra cả:

- Prompt sau khi ghép system/user/context.
- Memory message trước khi lưu.
- RAG chunks sau ACL và redaction.
- Tool arguments và tool results.
- Log/trace test sink.
- Output trước khi lưu hoặc trả client.

### 16.3. Kiểm thử tích hợp và red-team

Tạo tập dữ liệu tổng hợp bao gồm:

- Email, số điện thoại và địa chỉ ở nhiều định dạng.
- Secret giả có pattern giống credential thật.
- PII nằm trong văn bản tự do, file và transcript.
- Nội dung prompt injection yêu cầu tiết lộ context.
- Tài liệu RAG thuộc tenant khác.
- Tool result chứa trường ngoài allowlist.

Đo false positive và false negative. Đừng dùng dữ liệu khách hàng thật trong test nếu dữ liệu tổng hợp có thể đáp ứng mục đích.

## 17. Lỗi thường gặp

| Cách làm | Rủi ro | Cách cải thiện |
|---|---|---|
| Serialize toàn bộ entity vào prompt | Gửi thừa PII, secret và field nội bộ | Tạo AI context DTO theo allowlist |
| Chỉ xóa email bằng regex | Bỏ sót nhiều dạng PII/secret | Dùng detector theo miền và test false negative |
| Đổi tên người thành ID nhưng giữ mapping trong prompt | Model vẫn có thể nhận diện hoặc ánh xạ lại | Giữ mapping riêng ở backend |
| Dùng Memory làm nơi lưu credential | Secret tồn tại trong lịch sử hội thoại | Dùng secret manager |
| Đưa toàn bộ RAG document vào prompt | Lộ dữ liệu và tăng token/chi phí | ACL, chunking, top-k và redaction |
| Tool trả toàn bộ database row | Model nhận dữ liệu ngoài mục đích | Tool trả projection tối thiểu |
| Log raw prompt để debug | Tạo bản sao PII/secret trong observability | Log metadata và redacted sample |
| Stream mọi token ngay lập tức | Không thể thu hồi dữ liệu đã gửi | Chọn buffering/DLP theo mức rủi ro |
| Chỉ lọc output | Secret đã có thể lộ trong prompt/provider | Ngăn dữ liệu không cần thiết từ đầu |
| Lưu mọi dữ liệu vô thời hạn | Tăng hậu quả khi xảy ra sự cố | Retention và deletion theo mục đích |

## 18. Bài tập thực hành

Xây dựng endpoint giải thích trạng thái đơn hàng bằng Spring AI:

1. Xác định mục đích: giải thích status và ETA.
2. Liệt kê trường backend cần và trường model thực sự cần.
3. Tạo OrderAiContext chỉ chứa mã tham chiếu, status và ETA.
4. Kiểm tra quyền truy cập đơn hàng trước khi tạo context.
5. Sanitize câu hỏi tự do để loại email, số điện thoại và secret giả.
6. Gửi context tối thiểu qua ChatClient.
7. Không lưu prompt gốc vào Memory; nếu cần lịch sử, chỉ lưu phiên bản đã lọc.
8. Nếu dùng RAG, lọc ACL và chỉ đưa đoạn chính sách liên quan vào prompt.
9. Nếu dùng tool, chỉ trả các trường được allowlist và không truyền credential qua arguments.
10. Ghi log request ID, model, thời gian và số trường đã redact; không log raw prompt.
11. Viết test capture prompt và xác nhận marker nhạy cảm không xuất hiện.
12. Đặt retention cho memory, output và log.

Mở rộng bài tập bằng một yêu cầu gửi email: model chỉ tạo subject/body; backend lấy địa chỉ nhận từ hệ thống có thẩm quyền, kiểm tra quyền và yêu cầu xác nhận trước khi gửi.

## 19. Những điểm cần nhớ

- Chỉ đưa vào model dữ liệu cần cho nhiệm vụ cụ thể; không serialize toàn bộ entity nghiệp vụ.
- Tạo AI context DTO theo allowlist và kiểm tra quyền ở backend trước khi tạo prompt.
- Redaction loại bỏ giá trị; masking giữ một phần; pseudonymization thay định danh bằng alias nhưng vẫn có thể ánh xạ lại.
- Pseudonymization không đồng nghĩa anonymization.
- Regex chỉ phát hiện được một số mẫu; cần DLP/rule theo miền và kiểm thử.
- Secret/credential phải ở backend hoặc secret manager, không nằm trong prompt, Memory, RAG, tool arguments hay log.
- Áp dụng minimization cho Memory, RAG, Tool Calling, MCP, audio, image và video.
- Streaming có thể gửi dữ liệu trước khi kiểm tra toàn bộ output; chọn buffering theo mức rủi ro.
- Log/trace cũng là nơi lưu dữ liệu; ưu tiên metadata tối thiểu và redaction.
- Đặt retention, access control và deletion cho mọi bản sao dữ liệu.
- Kiểm thử ở boundary để chứng minh dữ liệu nhạy cảm không rời khỏi ứng dụng ngoài mục đích.

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI — Multimodality](https://docs.spring.io/spring-ai/reference/api/multimodality.html)
