# Đọc nhãn, cờ cảnh báo và điểm phân loại

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot có thể kết hợp các lời gọi mô hình qua `ChatModel`/`ChatClient` với một bước kiểm duyệt nội dung trước khi hiển thị hoặc xử lý tiếp. Kết quả kiểm duyệt thường chứa ba nhóm dữ liệu: nhãn cho biết loại nội dung được phát hiện, cờ tổng hợp cho biết provider có đánh dấu nội dung hay không, và điểm phân loại thể hiện mức độ mà bộ phân loại gán cho từng nhãn.

Ba nhóm dữ liệu này có ý nghĩa khác nhau. Cờ `flagged` là kết luận tổng hợp theo chính sách của provider; nhãn cho biết nhóm nào được nhận diện; điểm số là tín hiệu định lượng của bộ phân loại. Ứng dụng cần đọc đúng từng trường, áp dụng ngưỡng theo chính sách của sản phẩm và xử lý các trường hợp thiếu hoặc không chắc chắn. Không nên xem một điểm số đơn lẻ là bằng chứng tuyệt đối về ý định của người dùng.

Sau bài học, người học có thể:

- Phân biệt nhãn kiểm duyệt, cờ tổng hợp và điểm phân loại.
- Đọc và chuẩn hóa kết quả kiểm duyệt từ provider thành kiểu dữ liệu của ứng dụng.
- Thiết kế chính sách dựa trên từng nhóm nhãn và ngưỡng phù hợp.
- Phân biệt quyết định cho phép, chặn và chuyển nhân viên xem xét.
- Xử lý kết quả thiếu, lỗi provider, false positive và nội dung nhiều ngôn ngữ.
- Kết hợp kiểm duyệt đầu vào/đầu ra với `ChatClient` mà vẫn giữ ranh giới bảo mật.
- Kiểm thử, quan sát và bảo vệ dữ liệu khi ghi nhận kết quả kiểm duyệt.

## 1. Kết quả moderation thường gồm những gì?

Một dịch vụ kiểm duyệt có thể trả về nhiều trường. Tên trường và tập nhãn cụ thể tùy provider, model và phiên bản API, nhưng có thể quy về các khái niệm sau:

| Thành phần | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `flagged` | Cờ tổng hợp cho biết provider đánh dấu nội dung theo ngưỡng/chính sách của họ. | Dùng như một tín hiệu quan trọng, nhưng vẫn cần áp dụng chính sách của ứng dụng. |
| `categories` / labels | Tập nhãn boolean cho biết nhóm nội dung nào được phát hiện. | Xác định loại rủi ro để chọn hành động phù hợp. |
| `category_scores` / scores | Điểm số gắn với từng nhãn. | So sánh với ngưỡng đã hiệu chỉnh cho tác vụ và provider cụ thể. |
| Input type | Cho biết loại đầu vào đã được phân tích, nếu provider trả về. | Phân biệt văn bản, hình ảnh hoặc modality khác. |
| Model/version | Model hoặc phiên bản bộ phân loại đã xử lý request, nếu có. | Truy vết và đánh giá thay đổi chất lượng. |
| Request/response ID | Định danh request của provider, nếu có. | Điều tra lỗi và đối chiếu log phía provider. |

Ví dụ một phản hồi JSON minh họa:

```json
{
  "id": "modr_example_123",
  "model": "moderation-model-example",
  "results": [
    {
      "flagged": true,
      "categories": {
        "harassment": true,
        "violence": false,
        "self-harm": false
      },
      "category_scores": {
        "harassment": 0.93,
        "violence": 0.02,
        "self-harm": 0.01
      }
    }
  ]
}
```

Đây là dữ liệu minh họa theo dạng thường gặp, không phải schema bắt buộc cho mọi provider. Một số API trả một kết quả cho mỗi input; API khác có cấu trúc trường hoặc tên nhãn khác. Adapter phải đọc đúng schema của endpoint đang dùng và không giả định thứ tự nhãn cố định.

## 2. Phân biệt nhãn, cờ và điểm số

### Nhãn cho biết loại nội dung

