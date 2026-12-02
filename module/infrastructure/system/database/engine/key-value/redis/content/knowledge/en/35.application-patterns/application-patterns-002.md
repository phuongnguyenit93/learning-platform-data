# Bộ đếm, thống kê hoạt động và xếp hạng với Redis

Redis thường được ứng dụng dùng để đếm lượt xem, lượt tương tác, số phiên đang hoạt động, sự kiện theo phút/giờ/ngày và lập bảng xếp hạng theo điểm. Những bài toán này trông đơn giản vì có lệnh `INCR` và Sorted Set, nhưng khi ứng dụng có nhiều instance, sự kiện có thể đến muộn, bị xử lý lại hoặc bị mất trong failover, câu hỏi quan trọng trở thành: **đang đo đại lượng gì, chính xác đến mức nào và có thể tái dựng kết quả hay không?**

Bài học thuộc chương **Mẫu ứng dụng** trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Kiến thức về String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, clustering và Java client sẽ được sử dụng để xây dựng ba nhóm chức năng: **counter**, **activity statistics** và **leaderboard**. Redis có thể là nơi lưu kết quả truy vấn nhanh hoặc là một phần của luồng xử lý sự kiện, nhưng phải xác định rõ nguồn dữ liệu có thẩm quyền theo yêu cầu nghiệp vụ.

Sau bài học, người học có thể:

- Chọn kiểu dữ liệu Redis phù hợp cho bộ đếm, thống kê theo thời gian, số lượng duy nhất và xếp hạng.
- Dùng lệnh tăng/giảm nguyên tử và đặt TTL đúng cách trong môi trường nhiều request đồng thời.
- Thiết kế time bucket, cửa sổ thống kê, lưu giữ và xử lý sự kiện đến trễ.
- Xây dựng bảng xếp hạng bằng Sorted Set, truy vấn top N và vị trí một thành viên.
- Xử lý đếm trùng, cập nhật muộn, hot key, Redis Cluster và giới hạn của replication.
- Viết Java/Spring Data Redis cho những đường đọc/ghi phổ biến và lập kế hoạch kiểm thử tải, kiểm thử tính đúng đắn.

## 1. Nhìn bài toán từ yêu cầu nghiệp vụ

“Đếm” có thể mang nhiều nghĩa. Đếm tổng số lần gọi API khác với đếm số người dùng duy nhất; bảng xếp hạng tổng điểm khác với bảng xếp hạng điểm tăng theo ngày. Trước khi chọn key, hãy xác định rõ **đơn vị đếm**, **cửa sổ thời gian**, **độ trễ chấp nhận được**, **khả năng trùng lặp** và **chính sách sửa số liệu**.

| Yêu cầu | Kiểu dữ liệu/lệnh thường dùng | Chính xác theo điều kiện nào? | Vấn đề cần giải quyết |
|---|---|---|---|
| Tổng lượt truy cập một trang | String + `INCR`/`INCRBY` | Mỗi sự kiện hợp lệ được cộng đúng số lần mong muốn và trạng thái không bị mất | Retry trùng, hot key, mất cập nhật khi failover |
| Lượt tương tác theo loại | Hash + `HINCRBY` | Các lần cập nhật và loại sự kiện được xác định rõ | Hash lớn, số field không giới hạn |
| Tổng sự kiện mỗi phút/giờ/ngày | Các String/Hash key theo time bucket | Timestamp và thời gian nhận sự kiện được quy ước nhất quán | Sự kiện đến muộn, TTL, múi giờ và boundary |
| Số người dùng duy nhất | Set + `SADD`/`SCARD` | Đúng trong phạm vi ID đã thêm và dữ liệu còn đủ | Tốn bộ nhớ khi số lượng ID lớn |
| Unique visitor xấp xỉ | HyperLogLog + `PFADD`/`PFCOUNT` | Kết quả **ước lượng**, không phải số nguyên chính xác | Sai số thống kê, không dùng để quyết toán |
| Tập user ID trong một nhóm giới hạn | Bitmap + `SETBIT`/`BITCOUNT` | Khi ánh xạ user ID → bit ổn định, duy nhất | Dãy ID thưa tạo bitmap rất lớn |
| Top điểm theo thành viên | Sorted Set + `ZINCRBY`, `ZRANGE ... REV` | Mỗi cập nhật điểm đúng một lần | Đếm trùng, sai thời điểm, score dạng floating point |
| Hoạt động gần đây | Sorted Set với score là timestamp | Chỉ đúng nếu thời gian và chính sách cập nhật được xác định | Timestamp trùng, clock skew, dọn dữ liệu cũ |

Với mỗi số liệu, cần viết rõ hợp đồng. Ví dụ:

> `product_views_total` đếm **số sự kiện ViewAccepted** đã qua bước chống trùng cho một sản phẩm; không phải số request HTTP, không phải người xem duy nhất và không phải số lần tải lại trình duyệt.

Nếu không có hợp đồng như vậy, dashboard có thể hiển thị số “đúng theo Redis” nhưng **sai ý nghĩa nghiệp vụ**.

## 2. Thiết kế key và tổ chức dữ liệu thống kê

Tên key nên mô tả miền dữ liệu, đối tượng và khoảng thời gian. Một quy ước ví dụ:

```text
metric:views:product:42:total
metric:views:product:42:minute:202611290940
metric:reactions:post:99:day:20261129
metric:active-users:day:20261129
leaderboard:campaign:summer:20261129
dedupe:views:product:42:event:evt-01J...
```

Các mốc thời gian ở trên theo **UTC**, để việc phân tích không phụ thuộc timezone của JVM đang chạy. Nếu nghiệp vụ cần ngày theo múi giờ Việt Nam, hãy định nghĩa và ghi rõ đó là **ngày theo Asia/Ho_Chi_Minh**. Khi có yêu cầu đa vùng, luôn quy ước múi giờ và cách đổi mốc trước khi ghi vào key.

Đừng tự động dùng hash tag chung như `{all-metrics}` trong Redis Cluster. Hash tag làm các key liên quan có thể nằm cùng slot, hữu ích cho script nhiều key, nhưng cũng có thể dồn toàn bộ lưu lượng vào một primary.

