# Toxiproxy hoặc proxy tương đương để mô phỏng lỗi kết nối

Một dependency có thể khỏe khi được kiểm tra trực tiếp nhưng vẫn gây lỗi cho ứng dụng khi đường truyền giữa hai dịch vụ gặp độ trễ, mất kết nối hoặc bị giới hạn băng thông. Dừng dependency chỉ mô phỏng một phần sự cố mạng; hệ thống thực tế còn gặp connection reset giữa chừng, response đến sau deadline, payload bị cắt hoặc connection mở nhưng không truyền dữ liệu.

Toxiproxy là TCP proxy có thể đặt giữa ứng dụng và dependency để tạo điều kiện mạng có kiểm soát. Test harness thêm hoặc gỡ các toxic như latency, bandwidth, timeout, slow close, slicer, limit data hoặc reset peer. Ứng dụng kết nối tới proxy; proxy chuyển tiếp tới dependency thật và áp dụng fault lên luồng dữ liệu. Cách này giúp kiểm tra timeout, retry, connection pool, circuit breaker, backpressure và recovery mà không cần sửa code dependency.

Toxiproxy mô phỏng lỗi ở lớp kết nối TCP. Nó không tự mô phỏng lỗi DNS, HTTP 429, CPU exhaustion, disk failure hay database leader election. Một kết luận đáng tin cần xác minh fault active trên đúng đường đi, workload đạt điều kiện, telemetry đủ và fault được gỡ sạch. Bài học này trình bày topology, toxic, tích hợp Java/JUnit, SLI/SLO và bằng chứng phục hồi.

## 1. Toxiproxy giải quyết vấn đề gì?

Trong kiến trúc dịch vụ, ứng dụng thường gọi database, cache, message broker hoặc HTTP service khác qua network. Khi dependency không phản hồi đúng hạn, caller có thể giữ thread, connection và memory; retry nhân số request; queue tăng và lỗi lan sang chức năng khác.

Toxiproxy tạo một điểm trung gian để điều khiển luồng TCP:

~~~text
Order Service
     |
     | TCP connection tới proxy listener
     v
Toxiproxy
     |
     | TCP connection tới upstream
     v
Inventory Service
~~~

Ứng dụng cấu hình endpoint là địa chỉ proxy. Proxy chuyển dữ liệu tới upstream thật. Khi test thêm toxic, proxy áp dụng điều kiện lỗi lên luồng kết nối theo hướng đã chọn.

Các tình huống thường mô phỏng:
- Thêm latency và jitter để dependency phản hồi chậm hoặc dao động.
- Giới hạn băng thông để tạo truyền dữ liệu chậm.
- Dừng luồng dữ liệu hoặc đóng kết nối.
- Cắt luồng sau một lượng byte nhất định.
- Chia dữ liệu thành các mảnh nhỏ và trì hoãn chúng.
- Làm chậm quá trình đóng kết nối.
- Reset TCP peer để kiểm tra connection reset.
- Gỡ fault và quan sát reconnect, retry và backlog drain.

## 2. Phân biệt lỗi kết nối với lỗi ứng dụng

Toxiproxy tác động ở tầng TCP. Cần phân biệt:

| Loại lỗi | Ví dụ | Toxiproxy phù hợp? |
|---|---|---|
| Độ trễ truyền dữ liệu | TCP response đến chậm | Có |
| Băng thông thấp | Luồng dữ liệu bị giới hạn tốc độ | Có |
| Connection reset | TCP connection bị reset | Có, tùy toxic và hướng |
| Luồng bị ngắt giữa chừng | Kết nối bị đóng sau một lượng byte | Có |
| DNS lookup lỗi | Hostname không phân giải được | Không trực tiếp |
| TLS certificate hết hạn | Handshake hoặc xác thực chứng thư thất bại | Không mô phỏng nội dung chứng thư |
| HTTP 429 hoặc 503 | Ứng dụng trả status theo contract | Không trực tiếp |
| Database deadlock | Transaction lock conflict | Không |
| CPU hoặc heap exhaustion | Process thiếu tài nguyên | Không |
| Primary database failover | Thay đổi role và replication | Không trực tiếp |
| Packet loss ở nhiều lớp mạng | Mất gói thực trên network | Không thay thế network impairment ở kernel/router |

Toxiproxy không giải mã và sửa nội dung HTTP. Với TLS pass-through, proxy chuyển các byte đã mã hóa; nó có thể làm chậm hoặc reset kết nối nhưng không tạo HTTP 429 có chủ đích. Nếu cần lỗi DNS, TLS identity, HTTP status hoặc lỗi nghiệp vụ, dùng công cụ ở đúng lớp đó.

## 3. Đặt proxy đúng trên đường đi của ứng dụng

Một test chỉ có ý nghĩa nếu traffic thực sự đi qua proxy. Nếu ứng dụng còn endpoint trực tiếp tới dependency, nó có thể bypass fault và test tạo false confidence.

~~~text
Test Harness
  | inject/remove toxic
  v
Toxiproxy Admin API

Order Service
  | inventory.test:8666
  v
Toxiproxy
  | inventory:8080
  v
Inventory Service
~~~

