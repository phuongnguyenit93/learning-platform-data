# Tái hiện truy vấn chậm, lời gọi lặp và tác vụ chạy song song

Một trace có thể cho thấy request chậm, nhưng để tìm đúng nguyên nhân cần tái hiện được workload và tạo span đủ chi tiết. Bài thực hành này xây dựng một luồng checkout có ba tình huống: truy vấn cơ sở dữ liệu chậm, gọi dependency lặp theo từng item và thực hiện nhiều tác vụ độc lập song song. Mỗi tình huống tạo ra hình dạng trace khác nhau. Khi gửi qua OpenTelemetry/OTLP tới Jaeger v2, người học sẽ đọc span tree, waterfall, thời gian chờ, quan hệ cha-con và critical path để xác định phần đóng góp vào latency.

Lab sử dụng dữ liệu giả và môi trường phát triển/staging. Truy vấn tạo độ trễ có chủ đích chỉ được chạy trên database dùng cho bài tập; không đưa lệnh gây chậm vào production. Mục tiêu là hiểu cách quan sát và giải thích hành vi, không phải tối ưu bằng cách nhìn một con số duration đơn lẻ.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Người học sẽ instrument request và dependency bằng OpenTelemetry, gửi trace qua OTLP, dựng workload tái hiện ba mẫu chậm, so sánh các trace trong Jaeger v2, xác định critical path, kiểm tra context propagation trong async tasks và ghi nhận kết quả bằng một quy trình có thể lặp lại.

## 1. Mục tiêu và kiến trúc lab

Sau khi hoàn thành, có thể:

- Tạo một trace có root span đại diện cho request nghiệp vụ.
- Nhận diện database client span và HTTP client span.
- Tái hiện một query chậm và xác định thời gian nằm ở database hay ứng dụng.
- Tái hiện N+1/repeated calls và đo chi phí tích lũy của các lời gọi.
- Chạy nhiều tác vụ độc lập song song và phân biệt wall-clock latency với tổng span duration.
- Truyền trace context qua thread/executor để các span async vẫn thuộc cùng trace.
- Dùng Jaeger v2 tìm trace, đọc waterfall, so sánh span duration và attributes.
- Phân biệt trace thiếu span do sampling, instrumentation hoặc context propagation.
- Đề xuất cách khắc phục dựa trên bằng chứng quan sát.

Kiến trúc logic:

~~~mermaid
flowchart LR
    U["Load generator"] --> A["Checkout API"]
    A --> B["OpenTelemetry SDK"]
    B --> C["OTLP"]
    C --> D["Jaeger v2 receiver/pipeline"]
    D --> E[("Trace storage")]
    E --> F["Jaeger Query/UI"]
    A --> G["Product service"]
    A --> H["Inventory service"]
    A --> I[("Development database")]
    G --> B
    H --> B
    I --> B
~~~

Trong deployment thực tế, ứng dụng có thể gửi OTLP trực tiếp tới Jaeger v2 hoặc qua OpenTelemetry Collector gateway. Cấu hình receiver, exporter, storage và query phụ thuộc Jaeger v2 release và backend đang sử dụng. Lab giả định một OTLP endpoint đã hoạt động và Jaeger Query/UI có thể truy cập được.

## 2. Chuẩn bị môi trường và dữ liệu

### 2.1. Thành phần cần có

- Một ứng dụng Java hoặc service demo có HTTP endpoint.
- OpenTelemetry SDK hoặc Java agent tương thích với ứng dụng.
- OTLP exporter dùng gRPC hoặc HTTP/protobuf.
- Jaeger v2 đã cấu hình receiver OTLP và storage.
- Một database development có thể chạy query thử nghiệm.
- Hai dependency giả lập product và inventory, hoặc hai endpoint test.
- Công cụ tạo tải như curl, k6, JMeter hoặc một test harness.

Không cần cài tất cả thành phần vào cùng pod. Điều quan trọng là ứng dụng có thể gửi OTLP tới đúng endpoint, các dependency có instrumentation và Jaeger có thể truy vấn trace.

### 2.2. Xác nhận OTLP endpoint

Ví dụ biến môi trường cho OTLP/gRPC:

~~~bash
OTEL_SERVICE_NAME=checkout-lab
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-gateway.observability.svc.cluster.local:4317
OTEL_TRACES_SAMPLER=always_on
~~~

Nếu gửi trực tiếp tới Jaeger v2, thay hostname bằng Service và port receiver của deployment. Với OTLP/HTTP, cấu hình protocol và endpoint theo receiver HTTP; không dùng endpoint gRPC cho client HTTP.

Trong lab, dùng sampling luôn giữ trace để không nhầm việc trace không xuất hiện với lỗi instrumentation. Khi chuyển sang môi trường thật, sampling policy phải được chọn theo throughput, chi phí và yêu cầu điều tra.

### 2.3. Kiểm tra Jaeger trước khi tạo workload

1. Xác nhận Jaeger v2 pod đã Ready.
2. Kiểm tra receiver OTLP đã bind đúng protocol/port.
3. Xác nhận Service có endpoint Ready.
4. Kiểm tra Collector/Jaeger pipeline có receiver và exporter được nối đúng.
5. Xác nhận storage backend khỏe mạnh.
6. Mở Jaeger UI/Query và xác nhận có thể tìm trace test.
7. Kiểm tra internal telemetry hoặc logs để phát hiện receiver refusal/exporter failure.

