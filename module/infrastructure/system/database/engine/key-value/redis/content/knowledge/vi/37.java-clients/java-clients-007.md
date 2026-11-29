# Pipeline, giao dịch và thực thi Lua từ Java

Pipeline, transaction và Lua đều có thể làm một thao tác Redis gồm nhiều lệnh gọn hơn ở phía Java, nhưng chúng giải quyết các vấn đề khác nhau. Pipeline giảm số lần ứng dụng phải đợi mạng. Transaction nhóm một tập lệnh để thực thi không bị lệnh của client khác xen vào giữa. Lua đưa logic đọc, kiểm tra và cập nhật tới Redis để thực hiện trong một lần gọi có tính nguyên tử đối với các client khác.

Chọn đúng công cụ đòi hỏi phân biệt hiệu năng, tính nguyên tử, điều kiện cạnh tranh và khả năng xử lý kết quả chưa rõ sau timeout. Bài học sử dụng Jedis và Lettuce để minh họa, đồng thời chỉ rõ giới hạn trên Redis Cluster và ranh giới giữa Redis với hệ thống bên ngoài.

## 1. So sánh trước khi viết code

| Thuộc tính | Pipeline | MULTI/EXEC | Lua |
|---|---|---|---|
| Mục tiêu chính | Giảm thời gian chờ giữa nhiều lệnh | Thực thi một nhóm lệnh không bị xen giữa | Chạy logic phía Redis theo dữ liệu đọc được |
| Client khác có thể xen lệnh giữa các bước không? | Có thể | Không trong phần thực thi EXEC | Không trong lúc script thực thi |
| Dùng kết quả bước trước để quyết định bước sau | Không trong cùng batch đã gửi sẵn | Không bằng logic Java bên trong phần đang queue | Có, bằng logic trong script |
| Kiểm tra cạnh tranh trước khi ghi | Phải thiết kế riêng | Có thể dùng WATCH | Đọc và kiểm tra trong script |
| Rollback các ghi đã chạy khi có lỗi runtime | Không | Không | Không có rollback tổng quát |
| Giảm số lần trao đổi mạng | Có | Tùy cách client gửi và workflow | Thường chỉ một lần gọi cho logic trong script |
| Chạm hệ thống ngoài Redis trong cùng transaction | Không | Không | Không |

Một thao tác có thể kết hợp các kỹ thuật. Chẳng hạn client có thể gom việc gửi các lệnh transaction để giảm chi phí mạng. Nhưng việc tối ưu gửi lệnh không làm thay đổi ngữ nghĩa transaction.

Trước khi chọn ba kỹ thuật này, hãy kiểm tra Redis đã có một lệnh phù hợp chưa. `INCR`, `HINCRBY`, `SET` kèm thời hạn hoặc một lệnh cấu trúc dữ liệu thích hợp thường rõ ràng hơn tự ghép một workflow nhiều bước.

## 2. Pipeline giảm chi phí chờ mạng

Nếu Java gửi một lệnh, đợi phản hồi rồi mới gửi lệnh tiếp theo, thời gian của nhiều lệnh bao gồm nhiều lượt chờ khứ hồi.

Ước lượng lý tưởng cho `n` lệnh:

```text
Tuần tự: n × RTT + tổng thời gian thực thi
Pipeline: khoảng một lượt chờ cho batch + tổng thời gian thực thi
```

Thực tế còn có chi phí truyền payload, bộ đệm, giải mã, lập lịch và tải server. Pipeline không làm các lệnh tự chạy song song trên một Redis node theo số lượng lệnh trong batch.

Ví dụ, một batch 100 lệnh với RTT 2 ms và mỗi lệnh thực thi khoảng 20 micro giây có thể chịu khoảng 200 ms chờ mạng nếu gửi tuần tự. Gom batch có thể giảm đáng kể phần chờ đó. Đây là mô hình giải thích, không phải benchmark cho mọi môi trường.

### 2.1. Pipeline bằng Jedis

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

