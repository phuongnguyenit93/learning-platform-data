# Warm-up pool và cache theo ngân sách đã định

## 1. Vì sao cần warm-up?

Khi một JVM vừa khởi động, một số tài nguyên và đường xử lý chưa ở trạng thái ổn định. Connection pool có thể chưa tạo connection, executor chưa có worker, HTTP client chưa hoàn tất DNS/TLS hoặc chưa mở kết nối, JIT chưa biên dịch các đường code thường dùng và cache chưa chứa dữ liệu nóng.

Request đầu tiên có thể phải trả thêm chi phí khởi tạo. Trong hệ thống có latency SLO chặt, phần chi phí này có thể làm request đầu tiên chậm hơn nhiều so với request sau đó. Khi autoscaling tạo nhiều replica cùng lúc, tất cả instance mới có thể đồng thời kết nối database, tải cache hoặc biên dịch code, tạo thành một đợt tải khởi động.

Warm-up là quá trình chủ động đưa một số tài nguyên và đường xử lý quan trọng tới trạng thái sẵn sàng trước khi nhận đầy đủ traffic. Warm-up tốt phải có ngân sách rõ ràng:

- Giới hạn số thao tác warm-up chạy đồng thời.
- Giới hạn CPU, memory, connection và I/O được dùng.
- Giới hạn số key hoặc byte cache được nạp.
- Có deadline, timeout và cancellation.
- Không tạo một đợt tải lớn lên dependency khi nhiều replica khởi động cùng lúc.
- Chỉ đánh dấu readiness khi các điều kiện bắt buộc đã đạt.

Warm-up không phải mục tiêu làm mọi cache đầy hoặc mọi pool đạt maximum. Mục tiêu là giảm cold-start cost trong phạm vi tài nguyên đã được cấp, đồng thời giữ đủ capacity cho traffic đang phục vụ.

## 2. Phân biệt khởi tạo, warm-up và readiness

Ba khái niệm này thường bị gộp nhưng có ý nghĩa khác nhau.

| Giai đoạn | Mục đích | Ví dụ |
|---|---|---|
| Initialization | Tạo cấu trúc và cấu hình cơ bản | Đọc config, tạo DataSource, executor, cache |
| Warm-up | Chuẩn bị một phần tài nguyên/đường xử lý có ích | Kiểm tra DB connection, nạp hot keys, khởi động worker |
| Readiness | Quyết định instance có nhận traffic hay không | Xác nhận dependency bắt buộc và mức warm-up tối thiểu |

Một pool có thể đã được khởi tạo nhưng chưa có connection. Cache có thể đã được tạo nhưng đang rỗng. Executor có thể tồn tại nhưng worker chưa được tạo. Vì vậy, trạng thái object đã được construct không đồng nghĩa tài nguyên đã warm.

Readiness cũng không nhất thiết phải chờ mọi tác vụ warm-up hoàn tất. Hãy phân loại:

- **Critical warm-up**: cần hoàn tất trước khi instance nhận traffic, ví dụ cấu hình bảo mật, schema/config bắt buộc hoặc kết nối tới dependency không thể hoạt động thiếu.
- **Performance warm-up**: cải thiện latency nhưng có thể tiếp tục sau khi instance nhận một phần traffic, ví dụ prepopulate một nhóm cache không bắt buộc.
- **Optional warm-up**: chỉ chạy khi còn budget; có thể bỏ qua trong lúc hệ thống đang tải cao.

Nếu readiness phụ thuộc vào một cache không bắt buộc, instance có thể bị giữ ngoài service quá lâu hoặc rollout bị kẹt. Ngược lại, nếu dependency bắt buộc chưa sẵn sàng mà instance đã nhận traffic, request sẽ lỗi hàng loạt.

## 3. Lập ngân sách warm-up trước khi viết code

### 3.1. Các loại ngân sách

Warm-up dùng chính những tài nguyên mà ứng dụng cần để phục vụ request. Cần xác định budget cho từng loại:

| Tài nguyên | Ngân sách cần đặt | Đơn vị gợi ý |
|---|---|---|
| CPU | Số tác vụ warm-up CPU-bound đồng thời | worker hoặc CPU time |
| Database | Số connection/query warm-up đồng thời | connection và query/giây |
| HTTP client | Số kết nối/handshake tới mỗi host | concurrent calls |
| Executor | Số worker và queue warm-up | thread, task |
| Cache | Tổng dung lượng và số entry | byte, entry |
| Buffer | Số buffer đang giữ và tổng dung lượng | buffer, byte |
| Network | Tốc độ tải dữ liệu khởi tạo | byte/giây |
| Startup time | Thời gian tối đa cho từng pha | deadline |

