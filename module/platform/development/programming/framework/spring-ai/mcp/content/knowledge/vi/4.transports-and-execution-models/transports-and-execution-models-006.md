# Chọn WebMVC hoặc WebFlux theo tải và thư viện nghiệp vụ

## Bối cảnh và mục tiêu

Trong **Spring AI MCP**, một ứng dụng có thể đóng vai trò **MCP Server** để công bố tools, resources và prompts, hoặc **MCP Client** để gọi chúng từ `ChatClient`. Khi cần công bố MCP qua HTTP, Spring AI thường cung cấp các starter cho cả **Spring WebMVC** và **Spring WebFlux**. Chọn sai mô hình thực thi có thể làm tăng độ trễ, cạn luồng xử lý, gây quá tải connection pool hoặc tạo ra một ứng dụng “reactive” trên giấy nhưng vẫn chặn luồng ở mọi thao tác nghiệp vụ.

Bài này thuộc chương **Lựa chọn transport và mô hình thực thi**, tập trung vào câu hỏi: **nên chọn WebMVC hay WebFlux dựa trên tải thực tế và hệ sinh thái thư viện nghiệp vụ?**

Sau khi học, bạn có thể:

1. Phân biệt **transport MCP**, **web stack** và **mô hình thực thi đồng bộ/bất đồng bộ**.
2. Đánh giá thư viện nghiệp vụ (JPA/JDBC, R2DBC, REST client, SDK của bên thứ ba) trước khi chọn stack.
3. Thiết kế MCP Server và MCP Client tương ứng với WebMVC hoặc WebFlux.
4. Nhận biết ảnh hưởng của số lời gọi đồng thời, thời gian đợi I/O, streaming, timeout và pool tài nguyên.
5. Thử tải và giải thích được lựa chọn kỹ thuật bằng số đo, đồng thời giữ kiểm soát quyền truy cập cho từng lời gọi tool.

> **Lưu ý phiên bản:** Spring AI, MCP Java SDK, Spring Boot và đặc tả MCP phát triển theo những chu kỳ riêng. Các tên starter, property và API dưới đây thể hiện cấu trúc thường gặp trong họ `spring-ai-starter-mcp-*`; cần kiểm tra phiên bản đang sử dụng trước khi sao chép cấu hình. Bài học minh họa nguyên lý chọn kiến trúc; không xem một kết quả đo tải cụ thể hoặc một tên property là đúng cho mọi môi trường.

## 1. Trước tiên, tách ba quyết định khác nhau

Một dự án thường nhầm **WebFlux = bất đồng bộ = Streamable HTTP** hoặc **WebMVC = đồng bộ = STDIO**. Thực tế, đây là các trục lựa chọn khác nhau.

| Trục quyết định | Các phương án | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Transport MCP** | STDIO, Streamable HTTP; HTTP+SSE đời cũ khi cần tương thích | Client và server trao đổi thông điệp MCP qua kênh nào? |
| **Web application stack** | Spring WebMVC, Spring WebFlux | Ứng dụng xử lý kết nối/request HTTP theo mô hình nào? |
| **Execution API** | API đồng bộ, reactive (`Mono`/`Flux`), async callback theo SDK | Lời gọi và nghiệp vụ trả kết quả, chờ I/O, truyền lỗi thế nào? |
| **Thư viện dữ liệu/tích hợp** | JDBC/JPA, R2DBC, `RestClient`, `WebClient`, vendor SDK | Những phần quan trọng thực sự **blocking** hay **non-blocking**? |

Một MCP Server dùng **Streamable HTTP** có thể chạy trên **WebMVC** hoặc **WebFlux**, tùy starter/phiên bản hỗ trợ. **STDIO** dùng stdin/stdout của tiến trình, nên việc so sánh WebMVC với WebFlux gần như không phải trọng tâm của bản thân kênh STDIO. Chọn `server.type: ASYNC` (nếu phiên bản có property này) cũng không làm các thư viện JDBC tự trở thành non-blocking.

~~~mermaid
flowchart LR
    User["Người dùng"] --> Chat["Ứng dụng ChatClient"]
    Chat --> Client["Spring AI MCP Client"]
    Client --> Transport{"MCP transport"}
    Transport -->|STDIO| Proc["MCP Server tiến trình con"]
    Transport -->|Streamable HTTP| Stack{"HTTP web stack"}
    Stack --> MVC["Spring WebMVC"]
    Stack --> Flux["Spring WebFlux"]
    MVC --> Business["Business tools"]
    Flux --> Business
    Business --> Downstream{"Thư viện nghiệp vụ"}
    Downstream --> Blocking["JDBC/JPA/SDK blocking"]
    Downstream --> Reactive["R2DBC/WebClient/reactive SDK"]
~~~

**Điểm mấu chốt:** Độ chịu tải không đến từ nhãn “reactive” mà từ toàn bộ đường đi: HTTP ingress → MCP dispatcher → tool handler → service → database/API bên ngoài → trả kết quả về model.

## 2. WebMVC và WebFlux vận hành ra sao?

### 2.1. WebMVC: mô hình Servlet quen thuộc

Spring WebMVC thường chạy trên Servlet container như Tomcat. Với một request xử lý đồng bộ, container cấp một luồng xử lý; nếu tool gọi JDBC và chờ 400 ms, luồng đó có thể phải chờ cho đến khi I/O hoàn tất. Mô hình này thuận tiện khi business service, thư viện xác thực hoặc kho dữ liệu đều cung cấp API blocking.

