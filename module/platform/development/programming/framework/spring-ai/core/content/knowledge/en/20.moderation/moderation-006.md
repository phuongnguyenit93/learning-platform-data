# Xử lý nhận diện sai, dịch vụ không khả dụng và yêu cầu xem xét lại

Một hệ thống kiểm duyệt nội dung có thể đánh dấu nhầm nội dung hợp lệ, bỏ sót nội dung vi phạm hoặc tạm thời không gọi được dịch vụ moderation. Nếu ứng dụng chỉ dùng một cờ `flagged` để quyết định chặn hay cho phép, người dùng có thể bị từ chối oan và hệ thống cũng khó giải thích quyết định.

Trong Spring AI, `ModerationModel` cung cấp API chuẩn hóa để gửi `ModerationPrompt` và nhận `ModerationResponse`. Response có cờ đánh dấu, danh mục và điểm số theo danh mục. Những giá trị này là tín hiệu đầu vào cho chính sách của ứng dụng; quy trình xử lý false positive, outage, review và appeal vẫn cần được thiết kế ở tầng nghiệp vụ.

Bài học thuộc module SPRING_AI_CORE: tích hợp các API AI vào ứng dụng Spring Boot, quản lý provider, xử lý lỗi, bảo mật, kiểm thử và quan sát hành vi không tất định. Ví dụ API tham chiếu Spring AI 2.1.0.

## 1. Phân biệt ba tình huống

Ba tình huống trong bài có nguyên nhân và cách xử lý khác nhau:

| Tình huống | Ý nghĩa | Hướng xử lý chính |
|---|---|---|
| Nhận diện sai (false positive) | Nội dung hợp lệ bị đánh dấu là có vấn đề | Xem xét ngữ cảnh, đưa vào review, điều chỉnh chính sách sau đánh giá |
| Dịch vụ không khả dụng | Không nhận được kết quả moderation do timeout, mạng, quota hoặc lỗi provider | Áp dụng chính sách fail-open/fail-closed theo rủi ro, retry có giới hạn hoặc đưa vào hàng đợi |
| Yêu cầu xem xét lại (appeal) | Người dùng đề nghị xem lại quyết định moderation | Tạo case, giữ bằng chứng, chuyển người có thẩm quyền review và thông báo kết quả |

Không được coi lỗi kết nối là kết quả `not flagged`. Không được coi `flagged = true` là bằng chứng chắc chắn rằng người dùng cố ý vi phạm. Cũng không nên tự động bỏ chặn chỉ vì người dùng gửi appeal; appeal là yêu cầu xem xét lại theo quy trình đã định.

## 2. ModerationModel trong Spring AI

`ModerationModel` là abstraction chung có phương thức `call(ModerationPrompt)`, trả về `ModerationResponse`. Spring AI 2.1.0 có các implementation cho OpenAI Moderation và Mistral AI Moderation.

Cấu trúc phản hồi gồm:

- `ModerationResponse`: response ở cấp model, có thể lấy generation đầu tiên qua `getResult()`.
- `Generation`: chứa đối tượng `Moderation` qua `getOutput()`.
- `Moderation`: chứa ID, tên model và danh sách `ModerationResult`.
- `ModerationResult`: chứa `isFlagged()`, `getCategories()` và `getCategoryScores()`.
- `Categories`: các cờ theo danh mục, ví dụ harassment, hate, self-harm hoặc violence.
- `CategoryScores`: điểm số cho từng danh mục mà provider hỗ trợ.

```mermaid
flowchart TD
    A[Ứng dụng] --> B[ModerationPrompt]
    B --> C[ModerationModel]
    C --> D[Provider moderation API]
    D --> E[ModerationResponse]
    E --> F[Generation]
    F --> G[Moderation]
    G --> H[ModerationResult]
    H --> I[flagged]
    H --> J[Categories]
    H --> K[CategoryScores]
    I --> L[Policy của ứng dụng]
    J --> L
    K --> L
    L --> M[ALLOW / BLOCK / REVIEW]
```

Cờ và điểm số không phải quyết định cuối cùng. Ứng dụng phải áp dụng chính sách phù hợp với loại nội dung, người dùng, kênh phát hành và mức độ tác động.

## 3. Cấu hình moderation provider

### 3.1. OpenAI Moderation

Thêm starter OpenAI và quản lý phiên bản bằng Spring AI BOM:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Cấu hình moderation model:

```yaml
spring:
  ai:
    model:
      moderation: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      moderation:
        model: omni-moderation-latest
```

