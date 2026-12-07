# Điều khiển thời gian để kiểm tra cửa sổ và bản ghi đến muộn

> **Ý chính:** Kiểm thử pipeline streaming cần điều khiển cả event time, processing time và watermark. Nếu chỉ dùng đồng hồ thật hoặc Thread.sleep, test dễ chập chờn và khó tái hiện tình huống event đến muộn. Apache Beam cung cấp TestStream để phát phần tử có timestamp xác định, tiến watermark và dịch processing time theo từng bước. Nhờ đó có thể kiểm tra window, trigger, pane, allowed lateness và cleanup một cách xác định, đồng thời chứng minh pipeline xử lý đúng event đến trước, trong và sau thời hạn chấp nhận.

Bài học thuộc chương **Kiểm thử** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối mô hình dataflow với cách kiểm thử pipeline theo thời gian: source phát event, window gom dữ liệu, watermark biểu diễn tiến độ event time, trigger phát kết quả và state được giữ đến khi hết allowed lateness. Trọng tâm là dùng TestStream, TestPipeline và PAssert để kiểm tra cửa sổ, bản ghi đến muộn, processing-time trigger, pane accumulation và ranh giới cleanup mà không phụ thuộc thời gian thực của máy chạy test.

## 1. Vì sao cần điều khiển thời gian khi kiểm thử?

Trong pipeline batch, dữ liệu thường có điểm kết thúc nên test có thể đưa một tập input cố định rồi kiểm tra output. Với streaming, dữ liệu có thể đến liên tục và kết quả phụ thuộc vào thời gian.

Một event có thể:
- Đến trước khi watermark vượt qua cuối window.
- Đến sau khi window đã phát on-time pane nhưng vẫn nằm trong allowed lateness.
- Đến sau khi state của window đã hết hạn.
- Đến sớm theo processing time nhưng có event timestamp ở tương lai.
- Đến muộn theo event time dù được xử lý ngay khi nhận.

Nếu test chỉ gửi dữ liệu rồi đợi vài giây, nó không kiểm soát chính xác watermark hoặc trigger. Thời gian thực của máy, scheduler và tốc độ test runner có thể khiến kết quả khác nhau giữa các lần chạy.

~~~mermaid
flowchart LR
    E["Timestamped events"] --> W["Window assignment"]
    W --> M["Watermark progress"]
    M --> T["Trigger"]
    T --> P["Pane output"]
    P --> A["Assertions"]
    L["Late event"] --> W
~~~

Kiểm thử thời gian phải kiểm soát được thời điểm event xuất hiện và thời điểm hệ thống tin rằng event time đã tiến tới đâu.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt event time, processing time và ingestion time.
2. Giải thích window, watermark, trigger, pane và allowed lateness.
3. Dùng TestStream để phát event với timestamp có chủ đích.
4. Tiến watermark và processing time mà không dùng sleep.
5. Kiểm tra on-time pane, late pane và event quá thời hạn.
6. Kiểm tra accumulation mode và nội dung pane.
7. Viết assertion theo window mà không giả định thứ tự toàn cục.
8. Tổ chức test deterministic cho fixed, sliding và session window.

## 2. Ba khái niệm thời gian phải phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Event time** | Thời điểm sự kiện thực sự xảy ra theo timestamp gắn với event | Đơn hàng được tạo lúc 10:02 |
| **Processing time** | Thời điểm worker đang xử lý event | Worker xử lý event lúc 10:05 |
| **Ingestion time** | Thời điểm hệ thống ingest nhận event | Broker nhận event lúc 10:03 |

Một event xảy ra lúc 10:02 nhưng bị mất mạng và đến pipeline lúc 10:05. Event time là 10:02, còn processing time gần 10:05. Nếu window theo event time, event có thể thuộc cửa sổ 10:00–10:05 dù worker nhận nó sau khi cửa sổ gần kết thúc.

Test phải xác định timestamp nào được dùng. Nếu pipeline vô tình thay event time bằng processing time, test có thể pass nhưng kết quả nghiệp vụ bị lệch.

### 2.1. Timestamp là một phần của input contract

Với mỗi event, cần xác định:
- Timestamp đến từ producer hay do source gắn.
- Đơn vị timestamp là milliseconds, microseconds hay seconds.
- Timezone và quy tắc chuyển đổi.
- Timestamp có thể thiếu hoặc sai lệch bao nhiêu.
- Có cho phép timestamp ở tương lai không.
- Event được replay có giữ timestamp gốc không.

