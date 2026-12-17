# Tính doanh thu theo cửa sổ thời gian sự kiện trong Flink rồi đo ảnh hưởng của watermark đến lần chốt

## 1. Mục tiêu và môi trường

Một báo cáo doanh thu có thể cần phát số đầu tiên sớm, nhận điều chỉnh trong một khoảng ngắn, rồi chuyển giao dịch đến quá hạn sang luồng đối soát. Nếu chỉ đổi watermark mà không xác định trigger, thời gian giữ trạng thái và cách ghi kết quả, rất dễ cộng hai bản tổng hoặc bỏ sót giao dịch.

Bài này dùng tình huống **`cua-so-doanh-thu` — Chốt doanh thu khi có giao dịch đến muộn** được cung cấp. Trọng tâm là Flink DataStream:

- Gán timestamp từ thời gian sự kiện.
- Phát watermark đúng theo dấu điều khiển của bộ kiểm thử.
- Khử trùng theo event_id trước phép tổng.
- Phát bản đầu và các bản cập nhật tích lũy của cửa sổ.
- Giữ trạng thái thêm hai phút theo watermark.
- Đưa sự kiện mới quá hạn vào side output.
- So sánh thời gian giữ bằng hai phút với bằng không.
- Ghi bản tổng bằng phép thay thế theo khóa, chịu được phát lại.

