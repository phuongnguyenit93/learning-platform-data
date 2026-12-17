# Chọn kích thước batch và mức song song phù hợp

## 1. Bài toán hiệu năng và chi phí trong Data Engineering

Một pipeline có thể tạo ra dữ liệu chính xác nhưng vẫn không đáp ứng nhu cầu sử dụng nếu chạy quá chậm, chiếm quá nhiều tài nguyên hoặc phát sinh chi phí lớn. Ví dụ, một công việc Spark đọc 240 GiB dữ liệu từ lakehouse, làm sạch, join dimension rồi ghi bảng fact có thể gặp hai vấn đề trái ngược:

- Chia dữ liệu thành quá nhiều batch/partition nhỏ khiến scheduler, kết nối và thao tác mở/đóng file chiếm phần lớn thời gian.
- Chia thành quá ít batch/partition lớn khiến một số task phải xử lý lượng dữ liệu quá mức, spill ra đĩa, lỗi bộ nhớ hoặc khiến tài nguyên nhàn rỗi.

Tăng số executor, task hay kết nối nguồn **không luôn làm pipeline nhanh hơn**. Database nguồn có thể chỉ phục vụ được vài truy vấn đồng thời; API có rate limit; object storage có giới hạn thông lượng; sink có thể chậm ở bước commit; một phép join bị skew có thể giữ lại một task chậm cuối cùng. Tăng tài nguyên ở nơi không phải nút thắt sẽ làm tăng chi phí mà không cải thiện đáng kể tốc độ.

**Chọn kích thước batch và mức song song phù hợp** là cân bằng giữa độ trễ, throughput, tài nguyên, độ ổn định, chi phí và mức ảnh hưởng tới các hệ thống khác, dựa trên số đo thực tế và giới hạn đã biết.

Bài học thuộc chương **Hiệu năng và chi phí** của module `DATA_ENGINEERING`: kiến trúc warehouse/lakehouse, ingestion theo lô và thời gian thực, biến đổi bằng dbt/Spark, điều phối, kiểm tra chất lượng, lineage và vận hành theo DataOps.

Sau bài học, người học có thể:

1. Phân biệt batch size, kích thước partition, độ song song thực tế và số job chạy đồng thời.
2. Ước lượng task count, execution waves, throughput, chi phí và giới hạn tài nguyên.
3. Chọn điểm bắt đầu cho Spark, JDBC/API ingestion, Kafka streaming và ghi dữ liệu lakehouse.
4. Thiết kế thử nghiệm hiệu năng có dữ liệu so sánh và tiêu chí chấp nhận rõ ràng.
5. Điều chỉnh cấu hình mà vẫn bảo đảm contract, tính đúng dữ liệu, idempotency và SLO.
6. Dùng cảnh báo, chính sách và quy trình CI/CD để tránh thay đổi cấu hình gây ảnh hưởng production.

## 2. Làm rõ các khái niệm dễ nhầm

| Khái niệm | Định nghĩa | Đơn vị/tham số ví dụ |
| --- | --- | --- |
| **Batch size** | Lượng dữ liệu được gom để xử lý/gửi/commit trong một lần logic | 50.000 bản ghi/request, 100 MiB/lô, một ngày dữ liệu |
| **Input split/partition** | Đơn vị dữ liệu được engine giao cho task đọc/xử lý | Parquet split, Spark partition |
| **Micro-batch** | Phần dữ liệu streaming engine xử lý trong một lượt trigger | Số event, byte, chu kỳ giây |
| **Task parallelism** | Số task *có thể thực thi đồng thời* ở một giai đoạn | 16 task slots |
| **Data partitioning** | Cách dữ liệu được phân theo khóa/ngày/đường dẫn vật lý | `business_date=2027-04-12` |
| **Concurrency** | Số công việc/truy vấn/kết nối đang diễn ra cùng lúc | 4 JDBC connections; 6 DAG runs |
| **Throughput** | Lượng dữ liệu hoàn tất trên đơn vị thời gian | MiB/s, rows/s, events/s |
| **Latency** | Thời gian từ một mốc đầu đến mốc cuối được định nghĩa | Query latency, batch completion, freshness lag |
| **Task overhead** | Chi phí cố định để lập lịch, khởi tạo, kết nối, commit | 0,1 giây/task (ví dụ) |
| **Backpressure** | Giảm/điều tiết tốc độ tiếp nhận khi downstream xử lý không kịp | Rate limit, max offsets, queue backlog |
| **Skew** | Phân phối dữ liệu/tải không đều giữa các task hoặc khóa | Một partition lớn hơn nhiều partition khác |

**Batch logic** và **partition vật lý** không nhất thiết giống nhau. Một batch theo ngày có thể được Spark xử lý bởi hàng trăm task. Ngược lại, một task có thể đọc nhiều file nhỏ. Một partition vật lý `dt=2027-04-12` trong lakehouse không tự động có nghĩa toàn bộ dữ liệu ngày đó chỉ chạy trên một Spark task.

Khi nói “batch 256 MiB”, cần chỉ rõ **256 MiB dữ liệu ở giai đoạn nào**: dữ liệu nén trên storage, byte sau giải nén, dữ liệu truyền mạng hay dữ liệu giữ trong bộ nhớ. Hai cách tính có thể cho kết quả rất khác nhau.

## 3. Xác định mục tiêu trước khi tối ưu

Tối ưu hóa chỉ có ý nghĩa khi biết **mục tiêu và giới hạn** của data product.

| Mục tiêu | Câu hỏi cần hỏi | Ví dụ giả định |
| --- | --- | --- |
| Hoàn tất batch đúng hạn | Toàn bộ dữ liệu phải sẵn sàng trước giờ nào? | Bảng fact sẵn sàng trước 07:00 UTC |
| Freshness streaming | Chấp nhận dữ liệu chậm tối đa bao lâu? | P95 end-to-end lag dưới 60 giây |
| Throughput | Cần xử lý bao nhiêu dữ liệu trong cửa sổ? | 240 GiB trong 20 phút |
| Đúng dữ liệu | Các bất biến có giữ nguyên khi tăng song song? | Unique `order_id`, tổng tiền khớp nguồn |
| Ổn định | Có bao nhiêu retry/spill/OOM chấp nhận được? | Không có OOM trong benchmark đã xác định |
| Tài nguyên nguồn | Có được dùng bao nhiêu connection/RPS? | Tối đa 4 JDBC query đồng thời |
| Tài nguyên sink | Sink có giới hạn commit/write concurrent không? | Tối đa 8 writer theo policy nội bộ |
| Ngân sách | Chi phí tối đa cho một bản chạy/đơn vị dữ liệu là bao nhiêu? | Dưới 0,80 USD/lần chạy trong mô hình học tập |
| Ảnh hưởng hệ khác | Pipeline có làm chậm OLTP, dashboard hoặc job khác? | DB nguồn vẫn đáp ứng p95 latency cho ứng dụng |

Các ngưỡng trong bảng **chỉ để minh họa**, không phải tiêu chuẩn của toàn ngành. Phải thống nhất cách đo: thời gian batch có gồm cấp phát cluster/khởi động job không, throughput tính byte nén hay chưa nén, latency streaming đo từ event time hay thời điểm nhận được event.

Trong production, **tính đúng dữ liệu và an toàn** là điều kiện bắt buộc. Nếu một cấu hình nhanh hơn 30% nhưng ghi trùng đơn hàng, không thể xem đó là kết quả tối ưu tốt hơn.

## 4. Những biến điều chỉnh và những ràng buộc cố định

Một pipeline gồm nhiều tầng, mỗi tầng có cơ chế điều khiển khác nhau.

