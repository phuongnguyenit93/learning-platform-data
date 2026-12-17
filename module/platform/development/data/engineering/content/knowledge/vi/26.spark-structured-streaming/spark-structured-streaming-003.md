# Quản lý checkpoint location, offset và trạng thái truy vấn

Một truy vấn Structured Streaming cần nhớ nhiều hơn “đã đọc đến đâu”. Sau khi dừng hoặc gặp lỗi, nó còn phải biết batch nào đã hoàn tất, trạng thái tổng hợp nào thuộc phiên bản đó và dữ liệu đích đã được ghi theo cơ chế nào. Chỉ khởi động lại cùng mã không đủ để tái lập các thông tin này.

**Checkpoint là một phần dữ liệu vận hành của truy vấn**, gắn với lịch sử xử lý và hợp đồng khôi phục. Quản lý đúng checkpoint giúp luồng thu thập và biến đổi của kho dữ liệu/lakehouse tiếp tục có kiểm soát; quản lý sai có thể làm đọc lại, bỏ sót hoặc khôi phục trạng thái không tương thích.

Bài dùng **Spark/PySpark 3.5.6**, chủ yếu là **micro-batch với cơ chế theo dõi tiến độ đồng bộ thông thường**. Continuous processing, asynchronous progress tracking và connector riêng có bảo đảm/giới hạn khác; không áp máy móc mô hình của bài cho chúng. Mọi đoạn mã và kịch bản kiểm tra bên dưới là **ví dụ giảng dạy chưa được thực thi**.

## 1. Ba ý nghĩa khác nhau của “trạng thái”

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Tiến độ nguồn | Truy vấn cần xử lý phần dữ liệu nào? | Offset theo topic–partition của Kafka |
| State dữ liệu | Operator cần nhớ gì giữa các batch? | Tổng/count theo region, khóa đã thấy trong dedup |
| Trạng thái chạy | Lần thực thi hiện tại có đang hoạt động không? | isActive, status, exception, progress |

Một query không có aggregate vẫn cần tiến độ để tránh tự ý đọc lại nguồn khi restart. Ngược lại, với query có state, chỉ biết offset mà mất tổng trước đó không đủ để tiếp tục đúng.

Ví dụ: sau batch đầu, tổng north=120. Nếu restart chỉ đọc dữ liệu mới north=50 nhưng không khôi phục state, kết quả có thể thành 50 thay vì 170. Nếu đọc lại cả dữ liệu cũ nhưng cộng vào một sink đã giữ tổng cũ, kết quả lại có thể bị nhân đôi.

Người vận hành phải xác định phần nào được lưu trong checkpoint, phần nào thuộc nguồn và phần nào do sink chịu trách nhiệm.

## 2. Checkpoint lưu gì và không thay thế điều gì?

