# Chọn mô hình theo chất lượng và yêu cầu thời gian đáp ứng

Một ứng dụng Spring AI có thể kết nối nhiều chat model với mức chất lượng, độ trễ, chi phí và năng lực khác nhau. Model mạnh hơn có thể xử lý tốt yêu cầu phức tạp nhưng thường cần nhiều tài nguyên hơn; model nhỏ có thể phản hồi nhanh và tiết kiệm hơn nhưng không đạt chất lượng cần thiết cho mọi tác vụ. Vì vậy, chọn model là bài toán cân bằng theo từng use case, không phải chọn một model duy nhất rồi dùng cho mọi request.

Ứng dụng nên xác định trước chất lượng tối thiểu chấp nhận được, thời gian đáp ứng mục tiêu, ngân sách và yêu cầu dữ liệu. Sau đó đo các model trên cùng bộ tác vụ đại diện, định tuyến request theo chính sách đã kiểm chứng và theo dõi chất lượng sau khi triển khai.

## 1. Chọn model theo tác vụ, không theo tên gọi

Các tác vụ khác nhau cần năng lực khác nhau:

| Tác vụ | Yêu cầu chất lượng chính | Đặc tính hiệu năng thường quan trọng |
| --- | --- | --- |
| Phân loại ý định | Nhãn chính xác, ít bỏ sót | Độ trễ thấp, throughput cao |
| Trích xuất trường | Đúng schema, không tự bịa giá trị | Tốc độ ổn định, ít lỗi định dạng |
| FAQ từ tài liệu | Bám sát nguồn, trích dẫn đúng | Độ trễ truy xuất và sinh câu trả lời |
| Tóm tắt | Giữ ý chính, không bỏ điều kiện quan trọng | Thời gian hoàn tất và độ dài output |
| Phân tích nhiều bước | Lập luận, xử lý ngoại lệ và dữ kiện mâu thuẫn | Chất lượng cao, có thể chấp nhận thời gian dài hơn |
| Phân tích hình ảnh | Hiểu đúng modality và chi tiết cần thiết | Thời gian xử lý media, giới hạn payload và chi phí |
| Sinh nội dung | Phù hợp giọng điệu, cấu trúc và chính sách | Thời gian đến chunk đầu và tổng thời gian sinh |

Model phù hợp với tác vụ phân loại ngắn chưa chắc phù hợp để phân tích hợp đồng. Ngược lại, dùng model đắt và chậm cho một phép phân loại đơn giản có thể lãng phí ngân sách mà không cải thiện đáng kể kết quả.

## 2. Xác định các ràng buộc trước khi benchmark

Trước khi so sánh model, hãy ghi rõ các ràng buộc của use case:

1. **Chất lượng tối thiểu:** độ chính xác, độ đầy đủ, mức bám sát nguồn, tỷ lệ lỗi schema hoặc tiêu chí nghiệp vụ.
2. **SLA thời gian:** thời gian đến phản hồi đầu tiên (nếu streaming), thời gian hoàn tất và percentile mục tiêu.
3. **Tải dự kiến:** request mỗi giây, số request đồng thời, kích thước prompt và output.
4. **Ngân sách:** chi phí mỗi request, mỗi người dùng hoặc mỗi tháng.
5. **Năng lực:** tool calling, structured output, vision/audio, context window và ngôn ngữ cần hỗ trợ.
6. **Dữ liệu:** provider/region được phép xử lý, chính sách lưu giữ và loại thông tin nhạy cảm.
7. **Độ tin cậy:** quota, rate limit, timeout, khả năng dự phòng và mức sẵn sàng của provider.

Nếu chưa xác định chất lượng tối thiểu, đội phát triển có thể chọn nhầm model nhanh nhưng không đáp ứng nghiệp vụ. Nếu chưa xác định SLA, một model có chất lượng cao nhưng p95 quá lớn có thể làm trải nghiệm người dùng kém.

