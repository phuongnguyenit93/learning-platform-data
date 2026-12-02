# Ghi có điều kiện, bộ đếm và thao tác nhiều bước dưới truy cập đồng thời

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập nhiều mô hình NoSQL: document với MongoDB, key-value với Redis, wide-column với Cassandra và graph với Neo4j. Ở chương **Java và Redis**, vấn đề không chỉ là gọi `GET`/`SET` thành công mà còn phải thiết kế đúng khi **hàng trăm request cùng sửa một key, khi thao tác gồm nhiều bước, hoặc khi Redis thực hiện ghi nhưng phản hồi tới Java bị mất**.

Giả sử dịch vụ xử lý giỏ hàng và tồn kho:

- Hai người dùng cùng tăng `quantity`; nếu Java làm `GET → cộng → SET`, một thay đổi có thể bị ghi đè.
- Hai request cùng đặt key `checkout:order-91`; chỉ một request được phép tạo quyết định đầu tiên.
- Một request giữ chỗ một sản phẩm cần **kiểm tra tồn kho, trừ tồn, ghi dấu operation ID** trong một ranh giới đúng.
- Một bộ đếm dùng `INCRBY` được áp dụng ở Redis, nhưng HTTP timeout khiến caller retry; kết quả có thể tăng **hai lần**.
- Một Lua script hoặc `MULTI/EXEC` sửa nhiều key trên Redis primary, song không có nghĩa commit nguyên tử với MongoDB, Cassandra, Neo4j hoặc cổng thanh toán.

Bài trình bày từng nhóm thao tác từ primitive đơn giản đến **`WATCH`/`MULTI`/`EXEC` và Lua**, kèm Java Lettuce, giới hạn Redis Cluster, TTL, idempotency, durability, lỗi mạng và kiểm thử đồng thời. Ví dụ dùng Redis OSS/Redis-compatible server có các tính năng tương ứng; cần đối chiếu **phiên bản Redis, Lettuce và topology** trước khi sử dụng production.

## 1. Xác định đúng ranh giới nguyên tử của Redis

Redis có mô hình thực thi lệnh cho phép những **lệnh đơn được hỗ trợ** như `INCR`, `HINCRBY`, `SET ... NX` hoặc `SADD` quyết định và thay đổi trạng thái **nguyên tử tại Redis instance xử lý lệnh**. Điều này không biến một chuỗi lệnh gửi từ Java thành một thao tác nguyên tử.

~~~text
              Request A                           Request B
        GET counter -> "10"                  GET counter -> "10"
        tính 10 + 1                          tính 10 + 1
        SET counter "11"                     SET counter "11"

Kỳ vọng nếu có hai lần tăng: 12
Kết quả read-modify-write: 11 (lost update)
~~~

Thay `GET + SET` bằng hai `INCR counter`:

~~~redis
SET counter 10
INCR counter
INCR counter
GET counter
# "12"
~~~

Redis xử lý hai lần `INCR` như hai phép tăng nguyên tử; không có khoảng chen ngang giữa đọc và ghi **bên trong một `INCR`**. Nhưng nếu Java gửi `INCR`, timeout và gửi lại, Redis có thể thực hiện **hai phép tăng cho cùng một ý định nghiệp vụ**. Vì vậy phải phân biệt:

| Tính chất | Câu hỏi | Redis command nguyên tử có tự giải quyết không? |
| --- | --- | --- |
| **Atomicity của một command** | Hai request cùng tăng có bị lost update không? | Có, nếu dùng primitive như `INCR` phù hợp |
| **Atomicity của nhiều bước** | Kiểm tra điều kiện rồi sửa nhiều field/key có bị chen ngang? | Không, nếu tách nhiều round trip; cần transaction/script/Function phù hợp |
| **Isolation khi transaction** | Lệnh của client khác có xen giữa các lệnh trong `EXEC`? | Không, theo ngữ nghĩa thực thi Redis transaction |
| **Rollback khi command lỗi** | Một lệnh trong `EXEC` lỗi có hoàn tác các lệnh đã chạy? | Không; Redis transaction không cung cấp rollback kiểu ACID |
| **Idempotency** | Gửi lại command sau timeout có gây tác động kép? | Không được bảo đảm chỉ nhờ atomicity |
| **Durability** | Ghi đã xác nhận có tồn tại sau crash/failover? | Phụ thuộc RDB/AOF, fsync, replication và failure model |
| **Cross-store transaction** | MongoDB + Redis + Cassandra + Neo4j cùng commit? | Không có bảo đảm mặc định |

### 1.1. Chọn primitive theo invariant, không theo sở thích API

| Ý định nghiệp vụ | Primitive Redis ứng viên | Cạm bẫy |
| --- | --- | --- |
| Tạo key nếu chưa có | `SET key value NX` | Race khi key hết hạn/eviction; duplicate request phải được đối soát |
| Ghi đè chỉ nếu key tồn tại | `SET key value XX` | Không tự so sánh version/value cũ |
| Tạo kèm TTL | `SET key value NX EX seconds` | Hai bước `SETNX` rồi `EXPIRE` có thể crash ở giữa |
| Tăng số nguyên | `INCR`/`INCRBY` | Retry sau timeout có thể nhân đôi |
| Tăng một field Hash | `HINCRBY` | Không tự ngăn tồn kho âm |
| Thêm phần tử vào Set | `SADD` | Dedupe theo member, không bảo đảm quyết định business toàn hệ |
| Giảm tồn nếu đủ và lưu decision | Lua/Redis Function hoặc `WATCH` với kiểm tra | Cần xét scope key, script error và failover |
| Đọc/sửa chỉ khi key chưa thay đổi | `WATCH` + `MULTI`/`EXEC` | Transaction state gắn với connection và có thể abort vì contention |
| Thực hiện nhiều lệnh không chen ngang | `MULTI`/`EXEC` | Không có rollback khi một queued command bị lỗi lúc thực thi |

**Quy tắc:** trước tiên diễn đạt invariant bằng một câu có thể kiểm thử, ví dụ: “Sau mọi request thành công, `available ≥ 0` và mỗi `operationId` chỉ được giữ chỗ một lần”. Sau đó mới chọn command, script hoặc thay đổi mô hình dữ liệu.

## 2. Kết nối Java Lettuce và ranh giới chia sẻ connection

Lettuce là một Redis client Java hỗ trợ API đồng bộ, bất đồng bộ và reactive. Ví dụ dưới đây dùng **Lettuce synchronous API**. Trước khi chạy, cung cấp URI/credential Redis thông qua cấu hình bảo mật của ứng dụng, không hardcode password:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisDemo {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("REDIS_URI required");
        }

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            redis.set("demo:counter", "0");
            Long current = redis.incr("demo:counter");
            System.out.println("Counter = " + current);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Trong ứng dụng production, `RedisClient` thường có vòng đời toàn ứng dụng, connection pool/connection strategy và timeout được cấu hình theo workload. **Không tạo client/socket mới cho mỗi HTTP request**. Synchronous API là blocking; dùng đúng thread model và giới hạn request concurrency. Với Redis Cluster/Sentinel, cách tạo client và routing khác ví dụ single-instance.

### 2.1. Connection có thể dùng chung cho lệnh độc lập nhưng không tùy ý cho transaction

Lettuce `StatefulRedisConnection` thường hỗ trợ nhiều thread gửi **các lệnh đơn** thông qua connection theo hợp đồng client. Tuy nhiên các trạng thái `WATCH`, `MULTI`, `EXEC` và `DISCARD` **gắn với connection Redis**, không gắn riêng với thread Java:

~~~text
Thread A                   Cùng một Redis connection                Thread B
WATCH stock:1  ---------> [connection WATCH stock:1]
MULTI          ---------> [transaction active]
                           [SET... của B có thể bị QUEUED] <-------- SET unrelated
EXEC           ---------> [queue chứa cả lệnh không thuộc A]
~~~

Không dùng cùng một connection cho các transaction đồng thời không có đồng bộ. Hai lựa chọn là **connection chuyên biệt theo transaction** (thường lấy từ pool phù hợp) hoặc serialize toàn bộ transaction trên connection chia sẻ. Nếu connection bị timeout giữa chừng, không đưa ngay nó trở lại pool khi trạng thái transaction chưa được làm sạch/đảm bảo.

Không phải cứ đặt `synchronized` cho một method là giải quyết được tranh chấp giữa **nhiều JVM/pod**: đồng bộ trong một tiến trình chỉ bảo vệ các thread dùng cùng monitor; điều kiện cần bảo vệ trên Redis vẫn phải được thực hiện tại Redis.

### 2.2. Key naming và codec là một phần của tính đúng đắn

Các ví dụ dùng String codec và key có namespace:

~~~text
cart:{tenant-a:cart-91}
stock:{tenant-a:sku-01}
decision:{tenant-a:sku-01}:<operationId>
rate:{tenant-a:user-12}:2026-11-29
~~~

Đoạn trong dấu `{...}` là **Redis Cluster hash tag**. Các key có cùng phần bên trong dấu ngoặc sẽ được hash vào cùng slot; điều này hữu ích khi một script/transaction phải truy cập **nhiều key** trên Cluster. Không đặt mọi key có cùng hashtag toàn hệ nếu không muốn tạo hot slot.

Java service cần xác thực tenant và escape/encode các thành phần key theo quy tắc rõ ràng để tránh hai định danh khác nhau vô tình sinh cùng key. Không lưu kiểu Java object serialization không kiểm soát; codec, version và TTL phải được kiểm thử khi thay đổi schema.

## 3. `SET NX`, `XX` và TTL: ghi có điều kiện trong một lệnh

`SET` có các tùy chọn để chỉ áp dụng lệnh trong một số điều kiện:

~~~redis
SET checkout:order-91 "in-progress" NX EX 60
SET session:user-12 "new-value" XX KEEPTTL
~~~