Structured Streaming dùng checkpoint để khôi phục tiến độ cùng state cần thiết của truy vấn. Cấu hình được đặt trên writer khi khởi chạy; xem [Recovering from Failures with Checkpointing, Spark 3.5.6](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html#recovering-from-failures-with-checkpointing).

Có thể phân nhóm thông tin theo vai trò:

| Nhóm | Vai trò |
|---|---|
| Metadata truy vấn | Nhận diện lịch sử truy vấn |
| Offset log | Ghi ranh giới dữ liệu được chọn cho batch |
| Commit log | Đánh dấu batch đã hoàn tất theo giao thức của engine |
| Metadata nguồn | Thông tin riêng phục vụ khả năng tiếp tục của source |
| State store | Các phiên bản trạng thái của operator có state |
| Metadata batch | Một số thông tin thời gian, watermark và cấu hình liên quan |

Đây là mô hình chức năng, không phải định dạng file API để ứng dụng tự ghi. Với một số checkpoint có thể quan sát các thư mục như offsets, commits, sources và state; không phải mọi query đều có tất cả, và bố trí chi tiết phụ thuộc phiên bản/provider.

Không dùng một file trong offsets như một “con trỏ tùy ý” để sửa bằng tay. Không xóa commits để ép chạy lại một khoảng mà không xét state và sink. Nội dung checkpoint có quan hệ giữa nhiều phần.

Checkpoint không thay thế:

- Dữ liệu gốc mà source cần để replay.
- Các file/bảng đích hoặc metadata commit của sink.
- Artifact, schema và dependency của ứng dụng.
- Cấu hình triển khai bên ngoài đã cấp tài nguyên.
- Hồ sơ quan sát dài hạn và runbook vận hành.
- Giao dịch cho một API hoặc cơ sở dữ liệu tùy ý do mã người dùng gọi.

Một checkpoint còn nguyên nhưng Kafka đã xóa offset cần đọc vẫn không tạo lại được dữ liệu đó. Một checkpoint còn nguyên nhưng đầu ra bị xóa cũng không tự đảm bảo backfill toàn bộ phần đã hoàn tất.

### 2.1. Chọn checkpoint location theo vòng đời truy vấn

Một mẫu tên có thể là:

~~~text
<durable-checkpoint-root>/
  prod/
    orders-ingest/
      generation-001/
~~~

Các phần tên do hệ thống quản lý; Spark không tự hiểu generation-001 là phiên bản nghiệp vụ. Một generation nhận diện một lịch sử xử lý được dự định giữ liên tục.

Nguyên tắc vận hành:

- Mỗi truy vấn độc lập có location riêng.
- Restart cùng lịch sử dùng lại location đã định.
- Không tạo location ngẫu nhiên theo timestamp cho mỗi lần retry.
- Không cho hai deployment đồng thời ghi cùng checkpoint.
- Đặt checkpoint tách khỏi input, output và vùng cleanup tạm.
- Chọn URI bền vững mà driver/executor và connector có thể truy cập theo cơ chế hỗ trợ.

Local disk có thể dùng cho bài thực hành một máy; không coi đường dẫn local trên driver tạm thời là checkpoint bền vững của cluster. Khi driver/node mất, dữ liệu hoặc khả năng truy cập có thể mất theo.

### 2.2. Storage cần đáp ứng giao thức ghi checkpoint

Không chỉ cần “ghi được một file”. Spark dùng cơ chế đảm bảo file checkpoint được công bố hoàn chỉnh theo khả năng filesystem/connector. [CheckpointFileManager 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/CheckpointFileManager.scala) trừu tượng hóa các thao tác đó.

Với object store, dùng connector và cấu hình đã được runtime hỗ trợ; kiểm tra hành vi thực trên storage đích. Không khẳng định mọi URI có Hadoop API đều có cùng ngữ nghĩa rename, ghi nguyên tử hoặc phục hồi.

Quyền truy cập, mã hóa và lifecycle policy cũng phải phù hợp:

- Truy vấn cần đọc lại lịch sử và cập nhật metadata/state.
- Chính sách tự xóa file theo tuổi không được vô tình xóa các phần còn cần cho checkpoint.
- State có thể chứa khóa và dữ liệu nhạy cảm dù thư mục không phải bảng báo cáo.
- Dung lượng và độ trễ checkpoint có thể ảnh hưởng thời gian batch.

Spark/provider có cơ chế giữ và dọn phiên bản theo quy tắc của nó. Không thay cơ chế ấy bằng một tác vụ xóa file con chỉ dựa vào tên hoặc tuổi.

## 3. Offset: vị trí nguồn, không phải số tiền hay ID sự kiện

### 3.1. Mỗi source có cách biểu diễn vị trí riêng

Với Kafka, offset gắn với **topic và partition**. Hai partition cùng offset=100 không có nghĩa là cùng bản ghi. Nhiều source trong một query còn cần nhiều nhóm vị trí tương ứng.

Với file source, tiến độ liên quan các file được nguồn ghi nhận; không phải một số thứ tự dòng toàn cục. Không gán ý nghĩa Kafka offset cho mọi nguồn.

[OffsetSeq 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/OffsetSeq.scala) biểu diễn tập offset theo danh sách source và metadata đi kèm. Vì vậy thay số lượng/thứ tự cấu trúc source không phải đổi một tham số vô hại.

### 3.2. Khoảng nửa mở trong ví dụ Kafka

Để tập đọc offset, xét **một kịch bản minh họa**, topic orders_training với hai partition. Giả định các offset liệt kê có đúng một bản ghi mỗi vị trí, không có khoảng trống, dữ liệu còn sẵn và source identity không thay đổi.

| Batch minh họa | Partition 0 | Partition 1 | Số bản ghi của ca này |
|---|---|---|---:|
| 0 | [10, 12) | [20, 21) | 3 |
| 1 | [12, 13) | [21, 22) | 2 |

[10,12) gồm offset 10 và 11, không gồm 12. End offset biểu diễn vị trí ngay sau phần đã chọn. Cách biểu diễn nguồn Kafka được mô tả trong [KafkaMicroBatchStream 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/connector/kafka-0-10-sql/src/main/scala/org/apache/spark/sql/kafka010/KafkaMicroBatchStream.scala).

Ở ca này, batch 0 có 3 bản ghi, batch 1 có 2. Trong hệ thống thật, không dùng phép trừ offset như một bộ đếm chính xác mọi loại bản ghi/ngữ cảnh Kafka: khoảng trống, retention, compaction và cách source đọc có thể ảnh hưởng ý nghĩa số lượng.

Offset cũng không phải thời gian sự kiện. Một bản ghi có event_time cũ vẫn có thể nằm ở offset mới. Watermark, event time và source offset phục vụ những quyết định khác nhau.

### 3.3. Offset log không bằng commit log

Trong micro-batch thông thường, Spark xác định phạm vi, ghi thông tin offset cho batch, thực hiện xử lý và hoàn tất theo giao thức trước khi ghi nhận batch hoàn tất.

~~~mermaid
flowchart TD
    A[Chọn phạm vi source cho batch k] --> B[Ghi offset log của k]
    B --> C[Đọc, biến đổi và xử lý state]
    C --> D[Sink hoàn tất theo giao thức của nó]
    D --> E[Ghi commit log của k]
    E --> F[Tiếp tục batch sau]
~~~

Sơ đồ là trình tự khái niệm; phiên bản state, task commit và giao thức sink có các bước nội bộ riêng. Nó không nói mọi hệ thống đích cùng tham gia một giao dịch vật lý duy nhất.

Điểm quan trọng: **có bản ghi offset cho batch k chưa chứng minh mọi tác dụng phụ của k đã hoàn tất**. [MicroBatchExecution 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/MicroBatchExecution.scala) phân biệt offset log và commit log khi chạy/khôi phục.

### 3.4. Phân tích các điểm lỗi

| Điểm lỗi | Điều cần dự kiến khi restart phù hợp |
|---|---|
| Chưa chọn/ghi xong phạm vi batch mới | Query tiếp tục từ lịch sử đã được lưu hợp lệ |
| Đã có offset log, chưa hoàn tất sink | Batch có thể được thực hiện lại từ phạm vi đã ghi |
| Sink đã ghi nhưng engine chưa ghi nhận batch hoàn tất | Có khả năng gọi lại công việc; sink phải chịu được retry theo bảo đảm đã chọn |
| Batch đã được ghi nhận hoàn tất | Query có cơ sở chuyển sang phần sau của lịch sử |
| Checkpoint/state/sink metadata không nhất quán hoặc bị mất | Cần điều tra và phục hồi có kiểm chứng, không tự bỏ qua |

Điểm “sink đã ghi nhưng engine chưa ghi nhận” là lý do việc có checkpoint không tự làm mọi lệnh append tùy ý trở thành exactly-once.

## 4. Bảo đảm đầu ra phải được đánh giá cùng source và sink

Một thiết kế khôi phục đúng cần:

1. Source có thể cung cấp lại phần dữ liệu cần thiết theo tiến độ đã lưu.
2. Các phép xử lý được giữ tương thích và đủ xác định cho việc tiếp tục/replay.
3. State/checkpoint được lưu và khôi phục hợp lệ.
4. Sink thực hiện đúng giao thức commit hoặc idempotence mà thiết kế dựa vào.

Exactly-once về kết quả không có nghĩa mỗi task hay callback chỉ được chạy đúng một lần. Retry/replay có thể xảy ra; giao thức nguồn–engine–sink phải làm kết quả nghiệp vụ không bị áp dụng lặp ngoài dự kiến.

Với native file sink, ngoài checkpoint còn có metadata về các file hợp lệ, thường là _spark_metadata trong output. [FileStreamSink 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/FileStreamSink.scala) dùng metadata batch để quản lý đầu ra. Không xóa hoặc bỏ qua metadata đó rồi giữ nguyên lời khẳng định khôi phục.

Đọc tất cả file theo glob từ một output có thể khác đọc qua cơ chế hiểu metadata hợp lệ. Không suy từ “có file trên storage” rằng dữ liệu ấy đã được công bố theo đúng giao thức sink.

Với sink khác, xem bảo đảm riêng. Kafka sink hoặc một callback ghi JDBC không tự có cùng ngữ nghĩa như native file sink. Kết luận end-to-end phải nêu loại nguồn, loại đích, chế độ chạy và thiết kế chống áp dụng lặp.
## 5. Kafka: startingOffsets, checkpoint và retention

### 5.1. Điểm bắt đầu của query mới khác restart

startingOffsets được dùng khi bắt đầu một lịch sử query mới; khôi phục từ checkpoint dùng tiến độ đã lưu. Đổi startingOffsets sang earliest trên cùng checkpoint không phải lệnh rewind. Kafka source của Structured Streaming cũng không dùng việc commit consumer-group offset như mốc khôi phục của Spark. Xem [Kafka Integration Guide 3.5.6](https://spark.apache.org/docs/3.5.6/structured-streaming-kafka-integration.html).

Một ví dụ cấu hình **chưa chạy**, cần connector Kafka tương thích runtime:

~~~python
raw = (
    spark.readStream
    .format("kafka")
    .option("kafka.bootstrap.servers", "<test-broker-list>")
    .option("subscribe", "orders_training")
    .option("startingOffsets", "earliest")
    .option("failOnDataLoss", "true")
    .load()
)

query = (
    raw.select(
        "topic", "partition", "offset",
        "timestamp", "key", "value",
    )
    .writeStream
    .format("parquet")
    .outputMode("append")
    .option("path", "<owned-output-uri>")
    .option("checkpointLocation", "<owned-checkpoint-uri>")
    .start()
)
~~~

Các placeholder là tài nguyên thử nghiệm phải được xác định trước khi chạy. Mã giữ tọa độ nguồn để thuận tiện đối chiếu, chưa parse/validate nội dung sự kiện. Cấu hình bảo mật và dependency connector phải được cung cấp theo môi trường, không nhúng secret trong bài hoặc mã nguồn.

Giữ topic/partition/offset giúp trace bản ghi nguồn, nhưng không phải một khóa nghiệp vụ toàn cầu. Topic bị tạo lại, môi trường/cluster khác hoặc dữ liệu được republish có thể thay ý nghĩa của tọa độ; hồ sơ lineage cần giữ cả nhận diện nguồn.

### 5.2. Consumer group không thay checkpoint

Thay consumer group hoặc xem Kafka group lag không tự đặt lại vị trí Spark đã lưu. Khi chẩn đoán, dùng progress/checkpoint của đúng query và metadata nguồn tương ứng, không dùng một bảng offset của consumer khác làm chân lý thay thế.

Không cấu hình nhiều query độc lập như một nhóm consumer thông thường rồi giả định chúng sẽ tự chia sẻ dữ liệu và checkpoint theo ý muốn. Nếu cần một query owner duy nhất, thực hiện điều phối/quyền sở hữu ở cấp deployment.

### 5.3. Retention là giới hạn của khả năng replay

Nếu offset Spark cần đã không còn trên Kafka, checkpoint không tạo lại bản ghi. failOnDataLoss=false có thể cho phép tiếp tục trong một số tình huống nguồn báo mất dữ liệu; nó không sửa dữ liệu đã thiếu và không biến kết quả thành đầy đủ.

Khi gặp lỗi liên quan source data loss:

1. Xác nhận topic/cluster/partition có đúng và còn cùng lịch sử không.
2. So vị trí cần đọc với phạm vi hiện có của nguồn.
3. Kiểm tra retention, việc xóa/tạo lại topic và các thay đổi nguồn.
4. Xác định dữ liệu lưu trữ gốc hoặc kênh bù có thể phục hồi phần thiếu.
5. Chọn kế hoạch khôi phục cùng điều kiện đối chiếu, thay vì tắt cổng lỗi cho qua.

Một thiết kế retention cần xét thời gian dừng, phát hiện, sửa lỗi, catch-up và biên vận hành. Thêm vào đó, bản ghi cũ nhất còn cần đọc có thể đã có tuổi trước lúc dừng. Không chỉ lấy thời lượng restart làm thời gian giữ dữ liệu.

Nếu tốc độ xử lý bền vững không vượt tốc độ dữ liệu mới đến, backlog không tự giảm. “Query đã chạy lại” chưa chứng minh nó sẽ bắt kịp trước khi nguồn xóa dữ liệu cần thiết.

## 6. State store: khôi phục phép tính đang tiếp diễn

### 6.1. State không phải bảng báo cáo cuối

Các operator như aggregate, dedup có state, stream-stream join hoặc xử lý trạng thái tùy chỉnh cần giữ dữ liệu giữa các batch. State có thể gồm khóa, giá trị tổng, thông tin đã thấy, bộ đệm và metadata thời gian.

Một query tổng theo region có thể giữ:

~~~text
north -> count 2, total 120
south -> count 1, total 80
~~~

Đó là dữ liệu phục vụ cập nhật tiếp, không phải bằng chứng mọi giá trị đã được xuất thành công đến một sink tùy ý. Output mode và sink quyết định phần nào được công bố.

State provider có thể dùng tài nguyên local khi chạy, đồng thời lưu các phần cần thiết để phục hồi vào durable checkpoint theo giao thức của nó. Không coi thư mục local trên executor là bản sao bền vững duy nhất phải dựa vào.

### 6.2. Khôi phục state phải khớp với tiến độ

Lấy state sau batch 10 rồi ghép offset sau batch 20 sẽ bỏ các cập nhật của batch 11–20. Lấy state sau batch 20 rồi replay batch 11–20 theo một cơ chế không phù hợp có thể cộng lặp.

Vì vậy không tách một thư mục state rồi ghép vào checkpoint khác chỉ vì schema trông giống nhau. Các phiên bản, operator ID, cách phân vùng và lịch sử batch cần tương thích.

Checkpoint được engine quản lý như một tập có quan hệ. Khi đọc quan sát, chỉ đọc; khi phục hồi, dùng cơ chế và quy trình đã kiểm chứng, không “sửa cho số batch khớp” bằng tay.

### 6.3. Schema đầu ra giống không có nghĩa state tương thích

Đổi groupBy(region) sang groupBy(customer_id) có thể vẫn tạo đầu ra hai cột nhưng khóa state khác. Thêm một aggregate hoặc đổi kiểu giá trị có thể thay schema state.

[StateSchemaCompatibilityChecker 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/state/StateSchemaCompatibilityChecker.scala) kiểm tra schema được lưu với schema operator yêu cầu. Vượt qua một kiểm tra kỹ thuật cũng chưa chứng minh quy tắc nghiệp vụ qua hai phiên bản giống nhau.

Không tắt kiểm tra schema để ép một phép đổi không tương thích chạy. Nếu cần thay state, thiết kế migration/rebuild và expected cho lịch sử mới.

### 6.4. Cấu hình vật lý và thời gian có thể gắn với lịch sử state

Một số cấu hình liên quan cách state được phân vùng hoặc diễn giải metadata phải được giữ phù hợp khi tiếp tục cùng checkpoint. Ví dụ cần kiểm tra kỹ số shuffle partition cho state, provider và chính sách nhiều watermark ở mốc phiên bản đang dùng.

Metadata batch có thể lưu một số cấu hình cùng watermark/thời gian; xem [OffsetSeqMetadata 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/OffsetSeq.scala). Không giả định mọi thay đổi spark.conf giữa lần chạy sẽ có nghĩa như một query mới.

Nếu watermark đã làm state cũ được dọn theo chính sách, restart không khôi phục vô hạn những hàng/trạng thái đã hết phạm vi giữ. Thay khoảng trễ cho phép sau này không tự tạo lại dữ liệu đã mất khỏi state; có thể cần replay từ nguồn lưu trữ phù hợp.

### 6.5. Giám sát state là một phần quản lý checkpoint

Theo dõi số hàng state, mức cập nhật/xóa, bộ nhớ, thời gian commit và chi phí checkpoint khi metric có cung cấp. State tăng mãi có thể do cardinality hoặc thiếu điều kiện dọn phù hợp, không phải cứ tăng ổ đĩa là giải quyết lâu dài.

Trong bài tập tổng theo hai vùng cố định, state nhỏ. Không suy rộng cách giữ tổng vô hạn theo region thành phương án phù hợp cho khóa event_id duy nhất tăng liên tục.

## 7. foreachBatch: batchId hữu ích nhưng cần giao thức đích

### 7.1. Callback có thể được gọi lại

foreachBatch nhận DataFrame đầu ra của một micro-batch và batchId. Với các phép xử lý xác định, cùng batchId trong lịch sử phù hợp có thể dùng làm cơ sở chống áp dụng lặp. Xem [DataStreamWriter.foreachBatch 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.foreachBatch.html).

Không viết:

~~~python
def write_batch(batch_df, batch_id):
    # Minh họa một cách ghi có nguy cơ lặp.
    batch_df.write.mode("append").jdbc(
        "<jdbc-url>", "<table>", properties=connection_properties
    )
~~~

rồi kết luận checkpoint đã làm JDBC append thành exactly-once. Mã này còn chứa placeholder và chưa được chạy; mục đích là nhận diện thiếu giao thức xử lý retry.

Nếu dữ liệu đã được append nhưng callback chưa trả thành công, restart có thể gọi lại và append nữa.

### 7.2. Ledger kiểm tra trước và đánh dấu sau chưa đủ

Một mẫu sai về nguyên tắc:

~~~text
Nếu batchId chưa có trong ledger:
    ghi dữ liệu
    đánh dấu batchId trong ledger
~~~

Lỗi giữa hai lần ghi để lại dữ liệu đã áp dụng nhưng chưa có dấu; retry ghi lặp. Nếu đánh dấu trước khi ghi dữ liệu, lỗi ở giữa lại có thể làm bỏ dữ liệu.

Cần một giao thức mà thay đổi hiển thị ở đích và dấu áp dụng batch có tính nguyên tử trong phạm vi bảo đảm cần đạt. Ví dụ thiết kế khái niệm:

~~~text
K = (pipeline_generation, batchId)

1. Chuẩn bị dữ liệu của batch vào staging có nhận diện ổn định.
2. Trong giao thức commit được hệ thống đích hỗ trợ:
      nếu K đã được áp dụng, không áp dụng lặp;
      nếu chưa, công bố kết quả và ghi K như cùng một đơn vị nguyên tử.
3. Chỉ trả thành công khi commit đã có kết quả xác định.
~~~

Đây là **pseudocode hợp đồng**, không phải một API Spark/JDBC có sẵn. Với dữ liệu phân tán, không giả định một transaction mở trên driver sẽ bao phủ mọi kết nối writer của executor. Staging, uniqueness, transaction hoặc cơ chế commit thực phải được chọn theo hệ thống đích.

### 7.3. Namespace phải sống cùng lịch sử checkpoint

batchId không duy nhất trên mọi query. Một checkpoint mới có thể bắt đầu lại dãy batch ID. Ledger cần namespace nhận diện generation/lịch sử phù hợp.

runId đổi ở mỗi restart nên thường không phải namespace phù hợp cho chống áp dụng lặp của cùng batch qua restart. Ngược lại, dùng một namespace cũ cho một lần rebuild mới có thể làm sink nhầm batch mới là batch đã áp dụng.

Quy tắc thực hành: quản lý checkpoint generation và namespace idempotency như một cặp trong hồ sơ pipeline. Không chỉ nối một số batchId vào tên file rồi coi mọi kiểu reset đã an toàn.

### 7.4. Batch replay khác sự kiện nghiệp vụ trùng

Cùng Kafka record được chạy lại sau lỗi là một dạng retry. Cùng event_id được producer gửi lần nữa ở offset mới là bản ghi nguồn mới.

Checkpoint không tự xóa bản ghi mới chỉ vì payload hoặc event_id giống trước. Muốn khử trùng nghiệp vụ, phải có chính sách event identity, phạm vi giữ state và xử lý dữ liệu muộn riêng.

Đối với aggregate, cần hiểu output mode:

- Một hàng update/complete có thể chứa **tổng hiện tại**, không phải phần tăng thêm.
- Append những snapshot tổng hiện tại vào bảng rồi SUM tất cả snapshot sẽ cộng lặp nghiệp vụ.
- Upsert một tổng tuyệt đối khác với tăng bộ đếm bằng phần delta.

Idempotence theo batch không tự sửa một sink đang diễn giải sai dạng dữ liệu đầu ra.

### 7.5. Callback phải hoàn tất phần việc được giao

Không tạo tác vụ nền rồi return trước khi ghi xong; engine có thể xem callback đã hoàn tất. Không bắt mọi exception rồi chỉ print, khiến truy vấn ghi nhận thành công dù sink chưa đạt.

Với stateful query, đảm bảo callback tiêu thụ dữ liệu theo yêu cầu của operator/runtime; không chỉ show vài hàng rồi bỏ phần còn lại để tuyên bố batch được xử lý. Nếu có nhiều action, persist/unpersist có thể giúp tránh tính lại, nhưng cache không tạo giao dịch nhiều sink.

Hai đích ghi tuần tự vẫn có thể chỉ một đích thành công. Muốn một trạng thái công bố chung, cần thiết kế giao thức riêng; không suy từ một checkpoint rằng nhiều hệ thống đã commit đồng thời.

## 8. Danh tính truy vấn và trạng thái hoạt động

### 8.1. id, runId, name và batchId

| Giá trị | Vai trò |
|---|---|
| query.id | Nhận diện query giữ qua restart từ checkpoint |
| query.runId | Nhận diện lần start/restart hiện tại |
| query.name | Tên dễ đọc do ứng dụng đặt, không phải nơi lưu tiến độ |
| batchId | Nhận diện micro-batch trong lịch sử query |
| checkpoint URI | Location gắn với dữ liệu khôi phục |

Xem các API [StreamingQuery.id](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.id.html) và [StreamingQuery.runId](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.runId.html).

Đổi queryName không rewind source. Giữ nguyên queryName nhưng tạo checkpoint mới cũng không chứng minh đã phục hồi lịch sử cũ. Hồ sơ vận hành nên lưu cả identity, location, generation và artifact.

### 8.2. Active không đồng nghĩa đang bắt kịp

query.isActive=true có thể chỉ là query đang chờ dữ liệu; điều này bình thường nếu nguồn thực sự không có dữ liệu mới. Ngược lại, query active nhưng progress không đổi trong khi backlog tăng là dấu hiệu cần điều tra.

query.status mô tả tình trạng hiện tại của query; xem [StreamingQuery.status 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.status.html). Đó không phải bản thay thế commit ledger ở hệ thống đích.

Một collector nhỏ **chưa chạy**:

~~~python
def observe_query(query):
    progress = query.lastProgress
    summary = {
        "query_id": query.id,
        "run_id": query.runId,
        "name": query.name,
        "is_active": query.isActive,
        "status": query.status,
    }
    if progress is None:
        summary["progress"] = None
    else:
        summary["progress"] = {
            "batch_id": progress.get("batchId"),
            "timestamp": progress.get("timestamp"),
            "num_input_rows": progress.get("numInputRows"),
            "duration_ms": progress.get("durationMs"),
            "event_time": progress.get("eventTime"),
            "sources": progress.get("sources"),
            "state_operators": progress.get("stateOperators"),
            "sink": progress.get("sink"),
        }
    return summary
~~~

lastProgress có thể là None trước khi có cập nhật; xem [StreamingQuery.lastProgress 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.lastProgress.html). Các trường nguồn/sink cụ thể phụ thuộc connector và query; không ép mọi field phải có cùng kiểu/nội dung.

Không log secret từ option hoặc connection string. Giữ nhận diện nguồn đã được chuẩn hóa để liên kết metrics với đúng hệ thống.
### 8.3. Đọc progress và lag có giới hạn

Progress có thể cung cấp startOffset, endOffset, latestOffset theo source. Offset được chọn cho một batch, batch đã hoàn tất, và kết quả nghiệp vụ đã hiển thị ở sink là các mốc cần phân biệt.

Một chênh lệch latest−end theo partition chỉ là chỉ báo vị trí có điều kiện. Nó không tự bằng số sự kiện nghiệp vụ còn thiếu, không tính mọi bước downstream và không phải ETA bắt kịp nếu tốc độ thay đổi.

Watermark trong progress liên quan event time/state, không phải “Kafka đã đọc đến thời gian ấy”. numInputRows=0 cũng có thể đi kèm một lượt xử lý phục vụ state hoặc không có dữ liệu mới; không xem 0 là lỗi tự động.

Lưu progress theo query id/runId/batchId vào hệ quan sát nếu cần lịch sử; recentProgress/lastProgress trong object hiện tại không phải kho lưu trữ vô hạn qua mọi restart.

### 8.4. Dừng, chờ và nhận lỗi

awaitTermination có thể chờ hoặc nhận timeout; lỗi query được truyền theo API. Xem [StreamingQuery.awaitTermination](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.awaitTermination.html) và [StreamingQuery.exception](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.exception.html).

Với job dành riêng, entrypoint phải truyền thất bại lên bộ điều phối. Không chỉ start query rồi để tiến trình thoát hoặc print “done”.

Dừng query không xóa checkpoint. Khi query đang ở giữa một batch, không giả định mọi dữ liệu vừa thấy đều đã hoàn tất; restart vẫn dựa vào lịch sử và giao thức khôi phục. Ngừng driver đột ngột là một kịch bản khác với chờ query hoàn tất có kiểm soát.

## 9. S136: kiểm tra tiếp tục file source và native file sink

### 9.1. Dữ liệu và kết quả kỳ vọng

S136 có năm sự kiện, mỗi event_id duy nhất ở ca gốc. amount_unit là số nguyên đơn vị học tập, không phải tiền tệ.

| Đợt đưa file | event_id | region | amount_unit |
|---|---|---|---:|
| File 001 | E1801 | north | 100 |
| File 001 | E1802 | south | 80 |
| File 001 | E1803 | north | 20 |
| File 002, sau lần chạy đầu kết thúc | E1804 | north | 50 |
| File 002, sau lần chạy đầu kết thúc | E1805 | south | 30 |

Expected:

- Sau lần đầu: ba sự kiện, tổng amount_unit=200.
- Sau restart có file 002: năm sự kiện, tổng=280, không nhân bản ba hàng cũ.
- Restart lần nữa không thêm file: vẫn năm sự kiện.
- Cùng checkpoint: query.id giữ nguyên; runId của lần start mới thay đổi.

Bài dùng file source có schema tường minh và native Parquet file sink, không có aggregate nên **chưa kiểm tra khôi phục state store**.

### 9.2. Chuẩn bị một vùng thử local mới

Ví dụ dành cho **PySpark classic, một máy thử nghiệm**, nơi mọi task đọc cùng local filesystem. Không dùng các đường dẫn local này như thiết kế bền vững cho cluster nhiều node.

Thay placeholder bằng một thư mục tuyệt đối mới do bài thực hành sở hữu. Mã không xóa bất kỳ thư mục cũ nào; nếu vùng thử đã tồn tại, chọn vùng mới.

~~~python
import json
from pathlib import Path

from pyspark.sql.types import (
    StructType, StructField, StringType, LongType,
)

lab_root = Path("<absolute-new-local-training-root>").resolve()
lab_root.mkdir(parents=True, exist_ok=False)

event_schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("region", StringType(), True),
    StructField("amount_unit", LongType(), True),
])