| Tầng | Núm điều chỉnh thường gặp | Ràng buộc cần bảo vệ |
| --- | --- | --- |
| API ingestion | `page_size`, số request đồng thời, backoff | RPS/quota, kích cỡ response, token, độ ổn định pagination |
| JDBC ingestion | `fetchsize`, số partition/connection, predicate | Tải DB nguồn, khóa, index, mức cô lập đọc |
| Spark read | Input split size, số partition và định dạng | Schema, locality, chi phí đọc/giải nén |
| Spark shuffle/join | Shuffle partitions, AQE, broadcast, skew handling | Bộ nhớ, độ cân bằng và semantics join |
| Spark write | Số writer, cỡ file, compression, compaction | Atomicity, idempotency, giới hạn commit |
| Streaming | Trigger interval, giới hạn data/trigger, consumer parallelism | Source retention, checkpoint, watermark, lag |
| dbt/warehouse | Số model chạy đồng thời, warehouse size, concurrency | Giới hạn credit/resource, locks, downstream dependencies |
| Orchestrator | Parallel DAG/task runs, pools, worker slots | Tổng tải lên source/sink, lịch SLA và retry |
| Hạ tầng | Worker/executor count, cores, memory, autoscaling | Quota, warm-up, timeout, chi phí |

**Không sửa business logic để “lấy benchmark đẹp”.** Giảm kiểm tra chất lượng, bỏ điều kiện join, lọc bớt dữ liệu thật hoặc tắt dedup có thể khiến job nhanh hơn nhưng kết quả không còn tương đương. Benchmark phải chạy cùng tập dữ liệu và cùng contract hoặc chỉ rõ khác biệt đã được chấp nhận.

## 5. Mô hình sơ bộ về batch size và task parallelism

Giả sử tổng dữ liệu cần đọc là `D` MiB, kích thước mục tiêu mỗi input partition là `B` MiB, số slot có thể chạy task đồng thời là `S`.

Số partition sơ bộ:

\[
P \approx \left\lceil \frac{D}{B} \right\rceil
\]

Nếu task có thời gian và dữ liệu cân bằng, số **lượt (wave)** tối thiểu của stage là:

\[
W \approx \left\lceil \frac{P}{S} \right\rceil
\]

Đây chỉ là mô hình gần đúng: Spark có thể gộp/tách split theo định dạng, giới hạn file, row group, Adaptive Query Execution (AQE), dynamic allocation, locality và logic transformation. Một query cũng thường có **nhiều stage**, không có một giá trị `P` chung cho toàn bộ pipeline.

Nếu chi phí cố định mỗi task là `t_o` giây, phần overhead theo mô hình wave đồng đều có thể xấp xỉ:

\[
T_{\mathrm{overhead}} \approx W \times t_o
\]

Thời gian batch thực tế còn gồm khởi động, đọc, truyền mạng, CPU, shuffle, spill, commit, kiểm thử và những task chậm nhất. Do đó **không suy ra runtime chỉ từ số partition**.

### Tính ví dụ với 240 GiB

Giả định `D = 240 GiB = 245.760 MiB`, cluster có `S = 16` task slots, `t_o = 0,12` giây/task, phân phối đều. So sánh:

| Mục tiêu input partition | Partition ước tính `P` | Waves `W` | Overhead theo mô hình |
| --- | ---: | ---: | ---: |
| 64 MiB | 3.840 | 240 | 28,8 giây |
| 256 MiB | 960 | 60 | 7,2 giây |
| 1.024 MiB | 240 | 15 | 1,8 giây |

Bảng chỉ so **một thành phần overhead**, không dự đoán 1.024 MiB nhanh nhất. Partition lớn có thể làm tăng memory pressure, spill, thời gian straggler và thời gian retry một task lỗi. Partition quá nhỏ tăng chi phí scheduling và làm phình số file/commit.

**Quan trọng:** kích thước input nén không tương ứng với lượng RAM task cần. Một task đọc dữ liệu nén 256 MiB có thể phải xử lý working set lớn hơn, hoặc ngược lại chỉ đọc một số cột nhờ column pruning; với sort/join/aggregation, peak memory tùy thuật toán và cardinality.

## 6. Băng thông hữu hiệu bị giới hạn ở đâu?

Giả sử pipeline có các tốc độ tối đa (đều chuẩn hóa theo cùng loại dữ liệu và điều kiện đo):

- Nguồn đọc: `R_source`.
- Mạng và giải nén/đọc file: `R_io`.
- Biến đổi CPU/shuffle: `R_compute`.
- Sink ghi/commit: `R_sink`.

Thông lượng bền vững đầu cuối thường bị chặn bởi **bước chậm nhất**:

\[
R_{\mathrm{end-to-end}} \lesssim
\min(R_{\mathrm{source}}, R_{\mathrm{io}}, R_{\mathrm{compute}}, R_{\mathrm{sink}})
\]

Đây là một **giới hạn trực giác** cho pipeline ổn định; thực tế có buffering, overlap, tắc nghẽn giữa stage và độ lớn dữ liệu thay đổi sau transform. Không dùng công thức làm phép dự đoán chính xác khi các tốc độ được đo trên byte khác loại.

Ví dụ nguồn JDBC có ngân sách đọc **80 MiB/s**. Với 240 GiB dữ liệu cùng cách đo, giới hạn riêng thời gian đọc là:

\[
T_{\mathrm{read,min}} = 245{,}760 / 80 = 3{,}072\,s
= 51{,}2\,\text{phút}
\]

Nếu nguồn không tăng được throughput, nâng từ 16 lên 64 Spark slots **không thể** làm toàn bộ job hoàn tất trong 20 phút chỉ nhờ tăng song song. Cần thay kiến trúc: CDC, incremental read, replica đọc, object-storage export hoặc điều chỉnh cửa sổ xử lý sau khi được phép.

### Dấu hiệu xác định bottleneck

| Dấu hiệu quan sát | Khả năng | Việc kiểm tra tiếp |
| --- | --- | --- |
| CPU executor thấp, task đợi I/O | Nguồn/đích/mạng giới hạn | Source QPS, storage throughput, network, connector metrics |
| CPU cao đều, không spill | Compute bound | Tổng CPU time, hiệu năng expression, codegen, số slot |
| Shuffle read/write cao, task dài | Join/aggregation/shuffle nặng | Plan, partition sizes, spill, skew, broadcast khả dụng |
| Một vài task chậm hơn rất nhiều | Data skew/straggler | Phân phối key, kích thước partition, skew metrics |
| Nhiều file nhỏ, commit chậm | Writer/file layout | File count/size, commit latency, compaction |
| JDBC DB tăng lock/CPU khi thêm partition | Nguồn bị quá tải | Concurrent sessions, query plan, index, isolation |
| Job chạy nhanh nhưng freshness trễ | Orchestration/scheduling hoặc upstream | Queue time, cluster startup, source event lag |
| Tăng executor nhưng runtime gần như không đổi | Parallelism không hữu hiệu | Số active task thực tế, giới hạn sink/source, critical path |

Luôn kiểm tra **critical path** và stage/task timeline thay vì chỉ xem tổng số core được cấp.

## 7. Chọn batch size từ chi phí cố định và dữ liệu thực

Trong API ingestion hoặc database bulk insert, mỗi request/batch thường có chi phí cố định: handshake, authentication, round trip, parsing và commit. Với tổng số bản ghi `N`, kích thước `b` bản ghi/batch:

\[
K = \left\lceil\frac{N}{b}\right\rceil
\]

Trong mô hình đơn giản, tổng thời gian một luồng tuần tự gồm:

\[
T(b) \approx K \times t_{\mathrm{fixed}} + N \times t_{\mathrm{record}}
\]

Kích thước batch lớn giúp giảm số lượt overhead, nhưng công thức trên **chưa tính** memory, server processing, retry, giới hạn payload và tail latency; vì vậy không thể cứ tăng `b` đến vô hạn.

