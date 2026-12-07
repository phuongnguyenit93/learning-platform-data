# Snapshot cache và chuyển dữ liệu từ bộ nhớ xuống đĩa

> **Chương:** Bộ máy TSM (1.x/2.x)  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Cơ chế ghi dữ liệu, giữ cache trong bộ nhớ, snapshot cache thành TSM files và phối hợp với WAL/compaction trong InfluxDB OSS 1.x và 2.x. Bài tập trung vào đường đi của point, điều kiện snapshot, tính bền vững khi khởi động lại, cấu hình ngưỡng và chẩn đoán tình trạng cache/flush.

## 1. Vì sao InfluxDB cần snapshot cache?

InfluxDB được thiết kế cho workload time-series có tốc độ ghi cao: metrics máy chủ, độ trễ API, dữ liệu cảm biến, trạng thái thiết bị và sự kiện. Nếu mỗi point mới đều phải được chèn ngay vào các file dữ liệu đã tối ưu để đọc, hệ thống sẽ phải thực hiện nhiều thao tác đĩa nhỏ và cập nhật cấu trúc đọc thường xuyên.

Bộ máy **TSM (Time-Structured Merge Tree)** giải quyết bài toán này theo hướng ghi trước vào một vùng write-optimized, sau đó chuyển dữ liệu thành các file đọc hiệu quả hơn:

- **WAL (Write Ahead Log):** lưu các thao tác ghi gần đây trên đĩa để có thể phục hồi sau khi tiến trình khởi động lại.
- **Cache:** bản biểu diễn trong RAM của dữ liệu gần đây, cho phép query đọc ngay cả khi point chưa nằm trong TSM file.
- **Snapshot:** chụp một phần cache và ghi thành TSM file mới; sau khi file được ghi bền vững, các WAL segment tương ứng có thể được thu hồi và bộ nhớ cache snapshot được giải phóng.
- **Compaction:** gộp và tổ chức lại các TSM file đã có để giảm phân mảnh, tăng khả năng nén và tối ưu truy vấn.

Snapshot là bước chuyển dữ liệu từ cache sang TSM. Compaction là bước tổ chức lại các TSM file. Hai hoạt động liên quan nhưng có mục tiêu và điều kiện kích hoạt khác nhau.

Sau bài học, người học có thể:

- Mô tả đường đi của một write từ line protocol qua WAL và cache.
- Giải thích vì sao dữ liệu mới có thể query được trước khi snapshot.
- Phân biệt cache đang hoạt động, cache snapshot và TSM files.
- Nêu các điều kiện kích hoạt snapshot theo dung lượng và thời gian không có ghi.
- Giải thích thứ tự an toàn khi ghi TSM, cài file vào FileStore và thu hồi WAL.
- Phân biệt snapshot với level compaction, index optimization và full compaction.
- Đọc các tham số cache/WAL/compaction trong InfluxDB 1.x và 2.x.
- Nhận biết dấu hiệu cache không được snapshot kịp, WAL backlog và compaction bị nghẽn.
- Điều chỉnh cấu hình dựa trên số liệu đo, không dựa trên một giá trị mặc định áp dụng cho mọi workload.

## 2. Vị trí của cache trong kiến trúc TSM

TSM có nhiều thành phần phối hợp với nhau:

| Thành phần | Vai trò |
| --- | --- |
| Shard | Phân vùng dữ liệu theo khoảng thời gian; mỗi shard có storage engine riêng |
| WAL | Nhật ký ghi nối tiếp trên đĩa |
| Cache | Dữ liệu gần đây trong RAM, được tổ chức theo series key và field |
| TSM files | File dữ liệu nén, chỉ đọc, tối ưu cho truy vấn |
| FileStore | Quản lý danh sách TSM files đang được dùng và thay thế file an toàn |
| Compactor | Snapshot cache và thực hiện các dạng compaction trên TSM files |
| Compaction planner | Chọn file đủ điều kiện compaction và điều phối công việc |

Trong InfluxDB 1.x, dữ liệu thuộc database/retention policy và được phân vào shard group theo thời gian. Trong InfluxDB 2.x, dữ liệu thuộc bucket và cũng được phân vùng vật lý thành các shard. Mỗi shard có WAL, cache và tập TSM files riêng.

Vì cache gắn với shard, một bucket/database có thể có nhiều cache độc lập. Tham số cache không có nghĩa toàn bộ tiến trình chỉ có một cache duy nhất với một ngưỡng tổng.

### 2.1. Cache chứa những gì?

Cache giữ dữ liệu chưa được chuyển hết thành TSM files. Các point được tổ chức theo key gồm measurement, tag set và field key. Mỗi field được giữ theo một dải giá trị có thứ tự thời gian.

Cache là dữ liệu chưa nén như cách dữ liệu được mã hóa trong TSM file, nên dung lượng RAM có thể lớn hơn nhiều so với dung lượng TSM sau nén. Cache không phải một bản sao của toàn bộ lịch sử. Phần lịch sử đã snapshot nằm trong TSM files; cache chủ yếu đại diện cho dữ liệu ghi gần đây và những thay đổi đang chờ flush.

### 2.2. Cache và TSM cùng tham gia truy vấn

Một query không cần chờ cache snapshot xong mới nhìn thấy point. Storage engine đọc dữ liệu phù hợp từ TSM files và kết hợp với cache hiện hành.

Khi query bắt đầu, engine tạo snapshot nhất quán của phần cache dùng cho truy vấn. Các write đến sau thời điểm đó không làm thay đổi kết quả của query đang chạy. Trong lúc snapshot được ghi xuống đĩa, dữ liệu snapshot vẫn được giữ khả dụng để query.

