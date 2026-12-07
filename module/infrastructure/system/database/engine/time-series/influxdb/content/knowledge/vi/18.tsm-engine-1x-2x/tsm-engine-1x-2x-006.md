# Chỉ mục chuỗi trong bộ nhớ và Time Series Index

> **Chương:** Bộ máy TSM (1.x/2.x). **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học giải thích cách InfluxDB OSS 1.x/2.x lập chỉ mục measurement, tag và series để truy vấn dữ liệu chuỗi thời gian. Trọng tâm là sự khác nhau giữa chỉ mục trong bộ nhớ (`inmem`) và Time Series Index (`tsi1`), cấu trúc SeriesFile/Partition/LogFile/IndexFile, luồng ghi và đọc, compaction, tác động của series cardinality, cấu hình, chuyển đổi và công cụ kiểm tra theo phiên bản.

## 1. Mục tiêu và phạm vi

InfluxDB lưu các giá trị time-series trong TSM, nhưng để tìm được đúng dữ liệu, engine còn cần biết measurement nào tồn tại, tag key/value nào thuộc measurement và những series nào thỏa điều kiện truy vấn. Phần dữ liệu mô tả quan hệ đó được quản lý bởi **index**.

Ở các bản InfluxDB TSM đời đầu, index chủ yếu nằm trong RAM. Khi số tổ hợp measurement/tag tăng nhanh, index có thể chiếm phần lớn bộ nhớ và làm quá trình khởi động lâu hơn. **Time Series Index (TSI)** được phát triển để lưu phần lớn cấu trúc index trên đĩa, dùng memory-mapped files và page cache của hệ điều hành để đưa phần dữ liệu đang nóng vào RAM.

Sau bài này, người học có thể:

1. Giải thích index cần thiết cho việc tìm series theo measurement và tag.
2. Phân biệt index trong bộ nhớ `inmem` với index đĩa `tsi1`.
3. Phân biệt vai trò của TSI với TSM, WAL và cache dữ liệu.
4. Mô tả các thành phần SeriesFile, Index, Partition, LogFile, IndexFile, MANIFEST và FileSet.
5. Theo dõi luồng tạo series khi ghi và luồng chọn series khi truy vấn.
6. Giải thích cách TSI dùng bitmap/iterator để hợp, giao và trừ tập series ID.
7. Hiểu compaction và tombstone của TSI, đồng thời phân biệt chúng với compaction TSM.
8. Nhận diện ảnh hưởng của cardinality, tag design và working set lên RAM, disk I/O và độ trễ truy vấn.
9. Biết các khác biệt vận hành chính giữa InfluxDB 1.x và OSS 2.x, bao gồm cấu hình và công cụ rebuild/inspect.

**Phạm vi phiên bản:** nội dung tập trung vào storage engine TSM và chỉ mục `inmem`/TSI của InfluxDB OSS 1.x và 2.x. Các tên cấu hình, mặc định, đường dẫn và lệnh CLI có thể khác theo phiên bản. InfluxDB 3 dùng kiến trúc storage khác (Parquet/object store trong Core), vì vậy không áp dụng mô hình `tsi1` cho InfluxDB 3.

## 2. Vì sao InfluxDB cần chỉ mục series?

### 2.1. Point, measurement, tag set và series key

Một point InfluxDB thường có:

- Measurement: nhóm loại phép đo, ví dụ `cpu`, `temperature`.
- Tag set: tập cặp key/value dùng mô tả nguồn hoặc chiều phân tích, ví dụ `host=api-01,region=hn`.
- Field key/value: tên và giá trị phép đo, ví dụ `usage_idle=96.2`.
- Timestamp: thời điểm của point.

Ví dụ line protocol:

~~~text
cpu,host=api-01,region=hn usage_idle=96.2,usage_user=3.8 1796619600000000000
cpu,host=api-02,region=sg usage_idle=91.5,usage_user=8.5 1796619600000000000
~~~

Measurement và tag set xác định nhóm chuỗi; trong storage key của TSM, field key cũng tham gia nhận diện luồng giá trị cần đọc. Có thể hình dung series key của một field như:

~~~text
cpu,host=api-01,region=hn,usage_idle
~~~

Các điểm có cùng series key nhưng timestamp khác nhau thuộc cùng luồng giá trị. Index giúp engine tìm được series ID tương ứng với measurement/tag predicate trước khi đọc các block giá trị trong TSM.

### 2.2. Cardinality là số lượng tổ hợp series

Series cardinality tăng khi số tổ hợp measurement và tag set tăng. Ví dụ measurement `http_request` có tag `service`, `region`, `status`:

| Tag | Số giá trị |
| --- | ---: |
| service | 20 |
| region | 5 |
| status | 6 |

Nếu mọi tổ hợp đều xuất hiện, cardinality lý thuyết có thể đạt:

\[
20 \times 5 \times 6 = 600
\]

Đây chỉ là cận trên đơn giản; tag phụ thuộc nhau có thể làm số tổ hợp thực tế thấp hơn.

Lưu ý khi đối chiếu số cardinality giữa các phiên bản: glossary InfluxDB 1 mô tả cardinality bằng tổ hợp database, measurement, tag set và field key; FAQ InfluxDB 2 thường diễn giải series cardinality theo measurement và tag set. Trong khi đó, series key của luồng field trong storage TSM có field key. Vì vậy, khi so sánh số liệu hoặc ước lượng bằng công thức, hãy dùng đúng định nghĩa của lệnh/API cardinality trong phiên bản đang chạy; không so sánh hai con số nếu phạm vi đếm khác nhau.

Nếu thêm tag `request_id` gần như duy nhất cho từng request, mỗi request có thể tạo một series mới. Một hệ thống có hàng triệu container, process, session hoặc request ID có thể tạo cardinality rất cao dù số point mỗi series không lớn.

### 2.3. Index giúp trả lời câu hỏi nào?

Index hỗ trợ các truy vấn metadata và truy vấn dữ liệu:

- Measurement nào tồn tại?
- Trong measurement có tag key nào?
- Tag key có các tag value nào?
- Series nào thuộc measurement `cpu`?
- Series nào có `region=hn`?
- Tập series nào thỏa đồng thời `region=hn` và `host=api-01`?

