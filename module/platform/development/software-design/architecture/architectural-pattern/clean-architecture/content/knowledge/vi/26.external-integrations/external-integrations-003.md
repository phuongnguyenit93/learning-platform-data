# Dùng anti-corruption layer khi ngôn ngữ hoặc mô hình bên ngoài khác biệt

## 1. Vấn đề: tích hợp thành công về kỹ thuật nhưng làm hỏng mô hình nội bộ

Một nền tảng học tập tích hợp với hệ thống LMS của đối tác. LMS gọi người học là student, bài học là module, trạng thái hoàn thành có các giá trị passed, done, in_progress; API của nó trả thời gian theo múi giờ riêng và dùng mã khóa học do đối tác quản lý. Trong hệ thống nội bộ, khái niệm lại là Learner, Lesson, CompletionStatus, CourseId và thời điểm UTC.

Nếu đưa trực tiếp DTO, enum, ID và quy tắc của LMS vào domain/application, mô hình nội bộ dần bị chi phối bởi ngôn ngữ của đối tác. Khi nhà cung cấp đổi tên trường, thêm trạng thái hoặc thay cách biểu diễn thời gian, thay đổi lan sang use case, entity, API và test.

**Anti-corruption layer (ACL)** là lớp chuyển đổi và bảo vệ ranh giới giữa hai mô hình. Nó dịch ngôn ngữ, cấu trúc, ý nghĩa và lỗi của hệ thống bên ngoài sang hợp đồng mà ứng dụng sở hữu; chiều ngược lại, nó chuyển yêu cầu nội bộ thành cách biểu diễn mà đối tác hiểu. Mục tiêu là để mô hình nội bộ tiếp tục phản ánh nghiệp vụ của chính sản phẩm.

Trong Clean Architecture, ACL thường nằm ở **adapter tích hợp bên ngoài**. Nó phụ thuộc vào các port/model do application sở hữu và có thể dùng SDK, HTTP client, schema hoặc DTO của vendor ở phía ngoài. Domain và use case không import các kiểu đó.

## 2. Khi nào cần ACL?

Không phải mọi tích hợp đều cần một lớp dịch phức tạp. Một adapter đơn giản có thể đủ khi API bên ngoài đã có ngữ nghĩa gần như trùng với hợp đồng nội bộ, ít biến động và không có quy tắc chuyển đổi đáng kể.

| Dấu hiệu | Rủi ro nếu không có ACL |
| --- | --- |
| Tên khái niệm giống nhau nhưng nghĩa khác | completed của đối tác có thể không đồng nghĩa với hoàn thành theo chính sách nội bộ |
| Một trạng thái ngoài tương ứng nhiều trạng thái trong | Mất thông tin hoặc áp dụng sai quy tắc |
| Nhiều trạng thái ngoài cần hợp nhất | Quy tắc mapping bị lặp trong use case |
| ID ngoài khác ID nội bộ | Domain bị ràng buộc vào mã định danh của vendor |
| Đơn vị, timezone, tiền tệ hoặc precision khác nhau | Sai số, sai thời điểm hoặc sai giá trị nghiệp vụ |
| API ngoài có lifecycle/error semantics riêng | Retry, timeout và lỗi vendor lan vào core |
| Vendor thường xuyên đổi schema hoặc version | Thay đổi kỹ thuật gây lan truyền trong ứng dụng |
| Nhiều hệ thống ngoài biểu diễn cùng một khái niệm theo cách khác nhau | Domain phải biết từng nhà cung cấp |

Nên đầu tư ACL khi **khác biệt ngữ nghĩa hoặc chi phí thay đổi lan truyền đáng kể**. Nếu chỉ đổi tên một trường và mapping một-một ổn định, một mapper nhỏ trong adapter có thể là đủ. ACL không phải lý do để tạo abstraction cho mọi DTO.

### 2.1. Phân biệt adapter, mapper và anti-corruption layer

