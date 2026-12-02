# Gửi nội dung kiểm tra qua tích hợp Moderation

Trong ứng dụng Spring AI, model chat có thể tạo văn bản hữu ích nhưng cũng có thể nhận hoặc sinh nội dung vi phạm chính sách sản phẩm. Một lớp kiểm duyệt giúp ứng dụng đánh giá nội dung trước khi đưa vào model hoặc trước khi hiển thị kết quả cho người dùng. Spring AI cung cấp abstraction `ModerationModel` để gửi nội dung tới dịch vụ moderation của provider và nhận kết quả qua `ModerationResponse`.

Moderation là một tín hiệu hỗ trợ quyết định của ứng dụng. Kết quả flagged, category hoặc score không tự thay thế quy tắc nghiệp vụ, kiểm tra quyền, kiểm duyệt thủ công hay cơ chế an toàn khác. Ứng dụng cần định nghĩa rõ nội dung nào được phép, nội dung nào cần xem xét và nội dung nào phải từ chối; đồng thời xử lý trường hợp provider lỗi hoặc không trả kết quả.

Bài học này tập trung vào cách gửi nội dung qua tích hợp Moderation trong Spring AI, đọc response, đưa kết quả vào luồng xử lý nội dung và vận hành việc kiểm duyệt an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của `ModerationModel` trong Spring AI.
- Tạo `ModerationPrompt` và gửi nội dung cần kiểm tra tới model.
- Đọc `ModerationResponse`, `ModerationResult` và trạng thái flagged.
- Hiểu ý nghĩa và giới hạn của category, score do provider trả về.
- Đặt moderation ở đầu vào, đầu ra và các điểm tích hợp phù hợp.
- Ánh xạ kết quả moderation sang quyết định nghiệp vụ có kiểm soát.
- Xử lý lỗi, timeout, rate limit và trường hợp không có moderation result.
- Bảo vệ dữ liệu gửi tới provider và kiểm thử luồng moderation.

## 1. Moderation trong kiến trúc Spring AI

`ModerationModel` là abstraction dành cho tác vụ đánh giá nội dung theo các nhóm chính sách được provider hỗ trợ. Ứng dụng gửi `ModerationPrompt`, nhận `ModerationResponse` rồi đọc kết quả moderation. Provider adapter chịu trách nhiệm chuyển đổi request/response theo API của dịch vụ moderation cụ thể.

Luồng cơ bản:

```mermaid
flowchart TD
    A[Nội dung cần kiểm tra] --> B[ModerationPrompt]
    B --> C[ModerationModel]
    C --> D[Provider adapter]
    D --> E[Moderation API]
    E --> F[ModerationResponse]
    F --> G[ModerationResult]
    G --> H[Đọc flagged / category / score]
    H --> I[Policy của ứng dụng]
    I --> J[Cho phép / Từ chối / Chuyển xem xét]
```

Các thành phần thường gặp:

- **`ModerationModel`**: giao diện gọi dịch vụ moderation.
- **`ModerationPrompt`**: request chứa nội dung cần đánh giá và options nếu được hỗ trợ.
- **`ModerationResponse`**: response tổng thể từ moderation model.
- **`ModerationResult`**: kết quả của lần đánh giá.
- **Moderation output**: dữ liệu như trạng thái flagged và thông tin category/score mà adapter/provider cung cấp.

API chi tiết và số liệu được trả về phụ thuộc phiên bản Spring AI, provider starter và endpoint moderation. Không phải mọi provider có cùng danh mục category hoặc cùng cách tính score.

### Moderation khác gì với ChatModel?

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| `ChatModel` | Sinh phản hồi hoặc nội dung hội thoại | Trả lời câu hỏi của người dùng |
| `ModerationModel` | Đánh giá nội dung theo chính sách moderation | Kiểm tra văn bản có thuộc nhóm nội dung bị gắn cờ không |
| Logic policy của ứng dụng | Chuyển kết quả model thành hành động nghiệp vụ | Cho phép, từ chối hoặc chuyển nhân viên xem xét |

Không dùng một prompt chat thông thường để thay thế moderation endpoint nếu ứng dụng cần một tín hiệu kiểm duyệt chuyên biệt. Cũng không coi moderation model là bộ xác thực quyền truy cập hoặc bộ phát hiện mọi loại nội dung độc hại.

## 2. Cấu hình và inject `ModerationModel`

