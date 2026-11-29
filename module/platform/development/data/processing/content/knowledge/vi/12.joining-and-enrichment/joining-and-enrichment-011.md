# Ghép theo điều kiện thời gian và phạm vi tương quan

Trong pipeline **DATA_PROCESSING**, chỉ có khóa giống nhau chưa đủ để kết luận hai bản ghi phải được ghép với nhau. Một người dùng có thể tạo nhiều phiên đăng nhập, một sản phẩm có nhiều phiên bản giá, một giao dịch thanh toán có thể đến trước khi sự kiện đơn hàng được xử lý, và một thiết bị có thể gửi lại dữ liệu sau vài phút mất mạng. Nếu join chỉ theo `userId`, `productId` hoặc `orderId` mà không xét **thời gian** và **phạm vi tương quan**, hệ thống có thể ghép nhầm các sự kiện không liên quan, nhân bản kết quả hoặc chọn sai giá trị tham chiếu.

Trong chương **Ghép và làm giàu**, bài này tập trung vào **temporal join** (ghép có điều kiện thời gian) và **correlation scope** (phạm vi những bản ghi được phép đối chiếu). Đây là nền tảng để thiết kế đúng các bước chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng **Java Collections và Stream API**; đồng thời giải quyết trạng thái, cửa sổ thời gian, dữ liệu đến muộn, điều tiết tải, xử lý lỗi và kiểm chứng kết quả trong **batch, streaming, xử lý phân tán**.

## 1. Vì sao join cùng khóa vẫn có thể sai?

Xét bài toán gắn một lượt nhấp quảng cáo (*click*) với một lượt hiển thị (*impression*) trước đó. Quy tắc giả định:

> Một click chỉ được liên kết với impression của **cùng người dùng và cùng chiến dịch**; impression phải phát sinh **không muộn hơn click** và **chưa quá 10 phút trước click**. Nếu có nhiều impression hợp lệ, chọn impression **mới nhất theo event time**, sau đó phân xử hòa bằng `impressionId` tăng dần.

Dữ liệu cùng ngày, cùng múi giờ `Asia/Ho_Chi_Minh`:

| Loại | ID | userId | campaignId | Event time |
|---|---|---|---|---|
| Impression | I1 | U1 | A | 10:00:00 |
| Impression | I2 | U1 | A | 10:06:00 |
| Impression | I3 | U2 | A | 10:01:00 |
| Impression | I4 | U1 | B | 10:02:00 |
| Click | C1 | U1 | A | 10:07:00 |
| Click | C2 | U1 | A | 10:17:00 |
| Click | C3 | U2 | A | 10:09:00 |
| Click | C4 | U1 | B | 10:02:00 |
| Click | C5 | U1 | A | 10:16:00 |

Nếu join chỉ theo `userId`, C1 có thể ghép với I1, I2 **và I4**, dù I4 thuộc chiến dịch khác. Nếu chỉ theo `campaignId`, C1 còn có thể ghép với I3 của người dùng khác. Nếu lọc đúng khóa nhưng không giới hạn thời gian, C2 sẽ ghép cả I1/I2 dù quá hạn.

Kết quả đúng theo **quy tắc minh họa**:

| Click | Impression được chọn | Giải thích |
|---|---|---|
| C1 | **I2** | I1 và I2 đều hợp lệ; I2 gần C1 hơn |
| C2 | **Không có** | C2 cách I2 11 phút, vượt giới hạn |
| C3 | **I3** | Cùng U2/A, cách 8 phút |
| C4 | **I4** | Cùng U1/B, sự kiện cùng thời điểm được phép ghép |
| C5 | **Không có** | C5 đúng mốc 10 phút sau I2, **bị loại** vì dùng khoảng nửa mở |

Dữ liệu này có **5 click**, **3 click ghép được** và **2 click chưa tìm thấy impression hợp lệ**. “Không ghép được” chưa đồng nghĩa “sự kiện lỗi”; phải định nghĩa riêng cách xử lý bản ghi thiếu đối tác.

## 2. Hợp đồng join gồm ba phần độc lập

Một temporal join có thể xem là ba điều kiện kết hợp:

~~~text
MATCH(left, right)
    = CORRELATES(left, right)
      AND TIME_CONDITION(left, right)
      AND QUALITY_CONDITION(left, right)
~~~

**Phạm vi tương quan** xác định các bản ghi nào thuộc cùng ngữ cảnh nghiệp vụ; **điều kiện thời gian** chọn các bản ghi trong khoảng hợp lệ; **điều kiện chất lượng** loại bản ghi sai schema, trùng ID, khác trạng thái hoặc không đạt các ràng buộc cần thiết.

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Khóa tương quan | Bản ghi nào cùng thực thể hoặc yêu cầu? | `(tenantId,userId,campaignId)` |
| Chiều thời gian | Vế phải phải xảy ra trước, sau hay quanh vế trái? | Impression không muộn hơn click |
| Khoảng hợp lệ | Chênh lệch nào được phép? | Trong vòng 10 phút |
| Biên khoảng | Có bao gồm thời điểm bắt đầu/kết thúc? | `[start,end)` |
| Đồng hồ | Dùng event time, ingestion time hay processing time? | `occurredAt` của từng sự kiện |
| Cardinality | Một bản ghi trái ghép tối đa bao nhiêu bản ghi phải? | Mỗi click chọn tối đa một impression |
| Phân xử nhiều ứng viên | Bản nào thắng nếu nhiều bản hợp lệ? | Mới nhất, hòa theo ID tăng |
| Bản không khớp | Bỏ, giữ với null, chờ hay quarantine? | Giữ click với `UNMATCHED` |
| Sự kiện đến muộn | Có sửa kết quả đã công bố không? | Upsert theo `clickId` trong thời hạn |
| Retention | Lưu state bao lâu để chờ đối tác? | Theo điều kiện thời gian + watermark/lateness |
| Replay | Có tính lại an toàn không? | Dedup theo event ID và sink idempotent |

**Không nên dùng một phép join thay cho tất cả các quyết định này.** Ví dụ `Map.get(key)` có thể trả được một bản ghi nhưng không chứng minh bản ghi đó đúng thời điểm, đúng phiên bản và đúng yêu cầu tương quan.

## 3. Phạm vi tương quan: khóa đầy đủ và ranh giới nghiệp vụ

*Correlation scope* là tập điều kiện giới hạn những bản ghi **được phép** so khớp. Nó không đồng nghĩa với chỉ một chuỗi `correlationId`; phạm vi có thể bao gồm tenant, người dùng, phiên, chiến dịch, đơn hàng, loại sự kiện, phiên bản nghiệp vụ và thời gian.

### Khóa quá rộng làm ghép nhầm

Ví dụ chỉ dùng `userId=U1` khi gắn click với impression sẽ ghép nhầm chiến dịch A với B. Trong hệ thống đa thuê bao (*multi-tenant*), nếu ID người dùng chỉ duy nhất trong từng tenant, thiếu `tenantId` còn có thể làm dữ liệu tenant này liên kết với tenant khác — không chỉ sai số liệu mà còn là lỗi ranh giới truy cập dữ liệu.