### 2.1. Chọn granularity và thời gian lưu giữ

Giả sử hệ thống cần biểu đồ số lượt xem theo phút trong 24 giờ gần nhất. Một phương án là **mỗi phút một key**, TTL 26 giờ để còn biên xử lý sự kiện trễ. Nếu cần thống kê theo tháng, có thể tổng hợp theo ngày và giữ các bucket ngày lâu hơn. Không cần giữ mọi bucket phút vô thời hạn khi không có yêu cầu phân tích đến mức đó.

| Loại bucket | Ví dụ key | Phù hợp | Chú ý |
|---|---|---|---|
| Phút | `metric:req:minute:202611290940` | Biểu đồ thời gian thực, phát hiện spike | Nhiều key; tăng tải ghi và chi phí lưu trữ |
| Giờ | `metric:req:hour:2026112909` | Tổng hợp vận hành trong vài tuần | Không biết phân bố chính xác từng phút |
| Ngày | `metric:req:day:20261129` | Báo cáo ngày, xếp hạng theo ngày | Phải định nghĩa giờ bắt đầu/kết thúc ngày |
| Tổng tích lũy | `metric:product:42:total` | Số lượt xem kể từ khi bắt đầu đo | Dễ trở thành hot key; cần cách rebuild |

**TTL không phải ranh giới nghiệp vụ.** Một bucket ngày có TTL 8 ngày có thể nhận một sự kiện trễ của 6 ngày trước nếu vẫn tồn tại; khi vượt thời hạn cho phép, cần chọn **bỏ qua, ghi lại để backfill, hoặc sửa ở hệ thống thống kê bền vững**. Không âm thầm tạo lại bucket đã hết hạn rồi coi kết quả là toàn bộ số liệu ngày đó.

## 3. Bộ đếm nguyên tử bằng String và Hash

Redis hỗ trợ lệnh tăng/giảm số nguyên trên một key:

```redis
INCR metric:views:product:42:total
INCRBY metric:views:product:42:total 5
DECR metric:available-seats:session:18
HINCRBY metric:reactions:post:99:day:20261129 like 1
HINCRBY metric:reactions:post:99:day:20261129 share 1
```

Một lệnh `INCR` hay `HINCRBY` là **nguyên tử trên Redis primary đang thực thi lệnh**. Nếu 100 request đồng thời chạy `INCR` trên cùng key và cả 100 lệnh đều được áp dụng, counter tăng đúng 100 đơn vị, không bị mất cập nhật do race kiểu `GET` rồi `SET`.

Tuy nhiên, “100 lệnh được áp dụng” không giống “100 sự kiện nghiệp vụ duy nhất”. Nếu một request đã được áp dụng nhưng client timeout và gửi lại, Redis có thể tăng **hai lần**. Vì vậy **atomicity của lệnh** và **idempotency của event** là hai yêu cầu khác nhau.

### 3.1. Vì sao không dùng GET rồi SET?

```text
Ban đầu counter = 10
A: GET -> 10
B: GET -> 10
A: SET 11
B: SET 11
Kết quả = 11, trong khi có hai lượt tăng, đáng lẽ = 12
```

`INCR` giải quyết race trên **một lệnh**. Khi thao tác cần nhiều lệnh, chẳng hạn “tăng counter và đặt expire nếu key vừa được tạo”, phải xem xét nguyên tử cho **cả nhóm**.

### 3.2. Tăng và đặt TTL trong cùng thao tác

`INCR` không tự động tạo TTL; với key đã có TTL, lệnh tăng thường **giữ nguyên thời điểm hết hạn**. Cách gọi `INCR` rồi `EXPIRE` ở hai round trip có một cửa sổ lỗi giữa hai lệnh. Dùng script Lua ngắn:

```lua
-- KEYS[1]: key counter trong một time bucket
-- ARGV[1]: TTL tính bằng giây, số nguyên dương
local ttl = tonumber(ARGV[1])
if not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply("INVALID_TTL")
end

local count = redis.call("INCR", KEYS[1])
if count == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return count
```

Ví dụ đơn giản này phù hợp khi **key chỉ do script tạo/cập nhật, counter luôn tăng từ 0 và không bị ai gán giá trị khác**. Trong trường hợp ứng dụng có thể giảm counter về 0 hoặc người khác có thể xóa TTL, điều kiện `count == 1` không còn đại diện chắc chắn cho “key mới”. Khi cần, kiểm tra `EXISTS`/`TTL` trước và cập nhật trong **chính script nguyên tử**, hoặc dùng `EXPIRE ... NX` khi phiên bản Redis hỗ trợ.

Nếu script `INCR` thành công nhưng replica chưa nhận lệnh trước failover, counter có thể bị lùi. Redis replication thường bất đồng bộ: **nguyên tử khi thực thi** không đồng nghĩa với **bền vững tuyệt đối sau mọi sự cố**.

### 3.3. Giới hạn số và kích thước

Các lệnh `INCR`/`INCRBY` xử lý số nguyên có dấu **64-bit**; tăng vượt miền hợp lệ sẽ báo lỗi. Một Hash chứa hàng triệu field hay một String counter được đọc liên tục vẫn có thể gây tải cao. Không giữ từng thuộc tính người dùng trong một Hash khổng lồ chỉ vì muốn giảm số lượng key; cần đo kích thước, độ trễ và nhu cầu truy vấn.

Nếu counter mang ý nghĩa tiền, hóa đơn hoặc tài sản cần bảo đảm chính xác, Redis có thể phục vụ hiển thị/tăng tốc truy vấn nhưng nguồn có transaction và độ bền thích hợp nên quyết định kết quả nghiệp vụ.

## 4. Thống kê hoạt động theo thời gian

**Time bucket** gom các sự kiện có timestamp thuộc cùng khoảng thời gian vào một key. Với kích thước bucket 60 giây:

\[
\operatorname{bucketStart}(t)=\left\lfloor \frac{t}{60}\right\rfloor\times 60
\]

Ở đây `t` là Unix timestamp tính bằng giây. Bucket chứa khoảng **[start, start + 60)**; sự kiện tại đúng `09:41:00` thuộc bucket 09:41, không còn thuộc bucket 09:40.