first_rows = [
    {"event_id": "E1801", "region": "north", "amount_unit": 100},
    {"event_id": "E1802", "region": "south", "amount_unit": 80},
    {"event_id": "E1803", "region": "north", "amount_unit": 20},
]
second_rows = [
    {"event_id": "E1804", "region": "north", "amount_unit": 50},
    {"event_id": "E1805", "region": "south", "amount_unit": 30},
]


def publish_file_while_query_stopped(input_dir, filename, rows):
    # Chỉ gọi khi query tương ứng chưa chạy/đã kết thúc.
    # File mới không được thay nội dung sau khi source đã thấy.
    target = input_dir / filename
    with target.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_events(spark, input_uri):
    return (
        spark.readStream
        .schema(event_schema)
        .option("mode", "FAILFAST")
        .option("maxFilesPerTrigger", 1)
        .json(input_uri)
        .select("event_id", "region", "amount_unit")
    )


def await_available_query(query, timeout_seconds=60):
    try:
        completed = query.awaitTermination(timeout_seconds)
        if not completed:
            raise TimeoutError("TRAINING_QUERY_DID_NOT_FINISH")
        assert query.exception() is None
    finally:
        # Chỉ dừng query do ví dụ sở hữu, không dừng SparkSession dùng chung.
        if query.isActive:
            query.stop()
