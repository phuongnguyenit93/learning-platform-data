# Theo dõi streaming progress, độ trễ và số bản ghi tồn đọng

Một truy vấn Structured Streaming có thể vẫn active nhưng không bắt kịp nguồn. Nó cũng có thể báo throughput cao trong khi dữ liệu ở mart chưa sẵn sàng, hoặc báo input bằng 0 vì nguồn đang yên chứ không phải bị lỗi. Quan sát đúng cần kết hợp **tiến độ engine, vị trí nguồn, độ mới của dữ liệu và trạng thái công bố ở đích**.

Bài dùng **Spark/PySpark 3.5.6**, chủ yếu micro-batch với cơ chế theo dõi tiến độ đồng bộ thông thường. Continuous processing, asynchronous progress tracking và connector riêng có giới hạn khác; không áp mọi suy luận của bài cho chúng.

Mọi đoạn mã là **ví dụ giảng dạy chưa được thực thi**. Dữ liệu S138 và các bản ghi telemetry là dữ liệu giả định để tập tính và kiểm tra bộ thu thập, không phải metrics từ một hệ thống thật.

## 1. Mục tiêu quan sát phải theo dữ liệu cần phục vụ

Sau bài này, người học có thể:

- Đọc các trường streaming progress mà không nhầm chúng với số liệu producer hoặc nghiệp vụ.
- Phân biệt batch duration, source lag, event-time freshness và độ trễ đến khi người đọc thấy dữ liệu.
- Tính khoảng cách offset theo partition, phát hiện phần dữ liệu chưa có đủ thông tin.
- Ước lượng backlog tăng/giảm và thời gian bắt kịp với giả định rõ.
- Thu thập progress qua polling hoặc listener, xử lý restart, idle và thiếu telemetry.
- Đặt cảnh báo có hành động xử lý và kiểm thử các tình huống vận hành.

Trong pipeline Data Engineering, mục tiêu thường là dữ liệu đầu vào được làm sạch, biến đổi và công bố kịp cho lớp fact/mart hoặc một dịch vụ thời gian thực. “Spark đã chạy một batch” mới là một mốc trên đường đó.

Một mô hình quan sát:

~~~mermaid
flowchart LR
    A[Producer và nguồn] --> B[Đọc source]
    B --> C[Biến đổi và state]
    C --> D[Ghi và commit]
    D --> E[Người đọc thấy dữ liệu]
    A --> F[Metrics nguồn]
    B --> G[Streaming progress]
    C --> G
    D --> H[Metrics sink và commit]
    E --> I[Kiểm tra độ mới đầu ra]
~~~

Không lấy một tín hiệu ở giữa luồng để bảo đảm toàn bộ phần phía sau đã đúng. Mỗi pipeline cần định nghĩa mốc “sẵn sàng” theo sink và người tiêu thụ.

## 2. Danh tính và ba lớp trạng thái

### 2.1. Gắn mọi quan sát với đúng lịch sử và lần chạy

| Giá trị | Ý nghĩa |
|---|---|
| pipeline/environment | Nhận diện vận hành do tổ chức quản lý |
| checkpoint generation | Lịch sử xử lý mà deployment dự định tiếp tục |
| query id | Nhận diện query giữ qua restart từ checkpoint |
| runId | Nhận diện lần start/restart hiện tại |
| batchId | Nhận diện batch trong lịch sử query, có thể được thực hiện lại |
| timestamp của progress | Mốc bắt đầu trigger được báo cáo ở phiên bản đang xét |
| received_at | Mốc hệ quan sát nhận thông tin |

Tên query dễ đọc không phải khóa duy nhất toàn hệ thống. Không trộn progress của hai deployment chỉ vì chúng cùng queryName.

Cùng checkpoint có thể giữ query id nhưng runId đổi. Checkpoint mới có lịch sử mới, dãy batch có thể bắt đầu lại. Bộ thu thập phải giữ những ranh giới này để không cộng nhầm lượng xử lý hoặc nối sai chuỗi thời gian.

### 2.2. Runtime, progress và kết quả nghiệp vụ

| Lớp | Ví dụ tín hiệu | Điều chưa chứng minh |
|---|---|---|
| Runtime | isActive, status, process/driver còn sống | Query đang bắt kịp hoặc sink đúng |
| Progress | Batch, input rows, duration, source offsets, state | Mọi dữ liệu nghiệp vụ đã đủ và được người đọc thấy |
| Kết quả | Commit/manifest, số hàng/tổng kiểm soát, độ mới của bảng đích | Nguồn không có dữ liệu thiếu ngoài phạm vi đã kiểm tra |

isActive=true có thể là query đang xử lý, chờ nguồn hoặc chờ I/O. isActive=false có thể là lỗi, dừng chủ động hoặc AvailableNow đã hoàn tất như thiết kế.

Bộ điều phối cần biết loại job: query chạy liên tục không nên tự dừng ngoài kế hoạch; một query có điều kiện kết thúc không nên bị cảnh báo chỉ vì hoàn tất.

## 3. Đọc streaming progress

