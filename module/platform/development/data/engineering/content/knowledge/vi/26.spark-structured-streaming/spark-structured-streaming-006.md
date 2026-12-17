# Khử trùng và giới hạn trạng thái trong dữ liệu luồng

Một sự kiện có thể xuất hiện nhiều lần vì producer retry, ứng dụng gửi lại, dữ liệu được nạp lại hoặc một batch được thực thi lại sau lỗi. Muốn chỉ tính một lần, hệ thống phải định nghĩa “cùng sự kiện” là gì và nhớ những khóa đã thấy trong phạm vi cần thiết.

Trong một luồng không có điểm kết thúc, nhớ mọi khóa mãi mãi có thể làm state tăng liên tục. Giới hạn state lại tạo một đánh đổi: hệ thống không thể vừa quên mọi khóa cũ, vừa tự bảo đảm nhận ra mọi bản trùng đến ở bất kỳ thời điểm nào trong tương lai.

Bài dùng **Spark/PySpark 3.5.6**, chủ yếu micro-batch Structured Streaming. API dropDuplicatesWithinWatermark được bổ sung từ Spark 3.5.0. Mọi mã và kịch bản kiểm tra trong bài là **ví dụ giảng dạy chưa được thực thi**. Các tính toán tài nguyên là giả định minh họa, không phải benchmark đã đo.

## 1. Mục tiêu và hợp đồng cần xác định

Sau bài này, người học có thể:

- Phân biệt replay kỹ thuật, bản trùng nghiệp vụ và bản cập nhật hợp lệ.
- Chọn khóa khử trùng phù hợp với grain của sự kiện.
- Phân biệt dropDuplicates không giới hạn, khóa có event time và dropDuplicatesWithinWatermark.
- Giải thích watermark, dữ liệu quá muộn và thời điểm dọn state.
- Kiểm tra khử trùng qua nhiều micro-batch và restart.
- Ước lượng/quan sát state, giữ dữ liệu gốc và xử lý những sự kiện ngoài phạm vi bảo đảm.

Trong Data Engineering, bản trùng có thể làm fact/mart bị cộng lặp, còn khử trùng quá mạnh có thể xóa giao dịch hợp lệ. Vì vậy, quyết định khử trùng thuộc hợp đồng dữ liệu trước khi trở thành một phép tối ưu bộ nhớ.

Một hợp đồng tối thiểu cần trả lời:

| Câu hỏi | Ví dụ quyết định |
|---|---|
| Grain | Một hàng là một lần mua, một sự kiện hay một phiên bản thay đổi? |
| Khóa | tenant_id cùng event_id |
| Payload | Cùng khóa có được phép khác amount không? |
| Thời gian | event_time lấy từ đâu, timezone và đơn vị nào? |
| Phạm vi trùng | Các bản của cùng sự kiện có thể cách nhau bao lâu? |
| Dữ liệu muộn | Phần quá muộn được giữ/bù/đối chiếu ở đâu? |
| Hết state | Một ID xuất hiện lại sau khi đã quên sẽ được xử lý thế nào? |
| Sink | Retry ghi ở đích có được chống áp dụng lặp riêng không? |

Không dùng một con số watermark để thay cho tất cả các câu trả lời này.

## 2. Ba loại “trùng” cần tách biệt

### 2.1. Replay cùng bản ghi nguồn

Một batch thất bại có thể được thực thi lại từ phạm vi nguồn đã ghi nhận. Giao thức checkpoint và sink cần xử lý replay để không tạo tác dụng phụ lặp ngoài dự kiến.

Đó không nhất thiết là một bản ghi nguồn mới. Khử trùng nghiệp vụ không thay thế giao thức commit/idempotence của đích, đặc biệt với callback tùy chỉnh.

### 2.2. Cùng sự kiện ở vị trí nguồn khác

Producer gửi E1901 hai lần có thể tạo hai Kafka record ở hai offset khác nhau. Engine có thể đọc mỗi record theo đúng tiến độ mà vẫn đưa hai bản của cùng sự kiện nghiệp vụ vào pipeline.

Khóa (topic, partition, offset) hữu ích cho lineage của bản ghi nguồn, nhưng không làm hai lần publish của E1901 trở thành cùng khóa. Muốn nhận ra cùng sự kiện, cần event identity ổn định qua retry.

### 2.3. Cập nhật hợp lệ hoặc sự kiện khác của cùng thực thể

Hai lần mua của cùng customer_id không phải bản trùng. Hai trạng thái của cùng order_id cũng có thể là hai thay đổi hợp lệ.

Với CDC, khóa thực thể thường cần đi cùng phiên bản, sequence hoặc vị trí thay đổi theo hợp đồng. dropDuplicates(["order_id"]) có thể giữ lại một bản cũ và bỏ mọi cập nhật tiếp theo.

Khử trùng không phải phép chọn “bản mới nhất”. Nó không tự hiểu thứ tự nghiệp vụ, delete event, before/after image hoặc quan hệ cập nhật.

## 3. Thiết kế khóa và xử lý xung đột trước

### 3.1. Khóa phải theo đúng namespace

Nếu event_id chỉ duy nhất trong tenant, dùng tenant_id và event_id. Nếu mỗi producer tự tạo ID trong namespace riêng, cần bảo vệ tính duy nhất liên producer.

Không thêm ingestion_timestamp, Kafka offset hoặc một UUID mới vào khóa khử trùng khi các trường ấy thay đổi ở mỗi lần retry: hai bản trùng sẽ không còn cùng khóa.

Không dùng toàn bộ hàng theo mặc định nếu payload chứa trường thay đổi giữa các bản gửi lại. Cùng event_id nhưng event_time được gán lại có thể trở thành hai hàng khác nhau khi event_time thuộc khóa.

### 3.2. Null và chuẩn hóa

Các hàng thiếu event_id không có một identity đủ tin cậy. Nếu cho chúng đi vào cùng phép khử trùng, chúng có thể bị gom theo các giá trị null của subset và làm mất những sự kiện khác nhau.

Đặt chính sách rõ: reject/quarantine, sửa bằng nguồn tin cậy hoặc dùng một quy tắc identity được thiết kế riêng. Không thay mọi ID thiếu bằng chuỗi "UNKNOWN" rồi gọi đó là khử trùng đúng.

Chuẩn hóa phải theo hợp đồng:

- Có được trim khoảng trắng không?
- ID có phân biệt hoa/thường không?
- Mã "0012" có khác "12" không?
- Một ID số có nguy cơ mất precision khi cast không?

Một hàm lower/trim tưởng là làm sạch có thể gộp các ID hợp lệ khác nhau nếu nguồn có phân biệt chúng.

### 3.3. Cùng khóa nhưng payload khác

Giả sử cùng event_id=E1901 có amount=100 và amount=900. dropDuplicates không phải công cụ xác minh hai payload tương đương hoặc chọn 900 theo event_time.

Nếu các hàng cùng khóa khác các cột không nằm trong subset, không dựa vào việc dòng nào “đến trước trong file” để chọn payload đúng trong xử lý phân tán. Cũng không suy “first” là event_time nhỏ nhất hay “latest” theo sequence.

Các lựa chọn cần được quyết định riêng:

- Coi đây là vi phạm hợp đồng và đưa vào luồng đối chiếu.
- Chọn phiên bản theo một sequence/thứ tự nghiệp vụ đầy đủ.
- Lưu lịch sử thay đổi rồi dựng trạng thái cuối ở một bước khác.
- Khử trùng trên identity của từng phiên bản thay vì identity thực thể.

Có thể dùng hash payload để phát hiện xung đột trong một thiết kế, nhưng phải canonical hóa trường/kiểu/null và xét va chạm. Hash không tự tạo một identity nghiệp vụ đáng tin cậy.

## 4. Ba cách khử trùng trong Spark 3.5.6

### 4.1. dropDuplicates theo ID, không có watermark

~~~python
deduplicated = valid_events.dropDuplicates(["event_id"])
~~~