### 4.1. Cửa sổ cố định, cửa sổ trượt và tổng tích lũy

| Mô hình | Ví dụ | Cách tính | Đánh đổi |
|---|---|---|---|
| Fixed window | Lượt truy cập từ 09:40:00 đến trước 09:41:00 | Một counter cho mỗi phút | Tính đơn giản; spike ở ranh giới có thể khó thấy |
| Rolling window gần đúng | Tổng 5 bucket phút gần nhất | `MGET` rồi cộng các bucket | Nếu cần chính xác 300 giây đến thời điểm bất kỳ, có sai lệch ở ranh giới bucket |
| Rolling window chính xác theo event | Các sự kiện trong 300 giây gần nhất | Lưu timestamp và định danh sự kiện, lọc theo thời điểm | Nhiều bộ nhớ/lệnh hơn; phải dọn event quá cũ |
| Tổng tích lũy | Tổng từ khi bắt đầu thu thập | Counter tổng, hoặc cộng từ nguồn sự kiện | Cần điều chỉnh khi backfill/sửa số liệu |

Ví dụ, muốn số request **xấp xỉ** trong 5 phút gần nhất, có thể cộng năm bucket phút đã đóng/mở theo quy tắc đã thống nhất. Nếu dashboard bắt buộc “đúng trong 300 giây gần thời điểm truy vấn”, cộng trọn bucket có thể đếm thừa/sót tại ranh giới; nên dùng bucket nhỏ hơn hoặc cấu trúc lưu event đến độ phân giải cần thiết.

### 4.2. Sự kiện đến trễ và thời gian chuẩn

Một sự kiện phát sinh lúc 09:40 nhưng queue đến consumer lúc 09:47. Có hai cách đo khác nhau:

- **Event time:** đưa sự kiện vào bucket 09:40 dựa trên timestamp đáng tin cậy của nguồn. Phù hợp báo cáo “hoạt động thực sự xảy ra khi nào”.
- **Processing time:** đưa sự kiện vào bucket 09:47 vì đây là lúc consumer xử lý. Phù hợp giám sát “hệ thống đang tiếp nhận bao nhiêu sự kiện”.

Không trộn hai thời gian trong cùng metric. Event time phải được validate để tránh thiết bị gửi đồng hồ lệch quá xa hoặc dữ liệu độc hại làm tạo key cho tương lai/quá khứ vô hạn. Nếu vẫn cho backfill quá cửa sổ giữ Redis, hãy dùng nguồn lưu bền và quy trình tái tổng hợp.

### 4.3. Ví dụ Java: thống kê lượt truy cập theo phút

Ví dụ Java 17, Spring Boot 3.x, Spring Data Redis và `StringRedisTemplate`. Mỗi sự kiện được ghi vào một key phút UTC, script tăng counter rồi cấp TTL lần đầu nếu key vừa tạo. Nguồn event hoặc lớp API phải tự bảo đảm không gửi lại event được xử lý rồi, hoặc dùng biện pháp chống trùng ở phần 7.

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class MinuteActivityCounter {
    private static final DateTimeFormatter MINUTE_FORMAT =
            DateTimeFormatter.ofPattern("yyyyMMddHHmm")
                    .withZone(ZoneOffset.UTC);

    private static final DefaultRedisScript<Long> INCREMENT =
            new DefaultRedisScript<>();

    static {
        INCREMENT.setResultType(Long.class);
        INCREMENT.setScriptText("""
            local ttl = tonumber(ARGV[1])
            if not ttl or ttl < 1 or ttl % 1 ~= 0 then
                return redis.error_reply("INVALID_TTL")
            end
            local count = redis.call('INCR', KEYS[1])
            if count == 1 then
                redis.call('EXPIRE', KEYS[1], ttl)
            end
            return count
            """);
    }

    private final StringRedisTemplate redis;

    public MinuteActivityCounter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long recordAcceptedView(long productId, Instant eventTime) {
        String bucket = MINUTE_FORMAT.format(eventTime);
        String key = "metric:views:product:" + productId + ":minute:" + bucket;
        Long result = redis.execute(
                INCREMENT, List.of(key),
                Long.toString(Duration.ofHours(26).toSeconds()));
        if (result == null) {
            throw new IllegalStateException("Redis did not return a count");
        }
        return result;
    }
}
```

Đây là ví dụ **tăng counter**, chưa xử lý duplicate event và chưa giới hạn khoảng event time được phép. Trong ứng dụng thật, trước khi gọi cần kiểm tra mốc sự kiện có nằm trong cửa sổ nhận dữ liệu trễ và có cần khử trùng lặp hay không. Thời gian sống 26 giờ là ví dụ, phải dựa trên nhu cầu biểu đồ và retention.

Nếu muốn đọc tổng các bucket trong một khoảng, có thể dùng `MGET` với danh sách key cho các mốc phút đã xác định. Giá trị `nil` của bucket được xem là 0 trong phạm vi báo cáo best-effort; nhưng nếu key đã **hết TTL**, giá trị 0 không đồng nghĩa lịch sử không có sự kiện.

## 5. Đếm người dùng duy nhất: Set, HyperLogLog và Bitmap

**Số lượt truy cập (total events)** và **số người dùng duy nhất (distinct users)** là hai chỉ số độc lập. Một người xem 100 lần làm total views tăng 100, nhưng unique visitors chỉ tăng 1 trong cùng cửa sổ định nghĩa.

### 5.1. Set: chính xác trong phạm vi key còn tồn tại

```redis
SADD metric:uv:set:day:20261129 user-1
SADD metric:uv:set:day:20261129 user-2
SADD metric:uv:set:day:20261129 user-1
SCARD metric:uv:set:day:20261129
```

`SCARD` trả 2. `SADD` cùng thành viên nhiều lần không làm tăng số phần tử. Set phù hợp khi cần chính xác và có thể giữ ID hoặc mã băm hợp lệ. Nếu số lượng user rất lớn, mỗi phần tử mang chi phí bộ nhớ; phải đo thay vì giả định một triệu ID chỉ tốn một triệu bit.

Khi lưu định danh, cần xét quyền truy cập và vòng đời dữ liệu cá nhân. Hash ID có khóa/bí mật phù hợp có thể hạn chế lộ định danh trực tiếp, nhưng giá trị có thể vẫn được coi là dữ liệu liên quan cá nhân; không tự động mất nghĩa vụ bảo vệ chỉ vì đã hash.

### 5.2. HyperLogLog: ước lượng với bộ nhớ nhỏ

```redis
PFADD metric:uv:hll:day:20261129 user-1 user-2
PFADD metric:uv:hll:day:20261129 user-1
PFCOUNT metric:uv:hll:day:20261129
```

HyperLogLog cho kết quả **xấp xỉ** số phần tử khác nhau. Trong Redis, cấu trúc dày điển hình dùng tối đa khoảng **12 KiB** cho một HyperLogLog và sai số chuẩn lý thuyết khoảng **0,81%**. Không lấy con số từ `PFCOUNT` làm số người duy nhất chính xác tuyệt đối cho quyết toán, phân chia thưởng hoặc kiểm toán.

Có thể dùng `PFMERGE` để tạo HLL hợp của nhiều ngày:

```redis
PFMERGE metric:uv:hll:week:2026w48 \
  metric:uv:hll:day:20261123 \
  metric:uv:hll:day:20261124 \
  metric:uv:hll:day:20261125
