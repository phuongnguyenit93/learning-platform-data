# Xây bộ đếm theo ngày và kiểm chứng TTL

Bài thực hành xây một bộ đếm số đơn hàng theo tenant và ngày nghiệp vụ. Redis giữ giá trị số bằng String, tăng bằng lệnh nguyên tử và tự dọn key khi hết thời gian giữ dữ liệu. Phần quan trọng là định nghĩa “một ngày” và “hết hạn” chính xác, rồi kiểm chứng bằng trạng thái Redis thay vì chỉ thấy một giá trị tăng.

Bạn sẽ thiết kế key, tính mốc hết hạn theo múi giờ, gọi Lua từ Java và thử các tình huống đồng thời, thiếu TTL, dữ liệu sai và retry. Redis 7.2, Java 17 và Jedis 5.1 là các mốc API của ví dụ. Thực hiện trong Redis thực hành riêng hoặc namespace được cấp cho bài, không dùng dữ liệu nghiệp vụ thật để thử sửa TTL.

## 1. Mục tiêu và sản phẩm cần có

Sau bài thực hành, chương trình cần:

1. Xác định ngày từ thời điểm xử lý theo `Asia/Ho_Chi_Minh`.
2. Tạo key riêng cho một tenant, một ngày và loại bộ đếm.
3. Tăng số đếm không bị lost update khi có nhiều caller.
4. Giữ một mốc hết hạn cố định theo ngày, không gia hạn trượt sau mỗi request.
5. Đọc lại count, TTL và thời điểm hết hạn để kiểm chứng.
6. Phân biệt dữ liệu sai, ngày đã quá hạn và kết quả chưa rõ do lỗi mạng.
7. Nêu được vì sao mẫu chưa tự chống đếm lặp khi producer retry.

Sản phẩm nộp có thể gồm mã Java, script Lua, bảng kết quả kiểm chứng và phần giải thích các giới hạn. Không chỉ nộp một ảnh chụp count bằng 10.

## 2. Chốt hợp đồng ngày và thời gian giữ

Giả sử nghiệp vụ chọn:

| Thuộc tính | Hợp đồng |
|---|---|
| Loại bộ đếm | Số lần nhận yêu cầu ghi nhận đơn hàng |
| Phạm vi | Một tenant, một ngày xử lý |
| Múi giờ | Asia/Ho_Chi_Minh |
| Khoảng ngày | Từ đầu ngày, bao gồm, tới đầu ngày sau, không bao gồm |
| Thời gian giữ thêm | Hai ngày lịch sau khi ngày được đếm kết thúc |
| Giá trị ban đầu | Chưa có key tương đương count 0 khi đọc theo nghiệp vụ |
| Mỗi lần gọi thành công | Tăng 1 |

Với ngày D:

```text
bucketStart = đầu ngày D trong múi giờ nghiệp vụ
bucketEnd   = đầu ngày D+1
expiresAt   = đầu ngày D+3
```

Ví dụ một key của ngày 2026-11-29 được giữ tới đầu ngày 2026-12-02 theo múi giờ đã chọn. Các ngày trong ví dụ chỉ minh họa hợp đồng; chương trình phải tính từ thời điểm thực tế hoặc Clock được cấp.

Lưu thêm hai ngày giúp còn đọc được ngày vừa kết thúc để đối soát. Nếu nghiệp vụ muốn xóa ngay lúc sang ngày mới, đặt số ngày giữ thêm bằng 0. Dù chọn phương án nào, mốc phải được định nghĩa rõ.

Đây là bộ đếm theo thời điểm xử lý. Nếu cần theo thời điểm event xảy ra, phải bổ sung hợp đồng về event đến muộn, ngày đã hết thời hạn giữ và nguồn timestamp đáng tin cậy.

## 3. Vì sao EXPIRE 86400 chưa diễn đạt đúng hợp đồng?

Nếu request đầu tiên của ngày tới lúc 14:00 và ứng dụng đặt TTL 24 giờ, key hết hạn khoảng 14:00 ngày hôm sau. Đó không phải mốc đầu ngày được quy định.

Nếu mỗi lần tăng lại đặt TTL 24 giờ, một key được cập nhật liên tục có thể được giữ thêm sau mỗi lần gọi. Đây là thời hạn trượt, không phải thời hạn cố định theo bucket ngày.