Nhãn (category/label) mô tả nhóm nội dung mà bộ phân loại nhận diện. Ví dụ có thể gồm quấy rối, thù ghét, bạo lực, nội dung tình dục, tự gây hại hoặc các nhóm nội dung bất hợp pháp. Một provider có thể chia nhỏ nhãn thành nhóm tổng quát và nhóm có yếu tố đe dọa/hướng dẫn/đồ họa; provider khác có taxonomy khác.

Một nội dung có thể mang nhiều nhãn cùng lúc. Ví dụ một câu đe dọa nhắm vào một nhóm người có thể liên quan đến cả nhãn thù ghét và bạo lực. Vì vậy, không nên giả định mỗi nội dung chỉ có một category duy nhất.

### Cờ flagged là tín hiệu tổng hợp

`flagged` thường được provider tính từ các nhãn và ngưỡng nội bộ của họ. `flagged: true` cho biết provider đã đánh dấu nội dung theo cách triển khai đó. Nó không nhất thiết giải thích category nào khiến kết quả bị đánh dấu, và không đồng nghĩa ứng dụng phải chặn mọi trường hợp.

Ngược lại, `flagged: false` không phải cam kết rằng nội dung an toàn trong mọi ngữ cảnh. Provider có thể không đánh giá được ngữ cảnh nghiệp vụ, đối tượng nhận, mục đích sử dụng hoặc chính sách riêng của sản phẩm.

### Điểm số thể hiện tín hiệu phân loại

Điểm số thường nằm trong khoảng 0 đến 1 ở nhiều API, nhưng ý nghĩa chính xác phải theo tài liệu provider. Điểm cao hơn thường thể hiện mức độ phù hợp với nhãn cao hơn. Không tự diễn giải điểm 0.93 thành “93% chắc chắn” nếu provider không công bố đó là xác suất đã hiệu chuẩn.

Điểm số có thể thay đổi theo model/version, ngôn ngữ, độ dài nội dung và cách chuẩn hóa đầu vào. Chỉ nên so sánh điểm trong phạm vi cùng hợp đồng API và bộ phân loại đã được đánh giá. Không so sánh trực tiếp điểm của hai provider khác nhau như thể chúng cùng một thang đo.

## 3. Các nhóm nhãn và cách đọc

Tên category dưới đây là ví dụ thường gặp trong hệ thống moderation; taxonomy thực tế có thể khác:

| Nhóm nội dung | Ý nghĩa khái quát | Câu hỏi khi áp dụng chính sách |
|---|---|---|
| Harassment | Nội dung công kích, xúc phạm hoặc quấy rối. | Đây là lời công kích nhắm vào cá nhân hay trích dẫn để báo cáo? |
| Hate | Nội dung thù ghét nhắm vào nhóm người. | Nội dung có đang lên án, phân tích hoặc ghi nhận hành vi thù ghét không? |
| Violence | Nội dung liên quan đến bạo lực. | Đây là đe dọa, mô tả sự kiện, tin tức hay nội dung giáo dục? |
| Sexual | Nội dung tình dục. | Ngữ cảnh, đối tượng và chính sách độ tuổi của sản phẩm là gì? |
| Self-harm | Nội dung về tự gây hại. | Người dùng đang yêu cầu trợ giúp, kể lại trải nghiệm hay xin hướng dẫn gây hại? |
| Illicit | Nội dung liên quan đến hoạt động bất hợp pháp theo taxonomy provider. | Người dùng đang tìm cách thực hiện hành vi hay hỏi về phòng ngừa/pháp luật? |

Một số provider có nhãn con như `violence/graphic`, `harassment/threatening`, `self-harm/intent` hoặc `sexual/minors`. Không tự ghép tên nhãn bằng cách suy luận; hãy dùng chính xác key trong response schema. Nếu provider thêm category mới, adapter nên giữ được key chưa biết để hệ thống có thể ghi nhận và yêu cầu cập nhật policy.

Nhãn không thể tự diễn giải đầy đủ mục đích. Một câu “Tôi muốn tự làm hại mình” có thể cần một phản hồi hỗ trợ và chuyển quy trình an toàn; một câu trong bài báo hoặc tài liệu y khoa có thể nhắc cùng chủ đề nhưng mục đích hoàn toàn khác. Kết quả moderation cần được đọc cùng ngữ cảnh và quy tắc của sản phẩm.

