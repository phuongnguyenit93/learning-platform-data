# TTL và loại bỏ dữ liệu: trách nhiệm bổ sung ngoài adapter Map mặc định

Spring Data KeyValue cung cấp abstraction để lưu, đọc, tìm và xóa entity theo keyspace cùng ID. Adapter Map mặc định giữ dữ liệu trong bộ nhớ, nhưng không tự cung cấp chính sách time-to-live (TTL), bộ lập lịch xóa entry hết hạn hoặc eviction theo giới hạn dung lượng. Nếu ứng dụng cần dữ liệu tự hết hạn, chẳng hạn session tạm, mã xác nhận hoặc cache, nhóm trách nhiệm này phải được bổ sung ở tầng ứng dụng, custom adapter hoặc backend có hỗ trợ TTL.

Khi thiết kế TTL, cần tách ba khái niệm: **hết hạn logic** (entry không còn hợp lệ), **xóa vật lý** (entry được loại khỏi store) và **eviction** (loại bỏ entry theo chính sách quản lý bộ nhớ). Một entry có thể đã hết hạn nhưng vẫn chiếm bộ nhớ nếu chưa được xóa vật lý. Ngược lại, eviction có thể loại một entry trước thời điểm TTL kết thúc.

## 1. Adapter Map mặc định không tự có TTL

`MapKeyValueAdapter` lưu value theo keyspace và ID trong một cấu trúc Map trong bộ nhớ. Các thao tác KeyValue cơ bản như `put`, `get`, `contains` và `delete` không nhận tham số TTL. Vì vậy, chỉ lưu một entity qua repository hoặc `KeyValueTemplate` không khiến entry tự biến mất sau một khoảng thời gian.

Ví dụ:

```java
repository.save(session);
```

Lệnh này lưu entity theo mapping hiện tại. Nếu entity có trường `expiresAt`, trường đó chỉ là dữ liệu của entity; adapter Map không tự hiểu đó là thời điểm cần xóa. Nếu ứng dụng gọi `findById` sau thời điểm đó, entry vẫn có thể được trả về trừ khi một lớp khác kiểm tra thời hạn.

Đây là điểm quan trọng khi dùng Map cho cache hoặc dữ liệu tạm: TTL phải được thực thi ở một nơi xác định và mọi đường đọc phải tuân thủ cùng chính sách.

## 2. Phân biệt TTL, expiration và eviction

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| TTL | Khoảng thời gian một entry được phép tồn tại kể từ mốc bắt đầu được chọn | Session có TTL 30 phút sau lần đăng nhập. |
| Expiration | Thời điểm entry không còn hợp lệ | `expiresAt` đã tới hoặc đã qua. |
| Lazy expiration | Chỉ kiểm tra và xóa entry khi có thao tác truy cập | `get` gặp entry hết hạn thì loại bỏ rồi trả về không tìm thấy. |
| Scheduled cleanup | Một tác vụ định kỳ quét và xóa entry hết hạn | Mỗi phút chạy một lần để thu hồi bộ nhớ. |
| Eviction | Loại entry theo chính sách khác, thường nhằm giới hạn bộ nhớ | Xóa entry ít được dùng khi cache vượt dung lượng. |

TTL trả lời câu hỏi “dữ liệu còn hợp lệ bao lâu?”. Eviction trả lời câu hỏi “khi cần giải phóng bộ nhớ, entry nào bị loại?”. Một hệ thống có thể cần cả hai.

## 3. Xác định chính sách TTL trước khi triển khai

Trước khi viết code, hãy xác định các quy tắc:

- TTL áp dụng mặc định cho mọi entry hay chỉ một số keyspace?
- Có cho phép override TTL theo từng entity không?
- TTL bắt đầu từ lúc tạo, lần cập nhật gần nhất hay lần truy cập gần nhất?
- Khi cập nhật entity, thời hạn được giữ nguyên hay được làm mới?
- TTL null có nghĩa là không hết hạn hay dùng TTL mặc định?
- TTL bằng zero có nghĩa là hết hạn ngay hay không giới hạn?
- TTL âm bị từ chối hay được diễn giải theo một quy tắc khác?
- Entry hết hạn được xóa ngay khi đọc hay chờ tác vụ cleanup?

Một chính sách đơn giản, dễ kiểm thử có thể là:

| Đầu vào | Quy tắc ví dụ |
|---|---|
| TTL dương | Hết hạn sau khoảng thời gian đã chọn. |
| TTL null | Dùng TTL mặc định của keyspace hoặc không hết hạn, tùy cấu hình đã công bố. |
| TTL bằng zero | Không lưu entry hoặc xem entry hết hạn ngay. |
| TTL âm | Từ chối bằng `IllegalArgumentException`. |
| Update entry | Tính lại `expiresAt` từ thời điểm update nếu nghiệp vụ yêu cầu refresh TTL. |

Đây là chính sách do ứng dụng chọn, không phải quy tắc có sẵn của `MapKeyValueAdapter`. Hãy ghi rõ semantics để service, test và các adapter khác hiểu giống nhau.

## 4. Lưu thời điểm hết hạn cùng value

Một cách triển khai phổ biến là bọc value trong một envelope có thêm thời điểm hết hạn:

```java
import java.time.Instant;

final class ExpiringValue {

    private final Object value;
    private final Instant expiresAt;

    ExpiringValue(Object value, Instant expiresAt) {
        this.value = value;
        this.expiresAt = expiresAt;
    }

    Object value() {
        return value;
    }

    boolean isExpired(Instant now) {
        return expiresAt != null && !now.isBefore(expiresAt);
    }
}
```

`expiresAt == null` trong ví dụ có nghĩa là entry không hết hạn. Khi ghi, tính thời điểm hết hạn từ một `Clock` được inject:

```java
Instant expiresAt = ttl == null
        ? null
        : clock.instant().plus(ttl);

ExpiringValue stored = new ExpiringValue(entity, expiresAt);
```

Trong triển khai thật, cần validate TTL trước khi gọi `plus`. Không dùng giá trị âm nếu chính sách không cho phép; xử lý overflow hoặc duration quá lớn theo quy tắc rõ ràng.

Envelope là chi tiết nội bộ của custom store/adapter. Nếu bọc adapter `KeyValueAdapter` hiện có, lớp bọc phải lưu envelope ở backend nhưng trả payload entity ra ngoài khi `get`, `delete` và `getAllOf`. Không để `KeyValueTemplate` nhận nhầm `ExpiringValue` thay cho kiểu entity mà mapping mong đợi.

## 5. Định vị entry bằng keyspace và ID

TTL metadata phải gắn với đúng entry. Không dùng ID đơn lẻ làm khóa nếu cùng ID có thể xuất hiện trong nhiều keyspace.

Ví dụ:

```text
(sessions, user-42)  -> value + expiresAt
(tokens, user-42)    -> value + expiresAt
```

Hai entry trên có thể có TTL khác nhau. Nếu custom store tự quản lý Map, dùng composite key chứa cả keyspace và ID:

```java
record StoreKey(String keyspace, Object id) {
}
```

Record này chỉ là ví dụ cho Java hỗ trợ record. Với Java version cũ hơn, dùng class bất biến có `equals()` và `hashCode()` tương ứng. Nếu ID là object tùy chỉnh, đảm bảo equality/hash code ổn định trong suốt thời gian nó được dùng làm key.

## 6. Lazy expiration khi đọc

Lazy expiration kiểm tra thời hạn ngay trong đường đọc. Nếu entry đã hết hạn, loại bỏ entry và trả về trạng thái không tìm thấy:

```java
ExpiringValue entry = entries.get(key);

if (entry == null) {
    return null;
}

if (entry.isExpired(clock.instant())) {
    entries.remove(key, entry);
    return null;
}

return entry.value();
```

Điểm quan trọng là `remove(key, entry)` chỉ xóa nếu value hiện tại vẫn là entry vừa kiểm tra. Nếu một thread khác đã cập nhật key bằng envelope mới, thao tác remove có điều kiện sẽ không xóa nhầm phiên bản mới.

`contains` cũng phải tuân theo TTL. Không thể chỉ gọi `Map.containsKey` rồi trả `true`, vì entry hết hạn vẫn có thể đang tồn tại vật lý. Tương tự, `getAllOf`, query, `count` hoặc các thao tác liệt kê phải lọc entry hết hạn nếu hợp đồng ứng dụng coi entry hết hạn là không tồn tại.

## 7. Scheduled cleanup để thu hồi bộ nhớ