- `NX`: chỉ set **nếu key chưa tồn tại** tại thời điểm lệnh được xử lý.
- `XX`: chỉ set **nếu key đã tồn tại**.
- `EX seconds`/`PX milliseconds`: đặt hạn sử dụng khi ghi.
- `KEEPTTL`: giữ thời hạn hiện có thay vì xóa TTL theo hành vi mặc định của `SET`.

**Lưu ý:** `XX` không phải CAS theo giá trị cũ hoặc version. Nếu hai client cùng cập nhật một key đang có, cả hai vẫn có thể ghi đè nhau, trừ khi có điều kiện bổ sung. Với Redis phiên bản mới có thêm một số tùy chọn so sánh, nhưng ví dụ này dùng các lựa chọn thông dụng và không giả định tính năng có trên mọi server.

### 3.1. Tạo key và TTL phải là một thao tác

**Không nên làm như sau:**

~~~redis
SETNX checkout:order-91 in-progress
EXPIRE checkout:order-91 60
~~~

Nếu process Java chết hoặc connection mất **giữa hai lệnh**, key có thể tồn tại **không có TTL**, gây kẹt trạng thái lâu hơn hợp đồng. Thay bằng:

~~~redis
SET checkout:order-91 in-progress NX EX 60
~~~

Đây là một lệnh đơn nguyên tử: hoặc tạo key với TTL hoặc điều kiện `NX` thất bại. Nhưng nếu response mất sau khi Redis đã set, caller không biết kết quả cho đến khi **tra lại key và xác minh giá trị/operation ID**; không coi timeout là “chưa tạo”.

### 3.2. Ví dụ Lettuce

~~~java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

boolean createTemporaryCheckout(
        RedisCommands<String, String> redis,
        String orderId,
        String operationId) {

    String key = "checkout:{" + orderId + "}";
    String reply = redis.set(
        key, operationId,
        SetArgs.Builder.nx().ex(60)
    );
    return "OK".equals(reply);
}
~~~

Trong Lettuce sync API, khi `SET ... NX` không áp dụng vì key đã tồn tại, reply có thể là `null`; khi được áp dụng là `OK`. **Không ghi giá trị “success” mới sau khi nhận `null`**: đọc lại và so sánh operation ID nếu muốn phân biệt request lặp với một request khác đã giữ khóa.

Ví dụ trả `boolean` chỉ phù hợp minh họa **kết quả có ACK**. Trong API thật, exception khi write timeout phải được mô hình hóa **riêng** với `false`; nếu checkout ảnh hưởng nghiệp vụ quan trọng, cần trạng thái `Indeterminate`/đối soát.

### 3.3. TTL là một điều kiện cần kiểm thử

~~~redis
TTL checkout:order-91
# -2: key không còn tồn tại
# -1: key có tồn tại nhưng không có expiration
# số >= 0: thời gian còn lại tính theo giây
~~~

`SET` thông thường có thể **xóa TTL cũ** trừ khi đặt tùy chọn phù hợp như `KEEPTTL` hoặc expiration mới. `INCR` trên key số đã tồn tại thường giữ TTL, nhưng tạo key mới bằng `INCR` **không tự đặt TTL**. Đừng cho rằng một lần `EXPIRE` riêng sẽ luôn chạy sau lệnh tạo hoặc tăng khi Java có thể crash giữa các bước.

Một key hết hạn có thể xuất hiện trở lại sau khi được tạo mới bởi request khác. Nếu key là dấu “đã xử lý payment”, TTL ngắn có thể khiến lệnh cũ được thực hiện **lần thứ hai** sau khi dedupe marker hết hạn. Thời gian lưu idempotency marker phải tương thích **toàn bộ vòng đời retry/đối soát** chứ không lấy TTL cache mặc định.

## 4. Bộ đếm: dùng phép tăng nguyên tử thay cho đọc–sửa–ghi

Redis hỗ trợ nhiều primitive số nguyên:

| Command | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `INCR key` | Tăng một đơn vị, tự tạo key số 0 nếu thiếu trước khi tăng | `INCR views:sku-01` |
| `DECR key` | Giảm một đơn vị | `DECR remaining` |
| `INCRBY key amount` | Tăng số nguyên lượng xác định (có thể âm) | `INCRBY views:sku-01 5` |
| `DECRBY key amount` | Giảm số nguyên lượng dương | `DECRBY available:sku-01 3` |
| `HINCRBY key field amount` | Tăng một field số nguyên trong Redis Hash | `HINCRBY inventory:sku-01 available -3` |
| `INCRBYFLOAT` / `HINCRBYFLOAT` | Tăng số thực dạng biểu diễn Redis | Chỉ dùng khi sai số/serialization phù hợp nghiệp vụ |

Ví dụ thực tế:

~~~redis
SET views:sku-01 0
INCR views:sku-01
INCRBY views:sku-01 5
GET views:sku-01
# "6"
~~~

Lettuce:

~~~java
Long totalViews = redis.incrby("views:sku-01", 5L);
Long available = redis.hincrby(
    "inventory:sku-01", "available", -3L
);
~~~

`INCR`/`INCRBY` và `HINCRBY` vận hành trên **giá trị số nguyên 64-bit có dấu** theo quy tắc Redis, có thể báo lỗi khi chuỗi không hợp lệ hoặc vượt miền. Nếu field thiếu, một số primitive số nguyên tạo field/key bắt đầu từ 0; cần kiểm tra điều này có hợp đồng nghiệp vụ đúng không. Không để **thiếu bản ghi tồn kho** vô tình được tạo như bản ghi có số lượng âm.

### 4.1. Atomic increment không bảo vệ bất biến “không âm”

~~~text
available = 2

Request A: HINCRBY inventory available -2 -> 0
Request B: HINCRBY inventory available -2 -> -2
~~~

Hai lệnh đều nguyên tử nhưng hệ vẫn bán quá số lượng có sẵn. Muốn “chỉ trừ nếu `available >= quantity`”, cần **kiểm tra và sửa cùng một operation có điều kiện** (Lua/Redis Function hoặc `WATCH` + `MULTI`/`EXEC`) thay vì:

~~~redis
HGET inventory available
# nếu >= 2 thì ...
HINCRBY inventory available -2
~~~

Hai round trips tạo khoảng cho request khác chen vào. `MULTI` chỉ gom lệnh để chạy tuần tự; nếu đặt `HGET` **bên trong** `MULTI`, Java không thể dùng kết quả đó để quyết định có queue `HINCRBY` hay không theo cách đồng bộ thông thường. Phải đọc trước có `WATCH` hoặc đẩy logic điều kiện vào script/Function.

### 4.2. Bộ đếm nào được phép “ít hơn thực tế”?

Một `pageViews` phục vụ dashboard có thể chấp nhận **at-least-once** hoặc **approximate** theo SLA; một `remainingSeats` hay `reservedInventory` quyết định bán chỗ thì không. Với dữ liệu cho phép sai số, giới hạn retry hoặc chấp nhận trùng là **chọn lựa nghiệp vụ**, không phải hệ quả mặc định của Redis.

Nếu cần thống kê lượt xem chính xác theo event, có thể ghi event ID vào log có thẩm quyền và xây projection Redis từ các event đã dedupe. Chỉ gọi `INCR` mỗi lần nhận HTTP request không thể tự đảm bảo mỗi người dùng/sự kiện được đếm đúng một lần khi client retry hoặc message redelivery.

### 4.3. Tránh tính tiền bằng số thực không kiểm soát

`INCRBYFLOAT` hữu ích với số đo không đòi hỏi Decimal chính xác, nhưng **không nên dùng trực tiếp cho số dư tài chính có quy định scale**. Chọn số nguyên theo đơn vị nhỏ nhất nếu miền giá trị phù hợp, hoặc lưu decimal canonical và cập nhật qua nguồn hỗ trợ arithmetic/transaction phù hợp. Không chuyển Java `BigDecimal` sang `double` rồi kỳ vọng có thể đối soát chính xác đến từng đồng.

## 5. Idempotency: bảo vệ một ý định khi lệnh được gửi lại

**Atomicity** nghĩa là lệnh được áp dụng như một thao tác không bị chen ngang trên Redis primary. **Idempotency** nghĩa là cùng một ý định nghiệp vụ được lặp lại không tạo thêm tác động vượt quá một lần. Hai khái niệm độc lập:

~~~text
Java                           Redis
 | INCRBY reserved 1              |
 | -----------------------------> | reserved = 11
 |     ACK bị mất                 |
 | <--------------- X ---------- |
 | timeout, gửi INCRBY lần 2       |
 | -----------------------------> | reserved = 12
~~~

Redis có thể thực hiện **hai lệnh nguyên tử hoàn toàn hợp lệ**, nhưng nghiệp vụ chỉ có **một yêu cầu giữ chỗ**. Vì thế, với tác động có thể gây hại khi lặp, client phải giữ **operation ID ổn định** qua retry.

Một hợp đồng minh họa:

~~~java
import java.util.UUID;

record ReserveInventory(
    UUID operationId,
    String tenantId,
    String sku,
    long quantity
) {}

sealed interface ReserveOutcome
    permits ReserveOutcome.Applied,
            ReserveOutcome.Duplicate,
            ReserveOutcome.Rejected,
            ReserveOutcome.Indeterminate {
    record Applied(UUID operationId) implements ReserveOutcome {}
    record Duplicate(UUID operationId) implements ReserveOutcome {}
    record Rejected(String reason) implements ReserveOutcome {}
    record Indeterminate(UUID operationId) implements ReserveOutcome {}
}
~~~

`Duplicate` chỉ có ý nghĩa khi server có bằng chứng **cùng operation ID và cùng payload** trước đó đã được quyết định. Nếu một key trùng ID được sử dụng cho payload khác, phải từ chối thay vì coi là retry hợp lệ.

### 5.1. Hai bước “đặt marker rồi tăng” chưa đủ

~~~redis
SET processed:<opId> 1 NX EX 3600
HINCRBY inventory:sku-01 available -1
~~~