```

Danh sách ngày trong ví dụ chưa đủ cả tuần: khi tổng hợp thực tế phải bao phủ **đúng toàn bộ các bucket** của khoảng cần đo. Không cộng trực tiếp `PFCOUNT` của từng ngày để suy ra unique của cả tuần, vì cùng một người có thể xuất hiện nhiều ngày.

### 5.3. Bitmap: hiệu quả khi có offset hợp lý

Nếu mỗi user có ID nguyên không âm, được ánh xạ nhất quán và có miền giá trị tương đối dày, có thể dùng bit:

```redis
SETBIT metric:online:day:20261129 101 1
SETBIT metric:online:day:20261129 203 1
SETBIT metric:online:day:20261129 101 1
BITCOUNT metric:online:day:20261129
```

Bitmap không phải một kiểu dữ liệu Redis tách biệt; đó là **cách thao tác trên String theo bit**. Offset rất lớn tạo String lớn dù chỉ đặt một bit, nên không dùng UUID hoặc ID 64-bit tùy ý làm bit offset. Nếu cần ánh xạ ID → offset, hệ thống phải quản lý ánh xạ đó và đảm bảo không trùng.

### 5.4. Chọn cấu trúc nào?

| Tiêu chí | Set | HyperLogLog | Bitmap |
|---|---|---|---|
| Kết quả distinct | Chính xác theo tập đã lưu | Xấp xỉ | Chính xác khi ánh xạ bit đúng |
| Bộ nhớ | Tăng theo số ID/độ dài thành viên | Nhỏ, gần như cố định ở chế độ dense | Phụ thuộc offset lớn nhất |
| Có truy xuất danh sách thành viên? | Có (`SSCAN`/`SISMEMBER`) | Không | Có thể dò bit, phải có ánh xạ ngược |
| Gộp nhiều khoảng | `SUNION` hoặc duyệt/tổng hợp | `PFMERGE` | `BITOP OR` với cùng ánh xạ |
| Phù hợp nhất | Nhóm nhỏ/vừa, cần membership | Dashboard lưu lượng lớn | Miền ID nguyên hữu hạn, ổn định |

Mọi cơ chế distinct đều phụ thuộc vào định nghĩa “cùng một người”: account ID, thiết bị, trình duyệt hay một token phiên. Đếm theo IP không có ý nghĩa tương đương với đếm người dùng.

## 6. Bảng xếp hạng bằng Sorted Set

Redis **Sorted Set** (ZSet) lưu mỗi member một lần kèm score dạng số. Đây là cấu trúc tự nhiên cho leaderboard:

```redis
ZADD leaderboard:campaign:summer:20261129 120 user-11
ZADD leaderboard:campaign:summer:20261129 80 user-22
ZINCRBY leaderboard:campaign:summer:20261129 30 user-22

# Top 10 điểm cao nhất (Redis 6.2+).
ZRANGE leaderboard:campaign:summer:20261129 0 9 REV WITHSCORES