Ưu điểm thực tế:

- Dễ tích hợp hệ sinh thái **Spring MVC, Spring Security Servlet, Spring Data JPA, JDBC, Hibernate** và các SDK đồng bộ.
- Dễ theo dõi luồng gọi tuần tự, đặt transaction và xử lý ngoại lệ với code imperative.
- Đơn giản hơn khi nhóm phát triển và monitoring hiện hữu đã chuẩn hóa trên Servlet.
- Có thể xử lý nhiều request hiệu quả bằng cách điều chỉnh thread pools, timeout, connection pools và — khi điều kiện phiên bản phù hợp — **virtual threads**.

Giới hạn cần tính đến: request chờ I/O dài có thể giữ luồng đồng thời; số lượng luồng lớn làm tăng chi phí điều phối và bộ nhớ. Dù WebMVC có các cơ chế Servlet async/streaming, không nên suy ra mọi handler MVC luôn giữ một luồng suốt vòng đời, cũng không nên coi WebMVC không thể streaming.

### 2.2. WebFlux: mô hình reactive và event loop

Spring WebFlux hỗ trợ mô hình reactive, thường triển khai với Reactor Netty. Các luồng event loop điều phối I/O mà không cần một luồng chờ riêng cho từng socket/request, trong khi `Mono` và `Flux` biểu diễn kết quả có thể đến trong tương lai hoặc một chuỗi kết quả.

Ưu điểm nổi bật khi đường đi **thực sự non-blocking**:

- Giữ mức sử dụng luồng thấp hơn cho nhiều kết nối đang chờ mạng.
- Hợp với workflow gọi nhiều HTTP service/database reactive và các kết nối streaming kéo dài.
- Reactor cung cấp các toán tử xử lý timeout, composition, cancellation và backpressure trong pipeline.
- Hợp với tổ chức đã dùng WebClient, R2DBC hoặc các service/reactive SDK nhất quán.

Rủi ro chính: **blocking trên event loop**. Một `repository.findById(...)` JDBC, `Thread.sleep(...)`, `.block()` hoặc SDK đồng bộ chạy trực tiếp trên event loop có thể làm nhiều request khác cùng bị chậm.

~~~mermaid
flowchart TD
    Request["HTTP MCP request"] --> Choice{"Business I/O"}
    Choice -->|JDBC/JPA blocking| MVC["WebMVC + imperative service"]
    Choice -->|Reactive end-to-end| WF["WebFlux + reactive service"]
    Choice -->|Thư viện hỗn hợp| Hybrid["Đo tải / cô lập blocking / cân nhắc WebMVC"]
    Hybrid --> DBPool["Giới hạn pool và concurrency"]
    MVC --> Measure["Benchmark đường đi MCP thực"]
    WF --> Measure
    DBPool --> Measure
~~~

WebFlux không đảm bảo sẽ nhanh hơn WebMVC ở request đơn lẻ. Trong workload CPU-bound, blocking DB-heavy hoặc ít kết nối đồng thời, lợi ích thường nhỏ và độ phức tạp có thể tăng.

### 2.3. So sánh theo đặc tính

| Tiêu chí | WebMVC | WebFlux |
| --- | --- | --- |
| Cách viết nghiệp vụ chủ đạo | Imperative, method trả giá trị trực tiếp | Reactive với `Mono`/`Flux` |
| Threading thường gặp | Servlet worker threads; có hỗ trợ xử lý async | Event loop cho I/O và các scheduler khi cần |
| Tích hợp JPA/JDBC blocking | Tự nhiên | Phải cô lập blocking; vẫn bị giới hạn connection pool |
| Tích hợp `WebClient`, R2DBC | Có thể dùng một số API reactive ngay cả từ MVC | Phù hợp với pipeline non-blocking xuyên suốt |
| Streaming/long-lived HTTP | Làm được, cần quản trị async/thread và resources | Tự nhiên với publisher và backpressure phù hợp |
| Mức phức tạp với nhóm code imperative | Thường thấp hơn | Có thêm Reactor, context/cancellation/error handling |
| Tiềm năng ở tải I/O đồng thời cao | Có thể mở rộng bằng tuning/virtual threads | Thường thuận lợi nếu end-to-end non-blocking |
| Phù hợp use case | Business service hiện hữu dùng MVC/JPA/SDK blocking | Gateway/aggregator nhiều kết nối I/O và SDK reactive |

Không chọn bằng khẩu hiệu “WebFlux cho production, WebMVC cho demo”. **Cả hai có thể chạy production** nếu được đánh giá với workload và thư viện thực tế.

## 3. Đọc tải để chọn: concurrency quan trọng hơn một con số RPS

MCP Server không chỉ trả HTTP response thông thường. Một lần `tools/call` có thể phải chờ database, gọi API nội bộ, yêu cầu phê duyệt hoặc truy vấn nhiều nguồn. Những lần chờ này quyết định số request đồng thời và độ dài hàng đợi.

Theo định luật Little ở hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình đang trong hệ thống, bao gồm request chạy và chờ;
- \(\lambda\): thông lượng hoàn tất trung bình, request/giây;
- \(W\): thời gian trung bình một request ở trong hệ thống, tính theo giây.