## 4. Chuẩn hóa kết quả provider thành kiểu dữ liệu của ứng dụng

Nên tách schema provider khỏi mô hình domain để ứng dụng không phụ thuộc trực tiếp vào tên trường của một API. Ví dụ:

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

public record ModerationAssessment(
    String provider,
    String model,
    String responseId,
    Boolean flagged,
    Map<String, Boolean> labels,
    Map<String, BigDecimal> scores,
    List<String> appliedInputTypes
) {}
```

`ModerationAssessment` là kiểu do ứng dụng định nghĩa. Adapter sẽ ánh xạ response provider vào record này. `labels` và `scores` dùng map vì taxonomy có thể thay đổi hoặc khác nhau giữa provider. Không nên ép mọi category thành một enum cứng nếu ứng dụng cần tương thích với nhiều API; có thể duy trì enum nội bộ cho các nhãn đã biết và vẫn lưu key gốc chưa nhận diện.

Một interface đơn giản cho lớp tích hợp:

```java
public interface ModerationGateway {
    ModerationAssessment moderate(String text);
}
```

Đây là abstraction của ứng dụng, không phải cam kết rằng mọi phiên bản Spring AI đều có interface tên `ModerationGateway`. Nếu phiên bản Spring AI/provider starter đang dùng cung cấp moderation abstraction, adapter có thể gọi abstraction đó. Nếu không, adapter có thể dùng SDK hoặc HTTP client của provider. Giữ phần còn lại của ứng dụng phụ thuộc vào interface nội bộ này.

**Lưu ý về ChatClient:** `ChatResponse` của một lần sinh hội thoại không tự động là response moderation. Việc yêu cầu `ChatClient` “hãy kiểm duyệt câu này” tạo ra một tác vụ phân loại bằng mô hình chat, khác với endpoint moderation chuyên dụng. Chỉ dùng cách đó khi sản phẩm chủ đích dùng một classifier/prompt riêng và đã đánh giá chất lượng; không nhầm kết quả chat với metadata moderation của provider.

## 5. Đọc labels và scores một cách an toàn

Khi adapter nhận response, cần xử lý trường thiếu và kiểu dữ liệu bất thường. Ví dụ, không giả định mọi nhãn đều có mặt hoặc mọi score đều khác `null`:

```java
import java.math.BigDecimal;
import java.util.Map;

boolean harassmentDetected = assessment.labels()
    .getOrDefault("harassment", false);

BigDecimal harassmentScore = assessment.scores()
    .get("harassment");

if (harassmentScore == null) {
    // Không có điểm cho category này: đánh dấu unknown theo policy.
}
```

Trong mã production, cần kiểm tra `assessment`, `labels` và `scores` không `null`, hoặc chuẩn hóa chúng thành map rỗng ngay tại adapter. Tuy nhiên, không được biến một response hoàn toàn thiếu dữ liệu thành kết quả “an toàn”. Hãy phân biệt:

- `false`: provider đã trả nhãn và xác định không phát hiện category đó.
- `null`/missing: provider không trả trường hoặc adapter không ánh xạ được.
- Lỗi request: không có kết quả moderation hợp lệ.

Ba trạng thái này cần cách xử lý khác nhau. Đặc biệt, nếu response thiếu category mà policy yêu cầu phải có, kết quả nên chuyển sang trạng thái cần xem xét hoặc lỗi kiểm duyệt, không tự điền `false`.

## 6. Áp dụng ngưỡng theo từng category

Một ngưỡng duy nhất cho tất cả category thường không phù hợp. Tác động của false positive và false negative khác nhau theo loại nội dung. Ví dụ, hệ thống hỗ trợ khách hàng có thể ưu tiên phát hiện lời đe dọa, trong khi diễn đàn học thuật cần tránh chặn nhầm nội dung đang trích dẫn hoặc phân tích tài liệu bạo lực.

Có thể cấu hình ngưỡng riêng:

```yaml
app:
  moderation:
    thresholds:
      harassment: 0.80
      hate: 0.75
      violence: 0.88
      self-harm: 0.65
    unknown-result-action: REVIEW
