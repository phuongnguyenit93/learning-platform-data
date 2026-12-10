# Executor queue tăng không giới hạn

Executor queue là nơi giữ các tác vụ đã được nhận nhưng chưa có worker thực thi. Trong ứng dụng Java, một hàng đợi không có giới hạn dung lượng có thể làm hệ thống trông như vẫn nhận request bình thường trong lúc năng lực xử lý đã bị vượt quá. Tác vụ tiếp tục tích lũy, thời gian chờ tăng, heap bị giữ bởi các đối tượng task và cuối cùng JVM có thể gặp áp lực bộ nhớ, garbage collection kéo dài hoặc OutOfMemoryError. Khi đó, một phụ thuộc chậm hoặc một đợt tải tăng ngắn có thể biến thành sự cố kéo dài.

Bài học thuộc chương **JVM và ứng dụng Java**, trong module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Module tập trung vào kiểm thử độ tin cậy qua SLI/SLO, chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố; người học cần xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và xác minh bằng chứng phục hồi theo RTO/RPO. Chủ đề này giúp nhận biết rủi ro của executor queue không giới hạn, thiết kế cơ chế admission và backpressure, rồi kiểm thử khả năng giữ ổn định khi tải vượt năng lực xử lý.

Sau bài học, người học có thể:

- Giải thích vì sao hàng đợi executor không giới hạn làm che giấu quá tải và tăng áp lực heap.
- Hiểu cách ThreadPoolExecutor kết hợp corePoolSize, maximumPoolSize và work queue.
- Chọn queue có giới hạn, rejection policy và cơ chế backpressure phù hợp.
- Ước lượng dung lượng queue theo throughput, thời gian chờ và bộ nhớ mỗi task.
- Thiết kế fault injection và soak test để phát hiện queue tăng kéo dài.
- Đo SLI/SLO, xác minh xử lý task sau restart hoặc failover và đánh giá RTO/RPO.

## 1. Executor queue hoạt động như thế nào

Executor nhận task từ caller và phân phối cho các worker thread. Khi worker sẵn sàng, nó lấy task từ queue và thực thi. Queue vì vậy tách thời điểm nhận công việc khỏi thời điểm công việc thực sự được xử lý.

Với ThreadPoolExecutor, luồng quyết định phổ biến có thể hiểu như sau:

1. Nếu số worker đang chạy nhỏ hơn corePoolSize, executor có thể tạo worker mới để chạy task.
2. Khi đã đạt corePoolSize, executor ưu tiên đưa task vào work queue.
3. Nếu queue không nhận thêm task, executor mới thử tạo worker đến maximumPoolSize.
4. Nếu không thể xếp hàng hoặc tạo thêm worker, executor áp dụng rejection handler.

Điểm quan trọng là queue ảnh hưởng trực tiếp đến việc pool có tăng số worker hay không. Với queue không giới hạn, bước đưa task vào queue gần như luôn thành công khi bộ nhớ còn đủ. Vì vậy, maximumPoolSize thường không giúp tăng worker vượt corePoolSize trong trường hợp này: executor tiếp tục xếp task thay vì tạo thêm worker.

Ví dụ, Executors.newFixedThreadPool thường dùng số worker cố định cùng một LinkedBlockingQueue không giới hạn. Khi tốc độ nhận task cao hơn tốc độ xử lý, số task chờ có thể tăng liên tục dù số thread vẫn ổn định.

### Queue không giới hạn và queue có giới hạn

| Loại queue | Hành vi | Rủi ro hoặc lợi ích |
| --- | --- | --- |
| LinkedBlockingQueue không chỉ định capacity | Dung lượng lý thuyết rất lớn, giới hạn thực tế chủ yếu là bộ nhớ | Dễ tích lũy task và gây áp lực heap |
| LinkedBlockingQueue có capacity | Chỉ nhận đến số phần tử đã cấu hình | Khi đầy, executor có thể tăng worker đến maximumPoolSize rồi reject |
| ArrayBlockingQueue | Queue mảng có dung lượng cố định | Dung lượng rõ ràng, bộ nhớ queue dễ dự đoán |
| SynchronousQueue | Không lưu task chờ; cần có worker nhận trực tiếp | Tạo áp lực lên khả năng tạo worker hoặc rejection; không phải giải pháp tự động cho mọi tải |