Trong test, hãy tạo timestamp tường minh bằng TimestampedValue. Không để kết quả phụ thuộc thời điểm test chạy.

## 3. Window xác định phạm vi dữ liệu

Window chia stream thành các nhóm hữu hạn để aggregate hoặc phát kết quả theo thời gian.

| Loại window | Quy tắc | Trường hợp sử dụng |
| --- | --- | --- |
| Fixed | Các khoảng cố định, không chồng lấp | Tổng giao dịch mỗi 5 phút |
| Sliding | Các khoảng có thể chồng lấp | Số event trong 10 phút cập nhật mỗi phút |
| Session | Gom event theo khoảng im lặng | Phiên hoạt động của user |

Với fixed window 5 phút, một event có timestamp 10:02 thuộc window 10:00–10:05. Window thường được biểu diễn theo khoảng nửa mở: bao gồm start và không bao gồm end. Event đúng tại 10:05 thuộc window tiếp theo.

### 3.1. Boundary test

Luôn kiểm tra timestamp ở:
- Ngay trước window end.
- Đúng window end.
- Ngay sau window end.
- Đúng window start của window kế tiếp.

Lỗi một millisecond hoặc nhầm đơn vị seconds/milliseconds có thể làm event vào sai window. Dùng các timestamp cụ thể, dễ đọc và có ý nghĩa với ranh giới.

## 4. Watermark là tiến độ event time

Watermark là ước lượng của hệ thống về tiến độ event time: hệ thống tin rằng các event có timestamp nhỏ hơn một mốc đã phần lớn được quan sát.

Watermark:
- Không phải đồng hồ wall-clock.
- Không phải timestamp của event cuối cùng vừa nhận.
- Có thể tiến chậm hơn processing time.
- Có thể khác giữa các source hoặc partition.
- Là tín hiệu để trigger và cleanup state của window.

Khi watermark vượt qua cuối window, trigger on-time có thể phát kết quả. Sau đó, nếu allowed lateness còn hiệu lực, event đến muộn vẫn có thể làm phát late pane.

~~~mermaid
flowchart LR
    T0["Window starts"] --> T1["Events arrive"]
    T1 --> T2["Watermark passes window end"]
    T2 --> T3["On-time pane"]
    T3 --> T4["Allowed lateness period"]
    T4 --> T5["Late event / late pane"]
    T5 --> T6["Window state cleanup"]
~~~

### 4.1. Watermark và event đến muộn

Một event được xem là late theo quan hệ giữa timestamp của event và watermark hiện tại. Event có timestamp thuộc window cũ nhưng đến sau khi watermark đã vượt cuối window có thể kích hoạt late firing nếu state vẫn còn trong allowed lateness.

Watermark là ước lượng. Trong production, nguồn có thể phát watermark chậm vì partition im lặng, event bị trễ hoặc source không đủ thông tin. TestStream cho phép đặt watermark chính xác để kiểm tra từng trường hợp.

## 5. Trigger và pane

Trigger xác định khi nào kết quả của window được phát. Một window có thể phát nhiều pane:
- **Early pane:** phát trước khi watermark vượt cuối window.
- **On-time pane:** phát khi watermark vượt cuối window.
- **Late pane:** phát sau on-time khi có event muộn được chấp nhận.

Accumulation mode quyết định nội dung mỗi pane:
- **Accumulating:** pane sau chứa dữ liệu tích lũy từ đầu window.
- **Discarding:** pane sau chỉ chứa dữ liệu mới kể từ lần firing trước.

Ví dụ một window nhận hai event:
- On-time pane có count = 1.
- Một event đến muộn.
- Late pane có thể có count = 2 ở accumulating mode.
- Late pane có thể có count = 1 ở discarding mode.

Sink phải hiểu pane là snapshot tích lũy hay delta. Nếu sink append cả hai giá trị 1 và 2 rồi cộng lại, doanh thu có thể bị đếm thành 3 thay vì 2.

### 5.1. Allowed lateness

Allowed lateness quy định khoảng thời gian state của window tiếp tục được giữ sau khi watermark vượt cuối window. Event đến trong khoảng này có thể được chấp nhận và làm phát late pane.

Khi watermark vượt qua cuối window cộng allowed lateness, state có thể được cleanup và event mới cho window đó thường bị loại theo policy mặc định.

Allowed lateness không phải thời gian chờ tính từ lúc event đầu tiên đến. Nó được tính tương quan với end của window và watermark.

## 6. TestStream là đồng hồ điều khiển của test

