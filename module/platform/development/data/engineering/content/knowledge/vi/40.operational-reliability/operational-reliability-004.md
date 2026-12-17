# Xử lý quá tải, backpressure và thiếu tài nguyên

Một pipeline xử lý đơn hàng có thể hoạt động ổn định vào ngày thường nhưng bắt đầu trễ vào giờ cao điểm: Kafka nhận sự kiện nhanh hơn Spark tiêu thụ, checkpoint kéo dài, hàng đợi của bộ điều phối tăng và các truy vấn dbt cạnh tranh tài nguyên với dashboard. Nếu chỉ tăng số lần retry hoặc số executor, hệ thống thậm chí có thể nghẽn nặng hơn vì mọi thành phần cùng truy cập một cơ sở dữ liệu đã quá tải.

Trong **Data Engineering**, độ tin cậy vận hành không chỉ là khởi động lại job thất bại. Cần kiểm soát **lượng công việc đi vào**, **năng lực xử lý thực tế**, **tài nguyên giới hạn** và **cách hệ thống phản ứng khi nhu cầu vượt năng lực**. Bài học này tập trung vào ba vấn đề liên hệ chặt chẽ:

- **Quá tải (overload):** lượng công việc cần xử lý vượt năng lực đáp ứng trong một khoảng thời gian.
- **Backpressure (điều tiết ngược):** cơ chế làm chậm hoặc giới hạn lượng công việc được nhận/đẩy tới một tầng khi tầng sau chưa xử lý kịp.
- **Thiếu tài nguyên (resource exhaustion/contention):** CPU, RAM, I/O, mạng, kết nối, quota, slot hay dung lượng state/đĩa trở thành nút thắt.

Đây là bài thuộc chương **Độ tin cậy vận hành** của module **DATA_ENGINEERING**. Các tình huống được đặt trong kiến trúc **warehouse/lakehouse**, luồng **batch hoặc streaming**, sử dụng **Spark, dbt, công cụ điều phối và DataOps**. Những ngưỡng minh họa bên dưới chỉ là dữ liệu học tập, không phải cấu hình mặc định cho mọi hệ thống.

## 1. Mục tiêu và tư duy tổng thể

Sau bài này, bạn có thể:

1. Dùng tốc độ đến, tốc độ xử lý và backlog để xác định quá tải ngắn hạn hay kéo dài.
2. Phân biệt **backpressure chủ động** với **nghẽn không kiểm soát** và hiểu vì sao backpressure không tạo thêm năng lực xử lý.
3. Chẩn đoán nút thắt theo stage/tài nguyên trong Kafka, Spark, dbt, warehouse và bộ điều phối.
4. Chọn biện pháp **giới hạn tốc độ, điều phối đồng thời, tối ưu phép biến đổi, tăng năng lực hoặc giảm tải** theo mục tiêu dữ liệu.
5. Thiết kế retry, checkpoint, idempotency, cảnh báo và quy trình phục hồi có kiểm chứng.

| Thuật ngữ | Cách hiểu | Ví dụ |
| --- | --- | --- |
| **Arrival rate (\(\lambda\))** | Tốc độ công việc đến một hàng đợi/stage. | Kafka nhận 400 sự kiện/giây. |
| **Service rate (\(\mu\))** | Tốc độ một stage thực sự xử lý và xác nhận hoàn tất. | Consumer commit 300 sự kiện/giây. |
| **Backlog / queue depth** | Công việc chưa được xử lý xong đang chờ. | 30.000 sự kiện chưa được consumer xử lý. |
| **Backpressure** | Tín hiệu hoặc chính sách làm giảm tốc độ nhận/đẩy công việc. | Chỉ đọc tối đa một lượng offset mỗi micro-batch. |
| **Throttling / rate limit** | Áp trần tốc độ/công suất ở một vị trí. | Giới hạn 2 job ghi warehouse chạy đồng thời. |
| **Load shedding** | Từ chối/bỏ một phần tải theo chính sách để bảo vệ dịch vụ. | Chỉ có thể bỏ sự kiện không quan trọng nếu yêu cầu nghiệp vụ cho phép. |
| **Autoscaling** | Thay đổi tài nguyên theo tín hiệu nhu cầu và giới hạn hệ thống. | Tăng executor khi backlog và CPU tăng kéo dài. |
| **Graceful degradation** | Duy trì chức năng cốt lõi, giảm chức năng phụ trong quá tải. | Tạm hoãn báo cáo ít ưu tiên, vẫn chạy ingest bắt buộc. |

**Quan trọng:** pipeline còn trạng thái **RUNNING** không có nghĩa khỏe mạnh. Nếu tốc độ đến vượt tốc độ xử lý đủ lâu, backlog và độ tuổi dữ liệu sẽ tăng dù không có exception.

## 2. Hiểu quá tải bằng mô hình hàng đợi

Với một hàng đợi trong khoảng \(\Delta t\), một mô hình đơn giản là:

\[
Q_{t+\Delta t}=\max(0,\; Q_t + A_{\Delta t}-C_{\Delta t})
\]

Trong đó:

- \(Q_t\): backlog đầu kỳ, đơn vị công việc (ví dụ sự kiện).
- \(A_{\Delta t}\): số đơn vị đến trong kỳ.
- \(C_{\Delta t}\): số đơn vị thực sự được xử lý hoàn tất trong kỳ, không vượt quá số công việc sẵn có.

Nếu tốc độ trung bình tương đối ổn định:

\[
\Delta Q \approx (\lambda-\mu)\,\Delta t
\]

Khi **\(\lambda > \mu\)** kéo dài, hàng đợi tăng. Khi **\(\mu > \lambda\)** và hàng đợi đang có việc, backlog có thể giảm. Khi **\(\lambda \approx \mu\)**, hệ thống rất ít dư địa để hấp thụ đột biến, retry, checkpoint hoặc tranh chấp tài nguyên.

### 2.1. Ví dụ tính backlog và thời gian hồi phục

Trong **5 phút**, topic nhận **120.000 sự kiện**; một consumer group xử lý và xác nhận tiến độ **90.000 sự kiện**. Giả sử không có phát lại, không có hoạt động xóa/compaction ảnh hưởng phép đếm và các con số đã quy về cùng tập partition:

\[
\lambda=\frac{120.000}{300}=400\ \text{events/s}
\]

\[
\mu=\frac{90.000}{300}=300\ \text{events/s}
\]

\[
\Delta Q=120.000-90.000=30.000\ \text{events}
\]

Nếu đây là mức ổn định liên tục, backlog **tăng 100 sự kiện/giây**. Không thể kết luận độ trễ của từng sự kiện chỉ từ backlog vì sự kiện có kích thước/chi phí xử lý khác nhau và tốc độ có thể thay đổi theo thời gian.

Giả sử sau tối ưu, consumer **xác nhận được 500 events/s**, tốc độ đến giữ **400 events/s**, backlog ở thời điểm bắt đầu hồi phục là **30.000 events**:

\[
\text{net drain rate}=500-400=100\ \text{events/s}
\]

\[
\text{thời gian xả backlog}\approx\frac{30.000}{100}=300\ \text{s}=5\ \text{phút}
\]

Đây chỉ là **ước lượng trong điều kiện tốc độ ổn định và công việc tương đối đồng nhất**. Nếu checkpoint, sink commit, dữ liệu đến muộn, phân vùng bị lệch tải hoặc nguồn tăng tốc, thời gian thực tế có thể khác đáng kể.

### 2.2. Vì sao cần năng lực dự phòng?

Nếu một hệ thống có \(\lambda=400\) và năng lực cực đại \(\mu=405\) events/s, nó chỉ có 5 events/s để xả backlog; một spike ngắn có thể mất rất lâu để hồi phục. Nên thiết kế **headroom** theo SLO, mức biến động tải, thời gian khôi phục mong muốn và chi phí.

Trong hệ thống hàng đợi ổn định, **Little's Law** cho biết \(L=\lambda W\) khi các đại lượng được đo nhất quán ở trạng thái ổn định. Công thức này hữu ích để hiểu quan hệ giữa lượng việc trong hệ thống, throughput và thời gian lưu lại, nhưng **không nên áp dụng máy móc** cho backlog đang tăng không ổn định, một Kafka consumer có nhiều partition hoặc batch bị chặn bởi lịch.

## 3. Vẽ đường nghẽn trước khi chọn giải pháp

Một pipeline thực tế gồm nhiều tầng; điều chỉnh sai tầng có thể chuyển vấn đề từ hàng đợi này sang hàng đợi khác.

~~~mermaid
flowchart LR
    A["Nguồn phát sự kiện"] --> B["Broker / Kafka"]
    B --> C["Spark ingest"]
    C --> D["Spark transform / state"]
    D --> E["Lakehouse sink"]
    E --> F["dbt / warehouse"]
    F --> G["Dashboard / API"]
    H["CPU / RAM / network / storage / quota"] -. "Giới hạn" .-> C
    H -. "Giới hạn" .-> D
    H -. "Giới hạn" .-> E
    H -. "Giới hạn" .-> F
    I["Metrics + logs + run metadata + lineage"] -. "Quan sát" .-> B
    I -. "Quan sát" .-> D
    I -. "Quan sát" .-> F
~~~

Ví dụ Spark đọc nhanh nhưng ghi Delta/Iceberg chậm do commit conflict: tăng số executor để đọc thêm dữ liệu có thể chỉ **tăng áp lực lên sink**. Nếu warehouse đã cạn slot kết nối, chạy nhiều job dbt song song có thể làm **thời gian chờ và số truy vấn bị từ chối tăng**, chứ không tăng throughput thực tế.

### 3.1. Tín hiệu chẩn đoán theo tầng

| Tầng | Triệu chứng thường gặp | Cần kiểm tra |
| --- | --- | --- |
| **Nguồn/broker** | Ingress tăng đột ngột, partition lệch tải, lag tăng, quota throttling. | Ingress events/s, dung lượng broker, partition distribution, consumer group lag, retention còn lại. |
| **Spark compute** | Micro-batch kéo dài, task retry, GC, OOM, CPU/heap bão hòa. | Task/stage duration, skew, executor memory, GC, spill, shuffle, số partition. |
| **Stateful streaming** | State store/phần checkpoint lớn, commit dài, watermark tiến chậm. | State size, state operator metrics, checkpoint duration, event-time progress, late data. |
| **Object/lakehouse sink** | Throughput ghi giảm, lỗi commit, nhiều file nhỏ, rate limit I/O. | File counts/sizes, write conflicts, object API errors, bandwidth, checkpoint/transaction log. |
| **dbt/warehouse** | Nhiều truy vấn xếp hàng, hết connections/slots, spill ra disk. | Query queue time, execution time, warehouse load, concurrency, query plan, credits/quota. |
| **Orchestrator** | Task đang queued, pool đầy, nhiều run chồng nhau, retry storm. | Pool slots, task concurrency, lịch dự kiến, active runs, thời gian chờ executor/worker. |
| **Downstream** | Data freshness xấu, dashboard dùng dữ liệu cũ dù job upstream SUCCESS. | Thời điểm publication, quality gate, cache/refresh, lineage và consumer SLO. |

**Phân biệt “nhiều việc” với “làm việc chậm”**: runtime tăng do input tăng chưa đủ kết luận thiếu tài nguyên. Phải đọc cùng throughput, queue wait, tốc độ đến, error rate và độ mới dữ liệu.

## 4. Backpressure thực chất là gì?

**Backpressure** là cách hệ thống phát hiện bên tiêu thụ không theo kịp và **giới hạn tốc độ đưa thêm công việc vào phần đang nghẽn**. Mục tiêu là tránh tăng bộ nhớ/queue vô hạn, giảm retry cascade và duy trì hành vi có kiểm soát.

Các cơ chế phổ biến:

1. **Pull-based pacing:** consumer chỉ lấy thêm khi sẵn sàng; tạm ngừng hoặc giới hạn số bản ghi/batch.
2. **Bounded queue:** hàng đợi có giới hạn; khi đầy thì chặn, từ chối hoặc lưu bền vững ở lớp khác theo chính sách.
3. **Rate limiting / admission control:** đặt hạn mức nhận công việc theo stage, tenant, tài nguyên hoặc mức ưu tiên.
4. **Concurrency limiting:** kiểm soát số task/query/job song song để tránh tranh chấp CPU, RAM, kết nối và locks.
5. **Credit/acknowledgment-based flow control:** bên sau thông báo năng lực tiếp nhận hoặc kết quả commit; bên trước không đẩy vô hạn.

