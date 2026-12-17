# Sử dụng cache, persist và checkpoint theo vòng đời dữ liệu

## 1. Bắt đầu từ thời gian sống của kết quả trung gian

Một pipeline đọc dữ liệu, chuẩn hóa rồi tạo nhiều báo cáo thường có một phần tính toán chung. Nếu mỗi action thực hiện lại phần chung đó, chi phí đọc/parse/biến đổi có thể lặp lại.

Một pipeline lặp nhiều vòng lại có vấn đề khác: logical plan/lineage tăng dài, làm planning hoặc phục hồi bằng cách tính lại quá đắt. Kết quả trung gian dùng qua nhiều application còn cần một cơ chế lưu và công bố dữ liệu rõ ràng.

Ba nhu cầu đó dẫn đến ba nhóm quyết định:

| Nhu cầu | Cơ chế nên xem xét |
|---|---|
| Dùng lại kết quả tính trong application, có thể tính lại nếu mất | Cache/persist |
| Tạo điểm vật chất hóa để cắt lineage/plan, giảm phụ thuộc upstream | Checkpoint phù hợp |
| Chia sẻ qua lần chạy, cần schema/version/commit/retention nghiệp vụ | Ghi dataset/table được quản lý |

Cache không tự tạo snapshot nguồn, checkpoint không tự xuất bản một bảng, và disk persistence không tự tạo khả năng khởi động lại application từ chỗ dừng.

Bài dùng batch chuẩn hóa tương tác chăm sóc khách hàng để tạo nhiều báo cáo. Dữ liệu và số đo lớn là fixture học tập; code nhỏ cung cấp để tự chạy trong lab. Bài chưa chạy code trên cluster thật và không tuyên bố benchmark đo từ môi trường vận hành.

## 2. DataFrame là mô tả tính toán trước khi được thực thi

### 2.1. Gán biến không có nghĩa dữ liệu đã được tính

```python
normalized = source.selectExpr(...)
team_report = normalized.groupBy("team").count()
channel_report = normalized.groupBy("channel").count()
```

Các tên biến mô tả các DataFrame và quan hệ biến đổi. Chưa có action thì không mặc định normalized đã được đọc/parse đầy đủ.

Khi gọi hai action riêng:

```python
team_report.collect()
channel_report.collect()
```

phần chung có thể được tính lại. Không có bảo đảm reuse giữa hai action chỉ vì chúng tham chiếu cùng tên normalized.

Engine có thể tối ưu/reuse một số công việc trong phạm vi phù hợp, nhưng đó không thay thế một quyết định persistence có bằng chứng. Kiểm tra plan và runtime của action cụ thể.

### 2.2. Transformation, registration và materialization khác nhau

```python
shared = normalized.persist()
```

Lời gọi đăng ký persistence/storage level. Nó không đồng nghĩa mọi partition đã được tính và lưu ngay tại dòng lệnh đó.

Có thể hình dung:

```text
mô tả DataFrame
    → đăng ký persist
        → action chạm dữ liệu
            → các partition được tính và lưu theo điều kiện tài nguyên
                → action sau có thể dùng lại block còn sẵn
```

Một action giới hạn như take/show có thể chỉ cần một phần dữ liệu, nên không phải cách chứng minh toàn bộ cache đã được materialize.

### 2.3. Cache không chứa mọi thứ nằm sau nó

```text
source → parse/filter/project → shared persisted
                               ├→ groupBy team → report A
                               └→ groupBy channel → report B
```

Cache tại shared dùng lại phần trước điểm đó. Nó không tự lưu kết quả hai aggregate, shuffle của chúng hoặc output sink.

Nếu report A phải tính/ghi lại nhiều lần, có thể xem xét một điểm persistence khác cho A. Nhưng cache cả shared, A và B đồng thời làm tổng footprint tăng. Chọn theo lần dùng và vòng đời thực.

## 3. Cache và persist: cùng họ cơ chế, khác mức diễn đạt

### 3.1. cache dùng storage level mặc định của API

Trong PySpark DataFrame Spark 3.5.7, `cache()` dùng `MEMORY_AND_DISK_DESER`. Không áp mặc định này cho mọi RDD/API/ngôn ngữ hoặc mọi phiên bản. [API DataFrame.cache](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.cache.html).

```python
shared = normalized.cache()
```

Cách viết gọn phù hợp khi mức mặc định đã được đánh giá và không cần biểu đạt lựa chọn khác.

“Cache” ở đây cũng không có nghĩa mọi dữ liệu phải nằm trong Python process của driver. Spark quản lý các block phân tán trong execution environment.

### 3.2. persist cho phép chỉ định storage level

```python
from pyspark import StorageLevel

shared = normalized.persist(StorageLevel.MEMORY_AND_DISK_DESER)
```

`persist` đặt storage level cho việc giữ nội dung sau khi được tính lần đầu; API không dùng để đổi tùy ý level của một DataFrame đã có level mà chưa gỡ trước. [API DataFrame.persist](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.persist.html).

Trong code vận hành, chỉ định level rõ có thể giúp người đọc hiểu lựa chọn tài nguyên. Nhưng tên level không thay thế đo footprint/coverage.

Không cần gọi cả cache rồi persist như hai lớp tăng tốc:

```python
# Không phải cách tạo hai lớp cache độc lập có ích.
shared = normalized.cache()
shared.persist(StorageLevel.DISK_ONLY)
```

Khi cần thử level mới, kết thúc các consumer đang dùng, unpersist điểm sở hữu rồi đăng ký level mới và đo lại. Đừng đổi trong lúc nhiều action còn phụ thuộc mà chưa điều phối.

### 3.3. Các hướng lựa chọn storage level

Bảng mô tả ý nghĩa khái quát; chi tiết biểu diễn và flags cần đối chiếu API/runtime:

| Lựa chọn | Đánh đổi chính |
|---|---|
| MEMORY_ONLY | Ưu tiên memory; block không còn sẵn có thể phải tính lại |
| MEMORY_AND_DISK / biến thể DESER của DataFrame | Dùng memory và local disk theo level, giảm nhu cầu tính lại khi không đủ memory nhưng có I/O |
| DISK_ONLY | Giảm footprint storage memory, chấp nhận local disk read/write |
| Level có replication | Tốn thêm tài nguyên để giữ thêm bản sao, không biến cache thành bảng bền vững |

DataFrame SQL có cơ chế lưu/cache riêng của engine. Không suy từ hậu tố serialized/deserialized rằng tất cả là Python objects hay từng row Python đang được giữ trong heap driver.

Cũng không đặt một mức “nhanh nhất” cho mọi trường hợp. Nếu transform rẻ và source có pruning tốt, đọc lại có thể rẻ hơn giữ một cache lớn.

### 3.4. Memory bị chia sẻ với công việc đang chạy

Cached storage cùng tồn tại với task execution, shuffle/aggregate/join structures, buffers và các workload khác. Khi cache quá lớn:

- Có thể có block bị loại hoặc không giữ theo kỳ vọng.
- DISK fallback có thể làm local I/O tăng.
- Execution có thể chịu thêm GC/spill/contention.
- Query khác có thể chậm vì headroom hoặc I/O giảm.