Nếu provider starter đang dùng có hỗ trợ moderation và cấu hình hợp lệ, Spring AI có thể cung cấp bean `ModerationModel`. Ứng dụng inject bean qua constructor:

```java
@Service
public class ContentModerationService {
    private final ModerationModel moderationModel;

    public ContentModerationService(ModerationModel moderationModel) {
        this.moderationModel = moderationModel;
    }
}
```

Đây là ví dụ cấu trúc service. Dependency và cấu hình cụ thể phụ thuộc provider. API key, endpoint, project/organization và model moderation cần được cấu hình theo hướng dẫn của starter, thường thông qua application properties, biến môi trường hoặc secret manager.

Không ghi API key trong source code, prompt hoặc log. Nếu ứng dụng có nhiều moderation provider/model, dùng `@Qualifier` hoặc cấu hình bean rõ ràng để chọn đúng adapter. Không dựa vào thứ tự khởi tạo bean.

### Kiểm tra khả năng hỗ trợ của provider

Trước khi chọn provider, xác minh:

- Có endpoint moderation riêng hay không.
- Loại input được hỗ trợ: văn bản, ảnh hoặc nội dung đa phương thức.
- Danh mục category và ý nghĩa từng category.
- Có trả trạng thái tổng flagged hay chỉ trả category/score.
- Có trả score chi tiết và score được định nghĩa theo thang nào.
- Giới hạn kích thước input, batch, rate limit và timeout.
- Khu vực xử lý dữ liệu, retention và chính sách sử dụng dữ liệu.

Không giả định `ModerationModel` của mọi provider hỗ trợ cùng loại nội dung. Ví dụ, moderation text không đồng nghĩa endpoint có thể nhận ảnh hoặc video. Nếu provider không hỗ trợ media qua abstraction đang dùng, cần chọn adapter/API phù hợp hoặc một dịch vụ kiểm duyệt chuyên biệt khác.

## 3. Tạo `ModerationPrompt` và gửi nội dung

Với trường hợp văn bản, có thể tạo `ModerationPrompt` từ nội dung cần kiểm tra rồi gọi `ModerationModel`:

```java
ModerationPrompt prompt = new ModerationPrompt(
    "Nội dung cần kiểm tra theo chính sách của ứng dụng."
);

ModerationResponse response = moderationModel.call(prompt);
```

Đây là luồng API moderation cơ bản của Spring AI. Constructor, options và kiểu content có thể khác theo phiên bản; hãy đối chiếu dependency và adapter đang cài đặt. Nội dung gửi đi cần được giới hạn kích thước và loại bỏ thông tin không cần thiết trước khi gọi.

### Đóng gói lời gọi trong một service

Một service có thể cung cấp hợp đồng ứng dụng đơn giản:

```java
public enum ModerationDecision {
    ALLOW,
    BLOCK,
    REVIEW
}

public record ModerationCheckResult(
    ModerationDecision decision,
    boolean flagged
) {}
```

Sau đó gọi model và chuyển kết quả:

```java
@Service
public class ContentModerationService {
    private final ModerationModel moderationModel;

    public ContentModerationService(ModerationModel moderationModel) {
        this.moderationModel = moderationModel;
    }

    public ModerationCheckResult checkText(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("text must not be blank");
        }

        ModerationPrompt prompt = new ModerationPrompt(text);
        ModerationResponse response = moderationModel.call(prompt);

        if (response == null || response.getResult() == null
                || response.getResult().getOutput() == null) {
            throw new ModerationUnavailableException(
                "Moderation provider returned no result");
        }

        boolean flagged = response.getResult().getOutput().isFlagged();
        return new ModerationCheckResult(
            flagged ? ModerationDecision.REVIEW : ModerationDecision.ALLOW,
            flagged
        );
    }
}
```

Ví dụ minh họa API phổ biến `ModerationModel.call(ModerationPrompt)` và trạng thái `isFlagged()` trên moderation output. Tên exception và kiểu dữ liệu `ModerationCheckResult` do ứng dụng định nghĩa. Hãy kiểm tra null theo cấu trúc response của phiên bản đang dùng; không giả định mọi adapter luôn trả đủ mọi trường.

Trong ví dụ, flagged được chuyển thành `REVIEW` để minh họa một policy thận trọng. Sản phẩm thực tế có thể dùng `BLOCK` cho một số category hoặc ngưỡng đã được xác định, và có thể cho phép một số nội dung không bị gắn cờ. Quyết định phải đến từ policy đã review, không chỉ từ một câu lệnh trong prompt.

