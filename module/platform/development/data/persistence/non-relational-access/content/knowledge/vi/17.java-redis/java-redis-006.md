# MULTI, EXEC, WATCH và giới hạn về cơ chế hoàn tác

Một ứng dụng Java đọc số ghế còn trống trong Redis, thấy `1`, sau đó ghi lại `0` để giữ ghế. Nếu hai request cùng đọc trước khi bất kỳ request nào ghi, cả hai có thể đều báo đặt chỗ thành công. Redis thực hiện `GET` và `SET` nguyên tử **theo từng lệnh**, nhưng chuỗi đọc–kiểm tra–ghi của ứng dụng **không nguyên tử**. `MULTI`, `EXEC` và `WATCH` giải quyết một phần bài toán này; tuy vậy, Redis transaction **không rollback tất cả các ghi nếu một lệnh lỗi lúc thực thi**.

Bài học thuộc chương **Java và Redis**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách ứng dụng Java truy cập NoSQL dạng document, key–value, wide-column và graph với MongoDB, Redis, Cassandra và Neo4j, đồng thời lựa chọn driver, truy vấn, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Nội dung tập trung vào **giao thức Redis `MULTI/EXEC/WATCH` khi lập trình Java**, giới hạn rollback và cách tạo ra kết quả có thể kiểm chứng khi client gặp xung đột, timeout hoặc failover.

Sau bài học, người học có thể:

- Phân biệt tính nguyên tử của một lệnh, thực thi một nhóm lệnh không bị xen kẽ và khả năng **rollback**.
- Mô tả vòng đời `WATCH → đọc → MULTI → xếp lệnh → EXEC`, cùng `UNWATCH` và `DISCARD`.
- Giải thích tại sao lỗi khi xếp lệnh khác lỗi xảy ra khi `EXEC` đã bắt đầu chạy; đọc phản hồi từng command.
- Dùng Java Lettuce và Spring Data Redis để giữ cùng connection trong một giao thức optimistic concurrency.
- Thiết kế retry có ngân sách, idempotency, ranh giới Redis Cluster, xử lý outcome không xác định và kiểm thử cạnh tranh có oracle.
- Chọn cơ chế phù hợp khi dữ liệu nguồn quan trọng còn nằm ở MongoDB, Cassandra hoặc Neo4j.

## 1. Ba thuộc tính không nên gọi chung là “transaction”

| Thuộc tính | Redis có thể cung cấp thế nào? | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Atomicity một command** | `INCR`, `SET NX`, `HINCRBY`, v.v. thực thi thành một thao tác theo semantics Redis | Hai command từ Java không tự thành một thao tác |
| **Không bị xen lệnh lúc EXEC** | `MULTI/EXEC` chạy các command được xếp hàng liên tiếp, không có command client khác chen giữa khi `EXEC` đang thực thi | Không rollback mọi command thành công nếu command khác lỗi runtime |
| **Optimistic concurrency** | `WATCH` khiến `EXEC` hủy transaction khi watched key đã thay đổi theo quy tắc Redis | Không khóa độc quyền key và không bảo đảm retry sẽ thành công |
| **Durability qua sự cố** | Phụ thuộc persistence, replication, `WAIT` và topology | Một `EXEC` trả thành công không đồng nghĩa mọi replica/backup đã ghi bền |
| **Tác dụng nghiệp vụ đúng một lần** | Cần operation ID, marker/ledger, uniqueness và đối soát | `EXEC` nguyên tử không làm lần retry sau timeout thành idempotent |
| **Atomicity xuyên kho** | Không thuộc phạm vi Redis transaction | MongoDB, Cassandra, Neo4j và HTTP payment không commit chung qua `MULTI` |

Ví dụ quan sát hai client:

```text
Giá trị ban đầu: inventory:seat:S-42 = "1"

Client A                         Redis                      Client B
   |-- GET seat ----------------->|                           |
   |<------------------------ "1" |                           |
   |                              |<---------------- GET seat --|
   |                              | "1" --------------------->|
   |-- SET seat 0 --------------->|                           |
   |<----------------------- OK   |                           |
   |                              |<---------------- SET seat 0|
   |                              | OK ---------------------->|
   |                              |                           |
   +-- A báo thành công           +-- seat = 0                +-- B báo thành công
```

Giá trị cuối không âm nhưng invariant **“chỉ một khách được giữ ghế”** đã bị phá vỡ. Lỗi nằm trong cách Java ghép lệnh, không phải ở tính nguyên tử của bản thân `GET` hay `SET`.

Trước khi dùng transaction, luôn kiểm tra xem Redis đã có **một lệnh nguyên tử chuyên dụng** hay chưa. Ví dụ tăng một counter dùng `INCR` thay vì `GET` + `SET`; chỉ tạo một key dùng `SET key value NX`; gắn TTL cùng tạo khóa dùng `SET key token NX PX milliseconds`. Đối với logic phức tạp hơn cần đọc rồi tính tại Java, `WATCH` trở nên hữu ích.

## 2. Vòng đời MULTI → QUEUED → EXEC

`MULTI` đặt connection vào trạng thái transaction. Các lệnh tiếp theo thường được **xếp hàng**, không được thực thi ngay; Redis trả `QUEUED`. `EXEC` yêu cầu server thực thi lần lượt các lệnh đã xếp.

```text
MULTI
SET cart:{T-1:O-17}:status CHECKOUT
HSET cart:{T-1:O-17}:meta version 5
EXEC
```

Phản hồi điển hình:

```text
OK
QUEUED
QUEUED
1) OK
2) (integer) 1
```

Trong phạm vi một Redis instance/slot hỗ trợ transaction:

1. Client gửi `MULTI` trên **một connection**.
2. Redis bắt đầu queue các command, chỉ kiểm tra những điều có thể kiểm tra lúc xếp hàng.
3. `EXEC` thực thi tuần tự các command đủ điều kiện.
4. Các client khác không chen được một command giữa các command của nhóm `EXEC`.
5. Server trả **mảng kết quả theo đúng thứ tự lệnh** đã xếp, có thể chứa cả phản hồi lỗi runtime.