Ví dụ, nếu service đạt **150 tool calls/giây** và trung bình mỗi lời gọi ở trong hệ thống **0,4 giây**, sẽ có khoảng **60 lời gọi đồng thời** trong hệ thống ở trạng thái ổn định. Nếu API phụ trợ chậm hơn, lượng request đang chờ sẽ tăng dù số request/giây từ client không đổi.

**Đây là quan hệ của giá trị trung bình**, không được dùng trực tiếp p95/p99 latency để khẳng định concurrency trung bình. Để sizing, còn phải đo burst, phân phối latency, giới hạn thread và connection pool.

### 3.1. Chú ý nút nghẽn phía dưới

Giả sử `get_order_status` đọc dữ liệu từ PostgreSQL qua JPA và dùng connection pool tối đa 20 kết nối. Cho dù một MCP Server WebFlux xử lý hàng nghìn HTTP socket cùng lúc, số truy vấn DB thực thi đồng thời vẫn bị giới hạn bởi pool, SQL và khả năng của PostgreSQL. Nếu hàng trăm lời gọi cùng chờ một pool 20 kết nối, đổi web stack không loại bỏ hàng đợi tại database.

Một số giới hạn cần đo độc lập:

| Tài nguyên | Dấu hiệu quá tải | Hướng xử lý |
| --- | --- | --- |
| Servlet thread pool | Active threads gần tối đa, queue tăng | Đo thời gian chờ I/O; tuning threads/timeout hoặc thay execution model khi có cơ sở |
| Reactor Netty event loop | Event-loop latency tăng; throughput tụt khi có blocking | Tìm `.block()`/JDBC/SDK blocking trên event loop và sửa luồng thực thi |
| JDBC/R2DBC connection pool | Acquire latency, pending acquisitions, timeout tăng | Tối ưu SQL, pool, concurrency và năng lực DB |
| Downstream HTTP | p95/p99 tăng, nhiều timeout, rate limit | Timeout hợp lý, bulkhead, cache, giới hạn đồng thời |
| CPU/model inference | CPU hoặc quota model đạt trần | Giảm công việc CPU, scale tài nguyên, kiểm soát quota |
| Memory / GC | Heap, allocation, GC pause tăng | Tối ưu buffering, object lifetime, streaming và queue |

### 3.2. Khi nào một kết nối streaming dài làm thay đổi lựa chọn?

Transport **Streamable HTTP** có thể truyền response dạng stream khi hợp đồng và phiên bản hỗ trợ. Một client có thể mở nhiều luồng đang chờ dữ liệu. WebFlux có lợi thế khi phần còn lại của pipeline là reactive và nhu cầu giữ nhiều kết nối chờ I/O là lớn. Tuy nhiên, **streaming HTTP không đồng nghĩa chạy tool nghiệp vụ non-blocking**: nếu handler cuối cùng phải chờ một API blocking, điểm nghẽn vẫn tồn tại.

Quan sát cả vòng đời: số stream đang mở, thời gian giữ session, thời gian từ khi tool bắt đầu đến nội dung đầu tiên, client disconnect/cancel và cách gateway xử lý idle timeout.

## 4. Kiểm kê thư viện nghiệp vụ trước khi quyết định

Trước khi thay web stack, lập bảng các thành phần **trên đường đi thực tế của tool**. Một dự án có thể dùng WebFlux ở controller nhưng gọi SDK đồng bộ ở tầng nghiệp vụ; khi đó throughput vẫn bị chi phối bởi phần blocking.

| Thư viện/thành phần | Đặc điểm điển hình | Lựa chọn hợp lý |
| --- | --- | --- |
| Spring Data JPA/Hibernate | JDBC và transaction đồng bộ | **WebMVC** thường đơn giản hơn |
| Spring JDBC / `JdbcTemplate` | Blocking | WebMVC; hoặc cô lập khỏi event loop nếu bắt buộc dùng WebFlux |
| R2DBC / reactive repository | API non-blocking nếu driver và đường đi hỗ trợ | WebFlux thuận lợi |
| `RestTemplate`, `RestClient` | HTTP request blocking | WebMVC hoặc cô lập blocking |
| `WebClient` | API reactive | Kết hợp tốt với WebFlux; WebMVC vẫn có thể sử dụng |
| Vendor SDK chỉ có method đồng bộ | Thường blocking; phải đọc API thực tế | Không gọi trực tiếp trên event loop |
| Vendor SDK có async API | Có thể sử dụng callback/future/non-blocking; cần xác minh implementation | Chọn theo SDK, không suy từ chữ “Async” |
| Spring Security Servlet | Context dựa nhiều vào request/thread model | Hợp với MVC; cần chuyển cách quản trị context nếu sang WebFlux |
| Spring Security reactive | Reactor context, reactive authorization | Hợp với WebFlux, cần bảo toàn context khi đổi scheduler |
| LLM/model client | Phụ thuộc provider và API gọi/stream | Kiểm tra thực tế API của Spring AI/model starter |

**Quy tắc quyết định đầu tiên:** Nếu phần lớn nghiệp vụ dùng JPA/JDBC và REST client đồng bộ, **ưu tiên WebMVC**; chỉ chuyển WebFlux khi có phép đo cho thấy lợi ích đáng kể và đã giải quyết mọi điểm blocking chính. Nếu use case chủ yếu proxy/aggregate nhiều nguồn reactive với lượng kết nối chờ I/O lớn, **WebFlux là ứng viên hợp lý**.

