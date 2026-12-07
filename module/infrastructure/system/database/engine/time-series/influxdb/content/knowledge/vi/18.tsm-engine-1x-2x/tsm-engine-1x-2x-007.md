# Đường đọc, iterator và kết hợp dữ liệu trong cache với TSM

## Mục tiêu: hiểu một truy vấn đi từ index đến các điểm dữ liệu

Trong InfluxDB, một truy vấn đọc không nhất thiết lấy toàn bộ dữ liệu từ một tệp duy nhất. Cùng một series có thể đang có dữ liệu trong cache của bộ máy TSM, trong một hoặc nhiều TSM file đã flush, và các TSM file có thể chứa những khoảng thời gian chồng lấn do ghi muộn hoặc do nhiều lần snapshot. Storage engine phải chọn đúng shard, tìm đúng series và block, đọc dữ liệu từ các nguồn liên quan, ghép chúng theo quy tắc thời gian và xử lý các bản ghi bị ghi đè hoặc đã xóa.

Đường đọc đó có thể hiểu qua bốn câu hỏi:

1. **Đọc ở đâu?** Query cần những shard nào, measurement/series nào, field nào và time range nào?
2. **Tìm dữ liệu bằng cách nào?** Index series và index của TSM file giúp bỏ qua các file/block không liên quan ra sao?
3. **Ghép nguồn thế nào?** Cache, cache snapshot và nhiều TSM reader được đưa qua iterator như thế nào để tạo một luồng điểm dữ liệu?
4. **Đảm bảo kết quả đúng ra sao?** Bản ghi trùng, ghi đè, tombstone và thứ tự thời gian được xử lý như thế nào?

Bài này thuộc chương **Bộ máy TSM (1.x/2.x)** của module `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. Nội dung tập trung vào storage engine TSM dùng trong InfluxDB OSS 1.x và InfluxDB OSS 2.x. InfluxDB 3 đã thay TSM bằng storage engine IOx; không áp dụng mô hình cache/TSM iterator trong bài này cho InfluxDB 3.

Sau bài học, bạn có thể:

- Lần theo luồng đọc từ QueryExecutor đến shard, index, TSM reader và emitter.
- Phân biệt WAL, cache, cache snapshot và TSM file.
- Giải thích vai trò của series index/TSI và index riêng bên trong TSM file.
- Hiểu vì sao cùng một series có thể được đọc từ cache và nhiều TSM file.
- Phân biệt `MergeIterator` với `SortedMergeIterator` trong query engine InfluxQL.
- Giải thích cách xử lý point trùng, write mới hơn và tombstone.
- Chẩn đoán các vấn đề thường gặp liên quan đến cache, TSM file, compaction và truy vấn.

## 1. Phạm vi phiên bản và thuật ngữ

### 1.1. TSM được dùng ở thế hệ nào?

| Thế hệ | Mô hình người dùng | Storage engine liên quan đến bài |
|---|---|---|
| InfluxDB 1.x OSS | Database, retention policy, measurement, shard group | TSM1; InfluxQL là ngôn ngữ truy vấn chính |
| InfluxDB 2.x OSS | Organization, bucket, measurement; có InfluxQL compatibility qua DBRP mapping | Vẫn dùng TSM; Flux là ngôn ngữ truy vấn mặc định |
| InfluxDB 3.x | Database/table, SQL và InfluxQL tùy edition | IOx, không còn TSM |

TSM được giới thiệu trong dòng InfluxDB 0.9.5 và trở thành storage engine được hỗ trợ từ 0.11 trở đi, bao gồm toàn bộ nhánh 1.x. InfluxDB OSS 2.x tiếp tục dùng storage engine TSM. Tên endpoint, mô hình database/bucket và lớp query language thay đổi giữa 1.x và 2.x, nhưng các khái niệm WAL, cache, TSM file, shard và compaction vẫn là nền tảng của đường lưu trữ.

### 1.2. Các thành phần cần phân biệt

| Thành phần | Vai trò |
|---|---|
| Shard | Đơn vị dữ liệu theo một khoảng thời gian; mỗi shard có storage engine riêng |
| WAL (Write Ahead Log) | Ghi bền vững các write/delete để có thể phục hồi sau restart |
| Cache | Bản dữ liệu trong RAM tương ứng với các write chưa được snapshot thành TSM |
| Cache snapshot | Ảnh chụp cache đang được flush thành TSM; vẫn có thể được query trong lúc flush |
| TSM file | Tệp dữ liệu chỉ đọc, được sắp xếp và nén theo series/field và thời gian |
| Series index / TSI | Tìm measurement, tag và series key phù hợp với điều kiện query |
| TSM index | Tìm block trong một TSM file theo series key và khoảng thời gian |
| FileStore | Quản lý tập TSM file đang được shard sử dụng |
| Compactor | Snapshot và hợp nhất dữ liệu để tạo TSM file dễ đọc hơn |
| Iterator | Giao diện/chuỗi xử lý điểm dữ liệu được storage engine và query engine dùng để đọc, ghép, sắp xếp hoặc tổng hợp |
| Emitter | Đọc iterator và đóng gói các điểm thành kết quả trả về cho client |

WAL và cache thường bị gọi chung là “dữ liệu chưa flush”, nhưng chúng không phải cùng một đối tượng. WAL là bản ghi trên đĩa phục vụ durability và replay; cache là cấu trúc dữ liệu trong RAM phục vụ query và snapshot. Query runtime đọc cache cùng TSM file, không quét trực tiếp các WAL segment như một nguồn truy vấn thông thường.

## 2. Bức tranh tổng thể của đường đọc

Một truy vấn InfluxQL đi qua các bước chính:

```mermaid
flowchart TD
    A["Client gửi InfluxQL SELECT"] --> B["Tokenizer và parser tạo AST"]
    B --> C["QueryExecutor"]
    C --> D["Chọn shard có time range giao với WHERE"]
    D --> E["Index tìm series key phù hợp"]
    E --> F["Tạo iterator theo field và shard"]
    F --> G["Storage engine đọc các nguồn"]
    G --> H["Cache / cache snapshot"]
    G --> I["TSM index tìm block"]
    I --> J["TSM reader đọc và giải nén block"]
    H --> K["Merge / sorted merge iterator"]
    J --> K
    K --> L["Iterator aggregate, selector, fill, limit..."]
    L --> M["Emitter ghép điểm và trả kết quả"]