Queue không giới hạn không có nghĩa là queue có thể chứa vô hạn trong thực tế. Nó chỉ có nghĩa ứng dụng không đặt một giới hạn admission hữu ích; giới hạn cuối cùng thường là heap, bộ nhớ native hoặc giới hạn tiến trình.

## 2. Vì sao queue tăng không giới hạn gây sự cố

Khi tốc độ đến của task lớn hơn tốc độ hoàn tất trong một khoảng thời gian đủ dài, backlog tăng. Nếu không có giới hạn, executor tiếp tục nhận task và giữ các đối tượng liên quan trong heap.

Các task thường giữ tham chiếu đến:

- Request hoặc payload đầu vào.
- Context người dùng, metadata, trace và logging context.
- Đối tượng kết quả hoặc callback.
- Buffer, collection hoặc dữ liệu đã giải mã.
- Các đối tượng service và dữ liệu ứng dụng được capture trong lambda hoặc anonymous class.

Vì queue giữ tham chiếu đến task, garbage collector không thể thu hồi các đối tượng còn được task tham chiếu. Một task có payload lớn có thể chiếm nhiều bộ nhớ hơn nhiều so với kích thước object task nhìn thấy trong profiler.

### Chuỗi suy giảm thường gặp

1. Một dependency chậm làm thời gian xử lý mỗi task tăng.
2. Worker hoàn tất ít task hơn trong mỗi giây.
3. Caller vẫn submit task theo tốc độ cũ.
4. Queue tăng và giữ thêm object trong heap.
5. Heap occupancy cao làm GC chạy thường xuyên hoặc pause lâu.
6. Worker và request thread mất thêm thời gian, throughput tiếp tục giảm.
7. Latency và timeout tăng; client retry làm tốc độ đến tăng thêm.
8. JVM cạn heap hoặc dịch vụ mất khả năng đáp ứng.

Đây là một vòng lặp khuếch đại: dependency chậm tạo backlog; backlog làm GC và latency xấu hơn; timeout và retry lại tăng tải lên hệ thống.

### Hệ quả đối với người dùng và vận hành

- Request được chấp nhận nhưng hoàn tất quá muộn so với deadline nghiệp vụ.
- Tác vụ hết giá trị khi đến lượt chạy, ví dụ cập nhật trạng thái hoặc gửi thông báo trễ.
- Heap tăng dần, GC pause tăng và nguy cơ OutOfMemoryError cao hơn.
- Thread pool nhìn bề ngoài vẫn hoạt động vì worker đều bận, nhưng phần lớn request đang chờ.
- Khi restart, các task chỉ nằm trong bộ nhớ có thể bị mất.
- Sau khi dependency phục hồi, backlog lớn dồn xuống dependency tạo đợt quá tải thứ hai.

Vì vậy, tỷ lệ submit thành công không phải là thước đo đủ tốt cho sức khỏe executor. Cần đo thời gian chờ, queue depth, tỷ lệ reject và kết quả hoàn tất nghiệp vụ.

## 3. Định lượng tốc độ đến, năng lực xử lý và dung lượng queue

Một queue chỉ hữu ích khi hấp thụ burst có giới hạn. Nếu tốc độ đến trung bình lớn hơn năng lực xử lý trong thời gian dài, mọi queue hữu hạn cuối cùng cũng đầy; queue không giới hạn chỉ trì hoãn thời điểm hệ thống thể hiện quá tải.

Gọi:

- λ là tốc độ task đến, tính bằng task/giây.
- μ là tốc độ xử lý tổng thể, tính bằng task/giây.
- Q là số task đang chờ trong queue.
- C là số worker có thể chạy đồng thời.
- S là thời gian xử lý trung bình của một task.

Ước lượng đơn giản năng lực xử lý là:

    μ ≈ C / S

Nếu λ lớn hơn μ, backlog tăng xấp xỉ theo chênh lệch λ - μ trong khoảng tải ổn định. Thời gian gần đúng để queue có dung lượng Q đầy là:

    fill_time ≈ Q / (λ - μ)

Đây là mô hình đơn giản để lập kế hoạch; tải thực tế có burst, task có thời gian xử lý khác nhau và dependency có thể thay đổi năng lực.

### Ví dụ tính dung lượng