### Khóa quá hẹp làm mất các liên kết hợp lệ

Nếu nguồn tạo `requestId` mới mỗi lần retry, dùng `requestId` làm khóa join có thể làm hai bản phát lại của cùng một giao dịch không gặp nhau. Ngược lại, dùng `sessionId` khi phiên bị xoay giữa một quy trình hợp lệ có thể khiến mất liên kết.

**Nguyên tắc thiết kế:**

1. Xác định **thực thể hoặc tiến trình nghiệp vụ** cần đối chiếu: một giao dịch, một phiên, một chiến dịch, một chuyến hàng, một mẫu cảm biến.
2. Chọn khóa **ổn định đủ lâu** trong phạm vi đó; không lấy ID tạm của một kết nối thay thế ID nghiệp vụ.
3. Bổ sung **namespace/tenant/source** nếu ID chỉ duy nhất trong một phạm vi con.
4. Nếu bản ghi có `correlationId`, kiểm tra nó được tạo khi nào, có duy nhất hay bị tái sử dụng, có được truyền xuyên các dịch vụ không.
5. Xác định khóa sau khi chuẩn hóa theo schema. Không tự `trim`/chuyển chữ thường/bỏ dấu nếu các ID đó có ngữ nghĩa phân biệt.
6. Xử lý khóa `null`, thiếu và sai kiểu bằng nhánh validation/quarantine thay vì gom tất cả thành một nhóm `null`.
7. Bảo đảm nguồn hoặc bảng tham chiếu được phép sử dụng cho tenant/nhóm tương ứng trước khi ghép.

### Phân biệt event ID, entity ID và correlation ID

| Trường | Mục đích chính | Có thường thay nhau được không? |
|---|---|---|
| `eventId` | Nhận diện **một sự kiện** để chống replay | Không — nhiều sự kiện thuộc một thực thể |
| `orderId` hoặc entity ID | Nhận diện **thực thể** trong nghiệp vụ | Không — một đơn có thể có nhiều sự kiện |
| `correlationId` / trace ID | Ghép các bước của cùng luồng xử lý hoặc yêu cầu | Không — trace có thể đổi khi retry hoặc chỉ có trong một request |
| `sessionId` | Giới hạn theo một phiên | Không — phiên có thời hạn và quy tắc xoay |
| `tenantId` | Phân vùng không gian định danh và quyền truy cập | Thường là **một phần** khóa, không phải khóa join duy nhất |

Ví dụ cho click/impression, khóa `(userId,campaignId)` được dùng **chỉ vì giả định tất cả dữ liệu cùng tenant**. Production đa tenant phải đưa `tenantId` vào cả schema, validation, correlation key và chính sách phân vùng.

## 4. Điều kiện thời gian: hướng, biên và kiểu thời gian

Với impression `i` và click `c`, quy tắc là:

~~~text
scope(i) = scope(c)
AND i.occurredAt <= c.occurredAt
AND c.occurredAt < i.occurredAt + 10 minutes
~~~

Tương đương khi các timestamp và phép toán nằm trong miền hợp lệ:

~~~text
0 <= c.occurredAt - i.occurredAt < 10 minutes
~~~

Đây là **khoảng nửa mở**: impression ở đúng thời điểm click được phép ghép; impression cách click đúng **10 phút** không được ghép. Quy ước này phải được kiểm tra tại biên và được dùng đồng nhất giữa Java, SQL và engine streaming.

### Các dạng temporal join thường gặp

| Dạng | Ví dụ điều kiện | Bài toán |
|---|---|---|
| **Range/interval join** | `0 <= paymentTime - orderTime < 30m` | Payment trong 30 phút sau đơn |
| **Khoảng đối xứng** | `abs(tA - tB) <= 5s` | Ghép hai phép đo gần thời điểm nhau |
| **As-of join** | Chọn phiên bản gần nhất với `validFrom <= eventTime` | Làm giàu giá tại thời điểm giao dịch |
| **Validity interval join** | `validFrom <= t AND t < validTo` | Chọn bản ghi tham chiếu đúng khoảng hiệu lực |
| **Session-scoped join** | Cùng session và trong khoảng phiên có hiệu lực | Ghép hành vi người dùng theo phiên |
| **Windowed join** | Hai nguồn cùng key và cùng cửa sổ thời gian | Ghép sự kiện thuộc một cửa sổ xử lý |

**Interval join và as-of join không đồng nghĩa.** Interval join có thể tạo **nhiều** cặp trong một khoảng; as-of join thường chọn **một phiên bản phù hợp nhất** theo thứ tự thời gian. Nếu yêu cầu mỗi bản ghi trái có tối đa một đối tác, cần quy tắc chọn ứng viên hoặc ràng buộc dữ liệu, không chỉ một khoảng thời gian.

### Event time, ingestion time và processing time

- **Event time** trả lời “sự kiện thực sự xảy ra khi nào?”, phù hợp truy vấn theo quan hệ nghiệp vụ và lịch sử.
- **Ingestion time** trả lời “hệ thống nhận sự kiện khi nào?”, phù hợp quan sát tải và độ trễ ingest.
- **Processing time** trả lời “worker xử lý nó khi nào?”, chịu ảnh hưởng queue, retry và tải.

Ví dụ impression phát sinh lúc 10:00 nhưng gửi đến 10:07; click phát sinh lúc 10:04 và được nhận lúc 10:05. Theo **event time**, impression xảy ra trước click. Theo **ingestion time**, click đến trước impression. Nếu chọn sai đồng hồ, kết quả join đảo khác dù nghiệp vụ không thay đổi.

Timestamp nên dùng `Instant` (UTC/offset rõ ràng) hoặc dạng tương đương. Chỉ dùng `LocalDateTime` khi có hợp đồng timezone kèm theo; không trừ hai timestamp từ máy khác nhau rồi mặc định đồng hồ đã đồng bộ. Đối với dữ liệu IoT, sai lệch đồng hồ nguồn có thể làm một sự kiện “đến trước khi xảy ra”; cần kiểm tra độ tin cậy clock, không tự sửa thời điểm phát sinh theo giờ worker.

## 5. Ví dụ Java 17: ghép đúng phạm vi và chọn ứng viên mới nhất

Ví dụ sau sử dụng dữ liệu ở mục 1, dùng `record` để giữ cấu trúc và `Instant` để so sánh các thời điểm tuyệt đối. Nó có thể đặt trong file `TemporalCorrelationJoin.java` và chạy với Java 17.

**Chính sách được cài đặt:**