Điều này giải thích vì sao có thể ghi một point và truy vấn thấy nó ngay, dù point đó chưa xuất hiện trong một TSM file mới.

## 3. Đường đi của một write: WAL trước, cache sau

Khi InfluxDB nhận một write request chứa line protocol, engine xác định shard theo timestamp của point rồi xử lý dữ liệu trong shard tương ứng.

Đường đi khái quát:

~~~mermaid
flowchart TD
    A["HTTP write: line protocol"] --> B["Chọn shard theo timestamp"]
    B --> C["Append record vào WAL"]
    C --> D["fsync WAL theo cấu hình"]
    D --> E["Cập nhật cache trong RAM"]
    E --> F["Trả xác nhận write"]
    E --> G["Query đọc cache + TSM"]
    E --> H["Điều kiện snapshot đạt"]
    H --> I["Tạo cache snapshot"]
    I --> J["Ghi TSM file và fsync"]
    J --> K["FileStore cài TSM file"]
    K --> L["Thu hồi WAL segment an toàn"]
    L --> M["Giải phóng cache snapshot"]
~~~

Trong mô hình OSS 2.x được tài liệu hóa, thứ tự xử lý một write gồm append vào WAL, ghi bền vững bằng fsync, cập nhật cache và trả phản hồi thành công sau khi dữ liệu được ghi xuống đĩa. Tài liệu storage engine 1.x cũng mô tả write được serialize, nén, ghi vào WAL, fsync và đưa vào cấu trúc bộ nhớ trước khi báo thành công.

Một batch có thể chứa point của nhiều measurement, series và tag set. Gửi batch thường hiệu quả hơn gửi từng point riêng lẻ vì giảm overhead HTTP và số lần đồng bộ ghi.

### 3.1. WAL là lớp phục hồi, không phải TSM file

WAL được thiết kế cho ghi nối tiếp nhanh. Nó chứa các bản ghi write/delete gần đây, thường được chia thành các segment có giới hạn kích thước. Khi segment hiện tại đầy, engine đóng segment đó và chuyển sang segment kế tiếp.

WAL không được tối ưu để truy vấn lịch sử như TSM. Query đọc dữ liệu mới chủ yếu thông qua cache; WAL cung cấp nguồn để dựng lại cache sau restart.

### 3.2. Vì sao dữ liệu được ghi vào cả WAL và cache?

Hai cấu trúc giải quyết hai yêu cầu khác nhau:

- WAL giữ thông tin ghi trên đĩa để khôi phục.
- Cache cung cấp đường đọc nhanh cho dữ liệu mới.

Cache không thay thế WAL vì RAM có thể mất khi tiến trình hoặc máy chủ gặp sự cố. WAL cũng không thay thế cache vì nó không phải cấu trúc đọc hiệu quả cho query thông thường.

### 3.3. fsync và thời điểm xác nhận write

fsync yêu cầu hệ điều hành đồng bộ dữ liệu file đang chờ ghi xuống thiết bị lưu trữ. Việc này tăng độ bền vững nhưng có chi phí I/O và syscall.

Tham số wal-fsync-delay trong 1.x và storage-wal-fsync-delay trong 2.x cho phép chờ một khoảng ngắn để gom nhiều lần fsync. Mặc định tài liệu cấu hình là 0s; giá trị lớn hơn 0 có thể giảm số lần fsync trên thiết bị chậm hoặc khi WAL write contention xảy ra.

Đổi lại, batching fsync làm thay đổi thời điểm dữ liệu được đồng bộ. Không tăng delay chỉ để đạt throughput cao hơn nếu chưa xác định yêu cầu durability và hành vi xác nhận write của phiên bản đang chạy.

## 4. Snapshot cache là gì?

Snapshot là quá trình lấy một tập dữ liệu trong cache và ghi nó thành TSM file. TSM file mới là file chỉ đọc, được nén và có index để engine tìm dữ liệu theo series key và time range.

Snapshot đạt ba mục tiêu:

1. **Giảm áp lực RAM:** dữ liệu snapshot có thể được loại khỏi cache sau khi đã được ghi bền vững.
2. **Thu hồi WAL:** các WAL segment đã được phản ánh an toàn trong TSM không còn cần thiết cho phục hồi và có thể được xóa/thu hồi.
3. **Tạo dữ liệu đọc được lâu dài:** point mới chuyển từ vùng write-optimized sang định dạng TSM trên đĩa.

Snapshot không phải là việc copy toàn bộ database. Nó làm việc trên cache của shard và dữ liệu tương ứng với các WAL segment đã được xử lý.

### 4.1. Cache snapshot vẫn phải đọc được trong lúc flush

Snapshot không thể biến dữ liệu thành “tạm thời không tồn tại” trong lúc ghi file. Engine giữ cache snapshot khả dụng trong thời gian tạo TSM file. Các query tiếp tục kết hợp dữ liệu snapshot với dữ liệu cache còn hoạt động và TSM files đã cài đặt.

Trong khi snapshot cũ đang được ghi, write mới tiếp tục đi vào WAL và active cache. Vì vậy engine có thể tiếp tục nhận dữ liệu mới trong khi dữ liệu của đợt snapshot trước được flush.

### 4.2. Điều kiện để thu hồi WAL

Không được xóa WAL chỉ vì đã bắt đầu tạo TSM file. WAL segment chỉ an toàn để thu hồi sau khi dữ liệu tương ứng đã được ghi thành công và TSM file đã được đồng bộ/cài đặt vào FileStore theo quy trình của engine.

