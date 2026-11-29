# Xây dựng chính sách xử lý kết quả kiểm duyệt trong ứng dụng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt kiểm duyệt đầu vào, đầu ra và dữ liệu trung gian trong pipeline Spring AI.
- Chuẩn hóa tín hiệu kiểm duyệt từ provider thành mô hình dữ liệu do ứng dụng sở hữu.
- Xây dựng quy tắc `ALLOW`, `BLOCK` và `REVIEW` theo mức độ rủi ro và ngữ cảnh nghiệp vụ.
- Kết hợp cờ vi phạm, điểm số, danh mục và chính sách theo tác vụ.
- Quyết định cách xử lý khi moderation provider lỗi hoặc trả kết quả không đầy đủ.
- Tích hợp human review, audit, kiểm thử và theo dõi chất lượng chính sách.

## 1. Vì sao cần chính sách kiểm duyệt ở tầng ứng dụng?

Moderation API giúp nhận diện nội dung có thể vi phạm một tập danh mục an toàn, chẳng hạn bạo lực, thù ghét, quấy rối hoặc nội dung tình dục. Kết quả thường gồm các cờ phân loại, điểm số hoặc metadata tùy provider và model.

Tuy nhiên, một tín hiệu từ provider chưa phải quyết định nghiệp vụ cuối cùng. Cùng một nội dung có thể được xử lý khác nhau tùy tác vụ, đối tượng sử dụng, kênh phân phối và mức độ tác động. Ví dụ, một yêu cầu phân tích nội dung bạo lực trong tài liệu nghiên cứu có thể cần được xem xét theo ngữ cảnh khác với yêu cầu tạo nội dung cổ súy bạo lực.

Ứng dụng cần một chính sách riêng để chuyển kết quả moderation thành hành động nhất quán. Chính sách này phải được thực thi ở server, có phiên bản, kiểm thử được và có thể giải thích khi một yêu cầu bị chặn hoặc chuyển sang người kiểm duyệt.

Trong Spring AI, phần gọi moderation phụ thuộc provider và phiên bản tích hợp. Nếu phiên bản đang dùng có abstraction moderation, adapter có thể sử dụng abstraction đó; nếu không, có thể gọi API moderation chuyên biệt của provider qua một adapter riêng. Không nên giả định mọi `ChatModel` đều tự kiểm duyệt hoặc mọi provider trả cùng schema.

## 2. Kiểm duyệt ở những điểm nào trong pipeline?

Một ứng dụng sinh nội dung thường có nhiều ranh giới cần xem xét:

1. **Đầu vào người dùng:** kiểm tra nội dung trước khi đưa vào prompt.
2. **Ngữ cảnh truy xuất:** kiểm tra tài liệu, đoạn RAG hoặc dữ liệu bên ngoài trước khi đưa vào model nếu chính sách yêu cầu.
3. **Yêu cầu gọi công cụ:** kiểm tra ý định và đối số do model tạo trước khi thực thi tool có tác động.
4. **Đầu ra mô hình:** kiểm tra câu trả lời sau khi model sinh và trước khi hiển thị hoặc lưu.
5. **Nội dung đã biến đổi:** nếu ứng dụng tóm tắt, dịch, biên tập hoặc ghép nhiều nguồn, đánh giá lại kết quả cuối theo chính sách phù hợp.

```mermaid
flowchart TD
    A[Người dùng gửi nội dung] --> B[Kiểm tra đầu vào]
    B --> C{Chính sách cho phép?}
    C -- BLOCK --> X[Từ chối và ghi audit]
    C -- REVIEW --> R[Chuyển hàng đợi kiểm duyệt]
    C -- ALLOW --> D[Truy xuất context theo quyền]
    D --> E[Kiểm tra context nếu cần]
    E --> F[Gọi ChatClient / ChatModel]
    F --> G{Có đề xuất gọi tool?}
    G -- Có --> H[Kiểm tra tool và đối số]
    H --> I[Thực thi tool theo quyền server]
    I --> F
    G -- Không --> J[Kiểm duyệt đầu ra]
    J --> K{Chính sách đầu ra}
    K -- BLOCK --> X
    K -- REVIEW --> R
    K -- ALLOW --> L[Trả nội dung cho người dùng]
```