Giả sử một executor có 20 worker. Mỗi task cần trung bình 200 ms CPU/worker time và không bị giới hạn bởi dependency khác. Throughput lý thuyết gần đúng là:

    μ ≈ 20 / 0.2 = 100 tasks/second

Nếu hệ thống nhận 130 task/giây trong lúc đó, backlog tăng khoảng 30 task/giây. Queue dung lượng 600 task có thể đầy sau khoảng:

    fill_time ≈ 600 / (130 - 100) = 20 seconds

Kết quả này cho thấy queue 600 chỉ hấp thụ được burst ngắn. Nó không giải quyết được tình trạng tải kéo dài cao hơn năng lực.

### Chọn queue theo ngân sách thời gian chờ

Queue capacity nên dựa trên thời gian chờ tối đa mà nghiệp vụ chấp nhận. Nếu executor xử lý tổng cộng μ task/giây và queue có Q task đang chờ, ước lượng thô thời gian chờ của task cuối hàng là:

    queue_wait ≈ Q / μ

Do đó, nếu ngân sách chờ là W giây, có thể bắt đầu ước lượng:

    Q <= μ * W

Sau đó cần kiểm tra bằng tải thực tế và phân bố latency. Task có thời gian xử lý dài hoặc không đồng nhất làm ước lượng đơn giản này kém chính xác.

### Chọn queue theo ngân sách bộ nhớ

Nếu một task giữ trung bình M byte dữ liệu sống, dung lượng queue Q có thể giữ xấp xỉ:

    queued_memory ≈ Q * M

Trong thực tế, M cần được đo bằng heap dump hoặc profiling với payload đại diện, tính cả object graph được tham chiếu. Nên dùng phân vị cao như p95/p99 để đánh giá task lớn, cộng thêm phần heap dành cho request đang chạy, cache, framework và GC overhead.

Queue capacity cần đồng thời thỏa hai giới hạn:

- Thời gian chờ không vượt ngân sách nghiệp vụ.
- Bộ nhớ do task đang chờ không chiếm hết heap khả dụng.

Nếu hai giới hạn cho ra dung lượng rất nhỏ, cần tăng năng lực xử lý, giảm kích thước task, giảm tốc độ submit hoặc chuyển công việc sang hàng đợi bền vững có kiểm soát.

## 4. Cấu hình ThreadPoolExecutor có giới hạn

Một cấu hình cơ bản nên xác định rõ corePoolSize, maximumPoolSize, queue capacity, thread factory và rejection handler. Giá trị phải được chọn từ phép đo tải, không sao chép nguyên xi từ ví dụ.

Ví dụ Java:

    int core = 8;
    int max = 16;
    int queueCapacity = 200;

    BlockingQueue<Runnable> queue =
        new ArrayBlockingQueue<>(queueCapacity);

    ThreadPoolExecutor executor = new ThreadPoolExecutor(
        core,
        max,
        30,
        TimeUnit.SECONDS,
        queue,
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy()
    );

Với queue có giới hạn, khi queue đầy, executor có thể tạo thêm worker đến maximumPoolSize. Nếu đã đạt giới hạn worker và queue vẫn đầy, rejection handler được gọi.

Các tham số cần xem xét:

- **corePoolSize:** số worker cơ sở. Đặt quá thấp làm throughput thấp; quá cao làm tăng thread, stack memory và context switching.
- **maximumPoolSize:** giới hạn worker tối đa khi queue đầy. Tăng quá cao có thể làm CPU, database connection hoặc dependency bị quá tải.
- **queue capacity:** số task được phép chờ. Cần phù hợp với deadline và bộ nhớ.
- **keepAliveTime:** thời gian worker vượt core có thể ở trạng thái idle trước khi bị thu hồi, nếu cấu hình cho phép.
- **allowCoreThreadTimeOut:** có cho phép worker core timeout khi idle hay không.
- **ThreadFactory:** đặt tên thread, handler lỗi uncaught và thuộc tính cần thiết để quan sát.
- **RejectedExecutionHandler:** định nghĩa cách ứng dụng phản ứng khi không còn năng lực nhận task.

### Lựa chọn rejection policy