- Hai sự kiện cùng `userId` và `campaignId`.
- Click xảy ra trong `[impressionTime, impressionTime + 10 phút)`.
- Nếu nhiều impression hợp lệ, chọn cái **mới nhất**; nếu trùng timestamp, dùng `impressionId` **tăng dần** để phá hòa.
- Mỗi click cho tối đa một kết quả khớp. Click không có đối tác vẫn được trả về với `Optional.empty()`.
- Ví dụ giả định ID hợp lệ và không có sự kiện trùng; lớp ingest phải validation/dedup trước.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public final class TemporalCorrelationJoin {
    static final Duration WINDOW = Duration.ofMinutes(10);

    record Scope(String userId, String campaignId) {
        Scope {
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(campaignId, "campaignId");
            if (userId.isBlank() || campaignId.isBlank()) {
                throw new IllegalArgumentException("Empty scope");
            }
        }
    }

    record Impression(
            String impressionId, Scope scope, Instant occurredAt) {
        Impression {
            Objects.requireNonNull(impressionId, "impressionId");
            Objects.requireNonNull(scope, "scope");
            Objects.requireNonNull(occurredAt, "occurredAt");
        }
    }

    record Click(String clickId, Scope scope, Instant occurredAt) {
        Click {
            Objects.requireNonNull(clickId, "clickId");
            Objects.requireNonNull(scope, "scope");
            Objects.requireNonNull(occurredAt, "occurredAt");
        }
    }

    record MatchResult(String clickId, Optional<String> impressionId) {}

    static boolean withinWindow(Impression imp, Click click) {
        // Các sự kiện phải cùng phạm vi.
        if (!imp.scope().equals(click.scope())) {
            return false;
        }

        // Khoảng [impressionTime, impressionTime + 10 phút).
        return !click.occurredAt().isBefore(imp.occurredAt())
                && click.occurredAt().isBefore(
                        imp.occurredAt().plus(WINDOW));
    }

    static MatchResult correlate(
            Click click, List<Impression> impressions) {

        Comparator<Impression> preference = Comparator
                .comparing(Impression::occurredAt)
                .reversed()                       // Thời điểm gần nhất
                .thenComparing(Impression::impressionId); // Hòa theo ID

        Optional<String> chosen = impressions.stream()
                .filter(imp -> withinWindow(imp, click))
                .sorted(preference)
                .map(Impression::impressionId)
                .findFirst();

        return new MatchResult(click.clickId(), chosen);
    }

    public static void main(String[] args) {
        Scope u1a = new Scope("U1", "A");
        Scope u1b = new Scope("U1", "B");
        Scope u2a = new Scope("U2", "A");

        // Thời gian UTC tương đương 10:xx tại Asia/Ho_Chi_Minh.
        List<Impression> impressions = List.of(
                new Impression("I1", u1a,
                        Instant.parse("2026-11-29T03:00:00Z")),
                new Impression("I2", u1a,
                        Instant.parse("2026-11-29T03:06:00Z")),
                new Impression("I3", u2a,
                        Instant.parse("2026-11-29T03:01:00Z")),
                new Impression("I4", u1b,
                        Instant.parse("2026-11-29T03:02:00Z"))
        );

        List<Click> clicks = List.of(
                new Click("C1", u1a,
                        Instant.parse("2026-11-29T03:07:00Z")),
                new Click("C2", u1a,
                        Instant.parse("2026-11-29T03:17:00Z")),
                new Click("C3", u2a,
                        Instant.parse("2026-11-29T03:09:00Z")),
                new Click("C4", u1b,
                        Instant.parse("2026-11-29T03:02:00Z")),
                new Click("C5", u1a,
                        Instant.parse("2026-11-29T03:16:00Z"))
        );

        List<MatchResult> results = clicks.stream()
                .map(click -> correlate(click, impressions))
                .toList();

        results.forEach(result -> System.out.println(
                result.clickId() + " -> "
                + result.impressionId().orElse("UNMATCHED")));

        long matched = results.stream()
                .filter(r -> r.impressionId().isPresent())
                .count();
        System.out.printf(
                "clicks=%d matched=%d unmatched=%d%n",
                results.size(), matched, results.size() - matched);
    }
}
~~~

Kết quả dự kiến:

~~~text
C1 -> I2
C2 -> UNMATCHED
C3 -> I3
C4 -> I4
C5 -> UNMATCHED
clicks=5 matched=3 unmatched=2
~~~

Điểm quan trọng:

1. Một click không có impression được biểu diễn bằng **`Optional.empty()`**, không làm biến mất khỏi kết quả khi nghiệp vụ cần kiểm toán unmatched.
2. `Instant` có thứ tự thời điểm rõ ràng; ví dụ dùng một ngày/múi giờ nhất quán.
3. Hàm `withinWindow` được viết sao cho điều kiện biên nhìn thấy ngay trong mã. Nếu timestamp dữ liệu thực tế có thể sát giới hạn cực đại của `Instant`, phép cộng `plus(WINDOW)` cần kiểm tra miền hoặc triển khai công thức so sánh tránh overflow.
4. `sorted` cùng khóa phụ tạo lựa chọn xác định khi nhiều ứng viên tồn tại; không trông chờ thứ tự nhận từ nhiều partition.
5. Ví dụ dùng thuật toán duyệt tất cả impression cho từng click để dễ học, chi phí có thể tới **O(C × I)** phép kiểm tra với C click và I impression. Dữ liệu lớn cần index theo scope/thời gian, không dùng lại nguyên xi cách quét toàn bộ.
6. Nếu chính sách cần **một impression chỉ được tiêu thụ cho một click**, ví dụ này **chưa** đáp ứng. Đó là bài toán matching một-một phải quản lý trạng thái sử dụng và quy tắc ưu tiên giữa nhiều click.

## 6. Tối ưu join bằng chỉ mục phạm vi và thời gian

Trên dữ liệu lớn, lọc `List<Impression>` cho mỗi click sẽ tốn CPU. Một hướng thiết kế cho batch hoặc state store là tạo chỉ mục hai tầng:

~~~text
Map<Scope, NavigableMap<Instant, List<Impression>>>
     |
     +-- Scope(U1,A)
     |     +-- 10:00 -> [I1]
     |     +-- 10:06 -> [I2]
     |
     +-- Scope(U2,A)
     |     +-- 10:01 -> [I3]
     |
     +-- Scope(U1,B)
           +-- 10:02 -> [I4]
~~~

Đối với click ở thời điểm `t`, chỉ cần xem các impression với:

~~~text
t - 10 minutes < impressionTime <= t
AND same scope
~~~

Nếu dùng `NavigableMap` đã được sắp theo `Instant`, có thể truy vùng `subMap(t.minus(window), false, t, true)` rồi xét từ mới nhất xuống cũ nhất. Khi có nhiều impression cùng timestamp, phải chọn ID đúng quy tắc; danh sách ở mỗi timestamp cần được sắp theo ID hoặc có phép tìm min ID riêng.

### Khi nào chỉ mục này hữu ích?

| Thiết kế | Ưu điểm | Đánh đổi |
|---|---|---|
| Quét toàn bộ impression | Đơn giản để học và kiểm thử | CPU O(C × I) trên dữ liệu lớn |
| `Map<Scope,List<Impression>>` | Chỉ quét cùng phạm vi | Vẫn tuyến tính theo số impression của từng scope |
| `Map<Scope,NavigableMap<Instant,...>>` | Tìm theo khoảng thời gian hiệu quả | Tốn RAM, cập nhật và dọn state phức tạp |
| Bảng DB có index `(scope,time)` | Tận dụng storage/index bền vững | I/O, giao dịch, chi phí nhiều truy vấn |
| Streaming keyed state theo scope | Có thể giữ state chỉ trong thời hạn | Watermark, TTL, checkpoint và phân vùng cần cấu hình |
| Sort-merge/range join batch | Phù hợp nguồn đã sort/partition | Cần sort/shuffle, cân nhắc skew và nhiều ứng viên |