Không lấy “RAM toàn cluster” trừ “kích thước file nén” để xác nhận đủ. Phân bố dữ liệu trên executor, row width và task concurrency đều quan trọng.

Đọc storage metrics cùng executor/task metrics. Cached bytes không phải peak process memory; tổng disk bytes của cache không phải toàn disk usage của shuffle.

### 3.5. Cache mất có thể được tính lại từ lineage

Thông thường cache/persist giữ lineage để Spark có thể tính lại block không còn sẵn. Đây là lợi ích, nhưng việc phục hồi có chi phí và điều kiện.

Điều kiện cần nghĩ đến:

- Input snapshot còn đọc được.
- Code/config dùng để tính còn đúng.
- Transform có tính xác định phù hợp.
- Nguồn ngoài không bị đổi nghĩa trong lúc recompute.
- Tác vụ không dựa vào side effect được giả định “chỉ chạy một lần”.

Cache không phải cơ chế exactly-once cho UDF gọi API, gửi email hoặc cập nhật hệ ngoài. Task retry/recompute có thể gọi lại công việc. Pipeline cần tách side effect và có thiết kế idempotency phù hợp.

## 4. Chọn điểm cache theo consumer và kích thước

### 4.1. Tìm phần chung thực sự đắt

Một ứng viên tốt có đủ các đặc điểm:

```text
nhiều lần dùng thực sự
+ chi phí tính lại đáng kể
+ relation được giữ có kích thước phù hợp
+ các consumer hoàn tất trong vòng đời kiểm soát được
```

Ví dụ parse JSON phức tạp, chuẩn hóa mã đội/kênh, áp kiểm tra hợp lệ rồi nhiều báo cáo cùng dùng có thể tạo điểm shared hữu ích.

Một DataFrame chỉ được dùng cho một action không có lợi ích reuse mặc định. Cache nó vẫn có chi phí vật chất hóa và giữ dữ liệu.

### 4.2. Project/filter chung trước khi giữ

```python
shared = (
    raw
    .where("is_valid = true")
    .select("interaction_id", "team", "channel", "handling_seconds")
    .persist(StorageLevel.MEMORY_AND_DISK_DESER)
)
```

Nếu cả ba consumer không cần raw_payload, không mang payload lớn vào điểm cache chỉ vì nó có trong nguồn.

Tuy nhiên, “filter chung” phải đúng với tất cả consumer. Nếu nhánh audit cần cả invalid records, cache sau is_valid không thay thế input của nhánh đó.

Nếu mỗi consumer đọc một phạm vi rất hẹp khác nhau, cache quá sớm có thể buộc vật chất hóa một relation rộng trong khi baseline tận dụng pruning/pushdown. Chọn điểm chung theo plan thực, không chỉ vị trí trong code.

### 4.3. Không cache mọi tầng

```text
raw cached
  → parsed cached
      → normalized cached
          → report cached
```

Mỗi điểm có thể giữ dữ liệu riêng và vòng đời khác. Một chuỗi cache như vậy có thể làm cache hữu ích bị đẩy ra hoặc giảm tài nguyên cho phần computation.

Hỏi với từng điểm:

- Consumer nào sẽ dùng lại?
- Dùng bao nhiêu lần trước khi release?
- Có thể bỏ một tầng và giữ đúng lợi ích không?
- Ai sở hữu việc cleanup?
- Dữ liệu còn hữu ích sau khi report hoàn tất không?

Nếu không có câu trả lời cho lần dùng tiếp theo, đừng giữ cache chỉ vì “có thể cần”.

### 4.4. Tái dùng plan không chỉ phụ thuộc tên Python

Spark SQL có thể nhận diện relation/plan được cache trong phạm vi cache manager. Ngược lại, hai biến có cùng dữ liệu nghiệp vụ không bảo đảm cùng cache entry nếu logic/snapshot/phạm vi khác.

Trong code dễ vận hành, truyền rõ shared DataFrame cho các consumer và kiểm tra actual plan dùng cached scan. Đừng xây lại một query hơi khác rồi mặc định hit cache.

Cache của SQL cũng có thể ảnh hưởng các consumer tương ứng trong một application/session environment dùng chung. Không dùng clearCache toàn cục để dọn riêng một pipeline khi chưa xác định quyền sở hữu và ảnh hưởng.

## 5. Vòng đời cache từ đăng ký đến giải phóng

### 5.1. Một vòng đời rõ ràng

```text
1. Chốt input snapshot và logic.
2. Xây relation shared đúng cột/phạm vi.
3. Persist với level đã chọn.
4. Materialize nếu cần, hoặc để consumer đầu làm việc đó.
5. Quan sát cache coverage và runtime.
6. Thực thi đủ các consumer cần dùng.
7. Unpersist sau khi consumer cuối hoàn tất.
8. Không còn coi biến đó là điểm reuse đã sẵn dữ liệu.
```

Đăng ký level, số block đã có và số block còn resident là ba trạng thái khác nhau. Chúng có thể thay đổi trong vòng đời.

### 5.2. Có bắt buộc gọi count để warm cache không?

Không. Một consumer đầu tiên có thể đồng thời tính và vật chất hóa phần cache nó sử dụng.

Một action count đầy đủ có thể được dùng có chủ đích để tạo barrier/materialization và kiểm tra row count. Trong trường hợp đó, tính thời gian count vào candidate và quan sát Storage UI, không coi warmup là miễn phí.

```python
shared = normalized.persist(StorageLevel.MEMORY_AND_DISK_DESER)
row_count = shared.count()
```

Count trên một DataFrame khác không có persistence hoặc chỉ trên một nhánh hẹp không là bằng chứng mọi biểu thức của relation mục tiêu đã được tính. Một số query count có thể được tối ưu bớt công việc không cần thiết. Chọn action theo đúng DataFrame và câu hỏi.

Take/show giới hạn không chứng minh tất cả partitions đã được chạm. Một action hoàn tất cũng không bảo đảm mọi block tiếp tục nằm trong memory sau đó: có thể ở disk, bị loại hoặc mất theo điều kiện vận hành.

### 5.3. Dùng try/finally quanh toàn bộ consumer actions

Mẫu giả định các hàm write_* thực sự gọi action đồng bộ và chỉ trả sau khi action hoàn tất:

```python
shared = build_shared().persist(StorageLevel.MEMORY_AND_DISK_DESER)
try:
    write_team_report(shared)
    write_channel_report(shared)
    write_priority_report(shared)
finally:
    shared.unpersist(blocking=True)
```

Try/finally giúp release ngay cả khi một consumer lỗi. Nó không thay transaction/rollback của các sink: báo cáo đã ghi trước lỗi vẫn phải được orchestration quản lý theo publication contract.

Nếu các hàm chỉ trả DataFrame lazy hoặc trả future chưa hoàn tất, cleanup trên là quá sớm. Chờ các action cần thiết hoàn tất rồi mới release.

### 5.4. Lỗi thường gặp khi chỉ dựng DataFrame trong try

```python
shared = build_shared().cache()
try:
    report = shared.groupBy("team").count()  # Chưa phải action.
finally:
    shared.unpersist()

report.write.parquet(output_path)  # Action diễn ra sau cleanup.
```

Code vẫn có thể tính được nhờ lineage, nhưng cache có thể chưa từng được dùng theo ý định. Biến report giữ một mô tả tính toán, không chứng minh consumer đã hoàn tất trước finally.

