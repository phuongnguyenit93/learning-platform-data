# Timeout, giới hạn thử lại và circuit breaker ở phía ứng dụng

Ứng dụng kết nối Elasticsearch qua mạng, HTTP client và connection pool. Dù cluster vẫn hoạt động, một truy vấn có thể thất bại vì không lấy được connection, không thiết lập được TCP/TLS, node đang quá tải, proxy trả lỗi hoặc phản hồi đến muộn. Khi sự cố kéo dài, các request chờ đợi có thể chiếm hết thread và connection của ứng dụng, làm lỗi lan sang những chức năng vốn không phụ thuộc Elasticsearch.

Ba cơ chế giúp kiểm soát tình huống này là **timeout**, **retry có giới hạn** và **circuit breaker**. Chúng giải quyết các vấn đề khác nhau:

- Timeout đặt giới hạn chờ ở một giai đoạn hoặc toàn bộ luồng xử lý.
- Retry thử lại một lỗi tạm thời khi thao tác có thể thực hiện an toàn lần nữa.
- Circuit breaker tạm ngừng gửi request khi dependency liên tục lỗi hoặc phản hồi quá chậm, rồi thăm dò lại khi đã có thời gian phục hồi.

Các cơ chế này cần phối hợp với connection pool, giới hạn concurrency, rate limit và quan sát hệ thống. Retry quá nhiều có thể làm cluster quá tải hơn; timeout quá ngắn có thể khiến ứng dụng bỏ cuộc trong khi Elasticsearch vẫn đang xử lý; circuit breaker cũng không tự giới hạn số request đang chạy đồng thời.

## 1. Nhận diện các kiểu lỗi khi gọi Elasticsearch

Trước khi chọn chính sách, hãy phân loại lỗi theo nguyên nhân và khả năng phục hồi.

| Tình huống | Ví dụ | Hành động phù hợp |
|---|---|---|
| Lỗi cấu hình hoặc đầu vào | Query DSL sai, field không tồn tại, mapping conflict | Trả lỗi cho caller, sửa request hoặc mapping; không retry tự động |
| Lỗi xác thực và quyền | HTTP 401 hoặc 403 | Sửa credential hoặc privilege; không retry liên tục |
| Không tìm thấy tài nguyên | Index hoặc alias không tồn tại, HTTP 404 | Xử lý theo nghiệp vụ; chỉ retry nếu hệ thống có quy trình tạo index đang diễn ra và có lý do rõ ràng |
| Quá tải tạm thời | HTTP 429, queue đầy hoặc thread pool từ chối công việc | Giảm tốc độ, backoff rồi thử lại có giới hạn nếu thao tác an toàn |
| Lỗi gateway hoặc node tạm thời | HTTP 502, 503, 504 từ proxy hoặc tầng phục vụ | Có thể retry có giới hạn với backoff và deadline |
| Lỗi kết nối | Connection reset, DNS tạm thời, không thiết lập được kết nối | Có thể retry sau khi xác định lỗi có tính tạm thời |
| Phản hồi chậm | Search mất nhiều thời gian, connection pool chờ lâu | Đo từng giai đoạn, đặt ngân sách phù hợp, giới hạn concurrency và cân nhắc circuit breaker |
| Kết quả không chắc chắn sau timeout | Request ghi đã tới cluster nhưng ứng dụng chưa nhận được response | Kiểm tra tính idempotent và trạng thái dữ liệu trước khi retry |

Không nên gom mọi exception thành “Elasticsearch unavailable”. Lỗi mapping, lỗi quyền, lỗi nghiệp vụ và lỗi quá tải cần cách xử lý khác nhau. Nếu mọi lỗi đều kích hoạt retry, ứng dụng sẽ lặp lại những request chắc chắn tiếp tục thất bại.

## 2. Phân biệt các lớp timeout

Một request đi qua nhiều giai đoạn. Mỗi giai đoạn có thể có timeout riêng, nhưng tổng thời gian xử lý phải nằm trong ngân sách mà API của ứng dụng cam kết.

### 2.1. Connection pool acquisition timeout

HTTP client thường duy trì pool connection để tái sử dụng TCP/TLS connection. Khi tất cả connection đang bận, request mới phải chờ một connection được trả về pool.

Connection request timeout (hay connection lease timeout) giới hạn thời gian chờ lấy connection. Nếu không đặt giới hạn, request có thể nằm trong hàng đợi của client quá lâu và giữ thread của ứng dụng.

Theo dõi:

- Số connection đang leased, available và pending.
- Thời gian chờ lấy connection.
- Số request bị từ chối hoặc hết thời gian chờ do pool cạn.
- Mối quan hệ giữa pool size, concurrency và thời gian phản hồi của Elasticsearch.

Không giải quyết pool cạn bằng cách tăng pool vô hạn. Quá nhiều connection đồng thời có thể làm Elasticsearch chịu thêm tải. Hãy tìm nguyên nhân request giữ connection quá lâu, giới hạn concurrency và chọn pool size theo năng lực cluster.