Một nguyên tắc cần nhấn mạnh: `MULTI/EXEC` không phải một giao thức có **undo log** như mọi người thường hình dung về transaction quan hệ. Nếu một command lỗi trong `EXEC`, Redis không tự hoàn tác các command khác đã chạy thành công.

### EXEC không biến GET được xếp hàng thành giá trị có thể dùng ngay ở Java

Đoạn giả mã sau sai về mặt thuật toán:

```text
MULTI
GET inventory:seat:S-42
# Java muốn dùng ngay giá trị GET ở đây để tính quyết định
SET inventory:seat:S-42 <giá trị vừa đọc trừ 1>
EXEC
```

`GET` nằm sau `MULTI` chỉ được **queue**; giá trị thực sẽ xuất hiện trong kết quả `EXEC`, khi Java đã phải gửi xong các command. Nếu logic cần **đọc trước rồi quyết định lệnh nào được queue**, hãy dùng `WATCH` và đọc trước `MULTI`, hoặc dùng Lua/Redis Function để làm phép kiểm tra trên server.

### Khi nào không cần WATCH?

Nếu tất cả lệnh đều biết trước và chỉ cần không có client khác quan sát trạng thái xen giữa trong lúc thực thi, `MULTI/EXEC` có thể đủ về mặt isolation của nhóm command. Nhưng điều đó **không** bảo đảm không có lỗi runtime, không giải quyết việc một thay đổi phụ thuộc một lần đọc trước transaction, và không tạo transaction xuyên hai shard.

Ví dụ hai command `SET` trên hai key cùng slot có thể chạy trong một `EXEC`. Nếu một key bị đổi kiểu dẫn đến command thứ hai lỗi, nhóm không tự rollback. Nếu yêu cầu nghiệp vụ là “hoặc cả hai được cập nhật, hoặc không cái nào”, phải thiết kế **tiền điều kiện và giới hạn lỗi** rất cẩn thận; đừng suy ra ACID rollback từ tên “transaction”.

## 3. Hai loại lỗi của MULTI/EXEC: trước EXEC và trong EXEC

### 3.1. Lỗi khi xếp hàng command

Ví dụ cố tình đưa sai số lượng tham số:

```text
MULTI
SET x
SET y 2
EXEC
```

Trên Redis hiện đại, `SET x` thiếu giá trị được phát hiện trong pha queue; transaction được đánh dấu lỗi. `EXEC` sẽ từ chối thực hiện nhóm command đã queue theo cơ chế Redis dành cho queue-time errors (thường là `EXECABORT`). Dòng `SET y 2` đã được queue đúng cú pháp **không tự được thực thi** chỉ vì nó xuất hiện trước `EXEC`.

Đây là **một lý do Redis có thể không chạy cả nhóm**. Nó không phải bằng chứng rằng mọi exception của client sẽ có cùng semantics.

### 3.2. Lỗi khi command đang được EXEC thực thi

Ví dụ:

```text
SET metrics:orders "not-a-number"

MULTI
SET import:batch:1:status RUNNING
INCR metrics:orders
SET import:batch:1:lastError BAD_COUNTER
EXEC
```

`INCR` được queue hợp lệ vì Redis chưa cần đánh giá giá trị key khi xếp hàng. Khi `EXEC` chạy:

- `SET import:batch:1:status RUNNING` có thể thành công.
- `INCR metrics:orders` trả lỗi vì giá trị không phải số nguyên hợp lệ.
- `SET import:batch:1:lastError BAD_COUNTER` vẫn có thể được thực hiện.

**Không có cơ chế rollback mặc định** cho các command `SET` đã thành công. Nếu Java chỉ kiểm tra rằng “`EXEC` đã trả response” mà không phân tích từng phần tử, ứng dụng có thể đánh dấu một batch thành công dù một bước quan trọng bị lỗi.

| Loại lỗi | Thời điểm | Redis làm gì? | Hành động phía Java |
| --- | --- | --- | --- |
| Cú pháp/arity lỗi khi queue | Trước khi thực hiện nhóm `EXEC` | `EXEC` không chạy transaction bị đánh dấu lỗi | Sửa command; không retry nguyên bản vô hạn |
| Watched key bị đổi | Khi kiểm tra điều kiện ở `EXEC` | Hủy nhóm đã queue; không thực thi nhóm này | Đọc lại, tính lại, retry có giới hạn |
| WRONGTYPE/overflow tại execution | Trong một command của `EXEC` | Command lỗi nhưng command khác có thể chạy | Xem từng reply; kiểm tra state cuối và repair |
| Client mất response sau `EXEC` | Sau khi client có thể đã gửi lệnh | Không xác định từ phía client transaction đã chạy chưa | `UNKNOWN`, tra operation ID hoặc nguồn, retry idempotent |
| Redis primary failover | Khi command/transaction đang diễn ra | Phụ thuộc thời điểm và trạng thái replication | Kiểm chứng durability/outcome sau election |

**Cần nhớ:** “không bị xen lệnh” (atomic execution) và “có khả năng hoàn tác tất cả” (rollback on failure) là hai bảo đảm khác nhau.

## 4. DISCARD, UNWATCH và giới hạn của việc “hủy”

Redis có ba command dễ nhầm chức năng:

| Command | Khi nào dùng | Làm được gì | Không làm được gì |
| --- | --- | --- | --- |
| `DISCARD` | Sau `MULTI`, trước `EXEC` | Bỏ các command đã queue và kết thúc transaction đang mở | Hoàn tác một `EXEC` đã chạy |
| `UNWATCH` | Sau khi `WATCH` nhưng không muốn tiếp tục giao thức optimistic | Hủy theo dõi key trên connection | Hoàn tác write đã thực hiện |
| `EXEC` | Sau khi xếp hàng lệnh | Thử thực thi nhóm, kiểm tra WATCH nếu có; kết thúc transaction | Bảo đảm toàn bộ runtime error được rollback |

Ví dụ:

```text
MULTI
SET order:O-17:status PAID
DISCARD
GET order:O-17:status
```

`SET` trước `DISCARD` mới chỉ được queue, vì vậy nó không có hiệu lực. Trái lại:

```text
MULTI
SET order:O-17:status PAID
EXEC
DISCARD
```

`DISCARD` sau `EXEC` không phải “undo”. Transaction đã kết thúc; lệnh `DISCARD` ở đó sẽ không đảo ngược `SET`.

**Quản lý connection:** Các trạng thái `WATCH`/`MULTI` gắn với connection. Nếu Java bắt exception rồi đưa một connection còn đang trong trạng thái transaction về pool và connection đó được tái sử dụng, request sau có thể chịu tác động không mong muốn. Code phải đảm bảo connection được reset hoặc đóng/hủy khi chưa biết trạng thái, chứ không dùng lại tùy tiện.

## 5. WATCH: optimistic locking thay vì giữ khóa độc quyền

`WATCH` theo dõi một hoặc nhiều key từ lúc gọi đến khi `EXEC`/`UNWATCH`/connection lifecycle kết thúc theo semantics Redis. Nếu key đã thay đổi trong khoảng được quan sát, `EXEC` sẽ **hủy transaction**, thay vì áp dụng nhóm lệnh dựa trên dữ liệu cũ.

Giao thức đúng:

```text
WATCH key1 key2
GET key1
GET key2
  ... Java kiểm tra điều kiện và tính dữ liệu mới ...
MULTI
SET key1 newValue
SET key2 newValue
EXEC
  -> Kết quả nhóm đã chạy, hoặc transaction bị hủy vì xung đột
```

### Timeline hai client

Giả sử `inventory:SKU-A = 1`.

```text
Client A                               Redis                       Client B
WATCH inventory ---------------------->|
GET inventory ------------------------->|  -> "1"
                                       |<------ WATCH inventory ----
                                       |<------ GET inventory ------
                                       |"1" ----------------------->
MULTI --------------------------------->|
SET inventory 0 ----------------------->| (QUEUED)
EXEC ---------------------------------->|
  (SET 0 thành công) <------------------|
                                       |<------ MULTI --------------
                                       |<------ SET inventory 0 ----
                                       |<------ EXEC ---------------
                                       |(WATCH conflict: abort) ---->
```

A được phép giữ ghế; B **không được báo thành công** chỉ vì `SET` của B từng được Redis trả `QUEUED`. B phải phân biệt aborted transaction với successful `EXEC`, rồi đọc lại: nếu hết ghế, trả `OUT_OF_STOCK`; nếu còn, có thể thử giao thức mới.

### WATCH không khóa key

Khác một mutex, `WATCH` không ngăn các client khác ghi. Các client vẫn có thể làm thay đổi key, khiến transaction hiện tại bị hủy. Do đó:

- Phù hợp mô hình **optimistic concurrency** khi xung đột không quá cao.
- Không nên retry vô hạn nếu key liên tục bị thay đổi.
- Phải đọc lại và tính lại sau conflict, không queue lại một giá trị mới tính từ snapshot cũ.
- Nếu giá trị phụ thuộc **hai key**, cả hai key cần nằm trong tập theo dõi hoặc được thiết kế lại thành một aggregate/command có bảo đảm phù hợp.
- Kiểm tra quy tắc Redis version: từ Redis 6.0.9, những thay đổi do expiration của key đang WATCH có thể làm transaction abort; không giả định mọi phiên bản xử lý expiration giống nhau.

WATCH liên quan đến **thay đổi trạng thái của key**, không phải một transaction snapshot lâu dài hay khóa xuyên các kho khác. Trước khi `MULTI`, những `GET` vẫn là các lệnh đọc riêng; nếu key bị thay đổi giữa các lần đọc, `EXEC` sẽ bảo vệ bằng cách abort khi thông tin watch cho thấy xung đột, không khiến các lần đọc được “chạy lại” tự động.

## 6. Java Lettuce: giữ một connection cho WATCH → MULTI → EXEC