```

Đây là sơ đồ khái niệm để học đường đọc. Một phiên bản cụ thể có thể gộp hoặc tối ưu một số bước, tạo iterator ở nhiều cấp (shard group, shard, engine) hoặc dùng cursor chuyên biệt cho kiểu dữ liệu. Không nên hiểu sơ đồ là một lời gọi hàm cố định cho mọi query.

### 2.1. QueryExecutor chọn shard trước khi đọc block

Trong InfluxDB 1.x, dữ liệu được chia thành shard group theo thời gian và retention policy. Mỗi shard group bao phủ một khoảng thời gian; các shard trong group có storage engine riêng. Query có WHERE time chỉ cần xét những shard có khoảng thời gian giao với khoảng query.

Trong InfluxDB 2.x, người dùng làm việc với bucket. Ở tầng storage, dữ liệu vẫn được chia thành các shard theo thời gian. InfluxQL compatibility dùng DBRP mapping để ánh xạ database/retention policy của truy vấn sang bucket tương ứng; mapping đó là lớp tương thích truy vấn, không phải một TSM index khác.

Ví dụ truy vấn một giờ dữ liệu:

```sql
SELECT "usage_system"
FROM "telegraf"."autogen"."cpu"
WHERE
    "host" = 'edge-01'
    AND time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
ORDER BY time ASC
LIMIT 1000;
```

Query không cần mở mọi shard trong database. Engine chọn các shard có time range giao với 08:00–09:00 UTC; sau đó mới tìm series và block liên quan. Điều kiện thời gian rõ ràng vừa giới hạn dữ liệu logic, vừa giúp engine loại shard và block không cần thiết.

### 2.2. Iterator được tạo ở nhiều cấp

Trong query engine InfluxQL, một giao diện IteratorCreator có thể tạo iterator tại các cấp như Shards, Shard và Engine. IteratorOptions truyền thông tin về field được chọn, time range và dimensions để từng cấp có thể quyết định cách đọc hiệu quả.

Ví dụ:

- Cấp shard group điều phối các shard có liên quan.
- Cấp shard tạo iterator cho field trong shard đó.
- Cấp engine đọc dữ liệu cache/TSM và trả iterator theo kiểu dữ liệu.
- Query engine bọc iterator nguồn bằng iterator aggregate, transform, fill hoặc limit.

Nhờ iterator được ghép từ nhiều cấp, engine có thể dùng tối ưu phù hợp. Một số trường hợp có thể tính COUNT tại shard rồi cộng kết quả giữa các shard thay vì đưa mọi point thô lên một tầng.

## 3. Hai lớp index: tìm series và tìm block

Một điểm quan trọng của đường đọc là **series index và TSM index giải quyết hai bài toán khác nhau**.

### 3.1. Series key nhận diện một field trong một series

Trong storage engine TSM, key dữ liệu thường được xây dựng từ:

```text
measurement + tag set + field key
```

Ví dụ:

```text
cpu,host=edge-01,region=ap-southeast usage_system
```

Đây là key cho field usage_system của series cpu với tag set host=edge-01,region=ap-southeast. Một point line protocol có thể chứa nhiều field, nhưng TSM tổ chức giá trị theo từng field key để đọc riêng từng chuỗi giá trị theo thời gian.

Đừng nhầm:

- **Point identity** trong line protocol: measurement + tag set + timestamp; field set có thể được hợp nhất khi ghi point trùng.
- **TSM series key**: measurement + tag set + field key; đây là key để tìm chuỗi giá trị của một field trong TSM.

### 3.2. Series index / TSI chọn tập series phù hợp

Series index giúp trả lời:

1. Measurement, tag key, tag value và field nào tồn tại?
2. Với measurement và các điều kiện tag/field, những series key nào phù hợp?

InfluxDB có thể dùng in-memory index hoặc TSI (Time Series Index) tùy cấu hình và phiên bản. TSI lưu thông tin series theo cấu trúc trên đĩa và tận dụng page cache của hệ điều hành; mục tiêu là giúp truy vấn không phải duyệt mọi series trong RAM khi cardinality lớn.

Ví dụ điều kiện:

```sql
SELECT "usage_system"
FROM "cpu"
WHERE
    "host" = 'edge-01'
    AND "region" = 'ap-southeast'
    AND time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z';