### 2.2. Connect timeout

Connect timeout giới hạn thời gian thiết lập kết nối TCP, bao gồm TLS handshake trong cấu hình client tương ứng. Nó hữu ích khi node không thể truy cập, DNS hoặc network có vấn đề, hay TLS handshake bị treo.

Connect timeout không giới hạn thời gian Elasticsearch xử lý query sau khi connection đã thiết lập. Giá trị cần đủ để bao phủ độ trễ mạng bình thường và handshake, đặc biệt khi ứng dụng gọi qua proxy hoặc mạng liên vùng.

### 2.3. Socket timeout và response timeout

Socket timeout thường giới hạn thời gian chờ I/O trên socket đã thiết lập. Response timeout giới hạn khoảng thời gian client chờ dữ liệu phản hồi. Cách áp dụng cụ thể phụ thuộc HTTP client và phiên bản Elasticsearch Java client.

Có một điểm vận hành quan trọng: tài liệu Elasticsearch khuyến nghị tránh đặt response timeout ngắn trong HTTP client. Một số API có thể cần vài phút để hoàn thành; nếu client bỏ cuộc sớm rồi gửi lại request, request cũ có thể vẫn đang nằm trong hàng đợi của cluster. Request retry làm tăng tải và khiến cả hai lần gọi hoàn thành muộn hơn. Với thao tác không idempotent, timeout còn khiến ứng dụng không biết lần ghi trước đã được thực hiện hay chưa.

Vì vậy:

- Ưu tiên đặt giới hạn rõ cho việc lấy connection và thiết lập kết nối.
- Chỉ đặt socket/response timeout sau khi đã đo thời gian xử lý theo loại API và hiểu tác động của việc client ngắt chờ.
- Tránh dùng một response timeout ngắn cho mọi thao tác, đặc biệt là bulk, reindex, snapshot hoặc truy vấn phân tích dài.
- Với tác vụ dài, cân nhắc API chạy bất đồng bộ và theo dõi task thay vì giữ một HTTP request mở trong thời gian dài.
- Dùng TCP keepalive và health check để phát hiện connection chết; đừng dùng response timeout ngắn như cách duy nhất để phát hiện mất mạng.

### 2.4. Application deadline

Application deadline là tổng ngân sách thời gian mà một thao tác nghiệp vụ được phép sử dụng. Nó bao gồm thời gian chờ pool, kết nối, gửi request, Elasticsearch xử lý, nhận response, deserialize, backoff và các lần retry.

Nếu API gateway dành 1.000 ms cho một request, service cần giữ một phần thời gian cho xác thực, xử lý nghiệp vụ và tạo response. Ngân sách dành cho Elasticsearch phải nhỏ hơn deadline đầu vào. Retry chỉ được thực hiện khi vẫn còn đủ thời gian để hoàn thành một lần thử khác.

Có thể mô hình hóa ngân sách như sau:

\[
T_{total} = T_{pool} + T_{connect} + \sum_{i=1}^{n} T_{attempt_i} + \sum_{i=1}^{n-1} T_{backoff_i} + T_{application}
\]

Trong đó `n` là tổng số lần thử, bao gồm lần gọi đầu tiên. Nếu deadline còn lại không đủ cho một lần thử có ý nghĩa, hãy dừng retry và trả lỗi có thể xử lý thay vì tiếp tục chờ.

Resilience4j `TimeLimiter` có thể giới hạn `Future` hoặc `CompletionStage`. `cancelRunningFuture: true` yêu cầu hủy future khi hết thời gian, nhưng không bảo đảm Elasticsearch đã dừng xử lý request ở phía server. Với client đồng bộ được bọc trong một executor, việc caller ngừng chờ có thể chỉ giải phóng luồng gọi sau này trong khi request vẫn tiếp tục chạy. Ưu tiên API bất đồng bộ và cơ chế cancellation mà transport hỗ trợ; vẫn phải xử lý trường hợp kết quả phía server chưa rõ.

Ví dụ minh họa cho một API tra cứu nhanh:

| Thành phần | Ngân sách ví dụ |
|---|---:|
| Tổng deadline của endpoint | 1.000 ms |
| Xác thực, nghiệp vụ và tạo response | 150 ms |
| Ngân sách gọi Elasticsearch | 700 ms |
| Phần dự phòng | 150 ms |

Nếu chính sách cho phép tối đa hai lần thử, mỗi lần có ngân sách 250 ms và backoff 100 ms, tổng dự kiến là `250 + 100 + 250 = 600 ms`, chưa kể thời gian lấy connection và xử lý ở ứng dụng. Đây chỉ là ví dụ tính ngân sách; giá trị thực tế phải dựa trên latency p95/p99 và khả năng hủy request của client. Không ép các thao tác vốn cần thời gian dài vào cùng ngân sách này.

### 2.5. Search timeout ở phía Elasticsearch không phải HTTP timeout