### 4.1. Sự khác nhau giữa concurrency và parallelism

**Concurrency** nghĩa là nhiều lời gọi có thể được quản lý xen kẽ khi chờ I/O; **parallelism** nghĩa là nhiều tác vụ thực sự cùng chiếm CPU ở các lõi khác nhau. WebFlux giúp tổ chức concurrency trên ít luồng hơn trong đường đi non-blocking. Nó không tự làm phép biến đổi CPU trong tool trở nên nhanh hoặc thực thi song song hơn.

Với tool tính toán tốn CPU, cần tối ưu thuật toán và dùng executor/scheduler phù hợp; tránh đẩy tính toán nặng vào event loop. Với tool chờ database, cần tối ưu query và pool trước khi tăng concurrency không giới hạn.

## 5. Tổ chức Spring AI MCP Server cho WebMVC

Giả sử `orders-mcp` công bố một tool xem trạng thái đơn hàng với Spring Data JPA. Chọn starter WebMVC tương ứng với phiên bản Spring AI đang dùng:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
~~~

Ứng dụng Spring Boot có thể cấu hình (minh họa cho nhánh Spring AI hỗ trợ Streamable HTTP):

~~~yaml
server:
  port: 8090

spring:
  application:
    name: orders-mcp
  ai:
    mcp:
      server:
        enabled: true
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
~~~

Tùy bản Spring AI, key `protocol`, `capabilities.tool`, endpoint HTTP và enum có thể khác. Cần kiểm tra rằng **`initialize`** và **`tools/list`** hoạt động trên endpoint đúng, thay vì chỉ thấy Spring Boot khởi động thành công.

Một tool đơn giản, minh họa kiểm tra quyền ở service:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Component
class OrderTools {

    private final OrderQueryService service;

    OrderTools(OrderQueryService service) {
        this.service = service;
    }

    @Tool(description = "Tra cứu trạng thái đơn được phép xem")
    public String getOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {
        return service.getVisibleStatus(orderId);
    }
}

@Configuration
class McpToolsConfiguration {
    @Bean
    ToolCallbackProvider orderCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
~~~

**`OrderQueryService` là service nghiệp vụ tự triển khai**, yêu cầu truy cập danh tính đã xác thực của **lời gọi MCP hiện tại**, sau đó kiểm scope, tenant và quyền trên `orderId`. Không suy rằng công cụ được công bố thì mọi người có quyền gọi. Các lớp business, security và repository thực tế sẽ bổ sung trong dự án.

WebMVC phù hợp với cách triển khai đồng bộ ở ví dụ này vì request đi vào tool, kiểm quyền, rồi truy vấn JPA. Điểm cần kiểm tra là cấu hình timeout, kích thước thread pool, pool kết nối DB và việc giải phóng tài nguyên khi request thất bại.

### 5.1. Virtual threads là lựa chọn trung gian, không phải phương thuốc chung

Trong **Spring Boot 3.2+ với Java 21+ và runtime tương thích**, cấu hình:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
~~~

có thể khiến các thành phần được Spring Boot quản lý sử dụng **virtual threads** ở những chỗ được hỗ trợ. Điều này có thể giảm chi phí duy trì nhiều luồng chờ I/O và giúp ứng dụng imperative phục vụ nhiều request hơn trong một số workload.

Tuy nhiên:

- Virtual threads **không tăng** số connection DB hoặc quota API; giới hạn downstream vẫn còn.
- Các trường hợp pinning, native code, synchronized section và cấu hình container có thể ảnh hưởng hiệu quả thực tế.
- Phải kiểm tra framework version và benchmark cả latency, memory, throughput, không chỉ số lượng threads.
- Không thay thiết kế timeout, bulkhead, permission check hoặc transactional boundary bằng một flag.

Nếu nhóm có hệ sinh thái JPA blocking nhưng cần tăng số request đang chờ I/O, WebMVC + virtual threads có thể đáng thử trước khi viết lại toàn bộ business service thành reactive.

## 6. Tổ chức Spring AI MCP Server cho WebFlux

Với một server chủ yếu gọi reactive HTTP API hoặc reactive DB, dùng starter WebFlux **nếu phiên bản Spring AI được chọn hỗ trợ**:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
</dependency>
~~~

Ví dụ cấu hình cùng ý định MCP:

~~~yaml
server:
  port: 8090

spring:
  application:
    name: orders-mcp-reactive
  ai:
    mcp:
      server:
        enabled: true
        name: orders-mcp-reactive
        version: 1.0.0
        type: ASYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
~~~

**Không có quy tắc “WebFlux thì bắt buộc type ASYNC” ở mọi phiên bản**. Cách đăng ký MCP tool và mapping giữa callback đồng bộ/bất đồng bộ là chi tiết của Spring AI MCP starter và SDK đang dùng. Property chỉ minh họa ý định; bạn phải xác minh constructor/provider/handler thực tế hỗ trợ reactive return type trước khi công bố tool.

Đối với **business service**, có thể sử dụng `WebClient` để không chặn luồng khi gọi một API downstream:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
class ReactiveOrderGateway {
    private final WebClient client;

    ReactiveOrderGateway(WebClient.Builder builder) {
        this.client = builder
                .baseUrl("http://orders-internal")
                .build();
    }