Các yêu cầu topology:
- Dependency URL của ứng dụng trỏ tới listener proxy.
- Upstream của proxy trỏ tới dependency thật trong môi trường thử.
- Admin API chỉ được truy cập bởi test harness hoặc operator được phép.
- Xác định health check và request nghiệp vụ có đi qua proxy không.
- Không để ứng dụng tự động fallback sang endpoint trực tiếp ngoài kịch bản.
- Dùng proxy name, port và run ID riêng để tránh xung đột.
- Proxy và upstream có network route tới nhau.
- Xác minh kết nối từ application process tới proxy và từ proxy tới upstream.

Nếu dependency client mở connection pool khi ứng dụng khởi động, tạo proxy trước khi application context khởi động hoặc cập nhật cấu hình rồi tạo lại pool an toàn. Tác động toxic lên connection đang mở cần được kiểm chứng theo phiên bản; với test cần tính lặp lại cao, có thể tạo connection mới sau khi cài fault.

## 4. Các thành phần chính và cổng

Một môi trường Toxiproxy thường có:
- **Toxiproxy server:** tiến trình quản lý proxy và toxic.
- **Admin API:** REST API để tạo proxy, thêm/xóa toxic và đọc trạng thái.
- **Proxy:** listener TCP nhận kết nối từ client và chuyển tiếp tới upstream.
- **Toxic:** quy tắc gây tác động lên luồng dữ liệu.
- **Client:** ứng dụng hoặc test harness kết nối qua proxy.
- **Upstream:** dependency đích.

Admin API thường dùng cổng 8474; proxy listener dùng cổng do người cấu hình, ví dụ 8666. Các giá trị có thể thay đổi theo cách chạy server. Đưa port vào cấu hình môi trường và xác minh endpoint thực tế thay vì hardcode trong nhiều test.

Không expose Admin API ra Internet hoặc network không tin cậy. Người có quyền gọi API có thể thay đổi đường truyền và gây gián đoạn dependency. Giới hạn bind address, firewall và quyền truy cập. Ưu tiên dependency giả lập hoặc staging cô lập; không dùng production endpoint nếu chưa có phê duyệt và blast-radius control.

## 5. Tạo proxy qua REST API

Proxy cần tên, địa chỉ listen và upstream. Ví dụ:

~~~http
POST http://127.0.0.1:8474/proxies
Content-Type: application/json

{
  "name": "inventory",
  "listen": "0.0.0.0:8666",
  "upstream": "inventory:8080"
}
~~~

Trong ví dụ:
- inventory là tên proxy.
- 0.0.0.0:8666 là listener trong network của test.
- inventory:8080 là upstream service.

Địa chỉ listen phải phù hợp nơi application chạy. Nếu app ở ngoài container, cần publish port hoặc dùng địa chỉ host phù hợp. Nếu app cùng network, dùng service DNS nội bộ.

Sau khi tạo, xác minh proxy xuất hiện trong danh sách và enabled. Kiểm tra kết nối qua proxy khi chưa có toxic để tạo baseline. Không bắt đầu fault scenario nếu proxy chưa chuyển tiếp traffic bình thường.

## 6. Thêm và gỡ toxic

Toxic được thêm vào một proxy cụ thể. Ví dụ latency ở hướng downstream:

~~~http
POST http://127.0.0.1:8474/proxies/inventory/toxics
Content-Type: application/json

{
  "name": "inventory-latency",
  "type": "latency",
  "stream": "downstream",
  "toxicity": 1.0,
  "attributes": {
    "latency": 800,
    "jitter": 100
  }
}
~~~

Các thuộc tính:
- name: tên toxic để truy vấn hoặc xóa.
- type: loại toxic.
- stream: hướng dữ liệu chịu tác động.
- toxicity: xác suất áp dụng theo semantics của Toxiproxy.
- attributes: tham số riêng của toxic.

Gỡ toxic bằng DELETE tới resource tương ứng:

~~~http
DELETE http://127.0.0.1:8474/proxies/inventory/toxics/inventory-latency
~~~

API và response code có thể thay đổi theo phiên bản. Kiểm tra API docs của server đang chạy và xác minh thao tác create, list, delete. Một lần POST thành công chỉ xác nhận rule được tạo; vẫn cần kiểm tra target, direction và tác động quan sát được.

## 7. Hiểu đúng upstream và downstream

Một toxic có thể tác động theo một hướng:
- **Upstream:** dữ liệu từ client đi tới server/upstream.
- **Downstream:** dữ liệu từ server/upstream quay về client.

Với HTTP request, request body thường đi upstream và response body thường đi downstream. Tên hướng có thể gây nhầm khi nhìn từ vị trí ứng dụng hoặc proxy. Trước khi dùng trong scenario, xác minh semantics của phiên bản đang chạy bằng probe: gửi dữ liệu có thể nhận diện, thêm toxic, rồi kiểm tra phía nào bị chậm hoặc ngắt.

Với gRPC streaming hoặc TCP protocol riêng, cả hai hướng có thể mang dữ liệu nghiệp vụ. Chọn hướng dựa trên luồng thực tế, không chỉ dựa vào tên client/server.

## 8. Các toxic thường dùng