# Vị trí 0-based khi xếp điểm giảm dần.
ZREVRANK leaderboard:campaign:summer:20261129 user-11
ZSCORE leaderboard:campaign:summer:20261129 user-22
ZCARD leaderboard:campaign:summer:20261129
```

Sau lệnh `ZINCRBY`, user-22 có 110 điểm. Nếu user-11 có 120 điểm, `ZREVRANK ... user-11` trả 0, nghĩa là **hạng 1** nếu ứng dụng trình bày hạng bắt đầu từ 1. Nếu member không tồn tại, `ZREVRANK` trả nil; đừng mặc định đó là vị trí 0.

### 6.1. Ngữ nghĩa điểm và thứ tự

- `ZINCRBY` phù hợp khi mỗi sự kiện có **delta** điểm, ví dụ +10 điểm cho một nhiệm vụ hợp lệ. Nếu retry cùng event, điểm sẽ bị cộng hai lần nếu không có idempotency.
- `ZADD` ghi **score tuyệt đối** phù hợp khi có nguồn authoritative tính sẵn tổng điểm. Nhưng một snapshot cũ gửi đến muộn vẫn có thể ghi đè score mới nếu không kèm version guard.
- Sorted Set dùng **floating-point score** (double). Với integer lớn hơn khoảng `2^53`, không còn bảo đảm biểu diễn chính xác mọi số nguyên; nên giới hạn miền điểm hoặc giữ số chính xác ở nguồn khác khi cần.
- Khi các member có score bằng nhau, Redis có quy tắc sắp thứ tự theo member ở cùng score; thứ hạng mặc định không nhất thiết là quy tắc “ai đạt điểm trước đứng trước”. Nếu muốn tie-break theo thời điểm, phải thiết kế riêng và chứng minh tính đúng đắn.

### 6.2. Top N, thứ hạng cá nhân và phân trang

| Chức năng | Lệnh | Chú ý |
|---|---|---|
| Top 10 | `ZRANGE key 0 9 REV WITHSCORES` | `REV` đọc score giảm dần; phiên bản Redis cũ có thể dùng `ZREVRANGE`. |
| Hạng một user | `ZREVRANK key member` | Trả index bắt đầu từ 0; nil khi chưa có member. |
| Điểm một user | `ZSCORE key member` | Trả số hoặc nil; cần quy tắc làm tròn/hiển thị. |
| Từ hạng 101 đến 120 | `ZRANGE key 100 119 REV WITHSCORES` | Offset lớn tốn công duyệt; cân nhắc phân trang/ràng buộc page size. |
| Bao nhiêu người ≥ 100 điểm | `ZCOUNT key 100 +inf` | Bao gồm cả mốc 100. |
| Dọn điểm theo ngưỡng | `ZREMRANGEBYSCORE key -inf 0` | Chỉ dùng nếu quy tắc dữ liệu cho phép xóa member ở ngưỡng này. |

Nếu bảng xếp hạng cần hiển thị **“vị trí của tôi”** và vài người đứng ngay quanh, lấy `ZREVRANK` trước rồi truy vấn một khoảng score/index quanh đó. Đừng tải toàn bộ bảng có hàng triệu member về Java rồi sort lại.

### 6.3. Bảng xếp hạng theo ngày, tuần hoặc mùa giải

Một thiết kế ví dụ:

```text
leaderboard:game:season:2026
leaderboard:game:day:20261129
leaderboard:game:week:2026-W48
```

Một event điểm có thể cập nhật cả ba bảng, nhưng cần xác định:

1. **Nguồn chấm điểm** quyết định event nào hợp lệ, điểm cộng/trừ bao nhiêu và thuộc mùa giải nào.
2. Nếu event được xử lý lại, cả ba bảng phải giữ tính nhất quán tương ứng; không thể chỉ chống trùng ở một bảng.
3. Khi điểm cần chỉnh sửa, có thể cần **sửa ngược delta đã ghi** hoặc tính lại score từ nguồn authoritative.
4. TTL của bảng theo ngày khác TTL của bảng mùa giải; một ngày vừa đóng có thể còn thời gian nhận event trễ.
5. Có quy tắc cụ thể cho score hòa nhau, người bị loại, gian lận và sửa thứ hạng sau khi phát thưởng.

Nếu kết quả quyết định tiền thưởng, nên chốt bảng theo một snapshot có version tại thời điểm kết thúc, kiểm tra tính đúng đắn từ nguồn sự kiện bền vững, rồi mới dùng Redis để phục vụ màn hình xếp hạng.

## 7. Idempotency: chống cộng trùng khi xử lý sự kiện

Ứng dụng thường nhận event từ HTTP, message queue hoặc Redis Streams. Nếu consumer thực hiện thành công `INCRBY` nhưng bị mất kết nối trước khi ACK, broker có thể giao **lại cùng event**. Khi đó:

```text
Event ID = evt-1001, delta = 5
Lần xử lý đầu: ZINCRBY +5 (thành công)
ACK bị mất
Lần xử lý lại: ZINCRBY +5 (thành công lần nữa)
Kết quả: cộng +10 cho một event +5
```

Một giải pháp đơn giản là lưu **dedupe marker** theo event ID với `SET ... NX EX`, rồi cập nhật chỉ khi marker được tạo. Nhưng nếu marker và counter được cập nhật bằng **hai lệnh độc lập**, quy trình vẫn có thể đứt ở giữa. Để thay đổi cùng nhau trong Redis, dùng Lua script ngắn với các key **cùng slot khi chạy Cluster**.

### 7.1. Script minh họa: một event cộng counter và bảng xếp hạng

Ví dụ một chiến dịch sử dụng cùng một hash tag `{campaign:summer}` để giữ marker, counter và leaderboard trong một slot:

```text
dedupe:{campaign:summer}:event:evt-1001
metric:{campaign:summer}:accepted-events
leaderboard:{campaign:summer}:users
```

Script nhận `KEYS[1]` = dedupe key, `KEYS[2]` = counter key, `KEYS[3]` = leaderboard key; `ARGV[1]` = user ID, `ARGV[2]` = delta dương hợp lệ, `ARGV[3]` = thời gian giữ dedupe marker (giây). **Đầu vào phải được ứng dụng kiểm tra trước**:

```lua
local userId = ARGV[1]
local delta = tonumber(ARGV[2])
local markerTtl = tonumber(ARGV[3])

if not userId or userId == "" or not delta
   or delta <= 0 or delta % 1 ~= 0
   or delta > 1000000 then
    return redis.error_reply("INVALID_EVENT")
end
if not markerTtl or markerTtl <= 0 or markerTtl % 1 ~= 0 then
    return redis.error_reply("INVALID_TTL")
end

-- Kiểm tra schema trước lệnh ghi để tránh lỗi kiểu dữ liệu thông thường.
local markerType = redis.call("TYPE", KEYS[1]).ok
local counterType = redis.call("TYPE", KEYS[2]).ok
local boardType = redis.call("TYPE", KEYS[3]).ok
if (markerType ~= "none" and markerType ~= "string")
   or (counterType ~= "none" and counterType ~= "string")
   or (boardType ~= "none" and boardType ~= "zset") then
    return redis.error_reply("INVALID_KEY_TYPE")
end

if redis.call("EXISTS", KEYS[1]) == 1 then
    return 0 -- Event đã được ghi nhận.
end

local accepted = redis.call("SET", KEYS[1], "1", "NX", "EX", markerTtl)
if not accepted then
    return 0
end

