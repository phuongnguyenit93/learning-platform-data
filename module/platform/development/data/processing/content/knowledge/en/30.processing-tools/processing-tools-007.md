# Vai trò Apache Kafka và công cụ xử lý sự kiện đi kèm

## 1. Bài toán: dữ liệu đến liên tục thì pipeline hoạt động thế nào?

Trong module **DATA_PROCESSING**, chúng ta thiết kế pipeline **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng Java Collections và Stream API; đồng thời phân biệt xử lý **batch**, **streaming** và **phân tán**, với các vấn đề về **trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả**.

Giả sử một hệ thống thương mại điện tử nhận hàng nghìn sự kiện đặt hàng mỗi giây. Hệ thống muốn:

1. Thu nhận sự kiện từ nhiều dịch vụ mà không buộc bên gửi phải đợi mọi bên nhận xử lý xong.
2. Cho các nhóm độc lập xử lý sự kiện: kiểm tra gian lận, tính doanh thu, gửi thông báo.
3. Tính doanh thu theo khu vực, cập nhật thống kê theo từng cửa sổ 5 phút và nối sự kiện với dữ liệu tham chiếu.
4. Phục hồi sau lỗi, xử lý sự kiện đến trễ, tránh mất dữ liệu hoặc đếm trùng không kiểm soát.

**Apache Kafka** giải quyết phần cốt lõi của việc **ghi, lưu giữ và phân phối dòng bản ghi sự kiện**. Để làm các phép toán có trạng thái như **window, join, aggregation**, ta thường kết hợp Kafka với **Kafka Streams, Apache Flink, Spark Structured Streaming** hoặc những công cụ xử lý sự kiện khác. **Kafka Connect** hỗ trợ di chuyển dữ liệu giữa Kafka và các hệ thống bên ngoài.

> Kafka là nền tảng truyền và lưu giữ sự kiện theo log phân vùng. Kafka không tự thực hiện phép `groupingBy`, join hoặc tính window chỉ vì sự kiện đã được ghi vào một topic.

## 2. Kafka là gì và chịu trách nhiệm phần nào?

Kafka thường được mô tả là một nền tảng **event streaming**. Các khái niệm cần nắm:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Event / record** | Bản ghi có key, value, timestamp và metadata | `key=order-101`, giá trị chứa đơn hàng |
| **Producer** | Gửi bản ghi tới topic | Dịch vụ order phát `OrderCreated` |
| **Topic** | Luồng bản ghi được đặt tên theo mục đích | `orders.created` |
| **Partition** | Phần nhật ký có thứ tự các bản ghi và offset riêng | Topic có 6 partition |
| **Broker** | Máy chủ Kafka nhận, lưu trữ và phục vụ bản ghi | Một nút Kafka trong cluster |
| **Consumer** | Đọc bản ghi theo offset | Dịch vụ thống kê |
| **Consumer group** | Cho nhiều consumer chia phần việc trong cùng group | Nhóm `revenue-reporting` |
| **Offset** | Vị trí bản ghi trong **một partition** | Partition 2, offset 143 |
| **Replication** | Lưu các bản sao partition trên nhiều broker theo cấu hình | Bản sao để tăng khả năng sẵn sàng |
| **Retention / compaction** | Chính sách giữ bản ghi theo thời gian/dung lượng hoặc giữ giá trị mới nhất theo key | Sự kiện gốc giữ 7 ngày, topic trạng thái cấu hình compact |

Một producer **không gửi trực tiếp tới từng consumer**. Producer ghi một lần vào topic; các consumer group khác nhau có thể tự đọc cùng những sự kiện đó với tiến độ riêng, miễn bản ghi vẫn còn theo retention.

```mermaid
flowchart LR
    P["Order service - Producer"] --> K["Kafka topic: orders.created"]
    K --> G1["Group: fraud-check"]
    K --> G2["Group: revenue"]
    K --> G3["Group: notification"]
    G1 --> F["Kiểm tra gian lận"]
    G2 --> R["Chuẩn hóa / tổng hợp"]
    G3 --> N["Gửi thông báo"]
```

### 2.1. Khóa bản ghi, partition và thứ tự