| Toxic | Tác động | Giả thuyết phù hợp |
|---|---|---|
| latency | Thêm độ trễ | Caller tôn trọng deadline |
| bandwidth | Giới hạn tốc độ truyền | Backpressure và buffer có giới hạn |
| timeout | Dừng chuyển dữ liệu hoặc đóng kết nối theo cấu hình | Timeout, retry và breaker hoạt động |
| reset_peer | Reset TCP connection | Client reconnect, không duplicate |
| limit_data | Giới hạn byte trước khi ngắt | Parser từ chối payload thiếu |
| slicer | Chia stream thành mảnh nhỏ, trì hoãn | Parser xử lý byte stream đúng |
| slow_close | Trì hoãn đóng kết nối | Shutdown và pool eviction có giới hạn |

Toxic phù hợp phải được chọn từ giả thuyết. Tên toxic giống lỗi cần thử không tự chứng minh rằng semantics phù hợp.

## 9. Latency và jitter

Latency toxic thêm thời gian chờ vào dữ liệu được chuyển qua proxy. Các thuộc tính thường dùng:
- latency: độ trễ thêm, tính bằng millisecond.
- jitter: biến động bổ sung quanh độ trễ.

Ví dụ 100 ms mô phỏng network chậm nhẹ; 800 ms có thể đẩy request gần hoặc vượt client timeout. Jitter tạo phân bố response time dao động thay vì mọi request chậm bằng nhau.

Kịch bản:
1. Đo baseline latency khi không có toxic.
2. Thêm latency với giá trị đã định.
3. Xác nhận request qua proxy chậm tương ứng.
4. Chạy workload có concurrency được kiểm soát.
5. Đo p50, p95, p99, timeout và request in-flight.
6. Xác minh retry, circuit breaker và deadline.
7. Gỡ toxic.
8. Xác nhận latency trở lại baseline trong recovery window.

Không lấy độ trễ cấu hình làm kết quả thực tế. Proxy scheduling, network và workload có thể làm latency quan sát khác giá trị toxic. Dùng histogram và trace để xác nhận tác động.

## 10. Bandwidth

Bandwidth toxic giới hạn tốc độ truyền dữ liệu theo semantics của công cụ. Nó hữu ích khi kiểm tra response payload lớn, đồng bộ dữ liệu, file transfer, consumer payload lớn, client timeout, backpressure và queue growth.

Dùng payload có kích thước đã biết; đo thời gian truyền, throughput, timeout, memory buffer và số connection đang mở. Không nhầm bandwidth limit với packet loss. Băng thông thấp làm dữ liệu đi chậm; nó không nhất thiết làm mất byte. Muốn kiểm tra payload bị cắt hoặc connection đóng giữa chừng, dùng toxic phù hợp khác.

## 11. Timeout và reset_peer

Timeout toxic có thể làm luồng dữ liệu ngừng được chuyển tiếp hoặc khiến connection bị đóng theo cấu hình. Giá trị timeout và semantics chi tiết cần kiểm tra theo phiên bản. Client có thể thấy read timeout, socket timeout hoặc connection reset tùy protocol và client library.

Dùng timeout để kiểm tra:
- Client timeout đúng hạn.
- Request thread được giải phóng.
- Retry có giới hạn.
- Circuit breaker chuyển trạng thái đúng.
- Connection pool loại connection lỗi.
- Request phía server có tiếp tục chạy sau client timeout không.
- Khi bỏ toxic, client tái kết nối thành công.

Reset peer mô phỏng TCP connection bị reset. Các ca kiểm thử gồm reset trước khi request gửi hoàn chỉnh, sau khi request tới upstream nhưng trước response, trong lúc response truyền, hoặc trên connection được giữ lâu trong pool.

Proxy không thể bảo đảm reset xảy ra đúng một ranh giới nghiệp vụ cụ thể chỉ bằng toxic chung. Để kiểm tra tình huống server đã commit nhưng response bị mất, kết hợp marker nghiệp vụ, server-side hook hoặc fault point ở tầng ứng dụng. Sau reset, kiểm tra transaction bằng command ID hoặc idempotency key trước khi retry.

## 12. Limit data và slicer

Limit-data toxic giới hạn lượng dữ liệu truyền trước khi connection bị đóng hoặc toxic ngừng chuyển tiếp theo semantics phiên bản. Nó hữu ích để kiểm tra response JSON lớn bị cắt, message binary chưa đủ, file download bất thường và protocol frame không đầy đủ.

Điều kiện đạt:
- Client không parse payload thiếu như dữ liệu hợp lệ.
- Không ghi trạng thái nghiệp vụ hoàn tất khi payload chưa đủ.
- Retry chỉ xảy ra nếu thao tác và protocol cho phép.
- Buffer được giải phóng sau connection close.
- Request mới thành công sau khi gỡ toxic.

Slicer chia stream thành các mảnh nhỏ. Các thuộc tính thường gồm average_size, size_variation và delay. Nó giúp phát hiện giả định sai rằng một lần read luôn trả toàn bộ message hoặc một lần write tương ứng một lần read. TCP là byte stream; boundary của packet hoặc write không phải boundary của message nghiệp vụ.

Dùng payload có kích thước và checksum đã biết, thêm slicer, xác minh parser ghép đủ byte, rồi so sánh checksum. Slicer hữu ích cho protocol TCP riêng và streaming; với HTTP client chuẩn, tập trung vào timeout, buffer và response chưa hoàn tất.

## 13. Slow close và toxicity

Slow-close toxic trì hoãn quá trình đóng kết nối. Nó có thể kiểm tra client shutdown, pool eviction, server drain khi deploy, thread/connection bị giữ và graceful shutdown khi dependency chậm đóng socket. Theo dõi connection count, pool pending, thread state và shutdown duration.

