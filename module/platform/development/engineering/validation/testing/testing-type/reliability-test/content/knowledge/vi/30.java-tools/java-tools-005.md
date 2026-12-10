# Công cụ phát tải duy trì workload trong thời gian gây lỗi

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một fault chỉ cho thấy hành vi hệ thống dưới lỗi khi có workload đại diện đang chạy. Nếu chỉ gây lỗi khi hệ thống nhàn rỗi, nhóm có thể bỏ sót tình trạng cạn connection, queue tích lũy, retry khuếch đại tải, latency tăng hoặc các request quan trọng bị starvation. Ngược lại, nếu công cụ phát tải tự bão hòa, kết quả đo sẽ phản ánh giới hạn của máy phát tải thay vì giới hạn của hệ thống được kiểm thử.

Bài học này hướng dẫn cách chọn và sử dụng công cụ phát tải bằng Java để duy trì workload ổn định trước, trong và sau một fault. Trọng tâm là mô hình tải theo arrival rate hoặc concurrency, giữ workload xuyên suốt fault window, kiểm soát giới hạn của load generator, đồng bộ mốc thời gian với fault injection, đo latency/error/throughput và xác minh hệ thống phục hồi sau khi fault kết thúc.

Sau bài học, bạn có thể:

- Giải thích vì sao phải duy trì workload trong toàn bộ fault window.
- Chọn công cụ phù hợp như Gatling Java DSL, Apache JMeter hoặc Java HttpClient.
- Phân biệt open workload model và closed workload model.
- Thiết kế ramp-up, steady-state, burst, soak và recovery phase.
- Duy trì arrival rate có kiểm soát trong khi dependency chậm hoặc lỗi.
- Giới hạn concurrency và tài nguyên của load generator.
- Nhận diện coordinated omission, generator saturation và sai lệch do retry.
- Đồng bộ load test với fault injection và ghi marker cho từng giai đoạn.
- Đo throughput, latency percentile, error rate, queue age, saturation và recovery time.
- Đánh giá SLI/SLO và bằng chứng phục hồi theo mục tiêu độ tin cậy.

## 1. Vì sao cần phát tải trong lúc gây lỗi?

Fault injection tạo ra một điều kiện bất thường như dependency timeout, database chậm, broker tạm ngừng, node bị restart hoặc một vùng mạng bị gián đoạn. Nhưng hệ thống có thể phản ứng khác nhau tùy mức tải tại thời điểm fault.

Ví dụ, khi Inventory API bị chậm:

- Ở tải thấp, một vài request chờ lâu nhưng thread pool vẫn còn chỗ.
- Ở tải bình thường, connection pool có thể bắt đầu tăng thời gian chờ.
- Ở tải cao, request tích tụ, timeout xảy ra ở nhiều tầng và retry tạo thêm request.
- Sau khi dependency phục hồi, backlog và retry có thể tạo burst khiến dịch vụ tiếp tục quá tải.

Nếu fault chỉ được kích hoạt khi không có workload, nhóm sẽ không nhìn thấy hiệu ứng lan truyền này. Vì vậy, load generator cần duy trì một luồng request đại diện trong toàn bộ thử nghiệm để đo hành vi trước, trong và sau fault.

### 1.1 Các giai đoạn cần có

Một lần chạy có thể chia thành các giai đoạn:

1. **Warm-up:** khởi động ứng dụng, connection pool, cache và load generator; loại bỏ ảnh hưởng khởi tạo khỏi phép đo chính.
2. **Baseline:** phát tải ổn định khi hệ thống chưa có fault để lấy mốc so sánh.
3. **Fault activation:** bắt đầu fault trong khi workload vẫn đang chạy.
4. **Fault hold:** duy trì cùng profile tải trong thời gian fault để quan sát suy giảm và bảo vệ tài nguyên.
5. **Fault removal:** gỡ fault nhưng tiếp tục giữ workload để quan sát quá trình phục hồi.
6. **Recovery observation:** đo thời gian queue drain, latency trở lại, error rate và SLI ổn định.
7. **Cool-down:** giảm tải có kiểm soát và thu thập báo cáo cuối.

Không nên dừng load generator khi fault bắt đầu. Nếu dừng, nhóm sẽ mất dữ liệu về hành vi khi sự cố đang xảy ra. Cũng không nên tăng tải cùng thời điểm fault nếu mục tiêu là cô lập tác động của fault; hãy thay đổi một biến tại một thời điểm trừ khi đang kiểm thử kịch bản burst có chủ đích.

### 1.2 Tải đại diện quan trọng hơn số request lớn

Workload cần phản ánh hành trình thực tế:

- tỷ lệ đọc và ghi;
- kích thước request/response;
- số bước trong một giao dịch;
- phân bố tenant hoặc user;
- cache hit/miss;
- tỷ lệ request thành công và lỗi;
- tần suất gọi dependency;
- thời gian think time;
- phân bố payload và dữ liệu;
- các hành trình ưu tiên khác nhau.

Một bài test chỉ gọi health endpoint với tốc độ rất cao có thể đo khả năng phản hồi của health endpoint, nhưng không chứng minh hành trình đặt hàng hoặc thanh toán chịu lỗi tốt. Chọn API hoặc kịch bản nghiệp vụ phù hợp với giả thuyết kiểm thử.

## 2. Mô hình workload: open và closed

Cách phát tải ảnh hưởng trực tiếp đến kết quả. Hai mô hình phổ biến là open workload và closed workload.

### 2.1 Open workload model

Open model tạo request hoặc session theo một arrival rate đã định, độc lập tương đối với thời gian phản hồi của hệ thống. Ví dụ, hệ thống nhận 100 giao dịch mới mỗi giây dù response time tăng.