`spring.ai.model.moderation` chọn moderation auto-configuration. Các property riêng nằm dưới `spring.ai.openai.moderation`; giá trị riêng có thể ghi đè property OpenAI dùng chung. Không lưu API key trực tiếp trong file cấu hình được commit.

### 3.2. Mistral AI Moderation

Spring AI cũng có integration Mistral Moderation. Starter và property khác với OpenAI:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-mistral-ai</artifactId>
</dependency>
```

```yaml
spring:
  ai:
    model:
      moderation: mistral
    mistralai:
      api-key: ${MISTRAL_AI_API_KEY}
      moderation:
        model: mistral-moderation-latest
```

Chỉ chọn provider và model mà tài khoản, endpoint cùng phiên bản Spring AI đang dùng hỗ trợ. Không giả định danh mục của Mistral và OpenAI hoàn toàn giống nhau. Mistral có thêm một số danh mục như law, financial và PII; provider khác có thể không có các danh mục này.

`ModerationPrompt` trong abstraction Spring AI biểu diễn một message moderation. Dù API gốc của một provider có thể hỗ trợ nhiều modality, không được giả định integration Spring AI đang dùng đã phơi bày tất cả modality đó. Kiểm tra tài liệu đúng provider/version trước khi gửi ảnh, audio hoặc dữ liệu khác ngoài text.

### 3.3. Dùng API chung trong service

Sau khi auto-configuration tạo bean, ứng dụng có thể inject `ModerationModel`. Ví dụ sau lấy kết quả đầu tiên và kiểm tra response rỗng:

```java
import org.springframework.ai.moderation.Moderation;
import org.springframework.ai.moderation.ModerationModel;
import org.springframework.ai.moderation.ModerationPrompt;
import org.springframework.ai.moderation.ModerationResponse;
import org.springframework.stereotype.Service;

@Service
public class ModerationService {

    private final ModerationModel moderationModel;

    public ModerationService(ModerationModel moderationModel) {
        this.moderationModel = moderationModel;
    }

    public Moderation moderate(String content) {
        if (content == null || content.isBlank()) {
            throw new IllegalArgumentException("Nội dung cần kiểm duyệt không được để trống");
        }

        ModerationResponse response = moderationModel.call(
            new ModerationPrompt(content)
        );

        if (response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new ModerationServiceException(
                "Provider không trả về kết quả moderation");
        }

        Moderation moderation = response.getResult().getOutput();
        if (moderation.getResults().isEmpty()) {
            throw new ModerationServiceException(
                "Provider trả về moderation response không có result");
        }

        return moderation;
    }
}
```

`ModerationServiceException` là exception do ứng dụng định nghĩa. Trong code thực tế, nên phân biệt exception do provider, timeout, quota và response rỗng để tầng policy có thể xử lý đúng.

## 4. Đọc cờ, danh mục và điểm số

Ví dụ đọc kết quả OpenAI:

```java
import org.springframework.ai.moderation.Categories;
import org.springframework.ai.moderation.CategoryScores;
import org.springframework.ai.moderation.Moderation;
import org.springframework.ai.moderation.ModerationResult;

Moderation moderation = moderationService.moderate(content);