Index không phải nơi lưu toàn bộ giá trị nhiệt độ, CPU hoặc byte counter. Các giá trị và timestamp được lưu trong TSM; index giúp định vị đúng series để engine đọc TSM hiệu quả.

### 2.4. Tag được index, field value không được index như tag

Trong mô hình TSM/InfluxQL:

- Tag key và tag value được index để lọc/nhóm series.
- Field key xuất hiện trong metadata/series key của luồng field.
- Field value không có inverted index tương tự tag value; lọc theo field value thường phải quét các point phù hợp với measurement, series và time range.

Ví dụ `WHERE host='api-01'` có thể dùng index tag để thu hẹp series. `WHERE usage_idle < 10` không có nghĩa TSI đã tạo index cho mọi giá trị `usage_idle`; engine vẫn phải đọc dữ liệu ứng viên trong time range để kiểm tra điều kiện field.

## 3. Index trong bộ nhớ (inmem)

### 3.1. Cách hoạt động

Chỉ mục `inmem` giữ cấu trúc metadata series trong bộ nhớ của tiến trình InfluxDB. Index được chia sẻ để tra cứu measurement, tag và series qua các shard. Khi một series mới xuất hiện, engine cập nhật các cấu trúc trong RAM; khi tiến trình khởi động lại, index được tái tạo từ dữ liệu lưu trữ.

Đặc điểm:

- Tra cứu metadata đang nóng trực tiếp từ RAM.
- Không cần đọc nhiều index page từ đĩa cho mỗi lần lọc tag.
- Bộ nhớ tăng theo số series và metadata liên quan.
- Thời gian dựng index khi khởi động tăng khi cardinality lớn.
- Khi RAM không đủ, tiến trình có thể chịu áp lực bộ nhớ hoặc bị hệ điều hành kết thúc.

### 3.2. Vì sao cardinality gây áp lực RAM?

Mỗi series mới bổ sung metadata cần thiết để tra cứu measurement/tag/series. Khi số series tăng, các map, set và cấu trúc quan hệ trong RAM cũng tăng. Không chỉ số point mới quyết định kích thước index: một series có một point vẫn cần metadata để engine tìm được nó.

Ví dụ:

- 10 triệu point cùng một tag set có thể tạo ít series.
- 1 triệu point với 1 triệu tag set khác nhau có thể tạo rất nhiều series.

Do đó, hai workload có cùng số point có thể có mức tiêu thụ RAM rất khác nhau.

### 3.3. Giới hạn không phải một con số cố định cho mọi máy

Tài liệu InfluxDB 1 mô tả mức 1–4 triệu series như khoảng tham khảo lịch sử cho giới hạn thường gặp của index in-memory, tùy phần cứng. Đây không phải ngưỡng cứng áp dụng cho mọi phiên bản hay mọi máy.

InfluxDB 1.x còn có cấu hình `max-series-per-database`; tài liệu cấu hình hiện hành ghi mặc định 1.000.000 và khi vượt giới hạn, point tạo series mới bị từ chối. Giá trị này là guardrail cấu hình, không phải phép đo chính xác dung lượng RAM cần thiết. Hãy kiểm tra cấu hình thực tế và phiên bản đang chạy.

### 3.4. Khi nào inmem vẫn hợp lý?

`inmem` có thể phù hợp với:

- Development, thử nghiệm hoặc môi trường ephemeral.
- Dataset nhỏ, cardinality thấp và ổn định.
- Môi trường RAM dư dả, cần index hoàn toàn nóng trong bộ nhớ.
- Hệ thống cũ cần giữ nguyên hành vi mặc định để tương thích.

Với workload production cardinality cao, đặc biệt khi tag chứa ID container/process động, index in-memory có thể trở thành nút thắt. Đây là lý do TSI được đưa vào.

## 4. Time Series Index (TSI) là gì?

### 4.1. Chuyển phần lớn index từ heap sang đĩa

TSI là chỉ mục dựa trên cấu trúc **log-structured merge tree (LSM)**. Phần index đã được compact được ghi thành các file bất biến trên đĩa và truy cập bằng memory mapping. Hệ điều hành quản lý page cache để giữ các trang index được dùng thường xuyên trong RAM; các trang ít dùng có thể nằm trên đĩa.

TSI không có nghĩa là “không dùng RAM”. Những phần như log index mới, bitmap, metadata đang hoạt động, cache kết quả series ID và page cache vẫn dùng bộ nhớ. Điểm khác biệt là toàn bộ index không cần được giữ trong heap của tiến trình như mô hình `inmem`.

### 4.2. Lợi ích chính

- Giảm phụ thuộc vào RAM theo tổng cardinality.
- Hỗ trợ dataset có số lượng series lớn hơn so với index chỉ nằm trong heap.
- Giảm lượng index phải dựng lại hoàn toàn trong RAM khi khởi động.
- Giữ dữ liệu index lạnh trên đĩa và đưa phần nóng vào page cache.
- Hỗ trợ tra cứu series theo measurement/tag bằng các cấu trúc file được sắp xếp và memory-map.

### 4.3. TSI không làm cardinality trở nên miễn phí

TSI giải quyết giới hạn của index in-memory, không xóa chi phí do cardinality gây ra:

- Nhiều series vẫn cần dung lượng lưu trữ cho metadata.
- Query trả về hàng trăm nghìn series vẫn phải hợp tập ID và đọc dữ liệu tương ứng.
- Working set lớn hơn RAM có thể làm tăng page fault và disk I/O.
- Nhiều tag value và phép lọc phức tạp vẫn tiêu tốn CPU.
- Metadata query như liệt kê toàn bộ series có thể tạo kết quả lớn.

TSI nên được xem là cách tổ chức index có khả năng mở rộng hơn, không phải lý do để đưa mọi ID duy nhất vào tag.

## 5. TSI gồm những thành phần nào?

### 5.1. Sơ đồ khái niệm

~~~mermaid
flowchart TB
    W[Point được ghi] --> SF[SeriesFile dùng chung trong database]
    SF --> SID[Series ID]
    SID --> IDX[Index của shard]
    IDX --> P[Partition theo hash]
    P --> LF[LogFile: WAL + index trong bộ nhớ]
    LF --> IF[IndexFile bất biến, memory-mapped]
    IF --> MF[MANIFEST: danh sách file và thứ tự]
    MF --> FS[FileSet snapshot cho reader]
    FS --> Q[Iterator / bitmap để lọc series]
    Q --> TSM[Đọc giá trị và timestamp từ TSM]
