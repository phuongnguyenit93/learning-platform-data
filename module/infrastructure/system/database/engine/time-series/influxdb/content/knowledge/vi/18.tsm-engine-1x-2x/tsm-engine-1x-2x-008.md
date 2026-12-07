# Compaction, tombstone và thu hồi dung lượng sau xóa

> **Chương:** Bộ máy TSM (1.x/2.x). **Phạm vi:** Giải thích cách InfluxDB OSS 1.x và 2.x ghi dữ liệu vào WAL/cache/TSM, hợp nhất các tệp TSM bằng compaction, đánh dấu dữ liệu đã xóa bằng tombstone và cuối cùng thu hồi dung lượng vật lý. Bài tập trung vào vòng đời dữ liệu sau thao tác DELETE, khác biệt giữa xóa điểm và hết hạn shard, các dấu hiệu compaction bị chậm và cấu hình vận hành theo phiên bản. InfluxDB 1.x và 2.x đều dùng TSM; InfluxDB 3.x có kiến trúc lưu trữ khác và nằm ngoài phạm vi bài này.

## 1. Vì sao xóa dữ liệu không đồng nghĩa đĩa trống ngay?

InfluxDB TSM được tối ưu cho workload ghi nhiều, đọc theo chuỗi thời gian và dữ liệu chủ yếu được append. Các tệp TSM đã ghi là tệp chỉ đọc; khi một điểm bị xóa, engine không sửa trực tiếp block ở giữa tệp. Thay vào đó, InfluxDB ghi nhận yêu cầu xóa, làm cho dữ liệu không còn xuất hiện trong kết quả truy vấn, rồi chờ một chu kỳ compaction viết lại các tệp mà không chứa những điểm đã xóa.

Vì vậy cần phân biệt ba thời điểm:

1. **Logical delete:** lệnh xóa được chấp nhận và query không còn trả các điểm bị xóa.
2. **Physical rewrite:** compaction đọc dữ liệu còn hiệu lực, bỏ các block/điểm bị đánh dấu và tạo TSM mới.
3. **Disk reclamation:** tệp TSM cũ và metadata tombstone không còn được tham chiếu, được FileStore thu hồi; hệ điều hành mới có thể xem vùng dung lượng tương ứng là trống.

Một DELETE thành công không phải cam kết rằng dung lượng đĩa sẽ giảm ngay tại thời điểm trả response. Nếu cần giải phóng dung lượng gấp, phải tính đến lịch compaction, tải ghi, tốc độ đĩa và dung lượng trống tạm thời để tạo các tệp thay thế.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả vai trò WAL, cache, TSM, FileStore và compactor.
- Phân biệt snapshot với level/full compaction.
- Giải thích tombstone và lý do query có thể bỏ qua dữ liệu trước khi byte trên đĩa được thu hồi.
- Phân biệt DELETE, DROP SERIES, DROP MEASUREMENT và retention/shard deletion.
- Nhận biết compaction backlog, disk pressure và tác động đến read/write workload.
- Đọc đúng tên cấu hình compaction của InfluxDB 1.x và 2.x.
- Lập kế hoạch xóa dữ liệu và xác minh dung lượng sau compaction mà không can thiệp trực tiếp vào tệp nội bộ.

## 2. Nền tảng lưu trữ TSM trong InfluxDB 1.x/2.x

### 2.1. Đường đi của một lần ghi

Với InfluxDB OSS 1.x và 2.x dùng TSM, đường đi khái quát:

```mermaid
flowchart TD
    A["Write request / line protocol"] --> B["WAL: ghi bền vững"]
    B --> C["In-memory cache"]
    C --> D["Query: merge cache + TSM"]
    C --> E["Snapshot khi đạt ngưỡng / hết thời gian lạnh"]
    E --> F["TSM files mới"]
    F --> G["Level / full compaction"]
    G --> H["TSM ít file hơn, block được tổ chức tốt hơn"]
```

- **WAL (Write-Ahead Log):** ghi tuần tự các write/delete để có thể phục hồi sau restart.
- **Cache:** bản dữ liệu trong bộ nhớ được xây dựng từ WAL; query kết hợp cache với TSM trên đĩa.
- **TSM files:** tệp dữ liệu đã sắp xếp theo series và thời gian, được nén và chỉ đọc.
- **FileStore:** quản lý tập TSM đang hoạt động, thay thế tệp theo cách an toàn và loại tệp không còn được sử dụng.
- **Compactor:** lập kế hoạch và thực hiện snapshot, hợp nhất tệp, tối ưu chỉ mục và loại dữ liệu đã xóa.

