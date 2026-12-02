# Điều tiết mức đồng thời và bảo vệ hệ thống phụ thuộc

Tomcat có thể tiếp nhận nhiều kết nối và xử lý nhiều request cùng lúc, nhưng khả năng phục vụ thực tế còn bị giới hạn bởi database, HTTP service, message broker, file system và các tài nguyên dùng chung khác. Nếu cho phép mọi request đồng thời gọi các hệ thống phụ thuộc, một downstream chậm có thể làm cạn thread, connection pool và bộ nhớ của Tomcat. Khi đó, một sự cố nhỏ ở một dịch vụ có thể lan thành sự cố trên toàn hệ thống.

Điều tiết mức đồng thời là cách giới hạn số công việc được phép đi vào một tài nguyên tại cùng thời điểm. Kết hợp với timeout, hàng đợi có giới hạn, rate limit, backpressure, circuit breaker và load shedding, ứng dụng có thể giữ hệ thống ở trạng thái có thể kiểm soát khi tải tăng hoặc dependency suy giảm.

Bài học tập trung vào cách thiết kế các lớp bảo vệ quanh ứng dụng chạy trên Tomcat, cách tính ngân sách đồng thời cho database và dịch vụ ngoài, cách triển khai bulkhead trong Java Servlet, và cách đo lường để điều chỉnh giới hạn theo tải thực tế.

## 1. Vì sao phải điều tiết mức đồng thời?

Giả sử một ứng dụng Tomcat có thể chạy 200 request đồng thời. Mỗi request đều gọi database và một HTTP service. Nếu database chỉ có thể xử lý ổn định 60 truy vấn đồng thời, còn HTTP service chỉ chịu được 40 lời gọi cùng lúc, việc cho cả 200 request gọi thẳng đến hai dependency sẽ tạo hàng đợi ở các lớp bên dưới.

Khi dependency chậm:

1. Request giữ worker thread lâu hơn.
2. Số thread bận tăng và số request chờ tăng.
3. Connection pool bị chiếm dụng lâu hơn.
4. Hàng đợi trong ứng dụng, proxy hoặc database dài thêm.
5. Thời gian phản hồi tăng, client timeout và gửi retry.
6. Retry tạo thêm request mới, khiến dependency càng quá tải.
7. Tomcat có thể hết thread hoặc bộ nhớ dành cho request, ảnh hưởng cả endpoint không dùng dependency đang lỗi.

Đây là hiện tượng quá tải dây chuyền (*cascading failure*). Tăng `maxThreads` hoặc tăng số request được nhận không giải quyết được giới hạn của database hay dịch vụ ngoài. Nếu không có cơ chế bảo vệ, hệ thống chỉ chuyển hàng đợi từ một lớp sang lớp khác.

### 1.1. Phân biệt các đại lượng

| Đại lượng | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Kết nối mở | Có bao nhiêu TCP connection đang tồn tại? | Browser keep-alive hoặc connection giữa proxy và Tomcat |
| Request đang xử lý | Có bao nhiêu HTTP request chưa hoàn tất? | 80 request đang chạy trong ứng dụng |
| Worker thread bận | Có bao nhiêu thread đang thực thi xử lý đồng bộ? | 50 Tomcat worker đang bận |
| Lời gọi dependency đang chạy | Có bao nhiêu operation đang chiếm tài nguyên downstream? | 25 query database đang hoạt động |
| Hàng đợi | Có bao nhiêu công việc đang chờ được xử lý? | 100 task chờ trong executor |
| Tốc độ request | Có bao nhiêu request đến trong một đơn vị thời gian? | 300 request/giây |
| Throughput | Có bao nhiêu request hoàn tất trong một đơn vị thời gian? | 250 request/giây |

Các đại lượng này liên quan nhưng không đồng nhất. Một request có thể gọi nhiều dependency tuần tự hoặc song song; một worker thread có thể nhường chỗ trong xử lý async; một kết nối HTTP/2 có thể mang nhiều stream. Vì vậy, giới hạn connection của Connector không thay thế giới hạn số lời gọi database hay HTTP client đang chạy.

### 1.2. Mục tiêu của điều tiết

Một thiết kế tốt cần đạt các mục tiêu:

- Giữ số operation đồng thời trong giới hạn dependency có thể phục vụ.
- Không tích lũy hàng đợi vô hạn trong heap của Tomcat.
- Từ chối hoặc trì hoãn công việc mới một cách có chủ đích khi đã đầy tải.
- Giữ tài nguyên cho health check, quản trị và chức năng quan trọng.
- Giới hạn thời gian request và lời gọi downstream.
- Phục hồi có kiểm soát khi dependency hoạt động trở lại.
- Có metric để giải thích vì sao request bị chờ, bị từ chối hoặc bị timeout.

## 2. Các lớp bảo vệ trong một ứng dụng Tomcat

Không có một tham số duy nhất giải quyết mọi vấn đề đồng thời. Hãy đặt giới hạn ở từng lớp theo đúng tài nguyên mà lớp đó quản lý.