Python cung cấp lastProgress dưới dạng dictionary và recentProgress dưới dạng tập cập nhật gần đây. Tham khảo [Monitoring Streaming Queries, Spark 3.5.6](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html#monitoring-streaming-queries).

| Trường | Cách dùng | Lưu ý |
|---|---|---|
| id, runId, name | Liên kết query và deployment | Không chỉ dùng name |
| batchId | Nối các quan sát của batch | Không phải tổng số batch đã thành công toàn hệ thống |
| timestamp | Mốc thời gian trigger của progress | Không phải thời điểm mọi sự kiện phát sinh |
| numInputRows | Số hàng input được báo cáo trong trigger | Không bằng hàng output hoặc sự kiện duy nhất |
| inputRowsPerSecond | Tốc độ input theo cửa sổ tính của Spark | Không thay trực tiếp producer arrival rate |
| processedRowsPerSecond | Tốc độ xử lý input theo thời gian trigger | Không phải tốc độ output hoặc năng lực cực đại đã chứng minh |
| durationMs | Thời gian các thao tác được đo | Các trường có thể lồng/chồng phạm vi |
| eventTime | Thống kê event time/watermark khi có | Có thể vắng ở query không phù hợp |
| sources | Tiến độ và metrics của từng source | Offset là biểu diễn riêng của connector |
| stateOperators | Metrics operator giữ state | Không phải nguồn backlog còn chờ |
| sink | Thông tin ghi/metrics mà sink cung cấp | Một số số đếm có thể không có hoặc dùng giá trị không hỗ trợ |
| observedMetrics | Các quan sát do ứng dụng khai báo nếu có | Cần biết vị trí trong kế hoạch và ý nghĩa nghiệp vụ |

Các kiểu và trường được định nghĩa trong [StreamingQueryProgress của Spark 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/streaming/progress.scala). Mọi nguồn/sink không bắt buộc cung cấp cùng độ chi tiết.

### 3.1. Số hàng input không phải số đơn hàng đã ghi

Một bản input có thể:

- Bị filter/reject hoặc bị loại vì quá muộn.
- Là duplicate và bị khử.
- Tạo nhiều hàng khi explode hoặc join một–nhiều.
- Cập nhật state mà chưa tạo hàng output.
- Góp vào một hàng aggregate.
- Bị tính lại qua các action trong một callback tùy chỉnh.

Vì vậy không báo “đã xử lý 1 triệu đơn thành công” chỉ từ numInputRows=1 triệu. Cần grain và các điều kiện đối chiếu riêng ở đầu ra.

Với query có nhiều source, tổng input cộng qua các source cũng không nhất thiết là số thực thể nghiệp vụ duy nhất. Join hai nguồn có thể đếm cả hai phía trong input.

### 3.2. Duration không cộng tùy ý

durationMs có thể gồm các tên như triggerExecution, queryPlanning, getBatch, addBatch, commitOffsets hoặc các trường khác. Tên thực tế phụ thuộc đường thực thi và phiên bản.

Nếu addBatch nằm trong triggerExecution, cộng cả hai sẽ đếm lặp thời gian. Không lấy tổng mọi durationMs rồi gọi là thời gian batch.

Một thao tác addBatch dài có thể bao gồm đọc, biến đổi, state và ghi theo đường sink, chứ không luôn là “thời gian database write”. Muốn phân rã sâu, liên kết SQL/stage/task và metrics sink.

batchDuration có thể xuất hiện trên object/API nhưng không có ở cùng hình thức JSON/dictionary trong mọi đường truy cập của mốc phiên bản. Bộ thu thập cần chịu được trường vắng; không đổi missing thành 0.

### 3.3. Event-time max và watermark là các tín hiệu khác nhau

eventTime.max là một thống kê của dữ liệu được quan sát trong phạm vi báo cáo, không phải mọi sự kiện mà nguồn đã từng có. Một bản timestamp sai ở tương lai có thể làm max hoặc watermark trông rất mới trong khi nhiều dữ liệu bình thường vẫn chậm.

Watermark phục vụ quyết định lateness/state của query. Nó không phải:

- Offset của Kafka.
- Thời điểm nguồn hết backlog.
- Thời điểm sink cuối cùng commit.
- Đồng hồ hiện tại trừ đúng một số phút ở mọi batch.

Một query có thể đọc kịp source nhưng giữ state để chờ dữ liệu muộn. Query khác có thể watermark đứng vì một input chậm hoặc không có event time mới. Cần nhìn cùng loại operator và hợp đồng của nó.

## 4. Hiểu đúng hai trường tốc độ

### 4.1. Hai mẫu số khác nhau

Đối với cách tính micro-batch thông thường ở Spark 3.5.6, có thể dùng mô hình:

~~~text
inputRowsPerSecond
  ≈ số input của trigger / khoảng cách bắt đầu giữa các trigger

processedRowsPerSecond
  ≈ số input của trigger / thời gian xử lý trigger
~~~

Lượt đầu, lượt idle và các chi tiết đo có xử lý riêng. Nguồn tham khảo là [ProgressReporter.scala 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/ProgressReporter.scala).

Chúng hữu ích để mô tả lượng input đã chọn và xử lý, nhưng không phải một phép đo độc lập tổng số bản ghi producer mới tạo. Khi nguồn bị giới hạn đọc hoặc query đang backlog, số hàng Spark nhận trong trigger không phản ánh mọi dữ liệu đang đến nguồn.

### 4.2. Ví dụ tốc độ cao nhưng vẫn có backlog tăng

Một trigger **giả định**:

~~~text
Khoảng cách bắt đầu trigger: 10 giây
Input được chọn:             6.000 hàng
Thời gian trigger:           4 giây

inputRowsPerSecond:            600 hàng/giây
processedRowsPerSecond:      1.500 hàng/giây
~~~

Nếu nguồn thực nhận 2.000 bản ghi/giây nhưng mỗi khoảng 10 giây query chỉ chọn 6.000, thông lượng hiệu dụng theo lịch đó là 600/giây. Backlog có thể tăng dù processedRowsPerSecond lớn hơn inputRowsPerSecond.

Ngay cả 1.500/giây cũng chỉ là số đo ở kích thước batch/tải hiện tại, chưa chứng minh query có thể giữ cùng tốc độ khi tăng batch, đổi cardinality hoặc gây spill.

Do đó điều kiện processedRowsPerSecond > inputRowsPerSecond không phải một health check đủ. Đối chiếu vị trí source, độ mới đầu ra và tốc độ đến từ nguồn.

### 4.3. Đừng lấy trung bình không trọng số khi batch khác nhau

Một batch nhỏ 100 hàng trong 1 giây và một batch 10.000 hàng trong 20 giây có rate100 và500. Trung bình hai rate=300, nhưng tổng hàng/tổng thời gian xử lý là10.100/21≈481 hàng/giây.

Cửa sổ bao gồm thời gian nghỉ còn cho một throughput khác. Chọn đúng đại lượng:

- Throughput trong lúc trigger thực thi.
- Throughput hiệu dụng trên thời gian quan sát.
- Producer arrival rate từ nguồn.
- Tốc độ công bố đầu ra.

Ghi đơn vị và cửa sổ tính của từng đường trên dashboard. Không trộn chúng thành một trường tên “speed”.

## 5. Độ trễ: đặt tên theo hai mốc thời gian

### 5.1. Các loại latency cần phân biệt

| Đại lượng | Mốc đầu → mốc cuối | Phạm vi |
|---|---|---|
| Batch execution | Trigger bắt đầu → phần thực thi hoàn tất theo engine | Chi phí một trigger |
| Source waiting/age | Bản ghi vào nguồn → được query đọc/xử lý | Phần chờ trước xử lý, cần instrumentation phù hợp |
| Event-to-output | Sự kiện nghiệp vụ → đầu ra sẵn sàng | Gồm trễ producer và pipeline |
| Ingest-to-output | Ingest được xác nhận → đầu ra sẵn sàng | Tách bớt sai lệch đồng hồ producer theo hợp đồng |
| Freshness gap | Thời điểm quan sát → mốc dữ liệu đã công bố được định nghĩa | Độ mới của một sản phẩm dữ liệu |
| Telemetry delay | Mốc tạo quan sát → hệ giám sát nhận | Độ trễ hệ quan sát |

Batch chạy2 giây không có nghĩa mọi sự kiện đến đích trong2 giây: chúng có thể chờ10 phút ở nguồn hoặc chờ cửa sổ event time hoàn tất.

Freshness gap của event_time cũng không đồng nhất số giây chờ của từng bản ghi. Một bảng đã nhận sự kiện rất mới có thể còn thiếu nhiều sự kiện cũ.

### 5.2. Timestamp progress là mốc bắt đầu trigger

Ở mốc đang xét, progress.timestamp là thời điểm bắt đầu trigger được báo cáo. Nếu quan sát lúc12:00:10 một progress timestamp12:00:00, chênh10 giây bao gồm cả thời gian batch đã chạy và độ trễ thu thập; không được gọi ngay là “đã10 giây không có tiến độ kể từ lần hoàn tất”.

Lưu thêm received_at và, nếu hệ thống có thể xác định, mốc hoàn tất/commit riêng. Không suy một thời điểm công bố chính xác chỉ bằng cộng nhiều metric có thể lồng nhau.

### 5.3. Đo end-to-end có identity và mốc công bố

Nếu cần percentile latency nghiệp vụ, giữ event_id hoặc khóa lineage, timestamp nguồn có nghĩa và mốc commit/visibility được tin cậy. Tính độ trễ của những hàng thực sự được công bố theo cùng định nghĩa.

Đừng gắn current_timestamp vào DataFrame rồi gọi đó là thời điểm commit ở storage: biểu thức được đánh giá trong xử lý, không tự chứng minh lúc người đọc thấy kết quả.

Đồng hồ producer, broker, driver và đích có thể lệch. Độ trễ âm là dấu hiệu cần kiểm tra clock/unit/timezone hoặc định nghĩa mốc; không âm thầm ép về0 và che dữ kiện.

Percentile trên những hàng đã đến có thể bỏ các hàng đang kẹt lâu nhất. Kết hợp latency với backlog/oldest pending age để không tạo dashboard “mọi hàng đã xong đều nhanh” trong khi hàng chưa xong bị bỏ khỏi mẫu.
## 6. Backlog từ source offset: rõ đơn vị và phạm vi

### 6.1. Ba vị trí trong progress

Đối với một nguồn hỗ trợ các thông tin tương ứng:

- startOffset: mốc bắt đầu phạm vi của trigger.
- endOffset: mốc cuối phạm vi được chọn để xử lý.
- latestOffset: mốc mới nhất mà source đã báo ở thời điểm lấy mẫu.

Trong một progress của trigger đã hoàn tất theo cơ chế bình thường, endOffset giúp quan sát mốc mà engine vừa xử lý theo giao thức. Nó không phải một bằng chứng độc lập về mọi tác dụng phụ ngoài của một callback hoặc mọi downstream đã hoàn tất.

latestOffset là **ảnh chụp theo thời điểm lấy mẫu**, không liên tục cập nhật đến thời điểm dashboard được mở. Producer có thể tạo thêm dữ liệu sau đó.

Nếu một trigger đang chạy lâu, lastProgress có thể còn là batch trước; backlog tính từ nó có thể đã cũ. Cần metrics nguồn mới và trạng thái trigger hiện tại khi điều tra tình huống này.

### 6.2. Kafka: khoảng cách theo topic–partition

Kafka offset là vị trí theo từng partition. Với các mốc là vị trí tiếp theo theo cùng quy ước, một chỉ báo phổ biến là:

~~~text
gap_p = latest_position_p - processed_end_position_p
total_gap = tổng gap_p trên tập partition hợp lệ đã biết
~~~

Cách nguồn Spark biểu diễn offset theo vị trí tiếp theo được mô tả trong [KafkaMicroBatchStream 3.5.6](https://raw.githubusercontent.com/apache/spark/v3.5.6/connector/kafka-0-10-sql/src/main/scala/org/apache/spark/sql/kafka010/KafkaMicroBatchStream.scala).

Nên gọi đại lượng này là **khoảng cách vị trí offset**. Nó chỉ bằng số bản ghi còn chờ trong những giả định như không có khoảng trống và mỗi vị trí tương ứng một bản ghi cần đọc theo phạm vi đang xét.

Không có chuyển đổi cố định từ offset gap sang:

- Số đơn hàng/sự kiện duy nhất.
- Dung lượng byte.
- Tuổi bản ghi cũ nhất đang chờ.
- Thời gian bắt kịp.
- Số hàng sẽ xuất hiện ở mart.

Retention, compaction, record bị lọc, transaction/control record hoặc source identity thay đổi có thể làm diễn giải “mỗi offset là một sự kiện nghiệp vụ” sai.

### 6.3. Tập partition phải được đối chiếu

Không dùng zip trên hai list offset mà không khớp topic/partition. Không mặc định partition vắng ở một phía có end=0 hoặc gap=0.

Một số tình huống cần trạng thái UNKNOWN/INVALID:

- Không có latestOffset ở connector hoặc cập nhật hiện tại.
- Có partition mới mà chưa có mốc tương ứng ở phía còn lại.
- Topic bị xóa/tạo lại hoặc đang đọc nhầm cluster.
- latest nhỏ hơn end theo cùng tập khóa.
- Cùng tên source nhưng cấu hình/namespace khác.
- Telemetry cũ hoặc không cùng thời điểm.

Gap âm cần điều tra, không ép max(0,gap) rồi báo “đã bắt kịp”. Tổng gap của tập partition thiếu chỉ là tổng một phần, không phải toàn backlog.

Kafka source có thể cung cấp minOffsetsBehindLatest, maxOffsetsBehindLatest và avgOffsetsBehindLatest trong metrics. Chúng mô tả khoảng cách theo phạm vi connector lấy mẫu, không tự trở thành số sự kiện/tổng backlog nghiệp vụ. Metric vắng không bằng0.

### 6.4. Consumer group lag không tự là mốc Spark đã xử lý

Kafka source Structured Streaming tự quản lý tiến độ; không lấy consumer-group commit từ một dashboard Kafka bất kỳ để thay cho checkpoint/progress của query. Source này không commit offset theo cơ chế consumer thông thường. Xem [Kafka Integration Guide 3.5.6](https://spark.apache.org/docs/3.5.6/structured-streaming-kafka-integration.html).

Giữ nhận diện cluster/topic/partition và query generation khi nối metrics nguồn với engine. Hai query đọc cùng topic có hai lịch sử tiến độ, không tự chia sẻ checkpoint hoặc backlog theo ý muốn.

### 6.5. Nguồn khác cần adapter khác

File source có thể biểu diễn tiến độ bằng log/file metadata, không phải một dãy số hàng có thể trừ như Kafka. Đếm file tồn đọng chưa đủ nếu kích thước file khác nhau.

Connector khác có thể cung cấp byte/file/offset metrics riêng. Thiết kế adapter quan sát theo nguồn, ghi đơn vị rõ. Không parse mọi chuỗi JSON offset rồi cộng tất cả số tìm được.

AvailableNow có thể theo một phạm vi dữ liệu được chốt tại thời điểm của nó; backlog so với mục tiêu của lượt chạy khác với dữ liệu mới xuất hiện sau phạm vi đó. Dashboard cần biết query chạy liên tục hay đang xử lý một tập có điểm kết thúc.

## 7. S138-A: tính khoảng cách và xu hướng theo partition

Đây là **dữ liệu quan sát giả lập đã căn mốc thời gian** để tập tính. Không phải output thu từ Spark.

Giả định:

- Cùng Kafka cluster/topic orders_s138 và ba partition trong toàn ca.
- Không có offset gap, retention loss hoặc thay đổi source identity.
- Mỗi mốc end là tiến độ đã được xác nhận theo phạm vi đo.
- Mỗi mốc latest là vị trí nguồn được lấy ở đúng thời điểm ghi trong bảng.
- Không có rollback; các khoảng60 giây dùng cùng đồng hồ đã kiểm soát.

| Mốc UTC | Partition | End | Latest | Gap |
|---|---:|---:|---:|---:|
| 12:00:00 | 0 | 1000 | 1300 | 300 |
| 12:00:00 | 1 | 2000 | 2100 | 100 |
| 12:00:00 | 2 | 3000 | 3600 | 600 |
| 12:01:00 | 0 | 1500 | 1700 | 200 |
| 12:01:00 | 1 | 2200 | 2250 | 50 |
| 12:01:00 | 2 | 3400 | 3850 | 450 |

Kết quả độc lập:

- Gap tổng lúc12:00 là1000; max partition600, min100.
- Gap tổng lúc12:01 là700; max450, min50.
- Nguồn tiến thêm (400+150+250)=800 vị trí trong60 giây.
- Query tiến thêm (500+200+400)=1100 vị trí trong60 giây.
- Tốc độ nguồn giả định λ=800/60≈13,33 vị trí/giây.
- Tốc độ xử lý hiệu dụng μ=1100/60≈18,33 vị trí/giây.
- Backlog giảm300/60=5 vị trí/giây.

Partition2 vẫn chiếm450/700≈64,29% backlog tại mốc sau. Nếu chỉ xem tổng, có thể bỏ qua một partition đuôi đang chi phối phần còn lại.

Không suy byte từ các số này. Cũng không lấy μ làm một đặc tính cố định của cluster; đó là tốc độ quan sát trong cửa sổ giả định.

## 8. Khi nào có thể ước lượng thời gian bắt kịp?

Một mô hình gần đúng với cùng đơn vị:

~~~text
B(t + Δt) ≈ max(0, B(t) + (λ - μ) × Δt)

Nếu B > 0 và μ > λ:
    ETA ≈ B / (μ - λ)

Nếu B > 0 và μ <= λ:
    không có ETA bắt kịp hữu hạn theo giả định tốc độ giữ nguyên
~~~

Với S138-A, B=700 và μ−λ=5 vị trí/giây, ETA minh họa là140 giây nếu điều kiện giữ nguyên.

Dùng B/μ khi nguồn vẫn sinh thêm dữ liệu sẽ quá lạc quan. B/μ chỉ là bài tính “xả phần còn lại nếu không có dữ liệu mới” trong phạm vi tốc độ đã chọn.

Một ca **độc lập**, cùng đơn vị bản ghi theo giả định đủ điều kiện:

~~~text
B = 120.000 bản ghi
λ = 2.000 bản ghi/giây
μ = 3.000 bản ghi/giây

Tốc độ giảm = 1.000/giây
ETA ≈ 120 giây
~~~

Nếu μ giảm còn1.800/giây, backlog tăng200/giây, không có ETA bắt kịp hữu hạn theo mô hình đó.

Các giới hạn của ETA:

- Rate có thể đổi theo backlog, batch size, skew và nguồn/sink.
- Giới hạn maxOffsetsPerTrigger hoặc lịch trigger có thể làm μ hiệu dụng khác processedRowsPerSecond.
- Tốc độ aggregate/output không có cùng đơn vị với offset input.
- Các partition có thể tiến không đều; dùng tổng rate có thể quá lạc quan cho partition cuối.
- Retention có thể xóa dữ liệu cần trước lúc query bắt kịp.
- Một query đã hết backlog tại ảnh chụp không có nghĩa luôn duy trì được trạng thái đó.

Báo ETA là estimate kèm cửa sổ, độ mới và giả định. Khi dữ kiện thiếu hoặc không draining, báo UNKNOWN/NOT_DRAINING thay vì một số0 có vẻ khỏe.

## 9. Mã phân tích offset có xử lý dữ kiện thiếu

Các hàm dưới chỉ xử lý **biểu diễn Kafka đã được nhận diện đúng**. Chúng không sửa checkpoint, commit offset hoặc gọi source. Mã chưa thực thi.

### 9.1. Parse và khớp topic–partition

~~~python
import json


def parse_nonnegative_integer(value):
    if isinstance(value, bool):
        raise ValueError("BOOLEAN_IS_NOT_AN_OFFSET")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.isdigit():
        number = int(value)
    else:
        raise ValueError("INVALID_INTEGER_POSITION")
    if number < 0:
        raise ValueError("NEGATIVE_POSITION")
    return number


def flatten_kafka_offsets(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = json.loads(value)
    if not isinstance(value, dict):
        raise ValueError("KAFKA_OFFSET_MAP_REQUIRED")

    flattened = {}
    for topic, partitions in value.items():
        if not isinstance(topic, str) or not isinstance(partitions, dict):
            raise ValueError("INVALID_KAFKA_TOPIC_MAP")
        for partition, offset in partitions.items():
            key = (topic, parse_nonnegative_integer(partition))
            if key in flattened:
                raise ValueError("DUPLICATE_NORMALIZED_PARTITION")
            flattened[key] = parse_nonnegative_integer(offset)
    return flattened


def kafka_offset_gap(end_offset, latest_offset):
    end = flatten_kafka_offsets(end_offset)
    latest = flatten_kafka_offsets(latest_offset)

    if end is None or latest is None:
        return {
            "status": "UNKNOWN",
            "total_gap": None,
            "partitions": [],
            "issues": ["MISSING_OFFSET_SNAPSHOT"],
        }

    issues = []
    if set(end) != set(latest):
        issues.append("PARTITION_SET_MISMATCH")

    rows = []
    for topic, partition in sorted(set(end) & set(latest)):
        key = (topic, partition)
        gap = latest[key] - end[key]
        if gap < 0:
            issues.append("LATEST_BEFORE_END:" + topic + ":" + str(partition))
        rows.append({
            "topic": topic,
            "partition": partition,
            "end_position": end[key],
            "latest_position": latest[key],
            "offset_gap": gap,
        })

    return {
        "status": "OK" if not issues else "UNKNOWN",
        "total_gap": sum(row["offset_gap"] for row in rows)
                     if not issues else None,
        "partitions": rows,
        "issues": issues,
    }
~~~

Hàm giữ gap âm trong hàng chẩn đoán nhưng không công bố tổng hợp lệ; nó không che bằng0. Nếu JSON không hợp lệ hoặc giá trị không đúng kiểu, hàm phát sinh lỗi để collector ghi metric lỗi parse theo chính sách.

Một mapping rỗng hợp lệ có thể cho tổng0 trên tập rỗng đã biết; nó không tự chứng minh subscription dự kiến đã có đủ partition. Cần một inventory/source identity riêng nếu hợp đồng yêu cầu tập partition cụ thể.

### 9.2. Expected từ S138-A và các ca thiếu dữ kiện

~~~python
end_t0 = {"orders_s138": {"0": 1000, "1": 2000, "2": 3000}}
latest_t0 = {"orders_s138": {"0": 1300, "1": 2100, "2": 3600}}

end_t1 = {"orders_s138": {"0": 1500, "1": 2200, "2": 3400}}
latest_t1 = {"orders_s138": {"0": 1700, "1": 2250, "2": 3850}}

report_t0 = kafka_offset_gap(end_t0, latest_t0)
report_t1 = kafka_offset_gap(end_t1, latest_t1)

assert report_t0["status"] == "OK"
assert report_t0["total_gap"] == 1000
assert report_t1["total_gap"] == 700
assert [row["offset_gap"] for row in report_t1["partitions"]] == [
    200, 50, 450
]

# Cùng ý nghĩa khi connector/đường thu thập đưa JSON string.
assert kafka_offset_gap(
    json.dumps(end_t1), json.dumps(latest_t1)
)["total_gap"] == 700

missing = kafka_offset_gap(end_t1, None)
assert missing["status"] == "UNKNOWN"
assert missing["total_gap"] is None

incomplete = kafka_offset_gap(
    end_t1, {"orders_s138": {"0": 1700, "1": 2250}}
)
assert incomplete["total_gap"] is None
assert "PARTITION_SET_MISMATCH" in incomplete["issues"]

inconsistent = kafka_offset_gap(
    {"orders_s138": {"0": 1500}},
    {"orders_s138": {"0": 1400}},
)
assert inconsistent["total_gap"] is None
assert inconsistent["partitions"][0]["offset_gap"] == -100
~~~

Expected được tính từ bảng, không gọi lại cùng hàm để sinh trọng tài. Đây là kiểm tra logic phân tích telemetry bằng dữ liệu giả lập; nó chưa kiểm tra broker, connector, checkpoint hoặc tính đúng dữ liệu nghiệp vụ.

Không đưa mã này vào vòng đọc mọi checkpoint file trực tiếp. Progress/metrics là giao diện quan sát; nội dung checkpoint có quan hệ nội bộ và không phải API tùy ý để collector sửa hoặc diễn giải mọi connector.
## 10. Thu thập bằng polling: dễ bắt đầu, cần chống đếm lặp

### 10.1. Đọc một ảnh chụp nhỏ

Giả định query là StreamingQuery mà công việc đang sở hữu. Hàm dưới không start/stop query và không ghi ra dịch vụ ngoài.

~~~python
from datetime import datetime, timezone


def utc_now_text():
    return datetime.now(timezone.utc).isoformat()


def poll_query(query, pipeline_id, checkpoint_generation):
    progress = query.lastProgress
    snapshot = {
        "schema_version": 1,
        "pipeline_id": pipeline_id,
        "checkpoint_generation": checkpoint_generation,
        "query_id": str(query.id),
        "run_id": str(query.runId),
        "query_name": query.name,
        "received_at": utc_now_text(),
        "is_active": query.isActive,
        "status": query.status,
        "progress": progress,
    }
    return snapshot


def progress_observation_key(progress):
    if progress is None:
        return None
    return (
        progress.get("id"),
        progress.get("runId"),
        progress.get("batchId"),
        progress.get("timestamp"),
    )
~~~

lastProgress có thể là None trước cập nhật đầu tiên; xem [StreamingQuery.lastProgress 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.lastProgress.html). None không có nghĩa query đã xử lý0 hàng hoặc backlog bằng0.

Các thuộc tính được đọc gần nhau nhưng không phải một transaction ảnh chụp nguyên tử. Query có thể đổi trạng thái giữa các lời gọi; giữ timestamp và coi đây là quan sát vận hành.

### 10.2. Một progress được đọc nhiều lần vẫn chỉ là một progress

Polling mỗi giây có thể đọc cùng progress trong30 giây. Nếu cộng numInputRows mỗi lần poll, hệ giám sát nhân lượng xử lý lên30 lần.

Tách:

- Bản ghi **observation** của collector.
- Lượng input của **batch/execution** theo policy.
- Gauge backlog/freshness tại ảnh chụp.
- Counter tổng hợp theo lịch sử query.

Khóa quan sát ở ví dụ có timestamp vì idle update có thể giữ cùng batchId. Nếu cần phân tích retry qua run, giữ runId trong raw telemetry; nếu cần đếm công việc logic không lặp theo checkpoint history, cần policy riêng theo generation/query/batch và trạng thái hoàn tất.

Không dùng một set tăng vô hạn trên driver để nhớ mọi observation. Thiết kế dedup/retention ở kho telemetry hoặc một bộ nhớ có giới hạn phù hợp. Không cộng các lần retry thành “số sự kiện duy nhất đã công bố”.

### 10.3. Lưu tiến độ ra khỏi tiến trình

recentProgress là buffer gần đây. Polling quá thưa có thể bỏ qua batch; driver chết có thể mất quan sát chưa xuất. Cần exporter/kho telemetry phù hợp nếu phải giữ lịch sử.

Nhịp poll phải xét trigger, chi phí API, độ trễ cảnh báo và khả năng idle update. Không có một khoảng1 giây bắt buộc cho mọi job.

Đọc raw progress có thể chứa source/sink description hoặc metadata cần kiểm soát truy cập. Dùng schema xuất có whitelist/redaction, không in toàn bộ connection options hoặc secret vào log.

## 11. Listener: nhận sự kiện và giữ callback gọn

PySpark có StreamingQueryListener với sự kiện started, progress, idle và terminated ở phiên bản đang xét. Xem [StreamingQueryListener 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQueryListener.html).

Progress callback có thể được nhận bất đồng bộ; trạng thái hiện tại của query lúc callback chạy có thể đã khác batch vừa báo. Sự kiện start có ràng buộc đồng bộ với start query, nên không thực hiện công việc chặn dài trong callback.

### 11.1. Bộ đệm hữu hạn để tách callback khỏi xuất metrics

Ví dụ dành cho **PySpark classic**. Hàng đợi ở đây nằm trong memory driver, chỉ là một ranh giới đệm; chưa phải kho telemetry bền vững.

~~~python
import json
from queue import Queue, Full, Empty
from threading import Lock

from pyspark.sql.streaming import StreamingQueryListener


def select_progress_fields(progress):
    # Không xuất description/connection options.
    # Topic/offset và query name vẫn cần chính sách quyền truy cập phù hợp.
    selected = {
        key: progress.get(key)
        for key in [
            "id", "runId", "name", "batchId", "timestamp",
            "numInputRows", "inputRowsPerSecond",
            "processedRowsPerSecond", "durationMs", "eventTime",
        ]
    }
    selected["sources"] = [
        {
            "source_index": index,
            "numInputRows": source.get("numInputRows"),
            "startOffset": source.get("startOffset"),
            "endOffset": source.get("endOffset"),
            "latestOffset": source.get("latestOffset"),
        }
        for index, source in enumerate(progress.get("sources", []))
    ]
    selected["stateOperators"] = [
        {
            key: operator.get(key)
            for key in [
                "operatorName", "numRowsTotal", "numRowsUpdated",
                "numRowsRemoved", "memoryUsedBytes",
                "numRowsDroppedByWatermark", "commitTimeMs",
            ]
        }
        for operator in progress.get("stateOperators", [])
    ]
    selected["sink"] = {
        "numOutputRows": progress.get("sink", {}).get("numOutputRows")
    }
    return selected


class ProgressToQueue(StreamingQueryListener):
    def __init__(self, capacity=1024):
        self.events = Queue(maxsize=capacity)
        self._lock = Lock()
        self._dropped = 0
        self._callback_errors = 0

    def _increment(self, name):
        with self._lock:
            if name == "dropped":
                self._dropped += 1
            else:
                self._callback_errors += 1

    def _offer(self, payload):
        try:
            self.events.put_nowait({
                "received_at": utc_now_text(),
                **payload,
            })
        except Full:
            self._increment("dropped")

    def onQueryStarted(self, event):
        self._offer({
            "kind": "started",
            "id": str(event.id),
            "runId": str(event.runId),
            "name": event.name,
            "timestamp": event.timestamp,
        })

    def onQueryProgress(self, event):
        try:
            raw = json.loads(event.progress.json)
            selected = select_progress_fields(raw)
            # Có thể có trên object nhưng vắng trong compact JSON.
            selected["batchDuration"] = getattr(
                event.progress, "batchDuration", None
            )
            self._offer({
                "kind": "progress",
                "progress": selected,
            })
        except Exception:
            # Lỗi telemetry phải được đếm/giám sát ở kênh riêng.
            self._increment("callback_error")

    def onQueryIdle(self, event):
        self._offer({
            "kind": "idle",
            "id": str(event.id),
            "runId": str(event.runId),
            "timestamp": event.timestamp,
        })

    def onQueryTerminated(self, event):
        self._offer({
            "kind": "terminated",
            "id": str(event.id),
            "runId": str(event.runId),
            # Không xuất nguyên lỗi có thể chứa dữ liệu/URI nhạy cảm.
            "exception_present": event.exception is not None,
        })

    def collector_health(self):
        with self._lock:
            return {
                "events_dropped": self._dropped,
                "callback_errors": self._callback_errors,
                "queue_size_approx": self.events.qsize(),
            }

    def drain(self, max_events=100):
        drained = []
        for _ in range(max_events):
            try:
                drained.append(self.events.get_nowait())
            except Empty:
                break
        return drained
~~~

Đăng ký listener **trước khi** start query cần quan sát:

~~~python
listener = ProgressToQueue(capacity=1024)
spark.streams.addListener(listener)

# Tại đây ứng dụng start và quản lý các query được giao.
# Một consumer riêng gọi listener.drain(), enrich bằng registry
# và xuất telemetry theo giao thức của môi trường.
# Trước khi tháo listener, dừng/chờ các query thuộc phạm vi
# theo đúng vòng đời rồi drain phần sự kiện còn lại.

# Khi thực sự kết thúc quyền sở hữu listener:
# spark.streams.removeListener(listener)
~~~

Mã chưa start bất kỳ query nào và chưa gửi dữ liệu tới dịch vụ ngoài. Consumer/exporter là phần tích hợp cần thực hiện theo hệ thống dùng thật, gồm retry, định danh observation, batching và lưu bền vững.

Hàng đợi đầy làm mất telemetry có đếm, thay vì block vô hạn callback. Counter drop/error phải được giám sát qua kênh sức khỏe collector; nếu chỉ xuất nó qua chính hàng đợi đã đầy thì có thể vẫn không thấy lỗi.

Không thực hiện JDBC write, gọi HTTP chậm hoặc chạy Spark action trong callback để đo lại mỗi batch. Điều đó có thể tạo tải quan sát và làm sự cố khó chẩn đoán. Ví dụ dùng Queue/Lock vì callback có thể chạy từ các thread khác; không giả định một list toàn cục là thiết kế thread-safe và bền vững.

### 11.2. Registry và cardinality

source_index trong ví dụ chỉ là vị trí của source trong progress của query đó. Gắn nó với source alias/config version từ registry deployment; không coi index0 ở mọi query là cùng một nguồn.

Những giá trị như runId, batchId và topic–partition có ích cho raw event/log. Không đưa mọi ID hoặc mọi giá trị offset thành nhãn time-series không giới hạn. Có thể dùng:

- Nhãn giới hạn: environment, pipeline, source alias, nhóm workload.
- Log/raw telemetry: query id, runId, batchId, timestamp và offset map.
- Metric tổng hợp: total/max lag theo tập partition hợp lệ, số partition thiếu.
- Chi tiết partition có retention và giới hạn cardinality phù hợp.

Offset là giá trị đo, không phải nhãn cần tạo một chuỗi mới cho mỗi vị trí.

### 11.3. Missing, idle và terminated phải được giữ riêng

Một listener không có progress mới có thể do:

- Query đang xử lý batch dài.
- Query idle và phát sự kiện idle theo cơ chế của phiên bản.
- Listener/exporter mất dữ liệu hoặc hàng đợi bị đầy.
- Driver đã dừng.
- Không đăng ký đúng query/session.

Sự kiện idle không chứng minh producer phải đang có dữ liệu. Sự kiện terminated không luôn là lỗi; kiểm tra ngoại lệ và ý định lifecycle.

Kết hợp listener với heartbeat/poll trạng thái từ hệ quản lý và metrics nguồn. Một đường telemetry im lặng không được đổi thành backlog0.

## 12. Chuẩn hóa quan sát thời gian và chất lượng dữ kiện

### 12.1. Tính age theo tên đúng

~~~python
from datetime import datetime


def parse_utc_timestamp(text):
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("TIMESTAMP_REQUIRES_TIMEZONE")
    return parsed


def progress_start_age_seconds(progress, observed_at):
    timestamp = progress.get("timestamp")
    if timestamp is None:
        return {
            "value_s": None,
            "quality": "MISSING_PROGRESS_TIMESTAMP",
        }
    age = (
        parse_utc_timestamp(observed_at)
        - parse_utc_timestamp(timestamp)
    ).total_seconds()
    if age < 0:
        return {"value_s": None, "quality": "CLOCK_OR_ORDER_ANOMALY"}
    return {"value_s": age, "quality": "OK"}
~~~

Tên progress_start_age_seconds nêu đúng mốc đầu. Nó không được dùng như end-to-end latency hoặc số giây kể từ commit cuối.

Không ép timestamp không timezone thành UTC nếu nguồn không có hợp đồng đó. Khi đã chuẩn hóa dữ liệu UTC, vẫn giữ source timestamp gốc hoặc lineage cần thiết để điều tra unit/clock.

### 12.2. Các nhãn chất lượng nên có

| Trạng thái dữ kiện | Cách diễn giải |
|---|---|
| OK | Đủ dữ kiện cho phép tính theo giả định đã chốt |
| MISSING | Chưa có trường/nguồn cần thiết |
| STALE | Quan sát quá cũ cho quyết định hiện tại |
| INCONSISTENT | Tập partition hoặc giá trị không khớp |
| CLOCK_ANOMALY | Timestamp/clock không phù hợp phép tính |
| NOT_APPLICABLE | Query/source không có metric đó theo semantics |
| NOT_DRAINING | Theo cửa sổ đang xét, tốc độ không làm backlog giảm |

Đây là mô hình ứng dụng gợi ý, không phải enum có sẵn của Spark. Dashboard cần hiển thị UNKNOWN cùng lý do; đừng tô xanh ô trống vì không có số lớn.

Lưu thêm độ tuổi dữ kiện nguồn và hệ số bao phủ partition. Một tổng lag chính xác trên2/3 partition không phải một tổng lag chính xác của toàn source.
## 13. Dashboard và cảnh báo có hành động xử lý

### 13.1. Một màn hình cần trả lời bốn câu hỏi

1. **Query có chạy đúng ý định không?** Active/terminated, run hiện tại, exception và deployment owner.
2. **Có tiến độ với dữ liệu nguồn không?** Batch, source positions, backlog tổng/max và độ mới telemetry.
3. **Người đọc đang thấy dữ liệu mới đến đâu?** Commit, freshness và end-to-end/ingest-to-output theo định nghĩa.
4. **Nếu chậm, giới hạn ở đâu?** Duration, state, stage/task, sink, checkpoint và tài nguyên.

Có thể tổ chức các nhóm biểu đồ:

| Nhóm | Tín hiệu |
|---|---|
| Lifecycle | Start/restart/terminate, query id/runId, ý định deployment |
| Source | Latest/end positions, gap tổng/max, partition coverage, source arrival rate |
| Engine | Input/processed rates, trigger duration, batch tiến độ |
| State | Rows/memory/update/removal/late drop, commit time khi có |
| Sink | Commit/visibility, lỗi/retry và throughput theo đơn vị phù hợp |
| Data product | Freshness, latency phân bố, count/tổng kiểm soát |
| Telemetry | Tuổi dữ kiện, queue drops, parse/export errors |

Không đặt mọi batchId hoặc event_id thành time-series label. Có thể nối từ biểu đồ tổng sang log sự kiện đúng query/run/batch để điều tra.

### 13.2. Cảnh báo phải dựa vào ngữ cảnh

| Tình huống | Điều kiện nên kết hợp | Hành động đầu tiên |
|---|---|---|
| Query dừng ngoài kế hoạch | Lifecycle expectation và terminated/error | Lấy diagnostic đầu tiên, kiểm tra owner/restart |
| Active nhưng nghi kẹt | Nguồn còn dữ liệu, progress/commit không tiến, vượt baseline thời gian | Xem trigger đang làm gì, stage/sink/checkpoint |
| Backlog tăng bền vững | Offset hợp lệ/còn mới, xu hướng nhiều cửa sổ, source identity ổn | So arrival với tốc độ hiệu dụng và rate cap |
| Freshness vi phạm | Mốc công bố đáng tin, có workload kỳ vọng, telemetry còn mới | Theo lineage từ source đến sink |
| Gần giới hạn replay | Phạm vi nguồn còn lại/retention theo source và ETA có cơ sở | Bảo vệ dữ liệu gốc, tăng năng lực/khôi phục có kiểm soát |
| State tăng và batch chậm | Watermark, cardinality, memory/commit cùng chiều | Điều tra state và nguồn chậm |
| Late drop tăng | Watermark/timestamp/độ đến muộn và chất lượng nguồn | Kiểm tra sai timestamp, kế hoạch bù |
| Mất telemetry | Queue/export errors hoặc không có heartbeat collector | Khôi phục đường quan sát, không báo backlog0 |

Không dùng một ngưỡng “batch hơn10 giây luôn lỗi” nếu query bình thường xử lý batch1 phút. Ngưỡng cần gắn với trigger, độ biến động workload, thời gian khởi động và SLO sản phẩm dữ liệu.

Cũng không chờ backlog thật lớn mới cảnh báo nếu dữ liệu có thời hạn ngắn. Một partition nhỏ nhưng kẹt lâu có thể giữ những sự kiện quan trọng vượt hạn.

### 13.3. Ví dụ một chính sách giả định

Giả sử sản phẩm dữ liệu X có yêu cầu ingest-to-visible không quá60 giây theo chính sách đã chọn; query được thiết kế chạy liên tục.

Một policy có thể:

- Báo lỗi lifecycle nếu query terminated ngoài kế hoạch với exception.
- Báo xu hướng tụt lại khi gap hợp lệ tăng qua ba cửa sổ quan sát liên tiếp và freshness đã vi phạm60 giây.
- Báo thiếu quan sát khi collector drop/export error hoặc telemetry vượt tuổi cho phép.
- Sau khởi động có một khoảng kiểm tra startup riêng, nhưng vẫn giám sát lỗi và retention.
- Chỉ xóa trạng thái cảnh báo sau một số cửa sổ hồi phục đã chốt để tránh bật/tắt liên tục.

Các số60 giây/ba cửa sổ là **giả định minh họa**, không phải mặc định Spark. Việc chọn p95/p99 hoặc tỷ lệ đạt trong hạn cần đủ dữ kiện và định nghĩa dân số sự kiện rõ.

Một policy tốt tách cảnh báo dữ liệu không kịp khỏi cảnh báo chưa đủ dữ kiện. Cả hai cần hành động, nhưng không cùng nguyên nhân.

### 13.4. Idle hợp lệ

Không có input trong giờ nguồn không phát sự kiện có thể hoàn toàn bình thường. Cần lịch/nhu cầu nguồn hoặc một heartbeat nghiệp vụ được thiết kế, thay vì mặc định mỗi phút phải có hàng output.

Nếu cần heartbeat, quy định nó có tham gia watermark/aggregate không và không làm thay đổi semantics dữ liệu. Không bơm timestamp tương lai chỉ để làm bảng điều khiển trông mới.

Một marker kiểm tra đường đi có thể hữu ích, nhưng nó chỉ chứng minh phạm vi mà marker thật sự đi qua. Marker nhanh không bảo đảm mọi partition hay mọi nhánh dữ liệu đều không kẹt.

## 14. Chẩn đoán khi query tụt lại

### 14.1. Bắt đầu từ dữ kiện còn đáng tin

Trước khi thêm executor, xác nhận:

1. Query/source/generation đang đúng; không trộn progress trước restart.
2. Metrics nguồn và engine có cùng quy ước offset, đủ partition và còn mới.
3. Có backlog thật hay chỉ event time cũ của một backfill hợp lệ?
4. Sink đã commit nhưng người đọc chậm thấy, hay engine chưa hoàn tất batch?
5. Telemetry có mất/đếm lặp không?

Một lỗi parse offset hoặc snapshot bị cũ có thể tạo đồ thị giống backlog tăng. Đừng tối ưu một con số được tính sai.

### 14.2. Tách phần engine, source và sink

| Quan sát | Giả thuyết | Bằng chứng tiếp |
|---|---|---|
| Trigger không theo kịp lịch, CPU cao | Tính toán/serialization nặng | SQL plan, task CPU/runtime, UDF |
| Một số task đuôi rất dài | Skew hoặc input lệch | Byte/hàng từng task, partition nguồn |
| Fetch wait/shuffle cao | Đường shuffle, mạng/đĩa hoặc mất executor | Stage metrics, local/remote read, lỗi gốc |
| Spill/GC/RSS tăng | Working set/concurrency/state | Metric executor, log, state profile |
| State commit chậm | State lớn hoặc checkpoint I/O | State rows/byte, commit/update time, storage |
| Lấy offset/metadata chậm | Source/catalog/broker hoặc quyền | Source diagnostic và độ trễ API |
| Ghi/commit sink chậm | Giới hạn đích, transaction hoặc file layout | Sink latency, throttling, lỗi/retry |
| Engine tiến nhưng freshness đích đứng | Công bố/downstream hoặc mốc freshness sai | Commit/manifest, reader cache, lineage |
| Gap giảm tổng nhưng một partition không tiến | Partition đuôi hoặc source asymmetry | Lag/age theo partition, task tương ứng |
| Progress im lặng, collector có drop | Đường telemetry quá tải | Queue/exporter health và dữ kiện dự phòng |

Spark UI có các góc nhìn SQL, stage, task và Structured Streaming; xem [Web UI 3.5.6](https://spark.apache.org/docs/3.5.6/web-ui.html). Những metric thấp hơn giúp giải thích nhưng không thay thế SLO đầu ra.

### 14.3. Rate limit không phải năng lực xử lý tự động

maxOffsetsPerTrigger có thể giới hạn lượng nguồn chọn cho mỗi trigger. Nó hữu ích để kiểm soát kích thước batch và áp lực tài nguyên, nhưng không đảm bảo một tốc độ bản ghi/giây cố định. Cần xét thời gian trigger thực tế và lịch chạy.

Giảm cap có thể làm từng batch nhanh hơn nhưng throughput hiệu dụng thấp hơn tốc độ nguồn, khiến backlog tăng. Tăng cap có thể tăng throughput hoặc gây spill/OOM và làm chậm hơn. Thử bằng dữ liệu đại diện và quan sát toàn chu kỳ.

Với file source, maxFilesPerTrigger giới hạn file, không phải byte hay sự kiện. Hai file có thể khác dung lượng rất lớn.

Cấu hình nguồn và hành vi được mô tả trong [Kafka Data Source Options 3.5.6](https://spark.apache.org/docs/3.5.6/structured-streaming-kafka-integration.html#data-source-options). Không lấy một số cap từ môi trường khác làm “backpressure chuẩn” cho mọi query.

### 14.4. Retention và nguy cơ mất khả năng replay

Lag hiện tại cần được xét cùng phạm vi dữ liệu nguồn còn sẵn. End offset cũ có thể tiến gần earliest available theo chính sách retention; lúc đó thời gian sửa/catch-up có ý nghĩa trực tiếp với độ đầy đủ.

Không đổi failOnDataLoss=false hoặc nhảy mốc bắt đầu để làm lag biến mất rồi báo incident đã hết. Đó có thể là bỏ dữ liệu, cần quyết định và quy trình bù theo hợp đồng.

Oldest pending age và retention headroom phải được đo theo nguồn thực; không chuyển total offset gap thành giờ bằng một rate ngắn hạn rồi coi đó là bảo đảm giữ dữ liệu.

Nếu cần backfill từ archive, chọn checkpoint/output namespace và giao thức hợp nhất phù hợp. Không xóa checkpoint để “reset monitor”: nó thay cả lịch sử xử lý, state và cách sink nhận batch.

## 15. Kiểm thử hệ quan sát

### 15.1. Logic phân tích telemetry

Dùng dữ liệu giả lập có expected độc lập để kiểm tra:

| Ca | Expected quan sát |
|---|---|
| Kafka offsets đầy đủ | Gap đúng theo khóa, không theo thứ tự map |
| Một partition thiếu | Tổng UNKNOWN, có lý do |
| latest trước end | Giữ anomaly, không ép0 |
| JSON/mapping cùng ý nghĩa | Kết quả tương đương |
| Progress đọc lặp | Không nhân lượng input |
| Restart cùng history | Run đổi được lưu, nối lịch sử theo policy |
| Không có progress đầu | MISSING, không phải thành công0 hàng |
| Timestamp tương lai | Clock anomaly |
| Idle | Phân biệt với terminated hoặc đang xử lý lâu |
| Metric sink không hỗ trợ | UNKNOWN/NOT_APPLICABLE, không thành0 mặc định |

Bảng S138-A và assertion ở mục9 chỉ kiểm tra hàm offset. Chưa có kết quả thực thi trong bài.

### 15.2. Kiểm tra tích hợp có nguồn và sink thử nghiệm

Một bộ kiểm tra vận hành nên tạo các tình huống có thể đối chiếu:

1. Nguồn có dữ liệu rồi idle: progress và idle phải được phân biệt.
2. Giới hạn nguồn thấp hơn arrival: backlog tăng dù một batch xử lý nhanh.
3. Làm sink chậm có kiểm soát: batch/commit/freshness phản ánh đúng phần chậm.
4. Gây lỗi query: sự kiện terminated/exception được lưu và bộ điều phối không báo thành công.
5. Restart cùng checkpoint: id/run và batch/offset được liên kết đúng.
6. Exporter tạm mất kết nối/hàng đợi đầy: có tín hiệu telemetry degraded.
7. Dữ liệu event_time cũ hoặc sai tương lai: dashboard không chỉ dựa max để tuyên bố mới.
8. Partition nguồn mới/thiếu: bộ tính lag không âm thầm giả định0.

Chỉ thực hiện fault injection trên tài nguyên thử nghiệm có chủ sở hữu. Không làm chậm hoặc dừng broker/đích dùng chung ngoài phạm vi bài thử.

Có thể dùng rate source để tạo load cho phần engine, nhưng nó không chứng minh cách đo Kafka backlog hoặc retention. Console/memory sink cũng không chứng minh visibility/commit của bảng production.

### 15.3. Đối chiếu dữ liệu nghiệp vụ

Một query báo input tiến đều vẫn có thể filter sai hoặc ghi thiếu. Kết hợp count/tổng kiểm soát theo grain, tỷ lệ reject/dedup/late drop và snapshot đích theo thiết kế.

Không lấy tổng số hàng output của complete/update mode rồi gọi đó là sự kiện mới. Một tổng hiện tại được xuất nhiều batch khác với delta. Nếu nhiều lần ghi lại snapshot được cộng như dữ liệu mới, hệ quan sát có thể báo throughput tăng trong khi mart sai.

Việc monitor không được tạo một công việc tính lại đắt cho mỗi batch mà không cần thiết. Tận dụng các metric đúng vị trí hoặc cổng chất lượng được thiết kế, đo cả overhead của quan sát.

## 16. Bài tập thực hành

Các bài dưới đây độc lập. Tất cả số liệu là giả định học tập, không phải telemetry đã thu.

### Bài 1 — Rate đẹp nhưng tụt lại

Một query có6000 input/trigger, khoảng cách trigger10 giây và thời gian thực thi4 giây. Producer thực nhận2000 record/giây, cùng đơn vị và không có biến đổi số lượng.

Tính hai rate minh họa của progress, throughput hiệu dụng theo lịch và tốc độ tăng backlog. Vì sao processed rate lớn hơn input rate chưa đủ báo healthy?

### Bài 2 — S138-A

Dùng bảng ba partition ở mục7.

1. Tính gap tổng ở hai mốc.
2. Tính rate nguồn và rate query trên60 giây.
3. Ước lượng ETA từ mốc12:01 theo giả định rate giữ nguyên.
4. Partition nào cần được xem riêng và chiếm bao nhiêu phần backlog?

### Bài 3 — Thiếu partition

Tại mốc12:01, collector chỉ có latest của partition0 và1. End vẫn có đủ cả ba.

Một người báo gap=200+50=250 và tô xanh vì thấp hơn700. Nêu cách diễn giải đúng cùng trạng thái chất lượng cần xuất.

### Bài 4 — Offset không nhất quán

End của một partition là1500 nhưng latest báo1400. Collector đang dùng max(0,latest−end).

Vì sao cách này che thông tin? Nêu ít nhất ba khả năng cần điều tra, không tự kết luận query đã bắt kịp.

### Bài 5 — Hai độ trễ khác nhau

Một progress có timestamp12:00:00 UTC và triggerExecution=4000ms, hệ monitor quan sát lúc12:00:10. Không có mốc commit nghiệp vụ riêng.

Tính progress-start age. Có thể kết luận end-to-end latency=4 giây hoặc đã10 giây kể từ hoàn tất cuối không?

### Bài 6 — ETA khi nguồn vẫn đến

Backlog120000 bản ghi. Arrival2000/giây, service3000/giây.

Tính ETA theo mô hình steady rate. Nếu service chỉ1800/giây thì sao? Vì sao120000/3000 chưa đúng cho ca có arrival liên tục?

### Bài 7 — Polling đếm lặp

Một batch progress có numInputRows=5000, được polling mỗi giây và giữ nguyên trong20 lần poll.

Một báo cáo cộng được100000 hàng. Cách tính nào sai? Đề xuất identity và cách lưu để phân biệt quan sát lặp, retry và xử lý logic.

### Bài 8 — Consumer lag và freshness

Dashboard Kafka consumer-group báo0 lag, query Spark lastProgress đã cũ và bảng mart không được công bố thêm15 phút.

Có đủ cơ sở báo pipeline khỏe không? Cần nối những nguồn thông tin nào?

### Bài 9 — Không có input

Một query chạy liên tục active, status đang chờ dữ liệu và không có input30 phút. Có hai bối cảnh:

- Nguồn được thiết kế chỉ phát khi có đơn, hiện không có đơn.
- Metrics producer xác nhận vẫn có dữ liệu mới và source positions tiến.

Cảnh báo và hướng điều tra cần khác nhau thế nào?

## 17. Đáp án và hướng tự đối chiếu

### Bài 1

- input rate minh họa=6000/10=600/giây.
- processed rate=6000/4=1500/giây.
- Throughput hiệu dụng theo lịch đang cho=600/giây.
- Backlog tăng2000−600=1400/giây.

Hai rate Spark có cùng tử số lượng input được chọn nhưng mẫu số khác. Chúng không đo độc lập toàn lượng producer mới tạo. Cần gap/freshness và chính sách admission/trigger để đánh giá.

### Bài 2

Gap tổng1000 rồi700. Nguồn tiến800/60≈13,33 vị trí/giây; query tiến1100/60≈18,33 vị trí/giây. Tốc độ giảm5 vị trí/giây; ETA≈700/5=140 giây.

Partition2 có450 trong700, khoảng64,29%. Xem riêng khả năng tiến, tuổi dữ liệu và task của partition ấy. Tổng rate không chứng minh mọi partition sẽ bắt kịp cùng lúc.

Kết quả dựa trên giả định không có offset gap và các mốc đã được căn thời gian của đề.

### Bài 3

250 chỉ là tổng của phần biết đủ mốc, không phải tổng source. Xuất UNKNOWN hoặc INCONSISTENT cho toàn gap, cùng partition coverage và lý do thiếu partition2.

Không mặc định partition2 lag0. Dữ kiện thiếu không phải bằng chứng cải thiện.

### Bài 4

Clamping âm thành0 biến anomaly thành dấu hiệu caught up. Cần kiểm tra snapshot khác thời điểm/khác query, source cluster/topic identity, topic bị tạo lại, lỗi parse/ghép partition hoặc ranh giới/recovery không đúng.

Giữ giá trị âm trong diagnostic và không công bố tổng backlog hợp lệ cho tới khi xác định được quy ước/phạm vi đúng.

### Bài 5

Progress-start age=10 giây. Đây là khoảng từ mốc bắt đầu trigger được báo đến lúc quan sát.

4 giây là duration engine được cho, không bao gồm mọi thời gian chờ nguồn hoặc visibility downstream.10 giây không phải thời gian kể từ hoàn tất cuối vì timestamp đầu là mốc bắt đầu. Muốn latency nghiệp vụ cần mốc nguồn và công bố được định nghĩa.

### Bài 6

Net drain=3000−2000=1000/giây, ETA≈120 giây.

Nếu service1800, backlog tăng200/giây; không có ETA hữu hạn theo steady rate đó.120000/3000=40 giây chỉ xét xả backlog không có dữ liệu mới theo service đã cho.

Rate thật thay đổi thì estimate phải được cập nhật và giữ giới hạn, không báo như thời điểm hoàn tất chắc chắn.

### Bài 7

5000 là lượng của cùng một progress/batch đang được đọc lại, không phải5000 hàng mới mỗi lần poll.100000 là do cộng observation lặp.

Giữ raw observation cùng query id/runId/batchId/timestamp và policy dedup telemetry. Với đếm xử lý logic qua restart, dùng checkpoint generation/query/batch cùng trạng thái/giao thức phù hợp; raw retry theo run vẫn cần giữ để điều tra. Không dùng batchId toàn cục cho mọi query.

### Bài 8

Chưa đủ. Kafka group commit có thể không phải tiến độ Spark đang quản lý; mốc query lại đã cũ, còn đích chưa có visibility mới.

Nối registry đúng cluster/topic/query/checkpoint, Spark progress/exception/runtime, metrics source và commit/manifest/freshness của mart. Đồng thời kiểm tra đường telemetry. Chưa có dữ kiện hợp lệ phải báo thiếu quan sát hoặc incident cần điều tra, không báo lag0 là khỏe.

### Bài 9

Ở bối cảnh thứ nhất, idle có thể hợp lệ; giữ lifecycle và collector heartbeat, đối chiếu nhu cầu nguồn. Không cảnh báo dữ liệu thiếu chỉ vì không có sự kiện mới.

Ở bối cảnh thứ hai, có dữ liệu nguồn mà query không tiến là dấu hiệu khác: xem source identity/offset gap, trigger đang chạy hay chờ, lỗi quyền/broker, rate cap, state/sink/checkpoint và collector. Active không thay cho bằng chứng tiến độ.

## 18. Tự kiểm tra một hệ quan sát streaming

- Mọi metric có query/generation/run và nguồn đúng?
- Có lưu timestamp của progress lẫn thời điểm nhận?
- Rate được ghi rõ đơn vị/cửa sổ, không nhầm producer với input được chọn?
- Backlog được tính theo đúng source, đủ partition và ảnh chụp còn mới?
- Offset gap, event count, byte và tuổi dữ liệu được phân biệt?
- ETA chỉ xuất khi đủ giả định và đang draining?
- Có mốc commit/visibility để đánh giá sản phẩm dữ liệu?
- Missing/idle/stale/terminated được giữ riêng?
- Polling và retry không làm đếm lặp?
- Listener/exporter có giới hạn, health và retention riêng?
- Cảnh báo có SLO, thời gian duy trì, startup policy và hành động rõ?
- Đã kiểm thử chậm nguồn/đích, restart, lỗi query và mất telemetry?

Một hệ giám sát tốt cho biết pipeline đã tiến đến đâu và bằng chứng ấy mới, đầy đủ tới mức nào. Nó giúp người vận hành tìm đúng ranh giới chậm và bảo vệ dữ liệu cần phục vụ, thay vì chỉ xác nhận tiến trình Spark vẫn đang chạy.
