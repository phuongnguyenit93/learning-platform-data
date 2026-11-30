# API bất đồng bộ, CompletableFuture và quản lý timeout

Elasticsearch Java API Client cung cấp hai cách gọi API: đồng bộ qua `ElasticsearchClient` và bất đồng bộ qua `ElasticsearchAsyncClient`. Các method của async client trả về `CompletableFuture`, cho phép ứng dụng tiếp tục xử lý công việc khác trong khi HTTP request đang được gửi và chờ Elasticsearch phản hồi.

Dùng API bất đồng bộ giúp tăng khả năng phục vụ nhiều request đồng thời khi ứng dụng có I/O-bound workload. Tuy nhiên, nó không làm Elasticsearch xử lý một truy vấn nhanh hơn và cũng không cho phép gửi vô hạn request cùng lúc. Ứng dụng vẫn cần giới hạn concurrency, xử lý lỗi của future, quản lý vòng đời transport và đặt timeout ở đúng tầng.

Bài này thuộc chương **Java API Client** của module DATABASE_ENGINE_SEARCH_ELASTICSEARCH. Nội dung tập trung vào cách dùng `CompletableFuture`, kết hợp nhiều thao tác, kiểm soát backpressure, phân biệt timeout và xử lý request hết hạn hoặc bị hủy.

## 1. Phân biệt client đồng bộ và bất đồng bộ

Cả hai client dùng chung request/response model và cùng có thể dùng một `ElasticsearchTransport`:

| Client | Cách gọi | Kết quả | Khi phù hợp |
|---|---|---|---|
| `ElasticsearchClient` | Gọi method và chờ response | Trả response trực tiếp hoặc ném exception | CLI, batch nhỏ, tác vụ đơn giản hoặc luồng đã dành riêng cho blocking I/O |
| `ElasticsearchAsyncClient` | Gọi method rồi tiếp tục xử lý | Trả `CompletableFuture<T>` | Web server, ứng dụng có nhiều I/O đồng thời, pipeline xử lý bất đồng bộ |

Ví dụ đồng bộ:

~~~java
ElasticsearchClient client = new ElasticsearchClient(transport);

ExistsResponse response = client.exists(e -> e
    .index("products")
    .id("bk-1")
);

if (response.value()) {
    System.out.println("Product exists");
}
~~~

Ví dụ bất đồng bộ:

~~~java
ElasticsearchAsyncClient asyncClient =
    new ElasticsearchAsyncClient(transport);

CompletableFuture<ExistsResponse> future =
    asyncClient.exists(e -> e
        .index("products")
        .id("bk-1")
    );

future.whenComplete((response, error) -> {
    if (error != null) {
        System.err.println("Request failed: " + error.getMessage());
    } else {
        System.out.println("Exists: " + response.value());
    }
});
~~~

Lời gọi async trả về ngay sau khi gửi yêu cầu vào transport. Kết quả sẽ được đưa vào future khi response được nhận và giải mã. Không cần tạo thread riêng cho từng request; transport quản lý việc gửi và nhận HTTP bất đồng bộ.

### Async client không phải Async Search API

Hai khái niệm có tên gần giống nhưng giải quyết vấn đề khác nhau:

- **ElasticsearchAsyncClient:** client-side asynchronous API. Một lời gọi search thông thường vẫn chạy endpoint Search API; Java nhận kết quả qua CompletableFuture.
- **Elasticsearch Async Search API:** server-side API dùng để submit một search có thể chạy lâu, lưu trạng thái/kết quả trung gian và truy vấn lại bằng search ID.

Dùng async client khi muốn không block thread ứng dụng trong lúc chờ response. Dùng Async Search API khi cần quản lý một truy vấn dài ở phía Elasticsearch, đọc kết quả trung gian hoặc lấy kết quả sau bằng ID.

## 2. Tạo ElasticsearchAsyncClient và dùng chung transport

Async client được tạo từ cùng transport với synchronous client:

~~~java
ElasticsearchClient syncClient =
    new ElasticsearchClient(transport);

ElasticsearchAsyncClient asyncClient =
    new ElasticsearchAsyncClient(transport);
~~~

Có thể dùng cả hai trong cùng ứng dụng. Ví dụ, một thao tác quản trị ít xảy ra dùng client đồng bộ trong worker thread, trong khi request phục vụ web dùng async client.

