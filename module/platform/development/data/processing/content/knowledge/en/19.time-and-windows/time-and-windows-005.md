# Cửa sổ phiên theo khoảng ngừng hoạt động (session window)

> **Chương:** Thời gian và cửa sổ  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; vận dụng Java Collections/Stream API, phân biệt batch, streaming, xử lý phân tán và quản lý state, event time, backpressure, lỗi cùng kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **session window** là cửa sổ có biên được xác định từ chuỗi hoạt động của một **khóa nghiệp vụ**, và phân biệt nó với tumbling/sliding window có biên thời gian định sẵn.
2. Xác định **inactivity gap**, event time, khóa nhóm, điểm bắt đầu, sự kiện cuối, thời điểm phiên hết hoạt động và quy tắc cho trường hợp **khoảng cách đúng bằng gap**.
3. Từ cùng một tập sự kiện, lập các phiên theo từng tài khoản, tính `count`/`sum` và nhận diện **sự kiện đến muộn có thể nối hai phiên** vốn đang tách rời.
4. Viết chương trình **Java 17 với record, Collections và Stream API** để tạo các phiên từ tập dữ liệu hữu hạn đã được dedup và sắp theo khóa/thời gian; hiểu giới hạn khi chuyển sang streaming liên tục.
5. Thiết kế **keyed state**, timer, watermark, allowed lateness, retention, trigger và giao thức **merge/retraction/update** cho phiên có thể thay đổi.
6. Giải thích sự khác nhau giữa **event-time session** và **processing-time session**, cùng tác động của dữ liệu trễ, lệch giờ, replay và ranh giới micro-batch.
7. Phân tích chi phí state, số khóa đang hoạt động, hot key, checkpoint, phân vùng, backpressure và khả năng phục hồi.
8. Viết bất biến/ca kiểm thử để chứng minh không mất, không nhân bản đóng góp và không công bố hai phiên cũ như hai kết quả cuối sau khi chúng được gộp.

## 2. Bài toán: phiên hoạt động của tài khoản trong dòng sự kiện

Giả sử DATA_PROCESSING cần thống kê **các phiên thanh toán đã thu** của từng tài khoản. Một phiên tương ứng với một chuỗi sự kiện `CAPTURED` mà **không có khoảng ngừng hoạt động đủ dài** giữa hai sự kiện liên tiếp theo *event time*. Nghiệp vụ chọn:

- **Khóa phiên:** `accountId`; nếu nhiều tenant có ID trùng nhau thì phải đổi thành `(tenantId, accountId)`.
- **Khoảng ngừng hoạt động:** \(G=5\) phút.
- **Ngữ nghĩa biên trong bài này:** hai sự kiện **thuộc cùng phiên khi khoảng cách thời gian nhỏ hơn 5 phút**. Khoảng cách **đúng 5 phút** bắt đầu phiên mới.
- **Đồng hồ:** `occurredAt` được parse thành `Instant` UTC, không lấy giờ nhận vào consumer.
- **Phạm vi tiền:** `CAPTURED` đã xác thực, `amountVnd` nguyên dương, chưa xét refund/chargeback hoặc bản sửa nghiệp vụ.
- **Gửi lại:** cùng `eventId` và cùng payload CAPTURED là một delivery lặp, chỉ được đóng góp một lần.

Bộ dữ liệu minh họa có thứ tự **đến consumer** sau đây. Mọi mốc giờ đều thuộc **2026-11-29 UTC**:

| Lần nhận | eventId | accountId | Loại | Event time | amountVnd |
| ---: | --- | --- | --- | --- | ---: |
| 1 | EVT-01 | A | CAPTURED | 10:00 | 100000 |
| 2 | EVT-02 | A | CAPTURED | 10:03 | 30000 |
| 3 | EVT-03 | A | CAPTURED | 10:08 | 50000 |
| 4 | EVT-04 | A | CAPTURED | 10:11 | 20000 |
| 5 | EVT-05 | A | CAPTURED | 10:25 | 40000 |
| 6 | EVT-06 | B | CAPTURED | 10:01 | 70000 |
| 7 | EVT-07 | B | CAPTURED | 10:04 | 10000 |
| 8 | EVT-08 | B | CAPTURED | 10:09 | 20000 |
| 9 | EVT-02 | A | CAPTURED | 10:03 | 30000 (delivery lặp) |
| 10 | EVT-10 | A | FAILED | 10:02 | 5000 (không tính KPI) |
| 11 | EVT-09 | A | CAPTURED | 10:06 | 15000 (**đến muộn**) |

Có **11 deliveries**, trong đó:

- **9** sự kiện CAPTURED phân biệt sau dedup.
- **1** bản giao lặp của EVT-02.
- **1** sự kiện FAILED hợp lệ bị lọc khỏi KPI thu tiền.

Điểm đặc biệt: EVT-09 phát sinh lúc **10:06**, nhưng đến **sau khi consumer đã nhận cả sự kiện 10:25**. Nó có thể **nối hai phiên A đã hình thành trước đó**. Đây là khác biệt cốt lõi của session window so với việc chỉ đếm số lượng trong các phút cố định.

## 3. Khái niệm và ngữ nghĩa của session window

### 3.1. Một phiên được tạo từ những khoảng hoạt động liên tiếp

Với một khóa \(k\), xét các sự kiện hợp lệ đã dedup và **sắp tăng theo event time**:

\[
t_1 \le t_2 \le \dots \le t_n.
\]

Với inactivity gap \(G>0\), bài này quy định:

\[
\text{sameSession}(t_{i-1},t_i)
\iff t_i-t_{i-1}<G.
\]

Khi \(t_i-t_{i-1}\ge G\), sự kiện \(t_i\) bắt đầu một phiên mới.

Đây là quy ước **ngưỡng nghiêm ngặt** của bài. Các hệ thống hoặc hợp đồng khác có thể định nghĩa “ngừng hoạt động **quá** G” và cho phép hai sự kiện cách nhau **đúng G** được nối; cần kiểm tra engine cụ thể và **test trường hợp đúng biên**. Không nên chuyển quy ước giữa engine mà bỏ qua điều kiện bằng.

### 3.2. Biểu diễn khoảng thời gian

Với một phiên có:

- `firstEventTime`: thời điểm sớm nhất trong phiên.
- `lastEventTime`: thời điểm muộn nhất của một sự kiện thuộc phiên.
- `gap`: khoảng ngừng hoạt động đã chốt.

Trong mô hình bài học, khoảng cửa sổ được biểu diễn nửa mở:

\[
\mathrm{sessionInterval}
=[\mathrm{firstEventTime},\mathrm{lastEventTime}+G).
\]

**`lastEventTime` không phải `sessionEndExclusive`.** Ví dụ cuối cùng xảy ra lúc **10:11**, gap 5 phút, nên thời điểm hết hoạt động của phiên là **10:16**. Không có nghĩa đã thật sự xuất hiện một sự kiện ở 10:16.

Khoảng nửa mở `[start,end)` phù hợp với quy ước bài này: một sự kiện tại **chính end** không nằm trong cửa sổ cũ và có thể bắt đầu phiên khác.

Khi ghi output, nên phân biệt:

| Trường | Ý nghĩa |
| --- | --- |
| `sessionStart` | Event time của sự kiện đầu tiên |
| `lastEventTime` | Event time của sự kiện cuối thực tế |
| `sessionEndExclusive` | `lastEventTime + inactivityGap` |
| `eventCount` | Số CAPTURED phân biệt đã chấp nhận |
| `totalVnd` | Tổng tiền hợp lệ sau dedup |
| `sessionStatus` | Tạm thời, có thể sửa, hay đã chốt theo policy |
| `outputRevision` | Phiên bản xuất bản để downstream thay thế/retract |

**Phiên không nhất thiết có độ dài cố định.** Một phiên có nhiều sự kiện nối tiếp có thể kéo dài hàng giờ dù gap chỉ là 5 phút.

### 3.3. Một khóa khác tạo phiên khác

Hai event A/10:01 và B/10:02 **không được nối thành cùng phiên**, dù chỉ cách nhau một phút, vì thuộc hai tài khoản.

Trong hệ đa tenant, `accountId=A` của tenant X không mặc nhiên là cùng tài khoản A của tenant Y. Thiếu `tenantId` trong khóa có thể **ghép sai phiên**, làm lộ tương quan dữ liệu hoặc trộn tổng tiền giữa khách.