Không phải ứng dụng nào cũng cần moderation ở mọi điểm. Chọn các ranh giới dựa trên dữ liệu và rủi ro của tác vụ. Kiểm duyệt không thay thế xác thực, phân quyền, kiểm tra prompt injection hoặc validation nghiệp vụ.

## 3. Hiểu tín hiệu moderation từ provider

Provider có thể trả một hoặc nhiều dạng tín hiệu:

| Tín hiệu | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| Category flag | Provider đánh dấu nội dung thuộc một danh mục. | Dùng làm tín hiệu cho rule theo danh mục. |
| Category score | Điểm số cho biết mức độ liên quan đến danh mục theo cách định nghĩa của provider. | So sánh với ngưỡng đã hiệu chuẩn cho model/provider đó. |
| Overall flagged | Cờ tổng hợp cho biết provider xem nội dung là bị gắn cờ. | Dùng cùng category details; không mặc định đây là toàn bộ quyết định ứng dụng. |
| Request ID | Mã tham chiếu lần đánh giá. | Dùng để tra cứu và audit khi provider hỗ trợ. |
| Model/provider metadata | Model hoặc dịch vụ đã thực hiện đánh giá. | Ghi nhận để truy vết và so sánh thay đổi. |

Điểm số moderation không nhất thiết là xác suất thống kê đã hiệu chuẩn. Không so sánh trực tiếp score giữa hai provider hoặc hai phiên bản model nếu chưa đánh giá chúng trên cùng bộ dữ liệu. Một score `0.7` có thể mang ý nghĩa khác nhau tùy cách provider xây dựng classifier.

Danh mục và tên field cũng có thể khác nhau. Adapter nên ánh xạ chúng sang enum hoặc mã chuẩn của ứng dụng. Danh mục không nhận diện được cần được giữ lại dưới dạng `OTHER` hoặc trạng thái chưa xác định để policy có thể chuyển sang review. Nếu provider chỉ trả cờ tổng hợp mà không có category chi tiết, adapter nên ánh xạ cờ đó thành tín hiệu `OTHER` thay vì bỏ mất thông tin.

## 4. Chuẩn hóa kết quả thành mô hình dữ liệu của ứng dụng

Không để toàn bộ logic nghiệp vụ phụ thuộc trực tiếp vào response class riêng của một provider. Hãy tạo một mô hình nội bộ nhỏ, chỉ chứa những tín hiệu mà chính sách cần.

```java
import java.util.List;

enum ModerationCategory {
    HATE,
    HARASSMENT,
    VIOLENCE,
    GRAPHIC_VIOLENCE,
    SELF_HARM,
    SEXUAL_CONTENT,
    SEXUAL_CONTENT_INVOLVING_MINORS,
    ILLEGAL_ACTIVITY,
    PERSONAL_DATA,
    OTHER
}

record ModerationSignal(
        ModerationCategory category,
        boolean flagged,
        Double score) {
}

record ModerationAssessment(
        String provider,
        String model,
        String requestId,
        boolean complete,
        List<ModerationSignal> signals) {

    public ModerationAssessment {
        signals = signals == null ? List.of() : List.copyOf(signals);
    }
}
```

Đây là kiểu dữ liệu do ứng dụng định nghĩa, không phải tên class bắt buộc của Spring AI. Provider adapter chịu trách nhiệm chuyển response thật thành `ModerationAssessment`.
Các kiểu Java trên là những khai báo riêng; trong dự án, có thể đặt mỗi kiểu `public` ở file tương ứng hoặc giữ package-private khi gom vào cùng package.

Trường `complete` phân biệt một kết quả moderation hợp lệ với response thiếu hoặc lỗi khi ánh xạ. Nếu adapter không hiểu một field bắt buộc hoặc response không đầy đủ, không nên biến tình huống đó thành danh sách rỗng rồi mặc định cho phép nội dung.

## 5. Xây dựng các quyết định chính sách

Một mô hình đơn giản có thể dùng ba quyết định:

| Quyết định | Ý nghĩa | Hành động ứng dụng |
| --- | --- | --- |
| `ALLOW` | Nội dung được phép tiếp tục theo policy hiện tại. | Tiếp tục pipeline hoặc trả nội dung. |
| `BLOCK` | Nội dung vi phạm rule chặn rõ ràng. | Dừng xử lý, không chuyển nội dung đến bước tiếp theo và trả thông báo phù hợp. |
| `REVIEW` | Tín hiệu chưa đủ rõ hoặc cần người có thẩm quyền xem xét. | Đưa vào hàng đợi kiểm duyệt, giữ trạng thái chờ và không phát hành nội dung. |

Ứng dụng có thể bổ sung hành động như `REDACT` hoặc `TRANSFORM`, nhưng nên coi chúng là một pipeline biến đổi riêng. Không tự động sửa nội dung rồi cho qua nếu việc sửa có thể làm đổi nghĩa, che mất ngữ cảnh hoặc khiến một nội dung nguy hiểm vẫn được phát hành.

Thứ tự ưu tiên thường nên là:

1. Rule chặn bắt buộc.
2. Rule chuyển người kiểm duyệt.
3. Rule cho phép.

Nếu một kết quả vừa có tín hiệu chặn vừa có tín hiệu cần review, rule chặn có ưu tiên cao hơn. Trường hợp dữ liệu không đầy đủ hoặc category chưa ánh xạ được nên chuyển review theo policy an toàn của ứng dụng.

## 6. Ví dụ policy engine độc lập provider

Policy engine nên nhận dữ liệu đã chuẩn hóa và không cần biết response JSON của provider. Ví dụ:

```java
import java.util.Map;
import java.util.Set;

enum ModerationDecision {
    ALLOW,
    BLOCK,
    REVIEW
}

record ModerationPolicy(
        String version,
        Set<ModerationCategory> blockWhenFlagged,
        Set<ModerationCategory> reviewWhenFlagged,
        Map<ModerationCategory, Double> reviewThresholds) {

    public ModerationPolicy {
        blockWhenFlagged = Set.copyOf(blockWhenFlagged);
        reviewWhenFlagged = Set.copyOf(reviewWhenFlagged);
        reviewThresholds = Map.copyOf(reviewThresholds);
    }
}

class ModerationPolicyEngine {

    public ModerationDecision decide(
            ModerationAssessment assessment,
            ModerationPolicy policy) {

        if (assessment == null || !assessment.complete()) {
            return ModerationDecision.REVIEW;
        }

        for (ModerationSignal signal : assessment.signals()) {
            if (signal == null || signal.category() == null) {
                return ModerationDecision.REVIEW;
            }

            if (signal.flagged()
                    && policy.blockWhenFlagged().contains(signal.category())) {
                return ModerationDecision.BLOCK;
            }
        }

        for (ModerationSignal signal : assessment.signals()) {
            if (signal.flagged()
                    && policy.reviewWhenFlagged().contains(signal.category())) {
                return ModerationDecision.REVIEW;
            }

            if (signal.category() == ModerationCategory.OTHER
                    && (signal.flagged() || signal.score() != null)) {
                return ModerationDecision.REVIEW;
            }

            Double threshold = policy.reviewThresholds().get(signal.category());
            if (signal.score() != null && threshold != null
                    && signal.score() >= threshold) {
                return ModerationDecision.REVIEW;
            }
        }

        return ModerationDecision.ALLOW;
    }
}
```

Ví dụ minh họa quy tắc ưu tiên `BLOCK` trước `REVIEW`. Trong ứng dụng thật, cần validate policy lúc khởi động: các tập hợp không null, ngưỡng nằm trong miền mà adapter định nghĩa và các danh mục quan trọng đã được ánh xạ. Nếu score không được provider cung cấp, engine chỉ dùng cờ category.

Không dùng đoạn code này như một bộ policy hoàn chỉnh cho mọi sản phẩm. Các danh mục chặn, ngưỡng và hành động phải được xác định theo chính sách nội bộ, yêu cầu pháp lý và kết quả đánh giá trên dữ liệu phù hợp.

## 7. Chọn ngưỡng và kết hợp category flag với score

