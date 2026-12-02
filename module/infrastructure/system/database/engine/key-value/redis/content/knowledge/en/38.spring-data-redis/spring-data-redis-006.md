# Thực thi script, pipeline và giao dịch với SessionCallback

## Mục tiêu và phạm vi

Trong chương **Spring Data Redis**, bài này phân biệt ba công cụ thường bị dùng lẫn nhau:

- **Script:** thực thi logic gần dữ liệu, có thể đọc rồi quyết định ghi trong một lần thực thi không bị client khác xen vào.
- **Pipeline:** gửi nhiều lệnh mà không chờ phản hồi từng lệnh để giảm chi phí round trip và I/O.
- **Transaction Redis:** xếp lệnh sau `MULTI`, rồi thực thi bằng `EXEC` theo semantics Redis.

`SessionCallback` là công cụ của Spring để giữ các thao tác trong cùng một session/connection phù hợp. Nó không tự biến mọi đoạn Java bên trong thành transaction.

Sau bài học, bạn có thể chọn công cụ theo yêu cầu, dùng `RedisScript`, thu kết quả pipeline, tổ chức `MULTI/EXEC` với `SessionCallback`, và xử lý lỗi mà không giả định Redis có rollback giống relational database.

Ví dụ dùng Java 17 trở lên và **Spring Data Redis 3.5.x** làm mốc API. Giả định đã có `StringRedisTemplate` được cấu hình với factory phù hợp. Trong dự án Spring Boot 3.5.x, có thể dùng `spring-boot-starter-data-redis` và giữ phiên bản theo bộ dependency được Boot quản lý. Các ví dụ nhằm thực hành trên namespace riêng, không yêu cầu sửa dữ liệu thật.

## 1. Chọn theo yêu cầu thay vì theo tên gọi

| Nhu cầu | Công cụ nên xét trước |
|---|---|
| Một thao tác Redis đã đáp ứng trực tiếp | Dùng lệnh đó, chẳng hạn SET kèm TTL hoặc HSET nhiều field |
| Nhiều lệnh độc lập, cần giảm thời gian chờ mạng | Pipeline |
| Một nhóm lệnh phải thực thi không xen kẽ khi EXEC | MULTI/EXEC |
| Đọc trạng thái rồi quyết định cập nhật ngay tại Redis | Script hoặc WATCH với transaction lạc quan |
| Nhiều lời gọi Spring cần cùng một session | SessionCallback |
| Redis và database khác phải cùng commit | Cần thiết kế phối hợp ở cấp hệ thống; các công cụ trên không tự tạo distributed transaction |

So sánh các thuộc tính:

| Thuộc tính | SessionCallback thuần | Pipeline | MULTI/EXEC | Script |
|---|---|---|---|---|
| Giữ phạm vi connection Spring | Có theo hợp đồng callback | Có qua cơ chế thực thi tương ứng | Cần bảo đảm, thường dùng SessionCallback | Template xử lý lần thực thi |
| Giảm chờ từng phản hồi | Không tự động | Có | Có thể xếp nhiều lệnh, nhưng mục tiêu chính là transaction | Giảm các round trip của logic được đưa lên server |
| Có thể rẽ nhánh theo dữ liệu Redis ngay trong cùng thao tác | Không tự bảo vệ khỏi race | Không khi chưa có phản hồi | Không rẽ nhánh Java theo kết quả đang QUEUED | Có trong script |
| Không bị client khác xen giữa toàn bộ logic thực thi | Không | Không | Trong giai đoạn thực thi EXEC | Trong lần thực thi script |
| Rollback các ghi đã thực hiện khi có lỗi runtime | Không | Không | Không theo mô hình rollback của relational DB | Không tự rollback các lệnh đã ghi trước lỗi |

Các semantics nền được mô tả tại [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/), [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) và [Lua scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/).

## 2. SessionCallback cung cấp điều gì?

### 2.1. Cùng session, không phải tự nguyên tử

```java
List<Object> result = template.execute(new SessionCallback<List<Object>>() {
    @Override
    public <K, V> List<Object> execute(RedisOperations<K, V> operations) {
        // Các thao tác qua session này được liên kết cùng connection phù hợp.
        return List.of();
    }
});
```

Đoạn trên chưa gọi `MULTI`, chưa mở pipeline và không có script. Client khác vẫn có thể thực hiện thao tác giữa những lệnh Redis riêng lẻ trong callback.