~~~

Giới hạn 60 giây chỉ là timeout bảo vệ của ví dụ, cần chọn phù hợp môi trường khi người học chạy; nó không phải cam kết latency của Spark. awaitTermination có thể ném lỗi query, và helper không nuốt lỗi đó.

Hàm ghi file không có giao thức công bố nguyên tử cho producer đang chạy song song. Bài cố ý chỉ thêm file khi query đã dừng. Trong vận hành, producer phải bảo đảm source không đọc file đang ghi dở theo cơ chế công bố được filesystem hỗ trợ.

### 9.3. Chạy AvailableNow rồi restart cùng checkpoint

AvailableNow xử lý phần dữ liệu sẵn có theo cơ chế trigger được hỗ trợ rồi kết thúc; xem [DataStreamWriter.trigger 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.trigger.html).

~~~python
input_dir = lab_root / "copy-input"
input_dir.mkdir()

input_uri = input_dir.as_uri()
output_uri = (lab_root / "copy-output").as_uri()
checkpoint_uri = (lab_root / "copy-checkpoint").as_uri()


def start_copy_query(spark):
    events = read_events(spark, input_uri)
    return (
        events.writeStream
        .queryName("s136_file_copy")
        .format("parquet")
        .outputMode("append")
        .option("path", output_uri)
        .option("checkpointLocation", checkpoint_uri)
        .trigger(availableNow=True)
        .start()
    )


