# Ghi WAL, xác nhận ghi và phục hồi sau sự cố

> **Chương:** Bộ máy TSM (1.x/2.x)  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Cách InfluxDB OSS 1.x và 2.x ghi WAL, thời điểm xác nhận một write thành công, vai trò của cache/snapshot/TSM trong độ bền dữ liệu, cách replay WAL khi khởi động lại và quy trình chẩn đoán sau sự cố. Kiến trúc TSM, shard, compaction và TSI được trình bày ở mức cần thiết để hiểu vòng đời WAL. InfluxDB Cloud (TSM) có semantics xác nhận ghi khác OSS; InfluxDB 3 dùng engine khác và không thuộc phạm vi này.

## 1. WAL quyết định điều gì về tính bền vững của write?

Một hệ thống giám sát có thể nhận hàng triệu điểm đo mỗi phút từ máy chủ, ứng dụng và cảm biến. Dữ liệu thường có các đặc điểm:

- Ghi liên tục theo thời gian, phần lớn là append hoặc ghi lại điểm mới.
- Nhiều truy vấn đọc một dải thời gian của một hoặc nhiều series.
- Dữ liệu thường được giữ theo khoảng thời gian; dữ liệu cũ hết hạn theo retention policy/bucket.
- Cùng một series có thể nhận dữ liệu mới trong khi query đang đọc dữ liệu cũ.
- Số lượng series có thể tăng nhanh nếu tag chứa ID có cardinality cao.

Một storage engine tổng quát phải xử lý đồng thời ghi bền vững, đọc theo key/time, nén, cập nhật và xóa dữ liệu cũ. Với InfluxDB OSS 1.x/2.x, câu hỏi vận hành cốt lõi là: **khi nào server có thể trả lời write thành công mà vẫn có thể khôi phục điểm đo nếu tiến trình hoặc máy chủ dừng đột ngột?** WAL là thành phần trả lời câu hỏi đó.

Các thành phần liên quan phối hợp như sau:

1. **WAL** ghi tuần tự để bảo vệ dữ liệu mới khi tiến trình hoặc máy chủ gặp sự cố.
2. **Cache** giữ dữ liệu mới trong bộ nhớ để query có thể đọc ngay.
3. **TSM files** lưu các block field value đã sắp xếp và nén trên đĩa.
4. **Compactor** snapshot cache và hợp nhất các TSM files qua nhiều cấp để tối ưu đọc, nén và dọn dữ liệu đã xóa.
5. **Index** tìm measurement, tag set và series key phù hợp để query không phải quét toàn bộ dữ liệu.

TSM là viết tắt của *Time-Structured Merge Tree*. Có thể hình dung nó gần với họ Log-Structured Merge Tree (LSM) và SSTable: ghi mới vào vùng write-optimized trước, sau đó chuyển dần sang các file read-optimized bất biến. Trong bài này, TSM/cache/compaction giải thích nơi dữ liệu đi tiếp sau WAL; trọng tâm là điều kiện xác nhận write, cửa sổ rủi ro khi lỗi xảy ra và cách phục hồi.

## 2. Phạm vi phiên bản: InfluxDB 1.x, 2.x và 3.x

### 2.1. TSM trong InfluxDB 1.x

TSM storage engine xuất hiện từ nhánh 0.9.5 và là storage engine được hỗ trợ trong InfluxDB 0.11 trở đi, bao gồm toàn bộ dòng 1.x. InfluxDB 1.x tổ chức dữ liệu theo database, retention policy và shard. Dữ liệu time-series nằm trong TSM files; WAL được đặt ở thư mục riêng.

Chỉ mục series có thể là `inmem` hoặc `tsi1`, tùy phiên bản và cấu hình. `inmem` giữ index trong RAM; `tsi1` lưu index trên đĩa và dùng page cache của hệ điều hành. TSI được giới thiệu từ InfluxDB 1.3 và không được bật mặc định trong bản 1.3; cần kiểm tra cấu hình thực tế của từng triển khai.

### 2.2. TSM trong InfluxDB 2.x

InfluxDB OSS 2.x tiếp tục sử dụng TSM cho dữ liệu time-series, cùng các thành phần WAL, cache, TSM files, compaction và TSI. Thay đổi lớn ở lớp sản phẩm là mô hình quản lý:

- InfluxDB 1.x dùng database và retention policy.
- InfluxDB 2.x dùng organization và bucket; bucket có retention period.
- Metadata của InfluxDB 2.x được lưu riêng, ví dụ BoltDB cho metadata như user, dashboard, task; SQLite được dùng cho một số metadata khác như notebook và annotation.
- Dữ liệu time-series vẫn nằm trong engine path với thư mục `data` và `wal`.

Không nên nhầm việc chuyển từ database/retention policy sang bucket với việc thay đổi storage engine. Ở cấp lưu trữ dữ liệu time-series, InfluxDB OSS 2.x vẫn là thế hệ TSM.

### 2.3. InfluxDB 3.x không còn dùng TSM

InfluxDB 3 chuyển sang storage engine IOx. Kiến trúc IOx và định dạng lưu trữ của InfluxDB 3 khác TSM; không áp dụng các giả định về WAL/cache/TSM compaction của 1.x/2.x cho 3.x. Nếu vận hành hoặc nâng cấp sang 3.x, cần đọc tài liệu storage engine của đúng sản phẩm.

| Thế hệ | Storage engine cho time-series | Cách tổ chức dữ liệu cấp sản phẩm | Ngôn ngữ truy vấn thường gặp |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x | TSM | Database, retention policy, shard | InfluxQL; Flux được bổ sung ở các bản sau |
| InfluxDB OSS 2.x | TSM | Organization, bucket, shard | Flux; InfluxQL qua compatibility API |
| InfluxDB 3.x | IOx | Database/table theo mô hình InfluxDB 3 | SQL và InfluxQL tùy sản phẩm |

## 3. Những khái niệm dữ liệu mà TSM tổ chức

### 3.1. Point, series key và field key

Một point trong InfluxDB có measurement, tag set, field set và timestamp. Ví dụ line protocol:

```text
sensor_readings,site=plant-a,device_id=pump-07 temperature_c=38.4,pressure_bar=2.1 1796630400000000000
```

Trong ví dụ:

- Measurement: `sensor_readings`.
- Tag set: `site=plant-a`, `device_id=pump-07`.
- Field set: `temperature_c=38.4`, `pressure_bar=2.1`.
- Timestamp: Unix nanoseconds trong ví dụ.

Storage engine tổ chức giá trị theo series key. Trong TSM, key dữ liệu của một field gồm measurement, tag set và field key. Do đó hai field của cùng point được lưu như hai chuỗi giá trị riêng:

```text
sensor_readings,site=plant-a,device_id=pump-07 temperature_c
sensor_readings,site=plant-a,device_id=pump-07 pressure_bar
```

Mỗi key có dãy timestamp/value được sắp theo thời gian. Cách tổ chức này giúp engine chỉ đọc block của field/series cần thiết thay vì giải mã mọi field trong measurement.

### 3.2. TSM không đồng nhất với TSI

Hai tên dễ bị nhầm:

| Thành phần | Nhiệm vụ | Nội dung chính |
| --- | --- | --- |
| TSM | Lưu trữ dữ liệu time-series đã mã hóa/nén | Timestamp và field values được nhóm theo series key |
| TSI | Lập chỉ mục series để tìm measurement/tag/series nhanh | Quan hệ giữa measurement, tag, field và series key |

TSM trả lời câu hỏi “giá trị của field này ở những thời điểm nào?”. TSI hỗ trợ câu hỏi “với measurement và tag predicate này, những series nào tồn tại?”. Có TSI không có nghĩa dữ liệu field được lưu trong TSI; TSI và TSM giải quyết hai phần khác nhau của storage engine.

## 4. Bức tranh kiến trúc tổng thể

```mermaid
flowchart TD
    A["Write API / line protocol"] --> B["Shard selection"]
    B --> C["Series index: inmem hoặc TSI"]
    B --> D["WAL: append + fsync"]
    D --> E["In-memory cache"]
    E --> F["Snapshot / flush"]
    F --> G["TSM files: L1"]
    G --> H["Level compaction: L2-L4"]
    H --> I["Read-optimized TSM files"]

    Q["Query"] --> R["Chọn shard theo time range"]
    R --> S["Index tìm series key"]
    S --> T["Đọc block trong TSM files"]
    E --> U["Đọc cache/snapshot"]
    T --> V["Merge theo key/time"]
    U --> V
    I --> T
    V --> W["Kết quả query"]

    X["Delete / retention"] --> Y["Tombstone hoặc xóa shard"]
    Y --> H
```