~~~

Sơ đồ mô tả hai phần liên quan nhưng khác nhiệm vụ: TSI tìm series; TSM lưu các giá trị theo series/time.

### 5.2. Index và Partition

- **Index:** chứa toàn bộ dataset index cho một shard.
- **Partition:** chia index của shard thành các phần nhỏ hơn; series được hash để đưa vào partition tương ứng.

Partition giúp phân chia dữ liệu index theo khóa, giảm phạm vi làm việc của từng phần và cho phép quản lý log/index file theo partition.

### 5.3. SeriesFile

SeriesFile lưu tập series key của toàn database và ánh xạ chúng với series ID. Các shard trong cùng database dùng chung SeriesFile.

Khi một series key đã tồn tại, thao tác ghi có thể tra cứu series ID cũ. Khi series key mới xuất hiện, SeriesFile cấp ID mới. ID giúp index và bitmap thao tác trên tập series mà không phải lặp lại toàn bộ chuỗi measurement/tag ở mọi bước.

SeriesFile là thành phần riêng với các index file của từng shard. Không nhầm SeriesFile dùng chung database với Index dataset riêng của mỗi shard.

### 5.4. LogFile (.tsl)

LogFile nhận các thay đổi mới của index. Nó có hai mặt:

- Log entry được ghi tuần tự xuống đĩa như một write-ahead log.
- Một index trong bộ nhớ theo dõi các measurement, tag key/value, series và tombstone mới.

Các loại entry được tài liệu TSI mô tả gồm:

- `AddSeries`
- `DeleteSeries`
- `DeleteMeasurement`
- `DeleteTagKey`
- `DeleteTagValue`

LogFile là lớp ghi mới (L0). Khi đạt ngưỡng compaction theo cấu hình, InfluxDB tạo LogFile đang hoạt động mới và compact file cũ thành IndexFile. Ngưỡng cụ thể phụ thuộc phiên bản và cấu hình.

### 5.5. IndexFile (.tsi)

IndexFile là file bất biến, được xây dựng từ LogFile hoặc bằng cách hợp nhất các IndexFile liên tiếp. File được memory-map để truy cập dữ liệu đã sắp xếp trực tiếp từ đĩa.

Tài liệu TSI mô tả các vùng chính:

- **TagBlocks:** index tag value cho một tag key.
- **MeasurementBlock:** index measurement và tag key thuộc measurement.
- **Trailer:** thông tin offset và HyperLogLog sketch phục vụ ước lượng cardinality.

IndexFile không phải file TSM chứa block giá trị. Nó là file metadata phục vụ việc tìm series.

### 5.6. MANIFEST

MANIFEST nằm trong thư mục index và liệt kê các file thuộc index cùng thứ tự cần đọc. Mỗi lần compaction thay đổi tập file, MANIFEST được cập nhật.

Nếu file đang có trên đĩa nhưng chưa được ghi vào MANIFEST, file đó có thể là file index mới đang trong quá trình compaction, chưa thuộc snapshot chính thức.

### 5.7. FileSet

FileSet là snapshot trong bộ nhớ của MANIFEST tại một thời điểm. Reader sử dụng snapshot này để nhìn thấy tập index nhất quán trong lúc compaction có thể đang thay thế file.

FileSet cũng dùng reference counting để file cũ không bị xóa khi vẫn còn reader đang sử dụng. Nhờ vậy, compaction có thể tạo tập file mới mà các query đang chạy vẫn đọc snapshot cũ an toàn.

## 6. Luồng ghi: từ series key đến LogFile

Khi InfluxDB nhận point mới, TSI xử lý metadata series theo các bước khái quát:

1. Tạo/chuẩn hóa series key từ measurement và tag set (cùng field key trong khóa lưu trữ tương ứng).
2. Tra SeriesFile; nếu đã tồn tại thì lấy series ID, nếu chưa thì cấp ID mới.
3. Gửi series ID tới Index của shard.
4. Index dùng bitmap (tài liệu mô tả Roaring bitmap) để nhận biết series ID đã được thêm hay chưa, tránh tạo bản ghi trùng.
5. Hash series để chọn Partition.
6. Partition ghi entry mới vào LogFile.
7. LogFile append entry vào WAL trên đĩa và cập nhật các cấu trúc index trong bộ nhớ.

Luồng này mô tả index metadata. Giá trị field và timestamp của point được xử lý bởi đường ghi dữ liệu của TSM: WAL dữ liệu, cache và sau đó snapshot/compaction thành TSM file. WAL của TSI và WAL của TSM có vai trò khác nhau, không phải một file log dùng chung cho cả hai chức năng.

### 6.1. Tại sao phải có index trong bộ nhớ nếu TSI lưu trên đĩa?

Series mới cần tra cứu ngay sau khi ghi. LogFile duy trì index trong bộ nhớ cho các entry mới, nhờ đó query không cần chờ LogFile được compact thành IndexFile mới có thể nhìn thấy series. Khi query chạy, engine kết hợp phần log mới với các IndexFile bất biến.

### 6.2. Ví dụ tạo series

~~~text
cpu,host=api-01,region=hn usage_idle=96.2 1796619600000000000
cpu,host=api-01,region=hn usage_user=3.8 1796619610000000000
~~~

Cùng measurement và tag set nên thuộc cùng nhóm series. Khi ghi field `usage_idle` hoặc `usage_user`, engine vẫn cần biết series metadata và field key của luồng giá trị. Điểm thứ hai không cần tạo tag set mới chỉ vì timestamp khác.

Nếu point tiếp theo đổi `host=api-02`, tag set thay đổi; đó là series mới và cần ID/index entry tương ứng.

## 7. Luồng đọc: từ điều kiện tag đến tập series ID

### 7.1. Truy vấn metadata qua iterator

TSI cung cấp các iterator để lấy danh sách đã sắp xếp:

| Iterator | Dữ liệu trả về |
| --- | --- |
| `MeasurementIterator()` | Tên measurement |
| `TagKeyIterator()` | Tag key trong một measurement |
| `TagValueIterator()` | Tag value của một tag key |
| `MeasurementSeriesIDIterator()` | Series ID thuộc measurement |
| `TagKeySeriesIDIterator()` | Series ID liên quan đến tag key |
| `TagValueSeriesIDIterator()` | Series ID có tag key/value cụ thể |

Các iterator này có thể kết hợp với nhau để tạo tập series thỏa điều kiện truy vấn.

### 7.2. Merge, Intersect và Difference

TSI mô tả ba phép kết hợp iterator chính:

- **Merge:** hợp hai tập và loại phần tử trùng.
- **Intersect:** chỉ giữ phần tử xuất hiện trong cả hai tập.
- **Difference:** giữ phần tử ở tập đầu nhưng không có trong tập thứ hai.

Ví dụ query:

~~~sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE "region" = 'hn'
  AND "host" = 'api-01'
  AND time > now() - 1h
~~~

Ở mức khái niệm, engine có thể:

1. Lấy tập series thuộc measurement `cpu`.
2. Lấy tập series có `region=hn`.
3. Lấy tập series có `host=api-01`.
4. Giao các tập series ID để giữ series thỏa đồng thời hai tag predicate.
5. Dùng các series key đã chọn để đọc field `usage_idle` từ các shard/TSM file phù hợp time range.

Với điều kiện phủ định như `region != 'test'`, engine có thể lấy tập series của measurement rồi trừ tập series có `region=test`. Tài liệu TSI minh họa truy vấn qua nhiều shard bằng cách merge iterator của từng shard trước, sau đó dùng Difference.

### 7.3. TSI không thay thế bước đọc TSM

Sau khi index xác định series ID/series key, engine vẫn cần đọc block dữ liệu trong TSM:

- Chọn shard theo database, retention policy và time range.
- Dùng series key và field key để tìm index entry trong TSM file.
- Xác định block chứa khoảng timestamp cần đọc.
- Đọc, giải nén và xử lý các giá trị.

TSI giúp giảm số series cần xét; TSM giúp định vị và đọc giá trị theo series/time. Nếu query yêu cầu field value scan trên rất nhiều point, TSI không thể thay thế chi phí đọc dữ liệu đó.

### 7.4. Tag predicate và field predicate khác nhau

| Điều kiện | Index hỗ trợ | Hệ quả |
| --- | --- | --- |
| `host='api-01'` | Tag key/value index | Thu hẹp series ID trước khi đọc TSM |
| `region='hn'` | Tag key/value index | Thu hẹp series ID |
| `usage_idle < 10` | Field value không có index tag tương tự | Phải kiểm tra giá trị của các point ứng viên trong time range |
| `time >= ...` | Chọn shard/block theo time metadata | Giảm phạm vi thời gian cần đọc |

Do đó, schema tag/field ảnh hưởng trực tiếp tới khả năng index lọc series. Đưa giá trị thay đổi liên tục như request ID vào tag sẽ tạo nhiều series; đưa thuộc tính cần filter bằng equality vào field có thể làm query phải scan nhiều giá trị hơn.

## 8. Compaction, tombstone và tính nhất quán khi đọc

### 8.1. Hai loại compaction cần phân biệt

InfluxDB TSM có compaction cho dữ liệu point; TSI có compaction cho index metadata:

| Compaction | Đầu vào | Đầu ra | Mục tiêu |
| --- | --- | --- | --- |
| TSM compaction | Cache/WAL và TSM files | TSM files được sắp xếp/nén tối ưu hơn | Tối ưu lưu trữ và đọc field values |
| TSI compaction | LogFile và IndexFile | IndexFile mới ở level cao hơn | Giảm số file index phải hợp nhất khi query |

Hai cơ chế có thể cùng tạo tải CPU và disk I/O, nhưng chúng không phải một tiến trình duy nhất. Khi phân tích hiệu năng, cần xác định compaction nào đang gây tải.

### 8.2. Từ LogFile (L0) thành IndexFile (L1)

LogFile được ghi nối tiếp để nhận series mới. Khi vượt ngưỡng cấu hình, InfluxDB tạo LogFile đang hoạt động mới và compact LogFile cũ thành IndexFile level 1 (L1). LogFile được xem là level 0 (L0).

Các IndexFile cùng level có thể tiếp tục được hợp nhất. Ví dụ hai file L1 liền kề có thể được compact thành file L2. Mục tiêu là tránh phải đọc và hợp nhất quá nhiều file nhỏ trong mỗi query.

TSI ưu tiên compaction dựa trên level và số nhóm file có thể hợp nhất. File ở level thấp thường được ưu tiên vì chưa được compact nhiều; tuy nhiên, một level cao có đủ ứng viên vẫn có thể được chọn trước.

### 8.3. Vì sao không nên hard-code ngưỡng LogFile?

Tài liệu kiến trúc TSI có ví dụ LogFile khoảng 5 MB trước khi chuyển thành IndexFile. Trong khi đó, tài liệu cấu hình InfluxDB OSS 1 hiện hành ghi mặc định `max-index-log-file-size` là `1m`; CLI `influxd inspect build-tsi` của OSS 2.x cũng ghi mặc định `--max-log-file-size` là 1.048.576 byte.

Các giá trị này phụ thuộc phiên bản và cấu hình. Khi vận hành, dùng cấu hình hiệu lực của binary đang chạy thay vì lấy ngưỡng trong ví dụ kiến trúc làm mặc định chung.

### 8.4. Tombstone cho thao tác xóa

Khi xóa series, measurement, tag key hoặc tag value, TSI có thể ghi entry xóa (tombstone) thay vì sửa trực tiếp mọi IndexFile bất biến. LogFile theo dõi tombstone trong cấu trúc bộ nhớ và bitset.

Trong quá trình đọc, tombstone được áp dụng để loại dữ liệu đã xóa khỏi kết quả. Khi compaction hợp nhất các file, metadata cũ và tombstone có thể được xử lý để tạo IndexFile mới gọn hơn.

Tombstone giúp xóa logic nhanh hơn so với sửa mọi file ngay lập tức, nhưng metadata xóa còn tồn tại cho tới khi compaction xử lý. Xóa series hàng loạt có thể gây tải CPU/I/O và làm tăng công việc compaction.

### 8.5. MANIFEST và FileSet bảo vệ reader

