# Giới hạn số tác vụ đồng thời và điều tiết khi bên nhận xử lý chậm

Ứng dụng tìm kiếm ngữ nghĩa thường xử lý nhiều công việc nối tiếp nhau: nhận tài liệu, chia chunk, gọi EmbeddingModel để tạo vector, ghi dữ liệu vào VectorStore và phục vụ truy vấn tương đồng. Mỗi bước có năng lực xử lý và đặc điểm độ trễ riêng. Khi một thành phần phía sau chậm đi, các tác vụ phía trước vẫn tiếp tục gửi việc đến có thể làm hàng đợi tăng nhanh, chiếm hết bộ nhớ, giữ nhiều kết nối và khiến toàn bộ ứng dụng mất khả năng đáp ứng.

Giới hạn số tác vụ đồng thời và điều tiết (backpressure) giúp hệ thống giữ lượng công việc đang xử lý trong phạm vi có thể kiểm soát. Khi bên nhận chậm, bên gửi phải giảm tốc độ, xếp việc vào hàng đợi hữu hạn hoặc từ chối nhận thêm việc để người gọi thử lại sau. Mục tiêu là bảo vệ EmbeddingModel, VectorStore và tài nguyên của ứng dụng, đồng thời duy trì độ trễ có thể dự đoán.

Bài học này trình bày cách thiết kế giới hạn đồng thời cho pipeline embedding và vector search trong Spring AI, cách chọn kích thước hàng đợi, cách xử lý khi bên nhận chậm và cách đo lường để điều chỉnh trong môi trường thực tế.

## 1. Hiểu vấn đề khi tốc độ gửi vượt tốc độ xử lý

Giả sử một worker đọc tài liệu và tạo ra 500 chunk mỗi phút. Worker gửi các chunk đến dịch vụ embedding, sau đó chuyển vector sang VectorStore. Nếu EmbeddingModel xử lý được 400 chunk mỗi phút, lượng việc chờ sẽ tăng khoảng 100 chunk mỗi phút. Nếu VectorStore chỉ ghi được 250 vector mỗi phút, nút thắt lại nằm ở bước ghi dữ liệu. Tăng số worker ở phía trước không làm hệ thống nhanh hơn; nó chỉ khiến nhiều kết quả trung gian chờ trong bộ nhớ.

Các biểu hiện thường gặp:

- Số request đang chờ hoặc số tác vụ trong executor tăng liên tục.
- Bộ nhớ heap tăng do giữ văn bản chunk, embedding, metadata hoặc kết quả batch chưa ghi được.
- Kết nối HTTP, connection pool hoặc thread bị giữ lâu.
- Độ trễ p95 và p99 tăng mạnh dù tốc độ xử lý thành công không tăng.
- Nhà cung cấp embedding trả về 429 hoặc lỗi quá tải; VectorStore trả timeout hoặc ghi chậm.
- Retry làm lượng request tăng thêm, tạo vòng khuếch đại tải.
- Tác vụ ingest chiếm tài nguyên khiến truy vấn tìm kiếm trực tuyến bị chậm theo.

Nguyên nhân cốt lõi là tốc độ đưa việc vào lớn hơn tốc độ hoàn tất trong một khoảng thời gian đủ dài. Nếu hàng đợi không có giới hạn, hệ thống đang chuyển áp lực từ bên nhận sang bộ nhớ và thread của bên gửi. Backpressure làm cho áp lực được truyền ngược về nơi phát sinh công việc.

## 2. Phân biệt concurrency, throughput và rate limit

Ba khái niệm này liên quan nhưng giải quyết những giới hạn khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Concurrency | Số tác vụ đang thực hiện cùng một thời điểm | Tối đa 12 request embedding đang chạy |
| Throughput | Số tác vụ hoàn tất trong một đơn vị thời gian | 30 batch mỗi giây |
| Rate limit | Giới hạn tốc độ gửi theo thời gian | 600 request mỗi phút hoặc 100.000 token mỗi phút |

Giới hạn concurrency bảo vệ tài nguyên và năng lực xử lý đồng thời. Rate limit giúp tuân thủ hạn mức nhà cung cấp hoặc giới hạn của dịch vụ. Throughput là kết quả của kích thước tác vụ, độ trễ, concurrency và năng lực bên nhận. Chỉ đặt một trong ba giới hạn thường chưa đủ.