Apache Beam TestStream là nguồn dữ liệu kiểm thử cho streaming pipeline. TestStream cho phép định nghĩa chuỗi sự kiện theo thứ tự:
- addElements: phát phần tử, có thể kèm timestamp cụ thể.
- advanceWatermarkTo: tiến watermark tới một Instant.
- advanceProcessingTime: tiến processing time một khoảng.
- advanceWatermarkToInfinity: kết thúc input bằng watermark vô hạn.

Ví dụ khung:

~~~java
TestStream<String> events =
    TestStream.create(StringUtf8Coder.of())
        .addElements(
            TimestampedValue.of("order-1", new Instant(60_000L))
        )
        .advanceWatermarkTo(new Instant(6 * 60_000L))
        .advanceWatermarkToInfinity();
~~~

TestStream điều khiển thời gian logic của pipeline. Nó không cần đợi sáu phút theo đồng hồ thật để watermark đi tới mốc sáu phút.

### 6.1. Watermark phải tiến đơn điệu

Watermark chỉ được tiến về phía trước. Không thể:
1. Tiến watermark tới 10 phút.
2. Sau đó lùi về 8 phút.
3. Mong pipeline quên rằng nó đã thấy watermark 10 phút.

Muốn mô phỏng late event, hãy tiến watermark qua cuối window trước, rồi thêm event có timestamp thuộc window cũ. Watermark vẫn giữ nguyên hoặc tiếp tục tiến; timestamp của event mới có thể nhỏ hơn watermark.

### 6.2. Processing time độc lập với watermark

advanceProcessingTime(Duration) dịch processing time. Nó không tự động tiến event-time watermark.

Điều này rất quan trọng khi test trigger kết hợp:
- Event-time trigger chờ watermark.
- Processing-time trigger chờ thời gian xử lý.
- Một test có thể tiến processing time nhưng giữ watermark.
- Sau đó tiến watermark mà không cần tăng processing time thêm.

## 7. Cấu trúc một pipeline test

Một test Beam thường dùng:
- TestPipeline để tạo pipeline kiểm thử.
- TestStream để điều khiển input và thời gian.
- Window/trigger để cấu hình semantics.
- PAssert để kiểm tra output.
- DirectRunner hoặc test runner tương thích để thực thi.

Ví dụ skeleton:

~~~java
@Test
public void countsEventsInWindow() {
    TestPipeline pipeline = TestPipeline.create();

    TestStream<String> input = TestStream
        .create(StringUtf8Coder.of())
        .addElements(
            TimestampedValue.of("shop-A", new Instant(60_000L)),
            TimestampedValue.of("shop-A", new Instant(120_000L))
        )
        .advanceWatermarkTo(new Instant(6 * 60_000L))
        .advanceWatermarkToInfinity();

    PCollection<KV<String, Long>> counts = pipeline
        .apply("Events", input)
        .apply("FiveMinuteWindow",
            Window.<String>into(
                FixedWindows.of(Duration.standardMinutes(5))
            ))
        .apply("CountPerShop", Count.perElement());

    PAssert.that(counts)
        .containsInAnyOrder(KV.of("shop-A", 2L));

    pipeline.run().waitUntilFinish();
}
~~~

Hai event ở phút 1 và phút 2 thuộc window [0, 5 phút). Watermark tiến tới phút 6 để vượt cuối window, sau đó tiến tới infinity để kết thúc test stream.

Ví dụ dùng Joda Instant/Duration theo API Beam Java phổ biến. Cần dùng đúng dependency và phiên bản Beam SDK của project.

## 8. Kiểm tra on-time window result

Trước tiên hãy kiểm tra trường hợp không có late event:
1. Phát một hoặc nhiều event với timestamp trong window.
2. Tiến watermark vượt cuối window.
3. Chờ trigger on-time phát kết quả.
4. Kết thúc source.
5. Assert kết quả của window.

Không cần dùng sleep. Nếu test không tiến watermark vượt end, on-time trigger có thể không phát dù processing time đã trôi qua rất lâu.

Ví dụ:
- Window: [0, 5 phút).
- Event timestamp: 1 phút và 2 phút.
- Watermark: 6 phút.
- Kết quả count: 2.

Đây là test nền tảng trước khi thêm late event hoặc early trigger.

## 9. Kiểm tra late event trong allowed lateness