Ngoài ra, ngày lịch ở một số múi giờ có thể không dài đúng 24 giờ vì quy tắc giờ mùa hè. Cách tính dựa trên `LocalDate` và `ZoneId` diễn đạt ngày nghiệp vụ rõ hơn cộng một số giây cố định theo thói quen.

Bài này dùng thời điểm hết hạn tuyệt đối. Gọi lại với cùng mốc tuyệt đối không kéo dài mốc đó.

## 4. Thiết kế key

Quy ước:

```text
exercise:daily:{<tenant>|<yyyy-MM-dd>}:orders
```

Ví dụ:

```text
exercise:daily:{shop-42|2026-11-29}:orders
```

Các thành phần giúp xác định:

- `exercise` là namespace thực hành.
- `daily` là họ dữ liệu.
- Tenant và ngày là phạm vi của bucket.
- `orders` là metric cụ thể.
- Hash tag giữ các khóa phụ trợ của cùng tenant/ngày có thể cùng slot nếu sau này cần mở rộng.

Một key của ngày mới là một bucket mới; không cần đặt count của key hôm qua về 0. TTL là cơ chế dọn lịch sử theo hợp đồng, không phải thao tác duy nhất làm một ngày mới bắt đầu.

Không đưa dữ liệu bí mật vào key. Tenant ID phải được chuẩn hóa theo một quy tắc cho phép, không để dấu ngoặc nhọn hoặc delimiter do đầu vào tùy ý làm thay đổi tag.

## 5. Thử cách ghi ngây thơ để nhận ra khoảng hở

Một cách viết dễ gặp:

```text
INCR key
EXPIREAT key expiresAt
```

Nếu gửi hai lệnh rời và tiến trình chết sau INCR, key có thể tồn tại không có TTL. Nếu chạy đồng thời nhiều caller, bản thân INCR vẫn nguyên tử, nhưng việc gắn thời hạn là một trách nhiệm riêng chưa được hoàn tất.

Một cách khác dùng GET, cộng trong Java rồi SET còn có nguy cơ lost update:

```text
A đọc 7
B đọc 7
A ghi 8
B ghi 8
```

Hai lần ghi nhận chỉ làm count tăng một đơn vị. Bài thực hành cần tránh cả lost update và khoảng hở thông thường giữa tăng với gắn hạn.

Transaction với một mốc tuyệt đối đã biết có thể là một phương án cho tập lệnh thích hợp, nhưng vẫn phải hiểu lỗi từng lệnh và không có rollback tổng quát. Ở đây dùng Lua để kiểm tra mốc, kiểm tra hạn hiện có và tăng trong cùng một lần gọi.

## 6. Script tăng và giữ mốc hết hạn cố định

Hợp đồng đầu vào:

```text
KEYS[1]: key bộ đếm
ARGV[1]: expiresAt theo epoch second, viết bằng số nguyên thập phân
```

Kết quả:

```text
{count dạng chuỗi, TTL còn lại theo mili giây, expiresAt theo epoch second}
```

Script dùng `TIME` của Redis để từ chối một bucket đã quá hạn. Nó dùng `EXPIRETIME`, có trong Redis ở mốc phiên bản của bài, để phát hiện một key đang có mốc hết hạn khác hợp đồng.

```lua
local rawExpiry = ARGV[1]
if rawExpiry == nil or string.match(rawExpiry, '^%d+$') == nil then
    return redis.error_reply('INVALID_EXPIRY')
end

local expiresAt = tonumber(rawExpiry)
if expiresAt == nil
    or expiresAt < 1
    or expiresAt > 4102444800
    or expiresAt ~= math.floor(expiresAt) then
    return redis.error_reply('INVALID_EXPIRY')
end

local nowParts = redis.call('TIME')
local nowSeconds = tonumber(nowParts[1])
if expiresAt <= nowSeconds then
    return redis.error_reply('BUCKET_EXPIRED')
end

local existingExpiry = redis.call('EXPIRETIME', KEYS[1])
if existingExpiry >= 0 and existingExpiry ~= expiresAt then
    return redis.error_reply('EXPIRY_MISMATCH')
end

redis.call('INCR', KEYS[1])
redis.call('EXPIREAT', KEYS[1], string.format('%.0f', expiresAt))

return {
    redis.call('GET', KEYS[1]),
    redis.call('PTTL', KEYS[1]),
    redis.call('EXPIRETIME', KEYS[1])
}
```