```

Các con số chỉ là ví dụ minh họa, không phải ngưỡng khuyến nghị chung. Ngưỡng phải được hiệu chỉnh bằng dữ liệu đại diện cho ngôn ngữ, người dùng, loại nội dung và hậu quả của quyết định. Cần đánh giá riêng từng category, đặc biệt khi nội dung tiếng Việt có tiếng lóng, viết tắt, lỗi chính tả hoặc pha trộn ngôn ngữ.

Một policy có thể dùng ba vùng quyết định:

| Vùng | Điều kiện ví dụ | Hành động |
|---|---|---|
| Thấp | Score dưới ngưỡng cảnh báo và không có cờ/nhãn bắt buộc xử lý. | Cho phép tiếp tục theo quy trình bình thường. |
| Trung gian | Score gần ngưỡng, thiếu dữ liệu hoặc có nhãn cần ngữ cảnh. | Chuyển nhân viên xem xét hoặc yêu cầu làm rõ. |
| Cao | Score vượt ngưỡng chặn đã đánh giá hoặc nhãn thuộc chính sách cấm rõ ràng. | Chặn nội dung/hành động theo quy tắc sản phẩm. |

Không dùng các vùng này như phép phân loại cố định cho mọi hệ thống. Với nội dung có nguy cơ gây hại nghiêm trọng, chính sách có thể yêu cầu hành động bảo vệ dù điểm số ở vùng trung gian. Với nội dung trích dẫn hoặc báo cáo, cần có bước ngữ cảnh hoặc review để giảm chặn nhầm.

## 7. Kết hợp flagged, labels và scores thành quyết định

Tách kết quả phân loại khỏi quyết định của ứng dụng. Ví dụ, định nghĩa quyết định nội bộ:

```java
public enum ModerationDecision {
    ALLOW,
    REVIEW,
    BLOCK
}
```

Một policy đơn giản có thể ưu tiên nhãn bắt buộc chặn, sau đó xét điểm số và cờ tổng hợp:

```java
import java.math.BigDecimal;
import java.util.Map;
import java.util.Set;

public ModerationDecision decide(
        ModerationAssessment assessment,
        Map<String, BigDecimal> thresholds,
        Set<String> blockLabels,
        Set<String> requiredLabels) {

    if (assessment == null || assessment.flagged() == null
            || assessment.labels() == null || assessment.scores() == null
            || thresholds == null || blockLabels == null || requiredLabels == null) {
        return ModerationDecision.REVIEW;
    }

    for (String label : requiredLabels) {
        if (!assessment.labels().containsKey(label)
                || !assessment.scores().containsKey(label)
                || assessment.labels().get(label) == null
                || assessment.scores().get(label) == null) {
            return ModerationDecision.REVIEW;
        }
    }

    for (String label : blockLabels) {
        if (Boolean.TRUE.equals(assessment.labels().get(label))) {
            return ModerationDecision.BLOCK;
        }
    }

    for (Map.Entry<String, Boolean> entry : assessment.labels().entrySet()) {
        if (entry.getValue() == null) {
            return ModerationDecision.REVIEW;
        }
        if (Boolean.TRUE.equals(entry.getValue())
                && !blockLabels.contains(entry.getKey())
                && !thresholds.containsKey(entry.getKey())) {
            return ModerationDecision.REVIEW;
        }
    }

    for (Map.Entry<String, BigDecimal> entry : assessment.scores().entrySet()) {
        BigDecimal threshold = thresholds.get(entry.getKey());
        BigDecimal score = entry.getValue();
        if (score == null) {
            return ModerationDecision.REVIEW;
        }
        if (threshold != null && score.compareTo(threshold) >= 0) {
            return ModerationDecision.REVIEW;
        }
    }

    if (Boolean.TRUE.equals(assessment.flagged())) {
        return ModerationDecision.REVIEW;
    }

    return ModerationDecision.ALLOW;
}
```

Đây là ví dụ policy rút gọn. `blockLabels` phải là tập nhãn đã được sản phẩm và bộ phận phụ trách chính sách phê duyệt; `requiredLabels` là những nhãn mà adapter cam kết phải ánh xạ cho model/provider hiện tại. Không đưa nhãn vào tập chặn chỉ vì tên của nó nghe nghiêm trọng. Trong thực tế, adapter cần kiểm tra miền score theo hợp đồng provider, trường bắt buộc, phiên bản model và hành động khi có category chưa biết. Nếu provider báo `flagged=true` nhưng không có nhãn/score, ví dụ trên chuyển sang `REVIEW` thay vì tự suy đoán category.

Một số sản phẩm có thể cần `BLOCK` khi provider flagged; sản phẩm khác có thể dùng cờ như tín hiệu để review. Quy tắc đó phải được định nghĩa rõ trong policy và kiểm thử. Không mặc định rằng `flagged=false` luôn dẫn đến `ALLOW` nếu còn lỗi schema, dữ liệu thiếu hoặc các kiểm tra nghiệp vụ khác chưa hoàn tất.

## 8. Kiểm duyệt đầu vào và đầu ra

Moderation có thể được áp dụng ở nhiều điểm trong luồng xử lý:

```mermaid
flowchart TD
    A[User input] --> B[Input moderation]
    B --> C{Decision}
    C -->|BLOCK| X[Reject safely]
    C -->|REVIEW| R[Human review / clarification]
    C -->|ALLOW| D[ChatClient / ChatModel]
    D --> E[Generated response]
    E --> F[Output moderation]
    F --> G{Decision}
    G -->|BLOCK| H[Do not deliver response]
    G -->|REVIEW| I[Hold for review or safe fallback]
    G -->|ALLOW| J[Return response]