`SessionCallback` hữu ích khi một protocol nhiều bước cần giữ trạng thái cùng connection, như `WATCH`, `MULTI`, `EXEC`, `DISCARD` và `UNWATCH`. Hợp đồng API được mô tả tại [SessionCallback 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/SessionCallback.html).

### 2.2. Dùng operations được cấp, không trộn đường truy cập tùy tiện

Trong callback, dùng `RedisOperations` được cấp cho các thao tác liên quan. Không lấy một factory khác, native connection khác hoặc template trỏ sang cụm khác rồi giả định chúng vẫn thuộc cùng transaction.

Cũng không chuyển một phần callback sang thread khác mà kỳ vọng connection binding theo thread của Spring tự đi theo. Giữ phạm vi session ngắn, rõ ràng và đồng bộ theo mô hình imperative của API này.

### 2.3. RedisCallback khác SessionCallback

- `RedisCallback` nhận `RedisConnection`, thuận tiện cho command thấp và dữ liệu byte.
- `SessionCallback` nhận `RedisOperations<K,V>`, cho phép dùng thao tác template trong cùng session.

Cả hai cần ownership tài nguyên rõ. Connection được template cấp cho callback không nên tự đóng hoặc giữ lại dùng sau callback. Khi dùng template đã cấu hình serializer, phải hiểu command thấp vẫn có thể nhận byte trực tiếp.

## 3. Script: đọc và cập nhật có điều kiện ở server

### 3.1. Vì sao GET rồi DEL ở Java có race?

Giả sử một key chứa owner token của một lease. Worker A chỉ được xóa khi key vẫn chứa token của A.

```text
A GET lock -> token-A
lease của A hết hạn
B tạo lock -> token-B
A DEL lock
```

Nếu A kiểm tra rồi xóa bằng hai lệnh độc lập, A có thể xóa quyền của B. Pipeline hai lệnh đó không sửa được race vì nó không bảo đảm một vùng logic nguyên tử và Java cũng chưa có phản hồi GET để rẽ nhánh khi đang enqueue.

### 3.2. Script compare-and-delete

Lua:

```lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Script so sánh và xóa trong một lần thực thi, không cho client khác xen giữa phần kiểm tra và thao tác xóa. Ví dụ này chỉ minh họa giải phóng theo owner token; nó không tự giải quyết việc worker cũ tiếp tục tác động sau khi lease hết hạn.

### 3.3. Khai báo RedisScript dùng lại

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.data.redis.core.script.RedisScript;

@Configuration(proxyBeanMethods = false)
public class RedisScriptsConfig {
    @Bean
    public RedisScript<Long> compareAndDeleteScript() {
        String lua = """
            if redis.call('GET', KEYS[1]) == ARGV[1] then
                return redis.call('DEL', KEYS[1])
            end
            return 0
            """;
        return new DefaultRedisScript<>(lua, Long.class);
    }
}
```

