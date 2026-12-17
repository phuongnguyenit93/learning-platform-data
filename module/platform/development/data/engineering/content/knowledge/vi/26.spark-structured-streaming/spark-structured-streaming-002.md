# Lựa chọn nguồn, đích, trigger và output mode

## 1. Bốn lựa chọn phải khớp cùng một hợp đồng dữ liệu

Một query Structured Streaming cần xác định:

```text
Nguồn đưa dữ liệu vào như thế nào?
    → Query biến đổi và giữ trạng thái gì?
        → Output mode phát phần nào của bảng kết quả?
            → Sink hiểu và ghi phần output đó thế nào?
                → Trigger quyết định khi nào thực hiện công việc
```

Không thể chọn riêng `outputMode("update")` rồi mặc định một thư mục Parquet tự cập nhật bản ghi theo khóa. Cũng không thể đặt trigger một giây rồi hứa dữ liệu luôn có mặt ở dashboard trong một giây.

Bài dùng hệ thống ghi nhận lượt vào một khu triển lãm. Mỗi sự kiện có event_id, gate_id và event_time. Hai nhu cầu là lưu sự kiện để phân tích và cập nhật tổng lượt vào theo cổng.

Các fixture là dữ liệu học tập tự chứa. Code lab dùng PySpark classic 3.5.7, dữ liệu file nhỏ và các directory tạm local. Bài chưa chạy code trên cluster thật và không tuyên bố đảm bảo hiệu năng cho môi trường cụ thể.

## 2. Viết hợp đồng trước khi chọn connector

### 2.1. Mô tả điều mà consumer cần nhận

Các câu hỏi quan trọng:

| Câu hỏi | Ví dụ câu trả lời |
|---|---|
| Grain của input/output | Một event_id là một lượt vào đã ghi nhận |
| Dữ liệu mới hay sửa dữ liệu cũ? | Input append events; bảng dashboard là tổng hiện tại theo gate_id |
| Độ trễ có ý nghĩa nào? | Thời gian từ event sẵn ở nguồn tới kết quả sink đã đọc được |
| Chấp nhận kết quả tạm thời không? | Dashboard chấp nhận cập nhật tăng; báo cáo cửa sổ cuối cần quy tắc khác |
| Source có thể replay tới đâu? | Theo offset còn trong retention hoặc file còn tồn tại |
| Sink có thể ghi lại an toàn không? | File sink commit theo protocol; database cần upsert/idempotency được thiết kế |
| Query có phải dừng theo lịch không? | AvailableNow để xử lý backlog sẵn có rồi kết thúc |
| Có state không? | Aggregate theo cổng giữ count qua nhiều micro-batch |
| Khi restart cần giữ gì? | Tiến độ và state của query qua checkpoint phù hợp |

“Gần thời gian thực” không đủ để chọn trigger. “Exactly-once” cũng không đủ nếu chưa nêu source, sink, replay, checkpoint và định danh nghiệp vụ.

### 2.2. Phân biệt ba thời gian

- **Event time:** thời gian sự kiện xảy ra theo trường dữ liệu.
- **Processing time:** thời gian engine xử lý.
- **Availability/commit time:** lúc dữ liệu có thể được consumer đọc ở sink.

Một event xảy ra 09:00 nhưng tới nguồn lúc 09:07 có độ trễ upstream bảy phút. Trigger hai giây không xóa được bảy phút đó.

Trigger processingTime không tạo cửa sổ event time. Window và watermark là logic query riêng, có ảnh hưởng output mode và thời điểm kết quả được coi là hoàn tất.

### 2.3. Bắt đầu bằng query đơn giản, rõ trạng thái

Hai query khác nhau trong bài:

```text
Q_archive:
events → parse/validate/project → append sự kiện vào storage

Q_counts:
events → groupBy gate_id, count → cập nhật bảng tổng theo cổng
```

Q_archive không aggregate, mỗi event hợp lệ tạo một row output. Q_counts giữ count của từng cổng qua nhiều batch.

Nếu hai query chạy độc lập, mỗi query có checkpoint và tiến độ riêng. Dùng cùng source không có nghĩa hai output commit cùng lúc hay chung một transaction.

## 3. Chọn source theo replay, schema và giới hạn đọc

### 3.1. Kafka: offset là tọa độ vận chuyển, không phải event identity

Kafka source cung cấp các trường như key/value, topic, partition, offset và timestamp. Payload thường cần được decode/parse theo schema nghiệp vụ.

Các quyết định:

- Subscribe topic cụ thể, pattern hoặc assign partitions theo phạm vi được hỗ trợ.
- Điểm bắt đầu khi tạo query mới.
- Cách resume theo checkpoint.
- Retention đủ cho thời gian downtime/backlog.
- Schema/version payload và malformed-data policy.
- Giới hạn lượng đọc để batch phù hợp tài nguyên/sink.
- Quyền truy cập và dependency connector tương thích runtime.