Kafka bảo đảm **thứ tự các bản ghi trong cùng một partition** theo thứ tự log. Kafka không bảo đảm một thứ tự toàn cục cho toàn bộ topic có nhiều partition. Với producer cấu hình thông thường, những bản ghi cùng key thường được định tuyến về cùng partition, giúp duy trì thứ tự cho một thực thể như `orderId`, nhưng hành vi này còn phụ thuộc partitioner và các thay đổi cấu hình.

Ví dụ:

- Dùng `key=orderId` khi mọi cập nhật của **một đơn hàng** cần được đọc theo thứ tự tương đối trong cùng partition.
- Dùng `key=customerId` khi cần phân nhóm và giữ thứ tự sự kiện theo **khách hàng**.
- Dùng `key=region` có thể giúp gom theo khu vực, nhưng nếu một khu vực chiếm hầu hết lưu lượng, partition chứa khóa đó có nguy cơ thành **điểm nóng (data skew)**.

Khi đổi số partition hoặc quy tắc phân vùng, đừng mặc định mọi sự kiện mới và cũ của một key luôn nằm trên đúng một partition qua mọi thời điểm; cần xem xét hợp đồng thứ tự và quá trình chuyển đổi.

### 2.2. Consumer group không phải broadcast bên trong group

Các consumer **cùng một group** chia việc đọc các partition: tại một thời điểm, một partition thường được một consumer trong group xử lý. Nếu số consumer lớn hơn số partition, một số consumer có thể không được giao partition. **Hai group khác nhau** có thể đọc cùng bản ghi độc lập.

Với topic có 6 partition, một consumer group thông thường không thể tăng song song xử lý partition bằng cách thêm 30 consumer cùng group. Khả năng mở rộng còn phụ thuộc tốc độ đọc, tác vụ xử lý và cách phân vùng dữ liệu.

### 2.3. Offset và lưu giữ dữ liệu

Offset biểu diễn **vị trí đã/đang đọc**, không biểu diễn rằng nghiệp vụ bên ngoài chắc chắn xử lý xong. Kafka có thể giữ bản ghi sau khi consumer đọc; consumer có thể đọc lại khi reset offset nếu dữ liệu vẫn còn.

Retention không được coi là lưu trữ vĩnh viễn: bản ghi có thể bị xóa theo cấu hình. Topic được **log compacted** có thể giữ giá trị gần nhất cho từng key thay vì toàn bộ lịch sử. Chính sách cần phù hợp mục tiêu phát lại sự kiện và khôi phục trạng thái.

## 3. Kafka, Kafka Connect và các công cụ xử lý khác đứng ở đâu?

```mermaid
flowchart LR
    DB[("Database / CDC")] --> C1["Kafka Connect Source"]
    API["Ứng dụng phát sự kiện"] --> P["Kafka Producer"]
    C1 --> T1["Kafka: topic sự kiện gốc"]
    P --> T1
    T1 --> S1["Kafka Streams / Flink / Spark"]
    S1 --> T2["Kafka: topic kết quả"]
    T2 --> C2["Kafka Connect Sink"]
    C2 --> DW[("Kho dữ liệu / tìm kiếm")]
    T2 --> APP["Ứng dụng đọc kết quả"]
```

Vai trò các lớp:

- **Kafka broker / cluster:** nhận và lưu dòng sự kiện, phục vụ producer/consumer, phân vùng và sao chép dữ liệu.
- **Kafka Connect:** framework chạy **source connector** lấy dữ liệu từ hệ ngoài đưa vào Kafka và **sink connector** đẩy dữ liệu từ Kafka tới hệ ngoài. Có hỗ trợ các phép biến đổi bản ghi đơn giản (*Single Message Transforms*), nhưng không nên dùng thay engine tính toán join/window phức tạp.
- **Kafka Streams:** thư viện xử lý stream nhúng trực tiếp trong ứng dụng **Java**, có `KStream`, `KTable`, aggregation, join, window và quản lý state store. Ứng dụng do chúng ta triển khai, mở rộng bằng nhiều instance.
- **Apache Flink:** engine stream processing độc lập, hướng tới stateful processing, event time, watermark, window, checkpoint và điều phối trên cluster; Kafka có thể là source/sink.
- **Spark Structured Streaming:** API xử lý streaming dựa trên mô hình DataFrame/Dataset, dùng Spark engine; thích hợp khi hệ sinh thái Spark và pipeline phân tích/SQL đã được dùng, với các quy tắc trigger, state và checkpoint riêng.
- **ksqlDB (nếu triển khai):** giao diện SQL để xây các phép lọc, biến đổi, join và aggregate trên luồng Kafka; dựa trên Kafka Streams. Khả năng hỗ trợ và vận hành cần xem theo phiên bản/nền tảng đang dùng.