Trên streaming DataFrame, Spark giữ thông tin đã thấy qua các trigger để loại trùng. Nếu không có cơ chế hết hạn thích hợp, số khóa riêng biệt tăng theo lịch sử. Xem [DataFrame.dropDuplicates 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.dropDuplicates.html).

Cách này phù hợp để hiểu bảo đảm nhớ khóa dài hạn, nhưng không phải mặc định tốt cho luồng có cardinality không giới hạn. Checkpoint bền vững giúp khôi phục state; nó không làm state tự nhỏ đi.

### 4.2. Watermark cộng khóa event_id và event_time

~~~python
deduplicated = (
    valid_events
    .withWatermark("event_time", "10 minutes")
    .dropDuplicates(["event_id", "event_time"])
)
~~~

Khóa so sánh là **cặp** ID–timestamp. Hai bản cùng ID và cùng event_time có thể bị loại trùng; cùng ID nhưng event_time khác nhau là hai khóa khác nhau.

Nếu hợp đồng bảo đảm mọi bản trùng giữ nguyên event_time, cách này có thể đáp ứng yêu cầu trong phạm vi dữ liệu được xử lý và dọn state theo thời gian. Nếu timestamp được gán lại ở mỗi retry, nó có thể không khử được những bản trùng cần khử.

### 4.3. Chỉ gắn watermark rồi dropDuplicates theo ID chưa đủ để kết luận state có hạn

~~~python
# Không xem đây là công thức bảo đảm dọn state theo ID ở Spark 3.5.6.
deduplicated = (
    valid_events
    .withWatermark("event_time", "10 minutes")
    .dropDuplicates(["event_id"])
)
~~~

Với operator dedup truyền thống ở mốc đang xét, việc dọn khóa dựa trên metadata watermark trong khóa. Chỉ gọi withWatermark trên một cột không thuộc khóa không tự tạo thời hạn cho mọi ID.

Vì thế cần đọc API/operator thực tế, không chỉ nhìn thấy chữ withWatermark trong code. Nếu muốn khử theo ID trong một horizon nhưng không buộc event_time là một phần identity, xem API ở mục tiếp theo.

### 4.4. dropDuplicatesWithinWatermark theo ID

~~~python
deduplicated = (
    valid_events
    .withWatermark("event_time", "10 minutes")
    .dropDuplicatesWithinWatermark(["event_id"])
)
~~~

API này dùng được với streaming DataFrame đã đặt watermark ở đầu vào. Nó hỗ trợ khử trùng theo subset không cần chứa event_time, với bảo đảm có phạm vi thời gian và loại dữ liệu quá muộn. Xem [dropDuplicatesWithinWatermark 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.dropDuplicatesWithinWatermark.html).

Cốt lõi hợp đồng của API: các bản của cùng sự kiện được khử trong phạm vi được bảo đảm khi khoảng cách event-time giữa bản sớm nhất và muộn nhất nhỏ hơn delay threshold. Chọn threshold dài hơn khoảng chênh timestamp tối đa cần bảo đảm giữa các bản trùng.

Không diễn giải thành:

- Mọi ID chỉ ra đúng một lần trong toàn lịch sử.
- Mỗi ID bị quên đúng 10 phút theo đồng hồ treo tường.
- Bản duy nhất đến quá muộn luôn được giữ.
- Timestamp mới của bản trùng sẽ luôn làm thời hạn kéo dài vô hạn.

### 4.5. Bảng lựa chọn

| Yêu cầu | Ứng viên | Điều phải kiểm tra |
|---|---|---|
| Nhớ mọi ID đã thấy không có hạn | dropDuplicates(["event_id"]) | State tăng, chi phí lưu/khôi phục và hợp đồng dài hạn |
| Bản trùng giữ nguyên timestamp | Watermark + dropDuplicates(["event_id","event_time"]) | Identity là cặp, dữ liệu quá muộn và dọn state |
| Bản trùng có timestamp khác trong phạm vi đã chốt | Watermark + dropDuplicatesWithinWatermark(["event_id"]) | Chênh event-time, lateness và ID xuất hiện lại sau hết hạn |
| Chọn phiên bản mới nhất | Logic version/sequence riêng | Không thay bằng dropDuplicates |
| Duy nhất vĩnh viễn ở đích với state stream có hạn | Thiết kế đích/ledger/upsert có bảo đảm | Dung lượng/lifecycle index và giao thức retry |

Đây là các ứng viên theo hợp đồng, không phải lời khuyên chọn một API cho mọi luồng.
## 5. Watermark giới hạn thông tin cần nhớ như thế nào?

### 5.1. Event time khác processing time

- **Event time** là thời điểm sự kiện theo cột dữ liệu đã chọn.
- **Processing time** là thời điểm engine xử lý.
- **Ingestion time** là thời điểm nguồn/ingest nhận dữ liệu theo định nghĩa hệ thống.

Với một nguồn đơn giản, có thể hình dung watermark từ max event_time đã quan sát trừ delay, cùng quy tắc cập nhật không lùi. Nhưng watermark áp dụng cho operator ở batch hiện tại có thể chậm hơn mốc vừa quan sát; không phải một phép lọc dựa trên now().

Xem [DataFrame.withWatermark 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html). API nêu rõ dữ liệu đến muộn hơn threshold đôi khi vẫn có thể được xử lý; không xem threshold như đồng hồ đếm ngược có độ chính xác tức thời.

Nếu event time không tiến, ngồi chờ 10 phút thực không tự tạo max event_time mới. Một batch không có dữ liệu có thể áp dụng việc dọn đã được watermark trước đó cho phép; nó không tự phát minh thời gian sự kiện của tương lai.

### 5.2. Hai quyết định khác nhau: bỏ dữ liệu muộn và quên khóa

Với dedup có watermark, hệ thống cần:

1. Kiểm tra hàng đầu vào có quá muộn theo watermark áp dụng hay không.
2. Với hàng còn được xét, tra khóa đã thấy để quyết định phát ra hay bỏ trùng.
3. Dọn state đủ điều kiện hết hạn theo operator.

Một sự kiện duy nhất nhưng quá muộn có thể bị bỏ ở bước 1. Không có state của ID ấy không đồng nghĩa engine sẽ cho nó qua.

Ngược lại, một ID đã bị dọn có thể xuất hiện lại với event_time còn hợp lệ và được xem là mới ở phạm vi state hiện tại. Đó là giới hạn đã chấp nhận của thiết kế có horizon.

~~~mermaid
flowchart TD
    A[Sự kiện đã validate] --> B{Quá muộn theo watermark áp dụng?}
    B -->|Có| C[Bị loại theo chính sách thời gian]
    B -->|Không| D{Khóa còn trong state?}
    D -->|Có| E[Bỏ bản trùng]
    D -->|Không| F[Phát ra và lưu thông tin khóa]
    F --> G[Commit state theo giao thức]
    E --> G
    G --> H[Dọn state đủ điều kiện theo operator]
~~~

Sơ đồ là mô hình giải thích, không phải chỉ thị tự viết lại operator bằng một dictionary trên driver.

### 5.3. Chi tiết phiên bản giúp tránh hiểu nhầm về TTL

Trong implementation dropDuplicatesWithinWatermark của Spark 3.5.6, thông tin của một khóa mới có thời điểm hết hạn gắn với event time của hàng được lưu cộng delay. Việc dọn so thời điểm đó với watermark dùng cho eviction. Bản trùng không mặc định cập nhật thành một TTL “kể từ lần thấy gần nhất”.

Trong dedup truyền thống, cơ chế dọn khóa theo watermark lại cần thông tin thời gian trong khóa. Xem [các operator dedup trong statefulOperators.scala 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/statefulOperators.scala).

Đây là chi tiết của mốc phiên bản để hiểu hành vi, không phải API cho ứng dụng sửa state.

Ví dụ **giả định đã biết watermark áp dụng** với delay=10 phút:

| Thông tin | Giá trị |
|---|---|
| Hàng đầu tiên được lưu của khóa K | event_time=10:00 |
| Mốc hết hạn minh họa theo implementation trên | 10:10 |
| Watermark dùng dọn state hiện tại | 10:05 |
| Kết luận | Chưa đủ điều kiện dọn khóa theo mốc này |

Nếu sau đó watermark eviction vượt 10:10 và batch dọn được thực thi, state có thể bị loại. Vì watermark tự đi sau max event time, thời gian giữ không nên được tính đơn giản là “delay phút kể từ lúc hàng đến”.

Không dự báo state chính xác bằng unique_rate×delay rồi coi đó là giới hạn cứng.

### 5.4. Timestamp sai có thể làm mất dữ liệu đúng

Một hàng có event_time nhảy xa vào tương lai có thể làm watermark tiến quá mạnh, khiến những sự kiện bình thường sau đó bị xem là quá muộn. Watermark không tự lùi để sửa hậu quả.

Validate timestamp trước operator watermark:

- Parse đúng kiểu, đơn vị giây/millisecond và timezone.
- Có chính sách cho null/parse lỗi.
- Đặt miền thời gian và độ lệch hợp lý theo hợp đồng nguồn.
- Phân biệt backfill với sự kiện thời gian thực.
- Lưu nhận diện nguồn và lý do reject/quarantine.

Không dùng giới hạn cứng dựa trên đồng hồ hiện tại một cách tùy tiện cho mọi replay: dữ liệu lịch sử hợp lệ có thể bị loại. Dùng các mốc và chính sách thích hợp với luồng, giữ khả năng tái hiện quyết định.

Lưu nguồn thô bền vững trước lớp có watermark giúp còn dữ liệu để đối chiếu/bù. Metric droppedByWatermark thường không tự chứa payload từng hàng bị bỏ.

### 5.5. Nhiều nguồn có thể làm watermark toàn cục tiến chậm

Với nhiều input watermark, chính sách toàn cục có thể phải chờ nguồn chậm nhất. WatermarkTracker 3.5.6 dùng min làm chính sách mặc định và có lựa chọn max; xem [WatermarkTracker.scala](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/WatermarkTracker.scala).

Một nguồn bị đứng có thể giữ state lâu hơn kỳ vọng. Chọn max có thể giúp watermark tiến nhanh nhưng làm dữ liệu của nguồn chậm bị loại mạnh hơn. Đây là thay đổi về độ đầy đủ cần được chấp nhận và kiểm tra, không phải một nút giảm memory miễn phí.

## 6. Chọn horizon theo dữ liệu và yêu cầu nghiệp vụ

### 6.1. Có ít nhất hai phân bố cần hiểu

1. **Độ đến muộn:** một sự kiện đến chậm thế nào so với tiến độ event time mà query quan sát.
2. **Khoảng chênh timestamp của các bản trùng:** earliest/latest event_time của các bản cùng identity cách nhau bao nhiêu.

Hai đại lượng không đồng nhất. Một producer có thể gửi lại sau một giờ thực nhưng giữ nguyên event_time; khoảng chênh timestamp bằng 0, song bản gửi lại có thể đã quá muộn so với watermark. Producer khác gán timestamp mới cho retry, làm chính khoảng chênh timestamp tăng.

Chọn delay bằng profile nguồn, sự cố có thể xảy ra và mục tiêu độ đầy đủ. Nếu mọi bản trùng có thể quay lại sau thời gian không giới hạn và cần duy nhất vĩnh viễn, một state horizon hữu hạn đơn lẻ không cung cấp đủ bảo đảm.

### 6.2. Đánh đổi cần công bố

| Delay/horizon lớn hơn | Delay/horizon nhỏ hơn |
|---|---|
| Có thể bảo vệ phạm vi lateness/trùng rộng hơn | Có thể dọn state sớm hơn khi watermark tiến |
| State và chi phí checkpoint có thể tăng | Nguy cơ bỏ dữ liệu duy nhất muộn tăng |
| Khôi phục/commit có thể nặng hơn | Bản ID cũ quay lại có thể vượt phạm vi nhớ |
| Một số kết quả downstream có thể chờ lâu hơn | Cần đối chiếu/bù lịch sử rõ hơn |

Không giảm delay chỉ vì memory tăng mà không đánh giá dữ liệu bị bỏ. Nếu delay nhỏ là lựa chọn nghiệp vụ, lưu rõ giới hạn bảo đảm và cách xử lý phần ngoài giới hạn.

### 6.3. Khi cần tính duy nhất dài hạn

Có thể kết hợp:

- Dedup có horizon trong stream để giảm phần lớn bản trùng sớm.
- Một tầng đích có khóa duy nhất/upsert hoặc ledger phù hợp.
- Bảng dữ liệu thô và job đối chiếu/bù.
- Identity/version ổn định do producer cung cấp.

Tầng đích cũng phải quản lý dung lượng, lifecycle và transaction của index/ledger. Chuyển việc nhớ ID từ Spark sang database không làm yêu cầu “nhớ vô hạn” biến mất.

Nếu chỉ gắn batchId cho foreachBatch, nó giúp nhận diện retry batch theo giao thức đã thiết kế, không tự khử hai bản cùng event_id nằm ở hai batch khác nhau. API [foreachBatch 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.foreachBatch.html) không thay thế identity nghiệp vụ.

## 7. Giới hạn state cần cả logic lẫn capacity

### 7.1. Ước lượng bằng một horizon cư trú thực tế

Một mô hình sơ bộ:

~~~text
N_state ≈ tốc độ khóa riêng biệt mới × thời gian khóa thực sự còn giữ
Dung lượng ≈ N_state × byte mỗi entry + overhead của provider
~~~

Thời gian giữ ở đây là **horizon cư trú thực tế hoặc giả định đã có cơ sở**, không mặc định bằng delay watermark. Phân bố event time, watermark bị đứng, batch size và cách dọn đều ảnh hưởng.

Ví dụ **tính toán giả định**:

~~~text
3.000 khóa riêng biệt mới/giây
Horizon cư trú giả định: 1.200 giây
N_state ≈ 3.600.000 entry

Mỗi entry giả định 120 byte:
3.600.000 × 120 = 432.000.000 byte ≈ 412 MiB
~~~

120 byte là giả định học tập, không phải kích thước entry Spark. Chưa tính đầy đủ key serialization, metadata, cấu trúc lưu trữ, cache/buffer, checkpoint hoặc độ lệch giữa partition.

Nếu một số partition lớn hơn nhiều mức trung bình, executor/task đó có thể là giới hạn trước khi tổng cluster hết memory. Ngược lại, nhiều bản trùng trên cùng một khóa không làm số entry tăng như cùng số hàng có ID khác nhau.

### 7.2. Những cách giảm chi phí không đổi identity

- Chỉ mang các cột downstream thực sự cần.
- Giữ khóa có biểu diễn gọn nhưng không làm mất namespace/precision.
- Tránh dùng payload hoặc một struct rất rộng làm khóa khi không cần.
- Phân phối state/task phù hợp với cấu hình được hỗ trợ.
- Theo dõi state từng operator và phân bố task, không chỉ tổng.
- Giữ checkpoint và provider trên storage có độ trễ/dung lượng phù hợp.

Không băm ID rồi bỏ bản gốc mà không xét va chạm và khả năng đối chiếu. Không đổi khóa hoặc số partition state trên checkpoint đang dùng như một thao tác tùy ý.

### 7.3. RocksDB không tự tạo TTL nghiệp vụ

Một state provider khác có thể thay cách dùng bộ nhớ/đĩa và chi phí truy cập. Nó không thay câu hỏi khóa nào được giữ bao lâu theo semantics operator.

RocksDB có native memory và các metric riêng; [RocksDBStateStoreProvider 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/state/RocksDBStateStoreProvider.scala) thực hiện giao thức phiên bản/commit của provider. Không kết luận chuyển provider làm mọi state trở thành có hạn hoặc RSS bằng 0.

