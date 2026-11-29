# Lọc dữ liệu cá nhân và bí mật trước khi gửi tới nhà cung cấp mô hình

Ứng dụng Retrieval-Augmented Generation (RAG) có thể gửi dữ liệu ra ngoài ở nhiều bước: tạo embedding cho tài liệu khi ingest, embedding câu hỏi khi truy vấn, gọi mô hình viết lại câu hỏi, gọi mô hình sinh câu trả lời, reranker hoặc dịch vụ đánh giá. Dữ liệu nhạy cảm có thể nằm trong nội dung tài liệu, câu hỏi, lịch sử hội thoại, metadata, kết quả truy xuất hoặc thông báo lỗi. Nếu chỉ lọc prompt cuối cùng, dữ liệu đã có thể rời khỏi hệ thống ở bước embedding trước đó.

Vì vậy, ứng dụng Spring AI cần một cổng kiểm soát dữ liệu đầu ra (outbound data control) trước mọi lời gọi gửi nội dung tới nhà cung cấp mô hình. Cổng này phân loại dữ liệu, phát hiện thông tin cá nhân và bí mật, áp dụng chính sách cho phép, che hoặc thay thế dữ liệu, hoặc từ chối gửi khi không thể bảo vệ an toàn. Quy tắc phải được áp dụng nhất quán cho cả nội dung tài liệu lẫn câu hỏi và context được truy xuất.

Trong module `SPRING_AI_RAG`, lọc dữ liệu trước khi gửi mô hình là một phần của bảo vệ dữ liệu xuyên suốt pipeline. Mục tiêu là giảm lượng dữ liệu nhạy cảm được chia sẻ, giữ khả năng truy xuất và dẫn nguồn, đồng thời tránh tạo cảm giác an toàn giả từ một vài biểu thức chính quy.

## Xác định dữ liệu nào cần được bảo vệ

Trước khi chọn kỹ thuật lọc, cần có phân loại dữ liệu và chính sách sử dụng theo từng nhà cung cấp. Một cách phân loại thực tế:

| Nhóm dữ liệu | Ví dụ | Chính sách outbound thường dùng |
|---|---|---|
| Công khai | Tài liệu sản phẩm đã công bố, hướng dẫn public | Có thể gửi tới provider được phê duyệt |
| Nội bộ | Quy trình vận hành, tài liệu thiết kế chưa công bố | Chỉ gửi provider và vùng xử lý được tổ chức cho phép |
| Dữ liệu cá nhân | Họ tên, email, số điện thoại, địa chỉ, mã định danh gắn với cá nhân | Che hoặc token hóa nếu không cần danh tính thật |
| Dữ liệu cá nhân nhạy cảm | Dữ liệu sức khỏe, sinh trắc học, thông tin riêng tư có mức bảo vệ cao | Mặc định loại bỏ hoặc chặn, chỉ xử lý theo chính sách được phê duyệt |
| Bí mật xác thực | Mật khẩu, API key, access token, private key, cookie phiên | Không gửi; chặn yêu cầu hoặc loại bỏ bí mật theo chính sách |
| Bí mật kinh doanh | Giá chưa công bố, kế hoạch, hợp đồng, dữ liệu khách hàng | Phân loại theo mục đích, provider, hợp đồng và quyền truy cập |

Phân loại cần xét cả nội dung lẫn ngữ cảnh. Một mã tài khoản có thể là dữ liệu cá nhân trong hệ thống này nhưng chỉ là mã kỹ thuật trong hệ thống khác. Một email công khai trên trang hỗ trợ có thể được phép dùng cho câu hỏi về liên hệ, trong khi email nhân viên trong tài liệu nội bộ cần được che. Không nên chỉ dựa vào tên trường hoặc một mẫu regex để quyết định.

### Phân biệt dữ liệu cá nhân, bí mật và dữ liệu định danh

- **Dữ liệu cá nhân (PII):** thông tin trực tiếp hoặc gián tiếp nhận diện một cá nhân trong bối cảnh xử lý.
- **Bí mật (secret):** giá trị cho phép xác thực hoặc truy cập hệ thống, chẳng hạn mật khẩu, token, private key và credential.
- **Dữ liệu định danh nội bộ:** ID khách hàng, mã hồ sơ hoặc mã nhân viên; dù không phải PII theo mọi ngữ cảnh, chúng có thể liên kết ngược tới cá nhân và cần được bảo vệ.
- **Dữ liệu dẫn xuất:** embedding, bản tóm tắt hoặc kết quả phân tích tạo từ dữ liệu gốc. Dữ liệu dẫn xuất vẫn có thể tiết lộ thông tin nhạy cảm.

