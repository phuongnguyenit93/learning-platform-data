# Vai trò Apache Arrow, DataFusion, Parquet và object storage

> **Chương:** Bộ máy InfluxDB 3  
> **Phạm vi:** Hiểu bốn thành phần nền tảng của InfluxDB 3: Arrow làm định dạng cột trong bộ nhớ và giao thức trao đổi; DataFusion thực thi truy vấn; Parquet là định dạng lưu trữ cột trên đĩa trong Parquet storage engine; object storage giữ dữ liệu bền vững và hỗ trợ mở rộng dung lượng. Bài cũng phân biệt Parquet engine của InfluxDB 3 Core/Enterprise cũ với storage engine nâng cấp của Enterprise từ 3.11+.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt vai trò của Apache Arrow, Apache DataFusion, Apache Parquet và object storage.
2. Giải thích vì sao Arrow phù hợp với dữ liệu trung gian trong bộ nhớ và truyền kết quả giữa các tiến trình/ngôn ngữ.
3. Mô tả DataFusion là query engine xây trên Arrow, thực hiện SQL/InfluxQL thông qua lập kế hoạch, tối ưu và thực thi.
4. Hiểu Parquet tổ chức dữ liệu thành row groups, column chunks và pages; vì sao định dạng này phù hợp lưu trữ phân tích.
5. Giải thích object storage lưu file dữ liệu và các metadata/object cần thiết, trong khi catalog quản lý schema và vị trí partition.
6. Theo dõi luồng ghi, WAL, query availability, persistence, compaction và cache trong InfluxDB 3 Core.
7. Theo dõi luồng đọc từ catalog/object storage qua DataFusion tới kết quả Arrow.
8. Phân biệt InfluxDB 3 Core luôn dùng Parquet với InfluxDB 3 Enterprise có storage engine nâng cấp từ 3.11+.
9. Nhận biết những yêu cầu nhất quán của object store và các lỗi vận hành thường gặp.

## 2. Bức tranh tổng thể: bốn thành phần, bốn vai trò

InfluxDB 3 được xây dựng bằng Rust trên nền Apache Arrow và Apache DataFusion. Trong kiến trúc Parquet storage engine, dữ liệu được lưu thành các file Parquet trong object storage; khi truy vấn, DataFusion sử dụng Arrow để xử lý các batch dữ liệu dạng cột.

| Thành phần | Vai trò chính | Câu hỏi mà nó trả lời |
|---|---|---|
| **Apache Arrow** | Chuẩn biểu diễn dữ liệu dạng cột trong bộ nhớ và trao đổi dữ liệu | Các cột/record được biểu diễn ra sao để nhiều thư viện xử lý hiệu quả? |
| **Apache DataFusion** | Bộ máy lập kế hoạch, tối ưu và thực thi truy vấn | Câu SQL/InfluxQL được biến thành các thao tác đọc, lọc, join, aggregate như thế nào? |
| **Apache Parquet** | Định dạng file dữ liệu dạng cột, có encoding và compression | Dữ liệu lịch sử được tổ chức trên đĩa/object storage ra sao để đọc có chọn lọc? |
| **Object storage** | Hạ tầng lưu trữ object bền vững, có thể mở rộng | Các file dữ liệu và object phục vụ catalog/WAL được giữ ở đâu? |

Các thành phần bổ trợ cho nhau nhưng không thay thế nhau:

- Arrow không phải query engine và không phải mặc định là định dạng file lịch sử của InfluxDB.
- DataFusion không phải nơi lưu dữ liệu lâu dài; nó thực thi query trên các nguồn dữ liệu.
- Parquet không phải ngôn ngữ truy vấn và không tự xử lý SQL.
- Object storage không hiểu measurement, field hay SQL; InfluxDB quản lý schema, partition và cách đọc/ghi object.

### 2.1. Sơ đồ kiến trúc khái niệm

~~~mermaid
flowchart TB
    W["Telegraf / SDK / Producer"] --> L["Line protocol / Write API"]
    L --> V["Validate + write buffer"]
    V --> WAL["WAL trên object storage"]
    WAL --> R["Queryable buffer / recent data"]
    R --> P["Persistence + compaction"]
    P --> PQ["Parquet files"]
    PQ --> OBJ["Object storage"]
    OBJ --> CAT["Catalog: schema + partition locations"]
    Q["SQL / InfluxQL query"] --> DF["DataFusion: plan + optimize + execute"]
    CAT --> DF
    R --> DF
    OBJ --> DF
    DF --> AR["Arrow RecordBatches"]
    AR --> OUT["Arrow Flight / client / query result"]
~~~

Đây là sơ đồ khái niệm của đường đi dữ liệu trong Parquet storage engine. Thành phần triển khai cụ thể và vị trí của catalog khác nhau giữa Core, Enterprise và các dịch vụ Clustered/Cloud; phần dưới sẽ phân biệt những điểm này.

## 3. Apache Arrow: định dạng cột trong bộ nhớ

