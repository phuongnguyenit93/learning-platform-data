# Lệnh đồng bộ, bất đồng bộ và luồng phản ứng

## Mục tiêu và phạm vi

Trong chương **Java và máy khách**, bài này giải thích ba cách gọi Redis từ Java: đồng bộ, bất đồng bộ và reactive. Khác biệt chính nằm ở cách chờ kết quả, ghép các bước, truyền lỗi và kiểm soát lượng công việc đang chạy. Chúng không làm thay đổi semantics của các lệnh Redis như `GET`, `SET`, `INCR` hay `XADD`.

Sau bài học, bạn có thể:

- Chọn kiểu API phù hợp với mô hình thực thi của ứng dụng.
- Phân biệt việc tạo một future, tạo một publisher và thực sự gửi lệnh.
- Nối các lệnh có phụ thuộc mà không chặn event loop.
- Xử lý giá trị thiếu, lỗi, timeout, retry và vòng đời connection đúng phạm vi.
- Giới hạn concurrency thay vì tạo vô hạn request đang chờ.

Ví dụ thống nhất dùng **Lettuce**, một Java client hỗ trợ cả ba kiểu API. Nhờ vậy, có thể so sánh mô hình thực thi mà không đồng thời đổi thư viện. Các client khác hoặc framework như Spring Data Redis có lớp trừu tượng riêng, cần đối chiếu API tương ứng. Xem [Lettuce guide](https://redis.io/docs/latest/develop/clients/lettuce/).

## 1. Cùng một GET, ba cách nhận kết quả

Giả sử Redis chứa tên người dùng ở khóa `demo:{profile}:42:name`.

| Kiểu API | Dạng kết quả điển hình | Luồng gọi có chờ kết quả không? | Cách ghép bước tiếp theo |
|---|---|---|---|
| Đồng bộ | `String`, `Long`, collection | Có | Câu lệnh Java tiếp theo |
| Bất đồng bộ | `RedisFuture<T>`, `CompletionStage<T>` | Không, nếu không gọi phương thức chờ | `thenApply`, `thenCompose`, `thenCombine` |
| Reactive | `Mono<T>`, `Flux<T>` | Không, nếu giữ chuỗi không blocking | `map`, `flatMap`, `then`, `concatMap` |

```text
Đồng bộ:
caller -> gửi GET -> chờ phản hồi -> nhận String -> tiếp tục

Bất đồng bộ:
caller -> gọi GET -> nhận future -> làm việc khác
                            -> khi hoàn tất, chạy bước phụ thuộc

Reactive:
caller -> dựng publisher -> trả publisher cho tầng gọi
subscriber -> đăng ký và tạo demand -> thực hiện -> nhận tín hiệu kết quả
```

Cả ba vẫn phải qua encoding, connection, network, Redis và decoding. Bất đồng bộ không làm một lệnh xử lý nặng trên Redis tự biến thành nhẹ. Reactive cũng không đồng nghĩa mọi phép biến đổi đều chạy trên thread mới.

### Hai loại blocking khác nhau

- **Blocking ở caller:** `sync.get(...)`, `future.get()`, `join()` hoặc `Mono.block()` giữ luồng gọi để chờ.
- **Lệnh blocking ở Redis:** `BLPOP`, `BLMOVE`, `XREAD ... BLOCK` có thể giữ connection chờ điều kiện tại server.

Gọi `BLPOP` bằng async API tránh chặn caller trong lúc chờ, nhưng connection vẫn đang phục vụ một lệnh blocking. Các lệnh khác trên connection đó có thể bị ảnh hưởng. Không dùng hai nghĩa “blocking” thay thế cho nhau.

## 2. Môi trường và cách lấy API

### 2.1. Mốc thư viện minh họa

Các ví dụ sử dụng Java 17 trở lên và API Lettuce 7.9.0.RELEASE. Phần reactive dùng Reactor Core; dưới đây là một mốc dependency được pin để minh họa, không phải yêu cầu luôn dùng phiên bản này cho mọi dự án:

```xml
<dependencies>
    <dependency>
        <groupId>io.lettuce</groupId>
        <artifactId>lettuce-core</artifactId>
        <version>7.9.0.RELEASE</version>
    </dependency>
    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-core</artifactId>
        <version>3.8.7</version>
    </dependency>
</dependencies>
```

Nếu dự án dùng BOM của framework, chọn bộ phiên bản tương thích theo BOM và kiểm tra dependency tree thay vì ghi đè rời rạc. Ví dụ API được đối chiếu với [hướng dẫn Lettuce](https://redis.io/docs/latest/develop/clients/lettuce/) và [nguồn cấu hình dự án Lettuce](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/pom.xml).

Từ Lettuce 7.8, accessor `reactive()` được đánh dấu deprecated, thay bằng `commands(RedisReactiveCommands.factory())`. Các ví dụ trong bài dùng cách mới; xem [Lettuce Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/).

### 2.2. Một connection, các giao diện khác nhau

```java
RedisCommands<String, String> sync = connection.sync();
RedisAsyncCommands<String, String> async = connection.async();
RedisReactiveCommands<String, String> reactive =
    connection.commands(RedisReactiveCommands.factory());
```

Lấy một giao diện không có nghĩa mở thêm connection. Đây là các cách tương tác với connection đã có. Không suy ra rằng dùng cả sync và reactive sẽ tạo hai đường mạng độc lập. Tham chiếu API nằm trong [StatefulRedisConnection](https://raw.githubusercontent.com/redis/lettuce/7.9.0.RELEASE/src/main/java/io/lettuce/core/api/StatefulRedisConnection.java).

Đối với lệnh thông thường, Lettuce hỗ trợ chia sẻ connection theo thiết kế của thư viện. Các thao tác có trạng thái như transaction, đổi database, điều khiển flush và lệnh Redis blocking cần cách ly hoặc điều phối riêng. Xem [Lettuce Asynchronous API](https://redis.github.io/lettuce/user-guide/async-api/).

## 3. API đồng bộ: dễ theo dõi dòng điều khiển

### 3.1. Gọi lệnh và kiểm tra kết quả

```java
String status = sync.set(
    "demo:{profile}:42:name",
    "Ada",
    SetArgs.Builder.ex(60)
);

String name = sync.get("demo:{profile}:42:name");
if (name == null) {
    System.out.println("Không có dữ liệu");
} else {
    System.out.println(name);
}
```

`SET` kèm `EX` ghi giá trị và đặt TTL trong cùng một lệnh. Không cần tách `SET` và `EXPIRE` rồi để một lỗi giữa hai lệnh tạo khóa không hết hạn. Semantics của tùy chọn được mô tả tại [SET](https://redis.io/docs/latest/commands/set/).

Luồng gọi chờ từng kết quả, nên dễ viết theo trình tự: kiểm tra đầu vào, gọi Redis, xử lý kết quả và bắt exception. Đây có thể là lựa chọn tốt cho công cụ quản trị, batch vừa phải hoặc ứng dụng imperative.

### 3.2. Chi phí chờ không chỉ là thời gian Redis chạy lệnh

Thời gian caller bị giữ có thể gồm:

```text
chờ tài nguyên ở client
+ encode và gửi
+ network
+ chờ và thực thi tại Redis
+ nhận và decode
+ lập lịch đánh thức caller
```

Vòng lặp đồng bộ gọi một GET rồi mới gọi GET kế tiếp không chồng lấp thời gian chờ của các request đó. Tuy nhiên, không nên chỉ vì vậy mà đổi mọi thứ sang async: đôi khi dùng lệnh nhiều giá trị như `MGET`, đổi mô hình dữ liệu hoặc giảm số round trip đã đủ. Với Redis Cluster, còn phải xem giới hạn nhiều key và cách client phân phối lệnh. Xem [MGET](https://redis.io/docs/latest/commands/mget/).

### 3.3. Khi nào cách đồng bộ phù hợp?

Nếu tầng ứng dụng vốn đã chờ theo mô hình imperative và tải không gây cạn tài nguyên, sync thường dễ đọc và dễ vận hành. Với Java 21 trở lên, virtual thread có thể giảm chi phí giữ platform thread trong một số thiết kế, nhưng không giảm số lệnh, số byte hay tải lên Redis. Vẫn cần giới hạn concurrency và thời gian chờ.

Không gọi sync API ngay trên event loop của một hệ thống nonblocking rồi kỳ vọng rằng client bên dưới dùng Netty sẽ tự bảo vệ luồng gọi. Sync API có chủ đích chờ kết quả.

## 4. API bất đồng bộ: nhận handle trước, ghép kết quả sau

### 4.1. RedisFuture là gì?

```java
RedisFuture<String> future = async.get("demo:{profile}:42:name");
```

Với async API, gọi phương thức tạo và dispatch công việc qua client mà không chờ phản hồi Redis. `RedisFuture<T>` cung cấp khả năng chờ và ghép bước theo `CompletionStage<T>`. Không cần gọi `get()` để “khởi động” lệnh. Xem [Lettuce Asynchronous API](https://redis.github.io/lettuce/user-guide/async-api/).

Nếu ngay sau đó viết:

```java
String name = future.get();
```

caller lại bị chặn. Cách dùng này có thể có chủ đích ở ranh giới batch hoặc chương trình dòng lệnh, nhưng không còn giữ luồng gọi nonblocking tại chỗ đó.

### 4.2. Nối các lệnh có phụ thuộc bằng thenCompose

Muốn ghi xong rồi mới đọc:

```java
CompletionStage<String> savedName = async.set(
        "demo:{profile}:42:name",
        "Ada",
        SetArgs.Builder.ex(60)
    )
    .thenCompose(ignored -> async.get("demo:{profile}:42:name"));
```

`thenCompose` dùng khi bước tiếp theo cũng trả về một stage. Nếu dùng `thenApply` để trả về một future, kiểu kết quả sẽ bị lồng, chẳng hạn `CompletionStage<RedisFuture<String>>`, và việc ghép lỗi hoặc hoàn tất trở nên khác với điều thường mong muốn.

Chuỗi trên điều khiển phụ thuộc ở client. Nó không làm `SET` và `GET` thành transaction: một client khác vẫn có thể ghi vào key giữa hai lệnh.

### 4.3. Ghép các lệnh độc lập

```java
RedisFuture<String> nameFuture =
    async.get("demo:{profile}:42:name");
RedisFuture<String> cityFuture =
    async.get("demo:{profile}:42:city");

CompletionStage<String> summary = nameFuture.thenCombine(
    cityFuture,
    (name, city) -> String.valueOf(name) + " / " + String.valueOf(city)
);
```

Hai lệnh được gọi trước khi chờ kết quả. Điều này cho phép có nhiều request đang bay, thường liên quan tới pipelining. Nó không chứng minh hai lệnh Redis được thực thi song song trên server và cũng không tạo một snapshot nguyên tử của hai giá trị.

Dùng `thenCombine` khi hai kết quả độc lập cùng cần để tính kết quả tiếp theo. Nếu bước B phải dựa vào giá trị của A, dùng chuỗi phụ thuộc thay vì phát B quá sớm.

### 4.4. Callback có thể chạy trên thread xử lý I/O

Lettuce thường hoàn tất future từ Netty event loop. Các callback không có hậu tố `Async` có thể chạy ngay trên thread hoàn tất hoặc, tùy thời điểm đăng ký, trên thread đang gắn callback. Không giả định mỗi callback có một worker riêng.

Một thao tác biến đổi nhỏ có thể dùng `thenApply`. Công việc blocking hoặc kéo dài cần executor phù hợp:

```java
CompletionStage<Profile> profile = async.get(key)
    .thenApplyAsync(this::decodeAndValidate, applicationExecutor);
```

`Profile`, `decodeAndValidate` và `applicationExecutor` là thành phần ứng dụng trong ví dụ. Executor cần có giới hạn và được quản lý vòng đời. Không mặc định common pool là nơi phù hợp cho mọi lời gọi database, file hoặc HTTP blocking.

Ngữ nghĩa của các bước `Async` và executor được mô tả trong [CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html).

### 4.5. Tránh chờ lồng trong callback

Cách dễ gây tắc hoặc deadlock trong ngữ cảnh event loop:

```java
CompletionStage<String> wrong = async.get(keyA)
    .thenApply(value -> async.get(keyB).toCompletableFuture().join());
```

Callback đang giữ một thread cần để xử lý phản hồi tiếp theo. Thay bằng nối stage:

```java
CompletionStage<String> better = async.get(keyA)
    .thenCompose(value -> async.get(keyB));
```

Nếu kết quả B cần giữ cả A, có thể chuyển thành một record hoặc một đối tượng chứa hai giá trị trong chuỗi; không cần chặn để lấy B.

## 5. Reactive: kết quả được biểu diễn bằng luồng tín hiệu

### 5.1. Mono và Flux

- `Mono<T>` biểu diễn tối đa một phần tử, hoàn tất rỗng hoặc lỗi.
- `Flux<T>` biểu diễn một chuỗi từ không đến nhiều phần tử, có thể hữu hạn hoặc tiếp diễn.

Reactive Streams có các tín hiệu `onNext`, `onComplete`, `onError` cùng cơ chế demand từ subscriber. Xem [Mono](https://projectreactor.io/docs/core/release/reference/coreFeatures/mono.html) và [Flux](https://projectreactor.io/docs/core/release/reference/coreFeatures/flux.html).

Đối với GET của Lettuce:

```java
Mono<String> name = reactive.get("demo:{profile}:42:name");
```

Việc tạo publisher của các lệnh thông thường là lazy: cần subscription và demand phù hợp để lệnh được thực thi. Không thấy tác động sau khi chỉ dựng chuỗi có thể là do chưa có ai subscribe.

Lưu ý phạm vi: không phải mọi publisher trong hệ sinh thái đều cold. Pub/Sub có nguồn sự kiện hot và semantics riêng. Không áp dụng quy tắc của GET cho mọi nguồn reactive mà không kiểm tra.

### 5.2. Giá trị không tồn tại là hoàn tất rỗng

| API GET | Không có key |
|---|---|
| Sync | Trả về `null` |
| Async | Future hoàn tất với `null` |
| Reactive | `Mono` hoàn tất không có `onNext` |

Reactive Streams không dùng một phần tử `null` để biểu diễn thiếu dữ liệu. Với reactive GET, không viết logic chờ `map(value -> value == null)` để xử lý cache miss; `map` không được gọi khi Mono rỗng. Semantics giá trị thiếu được mô tả trong [Lettuce Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/).

Dùng giá trị mặc định:

```java
Mono<String> displayedName = reactive.get(key)
    .defaultIfEmpty("<missing>");
```

Hoặc chuyển sang nguồn khác:

```java
Mono<String> name = reactive.get(key)
    .switchIfEmpty(Mono.defer(() -> loadNameFromDatabase(key)));
```

`loadNameFromDatabase` ở đây phải trả về `Mono<String>` theo hợp đồng ứng dụng. `defer` trì hoãn việc gọi hàm tạo fallback đến khi thực sự cần subscribe vào fallback.

### 5.3. Nối phụ thuộc và chọn operator

Ghi xong rồi đọc:

```java
Mono<String> savedName = reactive.set(
        key,
        "Ada",
        SetArgs.Builder.ex(60)
    )
    .then(reactive.get(key));
```

`then` chờ hoàn tất thành công của bước trước và chuyển sang publisher sau. Nếu bước ghi lỗi, bước đọc không chạy trong chuỗi này. Publisher GET được dựng trước nhưng vẫn cold, nên việc dựng nó chưa phải gửi GET.

| Operator | Mục đích |
|---|---|
| `map` | Biến đổi đồng bộ một giá trị thành giá trị khác |
| `flatMap` | Từ giá trị sang publisher và ghép kết quả |
| `then` | Bỏ giá trị trước, chờ hoàn tất rồi chạy bước sau |
| `switchIfEmpty` | Chuyển nguồn khi upstream hoàn tất rỗng |
| `onErrorResume` | Chọn một nguồn thay thế khi có lỗi |
| `doOnNext`, `doOnError` | Quan sát tín hiệu, không thay thế xử lý chính |

Đừng dùng `map` rồi trả về một `Mono` nếu muốn kết quả phẳng; điều đó tạo một lớp publisher lồng giống vấn đề nested future.

### 5.4. Ai subscribe?

Trong một ứng dụng reactive, tầng service thường trả `Mono` hoặc `Flux` cho tầng gọi. Framework hoặc ranh giới ứng dụng chịu trách nhiệm subscribe.

```java
public Mono<String> findName(String userId) {
    return reactive.get("demo:{profile}:" + userId + ":name");
}
```

Không cần subscribe bên trong service rồi trả một kết quả giả trước khi công việc hoàn tất. Manual subscribe phù hợp tại một ranh giới có ownership rõ về lỗi, hủy và vòng đời, không phải cách mặc định để nối các service.

Một reactive pipeline không tự tạo thread riêng cho mỗi bước. Vị trí thực thi phụ thuộc source và scheduler; xem [Reactor Threading and Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html).

## 6. Một chương trình so sánh cả ba kiểu API

Ví dụ sau dùng Redis local không xác thực để học trên môi trường riêng. Hệ thống thật cần cấu hình địa chỉ, TLS, quyền và bí mật theo môi trường triển khai.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import io.lettuce.core.api.sync.RedisCommands;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

public final class ApiStylesDemo {
    public static void main(String[] args) throws Exception {
        RedisURI uri = RedisURI.Builder.redis("127.0.0.1", 6379)
            .withTimeout(Duration.ofSeconds(2))
            .build();
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> sync = connection.sync();
            RedisAsyncCommands<String, String> async = connection.async();
            RedisReactiveCommands<String, String> reactive =
                connection.commands(RedisReactiveCommands.factory());

            String key = "demo:{api-styles}:name";

            sync.set(key, "sync", SetArgs.Builder.ex(60));
            String syncValue = sync.get(key);
            System.out.println("sync: " + syncValue);

            CompletionStage<String> asyncResult = async.set(
                    key, "async", SetArgs.Builder.ex(60))
                .thenCompose(ignored -> async.get(key));

            // Chờ tại ranh giới main để ví dụ không đóng connection quá sớm.
            String asyncValue = asyncResult.toCompletableFuture()
                .get(3, TimeUnit.SECONDS);
            System.out.println("async: " + asyncValue);

            Mono<String> reactiveResult = reactive.set(
                    key, "reactive", SetArgs.Builder.ex(60))
                .then(reactive.get(key));

            // block chỉ dùng tại ranh giới chương trình dòng lệnh này.
            String reactiveValue = reactiveResult.block(Duration.ofSeconds(3));
            System.out.println("reactive: " + reactiveValue);
        } finally {
            client.shutdown();
        }
    }
}
```

Nếu không có client khác đổi key trong lúc chạy, kết quả dự kiến lần lượt là `sync`, `async` và `reactive`. Chương trình cố ý chờ ở `main` để giữ tài nguyên sống đến khi ví dụ hoàn tất. Nó minh họa ba cách gọi, không phải một benchmark và không phải hướng dẫn gọi `block()` trong request reactive.

Không tạo và hủy `RedisClient` cho từng request trong ứng dụng server. Thông thường client và các tài nguyên dùng chung được quản lý theo vòng đời ứng dụng. Đồng thời, không mở connection trong `try` rồi trả một future hoặc Mono ra ngoài khiến `try` kết thúc trước công việc bất đồng bộ.

## 7. Backpressure và giới hạn công việc đang bay

### 7.1. Async không tự giới hạn số future

Một vòng lặp phát hàng triệu GET mà không giới hạn có thể tạo rất nhiều đối tượng future, command và bộ đệm. Caller không chờ không có nghĩa hệ thống không tích lũy công việc.

Có thể dùng batch có giới hạn, semaphore hoặc cơ chế admission control phù hợp. Khi hết năng lực, cần quyết định chờ, từ chối hoặc giảm tốc ở đâu. Đừng tạo một queue không giới hạn để che áp lực.

Lettuce có các lựa chọn liên quan tới request queue và hành vi khi mất kết nối; cần đối chiếu đúng phiên bản và cấu hình. Xem [Lettuce Client Options](https://redis.github.io/lettuce/advanced-usage/client-options/).

### 7.2. Reactive cung cấp demand nhưng vẫn cần thiết kế concurrency

Ví dụ một danh sách key được đọc với số inner publisher đang hoạt động có giới hạn:

```java
Flux<String> rows = Flux.fromIterable(keys)
    .flatMap(
        key -> reactive.get(key)
            .defaultIfEmpty("<missing>")
            .map(value -> key + "=" + value),
        16,
        8
    );
```

`keys` là collection của ứng dụng; biến `reactive` là giao diện đã được cấp. `16` giới hạn concurrency của các inner publisher trong operator này, còn `8` là tham số prefetch. Các số chỉ minh họa; cần đo theo workload. Chúng không phải giới hạn toàn hệ thống nếu có nhiều request, connection hoặc pipeline khác cùng hoạt động.

`flatMap` có thể làm kết quả xuất hiện theo thứ tự khác với đầu vào. Nếu cần tuần tự từng publisher, xem `concatMap`. Nếu cần giữ thứ tự kết quả nhưng vẫn chạy nhiều inner publisher, xem `flatMapSequential`; việc giữ thứ tự phát kết quả không làm các tác động bên trong thành tuần tự. Semantics cụ thể nằm trong [Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html).

Backpressure không chia một phản hồi Redis rất lớn thành vô hạn phần nhỏ an toàn. Một lệnh tải một collection hoặc payload lớn vẫn có chi phí phía server, network và client. Cần chọn lệnh, kích thước dữ liệu và cách phân trang phù hợp.

### 7.3. Publisher từ future có thể đã “nóng” trước khi subscribe

```java
RedisFuture<String> alreadyStarted = async.get(key);
Mono<String> wrapped = Mono.fromCompletionStage(alreadyStarted);
```

Lệnh async đã được gọi trước khi Mono được tạo. Việc chưa subscribe `wrapped` không quay ngược thời điểm dispatch đó.

Muốn trì hoãn việc gọi async API đến lúc subscribe:

```java
Mono<String> deferred = Mono.defer(
    () -> Mono.fromCompletionStage(async.get(key))
);
```

Cách này vẫn cần hiểu cancellation, timeout và retry của cả hai lớp. Khi đã có reactive API native của client, thường không cần tự bọc mọi lệnh theo cách này.

## 8. Nhiều subscription và retry có thể thực hiện lệnh nhiều lần

Các publisher lệnh thông thường của Lettuce là cold. Mỗi subscription có thể thực thi lệnh mới. Ví dụ trên một key counter thử nghiệm:

```java
Mono<Long> increment = reactive.incr("demo:{api-styles}:counter");

Long first = increment.block(Duration.ofSeconds(3));
Long second = increment.block(Duration.ofSeconds(3));
```

Hai lần block tạo hai subscription, vì vậy có thể tăng counter hai lần. Đây không phải một future đã hoàn tất được đọc lại hai lần. Xem phần hot/cold trong [Lettuce Reactive API](https://redis.github.io/lettuce/user-guide/reactive-api/).

`retry` và `retryWhen` hoạt động bằng cách subscribe lại upstream. Với thao tác ghi, đó có thể là gửi lại lệnh. `cache()` có thể chia sẻ một kết quả theo semantics của operator, nhưng không phải cơ chế khử trùng bền cho tác động nghiệp vụ sau restart.

| Lệnh hoặc thao tác | Điều phải xem trước retry |
|---|---|
| `GET` | Giá trị đọc lại có thể thay đổi, nhưng không tăng tác động ghi |
| `SET` cùng giá trị | Cần tính cả TTL, điều kiện ghi và các writer khác |
| `INCR`, `LPUSH` | Thực thi lại có thể tăng hoặc thêm phần tử lần nữa |
| `XADD ... *` | Có thể tạo entry mới cho cùng sự kiện nghiệp vụ |
| Script có tác động | Phải biết có marker hoặc quy tắc idempotency hay chưa |

Nếu server đã thực hiện lệnh nhưng phản hồi bị mất, timeout không cho biết chắc lệnh chưa chạy. Giữ event ID hoặc request ID ổn định khi hợp đồng cần khử trùng. Cơ chế reconnect và delivery của client cũng cần được đánh giá; xem [Lettuce Command Execution Reliability](https://redis.github.io/lettuce/advanced-usage/command-execution-reliability/).

## 9. Timeout, cancellation và xử lý lỗi

### 9.1. Có nhiều thời hạn khác nhau

Một hệ thống có thể có timeout của request HTTP, connection, command Lettuce, chờ future và reactive pipeline. Phải xác định thời hạn nào bao phủ thời gian chờ queue và thời hạn nào chỉ tác động tại một tầng.

```java
Mono<String> result = reactive.get(key)
    .timeout(Duration.ofMillis(500));
```

Timeout Reactor làm pipeline báo lỗi theo điều kiện của operator. Nó không phải rollback Redis. Tương tự, `future.cancel(...)` hoặc subscriber cancel không bảo đảm server dừng một lệnh đã nhận.

Nếu request đã hết thời gian, ứng dụng cần quản lý tài nguyên còn lại và kết quả đến muộn. Không suy từ việc caller đã bỏ chờ rằng một thao tác ghi không có tác động.

### 9.2. Phân biệt thiếu dữ liệu với lỗi

Cache miss là một kết quả hợp lệ của GET. Mất mạng, timeout, lỗi ACL hoặc `WRONGTYPE` là lỗi khác. Trả cùng một chuỗi rỗng cho tất cả có thể làm hệ thống hiểu sai dữ liệu và tạo tải lớn lên nguồn dự phòng.

```java
Mono<String> result = reactive.get(key)
    .switchIfEmpty(Mono.just("<missing>"));
```

Đoạn trên chỉ xử lý hoàn tất rỗng. Lỗi vẫn truyền xuống. Nếu dùng `onErrorResume`, cần chọn loại lỗi và chính sách fallback có chủ đích, kèm quan sát và giới hạn tải.

Reactive errors là tín hiệu kết thúc nhánh upstream. `onErrorResume` thay thế bằng nguồn khác, không làm nguồn lỗi tự tiếp tục ở đúng chỗ cũ. Xem [Reactor error handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html).

### 9.3. Truyền lỗi đến nơi có trách nhiệm

Với async, trả `CompletionStage` cho tầng gọi và quan sát hoàn tất đặc biệt. Với reactive, trả publisher có lỗi được truyền đúng. Nếu dùng manual subscribe tại ranh giới, phải có đường xử lý `onError`.

`doOnError` chỉ quan sát lỗi; nó không biến lỗi thành thành công. Tương tự, thêm log rồi bỏ mất future không tạo ra một cơ chế retry hay xác nhận hoàn tất.

## 10. Kết hợp nguồn blocking và reactive một cách rõ ràng

Cách sai về thời điểm thực thi:

```java
Mono<String> wrong = Mono.just(sync.get(key));
```

`sync.get(key)` đã chạy và chặn trước khi `Mono.just` nhận giá trị. Nếu kết quả là `null`, cách dựng Mono này cũng không phải cách biểu diễn cache miss phù hợp. Thêm `subscribeOn` phía sau không đảo ngược lần gọi đã xảy ra.

Nếu phải bọc một nguồn blocking hiện có:

```java
Mono<String> adapted = Mono.fromCallable(() -> sync.get(key))
    .subscribeOn(Schedulers.boundedElastic());
```

Lời gọi được trì hoãn đến subscription và chuyển sang scheduler phù hợp cho blocking. Nếu callable trả `null`, Mono hoàn tất rỗng. Đây là mẫu được hướng dẫn tại [Reactor FAQ về blocking call](https://projectreactor.io/docs/core/release/reference/faq.html).

Cách bọc không biến giao thức blocking thành nonblocking thật sự: vẫn có một worker chờ. Scheduler có giới hạn cũng cần được tính vào ngân sách tải. Khi có Lettuce reactive API, dùng trực tiếp thường tránh được lớp worker chờ không cần thiết.

Nếu xử lý CPU nặng sau Redis, chọn executor hoặc scheduler phù hợp và giới hạn tải. Không chuyển mọi phép `map` nhỏ sang pool khác theo thói quen vì bản thân chuyển thread cũng có chi phí.

## 11. Lựa chọn kiểu API theo ứng dụng

| Bối cảnh | Hướng lựa chọn |
|---|---|
| CLI, thao tác quản trị, luồng imperative đơn giản | Sync thường rõ ràng; đặt timeout và quản lý tài nguyên |
| Ứng dụng đã dùng `CompletionStage` cho các phụ thuộc | Async giúp ghép mà không đổi toàn bộ sang Reactor |
| Server reactive với luồng xử lý nonblocking xuyên suốt | Reactive giúp nối kết quả, lỗi, demand và cancellation |
| Batch nhiều lệnh độc lập | So lệnh gộp, pipelining và concurrency có giới hạn |
| Nguồn phụ thuộc chỉ có blocking API | Giữ imperative hoặc bọc tại ranh giới có executor phù hợp |
| Luồng nghiệp vụ cần transaction hoặc thao tác nguyên tử | Chọn cơ chế Redis phù hợp; đổi kiểu API không tự giải quyết |

Không chọn reactive chỉ vì tên gọi nghe hiện đại. Chi phí học, debugging, tracing và vận hành cần tương xứng với nhu cầu. Ngược lại, không chèn `block()` vào giữa request reactive chỉ để giữ phong cách imperative của một hàm nhỏ.

Có thể dùng nhiều kiểu API ở các ranh giới khác nhau nếu ownership và semantics rõ. Điều quan trọng là không làm mất tín hiệu hoàn tất, không chờ trên event loop và không mở vô hạn công việc.

## 12. Quan sát và thực hành

### 12.1. Đo đúng mốc

Cần đo từ lúc ứng dụng yêu cầu công việc tới lúc stage hoặc publisher hoàn tất, không chỉ thời gian phương thức async trả về. Thời gian trả về một future rất ngắn không chứng minh GET đã hoàn tất nhanh.

Các chỉ số nên gồm:

- Latency đầu cuối, timeout và lỗi theo loại lệnh.
- Số request in-flight và độ dài queue ở client/executor.
- Thời gian xử lý callback và độ trễ event loop.
- Reconnect, retry và số lần thực hiện thao tác ghi.
- Throughput, kích thước payload và mức sử dụng tài nguyên.

Một ước lượng trong trạng thái ổn định là `in-flight trung bình ≈ tốc độ hoàn tất × thời gian hoàn tất trung bình`. Ví dụ giả định 5.000 lệnh/giây với trung bình 4 ms tương ứng khoảng 20 lệnh đang bay trung bình. Đây không phải giới hạn concurrency khuyến nghị: burst, phân bố đuôi trễ và tài nguyên đích vẫn cần được đo.

### 12.2. Bài thực hành

Trên namespace thử nghiệm:

1. Chạy cùng GET bằng ba kiểu API, thử key tồn tại và key thiếu. Ghi lại `null` so với hoàn tất rỗng.
2. Dựng một reactive SET nhưng chưa subscribe. Kiểm tra key từ một connection khác, rồi subscribe và kiểm tra lại.
3. Dùng một Mono INCR với hai subscription để quan sát việc thực thi lại.
4. So chuỗi `SET -> GET` với hai GET độc lập; giải thích tại sao dùng `thenCompose` hoặc `thenCombine`.
5. Đọc một danh sách key bằng concurrency có giới hạn. Thử kết quả không theo thứ tự và lựa chọn operator phù hợp.
6. Giả lập lỗi kết nối để xem cache miss khác lỗi như thế nào. Kiểm tra lỗi có truyền tới tầng gọi.
7. Thử đóng connection trước khi future hoặc publisher hoàn tất trong một chương trình riêng để nhận ra lỗi vòng đời.
8. Đánh giá một retry của INCR hoặc XADD khi kết quả gửi chưa rõ; mô tả cách thiết kế idempotency thay vì chỉ tăng số retry.

Kết quả cần nắm là: kiểu API quyết định cách ứng dụng phối hợp thời gian và tài nguyên; tính nguyên tử, lưu bền, thứ tự và chống lặp tác động vẫn phải được thiết kế theo lệnh Redis và hợp đồng nghiệp vụ.