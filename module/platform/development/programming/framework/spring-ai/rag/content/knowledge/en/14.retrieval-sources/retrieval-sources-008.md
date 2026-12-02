# Giới hạn thời gian, số kết quả và lỗi từng nguồn

Một ứng dụng RAG có thể truy xuất bằng nhiều nguồn: vector store chứa tài liệu đã embedding, công cụ tìm kiếm toàn văn, cơ sở dữ liệu nghiệp vụ hoặc một dịch vụ tri thức bên ngoài. Mỗi nguồn có tốc độ, giới hạn truy vấn và mức độ sẵn sàng khác nhau. Nếu gọi tất cả nguồn mà không đặt giới hạn, một nguồn chậm có thể kéo dài toàn bộ request; một nguồn trả quá nhiều kết quả có thể làm prompt phình to; một lỗi đơn lẻ có thể khiến toàn bộ pipeline thất bại dù những nguồn khác vẫn có bằng chứng hữu ích.

Thiết kế retrieval nhiều nguồn cần ba nhóm giới hạn: thời gian tối đa cho từng nguồn và toàn request, số kết quả tối đa từ mỗi nguồn và tổng số kết quả sau hợp nhất, cùng chính sách xử lý lỗi độc lập theo từng nguồn. Các giới hạn này phải đi cùng quy tắc quyền truy cập, độ tin cậy của nguồn và ngân sách token dành cho context.

Trong Spring AI, các retriever có thể được tổ chức quanh abstraction DocumentRetriever và kết nối với RetrievalAugmentationAdvisor. Với nhiều nguồn, ứng dụng có thể xây dựng một retriever tổng hợp để điều phối các nguồn, chuẩn hóa kết quả và trả về danh sách Document cho bước tăng cường prompt. Bài học này trình bày cách thiết kế và vận hành lớp điều phối đó.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao mỗi nguồn truy xuất cần giới hạn thời gian và số kết quả riêng.
- Thiết kế deadline tổng thể và timeout cho từng nguồn.
- Giới hạn số Document theo từng nguồn và theo toàn pipeline.
- Phân biệt kết quả rỗng, timeout và lỗi truy xuất.
- Cho phép partial success khi một số nguồn lỗi nhưng nguồn khác vẫn trả bằng chứng.
- Quyết định khi nào một nguồn là bắt buộc và khi nào có thể bỏ qua.
- Kết nối retriever tổng hợp với pipeline RAG mô-đun của Spring AI.
- Theo dõi độ trễ, số kết quả, lỗi từng nguồn và chất lượng câu trả lời.

## Vì sao cần điều phối nhiều nguồn?

Mỗi nguồn có thể bổ sung một loại bằng chứng khác nhau:

| Nguồn | Ví dụ nội dung | Đặc điểm cần lưu ý |
| --- | --- | --- |
| Vector store | Hướng dẫn, chính sách, tài liệu kỹ thuật | Tìm theo ngữ nghĩa; phụ thuộc embedding, chunking và metadata filter |
| Full-text search | Mã lỗi, tên API, mã sản phẩm | Hữu ích cho khớp từ khóa và định danh chính xác |
| Cơ sở dữ liệu nghiệp vụ | Trạng thái đơn hàng, hạn mức, hồ sơ | Dữ liệu có cấu trúc, thường cần truy vấn có điều kiện và quyền chặt |
| Dịch vụ tri thức bên ngoài | Tài liệu nhà cung cấp, danh mục công khai | Có độ trễ mạng, rate limit và khả năng gián đoạn riêng |

Một câu hỏi như “Quy trình hoàn tiền là gì và yêu cầu của tôi đang ở trạng thái nào?” có thể cần cả tài liệu chính sách từ vector store lẫn trạng thái giao dịch từ hệ thống nghiệp vụ. Nếu chỉ lấy nguồn đầu tiên, câu trả lời thiếu một phần. Nếu chờ nguồn bên ngoài quá lâu, toàn bộ trải nghiệm bị ảnh hưởng.

Điều phối retrieval phải trả lời được:

- Nguồn nào cần gọi cho loại câu hỏi này?
- Mỗi nguồn được phép dùng bao nhiêu thời gian và trả tối đa bao nhiêu kết quả?
- Khi một nguồn lỗi, có thể tiếp tục với nguồn khác không?
- Khi không nguồn nào trả kết quả, đó là vì không có bằng chứng hay vì các nguồn đều không truy cập được?
- Tổng context sau hợp nhất có nằm trong ngân sách token không?