Nếu snapshot thất bại trước khi TSM file được cài đặt thành công, WAL vẫn là nguồn cần thiết để khôi phục dữ liệu. Đây là lý do thứ tự ghi file, fsync, cài đặt và dọn WAL phải được engine quản lý; không tự thao tác file WAL/TSM bằng tay.

## 5. Khi nào snapshot được kích hoạt?

Có hai nhóm điều kiện chính:

- **Theo dung lượng:** cache vượt ngưỡng snapshot memory.
- **Theo thời gian không hoạt động:** shard không nhận write/delete trong một khoảng thời gian cấu hình.

Ngoài ra, việc WAL segment đóng khi đạt kích thước tối đa tham gia vào lịch snapshot/flush. Các điều kiện thực tế được engine phối hợp để tránh cache và WAL phình lên không kiểm soát.

### 5.1. cache-snapshot-memory-size

Đây là ngưỡng dung lượng cache mà khi vượt qua, storage engine bắt đầu snapshot cache và ghi dữ liệu xuống TSM để giải phóng bộ nhớ.

Trong tài liệu cấu hình OSS 1.x, giá trị mặc định phổ biến được ghi là 25m. Trong OSS 2.x, tên tham số là storage-cache-snapshot-memory-size, mặc định tài liệu hiện hành là 26214400 byte (25 MiB).

Ngưỡng thấp:
- Snapshot xảy ra thường xuyên hơn.
- Mỗi lần có thể tạo TSM file nhỏ hơn.
- Có thể tăng số lượng file và công việc compaction.

Ngưỡng cao:
- Cache có thể giữ nhiều dữ liệu hơn trước khi snapshot.
- Có thể giảm tần suất snapshot.
- Cần nhiều RAM hơn và có thể làm tăng lượng dữ liệu còn nằm trong cache/WAL khi hệ thống bận.

Không xem 25 MiB là mức tối ưu cho mọi shard. Đây là giá trị mặc định tài liệu; workload, số series, kích thước field và tốc độ ghi mới quyết định ngưỡng phù hợp.

### 5.2. cache-max-memory-size

Đây là giới hạn trên của cache mỗi shard. Khi cache vượt giới hạn này, engine có thể từ chối write mới thay vì để tiến trình tiếp tục tiêu thụ RAM không giới hạn.

Tên tham số:
- OSS 1.x: cache-max-memory-size.
- OSS 2.x: storage-cache-max-memory-size.

Tài liệu cấu hình OSS 1.x ghi giá trị mặc định thường dùng là 1g; OSS 2.x ghi 1073741824 byte (1 GiB).

cache-snapshot-memory-size là ngưỡng bắt đầu snapshot, còn cache-max-memory-size là ngưỡng bảo vệ cuối để cache không tăng vô hạn. Nếu snapshot không theo kịp tốc độ ingest, cache có thể tiến gần giới hạn trên và write sẽ bị từ chối cho đến khi snapshot/flush giải phóng được bộ nhớ.

Lỗi kiểu “cache maximum memory size exceeded” thường là dấu hiệu cần kiểm tra tốc độ ingest, WAL, snapshot và I/O; không nên chỉ tăng giới hạn RAM rồi coi như đã xử lý nguyên nhân.

### 5.3. cache-snapshot-write-cold-duration

Tham số này kích hoạt snapshot khi shard không nhận write hoặc delete trong một khoảng thời gian.

- OSS 1.x: cache-snapshot-write-cold-duration.
- OSS 2.x: storage-cache-snapshot-write-cold-duration.
- Giá trị mặc định được tài liệu cấu hình nêu là 10m / 10m0s.

Tham số này hữu ích với tải không đều. Ví dụ một batch telemetry nhỏ được ghi vào shard rồi hệ thống im lặng; nếu cache chưa đạt ngưỡng dung lượng, cold duration vẫn cho phép flush dữ liệu xuống TSM sau khoảng idle.

Cold duration không phải retention period và không có nghĩa dữ liệu chỉ được lưu trong RAM 10 phút. Dữ liệu đã được ghi vào WAL vẫn có thể được phục hồi sau restart; cold duration chỉ điều khiển thời điểm snapshot khi shard không hoạt động.

## 6. Snapshot và compaction: hai giai đoạn khác nhau

Sau nhiều đợt snapshot, shard có thể tích lũy nhiều TSM files. Các file snapshot thường tối ưu cho ghi, nhưng chưa chắc là cấu trúc đọc/nén tốt nhất cho lịch sử dài.

Compaction kết hợp các file và sắp xếp lại dữ liệu để:
- Giảm số lượng file nhỏ.
- Tổ chức giá trị của cùng series thành các dải dài hơn.
- Tăng hiệu quả nén và đọc tuần tự.
- Tối ưu index.
- Loại dữ liệu đã bị đánh dấu xóa khi compaction xử lý tombstone.

### 6.1. Các dạng compaction trong TSM

Tài liệu storage engine 1.x mô tả các giai đoạn chính:

| Giai đoạn | Mục đích |
| --- | --- |
| Snapshot | Chuyển cache/WAL thành TSM files, giải phóng cache và WAL |
| Level compaction | Gộp file theo các level 1–4 |
| Index optimization | Tổ chức lại series và index để giảm trùng lặp giữa file |
| Full compaction | Tạo tập TSM files tối ưu hơn, thường khi shard đã nguội hoặc có delete |

Level compaction bắt đầu từ các TSM file mới và dần gộp chúng lên level cao hơn. Các level thấp thường tránh một số thao tác giải nén/gộp block tốn CPU; các level cao ít thường xuyên hơn có thể tái tổ chức sâu hơn để tăng compression.

Index optimization và full compaction không phải bước bắt buộc ngay sau mọi snapshot. Engine lên lịch dựa trên số file, trạng thái shard, dữ liệu delete và các tham số compaction.