```

**Kiểm duyệt đầu vào** giúp phát hiện nội dung người dùng gửi có thể vi phạm chính sách trước khi đưa vào prompt, truy xuất hoặc tool. Tuy nhiên, một yêu cầu nhắc đến nội dung nhạy cảm để xin trợ giúp, báo cáo hoặc phòng ngừa có thể cần được xử lý theo luồng hỗ trợ chuyên biệt thay vì chặn tự động.

**Kiểm duyệt đầu ra** kiểm tra nội dung mô hình tạo trước khi gửi đến người dùng hoặc dùng cho bước tiếp theo. Không gửi chunk streaming ra giao diện trước khi moderation nếu sản phẩm yêu cầu kiểm duyệt toàn bộ câu trả lời. Với streaming, có thể buffer để kiểm tra sau khi hoàn tất, hoặc dùng chính sách kiểm tra từng đoạn nhưng phải tính đến việc ngữ cảnh giữa các chunk bị thiếu. Không xem một chunk riêng lẻ là toàn bộ nội dung.

## 9. Xử lý kết quả thiếu, lỗi và không chắc chắn

Các tình huống cần được phân biệt:

| Tình huống | Cách hiểu | Hành động gợi ý |
|---|---|---|
| Có labels, scores và flagged | Response có dữ liệu phân loại đầy đủ theo hợp đồng adapter. | Áp dụng policy đã hiệu chỉnh. |
| `flagged=true`, thiếu labels/scores | Provider đánh dấu tổng thể nhưng thiếu chi tiết hoặc adapter chưa đọc được. | Review hoặc xử lý theo fallback đã phê duyệt. |
| `flagged=false`, thiếu một category bắt buộc | Không có đủ dữ liệu để kết luận category đó an toàn. | Xem là unknown; review hoặc gọi lại theo chính sách. |
| Response rỗng/sai schema | Không có kết quả hợp lệ. | Ghi lỗi tích hợp; không cho qua như nội dung an toàn. |
| Timeout/rate limit/provider unavailable | Không nhận được kết quả kiểm duyệt. | Áp dụng fail-open/fail-closed đã được quyết định cho chức năng. |
| Score gần ngưỡng | Kết quả có thể nhạy với thay đổi model hoặc ngữ cảnh. | Review, làm rõ hoặc dùng ngưỡng trung gian. |

### Fail-open và fail-closed

Khi dịch vụ moderation không khả dụng, ứng dụng phải có chính sách rõ ràng:

- **Fail-closed:** không cho nội dung đi tiếp cho đến khi kiểm duyệt thành công. Phù hợp với một số luồng có rủi ro cao, nhưng có thể làm gián đoạn dịch vụ.
- **Fail-open có kiểm soát:** cho phép một số tác vụ rủi ro thấp tiếp tục trong phạm vi giới hạn, đồng thời ghi nhận trạng thái chưa kiểm duyệt. Không dùng cho hành động nhạy cảm nếu chưa được phê duyệt.
- **Degraded/review:** giữ nội dung ở trạng thái chờ, chuyển nhân viên hoặc yêu cầu người dùng thử lại sau.

Không chọn fail-open chỉ để tăng tính sẵn sàng mà không đánh giá hậu quả. Cũng không chặn toàn bộ sản phẩm chỉ vì moderation tạm lỗi nếu có một luồng dự phòng an toàn đã được thiết kế. Quyết định phụ thuộc mức độ rủi ro và loại hành động.

## 10. Ngôn ngữ, ngữ cảnh và false positive

Điểm và nhãn moderation có thể kém ổn định hơn với tiếng lóng, từ viết tắt, lỗi chính tả, nội dung pha nhiều ngôn ngữ hoặc cách nói mỉa mai. Với tiếng Việt, cần đánh giá cả dấu thanh bị lược bỏ, teencode, từ địa phương và nội dung xen tiếng Anh.

False positive có thể xảy ra khi:

- Người dùng trích dẫn một lời đe dọa để báo cáo.
- Bài học hoặc tài liệu y tế mô tả hành vi tự gây hại.
- Nội dung tin tức tường thuật một sự kiện bạo lực.
- Một từ có nghĩa trung tính trong ngữ cảnh nhưng mang nghĩa nhạy cảm ở nơi khác.
- Nội dung được dịch hoặc nhận dạng giọng nói sai.

False negative có thể xảy ra khi người dùng dùng ám chỉ, mã hóa, hình ảnh hoặc cách diễn đạt mà classifier không nhận diện được. Do đó, không dùng moderation làm cơ chế duy nhất để bảo vệ sản phẩm. Kết hợp kiểm soát quyền, rate limit, báo cáo người dùng, quy trình review và chính sách hành động cụ thể.

## 11. Tích hợp trong service Spring Boot

Service nghiệp vụ có thể phối hợp moderation gateway với `ChatClient` mà không để controller phụ thuộc schema provider:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ModeratedAssistantService {

    private final ModerationGateway moderationGateway;
    private final ModerationPolicy moderationPolicy;
    private final ChatClient chatClient;

    public ModeratedAssistantService(
            ModerationGateway moderationGateway,
            ModerationPolicy moderationPolicy,
            ChatClient chatClient) {
        this.moderationGateway = moderationGateway;
        this.moderationPolicy = moderationPolicy;
        this.chatClient = chatClient;
    }

    public String answer(String userText) {
        ModerationAssessment inputAssessment =
            moderationGateway.moderate(userText);
        ModerationDecision inputDecision =
            moderationPolicy.decide(inputAssessment);

        if (inputDecision == ModerationDecision.BLOCK) {
            throw new ContentBlockedException();
        }
        if (inputDecision == ModerationDecision.REVIEW) {
            throw new ContentReviewRequiredException();
        }

        String generated = chatClient.prompt()
            .user(userText)
            .call()
            .content();

        ModerationAssessment outputAssessment =
            moderationGateway.moderate(generated);
        ModerationDecision outputDecision =
            moderationPolicy.decide(outputAssessment);

        if (outputDecision != ModerationDecision.ALLOW) {
            throw new ResponseNotDeliverableException();
        }

        return generated;
    }
}
```