Toxicity thường biểu thị xác suất toxic được áp dụng theo semantics của Toxiproxy. Giá trị 1.0 dùng cho acceptance test cần tái lập; giá trị thấp hơn tạo tác động không đồng đều. Ghi toxicity và toxic attributes trong report. Nếu dùng xác suất thấp, cần đủ sample và nhiều invocation độc lập. Toxicity không phải tỷ lệ packet loss chung của network.

## 14. Docker, Testcontainers và network topology

Có thể chạy Toxiproxy như process riêng, container hoặc service trong test environment. Testcontainers có module hỗ trợ Toxiproxy trong một số phiên bản; API và dependency cần được xác minh theo version đang dùng.

Mô hình tích hợp:
1. Khởi động dependency container.
2. Khởi động Toxiproxy trên cùng network.
3. Tạo proxy trỏ tới dependency.
4. Cấu hình ứng dụng hoặc test client dùng proxy endpoint.
5. Chạy baseline.
6. Thêm toxic, chạy scenario và thu evidence.
7. Gỡ toxic và xác minh recovery.
8. Xóa proxy, đóng container và network.

Nếu app và Toxiproxy ở cùng Docker network, app thường gọi proxy bằng service name và port nội bộ. Nếu test chạy từ host, lấy mapped port do runtime cung cấp. Không giả định hostname hoặc port cố định.

## 15. Tích hợp Java qua REST Admin API

Có thể gọi Admin API bằng Java HttpClient:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class ToxiproxyAdmin {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();
    private final String baseUrl;

    ToxiproxyAdmin(String baseUrl) {
        this.baseUrl = baseUrl;
    }

    HttpResponse<String> postJson(String path, String json)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + path))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(json))
            .build();
        return client.send(request,
            HttpResponse.BodyHandlers.ofString());
    }

    HttpResponse<String> delete(String path) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(baseUrl + path))
            .timeout(Duration.ofSeconds(5))
            .DELETE()
            .build();
        return client.send(request,
            HttpResponse.BodyHandlers.ofString());
    }
}
~~~

Ví dụ tạo proxy và toxic:

~~~java
String createProxy = """
{
  "name": "inventory",
  "listen": "0.0.0.0:8666",
  "upstream": "inventory:8080"
}
""";

String addLatency = """
{
  "name": "inventory-latency",
  "type": "latency",
  "stream": "downstream",
  "toxicity": 1.0,
  "attributes": {
    "latency": 800,
    "jitter": 100
  }
}
""";

ToxiproxyAdmin admin =
    new ToxiproxyAdmin("http://127.0.0.1:8474");

var created = admin.postJson("/proxies", createProxy);
if (created.statusCode() < 200 || created.statusCode() >= 300) {
    throw new IllegalStateException(
        "Proxy creation failed: " + created.statusCode());
}

var toxic = admin.postJson(
    "/proxies/inventory/toxics", addLatency);
if (toxic.statusCode() < 200 || toxic.statusCode() >= 300) {
    throw new IllegalStateException(
        "Toxic creation failed: " + toxic.statusCode());
}
~~~

Status code và endpoint có thể khác theo phiên bản hoặc wrapper. Adapter cần kiểm tra API docs, xử lý timeout/response body và xác minh toxic tồn tại đúng cấu hình.

## 16. Java client library và abstraction

Có thể dùng Java client library của Toxiproxy thay vì gọi REST. Chọn version tương thích server/JDK, xác minh package/API thực tế và khóa version trong build.

Dù dùng client library hay REST, nên đặt abstraction nội bộ:
- createProxy(name, listen, upstream)
- addLatency(proxy, direction, latency, jitter)
- addBandwidth(proxy, direction, rate)
- addReset(proxy, direction)
- addTimeout(proxy, direction, timeout)
- listToxics(proxy)
- removeToxic(proxy, toxicName)
- deleteProxy(proxy)
- verifyProxyHealthy(proxy)

Abstraction giúp test tập trung vào giả thuyết thay vì chi tiết HTTP. Không che giấu tên toxic, hướng và thuộc tính trong log.

## 17. JUnit điều phối dependency fault

Một JUnit test nên có các pha:
1. Tạo proxy và cấu hình application endpoint.
2. Kiểm tra baseline khi không có toxic.
3. Thêm toxic với tên riêng.
4. Xác nhận toxic tồn tại và tác động đúng target.
5. Chạy workload.
6. Thu observation từ app, dependency và metrics.
7. Assert hành vi trong thời gian fault.
8. Gỡ toxic trong finally.
9. Chờ recovery và kiểm tra business state.
10. Xóa proxy và giải phóng tài nguyên.

