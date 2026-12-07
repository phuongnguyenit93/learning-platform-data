# Thời gian sự kiện (event time) và thời gian xử lý (processing time)

Trong **dataflow programming**, dữ liệu thường được xử lý dưới dạng luồng sự kiện. Một sự kiện có thể được tạo ra ở thiết bị, đi qua mạng, nằm trong broker, chờ trong queue rồi mới đến operator. Vì vậy, thời điểm sự kiện thực sự xảy ra và thời điểm hệ thống xử lý nó thường khác nhau.

Hai khái niệm quan trọng là **event time** và **processing time**:

- **Event time** là thời điểm sự kiện xảy ra theo timestamp gắn với dữ liệu hoặc nguồn phát.
- **Processing time** là thời điểm operator thực sự xử lý sự kiện trên hệ thống.

Ngoài ra, nhiều pipeline còn có **ingestion time** — thời điểm hệ thống tiếp nhận sự kiện. Phân biệt ba mốc này giúp thiết kế window, tính độ trễ, xử lý sự kiện đến sai thứ tự và quyết định khi nào có thể chốt kết quả tổng hợp.

Bài học giải thích cách các loại thời gian ảnh hưởng đến cửa sổ dữ liệu, watermark, late events, replay và tính tái lập kết quả; đồng thời minh họa bằng Java.

## 1. Vì sao một sự kiện có nhiều mốc thời gian?

Giả sử cảm biến ghi nhận nhiệt độ lúc 10:00:04. Thiết bị mất kết nối vài giây rồi gửi dữ liệu lên gateway lúc 10:00:14. Broker nhận sự kiện lúc 10:00:15 và operator xử lý lúc 10:00:18.

| Mốc | Thời điểm | Ý nghĩa |
| --- | --- | --- |
| Event time | 10:00:04 | Cảm biến đo nhiệt độ |
| Ingestion time | 10:00:15 | Hệ thống tiếp nhận sự kiện |
| Processing time | 10:00:18 | Operator thực hiện xử lý |

Nếu hệ thống nhóm theo processing time, sự kiện có thể rơi vào cửa sổ 10:00:10–10:00:20. Nhưng nếu mục tiêu là báo cáo nhiệt độ thực tế theo thời điểm đo, sự kiện phải thuộc cửa sổ 10:00:00–10:00:10.

```mermaid
flowchart LR
    E["Event occurs<br/>10:00:04"] --> N["Network / buffer delay"]
    N --> I["Ingested<br/>10:00:15"]
    I --> Q["Queue / scheduling delay"]
    Q --> P["Processed<br/>10:00:18"]
```

Độ trễ mạng, broker, queue, backpressure và scheduler làm các mốc thời gian tách rời nhau. Pipeline cần chọn đúng loại thời gian cho từng mục tiêu nghiệp vụ.

## 2. Event time

**Event time** mô tả thời điểm sự kiện xảy ra trong miền nghiệp vụ. Timestamp thường được tạo ở nguồn hoặc được xác định tại nơi phát sinh sự kiện.

Ví dụ:

- Thời điểm khách hàng nhấn nút đặt hàng.
- Thời điểm cảm biến ghi nhận nhiệt độ.
- Thời điểm giao dịch được xác nhận tại hệ thống thanh toán.
- Thời điểm một thiết bị phát hiện chuyển động.

Event time hữu ích khi cần trả lời câu hỏi: "Điều gì đã xảy ra trong khoảng thời gian X?" thay vì "Hệ thống đã xử lý bao nhiêu sự kiện trong khoảng X?"

### Ưu điểm

- Phản ánh gần với thời điểm nghiệp vụ thực sự diễn ra.
- Kết quả window ít phụ thuộc vào độ trễ mạng và tốc độ xử lý.
- Phù hợp phân tích lịch sử, báo cáo theo thời gian xảy ra, đối soát và phát hiện xu hướng.
- Có thể tái xử lý dữ liệu cũ theo timestamp gốc để tái tạo các cửa sổ, nếu quy tắc xử lý và dữ liệu đầu vào được giữ ổn định.