Mô hình này phù hợp khi muốn mô phỏng lượng request đến từ người dùng, thiết bị hoặc hệ thống bên ngoài. Nó giúp quan sát điều gì xảy ra khi hệ thống chậm nhưng lưu lượng đến vẫn tiếp tục.

Nếu response time tăng, số request đang chạy có thể tăng. Điều này làm lộ ra queue growth, connection exhaustion và saturation. Load generator phải có giới hạn concurrency và báo rõ khi không thể phát đủ arrival rate.

### 2.2 Closed workload model

Closed model duy trì một số lượng user/session đồng thời. Một user thường gửi request, chờ response, nghỉ một khoảng thời gian rồi mới gửi request tiếp.

Khi hệ thống chậm, mỗi user gửi ít request hơn. Tổng arrival rate tự giảm theo response time. Mô hình này phù hợp với một số workload có số client đồng thời hữu hạn, nhưng có thể che giấu quá tải nếu mục tiêu là kiểm tra hệ thống trước lượng request đến không đổi.

### 2.3 So sánh

| Đặc điểm | Open model | Closed model |
|---|---|---|
| Điều khiển chính | Arrival rate | Số user/session đồng thời |
| Khi hệ thống chậm | Request đến vẫn theo lịch, concurrency tăng | User chờ lâu nên arrival rate giảm |
| Phù hợp | API có lưu lượng đến độc lập, event producer, workload bên ngoài | Người dùng tương tác có think time và số phiên giới hạn |
| Rủi ro | Generator phải đủ năng lực giữ tốc độ | Có thể che giấu saturation khi response time tăng |
| Chỉ số cần xem | Offered rate, achieved rate, in-flight, dropped arrivals | Concurrent users, throughput, response time |

Không có mô hình nào luôn đúng. Hãy chọn theo hành vi của nguồn tải thực tế. Với kiểm thử dependency fault và quá tải, open model thường hữu ích để giữ offered load không đổi khi hệ thống suy giảm. Với hành trình người dùng có think time, closed model có thể bổ sung góc nhìn trải nghiệm.

### 2.4 Offered load và achieved load

Phải phân biệt:

- **Offered load:** lượng request mà test dự định gửi.
- **Achieved load:** lượng request generator thực sự gửi được.
- **Completed throughput:** số request hoàn tất trong một đơn vị thời gian.
- **In-flight:** số request đã gửi nhưng chưa hoàn tất.
- **Dropped/skipped arrivals:** request lẽ ra phải được phát nhưng bị bỏ vì generator hoặc giới hạn concurrency.

Nếu offered load là 500 request/giây nhưng achieved load chỉ 280 request/giây, không thể kết luận hệ thống chịu được 500 request/giây. Báo cáo phải thể hiện chênh lệch này.

## 3. Chọn công cụ phát tải bằng Java

Các công cụ khác nhau ở mô hình tải, khả năng viết kịch bản, phân phối tải, báo cáo và độ phức tạp vận hành.

| Công cụ | Cách sử dụng | Điểm mạnh | Điều cần lưu ý |
|---|---|---|---|
| Gatling Java DSL | Viết simulation bằng Java và chạy qua Gatling | Mô hình open/closed, kịch bản có thể quản lý bằng code, báo cáo latency | Cần hiểu injection profile và số request thực tế trong mỗi session |
| Apache JMeter | Công cụ Java với Test Plan, Thread Group, Timer và Listener | Nhiều giao thức/plugin, chạy GUI hoặc non-GUI, hỗ trợ distributed testing | Cần cấu hình timer, thread và backend metrics; GUI không phù hợp tải lớn |
| Java HttpClient harness | Tự viết load generator bằng JDK | Kiểm soát lịch phát, header, payload, correlation ID và logic nghiệp vụ | Phải tự quản lý histogram, timeout, concurrency và báo cáo |
| Java test framework + client | Dùng JUnit hoặc framework test để chạy kịch bản có giới hạn | Tốt cho integration/reliability test có thể lặp | Không nên dùng test runner đơn giản làm load generator lớn nếu thiếu kiểm soát arrival rate |

Chọn công cụ theo mục tiêu:

- Gatling phù hợp với kịch bản tải có thể quản lý bằng code, injection profile và báo cáo.
- JMeter phù hợp khi nhóm cần giao diện xây Test Plan, nhiều plugin hoặc mô phỏng giao thức đa dạng.
- Java HttpClient harness phù hợp với workload chuyên biệt, cần phối hợp operation ID, fault marker hoặc dữ liệu nghiệp vụ riêng.

Có thể dùng một công cụ để phát tải và một công cụ khác để tiêm fault. Giữ hai vai trò tách biệt giúp xác định chính xác thời điểm fault và kiểm soát tải độc lập.

## 4. Thiết kế workload ổn định

Một profile tải nên có thông số rõ ràng và có thể lặp lại.

### 4.1 Xác định profile

Ghi các tham số:

- arrival rate mục tiêu hoặc concurrent users;
- thời gian ramp-up;
- thời gian steady-state;
- thời gian fault;
- thời gian recovery observation;
- tỷ lệ từng loại giao dịch;
- payload size và phân bố dữ liệu;
- timeout và deadline của client;
- giới hạn in-flight request;
- think time nếu dùng closed model;
- số load generator và tài nguyên của mỗi máy.

Ví dụ một profile minh họa:

| Giai đoạn | Workload | Thời lượng |
|---|---:|---:|
| Warm-up | 20% tải mục tiêu | 2 phút |
| Baseline | 100 giao dịch/giây | 5 phút |
| Fault hold | 100 giao dịch/giây | 8 phút |
| Recovery | 100 giao dịch/giây | 10 phút |
| Cool-down | Giảm dần về 0 | 1 phút |