Ví dụ với fixture riêng của dự án:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class InventoryNetworkReliabilityTest {

    @Test
    void inventoryLatencyDoesNotCreateUnboundedRetries() {
        try (NetworkFaultScenario scenario =
                 NetworkFaultScenario.openIsolated()) {

            scenario.createProxy("inventory", "inventory:8080");
            scenario.routeApplicationThroughProxy("inventory");

            Baseline baseline = scenario.captureBaseline();
            ToxicHandle toxic = scenario.addLatency(
                "inventory", "downstream", 800, 100);

            try {
                assertTrue(scenario.toxicIsActive(toxic));
                ScenarioObservation result =
                    scenario.runOrderWorkload();

                assertAll(
                    () -> assertTrue(result.generatorReachedTarget()),
                    () -> assertTrue(result.retryBudgetRespected()),
                    () -> assertTrue(result.requestDeadlineRespected()),
                    () -> assertEquals(0, result.duplicateOrders())
                );
            } finally {
                scenario.removeToxicAndVerify(toxic);
            }

            RecoveryObservation recovery = scenario.awaitRecovery();
            assertAll(
                () -> assertTrue(recovery.inventoryReachable()),
                () -> assertTrue(recovery.orderJourneySucceeded()),
                () -> assertTrue(recovery.retryRateReturnedToBaseline()),
                () -> assertTrue(recovery.noActiveToxics())
            );
        }
    }
}
~~~

NetworkFaultScenario, ToxicHandle và observation classes là abstraction minh họa. Trong test thực, lưu baseline và dùng nó để so sánh; định nghĩa deadline cho từng pha và xác nhận cleanup.

## 18. Kịch bản latency và timeout

Giả sử Order service có deadline 1 giây cho Inventory. Test muốn xác minh dependency chậm không làm request treo vô hạn và retry không vượt budget.

Thiết kế:
- Baseline: chạy tải đại diện khi không có toxic.
- Fault: thêm downstream latency cao hơn deadline.
- Workload: gửi request có command ID riêng.
- Observation: client timeout, server processing, request in-flight, retry count, pool pending và SLI.
- Recovery: gỡ toxic, chạy synthetic request mới và theo dõi backlog.

Điều kiện đạt:
- Fault được xác nhận trên đúng proxy và hướng.
- Request hoàn tất hoặc thất bại theo deadline.
- Retry attempts không vượt policy.
- Worker và connection được giải phóng trong thời hạn.
- Không tạo duplicate side effect.
- Sau khi gỡ fault, request mới thành công và SLI trở lại objective.

Kiểm tra server có tiếp tục xử lý request cũ sau client timeout hay không.

## 19. Kịch bản reset và idempotency

Một reset có thể xảy ra sau khi server nhận request nhưng trước khi client nhận response. Caller không biết thao tác đã commit hay chưa.

Kịch bản:
9. Chờ recovery và kiểm tra business state.
10. Xóa proxy và giải phóng tài nguyên.

Ví dụ với fixture riêng của dự án:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class InventoryNetworkReliabilityTest {

    @Test
    void inventoryLatencyDoesNotCreateUnboundedRetries() {
        try (NetworkFaultScenario scenario =
                 NetworkFaultScenario.openIsolated()) {

            scenario.createProxy("inventory", "inventory:8080");
            scenario.routeApplicationThroughProxy("inventory");

            Baseline baseline = scenario.captureBaseline();
            ToxicHandle toxic = scenario.addLatency(
                "inventory", "downstream", 800, 100);

            try {
                assertTrue(scenario.toxicIsActive(toxic));
                ScenarioObservation result =
                    scenario.runOrderWorkload();

                assertAll(
                    () -> assertTrue(result.generatorReachedTarget()),
                    () -> assertTrue(result.retryBudgetRespected()),
                    () -> assertTrue(result.requestDeadlineRespected()),
                    () -> assertEquals(0, result.duplicateOrders())
                );
            } finally {
                scenario.removeToxicAndVerify(toxic);
            }

            RecoveryObservation recovery = scenario.awaitRecovery();
            assertAll(
                () -> assertTrue(recovery.inventoryReachable()),
                () -> assertTrue(recovery.orderJourneySucceeded()),
                () -> assertTrue(recovery.retryRateReturnedToBaseline()),
                () -> assertTrue(recovery.noActiveToxics())
            );
        }
    }
}
~~~

NetworkFaultScenario, ToxicHandle và observation classes là abstraction minh họa. Trong test thực, lưu baseline và dùng nó để so sánh; định nghĩa deadline cho từng pha và xác nhận cleanup.

## 18. Kịch bản latency và timeout

Giả sử Order service có deadline 1 giây cho Inventory. Test muốn xác minh dependency chậm không làm request treo vô hạn và retry không vượt budget.

Thiết kế:
- Baseline: chạy tải đại diện khi không có toxic.
- Fault: thêm downstream latency cao hơn deadline.
- Workload: gửi request có command ID riêng.
- Observation: client timeout, server processing, request in-flight, retry count, pool pending và SLI.
- Recovery: gỡ toxic, chạy synthetic request mới và theo dõi backlog.

Điều kiện đạt:
- Fault được xác nhận trên đúng proxy và hướng.
- Request hoàn tất hoặc thất bại theo deadline.
- Retry attempts không vượt policy.
- Worker và connection được giải phóng trong thời hạn.
- Không tạo duplicate side effect.
- Sau khi gỡ fault, request mới thành công và SLI trở lại objective.

Kiểm tra server có tiếp tục xử lý request cũ sau client timeout hay không.

## 19. Kịch bản reset và idempotency

Một reset có thể xảy ra sau khi server nhận request nhưng trước khi client nhận response. Caller không biết thao tác đã commit hay chưa.