## 4. Đọc kết quả moderation

### Trạng thái flagged

Một kết quả moderation có thể cho biết nội dung có bị gắn cờ hay không. `isFlagged()` là tín hiệu tổng quát hữu ích để bắt đầu xử lý:

- `false`: provider không gắn cờ nội dung theo tiêu chí và model đang dùng.
- `true`: ít nhất một nhóm nội dung đã bị gắn cờ theo tiêu chí của provider.

`false` không chứng minh nội dung an toàn trong mọi ngữ cảnh. Nội dung có thể vi phạm quy tắc sản phẩm riêng, chứa dữ liệu cá nhân, lừa đảo hoặc prompt injection mà moderation endpoint không đánh giá. `true` cũng không tự xác định hành động cuối cùng; ứng dụng có thể cần xem category, score, ngữ cảnh và policy.

### Category và category score

Provider có thể trả danh sách category hoặc điểm số cho từng category. Tên category thường liên quan tới các nhóm như quấy rối, thù ghét, bạo lực, nội dung tình dục hoặc tự gây hại, nhưng danh sách thực tế phụ thuộc provider và phiên bản.

Category cho biết loại nội dung mà provider nhận diện. Category score là tín hiệu định lượng do provider định nghĩa; không nên mặc định score là xác suất đã được hiệu chuẩn hoặc so sánh trực tiếp giữa các provider/model.

Khi đọc category/score:

- Kiểm tra schema và tên category được adapter trả về.
- Giữ nguyên ý nghĩa score theo tài liệu provider.
- Không dùng cùng threshold cho mọi category nếu provider/policy không quy định như vậy.
- Không cộng hoặc trung bình score khác category để tạo một điểm tổng không có ý nghĩa.
- Ghi nhận phiên bản model/policy khi cần phân tích thay đổi.

### Dùng category để quyết định

Ứng dụng có thể ánh xạ kết quả thành các mức:

| Kết quả đã đánh giá | Hành động có thể áp dụng |
|---|---|
| Không flagged và không vi phạm policy riêng | Cho phép tiếp tục |
| Flagged ở category bị cấm rõ ràng | Từ chối hoặc chặn hiển thị |
| Flagged nhưng ngữ cảnh cần đánh giá thêm | Chuyển kiểm duyệt thủ công |
| Thiếu category/score hoặc response không đầy đủ | Xử lý theo chính sách lỗi và mức rủi ro |

Không nên biến một score thành quyết định pháp lý hoặc kết luận về một cá nhân. Moderation chỉ đánh giá nội dung được gửi, trong phạm vi khả năng của dịch vụ.

## 5. Đặt moderation ở đầu vào và đầu ra

Moderation có thể được gọi tại nhiều điểm trong vòng đời nội dung.

### Kiểm tra nội dung đầu vào

Trước khi gửi nội dung người dùng tới `ChatModel`, ứng dụng có thể kiểm tra nội dung đó:

```mermaid
flowchart TD
    A[User request] --> B[Xác thực người dùng và quyền]
    B --> C[Kiểm tra kích thước và định dạng]
    C --> D[ModerationModel]
    D --> E{Policy decision}
    E -->|ALLOW| F[ChatModel / RAG / Tool flow]
    E -->|BLOCK| G[Từ chối request]
    E -->|REVIEW| H[Hàng đợi kiểm duyệt]
```

Luồng này giúp hạn chế nội dung không phù hợp đi sâu vào các bước tốn chi phí như RAG hoặc generation. Tuy nhiên, xác thực và phân quyền phải diễn ra độc lập. Moderation không thay thế việc kiểm tra người dùng có quyền truy cập dữ liệu hay không.

### Kiểm tra nội dung đầu ra

Sau khi `ChatModel` tạo phản hồi, ứng dụng có thể gửi nội dung đó qua moderation trước khi hiển thị hoặc lưu:

```mermaid
flowchart TD
    A[Prompt đã được chấp nhận] --> B[ChatModel]
    B --> C[Assistant response]
    C --> D[ModerationModel]
    D --> E{Policy decision}
    E -->|ALLOW| F[Hiển thị / lưu kết quả]
    E -->|BLOCK| G[Không phân phối nội dung]
    E -->|REVIEW| H[Chuyển xem xét]
```

