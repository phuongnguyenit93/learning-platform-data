# Đồng hồ hệ thống, thời điểm tuyệt đối và kiểm thử thời gian

Trong Redis, thời hạn tồn tại của khóa (*expiration*) được dùng cho cache, phiên đăng nhập, dữ liệu tạm, dấu vết chống xử lý trùng và nhiều cấu trúc như String, Hash, Set, Sorted Set hay Streams. Một khóa có thể được đặt hạn bằng khoảng thời gian tương đối, chẳng hạn “sau 15 phút”, hoặc bằng **mốc thời gian tuyệt đối**, chẳng hạn “đúng 00:00 UTC ngày 01/01/2030”. Dù ứng dụng gửi yêu cầu theo cách nào, việc khóa hết hạn gắn với **đồng hồ hệ thống của máy chủ Redis**.

Điều này có hệ quả quan trọng: TTL không phải bộ đếm độc lập với đồng hồ; việc thay đổi giờ hệ thống, đồng hồ giữa các node không đồng nhất, chuyển dữ liệu qua môi trường khác hoặc giả lập thời gian sai trong kiểm thử đều có thể khiến khóa hết hạn sớm hoặc muộn hơn dự kiến.

Bài học thuộc chương **Thời hạn dữ liệu** của mô-đun Redis, tập trung vào cách dùng timestamp, lựa chọn nguồn thời gian, xây dựng kiểm thử ổn định và chẩn đoán sự cố trong ứng dụng Java.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích Redis dùng thời gian hệ thống để quyết định hạn dùng của khóa và vì sao thay đổi đồng hồ có thể ảnh hưởng TTL.
- Phân biệt `EXPIRE` / `PEXPIRE` với `EXPIREAT` / `PEXPIREAT` và các tùy chọn `EXAT` / `PXAT` của `SET`.
- Chuyển đổi chính xác giữa Unix timestamp giây, mili giây, giờ UTC và múi giờ địa phương.
- Sử dụng `TIME`, `TTL` và `PTTL` để quan sát mối quan hệ giữa thời điểm máy chủ và thời hạn khóa.
- Thiết kế kiểm thử unit bằng `java.time.Clock` và kiểm thử tích hợp với Redis thật mà không phụ thuộc vào thời gian chờ cứng.
- Xác định các giới hạn của TTL khi dùng trong cache, session, token, retry và xử lý sự kiện.

## 2. Mô hình thời gian của Redis

### 2.1. Thời điểm hết hạn được lưu dưới dạng mốc tuyệt đối

Redis lưu thời điểm hết hạn của khóa theo **Unix timestamp với độ phân giải mili giây**. Nếu ta đặt:

```redis
SET session:42 "active" EX 300
```

Redis tính thời điểm hết hạn từ thời gian hiện tại của máy chủ cộng thêm 300 giây. Sau đó, Redis so sánh thời gian hiện tại với mốc hết hạn để quyết định khóa còn hợp lệ hay không. Ngay cả khi lệnh ban đầu được cung cấp theo thời lượng tương đối, trạng thái hết hạn về bản chất vẫn gắn với mốc thời gian tuyệt đối.

Minh họa:

```text
Thời gian theo Redis:

12:00:00.000            12:03:00.000                12:05:00.000
     |------------------------|----------------------------|
     | SET key v EX 300       | còn khoảng 120 giây        | hết hạn
     | mốc hết hạn = 12:05:00.000                         |
```

Trong điều kiện đồng hồ vận hành bình thường, thời gian còn lại xấp xỉ:

\[
\operatorname{remainingMs} \approx
\operatorname{expireAtUnixMs} - \operatorname{redisNowUnixMs}
\]

Đây là cách hiểu khái niệm, không phải phép thay thế hoàn toàn cho `PTTL`: khóa không tồn tại được Redis biểu diễn bằng `-2`, còn khóa tồn tại không có hạn dùng trả `-1`.

### 2.2. Đồng hồ treo tường và đồng hồ đơn điệu

Cần phân biệt hai khái niệm:

| Khái niệm | Đặc tính | Mục đích điển hình |
| --- | --- | --- |
| *Wall clock* (giờ hệ thống theo lịch) | Có ngày, giờ, múi giờ; có thể được đồng bộ/chỉnh tiến hoặc lùi | Xác định thời điểm hết hạn tuyệt đối |
| *Monotonic clock* (đồng hồ đơn điệu) | Dùng đo khoảng thời gian trôi qua; không gắn trực tiếp với ngày giờ UTC | Đo latency, timeout của một tiến trình |

Redis quyết định hết hạn dựa trên **thời gian thực của hệ thống**, nên thay đổi đồng hồ hệ thống có thể làm thay đổi thời gian còn lại. Đồng hồ đơn điệu như `System.nanoTime()` trong Java hữu ích cho đo thời lượng ở phía ứng dụng, nhưng không thể trực tiếp dùng giá trị đó làm Unix timestamp cho `EXPIREAT`.

