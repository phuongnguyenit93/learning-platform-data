# Phân biệt không có kết quả với lỗi kết nối kho vector

## Vì sao phải phân biệt hai trạng thái?

Trong ứng dụng Retrieval-Augmented Generation (RAG), bước truy xuất vector có thể trả về một danh sách tài liệu rỗng hoặc không thể hoàn thành vì kho vector gặp sự cố. Hai tình huống này có ý nghĩa vận hành khác nhau và cần được xử lý khác nhau.

- **Không có kết quả** nghĩa là truy vấn đã được thực hiện thành công, nhưng không có tài liệu nào thỏa điều kiện tìm kiếm.
- **Lỗi kết nối kho vector** nghĩa là ứng dụng không xác nhận được kết quả truy vấn vì không thể liên lạc với kho dữ liệu hoặc dịch vụ không hoàn thành thao tác.

Nếu coi lỗi kết nối như một kết quả rỗng, ứng dụng có thể trả lời người dùng rằng “không tìm thấy tài liệu” trong khi thực tế hệ thống chưa tìm kiếm được. Điều này che giấu sự cố, làm sai số liệu chất lượng retrieval và khiến người vận hành khó phát hiện dữ liệu đang không được phục vụ.

Ngược lại, nếu coi một kết quả rỗng hợp lệ là lỗi hạ tầng, ứng dụng có thể trả mã lỗi không cần thiết, kích hoạt retry và làm tăng tải. RAG cần giữ sự khác biệt này từ tầng truy xuất đến response API, logging, metrics và giao diện.

Trong module **SPRING_AI_RAG**, Spring AI cung cấp abstraction `VectorStore` để tìm kiếm tài liệu, nhưng ứng dụng vẫn cần định nghĩa cách diễn giải kết quả và phân loại lỗi phù hợp với backend đang dùng.

## Hai trạng thái ở tầng truy xuất

Một truy vấn có thể đi qua các bước:

1. Tạo `SearchRequest` với câu hỏi, số kết quả tối đa, ngưỡng tương đồng và bộ lọc metadata nếu cần.
2. Gửi truy vấn đến `VectorStore`.
3. Kho vector thực hiện tìm kiếm và trả về các `Document` phù hợp.
4. Ứng dụng quyết định có bằng chứng đủ dùng hay không, sau đó chuyển kết quả cho pipeline RAG.

~~~mermaid
flowchart TD
    A[Nhận câu hỏi] --> B[Tạo SearchRequest]
    B --> C[Gọi VectorStore]
    C --> D{Truy vấn hoàn tất?}
    D -->|Có| E{Có Document phù hợp?}
    D -->|Không| F[Phân loại lỗi hạ tầng]
    E -->|Có| G[Trả kết quả truy xuất]
    E -->|Không| H[No results]
    F --> I[Unavailable hoặc lỗi khác]
~~~

Điểm phân nhánh quan trọng nằm ở việc thao tác truy xuất có hoàn tất hay không. Danh sách rỗng sau một truy vấn thành công là dữ liệu nghiệp vụ. Exception hoặc timeout cho biết thao tác không hoàn tất và cần xử lý theo loại lỗi.

Với Spring AI, cách gọi phổ biến là:

~~~java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(5)
        .similarityThreshold(0.72)
        .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

Nếu lời gọi hoàn tất và trả về danh sách rỗng, ứng dụng có thể kết luận truy vấn hiện tại không tìm được tài liệu phù hợp. Nếu lời gọi ném exception, ứng dụng cần xác định đó là lỗi kết nối, timeout, xác thực, cấu hình, truy vấn không hợp lệ hay lỗi khác. Tên exception và cách ném lỗi phụ thuộc adapter của từng vector store; không nên giả định mọi backend dùng chung một loại exception.

## Vì sao truy vấn thành công vẫn có thể không có kết quả?

Danh sách rỗng không nhất thiết có nghĩa kho dữ liệu chưa được nạp tài liệu. Có nhiều nguyên nhân hợp lệ:

- **Kho chưa có dữ liệu:** chưa ingest tài liệu, index mới được tạo hoặc dữ liệu đã bị xóa.
- **Không có nội dung liên quan:** câu hỏi nằm ngoài phạm vi tài liệu được lập chỉ mục.
- **Ngưỡng tương đồng quá cao:** có kết quả gần về ngữ nghĩa nhưng tất cả đều bị loại vì điểm tương đồng thấp hơn ngưỡng.
- **Bộ lọc metadata quá hẹp:** điều kiện tenant, phiên bản, loại tài liệu hoặc trạng thái khiến không còn tài liệu nào phù hợp.
- **Câu hỏi chưa rõ:** truy vấn thiếu thuật ngữ hoặc ngữ cảnh, khiến hệ thống không tìm thấy đoạn phù hợp.
- **Chunking hoặc embedding chưa tốt:** nội dung có trong kho nhưng cách chia đoạn hay biểu diễn vector không giúp truy vấn tìm thấy.

Vì vậy, “không có kết quả” chỉ mô tả kết quả của truy vấn với cấu hình hiện tại. Nó không tự chứng minh dữ liệu không tồn tại trong toàn bộ hệ thống.

Ví dụ, kho tri thức có tài liệu “Quản lý vòng đời API key”, nhưng người dùng hỏi “Làm thế nào thu hồi quyền truy cập của nhân viên đã nghỉ việc?”. Nếu embedding hoặc cách diễn đạt không kết nối được hai khái niệm, truy vấn có thể không trả kết quả. Đây là vấn đề chất lượng retrieval cần đo và cải thiện, không phải lỗi kết nối.

## Nhận diện lỗi kết nối và lỗi hạ tầng

Một truy vấn không hoàn tất có thể do nhiều nhóm nguyên nhân. Cần phân loại đủ chi tiết để chọn cách xử lý phù hợp.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Mất kết nối | DNS không phân giải, connection refused, socket reset | Kiểm tra mạng, DNS, endpoint và trạng thái dịch vụ |
| Timeout | Kết nối hoặc truy vấn vượt thời gian cho phép | Kiểm tra tải, timeout, truy vấn và năng lực backend |
| Xác thực | Credential hết hạn, sai API key hoặc mật khẩu | Kiểm tra secret, quyền và vòng đời credential |
| Phân quyền | Tài khoản không có quyền đọc collection/schema | Sửa quyền tối thiểu cho service account |
| Cấu hình | Sai tên index, dimension hoặc metric | Đối chiếu cấu hình ứng dụng và schema kho vector |
| Truy vấn không hợp lệ | Filter expression sai cú pháp hoặc kiểu metadata không hỗ trợ | Kiểm tra request và khả năng của adapter |
| Tài nguyên | Hết connection pool, quá tải hoặc giới hạn quota | Điều chỉnh pool, tải, quota và cơ chế backpressure |

Không phải mọi exception đều có thể được khắc phục bằng retry. Ví dụ, credential sai hoặc dimension không khớp sẽ tiếp tục thất bại nếu gửi lại cùng request. Chỉ retry các lỗi được xác định là tạm thời, chẳng hạn một số timeout hoặc lỗi mạng, và phải giới hạn số lần thử cùng tổng thời gian chờ.

## Chuẩn hóa lỗi ở ranh giới adapter

Các vector store có thể dùng giao thức và thư viện client khác nhau. Một adapter có thể ném exception của JDBC, HTTP client hoặc SDK riêng. Tầng nghiệp vụ không nên phải biết mọi loại exception của từng nhà cung cấp.

Có thể chuẩn hóa các lỗi kết nối đã nhận diện thành exception riêng của ứng dụng, ví dụ `VectorStoreUnavailableException`. Adapter chỉ chuyển đổi các lỗi hạ tầng đã xác định; lỗi lập trình, dữ liệu sai hoặc truy vấn không hợp lệ vẫn cần được xử lý theo loại riêng.

~~~java
public class VectorStoreUnavailableException extends RuntimeException {