Ví dụ sau mô phỏng:
- Event đầu tiên thuộc window 0–5 phút.
- Watermark tiến tới phút 6 và phát on-time pane.
- Một event có timestamp phút 4 đến sau watermark nhưng trước khi hết allowed lateness.
- Watermark tiến tới phút 8 để cleanup window.
- Một event khác thuộc window cũ đến sau thời hạn và bị loại.

~~~java
@Test
public void emitsOnTimeAndLatePanes() {
    TestPipeline pipeline = TestPipeline.create();

    TestStream<String> events = TestStream
        .create(StringUtf8Coder.of())
        .addElements(
            TimestampedValue.of("shop-A", new Instant(60_000L))
        )
        .advanceWatermarkTo(new Instant(6 * 60_000L))
        .addElements(
            TimestampedValue.of("shop-A", new Instant(4 * 60_000L))
        )
        .advanceWatermarkTo(new Instant(8 * 60_000L))
        .addElements(
            TimestampedValue.of("shop-A", new Instant(3 * 60_000L))
        )
        .advanceWatermarkToInfinity();

    PCollection<KV<String, Long>> counts = pipeline
        .apply("Events", events)
        .apply("WindowWithLateData",
            Window.<String>into(
                FixedWindows.of(Duration.standardMinutes(5))
            )
            .triggering(
                AfterWatermark.pastEndOfWindow()
                    .withLateFirings(
                        AfterPane.elementCountAtLeast(1)
                    )
            )
            .withAllowedLateness(Duration.standardMinutes(2))
            .accumulatingFiredPanes())
        .apply("CountPerShop", Count.perElement());

    IntervalWindow firstWindow = new IntervalWindow(
        new Instant(0),
        new Instant(5 * 60_000L)
    );

    PAssert.that(counts)
        .inWindow(firstWindow)
        .containsInAnyOrder(
            KV.of("shop-A", 1L),
            KV.of("shop-A", 2L)
        );

    pipeline.run().waitUntilFinish();
}
~~~

Cách đọc timeline:
- Event ở phút 1 đến trước watermark.
- Watermark phút 6 vượt cuối window phút 5; on-time pane có count 1.
- Event ở phút 4 đến khi watermark đã là phút 6; nó là late event nhưng window vẫn trong allowed lateness 2 phút.
- Late trigger phát pane tích lũy có count 2.
- Watermark phút 8 đã vượt mốc cleanup phút 7; event ở phút 3 đến sau đó quá muộn và không làm thay đổi output.

Assertion dùng inWindow để chỉ kiểm tra window đang quan tâm. containsInAnyOrder không phụ thuộc thứ tự phần tử mà runner phát.

### 9.1. Điều gì cần xác minh riêng?

Test trên xác minh các giá trị pane được phát cho window. Nếu cần xác minh timing metadata chính xác là EARLY, ON_TIME hoặc LATE, hãy đưa PaneInfo ra output kiểm thử bằng một DoFn riêng, như phần 12.

Không nên suy ra loại pane chỉ từ giá trị count. Hai pane có cùng value vẫn có thể thuộc các firing khác nhau.

## 10. Kiểm tra event quá allowed lateness

Event quá muộn là event đến sau khi watermark đã vượt end-of-window cộng allowed lateness. Theo policy mặc định, event cho window đã cleanup sẽ không làm phát pane mới.

Cần kiểm tra:
- Event thực sự thuộc window cũ.
- Watermark đã vượt cleanup horizon.
- Event không làm thay đổi aggregate output.
- Các window khác vẫn xử lý bình thường.
- Nếu nghiệp vụ cần giữ event quá muộn, có một đường xử lý riêng.

Không nên giả định Beam tự gửi mọi event quá muộn vào side output. Nếu cần dead-letter cho too-late data, hãy thiết kế cơ chế phân loại và lưu trữ rõ ràng, ví dụ kiểm tra timestamp so với watermark ở source/ingestion boundary hoặc giữ event log để reconciliation.

### 10.1. Late event không đồng nghĩa malformed event

Một event quá muộn vẫn có thể hợp lệ về nghiệp vụ. Nó chỉ không còn phù hợp với lifecycle của window hiện tại.

Có thể:
- Ghi vào late-event audit stream.
- Recompute window từ durable source.
- Phát correction event.
- Chấp nhận bỏ qua nếu SLA cho phép.

Policy cần được ghi vào hợp đồng dữ liệu.

## 11. Điều khiển processing-time trigger

Một trigger có thể phát early pane sau một khoảng processing time kể từ phần tử đầu tiên:

~~~java
Window.<String>into(
    FixedWindows.of(Duration.standardMinutes(5))
)
.triggering(
    AfterWatermark.pastEndOfWindow()
        .withEarlyFirings(
            AfterProcessingTime.pastFirstElementInPane()
                .plusDelayOf(Duration.standardMinutes(1))
        )
        .withLateFirings(
            AfterPane.elementCountAtLeast(1)
        )
)
.withAllowedLateness(Duration.standardMinutes(2))
.accumulatingFiredPanes();
~~~

TestStream có thể tiến processing time để kích hoạt early firing:

~~~java
TestStream<String> events = TestStream
    .create(StringUtf8Coder.of())
    .addElements(
        TimestampedValue.of("shop-A", new Instant(60_000L))
    )
    .advanceProcessingTime(Duration.standardMinutes(1))
    .advanceWatermarkTo(new Instant(6 * 60_000L))
    .advanceWatermarkToInfinity();
~~~

Timeline:
1. Event được thêm vào.
2. Processing time tiến một phút, đủ để early trigger có thể phát.
3. Watermark tiến qua cuối window, cho phép on-time trigger.
4. Source kết thúc.

### 11.1. Processing time không phải event time

Nếu chỉ gọi advanceProcessingTime, watermark không tự tiến. Một test chỉ tăng processing time có thể kích hoạt early pane nhưng không kích hoạt on-time pane.

Ngược lại, tiến watermark không đồng nghĩa đã đợi đủ processing-time delay. Test phải điều khiển đúng clock mà trigger sử dụng.

## 12. Kiểm tra PaneInfo và timing của pane

Nếu cần phân biệt EARLY, ON_TIME và LATE, có thể thêm một DoFn chỉ dùng trong test để chuyển pane metadata thành output dễ assert.

~~~java
static class DescribePaneFn
    extends DoFn<KV<String, Long>, String> {

    @ProcessElement
    public void process(
        @Element KV<String, Long> value,
        PaneInfo paneInfo,
        OutputReceiver<String> output
    ) {
        output.output(
            value.getKey()
                + "=" + value.getValue()
                + ":" + paneInfo.getTiming()
                + ":index=" + paneInfo.getIndex()
        );
    }
}
~~~

Áp dụng sau aggregate:

~~~java
PCollection<String> paneDescriptions =
    counts.apply("DescribePanes", ParDo.of(new DescribePaneFn()));
~~~

Khi test có early, on-time và late firing, có thể assert timing và pane index theo scenario. Hãy nhớ:
- Pane index bắt đầu từ 0 trong window.
- Pane timing có thể là EARLY, ON_TIME, LATE hoặc UNKNOWN.
- Pane index và isLast có semantics riêng.
- Không nên phụ thuộc pane index nếu test chỉ cần xác minh kết quả nghiệp vụ.

Nếu runner hoặc trigger cấu hình khác nhau, hãy kiểm tra contract cụ thể trước khi assert các chi tiết pane quá chặt.

## 13. Accumulating và discarding panes

Hai accumulation mode tạo ra output khác nhau khi một window phát nhiều pane.

| Mode | On-time pane | Late pane sau một event mới | Sink thường phù hợp |
| --- | --- | --- | --- |
| Accumulating | Tổng từ đầu window | Tổng mới bao gồm event cũ và mới | Upsert/snapshot theo window |
| Discarding | Phần dữ liệu từ lần firing gần nhất | Chỉ phần mới kể từ lần firing trước | Append/delta với consumer cộng dồn |

Để kiểm tra đúng:
1. Dùng cùng một TestStream với on-time và late event.
2. Chạy một pipeline với accumulatingFiredPanes.
3. Chạy một pipeline tương đương với discardingFiredPanes.
4. Assert pane output riêng cho từng mode.
5. Xác minh sink không cộng snapshot tích lũy như delta.

Ví dụ với accumulating:
- On-time: 10 giao dịch.
- Late: thêm 2 giao dịch.
- Pane tiếp theo: 12 giao dịch.

Ví dụ với discarding:
- On-time: 10 giao dịch.
- Late: pane tiếp theo có 2 giao dịch mới.

Không được cộng 10 + 12 trong trường hợp accumulating.

## 14. Kiểm tra fixed, sliding và session window

### 14.1. Fixed window

Test các event quanh boundary để xác minh event đúng tại end chuyển sang window kế tiếp. Dùng PAssert.inWindow cho từng IntervalWindow để không nhầm dữ liệu giữa hai cửa sổ.

### 14.2. Sliding window