Nếu dữ liệu ngày càng nhiều, chỉ mục cần có **retention/cutoff** và cơ chế dọn. Không giữ mãi toàn bộ impression trong RAM chỉ để ghép click tương lai. Tuy nhiên dọn quá sớm sẽ làm mất khả năng ghép click đến muộn.

## 7. Khi nhiều cặp hợp lệ: xác định cardinality và luật lựa chọn

Một phép `JOIN` thuần túy theo khóa và khoảng thời gian có thể sinh **tất cả các cặp phù hợp**. C1 trong ví dụ có hai impression hợp lệ: I1 và I2.

Nếu công thức SQL/Java tạo cả hai cặp, có **hai hàng cho cùng click**. Khi sau đó `COUNT(clickId)` hoặc cộng doanh thu theo hàng, kết quả có thể bị nhân đôi.

| Ngữ nghĩa mong muốn | Đầu ra của C1 | Hệ quả |
|---|---|---|
| **All matches** | (C1,I1), (C1,I2) | Một click xuất nhiều hàng; dùng khi nghiệp vụ yêu cầu mọi liên kết |
| **Latest preceding match** | (C1,I2) | Tối đa một impression/click; cần tie-breaker |
| **Earliest preceding match** | (C1,I1) | Kết quả khác; phải được quy định trước |
| **One-to-one matching** | Tùy thứ tự gán và trạng thái đã dùng | Không thể giải quyết chỉ với `GROUP BY clickId` |
| **Existence/semi join** | C1 đạt điều kiện có ít nhất một impression | Không nhất thiết lưu cặp ghép cụ thể |
| **Anti join** | Chỉ lấy click chưa có impression hợp lệ | Phù hợp kiểm tra sai lệch, cần xử lý late data |

Mỗi lựa chọn trả lời câu hỏi nghiệp vụ khác nhau. **Không dùng `distinct()` để chữa nổ cardinality một cách mù quáng**: nó có thể che lỗi join hoặc xóa liên kết hợp lệ.

### Duy trì định danh và lineage

Sau join nên giữ đủ:

- `leftEventId` (ví dụ `clickId`), `rightEventId` (ví dụ `impressionId`).
- Khóa tương quan đã chuẩn hóa, tenant và schema version khi cần.
- `leftOccurredAt`, `rightOccurredAt` và thời điểm join/commit để đối soát.
- `joinPolicyVersion`, loại match, trạng thái preliminary/final.
- `correlationReason` hoặc mã lý do unmatched, nếu được yêu cầu.

Nếu một event bị phát lại sau checkpoint, sink nên dùng khóa kết quả ổn định, chẳng hạn `(joinPolicyVersion, clickId)` cho ngữ nghĩa “mỗi click chọn một impression”. Khi áp dụng bản sửa vì dữ liệu muộn, cập nhật đúng khóa thay vì append thêm một match và làm tăng số đếm.

## 8. SQL: interval join và chọn một bản ghi bằng luật phân xử

Ví dụ dưới đây dùng cú pháp theo phong cách **PostgreSQL** cho phần cộng khoảng thời gian. Hệ quản trị khác có thể dùng cú pháp khác.

### Lấy mọi cặp trong khoảng

~~~sql
SELECT
    c.click_id,
    i.impression_id,
    c.occurred_at AS click_time,
    i.occurred_at AS impression_time
FROM clicks AS c
JOIN impressions AS i
  ON i.user_id = c.user_id
 AND i.campaign_id = c.campaign_id
 AND i.occurred_at <= c.occurred_at
 AND c.occurred_at < i.occurred_at + INTERVAL '10 minutes';
~~~

C1 sẽ nhận **hai** cặp (I1 và I2). Đây là đúng với *all-match interval join*, nhưng **chưa** đáp ứng quy tắc “chọn impression mới nhất”.

### Chọn mới nhất theo sự kiện, phá hòa theo ID

Trong PostgreSQL, có thể dùng `LEFT JOIN LATERAL`:

~~~sql
SELECT
    c.click_id,
    chosen.impression_id
FROM clicks AS c
LEFT JOIN LATERAL (
    SELECT i.impression_id
    FROM impressions AS i
    WHERE i.user_id = c.user_id
      AND i.campaign_id = c.campaign_id
      AND i.occurred_at <= c.occurred_at
      AND c.occurred_at < i.occurred_at
          + INTERVAL '10 minutes'
    ORDER BY i.occurred_at DESC, i.impression_id ASC
    LIMIT 1
) AS chosen ON TRUE;
~~~

`LEFT JOIN LATERAL` giữ click không có đối tác, giá trị `chosen.impression_id` là SQL `NULL`. Kết quả mong đợi giống ví dụ Java.

Với dữ liệu **đa tenant**, phải thêm `tenant_id` ở hai vế và điều kiện bằng nhau, đồng thời thực hiện chính sách quyền truy cập tương ứng. Ví dụ SQL được cố ý đơn giản hóa theo giả định cùng một tenant.

**Không nhầm SQL NULL với bản ghi không tồn tại.** Một `LEFT JOIN` có thể có hàng đối tác thực sự nhưng cột được chọn là null. Nếu cần phân biệt, kiểm tra khóa đối tác không null và trạng thái join theo schema.

### Chỉ mục và tính xác định

Một chỉ mục theo `(user_id,campaign_id,occurred_at)` có thể giúp tìm ứng viên theo scope và thời gian; hiệu quả thực tế phụ thuộc planner, phân bố dữ liệu, cardinality và cơ sở dữ liệu. Điều kiện ở nhiều trường vẫn phải được đo bằng `EXPLAIN` và benchmark.

Tất cả tiêu chí trong `ORDER BY` cần có tính xác định. Nếu `impression_id` không duy nhất hoặc không ổn định, có thể phải dùng khóa sự kiện/phiên bản bổ sung. **Không dựa vào thứ tự hàng tự nhiên của DB** để chọn “bản đầu tiên”.

## 9. Temporal lookup/as-of join: làm giàu bằng bản ghi tham chiếu đúng hiệu lực

Một dạng join quan trọng khác là làm giàu dữ liệu giao dịch bằng **giá hoặc thuộc tính có phiên bản theo thời gian**.

Giả sử bảng giá sản phẩm:

| productId | validFrom | validTo | price |
|---|---|---|---:|
| P1 | 01/11 00:00 | 15/11 00:00 | 100 |
| P1 | 15/11 00:00 | 01/12 00:00 | 120 |

Đơn hàng P1 phát sinh ngày **10/11** phải dùng giá **100**, còn đơn ngày **20/11** dùng giá **120**, bất kể hiện tại giá mới nhất là bao nhiêu.

Điều kiện validity interval:

~~~text
order.productId = price.productId
AND price.validFrom <= order.occurredAt
AND order.occurredAt < price.validTo
~~~