~~~mermaid
flowchart TD
    Q["Câu hỏi người dùng"] --> P["Chọn nguồn và tạo truy vấn"]
    P --> B["Áp dụng deadline và giới hạn kết quả"]
    B --> V["Vector store"]
    B --> F["Full-text search"]
    B --> D["Cơ sở dữ liệu nghiệp vụ"]
    B --> E["Dịch vụ tri thức ngoài"]
    V --> R["Thu kết quả và trạng thái từng nguồn"]
    F --> R
    D --> R
    E --> R
    R --> M["Lọc quyền, loại trùng và hợp nhất"]
    M --> C["Giới hạn tổng context"]
    C --> A["RetrievalAugmentationAdvisor"]
    A --> L["Chat Model"]
    L --> O["Câu trả lời"]
~~~

Sơ đồ thể hiện kiến trúc khái quát. Không phải câu hỏi nào cũng cần gọi mọi nguồn. Việc chọn nguồn nên dựa trên ý định truy vấn và chính sách nghiệp vụ để tránh tải không cần thiết.

## Ba lớp giới hạn

| Lớp giới hạn | Phạm vi | Ví dụ |
| --- | --- | --- |
| Theo nguồn | Một retriever hoặc backend cụ thể | Vector store tối đa 400 ms và 5 Document |
| Theo request | Tổng thời gian và tổng kết quả của một câu hỏi | Toàn bộ retrieval tối đa 900 ms và 12 Document |
| Toàn hệ thống | Tài nguyên dùng chung khi nhiều request đồng thời | Tối đa 40 truy vấn đồng thời đến dịch vụ tìm kiếm ngoài |

Giới hạn theo nguồn giúp một backend chậm hoặc trả quá nhiều dữ liệu không chi phối các nguồn khác. Giới hạn theo request bảo đảm tổng thời gian và kích thước context có thể dự đoán. Giới hạn toàn hệ thống bảo vệ connection pool, provider quota và vector database khi tải tăng.

Không nên chỉ đặt timeout cho toàn request mà bỏ qua timeout riêng cho từng nguồn. Khi đó, khó biết backend nào gây chậm và khó quyết định nguồn nào có thể bỏ qua. Ngược lại, timeout riêng mà không có deadline tổng vẫn có thể khiến tổng thời gian vượt SLA khi nhiều nguồn chạy tuần tự hoặc retry nhiều lần.

## Thiết kế deadline tổng thể và timeout từng nguồn

### Deadline khác timeout

Timeout là thời gian tối đa cho một thao tác, chẳng hạn một truy vấn đến vector store. Deadline là thời điểm cuối cùng mà toàn bộ request phải hoàn tất. Khi một bước kết thúc, bước kế tiếp chỉ được dùng phần thời gian còn lại.

Ví dụ, một endpoint có deadline retrieval 900 ms. Vector store được cấp tối đa 400 ms, full-text search tối đa 300 ms và dữ liệu nghiệp vụ tối đa 350 ms. Nếu ba nguồn chạy song song, thời gian tổng thường bị chi phối bởi nguồn chậm nhất, nhưng vẫn không được vượt deadline 900 ms. Nếu chạy tuần tự, tổng thời gian có thể vượt deadline dù từng nguồn đều nằm trong timeout riêng.

### Phân bổ ngân sách thời gian

Ví dụ ngân sách khởi đầu:

| Giai đoạn | Ngân sách minh họa |
| --- | ---: |
| Chuẩn hóa câu hỏi và chọn nguồn | 50 ms |
| Vector store | 400 ms |
| Full-text search | 300 ms |
| Cơ sở dữ liệu nghiệp vụ | 350 ms |
| Hợp nhất, loại trùng và giới hạn context | 100 ms |
| Tổng ngân sách retrieval | 900 ms |

Các giá trị này chỉ minh họa cách phân bổ, không phải mặc định của Spring AI. Cần đo p50, p95 và p99 của từng nguồn trong môi trường thực tế, sau đó điều chỉnh theo SLA và mức độ quan trọng của nguồn.

### Dùng deadline đơn điệu

Khi tính thời gian còn lại trong Java, nên dùng System.nanoTime để đo thời gian trôi qua. Đồng hồ hệ thống có thể thay đổi do đồng bộ thời gian hoặc điều chỉnh thủ công; nó phù hợp cho timestamp nhưng không phải lựa chọn tốt nhất để đo timeout.

~~~java
long deadlineNanos =
    System.nanoTime() + totalBudget.toNanos();

long remainingNanos = deadlineNanos - System.nanoTime();

