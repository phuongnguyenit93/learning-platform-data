# Giới hạn song song theo khả năng của client, máy chủ và dịch vụ phụ thuộc

Trong HTTP request–response, gửi nhiều yêu cầu cùng lúc có thể rút ngắn thời gian chờ tổng thể. Tuy nhiên, **càng nhiều request đồng thời không đồng nghĩa càng nhanh**. Khi client mở quá nhiều request, máy chủ phải xử lý nhiều công việc cùng lúc, hàng đợi tăng, kết nối và bộ nhớ bị chiếm giữ; nếu máy chủ còn gọi cơ sở dữ liệu hay dịch vụ khác, điểm nghẽn có thể nằm ở hệ thống phía sau.

Vì vậy, hiệu năng HTTP cần được thiết kế như một chuỗi **ngân sách song song**: client có giới hạn số yêu cầu đang chờ kết quả; máy chủ có giới hạn công việc nhận và thực thi; mỗi dịch vụ phụ thuộc có giới hạn riêng. Khi một tầng chạm ngưỡng, hệ thống phải **chờ có kiểm soát, điều tiết tốc độ hoặc từ chối sớm** thay vì tiếp tục nhận công việc vô hạn.

Ví dụ: Một chương trình Java gửi 10.000 GET để lấy thông tin sản phẩm. Mở 10.000 tác vụ cùng lúc có thể làm client tốn RAM, máy chủ cạn thread hoặc stream, và pool kết nối database bị chiếm hết. Nếu chỉ có tám request đang hoạt động, chương trình có thể dùng lại kết nối, đo độ trễ, xử lý kết quả liên tục và tăng/giảm giới hạn dựa trên số liệu. Bài này giải thích cách chọn, áp dụng và kiểm chứng những giới hạn đó trong đúng ngữ nghĩa HTTP.

## 1. Những khái niệm phải tách biệt

| Khái niệm | Câu hỏi cần trả lời | Đơn vị và ví dụ |
|---|---|---|
| **Concurrency (số công việc đồng thời)** | Có bao nhiêu request hiện đang được xử lý hoặc chờ hoàn tất? | 8 request in-flight |
| **Throughput (thông lượng)** | Hoàn thành bao nhiêu request trong một khoảng thời gian? | 100 request/giây (RPS) |
| **Latency (độ trễ)** | Một request mất bao lâu từ lúc bắt đầu đến khi có kết quả theo mốc đo đã chọn? | 200 ms; p95 là 500 ms |
| **Rate limit (giới hạn tốc độ)** | Được phép khởi tạo bao nhiêu request trong một khoảng thời gian? | 60 request/phút |
| **Queue length (độ dài hàng đợi)** | Có bao nhiêu công việc đã nhận nhưng chưa được phục vụ? | 20 request đang xếp hàng |
| **Capacity (năng lực xử lý)** | Một tầng chịu được tải bao nhiêu mà vẫn giữ mục tiêu độ trễ, tỷ lệ lỗi và tài nguyên? | Phụ thuộc CPU, I/O, pool và loại request |

**Concurrency** là số công việc đang diễn ra; **rate** là nhịp công việc bắt đầu hoặc hoàn tất. Một chương trình có thể gửi 10 request cùng lúc trong một đợt ngắn mà vẫn đạt giới hạn trung bình 10 request/phút; ngược lại, chương trình giữ đúng tám request in-flight liên tục có thể tạo ra hàng nghìn request/phút nếu mỗi request hoàn tất rất nhanh. Vì vậy, **semaphore giới hạn đồng thời** và **token bucket giới hạn tốc độ** giải quyết hai yêu cầu khác nhau, đôi khi phải dùng chung.

**In-flight** nên có định nghĩa nhất quán. Với client lấy một JSON nhỏ, có thể tính từ khi bắt đầu gửi request đến khi đã đọc hết body hoặc hủy. Với endpoint streaming kéo dài, một request có thể tiếp tục chiếm stream/kết nối/tài nguyên dù response headers đã đến. Nếu giải phóng permit ngay sau khi nhận headers, phép đo concurrency có thể thấp hơn số luồng thực sự đang hoạt động.

### Một request đi qua nhiều giới hạn

~~~mermaid
flowchart TD
    C["Client: tối đa 8 HTTP request đang hoạt động"]
    G["Gateway: kiểm soát tải đầu vào"]
    S["Application: giới hạn xử lý và hàng đợi"]
    D["Database: pool và số truy vấn đồng thời"]
    X["Dịch vụ tìm kiếm/thanh toán: giới hạn riêng"]
    C --> G --> S
    S --> D
    S --> X
~~~

Con số **8** chỉ là ví dụ khởi đầu. Không có một giá trị áp dụng cho mọi client, endpoint, phiên bản HTTP hay hạ tầng.

## 2. Vì sao tăng song song có thể làm hệ thống chậm đi?

Khi tải còn thấp, tăng concurrency thường giúp CPU và I/O bớt thời gian nhàn rỗi. Nhưng sau một ngưỡng, tài nguyên có thể bão hòa:

1. **Client:** thêm socket/stream, bộ đệm, dữ liệu phản hồi, tác vụ chờ; UI hoặc process có thể thiếu bộ nhớ.
2. **Gateway hoặc reverse proxy:** hàng đợi và số kết nối đang mở tăng, có thể gặp giới hạn connection/stream hoặc thời gian chờ.
3. **Application server:** CPU, thread pool, event loop, heap, khóa và pool kết nối bị tranh chấp.
4. **Database và service phụ thuộc:** số truy vấn/chuyến gọi đồng thời vượt khả năng phục vụ; thời gian chờ lấy connection tăng trước cả lúc query bắt đầu.
5. **Mạng:** băng thông và tình trạng nghẽn có thể làm mỗi body truyền lâu hơn; retry do timeout tạo thêm tải.

Hậu quả dễ xuất hiện là **latency tăng trước khi throughput tăng thêm**, rồi tỷ lệ timeout/503/429 tăng. Nếu response chậm hơn, cùng một nhịp request sẽ khiến số request in-flight nhiều hơn, tiếp tục giữ tài nguyên lâu hơn. Đây là một vòng khuếch đại tải cần được phát hiện bằng quan sát thực tế.

### Định luật Little để ước lượng số request đang hoạt động

Với hệ thống ổn định trong khoảng đo, **Little's Law** cho biết:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): **số công việc trung bình** trong phạm vi đang đo;
- \(\lambda\): **tốc độ hoàn thành/đến trung bình** (request/giây) ở trạng thái ổn định;
- \(W\): **thời gian lưu lại trung bình** của một công việc trong phạm vi đó (giây).

Nếu một client hoàn tất trung bình **80 request/giây** và mỗi request ở trạng thái in-flight trung bình **0,25 giây**, số in-flight trung bình xấp xỉ:

\[
L = 80 \times 0,25 = 20\ \text{request}
\]

Khi thời gian trung bình tăng lên **1 giây** mà vẫn cố duy trì 80 request/giây, số request đang hoạt động trung bình cần tới khoảng **80**. Nếu tài nguyên có hạn, việc cố giữ throughput bằng cách phình thêm concurrency sẽ làm tình trạng bão hòa nghiêm trọng hơn.

**Đừng suy diễn:** Công thức này **không** nói “đặt limit chính xác bằng 20 là tối ưu”. Đây là quan hệ giữa **các giá trị trung bình đã quan sát trong trạng thái ổn định**, không phải công thức dùng p95/p99 để suy ra một ngưỡng an toàn. Khi chọn giới hạn phải đo cả tải đỉnh, độ lệch latency, mục tiêu SLA, loại công việc và tài nguyên còn dự phòng.

## 3. Giới hạn ở phía client: bao nhiêu HTTP request được bay cùng lúc?

Client thường là nơi thuận tiện nhất để ngăn một đợt tải hàng nghìn công việc biến thành nghìn request tức thời. Trước khi gửi, client kiểm tra **còn permit không**; nếu hết thì chờ, xếp hàng hữu hạn hoặc báo quá tải. Khi request hoàn thành, lỗi hay bị hủy, client giải phóng permit.

~~~text
Danh sách 10.000 URL
        |
        v
  Scheduler có giới hạn
        |
        +----> [GET 1] ----\
        +----> [GET 2] -----+----> Hoàn tất -> xử lý kết quả -> cấp slot mới
        +----> [GET 3] ----/
        |
  Các URL còn lại nằm ở nguồn đầu vào hoặc queue hữu hạn
~~~

### 3.1. Giới hạn theo tác vụ hay theo máy chủ đích?

Một client có thể cần nhiều ngân sách riêng:

- **Global cap:** tối đa bao nhiêu request đang chạy trên toàn ứng dụng, để bảo vệ RAM, file descriptor, CPU và băng thông.
- **Per-origin/per-host cap:** giới hạn tới một máy chủ đích để tránh một endpoint chiếm toàn bộ tài nguyên.
- **Per-endpoint/per-dependency cap:** endpoint tải file lớn, truy vấn nặng hoặc API tính phí có thể cần ngân sách khác.
- **Per-user hoặc per-tenant cap:** không cho một người dùng chiếm tất cả slot của những người khác.

Chỉ dùng **một** semaphore toàn cục có thể gây **head-of-line blocking**: một nhóm request chậm chiếm hết slot làm nhóm request nhanh phải chờ. Chỉ dùng semaphore theo host thì tổng cộng nhiều host vẫn có thể vượt khả năng client. Một thiết kế thường có **giới hạn tổng** kết hợp với **giới hạn từng nhóm**, và cấp phép theo thứ tự nhất quán để giảm nguy cơ giữ permit rồi chờ permit khác quá lâu.

### 3.2. Phiên bản HTTP ảnh hưởng cách truyền, không tự xác định năng lực backend

| Phiên bản | Cách thực hiện song song liên quan tới client | Điều không nên kết luận |
|---|---|---|
| **HTTP/1.1** | Có thể duy trì nhiều kết nối, tái sử dụng kết nối; nhiều client dùng các connection khác nhau cho các request cùng lúc. | Không có một con số “sáu kết nối” cố định đúng cho mọi trình duyệt, thư viện và cấu hình. |
| **HTTP/2** | Nhiều stream đồng thời trên một kết nối; peer có thể công bố giới hạn stream bằng **SETTINGS_MAX_CONCURRENT_STREAMS**; có flow control. | Một kết nối HTTP/2 không có nghĩa backend xử lý vô hạn request. Giới hạn stream không phải hạn mức database. |
| **HTTP/3** | Nhiều stream qua QUIC với giới hạn stream và flow control của giao thức. | Bỏ ràng buộc head-of-line ở tầng TCP không loại bỏ CPU, RAM, quota hay độ trễ của origin. |