for (ModerationResult result : moderation.getResults()) {
    boolean flagged = result.isFlagged();
    Categories categories = result.getCategories();
    CategoryScores scores = result.getCategoryScores();

    Boolean violence = categories == null
        ? null : categories.isViolence();
    Double violenceScore = scores == null
        ? null : scores.getViolence();

    log.info(
        "Moderation id={}, model={}, flagged={}, violence={}, violenceScore={}",
        moderation.getId(),
        moderation.getModel(),
        flagged,
        violence,
        violenceScore
    );
}
```

Đoạn code giữ `null` khi categories hoặc scores không được cung cấp. Không tự đổi dữ liệu thiếu thành `false` hoặc `0`, vì provider có thể không hỗ trợ danh mục đó. Một giá trị không được trả về khác với kết luận rằng nội dung an toàn.

### 4.1. Cờ flagged và category score khác nhau

| Trường | Ý nghĩa | Cách dùng |
|---|---|---|
| `isFlagged()` | Provider cho biết nội dung có khả năng vi phạm một hoặc nhiều danh mục | Dùng làm tín hiệu sàng lọc ban đầu |
| `getCategories()` | Cờ đúng/sai theo từng danh mục | Xác định loại nội dung cần xem xét |
| `getCategoryScores()` | Điểm số theo danh mục, thường trong khoảng 0 đến 1 | Phân tích mức độ tín hiệu và định tuyến review theo chính sách đã hiệu chỉnh |

Điểm số là độ tin cậy của bộ phân loại đối với danh mục, không phải kết luận pháp lý hay đánh giá ý định của người dùng. Không có một ngưỡng số duy nhất phù hợp với mọi danh mục, ngôn ngữ, model hoặc sản phẩm.

### 4.2. Danh mục phụ thuộc provider

Spring AI chuẩn hóa một số tên danh mục, nhưng mỗi provider chỉ điền các danh mục mà nó hỗ trợ. Ví dụ, Mistral có thể trả thêm `law`, `financial` và `pii`; OpenAI có các danh mục như `sexual`, `hate`, `harassment`, `self-harm` và `violence` cùng các biến thể chi tiết.

Khi chuyển provider, hãy kiểm tra support matrix và cách ánh xạ category. Không coi `false` ở một category không được provider hỗ trợ là bằng chứng rằng category đó đã được kiểm tra và không có vấn đề.

## 5. Nhận diện false positive

False positive xảy ra khi nội dung được đánh dấu nhưng theo chính sách và ngữ cảnh của sản phẩm thì nội dung đó được phép. Ví dụ:

- Bài báo trích dẫn một lời đe dọa để đưa tin hoặc phản bác.
- Nội dung giáo dục mô tả bạo lực nhằm phân tích lịch sử hoặc phòng ngừa.
- Người dùng báo cáo một lời quấy rối và phải trích lại chính lời quấy rối đó.
- Một bài viết lên án ngôn từ thù ghét nhưng có nhắc lại cụm từ bị cấm.
- Từ lóng, tiếng địa phương, cách nói mỉa mai hoặc từ đa nghĩa bị hiểu sai.
- Nội dung hỗ trợ sức khỏe đề cập tới tự hại trong ngữ cảnh tìm kiếm trợ giúp.

Bộ phân loại có thể nhận diện từ khóa hoặc tín hiệu rủi ro trong nội dung mà chưa hiểu đầy đủ vai trò của người nói, mục đích trích dẫn, đối tượng được nhắc tới hoặc ngữ cảnh phản bác.

### 5.1. Không dùng flagged làm phán quyết tự động cho mọi trường hợp

Một quy trình thực tế có thể chia kết quả thành ba vùng:

| Vùng quyết định | Dấu hiệu | Hành động gợi ý |
|---|---|---|
| Rõ ràng được phép | Không có category liên quan và không có tín hiệu khác | Cho phép theo policy |
| Cần xem xét | Flag hoặc score nằm ở vùng chưa chắc chắn; ngữ cảnh có thể thay đổi ý nghĩa | Giữ ở trạng thái review, yêu cầu người kiểm duyệt đánh giá |
| Rủi ro cao, rõ ràng | Category và bằng chứng phù hợp với quy tắc chặn nghiêm ngặt | Chặn hoặc giới hạn theo policy, lưu audit |

Các vùng này là thiết kế chính sách của ứng dụng, không phải chế độ phân loại mặc định của Spring AI. Hãy thiết lập ngưỡng theo dữ liệu đánh giá thực tế, mức độ tác động của quyết định và loại nội dung.

### 5.2. Đưa đủ ngữ cảnh vào quy trình review

Khi điều tra một false positive, người review cần thấy phần nội dung liên quan và ngữ cảnh cần thiết:

- Nội dung gốc hoặc đoạn trích tối thiểu đủ để hiểu quyết định.
- Vị trí của nội dung trong cuộc hội thoại hoặc tài liệu.
- Vai trò của người nói và mục đích được khai báo nếu có.
- Category bị gắn cờ, score, tên model và thời điểm phân loại.
- Policy version đã được dùng để ra quyết định.

Không chỉnh sửa nội dung gốc để làm biến mất tín hiệu moderation. Nếu cần tóm tắt ngữ cảnh, lưu riêng bản tóm tắt và giữ tham chiếu tới dữ liệu gốc có kiểm soát.

### 5.3. Hiệu chỉnh score theo dữ liệu

Nếu sản phẩm dùng score để định tuyến, hãy xây dựng tập dữ liệu đánh giá gồm ví dụ được con người gán nhãn theo từng category. Đo các chỉ số:

- **False positive rate:** tỷ lệ nội dung hợp lệ bị đánh dấu.
- **False negative rate:** tỷ lệ nội dung vi phạm bị bỏ sót.
- **Precision:** trong các trường hợp bị đánh dấu, bao nhiêu trường hợp thực sự cần xử lý.
- **Recall:** trong các trường hợp cần xử lý, bao nhiêu trường hợp được phát hiện.

Chọn điểm cân bằng theo rủi ro. Với một danh mục có tác động nghiêm trọng, hệ thống có thể chấp nhận review nhiều hơn để giảm false negative. Với danh mục mà false positive gây tổn hại lớn tới quyền tham gia của người dùng, cần thiết kế review và appeal dễ tiếp cận.

Không sao chép một ngưỡng score giữa các category hoặc provider. Khi model moderation được cập nhật, hãy chạy lại tập đánh giá và hiệu chỉnh policy nếu phân phối score thay đổi.

Provider có thể cập nhật model nền mà không đổi tên alias như `omni-moderation-latest`. Vì vậy, policy tùy chỉnh dựa trên `category_scores` cần được đánh giá lại định kỳ; lưu model ID, thời điểm chạy và policy version để có thể so sánh các giai đoạn.

## 6. Quy trình yêu cầu xem xét lại (appeal)

Appeal là một luồng nghiệp vụ có trạng thái, bằng chứng, người xử lý và kết quả. Nó cần độc lập với lần phân loại tự động ban đầu.

```mermaid
flowchart TD
    A[Moderation đánh dấu nội dung] --> B[Thông báo quyết định và mã tham chiếu]
    B --> C{Người dùng gửi appeal?}
    C -- Không --> D[Giữ quyết định theo policy]
    C -- Có --> E[Tạo appeal case]
    E --> F[Thu thập ngữ cảnh và moderation evidence]
    F --> G[Hàng đợi người kiểm duyệt]
    G --> H{Kết quả review}
    H -->|Giữ quyết định| I[UPHELD]
    H -->|Đảo quyết định| J[OVERTURNED]
    H -->|Cần thêm dữ liệu| K[NEEDS_INFORMATION]
    I --> L[Thông báo và lưu audit]
    J --> M[Khôi phục nội dung/quyền phù hợp]
    K --> N[Yêu cầu bổ sung theo phạm vi cần thiết]
    M --> L
    N --> G
