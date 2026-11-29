# Chính sách lưu trữ dữ liệu và khu vực xử lý của nhà cung cấp

Khi tích hợp mô hình AI vào ứng dụng Spring Boot, dữ liệu gửi qua Spring AI có thể đi qua nhiều hệ thống: ứng dụng, gateway, nhà cung cấp model, dịch vụ ghi log, kho file, vector store và các bên xử lý phụ. Vì vậy, bảo mật không chỉ là bảo vệ API key. Ứng dụng cần biết dữ liệu nào được gửi đi, được xử lý ở khu vực nào, được lưu trong bao lâu, có được dùng để cải thiện model hay không và cách yêu cầu xóa dữ liệu.

Spring AI cung cấp abstraction để gọi model và xử lý nội dung, nhưng không tự quyết định chính sách lưu trữ hoặc nơi provider chạy inference. Những điều này phụ thuộc hợp đồng, cấu hình tài khoản, model, endpoint, khu vực triển khai và chính sách hiện hành của từng nhà cung cấp. Ứng dụng phải chọn provider/region phù hợp, giảm dữ liệu gửi đi và xác minh các cam kết bằng tài liệu chính thức cùng điều khoản áp dụng.

## 1. Phân biệt lưu trữ, xử lý và vị trí dữ liệu

Các thuật ngữ thường được dùng gần nhau nhưng có ý nghĩa khác nhau:

- **Data residency:** nơi dữ liệu được lưu trữ, ví dụ object storage, database, bản sao lưu hoặc log.
- **Data localization:** yêu cầu dữ liệu thuộc một phạm vi pháp lý hoặc tổ chức phải được giữ trong một lãnh thổ/khu vực nhất định.
- **Processing region:** khu vực mà request được xử lý, ví dụ nơi model inference chạy hoặc nơi dịch vụ giải mã file.
- **Data transfer:** dữ liệu được truyền qua mạng hoặc được truy cập từ một khu vực khác, kể cả bởi nhân viên hỗ trợ hoặc subprocessor.

Một provider có thể lưu dữ liệu tại một khu vực nhưng xử lý inference tại khu vực khác. Một endpoint có tên region cũng chưa đủ để chứng minh mọi bản sao, telemetry, support access hoặc backup đều nằm trong khu vực đó.

Khi đánh giá cam kết “dữ liệu ở trong khu vực”, hãy xác định rõ phạm vi: dữ liệu nào, trạng thái nào (in transit, in use, at rest), dịch vụ nào, loại tài khoản nào và ngoại lệ nào.

## 2. Nhận diện toàn bộ dữ liệu đi qua hệ thống AI

Không chỉ prompt và câu trả lời mới là dữ liệu cần bảo vệ. Một luồng Spring AI có thể chứa:

| Loại dữ liệu | Ví dụ | Nơi có thể xuất hiện |
|---|---|---|
| Prompt | system/user message, lịch sử hội thoại | Provider request, application log |
| Model response | văn bản, JSON, refusal | Provider response, database, cache |
| File đa phương thức | ảnh, audio, video hoặc tài liệu | Object storage, upload service, provider |
| Embedding | vector và nội dung dùng để tạo vector | Embedding provider, vector database |
| Tool call | tên công cụ, arguments, tool result | Provider conversation, backend service, audit |
| Metadata | model ID, token usage, request ID, timestamp | Telemetry, billing, provider logs |
| Dữ liệu định danh | user ID, tenant ID, email, account number | Prompt, tool arguments, application logs |
| Dữ liệu vận hành | IP, user agent, trace, lỗi HTTP | Gateway, monitoring, provider security logs |

Một prompt có thể chứa dữ liệu cá nhân hoặc bí mật dù người dùng không tải file. Tool result từ database cũng có thể đưa thông tin nội bộ ra khỏi hệ thống nếu được gửi trở lại model. Embedding không thể được coi là vô danh chỉ vì nó không còn là văn bản gốc; vector vẫn có thể liên kết với tài liệu hoặc cá nhân thông qua metadata và khả năng truy xuất.