Các giới hạn memory của provider là quản lý tài nguyên, khác giới hạn số ID phải nhớ để bảo đảm dữ liệu. State có thể vẫn tăng trên đĩa nếu không có eviction phù hợp.

### 7.4. Checkpoint giữ qua restart nhưng không phải bảng duy nhất toàn cầu

Cùng query và checkpoint tương thích có thể khôi phục khóa đã thấy. Tạo checkpoint mới tạo lịch sử state mới; không dựa vào output đã có để mặc định dedup state cũng được dựng lại.

Mỗi query độc lập có state riêng. Hai query xử lý hai nhánh rồi union đầu ra không tự chia sẻ tập ID đã thấy. Với dedup toàn cục, thiết kế ranh giới chung hoặc giao thức đích phù hợp, thay vì giả định mỗi query cục bộ là đủ.

## 8. S137: dữ liệu mẫu để phân biệt ba cơ chế

Dữ liệu S137 được dựng riêng cho bài. Mỗi event_id là identity sự kiện; amount_unit là số nguyên đơn vị học tập. Các bản trùng trong ca gốc có cùng payload nghiệp vụ, chỉ một bản retry thay event_time.

Tất cả thời gian dưới đây ở ngày **2026-11-01, UTC**.

| File đưa vào tuần tự | event_id | event_time | amount_unit | Vai trò |
|---|---|---|---:|---|
| 001 | E1901 | 10:00 | 100 | Bản gốc |
| 001 | E1902 | 10:02 | 80 | Sự kiện khác |
| 001 | E1901 | 10:00 | 100 | Trùng hệt |
| 002, sau lần chạy đầu kết thúc | E1901 | 10:04 | 100 | Retry, timestamp khác |
| 002 | E1903 | 10:06 | 50 | Sự kiện khác |

Với delay=10 phút và các hàng còn trong phạm vi xử lý, expected:

| Cách xử lý | Output logic sau hai file | Số hàng | Tổng amount_unit |
|---|---|---:|---:|
| Không dedup | Giữ cả năm hàng | 5 | 430 |
| dropDuplicates theo event_id | E1901 một lần, E1902, E1903 | 3 | 230 |
| Watermark + dedup theo ID và time | E1901 tại 10:00 và 10:04, E1902, E1903 | 4 | 330 |
| Watermark + dropDuplicatesWithinWatermark theo ID | E1901 một lần, E1902, E1903 | 3 | 230 |

Ở ca staged này, E1901 đầu tiên đã được xử lý ở file 001 trước khi file 002 xuất hiện. Hai bản trong file 001 có payload/time giống hệt, nên việc giữ bản nào không làm đổi expected.

Bảng chỉ cho thấy kết quả nhỏ, không chứng minh state của dedup ID không giới hạn sẽ ổn trên luồng lâu dài. Cũng không dùng batch dropDuplicates để chứng minh behavior qua nhiều trigger.
## 9. Ví dụ PySpark: kiểm tra qua nhiều lần chạy

### 9.1. Phạm vi và chuẩn bị

Ví dụ dành cho **Spark 3.5.6, PySpark classic, một máy thực hành** có local filesystem mà mọi task đọc được. SparkSession do môi trường cung cấp, được dùng riêng cho bài này. Không lấy đường dẫn local của driver làm thiết kế checkpoint bền vững trên cluster nhiều node.

Các query dùng native Parquet file sink và checkpoint riêng. Mã không xóa thư mục đã có; chọn một thư mục tuyệt đối mới do bài thực hành sở hữu.

~~~python
import json
from pathlib import Path

from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, TimestampType, LongType,
)

# Giả định session cô lập; giữ các cấu hình này qua restart bài thực hành.
spark.conf.set("spark.sql.session.timeZone", "UTC")
spark.conf.set("spark.sql.shuffle.partitions", "2")

lab_root = Path("<absolute-new-local-training-root>")
if not lab_root.is_absolute():
    raise ValueError("TRAINING_ROOT_MUST_BE_ABSOLUTE")
lab_root = lab_root.resolve()
lab_root.mkdir(parents=True, exist_ok=False)

input_dir = lab_root / "input"
input_dir.mkdir()

event_schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("event_time", TimestampType(), True),
    StructField("amount_unit", LongType(), True),
])


def publish_while_queries_stopped(filename, rows):
    # Chỉ thêm file khi các query của bài chưa chạy/đã kết thúc.
    with (input_dir / filename).open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def read_valid_events(spark):
    raw = (
        spark.readStream
        .schema(event_schema)
        .option("mode", "FAILFAST")
        .option("timestampFormat", "yyyy-MM-dd'T'HH:mm:ssXXX")
        .option("maxFilesPerTrigger", 1)
        .json(input_dir.as_uri())
    )

    # Miền thời gian cố định chỉ cho fixture S137.
    # Production/replay cần miền và chính sách phù hợp nguồn.
    lower_bound = F.lit("2026-11-01 00:00:00").cast("timestamp")
    upper_bound = F.lit("2026-11-02 00:00:00").cast("timestamp")
    valid = (
        F.col("event_id").isNotNull()
        & (F.length(F.trim(F.col("event_id"))) > 0)
        & F.col("event_time").isNotNull()
        & (F.col("event_time") >= lower_bound)
        & (F.col("event_time") < upper_bound)
        & F.col("amount_unit").isNotNull()
        & (F.col("amount_unit") >= 0)
    )

    return raw.filter(valid).select(
        "event_id", "event_time", "amount_unit"
    )
~~~

Mã kiểm tra ID không rỗng nhưng không thay đổi nội dung ID; ca gốc không có khoảng trắng. Nếu hợp đồng cho phép chuẩn hóa, phải áp cùng quy tắc nhất quán trước khi tạo khóa.

Ví dụ chỉ giữ hàng valid để tập trung vào dedup; nó chưa triển khai đầu ra quarantine. Trong hệ thống vận hành, cần giữ dữ liệu thô và ghi nhận/số lượng hàng bị loại theo thiết kế. Không đưa timestamp null hoặc sai miền vào watermark rồi hy vọng operator tự sửa.

Hàm publish chỉ dùng khi query dừng, tránh đọc file đang ghi dở. Producer chạy đồng thời cần giao thức công bố file hoàn chỉnh theo filesystem; hàm trên không cung cấp giao thức ấy.

### 9.2. Dựng bốn query độc lập

~~~python
MODES = ["none", "id_forever", "id_time", "within_watermark"]


def build_variant(events, mode):
    if mode == "none":
        return events
    if mode == "id_forever":
        return events.dropDuplicates(["event_id"])
    if mode == "id_time":
        return (
            events.withWatermark("event_time", "10 minutes")
            .dropDuplicates(["event_id", "event_time"])
        )
    if mode == "within_watermark":
        return (
            events.withWatermark("event_time", "10 minutes")
            .dropDuplicatesWithinWatermark(["event_id"])
        )
    raise ValueError("UNKNOWN_TRAINING_VARIANT")


def output_uri(mode):
    return (lab_root / (mode + "-output")).as_uri()


def checkpoint_uri(mode):
    return (lab_root / (mode + "-checkpoint")).as_uri()


def start_variant(spark, mode):
    events = read_valid_events(spark)
    result = build_variant(events, mode)
    return (
        result.writeStream
        .queryName("s137_" + mode)
        .format("parquet")
        .outputMode("append")
        .option("path", output_uri(mode))
        .option("checkpointLocation", checkpoint_uri(mode))
        .trigger(availableNow=True)
        .start()
    )


def await_trial(query, timeout_seconds=60):
    try:
        completed = query.awaitTermination(timeout_seconds)
        if not completed:
            raise TimeoutError("TRAINING_QUERY_DID_NOT_FINISH")
        assert query.exception() is None
    finally:
        if query.isActive:
            query.stop()