Apache Arrow là một chuẩn dữ liệu cột trong bộ nhớ, độc lập ngôn ngữ. Nó định nghĩa schema, kiểu dữ liệu, layout của các arrays và cách trao đổi dữ liệu bằng Arrow IPC. Các thư viện Rust, Python, Java, C++ và nhiều ngôn ngữ khác có thể làm việc với cùng một biểu diễn dữ liệu.

### 3.1. Vì sao cần định dạng cột trong bộ nhớ?

Giả sử một query trả 1 triệu điểm đo với các cột:

| time | device_id | temperature_c | humidity_pct |
|---|---|---:|---:|
| 10:00:00 | s17 | 28.6 | 61.5 |
| 10:00:01 | s17 | 28.7 | 61.4 |
| 10:00:02 | s17 | 28.8 | 61.2 |

Nếu biểu diễn theo từng row, thao tác tính trung bình nhiệt độ phải đi qua từng record và truy cập trường nhiệt độ của từng record. Với biểu diễn cột, các giá trị của **temperature_c** nằm trong một array liên tục theo cột. Bộ máy có thể xử lý một batch giá trị cùng kiểu bằng các thao tác vectorized.

Arrow cung cấp:

- **Columnar arrays:** dữ liệu của một cột được biểu diễn thành array có kiểu xác định.
- **Schema:** tên cột, kiểu dữ liệu, nullability và metadata.
- **RecordBatch:** một lát dữ liệu gồm nhiều arrays có cùng số hàng.
- **RecordBatchReader/stream:** cách đọc hoặc chuyển các batch tuần tự thay vì buộc nạp toàn bộ kết quả cùng lúc.
- **Arrow IPC:** giao thức tuần tự hóa schema và record batches để truyền giữa tiến trình hoặc qua mạng.

### 3.2. RecordBatch là đơn vị trao đổi quan trọng

Một RecordBatch có schema chung và các cột có cùng số lượng phần tử:

~~~text
Schema:
  time: timestamp[ns]
  device_id: utf8
  temperature_c: float64
  humidity_pct: float64

RecordBatch:
  time            [10:00:00, 10:00:01, 10:00:02]
  device_id       [s17, s17, s17]
  temperature_c   [28.6, 28.7, 28.8]
  humidity_pct    [61.5, 61.4, 61.2]
~~~

RecordBatch là một phần dữ liệu hữu hạn. Một kết quả lớn có thể được phát ra thành nhiều RecordBatches. Cách này giúp pipeline xử lý streaming, giảm nhu cầu giữ toàn bộ kết quả trong RAM và hỗ trợ song song hóa.

### 3.3. Arrow giúp giảm chi phí chuyển đổi dữ liệu

Nếu query engine, client library và công cụ phân tích cùng hỗ trợ Arrow, dữ liệu có thể được chuyển giao theo schema và buffers chuẩn thay vì mỗi thành phần phải chuyển qua một cấu trúc bảng riêng. Arrow IPC/Flight hỗ trợ truyền dữ liệu dạng batch; các API chia sẻ bộ nhớ trong cùng tiến trình có thể giảm sao chép khi implementation hỗ trợ.

Không nên hiểu “zero-copy” là mọi đường đi dữ liệu đều không sao chép. Đọc Parquet vẫn phải đọc, giải mã và chuyển các cột cần thiết thành biểu diễn có thể xử lý; filter, cast, sort hoặc aggregate cũng có thể tạo buffers/kết quả mới.

### 3.4. Arrow trong đường trả kết quả InfluxDB 3

InfluxDB 3 Core hỗ trợ client libraries và Flight clients dùng giao thức Flight+gRPC để chạy SQL hoặc InfluxQL và nhận kết quả ở Arrow in-memory format. Với một số HTTP API tương thích v1, InfluxQL có thể trả JSON thay vì Arrow.

Ví dụ luồng kết quả:

1. Client gửi query SQL qua Flight request.
2. InfluxDB thực thi query.
3. Server gửi schema áp dụng cho stream.
4. Server gửi các RecordBatch chứa kết quả.
5. Client đọc batch tuần tự và có thể chuyển thành pyarrow.Table, DataFrame hoặc xử lý từng chunk tùy thư viện.

Điều này hữu ích cho pipeline analytics và ứng dụng cần xử lý dữ liệu lớn bằng Python/Rust/Java mà không phải parse một payload JSON lớn thành từng object.

## 4. Apache DataFusion: bộ máy truy vấn

Apache DataFusion là query engine được viết bằng Rust và sử dụng Arrow làm định dạng dữ liệu trong bộ nhớ. DataFusion cung cấp SQL, DataFrame API, optimizer và execution engine vectorized, đa luồng, streaming; hỗ trợ đọc Parquet cùng các nguồn dữ liệu khác.

Trong InfluxDB 3, Querier sử dụng DataFusion để thực thi SQL và InfluxQL. InfluxData mở rộng DataFusion với các chức năng dành riêng cho dữ liệu chuỗi thời gian.

### 4.1. DataFusion thực hiện những việc gì?

Một truy vấn như:

~~~sql
SELECT
    device_id,
    avg(temperature_c) AS avg_temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm'