Nếu bước một thành công rồi JVM crash trước bước hai, hệ có dấu “đã xử lý” nhưng chưa trừ tồn. Nếu đảo thứ tự, crash sau trừ nhưng trước marker sẽ dẫn đến trừ lần hai khi retry.

**Giải pháp cần một ranh giới thao tác gồm điều kiện, thay đổi và ghi quyết định** (ví dụ script truy cập các key cùng slot trên Redis Cluster, hoặc nguồn khác có transaction phù hợp), đồng thời thiết kế retention và quy trình phục hồi sau failover.

### 5.2. TTL của dedupe marker là một phần của hợp đồng

Nếu caller có thể retry trong 24 giờ nhưng `processed:<opId>` hết hạn sau 10 phút, một request trễ có thể bị thực hiện lại sau khi marker biến mất. Không có số TTL “đúng cho mọi ứng dụng”.

Một decision ledger tồn tại dài hạn có thể tốn nhiều RAM nếu lưu ở Redis cho mọi command. Với thao tác đơn hàng/thanh toán cần giữ lâu, nên cân nhắc một **nguồn có thẩm quyền khác** và dùng Redis để tăng tốc, thay vì lưu marker vô thời hạn mà không có capacity plan.

## 6. `WATCH` + `MULTI` + `EXEC`: optimistic concurrency

Khi thao tác phụ thuộc trạng thái đã đọc, Redis hỗ trợ `WATCH` để theo dõi key. Nếu key bị thay đổi trước khi `EXEC`, transaction **bị hủy**, không áp dụng các lệnh đã queue:

~~~text
Java A                                  Java B
WATCH inventory:sku-01
HGET available -> 5
                                        HINCRBY available -3 -> 2
MULTI
HINCRBY available -3 (QUEUED)
EXEC -> abort vì key đã đổi
~~~

Nếu Java A đọc lại sau khi thấy abort, nó sẽ biết available chỉ còn 2 và có thể từ chối giữ chỗ 3, thay vì làm available âm.

### 6.1. Quy trình đúng

~~~redis
WATCH inventory:sku-01
HGET inventory:sku-01 available
# Java đọc, kiểm tra số lượng và nghiệp vụ

MULTI
HINCRBY inventory:sku-01 available -3
HINCRBY inventory:sku-01 version 1
EXEC
~~~

Nếu trong thời gian từ `WATCH` tới `EXEC` key bị thay đổi (kể cả bởi eviction/expiry theo phiên bản hiện hành), `EXEC` trả **null/aborted transaction** theo RESP semantics; Lettuce biểu diễn bằng `TransactionResult.wasDiscarded()`. Khi đó cần **đọc lại và đánh giá nghiệp vụ**, không chỉ gửi lại cùng thao tác vào một trạng thái giả định.

**Khi không muốn tiếp tục:** gọi `UNWATCH` trước khi dùng tiếp connection ngoài transaction; `EXEC`, `DISCARD` và đóng connection cũng xóa trạng thái WATCH theo semantics tương ứng.

### 6.2. `MULTI` không tự biết kết quả `HGET` để rẽ nhánh

~~~redis
MULTI
HGET inventory:sku-01 available
HINCRBY inventory:sku-01 available -3
EXEC
~~~

Trong transaction, Redis **queue lệnh trước `EXEC`**, nên Java không có giá trị `HGET` để quyết định có queue `HINCRBY` vào thời điểm cần. Hơn nữa, nếu `HINCRBY` làm số tồn âm, Redis vẫn thực thi lệnh đó đúng cú pháp. `WATCH` hoặc server-side Lua/Function mới cung cấp logic điều kiện.

### 6.3. Không có rollback cho lỗi thực thi trong `EXEC`

~~~redis
SET tx:key "abc"
MULTI
INCR tx:key
SET tx:other "done"
EXEC
~~~

`INCR tx:key` lỗi vì giá trị không phải số, nhưng `SET tx:other "done"` **vẫn có thể được áp dụng**: Redis không rollback các lệnh khác khi một lệnh đã queue gặp runtime error trong `EXEC`. Lỗi **khi queue trước EXEC** có thể khiến toàn transaction không chạy theo ngữ nghĩa Redis hiện hành; đó là tình huống khác.

Vì vậy, trước khi queue thao tác quan trọng, phải kiểm tra **kiểu dữ liệu và tiền điều kiện**, hiểu rằng một client khác có thể thay đổi dữ liệu giữa đọc và ghi trừ khi được WATCH, và **không dựa vào rollback** để bảo vệ invariant. Nếu cần tất cả thay đổi hoặc không thay đổi theo logic nghiệp vụ, xem Lua/Function được viết cẩn thận hoặc một kho hỗ trợ transaction phù hợp.

## 7. Lettuce: transaction theo connection và retry có giới hạn

Ví dụ sau giữ chỗ một số lượng trên Hash `inventory:{tenant-a:sku-01}` khi còn đủ hàng. Mỗi attempt sử dụng **một connection riêng** để không bị thread khác chen vào trạng thái `WATCH`/`MULTI`. Để mã ngắn và dễ chạy trong môi trường học tập, ví dụ mở connection theo attempt; production có thể dùng pool có health check, nhưng phải đảm bảo mỗi transaction độc quyền connection đến khi hoàn tất.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.concurrent.ThreadLocalRandom;

enum ReserveResult {
    APPLIED, NOT_FOUND, INSUFFICIENT, CONTENDED
}

final class WatchInventoryService {
    private final RedisClient client;

    WatchInventoryService(RedisClient client) {
        this.client = client;
    }

    ReserveResult reserve(String key, long requested)
            throws InterruptedException {
        if (requested <= 0) throw new IllegalArgumentException("quantity");

        for (int attempt = 1; attempt <= 3; attempt++) {
            try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
                RedisCommands<String, String> redis = connection.sync();

                redis.watch(key);
                String rawAvailable = redis.hget(key, "available");
                if (rawAvailable == null) {
                    redis.unwatch();
                    return ReserveResult.NOT_FOUND;
                }

                long available = Long.parseLong(rawAvailable);
                if (available < requested) {
                    redis.unwatch();
                    return ReserveResult.INSUFFICIENT;
                }

                redis.multi();
                // Trong sync transaction, response lệnh queued có thể null.
                redis.hincrby(key, "available", -requested);
                redis.hincrby(key, "version", 1L);
                TransactionResult tx = redis.exec();

                if (!tx.wasDiscarded()) {
                    // Chỉ được coi đã áp dụng nếu các reply trong EXEC
                    // được kiểm tra và không có runtime errors.
                    if (tx.stream().anyMatch(value ->
                            value instanceof Throwable)) {
                        throw new IllegalStateException(
                            "A command failed during EXEC");
                    }
                    return ReserveResult.APPLIED;
                }
                // WATCH abort: có thay đổi trước EXEC.
            }

            if (attempt < 3) {
                Thread.sleep(
                    ThreadLocalRandom.current().nextLong(10, 40));
            }
        }
        return ReserveResult.CONTENDED;
    }
}
~~~

**Giới hạn của ví dụ cần hiểu trước khi áp dụng:**

- Dùng một connection **mỗi attempt** dễ thấy ranh giới nhưng tốn overhead; production cần pool hoặc quản lý connection độc quyền theo transaction.
- Cần **kiểm tra từng phản hồi của `EXEC` theo hợp đồng Lettuce version**: `wasDiscarded() == false` chỉ nói transaction không bị abort bởi `WATCH`, **không** đảm bảo mọi queued command đều thành công. Kiểm tra `Throwable` trong mẫu chỉ mang tính minh họa; adapter production nên phân tích mã lỗi/exception theo API driver.
- `HINCRBY version 1` có thể lỗi nếu field `version` sai kiểu hoặc overflow; không được coi đây là rollback. Dữ liệu phải được khởi tạo/validate hoặc thiết kế thành một lệnh server-side đã kiểm tra trước.
- Mất mạng sau `EXEC` có thể tạo **kết quả chưa xác định**, dù client không nhận `TransactionResult`. Mẫu trên **không có idempotency**, do đó không retry thao tác giữ chỗ sau timeout kiểu ấy mà không đối soát.
- Con số 3 attempts và jitter 10–40 ms chỉ là giá trị **minh họa**. API production cần overall deadline/per-attempt timeout, cancellation, retry budget và metrics; không sleep vô hạn.

### 7.1. Vì sao phải đọc lại sau WATCH abort?

~~~text
attempt #1: available 5; muốn giữ 3
giữa WATCH và EXEC: request khác giữ 4 -> available 1
EXEC aborted
attempt #2: đọc lại available 1 -> INSUFFICIENT
~~~

Nếu chỉ lặp `HINCRBY -3` mà không đọc lại, request sẽ làm available âm. Nếu thay vì giữ tồn kho, request sửa trạng thái đơn hàng, cần **kiểm tra lại business rule** sau lần đọc mới; một status đã `PAID` có thể không được chuyển sang `CANCELLED` nữa.

### 7.2. Cảnh giác với trạng thái transaction khi exception

Nếu exception xảy ra sau `MULTI` nhưng trước `EXEC`, connection có thể còn ở trạng thái transaction. Khi sử dụng pool, phải **discard/reset hoặc loại bỏ connection** theo hợp đồng của pool và driver. Nếu exception xảy ra do **mất kết nối ngay sau gửi `EXEC`**, không được suy rằng Redis đã rollback; phải tra decision record/idempotency key.

Trong ví dụ, `try-with-resources` đóng connection nên tránh dùng lại cùng socket bị bỏ dở, nhưng việc đóng socket **không hoàn tác** một transaction mà Redis đã thực thi. Sự thật nghiệp vụ chỉ có thể xác định qua trạng thái server hoặc cơ chế quyết định đã thiết kế.

## 8. Lua: kiểm tra điều kiện và cập nhật trong một lần xử lý server

Redis cho phép chạy **Lua scripts** bằng `EVAL`/`EVALSHA`. Script thực thi với tính chất **không bị client khác chen lệnh vào giữa** trên server xử lý script; điều này phù hợp khi một business command cần:

1. Kiểm tra lệnh có `operationId` đã xử lý hay chưa.
2. Xác nhận `version` còn đúng và còn đủ tồn kho.
3. Trừ `available`, tăng `version`.
4. Ghi dấu quyết định đã xử lý để retry cùng ID không trừ lần nữa.

Trong ví dụ để giảm lỗi nhiều key, toàn bộ dữ liệu của **một SKU** nằm trong **một Redis Hash**:

~~~redis
HSET inventory:{tenant-a:sku-01} available 8 version 7
# Field idempotency "op:<operationId>" sẽ nằm trong cùng Hash.
~~~

Việc đặt marker `op:...` cùng Hash có ưu điểm **một key, một lệnh cập nhật nhiều field**. Nhược điểm là Hash sẽ tăng kích thước theo số command, không có chính sách tự dọn marker an toàn nếu yêu cầu dedupe lâu dài. Đây là mô hình phục vụ bài học và cần capacity/retention policy trước khi dùng lâu dài.

### 8.1. Script kiểm tra version, tồn kho và operation ID

Script nhận:

~~~text
KEYS[1] = "inventory:{tenant-a:sku-01}"
ARGV[1] = expectedVersion, ví dụ "7"
ARGV[2] = quantity, ví dụ "3"
ARGV[3] = operationId, ví dụ UUID string không rỗng
~~~

~~~lua
-- reserve-inventory.lua: minh họa cho số nguyên 0..1_000_000_000.
local key = KEYS[1]
local expectedVersion = ARGV[1]
local quantityText = ARGV[2]
local operationId = ARGV[3]

-- Kiểm tra chuỗi số nguyên dương ở miền an toàn cho Lua number.
local function parseBoundedNonNegative(text)
    if not text or not string.match(text, "^%d+$") then
        return nil
    end
    if #text > 1 and string.sub(text, 1, 1) == "0" then
        return nil
    end
    local n = tonumber(text)
    if not n or n < 0 or n > 1000000000 then
        return nil
    end
    return n
end

if not operationId or operationId == "" or #operationId > 80 then
    return -4 -- BAD_INPUT
end
local quantity = parseBoundedNonNegative(quantityText)
local expected = parseBoundedNonNegative(expectedVersion)
if not quantity or quantity == 0 or not expected then
    return -4
end

local markerField = "op:" .. operationId
local processedQuantity = redis.call("HGET", key, markerField)
if processedQuantity then
    if processedQuantity == quantityText then
        return 2  -- SAME_OPERATION_ALREADY_APPLIED
    end
    return -3     -- SAME_ID_DIFFERENT_PAYLOAD
end

local rawVersion = redis.call("HGET", key, "version")
local rawAvailable = redis.call("HGET", key, "available")
if not rawVersion or not rawAvailable then
    return -1     -- INVENTORY_NOT_FOUND
end

local version = parseBoundedNonNegative(rawVersion)
local available = parseBoundedNonNegative(rawAvailable)
if not version or not available or version >= 1000000000 then
    return -4     -- CORRUPTED_OR_OUT_OF_RANGE
end
if rawVersion ~= expectedVersion then
    return 0      -- VERSION_CONFLICT
end
if available < quantity then
    return -2     -- INSUFFICIENT_STOCK
end

-- Một HSET ghi cùng lúc trạng thái và marker tại key này.
redis.call("HSET", key,
    "available", tostring(available - quantity),
    "version", tostring(version + 1),
    markerField, quantityText)

return 1          -- APPLIED
~~~

Giá trị trả về:

| Mã | Diễn giải tại application |
| ---: | --- |
| `1` | Áp dụng trừ tồn và lưu marker trong lần chạy script |
| `2` | Cùng operation ID và quantity đã được ghi dấu trước đó |
| `0` | Version hiện tại khác expected version, cần đọc lại/kiểm tra nghiệp vụ |
| `-1` | Chưa có Hash tồn kho hợp lệ |
| `-2` | Không đủ `available` |
| `-3` | Operation ID bị tái sử dụng với quantity khác |
| `-4` | Input hoặc trạng thái số không đúng miền đã hỗ trợ |

**Tại sao phải kiểm tra marker trước version?** Nếu lần đầu đã thành công (version tăng từ 7 lên 8) nhưng ACK bị mất, retry cùng ID vẫn trả `2` thay vì thông báo version conflict. **Tại sao lưu marker trong cùng `HSET`?** Để tránh tình huống cập nhật `available` trước, JVM chết rồi marker không được tạo vì chúng nằm ở hai round trips Java.

**Các giới hạn có chủ đích:**

- Script giới hạn số ở mức `1_000_000_000` vì Lua number thường là số thực 64-bit; việc tùy tiện dùng `tonumber` cho mọi Int64 có thể mất chính xác vượt 2^53. Với bộ đếm 64-bit lớn hoặc money, chọn cách biểu diễn/thuật toán khác.
- Chỉ bảo vệ **operation ID trong phạm vi một Hash/SKU**, không bảo đảm operation ID duy nhất trên **toàn tenant hoặc tất cả SKU**.
- Không có TTL/dọn marker; nếu xóa marker khi caller còn khả năng retry, command có thể bị áp dụng lại. Với throughput lớn phải chọn retention và mô hình ledger thích hợp, thay vì để Hash tăng vô hạn.
- Mẫu ghi marker và trạng thái trong một `HSET` đã hạn chế nguy cơ lỗi ở **nhiều write commands** sau phần kiểm tra. Tuy nhiên Redis Lua script **không phải transaction có rollback**: một runtime error sau khi script đã ghi có thể để lại tác động. Cần validate trước khi ghi, không chạy lệnh có thể lỗi sau khi đã sửa và test lỗi OOM/WRONGTYPE.
- Tính nguyên tử trên primary **không bảo đảm độ bền sau failover bất đồng bộ**. Nếu script đã trả `1` nhưng primary/replica mất dữ liệu theo RDB/AOF/replication policy, marker và quyết định có thể không còn; không gọi đó là exactly-once xuyên mọi sự cố.

### 8.2. Gọi Lua bằng Lettuce

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.UUID;

long reserveAtomically(
        RedisCommands<String, String> redis,
        String script,
        String inventoryKey,
        long expectedVersion,
        long quantity,
        UUID operationId) {

    Long code = redis.eval(
        script,
        ScriptOutputType.INTEGER,
        new String[] { inventoryKey },
        Long.toString(expectedVersion),
        Long.toString(quantity),
        operationId.toString()
    );
    if (code == null) {
        throw new IllegalStateException("Missing Lua result");
    }
    return code;
}
~~~

`script` là nội dung Lua phía trên, được ứng dụng nạp từ một nguồn đã kiểm soát/đóng gói trong binary, **không** ghép string Lua từ input người dùng. Tất cả key mà script đọc/ghi phải được khai báo trong `KEYS` theo yêu cầu API/server; không truyền key động được tạo ngầm từ `ARGV` khi chạy trên Redis Cluster.

Trong code production, nên ánh xạ kết quả số sang `enum`/sealed result kèm metadata, ghi log/metric không chứa payload nhạy cảm. Khi `EVAL` ném exception hoặc timeout, **không biến thành mã `-1`**: kết quả có thể chưa xác định và cần đối soát marker/nguồn có thẩm quyền.

## 9. `EVALSHA`, script cache và Redis Functions

Lặp lại cùng script lớn bằng `EVAL` mỗi request làm tăng payload và chi phí truyền tải. Redis hỗ trợ:

- `SCRIPT LOAD`: nạp Lua script và nhận SHA digest.
- `EVALSHA`: gọi script bằng SHA đã nạp.
- `EVAL`: chạy nội dung script trực tiếp.
- **Redis Functions** (phiên bản hỗ trợ): triển khai library có function đăng ký và gọi bằng `FCALL`, dùng mô hình quản trị/deployment khác script cache.

Ví dụ Redis CLI:

~~~redis
SCRIPT LOAD "return ARGV[1]"
# Trả SHA digest.
EVAL "return ARGV[1]" 0 hello
# "hello"
~~~

Java Lettuce:

~~~java
import io.lettuce.core.ScriptOutputType;

String lua = "return ARGV[1]";
String sha = redis.scriptLoad(lua);
String echo = redis.evalsha(
    sha,
    ScriptOutputType.VALUE,
    new String[0],
    "hello"
);
~~~

**Không giả định script cache tồn tại vĩnh viễn.** Sau restart/failover, flush, chuyển node hoặc những cơ chế cache theo phiên bản, `EVALSHA` có thể trả `NOSCRIPT`; adapter nên nạp lại script an toàn từ nội dung đã triển khai hoặc dùng `EVAL` khi thích hợp. Khi chạy Redis Cluster, script phải có mặt/nạp được tại node sẽ thực thi key tương ứng.

**Không tạo Lua source mới cho mỗi operation ID**. Những giá trị động cần nằm trong `KEYS` và `ARGV`; nếu ghép UUID vào source Lua rồi `SCRIPT LOAD`, script cache có thể phình theo số request.

Redis Functions có vòng đời deployment/replication/persistence riêng theo phiên bản và configuration; phải quản lý tên function/library, version, rollback và khả năng tương thích khi triển khai nhiều Redis nodes. Không tự chuyển `EVALSHA` sang `FCALL` mà không kiểm tra server hỗ trợ.

### 9.1. Script dài có thể chặn Redis

Lua script thực thi trên server và chặn các thao tác khác trong lúc chạy theo model Redis; script duyệt hàng triệu phần tử hoặc gọi lệnh cực nặng có thể **làm tăng p99 latency cho nhiều client**.

Hạn chế loop, payload và số key; đo latency; tránh làm I/O hoặc tính toán dài trong script. Với một batch lớn, hãy chia task thành đơn vị có thể restart thay vì cố chạy toàn bộ migration trong một script duy nhất. Các cơ chế kill/restart script có giới hạn khi script đã ghi, nên không xem “script quá chậm thì kill” là giải pháp an toàn.