Đặt action trong phạm vi sử dụng hoặc chuyển quyền sở hữu lifecycle rõ ràng cho caller. Không giải quyết bằng cách xóa finally và để cache sống mãi.

### 5.5. Blocking có ý nghĩa về thời điểm cleanup

`unpersist` đánh dấu DataFrame không persistent và gỡ các block memory/disk. `blocking=True` chờ quá trình xóa block hoàn tất theo API; mặc định PySpark 3.5.7 là False. [API unpersist](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.unpersist.html).

Blocking hữu ích khi cần bàn giao tài nguyên trước bước kế tiếp hoặc đo cleanup rõ ràng. Nó cũng có thể thêm thời gian chờ.

Unpersist không xóa source, không xóa bảng output và không xóa reliable checkpoint files. Nó không hủy một Python variable; DataFrame còn có thể được tính lại từ lineage nếu được dùng sau đó và input còn phù hợp.

Sau unpersist, không bắt buộc RSS của executor giảm tức thì đúng bằng cached bytes: memory allocator/JVM và các thành phần khác có vòng đời riêng.


## 6. Checkpoint: vật chất hóa để cắt lineage

### 6.1. Vấn đề mà cache chưa giải quyết

Một thuật toán lặp có thể tạo trạng thái mới từ trạng thái cũ qua join/union/transform. Khi kế hoạch tăng dài, chỉ giữ block cache không nhất thiết cắt bỏ phần mô tả phụ thuộc trước đó.

```text
S0 → F1 → S1 → F2 → S2 → ... → Fk → Sk
                                      ↑
                                 điểm cần chốt
```

Reliable checkpoint tạo một phiên bản đã vật chất hóa và cho phép downstream dùng điểm đó thay vì giữ toàn bộ lineage trước nó trong plan của DataFrame trả về.

Không phải mọi vòng lặp Python đều tạo plan tăng đắt. Một chuỗi withColumn có thể được optimizer gộp/rút gọn. Cần bằng chứng plan/planning/recompute là vấn đề trước khi thêm checkpoint theo số vòng cố định.

### 6.2. DataFrame.checkpoint trả một DataFrame mới

Trong PySpark DataFrame Spark 3.5.7:

```python
spark.sparkContext.setCheckpointDir(checkpoint_uri)
stable = long_plan.checkpoint(eager=True)
next_state = transform_next(stable)
```

API trả phiên bản checkpointed, lưu file trong directory đã cấu hình và có thể truncate logical plan. Tham số eager mặc định là True trong phiên bản này. [API DataFrame.checkpoint](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.checkpoint.html).

Phải dùng biến trả về stable. Nếu chỉ gọi checkpoint rồi tiếp tục dựng downstream từ long_plan, downstream vẫn dùng DataFrame cũ theo cách code đó mô tả.

Phân biệt với RDD.checkpoint: không suy toàn bộ lifecycle/action semantics của RDD sang DataFrame. Bài dùng DataFrame API và ghi eager rõ để tránh nhầm.

### 6.3. Eager và lazy cần được hiểu theo thời điểm hoàn tất

```python
stable_now = long_plan.checkpoint(eager=True)
stable_later = long_plan.checkpoint(eager=False)
```

Eager yêu cầu thực hiện checkpoint ngay trong lời gọi. Khi lời gọi thành công, đó là một barrier vật chất hóa của phiên bản trả về.

Với eager=False, không coi việc trả DataFrame là bằng chứng dữ liệu checkpoint đã được ghi đầy đủ. Phải thực hiện action phù hợp và xác nhận completion trước khi dựa vào checkpoint hoặc release tài nguyên upstream.

Nếu có phép không xác định hoặc nguồn mutable, thời điểm evaluation cũng có thể quan trọng. Ghi rõ checkpoint chốt kết quả nào, từ snapshot nào và ở đâu.

Checkpoint có thể giảm cơ hội optimizer đẩy điều kiện downstream xuyên qua ranh giới đã chốt. Nó còn trả I/O và storage cost. Không thêm checkpoint ở mọi biến chỉ để làm explain ngắn hơn.

### 6.4. Reliable checkpoint cần storage phù hợp với cluster

Checkpoint directory phải truy cập được bởi các thành phần cần sử dụng và có tính bền vững phù hợp với lỗi muốn chịu được. Một đường dẫn local trên driver không tự trở thành shared storage của nhiều executor.