### 3.4. So với tumbling/sliding window

| Đặc điểm | Tumbling | Sliding/hopping | Session |
| --- | --- | --- | --- |
| Biên cửa sổ | Theo lưới thời gian cố định | Theo lưới thời gian có bước trượt | Theo **hoạt động và gap** |
| Độ dài | Cố định | Cố định, có thể chồng | **Biến thiên** |
| Một event thuộc bao nhiêu window? | Thường một | Có thể nhiều | Một phiên cuối cho mỗi khóa, theo policy bài này |
| Ví dụ | [10:00,10:05), [10:05,10:10) | 5 phút, bước 1 phút | Chuỗi click/thu tiền cách nhau `<5` phút |
| Ranh giới liên quan user/account? | Không bắt buộc | Không bắt buộc | Thường **có khóa hoạt động** |
| Event muộn | Cập nhật window cũ | Có thể cập nhật nhiều window | Có thể **mở rộng hoặc gộp hai phiên** |
| State/timer | Theo key × window cố định | Nhiều window chồng | Theo key × phiên động |

Không nên gọi “đếm theo phút” là sessionization. Với session, nếu một tài khoản liên tục hoạt động mỗi 2 phút trong 60 phút, có thể đó là **một phiên dài**, không phải 30 phiên theo phút.

## 4. Phân phiên trên dữ liệu mẫu với gap 5 phút

### 4.1. Sắp theo event time rồi xét từng tài khoản

Sau lọc FAILED và dedup EVT-02, các thời điểm hợp lệ theo **từng khóa**:

~~~text
Account A:
  10:00 (EVT-01, 100000)
  10:03 (EVT-02,  30000) -> cách 3 phút, cùng phiên
  10:06 (EVT-09,  15000) -> cách 3 phút, cùng phiên
  10:08 (EVT-03,  50000) -> cách 2 phút, cùng phiên
  10:11 (EVT-04,  20000) -> cách 3 phút, cùng phiên
  10:25 (EVT-05,  40000) -> cách 14 phút, phiên mới

Account B:
  10:01 (EVT-06, 70000)
  10:04 (EVT-07, 10000) -> cách 3 phút, cùng phiên
  10:09 (EVT-08, 20000) -> cách đúng 5 phút, phiên mới
~~~

### 4.2. Kết quả cuối sau khi xét mọi event hợp lệ

| Account | Phiên bắt đầu | Sự kiện cuối | End exclusive | Count | Sum (VND) |
| --- | --- | --- | --- | ---: | ---: |
| A | 10:00 | 10:11 | 10:16 | 5 | **215000** |
| A | 10:25 | 10:25 | 10:30 | 1 | **40000** |
| B | 10:01 | 10:04 | 10:09 | 2 | **80000** |
| B | 10:09 | 10:09 | 10:14 | 1 | **20000** |
| **Tổng** | | | | **9** | **355000** |

Đối soát:

\[
215000+40000+80000+20000=355000\ \mathrm{VND}.
\]

Và:

\[
5+1+2+1=9\ \text{sự kiện CAPTURED phân biệt}.
\]

Đúng **5 phút** giữa B/10:04 và B/10:09 làm hai phiên tách nhau theo quy ước \( \Delta \ge G \Rightarrow \) bắt đầu phiên mới. Nếu chuyển sang engine với quy tắc biên khác, riêng trường hợp này có thể đổi; phải xác nhận bằng test.

### 4.3. Hai sự kiện đủ gần chưa chắc là một phiên nếu khác khóa

Khoảng thời gian không tự xác định quan hệ. A/10:25 cách B/10:09 16 phút, hiển nhiên không liên quan, nhưng **kể cả A/10:03 và B/10:04 cách một phút** vẫn là hai chuỗi hoạt động riêng.

Sessionization phải có **khóa phân vùng** rõ ràng; muốn tính số phiên của **cả hệ thống**, sau khi tạo phiên theo từng khóa mới thực hiện aggregation trên kết quả, không bỏ accountId ngay từ đầu.

## 5. Sự kiện đến muộn có thể nối hai phiên đã tách

### 5.1. Trước khi EVT-09 đến

Giả sử consumer đã nhận các event EVT-01 đến EVT-08 (chưa có EVT-09). Đối với **A**:

~~~text
EVT-01 @10:00 -> 100000
EVT-02 @10:03 ->  30000
     [Phiên A1: 10:00..10:03, count=2, sum=130000]
     endExclusive = 10:08

EVT-03 @10:08 ->  50000
EVT-04 @10:11 ->  20000
     [Phiên A2: 10:08..10:11, count=2, sum=70000]
     endExclusive = 10:16

EVT-05 @10:25 ->  40000
     [Phiên A3: 10:25..10:25, count=1, sum=40000]
     endExclusive = 10:30
~~~

A1 và A2 tách vì khoảng 10:03 → 10:08 đúng **5 phút**, không nhỏ hơn G.

### 5.2. EVT-09 @10:06 là sự kiện bắc cầu

Khi nhận **EVT-09 (A, 10:06, 15000)**:

~~~text
A1: 10:00 ---- 10:03       (end exclusive = 10:08)
                      \
                       EVT-09 @10:06
                              \
A2:                10:08 ---- 10:11  (end exclusive = 10:16)

Sau khi sắp theo event time:
10:00 -> 10:03 -> 10:06 -> 10:08 -> 10:11
       3 phút     3 phút     2 phút     3 phút
=> Một phiên hợp nhất: A/10:00..10:11
   count = 2 + 1 + 2 = 5
   sum   = 130000 + 15000 + 70000 = 215000
   endExclusive = 10:16
~~~

**Đây không chỉ là “cập nhật tổng A1”.** EVT-09 có thể khiến **A1 và A2 nhập thành một phiên**, thay đổi số lượng phiên, khóa định danh session và các hàng kết quả đã công bố.

Một hệ thống streaming thực sự phải có **mergeable session state** hoặc thuật toán cho phép tìm/ghép các phiên gần sự kiện mới. Nếu đã chỉ giữ **phiên hiện tại** theo processing time rồi xóa A1, consumer có thể không tái dựng được phép nối này.

### 5.3. Nếu A1 và A2 đã được công bố tạm thời

Giả sử sink từng có:

~~~text
A1 -> count=2, sum=130000
A2 -> count=2, sum=70000
~~~

Sau EVT-09, output đúng là:

~~~text
A_merged -> count=5, sum=215000
~~~

Nếu chỉ **append** A_merged mà vẫn để A1, A2 được consumer tính như **kết quả cuối**, grand total sẽ bị nhân bản 200000 VND.

Một giao thức đúng phải mô tả:

1. **Retract/delete** hoặc đánh dấu superseded các phiên A1/A2.
2. **Upsert** phiên hợp nhất với một phiên bản output mới, hoặc phát **changelog có ngữ nghĩa** tương đương.
3. Bảo đảm consumer phân biệt **tổng thay thế** với **delta**.
4. Cập nhật checkpoint/state và sink theo ranh giới có thể replay an toàn.
5. Lưu lineage/version đủ để biết kết quả mới đã thay kết quả nào.

Nếu output chỉ được công bố **sau khi phiên được chốt cuối cùng** theo lateness policy, có thể tránh nhiều kết quả tạm, đổi lại latency cao hơn và state phải giữ lâu hơn.

### 5.4. ID của một phiên có thể thay đổi khi merge

Với cửa sổ cố định, `(accountId, windowStart)` thường là khóa ổn định. Với session, `sessionStart` hoặc `sessionEnd` có thể **thay đổi vì sự kiện đến muộn hoặc merge**. Nếu lấy khóa output bằng `(accountId, startTime)` mà một phiên được kéo dài về phía quá khứ, khóa đó có thể đổi.

Cần thiết kế:

- ID session do engine quản lý và **mapping từ old IDs đến merged ID**, hoặc
- Changelog với `delete old keys` + `insert/upsert new key`, hoặc
- Một cơ chế publish phiên bản snapshot để consumer chỉ đọc **bộ phiên cuối của một revision**.

Không nên mặc định một ID session lấy từ mốc bắt đầu **bất biến suốt đời** khi hệ thống cho phép gộp lại các phiên.

## 6. Thuật toán trên tập hữu hạn đã sắp xếp

### 6.1. Điều kiện giúp quét một lượt

Nếu các sự kiện đã:

- Được validate và chuẩn hóa `eventTime`.
- Dedup đúng theo `eventId`/business contract.
- Sắp xếp theo `(accountId, eventTime, eventId)`.