Một bảng tham chiếu có thể sử dụng `validTo = null` để biểu diễn hiệu lực vô hạn **theo hợp đồng**, nhưng không mặc nhiên dùng null ở mọi nguồn. SQL tham khảo:

~~~sql
SELECT o.order_id, o.product_id, p.price
FROM order_lines AS o
LEFT JOIN product_prices AS p
  ON p.product_id = o.product_id
 AND p.valid_from <= o.occurred_at
 AND (
      p.valid_to IS NULL
      OR o.occurred_at < p.valid_to
 );
~~~

Đây là kiểu **valid-time join**, hay còn gặp trong bảng chiều thay đổi chậm kiểu 2 (*SCD Type 2*) khi định nghĩa hiệu lực được quản lý tốt.

### Các rủi ro của bảng lịch sử

- **Khoảng hiệu lực chồng lấn:** một giao dịch có thể ghép với nhiều mức giá; cần ngăn chồng lấn hoặc có quy tắc ưu tiên có kiểm toán.
- **Lỗ hổng thời gian:** không có mức giá nào có hiệu lực tại giao dịch; nên trả unmatched/quarantine theo nghiệp vụ, không tự lấy giá hôm nay.
- **Bản sửa hồi tố:** giá lịch sử bị cập nhật sau khi báo cáo đã công bố; cần version/snapshot và cơ chế đối soát.
- **Đồng nhất thời điểm:** `validFrom` và `validTo` phải cùng hệ quy chiếu thời gian hoặc chuyển đổi đúng timezone.
- **Hai khái niệm thời gian:** *valid time* là lúc giá có hiệu lực trong nghiệp vụ, còn *system time* là lúc hệ thống ghi nhận bản giá. Khi cần tái hiện “báo cáo biết gì vào ngày X?”, có thể cần mô hình **bitemporal**, không chỉ valid-time.

As-of join thường tìm **bản ghi gần nhất không muộn hơn thời điểm cần tra cứu**, kèm điều kiện hiệu lực phù hợp. Nếu không kiểm tra `validTo` hoặc giới hạn độ cũ, nó có thể chọn một bản tham chiếu đã hết hiệu lực. Tên gọi “as-of” không thay thế hợp đồng về phạm vi hiệu lực.

## 10. Batch: toàn bộ dữ liệu đã có nhưng vẫn cần snapshot và cutoff

Với batch hữu hạn, có thể đọc đầy đủ hai tập đầu vào, index theo correlation key và thời gian, sau đó join. Độ tin cậy của kết quả phụ thuộc phạm vi snapshot:

1. **Xác định kỳ nghiệp vụ:** ví dụ sự kiện từ 00:00 đến trước 24:00 giờ Việt Nam, nhưng dữ liệu đến muộn có thể được nhận sau ngày đó.
2. **Xác định cutoff tiếp nhận:** chỉ lấy các bản ghi đã tới hệ thống trước mốc nào? Đừng đánh đồng ngày xảy ra với ngày nhận.
3. **Đọc cùng phiên bản nhất quán:** nếu bảng tham chiếu đổi giữa hai truy vấn, một batch có thể đọc dữ liệu “nửa cũ nửa mới”.
4. **Validate và dedup trước join** theo event ID/phiên bản; nếu hai bản sao cùng event được join thì số lượng cặp có thể tăng.
5. **Đối soát số kết quả:** số bản ghi vế trái, số đã ghép, số unmatched, số candidate và số bị xung đột.
6. **Ghi phiên bản kết quả và trạng thái complete:** chỉ công bố final sau khi ghi sink thành công và xác nhận phạm vi dữ liệu.

Giả sử report ngày 28/11 chạy 00:05 ngày 29/11, nhưng dữ liệu nguồn offline phát sinh 23:59 được đồng bộ lúc 03:00. Nếu batch không có chính sách late-arrival/backfill, một match đúng nghiệp vụ có thể bị bỏ sót mãi. Có thể tạo kết quả sơ bộ rồi tái xử lý/ghi bù theo lịch đối soát.

### Đối soát ở cùng độ hạt

Nếu hợp đồng là **mỗi click tối đa một impression**:

~~~text
clicks_seen = matched_clicks + unmatched_clicks
5 = 3 + 2
~~~

Với all-match join, số **cặp** có thể lớn hơn số click và không nên áp dụng công thức trên để đếm hàng join. Khi lọc lỗi và xử lý quarantine, cần bổ sung các nhánh đó vào phương trình.

## 11. Streaming: join phải nhớ cả hai phía và chấp nhận đến lệch thứ tự

Trong một stream đang chạy, bản ghi đối tác có thể chưa đến khi một bên được xử lý. Điều kiện event time đúng chưa đủ; cần quản lý **trạng thái của hai nguồn**, vị trí thời gian và cách kết thúc chờ.

Ví dụ:

~~~text
Sự kiện nghiệp vụ:
  10:00 Impression I1 phát sinh
  10:04 Click C1 phát sinh

Thứ tự hệ thống nhận:
  10:05 Click C1 đến trước
  10:07 Impression I1 mới đến
~~~

Nếu chỉ giữ những impression **đã được nhận trước click**, C1 sẽ bị gán unmatched dù I1 có event time hợp lệ. Stream join cần có khả năng lưu click chưa ghép hoặc cho phép sửa kết quả khi impression đến muộn.

### Luồng xử lý khái niệm

~~~mermaid
flowchart TD
    A[Impression stream] --> V1[Validate key, timestamp và dedup]
    B[Click stream] --> V2[Validate key, timestamp và dedup]
    V1 --> P[Partition theo scope]
    V2 --> P
    P --> S[Keyed state cho hai phía + event-time index]
    S --> M{Có ứng viên hợp lệ?}
    M -->|Có| R[Áp quy tắc chọn mới nhất và phá hòa]
    M -->|Chưa| W[Chờ theo watermark và lateness]
    W --> M
    R --> O[Upsert kết quả theo clickId]
    W -->|Hết phạm vi chờ| U[UNMATCHED/side output theo hợp đồng]
    O --> C[Checkpoint state, offsets và sink]
    U --> C
~~~

Sơ đồ là **mô hình logic**, không phải cấu hình mặc định của bất kỳ framework nào. Việc chờ và đánh dấu kết thúc cần gắn với watermark thực tế; không đặt vòng lặp chờ vô hạn.

### Watermark, allowed lateness và thời điểm công bố unmatched

**Watermark** phản ánh nhận định của engine về tiến độ event time; nó không cam kết tuyệt đối rằng không còn sự kiện cũ đang đến. Đối với click ở thời điểm `t`, impression hợp lệ phải có event time **≤ t** và **> t-10 phút**. Vì vậy, để khẳng định “không còn impression nào phù hợp”, cần xét tiến độ watermark/allowed lateness **của nguồn impression**, không chỉ nhìn số giây processing time đã chờ.

Một chính sách minh họa:

- Giữ click chưa ghép trong state theo scope.
- Khi có impression mới, kiểm tra liệu nó có làm click đang chờ được ghép hay **thay đổi** impression đã chọn không.
- Công bố kết quả sơ bộ nếu yêu cầu latency thấp, ghi `provisional=true` và có thể **upsert/retract**.
- Chỉ chuyển unmatched sang **final** sau khi mốc event time và thời hạn nhận late theo hợp đồng cho biết khả năng xuất hiện ứng viên mới đã hết.
- Sự kiện đến sau hạn đi vào side output, đối soát hoặc được xử lý theo chính sách, không âm thầm sửa số liệu mà sink không hỗ trợ.

Một click đã tạm gắn với I1 có thể phải đổi sang I2 nếu I2 có event time **gần click hơn** nhưng đến sau. Vì vậy với quy tắc “latest preceding”, **có một match hiện tại không có nghĩa match đã final**.

### Khi nào có thể dọn state?

- Impression `i` với time `ti` chỉ có thể ghép với click trong khoảng **`[ti,ti+10 phút)`**. Nếu watermark/cutoff của click đã vượt biên kết thúc theo chính sách, cộng thêm khả năng late data, state của impression có thể được dọn.
- Click `c` tại time `tc` cần chờ những impression có event time **≤ tc** còn có thể đến muộn. Việc dọn click phụ thuộc watermark của impression và giới hạn chấp nhận late.
- Nếu các nguồn có partition idle, watermark tổng có thể bị giữ lại; engine có thể cần cấu hình nhận diện idle partition nhưng không được đánh đồng **mất kết nối** với **nhàn rỗi an toàn**.
- TTL theo **processing time** đơn giản hơn ở một số hệ thống nhưng có thể xóa state trước khi watermark tiến đủ, dẫn tới mất match khi backlog lớn.

Không thể chỉ đặt `TTL=10 phút` rồi khẳng định đã bao phủ toàn bộ cửa sổ join; còn phải xét **độ trễ nhập, out-of-order, allowed lateness, replay và thời gian khôi phục**.

## 12. Điều kiện thời gian của hai stream không được suy từ processing order

Một số lỗi điển hình:

| Cách làm sai | Hậu quả |
|---|---|
| Chỉ join với bản ghi “đã thấy” trong Map | Bỏ sót sự kiện đối tác đến lệch thứ tự |
| Dùng `System.currentTimeMillis()` thay `occurredAt` | Backlog làm dịch thời gian nghiệp vụ |
| Dùng cùng một timestamp nhận cho toàn bộ batch | Nhiều sự kiện con bị gán sai cửa sổ |
| Đổi thời gian phát sinh khi retry | Bản sao có thể khớp đối tác khác |
| Xóa state ngay sau khi emit match | Không thể thay thế match nếu có ứng viên mới hơn đến muộn |
| Dùng watermark từ một nhánh làm cơ sở chốt cả hai | Dễ chốt sớm khi nhánh khác còn trễ |
| Thấy một partition im lặng rồi coi toàn nguồn hoàn tất | Dễ thiếu dữ liệu khi partition phục hồi |

Với temporal join giữa hai nguồn, phải xác định rõ **tín hiệu hoàn thành của từng phía** và xử lý khác nhau cho bounded source, idle source, source gián đoạn. Một nguồn có thời gian “không có dữ liệu” không đồng nghĩa sẽ không còn sự kiện với event time cũ.

## 13. Phân tán: partition, hot key và tính nhất quán

Nếu impression và click cùng scope được phân tới hai worker **không chia sẻ state**, một trong hai worker có thể không nhìn thấy đối tác. Vì vậy hệ thống thường partition cả hai stream theo **cùng correlation key** (ví dụ `tenantId,userId,campaignId`) hoặc dùng state store/lookup có khả năng phối hợp giữa các worker.

Một số vấn đề quan trọng:

| Rủi ro | Tác động | Hướng xử lý |
|---|---|---|
| Hai nguồn dùng key/normalization khác nhau | Bản ghi cần ghép không cùng partition | Dùng schema, serializer và quy tắc key thống nhất |
| Một scope nhận quá nhiều sự kiện | Hot key, state lớn, latency tăng | Giới hạn scope, thiết kế index/partition phụ có bảo toàn tính đúng |
| Join với nhiều ứng viên | Nổ số cặp và network shuffle | Giới hạn thời gian; chọn rõ all-match hay one-best |
| Rebalance worker | State nằm ở worker cũ | Checkpoint/restore keyed state; fencing ownership |
| Worker crash sau khi ghi sink nhưng trước checkpoint | Replay có thể phát lại match | Stable result key + idempotent upsert/transaction |
| Worker crash sau checkpoint nhưng sink chưa ghi | Có thể mất match | Cần phối hợp commit đầu ra và tiến độ nguồn |
| Collation/clock policy không đồng nhất | Worker chọn ứng viên khác nhau | Policy/version thống nhất; so thời điểm tuyệt đối |
| Retention không đủ | State bị dọn trước khi đối tác tới | TTL dựa trên watermark, lateness và SLO |

Với phạm vi tương quan rất rộng (ví dụ chỉ `campaignId` của chiến dịch có hàng triệu người), một khóa nóng sẽ giữ lượng state khổng lồ. Bổ sung `userId` có thể vừa **đúng nghiệp vụ** vừa giúp phân tán tải. Tuy nhiên việc thêm key chỉ để giảm skew mà làm hỏng ngữ nghĩa correlation là không chấp nhận được; cần tìm phương án partition/index vẫn bảo toàn tất cả cặp hợp lệ.

### Không được hiểu “exactly once” là thuộc tính của phép join

Một phép join có thể xác định duy nhất match theo event time, nhưng output vẫn ghi trùng nếu source phát lại hoặc sink không idempotent. Cần:

1. Dedup từng nguồn bằng event ID và namespace đã xác định.
2. Giữ state correlation theo khóa và thời gian cùng checkpoint.
3. Xác định khóa kết quả ổn định, ví dụ `clickId + policyVersion` cho one-best join.
4. Ghi bằng upsert/idempotent transaction hoặc cơ chế exactly-once phù hợp framework.
5. Kiểm tra replay và late update để không cộng lại số liệu đã ghi.

## 14. Định tuyến bản ghi không khớp, lỗi và trường hợp chưa biết

“Không có match” có thể mang nhiều nghĩa:

| Tình huống | Diễn giải | Hành động khả dĩ |
|---|---|---|
| Scope không đủ trường bắt buộc | Dữ liệu không hợp lệ | Quarantine/repair; không tự join theo null |
| Có scope hợp lệ nhưng không có ứng viên trong batch đã chốt | Unmatched thực sự trong snapshot | Left join với trạng thái `UNMATCHED` hoặc side output |
| Stream mới nhận một bên | **PENDING**, chưa đủ dữ liệu | Chờ state/watermark theo ngân sách |
| Đối tác quá hạn thời gian | Không thỏa temporal policy | Unmatched với reason `OUTSIDE_WINDOW` nếu có thể xác định |
| Có quá nhiều ứng viên | Ambiguous nếu không có quy tắc chọn | Chọn theo policy hoặc quarantine conflict |
| Có hai bản đối tác trùng ID, khác payload | Xung đột dữ liệu nguồn | Kiểm tra/dedup/quarantine, không tùy tiện chọn |
| Kho tham chiếu timeout | Không xác minh được match | Retry/fail, **không** kết luận unmatched |
| Watermark chốt nhưng late event xuất hiện | Quá hạn theo policy | Side output/backfill hoặc correction có kiểm toán |