~~~mermaid
flowchart TD
    A["Client / API Gateway"] --> B["Rate limit và admission control"]
    B --> C["Tomcat Connector"]
    C --> D["Tomcat worker / Executor"]
    D --> E["Servlet Filter và application service"]
    E --> F["Bulkhead: giới hạn operation đồng thời"]
    F --> G["Bounded queue / timeout / circuit breaker"]
    G --> H["HTTP client hoặc JDBC pool"]
    H --> I["Database / downstream service"]
    I --> J["Metrics, logs và tracing"]
    J -. "Điều chỉnh ngưỡng" .-> B
    J -. "Điều chỉnh ngưỡng" .-> F
    J -. "Điều chỉnh ngưỡng" .-> G
~~~

### 2.1. Gateway và rate limit

Gateway hoặc reverse proxy có thể giới hạn request theo IP, API key, user, tenant hoặc route. Đây là lớp phù hợp để chặn lưu lượng quá lớn trước khi request chiếm tài nguyên của Tomcat.

Rate limit trả lời câu hỏi: *một chủ thể được phép gửi bao nhiêu request trong một khoảng thời gian?* Nó không trực tiếp giới hạn số operation đang chạy. Một client có thể gửi request ở tốc độ thấp nhưng mỗi request chạy rất lâu, khiến số operation đồng thời vẫn tăng.

### 2.2. Tomcat Connector và worker pool

Connector giới hạn số kết nối được chấp nhận và thread pool giới hạn số request đồng bộ có thể chạy trên worker. Những giới hạn như `maxConnections`, `maxThreads` và `acceptCount` có vai trò khác nhau:

- `maxConnections` giới hạn số connection mà Connector xử lý/duy trì theo implementation.
- `maxThreads` giới hạn worker thread khi Connector dùng pool tương ứng.
- `acceptCount` liên quan hàng đợi kết nối ở mức socket khi khả năng xử lý đã đạt giới hạn.

Các giới hạn này bảo vệ lớp tiếp nhận HTTP. Chúng không thể thay thế bulkhead dành riêng cho database hoặc dịch vụ ngoài. Nếu một endpoint gọi dependency chậm, worker pool chung vẫn có thể bị chiếm và làm endpoint khác bị ảnh hưởng.

### 2.3. Application bulkhead

Bulkhead là cơ chế cô lập tài nguyên giữa các nhóm công việc. Trong ứng dụng Java, có thể dùng:

- `Semaphore` để giới hạn số lời gọi đồng thời.
- Executor riêng với số worker cố định và queue có giới hạn.
- Connection pool riêng cho từng dependency.
- Giới hạn concurrency riêng cho từng API hoặc tenant.
- Pool riêng cho tác vụ nền và request interactive.

Bulkhead giúp một dependency bị chậm không chiếm toàn bộ năng lực xử lý của ứng dụng. Mỗi nhóm công việc cần có giới hạn, timeout và chính sách từ chối riêng.

### 2.4. Dependency pool

JDBC connection pool, HTTP connection pool và client pool của message broker cũng có giới hạn. Đây là hàng rào gần tài nguyên downstream nhất.

Ví dụ, nếu một pool database chỉ cấp tối đa 30 connection, ứng dụng không nên cho phép hàng trăm query đồng thời cùng chờ lấy connection trong thời gian dài. Hãy giới hạn concurrency ở tầng service, đặt timeout lấy connection và theo dõi số connection active, idle cùng thời gian chờ.

## 3. Tính ngân sách đồng thời cho dependency

Giới hạn phải xuất phát từ năng lực dependency và số instance thực tế, không phải từ số thread tối đa mà Tomcat có thể tạo.

### 3.1. Bắt đầu từ giới hạn downstream

Giả sử database có giới hạn connection dành cho ứng dụng là 120. Cần dành một phần cho tác vụ quản trị, migration, batch và ứng dụng khác. Nếu dành 20 connection làm phần dự phòng, tổng pool mà dịch vụ Tomcat được phép sử dụng không nên vượt 100.

Nếu có 4 Tomcat instance, giới hạn pool mỗi instance có thể được phân bổ tối đa 25 connection, với điều kiện các instance có tải và vai trò tương tự. Nếu một instance còn chạy batch job, cần trừ phần ngân sách đó khỏi hạn mức request.

Ví dụ minh họa:

| Thành phần | Số lượng / giới hạn |
|---|---:|
| Ngân sách connection database cho dịch vụ | 100 |
| Số Tomcat instance | 4 |
| Pool tối đa mỗi instance | 25 |
| Semaphore query đồng thời mỗi instance | 20 |
| Phần dự phòng trong mỗi instance | 5 |

Semaphore 20 tạo thêm khoảng đệm trước pool 25. Các request vượt giới hạn có thể nhận lỗi quá tải sớm hoặc chờ trong một thời gian rất ngắn có giới hạn. Không để hàng trăm request chờ vô hạn chỉ để lấy 20 permit.

Đây là phép tính ví dụ. Phải tính cả connection do framework, background job, health endpoint và các luồng khác sử dụng. Nếu pool được chia sẻ giữa nhiều ứng dụng hoặc nhiều service, hãy dùng ngân sách tổng ở cấp database.

### 3.2. Tính concurrency từ throughput và thời gian xử lý

Định luật Little cung cấp quan hệ cơ bản:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số operation trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình, tính theo operation/giây.
- \(W\): thời gian trung bình một operation ở trong hệ thống, tính bằng giây.

Ví dụ, nếu một dependency nhận 40 operation/giây và mỗi operation mất trung bình 0,25 giây, concurrency trung bình xấp xỉ:

\[
L = 40 \times 0.25 = 10
\]

Con số này là mức trung bình, không phải giới hạn an toàn. Cần tính thêm burst, độ biến động latency, tail latency và headroom. Nếu thời gian xử lý tăng từ 0,25 lên 2 giây trong lúc dependency suy giảm, cùng throughput 40 operation/giây sẽ tạo concurrency trung bình 80 operation.

Đây là lý do timeout và bulkhead cần phối hợp: khi dependency chậm, giới hạn concurrency ngăn số operation đang chạy tăng không kiểm soát.

### 3.3. Tính tổng ngân sách trên nhiều instance

Nếu mỗi instance đặt semaphore 25 và có 6 instance, giới hạn tổng có thể đạt 150. Nếu database chỉ chịu được 100 connection, cấu hình per-instance đã vượt ngân sách toàn hệ thống.

Có ba cách thường dùng:

1. Chia hạn mức cố định theo số instance và cập nhật khi scale.
2. Dùng giới hạn phân tán hoặc quota ở gateway/service để quản lý tổng concurrency.
3. Để database pool tổng hoặc proxy database làm hàng rào cuối, đồng thời đặt giới hạn cục bộ thấp hơn để giảm tranh chấp.

Khi autoscaling, số replica có thể tăng nhanh. Nếu pool và semaphore mỗi pod giữ nguyên, tổng số connection và operation có thể vượt năng lực downstream. Hãy tính theo số replica tối đa, không chỉ số replica bình thường.

## 4. Bulkhead bằng Semaphore trong Java

`Semaphore` giới hạn số thread hoặc operation được phép đi qua một vùng xử lý. Mỗi operation phải lấy một permit trước khi gọi dependency và trả permit trong `finally`.

### 4.1. Ví dụ service đồng bộ

Ví dụ sau giới hạn tối đa 20 lời gọi database đồng thời trong một instance:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class DatabaseBulkhead {
    private final Semaphore permits = new Semaphore(20, true);

    public Order loadOrder(String orderId) throws Exception {
        boolean acquired = permits.tryAcquire(100, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new DependencyOverloadedException(
                "Database concurrency limit reached"
            );
        }

        try {
            return queryDatabase(orderId);
        } finally {
            permits.release();
        }
    }

    private Order queryDatabase(String orderId) throws Exception {
        // Lấy connection, thực hiện query có timeout và đóng connection.
        return null;
    }
}
~~~

Các điểm cần chú ý:

- `tryAcquire(timeout, unit)` giới hạn thời gian chờ permit.
- Nếu không lấy được permit, trả kết quả quá tải có chủ đích.
- `finally` bảo đảm permit được trả kể cả khi query ném exception.
- Chỉ giữ permit trong thời gian thực sự chiếm tài nguyên dependency.
- Query vẫn cần timeout riêng; semaphore không thể dừng một query bị treo.

Constructor `Semaphore(20, true)` bật fairness, tức thread chờ lâu hơn được ưu tiên theo thứ tự gần FIFO. Fairness có thể giảm starvation nhưng có overhead và không nhất thiết tăng throughput. Hãy chọn dựa trên phép đo.

### 4.2. Dùng trong servlet hoặc application service

Servlet nên gọi service đã quản lý bulkhead. Không nên tự tạo semaphore mới cho từng request, vì mỗi request sẽ có giới hạn riêng và không tạo ra bảo vệ chung.

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    try {
        Order order = orderService.loadOrder(
            request.getParameter("id")
        );

        response.setStatus(HttpServletResponse.SC_OK);
        writeOrder(response, order);

    } catch (DependencyOverloadedException ex) {
        response.setHeader("Retry-After", "1");
        response.sendError(
            HttpServletResponse.SC_SERVICE_UNAVAILABLE,
            "Service is temporarily busy"
        );
    } catch (Exception ex) {
        response.sendError(
            HttpServletResponse.SC_INTERNAL_SERVER_ERROR
        );
    }
}
~~~

Ứng dụng cần ánh xạ lỗi quá tải theo hợp đồng API. `503 Service Unavailable` thường phù hợp khi dịch vụ tạm thời không đủ năng lực; `429 Too Many Requests` thường dùng khi client vượt quota hoặc rate limit. Không trả stack trace hay thông tin nội bộ trong response.

### 4.3. Semaphore và request async

Ví dụ `finally` phía trên chỉ đúng cho operation đồng bộ, nơi lời gọi dependency hoàn tất trước khi phương thức trả về.

Nếu servlet dùng `AsyncContext` và gửi công việc sang executor, phương thức `doGet()` có thể trả về trước khi operation hoàn tất. Khi đó không được release permit ngay trong `finally` của `doGet()`, vì dependency vẫn đang chạy.

Permit phải được giữ đến khi task thực sự hoàn tất hoặc bị hủy, rồi release đúng một lần. Có thể tổ chức việc này trong service async và `CompletionStage.whenComplete`, hoặc quản lý callback bằng một trạng thái đảm bảo release idempotent. Khi client timeout hoặc ngắt kết nối, hãy yêu cầu hủy task nếu thư viện hỗ trợ; không release permit trong khi lời gọi downstream vẫn còn chiếm tài nguyên.

## 5. Bulkhead bằng Executor có queue giới hạn