Budget phải nằm trong capacity mà service và dependency có thể chịu. Nếu database chỉ còn 20 connection an toàn cho service mới, không thể để 10 replica cùng warm 5 connection mỗi replica mà không tính tổng.

### 3.2. Tính tải warm-up trên toàn fleet

Giả sử mỗi replica tạo k connection trong khoảng T giây và có N replica khởi động cùng lúc. Tốc độ tạo connection trung bình xấp xỉ:

\[
R_{\text{connect}} = \frac{N \times k}{T}
\]

Nếu 8 replica mỗi replica tạo 4 connection trong 20 giây, tốc độ trung bình khoảng 1,6 connection/giây. Đây chỉ là mức trung bình; nếu tất cả instance chạy ngay cùng một thời điểm, burst tức thời có thể cao hơn đáng kể.

Tương tự, nếu mỗi instance nạp K cache key trong T giây:

\[
R_{\text{cache}} = \frac{N \times K}{T}
\]

Phải tính cả retry, query fan-out và các job khởi động khác. Chia tải theo thời gian bằng jitter hoặc rollout có kiểm soát.

### 3.3. Dành headroom cho traffic đang chạy

Trong rolling deployment, instance mới và instance cũ cùng dùng database, network, CPU và cache backend. Warm-up của instance mới không được tiêu thụ phần capacity đang cần cho traffic hiện tại.

Có thể định nghĩa:

\[
R_{\text{warmup}} \le
R_{\text{safe}} - R_{\text{serving}} - R_{\text{reserve}}
\]

Các đại lượng phải cùng đơn vị và cùng phạm vi đo. Nếu phần capacity còn lại âm hoặc quá nhỏ, trì hoãn warm-up không thiết yếu.

### 3.4. Budget phải có giới hạn cứng

Không chỉ đặt số worker. Một tác vụ có thể tải payload rất lớn hoặc giữ nhiều object. Cần giới hạn cả số task đang chạy/chờ, tổng byte đang tải/nạp, số connection đang mượn, số key được nạp, kích thước mỗi entry, tổng thời gian warm-up và số lần retry.

Nếu không thể đo chính xác byte trước khi tải, dùng chunked streaming, max item size và reservation theo mức tối đa có thể giữ.

## 4. Chọn pool nào cần warm-up

### 4.1. Database connection pool

Warm-up DB pool có thể xác nhận credentials, network, TLS, database availability và query path cơ bản. Tuy nhiên, mượn một connection chỉ chứng minh một connection có thể được tạo; nó không chứng minh toàn bộ pool đã có đủ connection hoặc database chịu được tải peak.

Chọn một trong các chính sách:

- **Minimal warm-up**: tạo/borrow một connection và chạy validation query nhẹ.
- **Target warm-up**: tạo số connection tối thiểu cần thiết để phục vụ traffic khởi đầu.
- **Full prefill**: tạo nhiều connection gần minimumIdle hoặc một mức định trước; chỉ dùng khi database đã cấp capacity và fleet rollout được điều tiết.

Không mặc định prefill tới maximumPoolSize. Nhiều pool tạo connection theo nhu cầu và có thể khởi tạo bất đồng bộ. Hãy dùng cấu hình pool và API được thư viện hỗ trợ, không tự mở nhiều connection rồi giữ chúng vô thời hạn.

### 4.2. HTTP client connection pool

Warm-up outbound client có thể xác nhận DNS, TCP, TLS, proxy và connection acquisition. Nên giới hạn theo host và dependency. Không ping mọi endpoint hoặc mở hàng trăm keep-alive connection chỉ để làm nóng.

Một request health/warm-up nên dùng endpoint nhẹ, an toàn và không tạo side effect. Nếu dependency có rate limit, warm-up phải tuân theo quota đó.

### 4.3. Executor và thread pool

Executor có thể được khởi tạo trước, worker có thể được tạo khi task đầu tiên đến. Với ThreadPoolExecutor, phương thức prestartAllCoreThreads() có thể tạo core workers trước khi nhận traffic.

Chỉ prestart số core worker phù hợp. Tạo quá nhiều thread ngay lúc startup làm tăng native thread stack, pids usage và scheduling overhead. Queue vẫn phải bounded; warm-up không nên submit một lượng task lớn chỉ để buộc executor tạo worker.

### 4.4. Buffer pool và allocator