### Ví dụ API với 1 triệu bản ghi

Giả định phí xử lý cố định `t_fixed = 0,20` giây/request, một request có thể xử lý toàn bộ batch mà không bị chặn và thời gian xử lý theo bản ghi là như nhau:

| Batch size `b` | Request `K` | Tổng overhead cố định |
| --- | ---: | ---: |
| 500 bản ghi | 2.000 | 400 giây |
| 5.000 bản ghi | 200 | 40 giây |
| 20.000 bản ghi | 50 | 10 giây |
| 100.000 bản ghi | 10 | 2 giây |

Ở ngoài đời, 100.000 bản ghi/request có thể vượt giới hạn MB, timeout hoặc bộ nhớ server; một request lỗi phải được retry nguyên khối nếu không có checkpoint theo trang. Vì vậy **20.000** đôi khi là lựa chọn thực dụng hơn, dù overhead cố định lớn hơn 100.000. Kết luận chỉ được đưa ra sau khi đo payload, p95 latency, tỷ lệ lỗi và quota của endpoint.

### Những điểm cần đo với từng batch

- **Records và bytes** thực tế, kể cả phân phối p95/p99, không chỉ trung bình.
- **Peak memory** ở client/server và yêu cầu giải nén/deserialization.
- **Thời gian thực thi** p50/p95/p99 của request/task.
- **Tỷ lệ timeout/429/5xx**, retry budget và chi phí xử lý lại batch lớn.
- **Số lần commit/transaction** và độ dài khóa/lock ở database.
- **Lag/freshness**: đợi đủ một batch lớn có thể làm dữ liệu mới bị giữ lâu hơn.
- **Độ ổn định schema và chất lượng**: khi có record sai, có cô lập được record đó không?

Không nên đánh giá chỉ theo throughput cực đại: một batch dài 30 phút có thể hiệu quả về chi phí nhưng không đạt freshness 5 phút.

## 8. Chọn mức song song theo giới hạn nguồn, engine và sink

Có thể bắt đầu bằng số **slot kỹ thuật** từ CPU, sau đó áp thêm các ràng buộc về source/sink:

\[
C_{\mathrm{useful}} \lesssim \min(
C_{\mathrm{task\ slots}},
C_{\mathrm{source}},
C_{\mathrm{sink}},
C_{\mathrm{other\ limits}})
\]

Các giới hạn là số luồng *hữu ích theo workload*, không luôn cùng đơn vị và không thể thay cho thử nghiệm. Với tác vụ CPU-bound, 1 core chạy 1 task tại một thời điểm thường là điểm xuất phát; với I/O có bất đồng bộ hoặc job dùng nhiều thread, quan hệ giữa core và concurrency khác đi.

### Ví dụ nguồn và đích không cân xứng

Giả sử cụm có 32 task slots, database nguồn chỉ cho phép **6 truy vấn đọc lớn** đồng thời trong giờ cao điểm, warehouse sink cho phép 12 lệnh ghi phù hợp tải. Tăng JDBC read partitions lên 32 có thể gây tải DB và khiến chính ứng dụng giao dịch chậm. Khi ấy, có thể:

1. Giới hạn nguồn JDBC ở **tối đa 6 connection đọc** (thậm chí thấp hơn nếu kiểm thử cho thấy cần).
2. Ghi dữ liệu đã lấy vào object storage/staging trung gian với commit bền vững.
3. Dùng nhiều Spark tasks hơn khi biến đổi dữ liệu **sau khi đã tách khỏi DB nguồn**.
4. Giới hạn đồng thời writer ở sink, theo dõi transaction/lock và thời gian commit.
5. Chọn thời điểm chạy phù hợp SLA của OLTP và lịch công việc khác.

Không bắt mọi stage có cùng `parallelism=6`: số truy vấn JDBC cần nhỏ nhưng stage shuffle trong lakehouse có thể cần nhiều task để tận dụng CPU.

### Little's Law và kiểm tra concurrency

Trong hệ ổn định, `L = λ × W`: số yêu cầu đồng thời trung bình `L`, tốc độ hoàn tất `λ` yêu cầu/giây và thời gian trung bình `W` giây/yêu cầu.

Ví dụ muốn hoàn tất **100 request/s**, latency trung bình mỗi request là **0,25 giây** thì cần trung bình khoảng `L = 100 × 0,25 = 25` yêu cầu đang diễn ra. Đây là **ước lượng dưới điều kiện ổn định**, không phải lệnh tự động đặt 25 connection. Nếu API chỉ cho phép 10 concurrency hoặc 50 RPS, mục tiêu 100 request/s là không khả thi với giới hạn hiện hành.

## 9. Spark: input partition, shuffle partition và executor

Spark phân tách công việc thành stage và task. Những tham số khác nhau điều khiển từng phần khác nhau:

| Tham số/cơ chế | Tác động chính | Lưu ý |
| --- | --- | --- |
| `spark.sql.files.maxPartitionBytes` | Gợi ý số byte tối đa cho input partition khi đọc file qua Spark SQL file sources | Không bảo đảm kích thước RAM/task hay đúng số file đầu ra |
| `spark.sql.shuffle.partitions` | Số partition shuffle mặc định của nhiều phép join/aggregation | AQE có thể coalesce hoặc điều chỉnh sau khi chạy |
| `spark.sql.adaptive.enabled` | Bật Adaptive Query Execution khi được engine/version hỗ trợ | Cần xác minh hành vi thực tế và loại query |
| `repartition(n)` | Tạo phân phối mới với shuffle khi cần | Có chi phí shuffle, dùng vô tội vạ làm chậm |
| `coalesce(n)` | Thường giảm partition với chuyển động dữ liệu ít hơn | Có thể tạo partition mất cân bằng và giảm tận dụng slot |
| Executor cores/instances | Giới hạn task slots khả dụng và tài nguyên chạy | Phụ thuộc YARN/Kubernetes/managed service, dynamic allocation |
| Broadcast join | Giảm shuffle với dimension nhỏ phù hợp | Có rủi ro memory, broadcast timeout khi bảng lớn |
| `maxRecordsPerFile` | Giới hạn số bản ghi trên mỗi file đầu ra ở các writer hỗ trợ | Không phải target file size theo MiB |

**AQE** có thể coalesce các shuffle partition nhỏ, split những skewed partitions trong một số loại join, hoặc thay join strategy tùy dữ liệu thống kê. Nó không sửa được mọi skew hay cam kết tự động chọn kích thước tối ưu cho tất cả stage.

### Một luồng chẩn đoán Spark

1. Mở Spark UI hoặc công cụ quan sát tương đương; xác định stage chiếm nhiều thời gian.
2. Đo input bytes/records, số task thực, duration p50/p95/max, shuffle, spill, GC và CPU.
3. Xem physical plan/SQL metrics để biết filter pushdown, partition pruning và join strategy.
4. Đánh giá liệu stage có đủ task để dùng slot và có straggler đáng kể không.
5. Chỉ điều chỉnh tham số **tác động tới stage đó**; chạy lại trên dataset/snapshot so sánh được.
6. Đo cả time-to-completion, cost, chất lượng dữ liệu và ảnh hưởng tới workload khác.

Giảm `spark.sql.shuffle.partitions` có thể giảm số task nhưng làm tăng kích thước mỗi task và memory spill. Tăng executor count có thể làm runtime giảm khi compute-bound nhưng tăng chi phí và gây nghẽn downstream. Cần đo cả hai trước khi chốt.

## 10. Ví dụ Spark với cấu hình riêng cho từng môi trường