Giới hạn epoch tới năm 2100 ở đây là miền đầu vào minh họa của script, không phải giới hạn tổng quát của Redis. Chương trình phải giữ cùng hợp đồng hoặc điều chỉnh có kiểm chứng.

Count được đọc lại bằng GET và trả như chuỗi để không dựa vào biểu diễn số Lua cho toàn miền số nguyên 64 bit. Redis INCR vẫn có miền số nguyên được hỗ trợ; khi tràn hoặc dữ liệu không phải số phù hợp, lệnh báo lỗi.

## 7. Hiểu những lựa chọn trong script

### Key chưa có

EXPIRETIME trả trạng thái không tồn tại. INCR tạo count 1, rồi EXPIREAT gắn mốc đã tính.

### Key có số nhưng thiếu TTL

Script tăng rồi sửa TTL về mốc chuẩn. Đây là chính sách tự sửa thiếu hạn được chọn cho bài thực hành. Nó không có nghĩa mọi key không TTL trong hệ thống thật đều được phép sửa.

### Key có mốc khác

Script trả EXPIRY_MISMATCH trước khi tăng. Điều này giúp phát hiện caller dùng khác retention hoặc khác cách tính ngày thay vì âm thầm thay hạn của nhau.

### Key sai kiểu hoặc không chứa số

INCR báo lỗi trước khi bước EXPIREAT phía sau chạy. Test cần xác minh dữ liệu không bị biến thành một count khác theo phỏng đoán.

### Có lỗi sau khi đã tăng

Lua không có rollback tổng quát cho các ghi trước một lỗi runtime. Kiểm tra đầu vào giảm một số lỗi nhưng không tạo transaction với mọi loại lỗi vận hành. Ví dụ, quyền lệnh không đầy đủ có thể làm workflow không đạt hợp đồng. Cần cấp đúng quyền, kiểm thử đường lỗi và có khả năng đối soát.

Script cũng không tự bảo vệ một ghi đã được primary trả lời khỏi mọi sự cố persistence hoặc failover. Các cam kết bền vững là một lớp thiết kế khác.

## 8. Tính bucket trong Java

Dùng `Clock` để tách logic xác định thời điểm khỏi đồng hồ trực tiếp của máy. Dùng `ZoneId` rõ ràng thay vì mặc định múi giờ hệ điều hành.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

public final class DailyBucketFactory {
    public record Bucket(String key, LocalDate day, Instant expiresAt) {
    }

    private final Clock clock;
    private final ZoneId zone;
    private final int extraRetentionDays;

    public DailyBucketFactory(
            Clock clock, ZoneId zone, int extraRetentionDays) {
        if (extraRetentionDays < 0 || extraRetentionDays > 30) {
            throw new IllegalArgumentException("Invalid retention days");
        }
        this.clock = clock;
        this.zone = zone;
        this.extraRetentionDays = extraRetentionDays;
    }

    public Bucket currentBucket(String tenant) {
        if (tenant == null || !tenant.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid tenant ID");
        }

        LocalDate day = clock.instant().atZone(zone).toLocalDate();
        Instant expiresAt = day.plusDays(1L + extraRetentionDays)
                .atStartOfDay(zone)
                .toInstant();
        String key = "exercise:daily:{" + tenant + "|" + day + "}:orders";
        return new Bucket(key, day, expiresAt);
    }
}
```

Cấu hình cho bài:

```java
DailyBucketFactory buckets = new DailyBucketFactory(
        Clock.systemUTC(),
        ZoneId.of("Asia/Ho_Chi_Minh"),
        2);