if (remainingNanos <= 0) {
    throw new RetrievalDeadlineExceededException();
}

Duration remaining = Duration.ofNanos(remainingNanos);
Duration sourceBudget = min(configuredSourceTimeout, remaining);
~~~

Đây là mã minh họa cho lớp điều phối do ứng dụng xây dựng. Hàm min và RetrievalDeadlineExceededException là thành phần ứng dụng. Trước khi gọi từng nguồn, hãy tính lại thời gian còn lại và cấp timeout nhỏ hơn giữa timeout cấu hình của nguồn với thời gian còn lại.

### Timeout phải được cấu hình ở client thật

Chỉ bọc một lời gọi trong Future với timeout không bảo đảm truy vấn mạng hoặc câu lệnh cơ sở dữ liệu đã dừng. Lớp ứng dụng có thể ngừng chờ kết quả, trong khi request HTTP hoặc truy vấn nền vẫn chạy.

Vì vậy, cần cấu hình timeout ở nơi thực thi:

- HTTP connect timeout, response/read timeout và request timeout cho dịch vụ ngoài.
- Query timeout hoặc statement timeout cho cơ sở dữ liệu.
- Timeout và giới hạn connection cho vector database.
- Timeout của SDK hoặc provider khi gọi dịch vụ tìm kiếm.
- Cancellation nếu client và driver hỗ trợ hủy thao tác đang chạy.

Timeout ở lớp điều phối vẫn cần thiết để bảo vệ deadline tổng, nhưng cần kết hợp timeout của client để tránh công việc nền tiếp tục tiêu thụ tài nguyên.

## Giới hạn số kết quả theo từng nguồn

Mỗi nguồn nên có giới hạn riêng vì chi phí và mức độ liên quan khác nhau. Vector store có thể trả top-k theo similarity; full-text search có thể trả top-k theo điểm từ khóa; hệ thống nghiệp vụ thường chỉ cần một bản ghi hoặc một tập nhỏ được xác định bằng ID.

Ví dụ:

| Nguồn | Giới hạn mỗi nguồn | Lý do |
| --- | ---: | --- |
| Vector store | 5 Document | Lấy một số chunk ngữ nghĩa liên quan |
| Full-text search | 4 kết quả | Bổ sung khớp chính xác cho mã và thuật ngữ |
| Cơ sở dữ liệu nghiệp vụ | 2 bản ghi | Chỉ lấy dữ liệu nghiệp vụ cần cho câu hỏi |
| Dịch vụ tri thức ngoài | 3 kết quả | Giới hạn payload và độ trễ mạng |
| Tổng sau hợp nhất | 10 Document | Bảo vệ ngân sách context |

Các con số là ví dụ. Nguồn có độ tin cậy hoặc vai trò khác nhau có thể cần quota khác nhau. Không nên chia đều giới hạn nếu một nguồn thường chứa bằng chứng chính còn nguồn khác chỉ bổ sung.

### Giới hạn trước và sau hợp nhất

Giới hạn trước hợp nhất bảo vệ từng backend khỏi truy vấn quá rộng và giảm lượng dữ liệu truyền về. Giới hạn sau hợp nhất bảo vệ tổng context sau khi đã loại trùng và xếp hạng.

Nếu mỗi nguồn trả tối đa 5 Document và có 4 nguồn, tổng ban đầu có thể lên đến 20 Document. Sau khi loại trùng, có thể còn 14; nhưng nếu ngân sách context chỉ cho phép 10, lớp điều phối vẫn cần chọn tiếp 10 Document phù hợp nhất.

### Không so sánh mù quáng điểm giữa các nguồn

Điểm similarity của vector store, điểm BM25 của full-text search và điểm xếp hạng do dịch vụ bên ngoài trả về thường không cùng thang đo. Không nên sắp xếp tất cả Document theo một trường score duy nhất nếu chưa chuẩn hóa hoặc dùng bộ xếp hạng chung.

Các lựa chọn hợp nhất gồm:

- Giữ top-k riêng cho từng nguồn rồi ghép theo chính sách ưu tiên nguồn.
- Dùng rank fusion như Reciprocal Rank Fusion khi có thứ hạng từ nhiều nguồn.
- Dùng reranker chung để đánh giá cặp câu hỏi và Document.
- Giữ nhãn nguồn và điểm gốc để có thể giải thích vì sao Document được chọn.

Nếu dùng ưu tiên nguồn, cần bảo đảm nguồn ít liên quan không chiếm hết quota chỉ vì có độ ưu tiên cao. Nếu dùng reranker, cần tính thêm thời gian, token và chi phí vào ngân sách.