Hãy lập data inventory theo từng use case. Với mỗi trường dữ liệu, ghi mục đích, nguồn, mức nhạy cảm, nơi truyền đến, nơi lưu, thời hạn và chủ sở hữu.

## 3. Hiểu vòng đời của một request AI

Một request có thể đi qua nhiều chặng trước khi bị xóa:

~~~mermaid
flowchart TD
    U[Người dùng / ứng dụng] --> A[Spring Boot và Spring AI]
    A --> G[Gateway / proxy]
    G --> P[Provider API và model inference]
    P --> R[Response về ứng dụng]
    R --> D[Database / cache / object storage]
    A --> O[Logs / traces / metrics]
    P --> L[Provider operational logs]
    D --> B[Backup / archive]
    P --> S[Subprocessor nếu có]
~~~

Ở mỗi chặng, hãy trả lời:

1. Dữ liệu nào được truyền hoặc tạo ra?
2. Ai kiểm soát hệ thống đó?
3. Dữ liệu được xử lý và lưu ở khu vực nào?
4. Mục đích xử lý là cung cấp dịch vụ, chống lạm dụng, đo lường hay cải thiện model?
5. Có thể cấu hình retention, xóa hoặc giới hạn truy cập không?
6. Bản sao, backup và bản xuất có tuân theo cùng chính sách không?

Chính sách của provider chỉ bao phủ phần dịch vụ do provider kiểm soát. Nó không tự động áp dụng cho log của ứng dụng, APM, vector store, object storage hoặc công cụ hỗ trợ khách hàng của tổ chức.

## 4. Phân biệt retention và việc dùng dữ liệu để huấn luyện

Hai câu hỏi này cần được xác minh riêng:

- **Retention:** provider có giữ request, response hoặc metadata sau khi xử lý không, và giữ trong bao lâu?
- **Training/improvement:** provider có dùng dữ liệu đó để huấn luyện, tinh chỉnh hoặc cải thiện model/dịch vụ không?

Tắt việc dùng dữ liệu để huấn luyện không đồng nghĩa với việc request bị xóa ngay sau inference. Provider vẫn có thể lưu một số dữ liệu trong thời gian nhất định để vận hành, bảo mật, chống lạm dụng, điều tra sự cố hoặc đáp ứng nghĩa vụ pháp lý theo điều khoản áp dụng.

Ngược lại, chính sách retention ngắn hoặc zero-retention không tự chứng minh rằng dữ liệu không được dùng cho mọi mục đích khác. Cần đọc riêng điều khoản về training, product improvement, abuse monitoring, service logs và các ngoại lệ.

Không suy ra một cam kết chung từ tên gói dịch vụ, tên model hoặc một tùy chọn trong dashboard. Hãy xác minh:

- Chính sách áp dụng cho tài khoản API hay sản phẩm người dùng cuối.
- Phạm vi project, organization, endpoint và model.
- Cấu hình có cần được bật hoặc phê duyệt riêng không.
- Loại dữ liệu nào nằm ngoài phạm vi zero-retention.
- Metadata, abuse/security logs, file, batch, fine-tuning và tool data có cùng chính sách không.
- Thời hạn xóa sau khi đóng tài khoản hoặc chấm dứt hợp đồng.

Nếu provider công bố chính sách thay đổi theo thời gian, hãy lưu ngày kiểm tra, phiên bản điều khoản và bằng chứng phê duyệt trong hồ sơ vendor của tổ chức.

## 5. Những nơi có thể lưu dữ liệu và bản sao

Khi đánh giá retention, đừng chỉ hỏi “provider giữ prompt bao lâu?”. Hãy tách các loại lưu trữ:

| Nơi lưu | Câu hỏi cần xác minh |
|---|---|
| Request/response processing | Dữ liệu có được lưu sau khi xử lý hay chỉ tồn tại trong bộ nhớ tạm? |
| Abuse/security monitoring | Nội dung hoặc metadata nào có thể được giữ để điều tra lạm dụng? |
| Application logs | Ứng dụng có ghi prompt, response, tool arguments hoặc file URL không? |
| Provider logs/telemetry | Request ID, usage, IP, latency và lỗi được giữ bao lâu? |
| File/object storage | Bản gốc, file chuyển đổi và bản tạm được xóa theo lifecycle nào? |
| Cache | Prompt, response, embedding hoặc kết quả tool có được cache không? |
| Vector database | Vector, metadata và tài liệu nguồn có cùng retention không? |
| Backup/archive | Bản sao lưu được giữ bao lâu và xóa theo lịch nào? |
| Support/incident records | Nhân viên hỗ trợ có thể truy cập nội dung hay bản trích xuất không? |

“Xóa” cũng cần được định nghĩa. Một record có thể bị xóa khỏi ứng dụng ngay nhưng còn trong backup cho đến khi hết chu kỳ lưu. Một request có thể không được giữ làm nội dung nhưng metadata vận hành vẫn còn. Hãy ghi rõ thời gian xóa khỏi hệ thống chính, thời gian hết hạn backup và ngoại lệ legal hold nếu có.

## 6. Xác minh khu vực xử lý của provider

Khu vực xử lý có thể phụ thuộc vào endpoint, model, loại workload và cấu hình tài khoản. Khi đánh giá một provider, cần xác minh ít nhất:

1. Khu vực của API endpoint mà ứng dụng gọi.
2. Khu vực model inference thực sự chạy.
3. Khu vực lưu request/response, file và telemetry.
4. Khu vực backup, disaster recovery và failover.
5. Khu vực mà subprocessor hoặc support personnel có thể truy cập.
6. Các trường hợp provider có thể chuyển request sang khu vực khác.

Không dựa duy nhất vào hostname hoặc tên region trong URL. Endpoint khu vực có thể kiểm soát routing chính nhưng không tự chứng minh vị trí của mọi dịch vụ phụ trợ. Cần đối chiếu tài liệu chính thức, hợp đồng, DPA, danh sách subprocessor và câu trả lời bằng văn bản từ provider khi yêu cầu nghiêm ngặt.

Hãy hỏi provider về cả dữ liệu lúc truyền, lúc xử lý và lúc lưu. Nếu có yêu cầu không chuyển dữ liệu khỏi một lãnh thổ, cần xác minh cả failover, support access, log và backup thay vì chỉ chọn endpoint gần khu vực đó.

## 7. Khu vực của provider và khu vực của ứng dụng phải khớp

Chọn endpoint provider đúng khu vực chỉ là một phần. Ứng dụng cũng cần xem xét:

- Spring Boot chạy ở region nào.
- Gateway, load balancer và API management có chuyển tiếp qua khu vực khác không.
- Database, object storage và vector store đặt ở đâu.
- Embedding model có chạy cùng vùng với vector database không.
- Log, trace, APM và alert có gửi sang dịch vụ tập trung ở vùng khác không.
- Backup và disaster recovery có sao chép xuyên biên giới không.
- Tool callback có gọi hệ thống nội bộ ở region khác không.

Một pipeline RAG có thể giữ tài liệu trong database tại khu vực được phép nhưng gửi đoạn trích sang model ở khu vực khác. Tương tự, ứng dụng có thể gọi model đúng vùng nhưng ghi prompt vào log tập trung ở nơi khác. Hãy vẽ data flow end-to-end thay vì chỉ kiểm tra một endpoint.

## 8. Chính sách dữ liệu trong ứng dụng Spring AI