### 6.2. Vì sao snapshot liên tục không có nghĩa compaction đã theo kịp?

Một shard có thể snapshot thành công liên tục nhưng vẫn tích lũy nhiều TSM files nếu compaction không xử lý kịp. Khi đó:
- Snapshot giải phóng cache và WAL.
- TSM files vẫn được tạo.
- Compaction queue có thể tăng.
- Query phải phối hợp đọc nhiều file hơn.
- Disk I/O và CPU có thể bị compaction sử dụng đáng kể.

Theo dõi snapshot và compaction riêng biệt. Chỉ nhìn số lần snapshot thành công chưa đủ để kết luận storage engine đang khỏe.

## 7. Cấu trúc TSM file sau snapshot

TSM files là các file chỉ đọc, thường được memory-map để engine truy cập block hiệu quả. Cấu trúc file có bốn vùng chính:

~~~text
+---------+----------------------+-----------+---------+
| Header  | Blocks               | Index     | Footer  |
+---------+----------------------+-----------+---------+
| Type /  | Timestamp + values   | Series key| Index   |
| version | encoded / compressed | time range| offset  |
+---------+----------------------+-----------+---------+
~~~

- **Header:** nhận diện loại file và phiên bản format.
- **Blocks:** dữ liệu timestamp và field values đã encode/nén; block có checksum để phát hiện lỗi.
- **Index:** ánh xạ series key và time range tới offset/kích thước block trong file.
- **Footer:** giữ offset tới phần index.

Một series key trong TSM gồm measurement, tag set và một field. Các field khác nhau của cùng point có thể có index entry riêng.

Index lưu min/max time của block cùng offset và size. Khi query một series trong time range, engine có thể bỏ qua file/block không chứa khoảng thời gian đó và chỉ đọc block phù hợp.

### 7.1. Nén dữ liệu

TSM encode timestamp và value theo cấu trúc dữ liệu:
- Timestamp thường dùng delta encoding, scaling và các encoding số nguyên khi chuỗi thời gian đều.
- Float có thể dùng XOR-based encoding khi các giá trị liên tiếp gần nhau.
- Integer có thể dùng ZigZag và encoding số nguyên.
- Boolean có thể đóng gói theo bit.
- String dùng nén chuỗi.

Đây là lý do TSM file thường nhỏ hơn đáng kể so với cache chưa nén. Không nên suy ra dung lượng RAM từ dung lượng TSM trên đĩa bằng một tỷ lệ cố định; compression phụ thuộc loại field và hình dạng dữ liệu.

## 8. Ví dụ một shard đi qua chu kỳ snapshot

Giả sử một shard của measurement sensor_readings nhận dữ liệu nhiệt độ từ nhiều thiết bị.

- Telegraf gửi các batch line protocol.
- Mỗi write được ghi vào WAL và cập nhật cache.
- Query chạy ngay sau write vẫn nhìn thấy các point mới.
- Khi cache đạt cache-snapshot-memory-size, engine bắt đầu snapshot.
- Trong lúc snapshot, write mới tiếp tục vào WAL và active cache.
- TSM file được ghi và đồng bộ.
- FileStore cài file mới; WAL segment đã được phản ánh trong file có thể được thu hồi.
- Cache snapshot cũ được giải phóng.
- Các TSM files mới tiếp tục được level compaction khi đủ điều kiện.

Ví dụ cấu hình mặc định tài liệu thường gặp: snapshot threshold khoảng 25 MiB, cache maximum khoảng 1 GiB, cold snapshot khoảng 10 phút. Các giá trị này là mốc tham khảo theo tài liệu phiên bản, không phải công thức dung lượng cho hệ thống production.

### 8.1. Vì sao query vẫn thấy dữ liệu khi snapshot đang chạy?

Giả sử:
- Cache A chứa các point trước thời điểm snapshot.
- Engine tạo snapshot view từ Cache A.
- Cache snapshot A được ghi thành TSM.
- Cache B nhận các write mới trong khi A đang flush.

Query đọc các TSM files đã cài, snapshot cache còn khả dụng và active cache B. Khi TSM file mới được cài thành công, engine chuyển sang đọc file đó; sau khi snapshot cache và WAL cũ không còn cần thiết, chúng được giải phóng.

Cơ chế này giúp quá trình chuyển dữ liệu xuống đĩa diễn ra mà không cần dừng toàn bộ write/query của shard.

## 9. Cấu hình trong InfluxDB OSS 1.x

InfluxDB 1.x dùng nhóm cấu hình [data] trong file influxdb.conf hoặc các biến môi trường INFLUXDB_DATA_*.

Ví dụ TOML minh họa:

~~~toml
[data]
  cache-snapshot-memory-size = "25m"
  cache-max-memory-size = "1g"
  cache-snapshot-write-cold-duration = "10m"
  wal-fsync-delay = "0s"
~~~

Ý nghĩa:
- cache-snapshot-memory-size: ngưỡng bắt đầu snapshot.
- cache-max-memory-size: giới hạn cache trước khi từ chối write.
- cache-snapshot-write-cold-duration: snapshot khi shard không có write/delete trong khoảng idle.
- wal-fsync-delay: chờ trước khi fsync để gom nhiều thao tác đồng bộ.

Các biến môi trường tương ứng gồm:
- INFLUXDB_DATA_CACHE_SNAPSHOT_MEMORY_SIZE
- INFLUXDB_DATA_CACHE_MAX_MEMORY_SIZE
- INFLUXDB_DATA_CACHE_SNAPSHOT_WRITE_COLD_DURATION
- INFLUXDB_DATA_WAL_FSYNC_DELAY