Fault được kích hoạt sau khi baseline ổn định và gỡ trước khi recovery observation kết thúc. Trong fault hold và recovery, workload vẫn duy trì ở cùng mức để so sánh trực tiếp.

### 4.2 Ramp-up và steady-state

Ramp-up giúp tránh tạo burst giả do toàn bộ virtual users bắt đầu cùng lúc. Sau ramp-up, giữ steady-state đủ lâu để:

- connection pool ổn định;
- cache đạt trạng thái đại diện;
- JIT và runtime warm-up giảm ảnh hưởng;
- latency và throughput có phân bố ổn định;
- queue không còn biến động chỉ do khởi tạo.

Đừng dùng warm-up làm dữ liệu baseline. Đánh dấu thời gian bắt đầu và kết thúc từng giai đoạn trong report.

### 4.3 Burst và soak

- **Burst test:** tăng arrival rate nhanh trong thời gian ngắn để kiểm tra admission control, queue limit và load shedding.
- **Soak test:** duy trì workload trong thời gian dài để phát hiện memory leak, queue growth, connection leak, disk growth hoặc degradation tích lũy.
- **Steady-state fault test:** giữ tải ổn định trong khi một dependency hoặc thành phần bị lỗi.
- **Recovery test:** giữ tải sau khi fault được gỡ để đo thời gian phục hồi và backlog drain.

Không gộp burst, soak và steady-state fault vào một lần chạy nếu không thể phân biệt nguyên nhân của kết quả.

## 5. Gatling Java DSL: duy trì arrival profile

Gatling cung cấp Java DSL để mô tả scenario và injection profile. Ví dụ dưới đây tạo một request đọc độc lập cho mỗi virtual user. Với một request trong mỗi session, tốc độ bắt đầu session có thể được dùng làm gần đúng arrival rate của request; vẫn cần kiểm tra achieved request rate trong báo cáo.

~~~java
import static io.gatling.javaapi.core.CoreDsl.*;
import static io.gatling.javaapi.http.HttpDsl.*;

import java.time.Duration;

import io.gatling.javaapi.core.*;
import io.gatling.javaapi.http.*;

public class SteadyFaultWorkload extends Simulation {

    HttpProtocolBuilder httpProtocol = http
        .baseUrl("http://test-service:8080")
        .acceptHeader("application/json");

    ScenarioBuilder scenario = scenario("account-read")
        .exec(
            http("read-account")
                .get("/api/accounts/test-account")
                .check(status().is(200))
        );

    {
        setUp(
            scenario.injectOpen(
                rampUsersPerSec(10).to(100).during(Duration.ofMinutes(2)),
                constantUsersPerSec(100).during(Duration.ofMinutes(20))
            )
        ).protocols(httpProtocol);
    }
}
~~~

Trong ví dụ:

- Ramp-up tăng dần từ 10 lên 100 session mỗi giây.
- Sau ramp-up, profile giữ 100 session bắt đầu mỗi giây trong 20 phút.
- Mỗi session chỉ gửi một request, nên profile đơn giản để quan sát request arrival.
- Fault injector có thể được điều khiển riêng để kích hoạt trong khoảng steady-state.

Nếu scenario gồm nhiều request hoặc think time, constantUsersPerSec điều khiển tốc độ bắt đầu session, không trực tiếp bảo đảm số request/giây. Hãy tính request rate từ số bước trong scenario và kiểm tra achieved RPS. Nếu mục tiêu là 100 giao dịch nghiệp vụ mỗi giây, hãy định nghĩa một session tương ứng một giao dịch hoàn chỉnh và xác minh tỷ lệ giao dịch hoàn tất.

### 5.1 Kiểm tra response đúng nghiệp vụ

Không chỉ kiểm tra HTTP status. Có thể xác minh trường bắt buộc, operation ID hoặc business status theo hợp đồng API. Tránh tạo một response check quá nặng khiến load generator tốn CPU hơn hệ thống đích.

Với API ghi, dùng dữ liệu test có ID duy nhất hoặc idempotency key phù hợp. Không lặp một payload ghi không idempotent trong hàng nghìn session nếu điều đó tạo dữ liệu trùng ngoài mục tiêu test.

### 5.2 Gắn nhãn fault window

Dùng marker có timestamp ở hệ thống điều phối, log hoặc dashboard để ghi:

- baseline start/end;
- fault start;
- fault severity hoặc profile;
- fault removal;
- recovery observation end.

Không nhất thiết phải nhúng marker vào mọi request nếu làm tăng tải. Có thể dùng event marker ở observability platform và đồng bộ clock giữa các máy.

## 6. Apache JMeter: giữ tải bằng Test Plan

Apache JMeter là công cụ Java có thể mô phỏng request HTTP, JDBC, messaging và nhiều giao thức thông qua plugin. Một Test Plan có thể gồm:

- Thread Group hoặc Concurrency Thread Group;
- HTTP Request Sampler;
- Header Manager và CSV Data Set Config;
- Timer để điều khiển pacing;
- Assertions để kiểm tra response;
- Backend Listener để xuất metric;
- Summary/Aggregate Report để tổng hợp kết quả.

### 6.1 Chọn Thread Group và Timer

Với closed model, số thread mô phỏng số user đồng thời. Khi response chậm, user chờ lâu hơn nên tổng throughput có thể giảm.

Với open model, cần dùng cấu hình điều khiển tốc độ đến hoặc plugin hỗ trợ arrival-rate/throughput shaping. Constant Throughput Timer có thể đặt mục tiêu throughput cho sampler trong phạm vi Test Plan; cần xác minh đơn vị, phạm vi áp dụng và khả năng đạt tốc độ thực tế.

Không tăng thread vô hạn để cố giữ throughput. Nếu số thread tăng nhưng generator không đủ CPU, memory hoặc socket, achieved load vẫn có thể thấp và số liệu latency bị sai.