### Thách thức

- Sự kiện có thể đến trễ hoặc không theo thứ tự timestamp.
- Đồng hồ ở các thiết bị có thể lệch nhau.
- Timestamp có thể thiếu, sai định dạng hoặc không đáng tin cậy.
- Pipeline cần cơ chế ước lượng khi nào dữ liệu của một khoảng thời gian đã đến tương đối đầy đủ.

Event time không tự bảo đảm thứ tự nhân quả. Hai hệ thống có thể có đồng hồ lệch; timestamp giống nhau không xác định sự kiện nào xảy ra trước. Nếu cần thứ tự nghiệp vụ, hãy bổ sung sequence number, version hoặc khóa thứ tự từ nguồn.

## 3. Processing time

**Processing time** là thời điểm operator hoặc worker thực sự xử lý sự kiện. Thời điểm này thường lấy từ đồng hồ của máy chạy pipeline.

Ví dụ:

- Một message nằm trong queue 5 giây rồi mới được consumer lấy.
- Một tác vụ bị chậm vì downstream đang backpressure.
- Một worker được scheduler cấp CPU sau khi task chờ trong hàng đợi.

### Ưu điểm

- Dễ triển khai vì runtime có thể đọc đồng hồ hiện tại.
- Phù hợp giám sát vận hành, timeout, SLA xử lý và đo năng lực hệ thống.
- Không cần chờ watermark hoặc chờ các sự kiện cũ đến mới đóng cửa sổ.
- Kết quả có thể được cập nhật nhanh theo những gì hệ thống đang xử lý.

### Thách thức

- Kết quả phụ thuộc tải, queue depth, network delay và scheduler.
- Cùng một dữ liệu replay ở thời điểm khác có thể rơi vào cửa sổ khác.
- Backpressure hoặc retry có thể làm sự kiện bị đẩy sang cửa sổ processing-time tiếp theo.
- Khó dùng để mô tả chính xác thời điểm nghiệp vụ đã xảy ra.

Processing time phù hợp khi câu hỏi là "hệ thống xử lý trong khoảng này ra sao?", ví dụ số request được phục vụ mỗi phút, số lỗi operator trong 5 phút hoặc tốc độ tiêu thụ message của consumer.

## 4. Ingestion time: mốc tiếp nhận dữ liệu

**Ingestion time** là thời điểm sự kiện đi vào hệ thống xử lý hoặc được ghi nhận tại ranh giới tiếp nhận. Nó nằm giữa event time và processing time trong nhiều kiến trúc, nhưng không nhất thiết luôn nằm giữa theo thứ tự đồng hồ do clock skew.

Ví dụ:

```text
Event time:       10:00:04  (thiết bị đo)
Ingestion time:   10:00:15  (gateway/broker nhận)
Processing time:  10:00:18  (operator chạy)
```

Ingestion time hữu ích để:

- Đo độ trễ từ lúc sự kiện xảy ra đến khi hệ thống nhận được.
- Phân tích tình trạng kết nối, truyền dữ liệu và backlog đầu vào.
- Tạo mốc thời gian tiếp nhận khi nguồn không cung cấp event timestamp đáng tin cậy.

Một số hệ thống dùng ingestion time như timestamp thay thế khi không có event time. Khi đó cần ghi rõ semantics: báo cáo đang phản ánh lúc dữ liệu được nhận, không phải lúc sự kiện xảy ra.

## 5. So sánh ba loại thời gian