- **Adapter** chuyển đổi giao diện để hai thành phần có thể giao tiếp; đây là vai trò kiến trúc ở boundary.
- **Mapper** chuyển đổi cấu trúc/giá trị giữa hai kiểu dữ liệu.
- **Anti-corruption layer** xử lý rộng hơn khi hai mô hình có khác biệt về ngôn ngữ hoặc ý nghĩa: mapping, chuẩn hóa trạng thái, quy đổi đơn vị, giải quyết identity, diễn giải lỗi và bảo vệ invariant nội bộ.

ACL thường được triển khai bên trong một hoặc nhiều adapter và sử dụng mapper. Không cần đặt tên mọi class là AntiCorruptionLayer; quan trọng là trách nhiệm dịch và hướng phụ thuộc.

## 3. Vị trí ACL trong Clean Architecture

Có hai chiều tích hợp chính:

1. **Inbound integration:** đối tác gọi webhook hoặc gửi message vào hệ thống. Adapter xác thực nguồn gửi, parse schema ngoài, dịch sang command nội bộ rồi gọi input port.
2. **Outbound integration:** use case cần gọi dịch vụ ngoài. Application định nghĩa output port bằng ngôn ngữ nội bộ; adapter chuyển request sang API vendor và dịch response/lỗi về kiểu nội bộ.

```mermaid
flowchart LR
    EXT["External LMS / API"] --> IN["Inbound adapter + ACL"]
    IN --> IP["Application input port"]
    IP --> UC["Use case"]
    UC --> OP["Application output port"]
    OP --> OUT["Outbound adapter + ACL"]
    OUT --> EXT2["External service"]
    UC --> DOM["Domain model / policies"]
```

Mũi tên thể hiện luồng giao tiếp. Quy tắc quan trọng là **source dependency hướng vào trong**: application định nghĩa port; adapter ngoài hiện thực port. Domain không biết SDK, payload, status code hoặc exception của vendor.

### 3.1. Nguyên tắc đặt trách nhiệm

| Trách nhiệm | Nơi phù hợp |
| --- | --- |
| HTTP signature, auth header, webhook envelope | Inbound adapter |
| DTO/schema do vendor định nghĩa | Adapter/ACL |
| Đổi external ID sang internal ID | ACL qua identity mapping port/repository |
| Quy đổi trạng thái và đơn vị | ACL nếu là khác biệt giữa hai mô hình |
| Quyết định một học viên có đủ điều kiện hoàn thành hay không | Domain/application policy |
| Lưu trạng thái hoàn thành nội bộ | Output port và persistence adapter |
| Retry/timeout/circuit breaker khi gọi vendor | Outbound adapter hoặc integration orchestration |
| Chuyển kết quả nghiệp vụ thành HTTP response nội bộ | Presenter/API adapter |

ACL không được tự quyết định chính sách nội bộ chỉ để làm cho vendor chạy được. Ví dụ, nếu vendor gửi passed, ACL có thể dịch sang một kết quả đánh giá nội bộ đã định nghĩa; nhưng việc kết quả đó có cấp chứng chỉ hay không vẫn do use case/domain policy quyết định.

## 4. Bảo vệ ngôn ngữ nội bộ bằng hợp đồng do ứng dụng sở hữu

Ví dụ use case ghi nhận kết quả hoàn thành bài học. Hợp đồng nội bộ dùng thuật ngữ của sản phẩm:

```java
// domain/completion/CompletionStatus.java
package vn.edu.learning.completion.domain;

public enum CompletionStatus {
    IN_PROGRESS,
    COMPLETED,
    PASSED,
    FAILED
}
```

```java
// application/completion/RecordLessonCompletion.java
package vn.edu.learning.completion.application;

public interface RecordLessonCompletion {
    void execute(RecordLessonCompletionCommand command);
}
```