Ví dụ, một dịch vụ embedding có thể cho phép 20 request đồng thời nhưng chỉ cấp 600 request mỗi phút. Nếu mỗi request hoàn tất trong 100 ms, 20 request đồng thời có thể tạo tốc độ lý thuyết cao hơn hạn mức theo phút. Ngược lại, nếu mỗi request mất 5 giây, giới hạn 600 request mỗi phút có thể chưa đạt được dù concurrency đang thấp. Cần điều khiển cả số request đang chạy và tốc độ khởi tạo request.

Với embedding, còn phải theo dõi số token. Một request chứa 10 chunk ngắn và một request chứa 10 chunk dài có cùng số lượng phần tử nhưng mức tiêu thụ token rất khác nhau. Do đó, bộ điều tiết có thể cần ngân sách kép: request và token.

## 3. Dùng định luật Little để ước lượng concurrency ban đầu

Định luật Little mô tả mối quan hệ giữa số công việc trung bình trong hệ thống, tốc độ hoàn tất và thời gian lưu lại:

\[
L = \lambda \times W
\]

Phải thống nhất phạm vi đo của W: nếu W chỉ là thời gian xử lý backend thì L tương ứng với số tác vụ đang chạy; nếu W bao gồm cả thời gian chờ queue thì L bao gồm cả tác vụ đang chờ.

Trong đó:

- \(L\) là số tác vụ trung bình đang xử lý hoặc chờ trong phạm vi được đo.
- \(\lambda\) là tốc độ hoàn tất trung bình, tính theo tác vụ mỗi giây.
- \(W\) là thời gian trung bình một tác vụ nằm trong phạm vi đó.

Nếu một dịch vụ cần xử lý 24 request mỗi giây và thời gian xử lý trung bình là 0,5 giây, số request đang chạy trung bình xấp xỉ 12. Đây là điểm khởi đầu để thử nghiệm concurrency, không phải giá trị cấu hình mặc định cho mọi hệ thống.

Khi chọn giới hạn, cần xét thêm:

- Độ trễ p95/p99 và biến động theo thời điểm.
- Giới hạn concurrency, RPM, TPM và kích thước batch của nhà cung cấp.
- Số kết nối tối đa trong HTTP client và connection pool.
- CPU, heap, số thread và khả năng xử lý của VectorStore.
- Số replica ứng dụng cùng gọi một nhà cung cấp.
- Ngân sách độ trễ của request và thời gian chờ tối đa trong hàng đợi.

Không nên lấy p99 làm thời gian trung bình trong công thức Little rồi xem kết quả là giới hạn chính xác. Hãy dùng số liệu trung bình để ước lượng tải ổn định, sau đó kiểm thử với phân phối độ trễ thực tế và đặt giới hạn an toàn thấp hơn năng lực tối đa đã đo được.

Ví dụ, nếu mục tiêu là 24 request mỗi giây, thời gian xử lý trung bình 0,5 giây và giới hạn ban đầu là 12 request đồng thời, khi độ trễ tăng lên 1,5 giây thì năng lực hoàn tất có thể giảm đáng kể. Hàng đợi sẽ hấp thụ biến động ngắn hạn, nhưng không thể bù cho tình trạng quá tải kéo dài.

## 4. Đặt giới hạn riêng cho từng công đoạn

Pipeline của Spring AI có nhiều công đoạn với loại tài nguyên khác nhau. Không nên dùng một pool lớn chung cho tất cả công việc vì một công đoạn chậm có thể chiếm hết thread của công đoạn khác.

~~~mermaid
flowchart LR
    A["Nguồn tài liệu"] --> B["Hàng đợi ingest hữu hạn"]
    B --> C["Chunking và chuẩn hóa"]
    C --> D["EmbeddingModel<br/>giới hạn đồng thời E"]
    D --> Q["Hàng đợi vector hữu hạn"]
    Q --> V["VectorStore<br/>giới hạn đồng thời V"]
    V --> R["Hoàn tất và checkpoint"]
    U["Truy vấn trực tuyến"] --> QE["Embedding query<br/>bulkhead riêng"]
    QE --> S["VectorStore search<br/>pool/giới hạn riêng"]
    S --> O["Kết quả truy xuất"]
~~~

Nên xem xét ít nhất các giới hạn sau:

| Công đoạn | Tài nguyên cần bảo vệ | Cách giới hạn phù hợp |
|---|---|---|
| Nhận tài liệu | Request thread, bộ nhớ và dung lượng lưu job | Hạn mức request, hàng đợi bền vững, giới hạn kích thước |
| Chunking | CPU, heap và bộ nhớ văn bản | Worker pool hữu hạn, giới hạn kích thước tài liệu |
| Gọi EmbeddingModel | Hạn mức API, token, kết nối HTTP | Semaphore/bulkhead, rate limiter, batch có giới hạn |
| Ghi VectorStore | Kết nối DB, năng lực ghi và index | Pool riêng, batch hữu hạn, giới hạn số writer |
| Tìm embedding cho query | Ngân sách độ trễ và hạn mức API | Bulkhead truy vấn riêng, timeout ngắn |
| Similarity search | CPU, connection pool và độ trễ truy vấn | Giới hạn truy vấn đồng thời, timeout, giới hạn topK |