Khi compaction tạo IndexFile mới:

1. File mới được tạo và kiểm tra.
2. MANIFEST được cập nhật để mô tả tập file index chính thức và thứ tự đọc.
3. Reader mới lấy FileSet snapshot theo MANIFEST mới.
4. Reader đang chạy vẫn giữ tham chiếu tới FileSet cũ.
5. File cũ chỉ được giải phóng sau khi không còn reader tham chiếu.

Cơ chế này cho phép query đọc một view nhất quán trong khi compaction thay thế các file index phía sau.

## 9. So sánh inmem và tsi1

| Tiêu chí | In-memory index (inmem) | Time Series Index (tsi1) |
| --- | --- | --- |
| Nơi lưu index chính | RAM của tiến trình | IndexFile trên đĩa, truy cập qua memory mapping/page cache |
| Dữ liệu mới | Cập nhật cấu trúc in-memory index | LogFile WAL và index mới trong bộ nhớ |
| Cardinality | RAM tăng theo số series; dễ thành giới hạn | Ít phụ thuộc hơn vào heap cho toàn bộ index |
| Startup | Tái tạo index trong bộ nhớ từ dữ liệu hiện có | Mở metadata/index file và khôi phục phần log đang hoạt động |
| Read path | Tra metadata trực tiếp trong RAM | Kết hợp log in-memory và IndexFile memory-mapped |
| Chi phí chính | RAM và thời gian dựng index | Disk I/O/page cache, compaction và cache index |
| Dataset nhỏ | Có thể đơn giản, đủ nhanh | Có thể thêm chi phí file/compaction không cần thiết |
| Dataset cardinality cao | Có nguy cơ áp lực RAM/OOM | Thường phù hợp hơn |

TSI không đảm bảo mọi query nhanh hơn inmem. Nếu toàn bộ index vừa RAM, query rất nóng và dataset nhỏ, inmem có thể có lợi thế do không cần page fault. TSI hướng tới khả năng mở rộng khi index lớn hơn RAM.

## 10. Khác biệt theo thế hệ InfluxDB

### 10.1. InfluxDB 1.x

TSI được giới thiệu chính thức trong InfluxDB 1.3. Trong tài liệu cấu hình OSS 1 hiện hành:

- `index-version` quyết định loại index dùng cho shard mới.
- Mặc định là `inmem`.
- Đặt `index-version = "tsi1"` để dùng TSI cho shard mới.
- Biến môi trường tương ứng là `INFLUXDB_DATA_INDEX_VERSION`.

InfluxDB 1.11.x hỗ trợ cả `inmem` và `tsi1`; tài liệu nâng cấp khuyến nghị TSI cho phần lớn workload production, đặc biệt khi cardinality cao hoặc gặp áp lực RAM.

Điểm quan trọng: đổi cấu hình cho shard mới không tự động chuyển toàn bộ shard cũ. Các shard đang dùng index in-memory cần được chuyển đổi offline bằng `influx_inspect buildtsi` theo hướng dẫn đúng phiên bản.

### 10.2. InfluxDB OSS 2.x

InfluxDB OSS 2.x vẫn dùng storage engine TSM và tài liệu nội bộ mô tả TSI như index để tra series theo measurement/tag/field. Các công cụ quản trị dùng tên `influxd inspect`, ví dụ:

- `influxd inspect build-tsi`: dựng lại TSI index và nếu cần thì SeriesFile.
- `influxd inspect`: nhóm công cụ kiểm tra dữ liệu và index.

Đừng sao chép nguyên cấu hình `influxdb.conf` của 1.x vào mọi bản 2.x. Đường dẫn engine, lệnh CLI, flags và quy trình rebuild cần theo tài liệu của binary OSS 2.x cụ thể.

### 10.3. InfluxDB 3.x nằm ngoài mô hình TSI/TSM này

InfluxDB 3 Core ghi và lưu dữ liệu bằng Parquet storage engine; kiến trúc của InfluxDB 3 có các thành phần như WAL, queryable buffer, object store và catalog. Đây là kiến trúc khác với TSM + inmem/TSI của InfluxDB 1.x/2.x.

Vì vậy:

- Không dùng `index-version = "tsi1"` để cấu hình InfluxDB 3.
- Không dùng `influx_inspect buildtsi` hoặc `influxd inspect build-tsi` cho dữ liệu InfluxDB 3.
- Khi phân tích index/catalog của InfluxDB 3, đọc tài liệu internals của đúng edition thay vì suy luận từ TSI.

## 11. Cấu hình và theo dõi TSI

### 11.1. index-version

Trong InfluxDB OSS 1.x, cấu hình ví dụ:

~~~toml
[data]
index-version = "tsi1"
~~~

Đây là cấu hình chọn index cho shard mới trong InfluxDB 1.x. Giá trị mặc định hiện hành được tài liệu ghi là inmem; TSI cần được bật rõ ràng. Sau khi đổi, kiểm tra shard hiện có và lập kế hoạch chuyển đổi offline nếu cần.

### 11.2. max-index-log-file-size

Thiết lập này xác định kích thước LogFile trước khi compact thành IndexFile:

- Giá trị thấp hơn: LogFile compact thường xuyên hơn, giảm heap giữ index log, nhưng tăng công việc compaction và có thể giảm write throughput.
- Giá trị cao hơn: compact ít thường xuyên hơn, có thể cải thiện throughput ghi, nhưng giữ nhiều series mới trong bộ nhớ lâu hơn.

Tài liệu cấu hình OSS 1 hiện ghi mặc định `1m`. Xác minh default và tên biến môi trường của release đang triển khai trước khi điều chỉnh.

### 11.3. series-id-set-cache-size

TSI có cache cho kết quả series ID set đã tính từ tag key/value predicate. Khi query sau dùng lại predicate tương tự, cache có thể trả kết quả nhanh hơn thay vì tính lại.

Tài liệu OSS 1 hiện ghi:

- Mặc định `100` entries.
- Đặt `0` sẽ tắt cache và có thể làm query chậm.
- Chỉ tăng khi tập predicate thường dùng lớn hơn cache hiện tại và có bằng chứng từ workload.
- Tăng cache có thể làm tăng heap usage.

Cache này là cache kết quả series ID set; không phải kích thước toàn bộ TSI index và không phải giới hạn số series.

