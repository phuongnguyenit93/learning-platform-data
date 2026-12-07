# Đường đi của dữ liệu qua WAL, cache và tệp TSM

> **Chương:** Bộ máy TSM (1.x/2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — nắm cách tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp và các thế hệ InfluxDB; thực hành thu thập, lưu giữ và tối ưu vận hành.

## 1. Bức tranh tổng thể: ghi nhanh, đọc hiệu quả

InfluxDB OSS 1.x và 2.x sử dụng storage engine dựa trên **Time-Structured Merge Tree (TSM)**. Kiến trúc này có đặc điểm của họ LSM: ghi dữ liệu mới vào vùng write-optimized trước, sau đó chuyển dần thành các tệp read-optimized để truy vấn.

Ba thành phần quan trọng nhất trên đường ghi:

1. **WAL (Write-Ahead Log):** log ghi tuần tự xuống đĩa để dữ liệu có thể khôi phục sau khi tiến trình hoặc máy chủ gặp sự cố.
2. **Cache:** bản dữ liệu mới trong bộ nhớ, giúp điểm vừa ghi có thể được truy vấn trước khi nằm trong TSM.
3. **TSM files:** các tệp dữ liệu đã sắp xếp theo series và thời gian, được nén và tối ưu cho việc đọc.

Sau đó, **compaction** hợp nhất và tổ chức lại các tệp TSM nhỏ thành những tệp phù hợp hơn cho truy vấn. Chỉ khi dữ liệu đã được ghi bền vững vào TSM, các WAL segment tương ứng mới có thể được giải phóng an toàn.

```mermaid
flowchart TD
    A["Write API / Line Protocol"] --> B["Parse và xác định shard"]
    B --> C["WAL: append log xuống đĩa"]
    C --> D["Cache: giữ điểm mới trong RAM"]
    D --> E["Snapshot / flush"]
    E --> F["TSM file mới"]
    F --> G["Compaction"]
    G --> H["TSM files đã tối ưu"]
    D --> I["Query có thể đọc dữ liệu mới"]
    H --> J["Query đọc dữ liệu bền vững"]
    I --> K["Merge kết quả Cache + TSM"]
    J --> K
```

Mục tiêu của thiết kế:

- WAL giúp bảo vệ dữ liệu mới ghi.
- Cache tránh phải chờ compaction mới có thể đọc dữ liệu.
- TSM lưu trữ nén, sắp xếp theo thời gian để truy vấn hiệu quả.
- Compaction kiểm soát số lượng file và cải thiện việc quét block.

Phạm vi bài này là InfluxDB OSS 1.x và 2.x dùng TSM engine. InfluxDB 3 có kiến trúc lưu trữ khác; không áp dụng sơ đồ WAL/cache/TSM này cho InfluxDB 3. <sup>[1], [2]</sup>

## 2. Từ point đến shard

Khi client gửi Line Protocol qua HTTP write API, InfluxDB parse measurement, tag set, field set và timestamp. Point được đưa tới shard có khoảng thời gian bao phủ timestamp đó.

### 2.1. Series key và shard

Trong mô hình TSM, dữ liệu được tổ chức theo series và field. Một series được xác định bởi measurement cùng tag set; field key phân biệt từng giá trị trong series. Timestamp xác định vị trí thời gian của point.

Ví dụ:

```text
environment,site=hn,device=sensor-01 temperature_c=31.2,humidity_pct=72.0 1765101600000000000
```

Point trên có:

- Measurement: `environment`.
- Tags: `site=hn`, `device=sensor-01`.
- Fields: `temperature_c`, `humidity_pct`.
- Timestamp: giá trị epoch nanoseconds cuối dòng.

Một shard chứa dữ liệu của một khoảng thời gian trong bucket/retention policy. Vì thế, cùng một series có thể xuất hiện ở nhiều shard khác nhau nếu timestamp trải qua nhiều shard group.

### 2.2. Khác biệt khái niệm giữa 1.x và 2.x

| InfluxDB OSS 1.x | InfluxDB OSS 2.x |
| --- | --- |
| Database chứa measurements | Organization chứa buckets |
| Retention policy xác định thời hạn lưu dữ liệu | Bucket gắn retention duration |
| Shard group thuộc database/retention policy | Shard group thuộc bucket |
| Write API thường dùng `/write` | Write API chính là `/api/v2/write`; có thể bật endpoint tương thích 1.x |

Khái niệm shard, WAL, cache và TSM vẫn nằm ở tầng storage engine. Sự khác nhau giữa database/retention policy và organization/bucket thuộc mô hình quản lý dữ liệu/API, không có nghĩa 2.x thay TSM bằng một engine khác. <sup>[2], [3]</sup>

## 3. WAL: ghi log trước để có thể khôi phục

WAL là vùng ghi tuần tự, tối ưu cho write. Thay vì ngay lập tức sắp xếp lại mọi điểm vào các tệp TSM, engine append các write vào WAL segment.

### 3.1. Trình tự ghi

Ở mức khái niệm, luồng ghi của TSM engine:

1. Nhận batch point từ write API.
2. Xác định shard và serialize dữ liệu.
3. Append dữ liệu vào WAL segment hiện hành.
4. Đồng bộ dữ liệu WAL xuống storage theo cơ chế fsync của phiên bản/cấu hình.
5. Cập nhật cache trong bộ nhớ.
6. Trả kết quả write thành công khi các điều kiện durability của engine đã được đáp ứng.

WAL là cơ sở khôi phục sau sự cố. Nếu tiến trình dừng trước khi cache được snapshot thành TSM, engine có thể đọc lại WAL để tái tạo phần cache chưa được flush.

### 3.2. WAL segment

WAL được chia thành các segment. Khi segment hiện tại đạt giới hạn hoặc được đóng theo cơ chế engine, các write tiếp theo chuyển sang segment mới. Segment giúp quản lý vòng đời log và cho phép giải phóng những phần đã được snapshot an toàn.

Trong mô tả storage engine của InfluxDB OSS 1.x, WAL segment được đóng khi đạt 10 MB. Đây là chi tiết triển khai được tài liệu 1.x ghi nhận, không nên mặc định áp dụng cùng con số cho mọi bản build 2.x hoặc mọi cấu hình. Khi vận hành, ưu tiên cấu hình và hành vi thực tế của đúng phiên bản.

WAL không phải định dạng truy vấn tối ưu. Nó là nhật ký write-optimized; dữ liệu mới được truy vấn thông qua cache, còn dữ liệu đã flush được đọc từ TSM.

### 3.3. Durability và fsync

`fsync()` yêu cầu hệ điều hành đẩy dữ liệu đang chờ ghi xuống storage theo semantics của hệ thống tệp/thiết bị. Việc đồng bộ có chi phí I/O; InfluxDB có tùy chọn trì hoãn fsync để gom nhiều write thành một lần đồng bộ.

Trong InfluxDB 1.x, cấu hình `wal-fsync-delay` điều khiển khoảng trì hoãn trước khi fsync WAL. Ở InfluxDB 2.x, tên tùy chọn tương ứng thuộc nhóm `storage-wal-fsync-delay`. Giá trị thực tế và hành vi cần đối chiếu với phiên bản đang chạy.

Tăng thời gian gom fsync có thể cải thiện throughput trên một số storage, nhưng thay đổi cửa sổ dữ liệu có thể mất khi máy chủ gặp sự cố trước khi đồng bộ. Không thay cấu hình chỉ dựa trên một benchmark ngắn; phải cân bằng throughput, latency và yêu cầu durability. <sup>[4], [5]</sup>

## 4. Cache: dữ liệu mới trong bộ nhớ

Cache là bản in-memory của các điểm đang có trong WAL và chưa hoàn tất quá trình flush vào TSM. Cache được tổ chức theo key tương ứng measurement, tag set và field; mỗi field giữ các giá trị theo thứ tự thời gian.

### 4.1. Vì sao cần cache?

Nếu mỗi write đều phải tạo hoặc sửa tệp TSM đã sắp xếp, chi phí ghi sẽ cao. Cache hấp thụ các write mới trong RAM; query có thể đọc cache cùng TSM để nhìn thấy cả dữ liệu mới và dữ liệu cũ.

Cache lưu dữ liệu chưa nén theo cách thuận tiện cho cập nhật và truy vấn gần đây. TSM files là lớp lưu trữ bền vững, nén và tối ưu scan.

### 4.2. Cache không phải nơi lưu trữ duy nhất

Cache nằm trong RAM và có thể được dựng lại bằng cách replay WAL khi engine khởi động. Nếu cache snapshot chưa hoàn tất, WAL giữ thông tin cần thiết để phục hồi.

Không được hiểu “đã thấy trong query” là “đã nằm trong TSM”. Một point mới có thể đang được phục vụ từ cache và chưa được flush thành TSM file.

### 4.3. Cache snapshot thresholds

Các ngưỡng snapshot giúp giới hạn RAM và WAL:

- **Snapshot memory threshold:** khi cache vượt ngưỡng cấu hình, engine có thể chụp cache và ghi thành TSM.
- **Maximum cache size:** giới hạn trên; nếu cache chạm giới hạn và không flush kịp, write mới có thể bị từ chối để tạo backpressure.
- **Cold duration:** nếu shard không nhận write/delete trong một khoảng thời gian cấu hình, cache có thể được snapshot dù chưa chạm ngưỡng memory.

Tên cấu hình khác nhau giữa thế hệ:

| InfluxDB 1.x | InfluxDB 2.x |
| --- | --- |
| `cache-snapshot-memory-size` | `storage-cache-snapshot-memory-size` |
| `cache-max-memory-size` | `storage-cache-max-memory-size` |
| `cache-snapshot-write-cold-duration` | `storage-cache-snapshot-write-cold-duration` |

Đây là các tùy chọn cấu hình; giá trị mặc định, đơn vị và cách truyền qua file config/CLI/environment cần tra tài liệu đúng phiên bản. Không sao chép nguyên cấu hình 1.x sang 2.x. <sup>[4], [6]</sup>

## 5. Snapshot và flush cache thành TSM

Snapshot là quá trình lấy một phần cache ổn định để ghi xuống TSM file. Engine cần snapshot khi cache vượt ngưỡng, khi shard nguội đủ lâu hoặc theo các điều kiện quản lý storage khác.

### 5.1. Các bước flush

1. Chọn phần dữ liệu cache cần snapshot.
2. Tạo snapshot nhất quán để query vẫn có thể đọc trong lúc ghi file.
3. Sắp xếp dữ liệu theo series key và timestamp.
4. Nén timestamp và value thành các block.
5. Ghi TSM file mới xuống data directory.
6. Đồng bộ file theo yêu cầu storage và đăng ký file trong FileStore.
7. Khi TSM đã được cài đặt an toàn, giải phóng cache/WAL segment tương ứng.

Nếu snapshot thất bại, WAL vẫn cần được giữ để dữ liệu có thể phục hồi. Không được xóa WAL chỉ vì đã bắt đầu tạo TSM file; chỉ giải phóng sau khi file mới được hoàn tất và được storage engine công nhận.

### 5.2. Snapshot không đồng nghĩa full compaction

Snapshot thường tạo TSM file ban đầu từ dữ liệu cache. Các file mới có thể còn nhỏ và chưa được tổ chức tối ưu cho truy vấn dài hạn. Compaction phía sau sẽ kết hợp chúng thành file lớn hơn, giảm số lượng file và cải thiện bố cục dữ liệu.

Đây là hai bước liên quan nhưng khác nhau:

- Snapshot/flush: đưa dữ liệu từ cache/WAL thành TSM bền vững.
- Level/full compaction: hợp nhất và tối ưu các TSM file đã có.

## 6. TSM file: định dạng lưu trữ đã sắp xếp và nén

TSM là viết tắt của **Time-Structured Merge Tree**. TSM file lưu dữ liệu theo series key và field, với các giá trị được tổ chức theo thời gian. Đây là định dạng read-optimized, không phải nơi engine cập nhật ngẫu nhiên từng cell như một bảng SQL.

### 6.1. Block và index

Ở mức khái niệm, một TSM file chứa:

- **Data blocks:** các block timestamp và value cho một series/field trong một khoảng thời gian.
- **Index:** ánh xạ key và time range tới vị trí block trong file.
- **Metadata/checksum:** thông tin cần để đọc và xác minh nội dung file.

Block gom các timestamp và giá trị của cùng key, sau đó nén. Timestamp thường có thể nén hiệu quả nhờ delta encoding vì chúng thường tăng đều; value dùng encoder phù hợp kiểu dữ liệu và hình dạng chuỗi.

Khi query cần một series và khoảng thời gian cụ thể, engine không cần đọc toàn bộ file. Index giúp tìm block liên quan, sau đó reader đọc và giải nén những block cần thiết.

### 6.1.1. Bố cục file TSM

Tài liệu định dạng TSM của InfluxDB 1.x mô tả bốn vùng chính:

1. **Header:** magic number và version để nhận diện định dạng file.
2. **Blocks:** các block dữ liệu; mỗi block có checksum CRC32 và payload.
3. **Index:** các entry sắp theo key rồi theo thời gian, chứa kiểu dữ liệu, số block, min/max time, offset và size.
4. **Footer:** offset trỏ tới vị trí bắt đầu của index.

Index cho phép engine xác định file có chứa key/time range cần tìm hay không, block nằm ở offset nào và cần đọc bao nhiêu byte. Reader có thể tìm index entry bằng binary search, rồi đọc tuần tự các block liên quan. Chi tiết byte-level là đặc tả nội bộ của TSM 1.x; không nên tự sửa file hoặc viết công cụ chỉnh sửa định dạng nếu không dùng đúng implementation/version. <sup>[1]</sup>

### 6.1.2. Nén timestamp và value

Timestamp và value được nén riêng để chọn encoder phù hợp:

- Timestamp có thể dùng delta encoding, scaling, run-length hoặc Simple8b tùy cấu trúc dãy thời gian.
- Float có thể dùng XOR encoding giữa các giá trị liên tiếp.
- Integer có thể dùng ZigZag và Simple8b hoặc run-length khi phù hợp.
- Boolean có thể bit-pack.
- String được nén theo block.

Lợi ích không chỉ là giảm disk usage. Block nhỏ hơn còn giảm lượng dữ liệu phải đọc từ storage khi query chỉ cần một phần series/time range. Các encoder cụ thể là chi tiết triển khai và có thể thay đổi theo định dạng/phiên bản; ứng dụng chỉ nên tương tác qua API InfluxDB. <sup>[1]</sup>

### 6.2. Vì sao TSM phù hợp chuỗi thời gian?

- Dữ liệu thường được ghi theo thời gian và có tính tăng dần.
- Một field trong series có thể được lưu thành các dãy giá trị theo timestamp.
- Compression theo kiểu dữ liệu giúp giảm dung lượng và I/O.
- Index cho phép tìm key/time range và bỏ qua block không liên quan.
- File bất biến giúp reader tránh phải xử lý cập nhật ngẫu nhiên trong cùng file.

### 6.3. TSM file không phải một file cho mỗi point

Một TSM file chứa nhiều block và nhiều key/time range. Việc tạo một file cho mỗi point sẽ tạo metadata và chi phí mở file khổng lồ. Snapshot gom dữ liệu cache thành file; compaction tiếp tục hợp nhất các file nhỏ.

## 7. Compaction: tổ chức lại TSM để đọc hiệu quả

Compaction là tác vụ nền chuyển dữ liệu từ các file nhỏ hoặc bố cục kém tối ưu sang các file TSM lớn hơn, nén và sắp xếp tốt hơn. Compactor và compaction planner phối hợp chọn file, thực hiện hợp nhất và cài đặt kết quả.

### 7.1. Level compaction

Trong TSM engine 1.x, compaction thường được mô tả qua các level:

1. **Snapshot files / level 1:** file mới được tạo từ cache snapshot.
2. **Level 2:** hợp nhất các file nhỏ hơn thành file lớn hơn.
3. **Level 3:** tiếp tục hợp nhất và giảm số file.
4. **Level 4:** mức full compaction, tạo các file lớn và read-optimized hơn.

Các level là mô hình nội bộ để hiểu tiến trình compaction, không phải thao tác người dùng phải tự chạy sau mỗi write. Lịch và điều kiện compaction do engine quản lý; chi tiết có thể thay đổi giữa phiên bản.

### 7.2. Compaction làm gì?

- Kết hợp các block của cùng series/field.
- Giảm số lượng file và index entries cần quản lý.
- Nén lại dữ liệu theo encoder phù hợp.
- Xử lý tombstone và loại dữ liệu đã bị xóa khi đủ điều kiện.
- Tối ưu cách scan dữ liệu theo key/time range.

### 7.2.1. Index optimization và full compaction

Ngoài snapshot và level compaction, tài liệu InfluxDB 1.x còn mô tả:

- **Index optimization compaction:** khi nhiều level-4 TSM file tích lũy index lớn/trùng lặp, engine có thể sắp xếp lại series để giảm overlap giữa file và thu nhỏ index cần tra cứu.
- **Full compaction:** có thể chạy khi shard nguội lâu hoặc sau delete; tạo tập TSM file tối ưu hơn và xử lý các tombstone/dữ liệu đã xóa.

Đây là các hoạt động nội bộ do compaction planner điều phối. Người vận hành nên quan sát backlog và tài nguyên thay vì cố chạy/xóa file thủ công. Chi tiết lịch chạy và điều kiện kích hoạt có thể khác theo phiên bản. <sup>[1]</sup>

### 7.3. Tại sao compaction có thể gây áp lực tài nguyên?

Compaction đọc các TSM file cũ và ghi file mới. Trong thời gian đó, storage có thể phải phục vụ đồng thời write, query và compaction. Nếu disk I/O hoặc CPU không đủ:

- Compaction backlog tăng.
- Nhiều TSM file nhỏ tồn tại lâu hơn.
- Query cần kiểm tra/đọc nhiều file hơn.
- Disk usage tạm thời tăng do file cũ và file mới cùng tồn tại cho đến khi thay thế an toàn.

Không xóa thủ công TSM file đang được engine quản lý để giải phóng dung lượng. FileStore đảm nhiệm việc cài đặt file mới và loại file cũ khi không còn reader tham chiếu. <sup>[1], [7]</sup>

## 8. Đường đọc: index, cache và TSM cùng tham gia

Dữ liệu mới chưa snapshot vẫn phải xuất hiện trong query; dữ liệu cũ đã compaction cũng phải được đọc. Vì vậy, storage engine kết hợp kết quả từ cache và các TSM file liên quan.

### 8.1. Luồng đọc khái quát

1. Query xác định database/bucket, measurement, điều kiện tag/field và time range.
2. Engine chọn shard có khoảng thời gian giao với query.
3. Index tìm các series key phù hợp với measurement và tag predicate.
4. FileStore xác định TSM file có key và time range liên quan.
5. TSM reader tìm block trong index của file, đọc và giải nén block cần thiết.
6. Engine đọc phần dữ liệu mới hơn từ cache.
7. Iterator hợp nhất dữ liệu cache và TSM theo key/time; giá trị mới hơn được ưu tiên khi có cùng point/field.
8. Kết quả được trả về query layer.

```mermaid
flowchart TD
    A["Query: measurement + tags + time range"] --> B["Chọn shard"]
    B --> C["Index: tìm series keys"]
    C --> D["FileStore / TSM indexes"]
    C --> E["Cache lookup"]
    D --> F["Đọc và giải nén block TSM"]
    E --> G["Đọc dữ liệu mới trong RAM"]
    F --> H["Merge theo key và timestamp"]
    G --> H
    H --> I["Query result"]
```

### 8.2. Vì sao query cần đọc cả cache?

Giả sử một point vừa được ghi thành công nhưng chưa đến ngưỡng snapshot. Nếu query chỉ đọc TSM, point đó sẽ không xuất hiện cho tới lần flush tiếp theo. Cache đảm bảo dữ liệu mới có thể được đọc trong khoảng chờ đó.

Query làm việc trên snapshot/copy của cache tại thời điểm xử lý để các write đến sau không làm thay đổi kết quả giữa chừng. Điều này giúp một lần query có góc nhìn nhất quán hơn trong khi ingest vẫn tiếp tục.

### 8.3. Index và TSI

Index giúp engine tìm measurement, tag values và series key mà không quét mọi point. InfluxDB 1.x/2.x có thể dùng in-memory index hoặc Time Series Index (TSI), tùy cấu hình và cách triển khai.

TSI lưu index series trên đĩa và được thiết kế để hỗ trợ cardinality lớn hơn so với việc giữ toàn bộ index trong RAM. TSI không thay TSM: TSI giúp tìm series key; TSM lưu các block dữ liệu theo series/field/time.

Phân biệt:

| Thành phần | Vai trò |
| --- | --- |
| In-memory index / TSI | Tìm measurement, tag và series key |
| WAL | Ghi log write/delete để phục hồi |
| Cache | Phục vụ dữ liệu mới chưa flush |
| TSM | Lưu block dữ liệu nén, sắp xếp theo thời gian |
| FileStore | Quản lý tập TSM file đang được sử dụng |

## 9. Update, delete và tombstone

### 9.1. Ghi điểm mới hơn vào cùng series/timestamp

Update không sửa ngẫu nhiên byte trong TSM file cũ. Write mới đi qua WAL và cache như write bình thường. Khi query hợp nhất cache với TSM, giá trị mới hơn được ưu tiên đối với field trùng key/timestamp.

Nếu write mới bổ sung field khác cho cùng point, engine có thể hợp nhất field set theo semantics của InfluxDB. Hãy phân biệt một point (measurement + tag set + timestamp) với từng field nằm trong point.

### 9.2. Delete và tombstone

Xóa dữ liệu cũng cần được ghi nhận bền vững:

1. Delete request tạo delete entry trong WAL.
2. Cache loại các giá trị khớp series/time range.
3. FileStore ghi tombstone cho các TSM file có dữ liệu bị xóa.
4. Query bỏ qua block hoặc key bị tombstone.
5. Compaction về sau ghi lại TSM file mà không chứa dữ liệu đã xóa và loại bỏ tombstone khi phù hợp.

Tombstone là dấu đánh dấu dữ liệu không còn hợp lệ trong TSM file. Vì file TSM bất biến, delete không nhất thiết lập tức thu hồi toàn bộ byte dữ liệu khỏi đĩa. Dung lượng chỉ được thu hồi vật lý sau quá trình compaction thích hợp.

### 9.3. Vì sao query sau delete vẫn có thể tốn I/O?

Trước khi compaction loại bỏ dữ liệu bị xóa, engine có thể vẫn phải đọc metadata/tombstone để biết block nào cần bỏ qua. Nhiều delete rải rác hoặc tombstone tích tụ có thể làm tăng chi phí đọc và compaction.

Không chỉnh sửa/xóa trực tiếp file tombstone hay TSM. Hãy dùng API/command được hỗ trợ và để engine quản lý vòng đời file. <sup>[1], [2]</sup>

## 10. Khôi phục sau restart

WAL là thành phần quan trọng để khôi phục dữ liệu mới chưa được snapshot:

1. Engine mở shard và xác định WAL segment còn tồn tại.
2. Đọc lại các WAL entry hợp lệ.
3. Replay write/delete vào cache và trạng thái index liên quan.
4. Dữ liệu trong cache trở lại khả dụng cho query.
5. Snapshot/compaction tiếp tục đưa dữ liệu sang TSM theo lịch engine.

Nếu dữ liệu đã được ghi vào TSM an toàn và WAL tương ứng đã được giải phóng, engine đọc dữ liệu từ TSM khi khởi động. Nếu cache snapshot đang dở dang trước khi tắt đột ngột, WAL còn lại giúp dựng lại phần chưa được flush.

### 10.1. Replay có thể kéo dài

Khởi động lại sau khi có lượng WAL lớn có thể mất thời gian vì engine phải đọc và áp dụng các log entry. Trong giai đoạn replay, shard có thể chưa sẵn sàng phục vụ toàn bộ write/query như trạng thái ổn định.

Không xóa WAL để “làm nhanh” khởi động. Làm vậy có thể loại bỏ dữ liệu chưa được snapshot. Hãy theo dõi log, tình trạng disk và thời gian replay; nếu replay thường xuyên quá lâu, tìm nguyên nhân cache/compaction không theo kịp write.

## 11. Vận hành WAL, cache và compaction

Không nên chỉ theo dõi CPU hoặc dung lượng đĩa tổng. Muốn hiểu storage engine có theo kịp ingest hay không, hãy nhìn đồng thời tốc độ write, cache, WAL, snapshot và compaction.

### 11.1. Dấu hiệu cache tăng liên tục

Nếu tốc độ ingest lớn hơn tốc độ snapshot/flush trong thời gian dài:

- Cache tiếp tục tăng.
- WAL segment tích lũy nhiều hơn.
- Snapshot có thể chạy liên tục nhưng không bắt kịp.
- Khi chạm cache maximum, engine có thể từ chối write để tránh cạn RAM.

Điều tra:

1. Kiểm tra batch size và tốc độ gửi từ client/Telegraf.
2. Kiểm tra latency và throughput của disk chứa WAL/TSM.
3. Kiểm tra snapshot/compaction có bị giới hạn CPU hoặc I/O không.
4. Kiểm tra cardinality và kích thước cache theo shard.
5. Chỉ điều chỉnh cache threshold sau khi xác định RAM còn đủ và disk có thể flush nhanh hơn.

Tăng giới hạn cache không làm storage ghi nhanh hơn; nó chỉ cho phép giữ thêm dữ liệu trong RAM trước khi backpressure xuất hiện. Nếu tốc độ flush thấp hơn write rate lâu dài, tăng cache có thể trì hoãn vấn đề và tăng nguy cơ áp lực bộ nhớ.

### 11.2. Dấu hiệu compaction backlog

- Nhiều TSM file nhỏ trong shard nóng.
- Snapshot liên tục nhưng level compaction không bắt kịp.
- Disk I/O tăng, query latency biến động.
- Dung lượng đĩa tăng do file mới được ghi trước khi file cũ có thể được loại bỏ.

Kiểm tra throughput disk, mức độ cạnh tranh giữa query/write/compaction và các giới hạn compaction đang cấu hình. Không tắt compaction để “tăng tốc ghi” nếu không hiểu hậu quả: các file nhỏ và index trùng lặp có thể làm chi phí đọc tăng dần.

### 11.3. fsync delay và write batching

Batching nhiều point trong một request giúp giảm overhead HTTP và chi phí đồng bộ WAL trên mỗi point. `wal-fsync-delay` (1.x) và `storage-wal-fsync-delay` (2.x) điều khiển thời gian gom fsync theo phiên bản.

Khi tinh chỉnh:

- Đo write latency p50/p95/p99 và throughput trước/sau.
- Xác định giới hạn mất dữ liệu chấp nhận được khi mất điện hoặc kernel crash.
- Không dùng fsync delay lớn chỉ để cải thiện benchmark throughput.
- Đảm bảo WAL nằm trên storage có độ bền và latency phù hợp.

### 11.4. Cardinality và index pressure

TSM lưu data blocks; index giữ cấu trúc tra cứu series. Nếu tag set tạo quá nhiều series duy nhất, index memory và công việc tìm series có thể tăng mạnh. TSI giúp quản lý index cardinality lớn hơn bằng cách lưu index trên đĩa, nhưng không làm cardinality cao trở nên miễn phí.

Giữ tag có giá trị ổn định và giới hạn số lượng giá trị duy nhất. Không đưa request ID, UUID ngẫu nhiên hoặc timestamp vào tag nếu chúng tạo một series mới cho từng sự kiện.
## 12. Khác biệt đường dẫn lưu trữ và cấu hình giữa 1.x/2.x

### 12.1. InfluxDB OSS 1.x

InfluxDB 1.x thường cấu hình riêng:

- `[data].dir`: thư mục TSM data.
- `[data].wal-dir`: thư mục WAL.
- `[data].wal-fsync-delay`: thời gian trì hoãn fsync.
- `[data].cache-snapshot-memory-size`, `cache-max-memory-size` và `cache-snapshot-write-cold-duration`: điều khiển cache snapshot.

Database và retention policy quyết định shard group nào chứa point. Mỗi shard có storage state tương ứng, vì vậy kiểm tra dung lượng và compaction theo shard giúp khoanh vùng shard nóng hoặc bất thường.

### 12.2. InfluxDB OSS 2.x

InfluxDB 2.x tổ chức dữ liệu theo organization và bucket. Trên đĩa, engine path có các vùng dữ liệu TSM và WAL; cấu trúc thư mục bao gồm bucket ID và shard ID. Các đường dẫn cụ thể phụ thuộc OS, package, container và cấu hình engine path.

Các tùy chọn storage có tiền tố `storage-`, ví dụ:

- `storage-cache-snapshot-memory-size`
- `storage-cache-max-memory-size`
- `storage-cache-snapshot-write-cold-duration`
- `storage-wal-fsync-delay`
- `storage-max-concurrent-compactions`
- `storage-compact-throughput`

Có thể cấu hình qua `influxd` flags, environment variables hoặc config file. Khi nhiều cách cùng đặt một giá trị, InfluxDB 2.x áp dụng thứ tự ưu tiên: flags, environment variables, config file. Kiểm tra runtime config để biết giá trị đang chạy thay vì chỉ đọc file cấu hình. <sup>[5]</sup>

### 12.3. Đừng dùng đường dẫn 1.x cho 2.x

1.x thường có data directory và WAL directory tách theo cấu hình `[data].dir` / `[data].wal-dir`. 2.x dùng engine path và bố cục bucket/shard trong `engine/data` và `engine/wal`. Không di chuyển hoặc đổi tên thư mục khi tiến trình đang chạy; khi cần chuyển storage, dùng quy trình backup/restore hoặc hướng dẫn migration đúng phiên bản.

## 13. Sơ đồ sự cố thường gặp

| Triệu chứng | Vùng cần kiểm tra trước | Ý nghĩa có thể có |
| --- | --- | --- |
| Write được chấp nhận nhưng query gần đây chậm | Cache và index | Cache lớn, series lookup tốn thời gian hoặc query đọc quá nhiều series |
| WAL tăng nhưng cache không giảm | Snapshot/flush | Snapshot không theo kịp hoặc bị chặn bởi disk/CPU |
| Cache chạm maximum, write bị từ chối | Cache threshold và compactor | Ingest nhanh hơn tốc độ persist trong thời gian dài |
| Restart mất nhiều thời gian trước khi sẵn sàng | WAL replay | Nhiều WAL entry cần đọc lại để dựng cache |
| Nhiều TSM file nhỏ, query tốn I/O | Level compaction | Compaction backlog hoặc shard nóng liên tục |
| Dung lượng không giảm ngay sau delete | Tombstone và compaction | Delete đã đánh dấu logic nhưng dữ liệu vật lý chưa được compact loại bỏ |
| Query một tag chậm khi cardinality cao | In-memory index/TSI | Nhiều series key phải quản lý hoặc lọc |

Không kết luận chỉ từ một chỉ số. Ví dụ WAL tăng có thể đi cùng ingest burst bình thường; chỉ đáng lo khi cache/compaction không bắt kịp, disk gần đầy hoặc write bị backpressure.
## 14. Bài tập tự kiểm tra có đáp án

**Câu 1.** Vai trò chính của WAL là gì?  
**Đáp án:** Ghi log write/delete bền vững để dữ liệu có thể được khôi phục sau restart hoặc sự cố trước khi cache được flush thành TSM.

**Câu 2.** Vì sao cache cần tồn tại nếu đã có WAL?  
**Đáp án:** WAL là định dạng write-optimized để phục hồi; cache là cấu trúc trong RAM để query truy cập dữ liệu mới nhanh và hợp nhất với TSM.

**Câu 3.** Một point vừa ghi nhưng chưa snapshot có thể xuất hiện trong query không?  
**Đáp án:** Có. Query storage engine hợp nhất dữ liệu cache với TSM.

**Câu 4.** Khi cache snapshot thành TSM thành công, điều gì xảy ra với WAL segment tương ứng?  
**Đáp án:** Segment có thể được giải phóng/truncate sau khi TSM file đã được ghi và cài đặt an toàn.

**Câu 5.** Snapshot khác level compaction thế nào?  
**Đáp án:** Snapshot chuyển dữ liệu cache/WAL thành TSM file; level compaction hợp nhất các TSM file đã có thành bố cục read-optimized hơn.

**Câu 6.** TSI thay thế TSM phải không?  
**Đáp án:** Không. TSI là index tìm series key; TSM là định dạng lưu data blocks.

**Câu 7.** Vì sao delete không nhất thiết giải phóng dung lượng ngay?  
**Đáp án:** Tombstone đánh dấu dữ liệu cần bỏ qua; compaction sau đó mới ghi lại file không còn dữ liệu bị xóa.

**Câu 8.** Nếu cache chạm maximum, tăng cache size có chắc giải quyết được vấn đề không?  
**Đáp án:** Không. Nếu tốc độ persist thấp hơn write rate lâu dài, tăng cache chỉ trì hoãn backpressure và tăng áp lực RAM.

**Câu 9.** InfluxDB 1.x và 2.x khác nhau ở mô hình quản lý nào nhưng vẫn có TSM?  
**Đáp án:** 1.x dùng database/retention policy; 2.x dùng organization/bucket. Cả hai vẫn sử dụng WAL/cache/TSM trong OSS TSM engine.

**Câu 10.** Có nên xóa thủ công WAL hoặc TSM file khi disk gần đầy không?  
**Đáp án:** Không. Có thể làm mất dữ liệu hoặc phá trạng thái FileStore. Cần xử lý qua cấu hình, retention, backup và quy trình quản trị được hỗ trợ.

## 15. Checklist vận hành TSM

- [ ] WAL và TSM data đặt trên storage bền vững, có dung lượng và IOPS phù hợp.
- [ ] Theo dõi WAL growth, cache usage, snapshot và compaction backlog.
- [ ] Bảo đảm cache snapshot có thể theo kịp tốc độ ingest dài hạn.
- [ ] Đặt cache maximum để bảo vệ RAM và chấp nhận cơ chế backpressure.
- [ ] Đo tác động của fsync delay và batching trên latency/durability thực tế.
- [ ] Theo dõi TSM file count và I/O theo shard.
- [ ] Không xóa thủ công WAL, TSM hoặc tombstone.
- [ ] Kiểm tra replay time sau restart và nguyên nhân WAL tích tụ.
- [ ] Theo dõi cardinality và cân nhắc TSI nếu phù hợp phiên bản/cấu hình.
- [ ] Dùng đúng tên config 1.x hoặc 2.x; không sao chép prefix cấu hình giữa hai thế hệ.
- [ ] Phân biệt database/retention policy của 1.x với organization/bucket của 2.x.
- [ ] Không áp dụng sơ đồ TSM cho InfluxDB 3.

### Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — In-memory indexing and the TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): kiến trúc WAL, cache, TSM, FileStore, compaction, block/index, read/write path, update và tombstone.
2. [InfluxDB OSS 2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): các bước ghi WAL/fsync/cache, cache replay, TSM compaction và TSI.
3. [InfluxDB 1 OSS — File system layout](https://docs.influxdata.com/influxdb/v1/concepts/file-system-layout/): data, WAL và metastore directories.
4. [InfluxDB 1 OSS — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/): data directory, WAL directory và wal-fsync-delay.
5. [InfluxDB OSS 2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): storage-cache, storage-WAL, compaction và runtime configuration.
6. [InfluxDB OSS 2 — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/): engine path, TSM data, WAL, bucket và shard directories.

**Ghi nhớ:** WAL bảo vệ write; cache làm dữ liệu mới có thể query; snapshot đưa cache xuống TSM; compaction tối ưu các TSM file. Query hợp nhất cache và TSM để thấy dữ liệu mới lẫn cũ. Tombstone đánh dấu delete cho tới khi compaction loại bỏ vật lý. Theo dõi cache/WAL/compaction cùng nhau và luôn dùng cấu hình, đường dẫn đúng phiên bản 1.x hoặc 2.x.
