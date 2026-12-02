# Kiểm thử script, giao dịch và lỗi từng lệnh

Một lời gọi Lua hoặc `EXEC` trả về không đồng nghĩa mọi bước nghiệp vụ đều thành công. Một exception cũng không đồng nghĩa Redis chưa thay đổi dữ liệu. Để kiểm thử đúng, cần quan sát cả kết quả từng lệnh, trạng thái sau thực thi và hành vi của ứng dụng khi kết quả chưa rõ.

Bài học thiết kế các tình huống cho Lua, `MULTI/EXEC`, `WATCH` và pipeline từ ứng dụng Java. Trọng tâm là những cửa sổ lỗi dễ bị một mock hoặc một assertion tổng quát che khuất: queue thất bại, runtime sai kiểu, xung đột cạnh tranh, mất script cache và mất phản hồi sau khi ghi.

Ví dụ Java lấy Java 17, Jedis 5.1, JUnit Jupiter và Testcontainers 1.19 làm mốc API. Phiên bản Redis dùng trong ví dụ được chỉ định cụ thể; khi áp dụng, cần dùng tập phiên bản và cấu hình mà dự án phải hỗ trợ.

## 1. Bắt đầu bằng hợp đồng kết quả

Trước khi viết test, nên phân biệt các kết quả ở tầng ứng dụng:

| Kết quả | Ý nghĩa | Ví dụ |
|---|---|---|
| Thành công | Thao tác đã đạt điều kiện được cam kết | Đã giữ được hai đơn vị hàng |
| Từ chối nghiệp vụ | Không thực hiện vì điều kiện dữ liệu | Không đủ tồn kho |
| Xung đột | Dữ liệu đã thay đổi, cần đọc lại nếu muốn thử tiếp | WATCH làm EXEC bị hủy |
| Lỗi đã biết | Có phản hồi lỗi cần phân tích theo từng bước | WRONGTYPE trong transaction |
| Chưa rõ kết quả | Không nhận được đủ thông tin để kết luận | Timeout sau khi gửi một script ghi |

Nếu API ứng dụng gộp tất cả thành `false`, caller có thể retry một thao tác đã thành công hoặc bỏ qua một lỗi cần điều tra. Test nên bảo vệ cách phân loại này.

Với một lỗi đã biết, vẫn phải kiểm tra những bước trước đó có thay đổi trạng thái không. Redis không có rollback tổng quát cho mọi transaction hoặc script bị lỗi runtime.

## 2. Pipeline, transaction và script cần assertion khác nhau

| Cơ chế | Điều cần kiểm tra |
|---|---|
| Pipeline | Mỗi phản hồi, lệnh nào đã chạy và cách xử lý khi mất một phần kết quả |
| MULTI/EXEC | Lỗi lúc queue, lỗi lúc EXEC, từng phản hồi và trạng thái cuối |
| WATCH + MULTI/EXEC | Thứ tự cạnh tranh, kết quả hủy và retry đọc dữ liệu mới |
| Lua | Đầu vào, nhánh nghiệp vụ, kiểu trả về, tác động và lỗi giữa các bước |

Pipeline giảm thời gian chờ mạng nhưng không tạo một nhóm lệnh nguyên tử. Transaction thực thi tập lệnh mà client khác không xen vào giữa phần EXEC, nhưng không rollback mọi ghi nếu một lệnh lỗi runtime. Lua thực thi nguyên tử đối với các client khác trong lúc script chạy, nhưng những ghi đã thực hiện trước một lỗi cũng không tự được hoàn tác.

Không dùng cùng một kỳ vọng “hoặc tất cả, hoặc không gì thay đổi” cho cả ba cơ chế.

## 3. Dùng Redis thật cho ngữ nghĩa lệnh

Unit test có thể kiểm tra ứng dụng đã chọn đúng script, truyền đúng key và không retry một lỗi bị cấm. Nó không thay thế được test Redis thực thi script hoặc transaction.

Nên kiểm thử ít nhất:

- Script chạy qua đúng client và serializer dùng trong ứng dụng.
- Key có đúng kiểu dữ liệu và trạng thái ban đầu.
- Kết quả trả về được ánh xạ sang Java theo hợp đồng.
- Lỗi từng lệnh không bị coi là một lỗi toàn nhóm đã rollback.
- Trạng thái sau lỗi khớp với tác động thật.
- Workflow dùng connection riêng cho trạng thái WATCH/MULTI.