### 11.4. Adaptive cache sizing ở bản mới

Tài liệu cấu hình OSS 1 mới hơn có các tùy chọn:

- `series-id-set-cache-max-size`
- `series-id-set-cache-target-hit-rate`
- `series-id-set-cache-shrink-conservatism`

Hai tùy chọn max-size và target-hit-rate phải được cấu hình cùng nhau để bật adaptive sizing; chỉ đặt một trong hai có thể khiến InfluxDB không khởi động. Khi bật, cache tăng/giảm trong phạm vi floor/ceiling theo hit rate và eviction. Đây là tính năng theo phiên bản, không giả định có ở mọi bản 1.x.

### 11.5. Theo dõi cache bằng SHOW STATS

Với bản hỗ trợ, chạy:

~~~sql
SHOW STATS
~~~

Kiểm tra measurement `tsi1_cache`, gồm các field như:

- `hit`: số lần cache trả kết quả.
- `miss`: số lần phải tính lại.
- `eviction`: số entry bị loại.
- `shrink_eviction`: số entry bị loại khi cache thu nhỏ.
- `size`: số entry hiện tại.
- `capacity`: dung lượng entry cache được cấp.

Diễn giải theo xu hướng và workload:

- Miss/eviction tăng liên tục có thể cho thấy tập predicate lớn hơn cache.
- Hit rate cao cho thấy cache có ích với workload lặp lại.
- Tăng cache chỉ hợp lý nếu heap còn dư và query thực sự bị ảnh hưởng bởi miss.

Không tăng cache chỉ vì thấy số miss khác 0; cache luôn có thể miss khi query dùng predicate mới.

## 12. Chuyển đổi và rebuild index

### 12.1. Chuyển shard InfluxDB 1.x từ inmem sang TSI

Quy trình khái quát cho InfluxDB 1.x theo tài liệu nâng cấp:

1. Xác định version, data directory, WAL directory và danh sách shard cần chuyển.
2. Tạo backup phù hợp và kiểm tra khả năng restore.
3. Đặt `index-version = "tsi1"` trong cấu hình [data] hoặc biến môi trường tương ứng.
4. Dừng InfluxDB theo quy trình bảo trì.
5. Thực hiện chuyển index của shard hiện có bằng `influx_inspect buildtsi` theo tài liệu đúng release; công cụ có thể lọc theo database, retention policy và shard.
6. Đảm bảo quyền sở hữu file/thư mục đúng user chạy InfluxDB.
7. Khởi động lại dịch vụ và kiểm tra log, query, write và trạng thái index.

Tài liệu nâng cấp 1.11 mô tả việc xóa thư mục index của shard rồi chạy `buildtsi`. Đây là thao tác trực tiếp trên dữ liệu lưu trữ; không thực hiện thủ công nếu chưa có backup và chưa đối chiếu đúng phiên bản/hướng dẫn. Không xóa thư mục `_series` hoặc `index` theo một bài hướng dẫn khác phiên bản.

### 12.2. Rebuild TSI trên InfluxDB OSS 2.x

Tài liệu OSS 2.x yêu cầu dừng tiến trình `influxd` trước khi rebuild. Công cụ:

~~~bash
influxd inspect build-tsi
~~~

Lệnh đọc TSM index và WAL entry trong data/WAL directory để dựng lại TSI. Nếu thiếu SeriesFile, công cụ có thể dựng lại SeriesFile. Nếu thư mục TSI index đã tồn tại, lệnh có thể từ chối chạy.

Tài liệu rebuild OSS 2.x mô tả việc xóa các thư mục `_series` và `index` trước khi chạy lệnh. Đây là thao tác phá hủy index hiện có, không phải bước chẩn đoán thông thường. Chỉ thực hiện khi server đã dừng, có backup, đúng engine path và theo đúng hướng dẫn của release.

### 12.3. Tùy chọn hiệu năng của build-tsi

CLI OSS 2.x tài liệu hóa một số flags:

| Flag | Ý nghĩa |
| --- | --- |
| `--max-log-file-size` | Giới hạn lượng index giữ trong memory trước khi compact thành memory-mappable file |
| `--max-cache-size` | Giới hạn cache khi replay WAL vào TSM cache |
| `--batch-size` | Số phần tử trong batch ghi index; tăng có thể làm tăng RAM |
| `--concurrency` | Số worker dựng index |
| `--data-path` | Đường dẫn TSM data |
| `--wal-path` | Đường dẫn WAL |
| `--bucket-id`, `--shard-id` | Giới hạn phạm vi dựng index theo bucket/shard |

Nếu `--max-cache-size` quá thấp so với WAL cần replay, build có thể thất bại. Nếu batch size hoặc concurrency quá cao, quá trình dựng index có thể cần nhiều RAM hơn.

## 13. Công cụ inspect và cách điều tra

### 13.1. influx_inspect dumptsi trên InfluxDB 1.x

`influx_inspect dumptsi` in thống kê hoặc nội dung cấp thấp của một TSI index. Ví dụ:

~~~bash
influx_inspect dumptsi <index_path>
~~~

Tùy chọn hỗ trợ có thể gồm:

- `-series-file <series_path>`: đường dẫn thư mục SeriesFile; tài liệu yêu cầu khi dump chi tiết.
- `-series`: dump series thô.
- `-measurements`: dump measurement.
- `-tag-keys`: dump tag key.
- `-tag-values`: dump tag value.
- `-tag-value-series`: dump series theo tag value.
- `-measurement-filter`, `-tag-key-filter`, `-tag-value-filter`: giới hạn dữ liệu dump bằng regex.

Tool này làm việc trên một index tại một thời điểm. Đây là công cụ đọc/kiểm tra, không thay thế backup hoặc rebuild.

### 13.2. Đọc log và thống kê

Khi điều tra TSI, kết hợp:

1. Log InfluxDB lúc mở shard, đọc manifest và chạy compaction.
2. `SHOW STATS` và measurement `tsi1_cache` nếu release hỗ trợ.
3. `influx_inspect dumptsi` hoặc công cụ inspect tương ứng.
4. Cardinality theo database/measurement và số tag value.
5. So sánh thời gian query metadata với query có time/tag predicate cụ thể.