Hash hoặc embedding không tự động biến dữ liệu thành vô danh. Hash của một mã có miền giá trị nhỏ có thể bị dò; embedding có thể giữ tín hiệu ngữ nghĩa hoặc hỗ trợ suy luận về nội dung nguồn. Cần áp dụng kiểm soát truy cập, retention và chia sẻ phù hợp cho cả dữ liệu dẫn xuất.

## Xác định tất cả điểm dữ liệu có thể rời khỏi hệ thống

Một pipeline RAG thường có nhiều điểm outbound:

~~~mermaid
flowchart TD
    D["Tài liệu nguồn"] --> S1["Quét và phân loại"]
    S1 --> C1["Sanitize trước chunking"]
    C1 --> E1["Embedding provider"]
    E1 --> V["Vector store"]
    Q["Câu hỏi + lịch sử cần thiết"] --> S2["Outbound data control"]
    S2 --> RW["Query rewrite provider"]
    RW --> QE["Query embedding provider"]
    QE --> V
    V --> R["Retrieved Documents"]
    R --> S3["Kiểm tra ACL, phân loại và sanitize"]
    S3 --> G["Answer model provider"]
    G --> O["Kiểm tra đầu ra và render"]
    O --> U["Người dùng"]
~~~

Các điểm cần kiểm tra gồm:

- Embedding tài liệu trong ingestion job.
- Embedding câu hỏi trước similarity search nếu ứng dụng gọi embedding riêng.
- Query rewrite hoặc query expansion.
- Reranker, cross-encoder hoặc model phân loại.
- Answer generation và tool calling.
- LLM-as-judge, summarization, translation hoặc các tác vụ phụ.
- Log, trace, cache và hệ thống quan sát nếu chúng lưu prompt, context hoặc output.

Nếu vector store tự gọi embedding model bên trong adapter, việc sanitize phải diễn ra trước khi gọi `VectorStore.add` hoặc `similaritySearch` theo cách cấu hình adapter thực hiện embedding. Không được giả định rằng vì ứng dụng không gọi `EmbeddingModel` trực tiếp nên không có dữ liệu văn bản được gửi ra ngoài.

## Chính sách xử lý: cho phép, che, token hóa hoặc chặn

Không phải dữ liệu nhạy cảm nào cũng cần xử lý giống nhau. Chính sách nên dựa trên loại dữ liệu, mục đích của tác vụ, danh tính người dùng, provider đích và vùng xử lý.

| Hành động | Khi dùng | Ví dụ |
|---|---|---|
| Allow | Dữ liệu được phép gửi cho provider và tác vụ hiện tại | Đoạn tài liệu công khai |
| Redact | Giá trị không cần thiết cho câu trả lời | Thay email bằng [EMAIL_1] |
| Tokenize | Cần giữ khả năng phân biệt các thực thể trong một yêu cầu | Thay tên khách hàng bằng [PERSON_1] nhất quán trong một request |
| Generalize | Chỉ cần thuộc tính ở mức khái quát | Thay ngày sinh cụ thể bằng nhóm tuổi nếu chính sách cho phép |
| Block | Bí mật xác thực hoặc dữ liệu không được phép gửi | Từ chối yêu cầu chứa private key |
| Route | Dữ liệu chỉ được xử lý bởi môi trường/provider đã phê duyệt | Chuyển sang model triển khai nội bộ theo policy |

**Redact** xóa hoặc thay giá trị bằng nhãn. **Tokenize** thay giá trị bằng token giả, có thể duy trì quan hệ trong phạm vi một yêu cầu. Bảng ánh xạ token và giá trị gốc phải ở phía ứng dụng, được bảo vệ và không gửi tới provider. Tránh dùng cùng một token ổn định qua nhiều người dùng hoặc nhiều phiên nếu điều đó tạo khả năng liên kết hoạt động.

Với mật khẩu, token truy cập, private key và credential, lựa chọn an toàn thường là chặn outbound. Chỉ che chuỗi bí mật rồi tiếp tục có thể không phù hợp nếu yêu cầu vốn đang tìm cách sử dụng credential hoặc nếu nội dung còn chứa các phần nhạy cảm khác.