Một nhóm công việc có thể được tách sang executor riêng. Executor cần giới hạn cả số worker và số task chờ.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class PricingExecutor {
    private final ThreadPoolExecutor executor =
        new ThreadPoolExecutor(
            8,
            8,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy()
        );

    public void submit(Runnable task) {
        executor.execute(task);
    }

    public void stop() {
        executor.shutdown();
    }
}
~~~

Trong ví dụ:

- Tối đa 8 task chạy đồng thời.
- Tối đa 32 task chờ trong queue.
- Khi worker và queue đều đầy, `AbortPolicy` từ chối task bằng `RejectedExecutionException`.
- Ứng dụng phải bắt rejection và chuyển thành phản hồi hoặc hành vi fallback phù hợp.

Queue giới hạn giúp heap không tăng vô hạn. Queue càng dài thì request có thể chờ càng lâu; một task nằm trong queue lâu có thể đã hết deadline trước khi được chạy. Nếu có deadline, hãy gắn thời hạn vào task và bỏ task đã hết hạn trước khi gọi dependency.

Không dùng `Executors.newFixedThreadPool()` một cách máy móc cho tải không giới hạn: factory này dùng queue không giới hạn. Một đợt tăng tải có thể tích lũy rất nhiều task và làm heap tăng cho đến khi ứng dụng mất ổn định.

### 5.1. Chọn rejection policy

| Policy | Hành vi | Khi cân nhắc |
|---|---|---|
| `AbortPolicy` | Ném `RejectedExecutionException` | Muốn từ chối rõ ràng và ánh xạ thành 429/503 |
| `CallerRunsPolicy` | Thread gọi `execute()` tự chạy task | Chỉ khi muốn tạo backpressure đồng bộ và chấp nhận request thread bị chiếm |
| `DiscardPolicy` | Bỏ task mới, không báo lỗi | Chỉ cho công việc có thể bỏ và có metric rõ ràng |
| `DiscardOldestPolicy` | Bỏ task cũ nhất trong queue rồi thử submit task mới | Chỉ cho tác vụ có thể thay thế; cần hiểu mất task nào |

Với request Tomcat, `CallerRunsPolicy` có thể làm worker thread chạy công việc downstream chậm. Điều này tạo backpressure nhưng cũng có thể chiếm hết worker pool. Nếu chọn policy này, phải có timeout và giới hạn thread tổng thể. Với API cần phản hồi quá tải rõ ràng, `AbortPolicy` thường dễ kiểm soát hơn.

## 6. Backpressure và hàng đợi có giới hạn

Backpressure là cách truyền tín hiệu ngược về phía tạo tải rằng hệ thống không thể nhận thêm công việc ở tốc độ hiện tại. Nó có thể được thực hiện bằng:

- Từ chối request mới bằng HTTP 429 hoặc 503.
- Giới hạn queue và trả lỗi khi queue đầy.
- Giảm tốc độ consumer hoặc số task được submit.
- Tạm dừng nhận message từ broker khi worker đã bận.
- Điều chỉnh số request được gửi từ gateway.
- Yêu cầu client chờ và retry theo chính sách.

### 6.1. Vì sao queue vô hạn nguy hiểm?

Giả sử dependency chỉ xử lý được 100 task/giây nhưng ứng dụng nhận 150 task/giây. Queue tăng thêm 50 task mỗi giây. Sau 10 phút, số task chờ có thể lên đến 30.000 nếu không có giới hạn hoặc cơ chế loại bỏ.

Queue không làm dependency xử lý nhanh hơn. Nó chỉ trì hoãn thời điểm người dùng nhận thấy quá tải, đồng thời giữ object, payload và context trong heap. Khi queue đầy, hệ thống có thể gặp GC pressure hoặc OutOfMemoryError.

### 6.2. Chọn queue size theo deadline

Queue size cần dựa trên:

- Throughput mà dependency thực sự xử lý được.
- Số worker xử lý.
- Thời gian tối đa người dùng chấp nhận chờ.
- Kích thước object/task trong queue.
- Deadline còn lại của request.
- Tính chất task có thể bỏ, gộp hoặc retry hay không.

Nếu request có deadline 2 giây nhưng queue dự kiến khiến task phải chờ 10 giây, nhận task đó vào queue không có ý nghĩa. Từ chối sớm sẽ bảo vệ cả ứng dụng lẫn dependency.

### 6.3. Load shedding

Load shedding là chủ động bỏ hoặc từ chối một phần tải để giữ phần còn lại hoạt động. Ví dụ:

- Từ chối request không quan trọng khi CPU hoặc dependency pool vượt ngưỡng.
- Giảm chất lượng response bằng dữ liệu cache hoặc dữ liệu gần nhất.
- Tắt tạm thời báo cáo nặng hoặc chức năng tìm kiếm phụ.
- Ưu tiên giao dịch thiết yếu hơn tác vụ analytics.
- Dừng nhận batch mới trong khi backlog đang cao.

Chính sách cần minh bạch với client và có metric theo route/tenant. Không âm thầm bỏ giao dịch cần bảo đảm xử lý đúng một lần.

## 7. Rate limiting và concurrency limiting

Hai cơ chế này giải quyết hai loại quá tải khác nhau.