Service:

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class LeaseReleaseService {
    private final StringRedisTemplate redis;
    private final RedisScript<Long> compareAndDeleteScript;

    public LeaseReleaseService(
            StringRedisTemplate redis,
            RedisScript<Long> compareAndDeleteScript) {
        this.redis = redis;
        this.compareAndDeleteScript = compareAndDeleteScript;
    }

    public boolean release(String key, String ownerToken) {
        Long removed = redis.execute(
            compareAndDeleteScript,
            List.of(key),
            ownerToken
        );
        return Long.valueOf(1L).equals(removed);
    }
}
```

Ví dụ giả định chỉ có một bean script Long phù hợp để inject. Nếu ứng dụng có nhiều script cùng kiểu, dùng tên bean và `@Qualifier` rõ ràng.

Trong lần thực thi thông thường, kết quả `1` nghĩa là đã xóa, `0` nghĩa là điều kiện không đạt hoặc không có key phù hợp. Lỗi kết nối hoặc lỗi kiểu dữ liệu cần được xử lý riêng, không biến thành “không phải owner” một cách im lặng.

### 3.4. KEYS, ARGV và serializer

- `KEYS` chứa tên key mà script truy cập.
- `ARGV` chứa dữ liệu đầu vào như token, giới hạn hoặc giá trị mới.
- Không nối token hoặc đầu vào người dùng vào source Lua.
- Khai báo các key qua danh sách keys; không lén suy ra một loạt key không được truyền trong ARGV rồi truy cập như thể chúng đã được khai báo.

`StringRedisTemplate` dùng hợp đồng String thuận tiện cho ví dụ. Nếu dùng `RedisTemplate<String, Object>` với serializer khác, token có thể được mã hóa thành byte khác với chuỗi Lua đang kỳ vọng. Cần đối chiếu key serializer, argument serializer và result type.

Spring cung cấp overload để điều khiển serializer của script. Các kết quả `Long`, `Boolean`, `List` hoặc kiểu giá trị được deserialize phải phù hợp kết quả Lua. Xem [Spring Data Redis scripting](https://docs.spring.io/spring-data/redis/reference/3.5/redis/scripting.html).

## 4. Cache script, lỗi script và ngân sách thực thi

### 4.1. EVALSHA và fallback

Executor mặc định của Spring Data Redis cố dùng `EVALSHA`, rồi fallback `EVAL` khi script chưa có trong cache server. Dùng một `DefaultRedisScript` bean dùng lại giúp tránh tính SHA lặp lại không cần thiết ở mỗi lần gọi.

Cache script không phải dữ liệu nghiệp vụ bền mà ứng dụng có thể mặc định luôn tồn tại. Sau thay đổi node, restart hoặc điều kiện quản lý cache tương ứng, cần xử lý trường hợp script chưa có. Xem [Spring scripting](https://docs.spring.io/spring-data/redis/reference/3.5/redis/scripting.html).

Khi script chạy trong pipeline hoặc transaction đang queue, executor 3.5 dùng đường EVAL theo triển khai mặc định và trả kết quả tạm thời để kết quả thực xuất hiện ở lần thu kết quả sau. Không tự viết nhánh `EVALSHA -> chờ NOSCRIPT -> EVAL` bằng Java trong lúc chưa thu phản hồi pipeline. Tham chiếu [DefaultScriptExecutor 3.5](https://raw.githubusercontent.com/spring-projects/spring-data-redis/3.5.x/src/main/java/org/springframework/data/redis/core/script/DefaultScriptExecutor.java).

### 4.2. Nguyên tử không có nghĩa rollback mọi lỗi

```lua
redis.call('SET', KEYS[1], 'started')
redis.call('INCR', KEYS[2])
```

Nếu `KEYS[2]` không chứa dữ liệu phù hợp để tăng, lỗi ở lệnh sau không tự khôi phục `KEYS[1]`. Cần kiểm tra kiểu dữ liệu, đầu vào và thiết kế thứ tự ghi để tránh trạng thái không mong muốn.

Không đặt logic dài, vòng lặp không giới hạn hoặc xử lý payload rất lớn vào script chỉ vì nó giảm round trip. Trong lúc chạy, script giữ quyền thực thi theo semantics server và có thể làm các client khác chờ. Xem [Redis Lua execution](https://redis.io/docs/latest/develop/programmability/eval-intro/).

### 4.3. Timeout vẫn có thể tạo kết quả chưa rõ

Nếu client timeout sau khi script đã được server thực hiện, caller chưa biết kết quả không đồng nghĩa script chưa chạy. Retry một script tăng counter có thể tăng lần nữa nếu thiếu request ID hoặc cơ chế idempotency.

Script cũng không thể tạo transaction nguyên tử với lời gọi HTTP hoặc một database nằm ngoài Redis. Đưa một phần logic lên Redis không thay thế thiết kế phối hợp các hệ thống.

## 5. Pipeline: tối ưu nhiều lệnh độc lập

### 5.1. Vấn đề round trip

Với cách đồng bộ từng lệnh:

```text
gửi GET A -> chờ kết quả
gửi GET B -> chờ kết quả
gửi GET C -> chờ kết quả
```

Pipeline:

```text
gửi GET A, GET B, GET C
thu các phản hồi tương ứng sau đó
```

Pipeline giảm số lần ứng dụng dừng chờ riêng lẻ và có thể giảm chi phí I/O. Nó không làm mỗi GET nhẹ hơn và không chứng minh server xử lý cả batch như một thao tác nghiệp vụ nguyên tử. Xem [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/).

### 5.2. Ví dụ thu một batch GET

```java
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.nio.charset.StandardCharsets;
import java.util.List;

public class ProfileBatchReader {
    private final StringRedisTemplate redis;