def read_output_rows(spark):
    return sorted(
        (r.event_id, r.region, r.amount_unit)
        for r in spark.read.parquet(output_uri).collect()
    )


publish_file_while_query_stopped(input_dir, "001.json", first_rows)

query1 = start_copy_query(spark)
await_available_query(query1)

expected_first = [
    ("E1801", "north", 100),
    ("E1802", "south", 80),
    ("E1803", "north", 20),
]
assert read_output_rows(spark) == expected_first

publish_file_while_query_stopped(input_dir, "002.json", second_rows)

query2 = start_copy_query(spark)
await_available_query(query2)

expected_all = [
    ("E1801", "north", 100),
    ("E1802", "south", 80),
    ("E1803", "north", 20),
    ("E1804", "north", 50),
    ("E1805", "south", 30),
]
assert query2.id == query1.id
assert query2.runId != query1.runId
assert read_output_rows(spark) == expected_all

query3 = start_copy_query(spark)
await_available_query(query3)

assert query3.id == query2.id
assert read_output_rows(spark) == expected_all
~~~

Các assertion dựa trên dữ liệu bảng, không dựa vào một batchId cố định. Một query có thể có lượt không có dữ liệu mới tùy cơ chế, nên không khẳng định mọi lần start tăng đúng một batch.

Chỉ collect vì fixture có năm hàng. Không đưa toàn bộ output production về driver để kiểm chứng.

Kịch bản này chứng minh điều gì nếu người học chạy và các assertion đạt? Nó kiểm tra **restart tuần tự sau khi query đã kết thúc**, cùng source và sink đã chọn, giữ location và nhận diện query. Nó chưa kiểm tra kill driver giữa commit, lỗi mạng, lưu trữ từ xa hoặc sink tùy chỉnh.

### 9.4. Những biến thể phải thử trong vùng riêng

Không thực hiện biến thể bằng cách xóa checkpoint đang dùng:

- Thêm file mới có event_id trùng một hàng cũ: nhận diện file/tiến độ khác với dedup nghiệp vụ.
- Dùng checkpoint mới và output mới: đây là query/lịch sử mới, không gọi là resume.
- Dùng checkpoint cũ nhưng output khác: cần xem giới hạn tương thích, không phải backfill tự động.
- Đổi nội dung file 001 đã được xử lý: không dựa vào việc source sẽ hiểu nó như CDC.

Đặc biệt, không ghép checkpoint mới vào output file sink cũ rồi giả định “chỉ đọc lại và tự loại trùng”. Metadata batch của output còn lịch sử riêng, có thể xung đột ý nghĩa với batchId của query mới.

## 10. S136-state: kiểm tra khôi phục aggregate

Đây là **một ca độc lập** dùng lại dữ kiện S136 trong input và checkpoint riêng. Không đọc input của ca copy đã có đủ cả hai file từ đầu.

### 10.1. Expected tích lũy

Sau file 001:

| region | event_count | total_amount_unit |
|---|---:|---:|
| north | 2 | 120 |
| south | 1 | 80 |

Sau restart rồi đọc file 002:

| region | event_count | total_amount_unit |
|---|---:|---:|
| north | 3 | 170 |
| south | 2 | 110 |

Nếu chỉ tổng hợp file 002 mà không có state trước đó, kết quả là north=(1,50), south=(1,30), khác expected. Đó là sự phân biệt mà test cần bắt.

### 10.2. Observer chỉ dùng cho fixture

Ví dụ dùng foreachBatch để thu **toàn bộ snapshot nhỏ** ở complete mode về một list trong tiến trình test. List này chỉ để assertion; nó không phải sink bền vững hoặc giao thức exactly-once.