Lettuce cung cấp API đồng bộ, bất đồng bộ và reactive. Ví dụ sau minh họa một lần optimistic update trên **một key số nguyên**. Đầu vào đã được xác thực, key thuộc namespace thử nghiệm và connection chỉ được dùng bởi một luồng trong giao thức này.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisConnectionException;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class LettuceOptimisticIncrement {

    public enum Result { APPLIED, ABSENT, RETRY_CONFLICT }

    public static Result incrementExisting(RedisClient client, String key) {
        boolean execMayHaveBeenSent = false;

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // WATCH, GET, MULTI và EXEC phải dùng cùng connection.
            redis.watch(key);
            String raw = redis.get(key);

            if (raw == null) {
                redis.unwatch();
                return Result.ABSENT;
            }

            final long current;
            try {
                current = Long.parseLong(raw);
            } catch (NumberFormatException invalidStoredData) {
                redis.unwatch();
                throw new IllegalStateException("Non-numeric counter value",
                    invalidStoredData);
            }

            final long next = Math.addExact(current, 1L);
            redis.multi();
            redis.set(key, Long.toString(next)); // QUEUED, chưa ghi.

            execMayHaveBeenSent = true;
            TransactionResult tx = redis.exec();

            if (tx == null || tx.wasDiscarded()) {
                // Chỉ trả xung đột khi response xác nhận WATCH-abort.
                return Result.RETRY_CONFLICT;
            }

            // Đọc kết quả lệnh SET; EXEC response có thể gồm error replies.
            Object setReply = tx.get(0);
            if (!"OK".equals(setReply)) {
                throw new IllegalStateException(
                    "EXEC did not confirm SET as OK");
            }
            return Result.APPLIED;
        } catch (RedisCommandTimeoutException | RedisConnectionException ex) {
            if (execMayHaveBeenSent) {
                // EXEC có thể đã chạy: không giả định transaction bị abort.
                throw new UnknownRedisWriteOutcome(key, ex);
            }
            // Có thể retry lại từ đầu theo deadline sau khi phân loại lỗi.
            throw ex;
        }
    }

    public static final class UnknownRedisWriteOutcome
            extends RuntimeException {
        public UnknownRedisWriteOutcome(String key, Throwable cause) {
            super("Unknown outcome for Redis key: " + key, cause);
        }
    }
}
```

**Điều mã trên chứng minh được trong một lần gọi thành công:** Redis đã phản hồi rằng nhóm transaction chứa `SET` được thực hiện mà không có WATCH conflict. Nó **không** chứng minh giá trị còn sống qua mọi failover, không biến tăng counter thành exactly-once nếu caller retry sau timeout, và không bảo vệ tác dụng phụ ngoài Redis. Ví dụ ném key trong message chỉ để minh họa; production phải loại bỏ hoặc làm sạch key nếu key có dữ liệu nhạy cảm.

### Những chi tiết quan trọng của Lettuce

1. **Một connection logic cho toàn chuỗi.** Đừng dùng một pool mà mỗi lệnh `WATCH`, `GET`, `MULTI`, `EXEC` có thể chọn connection ngẫu nhiên.
2. **Không chia sẻ connection đang MULTI với request khác.** Lettuce connection thường có thể được dùng đồng thời trong các tình huống thông thường, nhưng trạng thái `WATCH/MULTI` là **theo connection**, nên phải cách ly phiên giao thức.
3. **`QUEUED` không phải thành công nghiệp vụ.** Chỉ công nhận thành công khi `EXEC` trả bằng chứng phù hợp và state đáp ứng invariant.
4. **Kiểm tra runtime replies.** Một transaction có nhiều lệnh có thể có cả reply thành công và lỗi.
5. **Bảo vệ nhánh unknown.** Nếu client timeout sau lúc có thể gửi `EXEC`, không gọi `incrementExisting` lại chỉ vì exception, trừ khi đã thiết kế idempotency hoặc đối soát.
6. **Tránh overflow.** `Math.addExact` giúp không ghi giá trị sai khi `long` vượt giới hạn; Redis `INCR` nguyên tử thường thích hợp hơn ví dụ này nếu chỉ cần cộng một đơn vị.

### Có cần tự viết WATCH để tăng bộ đếm?

Không, nếu chỉ cần tăng một counter, `INCR` là lựa chọn đơn giản hơn về concurrent update:

```java
long updated = redis.incr("views:T-1:home");
```

`INCR` giải quyết lost update cho **mỗi lần thực thi**, nhưng một lần retry sau response loss vẫn có thể tăng hai lần. WATCH thích hợp khi Java phải đọc, kiểm tra điều kiện phức tạp và chỉ ghi nếu các key liên quan chưa bị thay đổi.

## 7. WATCH nhiều key: giữ chỗ và ghi marker có điều kiện

Giả sử cần giữ một ghế và lưu marker theo `operationId`:

```text
stock:{T-1:S-42}:remaining        -> "1"
stock:{T-1:S-42}:op:reserve-701   -> (key không tồn tại)
```

Hai key có hash tag `{T-1:S-42}` để cùng hash slot nếu production dùng Redis Cluster. Luồng khái niệm:

```text
WATCH stockKey markerKey
GET markerKey
GET stockKey

IF markerKey tồn tại:
    UNWATCH
    kiểm tra marker thuộc cùng request/payload
    -> ALREADY_APPLIED hoặc IDEMPOTENCY_CONFLICT

IF stockKey không phải số nguyên hợp lệ:
    UNWATCH
    -> INVALID_STORED_DATA

IF stockKey <= 0:
    UNWATCH
    -> SOLD_OUT

MULTI
DECR stockKey
SET markerKey payloadHash
PEXPIRE markerKey retentionMs
EXEC

IF EXEC bị WATCH-abort:
    -> RETRY_CONFLICT; đọc lại từ đầu
ELSE:
    -> kiểm tra cả ba reply, rồi xác nhận trạng thái