    public VectorStoreUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Ở adapter, ý tưởng xử lý là:

~~~java
try {
    return vectorStoreClient.search(query);
} catch (KnownConnectionException | KnownTimeoutException ex) {
    throw new VectorStoreUnavailableException(
            "Không thể truy cập kho vector",
            ex
    );
}
~~~

`KnownConnectionException` và `KnownTimeoutException` là tên minh họa cho exception của client cụ thể, không phải lớp chung của Spring AI. Hãy thay bằng loại exception thực tế của backend và chỉ chuyển đổi các lỗi thực sự biểu thị dịch vụ không sẵn sàng.

Không nên bắt mọi exception rồi chuyển thành `VectorStoreUnavailableException`. Ví dụ, lỗi filter expression hoặc lỗi mapping metadata có thể là lỗi request hay cấu hình; che chúng thành lỗi kết nối sẽ làm chẩn đoán sai nguyên nhân.

## Biểu diễn kết quả truy xuất rõ ràng

Tầng ứng dụng có thể biểu diễn ba kết quả chính: tìm thấy tài liệu, truy vấn thành công nhưng không có tài liệu, và kho vector không sẵn sàng.

Ví dụ dưới đây dùng sealed interface và record của Java 17 trở lên:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;

public sealed interface RetrievalOutcome
        permits Retrieved, NoMatches, StoreUnavailable {
}

public record Retrieved(List<Document> documents)
        implements RetrievalOutcome {
}

public record NoMatches()
        implements RetrievalOutcome {
}

public record StoreUnavailable(String incidentId)
        implements RetrievalOutcome {
}
~~~

Các khai báo `public` này có thể được đặt trong những file Java riêng cùng package. Các đoạn mã dưới đây minh họa phần service sử dụng những kiểu kết quả đó.

Service thực hiện truy xuất:

~~~java
import java.util.List;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RetrievalService {

    private final VectorStore vectorStore;

    public RetrievalService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public RetrievalOutcome retrieve(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.72)
                .build();

        try {
            List<org.springframework.ai.document.Document> documents =
                    vectorStore.similaritySearch(request);

            if (documents.isEmpty()) {
                return new NoMatches();
            }

            return new Retrieved(List.copyOf(documents));
        } catch (VectorStoreUnavailableException ex) {
            String incidentId = createIncidentId();
            // Ghi log incidentId và exception ở nơi có kiểm soát.
            return new StoreUnavailable(incidentId);
        }
    }

    private String createIncidentId() {
        return java.util.UUID.randomUUID().toString();
    }
}
~~~

Ví dụ này giả định adapter đã chuyển các lỗi kết nối và timeout đã nhận diện thành `VectorStoreUnavailableException`. Các lỗi khác được phép truyền lên tầng xử lý lỗi chung để không bị hiểu nhầm là kho vector mất kết nối. Trong mã production, nên dùng logger và cơ chế incident ID thống nhất của ứng dụng thay cho việc chỉ tạo UUID tại chỗ.

Nếu API của adapter đảm bảo trả về danh sách không null, chỉ cần kiểm tra `isEmpty()`. Nếu một adapter tùy chỉnh vi phạm hợp đồng và trả null, đó là lỗi triển khai cần được phát hiện, không nên âm thầm coi là “không có kết quả”.

## Trả response API đúng với trạng thái

API cần cho client biết truy vấn đã hoàn tất hay chưa. Một hợp đồng response đơn giản có thể như sau:

| Tình huống | HTTP status gợi ý | Ý nghĩa |
|---|---:|---|
| Có tài liệu | 200 | Truy vấn thành công, có kết quả |
| Không có tài liệu phù hợp | 200 | Truy vấn thành công, danh sách kết quả rỗng |
| Kho vector tạm thời không sẵn sàng | 503 | Server không thể hoàn thành truy vấn do dependency không khả dụng |
| Request sai hoặc filter không hợp lệ | 400 | Client cần sửa dữ liệu đầu vào |
| Lỗi ngoài dự kiến | 500 | Lỗi server cần điều tra |

Một response không có kết quả có thể có cấu trúc:

~~~json
{
  "status": "NO_RESULTS",
  "results": [],
  "message": "Không tìm thấy tài liệu phù hợp với truy vấn."
}
~~~

Khi kho vector không sẵn sàng, response có thể là:

~~~json
{
  "status": "RETRIEVAL_UNAVAILABLE",
  "message": "Dịch vụ truy xuất hiện chưa khả dụng.",
  "incidentId": "a8f7d2c1-..."
}
~~~

Đây là hợp đồng API minh họa do ứng dụng định nghĩa. Với lỗi tạm thời, HTTP 503 có thể đi kèm header `Retry-After` nếu hệ thống biết thời điểm có thể thử lại. Không trả chi tiết exception, hostname nội bộ, credential hoặc câu lệnh truy vấn của backend cho người dùng cuối.

Với một API chat RAG, trạng thái không có kết quả có thể được xử lý bằng câu trả lời rõ ràng rằng kho tri thức hiện không có bằng chứng phù hợp. Khi vector store mất kết nối, ứng dụng cần thông báo dịch vụ truy xuất đang gặp sự cố hoặc áp dụng chế độ suy giảm đã được thiết kế. Không nên trả lời như thể đã tìm kiếm thành công.