Mã minh họa dùng **Apache Flink 1.20.6, Java 17 và Maven**, chạy local với parallelism 1. Dòng 1.20 là nhánh LTS tại nguồn tham chiếu; bài cố định phiên bản để các API có nghĩa rõ ràng. Xem [trang phát hành Flink](https://flink.apache.org/downloads/).

Các đoạn mã, lệnh và assertion **chưa được chạy trong quá trình biên soạn**. Bảng kết quả bên dưới là kết quả suy ra từ hợp đồng kiểm thử đã cho, không phải log hiệu năng. Ví dụ không ghi giao dịch thật ra dịch vụ bên ngoài.

Ngày UTC `2025-01-01` được tự chọn **chỉ làm mốc chuyển HH:mm:ss thành epoch millisecond**. Tình huống gốc không quy định ngày cụ thể; mọi dòng vẫn thuộc cùng một ngày UTC như đề bài. Số `amount` giữ nguyên đơn vị của đề, không tự diễn giải thành đồng, cent hay nghìn đồng.

## 2. Đề bài thực hành: dữ liệu và đồng hồ giả lập

Mọi dòng là đầu vào của **một luồng đã hợp nhất**, theo đúng thứ tự nhận. Dòng watermark mang tiến độ toàn luồng do bộ kiểm thử phát:

```csv
kind,received_at,event_id,event_at,amount,watermark
event,10:01:00,E1,10:00:20,30,
event,10:03:00,E2,10:02:00,40,
event,10:05:10,E3,10:05:00,50,
watermark,10:05:20,,,,10:05:10
event,10:05:30,E4,10:04:00,20,
event,10:05:40,E2,10:02:00,40,
watermark,10:07:30,,,,10:07:10
event,10:08:00,E5,10:04:50,10,
watermark,10:12:30,,,,10:12:10
```

Hợp đồng cần thực hiện:

1. Cửa sổ năm phút theo `event_at`, gồm đầu và loại cuối.
2. E3 ở đúng 10:05:00 nên thuộc cửa sổ bắt đầu 10:05.
3. Khử trùng theo mã sự kiện **trước khi tính tổng**.
4. Phát bản đầu khi watermark vượt cuối cửa sổ.
5. Giữ trạng thái thêm hai phút theo watermark, cập nhật ngay nếu còn nhận được sự kiện hợp lệ đến muộn.
6. Sau thời gian giữ, ghi riêng mọi **sự kiện mới** quá hạn.
7. Đầu ra là tổng tích lũy; thay thế theo khóa cửa sổ.
8. Chạy lại với thời gian giữ bằng 0 để so sánh.

Không dùng `received_at` làm timestamp nhóm doanh thu. Cột này cho biết lúc nào bộ kiểm thử trình bày sự kiện hoặc watermark. Nó không yêu cầu chương trình phải sleep đến giờ thật tương ứng.

Dòng watermark không phải giao dịch có amount bằng 0. Nó không tham gia sum, count doanh thu hoặc dedup event_id.

## 3. Tách các đồng hồ trước khi tính

| Đại lượng | Vai trò trong ca này |
|---|---|
| `event_at` | Chọn cửa sổ doanh thu |
| `received_at` | Quan sát thứ tự và thời điểm nhận giả lập |
| `watermark` | Điều khiển lần phát theo event time và thời điểm dọn state |
| Processing time thật của JVM | Tài nguyên/thực thi, không quyết định số doanh thu của bài |
| Checkpoint | Khôi phục tiến độ và state; không phải watermark |

Ví dụ, E4 xảy ra lúc 10:04 nhưng được nhận lúc 10:05:30. Nó vẫn thuộc cửa sổ 10:00–10:05, dù thời điểm nhận đã ở khoảng kế tiếp.

Watermark 10:05:10 được nhận lúc 10:05:20. Trong đồng hồ giả lập, lần phát do watermark đó được quan sát tại dòng 10:05:20. Không gọi 10:05:10 là giờ nhận kết quả; đó là mốc event-time progress.

Đây là ca có watermark được cung cấp trực tiếp. Không thay nó bằng công thức “max event time trừ độ trễ”:

```text
Trước watermark thứ nhất:
  event time lớn nhất từ giao dịch mới chỉ là 10:05:00.

Bộ kiểm thử vẫn phát:
  watermark = 10:05:10.
```

Nếu dùng `forBoundedOutOfOrderness(...)` thay các mốc này, đó là một thí nghiệm khác. Phải tính lại lần phát và dữ liệu quá hạn; không gắn kết quả mới với nguyên vẹn hợp đồng gốc.

## 4. Hai cửa sổ và hai sự kiện đến sau ranh giới

Ký hiệu:

```text
W0 = [10:00:00, 10:05:00)
W1 = [10:05:00, 10:10:00)
```

| Sự kiện duy nhất | Cửa sổ | Amount |
|---|---|---:|
| E1 | W0 | 30 |
| E2 | W0 | 40 |
| E3 | W1 | 50 |
| E4 | W0 | 20 |
| E5 | W0 | 10 |

E2 xuất hiện lần hai với cùng event time và amount. Đó là bản sao, không phải doanh thu mới 40.

Ba câu hỏi độc lập cần trả lời:

- Sự kiện thuộc cửa sổ nào?
- Khi nó tới, cửa sổ còn được giữ để nhận cập nhật không?
- Event_id này đã được nhìn thấy trước đó chưa?

Một event có timestamp cũ không tự là “quá hạn”. E4 và E5 đều thuộc W0, nhưng được nhận ở hai trạng thái khác nhau của cửa sổ.

Cửa sổ thời gian sự kiện của Flink có thể phát lại khi dữ liệu muộn còn được nhận; `allowedLateness` xác định vòng đời bổ sung và side output giữ dữ liệu bị loại. Xem [window và allowed lateness trong Flink](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/operators/windows/).

## 5. Trigger, thời gian giữ và tổng tích lũy

Với tumbling event-time window và `EventTimeTrigger`:

- Watermark đi qua mốc phát làm cửa sổ có dữ liệu phát bản tổng.
- Sự kiện được nhận muộn nhưng state còn tồn tại có thể làm phát cập nhật ngay.
- Phát kết quả không đồng nghĩa xóa accumulator.
- Dọn state là quyết định riêng gắn với thời gian giữ.

Mã trigger của nhánh phiên bản thể hiện trường hợp sự kiện đến khi watermark đã qua mốc phát sẽ `FIRE` ngay. Xem [EventTimeTrigger](https://github.com/apache/flink/blob/release-1.20/flink-streaming-java/src/main/java/org/apache/flink/streaming/api/windowing/triggers/EventTimeTrigger.java).

Cấu hình cốt lõi sẽ là:

```java
uniqueEvents
    .keyBy(e -> "ALL")
    .window(TumblingEventTimeWindows.of(Time.minutes(5)))
    .trigger(EventTimeTrigger.create())
    .allowedLateness(Time.minutes(2))
    .sideOutputLateData(ADJUSTMENTS)
    .aggregate(new SumAmount(), new DescribeRevenue());
```

`ALL` là khóa nghiệp vụ tổng doanh thu toàn luồng của đề. Nó phù hợp fixture nhỏ; dữ liệu thật có thể cần currency, tenant hoặc cửa hàng theo hợp đồng. Thêm khóa làm thay đổi grain và kết quả, không tự thêm vào bài.

Không bọc trigger bằng `PurgingTrigger` nếu muốn bản cập nhật 90 vẫn chứa E1/E2. Purge accumulator sau bản 70 có thể khiến lần cập nhật chỉ còn dữ liệu mới, khác tổng tích lũy của hợp đồng.

`allowedLateness(2 phút)` không trì hoãn bản đầu thêm hai phút. Nó cho phép giữ state sau lần phát đầu; nếu muốn chỉ một bản chốt cuối, cần chính sách phát khác và sẽ không còn cùng số lần phát trung gian.

## 6. Ranh giới nội bộ millisecond và hợp đồng “vượt cuối cửa sổ”

Ở Flink, `TimeWindow` dùng khoảng [start, end), với `maxTimestamp()` bằng `end - 1 ms`. Timer event time và cleanup nội bộ dùng các mốc này.

Với W0:

```text
start:           10:00:00.000
end exclusive:   10:05:00.000
maxTimestamp:    10:04:59.999
cleanup L=2m:    10:06:59.999
```

Khi watermark đã tới/vượt timer tương ứng, engine xử lý timer. Ranh giới này không đồng nhất từng millisecond với một mô tả nghiệp vụ “phải lớn hơn end” ở mọi giá trị biên.

**Fixture tránh điểm mơ hồ đó:** các watermark 10:05:10, 10:07:10 và 10:12:10 đều đã đi xa hơn ranh giới liên quan. Do đó kết quả của bài phù hợp hợp đồng mà không cần sửa trigger cho sai khác 1 ms.

Nếu bộ kiểm thử sau này thêm watermark đúng 10:05:00 hoặc một event đúng cleanup boundary, phải định nghĩa lại kỳ vọng ở độ chính xác millisecond và kiểm tra trigger thực tế. Không dùng kết luận từ fixture hiện tại để che khác biệt biên.

Bài không thêm custom trigger chỉ để tạo một định nghĩa biên khác không xuất hiện trong đầu vào. Nếu triển khai đòi `watermark > end` theo nghĩa nghiêm ngặt, cần trigger/timer được thiết kế cho chính điều kiện đó.

## 7. Deduplication phải sống độc lập với window cleanup

Nếu chỉ giữ danh sách event_id trong accumulator của W0 rồi xóa cùng state W0, bản sao E2 có thể bị quên khi chạy với thời gian giữ 0. E2 lặp được nhận sau watermark đầu; nếu không còn dấu đã thấy, nó có thể bị đưa nhầm vào danh sách điều chỉnh như một sự kiện mới.

Thiết kế của lab:

```mermaid
flowchart LR
    T[Trace có event và watermark] --> A[Gán event timestamp, phát watermark điều khiển]
    A --> F[Chỉ giữ record event]
    F --> D[Key theo event_id, khử trùng]
    D --> W[Cửa sổ 5 phút và tổng tích lũy]
    D --> U[Nhật ký bản sao]
    W --> R[Các bản thay thế theo khóa cửa sổ]
    W --> L[Side output sự kiện mới quá hạn]
```

Dedup nằm trước cửa sổ. Fixture hữu hạn giữ dấu cả E1–E5 trong suốt lần chạy, không đặt TTL. Vì vậy E2 bị bỏ ở cả chế độ L=2 phút và L=0.

Đây là lựa chọn giới hạn cho **năm event_id duy nhất của bài**, không phải chính sách giữ vô hạn cho một luồng sản xuất. Khi vận hành cần thời gian giữ dedup riêng, nguồn replay và quy tắc duplicate horizon. State TTL dùng processing time không tự mang cùng ngữ nghĩa với allowed lateness theo event time.

Cùng id nhưng amount hoặc event time khác được xem là xung đột trong lab và làm job báo lỗi, thay vì tùy ý giữ một bản. Đây là quy tắc triển khai bổ sung để tránh đếm sai; dữ liệu được cung cấp chỉ có bản sao E2 giống hệt.

## 8. Chuẩn bị chương trình Java cục bộ

Người học có thể tạo một project lab riêng, không trỏ tới topic hoặc sink sản xuất:

```text
revenue-window-lab/
  pom.xml
  src/main/java/lab/RevenueWindowLab.java
```

POM tối thiểu cho compile và chạy local từ IDE:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab</groupId>
  <artifactId>revenue-window-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <flink.version>1.20.6</flink.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.flink</groupId>
      <artifactId>flink-streaming-java</artifactId>
      <version>${flink.version}</version>
    </dependency>
    <dependency>
      <groupId>org.apache.flink</groupId>
      <artifactId>flink-clients</artifactId>
      <version>${flink.version}</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Các dependency không đặt `provided` vì ví dụ dùng local environment trong tiến trình của IDE. Đóng gói để submit lên cluster cần cấu hình artifact theo môi trường, không dùng POM lab như một deployment template hoàn chỉnh.

Ba khối Java ở các mục 9–11 nối theo thứ tự thành **một tệp** `RevenueWindowLab.java`. Hai khối đầu cố ý chưa đóng class ngoài; khối cuối mới có dấu đóng class.

Có thể compile bằng Maven trong project lab, rồi chạy main `lab.RevenueWindowLab` trong IDE với classpath dependency của project. Tham số chương trình `2` là giữ hai phút; `0` là không giữ thêm. Bài không cung cấp benchmark hoặc kết quả đã compile.

## 9. Khởi tạo graph và giữ nguyên trace đầu vào

Phần đầu tệp:

```java
package lab;

import java.io.Serializable;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import org.apache.flink.api.common.RuntimeExecutionMode;
import org.apache.flink.api.common.eventtime.SerializableTimestampAssigner;
import org.apache.flink.api.common.eventtime.WatermarkGenerator;
import org.apache.flink.api.common.eventtime.WatermarkGeneratorSupplier;
import org.apache.flink.api.common.eventtime.WatermarkOutput;
import org.apache.flink.api.common.eventtime.WatermarkStrategy;
import org.apache.flink.api.common.functions.AggregateFunction;
import org.apache.flink.api.common.functions.FlatMapFunction;
import org.apache.flink.api.common.state.ValueState;
import org.apache.flink.api.common.state.ValueStateDescriptor;
import org.apache.flink.api.common.typeinfo.TypeInformation;
import org.apache.flink.configuration.Configuration;
import org.apache.flink.streaming.api.datastream.SingleOutputStreamOperator;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;
import org.apache.flink.streaming.api.functions.KeyedProcessFunction;
import org.apache.flink.streaming.api.functions.windowing.ProcessWindowFunction;
import org.apache.flink.streaming.api.windowing.assigners.TumblingEventTimeWindows;
import org.apache.flink.streaming.api.windowing.time.Time;
import org.apache.flink.streaming.api.windowing.triggers.EventTimeTrigger;
import org.apache.flink.streaming.api.windowing.windows.TimeWindow;
import org.apache.flink.util.Collector;
import org.apache.flink.util.OutputTag;

public class RevenueWindowLab {
    static final String DAY = "2025-01-01";
    static final String BUSINESS_KEY = "ALL";

    static final OutputTag<Event> DUPLICATES =
        new OutputTag<Event>("duplicates") {};

    static final OutputTag<Event> ADJUSTMENTS =
        new OutputTag<Event>("adjustments") {};

    static long millis(String hhmmss) {
        return Instant.parse(DAY + "T" + hhmmss + "Z")
            .toEpochMilli();
    }

    static String instant(long value) {
        return Instant.ofEpochMilli(value).toString();
    }

    public static void main(String[] args) throws Exception {
        long latenessMinutes =
            args.length == 0 ? 2L : Long.parseLong(args[0]);

        if (latenessMinutes != 0L && latenessMinutes != 2L) {
            throw new IllegalArgumentException(
                "Lab này chỉ so sánh allowed lateness 0 và 2 phút"
            );
        }

        StreamExecutionEnvironment env =
            StreamExecutionEnvironment.getExecutionEnvironment();

        // Tập hữu hạn nhưng yêu cầu streaming semantics.
        env.setRuntimeMode(RuntimeExecutionMode.STREAMING);
        env.setParallelism(1);
        env.getConfig().setAutoWatermarkInterval(0L);

        SingleOutputStreamOperator<TraceRow> timed =
            env.fromCollection(
                    fixture(),
                    TypeInformation.of(TraceRow.class)
                )
                .name("fixture-in-received-order")
                .assignTimestampsAndWatermarks(
                    new FixtureWatermarks()
                )
                .name("explicit-fixture-watermarks")
                .uid("fixture-watermarks-v1");

        SingleOutputStreamOperator<Event> events =
            timed.flatMap(new KeepEvents())
                .name("exclude-watermark-control-rows")
                .uid("events-only-v1");

        SingleOutputStreamOperator<Event> unique =
            events.keyBy(e -> e.eventId)
                .process(new Deduplicate())
                .name("deduplicate-before-window")
                .uid("deduplicate-v1");

        SingleOutputStreamOperator<Revenue> revenue =
            unique.keyBy(e -> BUSINESS_KEY)
                .window(
                    TumblingEventTimeWindows.of(Time.minutes(5))
                )
                .trigger(EventTimeTrigger.create())
                .allowedLateness(
                    Time.minutes(latenessMinutes)
                )
                .sideOutputLateData(ADJUSTMENTS)
                .aggregate(
                    new SumAmount(),
                    new DescribeRevenue()
                )
                .name("five-minute-event-time-revenue")
                .uid("revenue-window-v1");

        revenue.print("REPLACEMENT");
        unique.getSideOutput(DUPLICATES).print("DUPLICATE");
        revenue.getSideOutput(ADJUSTMENTS).print("ADJUSTMENT");

        env.execute(
            "cua-so-doanh-thu-lateness-" + latenessMinutes
        );
    }

    static List<TraceRow> fixture() {
        String[] lines = {
            "event,10:01:00,E1,10:00:20,30,",
            "event,10:03:00,E2,10:02:00,40,",
            "event,10:05:10,E3,10:05:00,50,",
            "watermark,10:05:20,,,,10:05:10",
            "event,10:05:30,E4,10:04:00,20,",
            "event,10:05:40,E2,10:02:00,40,",
            "watermark,10:07:30,,,,10:07:10",
            "event,10:08:00,E5,10:04:50,10,",
            "watermark,10:12:30,,,,10:12:10"
        };

        List<TraceRow> result = new ArrayList<>();
        long previousReceived = Long.MIN_VALUE;

        for (String line : lines) {
            // Chỉ parser cho fixture này: không có field CSV chứa dấu phẩy.
            String[] f = line.split(",", -1);
            if (f.length != 6) {
                throw new IllegalArgumentException(line);
            }

            TraceRow row = new TraceRow();
            row.kind = f[0];
            row.receivedAt = millis(f[1]);

            if (row.receivedAt < previousReceived) {
                throw new IllegalArgumentException(
                    "Trace không theo thứ tự received_at"
                );
            }
            previousReceived = row.receivedAt;

            if ("event".equals(row.kind)) {
                row.eventId = f[2];
                row.eventAt = millis(f[3]);
                row.amount = Long.parseLong(f[4]);
            } else if ("watermark".equals(row.kind)) {
                row.watermark = millis(f[5]);
            } else {
                throw new IllegalArgumentException(row.kind);
            }
            result.add(row);
        }
        return result;
    }

    public static class TraceRow implements Serializable {
        public String kind;
        public long receivedAt;
        public String eventId;
        public long eventAt;
        public long amount;
        public long watermark;

        public TraceRow() {}
    }

    public static class Event implements Serializable {
        public String eventId;
        public long eventAt;
        public long receivedAt;
        public long amount;

        public Event() {}

        public Event(TraceRow row) {
            this.eventId = row.eventId;
            this.eventAt = row.eventAt;
            this.receivedAt = row.receivedAt;
            this.amount = row.amount;
        }

        @Override
        public String toString() {
            return eventId
                + ",eventAt=" + instant(eventAt)
                + ",receivedAt=" + instant(receivedAt)
                + ",amount=" + amount;
        }
    }
```

Các lựa chọn có chủ ý:

- Parallelism 1 giữ một chuỗi đầu vào để khảo sát hợp đồng đã hợp nhất.
- Chạy streaming mode dù source hữu hạn để timer/watermark của cửa sổ được áp dụng.
- Không tạo generator định kỳ từ đồng hồ thật.
- Không đổi số liệu và thứ tự của trace.
- Console là sink quan sát, chưa là hệ thống báo cáo bền vững.
- UID được đặt cho các toán tử quan trọng nhưng ví dụ chưa cấu hình checkpoint/recovery production.

`Time` được dùng theo API của phiên bản 1.20 đã cố định. Khi chuyển sang dòng Flink khác, đối chiếu API; không trộn code của nhiều phiên bản vào cùng project.

## 10. Phát watermark từ control record rồi bỏ control khỏi dữ liệu

Nối tiếp trong cùng class:

```java
    public static class FixtureWatermarks
            implements WatermarkStrategy<TraceRow> {

        @Override
        public SerializableTimestampAssigner<TraceRow>
                createTimestampAssigner(
                    org.apache.flink.api.common.eventtime
                        .TimestampAssignerSupplier.Context context
                ) {
            return (row, previousTimestamp) ->
                "event".equals(row.kind)
                    ? row.eventAt
                    : row.receivedAt;
        }

        @Override
        public WatermarkGenerator<TraceRow>
                createWatermarkGenerator(
                    WatermarkGeneratorSupplier.Context context
                ) {
            return new WatermarkGenerator<TraceRow>() {
                private long last = Long.MIN_VALUE;

                @Override
                public void onEvent(
                        TraceRow row,
                        long eventTimestamp,
                        WatermarkOutput output) {

                    if (!"watermark".equals(row.kind)) {
                        return;
                    }

                    if (row.watermark < last) {
                        throw new IllegalArgumentException(
                            "Watermark không được lùi"
                        );
                    }

                    last = row.watermark;
                    output.emitWatermark(
                        new org.apache.flink.api.common.eventtime
                            .Watermark(last)
                    );
                }

                @Override
                public void onPeriodicEmit(
                        WatermarkOutput output) {
                    // Không sinh thêm tiến độ từ processing time.
                }
            };
        }
    }

    public static class KeepEvents
            implements FlatMapFunction<TraceRow, Event> {
        @Override
        public void flatMap(
                TraceRow row, Collector<Event> out) {
            if ("event".equals(row.kind)) {
                out.collect(new Event(row));
            }
        }
    }
```

`assignTimestampsAndWatermarks` xử lý trace theo thứ tự đã cho. Control record đi tới bước loại control, còn watermark được generator phát là **tín hiệu hệ thống** đi tiếp qua graph.

Không lọc control trước generator, vì khi đó ba mốc watermark biến mất. Không dùng `receivedAt` của event để thay `eventAt` trong timestamp assigner.

Timestamp tạm của control record không làm nó thành giao dịch; record đó bị bỏ và generator chỉ phát giá trị ở cột watermark. Không có generator lấy max timestamp của control để tự suy ra watermark.

Source hữu hạn có thể phát watermark kết thúc khi hoàn tất. Ở fixture này, watermark cuối 10:12:10 đã đủ phát W1 và hết thời gian giữ của W1, nên tín hiệu kết thúc không tạo một kết quả nghiệp vụ còn thiếu. Tuy nhiên, khi đo **lần phát**, phải dùng ba mốc điều khiển đã cho, không dùng riêng kết quả cuối sau end-of-input.

Ở môi trường có nhiều input partition, watermark của operator thường chịu sự phối hợp từ các nhánh, cùng chính sách idle/alignment. Bài không tái tạo các nhánh đó; cột watermark đã là tiến độ toàn luồng theo đề. Xem [cách Flink sinh và phối hợp watermark](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/event-time/generating_watermarks/).

## 11. Khử trùng, tổng hợp và đánh số bản cập nhật

Phần cuối của cùng tệp Java:

```java
    public static class Deduplicate
            extends KeyedProcessFunction<String, Event, Event> {

        private transient ValueState<String> seenFingerprint;

        @Override
        public void open(Configuration parameters) {
            seenFingerprint = getRuntimeContext().getState(
                new ValueStateDescriptor<>(
                    "seen-event-fingerprint",
                    String.class
                )
            );
        }

        @Override
        public void processElement(
                Event event,
                Context context,
                Collector<Event> out) throws Exception {

            String fingerprint =
                event.eventAt + ":" + event.amount;

            String previous = seenFingerprint.value();

            if (previous != null) {
                if (!previous.equals(fingerprint)) {
                    throw new IllegalStateException(
                        "Payload xung đột cho event_id="
                            + event.eventId
                    );
                }
                context.output(DUPLICATES, event);
                return;
            }

            seenFingerprint.update(fingerprint);
            out.collect(event);
        }
    }

    public static class SumAmount
            implements AggregateFunction<Event, Long, Long> {

        @Override
        public Long createAccumulator() {
            return 0L;
        }

        @Override
        public Long add(Event event, Long accumulator) {
            return Math.addExact(accumulator, event.amount);
        }

        @Override
        public Long getResult(Long accumulator) {
            return accumulator;
        }

        @Override
        public Long merge(Long left, Long right) {
            return Math.addExact(left, right);
        }
    }

    public static class DescribeRevenue
            extends ProcessWindowFunction<
                Long, Revenue, String, TimeWindow> {

        private static final ValueStateDescriptor<Long> REVISION =
            new ValueStateDescriptor<>(
                "emission-revision",
                Long.class
            );

        @Override
        public void process(
                String key,
                Context context,
                Iterable<Long> sums,
                Collector<Revenue> out) throws Exception {

            ValueState<Long> state =
                context.windowState().getState(REVISION);

            Long previous = state.value();
            long revision = previous == null
                ? 1L
                : Math.addExact(previous, 1L);

            state.update(revision);

            Revenue result = new Revenue();
            result.businessKey = key;
            result.windowStart = context.window().getStart();
            result.windowEnd = context.window().getEnd();
            result.amount = sums.iterator().next();
            result.revision = revision;
            result.observedWatermark =
                context.currentWatermark();

            out.collect(result);
        }

        @Override
        public void clear(Context context) throws Exception {
            context.windowState().getState(REVISION).clear();
        }
    }

    public static class Revenue implements Serializable {
        public String businessKey;
        public long windowStart;
        public long windowEnd;
        public long amount;
        public long revision;
        public long observedWatermark;

        public Revenue() {}

        @Override
        public String toString() {
            return "key=" + businessKey
                + "|" + instant(windowStart)
                + "|" + instant(windowEnd)
                + ",amount=" + amount
                + ",revision=" + revision
                + ",watermark=" + instant(observedWatermark);
        }
    }
}
```

Các phần quan trọng của triển khai:

- `keyBy(eventId)` làm mỗi event_id có dấu đã thấy riêng.
- Fingerprint bỏ `received_at`, vì bản sao đến ở thời điểm khác vẫn phải được nhận diện.
- `SumAmount.add` chỉ nhận sự kiện sau dedup, nên không cộng E2 lần hai.
- `AggregateFunction` giữ tổng nhỏ thay vì giữ mọi sự kiện trong cửa sổ.
- `ProcessWindowFunction` thêm khóa cửa sổ, revision và watermark quan sát.
- `clear` bỏ state revision của cửa sổ khi vòng đời cửa sổ kết thúc.
- State dedup được giữ riêng và không bị xóa bởi cleanup cửa sổ.

Flink quản lý keyed state theo khóa; lựa chọn TTL và giới hạn giữ cần được thiết kế riêng. Xem [tài liệu keyed state và TTL](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/fault-tolerance/state/).

Revision chỉ tăng khi **phát kết quả**, không tăng với mọi event đến. Ở fixture, W0 có revision 1 cho 70 và revision 2 cho 90 khi L=2. Không có revision mới chỉ vì window state được dọn.

Chương trình chỉ in console để quan sát ba nhánh. Nó chưa ghi báo cáo bền vững, checkpoint nguồn hay transaction ở sink; phần ghi có thể phát lại an toàn được thiết kế ở mục sau.

## 12. Cấu hình nào đang thực hiện hợp đồng?

| Điều khoản của tình huống | Thành phần triển khai |
|---|---|
| Cùng ngày UTC | Hàm chuyển HH:mm:ss sang Instant trên ngày mốc |
| Thứ tự nhận | Fixture một chuỗi, parallelism 1, streaming mode |
| Timestamp sự kiện | Timestamp assigner lấy `eventAt` |
| Watermark toàn luồng | Generator nhận đúng control record |
| Cửa sổ [start,end) năm phút | TumblingEventTimeWindows |
| Dedup trước sum | Deduplicate keyed theo event_id |
| Phát bản đầu | EventTimeTrigger, không early trigger |
| Phát ngay khi late event còn hợp lệ | EventTimeTrigger trên accumulator còn giữ |
| Giữ thêm hai phút | allowedLateness(Time.minutes(2)) |
| Sự kiện mới quá hạn | ADJUSTMENTS side output sau dedup |
| Bản sao | DUPLICATES side output |
| Tổng tích lũy | Accumulator sum không bị purge sau lần phát |
| Thay kết quả theo khóa | Revenue có business key, start, end và revision |

`print("ADJUSTMENT")` chỉ là **nơi quan sát sự kiện bị loại trong lab**. Để vận hành, nối side output sang sink điều chỉnh bền vững với event_id, window key, policy version và lý do. Bỏ dòng `getSideOutput` hoặc không gắn sink có thể khiến nhánh điều chỉnh không được lưu theo yêu cầu sản phẩm.

Không có early firing trước watermark trong cấu hình này. Vì vậy trước mốc 10:05:10, tổng W0 có thể đang là 70 trong state nhưng chưa có bản kết quả được phát ra.

Không có lần phát “final 90” riêng khi cleanup W0. Số 90 đã được phát lúc E4 tới. Timer cleanup bỏ state, không tự thêm một dòng báo cáo giống hệt trong cấu hình mặc định đang dùng.

Nếu đổi trigger, purge, mode tổng hoặc dedup retention, cần tính lại kỳ vọng. Tên window assigner giống nhau không đủ để suy ra cùng số lần phát.

## 13. Tự đối chiếu lần chạy giữ hai phút

Chạy main với tham số chương trình `2`. Không chỉnh dữ liệu và không sleep theo `received_at`.

Diễn tiến cần dùng để kiểm tra:

| Dòng nhận | W0 | W1 | Đầu ra nghiệp vụ tại bước đó |
|---|---|---|---|
| E1, E2 | Tổng đang giữ 70 | Chưa có | Chưa phát |
| E3 lúc event_at 10:05 | 70 | Tổng đang giữ 50 | Chưa phát |
| Watermark 10:05:10 | Phát 70, vẫn giữ | Chưa đến mốc phát | Thay W0 bằng 70 |
| E4 | Cộng 20 thành 90 | 50 | Thay W0 bằng 90 |
| E2 lặp | Không đổi | Không đổi | Ghi duplicate, không phát doanh thu |
| Watermark 10:07:10 | Hết thời gian giữ, bỏ window state | Vẫn giữ 50 | Không có bản doanh thu mới |
| E5 | Không tạo lại W0 | Không đổi | Ghi E5 vào điều chỉnh |
| Watermark 10:12:10 | Không có state W0 | Phát 50 và hết vòng đời | Thay W1 bằng 50 |

Các record doanh thu có nội dung tương đương:

```text
W0, amount=70, revision=1, watermark=10:05:10
W0, amount=90, revision=2, watermark=10:05:10
W1, amount=50, revision=1, watermark=10:12:10
```

Các timestamp trong console là ISO UTC đầy đủ; ví dụ trên rút gọn để đọc. Nhánh duplicate phải có E2 lần nhận 10:05:40; nhánh adjustment có E5.

Không dựa vào thứ tự xen kẽ của ba sink console để suy ra một thứ tự transaction toàn cục. Suy luận từ trace, watermark và khóa của record; các nhánh sink là các thành phần thực thi riêng.

Bảng cuối sau phép thay thế:

| Khóa cửa sổ | Bản cuối | Số lần phát doanh thu |
|---|---:|---:|
| W0 | 90 | 2 |
| W1 | 50 | 1 |
| Tổng bản cuối | 140 | 3 lần phát cho cả luồng |

**Không cộng 70 + 90 + 50 thành 210.** Ba dòng trên là các phiên bản tổng, không phải ba khoản giao dịch. Bảng phục vụ người đọc giữ 90 cho W0 và 50 cho W1.

## 14. Đo ảnh hưởng của watermark tới lần phát đầu

Dùng đồng hồ giả lập của trace để tính độ trễ quan sát:

| Cửa sổ | End | Watermark gây phát | received_at của control | Chậm sau end theo đồng hồ giả lập |
|---|---|---|---|---|
| W0 | 10:05:00 | 10:05:10 | 10:05:20 | 20 giây |
| W1 | 10:10:00 | 10:12:10 | 10:12:30 | 2 phút 30 giây |

Hai loại chênh khác nhau:

```text
W0:
  watermark - window_end = 10 giây event-time progress
  received_at - window_end = 20 giây theo đồng hồ nhận giả lập

W1:
  watermark - window_end = 2 phút 10 giây
  received_at - window_end = 2 phút 30 giây
```

Các số này là phép tính từ đề. Chúng không đo latency CPU, mạng, checkpoint hay sink thật của Flink.

Giữ thêm hai phút không đổi hai lần phát đầu trên trace này. Nó làm thay đổi khả năng nhận E4 sau lần phát W0:

- Phát đầu W0 vẫn là 70 tại control 10:05:20.
- Bản thay thế 90 được tạo khi nhận E4 ở 10:05:30.
- Đến control 10:07:30, watermark 10:07:10 đã qua hạn giữ W0.
- E5 tới lúc 10:08:00 không còn được sửa W0.

Nếu bộ kiểm thử không phát watermark cuối, W1 không có lý do phát theo event-time chỉ vì máy đã chạy qua 10:10. Nếu một bounded source kết thúc và phát terminal watermark thì có thể chốt W1 tại kết thúc; điều đó phải được ghi nhận là tín hiệu kết thúc, không phải bằng chứng watermark gốc đã tới.

## 15. Chạy lại với thời gian giữ bằng không

Chạy cùng chương trình trong một lần thực thi độc lập với tham số `0`. Dedup vẫn giữ dấu cả lần chạy; không đổi trigger hoặc cửa sổ.

| Bước | Kết quả với L=0 |
|---|---|
| Watermark 10:05:10 | W0 phát 70 rồi kết thúc vòng đời |
| E4 lúc 10:05:30 | E4 là sự kiện mới quá hạn, vào điều chỉnh |
| E2 lặp lúc 10:05:40 | Vào duplicate, không phải điều chỉnh mới |
| Watermark 10:07:10 | Không có W0 để cập nhật |
| E5 lúc 10:08:00 | E5 là sự kiện mới quá hạn, vào điều chỉnh |
| Watermark 10:12:10 | W1 phát 50 |

Bảng cuối:

| Khóa cửa sổ | Bản cuối | Số lần phát |
|---|---:|---:|
| W0 | 70 | 1 |
| W1 | 50 | 1 |
| Tổng bản cuối | 120 | 2 lần phát |

Danh sách điều chỉnh gồm E4=20 và E5=10, tổng 30. E2 lặp không đóng góp thêm 40 ở bất kỳ bảng doanh thu hay điều chỉnh mới nào.

Nếu kết quả L=0 có adjustment E2, kiểm tra dấu dedup có bị xóa cùng window state không. Nếu kết quả có W0=90, kiểm tra L thực tế có bằng 0 và E4 có tới sau watermark đầu không.

Nếu chỉ đếm số event trong side output mà không nhìn event_id, có thể bỏ sót lỗi phân loại duplicate thành adjustment. Đối chiếu theo khóa sự kiện là cần thiết cho ca này.

## 16. Chạy bù từ toàn bộ sự kiện duy nhất

Replay/backfill theo đề không dùng chính sách loại muộn của lần chạy streaming. Nó đọc toàn bộ sự kiện thô, khử trùng theo event_id, rồi nhóm theo event time.

| Cửa sổ | Sự kiện duy nhất | Tổng chạy bù |
|---|---|---:|
| W0 | E1, E2, E4, E5 | 30 + 40 + 20 + 10 = 100 |
| W1 | E3 | 50 |
| Cả hai | Năm event_id | 150 |

Các phép đối chiếu:

```text
Giữ hai phút:
  Bản cuối streaming 140
  + sự kiện mới quá hạn E5 10
  = chạy bù 150

Giữ không phút:
  Bản cuối streaming 120
  + sự kiện mới quá hạn E4 20 và E5 10
  = chạy bù 150
```

Raw trace có sáu dòng event vì E2 xuất hiện hai lần, tổng raw amount là 190. Chênh raw 190 và unique 150 là 40 của E2 lặp; không coi 40 đó là doanh thu bị watermark làm mất.

Một bản đối soát còn có thể lưu:

| Chính sách | Tổng stream | Điều chỉnh mới | Duplicate amount chỉ để audit | Tổng raw |
|---|---:|---:|---:|---:|
| L=2 phút | 140 | 10 | 40 | 190 |
| L=0 | 120 | 30 | 40 | 190 |

Đây là đồng nhất thức của fixture, không phải công thức cộng mọi metric framework. Metric ở vị trí sau aggregate có thể đếm state row hoặc output revision, không phải số event nguồn.

Chạy bù nên ghi thành phiên bản kết quả mới hoặc thay thế cùng khóa bằng một revision/epoch có quản lý. Không append tổng 100 bên cạnh 90 rồi cộng thành 190 cho W0.

## 17. Đầu ra cần được thay thế theo khóa, không cộng theo lần phát

Khóa phục vụ báo cáo của ca này là:

```text
(report_epoch, business_key, window_start, window_end)
```

Trong một epoch, mỗi bản phát có thêm revision tăng theo cửa sổ. Ví dụ:

| Epoch | Cửa sổ | Revision | Amount | Hành động ở bảng phục vụ |
|---|---|---:|---:|---|
| live-L2 | W0 | 1 | 70 | Tạo hoặc thay bản đầu |
| live-L2 | W0 | 2 | 90 | Thay 70 bằng 90 |
| live-L2 | W1 | 1 | 50 | Tạo W1 |
| backfill-v1 | W0 | 1 | 100 | Thuộc sản phẩm chạy bù riêng |
| backfill-v1 | W1 | 1 | 50 | Thuộc sản phẩm chạy bù riêng |

Chính sách đích nên kiểm tra:

```text
Cùng epoch + cùng window key:
  incoming revision > stored revision:
      thay amount và metadata bằng incoming

  incoming revision == stored revision:
      nếu nội dung giống nhau: no-op
      nếu nội dung khác nhau: báo xung đột

  incoming revision < stored revision:
      không để bản cũ làm lùi kết quả
```

Cần thao tác so revision và thay dữ liệu nguyên tử tại đích. Một đoạn client “đọc revision → tự so → ghi” không có kiểm soát cạnh tranh có thể bị hai writer xen kẽ.

Không dùng wall-clock hiện tại làm revision vì retry có thể tạo phiên bản mới dù cùng nội dung logic. Revision trong code là keyed window state; khi dùng checkpoint/recovery phù hợp, nó là một phần của trạng thái cần được quản lý cùng query.

Nếu reset toàn bộ state và replay từ đầu, revision có thể bắt đầu lại. Tạo epoch mới, ghi sản phẩm riêng và công bố rõ epoch đang hoạt động. Không cho một lượt replay cũ với revision 1 ghi đè ngẫu nhiên một bản live revision 2.

“Last writer wins” theo thứ tự request đến không đủ khi có retry hoặc reorder. Một request revision 1 chậm có thể đến sau revision 2; đích cần so phiên bản chứ không chỉ nhận request cuối.

Mã `print` của lab chưa cung cấp các bảo đảm này. Muốn gọi là phát lại an toàn cần chọn connector/sink, cơ chế transaction/idempotency, checkpoint và ranh giới công bố được hệ thống thực tế hỗ trợ.

## 18. Lưu danh sách điều chỉnh và bản sao riêng biệt

Đầu ra adjustment tối thiểu nên chứa:

| Trường | Giá trị/ý nghĩa của ca này |
|---|---|
| event_id | E5 với L=2; E4 và E5 với L=0 |
| event_at | Giữ nguyên timestamp nghiệp vụ |
| received_at | Mốc nhận trong trace |
| amount | 10, hoặc 20 và 10 |
| window_start, window_end | W0 |
| policy_version | Quy tắc cửa sổ và thời gian giữ |
| reason | Sự kiện mới tới sau vòng đời cửa sổ |
| source_locator | Vị trí nguồn đủ để replay/audit |
| report_epoch | Bản live đang cần điều chỉnh |

`sideOutputLateData` trả lại event của kiểu đầu vào window. Code giữ cả `eventAt` và `receivedAt`, nên có thể thêm window key và policy ở nhánh sink.

Side output không tự bổ sung toàn bộ lý do/epoch hoặc chọn storage bền vững. Người triển khai cần ánh xạ record sang schema điều chỉnh trước khi ghi.

Bản sao E2 nên có một nhật ký khác hoặc ít nhất reason khác. Không dùng cùng danh sách “cần cộng thêm” cho duplicate và sự kiện mới quá hạn.

Khóa chống trùng khi ghi adjustment có thể dựa trên `(policy_epoch, event_id, reason)` nếu event_id là duy nhất theo hợp đồng. Retry task hoặc replay source không được tạo nhiều khoản điều chỉnh cho cùng E5.

Với một event_id cũ nhưng payload mới, không tự coi là duplicate giống hệt hoặc tự cộng phần chênh. Cần quy tắc version/chỉnh sửa nghiệp vụ; code lab chủ động báo xung đột.

Nếu muốn giữ watermark tại lúc bị loại, cần enrich bằng metric/context thích hợp hoặc nhật ký trace. Trường event_at không phải watermark hiện hành, và `received_at` cũng không tự là event-time progress.

## 19. Chi phí giữ state: điều gì tăng khi cho phép muộn?

Trong code, có các nhóm state khác nhau:

| Nhóm state | Phạm vi | Chính sách của lab |
|---|---|---|
| Dấu dedup | Mỗi event_id | Giữ hết lần chạy hữu hạn |
| Tổng doanh thu | Mỗi business key và window | Theo window end cộng allowed lateness |
| Revision | Mỗi cửa sổ | Dọn cùng vòng đời cửa sổ |
| Sink/version | Bảng phục vụ và ledger đích | Chưa triển khai trong console lab |

L=2 giữ tổng và revision W0 sau lần phát 70, nên E4 có thể sửa thành 90. L=0 bỏ window state sớm hơn nên cần ghi E4 sang adjustment.

Đoạn giữa control đầu và control thứ hai cho thấy sự khác biệt: sau watermark đầu, W0 vẫn tồn tại ở L=2 nhưng không còn ở L=0. W1 vẫn được giữ ở cả hai vì chưa tới mốc phát.

Thời điểm quan sát cleanup W0 trong trace là `received_at=10:07:30`. Nó không chứng minh Flink thực sự tốn hai phút CPU hoặc state phải ở RAM đúng 130 giây thật; chương trình lab xử lý nhanh theo trace.

Một ước lượng cho nguồn đều:

```text
Số cửa sổ giữ trên mỗi khóa
phụ thuộc độ dài cửa sổ, allowed lateness
và tiến độ watermark.

Byte state còn phụ thuộc
số khóa, accumulator, dedup horizon,
serializer, backend và checkpoint.
```

Tăng allowed lateness không chỉ thêm vài byte cấu hình. Với nhiều business key và cửa sổ, nó có thể tăng số nhóm còn sống, chi phí checkpoint và dữ liệu cần phục hồi.

Trong fixture chỉ có một khóa ALL và hai cửa sổ; không suy từ đó ra chi phí sản xuất. Khóa ALL tập trung toàn bộ tổng vào một subtask theo thiết kế. Muốn mở rộng tổng toàn cục cần chiến lược phân tầng và vẫn giữ đúng grain; đó là một thuật toán khác.

Giữ dedup vô hạn là giới hạn rõ nhất của code lab. Khi chọn TTL cho sản xuất, phải kiểm tra bản sao có thể đến sau window cleanup hay không. Cắt dấu E2 quá sớm có thể làm tăng cả output điều chỉnh sai, dù sum của cửa sổ cũ không đổi.

## 20. Đối chiếu có điều kiện với Beam

Bài này triển khai Flink. Để so cùng ca trên Beam, cần dựng một thí nghiệm riêng có:

- Timestamp từ event_at.
- Watermark điều khiển đúng thứ tự của trace, chẳng hạn bằng TestStream.
- Dedup theo event_id đủ lâu, trước tổng và trước việc loại bản ghi ở cửa sổ báo cáo.
- Cửa sổ cố định năm phút.
- Một lần phát theo watermark, late firing theo mỗi sự kiện mới được nhận.
- Tổng pane tích lũy và allowed lateness hai phút.
- Đích thay thế theo window key.

Một cấu hình Java Beam tham khảo, **không ghép vào project Flink ở trên**:

```java
// uniqueAmounts đã được khử trùng và gán event timestamp.
// Key của mỗi KV là "ALL".
// Các class này thuộc Beam SDK và org.joda.time.Duration.

uniqueAmounts
    .apply(
        Window.<KV<String, Long>>into(
            FixedWindows.of(Duration.standardMinutes(5))
        )
        .triggering(
            AfterWatermark.pastEndOfWindow()
                .withLateFirings(
                    AfterPane.elementCountAtLeast(1)
                )
        )
        .withAllowedLateness(
            Duration.standardMinutes(2),
            Window.ClosingBehavior.FIRE_IF_NON_EMPTY
        )
        .accumulatingFiredPanes()
    )
    .apply(Sum.longsPerKey());
```

AfterWatermark có cấu hình late firing; accumulation mode quyết định pane tiếp theo chứa tổng tích lũy hay chỉ phần mới. Xem [AfterWatermark](https://beam.apache.org/releases/javadoc/current/org/apache/beam/sdk/transforms/windowing/AfterWatermark.html) và [API Window](https://beam.apache.org/releases/javadoc/current/org/apache/beam/sdk/transforms/windowing/Window.html).

Với TestStream, đưa E1/E2/E3, advance watermark 10:05:10, rồi E4/E2 lặp, advance 10:07:10, E5, advance 10:12:10. Các bước cần được runner hỗ trợ xử lý theo tiến độ kiểm thử; không dùng Create trên một tập hữu hạn rồi suy ra cùng lịch phát. Xem [TestStream](https://beam.apache.org/releases/javadoc/current/org/apache/beam/sdk/testing/TestStream.html).

Beam window/combine trong cấu hình tham khảo không tự cung cấp side output mọi record đã bị cơ chế cửa sổ loại. Theo hợp đồng bài tập, giữ **nhật ký đầu vào đầy đủ** rồi đối chiếu các sự kiện duy nhất với chính sách nhận muộn để xác định E5, hoặc E4/E5 khi giữ 0. Nếu xây một toán tử tùy chỉnh để route muộn, phải kiểm chứng nó có cùng ranh giới watermark và vòng đời state.

Không thêm early firing hoặc bật phát pane cuối rỗng rồi vẫn đếm số lần phát theo bảng Flink. Beam runner, pane và closing behavior cần được ghi trong biên bản; bảng ba lần phát ở L=2 nói về các bản tổng **không rỗng** theo cấu hình không phát đầu sớm, late một record và không phát lại pane rỗng cuối.

Dedup chỉ trong fixed window có lifetime bằng 0 có thể quên E2 giống vấn đề Flink đã nêu. Giữ dấu khử trùng ở phạm vi phù hợp hoặc kiểm chứng qua raw input, không gán toàn bộ trách nhiệm cho allowed lateness.

## 21. Đối chiếu có điều kiện với Spark

Spark Structured Streaming không nhận cột watermark điều khiển này như một API advance-watermark của DataFrame. `withWatermark` dùng tiến độ event time do engine theo dõi; nó cũng không tương đương cặp “main firing + giữ thêm allowed lateness” của Flink.

Trong Spark:

- Append cho aggregate cửa sổ thường chờ kết quả hoàn tất theo watermark.
- Update có thể phát các giá trị aggregate thay đổi theo micro-batch.
- Số batch và record trong batch ảnh hưởng số bản cập nhật quan sát.
- Không có một cấu hình `withWatermark("event_at", "2 minutes")` tự tạo đúng lịch phát và cleanup của trace này.
- Không có side output late-event chung của window aggregate giống Flink; dùng raw input để đối chiếu nếu không triển khai cơ chế tùy chỉnh.

Xem [hướng dẫn watermark và output mode của Spark 3.5.10](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html#handling-late-data-and-watermarking).

Vì thế phải ghi rõ hai mức so sánh:

| Mức | Câu hỏi |
|---|---|
| Hợp đồng nghiệp vụ | Với cùng trace và quy tắc giữ, bản cuối theo cửa sổ phải là gì? |
| Cấu hình native | Engine thực sự hỗ trợ trigger, watermark và late route nào? |

Muốn Spark tái hiện chính xác các dòng watermark và hai giai đoạn của ca này, cần một bộ điều khiển/state machine hoặc adapter tùy chỉnh có kiểm thử, xử lý dòng control như tiến độ hợp đồng và ghi các bản thay thế. Không trình bày kết quả adapter như mặc định của `groupBy(window(...))`.

Một lựa chọn khác là dùng Spark batch để chạy bù từ tập sự kiện duy nhất. Khi đó kết quả là W0=100, W1=50, tổng 150, nhưng không có lịch phát streaming 70→90 do watermark. Đây là phép đối soát lịch sử, không phải cùng cơ chế thực thi.

Không so số lần phát của Flink với số dòng output Spark mà không cố định micro-batch và output contract. Cùng kết quả cuối chưa có nghĩa cùng chi phí state, cùng freshness hoặc cùng số request sink.

## 22. Bảng so sánh bản cuối theo cửa sổ

Các giá trị sau là **chuẩn đối chiếu của tình huống**, không phải báo cáo đã chạy ba engine:

| Chế độ | Flink trong bài | Beam khi cấu hình đúng hợp đồng | Spark khi adapter thực hiện đúng hợp đồng |
|---|---|---|---|
| Giữ 2 phút: W0 | 90 | 90 | 90 |
| Giữ 2 phút: W1 | 50 | 50 | 50 |
| Tổng live L=2 | 140 | 140 | 140 |
| Sự kiện cần điều chỉnh L=2 | E5 | E5, đối chiếu raw nếu cần | E5, đối chiếu raw nếu cần |
| Giữ 0: W0 | 70 | 70 | 70 |
| Giữ 0: W1 | 50 | 50 | 50 |
| Tổng live L=0 | 120 | 120 | 120 |
| Sự kiện cần điều chỉnh L=0 | E4, E5 | E4, E5, đối chiếu raw | E4, E5, đối chiếu raw |
| Chạy bù unique toàn lịch sử | 100 và 50 | 100 và 50 | 100 và 50 |

Cột Spark có điều kiện adapter rõ ràng; không phải lời hứa rằng native Spark watermark sẽ cho các con số đó với bất kỳ cách chia batch nào.

Ghi riêng số lần phát:

| Triển khai/điều kiện | L=2 | L=0 |
|---|---|---|
| Flink code của bài | W0 hai bản, W1 một bản | Mỗi cửa sổ một bản |
| Beam trigger/pane tham khảo đã kiểm chứng trên TestStream | Kỳ vọng cùng các bản không rỗng | Kỳ vọng hai bản không rỗng |
| Spark adapter theo hợp đồng | Phải kiểm tra adapter | Phải kiểm tra adapter |
| Spark native aggregate | Không suy từ bảng Flink | Không suy từ bảng Flink |

Một biên bản cross-engine cần ghi version SDK/runtime, runner, source, watermark policy, trigger, mode tích lũy, dedup retention, late route và semantics sink. Không so tên API hoặc chỉ một tham số “2 minutes” rồi coi hai thiết kế tương đương.

## 23. Cách ghi nhận một lần thực hành

Ghi trước các điều kiện:

```text
PRACTICE_CONTEXT: cua-so-doanh-thu
Đầu vào: nguyên thứ tự của trace đã cho
Timestamp: event_at, cùng ngày UTC
Watermark: control record, không suy ra từ max event
Flink: 1.20.6
Parallelism: 1
Window: tumbling 5 phút, [start,end)
Trigger: EventTimeTrigger, không purge
Dedup: event_id, dấu giữ cả lần chạy hữu hạn
Allowed lateness: 2 phút hoặc 0
Output: tổng tích lũy, thay thế theo window key
Sink lab: console; chưa có transaction production
```

Bảng quan sát để người học tự điền:

| Điều kiện | Kỳ vọng | Quan sát |
|---|---|---|
| Watermark 10:05:10 | W0 phát 70 | Chưa chạy |
| E4 với L=2 | W0 phát bản 90 | Chưa chạy |
| E2 lặp | Không cộng, vào duplicate | Chưa chạy |
| E5 với L=2 | Adjustment E5 | Chưa chạy |
| Watermark 10:12:10 | W1 phát 50 | Chưa chạy |
| Bản cuối L=2 | 90, 50; tổng 140 | Chưa chạy |
| Bản cuối L=0 | 70, 50; tổng 120 | Chưa chạy |
| Adjustment L=0 | E4 và E5 | Chưa chạy |
| Backfill unique | 100, 50; tổng 150 | Chưa chạy |

Chỉ thay “chưa chạy” bằng bằng chứng thực sự quan sát. Không dùng tốc độ chạy console của chín record để suy ra hiệu năng cho nguồn hàng triệu sự kiện.

Nếu output khác kỳ vọng, kiểm tra theo thứ tự có mục đích:

1. Trace có đúng thứ tự nhận và đúng ba watermark không?
2. Timestamp có lấy event_at, đặc biệt E3=10:05:00 không?
3. Dedup có đứng trước window và còn giữ dấu E2 ở L=0 không?
4. Trigger có bị thay, purge hoặc có thêm early firing không?
5. Lateness có đúng 2 hoặc 0 ở lần chạy đó không?
6. Có đang cộng các bản tổng thay vì thay theo window key không?
7. Có đang nhìn terminal watermark thay cho ba mốc điều khiển không?
8. Nhánh side output có được gắn sink để quan sát không?

Một lỗi thiếu thư viện hay không start được job không phải bằng chứng watermark đã loại event. Giữ log runtime tách khỏi kết luận nghiệp vụ.

## 24. Bài tập

Làm phần đề trước rồi dùng phần tự đối chiếu.

### Bài 1 — Ranh giới và khử trùng

- Vì sao E3 không thuộc W0?
- Tổng raw của sáu dòng event là bao nhiêu?
- Tổng của năm event_id duy nhất là bao nhiêu?
- Nếu bỏ dedup, W0 với L=2 có thể bị tăng sai thế nào khi E2 lặp?

### Bài 2 — Hai mốc thời gian của lần phát

- Watermark nào làm W0 phát bản đầu?
- Dòng control đó được nhận lúc nào?
- Chênh giữa watermark và end W0 là bao nhiêu?
- Chênh giữa received_at control và end W0 là bao nhiêu?
- Các số này có phải benchmark latency Flink không?

### Bài 3 — Đổi thời gian giữ

- L=2 có trì hoãn bản đầu W0 đến 10:07 không?
- Với L=0, E4 đi đâu?
- Vì sao E2 lặp không được coi là adjustment mới với L=0?
- Tổng bản cuối và tổng adjustment ở hai chính sách là bao nhiêu?

### Bài 4 — Thay trigger

Một người dùng `PurgingTrigger` để “giải phóng state ngay khi phát”.

- Vì sao bản late update có thể không còn cùng ý nghĩa 90?
- `allowedLateness` và purge có phải một cơ chế không?
- Nếu chỉ muốn một bản cuối sau hết thời gian giữ, cần ghi thay đổi gì trong hợp đồng?

### Bài 5 — Ghi sink

Sink nhận W0 revision 2 amount 90 rồi nhận lại W0 revision 1 amount 70 do request cũ bị chậm.

- Last-writer-wins theo request đến có đúng không?
- Sink nên xử lý bản revision 1 thế nào?
- Replay từ đầu với revision reset cần thêm định danh gì?
- Backfill W0=100 có nên append rồi cộng cùng 90 không?

### Bài 6 — Watermark không phải processing time

Không có watermark 10:12:10 trong trace và nguồn vẫn chưa kết thúc.

- Chờ máy thật thêm 10 phút có tự kích hoạt W1 bằng EventTimeTrigger không?
- Bounded source kết thúc có thể tạo tín hiệu nào khác?
- Vì sao chỉ nhìn output cuối của bounded source chưa đủ đo lần chốt của trace?

### Bài 7 — Chuyển sang nhiều partition

Một nhánh nguồn không còn event, nhánh khác tiếp tục.

- Vì sao watermark operator có thể bị giữ lại?
- Có được tự bỏ nhánh chậm chỉ để làm báo cáo chốt nhanh không?
- Fixture đã hợp nhất của bài có đang đo vấn đề đó không?

### Bài 8 — So sánh engine

- Vì sao Beam cần nói rõ trigger, allowed lateness và accumulating panes?
- Nếu Beam không xuất record quá hạn trực tiếp, lấy E5 ở đâu để đối chiếu?
- Vì sao `withWatermark(..., "2 minutes")` của Spark không tự tương đương cấu hình Flink?
- Bản cuối chuẩn theo từng cửa sổ với L=2, L=0 và backfill là gì?

## 25. Tự đối chiếu

**Bài 1.** Cửa sổ gồm đầu và loại cuối nên 10:05:00 là đầu W1. Tổng raw là 190, unique là 150. E2 lặp thêm 40 có thể làm W0 từ 90 thành 130 nếu không dedup; tổng live sai thành 180 thay vì 140. Dấu duplicate và amount audit phải tách khỏi doanh thu mới.

**Bài 2.** Watermark 10:05:10, nhận lúc 10:05:20. Chênh lần lượt là 10 giây event-time progress và 20 giây đồng hồ nhận giả lập. Đây là phép tính từ trace, chưa đo runtime.

**Bài 3.** Không trì hoãn bản đầu; W0 vẫn phát 70 tại watermark đầu. E4 với L=0 vào adjustment. E2 phải bị dedup trước window, kể cả state W0 đã dọn. L=2: live 140, adjustment 10. L=0: live 120, adjustment 30. Cả hai cộng phần adjustment mới đều đối chiếu về unique 150.

**Bài 4.** Purge có thể bỏ accumulator chứa E1/E2, nên một lần phát sau không còn là tổng tích lũy 90 theo yêu cầu. Allowed lateness điều khiển vòng đời nhận muộn, còn purge là loại nội dung khi trigger quyết định. Nếu muốn chỉ phát cuối, cần đổi chính sách trigger, thời điểm phát và số lần phát kỳ vọng; không gọi đó là cùng hợp đồng bản đầu + cập nhật.

**Bài 5.** Không. Revision 1 không được làm lùi revision 2; cùng revision và cùng nội dung là no-op, khác nội dung là xung đột. Replay cần epoch/version công bố mới hoặc quy tắc migration rõ. Backfill 100 thay thế/phiên bản hóa W0, không cộng thêm 100 vào 90.

**Bài 6.** Không, EventTimeTrigger tiến theo watermark. End-of-input của bounded source có thể đưa terminal watermark, nhưng đó là một mốc khác. Output cuối không cho biết W1 được phát bởi watermark trong trace hay chỉ do kết thúc nguồn.

**Bài 7.** Watermark thường chịu mốc thấp nhất của các input còn hoạt động. Chính sách idleness/alignment phải dựa vào hợp đồng nguồn và rủi ro dữ liệu đến lại, không chỉ nhu cầu tốc độ. Fixture đã cung cấp watermark toàn luồng nên không kiểm thử các nhánh nguồn song song.

**Bài 8.** Ba thành phần quyết định khi phát, giữ bao lâu và bản sau có chứa tổng cũ hay chỉ dữ liệu mới. Giữ raw input và trace tiến độ để đối chiếu sự kiện quá hạn nếu engine không cung cấp nhánh trực tiếp. Spark native có cơ chế watermark/output theo micro-batch khác và không nhận control watermark như API của fixture. Chuẩn cuối: L=2 là 90/50, tổng 140; L=0 là 70/50, tổng 120; backfill là 100/50, tổng 150.

## 26. Kết luận thiết kế cho ca doanh thu

Một lần chốt có ý nghĩa khi đi cùng bốn quyết định: watermark nào được tin là tiến độ, trigger nào phát kết quả, state được giữ tới đâu và sink hiểu bản cập nhật như thế nào.

Với trace `cua-so-doanh-thu`, Flink có thể phát 70, sửa thành 90 trong thời gian giữ rồi route E5 sang điều chỉnh. Giảm thời gian giữ về 0 giữ nguyên lần phát đầu nhưng chuyển cả E4/E5 sang đối soát. Khử trùng độc lập và phép thay thế theo window key giúp các bản phát không trở thành doanh thu bị cộng lặp.

Các số 140, 120 và 150 mô tả ba sản phẩm khác nhau theo chính sách và phạm vi dữ liệu. Giữ cả bản live, danh sách điều chỉnh và nguồn unique để giải thích được chênh lệch đó.