public void loadProductSummary(JedisPool pool) {
    try (Jedis jedis = pool.getResource();
         Pipeline pipeline = jedis.pipelined()) {

        Response<String> name = pipeline.get("cache:{product:815}:name");
        Response<Long> views = pipeline.incr("stat:{product:815}:views");
        Response<Long> ttl = pipeline.ttl("cache:{product:815}:name");

        pipeline.sync();

        String productName = name.get();
        long currentViews = views.get();
        long remainingSeconds = ttl.get();
        useSummary(productName, currentViews, remainingSeconds);
    }
}
```

`useSummary` đại diện cho logic ứng dụng. Các `Response` giữ kết quả sẽ được đọc sau khi đồng bộ batch. Không dùng giá trị của chúng để xây dựng lệnh kế tiếp trước khi batch đã thực sự được gửi và đọc kết quả.

Connection được mượn trong toàn bộ phạm vi pipeline. Không trả nó về pool rồi mới gọi `sync()` hoặc đọc kết quả ở một tác vụ khác.

Mỗi lệnh vẫn có kết quả riêng. Một lệnh gặp `WRONGTYPE` không có nghĩa các lệnh khác đều chưa chạy. Cần xử lý lỗi theo hợp đồng của client: lỗi dữ liệu của một phản hồi khác với lỗi I/O làm kết quả nhiều lệnh không còn rõ.

### 2.2. Gửi nhiều lệnh bất đồng bộ bằng Lettuce

Với Lettuce, có thể gửi các lệnh trước khi đợi tất cả kết quả:

```java
var async = connection.async();
var name = async.get("cache:{product:815}:name");
var views = async.incr("stat:{product:815}:views");

CompletableFuture.allOf(
        name.toCompletableFuture(),
        views.toCompletableFuture()
).join();

String productName = name.toCompletableFuture().join();
Long currentViews = views.toCompletableFuture().join();
```

Ví dụ cần `java.util.concurrent.CompletableFuture` và connection Lettuce đã được tạo. Các lệnh được gửi mà không chờ từng kết quả, còn cơ chế flush và gộp I/O phụ thuộc cấu hình client. Không suy luận mỗi future là một packet hoặc một connection riêng.

Lettuce có cơ chế điều khiển flush thủ công để gom gửi. Nếu dùng, cần connection riêng cho batch và quy trình flush rõ ràng. Không tắt auto-flush trên connection đang được request khác chia sẻ; lệnh của chúng cũng có thể bị giữ trong bộ đệm. Với API đồng bộ, đợi kết quả trước khi flush có thể khiến ứng dụng tự chờ một lệnh chưa được gửi.

## 3. Pipeline không thay thế tính nguyên tử

Giả sử thao tác mua hàng làm:

```text
GET stock:{sku:815}
Nếu còn hàng thì DECR stock:{sku:815}
```

Pipeline không cho Java đọc kết quả `GET` rồi điều kiện hóa một lệnh đã gửi sẵn trong cùng batch. Ngay cả khi chia thành hai batch, client khác có thể thay đổi stock giữa đọc và ghi.

Tương tự, pipeline hai lệnh:

```redis
SET session:abc value
EXPIRE session:abc 900
```

không phải cam kết rằng không có trạng thái trung gian hoặc không có lỗi giữa hai thay đổi. Khi phù hợp, dùng một lệnh `SET` kèm thời hạn sẽ diễn đạt ý định tốt hơn.

Pipeline thích hợp với nhiều thao tác độc lập hoặc những chuỗi không cần đọc kết quả trung gian để quyết định. Những yêu cầu đọc–kiểm tra–ghi cần WATCH hoặc Lua, hay một lệnh Redis đã bao hàm điều kiện đó.

### 3.1. Giới hạn kích thước batch

Batch lớn giữ nhiều lệnh và kết quả trong bộ nhớ cả phía Java lẫn Redis. Một pipeline rất lớn có thể tăng độ trễ đuôi và làm các workload khác phải cạnh tranh mạng hoặc thời gian xử lý.

Nên giới hạn theo cả số lệnh và tổng số byte. Đo thời gian batch, bộ nhớ, kích thước phản hồi và ảnh hưởng tới request nhỏ. Không chọn kích thước chỉ dựa trên một bài đo có payload rất ngắn.

Nếu kết nối mất giữa batch, một số lệnh có thể đã chạy. Không retry toàn bộ batch có `INCR`, `LPUSH` hoặc tác dụng phụ khác nếu chưa có chính sách chống lặp phù hợp.

## 4. MULTI/EXEC thực thi một tập lệnh đã biết trước

Transaction Redis dùng:

```text
MULTI
các lệnh được queue
EXEC
```

Các lệnh được thực thi trong phần `EXEC` mà không bị lệnh từ client khác xen vào giữa. Tuy nhiên, Redis transaction không phải transaction cơ sở dữ liệu có rollback tổng quát và không cho Java rẽ nhánh dựa trên kết quả từng lệnh đang được queue.

Ví dụ cập nhật metadata của một giỏ hàng cùng thời hạn:

```java
import java.util.List;
import java.util.Map;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.Response;
import redis.clients.jedis.Transaction;