Spring AI không có một thuộc tính chung để áp đặt retention hoặc data residency cho tất cả provider. ChatModel, ChatClient, EmbeddingModel và các abstraction khác giúp chuẩn hóa cách gọi; chính sách về region và lưu trữ vẫn thuộc cấu hình provider và kiến trúc ứng dụng.

Một cách tổ chức là tạo policy ở tầng use case:

~~~java
public enum DataClassification {
    PUBLIC,
    INTERNAL,
    CONFIDENTIAL,
    RESTRICTED
}

public enum ProcessingRegion {
    VN,
    APAC,
    EU,
    US
}

public record AiDataPolicy(
    DataClassification classification,
    ProcessingRegion requiredRegion,
    boolean allowExternalProvider,
    boolean allowCrossRegionFallback,
    boolean allowPromptLogging
) {
}
~~~

Đây là kiểu dữ liệu do ứng dụng định nghĩa, không phải API chuẩn của Spring AI. Policy nên được quyết định từ use case, tenant và data classification đã được xác thực. Không để model hoặc request body tự khai báo rằng dữ liệu là PUBLIC để bỏ qua kiểm soát.

Ví dụ, một yêu cầu chứa dữ liệu restricted có thể không được gửi đến provider bên ngoài. Một yêu cầu confidential chỉ được route đến endpoint đã được tổ chức phê duyệt. Quyết định này nên xảy ra trước khi tạo prompt và gọi model.

## 9. Route đến ChatClient theo region đã được phê duyệt

Nếu ứng dụng có nhiều ChatClient được cấu hình cho các provider hoặc khu vực khác nhau, có thể chọn client từ registry dựa trên policy. Mỗi client phải được cấu hình bằng endpoint, credential và model tương ứng theo tài liệu provider.

~~~java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class RegionChatClientRegistry {

    private final Map<ProcessingRegion, ChatClient> clients;

    public RegionChatClientRegistry(
            @Qualifier("regionClients") Map<ProcessingRegion, ChatClient> clients) {
        this.clients = Map.copyOf(clients);
    }

    public ChatClient requireClient(ProcessingRegion region) {
        ChatClient client = clients.get(region);
        if (client == null) {
            throw new IllegalStateException(
                "No approved AI client for region: " + region);
        }
        return client;
    }
}
~~~

Tạo map có key là enum tường minh bằng một bean cấu hình riêng. Spring tự tổng hợp map bean theo tên thường dùng key kiểu String; vì vậy không nên kỳ vọng constructor tự nhận map có key ProcessingRegion nếu chưa khai báo bean đó:

~~~java
import java.util.Map;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RegionChatClientConfiguration {

    @Bean("regionClients")
    Map<ProcessingRegion, ChatClient> regionClients(
            @Qualifier("vnChatClient") ChatClient vnClient,
            @Qualifier("euChatClient") ChatClient euClient) {
        return Map.of(
            ProcessingRegion.VN, vnClient,
            ProcessingRegion.EU, euClient
        );
    }
}
~~~

Khi khai báo bean, cần đặt qualifier hoặc tên bean rõ ràng để tránh inject nhầm nhiều ChatClient. Cách tạo ChatClient phụ thuộc ChatModel và starter của provider đang dùng; ví dụ khái niệm:

~~~java
@Bean("euChatClient")
ChatClient euChatClient(@Qualifier("euChatModel") ChatModel model) {
    return ChatClient.builder(model).build();
}
~~~

Không coi tên bean euChatClient là bằng chứng endpoint thực sự nằm ở EU. Hãy cấu hình model bằng endpoint region-specific theo tài liệu provider và xác minh bằng audit/configuration. Ví dụ này chỉ minh họa cách tách client ở tầng ứng dụng.

## 10. Fail closed khi không có region phù hợp

Nếu policy yêu cầu một khu vực cụ thể nhưng client khu vực đó không khả dụng, ứng dụng không nên âm thầm chuyển sang client mặc định ở khu vực khác. Đây là lỗi có thể làm vi phạm chính sách dữ liệu dù request vẫn thành công về mặt kỹ thuật.