### 6.2 Chạy non-GUI

Khi phát tải lớn, chạy JMeter ở chế độ non-GUI để giảm overhead giao diện. Ghi kết quả ra file và gửi metric đến backend listener nếu cần quan sát thời gian thực.

Một lệnh minh họa:

~~~bash
jmeter -n -t reliability-workload.jmx -l results.jtl -e -o report
~~~

Trong đó:

- -n chạy non-GUI;
- -t chỉ định Test Plan;
- -l ghi kết quả mẫu;
- -e -o tạo HTML report sau khi chạy.

Đường dẫn, heap và tham số JVM cần điều chỉnh theo môi trường. Không ghi toàn bộ response body nếu payload lớn hoặc có dữ liệu nhạy cảm; chỉ lưu trường cần thiết để kiểm chứng.

### 6.3 Distributed load generation

Nếu một máy không phát đủ tải, JMeter có thể dùng nhiều load generator. Cần xác minh:

- mỗi engine nhận đúng phần tải được phân bổ;
- đồng hồ các máy đồng bộ;
- không dùng chung dữ liệu test gây collision;
- network giữa generator và target đủ năng lực;
- kết quả được tổng hợp mà không đếm trùng;
- fault marker có cùng mốc thời gian;
- một generator bị lỗi không làm các generator khác tăng tải ngoài ý muốn.

Distributed load không tự động bảo đảm offered rate chính xác. Đo achieved rate trên từng engine và tổng hợp kết quả.

## 7. Java HttpClient harness với lịch phát có giới hạn

Khi cần điều khiển chính xác một endpoint hoặc gắn operation ID theo kịch bản riêng, có thể viết harness bằng java.net.http.HttpClient. Ví dụ sau dùng Java 21, một scheduler để phát request theo lịch, virtual thread để thực hiện I/O và semaphore để giới hạn số request đang chạy.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;
import java.util.concurrent.atomic.AtomicLong;

public final class SteadyLoad {
    private static final URI TARGET =
        URI.create("http://test-service:8080/api/health/dependency");

    private static final Duration RUN_FOR = Duration.ofMinutes(15);
    private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(2);
    private static final int MAX_IN_FLIGHT = 200;
    private static final long INTERVAL_NANOS =
        Duration.ofMillis(20).toNanos(); // 50 arrival attempts/second

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

        ScheduledExecutorService clock =
            Executors.newSingleThreadScheduledExecutor();

        ExecutorService requests =
            Executors.newVirtualThreadPerTaskExecutor();

        Semaphore permits = new Semaphore(MAX_IN_FLIGHT);
        LongAdder sent = new LongAdder();
        LongAdder completed = new LongAdder();
        LongAdder successful = new LongAdder();
        LongAdder failed = new LongAdder();
        LongAdder timedOut = new LongAdder();
        LongAdder skipped = new LongAdder();
        LongAdder totalLatencyNanos = new LongAdder();

        AtomicLong nextExpected = new AtomicLong(System.nanoTime());

        ScheduledFuture<?> schedule = clock.scheduleAtFixedRate(() -> {
            long expected = nextExpected.getAndAdd(INTERVAL_NANOS);
            long now = System.nanoTime();

            // Skip overdue ticks instead of emitting a catch-up burst.
            if (now - expected > INTERVAL_NANOS) {
                skipped.increment();
                return;
            }

            if (!permits.tryAcquire()) {
                skipped.increment();
                return;
            }

            sent.increment();
            requests.submit(() -> {
                long start = System.nanoTime();
                try {
                    HttpRequest request = HttpRequest.newBuilder(TARGET)
                        .timeout(REQUEST_TIMEOUT)
                        .GET()
                        .build();

                    HttpResponse<Void> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.discarding()
                    );

                    if (response.statusCode() >= 200
                            && response.statusCode() < 300) {
                        successful.increment();
                    } else {
                        failed.increment();
                    }
                } catch (HttpTimeoutException e) {
                    timedOut.increment();
                    failed.increment();
                } catch (Exception e) {
                    failed.increment();
                } finally {
                    totalLatencyNanos.add(System.nanoTime() - start);
                    completed.increment();
                    permits.release();
                }
            });
        }, 0, INTERVAL_NANOS, TimeUnit.NANOSECONDS);

        Thread.sleep(RUN_FOR.toMillis());

        schedule.cancel(false);
        clock.shutdown();
        clock.awaitTermination(5, TimeUnit.SECONDS);

        requests.shutdown();
        requests.awaitTermination(2, TimeUnit.MINUTES);

        long done = completed.sum();
        long meanLatencyMs = done == 0
            ? 0
            : TimeUnit.NANOSECONDS.toMillis(
                totalLatencyNanos.sum() / done
            );

        System.out.printf(
            "sent=%d completed=%d success=%d failed=%d " +
            "timeouts=%d skipped=%d meanLatencyMs=%d%n",
            sent.sum(), done, successful.sum(), failed.sum(),
            timedOut.sum(), skipped.sum(), meanLatencyMs
        );
    }
}
~~~

Ví dụ này minh họa cơ chế phát tải, không phải một load-testing framework đầy đủ. Các điểm cần hiểu:

- Scheduler phát arrival attempt theo chu kỳ 20 ms, tương đương 50 lần mỗi giây.
- Semaphore giới hạn tối đa 200 request đang in-flight.
- Nếu không còn permit, attempt được ghi nhận là skipped thay vì tạo queue không giới hạn.
- Nếu scheduler chạy trễ quá một chu kỳ, tick bị bỏ qua để tránh phát bù thành burst.
- Một HttpClient được tái sử dụng thay vì tạo mới cho từng request.
- Request có connect timeout và request timeout.
- Counter tách sent, completed, success, failure, timeout và skipped.