```java
// application/completion/RecordLessonCompletionCommand.java
package vn.edu.learning.completion.application;

import java.time.Instant;
import java.util.Objects;
import java.util.Optional;
import vn.edu.learning.completion.domain.CompletionStatus;
import vn.edu.learning.completion.domain.LearnerId;
import vn.edu.learning.completion.domain.LessonId;

public record RecordLessonCompletionCommand(
        LearnerId learnerId,
        LessonId lessonId,
        CompletionStatus status,
        Optional<Instant> completedAt) {
    public RecordLessonCompletionCommand {
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(lessonId);
        Objects.requireNonNull(status);
        completedAt = completedAt == null
                ? Optional.empty() : completedAt;
    }
}
```

LearnerId và LessonId là value types thuộc mô hình nội bộ (ví dụ record wrapper quanh ID). Command không chứa VendorXWebhook, student_ref, module_code, OffsetDateTime hay SDK response. Những kiểu đó chỉ xuất hiện ở adapter.

Output port cho lưu trạng thái cũng dùng ngôn ngữ nội bộ:

```java
// application/completion/CompletionRepository.java
package vn.edu.learning.completion.application;

public interface CompletionRepository {
    void record(RecordLessonCompletionCommand command);
}
```

Use case có thể kiểm tra trạng thái hiện tại, tính hợp lệ của chuyển trạng thái và lưu qua repository. ACL chỉ dịch dữ liệu ngoài thành command; nó không được bỏ qua use case rồi ghi thẳng vào bảng domain.

## 5. Ví dụ inbound ACL: webhook từ LMS đối tác

Giả sử vendor gửi payload:

```json
{
  "event": "module.progress.changed",
  "student_ref": "stu-9081",
  "module_ref": "mod-221",
  "state": "passed",
  "completed_at": "2026-11-20T17:30:00+07:00",
  "score_percent": 87.5
}
```

Đây là ngôn ngữ và schema của đối tác. Hệ thống nội bộ cần learner/lesson ID đã ánh xạ, trạng thái nội bộ và thời điểm tuyệt đối. Không nên để use case tự đọc student_ref hoặc tự hiểu chuỗi passed.

### 5.1. DTO ngoài chỉ tồn tại ở adapter

```java
// adapters/lms/vendorx/VendorXProgressWebhook.java
package vn.edu.learning.adapters.lms.vendorx;

import java.math.BigDecimal;

public record VendorXProgressWebhook(
        String event,
        String student_ref,
        String module_ref,
        String state,
        String completed_at,
        BigDecimal score_percent) {}
```

Tên field giữ nguyên schema vendor để deserialize chính xác. Không tái sử dụng DTO này làm domain entity hoặc application command.

### 5.2. Identity mapping là một capability rõ ràng

External ID không phải internal ID. Một mapping port có thể được application sở hữu nếu use case cần tra identity đối tác:

```java
// application/integrations/ExternalIdentityLookup.java
package vn.edu.learning.integrations;

import java.util.Optional;
import vn.edu.learning.completion.domain.LearnerId;
import vn.edu.learning.completion.domain.LessonId;

public interface ExternalIdentityLookup {
    Optional<LearnerId> learnerId(String partnerCode, String externalId);
    Optional<LessonId> lessonId(String partnerCode, String externalId);
}
```

Implementation có thể đọc bảng ánh xạ hoặc identity service. Giá trị partnerCode là mã đối tác đã được cấu hình/allowlist, không phải chuỗi tùy ý do webhook tự khai báo. Không tìm thấy mapping là lỗi tích hợp cần quarantine hoặc xử lý theo quy trình; không tự tạo learner/lesson nội bộ từ mọi ID lạ.

### 5.3. Dịch trạng thái và thời gian có kiểm soát