```

Clock cấp Instant; ZoneId nghiệp vụ quyết định ngày. Không cần máy Java có timezone mặc định trùng với nghiệp vụ để code này hoạt động đúng.

## 9. Gọi script qua Jedis

Pool có vòng đời cấp ứng dụng. Mỗi lần thao tác mượn một Jedis trong phạm vi ngắn, rồi trả bằng try-with-resources.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class DailyCounter {
    public record Reading(
            String key,
            LocalDate day,
            long count,
            long ttlMillis,
            Instant expiresAt) {
    }

    private final JedisPool pool;
    private final DailyBucketFactory buckets;
    private final String script;

    public DailyCounter(
            JedisPool pool,
            DailyBucketFactory buckets,
            String script) {
        this.pool = pool;
        this.buckets = buckets;
        this.script = script;
    }

    public Reading increment(String tenant) {
        DailyBucketFactory.Bucket bucket = buckets.currentBucket(tenant);
        long expirySeconds = bucket.expiresAt().getEpochSecond();

        try (Jedis jedis = pool.getResource()) {
            Object raw = jedis.eval(
                    script,
                    List.of(bucket.key()),
                    List.of(Long.toString(expirySeconds)));

            List<?> reply = (List<?>) raw;
            long count = Long.parseLong((String) reply.get(0));
            long ttlMillis = ((Number) reply.get(1)).longValue();
            long returnedExpiry = ((Number) reply.get(2)).longValue();

            return new Reading(
                    bucket.key(), bucket.day(), count, ttlMillis,
                    Instant.ofEpochSecond(returnedExpiry));
        }
    }
}
```

`script` là toàn bộ nội dung Lua đã trình bày. Mẫu giải mã dựa trên hợp đồng reply của script và Jedis ở mốc bài; sản phẩm cần kiểm tra hình dạng reply và ánh xạ lỗi rõ hơn khi hợp đồng có thể thay đổi.

Key được truyền trong danh sách KEYS, mốc hết hạn trong ARGV. Không ghép tên key hoặc dữ liệu vào source Lua để tạo một script mới cho mỗi request.

Không tạo pool mới cho mỗi lần increment và không đóng pool được inject ở cuối phương thức. Chủ sở hữu pool đóng nó khi ứng dụng dừng.

## 10. Bước thực hành A: xác minh key, count và mốc hạn

Với một tenant chỉ dùng cho lượt thử:

1. Gọi increment một lần và ghi lại key trả về.
2. Kiểm tra count bằng 1 nếu đây là bucket mới.
3. Gọi thêm hai lần; kỳ vọng count lần lượt là 2 và 3 nếu không có caller khác.
4. Dùng đúng key trả về để xem Redis.

```redis
TYPE <key-trả-về>
GET <key-trả-về>
PTTL <key-trả-về>
EXPIRETIME <key-trả-về>
```

Các dấu `<...>` là chỗ thay bằng dữ liệu thực của bài, không phải tên key để gõ nguyên văn.

Kỳ vọng:

| Quan sát | Kết quả |
|---|---|
| TYPE | String |
| GET | Chuỗi số đếm thực tế |
| PTTL | Còn thời hạn theo mili giây, trừ trường hợp đã sát/quá mốc hạn lúc quan sát |
| EXPIRETIME | Trùng epoch second đã tính cho bucket |
| Nhiều lần tăng cùng ngày | Cùng key và cùng mốc expiresAt |

TTL giảm theo thời gian nên không yêu cầu nó bằng một hằng số chính xác sau mỗi lần gọi. Mốc EXPIRETIME là bằng chứng rõ hơn rằng thời hạn không bị gia hạn trượt.

## 11. Bước thực hành B: thử TTL ngắn mà không chờ nhiều ngày

Không nên đổi thời gian máy hoặc thay ngày nghiệp vụ của môi trường chỉ để đợi key hết hạn nhanh. Có thể thử trực tiếp script với một key riêng của bài TTL và mốc hạn gần.

Quy trình:

1. Lấy TIME từ Redis hoặc một nguồn thời gian đã kiểm soát.
2. Chọn expiresAt khoảng 15 giây sau thời điểm đó, đủ dư địa cho thao tác thử.
3. Gọi script trên key riêng như `exercise:ttl:{run-<id>}:counter`.
4. Ghi EXPIRETIME và PTTL.
5. Gọi tăng vài lần trước hạn, vẫn truyền cùng expiresAt.
6. Xác minh EXPIRETIME không đổi.
7. Poll có deadline tới khi GET không còn value và PTTL trả `-2`.

Không dùng sleep đúng 15 giây rồi yêu cầu sự kiện hết hạn được phát ở một thời điểm tuyệt đối. Điều đang kiểm tra là key không còn được đọc sau hạn trong cửa sổ cho phép, không phải thời gian listener nhận notification.

Cùng mốc expiresAt đã qua, một lần gọi script mới cần bị BUCKET_EXPIRED. Nó không được tạo lại bucket cũ bằng count 1 rồi bỏ qua chính sách giữ.