Quy tắc routing nên là:

1. Xác định classification và region từ policy đáng tin cậy.
2. Chọn đúng client đã được phê duyệt cho region đó.
3. Nếu không có client hoặc endpoint không sẵn sàng, từ chối hoặc đưa request vào queue.
4. Chỉ failover sang region khác khi policy và hợp đồng cho phép rõ ràng.
5. Ghi nhận quyết định routing và lý do fallback mà không ghi nội dung nhạy cảm.

Failover xuyên vùng là một quyết định về dữ liệu và pháp lý, không chỉ là quyết định availability. Nếu có fallback, cần xác định trước vùng đích, loại dữ liệu được phép, điều kiện kích hoạt và cách thông báo/ghi audit.

## 11. Giảm dữ liệu trước khi gửi provider

Biện pháp hiệu quả nhất để giảm rủi ro retention là không gửi dữ liệu không cần thiết:

- Chỉ đưa vào prompt các trường cần để trả lời use case.
- Redact email, số điện thoại, số tài khoản và định danh trực tiếp khi không cần.
- Pseudonymize ID bằng mã nội bộ nếu model không cần biết danh tính thật.
- Giới hạn lịch sử hội thoại và số đoạn RAG được đưa vào context.
- Không đưa toàn bộ database record hoặc tool result vào prompt.
- Loại bỏ metadata file không cần thiết trước khi upload.
- Dùng dữ liệu tổng hợp hoặc đã ẩn danh trong môi trường thử nghiệm.
- Tách thông tin xác định danh tính khỏi nội dung model xử lý khi kiến trúc cho phép.

Pseudonymization không giống anonymization. Nếu tổ chức vẫn có bảng ánh xạ để khôi phục danh tính, dữ liệu vẫn có thể là dữ liệu cá nhân theo chính sách áp dụng. Redaction cũng phải được thực hiện trước khi gửi provider; xóa khỏi log sau đó không thu hồi được dữ liệu đã truyền đi.

## 12. Kiểm soát logging, tracing và observability

Không bật log toàn bộ prompt/response ở production chỉ để debug. Thay vào đó, ưu tiên metadata vận hành:

| Nên ghi khi phù hợp | Tránh ghi mặc định |
|---|---|
| Correlation ID nội bộ | Toàn bộ prompt và response |
| Provider/model ID | API key, bearer token, header xác thực |
| Region/client route đã chọn | File URL có chữ ký hoặc credential |
| Latency, status và retry count | Raw audio/image/document payload |
| Token usage nếu cần cho billing | Tool arguments/result chứa dữ liệu khách hàng |
| Mã lỗi đã chuẩn hóa | Stack trace hoặc nội dung nhạy cảm trong event client |

Nếu cần ghi nội dung để điều tra, phải có mục đích rõ ràng, quyền truy cập hạn chế, thời hạn lưu ngắn và cơ chế redaction. Kiểm tra cả log của HTTP client, gateway, APM agent và exception handler; tắt log nội dung ở một lớp không có nghĩa các lớp khác cũng không ghi.

## 13. Embedding, RAG và vector database cũng nằm trong phạm vi

Một kiến trúc RAG có ít nhất ba loại dữ liệu cần quản lý:

1. Tài liệu gốc và bản chunk.
2. Embedding vector được tạo từ nội dung.
3. Metadata liên kết vector với tenant, nguồn và quyền truy cập.

Nếu dùng embedding provider bên ngoài, nội dung chunk được gửi ra provider giống như prompt. Nếu vector database nằm ở region khác, truy vấn và kết quả truy xuất có thể tạo thêm một luồng chuyển dữ liệu. Khi xóa tài liệu gốc, cần xóa hoặc đánh dấu hết hiệu lực cả chunk, vector, cache và bản sao liên quan.