    public ProfileBatchReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<Object> readNames(List<String> keys) {
        if (keys.size() > 200) {
            throw new IllegalArgumentException("Batch too large for this policy");
        }

        return redis.executePipelined((RedisCallback<Object>) connection -> {
            for (String key : keys) {
                connection.stringCommands().get(
                    key.getBytes(StandardCharsets.UTF_8)
                );
            }
            return null;
        });
    }
}
```

Ví dụ chọn mã hóa UTF-8 tương thích với `StringRedisTemplate`. Nếu đổi template/serializer, cần điều chỉnh phần key byte này hoặc dùng một đường thao tác phù hợp. Không giả định callback low-level tự serialize chuỗi Java chưa được truyền qua template.

Danh sách kết quả tương ứng thứ tự các GET trong ví dụ; key thiếu có thể cho kết quả `null` tại vị trí đó. Không dùng `List.copyOf(results)` một cách máy móc nếu cần giữ các phần tử null.

Ngưỡng 200 là policy minh họa cho một batch, chưa phải cấu hình tối ưu. Cần giới hạn cả tổng byte và thời gian xử lý, không chỉ số lệnh.

### 5.3. Vì sao callback phải trả null?

`executePipelined` thu kết quả command vào danh sách riêng. Giá trị Java trả trực tiếp từ callback bị thay thế bởi các kết quả đó; callback cần trả `null` theo hợp đồng thực thi pipeline.

Không dùng kết quả tạm thời của một GET trong callback để quyết định lệnh tiếp theo. Phản hồi chưa được thu ở mốc đó. Xem [Spring Data Redis pipelining 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/pipelining.html).

Nếu các lệnh đã có một command gộp phù hợp như MGET, nên đánh giá command đó trước pipeline. Nếu lệnh sau phụ thuộc dữ liệu lệnh trước, cân nhắc script hoặc các vòng đọc/ghi được thiết kế đúng thay vì cố rẽ nhánh trên kết quả chưa có.

### 5.4. Batch lớn có chi phí ở cả hai phía

Server và client cần giữ request/response, đối tượng kết quả và bộ đệm. Một batch quá lớn có thể làm tăng latency đuôi hoặc dùng nhiều RAM dù throughput trung bình cao.

Chia batch, thu kết quả và giới hạn số batch đồng thời. Pipeline không phải nơi chứa vô hạn công việc khi downstream chậm.

## 6. Transaction Redis và thời điểm có kết quả

### 6.1. MULTI chỉ xếp lệnh

```text
MULTI
HSET demo:{cart:42}:items sku-1 2
EXPIRE demo:{cart:42}:items 900
SET demo:{cart:42}:status OPEN EX 900
EXEC
```

Sau `MULTI`, các lệnh được xếp hàng. Khi `EXEC` được chấp nhận, các lệnh trong transaction được thực thi nối tiếp mà không có lệnh của client khác xen giữa giai đoạn thực thi đó.

Giá trị trả về ngay khi queue không phải kết quả nghiệp vụ của HSET hay SET. Spring có thể trả `null` tại các lời gọi đang queue; kết quả thực cần lấy từ `exec()` theo API. Xem [RedisTransactions](https://redis.io/docs/latest/develop/using-commands/transactions/) và [RedisOperations](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/RedisOperations.html).

### 6.2. SessionCallback giữ đúng phạm vi connection

Gọi `multi()`, các thao tác và `exec()` qua những lời gọi template rời nhau không phải cách nên giả định chúng luôn dùng cùng connection. Dùng SessionCallback để giữ session khi cần protocol nhiều bước.

Ví dụ cập nhật Hash giỏ hàng và trạng thái, với các key có cùng hash tag:

```java
import org.springframework.data.redis.core.RedisOperations;
import org.springframework.data.redis.core.SessionCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.time.Duration;
import java.util.List;

public class CartWriter {
    private final StringRedisTemplate redis;