    public Mono<OrderStatus> findStatus(String orderId) {
        return client.get()
                .uri(uri -> uri.path("/orders/{id}/status")
                        .build(orderId))
                .retrieve()
                .bodyToMono(OrderStatus.class);
    }
}
~~~

`OrderStatus` là DTO tự định nghĩa; `http://orders-internal` chỉ là URL minh họa. **Đây là lớp business reactive, chưa phải MCP tool callback hoàn chỉnh.** Khi kết nối vào MCP Server, dùng cơ chế async/reactive tool registration của **đúng phiên bản** SDK, đồng thời thêm chính sách xác thực/ủy quyền trong pipeline. Không mặc định rằng `@Tool` trả `Mono<OrderStatus>` được mọi adapter serialize/subscribe chính xác: cần đối chiếu API thực tế.

### 6.1. Nếu không thể thay ngay thư viện blocking

Đôi khi WebFlux là yêu cầu nền tảng nhưng một đoạn truy vấn vẫn dùng JDBC. Không được chạy JDBC trực tiếp trên event loop. Có thể **cô lập đoạn blocking** lên scheduler phù hợp như sau:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

class LegacyOrderAdapter {
    private final BlockingOrderRepository repository;

    LegacyOrderAdapter(BlockingOrderRepository repository) {
        this.repository = repository;
    }