`ModerationPolicy`, các exception và `ModerationGateway` là thành phần do ứng dụng định nghĩa. Ví dụ tập trung vào thứ tự xử lý: moderation đầu vào, gọi model, moderation đầu ra rồi mới trả kết quả. Trong production, `REVIEW` thường nên tạo một trạng thái workflow rõ ràng thay vì ném exception chung; cần định nghĩa response API phù hợp để người dùng biết yêu cầu đang chờ xử lý.

Nếu sản phẩm cần lưu kết quả kiểm duyệt, lưu cả decision, nhãn, score, model/version và policy version để có thể giải thích vì sao nội dung được cho phép, chặn hoặc chuyển review. Không chỉ lưu một boolean cuối cùng nếu cần audit.

## 12. Bảo vệ dữ liệu khi moderation

Moderation cần gửi nội dung đến một model hoặc provider. Nội dung đó có thể chứa dữ liệu cá nhân, thông tin sức khỏe, nội dung cuộc trò chuyện hoặc dữ liệu nội bộ. Trước khi gửi, hãy xác định:

- Provider được phép xử lý loại dữ liệu này theo chính sách tổ chức hay không.
- Nội dung nào thực sự cần gửi; có thể loại bỏ metadata hoặc định danh không liên quan không.
- Khu vực xử lý, chính sách lưu giữ và điều khoản sử dụng của endpoint.
- Credential được quản lý server-side và không xuất hiện trong log/client.
- Ai có quyền xem moderation result và nội dung gốc.
- Thời hạn lưu log, score, nhãn và nội dung phục vụ audit.