Kịch bản:
1. Tạo giao dịch thử với command ID/idempotency key duy nhất.
2. Ghi baseline và xác nhận endpoint đi qua proxy.
3. Thêm reset toxic ở hướng phù hợp.
4. Gửi request ghi và ghi nhận connection error.
5. Tra cứu trạng thái giao dịch ở nguồn authoritative.
6. Retry cùng idempotency key nếu contract cho phép.
7. Đối soát số lần side effect.
8. Gỡ toxic và chạy request mới.

Điều kiện đạt:
- Một command ID không tạo nhiều side effect.
- Kết quả UNKNOWN được tra cứu thay vì mặc định thất bại.
- Retry dùng cùng idempotency key.
- Connection pool loại connection lỗi và tái kết nối.
- Recovery không tạo retry storm.

Toxiproxy không bảo đảm reset xảy ra sau commit. Muốn kiểm tra chính xác cửa sổ sau commit, kết hợp hook ở server/database.

## 20. Băng thông thấp và payload bị cắt

Khi bandwidth giảm, đo throughput, thời gian truyền, connection đồng thời, buffer memory, queue, read timeout và cancellation. Điều kiện đạt có thể gồm memory không tăng không kiểm soát, queue có giới hạn, client timeout đúng, payload không đầy đủ bị từ chối và backlog drain sau phục hồi.

Dùng limit_data hoặc toxic phù hợp để cắt connection trước khi payload hoàn tất. Kiểm tra:
- Parser báo lỗi, không trả object giả hợp lệ.
- File tạm không được đánh dấu hoàn tất.
- Database không ghi trạng thái hoàn tất khi payload chưa đủ.
- Retry có giới hạn và chỉ khi thao tác idempotent.
- Buffer được giải phóng.
- Request mới thành công sau khi gỡ toxic.

Dùng payload có kích thước đã biết, checksum, content length hoặc framing để xác minh toàn vẹn.

## 21. Recovery sau khi gỡ toxic

Gỡ toxic không có nghĩa mọi connection hiện có đã tự phục hồi. Pool có thể giữ connection lỗi; retry queue hoặc circuit breaker có thể cần thời gian chuyển trạng thái.

Sau khi remove:
- Xác minh toxic không còn trong Admin API.
- Probe proxy và upstream.
- Tạo connection mới nếu pool cần reconnect.
- Gửi synthetic transaction.
- Theo dõi error rate, latency, circuit breaker và retry rate.
- Theo dõi in-flight request và queue oldest age.
- Đối soát transaction chưa rõ.
- Xác minh không còn fault ngoài ý muốn.

Dùng recovery deadline rõ ràng. Nếu service vẫn không phục hồi, điều tra connection pool, DNS cache, client retry state, upstream health và circuit breaker.

## 22. Đo SLI/SLO và hệ số khuếch đại retry

Toxiproxy tạo stimulus; SLI/SLO phải được đo từ hành trình người dùng hoặc hợp đồng service.

Các chỉ số:
- Success rate theo endpoint hoặc business journey.
- p50, p95, p99 latency.
- Timeout và connection reset count.
- Request in-flight và queue depth.
- Connection pool active, idle, pending và evicted.
- Retry attempts trên mỗi request gốc.
- Retry ratio và retry budget exhaustion.
- Circuit breaker transitions.
- Dependency availability và latency.
- Recovery time sau khi gỡ toxic.
- Business duplicate, unknown và failed transaction.

Hệ số khuếch đại ở một dependency:

\[
A = \frac{\text{Số attempt tới dependency}}{\text{Số request gốc liên quan}}
\]

Ví dụ 500 request gốc tạo 900 attempt tới Inventory thì hệ số là 1,8. Đếm trên cùng time window và cùng tập request. Không trộn health check hoặc background traffic vào mẫu số nếu chúng không thuộc scenario.

Nếu generator không đạt offered rate hoặc telemetry thiếu, test phải INCONCLUSIVE.

## 23. Đảm bảo Toxiproxy không trở thành bottleneck

Proxy thêm một hop và dùng CPU, memory, file descriptor, socket và network bandwidth. Khi tải cao, chính Toxiproxy có thể bão hòa trước ứng dụng.

Để phân biệt:
- Đo CPU, memory, network và open connections của proxy.
- Theo dõi số connection active và error.
- Chạy baseline qua proxy khi chưa có toxic.
- So sánh với đường direct trong lượt kiểm soát nếu cần.
- Đặt capacity và giới hạn tải cho proxy.
- Tách proxy instance theo dependency khi phù hợp.
- Không chạy quá nhiều test song song trên cùng proxy.

Nếu proxy bão hòa, không thể kết luận dependency hoặc ứng dụng là nút thắt. Ghi generator health và proxy health như prerequisite.

## 24. Giới hạn và lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Ứng dụng bypass proxy | Fault không tác động request | Kiểm tra endpoint và trace/network path |
| Sai hướng toxic | Tác động request thay vì response | Probe direction trước scenario |
| Proxy chưa sẵn sàng | Test fail do setup | Chờ Admin API và listener ready |
| Toxic còn sót | Test sau bị nhiễu | Cleanup theo toxic ID và verify list |
| Dùng chung tên proxy | Collision giữa test | Namespace theo run ID |
| Toxicity thấp với sample nhỏ | Fault không xảy ra | Dùng 1.0 cho acceptance hoặc đủ sample |
| Connection pool tái sử dụng socket cũ | Kết quả khó tái lập | Xác minh hành vi trên connection hiện có |
| Proxy quá tải | Nhầm bottleneck proxy thành lỗi SUT | Theo dõi proxy và achieved load |
| Chỉ kiểm tra Admin API | Không chứng minh fault tác động | Xác minh qua probe/metrics/trace |
| Không gỡ toxic khi test fail | Môi trường bị bỏ lại trong trạng thái lỗi | finally, lease TTL và watchdog |
| Kết luận Toxiproxy mô phỏng DNS hoặc HTTP status | Sai phạm vi kỹ thuật | Dùng công cụ đúng lớp lỗi |
| Không đối soát side effect sau reset | Bỏ sót giao dịch trùng | Idempotency key và authoritative query |