Một số thư viện cấp phát buffer theo nhu cầu hoặc giữ buffer đã trả lại trong pool. Có thể warm-up bằng một lượng nhỏ buffer đại diện nếu thư viện hỗ trợ rõ ràng.

Không giữ các buffer thử nghiệm sau khi warm-up. Không allocate toàn bộ budget chỉ để "đảm bảo" pool đã nóng. Buffer phải được trả về đúng allocator và đúng ownership lifecycle.

### 4.5. File, class và JIT

Một số ứng dụng cần đọc file cấu hình, nạp class hoặc thực hiện một đường code quan trọng để JIT biên dịch. Chạy một request tổng hợp có thể giúp warm một số đường code, nhưng kết quả phụ thuộc input, code path và profile.

Không giả định một lần gọi là đã biên dịch tối ưu toàn bộ ứng dụng. Tránh warm-up chạy logic ghi dữ liệu thật hoặc tạo side effect nghiệp vụ.

## 5. Chọn dữ liệu cache cần nạp

### 5.1. Ưu tiên hot set

Không nạp toàn bộ database vào cache. Chọn dữ liệu có giá trị cao dựa trên tần suất truy cập thực tế, tác động tới latency khi cache miss, chi phí tải từ nguồn, kích thước entry/tổng retained bytes, TTL/độ mới dữ liệu và mức độ cần thiết với request đầu tiên.

Hot set có thể là cấu hình, metadata dùng chung, danh mục nhỏ hoặc một nhóm key được truy cập nhiều. Không chọn chỉ dựa trên số lần truy cập nếu entry quá lớn hoặc ít được dùng sau startup.

### 5.2. Ước lượng cache footprint

Một cache có 10.000 entry không nhất thiết nhỏ. Entry có thể giữ object graph, key/value, index và overhead của cache implementation.

Ước lượng:

\[
M_{\text{cache}} \approx
\sum_{i=1}^{n} (M_{\text{key},i} + M_{\text{value},i} + M_{\text{overhead},i})
\]

Đây là ước lượng. Đo retained heap bằng profiler/heap dump hoặc weight estimator phù hợp. Đặt cả maximumWeight/maximumSize và max entry size nếu cache library hỗ trợ.

Dành một phần cache budget cho dữ liệu phát sinh sau startup. Nếu warm-up chiếm toàn bộ heap cache budget, traffic thật có thể gây eviction liên tục hoặc làm heap pressure tăng.

### 5.3. Không cache dữ liệu nhạy cảm tùy tiện

Cache warm-up phải tuân theo quyền truy cập và chính sách dữ liệu. Không đưa secret, token, thông tin cá nhân hoặc dữ liệu tenant vào cache dùng chung nếu thiếu key isolation và authorization đúng.

Nếu cache theo tenant, key phải chứa tenant boundary phù hợp. Không dùng một key toàn cục cho dữ liệu chỉ hợp lệ với một tenant.

### 5.4. Tính freshness và invalidation

Dữ liệu được nạp lúc startup có thể đã cũ trước khi instance sẵn sàng. Xác định source of truth, TTL/version, cách xử lý invalidation trong lúc warm-up, cách tránh ghi đè dữ liệu mới bằng kết quả tải cũ và hành vi khi nguồn dữ liệu không khả dụng.

Có thể đọc version trước và sau batch; nếu version thay đổi, bỏ kết quả cũ và nạp lại có giới hạn. Không retry vô hạn khi cache source đang lỗi.

## 6. Thiết kế warm-up có giới hạn đồng thời

### 6.1. Dùng executor riêng

Warm-up nên có executor riêng với worker count và queue hữu hạn. Không dùng executor request chính để nạp cache hoặc tạo connection nếu task warm-up có thể chờ I/O lâu.

Ví dụ cấu hình executor nhỏ:

    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.ThreadPoolExecutor;
    import java.util.concurrent.TimeUnit;

    ThreadPoolExecutor warmupExecutor = new ThreadPoolExecutor(
        2,
        2,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(8),
        new ThreadPoolExecutor.AbortPolicy()
    );

    warmupExecutor.prestartAllCoreThreads();

Hai worker và queue 8 chỉ là ví dụ. Chọn theo budget của process và dependency. Với task rất nhẹ có thể dùng ít worker hơn; với I/O-bound có thể dùng nhiều hơn nhưng phải giới hạn connection và byte outstanding.