GROUP BY device_id;
~~~

được xử lý qua các giai đoạn khái niệm:

1. **Parse:** phân tích cú pháp SQL thành cấu trúc truy vấn.
2. **Logical planning:** xác định table, cột, biểu thức, filter, group và aggregate.
3. **Optimization:** đơn giản hóa biểu thức, đẩy filter/projection xuống gần nguồn, chọn cách phân phối và thực hiện phù hợp.
4. **Physical planning:** tạo các execution nodes cụ thể như scan, filter, aggregate, repartition.
5. **Execution:** đọc batch, áp dụng biểu thức, tổng hợp và phát kết quả.

### 4.2. Logical plan và physical plan

Logical plan mô tả ý nghĩa truy vấn:

~~~text
Projection: device_id, AVG(temperature_c)
  Aggregate: groupBy=[device_id]
    Filter: time >= ... AND site = 'hcm'
      TableScan: factory_metrics
~~~

Physical plan mô tả các bước engine dự định chạy:

~~~text
ProjectionExec
  AggregateExec: Final
    RepartitionExec: Hash(device_id)
      AggregateExec: Partial
        ParquetExec: projection=[time, site, device_id, temperature_c]
~~~

Đây là ví dụ minh họa, không phải output cố định cho mọi release. Plan thực tế phụ thuộc sản phẩm, dữ liệu, partition, optimizer và trạng thái ingest.

### 4.3. Vì sao DataFusion phù hợp với workload chuỗi thời gian?

- **Column projection:** chỉ đọc các cột query cần.
- **Predicate pushdown:** đưa điều kiện lọc xuống scan khi nguồn hỗ trợ.
- **Vectorized execution:** thực hiện biểu thức trên arrays/batches thay vì xử lý từng row bằng vòng lặp ứng dụng.
- **Parallel execution:** chia scan/aggregate thành các partitions khi phù hợp.
- **Streaming:** chuyển batch giữa các operator để tránh phải giữ toàn bộ input trong bộ nhớ.
- **Query optimizer:** sắp xếp và biến đổi plan để giảm dữ liệu trung gian và chi phí xử lý.

Những khả năng này không đảm bảo mọi query đều nhanh. Một query time range quá rộng, lọc không chọn lọc, join cardinality lớn hoặc sort tập dữ liệu lớn vẫn có thể tốn nhiều I/O, CPU và memory.

### 4.4. DataFusion không phải storage engine

DataFusion biết cách lập kế hoạch và thực thi query trên các table providers/data sources. Trong InfluxDB 3, phần InfluxDB-specific storage và catalog xác định dữ liệu nằm ở partition/object nào, cách đọc các batch mới ingest và cách xử lý dữ liệu đã persist.

Do đó:

- DataFusion không tự quyết định retention policy của bucket.
- DataFusion không phải nơi lưu Parquet lâu dài.
- DataFusion không thay thế catalog hoặc compactor.
- DataFusion không phải một database độc lập được cài thêm cạnh InfluxDB; nó là thành phần query engine tích hợp trong InfluxDB 3.

## 5. Apache Parquet: định dạng file cột cho lưu trữ

Parquet là định dạng file dữ liệu dạng cột, tối ưu cho lưu trữ và đọc phân tích. Trong Parquet storage engine của InfluxDB 3, các điểm dữ liệu được persist thành Parquet files trong object storage.

Parquet và Arrow cùng dùng mô hình cột nhưng phục vụ các giai đoạn khác nhau:

| Đặc điểm | Arrow | Parquet |
|---|---|---|
| Mục đích chính | Xử lý và trao đổi dữ liệu trong bộ nhớ | Lưu trữ dữ liệu trên đĩa/object storage |
| Biểu diễn | Arrays và RecordBatches | Files, row groups, column chunks, pages |
| Nén/encoding | Tối ưu thao tác trong memory; có thể dùng dictionary/run-end encoding | Nhiều encoding và compression nhằm giảm dung lượng |
| Truy cập | Đọc/ghi arrays và batch trong ứng dụng | Đọc metadata rồi chỉ đọc các column chunks/pages cần thiết |
| Vòng đời | Query execution, intermediate results, client transport | Persistence, compaction, long-term storage, interchange |

Arrow và Parquet bổ sung cho nhau: file Parquet được đọc/giải mã thành các arrays/RecordBatches để engine xử lý trong bộ nhớ.

### 5.1. Cấu trúc file Parquet

Một file Parquet có cấu trúc phân cấp:

~~~text
Parquet file
├── File metadata / schema
├── Row group 0
│   ├── Column chunk: time
│   │   ├── Page 0
│   │   └── Page 1
│   ├── Column chunk: device_id
│   └── Column chunk: temperature_c
├── Row group 1
│   ├── Column chunk: time
│   ├── Column chunk: device_id
│   └── Column chunk: temperature_c
└── Footer metadata
~~~