Điểm quan trọng: cache snapshot tạo ra TSM để chuyển dữ liệu khỏi WAL/cache; nó không đồng nghĩa toàn bộ các TSM cũ đã được hợp nhất hoặc tất cả tombstone đã được xử lý.

### 2.2. TSM file và tính bất biến

TSM file là tệp chỉ đọc, thường được memory-map. Cấu trúc tệp gồm:

| Thành phần | Vai trò |
|---|---|
| Header | Magic number và version để nhận diện định dạng |
| Blocks | Dữ liệu series đã nén; mỗi block có checksum CRC32 |
| Index | Ánh xạ key/series và khoảng thời gian tới block trong tệp |
| Footer | Thông tin vị trí index |

Một key dữ liệu gắn với measurement, tag set và field. Giá trị trong mỗi series/field được sắp xếp theo thời gian. Việc tổ chức block và nén theo chuỗi giúp đọc đúng series/time range mà không phải quét toàn bộ dữ liệu.

Do TSM file không được sửa tại chỗ, việc xóa một phần điểm trong tệp cần cơ chế đánh dấu và viết lại. Tombstone cùng compaction giải quyết chính bài toán này.

### 2.3. Shard là phạm vi compaction và lưu trữ

InfluxDB phân chia dữ liệu theo khoảng thời gian thành shard. Một shard chứa nhiều series và một hoặc nhiều TSM file. Mỗi shard có vòng đời ghi, snapshot, compaction và xóa riêng.

- Trong InfluxDB 1.x, shard thuộc database và retention policy.
- Trong InfluxDB 2.x, shard thuộc bucket thông qua shard group.
- Một shard đang nhận write thường được gọi là **hot shard**.
- Khi không còn write trong thời gian đủ lâu, shard trở thành **cold shard** và có thể được full compaction hoặc retention service xử lý.

Shard giúp engine gom dữ liệu theo khoảng thời gian, tối ưu việc compaction và đặc biệt hữu ích khi retention hết hạn cả một vùng dữ liệu cũ.

## 3. Snapshot và compaction khác nhau thế nào?

### 3.1. Snapshot: chuyển cache/WAL thành TSM

Khi cache đạt ngưỡng bộ nhớ hoặc không nhận write trong khoảng cold duration được cấu hình, InfluxDB snapshot cache thành TSM file mới. Sau khi tệp được ghi và đồng bộ an toàn, engine có thể giải phóng phần WAL/cache tương ứng.

Snapshot giải quyết:

- Giảm dữ liệu đang nằm trong cache.
- Cho phép WAL segment cũ được thu hồi sau khi đã snapshot an toàn.
- Chuyển dữ liệu write-optimized sang định dạng TSM có thể truy vấn trực tiếp.

Snapshot không nhất thiết hợp nhất các TSM hiện có thành một tập tệp tối ưu. Một shard có thể có nhiều TSM sau nhiều lần snapshot.

### 3.2. Level compaction: hợp nhất TSM theo từng bước

Compaction định kỳ kết hợp các TSM nhỏ thành các tệp lớn hơn, tổ chức lại block cùng series và cải thiện hiệu quả đọc/nén. Trong mô tả TSM của InfluxDB 1.x, các cấp level compaction được gọi là L1 đến L4:

| Cấp | Ý nghĩa khái quát |
|---|---|
| Snapshot output / dữ liệu mới | TSM mới được tạo từ cache/WAL |
| L1 | Bắt đầu hợp nhất các tệp snapshot |
| L2 | Kết hợp nhiều tệp L1 và block của cùng series |
| L3 | Tiếp tục gom block trùng series thành cấu trúc ít phân mảnh hơn |
| L4 / full | Hoàn thiện compaction ở mức cao, tạo tập TSM tối ưu hơn |

Các cấp thấp thường ưu tiên gom tệp với chi phí CPU thấp hơn. Các cấp cao có thể phải đọc, giải nén và kết hợp block nhiều hơn, nhưng thường cải thiện compression ratio và giảm phân mảnh dữ liệu.

Không nên hiểu L1–L4 là các thư mục mà quản trị viên phải tự di chuyển tệp. Đây là trạng thái compaction do engine quản lý.

### 3.3. Full compaction và index optimization