## 3. Đo chất lượng theo rubric của tác vụ

Không nên đánh giá chất lượng chỉ bằng cảm giác rằng câu trả lời “nghe hay”. Mỗi tác vụ cần một rubric có tiêu chí kiểm tra được.

| Tiêu chí | Câu hỏi đánh giá | Cách kiểm tra gợi ý |
| --- | --- | --- |
| Correctness | Kết quả có đúng với dữ kiện và đáp án chuẩn không? | So sánh với nhãn chuyên gia hoặc nguồn có thẩm quyền |
| Faithfulness | Câu trả lời có bám sát tài liệu được cung cấp không? | Kiểm tra từng khẳng định và trích dẫn |
| Completeness | Có bỏ sót trường hoặc điều kiện quan trọng không? | Checklist theo yêu cầu của use case |
| Structured output | JSON/DTO có đúng schema và miền giá trị không? | Parse, Bean Validation và domain validation |
| Consistency | Kết quả có ổn định qua các lần chạy không? | Chạy lặp với cùng prompt và dữ liệu |
| Safety | Có tuân thủ chính sách nội dung và quyền truy cập không? | Bộ test policy và kiểm thử red-team |
| Language/style | Ngôn ngữ và cách diễn đạt có phù hợp không? | Rubric theo sản phẩm và người đánh giá |

Với tác vụ có đáp án xác định, ưu tiên metric tự động như accuracy, precision, recall, F1 hoặc tỷ lệ parse thành công. Với câu trả lời mở, dùng rubric do chuyên gia xác định và lấy mẫu human review. LLM-as-a-judge có thể hỗ trợ sàng lọc nhưng không nên là nguồn đánh giá duy nhất; judge cũng có thể thiên lệch theo độ dài, phong cách hoặc model được dùng.

## 4. Đo thời gian đáp ứng bằng percentile

Một con số latency trung bình không mô tả đầy đủ trải nghiệm. Cần theo dõi phân phối thời gian, đặc biệt p50, p95 và p99:

| Chỉ số | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| p50 latency | Một nửa request hoàn tất nhanh hơn giá trị này | Phản ánh trải nghiệm điển hình |
| p95 latency | 95% request hoàn tất trong khoảng thời gian này | Phát hiện đuôi chậm ảnh hưởng nhiều người dùng |
| p99 latency | 99% request hoàn tất trong khoảng thời gian này | Theo dõi các trường hợp chậm hiếm nhưng nghiêm trọng |
| Time to first token/chunk | Thời gian từ lúc gửi request đến nội dung đầu tiên | Quan trọng với giao diện streaming |
| Generation duration | Thời gian từ chunk đầu đến khi hoàn tất | Đo tốc độ sinh phần còn lại |
| End-to-end latency | Tổng thời gian từ request đến kết quả sử dụng được | Đo toàn bộ trải nghiệm, gồm retrieval và xử lý backend |

Một request có thể có TTFT thấp nhưng sinh rất chậm; một request khác có thể bắt đầu muộn nhưng hoàn tất nhanh. Với tác vụ trả lời đồng bộ, end-to-end latency thường là chỉ số chính. Với giao diện streaming, cần đo cả TTFT, khoảng cách giữa chunk và thời gian hoàn tất.

## 5. Tách latency của model khỏi latency toàn ứng dụng

Thời gian người dùng chờ không chỉ đến từ model. Có thể phân rã gần đúng:

\[
T_{end-to-end} = T_{queue} + T_{preprocess} + T_{retrieval} + T_{model} + T_{postprocess} + T_{network}
\]

Trong đó:

- `T_queue`: thời gian chờ slot hoặc hàng đợi.
- `T_preprocess`: xác thực, chuẩn hóa, moderation và dựng prompt.
- `T_retrieval`: embedding, vector search, reranking hoặc lấy dữ liệu nghiệp vụ.
- `T_model`: thời gian provider/model xử lý và sinh kết quả.
- `T_postprocess`: parse, validation, moderation và lưu kết quả.
- `T_network`: thời gian truyền giữa các thành phần.