- **Row group:** nhóm hàng theo chiều ngang. Mỗi row group có một column chunk cho mỗi cột.
- **Column chunk:** vùng dữ liệu của một cột trong một row group; các chunks của cột được lưu liên tiếp trong file.
- **Page:** đơn vị dữ liệu nhỏ hơn trong column chunk, có thể được encode và compress.
- **File metadata/footer:** chứa schema và vị trí các column chunks/row groups để reader xác định phần cần đọc.

### 5.2. Vì sao columnar storage giảm I/O?

Giả sử bảng có 80 fields nhưng dashboard chỉ cần time, device_id và temperature_c. Reader có thể đọc metadata để tìm các column chunks tương ứng, sau đó bỏ qua các cột không cần.

Nếu query còn có điều kiện thời gian/tag, thống kê min/max hoặc metadata của row groups/pages có thể giúp reader bỏ qua các vùng không thể chứa kết quả phù hợp. Mức pruning thực tế phụ thuộc file layout, statistics, predicate, engine và version.

Parquet cũng hỗ trợ encoding/compression theo kiểu dữ liệu. Điều này giảm bytes lưu trữ và I/O; đổi lại, khi query đọc dữ liệu, các pages cần thiết vẫn phải được giải nén/giải mã trước khi xử lý trong Arrow.

### 5.3. Vai trò của compaction

Một partition có thể tạo ra nhiều file Parquet nhỏ trong quá trình ingest. Compactor gộp và tối ưu các file/partition, nén dữ liệu, sắp xếp lại layout và cập nhật vị trí file trong catalog.

Compaction giúp:

- Giảm số file nhỏ cần mở trong query.
- Tạo các vùng dữ liệu thuận lợi cho scan và compression.
- Loại bỏ dữ liệu hết hạn hoặc đã bị xóa theo cơ chế sản phẩm.
- Cải thiện tính nhất quán của layout lưu trữ.

Compaction là công việc nền có chi phí CPU, memory và I/O. Nếu compactor không theo kịp ingest, số file và vùng overlap có thể tăng, làm query tốn thêm công việc mở file, merge hoặc deduplicate.

## 6. Object storage: nơi lưu dữ liệu bền vững

Object storage lưu dữ liệu dưới dạng objects được định danh bằng key trong bucket/container. InfluxDB 3 có thể dùng:

- Amazon S3.
- Google Cloud Storage.
- Azure Blob Storage.
- MinIO qua S3-compatible API.
- Local filesystem/object store file trong một số cấu hình triển khai.

Object storage tách dung lượng dữ liệu khỏi ổ đĩa cục bộ của query/ingest node. Nó hỗ trợ mở rộng dung lượng, chia sẻ dữ liệu giữa các node và dùng các lớp lưu trữ cloud phù hợp với vận hành.

### 6.1. Object storage chứa những gì?

Trong Parquet storage engine, object storage có thể chứa:

- Parquet files chứa dữ liệu chuỗi thời gian đã persist.
- WAL objects hoặc các objects liên quan tới durability của dữ liệu mới.
- Metadata/log objects của catalog tùy sản phẩm.
- Các objects phục vụ compaction và trạng thái lưu trữ.

Không phải mọi object đều là Parquet. WAL và catalog metadata có vai trò khác với file dữ liệu phân tích.

### 6.2. Object store và catalog là hai khái niệm khác nhau

**Object store** giữ bytes của các objects. **Catalog** giữ metadata để InfluxDB biết:

- Database/table nào tồn tại.
- Schema và các cột/kiểu dữ liệu.
- Partition nào chứa dữ liệu theo thời gian.
- File/object nào thuộc partition và cần đọc ở query.
- Vị trí dữ liệu sau compaction hoặc migration.

Catalog không thay thế dữ liệu trong object storage; object storage cũng không tự hiểu schema/measurement nếu không có metadata và logic của InfluxDB.

Kiến trúc catalog cụ thể phụ thuộc sản phẩm. Ví dụ, tài liệu Clustered mô tả Catalog store là cơ sở dữ liệu quan hệ tương thích PostgreSQL cùng Catalog service để cache/quản lý truy cập. InfluxDB 3 Core có yêu cầu object store riêng, trong đó object store là source of truth cho catalog state. Không áp dụng mô hình catalog của Clustered cho mọi bản Core hoặc Enterprise.

### 6.3. Yêu cầu nhất quán của object store trong InfluxDB 3 Core

Tài liệu Core quy định object store phải cung cấp ít nhất các semantics:

1. **Strong read-after-write:** GET ngay sau PUT thành công phải thấy object vừa ghi.
2. **Strong list-after-write:** LIST ngay sau PUT thành công phải bao gồm key vừa tạo.
3. **Conditional PUT / PUT-if-not-exists:** các lần tạo đồng thời cùng key phải được serialize; một lần thành công, lần còn lại nhận AlreadyExists.

Các semantics này đặc biệt quan trọng với catalog log writes. Object store eventual-consistent không đáp ứng có thể gây catalog split-brain, stale reads khi node khởi động hoặc cảnh báo trạng thái node không mong muốn.