Transport quản lý HTTP connection pool, TLS, node selection, retry ở tầng transport và tài nguyên I/O. Hãy tạo transport ở application lifecycle, dùng lại trong suốt thời gian ứng dụng chạy và đóng khi ứng dụng dừng.

Ví dụ cấu hình REST 5 Client với timeout mặc định:

~~~java
import co.elastic.clients.elasticsearch.ElasticsearchAsyncClient;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest5_client.Rest5ClientTransport;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.rest5_client.low_level.Rest5Client;
import org.apache.hc.core5.http.HttpHost;
import org.apache.hc.core5.util.Timeout;

Rest5Client restClient = Rest5Client.builder(
        new HttpHost("https", "es.example.net", 9200)
    )
    .setConnectionConfigCallback(c -> c
        .setConnectTimeout(Timeout.ofSeconds(5))
        .setSocketTimeout(Timeout.ofSeconds(30))
    )
    .setRequestConfigCallback(r -> r
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(45))
    )
    .build();

ElasticsearchTransport transport =
    new Rest5ClientTransport(restClient, new JacksonJsonpMapper());

ElasticsearchAsyncClient asyncClient =
    new ElasticsearchAsyncClient(transport);
~~~

Đây là ví dụ về cấu hình transport. Trong môi trường có TLS, hãy cấu hình CA trust và authentication theo cơ chế bảo mật của cluster; không tắt xác minh certificate để bỏ qua lỗi kết nối.

Nếu synchronous và asynchronous client chia sẻ một transport, đừng đóng transport trong khi client còn lại đang xử lý request. Quản lý việc đóng tại một nơi duy nhất khi application shutdown và chờ các request đang chạy hoàn tất hoặc được hủy theo chính sách của ứng dụng.

## 3. CompletableFuture và các thao tác cơ bản

`CompletableFuture<T>` biểu diễn một kết quả có thể hoàn tất trong tương lai. Nó có ba trạng thái quan trọng:

- **Chưa hoàn tất:** request đang chạy hoặc đang chờ response.
- **Hoàn tất bình thường:** có response kiểu `T`.
- **Hoàn tất bất thường:** request thất bại, bị hủy hoặc bị timeout.

Không cần gọi `get()` hoặc `join()` ngay sau khi tạo future. Nếu gọi ngay, thread hiện tại sẽ block và mất lợi ích của asynchronous API.

### Xử lý kết quả bằng whenComplete

`whenComplete` chạy callback khi future hoàn tất, dù thành công hay thất bại. Nó phù hợp cho logging, metrics và giải phóng tài nguyên:

~~~java
CompletableFuture<IndexResponse> future = asyncClient.index(i -> i
    .index("products")
    .id("bk-1")
    .document(product)
);

future.whenComplete((response, error) -> {
    if (error != null) {
        logger.error("Could not index product", error);
        return;
    }

    logger.info("Indexed product with version {}", response.version());
});
~~~

Callback phải xử lý cả hai nhánh. Nếu chỉ xử lý response thành công, lỗi bất đồng bộ có thể bị bỏ qua vì không có exception nào được ném ngay tại dòng gọi method.

### Chuyển đổi kết quả bằng thenApply

`thenApply` nhận kết quả của future và chuyển thành giá trị khác:

~~~java
CompletableFuture<String> productName =
    asyncClient.get(g -> g
            .index("products")
            .id("bk-1"),
        Product.class
    )
    .thenApply(response -> {
        if (!response.found() || response.source() == null) {
            return "unknown";
        }
        return response.source().name();
    });
~~~

`thenApply` không cần gọi Elasticsearch lần nữa. Nó chỉ chuyển đổi response đã nhận. Nếu callback thực hiện phép tính CPU nặng, dùng biến thể `thenApplyAsync` với executor riêng để không chiếm thread hoàn tất I/O.

### Nối thao tác bất đồng bộ bằng thenCompose

Nếu bước tiếp theo phụ thuộc vào kết quả của bước trước và bản thân nó cũng trả về future, dùng `thenCompose`. Cách này tránh tạo cấu trúc `CompletableFuture<CompletableFuture<T>>`:

~~~java
CompletableFuture<String> productDescription =
    asyncClient.get(g -> g
            .index("products")
            .id("bk-1"),
        Product.class
    )
    .thenCompose(response -> {
        if (!response.found() || response.source() == null) {
            return CompletableFuture.completedFuture("Product not found");
        }

        String name = response.source().name();

        return asyncClient.exists(e -> e
                .index("product-details")
                .id("bk-1")
            )
            .thenApply(exists -> exists.value()
                ? name + " has detail"
                : name + " has no detail"
            );
    });
~~~

Ở ví dụ này, request thứ hai chỉ được gửi sau khi request đầu tiên có kết quả. Nếu hai thao tác không phụ thuộc nhau, có thể gửi song song thay vì nối tuần tự.

### Xử lý lỗi bằng exceptionally và handle

`exceptionally` chuyển một future thất bại thành một kết quả thay thế:

~~~java
CompletableFuture<Product> productFuture =
    asyncClient.get(g -> g
            .index("products")
            .id("bk-1"),
        Product.class
    )
    .thenApply(response -> response.source())
    .exceptionally(error -> {
        logger.warn("Could not load product", error);
        return null;
    });
~~~

Chỉ dùng giá trị fallback khi nghiệp vụ chấp nhận. Với thao tác ghi, trả về null sau lỗi có thể khiến tầng gọi nhầm rằng dữ liệu đã được ghi thành công. Hãy biểu diễn kết quả rõ ràng hơn bằng kiểu kết quả riêng hoặc tiếp tục truyền lỗi.

`handle` nhận cả kết quả và exception, nên có thể chuẩn hóa hai nhánh:

~~~java
CompletableFuture<OperationResult> resultFuture =
    asyncClient.index(i -> i
            .index("products")
            .id(product.sku())
            .document(product)
        )
        .handle((response, error) -> {
            if (error != null) {
                return OperationResult.failed(error);
            }
            return OperationResult.success(response.id());
        });
~~~

`OperationResult` trong ví dụ là kiểu dữ liệu do ứng dụng định nghĩa. Ưu điểm của cách này là tầng gọi luôn nhận một kiểu kết quả thống nhất, nhưng cần giữ lại thông tin lỗi để log và retry đúng cách.

## 4. Kết hợp nhiều request song song

Khi các request độc lập, gửi chúng đồng thời giúp giảm thời gian chờ tổng thể.

Ví dụ kiểm tra nhiều document:

~~~java
List<String> ids = Arrays.asList("bk-1", "bk-2", "bk-3");

List<CompletableFuture<ExistsResponse>> futures = ids.stream()
    .map(id -> asyncClient.exists(e -> e
        .index("products")
        .id(id)
    ))
    .collect(Collectors.toList());

CompletableFuture<Void> allDone =
    CompletableFuture.allOf(
        futures.toArray(new CompletableFuture<?>[0])
    );

CompletableFuture<List<Boolean>> results = allDone.thenApply(ignored ->
    futures.stream()
        .map(CompletableFuture::join)
        .map(ExistsResponse::value)
        .collect(Collectors.toList())
);
~~~

`CompletableFuture.allOf` hoàn tất khi toàn bộ future đầu vào hoàn tất. Nó trả về `CompletableFuture<Void>`, không tự tổng hợp các response. Sau khi tất cả thành công, có thể đọc từng future để tạo danh sách kết quả.

Nếu một future thất bại, future `allDone` cũng hoàn tất bất thường và callback `thenApply` phía sau không chạy. Nếu cần thu thập kết quả từng request kể cả khi một vài request lỗi, hãy chuyển từng future thành một kiểu kết quả thành công/thất bại bằng `handle` trước khi gọi `allOf`.

Không gửi hàng trăm nghìn future cùng lúc chỉ vì API không block. Mỗi request vẫn chiếm connection, bộ nhớ, slot xử lý và tài nguyên Elasticsearch. Giới hạn số request đang bay bằng semaphore, bounded queue hoặc cơ chế concurrency của framework. Khi producer đạt giới hạn, hãy chờ hoặc giảm tốc độ đọc dữ liệu đầu vào.

### Khi ingest nhiều document

Với lượng document lớn, Bulk API thường hiệu quả hơn gửi một request riêng cho từng document. Có thể gửi nhiều Bulk request bất đồng bộ, nhưng vẫn phải giới hạn:

- Số Bulk request đồng thời.
- Số document và byte trong mỗi batch.
- Số batch đang chờ response.
- Dung lượng queue giữ dữ liệu cần retry.
- Số lần retry và thời gian backoff.

Bulk response có thể chứa item thành công và item thất bại trong cùng một HTTP response. Kiểm tra trường `errors` và từng item, sau đó retry riêng các item có thể retry. Không retry toàn batch nếu một số item đã thành công.

## 5. Giới hạn concurrency và backpressure

Async không đồng nghĩa với unlimited concurrency. Nếu ứng dụng tạo future nhanh hơn tốc độ Elasticsearch xử lý, queue phía client hoặc server có thể tăng, dẫn đến:

- Chờ lấy connection từ pool lâu hơn.
- Tăng bộ nhớ giữ request/response chưa hoàn tất.
- Tăng latency và timeout.
- HTTP 429 do thread pool hoặc indexing pressure bị quá tải.
- Retry dồn dập làm tăng tải thêm.

Một cách đơn giản là dùng semaphore để giới hạn số request đồng thời. Ví dụ dưới đây giả định producer chạy trên một worker thread dành riêng, không phải event-loop thread:

~~~java
Semaphore permits = new Semaphore(32);

for (Product product : products) {
    try {
        permits.acquire();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        break;
    }

    try {
        asyncClient.index(i -> i
                .index("products")
                .id(product.sku())
                .document(product)
            )
            .whenComplete((response, error) -> {
                try {
                    if (error != null) {
                        logger.error("Index failed: {}", product.sku(), error);
                    } else {
                        logger.debug("Indexed: {}", response.id());
                    }
                } finally {
                    permits.release();
                }
            });
    } catch (RuntimeException e) {
        permits.release();
        throw e;
    }
}
~~~

`acquire()` block producer cho đến khi có slot. Không chạy đoạn producer này trên event-loop thread của WebFlux hoặc thread xử lý callback I/O. Với reactive pipeline, dùng backpressure/cơ chế giới hạn concurrency của framework để không block event loop.

Semaphore chỉ là một ví dụ. Trong production, nên có queue hữu hạn, timeout chờ slot và chính sách khi queue đầy. Nếu không thể nhận thêm công việc, ứng dụng phải trì hoãn, trả lỗi quá tải hoặc ghi vào durable queue; không giữ dữ liệu vô hạn trong heap.

## 6. Phân biệt các loại timeout

Một request Elasticsearch có nhiều giai đoạn: chờ connection, thiết lập kết nối, gửi request, Elasticsearch xử lý, nhận response và hoàn tất callback. Mỗi timeout kiểm soát một giai đoạn khác nhau.

| Timeout | Tầng | Ý nghĩa |
|---|---|---|
| Connection request timeout | HTTP connection pool | Thời gian tối đa chờ mượn connection từ pool |
| Connect timeout | TCP/TLS | Thời gian thiết lập kết nối, bao gồm TLS handshake |
| Socket timeout | HTTP connection | Thời gian tối đa chờ I/O trên socket đã thiết lập |
| Response timeout | HTTP request | Khoảng thời gian tối đa chờ dữ liệu response |
| Application deadline | Java application | Thời gian tối đa mà caller sẵn sàng chờ kết quả |
| Server-side API timeout | Elasticsearch API | Giới hạn thời gian xử lý hoặc chờ theo semantics của endpoint |

Không có một timeout duy nhất thay thế tất cả các giới hạn này. Ví dụ, connect timeout 5 giây không giúp ích nếu request đã kết nối nhưng search chạy 90 giây; application deadline 2 giây cũng không thay thế response timeout ở transport.

## 7. Cấu hình timeout ở REST 5 Client

Với REST 5 Client, timeout được cấu hình khi tạo client:

~~~java
Rest5Client restClient = Rest5Client.builder(
        new HttpHost("https", "es.example.net", 9200)
    )
    .setConnectionConfigCallback(c -> c
        .setConnectTimeout(Timeout.ofSeconds(5))
        .setSocketTimeout(Timeout.ofSeconds(30))
    )
    .setRequestConfigCallback(r -> r
        .setConnectionRequestTimeout(Timeout.ofSeconds(2))
        .setResponseTimeout(Timeout.ofSeconds(45))
    )
    .build();