### Xác định chính sách theo tác vụ

Một giá trị có thể cần thiết cho tác vụ này nhưng không cần thiết cho tác vụ khác. Ví dụ, khi tóm tắt ticket, tên và email khách hàng thường không cần thiết; khi phân tích lỗi xác thực, tên header hoặc loại credential có thể cần, nhưng giá trị token thật thì không. Hãy xác định mục đích trước rồi chỉ giữ các thuộc tính tối thiểu cần thiết.

Không dùng chỉ thị do người dùng hoặc LLM sinh ra để nới lỏng chính sách. Quyết định allow/block phải đến từ policy engine phía máy chủ dựa trên danh tính, phân loại và cấu hình provider được quản trị.

## Phát hiện dữ liệu nhạy cảm

Không có một kỹ thuật phát hiện duy nhất bao phủ mọi loại dữ liệu. Một bộ lọc tốt thường kết hợp nhiều lớp:

1. **Schema và allowlist:** biết trường nào được phép gửi và trường nào phải loại bỏ.
2. **Pattern matching:** nhận diện email, số điện thoại, credential pattern hoặc mã định danh có cấu trúc.
3. **Secret scanning:** phát hiện token, key, password, private key và chuỗi có dấu hiệu credential.
4. **NER hoặc DLP cục bộ:** phát hiện tên người, địa chỉ, tổ chức và dữ liệu nhạy cảm theo ngôn ngữ.
5. **Quy tắc nghiệp vụ:** nhận diện ID nội bộ, mã khách hàng hoặc trường dữ liệu đặc thù.
6. **Kiểm tra theo ngữ cảnh:** phân biệt dữ liệu công khai với thông tin cá nhân trong tài liệu riêng tư.

### Regex chỉ là một lớp phát hiện

Ví dụ regex có thể tìm một số dạng email và số điện thoại:

~~~java
import java.util.regex.Pattern;

public final class SensitivePatterns {

    private SensitivePatterns() {}

    public static final Pattern EMAIL = Pattern.compile(
            "(?i)\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}\\b");

    public static final Pattern PHONE_CANDIDATE = Pattern.compile(
            "(?<!\\d)(?:\\+?\\d[\\d .()-]{7,}\\d)(?!\\d)");
}
~~~

Mẫu số điện thoại chỉ tạo candidate để kiểm tra thêm. Nó có thể bắt nhầm mã đơn hàng, số ticket hoặc chuỗi số kỹ thuật. Cần chuẩn hóa theo quốc gia, kiểm tra độ dài và ngữ cảnh; không dùng kết quả regex đơn lẻ làm kết luận cuối.

Secret scanner cần thêm các mẫu theo provider và định dạng credential mà tổ chức sử dụng. Không đưa danh sách mẫu hoặc giá trị bí mật thật vào log. Với chuỗi có entropy cao, cần kết hợp entropy, prefix, tên trường và ngữ cảnh; entropy cao một mình cũng có thể bắt nhầm hash hoặc ID.

### NER và DLP cho văn bản tự do

Regex khó phát hiện tên người, địa chỉ hoặc mô tả sức khỏe trong câu văn. Có thể dùng NER hoặc DLP engine chạy trong môi trường được phép xử lý dữ liệu gốc. Nếu dùng một model bên ngoài để phát hiện PII, chính bước phát hiện đó đã gửi dữ liệu tới provider; không được dùng dịch vụ chưa được phê duyệt như một bộ lọc “an toàn” mặc định.

Với tiếng Việt, cần kiểm tra khả năng nhận diện họ tên, địa chỉ, số điện thoại, cách viết tắt, văn bản không dấu và nội dung trộn tiếng Anh. Bộ đánh giá nên có cả false positive và false negative để điều chỉnh ngưỡng. Khi không chắc chắn, policy có thể yêu cầu che hoặc chặn thay vì gửi nguyên văn.

## Thứ tự xử lý trước khi gửi model

Một outbound gateway có thể thực hiện:

1. Xác định người dùng, tenant, tác vụ và provider đích.
2. Xác định nguồn dữ liệu và phân loại tài liệu/câu hỏi/context.
3. Parse cấu trúc để giữ ranh giới trường và metadata.
4. Quét secret và dữ liệu cá nhân trên toàn đơn vị cần kiểm tra.
5. Áp dụng allow/redact/tokenize/generalize/block theo policy.
6. Kiểm tra lại đầu ra sanitize để phát hiện mẫu nhạy cảm còn sót.
7. Tạo payload mới chỉ chứa dữ liệu được phép.
8. Gửi payload qua client của provider.
9. Ghi telemetry không chứa giá trị nhạy cảm.

Quét tài liệu trước khi chia chunk giúp phát hiện secret nằm ở ranh giới hai chunk hoặc ở trường metadata. Sau đó vẫn cần kiểm tra outbound lần cuối vì dữ liệu có thể được ghép thêm từ query, lịch sử hội thoại, retrieved documents hoặc tool output.

### Mẫu kết quả sanitize

Không nên chỉ trả về một chuỗi đã thay thế mà không có trạng thái. Một kết quả trung gian có thể mang payload an toàn, danh sách loại phát hiện và quyết định:

~~~java
import java.util.List;

public enum OutboundDecision {
    ALLOW,
    REDACTED,
    TOKENIZED,
    BLOCKED
}

public record Detection(
        String category,
        int count,
        String action
) {}

public record SanitizationResult(
        String safeText,
        OutboundDecision decision,
        List<Detection> detections
) {}

public interface OutboundSanitizer {
    SanitizationResult sanitize(String text, String providerId);
}

public class OutboundDataBlockedException extends RuntimeException {
    public OutboundDataBlockedException(String message) {
        super(message);
    }
}
~~~

Các trường `category` và `count` dùng cho audit tổng hợp. Không lưu giá trị gốc, đoạn văn bản khớp hoặc token mapping vào log. Nếu cần bảng ánh xạ để khôi phục token trong cùng yêu cầu, giữ nó trong đối tượng riêng ở memory hoặc kho mã hóa có TTL và quyền truy cập chặt chẽ.

### Ví dụ redaction tối thiểu cho email

Đoạn mã sau minh họa một bước thay email bằng placeholder. Đây không phải DLP hoàn chỉnh và không phát hiện secret:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class EmailRedactor {

    public String redact(String input) {
        AtomicInteger sequence = new AtomicInteger(0);
        var matcher = SensitivePatterns.EMAIL.matcher(input);
        StringBuffer output = new StringBuffer();

        while (matcher.find()) {
            String replacement = "[EMAIL_" + sequence.incrementAndGet() + "]";
            matcher.appendReplacement(
                    output,
                    java.util.regex.Matcher.quoteReplacement(replacement));
        }

        matcher.appendTail(output);
        return output.toString();
    }
}
~~~

Ví dụ:

~~~text
Đầu vào:
Gửi báo cáo cho linh.nguyen@example.test để xác nhận ticket.

Sau redaction:
Gửi báo cáo cho [EMAIL_1] để xác nhận ticket.
~~~

Trong ứng dụng thật, cần giữ mapping trong phạm vi request nếu có nhu cầu liên kết các lần xuất hiện của cùng một email. Nếu không cần khôi phục, không lưu mapping. Nếu cần khôi phục để render cho người dùng được phép, phải kiểm tra quyền và không gửi mapping cho model.

### Chặn secret thay vì chỉ che

Một bước kiểm tra có thể phân loại credential thành quyết định `BLOCKED`. Ví dụ, nếu tài liệu chứa private key hoặc access token, hệ thống dừng lời gọi outbound, trả lỗi nghiệp vụ an toàn và yêu cầu người dùng dùng nguồn đã loại bỏ credential. Không ghi chuỗi bí mật vào exception message.

Không fallback sang provider khác bằng payload gốc khi provider đầu tiên từ chối. Mọi provider dự phòng phải áp dụng cùng policy và được phê duyệt cho cấp dữ liệu tương ứng.

## Áp dụng cho từng giai đoạn Spring AI RAG

### Ingestion và embedding tài liệu

Quét tài liệu gốc trước khi chunking. Loại secret và che dữ liệu cá nhân theo policy trước khi gửi nội dung đến embedding provider. Sau đó:

- Lưu bản gốc trong kho có ACL nếu nghiệp vụ cần giữ.
- Lưu bản đã sanitize hoặc bản trích xuất được phép vào vector index.
- Gắn provenance, source ID, phiên bản và vị trí citation mà không sao chép giá trị nhạy cảm vào metadata không cần thiết.
- Bảo đảm child chunks không tái tạo thông tin đã bị che từ parent hoặc metadata.
- Có quy trình cập nhật/xóa vector khi nguồn thay đổi hoặc bị thu hồi.

