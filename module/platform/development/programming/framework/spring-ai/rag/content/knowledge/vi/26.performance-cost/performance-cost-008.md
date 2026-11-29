# Đánh đổi mô hình cục bộ với dịch vụ từ xa

Khi xây dựng Retrieval-Augmented Generation (RAG) bằng Spring AI, nhóm phát triển phải quyết định mô hình nào chạy trong hạ tầng do tổ chức kiểm soát và mô hình nào được gọi qua dịch vụ của nhà cung cấp. Mô hình cục bộ (local model) có thể chạy trên máy chủ GPU, máy trạm hoặc cụm Kubernetes riêng. Dịch vụ từ xa (remote model service) được truy cập qua API và thường tính phí theo token, request hoặc mức sử dụng.

Hai lựa chọn tạo ra những đánh đổi khác nhau về chi phí, độ trễ, năng lực xử lý, chất lượng, quyền kiểm soát dữ liệu và công sức vận hành. Không có lựa chọn tối ưu cho mọi pipeline. Một ứng dụng có thể dùng embedding cục bộ nhưng chat model từ xa, hoặc chạy tác vụ thường ngày trên mô hình cục bộ rồi chuyển một số yêu cầu phức tạp tới dịch vụ từ xa khi chính sách dữ liệu cho phép.

Trong module **SPRING_AI_RAG**, quyết định cần được đánh giá trên toàn bộ vòng đời: ingest tài liệu, embedding, retrieval, reranking, sinh câu trả lời, quan sát và bảo trì. Chi phí của một model call chỉ là một phần của tổng chi phí để tạo ra câu trả lời đúng, có bằng chứng và đáp ứng thời gian phục vụ.

## Hai cách triển khai

### Mô hình cục bộ

Mô hình cục bộ được triển khai trong hạ tầng mà tổ chức trực tiếp quản lý hoặc thuê riêng. Ứng dụng gọi một endpoint nội bộ, chẳng hạn dịch vụ inference chạy trên máy GPU hoặc cụm model serving. Tùy cách triển khai, endpoint có thể cung cấp API tương thích OpenAI hoặc một giao thức riêng.

Nhóm phát triển kiểm soát phiên bản model, phần cứng, lịch cập nhật, cấu hình phục vụ, mạng và chính sách lưu dữ liệu. Đổi lại, nhóm phải chịu trách nhiệm cấp phát GPU, theo dõi VRAM, cập nhật runtime, mở rộng capacity, high availability và xử lý sự cố.

### Dịch vụ mô hình từ xa

Dịch vụ từ xa cung cấp model qua API được quản lý. Nhà cung cấp chịu trách nhiệm phần lớn hạ tầng inference, cập nhật runtime và mở rộng capacity. Ứng dụng thường chỉ cấu hình credential, model ID, endpoint, timeout và quota.

Nhóm phát triển có thể tiếp cận model lớn hoặc chuyên biệt mà không cần mua GPU. Đổi lại, request phụ thuộc mạng và dịch vụ bên ngoài; chi phí thường tăng theo mức sử dụng, đồng thời cần đánh giá điều khoản dữ liệu, vùng xử lý, retention, giới hạn tốc độ và thay đổi phiên bản.

### So sánh tổng quan

| Tiêu chí | Mô hình cục bộ | Dịch vụ từ xa |
|---|---|---|
| Chi phí | Phần cứng, GPU/cloud instance, điện, lưu trữ, vận hành và khấu hao | Token, request, model tier, embedding, storage hoặc phí dịch vụ |
| Độ trễ | Có thể thấp nếu ở cùng mạng và đủ capacity; có thể tăng mạnh khi GPU xếp hàng | Có thêm network latency; hiệu năng inference và capacity do provider quản lý |
| Throughput | Bị giới hạn bởi GPU, VRAM, batching và số replica | Có thể co giãn tốt nhưng phụ thuộc quota, rate limit và provider capacity |
| Chất lượng | Phụ thuộc model tải về, quantization và cấu hình serving | Có thể chọn model lớn hoặc model chuyên biệt |
| Dữ liệu | Có thể giữ nội dung trong hạ tầng nội bộ nếu toàn bộ đường đi được kiểm soát | Nội dung được truyền tới provider theo hợp đồng và cấu hình dịch vụ |
| Quyền kiểm soát | Kiểm soát phiên bản và lịch nâng cấp | Phụ thuộc model version, deprecation và chính sách provider |
| Vận hành | Cần đội ngũ quản lý GPU, runtime, scale và availability | Ít việc quản lý inference; vẫn phải quản lý API, quota, credential và fallback |
| Khả năng dự đoán | Chi phí cố định dễ lập ngân sách nhưng capacity và utilization biến động | Chi phí theo lượng dùng; đơn giá rõ nhưng hóa đơn phụ thuộc lưu lượng |