## 12. Bước thực hành C: kiểm tra ranh giới ngày bằng Clock

Phần xác định key có thể kiểm thử thuần Java, không cần chờ Redis qua nửa đêm.

Với Clock cố định, tạo hai thời điểm nằm ở:

```text
23:59:59 ngày D theo Asia/Ho_Chi_Minh
00:00:00 ngày D+1 theo Asia/Ho_Chi_Minh
```

Kỳ vọng:

- Thời điểm đầu tạo key ngày D.
- Thời điểm sau tạo key ngày D+1.
- expiresAt của mỗi bucket theo đúng số ngày giữ thêm.
- Đổi timezone mặc định của máy chạy test không làm thay đổi kết quả khi ZoneId nghiệp vụ giữ nguyên.

Clock cố định ở một ngày lịch sử chỉ thích hợp cho logic bucket hoặc một ca cố ý quá hạn. Script dùng TIME của Redis thật; không dùng một Clock cũ để tính expiresAt trong quá khứ rồi mong integration test tăng thành công.

Bài mở rộng: thay ZoneId bằng một múi giờ có chuyển giờ mùa hè và kiểm tra ranh giới bằng quy tắc của ZoneId. Mục tiêu là giữ định nghĩa ngày lịch, không ép mọi ngày phải có 86.400 giây.

## 13. Bước thực hành D: kiểm tra nhiều caller đồng thời

Chọn một tenant/bucket mới và một số lượt tăng hữu hạn, ví dụ 1.000 lượt từ một executor có giới hạn.

Mỗi tác vụ:

```text
lấy cùng bucket hiện tại theo điều kiện thử
mượn Jedis riêng từ pool
gọi script một lần
ghi lại thành công hoặc lỗi
trả tài nguyên
```

Sau khi tất cả tác vụ hoàn tất với kết quả rõ ràng, nếu ban đầu chưa có key và không có retry/lỗi ngoài hợp đồng, GET phải bằng 1.000. Mốc EXPIRETIME vẫn không đổi.

Không dùng chung một Jedis trực tiếp cho nhiều thread. Không dùng barrier đòi nhiều tác vụ cùng chạy hơn số thread mà executor có thể cấp.

Nếu có timeout hoặc mất kết nối, không gộp nó vào nhóm chắc chắn chưa tăng. Kết quả cuối cần được đối soát theo những attempt chưa rõ thay vì assert một số dựa trên giả định không đúng.

## 14. Bước thực hành E: thiếu TTL và dữ liệu không hợp lệ

Chỉ dùng những key fixture bạn sở hữu, với mốc hạn tương lai được tính rõ.

| Fixture | Hành động | Điều cần xác minh |
|---|---|---|
| String `7`, không TTL | Gọi script | Count 8, hạn được sửa về mốc chuẩn |
| String `bad`, không TTL | Gọi script | Lỗi INCR, dữ liệu không tự biến thành số |
| Hash | Gọi script | Lỗi kiểu dữ liệu, Hash không bị đổi thành counter |
| String có hạn khác mốc truyền vào | Gọi script | EXPIRY_MISMATCH trước tăng, count không đổi |
| Mốc hạn đã qua | Gọi script | BUCKET_EXPIRED, không tạo/tăng bucket |
| Counter sát giới hạn INCR | Gọi tăng ngoài miền | Lỗi được quan sát, không coi là thành công |

Đừng chỉ kiểm tra có exception. Đọc lại value và thời hạn phù hợp để biết trạng thái cuối đúng hợp đồng.

Với lỗi quyền lệnh trong script, cần xem cả tác động trước lỗi vì Lua không rollback tổng quát. Tài khoản ứng dụng phải có đúng quyền của workflow, gồm các lệnh script thực sự cần, trong phạm vi key đã chọn.

## 15. Bước thực hành F: chứng minh giới hạn đếm lặp

Thử gọi script hai lần cho cùng một hành động nghiệp vụ, không thay đổi gì trong key hoặc argument.

Kỳ vọng ở bản hiện tại: count tăng hai lần. Đây là hành vi đúng của hợp đồng “mỗi lần gọi thành công tăng 1”, nhưng chưa đáp ứng hợp đồng “mỗi order chỉ được tính một lần”.

Một cửa sổ lỗi cần giải thích:

```text
Redis đã tăng count
Phản hồi bị mất
Java timeout
Producer retry cùng hành động
Redis tăng lần nữa
```

Nếu nghiệp vụ cần mỗi order được đếm một lần, bài mở rộng là thêm operation ID/order ID ổn định và cơ chế kiểm tra đã ghi nhận trong cùng phạm vi nguyên tử phù hợp.

Có thể thiết kế key chống lặp cùng hash tag với counter, ví dụ:

```text
exercise:daily:{shop-42|2026-11-29}:orders
exercise:daily:{shop-42|2026-11-29}:seen:<operationId>
```

Thời gian giữ dấu chống lặp phải bao phủ cửa sổ retry/replay được cho phép. Không tạo một operation ID mới ở mỗi lần retry để vô tình vượt qua kiểm tra.

Mở rộng này cần thêm test cạnh tranh, lỗi giữa các bước và ngân sách bộ nhớ cho nhiều ID. Đừng tuyên bố exactly-once chỉ vì đã đặt một TTL hoặc dùng Lua.

## 16. Các điểm cần quan sát khi chạy bài

Ghi lại:

- Số lời gọi thành công, lỗi rõ ràng và chưa rõ kết quả.
- Count đọc lại từ Redis.
- Key và ngày nghiệp vụ được tính.
- expiresAt dự kiến, EXPIRETIME và PTTL quan sát.
- Độ trễ script, thời gian chờ pool và số tác vụ đồng thời.
- Số key còn lại sau cửa sổ dọn dữ liệu của fixture.

Không dùng từng tenant hoặc operation ID làm metric label không giới hạn nếu chuyển bài này thành một dịch vụ thực. Log thực hành có thể giữ định danh không nhạy cảm để đối soát, còn metric nên có tập nhãn hữu hạn.

Không cleanup bằng FLUSHALL hoặc xóa một pattern không thuộc bài. Key fixture cần được theo dõi để dọn đúng phạm vi hoặc có TTL phù hợp.

## 17. Bảng nghiệm thu

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Đúng ngày | Test Clock trước/sau ranh giới trong ZoneId nghiệp vụ |
| Đúng key | Namespace, tenant, ngày và metric rõ ràng |
| Không lost update trong ca không lỗi | Tổng count bằng số lần tăng đã hoàn tất một lần |
| Không gia hạn trượt | EXPIRETIME không đổi qua nhiều lần tăng cùng bucket |
| Dọn theo hạn | Ca TTL ngắn kết thúc với key không tồn tại |
| Không hồi sinh ngày đã quá hạn | BUCKET_EXPIRED và không có tăng ngoài hợp đồng |
| Sửa thiếu TTL theo policy | Fixture có số, thiếu TTL được gắn lại hạn chuẩn |
| Lỗi có trạng thái cuối rõ | Sai kiểu, sai value và mismatch được readback |
| Retry được hiểu đúng | Có giải thích và thử nghiệm khả năng đếm lặp |
| Tài nguyên đúng vòng đời | Pool cấp ứng dụng, lease riêng và cleanup đúng phạm vi |

Một bản giải thích tốt còn trả lời được: vì sao không dùng GET rồi SET, vì sao không đặt EXPIRE 24 giờ sau mọi request, vì sao count trả từ Lua được giữ dạng chuỗi và vì sao timeout không chứng minh chưa tăng.

## 18. Câu hỏi mở rộng

1. Nếu cần tính theo thời điểm event, xử lý event đến muộn sau expiresAt thế nào?
2. Nếu cần giữ lịch sử một năm, Redis có còn là nơi lưu duy nhất phù hợp không?
3. Nếu một tenant tạo hot key, có thể chia counter mà vẫn giữ yêu cầu chính xác nào?
4. Nếu failover mất một ghi gần nhất, nguồn nào dùng để dựng lại count?
5. Nếu cần hạn mức cứng thay vì thống kê, logic kiểm tra–tăng phải thay đổi ra sao?

Bộ đếm ngày là một bài toán nhỏ nhưng nối nhiều quyết định dữ liệu: lệnh tăng nguyên tử, ngày nghiệp vụ, thời hạn tuyệt đối, lỗi giữa các bước và retry. Khi kiểm chứng cả count lẫn TTL và nêu rõ giới hạn giao nhận, bạn có một nền tảng đáng tin hơn để xây thống kê hoặc quota bằng Redis.