## 10. `MULTI/EXEC`, Lua, pipeline và atomic command: chọn đúng công cụ

| Nhu cầu | Lựa chọn ưu tiên | Lý do |
| --- | --- | --- |
| Tăng một counter | `INCR`, `INCRBY`, `HINCRBY` | Một command nguyên tử, ít round trip |
| Tạo key kèm TTL nếu chưa có | `SET ... NX EX` | Điều kiện tồn tại và TTL cùng lệnh |
| Thêm member vào tập | `SADD` | Trùng member được kiểm soát theo giá trị |
| Chạy nhiều lệnh **đều hợp lệ** không cần đọc rẽ nhánh | `MULTI`/`EXEC` | Không bị client khác chen giữa các lệnh trong EXEC |
| Đọc trước, xác minh key chưa đổi, rồi cập nhật | `WATCH`/`MULTI`/`EXEC` | OCC và abort khi contention |
| Kiểm tra business rule + cập nhật trong một lần xử lý | Lua `EVAL` hoặc Function | Logic chạy ở server, không có khoảng GET–SET từ client |
| Gửi nhiều lệnh để giảm network round trips nhưng chấp nhận độc lập | Pipelining/batching | **Không** tạo transaction/atomicity |
| Quyết định có yêu cầu transaction bền xuyên nhiều kho | Thiết kế nguồn quyết định và saga/outbox phù hợp | Redis không tự commit nguyên tử với hệ khác |

### 10.1. Pipeline không đồng nghĩa transaction

~~~text
Pipelining:
  client gửi SET a, SET b, INCR c liên tiếp
  server có thể xử lý lệnh client khác chen giữa, tùy luồng nhận lệnh

MULTI/EXEC:
  MULTI
  SET a ...
  SET b ...
  INCR c
  EXEC -> các lệnh queued thực thi liên tiếp không bị client khác chen giữa
~~~

**Pipelining** cải thiện throughput bằng cách giảm chờ phản hồi mạng, nhưng không bảo vệ invariant trên nhiều bước và không giải quyết lost update. Với async Lettuce, nhiều `RedisFuture` cũng không tự tạo transaction; phải dùng protocol phù hợp.

### 10.2. Lua cũng không có rollback tự động nếu lỗi giữa chừng

Một Lua script:

~~~lua
redis.call("SET", KEYS[1], "done")
redis.call("INCR", KEYS[2])  -- Có thể lỗi WRONGTYPE nếu key chứa text.
return 1
~~~

nếu lệnh `INCR` thất bại, `SET` trước đó **có thể đã được thực hiện**. Tính “atomic” của script nhấn mạnh không client khác chen vào trong khoảng thực thi, **không đồng nghĩa rollback các thay đổi đã xảy ra nếu runtime error**.

Trước khi ghi, validate types, ranges và invariant; cố gắng dùng ít lệnh ghi có thể lỗi nhất (ví dụ một `HSET` với nhiều field trong ví dụ tồn kho). Nếu nghiệp vụ cần rollback chuẩn trong nhiều record, cân nhắc database hoặc ranh giới transaction khác.

## 11. Thao tác nhiều key và giới hạn Redis Cluster

Trong Redis standalone, một `MULTI/EXEC` hay Lua script có thể tham chiếu nhiều key trên cùng instance. Với **Redis Cluster**, dữ liệu được phân theo **hash slots**, mỗi slot được một primary tại một thời điểm xử lý. Phần lớn thao tác **multi-key có yêu cầu atomicity** phải sử dụng các key **trong cùng hash slot**; không thể gửi một transaction với tùy ý các key nằm trên hai primaries khác nhau rồi kỳ vọng tất cả commit nguyên tử.

~~~text
Redis Cluster

Primary A: slot 0..5460           Primary B: slot 5461..10922
  stock:{order-91}                  invoice:{order-92}
  dedupe:{order-91}:op-1            ...
          |
     cùng hash tag {order-91}
     => cùng hash slot
~~~

Ví dụ các key:

~~~text
cart:{tenant-a:cart-91}
cart-items:{tenant-a:cart-91}
cart-version:{tenant-a:cart-91}

stock:{tenant-a:sku-01}
reserve-decision:{tenant-a:sku-01}:operation-abc
~~~

Mỗi **nhóm** dùng chung hashtag và có thể được đặt cùng slot, nhưng **giữa hai nhóm** không mặc định cùng slot. Nếu đặt `cart:{tenant-a}` cho mọi giỏ của tenant cực lớn, bạn có thể biến cả tenant thành một **hot slot**; chọn hashtag theo **đơn vị nghiệp vụ cần nguyên tử**, ví dụ một cart hoặc một SKU, không phải toàn hệ.

### 11.1. Cross-slot là lỗi mô hình, không phải lỗi cần retry vô hạn

~~~redis
MGET stock:{sku-A} stock:{sku-B}
# Trên Cluster, hai key khác slot có thể gây CROSSSLOT.
~~~

Không xử lý `CROSSSLOT` bằng việc retry sau 10 ms: các key vẫn được hash khác slot. Cần:

1. Thay cách tổ chức key/hash tag nếu business unit thực sự phải cập nhật cùng slot.
2. Chia workflow thành các **quyết định đơn vị nhỏ** rồi phối hợp bằng saga/queue/idempotency nếu thao tác xuyên slot.
3. Di chuyển invariant cần commit chung tới một **nguồn có thẩm quyền phù hợp**, không giả lập transaction đa node trong Java.

Không dùng tính năng ngoại lệ cho script truy cập cross-slot (nếu có ở một phiên bản) như nền tảng của transaction phân tán. Script/function và declared keys phải tuân thủ ranh giới định tuyến của Redis Cluster đang vận hành.

### 11.2. Resharding, MOVED/ASK và transient errors

Khi slot được chuyển node, Redis Cluster client có thể nhận các chỉ dẫn routing như `MOVED`/`ASK`. Lettuce Redis Cluster client hỗ trợ định tuyến/refresh topology theo phiên bản và cấu hình; **không tự dựng một vòng retry vô hạn cho mọi command**.

Với lệnh đọc idempotent, retry sau thay đổi topology thường ít rủi ro hơn. Với một script hoặc `INCRBY` đã được Redis thực thi nhưng response mất, Java có thể không biết nó đã hoàn tất; chuyển tới node khác và gửi lại **không tự an toàn**. Cần operation ID/decision record và điều kiện chống lặp thuộc cùng ranh giới đã thiết kế.

### 11.3. Atomicity của Lua vẫn có ranh giới

Script `reserve-inventory.lua` dùng **một key**, nên không cần kiểm tra nhiều hash slots trong ví dụ. Nếu tách marker thành key thứ hai, phải truyền cả **hai key qua `KEYS`** và dùng hashtag giống nhau. Tuy nhiên “hai key cùng slot” chỉ cho phép Redis chạy logic trên **một primary**, **không bảo đảm bền qua failover, rollback khi runtime error hoặc transaction với hệ thống ngoài**.

## 12. Distributed locks: `SET NX PX`, token và fencing

Một số workflow muốn chỉ một worker xử lý một tài nguyên trong một thời điểm. Redis thường được dùng để tạo **lease lock**:

~~~redis
SET lock:{job-91} "random-owner-token" NX PX 30000
~~~

Nếu trả `OK`, worker giành được key tại Redis instance nhận lệnh và lock có TTL 30 giây. Nếu trả null, key đã tồn tại và worker phải quyết định chờ, từ chối hoặc thử lại có giới hạn.

**Không dùng `SETNX` riêng rồi `EXPIRE` riêng** nếu TTL là một phần thiết yếu của lock. Worker chết giữa hai lệnh có thể làm lock không hết hạn.

### 12.1. Không `DEL` lock vô điều kiện

~~~text
T0 Worker A lấy lock, TTL=30s
T1 Worker A bị pause 45s (GC/stop-the-world)
T2 Lock hết TTL; Worker B lấy lock với token khác
T3 Worker A tỉnh lại, gọi DEL lock
T4 Worker C có thể lấy lock dù Worker B vẫn đang làm
~~~

Vì vậy release phải là **compare token rồi xóa trong cùng một thao tác**:

~~~lua
-- KEYS[1] = lock key
-- ARGV[1] = random owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Java có thể gọi script ngắn này bằng `EVAL` với `ScriptOutputType.INTEGER`. Token nên ngẫu nhiên/khó đoán cho mỗi lần **giành lock**, không dùng chuỗi cố định như `"worker-1"` cho mọi lượt.

### 12.2. TTL lease không loại trừ worker cũ đã hết hạn

Ngay cả khi Worker A không xóa nhầm lock của B, A có thể tiếp tục **ghi vào database bên ngoài** sau khi lease hết hạn. Nếu database chỉ nhìn “request hợp lệ” mà không kiểm tra token, cả A và B có thể sửa cùng một tài nguyên:

~~~text
Worker A lấy lock, bắt đầu công việc lâu
     -> A pause, lock hết hạn
Worker B lấy lock, cập nhật MongoDB
     -> A tiếp tục, cập nhật MongoDB bằng trạng thái cũ
~~~

Với invariant quan trọng, cần **fencing token tăng đơn điệu và được nơi lưu dữ liệu có thẩm quyền kiểm tra**, hoặc một transaction/conditional write trên chính nguồn quyết định. Một random lock token chỉ giúp xác định chủ sở hữu để release, **không phải fencing token có thứ tự**.

Fencing yêu cầu một cơ chế sinh token và kiểm tra thứ tự đáng tin cậy theo failure model. Redis `INCR` có thể cung cấp bộ đếm nguyên tử trên primary nhưng **không tự bảo đảm token không lùi sau failover mất ghi**. Nếu yêu cầu loại trừ nghiêm ngặt xuyên cluster failure, cần xem xét mô hình có thẩm quyền mạnh hơn.

**Không dùng Redis lock như lời đảm bảo duy nhất rằng chỉ một thanh toán được thực thi**. Thanh toán phải có idempotency key ở provider và nguồn quyết định bền/đối soát phù hợp.