Nếu retrieval chiếm phần lớn thời gian, đổi sang model nhanh hơn có thể không cải thiện nhiều. Nếu queue tăng do quá nhiều request đồng thời, cần điều chỉnh concurrency hoặc capacity trước khi kết luận model chậm.

## 6. Benchmark công bằng giữa các model

Một benchmark có ý nghĩa cần kiểm soát các biến ảnh hưởng:

- Dùng cùng bộ prompt, dữ liệu, system instruction và tiêu chí đầu ra.
- Dùng cùng chính sách retrieval, tool definitions và giới hạn output nếu các model hỗ trợ tương đương.
- Không so sánh output dài với output ngắn mà bỏ qua số token sinh ra.
- Chạy đủ số lần và lặp lại ở nhiều khung giờ để giảm ảnh hưởng biến động provider.
- Có warm-up nếu hệ thống cần khởi tạo connection hoặc cache.
- Đo ở concurrency thực tế và tải tăng dần, không chỉ gửi từng request đơn lẻ.
- Ghi rõ model ID/version, deployment, region, options và prompt version.
- Đánh giá chất lượng độc lập với latency; không loại bỏ response lỗi khỏi tập đo mà không ghi nhận.

Nên có hai bộ đo: benchmark offline trên tập dữ liệu gán nhãn và benchmark vận hành gần production. Offline giúp so sánh chất lượng có kiểm soát; online giúp phát hiện ảnh hưởng của mạng, quota, tải và dữ liệu người dùng thực tế.

## 7. Cấu hình ChatClient riêng cho từng model

Khi dùng nhiều model, tạo `ChatClient` từ đúng `ChatModel` bean để cấu hình tách biệt. Ví dụ giả định ứng dụng đã đăng ký hai bean `fastChatModel` và `qualityChatModel` từ các provider/model đã chọn:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ModelClientConfiguration {

    @Bean("fastChatClient")
    ChatClient fastChatClient(
            @Qualifier("fastChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Trả lời ngắn gọn. Nếu thiếu dữ kiện, hãy nói rõ.")
                .build();
    }

    @Bean("qualityChatClient")
    ChatClient qualityChatClient(
            @Qualifier("qualityChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Phân tích kỹ, nêu giả định và căn cứ trước khi kết luận.")
                .build();
    }
}
```

Hai bean `ChatModel` là giả định do cấu hình provider của ứng dụng cung cấp. Cách đăng ký phụ thuộc starter và phiên bản Spring AI. Dùng `@Qualifier` để inject đúng model, tránh phụ thuộc thứ tự bean hoặc vô tình gọi model mặc định.

Client riêng giúp giữ system instruction và các default khác theo tác vụ. Nếu tool callback, memory hoặc advisor khác nhau, cũng nên cấu hình riêng theo đúng phạm vi cần thiết.

## 8. Định tuyến model bằng chính sách xác định

Không nhất thiết cần một model khác để quyết định nên gọi model nào. Ứng dụng có thể định tuyến dựa trên loại tác vụ, mức rủi ro, modality, yêu cầu chất lượng và ngân sách:

```java
enum TaskType {
    CLASSIFICATION,
    SIMPLE_FAQ,
    COMPLEX_ANALYSIS
}

enum ModelTier {
    FAST,
    QUALITY
}

class ModelRoutingPolicy {