| Policy | Hành vi | Khi cân nhắc | Rủi ro cần kiểm thử |
| --- | --- | --- | --- |
| AbortPolicy | Ném RejectedExecutionException | Khi caller có thể xử lý từ chối rõ ràng | Nếu không bắt và ánh xạ đúng, request có thể thành lỗi 500 không có hướng dẫn |
| CallerRunsPolicy | Thread submit tự chạy task nếu executor chưa shutdown | Khi muốn tạo backpressure đồng bộ và caller có thể chịu việc chạy task | Có thể chặn event loop, request thread hoặc thread quan trọng |
| DiscardPolicy | Bỏ task mới bị reject | Chỉ với task có thể bỏ theo nghiệp vụ và có cơ chế đo/ghi nhận riêng | Mất công việc âm thầm |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit task mới | Chỉ khi task cũ có thể bị thay thế theo ngữ nghĩa rõ ràng | Bỏ tác vụ quan trọng hoặc phá thứ tự xử lý |

Không có rejection policy phù hợp cho mọi workload. Với giao dịch quan trọng, bỏ task âm thầm thường không chấp nhận được. CallerRunsPolicy có thể tạo backpressure, nhưng nếu caller là event loop của web server hoặc thread xử lý callback nhạy thời gian, nó có thể làm nghẽn toàn bộ luồng. Cần kiểm tra loại thread submit trước khi chọn.

Một lựa chọn thường dùng là AbortPolicy kết hợp với xử lý từ chối ở tầng ứng dụng: trả lỗi quá tải có ý nghĩa, đưa request vào một queue bền vững khác nếu hợp đồng cho phép, hoặc yêu cầu caller retry sau khoảng thời gian phù hợp. Không được tự động retry vô hạn khi nhận rejection.

## 5. Backpressure và admission control

Backpressure làm chậm hoặc từ chối công việc mới khi hệ thống không còn năng lực xử lý. Admission control quyết định task nào được phép vào executor. Hai cơ chế này giúp backlog có giới hạn và đưa tín hiệu quá tải đến caller sớm.

Các cách triển khai phổ biến:

- Giới hạn số request đồng thời trước khi submit task.
- Dùng semaphore để giới hạn số công việc đang chạy và đang chờ.
- Giới hạn queue theo dependency hoặc loại nghiệp vụ.
- Trả lỗi 429 hoặc 503 với thông tin retry phù hợp khi dịch vụ quá tải.
- Dùng token bucket hoặc rate limiter để giới hạn tốc độ đến.
- Ưu tiên workload quan trọng bằng executor hoặc queue riêng, tránh một loại task chiếm toàn bộ năng lực.
- Dùng deadline và loại bỏ task đã hết hạn trước khi thực thi nếu nghiệp vụ cho phép.

### Từ chối sớm tốt hơn chờ vô hạn

Nếu task cần hoàn tất trong hai giây nhưng queue dự kiến khiến nó phải chờ mười giây, nhận task vào queue chỉ tạo ra một lời hứa mà hệ thống không thể thực hiện. Từ chối sớm cho phép caller phản ứng trong deadline, giảm bộ nhớ bị giữ và ngăn task hết giá trị tiếp tục tiêu thụ tài nguyên.

Tuy nhiên, từ chối sớm cũng cần được thiết kế theo hợp đồng. Với thao tác có side effect, caller cần biết request đã được tiếp nhận hay chưa. Nếu submit đã được ghi nhận ở một hệ thống bền vững nhưng executor từ chối xử lý, cần có trạng thái operation và quy trình retry/đối soát. Không được trả một lỗi mơ hồ khiến client tạo thao tác mới.

### Tách workload

Không nên để tác vụ gửi email, báo cáo nền và xử lý giao dịch quan trọng dùng chung một queue nếu thời gian chạy và mức độ ưu tiên khác nhau. Một workload dài có thể chiếm worker và làm task ngắn bị chờ. Tách executor giúp giới hạn blast radius, nhưng tổng số thread, connection và queue của toàn JVM vẫn phải được tính chung.

## 6. Tác vụ hết hạn, hủy và tính đúng đắn nghiệp vụ

Một task chờ lâu có thể không còn hữu ích khi được lấy ra khỏi queue. Ví dụ, một tác vụ làm mới trạng thái giao diện có thể bị thay thế bởi tác vụ mới hơn; một lệnh thanh toán hoặc cập nhật sổ cái thì không thể tự ý bỏ.