Ta có thể quét:

~~~text
currentSession = none

for mỗi event theo thứ tự đã sắp:
    nếu currentSession chưa có:
        bắt đầu phiên mới
    nếu account khác:
        ghi phiên trước, bắt đầu phiên mới
    nếu eventTime >= lastEventTime + gap:
        ghi phiên trước, bắt đầu phiên mới
    ngược lại:
        cập nhật end, count, sum của phiên hiện tại

sau vòng lặp:
    ghi phiên cuối nếu có
~~~

Với input đã sắp, chỉ cần giữ **một session accumulator** cho phép quét đó. Tuy nhiên **để có dữ liệu đã sắp**, ta có thể phải trả chi phí `sort`/`external merge sort`; không được nhận đoạn mã quét một lượt rồi kết luận toàn pipeline dùng bộ nhớ \(O(1)\).

### 6.2. Vì sao không thể xử lý trực tiếp theo thứ tự đến rồi đóng ngay?

Trong ví dụ, EVT-09 (A/10:06) đến **sau A/10:25**. Nếu ta chỉ xét khoảng cách từ **event cuối cùng vừa nhận** tới EVT-09, chênh lệch âm hoặc đảo thứ tự khiến việc phân phiên sai.

Trong streaming, dữ liệu có thể không theo event time. Cần giữ **các phiên chưa chốt theo từng khóa**, có thể tìm các khoảng mà event đến muộn sẽ kéo dài/ghép, và quyết định khi nào có thể dọn state dựa trên watermark/lateness. Đó là năng lực của session-window operator có trạng thái; Java Collections demo sau đây không tự cung cấp nó.

## 7. Java 17: phiên hóa và đối soát trên dữ liệu mẫu

### 7.1. Phạm vi và điều kiện

Ví dụ Java 17 là **batch oracle trên tập hữu hạn**: nó lấy các deliveries đã có, lọc FAILED, dedup CAPTURED theo eventId, sắp theo `(accountId, eventTime, eventId)` rồi tạo session. Đây là cách dễ kiểm tra ngữ nghĩa trước khi triển khai trên broker/engine streaming.

Giới hạn minh bạch:

- Toàn bộ tập mẫu được lưu trong một `List` để học; **không phải thuật toán streaming vô hạn**.
- Không có checkpoint, Kafka, state backend, watermark, allowed lateness, SCD, transaction hay sink thật.
- `eventId` CAPTURED lặp với **cùng payload** được bỏ qua; nếu cùng ID nhưng payload khác, báo lỗi. Không tự hiểu khác payload là revision hợp lệ.
- `FAILED` được lọc; giao dịch chưa thu không góp vào KPI tiền thu.
- `gap=Duration.ofMinutes(5)` và quy tắc **nếu khoảng cách đúng gap thì tách phiên**.
- Thời gian dùng `Instant`; không phụ thuộc timezone hệ thống.
- Tiền nguyên VND dương, không có hoàn tiền/chargeback, dùng `Math.addExact` để phát hiện overflow.