Sơ đồ mô tả đường đi logic, không phải lịch chạy đồng bộ của mọi goroutine. WAL và cache nhận ghi mới; snapshot tạo TSM file; compaction tổ chức lại các file. Query kết hợp dữ liệu mới trong cache với dữ liệu đã flush trong TSM để nhìn thấy một tập dữ liệu nhất quán tại thời điểm bắt đầu query.

## 5. Đường đi ghi: từ API đến WAL và cache

### 5.1. Chọn shard trước khi lưu

Khi nhận point, InfluxDB xác định database/retention policy (1.x) hoặc bucket (2.x), sau đó chọn shard chứa timestamp của point. Shard là đơn vị dữ liệu time-series trên đĩa cho một khoảng thời gian; mỗi shard có WAL, cache, TSM files và index tương ứng.

Việc chọn shard theo thời gian có hai tác dụng:

- Query chỉ cần mở các shard giao với time range được yêu cầu.
- Retention có thể loại bỏ toàn bộ shard/shard group đã hết hạn thay vì xóa từng point.

Nếu nạp dữ liệu lịch sử (backfill), engine có thể phải ghi vào shard cũ đã ở trạng thái cold/compacted. Shard đó có thể cần được mở lại cho ghi và compaction lại sau khi backfill hoàn tất; throughput có thể thấp hơn ghi vào shard hiện tại.

### 5.2. WAL bảo vệ dữ liệu mới

Write Ahead Log là log ghi tuần tự. Khi write request tới storage engine, trình tự cơ bản là:

1. Parse và xác thực point/field/tag.
2. Chọn shard và tạo/tra cứu series key.
3. Append dữ liệu ghi vào WAL segment hiện tại.
4. Flush dữ liệu WAL xuống đĩa bằng `fsync()` theo cơ chế của engine.
5. Cập nhật cache trong bộ nhớ.
6. Trả phản hồi thành công khi dữ liệu đã được ghi bền vững theo chính sách WAL.

WAL được gọi là write-ahead vì bản ghi log được lưu trước khi dữ liệu được chuyển thành TSM file tối ưu đọc. WAL ưu tiên ghi tuần tự và phục hồi sau restart; nó không phải định dạng truy vấn chính để scan lịch sử dài.

Khi tiến trình khởi động lại, engine đọc WAL còn tồn tại để dựng lại cache. Vì vậy, WAL chưa được snapshot không đồng nghĩa dữ liệu bị mất; WAL là một phần của cơ chế phục hồi. Tuy nhiên, WAL không thay thế backup và không nên bị xóa thủ công để “giải phóng dung lượng”.

### 5.3. WAL segment và ghi theo batch

WAL được chia thành các segment có tên/sequence tăng dần. Khi segment đạt ngưỡng hoặc được đóng, engine chuyển sang segment mới. Kích thước segment và chi tiết định dạng phụ thuộc phiên bản; không nên dựa vào một con số cố định từ bản cũ để ước lượng mọi bản triển khai.

Ghi theo batch thường hiệu quả hơn gửi từng point riêng lẻ vì giảm số request và chi phí đồng bộ. Batch có thể chứa nhiều measurement, series và tag set. Cỡ batch nên được đo theo kích thước payload, độ trễ, throughput và khả năng retry của ứng dụng; tránh dùng một con số “tối ưu” cho mọi workload.

### 5.4. Điều gì xảy ra khi WAL tăng liên tục?

WAL tăng là bình thường khi có dữ liệu mới. Vấn đề xảy ra khi tốc độ ingest duy trì cao hơn tốc độ snapshot/compaction:

- Cache tăng dần vì dữ liệu mới chưa được flush hết.
- WAL segment giữ lại lâu hơn vì cache chưa được snapshot an toàn.
- Dung lượng đĩa dành cho WAL tăng.
- Khi cache chạm ngưỡng tối đa, engine có thể từ chối write mới để tạo backpressure thay vì tiếp tục tiêu thụ RAM không giới hạn.

Nếu thấy WAL phình lớn, cần kiểm tra cache snapshot, compaction throughput, I/O đĩa và tốc độ ingest. Xóa file WAL bằng tay có thể làm mất dữ liệu chưa được ghi vào TSM hoặc khiến shard không khởi động được.

### 5.5. fsync delay: đánh đổi số lần đồng bộ và độ trễ xác nhận

InfluxDB có thể gom nhiều lần ghi WAL trước khi gọi `fsync()`:

| Thế hệ | Cấu hình | Mặc định tài liệu hóa | Ý nghĩa |
| --- | --- | --- | --- |
| 1.x | `wal-fsync-delay` trong `[data]` | `0s` | Thời gian chờ trước fsync; `0s` fsync mỗi write |
| 2.x | `storage-wal-fsync-delay` | `0s` | Cùng mục đích, tên có tiền tố `storage-` |

Giá trị lớn hơn `0` cho phép nhiều write chia sẻ một lần fsync, giảm contention trên đĩa chậm. Đổi lại, request có thể phải chờ đến đợt fsync tiếp theo trước khi nhận xác nhận bền vững. Tài liệu InfluxDB 1.x Enterprise nêu khoảng `0–100ms` như một gợi ý cho đĩa không phải SSD; đây không phải giá trị tối ưu mặc định cho mọi workload. Đo write latency và durability requirement trước khi thay đổi.

### 5.6. Xác nhận ghi không phải là xác nhận đã compaction

Với InfluxDB OSS 1.x/2.x, write thành công được xác nhận sau khi dữ liệu WAL đã được ghi bền vững theo cơ chế fsync và cache đã được cập nhật. Tại thời điểm đó:

- Dữ liệu có thể query được từ cache.
- Dữ liệu có thể chưa xuất hiện trong TSM file.
- WAL segment vẫn cần được giữ cho đến khi snapshot TSM hoàn tất an toàn.
- Compaction nhiều cấp có thể diễn ra sau đó, không nằm trên đường xác nhận từng write.

Do đó, không dùng “đã thấy file `.tsm` mới” làm điều kiện để quyết định một write đã thành công. Ngược lại, không xóa WAL chỉ vì client đã nhận HTTP success; việc thu hồi WAL thuộc quyền điều khiển của storage engine.

## 5.7. Write API, HTTP response và partial write

InfluxDB OSS 1.x nhận line protocol qua endpoint tương thích `/write`; InfluxDB OSS 2.x dùng `/api/v2/write` (và có endpoint tương thích 1.x). Với OSS 2.x, `204 No Content` có nghĩa toàn bộ batch đã được ingest và queryable; `422 Unprocessable Entity` có thể báo một phần hoặc toàn bộ điểm bị từ chối, trong khi các điểm hợp lệ vẫn được ingest. `400 Bad Request` do line protocol sai có thể khiến toàn bộ request bị từ chối.

Không chỉ kiểm tra HTTP status ở phía client. Hãy đọc body lỗi để biết batch có `partial write`, field type conflict, timestamp sai precision, point ngoài retention hay lỗi schema. Khi có partial write, không retry mù toàn bộ batch nếu điều đó có thể che mất các dòng bị từ chối; hãy tách phần lỗi và sửa dữ liệu trước khi gửi lại.

InfluxDB OSS 2.x xử lý write đồng bộ: response phản ánh trạng thái cuối cùng của request và dữ liệu đã ingest có thể query được. Nếu thứ tự write có ý nghĩa, đợi response của request trước rồi mới gửi request sau. Không suy rộng semantics này sang InfluxDB Cloud (TSM), nơi write acknowledgement có thể chỉ xác nhận dữ liệu đã được validate và queue, còn persistence/query consistency là bất đồng bộ.

## 6. Cache: vùng dữ liệu mới có thể query ngay

### 6.1. Cache chứa gì?

Cache là bản sao trong RAM của dữ liệu mới đang được giữ trong WAL. Cache không nén như TSM; nó tổ chức dữ liệu theo key gồm measurement, tag set và field, đồng thời giữ các giá trị theo thứ tự thời gian.

Cache và WAL là hai thực thể riêng:

- WAL là bản ghi bền vững trên đĩa để phục hồi.
- Cache là cấu trúc bộ nhớ phục vụ query và chuẩn bị snapshot.
- Engine phối hợp cập nhật cả hai trong write path.

Khi restart, cache được dựng lại bằng cách replay WAL. Khi query chạy, engine lấy snapshot nhất quán của cache tại thời điểm xử lý query rồi kết hợp với các TSM files.

### 6.2. Cache snapshot

Snapshot là quá trình ghi một phần cache xuống TSM file. Snapshot giúp:

- Giải phóng bộ nhớ cache.
- Cho phép thu hồi các WAL segment đã được ghi an toàn vào TSM.
- Chuyển dữ liệu từ cấu trúc write-optimized sang read-optimized.

Snapshot có thể được kích hoạt bởi ngưỡng bộ nhớ hoặc thời gian không có ghi. Khi cache snapshot đang được ghi, dữ liệu trong snapshot vẫn phải được phục vụ cho query cho đến khi file TSM mới được cài đặt an toàn.

### 6.3. Hai ngưỡng cache không có cùng ý nghĩa

| Tham số | Ý nghĩa | Khi vượt ngưỡng |
| --- | --- | --- |
| `cache-snapshot-memory-size` (1.x) / `storage-cache-snapshot-memory-size` (2.x) | Mức kích hoạt snapshot | Engine bắt đầu flush cache ra TSM |
| `cache-max-memory-size` (1.x) / `storage-cache-max-memory-size` (2.x) | Giới hạn tối đa cache của shard | Engine có thể từ chối write mới để tránh cache tăng không giới hạn |
| `cache-snapshot-write-cold-duration` (1.x) / `storage-cache-snapshot-write-cold-duration` (2.x) | Thời gian shard không có ghi trước khi snapshot | Snapshot có thể chạy dù chưa chạm ngưỡng bộ nhớ |

Trong InfluxDB OSS 2.x, các tùy chọn storage thường có tiền tố `storage-` và có thể cấu hình bằng TOML/YAML/JSON, biến môi trường hoặc cờ `influxd`. Trong InfluxDB 1.x, các tùy chọn nằm trong phần `[data]` và dùng tên không có tiền tố `storage-`. Đừng sao chép nguyên cấu hình giữa hai thế hệ.

Một số giá trị mặc định được tài liệu InfluxDB OSS 2.x công bố (ví dụ cache tối đa 1 GiB, snapshot threshold 25 MiB và cold duration 10 phút) chỉ là mốc tham khảo cho phiên bản được tài liệu hóa. Hãy xem runtime configuration và tài liệu đúng bản đang chạy trước khi điều chỉnh; không lấy mặc định của 2.x làm mặc định của mọi bản 1.x.

### 6.4. Khi cache chạm giới hạn

Nếu cache snapshot chậm hơn ingest trong thời gian dài, cache có thể tiếp tục tăng đến giới hạn tối đa. Khi đó write bị từ chối hoặc trả lỗi liên quan đến cache/full storage. Cách xử lý đúng là tìm nguyên nhân snapshot không theo kịp:

- Kiểm tra dung lượng trống và latency của ổ đĩa chứa WAL/TSM.
- Kiểm tra CPU và số compaction đang chạy.
- Kiểm tra tốc độ ghi, kích thước batch và cardinality series.
- Xác nhận các shard cũ có bị backfill liên tục hay không.
- Chỉ tăng ngưỡng sau khi xác định RAM, disk bandwidth và compaction throughput còn đủ.

Tăng `cache-max-memory-size` mà không tăng khả năng flush chỉ trì hoãn thời điểm chạm ngưỡng, đồng thời làm tăng áp lực RAM.

## 7. TSM files: cấu trúc dữ liệu đã nén trên đĩa

### 7.1. TSM là file bất biến, read-optimized

TSM files là các file chỉ đọc (read-only), được memory-map để truy cập hiệu quả. Một file chứa các block dữ liệu đã nén và index cho biết block nào chứa key/time range cần tìm.

TSM file có bốn vùng chính:

```text
+--------+------------------------------+-------------+----------+
| Header |            Blocks            |    Index    |  Footer  |
| 5 byte |           N bytes            |   N bytes   |  4 bytes |
+--------+------------------------------+-------------+----------+
```

- **Header:** magic number nhận dạng định dạng file và version.
- **Blocks:** các block dữ liệu, mỗi block có checksum CRC32 và payload đã mã hóa.
- **Index:** các entry được sắp theo key và thời gian, trỏ đến block.
- **Footer:** chứa thông tin cần để tìm/đọc index ở cuối file.

### 7.2. Key trong index

Key của TSM index gồm measurement, tag set và một field key. Một point có nhiều field tạo nhiều index entry, mỗi field có kiểu dữ liệu riêng. Entry index cho biết:

- Key length và key bytes.
- Kiểu block: float, integer, boolean hoặc string.
- Số block index entry thuộc key đó.
- Min time và max time của block.
- Offset của block trong file và kích thước block.

Vì index có min/max time và offset, engine có thể bỏ qua file hoặc block nằm ngoài time range query. Sau khi tìm key, engine đọc tuần tự block cần thiết, kiểm tra checksum và giải mã payload.

### 7.3. Vì sao block và index giúp query nhanh?

Giả sử query cần `temperature_c` của `pump-07` trong 10 phút:

1. Index tìm key `sensor_readings + tag set của pump-07 + temperature_c`.
2. Min/max time loại các block không giao với 10 phút được yêu cầu.
3. Offset/size cho biết vị trí và lượng byte cần đọc.
4. Engine chỉ đọc các block liên quan và giải nén giá trị cần thiết.

Nếu query chỉ chọn một field, định dạng theo key/field giúp tránh đọc không cần thiết các field khác. Tuy vậy, query nhiều series hoặc time range rộng vẫn cần đọc và hợp nhất nhiều block.

## 8. Compression: nén theo kiểu dữ liệu và hình dạng chuỗi

TSM lưu timestamp và value bằng các encoder phù hợp với kiểu dữ liệu và cấu trúc chuỗi. Không phải mọi field đều được nén bằng một thuật toán duy nhất.

| Thành phần | Cách mã hóa/nén thường dùng | Vì sao phù hợp |
| --- | --- | --- |
| Timestamp | Delta, scale, run-length và Simple8b tùy dãy timestamp | Timestamp thường tăng đều hoặc có khoảng cách lặp |
| Float | Gorilla-style XOR encoding giữa các giá trị liên tiếp | Metric liên tiếp thường có bit pattern gần nhau |
| Integer | ZigZag, Simple8b hoặc run-length tùy giá trị | Số nguyên nhỏ, lặp lại hoặc thay đổi có quy luật nén tốt |
| Boolean | Bit packing | Mỗi giá trị true/false có thể biểu diễn bằng một bit |
| String | Snappy theo block | Gom nhiều string thành block để giảm overhead |

Các chi tiết encoder là implementation của TSM và có thể thay đổi theo phiên bản. Điều quan trọng về mặt thiết kế là TSM tận dụng chuỗi timestamp tăng dần và giá trị lân cận có tương quan để giảm dung lượng đọc/ghi.

Compression tốt không chỉ tiết kiệm đĩa. Block nhỏ hơn làm giảm I/O, tăng hiệu quả cache của hệ điều hành và giúp query scan time range nhanh hơn. Tuy nhiên, một số compaction cần CPU để giải nén và mã hóa lại; vì thế nén và compaction vẫn phải được cân bằng với write latency.

## 9. Compaction: biến dữ liệu ghi nhanh thành dữ liệu đọc hiệu quả

### 9.1. Vì sao cần compaction?

Snapshot có thể tạo nhiều TSM files nhỏ. Nếu giữ nguyên mãi, một series có thể trải trên nhiều file, index lặp lại ở nhiều file và query phải mở/kiểm tra nhiều file hơn. Compaction hợp nhất các file, gom block của cùng series và cải thiện compression.

Compaction không đơn thuần là “nén file”. Nó là quá trình sắp xếp lại dữ liệu trên đĩa để:

- Giảm số file và block trùng key/time.
- Gom các giá trị của cùng series thành dải liên tục hơn.
- Tối ưu index và giảm phần index lặp.
- Loại bỏ dữ liệu đã bị xóa/tombstone khi có thể.
- Tăng hiệu quả scan và giảm I/O cho query.

### 9.2. Snapshot và các cấp TSM compaction

Ở mức khái niệm, luồng compaction khi shard đang ghi thường gồm:

1. **Snapshot:** dữ liệu trong cache/WAL được chuyển thành TSM files ban đầu.
2. **Level 1:** các file snapshot được đưa vào tập TSM cấp thấp.
3. **Level 2:** nhiều file L1 được hợp nhất; các block cùng series được kết hợp khi phù hợp.
4. **Level 3:** tiếp tục kết hợp block từ các file L2 để giảm phân mảnh.
5. **Level 4 / full compaction:** hợp nhất sâu hơn để tạo bộ TSM files đã tối ưu.

Các cấp thấp ưu tiên chuyển dữ liệu nhanh với ít công việc giải nén/ghép block hơn. Các cấp cao tốn CPU/I/O hơn nhưng có thể tạo block lớn, ít phân mảnh và compression tốt hơn. Cách lập lịch và ngưỡng cụ thể phụ thuộc phiên bản.