Task nên có deadline hoặc thời điểm hết hiệu lực rõ ràng nếu nghiệp vụ hỗ trợ. Trước khi thực thi, worker có thể kiểm tra task còn hạn hay không. Việc loại bỏ task hết hạn cần:

- Ghi nhận lý do và số lượng task bị loại.
- Phân biệt task có thể bỏ với task cần bù hoặc chuyển trạng thái.
- Không bỏ qua thao tác đã được xác nhận tiếp nhận mà không cập nhật trạng thái operation.
- Bảo đảm hủy không đua với lúc worker bắt đầu thực thi.
- Dùng idempotency để retry an toàn khi caller không biết task đã bắt đầu hay chưa.

Một queue in-memory trong executor không phải là kho lưu trữ bền vững. Khi JVM crash hoặc container bị kill, task chưa chạy và task đang chạy có thể mất trạng thái. Nếu công việc cần sống qua restart, hãy lưu ý định công việc vào database/outbox hoặc message broker bền vững trước khi xác nhận đã tiếp nhận. Executor khi đó chỉ là tầng thực thi, còn nguồn sự thật là bản ghi bền vững.

## 7. JVM, garbage collection và khả năng quan sát

Queue tăng không giới hạn thường thể hiện qua nhiều tín hiệu cùng lúc:

- Heap used và old generation tăng theo thời gian.
- Tỷ lệ allocation và object retained tăng.
- GC frequency, GC pause hoặc concurrent cycle tăng.
- Số task trong queue tăng nhưng completed task rate không tăng tương ứng.
- Task wait time tăng; request latency p95/p99 xấu đi.
- Số worker active gần maximum hoặc tất cả core thread luôn bận.
- CPU có thể cao do GC hoặc thấp nếu worker đang chờ dependency.
- Số request timeout và retry tăng.

Không nên chỉ dựa vào heap occupancy. Queue có thể tăng trong khi heap còn nhiều; đó là tín hiệu sớm để xử lý trước khi JVM chạm giới hạn. Ngược lại, heap tăng cũng có thể do cache hoặc memory leak khác, nên cần kết hợp queue metric và heap profiling.

### Metric executor nên thu thập

| Metric | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| Queue size | Số task đang chờ | Phát hiện backlog tăng |
| Queue remaining capacity | Sức chứa còn lại | Cảnh báo gần bão hòa |
| Queue wait time | Thời gian từ submit đến lúc worker bắt đầu | Đo trải nghiệm chờ thực tế |
| Active thread count | Số worker đang thực thi | Xác định mức sử dụng pool |
| Pool size / largest pool size | Số worker hiện tại và đỉnh | Kiểm tra khả năng scale |
| Completed task count | Tổng task đã hoàn tất | Đo throughput |
| Rejected task count | Số task bị từ chối | Đo quá tải và admission |
| Task execution time | Thời gian thực thi | Phát hiện dependency hoặc workload chậm |
| Heap used / GC pause | Áp lực bộ nhớ và GC | Liên kết backlog với suy giảm JVM |

Nên ghi queue wait time bằng đồng hồ monotonic để tránh sai lệch khi wall clock được điều chỉnh. Với metric, tránh dùng task ID hoặc user ID làm label vì cardinality có thể tăng rất cao. Đưa định danh chi tiết vào log hoặc trace.

### Cảnh báo hữu ích

- Queue size tăng liên tục trong nhiều cửa sổ đo.
- Queue remaining capacity giảm xuống dưới ngưỡng.
- Queue wait p95/p99 vượt ngân sách nghiệp vụ.
- Rejection rate tăng hoặc completed rate thấp hơn arrival rate kéo dài.
- Heap occupancy và GC pause tăng cùng queue depth.
- Worker active luôn ở mức tối đa trong khi backlog vẫn tăng.
- Số task hết hạn hoặc bị bỏ tăng.

Cảnh báo nên xét xu hướng và thời lượng, không chỉ một mẫu tức thời. Một burst ngắn có thể làm queue tăng nhưng tự giảm sau đó; xu hướng tăng liên tục là dấu hiệu năng lực không theo kịp tải.

## 8. Thiết kế kiểm thử fault injection và soak test

Kiểm thử cần chứng minh queue không tăng vô hạn khi dependency chậm, tải vượt năng lực hoặc worker bị gián đoạn. Trước khi chạy, xác định tải nền, giới hạn tài nguyên, dữ liệu thử nghiệm, điều kiện dừng và cách khôi phục.