~~~python
from pyspark.sql import functions as F

state_input_dir = lab_root / "state-input"
state_input_dir.mkdir()

state_input_uri = state_input_dir.as_uri()
state_checkpoint_uri = (lab_root / "state-checkpoint").as_uri()


def start_state_query(spark, observations):
    events = read_events(spark, state_input_uri)
    totals = (
        events.groupBy("region")
        .agg(
            F.count(F.lit(1)).alias("event_count"),
            F.sum("amount_unit").alias("total_amount_unit"),
        )
    )

    def observe_complete_snapshot(batch_df, batch_id):
        # Tiêu thụ đủ dữ liệu; chỉ an toàn vì fixture có hai nhóm.
        rows = sorted(
            (r.region, r.event_count, r.total_amount_unit)
            for r in batch_df.collect()
        )
        observations.append({
            "batch_id": int(batch_id),
            "rows": rows,
        })

    return (
        totals.writeStream
        .queryName("s136_state_totals")
        .outputMode("complete")
        .foreachBatch(observe_complete_snapshot)
        .option("checkpointLocation", state_checkpoint_uri)
        .trigger(availableNow=True)
        .start()
    )


publish_file_while_query_stopped(
    state_input_dir, "001.json", first_rows
)

observations1 = []
state_query1 = start_state_query(spark, observations1)
await_available_query(state_query1)

assert observations1
assert observations1[-1]["rows"] == [
    ("north", 2, 120),
    ("south", 1, 80),
]

publish_file_while_query_stopped(
    state_input_dir, "002.json", second_rows
)

# List mới không giữ snapshot của lần chạy trước.
observations2 = []
state_query2 = start_state_query(spark, observations2)
await_available_query(state_query2)

assert state_query2.id == state_query1.id
assert state_query2.runId != state_query1.runId
assert observations2
assert observations2[-1]["rows"] == [
    ("north", 3, 170),
    ("south", 2, 110),
]
~~~

Ví dụ giả định PySpark classic và giữ cùng cấu hình stateful giữa hai lần chạy. Không chuyển nguyên callback đóng trên list local sang Spark Connect rồi mặc định hành vi giống nhau.

Ca này kiểm tra state bằng kết quả tích lũy sau restart, thay vì chỉ kiểm tra thư mục state tồn tại. Nó cũng kiểm tra đủ hàng, không bỏ qua phần output còn lại trong callback.

Không có watermark và chỉ có hai region cố định, nên state của bài nhỏ. Nếu đổi thành khóa không giới hạn, phải thiết kế giới hạn state theo nghiệp vụ. Complete mode lặp lại snapshot hiện tại; không cộng tất cả observations như các phần delta.

Để kiểm tra qua **một tiến trình mới**, giữ các URI, artifact và cấu hình phù hợp, kết thúc tiến trình đầu sau assertion, rồi dựng lại hàm/query trong tiến trình thứ hai. Không cần giữ list observations1 để state khôi phục; state dữ liệu phải đến từ checkpoint. Kịch bản nhiều tiến trình và lưu trữ đích thực cần được kiểm tra riêng, chưa được thực hiện trong bài.
## 11. Restart, nâng cấp và thay đổi truy vấn

### 11.1. Phân loại thay đổi trước khi dùng lại checkpoint

“Khởi động được” không đồng nghĩa “ngữ nghĩa qua hai phiên bản đã được bảo toàn”. Phải xét cả source, state và sink.

| Thay đổi dự kiến | Cách đánh giá |
|---|---|
| Sửa log/metric không đổi xử lý | Kiểm tra deployment và vòng đời query, vẫn giữ artifact/version |
| Đổi giới hạn dữ liệu mỗi trigger | Xác minh tùy chọn source cho phép và kiểm tra catch-up |
| Đổi thời gian trigger trong cùng mô hình phù hợp | Kiểm tra hỗ trợ và hành vi batch/state thực tế |
| Đổi filter/projection | Xét schema sink/state và nghĩa của lịch sử cũ so với dữ liệu mới |
| Thêm hoặc đổi source/topic | Không giả định checkpoint cũ còn ánh xạ đúng |
| Đổi khóa aggregate, state schema hoặc stateful operator | Thiết kế tương thích/migration/rebuild riêng |
| Đổi provider hoặc số partition của state | Kiểm tra ràng buộc phiên bản, không chỉnh như query batch mới |
| Đổi sink hoặc output path | Xem giao thức và giới hạn cụ thể, không coi là xuất lại lịch sử |
| Nâng Spark/connector/JDK | Kiểm tra compatibility, dependency và recovery trên môi trường thử |