Mỗi test cần namespace hoặc ID riêng. Không dùng `SCRIPT FLUSH`, `FLUSHDB` hay thay ACL trên một Redis dùng chung ngoài phạm vi test được kiểm soát.

## 4. Ví dụ script giữ tồn kho có miền dữ liệu giới hạn

Giả sử key là Redis String chứa số nguyên không âm, tối đa một triệu. Yêu cầu giữ từ 1 tới 1.000 đơn vị mỗi lần. Hợp đồng kết quả:

```text
{1, số_còn_lại}: giữ hàng thành công
{0, số_còn_lại}: không đủ hàng hoặc key chưa có
error reply: đối số hoặc dữ liệu không hợp lệ
```

Script:

```lua
local quantity = tonumber(ARGV[1])
if quantity == nil
    or quantity < 1
    or quantity > 1000
    or quantity ~= math.floor(quantity) then
    return redis.error_reply('INVALID_QUANTITY')
end

local raw = redis.call('GET', KEYS[1])
if raw == false then
    return {0, 0}
end

local stock = tonumber(raw)
if stock == nil
    or stock < 0
    or stock > 1000000
    or stock ~= math.floor(stock) then
    return redis.error_reply('INVALID_STOCK')
end

if stock < quantity then
    return {0, stock}
end

local remaining = redis.call(
    'DECRBY', KEYS[1], string.format('%.0f', quantity))
return {1, remaining}
```

Giới hạn số nhỏ giúp tránh dùng số Lua cho những miền số nguyên lớn mà độ chính xác cần được xem xét riêng. Writer của key phải lưu số nguyên theo biểu diễn mà Redis `DECRBY` chấp nhận; việc `tonumber` đọc được một chuỗi không chứng minh mọi biểu diễn số đều hợp lệ cho lệnh đó.

Ví dụ chỉ giải quyết giữ tồn kho trong Redis. Nó chưa có operation ID chống lặp và không tự phối hợp nguyên tử với một cơ sở dữ liệu đơn hàng bên ngoài. Gọi cùng yêu cầu hai lần có thể trừ hai lần nếu còn đủ hàng.

## 5. Ma trận dữ liệu cho script

| Trạng thái đầu | Quantity | Kết quả dự kiến | Trạng thái cuối |
|---|---|---|---|
| Stock 5 | 2 | `{1, 3}` | Stock 3 |
| Stock 2 | 2 | `{1, 0}` | Stock 0 |
| Stock 1 | 2 | `{0, 1}` | Không đổi |
| Key chưa có | 2 | `{0, 0}` | Không tự tạo key |
| Stock 5 | 0 | INVALID_QUANTITY | Không đổi |
| Stock 5 | Số âm hoặc phân số | INVALID_QUANTITY | Không đổi |
| Stock 5 | Chuỗi không phải số | INVALID_QUANTITY | Không đổi |
| Stock chứa văn bản | 2 | INVALID_STOCK | Không đổi |
| Key là Hash | 2 | WRONGTYPE khi GET | Hash không bị script chuyển kiểu |
| Stock có TTL hợp lệ | 2 | Thành công nếu đủ | TTL còn theo hành vi DECRBY, không tự bị xóa |

Nên có cả giá trị biên và giá trị ngoài miền. Một test stock 5, quantity 2 không kiểm tra được thiếu hàng, dữ liệu sai hoặc lỗi serializer argument.

Nếu quantity được truyền dưới dạng một JSON String có dấu nháy thay vì chuỗi số mong đợi, script có thể từ chối. Test qua đúng đường Spring hoặc client giúp phát hiện kiểu lỗi đó.

## 6. Ví dụ kiểm thử Java với máy chủ thật

Đoạn mã dưới đây dùng một Redis container riêng cho lớp test. Các dependency JUnit, Testcontainers và Jedis cần được khai báo theo quản lý phiên bản của dự án.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Response;
import redis.clients.jedis.Transaction;
import redis.clients.jedis.exceptions.JedisDataException;