Không dùng chung index giữa các tenant nếu thiếu bộ lọc quyền đáng tin cậy. Metadata tenant do model sinh hoặc do client không xác thực gửi lên không được dùng làm ranh giới phân quyền.

## 14. Hợp đồng, DPA và subprocessor

Trước khi đưa dữ liệu thật vào provider, bộ phận phụ trách cần xem xét tài liệu và điều khoản phù hợp:

- Terms of Service hoặc hợp đồng dịch vụ API.
- Data Processing Addendum (DPA) và vai trò controller/processor.
- Chính sách retention, deletion và backup.
- Điều khoản sử dụng dữ liệu để training/product improvement.
- Danh sách subprocessor và cơ chế thông báo thay đổi.
- Khu vực xử lý, transfer mechanism và quyền truy cập support.
- Quy trình thông báo sự cố, hỗ trợ yêu cầu của chủ thể dữ liệu và chấm dứt dịch vụ.
- Cam kết bảo mật, mã hóa, kiểm soát truy cập và audit.

Tài liệu marketing hoặc trang mô tả tính năng không thay thế điều khoản hợp đồng. Nếu một yêu cầu về vị trí dữ liệu là bắt buộc, cần có bằng chứng phù hợp với gói dịch vụ và cấu hình thực tế, đồng thời nhờ bộ phận pháp lý/bảo mật đánh giá nghĩa vụ áp dụng cho tổ chức.

## 15. Quản lý retention ở phía ứng dụng

Ngay cả khi provider có chính sách retention phù hợp, ứng dụng vẫn cần lịch lưu trữ riêng:

| Dữ liệu | Chính sách cần định nghĩa |
|---|---|
| Conversation history | Mục đích lưu, thời hạn, quyền xem và xóa |
| Prompt/response cache | TTL, key isolation và điều kiện invalidation |
| Uploaded files | Thời hạn lưu bản gốc, file tạm và file dẫn xuất |
| Transcript | Quan hệ với audio gốc và chính sách xóa đồng bộ |
| Embeddings/chunks | Xóa theo tài liệu, tenant và index |
| Logs/traces | Redaction, retention và quyền truy cập |
| Backups | Chu kỳ, thời gian hết hạn và quy trình restore |
| Audit records | Trường tối thiểu cần lưu và nghĩa vụ retention |

Thiết kế một quy trình xóa theo định danh tài nguyên để có thể lần theo các bản sao. Xóa một conversation row không đủ nếu prompt đã được ghi vào cache, trace hoặc kho analytics. Khi không thể xóa ngay backup bất biến, phải ghi rõ thời hạn hết hạn và bảo đảm dữ liệu không được phục hồi vào hệ thống hoạt động mà không áp dụng lại yêu cầu xóa.

## 16. Kiểm tra chính sách trước khi phát hành

Một checklist đánh giá provider và hệ thống:

- [ ] Đã phân loại dữ liệu theo từng use case.
- [ ] Đã lập sơ đồ data flow từ client đến model, storage, logs và subprocessor.
- [ ] Đã xác minh retention của prompt, response, file và metadata.
- [ ] Đã xác minh việc sử dụng dữ liệu cho training/product improvement riêng biệt.
- [ ] Đã xác minh inference region, storage region, backup region và support access.
- [ ] Đã kiểm tra phạm vi endpoint/model/account và các ngoại lệ của cam kết.
- [ ] Đã xác minh DPA, subprocessor và transfer mechanism phù hợp.
- [ ] Đã cấu hình client theo region được phê duyệt.
- [ ] Đã kiểm thử fail-closed và không fallback xuyên vùng ngoài policy.
- [ ] Đã rà soát prompt logging, traces, cache, vector store và file storage.
- [ ] Đã kiểm thử quy trình retention, deletion và quyền truy cập theo tenant.
- [ ] Đã lưu bằng chứng, ngày kiểm tra và người phê duyệt.