redis.call("INCRBY", KEYS[2], delta)
redis.call("ZINCRBY", KEYS[3], delta, userId)
return 1
```

**Bảo đảm của ví dụ có điều kiện:** Trong một lần script chạy thành công trên primary, những lệnh Redis của script không bị lệnh khác chen vào. Marker còn tồn tại giúp nhận ra duplicate cùng event ID. Tuy nhiên:

- **Lua atomic không phải rollback transaction:** nếu một lệnh **sau khi ghi marker** bị lỗi (ví dụ counter tràn miền 64-bit), thay đổi trước đó có thể đã xảy ra. Kiểm tra schema/miền số, đặt giới hạn nghiệp vụ, theo dõi lỗi và có khả năng reconcile số liệu. Không coi script là giao dịch ACID với tự động rollback.
- Sau failover, Redis có thể mất những write chưa replicate; hệ thống có thể mất cả marker lẫn số đếm hoặc gặp trạng thái cần đối chiếu.
- Khi marker hết TTL, cùng event ID có thể được tính lại. **Thời gian giữ dedupe** phải dài hơn cửa sổ có thể giao lại/replay của nguồn, hoặc sử dụng nguồn ledger bền vững để bảo đảm khử trùng lặp lâu dài.
- Hash tag chung tập trung các counter và leaderboard của chiến dịch vào một slot. Đây là đánh đổi rõ ràng; khi chiến dịch quá nóng, phải thiết kế lại phân vùng, bước tổng hợp hoặc giới hạn tải.
- Script mẫu chỉ cộng số dương. Nếu có refund, thu hồi điểm hoặc hiệu chỉnh số liệu, cần thiết kế thêm event loại trừ/điều chỉnh có version và quy tắc riêng.

Trong Redis Cluster, script đa key phải nhận **các key cùng hash slot** qua `KEYS`. Không giấu tên key phát sinh trong script hoặc kỳ vọng có atomic update qua nhiều slot. Nếu cần điểm cho nhiều leaderboard trên các shard khác nhau, có thể dùng một log sự kiện bền vững và các projection riêng, rồi theo dõi trạng thái đồng bộ thay vì cố tạo transaction đa shard.

### 7.2. Nếu nguồn là Redis Streams

Redis Streams hỗ trợ consumer group, pending entries và xử lý lại khi consumer chết. Một nhóm consumer có thể đọc bằng `XREADGROUP` và xác nhận bằng `XACK` sau khi áp dụng projection. Nhưng:

- `XREADGROUP`/`XACK` không tự cung cấp exactly-once cho cập nhật counter ở một hệ thống khác; sau crash, cùng sự kiện có thể được xử lý lại.
- Khi xử lý trên cùng Redis, việc script cộng điểm và `XACK` trong một thao tác có thể hữu ích ở một số bố cục key, nhưng cần xét **cùng slot trong Cluster**, retry, nguồn event và chính sách phục hồi.
- Nếu Stream là nguồn sự kiện duy nhất, hãy xác định persistence, retention, replication và khôi phục. Trimming Stream có thể loại lịch sử cần để xây lại bảng thống kê.
- Nếu database là nguồn nghiệp vụ, **transactional outbox/CDC** có thể đưa sự kiện vào Redis/stream và bảo đảm có nguồn dữ liệu để rebuild.

Với số liệu cần chốt cuối kỳ, cách chắc chắn hơn là duy trì **event ID, revision và kết quả nghiệp vụ tại nguồn có độ bền phù hợp**, rồi dựng lại Redis từ dữ liệu đã xác nhận khi cần.

## 8. Hot key và mở rộng quy mô

Một counter toàn cục được cập nhật hàng chục nghìn lần mỗi giây vẫn thuộc **một key, một slot**. Redis Cluster thêm primary không tự chia tải cho chính key đó. Lựa chọn mở rộng:

| Phương án | Cách làm | Đánh đổi |
|---|---|---|
| **Sharded counters** | Chia counter thành `counter:part:0` ... `counter:part:N`, mỗi event chọn phần | Đọc tổng cần cộng nhiều phần; tính nhất quán tức thời khó hơn |
| **Local aggregation** | Gom event theo batch tại consumer rồi `INCRBY` một lần | Giảm số lệnh Redis; dễ mất batch khi process chết nếu không có checkpoint/nguồn replay |
| **Read cache top N** | Cache kết quả `ZRANGE ... REV` trong JVM với TTL ngắn | Đổi lại có stale; cần chính sách invalidation |
| **Materialized projection** | Consumer tổng hợp dữ liệu từ log bền vững rồi ghi Redis theo chu kỳ | Độ trễ thống kê lớn hơn, có khả năng rebuild |
| **Phân chia leaderboard** | Nhiều leaderboard theo nhóm, chỉ tổng hợp toàn cục khi cần | Xếp hạng toàn cục đắt và cần quy tắc đồng bộ |
| **Rate limiting/backpressure** | Hạn chế số request/event vào hệ thống | Có thể tăng độ trễ hoặc từ chối event theo chính sách |

Ví dụ sharded counter:

```text
metric:views:product:42:part:0
metric:views:product:42:part:1
metric:views:product:42:part:2
metric:views:product:42:part:3
```

Đọc tổng bằng cách lấy giá trị từng phần rồi cộng. Nếu muốn các phần **thực sự phân tán** qua Cluster, tránh dùng cùng một hash tag ép chúng vào cùng slot. Mỗi phần phải có chính sách TTL và cách khôi phục thống nhất; không thể kết luận tổng chính xác tức thời nếu đọc các shard tại những thời điểm khác nhau.

Đối với leaderboard, mỗi `ZINCRBY` trên một member cần cập nhật cấu trúc Sorted Set. Phân mảnh bảng xếp hạng làm việc tìm **top N toàn cục** phức tạp: có thể hợp các top K cục bộ trong điều kiện score và thành viên được phân vùng đúng, nhưng nếu cần xếp hạng chính xác của một user so với hàng triệu user còn lại, việc gộp chỉ top K không đủ để suy ra rank tuyệt đối.

## 9. Độ bền, nhất quán và sửa số liệu

Redis là hệ thống dữ liệu khóa–giá trị với TTL, persistence và replication, nhưng việc một lệnh trả về thành công **không tự bảo đảm** kết quả bất biến sau mọi failover. AOF/RDB và replication có RPO cụ thể tùy cấu hình, thời điểm, dạng sự cố và khả năng khôi phục.

Các tình huống cần thiết kế:

1. **Client timeout sau khi Redis đã xử lý.** Retry `INCR` hoặc `ZINCRBY` trực tiếp có thể tính trùng. Dùng event ID và idempotency có giới hạn hoặc nguồn ledger bền vững.
2. **Redis primary mất trước khi replica nhận đủ write.** Counter/score có thể lùi, dù ứng dụng từng nhận ACK. Cần đối chiếu hoặc rebuild từ nguồn authoritative.
3. **TTL của bucket hoặc marker hết trước khi event replay.** Một event có thể bị bỏ qua hoặc tính lại sai. Ghi rõ cửa sổ late arrival, giữ dedupe marker đủ lâu và có cơ chế backfill.
4. **Consumer ghi nhiều projection nhưng chết giữa chừng.** Tổng views được cập nhật nhưng leaderboard chưa cập nhật, hoặc ngược lại. Cần atomic khi cùng slot và khả thi, hoặc ghi trạng thái xử lý, đối chiếu và replay độc lập.
5. **Sửa sự kiện lịch sử.** Event đổi điểm từ +5 sang +3 không nên chỉ phát thêm `+3` nếu +5 trước đó đã áp dụng. Dùng correction delta `-2` với event mới và audit, hoặc tính lại snapshot/version tổng.
6. **Dữ liệu ngoài phạm vi.** User bị xóa, gian lận bị phát hiện, quy tắc tính điểm đổi; cần chính sách loại bỏ member, recompute và phát hành bảng xếp hạng đã chốt.

Nếu cần số liệu chính xác để quyết toán, xét thưởng hay xuất báo cáo pháp lý, nên đặt **hợp đồng chính xác tại nguồn có transaction/retention phù hợp** và coi Redis là projection hoặc cache cho truy vấn nhanh. Khi cần độ trễ rất thấp, chấp nhận số liệu gần thời gian thực với thời gian reconcile đã định nghĩa.

### 9.1. “Chính xác” ở tầng nào?

| Mức độ | Ví dụ cam kết | Kiến trúc |
|---|---|---|
| Best-effort | Số lượt xem trên giao diện có thể chênh nhẹ vài giây | `INCR`, TTL, batch, monitoring |
| Eventual accuracy | Khi consumer bắt kịp và reconcile xong, số liệu khớp nguồn | Event log bền vững + idempotency + Redis projection |
| Exact snapshot | Bảng xếp hạng chốt lúc kết thúc chiến dịch có kết quả được kiểm tra | Nguồn authoritative, version cutoff, đối soát và snapshot phát hành |

Tránh sử dụng từ “real-time” mà không chỉ rõ độ trễ tối đa mong muốn, ví dụ “p99 sự kiện được phản ánh lên leaderboard trong vòng 2 giây khi hệ thống bình thường”.

## 10. Ví dụ Java: đọc và cập nhật leaderboard

Với Spring Boot 3.x và `spring-boot-starter-data-redis`, `StringRedisTemplate` cung cấp API Sorted Set. Ví dụ sau trình bày các thao tác trực tiếp; **chỉ gọi `addPoints` trên event đã qua bước idempotency**.

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;
import org.springframework.stereotype.Service;

@Service
public class LeaderboardService {
    private final StringRedisTemplate redis;

    public LeaderboardService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private String keyForDay(LocalDate day) {
        return "leaderboard:game:day:"
                + day.format(DateTimeFormatter.BASIC_ISO_DATE);
    }

    public double addPoints(LocalDate day, String userId, long delta) {
        // Dùng chỉ cho sự kiện đã được chống trùng/ghi nhận hợp lệ.
        Double score = redis.opsForZSet()
                .incrementScore(keyForDay(day), userId, delta);
        if (score == null) {
            throw new IllegalStateException("Missing Redis score");
        }
        return score;
    }

    public Set<ZSetOperations.TypedTuple<String>> topTen(LocalDate day) {
        return redis.opsForZSet().reverseRangeWithScores(
                keyForDay(day), 0, 9);
    }

    public Long oneBasedRank(LocalDate day, String userId) {
        Long zeroBasedRank = redis.opsForZSet()
                .reverseRank(keyForDay(day), userId);
        return zeroBasedRank == null ? null : zeroBasedRank + 1L;
    }
}
```