Cần phân biệt **unmatched hợp lệ** với **lookup thất bại**. Một API tham chiếu trả HTTP 503 không có nghĩa “không có khách hàng”; một truy vấn database timeout không thể được biến thành `Optional.empty()` như lookup thành công nhưng thiếu khóa.

Hợp đồng có thể định nghĩa các trạng thái:

~~~text
MATCHED_PROVISIONAL
MATCHED_FINAL
PENDING
UNMATCHED_FINAL
INVALID_KEY
INVALID_TIME
AMBIGUOUS
SOURCE_UNAVAILABLE
LATE_OUT_OF_POLICY
~~~

Không nhất thiết dùng đủ các trạng thái trong mọi ứng dụng, nhưng nên giữ thông tin để downstream và người vận hành phân biệt lỗi chất lượng với quyết định nghiệp vụ.

## 15. Thời gian, độ chính xác và điều kiện biên

Với timestamp và khoảng, test ở đúng biên là bắt buộc:

- `clickTime == impressionTime`: **được** ghép trong ví dụ.
- `clickTime == impressionTime + 10 phút`: **không** được ghép.
- `clickTime` trước impression dù chỉ 1 nano giây: **không** được ghép nếu yêu cầu click xảy ra sau impression.
- `clickTime` cách impression `9 phút 59 giây 999.999.999 ns`: **được** ghép.
- Hai impression cùng event time: chọn theo `impressionId ASC`, không dựa vào thứ tự nhận.
- Source clock lệch vài phút: dữ liệu có thể trông ngoài phạm vi; cần đánh dấu/điều tra clock skew theo hợp đồng, không sửa timestamp âm thầm.

Một vấn đề thường bị bỏ qua là **độ chính xác của timestamp**: Java `Instant` hỗ trợ nano giây, nhưng DB hoặc broker có thể lưu mili giây/vi giây. Nếu `validTo` lưu ở độ chính xác giây nhưng sự kiện có nano giây, điều kiện đúng/sai tại biên có thể thay đổi do làm tròn/truncate. Cần định nghĩa đơn vị và quy tắc quy đổi timestamp giữa các tầng.

Khi đặt cửa sổ theo **ngày địa phương**, không giả định mọi ngày có 86.400 giây: múi giờ có DST có ngày ngắn/dài khác nhau. Với interval 10 phút ở ví dụ, dùng `Duration.ofMinutes(10)` trên `Instant` thể hiện đúng khoảng thời gian vật lý 10 phút; với “đến hết ngày nghiệp vụ”, dùng lịch và timezone nghiệp vụ để xác định biên.

## 16. Quan sát, ngân sách trạng thái và SLO

Một temporal join đúng không chỉ cần đúng kết quả mà còn phải hoạt động trong giới hạn CPU, RAM, lưu trạng thái và độ trễ.

| Metric | Ý nghĩa |
|---|---|
| `left_events_received_total`, `right_events_received_total` | Đầu vào mỗi phía |
| `left_events_valid_total`, `right_events_valid_total` | Số bản ghi sau validation |
| `join_candidates_examined_total` | Số ứng viên đã kiểm tra |
| `join_matched_total` | Số bản ghi trái có match theo hợp đồng one-best |
| `join_unmatched_total` | Số bản ghi trái chốt unmatched |
| `join_pending_total` | Bản ghi đang chờ đối tác |
| `join_ambiguous_total` | Nhiều ứng viên khi policy không cho phép tự chọn |
| `join_corrections_total` | Số match thay đổi vì late event/version |
| `join_time_gap_seconds` | Chênh event time của hai bản ghi đã ghép |
| `join_state_entries`, `join_state_bytes` | Số bản ghi và dung lượng state |
| `join_state_evictions_total` | Bản ghi bị xóa theo retention |
| `watermark_lag_seconds` | Độ chậm tiến độ event time |
| `late_events_total` | Sự kiện đến muộn theo policy |
| `join_processing_latency_seconds` | Thời gian xử lý/ghép |
| `checkpoint_age_seconds`, `sink_commit_failures_total` | Quan sát rủi ro phục hồi |

Nên đo **phân bố số ứng viên trên mỗi bản ghi trái** (p50/p95/p99/max) để phát hiện key nóng và nổ cardinality. Metric label chỉ nên chứa các nhóm ít cardinality như tên pipeline, loại nguồn, trạng thái và policy version; không đặt trực tiếp `clickId`, `userId`, `orderId` làm nhãn metric.

### Ngân sách ví dụ

Giả sử nguồn A tạo 2.000 sự kiện/giây và phải giữ 15 phút để chờ ghép. Nếu mọi sự kiện đều cần state cho toàn thời hạn:

~~~text
2.000 events/s × 15 × 60 s = 1.800.000 state entries
~~~

Nếu mỗi entry thực đo tốn trung bình 300 byte kể cả overhead được tính trong mô hình, riêng số entry đó đã khoảng **540 MB**, chưa kể index, checkpoint, serializer, buffer, GC, dữ liệu nguồn B và bộ nhớ của engine. Các số là **ví dụ dự toán**, không phải cấu hình khuyến nghị mặc định.

Cần đo trên tải thực tế: retention, độ lệch timestamp, tỷ lệ unmatched, số candidate, hot key, kích thước payload, checkpoint size/duration và hành vi khi broker bị backlog. Nếu state vượt ngân sách, phải giảm phạm vi hợp đồng bằng quyết định nghiệp vụ, cải thiện index/storage, điều tiết tải hoặc chọn architecture khác; không tự rút TTL khiến kết quả sai mà vẫn báo đầy đủ.

## 17. Bộ kiểm thử nghiệp vụ và kỹ thuật