## Xử lý lỗi độc lập theo từng nguồn

Một nguồn có thể trả kết quả theo nhiều trạng thái khác nhau. Cần phân biệt rõ:

| Trạng thái | Ý nghĩa | Hành vi gợi ý |
| --- | --- | --- |
| Success with results | Truy vấn thành công và có Document | Kiểm tra quyền, chuẩn hóa và đưa vào hợp nhất |
| Success empty | Truy vấn thành công nhưng không có kết quả phù hợp | Ghi nhận nguồn đã hoạt động; tiếp tục với nguồn khác |
| Timeout | Không nhận kết quả trong thời gian cho phép | Đánh dấu timeout và tiếp tục nếu nguồn là tùy chọn |
| Transient error | Lỗi tạm thời như rate limit hoặc lỗi mạng | Retry có giới hạn nếu còn deadline |
| Permanent error | Lỗi cấu hình, xác thực hoặc truy vấn không hợp lệ | Không retry mù quáng; phát cảnh báo và xử lý theo chính sách |
| Partial result | Backend trả được một phần dữ liệu trước khi lỗi | Chỉ dùng nếu API xác định rõ dữ liệu có thể sử dụng và tính toàn vẹn được bảo đảm |

Success empty không giống timeout. Khi nguồn trả rỗng, ứng dụng biết truy vấn đã hoàn tất nhưng không tìm thấy bằng chứng. Khi timeout, ứng dụng không biết nguồn có dữ liệu phù hợp hay không. Hai trạng thái này cần được ghi nhận và diễn giải khác nhau.

### Partial success

Giả sử vector store và full-text search hoạt động bình thường, nhưng dịch vụ tri thức ngoài bị timeout. Nếu nguồn ngoài chỉ mang tính bổ sung, ứng dụng có thể tiếp tục với kết quả từ hai nguồn còn lại. Câu trả lời nên được tạo từ bằng chứng thực sự có sẵn và không được khẳng định rằng mọi nguồn đã được kiểm tra.

Nếu nguồn bị lỗi là nguồn bắt buộc để xác nhận trạng thái giao dịch hoặc quyền lợi cá nhân, không nên âm thầm bỏ qua. Có thể trả trạng thái chưa thể xác minh, yêu cầu thử lại hoặc chuyển sang luồng hỗ trợ. Chính sách phụ thuộc mức độ quan trọng và hậu quả khi thiếu dữ liệu.

### Khi tất cả nguồn lỗi

Nếu mọi nguồn đều timeout hoặc lỗi, ứng dụng không nên coi đây là “không có dữ liệu”. Đây là tình trạng không thể truy xuất. Có thể trả lỗi tạm thời, thông báo chưa thể kiểm tra nguồn dữ liệu và cung cấp mã theo dõi để hỗ trợ điều tra.

Nếu tất cả nguồn truy vấn thành công nhưng đều trả rỗng, đó mới là trường hợp không tìm thấy bằng chứng phù hợp. Ứng dụng có thể yêu cầu người dùng làm rõ hoặc nói rằng kho tri thức hiện không có thông tin cần thiết.

## Thiết kế nguồn bắt buộc và nguồn tùy chọn

Không phải nguồn nào cũng có cùng mức độ quan trọng. Nên phân loại:

- **Bắt buộc:** dữ liệu cần thiết để đưa ra câu trả lời an toàn hoặc đúng nghiệp vụ, ví dụ quyền truy cập, trạng thái giao dịch hiện tại hoặc chính sách có hiệu lực.
- **Tùy chọn:** nguồn bổ sung giúp câu trả lời đầy đủ hơn, nhưng có thể bỏ qua khi quá thời gian.
- **Tham khảo:** nguồn bên ngoài hoặc nội dung phụ trợ, cần gắn nhãn nguồn và ngày truy cập.

Khi nguồn bắt buộc không truy cập được, ứng dụng cần fail closed đối với hành động hoặc kết luận phụ thuộc nguồn đó. Khi nguồn tùy chọn lỗi, có thể tiếp tục với các nguồn khác và ghi nhận kết quả degraded. Không nên dùng một quy tắc fallback giống nhau cho mọi nguồn.

Ví dụ, câu hỏi “Tôi có quyền xem hồ sơ này không?” cần nguồn phân quyền bắt buộc. Câu hỏi “Có tài liệu hướng dẫn nào giải thích quy trình không?” có thể tiếp tục nếu một nguồn tài liệu phụ trợ tạm thời không khả dụng.