`LocalDate` trong ví dụ thể hiện **ngày nghiệp vụ đã được xác định ở tầng gọi**. Nếu hệ thống thống kê theo UTC, tạo `LocalDate` từ timestamp event bằng `ZoneOffset.UTC`; nếu theo một timezone cụ thể, dùng cùng timezone trong cả đường ghi và đường đọc. Không gọi `LocalDate.now()` riêng biệt ở nhiều server với timezone không đồng nhất.

Với lưu lượng lớn, đọc top N liên tục có thể được cache cục bộ trong một khoảng rất ngắn. Khi Redis Cluster failover hoặc reshard, driver phải hỗ trợ topology discovery/redirect. Với bảng xếp hạng nhạy cảm, nên giới hạn số lượng phần tử mỗi lượt truy vấn và điều kiện truy cập, tránh phơi dữ liệu người dùng ngoài phạm vi được phép.

## 11. Kiểm thử từ tính đúng đắn đến hiệu năng

Một bài test đầy đủ cần cố tình tạo retry, concurrency, late event và failure, thay vì chỉ kiểm tra một lệnh `INCR` chạy được.

| Kịch bản | Cách tạo | Kỳ vọng |
|---|---|---|
| Counter đồng thời | 100 client cùng tăng một key, mỗi client 1.000 lần, không retry trùng | Khi 100.000 lệnh đều thành công trên một primary ổn định, counter tăng 100.000 |
| Retry một event | Phát event `evt-1` hai lần | Script dedupe chỉ cộng một lần trong thời gian marker có hiệu lực |
| Dừng giữa xử lý | Ngắt kết nối ngay sau script thành công, rồi replay | Trạng thái được giữ sẽ khiến replay nhận duplicate; kiểm tra giới hạn khi failover |
| Bucket boundary | Event tại 09:40:59.999 và 09:41:00.000 | Vào hai bucket khác nhau, nhất quán quy tắc [start, end) |
| Event đến trễ | Event timestamp 09:40 được xử lý lúc 09:47 | Thuộc bucket event time nếu chính sách chọn event time; có quy tắc khi bucket đã đóng |
| Distinct | Cùng user xuất hiện 100 lần | Set đếm 1; HLL trả ước lượng gần 1, không dựa vào giá trị nhỏ để đánh giá sai số phần trăm tổng thể |
| Rank và tie | Hai user bằng điểm, một user giảm điểm | Hiển thị hạng theo quy tắc đã công bố; giảm điểm không bị chặn ngoài ý muốn |
| Hot key | 30.000 events/s dồn vào một campaign | Đo CPU/node QPS, p99, reject/retry; thử batch hoặc sharding |
| Failover | Promote replica trong staging khi đang cộng điểm | Xác định RPO thực tế, khả năng replay/reconcile và thời gian client phục hồi |
| Khôi phục | Xóa Redis projection trong môi trường thử nghiệm | Dựng lại counter và leaderboard từ nguồn bền vững, đối chiếu kết quả |