    public CartWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<Object> openCart() {
        return redis.execute(new SessionCallback<List<Object>>() {
            @Override
            @SuppressWarnings({"rawtypes", "unchecked"})
            public List<Object> execute(RedisOperations operations) {
                try {
                    operations.multi();
                    operations.opsForHash().put(
                        "demo:{cart:42}:items", "sku-1", "2");
                    operations.expire(
                        "demo:{cart:42}:items", Duration.ofMinutes(15));
                    operations.opsForValue().set(
                        "demo:{cart:42}:status", "OPEN", Duration.ofMinutes(15));
                    return operations.exec();
                } catch (RuntimeException failure) {
                    try {
                        operations.discard();
                    } catch (RuntimeException cleanupFailure) {
                        failure.addSuppressed(cleanupFailure);
                    }
                    throw failure;
                }
            }
        });
    }
}
```

Ví dụ dùng raw `RedisOperations` tại đúng ranh giới callback generic của API 3.5 để thao tác các key/value String của `StringRedisTemplate`; annotation khoanh phạm vi cảnh báo đó. Trong code thư viện có thể xây helper typed rõ hơn. Cast hoặc generic Java không tự chuyển đổi serializer của connection.

Khối cleanup cố gắng `DISCARD` nếu có lỗi trong quá trình protocol. Nếu `EXEC` đã chạy và chỉ phản hồi bị mất, DISCARD không hoàn tác transaction. Cleanup cũng có thể thất bại; giữ lỗi gốc và ghi nhận trạng thái connection theo cơ chế adapter thay vì báo thành công giả.

### 6.3. Kết quả EXEC cần được kiểm tra

Danh sách kết quả có thể được Spring chuyển đổi theo driver và serializer. Không mặc định mọi phần tử là String hoặc mọi kết quả đều đúng chỉ vì danh sách không rỗng.

Nếu dùng WATCH, cần phân biệt transaction bị abort với transaction đã chạy. Ở protocol Redis, WATCH conflict làm EXEC trả null array/null; các lớp Java có thể biểu diễn hoặc chuẩn hóa trạng thái này theo API. Hãy kiểm tra cách adapter đang dùng báo abort, không coi nó là commit thành công.

Với một transaction luôn có ít nhất một command như ví dụ, kết quả thiếu hoặc không như kỳ vọng phải được điều tra. Không retry mọi trường hợp bằng cách gửi lại toàn bộ transaction mà chưa biết lần trước đã thực thi hay chưa.

## 7. Hai loại lỗi transaction và giới hạn rollback

### 7.1. Lỗi trong giai đoạn queue

Lệnh sai cú pháp hoặc một số lỗi khi xếp hàng có thể làm transaction bị đánh dấu lỗi và EXEC từ chối thực thi theo quy tắc Redis.

### 7.2. Lỗi runtime khi EXEC

Một command có thể hợp lệ về cú pháp nhưng thất bại khi thực thi, ví dụ HSET lên key đang là String. Các command khác trong transaction vẫn có thể được thực hiện; Redis không rollback toàn bộ các ghi đã thành công.

```text
MULTI
SET demo:{tx-error}:value abc
LPUSH demo:{tx-error}:value item
SET demo:{tx-error}:flag done
EXEC
```

LPUSH gặp sai kiểu dữ liệu, nhưng không được suy rằng hai SET còn lại đều bị hoàn tác. Driver/Spring có cách chuyển lỗi runtime thành kết quả hoặc exception tương ứng; trạng thái server phải được xem theo semantics đó.

Phân biệt hai loại lỗi và việc không có rollback được nêu tại [Redis transaction errors](https://redis.io/docs/latest/develop/using-commands/transactions/).

### 7.3. DISCARD chỉ hủy hàng lệnh chưa thực thi

DISCARD hữu ích để thoát transaction đang queue, không phải một nút undo sau EXEC. Nếu cleanup gặp mất kết nối, phải để cơ chế tài nguyên xử lý connection không còn dùng an toàn; đừng trả một connection còn trạng thái không rõ cho các request khác theo cách tự quản thiếu kiểm soát.

Không nên diễn giải chữ “atomic” của Redis transaction thành đầy đủ ACID của một relational transaction theo mọi mặt. Cần xét riêng không xen kẽ, lỗi runtime, lưu bền và kết quả khi mất phản hồi.

## 8. WATCH cho cập nhật lạc quan

### 8.1. Đọc trước MULTI, kiểm tra khi EXEC

Một luồng khái niệm:

```text
WATCH key
GET key
    -> tính giá trị mới ở Java