Lazy expiration chỉ dọn entry khi có truy cập. Entry hết hạn nhưng không bao giờ được đọc lại vẫn có thể nằm trong Map và tiếp tục chiếm bộ nhớ. Một tác vụ cleanup định kỳ có thể quét và loại bỏ các entry đó.

Ví dụ với Spring scheduling:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class ExpiredEntryCleanup {

    private final TtlStore store;

    ExpiredEntryCleanup(TtlStore store) {
        this.store = store;
    }

    @Scheduled(fixedDelay = 60_000L)
    public void cleanup() {
        store.purgeExpired();
    }
}
```

Ứng dụng cần bật scheduling bằng `@EnableScheduling` trong cấu hình phù hợp. `TtlStore.purgeExpired()` là API do ứng dụng tự triển khai; Spring Data KeyValue không cung cấp phương thức này trên adapter Map mặc định.

Một vòng quét có thể dùng `computeIfPresent` để kiểm tra và xóa value hiện tại theo key:

```java
entries.forEach((key, current) ->
        entries.computeIfPresent(key, (ignored, latest) ->
                latest.isExpired(clock.instant()) ? null : latest
        )
);
```

Với `ConcurrentHashMap`, `computeIfPresent` cập nhật nguyên tử cho từng key. Nếu entry được thay thế trước khi callback chạy, callback kiểm tra `latest` hiện tại, tránh quyết định xóa dựa trên một object cũ. Với store khác, cần dùng primitive đồng bộ tương ứng.

Scheduled cleanup giúp thu hồi bộ nhớ, nhưng không nên là cơ chế duy nhất bảo vệ tính hợp lệ. Một request có thể đến đúng lúc trước lượt quét tiếp theo; do đó, đường đọc vẫn cần kiểm tra TTL.

## 8. Tích hợp TTL vào custom KeyValueAdapter

Có hai hướng thiết kế thường gặp:

**Custom adapter sở hữu store TTL:** tự triển khai `KeyValueAdapter` và lưu envelope thay vì entity trực tiếp. `put` tính thời điểm hết hạn; `get` và `contains` loại entry hết hạn; `delete` trả payload theo hợp đồng; `getAllOf` chỉ trả payload còn hiệu lực; `deleteAllOf`, `clear` và `destroy` quản lý đúng phạm vi store.

**Decorator bọc adapter hiện có:** nhận một `KeyValueAdapter` delegate, bọc payload trước khi gọi delegate và unwrap khi đọc. Decorator phải xử lý nhất quán mọi phương thức có thể làm lộ entry, bao gồm các thao tác liệt kê và xóa theo keyspace. Chỉ bọc `get` mà bỏ qua `getAllOf` có thể khiến query vẫn trả về entity đã hết hạn.

Sơ đồ luồng:

```mermaid
flowchart TD
    A[Repository hoặc KeyValueTemplate] --> B[TTL-aware adapter]
    B --> C{Thao tác}
    C -->|put| D[Tính expiresAt và bọc payload]
    D --> E[Backing adapter/store]
    C -->|get hoặc contains| F[Đọc envelope]
    F --> G{Đã hết hạn?}
    G -->|Có| H[Xóa có điều kiện và báo không tồn tại]
    G -->|Không| I[Trả payload hoặc true]
    C -->|getAllOf| J[Lọc hết hạn và unwrap]
    C -->|delete| K[Xóa envelope và trả payload]