Giá trị mặc định được ghi trong tài liệu OSS 1.x có thể khác giữa bản phát hành/nhánh cũ. Kiểm tra cấu hình thực tế của đúng binary trước khi dựa vào default; không sao chép một config từ InfluxDB 0.x hoặc bản Enterprise rồi giả định mọi tên tham số giống nhau.

### 9.1. Đường dẫn WAL và TSM

Trong OSS 1.x:
- data.dir là nơi lưu TSM data.
- data.wal-dir là nơi lưu WAL.
- wal-fsync-delay điều khiển batching fsync.
- index-version điều khiển loại index cho shard mới trong các bản có hỗ trợ lựa chọn này.

Có thể đặt WAL và TSM data trên các volume phù hợp với đặc tính I/O của hạ tầng. Nếu tách ổ, phải bảo đảm cả hai đều có độ bền vững và được backup/giám sát; tách đường dẫn không tự tạo HA hay bản sao dữ liệu.

## 10. Cấu hình trong InfluxDB OSS 2.x

OSS 2.x tiếp tục dùng TSM storage engine, nhưng tên cấu hình đã chuyển sang storage-* và biến môi trường INFLUXD_STORAGE_*.

Ví dụ YAML:

~~~yaml
storage-cache-snapshot-memory-size: 26214400
storage-cache-max-memory-size: 1073741824
storage-cache-snapshot-write-cold-duration: 10m0s
storage-wal-fsync-delay: 0s
~~~

Các giá trị trong ví dụ tương ứng với tài liệu cấu hình OSS 2.x:
- 26214400 byte: ngưỡng snapshot 25 MiB.
- 1073741824 byte: cache maximum 1 GiB.
- 10m0s: snapshot khi shard không có write/delete trong 10 phút.
- 0s: không thêm delay batching fsync.

Biến môi trường:
- INFLUXD_STORAGE_CACHE_SNAPSHOT_MEMORY_SIZE
- INFLUXD_STORAGE_CACHE_MAX_MEMORY_SIZE
- INFLUXD_STORAGE_CACHE_SNAPSHOT_WRITE_COLD_DURATION
- INFLUXD_STORAGE_WAL_FSYNC_DELAY

Có thể đặt bằng influxd flags, biến môi trường hoặc file cấu hình. Trong OSS 2.x, thứ tự ưu tiên là flags, sau đó environment variables, rồi file config. Khi thay đổi, kiểm tra runtime configuration và log startup để xác nhận giá trị thực sự có hiệu lực.

### 10.1. WAL flush khi shutdown

OSS 2.x có tùy chọn storage-wal-flush-on-shutdown. Khi bật, InfluxDB snapshot/flush WAL trước khi hoàn tất shutdown. Tài liệu nêu tùy chọn này hữu ích trong một số tình huống upgrade/downgrade để tránh vấn đề tương thích định dạng WAL.

Đây không phải điều kiện duy nhất để dữ liệu được bền vững khi restart. Bình thường WAL được dùng để dựng lại cache sau khi khởi động. Không xóa WAL thủ công hoặc tắt durability chỉ vì muốn shutdown nhanh.

## 11. Điều chỉnh snapshot threshold và cache maximum

### 11.1. Chọn khoảng cách hợp lý giữa hai ngưỡng

cache-snapshot-memory-size nên thấp hơn cache-max-memory-size đủ nhiều để engine có thời gian snapshot và giải phóng bộ nhớ trước khi chạm giới hạn từ chối write.

Nếu hai ngưỡng quá gần nhau:
- Snapshot có thể bắt đầu nhưng không đủ headroom để hấp thụ write mới.
- Burst ingest có thể đẩy cache tới giới hạn.
- Write có thể bị từ chối khi snapshot chưa theo kịp.

Nếu snapshot threshold quá thấp:
- Snapshot xảy ra thường xuyên.
- Có thể tạo nhiều file TSM nhỏ.
- Compaction phải xử lý nhiều file hơn.

Nếu threshold quá cao:
- Cache giữ nhiều dữ liệu RAM hơn.
- Áp lực bộ nhớ tăng, đặc biệt khi nhiều shard đang hoạt động.
- WAL có thể tồn tại lâu hơn trước khi dữ liệu được snapshot.

### 11.2. Nhớ rằng ngưỡng áp dụng theo shard

Giả sử có 20 shard đang nhận dữ liệu, mỗi shard có thể giữ cache riêng. Không thể lấy cache-max-memory-size = 1 GiB rồi kết luận tổng bộ nhớ cache của tiến trình luôn tối đa 1 GiB.

Tổng áp lực RAM phụ thuộc:
- Số shard đang hoạt động.
- Cache thực tế mỗi shard.
- Số series và field.
- Tốc độ ingest và mức độ cập nhật.
- Cache snapshot đang được ghi.
- Index và các cấu trúc bộ nhớ khác của tiến trình.

Do đó, phải giám sát RAM tiến trình và cache per-shard/engine metrics nếu phiên bản cung cấp. Tăng cache maximum trong môi trường nhiều shard có thể làm tăng rủi ro OOM.

### 11.3. Cold duration và workload không đều

Với workload burst:
- Một batch lớn có thể chạm snapshot threshold ngay.
- Khi hết batch, cold duration có thể kích hoạt snapshot cho phần dữ liệu còn lại.
- Nếu cold duration quá dài, cache có thể giữ dữ liệu lâu hơn cần thiết.
- Nếu quá ngắn, shard ít hoạt động có thể tạo nhiều snapshot nhỏ.