MULTI
SET key giá-trị-mới
EXEC
```

Nếu key được WATCH thay đổi trước EXEC, transaction bị abort theo quy tắc Redis. Ứng dụng có thể đọc lại và thử trong giới hạn phù hợp. Đọc và tính giá trị mới phải xảy ra trước khi các lệnh bị queue trong MULTI.

Nếu sau khi đọc không muốn ghi nữa, cần thoát WATCH bằng UNWATCH theo phạm vi session. EXEC cũng kết thúc WATCH theo semantics Redis. Xem [WATCH và CAS](https://redis.io/docs/latest/develop/using-commands/transactions/).

### 8.2. Dùng cùng session và nguồn dữ liệu thích hợp

WATCH, GET, MULTI và EXEC phải liên quan đúng connection. Không WATCH trên một connection rồi đọc dữ liệu cũ từ replica hoặc ghi trên connection khác và kỳ vọng đã bảo vệ đầy đủ phép tính.

Giữ đoạn giữa WATCH và EXEC ngắn. Không gọi HTTP chậm hoặc chờ thao tác người dùng trong khoảng đó. Khi tranh chấp cao, nhiều lần abort có thể làm chi phí tăng; script ngắn tại server hoặc một lệnh Redis chuyên dụng có thể phù hợp hơn.

### 8.3. Abort rõ khác kết quả chưa biết

Một WATCH conflict đã được xác nhận là một trạng thái khác timeout của EXEC. Với conflict, nhóm lệnh của lần đó không được áp dụng theo semantics transaction. Với timeout sau gửi EXEC, client có thể chưa biết nó đã chạy hay chưa.

Chính sách retry phải phân biệt hai trường hợp này. Không gom tất cả exception và kết quả abort thành một lệnh “retry transaction” vô hạn.

## 9. @Transactional không thay SessionCallback trong mọi tình huống

Mặc định `RedisTemplate` không tự tham gia managed transaction của Spring. Muốn dùng cơ chế transaction support tương ứng, cần cấu hình `setEnableTransactionSupport(true)` trên template và có transaction manager/context phù hợp.

Điều này gắn connection theo cơ chế Spring, với cách queue write và xử lý read được tài liệu mô tả. Nó không tự tạo một transaction nguyên tử giữa Redis và JDBC chỉ vì method có `@Transactional`. Xem [Spring Redis transaction support](https://docs.spring.io/spring-data/redis/reference/3.5/redis/transactions.html).

Các câu hỏi cần trả lời trước khi dùng:

- Transaction manager nào đang điều khiển method?
- Template nào đã bật transaction support?
- Lệnh thực sự chạy lúc gọi hay lúc commit?
- Đọc trong transaction được route và thực thi như thế nào?
- Nếu database commit nhưng Redis không hoàn tất thì sửa sai bằng gì?

Với một protocol Redis nhiều bước có ownership rõ tại chỗ, SessionCallback thường giúp nhìn thấy MULTI/EXEC hoặc WATCH một cách trực tiếp. Với đồng bộ giữa các hệ thống, cần mẫu outbox, idempotency hoặc thiết kế phối hợp thích hợp ngoài phạm vi một callback.

## 10. Kết hợp script, pipeline và transaction một cách có chủ đích

### 10.1. Nhiều script độc lập trong pipeline

Có thể pipeline nhiều lần chạy script khi các tác động độc lập và muốn giảm chi phí chờ mạng. Mỗi script có vùng thực thi riêng; toàn bộ danh sách script không tự thành một vùng nguyên tử chung.

Kết quả mỗi script chưa sẵn để Java rẽ nhánh bên trong callback pipeline. Thu và kiểm tra sau khi pipeline hoàn tất. Một lỗi hoặc timeout của batch có thể để lại một phần tác động đã xảy ra; cần thiết kế retry theo từng ý định có định danh.

### 10.2. Script trong transaction

Spring cho phép gọi script trong phạm vi SessionCallback/transaction, nhưng thường phải hỏi việc bọc thêm MULTI có đem lại bất biến cần thiết nào. Một script vốn đã đủ cho toàn bộ cập nhật có điều kiện thì thêm transaction có thể chỉ tăng độ phức tạp.

Nếu thật sự cần phối hợp script với các command khác, nhớ rằng script đang queue chưa trả kết quả thực cho Java. Không dùng kết quả tạm thời để quyết định có queue command tiếp theo hay không.

### 10.3. Không bọc mọi thứ vào nhau để “an toàn hơn”

```text
SessionCallback
    -> pipeline
        -> MULTI
            -> script