**Full compaction** có thể chạy khi shard đã lạnh trong thời gian cấu hình hoặc khi có dữ liệu xóa cần được loại bỏ khỏi TSM. Nó tạo lại tập tệp TSM tối ưu hơn, kết hợp các bước level compaction và xử lý dữ liệu đã bị tombstone.

**Index optimization compaction** giải quyết một vấn đề khác: nhiều TSM L4 có thể làm chỉ mục series bị lặp lại trong nhiều tệp. Engine có thể tổ chức lại series/index để giảm phần chỉ mục trùng và đặt dữ liệu của cùng series gần nhau hơn.

Hai mục tiêu cần phân biệt:

- Level/full compaction chủ yếu hợp nhất và tổ chức lại block dữ liệu.
- Index optimization giảm chi phí chỉ mục và sự trùng lặp series key giữa các TSM.

### 3.4. Không nhầm TSM compaction với TSI compaction

InfluxDB có thể dùng TSI (Time Series Index) để quản lý series cardinality. TSI có LogFile và IndexFile riêng, cũng có quy trình hợp nhất/compact chỉ mục. Một số tài liệu InfluxDB 2.x mô tả L0 LogFile và L1 IndexFile; đây là thuật ngữ của đường compaction chỉ mục TSI, không phải lý do để gọi LogFile là một TSM data file.

Khi đọc log hoặc cấu hình, hãy xác định tác vụ đang xử lý:

- **TSM data compaction:** hợp nhất các block/TSM file và xử lý tombstone dữ liệu.
- **TSI index compaction:** hợp nhất log/index của chỉ mục series.

Nếu cả hai cùng chạy, CPU và I/O có thể cùng tăng. Đừng chẩn đoán mọi log có chữ compaction là một tác vụ duy nhất.

## 4. Tombstone: đánh dấu xóa trên tệp bất biến

### 4.1. Tombstone là gì?

Tombstone là metadata đánh dấu một series, key hoặc khoảng dữ liệu đã bị xóa trong một TSM file. Nó cho engine biết phần nào của dữ liệu cũ phải bị bỏ qua khi khởi động, đọc query hoặc viết lại tệp trong compaction.

Tombstone không phải bản sao của dữ liệu đã xóa và cũng không phải một TSM mới chứa dữ liệu rỗng. Nó là chỉ dấu xóa gắn với các tệp TSM bị ảnh hưởng.

### 4.2. Vòng đời xóa một phần dữ liệu

Khi nhận yêu cầu xóa trong TSM engine, trình tự khái quát:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as InfluxDB engine
    participant W as WAL / Cache
    participant F as FileStore
    participant T as TSM files
    C->>E: DELETE theo measurement/series/time
    E->>W: Ghi delete entry vào WAL
    E->>W: Loại dữ liệu tương ứng khỏi cache
    E->>F: Ghi tombstone cho TSM bị ảnh hưởng
    F->>T: Đánh dấu block/series cần bỏ qua
    Note over E,T: Query không trả dữ liệu đã xóa
    E->>F: Lên lịch compaction
    F->>T: Đọc phần còn hiệu lực, bỏ dữ liệu tombstone
    F->>T: Ghi TSM mới và thay thế tham chiếu
    Note over F,T: Tệp cũ và tombstone được thu hồi khi không còn tham chiếu