Worker count chỉ giới hạn số task chạy đồng thời; nó không tạo CPU reservation cứng. Nếu warm-up có bước CPU-bound, đặt concurrency thấp và theo dõi CPU throttling/latency của traffic thật. Nếu executor chỉ dùng trong startup, gọi shutdown sau khi các pha bắt buộc kết thúc, chờ drain trong thời hạn rồi hủy phần optional còn lại. Nếu tiếp tục dùng executor cho pre-warm định kỳ, quản lý nó như một component lâu dài với queue và lifecycle riêng.

### 6.2. Giới hạn theo dependency

Executor giới hạn tổng task nhưng không đảm bảo mỗi dependency được bảo vệ. Nếu 2 worker cùng gọi một database, có thể vẫn quá nhiều so với quota warm-up. Dùng semaphore hoặc limiter riêng theo dependency/host.

Không giữ permit trong lúc chờ một resource không liên quan. Acquire ngay trước thao tác cần bảo vệ và release trong finally hoặc khi async operation thực sự kết thúc.

### 6.3. Queue warm-up phải ngắn và có tuổi tối đa

Warm-up task chỉ có ích nếu hoàn tất trước startup deadline. Queue lớn làm startup kéo dài và giữ closure/payload trong heap.

Chỉ enqueue hot keys đã được chọn. Nếu queue đầy, bỏ hoặc defer phần warm-up optional; không tăng queue để giữ toàn bộ danh sách key.

### 6.4. Hạn chế fan-out

Một cache key có thể cần nhiều query hoặc remote calls. Đặt giới hạn tổng fan-out, số query đồng thời và tổng byte. Tránh warm-up một key rồi đồng thời phát sinh hàng trăm request downstream.

Batch request có thể giảm round trip nhưng cần giới hạn batch size và response bytes. Chọn batch theo năng lực dependency, không theo số key tối đa có thể gửi.

## 7. Ví dụ warm-up database an toàn

### 7.1. Validation query tối thiểu

Ví dụ sau mượn một connection, chạy truy vấn nhẹ và đóng tài nguyên ngay:

    import java.sql.Connection;
    import java.sql.PreparedStatement;
    import java.sql.ResultSet;
    import javax.sql.DataSource;

    static void warmDatabase(DataSource dataSource) throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            try (PreparedStatement statement =
                    connection.prepareStatement("SELECT 1")) {
                statement.setQueryTimeout(2);

                try (ResultSet result = statement.executeQuery()) {
                    if (!result.next()) {
                        throw new IllegalStateException(
                            "database validation returned no row"
                        );
                    }
                }
            }
        }
    }

SELECT 1 là ví dụ phổ biến nhưng cần xác nhận cú pháp/chi phí phù hợp với database thực tế. Dùng validation query hoặc connection test API mà pool hỗ trợ. Đóng connection trả nó về pool; không giữ connection warm-up như connection dành riêng.

Một lần gọi chỉ warm/validate một đường mượn connection. Nếu cần xác nhận pool có N connection sẵn sàng, có thể mượn N connection đồng thời, giữ chúng chỉ trong thời gian validation ngắn, rồi đóng tất cả và xác nhận số connection qua metric của pool. Nếu mượn/đóng tuần tự, pool có thể tái sử dụng cùng một connection nên không chứng minh đã tạo N connection. Với pool tạo connection bất đồng bộ, dùng API/configuration được thư viện hỗ trợ và kiểm tra metric thực tế; không suy ra target chỉ từ số task đã submit.

### 7.2. Timeout và cancellation

Đặt connection acquisition timeout trong cấu hình pool, query timeout (ví dụ Statement.setQueryTimeout với đơn vị giây nếu driver hỗ trợ) và deadline tổng cho warm-up. Nếu startup deadline hết:

- Hủy task chưa bắt đầu.
- Gửi cancellation cho query nếu driver hỗ trợ.
- Đóng connection/statement/result set trong mọi đường thoát.
- Ghi trạng thái warm-up timeout.
- Để readiness áp dụng policy đã định.

Future.cancel(true) chỉ gửi interrupt; JDBC driver có thể không dừng query ngay. Cần dùng query timeout/cancel của driver và đảm bảo connection được đóng hoặc loại khỏi pool khi trạng thái không còn an toàn.

### 7.3. Không dùng query nghiệp vụ làm health check

Warm-up nên dùng thao tác đọc nhẹ, không tạo order, không gửi payment, không ghi audit giả hoặc kích hoạt workflow. Nếu cần xác nhận quyền ghi, dùng cơ chế kiểm tra riêng được thiết kế an toàn và có cleanup.

## 8. Ví dụ warm-up cache theo byte budget