### 9.3. Index optimization compaction

Khi nhiều TSM files cấp cao tích lũy, index nội bộ có thể lớn và lặp cùng danh sách series trên nhiều file. Index optimization compaction phân chia series/index sang tập file mới:

- Mỗi file chứa ít series hơn.
- Một series có xu hướng được gom liên tục vào ít file hơn.
- Index của file nhỏ và đặc thù hơn, giảm overlap.
- Query có thể bỏ qua nhiều file hơn khi key không thuộc file đó.

Index optimization là tối ưu cấu trúc index của TSM files. Không nhầm nó với việc rebuild TSI index; hai thao tác tác động lên hai cấu trúc khác nhau.

### 9.4. Full compaction khi shard trở nên cold

Khi shard không còn nhận ghi trong một khoảng thời gian, engine có thể chạy full compaction để hợp nhất các TSM files và thực hiện các tối ưu sâu hơn. Full compaction cũng có thể cần sau delete để loại dữ liệu đã đánh dấu tombstone khỏi block thực tế.

Một shard cold không có nghĩa là dữ liệu đã hết retention; nó chỉ nói shard không còn được ghi gần đây. Retention service sẽ xử lý shard group khi vượt retention period, còn compaction tối ưu file trong shard vẫn được giữ lại.

### 9.5. Compaction là công việc nền có chi phí

Compaction sử dụng CPU, đọc và ghi đĩa. Nếu giới hạn throughput quá thấp, compaction backlog tăng, nhiều file nhỏ tồn tại lâu và query phải mở nhiều file. Nếu đặt throughput/concurrency quá cao, compaction cạnh tranh I/O với ingest và query, làm latency tăng.

Các nhóm cấu hình thường gặp:

| InfluxDB 1.x | InfluxDB 2.x | Mục đích |
| --- | --- | --- |
| `compact-full-write-cold-duration` | `storage-compact-full-write-cold-duration` | Thời gian shard cold trước khi full compaction |
| `compact-throughput` | `storage-compact-throughput` | Giới hạn throughput ghi của compaction |
| `compact-throughput-burst` | `storage-compact-throughput-burst` | Giới hạn throughput burst |
| `max-concurrent-compactions` | `storage-max-concurrent-compactions` | Số compaction đồng thời tối đa |

Trong InfluxDB OSS 2.10 trở lên, `storage-compact-throughput` xác định throughput bền vững và `storage-compact-throughput-burst` xác định throughput burst. Ở các bản trước, tham số burst có semantics khác và có thể điều khiển cả hai mức. Đọc đúng tài liệu release trước khi tinh chỉnh.

Nếu compaction liên tục không theo kịp ở tải ổn định, nguyên nhân thường là tài nguyên CPU/đĩa không đủ cho workload hoặc ingest quá lớn; chỉ tăng số compaction đồng thời có thể làm tranh chấp I/O nặng hơn.

## 10. Đường đi đọc: ghép cache với TSM files

### 10.1. Chọn shard và series

Khi nhận query, engine xác định các shard giao với time range. Index (in-memory hoặc TSI) giúp tìm series key phù hợp với measurement và tag predicate. Sau đó FileStore chọn các TSM files có khả năng chứa key và time range cần đọc.

### 10.2. Tìm block bằng TSM index

TSM index được sắp theo key và thời gian. Engine có thể binary search entry của key trong từng file, dùng min/max time để chọn block giao với query. Các block được đọc từ phần blocks, kiểm tra checksum, giải nén và đưa vào iterator.

### 10.3. Merge dữ liệu cache và TSM

Query không chỉ đọc TSM files. Dữ liệu mới có thể vẫn nằm trong cache hoặc cache snapshot chưa hoàn tất. Engine merge các nguồn theo key/time:

- TSM files cung cấp lịch sử đã flush.
- Cache cung cấp dữ liệu mới chưa snapshot.
- Khi có ghi lại cùng point, giá trị mới hơn có thể được ưu tiên khi merge.
- Tombstone làm cho block/point đã xóa không xuất hiện trong kết quả.

Query sử dụng snapshot của cache tại thời điểm bắt đầu xử lý để dữ liệu được ghi trong lúc query chạy không làm thay đổi nửa chừng kết quả.

### 10.4. Sơ đồ đọc một series

```mermaid
flowchart LR
    A["Measurement + tag filter + time range"] --> B["Shard map"]
    B --> C["TSI / inmem index"]
    C --> D["Series key"]
    D --> E["TSM file index"]
    E --> F["Chọn block theo min/max time"]
    F --> G["Read + checksum + decode"]
    H["Cache snapshot/live cache"] --> I["Merge theo key và timestamp"]
    G --> I
    J["Tombstones"] --> I
    I --> K["Series iterator / query result"]
```

## 11. Update, delete và tombstone

### 11.1. Ghi lại một point đã tồn tại

InfluxDB xem update như một write mới. Nếu point còn trong cache, giá trị mới cập nhật entry tương ứng. Nếu point cũ đã nằm trong TSM file, dữ liệu mới có thể nằm ở cache/TSM file mới; query merge các phiên bản và áp dụng precedence để giá trị ghi mới hơn được nhìn thấy.

Vì vậy, TSM files cũ không cần bị sửa tại chỗ mỗi khi có một write cập nhật. Cách tiếp cận file bất biến giúp write path đơn giản và compaction xử lý việc hợp nhất sau.

### 11.2. Tombstone đánh dấu dữ liệu đã xóa

Delete trong TSM engine không nhất thiết mở và viết lại ngay toàn bộ TSM file:

1. Engine ghi delete entry vào WAL.
2. Cache loại các entry bị ảnh hưởng.
3. FileStore tạo tombstone cho các TSM files có dữ liệu liên quan.
4. Query bỏ qua block/entry đã bị đánh dấu.
5. Compaction về sau loại dữ liệu đã xóa khỏi TSM files và dọn tombstone khi an toàn.

Tombstone là dấu vết xóa cần thiết để query không trả dữ liệu đã bị xóa trước khi compaction vật lý hoàn tất. Do đó, sau một lệnh delete, dung lượng file TSM có thể chưa giảm ngay.

### 11.3. Retention khác delete từng point

Retention xử lý dữ liệu theo shard group/shard time range. Khi shard group đã nằm ngoài retention period, InfluxDB có thể xóa toàn bộ shard và các TSM files liên quan. Đây là lý do tổ chức dữ liệu theo shard thời gian rất hữu ích cho workload cần hết hạn dữ liệu hàng loạt.

Trong InfluxDB 1.x, retention policy gắn với database và quyết định thời gian lưu. Trong InfluxDB 2.x, bucket có retention period. Chi tiết enforcement và shard group duration phụ thuộc phiên bản/cấu hình; không nên giả định shard luôn có thời lượng cố định 1 ngày hoặc 7 ngày.

## 12. Shard, shard group và retention

### 12.1. Shard là đơn vị dữ liệu theo thời gian

Shard chứa các series thuộc một khoảng thời gian. Một shard có thể chứa nhiều TSM files, WAL/cache và index riêng. Shard group là nhóm shard được xác định bởi một time range và thuộc một database/retention policy (1.x) hoặc bucket (2.x).

Trong InfluxDB OSS, một shard group thường có một shard. Trong InfluxDB Enterprise 1.x cluster, shard group có thể chứa nhiều shard phân tán trên các data node.

### 12.2. Retention policy ở 1.x, bucket retention ở 2.x

Ở InfluxDB 1.x, retention policy xác định thời gian lưu, replication factor và shard group duration. Một database có thể có nhiều retention policy với độ phân giải hoặc thời gian lưu khác nhau.

Ở InfluxDB 2.x, bucket là phạm vi dữ liệu và có retention period. Shard group duration được xác định theo retention period hoặc cấu hình tùy chỉnh. Tài liệu OSS 2.x hiện mô tả các mặc định tham khảo:

| Bucket retention | Shard group duration mặc định |
| --- | --- |
| Dưới 2 ngày | 1 giờ |
| Từ 2 ngày đến 6 tháng | 1 ngày |
| Trên 6 tháng | 7 ngày |

Đây là mặc định được tài liệu hóa cho InfluxDB OSS 2.x, không phải quy tắc bất biến của mọi bản 1.x/2.x hoặc Enterprise. Shard group duration phải ngắn hơn retention period. Có thể xem cấu hình bucket bằng CLI và tài liệu đúng phiên bản.

### 12.3. Shard lifecycle

Shard có thể trải qua các trạng thái vận hành:

1. **Pre-created:** InfluxDB tạo trước shard cho các khoảng thời gian tương lai.
2. **Hot:** nhận write mới, WAL/cache hoạt động và snapshot/compaction diễn ra.
3. **Cold:** không còn write mới trong một khoảng thời gian; engine có thể full compact.
4. **Expired:** shard group nằm ngoài retention; retention service xóa shard và TSM files liên quan.

Backfill vào shard cũ có thể khiến shard cold trở lại trạng thái cần ghi; sau khi backfill xong, engine có thể compaction lại. Retention thường chỉ xóa cold shards, vì vậy dữ liệu backfill vào khoảng đã hết retention có thể tồn tại cho đến khi shard trở lại cold và retention enforcement chạy.

## 13. TSI: chỉ mục series trên đĩa

### 13.1. Vấn đề của in-memory index

Để lọc theo tag, InfluxDB cần biết series nào tồn tại. In-memory index giữ measurement/tag/series trong RAM. Khi số tổ hợp tag tăng, index tiêu thụ nhiều bộ nhớ và startup phải dựng lại index từ dữ liệu lưu trữ.

Cardinality của series là số tổ hợp measurement và tag set duy nhất. Một tag như `request_id`, `container_id` hoặc UUID tạo giá trị mới liên tục có thể làm số series tăng nhanh. TSM tối ưu lưu field values nhưng không tự giải quyết áp lực RAM của series index.

### 13.2. TSI lưu index trên đĩa

Time Series Index (TSI) đưa phần lớn index xuống các file trên đĩa và dùng memory-mapped files/page cache. Dữ liệu index nóng có thể ở RAM; dữ liệu ít dùng có thể nằm trên đĩa. TSI tổ chức index theo measurement/tag/series, giúp query tìm series mà không phải giữ toàn bộ index trong heap.

Các khái niệm cấu trúc TSI:

- **SeriesFile:** tập series key/ID dùng chung trong database/bucket.
- **Partition:** phân vùng index của một shard.
- **LogFile:** nhận series mới và được ghi bền vững như một log.
- **IndexFile:** file index bất biến, memory-mapped; được tạo từ LogFile hoặc hợp nhất các IndexFile nhỏ.
- **Compaction của TSI:** hợp nhất log/index file để query không phải merge quá nhiều cấu trúc nhỏ.

TSI là một LSM-like index độc lập với TSM data files. Khi series mới xuất hiện, index cập nhật series metadata; TSM lưu field values theo key/time.

### 13.3. TSI theo thế hệ InfluxDB

| Phiên bản | Index |
| --- | --- |
| InfluxDB 1.x đời đầu | In-memory index (`inmem`) |
| InfluxDB 1.3 trở lên | Có TSI (`tsi1`), ban đầu không bật mặc định |
| InfluxDB 1.11.x | Hỗ trợ cả `inmem` và `tsi1`; tài liệu khuyến nghị TSI cho phần lớn production/high cardinality |
| InfluxDB OSS 2.x | TSI được quản lý như index storage; có công cụ `influxd inspect` để inspect/rebuild |

Ở InfluxDB 1.x, cấu hình TSI cho shard mới trong phần `[data]`:

```toml
[data]
index-version = "tsi1"
```

Việc đổi loại index cho dữ liệu hiện có có thể cần rebuild index từ TSM/WAL; không chỉ đổi cấu hình rồi kỳ vọng các shard cũ tự chuyển. Quy trình và lệnh phụ thuộc phiên bản.

### 13.4. TSI giảm áp lực RAM nhưng không xóa chi phí cardinality

TSI giúp không phải giữ toàn bộ series index trong heap, nhưng cardinality cao vẫn có chi phí:

- Nhiều series key làm index trên đĩa lớn hơn.
- Tag values mới tạo thêm index entries và ghi vào TSI LogFile.
- Meta query như liệt kê measurement/tag có thể tốn tài nguyên.
- Query chọn hàng triệu series vẫn cần mở/đọc nhiều series, kể cả khi index nằm trên đĩa.

TSI không phải lý do để đưa mọi ID duy nhất vào tag. Thiết kế tag/field vẫn phải theo truy vấn, cardinality và khả năng lọc thực tế.

## 14. Cấu hình WAL và độ bền của write

### 14.1. Theo dõi ba vùng dung lượng riêng

Khi chẩn đoán storage, đừng chỉ nhìn tổng dung lượng data directory. Theo dõi riêng:

- **WAL:** dữ liệu mới chưa được snapshot hết; WAL tăng kéo dài có thể cho thấy snapshot/compaction không theo kịp.
- **TSM data:** dữ liệu đã flush, bao gồm nhiều thế hệ compaction và có thể còn block bị tombstone đánh dấu.
- **Index:** TSI files, series file và metadata index; cardinality tăng có thể làm index tăng dù dung lượng field values không đổi nhiều.

Ngoài dung lượng, theo dõi tốc độ ghi, số write bị từ chối, cache usage, compaction throughput, số compaction đang chạy, disk latency, CPU và số shard. Các metric nội bộ cụ thể có thể thay đổi theo phiên bản; dùng monitoring endpoint và tài liệu đúng bản triển khai.

### 14.2. Thiết kế ghi để giảm áp lực storage

Các thực hành thường giúp TSM ổn định:

1. Gửi dữ liệu theo batch thay vì từng point đơn lẻ.
2. Giữ schema tag ổn định; không đưa ID có giá trị duy nhất theo từng event/request vào tag nếu không cần lọc/group theo ID đó.
3. Chọn field type nhất quán; tránh cùng một field đổi giữa integer, float và string.
4. Tránh ghi lại cùng point key/timestamp với giá trị khác nhau nếu nghiệp vụ không cần upsert.
5. Hạn chế backfill vào nhiều shard cũ cùng lúc; chia lô và theo dõi compaction sau backfill.
6. Đảm bảo WAL và TSM nằm trên storage có đủ dung lượng, IOPS và độ bền phù hợp.

### 14.3. Điều chỉnh cache có kiểm soát

Nếu write burst làm cache tăng, kiểm tra ngưỡng snapshot và max cache theo từng shard. Snapshot threshold quá thấp có thể tạo nhiều TSM files nhỏ và compaction work; quá cao có thể làm cache giữ nhiều RAM và WAL lâu hơn. Cache max quá thấp có thể từ chối write sớm; quá cao có thể làm áp lực bộ nhớ lớn.

Thay đổi một tham số mỗi lần, ghi lại baseline và quan sát:

- Write latency và số lỗi write.
- Cache memory theo shard.
- WAL disk growth.
- Số file TSM và tốc độ snapshot.
- CPU, disk read/write latency và compaction backlog.

Không dùng tăng cache như cách chữa compaction thiếu throughput hoặc ổ đĩa quá chậm.

### 14.4. Điều chỉnh compaction theo tải

Compaction throughput và concurrency ảnh hưởng trực tiếp đến khả năng bắt kịp snapshot. Với tải biến động, có thể giới hạn compaction trong giờ cao điểm và cho phép catch up khi tải thấp, nếu phiên bản hỗ trợ các tham số throughput tương ứng. Nhưng nếu compaction liên tục bị tụt trong tải ổn định, cần kiểm tra kích thước máy, storage IOPS và tốc độ ingest thay vì chỉ tăng concurrency.

InfluxDB OSS 2.10 trở lên tách sustained throughput (`storage-compact-throughput`) và burst throughput (`storage-compact-throughput-burst`). Các bản trước có semantics khác; không copy cấu hình 2.10 vào bản cũ mà không kiểm tra tài liệu.

### 14.5. WAL flush khi shutdown có trật tự

Từ InfluxDB OSS 2.7.12 trở lên có tùy chọn `storage-wal-flush-on-shutdown`, mặc định `false`. Khi bật, `influxd` snapshot/flush các WAL trước khi shutdown hoàn tất; dữ liệu WAL được ghi thành TSM files rồi các WAL files tương ứng được xóa. Tài liệu mô tả tùy chọn này hữu ích cho một số kịch bản upgrade/downgrade để tránh khác biệt tương thích định dạng WAL.

Tùy chọn này áp dụng cho **graceful shutdown**, không phải cơ chế cứu dữ liệu khi máy mất điện hoặc tiến trình bị kill cưỡng bức. Khi không bật, WAL vẫn có thể được replay ở lần khởi động sau. Vì vậy không cần ép flush toàn bộ WAL trước mỗi lần restart bình thường để đảm bảo tính bền vững; cần giữ nguyên WAL và để engine phục hồi.