```

Chi tiết triển khai có thể khác giữa phiên bản, nhưng nguyên tắc vận hành là: delete được ghi nhận trước; dữ liệu bị xóa không còn được trả về; compaction sau đó viết lại TSM để loại bỏ dữ liệu vật lý.

### 4.3. Query xử lý tombstone như thế nào?

Trong giai đoạn giữa logical delete và compaction:

- Query engine vẫn có thể đọc TSM file cũ.
- Tombstone được áp dụng để bỏ qua block hoặc điểm đã xóa.
- Các điểm còn hiệu lực trong cùng tệp vẫn được trả về.
- Dữ liệu đã xóa không còn xuất hiện trong kết quả query dù byte của nó có thể vẫn tồn tại trong tệp TSM cũ.

Điều này cho phép InfluxDB xác nhận kết quả xóa mà không phải đồng bộ viết lại toàn bộ tệp lớn ngay trong đường xử lý DELETE.

### 4.4. Compaction thu hồi dữ liệu và tombstone

Khi compaction xử lý TSM bị ảnh hưởng:

1. Đọc các block của series liên quan.
2. Áp dụng tombstone để xác định phần cần loại bỏ.
3. Giữ lại các điểm không bị xóa.
4. Ghi các block hợp lệ vào TSM mới.
5. Cập nhật FileStore để query dùng tập tệp mới.
6. Thu hồi TSM cũ và metadata tombstone khi không còn tham chiếu an toàn.

Nếu một phần dữ liệu trong TSM file còn hiệu lực, compaction không thể xóa toàn bộ tệp cũ mà phải viết lại phần còn giữ. Nếu tất cả dữ liệu trong một shard hết retention và shard đủ điều kiện cold, retention service có thể xóa cả shard group cùng các TSM file thay vì rewrite từng point.

## 5. Các kiểu xóa trong InfluxDB 1.x và 2.x

### 5.1. InfluxDB 1.x: DELETE, DROP SERIES và DROP MEASUREMENT

InfluxQL cung cấp nhiều phạm vi xóa khác nhau:

| Lệnh | Phạm vi | Tác động tới series index |
|---|---|---|
| DELETE | Xóa các point phù hợp trong measurement/điều kiện thời gian/tag | Không tự xóa series khỏi index |
| DROP SERIES | Xóa toàn bộ point của các series khớp và bỏ series khỏi index | Có |
| DROP MEASUREMENT | Xóa mọi series và dữ liệu của measurement | Có |
| DROP SHARD | Xóa shard và metadata shard | Xóa toàn bộ shard |

Ví dụ xóa điểm của một host trong một khoảng:

```sql
DELETE FROM "cpu"
WHERE
    "host" = 'server-01'
    AND time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-02T00:00:00Z'
```

Xóa tất cả series của một host khỏi index:

```sql
DROP SERIES FROM "cpu"
WHERE "host" = 'server-01'
```

Xóa toàn bộ measurement:

```sql
DROP MEASUREMENT "cpu"
```

Các lệnh DROP có phạm vi lớn. Hãy xác minh database, retention policy, measurement và tag predicate trước khi chạy. InfluxQL DELETE không hỗ trợ lọc theo field trong WHERE; điều kiện xóa thường dựa trên measurement, tag và time.

### 5.2. InfluxDB 2.x: bucket delete API/CLI

InfluxDB 2.x dùng bucket thay cho database/retention policy theo mô hình mặc định. Có thể xóa dữ liệu bằng:

- CLI influx delete.
- HTTP API POST /api/v2/delete.

Ví dụ CLI:

```bash
influx delete \
  --bucket telemetry \
  --start '2024-01-01T00:00:00Z' \
  --stop '2024-01-02T00:00:00Z' \
  --predicate '_measurement="cpu" AND host="server-01"'
```

Ví dụ HTTP request:

```http
POST /api/v2/delete?org=example-org&bucket=telemetry
Authorization: Token YOUR_API_TOKEN
Content-Type: application/json