Không nên đồng nhất Kafka broker với Kafka Streams: **Kafka Streams là một thư viện xử lý** sử dụng Kafka làm hạ tầng sự kiện và lưu state/changelog, nhưng không phải chức năng tự động chạy mỗi khi tạo topic.

## 4. So sánh theo bài toán

| Tiêu chí | Kafka brokers | Kafka Connect | Kafka Streams | Apache Flink | Spark Structured Streaming |
| --- | --- | --- | --- | --- | --- |
| Mục đích chính | Ghi, giữ và phân phối sự kiện | Tích hợp hệ thống dữ liệu | Xử lý sự kiện trong ứng dụng Java | Engine xử lý dòng có trạng thái | Engine streaming qua DataFrame/SQL |
| Lọc/biến đổi từng record | Consumer hoặc công cụ khác xử lý | SMT đơn giản | Có | Có | Có |
| Group/join/window phức tạp | Không trực tiếp | Không phải mục tiêu chính | Có | Có | Có, tùy phép toán/chế độ |
| Quản lý state xử lý | Không phải state của phép tính nghiệp vụ | Offset/connector state riêng | State store/changelog | State backend/checkpoint | State store/checkpoint |
| Tổ chức triển khai | Kafka cluster | Connect worker/connector | Các instance ứng dụng Java | Job trên Flink cluster | Streaming query trên Spark |
| Nguồn/đích | Producer/consumer Kafka | Nhiều connector tùy hệ sinh thái | Kafka topic là mô hình trung tâm | Kafka và nhiều source/sink | Kafka và nhiều source/sink |
| Trường hợp điển hình | Event backbone, phát lại trong retention | CDC, đưa dữ liệu tới hệ tìm kiếm/kho dữ liệu | Microservice Java tổng hợp realtime | Stateful streaming, join, event time | Streaming analytics cùng hệ Spark |

Bảng này nêu **vai trò** chứ không xếp hạng công cụ nào nhanh hơn. Lựa chọn phụ thuộc độ trễ mục tiêu, số lượng sự kiện, yêu cầu state, ngôn ngữ, khả năng vận hành, nguồn/đích và bảo đảm xử lý.

## 5. Mô hình sự kiện và hợp đồng dữ liệu trước khi xử lý

Giả sử topic `orders.raw` nhận:

```text
key:   A001
value: A001,HN,120000

key:   A002
value: A002,HCM,80000

key:   A003
value: A003,HN,250000
```

Với ba sự kiện này, phép tổng hợp **doanh thu cộng dồn** theo khu vực cho kết quả:

| Khu vực | Số đơn | Doanh thu (VND) |
| --- | ---: | ---: |
| HN | 2 | 370.000 |
| HCM | 1 | 80.000 |
| **Tổng** | **3** | **450.000** |

Ví dụ cố tình dùng CSV ba cột đơn giản để minh họa Kafka Streams. Hệ thống thật cần dữ liệu có schema rõ ràng (JSON Schema, Avro, Protobuf hoặc định dạng phù hợp), **`eventId` duy nhất**, phiên bản schema, timestamp sự kiện, key ổn định và quy tắc xử lý dữ liệu thiếu/lỗi. CSV ví dụ **không** hỗ trợ các trường được đặt trong dấu nháy chứa dấu phẩy.

### Event time và processing time

- **Event time**: thời điểm sự kiện thực sự xảy ra, chẳng hạn đơn hàng được tạo lúc 10:01.
- **Processing time**: thời điểm worker xử lý sự kiện, có thể là 10:04 do mạng chậm hoặc do pipeline dừng.
- **Ingestion time**: thời điểm hệ thống nhận sự kiện, có thể khác event time.

Kafka record có timestamp; ý nghĩa timestamp phụ thuộc cấu hình producer/broker và cách gán. Nếu nghiệp vụ dùng **event time**, hãy bảo đảm producer mang timestamp đúng hoặc processor trích timestamp từ payload bằng cơ chế thích hợp. Không suy ra thời gian nghiệp vụ chỉ từ lúc consumer nhận bản ghi.