Pod Ready hoặc port mở chỉ là điều kiện ban đầu. Hãy gửi một trace canary có TraceId biết trước và xác nhận nó truy vấn được trước khi chạy lab.

### 2.4. Quy ước đặt tên

Dùng các tên ổn định để dễ lọc:

| Thành phần | Tên ví dụ |
|---|---|
| Service | checkout-lab |
| Root operation | POST /checkout |
| Database operation | SELECT products |
| Repeated dependency | GET /products/{productId} |
| Parallel operation | checkout.enrich.parallel |
| Test scenario | scenario=slow-query, repeated-call, parallel |
| Build/version | lab.version |

Không đưa email, token, session ID hoặc dữ liệu khách hàng thật vào span attributes. Dùng order ID giả hoặc canary ngẫu nhiên chỉ khi policy cho phép; tốt nhất dùng scenario name và dữ liệu test có kiểm soát.

## 3. Thiết kế span cho một request checkout

Mỗi request nên có root span và các child spans thể hiện dependency calls. Tên span cần ổn định, tránh đưa giá trị động như user ID hoặc URL đầy đủ vào span name.

Ví dụ span tree mục tiêu:

~~~text
POST /checkout                         [root]
  ├── checkout.load-cart
  ├── SELECT products                  [db client]
  ├── GET /products/{productId}        [http client]
  ├── GET /inventory/{sku}             [http client]
  ├── checkout.enrich.parallel
  │     ├── catalog.lookup             [async child]
  │     └── inventory.check            [async child]
  └── checkout.persist
~~~

Đây là cây minh họa cho một request có thể có nhiều nhánh. Tên span và cách tạo span phụ thuộc instrumentation. Nếu database hoặc HTTP client được auto-instrument, tránh tạo thêm custom span trùng lặp quanh cùng một operation nếu không có mục đích rõ ràng.

### 3.1. Root span

Root span nên mô tả operation ở ranh giới service, ví dụ HTTP server span do framework instrumentation tạo. Nếu framework đã tự tạo server span, không tạo một root span thứ hai cho cùng request. Thay vào đó, thêm custom child span cho các bước nghiệp vụ chưa được auto-instrument.

Các attributes hữu ích:

- http.request.method.
- http.route theo route template.
- http.response.status_code.
- service.name ở Resource.
- deployment.environment.name.
- lab.scenario.
- error.type hoặc outcome đã chuẩn hóa.

Không thêm raw request body, Authorization header, cookie hoặc dữ liệu cá nhân.

### 3.2. Database span

Database client instrumentation thường tạo span với thông tin database system, operation và một số metadata. Trong lab, cần phân biệt:

- Thời gian ứng dụng chuẩn bị query.
- Thời gian chờ connection pool.
- Thời gian gửi request và chờ database.
- Thời gian database thực thi.
- Thời gian ứng dụng đọc và chuyển đổi kết quả.

Không phải mọi instrumentation đều tách riêng các giai đoạn trên. Nếu chỉ có một client span, duration thể hiện khoảng thời gian client operation được instrument; muốn phân biệt pool wait với server execution cần metrics/database telemetry bổ sung.

### 3.3. HTTP client spans

Mỗi lời gọi tới dependency nên có client span. Nếu service đích cũng được instrument và nhận được trace context, nó tạo server span cùng TraceId. Khi đó có thể so sánh thời gian client và server, xác định phần thời gian ở network/proxy hoặc phần xử lý service.

Nếu chỉ thấy client span mà không có server span, kiểm tra context propagation, instrumentation của service đích và sampling. Không mặc định đó là lỗi network.

### 3.4. Async child spans

Tác vụ chạy trên executor hoặc thread pool cần mang OpenTelemetry context từ thread gọi sang thread thực thi. Nếu không, span được tạo ở worker có thể trở thành root trace mới hoặc không có quan hệ parent như mong đợi.

Dùng API context propagation của SDK/instrumentation hoặc wrapper executor được hỗ trợ. Không tự lưu TraceId vào biến toàn cục để nối span; cách đó không bảo đảm đúng khi có concurrency.

## 4. Tình huống A: tái hiện truy vấn cơ sở dữ liệu chậm

Mục tiêu là tạo một database operation có latency cao hơn baseline, sau đó xác định nó nằm ở đâu trong trace.

### 4.1. Baseline

Trước khi cố ý tạo chậm, chạy cùng query với dữ liệu nhỏ và điều kiện lọc có index phù hợp. Ghi nhận:

- Root span duration.
- Database client span duration.
- Số rows trả về.
- Query plan hoặc execution statistics ở database.
- Connection pool wait/usage.
- CPU và I/O của database.
- Thời gian ở các bước nghiệp vụ khác.

Lưu một trace baseline để so sánh. Chạy nhiều lần để tránh kết luận từ một sample đơn lẻ.

### 4.2. Tạo độ trễ trong database development

Với PostgreSQL development database, có thể dùng một query có delay có chủ đích:

~~~sql
SELECT pg_sleep(0.8);
~~~