```

Index series dùng measurement cpu và các tag filter để thu hẹp series key. Field usage_system xác định chuỗi field cần đọc. Điều kiện time giúp thu hẹp shard và các block theo thời gian.

Tag filter có ích vì tag nằm trong series index. Điều kiện so sánh field value như usage_system > 80 phải đọc block giá trị field để đánh giá; field key cho biết chuỗi field cần đọc nhưng không biến field value thành tag-index lookup. Tránh biến mọi giá trị đo liên tục thành tag chỉ để filter; cardinality cao có thể làm index lớn và tăng chi phí chọn series.

### 3.3. TSM index tìm block bên trong từng file

Mỗi TSM file có index riêng. Index entry được sắp xếp theo key và thời gian, cung cấp:

- Series key (measurement, tag set, field key).
- Kiểu dữ liệu của block (float, integer, boolean hoặc string).
- Số block của key trong file.
- Thời gian nhỏ nhất và lớn nhất của từng block.
- Offset của block trong file và kích thước block.

Nhờ min/max time, engine có thể bỏ qua block không giao với query range. Nhờ offset/size, engine biết vị trí cần đọc và lượng I/O cần thiết. TSM index không cần giải nén toàn bộ block để quyết định block có liên quan hay không.

Các index entry được sắp xếp theo key rồi theo thời gian. Reader có thể binary-search từng TSM index để tìm entry của series key, sau đó xét min/max time để chọn block. Khi đã chọn, block được đọc từ vùng blocks, kiểm tra CRC32, giải nén timestamp/value và định vị các điểm nằm trong khoảng truy vấn. Nếu nhiều file có block giao nhau, engine xử lý các entry theo thứ tự phù hợp để write mới hơn được ưu tiên khi trùng point.

### 3.4. TSM file được tổ chức như thế nào?

Một TSM file có bốn vùng chính:

| Vùng | Nội dung | Mục đích |
|---|---|---|
| Header | Magic number và version | Nhận diện định dạng file |
| Blocks | Các block dữ liệu kèm CRC32 | Lưu timestamp và value đã mã hóa/nén |
| Index | Key và metadata của block | Tìm block theo key và time range |
| Footer | Vị trí bắt đầu index | Cho phép reader tìm index ở cuối file |

TSM file là file chỉ đọc và được memory-map. Block lưu timestamp và value riêng biệt để có thể dùng encoder phù hợp cho từng loại dữ liệu. Tùy kiểu field và hình dạng dữ liệu, timestamp có thể dùng delta encoding, scaling, run-length hoặc Simple8b; float có thể dùng XOR encoding; integer có thể dùng ZigZag/Simple8b; boolean có thể bit-pack; string dùng Snappy.

Không cần đọc toàn bộ TSM file vào RAM để query một field trong một khoảng ngắn. Reader tìm index entry trước, xác định block giao với time range, đọc block và giải nén phần cần thiết.

## 4. Cache và TSM cùng tham gia một truy vấn

### 4.1. WAL không phải cache

Khi nhận write:

1. InfluxDB append dữ liệu vào WAL để bảo đảm khả năng phục hồi.
2. Dữ liệu được ghi bền vững xuống đĩa theo cơ chế WAL/fsync.
3. Storage engine cập nhật cache trong RAM.
4. Write được xác nhận sau khi điều kiện durability của engine hoàn tất.

Cache tổ chức dữ liệu theo key measurement + tag set + field; mỗi field có dải giá trị theo thời gian. Dữ liệu trong cache chưa được nén như block trên TSM.

WAL giúp khôi phục cache sau restart bằng cách replay các WAL segment. Trong lúc server đang chạy, query storage engine lấy dữ liệu từ cache và TSM file. Đọc WAL trực tiếp không phải đường đọc thông thường của một SELECT.

### 4.2. Cache snapshot vẫn được query trong lúc flush

Khi cache đạt ngưỡng snapshot hoặc đủ điều kiện theo thời gian idle, compactor ghi cache thành TSM file. Trong lúc flush:

- Snapshot của cache được giữ lại để query có thể tiếp tục đọc.
- TSM file mới được ghi, kiểm tra và cài vào FileStore.
- Khi dữ liệu đã được lưu an toàn trong TSM, các WAL segment tương ứng có thể được truncate và cache tương ứng được giải phóng.

Vì vậy không có khoảng trống dữ liệu chỉ vì một cache snapshot đang diễn ra. Query có thể hợp nhất dữ liệu từ cache hiện hành, cache snapshot và TSM file đang được FileStore quản lý.

FileStore quản lý việc cài TSM file mới theo cách nguyên tử và bỏ tham chiếu tới file cũ khi không còn được sử dụng. Đây là một lý do khác để không thao tác trực tiếp lên TSM file trong thư mục dữ liệu khi server đang chạy.

### 4.3. Query dùng một bản sao cache tại thời điểm xử lý

Khi query bắt đầu, storage engine tạo một bản sao/cái nhìn ổn định của cache để query xử lý. Write mới đến trong khi query chạy không sửa ngược dữ liệu mà iterator của query đang tiêu thụ. Điều này tránh một luồng query thấy cache thay đổi giữa chừng.

Đây là cơ chế ổn định đầu vào cache của storage engine, không nên diễn giải thành cam kết transaction snapshot xuyên suốt mọi shard, metadata và mọi thành phần của một cluster. Mục tiêu ở đây là query có một tập dữ liệu cache nhất quán để iterator đọc trong thời gian xử lý.

### 4.4. Ví dụ cùng một series nằm ở cache và TSM

Giả sử field temperature_c của sensor-01 đã có dữ liệu đến 08:10 trong TSM file. Sau đó một write mới đến cache:

| Nguồn | time | temperature_c |
|---|---|---:|
| TSM file A | 08:08 | 25.9 |
| TSM file A | 08:09 | 26.0 |
| TSM file A | 08:10 | 26.1 |
| Cache | 08:11 | 26.3 |
| Cache | 08:12 | 26.4 |

Query 08:08–08:12 cần kết quả từ cả TSM và cache. Engine không chọn riêng một nguồn rồi bỏ nguồn kia; nó tạo iterator cho các nguồn liên quan và hợp nhất các điểm theo quy tắc đọc.

```text
TSM reader:   08:08 -> 25.9, 08:09 -> 26.0, 08:10 -> 26.1
Cache reader:                                  08:11 -> 26.3, 08:12 -> 26.4
Merged stream: 08:08 -> 25.9, 08:09 -> 26.0, 08:10 -> 26.1,
               08:11 -> 26.3, 08:12 -> 26.4