### Quy trình kiểm thử

1. Ghi baseline: arrival rate, completion rate, queue depth, queue wait, active threads, heap, GC, CPU và dependency latency.
2. Tạo workload đại diện với task ngắn, task dài và payload có kích thước thực tế.
3. Tăng tải theo từng mức để tìm điểm queue bắt đầu tăng.
4. Tiêm độ trễ hoặc lỗi vào dependency mà task sử dụng.
5. Xác minh queue có giới hạn, rejection/backpressure hoạt động và request không chờ quá deadline.
6. Khôi phục dependency, theo dõi tốc độ drain backlog và tải được gửi lại xuống dependency.
7. Restart một worker hoặc instance trong môi trường thử nghiệm để xác minh task in-memory và task bền vững được xử lý đúng.
8. Chạy soak test qua nhiều chu kỳ tải để phát hiện backlog tích lũy, heap tăng và GC suy giảm.
9. Đối chiếu số task đã nhận, hoàn tất, từ chối, hết hạn, replay và còn pending.
10. Lưu bằng chứng và đánh giá theo SLI/SLO, RTO/RPO.

### Ma trận fault injection

| Kịch bản | Tác động có thể tạo ra | Điều cần xác minh |
| --- | --- | --- |
| Arrival rate cao hơn throughput | Queue tăng dần | Queue dừng ở capacity, admission/rejection phát tín hiệu |
| Dependency chậm | Task giữ worker lâu | Bulkhead và timeout giới hạn tài nguyên; queue không tăng vô hạn |
| Dependency từ chối kết nối | Task retry hoặc thất bại | Retry có giới hạn; không tạo retry storm |
| Burst ngắn | Queue tăng tạm thời | Queue hấp thụ burst và drain về baseline sau đó |
| Burst kéo dài | Năng lực bị vượt trong nhiều phút | Hệ thống từ chối hoặc điều tiết trước khi heap suy giảm |
| Task payload lớn | Mỗi task giữ nhiều heap | Memory budget vẫn được tôn trọng; cảnh báo xuất hiện sớm |
| Task chạy lâu hoặc bị treo | Worker không quay lại pool | Timeout, cancellation hoặc isolation giới hạn ảnh hưởng |
| Caller submit nhanh hơn năng lực | Queue gần đầy | Rejection policy và backpressure hoạt động đúng |
| Restart JVM khi queue có task | Task in-memory có thể mất | Công việc bền vững được phục hồi; task chưa xác nhận không bị coi là hoàn tất |
| Failover khi đang xử lý task | Task có thể chạy lại ở instance khác | Idempotency ngăn side effect trùng |
| Tải phục hồi sau outage | Backlog được drain cùng traffic mới | Drain rate không làm dependency quá tải trở lại |
| Soak test dài hạn | Backlog hoặc heap có thể tăng chậm | Queue, heap, GC và latency ổn định trong thời gian thử nghiệm |

Một lần thử nghiệm chỉ hợp lệ nếu tải hoặc lỗi đã tạo ra điều kiện dự kiến. Nếu dependency không thực sự chậm hoặc arrival rate chưa vượt throughput, không thể dùng kết quả đó để kết luận executor chịu được quá tải.

## 9. SLI/SLO và tiêu chí chấp nhận

Chỉ đo request submit thành công có thể che giấu việc task nằm chờ rất lâu. Cần đo từ lúc nhận task đến lúc hoàn tất, đồng thời đo tỷ lệ từ chối và trạng thái pending.

| SLI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Task completion rate | Task hoàn tất đúng hạn / task được chấp nhận | Đo kết quả thực tế của workload |
| Queue wait latency | p95/p99 từ submit đến lúc bắt đầu | Đo độ trễ do backlog |
| Queue saturation | Queue size / queue capacity | Đo mức gần đầy |
| Rejection rate | Task bị reject / tổng submit attempt | Đo mức quá tải được phát hiện |
| Task execution latency | p95/p99 thời gian thực thi | Phân biệt chờ queue với xử lý chậm |
| Backlog drain time | Thời gian từ khi tải giảm đến khi queue về mức bình thường | Đo khả năng hồi phục |
| Expired/cancelled task rate | Task hết hạn hoặc bị hủy / task đã nhận | Đo công việc mất giá trị khi chờ |
| Heap and GC health | Heap occupancy, allocation, GC pause | Đo tác động lên JVM |
| Unknown/pending operation count | Thao tác chưa có kết quả cuối sau lỗi hoặc restart | Theo dõi tác động nghiệp vụ |