Dưới đây là **mã minh họa** cho việc tách **logic nghiệp vụ** khỏi **runtime tuning**. Giả định input có `status`, `gross_amount_vnd` và `discount_vnd` đã chuẩn hóa kiểu Decimal; theo contract của ví dụ, `discount_vnd` null có nghĩa không giảm giá.

```python
from pyspark.sql import functions as F

def transform_orders(source_df):
    # Logic nghiệp vụ không đọc env, không thay theo cấu hình cluster.
    return (
        source_df
        .filter(F.col("status") == F.lit("COMPLETED"))
        .select(
            "order_id",
            "business_date",
            (
                F.col("gross_amount_vnd")
                - F.coalesce(F.col("discount_vnd"), F.lit(0))
            ).cast("decimal(18,2)").alias("net_amount_vnd")
        )
    )

def prepare_for_write(spark, source_df, runtime_config):
    shuffle_count = runtime_config["shuffle_partitions"]
    output_count = runtime_config["output_partitions"]

    assert isinstance(shuffle_count, int) and shuffle_count > 0
    assert isinstance(output_count, int) and output_count > 0

    spark.conf.set("spark.sql.shuffle.partitions", str(shuffle_count))
    result = transform_orders(source_df)

    # Chỉ dùng khi benchmark cho thấy cần phân phối lại trước khi ghi.
    balanced = result.repartition(output_count)
    return balanced

# Lớp ghi đích riêng chịu trách nhiệm transaction/idempotency/quality.
```

Cấu hình ví dụ (**schema nội bộ minh họa**):

```yaml
environment: staging
runtime:
  shuffle_partitions: 96
  output_partitions: 32
  input_partition_target_mib: 256
  source_max_connections: 4
  max_concurrent_jobs: 2
  target_output_file_mib: 256
```

Lưu ý:

- `input_partition_target_mib` và `target_output_file_mib` không tự động được Spark thực thi chỉ nhờ xuất hiện trong YAML; lớp đọc/writer phải ánh xạ sang API/cơ chế phù hợp.
- `repartition(output_count)` có thể tạo shuffle tốn kém, và khi dữ liệu ghi partition theo ngày, nó vẫn có thể tạo nhiều file trong mỗi partition vật lý. Chỉ dùng khi kết quả đo chứng minh lợi ích.
- Không giả định `output_partitions=32` tạo đúng 32 file; số file còn phụ thuộc partitionBy, số output partitions có dữ liệu, writer và xử lý commit.
- Không nên dùng `assert` làm validator production duy nhất; Python có thể tắt assertions và kiểu `bool` là subclass của `int`. Cần kiểm tra schema/giới hạn số bằng cơ chế riêng trước khi chạy.
- Công thức dùng `decimal(18,2)` chỉ có ý nghĩa nếu input đã được chuẩn hóa chính xác; cast cuối không tự bảo đảm business invariant, overflow hoặc làm tròn phù hợp.
- Với retry và backfill, writer phải dùng thao tác idempotent/transaction phù hợp. `mode("append")` không an toàn khi chạy lại cùng partition nếu không có dedup ở tầng khác.

### Tách tuning khỏi logic

Giữ cùng hàm `transform_orders` ở dev/staging/prod, nhưng runtime có thể khác cấu hình resource. Khi tăng `shuffle_partitions` production, phải ghi config revision, đo lại cost, dữ liệu sau transform và smoke test. Không được để tham số `environment` làm đổi bộ lọc `COMPLETED` hay công thức số tiền.

## 11. Đọc JDBC: số partition không được vượt giới hạn database

Đối với Spark JDBC, những tham số như `partitionColumn`, `lowerBound`, `upperBound`, `numPartitions`, `fetchsize` có thể ảnh hưởng cách engine chia truy vấn, số connection và số lần giao tiếp database. Cần kiểm tra adapter và phiên bản Spark cụ thể.

```python
# Ví dụ minh họa khi order_id_num là khóa số có phân phối phù hợp.
orders = (
    spark.read.format("jdbc")
    .option("url", jdbc_url)
    .option("dbtable", "public.orders")
    .option("partitionColumn", "order_id_num")
    .option("lowerBound", 1)
    .option("upperBound", 1000001)
    .option("numPartitions", 4)
    .option("fetchsize", 5000)
    .load()
)
```

Đoạn code không tự thiết lập quyền hoặc cách lấy secret. Trong Spark JDBC, `lowerBound`/`upperBound` ở cơ chế partitioning được dùng để xác định **stride phân chia**; không được dùng chúng để giả định dữ liệu ngoài khoảng đã bị filter khỏi kết quả. Muốn giới hạn dữ liệu nghiệp vụ, phải dùng predicate/query được thiết kế rõ ràng, đồng thời hiểu cách Spark phân phối truy vấn.

Những điều cần kiểm tra:

- Cột chia có phân phối đều không; nếu dùng `customer_id` có vài nhóm lớn, một task có thể kéo dài.
- Có index và query plan phù hợp không; số request đồng thời có gây full scan nhiều lần không.
- Tính nhất quán của snapshot: các partition đọc ở những thời điểm khác nhau có thể thấy cập nhật khác nhau, tùy isolation/DB và connector.
- DB có giới hạn phiên kết nối, CPU, I/O hoặc thời gian đọc để bảo vệ ứng dụng giao dịch không.
- `fetchsize` chỉ kiểm soát cách client lấy hàng theo batch ở JDBC khi driver hỗ trợ; **không** tương đương số dòng trong Spark partition.
- Khi cần incremental extraction, dùng mốc CDC/LSN hoặc cursor được quản lý; không suy ra dữ liệu mới chỉ từ tăng `numPartitions`.

Với database nguồn nhạy tải, có thể chọn **3–4 phân vùng đọc**, sau đó tăng partition khi dữ liệu đã ở staging/lakehouse để tính toán. Đó là thiết kế tách tải nguồn khỏi tải compute.

## 12. API và object storage ingestion

### API ingestion

Một crawler gọi API phân trang cần đồng thời tối ưu page size, concurrency và retry:

- **Page size nhỏ:** nhiều request, overhead lớn, dễ checkpoint chi tiết.
- **Page size lớn:** ít request nhưng payload lớn, dễ timeout/OOM và retry tốn kém.
- **Concurrency cao:** tăng tốc cho API chịu tải được, nhưng có thể chạm quota/429 và làm nhiều request lặp.
- **Concurrency thấp:** ít áp lực lên nguồn nhưng có thể không đạt SLA.

Nếu API có `429` và `Retry-After`, phải điều chỉnh theo phản hồi đó và limiter chung. Một job có 20 worker, mỗi worker tự cho phép 10 RPS, có thể vô tình đẩy **200 RPS** lên endpoint dù quota toàn tài khoản chỉ 50 RPS.

Đừng tăng page size đến mức mất tính xác định của pagination. Với API mà dữ liệu thay đổi liên tục, offset pagination có thể bỏ sót/trùng khi bản ghi được chèn/xóa giữa các trang. Ưu tiên cursor/snapshot semantics được API hỗ trợ, giữ checkpoint của cursor và thiết kế sink idempotent.

### Object storage

Số lượng file và kiểu file ảnh hưởng chi phí metadata/listing, request, thời gian mở file, khả năng split và hiệu quả column pruning. Đọc 1.000 file rất nhỏ có thể tốn overhead lớn hơn đọc số lượng file hợp lý có cùng tổng byte. Tuy nhiên, hợp nhất toàn bộ thành một file khổng lồ làm mất khả năng song song và giảm phạm vi retry.

Với Parquet/ORC, kiểm tra row group, nén và statistics/predicate pushdown; đừng xem kích thước file nén là lượng RAM cố định. Với dữ liệu JSON/CSV, split behavior và CPU parse khác với columnar storage.

## 13. Ghi lakehouse: kích thước file và số writer