```

Trong trường hợp hai nguồn có cùng series key và timestamp, engine phải xử lý bản ghi trùng theo semantics ghi/ghi đè của InfluxDB. Không đơn giản nối hai danh sách lại vì kết quả có thể chứa hai giá trị cho cùng một field tại cùng timestamp.

## 5. Iterator: cách query engine tiêu thụ điểm dữ liệu

### 5.1. Iterator là một giao diện đọc tuần tự

Trong query engine InfluxQL, iterator cung cấp giao diện tuần tự để lấy từng point theo kiểu dữ liệu. Ví dụ khái niệm:

```go
type FloatIterator interface {
    Next() (*FloatPoint, error)
}
```

Đây là đoạn giao diện minh họa từ kiến trúc iterator InfluxQL, không phải mã ứng dụng cần chạy. Next() trả point tiếp theo hoặc kết thúc luồng. Iterator nguồn có thể đọc từ shard/engine; iterator bọc bên ngoài có thể sắp xếp, hợp nhất, tổng hợp, biến đổi hoặc giới hạn dữ liệu.

Các tên lớp và giao diện trong phần này mô tả query engine **InfluxQL**. InfluxDB 2.x dùng Flux làm ngôn ngữ truy vấn mặc định; Flux có compiler, transformation và execution pipeline riêng. Hai query language vẫn lấy dữ liệu từ storage engine TSM, nhưng không nên giả định Flux tạo đúng các lớp MergeIterator hoặc SortedMergeIterator có tên như InfluxQL.

### 5.2. Iterator được ghép thành một pipeline

Một query như:

```sql
SELECT MEAN("usage_system")
FROM "cpu"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(10m), "host";
```

có thể được triển khai bằng một pipeline khái niệm:

1. Iterator nguồn đọc các point usage_system của từng shard/series.
2. Merge iterator kết hợp các nguồn phù hợp.
3. Iterator nhóm thời gian đưa point vào bucket 10 phút và theo host.
4. Mean/reduce iterator tính giá trị trung bình cho mỗi bucket.
5. Emitter nhận kết quả và đóng gói thành series/rows trả về client.

Query engine có thể tạo MeanIterator bọc iterator từ storage. Với aggregate phức tạp hơn, iterator có thể gom các point trong cửa sổ trước khi tính. Các lớp iterator có thể được kết hợp để tránh phải nạp toàn bộ kết quả vào một mảng lớn.

### 5.3. MergeIterator và SortedMergeIterator khác nhau

Đây là khác biệt quan trọng khi đọc query plan InfluxQL:

| Iterator | Bảo đảm thứ tự | Lợi ích | Trường hợp phù hợp |
|---|---|---|---|
| `MergeIterator` | Đảm bảo tất cả point của một time window được phát trước khi chuyển sang window kế tiếp; không bảo đảm thứ tự trong cùng window | Ít chi phí hơn | Aggregate theo time window không cần raw point được sắp xếp toàn cục |
| `SortedMergeIterator` | Bảo đảm từng point được phát theo thứ tự thời gian | Kết quả raw có thứ tự rõ ràng | Query trả raw data và cần ORDER BY time |

SortedMergeIterator phải duy trì thứ tự thời gian giữa các iterator nguồn, vì vậy thường tốn thêm công việc so với merge không yêu cầu thứ tự trong window. Với aggregate, engine có thể dùng đầu vào không sắp xếp hoàn toàn nếu iterator aggregate vẫn tạo được output theo thứ tự bucket.

Một số hàm như MEDIAN() và PERCENTILE() cần đầu vào có thứ tự để tính đúng. Query engine có thể yêu cầu iterator nguồn có ordering phù hợp cho các hàm đó.

### 5.4. Các iterator bọc thường gặp

| Iterator | Chức năng |
|---|---|
| Merge / Sorted Merge | Kết hợp nhiều luồng iterator |
| Limit Iterator | Áp dụng giới hạn và offset theo nhóm |
| Fill Iterator | Bổ sung điểm cho khoảng thiếu theo chế độ fill |
| Buffered Iterator | Cho phép giữ lại/đọc lại point; hỗ trợ look-ahead cho window |
| Reduce Iterator | Giảm từng point trong một window thành kết quả aggregate |
| Reduce Slice Iterator | Thu thập các point của window rồi mới đưa vào hàm giảm |
| Transform Iterator | Áp dụng phép biến đổi lên từng point, ví dụ biểu thức số học |
| Dedupe Iterator | Loại các point trùng trong các trường hợp query phù hợp |

Không phải mọi query đều tạo tất cả các loại iterator trên. Query engine chọn cấu trúc phù hợp với SELECT, field, grouping, function, sort order và giới hạn kết quả.

### 5.5. Iterator và emitter

Iterator làm việc với các point có kiểu dữ liệu cụ thể. Emitter tiêu thụ iterator và đóng gói các point thành kết quả có cấu trúc mà client nhận được, gồm tên measurement/series, tags, timestamp và field values.

Một số selector như FIRST(), LAST(), MIN() và MAX() cần trả kèm tag/field phụ từ đúng point được chọn. Query engine có thể mang các auxiliary fields cùng point trong quá trình xử lý rồi tách chúng ra khi emitter tạo kết quả.

### 5.6. Flux trong InfluxDB 2.x và ranh giới với TSM

Trong InfluxDB 2.x, một query Flux thường bắt đầu bằng bucket, giới hạn time range rồi lọc measurement/field/tag:

```flux
from(bucket: "factory_metrics")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T09:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.device == "sensor-01"
    )
    |> sort(columns: ["_time"])