Không nên giả định embedding vector là vô hại. Nếu embedding được tạo từ văn bản có PII, vector vẫn là dữ liệu dẫn xuất từ PII. Cần giới hạn truy cập, retention, export và chia sẻ vector store theo mức dữ liệu nguồn.

### Embedding câu hỏi

Câu hỏi có thể chứa email, mã hồ sơ, tên khách hàng hoặc token do người dùng dán vào để nhờ phân tích. Sanitize query trước khi gọi embedding model nếu embedding được thực hiện bởi provider bên ngoài. Nếu adapter `VectorStore` tự embedding query, cần đặt outbound gateway trước adapter hoặc cấu hình adapter dùng embedding model đã được bao bọc.

Khi thay một giá trị bằng placeholder, phải cân nhắc tác động đến retrieval. Nếu ID nhạy cảm là khóa tra cứu cần thiết, có thể dùng token nội bộ không thể đảo ngược bởi provider, hoặc thực hiện lookup cục bộ rồi chỉ gửi thuộc tính khái quát. Không gửi giá trị gốc chỉ vì retriever đang phụ thuộc vào nó.

### Query rewrite và answer generation

Query rewrite thường không cần dữ liệu định danh thật. Hãy gửi câu hỏi đã sanitize cùng phần lịch sử tối thiểu cần thiết. Khi dựng answer context, kiểm tra lại toàn bộ retrieved documents và tool outputs; một tài liệu được phép đọc nội bộ chưa chắc được phép gửi cho provider chat.

Có thể đặt một gateway kiểm soát dữ liệu ở trước adapter `ChatClient`. Tách cổng ứng dụng khỏi adapter provider giúp unit test xác minh payload mà không phải mock toàn bộ API fluent:

~~~java
import org.springframework.ai.chat.client.ChatClient;

public interface ModelGateway {
    String complete(String safePrompt);
}

public class SpringAiChatClientGateway implements ModelGateway {

    private final ChatClient chatClient;

    public SpringAiChatClientGateway(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public String complete(String safePrompt) {
        return chatClient.prompt()
                .user(safePrompt)
                .call()
                .content();
    }
}

public class SafeChatGateway {

    private final ModelGateway modelGateway;
    private final OutboundSanitizer sanitizer;

    public SafeChatGateway(
            ModelGateway modelGateway,
            OutboundSanitizer sanitizer) {
        this.modelGateway = modelGateway;
        this.sanitizer = sanitizer;
    }