| Cơ chế | Giới hạn | Ví dụ |
|---|---|---|
| Rate limiting | Số request trong một khoảng thời gian | Tối đa 100 request/giây cho một API key |
| Concurrency limiting | Số operation đang chạy cùng lúc | Tối đa 20 query đang hoạt động |
| Queue limiting | Số operation đang chờ | Tối đa 32 task chờ |
| Connection pool | Số kết nối vật lý được mượn | Tối đa 25 JDBC connection |
| Thread pool | Số task được thực thi đồng thời trên worker | Tối đa 8 worker cho pricing |

Rate limit có thể triển khai bằng token bucket hoặc leaky bucket. Token bucket cho phép burst có giới hạn: token được bổ sung theo tốc độ cấu hình và mỗi request tiêu thụ token. Khi hết token, request bị từ chối hoặc chờ theo chính sách.

Concurrency limit phù hợp khi thời gian xử lý biến động mạnh. Một dependency có thể nhận 50 request/giây khi khỏe, nhưng chỉ chịu được 10 operation đồng thời khi latency tăng. Giới hạn concurrency giúp giữ số operation đang chiếm tài nguyên ở mức an toàn.

Nhiều hệ thống cần cả hai: rate limit bảo vệ trước burst từ client, concurrency limit bảo vệ dependency khi thời gian xử lý tăng.

## 8. Timeout, retry và circuit breaker

### 8.1. Timeout phải có ngân sách tổng

Mỗi lời gọi dependency cần timeout. Tuy nhiên, timeout của từng lớp phải nằm trong deadline tổng của request.

Ví dụ request có deadline 2 giây:

| Công đoạn | Ngân sách minh họa |
|---|---:|
| Xác thực và xử lý đầu vào | 100 ms |
| Chờ permit / connection pool | 100 ms |
| Gọi service A | 700 ms |
| Gọi database | 700 ms |
| Serialize và trả response | 200 ms |
| Phần dự phòng | 200 ms |
| Tổng | 2.000 ms |

Đây là ví dụ lập ngân sách, không phải giá trị áp dụng chung. Nếu mỗi dependency đều có timeout 5 giây, một request có thể vượt xa SLA 2 giây.

Đặt timeout cho cả:

- Chờ lấy permit.
- Chờ connection pool.
- Kết nối socket.
- Đọc response.
- Query database.
- Chờ Future hoặc queue.
- Toàn bộ request ở gateway hoặc application layer.

### 8.2. Retry có thể làm sự cố nặng hơn

Retry hữu ích với lỗi tạm thời, nhưng retry không giới hạn có thể tạo retry storm. Khi dependency đang chậm, nhiều request timeout rồi đồng loạt retry, làm tăng tải đúng lúc dependency yếu nhất.

Nguyên tắc retry:

1. Chỉ retry lỗi có khả năng tạm thời.
2. Giới hạn số lần retry.
3. Dùng exponential backoff và jitter để tránh đồng bộ.
4. Tôn trọng `Retry-After` nếu server gửi.
5. Chỉ retry thao tác an toàn hoặc có idempotency key.
6. Dành retry trong deadline tổng của request.
7. Không retry khi circuit breaker đang mở hoặc dependency đã bị xác định quá tải.

Với thao tác tạo đơn hàng hoặc thanh toán, retry phải có idempotency để tránh tạo giao dịch trùng.

### 8.3. Circuit breaker

Circuit breaker theo dõi lỗi và latency của dependency. Khi tỷ lệ lỗi hoặc timeout vượt ngưỡng, breaker chuyển sang trạng thái OPEN và từ chối lời gọi mới trong một khoảng thời gian. Sau đó nó chuyển sang HALF_OPEN để cho một số probe nhỏ thử dependency; nếu thành công, breaker đóng lại.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi hoặc timeout vượt ngưỡng
    OPEN --> HALF_OPEN: Hết thời gian chờ
    HALF_OPEN --> CLOSED: Probe thành công
    HALF_OPEN --> OPEN: Probe thất bại
~~~

Circuit breaker không thay thế bulkhead:

- Bulkhead giới hạn số operation có thể chạy đồng thời.
- Circuit breaker ngăn tiếp tục gọi dependency đã có dấu hiệu lỗi.
- Timeout giới hạn thời gian một operation.
- Retry quyết định có thử lại lỗi hay không.

Khi breaker OPEN, ứng dụng cần trả fallback hoặc lỗi quá tải rõ ràng. Không biến mọi lỗi thành dữ liệu thành công giả nếu nghiệp vụ không cho phép.

## 9. Cô lập dependency bằng pool riêng

Nếu một ứng dụng gọi nhiều hệ thống phụ thuộc, nên xem xét tách tài nguyên theo dependency hoặc nhóm nghiệp vụ.

Ví dụ:

| Dependency | Cơ chế cô lập | Hành vi khi đầy |
|---|---|---|
| Database giao dịch | JDBC pool + semaphore query | Từ chối sớm hoặc trả 503 |
| Pricing service | HTTP connection pool + bulkhead riêng | Dùng cache nếu hợp lệ hoặc trả fallback |
| Search service | Executor riêng, queue nhỏ | Từ chối request tìm kiếm mới |
| Message broker | Producer buffer giới hạn | Áp dụng backpressure hoặc lưu outbox |
| Báo cáo nặng | Worker pool riêng, quota theo user | Xếp lịch hoặc từ chối khi backlog đầy |

Không dùng một executor chung cho tất cả dependency. Nếu search service bị chậm và chiếm hết worker, nó có thể chặn cả giao dịch thanh toán hoặc health endpoint.