Lệnh này làm session chờ khoảng 0,8 giây. Chỉ chạy trên database dùng cho lab, với thời gian và số lần gọi được giới hạn. Không dùng query này trên production hoặc endpoint có thể bị người dùng gọi tùy ý.

Nếu dùng database khác, chọn một cơ chế delay được hỗ trợ trong môi trường test. Không tạo tải nặng hoặc khóa bảng thật để mô phỏng chậm.

### 4.3. Tạo endpoint test

Endpoint ví dụ gọi một repository method:

~~~java
@GetMapping("/lab/slow-query")
public CheckoutResult slowQuery() {
    return checkoutService.runSlowQueryScenario();
}
~~~

Service có thể mở custom span quanh bước nghiệp vụ, còn database client instrumentation tạo span query:

~~~java
public CheckoutResult runSlowQueryScenario() {
    Span span = tracer.spanBuilder("checkout.database.lookup").startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("lab.scenario", "slow-query");
        ProductRecord product = repository.runControlledDelayQuery();
        span.setAttribute("result.count", 1);
        return new CheckoutResult(product.id());
    } catch (RuntimeException error) {
        span.setAttribute("error.type", error.getClass().getSimpleName());
        span.setStatus(StatusCode.ERROR, "Database lookup failed");
        throw error;
    } finally {
        span.end();
    }
}
~~~

Đây là ví dụ minh họa. Nếu repository call đã được auto-instrument, custom span bao quanh nó giúp phân biệt bước nghiệp vụ với database client span. Không ghi SQL chứa literal hoặc dữ liệu nhạy cảm vào attributes.

### 4.4. Gửi workload

Gọi endpoint một số lần có kiểm soát:

~~~bash
for i in 1 2 3 4 5; do
  curl -sS http://localhost:8080/lab/slow-query
done
~~~

Ghi lại timestamp và TraceId nếu test harness có thể lấy từ response/header hoặc log correlation an toàn. Đợi exporter batch và Jaeger Query cập nhật.

### 4.5. Phân tích trace trong Jaeger

Tìm service checkout-lab, operation POST /lab/slow-query hoặc scenario slow-query. Mở một trace và kiểm tra:

1. Root span bắt đầu/kết thúc ở thời điểm nào.
2. Database client span nằm trong root span hay không.
3. Database span có duration lớn bất thường không.
4. Có connection pool wait hoặc retry được instrument không.
5. Các child spans khác có chạy tuần tự sau query không.
6. Status/error attributes có cho thấy query thất bại hay timeout không.
7. Trace có bị cắt do sampling hoặc instrumentation thiếu không.

Nếu database span chiếm gần toàn bộ root duration, database operation là ứng viên chính. Nếu database span ngắn nhưng root span dài, tìm khoảng thời gian không được instrument, lock ở ứng dụng, thread scheduling hoặc một dependency khác.

### 4.6. Đọc duration đúng cách

Ví dụ:

| Span | Duration |
|---|---:|
| POST /lab/slow-query | 920 ms |
| checkout.database.lookup | 890 ms |
| SELECT products | 820 ms |
| checkout.map-result | 12 ms |

Database query chiếm phần lớn thời gian request. Nhưng không cộng tất cả span duration một cách máy móc: span lồng nhau có thể bao gồm thời gian của child span. Cộng root + child sẽ đếm trùng thời gian.

Nếu client span và server/database span biểu diễn cùng một operation ở hai phía, chúng có thể chồng lấp. Cần xác định span boundaries trước khi cộng.

### 4.7. Xác nhận nguyên nhân bằng dữ liệu bổ sung

Trace cho thấy operation chậm, nhưng chưa luôn chứng minh nguyên nhân gốc. Đối chiếu:

- Query plan.
- Index usage.
- Database wait events.
- Connection pool saturation.
- Lock waits.
- Database CPU/I/O.
- Network latency.
- Retry/timeout logs.

Sau đó chạy lại baseline để xác nhận cải thiện. Không kết luận “thiếu index” chỉ vì span database dài; delay có thể do lock, pool wait, server overload hoặc network.

## 5. Tình huống B: tái hiện lời gọi lặp/N+1

N+1 xảy ra khi ứng dụng tải một danh sách bằng một query, sau đó gọi thêm một query hoặc HTTP request cho từng phần tử. Với N phần tử, tổng số lời gọi có thể là 1 + N. Mỗi lời gọi riêng lẻ có thể nhanh, nhưng chi phí lặp lại làm tăng tổng latency và tải dependency.

### 5.1. Workload mẫu

Giả sử endpoint lấy một đơn hàng và danh sách 10 sản phẩm:

1. Query danh sách line items.
2. Với mỗi item, gọi product service để lấy tên/metadata.
3. Với mỗi item, gọi inventory service để lấy tồn kho.
4. Ghép kết quả và trả response.

Nếu mỗi item tạo một lời gọi HTTP riêng, trace có nhiều client spans tương tự nhau.

~~~mermaid
flowchart TD
    A["GET /lab/repeated-calls"] --> B["Load 10 line items"]
    B --> C1["GET product/1"]
    B --> C2["GET product/2"]
    B --> C3["GET product/3"]
    B --> CN["... product/N"]
    C1 --> D["Assemble response"]
    C2 --> D
    C3 --> D
    CN --> D
~~~

### 5.2. Code minh họa N+1