Các hệ thống lakehouse thường lưu dữ liệu bằng file dạng Parquet/ORC cùng metadata giao dịch/table format. Có ba lượng cần phân biệt:

1. **Số Spark task ghi đồng thời** và các output partitions.
2. **Số file vật lý** sinh ra sau một lần job.
3. **Kích thước file đã ghi**, sau nén, partition vật lý và các luật writer.

Một mục tiêu file size ban đầu đôi khi được chọn ở vùng **128–512 MiB**, nhưng đây là **khoảng thử nghiệm**, không phải quy tắc bắt buộc cho mọi format/engine. Nếu query chủ yếu lọc ngày với dữ liệu rất ít, file nhỏ hơn có thể hợp lý; nếu workload lớn và scan tuần tự, file lớn hơn có thể giảm overhead. Luôn xem hướng dẫn và hành vi thực của table format/engine đang dùng.

### Trade-off theo kích thước file

| Lựa chọn | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Rất nhiều file nhỏ | Ghi từng mảnh nhanh, ingest linh hoạt | Metadata/listing overhead, planning chậm, chi phí request |
| File kích thước trung bình | Cân bằng parallel scan và chi phí metadata | Cần kiểm soát writer/compaction |
| Vài file rất lớn | Giảm số object/commit | Có thể mất song song, tăng thời gian scan và retry |
| Compaction định kỳ | Giảm small files sau ingestion | Tốn compute/I/O, cần tránh tranh chấp transaction |
| Partition quá chi tiết | Pruning tốt khi filter đúng khóa | Quá nhiều partition nhỏ, overhead metadata lớn |

**PartitionBy theo ngày** không quyết định chính xác file size. Một ngày chỉ có 1.000 dòng không cần ép thành file 256 MiB; một ngày có 500 GiB cần nhiều file để query song song. Chọn physical partition theo truy vấn phổ biến, cardinality, retention và governance, rồi chọn số file trong từng partition theo dữ liệu thật.

### Compaction và tối ưu layout

Compaction nên được thiết kế như tác vụ vận hành có chi phí, theo dõi file count/size, query time và lợi ích sau tối ưu. Với format có transaction log và snapshot, cần hiểu tác động đến time travel, retention và concurrent writes. **Không** xóa file cũ thủ công chỉ vì đã compact nếu table format vẫn cần chúng cho snapshot/rollback.

## 14. Shuffle, skew, join và memory

Kích thước partition lý tưởng phụ thuộc phép toán. Với map/filter đơn giản, các task tương đối độc lập. Với `join`, `groupBy` hoặc `distinct`, dữ liệu cần trao đổi giữa executor; lúc đó **shuffle** và phân phối key thường quyết định hiệu năng.

Ví dụ bảng giao dịch có 100 triệu dòng nhưng **40% số dòng nằm trong một customer_id**. Nếu hash partition theo `customer_id`, một partition có thể nhận khối dữ liệu rất lớn và trở thành straggler, dù các partition khác xử lý xong. Tăng partition từ 200 lên 400 không nhất thiết xử lý được **một key quá lớn**.

Các hướng giải quyết:

- Xác định skew qua metrics max/p95 task duration, shuffle read size và histogram key.
- Đánh giá join strategy, broadcast dimension nhỏ khi thực sự vừa bộ nhớ, filter/column pruning trước shuffle.
- Dùng AQE skew join mitigation khi query/engine hỗ trợ và đo hiệu quả.
- Với phép toán phù hợp, có thể dùng salting hoặc pre-aggregation có kiểm chứng **tính đúng**; không áp dụng salting mù quáng cho mọi join/groupBy.
- Điều chỉnh partition size và executor memory theo **working set thực**, không theo byte file nén.
- Kiểm tra spill-to-disk, GC, OOM và tỷ lệ retry khi tăng kích thước batch.

### Memory và spill

Một input split 256 MiB dữ liệu Parquet nén có thể giải nén thành nhiều cột lớn, tạo hash table khi join hoặc phải giữ state aggregation. Nếu peak memory của task vượt khả năng thực tế, engine có thể spill ra disk hoặc OOM. Ngược lại, một scan chỉ lấy hai cột với filter pushdown có thể xử lý hiệu quả mà không nạp toàn bộ file.

Đừng tính “RAM/task = file size × 2” như hằng số. Đo peak memory, memory spill, disk spill và GC trong workload đại diện. Khi một vài task quá lớn, giải pháp có thể là **chia dữ liệu tốt hơn**, thay join strategy hoặc xử lý skew, không chỉ tăng RAM.

## 15. Streaming: kích thước micro-batch và backpressure

Streaming cần cân bằng **tốc độ đến** và **tốc độ xử lý ổn định**. Gọi:

- `λ`: tốc độ sự kiện đến trung bình, events/s.
- `μ`: tốc độ xử lý bền vững của toàn pipeline, events/s.
- `Δ`: khoảng trigger dự kiến, giây.
- `L`: backlog đang chờ, events.

Điều kiện cần để backlog không tăng dài hạn là `μ > λ` trong điều kiện tải ổn định và có dư địa cho đỉnh tải/lỗi. Nếu `λ > μ` kéo dài, backlog tăng xấp xỉ:

\[
\Delta L \approx (\lambda - \mu)\times \Delta t
\]

Công thức là ước lượng khi nguồn và sink có tốc độ tương đối ổn định; còn có ảnh hưởng từ micro-batch scheduling, watermark, event-time lag và các giai đoạn nghẽn.

### Ví dụ Kafka/Spark

Giả định nguồn đến **30.000 events/s**, pipeline đã được đo có thể xử lý **40.000 events/s**, trigger dự kiến mỗi **30 giây**.

- Trong 30 giây, nguồn sinh khoảng **900.000 events**.
- Nếu tốc độ xử lý duy trì 40.000 events/s và không có overhead lớn, xử lý số event này tốn khoảng **22,5 giây**.
- Về mặt throughput, pipeline có khả năng bắt kịp khi tải ổn định; vẫn phải đo processingTime/latency thực tế và lag theo offset.

Nếu đột ngột tăng lên **50.000 events/s** trong 10 phút, còn capacity 40.000:

\[
\Delta L = (50{,}000 - 40{,}000)\times 600
= 6{,}000{,}000\ \text{events}
\]

Backlog tăng **6 triệu events**, tương đương **600.000 events/phút** nếu tốc độ giữ nguyên trong khoảng đó. Sau khi nguồn trở lại 30.000 events/s, dư năng lực lý tưởng 10.000 events/s cần tối thiểu khoảng **600 giây (10 phút)** để xả riêng backlog này, chưa tính overhead và tải mới biến động.

Đây là bài toán **khả năng hấp thụ đỉnh tải**, không thể giải chỉ bằng rút ngắn trigger interval. Rút ngắn trigger có thể tăng overhead/commit; kéo dài trigger có thể tăng latency và kích thước state/batch.

### Các tham số cần phân biệt

| Tham số/cơ chế | Kiểm soát | Lưu ý |
| --- | --- | --- |
| Trigger interval | Nhịp engine xét và xử lý dữ liệu mới | Không đảm bảo mỗi batch hoàn tất đúng trong khoảng |
| `maxOffsetsPerTrigger` (Spark Kafka source khi hỗ trợ) | Giới hạn tổng offset đọc trên mỗi trigger | Cần đo lag; giới hạn quá thấp sẽ tạo backlog |
| Kafka topic partitions | Khả năng phân phối đọc từ source | Không phải số task duy nhất của toàn Spark pipeline |
| Spark task slots | Khả năng xử lý nhiều task trong stage | Không tự tăng throughput khi sink nghẽn |
| Watermark | Quản lý event-time state/late data của một số phép toán | Không phải công tắc tự động xử lý backpressure |
| Checkpoint | Tiến độ và state để phục hồi | Không xóa để “tăng tốc”, phải giữ tương thích |
| Autoscaling | Thay tài nguyên khi tải đổi | Có trễ khởi động và giới hạn min/max |