**Múi giờ hiển thị không phải bản thân Unix timestamp.** Epoch Unix là số thời gian tính từ 00:00:00 UTC ngày 01/01/1970; khi đổi múi giờ, cùng một thời điểm sẽ có cách hiển thị khác nhau nhưng timestamp không đổi.

## 3. Lệnh tương đối và lệnh tuyệt đối

| Lệnh | Ý nghĩa | Đơn vị tham số thời gian |
| --- | --- | --- |
| `EXPIRE key seconds` | Hết hạn sau một khoảng tính từ lúc Redis xử lý | Giây |
| `PEXPIRE key milliseconds` | Hết hạn sau một khoảng tính từ lúc Redis xử lý | Mili giây |
| `EXPIREAT key timestamp` | Hết hạn tại một Unix timestamp xác định | Giây từ epoch |
| `PEXPIREAT key milliseconds-timestamp` | Hết hạn tại một Unix timestamp xác định | Mili giây từ epoch |
| `SET key value EX seconds` | Tạo/ghi String và gắn thời hạn tương đối cùng một lệnh | Giây |
| `SET key value PX milliseconds` | Tạo/ghi String với thời hạn tương đối | Mili giây |
| `SET key value EXAT timestamp` | Tạo/ghi String với thời điểm hết hạn tuyệt đối | Unix giây |
| `SET key value PXAT milliseconds-timestamp` | Tạo/ghi String với thời điểm hết hạn tuyệt đối | Unix mili giây |
| `TTL key` / `PTTL key` | Đọc thời gian còn lại | Giây / mili giây |
| `TIME` | Đọc thời gian hiện tại trên máy chủ Redis | Cặp giây Unix và phần micro giây |

Các lựa chọn `EXAT` và `PXAT` trong `SET` cần phiên bản Redis hỗ trợ chúng (Redis 6.2 trở lên). Khi dùng client Java, kiểm tra phiên bản Redis và API/thư viện thực tế.

### 3.1. Ví dụ dùng thời lượng tương đối

```redis
SET demo:relative "data" EX 60
TTL demo:relative
PTTL demo:relative
```

Ngay sau `SET`, `TTL` thường trả khoảng 59–60 giây và `PTTL` trả khoảng 60.000 ms trừ thời gian đã trôi qua. Vì Redis quyết định mốc hết hạn vào lúc **máy chủ xử lý lệnh**, ứng dụng không phải tự cộng timestamp cho một TTL tương đối đơn giản.

### 3.2. Ví dụ dùng thời điểm tuyệt đối

Giả sử yêu cầu nghiệp vụ là dữ liệu hết hạn **lúc 00:00:00 UTC ngày 01/01/2030**. Mốc thời gian tương ứng:

- Unix giây: `1893456000`.
- Unix mili giây: `1893456000000`.
- Tại Việt Nam (UTC+07:00): 07:00:00 ngày 01/01/2030.

Có thể viết:

```redis
SET demo:absolute "data" EXAT 1893456000
TTL demo:absolute
```

Hoặc:

```redis
SET demo:absolute-ms "data" PXAT 1893456000000
PTTL demo:absolute-ms
```

Cả hai khóa có cùng mốc hết hạn, nếu được tạo khi mốc đó vẫn ở tương lai theo đồng hồ Redis. Nếu chạy các lệnh **sau thời điểm đã chỉ định**, khóa sẽ bị coi là đã hết hạn ngay; ví dụ cố định này chỉ dùng để minh họa cách mã hóa timestamp.

Nếu khóa đã tồn tại và cần thay mốc:

```redis
SET demo:expires "data"
EXPIREAT demo:expires 1893456000

SET demo:expires-ms "data"
PEXPIREAT demo:expires-ms 1893456000000
```

Với cache/session, ưu tiên `SET ... EX/EXAT/PX/PXAT` khi có thể, vì tạo giá trị và đặt hạn trong một lệnh. Việc gửi `SET` rồi mới `EXPIREAT` riêng có một khoảng giữa hai lệnh mà khóa đã được tạo nhưng chưa có TTL.

### 3.3. Điều gì xảy ra khi mốc hết hạn thuộc quá khứ?

Redis không đợi một bộ đếm giảm về 0 nếu thời điểm hết hạn đã ở quá khứ. Đặt thời hạn tuyệt đối đã qua hoặc thời gian tương đối không dương sẽ khiến khóa bị xóa ngay nếu khóa đó tồn tại.

```redis
SET demo:past "value"
EXPIREAT demo:past 1
TTL demo:past
```