## 25. An toàn và cô lập môi trường

Mỗi scenario cần target allowlist, môi trường riêng hoặc namespace cô lập, run ID, owner, proxy/toxic name riêng, thời lượng fault tối đa, kill switch, cleanup, giới hạn concurrency và quyền Admin API.

Không mở Admin API trên địa chỉ công khai. Không cho test tùy ý chọn upstream từ input không tin cậy; validate hostname, port và target allowlist trước khi tạo proxy.

Nếu test runner chết, cleanup trong finally không chạy. Dùng watchdog bên ngoài JVM test process hoặc TTL/lease của harness để gỡ toxic và cách ly proxy. Lưu trạng thái cuối và báo cleanup failure nếu không xác nhận được.

## 26. Ma trận test đề xuất

| Scenario | Stimulus | Assertion chính | Recovery evidence |
|---|---|---|---|
| Latency vượt deadline | latency + jitter | Timeout đúng hạn, retry budget giữ | Synthetic request thành công |
| TCP reset | reset_peer | Client reconnect, không duplicate | Connection pool khỏe |
| Response bị cắt | limit_data | Parser từ chối payload thiếu | Request mới đọc đủ checksum |
| Băng thông thấp | bandwidth | Backpressure, memory và queue có giới hạn | Throughput trở lại baseline |
| Stream bị chia nhỏ | slicer | Parser xử lý byte stream đúng | Payload checksum khớp |
| Đóng kết nối chậm | slow_close | Shutdown/drain trong deadline | Connection count giảm |
| Dependency mất phản hồi | timeout | Circuit breaker/fallback đúng | Breaker phục hồi, SLI đạt |
| Fault dưới tải | latency/reset | p99, error rate và blast radius đạt ngưỡng | Backlog drain, business state đúng |

Mỗi lượt đầu nên chỉ thay đổi một loại toxic để xác định quan hệ nhân quả. Sau đó mới kết hợp fault với tải hoặc fault thứ hai nếu có giả thuyết riêng.

## 27. Quy trình thực hiện reliability test

1. **Định nghĩa giả thuyết:** hành trình, dependency, fault, workload và hành vi kỳ vọng.
2. **Định nghĩa ngưỡng:** SLI/SLO, retry budget, deadline, RTO/RPO và điều kiện abort.
3. **Chuẩn bị topology:** ứng dụng đi qua proxy và proxy tới đúng upstream.
4. **Kiểm tra baseline:** chạy request khi chưa có toxic.
5. **Tạo fault:** thêm toxic với name, direction, attributes và toxicity đã định.
6. **Xác nhận fault:** đọc trạng thái toxic và probe tác động tại target.
7. **Chạy workload:** ghi offered/achieved rate, request ID và run ID.
8. **Thu observation:** metrics, logs, traces, proxy status và business state.
9. **Đánh giá:** so sánh acceptance criteria đã định trước.
10. **Gỡ fault:** xóa toxic theo ID và xác minh không còn rule.
11. **Xác minh recovery:** chạy synthetic transaction, đo SLI và kiểm tra backlog.
12. **Đối soát:** kiểm tra duplicate, missing, unknown transaction và dữ liệu.
13. **Cleanup:** xóa proxy, dừng generator và release lease.
14. **Báo cáo:** lưu cấu hình toxic, timestamp, kết quả, artifact và giới hạn phép đo.

Nếu fault không được xác nhận, generator không đạt tải hoặc proxy bão hòa, phân loại INCONCLUSIVE thay vì PASS. Nếu hệ thống vi phạm acceptance criteria trong điều kiện thử hợp lệ, phân loại FAIL. Nếu safety guard dừng test, ghi ABORTED.

## 28. Ví dụ: Order service khi Inventory bị chậm

Giả sử Order service gọi Inventory qua proxy. SLO của hành trình tạo đơn quy định success rate và p99 trong workload đã phê duyệt. Inventory client có deadline và retry budget.

Kịch bản:
1. Tạo proxy Inventory và cấu hình Order service gọi listener.
2. Chạy baseline để đo p99, success rate và request rate.
3. Thêm downstream latency cao hơn deadline của client.
4. Xác minh latency toxic active và request thực sự đi qua proxy.
5. Gửi workload có command ID riêng.
6. Đếm attempts ở Order và Inventory; theo dõi pool pending và thread.
7. Tra cứu trạng thái đơn hàng để phát hiện side effect trùng.
8. Gỡ toxic và xác minh proxy không còn rule.
9. Gửi synthetic order mới và theo dõi SLI.
10. Đối soát các command có kết quả UNKNOWN.