Tối ưu stream phải đo **end-to-end freshness**, consumer lag, micro-batch processing time, commit latency, state size, DLQ, late events và chi phí nền của cluster chạy liên tục. Với stateful operations, tăng parallelism có thể cần migration state/checkpoint, phải kiểm tra tính tương thích.

## 16. dbt và warehouse: số thread khác kích thước batch

Trong dbt, tham số `threads` điều khiển mức độ song song thực thi những model/test độc lập trong DAG theo điều kiện adapter; nó **không** quyết định số Spark partition hoặc số file output.

Nếu DAG có 100 model nhưng một chuỗi phụ thuộc dài 10 model, tăng threads từ 8 lên 32 chưa chắc giảm nhiều critical path. Ngược lại, quá nhiều model chạy đồng thời có thể cạnh tranh warehouse slots, memory, locks và hạn mức credit.

### Chẩn đoán theo DAG

1. Xem model nào nằm trên critical path trước khi tăng `threads`.
2. Đo compile/planning, query execution, queueing, spill và concurrency ở warehouse.
3. Xác định model incremental có chỉ đọc partition cần thiết không, filter/pruning có hiệu quả không.
4. Đo thời gian test/commit và overhead tạo nhiều bảng tạm.
5. Thử `threads` ở vài mức, giữ cùng dữ liệu, model selection và warehouse size.
6. Kiểm tra p95 query latency của consumer production để không tối ưu pipeline bằng cách làm chậm dashboard.

**Một query warehouse lớn** cũng có internal parallelism riêng do engine quản lý. Tăng `threads` của dbt tạo nhiều query đồng thời; không nhất thiết làm **một query đơn lẻ** chạy nhanh hơn.

### Vấn đề nhỏ nhưng đắt

Một model dbt incremental thiếu predicate đúng sẽ scan toàn bộ fact hàng TB mỗi giờ. Giảm dữ liệu scan bằng incremental window, partition pruning và correct source filtering có thể tiết kiệm hơn nhiều so với tăng warehouse size. Nhưng window phải đủ bắt dữ liệu đến muộn và đúng contract; không “tiết kiệm” bằng cách bỏ các bản ghi cần thiết.

## 17. Orchestrator: số job song song cũng cần giới hạn

Một DAG Airflow có thể dùng pools, task concurrency, số active runs và tài nguyên worker để giới hạn lượng công việc đồng thời. Những tên cấu hình/khả năng cụ thể thay đổi theo phiên bản orchestration; thiết kế nên dựa trên **ngân sách tài nguyên chung**.

Ví dụ ba DAG cùng đọc từ một PostgreSQL nguồn:

| DAG | Số connection đọc cực đại mỗi run | Số run đồng thời đề xuất | Tải tối đa có thể tạo |
| --- | ---: | ---: | ---: |
| `ingest_orders` | 3 | 1 | 3 connections |
| `ingest_customers` | 2 | 1 | 2 connections |
| `backfill_orders` | 3 | 1 | 3 connections |

Nếu tất cả cùng chạy, nguồn có thể nhận **8 connection đọc lớn**. Nếu DBA chỉ cho phép **6**, phải dùng pool/hạn mức tổng hoặc sắp lịch/backfill để bảo đảm không vượt mức. Đặt `numPartitions=3` riêng cho mỗi DAG **không** bảo vệ được tổng concurrency giữa các job.

Cần tính retry: nếu tác vụ cũ chưa thật sự giải phóng connection khi retry/timeout, số connection thực tế có thể tạm cao hơn dự kiến. Giám sát active connection ở nguồn, không chỉ đọc khai báo trên scheduler.

### Backfill và lịch production

Backfill có thể chạy nhiều partition song song, nhưng không nên chiếm tài nguyên khiến ingestion hằng ngày trễ SLO. Một chính sách phù hợp:

- Xác định tổng số partition và dung lượng theo ngày.
- Tính số backfill worker tối đa từ phần tài nguyên dư.
- Dùng checkpoint theo partition và writer idempotent.
- Giữ ưu tiên cho job cập nhật dữ liệu mới.
- Giảm concurrency khi p95 latency của nguồn/sink hoặc backlog vượt ngưỡng.
- Đánh giá chi phí, thời gian hoàn tất và chất lượng sau từng đợt.

## 18. Chi phí không chỉ là thời gian CPU

Một mô hình chi phí sơ bộ:

\[
C_{\mathrm{total}} =
C_{\mathrm{compute}} +
C_{\mathrm{storage}} +
C_{\mathrm{requests}} +
C_{\mathrm{network}} +
C_{\mathrm{other}}
\]

Trong đó `compute` có thể tính theo worker-time hoặc credit/slot tùy dịch vụ; `storage` gồm file và metadata/snapshot; `requests` gồm API, object-storage, catalog; `network` có thể bao gồm egress; `other` có startup, idle time, monitoring và chi phí vận hành.

Một công thức đơn giản cho compute tính theo giờ:

\[
C_{\mathrm{compute}} =
N_{\mathrm{workers}}\times
T_{\mathrm{billed\ (hours)}}\times
P_{\mathrm{worker/hour}}
\]

Dùng **thời gian được tính phí**, có thể gồm thời gian khởi động/làm nguội/nhàn rỗi, không chỉ thời gian stage Spark. Với autoscaling, cần cộng theo từng khoảng số worker thực tế, không nhân một số worker cố định.

### Ví dụ benchmark giả định

Một **kịch bản độc lập** với ví dụ JDBC giới hạn 80 MiB/s ở phần 6: pipeline đọc 240 GiB **từ object storage đủ băng thông**, dùng 4 worker, mỗi worker có giá tính toán giả định 0,60 USD/giờ. Ba lần thử dùng cùng dữ liệu, logic, worker và điều kiện kiểm soát:

| Input partition target | Thời gian chạy | Throughput dữ liệu đọc ước tính | Compute cost/lần |
| --- | ---: | ---: | ---: |
| 64 MiB | 20 phút | 204,8 MiB/s | 0,80 USD |
| 256 MiB | 13 phút | 315,1 MiB/s | 0,52 USD |
| 1.024 MiB | 19 phút | 215,6 MiB/s | 0,76 USD |

Cách tính cho 256 MiB:

\[
C = 4\times (13/60)\times 0.60=0.52\,\text{USD}
\]

Trong **kịch bản giả định** này, 256 MiB vừa nhanh hơn vừa rẻ hơn. Nếu chạy một lần/ngày trong 30 ngày, compute cost ước tính **15,60 USD** thay vì **24,00 USD** ở cấu hình 64 MiB, chưa tính các khoản khác.

Những kết quả benchmark trên là **số liệu minh họa**, không phải giá/cấu hình tiêu chuẩn của Spark, cloud hay lakehouse. Trong thực tế phải đo lặp nhiều lần, bao gồm thời gian tính phí, startup, cache, contention và chi phí commit/compaction.

### Tối ưu tổng chi phí, không chỉ rút ngắn runtime

Một cấu hình 8 worker có thể chạy nhanh hơn 4 worker nhưng có tổng worker-hours tương đương hoặc cao hơn. Ví dụ 4 worker chạy 30 phút và 8 worker chạy 18 phút, cùng giá/worker-hour:

- 4 worker × 0,5 giờ = **2 worker-hours**.
- 8 worker × 0,3 giờ = **2,4 worker-hours**.

Cấu hình 8 worker nhanh hơn nhưng dùng **20% worker-hours** nhiều hơn. Có thể vẫn đáng chọn nếu SLO yêu cầu hoặc giúp tránh phạt/lỗi freshness, nhưng phải nêu rõ quyết định.