Không kết luận index hỏng chỉ từ một query chậm. Chậm có thể do cardinality lớn, cache miss, page fault, nhiều shard, TSM scan, compaction đang chạy hoặc phần cứng lưu trữ.

## 14. Cardinality, schema và hiệu năng index

### 14.1. Tránh tag có giá trị gần như duy nhất

Các tag thường có cardinality cao:

- `request_id`, `trace_id`, `session_id`.
- UUID tạo cho mỗi event.
- URL đầy đủ chứa query string hoặc ID động.
- Process ID/container ID thay đổi liên tục.
- Timestamp hoặc giá trị ngẫu nhiên được ghi thành tag.

Nếu các giá trị này không cần filter/group ở phía database, cân nhắc lưu chúng thành field hoặc xử lý ở hệ thống khác. Field value không được index như tag, vì vậy lựa chọn phải dựa trên query pattern chứ không chỉ mục tiêu giảm cardinality.

### 14.2. Chỉ dùng tag cho chiều truy vấn có giá trị

Tag phù hợp với thuộc tính:

- Có tập giá trị tương đối có kiểm soát.
- Thường xuyên dùng trong WHERE, GROUP BY hoặc phân biệt series.
- Có ý nghĩa ổn định trong suốt vòng đời dữ liệu.

Ví dụ `host`, `region`, `device_type`, `service` thường là tag hữu ích. `payload`, `message`, `stack_trace` hoặc ID duy nhất từng event thường không phải tag tốt.

### 14.3. TSI vẫn tốn RAM cho dữ liệu nóng

Với TSI, phần index cold có thể nằm trên đĩa, nhưng working set thường xuyên được query vẫn cần page cache. Một workload liên tục truy vấn hàng triệu series khác nhau có thể khiến hệ điều hành phải đọc nhiều page từ đĩa và gây I/O ngẫu nhiên.

Do đó cần theo dõi:

- Heap và RSS của InfluxDB.
- RAM còn trống/page cache của hệ điều hành.
- Disk latency, IOPS và queue depth.
- TSI cache hit/miss/eviction.
- Tỷ lệ query theo measurement/tag predicate.
- Số series được trả về mỗi query.

### 14.4. Query rộng có thể làm index trở thành nút thắt

`SHOW SERIES`, truy vấn metadata không giới hạn hoặc predicate khớp gần như mọi series có thể tạo tập ID lớn. TSI có thể tìm series hiệu quả hơn `inmem` ở cardinality cao, nhưng việc materialize và xử lý tập kết quả khổng lồ vẫn tốn CPU/RAM.

Hãy thu hẹp measurement, tag predicate và time range khi có thể; tránh yêu cầu toàn bộ series nếu mục tiêu chỉ là kiểm tra một nhóm thiết bị.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| InfluxDB OOM khi cardinality tăng | Index inmem và metadata series chiếm nhiều heap | Kiểm tra index-version, cardinality, RAM và giới hạn series |
| Startup kéo dài | In-memory index phải dựng lại nhiều metadata | Kiểm tra log startup, cân nhắc TSI theo đúng release |
| TSI query chậm sau khi đổi tag filter | Cache miss hoặc index page không nằm trong page cache | Theo dõi tsi1_cache, disk latency và working set |
| Write throughput giảm sau khi giảm log size | LogFile compact thường xuyên hơn | Đối chiếu max-index-log-file-size, CPU và compaction I/O |
| Heap tăng sau khi tăng series-id cache | Cache kết quả series ID dùng nhiều RAM hơn | Kiểm tra hit rate; giảm nếu không mang lại lợi ích |
| buildtsi không tạo được index | Thiếu quyền, sai data/WAL path hoặc trạng thái shard không phù hợp | Kiểm tra log, path, owner và hướng dẫn version |
| build-tsi OSS 2.x báo index đã tồn tại | Thư mục TSI index đang tồn tại | Chỉ xử lý offline theo hướng dẫn rebuild đúng release |
| Series vừa xóa vẫn xuất hiện trong metadata | Tombstone chưa được compaction xử lý hoặc query snapshot cũ | Kiểm tra trạng thái delete/compaction và chạy query lại |
| Query field predicate vẫn scan nhiều point | Field value không có index tag tương tự | Thêm time range/tag filter; xem lại schema và query pattern |
| TSI không làm query nhanh hơn | Query vẫn phải đọc nhiều series/field hoặc I/O bị giới hạn | Tách index lookup khỏi TSM scan khi profiling |

## 16. Lab đọc và phân tích chỉ mục

Lab dưới đây chỉ đọc/quan sát, không xóa index và không rebuild dữ liệu. Thực hiện trên môi trường InfluxDB 1.x hoặc OSS 2.x thử nghiệm có TSI.

### Bước 1. Xác định phiên bản và index type

Ghi nhận:

- Phiên bản InfluxDB (`influxd version` hoặc `influxd --version` tùy binary).
- Engine/data path và WAL path.
- Cấu hình index type nếu là InfluxDB 1.x.
- Shard/database/bucket đang được kiểm tra.

Không suy luận index type chỉ từ version; kiểm tra cấu hình và file thực tế.

### Bước 2. Quan sát series cardinality

Với InfluxDB 1.x, dùng các lệnh cardinality được hỗ trợ trong release hoặc dữ liệu monitoring. Ghi lại cardinality tổng và theo measurement nếu hệ thống cung cấp.

Với InfluxDB 2.x, dùng `SHOW SERIES CARDINALITY` qua InfluxQL compatibility hoặc hàm cardinality trong Flux nếu phiên bản hỗ trợ. Ghi rõ ngôn ngữ và phạm vi bucket/database.

### Bước 3. Inspect TSI

Với InfluxDB 1.x, xác định thư mục index của một shard thử nghiệm rồi chạy:

~~~bash
influx_inspect dumptsi <index_path>
~~~

Quan sát số file, level, kích thước và thống kê. Không chỉnh sửa hoặc xóa file trong thư mục index khi server đang chạy.

### Bước 4. So sánh predicate tag và field

Chạy hai query có cùng time range:

~~~sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE time > now() - 1h
  AND "host" = 'api-01'
~~~

~~~sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE time > now() - 1h
  AND "usage_idle" < 10
~~~

