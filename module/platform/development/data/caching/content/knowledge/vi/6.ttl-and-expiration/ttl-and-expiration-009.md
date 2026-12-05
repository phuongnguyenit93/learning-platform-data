# Xử lý ranh giới thời gian, sai lệch đồng hồ và đơn vị TTL

> **Chương:** TTL và hết hạn  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Quy định chính xác thời điểm một giá trị cache được phép sử dụng, tránh lỗi đổi đơn vị và xử lý đồng hồ khác nhau giữa JVM, Redis, cơ sở dữ liệu và nhiều instance.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **TTL tương đối**, **thời điểm hết hạn tuyệt đối**, **expire-after-write**, **expire-after-access** và **refresh**.
2. Xác định ranh giới của một entry còn hợp lệ hay đã hết hạn, đồng thời hiểu vì sao xóa vật lý không nhất thiết xảy ra đúng thời điểm hết hạn.
3. Chọn đồng hồ **đơn điệu (monotonic)** cho khoảng thời gian và đồng hồ **wall-clock** cho mốc lịch, nhận diện tác động của clock skew, NTP và múi giờ.
4. Chuyển đổi thời lượng giữa giây, mili giây và nano giây một cách an toàn; xử lý TTL bằng 0, âm, quá nhỏ hoặc quá lớn.
5. Tránh kéo dài thời gian phục vụ dữ liệu cũ khi phối hợp **Caffeine L1, Redis L2, Spring Cache**, refresh và invalidation.
6. Tạo bộ kiểm thử xác định được các trường hợp sát ranh giới TTL và đo độ mới thực tế của dữ liệu.

TTL (time to live) giúp cache giải phóng giá trị theo thời gian và giới hạn cơ hội sử dụng bản cũ. Tuy nhiên, **cài đặt TTL không tự động bảo đảm nghiệp vụ sẽ nhìn thấy bản mới trong đúng khoảng thời gian mong muốn**. Cần xét điểm bắt đầu đếm, đơn vị đo, đồng hồ thực hiện, nhiều tầng cache và mọi đường ghi/invalidation.

## 1. TTL thực sự biểu diễn điều gì?

**TTL** là một *khoảng thời gian*: ví dụ “2,5 giây từ lúc ghi cache”. **Thời điểm hết hạn** là một *mốc thời gian*: ví dụ “2026-12-06T00:00:00Z”.

Một mô hình đơn giản:

\[
t_{\text{expire}} = t_{\text{start}} + \Delta t_{\text{TTL}}
\]

Trong đó:

- `t_start` là lúc backend cache bắt đầu tính TTL theo cơ chế của nó: thời điểm ghi, lần truy cập, lần refresh hoặc thời điểm thiết lập expiry.
- `Δt_TTL` là thời lượng theo đúng đơn vị và độ phân giải của backend.
- `t_expire` là ranh giới từ đó entry không còn được coi là hợp lệ theo chính sách hết hạn.

Cần đọc đúng ý nghĩa của `t_start`. Hai cache cùng cấu hình “TTL 10 giây” có thể hết hạn ở thời điểm khác nhau nếu một bên bắt đầu tính khi dữ liệu được ghi, bên kia tính lại sau mỗi lần đọc hoặc refresh.

### Ví dụ theo dòng thời gian

Một entry được ghi lúc `t = 0 s` với `expire-after-write = 5 s`:

| Thời điểm tương đối | Trạng thái logic |
| --- | --- |
| `t = 0` | Entry vừa được ghi |
| `t = 4,999 s` | Chưa tới ranh giới; có thể hit nếu không bị eviction/invalidation |
| `t = 5,000 s` | Đã đạt thời lượng hết hạn; phải coi là expired theo quy tắc này |
| `t = 5,001 s` | Miss hoặc cần nạp lại, không được lấy giá trị hết hạn làm bản fresh |

Ví dụ này lý tưởng hóa đồng hồ chính xác đến mili giây. Provider thực tế có thể có độ phân giải, xử lý timeout, cách làm tròn và cơ chế kiểm tra khác nhau; vì thế phải kiểm thử đúng loại cache, phiên bản và API đang dùng.

**Expired** khác với **đã bị xóa khỏi bộ nhớ**. Nhiều cache loại bỏ entry hết hạn khi đọc hoặc trong công việc dọn dẹp nền. Một entry đã hết hạn có thể còn chiếm bộ nhớ trong thời gian ngắn nhưng lookup không được xem nó là bản hợp lệ.

## 2. Các chính sách thời gian thường bị nhầm lẫn

| Chính sách | Mốc bắt đầu / hành vi | Hệ quả |
| --- | --- | --- |
| **Expire after write** | Hết hạn sau một khoảng kể từ lần ghi/cập nhật có tính reset expiry | Đọc nhiều không tự kéo dài tuổi entry |
| **Expire after access (idle TTL)** | Hết hạn sau khoảng không có truy cập phù hợp | Hot key có thể tồn tại lâu vì lần đọc tiếp tục kéo dài TTL |
| **Absolute expiration** | Hết hạn khi tới một thời điểm cố định | Phù hợp hạn chót theo lịch hoặc phiên bản phát hành |
| **Refresh after write** | Sau một khoảng, entry đủ điều kiện được làm mới theo quy tắc provider | Không đồng nghĩa hết hạn; có thể còn dùng bản cũ khi refresh |
| **Eviction theo dung lượng** | Entry bị loại do bộ nhớ/chính sách quản lý | Có thể mất trước TTL, thường không phải lỗi |
| **Invalidation** | Chủ động loại bỏ entry khi nguồn thay đổi | Cần thiết khi TTL không đáp ứng giới hạn độ mới |

Ví dụ, dữ liệu danh mục ít thay đổi có thể dùng expire-after-write 10 phút cùng invalidation khi quản trị viên sửa danh mục. Ngược lại, dùng expire-after-access 10 phút cho một hot key có thể khiến bản cũ sống rất lâu nếu không có invalidation hoặc một giới hạn tuổi tuyệt đối.