Không chọn object storage chỉ vì nó hỗ trợ API S3. Hãy xác nhận semantics thực tế của backend, cấu hình consistency, versioning/retention và cách backup phù hợp với tài liệu của sản phẩm.

## 7. Luồng ghi trong InfluxDB 3 Core: từ write request đến Parquet

Tài liệu durability của InfluxDB 3 Core mô tả các giai đoạn ghi sau. Các chu kỳ thời gian dưới đây là **default hiện hành trong tài liệu Core**, có thể thay đổi theo cấu hình và release:

### 7.1. Validate và write buffer

1. Producer gửi point qua write API/line protocol.
2. InfluxDB xác thực cú pháp, schema và kiểu dữ liệu.
3. Dữ liệu hợp lệ được đưa vào write buffer trong memory.
4. Điểm không hợp lệ hoặc không tương thích schema bị từ chối theo response của write API.

Nếu cấu hình **no_sync=true**, server có thể trả xác nhận write trước khi dữ liệu được persist theo WAL; đây là trade-off về độ trễ và durability. Với mặc định **no_sync=false**, response chờ WAL persistence theo hướng dẫn Core.

### 7.2. WAL persistence

Theo default tài liệu Core, write buffer được flush xuống Write-Ahead Log (WAL) khoảng mỗi giây. WAL được persist trong object storage để bảo vệ dữ liệu khi service bị gián đoạn.

WAL là bản ghi bền vững của các write mới, chưa phải file Parquet đã được compact để lưu trữ phân tích dài hạn.

### 7.3. Query availability

Sau khi WAL persistence hoàn tất, dữ liệu được đưa vào queryable buffer để query đọc được. Theo default tài liệu Core, server giữ tối đa khoảng 900 WAL files (tương đương khoảng 15 phút dữ liệu) trong buffer.

Điều này giải thích vì sao query có thể thấy dữ liệu mới ingest trước khi dữ liệu đó được ghi thành Parquet file.

### 7.4. Persistence thành Parquet

Theo default hiện hành, khoảng mỗi 10 phút, InfluxDB 3 Core persist phần dữ liệu cũ hơn từ queryable buffer thành Parquet files trong object storage; phần dữ liệu gần nhất (default khoảng 5 phút) tiếp tục nằm trong memory.

Quá trình chuyển dữ liệu sang Parquet sử dụng memory pool cấu hình cho việc encode/persist. Workload write-heavy cần đủ memory cho ingest, query và persistence.

### 7.5. Cache Parquet

Các Parquet files mới persist có thể được cache trong memory. Query đọc lại dữ liệu gần đây có thể lấy từ cache, giảm số lần truy cập object storage.

Sơ đồ rút gọn:

~~~mermaid
flowchart LR
    A["Write request"] --> B["Validate + memory buffer"]
    B --> C["WAL flush (default ~1s)"]
    C --> D["Queryable buffer"]
    D --> E["Query đọc được dữ liệu mới"]
    D --> F["Parquet persistence (default ~10m)"]
    F --> G["Object storage"]
    G --> H["Parquet cache"]
    H --> I["Query đọc lại nhanh hơn"]
~~~

Không hiểu các mốc 1 giây/10 phút/5 phút là cam kết SLA hoặc hằng số cố định. Chúng là default trong tài liệu Core và cần kiểm tra cấu hình/version thực tế.

## 8. Luồng đọc: từ SQL/InfluxQL đến Arrow RecordBatches

Trong kiến trúc Parquet storage engine, query thường đi qua các bước:

1. Client gửi SQL hoặc InfluxQL đến query endpoint/Flight service.
2. Querier dùng DataFusion parse và tạo logical/physical plan.
3. Catalog cung cấp schema và partition locations phù hợp với table/time range.
4. Query đọc dữ liệu mới từ ingester/queryable buffer để không bỏ sót dữ liệu chưa persist.
5. Query đọc Parquet files từ object storage hoặc cache.
6. DataFusion thực thi scan, projection, filter, aggregate, join, sort và các operator khác.
7. InfluxDB hợp nhất các nguồn dữ liệu cần thiết, xử lý deduplication khi có overlap theo semantics của engine.
8. Kết quả được phát thành Arrow RecordBatches cho Flight clients; các HTTP interface khác có thể trả định dạng khác như JSON.

### 8.1. Projection và predicate giúp tránh đọc thừa

Ví dụ:

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'hcm';
~~~

Query chỉ yêu cầu ba cột và một khoảng thời gian/tag cụ thể. DataFusion và Parquet reader có thể tận dụng projection/filter pushdown cùng metadata của file để giảm số cột, row groups hoặc pages phải đọc nếu plan và file layout hỗ trợ.

Ngược lại, **SELECT *** trên table rộng có thể buộc reader lấy nhiều column chunks không cần thiết. Time range quá rộng làm tăng số partition/file có khả năng phải xét.

### 8.2. Vì sao query phải xem cả dữ liệu mới và dữ liệu đã persist?

Nếu chỉ đọc Parquet, các điểm vừa ingest có thể chưa xuất hiện vì chúng còn nằm trong WAL/queryable buffer. Nếu chỉ đọc buffer, lịch sử đã persist sẽ thiếu.