Đặc biệt, cần dành năng lực cho truy vấn trực tuyến. Nếu tác vụ ingest chiếm toàn bộ connection pool hoặc toàn bộ thread, người dùng có thể không tìm kiếm được dù dữ liệu vẫn đang được nạp. Có thể dùng executor, semaphore hoặc pool riêng cho ingest và query; đồng thời theo dõi tổng tải để tránh hai pool cộng lại vượt năng lực thực của backend.

## 5. Dùng hàng đợi hữu hạn và chính sách từ chối rõ ràng

Hàng đợi hữu hạn tạo ra một giới hạn rõ ràng cho lượng công việc chờ. Khi queue đầy, hệ thống phải có hành vi xác định: từ chối, tạm dừng nhận việc, hoặc chuyển việc sang kho bền vững có kiểm soát.

Một cấu hình executor minh họa:

~~~java
@Configuration
public class IngestionExecutorConfiguration {

    @Bean("embeddingExecutor")
    public ThreadPoolTaskExecutor embeddingExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(40);
        executor.setThreadNamePrefix("embedding-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }

    @Bean("vectorWriteExecutor")
    public ThreadPoolTaskExecutor vectorWriteExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("vector-write-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
~~~

Các con số trong ví dụ chỉ là cấu hình khởi đầu để minh họa. Cần đo thời gian gọi embedding, thời gian ghi VectorStore, kích thước batch và số replica trước khi chọn giá trị production.

Với ThreadPoolExecutor, khi số thread đang chạy đã đạt corePoolSize, tác vụ mới thường được đưa vào queue trước. Chỉ khi queue đầy, executor mới tăng số thread lên đến maxPoolSize. Vì vậy, queueCapacity 40 có thể khiến executor giữ 40 tác vụ chờ trước khi dùng các thread bổ sung. Nếu cần độ trễ chờ thấp, hãy chọn queue nhỏ và maxPoolSize phù hợp; đừng chỉ tăng maxPoolSize mà bỏ qua thứ tự hoạt động này.

AbortPolicy làm cho việc submit bị từ chối khi executor đã bão hòa. Ở tầng API, có thể chuyển tình huống này thành phản hồi 429 hoặc 503 kèm thông tin thử lại phù hợp. Với job ingest đã được ghi bền vững, worker có thể dừng lấy thêm job và để broker giữ việc chờ. Không nên bắt lỗi từ chối rồi âm thầm bỏ tác vụ.

CallerRunsPolicy đôi khi được dùng để tạo áp lực ngược vì thread gửi phải tự chạy tác vụ khi pool đầy. Tuy nhiên, nếu thread gửi là request thread của web server, việc này có thể làm cạn thread phục vụ request. Chỉ dùng khi đã xác định rõ thread nào có thể chạy tác vụ và thời gian chạy có giới hạn.

Hàng đợi trong bộ nhớ không thay thế hàng đợi bền vững. Nếu việc ingest phải sống sót qua restart, hãy ghi job vào broker hoặc cơ sở dữ liệu trước, sau đó worker lấy việc theo năng lực xử lý. Executor hữu hạn có thể điều tiết công việc bên trong từng worker.

## 6. Dùng semaphore hoặc bulkhead để giới hạn lời gọi đến backend

Executor giới hạn số tác vụ của một pool. Semaphore giới hạn số lời gọi đang chiếm một tài nguyên cụ thể, kể cả khi tác vụ đến từ nhiều luồng khác nhau. Đây là cách đơn giản để tạo bulkhead quanh EmbeddingModel hoặc VectorStore.

~~~java
@Component
public class BoundedEmbeddingGateway {

    private final EmbeddingModel embeddingModel;
    private final Semaphore permits = new Semaphore(12);

    public BoundedEmbeddingGateway(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public List<float[]> embed(List<String> chunks) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new CapacityExceededException(
                    "Embedding capacity is temporarily full"
                );
            }
            return embeddingModel.embed(chunks);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new EmbeddingInterruptedException(ex);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
~~~

Ví dụ minh họa cách bọc lời gọi EmbeddingModel bằng semaphore. Các exception trong ví dụ là exception của ứng dụng. Thời gian chờ 200 ms và 12 permits cần được cấu hình theo ngân sách độ trễ và hạn mức thực tế.

Đối với VectorStore, có thể áp dụng cùng nguyên tắc quanh thao tác add hoặc similaritySearch. Nên dùng semaphore riêng cho embedding và ghi vector để backend chậm ở một công đoạn không chiếm hết permits của công đoạn khác.

Semaphore ở trên chỉ giới hạn trong một instance JVM. Nếu chạy 5 replica, mỗi replica có 12 permits thì tổng số lời gọi đồng thời có thể lên đến 60. Nếu nhà cung cấp áp dụng quota ở cấp tài khoản hoặc toàn cụm, cần chia ngân sách cho các replica hoặc dùng rate limiter phân tán. Khi số replica thay đổi tự động, cần tính lại ngân sách để tổng concurrency không vượt giới hạn.

Bulkhead có thể giới hạn theo tenant hoặc nhóm ưu tiên. Ví dụ, một tenant gửi batch lớn không nên chiếm toàn bộ permits khiến các tenant khác phải chờ. Có thể kết hợp quota theo tenant, giới hạn toàn hệ thống và hàng đợi có trọng số. Cần tránh tạo một semaphore cho mỗi tenant mà không có giới hạn số lượng tenant, vì chính cấu trúc quản lý cũng có thể tăng không kiểm soát.

## 7. Kết hợp concurrency với rate limiter và ngân sách token

Concurrency limit ngăn quá nhiều request cùng chạy; rate limiter kiểm soát tốc độ tạo request mới. Với nhà cung cấp embedding, nên theo dõi cả request per minute (RPM) và token per minute (TPM), cũng như giới hạn kích thước input và batch.

Một luồng xử lý có thể theo thứ tự:

1. Ước lượng số token hoặc lấy số token từ bước tokenize nếu có.
2. Kiểm tra batch không vượt giới hạn input của mô hình.
3. Xin ngân sách request và token từ rate limiter.
4. Xin permit từ bulkhead.
5. Gọi EmbeddingModel trong timeout đã định.
6. Trả permit ngay sau khi lời gọi kết thúc.
7. Ghi metric về token, thời gian và kết quả.

Nếu chưa có token count chính xác trước khi gọi, có thể dùng ước lượng bảo thủ và điều chỉnh bằng số liệu phản hồi của nhà cung cấp. Khi batch bị chia nhỏ, cần giữ quan hệ giữa chunk và source để ghi kết quả đúng vị trí.

Không nên giữ permit trong suốt thời gian chờ queue hoặc chờ rate limiter. Permit đại diện cho một lời gọi đang sử dụng năng lực backend; giữ nó khi chưa gửi request sẽ làm giảm concurrency thực tế. Hãy lấy permit sát thời điểm gọi và luôn release trong finally.

Khi nhận phản hồi 429 hoặc Retry-After, hệ thống nên trì hoãn request theo thời gian được yêu cầu và giảm tốc độ gửi. Retry ngay lập tức sẽ làm tình trạng quá tải nghiêm trọng hơn. Rate limiter cục bộ ở mỗi replica cũng có thể vượt quota tổng khi nhiều replica chạy cùng lúc; cần phân bổ quota hoặc điều phối tập trung khi quota được chia sẻ.

## 8. Thiết kế backpressure cho pipeline ingest nhiều giai đoạn

Một pipeline có thể chia thành các stage độc lập: đọc nguồn, chunking, embedding và ghi vector. Mỗi stage có worker và queue hữu hạn riêng. Hàng đợi giữa các stage giúp hấp thụ biến động ngắn, nhưng khi stage sau chậm, queue của nó tăng đến ngưỡng thì stage trước phải dừng nhận thêm việc.

~~~mermaid
flowchart TD
    A["Job store / broker"] --> B["Consumer có prefetch giới hạn"]
    B --> C["Chunk workers"]
    C --> Q1["Queue embedding<br/>capacity hữu hạn"]
    Q1 --> E["Embedding workers<br/>bulkhead + rate limit"]
    E --> Q2["Queue vector write<br/>capacity hữu hạn"]
    Q2 --> V["VectorStore writers<br/>bulkhead"]
    V --> P["Checkpoint và ack job"]
    Q2 -->|Đạt high watermark| H["Tạm dừng nhận thêm embedding"]
    H --> E
    V -->|Lỗi tạm thời| R["Retry có backoff"]
    R --> Q2
~~~

Các nguyên tắc quan trọng:

- Consumer chỉ lấy số message vừa đủ với năng lực worker và queue kế tiếp. Tránh prefetch hàng nghìn message rồi giữ trong heap.
- Khi queue vector write đạt high watermark, giảm hoặc tạm dừng consumer của stage embedding.
- Khi queue trở lại low watermark, tiếp tục nhận việc. Dùng hai ngưỡng khác nhau giúp tránh trạng thái pause/resume liên tục khi queue dao động quanh một ngưỡng.
- Mỗi stage chỉ ack job khi checkpoint bền vững đã được ghi theo quy tắc xử lý của pipeline.
- Nếu queue nội bộ đầy, worker không lấy thêm job từ broker; broker trở thành vùng chờ bền vững.
- Nếu một batch ghi VectorStore thất bại một phần, ghi nhận chunk nào đã hoàn tất để retry không tạo bản ghi trùng hoặc làm mất kết quả.

Với hệ thống dùng Kafka, RabbitMQ hoặc một broker khác, cách pause consumer, prefetch và ack phụ thuộc API của broker. Nguyên tắc chung vẫn là không lấy nhiều việc hơn lượng hệ thống có thể xử lý hoặc lưu trữ an toàn. Với pipeline chạy trong một JVM, có thể dùng BlockingQueue có capacity cố định và producer block hoặc từ chối khi queue đầy.

Không nên để queue giữa các stage giữ các đối tượng embedding lớn trong thời gian dài. Có thể lưu kết quả trung gian vào kho bền vững và chỉ đưa ID job hoặc manifest qua queue. Cách này giảm heap nhưng tăng I/O; cần cân đối theo kích thước vector, số chunk và khả năng của kho lưu trữ.

## 9. Điều tiết theo từng luồng công việc: ingest và truy vấn

Ingest thường là công việc nền, có thể chờ lâu hơn và xử lý theo batch. Truy vấn tìm kiếm thường nằm trên đường đi của người dùng và có ngân sách độ trễ ngắn hơn. Hai loại công việc nên có giới hạn và mức ưu tiên riêng.

| Thuộc tính | Ingest | Truy vấn trực tuyến |
|---|---|---|
| Mục tiêu | Hoàn tất khối lượng lớn ổn định | Trả kết quả nhanh |
| Chờ đợi | Có thể chờ trong durable queue | Chỉ chờ trong ngân sách request |
| Batch | Có thể lớn hơn, nhưng phải giới hạn | Thường nhỏ |
| Khi quá tải | Dừng nhận thêm job hoặc trì hoãn | Từ chối sớm, giảm tải hoặc fallback |
| Retry | Có thể retry bền vững | Giới hạn chặt theo deadline |
| Ưu tiên tài nguyên | Nền, có quota | Được bảo vệ bằng pool/bulkhead riêng |

Ví dụ, khi VectorStore chậm, hệ thống có thể giảm số writer ingest xuống 2 nhưng vẫn giữ một phần connection và concurrency cho similarity search. Nếu truy vấn cũng đang quá tải, API nên từ chối sớm theo chính sách hoặc trả trạng thái suy giảm đã được thiết kế. Không nên để request nằm chờ vô hạn trong queue.

Nếu EmbeddingModel được dùng chung cho cả embedding tài liệu và embedding query, hãy tách quota logic hoặc bulkhead để ingest không chiếm hết năng lực query. Trong trường hợp nhà cung cấp chỉ có một quota chung, cần phân bổ quota ưu tiên và giới hạn ingest theo phần ngân sách còn lại.

## 10. Đặt timeout, deadline và retry có giới hạn

Timeout xác định thời gian tối đa một thao tác được phép chiếm tài nguyên. Deadline là thời điểm cuối cùng mà toàn bộ công việc phải hoàn tất. Nếu chỉ đặt timeout riêng cho từng lần gọi mà không có deadline tổng, chuỗi retry có thể kéo dài vượt quá thời gian người dùng hoặc job chấp nhận.

Một request truy vấn có thể có ngân sách 800 ms. Nếu lấy 200 ms chờ permit, 300 ms gọi embedding và 250 ms similarity search, tổng đã là 750 ms, chưa tính serialization và network. Hệ thống phải phân bổ ngân sách cho từng bước và dừng khi deadline không còn đủ.

Retry chỉ phù hợp với lỗi tạm thời như timeout mạng, 429 hoặc một số lỗi 5xx. Dùng exponential backoff kèm jitter, giới hạn số lần thử và tổng thời gian retry. Với Retry-After, tôn trọng thời gian server yêu cầu; nếu thời gian chờ vượt deadline của truy vấn thì trả lỗi phù hợp hoặc chuyển job nền sang trạng thái chờ.

Không retry lỗi dữ liệu không hợp lệ, sai dimension, sai cấu hình hoặc request vượt giới hạn kích thước mà chưa sửa nguyên nhân. Không tạo vòng retry lồng nhau ở HTTP client, SDK, service và job worker nếu chưa tính tổng số lần gọi có thể phát sinh.

Với ingest, dùng ID ổn định cho source, version và chunk. Nếu timeout xảy ra sau khi VectorStore đã ghi nhưng trước khi ứng dụng nhận phản hồi, kết quả có thể ở trạng thái chưa rõ. Khi retry, cần upsert theo ID hoặc kiểm tra trạng thái để tránh ghi trùng. Không tăng concurrency để bù cho retry đang tích tụ.

## 11. Xử lý khi queue đầy hoặc bên nhận chậm

Hành vi khi bão hòa phải được thiết kế trước:

| Tình huống | Hành động |
|---|---|
| Queue ingest còn chỗ | Nhận job và ghi nhận ID |
| Queue gần high watermark | Giảm tốc độ consumer, cảnh báo sớm |
| Queue đầy | Dừng nhận thêm hoặc trả 429/503 |
| Embedding provider trả 429 | Tôn trọng Retry-After, giảm tốc độ và retry có giới hạn |
| VectorStore ghi chậm | Giảm writer, tạm dừng stage trước khi queue đạt giới hạn |
| Hết connection pool | Không tạo thêm thread chờ; giới hạn concurrency và xem lại pool |
| Một tenant gửi tải đột biến | Áp quota tenant và giữ phần năng lực cho tenant khác |
| Backend lỗi kéo dài | Mở circuit breaker, giữ job bền vững hoặc chuyển trạng thái chờ |

Với API nhận tài liệu, có hai cách phổ biến:

**Xử lý đồng bộ:** API chỉ nhận request nếu có chỗ xử lý ngay hoặc có chỗ trong hàng đợi hữu hạn. Nếu không, trả 429 hoặc 503 để client thử lại theo hướng dẫn. Không nên trả 200 khi job chưa được lưu bền vững.

**Tiếp nhận bất đồng bộ:** API ghi job vào broker hoặc database trước, trả mã job sau khi lưu thành công. Worker xử lý theo năng lực hiện tại. Nếu kho job cũng đạt giới hạn dung lượng hoặc quota, API phải từ chối nhận thêm và cung cấp thông tin thử lại.

Không dùng một queue vô hạn để tránh phải từ chối request. Hàng đợi vô hạn chỉ trì hoãn thời điểm hệ thống thất bại và thường khiến lỗi trở nên khó phục hồi hơn.

## 12. Ví dụ phối hợp executor, batch và VectorStore

Đoạn mã sau minh họa cách đưa một batch tài liệu vào VectorStore bằng executor hữu hạn. Trong ứng dụng thật, cần bổ sung checkpoint bền vững, xử lý rejection và quản lý kết quả từng chunk:

~~~java
public class IngestionService {

    private final VectorStore vectorStore;
    private final Executor vectorWriteExecutor;

    public IngestionService(
            VectorStore vectorStore,
            @Qualifier("vectorWriteExecutor") Executor vectorWriteExecutor) {
        this.vectorStore = vectorStore;
        this.vectorWriteExecutor = vectorWriteExecutor;
    }

    public CompletableFuture<Void> indexBatch(List<Document> chunks) {
        return CompletableFuture.runAsync(() -> {
            // VectorStore đã được cấu hình EmbeddingModel phù hợp.
            // add() thực hiện embedding và lưu các Document trong tác vụ có giới hạn.
            vectorStore.add(chunks);
        }, vectorWriteExecutor);
    }
}
~~~

Ví dụ trên chọn cách để VectorStore đã được cấu hình EmbeddingModel tự tạo embedding khi gọi add; toàn bộ thao tác nằm trong tác vụ của executor ghi vector có giới hạn. Nếu ứng dụng muốn tách riêng stage embedding và stage ghi vector, hãy gọi EmbeddingModel qua BoundedEmbeddingGateway, lưu checkpoint kết quả và dùng adapter ghi vector của backend có khả năng nhận vector đã tính sẵn. Không gọi lại VectorStore.add theo cách khiến EmbeddingModel chạy lần thứ hai cho cùng batch.

Điểm cần chú ý là việc tạo CompletableFuture không tự tạo backpressure. Nếu gọi indexBatch liên tục và chỉ giữ future trong một danh sách lớn, ứng dụng vẫn có thể tạo vô hạn tác vụ chờ. Lớp gọi phải giới hạn số future đang hoạt động, dùng semaphore hoặc submit qua queue hữu hạn. Khi executor từ chối, job cần được giữ trong durable queue hoặc chuyển trạng thái retry; không được bỏ qua lỗi.

Nếu embedding và ghi VectorStore là hai stage riêng, nên lưu kết quả hoặc checkpoint giữa hai stage để không phải gọi lại EmbeddingModel khi chỉ bước ghi vector thất bại. Với hệ thống đơn giản, có thể để VectorStore quản lý embedding qua cấu hình EmbeddingModel và giới hạn lời gọi ở adapter phù hợp. Hãy chọn một đường đi nhất quán để tránh tạo embedding lặp.

## 13. Chọn batch size và giới hạn bộ nhớ

Batch lớn có thể giảm overhead network và tăng hiệu quả của backend, nhưng cũng làm tăng thời gian xử lý một lần, lượng dữ liệu trong heap và tác động khi batch lỗi. Batch nhỏ dễ retry và phân phối công việc hơn nhưng có thể làm tăng số request.

Khi chọn batch size, cần xem xét:

- Giới hạn số input hoặc token của embedding model.
- Kích thước văn bản trung bình và phân phối kích thước chunk.
- Kích thước vector theo số chiều và kiểu dữ liệu.
- Giới hạn request body, timeout và kích thước batch của VectorStore.
- Thời gian ghi và khả năng retry từng phần.
- Heap cần giữ cho chunk, embedding, metadata và kết quả trung gian.

Nên giới hạn đồng thời theo cả số batch và tổng kích thước dữ liệu. Ví dụ, 8 batch × 100 chunk có thể tạo 800 embedding cùng tồn tại trong bộ nhớ. Nếu mỗi vector có 1.536 chiều dạng float32, riêng phần số thực đã xấp xỉ 6 KB mỗi vector, chưa tính object, metadata và chuỗi. Khi cộng chunk text và cấu trúc collection, bộ nhớ thực tế cao hơn đáng kể.

Nếu backend hỗ trợ batch insert, hãy đo throughput và latency ở nhiều batch size. Chọn điểm mà throughput cải thiện nhưng p95, heap và thời gian retry vẫn nằm trong ngân sách. Không mặc định batch lớn nhất là tối ưu.

## 14. Theo dõi tín hiệu để phát hiện quá tải

Chỉ theo dõi CPU và memory là chưa đủ. Cần metric cho từng hàng đợi và từng backend:

| Nhóm metric | Metric nên theo dõi | Dấu hiệu cần chú ý |
|---|---|---|
| Executor | active threads, pool size, queue depth, rejected tasks | Queue tăng và rejection xuất hiện |
| Bulkhead | permits đang dùng, số lần acquire timeout | Permits thường xuyên cạn |
| Rate limiter | request/token budget, số lần throttled | Gần chạm quota liên tục |
| EmbeddingModel | latency p50/p95/p99, 429, 5xx, timeout, token rate | Latency và throttling cùng tăng |
| VectorStore | write latency, search latency, lỗi batch, connection wait | Ghi chậm hoặc pool cạn |
| Pipeline | job age, chunk pending, thời gian mỗi stage | Tuổi job tăng dù worker vẫn hoạt động |
| JVM | heap, GC pause, thread count | Heap và GC tăng cùng queue |
| API | accepted, rejected, 429/503, request latency | Tỷ lệ từ chối tăng hoặc latency vượt SLO |

Theo dõi độ tuổi của phần tử cũ nhất trong queue thường hữu ích hơn chỉ nhìn queue depth. Queue có 100 job nhưng được xử lý nhanh có thể bình thường; queue có 10 job nhưng job cũ nhất đã chờ 20 phút cho thấy pipeline đang bị nghẽn.

Đặt cảnh báo theo xu hướng và ngưỡng:

- Queue depth vượt high watermark trong một khoảng thời gian.
- Tuổi job cũ nhất vượt thời gian chờ cho phép.
- Rejection hoặc acquire timeout tăng đột ngột.
- Embedding 429/5xx vượt tỷ lệ lỗi mục tiêu.
- VectorStore write p95 vượt ngân sách.
- Heap hoặc GC tăng cùng với queue depth.
- Số job hoàn tất thấp hơn số job nhận trong nhiều cửa sổ liên tiếp.

Không gắn sourceId, tenantId hoặc document ID làm nhãn metric có cardinality cao. Dùng log hoặc trace có kiểm soát để điều tra một job cụ thể; metric nên dùng nhãn có tập giá trị hữu hạn như stage, backend, result và tenant tier.

## 15. Quy trình điều chỉnh giới hạn trong thực tế

Nên điều chỉnh theo một vòng lặp có đo lường:

1. Đo throughput và latency cơ sở của EmbeddingModel, VectorStore và từng stage khi chạy riêng.
2. Chạy tải hỗn hợp với batch size và kích thước tài liệu gần dữ liệu thực tế.
3. Tăng concurrency từng bước nhỏ, giữ nguyên các tham số khác để quan sát thay đổi.
4. Dừng tăng khi throughput không còn cải thiện, p95/p99 tăng nhanh, quota bị chạm hoặc backend bắt đầu timeout.
5. Đặt giới hạn vận hành thấp hơn điểm bão hòa và giữ headroom cho biến động tải.
6. Tạo tải chậm có chủ đích ở VectorStore để xác minh queue hữu hạn truyền backpressure về stage embedding.
7. Tắt hoặc làm chậm một backend trong thời gian ngắn để kiểm tra retry, circuit breaker, durable queue và khả năng phục hồi.
8. Lặp lại phép đo khi số replica, model, kích thước vector, index hoặc cấu hình connection pool thay đổi.

Nên thử cả tình huống nhiều request nhỏ, ít request rất lớn, tenant có tải đột biến, quota provider giảm và replica ứng dụng tăng. Kiểm thử ở một instance không phản ánh chính xác concurrency toàn cụm.

## 16. Các lỗi thiết kế thường gặp

- **Dùng queue không giới hạn:** heap tăng dần và hệ thống chỉ thất bại muộn hơn.
- **Chỉ tăng thread pool:** số tác vụ đồng thời tăng nhưng backend vẫn có cùng năng lực, khiến lỗi và timeout nhiều hơn.
- **Dùng chung executor cho ingest và query:** ingest có thể chiếm toàn bộ thread, làm request người dùng bị chậm.
- **Chỉ giới hạn concurrency ở từng replica:** tổng tải vượt quota khi số replica tăng.
- **Giữ permit trong lúc chờ rate limit hoặc queue:** giảm năng lực thực tế mà không bảo vệ backend tốt hơn.
- **Retry ngay khi nhận 429:** tạo thêm tải đúng lúc nhà cung cấp đang yêu cầu giảm tốc.
- **Ack job trước khi ghi checkpoint:** khi worker dừng, công việc có thể mất dù broker đã xóa message.
- **Tạo future không giới hạn:** executor có queue hữu hạn nhưng tầng gọi vẫn giữ một số lượng lớn future và dữ liệu đầu vào.
- **Không tách giới hạn embedding và vector write:** một backend chậm làm nghẽn mọi công đoạn.
- **Không theo dõi queue age:** phát hiện nghẽn muộn dù số lượng queue chưa quá lớn.

## 17. Checklist triển khai

- [ ] Đã đo latency và throughput riêng của EmbeddingModel, VectorStore write và similarity search.
- [ ] Đã xác định concurrency, RPM, TPM và giới hạn batch của từng backend.
- [ ] Executor có core size, max size và queue capacity hữu hạn.
- [ ] Có chính sách rejection rõ ràng và không âm thầm bỏ job.
- [ ] Có bulkhead riêng cho embedding, vector write và query trực tuyến.
- [ ] Đã tính concurrency tổng trên tất cả replica.
- [ ] Rate limiter xét cả request và token khi nhà cung cấp có quota tương ứng.
- [ ] Consumer prefetch và số tác vụ đang chạy không vượt năng lực xử lý phía sau.
- [ ] Queue có high/low watermark và cơ chế pause/resume hoặc từ chối nhận thêm.
- [ ] Retry có backoff, jitter, giới hạn số lần và tôn trọng Retry-After.
- [ ] Timeout từng bước nằm trong deadline tổng của request hoặc job.
- [ ] Job ingest có ID ổn định, checkpoint và khả năng retry an toàn.
- [ ] Có metric về queue depth, queue age, active workers, rejection, latency và throttling.
- [ ] Đã kiểm thử khi VectorStore chậm, EmbeddingModel trả 429 và queue đạt giới hạn.
- [ ] Tài nguyên dành cho truy vấn trực tuyến được bảo vệ khi ingest tăng tải.

Giới hạn tác vụ đồng thời và backpressure là một phần của thiết kế năng lực xử lý cho hệ thống embedding và vector search. Khi từng công đoạn có giới hạn phù hợp, hàng đợi có dung lượng hữu hạn và trạng thái bão hòa được xử lý rõ ràng, ứng dụng Spring AI có thể tiếp tục vận hành ổn định khi nhà cung cấp embedding hoặc VectorStore chậm, đồng thời tránh để tải nền làm ảnh hưởng đến truy vấn của người dùng.