```

Các kiểm tra trước `MULTI` giúp hạn chế command lỗi runtime, trong khi `WATCH` phát hiện các thay đổi của key sau lúc đọc. **Tuy nhiên, không có rollback runtime error**: nếu `DECR` gặp lỗi nhưng `SET marker` vẫn chạy, có thể lưu marker trong khi stock chưa giảm. Vì vậy, ngoài kiểm tra kiểu dữ liệu trước khi queue, adapter phải có cách **kiểm tra từng reply**, repair/đối soát và định nghĩa ai được quyền ghi vào namespace của các key đó.

Ví dụ cũng có những giới hạn khác:

- Marker có TTL; sau khi hết hạn, request cũ replay có thể được coi như một request mới. Retention phải phù hợp cửa sổ retry/replay.
- Nếu primary failover làm mất một số write, marker và stock có thể không còn theo trạng thái mà client đã xác nhận.
- Khi thao tác giữ chỗ cuối cùng phải ghi vào MongoDB/nguồn khác, Redis transaction không atomically giữ chỗ tại hệ đó.
- Nếu payload hash của cùng `operationId` khác trước, phải trả **idempotency conflict**, không tự coi là thành công.
- Nếu `EXEC` mất response, không thể chắc chắn marker đã được tạo hay chưa; trước khi retry phải đối soát theo marker/nguồn.

Đối với invariant tài chính hoặc bán vé có yêu cầu bền chặt, Redis có thể là bước tối ưu tạm thời, còn nguồn ghi cuối nên dùng uniqueness/conditional update/transaction của database có thẩm quyền và **fencing/version** để loại worker đã hết hạn lease.

## 8. Spring Data Redis: SessionCallback và quản lý connection

Trong Spring Data Redis, `RedisTemplate` hoặc `StringRedisTemplate` là abstraction thuận tiện. Vì `WATCH`, `MULTI`, `EXEC` phụ thuộc **cùng connection**, nên nên dùng `SessionCallback` để các thao tác trong callback chạy với connection được ràng buộc thích hợp.

Ví dụ với `StringRedisTemplate`:

```java
import java.util.List;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.RedisOperations;
import org.springframework.data.redis.core.SessionCallback;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class SpringRedisCompareAndSet {
    private final StringRedisTemplate template;

    public SpringRedisCompareAndSet(StringRedisTemplate template) {
        this.template = template;
    }

    public enum Outcome { APPLIED, CONFLICT, ABSENT }

    @SuppressWarnings({"rawtypes", "unchecked"})
    public Outcome updateIfUnchanged(String key, String expected, String next) {
        return template.execute(new SessionCallback<Outcome>() {
            @Override
            public Outcome execute(RedisOperations operations)
                    throws DataAccessException {
                operations.watch(key);
                Object current = operations.opsForValue().get(key);

                if (current == null) {
                    operations.unwatch();
                    return Outcome.ABSENT;
                }

                if (!expected.equals(current)) {
                    operations.unwatch();
                    return Outcome.CONFLICT;
                }

                operations.multi();
                operations.opsForValue().set(key, next); // Queued.
                List<Object> replies = operations.exec();

                // Một SET thành công trả "OK"; danh sách rỗng/null khi
                // EXEC bị WATCH-abort tùy phiên bản adapter.
                if (replies == null || replies.isEmpty()) {
                    return Outcome.CONFLICT;
                }
                if (!"OK".equals(replies.get(0))) {
                    throw new IllegalStateException(
                        "Unexpected EXEC reply for SET");
                }
                return Outcome.APPLIED;
            }
        });
    }
}
```

Mẫu này minh họa ranh giới SessionCallback, không tự bảo đảm response timeout đã rollback. Nếu Redis driver throw sau khi gửi `EXEC`, ứng dụng phải giữ kênh **unknown write outcome** thay vì đổi thành `CONFLICT`. Không nên lấy `redisTemplate.opsForValue().get(...)` **bên ngoài callback** rồi bắt đầu WATCH trong callback, vì điều kiện có thể đã thay đổi và việc đọc không còn thuộc cùng protocol.

### Những bẫy Spring thường gặp

- **Không dùng `@Transactional` của JPA rồi mặc định Redis đã được bao phủ.** Spring transaction manager của MongoDB/JDBC và Redis transaction là các cơ chế khác nhau; không có ACID xuyên hai kho chỉ do annotation.
- **RedisTemplate không tự bật MULTI cho mọi lệnh.** Spring Data Redis có các tùy chọn quản lý transaction support trong bối cảnh Spring; phải kiểm tra chính xác lệnh nào nằm trong connection/transaction.
- **Đọc bên trong MULTI không trả giá trị ngay.** Các command đã queue được giải khi EXEC; tránh lập trình logic if dựa vào kết quả của một `GET` đã queue.
- **Serializer quan trọng.** Khi dùng template không phải `StringRedisTemplate`, serializer cho key/value và cách deserialize transaction result phải đúng hợp đồng; không cast tùy tiện object.
- **Callback và connection lifecycle:** nếu xảy ra lỗi giữa `WATCH`/`MULTI`, việc trả connection về pool phải được quản lý. SessionCallback không giúp undo một nhóm đã EXEC.
- **ReactiveRedisTemplate:** cần composition theo Reactor `Context`/API reactive phù hợp, không giả định mọi flow sử dụng ThreadLocal hoặc connection như imperative.

Nếu dùng connection pool hoặc Spring Data Redis transaction support, hãy test bằng Redis thật rằng `WATCH` và `EXEC` dùng đúng connection logic; một integration test có hai client tranh chấp đáng tin hơn việc chỉ mock `SessionCallback`.

## 9. WATCH hay Lua/Redis Functions: chọn theo vị trí logic

Khi logic được viết **ở Java** và cần nhiều phép đọc/tính toán, `WATCH` giúp optimistic concurrency:

```text
Java: WATCH -> GET -> calculate -> MULTI -> SET -> EXEC
                            ^
                      Có thể mất round-trip,
                      WATCH-abort và retry.
```

Khi logic gọn, có thể chuyển **check–then–act** vào Redis bằng Lua script hoặc Redis Function:

```text
Java: EVAL / FCALL (đọc, kiểm tra và ghi bên trong server)
                            ^
                    Ít round-trip, nhưng phải
                    viết script và quản lý version.
```

Ví dụ script trừ tồn kho nếu còn hàng:

```lua
-- KEYS[1]: stock key
-- ARGV[1]: số lượng cần trừ
local request = tonumber(ARGV[1])
if not request or request < 1 or request % 1 ~= 0 then
  return redis.error_reply("INVALID_QUANTITY")
end

local raw = redis.call("GET", KEYS[1])
if not raw then
  return -1  -- không tìm thấy stock key
end

local stock = tonumber(raw)
if not stock or stock < 0 or stock % 1 ~= 0 then
  return redis.error_reply("INVALID_STOCK_VALUE")
end

if stock < request then
  return 0   -- hết hàng, không thay đổi
end