Quan sát thời gian và số series/point được đọc nếu công cụ monitoring cung cấp. Query thứ nhất có tag predicate để index thu hẹp series; query thứ hai lọc field value nên phải kiểm tra dữ liệu ứng viên trong time range.

### Bước 5. Đọc TSI cache statistics

Nếu release có measurement `tsi1_cache`, chạy:

~~~sql
SHOW STATS
~~~

Ghi nhận hit, miss, eviction, size và capacity. Thực hiện lại cùng query tag predicate để quan sát cache hit tăng khi kết quả được tái sử dụng.

### Bước 6. Tiêu chí hoàn thành

- Giải thích được vì sao inmem tăng RAM theo cardinality.
- Mô tả được TSI lưu index file trên đĩa và dùng page cache.
- Chỉ ra được SeriesFile, LogFile, IndexFile và MANIFEST.
- Phân biệt index lookup với TSM value scan.
- Giải thích được vì sao tag predicate và field predicate có chi phí khác nhau.
- Biết công cụ inspect phù hợp cho InfluxDB 1.x/2.x và hiểu rebuild là thao tác offline.

## 17. Checklist vận hành

- [ ] Đã xác định chính xác InfluxDB OSS 1.x hay OSS 2.x và release cụ thể.
- [ ] Đã xác định index type đang dùng, không suy luận từ tên TSM.
- [ ] Đã theo dõi series cardinality theo database/measurement.
- [ ] Đã đánh giá tag nào tạo tổ hợp series mới.
- [ ] Đã phân biệt field value scan với tag index lookup.
- [ ] Đã theo dõi heap, RSS, page cache và disk latency.
- [ ] Đã theo dõi TSI cache hit/miss/eviction nếu có.
- [ ] Đã xem xét tác động compaction TSI và compaction TSM riêng biệt.
- [ ] Không tăng cache/log threshold khi chưa đo workload.
- [ ] Có backup và quy trình offline trước khi build/rebuild TSI.
- [ ] Dùng đúng CLI (influx_inspect cho v1, influxd inspect cho v2).
- [ ] Không áp dụng cấu hình hoặc lệnh TSI cho InfluxDB 3.

## 18. Câu hỏi tự kiểm tra

1. **Index giải quyết vấn đề gì?** Tìm measurement/tag/series phù hợp trước khi đọc giá trị trong TSM.
2. **Điểm khác biệt chính giữa inmem và TSI?** Inmem giữ index chính trong RAM; TSI lưu index file trên đĩa và dùng memory mapping/page cache.
3. **TSI có hoàn toàn không dùng RAM không?** Không; LogFile index, bitmap, cache và page cache vẫn dùng RAM.
4. **SeriesFile có phạm vi nào?** Tập series key của database; các shard trong database dùng chung.
5. **Index có phạm vi nào?** Một shard.
6. **Partition làm gì?** Chia index của shard; series được hash vào partition tương ứng.
7. **LogFile khác IndexFile thế nào?** LogFile nhận thay đổi mới và có index trong bộ nhớ; IndexFile là file bất biến, memory-mapped.
8. **MANIFEST và FileSet làm gì?** MANIFEST ghi tập file/thứ tự; FileSet là snapshot nhất quán cho reader.
9. **Merge, Intersect, Difference có ý nghĩa gì?** Hợp, giao và trừ các tập iterator/series ID.
10. **TSI có index field value không?** Không theo cách index tag value; field value predicate vẫn cần kiểm tra point ứng viên.
11. **TSI compaction khác TSM compaction thế nào?** TSI hợp nhất index metadata; TSM tối ưu file chứa timestamp và field values.
12. **Mặc định index-version trong InfluxDB OSS 1 hiện hành là gì?** inmem; cần đặt tsi1 để dùng TSI cho shard mới.
13. **Đổi index-version có tự chuyển shard cũ không?** Không; shard hiện có cần chuyển đổi offline theo hướng dẫn.
14. **Vì sao không nên xóa thư mục index khi server đang chạy?** Có thể làm index không nhất quán hoặc khiến dữ liệu không query được; rebuild cần dừng server theo quy trình.
15. **TSI có loại bỏ chi phí cardinality không?** Không; nó giảm giới hạn heap của inmem nhưng vẫn có chi phí lưu trữ, I/O và xử lý tập series.

## 19. Tài liệu tham khảo chính thức

- [InfluxDB 1 OSS — Time Series Index (TSI) details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/): cấu trúc Index/Partition/LogFile/IndexFile, SeriesFile, write/read iterators, compaction, MANIFEST và FileSet.
- [InfluxDB 1 OSS — Configure InfluxDB OSS](https://docs.influxdata.com/influxdb/v1/administration/config/): index-version, max-index-log-file-size, series-id-set-cache-size và các giới hạn cardinality.
- [InfluxDB 1 OSS — Upgrade to InfluxDB 1.11.x](https://docs.influxdata.com/influxdb/v1/administration/upgrading/): lựa chọn inmem/TSI và chuyển đổi shard hiện có.
- [InfluxDB 1 OSS — influx_inspect](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/): dumptsi và buildtsi.
- [InfluxDB 1 OSS — Glossary](https://docs.influxdata.com/influxdb/v1/concepts/glossary/): series, series key, cardinality, tag, field và shard.
- [InfluxDB OSS 2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): WAL, cache, TSM và vai trò TSI trong việc tìm series.
- [InfluxDB OSS 2 — Rebuild the TSI index](https://docs.influxdata.com/influxdb/v2/admin/internals/tsi/rebuild-index/): quy trình offline rebuild.
- [InfluxDB OSS 2 — influxd inspect build-tsi](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/build-tsi/): cách dựng TSI từ TSM index và WAL, các flags điều chỉnh.
- [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/): kiến trúc Parquet của InfluxDB 3 Core để phân biệt với TSM/TSI.

**Kết quả cần nhớ:** inmem giữ index chủ yếu trong RAM nên cardinality cao có thể gây áp lực bộ nhớ và startup. TSI chuyển phần index đã compact sang file memory-mapped, kết hợp log index mới trong RAM và page cache để phục vụ truy vấn. TSI tìm series; TSM lưu và đọc giá trị theo series/time. TSI mở rộng khả năng cardinality nhưng không xóa chi phí của schema nhiều series, query rộng hay disk I/O.