@Testcontainers
class RedisOperationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
            DockerImageName.parse("redis:7.2.4"))
            .withExposedPorts(6379);

    private Jedis connect() {
        return new Jedis(REDIS.getHost(), REDIS.getMappedPort(6379));
    }

    @Test
    void runtimeErrorDoesNotRollbackOtherTransactionCommands() {
        String typeKey = "test:tx:type:" + UUID.randomUUID();
        String markerKey = "test:tx:marker:" + UUID.randomUUID();

        try (Jedis jedis = connect()) {
            try {
                jedis.set(typeKey, "plain-text");

                Transaction transaction = jedis.multi();
                Response<Long> wrongType = transaction.hset(
                        typeKey, "field", "value");
                Response<String> marker = transaction.set(
                        markerKey, "completed");

                List<Object> replies = transaction.exec();

                assertEquals(2, replies.size());
                assertThrows(JedisDataException.class, wrongType::get);
                assertEquals("OK", marker.get());
                assertEquals("plain-text", jedis.get(typeKey));
                assertEquals("completed", jedis.get(markerKey));
            } finally {
                jedis.del(typeKey, markerKey);
            }
        }
    }
}
```

Test không chỉ kiểm tra `JedisDataException`. Nó chứng minh lệnh `SET` khác đã chạy và Hash write không làm biến đổi String ban đầu. Phản hồi lỗi của lệnh được kiểm tra qua `Response` tương ứng, không bị gộp thành giả định transaction đã rollback.

Chi tiết thư viện bộc lộ lỗi có thể khác giữa API hoặc phiên bản. Khi đổi client, test phải quan sát đúng kết quả từng lệnh và giữ cùng kỳ vọng về trạng thái Redis, thay vì chỉ thay tên ngoại lệ.

Để kiểm tra script giữ kho, đưa nội dung Lua thành một text block `RESERVE_SCRIPT` trong lớp test rồi thêm một test theo cùng mô hình kết nối:

```java
String stockKey = "test:stock:" + UUID.randomUUID();
try (Jedis jedis = connect()) {
    try {
        jedis.set(stockKey, "5");

        Object reply = jedis.eval(
                RESERVE_SCRIPT,
                List.of(stockKey),
                List.of("2"));

        assertEquals(List.of(1L, 3L), reply);
        assertEquals("3", jedis.get(stockKey));

        assertThrows(JedisDataException.class, () -> jedis.eval(
                RESERVE_SCRIPT,
                List.of(stockKey),
                List.of("0")));

        assertEquals("3", jedis.get(stockKey));
    } finally {
        jedis.del(stockKey);
    }
}
```

`RESERVE_SCRIPT` là script đã trình bày, không phải một mock. Kết quả Lua integer được kiểm tra theo kiểu reply của Jedis trong mốc ví dụ. Nếu ứng dụng dùng serializer hoặc framework khác, cần thêm test đi qua chính đường đó.

## 7. Lỗi lúc queue khác lỗi runtime trong EXEC

Một lỗi cú pháp có thể xuất hiện trước khi transaction thực thi:

```redis
MULTI
SET test:queue:missing-value
SET test:queue:marker completed
EXEC
```

Lệnh `SET` đầu thiếu value. Đây là một ví dụ giao thức thô để tạo lỗi lúc queue, không phải cú pháp Java client thông thường. Redis ghi nhận lỗi transaction và `EXEC` có thể trả `EXECABORT`; các lệnh được queue không được áp dụng theo cách của transaction hợp lệ.

Test cần kiểm tra:

- Lỗi xuất hiện ở giai đoạn queue.
- `EXEC` không được diễn giải thành thành công.
- Marker không được tạo bởi transaction đó.
- Connection không bị để lại ở trạng thái transaction ngoài ý muốn.

Ngược lại, `HSET` lên String có cú pháp hợp lệ nên có thể queue được và chỉ lỗi khi thực thi. Khi đó các lệnh khác trong EXEC vẫn có thể chạy, như test Java ở trên.

Không dùng một nhánh catch chung để kết luận cả hai trường hợp đều “không có gì thay đổi”.

## 8. WATCH phải được thử bằng hai connection có điều phối

Một test WATCH cần chủ động đặt cạnh tranh vào đúng cửa sổ:

```text
A: WATCH stockKey
A: GET stockKey -> đọc 5
B: SET stockKey 4
A: MULTI
A: SET stockKey 3
A: EXEC -> bị hủy vì key đã thay đổi
```

Các assertion quan trọng:

1. EXEC bị hủy theo kiểu kết quả của client; với API Jedis tương ứng thường là `null`.
2. Giá trị vẫn là 4 từ B, không phải 3 từ A.
3. Nhánh retry đọc lại giá trị 4 thay vì dùng lại 5.
4. Số retry hoặc deadline được giới hạn.

Dùng hai connection khác nhau. Một connection chia sẻ không mô phỏng hai workflow cạnh tranh độc lập và còn có thể trộn trạng thái WATCH/MULTI.

Nếu chạy nhiều thread, dùng latch hoặc barrier để điều phối. Không dựa vào `Thread.sleep(10)` rồi hy vọng B luôn ghi giữa GET và EXEC.

Cũng cần kiểm tra nhánh từ bỏ trước MULTI có bỏ WATCH và nhánh từ bỏ sau MULTI có DISCARD theo giao thức. Connection trả về pool phải sẵn sàng cho người mượn tiếp theo. Nếu trạng thái hoặc kết nối đã không rõ, dùng cơ chế loại tài nguyên của client thay vì trả nó như tài nguyên sạch.

## 9. Kiểm tra lỗi từng lệnh trong pipeline

Một pipeline có thể gồm:

```text
SET A text
HSET A field value       -> sai kiểu
SET B completed
```

Không có cam kết rollback toàn batch. Test nên kiểm tra A vẫn là String, lỗi HSET được quan sát và B có thể đã được ghi.

Với API dùng các placeholder như `Response`, không chỉ gọi `sync()` rồi bỏ qua mọi response. Một lỗi có thể chỉ được thấy khi đọc kết quả của lệnh cụ thể theo hành vi client.

Nếu wrapper ứng dụng trả một kết quả tổng hợp, nên giữ được tương quan:

```text
commandId -> thành công / lỗi rõ ràng / chưa rõ kết quả
```

Một cờ `batchSucceeded` không đủ để quyết định retry những lệnh ghi không idempotent. Mất phản hồi giữa pipeline khác với một lệnh có phản hồi WRONGTYPE rõ ràng.

## 10. Script lỗi sau khi ghi không tự rollback

Một script cố tình sai để kiểm tra hiểu biết về ngữ nghĩa:

```lua
redis.call('INCR', KEYS[1])
return redis.call('HSET', KEYS[1], 'field', 'value')
```

Nếu key chưa tồn tại, `INCR` tạo String số 1, rồi `HSET` lỗi WRONGTYPE. Sau lỗi, key có thể vẫn chứa 1. Script là fixture lỗi trong môi trường test, không phải implementation nghiệp vụ nên dùng.

Test cần xác minh cả error reply và giá trị 1 còn lại. Nếu chỉ assert rằng `eval` ném exception, một thay đổi trong wrapper có thể tiếp tục che tác dụng phụ đã có.

Bài học áp dụng cho script thật:

- Kiểm tra đối số trước khi ghi.
- Kiểm tra kiểu dữ liệu và điều kiện nghiệp vụ ở thời điểm thích hợp.
- Sắp xếp thao tác để giảm khả năng lỗi sau ghi.
- Không giả định mọi lỗi runtime đều được phát hiện trước bước đầu tiên.
- Thiết kế phục hồi nếu vẫn có thể xảy ra một phần thay đổi.

Ngay cả `redis.pcall` cũng không biến script thành transaction có rollback. Nó cho script bắt một lỗi lệnh và tiếp tục theo logic được viết; những thay đổi trước đó vẫn cần được xử lý rõ.

## 11. Kiểm tra nguyên tử bằng bất biến, không chỉ bằng một lần chạy

Với script giữ kho, có thể đặt stock bằng 100 và phát 160 yêu cầu giữ một đơn vị, mỗi tác vụ dùng connection hợp lệ theo mô hình client.

Nếu mọi lời gọi hoàn tất với kết quả rõ ràng và không có retry ngoài thiết kế, các bất biến mong đợi là:

```text
100 yêu cầu thành công
60 yêu cầu bị từ chối vì thiếu hàng
stock cuối bằng 0
không có stock âm
```

Test nên đếm reply thành công, reply từ chối và lỗi kỹ thuật riêng. Không gộp mọi exception vào nhóm “không đủ hàng”, vì khi đó một lỗi kết nối có thể làm test trông đúng.

Tránh deadlock ở chính test: nếu executor chỉ có 8 thread, không bắt 160 tác vụ cùng chờ một barrier đòi đủ 160 người trước khi chạy tiếp. Có thể dùng một cổng bắt đầu do thread điều phối mở sau khi nộp tác vụ, rồi chờ từng kết quả với deadline.

Đây là kiểm tra một bất biến trong phạm vi một Redis và một implementation. Nó không chứng minh nguyên tử xuyên nhiều shard hoặc với cơ sở dữ liệu bên ngoài.

## 12. TTL và phiên bản dữ liệu phải nằm trong assertion

Một thay đổi script có thể giữ đúng số stock nhưng vô tình làm mất TTL nếu chuyển sang một lệnh ghi có ngữ nghĩa khác.

Nếu hợp đồng yêu cầu giữ mốc hết hạn:

1. Tạo key với TTL đủ dài cho test và dữ liệu ban đầu.
2. Đọc TTL còn lại làm bằng chứng trước thao tác.
3. Gọi script.
4. Xác minh value đúng và TTL vẫn tồn tại theo giới hạn hợp lý.
5. Không yêu cầu hai lần PTTL bằng nhau chính xác vì thời gian đã trôi.

Nếu hợp đồng yêu cầu gia hạn TTL, cần kiểm tra sự gia hạn theo một cửa sổ cho phép. Hai mục tiêu này khác nhau, không dùng cùng một assertion “TTL dương” để kết luận tất cả đã đúng.

Với một dấu operation ID chống lặp, TTL của dấu cũng là một phần hợp đồng. Test cần kiểm tra lần gọi lại trong cửa sổ không áp dụng tác dụng phụ lần hai và nêu rõ hành vi sau khi dấu hết hạn. Không dùng TTL ngắn trong test rồi suy ra mọi replay lâu ngày vẫn được chống lặp.

## 13. EVALSHA, NOSCRIPT và script cache

Một bộ test script cache nên có:

```text
SCRIPT LOAD -> nhận SHA
EVALSHA SHA -> thành công
xóa script cache trong server test được sở hữu
EVALSHA SHA -> NOSCRIPT
wrapper fallback -> chạy đúng script và trả kết quả
```

Chỉ dùng thao tác xóa cache script trong Redis test thuộc quyền kiểm soát của bộ test. Nó ảnh hưởng phạm vi server, không chỉ một key của test.

Fallback chỉ nên áp dụng cho `NOSCRIPT` theo hợp đồng. Nếu wrapper bắt cả timeout rồi EVAL lại một script đã có thể ghi thành công, nó có thể áp dụng tác dụng phụ hai lần.

Trong Cluster, script cache gắn với node. Một test nạp script ở một node không chứng minh node khác hoặc node vừa nhận slot đã có script. Cần kiểm tra định tuyến và fallback trên topology nếu ứng dụng dựa vào điều đó.

Nếu EVALSHA nằm trong pipeline, các lệnh khác có thể đã chạy dù một phần tử báo NOSCRIPT. Test phải bảo đảm wrapper không gửi lại cả pipeline chứa các thao tác không idempotent chỉ để sửa riêng lỗi thiếu script.

## 14. Timeout không phải tín hiệu hủy hay rollback

Một timeline cần kiểm tra:

```text
Java gửi yêu cầu ghi
Redis thực thi thành công
Phản hồi bị mất
Java timeout
Ứng dụng quyết định có retry hay không
```

Client timeout không tự dừng script đã được thực thi và không tự rollback EXEC. Test có thể cần proxy hoặc cơ chế điều khiển kết nối để tạo đúng cửa sổ, đồng thời có bằng chứng trạng thái server trước và sau.

Đừng dùng một lần dừng container ngẫu nhiên rồi kết luận đã thử chính xác “phản hồi mất sau commit”. Tùy thời điểm, lệnh có thể chưa tới server, đang chạy hoặc đã hoàn tất.

Nếu thao tác có operation ID, kiểm tra hai lượt cùng ID dẫn tới một tác dụng phụ nghiệp vụ theo thiết kế. Nếu chưa có cơ chế đó, test nên làm lộ nguy cơ ghi lặp và API nên giữ trạng thái chưa rõ thay vì báo chắc chắn chưa thực thi.

Các công cụ hủy script hoặc connection cũng có điều kiện riêng. Không thiết kế quy trình test dựa vào giả định rằng đóng socket hoặc timeout Java sẽ hoàn tác một script đang ghi.

## 15. ACL, Cluster và điều kiện môi trường

Một Redis standalone không xác thực có thể chạy mọi ví dụ nhưng chưa kiểm tra quyền thật.

Khi ACL là một phần yêu cầu, cần test quyền thực thi script/transaction và các lệnh con cần dùng. Không coi việc có quyền gọi một API cấp ngoài là bằng chứng mọi thao tác bên trong được phép. Sau lỗi quyền cũng cần kiểm tra trạng thái, thay vì mặc định lỗi đó tương đương rollback toàn bộ.

Với Cluster:

- Key của một script hoặc transaction nhiều khóa phải đáp ứng điều kiện cùng slot theo thao tác.
- Hash tag có thể giữ các key liên quan cùng slot nhưng cũng tập trung tải.
- Redirect hoặc chuyển slot có thể ảnh hưởng kết nối và script cache.
- Pipeline nhiều node, nếu client hỗ trợ, không tạo transaction toàn cục.

Một test nên tạo cả trường hợp key được đặt đúng slot và trường hợp vi phạm để xác minh ứng dụng phân loại CROSSSLOT hoặc lỗi topology phù hợp. Đừng che lỗi mô hình key bằng retry vô hạn.

Persistence, replication và failover là những chiều khác. Test script thành công không tự chứng minh các ghi gần nhất sống sót qua mọi sự cố máy chủ; điều đó cần cấu hình và bài kiểm tra riêng theo cam kết dữ liệu.

## 16. Giữ bằng chứng đủ để điều tra test lỗi

Một test thất bại nên cho biết:

| Bằng chứng | Mục đích |
|---|---|
| Phiên bản server/client và cấu hình cần thiết | Phân biệt thay đổi môi trường với thay đổi logic |
| Tên test và operation ID thử nghiệm | Nối các bước của cùng một trường hợp |
| Key test không nhạy cảm | Xem đúng trạng thái, tránh nhầm dữ liệu test khác |
| Giai đoạn lỗi | Queue, EXEC, script, giải mã hay chờ phản hồi |
| Reply từng lệnh | Phân biệt lỗi một phần với kết quả toàn nhóm |
| Trạng thái Redis sau thao tác | Chứng minh tác dụng phụ thực tế |
| Số lần thử và thời gian chờ | Phát hiện retry ngoài dự tính hoặc test treo |

Không chỉ assert message ngoại lệ nguyên văn nếu nội dung đó thay đổi không ảnh hưởng hợp đồng. Có thể kiểm tra loại lỗi hoặc mã có ý nghĩa, rồi ưu tiên assertion về trạng thái và kết quả nghiệp vụ.

Ngược lại, đừng bỏ assertion lỗi chỉ vì trạng thái cuối có vẻ đúng. Một wrapper có thể đang nuốt lỗi rồi trả thành công giả, khiến caller xử lý sai trong các tình huống khác.

## 17. Ma trận kiểm chứng trước khi triển khai

Một tập tình huống tối thiểu có thể gồm:

1. Lua thành công, thiếu điều kiện nghiệp vụ và đầu vào ngoài miền.
2. Key không tồn tại, sai kiểu hoặc chứa dữ liệu không hợp lệ.
3. Script lỗi trước ghi và script fixture lỗi sau một ghi.
4. Transaction lỗi lúc queue và lỗi lúc thực thi.
5. Một lệnh transaction lỗi nhưng lệnh khác đã thành công.
6. WATCH xung đột, retry đọc lại dữ liệu và giới hạn retry.
7. DISCARD/UNWATCH và khả năng tái sử dụng connection sau đường lỗi.
8. Pipeline có một response lỗi và những response khác thành công.
9. EVALSHA gặp NOSCRIPT và fallback đúng phạm vi.
10. TTL được giữ hoặc gia hạn đúng hợp đồng.
11. Nhiều lời gọi đồng thời giữ được bất biến dữ liệu.
12. Timeout hoặc mất phản hồi không bị diễn giải thành chắc chắn chưa ghi.
13. Operation ID chống áp dụng lặp trong cửa sổ đã cam kết.
14. Key nhiều slot, ACL và topology được kiểm tra theo môi trường cần hỗ trợ.

Test script và transaction tốt luôn nối phản hồi với trạng thái sau thực thi. Khi tách được lỗi từng giai đoạn và giữ rõ trường hợp kết quả chưa biết, ứng dụng Java có thể quyết định retry, từ chối, đối soát hoặc phục hồi theo bằng chứng thay vì dựa vào một exception chung.