Querier cần phối hợp dữ liệu mới và file đã persist để trả kết quả nhất quán. Khi các nguồn có time ranges overlap, engine có thể phải merge/deduplicate theo quy tắc series key và timestamp.

## 9. Vì sao Arrow, DataFusion, Parquet và object storage phối hợp tốt?

| Vấn đề | Thành phần giải quyết | Cơ chế |
|---|---|---|
| Xử lý nhiều giá trị cùng kiểu hiệu quả | Arrow | Arrays/RecordBatches dạng cột, thuận lợi cho vectorized processing |
| Thực thi SQL/InfluxQL | DataFusion | Parse, optimize, plan và chạy operators |
| Lưu lịch sử với dung lượng hiệu quả | Parquet | Column chunks, encoding, compression và metadata |
| Mở rộng dung lượng và chia sẻ dữ liệu | Object storage | Lưu objects độc lập với local disk của query node |
| Tìm file/partition phù hợp | Catalog | Schema, partition và object locations |
| Tối ưu file sau ingest | Compactor | Gộp/encode/compress và cập nhật catalog |

Một query có thể chỉ cần một cột từ một vài partitions. DataFusion lập kế hoạch; catalog xác định các partitions; Parquet reader lấy column chunks cần thiết từ object storage; dữ liệu được giải mã thành Arrow batches; DataFusion thực thi aggregate/filter; client nhận kết quả qua Arrow Flight hoặc API phù hợp.

## 10. Ranh giới theo sản phẩm và phiên bản: Parquet không còn là định dạng duy nhất ở mọi bản InfluxDB 3

Đây là điểm cần xác nhận trước khi đọc log, kiểm tra object storage hoặc lập kế hoạch migration.

### 10.1. InfluxDB 3 Core

Theo tài liệu hiện hành, InfluxDB 3 Core **luôn ghi và lưu dữ liệu bằng Parquet storage engine**. Core không bao gồm upgraded storage engine của Enterprise.

Do đó, với Core:

- Arrow là biểu diễn dữ liệu trong memory/transport.
- DataFusion là query engine.
- Parquet là file format lưu trữ dữ liệu.
- Object storage hoặc local file object store giữ các objects theo cấu hình.

### 10.2. InfluxDB 3 Enterprise từ 3.11+

Theo release notes và storage engine guide hiện hành:

- Các cluster Enterprise mới từ 3.11+ dùng upgraded storage engine làm mặc định.
- Cluster bắt đầu trên 3.10 hoặc cũ hơn vẫn giữ Parquet engine cho đến khi chạy storage engine upgrade rõ ràng.
- Lệnh upgrade là **--upgrade-pacha-tree**; biến môi trường tương ứng là **INFLUXDB3_UPGRADE_PACHA_TREE**.
- Flag **--use-pacha-tree** cũ đã deprecated.

Upgraded storage engine sử dụng định dạng file cột mới **.pt**, sắp xếp theo column-family key, series key và timestamp. Nó có column families để nhóm các field liên quan; query chỉ cần một family có thể tránh đọc các family khác.

Ví dụ line protocol gán field vào family:

~~~text
metrics,host=sA cpu::usage_user=55.2,cpu::usage_sys=12.1,cpu::usage_idle=32.7 1000000000
metrics,host=sA mem::free=2048i,mem::used=6144i,mem::cached=1024i 1000000000
~~~

Trong ví dụ, **cpu** và **mem** là tên column families; phần sau **::** là field name. Khi query chỉ đọc field thuộc family **mem**, storage engine có thể chỉ đọc family block tương ứng.

### 10.3. Nâng cấp từ Parquet sang upgraded engine

Với cluster Enterprise cũ, khi chạy upgrade:

1. Cluster phát hiện Parquet data hiện có và vào hybrid mode.
2. Dữ liệu Parquet được đọc qua conversion pipeline và chuyển thành .pt.
3. Compactor tích hợp dữ liệu đã chuyển đổi vào storage mới.
4. Query trong thời gian hybrid mode đọc hợp nhất cả Parquet và .pt.
5. Khi migration hoàn tất, cluster chuyển sang upgraded storage engine.

Trong hybrid mode, nếu cùng series key và timestamp xung đột, dữ liệu từ upgraded storage layer được ưu tiên theo tài liệu Enterprise.

Upgrade cần thêm CPU và memory trong quá trình conversion. Thử nghiệm staging và backup catalog trước khi nâng cấp production. Không tự chạy lệnh upgrade trong một bài học hoặc trên cluster đang vận hành nếu chưa có kế hoạch migration và rollback.

### 10.4. Bảng phân biệt nhanh

| Thành phần | Core | Enterprise cluster mới 3.11+ | Enterprise cũ 3.10 hoặc thấp hơn |
|---|---|---|---|
| Query engine | DataFusion | DataFusion | DataFusion |
| In-memory/transport | Arrow | Arrow | Arrow |
| Storage engine | Parquet | Upgraded storage engine | Parquet cho đến khi upgrade |
| File dữ liệu chính | .parquet | .pt | .parquet |
| Column families | Không thuộc Parquet engine của Core | Có | Không thuộc engine Parquet cũ |
| Object storage | Có thể cấu hình theo Core | Có | Có |