Tài liệu [Recovery Semantics after Changes, Spark 3.5.6](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html#recovery-semantics-after-changes-in-a-streaming-query) mô tả các giới hạn và những thay đổi chỉ được cho phép có điều kiện. Dùng nó cùng tài liệu connector và bài kiểm tra trên checkpoint đại diện.

Không áp một quy tắc “chỉ cần output schema giống là dùng lại được”. State có thể thay đổi dù đầu ra giống, và filter mới có thể làm dữ liệu tương lai tuân logic khác với tổng đã có.

Ví dụ: aggregate north đã cộng cả đơn OPEN ở phiên bản cũ. Phiên bản mới thêm filter COMPLETED không tự trừ các đơn OPEN khỏi tổng đã khôi phục. Muốn lịch sử được tính lại theo logic mới, cần một kế hoạch dữ liệu phù hợp.

### 11.2. Một quy trình restart cùng lịch sử

1. Xác nhận artifact, cấu hình, nguồn và sink sẽ tiếp tục đúng lịch sử.
2. Bảo đảm chỉ một owner có quyền start query cho generation đó.
3. Xác nhận checkpoint/dữ liệu nguồn/metadata sink còn truy cập và nhất quán theo phạm vi cần.
4. Start với đúng checkpoint location.
5. Ghi query.id, runId và thông tin lần triển khai.
6. Quan sát batch đầu sau restart: phạm vi nguồn, lỗi, state và sink.
7. Đối chiếu kết quả/chỉ số, không chỉ trạng thái active.

Có thể đổi runId nhưng giữ id là dấu hiệu nhận diện phù hợp; nó chưa thay thế validation ở đích. Query active nhưng lỗi sink hoặc backlog tăng vẫn cần xử lý.

### 11.3. Một quy trình tạo lịch sử mới

Lịch sử mới cần được thiết kế như một lần rebuild/migration, gồm:

- Lý do không tiếp tục checkpoint cũ.
- Phạm vi nguồn bắt đầu và phần dữ liệu cần replay.
- Có đủ dữ liệu gốc để khôi phục state theo yêu cầu không?
- Namespace đầu ra/staging và namespace idempotency mới.
- Cách đối chiếu với lịch sử cũ.
- Ranh giới chuyển người đọc sang kết quả mới.
- Cách quay về nếu chưa đạt và cách ngăn hai writer công bố xung đột.

Đổi đường dẫn checkpoint chỉ là một chi tiết trong kế hoạch đó. Không phải lệnh an toàn để “reset mọi thứ”.

Nếu cần replay, latest ở nguồn thường có nghĩa bỏ qua phần đã có tại mốc khởi tạo lịch sử mới, không tái tạo state lịch sử. Nếu cần tiếp tục ở mốc xác định, phải chốt ranh giới đủ rõ cùng cách dựng state và sink.

### 11.4. Không đổi checkpoint location theo từng lần retry

Một cấu hình như:

~~~text
checkpoint = <root>/<current_timestamp>
~~~

tạo lịch sử mới mỗi lần retry. Nó có thể làm source khởi tạo lại và sink nhận dữ liệu lặp hoặc thiếu tùy điểm bắt đầu.

Timestamp phù hợp cho attempt log hoặc artifact chẩn đoán, không mặc định phù hợp cho location của lịch sử query liên tục. Lưu attempt/run riêng, giữ checkpoint generation theo quyết định dữ liệu.

## 12. Phục hồi sự cố và bảo vệ dữ liệu vận hành

### 12.1. Runbook khi query dừng bất thường

| Bước | Câu hỏi cần trả lời |
|---|---|
| Ghi nhận | Query/generation nào, runId nào, lỗi đầu tiên ở đâu? |
| Ngăn xung đột | Có deployment khác đang restart cùng checkpoint không? |
| Xác định phạm vi | Source nào, batch/phạm vi nào có thể cần replay? |
| Kiểm tra lưu trữ | Checkpoint còn đủ phần cần, quyền/connector có thay đổi không? |
| Kiểm tra nguồn | Dữ liệu cần replay còn sẵn theo retention/identity không? |
| Kiểm tra sink | Có commit dở, dữ liệu đã áp dụng nhưng ledger chưa ghi hay không? |
| Chọn phương án | Resume cùng lịch sử, khôi phục có kiểm chứng hoặc rebuild mới? |
| Đối chiếu | State, count/tổng kiểm soát, dữ liệu đích và backlog có đúng? |

Không lặp restart vô hạn khi lỗi là schema không tương thích hoặc thiếu source data. Tìm nguyên nhân gốc; retry chỉ hữu ích cho loại lỗi thực sự có thể phục hồi theo cách đó.

### 12.2. Checkpoint backup cần một điểm nhất quán

Copy một thư mục đang thay đổi không tự tạo backup logic nhất quán. Có thể lấy offset/commit ở thời điểm này nhưng thiếu state hoặc file mà chúng tham chiếu ở thời điểm khác.

Dùng snapshot/backup được storage/runtime hỗ trợ hoặc một quy trình dừng và sao lưu đã kiểm chứng. Hồ sơ phục hồi còn phải xét metadata/output của sink và khả năng replay nguồn, không chỉ checkpoint.

Khi phục hồi bản cũ, sink có thể đã áp dụng nhiều batch hơn. Replay từ checkpoint cũ cần giao thức sink xử lý đúng; nếu ledger đã mất hoặc namespace thay, kết quả có thể khác. Thử cả tình huống này trong kế hoạch khôi phục thảm họa.

Một backup có thể đọc được file chưa đồng nghĩa đã khôi phục được query. Bài kiểm tra cần start trên môi trường phù hợp, đối chiếu state và kết quả, rồi ghi lại thời gian/phạm vi phục hồi thực.

### 12.3. Di chuyển location không chỉ là sửa URI

Nếu cần đổi storage hoặc đường dẫn, kiểm tra quy trình migration của runtime/connector và các đường dẫn/metadata có thể đã được lưu. Chỉ sao chép khi không có writer cạnh tranh và bảo đảm tập dữ liệu được copy nhất quán theo giao thức đã chọn.

Không chạy song song hai bản từ checkpoint đã copy để cùng ghi một sink rồi coi đó là HA. Chúng có thể cùng áp dụng một batch; idempotency/fencing và quyền công bố phải được thiết kế riêng.

### 12.4. Các chỉ báo cần theo dõi

- Query active/terminated và exception theo run.
- Thời điểm progress gần nhất cùng khoảng input thực tế.
- Offset/backlog theo source, khả năng catch-up.
- Thời gian batch, lỗi/retry và thời gian ghi/commit.
- Số hàng/độ lớn state cùng dấu hiệu dọn state.
- Dung lượng, độ trễ và lỗi quyền truy cập checkpoint.
- Trạng thái áp dụng/commit ở sink và tổng kiểm soát.
- Khoảng dữ liệu nguồn còn đủ cho phục hồi theo mục tiêu.

Không báo lỗi chỉ vì query không có input trong một khoảng vốn không có sự kiện. Ngược lại, không báo healthy chỉ vì tiến trình driver còn sống.

## 13. Kiểm thử recovery cần có fault injection đúng ranh giới

Restart sau khi AvailableNow kết thúc là bài kiểm tra có ích, nhưng chỉ là một phần. Thiết kế thêm các ca trong môi trường thử nghiệm:

| Ca | Cách tạo lỗi theo giao thức thử | Điều cần chứng minh |
|---|---|---|
| Lỗi trước ghi sink | Callback/adapter phát sinh exception trước ghi | Batch chưa bị công bố thành công và có thể tiếp tục |
| Sink đã commit, callback/engine chưa ghi nhận hoàn tất | Chèn lỗi có kiểm soát tại ranh giới phù hợp | Retry không áp dụng lặp ở đích |
| Lỗi giữa hai sink | Cho đích thứ hai thất bại sau đích thứ nhất | Trạng thái công bố chung theo thiết kế, hoặc chênh lệch được xử lý đúng |
| Kill driver khi có state | Dừng tiến trình thử ở điểm đã quan sát | State/offset được khôi phục và kết quả tích lũy đúng |
| Dữ liệu nguồn hết retention | Dùng nguồn thử với phạm vi đã biết | Phát hiện thiếu và thực hiện chính sách, không im lặng bỏ |
| Thay schema state không tương thích | Chạy artifact thử thay khóa/kiểu | Không công bố kết quả sai; có đường migration/rebuild |
| Hai deployment | Thử quyền sở hữu/fencing ở môi trường cô lập | Chỉ owner hợp lệ công bố |
| Phục hồi backup cũ | Khôi phục bản đã tạo theo quy trình | Replay và sink vẫn nhất quán theo phạm vi đã chốt |

Không sửa tay offsets/commits của checkpoint đang chạy để giả lập lỗi. Dùng điểm chèn lỗi trong adapter/harness, query thử riêng hoặc công cụ của môi trường.

Mỗi ca cần expected về dữ liệu và trạng thái, không chỉ “query không crash”. Kiểm tra số lần xuất hiện của bản ghi, kết quả aggregate, batch ledger/metadata sink và cảnh báo lỗi.

Với callback có state, không chọn cách “đã xử lý batch thì return trước mọi action” một cách tùy tiện; cần đáp ứng yêu cầu tiêu thụ output/state của runtime và giao thức sink. Thiết kế thử phải bao phủ đường retry đó.

Không dùng socket source hoặc console sink làm bằng chứng về replay bền vững và đúng một lần ở đích. Chúng hữu ích cho quan sát học tập, nhưng khác loại bảo đảm cần kiểm tra trong bài.

## 14. Bài tập thực hành

Các bài tập là các ca độc lập. Không gộp các biến thể thành một lịch sử nếu đề không yêu cầu.

### Bài 1 — Offset đã lên kế hoạch

Dùng kịch bản Kafka ở mục 3:

- Batch 0 đã hoàn tất.
- Batch 1 có offset log cho [12,13) ở partition 0 và [21,22) ở partition 1.
- Chưa có dấu hoàn tất batch 1 theo giao thức engine.

Có thể kết luận hai bản ghi batch 1 đã được công bố an toàn không? Khi restart cần dự kiến điều gì về replay và sink?

### Bài 2 — Callback append bị lặp

Dùng năm sự kiện S136 nhưng giả định được nguồn chia theo hai batch như hai file:

- Batch đầu có ba sự kiện, amount tổng 200.
- Batch sau có E1804=50 và E1805=30.
- Sink append của batch sau đã thành công nhưng chưa được engine ghi nhận.
- Restart chạy lại batch sau và sink append tùy ý ghi thêm hai hàng lần nữa.

Tính số hàng và tổng amount ở đích. Đây có phải lỗi mà chỉ giữ checkpoint là tự ngăn được không?

### Bài 3 — Query id và runId

Một query restart từ cùng checkpoint có id giữ nguyên, runId thay đổi. Sink dùng khóa ledger (runId, batchId) để chống lặp.

Vì sao namespace này có thể sai cho batch replay qua restart? Nêu một nguyên tắc namespace phù hợp hơn và tình huống phải đổi namespace.

### Bài 4 — Source record mới, event_id cũ

Ca copy S136 đã hoàn tất năm sự kiện. Khi query đang dừng, thêm file 003 mới chứa đúng:

~~~text
event_id=E1801, region=north, amount_unit=100
~~~

Không có dedup nghiệp vụ trong query. Restart cùng checkpoint.

Có bao nhiêu hàng và tổng amount ở output? Nếu tổng hợp theo region như ca state, expected tích lũy là gì? Có thể gọi đây là checkpoint replay sai không?

### Bài 5 — State mới nhưng chỉ đọc dữ liệu mới

Sau khi đã có state S136 từ file 001, một người tạo checkpoint mới, cấu hình chỉ đọc file 002 tương đương một nguồn mới bắt đầu từ phần mới, rồi aggregate theo region.

Kết quả mới là gì? Vì sao nó không bằng tổng tích lũy sau hai file?

### Bài 6 — Lưu lịch sử state không tương thích

Query cũ groupBy(region).count(). Query mới muốn groupBy(event_id).count() và người phát triển tắt kiểm tra schema state để dùng lại checkpoint.

Nêu vấn đề và kế hoạch thay đổi phù hợp hơn.

### Bài 7 — Thời gian giữ dữ liệu

Trong một bài tính **giả định**, bản ghi cũ nhất query còn cần đã có tuổi 8 giờ. Kế hoạch phải chịu:

- Dừng thêm 10 giờ.
- Phát hiện/sửa thêm 3 giờ sau khoảng dừng đó.
- Catch-up thêm 2 giờ.
- Biên thêm 4 giờ.

Các khoảng trên không chồng lấn trong giả định. Tính cửa sổ tuổi tối thiểu theo phép cộng của ca này. Vì sao đây chưa phải bảo đảm retention cho mọi hệ thống thật?

### Bài 8 — Chỉ có thư mục state

Một test kiểm tra restart chỉ assert checkpoint/state tồn tại rồi PASS, không đối chiếu output.

Hãy đề xuất expected hoặc các assertion có sức phân biệt hơn cho S136-state. Nêu giới hạn của test graceful restart so với kill driver giữa batch.

## 15. Đáp án và hướng tự đối chiếu

### Bài 1

Chưa thể kết luận batch 1 đã được công bố an toàn chỉ từ offset log. Phạm vi đã được chọn, nhưng cần xem commit của engine và giao thức sink.

Restart có thể thực hiện lại batch 1. Sink phải xử lý retry đúng: native sink theo giao thức của nó, hoặc adapter tùy chỉnh có giao thức idempotency/commit đã kiểm chứng. Nếu sink trước đó đã áp dụng, retry không được làm thêm tác dụng phụ ngoài dự kiến.

### Bài 2

Đích có 3+2+2=7 hàng, tổng=200+80+80=360. Theo region, north có 4 hàng/tổng220; south có 3 hàng/tổng140.

Đây là tình huống có thể xảy ra với append tùy ý thiếu giao thức chống áp dụng lặp. Checkpoint hỗ trợ biết phạm vi cần thực hiện, không tự giao dịch mọi thao tác ngoài.

Nếu muốn đúng năm hàng/tổng280, cần giao thức đích phù hợp cùng phép thử lỗi tại đúng ranh giới.

### Bài 3

Cùng batchId sau restart đi cùng runId mới, nên ledger có thể xem replay như một batch chưa từng áp dụng. Nó không nhận ra tác dụng phụ của lần chạy trước.

Dùng namespace ổn định của lịch sử/generation cùng batchId theo hợp đồng sink. Khi tạo một rebuild/query mới, namespace cần được xét lại cùng checkpoint mới; không tái dùng một ledger cũ làm các batch ID mới bị bỏ qua.

Không coi queryName là khóa duy nhất toàn tổ chức; cần hồ sơ nhận diện rõ nguồn, pipeline và generation.

### Bài 4

File mới là dữ liệu nguồn mới theo ca này. Không có dedup, output có 6 hàng và tổng=380.

Nếu tổng hợp cùng lịch sử:

| region | event_count | total_amount_unit |
|---|---:|---:|
| north | 4 | 270 |
| south | 2 | 110 |

Đó không phải bằng chứng checkpoint đọc sai file cũ. Nhu cầu chỉ tính event_id một lần là hợp đồng dedup nghiệp vụ còn thiếu trong query.

### Bài 5

Chỉ có file 002 nên north=(1,50), south=(1,30), tổng 2 sự kiện/80. Query mới không có state 120/80 của file 001 và cũng không đọc lại dữ liệu để dựng nó.

Muốn tổng north170/south110, cần tiếp tục checkpoint/state hợp lệ của lịch sử trước hoặc rebuild từ dữ liệu đủ theo kế hoạch nguồn–state–sink. Chọn chỉ đọc phần mới không tự khôi phục tổng cũ.

### Bài 6

Khóa và nghĩa state thay đổi. Tắt kiểm tra kỹ thuật không chuyển state theo region thành state theo event_id, và có thể gây lỗi hoặc hành vi không xác định.

Đánh giá khả năng migration theo runtime; nếu không hỗ trợ, tạo lịch sử mới có checkpoint/output namespace và nguồn replay đủ để dựng state mới, đối chiếu trước khi chuyển công bố. Không ghi đè checkpoint cũ như một bước “sửa schema”.

### Bài 7

Tuổi cộng theo giả định là 8+10+3+2+4=27 giờ.

Hệ thống thật còn phải xét retention theo byte/thời gian, tốc độ dữ liệu, offset cụ thể, khả năng source replay, biến động catch-up, deletion/recreation và dữ liệu đã cũ trước các mốc. Phép cộng là một đầu vào thiết kế, không thay kiểm tra phạm vi dữ liệu còn sẵn.

### Bài 8

Sau lần một, kiểm tra north2/120 và south1/80. Sau restart chỉ thêm file002, kiểm tra north3/170 và south2/110, đồng thời id giữ nguyên và runId đổi. Expected này phân biệt state khôi phục với phép tính chỉ trên dữ liệu mới.

Thư mục có thể tồn tại nhưng state không tương thích, không được dùng hoặc kết quả sink sai. Ca graceful restart chưa bao phủ lỗi ở giữa ghi state/sink/commit. Cần fault injection và quan sát giao thức replay của nguồn–engine–sink ở môi trường thử.

## 16. Tự kiểm tra trước khi đưa query vào vận hành

- Mỗi query/generation có checkpoint URI riêng và owner duy nhất?
- Location bền vững, tách khỏi input/output và cleanup tạm?
- Source còn đủ dữ liệu để replay theo mục tiêu phục hồi?
- Đã phân biệt offset log, commit log và trạng thái đích?
- State schema, operator và cấu hình còn tương thích khi restart?
- Sink có giao thức đúng với retry và output mode đang dùng?
- Namespace batch idempotency sống đúng vòng đời checkpoint?
- Có phân biệt replay kỹ thuật với sự kiện nghiệp vụ trùng?
- Log/monitor giữ query id, runId, batchId, progress và diagnostic?
- Đã kiểm tra dữ liệu sau restart, không chỉ thư mục hoặc isActive?
- Backup/migration/rebuild có điểm nhất quán và phép đối chiếu?
- Lỗi được truyền lên bộ điều phối, không biến thành thành công giả?

Quản lý checkpoint tốt là quản lý một lịch sử xử lý có thể giải thích và khôi phục. Nó cần cùng lúc tiến độ nguồn, state tính toán và giao thức công bố đích; một đường dẫn tồn tại chỉ là điểm bắt đầu.