`startingOffsets` áp dụng cho query streaming mới; khi resume, query dùng tiến độ đã lưu. Đổi startingOffsets không tự tua lại một query đang dùng checkpoint cũ. Kafka source còn có các giới hạn như maxOffsetsPerTrigger theo khả năng connector. [Kafka source options](https://spark.apache.org/docs/3.5.7/structured-streaming-kafka-integration.html#reading-data-from-kafka).

Trong fixture, `event_id` là định danh nghiệp vụ. Một sự kiện có thể được producer phát hai lần ở hai offset khác nhau; đọc mỗi offset một lần không tự loại duplicate event_id.

Ngược lại, hai lượt vào khác nhau có thể cùng gate_id và event_time. Không dùng một khóa quá thô để deduplicate rồi làm mất lượt thật.

### 3.2. File source: luồng các file hoàn tất

File source phù hợp khi upstream phát các file mới bất biến vào vùng landing và query đọc tăng dần.

Hợp đồng thực dụng:

```text
tạo file hoàn chỉnh ngoài vùng được theo dõi
→ publish file bằng cơ chế phù hợp storage
→ giữ file bất biến trong phạm vi replay cần thiết
→ query ghi nhận tiến độ
```

Không coi source directory là một file log mà upstream tiếp tục append vào cùng tên file. Không ghi dở file JSON đang được query quan sát rồi mong Spark biết ranh giới hoàn tất theo nghiệp vụ.

Ở local file system của lab, đổi tên file từ staging sang input directory giúp publish nguyên file đã ghi xong. Trong object storage/connector thực, cần tuân thủ cách publish/visibility được nền tảng hỗ trợ; không mặc định rename ở mọi storage có cùng tính chất.

### 3.3. Schema nên được khai báo rõ

```python
events = (
    spark.readStream
    .schema(event_schema)
    .json(input_path)
)
```

Một schema explicit giúp query không phụ thuộc vài file đầu tiên để đoán kiểu. Vẫn phải kiểm tra các trường null/malformed, miền giá trị và schema evolution theo yêu cầu.

Một file parse thành row có event_id null không tự là sự kiện hợp lệ. Nếu lọc bỏ, ghi rõ policy, số dòng và nơi xử lý lỗi; không che chất lượng dữ liệu bằng “query đang chạy”.

Metadata schema và business schema khác nhau: key/value Kafka binary chưa phải các trường nghiệp vụ đã được kiểm chứng.

### 3.4. Source giới hạn khối lượng, trigger giới hạn thời điểm

File source có thể giới hạn file mỗi trigger; Kafka có thể giới hạn offsets. Các giới hạn cụ thể theo connector/version cần xác nhận.

Chúng không tương đương:

```text
processingTime = 10 giây       lịch thử chạy micro-batch
maxFilesPerTrigger = 20        mức đọc theo file của source
maxOffsetsPerTrigger = 120.000 mức đọc theo offset của source
```

20 file có thể rất khác bytes/rows giữa các lần phát. 120.000 Kafka offsets cũng không bảo đảm cùng chi phí xử lý hoặc cùng số row sau explode/filter.

Một limit thấp giúp batch bớt nặng nhưng có thể làm backlog tăng. Một limit cao có thể tạo batch vượt thời gian/tài nguyên. Đo cả tốc độ nguồn tới và năng lực xử lý/ghi thực.

### 3.5. Nguồn test không thay nguồn production

Rate/rate-per-micro-batch hữu ích để tạo dữ liệu kiểm tra, socket có thể tiện cho demo tương tác. Chúng không tự đại diện replay, retention, key skew, payload hoặc recovery của Kafka/file/table connector production.

Không dùng một demo socket chạy tốt để tuyên bố khả năng replay sau lỗi. Với nguồn không replay được, checkpoint không thể tạo lại dữ liệu mà nguồn không còn cung cấp.

Connector table/CDC riêng có semantics về snapshot/change feed, cập nhật/xóa, retention và schema. Chọn theo tài liệu của connector được triển khai, không coi mọi readStream đều là Kafka có tên khác.

## 4. Output mode mô tả phần bảng kết quả được phát

### 4.1. Bảng kết quả không phải danh sách raw events

Structured Streaming cập nhật một kết quả logic theo input mới. Output mode chọn phần kết quả gửi tới sink:

| Mode | Ý nghĩa cốt lõi |
|---|---|
| Append | Phát row mới được thêm vào kết quả, không cần sửa lại row đó theo semantics của query |
| Update | Phát các row kết quả đã thay đổi trong lần xử lý |
| Complete | Phát toàn bộ bảng kết quả khi có cập nhật theo execution |

Với query không aggregate, Update có thể tương đương Append. Complete gắn với query aggregate phù hợp, không dùng để giữ toàn bộ dòng raw vô hạn như một bảng snapshot đơn giản. [API outputMode](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.outputMode.html).

Mode không quy định database phải INSERT/UPDATE/DELETE thế nào. Đó còn là trách nhiệm sink và implementation.

### 4.2. Append không có nghĩa “chỉ input mới” cho mọi query

Với Q_archive không stateful aggregate, input mới hợp lệ đi qua transform tạo output mới: Append là tự nhiên.

Với aggregate, một row kết quả như `(G1, count=2)` có thể tiếp tục đổi thành `(G1, count=3)`. Nếu phát row chưa cuối như append-only mà không có cơ chế sửa, consumer có thể hiểu sai.

Aggregate event-time window có watermark có thể hỗ trợ Append khi window được xác định hoàn tất theo logic/query. Kết quả có thể bị trì hoãn đến khi watermark/processing cho phép phát.

Đừng đổi sang Append để hết update traffic mà bỏ qua việc query có thể chưa hỗ trợ hoặc phải chờ finality.

### 4.3. Update là giá trị row mới, không mặc định là delta

Nếu count cổng G1 đổi từ 2 sang 3, Update phát row G1=3. Nó không tự phát G1=+1.

Sink nhận được G1=2 rồi G1=3 cần hiểu đây là phiên bản giá trị tổng. Nếu consumer cộng cả 2 và 3, nó nhận 5 dù tổng đúng là 3.

Nếu muốn delta event, cần một query/contract phát delta rõ ràng, cùng khả năng retry/idempotency tương ứng. Không gọi một count output là delta chỉ vì nó xuất hiện trong mỗi batch.

### 4.4. Complete là snapshot kết quả, không phải tự xóa đích

Complete phát toàn bộ result table của query. Nó không tự có nghĩa:

```text
database TRUNCATE
→ rồi INSERT toàn bộ
→ trong một transaction atomic
```

Nếu callback append mọi snapshot vào bảng dài mà không có snapshot_id/replacement semantics, bảng chứa nhiều phiên bản tổng và dễ bị cộng trùng.

Complete có thể phù hợp cho bảng tổng nhỏ và consumer muốn snapshot đầy đủ. Khi cardinality tăng lớn, chi phí phát/ghi toàn bảng mỗi lần cũng tăng.

### 4.5. Output mode không tự giới hạn state

Một groupBy gate_id không có cửa sổ vẫn giữ tổng qua thời gian query. Nếu số cổng hữu hạn, state cardinality có thể hữu hạn theo miền đó. Nếu group theo user_id tăng mãi, state có thể tăng mãi.

Update không mặc định xóa state cũ. Complete không có nghĩa mỗi batch reset aggregate về 0. Append không bảo đảm mọi query stateful có state hữu hạn.

Cửa sổ, watermark, timeout/dedup policy và operator support phải được thiết kế riêng. Bài chỉ giới thiệu phần liên quan để chọn mode, không thay bài học chi tiết về event-time/state.

### 4.6. Query và sink đều phải hỗ trợ mode

Kiểm tra hai tầng:

```text
Query có thể phát mode đó hợp lệ không?
    AND
Sink/connector có thể tiêu thụ mode đó không?
```

Ví dụ non-windowed running count không tự dùng Append chỉ vì sink file hỗ trợ Append. Đổi outputMode thành update cũng không làm built-in file sink hỗ trợ update.

Query bị từ chối ở analysis/start là bằng chứng không tương thích cần sửa thiết kế. Không “chữa” bằng cách xóa checkpoint hoặc hạ cấu hình kiểm tra.


## 5. Chọn sink theo cách dữ liệu được sửa và commit

### 5.1. File sink cho output append hợp lệ

Built-in file sink như Parquet phù hợp cho query phát append rows và một output directory được quản lý. Nó có protocol/metadata commit riêng cho streaming output.

Không hiểu điều đó thành loại duplicate nghiệp vụ: nếu nguồn có hai event khác nhau về offset nhưng cùng event_id và query không deduplicate, chúng vẫn có thể thành hai rows hợp lệ về transport.

Khi dùng file sink:

- Có output path và checkpoint path riêng, ổn định.
- Reader dùng giao diện phù hợp với output/metadata của sink.
- Không ghi thủ công file lạ vào cùng output directory.
- Không đổi sink path trong cùng checkpoint theo ý thích.
- Theo dõi filecount/layout và commit latency.
- Xác nhận mode được hỗ trợ.

### 5.2. Console và memory phục vụ dữ liệu nhỏ để quan sát

Console tiện xem rows phát ra. Memory sink tiện truy vấn một result table nhỏ trong phiên làm việc.

Chúng không phải đích durable để lưu dữ liệu production. Output nhỏ được đưa về/giữ ở phía driver theo cơ chế của sink, nên không dùng để tích lũy dữ liệu vô hạn.

Trong phạm vi Spark 3.5.7, file sink hỗ trợ Append; console hỗ trợ Append/Update/Complete; memory hỗ trợ Append/Complete. [Ma trận sink và output mode](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html#output-sinks).

Không lấy console chạy được Complete làm bằng chứng Parquet cũng chạy được Complete. Không coi memory table còn trong session là bảng kho dữ liệu đã công bố.

### 5.3. Kafka sink là log bản ghi, không tự là bảng upsert

Kafka sink có thể ghi các rows output đã encode thành key/value. Một aggregate Update có thể được phát như các thông điệp phiên bản theo key gate_id.

Nhưng:

- Key xác định cách consumer nhóm/tra cứu, không tự deduplicate mọi lần gửi.
- Một log có thể chứa G1=2 rồi G1=3.
- Consumer phải hiểu row sau thay giá trị trước, nếu contract là current count.
- Cần xử lý replay/out-of-order/version theo thiết kế.
- Chỉ bật key không biến log thành database transaction.

Built-in Kafka sink của Spark 3.5.7 có write semantics at-least-once; duplicate records có thể xảy ra khi retry. [Kafka sink semantics](https://spark.apache.org/docs/3.5.7/structured-streaming-kafka-integration.html#writing-data-to-kafka).

Nếu cần bảng materialized ở downstream, định nghĩa key, version/generation và cách áp dụng cập nhật. Log compaction không là lời hứa mọi reader chỉ thấy một thông điệp trên mỗi key ở mọi thời điểm.

### 5.4. foreachBatch để tích hợp batch writer, với trách nhiệm rõ

`foreachBatch` nhận output DataFrame của một micro-batch và batch_id. Nó cho phép dùng batch APIs để ghi database/table/custom sink. Chỉ hỗ trợ micro-batch, không phải continuous processing. [API foreachBatch](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.foreachBatch.html).

Callback không tự làm sink exactly-once. Một batch có thể được retry khi sink đã ghi một phần hoặc đã ghi xong nhưng query chưa ghi nhận completion.

Thiết kế cần trả lời:

```text
Khóa nghiệp vụ nào được ghi?
Rows là append events, aggregate replacement hay snapshot?
Retry cùng batch có tác động gì?
Batch ledger và dữ liệu có commit atomic không?
Làm gì nếu ghi một phần?
Generation/query identity thay đổi thì batch_id được phân biệt thế nào?
```

Batch_id chỉ có ý nghĩa trong tiến trình/checkpoint/generation của query tương ứng. Sau khi tạo query mới/checkpoint mới, không coi cùng batch_id là cùng dữ liệu của mọi lần chạy.

### 5.5. Cộng delta và gán giá trị tổng là hai protocol

Với Update aggregate, row `G1=3` nghĩa tổng mới là ba. Một upsert dạng:

```text
target[G1].count = 3
```

phù hợp hơn cách:

```text
target[G1].count += 3
```

cho contract replacement.

Ngay cả replacement cũng cần xét retry/partial failure, row version và generation. Một batch cũ từ quá trình replay riêng không được tùy ý đè lên state mới hơn.

Nếu query thực sự phát delta +1, retry phải deduplicate delta hoặc commit idempotently; cộng lại cùng delta vẫn làm tăng sai.

### 5.6. Một mẫu transaction khái niệm cho callback

Pseudocode này mô tả yêu cầu, không phải code kết nối database cụ thể:

```text
BEGIN TRANSACTION

nếu ledger đã có (pipeline_generation, batch_id):
    bỏ qua batch đã commit
ngược lại:
    UPSERT các aggregate rows theo business key
    ghi version/generation phù hợp
    ghi ledger (pipeline_generation, batch_id) là COMMITTED

COMMIT
```

Điều quan trọng là dữ liệu và ledger phải có khả năng commit cùng nhau theo cơ chế sink, hoặc có protocol idempotency khác đã chứng minh. Chỉ ghi ledger trước rồi append data không atomic có thể bỏ mất dữ liệu nếu lỗi giữa hai bước.

Nếu callback dùng Spark task ghi phân tán vào JDBC, một transaction duy nhất mở trên driver không tự bao trùm mọi connection của executor. Cần thiết kế staging/merge/commit hoặc khả năng connector/database phù hợp. Không biến pseudocode thành tuyên bố đã có transaction toàn batch.

### 5.7. Nhiều sink không tự atomic với nhau

Một foreachBatch ghi archive rồi database:

```text
archive commit thành công
→ database lỗi
→ callback thất bại
→ retry
```

Phải xử lý archive đã có dữ liệu và database chưa hoàn tất. Cache batch_df nếu nhiều action có thể giảm computation lặp, nhưng không tạo transaction đa sink.

Hai query độc lập cũng có checkpoint/lag riêng. Khi yêu cầu nhất quán chặt giữa các output, thiết kế publication/đối soát hoặc kiến trúc một nguồn output trung gian phù hợp; không chỉ thêm hai .start() rồi coi chúng cùng commit.

## 6. Trigger: lịch công việc, không phải bảo đảm latency

### 6.1. Default chạy micro-batch sớm nhất có thể

Không đặt trigger rõ, query micro-batch cố chạy batch tiếp theo khi có thể. Đây không phải continuous processing engine chỉ vì code không có processingTime.

Hợp với workload muốn xử lý sớm và đã hiểu overhead/công suất. Nếu mỗi batch rất nhỏ, có thể tạo nhiều scheduling/commit/file overhead.

Không dùng default để tránh quyết định về SLA, nguồn limit và sink capacity.

### 6.2. ProcessingTime đặt nhịp micro-batch

```python
writer.trigger(processingTime="10 seconds")
```

Nếu batch trước hoàn tất nhanh hơn interval, engine có thể chờ nhịp tiếp theo. Nếu batch kéo dài vượt nhịp, batch tiếp theo không được xử lý song song chỉ vì đã đến hạn; nó bắt đầu khi có thể sau batch trước.

Một query micro-batch không tự khởi chạy nhiều batch chồng nhau để đuổi lịch. Đặt một giây trong khi mỗi batch mất 25 giây không tạo 25 batch đồng thời.

API chỉ cho một trigger trong cấu hình writer. [API trigger](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.trigger.html).

### 6.3. Interval và thời gian xử lý tạo các giới hạn khác nhau

Mô hình đơn giản, nguồn đến đều:

```text
lambda = tốc độ input đến, rows/giây
I      = interval, giây
D      = thời gian xử lý batch, giây
B      = rows đọc/hoàn tất một batch
```

Nếu D<I và batch chứa input từ một interval, B gần lambda×I trong điều kiện không backlog. Nhưng source limits, overhead, skew và sink có thể làm khác.

Nếu D>I, công suất bền vững cần xét B/D, không lấy B/I như thể batch vẫn kết thúc theo interval.

Giảm I có thể giảm thời gian chờ khi còn dư công suất, nhưng tăng số lần planning/checkpoint/commit. Tăng I có thể tăng batch size và peak resource hoặc làm freshness tệ hơn. Đo toàn chuỗi input→sink.

### 6.4. AvailableNow cho xử lý hữu hạn theo tiến độ streaming

```python
writer.trigger(availableNow=True)
```

Với source hỗ trợ phù hợp, query xử lý phạm vi dữ liệu sẵn có của lần chạy, có thể qua nhiều micro-batch theo source options, rồi kết thúc.

Một lịch chạy mỗi 15 phút có thể khởi động cùng query/checkpoint để xử lý phần chưa đọc tới. Bản thân AvailableNow không phải scheduler; cần orchestration khởi chạy lại, theo dõi thành công/lỗi và không chạy đồng thời hai instance dùng cùng checkpoint.

Dữ liệu đến sau phạm vi available của lần chạy có thể để lần sau, theo semantics của source/trigger. Không hứa query chạy đến bất kỳ lúc nào tương lai nguồn ngừng phát.

Lợi ích của dùng API streaming ở đây là tiến độ/state/checkpoint và batch incremental theo connector, không phải “chạy mãi”.

### 6.5. Once và AvailableNow không phải cùng số batch

Once chạy một micro-batch rồi kết thúc; ở phạm vi Spark 3.5.7, Once đã được đánh dấu deprecated và tài liệu khuyến khích AvailableNow.

AvailableNow có thể chia backlog thành nhiều batch, giữ mức batch phù hợp source limits. Với stateful event-time query, nó còn có hành vi batch/no-data liên quan watermark theo hỗ trợ engine.

Không suy AvailableNow buộc mọi event-time window phải được đóng: nếu watermark chưa đạt điều kiện cuối, chạy hết input sẵn có không tự làm event time tiến tới vô cực.

Khi quan tâm final windows, cần event-time/watermark contract và bằng chứng output riêng. Việc query terminated thành công không chứng minh mọi cửa sổ nghiệp vụ đã hoàn tất.

### 6.6. Continuous processing là execution mode khác

```python
writer.trigger(continuous="1 second")
```

Trong continuous processing, interval nêu cho checkpoint của engine, không phải một micro-batch mỗi giây.

Mode này có giới hạn source/sink/operator và semantics khác micro-batch; không hỗ trợ mọi aggregate/UDF/foreachBatch của một query bất kỳ. Phạm vi version/runtime cần được xác nhận trước khi chọn.

Không đổi một running count stateful sang continuous chỉ vì muốn latency thấp hơn. Trước hết query/source/sink phải thuộc tập được hỗ trợ, và yêu cầu reliability phải phù hợp.

## 7. Fixture chín sự kiện: output mode thực sự phát gì?

### 7.1. Input theo ba micro-batch đã xác định

Fixture này định nghĩa rõ batch membership để tính output. Đây là mô hình học tập, không khẳng định file/Kafka tự chia đúng các nhóm theo event_time.

| Batch | event_id | gate_id | event_time (UTC) |
|---|---|---|---|
| B1 | e01 | G1 | 2026-06-18T09:00:01Z |
| B1 | e02 | G1 | 2026-06-18T09:00:02Z |
| B1 | e03 | G2 | 2026-06-18T09:00:03Z |
| B2 | e04 | G1 | 2026-06-18T08:59:59Z |
| B2 | e05 | G3 | 2026-06-18T09:00:12Z |
| B2 | e06 | G3 | 2026-06-18T09:00:13Z |
| B3 | e07 | G2 | 2026-06-18T09:00:21Z |
| B3 | e08 | G2 | 2026-06-18T09:00:22Z |
| B3 | e09 | G3 | 2026-06-18T09:00:23Z |

Các event_id duy nhất, gate_id không null và chỉ có ba cổng. Event e04 có event_time cũ hơn một số events B1 nhưng đến ở B2. Query running count của fixture không có watermark/window và vẫn tính e04.

Không có duplicate nghiệp vụ/retry trong bảng input. Phân tích retry sink là tình huống bổ sung riêng.

### 7.2. Query archive: Append giữ chín raw events

```text
Q_archive = project event_id, gate_id, event_time
output mode = Append
```

Mỗi batch phát ba rows mới. Sau B3, output logic có chín event_id.

Update của query không aggregate đơn giản này có thể có output tương đương Append, nhưng Append diễn đạt rõ hợp đồng event log. Complete không là lựa chọn để phát toàn bộ raw stream đang tăng vô hạn trong query này.

### 7.3. Query count: bảng kết quả thay đổi qua từng batch

```text
Q_counts = groupBy(gate_id).count()
```

Bảng kết quả logic:

| Sau batch | G1 | G2 | G3 | Tổng lượt hiện tại |
|---|---:|---:|---:|---:|
| B1 | 2 | 1 | Chưa có row | 3 |
| B2 | 3 | 1 | 2 | 6 |
| B3 | 3 | 3 | 3 | 9 |

Chưa có G3 sau B1 khác một row G3=0 được query phát ra. Nếu dashboard muốn hiển thị cả cổng chưa có lượt, đó là quy tắc fill/dimension của consumer/query riêng.

### 7.4. Update phát row được sửa, giá trị là tổng mới

| Batch | Output Update |
|---|---|
| B1 | (G1,2), (G2,1) |
| B2 | (G1,3), (G3,2) |
| B3 | (G2,3), (G3,3) |

Tổng số rows **phát qua ba batch** là sáu. Tổng giá trị count nếu cộng tất cả thông điệp update là:

```text
2 + 1 + 3 + 2 + 3 + 3 = 14
```

14 không phải số lượt vào. Sau khi áp replacement theo gate_id, bảng cuối có G1=3,G2=3,G3=3 và tổng chín.

B2 không phát G2=1 vì row đó không đổi. Sink phải giữ giá trị đã có, không xóa các cổng vắng mặt trong update batch.

### 7.5. Complete phát toàn bảng mỗi lần

| Batch | Output Complete |
|---|---|
| B1 | (G1,2), (G2,1) |
| B2 | (G1,3), (G2,1), (G3,2) |
| B3 | (G1,3), (G2,3), (G3,3) |

Có `2+3+3=8` rows được phát, biểu diễn ba snapshot.

Nếu append tất cả vào một bảng rồi SUM(count):

```text
3 + 6 + 9 = 18
```

18 cũng không phải số lượt vào. Muốn lưu lịch sử snapshot, gắn snapshot/batch identity và query một snapshot hợp lệ. Muốn bảng current, cần replacement/upsert protocol phù hợp.

Complete batch B2 có G2=1 mặc dù không có sự kiện G2 mới. Đây là khác biệt rõ với Update.

### 7.6. Append cho running count này không hợp lệ

Q_counts không có window/watermark để một total theo cổng trở thành row bất biến cuối cùng. G1 có thể còn tăng khi event mới tới.

Không chọn Append trực tiếp cho aggregate này rồi mong chỉ phát “cổng mới”. Đó không phải semantics của running count append.

Các lựa chọn đúng theo nhu cầu có thể là:

- Update với sink/upsert consumer hiểu tổng mới theo khóa.
- Complete với sink/consumer xử lý snapshot toàn bảng.
- Đổi query sang cửa sổ có finality khi yêu cầu nghiệp vụ thực sự là total theo cửa sổ, rồi kiểm tra mode/sink.
- Lưu raw append trước và xây serving layer riêng.

Đổi sang window không là mẹo sửa lỗi miễn phí: nó thay grain từ gate_id sang gate_id/window và thay khi nào kết quả có mặt.

### 7.7. Một replay của B2 ở callback

Giả sử Update callback của B2 đã ghi G1=3,G3=2 vào database, nhưng thất bại trước khi query xác nhận batch hoàn tất. Lần retry gửi lại cùng rows theo batch identity ổn định và query xác định.

- Gán lại count=3/count=2 có thể idempotent về giá trị trong phạm vi đó.
- Cộng thêm 3/2 một lần nữa làm sai tổng.
- Ghi append lịch sử cần dedup transaction identity hoặc version contract.
- Ledger tách rời data không atomic vẫn có khoảng lỗi.
- Một checkpoint mới/generation mới phải được phân biệt.

Tình huống này là lý do chọn sink/commit protocol cùng lúc với output mode. Mode đúng về query chưa đủ để output đúng khi lỗi.


## 8. Dung lượng xử lý và trigger trong một tình huống tải lớn

### 8.1. Một batch vượt interval không có nghĩa nhiều batch chạy song song

Tình huống độc lập với fixture chín events:

```text
Nguồn Kafka đến đều:       5.000 events/giây
Source cap:               120.000 offsets/batch
ProcessingTime:           10 giây
Batch luôn đầy khi backlog
Thời gian xử lý/commit:    30 giây/batch
Một input offset tạo một event trong mô hình
```

Công suất khi đã luôn bận:

```text
120.000 / 30 = 4.000 events/giây
```

Input tới 5.000/giây, nên backlog tăng xấp xỉ:

```text
5.000 - 4.000 = 1.000 events/giây
= 60.000 events/phút
```

Mô hình bỏ qua biến động/overhead bổ sung; thực tế có thể tệ hơn hoặc thay đổi theo batch.

Không dùng `120.000 / 10 = 12.000` làm throughput thực. Batch mất 30 giây và không hoàn tất mỗi 10 giây.

### 8.2. Giảm interval chưa giải quyết thiếu công suất

Đổi interval xuống hai giây không làm source/sink tự nhanh hơn. Khi batch trước chưa xong, query vẫn không bắt đầu batch mới như một job chạy chồng.

Các hướng điều tra có căn cứ:

- Thời gian nằm ở source fetch, transform/state hay sink commit?
- Có partition/key skew hoặc thiếu task slots không?
- Batch cap/tài nguyên có phù hợp row width/state không?
- Sink có chịu được throughput hoặc số transaction không?
- Có thể tối ưu code/connector/layout/state theo bằng chứng?
- Source retention còn đủ cho backlog/downtime không?

Không chỉ tăng cap để “ăn hết” backlog. Batch lớn hơn có thể tăng memory, task tail và thời gian retry. Một phương án tốt cần tăng năng lực hoàn tất bền vững hoặc giảm input theo hợp đồng hợp lệ.

### 8.3. Retention phải tính cả bắt kịp, không chỉ downtime

Nếu query dừng 20 phút ở 5.000 events/giây, backlog mới theo mô hình là:

```text
20 × 60 × 5.000 = 6.000.000 events
```

Nếu sau restart công suất vẫn 4.000/giây trong khi nguồn tiếp tục 5.000/giây, query không thể bắt kịp; backlog còn tăng.

Để xóa backlog, cần công suất xử lý lớn hơn tốc độ đến trong khoảng catch-up, hoặc một phương án giảm/phân luồng input đúng hợp đồng. Retention phải đủ cho event cũ nhất tới lúc được xử lý, không chỉ 20 phút query bị dừng.

Checkpoint ghi tọa độ tiến độ nhưng không giữ lại mọi message đã bị source xóa do retention. Nếu offset cần đọc không còn, cần xử lý như sự cố dữ liệu theo policy; không tắt kiểm tra mất dữ liệu rồi tuyên bố đã phục hồi đầy đủ.

### 8.4. AvailableNow có thể chia một backlog hữu hạn

Một fixture khác:

```text
Backlog sẵn tại thời điểm chạy: 480.000 events
Source chia đúng:              120.000 events/data batch
Mỗi data batch:                18 giây
Query stateless append
Không cần no-data batch thêm trong mô hình
Không tính startup/overhead khác
```

Có bốn data batches và tổng phần xử lý/commit theo mô hình là:

```text
ceil(480.000 / 120.000) = 4
4 × 18 = 72 giây
```

Đây là mô hình để ước lượng, không phải SLA. Với stateful query có watermark, có thể có công việc/batch không input để state/output tiến triển theo engine.

Không gắn processingTime đồng thời với AvailableNow để tạo một trigger lai. Chọn một trigger được hỗ trợ, rồi dùng source limits/orchestration theo mục tiêu.

## 9. Lab local: file source, append Parquet và AvailableNow

### 9.1. Mục tiêu và phạm vi

Lab tạo đúng chín events ở phần 7 trong ba file JSON hoàn chỉnh. Hai query đọc độc lập cùng input:

1. Archive dùng Append, file sink Parquet và checkpoint archive.
2. Counts dùng Complete và foreachBatch quan sát các snapshot nhỏ, checkpoint counts riêng.

Sau đó restart archive cùng checkpoint/output path mà không thêm file, để kiểm tra output vẫn chín event_id trong điều kiện bình thường của lab.

Lab không mô phỏng failure injection, Kafka retention hay database transaction. Nó không chứng minh recovery đầy đủ hoặc exactly-once cho mọi sink.

### 9.2. Môi trường và cách chạy

Dùng PySpark classic 3.5.7 cùng Java tương thích, local process riêng. Không cần Kafka hay connector bên ngoài.

Code tạo file trong TemporaryDirectory do nó sở hữu. Các query được chờ hoàn tất hoặc stop trước khi dọn thư mục. Trong cluster thật, không dùng directory local tạm làm checkpoint/output bền vững.

Không lấy timeout 60 giây của lab làm SLA. Nếu máy cần lâu hơn, điều chỉnh khi tự chạy và ghi đúng trạng thái; một timeout không đồng nghĩa query đã lỗi ngữ nghĩa.

### 9.3. Code đầy đủ

```python
import json
import tempfile
from pathlib import Path

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-stream-source-sink-trigger-mode")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.session.timeZone", "UTC")
    .getOrCreate()
)

event_schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("gate_id", StringType(), True),
    StructField("event_time", StringType(), True),
])

# Batch membership của fixture dùng cho lý thuyết.
# File discovery trong lab không được giả định đi theo event_time.
groups = [
    [
        ("e01", "G1", "2026-06-18T09:00:01Z"),
        ("e02", "G1", "2026-06-18T09:00:02Z"),
        ("e03", "G2", "2026-06-18T09:00:03Z"),
    ],
    [
        ("e04", "G1", "2026-06-18T08:59:59Z"),
        ("e05", "G3", "2026-06-18T09:00:12Z"),
        ("e06", "G3", "2026-06-18T09:00:13Z"),
    ],
    [
        ("e07", "G2", "2026-06-18T09:00:21Z"),
        ("e08", "G2", "2026-06-18T09:00:22Z"),
        ("e09", "G3", "2026-06-18T09:00:23Z"),
    ],
]
expected_events = sorted(
    event
    for group in groups
    for event in group
)


def wait_for_finish(query):
    try:
        if not query.awaitTermination(60):
            raise TimeoutError("Lab query did not terminate within 60 seconds")
    finally:
        if query.isActive:
            query.stop()


with tempfile.TemporaryDirectory(prefix="stream-options-lab-") as root_dir:
    root = Path(root_dir)
    input_dir = root / "input"
    publish_dir = root / "publish"
    output_dir = root / "archive"
    archive_cp = root / "checkpoint-archive"
    counts_cp = root / "checkpoint-counts"

    input_dir.mkdir()
    publish_dir.mkdir()

    # Ghi xong ngoài input dir rồi publish file local hoàn chỉnh.
    # Mỗi tên đích là mới, không sửa file đã publish.
    for index, group in enumerate(groups, start=1):
        records = [
            {
                "event_id": event_id,
                "gate_id": gate_id,
                "event_time": event_time,
            }
            for event_id, gate_id, event_time in group
        ]
        temporary_file = publish_dir / f"part-{index:02d}.tmp"
        final_file = input_dir / f"part-{index:02d}.json"

        temporary_file.write_text(
            "\n".join(json.dumps(row) for row in records) + "\n",
            encoding="utf-8",
        )
        temporary_file.replace(final_file)

    def build_events():
        parsed = (
            spark.readStream
            .schema(event_schema)
            .option("maxFilesPerTrigger", 1)
            .json(input_dir.as_uri())
            .withColumn("event_time", F.to_timestamp("event_time"))
        )
        return parsed.where(
            F.col("event_id").isNotNull()
            & F.col("gate_id").isin("G1", "G2", "G3")
            & F.col("event_time").isNotNull()
        ).select("event_id", "gate_id", "event_time")

    def start_archive():
        return (
            build_events()
            .writeStream
            .format("parquet")
            .outputMode("append")
            .option("path", output_dir.as_uri())
            .option("checkpointLocation", archive_cp.as_uri())
            .trigger(availableNow=True)
            .start()
        )

    archive_query = start_archive()
    wait_for_finish(archive_query)
    print("Archive last progress:", archive_query.lastProgress)

    archived = spark.read.parquet(output_dir.as_uri())
    actual_events = sorted(
        (
            row["event_id"],
            row["gate_id"],
            row["time_text"],
        )
        for row in archived.select(
            "event_id",
            "gate_id",
            F.date_format(
                "event_time", "yyyy-MM-dd'T'HH:mm:ss'Z'"
            ).alias("time_text"),
        ).collect()
    )
    assert actual_events == expected_events

    # Không thêm file: cùng logic, input, output và checkpoint.
    resumed_archive = start_archive()
    wait_for_finish(resumed_archive)

    after_restart = spark.read.parquet(output_dir.as_uri())
    assert after_restart.count() == 9
    assert after_restart.select("event_id").distinct().count() == 9

    # Query counts có checkpoint riêng và đọc input từ đầu.
    snapshots = []

    def observe_snapshot(batch_df, batch_id):
        # Chỉ tối đa 3 cổng của fixture nhỏ, nên collect bị giới hạn.
        values = {
            row["gate_id"]: row["count"]
            for row in batch_df.collect()
        }
        if values:
            snapshots.append((batch_id, values))
        print("Complete snapshot:", batch_id, sorted(values.items()))

    counts_query = (
        build_events()
        .groupBy("gate_id").count()
        .writeStream
        .outputMode("complete")
        .foreachBatch(observe_snapshot)
        .option("checkpointLocation", counts_cp.as_uri())
        .trigger(availableNow=True)
        .start()
    )
    wait_for_finish(counts_query)

    assert snapshots
    assert snapshots[-1][1] == {"G1": 3, "G2": 3, "G3": 3}
    print("Final counts:", snapshots[-1][1])

    # Tất cả query đã kết thúc/stop trước khi TemporaryDirectory dọn.
    # Không dùng lại DataFrame từ output_dir sau scope này.
```

Bài cung cấp code và kết quả kỳ vọng để tự chạy; chưa thực thi code trên một Spark installation cụ thể trong quá trình soạn.

### 9.4. Điều code cố ý kiểm tra

- File source có schema explicit.
- Payload timestamp được parse, timezone session là UTC.
- Append kết hợp đúng với query stateless và file sink.
- AvailableNow tự kết thúc sau phạm vi sẵn có phù hợp source.
- MaxFilesPerTrigger cho phép chia công việc theo file.
- Restart archive giữ cùng checkpoint/output identity.
- Aggregate Complete đi qua callback hiểu snapshot, không cố ghi Complete bằng built-in Parquet sink.
- Hai query độc lập có hai checkpoint.
- Callback thu tối đa ba rows theo miền gate_id hữu hạn.
- Cleanup chờ query hoàn tất.

Dữ liệu input của lab đều hợp lệ. Predicate validation không âm thầm loại một lỗi thực cần báo; trong pipeline thật cần quarantine/metrics theo policy.

### 9.5. Điều không được suy từ lab

Không bảo đảm snapshot giữa của counts trùng đúng B1/B2/B3 trong bảng lý thuyết. File discovery/batch selection có ordering riêng; code không yêu cầu xử lý file theo event_time hoặc số thứ tự tên.

Kết quả cuối vẫn phải G1=G2=G3=3 vì cả ba file được xử lý, không có window/late-drop và mọi event_id duy nhất.

Danh sách snapshots nằm trong memory driver chỉ để quan sát local. Nó không phải batch ledger durable, không chống retry hay driver restart cho một hệ production.

Archive restart không thêm file và chạy thành công chỉ kiểm tra trường hợp bình thường. Nó chưa thử lỗi giữa write/commit, file mất, checkpoint hỏng hoặc logic thay đổi.

### 9.6. Cách thử Update riêng

Trong một lần chạy lab độc lập, có thể thay counts query từ Complete sang Update và dùng checkpoint **mới** cho thí nghiệm khác.

Callback phải áp các rows nhận được theo gate_id vào một current-state dictionary của lab, không thay toàn dictionary bằng rows của batch vì cổng không đổi sẽ vắng mặt.

Pseudocode local:

```text
với mỗi (gate_id, count) trong batch output:
    current[gate_id] = count
```

Không coi dictionary này là sink production. Trong database thật cần protocol ghi/retry/version phù hợp như phần 5.

Không đổi output mode/state contract trên checkpoint đang có để tùy tiện thử các biến thể rồi giải thích lỗi như lỗi dữ liệu. Mỗi thí nghiệm logic khác có identity và cleanup riêng.

## 10. Checkpoint là một phần của lựa chọn source và sink

### 10.1. Query identity cần có owner

Checkpoint streaming giữ thông tin tiến độ/state phù hợp query; nó khác DataFrame batch checkpoint dùng để cắt lineage.

Mỗi query cần checkpoint riêng, storage phù hợp với driver/executors và lifecycle deployment. Không để hai instance chạy đồng thời ghi vào cùng checkpoint.

Ghi nhận mapping:

```text
pipeline/query identity
↔ source subscription/path
↔ transformation/state contract
↔ sink identity/path/topic/table
↔ checkpoint location
↔ generation và code/config revision
```

Nếu chỉ lưu “job name” mà không mapping này, replay/migration rất dễ ghi sai phạm vi.

### 10.2. Restart khác tạo query mới

Restart cùng checkpoint là yêu cầu resume tiến độ/state tương thích.

Tạo checkpoint mới là một query/generation mới theo nghĩa vận hành. Nó có thể đọc lại dữ liệu tùy source starting policy và ghi lại sink. Việc đó cần kế hoạch xử lý replay, duplicate và đối soát.

Không xóa checkpoint chỉ để query đọc lại rồi gọi đó là restart không mất dữ liệu. Source có thể không còn dữ liệu cũ; sink có thể nhận lại events đã có.

### 10.3. Thay source/sink/state phải có kế hoạch migration

Không mặc định mọi thay đổi đều tương thích checkpoint:

- Subscription source hoặc path thay đổi.
- Sink path/topic/table thay đổi.
- Schema key/stateful operator thay đổi.
- Grouping/window/dedup semantics thay đổi.
- Runtime/connector/state store thay đổi.

Kiểm tra khả năng phục hồi của đúng phiên bản/connector trước deploy. Nếu cần query mới, thiết kế điểm bắt đầu, vùng output, backfill, đối soát và cutover rõ.

Một thay trigger interval có thể là thay vận hành khác với đổi grouping key; không dùng một quy tắc “đổi gì cũng xóa checkpoint” cho cả hai.

### 10.4. Query thành công không tự chứng minh dữ liệu đầy đủ

Cần xác nhận source range đã đọc, event/schema validity, số rows được chọn/loại, sink commits và business totals.

Một batch có zero input có thể hợp lệ. Một query đang active có thể không tiến triển; active không bằng healthy.

Nếu source data bị retention xóa hoặc malformed rows bị drop ngoài policy, query có thể không tạo được dataset đầy đủ theo nghiệp vụ dù hệ thống không báo lỗi theo kỳ vọng người vận hành.

## 11. Quan sát đủ để điều chỉnh cấu hình

### 11.1. Lưu tiến độ theo query và batch

Các thông tin nên được gắn với cùng execution:

```text
query id/run identity
batch_id và timestamp
source start/end offsets hoặc file progress phù hợp
numInputRows
batch duration và các phần thời gian có liên quan
input/processed rates theo định nghĩa metric
state rows/bytes/watermark nếu có
sink status/commit và output count nếu công bố
exception/restart/retry
business validation
```

Metric inputRow/processedRate không phải trực tiếp số lượt nghiệp vụ distinct sau validation/dedup. Một offset có thể parse thành nhiều rows hoặc bị loại theo query.

Nếu sink không công bố output metric, ghi unknown/not observed. Không điền 0 rồi kết luận không có output.

### 11.2. Latency phải đo tại consumer boundary

Trigger 10 giây gồm một phần thời gian chờ, còn full freshness có thể gồm:

```text
producer/upstream delay
+ source visibility/fetch
+ backlog wait
+ trigger scheduling
+ query processing/state
+ sink write/commit
+ serving/read refresh
```

Các phần có thể chồng/khác định nghĩa; mô hình dùng để xác định boundary, không cộng mọi timer UI tùy ý.

Chọn một phép đo freshness phù hợp: event timestamp tới serving visibility, hoặc source ingest time tới sink commit. Nếu event_time của producer sai clock, công bố giới hạn trước khi dùng làm SLA.

### 11.3. Khi trigger bị lỡ nhịp

Đặt câu hỏi theo bằng chứng:

| Dấu hiệu | Điều cần kiểm tra |
|---|---|
| Batch duration thường vượt interval | Throughput/limit/state/sink có quá tải không? |
| Backlog tăng nhưng CPU không cao | Sink/network/skew/scheduling có giới hạn không? |
| Nhiều batch rất nhỏ, nhiều file | Interval/source limits/file layout và commit overhead |
| Complete output phình lớn | Cardinality result table và nhu cầu snapshot |
| Update sink nhận nhiều lần cùng key | Có phải phiên bản tổng/retry đúng contract không? |
| Raw append ít hơn input | Parse/filter/dedup/window và metric scope |
| AvailableNow kết thúc nhưng window chưa có output | Watermark/finality có đạt chưa? |

Không giải mọi trường hợp bằng giảm interval. Cũng không đổi output mode chỉ để giảm metric mà chưa bảo toàn semantics.

### 11.4. Một bản ghi quyết định giúp deploy dễ kiểm tra

Có thể viết:

```text
Source và replay/retention contract:
Input schema/business key:
Transform/state/event-time contract:
Sink và khả năng commit/idempotency:
Output mode + consumer interpretation:
Trigger + lý do:
Source admission limits:
Checkpoint/generation/owner:
Latency boundary và throughput assumptions:
Malformed/duplicate/late-data policy:
Expected output và reconciliation:
Restart/replay/migration plan:
Các giới hạn còn chưa kiểm chứng:
```

Ví dụ Q_archive có thể chọn Kafka→parse/project→Append→file sink, ProcessingTime 10 giây, checkpoint riêng. Q_counts chọn cùng source nhưng Update→sink replacement theo gate, với state và retry protocol riêng.

Đó là một thiết kế cần được triển khai/kiểm tra trong connector thực, không phải chỉ bốn chuỗi option đủ bảo đảm kết quả.

## 12. Các tổ hợp thường gặp và điều kiện đi kèm

| Nhu cầu | Tổ hợp đáng xem xét | Điều cần kiểm tra |
|---|---|---|
| Lưu event log đã chuẩn hóa | Replayable source + stateless transform + Append + durable sink | Duplicate nghiệp vụ, commit, schema và retention |
| Dashboard tổng hiện tại theo key | Aggregate + Update + upsert/version-aware sink | Total replacement, retry, state growth |
| Bảng tổng nhỏ cần snapshot đầy đủ | Aggregate + Complete + sink/consumer hiểu snapshot | Chi phí toàn bảng, replacement/atomic visibility |
| Kết quả window bất biến sau trễ cho phép | Window/watermark query + Append + sink tương thích | Finality, late data và thời điểm phát |
| Ingest theo lịch, xử lý backlog rồi dừng | Source hỗ trợ + AvailableNow + checkpoint ổn định | Scheduler, batch limits, source range, không overlap |
| Debug vài row | Console hoặc memory theo mode hỗ trợ | Giới hạn dữ liệu/driver, không làm kho durable |
| Database/custom writer | foreachBatch trong micro-batch | Transaction/idempotency, partial write và business key |
| Yêu cầu latency cực thấp | Đánh giá continuous khi query/source/sink hỗ trợ | Operator limits, semantics và observability |

Không chọn chỉ theo “nhanh nhất”. Một sink chấp nhận rows nhưng hiểu sai Update totals tạo dữ liệu sai nhanh hơn.

## 13. Bài tập tự làm

Bài 1–5 và 8 dùng fixture/lý thuyết; bài 6 dùng mô hình tải phần 8; bài 7 dùng lab. Các biến thể độc lập.

### Bài 1 — Chọn output mode và sink

Chọn một hướng thiết kế cho:

1. Lưu từng sự kiện cổng vào lake, query không aggregate.
2. Dashboard running count từng gate, cần hiện cập nhật sớm.
3. Bảng tổng ba cổng nhỏ, consumer cần snapshot đầy đủ.
4. Ghi running count không window trực tiếp bằng built-in Parquet sink.

Trường hợp 4 có phải chỉ cần thêm outputMode("update") là giải quyết không?

### Bài 2 — Tính output Update

Dùng B1/B2/B3 ở phần 7:

1. Liệt kê rows Update từng batch.
2. Có bao nhiêu rows được phát?
3. Vì sao cộng count của tất cả rows nhận được ra 14?
4. B2 không có G2 trong output thì sink phải làm gì với G2=1 đã lưu?

### Bài 3 — Tính output Complete

1. Liệt kê snapshots Complete sau từng batch.
2. Có bao nhiêu rows được phát tổng cộng?
3. Nếu append mọi snapshot rồi SUM(count), kết quả là bao nhiêu?
4. Muốn lưu lịch sử snapshots phải thêm contract gì để không cộng nhầm?

### Bài 4 — Source và checkpoint

Một query Kafka resume cùng checkpoint, nhưng người vận hành đổi startingOffsets từ latest sang earliest và mong đọc lại toàn topic.

Nêu vấn đề. Nếu tạo checkpoint mới để replay, cần xem ít nhất ba điều gì? Có thể dùng gate_id thay event_id để deduplicate mọi lượt vào không?

### Bài 5 — Retry sink

B2 Update đã ghi G1=3,G3=2 nhưng callback lỗi trước completion. Retry nhận lại cùng batch output xác định.

1. So tác động của assignment count=new_total với count+=new_total.
2. Batch ledger ghi riêng trước data có đủ atomic không?
3. Vì sao batch_id cần được đặt trong query/generation identity?
4. Cache batch_df có làm hai sink commit atomic không?

### Bài 6 — Trigger và capacity

Dùng λ=5.000 events/giây, cap=120.000, D=30 giây, interval=10 giây:

1. Công suất khi backlog luôn có?
2. Backlog tăng bao nhiêu events/phút?
3. Đổi interval còn hai giây có tự giải quyết không?
4. Downtime 20 phút tạo thêm bao nhiêu events?
5. Với AvailableNow stateless backlog 480.000, chia đúng 120.000/batch, mỗi batch18 giây và bỏ overhead, cần mấy data batches và bao lâu?

### Bài 7 — Đọc giới hạn của lab

1. Vì sao dùng checkpoint archive và counts riêng?
2. Có được khẳng định file part-01 luôn được xử lý trước part-02 theo event_time không?
3. Restart archive cùng checkpoint không thêm file kiểm tra được gì và chưa kiểm tra gì?
4. Danh sách snapshots trong driver có phải transaction ledger production không?
5. Vì sao phải chờ query hoàn tất trước dọn TemporaryDirectory?

### Bài 8 — Event time, mode và deployment

Một running count chuyển sang window một phút, watermark hai phút và Append. Người viết cho rằng đây chỉ là đổi cách ghi và AvailableNow kết thúc thì mọi window chắc chắn có kết quả cuối.

Nhận xét hai kết luận. Nếu query mới có state/grain khác, có nên tùy ý dùng lại checkpoint cũ không? Cuối cùng, trigger một giây có chứng minh freshness end-to-end một giây không?

## 14. Hướng dẫn tự đối chiếu

### Bài 1

1. Append với sink durable hỗ trợ event-log rows và commit phù hợp.
2. Update với sink/consumer hiểu replacement theo gate_id, có retry/version contract.
3. Complete với sink/consumer hiểu full snapshot; chi phí nhỏ theo ba cổng trong fixture.
4. Không tương thích trực tiếp: query running count không window không phát final Append, built-in file sink không hỗ trợ Update để sửa row.

Có thể chọn serving sink phù hợp hoặc lưu raw append rồi tính/ghi tổng bằng kiến trúc khác. Không đổi một option để che hai tầng không tương thích.

### Bài 2

```text
B1: G1=2, G2=1
B2: G1=3, G3=2
B3: G2=3, G3=3
```

Có sáu rows. Cộng tất cả count ra 14 vì các giá trị là totals tại các thời điểm, không phải delta.

Sau B2, G2 vẫn bằng một. Sink chỉ cập nhật keys có mặt, không xóa key vắng trong update batch. Bảng cuối là ba cổng mỗi cổng ba lượt, tổng chín.

### Bài 3

```text
B1: {G1:2, G2:1}
B2: {G1:3, G2:1, G3:2}
B3: {G1:3, G2:3, G3:3}
```

Có 2+3+3=8 rows qua ba lần phát. Tổng count của mọi snapshot là 3+6+9=18, không phải chín lượt vào.

Lịch sử snapshot cần identity/version của snapshot, cách commit/đọc một snapshot nhất quán và quy tắc chọn snapshot. Không SUM nhiều snapshots như raw events.

### Bài 4

Resume dùng checkpoint progress, startingOffsets không là lệnh replay của query đó.

Query/generation mới cần xem source retention/range còn đọc được, sink có nhận lại dữ liệu an toàn không, checkpoint/output identity, schema/logic revision và đối soát/cutover.

Gate_id không định danh lượt: nhiều lượt thật cùng cổng. Dedup theo gate_id sẽ làm mất dữ liệu nghiệp vụ. Dùng business event identity và policy phù hợp.

### Bài 5

Assignment lại G1=3/G3=2 có thể giữ cùng giá trị ở phạm vi retry xác định. Cộng thêm totals làm tăng sai. Vẫn cần version/order/generation và xử lý partial writes đúng sink.

Ledger ghi riêng không atomic với data có thể gây bỏ mất hoặc ghi trùng tùy thời điểm lỗi. Cần commit protocol đã chứng minh.

Batch_id có thể được tái sử dụng về số trong query/checkpoint mới, nên ledger key cần namespace/generation ổn định đúng phạm vi.

Cache giảm recompute nếu dùng nhiều action, không tạo transaction đa sink.

### Bài 6

```text
Capacity = 120.000 / 30 = 4.000 events/giây
Backlog growth = 5.000 - 4.000 = 1.000/giây
               = 60.000/phút
Downtime input = 20 × 60 × 5.000 = 6.000.000 events
```

Interval hai giây không tự tăng năng lực hoàn tất vì batch vẫn mất 30 giây và không chồng nhau trong query micro-batch này.

AvailableNow fixture có `480.000 / 120.000 = 4` data batches, phần xử lý theo mô hình `4×18=72` giây. Đây chưa gồm startup/overhead và không phải mọi query stateful đều chỉ có đúng bốn batches.

### Bài 7

Hai query có output/state/progress khác nhau nên checkpoint riêng. Chúng không có transaction chung chỉ vì cùng source.

Không suy ordering theo tên hoặc event_time; code chỉ kiểm tra kết quả cuối. Fixture B1/B2/B3 ở lý thuyết đã định nghĩa membership để minh họa mode, không bảo đảm discovery order của lab.

Restart bình thường kiểm tra không đọc lại file đã ghi nhận và output vẫn đúng chín event_id trong điều kiện đã cho. Chưa thử failures, source loss, checkpoint corruption hoặc migration.

Snapshots là memory observation nhỏ, mất khi driver mất và không chống retry; không là durable ledger.

Dọn directory trước completion có thể xóa input/output/checkpoint đang được query dùng. Lab stop/chờ trước cleanup để lifecycle phù hợp.

### Bài 8

Window đổi grain sang gate/window và watermark đổi thời điểm finality/late-data policy; đó là thay logic, không chỉ cách ghi.

AvailableNow xử lý input sẵn có không tự đẩy event time tới vô cực. Window chưa đạt điều kiện watermark có thể chưa phát final rows.

State/grain thay đổi cần kiểm tra compatibility/migration của đúng runtime/connector; không tự dùng checkpoint cũ hoặc xóa nó ngoài kế hoạch.

Trigger một giây không chứng minh full freshness một giây. Source delay, backlog, processing, commit và serving refresh đều có thể thêm thời gian.

## 15. Chốt thiết kế quanh cách consumer hiểu dữ liệu

Một thiết kế rõ nối được bốn câu trả lời:

```text
Source nào và replay đến đâu?
Sink nào và commit/retry thế nào?
Trigger nào và công suất/latency được đo ở đâu?
Output mode nào và row gửi đi mang nghĩa gì?
```

Với sự kiện cổng, archive append và dashboard running count là hai sản phẩm dữ liệu có semantics khác nhau. Chọn đúng tổ hợp, checkpoint identity và giao thức sink giúp query có thể chạy, restart và đối soát được theo cùng hợp đồng.