```java
// adapters/lms/vendorx/VendorXCompletionTranslator.java
package vn.edu.learning.adapters.lms.vendorx;

import vn.edu.learning.completion.application.*;
import vn.edu.learning.completion.domain.CompletionStatus;
import vn.edu.learning.completion.domain.LearnerId;
import vn.edu.learning.completion.domain.LessonId;
import vn.edu.learning.integrations.ExternalIdentityLookup;

import java.time.OffsetDateTime;
import java.util.Optional;

final class VendorXCompletionTranslator {
    private static final String PARTNER = "vendor-x";
    private final ExternalIdentityLookup identities;

    VendorXCompletionTranslator(ExternalIdentityLookup identities) {
        this.identities = identities;
    }

    RecordLessonCompletionCommand translate(
            VendorXProgressWebhook payload) {
        LearnerId learner = identities.learnerId(
                PARTNER, payload.student_ref())
            .orElseThrow(() -> new UnknownExternalIdentity("student"));
        LessonId lesson = identities.lessonId(
                PARTNER, payload.module_ref())
            .orElseThrow(() -> new UnknownExternalIdentity("module"));

        CompletionStatus status = switch (payload.state()) {
            case "in_progress" -> CompletionStatus.IN_PROGRESS;
            case "done" -> CompletionStatus.COMPLETED;
            case "passed" -> CompletionStatus.PASSED;
            case "failed" -> CompletionStatus.FAILED;
            default -> throw new UnsupportedVendorValue(
                    "state", payload.state());
        };

        Optional<java.time.Instant> completedAt =
                Optional.ofNullable(payload.completed_at())
                        .map(OffsetDateTime::parse)
                        .map(OffsetDateTime::toInstant);

        return new RecordLessonCompletionCommand(
                learner, lesson, status, completedAt);
    }
}
```

Đây là mapping ví dụ dựa trên giả định hợp đồng vendor đã xác nhận rằng done và passed là hai kết quả khác nhau. Nếu sản phẩm chỉ có một trạng thái COMPLETED, cần quyết định rõ có giữ outcome đánh giá ở model khác hay không; không tự gộp passed và done nếu làm mất ý nghĩa nghiệp vụ.

OffsetDateTime parse offset trong payload rồi chuyển thành Instant, tránh bỏ mất timezone. Nếu vendor gửi timestamp không có offset, cần quy định timezone nguồn trong hợp đồng; không mặc định theo timezone máy chạy.

Các exception UnknownExternalIdentity và UnsupportedVendorValue là kiểu lỗi của ACL, được adapter bắt và chuyển sang quarantine/alert phù hợp. Không để exception vendor hoặc chuỗi status lạ chạy vào domain.

DateTimeParseException từ timestamp sai định dạng cũng là lỗi payload ngoài; handler nên quarantine/đếm metric theo loại lỗi, không thay bằng thời điểm hiện tại. Việc chọn timestamp mặc định có thể làm sai lịch sử hoàn thành.

Ví dụ chưa đưa score_percent vào command vì use case minh họa chỉ ghi nhận trạng thái. Nếu điểm số có ý nghĩa với nghiệp vụ, hãy tạo value object nội bộ (ví dụ Score với miền 0..100), kiểm tra precision/range rồi chuyển sang command; nếu không dùng, ghi rõ là trường ngoài không thuộc contract nội bộ. Tương tự, nếu trạng thái kết thúc bắt buộc phải có completed_at, application/domain phải từ chối command thiếu thời điểm theo invariant đã định nghĩa.

## 6. Inbound adapter: xác thực, dịch và chống xử lý lặp

Webhook adapter không chỉ deserialize payload. Luồng nhận nên tách rõ:

1. Xác minh chữ ký trên raw request body theo cơ chế vendor quy định; kiểm timestamp/nonce nếu giao thức hỗ trợ.
2. Xác định partner từ endpoint/credential đã cấu hình, không tin trường partner trong body.
3. Parse schema/version; từ chối hoặc quarantine version không hỗ trợ.
4. Kiểm tra event ID và áp dụng idempotency.
5. Dịch DTO qua ACL thành command nội bộ.
6. Gọi input port của use case.
7. Ghi nhận kết quả để webhook retry không tạo side effect lặp.

### 6.1. Ví dụ adapter điều phối

Đoạn sau là pseudocode để làm rõ thứ tự; các verifier, decoder và inbox là thành phần của adapter:

```java
final class VendorXWebhookHandler {
    private final WebhookSignatureVerifier signatures;
    private final VendorXDecoder decoder;
    private final VendorXCompletionTranslator translator;
    private final RecordLessonCompletion useCase;
    private final EventInbox inbox;

    WebhookResponse handle(byte[] rawBody, String signature, String eventId) {
        signatures.verify(rawBody, signature);
        VendorXProgressWebhook payload = decoder.decode(rawBody);
        RecordLessonCompletionCommand command = translator.translate(payload);

        inbox.processOnce("vendor-x", eventId, () -> useCase.execute(command));
        return WebhookResponse.accepted();
    }
}
```

Pseudocode giả định inbox bảo đảm khóa duy nhất cho cặp partner/event ID và phối hợp trạng thái xử lý với nghiệp vụ bằng transaction hoặc workflow có thể đối soát. Nếu kiểm tra đã xử lý và ghi dấu là hai thao tác riêng không có khóa, hai webhook đồng thời có thể cùng vượt qua kiểm tra. Một cách triển khai phổ biến là inbox table với unique key, trạng thái RECEIVED/PROCESSING/PROCESSED/FAILED và cơ chế lease/retry.

Không trả 2xx trước khi event được lưu bền vững vào inbox hoặc xử lý thành công theo hợp đồng đã chọn. Nếu trả lỗi tạm thời, vendor có thể retry; vì vậy consumer vẫn cần idempotency. Event ID phải đến từ hợp đồng đối tác, không tự tạo từ chuỗi JSON có thể thay đổi cách serialize.

### 6.2. Unknown value và identity không khớp

Nếu trạng thái mới xuất hiện, không tự map về COMPLETED, IN_PROGRESS hoặc một giá trị mặc định. Có ba lựa chọn:

- **Reject/quarantine:** lưu partner, event ID và lý do; cảnh báo để cập nhật mapping.
- **Defer:** giữ event để xử lý sau khi identity mapping hoặc cấu hình được bổ sung.
- **Ignore có kiểm soát:** chỉ khi hợp đồng cho biết event đó không liên quan đến nghiệp vụ; ghi metric/audit để phát hiện thay đổi.

Không âm thầm bỏ qua event có thể làm mất tiến độ. Cũng không đưa nguyên payload chưa tin cậy vào log; chỉ lưu raw payload khi có chính sách bảo mật, retention và truy cập phù hợp.

## 7. Outbound ACL: application gọi dịch vụ bằng ngôn ngữ nội bộ

Giả sử use case cần phát hành chứng chỉ số qua credential provider. Application định nghĩa port theo khái niệm sản phẩm:

```java
// application/certificates/CredentialPublisher.java
package vn.edu.learning.certificates.application;

public interface CredentialPublisher {
    PublishCredentialResult publish(CredentialPublication publication);
}
```

CredentialPublication chứa dữ liệu nội bộ cần phát hành, ví dụ certificate ID, subject, issuer và thời điểm hiệu lực. Nó không chứa request object của SDK vendor.

Adapter chuyển sang schema bên ngoài:

```java
// adapters/credentials/vendorz/VendorZCredentialAdapter.java
package vn.edu.learning.adapters.credentials.vendorz;

import vn.edu.learning.certificates.application.*;

final class VendorZCredentialAdapter implements CredentialPublisher {
    private final VendorZClient client;
    private final VendorZRequestMapper mapper;

    VendorZCredentialAdapter(VendorZClient client, VendorZRequestMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public PublishCredentialResult publish(CredentialPublication publication) {
        VendorZCreateRequest request = mapper.toVendorRequest(publication);
        VendorZResponse response = client.createCredential(request);
        return mapper.toApplicationResult(response);
    }
}
```

Các kiểu VendorZ chỉ được dùng trong package adapter. Mapper phải dịch cả giá trị và semantics: trạng thái accepted có thể chỉ có nghĩa đã nhận yêu cầu, chưa chắc chứng chỉ đã phát hành bền vững. Application result cần phân biệt SUBMITTED, PUBLISHED, REJECTED hoặc UNKNOWN theo nhu cầu; không map mọi HTTP 2xx thành PUBLISHED.