redis.call("DECRBY", KEYS[1], request)
return 1
```

Trong phạm vi một Redis node/slot, script không để client khác chen vào giữa kiểm tra và cập nhật. Đây có thể là lựa chọn đơn giản hơn WATCH nếu chỉ có một logic kiểm tra đủ ngắn.

**Nhưng Lua không có rollback runtime error tự động**. Nếu script ghi một key, rồi gọi lệnh khác bị lỗi kiểu dữ liệu, ghi trước đó vẫn có thể có hiệu lực. Cần validate trước khi ghi, giới hạn thời gian/chức năng của script và có cơ chế xử lý kết quả không xác định khi response bị mất. Script cũng không bảo đảm durable commit tuyệt đối khi primary thất bại.

### Bảng lựa chọn

| Nhu cầu | Ưu tiên cân nhắc | Lý do |
| --- | --- | --- |
| Tăng một số | `INCR`/`INCRBY` | Lệnh nguyên tử đã có sẵn |
| Tạo key nếu chưa tồn tại | `SET NX` | Kiểm tra và tạo trong một command |
| Nhiều command độc lập, chỉ tối ưu round-trip | Pipeline | Không cần isolation giữa các command |
| Nhóm command có thứ tự và không bị chen | `MULTI/EXEC` | Có atomic execution trên node, không tự rollback |
| Java phải tính toán dựa trên nhiều key | `WATCH + MULTI/EXEC` | Detect conflict, retry trên dữ liệu mới |
| Kiểm tra/ghi có thể thực hiện gọn trên Redis | Lua/Function | Giảm round-trip và cửa sổ đọc–ghi |
| Ghi across shards hoặc MongoDB/Cassandra/Neo4j | Thiết kế transaction tại nguồn + outbox/saga | Redis không có transaction ACID toàn bộ hệ |

## 10. Redis Cluster, replication và durability không thuộc phạm vi rollback

### 10.1. Cluster: WATCH/MULTI không nối hai shard

Redis Cluster phân key theo hash slot. Multi-key operations và transaction cần tuân các giới hạn cluster, thường các key liên quan phải nằm trong **cùng hash slot**.

Ví dụ:

```text
inventory:{T-1:S-42}:remaining
inventory:{T-1:S-42}:reservation:op-701
```

Hai key dùng cùng hash tag `{T-1:S-42}`. Điều này giúp chúng được route tới cùng slot và tạo điều kiện cho WATCH/transaction/script đa key trên deployment hỗ trợ.

Ngược lại:

```text
inventory:seat:S-42
payment:operation:op-701
```

Không có lý do để giả định hai key cùng slot. Một client cluster-aware có thể gặp `CROSSSLOT` hoặc phải thay đổi thiết kế. **Không** kết luận rằng các lệnh `MULTI/EXEC` có thể nguyên tử xuyên shard vì chúng được gửi từ một Redis client Java.

Không gắn toàn bộ key của một tenant lớn vào một hash tag duy nhất chỉ vì muốn hỗ trợ transaction: rất dễ tạo **hot slot**, giảm hiệu quả phân tải cluster. Chọn ranh giới aggregate nhỏ nhất cần nguyên tử và để những luồng không phụ thuộc nằm ở slot khác.

### 10.2. WATCH bị ảnh hưởng bởi failover

Redis replication truyền thống là **bất đồng bộ**. Một transaction `EXEC` thành công trên primary có thể chưa được bản sao được bầu mới nhận đầy đủ trước lúc failover, tùy topology/persistence/sự cố.

Do đó, có hai câu hỏi độc lập:

1. **Concurrency:** giữa `WATCH` và `EXEC`, khi primary còn phục vụ, các thay đổi cạnh tranh có được phát hiện không?
2. **Durability:** sau khi primary đổi, state đã ACK có còn tồn tại không?

Trả lời đúng câu 1 không tự giải quyết câu 2. Đối với reservation/ledger quan trọng, phải chọn hệ thống nguồn có bảo đảm bền hơn hoặc thêm fencing, idempotency và reconciliation.

### 10.3. WAIT không biến EXEC thành consensus

```text
MULTI
SET order:{T-1:O-17}:state PAID
SET order:{T-1:O-17}:version 5
EXEC
WAIT 1 1000
```

`WAIT 1 1000` chờ tối đa thời hạn để một số replica báo đã nhận tiến độ replication của các write trước đó trên connection theo semantics Redis. **Kiểm tra số replica trả về**; nhận `0` không thể coi là đã được một replica xác nhận. Nhưng dù nhận `1`, `WAIT` cũng không bảo đảm consensus/linearizability/durability tuyệt đối qua mọi failover.

Chính sách AOF/RDB, fsync, replica placement, Redis Sentinel/Cluster và thời điểm mất node phải được đưa vào đánh giá độ bền. Không đánh đồng `MULTI/EXEC` với transaction log của một hệ quan hệ có cơ chế rollback/commit đồng thuận ở mọi node.

## 11. Timeout, retry và kết quả EXEC chưa xác định

Một transaction trả về ba kiểu thông tin cần phân biệt:

| Quan sát từ client | Điều có thể suy ra | Cần làm |
| --- | --- | --- |
| `EXEC` trả mảng đầy đủ, không có lỗi và điều kiện đáp ứng | Nhóm đã thực thi trên node theo semantics Redis | Kiểm tra invariant và nhu cầu durability |
| `EXEC` phản hồi bị hủy vì WATCH | Những command xếp hàng trong lần thử **không được thực thi** | Bắt đầu lại từ WATCH/GET với dữ liệu mới, có giới hạn |
| `EXEC` trả mảng có runtime error | Một số command có thể thành công, một số thất bại | Phân tích từng command; đối soát/repair |
| `EXEC`/connection timeout sau khi gửi | Transaction có thể đã chạy nhưng client không biết | Đánh dấu `UNKNOWN`, tra cứu operation ID trước retry |
| Lỗi auth/config trước giao thức | Request chưa thể thực thi hợp lệ theo đường đó | Sửa cấu hình/secret, không retry mù |

### Timeline nguy hiểm

```text
T0  Client A: MULTI
T1  Client A: INCR metrics:paid
T2  Client A: EXEC
T3  Redis đã tăng counter từ 40 lên 41
T4  Mất response EXEC
T5  Client A timeout và retry toàn bộ MULTI/INCR/EXEC
T6  Redis tăng từ 41 lên 42
```

Không có lỗi nguyên tử tại server: chính logic retry đã làm phát sinh **hai lần hiệu lực**. Nếu một `operationId` cần tạo tác dụng một lần, ứng dụng cần khóa/marker idempotency đủ bền, lưu cùng một ranh giới phù hợp và đối soát. Một marker TTL đặt ở Redis chỉ giúp trong cửa sổ marker còn tồn tại và topology giữ đủ dữ liệu; sau expiry hoặc mất replica có thể replay trùng.

### Phân loại kết quả cho use case Java

Một port ứng dụng có thể trả:

```java
public sealed interface ReservationResult
        permits ReservationResult.Applied,
                ReservationResult.AlreadyApplied,
                ReservationResult.Rejected,
                ReservationResult.Unknown {

    record Applied(String operationId) implements ReservationResult {}
    record AlreadyApplied(String operationId) implements ReservationResult {}
    record Rejected(String reasonCode) implements ReservationResult {}
    record Unknown(String operationId) implements ReservationResult {}
}
```

`Rejected` chỉ nên dành cho kết quả đã xác minh như `SOLD_OUT` hoặc `WATCH_CONFLICT` đã xử lý hết retry budget theo hợp đồng. `Unknown` giữ nguyên trạng thái khi thiếu bằng chứng sau timeout/leader failover; client có thể dùng `operationId` để tra cứu thay vì gửi một command không idempotent mới.

**Không chuyển mọi `RedisCommandTimeoutException` thành `Rejected`.** Cũng không gọi lại một lệnh `INCR` chỉ vì `exec()` không trả về dữ liệu; ở pha nào xảy ra lỗi là điều quan trọng.

## 12. Java và Spring: phân biệt Redis transaction với @Transactional ở kho khác

Trong một hệ thống thực tế:

```text
POST /orders/{id}/pay
         |
         v