## 19. Thiết kế thử nghiệm tuning có thể tin cậy

Một thử nghiệm có giá trị cần điều khiển được biến số, đo kết quả và chứng minh chất lượng dữ liệu không thay đổi.

### Quy trình thí nghiệm

1. **Chọn workload đại diện:** batch ngày, backfill lớn, giờ cao điểm, dữ liệu có skew hoặc streaming burst. Cần ghi snapshot và thống kê kích thước.
2. **Đo baseline:** runtime, throughput, task count, CPU, memory, spill, shuffle, source latency, sink commit, cost, data quality.
3. **Đặt giả thuyết có thể kiểm tra:** ví dụ “số input split quá lớn khiến scheduling overhead cao; tăng target split từ 64 lên 256 MiB sẽ giảm runtime mà không gây spill”.
4. **Chọn một hoặc nhóm biến có kiểm soát:** partition target, shuffle partitions, `numPartitions`, writer concurrency; lưu version cấu hình.
5. **Chạy nhiều lần trong điều kiện tương đương:** cache warm/cold, input snapshot, phiên bản code, cấu hình hạ tầng, tải đồng thời đều cần ghi nhận.
6. **Đánh giá bottleneck mới:** sau khi tối ưu đọc có thể chuyển nghẽn sang write/commit; cần theo dõi end-to-end.
7. **Kiểm tra dữ liệu và SLA:** số hàng, khóa, aggregate, data contract, latency p95 và lỗi.
8. **Chọn cấu hình dựa trên Pareto frontier:** không có lựa chọn vừa tối ưu runtime vừa tối ưu mọi chi phí/rủi ro thì cân nhắc SLO và ngân sách.
9. **Triển khai dần:** staging rồi canary/production theo chính sách, giám sát drift và rollback.

### Bảng kết quả thí nghiệm nên có

| Trường | Mục đích |
| --- | --- |
| Run ID, commit, config SHA | Tái lập kết quả |
| Environment, cluster/warehouse size | So sánh đúng tài nguyên |
| Input snapshot/offset, input rows/bytes | Chắc chắn dùng cùng workload |
| Batch size, partitions, active task slots | Biết biến thay đổi |
| Runtime tổng, p50/p95 stage/task, queue time | Nhìn critical path và straggler |
| CPU, RAM, spill, GC, network, shuffle | Tìm bottleneck |
| Writer file count/size, commit latency | Đánh giá chi phí sink và small files |
| Source QPS/latency, throttling | Bảo vệ nguồn |
| Monetary cost/worker-hours/credits | Đo mục tiêu kinh tế |
| Contract tests, count, aggregate, duplicates | Bảo vệ tính đúng |
| Freshness và lỗi/rollback | Bảo vệ vận hành |

Đừng kết luận từ **một** lần thử nếu cluster vừa autoscale, cache đã nóng hoặc dữ liệu đầu vào khác nhau đáng kể. Nếu data set quá nhỏ, overhead dominates và có thể cho kết quả ngược với production.

## 20. Tính đúng dữ liệu, retry và tính tái lập khi thay mức song song

Đổi batch size hoặc parallelism có thể làm lộ lỗi tiềm ẩn trong pipeline:

- **Đổi thứ tự:** không giả định thứ tự dòng ổn định sau `repartition`, shuffle hoặc chạy nhiều worker; nếu cần chọn bản ghi mới nhất, dùng ordering key xác định.
- **Duplicate:** retry batch hoặc ghi đồng thời có thể lặp insert; dùng khóa idempotency, MERGE có điều kiện hoặc transactional publish.
- **Lost updates:** hai writer cùng update một khóa cần concurrency control hoặc quy tắc version nguồn.
- **Floating point:** phép cộng số thực song song có thể khác thứ tự và gây sai lệch làm tròn; với tiền tệ dùng Decimal theo contract và quy tắc đối soát.
- **Checkpoint/offset:** thay streaming trigger và concurrency không tự cho phép reset checkpoint; stateful query cần kiểm tra tương thích.
- **Backfill:** thay số parallel partitions không được đổi phạm vi ngày/record cần xử lý.
- **Data quality:** tăng tốc bằng cách tắt test có thể khiến lỗi âm thầm; giữ các invariant không phụ thuộc cấu hình.

Khi một batch lớn lỗi ở 95% tiến độ, khả năng retry toàn bộ phần việc có thể rất tốn chi phí. Chia batch theo **đơn vị commit có thể khôi phục** (partition/time window/offset) làm giảm phạm vi xử lý lại, nhưng mỗi đơn vị cần đủ lớn để tránh overhead không đáng có.

Nếu muốn tăng song song ghi warehouse, cần chứng minh transaction isolation và điều kiện cạnh tranh được xử lý. Một thao tác `MERGE` có unique key không tự nhiên chống được mọi concurrent writer trên mọi engine.

## 21. CI/CD, cấu hình môi trường và guardrails

Các tham số performance là **cấu hình vận hành có phiên bản**. Có thể cho dev/staging/prod khác tài nguyên, nhưng logic xử lý và hợp đồng dữ liệu phải được quản lý nhất quán.

Ví dụ chính sách cấu hình nội bộ:

```yaml
# Schema minh họa, không phải cấu hình có hiệu lực tự động
environment: prod
performance:
  input_partition_target_mib: 256
  shuffle_partitions: 128
  max_source_connections: 4
  max_sink_writers: 8
  max_concurrent_jobs: 2
  streaming_max_events_per_trigger: 900000
safety:
  require_data_quality_tests: true
  block_cross_environment_paths: true
  require_idempotent_writer: true
evidence:
  benchmark_run_ref: "bench-orders-20270412"
  approved_config_revision: "config-commit-example"
```

Muốn YAML có hiệu lực phải có validator/loader và ánh xạ từng key tới Spark, connector, warehouse hoặc orchestrator thực tế. Không nên áp một giá trị `shuffle_partitions` chung cho mọi job nếu đặc tính dữ liệu khác nhau.

### Các gate đề xuất

- **Giới hạn giá trị và kiểu:** partition count số nguyên dương trong phạm vi được duyệt; connection count không vượt ngân sách nguồn.
- **Source/sink quotas:** phối hợp số job đồng thời trên toàn hệ, không chỉ trong một DAG.
- **Environment isolation:** dev/staging không có quyền vô tình đọc/ghi production.
- **Tính đúng và idempotency:** unit, integration, data contract và retry/replay tests bắt buộc.
- **Hiệu năng:** benchmark theo workload đại diện; báo diff runtime, chi phí và SLO.
- **Bảo mật:** không tăng song song bằng cách chia sẻ credential rộng hơn mức cần.
- **Approval:** thay đổi gây ảnh hưởng lớn tới OLTP, streaming state hoặc backfill production cần owner/operator xác nhận.
- **Hậu triển khai:** đo target thật, nguồn, sink, cost, lag, data quality; có ngưỡng rollback.

Một lần tuning làm job nhanh hơn nhưng tăng query latency của hệ giao dịch hoặc làm consumer downstream timeout là **regression cần xử lý**. Đánh giá tổng thể thay vì chỉ runtime của một job.

## 22. Bài thực hành: chọn cấu hình cho job Spark chạy hằng ngày

### Bối cảnh và dữ kiện

Nhóm Data Engineering xử lý **120 GiB dữ liệu nén** mỗi ngày từ object storage vào lakehouse, dùng Spark rồi xây dựng model dbt cho dashboard. Giả định dữ liệu có thể chia tương đối đều, biến đổi và chất lượng không đổi giữa các lần thử; đầu vào của tất cả cấu hình dùng cùng một snapshot.