Code chỉ ghi mean latency. Khi dùng thật, hãy thêm histogram như HdrHistogram hoặc Micrometer Timer để đo p50/p95/p99; không lưu mọi sample vào một danh sách tăng vô hạn. Cũng cần ghi scheduler lag, achieved rate, CPU, heap, GC, socket và network của máy phát tải.

Virtual thread giúp quản lý nhiều tác vụ I/O thuận tiện nhưng không làm tăng năng lực của dependency. Semaphore vẫn cần giới hạn in-flight theo connection pool, quota và năng lực target. Nếu skipped tăng, generator không giữ được offered rate; lần chạy đó không thể được báo cáo như một phép đo đạt đúng tải mục tiêu.

Thay endpoint ví dụ bằng hành trình thử nghiệm được cho phép. Với thao tác ghi, bổ sung payload, authentication và idempotency phù hợp; không gửi lặp một thao tác gây side effect nếu không có cơ chế chống trùng.

## 8. Giữ workload ổn định trong fault window

Điểm quan trọng của bài test là load profile không vô tình thay đổi khi fault bắt đầu.

### 8.1 Đồng bộ load generator và fault injector

Có thể dùng một orchestrator hoặc pipeline điều khiển hai thành phần:

1. Khởi động load generator.
2. Chờ baseline đạt ngưỡng ổn định.
3. Gửi marker baseline-ready.
4. Kích hoạt fault injector.
5. Gửi marker fault-start và ghi fault profile.
6. Giữ nguyên offered load trong fault hold.
7. Gỡ fault.
8. Gửi marker fault-end.
9. Duy trì workload trong recovery window.
10. Dừng load generator và xuất báo cáo.

Fault injector và load generator nên có quyền điều khiển riêng. Nếu một công cụ quản lý cả hai, vẫn cần log riêng thời điểm bắt đầu/kết thúc và trạng thái thực tế của fault.

### 8.2 Tránh load ramp trùng fault

Nếu load generator vẫn đang ramp khi fault bắt đầu, khó phân biệt hệ thống suy giảm do tải tăng hay do fault. Trước khi kích hoạt fault, xác nhận:

- achieved rate ổn định;
- latency baseline có phân bố ổn định;
- generator không bị saturation;
- queue và resource target ở trạng thái baseline;
- không có warm-up task lớn đang chạy.

Nếu mục tiêu là kiểm tra fault trong burst, hãy ghi rõ đây là một kịch bản khác và dùng baseline tương ứng.

### 8.3 Giữ dữ liệu và hành trình nhất quán

Khi fault xảy ra, không nên thay payload hoặc tỷ lệ hành trình nếu không có chủ đích. Nếu baseline gồm 70% read và 30% write, giữ tỷ lệ đó trong fault và recovery để so sánh.

Với test ghi, dùng dữ liệu riêng, ID duy nhất và idempotency key. Đặt giới hạn dữ liệu tạo ra và kế hoạch cleanup. Không để load generator vô tình tạo hàng triệu bản ghi không có đường đối soát.

## 9. Kiểm soát giới hạn của load generator

Máy phát tải cũng là một hệ thống cần được quan sát. Nếu CPU, memory, network hoặc socket của generator bão hòa, achieved load giảm và latency có thể bị đo sai.

Theo dõi tối thiểu:

- CPU và run queue;
- heap, memory pressure và GC pause;
- số thread/virtual thread và in-flight request;
- open socket và connection pool;
- network throughput và packet loss;
- scheduler lag;
- offered/achieved request rate;
- skipped/dropped arrival;
- response processing overhead;
- thời gian ghi file kết quả.

### 9.1 Dấu hiệu generator saturation

- achieved rate thấp hơn target;
- skipped arrival tăng;
- scheduler lag tăng;
- CPU hoặc GC của generator cao;
- số socket gần giới hạn;
- generator có latency bất thường ngay cả khi target bình thường;
- một load generator có kết quả khác xa các máy còn lại;
- report bị thiếu sample hoặc flush chậm.

Khi có dấu hiệu này, không nên tăng tải target ngay. Hãy giảm overhead, phân phối tải qua nhiều generator hoặc tăng tài nguyên cho generator rồi chạy lại.

### 9.2 Không để kết quả đo bị coordinated omission

Coordinated omission xảy ra khi generator chỉ gửi request tiếp theo sau khi request trước hoàn tất. Khi target chậm, generator gửi ít request hơn và bỏ qua khoảng thời gian mà request lẽ ra phải được gửi. Latency report có thể trông tốt hơn thực tế vì các request không được phát không xuất hiện trong histogram.

Để giảm rủi ro:

- dùng open arrival model khi nguồn tải thực tế là open;
- giữ lịch phát độc lập với response time;
- ghi offered rate, achieved rate và dropped/skipped arrivals;
- ghi latency của các request thực sự gửi;
- không loại bỏ timeout khỏi báo cáo;
- xem xét latency từ thời điểm request dự kiến đến khi hoàn tất nếu framework hỗ trợ;
- kiểm tra scheduler lag và generator saturation.

Không trộn latency của request đã gửi với các arrival bị bỏ mà không ghi rõ cách tính. Báo cáo cần cho biết denominator của từng chỉ số.

### 9.3 Phân phối tải

Nếu cần nhiều máy phát tải, chia target rate thành phần rõ ràng. Ví dụ, 4 generator mỗi máy 250 request/giây để đạt tổng offered rate 1.000 request/giây. Đo riêng từng generator và tổng hợp theo timestamp.

Không dùng một load generator duy nhất nếu network card hoặc CPU của nó đã là nút thắt. Ngược lại, không thêm generator nếu target đã bão hòa và mục tiêu là quan sát saturation; thêm generator chỉ cần thiết khi công cụ hiện tại không phát được tải dự kiến.