public void openCart(JedisPool pool) {
    String key = "cart:{user:42}";
    try (Jedis jedis = pool.getResource()) {
        Transaction transaction = jedis.multi();
        Response<Long> fieldsAdded = transaction.hset(
                key, Map.of("status", "OPEN", "currency", "VND"));
        Response<Long> expirySet = transaction.expire(key, 900);

        List<Object> results = transaction.exec();
        if (results == null) {
            throw new IllegalStateException("Transaction was not executed");
        }

        long added = fieldsAdded.get();
        long expiryResult = expirySet.get();
        checkCartResults(added, expiryResult);
    }
}
```

`checkCartResults` là phần ứng dụng xác minh kết quả. Một Hash đúng kiểu là tiền điều kiện của ví dụ. Nếu khóa đã có kiểu dữ liệu khác, `HSET` có thể lỗi nhưng `EXPIRE` vẫn có thể thực thi. Vì thế việc có phản hồi `EXEC` không tự chứng minh mọi lệnh đều thành công.

Không đọc `fieldsAdded.get()` để quyết định có queue `EXPIRE` hay không trước `EXEC`. Lúc đó transaction chưa thực thi các lệnh.

## 5. Hai nhóm lỗi transaction cần phân biệt

### 5.1. Lỗi khi queue

Một lệnh không hợp lệ trong lúc queue, chẳng hạn sai số đối số, có thể làm transaction không được thực thi khi `EXEC`. Client cần báo lỗi và cleanup trạng thái đúng cách.

### 5.2. Lỗi khi thực thi

Một lệnh hợp lệ về cú pháp nhưng sai kiểu dữ liệu có thể lỗi lúc `EXEC` thực thi. Các lệnh khác trong transaction vẫn có thể chạy. Redis không tự khôi phục trạng thái về trước transaction.

Ví dụ về mặt ngữ nghĩa:

```redis
SET demo:wrongtype text
MULTI
HSET demo:wrongtype field value
SET demo:other completed
EXEC
```

`HSET` gặp sai kiểu; `SET demo:other` vẫn có thể thành công. Đây là lý do cần kiểm tra kiểu dữ liệu, quyền, điều kiện đầu vào và từng kết quả thay vì dùng một khối catch chung rồi giả định mọi thứ đã rollback.

Với Jedis, cần phân biệt `null` do transaction bị WATCH làm hủy với lỗi ở kết quả một lệnh và lỗi kết nối. Chi tiết cách thư viện bộc lộ ngoại lệ phụ thuộc API, nên đường xử lý phải được kiểm chứng trên phiên bản đã chọn.

## 6. WATCH cho cập nhật có kiểm tra cạnh tranh

`WATCH` dùng để phát hiện khóa đã bị thay đổi sau bước đọc nhưng trước `EXEC`. Nếu điều kiện bị vi phạm, `EXEC` không thực thi tập lệnh đã queue và trả về kết quả hủy tương ứng.

Workflow:

```text
WATCH stockKey
GET stockKey
kiểm tra số lượng trong Java
MULTI
SET stockKey số lượng mới
EXEC
```

Nếu có cạnh tranh, đọc lại và thử lại trong giới hạn. Không dùng lại kết quả cũ để thử ghi lần nữa.

Giả mã Java dưới đây minh họa một lượt thử. Giả định khóa tồn kho dùng String số nguyên, không có TTL và lượng nhập vào đã được kiểm tra:

```java
jedis.watch(stockKey);
String raw = jedis.get(stockKey);
long currentStock = raw == null ? 0 : Long.parseLong(raw);

if (currentStock < quantity) {
    jedis.unwatch();
    return NOT_ENOUGH_STOCK;
}