InfluxDB 1.x có `wal-fsync-delay` và `wal-dir` trong `[data]`; không áp dụng tên `storage-wal-flush-on-shutdown` của 2.x cho 1.x nếu phiên bản không có tùy chọn tương ứng.

## 15. Xác nhận ghi, timeout và retry

### 15.1. Điều kiện để server xác nhận write thành công

Ở InfluxDB OSS 1.x, đường ghi TSM append write vào WAL, fsync WAL xuống đĩa, cập nhật cấu trúc index/cache trong bộ nhớ rồi mới trả phản hồi thành công. Ở InfluxDB OSS 2.x, tài liệu storage engine mô tả rõ thứ tự append WAL, `fsync()`, cập nhật cache và response thành công. Điểm chung là write acknowledgement trên đường OSS cục bộ chỉ được trả sau bước WAL bền vững, không phải đợi compaction toàn bộ dữ liệu vào TSM.

Với InfluxDB OSS 2.x, endpoint write trả `204 No Content` khi toàn bộ batch đã được ingest và queryable. Nếu có lỗi ngữ nghĩa khiến một phần điểm bị từ chối, server có thể trả `422 Unprocessable Entity`; các điểm hợp lệ vẫn đã được ingest. `400 Bad Request` do line protocol sai có thể khiến toàn bộ request bị từ chối. Đọc body response để xác định chính xác dòng bị lỗi.

Không suy rộng semantics này sang InfluxDB Cloud (TSM): dịch vụ Cloud có thể xác nhận khi request đã validate và được queue, trong khi persistence và query consistency là bất đồng bộ. Bài này tập trung vào InfluxDB OSS 1.x/2.x.

### 15.2. Timeout sau khi gửi không đồng nghĩa write thất bại

Có một cửa sổ quan trọng: server đã ghi WAL và cập nhật cache, nhưng kết nối bị ngắt trước khi client nhận response. Client nhìn thấy timeout, nhưng dữ liệu có thể đã được lưu bền vững. Đây là trạng thái **kết quả chưa xác định ở phía client**, không thể kết luận server đã rollback.

Với retry, giữ nguyên measurement, tag set và timestamp của point ban đầu. Trong InfluxDB 1.x/2.x, point được nhận diện bởi measurement + tag set + timestamp; ghi lại cùng identity sẽ hợp nhất field set, và giá trị mới ghi đè field trùng tên. Retry cùng payload và timestamp vì thế tránh tạo một point logic mới. Nếu mỗi lần retry tạo timestamp mới, hệ thống có thể ghi thành nhiều điểm riêng.

Nếu batch có nhiều point, theo dõi response và retry có kiểm soát. Đừng gửi lại một batch không đổi vô hạn khi server trả lỗi schema/type; sửa dữ liệu bị từ chối trước.

### 15.3. Xử lý partial write và retry-after

Với OSS 2.x, `422` cho biết request có điểm bị từ chối; response body mô tả nguyên nhân và các điểm lỗi. Các điểm hợp lệ trong batch vẫn có thể đã được ghi. Vì vậy:

1. Ghi lại status và body response.
2. Phân loại dòng bị từ chối: line protocol sai, field type conflict, timestamp precision, retention violation hoặc schema issue.
3. Không retry nguyên batch mà không kiểm tra nguy cơ ghi lặp; sửa các dòng lỗi và gửi lại phần cần thiết.
4. Với `503 Service Unavailable`, tôn trọng `Retry-After` nếu có và retry với backoff.

### 15.4. Triệu chứng vận hành và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Write trả lỗi cache full/rejected | Snapshot chậm hơn ingest, disk bận hoặc cache max quá thấp | Kiểm tra cache usage, WAL growth, snapshot log, disk latency và batch rate |
| WAL tăng liên tục | Cache không flush kịp, compaction backlog hoặc shard bị ghi dồn | Xem log snapshot/compaction, dung lượng data/wal, CPU và I/O |
| Query chậm dù lượng point không tăng nhiều | Nhiều series, nhiều TSM files nhỏ, index lớn hoặc query mở nhiều shard | Kiểm tra cardinality, số TSM files/shard, time range và index |
| CPU tăng mạnh theo chu kỳ | Compaction đang giải nén/ghép block hoặc index optimization | Đối chiếu log compaction, throughput và số compaction đồng thời |
| Disk đầy sau delete | Tombstone đã ghi nhưng TSM chưa compact loại dữ liệu | Kiểm tra compaction và thời điểm shard cold; không xóa file thủ công |
| Startup lâu sau khi dừng đột ngột | Replay WAL, mở nhiều shard hoặc dựng/recover index | Kiểm tra log startup, WAL size, số shard và TSI health |
| Meta query chậm, heap tăng theo series | In-memory index hoặc cardinality cao | Kiểm tra index type, series cardinality và tag design; cân nhắc TSI theo đúng quy trình |
| Backfill chậm hơn ghi mới | Ghi vào shard cũ cần mở lại/compaction lại | Chia nhỏ backfill, giới hạn concurrency và theo dõi shard cũ |
| Một số điểm đã delete vẫn chiếm đĩa | Tombstone chỉ loại dữ liệu khỏi query trước; compaction vật lý chưa hoàn tất | Kiểm tra full compaction và trạng thái shard |

### 15.5. Phân biệt lỗi dữ liệu và lỗi index

Nếu query thiếu dữ liệu, trước tiên kiểm tra time range, retention, measurement/field, tag predicate và shard có mở thành công không. Nếu dữ liệu tồn tại trong TSM nhưng meta query hoặc filter tag hoạt động bất thường, mới điều tra TSI/in-memory index.

Rebuild TSI là thao tác bảo trì, không phải bước đầu tiên cho mọi query chậm. Trước khi rebuild, xác nhận loại index, phiên bản, backup, quyền filesystem và hướng dẫn tương ứng. Rebuild index đọc TSM/WAL và có thể tốn thời gian, CPU, RAM và I/O.

## 16. Phục hồi sau sự cố và công cụ inspect

### 16.1. Startup replay WAL để dựng lại cache

Khi `influxd` khởi động, engine mở các shard, nạp TSM files và index hiện có, sau đó đọc WAL segment còn tồn tại để dựng lại cache trong bộ nhớ. Cache sau replay cho phép query nhìn thấy các điểm đã được xác nhận trước sự cố nhưng chưa kịp snapshot thành TSM.

Đường phục hồi logic:

1. Đọc metadata để xác định database/retention policy (1.x) hoặc bucket (2.x), shard và đường dẫn storage.
2. Mở các TSM files hợp lệ và index của shard.
3. Đọc WAL segment còn lại, giải mã write/delete entry và replay vào cache.
4. Hoàn tất mở shard; query tiếp tục đọc TSM cộng với cache.
5. Snapshot/compaction tiếp tục ở nền khi điều kiện phù hợp.

Thời gian khởi động có thể tăng khi WAL lớn, có nhiều shard, index phải dựng lại hoặc storage chậm. Không xóa WAL để rút ngắn startup; làm vậy có thể loại bỏ phần dữ liệu chưa được snapshot.

### 16.2. Điều gì xảy ra nếu sự cố xảy ra ở từng thời điểm?

| Thời điểm lỗi | Client có thể thấy gì? | Cách hiểu và hành động |
| --- | --- | --- |
| Trước khi request được xác thực/ghi WAL | Không có success response | Kiểm tra lỗi request; gửi lại sau khi sửa nguyên nhân |
| Sau append WAL nhưng trước fsync | Chưa có xác nhận bền vững | Nếu crash, không giả định entry đã sống sót; client retry cùng point identity |
| Sau fsync nhưng trước khi response đến client | Client có thể timeout dù server đã lưu WAL | Kết quả chưa xác định ở client; retry với cùng timestamp/tag/field để tránh tạo point mới |
| Sau success response nhưng trước snapshot | Client đã được xác nhận | WAL đã bền vững; startup replay WAL để dựng lại cache |
| Trong khi cache snapshot/TSM compaction đang chạy | Có thể restart giữa lúc flush | Engine chỉ thu hồi WAL sau khi TSM được ghi an toàn; giữ nguyên WAL/TSM để engine phục hồi |
| Sau khi snapshot hoàn tất và WAL được thu hồi | Client đã được xác nhận | TSM file là bản lưu trữ chính cho dữ liệu đó; startup nạp TSM như bình thường |

`fsync()` bảo đảm dữ liệu được đẩy qua lớp kernel xuống thiết bị lưu trữ theo semantics của hệ điều hành. Độ bền thực tế vẫn phụ thuộc filesystem, controller, cache của thiết bị và việc chúng tuân thủ lệnh flush. Dùng storage có bảo vệ mất điện phù hợp; không coi một ổ đĩa hoặc controller bỏ qua flush là tương đương với thiết bị tuân thủ fsync.