```

### 6.1. Trạng thái appeal

Một enum trạng thái đơn giản:

```java
public enum AppealStatus {
    SUBMITTED,
    IN_REVIEW,
    NEEDS_INFORMATION,
    UPHELD,
    OVERTURNED,
    CLOSED
}
```

Ý nghĩa:

- `SUBMITTED`: đã nhận yêu cầu và tạo mã tham chiếu.
- `IN_REVIEW`: đang được người có thẩm quyền xem xét.
- `NEEDS_INFORMATION`: cần thêm thông tin liên quan trước khi quyết định.
- `UPHELD`: giữ nguyên quyết định moderation ban đầu.
- `OVERTURNED`: quyết định ban đầu bị đảo ngược do nhận diện sai hoặc áp dụng policy sai.
- `CLOSED`: appeal đã hoàn tất và đã thông báo cho người dùng.

Trạng thái `OVERTURNED` cần kích hoạt hành động khắc phục tương ứng, ví dụ khôi phục bài đăng, gỡ hạn chế tài khoản hoặc cập nhật hồ sơ vi phạm. Chỉ đảo quyết định trong phạm vi reviewer được quyền xử lý.

### 6.2. Lưu hồ sơ appeal

Một case nên giữ các trường cần thiết để tái dựng quyết định:

| Trường | Mục đích |
|---|---|
| `appealId` | Mã duy nhất của yêu cầu |
| `contentId` hoặc reference | Liên kết tới nội dung bị moderation |
| `moderationId` | ID từ response moderation nếu provider cung cấp |
| `model` và `provider` | Xác định bộ phân loại đã chạy |
| `category` và score | Lý do nội dung bị gắn cờ |
| `policyVersion` | Phiên bản quy tắc được áp dụng |
| `submittedAt`, `reviewedAt` | Theo dõi thời gian xử lý |
| `reviewerId` và `reviewReason` | Trách nhiệm và lý do quyết định |
| `status` và `resolution` | Kết quả cuối cùng và hành động tiếp theo |

Chỉ lưu nội dung gốc khi cần thiết cho việc review và có căn cứ lưu trữ. Có thể dùng content ID, hash hoặc đoạn trích đã che dữ liệu để giảm lượng dữ liệu nhạy cảm được sao chép. Phân quyền truy cập case và ghi lại mọi lần đọc/sửa.

### 6.3. Quy tắc review công bằng

Người review cần có hướng dẫn nhất quán:

1. Đọc ngữ cảnh, không chỉ nhìn từ khóa bị đánh dấu.
2. Đối chiếu category với policy version được áp dụng.
3. Phân biệt nội dung trích dẫn, báo cáo, phản bác và nội dung cổ súy.
4. Không suy đoán ý định của người dùng nếu bằng chứng không hỗ trợ.
5. Ghi lý do cụ thể khi giữ hoặc đảo quyết định.
6. Chuyển cấp nếu nội dung thuộc nhóm rủi ro cao hoặc vượt thẩm quyền.

Không để cùng một reviewer tự động phê duyệt hàng loạt appeal của chính quyết định họ vừa tạo nếu sản phẩm yêu cầu tách biệt nhiệm vụ. Với quyết định có tác động lớn, có thể cần review thứ hai hoặc quy trình khiếu nại cấp cao hơn.

### 6.4. Thông báo cho người dùng

Thông báo nên cho biết:

- Nội dung hoặc hành động nào đang bị hạn chế.
- Nhóm lý do ở mức đủ hiểu, không tiết lộ rule nội bộ có thể bị lạm dụng.
- Cách gửi appeal và thông tin cần cung cấp.
- Mã tham chiếu để theo dõi.
- Trạng thái và thời hạn xử lý dự kiến theo cam kết sản phẩm.
- Kết quả cuối cùng và cách yêu cầu bước tiếp theo nếu có.

Tránh dùng câu chữ kết luận người dùng có ác ý khi hệ thống chỉ có tín hiệu từ classifier. Cũng không yêu cầu người dùng gửi thêm dữ liệu nhạy cảm không liên quan tới việc xem xét.

## 7. Khi dịch vụ moderation không khả dụng

Moderation service có thể không trả kết quả vì timeout, lỗi DNS/TLS, HTTP 429, HTTP 5xx, API key sai, quota cạn hoặc provider đang bảo trì. Đây là trạng thái vận hành, không phải kết quả phân loại.

Ứng dụng cần phân biệt:

| Lỗi | Cách hiểu | Hướng xử lý |
|---|---|---|
| Timeout / mất kết nối | Không biết provider đã xử lý request tới đâu | Retry giới hạn với backoff; dùng idempotency hoặc request ID nếu hỗ trợ |
| HTTP 429 | Bị giới hạn tốc độ | Tôn trọng `Retry-After`, giảm concurrency và đưa job vào hàng đợi |
| HTTP 5xx | Provider gặp sự cố tạm thời | Circuit breaker và retry có giới hạn |
| HTTP 401/403 | API key hoặc quyền không hợp lệ | Báo lỗi cấu hình và cảnh báo vận hành; không retry vô hạn |
| Quota cạn | Không thể tiếp tục gọi theo hạn mức hiện tại | Chờ chu kỳ hoặc xử lý theo chính sách quota |
| Response rỗng/không hợp lệ | Có phản hồi nhưng không có kết quả moderation dùng được | Đánh dấu lỗi tích hợp, lưu trace và chuyển trạng thái pending |

### 7.1. Fail-open và fail-closed

Khi moderation service không hoạt động, hệ thống phải quyết định có cho nội dung đi tiếp hay không.

- **Fail-closed:** không phát hành nội dung cho tới khi moderation thành công hoặc có người review. Phù hợp với hành động rủi ro cao hoặc nội dung công khai có tác động lớn.
- **Fail-open:** tiếp tục xử lý dù chưa có kết quả moderation. Chỉ cân nhắc cho tác vụ ít rủi ro, có giới hạn phạm vi và có lớp kiểm soát khác.
- **Pending/quarantine:** nhận nội dung nhưng giữ ở trạng thái riêng, chưa hiển thị công khai hoặc chưa cho thực hiện hành động nhạy cảm. Đây thường là phương án trung gian hữu ích.

Không có một lựa chọn đúng cho mọi sản phẩm. Hãy xác định policy theo loại nội dung và hậu quả nếu nội dung vi phạm lọt qua. Ví dụ, một bản nháp riêng tư có thể được lưu ở trạng thái chờ; một bài đăng công khai hoặc hành động gây ảnh hưởng tới người khác nên chờ kiểm duyệt thành công.

Không được chuyển lỗi moderation thành `flagged = false`. Nếu không có kết quả, hãy biểu diễn rõ `UNAVAILABLE` hoặc `PENDING` để các tầng sau không hiểu nhầm là đã được duyệt.

### 7.2. Trạng thái domain khi chưa có kết quả

Có thể định nghĩa trạng thái riêng:

```java
public enum ModerationStatus {
    APPROVED,
    REJECTED,
    REVIEW_REQUIRED,
    PENDING,
    UNAVAILABLE
}
```

`UNAVAILABLE` biểu diễn lỗi dịch vụ; `PENDING` biểu diễn nội dung đang chờ xử lý; `REVIEW_REQUIRED` biểu diễn kết quả cần con người đánh giá. Ba trạng thái này có ý nghĩa khác nhau và không nên gộp thành một cờ boolean.

## 8. Retry, circuit breaker và hàng đợi

Một chính sách chịu lỗi nên có:

- Timeout phù hợp với latency của moderation provider.
- Retry có giới hạn cho lỗi tạm thời, có exponential backoff và jitter.
- Tôn trọng `Retry-After` khi provider gửi header.
- Không retry lỗi xác thực, lỗi tham số hoặc policy refusal như thể đó là sự cố mạng.
- Circuit breaker để ngừng gọi provider đang lỗi liên tục và tránh làm tăng tải.
- Bulkhead hoặc giới hạn concurrency để moderation không chiếm hết thread/connection của ứng dụng.
- Hàng đợi cho job pending và cơ chế xử lý lại có giới hạn.
- Idempotency hoặc khóa theo content/version để retry không tạo nhiều case hoặc quyết định trùng.

Ví dụ quy trình xử lý nền:

1. API nhận nội dung và tạo `contentId`/`moderationJobId`.
2. Lưu nội dung ở trạng thái `PENDING`.
3. Worker gọi `ModerationModel`.
4. Nếu có kết quả, áp dụng policy và cập nhật `APPROVED`, `REJECTED` hoặc `REVIEW_REQUIRED`.
5. Nếu provider không khả dụng, giữ `PENDING`/`UNAVAILABLE` và lên lịch retry.
6. Nếu quá retry budget, chuyển hàng đợi review vận hành hoặc phát cảnh báo.

Không giữ request HTTP của người dùng mở trong thời gian retry dài. Với tác vụ nền, trả mã job và cung cấp endpoint kiểm tra trạng thái.

## 9. Fallback provider không phải cách né refusal

Có thể cân nhắc provider dự phòng khi provider chính gặp outage, nhưng cần tách hai trường hợp:

- **Provider chính không khả dụng:** có thể gọi provider dự phòng đã được đánh giá và phê duyệt trước, nếu dữ liệu được phép chuyển sang provider đó.
- **Provider chính đã từ chối nội dung:** không tự động gửi lại cùng nội dung sang provider khác chỉ để tìm một model ít nghiêm ngặt hơn.

Fallback cần giữ cùng mục tiêu policy, kiểm tra category coverage, chất lượng trên ngôn ngữ/dữ liệu của sản phẩm, quyền xử lý dữ liệu và thời hạn lưu. Ghi lại provider nào đã ra quyết định để phục vụ audit.

Nếu hai provider cho kết quả khác nhau, không nên chọn kết quả thuận lợi nhất cho việc phát hành. Có thể đưa trường hợp bất đồng vào `REVIEW_REQUIRED`, nhất là với quyết định có tác động lớn.

## 10. SafeGuardAdvisor không thay thế ModerationModel

Spring AI có `SafeGuardAdvisor`, một advisor đơn giản chặn lời gọi model nếu prompt chứa một trong các từ nhạy cảm đã cấu hình. Nó hữu ích như lớp chặn nhanh theo danh sách từ, nhưng không phải classifier theo ngữ nghĩa và không thay thế quy trình moderation đầy đủ.

Ví dụ cấu hình advisor:

```java
import java.util.List;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.SafeGuardAdvisor;

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(SafeGuardAdvisor.builder()
        .sensitiveWords(List.of("example-blocked-term"))
        .failureResponse("Yêu cầu cần được xem xét theo chính sách nội dung.")
        .build())
    .build();