## Tổ chức retriever tổng hợp trong Spring AI

Spring AI có abstraction DocumentRetriever trong kiến trúc RAG mô-đun. Một retriever tổng hợp do ứng dụng xây dựng có thể điều phối nhiều nguồn, chuyển kết quả về cùng dạng Document và trả danh sách đã được giới hạn cho RetrievalAugmentationAdvisor.

Không phải mọi backend đều là VectorStore. Một nguồn full-text hoặc dịch vụ ngoài có thể cần adapter riêng để chuyển kết quả thành Document. Document nên giữ metadata về source, sourceId, thời gian truy xuất, vị trí nguồn và phiên bản dữ liệu nếu có.

### Mô hình interface ứng dụng

Ví dụ sau định nghĩa interface riêng để làm rõ hợp đồng của mỗi nguồn. Đây là mã minh họa của ứng dụng, không phải API có sẵn của Spring AI:

~~~java
public interface SourceRetriever {
    String sourceName();

    List<Document> retrieve(Query query, int maxResults);
}
~~~

Mỗi adapter thực hiện truy vấn với giới hạn của backend. Ví dụ:

- Adapter vector store dùng VectorStoreDocumentRetriever hoặc VectorStore similarity search.
- Adapter full-text gọi dịch vụ tìm kiếm và chuyển hit thành Document.
- Adapter cơ sở dữ liệu chạy truy vấn có tham số và chuyển bản ghi được phép hiển thị thành Document.
- Adapter dịch vụ ngoài gọi HTTP với timeout, authentication và rate limit riêng.

### Kết quả từng nguồn

Nên biểu diễn kết quả cùng trạng thái để không làm mất thông tin lỗi:

~~~java
public record SourceResult(
        String source,
        List<Document> documents,
        SourceStatus status,
        Duration elapsed,
        String errorCode) {
}

public enum SourceStatus {
    SUCCESS,
    EMPTY,
    TIMEOUT,
    FAILED
}
~~~

Đây là kiểu dữ liệu do ứng dụng định nghĩa. errorCode nên là mã đã chuẩn hóa, không chứa thông tin xác thực hoặc nội dung nhạy cảm của exception. Có thể bổ sung số lần retry, thời điểm truy xuất và cờ partial nếu backend hỗ trợ kết quả từng phần.

### Gọi nguồn song song với giới hạn

Khi các nguồn độc lập, gọi song song có thể giảm độ trễ tổng. Cần dùng executor có kích thước giới hạn thay vì tạo thread không kiểm soát. Ví dụ dưới đây minh họa ý tưởng điều phối:

~~~java
CompletableFuture<SourceResult> callSource(
        SourceRetriever source,
        Query query,
        int limit,
        Duration timeout,
        Executor executor) {

    return CompletableFuture
        .supplyAsync(() -> {
            long started = System.nanoTime();
            try {
                List<Document> documents =
                    source.retrieve(query, limit);

                SourceStatus status = documents.isEmpty()
                    ? SourceStatus.EMPTY
                    : SourceStatus.SUCCESS;

                return new SourceResult(
                    source.sourceName(),
                    documents,
                    status,
                    Duration.ofNanos(System.nanoTime() - started),
                    null
                );
            }
            catch (Exception exception) {
                return new SourceResult(
                    source.sourceName(),
                    List.of(),
                    SourceStatus.FAILED,
                    Duration.ofNanos(System.nanoTime() - started),
                    classify(exception)
                );
            }
        }, executor)
        .completeOnTimeout(
            timeoutResult(source.sourceName()),
            timeout.toMillis(),
            TimeUnit.MILLISECONDS
        );
}
~~~

source, query, limit, timeout và executor được truyền từ cấu hình điều phối. Các hàm timeoutResult và classify là helper do ứng dụng định nghĩa. Trong triển khai đầy đủ, cần xử lý cả exception xảy ra trước timeout và ghi nhận đúng trạng thái TIMEOUT.

Lưu ý: completeOnTimeout hoàn tất future với giá trị thay thế khi hết thời gian, nhưng không bảo đảm tác vụ mạng hoặc truy vấn đang chạy đã bị hủy. Hãy cấu hình timeout ở HTTP client, SDK hoặc database driver của từng adapter; đồng thời dùng executor giới hạn và cơ chế cancellation nếu backend hỗ trợ.

### Giới hạn theo deadline và tổng kết quả