def read_output(spark, mode):
    data = spark.read.parquet(output_uri(mode))
    assert [
        (field.name, field.dataType)
        for field in data.schema.fields
    ] == [
        ("event_id", StringType()),
        ("event_time", TimestampType()),
        ("amount_unit", LongType()),
    ]

    # Format timestamp bằng Spark SQL trong timezone UTC đã đặt,
    # tránh phụ thuộc timezone khi Python biểu diễn datetime local.
    return sorted(
        (r.event_id, r.event_time_text, r.amount_unit)
        for r in data.select(
            "event_id",
            F.date_format(
                "event_time", "yyyy-MM-dd HH:mm:ss"
            ).alias("event_time_text"),
            "amount_unit",
        ).collect()
    )
~~~

availableNow giúp xử lý dữ liệu sẵn có rồi kết thúc theo khả năng source/trigger. awaitTermination có thể ném lỗi truy vấn; helper không nuốt lỗi đó. Tham khảo [StreamingQuery.awaitTermination 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.awaitTermination.html).

60 giây là timeout bảo vệ minh họa, không phải cam kết latency. Helper chỉ dừng query nó sở hữu, không dừng SparkSession.

Schema assertion chủ ý kiểm tra tên/thứ tự/kiểu; nullable và metadata chưa thuộc điều kiện này. collect chỉ phù hợp vì output rất nhỏ. Không chạy read_output trên toàn bộ nguồn production.

### 9.3. Chạy file 001 rồi thêm file 002

~~~python
first_rows = [
    {
        "event_id": "E1901",
        "event_time": "2026-11-01T10:00:00Z",
        "amount_unit": 100,
    },
    {
        "event_id": "E1902",
        "event_time": "2026-11-01T10:02:00Z",
        "amount_unit": 80,
    },
    {
        "event_id": "E1901",
        "event_time": "2026-11-01T10:00:00Z",
        "amount_unit": 100,
    },
]
second_rows = [
    {
        "event_id": "E1901",
        "event_time": "2026-11-01T10:04:00Z",
        "amount_unit": 100,
    },
    {
        "event_id": "E1903",
        "event_time": "2026-11-01T10:06:00Z",
        "amount_unit": 50,
    },
]

publish_while_queries_stopped("001.json", first_rows)

first_queries = {}
for mode in MODES:
    query = start_variant(spark, mode)
    await_trial(query)
    first_queries[mode] = query

expected_first_unique = [
    ("E1901", "2026-11-01 10:00:00", 100),
    ("E1902", "2026-11-01 10:02:00", 80),
]
assert read_output(spark, "none") == sorted(
    expected_first_unique
    + [("E1901", "2026-11-01 10:00:00", 100)]
)
for mode in ["id_forever", "id_time", "within_watermark"]:
    assert read_output(spark, mode) == expected_first_unique

publish_while_queries_stopped("002.json", second_rows)

second_queries = {}
for mode in MODES:
    query = start_variant(spark, mode)
    await_trial(query)
    second_queries[mode] = query
    assert query.id == first_queries[mode].id
    assert query.runId != first_queries[mode].runId

expected_id = [
    ("E1901", "2026-11-01 10:00:00", 100),
    ("E1902", "2026-11-01 10:02:00", 80),
    ("E1903", "2026-11-01 10:06:00", 50),
]
expected_pair = sorted(
    expected_id + [("E1901", "2026-11-01 10:04:00", 100)]
)
expected_none = sorted(
    expected_pair + [("E1901", "2026-11-01 10:00:00", 100)]
)

assert read_output(spark, "none") == expected_none
assert read_output(spark, "id_forever") == expected_id
assert read_output(spark, "id_time") == expected_pair
assert read_output(spark, "within_watermark") == expected_id
~~~

Expected được viết từ bảng S137, không được sinh bằng cách gọi lại chính API cần kiểm tra. List giữ số lần xuất hiện; nếu output có thêm một hàng trùng, assertion phải phát hiện.

Các query khởi động tuần tự, có checkpoint/output riêng và dùng cùng các file nguồn. Lần thứ hai dùng lại checkpoint của đúng variant, không lấy state của operator này dùng cho operator khác.

Kịch bản kiểm tra khử trùng qua batch và restart sau khi query kết thúc. Nó chưa chứng minh behavior khi kill driver giữa commit, retention nguồn hết hạn hoặc sink tùy chỉnh ghi một phần.

## 10. Mở rộng S137: dọn state, dữ liệu quá muộn và ID quay lại

Phần này chỉ tiếp tục variant **within_watermark**. Ba variant còn lại không được chạy thêm trong kịch bản này. Mọi file được đưa vào khi query trước đã kết thúc.

### 10.1. Đẩy event-time tiến lên bằng một sự kiện hợp lệ

Thêm file 003:

| event_id | event_time, UTC | amount_unit |
|---|---|---:|
| E1904 | 2026-11-01 11:00 | 40 |

Đây là sự kiện hợp lệ trong dữ liệu học tập, không phải kỹ thuật bơm timestamp giả để ép watermark trên production.

Ở mốc single-stream này, max event time mới tạo mốc watermark kỳ vọng 10:50 sau khi cập nhật được áp dụng. Cần xem progress và dọn state thực tế trước khi đưa ca tiếp theo, không chỉ sleep 10 phút.

~~~python
from datetime import datetime, timezone


def max_reported_watermark(query):
    values = []
    for progress in query.recentProgress:
        text = progress.get("eventTime", {}).get("watermark")
        if text is not None:
            values.append(
                datetime.fromisoformat(text.replace("Z", "+00:00"))
            )
    return max(values) if values else None


def removed_state_rows_in_run(query):
    return sum(
        int(operator.get("numRowsRemoved", 0))
        for progress in query.recentProgress
        for operator in progress.get("stateOperators", [])
    )


publish_while_queries_stopped("003.json", [
    {
        "event_id": "E1904",
        "event_time": "2026-11-01T11:00:00Z",
        "amount_unit": 40,
    }
])

cleanup_query = start_variant(spark, "within_watermark")
await_trial(cleanup_query)

watermark = max_reported_watermark(cleanup_query)
assert watermark is not None
assert watermark >= datetime(
    2026, 11, 1, 10, 50, tzinfo=timezone.utc
)
assert removed_state_rows_in_run(cleanup_query) >= 3
~~~

Ba khóa E1901/E1902/E1903 đã có event time đầu trong khoảng 10:00–10:06. Ở implementation đang xét, watermark eviction tiến đủ để dọn chúng sau khi batch thích hợp được thực hiện.

AvailableNow và lượt không dữ liệu có thể phục vụ việc áp dụng watermark/dọn state. Ví dụ cố ý xác minh điều kiện qua progress trước khi tiếp tục. Nếu assertion chưa đạt, điều tra cấu hình no-data batch, watermark thực, phiên bản và query execution; không coi việc chờ wall-clock là thay thế cho điều kiện này.

recentProgress chỉ là các cập nhật gần đây, không phải kho lịch sử vô hạn; xem [StreamingQuery.recentProgress 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.recentProgress.html). Với bài nhỏ, số batch ít; vận hành lâu dài cần lưu metric riêng theo query/run/batch.

### 10.2. Thử cả hàng duy nhất muộn và ID cũ có timestamp mới

Sau khi điều kiện watermark/eviction trên đã đạt, thêm file 004:

| event_id | event_time, UTC | amount_unit | Vai trò |
|---|---|---:|---|
| E1901 | 10:00 | 100 | Bản trùng rất cũ |
| E1905 | 10:20 | 60 | ID mới nhưng quá muộn |
| E1901 | 11:01 | 100 | ID đã quên, timestamp còn hợp lệ |

~~~python
publish_while_queries_stopped("004.json", [
    {
        "event_id": "E1901",
        "event_time": "2026-11-01T10:00:00Z",
        "amount_unit": 100,
    },
    {
        "event_id": "E1905",
        "event_time": "2026-11-01T10:20:00Z",
        "amount_unit": 60,
    },
    {
        "event_id": "E1901",
        "event_time": "2026-11-01T11:01:00Z",
        "amount_unit": 100,
    },
])