Kiểm tra đầu ra hữu ích khi sản phẩm cần một lớp đánh giá trước khi phân phối. Nó làm tăng latency và chi phí, nên cần cân nhắc theo mức rủi ro và yêu cầu sản phẩm. Với streaming, cần xác định rõ có buffer toàn bộ nội dung để moderation trước khi phát hay kiểm tra theo chunk; kiểm tra từng chunk riêng lẻ có thể bỏ sót ngữ cảnh giữa các chunk.

### Kiểm tra nội dung từ RAG và tool

Kết quả truy xuất hoặc tool có thể chứa văn bản do bên ngoài cung cấp. Moderation có thể là một lớp đánh giá bổ sung trước khi đưa nội dung đó vào model hoặc hiển thị. Nhưng moderation không thay thế:

- Kiểm tra quyền truy cập tài liệu.
- Kiểm tra nguồn dữ liệu và độ tin cậy.
- Phòng chống prompt injection.
- Xác thực tool arguments và kết quả tool.
- Kiểm tra tính đúng đắn của dữ liệu nghiệp vụ.

## 6. Thiết kế policy quyết định

Moderation provider trả tín hiệu; ứng dụng quyết định cách sử dụng. Không nên để controller tự diễn giải các category rải rác hoặc mỗi endpoint áp một ngưỡng khác nhau.

Có thể tạo một policy service riêng:

```java
public interface ModerationPolicy {
    ModerationDecision decide(ModerationCheckResult result);
}
```

Policy nên xác định:

- Category nào bị cấm trong sản phẩm.
- Category nào cần review thủ công.
- Có sử dụng score threshold không và threshold được hiệu chuẩn ra sao.
- Hành vi khi thiếu score hoặc provider không hỗ trợ category.
- Khác biệt giữa nội dung do người dùng gửi và nội dung model sinh.
- Cách phản hồi cho người dùng mà không tiết lộ chi tiết nội bộ nhạy cảm.
- Cách lưu audit record và thời hạn giữ dữ liệu.

### Tránh policy chỉ dựa trên `flagged`

`flagged` phù hợp cho một quyết định tổng quát nhưng có thể quá thô cho sản phẩm. Một ứng dụng có thể cần chặn một nhóm category, review nhóm khác và cho phép nội dung trong bối cảnh giáo dục hoặc hỗ trợ phù hợp theo policy. Không tự suy ra ngoại lệ từ model; ngoại lệ cần được quy định rõ và kiểm thử.

### Không tự đặt ngưỡng score tùy tiện

Score threshold cần dựa trên định nghĩa của provider, tập dữ liệu đánh giá và mức rủi ro. Threshold quá thấp có thể chặn nhiều nội dung hợp lệ; quá cao có thể bỏ sót nội dung cần review. Nếu thay model hoặc provider, cần đánh giá lại threshold vì score có thể không tương đương.

## 7. Xử lý lỗi moderation

Lời gọi moderation có thể thất bại vì:

- API key thiếu hoặc không hợp lệ.
- Model/endpoint không được cấp quyền.
- Rate limit hoặc quota.
- Timeout hoặc lỗi mạng.
- Nội dung vượt giới hạn kích thước.
- Provider không hỗ trợ loại input/options.
- Response rỗng hoặc metadata không đầy đủ.

Không coi lỗi moderation là kết quả `ALLOW`. Nếu không có response, ứng dụng chưa biết nội dung có vượt policy hay không.

### Fail-open và fail-closed

Hai chiến lược thường gặp:

| Chiến lược | Khi moderation lỗi | Phù hợp khi |
|---|---|---|
| Fail-open | Cho luồng tiếp tục | Tác vụ rủi ro thấp, có kiểm soát khác và ưu tiên availability |
| Fail-closed | Chặn hoặc tạm dừng luồng | Tác vụ rủi ro cao hoặc yêu cầu policy bắt buộc |
| Defer/review | Đưa vào trạng thái chờ kiểm tra | Có hàng đợi hoặc quy trình review thủ công |

Không có lựa chọn duy nhất cho mọi sản phẩm. Hãy quyết định theo tác vụ, loại nội dung và tác động nếu bỏ sót moderation. Nếu fail-open, ghi nhận rõ trạng thái moderation unavailable và áp dụng các lớp kiểm soát khác. Nếu fail-closed, cung cấp thông báo phù hợp và cơ chế retry/review để người dùng không bị mắc kẹt vô thời hạn.