### 7.1. Đừng để adapter quyết định chính sách

ACL có thể quy đổi valid_until sang Instant, map trạng thái nhà cung cấp và chuẩn hóa lỗi. Nhưng việc chứng chỉ có được phép phát hành, thu hồi hay gia hạn phải do use case/domain policy quyết định. Adapter không được bỏ qua validation nội bộ chỉ vì API vendor chấp nhận request.

## 8. Chuẩn hóa lỗi, retry và trạng thái chưa rõ

Vendor có thể trả lỗi theo nhiều dạng: HTTP 400 với mã lỗi trong body, HTTP 429, 5xx, timeout, lỗi chữ ký, conflict hoặc response không parse được. Không đưa VendorZException hoặc WebClientResponseException vào application.

ACL/outbound adapter nên phân loại:

| Lỗi ngoài | Ý nghĩa nội bộ có thể dùng | Xử lý |
| --- | --- | --- |
| 400 do dữ liệu không được hỗ trợ | Request bị đối tác từ chối theo contract | Không retry mù; kiểm tra mapping |
| 401/403 của credential service | Credential/configuration integration lỗi | Cảnh báo vận hành, không coi là lỗi người học |
| 404 external identity | Không tìm thấy mapping/resource ngoài | Reconcile hoặc trả kết quả không tìm thấy theo use case |
| 409 duplicate/existing | Có thể đã được tạo trước đó | Lookup/đối soát theo idempotency key |
| 429 | Bị giới hạn tốc độ | Backoff có giới hạn, tôn trọng Retry-After |
| 5xx hoặc timeout | Dịch vụ ngoài tạm không sẵn sàng | Retry có kiểm soát nếu thao tác an toàn |
| Timeout sau khi gửi request | Kết quả có thể đã commit | Trạng thái UNKNOWN; truy vấn/đối soát trước khi gửi lại |
| Schema response không hiểu được | Contract/version không tương thích | Quarantine, alert; không giả thành success |

**Timeout không đồng nghĩa request chưa được thực hiện.** Nếu vendor đã tạo chứng chỉ nhưng response bị mất, retry có thể tạo bản trùng. Dùng idempotency key ổn định nếu API hỗ trợ; nếu không, cần lookup/reconciliation hoặc workflow trạng thái chưa rõ.

Retry thuộc integration policy: giới hạn số lần, exponential backoff có jitter, deadline tổng, circuit breaker khi cần và phân biệt lỗi retryable với permanent. Không retry vô hạn trong request thread hoặc biến lỗi vendor thành lỗi validation của người học.

## 9. Schema evolution và versioning

Hệ thống ngoài có thể thêm field, đổi enum hoặc phát hành API version mới. ACL là nơi hấp thụ khác biệt, nhưng cần quy tắc rõ:

- **Field mới tùy chọn:** có thể bỏ qua nếu không ảnh hưởng semantics; ghi nhận khi cần.
- **Field mới bắt buộc:** cập nhật decoder/mapper và contract tests trước khi bật version.
- **Enum mới:** không map mặc định; quarantine hoặc xử lý theo chính sách đã duyệt.
- **Field bị đổi nghĩa:** xem là thay đổi contract, không chỉ đổi tên.
- **Field bị xóa:** xác định dữ liệu nội bộ có còn đủ để thực hiện use case không.
- **API version cũ/mới song song:** có thể có decoder riêng cùng chuyển về một hợp đồng nội bộ ổn định.

Không cần làm domain hỗ trợ mọi version vendor. Có thể cô lập từng translator/adapter theo version và cho chúng cùng tạo một hợp đồng nội bộ. Khi một version hết sử dụng, loại bỏ adapter tương ứng mà không phải dọn logic vendor khỏi domain.

### 9.1. Bảo toàn dữ liệu và provenance