## 6. Ví dụ Kafka Streams: nhóm và cộng doanh thu theo khu vực

**Kafka Streams** chạy ngay trong ứng dụng Java. Mỗi instance có thể sở hữu một số task tương ứng các partition đầu vào và các bước xử lý. Tạo thêm instance có thể tăng khả năng xử lý đến giới hạn partition, CPU và tài nguyên hạ tầng.

Đoạn mã dưới đây minh họa chương trình **Java 11+** dùng Kafka Streams API. Cần bổ sung dependency `org.apache.kafka:kafka-streams` có phiên bản tương thích với môi trường Kafka. Trước khi chạy cần Kafka cluster truy cập được, topic `orders.raw` và topic `orders.revenue-by-region` có cấu hình phù hợp. Không chạy chỉ bằng JDK thuần.

```java
import java.util.Locale;
import java.util.Properties;

import org.apache.kafka.common.serialization.Serdes;
import org.apache.kafka.streams.KafkaStreams;
import org.apache.kafka.streams.StreamsBuilder;
import org.apache.kafka.streams.StreamsConfig;
import org.apache.kafka.streams.kstream.Consumed;
import org.apache.kafka.streams.kstream.Grouped;
import org.apache.kafka.streams.kstream.KStream;
import org.apache.kafka.streams.kstream.KTable;
import org.apache.kafka.streams.kstream.Materialized;
import org.apache.kafka.streams.kstream.Produced;

public final class RevenueByRegion {
    private static String normalize(String csv) {
        String[] fields = csv.split(",", -1);
        if (fields.length != 3
                || fields[0].trim().isEmpty()
                || fields[1].trim().isEmpty()) {
            throw new IllegalArgumentException("Sự kiện không hợp lệ: " + csv);
        }
        String region = fields[1].trim().toUpperCase(Locale.ROOT);
        long amount = Long.parseLong(fields[2].trim());
        return region + "," + amount;
    }

    private static String regionOf(String normalized) {
        return normalized.substring(0, normalized.indexOf(','));
    }

    private static long amountOf(String normalized) {
        return Long.parseLong(
                normalized.substring(normalized.indexOf(',') + 1));
    }

    public static void main(String[] args) {
        Properties config = new Properties();
        config.put(StreamsConfig.APPLICATION_ID_CONFIG,
                "revenue-by-region-demo-v1");
        config.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG,
                "localhost:9092");

        StreamsBuilder builder = new StreamsBuilder();
        KStream<String, String> events = builder.stream(
                "orders.raw",
                Consumed.with(Serdes.String(), Serdes.String()));

        KStream<String, String> normalized = events
                .filter((key, value) -> value != null && !value.isBlank())
                .mapValues(RevenueByRegion::normalize);

        KTable<String, Long> revenue = normalized
                .groupBy(
                        (orderId, value) -> regionOf(value),
                        Grouped.with(Serdes.String(), Serdes.String()))
                .aggregate(
                        () -> 0L,
                        (region, value, current) ->
                                Math.addExact(current, amountOf(value)),
                        Materialized.with(Serdes.String(), Serdes.Long()));

        revenue.toStream().to(
                "orders.revenue-by-region",
                Produced.with(Serdes.String(), Serdes.Long()));

        KafkaStreams streams = new KafkaStreams(builder.build(), config);
        Runtime.getRuntime().addShutdownHook(
                new Thread(streams::close));
        streams.start();
    }
}
```

### Diễn biến xử lý

1. `builder.stream("orders.raw", ...)` lấy dòng sự kiện đầu vào. Các phép `filter`, `mapValues` mô tả bước lọc và chuẩn hóa.
2. `groupBy((orderId, value) -> regionOf(value), ...)` đổi **khóa nhóm** từ mã đơn sang khu vực. Đổi khóa có thể làm Kafka Streams tạo một **repartition topic nội bộ** để gom bản ghi cùng khu vực.
3. `aggregate(...)` cập nhật tổng theo khóa và dùng **state store** được quản lý bởi Kafka Streams. Phép `Math.addExact` giúp phát hiện tràn `long`.
4. `KTable<String, Long>` đại diện **giá trị doanh thu hiện tại** của từng khu vực, có cập nhật theo thời gian. Khi chuyển sang `toStream()`, ứng dụng có thể phát các bản cập nhật như `HN=120000` rồi `HN=370000`, thay vì chỉ phát một kết quả cuối như batch.
5. Topic kết quả chứa các bản cập nhật theo khóa. Hệ downstream phải hiểu chúng là **giá trị tổng mới**, không phải số tiền cần cộng thêm lần nữa.