```

Flux biểu diễn kết quả thành stream of tables và thực hiện filter/sort/aggregate bằng các transformation của Flux. Ở tầng lưu trữ, InfluxDB 2.x vẫn cần chọn shard/series và đọc các block TSM cùng dữ liệu trong cache. Vì vậy, hiểu cache, TSM index, shard và compaction vẫn giúp chẩn đoán query Flux; nhưng tên iterator và quy tắc MergeIterator của InfluxQL không phải mô tả trực tiếp execution plan Flux.

Trong InfluxDB 1.x, Flux endpoint không phải mặc định của mọi bản cài; khả năng sử dụng phụ thuộc phiên bản và cấu hình. Với 1.x, InfluxQL là đường truy vấn chuẩn được mô tả trong phần iterator nội bộ của bài này.

## 6. Hợp nhất điểm trùng và ghi đè

### 6.1. Điểm trùng không phải lúc nào cũng là hai hàng độc lập

Theo line protocol của InfluxDB 1.x/2.x, một point được nhận diện bằng measurement, tag set và timestamp. Nếu ghi point mới có cùng measurement, tag set và timestamp:

- Field set của point mới được hợp nhất với field set cũ.
- Field key chỉ có ở point mới được thêm vào.
- Nếu cùng field key xuất hiện ở cả hai, giá trị của write mới hơn thay thế giá trị cũ.

Ví dụ:

```text
Write cũ:
environment,device=sensor-01 temperature_c=26.1,humidity_pct=60.0 1796631000000000000

Write mới, cùng measurement/tag set/timestamp:
environment,device=sensor-01 temperature_c=26.4 1796631000000000000