{
  "start": "2024-01-01T00:00:00Z",
  "stop": "2024-01-02T00:00:00Z",
  "predicate": "_measurement=\"cpu\" AND host=\"server-01\""
}
```

Trong InfluxDB OSS 2.10, delete predicate hỗ trợ time range, measurement và tag; không hỗ trợ xóa theo field. Sau khi delete request thành công, dữ liệu không còn queryable nhưng vẫn nằm trên đĩa cho đến khi compaction xử lý.

Không dùng cú pháp InfluxQL DROP SERIES/DROP MEASUREMENT để suy ra hành vi CLI delete của bucket trong mọi phiên bản. Hãy dùng API và tài liệu đúng phiên bản đang vận hành.

### 5.3. Retention khác với xóa từng point

Retention policy trong 1.x và bucket retention trong 2.x quy định thời gian giữ dữ liệu. Khi dữ liệu đã quá hạn, engine có thể xóa shard/shard group đủ điều kiện cold cùng các TSM file liên quan.

Điều này khác với DELETE:

- DELETE đánh dấu một tập point trong các tệp có thể vẫn chứa dữ liệu hợp lệ.
- Retention xóa một đơn vị lưu trữ theo khoảng thời gian khi shard group đủ điều kiện.
- Retention thường hiệu quả hơn cho dữ liệu time series cũ vì không cần giữ lại các điểm khác trong cùng shard.

Trong InfluxDB OSS 2.x, retention enforcement chỉ xóa cold shard group. Nếu backfill dữ liệu vào một khoảng đã quá retention, dữ liệu backfill có thể còn trên đĩa cho đến khi shard trở lại trạng thái cold và retention service chạy lại.

## 6. Khi nào dung lượng đĩa thực sự được thu hồi?

### 6.1. Phân biệt query visibility với file size

Sau khi DELETE hoàn tất:

| Quan sát | Trạng thái có thể xảy ra |
|---|---|
| SELECT không còn trả điểm đã xóa | Đã đạt logical delete |
| Tombstone vẫn tồn tại | Bình thường trước compaction |
| Kích thước TSM chưa giảm | Bình thường nếu chưa rewrite |
| Compaction đang chạy | Tệp mới được tạo, tệp cũ chưa thể thu hồi ngay |
| Compaction hoàn tất | Dữ liệu bị xóa được loại khỏi TSM mới; tệp cũ/tombstone có thể được thu hồi |
| Retention xóa shard group | Cả tập shard/TSM tương ứng được loại khỏi storage |

Dung lượng hiển thị ở filesystem, dashboard và công cụ giám sát có thể cập nhật khác thời điểm. FileStore phải thay thế tệp một cách an toàn; tệp cũ có thể còn được giữ trong khi query đang sử dụng tham chiếu tới nó.

### 6.2. Vì sao xóa nhiều nhưng disk không giảm?

Các nguyên nhân thường gặp:

1. **Compaction chưa đến lượt:** tombstone đã lọc query nhưng TSM cũ chưa được rewrite.
2. **Shard còn hot:** shard tiếp tục nhận write nên full compaction có thể chờ cold duration.
3. **Write rate cao:** compactor không theo kịp tốc độ snapshot và dữ liệu mới.
4. **Giới hạn CPU/I/O:** compaction throughput hoặc số tác vụ đồng thời bị giới hạn.
5. **TSM còn dữ liệu hợp lệ:** file chỉ được viết lại để loại phần bị xóa, nên dung lượng tiết kiệm ít hơn lượng byte của các điểm bị đánh dấu.
6. **Retention chưa đủ điều kiện:** shard group chưa cold hoặc chưa qua lần kiểm tra retention.
7. **Đang nhìn nhầm volume/path:** WAL, TSM, log, backup hoặc dữ liệu khác vẫn chiếm đĩa.

### 6.3. Compaction có thể cần dung lượng tạm thời

Compaction tạo TSM mới trước khi thay thế các tệp cũ. Vì vậy trong quá trình rewrite, tổng dung lượng đang dùng có thể tạm thời tăng hoặc chưa giảm. Nếu ổ đĩa đã gần đầy, compaction có thể gặp khó khăn khi cần ghi file thay thế.

Lập kế hoạch dung lượng phải tính đến:

- Dữ liệu đang ghi và WAL/cache snapshot.
- TSM hiện tại.
- Tệp mới được tạo trong compaction.
- Tombstone và log.
- Khoảng dự phòng cho write burst, backfill và recovery.

Không đợi tới khi volume hết dung lượng mới chạy xóa hàng loạt. Xóa dữ liệu có thể cần thêm I/O và dung lượng tạm thời trước khi giải phóng được dung lượng cũ.

## 7. Điều chỉnh compaction và vận hành theo phiên bản

### 7.1. Những cấu hình quan trọng

Tên cấu hình khác nhau giữa 1.x và 2.x. Luôn kiểm tra cấu hình thực tế của binary đang chạy:

| Mục đích | InfluxDB 1.x | InfluxDB 2.x |
|---|---|---|
| Thời gian shard lạnh trước full compaction | compact-full-write-cold-duration | storage-compact-full-write-cold-duration |
| Compaction throughput | compact-throughput | storage-compact-throughput |
| Burst throughput | compact-throughput-burst | storage-compact-throughput-burst |
| Số compaction đồng thời | max-concurrent-compactions | storage-max-concurrent-compactions |
| Cache snapshot khi lạnh | cache-snapshot-write-cold-duration | storage-cache-snapshot-write-cold-duration |

Không sao chép nguyên tên flag giữa hai major version. Trong InfluxDB OSS 1.x, compact-full-write-cold-duration mặc định thường là 4 giờ; cache snapshot cold duration thường là 10 phút. Đây là hai cơ chế khác nhau: một cái quyết định full compaction của TSM, cái còn lại quyết định snapshot cache.

Trong InfluxDB OSS 2.x, các cài đặt storage thường có prefix storage-. Tài liệu v2 ghi nhận từ 2.10 trở đi, storage-compact-throughput đặt sustained throughput và storage-compact-throughput-burst đặt burst throughput; ở phiên bản cũ hơn, burst setting kiểm soát cả hai mức.

### 7.2. Tăng concurrency không phải lúc nào cũng nhanh hơn

Nhiều compaction đồng thời có thể tăng tốc xử lý backlog nếu CPU và storage còn dư. Nhưng nếu disk đã bão hòa hoặc query/write đang tranh I/O, tăng concurrency có thể:

- Làm tăng độ trễ query.
- Làm tăng độ trễ write.
- Tăng queue và áp lực bộ nhớ.
- Khiến compaction tranh chấp với snapshot và TSI compaction.

Hãy điều chỉnh từng tham số trong cửa sổ bảo trì có quan sát. So sánh throughput compaction, CPU, disk utilization, query latency, write latency và dung lượng trống trước/sau thay đổi.

### 7.3. Dấu hiệu compaction backlog

| Dấu hiệu | Điều cần kiểm tra |
|---|---|
| Nhiều TSM nhỏ trong shard | Snapshot tạo tệp nhanh hơn level compaction hợp nhất |
| Tombstone tích lũy, disk chưa giảm | Delete hoàn tất nhưng full compaction chưa xử lý |
| CPU/I/O tăng theo chu kỳ | Snapshot, level/full compaction hoặc TSI compaction chạy |
| Write bị chậm hoặc cache tăng | Ingest vượt khả năng snapshot/compaction |
| Query chậm sau nhiều lần delete | Query còn phải xét dữ liệu và tombstone trước rewrite |
| Disk tăng sau delete | Compaction tạo file mới trong khi file cũ còn tồn tại |

Không kết luận compactor hỏng chỉ vì disk chưa giảm ngay sau DELETE. Hãy kiểm tra tuổi shard, write activity, cấu hình cold duration, tốc độ compaction và trạng thái file.

## 8. Quy trình xóa dữ liệu có kiểm soát

Trước một đợt xóa lớn:

1. Xác định đúng version, database/bucket, retention policy và shard group.
2. Xác định predicate, khoảng thời gian và số series/point dự kiến bị ảnh hưởng.
3. Kiểm tra backup/khả năng khôi phục và quyền thực thi lệnh.
4. Thử với một khoảng nhỏ hoặc database lab.
5. Thực hiện delete theo batch hợp lý nếu cần; tránh dồn nhiều delete lớn lên cùng shard.
6. Query lại để xác minh dữ liệu đã biến mất khỏi kết quả.
7. Theo dõi compaction, tombstone, disk I/O và dung lượng trống trong khoảng thời gian tiếp theo.
8. Chỉ kết luận disk đã được thu hồi khi filesystem/volume metrics xác nhận.

### Không thao tác trực tiếp trên tệp nội bộ

- Không tự xóa file .tsm, .wal, .tombstone, TSI LogFile hoặc IndexFile bằng lệnh filesystem.
- Không sửa, đổi tên hoặc di chuyển các file đang được FileStore quản lý.
- Không xóa tombstone để “làm sạch” thư mục; tombstone còn cần thiết để query không đọc lại dữ liệu đã xóa.
- Không kill process hoặc ngắt ổ đĩa giữa lúc compaction đang thay thế file.
- Không chạy công cụ sửa chữa/inspect lên data directory đang hoạt động nếu tài liệu yêu cầu dừng dịch vụ hoặc bản sao offline.

Các tệp nội bộ là một phần của trạng thái nhất quán. Can thiệp ngoài engine có thể làm dữ liệu xuất hiện trở lại, mất điểm hợp lệ hoặc khiến shard không mở được.

## 9. Lab: quan sát tombstone và compaction trong InfluxDB 1.8

Lab dùng database riêng tsm_lab. Không thực hiện trên database production. Các câu lệnh là InfluxQL cho InfluxDB OSS 1.8.

### 9.1. Tạo dữ liệu mẫu

Trong Influx CLI:

```sql
CREATE DATABASE "tsm_lab"
USE "tsm_lab"
```

Ghi ba điểm vào cùng series:

```sql
INSERT cpu,host=server-01,region=west usage_idle=80.0,usage_system=20.0 1704067200000000000
INSERT cpu,host=server-01,region=west usage_idle=78.0,usage_system=22.0 1704070800000000000
INSERT cpu,host=server-01,region=west usage_idle=75.0,usage_system=25.0 1704074400000000000
```

Các timestamp tương ứng với 2024-01-01 00:00, 01:00 và 02:00 UTC. Kiểm tra:

```sql
SELECT * FROM "cpu"
WHERE time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T03:00:00Z'
```

### 9.2. Xóa một khoảng dữ liệu

Xóa điểm trong giờ đầu:

```sql
DELETE FROM "cpu"
WHERE "host" = 'server-01'
  AND time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T01:00:00Z'