Với Caffeine, `refreshAfterWrite` hỗ trợ làm mới khi entry đủ điều kiện và được truy cập; nó không nhất thiết chạy background đúng tại giây thứ N nếu không có request. Cần kiểm tra cách provider xử lý bản cũ và lỗi refresh trước khi dùng cho dữ liệu có hạn stale chặt.

## 3. Xử lý đúng ranh giới TTL

Giả sử một backend dùng nguyên tắc “entry hết hạn khi thời lượng đã trôi qua **lớn hơn hoặc bằng** TTL”:

```text
elapsed < ttl  -> hợp lệ về mặt thời gian
elapsed >= ttl -> hết hạn
```

Ranh giới này giúp định nghĩa test rõ ràng. Tuy nhiên hai ranh giới khác cũng quan trọng:

1. **Ranh giới nhìn thấy dữ liệu:** một request đến ngay lúc entry hết hạn có thể miss, load lại hoặc nhận giá trị đang được refresh tùy chính sách.
2. **Ranh giới tác dụng với nguồn:** một update nguồn có thể commit sau khi entry được ghi, làm bản cache lỗi thời **trước khi TTL hết**.

Dùng TTL = 60 giây không có nghĩa dữ liệu “trẻ hơn 60 giây kể từ lần cập nhật cuối ở DB”. Nếu cache nạp bản v1 lúc `t=0`, DB commit v2 lúc `t=0,1 s`, cache có thể trả v1 đến sát `t=60 s` nếu không có invalidation. Độ cũ tính từ thay đổi nguồn khi đó gần 59,9 giây.

**Cần phân biệt:**

- *Entry age*: thời gian kể từ lúc entry được cache ghi/nạp.
- *Source staleness*: thời gian kể từ lúc nguồn có phiên bản mới hơn giá trị đang được trả.
- *Data age*: thời gian kể từ khi thông tin gốc được tạo/cập nhật, có thể khác cả hai giá trị trên.
- *Response age*: thời gian kể từ khi phản hồi được hình thành; các lớp HTTP/CDN có thể có quy tắc tuổi riêng.

Nếu nghiệp vụ yêu cầu “sau commit tối đa 5 giây phải thấy bản mới”, TTL 30 giây đơn thuần là không đủ. Cần event invalidation, version check, hoặc read path có thể xác minh nguồn có thẩm quyền.

## 4. Đồng hồ đơn điệu và đồng hồ lịch khác nhau

Hai cách đo thời gian có mục đích khác nhau:

### 4.1. Monotonic clock: đo khoảng đã trôi qua

Các đồng hồ như `System.nanoTime()` trong Java phù hợp để đo elapsed time. Giá trị không phải Unix timestamp và không mang ý nghĩa ngày tháng. Cách tính thường là:

```java
long start = System.nanoTime();

// ... thao tác cần đo ...

long elapsedNanos = System.nanoTime() - start;
long elapsedMillis =
    java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
```

Không so sánh trực tiếp `System.nanoTime()` với `Instant.now()` hoặc gửi giá trị nanoTime giữa các JVM làm deadline dùng chung. Nguồn gốc/điểm zero của nanoTime là tùy ý và chỉ có ý nghĩa cho khoảng cách thời gian trong ngữ cảnh phù hợp.

**Lợi ích:** các điều chỉnh đồng hồ lịch như đổi giờ hệ thống/NTP thường không làm phép đo elapsed time bị nhảy tương ứng. Đây là lựa chọn hợp lý cho TTL cục bộ và thời gian thực thi.

### 4.2. Wall clock: biểu diễn một thời điểm có ngày tháng

Khi yêu cầu “hết hạn lúc 00:00 UTC” hoặc “khuyến mãi chấm dứt tại một Instant”, cần đồng hồ lịch:

```java
import java.time.Clock;
import java.time.Instant;

Clock clock = Clock.systemUTC();
Instant now = Instant.now(clock);
Instant expiresAt = Instant.parse("2026-12-06T00:00:00Z");

boolean expired = !now.isBefore(expiresAt);
```

Sử dụng `Instant`/UTC cho các mốc trao đổi giữa hệ thống giúp tránh nhập nhằng múi giờ. Nếu quy tắc nghiệp vụ là “nửa đêm theo giờ địa phương”, cần **xác định ZoneId cụ thể**, chuyển mốc lịch sang `Instant` một cách rõ ràng, rồi mới dùng thời điểm đó.

Không dùng `LocalDateTime` không kèm timezone để làm deadline phân tán. Vào ngày chuyển giờ mùa hè ở một số múi giờ, có mốc địa phương không tồn tại hoặc xuất hiện hai lần. Một “ngày địa phương” cũng không luôn dài đúng 24 giờ.

### 4.3. Điều chỉnh NTP và đồng hồ bị nhảy

Wall clock có thể được chỉnh dần, nhảy tiến, nhảy lùi hoặc bị thay bằng cấu hình sai. Điều đó có thể làm deadline tuyệt đối được cho là đến sớm hoặc muộn. Đồng hồ monotonic tránh được nhiều vấn đề này khi đo một thời lượng trong cùng tiến trình, nhưng không giải quyết sự khác nhau giữa các máy và không phải nguồn chân lý về thời gian lịch.

| Nhu cầu | Đồng hồ/cách biểu diễn nên ưu tiên |
| --- | --- |
| Đo latency request | Chênh lệch monotonic time |
| TTL cục bộ 2,5 giây | Duration + ticker/clock đơn điệu của provider |
| Hết hạn vào mốc lịch toàn hệ thống | Instant UTC + nguồn thời gian được quản lý |
| So độ mới giữa nhiều instance | Source revision/version hoặc timestamp có giới hạn sai lệch đã biết |
| Xác thực token có mốc hết hạn | Instant với quy tắc clock skew cụ thể của giao thức |
| Tính TTL còn lại khi qua nhiều tầng | Remaining duration/deadline có mốc tham chiếu đáng tin cậy và biên an toàn |

Không có một loại đồng hồ duy nhất tối ưu cho mọi nhu cầu.

## 5. Sai lệch đồng hồ giữa ứng dụng, Redis và database

Giả sử có ba đồng hồ:

```text
DB clock:     12:00:00
App A clock:  12:00:08  (+8 giây)
Redis clock:  11:59:58  (-2 giây)
```

Nếu App A tính “hết hạn sau 30 giây” bằng thời gian tuyệt đối của chính nó rồi yêu cầu Redis hết hạn ở `12:00:38`, Redis có thể tính remaining duration khác dự kiến vì nhìn thời gian hiện tại là `11:59:58`. Trong ví dụ lý tưởng này, sự chênh lệch 10 giây làm thời lượng tính từ Redis lớn hơn mong muốn.

**Cách giảm một nguồn lỗi:** khi cần TTL tương đối, ưu tiên giao lệnh ghi thời lượng tương đối cho cache server (ví dụ Redis `PX 30000`) để cache server xác định mốc hết hạn từ đồng hồ của nó. Không gửi deadline tuyệt đối do một application clock đang lệch tự tính nếu mục tiêu chỉ là “30 giây kể từ lúc cache xử lý lệnh”.

Tuy nhiên, Redis duy trì thông tin expire theo thời điểm tuyệt đối trên đồng hồ của server; điều chỉnh lớn trên đồng hồ Redis vẫn có thể khiến key bị xem là hết hạn sớm hoặc muộn. Do đó vẫn cần vận hành đồng hồ hệ thống đúng, giám sát NTP và kiểm thử sự cố clock skew nếu ràng buộc độ mới cao.

### Cùng một Instant, khác cách biểu diễn

Các mốc sau biểu diễn cùng một thời điểm:

```text
2026-12-06T00:00:00Z
2026-12-06T07:00:00+07:00
```

Nhưng một chuỗi đơn thuần `2026-12-06 00:00:00` không nêu timezone nên không thể dùng an toàn để so sánh giữa các máy.

### Clock skew không phải chỉ là lỗi hết hạn

Nếu metadata cache chứa `updatedAt` được tạo trên App A còn timestamp source được tạo trên DB B, việc trừ hai thời điểm có thể tạo ra *tuổi dữ liệu âm* hoặc lớn giả tạo. Nếu cần bảo đảm phiên bản, ưu tiên `revision` tăng đơn điệu do nguồn cấp; nếu phải dựa trên timestamp, công bố mức sai lệch tối đa và xử lý trường hợp không biết chắc.

## 6. Đơn vị TTL: giây, mili giây, nano giây

Bảng quy đổi quan trọng:

| Thời lượng | Giây (s) | Mili giây (ms) | Nano giây (ns) |
| --- | ---: | ---: | ---: |
| 1 giây | 1 | 1.000 | 1.000.000.000 |
| 2,5 giây | 2,5 | 2.500 | 2.500.000.000 |
| 1 phút | 60 | 60.000 | 60.000.000.000 |
| 1 giờ | 3.600 | 3.600.000 | 3.600.000.000.000 |
| 1 ngày 24 giờ | 86.400 | 86.400.000 | 86.400.000.000.000 |

Với cấu hình kiểu `ttl: 300`, nếu không có schema nói rõ đơn vị, ba developer có thể hiểu là 300 ms, 300 s hoặc 300 phút. Hậu quả có thể là cache gần như không hit, hoặc giữ giá trị sai lâu hơn hàng nghìn lần.

**Quy ước khuyến nghị:** ở biên cấu hình và hàm Java, dùng kiểu thời lượng như `java.time.Duration` hoặc một chuỗi có đơn vị rõ ràng; chỉ chuyển sang đơn vị provider **tại chỗ gọi API**.

```java
import java.time.Duration;

Duration ttl = Duration.ofMillis(2_500);
long ttlMillis = ttl.toMillis();  // 2500
long ttlSeconds = ttl.getSeconds(); // 2 (bỏ phần lẻ)
```

Lệnh `getSeconds()` hoặc `toSeconds()` không giữ được phần lẻ của TTL. Không dùng “lấy số giây” rồi tưởng rằng một TTL 2,5 giây vẫn chính xác.

### Rủi ro làm tròn

Giả sử yêu cầu TTL tối đa 2,5 giây, nhưng provider chỉ nhận **số giây nguyên**:

- Đổi thành 2 giây bằng cách cắt phần lẻ: hết hạn **sớm hơn** dự kiến.
- Làm tròn lên 3 giây: có thể phục vụ dữ liệu cũ thêm 0,5 giây, **vi phạm** một giới hạn trên 2,5 giây.
- Dùng API hỗ trợ mili giây: giữ được 2.500 ms ở độ phân giải thích hợp.

Khi backend không đủ độ phân giải, phải chọn quy tắc làm tròn dựa trên **hợp đồng nghiệp vụ**, không dựa vào sự tiện dụng. Với freshness hard limit, không được âm thầm làm tròn lên quá hạn. Với yêu cầu lưu tối thiểu, làm tròn xuống có thể không đạt mục đích.

### Rủi ro overflow

30 ngày tính bằng mili giây:

\[
30 \times 24 \times 60 \times 60 \times 1000 = 2\,592\,000\,000\text{ ms}
\]

Giá trị này lớn hơn giới hạn `int` có dấu 32 bit (2.147.483.647). Đoạn code kiểu `int timeoutMs = 30 * 24 * 60 * 60 * 1000;` có thể bị overflow ở phép toán số nguyên trước khi kết quả được lưu. Dùng `Duration`/`long` và kiểm tra giới hạn backend:

```java
Duration ttl = Duration.ofDays(30);
long millis = ttl.toMillis();    // 2592000000L
```

Thời lượng quá lớn vẫn có thể tràn khi đổi sang nano giây, cộng deadline hoặc đi qua SDK giới hạn số nhỏ hơn. Cần validate khoảng cho phép, không chỉ đổi `int` sang `long`.

## 7. Redis: EX, PX, EXAT, PXAT và giá trị TTL trả về

Redis có nhiều cách diễn đạt hạn tồn tại, ví dụ:

```redis
SET cache:product:t42:p17 "payload-v28" EX 30
SET cache:product:t42:p18 "payload-v17" PX 2500
EXPIRE cache:product:t42:p17 60
PEXPIRE cache:product:t42:p18 5000
```