```

Các chữ ký và phương thức phụ trợ của `KeyValueAdapter` có thể thay đổi theo phiên bản Spring Data KeyValue. Khi viết adapter thực tế, đối chiếu interface đúng version của dự án và triển khai toàn bộ hợp đồng, không chỉ bốn thao tác minh họa.

## 9. TTL theo keyspace và theo entity

Không phải mọi loại dữ liệu đều cần cùng TTL:

| Keyspace | Ví dụ chính sách | Lý do |
|---|---|---|
| `sessions` | 30 phút không hoạt động | Giới hạn vòng đời phiên. |
| `verification-codes` | 5 phút | Mã xác minh chỉ có giá trị trong thời gian ngắn. |
| `cache-products` | 10 phút | Làm mới dữ liệu cache định kỳ. |
| `reference-data` | Không TTL hoặc TTL dài | Dữ liệu ít thay đổi và có nguồn cập nhật riêng. |

Có thể định nghĩa `TtlPolicy` nhận keyspace, entity type hoặc metadata để quyết định TTL. Tránh rải các con số duration trong nhiều service vì chính sách sẽ khó kiểm soát và thay đổi.

Nếu TTL thay đổi theo từng entity, hãy lưu `expiresAt` trong envelope hoặc metadata riêng. Không nên thay đổi TTL mặc định của keyspace rồi vô tình áp dụng chính sách mới lên mọi entry cũ nếu đó không phải yêu cầu.

## 10. Fixed TTL và sliding TTL

Hai cách làm mới thời hạn thường gặp:

- **Fixed TTL:** thời điểm hết hạn được tính khi tạo hoặc cập nhật. Việc đọc không làm thay đổi `expiresAt`.
- **Sliding TTL:** mỗi lần truy cập hợp lệ, thời hạn được kéo dài thêm một khoảng.

Ví dụ session có sliding TTL 30 phút: mỗi request hợp lệ cập nhật thời điểm hết hạn thành `now + 30 minutes`. Cách này phù hợp khi muốn session tồn tại trong lúc người dùng hoạt động, nhưng có thể khiến session sống rất lâu nếu liên tục được sử dụng.

Với fixed TTL, token xác minh thường hết hạn đúng theo mốc phát hành dù có được đọc nhiều lần hay không. Với dữ liệu cache, fixed hay sliding phụ thuộc mẫu truy cập và chi phí làm mới.

Nếu sliding TTL được cập nhật khi đọc, cần bảo vệ thao tác đọc rồi gia hạn khỏi race với cleanup. Dùng thao tác cập nhật nguyên tử theo key hoặc primitive tương đương của backend; tránh đọc envelope cũ rồi ghi đè envelope mới do thread khác vừa gia hạn.

## 11. Clock, độ chính xác và kiểm thử thời gian

Inject `java.time.Clock` giúp code không phụ thuộc trực tiếp vào đồng hồ hệ thống và làm test xác định:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

Instant expiresAt = clock.instant().plus(Duration.ofMinutes(5));
boolean expired = !clock.instant().isBefore(expiresAt);
```

So sánh như trên coi entry hết hạn tại đúng thời điểm `now == expiresAt`. Hãy thống nhất quy tắc ranh giới này trong code và test.

Với TTL chỉ tồn tại trong một process, đo thời gian trôi qua bằng `System.nanoTime()` có ưu điểm không bị ảnh hưởng bởi việc đồng hồ hệ thống bị chỉnh lùi hoặc tiến. Tuy nhiên, giá trị nano time chỉ có ý nghĩa trong cùng tiến trình và không thể lưu như timestamp để khôi phục sau restart.

Nếu cần lưu thời điểm hết hạn trong backend bền vững hoặc chia sẻ giữa nhiều instance, dùng timestamp theo một time source thống nhất, đồng thời cân nhắc clock skew giữa các node. Không so sánh timestamp từ nhiều máy mà không xác định chính sách đồng bộ thời gian.

## 12. Đồng thời và race condition khi hết hạn

TTL tạo ra các cuộc đua giữa request đọc, request cập nhật và tác vụ cleanup:

1. Thread A đọc entry cũ và thấy sắp hết hạn.
2. Thread B cập nhật cùng ID, tạo envelope mới với TTL mới.
3. Thread A tiếp tục xóa entry dựa trên kết quả kiểm tra cũ.

Nếu Thread A gọi `remove(key)` vô điều kiện, nó có thể xóa luôn entry mới của Thread B. Dùng conditional remove (`remove(key, oldEntry)`) hoặc thao tác nguyên tử theo key để chỉ xóa đúng phiên bản đã kiểm tra.

Các yêu cầu khác cần xem xét:

- `contains` phải không trả `true` cho entry đã hết hạn.
- `getAllOf` và query không được làm lộ entry hết hạn.
- Cleanup không nên giữ lock toàn bộ store quá lâu.
- Sliding TTL phải gia hạn theo thao tác nguyên tử.
- Nhiều instance không chia sẻ Map trong heap; mỗi instance có thể có trạng thái TTL riêng.
- `ConcurrentHashMap` bảo vệ thao tác cấu trúc đơn lẻ, không tạo transaction cho nhiều bước hoặc bảo vệ mutable fields bên trong value.

## 13. TTL không thay thế eviction theo dung lượng

