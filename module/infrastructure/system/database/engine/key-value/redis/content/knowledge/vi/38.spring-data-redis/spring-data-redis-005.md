# ReactiveRedisTemplate và quy tắc không chặn luồng

`ReactiveRedisTemplate` cung cấp thao tác Redis dưới dạng `Mono` và `Flux`. Thay vì giữ một thread Java chờ từng phản hồi mạng, ứng dụng mô tả chuỗi xử lý để dữ liệu và tín hiệu hoàn tất được truyền tới bước tiếp theo. Mô hình này phù hợp với một luồng xử lý có I/O bất đồng bộ xuyên suốt, chẳng hạn một API Spring WebFlux dùng Redis và một nguồn dữ liệu reactive.

Trả về `Mono` chưa đủ để bảo đảm không chặn. Một lời gọi JDBC, `Thread.sleep()`, `Future.get()` hoặc `.block()` nằm trong chuỗi vẫn có thể giữ thread I/O và làm nhiều request khác cùng chậm. Cần hiểu lúc nào lệnh được thực thi, ai subscribe, bước nào có thể chặn và cách giới hạn số thao tác đang bay.

Các ví dụ dùng Spring Data Redis 3.2, Reactor và Lettuce làm mốc API. Chúng tập trung vào cấu trúc thực thi và ranh giới tài nguyên, không giả định mọi dòng thư viện có cùng cấu hình mặc định.

## 1. Mono, Flux và một lệnh Redis

Các thao tác thường có hình dạng:

| API | Kiểu kết quả | Ý nghĩa |
|---|---|---|
| `opsForValue().get(key)` | `Mono<V>` | Không có hoặc có một value |
| `opsForValue().set(key, value)` | `Mono<Boolean>` | Kết quả hoàn tất lệnh ghi |
| Các thao tác nhiều phần tử | `Flux<T>` hoặc Mono chứa tập kết quả theo API | Một chuỗi kết quả cần xử lý demand và lỗi |

Một `Mono` không phải bản thân dữ liệu. Nó biểu diễn một phép tính có thể phát ra value, hoàn tất không có value hoặc kết thúc bằng lỗi.

```text
Mono<String>
    -> onNext(value), rồi onComplete
hoặc
    -> onComplete không có value
hoặc
    -> onError(error)
```

Reactive Streams không truyền `null` như một phần tử. Cache miss thường được biểu diễn bằng một Mono hoàn tất rỗng, khác với lỗi kết nối và khác với chuỗi rỗng đã được lưu.

Không dùng `Mono.just(null)` hoặc trả `null` từ một hàm `map` để biểu diễn cache miss. Nếu custom deserializer không thể tạo ra một value hợp lệ, cần xử lý theo hợp đồng dữ liệu, không biến byte hỏng thành một phần tử null.

## 2. Hạ tầng kết nối reactive

Với dự án đã dùng BOM hoặc dependency management của Spring Boot:

```kotlin
implementation("org.springframework.boot:spring-boot-starter-data-redis-reactive")
```

Đường kết nối reactive của Spring Data Redis dùng implementation hỗ trợ API đó; Lettuce là lựa chọn tương ứng trong ví dụ. Không thay sang một client chỉ có API đồng bộ rồi giả định template vẫn giữ cùng mô hình I/O.

Có thể cấu hình một template String rõ ràng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.core.ReactiveRedisTemplate;
import org.springframework.data.redis.serializer.RedisSerializationContext;