SLO cần nêu rõ cửa sổ đo, loại task, deadline và cách tính mẫu số. Ví dụ, một workload có thể yêu cầu phần lớn task hợp lệ bắt đầu trong một ngân sách chờ và hoàn tất trong deadline; queue không vượt dung lượng đã định; tỷ lệ task mất hoặc trùng phải bằng 0 theo bất biến nghiệp vụ. Ngưỡng cụ thể cần lấy từ yêu cầu dịch vụ và baseline.

Tiêu chí chấp nhận kiểm thử nên gồm:

- Queue có giới hạn hữu hiệu và không tiếp tục tăng vượt capacity.
- Rejection hoặc backpressure xuất hiện theo chính sách khi hệ thống bão hòa.
- Queue wait và task execution latency nằm trong ngân sách đã định.
- Heap, GC pause và thread count ổn định qua soak test.
- Một workload chậm không làm cạn tài nguyên của workload quan trọng khác.
- Khi dependency phục hồi, backlog drain có kiểm soát và không gây overload thứ cấp.
- Task đã nhận được đối chiếu đúng sau restart/failover; không mất hoặc nhân đôi side effect ngoài quy tắc.

## 10. Restart, failover và bằng chứng RTO/RPO

Executor queue trong bộ nhớ chỉ tồn tại trong vòng đời JVM. Nếu tiến trình crash, container bị thay thế hoặc node failover, task chưa được lấy khỏi queue có thể biến mất. Task đang chạy có thể bị dừng giữa chừng. Vì vậy cần phân biệt:

- **Task chỉ nằm trong in-memory queue:** có thể mất khi JVM dừng đột ngột.
- **Task đang chạy:** có thể đã tạo side effect nhưng chưa ghi nhận hoàn tất.
- **Task được lưu bền vững:** có thể được worker khác tiếp tục sau restart nếu trạng thái và lease được quản lý đúng.
- **Task đã hoàn tất nhưng ACK bị mất:** có thể được gửi lại; cần idempotency hoặc deduplication.

Với công việc quan trọng, nên ghi nhận ý định xử lý trong database/outbox hoặc broker bền vững trước khi trả xác nhận tiếp nhận. Worker lấy task theo cơ chế lease/claim có thời hạn, ghi trạng thái và kết quả bằng transaction phù hợp. Khi worker chết, lease hết hạn để task được tiếp nhận lại. Side effect cần idempotent để lần chạy lại không tạo kết quả trùng.

### Xác minh RTO

RTO không nên dừng ở thời điểm JVM khởi động lại hoặc health check chuyển xanh. Cần đo đến khi executor nhận task mới, xử lý backlog theo tốc độ an toàn và luồng nghiệp vụ quan trọng trở lại SLO.

Ghi lại:

- Thời điểm phát hiện queue tăng hoặc JVM suy giảm.
- Thời điểm bắt đầu giảm tải hoặc từ chối task mới.
- Thời điểm restart/failover hoàn tất.
- Thời điểm worker nhận task trở lại.
- Thời điểm backlog về mức chấp nhận được.
- Thời điểm task quan trọng trở lại deadline và SLO.

### Xác minh RPO

RPO cần xác định số lượng hoặc khoảng công việc đã được xác nhận tiếp nhận nhưng bị mất sau restore/failover. Không dùng riêng queue size trước crash làm bằng chứng, vì queue in-memory có thể không được lưu bền vững.

Hãy đối chiếu:

- ID của task đã được xác nhận tiếp nhận trước sự cố.
- Bản ghi durable task hoặc outbox đã commit.
- Task đang chạy và trạng thái side effect ở hệ thống đích.
- Task đã hoàn tất nhưng chưa ghi ACK.
- Task được replay sau phục hồi và kết quả deduplication.

Nếu một task chỉ tồn tại trong in-memory queue mà không có bản ghi bền vững, hệ thống không thể chứng minh task đó được phục hồi sau crash. Đây là giới hạn thiết kế cần được phản ánh trong RPO và hợp đồng nghiệp vụ.