| Tiêu chí | Event time | Ingestion time | Processing time |
| --- | --- | --- | --- |
| Mô tả | Khi sự kiện xảy ra | Khi hệ thống nhận dữ liệu | Khi operator xử lý |
| Nguồn timestamp | Producer/thiết bị/nghiệp vụ | Ingress/broker/runtime | Worker/operator clock |
| Ảnh hưởng của network delay | Timestamp gốc ít thay đổi | Thể hiện độ trễ trước khi nhận | Bị ảnh hưởng gián tiếp |
| Ảnh hưởng của queue/backpressure | Không đổi timestamp gốc | Không đổi sau khi đã nhận | Có thể thay đổi thời điểm xử lý |
| Late event | Có thể xảy ra | Có thể đến trễ so với event time | Được xử lý tại thời điểm hiện tại |
| Replay | Có thể giữ nguyên timestamp | Có thể giữ timestamp nhận ban đầu nếu lưu lại | Thường khác thời điểm xử lý ban đầu |
| Phù hợp | Báo cáo theo nghiệp vụ | Đo tiếp nhận/ingress | Giám sát runtime và SLA |

Một hệ thống có thể lưu cả ba timestamp. Không nên ghi đè event time bằng processing time vì như vậy sẽ mất thông tin về thời điểm nghiệp vụ xảy ra.

## 6. Out-of-order events: sự kiện đến sai thứ tự

Trong streaming, thứ tự sự kiện đến operator có thể khác thứ tự event time.

Ví dụ:

| Thứ tự đến | Event ID | Event time |
| ---: | --- | --- |
| 1 | E1 | 10:00:01 |
| 2 | E2 | 10:00:08 |
| 3 | E4 | 10:00:15 |
| 4 | E3 | 10:00:04 |

E3 xảy ra trước E4 nhưng đến sau. Nguyên nhân có thể là:

- Thiết bị E3 mất kết nối rồi gửi bù.
- Các partition có độ trễ khác nhau.
- Retry khiến một message cũ được phát lại.
- Một producer xử lý chậm hơn producer khác.
- Network route hoặc broker consumer phân phối dữ liệu không đồng đều.

Nếu xử lý theo event time, E3 thuộc khoảng thời gian 10:00:00–10:00:10 dù nó đến sau E4. Nếu xử lý theo processing time, E3 có thể rơi vào cửa sổ 10:00:10–10:00:20.

**Đến sai thứ tự không nhất thiết là dữ liệu sai.** Pipeline phải định nghĩa thứ tự nào có ý nghĩa: thứ tự đến, thứ tự nguồn, thứ tự theo khóa hay thứ tự event time.

## 7. Window theo event time và processing time

Window gom sự kiện vào các khoảng thời gian để tính toán như count, sum, average hoặc join.

### 7.1. Tumbling window

Tumbling window có kích thước cố định và không chồng lấn. Với cửa sổ 10 giây:

```text
[10:00:00, 10:00:10)
[10:00:10, 10:00:20)
[10:00:20, 10:00:30)
```

Ký hiệu `[start, end)` nghĩa là bao gồm thời điểm bắt đầu và không bao gồm thời điểm kết thúc. Sự kiện đúng 10:00:10 thuộc cửa sổ thứ hai.

### 7.2. Sliding window

Sliding window có độ dài và bước trượt riêng. Ví dụ cửa sổ dài 10 giây, trượt mỗi 5 giây:

```text
[10:00:00, 10:00:10)
     [10:00:05, 10:00:15)
          [10:00:10, 10:00:20)
```

Một sự kiện có thể thuộc nhiều cửa sổ.

### 7.3. Session window

Session window nhóm các sự kiện có hoạt động gần nhau; một khoảng im lặng vượt ngưỡng sẽ kết thúc session. Ví dụ ngưỡng gap là 5 phút: các sự kiện cách nhau dưới 5 phút có thể thuộc cùng session, còn một sự kiện đến sau khoảng nghỉ dài sẽ mở session mới. Late events có thể làm thay đổi ranh giới session tùy semantics của engine.

### 7.4. Cùng một window nhưng dùng timestamp khác nhau

Giả sử dùng tumbling window 10 giây với các sự kiện ở mục 6:

| Event | Event time | Processing time | Event-time window | Processing-time window |
| --- | --- | --- | --- | --- |
| E1 | 10:00:01 | 10:00:03 | 10:00:00–10:00:10 | 10:00:00–10:00:10 |
| E2 | 10:00:08 | 10:00:09 | 10:00:00–10:00:10 | 10:00:00–10:00:10 |
| E4 | 10:00:15 | 10:00:13 | 10:00:10–10:00:20 | 10:00:10–10:00:20 |
| E3 | 10:00:04 | 10:00:15 | 10:00:00–10:00:10 | 10:00:10–10:00:20 |

E3 là ví dụ rõ nhất: event time xếp nó vào cửa sổ đầu, processing time xếp nó vào cửa sổ sau. Nếu báo cáo đo số sự kiện thực sự xảy ra trong từng khoảng, event-time window thường phù hợp hơn. Nếu báo cáo đo tải mà operator phải xử lý theo từng khoảng, processing-time window có thể phù hợp hơn.

## 8. Watermark: ước lượng tiến độ event time

Với event-time window, hệ thống cần biết khi nào có thể xem một cửa sổ là tương đối đầy đủ. Nhưng nguồn có thể tiếp tục gửi sự kiện cũ bất cứ lúc nào; không thể chỉ dựa vào processing time để kết luận rằng không còn event time nhỏ hơn một mốc.

**Watermark** là tín hiệu/ước lượng tiến độ event time: runtime cho biết nó tin rằng các sự kiện có timestamp trước một mốc nhất định sẽ không còn đến trong điều kiện vận hành đã định nghĩa.

Ví dụ một chiến lược đơn giản:

\[
W = \text{maxEventTimeObserved} - \text{allowedOutOfOrderness}
\]

Trong đó:

- `maxEventTimeObserved` là timestamp lớn nhất đã quan sát.
- `allowedOutOfOrderness` là khoảng lệch thứ tự mà hệ thống dự kiến chấp nhận.
- `W` là watermark ước lượng.

Giả sử đã quan sát event time 10:00:15 và cho phép lệch thứ tự 5 giây:

\[
W=10{:}00{:}15-5s=10{:}00{:}10.
\]

Watermark đã đi đến 10:00:10. Một sự kiện có event time 10:00:04 đến sau đó được xem là late so với watermark. Cách xác định chính xác "late" và thời điểm đóng window phụ thuộc framework, operator và allowed lateness đã cấu hình.

### Watermark không phải bằng chứng tuyệt đối

Watermark thường dựa trên giả định về độ trễ tối đa, tốc độ timestamp hoặc tiến độ của các partition. Một sự kiện rất cũ vẫn có thể đến sau watermark vì thiết bị offline lâu, replay hoặc lỗi hệ thống.

Do đó:

- Watermark là tín hiệu tiến độ, không phải timestamp của sự kiện.
- Watermark không đồng nghĩa nguồn đã kết thúc.
- Watermark không bảo đảm tuyệt đối không còn late event.
- Chính sách late event quyết định dữ liệu đến muộn được xử lý ra sao.

### Nhiều input và watermark chậm nhất

Khi một operator nhận dữ liệu từ nhiều input/partition, watermark tổng hợp thường phải xét input chậm nhất còn hoạt động. Nếu một partition không phát dữ liệu, watermark tổng có thể đứng yên và window không được đóng.

Một số runtime hỗ trợ đánh dấu input idle sau một khoảng thời gian để không giữ watermark toàn cục lại mãi. Nhưng nếu partition idle thực tế vẫn có thể phát lại dữ liệu cũ, sự kiện đến sau khi input được đánh dấu idle cần đi theo late-event policy.

## 9. Late events và allowed lateness

**Late event** là sự kiện có event time thuộc vùng thời gian mà watermark đã vượt qua hoặc window đã được runtime xem là đủ điều kiện đóng, nhưng sự kiện chỉ đến sau đó.