Một số thông tin ngoài không có chỗ tương ứng trong domain. Không nên nhét mọi field vào entity chỉ để “không mất dữ liệu”. Hãy phân biệt:

- Dữ liệu cần cho quyết định nghiệp vụ: chuyển thành model nội bộ có ý nghĩa.
- Dữ liệu phục vụ audit/đối soát: lưu integration metadata ở nơi phù hợp, có retention/access policy.
- Dữ liệu không cần: bỏ qua có chủ đích.

Nếu cần lưu nguồn gốc, có thể lưu partner, external reference, external event ID và version schema ở integration record. Không để external ID thay thế ID nội bộ làm khóa chính.

## 10. Bảo mật và vận hành ở boundary

ACL nhận dữ liệu không hoàn toàn do ứng dụng kiểm soát. Cần:

- Xác minh chữ ký webhook trên raw body, chống replay nếu giao thức hỗ trợ.
- Dùng allowlist partner/endpoint và credential scope tối thiểu.
- Validate kích thước, encoding, content type và schema trước khi xử lý.
- Không tin external ID để quyết định quyền truy cập nội bộ.
- Không log token, signature, secret hoặc payload có PII nguyên văn.
- Đặt timeout, rate limit và concurrency limit cho outbound calls.
- Ghi correlation ID, partner code, external event ID và error category an toàn.
- Theo dõi unknown status, unmapped identity, schema parse failures, retry count, quarantine backlog và commit-unknown.

Nếu một partner bị lỗi, circuit breaker hoặc bulkhead có thể ngăn sự cố lan sang use case khác. Những cơ chế này thuộc integration adapter/orchestration; domain không cần biết circuit đang mở.

## 11. Kiểm thử ACL

Kiểm thử không chỉ xác nhận JSON được map sang object. Cần chứng minh **ý nghĩa nội bộ được giữ đúng** và thay đổi vendor không lan vào core.

| Cấp test | Nội dung |
| --- | --- |
| Mapper unit | Field, enum, timezone, đơn vị và null/default được dịch đúng |
| Identity mapping | External ID được ánh xạ đúng; ID không tồn tại không tự tạo nội bộ |
| Contract test | Payload thực tế theo schema/version được chấp nhận hoặc từ chối đúng |
| Adapter integration | Auth, HTTP client, timeout, status code và response parsing |
| Idempotency | Event giao lặp không ghi nhận completion hoặc phát hành credential hai lần |
| Fault test | 429, 5xx, timeout trước/sau commit, malformed response |
| Application test | Use case chỉ nhận command nội bộ và thực thi policy như nhau với các partner |
| Security test | Sai chữ ký, replay, tenant/learner mismatch bị từ chối |

Ví dụ unit test mapping:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import vn.edu.learning.completion.application.RecordLessonCompletionCommand;
import vn.edu.learning.completion.domain.CompletionStatus;