Không chỉnh cold duration chỉ dựa trên mục tiêu “đẩy dữ liệu xuống đĩa càng sớm càng tốt”. WAL đã giữ vai trò phục hồi; hãy cân bằng RAM, kích thước file và chi phí compaction.

## 12. WAL fsync, batch write và durability

### 12.1. wal-fsync-delay / storage-wal-fsync-delay

Giá trị 0s có nghĩa không thêm khoảng chờ để gom fsync. Một duration lớn hơn 0 cho phép nhiều write chia sẻ một lần fsync, giảm contention ở một số loại storage.

Trade-off:
- Delay thấp: xác nhận write gắn sát hơn với fsync, nhưng có thể tăng chi phí I/O.
- Delay cao: có thể tăng throughput, nhưng dữ liệu chưa fsync phải chờ lâu hơn và cửa sổ rủi ro khi sự cố tăng.

Tài liệu OSS 1.x gợi ý khoảng 0–100 ms cho một số ổ không phải SSD; đây là gợi ý theo điều kiện cụ thể, không phải giá trị bắt buộc. Hãy benchmark với ổ đĩa và mức tải thực tế.

### 12.2. Batch write giúp giảm overhead

Một request có thể chứa nhiều point. Batch hợp lý giúp giảm:
- Số HTTP request.
- Overhead parse và dispatch.
- Số lần đồng bộ WAL trong các cấu hình phù hợp.

Không có một batch size tối ưu cho mọi hệ thống. Kích thước batch phải cân bằng throughput, latency, payload size, retry và khả năng chịu lỗi ở client. Nếu batch quá lớn, retry có thể tốn kém và một lỗi payload có thể ảnh hưởng nhiều point hơn.

### 12.3. WAL không thay thế backup

WAL giúp phục hồi dữ liệu đã ghi khi tiến trình khởi động lại hoặc gặp lỗi trước snapshot. Nó không bảo vệ khỏi:
- Mất toàn bộ ổ đĩa chứa WAL.
- Hỏng filesystem hoặc thiết bị lưu trữ.
- Xóa nhầm cả WAL và TSM.
- Mất máy chủ hoặc thảm họa tại site.
- Lỗi logic đã ghi dữ liệu sai.

Cần có backup/restore phù hợp, giám sát dung lượng và độ bền vững của volume. Không xem WAL như một bản backup độc lập.

## 13. Compaction throughput và áp lực I/O

Snapshot ghi TSM file mới; compaction tiếp tục đọc và ghi lại các TSM files đã có. Hai loại công việc có thể cạnh tranh CPU và disk I/O với ingest/query.

Các tham số liên quan trong OSS 2.x gồm:
- storage-compact-throughput
- storage-compact-throughput-burst
- storage-max-concurrent-compactions
- storage-compact-full-write-cold-duration

### 13.1. Throughput limit

storage-compact-throughput-burst giới hạn tốc độ ghi compaction tối đa. Trong OSS 2.10 trở lên, storage-compact-throughput là giới hạn sustained độc lập với burst. Ở các phiên bản trước, burst setting cũng điều khiển sustained throughput.

Nếu giới hạn quá thấp:
- Compaction có thể tích lũy backlog.
- TSM files nhỏ tăng lên.
- Query phải phối hợp đọc nhiều file.
- Dữ liệu cũ có thể chưa được tối ưu kịp.

Nếu giới hạn quá cao:
- Compaction có thể cạnh tranh I/O với WAL, snapshot và query.
- Latency ghi/đọc có thể tăng dù compaction hoàn thành nhanh hơn.

Tăng throughput khi hạ tầng lưu trữ đã được nâng cấp và có đủ headroom; luôn theo dõi tác động tới ingest và query.

### 13.2. Số compaction chạy đồng thời

storage-max-concurrent-compactions giới hạn số full/level compactions chạy đồng thời. Trong tài liệu OSS 2.x, giá trị 0 cho phép dùng khoảng 50% runtime.GOMAXPROCS(0) cho compaction ở runtime. Tham số này không áp dụng cho cache snapshotting.

Vì vậy, giảm số compaction đồng thời không nhất thiết làm giảm số snapshot đang chạy. Khi điều tra I/O, phân biệt snapshot compaction và level/full compaction.

### 13.3. Full compaction khi shard nguội

storage-compact-full-write-cold-duration xác định khoảng thời gian shard không có write/delete trước khi được lên lịch full compaction. Trong tài liệu OSS 2.x hiện hành, default là 4h0m0s.

Full compaction là công việc tối ưu TSM files sau khi shard nguội; nó không phải cache cold snapshot. Hai tham số có chữ “cold” nhưng điều khiển hai hoạt động khác nhau:
- storage-cache-snapshot-write-cold-duration: snapshot cache khi không có write/delete.
- storage-compact-full-write-cold-duration: full compaction các TSM files khi shard không có write/delete.

## 14. Quan sát snapshot và phát hiện bottleneck

Khi hệ thống ghi chậm, không nên lập tức tăng cache maximum. Hãy xem cả ba lớp: WAL, cache snapshot và compaction.

Các tín hiệu cần quan sát:

| Tín hiệu | Có thể chỉ ra |
| --- | --- |
| Cache usage tăng đều | Ingest vượt tốc độ snapshot hoặc snapshot chưa được kích hoạt/hoàn tất |
| Write bị từ chối do cache max | Cache chạm ngưỡng bảo vệ; snapshot không giải phóng kịp |
| WAL directory tăng nhanh | Snapshot/flush chậm, I/O có vấn đề hoặc write rate tăng |
| Snapshot duration tăng | TSM write/fsync bị chậm, cache lớn hoặc storage bận |
| Nhiều TSM files nhỏ | Snapshot thường xuyên hoặc compaction backlog |
| storage_compactions_queued tăng | Compaction đang bị dồn việc |
| storage_compactions_active cao kéo dài | Nhiều compaction đang tiêu thụ tài nguyên |
| Disk utilization/latency cao | WAL, snapshot, compaction hoặc query cạnh tranh I/O |
| Restart mất nhiều thời gian replay | WAL tồn đọng lớn hoặc nhiều segment cần phục hồi |