Theo đồng hồ hiện đại, `EXPIREAT ... 1` đề cập một thời điểm rất xa trong quá khứ, nên `TTL demo:past` trả `-2`. Đây không phải giá trị `0`: **`-2` là khóa không còn tồn tại, còn `TTL = 0` có thể là khóa đang còn dưới một giây**.

Khi đặt thời hạn quá khứ, Redis có thể phát sinh sự kiện xóa khóa (`del`) thay vì sự kiện `expired` trong cơ chế keyspace notification; không nên xây dựng nghiệp vụ chỉ dựa vào sự kiện hết hạn chính xác đến từng mili giây.

## 4. Truy vấn đồng hồ Redis bằng TIME

Lệnh:

```redis
TIME
```

trả về hai thành phần:

1. Số **giây Unix** hiện tại.
2. Số **micro giây** trong giây đó, từ 0 đến 999.999.

Một phản hồi mang tính minh họa có thể là:

```text
1) "1795910400"
2) "250000"
```

Khi đó, Unix mili giây xấp xỉ:

\[
t_{\mathrm{ms}} =
1{,}000 \times t_{\mathrm{s}}
+ \left\lfloor \frac{t_{\mathrm{\mu s}}}{1{,}000} \right\rfloor
\]

Với ví dụ trên:

```text
1795910400 * 1000 + floor(250000 / 1000)
= 1795910400250 (Unix milliseconds)
```

Lưu ý **micro giây** của `TIME` khác **mili giây** của `PTTL`, `PEXPIRE` và `PEXPIREAT`. Nhầm hệ số chuyển đổi là một nguyên nhân phổ biến gây TTL sai hàng nghìn lần.

### 4.1. Nguồn thời gian nào quyết định deadline?

Với yêu cầu đơn giản “khóa sống thêm 30 phút kể từ lúc Redis xử lý”, nên gửi:

```redis
SET session:42 "active" EX 1800
```

Lệnh tương đối tránh việc ứng dụng cần tính `now + 1800` từ một đồng hồ có thể bị lệch so với Redis. Ngược lại, nếu nghiệp vụ yêu cầu “hết hạn tại một mốc đã được quy định” (ví dụ thời điểm hết hạn token hoặc chương trình khuyến mại), dùng thời điểm UTC tuyệt đối đã được xác định từ nguồn sự thật:

```redis
SET campaign:2029 "enabled" EXAT 1893456000
```

Không nên dùng `EX 1800` nếu yêu cầu thực tế là hết hạn tại một thời điểm cố định, vì mỗi lần tạo lại khóa sẽ dời deadline thêm 30 phút.

### 4.2. So sánh thời gian ứng dụng và Redis

Trong chẩn đoán, có thể lấy `TIME` từ Redis rồi đối chiếu với `Instant.now()` ở máy ứng dụng. Tuy nhiên kết quả quan sát có độ trễ mạng: thời gian ở client ngay trước khi gửi và ngay sau khi nhận phản hồi là hai mốc khác nhau. Chênh lệch tính từ một mẫu đơn lẻ gồm cả **network latency**, không chỉ độ lệch đồng hồ.

Một cách ước lượng sơ bộ:

```text
client t0 -------- gọi TIME -------- client t1
                          Redis time = tr

Ước lượng offset ≈ tr - midpoint(t0, t1)
Độ không chắc chắn tăng theo độ trễ và độ bất đối xứng mạng.
```

Việc đối chiếu giúp phát hiện sai lệch rõ rệt, nhưng để vận hành ổn định cần đồng bộ đồng hồ các host (ví dụ NTP/chrony), giám sát offset và kiểm tra hạ tầng container/VM. Không viết ứng dụng tự chỉnh giờ máy chỉ vì một phép so sánh với `TIME`.

## 5. Tác động của việc đồng hồ hệ thống thay đổi

Vì deadline lưu dưới dạng timestamp tuyệt đối, đồng hồ máy chủ đi nhanh hoặc chậm có thể thay đổi đáng kể cách Redis hiểu thời hạn.

### 5.1. Đồng hồ nhảy về phía trước

Giả sử khóa được gắn hạn còn 10 phút. Nếu đồng hồ máy chủ bị chỉnh **tiến thêm 20 phút**, deadline bỗng nằm trong quá khứ. Redis có thể coi khóa là hết hạn ngay ở lần kiểm tra tiếp theo.

```mermaid
flowchart LR
    A["Redis: 10:00, key hết hạn lúc 10:10"] --> B["Đồng hồ máy chủ nhảy tới 10:20"]
    B --> C["Deadline 10:10 đã ở quá khứ"]
    C --> D["Redis coi key đã hết hạn khi kiểm tra"]
```

Hệ quả có thể thấy:

- Phiên đăng nhập bị mất sớm, cache miss tăng đột biến.
- Dấu vết chống xử lý trùng hết hạn trước thời gian mong muốn.
- Nhiều khóa quá hạn cùng lúc, tạo đợt truy vấn dữ liệu nguồn hoặc lưu lượng tái tạo cache lớn.

### 5.2. Đồng hồ lùi về phía sau

Nếu thời gian máy chủ bị chỉnh **lùi**, deadline trở nên xa hơn tính từ đồng hồ mới. Khóa có thể còn hợp lệ lâu hơn thời lượng thực mong muốn, khiến session, token hoặc cache cũ tồn tại dài hơn dự kiến.

Đừng giải quyết bằng cách tự tính TTL ở client rồi liên tục đặt lại theo đồng hồ khác: cách làm này có thể che giấu nguyên nhân và tạo bất nhất. Cần tìm nguyên nhân sai lệch đồng hồ hạ tầng.

### 5.3. Restart, RDB/AOF, chuyển máy và failover

Timestamp hết hạn không trở thành bộ đếm “tạm dừng” khi Redis dừng chạy. Nếu khóa được ghi với hạn 12:00 và Redis khởi động lại lúc 13:00, khóa đó đã quá hạn theo thời gian thực; nó không được cấp lại nguyên số phút còn lại trước khi tắt dịch vụ.

Khi chuyển file RDB/AOF sang một máy có đồng hồ sai, trạng thái hết hạn có thể bị diễn giải bất ngờ. Trong mô hình replication/Redis Cluster, sai lệch đồng hồ giữa các node và thời gian chuyển vai trò cũng là rủi ro vận hành cần kiểm soát. Việc dữ liệu có được lưu bền hoặc replica có nhận đủ thay đổi hay không là một vấn đề **khác** với tính toán thời điểm hết hạn.

Khóa còn TTL cũng có thể mất **trước** deadline do `DEL`, eviction hoặc tác động nghiệp vụ. TTL là quy tắc hết hiệu lực của dữ liệu; nó không bảo đảm khóa phải tồn tại cho đến hết thời gian đó.

## 6. Hiệu lực hết hạn và thời điểm giải phóng bộ nhớ

Redis kết hợp hai cơ chế:

- **Lazy/passive expiration:** khi truy cập một khóa đã quá hạn, Redis xử lý khóa như không còn tồn tại.
- **Active expiration:** Redis chủ động quét và dọn các khóa đã quá hạn theo lịch và thuật toán của máy chủ.

Do đó, “đúng 12:00 khóa hết hạn” cần được hiểu ở cấp **tính hợp lệ khi truy cập**. Việc thu hồi bộ nhớ và thời điểm xuất hiện sự kiện `expired` có thể xảy ra muộn hơn mốc deadline, phụ thuộc tải và tiến trình kiểm tra.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Redis as Redis
    Note over Redis: Deadline của key là 12:00:00
    Note over Redis: Không nhất thiết dọn bộ nhớ đúng 12:00:00
    App->>Redis: GET key lúc 12:00:01
    Redis-->>App: nil
    Note over Redis: Key đã quá hạn nên không còn hợp lệ
```

Hệ quả:

1. Không dùng thông báo hết hạn như bộ hẹn giờ chính xác cao để kích hoạt thanh toán, chuyển trạng thái pháp lý hoặc hành động không được phép bỏ sót.
2. Không khẳng định khóa còn hợp lệ chỉ vì phép đo dung lượng bộ nhớ cho thấy dữ liệu chưa được dọn.
3. Không dùng duy nhất kiểm tra `TTL` trước một lệnh khác để bảo đảm khóa sẽ còn tồn tại ở lệnh sau; giữa hai thao tác thời gian vẫn trôi và client khác vẫn có thể thay đổi khóa.

Với tác vụ cần chạy tại một thời điểm chắc chắn, hãy sử dụng scheduler hoặc hàng đợi có lưu trạng thái và cơ chế retry/đối soát, còn TTL có thể hỗ trợ dọn dữ liệu hoặc kiểm tra tính hợp lệ.

## 7. Các lỗi chuyển đổi thời gian thường gặp

### 7.1. Nhầm giây với mili giây

```text
Đúng:  1893456000    = Unix seconds
Đúng:  1893456000000 = Unix milliseconds
Sai:   PEXPIREAT k 1893456000
       (Redis hiểu đây là mili giây, tức một thời điểm rất xa trong quá khứ)
```

Khi dùng `PEXPIREAT`, truyền timestamp tính bằng **mili giây**; khi dùng `EXPIREAT` hoặc `SET ... EXAT`, truyền **giây**. Với khóa đang tồn tại, sai đơn vị có thể làm khóa bị xóa ngay. Giá trị đầu vào nên được biểu diễn bằng kiểu dữ liệu có tên rõ ràng (`deadlineEpochSeconds`, `deadlineEpochMillis`) thay vì một biến `timestamp` không đơn vị.

### 7.2. Nhầm múi giờ địa phương với UTC

Ví dụ thời điểm:

```text
2030-01-01T07:00:00+07:00
               tương đương