Hạ tầng:

- 6 worker, mỗi worker có giá tính toán giả định **0,50 USD/giờ**; giả định được tính phí đúng theo runtime benchmark và không có startup/idle cost trong phép tính này.
- Cluster có **12 task slots hữu hiệu** cho stage đang xét.
- SLO job: hoàn tất trong **không quá 18 phút**.
- Data quality: không có duplicate key, cùng tổng doanh thu và số dòng hợp lệ trên mọi cấu hình.
- DB nguồn khác cho job khác có quota tối đa **6 kết nối đọc lớn đồng thời**; đây là một ràng buộc riêng nếu sau này chuyển sang JDBC.
- Sink phải có commit/idempotency thích hợp; không dùng append vô điều kiện khi retry.

Kết quả benchmark giả định đã đo:

| Phương án | Input partition target | Runtime | Spill | Kết quả quality |
| --- | ---: | ---: | --- | --- |
| A | 128 MiB | 24 phút | Không đáng kể | PASS |
| B | 256 MiB | 15 phút | Không đáng kể | PASS |
| C | 512 MiB | 17 phút | Có nhưng chưa gây lỗi | PASS |

**Yêu cầu thực hành:**

1. Với 120 GiB, 12 slots và partition đều, ước tính số task và execution waves cho A, B, C.
2. Tính chi phí compute/lần chạy của từng phương án theo giá giả định.
3. Chọn phương án thỏa SLO và có chi phí compute thấp nhất; giải thích kết quả.
4. Nếu một số partition C bị skew dẫn đến 26 phút trong giờ cao điểm, cần kiểm tra những metric và cấu hình nào trước khi tăng số worker?
5. Nếu chuyển nguồn từ object storage sang PostgreSQL có quota **6 kết nối**, có nên đặt `numPartitions=12` cho JDBC vì cluster có 12 slots không?
6. Một developer đề xuất giảm số dòng bằng cách bỏ filter ghi nhận đơn hoàn tiền để job chạy nhanh hơn. Vì sao đây không còn là benchmark hợp lệ?
7. Nếu sink ghi thành công nhưng retry khiến một ngày có duplicate, đề xuất cơ chế idempotency và kiểm tra chất lượng tối thiểu.
8. Với streaming nguồn 30.000 events/s, engine xử lý 40.000 events/s và tải tăng lên 50.000 events/s trong 10 phút, tính backlog tăng trong 10 phút.
9. Nêu cách vận hành kiểm chứng sau khi triển khai cấu hình mới vào production: runtime, SLO, cost, source/sink, dữ liệu và khả năng rollback.

### Gợi ý tự đối chiếu

Số liệu đầu vào `120 GiB = 122.880 MiB`. Theo mô hình `P = D/B`, `W = P/12` nếu chia hết:

| Phương án | Số task ước tính | Waves ước tính | Runtime | Compute cost |
| --- | ---: | ---: | ---: | ---: |
| A: 128 MiB | 960 | 80 | 24 phút | 1,20 USD |
| B: 256 MiB | 480 | 40 | 15 phút | 0,75 USD |
| C: 512 MiB | 240 | 20 | 17 phút | 0,85 USD |

Ví dụ B: `6 × 0,50 USD/giờ × 15/60 giờ = 0,75 USD`. Phương án A **không đạt SLO 18 phút**. B và C đạt theo kết quả benchmark; **B rẻ hơn và nhanh hơn** trong điều kiện thử, nên là lựa chọn ưu tiên để triển khai có quan sát. Nếu tải giờ cao điểm khác, cần đo lại.

Với C bị kéo dài 26 phút, nên xem task duration max/p95, skew keys, shuffle bytes, spill, GC, số task active, sink commit và source bottleneck. Tăng worker trước khi xử lý partition skew có thể chỉ tăng chi phí.

Với JDBC, 12 slots không làm quota 6 connection biến mất; giới hạn `numPartitions` theo năng lực nguồn đã được xác nhận, có thể thấp hơn 6 khi DB còn phục vụ giao dịch. Sau khi dữ liệu đã ở lakehouse, các stage transform có thể có mức song song lớn hơn.

Trong biến cố streaming, backlog tăng `(50.000 - 40.000) × 600 = 6.000.000 events` theo mô hình tốc độ ổn định. Giảm trigger interval không giải quyết được thiếu capacity dài hạn nếu `μ < λ`.

Mọi tối ưu cần giữ nguyên **semantics và data contract**; bỏ filter, thay grain hoặc bỏ data quality để giảm runtime sẽ làm kết quả không còn so sánh được. Một retry phải không tạo duplicate effect, cần xác nhận write idempotency và kiểm tra số khóa/tổng tiền sau chạy lại.

## 23. Checklist ra quyết định trước khi đổi batch/parallelism

### Đo và hiểu workload

- [ ] Biết lượng dữ liệu theo byte **và** số bản ghi, phân phối p95/p99 và độ skew.
- [ ] Biết source quota, API rate limit, DB connection và sink commit constraints.
- [ ] Có baseline runtime, cost, throughput, p95/p99 latency và quality.
- [ ] Xác định stage/critical path gây chậm thay vì tăng tài nguyên toàn hệ.
- [ ] Phân biệt input split, shuffle partition, output file và logical batch.

### Thử nghiệm và triển khai

- [ ] Chỉ đổi biến cấu hình có mục đích, lưu commit/config revision.
- [ ] Dùng cùng dữ liệu/contract hoặc ghi khác biệt và thử nghiệm có kiểm soát.
- [ ] Thử ít nhất một trường hợp skew, burst load, retry và dữ liệu đến muộn.
- [ ] Kiểm tra OOM, spill, GC, small files, connector throttling, commit latency.
- [ ] Tính worker-hours/credits và các khoản storage/request/network, không chỉ runtime.
- [ ] Xác minh data quality, idempotency, correctness và freshness SLO.
- [ ] Có rollback cấu hình an toàn, bảo toàn checkpoint/state khi streaming.
- [ ] Có approval khi thay đổi nguồn OLTP, IAM hoặc tài nguyên production có tác động.

### Vận hành lâu dài

- [ ] Có biểu đồ input size, task count, runtime, cost/đơn vị dữ liệu và backlog.
- [ ] Theo dõi nguyên nhân thay đổi phân phối dữ liệu, schema, file layout và skew.
- [ ] Tự cảnh báo khi số file nhỏ, retry, lag hoặc chi phí tăng bất thường.
- [ ] Đặt hạn mức tổng cho job concurrency, không chỉ từng task.
- [ ] Xem lại tuning khi dữ liệu tăng, workload query đổi hoặc engine được nâng cấp.
- [ ] Lưu kết quả benchmark đủ để tái hiện và giải thích lựa chọn hiện tại.

## 24. Tổng kết

Không có một kích thước batch hay số task song song tối ưu cho mọi pipeline. Lựa chọn phù hợp phụ thuộc **chi phí cố định của một lô, sự phân phối dữ liệu, giới hạn nguồn và đích, khả năng tính toán, kích thước working set, chất lượng và SLO**.

Trong Data Engineering, hãy đo từng tầng, xác định bottleneck trước khi tuning, dùng mô hình toán đơn giản để lập giả thuyết rồi xác nhận bằng benchmark trên workload đại diện. Spark, dbt, warehouse, lakehouse và streaming có các cơ chế parallelism khác nhau; tăng song song ở một nơi chỉ có ích khi toàn bộ đường xử lý có khả năng tiếp nhận. Khi đưa tuning vào DataOps/CI/CD với cấu hình có phiên bản, kiểm tra dữ liệu, theo dõi chi phí và rollback, đội ngũ mới có thể cải thiện hiệu năng một cách bền vững mà không đánh đổi độ tin cậy.