Transaction transaction = jedis.multi();
Response<String> written = transaction.set(
        stockKey, Long.toString(currentStock - quantity));
List<Object> results = transaction.exec();

if (results == null) {
    return CONFLICT_RETRY_WITH_FRESH_READ;
}
written.get();
return RESERVED;
```

Các giá trị kết quả viết hoa là ký hiệu của tầng ứng dụng. `quantity` phải dương và nằm trong miền dữ liệu được phép. Ví dụ dùng `SET` và giả định khóa không có TTL; nếu TTL là một phần nghiệp vụ, cần giữ hoặc cập nhật nó có chủ đích.

Toàn bộ workflow phải dùng cùng một connection được sở hữu riêng. Không `WATCH` trên connection A, đọc trên B rồi `EXEC` trên C. Cũng không cho request không liên quan chèn lệnh vào trạng thái transaction của connection đó.

### 6.1. Retry và cleanup

Retry cần có số lần hoặc deadline tối đa, có thể thêm backoff với jitter khi cạnh tranh lớn. Nếu liên tục xung đột trên một khóa nóng, Lua hoặc mô hình dữ liệu khác có thể phù hợp hơn.

Khi từ bỏ trước `MULTI`, cần bỏ WATCH. Khi đã vào transaction nhưng chưa thực thi, cần hủy theo giao thức và API của client. Nếu kết nối bị lỗi hoặc trạng thái không rõ, dùng cơ chế loại tài nguyên phù hợp thay vì trả một connection bẩn về pool.

`EXEC` thành công hoặc hủy bởi WATCH giải phóng trạng thái theo dõi tương ứng. Tuy nhiên, đường ngoại lệ ở giữa workflow vẫn cần cleanup được thiết kế rõ; không giả định mọi catch đã làm connection sẵn sàng cho request kế tiếp.

## 7. Lua đưa quyết định tới nơi giữ dữ liệu

Lua hữu ích khi cần đọc một giá trị, kiểm tra điều kiện và cập nhật mà không có lượt trao đổi mạng giữa các bước. Script được thực thi nguyên tử đối với các client khác: lệnh của chúng không xen vào giữa các bước của script.

Một ứng dụng phổ biến là tăng bộ đếm và đặt thời hạn ngay khi tạo cửa sổ đầu tiên:

```text
INCR counter
nếu kết quả là 1 thì đặt TTL
trả count và TTL còn lại
```

Nếu gửi hai lệnh riêng, tiến trình có thể chết sau `INCR` và trước đặt TTL. Lua gom logic này vào phía Redis, đồng thời cho phép kiểm tra đối số trước khi ghi.

Ví dụ script cho một cửa sổ bắt đầu từ lần tăng đầu tiên:

```lua
local ttlMillis = tonumber(ARGV[1])
if ttlMillis == nil
    or ttlMillis < 1
    or ttlMillis > 86400000
    or ttlMillis ~= math.floor(ttlMillis) then
    return redis.error_reply('INVALID_TTL_MILLIS')
end

local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('PEXPIRE', KEYS[1], string.format('%.0f', ttlMillis))
end

local remainingMillis = redis.call('PTTL', KEYS[1])
return { count, remainingMillis }
```

TTL tối đa một ngày ở đây là giới hạn minh họa của hợp đồng script. Các lần tăng sau không gia hạn TTL, nên đây không phải sliding window và cũng không tự căn cửa sổ theo phút trên đồng hồ.

Script giả định khóa là bộ đếm có miền giá trị phù hợp. Nếu khóa sai kiểu hoặc không chứa số nguyên hợp lệ cho `INCR`, lệnh sẽ báo lỗi. Nếu khóa tồn tại từ trước mà không có TTL, điều kiện `count == 1` không tự sửa lịch sử đó; ứng dụng phải có chính sách phát hiện và sửa trạng thái sai.

Kiểm tra đầu vào trước khi ghi giảm lỗi do dữ liệu, nhưng không tạo rollback tổng quát. Nếu một lệnh lỗi sau một ghi đã thực hiện, script không tự hoàn tác mọi thay đổi trước đó.

## 8. Gọi Lua từ Java và giải mã kết quả

Jedis có thể gọi `EVAL` với danh sách key và argument tách riêng:

```java
List<String> keys = List.of("rate:{user:42}:invoice");
List<String> args = List.of("60000");

