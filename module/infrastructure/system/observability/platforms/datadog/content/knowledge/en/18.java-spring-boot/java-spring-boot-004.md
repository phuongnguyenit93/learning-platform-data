# Quan sát Spring MVC, WebFlux và lời gọi HTTP client

Trong một ứng dụng Spring Boot, thời gian phản hồi có thể nằm ở controller, lời gọi HTTP ra ngoài, hàng đợi kết nối, serialization hoặc một đoạn xử lý chưa được instrument. Một endpoint chậm chưa cho biết tầng nào gây chậm; một endpoint trả 200 cũng chưa chứng minh các dependency đều hoạt động bình thường.

Bài học thuộc chương **Java và Spring Boot** của module Datadog, tập trung vào cách đọc traces của Spring MVC, Spring WebFlux và HTTP client. Mục tiêu là nối một request đầu vào với công việc phía sau, so sánh thời gian giữa các tầng và kiểm chứng lỗi hoặc độ trễ bằng một bài lab có kiểm soát.

Các ví dụ dùng ứng dụng JVM với **Java 17+ và Spring Boot 3.x**, mỗi kiểu server chạy trong ứng dụng riêng. Đây là phạm vi minh họa, không phải tuyên bố mọi tổ hợp JDK, Spring và tracer đều được hỗ trợ. Trước khi áp dụng, đối chiếu các phiên bản thực tế với bảng compatibility của Datadog. [Nguồn: Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

## 1. Phân biệt kiểu server với kiểu HTTP client

Spring MVC dựa trên Servlet API. WebFlux là web stack reactive hỗ trợ xử lý không chặn và có thể chạy trên Netty hoặc các server phù hợp khác. Một ứng dụng MVC vẫn có thể dùng WebClient để gọi HTTP ra ngoài; việc nhìn thấy WebClient trong dependencies không tự chứng minh server đang chạy WebFlux. [Nguồn: Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html), [Spring WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html).

Hãy tách hai câu hỏi:

| Câu hỏi | Ví dụ cần xác định |
| --- | --- |
| Request đi vào ứng dụng được xử lý bằng stack nào? | Servlet/Spring MVC hay WebFlux |
| Request đi ra ngoài được gửi bằng client nào? | RestTemplate, RestClient, WebClient và transport bên dưới |

Spring có các client đồng bộ như RestClient, RestTemplate và client reactive WebClient. Các abstraction này có thể sử dụng những thư viện HTTP bên dưới khác nhau. [Nguồn: Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html).

Trong quá trình quan sát, ghi lại cả abstraction lẫn transport. Câu “ứng dụng dùng RestTemplate” chưa đủ để xác định instrumentation của HTTP call, cấu hình connection pool hoặc timeout nào đang có hiệu lực.

Cũng không nên xem MVC là mô hình bắt buộc mọi xử lý phải nằm trên một thread. Khi ứng dụng có xử lý bất đồng bộ, cần quan sát vòng đời request và quan hệ spans thực tế, thay vì suy từ tên thread.

## 2. Đọc một đường đi request qua ba ranh giới

Bài lab dùng ba service logic:

```text
Client thử nghiệm
  |
  +--> orders-mvc:8081
  |        |
  |        +--> HTTP client --> inventory-lab:8082
  |
  +--> orders-webflux:8083
           |
           +--> WebClient --> inventory-lab:8082
```

Với một lần gọi MVC, mô hình trace cần nhận diện là:

```text
orders-mvc: nhận GET /mvc/orders/{id}            [server]
  |
  +--> gọi HTTP tới inventory-lab               [client]
         |
         +--> inventory-lab: nhận request      [server]
```

Ba ranh giới này là mô hình đọc dữ liệu. Tên operation, số spans trung gian và service hiển thị của client span có thể khác theo phiên bản tracer, schema và cấu hình.

Cần xác nhận:

- Span đầu vào phản ánh request nào và kết thúc lúc nào?
- Client span tương ứng với lần gọi HTTP nào?
- Server span của dependency có nằm trong cùng distributed trace không?
- Những spans nào chồng thời gian, những spans nào nối tiếp nhau?
- HTTP status và exception xuất hiện ở tầng nào?

Datadog hỗ trợ instrumentation cho Spring MVC, WebFlux, WebClient và nhiều HTTP transport; danh sách cũng chỉ rõ một số integration cần bật riêng, trong đó có HttpURLConnection. [Nguồn: các integrations Java](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/#integrations).

## 3. Chuẩn bị quan sát trước khi viết thêm instrumentation

Bài này giả định đã có Datadog Agent tiếp nhận APM và đã có file `dd-java-agent.jar` phù hợp. Tracer gắn vào JVM qua `-javaagent`; tùy chọn này phải đứng trước `-jar`. Không đưa agent jar vào application classpath như một thư viện thông thường. [Nguồn: Java SDK installation](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

Các lệnh minh họa dưới đây dùng PowerShell và đường dẫn lab. Thay đường dẫn jar, địa chỉ Agent và tên artifact theo môi trường của bạn:

```powershell
java "-javaagent:C:/observability/dd-java-agent.jar" "-Ddd.service=orders-mvc" "-Ddd.env=lab" "-Ddd.version=lesson-18-004" "-Ddd.trace.agent.url=http://127.0.0.1:8126" "-Ddd.integration.httpurlconnection.enabled=true" "-Dserver.port=8081" -jar C:/lab/orders-mvc.jar
```

```powershell
java "-javaagent:C:/observability/dd-java-agent.jar" "-Ddd.service=inventory-lab" "-Ddd.env=lab" "-Ddd.version=lesson-18-004" "-Ddd.trace.agent.url=http://127.0.0.1:8126" "-Dserver.port=8082" -jar C:/lab/inventory-lab.jar
```

```powershell
java "-javaagent:C:/observability/dd-java-agent.jar" "-Ddd.service=orders-webflux" "-Ddd.env=lab" "-Ddd.version=lesson-18-004" "-Ddd.trace.agent.url=http://127.0.0.1:8126" "-Dserver.port=8083" -jar C:/lab/orders-webflux.jar
```

Ứng dụng MVC của bài dùng `SimpleClientHttpRequestFactory`, dựa trên HttpURLConnection, nên lệnh tương ứng bật integration đó một cách tường minh. Đây là lựa chọn giúp xác định rõ transport trong bài thực hành.

Nếu chạy trong container, `127.0.0.1` phải được đánh giá theo network namespace thực tế. Một container không tự dùng loopback để tới Agent hoặc dependency nằm trong container khác.

Trước khi tiếp tục, ghi lại service, environment, version, phiên bản tracer và HTTP client thực tế. Xác nhận một request đơn giản đã xuất hiện trong APM. Chưa cần thêm custom span cho controller hoặc HTTP call khi instrumentation tự động đã cung cấp những ranh giới cần đọc.

## 4. Tạo dependency lab có độ trễ và lỗi chủ động

Dùng một ứng dụng Spring MVC riêng với web starter để chạy `inventory-lab`. Đoạn controller sau là phần bổ sung vào ứng dụng Spring Boot đã có main class và cấu hình build:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryLabController {

    public record InventoryDto(boolean available) {}

    @GetMapping("/lab/inventory/{id}")
    public ResponseEntity<InventoryDto> inventory(
            @PathVariable("id") String id,
            @RequestParam(name = "delayMs", defaultValue = "0") int delayMs,
            @RequestParam(name = "mode", defaultValue = "ok") String mode)
            throws InterruptedException {

        int boundedDelay = Math.max(0, Math.min(delayMs, 3000));
        Thread.sleep(boundedDelay);

        if ("error".equals(mode)) {
            return ResponseEntity.status(503)
                    .body(new InventoryDto(false));
        }

        return ResponseEntity.ok(new InventoryDto(true));
    }
}
```

`Thread.sleep` ở đây cố ý tạo chờ trong **stub MVC của lab**, có giới hạn tối đa ba giây. Nó không phải cách triển khai delay trong handler WebFlux.

Contract của endpoint:

| Tham số | Hành vi lab |
| --- | --- |
| `delayMs=100` | Chờ khoảng 100 ms trước khi trả |
| `mode=ok` | Trả 200 với `available=true` |
| `mode=error` | Trả 503 |
| `id` | Giá trị đường dẫn để thử nhóm route |

Khi kiểm tra HTTP client, một dependency có hành vi biết trước giúp phân biệt “tracer không thấy lời gọi” với “ứng dụng chưa thực hiện lời gọi” hoặc “timeout xảy ra trước khi nhận response”.

## 5. Quan sát MVC với HTTP call đồng bộ

Trong ứng dụng `orders-mvc`, dùng controller dưới đây. Ví dụ giữ transport và timeout tường minh để dễ đọc kết quả:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@RestController
public class MvcOrderController {

    public record InventoryDto(boolean available) {}
    public record OrderView(String id, String state) {}

    private final RestTemplate inventoryClient;

    public MvcOrderController() {
        SimpleClientHttpRequestFactory factory =
                new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(500);
        factory.setReadTimeout(1500);
        this.inventoryClient = new RestTemplate(factory);
    }

    @GetMapping("/mvc/orders/{id}")
    public OrderView order(
            @PathVariable("id") String id,
            @RequestParam(name = "delayMs", defaultValue = "0") int delayMs,
            @RequestParam(name = "mode", defaultValue = "ok") String mode) {

        InventoryDto inventory = inventoryClient.getForObject(
                "http://127.0.0.1:8082/lab/inventory/{id}"
                        + "?delayMs={delayMs}&mode={mode}",
                InventoryDto.class, id, delayMs, mode);

        if (inventory == null) {
            throw new IllegalStateException("Empty inventory response");
        }

        return new OrderView(
                id, inventory.available() ? "ready" : "unavailable");
    }
}
```

Gửi request baseline:

```powershell
curl.exe -i "http://127.0.0.1:8081/mvc/orders/42?delayMs=100&mode=ok"
```

Trong trace, xác nhận lời gọi HTTP nằm trong request MVC tương ứng và có liên kết tới `inventory-lab`. Ghi thời gian của server span đầu vào, client span và server span downstream.

Nếu client span kéo dài gần toàn bộ request, có cơ sở ưu tiên điều tra đường gọi dependency. Tuy nhiên, cần xem cả server span downstream để biết phần chờ nằm trong dependency hay ở khoảng giữa client và server.

Lỗi từ RestTemplate trong ví dụ chưa có handler nghiệp vụ tùy chỉnh. Nếu dự án thực tế có `@ControllerAdvice`, interceptor, retry hoặc circuit breaker, kết quả HTTP đầu vào có thể khác. Luôn ghi lại những lớp này khi giải thích trace.

## 6. Quan sát WebFlux theo vòng đời reactive

Trong ứng dụng `orders-webflux`, dùng webflux starter và một HTTP connector phù hợp. Controller trả về `Mono` cho framework xử lý:

```java
import java.time.Duration;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@RestController
public class ReactiveOrderController {

    public record InventoryDto(boolean available) {}
    public record OrderView(String id, String state) {}

    private final WebClient inventoryClient = WebClient.builder()
            .baseUrl("http://127.0.0.1:8082")
            .build();

    @GetMapping("/reactive/orders/{id}")
    public Mono<OrderView> order(
            @PathVariable("id") String id,
            @RequestParam(name = "delayMs", defaultValue = "0") int delayMs,
            @RequestParam(name = "mode", defaultValue = "ok") String mode) {

        return inventoryClient.get()
                .uri(builder -> builder
                        .path("/lab/inventory/{id}")
                        .queryParam("delayMs", delayMs)
                        .queryParam("mode", mode)
                        .build(id))
                .retrieve()
                .bodyToMono(InventoryDto.class)
                .map(inventory -> new OrderView(
                        id, inventory.available() ? "ready" : "unavailable"))
                .timeout(Duration.ofMillis(1500));
    }
}
```

Request baseline:

```powershell
curl.exe -i "http://127.0.0.1:8083/reactive/orders/42?delayMs=100&mode=ok"
```

Điểm cần quan sát là vòng đời xử lý request, không phải thời gian thực thi câu lệnh `return`. Controller có thể tạo và trả một publisher nhanh, trong khi HTTP request phía sau vẫn cần thêm thời gian để hoàn tất.

Không thêm `subscribe()` thủ công chỉ để “cho request chạy”. Framework quản lý subscription của publisher được trả về. Một subscription tách rời có thể tạo công việc ngoài vòng đời response và làm kết quả quan sát khác với ý định endpoint.

Cũng không thêm `block()` vào handler reactive để làm span “dễ nhìn”. Nếu cần điều tra một lời gọi blocking có sẵn, hãy xác nhận nó thực sự chạy ở đâu và ảnh hưởng đến thread nào. Tracing phải giúp hiểu hành vi của ứng dụng, không làm ứng dụng đổi mô hình xử lý để phù hợp hình dạng trace mong muốn.

## 7. Đổi thread không đồng nghĩa đổi trace

Trong Reactor, một chuỗi có thể chuyển thread qua các operator hoặc scheduler. `ThreadLocal` gắn với thread, còn Reactor Context gắn với subscriber; vì vậy không thể coi một biến thread-local tự viết là ngữ cảnh request luôn đúng trong mọi callback. [Nguồn: Reactor Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html).

Với tracing tự động, cần xác nhận integration framework và Reactor phù hợp, rồi kiểm tra quan hệ parent–child khi dữ liệu đi qua ranh giới bất đồng bộ.

Ví dụ cần điều tra:

```text
HTTP request đang xử lý
  |
  +--> tạo reactive pipeline
         |
         +--> chuyển scheduler
                |
                +--> thực hiện WebClient call
```

Những dấu hiệu đáng chú ý:

| Dấu hiệu | Điều cần kiểm tra |
| --- | --- |
| Client span không nằm dưới request tương ứng | Context bị mất, subscription tách rời hoặc integration thiếu |
| Một thao tác tạo nhiều lời gọi giống nhau | Nhiều subscription hoặc retry |
| Log ở callback không có ID mong đợi | Active context, thời điểm ghi log và cấu hình logging |
| Span kết thúc quá sớm so với response | Ranh giới instrumentation hoặc công việc tách khỏi lifecycle |

Không dùng thread name làm định danh request. Hai request có thể sử dụng cùng thread ở những thời điểm khác nhau; một request cũng có thể đi qua nhiều thread.

Nếu ứng dụng đưa công việc sang custom executor, thư viện riêng hoặc tự quản lý callback, hãy xác định ranh giới nào chưa được hỗ trợ trước khi bổ sung instrumentation thủ công.

## 8. Tách HTTP status, exception và lỗi nghiệp vụ

Khi gọi `mode=error`, dependency trả HTTP 503. Đường dữ liệu cần kiểm tra gồm:

1. Server span của `inventory-lab` có status nào?
2. Client span có ghi nhận response hay kết thúc bằng exception?
3. Controller đầu vào có để lỗi đi ra hay chuyển thành fallback?
4. Client cuối cùng nhận HTTP status nào?

Với WebClient, `retrieve()` mặc định biến response 4xx/5xx thành `WebClientResponseException`; ứng dụng có thể thay cách xử lý qua `onStatus`. [Nguồn: Spring WebClient retrieve](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html).

Không giả định mọi non-2xx đều được tracer đánh dấu lỗi theo cùng một cách. Java tracer có cấu hình riêng cho HTTP client và server error statuses; tài liệu hiện tại ghi mặc định client là `400-499`, server là `500-599`. Exception do framework phát sinh cũng là bằng chứng cần xem trong span thực tế. [Nguồn: Java SDK error status configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Ví dụ, ứng dụng có thể bắt lỗi downstream và trả một kết quả fallback với HTTP 200. Khi ấy:

- Người dùng có thể vẫn nhận kết quả đã suy giảm.
- Dependency đã lỗi dù HTTP đầu vào là 200.
- Lọc chỉ theo server error có thể bỏ qua nhóm fallback này.

Hãy thể hiện kết quả nghiệp vụ bằng một tín hiệu có định nghĩa rõ, chẳng hạn trạng thái trả về hoặc metric riêng của ứng dụng. Không ép mọi fallback thành lỗi server nếu đó không phải ý nghĩa của hợp đồng API.

## 9. Timeout và retry làm thay đổi hình dạng trace

Trong ví dụ MVC, read timeout của client được đặt là 1.500 ms. Trong ví dụ reactive, `timeout(Duration.ofMillis(1500))` giới hạn thời gian của publisher tại vị trí operator. Đây là các cơ chế khác nhau; timeout toàn chuỗi không tự cấu hình connect timeout, response timeout hoặc thời gian chờ connection pool.

Thử dependency chậm hơn ngưỡng:

```powershell
curl.exe -i "http://127.0.0.1:8083/reactive/orders/42?delayMs=2500&mode=ok"
```

Cần ghi lại client thấy lỗi gì, response đầu vào thế nào và downstream còn chạy trong bao lâu. Khi phía gọi hủy chờ, không được suy ra mọi công việc trên server đã dừng ngay lập tức.

Với Reactor, retry thực hiện subscription lại upstream. Khi upstream chứa lời gọi HTTP, retry có thể tạo một lần gọi mạng mới. [Nguồn: Reactor error handling và retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html).

Một biến thể minh họa:

```java
// Chỉ minh họa vị trí operator cho lời gọi GET trong lab:
return callInventory()
        .timeout(Duration.ofMillis(1500))
        .retry(2);
```

Nếu mỗi attempt đều đi tới lời gọi HTTP và đều thất bại, chuỗi có thể tạo tối đa ba attempts: một lần đầu và hai lần retry. Tổng thời gian cũng khác tùy timeout nằm trong từng attempt hay bao ngoài toàn bộ chuỗi.

Trong trace, các client spans nối tiếp nhau có thể phản ánh retry, không nhất thiết là spans bị nhân đôi. Đối chiếu số request dependency thực nhận trước khi tắt một integration vì nghi ngờ dữ liệu trùng.

Với API có tác dụng phụ, retry còn liên quan đến tính lặp an toàn của nghiệp vụ. Bài lab dùng GET để quan sát hành vi; không chuyển nguyên cấu hình retry sang giao dịch ghi dữ liệu mà chưa đánh giá hợp đồng API.

## 10. Đọc latency từ waterfall mà không suy thành CPU

Datadog Trace View cung cấp flame graph, waterfall và danh sách spans. Waterfall giúp nhìn vị trí bắt đầu, độ dài và sự chồng lấp giữa các spans trong một trace. [Nguồn: Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Xét số liệu giả định:

```text
Request orders:         320 ms
HTTP client inventory:  280 ms
Server inventory:       240 ms
```

Có thể ưu tiên kiểm tra phần đường gọi inventory vì nó chiếm phần lớn wall-clock của request. Nhưng:

- `320 - 280 = 40 ms` không tự bằng CPU time của orders.
- `280 - 240 = 40 ms` không tự bằng network latency.
- Khoảng thời gian chưa giải thích có thể gồm chờ, serialization, transport, scheduling hoặc phần chưa instrument.

Với hai nhánh chạy song song:

```text
Nhánh A: 180 ms
Nhánh B: 260 ms
Request tổng: khoảng 300 ms trong ví dụ
```

Không cộng 180 và 260 rồi kết luận request phải mất 440 ms. Hãy nhìn các nhánh thực sự chồng lấp bao nhiêu.

Một server span dài có thể bao gồm thời gian chờ I/O, không chỉ code đang dùng CPU. Khi cần kết luận về CPU hoặc blocking, phối hợp trace với runtime metrics, thread evidence và profiling phù hợp, trong cùng khoảng thời gian.

Đối với streaming response, cũng cần xác định span đo vòng đời nào. Thời gian đến dữ liệu đầu tiên và thời gian hoàn tất stream là hai đại lượng khác nhau.

## 11. Resource, service và dữ liệu HTTP cần đọc đúng

Hãy gọi nhiều ID khác nhau:

```text
/mvc/orders/42
/mvc/orders/43
/mvc/orders/44
```

Về mặt nghiệp vụ, ba request này thuộc cùng một route `/mvc/orders/{id}`. Khi đọc APM, kiểm tra cách resource thực tế được nhóm. Không tạo resource name từ ID đơn hàng chỉ để phân biệt từng request.

Một bảng kiểm tra hữu ích:

| Thành phần | Điều cần xác nhận |
| --- | --- |
| Service đầu vào | `orders-mvc` hoặc `orders-webflux` đúng ứng dụng |
| Environment/version | Đúng bản lab đang thử |
| Resource | Nhóm route có ý nghĩa, không phát sinh theo từng ID |
| HTTP method/status | Phản ánh lần gọi đang điều tra |
| Peer/dependency | Đúng host/service đích |
| Exception | Đúng tầng và attempt |
| Trace ID | Nối request đầu vào với downstream |

Tên service của client span hoặc peer representation có thể phụ thuộc schema và cấu hình. Không yêu cầu client span phải mang tên `inventory-lab` chỉ vì server phía đích dùng service đó; hãy kiểm tra quan hệ distributed trace và thông tin peer.

Đối với URL, headers và query parameters, chỉ thu thập phần phục vụ điều tra. Mã truy cập, token và dữ liệu cá nhân không nên trở thành nhãn lab. Mẫu bài này chỉ dùng ID giả, độ trễ và chế độ lỗi đã quy ước.

## 12. Dùng logs để giải thích một trace cụ thể

Logs có thể làm rõ thời điểm ứng dụng bắt đầu gọi dependency, nhận lỗi hoặc trả fallback. Khi correlation được cấu hình đúng, mở logs từ trace giúp tránh ghép các dòng chỉ vì chúng có timestamp gần nhau.

Datadog Java tracer hỗ trợ đưa trace ID và span ID vào logging context với cấu hình log injection; logging layout hoặc JSON encoder vẫn cần xuất và parse đúng các trường tương ứng. [Nguồn: Correlating Java Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Một log ứng dụng có ích có thể chứa:

```json
{
  "message": "Inventory lookup failed",
  "lab_case": "java-spring-boot-004",
  "client_type": "webclient",
  "outcome": "timeout"
}
```

Trace/span IDs nên được cơ chế logging đã hỗ trợ bổ sung; không sao chép ID của một request khác vào log để tạo liên kết.

Trong reactive code, kiểm tra log tại đúng callback đang thực thi và xác nhận active context thực tế. Một log ghi lúc xây dựng publisher và log ghi lúc publisher phát tín hiệu có thể thuộc những thời điểm khác nhau.

Nếu có trace nhưng không có log, kiểm tra cả collection, parsing, index và retention của logs. Nếu log có ID nhưng thiếu client span, quay lại integration và lifecycle thay vì coi đó chỉ là lỗi hiển thị logs.

## 13. Bài thực hành: bốn tình huống cho mỗi web stack

Chạy các controller trong ba ứng dụng lab riêng. MVC app có web starter; WebFlux app có webflux starter; inventory stub dùng MVC. Các DTO trong ví dụ nằm riêng trong từng ứng dụng.

### Bước 1 — Xác nhận baseline

Gửi một request thành công qua MVC và một request qua WebFlux. Mở trace tương ứng, ghi ba ranh giới server–client–server.

Không so sánh hiệu năng hai stack chỉ từ một request đầu tiên: warm-up, class loading và thiết lập kết nối có thể ảnh hưởng. Mục tiêu bước này là xác nhận dữ liệu và quan hệ.

### Bước 2 — Tạo độ trễ biết trước

Tăng `delayMs` từ 100 lên 500, vẫn dưới timeout của bài. Gửi từng request với lượng nhỏ và ghi:

- Thời gian HTTP phía gọi.
- Thời gian server span orders.
- Thời gian client span.
- Thời gian server span inventory.
- Những khoảng chờ chưa giải thích.

Kỳ vọng định tính là phần chờ dependency tăng sẽ xuất hiện trên đường gọi. Không yêu cầu con số span bằng chính xác giá trị sleep vì còn các chi phí khác.

### Bước 3 — Tạo response lỗi

Dùng `mode=error`. Đối chiếu status 503 ở inventory, exception tại client và HTTP response của orders.

Nếu thêm handler hoặc fallback để thử nghiệm, dùng một đợt riêng. Ghi rõ behavior trước/sau và không chỉ dựa vào màu lỗi của span.

### Bước 4 — Tạo timeout

Dùng `delayMs=2500`. Xem lời gọi có nhận response hay bị timeout trước, request đầu vào kết thúc ra sao và inventory kết thúc vào lúc nào.

Với WebFlux, ghi nhận rằng timeout operator và timeout của connector là hai phạm vi khác nhau. Với MVC, xác nhận request factory đúng với cấu hình đang đọc.

### Bước 5 — Đánh giá context và số attempts

Nếu thử scheduler hoặc retry, chỉ thay một yếu tố trong mỗi đợt. Đếm số HTTP request thực đến inventory và so với số client spans.

Một client span không nằm trong trace đầu vào cần được điều tra riêng với trường hợp nhiều client spans do retry. Hai tình huống có thể nhìn giống “trace bất thường” nhưng nguyên nhân khác nhau.

### Bước 6 — Lưu bảng bằng chứng

| Trường hợp | Stack | HTTP đầu vào | Client status/exception | Số attempts | Trace ID | Nhận xét |
| --- | --- | --- | --- | ---: | --- | --- |
| Baseline | MVC/WebFlux | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Quan hệ đủ? |
| Dependency chậm | MVC/WebFlux | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Chậm ở đâu? |
| Dependency 503 | MVC/WebFlux | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Lỗi có bị chuyển đổi? |
| Timeout | MVC/WebFlux | Điền thực tế | Điền thực tế | Điền thực tế | Điền thực tế | Lifecycle nào kết thúc trước? |

Dừng traffic thử và khôi phục các tùy chọn lab sau khi hoàn tất. Những mẫu code của bài chưa thay thế việc kiểm thử và cấu hình của dự án thực tế.

## 14. Khoanh vùng khi spans thiếu hoặc khó giải thích

| Triệu chứng | Kiểm tra ưu tiên |
| --- | --- |
| Không có server span | Agent gắn đúng JVM, server thực tế, compatibility và dữ liệu ingest |
| Có server span nhưng thiếu HTTP client span | Client/transport thực tế, integration tương ứng và việc call có thực thi |
| Có client span nhưng thiếu downstream | Tracer phía đích, propagation, proxy và sampling |
| Downstream nằm ở trace khác | Context injection/extraction và ranh giới bất đồng bộ |
| Nhiều client spans tương tự | Retry, nhiều subscriptions, nhiều tầng instrumentation |
| WebFlux controller có vẻ quá ngắn | Đang xem method span hay lifecycle request? |
| Server trả 200 nhưng dependency lỗi | Fallback, handler và kết quả nghiệp vụ |
| Root span dài, child spans ngắn | Chờ chưa instrument, serialization, scheduling hoặc công việc khác |
| Route bị chia theo từng ID | Resource normalization và cách đặt tên |
| Trace vừa thấy nhưng tìm lại không có | Nguồn Live/index, sampling, retention và time range |

Nếu ứng dụng đồng thời dùng nhiều cơ chế tracing, hãy xác định thành phần nào tạo từng span và truyền context. Không tắt một cơ chế chỉ dựa trên số lượng spans; cần chứng minh dữ liệu trùng hay dữ liệu mô tả các tầng khác nhau.

Một số khoảng thời gian nằm ngoài request server span cũng cần lưu ý. Ví dụ, thời gian chờ ở proxy hoặc trước khi server bắt đầu xử lý không tự xuất hiện trong phần code controller. So sánh thời gian phía người gọi với trace để xác định phạm vi chưa được quan sát.

## 15. Tự đánh giá qua một tình huống điều tra

Giả sử `orders-webflux` có p95 tăng, server CPU không tăng rõ, và một số request vẫn trả 200. Trace ví dụ cho thấy ba lời gọi inventory nối tiếp nhau, sau đó có log fallback.

Một kết luận hợp lý cần kiểm tra:

1. Ba lời gọi có phải ba attempts của retry không?
2. Mỗi attempt kết thúc bởi HTTP response hay timeout?
3. Fallback chuyển lỗi thành response 200 ở vị trí nào?
4. Những lời gọi có cùng trace context với request đầu vào không?
5. Latency tăng do chờ dependency, do cấu hình retry hay do phần khác?
6. Tập trace đang xem có đủ để kết luận cho toàn bộ p95 không?

Không đủ bằng chứng để nói “WebFlux chậm” chỉ từ tên framework. Cũng chưa đủ để nói “CPU thấp nên hệ thống khỏe” khi request đang chờ dependency và trả kết quả suy giảm.

Kết quả học tập cần đạt là giải thích được một trace bằng hành vi ứng dụng: request vào bằng stack nào, HTTP call thực hiện ở đâu, context được nối thế nào, lỗi được xử lý ra sao và thời gian nằm ở ranh giới nào. Đó là cơ sở để dùng Datadog điều tra Spring MVC, WebFlux và HTTP client một cách có bằng chứng.