late_query = start_variant(spark, "within_watermark")
await_trial(late_query)

expected_after_expiry = [
    ("E1901", "2026-11-01 10:00:00", 100),
    ("E1901", "2026-11-01 11:01:00", 100),
    ("E1902", "2026-11-01 10:02:00", 80),
    ("E1903", "2026-11-01 10:06:00", 50),
    ("E1904", "2026-11-01 11:00:00", 40),
]
assert read_output(spark, "within_watermark") == expected_after_expiry

dropped_as_late = sum(
    int(operator.get("numRowsDroppedByWatermark", 0))
    for progress in late_query.recentProgress
    for operator in progress.get("stateOperators", [])
)
assert dropped_as_late >= 2
~~~

Output logic có năm hàng, tổng amount_unit=370. E1901 xuất hiện hai lần trong toàn lịch sử output vì bản 11:01 đến sau khi khóa cũ đã bị dọn và ngoài phạm vi bảo đảm dedup của ca.

E1905 duy nhất vẫn không được phát ra vì quá muộn. Metric late drop không đồng nghĩa mọi hàng đó đều là bản trùng. Hai quyết định này cần được báo cáo khác nhau.

Đây là expected gắn với điều kiện watermark/eviction đã kiểm tra, không phải quy tắc rằng file thứ tư hoặc batchId cụ thể luôn có behavior ấy trong mọi query.

Mã bài không tự công bố hàng bị watermark bỏ sang quarantine. Nếu cần giữ chúng để bù, dùng nguồn thô/nhánh quan sát trước operator và một thiết kế nhận diện late phù hợp, không dựa vào việc sink sau dedup còn thấy các hàng đã bị loại.
## 11. Quan sát state và giải thích số liệu

### 11.1. Cần nhiều metric, không chỉ input và output

| Dữ kiện | Câu hỏi | Điều không nên suy ra |
|---|---|---|
| numInputRows | Batch đọc bao nhiêu hàng theo metric nguồn? | Bao nhiêu sự kiện nghiệp vụ duy nhất |
| numRowsTotal | Operator/provider báo bao nhiêu hàng state hiện tại? | Số hàng output tích lũy |
| numRowsUpdated | State được thêm/cập nhật trong batch thế nào? | Mọi hàng input đều là ID mới |
| numRowsRemoved | Có dọn state trong batch không? | Dọn đúng hạn theo wall-clock |
| numRowsDroppedByWatermark | Có hàng bị loại do thời gian không? | Mọi hàng bị loại là duplicate |
| customMetrics.numDroppedDuplicateRows, khi có | Có bản bị loại vì khóa đã thấy? | Toàn bộ bản trùng đã được nhận diện vĩnh viễn |
| memoryUsedBytes và metric provider | Chi phí bộ nhớ state được báo cáo ra sao? | Tổng RSS của container hoặc dung lượng checkpoint |
| eventTime.watermark | Watermark được báo cáo đã tiến đến đâu? | Thời gian Kafka đã hoàn tất hoặc thời gian hiện tại |
| Thời gian cập nhật/dọn/commit | State có làm batch chậm không? | Chỉ cần giảm threshold là đã đúng dữ liệu |

Tên và mức chi tiết phụ thuộc phiên bản/provider/operator. Một metric không xuất hiện không tự bằng 0. Nếu cấu hình provider tắt theo dõi số hàng, giá trị total rows có thể không còn diễn giải như một bộ đếm đầy đủ.

Không cộng metric của nhiều operator rồi gọi đó là “số ID duy nhất trong toàn pipeline”. Cùng identity có thể xuất hiện trong state của nhiều bước khác nhau.

Dedup với append thường phát sự kiện được chấp nhận khi xử lý nó, không cần đợi đến lúc state hết hạn như một kết quả window đã hoàn tất. Vì vậy latency output và thời gian giữ state là hai đại lượng khác nhau.

### 11.2. Theo dõi quan hệ thay vì một ngưỡng đơn lẻ

Một hồ sơ hữu ích có:

- Tốc độ hàng đầu vào và tốc độ khóa mới.
- Tỷ lệ duplicate drop và watermark drop, phân biệt nguồn.
- Max event time, watermark và các khoảng chúng không tiến.
- State rows/byte cùng phân bố task/partition.
- Thời gian batch/commit, checkpoint I/O, retry và RSS.
- Kết quả nghiệp vụ cùng tổng kiểm soát ở đích.
- Query id/runId, checkpoint generation, artifact và cấu hình.

State rows tăng khi watermark không tiến khác với state rows tăng dù có eviction. Trường hợp thứ hai có thể do tốc độ khóa mới vượt tốc độ loại, horizon lớn hơn dự kiến hoặc phân bố thời gian thay đổi.

Không đặt một tỷ lệ duplicate chung cho mọi tenant nếu tải khác nhau. Một nguồn đột ngột có nhiều duplicate có thể là producer retry bất thường; một nguồn đột ngột không có duplicate có thể do ID bị tạo mới mỗi lần gửi, chứ chưa chắc chất lượng đã tốt hơn.

### 11.3. Không có watermark drop chưa chứng minh đầy đủ

Dữ liệu có thể bị loại trước watermark bởi filter validation, parse, source retention hoặc cổng chất lượng. Hợp đồng completeness cần theo dõi từ nguồn thô đến đầu ra, không chỉ metric operator dedup.

Nếu query dùng foreachBatch và có nhiều action, cần hiểu việc tính lại/đếm lại metric theo cách runtime thực hiện. Dùng native sink trong fixture giúp tập trung vào semantics operator; sink tùy chỉnh cần bộ kiểm thử retry riêng.

## 12. Khi state tăng ngoài dự kiến

Dùng một trình tự chẩn đoán:

1. **Kiểm tra identity:** event_id có đang thay mới theo mỗi retry, vô tình gồm ingestion timestamp hoặc payload rộng không?
2. **Kiểm tra API:** có phải dropDuplicates theo ID không giới hạn, hay chỉ gắn watermark nhưng operator không có eviction theo khóa?
3. **Kiểm tra timestamp:** kiểu, đơn vị, timezone, null, giá trị quá khứ/tương lai và miền dữ liệu.
4. **Kiểm tra watermark:** có tiến không, có nguồn chậm giữ global watermark không?
5. **Kiểm tra workload:** khóa mới, cardinality, horizon cư trú và phân bố partition có thay đổi không?
6. **Kiểm tra batch:** state update/removal có được thực thi và commit không, có lỗi hoặc lặp lại không?
7. **Kiểm tra provider/tài nguyên:** heap/native/đĩa/checkpoint có áp lực ở đâu?
8. **Đối chiếu dữ liệu:** thay đổi đề xuất có làm mất thêm sự kiện duy nhất hoặc bỏ bảo đảm cần thiết không?

| Triệu chứng | Hướng xử lý theo bằng chứng |
|---|---|
| State tăng mãi do nhớ ID vô hạn | Xác định horizon được phép hoặc tầng duy nhất dài hạn riêng |
| Event time đứng | Điều tra nguồn/timestamp; không chỉ chờ thêm phút thực |
| Timestamp nhảy tương lai | Chặn dữ liệu sai trước watermark, đánh giá phần cần bù |
| ID tăng theo mọi record | Sửa hợp đồng producer/identity nếu đó là lỗi |
| Một partition nặng | Phân bố khóa/byte và cấu hình stateful phù hợp |
| Native memory cao với provider ngoài heap | Đo ngân sách native/provider; không chỉ tăng JVM heap |
| Checkpoint lớn, restore chậm | Horizon, cardinality, storage và giao thức provider |
| Giảm delay làm late drop tăng | Đánh giá lại độ đầy đủ và phương án đối chiếu |

Không chữa state tăng bằng cách xóa checkpoint định kỳ. Cách đó quên cả tiến độ và khóa đã thấy, có thể làm lặp/mất dữ liệu ở đích.