MongoDB: update Order + outbox (transaction nguồn)
         |
         v
Outbox event with operationId/version
         |
         +--------> Redis: cache/rate counter
         +--------> Cassandra: history projection
         +--------> Neo4j: graph projection
```

Ngay cả khi Spring service có `@Transactional`, cũng không tự có transaction ACID qua MongoDB và Redis. Trong Redis, `MULTI/EXEC` chỉ áp dụng cho những command Redis được xếp vào **đúng connection/slot**. Một Redis transaction thành công không bảo đảm record trong Cassandra hay graph Neo4j đã cập nhật.

Một chiến lược thường phù hợp hơn:

1. **Nguồn chuẩn** ghi trạng thái nghiệp vụ và outbox/operation record trong một ranh giới transaction có bảo đảm thực tế.
2. Publisher chuyển event ra ngoài theo at-least-once delivery; có thể replay sau timeout.
3. Redis consumer dùng event ID/version để tránh tăng counter/ghi cache lặp. Khi Redis mất state, tính lại/đối soát với nguồn.
4. Cassandra/Neo4j consumer cập nhật read model riêng, có watermark và phân biệt stale read với lỗi nguồn.
5. Các API đòi hỏi chính xác lập tức đọc từ nguồn, không xem cache hay counter Redis là sổ kế toán.

Trong các service dùng Redis làm nguồn chính, phải định nghĩa persistence và replication policy thay cho giả định rằng chỉ cần `MULTI` là đủ độ bền. Yêu cầu nghiệp vụ càng nghiêm ngặt thì việc chứng minh trên topology thật càng quan trọng.

## 13. Kiểm thử: làm rõ PASS, FAIL và INCONCLUSIVE

Một bài kiểm thử chỉ gọi `MULTI/EXEC` trong trường hợp bình thường và thấy `OK` **không chứng minh** cơ chế xử lý xung đột, lỗi runtime hoặc mất phản hồi. Cần tạo ra các lịch sử có oracle.

| Kịch bản | Cách tạo thử | Kết quả phải quan sát |
| --- | --- | --- |
| Không có MULTI/WATCH | Hai Java client `GET` cùng một số rồi `SET` | Lost update có thể xảy ra |
| MULTI/EXEC bình thường | Xếp hai `SET` đúng kiểu và `EXEC` | Trả mảng reply đúng thứ tự; không lệnh khác chen khi EXEC chạy |
| Queue-time error | Command sai arity sau `MULTI` | `EXEC` từ chối nhóm; không coi reply `QUEUED` khác là commit |
| Runtime error | `INCR` trên string không phải số cùng một `SET` hợp lệ | `SET` có thể vẫn được áp dụng; không có rollback |
| DISCARD trước EXEC | `MULTI; SET; DISCARD` | SET chưa có hiệu lực |
| WATCH conflict | Hai connection WATCH cùng key, A thay trước B EXEC | B bị abort, không áp dụng lệnh queue |
| WATCH + hai key | Một client sửa key thứ hai trong lúc tính | EXEC abort, không dùng snapshot cũ |
| SessionCallback | Dùng Spring Data Redis trên cùng connection | WATCH thực sự bảo vệ chuỗi đọc–ghi |
| Wrong connection | Cố tình chia WATCH và EXEC trên connection khác | Test phải phát hiện giao thức không được bảo vệ |
| Runtime failure trong Lua | `SET` xong đến lệnh lỗi | Ghi trước lỗi vẫn tồn tại |
| EXEC response loss | Proxy chặn response sau khi request tới Redis | Outcome UNKNOWN; không retry INCR mù |
| Redis Cluster hai slot | Transaction trên key khác slot | Đường đa key bị từ chối hoặc phải đổi thiết kế |
| Redis Cluster cùng hash tag | Hai key cùng slot được dùng hợp lệ | Không suy diễn thành durability cross-shard |
| Replica lag/failover | Mất primary sau khi EXEC ACK | Đánh giá state trên replica mới và giới hạn đã công bố |
| Duplicate operation ID | Phát lại cùng request/event | Idempotency giữ một hiệu lực trong phạm vi cam kết |
| Lease hết hạn | Worker A giữ lock rồi chạy quá TTL, worker B bắt đầu | Fencing/version tại nguồn chặn stale worker |

### Test đồng thời trong Java: WATCH conflict có kiểm soát

Phác thảo integration test:

```text
Seed key inventory:S-42 = "1"
Connection A: WATCH key
Connection B: WATCH key

Connection A: GET key -> "1"
Connection B: GET key -> "1"

Connection A: MULTI; SET key "0"; EXEC -> successful reply
Connection B: MULTI; SET key "0"; EXEC -> WATCH-abort

Assert:
  chỉ A được công nhận APPLIED
  B trả RETRY_CONFLICT, sau retry đọc "0" và trả SOLD_OUT
  Redis key cuối = "0"