## Xử lý ở tầng hội thoại RAG

Khi truy xuất trả về `NoMatches`, ứng dụng có thể:

- Hỏi người dùng làm rõ câu hỏi hoặc thuật ngữ.
- Thông báo chưa tìm thấy tài liệu phù hợp trong phạm vi kho tri thức.
- Gợi ý nguồn hoặc phạm vi tài liệu được hỗ trợ.
- Thử một chiến lược truy vấn khác nếu có cơ sở, ví dụ query rewriting hoặc hybrid search.
- Cho phép mô hình trả lời phần kiến thức nền chỉ khi chính sách sản phẩm cho phép và phải nói rõ không có bằng chứng từ kho dữ liệu.

Khi truy xuất trả về `StoreUnavailable`, không nên gọi mô hình với ngữ cảnh rỗng rồi để nó tự suy đoán như thể RAG đã hoạt động. Có thể trả lỗi tạm thời, chuyển sang một nguồn dự phòng đã được phê duyệt hoặc cho phép chế độ trả lời không dùng RAG với nhãn rõ ràng. Quyết định này phụ thuộc mức độ quan trọng của dữ liệu và rủi ro của câu trả lời.

Với thông tin quan trọng như chính sách nội bộ, quy trình bảo mật hoặc dữ liệu vận hành, chế độ dự phòng không có bằng chứng có thể không được phép. Hệ thống cần fail closed đối với các câu trả lời bắt buộc phải dựa trên tài liệu được truy xuất.

## Retry, timeout và circuit breaker

Một số lỗi kết nối có tính tạm thời. Retry có thể giúp vượt qua gián đoạn ngắn, nhưng retry không đúng cách sẽ nhân tải lên dịch vụ đang quá tải.

Một chính sách retry cần xác định:

- Chỉ retry nhóm lỗi tạm thời đã nhận diện.
- Giới hạn số lần thử và tổng thời gian chờ.
- Dùng exponential backoff và jitter để tránh nhiều request thử lại cùng lúc.
- Đặt timeout cho kết nối và truy vấn; tổng thời gian retry phải nằm trong ngân sách độ trễ của request.
- Không retry kết quả rỗng vì đó là kết quả nghiệp vụ hợp lệ.
- Không retry lỗi xác thực, phân quyền hoặc cấu hình cho đến khi nguyên nhân được sửa.

Circuit breaker có thể tạm ngừng gửi request đến dependency liên tục thất bại, cho phép hệ thống phục hồi và tránh tiêu thụ tài nguyên cho các request chắc chắn thất bại. Khi circuit mở, ứng dụng phải phân loại kết quả là dependency unavailable, không phải no results. Khi chuyển sang trạng thái half-open, chỉ một lượng request giới hạn được dùng để kiểm tra khả năng phục hồi.

## Health check và readiness

Health check giúp quan sát tình trạng dịch vụ nhưng cần chọn đúng mục tiêu:

- **Liveness:** kiểm tra tiến trình ứng dụng còn hoạt động. Không nên để một lỗi kết nối vector store ngắn hạn khiến orchestrator liên tục khởi động lại ứng dụng nếu bản thân tiến trình vẫn khỏe.
- **Readiness:** xác định instance có thể nhận loại traffic mà nó cam kết phục vụ hay không. Nếu mọi request cần vector store, dependency không sẵn sàng có thể khiến instance không ready. Nếu hệ thống có chế độ suy giảm được chấp thuận, chính sách readiness có thể khác.
- **Dependency health:** theo dõi kết nối và trạng thái vector store riêng để phát hiện sự cố mà không đồng nhất nó với trạng thái của toàn bộ ứng dụng.

Không nên gọi một truy vấn embedding hoặc chat tốn phí trong mỗi lần health check nếu có cách kiểm tra nhẹ hơn. Kiểm tra kết nối cần có timeout, tần suất hợp lý và tránh tạo tải đáng kể lên kho vector. Health check thành công cũng không chứng minh truy vấn nghiệp vụ luôn có kết quả; nó chỉ cho biết một phép kiểm tra cụ thể đã hoàn tất.

## Metrics và log để chẩn đoán

Cần đo riêng kết quả nghiệp vụ và lỗi hạ tầng. Các metric hữu ích gồm:

| Metric | Ý nghĩa |
|---|---|
| `retrieval_requests_total` | Tổng số truy vấn retrieval |
| `retrieval_completed_total` | Số truy vấn hoàn tất, gồm cả truy vấn có kết quả và không có kết quả |
| `retrieval_no_results_total` | Số truy vấn hoàn tất nhưng không có kết quả |
| `retrieval_errors_total` | Số truy vấn thất bại, phân loại theo nhóm lỗi |
| `vector_store_latency` | Độ trễ của thao tác truy xuất |
| `vector_store_timeouts_total` | Số lần timeout |
| `vector_store_connection_failures_total` | Số lỗi kết nối |
| `retrieval_result_count` | Phân bố số Document trả về |
| `retrieval_retry_total` | Số lần retry |

Có thể theo dõi tỷ lệ không kết quả:

`No-results rate = retrieval_no_results_total / retrieval_completed_total`

Mẫu số chỉ gồm những truy vấn đã hoàn tất, vì vậy lỗi kết nối và timeout không bị tính nhầm thành truy vấn không có kết quả. Tỷ lệ này cần được xem cùng tỷ lệ lỗi. Nếu no-results rate tăng trong khi lỗi kết nối thấp, có thể dữ liệu, truy vấn, filter hoặc ngưỡng tương đồng đang thay đổi. Nếu error rate và timeout tăng cùng lúc, cần điều tra dependency hoặc mạng.

Log nên có request ID hoặc trace ID, thời gian xử lý, loại kết quả, backend, index/collection logic và mã lỗi đã chuẩn hóa. Không ghi API key, token, toàn bộ nội dung tài liệu hoặc câu hỏi nhạy cảm nếu không có lý do và chính sách bảo vệ rõ ràng. Tránh dùng câu hỏi hoặc tenant ID có độ phân biệt cao làm label metric vì sẽ tạo cardinality lớn và có thể làm lộ dữ liệu.

## Những tình huống dễ chẩn đoán nhầm

**Danh sách rỗng bị coi là lỗi kết nối.** Ứng dụng retry liên tục và tăng tải dù truy vấn đã hoàn tất. Hãy biểu diễn no results thành trạng thái riêng.

**Timeout bị coi là không tìm thấy dữ liệu.** Người dùng nhận thông báo sai và dashboard ghi nhận chất lượng retrieval thấp giả tạo. Hãy giữ trạng thái unavailable hoặc timeout.

**Lỗi xác thực bị retry vô hạn.** Credential sai không tự sửa sau mỗi lần gọi. Hãy phát hiện lỗi cấu hình hoặc quyền và cảnh báo.

**Ngưỡng similarity quá cao.** Hệ thống hoạt động bình thường nhưng liên tục trả danh sách rỗng. Đánh giá phân bố điểm trên tập câu hỏi có nhãn trước khi thay ngưỡng.

**Bộ lọc metadata loại hết kết quả.** Kiểm tra filter được tạo từ security context, kiểu dữ liệu và quyền của tenant. Không bỏ filter quyền chỉ để làm xuất hiện kết quả.

**Circuit breaker mở nhưng giao diện nói không có tài liệu.** Trạng thái circuit open là dependency unavailable. Cần trả thông báo dịch vụ truy xuất tạm thời không khả dụng.

**Dùng mô hình chat để che lỗi retrieval.** Khi kho vector không truy cập được, mô hình vẫn có thể tạo câu trả lời trôi chảy từ kiến thức trong trọng số. Cần gắn nhãn chế độ trả lời hoặc từ chối khi nghiệp vụ yêu cầu bằng chứng.

## Ghi nhớ

Một danh sách Document rỗng sau khi truy vấn hoàn tất là kết quả hợp lệ: hệ thống không tìm thấy tài liệu phù hợp theo câu hỏi và điều kiện hiện tại. Exception, timeout hoặc lỗi kết nối cho biết thao tác truy xuất chưa hoàn thành và cần được phân loại riêng. Hãy chuẩn hóa lỗi của từng adapter, biểu diễn rõ `NoMatches` và `StoreUnavailable`, trả response API phù hợp, retry có giới hạn cho lỗi tạm thời và theo dõi riêng no-results rate với error rate. Điều này giúp RAG không nhầm sự thiếu bằng chứng với sự cố hạ tầng và tránh tạo câu trả lời như thể dữ liệu đã được truy xuất thành công.