Point logic sau hợp nhất:
environment,device=sensor-01 temperature_c=26.4,humidity_pct=60.0
```

Field humidity_pct vẫn tồn tại vì write mới không xóa field đó. Field temperature_c nhận giá trị mới hơn. Đây là semantics duplicate point của InfluxDB 1.x/2.x; không áp dụng quy tắc overwrite này cho InfluxDB 3 Core, nơi tài liệu hiện hành cảnh báo overwrite duplicate không có tính xác định.

### 6.2. Cùng timestamp có thể nằm trong nhiều nguồn vật lý

Giả sử một point đã được flush xuống TSM file A. Sau đó một write khác đến với cùng series và timestamp, được đưa vào cache. Query có thể gặp:

| Nguồn | series key | time | value |
|---|---|---|---:|
| TSM A | cpu,host=edge-01 usage_system | 08:10 | 12.5 |
| Cache | cpu,host=edge-01 usage_system | 08:10 | 13.2 |

Engine phải hợp nhất các bản ghi theo write precedence để kết quả chỉ thể hiện giá trị hiệu lực cho field đó, không trả hai point logic độc lập. Nếu hai TSM file có block thời gian chồng lấn, reader/iterator cũng phải áp dụng thứ tự ưu tiên phù hợp.

“Write mới hơn” ở đây nói về thứ tự cập nhật/ghi nhận của InfluxDB cho cùng point identity, không phải cứ timestamp lớn hơn là ghi đè timestamp nhỏ hơn. Hai timestamp khác nhau là hai điểm dữ liệu khác nhau.

### 6.3. Vì sao late write quan trọng?

Dữ liệu có thể đến trễ: collector gửi lại một point của 08:10 sau khi dữ liệu đến 08:15 đã được flush. Timestamp cũ không làm point biến mất. Nếu point có cùng series và timestamp với point đã tồn tại, semantics duplicate point quyết định field nào được hợp nhất/ghi đè. Nếu timestamp khác, đó là một point khác, và query phải đặt đúng thứ tự thời gian khi trả raw data.

Đây là lý do không thể giả định cache luôn chứa timestamp lớn hơn tất cả TSM file. Cache thường chứa dữ liệu mới được ghi gần đây, nhưng backfill/late arrival có thể đưa timestamp quá khứ vào cache.

## 7. Tombstone và dữ liệu đã xóa

Delete không nhất thiết lập tức ghi lại toàn bộ TSM file để loại vật lý các block. Trong TSM engine:

1. Delete được ghi vào WAL.
2. Cache loại các entry liên quan.
3. FileStore ghi tombstone cho các TSM file có dữ liệu bị xóa.
4. Reader/query path bỏ qua block hoặc giá trị bị tombstone che phủ.
5. Compaction sau đó có thể loại bỏ dữ liệu đã xóa khỏi TSM file mới.

Tombstone giúp query không trả dữ liệu đã xóa trong khi file cũ vẫn còn trên đĩa. Vì vậy dung lượng đĩa có thể chưa giảm ngay sau delete; dữ liệu vật lý chỉ được dọn sạch khi compaction thích hợp hoàn tất.

Khi điều tra một query trả kết quả thiếu, cần kiểm tra cả điều kiện time/tag/field và trạng thái delete/tombstone. Không nên xóa thủ công TSM file để “sửa” một kết quả query; thao tác đó có thể phá vỡ FileStore và tính nhất quán của shard.

## 8. Compaction cải thiện đường đọc như thế nào?

TSM file được tạo từ snapshot cache và sau đó tiếp tục được compaction theo nhiều cấp. Compaction không chỉ nén dữ liệu mà còn giảm chi phí đọc:

| Hoạt động | Tác động tới đường đọc |
|---|---|
| Snapshot | Chuyển cache/WAL thành TSM file để giải phóng cache và WAL tương ứng |
| Level compaction | Hợp nhất các TSM file nhỏ thành file lớn hơn; giảm số file cần mở/kiểm tra |
| Index optimization | Phân phối series/index hiệu quả hơn giữa các file; giảm index trùng lặp và làm dữ liệu của một series liền mạch hơn |
| Full compaction | Tạo tập TSM file được tối ưu hơn, đồng thời loại dữ liệu đã bị tombstone khi có thể |

Nếu một shard có quá nhiều TSM file nhỏ, query có thể phải kiểm tra nhiều index và tạo nhiều reader/cursor. Compaction hợp nhất file, cải thiện locality và compression, giúp đường đọc ít phân mảnh hơn.

Compaction tiêu thụ CPU, RAM và disk I/O. Khi hệ thống vừa ingest nặng vừa query nặng, cần quan sát log/metrics compaction và mức I/O thay vì kết luận mọi query chậm đều do iterator.

## 9. Thực hành đọc dữ liệu từ cache và TSM

### 9.1. Chuẩn bị dữ liệu mẫu

Giả sử database telemetry có retention policy autogen, measurement environment, tag device, field temperature_c.

Các điểm mẫu:

```text
environment,device=sensor-01 temperature_c=25.8 1796630880000000000
environment,device=sensor-01 temperature_c=25.9 1796630940000000000
environment,device=sensor-01 temperature_c=26.0 1796631000000000000
environment,device=sensor-02 temperature_c=27.1 1796630880000000000
environment,device=sensor-02 temperature_c=27.3 1796630940000000000
```

Đây là line protocol minh họa. Trong hệ thống thật, dữ liệu có thể được chia qua nhiều shard theo retention policy và shard group duration.

### 9.2. Đọc raw point theo một series

```sql
SELECT "temperature_c"
FROM "telemetry"."autogen"."environment"
WHERE
    "device" = 'sensor-01'
    AND time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
ORDER BY time ASC;
```

Đường đọc khái niệm:

1. QueryExecutor xác định shard có khoảng thời gian giao với 08:00–09:00.
2. Series index tìm key của environment và tag device=sensor-01.
3. Engine tạo iterator cho field temperature_c trong từng shard.
4. TSM index xác định block chứa time range; cache iterator cung cấp các point chưa flush.
5. Sorted merge tạo chuỗi timestamp tăng dần cho raw result.
6. Emitter đóng gói các point và trả về client.

### 9.3. Đọc aggregate theo cửa sổ

```sql
SELECT MEAN("temperature_c")
FROM "telemetry"."autogen"."environment"
WHERE
    time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
GROUP BY time(10m), "device"
fill(null);
```

Query cần các point trong từng cửa sổ 10 phút và tạo một giá trị trung bình cho mỗi device/window. Engine có thể dùng merge iterator không bảo đảm thứ tự trong cùng window nếu aggregate chỉ cần tất cả point của window trước khi chuyển sang window kế tiếp. Kết quả aggregate vẫn được phát theo thứ tự bucket.

Không nhầm việc iterator nguồn không sắp xếp từng point trong window với việc kết quả query cuối cùng không có thứ tự. Aggregate iterator có thể tạo output theo thứ tự window dù đầu vào không có thứ tự point toàn cục.

### 9.4. InfluxDB 2.x dùng InfluxQL compatibility

Trong InfluxDB 2.x, bucket là đơn vị lưu trữ và query mặc định thường dùng Flux. Nếu dùng InfluxQL compatibility, database/retention policy trong câu query phải được ánh xạ tới bucket bằng DBRP mapping. Ví dụ truy vấn có dạng:

```sql
SELECT "temperature_c"
FROM "telemetry"."autogen"."environment"
WHERE
    "device" = 'sensor-01'
    AND time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
ORDER BY time ASC;
```

DBRP mapping giúp InfluxQL tìm đúng bucket; nó không làm thay đổi nguyên tắc TSM storage đọc cache và TSM file. Nếu query không tìm thấy dữ liệu, hãy xác nhận mapping, bucket, khoảng thời gian và tag filter trước khi nghi ngờ TSM file.

## 10. Tối ưu truy vấn dựa trên đường đọc

### 10.1. Giới hạn time range

Luôn đặt WHERE time cụ thể cho query vận hành. Time range giúp:

- Chọn ít shard hơn.
- Loại block có min/max time không giao với query.
- Giảm số điểm cần merge và đưa qua aggregate.
- Giảm bộ nhớ cho iterator/window.

Tránh query không có giới hạn thời gian trên measurement lớn nếu mục tiêu chỉ là xem dữ liệu gần đây.

### 10.2. Filter tag có chọn lọc

Tag filter giúp series index thu hẹp tập series. Ví dụ:

```sql
SELECT "usage_system"
FROM "cpu"
WHERE
    "host" = 'edge-01'
    AND "region" = 'ap-southeast'
    AND time >= now() - 1h;