### 9.1. Pool riêng không có nghĩa tăng tổng tài nguyên vô hạn

Mỗi pool mới tiêu thụ thread, connection, queue và memory. Nếu tạo một pool lớn cho từng dependency, tổng số thread và connection có thể vượt giới hạn máy chủ.

Hãy lập bảng ngân sách:

- Tổng số worker thread theo instance.
- Tổng số connection database trên tất cả replica.
- Tổng số HTTP connection đến từng downstream.
- Tổng dung lượng queue tối đa.
- Bộ nhớ ước tính cho task đang chạy và task đang chờ.
- Số worker dành cho health check, shutdown và tác vụ quản trị.

Giới hạn của từng pool phải cộng lại vẫn nằm trong ngân sách tổng của JVM, máy chủ và dependency.

## 10. Tích hợp bảo vệ dependency trong ứng dụng Servlet

### 10.1. Filter để áp dụng giới hạn theo route

Một Filter có thể áp dụng admission control chung cho một nhóm endpoint. Tuy nhiên, Filter chỉ là một lớp chặn request; giới hạn thật sự cho database hoặc service vẫn nên đặt gần nơi gọi dependency để mọi đường gọi đều được bảo vệ.

Ví dụ Filter giới hạn số request đồng thời vào nhóm API báo cáo:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

@WebFilter(urlPatterns = "/reports/*")
public class ReportAdmissionFilter implements Filter {
    private final Semaphore permits = new Semaphore(8, true);

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        boolean acquired;
        try {
            acquired = permits.tryAcquire(50, TimeUnit.MILLISECONDS);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            ((HttpServletResponse) response).sendError(
                HttpServletResponse.SC_SERVICE_UNAVAILABLE
            );
            return;
        }

        if (!acquired) {
            HttpServletResponse http = (HttpServletResponse) response;
            http.setHeader("Retry-After", "1");
            http.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }

        try {
            chain.doFilter(request, response);
        } finally {
            permits.release();
        }
    }
}
~~~

Ví dụ này giới hạn request đồng bộ trong phạm vi một instance và một Filter instance. Nó không phải quota toàn cluster; nếu có 4 replica, tổng số request có thể đạt 32.

Filter trên cũng cần điều chỉnh nếu endpoint dùng Servlet async. Khi `startAsync()` được gọi, `chain.doFilter()` có thể trả về trước khi request hoàn tất; release permit trong `finally` sẽ quá sớm. Với async, cần đăng ký `AsyncListener` và release permit khi request complete/error/timeout, đồng thời bảo đảm release đúng một lần. Nếu chưa thiết kế lifecycle async, hãy chỉ áp dụng Filter này cho route xử lý đồng bộ.

### 10.2. Giới hạn theo tenant hoặc API key

Giới hạn toàn ứng dụng có thể khiến một tenant chiếm hết capacity. Với API đa tenant, cần quota theo tenant:

- Giới hạn request/giây theo API key.
- Giới hạn operation đang chạy theo tenant.
- Giới hạn queue và kích thước payload.
- Ưu tiên hoặc reserved capacity cho tenant/luồng nghiệp vụ quan trọng.
- Metric và log có nhãn tenant nhưng tránh đưa thông tin định danh nhạy cảm vào metric cardinality cao.

Không tạo một `Semaphore` vô hạn cho mỗi tenant mà không có cơ chế thu hồi; số tenant lớn có thể làm map quota tăng mãi. Dùng registry có lifecycle/eviction và một giới hạn tổng ở cấp dependency.

## 11. Bảo vệ database và connection pool

### 11.1. Đừng để request chờ connection vô hạn

Khi pool đã hết connection, request mới thường chờ trong acquisition queue. Nếu timeout lấy connection quá dài, thread Tomcat có thể bị giữ dù chưa chạy query.

Cần cấu hình và theo dõi:

- Maximum pool size.
- Connection acquisition timeout.
- Idle/minimum connection.
- Query timeout.
- Connection leak detection nếu pool hỗ trợ.
- Số connection active, idle và pending borrower.
- Thời gian chờ lấy connection và thời gian query.

Giới hạn concurrency của service nên nhỏ hơn hoặc bằng ngân sách connection dành cho service, có khoảng dự phòng cho các operation khác.

### 11.2. Connection phải được trả về

Luôn đóng `Connection`, `Statement` và `ResultSet` bằng try-with-resources. Trong pool, `close()` thường trả connection về pool chứ không đóng socket vật lý ngay lập tức.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "select status from orders where id = ?"
         )) {

    statement.setQueryTimeout(2);
    statement.setString(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return resultSet.getString("status");
        }
    }
}
~~~

`setQueryTimeout` được JDBC driver hỗ trợ theo mức độ khác nhau. Hãy xác minh hành vi với driver/database đang dùng và vẫn cấu hình network/socket timeout khi cần.

### 11.3. Không tăng pool chỉ để xóa hàng đợi

Tăng pool size có thể giảm thời gian chờ lấy connection khi database còn capacity. Nhưng nếu database đã bão hòa CPU, I/O hoặc lock, thêm connection có thể làm contention tăng và latency xấu hơn.

Trước khi tăng pool, kiểm tra:

- Database CPU và I/O.
- Query latency và lock wait.
- Số session/connection toàn hệ thống.
- Số connection active so với throughput.
- Thời gian query và transaction.
- Số instance Tomcat cùng kết nối database.

## 12. Quan sát và cảnh báo

Không thể điều tiết chính xác nếu chỉ nhìn CPU hoặc số thread tổng. Cần đo từng lớp để phân biệt tải đến, tải đang chạy, hàng đợi và dependency.

| Nhóm | Metric | Điều cần phát hiện |
|---|---|---|
| Ingress | Request rate, 429/503, request size | Burst, client vượt quota |
| Tomcat Connector | Connections, current threads, busy threads, errors | Connector hoặc worker gần bão hòa |
| Application bulkhead | Permits available/in use, rejected count, wait time | Dependency concurrency chạm ngưỡng |
| Executor | Active workers, queue size, rejected tasks | Queue đầy và task chờ lâu |
| JDBC pool | Active/idle/pending, acquisition latency, timeout | Database pool cạn |
| HTTP client | Active connections, pending acquire, connect/read timeout | Downstream hoặc connection pool chậm |
| Circuit breaker | State, failure rate, slow-call rate, open duration | Dependency đang suy giảm |
| Request | Latency p50/p95/p99, error rate, deadline exceeded | Người dùng bị ảnh hưởng |
| JVM | Heap, GC pause, thread count, CPU | Queue/task giữ memory hoặc thread quá nhiều |

### 12.1. Metric cần có cho mỗi bulkhead

Mỗi bulkhead nên expose tối thiểu:

- Tổng số permit.
- Số permit đang dùng.
- Số lần từ chối.
- Số lần chờ permit.
- Thời gian chờ permit.
- Thời gian operation.
- Số timeout và lỗi downstream.

Nếu chỉ thấy 503 tăng mà không biết bulkhead nào từ chối, việc điều tra sẽ khó. Gắn tên dependency hoặc route vào metric; tránh dùng order ID, user ID hoặc giá trị tự do làm label vì có thể tạo cardinality rất cao.

### 12.2. Alert theo xu hướng và saturation

Ví dụ tín hiệu cần cảnh báo:

- Bulkhead sử dụng gần 100% liên tục trong một khoảng thời gian.
- Rejection rate tăng bất thường.
- Queue size tiến sát giới hạn.
- Pending connection pool tăng và acquisition latency vượt ngưỡng.
- Circuit breaker liên tục OPEN/HALF_OPEN.
- p95/p99 latency tăng cùng error rate.
- Tomcat busy threads tăng trong khi throughput không tăng.

Một lần chạm ngưỡng ngắn có thể là burst bình thường. Cần kết hợp thời lượng, xu hướng và mức ảnh hưởng người dùng trước khi tạo cảnh báo.

## 13. Quy trình thiết kế và tuning

Một quy trình thực tế:

1. Liệt kê dependency của từng endpoint và xác định dependency nào có giới hạn chặt nhất.
2. Đo throughput, latency, lỗi và năng lực dependency trong điều kiện bình thường.
3. Tính ngân sách concurrency tổng và phân bổ cho từng Tomcat instance.
4. Đặt timeout cho request, pool acquisition và operation downstream.
5. Đặt semaphore hoặc executor riêng cho nhóm operation cần cô lập.
6. Dùng queue có giới hạn và chọn rejection policy rõ ràng.
7. Bổ sung rate limit ở gateway và circuit breaker khi phù hợp.
8. Định nghĩa fallback hoặc load shedding cho chức năng không thiết yếu.
9. Instrument metric cho permit, queue, pool, timeout và rejection.
10. Load test, tăng tải từng bước và quan sát tail latency cùng saturation.
11. Kiểm thử khi dependency chậm, lỗi, mất kết nối và phục hồi.
12. Điều chỉnh giới hạn và xác minh trên staging trước khi rollout production.

### 13.1. Thử tải phải bao gồm tình huống dependency chậm

Một bài load test chỉ chạy khi database khỏe chưa đủ. Cần thử các tình huống:

- Tăng latency database nhưng giữ request rate ổn định.
- Giới hạn connection pool xuống thấp.
- Làm HTTP service trả 500, 503 hoặc timeout.
- Ngắt kết nối downstream trong thời gian ngắn.
- Tạo burst request từ một tenant.
- Scale số Tomcat replica lên mức tối đa.
- Kiểm tra request quan trọng khi một dependency không khả dụng.

Kết quả mong đợi không nhất thiết là mọi request thành công. Một hệ thống được bảo vệ tốt có thể từ chối một phần request, nhưng vẫn giữ health endpoint, chức năng thiết yếu và khả năng phục hồi.

### 13.2. Tiêu chí chấp nhận

Đặt tiêu chí cụ thể trước khi thử tải:

- Thread và heap không tăng không giới hạn.
- Queue không vượt capacity đã định.
- Số operation dependency không vượt bulkhead.
- Database connection không vượt ngân sách tổng.
- Request bị từ chối có status và message nhất quán.
- Latency của endpoint quan trọng không bị kéo theo dependency lỗi.
- Circuit breaker đóng lại sau khi dependency phục hồi.
- Không có task hoặc connection bị rò rỉ sau test.

## 14. Tình huống thực tế và cách xử lý