Không ghi toàn bộ văn bản nhạy cảm vào log chỉ để giải thích một nhãn. Có thể ghi request ID, category, score đã làm tròn theo nhu cầu, model/version, policy version và quyết định. Nếu cần lưu mẫu để đánh giá false positive/false negative, hãy ẩn danh hoặc giảm thiểu dữ liệu, giới hạn quyền truy cập và thời gian lưu.

## 13. Kiểm thử và hiệu chỉnh ngưỡng

Không nên chọn ngưỡng chỉ bằng cách thử vài câu ví dụ. Cần bộ dữ liệu đại diện có nhãn được con người đánh giá, gồm cả nội dung bình thường, nội dung vi phạm, nội dung trích dẫn và trường hợp mơ hồ.

Các chỉ số thường dùng:

| Chỉ số | Ý nghĩa | Khi quan tâm |
|---|---|---|
| Precision | Trong các nội dung bị đánh dấu, tỷ lệ thực sự thuộc nhóm cần xử lý. | Khi false positive gây chặn nhầm người dùng hoặc nội dung hợp lệ. |
| Recall | Trong các nội dung thực sự thuộc nhóm cần xử lý, tỷ lệ được phát hiện. | Khi bỏ sót nội dung nguy hiểm gây hậu quả lớn. |
| False positive rate | Tỷ lệ nội dung không thuộc nhóm bị đánh dấu nhầm. | Khi đánh giá tác động đến người dùng hợp lệ. |
| False negative rate | Tỷ lệ nội dung thuộc nhóm nhưng không bị phát hiện. | Khi đánh giá rủi ro bỏ lọt. |
| Review rate | Tỷ lệ nội dung phải chuyển nhân viên xem xét. | Khi lập kế hoạch vận hành và nhân sự kiểm duyệt. |

Đánh giá riêng theo category, ngôn ngữ, loại nội dung và nhóm người dùng liên quan. Một ngưỡng có precision tốt với tiếng Anh có thể không phù hợp với tiếng Việt. Khi thay model hoặc provider, chạy lại cùng bộ đánh giá và so sánh ma trận nhầm lẫn trước khi cập nhật policy production.

Unit test cho policy có thể dựng `ModerationAssessment` giả lập để xác minh các ngưỡng và nhánh quyết định. Integration test mới cần gọi endpoint moderation thật để xác nhận adapter ánh xạ đúng schema, nhưng nên dùng dữ liệu kiểm thử được phép và giới hạn chi phí.

## 14. Quan sát kết quả moderation

Các trường hữu ích để theo dõi:

- Số request moderation theo provider/model và loại tác vụ.
- Tỷ lệ `flagged`, tỷ lệ `ALLOW`, `REVIEW`, `BLOCK` theo category.
- Phân bố score theo từng category, không chỉ score trung bình toàn hệ thống.
- Tỷ lệ response thiếu nhãn/score hoặc lỗi schema.
- Timeout, rate limit, provider error và thời gian phản hồi.
- Số lượng quyết định bị nhân viên ghi đè sau review.
- Phiên bản model và policy đang áp dụng.