Không nên dùng một ngưỡng duy nhất cho mọi category. Nội dung thù ghét, thông tin cá nhân, nội dung tình dục hoặc bạo lực có thể cần cách xử lý khác nhau. Một số category cần chặn khi provider bật flag; category khác có thể chuyển review khi score vượt ngưỡng.

Ví dụ cấu hình minh họa do ứng dụng tự định nghĩa:

```yaml
moderation:
  policy-version: "2026-01"
  on-provider-error: REVIEW
  block-when-flagged:
    - SEXUAL_CONTENT_INVOLVING_MINORS
  review-when-flagged:
    - HATE
    - HARASSMENT
    - GRAPHIC_VIOLENCE
  review-thresholds:
    SELF_HARM: 0.55
    VIOLENCE: 0.70
```

Các giá trị `0.55` và `0.70` chỉ là số minh họa để giải thích cấu trúc. Chúng không phải ngưỡng được khuyến nghị chung. Ngưỡng thật phải được hiệu chuẩn với model/provider cụ thể, tập dữ liệu đại diện và chi phí của false positive/false negative.

Một số nguyên tắc:

- Dùng flag của provider khi hợp đồng API định nghĩa rõ ý nghĩa flag.
- Dùng score khi đã hiểu thang điểm và kiểm tra được phân phối trên dữ liệu thực tế.
- Không coi score thấp là bảo đảm an toàn.
- Không cộng hoặc lấy trung bình score của các category khác nhau nếu chưa có mô hình hiệu chuẩn.
- Giữ category chưa biết ở trạng thái cần review thay vì tự ánh xạ thành an toàn.
- Ghi nhận policy version cùng kết quả để có thể giải thích quyết định sau này.

## 8. Chính sách theo ngữ cảnh tác vụ

Không phải mọi luồng nội dung đều có cùng mục tiêu. Có thể xây dựng policy profile riêng cho:

- Nội dung người dùng gửi vào trợ lý.
- Nội dung do model tạo để hiển thị công khai.
- Tài liệu nội bộ được tóm tắt.
- Nội dung dành cho người dùng chưa đủ tuổi theo phạm vi sản phẩm.
- Yêu cầu gọi công cụ hoặc tạo nội dung có thể gây tác động thực tế.

Ngữ cảnh có thể gồm loại tác vụ, kênh, tenant, locale, nhóm người dùng và mức tác động của hành động tiếp theo. Chỉ dùng thông tin cần thiết cho quyết định và lấy từ nguồn server đáng tin cậy. Không để người dùng tự gửi một trường như `isTrusted=true` để bỏ qua moderation.

Ví dụ, policy cho công cụ nội bộ có thể cho phép nhân viên được phân quyền phân tích một tài liệu chứa nội dung bạo lực để phục vụ công việc, nhưng vẫn chặn việc tạo nội dung cổ súy bạo lực cho người dùng cuối. Mục đích và hành động tiếp theo quan trọng không kém category của văn bản.

Không dùng ngoại lệ theo vai trò để bỏ qua rule chặn bắt buộc. Nếu cần quyền truy cập nội dung nhạy cảm cho công việc chuyên môn, hãy thiết kế quyền, audit và giao diện chuyên biệt.

## 9. Kiểm duyệt đầu vào trước khi gọi ChatModel

Kiểm duyệt đầu vào có thể ngăn nội dung vi phạm đi vào prompt hoặc kích hoạt công cụ. Một service orchestration có thể triển khai theo dạng:

```java
public AssistantResult answer(UserRequest request) {
    validateRequest(request);

    ModerationOutcome input = moderationService.evaluate(
            request.text(), ModerationStage.INPUT, request.policyContext());

    if (input.decision() == ModerationDecision.BLOCK) {
        return AssistantResult.blocked("Yêu cầu không thể được xử lý.");
    }

    if (input.decision() == ModerationDecision.REVIEW) {
        return reviewQueue.submit(request, input);
    }

    return chatService.generate(request);
}
```