Ngay cả khi HTTP/2/HTTP/3 cho phép rất nhiều request trên một connection, máy chủ có thể chỉ xử lý hiệu quả ít tác vụ nặng. Ngược lại, đặt giới hạn cực thấp cho request nhẹ có thể để CPU/network nhàn rỗi. **HTTP framing và multiplexing quyết định cách truyền thông điệp; concurrency budget quyết định mức tải ứng dụng cho phép.**

Không nên tự mở thêm kết nối HTTP/2/HTTP/3 để tìm cách vượt qua hạn mức stream do peer công bố. Hãy dùng API client chuẩn, đo hiệu năng và tuân theo chính sách của server.

## 4. Giới hạn ở phía máy chủ: nhận bao nhiêu, xếp hàng bao lâu?

Một HTTP server phải đối mặt với ba câu hỏi khác nhau:

1. **Đang có bao nhiêu kết nối/stream?** Một kết nối có thể đang idle hoặc truyền response chậm và không nhất thiết đang dùng một worker thread.
2. **Đang chạy bao nhiêu công việc thực sự?** Số handler/service task tranh chấp CPU, thread pool, event loop hoặc tài nguyên phụ thuộc.
3. **Bao nhiêu công việc được phép đợi?** Một hàng đợi quá dài làm request timeout trước khi được xử lý và giữ tài nguyên không cần thiết.

Vì vậy, giới hạn **connection**, **active request**, **worker** và **queue** không thể thay thế lẫn nhau. Tùy nền tảng (thread-per-request, event loop, virtual thread...), một request chờ I/O có chi phí khác request tính toán CPU nặng.

### 4.1. Admission control và bounded queue

Khi máy chủ đã đạt số request xử lý tối đa, có ba lựa chọn:

| Lựa chọn | Phù hợp khi | Rủi ro cần tránh |
|---|---|---|
| **Chờ một khoảng ngắn trong queue hữu hạn** | Tải đỉnh ngắn, có khả năng phục hồi nhanh | Queue dài khiến deadline hết trước khi tới lượt. |
| **Từ chối sớm** | Không đủ năng lực, chờ thêm cũng không có ích | Cần trả status phù hợp, có thể thêm Retry-After. |
| **Chuyển sang xử lý bất đồng bộ** | Công việc dài, nghiệp vụ hỗ trợ job ID | Phải có trạng thái job, kiểm tra tiến độ, kiểm soát hàng đợi và độ bền dữ liệu. |

Mô hình pseudo-code cho một handler đồng bộ:

~~~text
Khi request đi vào:
    nếu không lấy được permit trước deadline:
        trả 503 Service Unavailable (khi quá tải dịch vụ)
        có thể thêm Retry-After nếu có ước lượng hợp lệ
        kết thúc

    thử:
        thực thi công việc trong phạm vi permit
        tạo và hoàn tất response
    cuối cùng:
        giải phóng permit
~~~

**Lưu ý với streaming/async:** “Hoàn tất response” có thể đến sau khi handler trả quyền điều khiển. Permit nào giới hạn một resource dùng suốt đời response phải được giải phóng trong callback **completion/error/cancel**, không giải phóng ngay khi vừa khởi động phát body. Ngược lại, nếu permit chỉ đại diện cho thời gian xử lý CPU hoặc truy vấn DB, có thể giải phóng ngay sau khi không còn dùng resource đó.

Đừng giữ permit của database trong suốt thời gian client tải một video hoặc đợi stream SSE nhiều giờ nếu tác vụ không thực sự còn giữ database connection. Hạn mức phải bám đúng **vòng đời tài nguyên** được bảo vệ.

### 4.2. Status code và tín hiệu quá tải

- **429 Too Many Requests:** client đã gửi quá nhiều request so với chính sách giới hạn áp dụng, thường là theo người dùng, API key, địa chỉ nguồn hoặc quota. Header **Retry-After** có thể cho biết thời gian chờ được đề nghị.
- **503 Service Unavailable:** server tạm thời không thể phục vụ, chẳng hạn vì quá tải hoặc bảo trì; có thể trả **Retry-After**.
- **504 Gateway Timeout:** gateway/proxy không nhận được phản hồi kịp thời từ upstream; đây không nhất thiết là quota của client.
- **502 Bad Gateway:** gateway/proxy nhận phản hồi không hợp lệ từ upstream; cần chẩn đoán phía phụ thuộc.
- **200 OK** với body đầy đủ: request thành công; tuy nhiên điều này không chứng minh hệ thống còn dư khả năng nhận thêm vô hạn request.

**Retry-After** có thể là số giây không âm (ví dụ **Retry-After: 3**) hoặc ngày giờ HTTP. Client cần đọc đúng định dạng, cân nhắc deadline, tránh mọi client cùng retry một thời điểm và không retry vô hạn. Không nên dùng **200 OK** cho một request thực chất bị từ chối rồi buộc client dò một trường lỗi không được hợp đồng mô tả.

Nếu một công việc dài được chấp nhận để chạy ngoài vòng đời request, **202 Accepted** kèm cách kiểm tra tiến độ là một mô hình có thể phù hợp, nhưng job queue vẫn cần giới hạn để tránh dồn tải về phía sau.

## 5. Dịch vụ phụ thuộc mới có thể là giới hạn chặt nhất

Nhiều endpoint không chỉ xử lý logic cục bộ:

~~~mermaid
flowchart LR
    C["Clients"] --> A["API: xác thực và tổng hợp"]
    A --> D["DB: pool 24 connections"]
    A --> S["Search: quota 12 tác vụ đồng thời"]
    A --> P["Payments: quota theo API key"]
~~~

Giả sử một replica ứng dụng có pool database **24 connection**, trong đó muốn giữ **4 connection dự phòng** cho luồng quản trị/công việc khác. Ngân sách ban đầu dành cho truy vấn đồng thời từ luồng đang xét chỉ khoảng **20**. Nếu một request giữ một DB connection suốt khi truy vấn, số truy vấn DB đồng thời không nên vượt ngân sách này; **không có nghĩa toàn bộ HTTP server chỉ được nhận 20 request**, vì các request không sử dụng DB hoặc đã kết thúc truy vấn có thể tiếp tục phần việc khác.

Nếu cùng một database được **ba replica** truy cập và giới hạn toàn hệ thống là **60 connections**, không thể mặc định mỗi replica được sử dụng 60. Phải phân bổ ngân sách xuyên các replica, tính cả worker nền, công cụ quản trị và những dịch vụ khác đang dùng cùng DB.

### 5.1. Một HTTP request có thể tạo nhiều downstream request

Ví dụ endpoint **GET /dashboard** gọi:

- một truy vấn database;
- ba yêu cầu tới search service để lấy các danh sách;
- một yêu cầu tới notification service.

Nếu 50 request dashboard chạy cùng lúc, search có thể thấy **tối đa 150** lời gọi đang bay nếu ba lời gọi được fan-out song song mà không có giới hạn theo dependency. Giới hạn 50 HTTP request phía application **chưa đủ** để bảo vệ search.

Thiết kế thêm **bulkhead per dependency**: ví dụ toàn replica chỉ cho phép tám search call đang hoạt động và tối đa 20 tác vụ chờ hữu hạn, hoặc giới hạn phân bổ rõ ràng theo khả năng thực tế. Khi search chậm, nhóm request khác không gọi search vẫn có cơ hội được xử lý.

### 5.2. Ngân sách không phải phép lấy min đơn giản trong mọi tình huống

Với một pipeline mà **mỗi** request luôn đồng thời giữ một slot ở tất cả tầng suốt vòng đời của nó, mức song song hiệu quả sẽ bị chặn bởi **giới hạn chặt nhất**. Nhưng hệ thống thực tế có các pha khác nhau: xác thực, truy vấn DB, gọi search, tạo body, truyền tới client. Mỗi pha giữ tài nguyên trong khoảng thời gian khác nhau. Vì vậy:

- Chọn **global cap** để bảo vệ tài nguyên tổng của client và application.
- Chọn **per-dependency cap** dựa trên số kết nối, quota và khả năng phục vụ của từng downstream.
- Chọn **per-operation cap** nếu một số request đặc biệt nặng hoặc fan-out lớn.
- Đo thời gian đợi permit để biết nghẽn thực sự nằm ở tầng nào.

Một request không nên giữ nhiều permit không cần thiết trong lúc chờ một tài nguyên khác; tránh thứ tự cấp phép khác nhau giữa các luồng có thể gây deadlock hoặc làm lãng phí khả năng xử lý.

## 6. Ví dụ Java 11+: tối đa tám GET in-flight

Java **HttpClient** hỗ trợ gửi đồng bộ bằng **send()** và bất đồng bộ bằng **sendAsync()**. Gọi **sendAsync()** trong một vòng lặp 10.000 lần có thể tạo lượng công việc chờ rất lớn; việc “async” chỉ nói cách lời gọi hoàn tất, **không tự tạo giới hạn concurrency phù hợp với ứng dụng**.

Ví dụ sau minh họa cách giữ **tối đa tám request đang thực thi** khi xử lý danh sách URL. Dùng **ExecutorCompletionService** để lấy kết quả theo thứ tự hoàn thành; không tạo 10.000 task cùng lúc. Endpoint là địa chỉ ví dụ, cần thay bằng API thật trước khi chạy.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BoundedHttpRequests {
    private static final int MAX_IN_FLIGHT = 8;

    public static void main(String[] args) throws Exception {
        List<URI> urls = new ArrayList<>();
        for (int id = 1; id <= 40; id++) {
            urls.add(URI.create("https://api.example.com/items/" + id));
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        ExecutorService workers = Executors.newFixedThreadPool(MAX_IN_FLIGHT);
        CompletionService<Result> finished =
                new ExecutorCompletionService<>(workers);
        Iterator<URI> remaining = urls.iterator();
        int inFlight = 0;

        try {
            // Đưa vào tối đa MAX_IN_FLIGHT tác vụ đầu tiên.
            while (remaining.hasNext() && inFlight < MAX_IN_FLIGHT) {
                URI uri = remaining.next();
                finished.submit(fetch(client, uri));
                inFlight++;
            }

            // Mỗi khi một tác vụ xong, nạp thêm tối đa một tác vụ mới.
            while (inFlight > 0) {
                Future<Result> future = finished.take();
                try {
                    Result result = future.get();
                    System.out.println(result.uri + " -> HTTP " + result.status);
                } catch (ExecutionException ex) {
                    System.err.println("Request lỗi: " + ex.getCause());
                }
                inFlight--;

                if (remaining.hasNext()) {
                    URI uri = remaining.next();
                    finished.submit(fetch(client, uri));
                    inFlight++;
                }
            }
        } finally {
            // Hủy tác vụ còn chạy nếu main dừng do ngoại lệ/interrupt.
            workers.shutdownNow();
        }
    }

    private static Callable<Result> fetch(HttpClient client, URI uri) {
        return () -> {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(10))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            // Đọc và bỏ body để ví dụ không giữ toàn bộ payload trong RAM.
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            return new Result(uri, response.statusCode());
        };
    }

    private static final class Result {
        final URI uri;
        final int status;

        Result(URI uri, int status) {
            this.uri = uri;
            this.status = status;
        }
    }
}
~~~