## 11. Những lỗi thường gặp

- **Dùng queue không giới hạn để tránh reject:** backlog chỉ bị trì hoãn đến khi heap hoặc deadline cạn. Hãy đặt capacity theo thời gian chờ và memory budget.
- **Tăng maximumPoolSize nhưng vẫn dùng queue không giới hạn:** executor tiếp tục enqueue sau corePoolSize nên worker có thể không tăng như mong đợi. Hãy hiểu thứ tự queue và worker của ThreadPoolExecutor.
- **Chọn queue capacity chỉ theo số task:** task có payload lớn có thể giữ heap nhiều hơn dự kiến. Hãy đo retained memory.
- **Retry khi queue đã đầy:** tải tăng thêm trong lúc hệ thống đang quá tải. Hãy giới hạn retry và trả tín hiệu backpressure.
- **Dùng CallerRunsPolicy trên event loop:** thread xử lý kết nối có thể bị chặn bởi task nền. Hãy xác định thread submit trước khi chọn policy.
- **Dùng DiscardPolicy cho công việc quan trọng:** task bị mất mà caller không biết. Hãy có kết quả từ chối rõ ràng và audit.
- **Chỉ theo dõi queue size:** không biết task chờ bao lâu hoặc worker có hoàn tất được không. Hãy đo queue wait và completion rate.
- **Chạy tất cả workload trên một executor:** task dài có thể chặn task quan trọng. Hãy tách workload và tính tổng tài nguyên.
- **Coi in-memory queue là hàng đợi bền vững:** crash làm mất task chưa chạy. Hãy dùng outbox hoặc broker cho công việc cần khôi phục.
- **Drain backlog tối đa ngay sau outage:** dependency có thể quá tải lần nữa. Hãy giới hạn tốc độ drain và cân bằng với traffic mới.

## 12. Bài tập vận dụng

Một dịch vụ Java nhận request tạo báo cáo và gửi thông báo. Cả hai loại task dùng chung một fixed thread pool với queue không giới hạn. Khi database chậm, task báo cáo giữ worker lâu; request mới vẫn được submit thành công nhưng queue tăng liên tục. Heap occupancy và GC pause tăng, sau đó một instance bị restart. Sau khi khởi động lại, một số thông báo không rõ đã gửi hay chưa.

Hãy thiết kế kế hoạch xử lý và kiểm thử, trả lời:

1. Vì sao maximumPoolSize không giúp pool tăng worker trong cấu hình fixed thread pool dùng queue không giới hạn?
2. Cần đo những dữ liệu nào để chọn queue capacity theo ngân sách chờ và bộ nhớ?
3. Nên tách executor cho báo cáo và thông báo như thế nào để workload dài không chiếm hết tài nguyên?
4. Rejection policy nào phù hợp với từng loại task? CallerRunsPolicy có thể gây rủi ro gì nếu caller là request thread?
5. Cần tiêm lỗi database chậm và tăng tải ra sao để chứng minh queue được giới hạn và backpressure hoạt động?
6. Sau restart, làm thế nào xác định thông báo đã gửi hay chưa và ngăn gửi trùng?
7. Những mốc và dữ liệu nào cần ghi để chứng minh RTO/RPO cùng SLI/SLO đạt yêu cầu?

Một kế hoạch tốt phải phân biệt task chờ trong bộ nhớ với task đã được ghi bền vững, đặt giới hạn admission, đo queue wait và heap, đồng thời dùng idempotency hoặc deduplication cho side effect. Nếu không có bằng chứng một thông báo đã gửi hay chưa, phải giữ trạng thái chưa xác định và đối soát trước khi gửi lại.

## Kết luận

Executor queue không giới hạn che giấu sự chênh lệch giữa tốc độ nhận task và năng lực xử lý. Khi backlog tăng, queue giữ object trong heap, kéo dài thời gian chờ, tăng GC và có thể làm JVM mất khả năng phục vụ. Cần thiết kế queue có giới hạn, chọn worker và rejection policy theo workload, áp dụng backpressure, deadline và retry có ngân sách. Kiểm thử phải tạo burst, dependency chậm, task treo, restart và failover; đo queue wait, throughput, rejection, heap và GC; sau đó đối chiếu task cùng side effect để xác minh phục hồi theo SLI/SLO và RTO/RPO.