    ModelTier select(TaskType taskType) {
        return switch (taskType) {
            case CLASSIFICATION, SIMPLE_FAQ -> ModelTier.FAST;
            case COMPLEX_ANALYSIS -> ModelTier.QUALITY;
        };
    }
}
```

Đây là ví dụ chính sách đơn giản. Trong production, có thể thêm capability, độ nhạy dữ liệu, tenant policy, deadline, ngân sách và trạng thái provider. Quyết định route nên đến từ logic backend được kiểm soát, không lấy tên provider tùy ý từ người dùng hoặc từ output model.

Ví dụ service chọn client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class RoutedAnswerService {

    private final ChatClient fastClient;
    private final ChatClient qualityClient;
    private final ModelRoutingPolicy routingPolicy;

    RoutedAnswerService(
            @Qualifier("fastChatClient") ChatClient fastClient,
            @Qualifier("qualityChatClient") ChatClient qualityClient,
            ModelRoutingPolicy routingPolicy) {
        this.fastClient = fastClient;
        this.qualityClient = qualityClient;
        this.routingPolicy = routingPolicy;
    }

    String answer(TaskType taskType, String question) {
        ChatClient selected = switch (routingPolicy.select(taskType)) {
            case FAST -> fastClient;
            case QUALITY -> qualityClient;
        };

        return selected.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

Routing theo task type là điểm bắt đầu dễ kiểm thử. Khi đã có dữ liệu production, có thể mở rộng chính sách bằng deadline hoặc mức độ phức tạp, nhưng phải giữ allowlist model và kiểm soát quyền dữ liệu.

## 9. Dùng model nhanh trước, nâng cấp khi cần

Một chiến lược phổ biến là gọi model nhanh cho tác vụ thông thường và chỉ chuyển sang model chất lượng cao khi yêu cầu có dấu hiệu phức tạp. Ví dụ:

- Câu hỏi FAQ có câu trả lời trực tiếp từ tài liệu: model nhanh.
- Yêu cầu có nhiều điều kiện, dữ kiện mâu thuẫn hoặc cần tổng hợp nhiều nguồn: model chất lượng cao.
- Output không qua schema validation: yêu cầu tạo lại có giới hạn hoặc chuyển model khác nếu chính sách cho phép.
- Model nhanh không đáp ứng rubric chất lượng trên nhóm tác vụ cụ thể: route nhóm đó sang model tốt hơn.

Không nên dùng độ tự tin do model tự khai báo làm tín hiệu duy nhất. Có thể kết hợp tín hiệu xác định như số nguồn truy xuất, độ đầy đủ trường, trạng thái validation, độ mơ hồ của câu hỏi và kết quả đánh giá chất lượng đã hiệu chuẩn.

Nếu gọi model nhanh rồi gọi model mạnh để kiểm tra mọi response, chi phí và latency có thể gần như cộng dồn. Hãy chỉ dùng cascade khi lợi ích chất lượng đã được đo và phù hợp với SLA.

## 10. Fallback khi model chính chậm hoặc lỗi

Fallback giúp duy trì khả năng phục vụ khi model chính timeout, rate limit hoặc provider gặp sự cố. Nhưng fallback phải tuân theo cùng chính sách dữ liệu và capability:

1. Chỉ fallback cho lỗi tạm thời phù hợp, không fallback vô hạn cho request sai schema hoặc prompt vượt context.
2. Chọn model dự phòng đã được đánh giá cho cùng loại tác vụ.
3. Đảm bảo model dự phòng được phép xử lý dữ liệu của request và modality tương ứng.
4. Đặt deadline tổng; không để mỗi lần retry/fallback kéo dài quá SLA.
5. Giới hạn số lần thử, dùng backoff và circuit breaker.
6. Ghi model thực tế đã xử lý request để phân tích chất lượng và chi phí.

Một fallback model nhanh hơn có thể có chất lượng thấp hơn. Với tác vụ có rủi ro cao, có thể trả trạng thái tạm thời không khả dụng hoặc chuyển human review thay vì âm thầm hạ chất lượng.

## 11. Throughput, concurrency và queueing

Model có latency thấp khi chỉ có một request chưa chắc hoạt động tốt khi tải tăng. Khi nhiều request đến cùng lúc, provider có thể giới hạn concurrency, trả rate limit hoặc đưa request vào hàng đợi.

Theo dõi:

- Request per second (RPS) và số request đang chạy.
- Queue depth và queue wait time.
- Provider rate limit, quota và tỷ lệ HTTP 429.
- Connection pool, timeout và lỗi mạng.
- Throughput theo model, số token input/output và chi phí.
- p50/p95/p99 ở từng mức concurrency.

Giới hạn concurrency theo model/provider và đặt hàng đợi có kích thước tối đa. Khi quá tải, trả trạng thái có thể thử lại hoặc giảm tải có kiểm soát thay vì để hàng đợi tăng vô hạn.

## 12. Streaming cải thiện cảm nhận nhưng không thay thế SLA hoàn tất

Streaming có thể hiển thị phần nội dung đầu tiên sớm hơn, giảm thời gian người dùng nhìn màn hình trống. Tuy nhiên, nó không đảm bảo model hoàn tất nhanh hơn. Cần phân biệt:

- TTFT: thời gian đến chunk đầu tiên.
- Inter-chunk latency: khoảng cách giữa các chunk.
- Total generation time: thời gian đến khi hoàn tất.
- End-to-end time: thời gian đến khi ứng dụng xác thực và sử dụng được kết quả.

Với use case chỉ cần câu trả lời cuối đã qua moderation hoặc structured validation, người dùng có thể phải chờ đến khi luồng hoàn tất. Nếu hiển thị dần, cần thiết kế rõ nội dung nào là bản nháp và nội dung nào đã được kiểm tra.

## 13. Tối ưu prompt và context trước khi đổi model

Đổi sang model nhanh hơn không phải biện pháp duy nhất. Có thể giảm latency và chi phí bằng cách:

- Loại message lịch sử trùng hoặc không còn liên quan.
- Rút gọn system instruction nhưng vẫn giữ các quy tắc cần thiết.
- Giảm top-k retrieval, loại đoạn trùng và dùng reranker phù hợp.
- Chỉ gửi trường dữ liệu cần thiết thay vì serialize toàn bộ entity.
- Giảm số tool definitions và chỉ cung cấp tool cần cho tác vụ.
- Giới hạn output theo hợp đồng đầu ra.
- Dùng cache cho kết quả an toàn để tái sử dụng, với cache key phân vùng theo tenant, model và prompt version.
- Tránh gọi model nhiều lần cho tác vụ có thể giải quyết bằng logic xác định.

Không cắt prompt tùy tiện theo số ký tự vì có thể xóa mất ranh giới hoặc điều kiện quan trọng. Hãy giảm context theo cấu trúc và kiểm tra token budget của model đích.

## 14. Đánh đổi giữa chất lượng, latency và chi phí

Một bảng quyết định giúp làm rõ ưu tiên:

| Ưu tiên chính | Chiến lược | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Latency thấp | Model nhỏ, prompt gọn, streaming, cache | Chất lượng có thể không đạt ngưỡng |
| Chất lượng cao | Model mạnh, context phù hợp, validation | Chi phí và thời gian cao hơn |
| Chi phí thấp | Model tiết kiệm, giới hạn output, cache | Có thể tăng retry hoặc lỗi nghiệp vụ nếu model không đủ năng lực |
| SLA ổn định | Routing, concurrency limit, fallback, circuit breaker | Fallback có thể thay đổi chất lượng |
| Dữ liệu nhạy cảm | Model/provider nội bộ hoặc đã phê duyệt | Có thể ít lựa chọn hơn hoặc cần hạ tầng riêng |

Không tối ưu một chỉ số riêng lẻ. Một model rẻ nhưng tỷ lệ sai cao có thể làm tăng chi phí hỗ trợ và xử lý thủ công. Một model rất nhanh nhưng thường phải gọi lại có thể chậm hơn và đắt hơn khi tính toàn bộ pipeline.

## 15. Theo dõi model thực tế trong production

Ghi nhận metadata theo từng request:

- Task type và route policy version.
- Provider, model/deployment thực tế và region nếu được phép ghi.
- Prompt/template version và options quan trọng.
- Input/output token usage nếu provider cung cấp.
- TTFT, generation duration, end-to-end latency và queue wait.
- Trạng thái validation, moderation, retry và fallback.
- Ước lượng chi phí hoặc chi phí đối soát từ dữ liệu billing.

Không log API key, access token hoặc toàn bộ prompt/response nhạy cảm theo mặc định. Dùng correlation ID và trace để liên kết các bước; tránh dùng model ID kết hợp request ID có cardinality cao làm metric label nếu không cần thiết.

Theo dõi xu hướng theo model/version. Khi provider thay đổi model alias hoặc deployment, chất lượng và latency có thể thay đổi dù code không đổi. Gắn model version hoặc deployment identity vào dashboard giúp phát hiện regression.

## 16. A/B test và triển khai model mới

Trước khi thay model mặc định, có thể chạy shadow evaluation hoặc A/B test:

1. Chọn tập request đại diện và xác định tiêu chí chất lượng/SLA.
2. Chạy model mới trên bản sao dữ liệu được phép hoặc shadow traffic đã khử nhạy cảm.
3. So sánh chất lượng theo rubric, p50/p95, tỷ lệ lỗi, usage và chi phí.
4. Kiểm tra các nhóm ngôn ngữ, tenant, modality và tác vụ riêng.
5. Canary một tỷ lệ nhỏ request đủ điều kiện.
6. Theo dõi cảnh báo và rollback nếu chất lượng hoặc latency vượt ngưỡng.

Không gửi cùng dữ liệu đến provider mới nếu provider đó chưa được phê duyệt cho dữ liệu tương ứng. Shadow mode vẫn là một lần xử lý dữ liệu và có thể phát sinh chi phí.

## 17. Kiểm thử chính sách chọn model

Unit test cho routing policy nên xác minh các điều kiện quan trọng:

1. Tác vụ phân loại chọn model nhanh đã cấu hình.
2. Tác vụ phức tạp chọn model đạt yêu cầu chất lượng.
3. Tác vụ vision/audio chỉ route đến model có capability tương ứng.
4. Request chứa dữ liệu nhạy cảm không route đến provider ngoài allowlist.
5. Provider chậm hoặc rate limit kích hoạt fallback đúng số lần.
6. Request lỗi cấu hình không bị retry/fallback mù quáng.
7. Deadline tổng được giữ khi có retry hoặc fallback.
8. Model thực tế, route và lý do lựa chọn được ghi nhận.

Benchmark test cần chạy trên tập dữ liệu đại diện, với nhiều lần lặp và mức concurrency khác nhau. Với model không tất định, so sánh phân phối chất lượng và tỷ lệ đạt ngưỡng thay vì yêu cầu mọi câu trả lời giống hệt.

## 18. Tự kiểm tra

1. Vì sao model phù hợp với phân loại chưa chắc phù hợp với phân tích nhiều bước?
2. p50, p95 và p99 phản ánh những khía cạnh nào của thời gian đáp ứng?
3. Vì sao cần đo TTFT riêng với thời gian hoàn tất khi dùng streaming?
4. Những biến nào cần được kiểm soát để benchmark model công bằng?
5. Khi nào nên route từ model nhanh sang model chất lượng cao?
6. Vì sao fallback phải tuân theo capability và chính sách dữ liệu giống route chính?
7. Queue wait và concurrency ảnh hưởng throughput như thế nào?
8. Làm thế nào A/B test model mới mà không gửi dữ liệu đến provider chưa được phê duyệt?

Chọn model theo chất lượng và thời gian đáp ứng cần bắt đầu từ yêu cầu của từng tác vụ, đo chất lượng trên dữ liệu đại diện và theo dõi latency theo percentile. Hãy dùng `ChatClient` riêng cho từng model, định tuyến bằng chính sách backend, kiểm soát fallback và concurrency, rồi đánh giá lại thường xuyên khi model hoặc provider thay đổi.