Mẫu này có các tính chất:

1. **Số task đã submit nhưng chưa hoàn tất không vượt tám**. Khi một request kết thúc thành công hoặc lỗi, chương trình mới submit URL tiếp theo.
2. **HttpClient được dùng chung**, cho phép thư viện quản lý kết nối và tái sử dụng khi phù hợp. Tạo HttpClient mới cho từng URL thường gây thêm chi phí kết nối và làm khó quản lý tài nguyên.
3. **BodyHandlers.discarding()** tiêu thụ và bỏ body. Nó phù hợp với ví dụ chỉ cần status; nếu cần JSON, chọn body handler phù hợp và tính cả bộ nhớ cho **số body đồng thời**. Với response lớn hoặc stream dài, đọc body theo luồng và giữ permit cho đến khi tiêu thụ/đóng xong.
4. **Kết quả được xử lý theo thứ tự hoàn thành**, không bảo đảm thứ tự URL ban đầu. Nếu nghiệp vụ yêu cầu giữ thứ tự, cần gắn ID/chỉ số và bộ đệm hữu hạn hoặc bước sắp xếp phù hợp.
5. **Lỗi mạng được báo**, nhưng mẫu chưa triển khai retry, phân loại status hay lưu kết quả lâu dài. Status 429/503 là phản hồi HTTP, vì vậy không tự động biến thành **ExecutionException**.
6. **connectTimeout** chủ yếu giới hạn giai đoạn kết nối; timeout request ở đây dành cho cuộc gọi hữu hạn. Với SSE/stream lâu dài, cần chính sách timeout, hủy và quản lý permit riêng.

Mã ví dụ xây sẵn danh sách 40 URI để dễ hiểu. Với hàng triệu bản ghi đầu vào, nên lấy URI từ **iterator hoặc nguồn có kiểm soát**, thay vì tích lũy hàng triệu URI vào List trước khi bắt đầu. Trong ví dụ, hàng đợi của executor được giữ hữu hạn vì luồng main chỉ submit tối đa tám tác vụ một thời điểm; việc dùng **newFixedThreadPool** một mình không tự bảo đảm queue hữu hạn nếu code khác gọi submit không kiểm soát.

### 6.1. Giới hạn đúng với sendAsync()

Nếu chọn **sendAsync()**, có thể dùng semaphore hoặc scheduler hữu hạn:

~~~text
Chỉ khởi tạo request mới khi còn permit.
Đăng ký callback để nhận kết quả và lỗi.
Giải phóng permit khi body đã hoàn tất/đóng hoặc request bị hủy.
Callback hoàn tất phải chạy cả ở nhánh lỗi; không để rò permit.
~~~

Chi tiết quan trọng: **sendAsync(..., BodyHandlers.ofInputStream())** có thể hoàn thành future sau khi headers đến và InputStream đã sẵn sàng, trong khi application **vẫn đang đọc body**. Nếu giới hạn của bạn nhằm khống chế request/response đang mở, **không được thả permit tại thời điểm future có InputStream**. Với **BodyHandlers.ofString()**, future thường hoàn tất sau khi body đã được thu thập để tạo String; lúc đó cần tiếp tục xét lượng bộ nhớ cho các response hoàn chỉnh đang chờ xử lý.

Khi dùng semaphore, mọi nhánh hủy, timeout và exception phải giải phóng permit đúng **một lần**. Cần phân biệt “giữ slot của client tới khi body xong” với “giữ slot của downstream chỉ trong lúc gọi downstream”; đây là hai khoảng thời gian khác nhau.

## 7. Backpressure, hàng đợi và deadline

Giả sử hệ thống nhận 200 request/giây nhưng chỉ xử lý xong 100 request/giây. Hàng đợi sẽ tăng khoảng 100 request mỗi giây nếu không có điều tiết. Sau 30 giây có thể tồn đọng khoảng 3.000 request, đa số có nguy cơ đã vượt thời gian chờ của người dùng. **Tăng queue không tạo thêm năng lực xử lý.**

### 7.1. Backpressure đi từ nơi bão hòa tới nơi tạo tải

Một chính sách lành mạnh có thể áp dụng lần lượt:

1. **Giới hạn tác vụ active** bằng semaphore/pool/bulkhead.
2. **Giới hạn số tác vụ chờ**, đặt thời gian chờ tối đa hoặc deadline.
3. Nếu không còn slot và không thể chờ hợp lý, **từ chối sớm** với status hoặc lỗi ứng dụng phù hợp.
4. Client thấy 429/503 hoặc tín hiệu chờ thì **giảm tốc độ, áp dụng retry có kiểm soát hoặc báo lỗi**, không mở thêm vô hạn request.
5. Với công việc nặng và có thể trì hoãn, chuyển qua **job queue** bền vững với giới hạn riêng và cơ chế tra cứu kết quả.