Trong OSS 2.x, tài liệu cấu hình khuyến nghị theo dõi storage_compactions_queued và storage_compactions_active từ endpoint /metrics, cùng disk I/O utilization/throughput của hệ điều hành hoặc hạ tầng. Với OSS 1.x, dùng log, /debug/vars và các thống kê _internal khi đã bật và cấu hình phù hợp.

### 14.1. Trace logging

OSS 1.x có tùy chọn trace-logging-enabled để ghi log chi tiết hơn cho TSM engine và WAL. Chỉ bật khi điều tra có mục tiêu và theo thời gian giới hạn vì log chi tiết có thể tăng dung lượng và overhead. Không dùng trace logging như cấu hình mặc định production.

## 15. Quy trình chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| cache maximum memory size exceeded | Cache tăng nhanh hơn khả năng snapshot | Kiểm tra per-shard cache, snapshot threshold, WAL và disk I/O |
| WAL directory tăng liên tục | Snapshot không theo kịp hoặc TSM write chậm | Kiểm tra snapshot duration, fsync, disk latency và compaction |
| RAM tăng dù TSM trên đĩa nhỏ | Cache chưa nén, nhiều shard/cache snapshot và index | Đánh giá số shard, series, cache threshold và tiến trình |
| Nhiều file TSM nhỏ | Snapshot quá thường xuyên hoặc compaction backlog | Kiểm tra threshold và compaction queue |
| Query chậm sau thời gian ingest lớn | Nhiều TSM files, index/file overlap, disk contention | Kiểm tra compaction backlog và query I/O |
| Write latency tăng khi compaction chạy | Compaction tranh I/O với WAL và query | Đo disk throughput, burst và concurrency |
| Restart lâu | WAL cần replay lớn hoặc storage chậm | Kiểm tra kích thước WAL, thiết bị và log startup |
| Dữ liệu mới query được nhưng chưa thấy TSM file mới | Point còn ở cache/WAL | Đây là hành vi bình thường trước snapshot |
| Tăng cache max nhưng lỗi vẫn quay lại | Tốc độ ingest vẫn vượt tốc độ flush | Tìm bottleneck snapshot/compaction/storage thay vì chỉ tăng RAM |
| Dữ liệu mất sau lỗi ổ đĩa | WAL và TSM cùng nằm trên thiết bị bị mất/hỏng | Phục hồi từ backup/replica phù hợp; WAL không phải backup |

### 15.1. Trình tự điều tra khuyến nghị

1. Xác định phiên bản chính xác của influxd và cấu hình runtime.
2. Xác định shard/bucket/database bị ảnh hưởng.
3. Kiểm tra cache usage và số lần snapshot nếu có metric.
4. Kiểm tra kích thước WAL và tốc độ tăng.
5. Kiểm tra snapshot/compaction log cùng disk latency.
6. So sánh write rate với tốc độ flush/compaction.
7. Chỉ thay đổi một tham số mỗi lần và đo lại.
8. Xác minh write errors, query latency và RAM sau thay đổi.

Không xóa file WAL/TSM bằng tay để “giải phóng chỗ”. Không chỉnh ngưỡng vượt khả năng RAM vật lý. Nếu đĩa đầy, cần xử lý dung lượng và retention/backup theo quy trình vận hành, không xóa file engine đang dùng.

## 16. Bài thực hành có đáp án

**Bài 1 — Dữ liệu mới query được ở đâu?** Một point vừa ghi thành công nhưng chưa có TSM file mới. Vì sao query vẫn đọc được?

**Đáp án:** Point nằm trong cache của shard và được phối hợp với WAL. Query kết hợp cache với TSM files; không phải chờ snapshot mới đọc được.

**Bài 2 — Phân biệt hai ngưỡng cache.** cache-snapshot-memory-size là 25 MiB và cache-max-memory-size là 1 GiB. Hai ngưỡng khác nhau thế nào?

**Đáp án:** 25 MiB là ngưỡng bắt đầu snapshot để giải phóng cache; 1 GiB là giới hạn trên có thể khiến engine từ chối write nếu cache tiếp tục tăng.

**Bài 3 — Cold snapshot.** Một shard chỉ nhận một batch nhỏ rồi không có write/delete trong 10 phút. Tham số nào có thể kích hoạt snapshot?

**Đáp án:** cache-snapshot-write-cold-duration ở OSS 1.x hoặc storage-cache-snapshot-write-cold-duration ở OSS 2.x.

**Bài 4 — WAL có thể xóa ngay khi snapshot bắt đầu không?**

**Đáp án:** Không. Chỉ thu hồi các WAL segment tương ứng sau khi dữ liệu đã được ghi thành TSM file thành công, đồng bộ và cài đặt vào FileStore theo quy trình engine.

**Bài 5 — Snapshot hay compaction?** Cache được ghi thành TSM file mới là hoạt động nào? Gộp nhiều TSM file level 1 thành level 2 là hoạt động nào?

**Đáp án:** Hoạt động đầu là cache snapshot. Hoạt động thứ hai là level compaction.

**Bài 6 — Cache max bị vượt.** Write bắt đầu trả lỗi cache maximum memory size exceeded. Có nên chỉ tăng cache max gấp đôi không?