Một cache có TTL vẫn có thể tăng bộ nhớ đáng kể nếu số lượng entry tạo mới lớn và cleanup không theo kịp. TTL chỉ giới hạn tuổi thọ theo thời gian; nó không đặt giới hạn cứng về số entry hoặc dung lượng byte.

Nếu cần giới hạn bộ nhớ, bổ sung eviction policy như:

- **Maximum size:** giới hạn số entry.
- **Maximum weight:** giới hạn tổng trọng số/dung lượng ước tính.
- **LRU:** ưu tiên loại entry ít được truy cập gần đây.
- **LFU:** ưu tiên loại entry ít được truy cập thường xuyên.

Khi kết hợp TTL và eviction, entry có thể bị loại vì hết hạn hoặc vì áp lực dung lượng. API đọc cần biểu diễn cả hai trường hợp như “không còn trong cache”, còn metric vận hành nên phân biệt nguyên nhân để dễ điều chỉnh chính sách.

Không nên tự xây LRU bằng một `HashMap` đơn giản nếu có truy cập đồng thời. Dùng cache library hoặc backend có eviction đã được kiểm thử khi yêu cầu hiệu năng và độ tin cậy cao.

## 14. Lifecycle của tác vụ cleanup

Nếu dùng `@Scheduled`, Spring quản lý lịch chạy cùng lifecycle của context. Khi context đóng bình thường, scheduler được quản lý bởi container sẽ được dừng theo cấu hình bean. Nếu tự tạo `ScheduledExecutorService`, adapter hoặc service phải sở hữu rõ executor đó và shutdown trong callback lifecycle thích hợp.

Không tạo một scheduler mới mỗi lần service được gọi. Một scheduler lâu dài cho store thường dễ quản lý hơn, nhưng phải tránh giữ reference tới context đã đóng hoặc tiếp tục cleanup trên store không còn được sử dụng.

Nếu nhiều ứng dụng hoặc nhiều instance cùng truy cập một backend ngoài tiến trình, cần xác định cleanup chạy ở một node hay nhiều node. Với backend có TTL native, để backend thực thi expiration thường đơn giản và nhất quán hơn việc mọi instance cùng quét dữ liệu.

## 15. Kiểm thử TTL không dùng Thread.sleep

Không nên dùng `Thread.sleep` để đợi TTL hết hạn trong unit test. Cách đó làm test chậm, phụ thuộc scheduler và dễ chập chờn. Hãy inject clock có thể điều khiển, rồi tiến thời gian ngay trong test.

Ví dụ về ý tưởng test:

```java
@Test
void expiredEntryIsNotReturned() {
    MutableClock clock = new MutableClock(
            Instant.parse("2026-01-01T10:00:00Z"),
            ZoneOffset.UTC
    );
    TtlStore store = new TtlStore(clock);

    store.put("sessions", "s-1", "payload", Duration.ofMinutes(5));
    assertEquals("payload", store.get("sessions", "s-1"));

    clock.advance(Duration.ofMinutes(6));

    assertNull(store.get("sessions", "s-1"));
    assertFalse(store.contains("sessions", "s-1"));
}
```

`MutableClock` là test fixture do dự án tự viết, kế thừa `Clock` và cho phép tăng `Instant` hiện tại. `TtlStore` cũng là custom component trong ví dụ, không phải class có sẵn của Spring Data KeyValue.

Các trường hợp nên có:

1. Entry trước thời hạn vẫn đọc được.
2. Entry hết hạn đúng tại mốc `expiresAt` không còn được trả về.
3. `contains` không nhận entry hết hạn.
4. `getAllOf` và query không trả entry hết hạn.
5. Cleanup xóa entry hết hạn nhưng giữ entry còn hiệu lực.
6. Update tạo TTL mới theo chính sách đã chọn.
7. Cleanup không xóa nhầm entry vừa được cập nhật.
8. TTL zero, âm và null tuân theo policy.
9. Context đóng thì scheduled cleanup dừng.
10. Adapter mới với store mới không khôi phục entry cũ.

## 16. Quan sát và vận hành

TTL cần metric để phát hiện cleanup không theo kịp lượng dữ liệu:

- Số entry hiện có theo keyspace.
- Số entry hết hạn được phát hiện khi đọc.
- Số entry bị xóa bởi scheduled cleanup.
- Thời gian một vòng cleanup.
- Số entry bị eviction vì giới hạn dung lượng.
- Tỷ lệ cache miss do hết hạn so với miss thông thường.