Ý nghĩa chính:

| Lệnh / tùy chọn | Ý nghĩa |
| --- | --- |
| `SET ... EX 30` | Đặt thời gian hết hạn tương đối 30 **giây** |
| `SET ... PX 2500` | Đặt thời gian hết hạn tương đối 2.500 **mili giây** |
| `EXPIRE key 60` | Đặt TTL theo **giây** cho key đang tồn tại |
| `PEXPIRE key 5000` | Đặt TTL theo **mili giây** |
| `EXAT` hoặc `EXPIREAT` | Hết hạn tại timestamp Unix theo **giây** |
| `PXAT` hoặc `PEXPIREAT` | Hết hạn tại timestamp Unix theo **mili giây** |

Nếu mục tiêu là lưu trong khoảng 2,5 giây, dùng `PX 2500` hoặc API client diễn đạt duration phù hợp. Nếu mục tiêu là hết hạn vào thời điểm tuyệt đối đã được xác định rõ, `EXAT/PXAT` có thể phù hợp nhưng cần tính đúng timestamp và độ tin cậy của đồng hồ.

### Đọc TTL còn lại

```redis
TTL cache:product:t42:p17
PTTL cache:product:t42:p18
```

Giá trị trả về có ý nghĩa:

- Số không âm: thời lượng còn lại, với `TTL` theo giây và `PTTL` theo mili giây.
- `-1`: key còn tồn tại nhưng **không được đặt expiry**.
- `-2`: key **không tồn tại** (có thể đã hết hạn hoặc bị xóa).

Không nhầm `-1` với “còn 1 giây” hoặc `-2` với “còn 2 giây”. `TTL` có độ phân giải theo giây, không đủ để xác minh một hạn mức 100–500 ms; nên dùng `PTTL` khi cần xem thời gian còn lại ở mức mili giây. Ngay cả `PTTL` cũng là kết quả tại **thời điểm Redis xử lý lệnh**, không phải bảo đảm thời gian còn lại khi request đến người dùng.

### Cạm bẫy khi đặt TTL bằng 0

Đừng kỳ vọng `SET key value EX 0` tạo một entry “hết hạn ngay” theo mọi client/phiên bản. Với Redis, expire time không dương trong tùy chọn `SET EX/PX` là không hợp lệ; các API đặt expire riêng có semantics khác nhau tùy lệnh. Hãy xác định trước trong domain:

- TTL = 0 có nghĩa **không cache**, xóa ngay, hay không cho phép cấu hình?
- TTL âm bị từ chối như lỗi validation hay được dùng làm sentinel riêng?
- Không có TTL (cache vô hạn) có được phép hay không?

Cách an toàn thường là **từ chối TTL không dương** khi API yêu cầu thời hạn hữu hạn, hoặc chủ động bỏ qua thao tác cache theo policy. Không để số 0/âm đi ngẫu nhiên vào backend.

## 8. Caffeine: ticker và expire-after-write

Caffeine cache cục bộ trong JVM hỗ trợ giới hạn tuổi entry theo thời lượng. Cấu hình minh họa:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMillis(2_500))
    .build();

cache.put("product:t42:p17", "payload-v28");
```

**Đặc điểm cần hiểu:**

1. Với expire-after-write, các lần `getIfPresent` không tự kéo dài TTL.
2. Khi hết hạn, lookup được thực hiện theo cơ chế của Caffeine; thao tác dọn bộ nhớ có thể xảy ra vào thời điểm khác.
3. `expireAfterAccess` có semantics khác và có thể kéo dài sự tồn tại của hot key khi liên tục được đọc.
4. TTL cục bộ không tự đồng bộ với Redis hoặc những JVM khác. Cùng một key nạp tại các instance khác thời điểm sẽ có ranh giới hết hạn khác nhau.
5. Caffeine sử dụng ticker phù hợp để tính khoảng elapsed, tránh phải tự ghép các timestamp wall-clock khi chỉ cần TTL tương đối.

Trong ứng dụng có cache nhiều tầng, mục tiêu độ mới là của **giá trị được trả**, không phải chỉ của từng entry riêng lẻ.

### Kiểm thử ranh giới TTL mà không ngủ chờ

Có thể truyền ticker kiểm soát được vào Caffeine để mô phỏng thời gian chính xác:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong nanos = new AtomicLong(0L);

Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(nanos::get)
    .expireAfterWrite(Duration.ofMillis(2_500))
    .build();

cache.put("k", "v");

nanos.set(Duration.ofMillis(2_499).toNanos());
assertEquals("v", cache.getIfPresent("k"));

nanos.set(Duration.ofMillis(2_500).toNanos());
assertNull(cache.getIfPresent("k"));
```

Đoạn code là phần minh họa để đặt **trong một test JUnit** có dependency Caffeine/JUnit tương ứng; không phải file Java độc lập có thể chạy trực tiếp. Nó không cần `Thread.sleep()` nên không phụ thuộc tốc độ máy. Ticker giả lập chỉ sử dụng cho cache đang kiểm thử, không dùng làm đồng hồ toàn hệ thống.

## 9. Spring Cache: TTL được cấu hình ở CacheManager/provider

Ví dụ:

```java
@Cacheable(cacheNames = "product-details", key = "#tenantId + ':' + #productId")
public ProductDto getProduct(String tenantId, String productId) {
    return repository.load(tenantId, productId);
}
```

`@Cacheable` xác định **có cache lời gọi**; annotation này không tự quy định một TTL chung cho tất cả provider. TTL phụ thuộc `CacheManager` và cache implementation. Đoạn key chỉ là minh họa, vẫn phải thêm mọi trường làm thay đổi kết quả và kiểm soát authorization.

Cấu hình Caffeine CacheManager ví dụ:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.caffeine.CaffeineCacheManager;

CaffeineCacheManager manager = new CaffeineCacheManager("product-details");
manager.setCaffeine(Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30)));
```

Một cấu hình Spring Data Redis CacheManager có thể dùng `RedisCacheConfiguration.entryTtl(Duration)` theo phiên bản thư viện đang triển khai:

```java
import java.time.Duration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;

RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMillis(2_500));
```

Đây là các mảnh cấu hình minh họa; cần tích hợp đúng bean, serialization, tên cache, phiên bản thư viện và môi trường ứng dụng. Không suy ra mọi backend đều có cùng độ phân giải hoặc làm tròn thời gian từ việc cùng dùng kiểu `Duration`.

**Kiểm tra thực tế:** sau khi ghi key qua Spring, đọc `PTTL` trực tiếp từ Redis để xác minh số mili giây còn lại (sẽ thấp hơn giá trị cài đặt do thời gian đã trôi qua). Nếu `PTTL = -1`, key đang không có expiry; cần kiểm tra chính xác cache name và cách tạo key của Spring.

## 10. Nhiều tầng cache có thể cộng dồn tuổi dữ liệu

Đây là một lỗi thiết kế đặc biệt dễ bỏ sót với Caffeine L1 và Redis L2.

Giả sử cả hai tầng đều có TTL 10 giây theo **thời điểm từng tầng nạp giá trị**:

```text
t = 0s    Redis L2 lưu sản phẩm v1 (hết hạn tại t=10s)
t = 1s    DB commit sản phẩm v2, nhưng invalidation bị mất
t = 9s    Caffeine L1 miss, đọc v1 còn hợp lệ theo TTL Redis
          L1 lưu v1 với TTL riêng 10s (hết hạn tại t=19s)