Các đặc tính trên là xu hướng, không phải bảo đảm. Một cụm local quá tải có thể chậm hơn API từ xa; một dịch vụ remote có thể gặp quota hoặc sự cố vùng. Cần đo trên workload thực tế.

## So sánh chi phí toàn phần

### Chi phí dịch vụ từ xa

Nếu provider tính giá theo triệu token, chi phí chat trong một kỳ có thể ước lượng:

\[
C_{\text{remote-chat}} =
\frac{N \times
(T_{\text{in}}P_{\text{in}} + T_{\text{out}}P_{\text{out}})}
{10^6}
\]

Trong đó:

- \(N\): số request trong kỳ.
- \(T_{\text{in}}\): số input token trung bình mỗi request.
- \(T_{\text{out}}\): số output token trung bình mỗi request.
- \(P_{\text{in}}\), \(P_{\text{out}}\): giá theo một triệu token input và output.

Tổng remote cost còn có thể gồm embedding, reranking, tool API, phí lưu trữ, network egress, request tối thiểu, phí batch hoặc model tier cao hơn. Cần tính riêng chi phí retry, request thất bại có tính phí và các lượt gọi phụ do query rewrite hoặc agent loop.

### Chi phí mô hình cục bộ

Chi phí local không bằng 0 sau khi đã mua GPU. Một mô hình tổng quát:

\[
C_{\text{local}} =
C_{\text{hardware-amortized}} +
C_{\text{compute}} +
C_{\text{power}} +
C_{\text{storage-network}} +
C_{\text{operations}} +
C_{\text{software}}
\]

Trong đó:

- **Hardware amortized:** khấu hao máy chủ/GPU theo thời gian sử dụng dự kiến.
- **Compute:** GPU instance, CPU, RAM và chi phí cloud nếu thuê hạ tầng.
- **Power:** điện năng, làm mát và chi phí cơ sở hạ tầng tương ứng.
- **Storage/network:** model weights, vector index, snapshot, backup và truyền dữ liệu.
- **Operations:** thời gian kỹ sư, trực vận hành, nâng cấp, bảo mật và xử lý sự cố.
- **Software:** license, support hoặc phần mềm serving có tính phí.

Nếu thuê GPU theo giờ, cần cộng cả thời gian máy chờ hoặc chạy dự phòng. Nếu mua GPU, cần tính thời gian khấu hao, tỷ lệ sử dụng thực tế và rủi ro thiết bị không còn phù hợp khi model hoặc workload tăng.

### Điểm hòa vốn

Có thể ước lượng điểm hòa vốn theo số request nếu chi phí remote biến đổi tuyến tính và local có phần chi phí cố định:

\[
N_{\text{break-even}} =
\frac{C_{\text{local-fixed}}}
{C_{\text{remote-per-request}} -
C_{\text{local-variable-per-request}}}
\]

Công thức chỉ có ý nghĩa khi mẫu số dương. Nếu local variable cost mỗi request đã cao hơn remote, tăng lưu lượng không tự làm local rẻ hơn. Trong thực tế, đơn giá remote có thể giảm theo tier hoặc batch; local cost cũng thay đổi theo số GPU, batching và utilization. Vì vậy, hãy dùng công thức để định hướng rồi xác minh bằng workload đo được.

### Ví dụ tính toán giả định

Giả sử một ứng dụng có 2 triệu request mỗi tháng. Mỗi request dùng trung bình 2.000 input token và 500 output token. Nếu bảng giá giả định là 2 USD cho một triệu input token và 8 USD cho một triệu output token:

\[
C_{\text{remote-chat}} =
2{,}000{,}000 \times
\frac{2{,}000 \times 2 + 500 \times 8}{1{,}000{,}000}
= 16{,}000\text{ USD}
\]

Đây chỉ là phép tính minh họa với đơn giá giả định, chưa tính embedding, reranking, cache, batch discount, retry hoặc các phí khác. Một cụm local có thể có chi phí cố định lớn nhưng chi phí biên thấp hơn; ngược lại, nếu chỉ sử dụng vài phần trăm capacity, chi phí trên mỗi request sẽ cao.

Không nên so sánh chi phí bằng giá token đơn thuần. Hãy tính **cost per successful answer**:

\[
\text{Cost per successful answer} =
\frac{\text{Tổng chi phí inference và vận hành}}
{\text{Số câu trả lời đạt tiêu chí chất lượng}}
\]

Một model rẻ nhưng cần nhiều lần retry, context dài hơn hoặc thường trả lời sai có thể đắt hơn model có đơn giá cao nhưng hoàn thành tác vụ ngay lần đầu.

## Độ trễ, throughput và năng lực phần cứng

### Thành phần độ trễ

Độ trễ end-to-end của một request RAG có thể gồm:

\[
L_{\text{total}} =
L_{\text{network}} +
L_{\text{queue}} +
L_{\text{embedding}} +
L_{\text{retrieval}} +
L_{\text{rerank}} +
L_{\text{generation}} +
L_{\text{postprocess}}
\]

Local model giảm hoặc loại bỏ network hop tới provider bên ngoài, nhưng vẫn có thời gian queue và inference. Nếu GPU đang xử lý nhiều request, thời gian chờ có thể lớn hơn phần inference. Remote model có network latency nhưng provider có thể sử dụng phần cứng và batching quy mô lớn.

Đo ít nhất:

- Time to first token (TTFT).
- Thời gian hoàn thành toàn bộ response.
- Tokens per second khi sinh output.
- p50, p95 và p99 latency.
- Queue time và số request đồng thời.
- Timeout, rate limit, retry và tỷ lệ lỗi.

Trung bình latency có thể che khuất trải nghiệm của request chậm. Với ứng dụng tương tác, p95 và TTFT thường có ý nghĩa hơn một con số trung bình duy nhất.

### Các yếu tố ảnh hưởng đến local inference

| Yếu tố | Ảnh hưởng |
|---|---|
| Kích thước model và precision | Model lớn cần nhiều VRAM; quantization giảm bộ nhớ nhưng có thể ảnh hưởng chất lượng |
| Context length | KV cache tăng theo độ dài context và số sequence đồng thời |
| Batch size | Batching tăng throughput nhưng có thể tăng thời gian chờ và latency từng request |
| Concurrency | Nhiều request đồng thời cần VRAM và scheduler capacity |
| GPU memory bandwidth | Ảnh hưởng tốc độ đọc weights và sinh token |
| Số replica | Tăng capacity và khả năng dự phòng nhưng tăng chi phí |
| CPU/RAM và storage | Ảnh hưởng loading, preprocessing, routing và trường hợp offload |

Không chọn GPU chỉ theo số parameter của model. Hãy kiểm tra yêu cầu VRAM thực tế của weights, KV cache, runtime overhead và concurrency mục tiêu. Cần chạy benchmark với context length và output length gần với dữ liệu production.

### Throughput và hàng đợi

Khi local serving nhận nhiều request hơn khả năng xử lý, queue tăng và p95 latency tăng nhanh. Có thể giới hạn concurrency, dùng queue có giới hạn, từ chối sớm hoặc chuyển một số request đủ điều kiện sang endpoint khác.

Batching có thể tăng số token xử lý mỗi giây, nhưng cần cân bằng thời gian chờ gom batch. Một hệ thống chat streaming ưu tiên TTFT có thể chọn batch nhỏ hơn hệ thống xử lý tài liệu theo lô. Không áp dụng cùng cấu hình cho embedding batch và interactive generation nếu workload khác nhau.

## Chất lượng mô hình và tác động đến RAG

### Chất lượng chat model