@Configuration(proxyBeanMethods = false)
public class ReactiveRedisConfiguration {
    @Bean("reactiveTextRedisTemplate")
    ReactiveRedisTemplate<String, String> reactiveTextRedisTemplate(
            ReactiveRedisConnectionFactory connectionFactory) {
        return new ReactiveRedisTemplate<>(
                connectionFactory,
                RedisSerializationContext.string());
    }
}
```

Một `ReactiveStringRedisTemplate` cũng là lựa chọn thuận tiện cho dữ liệu String. Với DTO, cần định nghĩa serialization context phù hợp; generic type không tự chọn JSON.

Factory, client và template nên có vòng đời cấp ứng dụng do container quản lý. Không tạo chúng trong mỗi subscription hoặc mỗi request. Service dùng bean được inject không tự đóng factory sau một lần đọc.

## 3. Tạo chuỗi khác với thực thi chuỗi

Phần lớn các thao tác được mô tả dưới dạng publisher và được thực hiện khi có subscription. Trong WebFlux, framework subscribe vào publisher mà controller trả về.

```java
Mono<String> result = redis.opsForValue().get("product:815:name");
```

Dòng này không có nghĩa caller đã có tên sản phẩm. Nó tạo một chuỗi cần được nối vào luồng xử lý cuối cùng.

Hệ quả quan trọng là một publisher có thể được subscribe nhiều lần. Với nguồn có tác dụng phụ, mỗi lần subscribe hoặc retry có thể thực hiện lại thao tác. Không coi một biến `Mono` như một future đã chạy đúng một lần trừ khi đã chủ động thiết kế cơ chế chia sẻ/caching và hiểu hệ quả của nó.

### 3.1. Trả publisher ra biên ứng dụng

Một controller có thể trả chuỗi trực tiếp:

```java
@GetMapping("/products/{id}/cached-name")
Mono<ResponseEntity<String>> cachedName(@PathVariable String id) {
    return cache.findName(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
}
```

`cache.findName` trả `Mono<String>`. Các annotation và `ResponseEntity` thuộc Spring Web. Framework quản lý subscription và truyền tín hiệu lỗi hoặc hoàn tất tới phản hồi HTTP.

Không gọi `subscribe()` trong service chỉ để “cho Redis chạy”, rồi trả một Mono rỗng hoặc trả thành công ngay. Subscription tách rời có thể tiếp tục sau khi request bị hủy, mất liên hệ lỗi và không còn nằm trong ranh giới hoàn tất mà caller đang chờ.

Một bộ xử lý nền có thể là nơi sở hữu subscription, nhưng phải có vòng đời, giới hạn tải, xử lý lỗi và shutdown rõ ràng. Nó là một biên ứng dụng có chủ sở hữu, không phải lý do để subscribe tùy ý trong mọi phương thức.

## 4. map, flatMap và then diễn đạt các phụ thuộc khác nhau

| Operator | Khi dùng | Điều cần nhớ |
|---|---|---|
| `map` | Biến đổi value bằng hàm trả value thường | Hàm không nên thực hiện I/O blocking |
| `flatMap` | Bước tiếp theo trả Mono/Publisher | Nối bước bất đồng bộ vào cùng chuỗi |
| `switchIfEmpty` | Chọn nguồn thay thế nếu không có value | Cache miss khác với error |
| `then` | Đợi nguồn hoàn tất rồi chạy bước tiếp theo | Bỏ value trước đó |
| `thenReturn` | Đợi hoàn tất rồi phát một value đã có | Hữu ích khi cần hoàn tất ghi trước khi trả dữ liệu |

Sai về cấu trúc:

```java
Mono<Mono<Boolean>> nested = redis.opsForValue()
        .get(sourceKey)
        .map(value -> redis.opsForValue().set(targetKey, value));
```

`map` ở đây tạo một publisher nằm bên trong value, không tự nối bước ghi vào chuỗi như ý định.

Dùng:

```java
Mono<Boolean> copied = redis.opsForValue()
        .get(sourceKey)
        .flatMap(value -> redis.opsForValue().set(targetKey, value));
```

Nếu nguồn rỗng, hàm `flatMap` không chạy. Nếu cần một kết quả riêng cho trường hợp không có key, xử lý rõ bằng `switchIfEmpty`, `defaultIfEmpty` hoặc hợp đồng kết quả phù hợp.

Không dùng `doOnNext(value -> save(value).subscribe())` để tạo phụ thuộc. `doOnNext` phù hợp cho quan sát ngắn như ghi metric, không thay thế một bước I/O phải được chờ trong chuỗi.

## 5. Cache-aside bằng chuỗi reactive

Giả sử `ReactiveProductSource.findName(id)` là một nguồn thực sự trả Mono mà không gọi I/O blocking ngay tại lúc tạo publisher.

```java
interface ReactiveProductSource {
    Mono<String> findName(String id);
}
```

Một luồng cache-aside tối thiểu:

```java
Mono<String> findName(String id) {
    String key = "catalog:v1:name:" + id;

    return redis.opsForValue().get(key)
            .switchIfEmpty(Mono.defer(() ->
                    source.findName(id)
                            .flatMap(name -> redis.opsForValue()
                                    .set(key, name, Duration.ofMinutes(5))
                                    .thenReturn(name))));
}
```

`Mono.defer` làm nhánh nguồn được tạo lúc cần thực thi, thay vì thực hiện công việc sớm trong quá trình dựng chuỗi. `flatMap` nối bước ghi cache, còn `thenReturn` chỉ trả tên sau khi bước ghi hoàn tất.

Ví dụ này truyền lỗi ghi cache về caller. Nếu cache là tùy chọn, cần đặt chính sách lỗi hẹp hơn ở đúng thao tác cache; không dùng một `onErrorResume` bao ngoài để nuốt cả lỗi của nguồn sự thật.

Ví dụ một chính sách chỉ bỏ qua lỗi kết nối Redis khi đọc cache:

```java
Mono<String> cached = redis.opsForValue().get(key)
        .onErrorResume(RedisConnectionFailureException.class, error -> {
            recordCacheReadFailure(error);
            return Mono.empty();
        });
```

Các API ghi metric trong ví dụ là đại diện cho thành phần của ứng dụng. Lỗi serialization, sai kiểu key hoặc lỗi quyền không mặc nhiên được coi là cache miss. Timeout cũng cần được phân loại theo chính sách, không phải mọi lỗi đều là lỗi kết nối cùng loại.

Nếu muốn bỏ qua một lỗi ghi cache có thể chấp nhận, đặt nhánh xử lý ngay trên publisher ghi cache, ghi metric rồi trả kết quả nguồn theo hợp đồng. Không để một lỗi ở `source.findName` bị đổi thành phản hồi thành công giả.

### 5.1. Cache stampede vẫn tồn tại

Nhiều request cùng miss có thể đồng thời gọi nguồn dữ liệu. Reactive không tự gộp chúng theo key và cũng không tạo distributed lock.

Operator `cache()` của Reactor là cache kết quả publisher trong bộ nhớ theo chính sách của operator; nó không ghi vào Redis và không tự hợp nhất các instance ứng dụng. Dùng nó tùy tiện còn có thể giữ kết quả rỗng hoặc lỗi theo cách không mong muốn.

Cần thiết kế riêng TTL, giới hạn tải nguồn, cơ chế phối hợp theo key hoặc stale data nếu nghiệp vụ cần. Không tăng vô hạn concurrency chỉ vì các lời gọi đều trả Mono.

## 6. Những lời gọi không được đặt trên thread I/O

Các ví dụ dễ gây blocking gồm:

```java
String value = redis.opsForValue().get(key).block();
Thread.sleep(1000);
Result row = jdbcRepository.findById(id);
Result response = blockingHttpClient.call();
future.get();
```

Vấn đề không chỉ là tên phương thức. Một hàm `decodeAndEnrich` gọi cơ sở dữ liệu đồng bộ bên trong `map` vẫn là blocking dù tên không thể hiện điều đó.

Một thread I/O thường phục vụ nhiều connection hoặc request. Khi bị giữ để chờ một thao tác, các tác vụ khác cùng dùng thread đó cũng có thể chậm. Độ trễ tăng không nhất thiết đến từ Redis.

### 6.1. Mono.just không trì hoãn một lời gọi blocking

```java
Mono<Result> result = Mono.just(blockingRepository.load(id));
```

Java phải chạy `load(id)` trước khi gọi `Mono.just`. Công việc blocking đã xảy ra trên thread hiện tại.

Cách bọc một ranh giới legacy có chủ đích:

```java
Mono<Result> result = Mono
        .fromCallable(() -> blockingRepository.load(id))
        .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` trì hoãn lời gọi; `subscribeOn` đưa việc thực thi nguồn đó tới scheduler phù hợp hơn với tác vụ blocking. Cách này cô lập một ranh giới đồng bộ, không biến JDBC hoặc HTTP client cũ thành I/O không chặn.

Scheduler và downstream vẫn có giới hạn. Phải kiểm soát số tác vụ, hàng đợi và deadline; nếu gửi nhiều hơn năng lực cơ sở dữ liệu, việc chuyển thread chỉ đổi nơi chờ.

Không sửa bằng cách đặt `publishOn` sau `Mono.just(blockingCall())`: lời gọi đã chạy trước khi publisher được tạo.

## 7. subscribeOn và publishOn

Hai operator có vai trò khác nhau:

| Operator | Tác động khái niệm |
|---|---|
| `subscribeOn` | Chọn nơi thực hiện subscription và nguồn theo quy tắc của Reactor |
| `publishOn` | Chuyển nơi xử lý các tín hiệu ở phần downstream sau điểm đó |

Với Redis reactive vốn đã dùng I/O bất đồng bộ, không cần đặt mọi lệnh lên bounded elastic. Việc chuyển scheduler không cần thiết tạo thêm chi phí và làm luồng khó quan sát.

Với một bước CPU nặng, có thể chuyển phần biến đổi sang executor hoặc scheduler có giới hạn phù hợp. Với một bước blocking legacy, đặt ranh giới rõ bằng `fromCallable` và scheduler thích hợp.

Không dùng scheduler như một lời hứa rằng mọi toán tử phía trên và phía dưới đều được cách ly. Cần nhìn vị trí operator và hành vi của nguồn. Những callback của client hoặc operator có thể chạy trên thread thực hiện tín hiệu hoàn tất.

Metric và log trong `doOnNext`, `doOnError` cũng cần ngắn. Một logger đồng bộ chậm hoặc một API báo lỗi qua mạng có thể trở thành điểm chặn nếu được gọi trực tiếp trên thread I/O.

## 8. Giới hạn concurrency và demand

Ví dụ đọc nhiều ID:

```java
Flux<String> names = Flux.fromIterable(productIds)
        .flatMap(id -> cache.findName(id), 32);
```

Giới hạn 32 điều khiển mức đồng thời của các publisher bên trong cho subscription đó. Nó không phải một trần toàn ứng dụng. Nếu có 1.000 request độc lập cùng chạy đoạn này, tổng thao tác vẫn có thể lớn.

Cần xét:

- Giới hạn số request hoặc job đang hoạt động.
- Concurrency cho từng batch và toàn dịch vụ khi cần.
- Năng lực connection, hàng đợi client và downstream.
- Kích thước payload và kết quả đang được giữ.
- Hành vi khi quá tải: giảm tốc, từ chối hoặc chuyển việc bền vững.

Reactive backpressure không đồng nghĩa Redis có thể hủy tức thì mọi lệnh đã gửi hoặc không còn bộ đệm. Một `onBackpressureBuffer` không giới hạn chỉ chuyển áp lực thành tăng bộ nhớ.

`limitRate` điều chỉnh cách yêu cầu dữ liệu ở một đoạn chuỗi, không tự là một bộ giới hạn lệnh Redis theo giây cho mọi nguồn. Nếu cần hạn mức QPS, phải thiết kế cơ chế đó riêng.

### 8.1. Thứ tự phát kết quả và thứ tự tác dụng phụ

`flatMap` cho phép các tác vụ hoàn tất không theo thứ tự đầu vào. `concatMap` xử lý lần lượt các publisher bên trong theo cách phù hợp khi cần nối tuần tự.

`flatMapSequential` có thể giữ thứ tự phát kết quả trong khi vẫn thực thi các publisher đồng thời. Vì thế nó không tự bảo đảm tác dụng phụ của bản ghi 1 xảy ra trước bản ghi 2.

Nếu cần thứ tự nghiệp vụ theo đơn hàng, phải giữ thứ tự thực thi theo thực thể hoặc kiểm tra phiên bản. Không chỉ nhìn thứ tự response cuối cùng.

## 9. Timeout, retry và tác dụng phụ

Một phép đọc có thể được thiết kế retry có giới hạn:

```java
Mono<String> readWithBudget(String key) {
    return Mono.defer(() -> redis.opsForValue().get(key))
            .timeout(Duration.ofMillis(150))
            .retryWhen(Retry.backoff(2, Duration.ofMillis(20))
                    .maxBackoff(Duration.ofMillis(80))
                    .filter(this::isTransientReadFailure))
            .timeout(Duration.ofMillis(500));
}
```

Ví dụ dùng `reactor.util.retry.Retry`. Hàm phân loại lỗi phải được ứng dụng định nghĩa; không retry lỗi quyền, sai kiểu hoặc dữ liệu không đọc được như thể chúng đều là gián đoạn tạm thời.

Timeout trước `retryWhen` áp dụng cho từng lần thử trong cấu trúc này. Timeout phía ngoài đặt thêm ngân sách tổng. Các giá trị chỉ minh họa vị trí operator và cần khớp timeout client, SLO và tải thực.

Retry là subscribe lại nguồn. Với `GET`, điều đó thường có thể chấp nhận theo hợp đồng đọc. Với `INCR`, `LPUSH`, một script ghi hoặc một workflow thanh toán, subscribe lại có thể áp dụng tác dụng phụ lần nữa.

```text
Client gửi INCR
Redis tăng thành công
Phản hồi bị mất
Client timeout rồi retry
Redis tăng lần hai
```

Cần operation ID, tính idempotent hoặc đối soát khi kết quả chưa rõ. Timeout hoặc cancel ở Reactor không tự rollback lệnh Redis đã được gửi.

Khi HTTP client ngắt kết nối, WebFlux có thể hủy subscription. Điều đó không chứng minh mọi thay đổi phía Redis đã bị ngăn lại. Thiết kế ghi phải an toàn cả khi caller không còn chờ kết quả.

## 10. Không tách rời xử lý và xác nhận thông điệp

Với Streams, một handler nên nối trách nhiệm xử lý và xác nhận:

```java
Mono<Void> processRecord(StreamRecord record) {
    return handleIdempotentlyAndCommit(record)
            .then(acknowledge(record))
            .then();
}
```

Các kiểu và phương thức trong ví dụ là giả mã tầng ứng dụng. `handleIdempotentlyAndCommit` chỉ hoàn tất sau điều kiện commit đã định; `acknowledge` trả publisher cho thao tác xác nhận.

Sai về trách nhiệm:

```java
handleIdempotentlyAndCommit(record).subscribe();
return acknowledge(record).then();
```

Ở cách sai, xác nhận có thể hoàn tất trước nghiệp vụ. Nếu tiến trình chết hoặc handler lỗi, group có thể không còn đường giao lại tự động cho công việc chưa hoàn tất.

Một `doFinally` cũng không phải vị trí xác nhận mặc định, vì nó chạy cho cả hoàn tất, lỗi hoặc cancel theo tín hiệu tương ứng. Dùng nó để giải phóng tài nguyên hoặc ghi quan sát phù hợp, không để khẳng định nghiệp vụ thành công.

Nếu xử lý thành công nhưng xác nhận thất bại, thông điệp có thể được giao lại. Idempotency vẫn cần thiết trong mô hình reactive giống như mô hình đồng bộ.

## 11. Lệnh Redis blocking khác với chặn thread Java

Một lệnh `XREADGROUP BLOCK` có thể được client hỗ trợ qua API bất đồng bộ, không buộc một thread ứng dụng ngồi đợi phản hồi. Tuy nhiên, ở phía Redis, connection đó vẫn đang chờ dữ liệu theo ngữ nghĩa lệnh.

Do đó, tránh dùng tùy tiện cùng một đường connection cho vòng đọc chờ dài và các lệnh ngắn cần độ trễ thấp. Tài nguyên dành cho reader, timeout Redis, timeout client và cách dừng reader cần được quản lý theo khả năng của client và framework.

Không suy luận rằng vì phương thức trả `Flux` nên số vòng đọc blocking hoặc số connection có thể tăng vô hạn. Giới hạn subscription và phân vùng là một phần của thiết kế.

Nếu consumer chết, pending không tự được thu hồi chỉ bằng một subscription mới đọc `>`. Vẫn cần đường quan sát pending, claim và xử lý lại an toàn.

## 12. Context và transaction không tự theo ThreadLocal

Chuỗi reactive có thể đổi thread trong quá trình xử lý. Trạng thái đặt vào ThreadLocal theo mô hình request đồng bộ không tự là nơi giữ context đáng tin cậy cho mọi bước.

Reactor Context và các cơ chế tích hợp tracing/security của framework giúp truyền ngữ cảnh theo subscription. Cần dùng cơ chế được framework hỗ trợ thay vì tự giữ ID người dùng hoặc correlation ID trong một biến thread-local rồi giả định nó luôn có mặt.

Tương tự, một transaction manager đồng bộ dựa vào thread không tự bao trùm toàn bộ publisher được trả về sau khi phương thức Java đã kết thúc. Transaction reactive cần manager và phạm vi reactive tương ứng.

Một transaction trong cơ sở dữ liệu reactive cũng không tự trở thành transaction nguyên tử với Redis. Việc dùng `TransactionalOperator` hoặc annotation phải được hiểu theo resource manager thực sự tham gia, không dựa vào việc mọi thao tác đều trả Mono.

Với workflow cần Redis và cơ sở dữ liệu cùng thay đổi, phải có thiết kế idempotency, outbox hoặc cơ chế phục hồi thích hợp. Reactive thay đổi cách chờ và phối hợp I/O, không xóa ranh giới transaction giữa các hệ thống.

## 13. Phân loại lỗi và giữ tín hiệu hoàn tất trung thực

Các nhóm lỗi nên được phân biệt:

| Nhóm lỗi | Hướng xử lý |
|---|---|
| Cache miss | Nhánh nguồn thay thế theo nghiệp vụ |
| Mất kết nối tạm thời | Retry hoặc fallback có giới hạn nếu được phép |
| Timeout chưa rõ kết quả ghi | Idempotency hoặc đối soát |
| Sai kiểu hoặc lỗi serializer | Sửa hợp đồng dữ liệu, ghi nhận rõ |
| Lỗi quyền hoặc xác thực | Sửa cấu hình/credential, không retry nóng |
| Lỗi nghiệp vụ | Trả kết quả hoặc lỗi miền đã định nghĩa |
| Quá tải executor hoặc giới hạn concurrency | Từ chối hoặc giảm tốc theo chính sách |

Không dùng `onErrorResume(error -> Mono.empty())` trên mọi chuỗi để làm dashboard hết lỗi. Caller sẽ không phân biệt không có dữ liệu với không thể đọc dữ liệu.

`onErrorContinue` không phải cơ chế phục hồi tổng quát cho mọi operator. Nếu cần xử lý từng phần tử độc lập, đặt phạm vi xử lý lỗi ngay tại thao tác của phần tử đó, giữ được ID và kết quả thất bại theo hợp đồng.

Với `doOnSuccess` của Mono, hoàn tất rỗng cũng có thể gọi callback với giá trị null. Không đếm mọi lần callback này chạy là một cache hit. `doOnNext` phù hợp hơn để đếm một value thực sự được phát; số liệu lỗi và hoàn tất rỗng cần được ghi riêng.

## 14. Quan sát một luồng reactive

Các chỉ số hữu ích gồm:

- Số request hoặc subscription đang hoạt động.
- Số thao tác Redis đang bay và số phần tử chờ xử lý.
- Độ trễ đầu cuối, độ trễ Redis và thời gian xử lý downstream.
- Số retry, timeout, cancel và lỗi theo nhóm.
- Mức dùng scheduler cho các ranh giới blocking đã cho phép.
- Số tác vụ bị từ chối, hàng đợi và thời gian chờ executor.
- Cache hit, miss và lỗi đọc/ghi cache theo chính sách.
- Với Streams, pending, tốc độ hoàn tất nghiệp vụ và lỗi ack sau commit.

Nếu Redis thực thi nhanh nhưng API chậm, xem thread I/O bị giữ, callback nặng, hàng đợi scheduler hoặc downstream. Mô hình reactive không loại bỏ nhu cầu phân tích từng khoảng thời gian.

Không dùng event ID làm label metric không giới hạn. Đưa định danh từng công việc vào log hoặc trace theo cơ chế context, còn metric dùng tập nhãn có giới hạn.

## 15. Kiểm chứng quy tắc không chặn

Có thể dùng StepVerifier ở biên kiểm thử để subscribe và xác minh tín hiệu:

```java
StepVerifier.create(cache.findName("815"))
        .expectNext("Keyboard")
        .verifyComplete();
```

Ví dụ giả định dữ liệu thử đã được chuẩn bị và dùng `reactor.test.StepVerifier`. Cần kiểm tra nhiều hơn trường hợp có value:

1. Key không tồn tại tạo nhánh rỗng hoặc fallback đúng.
2. Lỗi kết nối không bị biến thành cache miss ngoài chính sách.
3. Nhánh ghi phải hoàn tất trước khi trả thành công nếu hợp đồng yêu cầu.
4. Một future hoặc publisher không bị subscribe tách rời trong service.
5. Một nguồn legacy blocking chỉ chạy trên ranh giới scheduler đã quy định.
6. Concurrency không vượt giới hạn dưới tải nhiều request cùng lúc.
7. Timeout ghi không tạo retry gây lặp tác dụng phụ.
8. Cancel không bị hiểu là rollback Redis.
9. Ack của Streams chỉ được gửi sau commit hoặc chuyển giao bền vững.
10. Payload không hợp lệ và lỗi serializer được báo đúng, không phát null.

Ở test hoặc một chương trình đồng bộ có chủ đích, việc chờ kết quả có thể được cho phép tại biên phù hợp. Điều cần tránh là đưa `.block()` vào đường xử lý dùng event loop rồi coi đó là một lời gọi reactive bình thường.

Một luồng ReactiveRedisTemplate tốt giữ toàn bộ phụ thuộc bất đồng bộ trong cùng chuỗi, không chặn thread I/O, giới hạn số công việc và phản ánh trung thực lỗi cùng trạng thái hoàn tất. Những quy tắc này giúp tận dụng I/O không chặn mà vẫn giữ rõ trách nhiệm dữ liệu, retry và phục hồi của hệ thống Redis.