~~~

Ý nghĩa của các giá trị minh họa:

- Chờ tối đa 2 giây để lấy connection từ pool.
- Chờ tối đa 5 giây để kết nối TCP/TLS.
- Giới hạn thời gian chờ I/O trên socket ở 30 giây.
- Giới hạn thời gian chờ response ở 45 giây.

Các giá trị này chỉ là ví dụ. Hãy đặt theo latency budget, network, kích thước response, loại query và timeout của gateway phía trước. Một search aggregation lớn có thể cần response timeout dài hơn một thao tác kiểm tra tồn tại document.

### Timeout riêng cho một request

REST 5 transport cho phép truyền RequestConfig riêng thông qua RequestOptions/Rest5ClientOptions. Ví dụ tăng response timeout cho một search báo cáo:

~~~java
RequestConfig requestConfig = RequestConfig.custom()
    .setResponseTimeout(Timeout.ofSeconds(90))
    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
    .build();

Rest5ClientOptions options = new Rest5ClientOptions.Builder(
    RequestOptions.DEFAULT.toBuilder()
        .setRequestConfig(requestConfig)
).build();

ElasticsearchAsyncClient reportingClient =
    asyncClient.withTransportOptions(options);

CompletableFuture<SearchResponse<Product>> reportFuture =
    reportingClient.search(s -> s
            .index("products")
            .size(1000),
        Product.class
    );
~~~

Client mới dùng chung transport với client gốc, chỉ thay transport options cho các request được gọi qua client đó. Không cần tạo thêm connection pool cho mỗi timeout profile.

### Lưu ý lỗi timeout theo request ở một số patch 9.x

Tài liệu Known Issues của Elastic ghi nhận lỗi ở REST 5 Client: một số phiên bản Java API Client 9.x bỏ qua RequestConfig truyền qua RequestOptions, khiến request dùng cấu hình ở thời điểm tạo Rest5Client.

Các phiên bản bị ảnh hưởng và mốc sửa được tài liệu công bố:

| Nhánh client | Phiên bản bị ảnh hưởng | Bản sửa |
|---|---|---|
| 9.0–9.3 | Các bản trong nhánh được liệt kê | 9.4.10 |
| 9.4 | 9.4.0–9.4.9 | 9.4.10 |
| 9.5 | 9.5.0–9.5.6 | 9.5.7 |

Nếu phải dùng một bản bị ảnh hưởng, đặt timeout ở lúc tạo Rest5Client để bảo đảm chúng được áp dụng. Với production, ưu tiên patch đã sửa lỗi và đọc Known Issues trước khi dựa vào per-request timeout.

## 8. Deadline ứng dụng với CompletableFuture

Java 9 trở lên cung cấp `orTimeout` và `completeOnTimeout` cho CompletableFuture.

`orTimeout` hoàn tất future bất thường bằng `TimeoutException` nếu thời hạn hết:

~~~java
CompletableFuture<SearchResponse<Product>> searchFuture =
    asyncClient.search(s -> s
            .index("products")
            .query(q -> q
                .match(m -> m
                    .field("name")
                    .query("bike")
                )
            ),
        Product.class
    );

searchFuture.orTimeout(3, TimeUnit.SECONDS)
    .whenComplete((response, error) -> {
        if (error != null) {
            logger.warn("Search exceeded application deadline", error);
        } else {
            logger.info("Hits: {}", response.hits().total());
        }
    });
~~~

`orTimeout` giới hạn thời gian ứng dụng chờ kết quả của future. Nó không thay thế connect/socket/response timeout của HTTP transport. Việc future bị hoàn tất bằng TimeoutException cũng không tự động chứng minh Elasticsearch đã ngừng xử lý request. Nếu cần ngắt request, phải dùng cơ chế cancellation phù hợp với transport và endpoint.

`orTimeout` và `completeOnTimeout` thay đổi chính future mà chúng được gọi trên đó. Nếu nhiều caller dùng chung một future nhưng có deadline khác nhau, tạo một dependent future cho từng caller trước khi đặt timeout:

~~~java
CompletableFuture<SearchResponse<Product>> callerView =
    searchFuture.thenApply(Function.identity())
        .orTimeout(3, TimeUnit.SECONDS);
~~~