```

Nếu query chỉ cần một host, hãy chỉ rõ host. Query bỏ tag filter có thể cần tạo iterator cho rất nhiều series. Mặt khác, không thêm tag có giá trị duy nhất cho mỗi point; cardinality cao làm index lớn và khiến bước chọn series tốn kém.

### 10.3. Chỉ chọn field cần thiết

Query SELECT * thường yêu cầu đọc nhiều field hơn mức cần thiết. Mỗi field có series key/block riêng trong TSM. Chọn đúng field giúp giảm số reader và block phải giải nén:

```sql
-- Tốt hơn khi dashboard chỉ cần một field
SELECT "usage_system"
FROM "cpu"
WHERE time >= now() - 1h;

-- Có thể đọc nhiều field không cần thiết
SELECT *
FROM "cpu"
WHERE time >= now() - 1h;
```

### 10.4. Chọn đúng kiểu iterator theo nhu cầu

- Raw point cần thứ tự thời gian: query engine cần đường đọc có ordering, thường dùng sorted merge.
- Aggregate theo time bucket: engine có thể dùng merge ít ràng buộc thứ tự trong window.
- Aggregate cần thứ tự (ví dụ median/percentile trong InfluxQL): cần đầu vào có ordering phù hợp.
- Query có LIMIT/OFFSET: limit iterator có thể dừng đọc sớm hơn khi điều kiện cho phép.

Không ép query raw phải thực hiện aggregate chỉ để “nhanh hơn”; thay đổi đó có thể làm mất chi tiết dữ liệu. Chọn query theo câu hỏi cần trả lời.

### 10.5. Theo dõi số lượng TSM file và compaction

Khi query chậm bất thường:

- Xem shard có nhiều TSM file nhỏ hay không.
- Kiểm tra log snapshot/level compaction/index optimization/full compaction.
- Quan sát disk I/O và CPU khi query trùng thời gian compaction.
- Kiểm tra cache có liên tục tăng vì tốc độ ingest vượt tốc độ snapshot hay không.
- Xác nhận không có backfill/late write làm nhiều block cùng key/time bị chồng lấn.

Không tắt compaction chỉ vì nó dùng CPU. Compaction là một phần của chiến lược duy trì read performance; cần tìm nguyên nhân làm compaction không theo kịp và cân đối tài nguyên.

## 11. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Query raw chậm khi time range dài | Nhiều shard, series và block cần đọc | Thu hẹp time range, thêm tag filter, kiểm tra shard layout |
| Query chậm sau ingest burst | Cache lớn hoặc nhiều TSM file mới từ snapshot | Theo dõi cache snapshot, WAL và compaction |
| Query aggregate nhanh nhưng raw query chậm | Aggregate có thể dùng merge không yêu cầu thứ tự point trong window | So sánh lượng raw point, số series và yêu cầu sort |
| Cùng series có nhiều TSM reader | Series/block nằm trong nhiều TSM file do snapshot/compaction | Kiểm tra số file và tình trạng compaction |
| Query trả giá trị mới thay cho giá trị cũ cùng timestamp | Duplicate point; field conflict dùng write mới hơn | Kiểm tra line protocol, tag set và timestamp |
| Query trả dữ liệu thiếu sau delete | Tombstone, filter hoặc time range đang loại point | Kiểm tra query predicate và thao tác delete; không xóa file thủ công |
| Disk chưa giảm sau delete | Tombstone đã che dữ liệu nhưng compaction chưa loại vật lý | Theo dõi compaction |
| Query sau restart vẫn thấy dữ liệu chưa flush | Cache được phục hồi bằng WAL replay | Kiểm tra WAL replay và cache recovery |
| Query không thấy dữ liệu vừa ghi | Sai database/RP hoặc DBRP mapping, sai time precision, sai tag | Kiểm tra nơi ghi, mapping và time range |
| Query nhiều series dù chỉ cần một host | Thiếu filter tag hoặc tag key không đúng | Kiểm tra điều kiện WHERE và series index |
| Query SELECT * nặng hơn query một field | Nhiều field series/block phải đọc | Chọn field cần thiết |
| Kết quả raw không theo thứ tự mong muốn | Query/iterator path không yêu cầu sorted output hoặc client đổi thứ tự | Dùng ORDER BY time ASC/DESC và kiểm tra query language/endpoint |

## 12. Bài tập thực hành và đáp án

### Bài A — Xác định nguồn dữ liệu cần đọc

Một shard có:

- TSM file A chứa dữ liệu sensor-01 từ 08:00 đến 08:20.
- TSM file B chứa dữ liệu sensor-01 từ 08:15 đến 08:30.
- Cache chứa write từ 08:29 đến 08:32.

Query 08:18–08:31 cần những nguồn nào?

**Đáp án:** Query có thể cần TSM A, TSM B và cache vì cả ba nguồn đều có time range giao với khoảng truy vấn. Engine phải merge các nguồn và xử lý các timestamp trùng nếu có. Không thể chỉ đọc TSM file mới nhất hoặc cache.

### Bài B — Phân biệt hai lớp index

| Câu hỏi | Thành phần trả lời |
|---|---|
| Có series nào có tag host=edge-01? | Series index/TSI |
| Trong TSM file, block nào chứa field usage_system từ 08:00 đến 09:00? | TSM index |
| Block bắt đầu ở byte offset nào và có kích thước bao nhiêu? | TSM index entry |
| Point mới chưa flush nằm ở đâu? | Cache |
| Dữ liệu được phục hồi sau crash từ đâu? | WAL replay để dựng lại cache |

### Bài C — Chọn iterator

| Yêu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Trả mọi raw point theo timestamp tăng dần | `SortedMergeIterator` | Cần thứ tự từng point |
| Tính mean theo cửa sổ 10 phút | `MergeIterator` có thể phù hợp | Không cần thứ tự point bên trong cùng window |
| Tính median/percentile | Iterator có ordering phù hợp | Hàm cần đầu vào có thứ tự |
| Bổ sung điểm rỗng theo fill policy | Fill Iterator | Tạo điểm cho khoảng thiếu |
| Chỉ lấy một số point đầu mỗi group | Limit Iterator | Áp dụng giới hạn |

### Bài D — Giải thích duplicate point

Write đầu:

```text
cpu,host=edge-01 usage=12.5,temperature=41.0 1796631000000000000
```

Write sau có cùng measurement, tag set và timestamp:

```text
cpu,host=edge-01 usage=13.0 1796631000000000000
```

Kết quả logic:

```text
cpu,host=edge-01 usage=13.0,temperature=41.0 1796631000000000000
```

Field usage nhận giá trị mới; temperature vẫn giữ vì write mới không cung cấp field đó.

### Bài E — Tối ưu query

Query ban đầu:

```sql
SELECT *
FROM "cpu"
WHERE time >= now() - 30d;
```

Dashboard chỉ cần usage_system của một host trong 2 giờ:

```sql
SELECT "usage_system"
FROM "cpu"
WHERE
    "host" = 'edge-01'
    AND time >= now() - 2h;