## 13. TTL, eviction và rate limiting dưới concurrency

Redis key có TTL và có thể bị xóa bởi expiration/eviction. Điều này tương tác trực tiếp với thao tác có điều kiện và bộ đếm.

### 13.1. Tăng bộ đếm cửa sổ thời gian: race giữa `INCR` và `EXPIRE`

Một mô hình rate limit cơ bản theo cửa sổ cố định:

~~~text
windowKey = rate:{tenant-a:user-12}:minute-123
counter = INCR windowKey
if counter == 1:
    EXPIRE windowKey 60
if counter > limit:
    reject
~~~

Nhược điểm: nếu Java crash sau `INCR` đầu tiên nhưng trước `EXPIRE`, key có thể **không hết hạn**. Hơn nữa hai round trips có thể bị client khác chen vào. Để bảo đảm count và TTL được thiết lập cùng điều kiện, có thể viết Lua script:

~~~lua
-- KEYS[1]: rate-limit key cho cửa sổ đã xác định
-- ARGV[1]: TTL seconds đã validate
-- ARGV[2]: limit (số nguyên dương)
local ttl = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not ttl or not limit or ttl < 1 or ttl > 3600
   or limit < 1 or limit > 1000000 then
    return -1
end
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
if current > limit then
    return 0  -- OVER_LIMIT
end
return current -- 1..limit
~~~

Mẫu này là **fixed-window counter**, không phải sliding-window/token-bucket hoàn chỉnh. Một client có thể gửi gần `limit` request cuối cửa sổ và `limit` request đầu cửa sổ mới, tạo **burst** khoảng ranh giới; nếu cần chính sách chặt hơn, đánh giá sliding window hoặc token bucket với data model phù hợp.

Một cách khác là dùng `SET ... NX EX` cho initialization và `INCR`, nhưng vẫn cần hiểu race và policy timeout. Script trên không xử lý đầy đủ idempotency mỗi HTTP request: request được gửi lại sau timeout có thể tăng counter lần hai, kể cả khi script nguyên tử. Rate limiter đôi khi chấp nhận đặc tính này; **business ledger** thì không.

### 13.2. Sử dụng TTL phải gắn với identity của cửa sổ

Nếu key `minute-123` được tính từ **đồng hồ trên từng JVM**, clock skew có thể khiến những instance ghi vào cửa sổ khác nhau. Cần thống nhất nguồn thời gian và cách tính window; nếu dùng thời gian server trong Lua, phải hiểu các giới hạn version/script determinism và chế độ replication đang dùng.

Một rule rate limit theo tenant/user nên dùng key name ổn định, giới hạn key cardinality và thời hạn lưu. Với API phân tán, không chỉ dựa vào `synchronized` trong Java vì mỗi instance có bộ nhớ và lock khác nhau.

### 13.3. Eviction có thể làm mất marker và phá giả định

Nếu Redis sử dụng policy như `allkeys-lru` hoặc các chính sách eviction khác, **key idempotency, counter hoặc lock** có thể bị loại do memory pressure, dẫn tới tái xử lý hoặc bỏ giới hạn sớm. Redis có thể dùng `noeviction` để tránh loại key theo eviction policy, nhưng khi hết RAM, **lệnh ghi có thể lỗi**; đó là đánh đổi availability/capacity, không phải bảo đảm độ bền.

Với dữ liệu gốc hoặc decision marker quan trọng, phải xem xét memory policy, TTL, AOF/RDB, replication, backup và nơi lưu quyền quyết định. Không lưu dấu “đã charge payment” với eviction/TTL của cache hình ảnh.

## 14. Timeout, retry và failover: atomicity chưa phải exactly-once

Một request Java có thể rơi vào nhiều trạng thái:

~~~text
Java                       Redis primary
 | EVAL reserve.lua              |
 | ----------------------------> | áp dụng HSET và marker
 |          response=1           |
 | <------------ X mất mạng ---- |
 |
 | Java timeout -> đã áp dụng hay chưa?
~~~

Nếu marker ở Redis vẫn còn, việc **tra lại cùng operation ID** có thể chứng minh đã xử lý theo phạm vi key. Nhưng khi primary crash và failover sang replica chưa nhận ghi, dữ liệu marker và bản cập nhật cũng có thể bị mất theo replication/persistence policy. Vì vậy cần phân biệt:

- **Command atomicity:** một lệnh/script/transaction có ranh giới thực thi trên một Redis server.
- **Idempotency trên dữ liệu hiện tại:** operation ID được lưu và kiểm tra tại cùng trạng thái Redis còn tồn tại.
- **Durability:** RDB/AOF, fsync và storage có thể khôi phục những thao tác nào khi crash.
- **Failover behavior:** replica nào được chọn, đã nhận những ghi nào trước khi primary mất.
- **End-to-end business exactly-once:** còn cần giao thức với nguồn quyết định và mọi external side effect; không tự có từ Redis.

### 14.1. Phân loại lỗi

| Kết quả | Tín hiệu | Hành vi phù hợp |
| --- | --- | --- |
| **APPLIED** | `SET NX` trả `OK`; Lua trả `1`; `EXEC` có kết quả hợp lệ | Trả kết quả theo write policy, ghi nhận operation ID |
| **ALREADY_DONE** | Có marker cùng operation ID/payload hoặc Lua trả `2` | Trả quyết định trước đó; không thực thi lại |
| **CONFLICT** | `WATCH` abort; version mismatch; NX đã có key khác | Đọc lại, đánh giá invariant, bounded retry nếu hợp lệ |
| **REJECTED** | Không đủ hàng, input ngoài miền, quyền bị từ chối | Không retry theo mặc định |
| **TRANSIENT** | Connection/routing/cluster đang phục hồi | Chỉ retry thao tác replay-safe, theo budget |
| **INDETERMINATE** | Timeout sau gửi lệnh có thể đã áp dụng | Đối soát; không trả NotFound hoặc tự xác nhận thất bại |
| **PERMANENT** | WRONGTYPE, serialization/schema/ACL không phù hợp | Sửa dữ liệu/cấu hình/quyền, không retry vô hạn |

Không bắt tất cả `RedisException` rồi trả `false`. `null` từ `GET` **chỉ là cache miss** khi lệnh GET thực sự đã hoàn tất; nếu Redis outage, đó là lỗi kết nối, không phải bằng chứng key vắng mặt.

### 14.2. RDB/AOF và replication bảo vệ những thứ khác nhau

Redis có RDB snapshots và AOF với các chính sách fsync. Khi dùng replication primary–replica phổ biến, việc nhân bản thường **bất đồng bộ**. Một command có thể được primary ACK rồi biến mất khỏi trạng thái của replica được promote nếu replica chưa nhận ghi đó.

Lệnh như `WAIT` (và `WAITAOF` ở những phiên bản hỗ trợ) có thể cung cấp bằng chứng bổ sung rằng replica đã nhận/ghi tới một điểm, nhưng **không biến Redis thành consensus database** và không làm transaction của Redis nguyên tử với MongoDB/Cassandra/Neo4j.

Nếu nguồn có thẩm quyền của `Order` là MongoDB, một `OrderView` bị mất trong Redis sau failover có thể được rebuild, chấp nhận projection lag theo SLO. Nếu Redis là nguồn duy nhất trừ tiền hoặc giữ tồn kho đã xác nhận, mất ghi sau failover là **vấn đề nghiệp vụ**, không chỉ cache miss.

### 14.3. Retry theo deadline và số attempts

Ví dụ giới hạn:

~~~text
maxAttempts = 3   (bao gồm lần đầu)
totalDeadline = 800 ms

attempt #1 -> WATCH conflict
backoff jitter 10..30 ms
attempt #2 -> WATCH conflict
backoff jitter 20..60 ms
attempt #3 -> APPLIED hoặc trả CONFLICT
~~~

Đây chỉ là ví dụ; không tồn tại con số chung cho mọi service. Mỗi attempt phải tuân thủ **thời gian còn lại** của request; driver timeout không được lớn hơn deadline chung. Nếu có retry ở Lettuce, service và API gateway, cần hiểu số lần thực sự ở từng tầng để tránh **retry amplification**.

**Chỉ retry conflict sau khi đọc lại và business rule còn đúng**. Với write timeout, nếu không có idempotency/decision verification, việc gửi lại trực tiếp `INCRBY`, `LPUSH` hoặc operation thanh toán có thể nhân đôi tác động.

## 15. Ranh giới liên kho: Redis không tự commit cùng MongoDB, Cassandra, Neo4j

Một ứng dụng có thể gọi nhiều repository trong cùng method:

~~~java
// PSEUDOCODE: không phải một transaction phân tán.
mongoOrders.confirm(orderId);
redisStock.decrement(sku, quantity);
cassandraHistory.append(event);
neo4jGraph.linkCustomerOrder(customerId, orderId);
~~~

Giả sử MongoDB thành công nhưng Redis timeout:

- Redis **có thể đã trừ** nhưng response bị mất.
- Cassandra/Neo4j có thể chưa nhận event.
- Retry toàn bộ method có thể **xác nhận Order hoặc trừ tồn lần nữa**.
- `@Transactional` của một database **không tự bao bọc các database khác**.

Một phương án an toàn hơn là xác định **một nguồn quyết định có thẩm quyền** theo miền, lưu quyết định với `operationId` và event/outbox ở ranh giới hỗ trợ, rồi cập nhật các projection khác bằng consumer có idempotency:

~~~text
       Command(operationId)
               |
               v
       Authoritative decision store
          +-- business invariant
          +-- idempotency ledger
          +-- outbox event (nếu cùng transaction được)
               |
               v
        Event publisher (at-least-once có thể xảy ra)
            |            |            |
            v            v            v
       Redis cache   Cassandra view   Neo4j graph
            |            |            |
         dedupe       dedupe        dedupe
~~~