Khi ứng dụng bắt đầu với state rỗng và chỉ nạp ba sự kiện mẫu đúng một lần, state cuối cùng là `HN=370000`, `HCM=80000`. **Nếu phát lại cùng sự kiện vào ứng dụng đang giữ state cũ, doanh thu bị cộng lại**. Việc xử lý trùng lặp sự kiện ở mức nghiệp vụ cần thêm khóa định danh/idempotency hoặc mô hình cập nhật phù hợp; tùy chọn xử lý *exactly once* của Kafka không tự giải quyết mọi lần producer gửi trùng sự kiện nghiệp vụ.

### Những giới hạn cố ý của ví dụ

- Khi `normalize` ném ngoại lệ với bản ghi lỗi, ứng dụng có thể dừng xử lý thay vì tự động đưa bản ghi vào dead-letter topic. Hệ thống thực tế phải chọn chính sách rõ ràng: fail, bỏ qua có đo lường hoặc đưa sự kiện lỗi sang luồng riêng.
- Ví dụ chưa xử lý cập nhật/hủy một đơn đã ghi trước. Tổng cộng dồn chỉ đúng khi bản ghi đầu vào là **các khoản cộng hợp lệ**. Với thay đổi giá trị đơn hàng, cần mô hình delta, upsert hoặc cách tính lại tương ứng.
- `amount` được biểu diễn bằng `long` đơn vị VND; trường hợp số tiền thập phân và các quy tắc làm tròn cần mô hình kiểu số phù hợp.
- `APPLICATION_ID_CONFIG` xác định danh tính ứng dụng Streams và gắn với state/consumer group; không tùy tiện đổi `application.id` khi muốn tiếp tục một ứng dụng đang chạy.

## 7. Cửa sổ thời gian và trạng thái: vì sao không chỉ dùng Java Stream API?

`java.util.stream.Stream` phù hợp với tập dữ liệu hữu hạn hoặc chuỗi phần tử được tiêu thụ một lần trong một JVM. Nó không cung cấp sẵn cơ chế **lưu state qua nhiều lần xử lý, khôi phục state, event-time window, checkpoint** hay phục hồi của một ứng dụng streaming liên tục.

Kafka Streams có các phép nhóm theo cửa sổ. Ví dụ đếm số đơn theo khu vực trong các cửa sổ **tumbling 5 phút** với **grace 1 phút**, dùng lại biến `normalized` từ phần trên:

```java
// Thêm import java.time.Duration;
// Thêm import org.apache.kafka.streams.kstream.TimeWindows;
// Kafka Streams API có TimeWindows.ofSizeAndGrace(...).
var ordersPerRegionWindow = normalized
        .groupBy(
                (orderId, value) -> regionOf(value),
                Grouped.with(Serdes.String(), Serdes.String()))
        .windowedBy(TimeWindows.ofSizeAndGrace(
                Duration.ofMinutes(5), Duration.ofMinutes(1)))
        .count();
```

Đây là **đếm bản ghi**, không phải cộng doanh thu. Muốn cộng doanh thu theo window, thay `count()` bằng phép `aggregate` thích hợp. Vì cửa sổ dựa trên timestamp, kết quả phụ thuộc timestamp extractor, cách xử lý sự kiện đến muộn và thời gian tiến triển của stream.

**Grace** quy định khoảng trễ cho phép đối với cửa sổ trước khi từ chối các bản ghi quá muộn theo cách Kafka Streams xác định *stream-time*. Nó không có nghĩa worker chờ đúng một phút theo đồng hồ rồi mới luôn phát kết quả. Nếu cần **một kết quả cuối cùng cho từng cửa sổ**, phải cân nhắc cơ chế suppress, chi phí giữ state và điều kiện đóng cửa sổ.

### Khác biệt giữa công cụ xử lý sự kiện

- **Kafka Streams:** dùng record timestamp và *stream-time* để điều khiển các thao tác cửa sổ và grace; quản lý state qua state store và changelog.
- **Apache Flink:** hỗ trợ khái niệm watermark, event-time timer và checkpoint của trạng thái; phù hợp khi cần điều khiển phức tạp luồng sự kiện đến trễ, join và state.
- **Spark Structured Streaming:** sử dụng mô hình query/DataFrame, watermark và stateful operators; cần cấu hình checkpoint và hiểu chế độ chạy để đáp ứng SLA.