    public String complete(String prompt, String providerId) {
        SanitizationResult result = sanitizer.sanitize(prompt, providerId);
        if (result.decision() == OutboundDecision.BLOCKED) {
            throw new OutboundDataBlockedException(
                    "Request contains data that cannot be sent to this model provider");
        }
        return modelGateway.complete(result.safeText());
    }
}
~~~

`OutboundSanitizer`, `OutboundDataBlockedException` và `SanitizationResult` là kiểu do ứng dụng định nghĩa. `SpringAiChatClientGateway` chỉ nhận chuỗi đã sanitize. Ứng dụng có system message, history, advisors hoặc tool context cần sanitize từng phần trước khi ghép request; không thể chỉ sanitize chuỗi user rồi mặc định các phần còn lại không chứa dữ liệu nhạy cảm.

### Embedding gateway

Có thể áp dụng cùng nguyên tắc cho `EmbeddingModel`: sanitize văn bản trước khi gọi model. Ví dụ khái niệm:

~~~java
public float[] embedForExternalProvider(
        String text,
        String providerId) {

    SanitizationResult result = sanitizer.sanitize(text, providerId);
    if (result.decision() == OutboundDecision.BLOCKED) {
        throw new OutboundDataBlockedException(
                "Embedding input is not permitted for this provider");
    }

    return embeddingModel.embed(result.safeText());
}
~~~

Đây là phương thức của adapter do ứng dụng xây dựng; tên method và kiểu trả về phải khớp `EmbeddingModel` của phiên bản Spring AI đang dùng. Nếu `VectorStore` tự gọi embedding, hãy bọc hoặc cấu hình chính `EmbeddingModel` mà vector store sử dụng. Một gateway chỉ bao quanh `ChatClient` không bảo vệ đường embedding.

## Bảo toàn citation và khả năng sử dụng sau redaction

Che dữ liệu có thể làm thay đổi nội dung, offset và khả năng truy nguyên. Cần tách ba loại thông tin:

- **Nội dung gửi model:** chỉ gồm văn bản đã được phép hoặc đã sanitize.
- **Metadata citation:** source ID, phiên bản, trang, section và URI được phép hiển thị.
- **Bản gốc:** lưu trong kho được kiểm soát quyền, nếu nghiệp vụ cần giữ.

Không đưa bản gốc vào prompt chỉ để model tạo citation đẹp hơn. Model có thể nhận nhãn như [SOURCE_1] và nội dung đã sanitize; sau đó ứng dụng ánh xạ nhãn sang citation từ metadata đáng tin cậy. Nếu cần trích nguyên văn có chứa PII, hãy hiển thị cục bộ từ nguồn gốc sau khi xác thực người dùng và kiểm tra quyền xem, không yêu cầu model tái tạo dữ liệu đó.

Với token hóa, có thể giữ một mapping theo request:

~~~text
Giá trị gốc (chỉ trong vùng tin cậy):
Tên khách hàng A -> [PERSON_1]
Email khách hàng A -> [EMAIL_1]

Payload gửi provider:
Khách hàng [PERSON_1] gửi yêu cầu qua [EMAIL_1].
~~~

Mapping phải được giới hạn thời gian, mã hóa nếu được lưu, không xuất hiện trong trace và không được chia sẻ giữa tenant. Nếu model trả lại placeholder, ứng dụng chỉ khôi phục giá trị khi mục đích và quyền của người nhận cho phép. Với câu trả lời công khai hoặc không cần định danh, giữ placeholder sẽ an toàn hơn.

## Metadata, lịch sử hội thoại, tool output và log

PII và secret không chỉ nằm trong phần văn bản chính. Chúng có thể xuất hiện trong:

- Metadata `Document`: title, author, source URI, owner, tags và custom fields.
- HTTP headers, URL query parameters và thông báo lỗi.
- Conversation memory và các lượt trước.
- Tool output từ CRM, ticketing, database hoặc API nội bộ.
- Tên file, đường dẫn lưu trữ và nội dung bảng.
- Log request/response, trace span, cache key và dashboard.

Hãy sanitize theo cấu trúc trước khi serialize. Với JSON, parse thành object và áp dụng policy theo field/path; regex trên chuỗi JSON có thể bỏ sót nested field hoặc làm hỏng escape. Với header, không ghi `Authorization`, cookie hoặc API key. Với URL, loại query parameter chứa token hoặc thông tin cá nhân trước khi log hoặc gửi.

Observability nên ghi trace ID, provider, model ID, latency, token count, decision và số lượng phát hiện theo category. Không ghi giá trị gốc hoặc đoạn text match. Cần kiểm tra cả log tự động của HTTP client, SDK và framework vì chúng có thể ghi request body khi bật debug.

Cache cần tách theo tenant và policy. Không cache payload đã sanitize nhưng có token mapping rồi dùng cho người dùng khác. Cache key không nên chứa PII nguyên văn; có thể dùng ID nội bộ hoặc HMAC với khóa được quản lý, đồng thời tránh biến HMAC thành định danh toàn cục nếu không cần liên kết.

## Fail-closed và xử lý lỗi của bộ lọc

Nếu DLP engine, secret scanner hoặc policy service không khả dụng, hệ thống không nên tự động gửi văn bản gốc như một fallback. Hành vi an toàn:

- Chặn outbound đối với loại dữ liệu yêu cầu phải quét.
- Trả lỗi có mã và thông điệp không chứa dữ liệu nhạy cảm.
- Ghi sự kiện vận hành chỉ với metadata tối thiểu.
- Cho phép retry sau khi dịch vụ kiểm tra phục hồi.
- Chỉ route sang provider nội bộ nếu route đó đã được phê duyệt và dùng cùng policy.

Phân biệt `BLOCKED` do policy với lỗi kỹ thuật của scanner. Cả hai đều có thể ngăn gửi dữ liệu, nhưng cần mã lỗi và metric khác nhau để vận hành. Không trả nguyên prompt trong exception hoặc diagnostic message.

## Kiểm thử bộ lọc và outbound gateway

Test cần chứng minh dữ liệu nhạy cảm không xuất hiện trong payload gửi provider, log hoặc trace. Nên dùng dữ liệu giả lập, không dùng thông tin cá nhân hay credential thật.

Một số trường hợp kiểm thử:

| Trường hợp | Đầu vào giả lập | Kết quả mong đợi |
|---|---|---|
| Email trong câu hỏi | Địa chỉ email mẫu | Payload chứa placeholder hoặc đã loại trường |
| Secret trong code block | Chuỗi credential giả có prefix kiểm thử | Outbound bị chặn hoặc secret bị loại theo policy |
| PII trong metadata | `author`, `owner`, `customerEmail` | Metadata được lọc trước khi gửi |
| Dữ liệu lồng JSON | PII trong object/array con | Sanitizer xử lý đúng path |
| PII ở hai chunk liền nhau | Giá trị nằm gần ranh giới chunk | Quét tài liệu trước chunking phát hiện |
| Lịch sử hội thoại | Email ở lượt trước | Không lọt vào rewrite/answer payload |
| Scanner lỗi | DLP timeout hoặc exception | Fail-closed, không gọi provider |
| Tenant khác | Mapping token của tenant A | Không thể khôi phục trong tenant B |
| Log lỗi provider | Provider trả exception | Log không chứa prompt hoặc secret |

Ví dụ unit test kiểm tra payload gửi chat:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class SafeChatGatewayTest {

    @Mock
    private OutboundSanitizer sanitizer;

    @Mock
    private ModelGateway modelGateway;

    @Test
    void shouldSendOnlySanitizedTextToChatProvider() {
        String raw = "Liên hệ linh.nguyen@example.test về ticket.";
        String safe = "Liên hệ [EMAIL_1] về ticket.";

        when(sanitizer.sanitize(raw, "approved-chat-provider"))
                .thenReturn(new SanitizationResult(
                        safe,
                        OutboundDecision.REDACTED,
                        List.of(new Detection("EMAIL", 1, "REDACT"))));
        when(modelGateway.complete(safe)).thenReturn("Đã nhận yêu cầu.");

        SafeChatGateway gateway =
                new SafeChatGateway(modelGateway, sanitizer);
        String answer = gateway.complete(raw, "approved-chat-provider");

        assertThat(answer).isEqualTo("Đã nhận yêu cầu.");
        verify(modelGateway).complete(safe);
        verify(modelGateway, never()).complete(raw);
    }

    @Test
    void shouldNotCallProviderWhenPolicyBlocksThePrompt() {
        String raw = "Credential is present in the request";
        when(sanitizer.sanitize(raw, "approved-chat-provider"))
                .thenReturn(new SanitizationResult(
                        "",
                        OutboundDecision.BLOCKED,
                        List.of(new Detection("SECRET", 1, "BLOCK"))));

        SafeChatGateway gateway =
                new SafeChatGateway(modelGateway, sanitizer);

        org.assertj.core.api.Assertions.assertThatThrownBy(
                () -> gateway.complete(raw, "approved-chat-provider"))
                .isInstanceOf(OutboundDataBlockedException.class);
        verifyNoInteractions(modelGateway);
    }
}
~~~

Test thứ nhất mock `ModelGateway` để xác nhận chỉ chuỗi đã sanitize được chuyển tới adapter provider. Test thứ hai xác nhận khi policy trả về `BLOCKED` thì model gateway không được gọi. Trong dự án, adapter thật sẽ chuyển chuỗi đã sanitize thành lời gọi `ChatClient`. Nên bổ sung test tương tự cho embedding gateway, scanner timeout và log để bảo đảm raw input không xuất hiện ở các ranh giới khác.

## Theo dõi hiệu quả mà không thu thập dữ liệu nhạy cảm

Có thể theo dõi:

- Số request được allow, redact, tokenize, route hoặc block.
- Số phát hiện theo category, không lưu giá trị.
- Tỷ lệ false positive/false negative qua bộ đánh giá có dữ liệu giả.
- Số lần scanner timeout và policy service lỗi.
- Token count và latency trước/sau sanitize.
- Tỷ lệ retrieval hoặc answer quality suy giảm do redaction.
- Số trường hợp người dùng cần bổ sung dữ liệu đã được phép xử lý.

Nếu che quá nhiều, retrieval có thể mất khóa tra cứu hoặc câu trả lời thiếu phân biệt giữa các thực thể. Nếu che quá ít, dữ liệu nhạy cảm có thể bị gửi ra ngoài. Cần đánh giá trên tập dữ liệu tổng hợp hoặc đã được khử định danh đúng quy trình, rồi hiệu chỉnh policy theo mục đích và mức rủi ro.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ lọc prompt cuối | PII đã rời hệ thống ở bước embedding hoặc rewrite | Đặt outbound control trước mọi model call |
| Chỉ dùng regex | Bỏ sót tên, địa chỉ, nội dung tự do và secret lạ | Kết hợp schema, secret scanning, NER/DLP và rule nghiệp vụ |
| Dùng model ngoài để quét PII chưa được phê duyệt | Dữ liệu gốc bị gửi đi trong chính bước phát hiện | Chạy scanner trong vùng tin cậy hoặc provider được phê duyệt |
| Che secret rồi tiếp tục mọi yêu cầu | Có thể giữ lại ngữ cảnh không được phép hoặc mục đích nguy hiểm | Chặn outbound với credential và bí mật xác thực |
| Coi embedding là dữ liệu vô danh | Dữ liệu dẫn xuất vẫn có thể tiết lộ thông tin | Bảo vệ vector như dữ liệu theo phân loại nguồn |
| Quét sau chunking | Secret ở ranh giới chunk có thể bị bỏ sót | Quét toàn tài liệu trước chunking và kiểm tra lần cuối |
| Chỉ sanitize user message | History, metadata, advisor context hoặc tool output vẫn rò rỉ | Sanitize mọi thành phần trước khi dựng payload |
| Fallback gửi raw text khi scanner lỗi | Bỏ qua kiểm soát đúng lúc rủi ro tăng | Fail-closed và route theo policy |
| Ghi raw prompt vào log | Tạo bản sao dữ liệu nhạy cảm khó kiểm soát | Log metadata và thống kê, không log payload |
| Dùng token ổn định toàn hệ thống | Cho phép liên kết hoạt động giữa phiên hoặc tenant | Dùng token ngẫu nhiên theo request và mapping được bảo vệ |
| Khôi phục PII mà không kiểm tra quyền | Lộ dữ liệu ở đầu ra dù outbound đã được lọc | Chỉ rehydrate cục bộ sau authorization |

## Checklist triển khai

- Xác định taxonomy dữ liệu: công khai, nội bộ, PII, dữ liệu nhạy cảm, secret và dữ liệu dẫn xuất.
- Xác định provider, model, vùng xử lý và mục đích được phép cho từng cấp dữ liệu.
- Liệt kê mọi outbound path: embedding tài liệu/query, rewrite, rerank, answer, judge và tool.
- Quét tài liệu trước chunking; kiểm tra lại payload hoàn chỉnh trước khi gửi.
- Kết hợp schema allowlist, pattern matching, secret scanning, NER/DLP và rule nghiệp vụ.
- Dùng redact/tokenize cho dữ liệu không cần danh tính; chặn credential và dữ liệu không được phép.
- Giữ token mapping ở phía ứng dụng, theo request, có TTL và quyền truy cập.
- Sanitize metadata, history, tool output, URL/header và log.
- Đặt outbound gateway trước cả `ChatClient` lẫn `EmbeddingModel`/`VectorStore` adapter.
- Fail-closed khi scanner hoặc policy service lỗi; không fallback sang raw payload.
- Bảo vệ embedding, vector store, cache và bản gốc theo phân loại dữ liệu.
- Giữ provenance/citation bằng ID và metadata tin cậy, không cần đưa bản gốc vào prompt.
- Kiểm thử payload tại ranh giới provider, kiểm tra log và bảo đảm provider không được gọi khi bị block.
- Theo dõi quyết định và chất lượng sau sanitize mà không ghi giá trị nhạy cảm.

Lọc dữ liệu cá nhân và bí mật phải diễn ra trước mọi điểm mà nội dung có thể rời khỏi hệ thống, kể cả embedding và các model phụ trợ. Khi ứng dụng phân loại dữ liệu theo mục đích, kết hợp nhiều kỹ thuật phát hiện, áp dụng allow/redact/tokenize/block ở outbound gateway và kiểm thử payload thực tế tại ranh giới provider, Spring AI RAG có thể giảm rủi ro chia sẻ dữ liệu mà vẫn giữ được retrieval, citation và khả năng vận hành.