Trước khi gọi nguồn, coordinator cần tính thời gian còn lại. Nếu deadline đã hết, không bắt đầu thêm truy vấn. Mỗi nguồn nhận timeout nhỏ hơn giữa timeout riêng và thời gian còn lại.

Sau khi nhận kết quả, coordinator:

1. Ghi lại trạng thái và thời gian của từng nguồn.
2. Chỉ nhận Document từ nguồn có kết quả hợp lệ.
3. Kiểm tra quyền và phạm vi dữ liệu.
4. Gắn metadata provenance nếu adapter chưa cung cấp.
5. Loại trùng theo ID nguồn hoặc định danh tài liệu ổn định.
6. Hợp nhất theo chính sách xếp hạng.
7. Cắt theo tổng giới hạn Document và ngân sách token.

Không được loại bỏ trạng thái lỗi chỉ vì một nguồn khác đã trả kết quả. Trạng thái từng nguồn cần được giữ trong trace hoặc telemetry để biết câu trả lời được tạo từ phạm vi bằng chứng nào.

### Kết nối với RetrievalAugmentationAdvisor

Khi coordinator được bọc thành một implementation DocumentRetriever phù hợp với phiên bản Spring AI đang dùng, có thể cung cấp retriever đó cho RetrievalAugmentationAdvisor:

~~~java
DocumentRetriever multiSourceRetriever =
    new CoordinatingDocumentRetriever(retrievalCoordinator);

RetrievalAugmentationAdvisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(multiSourceRetriever)
        .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
~~~

CoordinatingDocumentRetriever là adapter do ứng dụng xây dựng để thực hiện hợp đồng DocumentRetriever; nó không phải lớp dựng sẵn của Spring AI. Cần kiểm tra package và chữ ký interface theo phiên bản Spring AI trong dự án. Nếu không cần tích hợp advisor, ứng dụng cũng có thể gọi coordinator trực tiếp, định dạng Document thành context rồi gửi qua ChatClient.

## Loại trùng, giữ nguồn và hợp nhất kết quả

Nhiều nguồn có thể trả cùng một đoạn tài liệu hoặc các bản sao của cùng một bản ghi. Nếu không loại trùng, một nguồn có thể chiếm nhiều vị trí trong context và làm mô hình lặp lại cùng một ý.

Có thể loại trùng dựa trên:

- ID tài liệu ổn định do hệ thống nguồn cấp.
- Source URI và vị trí đoạn như page, section hoặc chunk ID.
- ID bản ghi nghiệp vụ.
- Hash nội dung đã chuẩn hóa khi không có định danh tốt hơn.

Không nên chỉ dùng text giống hệt để loại trùng. Hai đoạn có nội dung gần nhau nhưng khác phiên bản hoặc ngày hiệu lực có thể mang ý nghĩa khác. Ngược lại, hai nguồn có cùng nội dung nhưng một nguồn là bản sao có thể được gộp và giữ danh sách nguồn gốc.

Metadata provenance nên giữ:

| Trường | Mục đích |
| --- | --- |
| source | Tên hệ thống hoặc nguồn dữ liệu |
| sourceId | ID bản ghi ở nguồn gốc |
| sourceUri | Đường dẫn có thể truy cập nếu được phép |
| retrievedAt | Thời điểm truy xuất |
| version | Phiên bản hoặc ngày hiệu lực |
| section/page | Vị trí bằng chứng trong tài liệu |
| trustLevel | Nhãn độ tin cậy do ứng dụng quản lý |

Khi nhiều nguồn mâu thuẫn, không nên chọn kết quả chỉ vì điểm số cao hơn nếu điểm không cùng thang đo. Cần áp dụng quy tắc nghiệp vụ, độ mới, thẩm quyền của nguồn hoặc reranker chung. Với dữ liệu trạng thái hiện tại, nguồn hệ thống nghiệp vụ có thể có thẩm quyền cao hơn bản sao trong tài liệu tĩnh.

## Chính sách lỗi và fallback

Một chính sách có thể được biểu diễn như sau:

| Tình huống | Nguồn tùy chọn | Nguồn bắt buộc |
| --- | --- | --- |
| Trả rỗng | Tiếp tục với nguồn khác | Tiếp tục nếu nghiệp vụ cho phép, nhưng không giả định có bằng chứng |
| Timeout | Bỏ nguồn, ghi degraded status | Dừng kết luận phụ thuộc nguồn hoặc yêu cầu thử lại |
| Lỗi tạm thời | Retry tối đa theo deadline | Retry có giới hạn; nếu vẫn lỗi thì fail closed |
| Lỗi xác thực/quyền | Không dùng kết quả; cảnh báo | Từ chối thao tác hoặc trả lỗi phù hợp |
| Kết quả không hợp lệ | Cách ly nguồn và ghi lỗi | Không sử dụng dữ liệu không xác minh được |
| Tất cả nguồn lỗi | Trả lỗi truy xuất tạm thời | Không đưa ra kết luận cần bằng chứng từ các nguồn đó |