## 17. Kiểm thử routing và không rò dữ liệu qua vùng khác

Không nên chỉ kiểm thử rằng service trả về kết quả. Cần kiểm tra quyết định chính sách:

1. Dữ liệu public được route theo policy tương ứng.
2. Dữ liệu confidential chỉ dùng client/endpoint được duyệt.
3. Dữ liệu restricted bị chặn nếu policy không cho phép external provider.
4. Thiếu client ở region bắt buộc phải fail closed.
5. Provider client không được tự fallback sang endpoint không được duyệt.
6. Log và trace không chứa prompt hoặc secret ngoài chính sách.
7. Xóa tài nguyên làm sạch conversation, file, cache và vector liên quan theo quy trình.

Có thể dùng mock registry để unit test routing. Integration test cần xác minh endpoint thực tế trong cấu hình triển khai và bằng chứng audit của provider. Không gửi dữ liệu nhạy cảm chỉ để kiểm tra vị trí; dùng dữ liệu canary không nhạy cảm và quy trình được phê duyệt.

## 18. Theo dõi thay đổi chính sách của provider

Chính sách retention, region, model availability và subprocessor có thể thay đổi. Một lần đánh giá lúc tích hợp không đủ cho toàn bộ vòng đời sản phẩm.

Nên thiết lập quy trình định kỳ:

- Theo dõi thay đổi terms, DPA, privacy/security documentation và subprocessor list.
- Định kỳ xác minh model/endpoint đang dùng vẫn có cùng cam kết.
- Rà soát khi chuyển model, đổi gói dịch vụ, bật batch/fine-tuning hoặc thêm tính năng đa phương thức.
- Lưu phiên bản policy, ngày đánh giá và kết quả phê duyệt.
- Có người chịu trách nhiệm quyết định khi provider thay đổi region hoặc retention.
- Tạm ngừng gửi loại dữ liệu bị ảnh hưởng nếu cam kết cần thiết không còn được đáp ứng.

Không nên mã hóa một giả định về retention hoặc region vào code rồi coi đó là sự thật lâu dài. Code chỉ có thể thực thi routing và giới hạn đã được cấu hình; bằng chứng về cam kết của provider phải được cập nhật ngoài code.

## 19. Quy trình tích hợp có kiểm soát

1. Xác định mục đích xử lý và phân loại dữ liệu đầu vào.
2. Lập data flow cho prompt, response, file, embedding, tool và telemetry.
3. Chọn provider/model/region dựa trên hợp đồng và chính sách đã xác minh.
4. Cấu hình ChatModel, ChatClient và các model khác theo endpoint được phê duyệt.
5. Route theo policy ở tầng ứng dụng và fail closed khi không có đích phù hợp.
6. Minimize/redact dữ liệu trước khi gửi ra ngoài.
7. Cấu hình retention, deletion, cache, logs, vector store và backup ở từng hệ thống.
8. Kiểm thử routing, quyền truy cập, logging và quy trình xóa.
9. Ghi lại bằng chứng phê duyệt và ngày cần rà soát lại.
10. Theo dõi thay đổi provider và đánh giá lại khi kiến trúc hoặc use case thay đổi.

Spring AI chuẩn hóa cách ứng dụng gọi model, nhưng không tự bảo đảm dữ liệu được lưu hoặc xử lý ở một khu vực cụ thể. Muốn đáp ứng yêu cầu bảo mật và residency, cần quản lý toàn bộ vòng đời dữ liệu, xác minh retention/training/region theo hợp đồng và cấu hình thực tế, route request theo policy đã phê duyệt, đồng thời kiểm soát cả storage, logs, embeddings, backups và subprocessor. Chỉ khi các lớp này cùng được quản lý, ứng dụng Spring Boot mới có thể sử dụng AI mà vẫn giữ được khả năng kiểm soát dữ liệu.