```

Một cấu trúc nhiều lớp như trên không tự tăng mức an toàn. Nó tăng số quy tắc về thời điểm có kết quả, cách thu kết quả lồng, cleanup và khả năng driver. Chọn lớp nhỏ nhất đáp ứng hợp đồng rồi kiểm chứng lỗi.

## 11. Redis Cluster, hash tag và serializer key

Các key cùng tham gia một script hoặc transaction nhiều key phải đáp ứng ràng buộc slot tương ứng của Redis Cluster. Ví dụ:

```text
demo:{cart:42}:items
demo:{cart:42}:status
```

Cùng hash tag `{cart:42}` giúp hai key về cùng slot. Một key tổng hợp toàn hệ thống có tag khác không thể tự được đưa vào cùng transaction bằng cách đặt chúng trong SessionCallback. Xem [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Slot được tính trên byte key thực tế. Nếu key serializer biến tên String thành dữ liệu nhị phân khác, giả định về hash tag cần được kiểm tra trên key đã mã hóa.

Pipeline Cluster còn phụ thuộc khả năng driver, lệnh và việc các key cùng slot hay khác slot. Tài liệu Spring Data Redis 3.5 có giới hạn cụ thể; các ví dụ pipeline trong bài nên bắt đầu trên standalone để tách vấn đề semantics khỏi vấn đề routing. Xem [Spring pipelining 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/pipelining.html).

Không gom mọi key vào một hash tag toàn cục chỉ để dễ transaction: điều đó có thể tạo một slot nóng và làm mất lợi ích phân bố tải. Phạm vi nguyên tử nên gần với aggregate hoặc bất biến thật sự cần bảo vệ.

## 12. Thử nghiệm và quan sát

### 12.1. Các phép thử cần kiểm chứng trạng thái

| Phép thử | Điều cần quan sát |
|---|---|
| Script đúng token/sai token | Chỉ xóa đúng trường hợp, không xóa owner mới |
| Sai kiểu key trong script | Lỗi được truyền và trạng thái trước lỗi được hiểu đúng |
| Pipeline GET có key thiếu | Kết quả giữ đúng vị trí và null được xử lý |
| Pipeline lớn hơn policy | Bị giới hạn trước khi tạo tải không kiểm soát |
| Transaction có lỗi runtime | Không giả định rollback, kiểm tra từng key |
| WATCH bị client khác thay đổi | Abort được phân biệt với commit và timeout |
| Mất phản hồi EXEC/script | Không retry ghi mù, có đường đối soát/idempotency |
| Key nhiều slot trong Cluster | Lỗi routing được nhận ra, không quy nhầm cho serializer hoặc network |

Không chạy thử lỗi hoặc script tải lớn lên Redis dùng chung ngoài phạm vi được phép. Bài thực hành nên dùng namespace và môi trường riêng.

### 12.2. Đo hiệu năng đúng mục tiêu

Với pipeline, đo throughput, latency của batch, tổng byte request/response, số batch in-flight và bộ nhớ JVM. Với script, đo thời gian chạy và tác động tới các client khác. Với WATCH, đo tỷ lệ conflict, số lần thử và thời gian hoàn tất nghiệp vụ.

So sánh cùng số thao tác và cùng semantics. Một pipeline nhanh hơn vòng GET đồng bộ không chứng minh nó thay được một script cập nhật có điều kiện. Một transaction ít round trip hơn không chứng minh nó có rollback khi sai kiểu dữ liệu.

### 12.3. Bài thực hành tổng hợp

1. Tạo hai owner token trên một key thử nghiệm theo từng thời điểm. Chứng minh script compare-and-delete không xóa token mới bằng token cũ.
2. Đọc một tập key bằng pipeline, gồm key tồn tại và key thiếu. Đối chiếu vị trí kết quả.
3. Viết ba lệnh cập nhật giỏ hàng với SessionCallback và MULTI/EXEC. Kiểm tra kết quả sau khi thành công.
4. Cố ý tạo sai kiểu một key trước transaction. Quan sát lỗi và các tác động khác để hiểu giới hạn rollback.
5. Thử WATCH với một client cạnh tranh. Ghi nhận trường hợp abort rõ ràng và giới hạn retry.
6. Giải thích tại sao không thể đọc kết quả script đang queue rồi dùng nó để rẽ nhánh Java trong cùng pipeline.
7. Thử một cấu hình key không cùng slot trên Cluster thử nghiệm, rồi thiết kế lại phạm vi aggregate thay vì chỉ sửa tên key ngẫu nhiên.

Khi hoàn tất, cần giải thích được ba câu khác nhau: thao tác có dùng đúng connection không, có giảm thời gian chờ I/O không, và bất biến nghiệp vụ được bảo vệ ở đâu. SessionCallback, pipeline và transaction/script chỉ giải quyết đúng phần việc của từng công cụ.