2030-01-01T00:00:00Z
               tương đương
Unix seconds = 1893456000
```

Nếu ứng dụng lấy “07:00” nhưng lại gắn nhãn UTC, deadline sẽ sai 7 giờ. Khi nhận thời gian từ API, ưu tiên ISO 8601 có offset hoặc thông tin múi giờ rõ ràng; chuyển về `Instant` trước khi lấy Unix timestamp.

Ở khu vực có daylight saving time (DST), một số giờ địa phương có thể không tồn tại hoặc xuất hiện hai lần. Nếu yêu cầu là thời điểm theo lịch của người dùng, phải xác định chính sách xử lý khoảng thời gian DST và dùng `ZoneId` phù hợp, không tự cộng một offset cố định cho mọi ngày trong năm.

### 7.3. Ghi lại khóa làm thay đổi deadline

```redis
SET demo:keep "a" EX 60
SET demo:keep "b"
TTL demo:keep
```

`SET` thông thường xóa TTL đang có, nên lệnh cuối trả `-1`. Nếu cần giữ đúng mốc hết hạn:

```redis
SET demo:keep "a" EX 60
SET demo:keep "b" KEEPTTL
PTTL demo:keep
```

Nếu gọi `SET ... EX 60` lần thứ hai, deadline lại được tính từ thời điểm lần ghi thứ hai. Vì thế, với yêu cầu “hết hạn tại thời điểm tuyệt đối X”, không được âm thầm thay bằng “60 giây kể từ mỗi lần update”.

## 8. Thiết kế kiểm thử thời gian

Kiểm thử đúng cần tách hai lớp: **logic tính deadline của ứng dụng** và **hành vi hết hạn thật của Redis**. Điều chỉnh đồng hồ trong bài kiểm thử unit Java không làm đồng hồ Redis đổi theo.

### 8.1. Kiểm thử unit: tiêm Clock để kiểm soát thời điểm

Trong Java, hạn chế gọi `Instant.now()` rải rác trong logic cần kiểm thử. Thay bằng `Clock` được truyền vào để có thể cố định thời gian:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    public Instant expiresAfter(Duration lifetime) {
        if (lifetime == null || lifetime.isZero() || lifetime.isNegative()) {
            throw new IllegalArgumentException("lifetime must be positive");
        }
        return Instant.now(clock).plus(lifetime);
    }

    public long expiresAtEpochMillis(Duration lifetime) {
        return expiresAfter(lifetime).toEpochMilli();
    }
}
```

