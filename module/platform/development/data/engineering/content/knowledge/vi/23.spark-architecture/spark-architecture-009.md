# Đọc Spark UI, event log và kế hoạch thực thi

## 1. Đọc bằng chứng để biết chậm ở đâu

Một application Spark chạy lâu không cho biết ngay nguyên nhân. Thời gian có thể nằm ở khởi động tài nguyên, đọc file, shuffle, một task lệch, ghi dữ liệu hoặc xử lý ở driver. Màn hình có nhiều chỉ số nhưng cách đọc sai có thể dẫn tới tăng tài nguyên ở tầng không gây chậm.

Ba nguồn bằng chứng cần phối hợp:

- **Spark UI:** đi từ công việc đang quan sát tới job, stage, task và executor.
- **Event log:** giữ các sự kiện thực thi để xem lại sau khi application kết thúc, trong phạm vi đã được ghi và lưu.
- **Kế hoạch thực thi:** giải thích công việc nào tạo ra scan, join, aggregate, exchange và các toán tử khác.

Trong Data Engineering, việc phân tích cần gắn với input snapshot, code revision, cấu hình và đầu ra kho dữ liệu/lakehouse. Một truy vấn nhanh hơn nhưng bỏ thiếu dữ liệu không phải một tối ưu thành công.

Bài dùng fixture telemetry tự chứa, không lấy số liệu từ cluster thật. Tên tab/toán tử và metric có thể khác theo phiên bản Spark hoặc dịch vụ quản lý; các sơ đồ đã được rút gọn để học cách suy luận.

## 2. Xác định đúng application và đúng cấp độ

### 2.1. Giữ định danh trước khi đọc biểu đồ

Một bản ghi điều tra nên có:

```text
Job nghiệp vụ / logical run / orchestrator attempt
Spark application ID / application attempt nếu có
Thời điểm bắt đầu–kết thúc và timezone
Code revision + runtime/configuration
Input snapshot/cutoff + workload mode
Action/query cần điều tra
Output và trạng thái validation/publication
```

Không chọn chỉ theo app name: nhiều lần chạy có thể cùng tên. Một application retry có thể tạo attempt mới; một application sống lâu cũng có nhiều SQL execution khác nhau.

ID trong UI thường chỉ có ý nghĩa cùng phạm vi application/attempt. SQL execution 42 của application này không tự là execution 42 của một run khác.

### 2.2. Từ application tới task attempt

```text
Run nghiệp vụ
   └── Application / application attempt
         ├── SQL execution
         │      └── các job liên quan
         │             └── các stage / stage attempt
         │                    └── task / task attempt
         └── driver và executor theo vòng đời application
```

Sơ đồ là đường điều tra, không phải quan hệ một-một ở mọi cạnh. Một action có thể tạo nhiều job; stage có thể được dùng lại; retry tạo các attempt cần phân biệt.

Cần giữ ít nhất:

| Đối tượng | Khóa để đọc lịch sử |
|---|---|
| Job | Application/attempt + job ID |
| Stage attempt | Application/attempt + stage ID + stage attempt ID |
| Task attempt | Stage attempt + partition/task index + attempt/ID tương ứng nguồn |
| Executor | Application/attempt + executor ID + vòng đời/host cần thiết |
| SQL execution | Application/attempt + execution ID, cùng liên kết job thực tế |

Không cộng mọi attempt thành số partition logic. Không gộp attempt lỗi với attempt thành công mà làm mất lịch sử.

### 2.3. Các trang UI như điểm xuất phát