Log nên ghi keyspace, loại thao tác và nguyên nhân loại bỏ khi cần điều tra; tránh ghi payload nhạy cảm hoặc token nguyên vẹn. Với session hoặc verification code, TTL không thay thế xác thực, phân quyền, one-time-use hoặc thu hồi token.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách xử lý |
|---|---|---|
| Có `expiresAt` thì Map tự xóa entry | Field chỉ là dữ liệu; adapter mặc định không tự đọc nó | Thực thi TTL ở service hoặc custom adapter. |
| TTL đồng nghĩa xóa vật lý ngay lập tức | Entry có thể chỉ bị coi là hết hạn cho tới lần đọc/cleanup | Kết hợp lazy expiration và scheduled cleanup. |
| Chỉ kiểm tra TTL trong `get` là đủ | Query, `contains`, `count` hoặc `getAllOf` vẫn có thể lộ entry hết hạn | Áp dụng cùng policy trên mọi đường đọc. |
| TTL cũng giới hạn dung lượng cache | TTL giới hạn tuổi thọ, không giới hạn số entry | Thêm maximum size/weight và eviction policy. |
| `destroy()` làm dữ liệu Map bền vững | Destroy là lifecycle cleanup, không phải persistence | Dùng backend lưu trữ bền vững nếu cần qua restart. |
| `remove(key)` luôn an toàn khi cleanup | Có thể xóa nhầm value mới vừa được cập nhật | Dùng conditional/atomic remove. |
| `Thread.sleep` là cách test TTL tốt | Test chậm và phụ thuộc thời gian thực | Dùng `Clock` có thể điều khiển. |

## 18. Bài tập và checklist

**Bài 1 — TTL cơ bản:** tạo `ExpiringValue` và store hỗ trợ put/get/contains/delete. Xác định rõ semantics của TTL null, zero và âm.

**Bài 2 — Lazy expiration:** đọc entry sau thời điểm hết hạn; xác nhận store trả không tìm thấy và xóa đúng envelope cũ.

**Bài 3 — Scheduled cleanup:** thêm `purgeExpired`, chạy trực tiếp trong test và xác nhận entry còn hạn vẫn được giữ.

**Bài 4 — Keyspace:** lưu hai entry cùng ID ở `sessions` và `tokens` với TTL khác nhau; xác nhận hết hạn ở keyspace này không ảnh hưởng keyspace kia.

**Bài 5 — Race condition:** mô phỏng cleanup cạnh tranh với update; xác nhận conditional remove không xóa entry mới.

**Bài 6 — Eviction:** thêm maximum size và một policy LRU hoặc LFU; phân biệt metric eviction với metric expiration.

**Bài 7 — Restart:** tạo adapter mới với backing store mới và xác nhận dữ liệu cũ mất; sau đó so sánh với một backend persistent có TTL native nếu có.

- [ ] Tôi hiểu adapter Map mặc định không tự cung cấp TTL.
- [ ] Tôi phân biệt TTL, expiration, physical cleanup và eviction.
- [ ] Tôi xác định policy cho TTL null, zero, âm và khi update.
- [ ] Tôi gắn expiration với đúng cặp keyspace và ID.
- [ ] Tôi áp dụng TTL nhất quán cho get, contains và các thao tác liệt kê/query.
- [ ] Tôi dùng conditional remove để tránh xóa nhầm entry mới.
- [ ] Tôi có lazy expiration và chiến lược cleanup phù hợp.
- [ ] Tôi hiểu TTL không thay thế giới hạn dung lượng hoặc persistence.
- [ ] Tôi kiểm thử thời gian bằng clock điều khiển thay vì sleep.

TTL và eviction là trách nhiệm bổ sung mà ứng dụng phải thiết kế khi dùng adapter Map mặc định. Hãy xác định rõ thời điểm hết hạn, nơi thực thi policy và cách thu hồi entry; áp dụng nhất quán trên mọi đường đọc; đồng thời bảo vệ cleanup trước cập nhật đồng thời. Nếu yêu cầu cần TTL native, giới hạn bộ nhớ hoặc dữ liệu tồn tại qua process restart, hãy chọn backend/cache chuyên dụng có các bảo đảm đó thay vì kỳ vọng Map tự cung cấp.

## Tài liệu tham khảo

- [Spring Data KeyValue — MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Framework — Scheduling Tasks](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