Các sản phẩm Cloud/Clustered có kiến trúc triển khai và tài liệu riêng. Không suy ra storage engine chỉ từ tên “InfluxDB 3”; hãy kiểm tra đúng product, server version và trạng thái upgrade.

## 11. Object storage: ưu điểm và trade-off vận hành

### 11.1. Ưu điểm

- **Tách dung lượng khỏi compute:** query node không cần giữ toàn bộ lịch sử trên local disk.
- **Mở rộng dung lượng:** S3/GCS/Azure Blob có thể tăng dung lượng mà không phải thay ổ cứng node.
- **Chia sẻ giữa nodes:** nhiều queriers/ingesters có thể truy cập object store theo kiến trúc sản phẩm.
- **Tích hợp analytics:** Parquet là định dạng mở, có thể đọc bởi nhiều công cụ phân tích ngoài InfluxDB khi schema/metadata được hiểu đúng.
- **Tối ưu chi phí:** dữ liệu lịch sử có thể được lưu trên lớp object storage phù hợp, trong khi cache giữ dữ liệu thường truy cập.

### 11.2. Trade-off

- Độ trễ mở/đọc object có thể cao hơn local memory/disk cache.
- Số lượng file nhỏ lớn làm tăng chi phí mở file và metadata.
- Compaction cần CPU, memory và I/O.
- Object storage cần đáp ứng consistency semantics mà sản phẩm yêu cầu.
- Sai cấu hình credentials, bucket, region hoặc endpoint khiến write/read thất bại.
- Chi phí request, bandwidth và egress có thể tăng nếu query quét nhiều object hoặc cache hit thấp.

### 11.3. Local filesystem có thay thế được object storage không?

Một số bản InfluxDB 3 Core/Enterprise cho phép dùng object store **file** trên local filesystem. Cấu hình này tiện cho development, lab hoặc triển khai đơn node. Nó không tự cung cấp khả năng chia sẻ, durability đa vùng hoặc HA như một object storage service; các đặc tính đó phụ thuộc hạ tầng bên dưới.

Không xem local **file** object store và S3/GCS/Azure là tương đương về tính sẵn sàng. Cần thiết kế backup, replication và disaster recovery theo môi trường.

## 12. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| Arrow là file format lưu lịch sử của InfluxDB | Arrow chủ yếu là in-memory format/IPC; Parquet hoặc .pt mới là storage format tùy engine |
| DataFusion là database hoặc storage engine | DataFusion là query engine; catalog và storage layer của InfluxDB cung cấp dữ liệu cho nó |
| Parquet tự hiểu SQL | Parquet chỉ định nghĩa cách tổ chức file cột; DataFusion/InfluxDB đọc và thực thi query |
| Object storage tự quản lý schema | Catalog và InfluxDB quản lý schema, partition và object locations |
| Mọi InfluxDB 3 đều lưu Parquet | Core luôn Parquet; Enterprise 3.11+ cluster mới mặc định upgraded engine .pt |
| Query chỉ đọc Parquet nên không thấy điểm mới | Data mới có thể đang ở WAL/queryable buffer chưa persist |
| WAL là nơi lưu lịch sử dài hạn | WAL là write-ahead log ngắn hạn phục vụ durability; dữ liệu sau đó được persist/compact |
| Compaction chỉ nén file | Compaction còn tổ chức lại partitions/files, tối ưu đọc và cập nhật catalog |
| Arrow Flight là một query language | Arrow Flight là giao thức RPC/streaming để trao đổi kết quả Arrow |
| Object store hỗ trợ S3 API là đủ | Core yêu cầu read-after-write, list-after-write và conditional PUT semantics cụ thể |

## 13. Bài thực hành: quan sát luồng query và kết quả Arrow

### Bước 1 — Ghi dữ liệu mẫu

~~~text
factory_sensor,site=hcm,device=s17 temperature_c=28.6,humidity_pct=61.5 1735689600000000000
factory_sensor,site=hcm,device=s17 temperature_c=28.7,humidity_pct=61.4 1735689660000000000
factory_sensor,site=hcm,device=s18 temperature_c=30.1,humidity_pct=58.2 1735689600000000000
~~~

Ghi các dòng trên vào database thử nghiệm bằng write API/CLI tương thích với bản InfluxDB 3 đang sử dụng. Đơn vị timestamp trong ví dụ là nanoseconds.

### Bước 2 — Query qua CLI

~~~bash
influxdb3 query \
  --database sensor_lab \
  "SELECT time, site, device, temperature_c
   FROM factory_sensor
   WHERE time >= now() - INTERVAL '1 hour'
   ORDER BY time"
~~~

Lệnh CLI dùng SQL mặc định trong InfluxDB 3 Core. Thay database và table theo dữ liệu thử nghiệm thực tế.