**Không phải mọi giới hạn tốc độ đều là backpressure tự động.** Một giá trị cố định như “đọc tối đa 9.000 bản ghi mỗi trigger” chỉ là **throttling cấu hình sẵn**; nó có thể tham gia chiến lược backpressure nhưng không tự tăng/giảm theo mọi loại nút thắt.

### 4.1. Backpressure không giải quyết tốc độ xử lý thiếu hụt kéo dài

Nếu nguồn liên tục tạo **400 events/s** nhưng consumer an toàn chỉ commit **300 events/s**, việc đặt giới hạn đọc ở **300 events/s** bảo vệ consumer không bị tràn, nhưng **100 events/s vẫn tích tụ ở upstream**. Khi backlog tăng tới giới hạn retention, vấn đề trở thành nguy cơ mất dữ liệu.

Muốn hệ thống bền vững phải kết hợp **tăng năng lực thực, tối ưu phép xử lý, thay đổi cách lấy dữ liệu, giảm tải đầu vào hợp lệ hoặc thương lượng lại SLO**. Việc bỏ sự kiện nghiệp vụ quan trọng chỉ để giữ biểu đồ lag “xanh” là sai nếu không có chính sách cho phép.

### 4.2. Throttle, buffer, shed: khác nhau thế nào?

| Biện pháp | Điều được bảo vệ | Rủi ro và điều kiện |
| --- | --- | --- |
| **Throttle** | Giới hạn tải lên downstream. | Backlog chuyển lên upstream, cần đủ retention/capacity. |
| **Durable buffer** | Chịu được spike trong khi consumer phục hồi. | Cần giám sát tuổi hàng đợi, dung lượng, thời hạn lưu và khả năng replay. |
| **Pause** | Ngừng nhận việc mới một thời gian. | Phải biết nguồn có giữ dữ liệu hay không; batch có thể trễ SLO. |
| **Scale out** | Thêm tài nguyên khi workload có thể song song. | Chịu giới hạn partition, skew, quota, state transfer và sink. |
| **Load shedding** | Bảo vệ chức năng quan trọng bằng cách loại bớt tải. | Chỉ dùng cho dữ liệu không bắt buộc, có chính sách mất mát và phép đo rõ. |
| **Priority scheduling** | Giữ năng lực cho pipeline ưu tiên cao. | Job ít ưu tiên có thể bị starvation; cần giới hạn chờ. |

## 5. Spark Structured Streaming: giới hạn tốc độ và giám sát micro-batch

Trong Spark Structured Streaming với nguồn Kafka, một lựa chọn thường dùng là **maxOffsetsPerTrigger** để giới hạn tổng số offset tối đa được lấy trong một trigger, có phân bổ theo partition theo cơ chế nguồn. Một trigger chạy chậm vẫn có thể kéo dài hơn thời gian được cấu hình.

~~~python
# Minh họa Spark Structured Streaming đọc Kafka.
# endpoint, topic, đường checkpoint và sink cần cấu hình theo dự án.
events = (
    spark.readStream
    .format("kafka")
    .option("kafka.bootstrap.servers", "broker.example.internal:9092")
    .option("subscribe", "orders_events")
    .option("maxOffsetsPerTrigger", "9000")
    .load()
    .selectExpr("CAST(value AS STRING) AS payload")
)

query = (
    events.writeStream
    .format("delta")
    .option("checkpointLocation", "/mnt/checkpoints/orders_ingest_prod")
    .option("path", "/mnt/lakehouse/bronze/orders_events")
    .trigger(processingTime="30 seconds")
    .start()
)
~~~

Đây là **ví dụ minh họa**, không phải cấu hình sẵn chạy được ở mọi môi trường. Đường checkpoint phải bền vững, được phân quyền và không dùng chung tùy tiện giữa các query độc lập. Kafka, sink Delta và Spark cần phiên bản/gói kết nối phù hợp.

**9.000 offsets/trigger** với trigger đặt 30 giây chỉ tương đương **mức đọc tối đa trung bình 300 offsets/s nếu mỗi trigger thực sự bắt đầu đúng mỗi 30 giây**; không phải cam kết throughput. Nếu một trigger mất 50 giây, tốc độ tiêu thụ thấp hơn; nếu nguồn liên tục đến nhanh hơn mức đọc, backlog sẽ tăng. Không sửa tốc độ đọc trước khi xác định liệu nút thắt là **CPU transform, shuffle, state store, checkpoint hay sink**.

### 5.1. Các metrics nên đọc cùng nhau

- **numInputRows / inputRowsPerSecond / processedRowsPerSecond:** khối lượng và tốc độ trong micro-batch theo định nghĩa Spark; kiểm tra cả thời gian trigger.
- **durationMs:** thời gian của các bước trigger, thao tác query planning, commit và offset khi được cung cấp.
- **event-time progress / watermark:** mức xử lý theo thời gian sự kiện; không đồng nghĩa 1-1 với backlog hoặc độ trễ consumer.
- **stateOperators:** số hàng state, tài nguyên state store, thời lượng cập nhật và khả năng tăng state liên tục.
- **Kafka lag theo partition:** phát hiện phân vùng nóng và consumer tiến độ chậm.
- **executor metrics:** CPU, memory, GC, shuffle spill, disk/network và task skew.

Một metric **processedRowsPerSecond cao** không tự chứng minh dữ liệu đã commit đầy đủ ở sink; cần xác minh **checkpoint progress, transaction commit, data quality và publication**.

### 5.2. Stateful streaming cần chính sách event-time đúng

Với window aggregation, join hai stream hoặc dedup có trạng thái, state có thể tăng nếu watermark và điều kiện hết hạn không phù hợp. Thiết kế watermark cần dựa trên **giới hạn dữ liệu đến muộn có thể chấp nhận về mặt nghiệp vụ**, không phải chỉ giảm RAM bằng cách đẩy watermark nhanh hơn.