Nếu Redis đang thực sự giữ **state nguồn của một miền** (ví dụ session có thời hạn), cần mô tả rõ hậu quả của việc mất session sau crash/failover. Nếu một lệnh có hậu quả không thể đảo ngược, như thanh toán, cần decision ledger bền và quy trình **reconciliation** với provider.

### 15.1. Saga không biến lỗi mơ hồ thành lỗi chắc chắn

Saga/compensation có thể giúp phối hợp những bước độc lập, nhưng khi `redisStock.decrement` timeout không thể biết đã áp dụng chưa, bước bù cũng có thể gây sai nếu gửi vô điều kiện. Mỗi bước phải có **operation ID/attempt ID, trạng thái quyết định, idempotent retry và khả năng tra cứu**. Không được đảo chiều một lệnh không rõ kết quả mà không kiểm tra thực tế.

## 16. Bảo mật, giới hạn tải và quan sát Redis concurrent operations

Một hệ thống đúng về concurrency nhưng để người dùng chọn key/script tùy ý vẫn không an toàn. Java adapter cần kiểm soát:

- **Key scope:** xác thực tenant/user và xây key từ định danh đã validate; không nhận key Redis thô từ HTTP body.
- **Input validation:** quantity dương, nằm trong miền số và đúng scale; giới hạn kích thước value, số phần tử, tên field.
- **ACL/TLS:** Redis account chỉ có quyền command/key cần thiết; không cho public API thực thi `FLUSHALL`, `CONFIG SET`, `EVAL` tùy ý.
- **Script deployment:** nội dung script/Function đến từ artifact kiểm soát version, không nội suy input vào Lua source; quản lý rollback và `NOSCRIPT`.
- **Timeout/backpressure:** giới hạn concurrent connections, queue, script CPU time, Redis command timeout và retry budget.
- **Memory policy:** theo dõi `used_memory`, eviction, TTL và chi phí giữ các marker idempotency.
- **Cluster topology:** monitor slot moves, MOVED/ASK, connected replicas, failover events và khả năng cùng slot.
- **Durability:** đo AOF/RDB health, replication lag và khả năng restore khi Redis giữ dữ liệu quan trọng.

### 16.1. Metrics nên thu thập

| Metric gợi ý | Ý nghĩa | Dấu hiệu bất thường |
| --- | --- | --- |
| `redis_write_attempts_total` theo loại command | Có bao nhiêu attempt so với business requests | Retry amplification |
| `redis_cas_conflict_total` | `WATCH` aborted / version mismatch | Hot key hoặc nhiều writer cùng đọc snapshot |
| `redis_lua_outcome_total` theo mã trả về | Applied, duplicate, conflict, insufficient | Thay đổi business mix hoặc lỗi input |
| `redis_indeterminate_writes_total` | Timeout sau write chưa đối soát | Rủi ro ghi trùng và SLA thiếu rõ |
| `redis_dedupe_hit_total` | Duplicate operation đã được nhận diện | Message redelivery hoặc caller retry |
| `redis_script_latency_ms` / p99 | Script/Function có chặn server lâu không | Script loop lớn, hot key |
| `redis_command_latency_ms` theo command | Tốc độ phản hồi thật | Network, I/O hoặc CPU/eviction pressure |
| `redis_cluster_redirects_total` | MOVED/ASK/slot migration | Topology thay đổi liên tục |
| `redis_evicted_keys_total` / expiry | Marker/data có thể biến mất không | Quy trình dedupe/rate-limit bị ảnh hưởng |
| `redis_replica_lag` / persistence errors | Failover có thể mất ghi, restore rủi ro | Dữ liệu đã ACK có thể không sống sót |

Đây là **tên metric khái niệm**, không nhất thiết là tên export nguyên văn của Redis/Lettuce. Ánh xạ sang INFO, client telemetry và monitoring đang dùng; tránh label theo từng `operationId`/key gây cardinality lớn. Ghi operation ID vào trace/log có quyền truy cập phù hợp để đối soát, **không log token, credential hoặc payload nhạy cảm**.

### 16.2. Hot key không được giải bằng retry vô hạn

Giả sử 500 request/giây cùng `WATCH cart:{cart-91}`, đọc mảng item rồi cập nhật:

~~~text
Nhiều request đọc cùng trạng thái n
 -> chỉ một transaction thắng
 -> số lớn transaction aborted
 -> retry đồng loạt lại đọc n+1
 -> contention tăng và latency xấu đi
~~~

Giải pháp tùy invariant: dùng primitive nguyên tử (`HINCRBY`), Lua script ngắn, giảm read-modify-write, giới hạn concurrency theo key, queue serialize commands, hoặc thay data model để tránh một key nhận mọi update. **Backoff có jitter** có ích nhưng không thay thế thiết kế đúng access pattern.

## 17. Kiểm thử concurrency: đếm đúng không đồng nghĩa xử lý lệnh đúng một lần

Unit test cho Java chỉ kiểm tra logic client; để khẳng định `INCRBY`, `WATCH`, `MULTI/EXEC` và Lua xử lý cạnh tranh đúng, cần **Redis server thật trong môi trường test cô lập**. Có thể dùng một Redis container hoặc test server tương ứng với topology sẽ triển khai, cùng phiên bản và memory/ACL policy thích hợp.

### 17.1. Kiểm thử bộ đếm nhiều luồng

Một phép thử cơ bản có **N threads**, mỗi thread tăng M lần, không inject timeout:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class CounterConcurrencyDemo {
    static void run(RedisClient client) throws Exception {
        String key = "test:counter:unique-run-id";
        int threads = 20;
        int operationsPerThread = 100;

        try (StatefulRedisConnection<String, String> setup = client.connect()) {
            setup.sync().set(key, "0");
        }

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        try {
            List<Future<Void>> results = new ArrayList<>();
            for (int t = 0; t < threads; t++) {
                results.add(pool.submit((Callable<Void>) () -> {
                    try (StatefulRedisConnection<String, String> connection =
                             client.connect()) {
                        RedisCommands<String, String> redis = connection.sync();
                        start.await();
                        for (int i = 0; i < operationsPerThread; i++) {
                            redis.incr(key);
                        }
                    }
                    return null;
                }));
            }
            start.countDown();
            for (Future<Void> result : results) {
                result.get(); // Đưa lỗi từ worker thread ra test.
            }
        } finally {
            pool.shutdown();
        }

        try (StatefulRedisConnection<String, String> verify = client.connect()) {
            long actual = Long.parseLong(verify.sync().get(key));
            long expected = (long) threads * operationsPerThread;
            if (actual != expected) {
                throw new AssertionError(
                    "expected=" + expected + ", actual=" + actual);
            }
            verify.sync().del(key);
        }
    }
}
~~~

Test này kỳ vọng đúng **2.000 phép tăng nếu mỗi call đều hoàn tất không lỗi**, và không mô phỏng retry sau mất ACK. Nếu inject timeout/automatic retry, tổng có thể vượt số business operations dù server thực thi từng `INCR` đúng về atomicity.

Trong CI nên dùng **run ID riêng cho test key**, dọn dữ liệu bằng key đã biết thay vì `FLUSHALL`; giới hạn thread/connection để không làm ảnh hưởng Redis khác. Một bài test mở 20 connections chỉ là minh họa, không thay cho benchmark pooling và load thật.

### 17.2. Kiểm thử WATCH conflict

Quy trình thử có điều khiển:

~~~text
1. Seed inventory: available=5, version=7.
2. Client A WATCH key và HGET available=5.
3. Client B HINCRBY available -4 -> available=1.
4. Client A MULTI, queue HINCRBY available -3, EXEC.
5. Kỳ vọng EXEC aborted/wasDiscarded=true.
6. Đọc lại available=1 và đảm bảo A không trừ thêm 3.
~~~

Không chỉ assert `wasDiscarded=true`; còn cần assert **available và version cuối cùng** để bảo đảm không có thay đổi khác ngoài ý muốn. Thử cả case `WATCH` key đã hết hạn trong lúc chờ, transaction queue có command sai kiểu, và lỗi mạng khi `EXEC` được gửi.

### 17.3. Kiểm thử Lua với operation ID trùng

Trạng thái đầu:

~~~redis
HSET inventory:{tenant-a:sku-01} available 8 version 7
~~~

Bảng kỳ vọng:

| Thử nghiệm | Arguments | Mã trả | Trạng thái sau |
| --- | --- | ---: | --- |
| Đặt chỗ lần đầu | `version=7, qty=3, op=A` | `1` | available=5, version=8, marker A=3 |
| Gửi lại đúng request A | `version=7, qty=3, op=A` | `2` | Không đổi |
| Gửi lại A nhưng qty khác | `version=7, qty=4, op=A` | `-3` | Không đổi |
| Request B với version cũ | `version=7, qty=1, op=B` | `0` | Không đổi |
| Request B với version mới | `version=8, qty=6, op=B` | `-2` | Không đổi |
| Request B hợp lệ | `version=8, qty=2, op=B` | `1` | available=3, version=9 |
| Input qty âm/zero | `qty=0 hoặc -1` | `-4` | Không đổi |
| Khóa stock không tồn tại | `op=C` trên key thiếu | `-1` | Không tạo stock âm |

Cần kiểm tra cả trường hợp dữ liệu Hash có `available="abc"`, version quá lớn, marker trùng và nhiều request khác op cùng cạnh tranh. **Không viết test chỉ xem code trả `1` mà bỏ kiểm tra state cuối**.

### 17.4. Kiểm thử timeout sau khi server đã áp dụng

Một phép thử tích hợp cần cố ý chặn **response** sau khi Redis đã thực hiện `INCRBY`/Lua; nếu chỉ đóng client trước khi request rời máy, bạn chưa tái tạo được trường hợp mơ hồ.

~~~text
1. Java gửi EVAL reserve-inventory.lua(op=A, qty=3).
2. Redis thực thi script; response bị chặn.
3. Java nhận timeout -> ghi trạng thái Indeterminate(op=A).
4. Client retry CÙNG op=A.
5. Nếu marker còn, script trả 2, tồn kho không giảm lần nữa.
6. Lặp lại với failover sang replica chưa nhận write:
   không được giả định marker chắc chắn còn; kiểm chứng failure model.