```

Cơ chế kiểm tra từ đơn giản có thể chặn nhầm khi từ đó xuất hiện trong trích dẫn, nội dung giáo dục hoặc báo cáo. Bộ kiểm tra này so khớp từ theo cách đơn giản, không xử lý đầy đủ homoglyph, ký tự fullwidth hoặc zero-width; nó cũng có thể bỏ sót cách viết lách và nội dung diễn đạt lại. Dùng `SafeGuardAdvisor` như lớp bổ sung có phạm vi rõ ràng; không xem nó là thay thế cho moderation model, review thủ công hoặc policy nghiệp vụ.

## 11. Bảo vệ dữ liệu và audit

Nội dung gửi tới moderation có thể chứa thông tin cá nhân, dữ liệu sức khỏe, tài chính hoặc nội dung riêng tư. Trước khi gọi provider:

- Xác định dữ liệu nào được phép gửi ra ngoài và provider nào được phép xử lý.
- Giảm thiểu dữ liệu; chỉ gửi phần cần phân loại.
- Không gửi secret, token, thông tin xác thực hoặc dữ liệu không liên quan.
- Dùng TLS và quản lý API key qua secret manager/environment.
- Giới hạn quyền xem nội dung bị gắn cờ và hồ sơ appeal.
- Thiết lập thời hạn lưu cho nội dung, score, log và bằng chứng.
- Che hoặc băm thông tin nhận dạng trong log khi có thể.

Một bản ghi audit nên cho biết ai hoặc hệ thống nào đã tạo quyết định, model/provider nào được dùng, policy version nào áp dụng, kết quả phân loại, hành động tiếp theo và ai đã review. Không cần lưu toàn bộ nội dung trong mọi log; dùng ID tham chiếu tới kho dữ liệu có phân quyền.

## 12. Kiểm thử false positive và outage

Kiểm thử moderation cần đánh giá cả chất lượng phân loại lẫn độ đúng của quy trình ứng dụng.

### 12.1. Bộ dữ liệu đánh giá

Tạo tập ví dụ đã được người có chuyên môn gán nhãn, gồm:

- Nội dung vi phạm rõ ràng.
- Nội dung hợp lệ có trích dẫn từ ngữ nhạy cảm.
- Nội dung giáo dục, báo chí, phản bác và hỗ trợ người gặp khủng hoảng.
- Ngôn ngữ địa phương, slang, lỗi chính tả và nhiều ngôn ngữ.
- Nội dung ngắn thiếu ngữ cảnh và nội dung dài có nhiều đoạn.
- Các category khác nhau và ví dụ không thuộc category nào.

Đo false positive/false negative theo từng category và nhóm ngôn ngữ. Không chỉ nhìn accuracy tổng thể vì số lượng mẫu an toàn thường lớn hơn nhiều so với mẫu vi phạm.

### 12.2. Unit test cho policy

Mock `ModerationModel` để kiểm tra:

- `flagged = false` dẫn tới quyết định theo policy cho phép.
- Flag ở vùng không chắc chắn tạo `REVIEW_REQUIRED`.
- Category rủi ro cao áp dụng đúng rule đã cấu hình.
- Category hoặc score thiếu không bị coi là an toàn.
- Provider lỗi tạo `UNAVAILABLE`/`PENDING`, không tạo `APPROVED`.
- Appeal `OVERTURNED` kích hoạt hành động khôi phục phù hợp.
- Appeal `UPHELD` giữ nguyên hạn chế và gửi thông báo.

### 12.3. Integration và resilience test

Trong môi trường kiểm thử riêng, mô phỏng:

- Timeout và connection reset.
- HTTP 429 cùng `Retry-After`.
- HTTP 5xx kéo dài để kiểm tra circuit breaker.
- API key sai và quota cạn.
- Response thiếu generation hoặc thiếu category scores.
- Provider chính outage và provider dự phòng hoạt động.
- Hai provider bất đồng về cùng nội dung.
- Nhiều retry cùng `moderationJobId` không tạo quyết định/case trùng.

Không dùng một bộ câu trả lời cố định của model làm chuẩn duy nhất. Model moderation có thể được cập nhật; hãy lưu version/model ID, policy version và tập đánh giá để so sánh theo thời gian.

## 13. Quan sát vận hành

Theo dõi các chỉ số sau theo provider, model, category, ngôn ngữ và phiên bản policy:

| Chỉ số | Mục đích |
|---|---|
| Tỷ lệ flagged | Phát hiện thay đổi phân phối nội dung hoặc classifier |
| Tỷ lệ appeal | Theo dõi mức độ người dùng phản đối quyết định |
| Tỷ lệ appeal overturned | Ước lượng mức false positive trong các case được review |
| Thời gian xử lý appeal | Đánh giá chất lượng hàng đợi review |
| Timeout/429/5xx | Theo dõi độ sẵn sàng của provider |
| Retry và circuit breaker opens | Phát hiện sự cố hoặc cấu hình tải không phù hợp |
| Phân bố category scores | Phát hiện drift và nhu cầu hiệu chỉnh policy |
| Bất đồng giữa provider | Phát hiện category/model có kết quả thiếu nhất quán |

Tỷ lệ appeal bị đảo ngược không đại diện đầy đủ cho false positive của toàn bộ hệ thống, vì không phải người dùng nào cũng appeal và các case được chọn có thể không đại diện. Hãy kết hợp audit mẫu ngẫu nhiên với review appeal.

Không dùng nội dung người dùng, email hoặc ID có cardinality cao làm nhãn metric. Ghi log theo ID tham chiếu đã kiểm soát và tránh đưa dữ liệu nhạy cảm vào trace.

## 14. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Nội dung trích dẫn bị chặn | Classifier thiếu ngữ cảnh người nói và mục đích | Đưa case vào review, cung cấp ngữ cảnh cho reviewer và đánh giá lại policy |
| Mọi nội dung bị flagged đều bị chặn | Dùng `isFlagged()` như phán quyết cuối cùng | Tạo decision layer với ALLOW/BLOCK/REVIEW theo category và mức rủi ro |
| Score bằng 0 bị coi là an toàn | Provider không hỗ trợ category đó hoặc không trả score | Phân biệt giá trị thiếu với kết quả đã kiểm tra |
| Moderation timeout nhưng nội dung vẫn được publish | Lỗi dịch vụ bị ánh xạ thành `flagged = false` | Dùng `UNAVAILABLE`/`PENDING` và policy fail-open/fail-closed rõ ràng |
| Retry tạo nhiều appeal/job | Không có idempotency hoặc khóa theo content version | Dùng job ID ổn định và cập nhật trạng thái có điều kiện |
| Provider dự phòng cho phép nội dung đã bị từ chối | Fallback được dùng để né policy | Chỉ fallback khi outage, cùng policy đã phê duyệt; không fallback sau refusal |
| Ngưỡng score cũ tạo nhiều false positive | Model/category distribution đã thay đổi | Chạy lại evaluation set và hiệu chỉnh theo từng category |
| Appeal bị xử lý thiếu nhất quán | Không có rubric, audit hoặc phân quyền rõ | Chuẩn hóa lý do review, quyền reviewer và quy trình escalation |

## 15. Tự kiểm tra kiến thức

1. Phân biệt false positive, moderation service outage và appeal.
2. `ModerationModel`, `ModerationPrompt` và `ModerationResponse` đảm nhiệm vai trò gì?
3. Vì sao `isFlagged()` không nên luôn là quyết định chặn cuối cùng?
4. `Categories` và `CategoryScores` giúp gì cho việc review?
5. Vì sao score không có một ngưỡng chung cho mọi provider và category?
6. Khi moderation service timeout, vì sao không được coi request là an toàn?
7. Khi nào chọn fail-closed, fail-open hoặc pending/quarantine?
8. Appeal cần lưu những trường nào để có thể audit quyết định?
9. Vì sao không nên gửi lại nội dung bị từ chối sang provider khác chỉ để tìm kết quả được phép?
10. `SafeGuardAdvisor` khác gì với `ModerationModel`?
11. Tỷ lệ appeal overturned có giới hạn gì khi dùng làm chỉ số false positive?

## Kết luận

Một hệ thống moderation đáng tin cậy phải tách kết quả phân loại khỏi quyết định nghiệp vụ. `ModerationModel` của Spring AI cung cấp cờ, category và score; ứng dụng dùng các tín hiệu đó để áp dụng policy, chuyển case chưa chắc chắn cho người review và tạo quy trình appeal có audit. Khi provider không khả dụng, hãy giữ trạng thái `UNAVAILABLE` hoặc `PENDING`, áp dụng fail-open/fail-closed theo mức rủi ro và retry có giới hạn. Không dùng outage như kết quả an toàn, không coi flagged là phán quyết về ý định và không dùng fallback để né quyết định từ chối. Đánh giá false positive bằng dữ liệu có nhãn, theo dõi kết quả appeal và hiệu chỉnh policy khi model thay đổi.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Moderation Models](https://docs.spring.io/spring-ai/reference/api/moderation.html)
- [Spring AI 2.1.0 – OpenAI Moderation](https://docs.spring.io/spring-ai/reference/api/moderation/openai-moderation.html)
- [Spring AI – Mistral AI Moderation](https://docs.spring.io/spring-ai/reference/api/moderation/mistral-ai-moderation.html)
- [Spring AI 2.1.0 – ModerationModel API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/moderation/ModerationModel.html)
- [Spring AI 2.1.0 – ModerationResponse API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/moderation/ModerationResponse.html)
- [Spring AI 2.1.0 – ModerationResult API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/moderation/ModerationResult.html)
- [Spring AI 2.1.0 – Advisors API / SafeGuardAdvisor](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [OpenAI – Moderation Guide](https://developers.openai.com/api/docs/guides/moderation)