### 8.1. Chọn key và giới hạn số lượng

Giả sử cache warm-up có tối đa 500 key được chọn từ dữ liệu truy cập gần đây. Mỗi entry được ước lượng có weight trung bình 16 KiB, footprint thô khoảng 8 MiB, chưa tính overhead. Có thể đặt ngân sách warm-up 12 MiB và giữ phần còn lại cho cache traffic thật.

Không dựa vào average nếu có entry lớn bất thường. Đặt max item size và skip entry vượt giới hạn.

### 8.2. Nạp theo chunk với reservation từng entry

Ví dụ pseudo-code:

    for (Key key : hotKeys) {
        if (deadline.expired()) {
            break;
        }

        Reservation reservation = byteBudget.tryReserve(MAX_ENTRY_BYTES);
        if (reservation == null) {
            stopOptionalWarmup();
            break;
        }

        boolean transferredToCache = false;
        try {
            Value value = source.loadOneBounded(key, MAX_ENTRY_BYTES);
            long weight = estimateWeight(key, value);

            if (weight > MAX_ENTRY_BYTES) {
                continue;
            }

            reservation.commit(weight);
            cache.put(key, value, reservation);
            transferredToCache = true;
        } finally {
            if (!transferredToCache) {
                reservation.close();
            }
        }
    }

Đây là pseudo-code: deadline, byteBudget, Reservation, estimateWeight, loadOneBounded và API cache cần được triển khai theo thư viện thực tế. loadOneBounded phải áp dụng max bytes trong lúc đọc, trước khi materialize entry. Reservation được lấy trước khi tải, commit phần weight thực tế rồi chuyển quyền sở hữu cho cache; removal listener phải đóng reservation khi entry bị eviction/replace. Nếu tải hoặc put thất bại, finally đóng reservation để trả budget. API Reservation cần hỗ trợ close idempotent và partial commit. Với dữ liệu lớn, dùng streaming và reserve theo chunk thay vì materialize toàn bộ payload.

### 8.3. Tránh warm-up và traffic thật tranh nhau

Cache warm-up có thể chạy ở priority thấp, với concurrency và byte budget riêng. Nếu cache miss từ traffic thật cần ưu tiên, có thể tạm dừng warm-up khi hit ratio giảm, latency tăng hoặc heap headroom xuống dưới ngưỡng.

Không để warm-up ghi đè entry mới được request thật tải về. Dùng version, compare-and-set hoặc quy tắc freshness phù hợp.

### 8.4. Chống stampede khi nhiều instance cùng nạp key

Nếu mỗi replica cùng tải một hot set, backend có thể nhận N lần cùng một query. Một số cách giảm:

- Chia key range hoặc phân vùng warm-up theo instance.
- Dùng jitter trước khi bắt đầu.
- Giới hạn global warm-up rate ở backend/gateway.
- Chỉ một instance/leader nạp shared cache nếu kiến trúc cho phép.
- Dùng cache backend chung và kiểm tra key đã có trước khi tải.
- Dùng request coalescing để nhiều caller cùng chờ một lần load.

Không dựa vào kiểm tra "key chưa có" rồi load mà không có atomic coordination; nhiều instance vẫn có thể cùng thấy miss.

## 9. Điều phối warm-up khi scale và rollout

### 9.1. Startup jitter

Nếu mọi replica chạy warm-up ngay khi process start, deployment hoặc node recovery có thể tạo connection storm và cache stampede.

Thêm một khoảng delay ngẫu nhiên có giới hạn trước warm-up optional. Jitter không thay thế rate limit; nó chỉ làm lệch thời điểm bắt đầu. Global quota và concurrency cap vẫn cần thiết.

### 9.2. Rolling deployment

Trong rolling deployment, đặt maxSurge/maxUnavailable và startup budget để giới hạn số instance mới cùng warm-up. Tính tổng connection và request warm-up của cả old/new replicas.

Không để instance cũ bị scale down trước khi instance mới đạt critical readiness nếu điều đó làm mất capacity phục vụ.

### 9.3. Autoscaling

Scale-out có thể xảy ra đúng lúc traffic tăng. Warm-up dùng cùng database/cache backend mà traffic đang cần. Cần giảm warm-up khi service đang gần saturation và ưu tiên capacity cho request hiện tại.

Có thể chỉ warm một phần hot set trên replica mới, sau đó nạp thêm khi load giảm. Không coi mọi replica mới cần tải toàn bộ dữ liệu giống nhau.

### 9.4. Leader election và singleton warm-up