~~~java
public List<ProductView> loadProductsOneByOne(List<Long> productIds) {
    List<ProductView> result = new ArrayList<>();

    for (Long productId : productIds) {
        ProductView product = productClient.getProduct(productId);
        result.add(product);
    }

    return result;
}
~~~

Nếu có 10 product IDs, method tạo 10 lời gọi. Với HTTP client instrumentation, mỗi lời gọi có thể xuất hiện thành một client span. Nếu service đích cũng được instrument, mỗi client span có thể liên kết với server span tương ứng.

### 5.3. Tạo test có số lượng xác định

Dùng 5, 10 và 20 items trong các lượt test riêng. Ghi:

- Số item.
- Số client spans.
- Số server spans nếu downstream có instrumentation.
- Tổng root duration.
- Tổng thời gian dependency spans.
- Số request thực tế theo access log/metrics.
- Error rate và retry count.

Giữ response size và dữ liệu ổn định để so sánh công bằng. Không dùng production dependency; dùng mock server hoặc service staging có giới hạn tải.

### 5.4. Tìm dấu hiệu N+1 trong Jaeger

Trong trace, tìm nhiều spans có cùng operation name và cùng peer/service, khác nhau chủ yếu ở thời điểm hoặc attribute không nhạy cảm. Một số dấu hiệu:

- Nhiều request GET giống nhau trong cùng root trace.
- Số client spans tăng gần tuyến tính theo số items.
- Các calls chạy tuần tự nên root duration tăng theo tổng latency từng call.
- Cùng một dependency được gọi lặp với key khác nhau.
- Nhiều database SELECT tương tự cho từng row.

Dùng service.name, span name, peer.service và operation attributes để nhóm. Tránh dùng product ID thực làm span name hoặc metric label.

### 5.5. Phân biệt lặp cần thiết và N+1

Nhiều lời gọi không tự động là lỗi. Có thể một request cần nhiều dependency calls khác nhau. N+1 là mẫu lặp có thể thay thế bằng batch/fetch/join/cache hoặc endpoint bulk.

Kiểm tra logic nghiệp vụ và request count. Một trace đơn lẻ cho thấy nhiều spans nhưng không đủ để kết luận N+1 nếu không biết số item và hành vi mong đợi.

### 5.6. Khắc phục bằng batch API

Thay vì gọi từng sản phẩm, gọi một endpoint bulk:

~~~java
public List<ProductView> loadProductsInBatch(List<Long> productIds) {
    return productClient.getProducts(productIds);
}
~~~

Hoặc dùng database query lấy toàn bộ dữ liệu cần thiết bằng một truy vấn phù hợp. Sau thay đổi, kỳ vọng số dependency spans giảm đáng kể, nhưng response semantics và consistency phải được giữ đúng.

### 5.7. So sánh trước và sau

| Chỉ số | N+1 | Batch |
|---|---:|---:|
| Số product items | 10 | 10 |
| Số HTTP client calls | 10 | 1 |
| Số client spans | Khoảng 10 | Khoảng 1 |
| Root duration | Phụ thuộc tổng/overlap calls | Thường thấp hơn |
| Dependency request rate | Cao hơn | Thấp hơn |
| Payload mỗi request | Nhỏ | Lớn hơn |

Đây là kết quả kỳ vọng minh họa, không phải số đo cam kết. Batch có thể tăng payload size hoặc thời gian xử lý một request; cần đo thực tế.

## 6. Tình huống C: tái hiện tác vụ chạy song song

Một request có thể khởi chạy nhiều tác vụ độc lập, ví dụ kiểm tra inventory, lấy khuyến mãi và tải thông tin vận chuyển. Các tác vụ có thể chạy đồng thời bằng thread pool, CompletableFuture hoặc reactive runtime.

Điều cần quan sát là thời gian thực của request và quan hệ giữa các spans. Khi chạy song song, tổng duration của các child spans có thể lớn hơn duration của root span vì các khoảng thời gian chồng lấp.

### 6.1. Sơ đồ thời gian

Giả sử request chạy hai tác vụ song song:

~~~text
Request root:       |---------------------- 500 ms ----------------------|
Catalog task:       |------------------ 380 ms ----------------|
Inventory task:    |--------------------- 430 ms -------------------|
Finalize:                                                   |-- 50 ms --|
~~~

Root duration gần bằng thời gian chờ nhánh lâu nhất cộng các bước tuần tự, không bằng 380 + 430 + 50 nếu hai nhánh đầu chạy song song.

### 6.2. Code CompletableFuture

~~~java
public CheckoutEnrichment enrichInParallel(Order order) {
    CompletableFuture<CatalogData> catalogFuture =
        CompletableFuture.supplyAsync(
            () -> catalogClient.lookup(order.productIds()),
            executor
        );

    CompletableFuture<InventoryData> inventoryFuture =
        CompletableFuture.supplyAsync(
            () -> inventoryClient.check(order.productIds()),
            executor
        );

    CatalogData catalog = catalogFuture.join();
    InventoryData inventory = inventoryFuture.join();

    return new CheckoutEnrichment(catalog, inventory);
}
~~~

Đây là code minh họa luồng song song. Cần bảo đảm OpenTelemetry context được truyền qua executor. Framework hoặc instrumentation có thể tự propagate context; nếu dùng executor tùy chỉnh, kiểm tra wrapper/context propagation theo SDK đang dùng.