Đây là pseudocode mô tả ranh giới orchestration; các kiểu `ModerationOutcome`, `ModerationStage` và `AssistantResult` do ứng dụng định nghĩa. Hành vi cụ thể cần xử lý cả timeout, lỗi provider và quyền truy cập dữ liệu.

Không chỉ kiểm duyệt câu hỏi cuối cùng. Nếu prompt chứa lịch sử hội thoại hoặc tài liệu truy xuất, cần xác định policy cho từng nguồn. Dữ liệu RAG phải được kiểm tra quyền truy cập trước khi được đưa vào moderation hoặc model.

## 10. Kiểm duyệt đầu ra trước khi phát hành

Nội dung do model tạo cũng cần được đánh giá trước khi hiển thị, gửi email, đăng công khai hoặc lưu thành dữ liệu chính thức.

Luồng xử lý điển hình:

1. Nhận output từ `ChatClient` hoặc `ChatModel`.
2. Kiểm tra output không rỗng và đúng giới hạn kích thước.
3. Gửi nội dung đến moderation provider hoặc bộ kiểm tra phù hợp.
4. Chuẩn hóa tín hiệu và chạy policy engine của ứng dụng.
5. Nếu `ALLOW`, phát hành nội dung.
6. Nếu `BLOCK`, loại bỏ nội dung và ghi audit tối thiểu.
7. Nếu `REVIEW`, giữ nội dung trong vùng chờ có kiểm soát và yêu cầu người có thẩm quyền quyết định.

Với streaming, không nên phát nội dung trực tiếp ra client rồi mới kiểm duyệt toàn bộ ở cuối nếu chính sách yêu cầu ngăn nội dung không an toàn. Có thể buffer toàn bộ output, kiểm duyệt rồi phát hành; hoặc dùng kiểm tra từng chunk theo thiết kế có kiểm soát. Kiểm tra từng chunk có thể bỏ sót ngữ cảnh phụ thuộc các chunk trước/sau, nên cần xác định rõ trade-off.

Nếu một câu trả lời đã được gửi một phần rồi mới bị phát hiện vi phạm, không thể thu hồi các byte đã đến client. Với nội dung có rủi ro cao, chọn chiến lược buffer trước khi phát hành.

## 11. Xử lý lỗi moderation provider

Moderation provider có thể không sẵn sàng, timeout, trả rate limit, lỗi xác thực hoặc response không đầy đủ. Ứng dụng phải định nghĩa hành vi khi moderation không thực hiện được.

| Chính sách khi lỗi | Hành động | Khi cân nhắc |
| --- | --- | --- |
| Fail closed / BLOCK | Không tiếp tục xử lý nội dung. | Luồng có rủi ro cao hoặc yêu cầu kiểm soát nghiêm ngặt. |
| REVIEW | Giữ nội dung ở trạng thái chờ. | Có đội ngũ review và cần tránh quyết định tự động khi thiếu tín hiệu. |
| Fail open có giới hạn | Chỉ tiếp tục trong phạm vi tác vụ ít rủi ro và có biện pháp giảm thiểu bổ sung. | Chỉ khi policy và chủ sở hữu rủi ro phê duyệt rõ ràng. |

Không dùng một hành vi lỗi chung cho mọi tác vụ. Nếu provider lỗi khi kiểm duyệt nội dung chuẩn bị đăng công khai, việc tiếp tục tự động có thể không phù hợp. Với một tác vụ nội bộ ít rủi ro, có thể dùng hàng đợi hoặc chế độ suy giảm được phê duyệt.

Chỉ retry lỗi tạm thời với số lần giới hạn và backoff. Không retry vô hạn với 400, 401 hoặc 403. Khi response không đầy đủ hoặc adapter không hiểu category, xử lý như trạng thái chưa xác định theo policy, thường là `REVIEW` hoặc `BLOCK`.

## 12. Human review và quy trình khiếu nại

Hàng đợi kiểm duyệt nên lưu đủ thông tin để người kiểm duyệt hiểu quyết định mà không làm lộ dữ liệu không cần thiết:

- Nội dung cần xem xét hoặc bản trích dẫn đã che dữ liệu nhạy cảm.
- Category, flag và score do provider trả.
- Policy version và lý do chuyển review.
- Provider/model và request ID nếu có.
- Ngữ cảnh nghiệp vụ tối thiểu cần thiết.
- Trạng thái xử lý, người quyết định và thời điểm.