Một event có thể thuộc nhiều window chồng lấp. Test cần kiểm tra:
- Kích thước window.
- Period/slide.
- Số window một event tham gia.
- Late event cập nhật từng window còn sống.
- Cleanup theo end và allowed lateness của từng window.

Không chỉ assert tổng số output; hãy assert từng window quan trọng.

### 14.3. Session window

Session window được tạo từ các event gần nhau theo gap duration. Event đến muộn có thể làm hai session trước đó nhập thành một session nếu timestamp của nó nối được khoảng cách.

Test session nên bao gồm:
- Hai event trong cùng session.
- Event cách nhau quá gap tạo session mới.
- Late event nối hai session.
- Watermark và allowed lateness làm session cleanup.
- Kết quả sau merge và pane update.

Vì session window có merging, không giả định mỗi event luôn thuộc một window cố định ngay từ đầu.

## 15. Gắn timestamp đúng trước khi window

Nếu source không cung cấp timestamp đúng, có thể dùng WithTimestamps để gắn event time từ field nghiệp vụ.

~~~java
PCollection<OrderEvent> timestamped = rawEvents.apply(
    "AssignEventTime",
    WithTimestamps.of(
        event -> new Instant(event.eventTimeMillis())
    )
);
~~~

Test timestamp assignment bằng các trường hợp:
- Timestamp bình thường.
- Timestamp thiếu hoặc null.
- Timestamp sai đơn vị.
- Timestamp quá xa trong tương lai.
- Timestamp cũ hơn watermark.
- Timestamp tại window boundary.

Không dùng thời điểm gọi Instant.now() trong transform nếu mục tiêu là test event time xác định. Hãy đưa timestamp vào input.

## 16. Nhiều source và watermark độc lập

Một graph có thể join nhiều PCollection đến từ các source khác nhau. Watermark của mỗi source có thể tiến với tốc độ khác nhau. Watermark downstream thường chịu ảnh hưởng bởi source chậm hơn hoặc input còn chưa hoàn tất.

Khi test nhiều source:
- Điều khiển watermark của từng TestStream rõ ràng.
- Không giả định hai source phát event cùng nhịp.
- Kiểm tra source im lặng có làm watermark downstream đứng lại không.
- Kiểm tra event từ source chậm đến sau on-time firing.
- Kiểm tra state của join còn sống trong allowed lateness hay không.

Nếu cần kiểm tra thứ tự tương đối giữa nhiều source, hãy thiết kế timeline cụ thể cho từng source. Đừng dựa vào thứ tự scheduling của thread trong test runner.

## 17. Assertion theo window và nội dung kết quả

PAssert có thể kiểm tra:
- Tập phần tử không phụ thuộc thứ tự.
- Kết quả trong một window cụ thể.
- Số lượng phần tử.
- Điều kiện tùy chỉnh qua satisfies.
- Kết quả singleton khi output được kỳ vọng có một giá trị.

Ví dụ:

~~~java
PAssert.that(windowedCounts)
    .inWindow(expectedWindow)
    .containsInAnyOrder(
        KV.of("shop-A", 2L),
        KV.of("shop-B", 1L)
    );
~~~

Dùng assertion theo window để tránh gom nhầm pane của nhiều window. Nếu output có nhiều firing, hãy xác định test đang kiểm tra:
- Tất cả pane đã phát.
- Chỉ pane cuối.
- Một pane theo timing.
- Giá trị cuối cùng ở sink sau upsert/merge.

Một assertion chỉ kiểm tra tổng cuối có thể bỏ sót việc trigger phát quá sớm hoặc phát duplicate pane.

## 18. Test deterministic: tránh sleep và đồng hồ thật

Không nên viết:

~~~java
Thread.sleep(5_000);
assertEquals(expected, result);
~~~

Sleep không đảm bảo watermark đã tiến hoặc trigger đã chạy. Nó chỉ làm test chậm và dễ flaky.

Thay vào đó:
- Dùng TestStream để thêm timestamped element.
- Dùng advanceWatermarkTo để kích hoạt event-time trigger.
- Dùng advanceProcessingTime cho processing-time trigger.
- Dùng advanceWatermarkToInfinity để kết thúc input.
- Dùng PAssert để đợi pipeline assertion hoàn tất.
- Dùng latch/barrier chỉ khi kiểm tra concurrency ngoài Beam clock.

Test deterministic nên dùng timestamp cố định và kiểm tra boundary rõ ràng. Không dùng thời gian hiện tại hoặc random timestamp không seed.

## 19. Các sai lầm thường gặp