```

Để test có tính tái lập, dùng barrier trong harness để cả A và B đều WATCH/GET xong trước khi A EXEC; không phụ thuộc scheduler có tình cờ xếp xen kẽ hay không. Khi dùng hai connection khác nhau, chính sách Redis Cluster/slot phải cho phép đường truy cập tới cùng key.

### Kiểm tra lỗi và khả năng quan sát

Một test fault injection tốt lưu:

- `operationId`/tenant/key đã làm sạch, transaction attempt, các command queue, thời điểm gửi `EXEC`.
- Kết quả `EXEC` theo index và kiểu dữ liệu, `wasDiscarded`/WATCH-abort nếu driver cung cấp.
- Lỗi queue-time, runtime, `CROSSSLOT`, timeout, mất kết nối và pha xảy ra lỗi.
- Thông tin topology (standalone, Sentinel, Cluster), Redis/server/driver version, replication/persistence.
- Trạng thái nguồn, marker/idempotency record và các side effect sau recovery.

Đặt nhãn:

- **PASS:** lịch sử đủ bằng chứng thỏa invariant.
- **FAIL:** có vi phạm xác minh được, ví dụ hai request cùng giữ một ghế hoặc `INC` bị retry làm tăng đôi trái hợp đồng.
- **INCONCLUSIVE:** server có thể đã chạy EXEC nhưng không có log/operation ID/đường đọc đủ tin cậy để kết luận.

Đừng dùng mock Redis để chứng minh concurrent atomicity hoặc failover. Redis đơn node có thể kiểm tra `WATCH` và rollback-runtime-error, còn replication/Cluster cần môi trường test có topology tương ứng. Chỉ gây fault injection trên hệ thử được phép; không kill primary ở cluster production dùng chung.

### Metrics đáng theo dõi

`redis_watch_conflicts_total`, `redis_exec_failures_total{kind=queue|runtime|timeout}`, `redis_unknown_write_outcomes_total`, `redis_transaction_latency_seconds`, `redis_retry_attempts_total`, `redis_replica_lag` và `redis_idempotency_reconciliations_total`. Không đưa key/operation ID/tenant ID có cardinality cao vào metric labels; dùng trace/log có phân quyền và không log Redis URI chứa credential.

## 14. Bài tập: giữ chỗ trong Redis và hoàn tất ở MongoDB

Một nền tảng Java bán vé sử dụng Redis để **giữ chỗ ngắn hạn** và MongoDB làm nguồn chuẩn để ghi booking cuối cùng. Cassandra lưu lịch sử event, Neo4j phục vụ truy vấn quan hệ khách–vé. Một yêu cầu có dạng:

```json
{
  "tenantId": "T-1",
  "seatId": "S-42",
  "expectedVersion": 8,
  "operationId": "reserve-701",
  "customerId": "C-9"
}
```

Redis dùng các key:

```text
reservation:{T-1:S-42}:remaining
reservation:{T-1:S-42}:op:reserve-701
```

**Nhiệm vụ:**

1. Mô tả lịch thực thi khiến hai client cùng thành công khi dùng `GET remaining` rồi `SET remaining-1`.
2. Thiết kế vòng `WATCH` cả hai key, đọc marker/stock, `MULTI`, `DECR` và `SET marker`, `EXEC`; chỉ ra lúc nào phải `UNWATCH` và cách xử lý `wasDiscarded`.
3. Giải thích vì sao `GET` **bên trong** `MULTI` không cung cấp ngay dữ liệu cho Java tính điều kiện.
4. Tạo trường hợp `INCR` lỗi runtime trong một transaction có `SET` trước/sau. Trình bày vì sao không được gọi `DISCARD` để “undo” sau `EXEC`.
5. Viết một phiên bản Java Lettuce hoặc `StringRedisTemplate.execute(SessionCallback)`, đảm bảo cùng connection và đọc phản hồi từng command.
6. Mô tả điều xảy ra nếu Redis `EXEC` đã thành công nhưng response mất. Thiết kế operation ID, marker và chính sách retry/đối soát; nêu giới hạn khi TTL hết hoặc primary failover.
7. Triển khai biến thể Lua trừ tồn kho khi còn hàng, so sánh số round-trip, độ phức tạp và rollback runtime-error với WATCH.
8. Nếu dùng Redis Cluster, chọn hash tag phù hợp để hai key cùng slot nhưng không dồn toàn tenant vào một hot slot.
9. Chỉ ra vì sao giữ chỗ ở Redis chưa đảm bảo booking cuối trong MongoDB, và nơi đặt uniqueness/version/fencing để bảo vệ vé không bị bán hai lần.
10. Viết test cho hai client cùng WATCH, lỗi queue-time, lỗi runtime, DISCARD, response loss, replication lag và sự kiện trùng từ outbox.

**Gợi ý đáp án:**

- Hai client có thể cùng đọc `1` rồi cùng ghi `0`; vì vậy `GET` + `SET` không đủ. WATCH theo dõi các key dùng để quyết định và hủy một transaction nếu key bị thay đổi trước EXEC. Sau abort, client phải đọc lại và tính lại.
- `MULTI/EXEC` bảo vệ các command khỏi bị command client khác chen vào trong lúc thực thi, **không** rollback những command đã chạy khi một command lỗi runtime. `DISCARD` chỉ bỏ queue trước EXEC.
- Lettuce cần một connection dành riêng cho chuỗi WATCH/GET/MULTI/EXEC; Spring Data Redis nên dùng `SessionCallback` hoặc cơ chế connection-bound transaction được cấu hình đúng. Phải phân tích cả null/discard và từng reply, không gọi `QUEUED` là thành công.
- Timeout sau EXEC tạo outcome không xác định; không retry `DECR` mù. Marker `operationId` hữu ích trong cửa sổ giữ marker, nhưng phải có đối soát nguồn khi TTL hết hoặc failover gây mất state.
- Redis không có transaction ACID xuyên MongoDB, Cassandra, Neo4j. MongoDB booking nên có business key duy nhất và kiểm tra phiên bản/fencing để từ chối worker cũ; outbox truyền event idempotent cho các read model.
- Integration test cần cố tình điều khiển thứ tự hai client bằng barrier, xác nhận chỉ một booking nguồn được commit và trình bày rõ các giới hạn Redis persistence/replication.

**Điểm cần nhớ:** `MULTI/EXEC` bảo đảm một nhóm command được thực thi không bị xen kẽ trên phạm vi Redis được hỗ trợ; `WATCH` bảo vệ điều kiện đã đọc bằng optimistic concurrency; `DISCARD` và `UNWATCH` chỉ hủy **queue/theo dõi trước khi commit**, không phải lệnh hoàn tác dữ liệu đã ghi. **Lỗi runtime và timeout sau EXEC có thể để lại thay đổi**, nên Java phải kiểm tra phản hồi, quản lý connection, operation ID, idempotency và đối soát theo yêu cầu nghiệp vụ.