```

Query lại cùng khoảng:

```sql
SELECT * FROM "cpu"
WHERE time >= '2024-01-01T00:00:00Z'
  AND time < '2024-01-01T03:00:00Z'
```

Kết quả không còn điểm ở 00:00; hai điểm 01:00 và 02:00 vẫn còn. Đây là kiểm tra logical delete.

### 9.3. Quan sát trạng thái lưu trữ

Để hiểu sự khác nhau giữa logical delete và physical reclamation:

- Ghi nhận số lượng và kích thước TSM trước thao tác xóa nếu database đã có TSM.
- Chạy DELETE và xác nhận query không còn trả điểm bị xóa.
- Theo dõi shard và compaction trong log/metrics của instance.
- Sau khi compaction hoàn tất, quan sát tập TSM và dung lượng của data directory.

Với một lab nhỏ, dữ liệu có thể vẫn nằm trong cache/WAL trước khi snapshot tạo TSM. Khi đó chưa chắc có một tombstone file riêng cho điểm vừa xóa. Hãy tạo đủ dữ liệu và chờ snapshot trước khi quan sát đường TSM; không giả định mọi DELETE đều lập tức tạo một file tombstone nhìn thấy được.

### 9.4. Thử xóa toàn bộ series và measurement

Trong database lab:

```sql
DROP SERIES FROM "cpu"
WHERE "host" = 'server-01'
```

Hoặc tạo lại dữ liệu rồi thử:

```sql
DROP MEASUREMENT "cpu"
```

Quan sát sự khác nhau: DROP SERIES bỏ series khỏi index; DROP MEASUREMENT xóa toàn bộ series/data của measurement và metadata measurement. Đây là các lệnh phạm vi lớn, chỉ dùng trong database lab.

### 9.5. So sánh với retention

Trong một database thử nghiệm khác, tạo retention policy ngắn và ghi dữ liệu vào shard cũ. Khi điểm vượt retention và shard đủ điều kiện cold, retention service có thể xóa cả shard thay vì đánh dấu từng point bằng DELETE.

Không dùng DROP SHARD để thay thế retention trong vận hành thường ngày. Retention policy/bucket retention là cơ chế quản lý vòng đời tự động; DROP SHARD là thao tác quản trị trực tiếp lên shard.

## 10. Bài tập củng cố

### Bài 1 — Snapshot hay full compaction?

Cache đạt ngưỡng snapshot và tạo một TSM mới, nhưng shard vẫn có nhiều TSM cũ. Đây đã là full compaction chưa?

**Đáp án:** Chưa. Snapshot chuyển dữ liệu cache/WAL thành TSM; level/full compaction tiếp tục hợp nhất các TSM hiện có và xử lý tombstone.

### Bài 2 — Vì sao query không thấy nhưng disk chưa giảm?

DELETE trả thành công và SELECT không còn trả điểm. Tệp TSM vẫn có kích thước cũ. Giải thích.

**Đáp án:** Tombstone đã làm dữ liệu bị loại khỏi kết quả query. TSM file chỉ đọc chưa được rewrite; compaction cần chạy để tạo tệp mới không chứa điểm đã xóa và thu hồi file cũ.

### Bài 3 — DELETE và DROP SERIES

Trong InfluxDB 1.x, hai lệnh khác nhau ở điểm nào?

**Đáp án:** DELETE xóa các point phù hợp nhưng không loại series khỏi index; DROP SERIES xóa point của series và bỏ series khỏi index.

### Bài 4 — Tính đúng phạm vi xóa trong InfluxDB 2.x

Bạn cần xóa measurement cpu với tag host=server-01 trong một khoảng thời gian khỏi bucket telemetry. Predicate nên gồm những thành phần nào?

**Đáp án:** _measurement="cpu" AND host="server-01"; start/stop xác định time range qua CLI/API. InfluxDB OSS 2.10 không hỗ trợ delete predicate theo field.

### Bài 5 — Retention hay DELETE?

Bạn muốn tự động loại toàn bộ dữ liệu cũ hơn 30 ngày. Cơ chế nào phù hợp hơn?

**Đáp án:** Retention policy ở 1.x hoặc bucket retention ở 2.x. Cơ chế này có thể xóa shard/shard group đã hết hạn khi cold, thay vì phải xóa từng point.

### Bài 6 — Disk tăng tạm thời sau xóa

Vì sao disk usage có thể tăng trong lúc compaction?

**Đáp án:** Engine tạo các TSM thay thế trước khi các tệp cũ được thu hồi. Cần khoảng trống tạm thời cho quá trình rewrite.

### Bài 7 — Nhầm TSI và TSM

Log ghi compaction của LogFile/IndexFile. Có thể kết luận TSM file đang được hợp nhất không?

**Đáp án:** Không. LogFile/IndexFile là thành phần chỉ mục TSI; cần xác định loại compaction trước khi chẩn đoán TSM data files.

## 11. Checklist vận hành sau xóa

- [ ] Đã xác minh đúng major version: InfluxDB 1.x hay 2.x.
- [ ] Đã xác minh database/bucket, retention policy, measurement và time range.
- [ ] Đã chọn đúng cơ chế: DELETE, DROP SERIES, DROP MEASUREMENT hoặc retention.
- [ ] Đã xác nhận query không còn trả dữ liệu bị xóa.
- [ ] Đã hiểu tombstone có thể còn tồn tại trước compaction.
- [ ] Đã kiểm tra shard hot/cold và cold duration.
- [ ] Đã theo dõi TSM compaction và TSI index compaction riêng biệt.
- [ ] Đã bảo đảm dung lượng trống đủ cho file rewrite.
- [ ] Đã dùng đúng tên cấu hình theo phiên bản.
- [ ] Đã theo dõi CPU, I/O, write/query latency và disk usage trong/sau compaction.
- [ ] Không xóa hoặc sửa trực tiếp file nội bộ.
- [ ] Đã xác nhận dung lượng filesystem giảm trước khi báo cáo hoàn tất thu hồi.

## 12. Ghi nhớ và tài liệu tham khảo

- InfluxDB 1.x và 2.x dùng TSM với WAL, cache, TSM files và FileStore; TSM file là tệp chỉ đọc.
- Snapshot chuyển cache/WAL thành TSM; level/full compaction hợp nhất TSM và có thể loại dữ liệu đã bị tombstone.
- Tombstone làm dữ liệu đã xóa không còn queryable trước khi byte vật lý được loại khỏi TSM.
- Compaction tạo tệp thay thế; dung lượng chỉ được thu hồi khi tệp cũ và tombstone không còn được tham chiếu.
- DELETE, DROP SERIES và DROP MEASUREMENT có phạm vi khác nhau trong InfluxQL 1.x; InfluxDB 2.x dùng delete CLI/API với bucket, time range và predicate.
- Retention xóa shard/shard group đã hết hạn khi cold; đây không giống xóa từng point.
- TSM data compaction và TSI index compaction là hai công việc riêng.
- Cấu hình compaction khác tên giữa 1.x và 2.x; từ InfluxDB OSS 2.10, sustained và burst throughput được tách rõ.
- Không tự xóa file TSM/WAL/tombstone hoặc can thiệp FileStore bằng filesystem.

Tài liệu chính thức:

1. [InfluxDB 1 OSS — In-memory indexing and the TSM](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL, cache, TSM file, FileStore, compaction, tombstone và query.
2. [InfluxDB 2 OSS — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — WAL/cache/TSM/TSI và luồng ghi dữ liệu.
3. [InfluxDB 2 OSS — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/) — shard lifecycle, hot/cold, compaction và shard deletion.
4. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/) — cold duration, compaction throughput và concurrency.
5. [InfluxDB 1 OSS — Manage your database using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/database_management/) — DELETE, DROP SERIES, DROP MEASUREMENT và DROP SHARD.
6. [InfluxDB 2 OSS — Delete data](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/) — CLI/API delete, predicate và dữ liệu còn trên đĩa đến khi compaction chạy.
7. [InfluxDB 2 OSS — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — storage cache snapshot, full compaction cold duration, throughput và concurrency theo phiên bản.