Không có công cụ nào tự quyết định giúp bạn câu hỏi nghiệp vụ như “sự kiện đến trễ 20 phút có còn được tính vào doanh thu giờ trước hay không?”. Điều đó phải được xác định trong hợp đồng xử lý.

## 8. Kafka Connect và CDC: khi nào nên dùng?

Giả sử cơ sở dữ liệu chứa bảng đơn hàng, muốn đồng bộ thay đổi sang topic Kafka. Một **source connector** có thể đưa bản ghi từ hệ nguồn tới Kafka; những bộ connector chuyên dụng theo dõi **Change Data Capture (CDC)** có thể đọc luồng thay đổi theo cơ chế của database.

Một luồng thường thấy:

```text
Database transaction
    -> CDC/source connector
    -> topic thay đổi đơn hàng
    -> Kafka Streams / Flink (lọc, chuẩn hóa, join, tổng hợp)
    -> topic dữ liệu đã xử lý
    -> sink connector
    -> kho dữ liệu / search index
```

**Kafka Connect giúp di chuyển dữ liệu**, cấu hình connector, quản lý tiến độ và chạy các tác vụ tích hợp theo cơ chế connector. Với CDC, cần hiểu một sự kiện là **insert, update, delete hay snapshot record**; không thể mặc định tất cả là “đơn hàng mới” rồi cộng tiền.

Ví dụ, nếu một bản ghi `order-101` đổi doanh thu từ 120.000 lên 150.000, phép tổng hợp chuẩn phải điều chỉnh **+30.000** (hoặc tính lại giá trị theo mô hình bảng), không được cộng thêm toàn bộ 150.000 như một đơn mới. Việc lựa chọn **event log (các sự kiện thay đổi)** hay **upsert/changelog stream (trạng thái mới nhất)** quyết định cách thiết kế aggregate.

Nếu nguồn đã có API và số lượng sự kiện nhỏ, producer tùy biến có thể đơn giản hơn triển khai một Connect cluster. Ngược lại, Connect hữu ích khi có connector phù hợp và cần tích hợp dữ liệu vận hành lâu dài.

## 9. Truyền sự kiện không đồng nghĩa bảo đảm xử lý nghiệp vụ chính xác một lần

Để hiểu **delivery semantics**, cần phân biệt nhiều ranh giới:

| Ranh giới | Vấn đề có thể xảy ra | Cơ chế cần xem xét |
| --- | --- | --- |
| Producer → Kafka | Retry gửi lại, ack bị mất, lỗi broker | Idempotent producer, `acks`, retry và giao dịch nếu có nhiều bản ghi cần atomically |
| Kafka → Consumer | Consumer xử lý xong nhưng chưa commit offset; khi khởi động lại đọc lại | Quản lý commit offset và thao tác idempotent |
| Processor → Kafka | Vừa ghi kết quả vừa commit vị trí đầu vào | Kafka transactions và processing guarantee khi công cụ hỗ trợ |
| Processor → DB / HTTP | Ghi thành công nhưng app lỗi trước khi ghi nhận kết quả; retry gây ghi trùng | Idempotency key, upsert, unique constraint, outbox hoặc transaction phù hợp |
| Window/state | Worker lỗi hoặc đến trễ | State store, changelog, checkpoint, timeout và chính sách late event |

### At-most-once, at-least-once, exactly-once

- **At-most-once:** có thể mất sự kiện nhưng không chủ đích xử lý lại sau khi xác nhận tiến độ quá sớm.
- **At-least-once:** ưu tiên không bỏ sót dữ liệu đã được lưu phù hợp; sự kiện có thể được xử lý lại sau lỗi, cần chống trùng.
- **Exactly-once:** phải hiểu **trong phạm vi nào**. Kafka Streams có tùy chọn `processing.guarantee=exactly_once_v2` giúp phối hợp atomically thao tác ghi vào topic Kafka, cập nhật state và tiến độ offset trong ranh giới hỗ trợ, nếu các điều kiện và cấu hình hạ tầng đáp ứng.