```

Query sau giới hạn shard/time range, thu hẹp series bằng tag và chỉ đọc field cần thiết.

## 13. Checklist khi điều tra đường đọc TSM

- [ ] Đã xác định phiên bản là InfluxDB 1.x hay 2.x OSS TSM.
- [ ] Đã xác định database/retention policy hoặc bucket/DBRP mapping.
- [ ] Query có time range rõ ràng và nằm trong retention.
- [ ] Đã xác định measurement, tag set và field key cần đọc.
- [ ] Đã phân biệt series index/TSI với index riêng của TSM file.
- [ ] Đã kiểm tra số shard và TSM file có time range giao với query.
- [ ] Đã xét cả cache hiện hành và cache snapshot khi phân tích dữ liệu chưa flush.
- [ ] Không coi WAL là nguồn query runtime thông thường.
- [ ] Đã hiểu iterator cần sorted merge hay merge theo window.
- [ ] Đã kiểm tra duplicate point và quy tắc field conflict.
- [ ] Đã xem xét tombstone nếu dữ liệu bị xóa nhưng file chưa được compaction.
- [ ] Đã kiểm tra trạng thái compaction và I/O nếu có nhiều TSM file nhỏ.
- [ ] Không xóa hoặc sửa TSM/WAL file thủ công để xử lý query.
- [ ] Không áp dụng semantics TSM này cho InfluxDB 3 IOx.

## 14. Tài liệu chính thức để đối chiếu

1. [InfluxDB 1 OSS — In-memory indexing and the Time-Structured Merge Tree](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — thành phần storage engine, WAL, cache, cấu trúc TSM, compaction, update, delete và query.
2. [InfluxDB OSS v2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — cách InfluxDB 2.x ghi WAL, cập nhật cache, query cache cùng TSM và dùng TSI.
3. [InfluxDB OSS v2 — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/) — bố cục engine path, data, WAL, bucket và shard.
4. [InfluxQL — Query engine internals](https://github.com/influxdata/influxql) — QueryExecutor, IteratorCreator, MergeIterator, SortedMergeIterator, Fill/Limit/Reduce/Transform iterator và ordering.
5. [InfluxDB 1 OSS — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — point identity và quy tắc hợp nhất duplicate points.
6. [InfluxDB 2 OSS — Handle duplicate data points](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/) — field set union và field conflict dùng giá trị mới hơn trong TSM generation.
7. [InfluxDB 1 OSS — TSI details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/) — các iterator của TSI và cách merge/intersect/difference series IDs.

**Ghi nhớ:** đường đọc TSM bắt đầu bằng việc chọn shard và series, sau đó dùng TSM index để tìm block đúng key/time. Storage engine hợp nhất dữ liệu từ cache và TSM file; WAL chủ yếu phục vụ durability và phục hồi cache. Iterator biến nhiều reader thành luồng điểm hoặc kết quả aggregate. SortedMergeIterator bảo đảm thứ tự từng point; MergeIterator có thể nhanh hơn khi aggregate chỉ cần xử lý theo window. Duplicate point, tombstone và compaction là các phần không thể tách rời khi giải thích vì sao một query trả về giá trị hiện hành và vì sao dữ liệu đã xóa có thể vẫn chiếm dung lượng vật lý trong một thời gian.