Search API có tham số `timeout` để giới hạn thời gian xử lý search ở phía shard. Khi hết thời gian, Elasticsearch có thể trả kết quả một phần và đánh dấu `timed_out`; response cũng có thông tin shard thành công hoặc thất bại.

Ví dụ:

```http
POST /products/_search?timeout=500ms&allow_partial_search_results=false
{
  "query": {
    "match": {
      "name": "tai nghe chống ồn"
    }
  }
}
```

Tham số search timeout không giới hạn thời gian thiết lập TCP, lấy connection từ pool hoặc truyền response qua mạng. Nó cũng không tương đương với một deadline cứng cho toàn bộ request HTTP. Hãy kiểm tra `timed_out`, `_shards.failed` và chính sách partial results trước khi coi response là đầy đủ.

Nếu sản phẩm chấp nhận kết quả một phần, cần thể hiện trạng thái đó rõ trong API ứng dụng. Nếu không chấp nhận, hãy đặt `allow_partial_search_results=false` và xử lý lỗi tương ứng. Không được âm thầm chuyển một kết quả chưa đầy đủ thành kết quả thành công hoàn chỉnh.

## 3. Cấu hình timeout cho Java và Spring Data Elasticsearch

### 3.1. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp `ClientConfiguration` để cấu hình connect timeout và socket timeout. Ví dụ dưới đây dùng imperative client và HTTPS:

```java
import java.time.Duration;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.elasticsearch.client.ClientConfiguration;
import org.springframework.data.elasticsearch.client.elc.ElasticsearchConfiguration;

@Configuration
public class ElasticsearchClientConfig extends ElasticsearchConfiguration {

    @Override
    public ClientConfiguration clientConfiguration() {
        return ClientConfiguration.builder()
            .connectedTo("es.internal.example:9200")
            .usingSsl()
            .withConnectTimeout(Duration.ofSeconds(2))
            .withSocketTimeout(Duration.ofSeconds(30))
            .build();
    }
}
```

Các giá trị `2s` và `30s` chỉ minh họa. Connect timeout giới hạn giai đoạn kết nối; socket timeout kiểm soát thời gian chờ I/O trên socket theo HTTP client. Hãy đo workload và đối chiếu khuyến nghị timeout của Elasticsearch trước khi chọn giá trị production. Với client reactive, không chặn event loop bằng thao tác chờ hoặc `Thread.sleep`.

Spring Data có callback để cấu hình sâu hơn HTTP client được sử dụng bên dưới, bao gồm connection manager và request configuration. Tên callback phụ thuộc loại client và phiên bản Spring Data Elasticsearch đang dùng. Kiểm tra đúng cấu hình `Rest5Client` hoặc client legacy trước khi áp dụng ví dụ từ phiên bản khác.

### 3.2. Elasticsearch Java REST 5 client

Với Java REST 5 client, các timeout có vai trò riêng:

| Timeout | Cấu hình | Mục đích |
|---|---|---|
| Connect | `ConnectionConfig` | Thiết lập TCP/TLS connection |
| Socket | `ConnectionConfig` | Chờ I/O trên socket đã thiết lập |
| Connection request | `RequestConfig` | Chờ lấy connection từ pool |
| Response | `RequestConfig` | Chờ dữ liệu response |

Ví dụ đặt connect, socket và connection request timeout:

```java
import org.apache.hc.core5.util.Timeout;
import org.apache.hc.core5.http.HttpHost;
import org.elasticsearch.client.Rest5Client;

Rest5Client restClient = Rest5Client.builder(
        new HttpHost("https", "es.internal.example", 9200))
    .setConnectionConfigCallback(connection -> connection
        .setConnectTimeout(Timeout.ofSeconds(2))
        .setSocketTimeout(Timeout.ofSeconds(30)))
    .setRequestConfigCallback(request -> request
        .setConnectionRequestTimeout(Timeout.ofSeconds(1)))
    .build();
```

Ví dụ không đặt response timeout ngắn. Nếu một workload cần response timeout riêng, hãy cấu hình theo loại request, thử nghiệm với tải thực tế và kiểm tra khả năng hủy request của transport. Lưu ý một số bản Java client 9.x từng bỏ qua per-request `RequestConfig`; lỗi này được sửa trong các bản 9.4.10, 9.5.7 và 9.6.0 tương ứng với nhánh phát hành. Kiểm tra known issues của đúng phiên bản đang triển khai trước khi dựa vào timeout per-request.

## 4. Thiết kế retry có giới hạn

Retry hữu ích khi lỗi có khả năng tự hết sau một khoảng ngắn. Nó không phải cách sửa lỗi cấu hình, mapping, quyền truy cập hoặc query sai.

### 4.1. Chọn lỗi được phép retry

Một chính sách thường bắt đầu bằng danh sách hẹp:

- HTTP 429: cluster đang quá tải hoặc từ chối request; chờ rồi thử lại với backoff.
- HTTP 502, 503, 504: có thể là lỗi tạm thời ở gateway hoặc tầng phục vụ; retry giới hạn nếu thao tác an toàn.
- Một số lỗi kết nối hoặc I/O có tính tạm thời: chỉ retry sau khi phân loại exception của HTTP transport.
- Timeout: chỉ retry nếu deadline còn đủ và thao tác idempotent hoặc có cơ chế chống ghi trùng.

Không retry mặc định cho:

- HTTP 400 do query hoặc mapping không hợp lệ.
- HTTP 401/403 do xác thực hoặc phân quyền.
- HTTP 404 do index, alias hoặc document không tồn tại, trừ khi nghiệp vụ có quy trình tạo tài nguyên bất đồng bộ.
- HTTP 409 do version conflict; cần đọc trạng thái mới và xử lý optimistic concurrency theo nghiệp vụ.
- Lỗi parse, serialize, validation hoặc lỗi logic của ứng dụng.

Elasticsearch trả HTTP 429 khi cluster quá bận. Nên chờ một khoảng ngắn; nếu tiếp tục nhận 429, tăng dần thời gian chờ theo exponential backoff. Việc retry liên tục ngay lập tức sẽ tạo thêm tải lên node đang quá tải.

### 4.2. Giới hạn số lần thử

`maxAttempts` của Resilience4j tính cả lần gọi ban đầu. Ví dụ `maxAttempts: 3` nghĩa là tối đa ba lần gọi: một lần đầu và hai lần retry.

Giới hạn cả ba yếu tố:

1. Số lần thử tối đa.
2. Thời gian chờ giữa các lần thử.
3. Tổng deadline của thao tác nghiệp vụ.

Không dùng retry vô hạn. Một retry policy tốt phải kết thúc trước khi request bên ngoài hết deadline và phải giải phóng connection/thread khi không còn cơ hội thành công.

### 4.3. Exponential backoff và jitter

Exponential backoff tăng khoảng chờ sau mỗi lần thất bại. Một công thức thường dùng là:

\[
delay_n = \min(cap, base \times 2^{n-1})
\]

Jitter thêm một thành phần ngẫu nhiên để các instance không đồng loạt retry cùng thời điểm sau một đợt lỗi.

Ví dụ với `base = 100 ms`, `cap = 1.000 ms`:

| Lần chờ | Backoff không jitter |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.000 ms (đã chạm cap) |

Trong production, có thể dùng full jitter: chọn ngẫu nhiên thời gian từ `0` đến giá trị backoff đã tính. Với retry 429, ưu tiên tôn trọng hướng dẫn retry từ server hoặc gateway nếu có.

### 4.4. Retry phải xét tính idempotent

Timeout không chứng minh request chưa được Elasticsearch thực hiện. Server có thể đã ghi document thành công nhưng response bị mất trên đường về. Nếu ứng dụng gửi lại một thao tác không idempotent, dữ liệu có thể bị nhân đôi hoặc thay đổi nhiều lần.

| Thao tác | Rủi ro khi retry | Cách xử lý |
|---|---|---|
| Search/Get | Thường an toàn, nhưng vẫn tốn tài nguyên | Retry có giới hạn và kiểm tra deadline |
| Index bằng `PUT` với `_id` xác định và cùng nội dung | Thường idempotent ở trạng thái document, nếu pipeline không tạo side effect | Có thể retry khi đảm bảo cùng ID, cùng payload và semantics version |
| Index bằng `POST /_doc` để Elasticsearch tự sinh ID | Có thể tạo document trùng | Dùng ID nghiệp vụ xác định hoặc idempotency key |
| Create với `op_type=create` | Lần đầu có thể thành công, lần sau trả 409 | Khi retry cần xác minh document đã tồn tại có đúng payload không |
| Update tăng counter hoặc append vào array | Có thể áp dụng nhiều lần | Dùng version/sequence hoặc thiết kế update idempotent |
| Bulk | Một số item thành công, một số item thất bại | Chỉ retry item lỗi có thể retry; không gửi lại toàn bộ batch mù quáng |

Với bulk, kiểm tra `errors` và từng phần tử trong `items`. HTTP status tổng thể có thể thành công trong khi một số item thất bại. Retry đúng các item có lỗi tạm thời, giữ nguyên ID và bảo đảm thứ tự nghiệp vụ nếu các bản ghi phụ thuộc nhau.

### 4.5. Tránh retry storm và retry chồng lớp

Retry có thể tồn tại ở nhiều tầng: HTTP transport, Elasticsearch client, service, gateway và message consumer. Nếu mỗi tầng đều retry ba lần, một request có thể nhân thành nhiều lần gọi backend.

Java API Client ủy thác một phần xử lý transport như connection pooling, node discovery và retry cho HTTP client bên dưới. Hãy kiểm tra chính sách của transport đang dùng trước khi thêm retry ở service. Ghi rõ tầng nào chịu trách nhiệm retry, số lần tối đa ở mỗi tầng và tổng số request có thể đến cluster. Tránh retry cùng một lỗi tại nhiều lớp mà không có deadline chung. Với message queue, tính cả số lần redelivery và dead-letter policy.