Model local nhỏ hơn có thể yếu hơn ở lập luận nhiều bước, tuân thủ định dạng, tiếng Việt chuyên ngành hoặc xử lý câu hỏi mơ hồ. Model remote lớn có thể cải thiện chất lượng ở một số tác vụ nhưng vẫn có thể tạo câu trả lời không có căn cứ nếu retrieval kém.

Đánh giá model bằng cùng một tập truy vấn và context:

- Correctness và completeness của câu trả lời.
- Faithfulness/groundedness so với tài liệu truy xuất.
- Tỷ lệ trích dẫn đúng nguồn và đúng đoạn.
- Khả năng từ chối khi không có bằng chứng.
- Tuân thủ JSON/schema hoặc tool calling nếu ứng dụng cần.
- Chất lượng tiếng Việt, thuật ngữ và khả năng giữ nguyên identifier.

Tách lỗi retrieval khỏi lỗi generation. Khi so sánh chat model, cố định corpus, embedding, chunking, query, topK và context. Khi so sánh embedding model, cố định query set, gold labels và phương pháp retrieval. Nếu thay đồng thời nhiều thành phần, khó xác định nguồn tạo ra khác biệt.

### Chất lượng embedding model

Embedding local và remote có thể khác dimension, phân phối vector và chất lượng semantic. Không trộn vector được tạo từ hai embedding model khác nhau trong cùng một index nếu backend không có cơ chế hỗ trợ tương thích đã được xác minh.

Khi đổi embedding model:

1. Tạo index hoặc collection mới.
2. Re-embed toàn bộ corpus bằng cùng model và cùng preprocessing.
3. Chạy retrieval evaluation trên tập query có nhãn.
4. So sánh Recall@K, MRR, nDCG, latency và chi phí.
5. Chuyển traffic sau khi kiểm tra chất lượng và khả năng rollback.

Có thể dùng local embedding với remote chat model hoặc ngược lại. Nhưng nếu embedding provider từ xa nhận văn bản gốc, việc dùng chat model local không làm pipeline trở thành local-only. Cần lập bản đồ mọi model call trước khi kết luận về data residency.

## Bảo mật và quyền kiểm soát dữ liệu

### Local không đồng nghĩa tự động an toàn

Model chạy trong mạng riêng vẫn có thể làm lộ dữ liệu qua log, trace, cache, backup, shell access, model serving dashboard hoặc endpoint không xác thực. Hạ tầng local cần:

- Authentication và authorization giữa ứng dụng với inference endpoint.
- Network policy, TLS và quản lý secret.
- Giới hạn quyền truy cập vào prompt, output, model weights và log.
- Chính sách retention cho request/response và crash dump.
- Kiểm soát truy cập host/GPU, container image và supply chain.
- Patch runtime, model artifact và dependency.
- Theo dõi truy cập bất thường và audit.

Nếu dùng cloud GPU hoặc managed private endpoint, cần kiểm tra ranh giới tin cậy và bên thứ ba có thể truy cập hạ tầng.

### Remote không đồng nghĩa luôn không phù hợp

Provider từ xa có thể cung cấp cam kết hợp đồng, mã hóa, vùng xử lý, kiểm soát retention và tùy chọn không dùng dữ liệu khách hàng để huấn luyện. Cần kiểm tra điều khoản thực tế của dịch vụ, model endpoint và gói tài khoản đang dùng; không suy luận từ tên nhà cung cấp.

Trước khi gửi dữ liệu, xác định:

- Loại dữ liệu nào được phép gửi.
- Provider, model và region nào được phê duyệt.
- Request/response được lưu bao lâu.
- Dữ liệu có được dùng để cải thiện model hay không.
- Ai có thể truy cập nội dung và metadata.
- Cơ chế xóa, audit, incident response và xử lý dữ liệu phụ.

Outbound data control, redaction và ACL vẫn cần áp dụng cho remote service. Nếu một tài liệu được phép truy cập nội bộ nhưng không được gửi tới provider bên ngoài, retrieval phải lọc hoặc sanitize trước khi đưa nó vào model context.

## Vận hành và độ tin cậy

### Trách nhiệm khi tự vận hành local

Đội ngũ cần quản lý vòng đời model:

- Tải, xác minh checksum và lưu trữ model artifact.
- Quản lý version, tokenizer, quantization và cấu hình serving.
- Theo dõi GPU utilization, VRAM, queue, throughput và lỗi runtime.
- Scale replica, health check, rolling update và rollback.
- Lập capacity cho peak load và dự phòng sự cố phần cứng.
- Kiểm tra tương thích driver, CUDA/runtime, container và framework.
- Đánh giá lại model sau khi nâng cấp.

Nếu inference là thành phần quan trọng của sản phẩm, cần tính cả on-call và thời gian phục hồi. Một GPU đơn lẻ không có dự phòng có thể tạo điểm lỗi đơn.

### Trách nhiệm khi dùng remote

Ứng dụng vẫn phải quản lý:

- API credential, rotation và quyền tối thiểu.
- Timeout, retry có backoff và giới hạn retry.
- Rate limit, quota và billing alert.
- Provider outage, region outage và model deprecation.
- Version pinning hoặc đánh giá lại khi provider cập nhật model.
- Circuit breaker và fallback theo chính sách dữ liệu.

Retry cần idempotency và giới hạn rõ ràng. Nếu request sinh câu trả lời đã bị timeout ở phía client nhưng provider vẫn xử lý, retry có thể làm phát sinh thêm chi phí. Với streaming, cần xử lý trường hợp kết nối bị ngắt sau khi một phần output đã được gửi.

## Chiến lược hybrid: chọn model theo tác vụ và dữ liệu

Một kiến trúc hybrid kết hợp local và remote theo mục đích. Ví dụ:

| Tác vụ | Lựa chọn có thể phù hợp | Điều kiện |
|---|---|---|
| Embedding tài liệu nội bộ nhạy cảm | Local embedding | Model đáp ứng Recall và capacity |
| Embedding tài liệu public với khối lượng lớn | Local hoặc remote embedding | So sánh chi phí re-index, throughput và chất lượng |
| Phân loại intent hoặc rewrite đơn giản | Local model nhỏ | Đạt ngưỡng chất lượng và latency |
| Câu hỏi thông thường có context rõ | Local chat model | Đạt tiêu chí groundedness và answer quality |
| Câu hỏi phức tạp cần lập luận tốt hơn | Remote model mạnh hơn | Policy cho phép gửi context đã sanitize |
| Dữ liệu bị cấm gửi ra ngoài | Local endpoint được phê duyệt hoặc xử lý không dùng LLM | ACL và hạ tầng local đáp ứng phân loại dữ liệu |

Không nên route chỉ dựa trên từ khóa trong prompt. Router cần xét danh tính, tenant, data classification, mục đích, độ phức tạp, quota và khả năng của model. LLM không được tự quyết định bỏ qua policy hoặc tự chọn provider không được phép.

### Luồng định tuyến

~~~mermaid
flowchart TD
    A["RAG request"] --> B["Xác thực và phân loại dữ liệu"]
    B --> C{"Provider policy"}
    C -->|"Dữ liệu không được outbound"| L["Local model đã phê duyệt"]
    C -->|"Dữ liệu được phép"| D{"Độ phức tạp và SLA"}
    D -->|"Tác vụ thường"| L
    D -->|"Cần model mạnh hơn"| R["Remote model"]
    L --> E["Kiểm tra chất lượng và trạng thái"]
    R --> E
    E --> F["Ghi metrics, không ghi raw prompt"]
    F --> G["Trả kết quả và citations"]
~~~

### Fallback an toàn

Fallback từ local sang remote chỉ được thực hiện nếu policy cho phép provider từ xa nhận toàn bộ payload sau sanitize. Không chuyển nguyên prompt, history hoặc retrieved documents khi local endpoint lỗi. Ngược lại, fallback từ remote sang local cần bảo đảm local model hỗ trợ context, định dạng và SLA của tác vụ.

Nên phân biệt:

- **Availability fallback:** endpoint chính lỗi hoặc timeout.
- **Quality escalation:** kết quả local không đạt tiêu chí và cần model mạnh hơn.
- **Policy routing:** dữ liệu chỉ được phép xử lý ở một nhóm provider nhất định.

Quality escalation có thể cần thêm một lần model call và tăng latency/cost. Đặt giới hạn số lần escalation, tránh vòng lặp model tự yêu cầu model khác xử lý lại không kiểm soát.