### Bước 3 — Quan sát kết quả Arrow

Với client Flight/InfluxDB 3 Python client, query có thể trả **pyarrow.Table** hoặc đọc từng chunk/RecordBatch tùy chế độ của client. Quan sát:

- Schema gồm time, site, device và temperature_c.
- Kiểu dữ liệu của timestamp và field.
- Số rows trong từng RecordBatch.
- Tổng số rows khi đọc hết stream.

### Bước 4 — So sánh query có projection và query SELECT *

~~~sql
SELECT time, device, temperature_c
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour';
~~~

~~~sql
SELECT *
FROM factory_sensor
WHERE time >= now() - INTERVAL '1 hour';
~~~

Dùng EXPLAIN/EXPLAIN ANALYZE khi được hỗ trợ để so sánh projection, scan bytes và thời gian. Không giả định SELECT * luôn đọc mọi byte; plan và storage engine có thể tối ưu, nhưng query rõ cột vẫn giúp giới hạn dữ liệu cần thiết và ổn định schema output.

### Bước 5 — Xác định storage engine đang dùng

Trên instance thực tế, ghi lại:

- Product: Core, Enterprise, Cloud, Cloud Serverless, Cloud Dedicated hay Clustered.
- Server version.
- Enterprise cluster mới hay cluster nâng cấp từ bản cũ.
- Storage engine đang hoạt động: Parquet hay upgraded .pt.
- Object store provider/endpoint.
- Trạng thái persistence/compaction và cache.

Không chỉ dựa vào file extension quan sát được trong bucket để kết luận trạng thái toàn cluster khi đang ở hybrid migration mode.

## 14. Checklist thiết kế và vận hành

- [ ] Đã phân biệt Arrow in-memory format với Parquet/.pt storage format.
- [ ] Đã hiểu DataFusion chịu trách nhiệm parse, plan, optimize và execute query.
- [ ] Đã xác nhận đúng storage engine theo product/version.
- [ ] Đã hiểu dữ liệu mới có thể nằm trong WAL/queryable buffer trước khi thành file dữ liệu.
- [ ] Đã kiểm tra object store provider và consistency semantics.
- [ ] Đã tách metadata/catalog khỏi data files.
- [ ] Đã cấu hình credentials, bucket, region và endpoint an toàn.
- [ ] Đã theo dõi số lượng file, compaction, cache và object-store latency.
- [ ] Query dùng time range và projection phù hợp.
- [ ] Client dùng Arrow Flight/Arrow IPC khi cần truyền dữ liệu dạng cột; HTTP JSON được chọn khi phù hợp.
- [ ] Enterprise upgrade từ Parquet sang .pt có kế hoạch backup, staging, tài nguyên và migration monitoring.
- [ ] Không áp dụng hướng dẫn Core cho Enterprise/Cloud/Clustered nếu chưa đối chiếu tài liệu đúng product.

## 15. Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/).
2. [InfluxDB 3 Core — Data durability and write path](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
3. [InfluxDB Clustered — Storage engine architecture](https://docs.influxdata.com/influxdb3/clustered/reference/internals/storage-engine/).
4. [InfluxDB 3 Core — Configure object storage and consistency requirements](https://docs.influxdata.com/influxdb3/core/object-storage/).
5. [InfluxDB 3 Core — Execute queries and retrieve Arrow results](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/).
6. [InfluxDB 3 Enterprise — Storage engine and upgraded .pt format](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/).
7. [InfluxDB 3 Enterprise — Release notes and storage engine defaults from 3.11+](https://docs.influxdata.com/influxdb3/enterprise/release-notes/).
8. [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/).
9. [InfluxDB 3 Core — Python client and Arrow Table results](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/python/).
10. [Apache Arrow — Frequently asked questions](https://arrow.apache.org/faq/).
11. [Apache Arrow — Columnar format and RecordBatch](https://arrow.apache.org/docs/format/Columnar.html).
12. [Apache DataFusion — Introduction and query engine features](https://datafusion.apache.org/user-guide/introduction.html).
13. [Apache DataFusion — Arrow RecordBatch introduction](https://datafusion.apache.org/user-guide/arrow-introduction.html).
14. [Apache Parquet — File format](https://parquet.apache.org/docs/file-format/).
15. [Apache Parquet — Concepts: row groups, column chunks and pages](https://parquet.apache.org/docs/concepts/).

**Điểm chốt:** Arrow là cách biểu diễn và truyền dữ liệu dạng cột trong bộ nhớ; DataFusion lập kế hoạch và thực thi SQL/InfluxQL trên các batch đó; Parquet là định dạng lưu trữ cột của Parquet engine; object storage giữ các objects bền vững còn catalog cho biết schema và vị trí partition. Trong InfluxDB 3 Core, Parquet engine luôn được dùng. Với Enterprise, cluster mới từ 3.11+ mặc định dùng upgraded storage engine .pt; cluster cũ chỉ chuyển khi thực hiện migration. Vì vậy phải xác nhận product, version và storage engine trước khi diễn giải file, log hoặc cấu hình vận hành.