Một số tác vụ chỉ cần chạy một lần toàn cluster, ví dụ build shared index hoặc tải dữ liệu vào shared cache. Dùng leader/lease hoặc job orchestration để tránh mọi replica chạy cùng tác vụ.

Lease cần timeout và fencing/version để tránh hai leader cùng ghi khi failover. Với cache local per-process, mỗi replica vẫn cần nạp phần dữ liệu riêng của nó, nhưng phải có quota tổng.

## 10. Readiness và startup lifecycle

### 10.1. Readiness chỉ phản ánh khả năng nhận traffic

Readiness probe nên kiểm tra những điều kiện cần để instance xử lý loại traffic được route tới nó. Không đưa mọi warm-up optional vào readiness.

Có thể chia trạng thái:

- STARTING: cấu hình và resource cơ bản chưa hoàn tất.
- WARMING: đang nạp tài nguyên có giới hạn.
- READY: critical dependencies và minimum warm-up đã đạt.
- DEGRADED: vẫn phục vụ được nhưng optional warm-up thất bại hoặc cache chưa đầy.
- FAILED: điều kiện bắt buộc không đạt trong startup deadline.

Tên state chỉ là ví dụ; cần ánh xạ vào lifecycle framework và health endpoint của ứng dụng.

### 10.2. Liveness không nên phụ thuộc warm-up backend

Liveness trả lời process có còn sống và có thể tiếp tục hay không. Nếu liveness phụ thuộc database hoặc cache backend, một dependency outage có thể khiến orchestrator restart toàn bộ instance liên tục, tạo thêm tải và làm sự cố nặng hơn.

Dùng startup/readiness để kiểm soát traffic; liveness tập trung vào tình trạng process. Chỉ restart khi có bằng chứng process không thể tự phục hồi theo policy.

### 10.3. Startup probe và timeout

Khi warm-up có thể mất thời gian, cấu hình startup probe/initial delay và failure threshold phù hợp với startup budget đã đo. Đừng đặt timeout quá ngắn khiến instance bị restart trước khi hoàn tất; cũng đừng đặt quá dài khiến instance lỗi giữ slot rollout vô thời hạn.

Startup deadline nên nhỏ hơn giới hạn orchestration/deployment cho phép, có phần dự phòng để cleanup và shutdown.

### 10.4. Phục vụ một phần khi optional warm-up chưa xong

Nếu cache optional chưa hoàn tất, instance có thể nhận traffic với cache miss path an toàn. Cần bảo đảm cache miss không gây stampede: giới hạn concurrent loads, coalesce request, đặt timeout và fallback.

Nếu pool chưa đạt target nhưng vẫn có đủ minimum connection để phục vụ, readiness có thể cho phép traffic có kiểm soát. Target pool size không phải điều kiện bắt buộc nếu service vẫn có capacity hợp lệ.

## 11. Failure policy và retry

### 11.1. Phân biệt lỗi bắt buộc và lỗi optional

Nếu không thể tạo credential hoặc kết nối dependency bắt buộc, instance không nên báo READY. Nếu cache optional không tải được, có thể tiếp tục với cache lạnh và ghi trạng thái degraded.

Chính sách phải được xác định theo hợp đồng dịch vụ. Không bắt mọi warm-up failure làm startup fail, cũng không bỏ qua lỗi dependency bắt buộc.

### 11.2. Retry có giới hạn

Retry warm-up cần max attempts, exponential backoff và jitter, deadline tổng, retry budget riêng, giới hạn concurrency khi retry và phân loại lỗi retryable/non-retryable.

Không retry liên tục khi credentials sai, schema không tương thích hoặc dữ liệu cấu hình lỗi. Những lỗi đó cần fail nhanh và báo rõ.

### 11.3. Circuit breaker và dependency overload

Nếu database/cache backend đang quá tải, warm-up nên pause hoặc defer. Circuit breaker có thể ngăn các lần gọi mới trong thời gian dependency suy giảm. Khi dependency phục hồi, tiếp tục với tốc độ ramp-up thấp.

Không để warm-up retry tranh connection với traffic thật. Khi backend có dấu hiệu saturation, giảm warm-up trước.

## 12. Metrics và alert cho warm-up

Theo dõi warm-up riêng với traffic bình thường:

| Metric | Ý nghĩa |
|---|---|
| warmup_started_total | Số lần warm-up bắt đầu |
| warmup_completed_total | Số lần hoàn tất |
| warmup_failed_total | Số lần thất bại |
| warmup_duration_seconds | Thời gian mỗi pha và toàn bộ |
| warmup_active_tasks | Số task đang chạy |
| warmup_queue_depth | Task đang chờ |
| warmup_bytes_loaded_total | Tổng byte cache/buffer được nạp |
| warmup_entries_loaded_total | Số entry cache được nạp |
| warmup_skipped_total | Số task/key bị bỏ do budget/deadline |
| warmup_retry_total | Số lần retry |
| warmup_dependency_wait_seconds | Thời gian chờ pool/dependency |
| warmup_connections_in_use | Connection warm-up đang mượn |
| warmup_budget_remaining_bytes | Byte budget còn lại |
| warmup_state | Trạng thái lifecycle |

Đặt label có cardinality giới hạn như phase, dependency, result và instance. Không dùng cache key, user ID hoặc request ID làm metric label.

Alert có thể dựa trên startup duration vượt budget, critical warm-up failure, warm-up connection usage vượt quota, cache bytes vượt budget hoặc nhiều instance đồng loạt warm-up làm backend latency tăng.

## 13. Quy trình triển khai và kiểm thử

### 13.1. Trước khi bật warm-up

1. Xác định tài nguyên cần warm và lợi ích đo được.
2. Đo cold-start latency và request đầu tiên.
3. Đặt budget CPU, connection, concurrency, byte, key count và deadline.
4. Tính tổng tải trên fleet khi scale/rollout.
5. Phân loại critical, performance và optional warm-up.
6. Xác định readiness/failure policy.
7. Bật metrics riêng và log trạng thái từng pha.

### 13.2. Kiểm thử cold start

Khởi động instance mới trong môi trường đại diện và đo thời gian tạo pool, tạo connection đầu tiên/target connections, DNS/TLS/HTTP client acquisition, cache keys/bytes được nạp, heap/RSS/direct memory trước/sau warm-up, CPU/throttling, startup-to-ready duration và latency request đầu tiên so với request tiếp theo.

So sánh warm-up bật/tắt dưới cùng workload để xác định lợi ích thực. Nếu warm-up làm startup dài hơn nhưng không cải thiện request latency hoặc throughput, xem lại scope.

### 13.3. Kiểm thử restart wave và scale-out

Tạo nhiều replica mới cùng lúc. Xác nhận global connection count không vượt quota, backend QPS không có burst ngoài budget, jitter/rollout policy phân tán tải, cache backend không bị stampede, instance cũ vẫn giữ capacity phục vụ và warm-up có thể pause khi dependency gần saturation.

### 13.4. Kiểm thử failure và cancellation

Mô phỏng database unavailable, cache timeout, DNS/TLS failure, queue full, startup deadline hết và pod bị terminate giữa warm-up.

Xác nhận connection, statement, buffer, byte reservation và executor task được cleanup. Optional warm-up phải có thể bị bỏ qua; critical warm-up phải giữ instance ngoài readiness hoặc fail theo policy. Không để retry chạy tiếp sau khi instance đã shutdown.

### 13.5. Kiểm thử freshness và cache invalidation

Thay đổi source data trong lúc warm-up. Xác nhận dữ liệu cũ không ghi đè phiên bản mới và cache invalidation vẫn hoạt động. Kiểm tra tenant isolation, TTL và max entry size.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Warm toàn bộ cache | Startup lâu, heap pressure và backend tải lớn | Chọn hot set theo lợi ích và byte budget |
| Prefill connection tới maximum | Database connection storm | Warm minimum/target nhỏ, tính tổng fleet |
| Mọi replica warm-up đồng thời | Thundering herd | Jitter, rollout cap và global limiter |
| Dùng request executor để warm-up | Task startup chiếm worker phục vụ traffic | Executor riêng, queue bounded |
| Không đặt deadline | Startup hoặc warm-up treo vô hạn | Deadline tổng và timeout từng dependency |
| Retry không giới hạn | Khuếch đại sự cố backend | Retry budget, backoff và circuit breaker |
| Readiness chờ cache optional | Rollout bị kẹt | Phân loại critical và optional |
| Liveness phụ thuộc DB | Restart storm khi DB outage | Tách liveness khỏi dependency readiness |
| Giữ connection sau validation | Pool capacity bị chiếm vô ích | Đóng resource ngay sau warm-up |
| Nạp entry không giới hạn kích thước | Một key chiếm hết byte budget | Max item size và weighted cache |
| Cache warm-up ghi đè dữ liệu mới | Phục vụ dữ liệu stale | Version/freshness check và atomic update |
| Chỉ đếm entry, không đếm byte | Heap vượt dự kiến | Weight/byte budget và đo retained size |
| Dùng một lần borrow để tuyên bố cả pool đã warm | Hiểu sai trạng thái pool | Đo target connection thực tế |
| Không kiểm thử rollout/scale-out | Sự cố chỉ xuất hiện khi nhiều replica mới | Test restart wave và fleet-wide budget |