## Tổ chức nhiều model trong Spring AI

Spring AI cung cấp abstraction cho chat và embedding, giúp ứng dụng phụ thuộc vào interface của framework thay vì gắn toàn bộ nghiệp vụ với một provider cụ thể. Khi có nhiều model, nên đặt mỗi cấu hình sau một adapter có tên rõ ràng và đưa quyết định chọn model vào service/router của ứng dụng.

### Tách ChatClient theo model

Ví dụ cấu hình khái niệm với hai ChatModel đã được cấu hình bằng provider starter tương ứng:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatClientConfiguration {

    @Bean
    ChatClient localChatClient(
            @Qualifier("localChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean
    ChatClient remoteChatClient(
            @Qualifier("remoteChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
~~~

Tên bean localChatModel và remoteChatModel là tên do ứng dụng đặt. Cách tạo và cấu hình bean provider phụ thuộc starter và phiên bản Spring AI; tránh để hai bean cùng loại gây injection mơ hồ. Có thể dùng Qualifier, profile hoặc cấu hình riêng theo môi trường.

Ví dụ một gateway chọn endpoint:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;

public enum ModelRoute {
    LOCAL,
    REMOTE
}

public record ModelTask(
        String prompt,
        String purpose,
        String dataClassification
) {}

public interface ModelRouter {
    ModelRoute route(ModelTask task);
}

public class RoutedChatService {

    private final ChatClient localChatClient;
    private final ChatClient remoteChatClient;
    private final ModelRouter router;

    public RoutedChatService(
            @Qualifier("localChatClient") ChatClient localChatClient,
            @Qualifier("remoteChatClient") ChatClient remoteChatClient,
            ModelRouter router) {
        this.localChatClient = localChatClient;
        this.remoteChatClient = remoteChatClient;
        this.router = router;
    }

    public String answer(ModelTask task) {
        ChatClient selected = switch (router.route(task)) {
            case LOCAL -> localChatClient;
            case REMOTE -> remoteChatClient;
        };

        return selected.prompt()
                .user(task.prompt())
                .call()
                .content();
    }
}
~~~

Đây là ví dụ tối giản để minh họa điểm chọn endpoint. Trong ứng dụng production, router cần nhận policy decision từ thành phần tin cậy, kiểm tra provider được phép cho data classification, áp dụng outbound sanitizer trước khi gọi remote và ghi nhận route reason. Không cho ModelRouter tự suy ra quyền gửi dữ liệu chỉ từ nội dung câu hỏi.

### Tách embedding model khỏi chat model

Chat và embedding có workload, chất lượng và chi phí khác nhau. Có thể cấu hình hai endpoint độc lập:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;

@Bean
EmbeddingModel selectedEmbeddingModel(
        @Qualifier("localEmbeddingModel") EmbeddingModel localModel) {
    return localModel;
}
~~~

Ví dụ chọn local embedding cho corpus nhạy cảm. Nếu cần nhiều embedding model, dùng Qualifier tại service hoặc tạo adapter rõ ràng cho từng index. Mỗi index phải ghi lại embedding model, dimension và preprocessing version để tránh truy vấn bằng vector không tương thích.

Không nên thay embedding model đang phục vụ index hiện tại chỉ bằng cách đổi cấu hình endpoint. Hãy tạo index mới, re-embed và đánh giá trước khi chuyển traffic.

### Cấu hình theo môi trường

Có thể giữ cấu hình provider ở file cấu hình hoặc secret manager và tách profile:

~~~yaml
app:
  models:
    local:
      base-url: LOCAL_MODEL_BASE_URL
      chat-model: LOCAL_CHAT_MODEL
      embedding-model: LOCAL_EMBEDDING_MODEL
    remote:
      base-url: REMOTE_MODEL_BASE_URL
      chat-model: REMOTE_CHAT_MODEL
      embedding-model: REMOTE_EMBEDDING_MODEL
~~~

Đây là namespace cấu hình do ứng dụng tự định nghĩa, không phải property chuẩn chung của Spring AI. Các giá trị minh họa cần được inject từ environment hoặc secret manager; không commit API key vào YAML hoặc source control, và tránh in credential ra log.

## Benchmark để đưa ra quyết định

So sánh local và remote cần cùng workload và tiêu chí. Đừng dùng một câu hỏi demo hoặc một phép đo token/giây để quyết định kiến trúc.

### Chuẩn bị workload

Tạo tập kiểm thử đại diện:

- Phân bố câu hỏi theo ngôn ngữ và loại câu hỏi.
- Tỷ lệ câu hỏi ngắn/dài, context nhỏ/lớn và output ngắn/dài.
- Tỷ lệ câu hỏi có PII hoặc dữ liệu hạn chế theo bộ dữ liệu giả lập.
- Tỷ lệ request đồng thời và burst traffic.
- Tỷ lệ câu hỏi cần tool, multi-hop hoặc citation.
- Tỷ lệ câu hỏi không có đủ bằng chứng để trả lời.

Giữ nguyên query set, corpus snapshot, chunking, topK, prompt, retrieval và cấu hình generation khi so sánh chat model. Với embedding model, chạy evaluation retrieval riêng.

### Chỉ số cần thu thập

| Nhóm | Chỉ số |
|---|---|
| Chất lượng | Correctness, groundedness, citation accuracy, refusal accuracy, format compliance |
| Độ trễ | TTFT, end-to-end p50/p95/p99, queue time |
| Năng lực | Tokens/s, requests/s, concurrency, batch size |
| Độ tin cậy | Error rate, timeout, retry, rate limit, availability |
| Chi phí | Cost/request, cost/successful answer, GPU-hour, token cost, operations cost |
| Tài nguyên local | GPU utilization, VRAM, CPU, RAM, power, disk |
| Dữ liệu | Số outbound call, data classification, sanitize/block counts, provider route |

### Quy trình benchmark

1. Pin model version, runtime, tokenizer, quantization và cấu hình provider.
2. Warm up model và đo cold start riêng.
3. Chạy từng mức concurrency, từ tải thấp tới peak dự kiến.
4. Thu latency distribution, throughput, resource usage và error rate.
5. Chạy bộ đánh giá chất lượng với cùng test set.
6. Tính cost per successful answer.
7. Thử lỗi provider, mất kết nối, quota và fallback.
8. Kiểm tra payload/log để xác nhận policy dữ liệu.
9. Chạy soak test đủ dài để phát hiện memory leak, queue tích tụ và suy giảm hiệu năng.
10. Lưu kết quả cùng model/config revision để có thể so sánh lại.

Không benchmark local khi GPU còn trống rồi so với remote đang bị giới hạn quota, hoặc ngược lại. Dùng môi trường và điều kiện tải có thể tái lập; nếu không thể kiểm soát provider, ghi rõ giới hạn của phép đo.

## Ma trận lựa chọn theo tình huống

| Tình huống | Hướng lựa chọn nên thử trước | Điều kiện cần xác minh |
|---|---|---|
| Lưu lượng thấp, không có GPU team | Remote service | Chi phí dự kiến, điều khoản dữ liệu và quota |
| Lưu lượng cao, ổn định và có GPU capacity | Local model | Utilization, break-even, availability và chất lượng |
| Dữ liệu không được rời vùng nội bộ | Local hoặc private endpoint đã phê duyệt | Toàn bộ đường đi gồm embedding, log, backup và monitoring |
| Nhiều câu hỏi phức tạp, chất lượng ưu tiên cao | Remote model mạnh hoặc hybrid escalation | Chất lượng tăng thêm so với cost và latency |
| Workload biến động mạnh | Remote hoặc hybrid | Quota, burst limit, queue và fallback |
| Embedding corpus lớn, tái lập định kỳ | Local hoặc batch remote | Tổng chi phí re-embedding và thời gian hoàn thành |
| Đội ngũ ít kinh nghiệm vận hành GPU | Remote service | Khả năng quản lý credential, quota và vendor risk |

Ma trận này dùng để chọn cấu hình cần thử nghiệm. Quyết định cuối cùng cần dựa trên benchmark, phân loại dữ liệu, SLA và ngân sách thực tế.

## Lộ trình chuyển đổi và kiểm soát rủi ro

Không cần chuyển toàn bộ hệ thống cùng lúc. Có thể triển khai theo từng bước:

1. **Lập inventory:** liệt kê chat, embedding, rerank, rewrite, judge và các provider đang được gọi.
2. **Đặt abstraction:** tạo gateway và cấu hình model tách khỏi logic nghiệp vụ.
3. **Tạo baseline:** lưu chất lượng, latency, throughput, cost và error rate hiện tại.
4. **Thử nghiệm local:** dùng tập truy vấn đại diện và dữ liệu không nhạy cảm trước.
5. **Shadow traffic:** chạy local song song trên bản sao dữ liệu đã được phép, không để kết quả thử nghiệm ảnh hưởng người dùng.
6. **Canary:** chuyển một phần request phù hợp policy và theo dõi chất lượng/SLA.
7. **Mở rộng:** tăng traffic khi ngưỡng chất lượng, latency và error rate đạt yêu cầu.
8. **Rollback:** giữ cấu hình và index cũ đủ lâu để quay lại khi cần.

Khi chuyển embedding model, phải có index version riêng và kế hoạch re-embedding. Khi chuyển chat model, kiểm tra prompt, output schema, tool calling, citation và refusal behavior. Khi chuyển remote sang local, kiểm tra capacity và khả năng chịu peak; khi chuyển local sang remote, kiểm tra data policy, credential, quota và hóa đơn.

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ so sánh giá token | Bỏ qua GPU, vận hành, retry và chất lượng | Tính TCO và cost per successful answer |
| Coi local là miễn phí sau khi mua GPU | Utilization thấp làm chi phí đơn vị cao | Tính khấu hao, điện, dự phòng và công vận hành |
| Dùng latency trung bình | Che khuất tail latency và queue | Theo dõi p95/p99, TTFT và queue time |
| Chỉ benchmark một concurrency | Không biết capacity tại peak | Chạy nhiều mức tải và soak test |
| Đổi embedding model mà giữ index cũ | Vector không tương thích, retrieval suy giảm | Re-embed vào index version mới và đánh giá |
| Dùng local chat nhưng remote embedding không được kiểm soát | Dữ liệu vẫn rời khỏi vùng nội bộ | Lập inventory mọi model call |
| Fallback remote khi local lỗi mà không kiểm tra policy | Có thể gửi dữ liệu bị hạn chế ra ngoài | Kiểm tra policy và sanitize trước fallback |
| Cho router chọn model chỉ dựa trên prompt | Bỏ qua quyền, tenant và phân loại dữ liệu | Route bằng policy phía máy chủ |
| Không pin model version | Kết quả thay đổi khó truy nguyên | Ghi revision, runtime, tokenizer và config |
| Không đo quality sau khi quantize | Tiết kiệm VRAM nhưng câu trả lời suy giảm | Chạy lại retrieval/generation evaluation |

## Checklist quyết định

- Xác định workload, request volume, token distribution và concurrency.
- Tính remote cost gồm chat, embedding, reranking, retry và các model call phụ.
- Tính local TCO gồm GPU, điện, lưu trữ, network, khấu hao và nhân lực vận hành.
- Đo break-even theo utilization và cost per successful answer.
- Benchmark TTFT, p95/p99, throughput, queue và error rate.
- Đánh giá correctness, groundedness, citation, refusal và tiếng Việt.
- Phân loại dữ liệu và xác định provider/region được phép cho từng loại.
- Kiểm tra mọi outbound path, không chỉ chat completion.
- Pin model version, embedding dimension, quantization và runtime.
- Tách embedding evaluation khỏi chat generation evaluation.
- Thiết kế hybrid routing và fallback dựa trên policy phía máy chủ.
- Chuẩn bị quota, capacity, health check, rollback và cảnh báo chi phí.
- Chạy canary/soak test và theo dõi sau khi chuyển traffic.

Lựa chọn giữa mô hình cục bộ và dịch vụ từ xa là quyết định về tổng chi phí, chất lượng, độ trễ, dữ liệu và năng lực vận hành của cả pipeline RAG. Khi nhóm phát triển đo workload thực tế, tính cost per successful answer, đánh giá chat và embedding riêng, kiểm soát mọi đường outbound và dùng gateway để định tuyến theo policy, Spring AI có thể kết hợp local và remote theo từng tác vụ mà vẫn giữ được khả năng kiểm soát và mở rộng.