    Mono<OrderStatus> findStatus(String orderId) {
        return Mono.fromCallable(() -> repository.findStatus(orderId))
                .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

`BlockingOrderRepository` và `OrderStatus` là các type minh họa. `boundedElastic()` giúp tránh chặn event loop bằng cách phân luồng blocking tới pool riêng; **nó không làm truy vấn JDBC trở thành non-blocking**. Số lượng blocking tasks đồng thời vẫn phải bị giới hạn theo pool kết nối, quota downstream và timeout. Nếu hầu hết code dùng kiểu adapter này, WebMVC có thể hợp lý hơn.

Nếu code cũ dựa vào Spring Security `ThreadLocal` hoặc transaction context, việc chuyển sang `boundedElastic` cần đánh giá cách **truyền ngữ cảnh bảo mật và transaction**. Không lấy sai principal hoặc chia sẻ security context giữa những lời gọi concurrent.

### 6.2. Backpressure không có nghĩa downstream vô hạn

Reactive Streams có cơ chế **backpressure** giữa publisher/subscriber tương thích. Tuy nhiên, chỉ vì source code dùng `Flux` không có nghĩa một HTTP service, JDBC adapter hay đối tác bên ngoài sẽ tuân theo backpressure của bạn. Với MCP tool:

- Giới hạn số request đang gọi downstream (concurrency limit/bulkhead).
- Đặt timeout, giới hạn số item và kích thước response; tránh buffer toàn bộ dữ liệu lớn.
- Xử lý cancellation khi client đóng kết nối, nhưng không mặc nhiên tin rằng nghiệp vụ có side effect đã bị rollback.
- Nếu gửi các chunk qua HTTP, đảm bảo gateway/proxy không buffering hoặc ngắt kết nối bất ngờ.

## 7. MCP Client và ChatClient có cần dùng cùng web stack không?

**Không nhất thiết.** MCP Client là thành phần ứng dụng gọi ra bên ngoài; một `support-assistant` viết bằng WebMVC vẫn có thể kết nối tới MCP Server WebFlux qua transport HTTP phù hợp. Chiều ngược lại cũng đúng. Hợp đồng MCP qua JSON-RPC và transport chính là ranh giới giữa hai tiến trình.

~~~mermaid
flowchart LR
    MVCApp["Assistant WebMVC"] --> MCPClient1["MCP Client"]
    FluxApp["Assistant WebFlux"] --> MCPClient2["MCP Client"]
    MCPClient1 -->|Streamable HTTP| MCPServer["MCP Server WebMVC hoặc WebFlux"]
    MCPClient2 -->|Streamable HTTP| MCPServer
~~~

Khi chọn starter MCP Client, hãy xem cấu hình và transport client được **bản Spring AI** hỗ trợ. Các họ artifact thường gặp gồm:

~~~xml
<!-- Ứng dụng sử dụng MCP Client: chọn starter phù hợp với stack/phiên bản. -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
~~~

Một số phiên bản còn có starter `spring-ai-starter-mcp-client-webflux`. Không nên thêm cả hai starter trùng chức năng nếu không có lý do và không hiểu auto-configuration mà chúng tạo ra. Đừng chọn dựa trên tên WebFlux của server từ xa: hãy chọn theo **môi trường và API của chính ứng dụng client**.

Ví dụ kết nối MCP Client Streamable HTTP (thuộc tính phụ thuộc bản starter):

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 30s
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL:http://localhost:8090}
~~~

URL ở đây là **đích HTTP của MCP Server**; kiểm tra đường dẫn endpoint như `/mcp` và cách starter hiểu base URL so với full URL. Đừng coi HTTP 200 tại `/` là handshake thành công. Trong production nên dùng biến môi trường bắt buộc thay vì fallback `localhost`.

### 7.1. Gắn tool vào ChatClient

Khi phiên bản Spring AI cung cấp `ToolCallbackProvider` từ MCP Client:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {
    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpCallbacks) {
        return builder
                .defaultToolCallbacks(mcpCallbacks)
                .build();
    }
}
~~~

Ví dụ giả định đã có **một provider MCP** phù hợp trong context. Nếu có nhiều provider hoặc Spring AI bản khác expose adapter riêng, dùng qualifier/aggregation được hỗ trợ. Model có thể chọn tool, nhưng **MCP Server** vẫn phải xác thực và phân quyền ở từng `tools/call`. Không truyền toàn bộ tool nhạy cảm cho mọi người dùng rồi trông chờ prompt sẽ bảo vệ.

WebMVC/WebFlux của server không quyết định model có gọi tool được hay không. Phải kiểm tra đủ ba chặng: `initialize` → `tools/list` → `tools/call`.

## 8. Bảo mật và ngữ cảnh khi xử lý đồng thời

Khi nhiều user gọi cùng một MCP Server, hiệu năng không thể tách rời **isolation**. Chọn WebFlux mà truyền sai context có thể khiến tool đọc dữ liệu người khác; chọn WebMVC mà tái sử dụng mutable state trong singleton bean cũng có vấn đề tương tự.

### 8.1. Khác biệt quan trọng của security context

| Vấn đề | WebMVC | WebFlux |
| --- | --- | --- |
| Spring Security context phổ biến | Servlet request, `SecurityContextHolder` theo thread | Context qua Reactor/reactive security |
| Khi code đổi thread | Phải chủ động bảo toàn principal/context theo cơ chế tin cậy | Phải bảo toàn Reactor context qua scheduler/async boundaries |
| Khi chạy công cụ MCP | Lấy principal của request vừa nhận và kiểm scope/resource | Lấy principal trong pipeline/reactive context và kiểm scope/resource |
| Rủi ro | ThreadLocal bị truyền sai/xóa sai khi custom executor | Mất context khi bridge imperative hoặc subscribe thủ công |

Các phiên bản MCP SDK/starter có thể dispatch callback ở thread/executor khác nơi HTTP request được xác thực. Vì vậy, **không giả định `SecurityContextHolder.getContext()` luôn có actor đúng bên trong mọi tool callback**. Thiết kế một cơ chế truyền request context đáng tin cậy, có kiểm thử qua transport thật; tránh đặt principal toàn cục trong singleton bean hoặc tin vào tham số `userId` do model điền.

Quy trình server nên bao gồm:

1. Xác thực HTTP token hoặc identity của kết nối bằng cơ chế phù hợp transport.
2. Gắn actor/tenant vào request context đáng tin cậy.
3. Tại tool call, xác định lại quyền với **tool, resource ID và trạng thái nghiệp vụ cụ thể**.
4. Chặn request vượt quyền trước khi gọi database hoặc tác dụng phụ.
5. Ghi audit có request ID, loại tool và outcome; không log raw bearer token hay payload nhạy cảm.

Với STDIO, mô hình trust khác HTTP: tiến trình client quản lý server con, nên cần kiểm soát command, filesystem access, môi trường tiến trình và việc chia sẻ server giữa user.

### 8.2. Timeout, retry và cancellation

Một tool `get_order_status` là lời gọi đọc có thể cho phép retry có giới hạn. Tool `approve_refund` có side effect không nên retry mù sau timeout vì phía server có thể đã hoàn thành nhưng client chưa nhận kết quả.

Phân biệt rõ:

- **HTTP/transport error**: ví dụ connection refused, HTTP 401/403, gateway timeout.
- **JSON-RPC error**: ví dụ `-32601 Method not found`, lỗi parse hoặc invalid params theo protocol.
- **Tool execution error**: server xử lý `tools/call` nhưng trả kết quả lỗi nghiệp vụ, có thể biểu diễn bằng `isError: true` theo MCP.

Các lớp lỗi này cần log/metric/chiến lược retry khác nhau. WebFlux có cancellation signal không đồng nghĩa transaction hoặc API bên ngoài đã bị hủy; WebMVC cũng cần xử lý client disconnect và resource cleanup.

## 9. Đo tải để chứng minh lựa chọn

Một quyết định có thể kiểm chứng nên dựa trên **kịch bản thật**, không chỉ “hello world” hoặc benchmark HTTP endpoint rỗng.

### 9.1. Định nghĩa workload MCP

Giả sử một trợ lý AI gọi server có ba công cụ:

| Tool | Đường đi nghiệp vụ | Tải cần mô phỏng |
| --- | --- | --- |
| `get_order_status` | Một truy vấn DB và kiểm quyền | Nhiều lời gọi ngắn, burst đồng thời |
| `search_orders` | DB + API tìm kiếm | Độ trễ biến động, có phân trang và giới hạn kích thước |
| `export_order_report` | CPU + DB + tác vụ dài | Ít lời gọi hơn nhưng thời gian giữ tài nguyên lâu |

Chạy cùng một bộ dữ liệu, cấu hình xác thực, timeout, connection pool và giới hạn downstream cho cả hai biến thể. Nếu bản WebFlux được viết lại dùng R2DBC còn WebMVC vẫn dùng JDBC/SQL khác hẳn, phép đo phản ánh nhiều thay đổi đồng thời; cần mô tả rõ để không kết luận sai nguyên nhân.

### 9.2. Những số đo thực sự có ý nghĩa

- **Throughput** hoàn tất: requests/giây và tool calls/giây, tỷ lệ thành công.
- **Latency**: p50, p95, p99 và thời gian chờ phía downstream.
- **Concurrency**: active requests, active streams, số tool đang thực thi, hàng đợi.
- **CPU, heap, GC**, số luồng và event-loop lag/blocked event loop.
- **DB/API pools**: số connection đang dùng, thời gian chờ lấy connection, quota/throttling.
- **Timeout, cancellation, lỗi HTTP/JSON-RPC/tool**, tỷ lệ retry và tác dụng phụ bị lặp.
- **Bảo mật**: request không có quyền luôn bị từ chối, không rò dữ liệu chéo tenant khi concurrency cao.

Chạy tăng tải theo từng mức, đủ lâu để thấy steady state và giai đoạn burst; quan sát độ trễ khi tải tiến gần saturation. Một kết quả p95 đẹp ở 10 request/giây không đủ để chứng minh chọn stack tốt hơn ở 500 request/giây.

### 9.3. Ma trận kiểm thử tối thiểu

| Tình huống | WebMVC cần quan sát | WebFlux cần quan sát |
| --- | --- | --- |
| 10–50 concurrent calls ngắn | Thread utilization, DB latency | Event loop, DB/API latency |
| Nhiều request chờ HTTP chậm | Servlet threads/virtual threads, queue | Event-loop responsiveness, publisher timeout |
| JDBC blocking | Connection pool và request threads | Bảo đảm JDBC không chạy trên event loop |
| Nhiều stream kéo dài | Async Servlet/resource cleanup | Backpressure, cancel, memory buffering |
| Downstream bị lỗi/timeout | Hàng đợi và thread release | Cancellation, queue, scheduler behavior |
| Burst có yêu cầu trái quyền | Không trả dữ liệu sai user/tenant | Không mất Reactor security context |
| Client đóng giữa chừng | Không rò tài nguyên, nhận biết trạng thái tool | Publisher cancellation, side effect được kiểm soát |
| Hai tool đồng thời | Pool, contention, transaction | Concurrency limit, event-loop và scheduler |

Không cần chạy cả hai phiên bản production chỉ để có số liệu đẹp. Nếu dự án đã dùng MVC/JPA và tải còn xa giới hạn, hãy benchmark để có baseline và tối ưu nút nghẽn thật. Chuyển stack khi kết quả kinh tế/kỹ thuật đủ rõ.

## 10. Quy trình ra quyết định cho một dự án

### 10.1. Ma trận chọn nhanh

| Điều kiện thực tế | Hướng ưu tiên | Vì sao |
| --- | --- | --- |
| Công cụ chủ yếu gọi JPA/JDBC, Hibernate, SDK đồng bộ | **WebMVC** | Code imperative rõ ràng; ít bridge blocking |
| Rất nhiều kết nối chờ HTTP/reactive DB, có SDK non-blocking xuyên suốt | **WebFlux** | Hiệu quả concurrency khi I/O non-blocking |
| Nhóm quen MVC, throughput vừa phải, vận hành ổn định | **WebMVC** | Độ phức tạp thấp, năng lực đội ngũ phù hợp |
| Nhiều luồng response streaming kéo dài, pipeline reactive | **WebFlux** đáng thử | Tận dụng publisher/cancellation/backpressure |
| WebFlux nhưng phần lớn tool lại gọi JDBC đồng bộ | **Cân nhắc trở lại MVC** | Cô lập blocking chỉ xử lý triệu chứng |
| Đang dùng Java 21+ và nhiều request chờ I/O blocking | **Benchmark MVC + virtual threads** | Có thể cải thiện mật độ xử lý mà không viết lại business |
| CPU-bound/SQL là nút nghẽn | **Đo và tối ưu nút nghẽn trước** | Đổi web stack ít giải quyết giới hạn CPU/DB |
| Cần STDIO MCP Server thuần túy | **Không chọn MVC/Flux chỉ vì STDIO** | Transport qua tiến trình, không dựa vào HTTP web stack |

### 10.2. Cây quyết định

~~~mermaid
flowchart TD
    A["Ứng dụng cần phục vụ MCP qua HTTP?"] -->|Không: STDIO| Z["Chọn starter STDIO và kiểu callback"]
    A -->|Có| B{"Đường đi nghiệp vụ chủ yếu non-blocking?"}
    B -->|Không: JDBC/JPA/SDK sync| C["Ưu tiên WebMVC"]
    B -->|Có: WebClient/R2DBC| D{"Nhiều kết nối I/O hoặc streaming?"}
    D -->|Có| E["Thử WebFlux"]
    D -->|Ít| F["MVC hoặc WebFlux đều khả thi"]
    C --> G["Đo thread, DB pool, p95, throughput"]
    E --> G
    F --> G
    G --> H{"Đạt SLO dưới tải và lỗi?"}
    H -->|Có| I["Giữ kiến trúc đã đo đạt"]
    H -->|Không| J["Tối ưu bottleneck, retry/bulkhead rồi đo lại"]
~~~

**SLO** (Service Level Objective) phải do ứng dụng đặt, ví dụ p95 của tool dưới ngưỡng mong muốn khi có một số lời gọi đồng thời xác định, tỷ lệ lỗi dưới ngưỡng cho phép và không truy cập dữ liệu trái tenant. Không lấy một con số RPS bất kỳ làm tiêu chuẩn chung cho mọi dịch vụ MCP.

## 11. Bài thực hành: cùng một tool, hai phương án

**Bài toán:** Xây dựng MCP Server `orders-mcp` công bố `get_order_status(orderId)`, được gọi bởi một trợ lý Spring AI có `ChatClient`. Hệ thống có dữ liệu nhiều tenant, mỗi request phải được xác thực và kiểm tra quyền trước khi đọc đơn.

### Phương án A — WebMVC + JPA

1. Chọn starter MCP Server WebMVC phù hợp bản Spring AI; cấu hình Streamable HTTP và `type: SYNC` nếu supported.
2. Đăng ký tool qua `@Tool`/`ToolCallbackProvider`, gọi service đồng bộ truy vấn JPA.
3. Kiểm tra `orderId` và principal/tenant ngay trong business service.
4. Thiết lập pool/timeout và đo active threads, DB connection wait và p95 khi tăng concurrent calls.
5. Trên Java 21+ và bản Spring Boot hỗ trợ, thử thêm virtual threads như một biến thể độc lập.

### Phương án B — WebFlux + reactive downstream

1. Chọn starter MCP Server WebFlux phù hợp bản Spring AI và xác minh API registration của async/reactive tools.
2. Tạo service non-blocking dùng `WebClient` hoặc R2DBC; không gọi `.block()` trong pipeline/event loop.
3. Truyền principal/request context đúng khi chuyển scheduler; kiểm tra quyền tenant tại lúc gọi tool.
4. Đo event-loop latency, publisher cancellation, concurrency, connection pool, p95 và memory.
5. Nếu buộc dùng JDBC, cô lập bằng bounded scheduler, giới hạn concurrency và đo riêng chi phí bridge.

### Kiểm thử chung

Cho cả hai phương án, chạy cùng bộ test:

~~~text
TC1: initialize -> server capabilities khớp phiên bản MCP.
TC2: tools/list -> xuất hiện get_order_status cùng inputSchema.
TC3: reader(tenant A) gọi ORD-A1 -> thành công.
TC4: reader(tenant A) gọi ORD-B1 -> bị từ chối ở server.
TC5: thu hồi scope sau tools/list -> tools/call sau đó bị từ chối.
TC6: 100 calls đồng thời -> không rò tenant; đo p50/p95/p99.
TC7: downstream latency tăng -> timeout/backpressure/queue được kiểm soát.
TC8: client disconnect -> không rò kết nối/tác vụ; side effect rõ trạng thái.
TC9: MCP Client dùng ChatClient nhận tool result và không bịa dữ liệu khi tool lỗi.
~~~

Kịch bản `TC6` chỉ là **mức tải khởi đầu minh họa**; nâng hoặc hạ mức concurrent calls theo năng lực môi trường và mục tiêu SLO, tránh quá tải tài nguyên được chia sẻ.

### Báo cáo quyết định đề xuất

Điền bảng sau bằng số đo thực tế sau khi thử nghiệm:

| Tiêu chí | WebMVC | WebFlux | Nhận xét |
| --- | --- | --- | --- |
| p95 `tools/call` ở tải mục tiêu | Đo | Đo | Có đạt SLO không? |
| Throughput hoàn tất | Đo | Đo | Có lỗi/timeout nào bị bỏ qua không? |
| CPU, memory, active threads | Đo | Đo | Tài nguyên tăng theo tải thế nào? |
| DB pool wait / HTTP downstream | Đo | Đo | Nút nghẽn thật nằm ở đâu? |
| Công sức sửa thư viện nghiệp vụ | Ước lượng | Ước lượng | Có phải thay JPA/SDK không? |
| Khả năng bảo toàn security context | Kiểm thử | Kiểm thử | Principal đúng với từng request? |
| Độ phức tạp vận hành | Đánh giá | Đánh giá | Nhóm có đủ công cụ debug không? |

**Tiêu chí hoàn thành:** Kết luận chọn WebMVC hay WebFlux có căn cứ từ **thư viện nghiệp vụ và số đo**, MCP Client gọi được tool qua đúng transport, dữ liệu không rò tenant và hệ thống xử lý được timeout/lỗi thực tế.

## 12. Ghi nhớ

- **WebMVC/WebFlux là mô hình xử lý HTTP; STDIO/Streamable HTTP là transport MCP; SYNC/ASYNC là mô hình API/execution.** Chúng không thay thế lẫn nhau.
- **Chọn theo đoạn code chậm nhất trên đường đi nghiệp vụ.** Với JPA/JDBC/SDK blocking, WebMVC thường là điểm xuất phát tốt. Với non-blocking end-to-end và nhiều kết nối I/O chờ, WebFlux đáng cân nhắc.
- WebFlux **không biến API blocking thành non-blocking**. `boundedElastic()` chỉ cô lập blocking và vẫn cần giới hạn pool/concurrency.
- WebMVC hỗ trợ async/streaming; virtual threads có thể hữu ích khi điều kiện runtime phù hợp, nhưng không tăng năng lực database.
- Đo **p95/p99, throughput, queue, CPU, DB pool, event-loop lag và tỷ lệ lỗi** trên chính đường đi `tools/call`; kiểm thử người dùng trái quyền dưới tải.
- `ChatClient` có thể dùng công cụ từ MCP Client bất kể web stack của MCP Server; **quyền thực thi vẫn phải được kiểm ở server cho từng request**.

**Tài liệu để đối chiếu đúng phiên bản:** Spring AI MCP Reference: https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring Framework Web on Servlet Stack và Reactive Stack: https://docs.spring.io/spring-framework/reference/web.html; MCP Specification: https://modelcontextprotocol.io/specification. Kiểm tra tài liệu release tương ứng trước khi sử dụng các tên starter, property hoặc tool callback API trong dự án thực tế.