Trong local mode, directory tạm cùng máy có thể đủ cho lab. Trong cluster, chọn URI/file system được nền tảng hỗ trợ, quyền truy cập và chính sách lưu giữ phù hợp. [Cấu hình checkpoint directory](https://spark.apache.org/docs/3.5.7/api/python/reference/api/pyspark.SparkContext.setCheckpointDir.html).

“Reliable” không có nghĩa dữ liệu tồn tại bất kể người dùng xóa file hay storage mất khả dụng. Khi đã cắt lineage, downstream cần đọc checkpoint tương ứng. Xóa nó trước consumer cuối có thể làm công việc thất bại.

Đừng đặt checkpoint vào một thư mục dùng chung rồi dọn toàn bộ theo thói quen. Theo dõi application/run/owner và retention của phần dữ liệu đã tạo.

### 6.5. localCheckpoint nhanh hơn không đồng nghĩa cùng bảo đảm

```python
shortened = long_plan.localCheckpoint(eager=True)
```

Local checkpoint cắt plan nhưng lưu ở executors qua caching subsystem, nên không reliable như checkpoint trên storage phù hợp. [API DataFrame.localCheckpoint](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.localCheckpoint.html).

Khác biệt cốt lõi:

| Trường hợp mất dữ liệu | Persist thông thường | Reliable checkpoint | Local checkpoint |
|---|---|---|---|
| Block cache không còn sẵn | Có thể recompute từ lineage nếu điều kiện đáp ứng | Đọc từ checkpoint còn khả dụng | Có thể không phục hồi được phần đã cắt |
| Executor mất local disk | Có thể phải recompute | Không phụ thuộc bản local đó nếu checkpoint storage còn tốt | Có thể làm mất dữ liệu cần thiết |
| Application/driver khởi động lại | Cache không tự tái dùng như bảng | Không tự tiếp tục toàn application chỉ nhờ có file | Không phải cơ chế resume |
| Người dùng cần output cho ứng dụng khác | Cần dataset/table được công bố | Checkpoint API không tự tạo hợp đồng bảng | Không phù hợp làm output chia sẻ |

Local checkpoint đặc biệt cần thận trọng khi executor có thể bị thu hồi/thay thế. Đánh đổi khả năng phục hồi chỉ khi workload chấp nhận và có cách chạy lại toàn bộ phạm vi phù hợp.

Không dùng localCheckpoint vì thấy “local” rồi nghĩ nó chỉ là checkpoint nhanh hơn có cùng durability. Cũng không xóa block liên quan tùy ý khi DataFrame checkpointed vẫn còn consumer.

### 6.6. Checkpoint không tự tạo bảng phục vụ downstream

File nội bộ phục vụ checkpoint không thay:

- Schema/version contract của dataset công bố.
- Transaction/commit và publication của table format.
- Chỉ mục/catalog và quyền đọc.
- Retention/cleanup của dữ liệu nghiệp vụ.
- Quy trình resume có code/config/input mapping.

Nếu cần chuyển kết quả cho application ngày mai, ghi staging/table có định danh run và quy tắc commit, rồi downstream đọc bằng giao diện được hỗ trợ.

Người vận hành có thể thiết kế resume từ một output trung gian đã quản lý, nhưng đó là quy trình orchestration rõ ràng, không phải hành vi tự động của DataFrame.checkpoint.

### 6.7. Không nhầm với checkpointLocation của Structured Streaming

Trong Structured Streaming, checkpointLocation liên quan tiến độ/metadata/state của streaming query. Nó không phải cùng thao tác với batch DataFrame.checkpoint đang học ở đây.

Không thay query checkpoint directory bằng một DataFrame checkpoint và mong offsets/state được bảo toàn. Nếu bài toán là streaming restart, cần phân tích riêng source, sink, state và bảo đảm của query.

Bài này tập trung vòng đời kết quả trung gian của batch Spark.

## 7. Fixture: ba báo cáo dùng chung chuẩn hóa tương tác

### 7.1. Input và hợp đồng

Batch đọc snapshot bất biến `support_interactions_i33`:

| Dữ kiện | Giá trị |
|---|---|
| Raw rows | 24.000.000 |
| Rows hợp lệ sau parse/validation | 18.000.000 |
| Rows bị loại | 6.000.000 |
| Grain hợp lệ | Một dòng trên mỗi interaction_id duy nhất, không null |
| Team | care, billing, technical |
| Channel | chat hoặc email |
| handling_seconds | Số nguyên giây, không null, không âm |
| Phạm vi thời gian | Ngày 2026-08-14, đã chọn từ input snapshot |
| Cột shared | interaction_id, team, channel, handling_seconds |
| Raw payload | Không giữ ở điểm shared |

Lý do invalid được ghi theo kiểm tra chất lượng riêng. Các báo cáo đang xét chỉ sử dụng tập hợp lệ; không thay nó bằng toàn raw hoặc loại thêm dòng để tăng tốc.

Ba consumer chạy **nối tiếp**:

- A: tổng hợp count/sum handling_seconds theo team và ghi báo cáo.
- B: tổng hợp count/sum theo channel và ghi báo cáo.
- C: ghi dataset audit hẹp gồm các interaction_id hợp lệ và giá trị đã chuẩn hóa.

Mỗi sink có đích staging riêng cho từng run, cùng format/options/commit semantics. Không collect 18 triệu dòng về driver.

Đối chiếu theo team:

| team | count | SUM(handling_seconds) |
|---|---:|---:|
| care | 8.000.000 | 480.000.000 |
| billing | 6.000.000 | 420.000.000 |
| technical | 4.000.000 | 360.000.000 |
| Tổng | 18.000.000 | 1.260.000.000 |

Đối chiếu theo channel:

| channel | count | SUM(handling_seconds) |
|---|---:|---:|
| chat | 12.000.000 | 780.000.000 |
| email | 6.000.000 | 480.000.000 |
| Tổng | 18.000.000 | 1.260.000.000 |

Hai bảng mô tả hai chiều aggregate trên cùng tập dữ liệu, không cộng chúng thành 36 triệu interaction.

### 7.2. Baseline P0 không persist

Fixture ghi nhận mỗi action phải làm lại phần đọc/parse/validation shared, không có inter-action cache reuse.

Mô hình thời gian rút gọn:

```text
C = 96 giây cho phần shared trong mỗi action
A = 24 giây phần riêng của consumer A
B = 36 giây phần riêng của consumer B
D = 24 giây phần riêng của consumer C
```

Để tránh nhầm D với raw data, D ở mô hình chỉ là thời gian của consumer audit C.

Ba action có wall lần lượt:

```text
A: 96 + 24 = 120 giây
B: 96 + 36 = 132 giây
C: 96 + 24 = 120 giây
Tổng nối tiếp = 372 giây
```

Đây là phân rã đơn giản đã quy ước cho fixture. Không lấy operator times chồng lấn từ UI rồi cộng tùy ý để dựng mô hình tương tự trong mọi run thật.

### 7.3. Candidate P1 persist điểm shared

P1 dùng `MEMORY_AND_DISK_DESER`, materialize bằng action đầy đủ có kiểm tra count, rồi chạy đủ ba consumer và cleanup.

```text
Đọc/tính shared             96 giây
Chi phí thêm để giữ/materialize 8 giây
Materialization tổng       104 giây

Đọc shared cho mỗi consumer 12 giây
Phần riêng A/B/C            24 / 36 / 24 giây
Unpersist blocking          2 giây
```

Tổng vòng đời:

```text
104 + (12 + 24) + (12 + 36) + (12 + 24) + 2
= 104 + 36 + 48 + 36 + 2
= 226 giây
```

So với 372 giây:

```text
Giảm wall = (372 - 226) / 372 ≈ 39,25%
Speedup   = 372 / 226 ≈ 1,65 lần
```

Nếu chỉ báo 120 giây của ba consumer sau warmup, người đọc sẽ bỏ mất 106 giây materialization/cleanup và đánh giá quá cao lợi ích.

Số đo này cũng không chứng minh mọi trường hợp count warmup là tối ưu. Một phương án để A đồng thời materialize có thể có lịch công việc khác và cần được đo thành candidate riêng.

### 7.4. Footprint và cache coverage trong fixture

P1 có 192 partition tại điểm shared. Sau materialization:

| Metric | Giá trị giả lập |
|---|---:|
| Partitions đã được tính và có block cache | 192/192 |
| Cache bytes resident trong memory | 3.072 MiB |
| Cache bytes resident trên local disk | 1.024 MiB |
| Tổng theo hai dạng lưu đã quan sát | 4.096 MiB |
| Executor | 8 executor trong khoảng dùng cache |
| Eviction/recompute trong ba consumer | Không ghi nhận |
| Failed/speculative attempts | Không có |

`MiB = 1.048.576 bytes`. Không coi 4.096 MiB là file input size hay peak process memory.

Average memory cache là `3.072 / 8 = 384 MiB/executor`, nhưng average không chứng minh executor lớn nhất cũng 384 MiB. Cần xem phân bố theo executor và headroom cho task.

Một phần ở disk phù hợp level đã chọn; nó không tự là dấu hiệu query sai. Cũng không gọi mọi cache ở disk là shuffle spill: đó là hai cơ chế/scope cần phân biệt.

Storage UI cho thấy số partition, level và size được lưu; SQL plan/runtime cho biết consumer có dùng cached scan không. [Storage và SQL UI](https://spark.apache.org/docs/3.5.7/web-ui.html#storage-tab).

### 7.5. Mô hình điểm hòa vốn

Gọi:

- n: số consumer nối tiếp cùng dùng shared, mỗi consumer baseline phải tính phần chung C.
- C: thời gian tính shared từ nguồn.
- W: phần thêm để lưu/materialize shared.
- R: thời gian đọc shared cho một consumer.
- U: cleanup.
- F_i: thời gian riêng của từng consumer, giả định giống ở hai phía.

Theo mô hình:

```text
Không persist: nC + ΣF_i
Persist có warmup riêng: C + W + nR + ΣF_i + U
```

Persist có lợi khi:

```text
n(C - R) > C + W + U
```

Với C=96, W=8, R=12, U=2:

```text
n × 84 > 106
n > 1,2619...
```

Mô hình dự đoán bắt đầu có lợi từ n=2 nếu mọi giả định giữ nguyên.

Với n=1, riêng phần chung/lifecycle cached là `96 + 8 + 12 + 2 = 118` giây, lớn hơn 96 giây baseline 22 giây. Có một consumer không tự tạo nhu cầu reuse.

Thực tế C/R/F_i có thể đổi vì cache làm mất pruning, contention, eviction, concurrency hoặc cách planner thực thi. Công thức dùng để đặt câu hỏi/thiết kế thử nghiệm, không thay benchmark.

### 7.6. Candidate cache quá rộng

Một phương án khác giữ cả raw payload khiến footprint dự kiến tăng mạnh và các consumer không dùng phần đó. Trong một run, eviction/recompute xuất hiện và wall cả vòng đời cao hơn P0.

Không kết luận “Spark cache bị hỏng” chỉ từ triệu chứng. Các bước kiểm tra phù hợp là:

1. Có cache đúng cột và phạm vi dùng chung không?
2. Storage level có đủ disk/memory theo workload không?
3. Partitions nào bị mất hoặc phải tính lại?
4. Consumer có thực sự đọc đúng cached relation không?
5. Cache cạnh tranh với task execution/query khác ra sao?

Chọn lại điểm hẹp hoặc bỏ cache có thể tốt hơn tăng memory theo phản xạ.

### 7.7. Correctness và snapshot vẫn phải kiểm tra

P0 và P1 phải giữ cùng:

- 18 triệu interaction_id và tính duy nhất.
- Schema, null policy và đơn vị giây.
- Từng giá trị team/channel/handling_seconds sau chuẩn hóa.
- Bảng aggregate theo team và channel.
- Dataset audit và trạng thái commit.
- Quy tắc loại sáu triệu raw rows.

Hai tổng toàn cục bằng nhau chưa đủ: một lỗi có thể chuyển thời gian từ care sang billing mà vẫn giữ tổng.

Cache block bị recompute không được âm thầm đọc input phiên bản mới. Vì thế fixture dùng snapshot bất biến. Nếu nguồn mutable, khóa snapshot/version từ đầu hoặc dùng output trung gian được quản lý theo hợp đồng; cache không thay việc đó.


## 8. Lab PySpark: persistence có owner và cleanup

### 8.1. Dữ liệu đầy đủ

Lab dùng 10 tương tác nhỏ, không gán số đo 18 triệu dòng hay 226 giây của fixture lớn cho chương trình.

| ID | team_raw | channel_raw | handling_seconds |
|---:|---|---|---:|
| 1 | " Care " | "CHAT" | 60 |
| 2 | "billing" | "email" | 120 |
| 3 | "technical" | "chat" | 180 |
| 4 | "care" | " EMAIL " | 90 |
| 5 | "Billing " | "CHAT" | 30 |
| 6 | "technical" | "email" | 240 |
| 7 | "care" | "chat" | 45 |
| 8 | "billing" | "email" | 75 |
| 9 | "care" | "chat" | null |
| 10 | "unknown_team" | "email" | 50 |

Quy tắc chuẩn hóa:

- Trim/lower team và channel.
- Team chỉ thuộc care/billing/technical.
- Channel chỉ thuộc chat/email.
- handling_seconds phải khác null và không âm.
- Giữ interaction_id, team, channel, handling_seconds.

Hai dòng 9/10 bị loại theo các quy tắc trên. Lab không có duplicate interaction_id.

### 8.2. Code persistence

Chạy trong process/session PySpark classic dành riêng cho lab với Java/Spark tương thích. Code tạo dữ liệu trong bộ nhớ; không ghi bảng hay gọi hệ ngoài.

```python
from pyspark import StorageLevel
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, LongType, StringType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-cache-persist-lifecycle")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

schema = StructType([
    StructField("interaction_id", LongType(), False),
    StructField("team_raw", StringType(), False),
    StructField("channel_raw", StringType(), False),
    StructField("handling_seconds", LongType(), True),
])

rows = [
    (1, " Care ", "CHAT", 60),
    (2, "billing", "email", 120),
    (3, "technical", "chat", 180),
    (4, "care", " EMAIL ", 90),
    (5, "Billing ", "CHAT", 30),
    (6, "technical", "email", 240),
    (7, "care", "chat", 45),
    (8, "billing", "email", 75),
    (9, "care", "chat", None),
    (10, "unknown_team", "email", 50),
]

raw = spark.createDataFrame(rows, schema)

normalized = (
    raw
    .select(
        "interaction_id",
        F.lower(F.trim("team_raw")).alias("team"),
        F.lower(F.trim("channel_raw")).alias("channel"),
        "handling_seconds",
    )
    .where(
        F.col("team").isin("care", "billing", "technical")
        & F.col("channel").isin("chat", "email")
        & F.col("handling_seconds").isNotNull()
        & (F.col("handling_seconds") >= 0)
    )
)

expected_detail = [
    (1, "care", "chat", 60),
    (2, "billing", "email", 120),
    (3, "technical", "chat", 180),
    (4, "care", "email", 90),
    (5, "billing", "chat", 30),
    (6, "technical", "email", 240),
    (7, "care", "chat", 45),
    (8, "billing", "email", 75),
]

shared = normalized.persist(StorageLevel.MEMORY_AND_DISK_DESER)
try:
    # Đã đăng ký level chưa có nghĩa toàn bộ dữ liệu đã ở trong cache.
    print("Requested storage level:", shared.storageLevel)

    # Action đầy đủ có chủ đích để materialize và xác minh count.
    assert shared.count() == 8

    by_team = shared.groupBy("team").agg(
        F.count("*").alias("interaction_count"),
        F.sum("handling_seconds").alias("total_seconds"),
    )
    by_channel = shared.groupBy("channel").agg(
        F.count("*").alias("interaction_count"),
        F.sum("handling_seconds").alias("total_seconds"),
    )

    print("Consumer plan:")
    by_team.explain(mode="formatted")

    # Chỉ thu vài nhóm của fixture nhỏ.
    team_rows = sorted(
        (r["team"], r["interaction_count"], r["total_seconds"])
        for r in by_team.collect()
    )
    channel_rows = sorted(
        (r["channel"], r["interaction_count"], r["total_seconds"])
        for r in by_channel.collect()
    )

    assert team_rows == [
        ("billing", 3, 225),
        ("care", 3, 195),
        ("technical", 2, 420),
    ]
    assert channel_rows == [
        ("chat", 4, 315),
        ("email", 4, 525),
    ]

    # Input hữu hạn, chỉ 8 dòng để đối chiếu chính xác.
    detail_rows = sorted(
        (
            r["interaction_id"],
            r["team"],
            r["channel"],
            r["handling_seconds"],
        )
        for r in shared.collect()
    )
    assert detail_rows == expected_detail

    print(team_rows)
    print(channel_rows)
    print("Total seconds:", sum(r[3] for r in detail_rows))
finally:
    # Toàn bộ action dùng cache ở trên đã kết thúc trước cleanup.
    shared.unpersist(blocking=True)

print("Storage level after cleanup:", shared.storageLevel)
```

Bài cung cấp code và kỳ vọng để người học chạy; chưa đo execution plan hoặc wall time của code này trên một Spark installation cụ thể.

Dữ liệu quá nhỏ để kết luận cache nhanh hơn. Các action có thể chịu scheduling/JIT overhead lớn hơn phần transform. Mục tiêu lab là kiểm tra ngữ nghĩa và lifecycle.

### 8.3. Bằng chứng cần quan sát

Sau materialization, consumer plan có thể hiện InMemoryTableScan/InMemoryRelation hoặc cách thể hiện tương ứng của runtime.

Nhưng tên InMemoryTableScan không chứng minh mọi byte được đọc từ RAM. Level có thể dùng disk; blocks có thể đã mất. Xem Storage UI và metrics tại thời điểm dùng.

`shared.storageLevel` cho biết cấu hình/đăng ký persistence của DataFrame, không phải phần trăm cache hit. Sau unpersist, thuộc tính level thay đổi không bảo đảm process RSS giảm tức thì.

Nếu muốn quan sát Storage UI trong lab tương tác, xem trong khi application còn sống và trước cleanup. Không bỏ finally trong code vận hành chỉ để giữ UI lâu hơn.

### 8.4. Kết quả tự tính

Team:

```text
care      = 60 + 90 + 45       = 195 giây, 3 tương tác
billing   = 120 + 30 + 75      = 225 giây, 3 tương tác
technical = 180 + 240          = 420 giây, 2 tương tác
Tổng      = 840 giây, 8 tương tác
```

Channel:

```text
chat  = 60 + 180 + 30 + 45 = 315 giây, 4 tương tác
email = 120 + 90 + 240 + 75 = 525 giây, 4 tương tác
```

Cache/persist không được làm các số này đổi. Nếu output đổi giữa các lần chạy, kiểm tra input/logic/null policy và non-determinism trước khi giải thích bằng storage level.

## 9. Lab checkpoint: chốt kết quả và dùng phiên bản trả về

### 9.1. Tiếp nối cùng input, không cần plan dài giả tạo

Đoạn sau dùng normalized và expected_detail đã định nghĩa ở phần 8. Nó minh họa API trên cùng tám dòng hợp lệ; không tuyên bố plan nhỏ này cần checkpoint về hiệu năng.

Chỉ chạy trong local lab đã tạo `local[2]`. Nó tạo directory tạm cho checkpoint, thực hiện toàn bộ action cần dùng rồi dọn directory ở cuối scope.

Trong cluster thật, không dùng đường dẫn tạm local này; cấu hình shared durable storage phù hợp và retention riêng.

```python
import tempfile
from pathlib import Path

print("Plan before checkpoint:")
normalized.explain(mode="extended")

with tempfile.TemporaryDirectory(prefix="spark-cp-lab-") as cp_dir:
    # URI local chỉ phù hợp local mode của lab.
    spark.sparkContext.setCheckpointDir(Path(cp_dir).as_uri())

    stable = normalized.checkpoint(eager=True)

    print("Plan of returned checkpointed DataFrame:")
    stable.explain(mode="extended")

    actual = sorted(
        (
            r["interaction_id"],
            r["team"],
            r["channel"],
            r["handling_seconds"],
        )
        for r in stable.collect()
    )
    assert actual == expected_detail

    after = stable.groupBy("channel").agg(
        F.sum("handling_seconds").alias("total_seconds")
    )
    after_rows = sorted(
        (r["channel"], r["total_seconds"])
        for r in after.collect()
    )
    assert after_rows == [("chat", 315), ("email", 525)]
    print(after_rows)

    # Tất cả action đọc stable/after đã hoàn tất.
    # Sau scope này không dùng lại hai DataFrame đó.
    stable = None
    after = None

# Directory đã dọn; nếu muốn checkpoint tiếp trong lab,
# thiết lập directory mới trước lời gọi checkpoint tiếp theo.
```

Code cố ý không xóa checkpoint trước action cuối. Directory cleanup ở đây chỉ dành cho thư mục tạm do chính scope lab sở hữu, không phải mẫu dọn một checkpoint root dùng chung.

Không cần cache trước checkpoint chỉ để API hoạt động. Nếu cùng intermediate đã có nhiều lần dùng hoặc checkpoint path sẽ tính lại công việc đắt, có thể thử phối hợp persistence, nhưng tính đủ footprint/I/O và cleanup.

### 9.2. Điều cần đọc trong explain

So plan trước và phiên bản stable trả về. Trong classic runtime, checkpointed DataFrame thường có leaf/logical representation mới thay cho chuỗi transform cũ ở downstream.

Tên node cụ thể không phải hợp đồng bài tập. Điều cần xác nhận là:

- Dùng DataFrame trả về từ checkpoint.
- Eager call thành công trước khi dựa vào kết quả.
- Output vẫn đúng tám dòng/840 giây.
- Downstream được xây từ stable.
- Storage còn sẵn cho đến khi mọi consumer hoàn tất.

Nếu tiếp tục gọi aggregate từ normalized, người học đang dùng DataFrame gốc. Checkpoint không sửa tại chỗ mọi tham chiếu cũ trong chương trình.

### 9.3. Nếu muốn dùng eager=False

Có thể tạo một biến thể độc lập:

```python
stable_later = normalized.checkpoint(eager=False)
# Chưa coi checkpoint files đã hoàn tất ở đây.
# Sau đó dùng action phù hợp và xác nhận completion trong scope storage.
```

Không thực hiện biến thể này sau khi directory tạm phần trên đã bị dọn mà chưa đặt directory mới.

Không suy từ thời gian một lời gọi lazy trả về nhanh rằng checkpoint tổng thể rẻ. Chi phí được trả khi dữ liệu được thực thi/vật chất hóa.

### 9.4. Vì sao không có bài xóa executor để thử localCheckpoint?

Mục tiêu tài liệu là hiểu bảo đảm và chọn cơ chế, không yêu cầu gây lỗi executor trong môi trường dùng chung. Dữ liệu cần sống qua mất executor phải dựa trên storage/khả năng phục hồi đúng yêu cầu.

Khi cần failure test chuyên biệt, thực hiện trong môi trường lab có phạm vi và kế hoạch phục hồi rõ. Kết quả chạy thành công một lần không chứng minh local checkpoint reliable.

## 10. Quan sát và chẩn đoán trong vận hành

### 10.1. Tách dấu hiệu đăng ký khỏi reuse thực sự

Một hồ sơ tốt ghi:

```text
storage level yêu cầu
số partition đã materialize / tổng
memory/disk bytes theo executor
plan của từng consumer
source scan/recompute có lặp không
wall materialization, consumers và cleanup
executor loss/eviction và coverage telemetry
```

Một cờ is_cached/level hay một ảnh plan không đủ để kết luận 100% hit, đủ memory hoặc không recompute.

Nếu Storage UI trống, kiểm tra đã có action materialize hay chưa, application còn sống không, đang nhìn đúng app/attempt không và relation có bị unpersist chưa. Không kết luận API lỗi ngay.

### 10.2. Khi warm consumer vẫn chậm

Các giả thuyết cần phân biệt:

| Dấu hiệu | Điều cần kiểm tra |
|---|---|
| Source scan lặp trong consumer | Không dùng đúng cached relation, block thiếu hoặc invalidation/recompute |
| Disk read tăng | Level dùng disk, local I/O cạnh tranh, cache footprint |
| Shuffle vẫn lớn | Phần sau cache cần phân bố mới; cache chưa chứa aggregate/join đó |
| Cache footprint tăng mạnh | Projection/row width/duplicate hoặc input tăng |
| GC/spill tăng khi cache tồn tại | Headroom và concurrency, không chỉ cache size tổng |
| Planner vẫn rất chậm | Lineage/plan có thể chưa được cắt; đánh giá checkpoint khi có căn cứ |

Có cached scan không làm mọi join/groupBy phía sau miễn phí. Cũng không đổi storage level trước khi xác định thời gian thực nằm ở đâu.

### 10.3. Cache và dữ liệu nguồn thay đổi

Các connector/catalog có cơ chế invalidation/refresh khác nhau. Không giả định một cache luôn tự đồng bộ đúng mọi thay đổi ngoài Spark, cũng không giả định nó luôn giữ toàn bộ dữ liệu cũ.

Để batch có thể tái lập:

- Chốt snapshot/version/cutoff của nguồn.
- Giữ schema/config ảnh hưởng kết quả.
- Ghi revision logic chuẩn hóa.
- Xác định cách refresh/rebuild khi input version đổi.
- Không trộn block cũ và recompute từ nguồn mới ngoài ý định.

Nếu cần tạo kết quả ổn định để báo cáo sau này, ghi dataset/table được version/commit phù hợp. Cache là tối ưu thực thi trong lifecycle đó.

### 10.4. Non-determinism và side effect

Các phép dựa vào ngẫu nhiên, thời gian hiện tại, UDF đọc trạng thái ngoài hoặc API trả khác giữa lần gọi có thể làm khó tái lập.

Không mặc định cache một lần là đủ chốt chúng vĩnh viễn: phần chưa tính, block bị mất hoặc lần chạy lại có thể cần evaluation khác. Seed có thể hữu ích cho một số phép ngẫu nhiên nhưng không tự giải mọi phụ thuộc partition/order/nguồn ngoài.

Nếu kết quả phải được dùng nhất quán, xác định đầu vào/giá trị tham số và materialization contract rõ. Nếu có side effect, thiết kế khả năng retry/idempotency ở lớp phù hợp; cache không bảo đảm exactly-once.

### 10.5. Memory, disk và security theo vòng đời

Cache có thể chứa dữ liệu đã chuẩn hóa nhạy cảm như nội dung tương tác hoặc định danh. Chỉ giữ cột/phạm vi consumer cần và release khi hết dùng.

Checkpoint trên storage có vòng đời dài hơn local cache và cần quyền/retention phù hợp. Unpersist không xóa các file checkpoint hay output đã công bố.

Không dọn storage bằng một lệnh xóa root rộng. Cleanup cần biết owner/run và chứng minh không còn consumer; chính sách retention phải tính cả khả năng retry/resume đã thiết kế.

## 11. Chọn cơ chế bằng câu hỏi cụ thể

| Tình huống | Hướng chọn và điều kiện |
|---|---|
| Shared transform đắt, nhiều action gần nhau | Thử persist điểm hẹp, đo full lifecycle |
| Chỉ một action, transform rẻ | Thường chưa cần persistence; benchmark nếu có lý do khác |
| Footprint lớn hơn memory nhưng tính lại rất đắt | Xem disk-capable level hoặc dataset trung gian, đo local I/O |
| Iterative plan tăng và planning/recompute quá đắt | Xem checkpoint định kỳ theo evidence và storage |
| Cắt lineage nhanh, chấp nhận chạy lại toàn phạm vi khi mất executor | Có thể đánh giá localCheckpoint với giới hạn reliability |
| Cần downstream application khác đọc ngày mai | Ghi dataset/table có contract, schema/version/commit/retention |
| Cần streaming query phục hồi offsets/state | Xử lý checkpointLocation của query theo cơ chế streaming riêng |

Một pipeline có thể dùng hơn một cơ chế nhưng mỗi điểm cần lý do. Ví dụ checkpoint trạng thái sau một số vòng lặp, rồi persist phiên bản checkpointed cho nhiều consumer tiếp theo. Đó là hai quyết định với hai chi phí và hai owner lifecycle.

Không tự đồng nhất checkpoint với “cache tốt hơn”, hoặc persist disk với “checkpoint rẻ hơn”. Câu hỏi phục hồi và thời gian sống khác nhau.

## 12. Bài tập tự làm

Bài 1–5 và 8 dùng fixture/lý thuyết của bài; bài 6 dùng input lab; bài 7 có đoạn code riêng. Các biến thể độc lập.

### Bài 1 — Trạng thái của cache

Phân loại từng bằng chứng:

1. Vừa gọi shared.persist(), storageLevel đã có giá trị.
2. shared.take(10) trả 10 dòng.
3. Storage UI ghi 192/192 partition có cache blocks sau action.
4. Consumer plan có InMemoryTableScan.
5. Sau đó một executor mất và một số block không còn.

Có bằng chứng nào một mình bảo đảm mọi consumer tiếp theo đọc 100% từ RAM và không recompute không?

### Bài 2 — Tính đủ vòng đời

Từ fixture P0/P1:

1. Tính tổng P0 của ba action.
2. Tính P1 gồm materialization, ba consumer và cleanup.
3. Tính mức giảm wall và speedup.
4. Nếu người báo chỉ so 372 với 120 giây warm consumer, họ đã bỏ khoản nào?

### Bài 3 — Điểm hòa vốn

Dùng C=96, W=8, R=12, U=2 và giả định các F_i giống nhau:

1. Viết hai công thức thời gian.
2. Tìm số consumer nguyên nhỏ nhất để persist có lợi theo mô hình.
3. Với một consumer, persist tăng riêng phần shared/lifecycle bao nhiêu?
4. Nêu một nguyên nhân làm mô hình không dự đoán đúng runtime thực.

### Bài 4 — Mất executor

So ba cơ chế: persist, reliable checkpoint trên storage phù hợp và localCheckpoint.

1. Cơ chế nào còn lineage để tính lại cache block?
2. Cơ chế nào dựa vào checkpoint files sau khi cắt lineage?
3. Vì sao mất executor có thể nghiêm trọng với localCheckpoint?
4. Có cơ chế nào tự tiếp tục toàn application sau driver restart mà không có quy trình resume khác không?

### Bài 5 — Chọn điểm và ownership

Một source raw có payload rộng. Báo cáo A/B chỉ cần bốn cột hợp lệ, còn nhánh audit Q cần cả invalid raw rows.

1. Cache sau filter hợp lệ có thể làm input duy nhất cho Q không?
2. Nếu chỉ A/B dùng relation hợp lệ nhiều lần, điểm cache nào đáng thử?
3. Vì sao clearCache toàn cục không phải cleanup mặc định cho pipeline riêng?
4. Ai nên unpersist khi shared DataFrame được truyền cho nhiều consumer?

### Bài 6 — Kiểm tra dữ liệu nhỏ

Từ 10 dòng lab:

1. ID nào bị loại và vì sao?
2. Tổng count/seconds theo team và channel?
3. Tổng chung là bao nhiêu?
4. Nếu cache và checkpoint cho cùng count/tổng nhưng billing/technical đổi nhầm cho một row, đã đủ correctness chưa?

### Bài 7 — Cleanup trước action

Đoạn code:

```python
shared = build_shared().cache()
try:
    result = shared.groupBy("channel").count()
finally:
    shared.unpersist()

result.collect()
```

Nêu vấn đề lifecycle. Hãy mô tả cách sửa khi caller cần kết quả đã materialize, và khi caller cần một DataFrame lazy để dùng sau.

### Bài 8 — Checkpoint và storage lifetime

Một worker gọi:

```python
original.checkpoint(eager=False)
next_result = transform(original)
```

Sau đó worker dọn checkpoint directory rồi mới thực hiện action trên next_result.

1. Có dùng phiên bản checkpointed trả về không?
2. Lời gọi lazy đã chứng minh checkpoint hoàn tất chưa?
3. Cleanup directory có được biện minh chỉ vì dòng checkpoint đã trả về không?
4. Nếu output phải dùng qua application ngày mai, giải pháp nào cần được thiết kế thay vì dựa vào file nội bộ checkpoint?

## 13. Hướng dẫn tự đối chiếu

### Bài 1

1. Có đăng ký/config level; chưa chứng minh các partition đã tính.
2. Có action dùng dữ liệu nhưng có thể chỉ chạm một phần.
3. Có coverage được quan sát tại thời điểm đó, cần đọc memory/disk và thời điểm.
4. Consumer plan có đường dùng cached relation; chưa bảo đảm mọi block ở RAM.
5. Có thể cần phục hồi/tính lại theo level/lineage và điều kiện.

Không bằng chứng nào một mình bảo đảm mọi consumer tương lai 100% RAM/no recompute. Cache state và tài nguyên có thể đổi.

### Bài 2

```text
P0 = 120 + 132 + 120 = 372 giây
P1 = 104 + 36 + 48 + 36 + 2 = 226 giây
Giảm = (372 - 226) / 372 ≈ 39,25%
Speedup = 372 / 226 ≈ 1,65 lần
```

120 giây chỉ là ba warm consumer. So riêng số đó đã bỏ 104 giây materialization và 2 giây cleanup, tổng 106 giây của candidate.

Các thời gian nối tiếp trong fixture cho phép cộng như vậy. Với action chạy song song, cần đo timeline/end-to-end riêng.

### Bài 3

```text
P0 = nC + ΣF_i
P1 = C + W + nR + ΣF_i + U

P1 < P0 khi:
n(C - R) > C + W + U
n × 84 > 106
n > 1,2619...
```

Số consumer nguyên nhỏ nhất là hai trong mô hình.

Một consumer: `96 + 8 + 12 + 2 = 118` giây so với 96, tăng 22 giây phần shared/lifecycle.

Eviction, disk I/O/contention, mất pruning, scheduling hoặc tốc độ nguồn thay đổi có thể làm C/R/F_i không còn như giả định. Cần đo chứ không chỉ áp công thức.

### Bài 4

Persist thường giữ lineage nên block mất có thể được tính lại khi nguồn/transform còn đáp ứng.

Reliable checkpoint cho phiên bản trả về đã cắt lineage và dựa vào checkpoint files còn khả dụng trên storage phù hợp.

LocalCheckpoint cắt plan nhưng dữ liệu ở executor caching subsystem. Mất phần dữ liệu đó có thể không còn đường phục hồi như cache thông thường.

Không cơ chế nào trong ba tự khởi động lại toàn application và tiếp tục logic driver chỉ nhờ gọi API. Resume cần thiết kế nguồn/trạng thái/output/code và orchestration riêng.

### Bài 5

Relation đã loại invalid không thay thế raw input của Q khi Q cần invalid. Giữ rõ hai nhánh theo hợp đồng, không nén tất cả thành một cache sai phạm vi.

A/B có thể thử cache sau phần filter/project chung hẹp gồm bốn cột cần thiết. Đo footprint, reuse và full lifecycle.

ClearCache có phạm vi rộng, có thể gỡ cache của consumer khác trong môi trường dùng chung. Owner của điểm shared nên release chính điểm đó sau consumer cuối hoặc sau khi toàn nhóm consumer đã được điều phối hoàn tất; không để từng consumer tự gỡ tài nguyên của nhau.

### Bài 6

ID 9 thiếu handling_seconds; ID 10 có team ngoài miền hợp lệ.

Theo team: billing 3/225 giây, care 3/195 giây, technical 2/420 giây.

Theo channel: chat 4/315 giây, email 4/525 giây. Tổng chung tám tương tác/840 giây.

Cùng count/tổng không đủ nếu label/giá trị từng row sai. Đối chiếu từng interaction_id và các aggregate theo nhóm; cache/checkpoint phải giữ ngữ nghĩa.

### Bài 7

GroupBy.count() ở đây trả DataFrame tổng hợp, chưa có action. Finally có thể gỡ cache trước khi collect bắt đầu; cache có thể không được dùng theo ý định.

Nếu caller cần kết quả đã materialize, đặt action trong try và chỉ trả dữ liệu nhỏ/đích đã ghi sau khi action hoàn tất, rồi release.

Nếu caller cần DataFrame lazy, chuyển ownership/lifecycle rõ cho caller để action chạy trước cleanup, hoặc trả một output trung gian đã materialize bằng cơ chế phù hợp. Không unpersist sớm rồi hứa DataFrame trả về vẫn dùng cache.

### Bài 8

Code không giữ và dùng DataFrame checkpointed trả về; next_result được dựng từ original.

Eager=False chưa chứng minh checkpoint files đã được ghi đầy đủ. Việc lời gọi trả về không biện minh cleanup directory, và xóa storage sớm có thể làm hỏng consumer dựa vào checkpoint.

Nếu cần dùng qua application, thiết kế dataset/table trung gian với schema/version/commit/quyền/retention và quy trình đọc/resume. File nội bộ checkpoint không tự là output được công bố.

## 14. Ghi vòng đời thành một phần thiết kế pipeline

Với mỗi điểm giữ dữ liệu trung gian, có thể ghi ngắn:

```text
Input snapshot và revision logic:
Grain/schema/đơn vị cần bảo toàn:
Consumer và số lần dùng:
Điểm filter/project chung:
Mục đích: reuse, cắt lineage hay chia sẻ qua run:
Cơ chế và storage level/storage URI:
Owner lifecycle:
Thời điểm materialize và bằng chứng coverage:
Tài nguyên memory/disk và mức đồng thời:
Cách phục hồi khi block/executor/storage mất:
Action cuối cần hoàn tất trước release:
Cleanup/retention:
Correctness:
Thời gian đầy đủ gồm fill/read/write/cleanup:
Điều kiện xem lại khi dữ liệu hoặc số consumer đổi:
```

Trong fixture chăm sóc khách hàng, persist hữu ích vì ba consumer dùng chung phần chuẩn hóa đắt trong thời gian ngắn và cleanup có owner. Checkpoint phục vụ một quyết định khác khi cần cắt lineage. Ghi rõ mục đích, thời điểm materialize và thời điểm release giúp tối ưu hiệu năng mà vẫn kiểm soát tính đúng và khả năng vận hành.