### 16.3. Quy trình khôi phục an toàn

Khi server không khởi động hoặc dữ liệu sau restart bị thiếu:

1. Giữ nguyên thư mục `data/` và `wal/`; không xóa segment hoặc shard để thử khởi động.
2. Ghi nhận phiên bản InfluxDB, cấu hình `dir`/`wal-dir` (1.x) hoặc `engine-path` (2.x), log startup và dung lượng trống.
3. Xác nhận service đang dùng đúng volume/đường dẫn trước sự cố; lỗi mount hoặc đổi path có thể làm server nhìn thấy một data directory rỗng.
4. Tạo bản sao lưu filesystem nhất quán khi service đã dừng hoặc dùng quy trình backup chính thức; giữ nguyên bản gốc để điều tra.
5. Đọc log để phân biệt lỗi replay WAL, lỗi mở TSM, lỗi index và lỗi metadata.
6. Dùng công cụ verify/inspect đúng phiên bản trên bản sao nếu cần kiểm tra WAL/TSM.
7. Nếu WAL/TSM thực sự hỏng, phục hồi từ backup hoặc theo hướng dẫn hỗ trợ chính thức; không tự cắt WAL segment, sửa byte hay xóa tombstone.

Nếu chỉ TSI bị hỏng, cân nhắc quy trình rebuild TSI riêng sau khi đã xác minh TSM/WAL còn nguyên. Rebuild TSI không sửa được WAL bị mất hoặc TSM data bị hỏng.

### 16.4. Dùng công cụ inspect TSM, WAL và TSI

InfluxDB cung cấp công cụ inspect để đọc cấu trúc lưu trữ ở mức thấp. Chỉ chạy trên bản sao hoặc trong cửa sổ bảo trì phù hợp nếu thao tác có thể đọc lượng dữ liệu lớn; các lệnh verify/report/dump dưới đây dùng để kiểm tra, không phải thay thế backup.

### 16.5. InfluxDB 1.x

Các công cụ thường gặp:

| Lệnh | Mục đích |
| --- | --- |
| `influx_inspect report` | Báo cáo metadata/cardinality của shard |
| `influx_inspect dumptsm` | Dump thông tin mức thấp của TSM files |
| `influx_inspect dumptsi` | Dump thống kê/thông tin TSI index |
| `influx_inspect buildtsi` | Dựng TSI từ dữ liệu TSM khi chuyển index hoặc phục hồi index |
| `influx_inspect export` | Export dữ liệu TSM thành line protocol |

Ví dụ xem usage:

```bash
influx_inspect dumptsm -help
influx_inspect report -help
```

Tên lệnh và flags có thể khác giữa các bản 1.x; kiểm tra `influx_inspect -help` trên đúng binary. `buildtsi` thay đổi index trên đĩa, nên phải theo đúng quy trình bảo trì của phiên bản.

### 16.6. InfluxDB 2.x

Các lệnh inspect được gom dưới `influxd inspect`:

| Lệnh | Mục đích |
| --- | --- |
| `influxd inspect report-tsm` | Báo cáo TSM files, cardinality và time range |
| `influxd inspect dump-tsm` | Dump cấu trúc TSM mức thấp |
| `influxd inspect verify-tsm` | Kiểm tra tính toàn vẹn TSM/index/block |
| `influxd inspect dump-wal` | Dump dữ liệu WAL để debug |
| `influxd inspect verify-wal` | Kiểm tra WAL files |
| `influxd inspect report-tsi` | Báo cáo cardinality TSI files |
| `influxd inspect build-tsi` | Rebuild TSI và series file khi cần |

Ví dụ chỉ xem trợ giúp:

```bash
influxd inspect report-tsm --help
influxd inspect verify-tsm --help
```

Không chạy `build-tsi` chỉ để thử nghiệm trên production. Lệnh này đọc TSM/WAL để dựng lại index và có thể cần nhiều tài nguyên; nếu index directory đã tồn tại, lệnh có thể yêu cầu quy trình dọn/rebuild theo tài liệu chính thức. Không tự xóa thư mục index khi chưa có backup và kế hoạch phục hồi.

## 17. Bài lab: xác nhận write và phục hồi WAL sau sự cố

Lab dùng InfluxDB OSS 2.x trong môi trường thử nghiệm riêng. Giả sử bucket `factory` có measurement `sensor_readings`, tag `site`, `device_id` và field `temperature_c`. Không thử kill tiến trình hoặc thay đổi WAL trên production.

### Bước 1 — Tạo batch có timestamp cố định

```text
sensor_readings,site=plant-a,device_id=pump-07 temperature_c=38.4 1796630400000000000
sensor_readings,site=plant-a,device_id=pump-07 temperature_c=38.8 1796630460000000000
sensor_readings,site=plant-a,device_id=pump-08 temperature_c=36.5 1796630400000000000
```

Lưu các dòng vào `batch.lp`. Gửi qua endpoint `/api/v2/write` với `org`, `bucket`, `precision=ns` và token thử nghiệm. Ghi lại HTTP status, response body và thời gian phản hồi. Với batch hợp lệ trong OSS 2.x, kỳ vọng `204 No Content`.

### Bước 2 — Kiểm tra queryability ngay sau ACK

Query `sensor_readings` trong time range chứa các timestamp ở trên. Xác nhận cả ba point xuất hiện ngay sau khi nhận `204`. Dữ liệu có thể vẫn ở WAL/cache và chưa có TSM snapshot; điều đó không làm ACK mất ý nghĩa.

### Bước 3 — Quan sát WAL và cache

Lấy `engine-path`, bucket ID và shard ID từ cấu hình/runtime. Quan sát thư mục WAL trước/sau batch và log storage engine. Không giả định mỗi HTTP request tạo đúng một WAL file; segment có thể chứa nhiều write/delete entry.

### Bước 4 — Restart có trật tự

Dừng InfluxDB OSS 2.x theo cách graceful, sau đó khởi động lại. So sánh hai cấu hình trong môi trường thử nghiệm:

- `storage-wal-flush-on-shutdown: false`: WAL còn lại có thể được replay khi startup.
- `storage-wal-flush-on-shutdown: true`: shutdown sẽ snapshot/flush WAL vào TSM trước khi kết thúc.

Sau restart, query lại ba point và xác nhận dữ liệu còn nguyên. Ghi nhận thời gian startup và log replay/snapshot.

### Bước 5 — Mô phỏng crash sau ACK

Chỉ trong instance thử nghiệm có thể xóa bỏ, gửi batch và đợi `204`, sau đó mô phỏng process crash trước khi snapshot hoàn tất. Khởi động lại và query lại. Mục tiêu là quan sát WAL replay khôi phục các điểm đã ACK. Không mô phỏng mất điện trên máy chứa dữ liệu quan trọng.

### Bước 6 — Mô phỏng timeout và retry

Giả lập client mất response sau khi server đã nhận request. Gửi lại đúng các dòng trong `batch.lp` với cùng measurement, tag set, field set và timestamp. Xác nhận point identity không tăng thành point mới; InfluxDB 1.x/2.x hợp nhất field set và field trùng tên nhận giá trị của write mới. Thử đổi timestamp ở lần retry và quan sát rằng đó là một point khác.

### Bước 7 — Mô phỏng partial write trong OSS 2.x

Trong measurement thử nghiệm riêng, gửi một batch có một dòng field type conflict. Đọc HTTP status và body; xác định điểm nào bị từ chối và điểm hợp lệ nào đã được ghi. Sửa dòng lỗi rồi gửi lại phần cần thiết. Không kết luận toàn batch rollback chỉ từ một response `422`.

### Bước 8 — Trả lời câu hỏi

1. Vì sao `204` không yêu cầu TSM snapshot phải hoàn tất?
2. Nếu server đã fsync nhưng client timeout trước khi nhận response, kết quả ở client là gì?
3. Vì sao retry phải giữ nguyên timestamp và tag set?
4. `wal-fsync-delay` giúp giảm contention ra sao và ảnh hưởng write latency như thế nào?
5. `storage-wal-flush-on-shutdown` khác với replay WAL sau crash như thế nào?
6. Vì sao không được xóa WAL segment bằng tay sau khi restart lỗi?

## 18. Checklist vận hành và thiết kế