## 5. Circuit breaker ở phía ứng dụng

Circuit breaker của ứng dụng theo dõi kết quả các lần gọi Elasticsearch và tạm thời chặn request khi dependency có dấu hiệu không khỏe. Resilience4j cung cấp implementation có ba trạng thái chính.

| Trạng thái | Hành vi |
|---|---|
| `CLOSED` | Cho phép gọi Elasticsearch và ghi nhận tỷ lệ lỗi/slow call trong sliding window |
| `OPEN` | Chặn request mới, trả lỗi nhanh hoặc chuyển sang fallback an toàn |
| `HALF_OPEN` | Sau thời gian chờ, chỉ cho phép một số request thăm dò; thành công thì đóng lại, thất bại thì mở lại |

### 5.1. Chọn cửa sổ và ngưỡng

Circuit breaker có thể dùng cửa sổ đếm số request hoặc cửa sổ thời gian. Các tham số quan trọng:

| Tham số | Ý nghĩa |
|---|---|
| `slidingWindowType` | Cửa sổ theo số request (`COUNT_BASED`) hoặc thời gian (`TIME_BASED`) |
| `slidingWindowSize` | Số mẫu hoặc số bucket thời gian được quan sát |
| `minimumNumberOfCalls` | Số call tối thiểu trước khi tính tỷ lệ lỗi/slow call |
| `failureRateThreshold` | Tỷ lệ lỗi để chuyển sang OPEN |
| `slowCallRateThreshold` | Tỷ lệ call chậm để chuyển sang OPEN |
| `slowCallDurationThreshold` | Thời gian vượt ngưỡng được xem là call chậm |
| `waitDurationInOpenState` | Thời gian ở OPEN trước khi chuyển sang HALF_OPEN |
| `permittedNumberOfCallsInHalfOpenState` | Số request thăm dò được cho phép |

Ví dụ, nếu `minimumNumberOfCalls` là 10, circuit breaker chưa tính tỷ lệ lỗi cho đến khi có ít nhất 10 call trong cửa sổ. Điều này tránh mở circuit vì một vài request đầu tiên thất bại ngẫu nhiên.

Đặt `slowCallDurationThreshold` dựa trên mục tiêu latency của ứng dụng. Nếu ngưỡng quá thấp, breaker có thể mở trong những giai đoạn tải bình thường; nếu quá cao, breaker chỉ phản ứng khi người dùng đã chờ quá lâu.

### 5.2. Circuit breaker không phải concurrency limit

Resilience4j CircuitBreaker không khóa toàn bộ lời gọi khi đang ở CLOSED. Nhiều thread có thể cùng được phép gọi dependency; `slidingWindowSize` là kích thước cửa sổ đo, không phải số request đồng thời tối đa.

Nếu cần giới hạn số request đồng thời, hãy kết hợp Bulkhead. Với hệ thống có nhiều request tìm kiếm tốn tài nguyên, có thể dùng semaphore bulkhead hoặc thread-pool bulkhead để giới hạn lượng công việc đang chờ và đang chạy.

### 5.3. Phân biệt circuit breaker ứng dụng và circuit breaker của Elasticsearch

Elasticsearch cũng có các circuit breaker ở phía server để bảo vệ heap và từ chối thao tác có nguy cơ vượt quá giới hạn bộ nhớ. Đây là cơ chế bảo vệ tài nguyên của node, thường trả lỗi như circuit breaker exception.

Circuit breaker của Resilience4j nằm ở phía ứng dụng, theo dõi sức khỏe dependency và quyết định có gửi request mới hay không. Hai cơ chế có mục đích khác nhau; không chỉnh các giới hạn heap của Elasticsearch để thay thế circuit breaker ứng dụng.

## 6. Cấu hình Resilience4j trong Spring Boot

Ví dụ dưới đây dùng hai instance riêng cho luồng tìm kiếm Elasticsearch. Các ngưỡng là điểm khởi đầu cho môi trường lab; hãy hiệu chỉnh bằng latency và tỷ lệ lỗi thực tế.

```yaml
resilience4j:
  retry:
    instances:
      elasticsearchSearch:
        maxAttempts: 3
        waitDuration: 100ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        retryExceptions:
          - com.example.search.ElasticsearchTransportFailure
          - com.example.search.RetryableBackendFailure
        ignoreExceptions:
          - com.example.search.InvalidSearchRequest
          - com.example.search.SearchAuthorizationFailure
          - com.example.search.NonRetryableBackendFailure

  circuitbreaker:
    instances:
      elasticsearchSearch:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 50
        slowCallDurationThreshold: 800ms
        waitDurationInOpenState: 5s
        permittedNumberOfCallsInHalfOpenState: 3
        recordExceptions:
          - com.example.search.ElasticsearchTransportFailure
          - com.example.search.RetryableBackendFailure
        ignoreExceptions:
          - com.example.search.InvalidSearchRequest
          - com.example.search.SearchAuthorizationFailure
          - com.example.search.NonRetryableBackendFailure
```