| Tình huống | Dữ liệu thử | Kỳ vọng |
|---|---|---|
| Cùng scope, trong cửa sổ | C1 tại 10:07, I2 tại 10:06 | Ghép I2 |
| Có nhiều ứng viên hợp lệ | C1 có I1 và I2 | Chọn I2 theo latest preceding |
| Khác user | C1 và I3 | Không ghép |
| Khác campaign | C1 và I4 | Không ghép |
| Bằng thời điểm đầu | C4 tại 10:02, I4 tại 10:02 | Ghép |
| Bằng mốc hết hạn | C5 tại 10:16, I2 tại 10:06 | Không ghép do biên phải mở |
| Vượt khoảng | C2 tại 10:17, I2 tại 10:06 | Không ghép |
| Click xảy ra trước impression | Click 10:01, impression 10:02 | Không ghép |
| Hai impression hòa timestamp | I7 và I8 cùng 10:06 | Chọn `impressionId` nhỏ hơn |
| Thiếu scope | `campaignId=null` | Quarantine; không tạo nhóm khóa null chung |
| Hai tenant cùng user/campaign | Tenant T1 và T2 | Không cross-tenant join |
| Source replay | Hai bản cùng `eventId` | Dedup, không nhân match |
| Payload xung đột cùng event ID | Cùng ID, nội dung khác | Phát hiện conflict theo chính sách |
| Click đến trước impression | C1 nhận trước I2 | Vẫn ghép đúng khi state/watermark cho phép |
| Impression mới hơn đến muộn | C1 tạm ghép I1, I2 đến sau | Upsert thành I2 hoặc giữ provisional theo policy |
| Quá allowed lateness | I2 đến sau mốc chốt | Side output/backfill hoặc handling được công bố |
| Nguồn đối tác timeout | Lookup thất bại | `SOURCE_UNAVAILABLE`, không tuyên bố unmatched |
| Bản tham chiếu hết hiệu lực | Order time đúng `validTo` | Không ghép version cũ do khoảng nửa mở |
| Bảng lịch sử chồng lấn | Hai mức giá cùng hiệu lực | Phát hiện nhiều ứng viên/xung đột |
| SQL all-match vs one-best | Một click có hai impression | All-match có 2 hàng; one-best có 1 |
| Chia lại partition | Một key chuyển worker | State khôi phục, kết quả không mất/trùng |
| Crash sau sink trước checkpoint | Worker restart | Idempotent result key, không nhân đôi |
| Input hoàn toàn rỗng | Không có click | Không phát match giả; completion theo mode nguồn |
| Tải lớn/hot key | Một scope có rất nhiều sự kiện | Đúng kết quả và không vượt ngân sách state |

Nên kiểm thử riêng **độ chính xác thời gian**, **cardinality**, **tình trạng dữ liệu thiếu/late**, **kết quả sau replay** và **trạng thái checkpoint/sink**. Chỉ đếm số hàng output mà không đối chiếu pair ID và event time có thể bỏ sót nhiều lỗi.

### Ví dụ bất biến kiểm toán

Với chính sách mỗi click hợp lệ được gán một trong ba trạng thái **MATCHED**, **UNMATCHED** hoặc **PENDING** tại một thời điểm quan sát:

~~~text
validated_clicks
    = matched_clicks
    + unmatched_clicks
    + pending_clicks
~~~

Nếu còn nhánh `INVALID/QUARANTINE`, cần tính chúng riêng ở phía dữ liệu trước validation; không đưa bản ghi lỗi vào mẫu số của bất biến dành cho click hợp lệ.

Đối với kết quả cuối cùng sau khi cả hai nguồn đã hoàn tất và mọi pending đều được giải quyết:

~~~text
final_valid_clicks = final_matched_clicks + final_unmatched_clicks
~~~

Bất biến trên chỉ áp dụng khi **one-best** và mỗi click được phân loại đúng một lần. Với *all-match* hoặc một click ghép nhiều đối tác, phải đếm **số cặp** và **số click riêng biệt** bằng hai chỉ số khác nhau.

## 18. Lỗi thường gặp và cách tránh

1. **Join chỉ theo ID thực thể:** không giới hạn session/tenant/campaign hoặc thời gian, dẫn tới ghép nhầm.
2. **Dùng thời điểm nhận thay thời điểm phát sinh:** retry/backlog làm thay đổi liên kết nghiệp vụ.
3. **Quên biên nửa mở:** sự kiện ở đúng hạn 10 phút có thể bị tính hai lần hoặc sai policy.
4. **Cho rằng interval join luôn một-một:** một click có thể có nhiều impression hợp lệ.
5. **Lấy bản đầu tiên trong List/Map không có thứ tự ổn định:** kết quả khác giữa lần chạy, partition hoặc replay.
6. **Chọn latest mà không có tie-breaker:** bản ghi đồng thời điểm được chọn tùy ý.
7. **Dùng `Map<Scope,Event>` chỉ giữ bản gần nhất khi vẫn cần lịch sử:** bỏ mất ứng viên hợp lệ cho click có event time cũ đến muộn.
8. **Phát unmatched ngay khi không thấy đối tác:** sự kiện đối tác có thể đến trễ.
9. **Không sửa match sơ bộ khi ứng viên tốt hơn đến:** số liệu attribution hoặc enrichment bị sai.
10. **Đặt TTL bằng đúng khoảng join mà không xét lateness:** mất state khi pipeline bị chậm.
11. **Không định nghĩa trạng thái lookup lỗi:** timeout bị coi như “không có đối tác”.
12. **Không version bảng tham chiếu:** giao dịch lịch sử bị ghép với giá hiện tại.
13. **Không kiểm soát overlap của hiệu lực:** một giao dịch ghép nhiều version giá ngoài ý muốn.
14. **Không đồng bộ khóa partition hai nguồn:** hai worker không nhìn thấy state của nhau.
15. **Không dedup trước join hoặc không bảo đảm sink idempotent:** restart làm nhân số cặp/tổng.
16. **Không kiểm chứng cardinality sau join:** downstream gom nhóm/tổng hợp bị nhân giá trị gốc.

## 19. Checklist thiết kế ghép theo thời gian và tương quan

- [ ] Đã xác định chính xác **phạm vi tương quan** (tenant, entity, session, campaign, event type, source khi cần).
- [ ] Khóa correlation có schema, validation, chính sách missing/null và chuẩn hóa nhất quán.
- [ ] Đã chọn **event time, ingestion time hoặc processing time** phù hợp ý nghĩa nghiệp vụ.
- [ ] Điều kiện thời gian ghi rõ chiều, duration, biên `[start,end)`, đơn vị và timezone.
- [ ] Đã phân biệt interval join, as-of join, validity join và join theo cửa sổ.
- [ ] Đã xác định cardinality: all matches, one-best, one-to-one, semi/anti join và tie-breaker.
- [ ] Có chính sách cho `PENDING`, unmatched, dữ liệu sai, lookup timeout, nguồn gián đoạn, sự kiện muộn.
- [ ] Với giá/tham chiếu lịch sử, có `validFrom/validTo`, snapshot/version, quy tắc overlap/gap và sửa hồi tố.
- [ ] Với batch, có snapshot, cutoff, dedup, đối soát, kết thúc nguồn và sink commit.
- [ ] Với streaming, có state hai phía, watermark, allowed lateness, TTL, idle partition và correction/upsert.
- [ ] Với phân tán, hai phía dùng cùng partitioning theo scope, state checkpoint/restore và xử lý hot key.
- [ ] Có ước lượng cardinality, state bytes, độ trễ và backpressure theo lưu lượng thật.
- [ ] Đã kiểm thử biên thời gian, nhiều ứng viên, event đến ngược thứ tự, replay, crash, cross-tenant và kết quả sau commit.

**Ghi nhớ:** Ghép đúng không đơn giản là hai bản ghi có chung một khóa. Trong DATA_PROCESSING, **phạm vi tương quan** quyết định *ai có thể ghép với ai*, **điều kiện thời gian** quyết định *khi nào hai bản ghi liên quan*, còn **quy tắc lựa chọn và trạng thái** quyết định *ghép bao nhiêu cặp, xử lý dữ liệu muộn và công bố kết quả thế nào*. Một temporal join đáng tin cậy phải giữ nguyên event time, có giới hạn tài nguyên, hỗ trợ kiểm chứng và khôi phục nhất quán từ batch đến streaming và hệ phân tán.