### 6.3. Context propagation qua executor

Nếu context không được truyền, span trong tác vụ async có thể không có parent phù hợp. Cách tổng quát là capture context trước khi submit và activate context trong worker:

~~~java
Context parentContext = Context.current();

CompletableFuture<CatalogData> catalogFuture =
    CompletableFuture.supplyAsync(
        () -> {
            try (Scope scope = parentContext.makeCurrent()) {
                Span span = tracer.spanBuilder("catalog.lookup").startSpan();
                try (Scope childScope = span.makeCurrent()) {
                    return catalogClient.lookup(order.productIds());
                } catch (RuntimeException error) {
                    span.setStatus(StatusCode.ERROR, "Catalog lookup failed");
                    throw error;
                } finally {
                    span.end();
                }
            }
        },
        executor
    );
~~~

Đoạn code thể hiện nguyên tắc activate context trong worker. Trong ứng dụng thực tế, nên dùng instrumentation/wrapper executor phù hợp để tránh lặp code và bảo đảm context được đóng đúng. Không dùng một Context tĩnh dùng chung cho nhiều request.

### 6.4. Đọc trace song song trong Jaeger

Kiểm tra:

1. Hai child spans có cùng TraceId với root không?
2. Parent span có đúng là operation khởi chạy nhánh không?
3. Start/end times của hai nhánh có overlap không?
4. Root span có chờ cả hai futures hoàn thành không?
5. Nhánh nào kết thúc muộn hơn và giữ critical path?
6. Có thread pool queue delay hoặc worker starvation không?
7. Có một nhánh retry hoặc timeout làm root chờ lâu không?

Nếu các spans async xuất hiện như hai trace riêng, kiểm tra context propagation trước khi kết luận dependency bị tách trace.

### 6.5. Không cộng duration của các nhánh song song

Giả sử:

| Span | Duration |
|---|---:|
| Root request | 500 ms |
| Catalog task | 380 ms |
| Inventory task | 430 ms |
| Finalize | 50 ms |

Hai child spans đầu có thể overlap 350 ms. Tổng duration 380 + 430 + 50 = 860 ms không phải wall-clock latency của request. Critical path gần bằng nhánh dài nhất cộng phần tuần tự sau khi join, cùng các khoảng chờ khác.

Waterfall giúp nhận diện overlap. Tuy nhiên, để tính critical path chính xác cần biết quan hệ dependency thực tế và các khoảng chờ không được instrument. Đừng coi span duration lớn nhất luôn là critical path nếu operation đó không chặn completion của root.

## 7. Tạo một endpoint tổng hợp cho ba kịch bản

Có thể cung cấp endpoint test riêng cho từng scenario hoặc một endpoint chọn scenario bằng query parameter được giới hạn. Ví dụ:

~~~java
@GetMapping("/lab/checkout")
public CheckoutResponse checkout(
    @RequestParam String scenario,
    @RequestParam(defaultValue = "5") int items
) {
    return switch (scenario) {
        case "slow-query" -> service.runSlowQuery();
        case "repeated-call" -> service.runRepeatedCalls(items);
        case "parallel" -> service.runParallelTasks();
        default -> throw new IllegalArgumentException("Unsupported lab scenario");
    };
}
~~~

Trong môi trường thật, validate scenario và giới hạn items. Không để người gọi tùy ý chọn delay, số lượng query hoặc concurrency không giới hạn. Endpoint này chỉ nên được bật trong profile lab/test hoặc staging.

### 7.1. Attributes cho từng scenario

Có thể thêm các attributes ít cardinality:

| Attribute | Giá trị ví dụ | Mục đích |
|---|---|---|
| lab.scenario | slow-query | Lọc trace theo tình huống |
| lab.item_count | 10 | Đo quy mô workload |
| checkout.outcome | success/error | Phân loại kết quả |
| dependency.kind | database/http | Nhóm loại dependency |
| async.mode | parallel | Nhận diện execution mode |
| lab.version | v1 | So sánh các lần chạy |

Chỉ thêm attributes phục vụ bài tập. Tránh ghi order payload, customer data hoặc ID thực.

## 8. Chạy workload có kiểm soát

### 8.1. Chạy từng scenario riêng

Ví dụ:

~~~bash
curl -sS "http://localhost:8080/lab/checkout?scenario=slow-query"
curl -sS "http://localhost:8080/lab/checkout?scenario=repeated-call&items=10"
curl -sS "http://localhost:8080/lab/checkout?scenario=parallel"
~~~

Mỗi request tạo một trace. Lưu TraceId nếu hệ thống test có thể trả ID qua response header hoặc log correlation. Không dùng ID nghiệp vụ nhạy cảm làm correlation field.

### 8.2. Lặp lại để có baseline

Chạy mỗi scenario nhiều lần với số lượng nhỏ và ổn định. Ghi median, p95 và phân bố duration thay vì chỉ nhìn một trace. Tránh chạy đồng thời tất cả scenario ngay từ đầu vì chúng có thể cạnh tranh CPU, database connections và thread pool, làm kết quả khó giải thích.

### 8.3. Tạo tải đồng thời sau khi đã có baseline