`retryExceptions` chỉ gồm các exception đã được adapter phân loại là lỗi tạm thời. `recordExceptions` làm circuit breaker ghi nhận các lỗi đó; lỗi validation và authorization được bỏ qua. Trong hệ thống thực tế, có thể thêm predicate để phân loại exception theo HTTP status và nguyên nhân cụ thể.

Không nên dùng một instance chung cho mọi cluster và mọi loại thao tác nếu chúng có đặc tính khác nhau. Ví dụ, search interactive, bulk indexing và quản trị snapshot có thời gian xử lý cũng như mức độ quan trọng khác nhau; nên có chính sách và metric riêng.

## 7. Tích hợp với Elasticsearch Java API Client

Ví dụ sau minh họa cách phân loại lỗi từ Java API Client và bọc thao tác bằng Retry cùng CircuitBreaker. Phần `ElasticsearchException.status()` dùng để nhận biết HTTP status do Elasticsearch trả về.

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryRegistry;

import java.io.IOException;
import java.util.Set;
import java.util.function.Supplier;

public class ProductSearchGateway {

    private static final Set<Integer> RETRYABLE_STATUSES =
        Set.of(429, 502, 503, 504);

    private final ElasticsearchClient client;
    private final Retry retry;
    private final CircuitBreaker circuitBreaker;

    public ProductSearchGateway(
            ElasticsearchClient client,
            RetryRegistry retryRegistry,
            CircuitBreakerRegistry circuitBreakerRegistry) {
        this.client = client;
        this.retry = retryRegistry.retry("elasticsearchSearch");
        this.circuitBreaker = circuitBreakerRegistry
            .circuitBreaker("elasticsearchSearch");
    }