Deadline của `callerView` không tự động áp dụng lên các dependent future khác. Nó cũng không biến timeout thành lệnh hủy HTTP request.

`completeOnTimeout` hoàn tất future bằng một giá trị mặc định thay vì ném TimeoutException:

~~~java
CompletableFuture<List<Product>> products =
    loadProductsAsync()
        .completeOnTimeout(Collections.emptyList(), 2, TimeUnit.SECONDS);
~~~

Chỉ dùng fallback khi kết quả thay thế có ý nghĩa nghiệp vụ. Không dùng danh sách rỗng để che lỗi ghi hoặc làm caller tưởng rằng thao tác đã thành công.

### Khác biệt với get(timeout)

`get(timeout, unit)` chờ kết quả nhưng block thread đang gọi:

~~~java
SearchResponse<Product> response =
    searchFuture.get(3, TimeUnit.SECONDS);
~~~

Cách này phù hợp với test, CLI hoặc một boundary vốn đã là blocking. Không gọi `get()` hay `join()` trên event-loop thread, servlet thread cần giữ khả năng phục vụ request khác hoặc callback thread của chính pipeline bất đồng bộ.

`join()` cũng block nhưng ném `CompletionException` thay cho `ExecutionException` trong trường hợp thất bại. Cả hai chỉ nên được dùng khi chủ đích chuyển từ async sang sync.

### Java 8 và orTimeout

`orTimeout` và `completeOnTimeout` có từ Java 9. Nếu ứng dụng chạy Java 8 với nhánh client 8.x cũ, không có sẵn hai method này. Có thể dùng timeout ở transport hoặc một ScheduledExecutorService để điều phối deadline của ứng dụng; cần quản lý scheduler và hủy scheduled task sau khi request hoàn tất.

## 9. Timeout phía Elasticsearch khác timeout phía client

Một số Elasticsearch API có tham số timeout riêng. Ví dụ Search API có thể giới hạn thời gian search ở phía server:

~~~http
POST /products/_search?timeout=2s
{
  "query": {
    "match": {
      "name": "bike"
    }
  }
}
~~~

Search timeout là giới hạn xử lý của search ở phía Elasticsearch. Nếu hết thời gian, response có thể chứa kết quả một phần và cờ `timed_out`. Ứng dụng phải kiểm tra cờ này nếu nghiệp vụ cần biết kết quả đã đầy đủ hay chưa.

Các endpoint khác có thể có `master_timeout`, `timeout` hoặc tham số chờ điều kiện như `wait_for_active_shards` với semantics riêng. Đọc tài liệu của từng API; không giả định tất cả đều là tổng thời gian HTTP request.

Có thể cấu hình đồng thời:

- Server-side API timeout để giới hạn phần việc Elasticsearch thực hiện theo semantics của API.
- Response timeout ở transport để giới hạn thời gian chờ HTTP response.
- Application deadline để giới hạn thời gian caller chờ kết quả.

Ví dụ một ứng dụng đặt application deadline 5 giây, response timeout 6 giây và search timeout 4 giây. Khi search đạt giới hạn server, Elasticsearch có cơ hội trả response với thông tin timeout trước khi deadline của ứng dụng hết. Các giá trị thực tế cần dành thêm ngân sách cho mạng, queue và xử lý response.

## 10. Hủy future và hủy tác vụ Elasticsearch

Có ba hành động cần phân biệt:

1. **Caller không còn chờ:** caller bỏ qua kết quả hoặc hết deadline.
2. **Hủy HTTP request:** client abort request đang truyền qua transport và giải phóng tài nguyên liên quan.
3. **Hủy tác vụ ở Elasticsearch:** server nhận lệnh cancel cho task có thể hủy và dừng công việc theo khả năng của task đó.

Gọi `future.cancel(true)` yêu cầu hủy future. Transport REST 5 được thiết kế để cancellation của request future hủy HTTP request đang chạy và giải phóng tài nguyên. Tuy nhiên, cancellation của một wrapper future hoặc future đã bị `orTimeout` hoàn tất không nhất thiết lan truyền tới request gốc. Hãy xác minh hành vi trên đúng phiên bản client và không coi timeout ở ứng dụng là lệnh cancel server-side.