- [ ] Xác nhận đúng sản phẩm InfluxDB OSS 1.x/2.x và đúng đường dẫn `data`/`wal`.
- [ ] Xác nhận `wal-fsync-delay` (1.x) hoặc `storage-wal-fsync-delay` (2.x) phù hợp với durability và write latency.
- [ ] Đảm bảo storage layer thực thi fsync/flush đúng; dùng disk/controller có bảo vệ mất điện nếu yêu cầu durability cao.
- [ ] Chỉ coi write thành công sau khi kiểm tra response; đọc body khi có partial write hoặc lỗi schema.
- [ ] Khi client timeout, xử lý như kết quả chưa xác định; retry cùng timestamp và point identity.
- [ ] Theo dõi WAL growth, cache pressure, write rejection, snapshot lag và compaction backlog.
- [ ] Biết `storage-wal-flush-on-shutdown` (2.x) là tùy chọn graceful shutdown, không phải thay thế WAL replay sau crash.
- [ ] Sau restart, kiểm tra log replay và query dữ liệu đã ACK trước khi kết luận mất dữ liệu.
- [ ] Backup bằng công cụ chính thức và thử restore định kỳ; giữ nguyên WAL/TSM khi điều tra sự cố.
- [ ] Không xóa/sửa WAL, TSM, tombstone, TSI hoặc series files bằng tay khi server đang chạy.


## 19. Khác biệt cấu hình và file layout giữa 1.x và 2.x

### 19.1. Tên cấu hình khác nhau

| Mục đích | InfluxDB 1.x | InfluxDB 2.x |
| --- | --- | --- |
| Thư mục dữ liệu engine | `[data].dir` | `engine-path` |
| Thư mục WAL | `[data].wal-dir` | `engine-path/wal` |
| Delay trước fsync WAL | `wal-fsync-delay` | `storage-wal-fsync-delay` |
| Flush WAL khi graceful shutdown | Kiểm tra tùy chọn của bản 1.x đang chạy | `storage-wal-flush-on-shutdown` (2.7.12+) |
| Số WAL writes đồng thời | Không đồng nhất giữa các bản | `storage-wal-max-concurrent-writes` |
| Thời gian chờ tối đa khi WAL write bị queue | Không đồng nhất giữa các bản | `storage-wal-max-write-delay` |
| Cache max | `cache-max-memory-size` | `storage-cache-max-memory-size` |
| Cache snapshot threshold | `cache-snapshot-memory-size` | `storage-cache-snapshot-memory-size` |
| Snapshot khi shard cold | `cache-snapshot-write-cold-duration` | `storage-cache-snapshot-write-cold-duration` |
| Full compaction khi cold | `compact-full-write-cold-duration` | `storage-compact-full-write-cold-duration` |
| Index type (1.x) | `index-version = "inmem"` hoặc `"tsi1"` | TSI được quản lý trong storage engine 2.x |

Trong 2.x, có thể xem cấu hình runtime bằng `influx server-config` hoặc API `/api/v2/config` với quyền phù hợp. Trong 1.x, `influxd config` hiển thị cấu hình mặc định và file `influxdb.conf` có thể override. Cần xác nhận cờ khởi động và biến môi trường vì chúng có thể ghi đè file config.

Không phải mọi tùy chọn WAL đều có cùng tên hoặc semantics ở mọi bản 1.x/2.x. Đặc biệt, `storage-wal-flush-on-shutdown` chỉ có từ OSS 2.7.12; đừng thêm nó vào file config 1.x hoặc bản 2.x cũ hơn nếu binary không hỗ trợ.

### 19.2. File layout InfluxDB 1.x

Đường dẫn phụ thuộc OS và cấu hình. Với cài đặt Linux phổ biến, có thể hình dung:

```text
/var/lib/influxdb/
├── data/
│   └── <database>/
│       └── <retention-policy>/
│           └── <shard-id>/
│               ├── *.tsm
│               ├── *.tombstone
│               └── index/
└── wal/
    └── <database>/
        └── <retention-policy>/
            └── <shard-id>/
                └── *.wal
```

### 19.3. File layout InfluxDB 2.x

Trong OSS 2.x, engine path chứa `data` và `wal`; bucket ID và shard ID tạo các cấp thư mục. Metadata ngoài time-series được lưu riêng:

```text
~/.influxdbv2/
├── engine/
│   ├── data/
│   │   └── <bucket-id>/
│   │       └── autogen/
│   │           └── <shard-id>/
│   │               ├── *.tsm
│   │               ├── *.tombstone
│   │               └── index/
│   └── wal/
│       └── <bucket-id>/
│           └── autogen/
│               └── <shard-id>/
│                   └── *.wal
├── influxd.bolt
└── influxd.sqlite
```

Đường dẫn thực tế khác nhau theo cài binary, package, Docker, Kubernetes và Windows. Ví dụ Windows mặc định thường nằm dưới `%USERPROFILE%\\.influxdbv2\\engine`; Docker image có thể dùng `/var/lib/influxdb2/engine`. Luôn lấy engine path từ cấu hình runtime thay vì giả định đường dẫn.

### 19.4. Không thao tác trực tiếp file storage khi server đang chạy

TSM, WAL, tombstone, TSI và series file có quan hệ nhất quán với nhau. Không xóa, đổi tên, di chuyển hoặc chỉnh sửa thủ công file trong `data/` hay `wal/` khi InfluxDB đang chạy. Thao tác filesystem không qua engine có thể làm mất dữ liệu, làm sai index hoặc khiến shard không thể mở.

Khi cần kiểm tra cấu trúc, dùng công cụ inspect chính thức. Khi cần rebuild TSI, làm theo đúng quy trình dừng/flush và hướng dẫn của phiên bản; không tự xóa `index/` hay `_series/` nếu chưa có backup và kế hoạch phục hồi.

## 20. Tài liệu chính thức để kiểm chứng

1. [InfluxDB 1 OSS — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, TSM file format, compression, compaction, update/delete và query path.
2. [InfluxDB 2 OSS — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): write path, fsync, cache, TSM và TSI.
3. [InfluxDB 2 OSS — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/): shard group duration, lifecycle, compaction levels và retention enforcement.
4. [InfluxDB 1 OSS — TSI details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/): index partitions, LogFile, IndexFile, SeriesFile và compaction.
5. [InfluxDB 1 OSS — Configure](https://docs.influxdata.com/influxdb/v1/administration/config/): `index-version`, WAL và các tham số data engine.
6. [InfluxDB 2 OSS — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): cache, snapshot, compaction throughput và giới hạn cấu hình.
7. [InfluxDB 2 OSS — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/): engine path, data, WAL, BoltDB, SQLite và thư mục theo bucket/shard.
8. [InfluxDB 2 OSS — influxd inspect](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/): report, dump, verify và build TSI.
9. [InfluxDB 2 OSS — Verify TSM](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/verify-tsm/): kiểm tra integrity của TSM files.
10. [InfluxDB 2 OSS — Build TSI](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/build-tsi/): dựng lại TSI và series file từ TSM/WAL.
11. [InfluxDB 1 OSS — WAL and TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL segment, fsync, cache replay, snapshot và TSM lifecycle.
12. [InfluxDB 1 OSS — WAL configuration](https://docs.influxdata.com/influxdb/v1/administration/config/): `wal-dir` và `wal-fsync-delay`.
13. [InfluxDB 2 OSS — WAL configuration](https://docs.influxdata.com/influxdb/v2/reference/config-options/): `storage-wal-fsync-delay`, `storage-wal-flush-on-shutdown` và các giới hạn ghi WAL.
14. [InfluxDB 2 OSS — Troubleshoot write requests](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/): response `204`, `422`, partial write và retry handling.
15. [InfluxDB 2 OSS — Line protocol and duplicate points](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): point identity và merge field set khi retry cùng timestamp/tag set.
16. [InfluxDB 3 Enterprise glossary — TSM](https://docs.influxdata.com/influxdb3/enterprise/reference/glossary/): TSM là storage format của InfluxDB 1.x/2.x và đã được thay bằng IOx ở InfluxDB 3.

**Ghi nhớ:** Trong InfluxDB OSS 1.x/2.x, write được xác nhận sau khi WAL đã fsync và cache được cập nhật; không cần đợi TSM compaction. Nếu crash sau ACK nhưng trước snapshot, startup replay WAL để dựng lại cache. Nếu client timeout sau khi server đã fsync, retry cùng measurement, tag set và timestamp để không tạo point logic mới. WAL chỉ được thu hồi khi dữ liệu đã snapshot an toàn; không xóa segment thủ công. `wal-fsync-delay`/`storage-wal-fsync-delay` ảnh hưởng cách gom fsync và độ trễ ACK; `storage-wal-flush-on-shutdown` chỉ tác động graceful shutdown. InfluxDB Cloud (TSM) và InfluxDB 3 có semantics/storage engine khác, không áp dụng nguyên xi kết luận của OSS 1.x/2.x.