**Đáp án:** Không nên làm ngay. Trước hết kiểm tra ingest rate, snapshot threshold, WAL growth, disk latency và compaction backlog. Tăng cache max chỉ tăng headroom RAM, không sửa bottleneck flush.

**Bài 7 — Vì sao RAM lớn hơn TSM?**

**Đáp án:** Cache giữ dữ liệu chưa nén và các cấu trúc bộ nhớ; TSM file dùng block encoding/compression. Dung lượng cache không thể suy ra bằng một tỷ lệ cố định từ dung lượng file TSM.

**Bài 8 — Tuning WAL fsync.** Đặt wal-fsync-delay lớn hơn 0 có lợi và đánh đổi gì?

**Đáp án:** Có thể gom nhiều fsync để giảm overhead/contention; đổi lại write phải chờ lâu hơn trước khi đồng bộ WAL. Cần kiểm chứng durability requirement và benchmark trên storage thực tế.

**Bài 9 — Compaction backlog.** Snapshot thành công nhưng số TSM files nhỏ tăng và storage_compactions_queued tăng. Nên kiểm tra lớp nào?

**Đáp án:** Kiểm tra compaction throughput, số compaction đồng thời và disk I/O. Cache snapshot đang hoạt động nhưng compaction có thể chưa theo kịp.

**Bài 10 — Phiên bản 2.10.** Vì sao cần kiểm tra phiên bản trước khi chỉnh storage-compact-throughput?

**Đáp án:** Từ OSS 2.10, sustained throughput và burst throughput là hai giới hạn độc lập. Ở phiên bản trước, burst setting cũng điều khiển sustained throughput.

## 17. Checklist vận hành snapshot cache

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Version | Đang chạy OSS 1.x hay 2.x, release nào? | Dùng đúng tên tham số |
| Shards | Có bao nhiêu shard đang active? | Ước lượng tổng cache/RAM |
| WAL | WAL tăng hay ổn định? | Có khả năng replay và dung lượng đĩa |
| Cache snapshot threshold | Snapshot có diễn ra trước cache max? | Có headroom |
| Cache max | Có write rejection? | Không dùng giới hạn RAM quá mức |
| Cold duration | Workload có burst/idle? | Flush đúng nhịp |
| fsync delay | Durability và disk latency có phù hợp? | Không đổi delay thiếu kiểm chứng |
| TSM files | File nhỏ có tích lũy? | Compaction theo kịp |
| Compaction | Queue, active jobs, I/O thế nào? | Không backlog kéo dài |
| Query | Cache và TSM được đọc đầy đủ? | Dữ liệu mới có thể query |
| Recovery | WAL replay và startup có ổn? | Không có lỗi phục hồi |
| Backup | Có backup độc lập? | Không phụ thuộc WAL để khôi phục thảm họa |
| Change control | Đã đổi từng tham số và đo lại? | Có baseline và rollback |

## 18. Khác biệt InfluxDB OSS 1.x và 2.x

| Nội dung | OSS 1.x | OSS 2.x |
| --- | --- | --- |
| Storage engine | TSM1 | TSM |
| Phân vùng dữ liệu | Database, retention policy, shard group | Organization, bucket, shard |
| Cache snapshot threshold | cache-snapshot-memory-size | storage-cache-snapshot-memory-size |
| Cache maximum | cache-max-memory-size | storage-cache-max-memory-size |
| Cold snapshot | cache-snapshot-write-cold-duration | storage-cache-snapshot-write-cold-duration |
| WAL fsync delay | wal-fsync-delay | storage-wal-fsync-delay |
| Environment variables | INFLUXDB_DATA_* | INFLUXD_STORAGE_* |
| TSM/WAL write path | WAL + cache + snapshot + TSM | WAL + cache + snapshot + TSM |
| Query language phổ biến | InfluxQL | Flux; InfluxQL có qua compatibility API trong các cấu hình hỗ trợ |

Cả hai thế hệ đều dùng nguyên lý WAL/cache/TSM. Khác biệt chủ yếu nằm ở cấu trúc quản lý dữ liệu, tên tham số, đường dẫn và một số khả năng/cấu hình theo release. Flux trong OSS 2.x không làm thay đổi cơ chế snapshot của storage engine.

Bài này không mô tả InfluxDB 3 Core. InfluxDB 3 dùng kiến trúc storage và durability khác; không áp dụng các tham số cache-snapshot-memory-size, storage-cache-* hay mô hình TSM của OSS 1.x/2.x cho Core.

## 19. Tài liệu chính thức để tra cứu

1. [InfluxDB OSS 1.x — In-memory indexing and the TSM](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL, cache, TSM files, snapshot và compaction.
2. [InfluxDB OSS 2.x — Storage engine internals](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — đường đi write, WAL fsync, cache và TSM.
3. [InfluxDB OSS 1.x — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/) — cache thresholds, WAL directory và fsync delay.
4. [InfluxDB OSS 2.x — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — storage-cache-*, WAL và compaction settings.
5. [InfluxDB OSS 2.x — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/) — vị trí TSM và WAL trong engine path.
6. [InfluxDB OSS 1.x — TSI details and compactions](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/) — lập lịch compaction và các tham số điều tiết.

> **Nguyên tắc vận hành:** WAL bảo vệ dữ liệu ghi gần đây và giúp dựng lại cache; cache giúp query thấy dữ liệu mới; snapshot chuyển cache thành TSM file; compaction tối ưu các TSM file. Theo dõi từng giai đoạn riêng, giữ khoảng cách an toàn giữa snapshot threshold và cache maximum, và chỉ điều chỉnh sau khi đã đo ingest rate, WAL growth, RAM và disk I/O.