t = 10s   Redis L2 hết hạn v1
t = 18s   L1 vẫn có thể phục vụ v1
t = 19s   L1 hết hạn
```

Khi đó dữ liệu v1 có thể tiếp tục được trả gần 18 giây sau lúc DB commit v2, dù **mỗi tầng đều có TTL 10 giây**.

**Nguyên nhân:** mỗi tầng bắt đầu tính TTL từ một thời điểm khác nhau; TTL cục bộ được “cấp lại” khi L1 nạp từ L2.

### Chặn việc kéo dài thời gian hiệu lực qua các tầng

Một phương án là L2 cung cấp **remaining TTL** hoặc metadata về deadline; khi nạp lên L1, L1 dùng TTL nhỏ hơn hoặc bằng ngân sách còn lại sau khi trừ thời gian truyền và biên an toàn.

\[
TTL_{L1} \leq \min(TTL_{L1,\text{max}},\ TTL_{L2,\text{remaining}} - \text{safety margin})
\]

Nếu TTL còn lại không dương, bỏ qua việc cache tại L1. Việc lấy `PTTL` và đọc giá trị Redis bằng các lệnh riêng có thể gặp race; nếu tính đúng đắn cần độ chặt cao, phải thiết kế thao tác đọc giá trị và expiry/phiên bản nhất quán phù hợp.

Hơn nữa, **remaining TTL của L2 không bảo đảm nguồn chưa đổi**. Đối với cam kết “sau DB commit tối đa 5 giây mọi nơi dùng bản mới”, vẫn cần invalidation/version, giới hạn stale theo nguồn và xác minh giữa các instance. Không coi công thức trên là bảo đảm nhất quán mạnh độc lập.

## 11. TTL tương đối và deadline tuyệt đối trong nhiều hệ thống

Giả sử nghiệp vụ yêu cầu một mã ưu đãi hết hiệu lực vào **00:00 ngày 1/1 theo múi giờ của thị trường**. Nếu mọi instance đặt TTL = 24 giờ tại thời điểm load, entry được load buổi tối hôm trước có thể sống quá hạn ưu đãi. Trong trường hợp này, cần deadline theo lịch được tính từ đúng `ZoneId` và chuyển thành `Instant`.

Ngược lại, với cache “giữ trong 30 giây kể từ lúc ghi Redis”, TTL tương đối `PX 30000` thường phù hợp và tránh phụ thuộc trực tiếp vào clock của ứng dụng gửi lệnh.

| Yêu cầu | Biểu diễn dễ kiểm soát |
| --- | --- |
| “Entry tồn tại tối đa 2,5 giây sau khi lưu” | Duration tương đối 2.500 ms |
| “Hết hạn tại 00:00 UTC” | Instant / Unix timestamp có đơn vị rõ |
| “Hết hạn cuối ngày của thị trường X” | Local date + ZoneId + quy tắc lịch, rồi chuyển Instant |
| “Sau DB commit 5 giây phải thấy bản mới” | Freshness contract dựa nguồn, version/invalidation, không chỉ TTL |
| “Không giữ key ít truy cập quá 10 phút” | Expire-after-access nếu đó thật sự là điều kiện mong muốn |
| “Làm mới sau 1 phút nhưng tạm trả bản cũ” | Refresh policy kèm giới hạn stale riêng |

Khi dùng deadline tuyệt đối từ ứng dụng gửi tới Redis, phải tính ảnh hưởng sai lệch clock giữa nơi tạo deadline và server. Với thời điểm nghiệp vụ bất biến, nên dùng mốc UTC được cung cấp/tính từ nguồn thời gian có thẩm quyền, đồng thời xác định rõ cách xử lý clock skew.

## 12. Giới hạn độ mới, TTL và refresh khác nhau

**TTL là chính sách giữ một entry**; **freshness contract là điều kiện về độ đúng của dữ liệu đối với nguồn**. Chúng liên quan nhưng không giống nhau.

Xét hai cấu hình:

**Cấu hình A:** `expireAfterWrite = 30s`. Nếu DB đổi sau khi cache put 1 giây, bản cache có thể còn được dùng đến gần 29 giây nữa trừ khi invalidate.

**Cấu hình B:** `refreshAfterWrite = 30s`, nhưng refresh chậm hoặc thất bại. Tùy cơ chế, ứng dụng có thể tiếp tục dùng bản cũ sau mốc 30 giây; refresh không mặc nhiên là ngưỡng cấm stale.

Vì vậy nên viết hợp đồng như:

> Sau khi quản trị viên cập nhật cấu hình được DB xác nhận thành công, các request đọc mới ở bất kỳ replica nào phải thấy phiên bản mới trong tối đa 5 giây; khi không xác minh được độ mới, không phục vụ bản quá hạn.

Từ hợp đồng đó mới thiết kế:

1. Invalidation/event khi nguồn đổi.
2. Version hoặc generation để ngăn loader cũ ghi bản stale trở lại.
3. TTL như một lớp dự phòng và giới hạn dung lượng.
4. Retry, cảnh báo và read fallback cho trường hợp mất event.
5. Phép đo độ trễ thực tế từ commit tới lúc reader không còn thấy bản cũ.

### Stale-while-revalidate và stale-if-error

Một số thiết kế cho phép trả giá trị đã qua ngưỡng refresh trong lúc nạp mới hoặc khi nguồn bị lỗi. Cần định nghĩa **hai hạn mức khác nhau**:

- *Thời gian entry được xem là fresh*.
- *Thời gian tối đa còn được phép trả stale*.

Nếu stale fallback chạy không giới hạn khi Redis/DB gặp sự cố, dữ liệu có thể cũ hàng giờ dù TTL quảng bá là “60 giây”. Không áp dụng stale fallback cho quyết định thanh toán/tồn kho yêu cầu nguồn có thẩm quyền, trừ khi nghiệp vụ đã thiết kế cơ chế nhất quán phù hợp.

## 13. Các trường hợp biên cần quy định trước

| Trường hợp | Câu hỏi thiết kế | Hướng xử lý |
| --- | --- | --- |
| TTL = 0 | Không cache hay xóa ngay? | Quy định tường minh, validate trước khi gọi provider |
| TTL âm | Là sentinel hay cấu hình lỗi? | Không đưa qua API expiry không kiểm soát |
| TTL nhỏ hơn độ phân giải | 500 µs tới backend chỉ hỗ trợ ms sẽ ra sao? | Reject/bypass hoặc làm tròn có kiểm soát; không âm thầm đổi nghĩa |
| TTL rất lớn | Có overflow, không giới hạn bộ nhớ hay không? | Giới hạn duration, kiểm tra provider và eviction |
| Nạp từ nguồn mất 3 giây | TTL bắt đầu khi fetch bắt đầu hay lúc cache put? | Ghi rõ mốc của provider, đo độ mới từ nguồn |
| Entry bị eviction trước TTL | Có phải bug? | Thường bình thường; đo miss/load và capacity |
| Redis trả `PTTL = -1` | Giá trị có tồn tại mãi? | Đang không có expiry; kiểm tra policy |
| Redis trả `PTTL = -2` | Key đã mất vì lý do gì? | Có thể hết hạn, xóa hoặc chưa từng tồn tại; xem event |
| Source update sát ranh giới expire | Loader trước/sau update lấy bản nào? | Dùng version và kiểm thử race |
| Restart một instance | Deadline cục bộ mất, cache được nạp lại | Không tái dùng nanoTime cũ; bảo vệ source freshness |
| Thay đổi múi giờ hệ thống | Hạn lịch có dịch không? | Dùng ZoneId/Instant rõ ràng, không dựa timezone mặc định |
| Đồng hồ Redis nhảy | Expire có thể sớm/muộn? | Đồng bộ/giám sát clock; không dùng TTL làm cơ chế nhất quán duy nhất |

**Đặc biệt với negative caching:** cache kết quả “không tồn tại” trong 10 giây vẫn là một entry có độ mới. Nếu entity được tạo sau 1 giây, người đọc có thể tiếp tục nhận “không tồn tại” nếu không invalidate; TTL không tự biết dữ liệu nguồn vừa được thêm.

## 14. Chống stampede khi nhiều TTL kết thúc cùng lúc

Một đợt warm-up có thể nạp 20.000 key vào Redis trong vài giây và đặt tất cả TTL = 60 giây. Sau 60 giây, rất nhiều key có thể hết hạn gần cùng thời điểm, làm số request truy cập DB tăng đột biến.

Giải pháp có thể gồm:

- **TTL jitter:** rải thời gian hết hạn để tránh đồng loạt miss. Nếu độ mới có *hard upper bound*, dùng jitter giảm TTL (ví dụ giảm ngẫu nhiên tối đa 10%) thay vì kéo dài vượt giới hạn.
- **Single-flight:** gom các cache miss cùng key thành một lần nạp tại một instance.
- **Phối hợp giữa nhiều instance:** khi cần, dùng cơ chế coalescing phân tán có deadline và chống ghi phiên bản cũ; Redis chung không tự gom mọi DB load của các app.
- **Refresh có giới hạn concurrency:** nạp lại hot key trước ranh giới mà không dồn quá tải lên nguồn.
- **Admission/capacity planning:** tránh cache mọi key độc nhất vốn không được đọc lại.
- **Graceful degradation:** trả stale chỉ khi nghiệp vụ cho phép, nếu không phải xử lý lỗi/bypass phù hợp.

TTL jitter là công cụ điều phối tải, **không sửa lỗi clock skew, key thiếu thành phần hoặc invalidation bị mất**.

## 15. Thiết kế cấu hình TTL an toàn trong ứng dụng

Nên định nghĩa config với **đơn vị và giới hạn rõ ràng**, ví dụ:

```yaml
cachePolicy:
  productDetailsTtl: "PT30S"
  categoryListTtl: "PT5M"
  shortLookupTtl: "PT2.5S"
```

Các giá trị trên dùng định dạng ISO-8601 của `Duration`, tránh chuỗi số không có đơn vị. Khi parse phải validate theo từng nhóm dữ liệu:

```java
import java.time.Duration;

public static Duration validateTtl(String configured) {
    Duration ttl = Duration.parse(configured);
    Duration max = Duration.ofDays(7);

    if (ttl.isZero() || ttl.isNegative() || ttl.compareTo(max) > 0) {
        throw new IllegalArgumentException("TTL must be > 0 and <= 7 days");
    }
    return ttl;
}
```

Giới hạn 7 ngày trong ví dụ là **quy tắc minh họa**, không phải khuyến cáo phổ quát. Hãy chọn giá trị theo freshness, tải nguồn và dung lượng thực tế.

Một khi có `Duration`, tránh truyền những số `long` không ghi tên đơn vị qua nhiều lớp:

```java
// Dễ nhầm: caller không biết 30000 nghĩa là ms hay s.
cacheStore.put(key, value, 30000);