Dùng SQL để tìm query và liên kết job; Jobs để xem tiến trình/DAG; Stages để tới task; Executors để đối chiếu phân bố và lỗi; Storage để xem dữ liệu persist; Environment để đối chiếu cấu hình. [Hướng dẫn các tab Spark UI](https://spark.apache.org/docs/latest/web-ui.html).

Đây là các lối truy cập bằng chứng, không phải một thứ tự bắt buộc cho mọi sự cố. Nếu không có executor đăng ký, nên xem driver/nền tảng cấp phát trước khi tìm một stage chậm chưa hề được tạo.

## 3. Ba cách nhìn về thời gian

### 3.1. Wall time là khoảng người vận hành chờ

Wall time của application, SQL execution, job, stage và task có ranh giới khác nhau. Mỗi con số cần biết:

- Bắt đầu từ sự kiện nào?
- Kết thúc ở sự kiện nào?
- Có phần chờ/lập lịch/commit trong đó không?
- Thuộc một attempt hay tổng nhiều lần thử?
- Đang chạy hay đã kết thúc?

Không lấy elapsed của một query để thay latency từ schedule tới publication. Việc chờ nguồn trước Spark hoặc kiểm tra sau Spark có thể nằm ngoài UI application.

### 3.2. Tổng thời gian task không phải wall time

Nhiều task chạy song song nên tổng duration của chúng có thể lớn hơn khoảng stage.

Ví dụ tám task cùng bắt đầu, bảy task mất 20 giây và một task mất 160 giây:

```text
Tổng task duration = 7 × 20 + 160 = 300 giây
Khoảng stage lý tưởng trong ví dụ = 160 giây
```

300 không phải CPU time và cũng không phải số giây người dùng chờ riêng stage đó.

Tương tự, các stage/job có thể chồng nhau hoặc dùng lại công việc. Không cộng mù các duration trên một trang rồi gọi đó là wall của application.

### 3.3. Thành phần thời gian có thể chồng lấp

Khi xem GC, executor run time, CPU time, fetch wait, serialization hoặc scheduler delay, kiểm tra định nghĩa và đơn vị của nguồn/phiên bản.

Không tùy ý viết:

```text
CPU thuần = duration - GC - shuffle wait - mọi cột thời gian khác
```

Các cột không nhất thiết là một phép phân rã đầy đủ và không chồng lấp. GC là hoạt động của JVM; metric quy về task không tự trở thành thời gian riêng có thể cộng/trừ giữa các task đồng thời.

Nếu tính một tỷ lệ để điều tra, ghi mẫu số và phạm vi. Một tín hiệu tương quan giúp chọn bước kiểm tra, chưa tự chứng minh nguyên nhân.

## 4. Kế hoạch giải thích công việc nào được thực hiện

### 4.1. Kế hoạch logic và vật lý

Kế hoạch logic mô tả cần tính gì; kế hoạch vật lý mô tả cách engine dự định thực hiện. EXPLAIN EXTENDED cho các mức parsed, analyzed, optimized và physical; FORMATTED tách dàn ý vật lý với chi tiết toán tử. COST hiển thị thống kê nếu có, không phải hóa đơn. [Cú pháp EXPLAIN](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-explain.html).

Ví dụ PySpark:

```python
report.explain(mode="formatted")
report.explain(mode="extended")
```

report cần là một DataFrame đã được định nghĩa. explain giúp đọc plan, không chứng minh action ghi đã hoàn tất hay dữ liệu đúng. [API DataFrame.explain](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html).

### 4.2. Đọc từ nguồn lên kết quả và lần theo nhánh

Với một cây plan dạng thụt dòng:

1. Tìm các leaf scan và dữ liệu đầu vào.
2. Đọc filter và project trên mỗi nhánh.
3. Xác định nơi dữ liệu đổi phân vùng hoặc được broadcast.
4. Xem join/aggregate/sort yêu cầu gì.
5. Đọc phần đầu ra và wrapper của action nếu được hiển thị.
6. Nối toán tử với metric execution tương ứng khi có.

Không áp dụng quy tắc “dòng trên chạy trước dòng dưới” cho một cây dữ liệu. Cây biểu diễn dependency; các nhánh có thể thực thi đan xen/song song.

### 4.3. Từ vựng để đọc plan rút gọn

| Dấu hiệu | Câu hỏi cần trả lời |
|---|---|
| Scan/FileScan/BatchScan | Nguồn nào, cột nào, phạm vi nào được đọc? |
| Filter | Điều kiện nào còn được áp dụng? |
| Project | Cột/biểu thức nào được giữ hoặc tạo? |
| Exchange | Vì sao phải đổi phân bố dữ liệu? |
| BroadcastExchange | Nhánh nào được tạo để phát tới nơi xử lý? |
| Sort | Thứ tự nào được yêu cầu, phục vụ phép nào? |
| SortMergeJoin/HashJoin/... | Khóa, kiểu join và hai nhánh là gì? |
| Aggregate và partial aggregate | Grain đầu ra và bước gộp trung gian là gì? |
| Python evaluation node | Phần nào đi qua logic Python theo kế hoạch? |

Đây là câu hỏi thực hành, không phải danh sách tên toán tử ổn định ở mọi runtime. Một toán tử không nhất thiết tương ứng đúng một stage; nhiều toán tử có thể nằm trong cùng chuỗi thực thi.

### 4.4. Scan ít cột khác với đọc ít partition

Trong plan của nguồn file, có thể gặp các mục như ReadSchema, PartitionFilters, PushedFilters hoặc DataFilters tùy nguồn.

Khi điều tra:

- ReadSchema giúp kiểm tra cột được yêu cầu.
- Điều kiện partition và tổ chức dữ liệu giúp kiểm tra phạm vi file/partition.
- Predicate pushdown cần được xác minh theo connector.
- Metric runtime giúp biết lượng công việc thực tế.

Một filter xuất hiện trong plan không chứng minh tất cả file không liên quan đã được bỏ qua. Pushed filter cũng không tự bảo đảm mọi dữ liệu được loại hoàn toàn ở tầng nguồn.

Các cơ chế đọc, phân vùng và chiến lược tối ưu phụ thuộc nguồn và kế hoạch; không dùng một dòng plan làm phép đo bytes đã đọc. [Tối ưu truy vấn structured trong Spark](https://spark.apache.org/docs/latest/sql-performance-tuning.html).

### 4.5. Kế hoạch ban đầu và kế hoạch sau AQE

Khi Adaptive Query Execution hoạt động, runtime có thể điều chỉnh một số phần kế hoạch dựa trên thống kê đã thu được, như phân vùng sau shuffle hoặc chiến lược join.

Cần phân biệt plan xem trước với plan thực tế/final sau action. Nếu UI có dấu hiệu initial/final hoặc adaptive state, ghi rõ bản nào đang đọc.

Không lấy số partition cấu hình ban đầu làm số task cuối cùng mà không đối chiếu execution. Cũng không coi mọi khác biệt giữa plan hai lần chạy là do code thay đổi; thống kê và điều kiện runtime có thể khác.


## 5. Fixture điều tra: application SettlementJoin

### 5.1. Dữ kiện được phép sử dụng

Một pipeline cần làm giàu giao dịch đã quyết toán bằng thông tin merchant. Fixture này độc lập với các bài khác.

```text
Job nghiệp vụ: settlement_enrichment
Run logic: SETTLE-2026-12-12
Application minh họa: app-lab-912, attempt 1
Code revision: R17, một snapshot code bất biến
Input fact: payments-snapshot-912
Input dimension: merchants-snapshot-44
Phạm vi: ngày nghiệp vụ 12/12/2026, status=settled
Khóa join: merchant_id
Dimension: đúng một dòng cho mỗi merchant_id trong phạm vi
Executor sẵn sàng: 4, mỗi executor có 2 core lập lịch
Mỗi task cần 1 core; không cần GPU
Dynamic allocation và AQE: tắt trong fixture chính
Không có retry hoặc speculative task trong fixture chính
Mọi thời gian tương đối tính bằng giây từ 08:00:00 UTC ngày 13/12/2026
```

app-lab-912 và R17 là tên học tập, không phải định dạng ID chung của Spark/nền tảng. Triển khai thật giữ ID/revision đầy đủ do nguồn xác nhận.

Fact có 100000000 dòng trong snapshot; điều kiện ngày/status chọn 12000000 dòng. Validation riêng xác nhận join giữ đủ 12000000 dòng theo khóa danh mục và ghi output đúng phạm vi.

Số dòng trên là bằng chứng kiểm tra dữ liệu của fixture, không phải lời hứa mọi metric “output rows” ở mọi toán tử phải bằng 12000000.

### 5.2. Timeline đã quan sát

| Đối tượng | Bắt đầu | Kết thúc | Khoảng |
|---|---:|---:|---:|
| Application | 0 | 300 | 300 giây |
| Khởi động trước SQL execution | 0 | 20 | 20 giây |
| SQL execution 42, action ghi | 20 | 260 | 240 giây |
| Job 10, stage 100.0 | 20 | 30 | 10 giây |
| Job 11, stage 101.0 | 30 | 90 | 60 giây |
| Job 12, stage 102.0 | 90 | 250 | 160 giây |
| Hoàn tất ghi/commit trong execution | 250 | 260 | 10 giây |
| Các bước còn lại sau execution | 260 | 300 | 40 giây |

Đây là phân chia không chồng lấp đã được định nghĩa **riêng cho fixture**. Không lấy nó làm khẳng định rằng mỗi query Spark luôn có ba job hoặc mỗi job luôn một stage.

Stage 100.0 nghĩa là stage ID 100, stage attempt ID 0. Ba job/stage trong bảng nối tiếp theo dữ kiện, không phải suy từ ID tăng dần.

Có thể đối chiếu:

```text
Wall execution = 10 + 60 + 160 + 10 = 240 giây
Wall application = 20 + 240 + 40 = 300 giây
```

Muốn giảm latency của cả pipeline còn cần biết thời gian ngoài application; fixture chưa cung cấp schedule/publication timeline đó.

### 5.3. Công việc của từng stage trong fixture

| Stage attempt | Phần công việc được xác nhận | Task logic | Điều kiện thời gian |
|---|---|---:|---|
| 100.0 | Đọc dimension và chuẩn bị shuffle nhánh merchant | 2 | Hai task cùng chạy, mỗi task 10 giây |
| 101.0 | Đọc fact, lọc/project và chuẩn bị shuffle theo merchant | 32 | 4 lượt, mỗi lượt 8 task; mỗi task 15 giây |
| 102.0 | Đọc shuffle, sort/join và ghi các phần output | 8 | Cùng bắt đầu; 7 task 20 giây, 1 task 160 giây |

Số task ở đây là dữ kiện execution. Không suy từ số file hoặc số toán tử.

Khả năng đồng thời theo giả định tài nguyên là:

```text
4 executor × floor(2 core / 1 core mỗi task) = 8 task
```

Stage 101 có 32 task nên mô hình lý tưởng cần 4 lượt. Với 15 giây/lượt, 60 giây phù hợp bảng timeline.

### 5.4. Tổng task duration kiểm tra chéo

```text
Stage 100.0:  2 × 10             =  20 task-giây
Stage 101.0: 32 × 15             = 480 task-giây
Stage 102.0:  7 × 20 + 1 × 160   = 300 task-giây
Tổng ba stage:                    800 task-giây
```

800 task-giây không mâu thuẫn với application 300 giây hoặc execution 240 giây: task chạy song song, và ranh giới đo khác nhau.

Không nhân 800 với một “giá CPU mỗi giây” tùy ý rồi báo chi phí. Muốn quy tiền cần mô hình billing/allocation tương ứng với tài nguyên thật và khoảng thời gian tính phí.

### 5.5. Phân bố ở stage 102.0

Các số sau là metric chuẩn hóa trong fixture, cùng phạm vi stage attempt. MiB=2^20 bytes.

| Nhóm task | Số task | Duration mỗi task | Shuffle read mỗi task | Disk spill mỗi task |
|---|---:|---:|---:|---:|
| Task index 0–6 | 7 | 20 giây | 128 MiB | 0 |
| Task index 7 | 1 | 160 giây | 4096 MiB | 1536 MiB |

Tất cả bắt đầu ở giây 90. Bảy task đầu xong ở giây 110; task 7 xong ở giây 250.

```text
Median duration = 20 giây
Max duration / median = 160 / 20 = 8 lần
Mean duration = 300 / 8 = 37.5 giây

Median shuffle read = 128 MiB
Max / median shuffle read = 4096 / 128 = 32 lần
Shuffle read toàn stage = 7 × 128 + 4096 = 4992 MiB
                       = 4.875 GiB
```

Trong 140 giây cuối stage, từ 110 tới 250, chỉ còn một task chưa hoàn tất. Có nhiều vị trí lập lịch rảnh không tự làm task đó được chia cho nhiều executor.

Không bỏ mean, nhưng không dùng riêng 37.5 giây để che mất task kéo dài 160 giây.

### 5.6. Những tín hiệu bổ sung của task 7

Fixture ghi thêm:

```text
Shuffle read tổng:      4096 MiB
Trong đó remote:       3584 MiB
Trong đó local:          512 MiB
Fetch wait quan sát:      18 giây
Executor CPU time:       110 giây
JVM GC time quan sát:      2 giây
Executor: E4, task attempt đầu
Không có executor lost trong khoảng stage
```

4096 MiB đã bao gồm local+remote. Không cộng `4096 + 3584 + 512` để báo tổng đọc.

3584 MiB remote không tự chứng minh mạng hỏng. 18 giây fetch wait, CPU time và duration cần được đọc cùng định nghĩa; chúng không phải các phần được phép cộng/trừ tùy ý để phân rã 160 giây.

Task lớn, chạy lâu và spill làm giả thuyết mất cân bằng dữ liệu đáng ưu tiên. Nhưng fixture chưa cho phân bố merchant_id hoặc profile đủ để kết luận một key cụ thể gây ra toàn bộ vấn đề.

## 6. Nối fixture với kế hoạch join

### 6.1. Plan rút gọn để đọc dependency

Sơ đồ này chỉ giữ phần truy vấn tạo dữ liệu; các wrapper ghi/commit không được vẽ. Nó là minh họa, không phải bản sao nguyên văn output explain:

```text
Project [payment_id, merchant_id, region, amount_minor]
└─ SortMergeJoin [merchant_id], [merchant_id], Inner
   ├─ Sort [merchant_id]
   │  └─ Exchange hashpartitioning(merchant_id, 8)
   │     └─ Project [payment_id, merchant_id, amount_minor]
   │        └─ Filter [business_date='2026-12-12', status='settled']
   │           └─ Scan payments snapshot
   └─ Sort [merchant_id]
      └─ Exchange hashpartitioning(merchant_id, 8)
         └─ Project [merchant_id, region]
            └─ Scan merchants snapshot
```

Nhu cầu của join giải thích vì sao hai nhánh cần dữ liệu phù hợp theo khóa và thứ tự trong kế hoạch này. Exchange không tự là lỗi: nó có thể phục vụ yêu cầu phân bố của phép tính.

Không thay join strategy chỉ vì thấy một SortMergeJoin. Trước hết xác minh kích thước, thống kê, key/cardinality, tài nguyên và kết quả. Dimension nhỏ có thể gợi ý xem xét chiến lược khác, nhưng fixture chưa chứng minh broadcast là lựa chọn an toàn/tốt nhất.

### 6.2. Stage không đồng nghĩa toán tử

Trong fixture, stage 102.0 chứa nhiều phần đọc/sort/join/ghi. Một bảng duration stage không tự tách thời gian chính xác cho từng toán tử.

Để quy một bottleneck cho join hoặc sink:

- Xem metric operator ở SQL execution.
- Đối chiếu task metric và timeline.
- Xem vị trí tăng rows/bytes, spill hoặc thời gian ghi/commit.
- Kiểm tra logs/profile phù hợp nếu UI chưa đủ.

Đừng gọi toàn bộ 160 giây là “thời gian join thuần” chỉ vì stage có join.

### 6.3. Rows ở từng toán tử phải có ngữ nghĩa

Trong luồng này, có ít nhất các số khác nhau:

```text
Input fact snapshot:             100000000 dòng
Fact sau filter:                  12000000 dòng
Dimension:                         tập merchant riêng
Kết quả join theo validation:     12000000 dòng
Task result gửi driver:           metadata/trạng thái theo cơ chế ghi
```

Không đọc “task result size” như kích thước bảng output. Cũng không cộng rows của scan, filter và join thành “tổng dòng nghiệp vụ” vì cùng dữ liệu đi qua nhiều toán tử.

Nếu rows join tăng bất thường, điều tra multiplicity của key và kiểu join. Nếu giảm, xem filter, match rate hoặc input scope. Một query thực thi thành công vẫn có thể sai cardinality nghiệp vụ.

### 6.4. Kiểm tra giả thuyết lệch dữ liệu

Dữ liệu stage 102 đủ để nói task workload không đồng đều theo shuffle read/duration đã thấy. Để biết nguyên nhân:

1. Kiểm tra các task chậm có gắn với partition/key nào.
2. Xem số dòng và byte theo partition, bao gồm record lớn.
3. Kiểm tra key nóng, NULL/giá trị mặc định hoặc dimension trùng.
4. Đối chiếu host E4 với task khác để tách ảnh hưởng dữ liệu và máy.
5. Xem sink/I/O, spill và bộ nhớ thay vì chỉ key count.

Không chạy một collect toàn bộ bảng production để lấy phân bố về driver. Dùng aggregate/sampling có kiểm soát hoặc công cụ phù hợp, giữ nguyên snapshot cho phép so sánh.


## 7. Event log: xem lại sự kiện sau khi application kết thúc

### 7.1. Live UI và History Server khác vòng đời

Live UI gắn với application đang chạy; URL thường được nền tảng cung cấp, Spark mặc định thử cổng 4040 rồi các cổng tiếp theo nếu cần. Sau khi application kết thúc, dùng event log đã lưu cùng History Server để dựng lại góc nhìn lịch sử. [Giám sát và History Server](https://spark.apache.org/docs/latest/monitoring.html).

Không mở một URL 4040 cũ rồi kết luận application chưa từng chạy chỉ vì trang không còn. Trong dịch vụ quản lý, proxy và đường dẫn UI cũng có thể thay đổi theo application/attempt.

History Server tái dựng từ bằng chứng đã ghi. Nó không phải application cũ còn tiếp tục thực thi và không thể tạo lại các sự kiện chưa từng được lưu.

### 7.2. Bật ghi trước khi bắt đầu thực thi cần theo dõi

Ví dụ cấu hình cho một môi trường đã có HDFS, đường dẫn và quyền phù hợp:

```properties
spark.eventLog.enabled true
spark.eventLog.dir hdfs:///observability/spark-events
```

History Server dùng cùng vùng log qua cấu hình tương ứng:

```properties
spark.history.fs.logDirectory hdfs:///observability/spark-events
```

Đường dẫn trong bài là minh họa, không phải một dịch vụ có sẵn để người học truy cập. Trước triển khai phải chuẩn bị storage/connector, quyền ghi cho application và quyền đọc cho History Server.

Đặt cấu hình qua launch/runtime phù hợp trước khi tạo SparkContext. Không đợi application lỗi rồi mới bật event logging và mong lấy lại mọi sự kiện đã mất.

Tùy chọn log, rolling/compression và giới hạn giữ job/stage/task cần được đối chiếu theo phiên bản. [Cấu hình event log và UI retention](https://spark.apache.org/docs/latest/configuration.html).

### 7.3. Event log khác driver/executor text log

| Nguồn | Dùng để tìm gì? | Điều cần bổ sung |
|---|---|---|
| Event log | Chuỗi sự kiện và thông tin thực thi để dựng lịch sử | Driver/executor logs, config/input provenance |
| Driver log | Lỗi điều phối, kế hoạch, exception, trạng thái ứng dụng | Task/executor và nền tảng events |
| Executor log | Lỗi tại process/task, stack trace/thư viện | Exit reason và tài nguyên từ nền tảng |
| YARN/Kubernetes/service events | Cấp phát, kill/eviction, container/pod/node | Ngữ cảnh Spark và dữ liệu |
| Validation/output record | Tính đúng, completeness và publication | Execution evidence cho lần chạy cụ thể |

Một event báo executor removed có thể chỉ cho biết hiện tượng, chưa có nguyên nhân gốc. Cần liên kết executor ID với container/pod/host và timestamp để xem vì sao bị dừng.

Event log không phải bản sao input/output dữ liệu hay một hồ sơ lineage nghiệp vụ hoàn chỉnh.

### 7.4. Giữ provenance của log

Một index lịch sử do tổ chức thiết kế có thể lưu:

```text
application_id + application_attempt
engine_version + deploy_mode + platform
business_run_id + orchestration_attempt
code_revision + input_snapshot references
event_log_object/prefix + object version/digest khi phù hợp
event_time_range + ingestion_time
collection_state: complete / in_progress / incomplete / unreadable
parser_version và các lần replay/chuẩn hóa
driver/executor log references
```

Đây là hợp đồng vận hành minh họa, không phải schema Spark gốc.

Một log được upload lại không tạo application mới. Hai bundle cùng ID nhưng nội dung khác cần được quản lý theo phiên bản/nguồn và điều tra, không tự last-write-wins làm mất bản gốc.

Giữ event time riêng với ingestion time: dữ liệu xuất hiện trên History Server muộn không chứng minh task đã chạy muộn.

### 7.5. Đọc theo schema, không theo vị trí dòng

Event log chứa các loại sự kiện khác nhau và định dạng có thể thay đổi theo runtime. Khi tự xây collector/parser:

1. Nhận diện phiên bản producer và loại sự kiện được hỗ trợ.
2. Dùng các ID liên kết, không nối theo số thứ tự dòng.
3. Chuẩn hóa đơn vị với nguồn gốc rõ.
4. Giữ NULL/unknown khi không có metric.
5. Chống nhận trùng khi ingest/replay.
6. Giữ raw phù hợp để điều tra parser.
7. Báo unsupported/incomplete thay vì biến lỗi parse thành lịch sử rỗng.

Không sửa raw log để phù hợp với parser cũ rồi giữ nhãn “nguyên bản”.

Nếu log bị nén hoặc rolling, dùng công cụ có hỗ trợ codec/bộ tệp tương ứng. Một file không mở được như text thuần chưa chứng minh event log bị hỏng.

### 7.6. Log có thể không đầy đủ

Các tình huống cần phân biệt:

- Application đang chạy nên chưa có sự kiện kết thúc.
- Process dừng đột ngột, mất một phần cuối chưa được lưu.
- Collector chỉ nhận một phần bộ log rolling.
- History Server chưa đọc xong hoặc không có quyền/connector.
- Retention hoặc compaction đã bỏ một phần lịch sử chi tiết.
- Parser không hiểu phiên bản hoặc sự kiện mới.

Compaction event log có thể làm mất một số chi tiết; cần xem chính sách trước khi dùng lịch sử đó làm bằng chứng đầy đủ. [Lưu ý compaction của History Server](https://spark.apache.org/docs/latest/monitoring.html).

Không thấy failure trong bộ log thiếu không tương đương “không có failure”. Không có ApplicationEnd cũng không tự chứng minh process vẫn còn chạy; đối chiếu nguồn nền tảng.

### 7.7. Retention và quyền truy cập là một phần thiết kế

UI/status API có giới hạn giữ các đối tượng. Tăng retention có đánh đổi tài nguyên; giảm retention có thể làm mất khả năng xem chi tiết cũ. Không mặc định một UI sống lâu giữ mọi task vĩnh viễn.

Tổ chức cần quy định:

- Giữ raw, index và normalized history bao lâu cho mục đích nào.
- Cách bảo vệ log của incident đang điều tra.
- Khả năng truy xuất log archive khi cần.
- Quyền đọc UI/logs chứa SQL, literal, đường dẫn hoặc metadata nhạy cảm.
- Cách che dữ liệu khi chia sẻ một bản dẫn xuất.
- Ai chịu trách nhiệm khi collector/History Server mất khả năng đọc.

Không công khai UI chỉ để tiện debug. Không ghi secret vào job description, SQL comment hoặc custom metadata rồi mong một ảnh chụp màn hình không lộ là đủ.

## 8. Chuẩn hóa dữ liệu để phân tích mà không cộng trùng

### 8.1. Phân biệt metric workload và kết quả logic

Một task retry làm tăng lượng công việc đã thực hiện, nhưng không nhất thiết tăng số partition logic hay số dòng output được commit.

Nên giữ hai góc nhìn:

```text
Công việc đã thực hiện:
  các task attempt, gồm thành công/thất bại theo mục tiêu đo

Kết quả được chấp nhận:
  các task/output/commit cuối theo hợp đồng của Spark và sink
```

Không chỉ giữ attempt thành công nếu muốn điều tra tài nguyên lãng phí. Cũng không cộng rows/bytes từ mọi attempt rồi gọi đó là kích thước bảng cuối.

### 8.2. Một tình huống retry độc lập

Bỏ các giả định timeline của fixture chính và xét một stage khác, stage 300.0:

- Có 8 task logic.
- Bảy task thành công ở attempt đầu, mỗi attempt 20 giây.
- Task index 7 có attempt đầu lỗi sau 5 giây.
- Attempt sau của task index 7 thành công trong 20 giây.
- Không có speculative attempt, stage retry hoặc lỗi khác.

```text
Task logic: 8
Task attempt: 7 + 2 = 9
Attempt thành công: 8
Attempt không thành công: 1
Tổng duration các attempt: 7×20 + 5 + 20 = 165 task-giây
```

Không có đủ launch timeline để tính wall stage chỉ từ tổng 165. Không cộng ví dụ này vào 800 task-giây của fixture chính: đây là tình huống độc lập.

### 8.3. Khóa nối cần chứa attempt

Một bảng task_attempt chuẩn hóa có thể dùng:

```text
platform/application scope
application_id
application_attempt
stage_id
stage_attempt_id
task_id / task_index + attempt theo hợp đồng nguồn
```

task index có thể lặp giữa các stage/attempt. Executor ID cũng cần đi cùng application và khoảng vòng đời.

Để tính phân bố task thành công của một stage đã hoàn tất, xác định attempt nào được dùng và cách xử lý speculative attempts theo mục tiêu. Không chọn MAX(duration) của cùng index rồi gọi đó là task đã được chấp nhận.

### 8.4. SQL minh họa đọc lịch sử chuẩn hóa

SQL sau dùng PostgreSQL với bảng **do tổ chức tự thiết kế**, mỗi dòng là một task attempt đã dedup. Nó không truy vấn trực tiếp định dạng event log Spark:

```sql
SELECT
    application_id,
    application_attempt,
    stage_id,
    stage_attempt_id,
    COUNT(*) AS attempts_seen,
    COUNT(*) FILTER (WHERE outcome = 'success')
        AS success_attempts_seen,
    COUNT(*) FILTER (WHERE outcome <> 'success')
        AS other_attempts_seen,
    COUNT(duration_ms) AS attempts_with_duration,
    SUM(duration_ms) / 1000.0 AS task_seconds_seen
FROM observability.task_attempt
WHERE application_id = 'app-lab-912'
  AND application_attempt = '1'
  AND stage_id = 102
  AND stage_attempt_id = 0
GROUP BY
    application_id,
    application_attempt,
    stage_id,
    stage_attempt_id;
```

Với fixture chính, kỳ vọng 8 attempt đã thấy, đều success, đủ duration và tổng 300 task-giây. Đây là kỳ vọng của fixture; pipeline thực cần kiểm tra coverage để biết bộ record đã đủ.

outcome trong bảng minh họa phải được chuẩn hóa thành giá trị không NULL hoặc một trạng thái unknown rõ theo hợp đồng. Nếu còn NULL, điều kiện <> trong SQL có ngữ nghĩa ba giá trị và cần xử lý tương ứng.

SUM bỏ qua NULL không làm tổng trở nên đầy đủ. Giữ số bản ghi có metric và trạng thái thu thập, thay vì COALESCE mọi missing duration/bytes thành 0.

### 8.5. Metric có thể bị nhân qua phép nối

Nếu task_attempt được join với nhiều operator mapping hoặc nhiều event của cùng task, một dòng task có thể xuất hiện nhiều lần.

Trước khi sum:

- Kiểm tra grain đầu vào và khóa unique.
- Dùng mapping đúng phiên bản/application.
- Tổng hợp ở grain cần thiết trước khi join quan hệ nhiều-nhiều.
- Giữ metric operator khác metric task khi không có phép quy thuộc hợp lệ.

Không dùng DISTINCT trên cả bộ metric như một cách chữa chung: hai task khác nhau có thể có cùng duration/bytes, nhưng vẫn là hai công việc hợp lệ.


## 9. Một quy trình điều tra từ triệu chứng tới kiểm chứng

### 9.1. Đặt câu hỏi trước khi đổi cấu hình

Với SettlementJoin, câu hỏi đầu là:

> Vì sao SQL execution 42 mất 240 giây, và thay đổi nào có thể giảm thời gian mà giữ đúng output 12000000 dòng theo yêu cầu?

Câu hỏi này tốt hơn việc bắt đầu bằng “cần tăng bao nhiêu executor?”. Nó cho phép xem cả dữ liệu, kế hoạch, tài nguyên và bước ghi.

Ghi lại hiện tượng, giả thuyết, bằng chứng hiện có và phần còn thiếu. Không cần chọn một nguyên nhân duy nhất khi dữ kiện chưa đủ.

### 9.2. Đi từ SQL execution tới stage quan trọng

Trong fixture:

1. Xác nhận execution 42 thuộc đúng application/attempt, action ghi và snapshot.
2. Xem các job liên kết, không chọn job chỉ vì description gần giống.
3. Đọc timeline để thấy stage 102.0 chiếm 160 giây trong execution.
4. Mở chi tiết task của đúng stage attempt.
5. So duration và shuffle read theo phân bố, không chỉ tổng/mean.
6. Liên kết task 7 với executor E4, logs và nhánh kế hoạch.
7. Kiểm tra write/commit và validation riêng.

Stage 102.0 là nơi đáng ưu tiên trong fixture vì nó nằm trên đường nối tiếp và có phần đuôi rõ. Không cộng 160 vào 300 task-giây: hai số mô tả cùng stage theo cách khác nhau.

### 9.3. Dùng tín hiệu để chọn bằng chứng tiếp theo

| Tín hiệu đã thấy | Giả thuyết đáng kiểm tra | Bằng chứng cần thêm |
|---|---|---|
| Một task đọc nhiều hơn và chạy lâu | Partition/key hoặc record size lệch | Phân bố key/bytes/rows, mapping partition |
| Nhiều task cùng host chậm | Host, I/O, CPU hoặc contention | Task trên host khác, process/node metrics, events |
| Nhiều task có fetch wait cao | Chờ dữ liệu shuffle | Local/remote, source executor, disk/network, retries |
| Spill tăng ở một nhóm task | Working set lớn hơn điều kiện tài nguyên | Partition size, toán tử, memory/GC và disk |
| Khoảng trống trước task đầu | Chuẩn bị/metadata/cấp phát hoặc lập lịch | Driver logs, request/registered executor, platform queue |
| Output commit kéo dài | Sink/commit protocol hoặc lưu trữ | Connector logs/metric và trạng thái storage |
| Output rows tăng qua join | Key multiplicity hoặc phạm vi khác | Uniqueness, join type, snapshot và count theo khóa |

Mỗi hàng là đường điều tra, không phải phép suy nguyên nhân tự động. Có thể có nhiều nguyên nhân cùng lúc.

### 9.4. Các chỉ số dễ bị hiểu quá mức

- **Shuffle read:** tổng và phần local/remote có thể chứa nhau. Giữ cùng scope/attempt trước khi cộng.
- **Disk spill:** lượng dữ liệu tạm được ghi, không phải kích thước output cuối hoặc số RAM thiếu có thể lấy để tăng memory chính xác.
- **Memory spill và disk spill:** có thể phản ánh các biểu diễn khác nhau; không mặc định bằng nhau hoặc cộng thành một kích thước vật lý duy nhất.
- **Peak execution memory:** không phải đồng nghĩa toàn bộ heap/RSS của process.
- **Storage memory:** liên quan dữ liệu persist, không chứng minh tổng bộ nhớ process còn dư.
- **Task result size:** không phải kích thước bảng đích được task ghi.
- **Scan/SQL operator time:** cần biết cách tổng hợp, không mặc định mọi node duration cộng thành elapsed query.
- **CPU thấp toàn cụm:** có thể là ít task còn lại, chờ I/O hoặc thiếu task sẵn sàng; chưa tự chứng minh thiếu tài nguyên.

Khi chưa chắc, giữ tên trường/đơn vị nguồn và ghi câu hỏi cần xác minh thay vì đổi tên thành một chỉ số khác.

### 9.5. Phân biệt task chậm với task chờ chưa được chạy

Một stage có nhiều task không có nghĩa chúng đều bắt đầu cùng lúc. Hãy xem launch/finish timeline.

Trong fixture stage 101.0, bốn lượt task là phù hợp với 8 vị trí; task ở lượt sau không nhất thiết là lỗi vì bắt đầu muộn hơn.

Trong stage 102.0, mọi task bắt đầu cùng lúc nhưng task 7 kết thúc muộn. Đó là vấn đề khác với application chưa được cấp đủ executor.

Không suy scheduler delay của task là chính xác thời gian chờ hàng đợi YARN/Kubernetes của cả application. Hai tầng có ranh giới quan sát khác nhau.

### 9.6. Thay đổi có mục tiêu và xác minh trước/sau

Nếu bằng chứng xác nhận partition lệch, có thể xem cách phân vùng hoặc xử lý key phù hợp. Nếu bằng chứng chỉ ra sink chậm, thay số shuffle partition có thể chưa tác động đúng tầng.

Mỗi lần thử nên ghi:

```text
Giả thuyết và bằng chứng
Code/plan/config trước và sau
Input snapshot/cutoff
Application/attempt/execution được đo
Wall, task distribution, bytes/spill/retry theo cùng định nghĩa
Output grain/count/keys/đối soát nghiệp vụ
Trade-off tài nguyên, storage hoặc số file
Giới hạn và điều kiện quay lại cấu hình trước
```

Giả sử một bản ứng viên trên cùng snapshot được đo execution wall=174 giây, so với 240 giây ban đầu, và các kiểm tra output đã định nghĩa đều khớp.

```text
Giảm tuyệt đối = 240 - 174 = 66 giây
Giảm tương đối = 66 / 240 × 100 = 27.5%
```

Đây là kết quả quan sát cho lần thử đó. Chưa đủ để cam kết mọi run tiếp theo giảm 27.5% hoặc chi phí giảm cùng tỷ lệ.

Không so query cold scan với query đã cache rồi quy mọi lợi ích cho một sửa đổi SQL. Không bỏ các bước validation cần thiết để làm thời gian “đẹp hơn”.

### 9.7. Kết luận nên nói đúng mức bằng chứng

Một kết luận có giới hạn phù hợp fixture:

> Stage 102.0 tạo phần đuôi của execution. Task 7 đọc shuffle lớn hơn median 32 lần, duration lớn hơn 8 lần và có disk spill. Ưu tiên xác minh phân bố dữ liệu và working set của nhánh join/ghi; chưa có đủ bằng chứng quy nguyên nhân cho mạng hay một merchant cụ thể.

Không viết “đã xác nhận skew do merchant X” khi chưa thu phân bố key. Cũng không viết “E4 hỏng” chỉ vì task chậm chạy ở E4.

## 10. Thực hành nhỏ để tìm plan và execution của mình

### 10.1. Input và code tự chứa

Ví dụ PySpark dưới đây có 8 payment và 3 merchant. Nó chỉ giúp người học tìm execution, plan và các đối tượng UI.

Nó **không tái hiện** 100000000 dòng, 4 executor hoặc timeline 240 giây của fixture chẩn đoán.

```python
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = (
    SparkSession.builder
    .appName("UiPlanReadingDemo")
    .getOrCreate()
)

payments = spark.createDataFrame(
    [
        (1, "2026-12-12", "A", 100, "settled"),
        (2, "2026-12-12", "A", 200, "settled"),
        (3, "2026-12-12", "B", 50, "settled"),
        (4, "2026-12-12", "C", 400, "pending"),
        (5, "2026-12-12", "C", 300, "settled"),
        (6, "2026-12-12", "B", 60, "failed"),
        (7, "2026-12-12", "C", 20, "settled"),
        (8, "2026-12-11", "A", 90, "settled"),
    ],
    "payment_id long, business_date string, merchant_id string, "
    "amount_minor long, status string",
)

merchants = spark.createDataFrame(
    [
        ("A", "north"),
        ("B", "south"),
        ("C", "north"),
    ],
    "merchant_id string, region string",
)

report_small = (
    payments
    .filter(
        (F.col("business_date") == "2026-12-12")
        & (F.col("status") == "settled")
    )
    .join(merchants, on="merchant_id", how="inner")
    .select(
        "payment_id", "merchant_id", "region", "amount_minor"
    )
)

report_small.explain(mode="formatted")

# Chỉ 5 dòng kết quả trong input học tập.
small_rows = report_small.collect()
for row in sorted(small_rows, key=lambda r: r["payment_id"]):
    print(
        row["payment_id"], row["merchant_id"],
        row["region"], row["amount_minor"]
    )
```

Output đối chiếu:

```text
1 A north 100
2 A north 200
3 B south 50
5 C north 300
7 C north 20
```

Tổng amount_minor trong tập được chọn là 670 theo đơn vị nguyên của fixture nhỏ. Không gọi đó là tiền theo một currency thực nếu chưa định nghĩa đơn vị.

### 10.2. Cách quan sát có mục đích

Nếu môi trường đã có UI:

1. Chạy action nhỏ và ghi lại application ID/attempt, thời điểm.
2. Tìm execution liên quan tới collect đó.
3. Xem plan và liên kết job/stage thực tế.
4. So input sau filter/join với kết quả 5 dòng theo fixture.
5. Mở task/executor của một stage để hiểu grain.
6. Nếu đã cấu hình event logging trước đó, xem lại từ History Server sau khi ứng dụng kết thúc.

Số job/stage và join strategy có thể khác theo runtime/AQE. Không ép planner tạo SortMergeJoin chỉ để output khớp sơ đồ rút gọn.

Input ở đây là dữ liệu cục bộ nhỏ được chuyển thành DataFrame, nên scan node không nhất thiết giống Parquet/table production. Muốn học partition pruning của file phải dùng một bài thực hành nguồn file phù hợp, không suy từ ví dụ này.

Nếu dùng notebook có preview tự động, ghi nhận các execution do hiển thị tạo ra; đừng nhầm chúng với action đang điều tra.

### 10.3. Giữ và chia sẻ bằng chứng tối thiểu

Khi báo một vấn đề cho đồng đội, một gói bằng chứng nên có:

- Định danh application/attempt/execution và timezone.
- Revision, input scope và cấu hình liên quan.
- Plan đầy đủ đúng execution, cùng trạng thái initial/final nếu có.
- Stage attempt và bảng phân bố task quan trọng.
- Executor/platform failure reason nếu có.
- Liên kết event log/logs theo quyền cho phép.
- Kết quả validation, giả thuyết và phần chưa xác minh.

Ảnh chụp màn hình có thể hỗ trợ giải thích, nhưng nên giữ ID và nguồn dữ liệu để người khác kiểm tra. Cắt ảnh chỉ còn con số lớn mà mất tên metric/đơn vị/scope làm bằng chứng khó dùng.

## 11. Bài tập thực hành

Dùng duy nhất dữ kiện trong bài. Các tình huống retry và bản ứng viên là độc lập với các phần khác trừ khi đề nêu rõ. Không cần truy cập cluster thật.

### Bài 1 — Đọc timeline

Với fixture chính, tính wall application, SQL execution và tổng duration ba job. Giải thích chênh lệch.

Tính tổng task duration của ba stage và giải thích vì sao không bằng wall execution. Có thể gọi tổng task duration là CPU time hay chi phí tiền không?

### Bài 2 — Đọc phần đuôi stage

Với stage 102.0:

1. Tính mean, median duration và tỷ lệ max/median.
2. Tính tổng shuffle read, đổi sang GiB và tỷ lệ max/median.
3. Sau giây 110 còn bao nhiêu task chưa hoàn tất, kéo dài thêm bao lâu?
4. Nêu một kết luận có căn cứ và hai kết luận chưa đủ bằng chứng.
5. Tăng gấp đôi executor có tự bảo đảm task 7 giảm một nửa thời gian không?

### Bài 3 — Tránh cộng trùng metric

Task 7 có 4096 MiB shuffle read, gồm 3584 remote và 512 local. Một báo cáo cộng thành 8192 MiB rồi thêm 1536 MiB disk spill để báo “input 9728 MiB”.

Chỉ ra các phép cộng sai nghĩa. Disk spill có thể được dùng trực tiếp làm số RAM cần tăng không? Cần biết điều gì trước khi tổng hợp bytes qua task attempts?

### Bài 4 — Nối plan với execution

Trong plan rút gọn, tìm hai nguồn, điều kiện lọc, khóa join và vị trí exchange/sort.

Vì sao không được gọi toàn bộ 160 giây stage 102.0 là join time thuần? Vì sao chỉ thấy filter trong plan chưa đủ để chứng minh đã bỏ mọi file ngoài ngày cần đọc?

Một màn hình explain trước action và một màn hình final adaptive plan khác số partition. Cần kiểm tra gì trước khi kết luận code bị thay đổi?

### Bài 5 — Lịch sử bị thiếu

Application đã kết thúc nhưng live UI cũ không mở được. History Server không thấy run mong đợi; collector báo chỉ có một phần log rolling và không có kết thúc.

Nêu thứ tự kiểm tra, các trạng thái cần phân biệt và bằng chứng bổ sung. Có thể kết luận application vẫn đang chạy hoặc không có failure chỉ từ tình trạng này không?

Cần bật và chuẩn bị những gì để cải thiện khả năng xem lại ở các run sau?

### Bài 6 — Task attempt và retry

Dùng tình huống stage 300.0 ở mục 8.2. Tính số task logic, attempt, attempt thành công và tổng duration.

Collector ingest lại nguyên bộ sự kiện lần nữa. Các số có được tăng gấp đôi không? Nêu khóa và cách chống trùng hợp lý.

Nếu cùng task index có hai attempt, vì sao không chỉ chọn attempt duration lớn nhất làm “kết quả cuối”?

### Bài 7 — Điều tra và so sánh bản ứng viên

Viết ba bước đầu để điều tra execution 42 và ba loại bằng chứng kiểm tra giả thuyết partition lệch.

Bản ứng viên cùng scope được đo 174 giây, bản gốc 240 giây. Tính mức giảm tuyệt đối/tương đối. Nêu các điều kiện cần giữ và điều chưa thể cam kết chỉ từ một lần đo.

### Bài 8 — Ghi kết luận và hồ sơ bàn giao

Soạn một kết luận ngắn cho fixture chính, phân biệt quan sát và giả thuyết. Liệt kê thông tin đủ để đồng đội tra đúng execution/stage/task.

Sau đó nêu cách xác minh bản thực hành nhỏ trả đúng 5 dòng mà không đòi số job/stage phải giống fixture lớn. Một application success có đủ để công bố báo cáo nghiệp vụ không?

## 12. Hướng dẫn tự đối chiếu

### Bài 1

```text
Application wall = 300 giây
SQL execution wall = 260 - 20 = 240 giây
Tổng job duration = 10 + 60 + 160 = 230 giây
Hoàn tất ghi/commit bên trong execution = 10 giây
Ngoài execution, bên trong application = 20 + 40 = 60 giây

Tổng task duration = 20 + 480 + 300 = 800 task-giây
```

Chênh lệch có thể giải thích theo các khoảng không chồng lấp đã cho riêng cho fixture. Không áp dụng cách cộng đó khi timeline thực có chồng lấp/reuse/retry khác.

Task chạy song song nên tổng duration khác wall. Task duration không phải CPU time; muốn tính tiền cần nguồn usage/billing và phương pháp quy thuộc phù hợp.

### Bài 2

```text
Tổng duration = 300 giây
Mean = 300 / 8 = 37.5 giây
Median = 20 giây
Max/median duration = 160 / 20 = 8

Shuffle read = 7×128 + 4096 = 4992 MiB
4992 / 1024 = 4.875 GiB
Max/median shuffle read = 4096 / 128 = 32

Từ giây 110 tới 250:
  còn 1 task chưa xong, kéo dài thêm 140 giây
```

Có thể kết luận phần đuôi gắn với task 7 có lượng shuffle read và duration lớn hơn các task khác.

Chưa đủ kết luận mạng hỏng, E4 hỏng hoặc một merchant cụ thể là nguyên nhân. Cần phân bố key/record/partition và đối chiếu host/metric khác.

Thêm executor không tự chia một task đang có thành hai task; không bảo đảm giảm một nửa thời gian.

### Bài 3

4096 đã bằng 3584+512; cộng cả ba nhân đôi lượng read. Disk spill là loại metric khác, không phải dữ liệu nguồn mới để cộng thành “input”.

Disk spill không trực tiếp bằng số RAM thiếu. Cần xem toán tử, working set, concurrency, phân vùng và cơ chế memory/disk; không có công thức tăng memory chính xác chỉ từ một số spill.

Trước tổng hợp bytes phải biết scope, đơn vị, local/remote có nằm trong tổng không, record đã dedup chưa, tính cả failure/speculation hay chỉ output được chấp nhận và coverage có đủ không.

### Bài 4

Hai nguồn là payments và merchants snapshot. Fact lọc ngày 2026-12-12/status settled; join inner theo merchant_id; cả hai nhánh có exchange theo merchant_id và sort theo khóa.

Stage 102.0 còn chứa đọc shuffle, sort và ghi. Stage duration chưa tách riêng join. Cần operator/task/sink metric và các bằng chứng khác để quy thời gian.

Filter trong cây không tự chứng minh partition/file pruning. Phải xem nguồn, partition metadata, trường filter/scan trong plan và metric runtime.

Với adaptive plan, kiểm tra đúng application/execution, runtime/config, input/statistics và trạng thái initial/final. AQE có thể thay phân vùng mà code không đổi.

### Bài 5

Trước hết xác nhận application/attempt/ID và trạng thái ở nền tảng; live UI không còn sau kết thúc là điều có thể xảy ra.

Sau đó kiểm tra event logging có bật từ đầu không, đúng log prefix/bộ rolling không, quyền/connector/codec, độ trễ đọc của History Server và trạng thái collector. Giữ log partial và đánh dấu incomplete thay vì tạo lịch sử rỗng.

Không có sự kiện kết thúc không tự chứng minh còn chạy; không thấy failure trong log thiếu không chứng minh không có failure. Đối chiếu driver/executor logs và platform final/exit events.

Run sau cần cấu hình event logging trước SparkContext, storage dùng chung có quyền đúng, History Server đọc đúng vị trí, index provenance, retention/collection monitoring và kiểm tra khả năng đọc lại.

### Bài 6

Có 8 task logic, 9 attempt, 8 attempt thành công, 1 attempt không thành công và tổng 165 task-giây.

Ingest lại cùng sự kiện không được làm các số gấp đôi. Upsert/dedup bằng application/attempt, stage/attempt và task identity/attempt theo hợp đồng nguồn; giữ event ID/sequence nếu nguồn có và phù hợp.

Attempt lâu nhất có thể là attempt thất bại hoặc speculative attempt không được chấp nhận. Kết quả cuối phải theo trạng thái và giao thức thực thi/commit, không theo MAX duration.

Fixture không có launch timeline đủ để suy wall stage từ 165.

### Bài 7

Ba bước đầu hợp lý:

1. Xác nhận đúng application/attempt/execution, action và input scope.
2. Xem liên kết job/stage cùng timeline để chọn stage 102.0.
3. Đọc phân bố task và nối task 7 tới executor/plan, giữ attempt đúng.

Bằng chứng cho giả thuyết lệch: phân bố merchant_id/NULL/default keys; rows/bytes theo partition và kích thước record; đối chiếu task trên host khác cùng spill/GC/I/O/sink.

```text
Giảm tuyệt đối = 66 giây
Giảm tương đối = 27.5%
```

Giữ snapshot, kết quả nghiệp vụ, action, runtime/tài nguyên và trạng thái cache có thể so sánh; ghi khác biệt plan/config rõ.

Một lần đo chưa cam kết phần đuôi thời gian production, lợi ích mọi input hoặc giảm tiền cùng tỷ lệ. Cần quan sát workload phù hợp và kiểm tra output/chi phí theo định nghĩa.

### Bài 8

Ví dụ kết luận:

> Stage 102.0 tạo phần đuôi execution 42. Task 7 đọc 4096 MiB shuffle, gấp median 32 lần, và chạy 160 giây, gấp median 8 lần; task đó có 1536 MiB disk spill. Ưu tiên xác minh phân bố dữ liệu và working set. Chưa đủ bằng chứng kết luận lỗi mạng hoặc lỗi host E4.

Hồ sơ cần run/application/attempt/execution IDs, stage/task attempt, executor/host, timestamp/timezone, revision, input scope, config, plan initial/final, metric definitions, log references, trạng thái coverage và validation output.

Bản nhỏ đối chiếu ID 1,2,3,5,7 cùng merchant/region/amount; tổng amount_minor=670. Xem execution thực tế nhưng không ép số job/stage/join strategy giống fixture lớn.

Application success là bằng chứng thực thi theo cơ chế nguồn, chưa đủ để publication nghiệp vụ. Cần kiểm tra completeness, khóa/cardinality, input scope, output commit và tiêu chí chấp thuận.

## 13. Phạm vi của ví dụ

Bài sử dụng telemetry và plan rút gọn để luyện cách đọc bằng chứng. Code và cấu hình minh họa chưa được thực thi trên cluster thật trong quá trình viết.

Khi áp dụng, kiểm tra phiên bản Spark, dịch vụ/nền tảng, schema log và định nghĩa metric thực tế. Giữ quan sát tách khỏi giả thuyết, và xác minh cả hiệu năng lẫn tính đúng dữ liệu trước khi chấp nhận thay đổi.