### Retry có giới hạn

Chỉ retry lỗi tạm thời như một số lỗi mạng hoặc rate limit theo hướng dẫn provider. Dùng exponential backoff, jitter và giới hạn số lần. Không retry liên tục lỗi xác thực, model không tồn tại hoặc input không hợp lệ.

Đặt một nơi chịu trách nhiệm retry để tránh HTTP client, wrapper và use case cùng retry rồi nhân số request. Moderation có thể được gọi nhiều lần nếu ứng dụng retry, vì vậy cần theo dõi request ID và chi phí.

## 8. Bảo vệ dữ liệu khi gửi moderation

Nội dung moderation thường là văn bản người dùng hoặc nội dung model sinh, có thể chứa dữ liệu cá nhân, bí mật hoặc thông tin nhạy cảm. Trước khi gửi tới provider:

- Chỉ gửi phần nội dung cần kiểm tra.
- Loại bỏ metadata không liên quan.
- Không gửi API key, access token hoặc thông tin bí mật của hệ thống.
- Áp dụng quy tắc giảm thiểu/che dữ liệu nếu tác vụ không cần định danh.
- Kiểm tra chính sách xử lý dữ liệu và khu vực lưu trữ của provider.
- Không ghi nguyên văn nội dung moderation vào log mặc định.
- Giới hạn kích thước input và quyền truy cập audit record.

Nếu ứng dụng xử lý hội thoại dài, có thể cần xác định rõ kiểm tra từng message hay toàn bộ đoạn hội thoại. Kiểm tra từng message giúp giới hạn kích thước, nhưng một số nội dung chỉ có thể hiểu đúng khi có ngữ cảnh. Kiểm tra cả hội thoại có thể làm tăng lượng dữ liệu gửi đi và chi phí. Hãy chọn theo yêu cầu sản phẩm và giới hạn provider.

## 9. Moderation với streaming

Streaming tạo ra nội dung theo từng phần. Nếu ứng dụng phát ngay mỗi chunk cho client, phần nội dung đã phát không thể thu hồi khi moderation cuối cùng đánh dấu toàn bộ câu trả lời.

Có hai cách tổ chức thường gặp:

1. **Moderate trước khi phát**: thu thập nội dung hoàn chỉnh, gửi moderation rồi mới phân phối. Cách này giảm nguy cơ phát nội dung chưa được kiểm tra nhưng làm mất lợi ích hiển thị tức thì và cần buffer toàn bộ output.
2. **Moderate theo từng phần**: kiểm tra chunk hoặc cửa sổ nội dung trước khi phát. Cách này giảm độ trễ trong một số thiết kế nhưng có thể bỏ sót ngữ cảnh xuyên chunk; cần buffer có giới hạn và chính sách xử lý chunk cuối.

Không nên tuyên bố streaming đã được moderation đầy đủ nếu chỉ kiểm tra chunk độc lập mà không đánh giá ngữ cảnh tích lũy. Với nội dung rủi ro cao, cân nhắc không phát trực tiếp trước khi hoàn tất bước moderation.

## 10. Kiểm thử tích hợp Moderation

### Unit test cho service

Mock `ModerationModel` để kiểm tra:

- Nội dung rỗng bị từ chối trước khi gọi provider.
- Prompt chứa đúng nội dung đã chuẩn hóa.
- Response flagged được ánh xạ đúng.
- Response không flagged được xử lý theo policy.
- Response null hoặc thiếu result không bị coi là allow.
- Exception provider được chuyển thành lỗi ứng dụng.
- Retry chỉ áp dụng cho lỗi tạm thời và có giới hạn.

### Kiểm thử policy

Dùng response mẫu để kiểm tra từng category/score và quyết định tương ứng. Bao gồm trường hợp flagged nhưng cần review, category không được biết, score thiếu và model/provider version thay đổi.

### Integration test với provider

Dùng credential test, input tổng hợp và tập nội dung đã được phê duyệt. Xác nhận bean được cấu hình, request được gửi và response được ánh xạ đúng. Không gửi dữ liệu production nhạy cảm vào test. Kết quả moderation có thể thay đổi theo model/version; nên kiểm tra cấu trúc response và hành vi tổng quát thay vì phụ thuộc một score tuyệt đối bất biến.

### Kiểm thử lỗi và vận hành