@Test
void translatesVendorStateAndOffsetTimestamp() {
    var payload = new VendorXProgressWebhook(
            "module.progress.changed",
            "stu-9081",
            "mod-221",
            "passed",
            "2026-11-20T17:30:00+07:00",
            new BigDecimal("87.5"));

    RecordLessonCompletionCommand command = translator.translate(payload);

    assertEquals(CompletionStatus.PASSED, command.status());
    assertEquals(
            Instant.parse("2026-11-20T10:30:00Z"),
            command.completedAt().orElseThrow());
}
```

Ví dụ dùng JUnit; đặt test cùng package adapter để gọi translator package-private và inject identity lookup fake trả đúng LearnerId/LessonId. Thêm test cho trạng thái không hỗ trợ để bảo đảm translator từ chối/quarantine thay vì gán mặc định.

### 11.1. Contract tests bảo vệ nhiều nhà cung cấp

Nếu hai LMS đều hiện thực cùng một port nội bộ, có thể chạy cùng application contract suite trên các adapter. Kiểm tra các invariant như:

- Cùng một external event ID không tạo side effect hai lần.
- Timestamp được chuyển về cùng semantics thời gian.
- Trạng thái không rõ không bị coi là hoàn thành.
- External identity không thể trỏ sang learner khác ngoài mapping.
- Lỗi tạm thời và lỗi vĩnh viễn được phân loại đúng.

Không giả định hai vendor có tính năng tương đương. Nếu một vendor không hỗ trợ capability cần thiết, adapter phải trả trạng thái không hỗ trợ rõ ràng hoặc application dùng capability riêng; không giả lập thành công.

## 12. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng vendor DTO làm command | Core phụ thuộc schema ngoài | Dịch sang model nội bộ |
| Đưa enum vendor vào domain | Thêm giá trị ngoài làm vỡ policy | Map bằng allowlist ở ACL |
| Map trạng thái lạ về default | Mất dữ liệu/nghiệp vụ sai | Reject/quarantine/explicit decision |
| Dùng external ID làm internal primary key | Identity nội bộ phụ thuộc đối tác | Identity mapping riêng |
| Gộp adapter và domain policy | Vendor quyết định quy tắc sản phẩm | ACL dịch; use case/domain quyết định |
| Bắt mọi exception rồi trả success | Mất event và che giấu sự cố | Phân loại lỗi, retry/reconcile |
| Retry mọi lỗi | Duplicate side effect và retry storm | Idempotency + retry policy |
| Coi HTTP 2xx là nghiệp vụ hoàn tất | Nhầm accepted với committed/published | Map lifecycle rõ |
| Copy toàn bộ payload vào domain | Mô hình nội bộ phình theo vendor | Chọn dữ liệu có ý nghĩa; metadata lưu riêng |
| Tạo ACL cho mọi DTO một-một | Abstraction dư thừa | Chỉ tăng lớp dịch khi có khác biệt đáng kể |

## 13. Quy trình xây dựng anti-corruption layer

1. Xác định bounded context nội bộ và thuật ngữ chuẩn của sản phẩm.
2. Thu thập schema, enum, identity, đơn vị, lifecycle và error semantics của đối tác.
3. Lập bảng mapping hai chiều; đánh dấu trường hợp một-một, một-nhiều, mất thông tin và chưa rõ nghĩa.
4. Định nghĩa input/output port bằng model nội bộ, không import SDK/vendor type.
5. Tạo DTO/decoder riêng cho từng provider/version.
6. Viết translator cho identity, trạng thái, thời gian, đơn vị và lỗi.
7. Quyết định unknown value, unmapped identity, retry, idempotency và quarantine.
8. Để composition root nối adapter với port; không khởi tạo vendor client trong domain/use case.
9. Viết mapper, contract, integration, security và fault tests.
10. Theo dõi schema drift/unknown values và loại bỏ translator/version cũ khi không còn dùng.

## 14. Kết luận

Anti-corruption layer bảo vệ mô hình nội bộ khi hệ thống ngoài có ngôn ngữ, identity, lifecycle hoặc semantics khác biệt. Nó không chỉ đổi tên field: ACL dịch ý nghĩa, quy đổi đơn vị/thời gian, ánh xạ identity, chuẩn hóa lỗi và giữ các quyết định nghiệp vụ trong domain/application.

Trong Clean Architecture, đặt ACL ở adapter tích hợp. Application sở hữu port và model trung lập; adapter được phép biết SDK, DTO và schema vendor. Với inbound event, xác thực và parse trước khi dịch thành command; với outbound call, dịch request nội bộ sang contract ngoài rồi chuyển response/lỗi về kết quả có nghĩa. Unknown values, timeout sau commit và event giao lặp phải có chính sách rõ, không được âm thầm map thành success.

**Câu hỏi tự đánh giá:** Nếu ngày mai thay LMS hoặc credential provider, những thay đổi về tên trường, trạng thái, ID và lỗi có thể được xử lý trong adapter/ACL mà không buộc domain phải học ngôn ngữ của nhà cung cấp mới không? Nếu có, ranh giới tích hợp đang bảo vệ đúng mô hình của ứng dụng.