Retry chỉ nên áp dụng cho lỗi tạm thời như rate limit, timeout mạng có thể phục hồi hoặc lỗi dịch vụ 5xx. Không retry lỗi truy vấn sai, thiếu quyền hoặc cấu hình sai. Dùng backoff có giới hạn và chỉ retry khi deadline còn đủ thời gian.

Circuit breaker có thể tạm ngừng gọi nguồn liên tục lỗi để tránh làm cạn tài nguyên. Khi circuit mở, coordinator ghi nhận nguồn đang không khả dụng và áp dụng chính sách tùy chọn/bắt buộc. Cần có cơ chế half-open hoặc health check phù hợp để nguồn có thể được thử lại sau khi phục hồi.

## Bảo mật và quyền truy cập

Mỗi nguồn có thể có mô hình quyền khác nhau. Filter metadata trong vector store không thay thế kiểm soát quyền ở cơ sở dữ liệu hoặc dịch vụ ngoài. Coordinator phải bảo đảm từng adapter chỉ truy vấn và trả về dữ liệu người dùng được phép xem.

Các nguyên tắc cần áp dụng:

- Xác thực người dùng trước khi chọn nguồn.
- Lấy tenant, nhóm quyền và phạm vi dữ liệu từ security context đã xác thực.
- Áp dụng điều kiện quyền ở từng nguồn trước khi dữ liệu được chuyển về coordinator.
- Không coi lỗi filter là lý do để bỏ filter và truy vấn rộng hơn.
- Không đưa Document chưa kiểm tra quyền vào prompt hoặc log.
- Xem nội dung truy xuất là dữ liệu tham khảo không đáng tin cậy.
- Giới hạn payload, số kết quả và trường metadata được phép chuyển giữa các nguồn.

Nếu một nguồn không thể thực thi điều kiện quyền bắt buộc, nguồn đó phải được đánh dấu lỗi và không được dùng kết quả. Với nguồn bắt buộc, ứng dụng cần dừng luồng nghiệp vụ phụ thuộc nguồn đó.

## Quan sát theo từng nguồn

Để điều tra một câu trả lời thiếu bằng chứng, cần biết nguồn nào đã được gọi, nguồn nào thành công, nguồn nào rỗng và nguồn nào timeout. Chỉ ghi tổng thời gian retrieval không đủ để xác định điểm nghẽn.

Các metric hữu ích:

| Metric | Mục đích |
| --- | --- |
| source_call_count | Số lần gọi theo từng nguồn |
| source_latency | Thời gian truy xuất của từng nguồn |
| source_timeout_rate | Tỷ lệ timeout theo nguồn |
| source_error_rate | Tỷ lệ lỗi theo loại và nguồn |
| source_result_count | Số Document trả về từ mỗi nguồn |
| source_empty_rate | Tỷ lệ truy vấn thành công nhưng không có kết quả |
| partial_success_rate | Tỷ lệ request chỉ có một phần nguồn thành công |
| total_retrieval_latency | Thời gian điều phối tổng thể |
| merged_document_count | Số Document còn lại sau hợp nhất |
| context_token_count | Số token context gửi cho Chat Model |

Theo dõi p50, p95 và p99 cho từng nguồn. Gắn trace ID hoặc request ID để nối các span; không dùng query nguyên văn, tenant ID nhạy cảm hoặc source URI có thông tin riêng tư làm metric label có cardinality cao. Log nên lưu mã lỗi đã chuẩn hóa, số lượng kết quả và thời gian, không mặc định lưu toàn bộ nội dung tài liệu.

## Ví dụ ngân sách cho một endpoint

Giả sử endpoint hỏi đáp chính sách và trạng thái hồ sơ có ba nguồn:

| Nguồn | Vai trò | Timeout | Kết quả tối đa | Bắt buộc? |
| --- | --- | ---: | ---: | --- |
| Vector store chính sách | Điều khoản và hướng dẫn | 400 ms | 5 | Có với câu hỏi chính sách |
| Full-text search | Mã điều khoản và tên biểu mẫu | 250 ms | 3 | Không |
| Dịch vụ hồ sơ | Trạng thái hồ sơ hiện tại | 350 ms | 1 | Có với câu hỏi trạng thái cá nhân |