~~~

Với thử nghiệm này nên ghi **mọi operation ID đã gửi, response quan sát, state trên Redis sau sự cố, tổng tồn kho**. Không khẳng định “exactly once under all failures” khi thử chỉ chạy trên một Redis instance, không có AOF hoặc không có Redis Cluster/Sentinel failover.

## 18. Bảng quyết định: phương án nào phù hợp từng bài toán Java?

| Bài toán | Bảo đảm cần | Cách tiếp cận đề xuất | Điều cần bổ sung |
| --- | --- | --- | --- |
| Đếm page views gần đúng | Atomic increment cho từng request | `INCR`/`INCRBY` | TTL/retention, chấp nhận sai số do retry |
| Đếm event **đúng một lần theo ID** | Dedupe + tăng | Lua/Function ghi marker và counter trong cùng ranh giới | Retention marker, durability/failover; có thể cần event log nguồn |
| Tạo session có TTL | Chỉ tạo nếu chưa tồn tại | `SET NX EX` | Auth, TTL, logout/revocation, persistence hợp đồng |
| Chỉnh Cart có version | Không ghi đè cập nhật đồng thời | `WATCH`/`MULTI/EXEC` hoặc Lua CAS | Đọc lại rule, bounded retry, item identity |
| Trừ tồn một SKU nếu đủ | Không âm + idempotency | Lua/Function trên một SKU hoặc nguồn khác với conditional write | Durability, marker scope và stock ownership |
| Nhiều SKU nằm ở nhiều slots | Quyết định toàn đơn nhất quán | Thiết kế nguồn quyết định/saga/outbox phù hợp | Không có transaction Redis Cluster cross-slot tự động |
| Giữ lock xử lý job | Lease ngắn, owner token | `SET NX PX` + compare-delete Lua | Fencing ở nguồn, renewal, crash/failover |
| Queue có worker crash | Không mất/double-process công việc nghiệp vụ | Queue pattern với ack/visibility/consumer recovery | Idempotent consumer, retry, redelivery và persistence |
| Rate limit cửa sổ cố định | Counter+TTL đúng ranh giới | Lua script trên key cửa sổ | Clock, burst ranh giới, quota policy |
| Ghi cùng MongoDB/Redis/Neo4j | Kết quả toàn workflow có thể phục hồi | Authoritative store + event/outbox + idempotent consumers | RPO/RTO, reconciliation và failure drill |

### 18.1. Đánh đổi giữa đơn giản, chính xác và throughput

Không phải mọi workload cần Lua:

- `INCR` là lựa chọn dễ hiểu và phù hợp khi chỉ cần một phép tăng nguyên tử trên counter.
- `SET NX EX` cho case “tạo nếu chưa có với TTL” đơn giản hơn tự thiết kế `WATCH`.
- `WATCH` dễ dùng cho logic ứng dụng cần đọc state rồi quyết định, nhưng contention cao có thể khiến nhiều transaction abort.
- Lua/Function giảm round trips và cho logic atomically check-and-update, nhưng tốn chi phí vận hành script, kiểm soát version, testing và có thể chặn server lâu khi code phức tạp.
- Khi invariant liên quan nhiều service/slot/region, **đưa thêm logic vào một Lua script không xóa giới hạn transaction phân tán**.

Chỉ chọn cách phức tạp hơn nếu có **một yêu cầu về tính đúng đắn, latency hoặc khả năng phục hồi** mà primitive đơn giản không đáp ứng.

## 19. Bài tập: API giữ chỗ tồn kho đồng thời

Thiết kế dịch vụ Java có endpoint:

~~~text
POST /inventory/{sku}/reservations
Header: Idempotency-Key: <UUID>
Body: { "quantity": 3 }
~~~

Redis lưu `inventory:{tenant:sku}` với `available` và `version`. Một `Order Service` khác dùng MongoDB làm nguồn quyết định đơn hàng. Sự kiện đơn được đồng bộ sang Cassandra (lịch sử) và Neo4j (liên kết khách–đơn).

**Yêu cầu:**

1. **Viết invariant:** `available >= 0`; cùng `operationId`/payload chỉ được áp dụng một lần; version chỉ tăng khi có quyết định mới. Xác định nơi nào là nguồn dữ liệu có thẩm quyền của tồn kho.
2. So sánh `GET → SET`, `HINCRBY`, `WATCH/MULTI/EXEC` và Lua về atomicity, chi phí round trips, độ an toàn sau timeout và khả năng retry.
3. Dùng Lettuce `SET NX EX` tạo một marker tạm; thử hai thread gọi đồng thời và giải thích vì sao `null` response khác exception mạng.
4. Viết `WATCH` flow để trừ quantity chỉ khi đủ; bắt `TransactionResult.wasDiscarded()`, giới hạn attempts và kiểm tra từng reply của `EXEC`.
5. Dùng Lua `reserve-inventory.lua` với mã `1/2/0/-1/-2/-3/-4`; kiểm thử operation ID trùng, payload khác và contention với 100 client.
6. Đổi cơ chế lưu marker sang **key riêng**; thiết kế hash tag Redis Cluster để tồn kho và marker cùng slot, rồi đánh giá **TTL/durability** của marker. So sánh với marker lưu trong cùng Hash.
7. Viết một limiter cửa sổ cố định có counter và TTL trong cùng script; giải thích burst ở ranh giới hai cửa sổ.
8. Thiết kế release lock có token; mô phỏng worker A pause quá TTL rồi worker B lấy lock; chỉ ra vì sao **fencing** vẫn cần ở nguồn có thẩm quyền.
9. Chặn ACK sau khi Lua đã thực thi; client phải làm gì nếu gặp timeout? Trình bày đường tra cứu theo operation ID, và trường hợp Redis failover mất marker.
10. Lập **retry budget, deadline, backoff jitter** cho endpoint; đo số attempts thực tế ở driver, service và gateway để tránh amplification.
11. Gây lỗi `WRONGTYPE` ở một queued command trong `EXEC`, quan sát những queued commands khác và chứng minh **không có rollback**.
12. Thử multi-key script có hai key khác slot trong Redis Cluster, đề xuất cải tiến key model hoặc saga/source-of-truth khi không thể co-locate.
13. Đo p95/p99 latency, tỷ lệ WATCH abort, `EVAL` duration, duplicate requests và throughput hữu ích; so sánh 3 cách: WATCH, Lua và tuần tự hóa per-key.
14. Xác định khi nào Redis chỉ là cache/projection của MongoDB, và khi nào dùng Redis làm nguồn tồn kho cần thêm bảo đảm durability/restore/failover.

Một lời giải có chất lượng phải nêu được **tại sao hai client không thể phá invariant trong lúc ghi**, **tại sao retry cùng một lệnh không nhân tác động**, **phải làm gì khi kết quả write chưa rõ** và **phạm vi sự cố mà giải pháp thực sự bảo vệ được**.

## 20. Nguyên tắc cần ghi nhớ

**Một Redis command nguyên tử không biến một workflow Java thành exactly-once.** Khi chỉ tăng counter, hãy dùng `INCR`/`HINCRBY`; khi tạo key nếu chưa có cùng TTL, dùng `SET NX EX`; khi cần so sánh dữ liệu trước khi cập nhật, dùng `WATCH`/`MULTI/EXEC` hoặc Lua/Function với điều kiện phù hợp.

Phải phân biệt **WATCH abort** với một **queued command lỗi khi EXEC chạy**: cái trước không áp dụng transaction, cái sau có thể để lại các thay đổi từ những lệnh khác vì Redis không tự rollback. Lua có thể gộp kiểm tra–cập nhật để tránh khoảng race giữa Java round trips nhưng cũng **không rollback runtime errors**, cần giới hạn thời gian script và thiết kế chặt chẽ các key/arguments.

Với nhiều request đồng thời, hãy kiểm tra **version, identity, quantity, TTL và idempotency key** ngay tại nơi lưu dữ liệu; không dựa vào một `synchronized` cục bộ trên JVM. Với Redis Cluster, các key cần thao tác nguyên tử thường phải **cùng hash slot**; nếu invariant trải trên nhiều slots hay nhiều kho, cần một nguồn quyết định và workflow phân tán có thể phục hồi.

Cuối cùng, **ACK của Redis, persistence AOF/RDB, replication và end-to-end business durability là các bảo đảm khác nhau**. Timeout sau write có thể là `Indeterminate`, và retry mù quáng `INCRBY` có thể làm sai tồn kho dù lệnh tự nó nguyên tử. Cần giới hạn attempts, deadline, kiểm thử failover, theo dõi metrics và đối soát quyết định theo operation ID.

### Tài liệu kỹ thuật để đối chiếu theo phiên bản

- [Redis — Transactions, WATCH/MULTI/EXEC và lỗi trong transaction](https://redis.io/docs/latest/develop/using-commands/transactions/).
- [Redis — SET command (NX, XX, EX/PX, KEEPTTL)](https://redis.io/docs/latest/commands/set/).
- [Redis — INCR, INCRBY và bộ đếm](https://redis.io/docs/latest/commands/incr/).
- [Redis — Lua scripting và tính nguyên tử](https://redis.io/docs/latest/develop/interact/programmability/eval-intro/).
- [Redis — Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/).
- [Redis — Redis Cluster và multi-key/hash slots](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/).
- [Redis — Persistence và giới hạn failover](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [Lettuce — Transactions/Multi](https://redis.github.io/lettuce/user-guide/transactions-multi/).
- [Lettuce — Lua Scripting](https://redis.github.io/lettuce/user-guide/lua-scripting/).

**Chọn thao tác Java–Redis đúng là chọn ranh giới quyết định có thể chứng minh được:** key nào có thẩm quyền, điều kiện nào được kiểm tra cùng lần ghi, dữ liệu nào được phép mất, lệnh nào có thể replay và tình huống nào bắt buộc phải đối soát thay vì thử lại.