Ví dụ kiểm thử với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationPolicyTest {
    @Test
    void deadlineIsComputedFromInjectedClock() {
        Instant now = Instant.parse("2026-11-29T01:00:00Z");
        Clock fixedClock = Clock.fixed(now, ZoneOffset.UTC);
        ExpirationPolicy policy = new ExpirationPolicy(fixedClock);

        assertEquals(
            now.plus(Duration.ofMinutes(15)).toEpochMilli(),
            policy.expiresAtEpochMillis(Duration.ofMinutes(15)));
    }
}
```

Kiểm thử này không cần Redis chạy, không cần `Thread.sleep`, chạy nhanh và ổn định. Có thể thêm trường hợp thời lượng không hợp lệ, tràn timestamp và thay đổi múi giờ. Với code production, chọn `Clock.systemUTC()` hoặc một nguồn clock được cấu hình phù hợp.

Điểm cần nhớ: kết quả `expiresAtEpochMillis` ở đây dựa trên **đồng hồ ứng dụng**. Nếu dùng giá trị đó qua `PXAT` / `PEXPIREAT`, độ lệch giữa đồng hồ ứng dụng và Redis vẫn có thể ảnh hưởng thời điểm Redis xóa khóa. Với TTL tương đối thuần túy, `PX` / `EX` thường đơn giản và ít phụ thuộc sai lệch đồng hồ phía client hơn.

### 8.2. Kiểm thử tích hợp: hạn dùng đã qua

Có thể kiểm tra nhanh Redis xử lý mốc quá khứ mà không chờ:

```redis
SET test:expiry:past "v"
PEXPIREAT test:expiry:past 1
TTL test:expiry:past
PTTL test:expiry:past
GET test:expiry:past
```

Kỳ vọng: `TTL` và `PTTL` đều là `-2`, `GET` trả `nil`. Điều kiện là Redis chạy với thời gian thực hiện đại (nên timestamp `1` đã ở trong quá khứ) và không có client nào ghi lại cùng khóa giữa các bước.

Kiểm thử này xác minh trường hợp **hết hạn ngay**, không thể dùng để kết luận thuật toán quét active expiration hay sự kiện notification được phát đúng mốc.

### 8.3. Kiểm thử tích hợp: khóa có hạn và trạng thái trả về

```redis
SET test:expiry:future "v" PX 30000
PTTL test:expiry:future
TTL test:expiry:future
```

Các kiểm tra hợp lý ngay sau khi ghi là:

- `PTTL` không âm và không vượt `30000` nếu khóa vẫn còn tồn tại.
- `TTL` không âm và không vượt `30` nếu khóa vẫn còn tồn tại.
- Giá trị có thể giảm giữa hai lần gọi; tránh yêu cầu bằng đúng `30000` hoặc `30`.

Trong môi trường kiểm thử CI chịu tải lớn, việc lệnh đến muộn hoặc Redis tạm thời không sẵn sàng có thể khiến khóa hết hạn trước bước kiểm tra. Nên chọn khoảng TTL đủ rộng, kiểm soát tài nguyên môi trường và xác minh giới hạn thời gian rõ ràng thay vì viết assertion quá sát cạnh.

### 8.4. Kiểm thử thời điểm tuyệt đối trong tương lai

Nên **tính deadline động** từ một thời điểm chuẩn thay vì hard-code ngày cố định ở quá khứ hoặc tương lai gần. Một quy trình thủ công:

1. Gọi `TIME` trên Redis và lấy Unix giây hiện tại.
2. Tính `deadlineSeconds = redisSeconds + 120`.
3. Gửi `SET test:expiry:absolute "v" EXAT deadlineSeconds` bằng tham số số nguyên thực tế.
4. Kiểm tra `TTL` nằm trong khoảng hợp lý từ 0 đến 120 giây và `PTTL` dương nếu khóa chưa hết hạn.
5. Có thể so sánh tương ứng với `SET ... EX 120`, nhưng chấp nhận sai số do các lệnh diễn ra tại thời điểm khác nhau.

Khi viết automation, bước 1–3 có thể thực hiện bằng code kiểm thử hoặc một giao dịch/đoạn xử lý được thiết kế phù hợp. Cần chú ý đây là nhiều thao tác, nên nếu khoảng chờ giữa lúc đọc `TIME` và lúc tạo khóa lớn, TTL ban đầu sẽ nhỏ hơn 120 giây.

Không cần ép Redis hoạt động với đồng hồ năm 2030 để kiểm thử ví dụ `EXAT 1893456000`; thay vào đó có thể kiểm tra chuyển đổi timestamp bằng unit test và xác minh hành vi hết hạn tuyệt đối bằng deadline được tạo động.

### 8.5. Kiểm thử ranh giới nhỏ hơn một giây

```redis
SET test:expiry:short "v" PX 750
TTL test:expiry:short
PTTL test:expiry:short
```

Trong một lần chạy đủ nhanh, `TTL` có thể trả `0` và `PTTL` trả số dương dưới `750`. Nhưng nếu máy bị chậm, khóa có thể hết hạn trước khi truy vấn và cả hai lệnh trả `-2`. Do đó, đừng xây dựng bài kiểm thử thành công/thất bại hoàn toàn dựa vào việc bắt buộc nhìn thấy trạng thái `TTL = 0`. Muốn kiểm tra **logic ứng dụng xử lý giá trị 0**, hãy giả lập kết quả client hoặc test hàm phân loại TTL ở mức unit.

### 8.6. Kiểm thử đồng hồ nhảy và failover

Các tình huống chỉnh đồng hồ host, lệch giờ giữa node, khởi động lại hay failover nên được triển khai **trong môi trường cô lập**, có kiểm soát đồng hồ và dữ liệu test. Không chỉnh đồng hồ máy dùng chung hoặc production chỉ để tái hiện một tình huống TTL.

Nên thiết kế kịch bản trước:

| Kịch bản | Hành vi cần kiểm tra |
| --- | --- |
| Đồng hồ Redis tiến vượt deadline | Khóa hết hiệu lực khi được truy cập/kiểm tra |
| Đồng hồ Redis lùi | Deadline theo thời gian hệ thống bị kéo xa hơn |
| Restart sau khi deadline đã trôi qua | Dữ liệu quá hạn không còn được đọc như dữ liệu hợp lệ |
| Khôi phục RDB trên host lệch giờ | Nhận diện sai khác do timestamp tuyệt đối |
| Failover/replication | Đối chiếu tính còn hạn với dữ liệu đã thực sự được sao chép và vai trò node |
| Ứng dụng có clock lệch so với Redis | So sánh kết quả `EX` với deadline tự tính qua `EXAT` |

Kiểm thử loại này tốn công và nhạy cảm với hạ tầng; chỉ chạy khi có môi trường thích hợp. Không suy diễn tính bền vững hoặc bảo đảm “đúng giờ tuyệt đối” từ việc một bài unit test `Clock.fixed` vượt qua.

## 9. Ví dụ thiết kế deadline trong hệ thống Java

### 9.1. Hai yêu cầu khác nhau, hai lựa chọn khác nhau

**Yêu cầu A: Cache sống thêm 10 phút sau khi lưu.**

```redis
SET cache:product:42 "cached-json" EX 600
```

Redis tự lấy mốc hiện tại tại lúc xử lý lệnh và cộng 600 giây. Đây là lựa chọn phù hợp với cache có hạn dùng tương đối.

**Yêu cầu B: Mã ưu đãi hết hạn đúng một thời điểm do nghiệp vụ quyết định.**

```java
import java.time.Instant;
import java.time.OffsetDateTime;