Nếu chính sách khiến sự kiện đến muộn bị loại hoặc không cập nhật kết quả, hãy đo **late-event rate**, ghi lý do và xử lý theo data contract. Không gọi việc rơi mất sự kiện hợp lệ là “tối ưu backpressure”.

## 6. Batch, dbt và bộ điều phối: tránh tạo bão công việc

Trong hệ thống batch, quá tải thường không hiện ra như consumer lag mà qua **hàng đợi job, thời gian chờ tài nguyên, số run chồng nhau và tranh chấp truy vấn**.

### 6.1. Điều phối theo pool và mức đồng thời

Ví dụ DAG Airflow giả định đã tạo **pool warehouse_writes** với số slot phù hợp năng lực warehouse:

~~~python
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.empty import EmptyOperator

with DAG(
    dag_id="daily_revenue",
    start_date=datetime(2026, 12, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
) as dag:
    ingest = EmptyOperator(task_id="ingest")
    validate = EmptyOperator(task_id="validate")
    publish = EmptyOperator(
        task_id="publish",
        pool="warehouse_writes",
        retries=2,
        retry_delay=timedelta(minutes=2),
        retry_exponential_backoff=True,
    )
    ingest >> validate >> publish
~~~

**Các EmptyOperator chỉ mô phỏng dependency; không thực hiện ingest, validate hoặc publish thật.** Cấu hình **max_active_runs=1** hạn chế run của **DAG này**, còn pool giới hạn các task cùng dùng pool giữa nhiều DAG nếu đã được cấu hình tương ứng. Cần tính cả schedule/data interval, timezone, catchup và SLO; đặt concurrency thấp hơn có thể giảm tranh chấp nhưng làm hàng đợi kéo dài.

### 6.2. dbt và warehouse có năng lực hữu hạn

- **dbt threads** điều chỉnh số node có thể được thực thi đồng thời trong một invocation; không nhất thiết bằng đúng số query đang chạy nếu phụ thuộc trong DAG giới hạn song song.
- Quá nhiều invocation dbt, mỗi invocation có nhiều threads, có thể tạo **query storm** và tranh chấp kết nối/slots/warehouse resources.
- Các phép join lớn, sort/shuffle, incremental scan sai filter hoặc không tận dụng partition có thể tạo **spill** và tăng runtime dù số luồng không đổi.
- Nên dùng **pool/semaphore/queue**, lịch chạy lệch giờ, giới hạn connection, cân bằng job ngắn/dài và phân bổ warehouse phù hợp SLO.

**Tăng threads trước khi đọc query queue time và execution time** có thể làm hệ thống chậm hơn. Hãy xác định nút thắt bằng query plan, wait time, số byte scan, số hàng và nguyên nhân lock/credit/quota cụ thể.

## 7. Thiếu tài nguyên: nhận diện đúng loại giới hạn

Không phải mọi lỗi thiếu tài nguyên đều nên xử lý bằng cách tăng RAM. Hãy nhận diện **loại tài nguyên, scope và cơ chế bão hòa**.

| Tài nguyên | Tín hiệu | Biện pháp ưu tiên xem xét |
| --- | --- | --- |
| **CPU** | CPU bão hòa kéo dài, task queue tăng, throughput giảm. | Giảm tính toán dư, tối ưu biểu thức, tăng CPU/parallelism nếu có headroom downstream. |
| **RAM/heap** | OOM, GC dài, executor bị kill, state store tăng. | Giảm dữ liệu giữ trong memory, tránh collect/aggregate lớn, xử lý skew, tối ưu state, tăng RAM nếu cần. |
| **Disk/temporary storage** | Spill mạnh, hết đĩa, checkpoint/file tạm lỗi. | Giảm shuffle, tối ưu partition, cấp thêm dung lượng/IOPS, dọn đúng theo vòng đời. |
| **Network** | Đọc/ghi remote chậm, retry connection, network saturation. | Giảm dữ liệu truyền, cải thiện locality, giới hạn fan-out, điều chỉnh băng thông/quota. |
| **Object storage/API quota** | HTTP throttling, retry nhiều, commit chậm. | Gộp thao tác hợp lý, điều tiết request, backoff có jitter, tối ưu kích thước file. |
| **Warehouse slots/connections** | Query queued hoặc rejected, connection pool full. | Giảm concurrency, xếp hàng theo ưu tiên, tối ưu truy vấn, scale có kiểm soát. |
| **Kafka partitions/consumer capacity** | Partition lag lệch mạnh, consumer nhàn nhưng một partition nghẽn. | Kiểm tra key distribution/skew, năng lực mỗi partition, kế hoạch repartition có rủi ro thứ tự. |
| **Quota/chi phí** | Autoscale bị chặn, hết credit/budget, job không được cấp tài nguyên. | Điều phối ưu tiên, dự trù quota/budget, giảm workload không thiết yếu và thương lượng SLO. |

### 7.1. Skew và shuffle: khi thêm worker chưa chắc hiệu quả

Giả sử 90% đơn hàng có cùng khóa join, chỉ một task xử lý phần lớn dữ liệu. Thêm executor không giải quyết tương xứng vì nút thắt nằm ở **một partition nóng**. Cần khảo sát key distribution, skew join, partitioning, broadcast join khi dữ liệu và bộ nhớ cho phép, hoặc thay đổi cách phân hoạch có kiểm thử ngữ nghĩa.

Với Spark, **spill to disk** không luôn là lỗi; đó có thể là cơ chế xử lý khi bộ nhớ không đủ cho shuffle/sort. Nhưng spill tăng mạnh kèm disk pressure và runtime kéo dài là tín hiệu cần tối ưu dữ liệu hoặc tài nguyên. Một job bị OOM phải được điều tra **mẫu dữ liệu, thay đổi code và state** trước khi chỉ nâng memory.

### 7.2. Autoscaling không thay thế capacity planning

Autoscaling cần:

1. **Tín hiệu scale** phù hợp: backlog age, throughput deficit, CPU, queue time hoặc số task chờ; tránh dựa duy nhất vào CPU của một stage.
2. **Giới hạn an toàn**: min/max workers, quotas, ngân sách và tốc độ scale.
3. **Tính song song thực**: số Kafka partitions, giới hạn concurrency của sink, khả năng phân chia state và bottleneck nối tiếp.
4. **Thời gian khởi động**: tạo cluster/worker có thể mất thời gian, không giải quyết spike tức thì.
5. **Scale-in an toàn**: checkpoint, graceful shutdown và tránh cắt executor khi đang commit.

Nếu sink chỉ có khả năng commit 300 events/s, scale compute để đọc 800 events/s có thể gây ùn ở bước cuối. **Năng lực của cả đường đi bị giới hạn bởi tầng nghẽn có hiệu lực.**

## 8. Retry, timeout và circuit breaker trong quá tải

Retry giúp vượt lỗi **tạm thời**, nhưng làm tăng tải nếu backend vốn đã bão hòa. Nhiều job đồng loạt retry có thể gây **retry storm**, khiến dịch vụ khó phục hồi.

### 8.1. Thiết kế retry có giới hạn

Các nguyên tắc:

1. **Chỉ retry lỗi phù hợp**: timeout tạm thời, throttling hoặc lỗi mạng có thể hồi phục; không retry vô hạn lỗi schema/validation hoặc logic nghiệp vụ sai.
2. **Exponential backoff có jitter**: giãn các lần thử và thêm độ ngẫu nhiên để tránh mọi worker thức dậy cùng lúc.
3. **Retry budget**: giới hạn số lần, tổng thời gian và mức tài nguyên dùng cho retry, tính theo SLO.
4. **Idempotency/deduplication**: mỗi lần chạy lại không tạo bản ghi/đơn hàng trùng, không cộng tiền hai lần, không phá checkpoint.
5. **Timeout rõ ràng**: tách thời gian chờ kết nối, đọc/ghi, chạy job và deadline tổng; quá ngắn gây retry giả, quá dài giữ tài nguyên quá lâu.
6. **Phân biệt lỗi nguồn và lỗi sink**: tránh retry cả pipeline nhiều giờ chỉ vì một request bị throttle ở bước ghi.

Ví dụ giả định các khoảng backoff **2 s, 4 s, 8 s**, cộng jitter và trần phù hợp. Đây không phải lịch mặc định cho mọi hệ thống; phải cân nhắc tải backend và thời hạn hoàn thành dữ liệu.

### 8.2. Circuit breaker và bulkhead

- **Circuit breaker:** khi downstream lỗi vượt ngưỡng, tạm ngừng gửi yêu cầu, sau đó thử lại hạn chế khi có dấu hiệu phục hồi. Với luồng dữ liệu bắt buộc, phải giữ công việc ở **buffer bền vững** hoặc trả lỗi có thể xử lý, không âm thầm mất dữ liệu.
- **Bulkhead/isolation:** tách pool tài nguyên, worker hoặc quota để một pipeline không làm tất cả pipeline còn lại chết theo.
- **Admission control:** từ chối/yêu cầu chờ các yêu cầu mới theo chính sách thay vì nhận vào queue vô hạn.
- **Priority:** dành slot cho dữ liệu quan trọng đã có SLO, nhưng phải theo dõi starvation đối với nhóm ít ưu tiên.

Một hệ thống không có **đường lưu giữ dữ liệu chờ** không thể coi “dừng xử lý” là backpressure an toàn: upstream có thể hết retention, từ chối request hoặc xóa dữ liệu trước khi consumer hồi phục.

## 9. Bảo vệ tính đúng dữ liệu khi giảm tải và hồi phục

Mục tiêu độ tin cậy là **vừa kiểm soát tải vừa duy trì cam kết dữ liệu**. Với batch/stream, cần chú ý:

| Vấn đề | Rủi ro trong quá tải | Biện pháp và phép kiểm tra |
| --- | --- | --- |
| **At-least-once / retry** | Một bản ghi được xử lý hai lần khi task chạy lại. | Dùng khóa nghiệp vụ, merge/upsert, dedup và test idempotency. |
| **Checkpoint / offset** | Commit offset trước khi sink bền vững có thể làm bỏ sót dữ liệu. | Thiết kế thứ tự xác nhận/commit đúng theo engine/sink và kiểm tra khôi phục. |
| **Late events** | Event trễ vượt watermark dẫn đến không cập nhật kết quả. | Chính sách dữ liệu đến muộn, phép đo và backfill/correction khi cần. |
| **Load shedding** | Mất bản ghi bắt buộc hoặc bias số liệu. | Chỉ áp dụng cho dữ liệu được phép mất, theo thứ tự ưu tiên và audit count. |
| **Backfill** | Job bù dữ liệu cạnh tranh tài nguyên với pipeline trực tuyến. | Pool ưu tiên, chạy theo lô nhỏ, giới hạn concurrency, kiểm tra nguồn/đích sau mỗi phần. |
| **Reprocessing** | Sink bị ghi lặp hoặc tính tổng tăng sau retry. | Chạy thử hai lần cùng input, so khóa, row counts, aggregate và snapshot. |
| **Poison record** | Một bản ghi lỗi làm cả micro-batch bị retry liên tục. | Validation rõ, quarantine/dead-letter theo chính sách, không nuốt lỗi âm thầm. |
| **Partial publish** | Consumer đọc bảng nửa chừng hoặc dữ liệu chưa qua quality. | Dùng commit/transaction/snapshot phù hợp, kiểm tra trước publication và cơ chế rollback. |

Không thể hứa **exactly-once end-to-end** chỉ vì Spark có checkpoint hoặc Kafka cho phép kiểm soát offset. Đảm bảo cuối cùng phụ thuộc **ngữ nghĩa đọc/ghi, sink, transaction, khóa dedup và hành vi khi retry/restart**. Với cơ sở dữ liệu ngoài, thường cần **idempotent writes**, upsert hoặc cơ chế transaction tương thích.

### 9.1. Thứ tự ưu tiên khi dữ liệu là bắt buộc

Trong tình huống throughput thiếu hụt, ưu tiên:

1. Bảo toàn dữ liệu đầu vào trong hàng đợi/buffer có retention và quyền truy cập phù hợp.
2. Không công bố kết quả không đầy đủ mà vẫn gắn nhãn SUCCESS.
3. Giới hạn workload gây tranh chấp, giữ năng lực cho pipeline có deadline quan trọng.
4. Tăng tốc xử lý bền vững và xả backlog có kiểm soát.
5. Thông báo nguy cơ vi phạm SLO/freshness cho consumer; theo dõi bằng mốc dữ liệu có thể dùng.

Khi buffer có nguy cơ hết thời hạn, cần kích hoạt **đường ứng phó ưu tiên cao** thay vì chờ đến lúc dữ liệu thực sự bị mất.

## 10. Observability, SLO và cảnh báo cho quá tải

Một dashboard vận hành nên kết hợp chỉ số **nhu cầu, năng lực, hàng đợi, độ trễ, lỗi và tài nguyên**. Chỉ nhìn CPU hoặc trạng thái DAG sẽ không đủ.

| Chỉ số | Cách diễn giải | Nguồn ví dụ |
| --- | --- | --- |
| **Ingress rate \(\lambda\)** | Tốc độ công việc tới hàng đợi. | Broker/event counter. |
| **Committed processing rate \(\mu\)** | Tốc độ xử lý hoàn tất và có thể xác nhận tiến độ. | Spark progress, offset checkpoint, sink commit metadata. |
| **Backlog/lag và backlog age** | Số lượng và tuổi công việc đang chờ. | Consumer group lag, queue metrics, event-time progress. |
| **Run/task duration và queue wait** | Xác định trễ trước khi chạy hoặc trong compute/sink. | Airflow, Spark UI, warehouse query history. |
| **CPU/memory/GC/spill/disk/IOPS** | Phát hiện tài nguyên bão hòa. | Metrics executor/cluster/storage. |
| **Retries, throttling, OOM, quality failures** | Phân biệt lỗi tạm thời, quá tải và dữ liệu sai. | Logs, error counters, data quality checks. |
| **Data freshness/availability** | Consumer nhận dữ liệu đúng thời điểm cam kết hay không. | Publication metadata, contract SLI. |
| **Recovery/drain rate** | Backlog có thực sự giảm sau khắc phục hay không. | Ingress vs committed rate, độ tuổi dữ liệu chờ. |

### 10.1. Thiết kế SLO về độ mới dữ liệu

Giả sử bảng **mart.orders_daily** phải **có thể đọc và đạt kiểm tra chất lượng** trước **07:00 ngày D+1**, theo múi giờ **Asia/Ho_Chi_Minh**. Một số SLI phù hợp:

- **On-time publication rate**: số partition giao đúng hạn/đạt quality gate chia tổng partition đến hạn.
- **Backlog age** cho streaming: tuổi sự kiện chưa công bố lâu nhất hoặc phân phối độ trễ, nếu có timestamp đáng tin.
- **Recovery time**: thời gian từ phát hiện quá tải đến khi backlog/độ trễ và khả năng phục vụ trở lại ngưỡng đã chốt.

Một SLO có thể bị vi phạm **dù tất cả job cuối cùng đều SUCCESS**. Nếu job chỉ bắt đầu lúc 07:10, retry thành công lúc 07:40, kết quả vẫn trễ so với cam kết 07:00.

### 10.2. Alert có thể hành động

| Điều kiện | Mục đích cảnh báo | Hành động ban đầu |
| --- | --- | --- |
| **\(\lambda > \mu\)** liên tục và backlog tăng qua nhiều cửa sổ | Dự báo không theo kịp tải. | Xác định stage nghẽn; kiểm tra quota và mức tăng đầu vào. |
| Tuổi sự kiện chờ gần retention hoặc deadline | Ngăn mất dữ liệu/vi phạm SLO. | Ưu tiên giữ dữ liệu và mở rộng/giảm tải theo runbook. |
| Task queue time tăng trong khi CPU warehouse bão hòa | Phát hiện tranh chấp tài nguyên. | Giảm concurrent jobs, phân loại ưu tiên, kiểm tra query plan. |
| Spark OOM/restart/GC hoặc spill tăng đột biến | Nhận diện giới hạn memory/shuffle. | Kiểm tra state/skew, schema/input change, tài nguyên executor. |
| Rate limit/throttling và retry tăng cùng lúc | Phát hiện retry storm. | Giảm concurrency/retry, backoff+jitter, bảo vệ sink. |
| Backlog không giảm sau scale-out | Báo rằng tăng compute chưa giải quyết bottleneck. | Xem giới hạn partition, sink, commit/checkpoint, skew. |

Tránh alert khi không có workload theo lịch dự kiến hoặc nguồn hợp lệ không sinh sự kiện. Hãy dùng **baseline, thời gian đánh giá, sample count, severity, owner và runbook** phù hợp; một ngưỡng chung áp cho mọi pipeline thường gây nhiễu.

## 11. Runbook xử lý một sự cố quá tải

Khi pipeline không theo kịp tải, nên điều tra và giảm tác động theo thứ tự có thể truy vết:

1. **Xác định tác động:** dataset, partition, consumer nào trễ; deadline, mức độ quan trọng và thời hạn lưu nguồn.
2. **Kiểm tra nhu cầu vs năng lực:** ingress, committed throughput, backlog, tuổi backlog và xu hướng theo từng stage/partition.
3. **Xác định bottleneck có bằng chứng:** CPU/memory/GC, Spark task skew, state/checkpoint, Kafka partition, object I/O, warehouse queue hoặc kết nối.
4. **Kiểm soát sự lan rộng:** giới hạn concurrency, hoãn backfill ít ưu tiên, bật backoff hợp lý, ngắt retry storm; bảo toàn dữ liệu bắt buộc.
5. **Khôi phục năng lực:** sửa lỗi logic/query, điều chỉnh partition/compute, tối ưu sink, tăng tài nguyên khi có headroom downstream.
6. **Xả backlog:** tăng committed rate lên trên arrival rate trong mức an toàn; theo dõi tốc độ xả, tuổi backlog và rủi ro retention.
7. **Kiểm tra dữ liệu:** idempotency, số lượng đầu vào/đầu ra, quality gate, checkpoint và trạng thái publication; chạy backfill/correction nếu cần.
8. **Phục hồi SLO và thông báo:** xác minh dữ liệu thực sự có thể truy vấn đúng phiên bản, cập nhật consumer và đóng/tiếp tục incident.
9. **Hậu kiểm:** root cause, thay đổi cấu hình/code, khoảng thời gian ảnh hưởng, capacity model và regression tests.

### 11.1. Bảng quyết định nhanh

| Hiện tượng quan sát | Ưu tiên kiểm tra | Không nên làm ngay |
| --- | --- | --- |
| Kafka lag tăng, Spark CPU còn thấp, sink ghi chậm | Sink commit, object storage throttle, quyền/lock, checkpoint. | Tăng số consumer/executor vô hạn. |
| Spark CPU 100%, xử lý transform tốn thời gian, sink nhàn | Thuật toán, vectorization, serialization, partitioning, CPU. | Chỉ tăng retry hoặc giảm timeout. |
| Một task Spark lâu vượt trội so với các task khác | Skew, hot key, spill, partition quá lớn. | Chỉ tăng tổng executor mà bỏ qua skew. |
| dbt queries queued lâu, nhiều DAG cùng chạy | Pool, threads, warehouse capacity, query concurrency. | Khởi chạy thêm các bản dbt build. |
| Throttling tăng và nhiều request retry cùng lúc | Backoff, jitter, retry budget, admission control. | Retry ngay lập tức trên mọi worker. |
| Backlog giảm nhưng dữ liệu vẫn cũ | Publish/quality gate, downstream refresh, event-time correctness. | Đánh dấu sự cố đã khôi phục chỉ vì lag thấp. |
| Không có metric mới nhưng logs vẫn có job chạy | Exporter/collector, nguồn metric, scrape/telemetry pipeline. | Kết luận throughput bằng 0 mà không đối chiếu. |

**Phân biệt chữa triệu chứng và giải quyết nguyên nhân:** giảm concurrency có thể cứu sink khỏi quá tải ngay, nhưng nếu nhu cầu trung bình lâu dài cao hơn năng lực sink, phải lập kế hoạch mở rộng hoặc điều chỉnh kiến trúc/SLO.

## 12. Capacity planning và thử tải có kiểm soát

Năng lực cần được đánh giá bằng **khối lượng thực tế và phân phối tải**, không chỉ số lượng CPU cores.

### 12.1. Lập giả định và đo giới hạn

Một kế hoạch thử tải nên ghi:

| Thành phần | Dữ kiện cần có |
| --- | --- |
| **Workload** | Kích thước record, schema, tỷ lệ sự kiện phức tạp, key skew, định dạng dữ liệu, late events. |
| **Arrival profile** | Trung bình, p95, đỉnh, spike dài bao lâu, giờ cao điểm và xu hướng tăng trưởng. |
| **Compute/sink** | Kích thước cluster, partition, giới hạn I/O, checkpoint interval, warehouse concurrency. |
| **Quality/semantics** | Có thể bỏ dữ liệu hay không, dedup, late-event policy, mức đảm bảo commit. |
| **SLO** | Thời gian giao, độ trễ tối đa, độ tin cậy và recovery target. |
| **Cost/quota** | Trần tài nguyên, thời gian provision, chi phí theo giờ và chi phí backfill. |

Chạy thử trên **môi trường cô lập với dữ liệu tổng hợp/đã được phép**. Tăng tải có kiểm soát cho đến khi nhận ra throughput bắt đầu bão hòa, latency/backlog tăng hoặc chất lượng giảm. Đo đường cong throughput–latency ở nhiều mức tải, không chỉ chạy một batch nhỏ rồi nhân tuyến tính.

### 12.2. Một bài toán tính capacity ngược

Một sự cố làm backlog tích tụ **720.000 events**. Sau khi phục hồi, dự kiến nguồn tiếp tục đến với **400 events/s**. Nhóm muốn xả backlog trong **60 phút**, giả sử không còn gián đoạn và chi phí xử lý mỗi event đủ ổn định.

Tốc độ xả ròng tối thiểu:

\[
\frac{720.000}{60 \times 60}=200\ \text{events/s}
\]

Vì hệ thống vẫn phải xử lý 400 events/s mới đến, committed processing rate cần đạt ít nhất:

\[
\mu_{\text{required}}\approx400+200=600\ \text{events/s}
\]

**600 events/s chỉ là ngưỡng lý tưởng**; trong thực tế cần headroom cho checkpoint, retry, skew và biến động đầu vào. Nếu sink tối đa chỉ commit 500 events/s thì tăng Spark executor vẫn không đạt mục tiêu 60 phút. Phải cải thiện năng lực sink, giảm tải hợp lệ, kéo dài mục tiêu hoặc dùng phương án kiến trúc khác.

## 13. Bài thực hành: xử lý nghẽn trong luồng đơn hàng

### Bối cảnh giả định

Hệ thống **orders_stream** nhận các sự kiện đơn hàng từ Kafka, Spark Structured Streaming chuẩn hóa và ghi vào lakehouse. Một pipeline dbt theo lô đọc bảng chuẩn hóa để cập nhật dashboard doanh thu. Tất cả dữ kiện sau là **một tình huống thực hành thống nhất**, dùng các giá trị giả định; không có sự kiện nào được phép bị bỏ và các lần ghi lại phải idempotent.

- Trong **10 phút** gần đây, Kafka nhận **240.000 sự kiện**. Spark xác nhận xử lý thành công và ghi bền vững **180.000 sự kiện**; backlog lúc đầu kỳ bằng **0**.
- Spark đang cấu hình **maxOffsetsPerTrigger = 6.000**, chu kỳ trigger dự kiến **20 giây**. Thực tế mỗi micro-batch mất gần **20 giây**, nên tốc độ đạt được tương ứng với số offset đã commit.
- Giám sát cho thấy **CPU Spark khoảng 45%**, nhưng **sink commit time tăng mạnh** và object storage trả lỗi throttling. Các job dbt backfill đồng thời cũng đang ghi cùng khu vực dữ liệu.
- Sau khi giới hạn writer, tối ưu sink và **nâng maxOffsetsPerTrigger từ 6.000 lên 12.000 một cách có kiểm soát** (giữ chu kỳ trigger dự kiến 20 giây), nhóm đo được committed rate bền vững **500 events/s**; tốc độ đến dự kiến vẫn **400 events/s**.
- Mọi dữ liệu phải được giữ đủ lâu để replay và không thể công bố báo cáo từ bảng chỉ mới ghi một phần hoặc quality gate chưa PASS.

### Yêu cầu

1. Tính **arrival rate**, **committed processing rate** và **backlog sau 10 phút**.
2. Nếu giữ nguyên maxOffsetsPerTrigger, nhận xét trần số offset/giây theo trigger lý tưởng và vì sao chỉ tăng số executor có thể không giải quyết sự cố.
3. Khi committed rate nâng lên **500 events/s** và nguồn vẫn đến **400 events/s**, ước lượng thời gian xả backlog vừa tính. Nêu các giả định.
4. Đề xuất **ba hành động giảm tác động ngay** và **ba hành động xử lý nguyên nhân gốc**; chỉ rõ cách bảo toàn dữ liệu.
5. Chọn ít nhất **sáu metrics** cần hiển thị và **hai alert** có thể hành động; đừng chỉ dựa vào CPU.
6. Sau khôi phục, test nào chứng minh không mất sự kiện, không ghi trùng và bảng đủ chất lượng trước khi công bố?

<details>
<summary>Đáp án tự đối chiếu</summary>

**Câu 1.** Khoảng thời gian = 600 giây. Arrival rate = **240.000/600 = 400 events/s**. Committed processing rate = **180.000/600 = 300 events/s**. Backlog cuối kỳ = **0 + 240.000 − 180.000 = 60.000 events**.

**Câu 2.** 6.000 offsets mỗi 20 giây tương đương **trần lý tưởng 300 offsets/s** nếu trigger hoàn thành đúng chu kỳ; không cam kết tốc độ thực. Tăng executor có thể không hiệu quả vì CPU chưa bão hòa, bottleneck ở **sink commit/throttling**, chưa kể trần đọc ở nguồn đang giới hạn. Phải xử lý sink, giới hạn writer cạnh tranh và sau đó điều chỉnh giới hạn đọc phù hợp năng lực đo được.

**Câu 3.** Tốc độ xả ròng = **500 − 400 = 100 events/s**. Thời gian xả backlog **60.000 / 100 = 600 giây = 10 phút**. Điều này chỉ khả thi sau khi đã tăng giới hạn đọc: 12.000 offsets/20 giây tương ứng trần lý tưởng 600 offsets/s, cao hơn throughput đo được 500 events/s. Giả sử tốc độ bền vững, arrival rate ổn định, không có thêm retry, replay hoặc sự cố và mọi con số dùng đơn vị commit tương thích.

**Câu 4.** Giảm tác động: (i) giới hạn/hoãn các job dbt backfill ít ưu tiên để giảm writer contention; (ii) giữ nguồn ở Kafka/buffer bền vững, theo dõi retention và tuổi backlog; (iii) dùng backoff có jitter, giới hạn retry/throttle đối với sink, không bỏ sự kiện. Xử lý gốc: (i) tối ưu sink commit, small files và object API request pattern; (ii) phân bổ lại lịch ghi, pool/concurrency và tài nguyên của stage sink; (iii) thử tải để xác lập throughput bền vững, điều chỉnh source rate khi sink đã hồi phục. Cần xác nhận hạ tầng thực tế trước khi quyết định scale.

**Câu 5.** Metrics: Kafka ingress rate, committed processing rate, backlog theo partition, backlog age, Spark trigger duration, sink commit latency/throttling, checkpoint status, dbt concurrent writes, object storage error rate, data freshness và quality status. Alert: backlog/tuổi backlog tăng kéo dài trong khi \(\lambda>\mu\); throttling/sink commit latency vượt ngưỡng và gần chạm SLO/retention. Mỗi alert gắn owner và runbook.

**Câu 6.** Đối chiếu nguồn với checkpoint/offset và số sự kiện hợp lệ đã commit; test uniqueness theo event ID và khóa nghiệp vụ; chạy lại input/trigger mẫu để kiểm tra idempotency; xác nhận không có gap, duplicate hoặc partition thiếu; test schema, null, giá trị hợp lệ, đối soát downstream và publication snapshot **sau khi quality gate PASS**.

</details>

## 14. Checklist độ tin cậy vận hành

- [ ] Đã xác định đúng stage nghẽn qua ingress, committed throughput, queue wait, backlog age và metrics tài nguyên.
- [ ] Backpressure có giới hạn rõ, upstream có cơ chế lưu dữ liệu đủ lâu và không âm thầm làm mất sự kiện bắt buộc.
- [ ] Throttle/concurrency phù hợp năng lực **stage chậm nhất**, không chỉ số executor có thể tạo.
- [ ] Có capacity headroom, quota/budget và kế hoạch xả backlog theo SLO.
- [ ] Retry có trần, exponential backoff/jitter và không làm sink quá tải thêm.
- [ ] Checkpoint, offset, idempotency và commit semantics được kiểm tra khi retry/restart.
- [ ] Dữ liệu đến muộn, dữ liệu lỗi và quarantine có chính sách, không dùng load shedding trái yêu cầu.
- [ ] Batch backfill có pool/ưu tiên để không làm gián đoạn luồng production quan trọng.
- [ ] Dashboard có lỗi, GC/OOM/spill, queue, throttling, throughput, freshness và trạng thái quality gate.
- [ ] Cảnh báo dựa trên nguy cơ SLO/retention và có runbook, owner, điều kiện đóng sự cố.
- [ ] Đã diễn tập spike, sink throttle, worker restart, task retry, quota cạn và phục hồi backlog.
- [ ] Sau sự cố, số liệu nguồn/đích và bản công bố đã được đối chiếu; root cause và biện pháp phòng ngừa được ghi lại.

**Ghi nhớ:** backpressure là một **cơ chế bảo vệ luồng xử lý**, không phải năng lực xử lý mới. Độ tin cậy vận hành đến từ việc hiểu **tốc độ đến so với tốc độ hoàn tất**, tìm đúng tầng nghẽn, quản lý tài nguyên và retry có giới hạn, đồng thời bảo vệ tính đầy đủ và chất lượng dữ liệu trong suốt quá trình phục hồi. Trên hệ thống lakehouse, batch và streaming, điều kiện cuối cùng vẫn là **consumer nhận được đúng dữ liệu, đúng lúc, với bằng chứng công bố và kiểm tra chất lượng rõ ràng**.