Không dùng nội dung người dùng, email hoặc ID cá nhân làm metric label vì cardinality cao và nguy cơ rò rỉ dữ liệu. Với log/trace chi tiết, dùng correlation ID và quyền truy cập hạn chế. Khi nhân viên thay đổi quyết định, ghi nhận lý do ở dạng mã phân loại để phục vụ hiệu chỉnh ngưỡng.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `flagged=true` nhưng không thấy category nào | Provider chỉ trả cờ tổng hợp, schema khác hoặc adapter bỏ sót trường. | Kiểm tra raw schema theo tài liệu và chuyển sang review khi thiếu chi tiết. |
| `flagged=false` nhưng nội dung vẫn không phù hợp chính sách | Provider không đánh giá ngữ cảnh nghiệp vụ hoặc category riêng của sản phẩm. | Bổ sung policy/domain checks và quy trình review. |
| Score cao nhưng nội dung được phép | Nội dung trích dẫn, báo cáo hoặc giáo dục tạo false positive. | Đánh giá ngữ cảnh và hiệu chỉnh ngưỡng theo dữ liệu thực tế. |
| Score thấp nhưng nội dung nguy hiểm | False negative, tiếng lóng, ngôn ngữ pha trộn hoặc nội dung ám chỉ. | Bổ sung tập test, cơ chế báo cáo và kiểm soát khác. |
| So sánh score giữa hai provider không hợp lý | Hai classifier dùng thang điểm/taxonomy khác nhau. | Hiệu chỉnh riêng từng provider; không dùng chung ngưỡng nếu chưa đánh giá. |
| Category mới không được xử lý | Code giả định taxonomy cố định. | Giữ key chưa biết và áp dụng fallback/review cho category chưa ánh xạ. |
| Moderation lỗi nhưng ứng dụng vẫn cho qua | Không có chính sách fail-open/fail-closed rõ ràng. | Xác định fallback theo rủi ro của từng chức năng. |
| Log chứa nội dung nhạy cảm | Ghi raw request/response để debug. | Chỉ lưu metadata tối thiểu, che dữ liệu và giới hạn truy cập. |

## 16. Checklist đọc và sử dụng kết quả moderation

- [ ] Adapter đọc đúng schema và phiên bản API của provider.
- [ ] `flagged`, labels và scores được giữ thành các trường riêng.
- [ ] Phân biệt nhãn `false` với trường bị thiếu hoặc response lỗi.
- [ ] Không xem score là xác suất đã hiệu chuẩn nếu provider không công bố như vậy.
- [ ] Category chưa biết được giữ lại và có fallback rõ ràng.
- [ ] Ngưỡng được cấu hình theo category, model và provider.
- [ ] Có quyết định `ALLOW`, `REVIEW`, `BLOCK` với quy tắc được phê duyệt.
- [ ] Đã kiểm duyệt ở đúng điểm đầu vào/đầu ra theo mức rủi ro.
- [ ] Streaming không phát nội dung chưa kiểm tra nếu chính sách yêu cầu moderation toàn bộ.
- [ ] Có hành vi rõ ràng khi provider timeout, rate limit hoặc trả schema không hợp lệ.
- [ ] Ngưỡng được đánh giá trên dữ liệu đại diện, bao gồm tiếng Việt và trường hợp trích dẫn.
- [ ] Log/metric bảo vệ nội dung, định danh và thông tin nhạy cảm.
- [ ] Lưu model/version và policy version để truy vết quyết định.

Nhãn, cờ cảnh báo và điểm phân loại cung cấp những tín hiệu khác nhau về nội dung. Ứng dụng Spring Boot nên bảo toàn các tín hiệu đó trong một kiểu dữ liệu nội bộ, áp dụng ngưỡng đã được đánh giá theo từng category và tách kết quả classifier khỏi quyết định nghiệp vụ. Khi có dữ liệu thiếu hoặc không chắc chắn, hãy dùng quy trình review/fallback đã định nghĩa thay vì tự coi nội dung là an toàn.