## 10. Workload mix và dữ liệu test

Workload có thể gồm nhiều loại hành trình với mức độ quan trọng khác nhau. Cần định nghĩa tỷ lệ rõ ràng.

Ví dụ:

| Hành trình | Tỷ lệ | Mục tiêu |
|---|---:|---|
| Tra cứu tài khoản | 45% | Đo đường đọc và cache |
| Xem chi tiết đơn | 25% | Đo read path và database |
| Tạo đơn thử nghiệm | 20% | Đo write path và transaction |
| Kiểm tra trạng thái | 10% | Đo polling và consistency |

Các tỷ lệ chỉ minh họa. Khi dependency lỗi, có thể cần xem riêng từng journey. Một endpoint ít traffic nhưng critical có thể cần workload tối thiểu riêng để chứng minh vẫn hoạt động.

### 10.1 Dữ liệu và cardinality

Dùng dữ liệu đủ đa dạng để không biến test thành phép đo cache hit trên một record duy nhất. Xác định:

- số user/account/order test;
- số lượng key khác nhau;
- kích thước payload;
- phân bố nóng/lạnh;
- tỷ lệ cache hit kỳ vọng;
- dữ liệu đọc/ghi;
- tenant distribution;
- cleanup và retention.

Nếu mọi request đọc cùng một key, cache có thể che giấu database contention. Nếu mọi request ghi cùng một record, lock contention có thể cao bất thường. Chọn phân bố phù hợp với mục tiêu.

### 10.2 Authentication và token

Token hoặc session có thể hết hạn giữa một soak test dài. Chuẩn bị cơ chế refresh phù hợp và đo riêng lỗi authentication. Không để hết hạn token bị nhầm thành dependency fault.

Tránh dùng chung một token nếu hệ thống có rate limit hoặc session lock theo token. Dùng dữ liệu test và credential có quyền tối thiểu.

## 11. Kịch bản fault kết hợp với workload

Mỗi fault cần có giả thuyết, profile tải, thời lượng, chỉ số và điều kiện đạt.

| Fault | Workload duy trì | Điều cần quan sát |
|---|---|---|
| Dependency timeout | API read/write theo tỷ lệ cố định | Timeout, retry amplification, breaker, in-flight |
| Database latency | Hành trình có đọc/ghi | Commit latency, pool, lock, queue |
| Consumer slowdown | Producer phát event ổn định | Broker lag, queue age, backpressure |
| Node restart | Workload phân bố qua nhiều replica | Failover, error burst, recovery time |
| Network packet loss | Request đến dependency liên tục | Connect/read timeout, retry và resource release |
| Rate limit 429 | Request đến đối tác theo quota | Retry-After, rate limiter, backlog |
| Storage latency | Transaction ghi đều | fsync, commit latency, timeout, consistency |
| Partial response | Read journey có response validation | Valid response rate, fallback, business outcome |
| Cache unavailable | Read workload đại diện | Database load, cache stampede, degradation |

### 11.1 Dependency timeout

- Duy trì arrival rate ổn định.
- Tạo timeout ở một dependency cụ thể.
- Đo request vật lý trên mỗi operation logic.
- Xác minh retry có giới hạn và circuit breaker mở đúng ngưỡng.
- Theo dõi queue, connection và thread ở caller.
- Gỡ fault và giữ tải để đo recovery.

### 11.2 Database chậm

- Duy trì tỷ lệ read/write cố định.
- Tăng storage hoặc query latency theo mức đã định.
- Đo p95/p99 commit và query.
- Theo dõi connection pool, lock wait và transaction age.
- Xác minh request timeout không tạo ghi trùng.
- Gỡ fault và đo thời gian backlog/replica lag trở lại.

### 11.3 Consumer chậm

- Phát event ở arrival rate cố định.
- Làm chậm hoặc pause consumer.
- Theo dõi broker depth, oldest message age và partition lag.
- Xác minh bounded queue, admission control và backpressure.
- Khôi phục consumer với concurrency giới hạn.
- Đo drain time và side effect duplicate rate.

## 12. Đo lường kết quả

Load test trong fault window cần đo cả target system và generator. Một lần chạy chỉ có giá trị khi biết offered load, achieved load và trạng thái fault.

### 12.1 Chỉ số phía hệ thống được kiểm thử

- request rate và throughput;
- latency p50, p95, p99 và max;
- error/timeout rate theo loại;
- business completion rate;
- queue depth và oldest age;
- in-flight request;
- connection/thread pool utilization;
- CPU, memory, GC, disk và network;
- retry attempts và circuit breaker state;
- dependency latency;
- recovery time sau fault;
- thời gian backlog drain;
- duplicate/unknown outcome;
- SLI/SLO và error budget.

### 12.2 Chỉ số phía load generator

- target offered rate;
- achieved rate;
- completed request rate;
- skipped/dropped arrivals;
- scheduler lag;
- CPU, memory, GC;
- network throughput;
- open sockets và connection errors;
- số in-flight;
- thời gian ghi kết quả;
- đồng hồ và độ lệch thời gian.

### 12.3 Latency percentile và timeout

Mean latency có thể che giấu tail latency. Ví dụ, 99% request hoàn tất trong 100 ms nhưng 1% còn lại timeout sau 5 giây. Mean có thể vẫn thấp trong khi một nhóm người dùng chịu ảnh hưởng lớn.

Báo cáo cần có percentile và timeout. Không loại timeout khỏi histogram nếu chúng là một phần của trải nghiệm. Ghi riêng latency thành công, latency lỗi và end-to-end operation time nếu cần.

### 12.4 Recovery time

Xác định trước recovery criterion. Ví dụ, hệ thống được coi là phục hồi khi:

- fault đã được gỡ;
- error rate về dưới ngưỡng;
- p95/p99 về trong mục tiêu;
- queue age giảm ổn định;
- backlog drain theo tốc độ dự kiến;
- business completion rate trở lại;
- không có dữ liệu mất hoặc side effect trùng;
- các dependency và worker đạt readiness.

RTO nên được đo đến khi hành trình nghiệp vụ phục vụ bình thường, không chỉ đến khi fault injector dừng hoặc process trở lại running.

## 13. Thiết kế thí nghiệm có thể lặp lại

Để so sánh các lần chạy, giữ cố định các yếu tố không thuộc giả thuyết.

Ghi lại:

- phiên bản ứng dụng và cấu hình;
- phiên bản load generator;
- số generator và tài nguyên;
- profile tải;
- workload mix và dataset;
- warm-up duration;
- fault type, intensity và duration;
- thời điểm fault start/end;
- timeout/retry policy;
- môi trường và dependency;
- seed hoặc dữ liệu sinh ngẫu nhiên;
- metric và điều kiện đạt;
- cleanup và trạng thái cuối.

Chạy baseline không fault trước hoặc sau thử nghiệm để xác định độ lệch môi trường. Nếu kết quả giữa hai lần chạy khác lớn, kiểm tra thay đổi tải nền, cache, data size, dependency hoặc generator.

### 13.1 Thay đổi một biến tại một thời điểm

Ví dụ, khi kiểm tra tác động của database latency, giữ arrival rate, workload mix, số generator và ứng dụng cố định. Chỉ thay đổi mức latency database. Nếu đồng thời tăng tải và giảm worker, không thể quy kết tác động cho một nguyên nhân.

Có thể dùng ma trận thử nghiệm để khảo sát nhiều biến, nhưng cần ghi rõ thiết kế thí nghiệm và cách phân tích.

### 13.2 Lặp lại và tính ổn định

Một kết quả đơn lẻ có thể bị ảnh hưởng bởi GC, cache warm-up hoặc nhiễu hạ tầng. Lặp lại các lần chạy quan trọng với cùng profile và so sánh phân bố. Đừng loại bỏ lần chạy xấu mà không có bằng chứng generator hoặc môi trường gặp lỗi.

## 14. Điều kiện dừng và bảo vệ môi trường

Load generator và fault injector có thể tạo tác động lớn. Trước khi chạy, xác định phạm vi endpoint, tenant, dữ liệu, thời lượng và giới hạn tài nguyên.

Điều kiện dừng có thể gồm:

- error rate vượt ngưỡng dừng;
- latency hoặc queue age vượt giới hạn an toàn;
- memory/disk của target chạm ngưỡng;
- load generator không còn giữ được offered rate;
- dữ liệu test có dấu hiệu mất hoặc trùng ngoài phạm vi;
- fault injector không thể xác minh hoặc gỡ fault;
- hệ thống ngoài phạm vi bị ảnh hưởng;
- thời gian chạy vượt cửa sổ thử nghiệm.

Dùng môi trường được cho phép và dữ liệu test. Nếu thử trên môi trường production-like, cần giới hạn traffic, phối hợp vận hành và có runbook dừng/cleanup. Không gửi tải vào endpoint của bên thứ ba hoặc hệ thống không thuộc phạm vi thử nghiệm.

Sau khi dừng, xác minh fault đã được gỡ, load generator đã dừng, queue đang drain hoặc đã được xử lý, và dữ liệu test có thể đối soát.

## 15. Ví dụ tổng hợp: duy trì tải khi Inventory API bị timeout

Giả sử Order service gọi Inventory API để kiểm tra tồn kho. Mục tiêu là xác minh hệ thống giữ được hành trình độc lập và không xác nhận đơn khi tồn kho chưa được kiểm tra.

**Workload:**

- 100 giao dịch đặt hàng thử nghiệm mỗi giây;
- 70% đọc trạng thái đơn, 30% tạo đơn;
- dữ liệu test có customer/order ID riêng;
- giữ profile trong 5 phút baseline, 8 phút fault và 10 phút recovery.

**Fault:**

- Inventory API tăng latency vượt timeout của client hoặc trả lỗi theo tỷ lệ đã định;
- fault injector ghi marker start/end;
- load generator giữ nguyên offered rate trong fault window.

**Quan sát:**

1. Baseline: achieved rate gần target, p95/p99 ổn định, không có skipped arrival.
2. Fault start: Inventory API chậm; đo timeout và retry.
3. Fault hold: kiểm tra circuit breaker, queue, thread pool và business completion.
4. Không xác nhận đơn nếu inventory chưa được xác minh.
5. Fault removal: dependency trở lại; giữ workload và quan sát recovery.
6. Backlog/retry giảm dần, latency ổn định và SLI trở lại.
7. Đối soát operation UNKNOWN, đơn được tạo và side effect.

**Tiêu chí đạt:**

- Load generator giữ achieved rate trong sai số đã định hoặc báo rõ số arrival bị bỏ.
- Fault start/end có timestamp tương quan.
- Không có request hoặc task tích lũy vô hạn.
- Retry và circuit breaker hoạt động theo chính sách.
- Các hành trình độc lập tiếp tục phục vụ trong SLO.
- Không có đơn xác nhận dựa trên tồn kho chưa xác minh.
- Sau fault, queue drain và SLI trở lại trong RTO.
- Không có giao dịch trùng hoặc mất.

## 16. Bằng chứng và báo cáo

Một báo cáo cần giúp người đọc tái dựng cả workload lẫn fault.

### 16.1 Thông tin cấu hình

- công cụ và phiên bản;
- Java/runtime version nếu dùng harness;
- số load generator;
- workload model;
- arrival rate/concurrency target;
- ramp, steady, fault và recovery duration;
- payload, data mix và timeout;
- giới hạn in-flight;
- fault injector và fault profile.