OffsetDateTime endAt =
    OffsetDateTime.parse("2030-01-01T07:00:00+07:00");

Instant deadline = endAt.toInstant();
long deadlineSeconds = deadline.getEpochSecond(); // 1893456000
long deadlineMillis = deadline.toEpochMilli();     // 1893456000000
```

Sau đó dùng `SET key value EXAT deadlineSeconds` hoặc `SET key value PXAT deadlineMillis` qua client Redis tương ứng. **Không chuyển đổi `LocalDateTime` thiếu múi giờ thành Unix timestamp bằng một timezone mặc định không được kiểm soát.**

Khi ứng dụng tái tạo dữ liệu trước deadline, vẫn giữ cùng thời điểm tuyệt đối thay vì cấp lại một thời lượng đầy đủ; điều này tránh vô tình kéo dài ưu đãi.

### 9.2. Phân biệt deadline nghiệp vụ với TTL Redis

Một access token có claim `exp` hoặc hợp đồng có ngày hết hạn cần được kiểm tra bằng **nguồn dữ liệu nghiệp vụ tin cậy**. TTL của khóa Redis có thể được đặt đến thời điểm tương ứng để hỗ trợ dọn cache, nhưng Redis key bị xóa trước hạn hoặc tồn tại lâu hơn dự kiến do vấn đề đồng hồ không tự động quyết định tính hợp lệ của token theo toàn hệ thống.

Ví dụ nếu hệ thống xác thực kiểm tra `exp` độc lập, Redis chỉ là bộ nhớ cache, nên việc cache miss có thể dẫn đến đọc/kiểm tra token ở nguồn chính. Với session quản lý trực tiếp bằng Redis, kiến trúc phải chấp nhận các giới hạn về clock, persistence và failover hoặc bổ sung lớp kiểm soát khác.

## 10. Chẩn đoán sự cố hết hạn bất thường

Khi nhiều khóa “biến mất” quá sớm hoặc giữ lại lâu bất thường, có thể điều tra theo thứ tự:

1. **Xác minh Redis đang phục vụ khóa nào:** key name, database, Cluster node và trạng thái `EXISTS` / `TTL` / `PTTL`. `-2` chỉ nói khóa không tồn tại, không chỉ ra nguyên nhân là expiration, `DEL` hay eviction.
2. **Đối chiếu nguồn thời gian:** `TIME` trên Redis và thời gian của máy ứng dụng, kiểm tra offset, đồng bộ NTP/chrony, lịch sử chỉnh đồng hồ và sự kiện VM/container.
3. **Kiểm tra đơn vị timestamp:** giây với `EXPIREAT` / `EXAT`; mili giây với `PEXPIREAT` / `PXAT`; micro giây ở thành phần thứ hai của `TIME`.
4. **Kiểm tra múi giờ và phép chuyển đổi:** dữ liệu từ API, database, scheduler, `Instant` / `ZonedDateTime` của Java.
5. **Tìm lệnh làm thay đổi thời hạn:** `SET` ghi đè, `EXPIRE` gia hạn, `PERSIST` gỡ hạn, xử lý lại message hoặc retry đã tái tạo khóa.
6. **Đối chiếu vận hành:** restart, failover, replication, persistence, chính sách eviction và áp lực bộ nhớ.
7. **Kiểm tra giả định về sự kiện:** active expiration và keyspace notifications không cam kết phát đúng mốc tuyệt đối.

Nên ghi log deadline ở dạng ISO 8601 UTC **và** epoch milliseconds, kèm ID nghiệp vụ, tên thao tác và loại TTL (relative/absolute). Tránh ghi dữ liệu nhạy cảm hoặc tạo nhãn metric có cardinality cao từ từng key. Các chỉ số hữu ích là số cache miss, số khóa không có TTL trái chính sách, độ lệch clock ước lượng, eviction, reconnect và lỗi Redis.

## 11. Bài tập vận dụng

**Bài 1 — Đổi đơn vị.** Một hệ thống có deadline `1893456000000`. Nếu đưa số này cho `EXPIREAT` thì điều gì sai?  
**Gợi ý:** `EXPIREAT` nhận giây, còn số trên là mili giây; mốc sẽ sai 1.000 lần. Hãy dùng `PEXPIREAT` hoặc chia đúng đơn vị trước khi gửi.

**Bài 2 — Lệch đồng hồ.** Client muốn tạo khóa hết hạn sau 60 giây và máy client đang nhanh hơn Redis 5 phút. So sánh `SET k v EX 60` với cách client tính `Instant.now().plusSeconds(60)` rồi gọi `SET ... EXAT`.  
**Gợi ý:** `EX` lấy mốc từ đồng hồ Redis; `EXAT` dùng timestamp client đã tính và có thể sống lâu hơn dự kiến theo Redis.

**Bài 3 — Kiểm thử TTL ngắn.** Vì sao bài kiểm thử sau dễ thất bại ngẫu nhiên?

```text
SET k v PX 100
assert(PTTL(k) == 100)
sleep(100 ms)
assert(TTL(k) == -2)
```

**Gợi ý:** Có độ trễ mạng/scheduling; phép đọc đầu không diễn ra đúng thời điểm `SET` được xử lý và giấc ngủ không đồng nghĩa việc lệnh thứ hai chạy chính xác tại deadline. Hãy nới biên kiểm thử hoặc tách test logic thời gian sang unit test với clock giả.

**Bài 4 — Ngày hết hạn tuyệt đối.** Một chương trình kết thúc lúc 07:00 ngày 01/01/2030 theo giờ Việt Nam. Hãy xác định UTC và Unix giây, sau đó chọn lệnh đặt hạn phù hợp.  
**Đáp án tham khảo:** 00:00 UTC ngày 01/01/2030, epoch `1893456000`; dùng `SET ... EXAT 1893456000` nếu dữ liệu là String.

**Bài 5 — Khởi động lại.** Redis dừng trước deadline 10 phút và khởi động sau deadline 2 giờ. Khóa được cấp lại 10 phút hay đã hết hạn?  
**Đáp án:** Hạn dùng không bị tạm dừng; khóa đã quá hạn theo timestamp tuyệt đối, và không còn được đọc như dữ liệu hợp lệ.

**Bài 6 — Notification.** Một tác vụ phải trả tiền đúng 00:00. Có nên dùng riêng sự kiện `expired` để kích hoạt thao tác này?  
**Đáp án:** Không. Sự kiện hết hạn không phải cơ chế lập lịch bền vững hoặc chính xác tuyệt đối; cần scheduler và trạng thái công việc có cơ chế retry/đối soát.

## 12. Checklist ứng dụng

- [ ] Đã xác định yêu cầu là “sống thêm N giây” hay “hết hạn tại thời điểm T”.
- [ ] Với TTL tương đối, ưu tiên `EX` / `PX` khi không cần deadline độc lập với thời điểm ghi.
- [ ] Với deadline cố định, dùng `EXAT` / `PXAT` hoặc `EXPIREAT` / `PEXPIREAT` đúng đơn vị.
- [ ] Timestamp được chuẩn hóa về UTC, có offset/múi giờ rõ ràng khi chuyển từ lịch địa phương.
- [ ] Đã phân biệt `TIME` (giây + micro giây) với `PTTL` (mili giây).
- [ ] Đồng hồ các host được đồng bộ, giám sát offset và có kịch bản ứng phó khi lệch thời gian.
- [ ] Đã xét hành vi TTL khi ghi đè khóa, restart, failover và chuyển snapshot giữa các môi trường.
- [ ] Kiểm thử logic deadline dùng `Clock` hoặc nguồn thời gian có thể kiểm soát; test Redis thật dùng điều kiện khoảng hợp lý.
- [ ] Không dựa vào `Thread.sleep` sát deadline hoặc keyspace notification để chứng minh lịch hết hạn tuyệt đối.
- [ ] TTL được dùng như cơ chế hết hiệu lực/dọn dữ liệu; các hành động nghiệp vụ quan trọng có cơ chế đối soát riêng.

Điểm cốt lõi: **Redis lưu hạn dùng theo thời điểm tuyệt đối trên trục thời gian của máy chủ**. Lệnh tương đối giúp Redis tự tính deadline, còn lệnh tuyệt đối đòi hỏi ứng dụng truyền đúng epoch và đúng đơn vị. Hiểu rõ đồng hồ hệ thống, đồng bộ thời gian và ranh giới giữa unit test với kiểm thử Redis thật là điều kiện để sử dụng TTL an toàn, đặc biệt với session, cache và dữ liệu có hạn dùng cố định.