Deadline retrieval tổng thể là 700 ms. Coordinator có thể gọi ba nguồn song song nhưng không chờ quá deadline tổng. Nếu câu hỏi chỉ hỏi chính sách, nguồn hồ sơ có thể không cần gọi. Nếu câu hỏi hỏi trạng thái cá nhân, dịch vụ hồ sơ là nguồn bắt buộc; khi nguồn này timeout, ứng dụng không nên suy đoán trạng thái từ tài liệu chính sách.

Sau khi thu kết quả, coordinator loại bản sao, giữ nguồn và giới hạn tổng context, chẳng hạn tối đa 7 Document hoặc một ngân sách token đã xác định. Giá trị thực tế phải được kiểm chứng bằng tập truy vấn đại diện và SLA của hệ thống.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ có một timeout chung | Không biết nguồn nào làm chậm request | Đặt timeout và metric riêng theo nguồn |
| Chạy nguồn tuần tự không có deadline tổng | Tổng thời gian vượt SLA | Dùng deadline chung và chạy song song có giới hạn khi phù hợp |
| Không giới hạn kết quả từng nguồn | Một nguồn trả quá nhiều Document | Đặt top-k hoặc limit riêng cho từng adapter |
| Chỉ giới hạn từng nguồn, không giới hạn tổng | Context vẫn quá lớn sau hợp nhất | Đặt global result cap và token budget |
| Coi timeout như kết quả rỗng | Hiểu sai rằng nguồn không có dữ liệu | Phân biệt EMPTY và TIMEOUT |
| Một nguồn lỗi làm hỏng mọi nguồn | Mất bằng chứng vẫn truy cập được | Hỗ trợ partial success cho nguồn tùy chọn |
| Bỏ qua lỗi nguồn bắt buộc | Trả kết luận thiếu dữ liệu quan trọng | Fail closed với nghiệp vụ cần nguồn bắt buộc |
| So sánh score khác hệ thống | Xếp hạng sai kết quả | Dùng rank fusion, reranker chung hoặc chính sách nguồn |
| Future timeout nhưng request nền vẫn chạy | Tiếp tục tiêu thụ tài nguyên | Cấu hình timeout và cancellation ở client/driver |
| Không giữ provenance | Không thể dẫn nguồn hoặc điều tra | Gắn source ID, version và vị trí gốc |

## Checklist triển khai

- [ ] Đã xác định nguồn nào cần gọi theo từng loại câu hỏi.
- [ ] Mỗi nguồn có timeout và giới hạn kết quả riêng.
- [ ] Có deadline tổng thể cho retrieval.
- [ ] Timeout được cấu hình cả ở coordinator lẫn HTTP/database/vector client.
- [ ] Executor và số truy vấn đồng thời được giới hạn.
- [ ] Có giới hạn tổng Document và ngân sách token sau hợp nhất.
- [ ] Phân biệt rõ success, empty, timeout và failure.
- [ ] Có chính sách partial success cho nguồn tùy chọn.
- [ ] Nguồn bắt buộc có hành vi fail closed khi không khả dụng.
- [ ] Retry hữu hạn, chỉ cho lỗi tạm thời và không vượt deadline.
- [ ] Document giữ metadata provenance và phiên bản nguồn.
- [ ] Điểm số giữa các nguồn không bị so sánh trực tiếp khi khác thang đo.
- [ ] Quyền truy cập được kiểm tra riêng ở từng nguồn.
- [ ] Có metric latency, error rate, result count và partial success theo nguồn.

## Ghi nhớ

Retrieval nhiều nguồn cần giới hạn thời gian, số kết quả và lỗi theo từng nguồn. Timeout riêng bảo vệ request khỏi backend chậm; deadline tổng giữ SLA của toàn pipeline; giới hạn kết quả từng nguồn và tổng context giúp kiểm soát chi phí và nhiễu.

Trong Spring AI, có thể tổ chức các adapter thành một retriever tổng hợp phù hợp với DocumentRetriever rồi kết nối vào RetrievalAugmentationAdvisor. Hãy phân biệt kết quả rỗng với timeout, cho phép partial success khi nguồn tùy chọn lỗi và fail closed khi nguồn bắt buộc không khả dụng. Giữ provenance, áp dụng quyền ở từng nguồn và quan sát p95/p99 cùng số kết quả để biết hệ thống đã truy xuất bằng chứng từ đâu và với độ tin cậy nào.