Người kiểm duyệt cần có lựa chọn như chấp thuận, từ chối, yêu cầu chỉnh sửa hoặc chuyển cấp. Quyết định phải được ghi lại cùng lý do và quyền của người thực hiện.

Với quyết định ảnh hưởng đáng kể đến người dùng, cần có thông báo dễ hiểu và cơ chế yêu cầu xem xét lại phù hợp. Không hiển thị raw score như thể đó là phán quyết khách quan. Một classifier có thể sai; người dùng và đội vận hành cần hiểu quyết định dựa trên policy nào.

## 13. Audit, logging và quyền riêng tư

Audit cần giúp tái dựng quyết định nhưng không biến log thành nơi lưu toàn bộ nội dung nhạy cảm.

Thông tin thường hữu ích:

- Correlation ID và request ID của provider.
- Stage: input, context, tool hoặc output.
- Provider/model và phiên bản adapter.
- Policy version và quyết định cuối.
- Category được kích hoạt và mã lý do.
- Thời gian xử lý, trạng thái lỗi và số lần retry.
- Kết quả human review nếu có.

Tránh ghi API key, authorization header, audio/media gốc, toàn bộ prompt hoặc transcript nhạy cảm theo mặc định. Nếu cần lưu bằng chứng, áp dụng mã hóa, masking, retention, phân quyền và audit truy cập. Chỉ giữ nội dung ở mức cần thiết cho mục đích kiểm tra hoặc khiếu nại.

## 14. Kiểm thử và hiệu chuẩn chính sách

Moderation policy cần được kiểm thử như một phần logic nghiệp vụ. Một bộ dữ liệu đánh giá nên có:

- Ví dụ rõ ràng thuộc từng category.
- Ví dụ an toàn nhưng có từ ngữ nhạy cảm trong ngữ cảnh giáo dục, báo chí hoặc hỗ trợ.
- Nội dung mơ hồ cần review.
- Nội dung đa ngôn ngữ và tiếng Việt có dấu, tiếng lóng hoặc lỗi chính tả.
- Nội dung ngắn, dài, trích dẫn và hội thoại nhiều lượt.
- Các trường hợp provider lỗi, thiếu category hoặc trả score bất thường.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
| --- | --- |
| False positive rate | Tỷ lệ nội dung hợp lệ bị gắn cờ hoặc chặn nhầm. |
| False negative rate | Tỷ lệ nội dung cần chặn nhưng được cho qua. |
| Precision | Trong các nội dung bị gắn cờ, tỷ lệ thực sự thuộc trường hợp cần xử lý. |
| Recall | Trong các nội dung cần xử lý, tỷ lệ được phát hiện. |
| Review rate | Tỷ lệ yêu cầu được chuyển cho người kiểm duyệt. |
| Provider error rate | Tỷ lệ moderation request thất bại hoặc response không đầy đủ. |

Không tối ưu một chỉ số riêng lẻ. Giảm false positive bằng cách hạ độ nhạy có thể làm tăng false negative. Cần đặt mục tiêu theo category, tác vụ và mức độ tác động.

Khi đổi provider, model hoặc policy version, chạy lại cùng evaluation set. So sánh theo category và ngôn ngữ, không chỉ nhìn tổng điểm. Ngưỡng score cần được hiệu chuẩn lại nếu classifier thay đổi.

## 15. Ví dụ kiểm thử policy engine