Các chính sách thường gặp:

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| Drop late event | Bỏ sự kiện đến muộn | Dữ liệu trễ không còn giá trị hoặc có thể bỏ theo hợp đồng |
| Side output / late stream | Đưa sang nhánh riêng | Cần kiểm tra, audit hoặc xử lý ngoại lệ |
| Update window result | Mở lại/cập nhật kết quả đã phát | Sink hỗ trợ cập nhật hoặc upsert |
| Allowed lateness | Giữ state window thêm một khoảng | Muốn chấp nhận sự kiện trễ trong giới hạn |
| Recompute | Tính lại kết quả từ dữ liệu đã lưu | Batch correction hoặc báo cáo cần độ chính xác cao |

**Allowed lateness** là khoảng thời gian sau khi window được coi là kết thúc theo watermark mà runtime vẫn giữ state để chấp nhận late events. Hết khoảng đó, state có thể được dọn; sự kiện đến sau nữa có thể bị bỏ hoặc chuyển sang nhánh riêng. Cách tính và hành vi cụ thể khác nhau giữa framework.

Nếu sink đã gửi email hoặc kích hoạt thanh toán dựa trên kết quả window, cập nhật lại kết quả sau late event không tự thu hồi side effect. Cần phân biệt kết quả có thể cập nhật (dashboard, aggregate lưu trong DB) với hành động không thể đảo ngược.

## 10. Replay và tính tái lập kết quả

Replay là phát lại dữ liệu đã lưu để khôi phục, sửa lỗi hoặc tính lại báo cáo.

Với **event time**, nếu timestamp nguồn được giữ nguyên, cùng dữ liệu và cùng quy tắc window/late-event có thể tái tạo kết quả nghiệp vụ gần như giống nhau. Tuy nhiên, vẫn cần cố định phiên bản code, schema, timezone, watermark strategy và trạng thái ban đầu.

Với **processing time**, replay thường diễn ra ở thời điểm khác và tốc độ khác. Một sự kiện có thể rơi vào window khác, vì vậy kết quả processing-time window có thể không giống lần chạy trước.

| Yếu tố | Ảnh hưởng khi replay |
| --- | --- |
| Event timestamp gốc | Giúp sự kiện trở lại đúng event-time window |
| Processing timestamp mới | Có thể đưa sự kiện vào window khác |
| Watermark strategy | Ảnh hưởng thời điểm đóng window và phân loại late event |
| Allowed lateness | Ảnh hưởng thời gian giữ state và chấp nhận dữ liệu cũ |
| Schema/code version | Có thể thay đổi cách parse hoặc tính toán |
| Initial state/checkpoint | Ảnh hưởng kết quả stateful operator |

Event-time processing hỗ trợ tính tái lập tốt hơn, nhưng không tự bảo đảm deterministic end-to-end. Các nguồn bất định khác như thứ tự join, random, external API và side effect vẫn cần được kiểm soát.

## 11. Clock skew, timezone và timestamp chất lượng thấp

Event time thường đến từ thiết bị hoặc hệ thống phân tán. Đồng hồ có thể lệch do:

- Thiết bị không đồng bộ NTP/PTP.
- Đồng hồ phần cứng chạy nhanh/chậm.
- Thiết bị mất nguồn rồi khởi động với thời gian sai.
- Timestamp bị tạo tại gateway thay vì nơi sự kiện thực sự xảy ra.
- Dữ liệu được chuyển đổi timezone hoặc parse sai định dạng.

Các nguyên tắc:

1. Ưu tiên timestamp chuẩn hóa theo UTC, ví dụ ISO-8601 có hậu tố `Z`.
2. Lưu timezone/offset nếu nguồn cung cấp timestamp địa phương.
3. Ghi rõ timestamp được tạo ở đâu: device, gateway, broker hay service.
4. Kiểm tra timestamp nằm trong phạm vi hợp lý; phát hiện giá trị quá xa tương lai hoặc quá cũ.
5. Không tự sửa timestamp âm thầm; nếu phải hiệu chỉnh, lưu cả giá trị gốc và giá trị hiệu chỉnh.
6. Dùng sequence/version khi cần thứ tự ổn định trong cùng nguồn hoặc cùng khóa.