Backpressure ở tầng mạng như **TCP flow control**, **HTTP/2 stream/connection flow control** hay **QUIC flow control** giúp điều tiết byte truyền, nhưng **không tự giới hạn** số task nghiệp vụ trong hàng đợi của bạn. Một gateway có thể nhận header rất nhanh và tạo công việc bất chấp client đang đọc body chậm.

### 7.2. Deadline cần tính cả thời gian xếp hàng

Nếu client chỉ có **2 giây** cho một thao tác, nhưng đợi **1,8 giây** để lấy permit rồi vẫn gửi request có timeout **2 giây**, tổng thời gian thực có thể vượt kỳ vọng. Hãy tính deadline từ **đầu thao tác**, trừ thời gian đã chờ, và dùng ngân sách còn lại cho kết nối, xử lý, đọc body, retry nếu có.

~~~text
Deadline tổng: 2.000 ms
  ├── Chờ permit:       300 ms
  ├── Kết nối/TLS:      100 ms
  ├── Xử lý upstream:   900 ms
  ├── Đọc response:     200 ms
  └── Dư địa còn lại:   500 ms
~~~

Nếu không đủ thời gian để hoàn tất một lần thử có ý nghĩa, trả timeout/hủy sớm sẽ tiết kiệm tài nguyên hơn việc tiếp tục đưa request vào queue. Khi gọi downstream, application nên truyền giới hạn thời gian hợp lý và chấm dứt các việc còn lại khi request gốc không còn cần kết quả.

### 7.3. Chờ công bằng và tránh starvation

Một hàng đợi FIFO có thể dễ triển khai nhưng request nặng chiếm tài nguyên lâu và làm request nhẹ chờ. Có thể thiết kế queue theo lớp ưu tiên, người dùng hoặc loại công việc, miễn có hạn mức và cơ chế tránh **starvation** cho nhóm ưu tiên thấp. Giới hạn theo tenant là quan trọng khi một khách hàng gửi nhiều request hoặc một cron job hoạt động cùng lúc với giao diện người dùng.

## 8. Retry, redirect và các tình huống tạo tải ngoài dự kiến

### 8.1. Retry làm tăng tải ngay ở lúc server đang yếu

Giả sử máy chủ đang xử lý chậm và 100 client đều timeout. Nếu mỗi client lập tức retry ba lần, phía origin có thể nhận thêm 300 request đúng lúc ít khả năng xử lý nhất. Nếu qua nhiều tầng gọi dịch vụ, retry ở **mỗi tầng** còn khuếch đại số lần gọi tới dependency.

Chính sách retry nên:

- Chỉ retry những lỗi **có khả năng tạm thời** và các thao tác **an toàn để lặp lại** theo hợp đồng. **GET** thường là ứng viên thích hợp; **POST** không được retry mù nếu có thể tạo giao dịch hai lần. Với thao tác ghi cần cân nhắc **idempotency key** và trạng thái thực tế.
- Có **số lần thử tối đa**, **deadline tổng**, **exponential backoff** kèm **jitter** để các client không đồng loạt đánh lại.
- Tôn trọng **Retry-After** nếu có và hợp lý với deadline/quota; giá trị có thể ở dạng delta-seconds hoặc HTTP-date.
- Tính **mỗi lần retry** vào cùng ngân sách concurrency/rate, không mở luồng retry riêng không chịu giới hạn.
- Dừng khi người dùng hủy hoặc khi kết quả không còn hữu ích.

**429** và **503** có thể là tín hiệu nên giảm nhịp; chúng không bảo đảm rằng retry chắc chắn thành công. **502/504** cần phân tích gateway/upstream; việc retry phải xét phương thức và hậu quả có thể xảy ra. Nếu một request đã được server xử lý nhưng response thất lạc, client không thể dựa vào timeout để khẳng định thao tác chưa được thực hiện.

### 8.2. Redirect có thể chuyển tải sang origin khác

Khi server trả **3xx** và client follow redirect, request mới có thể đi tới **host khác**. Ngân sách per-host, chính sách Authorization/cookie và số lần redirect phải phù hợp origin đích; không xem nhiều URL redirect là không tốn thêm request. Một redirect chain dài tăng round trip và tạo tải tới nhiều tầng.

Với Java HttpClient, chính sách follow redirects phụ thuộc cấu hình client. Không nên mặc định mọi redirect được theo tự động hoặc phương thức/body được giữ nguyên trong mọi loại redirect. Hãy quan sát status 301, 302, 303, 307, 308 và endpoint cuối cùng để giải thích hành vi thực tế.

## 9. Chọn ngưỡng và điều chỉnh dựa trên số liệu

### 9.1. Đặt thử nghiệm có kiểm soát

Một quy trình thực tế cho **GET /api/search**:

1. Xác định mục tiêu: throughput, **p50/p95/p99 latency**, tỷ lệ lỗi, giới hạn tài nguyên và thời gian chờ chấp nhận được.
2. Kiểm tra topology: bao nhiêu replica, request fan-out tới đâu, pool/quota của từng downstream, dữ liệu có cache hay không.
3. Bắt đầu ở giới hạn nhỏ, ví dụ 4 request in-flight/client và ngân sách server/dependency rõ ràng.
4. Tăng dần concurrency trong một bài thử tải kiểm soát, giữ đặc điểm request và tổng thời gian đo nhất quán.
5. Ở mỗi mức, ghi throughput **thành công**, latency theo percentile, **queue wait**, 429/503/timeout, CPU, memory, connection pool và dependency latency.
6. Dừng tăng khi lợi ích throughput giảm rõ, latency/queue tăng mạnh, tỷ lệ lỗi vượt ngưỡng hoặc tài nguyên gần mức dự phòng. Chọn cấu hình còn headroom cho biến động thực tế.