- API key sai hoặc thiếu.
- Timeout, rate limit và quota.
- Input quá dài hoặc loại media không hỗ trợ.
- Provider trả response thiếu trường.
- Fail-open, fail-closed và defer/review theo policy.
- Log không chứa raw content hoặc secret.
- Metric phân biệt `ALLOWED`, `FLAGGED`, `REVIEW`, `UNAVAILABLE`.

## 11. Quan sát và audit

Nên theo dõi các thông tin có ích cho vận hành:

- Số request moderation theo provider/model và loại tác vụ.
- Tỷ lệ flagged và phân bố category nếu được phép lưu.
- Tỷ lệ lỗi, timeout, rate limit và response thiếu.
- Latency p50/p95/p99.
- Tỷ lệ quyết định allow/block/review/unavailable.
- Số lần retry và số request bị chuyển review thủ công.
- Phiên bản policy và model moderation.

Không dùng raw content, user ID hoặc request ID làm nhãn metric có cardinality cao. Định danh cụ thể có thể được ghi trong log/trace có kiểm soát. Nếu cần audit, lưu kết quả tối thiểu như decision, category cần thiết, policy version, timestamp và reference tới nội dung theo quyền truy cập. Không lưu nguyên văn nội dung vô thời hạn nếu không có cơ sở nghiệp vụ.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Coi `flagged=false` là nội dung an toàn tuyệt đối | Bỏ qua policy riêng và rủi ro ngoài phạm vi model | Kết hợp policy ứng dụng và kiểm soát khác |
| Coi moderation lỗi là `ALLOW` | Nội dung chưa được kiểm tra vẫn đi tiếp | Xử lý unavailable theo fail-open/closed/review đã chọn |
| Dùng một threshold cho mọi provider | Score không cùng thang hoặc ngữ nghĩa | Hiệu chuẩn theo provider/model và tập đánh giá |
| Dùng moderation thay xác thực/phân quyền | Người dùng vẫn có thể truy cập dữ liệu trái phép | Kiểm tra quyền ở backend |
| Gửi toàn bộ hội thoại không cần thiết | Tăng dữ liệu chia sẻ, latency và chi phí | Chọn phạm vi nội dung tối thiểu |
| Phát stream trước khi moderation xong nhưng coi là đã kiểm duyệt | Nội dung có thể đã đến client trước khi bị gắn cờ | Chọn chiến lược moderation phù hợp với mức rủi ro |
| Retry mọi lỗi | Tăng tải và chi phí | Retry lỗi tạm thời có giới hạn |
| Log raw content để audit | Rủi ro lộ dữ liệu nhạy cảm | Lưu decision, category và reference đã kiểm soát |

## 13. Quy trình gửi nội dung qua Moderation

Khi tích hợp moderation vào một tính năng Spring AI, có thể làm theo thứ tự:

1. Xác định loại nội dung cần kiểm tra và thời điểm kiểm tra trong luồng.
2. Chọn provider có moderation capability phù hợp với text/media cần xử lý.
3. Cấu hình starter, credential và bean `ModerationModel`.
4. Xác thực người dùng, kiểm tra quyền và giới hạn input trước khi gửi.
5. Tạo `ModerationPrompt` và gọi `ModerationModel`.
6. Kiểm tra `ModerationResponse` và result không null.
7. Đọc flagged, category và score theo schema/provider thực tế.
8. Áp dụng policy để cho phép, từ chối hoặc chuyển review.
9. Quy định fail-open/closed/defer khi provider lỗi.
10. Ghi audit/metrics tối thiểu, không lưu raw content không cần thiết.
11. Kiểm thử response bình thường, flagged, thiếu metadata, timeout và rate limit.

## Kết luận

Trong Spring AI, `ModerationModel` cho phép gửi nội dung qua một abstraction moderation và nhận kết quả bằng `ModerationResponse`. Ứng dụng tạo `ModerationPrompt`, gọi model, đọc `ModerationResult` và sử dụng trạng thái flagged cùng category/score mà provider hỗ trợ để đưa ra quyết định.

Hãy đặt moderation ở đúng điểm trong luồng input/output, phân biệt tín hiệu model với policy của sản phẩm, xử lý rõ trường hợp provider không khả dụng và bảo vệ nội dung gửi đi. `ModerationModel` là một lớp kiểm tra hữu ích; quyết định cuối cùng, quyền truy cập, kiểm duyệt thủ công và trách nhiệm bảo vệ người dùng vẫn thuộc về ứng dụng.