Không tự chèn sự kiện với timestamp tương lai hoặc heartbeat giả để ép dọn state. Nó thay đổi ranh giới late-data và có thể làm mất sự kiện hợp lệ. Một giao thức heartbeat hợp lệ, nếu có, cần được thiết kế từ semantics nguồn và độ đầy đủ, không phải thủ thuật bộ nhớ.

## 13. Đặt dedup trong kiến trúc kho dữ liệu/lakehouse

### 13.1. Giữ dữ liệu thô trước quyết định có tính mất mát

Một kiến trúc có thể tách:

~~~mermaid
flowchart LR
    A[Nguồn replay được] --> B[Lớp thô bền vững và lineage]
    B --> C[Validate identity và event time]
    C --> D[Dedup có horizon]
    D --> E[Fact hoặc luồng sạch]
    B --> F[Đối chiếu và bù lịch sử]
    F --> E
~~~

Đây là mô hình trách nhiệm, không yêu cầu sao chép cùng dữ liệu vô hạn. Lớp thô và retention cần được chọn theo mục tiêu phục hồi, quyền truy cập và chi phí.

Luồng sạch có thể phục vụ biến đổi tiếp bằng Spark/dbt hoặc nạp mart. Nhưng việc ghi một fact có khóa duy nhất ở đích vẫn cần giao thức commit/upsert phù hợp; dedup trong Spark không tự làm mọi sink có transaction.

### 13.2. Ranh giới giữa các query

Tách dedup thành query riêng rồi ghi lớp trung gian có thể giúp quan sát và tránh một số giới hạn khi nối nhiều operator có state. Đánh đổi là thêm I/O, độ trễ và hai lịch sử checkpoint/sink cần quản lý.

Mỗi query phải có checkpoint riêng, nguồn replay và hợp đồng đầu ra rõ. Nếu query thứ hai đọc lại lớp trung gian sau reset, việc chống áp dụng lặp ở mart cần vẫn đúng.

Không thêm nhiều operator có state rồi mặc định mọi output mode đều được hỗ trợ như batch. Kiểm tra khả năng của đúng phiên bản và kế hoạch, đặc biệt khi nối dedup với aggregate hoặc join có state.

### 13.3. Replay và backfill có thể cần đường đi khác

Một backfill nhiều tháng có thể chứa sự kiện cũ hơn watermark của query realtime. Chèn chúng vào query đang có watermark tiến xa không bảo đảm sẽ được giữ.

Có thể cần job batch đối chiếu trên lớp thô, đầu ra staging riêng và một giao thức hợp nhất/công bố. Khóa nghiệp vụ, phiên bản dữ liệu và namespace retry phải được giữ nhất quán với hệ thống đích.

Đừng tạo checkpoint mới rồi append mọi bản lịch sử vào fact cũ mà không có kế hoạch chống lặp. Tạo lịch sử mới là một quyết định dữ liệu, không chỉ là thay tên thư mục.

### 13.4. Đổi quy tắc dedup là thay đổi semantics

Thay subset, thêm/bỏ tenant, đổi event time, delay hoặc operator có thể thay phần sự kiện được giữ và cấu trúc state. Kiểm tra khả năng restart tương thích trên checkpoint đại diện, đồng thời thiết kế migration/rebuild nếu cần.

Cùng schema output không bảo đảm state tương thích. Không tắt kiểm tra schema hoặc sửa file state để ép chạy. Giữ baseline, expected và phạm vi đối chiếu trước khi chuyển người đọc.

Rút ngắn delay có thể làm giảm state nhưng tăng dữ liệu muộn bị loại. Kéo dài delay sau đó không tự lấy lại hàng trước đây đã bị bỏ. Dữ liệu gốc cùng quy trình bù mới tạo khả năng sửa lịch sử.

## 14. Bộ kiểm thử cần bảo vệ những gì?

### 14.1. Các ca chức năng

| Ca | Mục tiêu |
|---|---|
| Trùng trong cùng batch | Giữ một bản theo identity đúng |
| Trùng ở batch sau | State thật sự được dùng qua trigger |
| Timestamp khác trong horizon | Phân biệt ID–time với WithinWatermark |
| Hai ID khác, payload giống | Không gộp sự kiện hợp lệ chỉ vì nội dung giống |
| Null/ID rỗng | Không vô tình gộp dữ liệu thiếu identity |
| Cùng ID khác payload | Phát hiện hoặc xử lý theo chính sách conflict |
| ID giống ở hai tenant | Không gộp sai namespace |
| Dữ liệu duy nhất rất muộn | Kiểm tra chính sách lateness, không chỉ duplicate |
| Watermark không tiến | Không nhầm wall-clock với event time |
| ID trở lại sau eviction | Xác nhận giới hạn horizon |
| Restart cùng checkpoint | Khôi phục khóa đã thấy |
| Replay/rebuild mới | Sink không bị áp dụng lặp ngoài thiết kế |

Bản thử tham khảo của Spark cũng bao phủ subset không chứa event time, late data và khóa xuất hiện lại sau eviction; xem [StreamingDeduplicationWithinWatermarkSuite 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/test/scala/org/apache/spark/sql/streaming/StreamingDeduplicationWithinWatermarkSuite.scala). Các ví dụ S137 trong bài là dữ liệu giảng dạy độc lập, chưa được chạy.

### 14.2. Điều kiện để expected ổn định

- Dựng thứ tự đưa batch rõ ràng khi cần phân biệt hàng đã được chấp nhận.
- Nếu payload cùng key có thể khác, không assert một survivor tùy ý.
- Không đưa nhiều sự kiện nhảy thời gian vào cùng batch rồi suy watermark áp dụng tức thì cho mọi hàng.
- Quan sát watermark và eviction trước ca phụ thuộc điều kiện đó.
- Kiểm tra output bằng list/multiset giữ số lần xuất hiện, không chỉ set.
- Với fixture timestamp, cố định timezone và biểu diễn so sánh.
- Không gọi API streaming-only trên batch DataFrame rồi coi đó là kiểm tra streaming.
- Phân biệt graceful restart với fault injection giữa state/sink/commit.

Một test chỉ gọi dropDuplicates trên toàn bộ file đã có rồi đếm hàng chưa kiểm tra state across batch hoặc lateness. Một test chỉ assert thư mục state tồn tại chưa kiểm tra dữ liệu đúng.

### 14.3. Kiểm tra capacity cần dữ liệu đại diện

Fixture nhỏ không dự đoán RSS hoặc thời gian checkpoint. Tải đại diện cần giữ tốc độ khóa mới, tỷ lệ trùng, phân bố timestamp, độ rộng khóa và các khoảng watermark bị đứng.

Đo state ổn định hoặc xu hướng tăng trên đủ thời gian, bao gồm restart/restore. Không chỉ chạy vài batch đầu rồi báo “state đã có hạn” khi watermark chưa đủ tiến để quan sát chu kỳ eviction.

Khi thay provider hoặc phân bố tài nguyên, đối chiếu cùng semantics đầu ra, cùng source snapshot/harness và cùng điều kiện watermark. Tài nguyên thấp hơn vì bỏ thêm dữ liệu duy nhất không phải cải thiện cùng hợp đồng.

## 15. Bài tập thực hành

Các bài sau độc lập; không cộng dồn biến thể vào S137 nếu đề không yêu cầu.

### Bài 1 — So các khóa

Dùng hai file đầu của S137. Tính output count và tổng amount cho:

1. Không dedup.
2. dropDuplicates(["event_id"]).
3. Watermark và dropDuplicates(["event_id","event_time"]).
4. Watermark và dropDuplicatesWithinWatermark(["event_id"]).

Cách nào không bảo đảm state có hạn chỉ từ code đó? Cách nào coi E1901 ở 10:04 là khóa khác E1901 ở 10:00?

### Bài 2 — Namespace

Dataset độc lập có hai hàng:

| tenant_id | event_id | amount_unit |
|---|---|---:|
| T1 | X01 | 100 |
| T2 | X01 | 200 |