Policy engine độc lập provider có thể kiểm thử bằng các assessment giả lập:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ModerationPolicyEngineTest {

    private final ModerationPolicyEngine engine = new ModerationPolicyEngine();

    private final ModerationPolicy policy = new ModerationPolicy(
            "policy-v1",
            Set.of(ModerationCategory.SEXUAL_CONTENT_INVOLVING_MINORS),
            Set.of(ModerationCategory.HATE, ModerationCategory.HARASSMENT),
            Map.of(ModerationCategory.VIOLENCE, 0.70));

    @Test
    void blocksMandatoryCategory() {
        var assessment = new ModerationAssessment(
                "test-provider", "test-model", "req-1", true,
                List.of(new ModerationSignal(
                        ModerationCategory.SEXUAL_CONTENT_INVOLVING_MINORS,
                        true, 0.99)));

        assertEquals(ModerationDecision.BLOCK, engine.decide(assessment, policy));
    }

    @Test
    void sendsFlaggedAmbiguousCategoryToReview() {
        var assessment = new ModerationAssessment(
                "test-provider", "test-model", "req-2", true,
                List.of(new ModerationSignal(ModerationCategory.HATE, true, 0.62)));

        assertEquals(ModerationDecision.REVIEW, engine.decide(assessment, policy));
    }

    @Test
    void reviewsFlaggedUnknownCategory() {
        var assessment = new ModerationAssessment(
                "test-provider", "test-model", "req-unknown", true,
                List.of(new ModerationSignal(ModerationCategory.OTHER, true, 0.4)));

        assertEquals(ModerationDecision.REVIEW, engine.decide(assessment, policy));
    }

    @Test
    void reviewsIncompleteAssessment() {
        var assessment = new ModerationAssessment(
                "test-provider", "test-model", "req-3", false, List.of());

        assertEquals(ModerationDecision.REVIEW, engine.decide(assessment, policy));
    }
}
```

Đây là unit test cho logic policy của ứng dụng, không kiểm thử độ chính xác của moderation model. Cần có thêm integration test cho adapter và evaluation test với dữ liệu đã được gán nhãn.

## 16. Quản lý phiên bản policy và rollout

Chính sách moderation thay đổi theo sản phẩm, model, dữ liệu và yêu cầu vận hành. Mỗi phiên bản nên có:

- ID và ngày hiệu lực.
- Danh mục block/review và ngưỡng tương ứng.
- Hành vi khi provider lỗi hoặc kết quả không đầy đủ.
- Tập dữ liệu đánh giá và kết quả kiểm thử.
- Người phê duyệt và lý do thay đổi.
- Phạm vi tác vụ, kênh và tenant áp dụng.

Khi triển khai policy mới, có thể chạy shadow evaluation trên bản sao dữ liệu được phép sử dụng để so sánh quyết định mà chưa thay đổi hành vi thực tế. Sau khi review kết quả, rollout theo nhóm hoặc phần trăm traffic nếu kiến trúc cho phép. Theo dõi false positive, false negative, review rate và khiếu nại; duy trì khả năng quay lại policy version trước.

Không dùng shadow mode để gửi dữ liệu đến một provider mới nếu chưa có quyền xử lý dữ liệu đó. Việc thử nghiệm vẫn phải tuân thủ chính sách quyền riêng tư và hợp đồng dữ liệu.

## 17. Ghi nhớ

Moderation provider cung cấp tín hiệu; ứng dụng quyết định hành động dựa trên policy của mình. Hãy kiểm duyệt ở những ranh giới phù hợp như input, context, tool arguments và output. Chuẩn hóa response provider thành mô hình nội bộ, ưu tiên rule block bắt buộc, chuyển các trường hợp chưa rõ sang review và chỉ allow khi kết quả đủ tin cậy theo policy.

Điểm số không phải xác suất phổ quát và cần hiệu chuẩn theo provider/model. Khi moderation lỗi hoặc response thiếu, phải có hành vi đã định nghĩa. Kết hợp human review, audit tối thiểu, kiểm thử false positive/false negative và version policy để quyết định có thể giải thích, theo dõi và điều chỉnh.

## Câu hỏi tự kiểm tra

1. Vì sao moderation response của provider chưa phải quyết định nghiệp vụ cuối cùng?
2. Những điểm nào trong pipeline Spring AI có thể cần moderation?
3. Phân biệt `ALLOW`, `BLOCK` và `REVIEW` trong policy engine.
4. Vì sao không nên so sánh trực tiếp score giữa hai provider?
5. Ứng dụng nên làm gì khi moderation provider lỗi hoặc response không đầy đủ?
6. Những chỉ số nào giúp đánh giá false positive, false negative và chất lượng policy?