| Tình huống | Dấu hiệu | Hành động |
|---|---|---|
| Database chậm | JDBC active gần max, pending borrower tăng | Giảm concurrency query, đặt query/acquire timeout, kiểm tra query plan và lock |
| Pricing service quá tải | HTTP pool pending tăng, p99 latency cao | Bulkhead riêng, circuit breaker, cache/fallback nếu nghiệp vụ cho phép |
| Một tenant gửi burst | Request rate theo API key tăng mạnh | Rate limit theo tenant và giới hạn concurrency riêng |
| Queue báo cáo đầy | Rejection tăng, task chờ lâu | Giảm nhận task, giới hạn backlog, chuyển sang lịch chạy hoặc trả 429/503 |
| Retry storm | Request rate tăng sau timeout, downstream lỗi nặng hơn | Giới hạn retry, backoff+jitter, idempotency và circuit breaker |
| Tomcat hết worker | Busy threads gần max, nhiều thread chờ downstream | Xác định dependency đang giữ thread, áp dụng bulkhead/timeout, không chỉ tăng maxThreads |
| Một chức năng làm nghẽn toàn app | Search/report chiếm thread hoặc pool chung | Tách executor, pool hoặc quota theo workload |
| Autoscaling làm database quá tải | Số connection tăng theo replica | Tính pool tổng theo replica tối đa, giới hạn scale hoặc dùng quota tập trung |

## 15. Bài lab: bảo vệ một dependency bị chậm

Mục tiêu là triển khai giới hạn đồng thời cho một service giả lập và quan sát hệ thống khi dependency chậm.

### Bước 1: Tạo dependency giả lập

Tạo một service method chờ 500 ms trước khi trả kết quả. Gọi service từ endpoint Servlet và đo latency, throughput cùng số request đồng thời.

### Bước 2: Chạy thử không có giới hạn

Gửi tải tăng dần và ghi nhận:

- Số request đang chạy.
- Tomcat busy threads.
- Thời gian chờ và response latency.
- Heap và queue nếu có.
- Số lời gọi dependency đang hoạt động.

Quan sát thời điểm worker pool bắt đầu bão hòa.

### Bước 3: Thêm bulkhead

Bọc lời gọi dependency bằng `Semaphore` với 10 permit và thời gian chờ lấy permit 50 ms. Khi không lấy được permit, trả 503 có `Retry-After`.

Chạy lại cùng tải và so sánh số operation đang chạy, tỷ lệ từ chối, latency và số worker bị giữ.

### Bước 4: Thêm timeout và circuit breaker

Cho dependency giả lập đôi lúc chậm 3 giây hoặc trả lỗi. Đặt timeout operation, giới hạn retry và thử circuit breaker.

Quan sát:

- Breaker chuyển OPEN khi lỗi/latency vượt ngưỡng.
- Request mới được từ chối nhanh hoặc dùng fallback.
- Dependency được probe ở HALF_OPEN.
- Breaker đóng lại khi dependency phục hồi.

### Bước 5: Thử nhiều instance

Chạy nhiều Tomcat instance hoặc nhiều replica với cùng giới hạn cục bộ. Tính tổng concurrency và so sánh với ngân sách dependency.

Ví dụ, 4 instance × 10 permit có thể tạo tối đa 40 operation đồng thời. Nếu dependency chỉ chịu được 25, phải giảm permit mỗi instance hoặc bổ sung quota tập trung.

### Bước 6: Ghi kết quả

| Chỉ số | Không có bulkhead | Có bulkhead |
|---|---:|---:|
| Operation đồng thời tối đa | Ghi số đo | Ghi số đo |
| Tomcat busy threads | Ghi số đo | Ghi số đo |
| Rejection rate | Ghi số đo | Ghi số đo |
| p95/p99 latency | Ghi số đo | Ghi số đo |
| Pending connection | Ghi số đo | Ghi số đo |
| Heap/queue | Ghi số đo | Ghi số đo |

Không đưa test gây quá tải hoặc dependency giả lập vào production.

## 16. Những nguyên tắc cần nhớ

- `maxThreads` bảo vệ worker pool; nó không tự bảo vệ database hay downstream.
- Rate limit giới hạn tốc độ request; bulkhead giới hạn số operation đang chạy.
- Mọi queue cần có capacity và chính sách từ chối rõ ràng.
- Timeout phải bao gồm cả thời gian chờ permit, chờ pool và thời gian gọi dependency.
- Semaphore chỉ bảo vệ đúng vùng code mà nó bao quanh; mọi đường gọi dependency phải dùng chung cơ chế.
- Async task chỉ release permit khi operation thật sự kết thúc hoặc bị hủy.
- Retry cần giới hạn, backoff, jitter và idempotency khi nghiệp vụ yêu cầu.
- Circuit breaker, bulkhead, timeout và load shedding giải quyết các vấn đề khác nhau nhưng cần phối hợp.
- Tổng giới hạn trên mọi replica phải nằm trong ngân sách dependency.
- Đo saturation, queue, rejection và tail latency trước khi thay đổi cấu hình.

Sau bài học, người học cần có thể tính ngân sách concurrency cho database và dịch vụ ngoài, triển khai bulkhead bằng Semaphore hoặc executor có queue giới hạn, áp dụng backpressure và load shedding, kết hợp timeout/retry/circuit breaker, và chứng minh bằng metric rằng một dependency chậm không làm toàn bộ Tomcat mất khả năng phục vụ.