Không nên giả định timestamp event time luôn đồng bộ hoàn hảo giữa các máy. Nếu hai sự kiện từ hai thiết bị có timestamp cách nhau 2 ms nhưng clock skew có thể là 100 ms, không thể kết luận sự kiện nào xảy ra trước chỉ từ timestamp đó.

## 12. Ví dụ Java: phân nhóm theo event time và processing time

Ví dụ Java 17 dưới đây dùng cùng một danh sách sự kiện nhưng nhóm hai lần: một lần theo event time, một lần theo thời điểm xử lý đã ghi nhận. Cả hai đều dùng tumbling window 10 giây, căn theo UTC epoch.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class EventTimeVsProcessingTimeDemo {
    record Event(
            String id,
            Instant eventTime,
            Instant processedAt
    ) {}

    static Instant windowStart(Instant timestamp, long sizeSeconds) {
        long startEpochSecond =
                Math.floorDiv(timestamp.getEpochSecond(), sizeSeconds)
                        * sizeSeconds;
        return Instant.ofEpochSecond(startEpochSecond);
    }

    static Map<Instant, List<String>> groupByWindow(
            List<Event> events,
            long sizeSeconds,
            boolean useEventTime) {
        Map<Instant, List<String>> windows = new TreeMap<>();

        for (Event event : events) {
            Instant timestamp = useEventTime
                    ? event.eventTime()
                    : event.processedAt();
            Instant start = windowStart(timestamp, sizeSeconds);
            windows.computeIfAbsent(start, ignored -> new ArrayList<>())
                    .add(event.id());
        }
        return windows;
    }

    public static void main(String[] args) {
        List<Event> events = List.of(
                new Event("E1",
                        Instant.parse("2026-12-06T10:00:01Z"),
                        Instant.parse("2026-12-06T10:00:03Z")),
                new Event("E2",
                        Instant.parse("2026-12-06T10:00:08Z"),
                        Instant.parse("2026-12-06T10:00:09Z")),
                new Event("E4",
                        Instant.parse("2026-12-06T10:00:15Z"),
                        Instant.parse("2026-12-06T10:00:13Z")),
                new Event("E3",
                        Instant.parse("2026-12-06T10:00:04Z"),
                        Instant.parse("2026-12-06T10:00:15Z"))
        );

        Map<Instant, List<String>> byEventTime =
                groupByWindow(events, 10, true);
        Map<Instant, List<String>> byProcessingTime =
                groupByWindow(events, 10, false);

        System.out.println("event-time windows:");
        byEventTime.forEach((window, ids) ->
                System.out.println(window + " -> " + ids));

        System.out.println("processing-time windows:");
        byProcessingTime.forEach((window, ids) ->
                System.out.println(window + " -> " + ids));
    }
}
```

Lưu thành `EventTimeVsProcessingTimeDemo.java`, biên dịch và chạy:

```text
javac EventTimeVsProcessingTimeDemo.java
java EventTimeVsProcessingTimeDemo
```

Kết quả:

```text
event-time windows:
2026-12-06T10:00:00Z -> [E1, E2, E3]
2026-12-06T10:00:10Z -> [E4]
processing-time windows:
2026-12-06T10:00:00Z -> [E1, E2]
2026-12-06T10:00:10Z -> [E4, E3]
```

### Giải thích

- `windowStart` làm tròn timestamp xuống đầu cửa sổ 10 giây.
- `groupByWindow(..., true)` sử dụng `eventTime`.
- `groupByWindow(..., false)` sử dụng `processedAt`.
- E3 có event time 10:00:04 nhưng được xử lý lúc 10:00:15, nên thuộc hai cửa sổ khác nhau tùy semantics.
- `TreeMap` giúp in các cửa sổ theo thứ tự thời gian.

Đây là ví dụ nhóm một tập dữ liệu đã có sẵn timestamp. Nó **không phải streaming engine**: không có watermark, state window đang mở, allowed lateness, trigger hay cancellation. Trong pipeline thực tế, runtime phải quản lý các yếu tố đó khi dữ liệu đến liên tục.

## 13. Đo độ trễ bằng nhiều timestamp

Nếu lưu cả event time, ingestion time và processing time, có thể tách các loại độ trễ:

\[
\text{ingestion delay} =
t_{\text{ingestion}}-t_{\text{event}}
\]

\[
\text{queue/processing delay} =
t_{\text{processing}}-t_{\text{ingestion}}
\]

\[
\text{end-to-end delay} =
t_{\text{processing}}-t_{\text{event}}
\]

Ví dụ:

| Timestamp | Giá trị |
| --- | --- |
| Event time | 10:00:04 |
| Ingestion time | 10:00:15 |
| Processing time | 10:00:18 |
| Ingestion delay | 11 giây |
| Processing delay sau ingestion | 3 giây |
| End-to-end delay | 14 giây |

Các phép trừ này chỉ có ý nghĩa nếu timestamp đồng bộ đủ tốt và cùng quy ước timezone/clock. Clock skew giữa device và server có thể làm ingestion delay âm hoặc sai lệch; cần quan sát chất lượng clock trước khi diễn giải metric.

## 14. Chọn loại thời gian theo yêu cầu

| Câu hỏi nghiệp vụ/vận hành | Loại thời gian phù hợp |
| --- | --- |
| Có bao nhiêu giao dịch thực sự xảy ra trong mỗi phút? | Event time |
| Có bao nhiêu message được consumer xử lý trong mỗi phút? | Processing time |
| Sự kiện mất bao lâu để đi từ thiết bị vào hệ thống? | Event time và ingestion time |
| Queue/scheduler làm tăng độ trễ bao nhiêu? | Ingestion time và processing time |
| Báo cáo lịch sử cần replay nhất quán? | Event time, cùng policy replay cố định |
| Dashboard giám sát tải runtime theo phút? | Processing time |
| Phát hiện thiết bị gửi dữ liệu trễ? | Event time so với ingestion time |

Nhiều hệ thống cần cả hai góc nhìn. Ví dụ dashboard vận hành có thể hiển thị throughput theo processing time, trong khi báo cáo kinh doanh tổng hợp theo event time.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng processing time cho báo cáo thời điểm nghiệp vụ | Sự kiện đến trễ bị đưa vào sai khoảng | Dùng event time và watermark |
| Coi ingestion time là event time | Độ trễ mạng làm sai thời điểm xảy ra | Lưu riêng hai timestamp |
| Giả định event time luôn theo thứ tự đến | Late events bị gán sai window hoặc bỏ qua | Xác định out-of-order policy |
| Coi watermark là bảo đảm không còn sự kiện cũ | Có thể mất dữ liệu đến rất muộn | Đặt allowed lateness và late side output |
| Đóng window chỉ dựa trên đồng hồ xử lý | Window event-time có thể đóng quá sớm hoặc muộn | Dùng watermark theo semantics của engine |
| Không xét input idle | Watermark tổng có thể đứng yên | Dùng idle detection với chính sách late event |
| Replay bằng processing time rồi so với kết quả cũ | Window có thể khác vì thời điểm replay | Giữ event timestamp và cố định policy |
| Tin timestamp thiết bị tuyệt đối | Clock skew làm sai thứ tự và latency | Đồng bộ clock, kiểm tra timestamp và dùng sequence |
| Gửi side effect khi window tạm đóng | Late event có thể làm kết quả đổi sau đó | Chọn trigger/finalization và cơ chế bù trừ phù hợp |

## 16. Bài tập áp dụng

### Bài 1 — Chọn window

Một hệ thống cần tính số lần nhấn nút thực tế theo từng phút. Thiết bị có thể offline 30 giây rồi gửi bù sự kiện. Nên dùng event time hay processing time?

**Gợi ý:** Event time phản ánh phút người dùng thực sự nhấn nút. Cần watermark và late-event policy để xử lý dữ liệu gửi bù.

### Bài 2 — Đo queue delay

Một message được tạo lúc 09:00:00, broker nhận lúc 09:00:02 và consumer xử lý lúc 09:00:12. Độ trễ ingestion và processing sau ingestion là bao nhiêu?

**Gợi ý:** Ingestion delay là 2 giây; thời gian từ ingestion đến processing là 10 giây. Tổng event-to-processing delay là 12 giây.

### Bài 3 — Sự kiện đến sai thứ tự

Window event-time `[10:00:00, 10:00:10)` đã được watermark vượt qua. Một event có timestamp 10:00:04 đến sau đó. Cần làm gì?

**Gợi ý:** Xử lý theo allowed lateness; cập nhật window nếu còn state và sink hỗ trợ, hoặc phát late event sang nhánh riêng/drop theo hợp đồng. Không âm thầm coi timestamp là processing time.

### Bài 4 — Replay

Một báo cáo processing-time window được tính lại vào ngày hôm sau từ cùng dữ liệu. Vì sao kết quả có thể khác?

**Gợi ý:** Thời điểm replay khác làm sự kiện rơi vào processing-time window khác. Event-time timestamp gốc giúp tái tạo phân nhóm theo thời điểm xảy ra.

### Bài 5 — Clock skew

Hai thiết bị gửi sự kiện có timestamp cách nhau 5 ms, nhưng đồng hồ có thể lệch tới 100 ms. Có thể kết luận sự kiện nào xảy ra trước không?

**Gợi ý:** Không thể chỉ dựa vào timestamp. Cần đồng bộ clock tốt hơn hoặc sequence/version từ nguồn có thẩm quyền.

## 17. Checklist thiết kế time semantics

Trước khi triển khai window hoặc phép tính thời gian, hãy xác định:

1. Timestamp nào đại diện cho thời điểm nghiệp vụ?
2. Timestamp được tạo ở device, gateway, broker hay operator?
3. Có lưu riêng event time, ingestion time và processing time không?
4. Clock có đồng bộ UTC và có thể tin cậy không?
5. Dữ liệu có thể đến sai thứ tự hoặc replay không?
6. Window là tumbling, sliding hay session; dùng loại thời gian nào?
7. Watermark được tạo từ nguồn/partition nào và kết hợp ra sao?
8. Input idle được xử lý thế nào?
9. Allowed lateness và late-event policy là gì?
10. Sink có hỗ trợ update/retract hoặc idempotent upsert không?
11. Replay cần tái tạo kết quả theo event time hay mô phỏng processing time?
12. Metric nào đo ingestion delay, queue delay và end-to-end delay?

## 18. Tổng kết

**Event time** trả lời sự kiện xảy ra khi nào; **processing time** trả lời hệ thống xử lý nó khi nào; **ingestion time** cho biết hệ thống nhận dữ liệu khi nào. Ba mốc có thể cách nhau đáng kể vì network, queue, backpressure và scheduler.

Event-time window phù hợp cho phân tích theo thời điểm nghiệp vụ nhưng cần xử lý out-of-order events, watermark và lateness. Processing-time window đơn giản và phản ánh hoạt động runtime, nhưng kết quả phụ thuộc thời điểm xử lý và có thể thay đổi khi replay. Ingestion time hữu ích để đo độ trễ đầu vào và quan sát chất lượng nguồn.

Hãy lưu timestamp với semantics rõ ràng, chọn đúng loại thời gian cho từng phép tính, định nghĩa chính sách late event và kiểm tra clock skew. Khi đó pipeline có thể vừa mô tả đúng thời điểm nghiệp vụ, vừa quan sát được độ trễ vận hành và kiểm soát việc chốt kết quả theo cửa sổ.