    public SearchResponse<Product> search(String text) {
        Supplier<SearchResponse<Product>> oneAttempt = () -> {
            try {
                return client.search(request -> request
                    .index("products")
                    .query(query -> query
                        .match(match -> match
                            .field("name")
                            .query(text))),
                    Product.class);
            } catch (IOException e) {
                throw new ElasticsearchTransportFailure(e);
            } catch (ElasticsearchException e) {
                if (RETRYABLE_STATUSES.contains(e.status())) {
                    throw new RetryableBackendFailure(e);
                }
                if (e.status() == 401 || e.status() == 403) {
                    throw new SearchAuthorizationFailure(e);
                }
                if (e.status() == 400) {
                    throw new InvalidSearchRequest(e);
                }
                throw new NonRetryableBackendFailure(e);
            }
        };

        // CircuitBreaker ngoài Retry: ghi nhận kết quả cuối cùng của một
        // thao tác nghiệp vụ sau khi Retry đã dùng hết số lần thử.
        Supplier<SearchResponse<Product>> retried =
            Retry.decorateSupplier(retry, oneAttempt);
        Supplier<SearchResponse<Product>> protectedCall =
            CircuitBreaker.decorateSupplier(circuitBreaker, retried);

        try {
            return protectedCall.get();
        } catch (CallNotPermittedException e) {
            throw new SearchTemporarilyUnavailable(e);
        }
    }
}
```

`Product`, `ElasticsearchTransportFailure`, `RetryableBackendFailure`, `NonRetryableBackendFailure` và `SearchTemporarilyUnavailable` là các kiểu của ứng dụng. Các exception wrapper cần có constructor nhận cause và giữ nguyên thông tin lỗi gốc để log, metric và xử lý nghiệp vụ.

Ở ví dụ trên:

- Lỗi I/O được chuyển thành `ElasticsearchTransportFailure`.
- Chỉ status `429`, `502`, `503`, `504` được chuyển thành `RetryableBackendFailure`.
- Các status khác trở thành lỗi không retry.
- Circuit breaker bao quanh toàn bộ chuỗi retry, do đó ghi nhận kết quả cuối cùng của một thao tác logic. Retry metrics vẫn cần theo dõi riêng số lần thử.
- Khi circuit OPEN, `CallNotPermittedException` được chuyển thành lỗi dịch vụ tạm thời để tầng API quyết định trả HTTP 503 hoặc fallback phù hợp.

Ví dụ gom mọi `IOException` vào `ElasticsearchTransportFailure` để làm rõ luồng xử lý. Trong production, hãy phân loại nguyên nhân sâu hơn: lỗi DNS hoặc connection reset tạm thời có thể retry; lỗi chứng thư TLS, hostname hoặc cấu hình endpoint thường không tự hết và cần được xử lý như lỗi cấu hình.

Nếu đặt Retry ở ngoài CircuitBreaker, từng lần thử sẽ đi qua breaker và được ghi nhận riêng. Cách sắp xếp đó có thể khiến breaker mở giữa chuỗi retry. Chọn thứ tự theo cách muốn đo: một thao tác nghiệp vụ hay từng lần thử tới backend.

## 8. Fallback và phản hồi khi Elasticsearch không sẵn sàng

Fallback giúp ứng dụng duy trì chức năng khi dependency không thể phục vụ, nhưng chỉ nên dùng khi dữ liệu thay thế có ý nghĩa đúng với nghiệp vụ.

| Chức năng | Fallback có thể cân nhắc | Điều cần tránh |
|---|---|---|
| Search catalog | Cache kết quả gần nhất, kèm timestamp và nhãn dữ liệu có thể cũ | Trả danh sách rỗng như thể tìm kiếm thành công |
| Gợi ý sản phẩm | Dùng danh sách gợi ý tĩnh hoặc cache | Gọi lại Elasticsearch qua một đường code khác và bỏ qua breaker |
| Trang chi tiết | Đọc từ database nguồn nếu có và phù hợp | Trả document cache cũ mà không thể hiện trạng thái nhất quán |
| Ghi đơn hàng vào projection | Đưa event vào outbox/queue để xử lý lại | Báo thành công khi chưa có nơi lưu bền vững |
| Bulk indexing | Giữ item lỗi trong hàng đợi retry có giới hạn hoặc dead-letter queue | Gửi lại toàn bộ batch đã có item thành công |
| Báo cáo dài | Thông báo đang xử lý và trả task ID | Giữ request HTTP đồng bộ vô thời hạn |

Fallback cho thao tác đọc có thể chấp nhận dữ liệu cũ nếu sản phẩm công khai giới hạn đó. Với thao tác ghi, cần có source of truth hoặc queue bền vững để không mất dữ liệu. Không biến lỗi dependency thành response thành công giả.

## 9. Giới hạn concurrency bằng Bulkhead

Circuit breaker ngăn request mới khi đã nhận diện dependency không khỏe, nhưng trước thời điểm breaker mở có thể có nhiều request cùng đi vào Elasticsearch. Bulkhead giới hạn số thao tác đồng thời để bảo vệ thread, memory và connection pool của ứng dụng.

Ví dụ, service có thể giới hạn tối đa 40 search call đồng thời. Nếu đủ 40 slot, request tiếp theo bị từ chối nhanh hoặc chờ trong một hàng đợi ngắn có giới hạn. Không tạo queue vô hạn vì hàng đợi dài làm tăng latency và giữ tài nguyên.

Khi chọn giới hạn:

- Đo concurrency thực tế và số connection có sẵn trong HTTP pool.
- Chừa tài nguyên cho health check, quản trị và các request quan trọng.
- Tách bulk indexing khỏi search interactive nếu hai workload cạnh tranh tài nguyên.
- Theo dõi số request bị bulkhead từ chối và thời gian chờ slot.
- Tránh tạo thêm thread pool lớn mà không có giới hạn queue.

## 10. Quan sát và điều chỉnh chính sách

Không thể đặt timeout và retry một lần rồi bỏ qua. Hãy quan sát hành vi trong điều kiện bình thường, tải cao và khi cluster gặp sự cố.

Các metric nên theo dõi:

| Nhóm | Metric |
|---|---|
| Latency | p50, p95, p99 của toàn endpoint và riêng Elasticsearch call |
| Connection pool | leased, available, pending, connection acquisition timeouts |
| Network | connect failures, TLS failures, socket/I/O errors |
| Retry | số lần thử trung bình, retry attempts, retry exhaustion, tỷ lệ lỗi theo status |
| Circuit breaker | trạng thái CLOSED/OPEN/HALF_OPEN, failure rate, slow-call rate, rejected calls |
| Bulkhead | số call đang chạy, số slot còn lại, queue depth, rejected calls |
| Elasticsearch | HTTP 429, search timeout, shard failures, thread-pool rejection, circuit breaker exception |
| Nghiệp vụ | tỷ lệ fallback, dữ liệu cache cũ, event pending, dead-letter count |

Log nên chứa operation name, index/alias, request correlation ID, attempt number, elapsed time, status code và exception category. Tránh log toàn bộ payload có dữ liệu nhạy cảm hoặc query chứa thông tin cá nhân.

Resilience4j tích hợp với Micrometer và Spring Boot Actuator để xuất metric và event. Bảo vệ các endpoint Actuator; chỉ công khai các metric cần thiết cho hệ thống giám sát.

## 11. Quy trình xử lý sự cố

Khi ứng dụng bắt đầu timeout hoặc circuit breaker mở, hãy thực hiện theo thứ tự:

1. Kiểm tra latency p95/p99, connection pool pending và connect failure để xác định request chậm ở phía client hay phía Elasticsearch.
2. Phân loại status code và exception; xác định có 429, lỗi gateway, network hoặc lỗi request không hợp lệ.
3. Kiểm tra Elasticsearch cluster health, thread-pool queue/rejection, node CPU/heap và shard pressure bằng công cụ monitoring phù hợp.
4. Kiểm tra retry attempts có đang làm request tăng đột biến hay không. Nếu retry storm xảy ra, giảm max attempts, tăng backoff hoặc tạm ngừng retry.
5. Kiểm tra circuit breaker state và tỷ lệ slow call. Xác minh threshold có phù hợp với workload hay đang mở quá nhạy.
6. Giảm concurrency hoặc tạm dừng workload ít quan trọng bằng Bulkhead/RateLimiter.
7. Khôi phục dependency, chờ HALF_OPEN thăm dò và theo dõi kết quả trước khi tăng tải trở lại.
8. Đối soát các thao tác ghi bị timeout để xác định request nào đã commit, request nào cần replay.

Không reset breaker liên tục để ép request đi qua khi Elasticsearch vẫn đang quá tải. OPEN là tín hiệu bảo vệ hệ thống; cần tìm nguyên nhân và giảm tải trước khi cho traffic trở lại.

## 12. Bài thực hành

Một ứng dụng Spring Boot gọi Elasticsearch để tìm kiếm sản phẩm. Endpoint `/api/search` có deadline 1 giây. Khi cluster bận, ứng dụng nhận 429 và một số request bị timeout. Một job khác dùng Bulk API để cập nhật 5.000 sản phẩm mỗi batch.

Hãy thực hiện các nhiệm vụ sau trong môi trường lab:

1. Cấu hình connect timeout, socket timeout và connection request timeout cho Java client. Giải thích từng timeout bao phủ giai đoạn nào.
2. Đo p50/p95/p99 của endpoint và ước lượng ngân sách dành cho Elasticsearch sau khi trừ thời gian xử lý ứng dụng.
3. Tạo retry policy tối đa ba lần thử, exponential backoff và jitter. Chỉ cho phép retry các lỗi tạm thời đã phân loại.
4. Tạo một test trả 429 hai lần rồi thành công; xác nhận thời gian chờ tăng và tổng thời gian vẫn nằm trong deadline.
5. Tạo test trả 400, 401 và 403; xác nhận ứng dụng không retry.
6. Gửi một lệnh index với ID xác định, làm mất response sau khi server commit rồi retry. Kiểm tra document không bị nhân đôi.
7. Thử một lệnh update tăng counter và chứng minh vì sao retry mù có thể tăng counter hai lần. Thiết kế cách xử lý idempotent.
8. Cấu hình circuit breaker với cửa sổ đo, minimum calls, failure threshold và HALF_OPEN probes. Làm backend lỗi liên tục rồi khôi phục.
9. Tạo tải đồng thời vượt giới hạn Bulkhead và xác nhận request bị từ chối có kiểm soát.
10. Với Bulk API, tạo batch có một số item 429 và một số item thành công; chỉ retry item phù hợp và đối soát kết quả cuối cùng.
11. Xuất metric latency, retry, circuit breaker, bulkhead và tỷ lệ fallback; tạo dashboard quan sát.

**Câu hỏi tự kiểm tra**

1. Connect timeout khác response timeout và application deadline ở điểm nào?
2. Vì sao Elasticsearch khuyến nghị tránh response timeout ngắn trong HTTP client?
3. `maxAttempts: 3` có nghĩa là ba lần retry hay ba lần thử tổng cộng?
4. Vì sao HTTP 429 cần backoff thay vì retry ngay lập tức?
5. Những thao tác ghi nào thường không an toàn khi retry sau timeout?
6. Circuit breaker có giới hạn số request đang chạy đồng thời không? Cơ chế nào đảm nhiệm việc đó?
7. Vì sao cần phân biệt circuit breaker ở ứng dụng với circuit breaker bảo vệ heap của Elasticsearch?
8. Khi circuit breaker OPEN, loại fallback nào có thể phù hợp cho thao tác đọc và thao tác ghi?
9. Vì sao không nên đặt retry policy độc lập ở mọi tầng của hệ thống?
10. Cần kiểm tra dữ liệu nào để biết một request ghi đã commit trước khi client timeout?

## 13. Tài liệu tham khảo

- [Elasticsearch HTTP client configuration](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/networking-settings#http-client-configuration) — khuyến nghị về response timeout, retry và TCP keepalive.
- [Elasticsearch Java REST 5 client: configuring timeouts](https://www.elastic.co/docs/reference/elasticsearch/clients/java/transport/rest5-client/config/timeouts) — connect, socket, response và connection request timeout.
- [Elasticsearch Java client known issues](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/known-issues) — các phiên bản bị ảnh hưởng khi cấu hình timeout theo request.
- [Spring Data Elasticsearch: client configuration](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/clients.html) — cấu hình connect/socket timeout và callback cho client.
- [Resilience4j Retry](https://resilience4j.readme.io/docs/retry) — giới hạn attempts, exception predicate và interval function.
- [Resilience4j CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker) — trạng thái, sliding window, failure rate và slow-call rate.
- [Resilience4j TimeLimiter](https://resilience4j.readme.io/docs/timeout) — giới hạn thời gian cho `Future` và `CompletionStage`.
- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — Java client đồng bộ/bất đồng bộ và transport layer.