Các con số như **4**, **8**, **16** chỉ là điểm thử nghiệm; không thay cho đo lường trên tải và dữ liệu tương tự sản xuất.

### 9.2. Bảng quan sát giúp tìm đúng tầng nghẽn

| Tín hiệu | Gợi ý nguyên nhân | Hướng phân tích |
|---|---|---|
| Client in-flight luôn chạm cap, server còn rất rảnh | Cap client có thể đang hạn chế throughput | Đo thêm rồi thử tăng một nấc. |
| Throughput không tăng, p95/p99 tăng khi tăng concurrency | Tầng nào đó bão hòa | Xem CPU, DB pool, queue và dependency latency. |
| Đợi connection pool DB dài nhưng CPU server còn rảnh | Database hoặc pool DB là điểm nghẽn | Giới hạn DB queries, tối ưu SQL/pool; không chỉ tăng HTTP worker. |
| Queue chờ application tăng, nhiều request hết deadline | Admission/queue chưa phù hợp năng lực | Rút queue, từ chối sớm hoặc giảm tải upstream. |
| Có nhiều 429 và Retry-After | Chạm chính sách rate/quota | Giảm nhịp request, dùng rate limiter và tuân theo thời gian chờ. |
| Nhiều 503/504 khi backend chậm | Origin hoặc upstream quá tải/timeout | Kiểm tra dependency, timeouts, retry và fan-out. |
| Heap tăng theo số request đang bay | Giữ toàn bộ response, buffer/queue quá lớn | Đọc body phù hợp, giới hạn queue, đóng stream và cấp permit đúng vòng đời. |
| p99 cao dù p50 ổn | Tail latency do tranh chấp, queue hoặc request nặng | Phân tách nhóm request, tracing và đo thời gian chờ từng tầng. |

Không chỉ nhìn **RPS tổng**: hệ thống có thể tạo nhiều response lỗi rất nhanh và RPS cao nhưng thông lượng hữu ích thấp. Hãy đo **successful RPS** và tỉ lệ timeout/retry cùng lúc.

### 9.3. Giới hạn cố định và điều chỉnh thích nghi

**Giới hạn cố định** (ví dụ tám request/client, 20 DB query/replica) dễ giải thích và là bước khởi đầu tốt. Nhưng nếu tải và độ trễ thay đổi liên tục, có thể dùng **adaptive concurrency control**: tăng chậm khi độ trễ và lỗi ổn định, giảm nhanh khi xuất hiện dấu hiệu quá tải. Cần bộ đo đủ tin cậy, mức min/max an toàn và cơ chế tránh dao động.

Không nên chỉ thấy latency tăng rồi tự động tăng concurrency: nếu latency tăng do bão hòa, tăng slot sẽ khiến nghẽn thêm nặng. Cũng không nên chỉ giảm concurrency khi lưu lượng cao nhưng tài nguyên còn rảnh: cần phân biệt giới hạn nhân tạo với năng lực thực.

## 10. Bài toán tình huống: trang tổng hợp học tập

Một ứng dụng có ba endpoint:

- **GET /api/lessons/{id}** trả JSON nhỏ, máy chủ xử lý nhanh và dữ liệu có thể cache.
- **GET /api/search?q=...** gọi search service có giới hạn 12 truy vấn đồng thời trên mỗi replica.
- **GET /api/report/export** tạo CSV lớn và truyền body trong nhiều giây.

Giả sử client đang dự kiến mở **60 request** cùng lúc để dựng một dashboard. Nếu giới hạn tổng client là **8**, có thể đặt ngân sách nhỏ hơn cho search, ví dụ **4** search request đang hoạt động, để các request lấy lesson không bị chặn hoàn toàn. Với report export, đặt một ngân sách riêng nhỏ hơn cho số luồng body kéo dài và không giữ database permit sau khi đã hoàn tất truy vấn.

Ở server, search service chỉ chịu **12 truy vấn đồng thời trên mỗi replica**. Application có thể đang nhận nhiều hơn 12 HTTP request nếu một phần request chỉ đọc cache, không truy vấn search, nhưng **các lời gọi thật tới search** phải tuân thủ giới hạn đó. Nếu có nhiều replica và search service thực tế sử dụng chung một quota toàn cụm, cần phân phối quota hoặc dùng bộ kiểm soát dùng chung; **12 trên mỗi replica** có thể vượt quota toàn cụm.

Nếu nhận 429, client không nên tạo thêm một vòng retry mới ngoài ngân sách 8/4. Thay vào đó, ghi nhận phản hồi, xét **Retry-After**, deadline và điều tiết tốc độ. Nếu report export bị hủy, client cần đóng response body; application cần dừng phần sinh nội dung không còn cần thiết và giải phóng những slot tương ứng.

Điểm chính của tình huống là **mỗi giới hạn bảo vệ một tài nguyên được xác định**: tổng HTTP in-flight, số search call, số export đang truyền và dung lượng queue. Con số cụ thể phải được xác nhận bằng đo tải.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Một client giữ đúng tám request in-flight nhưng mỗi request chỉ mất 10 ms. Điều này có bảo đảm client không vượt quota 100 request/phút không?