### 16.2 Timeline

| Mốc | Sự kiện | Bằng chứng |
|---|---|---|
| T0 | Generator warm-up | CPU, scheduler lag, achieved rate |
| T1 | Baseline bắt đầu | Offered/achieved rate, latency, error |
| T2 | Baseline ổn định | Baseline marker và SLI |
| T3 | Fault start | Fault ID, target, timestamp |
| T4 | Fault hold | Latency, errors, queue, retries, resources |
| T5 | Fault end | Fault removal confirmation |
| T6 | Recovery observation | Backlog drain, SLI, dependency health |
| T7 | Workload stop | Final counters và generator health |
| T8 | Reconciliation | Operation, data và side effect checks |

### 16.3 Kết luận test

Báo cáo cần phân biệt:

- **PASS:** fault được tạo và xác minh; offered/achieved load hợp lệ; tiêu chí hệ thống đạt.
- **FAIL:** workload hợp lệ và fault được xác minh, nhưng hệ thống vi phạm một hoặc nhiều tiêu chí.
- **INVALID:** generator bão hòa, fault không xảy ra, timestamp không đáng tin hoặc môi trường ngoài phạm vi tác động.
- **INCONCLUSIVE:** có sự cố nhưng thiếu bằng chứng để xác định hành vi hoặc kết quả cuối.

Không đánh giá PASS chỉ vì load generator gửi đủ request nếu dữ liệu nghiệp vụ sai. Cũng không đánh giá FAIL cho target nếu chính load generator không đạt tải mục tiêu và không có đủ bằng chứng về tải thực tế.

## 17. Sai lầm thường gặp

- **Dừng load khi fault bắt đầu:** mất quan sát trong giai đoạn quan trọng. Giữ workload xuyên suốt fault và recovery.
- **Dùng closed model cho nguồn tải open:** arrival rate tự giảm khi response chậm và che giấu saturation. Chọn model theo hành vi nguồn tải.
- **Nhầm users/sec với requests/sec:** một session có thể gửi nhiều request hoặc không gửi request nào trong khoảng đo. Đo achieved request rate và transaction rate.
- **Không kiểm tra generator saturation:** target có vẻ ổn vì generator không phát đủ tải. Theo dõi CPU, scheduler lag, skipped arrival và network.
- **Tạo catch-up burst khi scheduler trễ:** request bị dồn sau khoảng pause. Ghi nhận và bỏ tick quá hạn theo chính sách.
- **Chỉ báo mean latency:** tail latency và timeout bị che giấu. Báo p50/p95/p99 và error rate.
- **Bỏ qua timeout trong histogram:** latency nhìn tốt hơn thực tế. Báo timeout riêng và dùng denominator rõ ràng.
- **Fault và ramp-up trùng nhau:** không thể phân biệt nguyên nhân. Ổn định baseline trước fault.
- **Tạo workload không đại diện:** chỉ gọi health endpoint hoặc một key cache nóng. Mô phỏng hành trình và data distribution phù hợp.
- **Không đồng bộ clock:** marker fault và metric không khớp. Đồng bộ thời gian và ghi marker tập trung.
- **Dùng payload ghi không idempotent:** tạo dữ liệu trùng ngoài mục tiêu. Dùng ID test và idempotency key.
- **Tăng concurrency vô hạn:** gây bão hòa generator hoặc target. Dùng giới hạn in-flight và queue hữu hạn.
- **Dừng test mà không gỡ fault:** môi trường còn ở trạng thái lỗi. Xác minh cleanup và health sau test.
- **Coi fault removal là recovery:** queue có thể vẫn lớn và SLI chưa trở lại. Tiếp tục tải trong recovery window.

## 18. Checklist hoàn tất

Trước khi kết luận load generator đã duy trì workload hợp lệ trong fault test, hãy xác nhận:

- [ ] Workload phản ánh hành trình và tỷ lệ đọc/ghi cần kiểm thử.
- [ ] Đã chọn open hoặc closed model theo nguồn tải thực tế.
- [ ] Offered rate, achieved rate và completed throughput được phân biệt.
- [ ] Warm-up, baseline, fault hold, recovery và cool-down có marker rõ.
- [ ] Workload được duy trì trong fault và recovery window.
- [ ] Fault injector có timestamp và trạng thái start/end được xác minh.
- [ ] Generator có giới hạn in-flight và không tạo queue vô hạn.
- [ ] CPU, memory, GC, network, socket và scheduler lag của generator được theo dõi.
- [ ] Skipped/dropped arrival và generator saturation được báo cáo.
- [ ] Có latency percentile, timeout, error rate và business completion.
- [ ] Không có coordinated omission bị che giấu bởi mô hình phát tải.
- [ ] Workload mix, dataset, tenant và payload được kiểm soát.
- [ ] Retry, queue, dependency và side effect được quan sát.
- [ ] Có điều kiện dừng và quy trình cleanup.
- [ ] Backlog drain, SLI/SLO và recovery time được đo sau fault.
- [ ] Báo cáo có cấu hình, timeline, metric, reconciliation và giới hạn còn lại.

## Kết luận

Công cụ phát tải cần duy trì workload đại diện trong suốt baseline, fault và recovery để cho thấy hệ thống phản ứng thế nào khi lưu lượng vẫn tiếp tục đến. Gatling Java DSL, Apache JMeter và Java HttpClient harness có thể đáp ứng các nhu cầu khác nhau, nhưng đều phải phân biệt offered load với achieved load, kiểm soát concurrency và theo dõi chính máy phát tải. Khi fault injector được đồng bộ, workload không bị gián đoạn, latency và backlog được đo đầy đủ, nhóm có thể đánh giá chính xác hành vi suy giảm và chứng minh thời gian phục hồi theo SLI/SLO, RTO/RPO.