### 11.1. Metric cần giám sát

- **Đường ghi:** event nhận/giây, event được chấp nhận, duplicate/stale/rejected, backlog, retry và độ trễ từ thời điểm phát sinh đến lúc phản ánh.
- **Redis:** ops/s theo primary, `INFO commandstats`, p95/p99 latency, CPU, memory, network, evictions, replication lag, lỗi timeout và redirect.
- **Đường đọc:** tốc độ truy vấn top N/rank, thời gian trả kết quả, cache hit, kích thước leaderboard và số lượng bucket hoạt động.
- **Đúng đắn:** chênh lệch giữa Redis projection và nguồn sự kiện/database ở những mốc đã chốt, số lần reconcile, số sự kiện quá hạn được xử lý.
- **Bảo mật/vận hành:** quyền truy cập key chứa ID, retention của dữ liệu thống kê, tính đầy đủ của log kiểm toán và phục hồi sau sự cố.

Tránh biến toàn bộ product ID hoặc user ID thành label cho metric Prometheus: cardinality có thể tăng rất nhanh. Dùng namespace hoặc nhóm sản phẩm; việc tìm top hot key nên thực hiện bằng cơ chế sampling/phân tích giới hạn, với bảo vệ dữ liệu phù hợp.

## 12. Bài tập thiết kế hệ thống

Một ứng dụng học trực tuyến có 200.000 người dùng. Mỗi người có thể xem bài, đánh dấu hoàn thành và nhận điểm. Sản phẩm muốn có:

1. Số lượt xem mỗi bài trong 24 giờ gần nhất, cập nhật giao diện gần thời gian thực.
2. Số học viên duy nhất hoạt động trong ngày.
3. Top 20 học viên nhiều điểm nhất của mỗi khóa học theo tuần.
4. Số lượt hoàn thành dùng trong báo cáo cuối tháng, phải đối chiếu chính xác với database.

Hệ thống chạy Java/Spring Boot, Redis Cluster, queue có khả năng giao lại event và PostgreSQL cho dữ liệu nghiệp vụ. Event có `eventId`, `userId`, `courseId`, `lessonId`, `occurredAt` và điểm được ghi nhận sau khi transaction nguồn commit.

**Yêu cầu thiết kế:**

- Vẽ sơ đồ từ database/outbox → queue/consumer → Redis projection → API; nêu rõ nơi cấp event ID và nơi lưu sự thật nghiệp vụ.
- Chọn kiểu dữ liệu cho từng chỉ số. Giải thích tại sao unique daily users có thể dùng Set hoặc HyperLogLog, nhưng báo cáo cuối tháng cần nguồn chính xác.
- Định nghĩa key naming, UTC/ngày nghiệp vụ, granularity bucket, TTL và late arrival window. Tính rõ cách phục vụ “24 giờ gần nhất”.
- Thiết kế idempotency cho event bị giao lại; nếu một event tăng view counter và leaderboard khác slot, giải thích cách đồng bộ cuối cùng và reconcile.
- Đề xuất xử lý hot key trong một khóa học nổi tiếng, đồng thời bảo toàn ý nghĩa top N toàn cục.
- Diễn tập đồng thời 1.000 request, failover, replay event cũ, TTL hết hạn, một sự kiện bị sửa và khôi phục toàn bộ Redis projection.

Một phương án hợp lý: views dùng **bucket phút**, giao diện có thể chấp nhận rolling aggregate xấp xỉ và TTL ngắn; unique users dùng **HLL** cho dashboard lớn hoặc **Set** khi cần chính xác với chi phí bộ nhớ cho phép; top tuần dùng **Sorted Set** từ event điểm đã chống trùng; báo cáo cuối tháng đối chiếu từ PostgreSQL. Redis xử lý truy vấn nhanh còn outbox/queue cho phép replay; có quy trình rebuild khi projection lệch dữ liệu.

**Tiêu chí đạt:** chỉ số có định nghĩa rõ; lệnh atomic không bị nhầm với exactly-once; duplicate event không cộng điểm lần hai trong phạm vi cam kết; thứ hạng có chính sách hòa điểm; TTL và event trễ không làm số liệu lịch sử biến mất âm thầm; sau reconcile, số liệu cần chính xác khớp nguồn authoritative.

## Tài liệu tham khảo

- [Redis — INCR](https://redis.io/docs/latest/commands/incr/), [INCRBY](https://redis.io/docs/latest/commands/incrby/), [HINCRBY](https://redis.io/docs/latest/commands/hincrby/): lệnh tăng bộ đếm nguyên tử.
- [Redis — Sorted sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/): score, rank và truy vấn leaderboard.
- [Redis — ZRANGE](https://redis.io/docs/latest/commands/zrange/) và [ZREVRANK](https://redis.io/docs/latest/commands/zrevrank/): đọc top N và vị trí.
- [Redis — HyperLogLog](https://redis.io/docs/latest/develop/data-types/hyperloglogs/): thống kê cardinality xấp xỉ.
- [Redis — Bitmaps](https://redis.io/docs/latest/develop/data-types/bitmaps/): thao tác bit và giới hạn offset.
- [Redis — EVAL và scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/): tính nguyên tử của script và các giới hạn.
- [Redis — Streams](https://redis.io/docs/latest/develop/data-types/streams/): luồng sự kiện, consumer group và phát lại.
- [Spring Data Redis — RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html): API Redis cho ứng dụng Java.