**Trả lời:** Không. Concurrency cap không giới hạn số request bắt đầu trong mỗi phút. Cần thêm **rate limiter** nếu server áp quota theo thời gian.

**Câu 2.** HTTP/2 multiplex được 100 stream qua một kết nối. Backend có nhất thiết xử lý an toàn 100 truy vấn database đồng thời không?

**Trả lời:** Không. Giới hạn stream của giao thức không phải năng lực DB. Cần ngân sách riêng theo tài nguyên và yêu cầu hiệu năng.

**Câu 3.** Trong trạng thái ổn định, throughput trung bình là 50 request/giây, thời gian in-flight trung bình là 0,4 giây. Theo Little's Law, số request in-flight trung bình gần bao nhiêu?

**Trả lời:** \(50 \times 0,4 = 20\) request. Không được coi 20 là giới hạn tối ưu mà chưa đo phân phối độ trễ và các điểm nghẽn.

**Câu 4.** Khi một HTTP handler bắt đầu trả SSE nhưng luồng sẽ mở một giờ, nếu permit bảo vệ số HTTP stream mở thì có nên giải phóng permit ngay khi headers đã gửi?

**Trả lời:** Không. Nếu permit bảo vệ stream đang mở, phải giữ cho tới khi stream hoàn thành, lỗi hoặc bị hủy. Với permit dành cho DB query đã kết thúc thì có thể giải phóng sớm hơn.

**Câu 5.** Một endpoint gọi search service ba lần song song. Có 40 request HTTP in-flight. Tối đa bao nhiêu search call có thể xuất hiện nếu không đặt giới hạn phụ thuộc?

**Trả lời:** Có thể tới **120** search call in-flight trong tình huống mỗi request đều fan-out đồng thời ba call. Cần kiểm soát concurrency theo search dependency.

**Câu 6.** Server trả **503 Service Unavailable**, **Retry-After: 5**. Client có nên gửi lại ngay năm lần không?

**Trả lời:** Không. Nên xét chờ ít nhất theo thông tin đề nghị khi phù hợp, áp dụng giới hạn retry và deadline tổng, jitter, tính retry vào cùng ngân sách concurrency/rate. Chỉ retry khi ngữ nghĩa thao tác cho phép.

**Câu 7.** Một chương trình dùng newFixedThreadPool(8) nhưng submit một triệu Callable trong một vòng lặp. Bộ nhớ có được giới hạn chỉ theo tám task không?

**Trả lời:** Không. Tám là số worker chạy đồng thời, còn queue executor có thể chứa rất nhiều task chờ. Cần kiểm soát **số task đã submit nhưng chưa hoàn tất** hoặc dùng queue có giới hạn và chính sách từ chối/backpressure.

**Câu 8.** Sau khi tăng client concurrency từ 8 lên 32, successful RPS không đổi, p99 tăng mạnh và thời gian chờ lấy DB connection tăng. Nên tiếp tục tăng lên 64 không?

**Trả lời:** Không có cơ sở. Dấu hiệu cho thấy DB/pool hoặc logic phụ thuộc đã bão hòa. Cần kiểm tra truy vấn/pool, giảm hoặc điều tiết mức gọi DB và đo lại thay vì tăng thêm request in-flight.

## 12. Checklist khi triển khai và tài liệu tham khảo

Trước khi đưa một ứng dụng HTTP nhiều request song song vào môi trường thật, hãy xác nhận:

- Có định nghĩa **in-flight** rõ ràng và permit được giải phóng ở đúng thời điểm hoàn thành, lỗi hoặc hủy.
- Có **global cap**, giới hạn nhóm nặng và ngân sách theo dependency/quota khi cần.
- Queue có giới hạn; thời gian chờ permit và deadline được đo.
- Retry, redirect và fan-out không vượt ngân sách hoặc phá vỡ quota.
- Đã xử lý status **429/503**, **Retry-After**, timeout và việc hủy request.
- Đã đo successful throughput, p95/p99, error rate, queue wait, pool saturation và bộ nhớ trên tải đại diện.
- Có bảo vệ riêng cho response body lớn hoặc luồng lâu dài; HTTP/2/HTTP/3 multiplexing không thay thế admission control.

**Nguồn để tra cứu sâu hơn:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): mã trạng thái, retry, Retry-After, redirect và ngữ nghĩa các phương thức.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): **429 Too Many Requests**.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): kết nối và framing của HTTP/1.1.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing, stream và **SETTINGS_MAX_CONCURRENT_STREAMS**.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP trên QUIC và quản lý stream.
- [Java 11 HttpClient API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): send, sendAsync, cấu hình kết nối và timeout.
- [Java 11 ExecutorCompletionService API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): lấy kết quả tác vụ theo thứ tự hoàn thành.

**Ghi nhớ:** Hạn mức song song hiệu quả là **ngân sách đồng bộ từ client tới máy chủ và từng dịch vụ phụ thuộc**, có hàng đợi hữu hạn, deadline, retry hợp lý và khả năng quan sát. Tăng concurrency chỉ có ích khi hệ thống còn năng lực xử lý; khi latency và queue đã tăng nhưng throughput không tăng, cần xử lý điểm nghẽn và điều tiết tải thay vì tạo thêm request.