try (Jedis jedis = pool.getResource()) {
    Object raw = jedis.eval(script, keys, args);
    List<?> values = (List<?>) raw;

    long count = ((Number) values.get(0)).longValue();
    long remainingMillis = ((Number) values.get(1)).longValue();
    applyRatePolicy(count, remainingMillis);
}
```

`script` là nội dung Lua ở trên, `applyRatePolicy` là logic ứng dụng. Trong sản phẩm, cần kiểm tra hình dạng kết quả và ánh xạ lỗi rõ ràng, thay vì để một thay đổi hợp đồng Lua gây `ClassCastException` khó hiểu ở bất kỳ nơi nào.

Lettuce cung cấp API `eval` với kiểu output được chỉ định, chẳng hạn `ScriptOutputType.MULTI` cho kết quả dạng danh sách. Chọn kiểu output theo hợp đồng script, không theo kiểu dữ liệu mà người gọi mong muốn một cách tùy ý.

Một hợp đồng kết quả tốt định nghĩa:

- Mỗi vị trí hoặc trường có ý nghĩa gì.
- Giá trị nào là số nguyên, chuỗi hoặc danh sách.
- Lỗi nghiệp vụ trả mã kết quả hay trả error reply.
- Đơn vị thời gian, miền giá trị và phiên bản hợp đồng.

Không chuyển tùy tiện mọi số nguyên 64 bit sang số Lua để tính toán mà bỏ qua độ chính xác. Các ID lớn nên được giữ như chuỗi khi không cần phép toán. Cũng cần kiểm tra ánh xạ RESP, codec và kiểu Java của client đang dùng.

### 8.1. KEYS và ARGV là hai loại đầu vào khác nhau

Các khóa Redis mà script truy cập phải được khai báo rõ trong phần keys. `ARGV` dành cho dữ liệu như thời hạn, số lượng và mã thao tác, không phải cách che tên khóa khỏi cơ chế định tuyến.

Không ghép một tên khóa ẩn từ payload hoặc đọc một giá trị rồi tùy tiện coi đó là một key mới mà không thiết kế phù hợp với quy tắc script và Cluster. Khai báo khóa rõ ràng giúp điều hướng, kiểm tra slot và hiểu phạm vi tác động.

## 9. EVALSHA và bộ nhớ đệm script

`SCRIPT LOAD` nạp script và trả SHA. Sau đó `EVALSHA` gửi SHA thay vì gửi lại toàn bộ nội dung. Đây là tối ưu truyền và tái sử dụng script, không phải một dạng transaction mạnh hơn `EVAL`.

Với Jedis, một mô hình fallback cho lỗi thiếu script:

```java
try {
    return jedis.evalsha(sha, keys, args);
} catch (JedisNoScriptException missingScript) {
    return jedis.eval(script, keys, args);
}
```

Ví dụ cần import ngoại lệ tương ứng từ Jedis. Chỉ fallback theo lỗi `NOSCRIPT` cụ thể. Không bắt mọi timeout rồi gọi `EVAL` lại, vì script trước có thể đã chạy và một thao tác như `INCR` sẽ bị áp dụng hai lần.

Script cache không phải dữ liệu nghiệp vụ được bảo đảm tồn tại mãi. Restart, failover, thao tác quản trị hoặc cơ chế quản lý cache theo phiên bản có thể làm script không còn trên node cần thực thi.

Trong Cluster, cache gắn với node. Nạp script ở một node không đồng nghĩa mọi node có nó, và sau chuyển slot đích thực thi có thể thay đổi. Dùng cơ chế script của client hỗ trợ topology hoặc thực hiện fallback đúng node.

Nếu `EVALSHA` nằm trong pipeline, lỗi `NOSCRIPT` của một lệnh không cho phép gửi lại toàn bộ pipeline một cách mù quáng: những lệnh khác có thể đã thành công. Cần chọn chiến lược nạp trước, dùng `EVAL` phù hợp hoặc fallback riêng từng thao tác có theo dõi kết quả.

## 10. Giới hạn trên Redis Cluster

Transaction nhiều khóa và script nhiều khóa phải tuân theo điều kiện cùng hash slot của Redis Cluster. Có thể dùng hash tag cho các khóa cùng một đơn vị nghiệp vụ:

```text
stock:{sku:815}
reservation:{sku:815}:order-9001
```

Phần `{sku:815}` làm hai khóa cùng slot. Một script có thể phối hợp chúng trong phạm vi được phép.

Không gom toàn bộ dữ liệu bằng tag `{all}` chỉ để transaction nào cũng chạy được. Khi đó tải tập trung vào một slot và không tận dụng được khả năng phân tán của Cluster.

Pipeline khác với transaction ở điểm này. Một client Cluster có thể hỗ trợ pipeline định tuyến tới nhiều node, nhưng hành vi, thứ tự kết quả và API phụ thuộc thư viện. Không lấy một pipeline standalone trên một `Jedis` rồi suy ra nó tự xử lý mọi key ở nhiều slot.

Pipeline nhiều node cũng không tạo thứ tự toàn cục hay tính nguyên tử xuyên node. Nếu nghiệp vụ thật sự cần cập nhật các thực thể ở nhiều slot, cần đổi mô hình key hoặc thiết kế một quy trình phân tán có khả năng phục hồi và đối soát.

## 11. Timeout và kết quả chưa rõ

Có ba kết quả cần phân biệt:

```text
Đã biết thành công
Đã biết không thực thi hoặc thất bại theo hợp đồng
Chưa rõ kết quả do mất kết nối hoặc timeout
```

Một client timeout sau khi gửi `EXEC` không chứng minh transaction chưa chạy. Một lời gọi Lua timeout cũng không có nghĩa script đã bị hủy. Pipeline mất phản hồi có thể đã áp dụng một phần hoặc toàn bộ các lệnh.

Với thao tác không idempotent như tăng số dư hoặc thêm một công việc, retry cần có ID thao tác và cách nhận ra yêu cầu đã được áp dụng. Có thể thiết kế một script kiểm tra operation ID, cập nhật nghiệp vụ và ghi dấu trong cùng phạm vi Redis, nếu các khóa và miền lỗi được xử lý đúng.

Thời gian giữ dấu chống lặp phải bao phủ cửa sổ retry và replay. Hết TTL của dấu không có nghĩa một yêu cầu cũ sẽ không bao giờ xuất hiện lại.

Bảng sau giúp chọn phản ứng:

| Tình huống | Có thể retry ngay không? |
|---|---|
| WATCH làm EXEC hủy | Có thể thử lại với dữ liệu đọc mới và giới hạn retry |
| NOSCRIPT trả về rõ ràng | Có thể nạp hoặc EVAL cùng script theo chiến lược |
| Lỗi đối số trước khi thực thi | Sửa yêu cầu; retry nguyên trạng thường vô ích |
| WRONGTYPE lúc EXEC hoặc script chạy | Điều tra trạng thái và phần đã có thể thay đổi |
| Timeout sau khi gửi lệnh ghi | Cần idempotency hoặc đối soát trước khi quyết định |
| Pipeline mất kết nối | Theo dõi từng thao tác, không giả định mọi lệnh đều chưa chạy |

## 12. Lua phải ngắn và có giới hạn

Trong lúc script thực thi, các client khác không được xen lệnh vào giữa các bước của nó. Tính chất này hữu ích cho cập nhật nguyên tử nhưng có thể làm tăng độ trễ của toàn node nếu script chạy lâu.

Không đưa vòng lặp không giới hạn, quét toàn bộ dữ liệu hoặc xử lý payload lớn tùy ý vào script phục vụ request. Hạn chế số khóa, số phần tử và số byte đầu vào theo hợp đồng.

Đo thời gian script trong điều kiện dữ liệu xấu nhất có thể xuất hiện hợp lệ, không chỉ trên một khóa nhỏ. Việc có timeout phía Java không tạo cơ chế rollback hay dừng script theo ý caller.

Lua không gọi trực tiếp API HTTP hoặc tham gia transaction của một cơ sở dữ liệu bên ngoài như một phần nguyên tử của Redis. Nếu nghiệp vụ cần Redis và cơ sở dữ liệu cùng thay đổi, phải thiết kế ranh giới bằng outbox, idempotency, workflow bù hoặc một cơ chế thích hợp khác.

## 13. Connection và thread safety của workflow

Pipeline hoặc transaction có trạng thái phải thuộc một phạm vi sử dụng rõ ràng. Với JedisPool, mượn connection cho toàn bộ workflow rồi trả sau khi đã hoàn tất gửi, đọc kết quả và cleanup.

Với Lettuce, việc connection hỗ trợ concurrent use cho lệnh thường không có nghĩa có thể tự do chia sẻ transaction, WATCH hoặc chế độ flush thủ công giữa các request. Dùng connection riêng hoặc cơ chế quản lý của framework bảo đảm cô lập.

Không trả lease trước khi một future dùng connection hoàn tất. Không đưa cùng một đối tượng transaction hoặc pipeline cho nhiều thread queue lệnh tùy ý rồi mong thứ tự nghiệp vụ giữ nguyên.

Nếu framework như Spring Data Redis quản lý connection, dùng API transaction, pipeline hoặc script theo phạm vi mà framework cung cấp. Không trộn một connection tự tạo với một callback được framework cấp rồi giả định chúng cùng một phiên Redis.

## 14. Chọn kỹ thuật theo bài toán

| Bài toán | Lựa chọn thường phù hợp |
|---|---|
| Đọc nhiều key độc lập | Pipeline hoặc API async có giới hạn |
| Ghi nhiều bản cache không cần nguyên tử chung | Pipeline theo batch có giới hạn |
| Tăng một trường số | Lệnh nguyên tử như INCR hoặc HINCRBY |
| Thiết lập giá trị và TTL | Một lệnh hỗ trợ TTL khi đáp ứng yêu cầu |
| Thực thi một tập lệnh đã biết và không bị xen | MULTI/EXEC, kiểm tra lỗi từng kết quả |
| Đọc trong Java rồi ghi nếu không bị đổi | WATCH với retry có giới hạn |
| Đọc–kiểm tra–ghi trên Redis trong một lần gọi | Lua ngắn, đầu vào và phạm vi rõ |
| Cập nhật xuyên nhiều slot hoặc hệ thống ngoài Redis | Thiết kế dữ liệu hoặc workflow phân tán phù hợp |

Đừng chọn Lua chỉ vì nó có thể làm nhiều việc. Một script dài có thể khó kiểm thử, khó nâng cấp và tạo điểm nóng. Đừng chọn transaction chỉ vì tên gọi giống giao dịch cơ sở dữ liệu; cần hiểu rõ điều nó bảo đảm và điều nó không tự làm.

## 15. Quan sát và kiểm chứng

Những số liệu có ích gồm kích thước batch, số byte gửi/nhận, độ trễ pipeline, số xung đột WATCH, số lần retry, thời gian script, lỗi `NOSCRIPT`, lỗi kiểu dữ liệu và số thao tác chưa rõ kết quả.

Cần kiểm chứng các tình huống:

1. Một lệnh trong pipeline sai kiểu: các kết quả khác được xử lý đúng, không bị coi là rollback.
2. Một lệnh transaction lỗi runtime: hệ thống phát hiện các thay đổi khác vẫn có thể đã xảy ra.
3. Hai client cùng cập nhật khóa được WATCH: một lượt bị hủy và retry đọc lại dữ liệu mới.
4. Ngắt kết nối sau khi gửi EXEC: ứng dụng không áp dụng lại một tác dụng phụ không idempotent một cách mù quáng.
5. Lua nhận TTL không hợp lệ: bị từ chối trước bước tăng bộ đếm.
6. Script không có trong cache: fallback theo NOSCRIPT chạy đúng node.
7. Một pipeline có EVALSHA thiếu script cùng các lệnh đã thành công: không retry toàn bộ batch gây lặp.
8. Khóa script ở hai slot khác nhau: lỗi được phát hiện và thiết kế lại phạm vi dữ liệu.
9. Batch hoặc script gần giới hạn hợp lệ: độ trễ của workload khác vẫn trong mức chấp nhận.
10. Connection lỗi giữa workflow: không trả trạng thái transaction hoặc flush không rõ về đường dùng chung.

Pipeline tối ưu cách trao đổi lệnh; transaction bảo vệ một tập lệnh khỏi sự xen giữa; Lua đưa logic có điều kiện vào Redis. Khi giữ rõ ba vai trò này, kiểm tra từng kết quả và thiết kế cho timeout chưa rõ, mã Java có thể vừa nhanh vừa phản ánh đúng cam kết dữ liệu của hệ thống.