Sau khi hiểu behavior của từng scenario, chạy một workload concurrency thấp trong staging. Theo dõi:

- Request rate và error rate.
- Root span duration p50/p95.
- Database span duration.
- HTTP client span count/request.
- Thread pool active/queue/rejected.
- Connection pool active/pending.
- Receiver accepted/refused.
- Exporter sent/failed và queue.
- Jaeger storage write/query health.

Không tăng concurrency vượt capacity chỉ để tạo một biểu đồ đẹp. Đặt giới hạn thời gian và ngưỡng dừng cho test.

## 9. Tìm và so sánh trace trong Jaeger

### 9.1. Tìm theo service và operation

Trong Jaeger UI, chọn service checkout-lab, operation tương ứng và time range bao phủ workload. Nếu đã có TraceId, truy vấn trực tiếp theo ID để tránh nhầm các request khác.

Dùng attribute lab.scenario nếu Query API/UI hỗ trợ filter theo field đó. Tên field và khả năng tìm kiếm phụ thuộc storage backend, index mapping và Jaeger release.

### 9.2. So sánh ba waterfall

**Slow query:** một database span dài chiếm phần lớn root duration.

**Repeated calls:** nhiều client spans tương tự nhau, thường lặp theo số item; nếu tuần tự, chúng tạo thành chuỗi kéo dài root.

**Parallel tasks:** các child spans có thời gian overlap; root chờ nhánh chậm nhất trước khi tiếp tục.

Đọc từng span:

- Service và operation.
- Start time và duration.
- Parent/child relation.
- Span kind (SERVER, CLIENT, INTERNAL, PRODUCER, CONSUMER nếu có).
- Status và error attributes.
- Peer/service dependency.
- Events và links.
- Resource attributes.

Không dựa riêng vào màu sắc của UI; dùng TraceId, span tree và timestamps.

### 9.3. So sánh số liệu

Tạo bảng kết quả cho mỗi scenario:

| Scenario | Root p50 | Root p95 | Dependency spans/request | Ghi chú |
|---|---:|---:|---:|---|
| slow-query | Đo thực tế | Đo thực tế | Đếm từ trace | Database span chiếm bao nhiêu? |
| repeated-call | Đo thực tế | Đo thực tế | Tăng theo item count? | Có N+1 không? |
| parallel | Đo thực tế | Đo thực tế | Số nhánh song song | Root chờ nhánh nào? |

Không điền số giả định thành kết quả thực nghiệm. Ghi giá trị đo được cùng môi trường, version, sampling policy, dataset và thời điểm chạy.

## 10. Phân tích critical path

Critical path là chuỗi operation và khoảng chờ quyết định thời gian hoàn tất của request. Trong một request tuần tự, các span nối tiếp có thể đóng góp trực tiếp vào root latency. Trong một request song song, nhánh chậm nhất có thể quyết định thời điểm join hoàn tất.

### 10.1. Quy tắc đọc

- Span con lồng trong span cha không có nghĩa duration của chúng cộng thêm vào root.
- Hai sibling spans có thể overlap nếu chạy song song.
- Client span và server span của cùng một RPC có thể biểu diễn hai phía của cùng một hoạt động.
- Khoảng trống giữa spans có thể là code chưa instrument, queue wait hoặc scheduling delay.
- Một span dài không nhất thiết là nguyên nhân nếu nó không nằm trên đường dependency chặn response.
- Sampling có thể khiến một số trace hoặc span không được ghi, làm waterfall thiếu thông tin.

### 10.2. Ví dụ tuần tự và song song

Tuần tự:

~~~text
root  [---------------------------------------]
db       [----------]
http                 [-------------]
persist                            [------]
~~~

Song song:

~~~text
root  [---------------------------------------]
catalog   [-------------------]
inventory [----------------------]
finalize                         [------]
~~~

Ở ví dụ song song, finalize chỉ bắt đầu sau khi các future hoàn tất. Nhánh inventory dài hơn nên có thể giữ critical path, nhưng vẫn cần xác minh code thực tế có join cả hai nhánh và không có operation khác chặn request.

### 10.3. Xác định nơi tối ưu

- Nếu database span dài: xem query plan, index, locks, connection pool và I/O.
- Nếu nhiều HTTP calls lặp: cân nhắc batch endpoint, join, cache hoặc request coalescing.
- Nếu parallel task chậm: xem nhánh chậm nhất, downstream latency, thread pool và queue.
- Nếu root dài nhưng không có child span tương ứng: bổ sung instrumentation cho đoạn code chưa được quan sát.
- Nếu client span dài hơn server span đáng kể: kiểm tra network, proxy, queueing, connection setup và client-side wait.

## 11. Phân biệt lỗi instrumentation với lỗi hệ thống

Một trace không hoàn chỉnh không tự chứng minh service bị lỗi. Dùng các kiểm tra sau:

| Hiện tượng | Khả năng | Cách xác minh |
|---|---|---|
| Không thấy trace | SDK không export, sampling drop hoặc receiver không nhận | Kiểm tra SDK logs, sampling và receiver metrics |
| Root có nhưng thiếu DB span | DB client chưa instrument hoặc instrumentation bị tắt | Kiểm tra agent/SDK instrumentation và query path |
| Client span có, server span không có | Service đích chưa instrument hoặc context không propagate | Kiểm tra W3C traceparent và downstream SDK |
| Async spans thành trace riêng | Context không được truyền qua executor | Kiểm tra parent SpanContext/TraceId |
| Span xuất hiện thiếu attributes | Attribute limits, sanitizer hoặc instrumentation schema | Kiểm tra payload và processor |
| Trace bị cắt giữa chừng | Sampling, exporter failure hoặc process shutdown | Kiểm tra sampling và exporter/queue metrics |
| Duration bất thường | Clock skew, instrumentation boundary hoặc overlap | Kiểm tra timestamp, clock sync và span semantics |

### 11.1. Context propagation

Với HTTP, xác nhận traceparent được inject vào outbound request và extract ở service nhận. Với async task trong cùng process, xác nhận context hiện tại được capture và activate trong worker. Với messaging, xác nhận producer/consumer propagation theo instrumentation tương ứng.

Không tự tạo TraceId mới trong mỗi service nếu muốn giữ distributed trace. Cũng không copy một TraceId cố định cho nhiều request; điều đó phá vỡ khả năng phân biệt trace.

### 11.2. Sampling

Trong lab ban đầu, giữ sampling đủ cao hoặc always-on để dễ quan sát. Khi bật sampling ratio hoặc tail sampling, ghi policy vào kết quả. Nếu một trace không xuất hiện, kiểm tra sampling decision trước khi kết luận receiver/exporter làm mất dữ liệu.

### 11.3. Clock và timestamps

Các span ở nhiều pod có thể chịu ảnh hưởng clock skew. Đồng bộ thời gian node bằng cơ chế của cluster. Khi timestamps không hợp lý hoặc child dường như bắt đầu trước parent, kiểm tra clock sync và propagation trước khi diễn giải waterfall.

## 12. Theo dõi pipeline Jaeger v2 trong lúc lab

Trong khi chạy workload, theo dõi các ranh giới:

- Receiver accepted/refused spans.
- Processor accepted/dropped/refused nếu component phát metrics.
- Exporter sent/send_failed/enqueue_failed.
- Exporter queue size/capacity.
- Process memory/CPU/restarts.
- Storage write latency/errors.
- Query latency/errors.

Tên metric cụ thể phụ thuộc Jaeger v2 release và Collector distribution. Xác nhận internal telemetry endpoint và metric names thực tế trước khi viết dashboard. Receiver accepted không phải bằng chứng storage đã ghi; exporter sent cũng chỉ phản ánh đích exporter trực tiếp.

Nếu lab chạy với sampling always-on và không có processor filter, số span dự kiến ở các chặng có thể dễ đối chiếu hơn. Tuy nhiên, batching, retries, queue và nhiều exporter vẫn làm metric không tăng đồng thời. Chờ đủ scrape/export interval và so sánh cùng pipeline, cùng đơn vị.

## 13. Bài thực hành tổng hợp theo từng vòng

### Vòng 1: Baseline

1. Khởi động ứng dụng và xác nhận OTLP connection.
2. Gửi một request checkout bình thường.
3. Tìm trace trong Jaeger.
4. Ghi root duration, số spans và service dependencies.
5. Xác nhận parent/child và TraceId.

Kết quả mong đợi: có một trace hoàn chỉnh với root server span và các dependency spans được instrument.

### Vòng 2: Slow query

1. Chạy endpoint slow-query trong development database.
2. Gửi 5 request riêng.
3. Tìm từng trace bằng scenario attribute hoặc operation.
4. Đo database span duration và root duration.
5. Đối chiếu query plan/DB metrics.
6. Tắt delay và chạy lại baseline.

Kết quả mong đợi: database span tăng rõ rệt trong scenario chậm và giảm khi bỏ delay. Không dùng kết quả này để kết luận mọi query chậm đều do database execution.

### Vòng 3: Repeated calls

1. Gọi endpoint với 5 items.
2. Đếm HTTP client spans.
3. Lặp với 10 và 20 items.
4. So sánh số calls và root duration.
5. Thay implementation bằng batch call.
6. Chạy lại cùng dataset và so sánh.

Kết quả mong đợi: số calls trong phiên bản lặp tăng theo item count; batch giảm số calls. Nếu duration không giảm, xem payload, server processing và network.

### Vòng 4: Parallel tasks

1. Chạy endpoint parallel.
2. Xác nhận các child spans cùng TraceId.
3. Xác nhận hai nhánh overlap trên waterfall.
4. Ghi duration từng nhánh và root.
5. Cố ý làm một nhánh chậm trong staging.
6. Quan sát root latency thay đổi theo nhánh chậm.
7. Khôi phục latency bình thường.

Kết quả mong đợi: root chờ nhánh cần thiết hoàn tất; tổng duration các child có thể lớn hơn root do overlap.

### Vòng 5: Context propagation fault

1. Tắt context propagation cho executor trong một test branch riêng.
2. Chạy parallel scenario.
3. Quan sát spans có thể tách thành trace riêng hoặc mất parent.
4. Bật lại context propagation.
5. Chạy lại và xác nhận cùng TraceId/parent relationship.

Chỉ thực hiện trong test branch. Không đưa cấu hình cố ý phá propagation vào deployment production.

### Vòng 6: Pipeline failure observation