## 15. Ví dụ cấu hình ngân sách minh họa

Một service chạy 6 replica, dùng database pool và cache local. Nhóm vận hành đã đo cold-start và đặt budget cho mỗi replica:

| Hạng mục | Budget mỗi replica |
|---|---:|
| Warm-up worker | 2 |
| Warm-up queue | 8 task |
| DB connection warm-up đồng thời | 2 |
| HTTP warm-up calls đồng thời | 2 |
| Cache warm-up keys | 500 |
| Cache warm-up bytes | 12 MiB |
| Max entry | 64 KiB |
| Warm-up duration budget | 30 giây |
| Retry | Tối đa 2 lần có backoff/jitter |

Với 6 replica, tối đa 12 DB warm-up connections có thể được sử dụng đồng thời nếu tất cả chạy cùng lúc. Nếu database chỉ cấp 6 connection cho hoạt động khởi động, phải giảm concurrency mỗi replica, giới hạn số replica warm-up đồng thời hoặc tăng thời gian ramp-up.

Cache warm-up chỉ nạp 500 key đã chọn. Nếu hết 12 MiB budget hoặc startup deadline, phần key optional còn lại được bỏ qua. Instance có thể chuyển sang READY nếu critical checks đạt và cache miss path an toàn.

Các con số chỉ minh họa. Cần hiệu chỉnh từ cold-start measurement, backend capacity, memory headroom và rollout policy thực tế.

## 16. Checklist trước khi đưa warm-up vào production

- [ ] Có bằng chứng cold-start đang ảnh hưởng latency hoặc readiness.
- [ ] Đã phân loại critical, performance và optional warm-up.
- [ ] Có budget CPU, worker, queue, connection, byte, key và deadline.
- [ ] Đã tính tổng warm-up load theo số replica và restart wave.
- [ ] Có jitter hoặc rollout cap để tránh đồng loạt khởi động.
- [ ] Pool chỉ warm tới mức minimum/target đã được duyệt.
- [ ] Cache chỉ nạp hot set trong byte budget và max item size.
- [ ] Warm-up executor và queue riêng, có giới hạn.
- [ ] Mỗi dependency có concurrency/rate limit riêng.
- [ ] Mọi operation có timeout và cancellation phù hợp.
- [ ] Connection, statement, buffer và reservation được cleanup.
- [ ] Readiness chỉ chờ điều kiện critical.
- [ ] Liveness không phụ thuộc trực tiếp vào backend outage.
- [ ] Retry có max attempts, backoff, jitter và deadline.
- [ ] Có metrics riêng cho warm-up state, duration, bytes và failures.
- [ ] Kiểm thử cold start, scale-out, restart wave và dependency failure.
- [ ] Kiểm tra cache freshness, invalidation và tenant isolation.
- [ ] Xác nhận warm-up thực sự cải thiện request đầu tiên hoặc startup behavior.

## 17. Kết luận

Warm-up pool và cache giúp giảm chi phí cold start bằng cách chuẩn bị trước một phần connection, worker, buffer và dữ liệu nóng. Hiệu quả chỉ đạt được khi mỗi hoạt động nằm trong ngân sách tài nguyên và không làm dependency quá tải trong lúc instance mới khởi động.

Khi thiết kế:

1. Đo cold-start cost để biết cần warm thành phần nào.
2. Chọn mức pool/cache tối thiểu có ích, không mặc định lấp đầy mọi pool.
3. Đặt giới hạn concurrency, queue, byte, key count và deadline.
4. Tính tổng tải trên fleet, rollout và restart wave.
5. Dùng executor riêng, timeout, cancellation và cleanup rõ ràng.
6. Chỉ gate readiness bằng điều kiện bắt buộc; để optional warm-up tiếp tục có kiểm soát.
7. Theo dõi metrics riêng và kiểm thử scale-out, dependency failure cùng cache freshness.

Một instance được warm-up tốt là instance đạt mức sẵn sàng cần thiết với chi phí có thể dự đoán, vẫn giữ headroom cho traffic thật và có thể dừng hoặc bỏ qua phần warm-up optional khi hệ thống cần bảo vệ capacity.