Điều kiện đạt:
- Fault active trên đúng Inventory proxy.
- Generator đạt offered load.
- Request timeout hoặc degrade theo contract.
- Retry không vượt budget và không tạo retry storm.
- Thread/connection được giải phóng trong deadline.
- Không duplicate order hoặc inventory reservation.
- Sau recovery, synthetic order thành công và SLI trở lại objective.

Nếu latency toxic được thêm nhưng Order service vẫn kết nối trực tiếp tới Inventory, test không hợp lệ. Nếu proxy bão hòa, kết quả cũng không chứng minh giới hạn của Order service.

## 29. Ví dụ: reset và kết quả giao dịch không rõ

Giả sử Payment service gọi provider qua TCP proxy. Client có thể mất response sau khi provider đã ghi nhận giao dịch.

Kịch bản:
1. Tạo payment request với idempotency key ổn định.
2. Ghi transaction marker và baseline.
3. Thêm reset toxic trên hướng phù hợp.
4. Gửi request và ghi nhận connection error.
5. Truy vấn provider sandbox hoặc payment ledger bằng transaction reference.
6. Nếu trạng thái đã thành công, không gửi lệnh charge mới với key khác.
7. Retry cùng key theo contract hoặc reconciliation.
8. Gỡ toxic, xác minh kết nối mới hoạt động.
9. Đối soát số lần charge và trạng thái payment.

Toxiproxy chỉ tạo điều kiện mất kết nối; nó không bảo đảm reset xảy ra sau commit. Để kiểm tra chính xác cửa sổ sau commit, kết hợp hook ở provider sandbox hoặc test service có fault point được xác định.

## 30. Bằng chứng, kết quả và checklist

Báo cáo cần chứa run ID, scenario ID, target, Toxiproxy version, proxy name/listen/upstream, toxic name/type/stream/toxicity/attributes, thời điểm create/active/remove, application/dependency version, offered/achieved load, proxy health, SLI/SLO, retry/timeout/reset metrics, trace/log reference, transaction marker, recovery duration và cleanup outcome.

Phân biệt:
- **Requested:** test đã gửi lệnh tạo toxic.
- **Configured:** Admin API xác nhận toxic tồn tại.
- **Confirmed:** probe/metric chứng minh fault tác động đúng target.
- **Observed:** ứng dụng có hành vi được ghi nhận.
- **Removed:** toxic đã được xóa hoặc vô hiệu hóa.
- **Recovered:** hành trình và dữ liệu đã phục hồi.
- **Clean:** không còn fault, proxy hoặc lease thuộc run.

**PASS** khi proxy/upstream đúng, fault được xác nhận, workload và telemetry hợp lệ, hành vi đáp ứng criteria, dữ liệu giữ bất biến, recovery đạt objective và cleanup sạch.

**FAIL** khi điều kiện thử hợp lệ nhưng SLI/SLO hoặc business contract bị vi phạm, retry vượt budget, side effect trùng/mất, recovery trễ hoặc resource bị giữ không giới hạn.

**INCONCLUSIVE** khi traffic bypass proxy, toxic không active/sai hướng, generator không đạt tải, proxy bão hòa, telemetry thiếu hoặc không xác định được trạng thái giao dịch sau reset.

**ABORTED** khi safety guard hoặc operator dừng scenario. Ghi rõ toxic còn active hay không, upstream đang dùng và cleanup còn lại.

Checklist:
- [ ] Giả thuyết nêu rõ dependency, hành trình và hành vi kỳ vọng.
- [ ] Ứng dụng thực sự đi qua proxy, không có đường bypass.
- [ ] Proxy listener và upstream đã được xác minh.
- [ ] Admin API được giới hạn trong môi trường thử.
- [ ] Toxic type, stream, toxicity và attributes được ghi lại.
- [ ] Hướng upstream/downstream đã được xác minh bằng probe.
- [ ] Baseline qua proxy đạt trước khi thêm toxic.
- [ ] Fault active được xác nhận trên đúng target.
- [ ] Generator đạt workload mục tiêu và không bão hòa.
- [ ] SLI/SLO, retry, timeout và pool metrics được thu.
- [ ] Transaction và idempotency được đối soát sau reset/timeout.
- [ ] Recovery được đo bằng synthetic transaction và business state.
- [ ] Toxic được gỡ trong finally và có watchdog/TTL.
- [ ] Không còn proxy, fault hoặc lease của run sau cleanup.
- [ ] Kết quả phân biệt PASS, FAIL, INCONCLUSIVE và ABORTED.
- [ ] Báo cáo có artifact reference và giới hạn của fault model.

Toxiproxy giúp tạo các lỗi kết nối TCP có kiểm soát để kiểm tra cách ứng dụng phản ứng trước latency, jitter, băng thông thấp, timeout, reset và luồng dữ liệu không hoàn chỉnh. Giá trị của nó phụ thuộc vào việc traffic thật sự đi qua proxy, toxic được xác nhận đúng target và hướng, workload cùng telemetry đủ tin cậy, và trạng thái nghiệp vụ được đối soát sau khi gỡ fault. Khi các điều kiện này được đưa thành giả thuyết và assertion có thể lặp lại, nhóm có thể đánh giá timeout, retry, connection pool, circuit breaker và recovery bằng bằng chứng cụ thể mà không suy rộng kết quả vượt quá lớp lỗi TCP đã mô phỏng.