### 7.2. Chương trình đầy đủ

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SessionWindowExample {

    enum EventType { CAPTURED, FAILED }

    record Event(
        String eventId,
        String accountId,
        EventType type,
        Instant eventTime,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || type == null || eventTime == null
                    || amountVnd < 0
                    || (type == EventType.CAPTURED && amountVnd == 0)) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record Session(
        String accountId,
        Instant start,
        Instant lastEventTime,
        long count,
        long totalVnd
    ) {
        Instant endExclusive(Duration gap) {
            return lastEventTime.plus(gap);
        }
    }

    record DedupResult(
        List<Event> events,
        long duplicateDeliveries,
        long filteredDeliveries
    ) {}

    static DedupResult normalizeAndDedup(
        List<Event> deliveries
    ) {
        Map<String, Event> seen = new HashMap<>();
        long duplicates = 0L;
        long filtered = 0L;

        for (Event event : deliveries) {
            if (event.type() != EventType.CAPTURED) {
                filtered = Math.addExact(filtered, 1L);
                continue;
            }

            Event previous =
                seen.putIfAbsent(event.eventId(), event);

            if (previous != null) {
                if (!previous.equals(event)) {
                    throw new IllegalStateException(
                        "Conflicting eventId: " + event.eventId()
                    );
                }
                duplicates = Math.addExact(duplicates, 1L);
            }
        }

        List<Event> ordered = seen.values().stream()
            .sorted(
                Comparator.comparing(Event::accountId)
                    .thenComparing(Event::eventTime)
                    .thenComparing(Event::eventId)
            )
            .toList();

        return new DedupResult(ordered, duplicates, filtered);
    }

    static List<Session> buildSessions(
        List<Event> ordered, Duration gap
    ) {
        if (gap == null || gap.isNegative() || gap.isZero()) {
            throw new IllegalArgumentException("Gap must be positive");
        }

        List<Session> result = new ArrayList<>();
        Session current = null;

        for (Event event : ordered) {
            boolean shouldStartNew =
                current == null
                || !current.accountId().equals(event.accountId())
                // Đúng bằng endExclusive => tạo phiên mới.
                || !event.eventTime().isBefore(
                    current.endExclusive(gap)
                );

            if (shouldStartNew) {
                if (current != null) {
                    result.add(current);
                }
                current = new Session(
                    event.accountId(),
                    event.eventTime(),
                    event.eventTime(),
                    1L,
                    event.amountVnd()
                );
            } else {
                current = new Session(
                    current.accountId(),
                    current.start(),
                    event.eventTime(),
                    Math.addExact(current.count(), 1L),
                    Math.addExact(
                        current.totalVnd(), event.amountVnd()
                    )
                );
            }
        }

        if (current != null) {
            result.add(current);
        }
        return result;
    }

    static List<Event> sampleDeliveries() {
        return List.of(
            new Event("EVT-01", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:00:00Z"), 100_000),
            new Event("EVT-02", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:03:00Z"), 30_000),
            new Event("EVT-03", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:08:00Z"), 50_000),
            new Event("EVT-04", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:11:00Z"), 20_000),
            new Event("EVT-05", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:25:00Z"), 40_000),
            new Event("EVT-06", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:01:00Z"), 70_000),
            new Event("EVT-07", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:04:00Z"), 10_000),
            new Event("EVT-08", "B", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:09:00Z"), 20_000),
            // Bản giao lặp EVT-02: cùng ID và nội dung.
            new Event("EVT-02", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:03:00Z"), 30_000),
            // FAILED không thuộc KPI tiền đã thu.
            new Event("EVT-10", "A", EventType.FAILED,
                Instant.parse("2026-11-29T10:02:00Z"), 5_000),
            // Đến sau nhưng event time 10:06: nối hai phiên A.
            new Event("EVT-09", "A", EventType.CAPTURED,
                Instant.parse("2026-11-29T10:06:00Z"), 15_000)
        );
    }

    public static void main(String[] args) {
        Duration gap = Duration.ofMinutes(5);
        List<Event> deliveries = sampleDeliveries();

        DedupResult dedup = normalizeAndDedup(deliveries);
        List<Session> sessions =
            buildSessions(dedup.events(), gap);

        System.out.printf(
            "deliveries=%d capturedUnique=%d duplicates=%d filtered=%d%n",
            deliveries.size(),
            dedup.events().size(),
            dedup.duplicateDeliveries(),
            dedup.filteredDeliveries()
        );

        for (Session session : sessions) {
            System.out.printf(
                "%s [%s, %s) count=%d total=%d%n",
                session.accountId(),
                session.start(),
                session.endExclusive(gap),
                session.count(),
                session.totalVnd()
            );
        }

        long acceptedCount = sessions.stream()
            .mapToLong(Session::count)
            .reduce(0L, Math::addExact);

        long total = sessions.stream()
            .mapToLong(Session::totalVnd)
            .reduce(0L, Math::addExact);

        if (acceptedCount != dedup.events().size()
                || sessions.size() != 4
                || total != 355_000L) {
            throw new AssertionError("Session reconciliation failed");
        }

        System.out.printf(
            "sessions=%d accepted=%d total=%d%n",
            sessions.size(), acceptedCount, total
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Kết quả dự kiến:

~~~text
deliveries=11 capturedUnique=9 duplicates=1 filtered=1
A [2026-11-29T10:00:00Z, 2026-11-29T10:16:00Z) count=5 total=215000
A [2026-11-29T10:25:00Z, 2026-11-29T10:30:00Z) count=1 total=40000
B [2026-11-29T10:01:00Z, 2026-11-29T10:09:00Z) count=2 total=80000
B [2026-11-29T10:09:00Z, 2026-11-29T10:14:00Z) count=1 total=20000
sessions=4 accepted=9 total=355000
RECONCILIATION=PASS
~~~

### 7.3. Vì sao code cho đúng bốn phiên?

- `normalizeAndDedup` dùng `Map<eventId,Event>` để bỏ bản EVT-02 được giao lặp, phát hiện payload cùng ID nhưng khác nhau, và lọc FAILED.
- `sorted` theo account và event time đưa EVT-09/10:06 vào đúng vị trí **trước** EVT-03/10:08, dù nó đến sau ở nguồn.
- `buildSessions` xét sự kiện **đã sắp**, so với `lastEventTime + gap`. Khoảng **bé hơn gap** làm nối; **bằng hoặc lớn hơn gap** bắt đầu phiên mới.
- A/10:00, A/10:03, A/10:06, A/10:08 và A/10:11 nối được thành một phiên. A/10:25 cách 14 phút nên thành phiên khác.
- B/10:04 và B/10:09 cách **đúng 5 phút**, nên thành hai phiên khác theo quy tắc biên đã định.
- `endExclusive` được tính từ **sự kiện cuối cộng gap**, không phải timestamp lúc consumer đọc hoặc lúc chương trình kết thúc.
- `Math.addExact` tránh cộng tràn số nguyên im lặng khi tính count/sum. Đúng đơn vị và phạm vi tiền vẫn cần xác thực.
- Cuối chương trình so **số CAPTURED phân biệt, số phiên và tổng tiền**; nếu khác kỳ vọng sẽ báo lỗi.

**Giới hạn:** `List`/`HashMap` giữ toàn bộ tập mẫu và dedup state. `sorted()` trên dữ liệu lớn có thể giữ nhiều dữ liệu trong RAM. Đây là **tham chiếu batch cho tính đúng**, không phải giải pháp đủ để xử lý broker vô hạn, state của hàng triệu tài khoản hay dữ liệu muộn sau khi session đã công bố.

### 7.4. Nâng cấp từ batch oracle sang xử lý streaming

Để xử lý sự kiện **không theo thứ tự** mà vẫn đúng session semantics:

1. Phân vùng theo `accountId`/khóa ghép.
2. Duy trì các **phiên còn khả năng merge** trong keyed state, không chỉ một biến `currentSession`.
3. Khi có event mới, tìm phiên có khoảng hoạt động tiếp giáp/bao phủ theo quy tắc gap; có thể kéo dài hoặc gộp **nhiều** phiên.
4. Cập nhật timer/endExclusive của phiên sau khi mở rộng.
5. Quản lý trạng thái output tạm và phát retract/upsert khi merge làm đổi ID hoặc count/sum.
6. Đợi watermark/allowed lateness trước khi dọn, với late-event policy được chấp thuận.
7. Checkpoint state, source position và output progress theo cơ chế của engine, phục hồi nhất quán sau lỗi.

Không nên cố thay toàn bộ các bước này bằng `Stream.concat` hoặc `groupingBy` riêng từng micro-batch.

## 8. SQL cho dữ liệu hữu hạn: xác định ranh giới phiên bằng LAG

Một cách xây **đối chứng batch** khác là dùng hàm cửa sổ SQL. Giả định đầu vào `canonical_captured_events` đã:

- Chỉ chứa CAPTURED hợp lệ.
- Dedup theo `event_id` và chọn đúng bản hiện hành.
- Chuẩn hóa `occurred_at` thành timestamp có timezone/UTC phù hợp.
- Có `account_id`, `event_id`, `occurred_at`, `amount_vnd`.

Ví dụ SQL gần với cú pháp PostgreSQL, cần điều chỉnh theo dialect:

~~~sql
WITH ordered AS (
    SELECT
        account_id,
        event_id,
        occurred_at,
        amount_vnd,
        LAG(occurred_at) OVER (
            PARTITION BY account_id
            ORDER BY occurred_at, event_id
        ) AS previous_at
    FROM canonical_captured_events
),
boundaries AS (
    SELECT
        account_id,
        event_id,
        occurred_at,
        amount_vnd,
        CASE
            WHEN previous_at IS NULL
              OR occurred_at >= previous_at + INTERVAL '5 minutes'
            THEN 1
            ELSE 0
        END AS new_session
    FROM ordered
),
numbered AS (
    SELECT
        account_id,
        event_id,
        occurred_at,
        amount_vnd,
        SUM(new_session) OVER (
            PARTITION BY account_id
            ORDER BY occurred_at, event_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS session_seq
    FROM boundaries
)
SELECT
    account_id,
    session_seq,
    MIN(occurred_at) AS session_start,
    MAX(occurred_at) + INTERVAL '5 minutes'
        AS session_end_exclusive,
    COUNT(*) AS event_count,
    SUM(amount_vnd) AS total_vnd
FROM numbered
GROUP BY account_id, session_seq
ORDER BY account_id, session_start;
~~~

### 8.1. Diễn giải

- `LAG(occurred_at)` tìm thời điểm sự kiện **ngay trước trong cùng account**.
- `occurred_at >= previous_at + 5 minutes` đặt cờ **phiên mới** khi khoảng cách đúng hoặc lớn hơn gap.
- `SUM(new_session) OVER (...)` tạo **số thứ tự phiên tăng dần trong account** sau khi đã xác định ranh giới.
- `MIN/MAX` và `COUNT/SUM` tính thuộc tính từng phiên.
- `ORDER BY occurred_at, event_id` xác định thứ tự ổn định khi nhiều event cùng timestamp; `event_id` không được thiếu tính duy nhất nếu dùng như tie breaker.
- `session_seq` chỉ là thứ tự **trong snapshot đã tính**, **không phải ID bất biến** khi dữ liệu muộn được bổ sung: một phiên mới ở quá khứ có thể làm đổi sequence sau nó.

### 8.2. Không phải mọi SQL window đều là session window thực

`LAG` và `SUM OVER` ở trên mô phỏng sessionization trên **tập hữu hạn đã có đầy đủ dữ liệu**. Nó không tự cung cấp:

- Incremental maintenance của phiên đang mở.
- Watermark và timer.
- Merge/retraction khi sự kiện đến muộn.
- Checkpoint, replay hoặc exactly-once sink.
- Phân tán theo khóa và giới hạn state.

Một số streaming SQL engine có **session-window function** riêng, nhưng cú pháp, điều kiện biên, merge và output mode khác nhau. Phải xác minh **ngữ nghĩa thực tế của engine**, không suy nó giống hoàn toàn với SQL batch ở đây.

### 8.3. Session không phải GROUP BY theo khoảng minute

Câu lệnh nhóm theo `date_trunc('minute', occurred_at)` cho ra **một nhóm mỗi phút**. Nó không tự biết việc các hoạt động cách nhau 2–3 phút vẫn thuộc một phiên. Việc dùng `LAG` theo thứ tự event time và xét inactivity gap mới xác định được **khoảng ngừng hoạt động thực**.

## 9. Event time, processing time và ingestion time

### 9.1. Ba đồng hồ cần phân biệt

| Đồng hồ | Nó mô tả gì? | Với EVT-09 |
| --- | --- | --- |
| **Event time** | Khi sự kiện xảy ra trong nghiệp vụ | 10:06 |
| **Ingestion time** | Khi hệ thống/broker nhận event | Sau nhiều event xảy ra muộn hơn |
| **Processing time** | Khi operator thực sự chạy `accept` | Có thể sau 10:25 |

Với yêu cầu phiên **theo hành vi thanh toán**, event time thường là lựa chọn phù hợp. Nếu đo **phiên kết nối đang tương tác tại server**, processing-time idle timeout đôi khi là yêu cầu thực; cần gọi đúng tên và định nghĩa ngữ nghĩa đó.

### 9.2. Sai lầm khi dùng thời điểm nhận

Giả sử EVT-09 ở 10:06 nhận vào hệ thống lúc 10:26. Nếu phiên được tạo theo `processingTime=10:26`, nó có thể ghép với A/10:25 thay vì nối hai phiên 10:00–10:11. Kết quả khi replay từ log hoặc khi thay đổi network lag sẽ khác, dù event gốc giữ nguyên.

Dùng event time giúp gắn cửa sổ theo **thời gian nghiệp vụ**, nhưng không có nghĩa tự xử lý đúng bản ghi đến muộn: vẫn cần watermark/retention và merge logic.

### 9.3. Timezone, đơn vị và precision

- Parse timestamp có offset thành `Instant` trước khi so khoảng cách.
- Không trộn mili giây với giây hoặc local time với UTC.
- Sự kiện đúng **cùng instant** nhưng biểu diễn `Z` và `+07:00` phải có kết quả như nhau.
- Nếu nguồn có độ phân giải giây nhưng engine xử lý mili/nano giây, quy tắc **bằng gap** cần kiểm thử tại độ phân giải mà dữ liệu thực mang.
- Thời gian ở tương lai xa, quá khứ không hợp lệ hoặc clock skew lớn phải được validate/quarantine theo hợp đồng; không âm thầm thay bằng giờ xử lý.

## 10. Watermark, timer và phát kết quả

### 10.1. Khi nào một phiên có thể coi là hết hoạt động?

Trong mô hình session gap \(G\), sau sự kiện cuối tại `lastEventTime`, phiên có `endExclusive = lastEventTime + G`. Tuy nhiên, đó mới là **mốc hết hoạt động theo event time**, **không tự khẳng định** đã nhận đủ mọi sự kiện trước mốc.

Một event mới có event time 10:06 có thể tới khi consumer đã xử lý tới 10:25. Nếu engine đã xóa session A1 và A2 dựa trên processing time, nó có thể không còn thông tin để merge.

### 10.2. Watermark là tiến triển ước lượng của event time

Watermark giúp engine quyết định khi nào **khả năng nhận event cũ đã giảm đủ** theo policy để kích hoạt timer, đóng cửa sổ hoặc dọn state.

Với session A/10:00–10:11, `endExclusive=10:16`. Một hệ thống có thể kích hoạt kết quả sau khi watermark vượt ngưỡng tương ứng, nhưng:

- **Watermark không cam kết tuyệt đối** sẽ không có event cũ đến.
- Một số engine có allowed lateness và giữ state **sau** mốc phát kết quả chính.
- Timer, trigger và retention có thể có quy ước biên khác nhau (`>=` hay `>`), phải kiểm tra.
- **Watermark của nhiều partition** có thể bị ảnh hưởng bởi partition chậm/idle.
- Nếu session được merge, **end/timer** có thể phải cập nhật hoặc hủy timer cũ.

Điểm chung: không xác định “phiên xong” chỉ từ việc một **micro-batch** kết thúc.

### 10.3. Early, on-time và late results

Một thiết kế có thể công bố:

| Thời điểm | Tình huống | Yêu cầu với output |
| --- | --- | --- |
| **Early/provisional** | Phiên còn mở, đã có một số sự kiện | Gắn trạng thái tạm và revision |
| **On-time** | Watermark tới mốc engine coi có thể phát | Có kết quả tại mốc chốt chính |
| **Late correction** | Có event hợp lệ tới sau kết quả trước | Cập nhật, retract hoặc backfill |
| **Too late** | Sự kiện vượt retention/late policy | Quarantine/escalate/đối soát theo hợp đồng |

Với session, late correction có thể **gộp hai phiên** chứ không chỉ tăng count của một cửa sổ. Output mode phải chịu được **thay đổi tập khóa và số phiên**.

### 10.4. Allowed lateness không thay thế hợp đồng sửa lịch sử

Một hệ thống có thể cho phép event đến muộn 30 phút, nhưng một **sửa dữ liệu sau một tuần** có thể là correction nghiệp vụ được phê duyệt. Quy tắc event-time lateness thường dùng để quản lý state online; nó không tự quyết định có được **sửa số liệu lịch sử** hay không.

Nếu phiên cũ đã evict, cần con đường **backfill/recompute từ log/snapshot**, hoặc một giao thức adjustment riêng. Không được mặc nhiên bỏ event tài chính hợp lệ chỉ vì đã xóa state để tiết kiệm RAM.

## 11. Khóa trạng thái, thuật toán merge và tính đúng

### 11.1. Những loại state cần giữ

| State | Khóa | Giá trị |
| --- | --- | --- |
| **Dedup** | `eventId` (có namespace nếu cần) | Fingerprint, revision/retention metadata |
| **Open sessions** | `accountId` → tập session có thể merge | Start, lastEvent, count/sum, session ID/revision |
| **Timer** | `(accountId, session/end)` | Hạn chót kiểm tra/chốt/evict |
| **Output ledger** | `(sessionId, outputRevision)` | Tình trạng publish/supersede |
| **Source progress** | `(topic, partition)` | Offset/checkpoint cho replay |
| **Reference snapshot** | `referenceVersion` | Bảng làm giàu có version được phép dùng |

Một hàm xử lý tên `map` vẫn có thể phụ thuộc state nếu nó gọi lookup động hoặc cập nhật một map chia sẻ. Ngược lại, việc **parse** hay **lọc** từng event có thể stateless, trong khi sessionization bản chất là **stateful**.

### 11.2. Merge hai session phải xử lý cả khóa và đóng góp

Nếu hai session có hai tập event **không giao nhau** và đã dedup đúng:

\[
count_\text{merged}=count_1+count_2+count_\text{bridging},
\]

\[
sum_\text{merged}=sum_1+sum_2+sum_\text{bridging}.
\]

`start` mới là thời điểm sớm nhất; `lastEventTime` mới là thời điểm muộn nhất. Cần cập nhật `endExclusive`.

**Nếu hai phiên đã chứa cùng eventId** do replay hoặc có tập đóng góp chồng nhau, không được cộng hai accumulator rồi hy vọng đúng. Phải bảo đảm tính **disjoint** trước khi merge hoặc dựa trên state/ledger đủ để loại các đóng góp trùng.

### 11.3. Một event có thể nối nhiều phiên?

Trong mô hình gap cố định và event đơn lẻ, một event có thể nối **hai phiên lân cận**; trong hệ có phiên động, dữ liệu cập nhật và các khoảng chồng, một lần merge có thể kéo theo **merge bắc cầu** khác. Thuật toán phải lặp/union tới khi không còn các khoảng được nối theo quy tắc.

Đối với phiên từ dữ liệu hữu hạn đã sắp, xét các khoảng cách liên tiếp cho cùng khóa cho kết quả tương đương với việc tìm **các thành phần liên thông** mà cặp sự kiện liên tiếp được nối khi gap nhỏ hơn G.

### 11.4. Ràng buộc ổn định của phép gộp

`SUM` và `COUNT` với số nguyên chính xác có thể kết hợp theo nhóm khi **không tràn số** và không nhân bản sự kiện. `AVG` nên merge **(sum,count)** rồi tính, không lấy trung bình không trọng số của trung bình từng phiên.

Nếu phiên lưu **MIN/MAX, exact distinct, Top-K** hoặc dữ liệu có UPDATE/DELETE, chỉ có `(count,sum)` không đủ cho mọi phép rút/sửa. Có thể cần **multiset, keyed contributions, index** hoặc recompute phiên từ dữ liệu nguồn.

## 12. Batch, micro-batch và streaming liên tục

### 12.1. Batch hữu hạn: đối chứng dễ kiểm tra

Một batch trên snapshot đã chốt có thể:

~~~text
Đọc toàn bộ nguồn trong phạm vi
 -> validate/normalize/filter
 -> dedup theo contract
 -> sort theo (account, event time, eventId)
 -> quét session theo gap
 -> tổng hợp/đối soát
 -> publish output version
~~~

Cách này có thể dùng **external merge sort** thay vì giữ cả nguồn trong heap. Khi input đã sort theo khóa, `currentSession` là state nhỏ; nhưng sort/dedup cả tập có thể tốn đĩa và state riêng.

Batch oracle rất hữu ích để **đối soát kết quả session streaming** ở một mốc source cut: hai hệ phải có cùng input, rule/gap version và late/correction policy.

### 12.2. Micro-batch: ranh giới lô không phải ranh giới phiên

Giả sử:

~~~text
micro-batch B1: A@10:00, A@10:03
micro-batch B2: A@10:08, A@10:11
micro-batch B3: A@10:25, B@10:01
micro-batch B4: A@10:06 (event muộn)
~~~

Nếu chỉ sessionize từng `B1/B2/B3/B4` độc lập, sẽ tạo các kết quả không đúng. Cần **state xuyên lô** và logic merge, cùng với việc xác định B4 đã thuộc late horizon hay chưa.

Micro-batch có thể giảm overhead xử lý I/O nhưng không đổi định nghĩa session gap theo event time. Số lô thay đổi do scheduler, backlog hoặc restart **không được tự làm thay đổi kết quả cuối** nếu tất cả sự kiện vẫn còn trong phạm vi chấp nhận.

### 12.3. Streaming theo từng sự kiện

Một engine per-event có thể cập nhật session state sau từng event. Tuy nhiên, nếu phát mọi lần thay đổi ngay, downstream cần hỗ trợ **upsert/retraction**. Nếu chỉ chờ kết quả cuối, độ trễ hiển thị tăng và state retention dài hơn.

Lập lịch theo từng event không có nghĩa state chỉ gồm một phiên hiện hành: **late event và merge** có thể đòi hỏi nhiều session đang mở của cùng khóa.

### 12.4. Phân tán theo khóa

Một phương án thông dụng:

~~~mermaid
flowchart LR
    S["Broker partitions / files"] --> V["Validate + normalize"]
    V --> F["Filter + dedup"]
    F --> P["Partition/shuffle by accountId"]
    P --> W["Keyed session state + merge + timers"]
    W --> O["Output revisions / retracts"]
    O --> K["Transactional/idempotent sink"]
    W -. "Checkpoint" .-> C["Durable state + source progress"]
~~~

Nếu account A bị gửi sang nhiều worker mà không hợp nhất keyed state, hai worker có thể tạo **hai phiên A khác nhau**. Khi scale hoặc rebalance, phải **chuyển/khôi phục state** và source progress nhất quán, không chỉ thay routing cho event mới.

**Hot key:** tài khoản có rất nhiều hoạt động có thể kéo dài một session quá lâu và làm một worker chịu tải cao. Cần đo throughput, size/age của session, số timer, chi phí merge và có thiết kế local combine/partition cẩn trọng nếu nghiệp vụ cho phép.

## 13. Ngân sách bộ nhớ, backpressure và retention

### 13.1. Số event đầu vào không phải thước đo duy nhất

Gọi:

- \(K\): số khóa tài khoản còn hoạt động.
- \(S\): số session chưa chốt/đang giữ để có thể merge.
- \(D\): số event ID còn trong dedup state.
- \(T\): số timer/metadata chờ xử lý.
- \(Q\): số record trong queue/in-flight.
- \(B\): bộ đệm đọc, ghi, codec, checkpoint.

Một ước lượng khái niệm:

\[
M \approx M_{\text{runtime}}+S\,m_s+D\,m_d+
T\,m_t+Q\,m_q+B.
\]

Bộ nhớ tăng theo **số session đang giữ và ID dedup**, không chỉ tổng số account. Một account có thể có nhiều session nằm trong late horizon. Ngoài JVM heap còn có state store, off-heap, file cache và checkpoint; phải đo **RSS/heap/state bytes** thực tế.

### 13.2. Đặt TTL theo ngữ nghĩa, không theo tiện lợi

TTL của **open session state**, **dedup IDs** và **output ledger** cần tương thích:

- Một event hợp lệ đến muộn còn được phép **merge** phải có đủ state hoặc đường backfill.
- Một delivery đã xử lý có thể được replay trong khoảng xác định; dedup horizon phải bảo vệ không **cộng trùng**.
- Một session đã công bố tạm và sau đó bị merge cần biết **output cũ nào phải retract**.
- Nếu state đã evict, phải mô tả **hành vi với sự kiện đến sau hạn**, không tạo thêm một phiên “mới” ở sai thời gian.

Không thể bảo đảm bộ nhớ vô hạn cho mọi late event. Chọn giới hạn dựa trên **SLA, phân bố độ trễ thực tế, yêu cầu sửa dữ liệu và chi phí vận hành**.

### 13.3. Backpressure khi nguồn nhanh hơn sink

Giả sử nguồn có 12000 events/giây nhưng downstream xử lý bền vững được 9000 events/giây, backlog tăng xấp xỉ:

\[
(12000-9000)\times60=180000
\]

deliveries sau một phút nếu không điều tiết. Các batch nhỏ không tự giải quyết chênh lệch thông lượng lâu dài.

Cần:

- **Bounded queues**, hạn mức event/byte mỗi lô, số request và số window state.
- Pause/pull từ broker hoặc bãi đệm bền vững khi nguồn không thể pause.
- Giám sát `inputRate`, `processRate`, `queueDepth`, `sourceLag` và `sinkLatency`.
- Theo dõi event-time lag, watermark progress và tỷ lệ sự kiện late/too late.
- Tránh làm tràn heap do lưu mọi event trong mỗi session: `count/sum` chỉ cần accumulator, nhưng dedup và correction có thể cần dữ liệu bổ sung.
- Không **âm thầm bỏ khoản thu hợp lệ** chỉ vì bộ nhớ chạm ngưỡng.

### 13.4. Hạn chế của phân phiên rất dài

Nếu một khóa có sự kiện đều đặn mỗi 4 phút và gap 5 phút, phiên có thể kéo dài vô thời hạn. Cần quyết định nghiệp vụ có giới hạn **session tối đa**, có cắt phiên cưỡng bức hoặc có chính sách khác để báo cáo và vận hành. **Max session duration** là một quy tắc bổ sung, **không tự có** trong session window chỉ dựa trên inactivity gap.

Nếu áp dụng giới hạn này, phải ghi vào contract và test rõ vì nó có thể thay đổi số phiên và số liệu, đặc biệt khi cắt một chuỗi hoạt động liên tục.

## 14. Checkpoint, replay và output idempotent

### 14.1. Ba thành phần cần khôi phục nhất quán

Một engine streaming thường quản lý:

~~~text
Source progress:
    partition/offset hoặc source snapshot + position

Processing state:
    dedup IDs, open/mergeable sessions, timers,
    output revisions, reference/rule versions

Sink/output:
    upsert/retract/commit marker theo session và revision
~~~

Nếu crash sau khi output đã ghi nhưng trước checkpoint, cùng event có thể được nhận lại. Nếu chỉ ghi một dòng “session total += amount” mà không có idempotency, tổng có thể sai.

### 14.2. Replay an toàn với phiên bị gộp

Giả sử event EVT-09 gây merge A1/A2 thành A_merged. Sau khi ghi:

~~~text
DELETE A1
DELETE A2
UPSERT A_merged revision=3
~~~

worker crash trước khi checkpoint. Sau restart có thể phát lại EVT-09 và các thao tác sink.

Để không để consumer thấy cả A1, A2 và A_merged như các phiên cuối:

1. Sink phải hỗ trợ **idempotent changelog, transaction hoặc commit protocol**.
2. Các thao tác có **khóa/version** cho phép nhận diện cùng một lần merge.
3. Changelog phải được áp dụng theo thứ tự/transaction boundary phù hợp với contract; nếu không atomic multi-row, consumer cần visibility/manifest để không đọc trạng thái trung gian như kết quả chốt.
4. State và source offset phải khôi phục tới **cùng mốc hợp lệ**; không tự lấy state phiên bản mới với offset cũ.
5. Nếu kết quả được re-compute từ source, có thể publish **snapshot phiên mới** thay vì trộn các dòng cũ và mới.

**Exactly-once end-to-end** cần chứng minh qua nguồn, state và sink. Việc có watermark, session operator hay micro-batch **không tự bảo đảm** điều đó.

### 14.3. Dữ liệu tham chiếu cũng cần phiên bản

Nếu phiên được làm giàu bằng phân khúc khách hàng, loại thiết bị hoặc tỷ giá:

- **Pinned snapshot**: một run/epoch dùng reference version cụ thể.
- **Temporal/as-of join**: chọn bản có hiệu lực tại event time theo hợp đồng.
- **Latest lookup**: lấy trạng thái tại thời điểm tra; báo cáo lịch sử có thể thay đổi khi chạy lại.

Sự kiện đến muộn và merge có thể kết hợp các đóng góp từng được làm giàu bởi **nhiều version khác nhau**. Phải quy định giá trị nào đúng cho kết quả session hợp nhất; không tự gắn một thuộc tính tùy ý chỉ vì phần lớn event có cùng segment.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Dùng **processing time** cho KPI theo hành vi | Kết quả phụ thuộc lag/replay | Dùng event time đã validate |
| Coi micro-batch là session | Cùng phiên có thể qua nhiều batch | Giữ keyed state và merge xuyên batch |
| Coi phiên luôn dài đúng 5 phút | Gap là khoảng ngừng giữa **hai hoạt động** | Tính start/end động |
| Không test đúng `gap` | Hai engine có thể khác quy tắc tại biên | Chốt quy ước và test `Δ=G` |
| Chỉ giữ **phiên hiện tại** | Late bridge có thể nối hai phiên cũ | Giữ mergeable sessions theo lateness |
| Gộp tổng nhưng không retract output cũ | Consumer tính trùng các phiên bị merge | Changelog/upsert/revision |
| `groupingBy` theo account rồi chia theo order đến | Order đến không phải event time | Sort hoặc stateful out-of-order algorithm |
| Không dedup delivery | Cùng eventId bị cộng lại | Dedup horizon, event/version conflict |
| Dedup TTL ngắn hơn replay horizon | Event cũ bị tính lại sau TTL | Retention/ledger tương thích |
| Xóa state ngay khi một batch kết thúc | Event của phiên có thể tới batch sau | Timer/watermark/allowed lateness |
| Không phân vùng theo account | Session một khóa bị chia nhiều worker | Keyed partition/shuffle và state redistribution |
| Output key chỉ dựa vào start cố định | Merge có thể đổi start/ID | Quản lý old/new ID và revision |
| Sai timezone hoặc precision | Khoảng cách tính sai | `Instant`/UTC và kiểm tra biên |
| Chỉ so grand total | Có thể phân sai phiên nhưng tổng không đổi | So toàn bộ tập phiên, count, sum, start/end |

## 16. Kiểm thử và các bất biến

### 16.1. Bất biến của một session kết quả

**Bất biến 1 — Đúng khóa.** Một session chỉ chứa sự kiện có cùng `accountId` (và cùng tenant/namespace nếu hợp đồng yêu cầu).

**Bất biến 2 — Đúng khoảng cách.** Trong danh sách sự kiện thuộc cùng phiên, sắp theo event time, mọi cặp liên tiếp có khoảng cách **nhỏ hơn G** theo quy ước của bài.

**Bất biến 3 — Phân phiên tối đa.** Với các sự kiện của cùng khóa, hai phiên liên tiếp đã hoàn tất phải được tách bởi khoảng cách **lớn hơn hoặc bằng G** giữa sự kiện cuối phiên trước và sự kiện đầu phiên sau. Nếu sự kiện bắc cầu nối được chúng thì phải merge.

**Bất biến 4 — Biên session.** `start` bằng event time nhỏ nhất, `lastEventTime` bằng lớn nhất, `endExclusive=lastEventTime+G`.

**Bất biến 5 — Không mất/nhân đóng góp.** Mỗi sự kiện CAPTURED phân biệt hợp lệ thuộc **đúng một phiên cuối** trong tập snapshot được xét. Delivery lặp không tạo đóng góp mới.

**Bất biến 6 — Bảo toàn số liệu.** Với tập mẫu:

\[
\sum_\text{sessions} count=9,\qquad
\sum_\text{sessions} amountVnd=355000.
\]

**Bất biến 7 — Độc lập thứ tự nhận và ranh giới vi lô.** Nếu input, rule, gap, late-event eligibility và kết quả cuối giống nhau, việc đổi thứ tự đến hoặc chia vi lô **không được đổi tập session cuối**. Trường hợp bị loại vì watermark/late policy là một phạm vi xử lý **khác**, phải đối soát riêng.

**Bất biến 8 — Merge không nhân output.** Khi A1 và A2 bị merge, hai phiên cũ không còn được downstream coi là kết quả cuối bên cạnh phiên hợp nhất.

**Bất biến 9 — Replay bền vững.** Sau restart, cùng event/changelog không được tạo hai session giống nhau hoặc tăng total ngoài chủ ý; cần state/offset/sink phối hợp nhất quán.

### 16.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần phát hiện |
| --- | --- | --- |
| A/10:00 và A/10:03, gap=5 phút | Cùng phiên | Cắt phiên theo phút cố định |
| A/10:03 và A/10:08, gap=5 phút | **Tách** theo chính sách `Δ>=G` | Sai biên đúng G |
| A/10:03 và A/10:07:59.999 | Cùng phiên | Làm tròn phút quá sớm |
| Hai event cùng timestamp của cùng account | Cùng phiên nếu hợp lệ/khác ID | Xử lý Δ=0 sai |
| A/10:01 và B/10:02 | Hai chuỗi khóa riêng | Join chéo account |
| A/10:00,10:03,10:08,10:11 rồi nhận A/10:06 | Hai phiên đầu **merge** | Chỉ update phiên gần nhất |
| A/10:25 sau A/10:11 | Phiên A mới | Nối phiên qua gap 14 phút |
| B/10:01,10:04,10:09 | Hai phiên B | Quy ước biên không rõ |
| Delivery EVT-02 lặp | Không cộng lại 30000 | Dedup reset theo micro-batch |
| Cùng eventId nhưng payload khác | Báo conflict/revision policy | Im lặng bỏ hoặc cộng cả hai |
| EVT-10 FAILED | Không thuộc KPI tiền CAPTURED | Cộng sai loại event |
| Timestamp khác offset nhưng cùng Instant | Cùng session | So chuỗi timestamp |
| Event tới sau watermark/late horizon | Theo correction/backfill/quarantine | Tự bỏ hoặc nối sai |
| State đã evict rồi có late bridge | Không giả vờ merge nếu thiếu state | Công bố dữ liệu thiếu |
| Hai phiên đã phát tạm được merge | Retract hai bản cũ, upsert mới | Double-count output |
| Output session start bị đổi khi late event đến | Quản lý đổi ID/khóa | Giữ stale key cũ |
| Session rất dài, hot key | Memory/latency trong budget | Một worker OOM |
| Scale worker giữa phiên | Keyed state được migrate/restore | Tạo hai session cùng khóa |
| Crash giữa retract và upsert | Không công bố trạng thái sai lâu dài | Thiếu transaction/manifest |
| Reference snapshot đổi giữa run | Theo pinned/as-of policy | Version drift |
| Batch oracle và streaming cùng source cut | Count/sum/session boundaries tương đương | Mất hoặc nhân sự kiện |

### 16.3. Đối soát bộ dữ liệu mẫu

~~~text
Input deliveries:                11
FAILED filtered:                  1  (EVT-10)
Duplicate CAPTURED delivery:      1  (EVT-02)
Distinct CAPTURED accepted:       9

Key A:
  Session 10:00..10:11 [end=10:16):
    EVT-01 100000
    EVT-02  30000
    EVT-09  15000  (event muộn bắc cầu)
    EVT-03  50000
    EVT-04  20000
    count=5, sum=215000

  Session 10:25..10:25 [end=10:30):
    EVT-05 40000
    count=1, sum=40000

Key B:
  Session 10:01..10:04 [end=10:09):
    EVT-06 70000
    EVT-07 10000
    count=2, sum=80000

  Session 10:09..10:09 [end=10:14):
    EVT-08 20000
    count=1, sum=20000

Reconciliation:
  11 = 1 FAILED + 1 duplicate + 9 accepted
  sessions = 4
  eventCount = 5+1+2+1 = 9
  sumVnd = 215000+40000+80000+20000 = 355000
~~~

Kiểm tra tổng toàn hệ thống **không đủ**: một chương trình có thể phân nhầm A/10:25 vào phiên A/10:00 nhưng vẫn giữ tổng 355000. Cần so **từng khóa, start, last, endExclusive, count, sum, revision và trạng thái publish**.

### 16.4. Metric vận hành

| Metric/metadata | Mục đích |
| --- | --- |
| `activeSessionCount`, `sessionsPerKey` | Đo số phiên cần giữ |
| `sessionMergeCount`, `retractedSessionCount` | Theo dõi merge/correction |
| `sessionDuration`, `sessionEventCount` | Phát hiện phiên kéo dài bất thường |
| `lateEvents`, `tooLateEvents`, `watermarkLag` | Đánh giá độ trễ và policy |
| `dedupEntries`, `duplicateEvents` | Kiểm tra chống trùng |
| `stateBytes`, `checkpointBytes`, `restoreDuration` | Dung lượng/phục hồi |
| `sourceLag`, `inputRate`, `processRate` | Backpressure |
| `sinkRetries`, `outputRevision`, `commitLatency` | Idempotent publish |
| `schemaVersion`, `ruleVersion`, `referenceSnapshotId` | Tái lập ngữ nghĩa |
| `reconciliationMismatch` theo account/session | Cảnh báo sai dữ liệu |

Dùng log theo run/epoch ID, mã lỗi và định danh được bảo vệ, không sao chép mặc định payload tài chính hay dữ liệu cá nhân vào log.

## 17. Checklist thiết kế session window

Trước khi triển khai một session window, hãy chốt:

1. **“Hoạt động” là event nào?** Chỉ CAPTURED hay cả FAILED, click, request, heartbeat? Có gì ảnh hưởng tạo session dù không cộng tiền?
2. **Khóa session là gì?** Account, user, device, tenant+account hay kết hợp khác?
3. **Gap bằng bao nhiêu và biên được định nghĩa thế nào?** Test `Δ<G`, `Δ=G`, `Δ>G`.
4. **Đồng hồ nào?** Event time đã chuẩn hóa hay processing-time idle session có chủ đích?
5. **Session được biểu diễn ra sao?** `start`, `lastEvent`, `endExclusive`, trạng thái, ID và output revision.
6. **Có thể có event đến muộn bắc cầu không?** State nào cần giữ để merge và retract?
7. **Watermark, lateness, retention là gì?** Nếu vượt horizon thì correction/backfill/quarantine thế nào?
8. **Dedup ra sao?** event ID, business revision, source offset, TTL và xung đột payload.
9. **Phát đầu ra kiểu gì?** Provisional/upsert, changelog/retraction hay final-only?
10. **Checkpoint/replay ra sao?** State, timer, offset và sink cùng commit boundary?
11. **Bộ nhớ/tải được giới hạn như thế nào?** Hot key, session dài, state bytes, hàng đợi, số worker.
12. **Đối soát độc lập bằng gì?** Batch oracle theo source cut, phép kiểm count/sum và tập session cuối.

Một đặc tả có thể viết:

> “Session theo `(tenantId, accountId)` cho CAPTURED đã validate/dedup; inactivity gap 5 phút, theo event time UTC, hai sự kiện có khoảng cách **nhỏ hơn** 5 phút nối cùng phiên. Mỗi session là `[firstEventTime,lastEventTime+5m)`. Event late trong horizon có thể làm merge; output tạm được upsert/retract bằng revision, kết quả final theo watermark/late policy. State và source progress được checkpoint nhất quán với sink. Khi ngoài retention, dùng quy trình correction/backfill; đối soát theo từng session, không chỉ grand total.”

Quy tắc này đủ rõ để các worker và consumer hiểu **một phiên là gì** và **khi nào số liệu được phép thay đổi**.

## 18. Bài tập vận dụng

**Bài 1 — Cùng hay khác phiên?** Gap 5 phút, quy tắc tách nếu `Δ≥5m`. Một account có hoạt động lúc 10:00, 10:04, 10:09. Có mấy phiên?

**Đáp án:** Hai phiên. 10:00→10:04 cách 4 phút, cùng phiên; 10:04→10:09 cách đúng 5 phút, phiên mới.

**Bài 2 — Phiên dài hơn gap?** Có các sự kiện mỗi 3 phút từ 10:00 đến 11:00; gap 5 phút. Có nhất thiết tách mỗi 5 phút?

**Đáp án:** Không. Nếu mọi khoảng cách liên tiếp đều nhỏ hơn 5 phút, toàn chuỗi có thể là **một phiên dài**, dù tổng thời lượng lớn hơn gap rất nhiều.

**Bài 3 — Event time và processing time.** Một sự kiện xảy ra 10:06 nhưng tới lúc 10:26. KPI muốn phiên theo thời điểm thực. Nên dùng đồng hồ nào?

**Đáp án:** Dùng **event time** trong payload đã validate. Processing time có thể làm session phụ thuộc trễ mạng hoặc lịch scheduler.

**Bài 4 — Cầu nối.** A có 10:00, 10:03 và 10:08, 10:11, tạo hai phiên với gap 5 phút. Sau đó A/10:06 đến. Kết quả?

**Đáp án:** 10:06 cách 10:03 là 3 phút và cách 10:08 là 2 phút, nên nối hai phiên thành **một phiên 10:00..10:11**, end exclusive 10:16.

**Bài 5 — Merge và double-count.** A1 đã publish sum=130000, A2 sum=70000. Event bắc cầu 15000 tạo phiên hợp nhất sum=215000. Nếu consumer cộng cả ba dòng, sai thế nào?

**Đáp án:** Consumer sẽ thấy 130000+70000+215000=415000, **thừa 200000** so với tổng phiên hợp nhất. Cần retract/supersede A1, A2 và upsert bản mới.

**Bài 6 — Mốc end.** Phiên có sự kiện đầu 10:00, cuối 10:11, gap 5 phút. `sessionEndExclusive` là gì và có event thực ở đó không?

**Đáp án:** **10:16**; không bắt buộc có một sự kiện nào ở 10:16. Đây là mốc kết thúc khoảng ngừng hoạt động theo mô hình.

**Bài 7 — Tài khoản khác.** A có hoạt động 10:03, B có hoạt động 10:04. Có nối phiên không?

**Đáp án:** Không. Khóa session phân biệt A và B; khoảng cách thời gian chỉ áp dụng **trong cùng khóa**.

**Bài 8 — Micro-batch.** B1 có A/10:00, A/10:03; B2 có A/10:08, A/10:11; B3 có A/10:06 đến muộn. Có thể sessionize từng vi lô rồi chỉ nối kết quả không?

**Đáp án:** Không nếu chỉ append các phiên cục bộ. Cần state xuyên vi lô và thuật toán **merge theo event-time gap**, kèm chính sách correction nếu đã publish.

**Bài 9 — Watermark.** Vì sao một session endExclusive ở 10:16 không có nghĩa chắc chắn có thể xóa state ngay khi đồng hồ hệ thống chỉ 10:16?

**Đáp án:** Đồng hồ hệ thống không chứng minh mọi event time trước 10:16 đã đến. Cần watermark, allowed lateness và chính sách dữ liệu quá hạn; sự kiện bắc cầu có thể tới sau.

**Bài 10 — Dedup TTL.** Dedup ID giữ 10 phút, còn event có thể replay sau 1 giờ; aggregate session state vẫn còn. Rủi ro?

**Đáp án:** Event cũ có thể được xem là mới và **cộng lần hai**. Phải điều chỉnh retention/ledger hoặc bảo vệ replay ở nguồn/sink.

**Bài 11 — Bộ nhớ.** Một tài khoản có hàng triệu sự kiện mỗi phút, rất nhiều phiên còn nằm trong lateness horizon. Chỉ giữ `count/sum` cho phiên hiện tại có đủ không?

**Đáp án:** Không. Cần quản lý **nhiều session mergeable**, dedup state, timer và output ledger, kèm giới hạn tài nguyên và cơ chế spill/state backend.

**Bài 12 — UPDATE/DELETE.** Một payment đã tính vào phiên cũ được sửa event time, làm nó chuyển sang phiên khác. Vì sao chỉ `sum += amount mới` không đủ?

**Đáp án:** Cần rút đóng góp cũ khỏi session/khóa trước, thêm đóng góp mới, và có thể **tách hoặc gộp lại các phiên** do thay đổi chuỗi thời điểm. Có thể cần giữ đóng góp theo paymentId hoặc recompute những phiên bị ảnh hưởng.

**Bài 13 — Đối soát.** Tập mẫu có 11 deliveries, một FAILED, một CAPTURED lặp. Có bao nhiêu sự kiện CAPTURED phân biệt và tổng VND?

**Đáp án:** **9** CAPTURED phân biệt, **4** session và tổng **355000 VND**.

---

**Ghi nhớ:** **Session window** được xác định bằng **khoảng ngừng hoạt động giữa các sự kiện của cùng khóa**, không phải độ dài cửa sổ cố định hay ranh giới vi lô. Chốt rõ **gap, quy tắc đúng biên, event time, khóa và cách biểu diễn khoảng**. Một sự kiện muộn có thể **nối hai phiên trước đó**, nên hệ thống streaming cần keyed state có thể merge, watermark/late-event policy, output retraction/upsert, checkpoint và replay idempotent. Đối soát phải kiểm tra **tập phiên, ranh giới, count và sum**, chứ không chỉ tổng toàn bộ dữ liệu.