**Không được suy ra** từ việc bật `exactly_once_v2` rằng yêu cầu HTTP bên ngoài, gửi email, ghi vào DB ngoài Kafka hoặc hai sự kiện nghiệp vụ bị phát trùng sẽ tự động đạt exactly-once. Các tác dụng phụ ngoài transaction cần thiết kế idempotent và đối soát riêng.

## 10. Partition, consumer lag và điều tiết tải

Một streaming pipeline phải cân bằng **tốc độ sự kiện đến** và **khả năng xử lý**.

Giả sử producer gửi 10.000 bản ghi/giây nhưng consumer chỉ xử lý 6.000 bản ghi/giây. Lượng bản ghi chờ sẽ tăng, thường quan sát qua **consumer lag** (chênh lệch vị trí đã có trên log với vị trí consumer đã xử lý/commit theo cách đo). Nếu tốc độ chênh lệch kéo dài và retention không đủ, dữ liệu có nguy cơ quá thời gian lưu trữ trước khi được tiêu thụ.

Các đòn bẩy chính:

1. **Tăng số consumer/task** khi partition và workload cho phép.
2. **Tối ưu xử lý**: lọc sớm, batch hợp lý, tránh truy vấn DB riêng cho từng bản ghi nếu có thể gom hoặc cache an toàn.
3. **Giới hạn I/O ngoài Kafka**: connection pool, semaphore và rate limit; nhiều consumer không có nghĩa database cũng chịu được cùng mức song song.
4. **Điều chỉnh số partition** khi có kế hoạch, đồng thời xem tác động đến khóa, thứ tự, phân phối tải và migration.
5. **Theo dõi state và shuffle/repartition**: aggregation/window nhiều khóa hoặc join có thể tăng RAM/đĩa/changelog.
6. **Áp dụng backpressure hoặc pause/resume** ở consumer/tầng xử lý phù hợp; đừng tạo hàng đợi trong RAM không giới hạn.

Chỉ dựa vào lag là chưa đủ: một ứng dụng có thể có lag thấp nhưng ghi kết quả sai, hoặc lag tăng trong một đợt tải ngắn được chấp nhận. Cần đo **throughput, p95/p99 processing latency, số lỗi, số bản ghi từ chối, kích thước state, rebalance và độ đúng của kết quả**.

### Phân vùng dữ liệu và hot key

Nếu 80% đơn hàng thuộc khu vực `HN`, phép nhóm theo `region` có thể khiến task giữ trạng thái cho khóa này bận hơn các task khác. Thêm partition không tự phân tán **một khóa duy nhất** qua nhiều task trong một phép tổng hợp theo key. Cần cân nhắc **pre-aggregation, chia khóa tạm (salting) kèm gộp lại**, hoặc chiến lược chia tải phù hợp và kiểm chứng tính kết hợp của hàm gộp.

## 11. Thiết kế join và xử lý dữ liệu đến trễ

Một pipeline có thể cần nối sự kiện đơn hàng với dữ liệu bảng giá, hồ sơ khách hàng hoặc danh sách khu vực:

- **Stream–table join:** sự kiện bên trái được bổ sung bằng giá trị hiện tại của bảng bên phải theo khóa. Kết quả phụ thuộc trạng thái bảng tại thời điểm xử lý và ngữ nghĩa cụ thể của công cụ.
- **Stream–stream join:** hai luồng sự kiện có thể đến khác thời điểm; thường cần **giới hạn thời gian join**, state store và quy tắc sự kiện đến trễ.
- **Table–table join:** kết quả thay đổi khi một trong hai bảng cập nhật; khác với việc chỉ xử lý các sự kiện append-only.

Trước khi viết mã join, xác định **khóa liên kết**, quy tắc xử lý thiếu phía đối tác, thời gian giữ state, thứ tự cập nhật, dữ liệu trễ và yêu cầu hủy/đính chính. Không thể lấy một lời gọi `join` giống nhau để áp dụng đúng cho mọi cách hiểu của dữ liệu.

## 12. Kiểm chứng pipeline xử lý sự kiện

Để chứng minh pipeline đúng, cần kiểm tra cả **giá trị cuối** và **diễn biến theo thời gian**.

### Bộ kiểm thử nhỏ

Với topic rỗng và state ứng dụng mới:

| Thứ tự | Bản ghi vào | Tổng HN sau xử lý | Tổng HCM sau xử lý |
| --- | --- | ---: | ---: |
| 1 | `A001,HN,120000` | 120.000 | Chưa có |
| 2 | `A002,HCM,80000` | 120.000 | 80.000 |
| 3 | `A003,HN,250000` | 370.000 | 80.000 |

Với nhiều partition, **không giả định** hai khu vực khác nhau phát bản cập nhật theo một thứ tự thời gian toàn cục. Kiểm chứng trạng thái theo khóa và giá trị cuối sau khi đã xử lý toàn bộ tập dữ liệu kiểm thử.

Các ca kiểm thử quan trọng:

- **Chuẩn hóa:** `hn`, ` HN ` và `HN` có hợp nhất đúng không?
- **Schema:** thiếu trường, chuỗi tiền không hợp lệ, `null`, bản ghi vô nghĩa và thay đổi phiên bản.
- **Trùng lặp:** gửi lại cùng `eventId`, restart giữa xử lý và commit; chính sách chống trùng hoạt động không?
- **Late events:** một sự kiện có event time thuộc window đã đóng đến sau grace thì được xử lý thế nào?
- **Lỗi worker/broker:** khi restart hay rebalance, state khôi phục ra sao, output có bị lặp không?
- **Bùng tải:** consumer lag, queue, state và thông lượng có quay về mức ổn định sau khi hết đợt tải không?
- **Đối chiếu batch:** tính lại tổng từ tập sự kiện đầu vào đã chốt rồi so sánh với kết quả streaming; phân biệt sự kiện insert/update/delete và bản ghi bị loại.

Trong môi trường kiểm thử lặp lại, cần kiểm soát **topic, `application.id`, offset và state directory**. Chỉ xóa/reset state ở môi trường thử nghiệm có chủ đích; không xóa offset hoặc state của ứng dụng đang vận hành để “thử chạy lại” khi chưa có phương án khôi phục.

## 13. Khi nào nên chọn công cụ nào?

| Tình huống | Hướng đi hợp lý |
| --- | --- |
| Cần lưu và phân phối sự kiện cho nhiều nhóm đọc độc lập | Kafka topic + producer/consumer |
| Cần CDC hoặc đồng bộ dữ liệu ra kho dữ liệu/search | Kafka Connect với source/sink connector phù hợp |
| Dịch vụ Java cần lọc, normalize, aggregate, join và window từ Kafka | Kafka Streams |
| Streaming phức tạp về state, event time, watermark, nhiều phép join và topology lớn | Cân nhắc Apache Flink |
| Đã có hệ sinh thái Spark và cần DataFrame/SQL streaming analytics | Spark Structured Streaming |
| Một batch nhỏ có điểm kết thúc, dữ liệu vừa RAM một JVM | Java Collections và Stream API có thể đơn giản hơn |
| Nguồn dữ liệu liên tục, cần theo dõi state/window/retry | Cần một engine hoặc hạ tầng streaming được thiết kế rõ cho yêu cầu đó |

Trước khi quyết định công nghệ, trả lời:

1. **Dữ liệu là sự kiện bất biến hay cập nhật trạng thái?** Có insert/update/delete, tombstone hoặc snapshot không?
2. **Tốc độ và kích thước dữ liệu bao nhiêu?** Có bao nhiêu partition, khóa khác nhau, hot key và giới hạn nguồn/đích?
3. **Yêu cầu thời gian thế nào?** Độ trễ cho phép, event time, xử lý sự kiện trễ, window và state retention?
4. **Bảo đảm lỗi đến đâu?** Cần at-least-once hay transaction trong Kafka, có side effect ngoài Kafka không?
5. **Kiểm chứng ra sao?** Chỉ số lag, số bản ghi thành công/lỗi, đối chiếu tổng hợp, phục hồi sau restart?
6. **Ai vận hành?** Năng lực triển khai cluster, quản lý schema, giám sát, cập nhật version và incident response?

**Ghi nhớ:** Kafka cung cấp **dòng sự kiện có thể lưu giữ và phát lại trong giới hạn retention**; Kafka Connect hỗ trợ **di chuyển dữ liệu**; Kafka Streams, Flink và Spark Structured Streaming thực hiện **phép biến đổi và tính toán có trạng thái**. Một pipeline DATA_PROCESSING đáng tin cậy phải kết hợp đúng công cụ với thiết kế khóa, thời gian, giới hạn tải, xử lý lỗi và đối chiếu kết quả.