// Rõ hơn: API nhận duration.
cacheStore.put(key, value, Duration.ofSeconds(30));
```

Nếu không thể thay chữ ký method, dùng tên kiểu/biến có đơn vị tường minh như `ttlMillis`, kiểm tra bounds trước khi chuyển sang SDK. Cũng cần có test để phát hiện thay đổi default TTL của provider khi nâng cấp thư viện.

## 16. Kiểm thử thời gian theo cách xác định được

Test thời gian dựa vào `Thread.sleep(2500)` thường chậm và có thể không ổn định khi CI tải cao. Để kiểm thử chính xác:

1. Dùng **fake ticker** cho TTL cục bộ, như ví dụ Caffeine ở phần 8.
2. Inject `java.time.Clock` cho business deadline và kiểm thử nhiều mốc khác nhau.
3. Dùng Redis thực trong integration test để kiểm tra `EX/PX`, `TTL/PTTL`, round-trip và semantics thực tế; không suy kết quả từ fake Caffeine sang Redis.
4. Kiểm thử tình huống **clock skew** giữa application và Redis nếu có logic absolute deadline.
5. Kiểm thử cả load–update–invalidate race và nhiều tầng cache.

### Ma trận test gợi ý

| Test | Bước kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Ranh giới 2.500 ms | Lookup ở 2.499 ms và 2.500 ms với fake ticker | Trước ranh giới hit, tại ranh giới expired theo policy |
| Đổi 2,5 s sang Redis | Ghi qua `PX 2500`; đo `PTTL` ngay sau ghi | Gần 2.500 ms trừ elapsed; không bị cắt xuống 2 giây |
| Cấu hình TTL 0/âm | Validate cấu hình | Từ chối hoặc xử lý tường minh theo hợp đồng |
| TTL 30 ngày | Đổi sang ms bằng kiểu long | Không overflow kiểu int |
| Absolute deadline | Dùng các `Clock.fixed` ở trước/đúng/sau deadline | Kết quả nhất quán tại ranh giới |
| Múi giờ | Tính cùng Instant dưới UTC và +07:00 | Cùng mốc toàn cục |
| Local midnight | Kiểm thử ZoneId có DST | Không mặc định mọi ngày dài 24 giờ |
| NTP/clock skew | App clock lệch +10 s khi gửi absolute expiry | Phát hiện chênh lệch hoặc dùng lệnh relative khi phù hợp |
| Nhiều tầng L1/L2 | L1 nạp khi L2 gần hết hạn | L1 không được gia hạn quá budget còn lại |
| Refresh lỗi | Giả lập load chậm/throw | Không trả stale quá hạn nghiệp vụ |
| Ghi nguồn lúc cache sắp expire | DB commit phiên bản mới trong lúc load cũ | Không ghi lùi, reader nhận version phù hợp |
| Mất event invalidation | Một instance L1 không nhận update | Có fallback/version check đáp ứng SLO |
| Eviction trước TTL | Ép capacity đầy | Request có thể miss nhưng không trả giá trị sai |

### Bẫy kiểm thử bằng thời gian thực

Không yêu cầu Redis `PTTL` luôn trả chính xác đúng 2.500 ngay sau `SET`: thời gian mạng và xử lý đã tiêu tốn một phần. Trong integration test, dùng khoảng dung sai có căn cứ, và kiểm tra `PTTL` giảm theo thời gian thay vì so tuyệt đối tại từng mili giây.

Nếu kiểm tra hard deadline, cần cách tạo clock/snapshot xác định được và không suy từ một phép đo timing ngẫu nhiên dưới tải CI.

## 17. Đo hiệu quả TTL trong vận hành

Để thiết kế TTL đúng, phải biết vừa **hiệu quả cache**, vừa **mức độ stale của dữ liệu được trả**.

| Metric | Cần trả lời điều gì? |
| --- | --- |
| `cache_hit_total`, `cache_miss_total` | TTL đang giúp tái sử dụng được bao nhiêu lượt đọc? |
| `cache_expiration_total` | Có bao nhiêu entry hết hạn theo thời gian? |
| `cache_eviction_total` | Bao nhiêu entry bị loại do dung lượng trước khi TTL hết? |
| `cache_load_duration_seconds` | Một miss tạo bao nhiêu độ trễ và tải nguồn? |
| `cache_refresh_failures_total` | Có bao nhiêu lần làm mới thất bại? |
| `cache_stale_served_total` | Có bao nhiêu lần trả bản đã cũ so với nguồn? |
| `cache_stale_age_seconds` | Bản cũ được trả bao lâu sau khi nguồn thay đổi? |
| `cache_clock_offset_seconds` | Máy nào có sai lệch đồng hồ đáng kể so với nguồn đồng bộ? |
| `cache_l1_l2_ttl_gap_seconds` | L1 có kéo dài thời hạn so với L2 hay không? |
| `cache_memory_bytes` | TTL dài có khiến working set vượt ngân sách bộ nhớ? |

Một số metric cần instrument ở service hoặc probe riêng; chúng không tự xuất hiện đầy đủ trong mọi CacheManager. Đừng gắn raw cache key hoặc dữ liệu người dùng vào metric label; cardinality cao gây quá tải hệ thống quan sát và có nguy cơ lộ thông tin.

### Cách đánh giá cấu hình

- So sánh các mức TTL trên traffic tương đương, đo hit rate, p95/p99 latency, DB/API QPS và bộ nhớ.
- Thử trên cache lạnh, khi nhiều entry hết hạn đồng loạt và khi nguồn cập nhật trong khoảng TTL.
- Đo độ trễ từ **nguồn commit** tới **lần cuối còn thấy bản cũ**, bao gồm mọi instance và các tầng cache.
- Theo dõi clock skew của host và tuổi bản ghi theo revision/metadata đáng tin cậy.
- Không chọn TTL chỉ vì hit rate tăng; một TTL dài có thể cải thiện hit rate nhưng làm vi phạm freshness.

## 18. Bài tập tình huống: tìm lỗi trong cấu hình TTL

Một dịch vụ có cấu hình:

- Redis L2 lưu danh mục với TTL 10 giây.
- Caffeine L1 trên mỗi replica cũng expire-after-write 10 giây.
- Khi miss L1 ở `t=9 s`, ứng dụng đọc từ Redis và tự cấp 10 giây cho bản sao L1.
- DB commit danh mục v2 ở `t=1 s` nhưng sự kiện invalidation bị mất.
- Một module khác chuyển thời lượng `2.500 ms` sang giây nguyên rồi gọi `EXPIRE`.
- Một service gửi hạn `EXAT` bằng timestamp từ đồng hồ ứng dụng đang nhanh hơn Redis 8 giây.
- Hợp đồng nghiệp vụ: bản mới phải hiển thị trong vòng 5 giây sau DB commit.

**Câu hỏi:**

1. Vì sao hai TTL 10 giây không bảo đảm dữ liệu cũ biến mất trong 10 giây sau commit?
2. Nếu L1 tiếp tục trả v1 gần `t=19 s`, độ trễ stale từ commit v2 khoảng bao nhiêu?
3. Điều gì xảy ra khi chuyển `2.500 ms` sang số giây nguyên? Dùng API Redis nào phù hợp hơn?
4. Khi client nhanh hơn Redis 8 giây, deadline tuyệt đối từ client có thể sai lệch ra sao?
5. Phải bổ sung những cơ chế nào để đáp ứng giới hạn 5 giây, kể cả khi mất event?
6. Hãy đề xuất ba test thời gian và năm metric để xác minh phương án sửa.

### Gợi ý đối chiếu

- **TTL nhiều tầng:** L1 bắt đầu một chu kỳ 10 giây mới ở `t=9 s`, làm bản v1 tồn tại tới gần `t=19 s` dù Redis hết hạn lúc `t=10 s`.
- **Stale age:** nếu nguồn commit v2 lúc `t=1 s`, bản v1 trả sát `t=19 s` có độ cũ gần **18 giây**, vượt hợp đồng 5 giây.
- **Đơn vị:** 2.500 ms thành 2 giây khi cắt phần lẻ; `PX 2500` hoặc `PEXPIRE 2500` biểu diễn chính xác hơn yêu cầu tính theo mili giây.
- **Clock skew:** deadline tuyệt đối được tính trên client nhanh hơn có thể khiến Redis cho key tồn tại lâu hơn dự kiến. Với TTL tương đối, ưu tiên lệnh `PX` tại Redis; với deadline nghiệp vụ, cần đồng hồ/mốc được quản lý.
- **Độ mới 5 giây:** cần invalidation đáng tin cậy, kiểm tra version/generation hoặc đường đọc xác minh nguồn sau ngưỡng, đồng thời bảo vệ loader cũ và mọi L1. Dùng TTL phù hợp làm lớp dự phòng; nếu không thể chứng minh độ mới thì bypass cache hoặc trả lỗi theo hợp đồng.
- **Test:** fake ticker ở sát ranh giới, mô phỏng L1 lấy giá trị khi L2 gần expire, kiểm thử mất event/đồng hồ lệch và race ghi nguồn. **Metric:** stale age, stale-served, invalidation lag, clock offset, L1/L2 TTL gap, hit/miss và DB QPS.

## 19. Checklist trước khi đưa TTL vào production

- [ ] Đã ghi TTL là thời lượng hay deadline tuyệt đối, kèm đơn vị và mốc bắt đầu tính.
- [ ] Đã chọn đúng expire-after-write, expire-after-access hoặc refresh theo nhu cầu thực.
- [ ] Đã định nghĩa cách xử lý TTL 0, âm, quá nhỏ, quá lớn và nguy cơ overflow.
- [ ] Không dùng `int` hoặc số không có tên đơn vị qua nhiều lớp ứng dụng.
- [ ] Đã xác nhận API/provider nhận giây, mili giây hay timestamp Unix.
- [ ] Đã phân biệt monotonic elapsed time với wall-clock/Instant cho mốc lịch.
- [ ] Đã kiểm tra clock synchronization giữa DB, ứng dụng và Redis, đặc biệt với absolute deadline.
- [ ] Đã có quy tắc TTL nhiều tầng để tránh cấp lại toàn bộ thời gian cho bản sao cũ.
- [ ] Đã xác định freshness contract từ thời điểm nguồn thay đổi, không chỉ từ lúc cache put.
- [ ] Đã thiết kế invalidation/version phù hợp với nguồn và mọi replica.
- [ ] Đã quy định rõ refresh/stale fallback có thể phục vụ dữ liệu cũ tối đa bao lâu.
- [ ] Đã kiểm thử ranh giới thời gian bằng ticker/Clock giả lập và backend thực.
- [ ] Đã thử tình huống hàng loạt key hết hạn, cache stampede và lỗi upstream.
- [ ] Đã đo cả độ trễ, tải nguồn, bộ nhớ và stale age trong điều kiện vận hành.

## Kết luận

TTL là một **khoảng thời gian có đơn vị và điểm bắt đầu cụ thể**; hết hạn tuyệt đối là một **mốc thời gian cần đồng hồ và múi giờ được hiểu thống nhất**. Lỗi ở ranh giới, đổi giây/mili giây, clock skew hoặc cấp lại TTL giữa các tầng có thể khiến cache trả dữ liệu cũ lâu hơn nhiều so với cấu hình nhìn thấy.

Khi áp dụng Caffeine, Redis và Spring Cache, hãy dùng `Duration` và monotonic ticker cho elapsed time, `Instant` cho deadline lịch, kiểm chứng lệnh expire đúng đơn vị và giữ một hợp đồng độ mới độc lập với TTL. Kết hợp invalidation, version/fencing, kiểm soát refresh và đo stale age để cache thực sự giảm độ trễ, tải nguồn và sử dụng dung lượng hiệu quả mà vẫn bảo đảm tính đúng đắn.