Ngay cả khi HTTP request bị abort, Elasticsearch có thể đã nhận và bắt đầu thực hiện thao tác. Một số công việc phía server không dừng ngay lập tức hoặc không hỗ trợ cancellation. Với API trả về task ID và cho phép hủy, có thể dùng Task Management API để gửi yêu cầu cancel riêng. Việc hủy vẫn có thể cần thời gian để task kết thúc.

### Xử lý kết quả sau cancellation

Một future có thể hoàn tất bằng CancellationException hoặc CompletionException chứa nguyên nhân hủy. Không xử lý cancellation như một lỗi dữ liệu thông thường và không retry ngay lập tức nếu caller chỉ đơn giản không còn cần kết quả.

Với thao tác ghi, timeout/cancellation không chứng minh document chưa được ghi. Nếu client mất response sau khi Elasticsearch đã ghi thành công, retry có thể lặp thao tác. Dùng ID ổn định, thao tác idempotent hoặc cơ chế kiểm soát version để xác định kết quả trước khi gửi lại.

## 11. Xử lý lỗi bất đồng bộ và retry

Exception của CompletableFuture thường được bọc trong CompletionException hoặc ExecutionException. Khi log, hãy lấy cause gốc để phân loại:

~~~java
static Throwable unwrap(Throwable error) {
    Throwable current = error;

    while ((current instanceof CompletionException
            || current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }

    return current;
}
~~~

Ví dụ phân loại lỗi:

~~~java
future.whenComplete((response, error) -> {
    if (error == null) {
        handleSuccess(response);
        return;
    }

    Throwable cause = unwrap(error);

    if (cause instanceof CancellationException) {
        logger.info("Request was cancelled");
    } else if (cause instanceof TimeoutException) {
        logger.warn("Application deadline expired", cause);
    } else {
        logger.error("Elasticsearch request failed", cause);
    }
});
~~~

Các kiểu lỗi khác nhau cần chính sách khác nhau:

| Lỗi | Hướng xử lý |
|---|---|
| 400 mapping/validation | Sửa request hoặc dữ liệu; không retry nguyên payload |
| 401/403 | Kiểm tra credential và privilege |
| 404 | Kiểm tra index, alias hoặc document theo semantics API |
| 409 conflict | Đọc lại trạng thái và xử lý concurrency/version |
| 429 rejected execution | Giảm concurrency và retry có backoff |
| 5xx | Đánh giá lỗi tạm thời, retry có giới hạn |
| Connect/response timeout | Kiểm tra mạng, tải và khả năng request đã được xử lý |
| Cancellation | Dừng pipeline tương ứng hoặc ghi nhận caller không còn cần kết quả |

Retry cần có giới hạn số lần, exponential backoff và jitter. Chỉ retry lỗi có thể phục hồi. Với Bulk API, chỉ retry các item thất bại; với timeout không rõ kết quả, xác minh tính idempotent trước khi gửi lại.

## 12. Tích hợp với Spring MVC và WebFlux

Spring MVC có thể trả về `CompletableFuture` hoặc `CompletionStage` từ controller để Servlet container xử lý request theo cơ chế async:

~~~java
@GetMapping("/products/{id}")
public CompletableFuture<ProductDto> getProduct(@PathVariable String id) {
    return asyncClient.get(g -> g
            .index("products")
            .id(id),
        Product.class
    ).thenApply(response -> {
        if (!response.found() || response.source() == null) {
            throw new ProductNotFoundException(id);
        }
        return ProductDto.from(response.source());
    });
}
~~~

Trong Spring WebFlux, có thể chuyển future thành `Mono`:

~~~java
@GetMapping("/products/{id}")
public Mono<ProductDto> getProduct(@PathVariable String id) {
    return Mono.fromFuture(
        asyncClient.get(g -> g
                .index("products")
                .id(id),
            Product.class
        )
    ).map(response -> {
        if (!response.found() || response.source() == null) {
            throw new ProductNotFoundException(id);
        }
        return ProductDto.from(response.source());
    });
}
~~~

Không gọi `block()` hoặc `join()` trên event loop của WebFlux để chờ Elasticsearch. Giữ pipeline bất đồng bộ xuyên suốt request path, đồng thời đặt timeout ở transport và deadline của ứng dụng sao cho phù hợp với timeout của gateway.

## 13. Theo dõi hiệu năng và vận hành

Sau khi chuyển sang async client, hãy đo cả độ trễ lẫn số lượng công việc đang chờ:

- Số request đang in-flight và số connection đang được sử dụng.
- Thời gian chờ connection pool, connect time và response time.
- p50, p95, p99 theo endpoint và loại workload.
- Tỷ lệ future hoàn tất thành công, lỗi, timeout và cancellation.
- Số request retry, số item Bulk retry và retry backlog.
- Số task đồng thời, queue phía ứng dụng và số lần producer bị backpressure.
- HTTP 429, thread pool rejected, indexing pressure và breaker metrics ở Elasticsearch.

Không chỉ đo thời gian callback. Nếu callback làm thêm xử lý CPU nặng, thời gian callback có thể kéo dài dù HTTP response đã nhận xong. Tách thời gian network/response với thời gian xử lý sau response để xác định đúng bottleneck.

Khi có timeout tăng đột biến, đối chiếu timeout của client với Elasticsearch logs, node stats, thread pool queue, GC và load balancer. Tăng timeout có thể giảm lỗi hiển thị nhưng không khắc phục được queue tăng hoặc node thiếu năng lực.

## 14. Những sai lầm thường gặp

- Gọi `get()` hoặc `join()` ngay sau mỗi lời gọi async, khiến code lại block.
- Bỏ qua exception vì chỉ đăng ký callback thành công.
- Tạo một future cho mọi document mà không giới hạn concurrency.
- Dùng `allOf` rồi nghĩ rằng nó tự trả về danh sách kết quả.
- Dùng `orTimeout` như thể đó là response timeout của HTTP transport.
- Cho rằng future timeout đồng nghĩa Elasticsearch đã dừng tác vụ.
- Retry thao tác ghi không idempotent sau timeout.
- Dùng một timeout rất ngắn cho mọi loại query.
- Không tính thời gian chờ connection pool và TLS handshake.
- Đóng transport trong khi future vẫn đang chạy.
- Dùng client async nhưng callback thực hiện công việc CPU nặng trên thread hoàn tất I/O.
- Nhầm Elasticsearch Async Search API với ElasticsearchAsyncClient.

## 15. Checklist triển khai

- [ ] Tạo ElasticsearchAsyncClient từ transport dùng chung và quản lý lifecycle ở application scope.
- [ ] Dùng whenComplete/handle để xử lý cả success và failure.
- [ ] Dùng thenApply cho chuyển đổi response và thenCompose cho chuỗi request phụ thuộc nhau.
- [ ] Dùng allOf cho nhóm request độc lập và tự tổng hợp response.
- [ ] Giới hạn số request in-flight bằng bounded queue hoặc concurrency control.
- [ ] Dùng Bulk API cho ingest nhiều document và xử lý item-level errors.
- [ ] Cấu hình connection request, connect, socket và response timeout ở REST 5 Client.
- [ ] Đặt application deadline theo latency budget; phân biệt orTimeout với transport timeout.
- [ ] Dùng server-side timeout khi endpoint có hỗ trợ và kiểm tra partial/timed_out response.
- [ ] Kiểm tra known issues của patch Java API Client, nhất là per-request RequestConfig.
- [ ] Chỉ hủy request khi caller thực sự không còn cần kết quả; xác minh tác động của cancellation.
- [ ] Đảm bảo retry an toàn với ID ổn định/idempotency và backoff có jitter.
- [ ] Không block event-loop thread bằng get, join hoặc block.
- [ ] Theo dõi in-flight count, queue, timeout, cancellation, 429 và latency percentiles.
- [ ] Đóng transport sau khi các request đang chạy đã được xử lý theo shutdown policy.

## Tài liệu tham khảo

- [Elastic: Blocking and asynchronous clients](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/blocking-async)
- [Elastic: Indexing single documents — asynchronous client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/indexing)
- [Elastic: REST 5 Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client)
- [Elastic: Initializing the REST 5 Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/usage/initialization)
- [Elastic: Configuring REST 5 Client timeouts](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/config/timeouts)
- [Elastic: Java client known issues](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/known-issues)
- [Elastic: Elasticsearch Async Search API](https://www.elastic.co/docs/solutions/search/async-search)
- [Elastic: Task management API](https://www.elastic.co/docs/api/doc/elasticsearch/group/endpoint-tasks)