Trong staging, tạm thời làm receiver hoặc exporter không khả dụng theo một kịch bản kiểm thử có giới hạn. Quan sát accepted/refused, send_failed, queue và pod events. Khôi phục endpoint và xác nhận backlog drain, trace canary có thể truy vấn.

Không fault-inject production chỉ để hoàn thành bài tập. Ghi rõ metric và log chứng minh chặng nào gặp lỗi.

## 14. Mẫu báo cáo kết quả

Dùng mẫu sau để ghi kết quả lab:

~~~text
Environment:
- Jaeger version:
- OpenTelemetry SDK/agent version:
- Collector version (if separate):
- Storage backend:
- OTLP protocol/endpoint:
- Sampling policy:
- Application build:

Scenario:
- slow-query / repeated-call / parallel

Workload:
- Request count:
- Item count:
- Concurrency:
- Test duration:

Trace evidence:
- TraceId:
- Root operation:
- Root duration:
- Child span count:
- Longest dependency span:
- Overlapping spans:
- Missing spans or context issues:

Pipeline evidence:
- Receiver accepted/refused:
- Processor outcomes:
- Exporter sent/failed:
- Queue high-water mark:
- Storage/query result:

Finding:
- Observed bottleneck:
- Evidence:
- Proposed change:
- Expected trade-off:

Retest:
- Before:
- After:
- Regression checks:
~~~

Không ghi credential, raw request payload hoặc dữ liệu cá nhân vào báo cáo. Có thể dùng TraceId test nếu policy cho phép và báo cáo được lưu trong hệ thống nội bộ có kiểm soát truy cập.

## 15. Câu hỏi phân tích sau lab

1. Vì sao database span dài không luôn chứng minh database engine đang thực thi query chậm?
2. Nếu root duration là 500 ms và hai child spans chạy song song lần lượt 380 ms và 430 ms, vì sao tổng child duration lớn hơn root?
3. Làm sao phân biệt N+1 với một request hợp lệ có nhiều dependency calls?
4. Khi chỉ có client span mà không có server span, cần kiểm tra những lớp nào?
5. Vì sao async span có thể xuất hiện như trace riêng dù code chạy trong cùng request?
6. Sampling always-on có ích gì khi thiết lập baseline lab?
7. Receiver accepted tăng nhưng Jaeger Query không tìm thấy trace có thể do những nguyên nhân nào?
8. Cần metrics nào để xác định exporter queue đang nghẽn?
9. Vì sao không nên đưa raw URL, user ID hoặc SQL literal vào span name/attributes?
10. Sau khi thay N+1 bằng batch, cần kiểm tra những trade-off nào ngoài latency?

## 16. Nguyên tắc thực hành an toàn và có thể lặp lại

- Chạy query tạo delay và fault injection trong database/service test.
- Giới hạn request count, item count, concurrency và thời gian test.
- Dùng dữ liệu synthetic, không đưa credential hoặc PII vào span.
- Dùng route template và operation name ổn định.
- Đặt sampling policy rõ ràng và ghi lại trong kết quả.
- Xác nhận OTLP receiver, exporter và storage trước khi phân tích.
- Không cộng duration của span lồng nhau hoặc span song song một cách máy móc.
- Dùng TraceId để đối chiếu một request xuyên service.
- Xác minh context propagation qua HTTP, executor và messaging.
- Kết hợp trace với database metrics, application metrics và logs.
- Thực hiện thay đổi tối ưu từng bước và chạy lại workload giống nhau.
- Ghi baseline, p50/p95, số calls và kết quả sau thay đổi.
- Không coi một trace duy nhất là bằng chứng cho toàn bộ hệ thống.
- Khôi phục cấu hình và dữ liệu test sau khi hoàn thành.

## 17. Checklist hoàn thành

- [ ] Jaeger v2 nhận OTLP và truy vấn được trace canary.
- [ ] Ứng dụng có root server span và service/resource attributes phù hợp.
- [ ] Database client spans xuất hiện và có thể xác định operation.
- [ ] Tái hiện được query chậm trong môi trường test.
- [ ] Xác định được database span đóng góp vào root latency.
- [ ] Tái hiện được repeated calls/N+1 theo item count.
- [ ] Đếm được client spans và so sánh trước/sau batch.
- [ ] Tái hiện được hai tác vụ chạy song song.
- [ ] Xác nhận async spans cùng TraceId và parent relationship.
- [ ] Đọc được overlap trên Jaeger waterfall.
- [ ] Phân biệt wall-clock duration với tổng child span duration.
- [ ] Xác định critical path và nhánh chậm nhất.
- [ ] Kiểm tra sampling, receiver/exporter và storage khi trace thiếu.
- [ ] Có kết quả baseline và retest.
- [ ] Đã khôi phục cấu hình test và không còn workload/fault injection chạy.

## Tài liệu tham khảo

- [Jaeger documentation](https://www.jaegertracing.io/docs/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry — Trace API and SDK](https://opentelemetry.io/docs/specs/otel/trace/)
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry — Java instrumentation](https://opentelemetry.io/docs/languages/java/)
- [OpenTelemetry Protocol — OTLP](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry — Trace semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/)
- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [PostgreSQL — pg_sleep](https://www.postgresql.org/docs/current/functions-datetime.html)