### 19.1. Nhầm processing time với event time

Tiến processing time không làm watermark tiến. Trigger theo event time vẫn có thể chưa chạy.

### 19.2. Không tiến watermark qua cuối window

Có event trong window không có nghĩa on-time pane sẽ được phát. Phải tiến watermark vượt end-of-window.

### 19.3. Thêm late event trước khi watermark vượt end

Khi đó event vẫn là on-time. Muốn test late event, phải tiến watermark trước rồi mới thêm timestamp thuộc window cũ.

### 19.4. Để event đến sau allowed lateness nhưng kỳ vọng late pane

State có thể đã cleanup. Chọn watermark và event timestamp đúng timeline.

### 19.5. Dùng sleep để chờ trigger

Sleep không điều khiển watermark. Dùng TestStream.

### 19.6. Giả định PCollection có thứ tự

Runner phân tán có thể phát output theo thứ tự khác. Dùng containsInAnyOrder hoặc assert ordering contract riêng.

### 19.7. Không kiểm tra accumulation mode

Pane sau có thể là snapshot tích lũy hoặc delta. Sink phải hiểu semantics.

### 19.8. Test quá chặt vào pane index

Nếu mục tiêu nghiệp vụ chỉ cần tổng cuối, assert pane index có thể làm test phụ thuộc implementation không cần thiết. Chỉ kiểm tra pane metadata khi đó là contract cần bảo vệ.

### 19.9. Giả định event quá muộn tự vào DLQ

Windowing không tự tạo dead-letter output cho mọi event bị loại sau allowed lateness. Cần thiết kế late-data route riêng.

## 20. Quy trình thiết kế một test cho late data

1. **Chọn window:** fixed, sliding hoặc session.
2. **Chọn timestamp:** xác định event time cho từng input.
3. **Chọn watermark mốc:** trước end, sau end và sau allowed lateness.
4. **Chọn trigger:** on-time, early và late firing.
5. **Chọn accumulation mode:** accumulating hoặc discarding.
6. **Tạo TestStream:** sắp xếp addElements và time advance theo timeline.
7. **Chạy transform:** apply window, trigger, aggregate và sink logic cần test.
8. **Assert theo window:** kiểm tra pane và kết quả.
9. **Test quá muộn:** phát event sau cleanup horizon.
10. **Test boundary:** event đúng start/end và timestamp lệch.
11. **Test failure:** source restart, duplicate, late burst và sink retry.
12. **Chạy trên runner phù hợp:** xác minh TestStream và semantics được hỗ trợ.

Một test case tốt nên mô tả rõ timeline bằng phút/giây và expected pane. Người review có thể đọc test và hiểu tại sao một event được xem là on-time hay late.

## 21. Bảng timeline mẫu

Giả sử fixed window [0, 5 phút), allowed lateness 2 phút:

| Bước | Processing action | Watermark | Event timestamp | Kỳ vọng |
| --- | --- | --- | --- | --- |
| 1 | Thêm event A | Chưa vượt end | 1 phút | On-time candidate |
| 2 | Tiến watermark | 6 phút | — | On-time pane |
| 3 | Thêm event B | 6 phút | 4 phút | Late nhưng còn được chấp nhận |
| 4 | Tiến watermark | 8 phút | — | Window đã hết allowed lateness |
| 5 | Thêm event C | 8 phút | 3 phút | Too late, không cập nhật window |
| 6 | Tiến watermark infinity | Infinity | — | Kết thúc source/test |

Bảng này là một timeline logic, không phải thời gian wall-clock. TestStream thực hiện từng bước ngay trong test mà không phải đợi theo số phút tương ứng.

## 22. Bài thực hành: kiểm tra doanh thu theo cửa sổ 5 phút

Một pipeline nhận PaymentEvent gồm:
- paymentId
- storeId
- amount
- eventTime

Pipeline tổng hợp doanh thu theo store trong fixed window 5 phút:
- On-time pane khi watermark vượt cuối window.
- Early pane sau 1 phút processing time.
- Late pane khi có event đến muộn trong allowed lateness 2 phút.
- Accumulating mode.
- Event quá allowed lateness được ghi nhận theo policy riêng.

Hãy thiết kế TestStream và trả lời:

1. Event timestamp 1 phút thuộc window nào?
2. Watermark cần tiến tới mốc nào để phát on-time pane?
3. Làm thế nào kích hoạt early pane mà không tiến watermark?
4. Event timestamp 4 phút thêm sau watermark 6 phút có phải late không?
5. Watermark nào vượt cleanup horizon của window?
6. Event timestamp 3 phút thêm sau watermark 8 phút được xử lý ra sao?
7. Với accumulating mode, late pane chứa tổng hay delta?
8. Làm thế nào assert pane timing EARLY, ON_TIME và LATE?
9. Sink nên upsert theo key nào để tránh cộng snapshot nhiều lần?
10. Làm thế nào kiểm tra event đúng tại phút thứ 5 thuộc window kế tiếp?

<details>
<summary>Gợi ý lời giải</summary>

Event timestamp 1 phút thuộc window [0, 5 phút). Tiến watermark tới phút 6 để vượt end và kích hoạt on-time pane. Dùng advanceProcessingTime(Duration.standardMinutes(1)) để kích hoạt early trigger mà giữ watermark nguyên. Event timestamp 4 phút đến sau watermark 6 phút là late nhưng vẫn trong allowed lateness 2 phút vì cleanup horizon ở phút 7. Watermark 8 phút đã vượt horizon; event timestamp 3 phút đến sau đó là too late theo policy mặc định.

Accumulating pane chứa tổng từ đầu window, nên sink cần upsert theo composite key như storeId + windowStart và có thể cần pane/version metadata. Để assert timing, đưa PaneInfo ra output test bằng DoFn rồi dùng PAssert. Event đúng tại phút 5 thuộc window [5, 10 phút) vì end của window trước không được bao gồm.

</details>

### Câu hỏi tự kiểm tra

1. **TestStream điều khiển được gì?** Event có timestamp, watermark và processing time.
2. **advanceProcessingTime có tiến watermark không?** Không.
3. **Khi nào event trở thành late?** Khi event timestamp thuộc window đã qua theo watermark.
4. **Allowed lateness giữ state tới khi nào?** Tới watermark vượt end-of-window cộng allowed lateness.
5. **Early pane được kích hoạt bằng gì?** Trigger theo processing time hoặc điều kiện sớm khác.
6. **On-time pane được kích hoạt bởi gì?** Watermark vượt cuối window theo trigger.
7. **Late pane được kích hoạt khi nào?** Event muộn được chấp nhận và late trigger thỏa điều kiện.
8. **Accumulating pane chứa gì?** Dữ liệu tích lũy từ đầu window.
9. **Vì sao không dùng Thread.sleep?** Sleep không điều khiển watermark hoặc trigger một cách xác định.
10. **PAssert.inWindow hữu ích khi nào?** Khi cần kiểm tra output của một window cụ thể.

## 23. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Event time** | Thời điểm sự kiện xảy ra |
| **Processing time** | Thời điểm worker xử lý |
| **Ingestion time** | Thời điểm hệ thống nhận event |
| **Watermark** | Ước lượng tiến độ event time |
| **Window** | Nhóm event theo khoảng thời gian hoặc session |
| **Trigger** | Quy tắc phát kết quả của window |
| **Pane** | Một lần phát kết quả của window |
| **Early pane** | Pane phát trước watermark cuối window |
| **On-time pane** | Pane phát khi watermark vượt cuối window |
| **Late pane** | Pane phát do event đến muộn được chấp nhận |
| **Allowed lateness** | Khoảng thời gian tiếp tục giữ state sau end-of-window |
| **Accumulating mode** | Pane sau chứa dữ liệu tích lũy |
| **Discarding mode** | Pane sau chỉ chứa dữ liệu mới |
| **TestStream** | Nguồn test cho phép điều khiển event, watermark và processing time |
| **TestPipeline** | Pipeline harness dùng trong test Beam |
| **PAssert** | API assertion cho PCollection |
| **Event age** | Khoảng thời gian từ event timestamp tới thời điểm xử lý/quan sát |

## 24. Kết luận

Kiểm thử window và late data cần kiểm soát event time, processing time và watermark một cách độc lập. TestStream cho phép phát timestamped event, tiến watermark và processing time theo timeline xác định; TestPipeline và PAssert giúp xác minh kết quả theo window mà không phụ thuộc thứ tự toàn cục.

Hãy kiểm tra cả on-time, early, late và too-late event; xác minh trigger, pane accumulation, allowed lateness và cleanup. Dùng timestamp cố định, boundary test và assertion theo window; tránh Thread.sleep và đồng hồ thật. Khi test thể hiện rõ timeline và hợp đồng của sink, các lỗi về cửa sổ, bản ghi đến muộn và kết quả bị đếm trùng sẽ dễ tái hiện và sửa hơn.