event_id chỉ duy nhất trong tenant. Nêu khóa đúng và expected. Vì sao dropDuplicates(["event_id"]) có thể làm mất dữ liệu?

### Bài 3 — Conflicting duplicate

Hai hàng cùng tenant/event_id nhưng amount lần lượt 100 và 900, có event_time khác nhau. Một người gọi dropDuplicatesWithinWatermark rồi nói đã chọn đúng bản mới nhất.

Chỉ ra thiếu sót và nêu những thông tin/quy tắc cần có để chọn phiên bản hoặc xử lý conflict.

### Bài 4 — Watermark đứng

Query có delay=10 phút, max event time đã quan sát là 10:06. Trong 30 phút thực sau đó không có event time mới hơn.

Có thể khẳng định watermark tự tiến đến 10:26 chỉ vì đã chờ 30 phút không? Cần quan sát gì để nói state đã được dọn?

### Bài 5 — ID cũ sau hết hạn

Giả định đã xác minh watermark late-data đang là 10:50 và state E1901 đã bị dọn. Batch mới có:

| event_id | event_time | amount_unit |
|---|---|---:|
| E1901 | 10:00 | 100 |
| E1905 | 10:20 | 60 |
| E1901 | 11:01 | 100 |

Dự kiến hàng nào có thể qua operator theo kịch bản Spark 3.5.6 của bài? Vì sao E1905 không được cứu bởi tính duy nhất?

### Bài 6 — Tính capacity sơ bộ

Tải giả định có 30.000 hàng/giây; 90% là bản trùng của các khóa đã nhớ, 10% là khóa mới. Giả định horizon cư trú đã đo/phỏng định là 1.200 giây và mỗi entry tạm tính 120 byte, chưa gồm overhead.

Tính tốc độ khóa mới, số entry và dung lượng byte/MiB sơ bộ. Vì sao không lấy delay watermark trực tiếp thay cho horizon cư trú một cách mặc định?

### Bài 7 — “Chữa” state bằng reset

Một query state tăng, đội vận hành đề xuất xóa checkpoint mỗi đêm rồi đọc từ earliest và append vào cùng fact.

Nêu các rủi ro về tiến độ, khử trùng và sink. Đề xuất trình tự điều tra trước khi chọn rebuild có kiểm soát.

### Bài 8 — Retry batch khác trùng nghiệp vụ

Một sink có ledger ổn định theo generation/batchId, đã chống áp dụng lặp khi cùng batch retry. Producer gửi event_id=E1901 ở batch 7 và lại ở batch 8 với source offset mới.

Ledger batch có tự bảo đảm E1901 chỉ xuất hiện một lần không? Bổ sung ranh giới nào cho yêu cầu đó?

## 16. Đáp án và hướng tự đối chiếu

### Bài 1

| Cách | Count | Tổng |
|---|---:|---:|
| Không dedup | 5 | 430 |
| ID không giới hạn | 3 | 230 |
| ID và event_time | 4 | 330 |
| WithinWatermark theo ID | 3 | 230 |

Dedup theo ID không giới hạn không có bảo đảm giới hạn state. Cách ID–time xem 10:00 và 10:04 là hai khóa khác. Chỉ thêm withWatermark rồi dùng dedup truyền thống trên ID cũng không đủ để tuyên bố có eviction của ID ở mốc phiên bản đang xét.

### Bài 2

Khóa là (tenant_id, event_id). Hai hàng hợp lệ phải được giữ, tổng=300. Nếu chỉ lấy event_id, hai hàng có cùng khóa X01 bị coi là một dù thuộc hai tenant; survivor tùy thuộc xử lý, không có expected một amount đúng để chấp nhận.

### Bài 3

API khử trùng không thực hiện chọn phiên bản lớn nhất theo event_time. Cần biết cùng ID là event immutable hay entity/version, sequence nào đáng tin, cách phân xử khi bằng sequence và cách xử lý hàng đến muộn.

Nếu immutable, payload khác có thể là vi phạm cần đối chiếu. Nếu là cập nhật, dùng identity phiên bản hoặc logic upsert/order phù hợp. Không dùng tên “dedup” để che lựa chọn một payload tùy ý.

### Bài 4

Không. Watermark dựa vào tiến độ event time và cơ chế cập nhật, không tự bằng now trừ delay. Một mốc hình dung từ max10:06 và delay10 là 09:56, nhưng watermark áp dụng cần được quan sát thực.

Xem progress eventTime.watermark và metric state removal/total, cùng việc batch cần thiết đã hoàn tất. No-data batch có thể áp dụng watermark đã tiến trước đó, không tự tạo thêm max event time.

### Bài 5

Hai hàng 10:00 và 10:20 nằm trước watermark10:50 trong điều kiện đã cho, nên bị loại theo chính sách thời gian. E1901 ở11:01 còn hợp lệ và không còn khóa trong state, nên được xem như mới trong kịch bản này.

E1905 chưa từng thấy vẫn bị loại vì late-data là một cổng khác với duplicate lookup. Identity mới không tạo ngoại lệ cho chính sách watermark.

### Bài 6

Tốc độ khóa mới=30.000×10%=3.000/giây.

~~~text
N ≈ 3.000 × 1.200 = 3.600.000 entry
Bytes ≈ 3.600.000 × 120 = 432.000.000
MiB ≈ 432.000.000 / 1.048.576 ≈ 412
~~~

Đây là dung lượng sơ bộ trước overhead/provider/checkpoint và skew. Horizon cư trú phụ thuộc operator, watermark, phân bố event time và thời điểm dọn; không luôn bằng delay. Nếu watermark đứng, các giả định ổn định có thể không còn đúng.

### Bài 7

Reset quên cả state ID và lịch sử tiến độ; earliest có thể đọc lại phần dữ liệu còn trên nguồn nhưng chưa chắc còn toàn bộ lịch sử. Append vào fact cũ có thể tạo trùng; metadata/ledger sink còn lịch sử riêng cũng có thể xung đột với batch IDs mới.

Điều tra khóa, API, timestamp, watermark, cardinality, eviction và provider trước. Nếu cần rebuild, lập phạm vi replay, checkpoint generation mới, output/staging/namespace idempotency phù hợp và phép đối chiếu trước chuyển công bố. Không xóa state đang dùng như một tác vụ bảo trì thông thường.

### Bài 8

Không. Batch7 và8 có khóa ledger khác nhau, nên cả hai có thể được áp dụng đúng một lần mỗi batch mà E1901 vẫn được tính hai lần.

Cần dedup nghiệp vụ trong stream theo phạm vi đã chốt và/hoặc uniqueness/upsert/ledger theo event identity ở đích. Hai giao thức bảo vệ hai dạng lặp khác nhau; phải kiểm thử cả retry và publish trùng ở vị trí nguồn mới.

## 17. Tự kiểm tra trước khi công bố luồng sạch

- Identity/grain và namespace được định nghĩa từ nghiệp vụ?
- Null, parse lỗi và payload xung đột có chính sách rõ?
- Event time đúng kiểu, đơn vị, timezone và miền trước watermark?
- API dedup thực sự có eviction theo hợp đồng cần?
- Delay có cơ sở từ lateness và khoảng timestamp của bản trùng?
- Đã hiểu ID có thể đi qua lại sau khi state hết hạn?
- Đã đo watermark/state removal, không chỉ chờ wall-clock?
- Đã phân biệt late drop với duplicate drop?
- Có nguồn thô/đối chiếu để xử lý phần ngoài horizon khi cần?
- Checkpoint/provider và restart giữ lịch sử tương thích?
- Sink chống retry và diễn giải output đúng?
- Bộ thử gồm nhiều batch, restart, expiry, conflict và workload đại diện?

Giới hạn state là một lựa chọn về thông tin mà pipeline chấp nhận quên. Thiết kế đúng làm giới hạn đó rõ ràng, quan sát được và nhất quán với cách fact/mart được công bố ở phía sau.
