# Cấu trúc TSM và nén timestamp, giá trị

> **Chương:** Bộ máy TSM (1.x/2.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Giải thích cấu trúc file Time-Structured Merge Tree (TSM) trong InfluxDB OSS 1.x và 2.x, cách index định vị block theo series/field/time, và các encoder nén timestamp cùng từng kiểu field. Bài nối cấu trúc file với WAL, cache, compaction và đường đọc dữ liệu để người vận hành hiểu vì sao lịch lấy mẫu đều, precision phù hợp và dữ liệu có tính lặp lại thường nén tốt hơn.

## 1. TSM giải quyết bài toán nào?

Time-series thường có lượng điểm rất lớn, được ghi liên tục theo thời gian và phần lớn là append. Một máy chủ có thể gửi CPU, RAM, network và disk metrics mỗi 10 giây; hàng nghìn thiết bị tạo ra hàng tỷ điểm trong thời gian ngắn. Nếu lưu từng point thành một bản ghi độc lập với nhiều metadata lặp lại, chi phí lưu trữ và I/O sẽ lớn.

TSM là định dạng lưu trữ chuyên dụng của InfluxDB OSS 1.x/2.x. Nó sắp xếp dữ liệu theo khóa series/field và thời gian, rồi nén timestamp và value theo các encoder phù hợp với kiểu dữ liệu và mẫu giá trị. TSM có nhiều điểm tương đồng với SSTable trong họ LSM Tree: file dữ liệu bất biến sau khi tạo, được đọc qua index và được hợp nhất định kỳ bằng compaction.

Ba mục tiêu gắn với thiết kế này:

- **Ghi bền vững:** WAL nhận write trước khi dữ liệu được chuyển thành file tối ưu cho đọc.
- **Đọc có chọn lọc:** index giúp tìm file/block theo series key và time range thay vì giải nén toàn bộ shard.
- **Nén theo đặc tính time-series:** timestamp đều, số lặp lại và các giá trị gần nhau có thể dùng encoding nhỏ hơn biểu diễn thô.

TSM không phải định dạng dữ liệu chung của mọi thế hệ InfluxDB. InfluxDB 3 Core sử dụng Parquet storage engine; không áp dụng cấu trúc file TSM của 1.x/2.x cho InfluxDB 3.

## 2. Luồng ghi: từ WAL và cache đến TSM

TSM là định dạng trên đĩa đã được tổ chức và nén. Dữ liệu mới thường đi qua WAL và cache trước khi được snapshot thành TSM.

```mermaid
flowchart TD
    A["Write API nhận line protocol"] --> B["Parse point và xác định shard"]
    B --> C["Append WAL segment"]
    C --> D["fsync WAL"]
    D --> E["Cập nhật cache và index"]
    E --> F["Trả xác nhận write"]
    E --> G["Query có thể đọc cache"]
    G --> H["Merge kết quả cache với TSM"]
    E --> I["Snapshot khi đạt ngưỡng hoặc hết thời gian idle"]
    I --> J["Tạo TSM file và fsync"]
    J --> K["FileStore cài đặt file mới"]
    K --> L["Giải phóng WAL segment đã được snapshot"]
    L --> M["Compaction hợp nhất, sắp xếp và tối ưu TSM"]
```

### 2.1. WAL là vùng ghi ưu tiên tốc độ

Write Ahead Log (WAL) là log append-only theo các segment. Trong mô tả InfluxDB 1 OSS, segment có tên dạng `_000001.wal`, số thứ tự tăng dần; write được serialize, nén Snappy và append vào WAL. InfluxDB gọi `fsync` để đẩy nội dung xuống đĩa trước khi xác nhận thành công. WAL cũng chứa các entry phục vụ thao tác xóa.

WAL tối ưu cho ghi tuần tự, nhưng không phải định dạng cuối cùng để truy vấn time-series hiệu quả. Khi server khởi động lại, WAL được đọc lại để tái tạo phần dữ liệu còn nằm trong cache. Vì vậy, WAL là một phần của đường đảm bảo độ bền, không phải bản thay thế TSM.

### 2.2. Cache giúp dữ liệu mới truy vấn được

Cache là biểu diễn trong bộ nhớ của các điểm mới được ghi nhưng chưa chuyển hết vào TSM. Dữ liệu trong cache chưa được nén như block TSM. Cache tổ chức điểm theo measurement, tag set và field; mỗi field có dải thời gian riêng.

Khi query chạy, storage engine kết hợp dữ liệu trong cache với các block đã lưu ở TSM. Vì thế, một điểm mới có thể truy vấn được trước khi snapshot TSM tiếp theo hoàn tất.

Cache có giới hạn bộ nhớ. Khi vượt ngưỡng snapshot, engine chuyển dữ liệu sang TSM và giải phóng WAL segment tương ứng sau khi file mới được ghi bền vững. Nếu tốc độ ingest liên tục vượt khả năng snapshot/compaction, cache có thể tiến tới giới hạn trên và gây backpressure hoặc từ chối write.

### 2.3. Shard phân chia dữ liệu theo thời gian

Trong InfluxDB 1.x, mỗi shard ánh xạ tới một storage engine riêng, có WAL và TSM files riêng. InfluxDB 2.x tổ chức dữ liệu theo bucket và shard group; storage engine vẫn dùng WAL, cache và TSM.

Shard giúp giới hạn phạm vi dữ liệu theo thời gian và áp dụng retention. Độ dài shard group phụ thuộc retention policy/bucket và cấu hình/version; không nên coi ví dụ một shard mỗi bảy ngày trong tài liệu là quy tắc cố định cho mọi deployment.

## 3. Bốn vùng của một TSM file

TSM file là tập tin chỉ đọc (read-only) sau khi được tạo và có thể được memory-map. Cấu trúc logic gồm bốn vùng:

```text
+-------------------+---------------------------+---------------------+----------+
| Header            | Blocks                    | Index               | Footer   |
+-------------------+---------------------------+---------------------+----------+
| Magic + version   | CRC32 + block data        | Key và block entries| Index offset
+-------------------+---------------------------+---------------------+----------+
       5 bytes              N bytes                 N bytes          fixed field
```

### 3.1. Header: nhận diện định dạng

Header có 5 byte trong định dạng được tài liệu InfluxDB 1 OSS mô tả:

- 4 byte magic number để nhận diện TSM file.
- 1 byte version để xác định phiên bản định dạng file.

Header không chứa toàn bộ schema hoặc danh sách series; phần index ở cuối file mới mô tả các key và block.

### 3.2. Blocks: vùng chứa dữ liệu nén

Blocks chứa payload của từng dải dữ liệu. Mỗi block có CRC32 checksum 4 byte đi kèm phần data. Checksum cho phép phát hiện block bị hỏng khi đọc; nó không phải cơ chế sửa lỗi, mã hóa hay bảo đảm dữ liệu đúng về mặt nghiệp vụ.

Payload block chứa kiểu dữ liệu, phần timestamp đã encode và phần value đã encode. File format không cần giải mã toàn bộ block để biết block nằm ở offset nào hoặc khoảng thời gian nào; metadata đó nằm trong index.

### 3.3. Index: ánh xạ key đến block

Index được sắp xếp theo key theo thứ tự từ điển, sau đó theo thời gian. Một key TSM đại diện cho measurement + tag set + một field key. Vì vậy, một point có nhiều field thường tạo nhiều key/entry riêng trong TSM.

Một index entry mô tả:

- Độ dài và nội dung key.
- Kiểu dữ liệu của block, chẳng hạn float, integer, boolean hoặc string.
- Số block entry theo key.
- Thời gian nhỏ nhất và lớn nhất của từng block.
- Offset của block trong file.
- Kích thước block.

Ví dụ cấu trúc khái niệm:

```text
Key: cpu,host=api-01,region=hn usage_idle
  Block 1: min_time=10:00:00, max_time=10:04:59, offset=..., size=...
  Block 2: min_time=10:05:00, max_time=10:09:59, offset=..., size=...

Key: cpu,host=api-01,region=hn usage_user
  Block 1: min_time=10:00:00, max_time=10:04:59, offset=..., size=...
```

Đây là minh họa logic, không phải byte dump thực tế. Với key và timestamp cần tìm, engine có thể kiểm tra file có block tương ứng hay không, block nằm ở đâu và cần đọc bao nhiêu byte. Min/max time cũng giúp loại bỏ block không giao với time range của query.

### 3.4. Footer: vị trí bắt đầu index

Footer lưu offset trỏ tới đầu index. Nhờ biết vị trí index từ cuối file, reader có thể tìm metadata block mà không phải quét tuần tự toàn bộ vùng data. Chi tiết kích thước và biểu diễn nhị phân là nội bộ định dạng; ứng dụng không nên tự sửa hoặc tạo TSM file bằng cách ghi byte thủ công.

## 4. TSM key, series key và field key

Cần phân biệt hai khái niệm gần nhau:

- **Series key:** measurement cùng toàn bộ tag key/value; xác định một chuỗi thời gian theo tag set.
- **TSM key:** series key cộng thêm một field key; xác định dải timestamp/value của một field cụ thể.

Ví dụ line protocol:

```text
cpu,host=api-01,region=hn usage_idle=78.6,usage_user=21.4 1735689600000000000
```

Point này có một series key:

```text
cpu,host=api-01,region=hn
```

và hai TSM keys:

```text
cpu,host=api-01,region=hn usage_idle
cpu,host=api-01,region=hn usage_user
```

TSM lưu timestamp và value theo từng field key. Cách tổ chức này cho phép query chỉ đọc field cần thiết, tránh giải mã các field không được chọn. Đây là một phần lý do TSM có tính chất column-oriented.

Không hiểu nhầm rằng mọi field của một point nằm trong cùng một chuỗi value. Khi một measurement có nhiều field, dữ liệu của mỗi field được tổ chức thành dải riêng theo series key và thời gian.

## 5. Bên trong một block

Một block chứa timestamp và value cho cùng một TSM key. Hai phần này được nén độc lập:

```text
+----------+-------------+-----------------------+--------------------+
| Type     | Length      | Encoded timestamps    | Encoded values     |
+----------+-------------+-----------------------+--------------------+
| 1 byte   | variable    | N bytes               | N bytes            |
+----------+-------------+-----------------------+--------------------+
```

Tách riêng timestamp và value giúp engine chọn encoder phù hợp:

- Timestamp thường có tính tuần tự và khoảng cách lặp lại.
- Float có thể có bit pattern gần nhau giữa các lần đo.
- Integer có thể có giá trị nhỏ hoặc lặp lại.
- Boolean chỉ có hai trạng thái.
- String có thể có chuỗi con lặp lại.

Mỗi block có metadata loại block và thông tin encoder. Phần CRC32 ở ngoài payload bảo vệ tính toàn vẹn của block trên đĩa. Ranh giới block cũng giới hạn phạm vi giải nén: query có thể đọc các block giao với series/time range đã chọn thay vì giải mã cả file.

## 6. Nén timestamp: delta, scaling, RLE và Simple8b

### 6.1. Vì sao timestamp có thể nén tốt?

Timestamp Unix ở độ phân giải nanosecond có thể cần tối đa 8 byte nếu lưu nguyên giá trị 64-bit. Tuy nhiên, chuỗi thời gian thường tăng dần và có chu kỳ tương đối ổn định.

Ví dụ thiết bị gửi mỗi 10 giây:

| Mẫu | Timestamp minh họa | Delta so với mẫu trước |
|---|---|---:|
| 1 | 10:00:00 | — |
| 2 | 10:00:10 | 10 giây |
| 3 | 10:00:20 | 10 giây |
| 4 | 10:00:30 | 10 giây |
| 5 | 10:00:40 | 10 giây |

Thay vì lưu năm timestamp tuyệt đối rất lớn, encoder có thể lưu timestamp đầu và các delta nhỏ. Khi delta đều, chuỗi timestamp có cấu trúc rất thuận lợi cho nén.

### 6.2. Delta encoding

Với dãy timestamp tăng dần \(t_0,t_1,\ldots,t_n\), encoder tạo:

\[
d_i = t_i - t_{i-1}
\]

Timestamp đầu là mốc gốc; các timestamp sau được biểu diễn bằng chênh lệch so với giá trị trước. Delta thường nhỏ hơn nhiều so với timestamp tuyệt đối, đặc biệt khi các điểm được lấy mẫu đều.

Nếu khoảng cách giữa các điểm không đều, delta vẫn biểu diễn được thời gian nhưng có thể cần nhiều bit hơn. Một outlier rất lớn cũng có thể làm encoder phải chọn cách lưu ít nén hơn.

### 6.3. Scaling các delta có ước chung

TSM có thể scale các delta dựa trên ước chung lớn nhất phù hợp, đồng thời là lũy thừa của 10. Ví dụ timestamp cách nhau đúng 10 giây ở precision nanosecond tạo delta rất lớn tính bằng nanosecond; chia theo đơn vị chung có thể biến chuỗi delta thành các số nhỏ hơn.

Scaling không thay đổi thời điểm thực; decoder khôi phục lại đơn vị bằng metadata encoder. Mục tiêu là giúp các số nguyên sau delta nhỏ và dễ đóng gói hơn.

### 6.4. Run-length encoding cho delta lặp lại

Nếu tất cả delta trong block giống nhau, có thể dùng Run-Length Encoding (RLE): lưu giá trị delta cùng số lần lặp thay vì lưu từng delta.

Ví dụ:

```text
Raw deltas: 10s, 10s, 10s, 10s, 10s, 10s
RLE idea:   10s repeated 6 times
```

RLE rất phù hợp với sensor có chu kỳ gửi cố định. Nếu collector có jitter hoặc mất mẫu làm khoảng cách thay đổi, chuỗi delta không còn đồng nhất và RLE có thể không được chọn.

### 6.5. Simple8b cho các số nguyên nhỏ

Nếu RLE không phù hợp và các delta sau scaling nằm trong giới hạn encoder, TSM có thể dùng Simple8b. Đây là kiểu đóng gói số nguyên theo word 64-bit: một word mang nhiều số nguyên nhỏ cùng selector mô tả cách chia bit.

Tài liệu InfluxDB 1 OSS mô tả ngưỡng delta nhỏ hơn \(2^{60}-1\) cho nhánh Simple8b. Nếu một giá trị vượt giới hạn, encoder có thể lưu delta không nén bằng 8 byte cho mỗi giá trị trong block. Đây là fallback có chủ đích: bảo đảm biểu diễn được dữ liệu thay vì cố nén khiến việc giải mã không an toàn.

### 6.6. Timestamp precision và tác động tới nén

InfluxDB khuyến nghị dùng precision thô nhất đáp ứng nhu cầu nghiệp vụ. Nếu cảm biến chỉ đo mỗi giây, không cần gửi timestamp nanosecond giả tạo. Precision phù hợp giúp:

- Delta có giá trị nhỏ hơn và có cấu trúc dễ nhận diện.
- Tránh các khác biệt nanosecond vô nghĩa do đồng hồ/producer tạo ra.
- Giảm khả năng nhiều mẫu bị đẩy vào các giá trị thời gian ngẫu nhiên.
- Giảm nguy cơ hiểu sai timestamp do nhầm đơn vị.

Không hạ precision nếu nghiệp vụ thực sự cần phân biệt hai sự kiện gần nhau hơn. Khi nhiều sự kiện cùng series bị làm tròn về cùng timestamp, identity có thể va chạm và gây hợp nhất điểm.

## 7. Nén field value theo kiểu dữ liệu

Timestamp được nén độc lập với value. TSM chọn encoder theo kiểu field và hình dạng dữ liệu.

| Kiểu field | Cách nén được mô tả trong TSM | Khi có lợi |
|---|---|---|
| Float | Gorilla-style XOR encoding | Giá trị liên tiếp có bit pattern gần nhau |
| Integer | ZigZag rồi Simple8b; RLE nếu mọi giá trị giống nhau | Số nguyên nhỏ, hoặc counter/flag số ít thay đổi |
| Boolean | Bit packing, một bit cho mỗi giá trị | Trạng thái true/false |
| String | Snappy trên chuỗi được ghép liên tiếp trong block | Chuỗi có mẫu lặp hoặc nội dung tương tự |

### 7.1. Float: Gorilla-style XOR

Float thường được lưu dưới dạng IEEE-754 64-bit. Thay vì ghi nguyên 64 bit cho từng mẫu, encoder XOR bit pattern của float hiện tại với bit pattern trước đó:

\[
x_i = bits(v_i) \oplus bits(v_{i-1})
\]

Nếu hai giá trị gần nhau, XOR thường có nhiều bit 0. Encoder lưu thông tin điều khiển về số bit 0 ở đầu/cuối và phần khác biệt cần thiết, nhờ đó giảm lượng bit phải ghi.

Ví dụ một cảm biến nhiệt độ dao động nhẹ quanh 25°C có thể tạo nhiều bit pattern gần nhau. Một dãy float thay đổi ngẫu nhiên trên toàn miền giá trị sẽ ít tận dụng được lợi ích này. Gorilla-style trong TSM áp dụng cho value; timestamp được mã hóa bằng cơ chế timestamp riêng.

### 7.2. Integer: ZigZag và Simple8b

Integer có thể âm hoặc dương. ZigZag biến số nguyên có dấu thành số không dấu theo cách đưa các giá trị gần 0 về số nhỏ:

| Integer gốc | ZigZag minh họa |
|---:|---:|
| -2 | 3 |
| -1 | 1 |
| 0 | 0 |
| 1 | 2 |

Các số ZigZag nhỏ có thể được đóng gói bằng Simple8b. Nếu mọi giá trị trong block giống nhau, RLE có thể biểu diễn chúng gọn hơn. Nếu có giá trị vượt giới hạn encoder, TSM có thể fallback sang dạng không nén cho block theo quy tắc được mô tả trong tài liệu.

Không nhầm ZigZag của integer value với delta encoding của timestamp. Hai encoder giải quyết hai loại dữ liệu khác nhau.

### 7.3. Boolean: bit packing

Boolean chỉ có hai trạng thái true/false. Mỗi giá trị có thể biểu diễn bằng một bit thay vì một byte hoặc một word đầy đủ. Block lưu số lượng Boolean bằng variable-byte encoding ở phần đầu, sau đó đóng gói các bit.

Ví dụ 1.000 trạng thái boolean về mặt thông tin chỉ cần 1.000 bit trước overhead, thay vì 1.000 byte nếu mỗi trạng thái được lưu bằng một byte. Đây là phép so sánh khái niệm, không phải kích thước file đảm bảo.

### 7.4. String: Snappy

String được ghép liên tiếp trong block rồi nén bằng Snappy. Snappy ưu tiên tốc độ giải nén và nén nhanh, phù hợp dữ liệu có các đoạn lặp. Nếu mỗi giá trị string là một UUID ngẫu nhiên khác nhau, tỷ lệ nén có thể thấp hơn nhiều so với trạng thái lặp như `"running"`, `"idle"` hoặc `"warning"`.

String field hữu ích cho dữ liệu sự kiện/nhãn, nhưng lưu nhiều payload dài hoặc chuỗi ngẫu nhiên sẽ làm giảm lợi ích nén. Nếu giá trị là metadata ổn định để lọc/phân nhóm, hãy cân nhắc vai trò tag; nếu là nội dung đo lường thay đổi, giữ ở field.

## 8. Ví dụ tổng hợp: cùng block, hai kiểu dữ liệu khác nhau

Giả sử một series của cảm biến ghi nhiệt độ và trạng thái hoạt động mỗi 10 giây:

```text
environment,device_id=s07,site=hn temp_c=25.1,active=true 1735689600000000000
environment,device_id=s07,site=hn temp_c=25.2,active=true 1735689610000000000
environment,device_id=s07,site=hn temp_c=25.2,active=true 1735689620000000000
environment,device_id=s07,site=hn temp_c=25.3,active=false 1735689630000000000
environment,device_id=s07,site=hn temp_c=25.2,active=false 1735689640000000000
```

Ở mức khái niệm:

- Timestamp có delta đều 10 giây; có thể được scaling rồi RLE.
- Float temperature thay đổi nhẹ; XOR giữa bit pattern liên tiếp có thể nhỏ.
- Boolean active lặp true rồi false; bit packing thể hiện trạng thái gọn.
- Tag set device_id/site xác định series; mỗi field tạo một TSM key riêng.

Nếu thêm một field request_id có chuỗi UUID ngẫu nhiên ở mỗi điểm, phần string đó có thể nén kém hơn. Nếu timestamp bị jitter ngẫu nhiên, timestamp encoder khó dùng RLE và có thể cần Simple8b hoặc fallback khác. Không thể dự đoán tỷ lệ nén chỉ từ số lượng point; phải đo trên workload thực.

## 9. Index giúp query không phải giải nén toàn bộ file

Khi query yêu cầu một measurement, tag set, field và time range, storage engine dùng metadata để thu hẹp dữ liệu:

1. Chọn shard có time range giao với query.
2. Xác định các TSM file có thể chứa series/time cần tìm.
3. Tìm TSM key trong index (có thể dùng binary search).
4. Kiểm tra min/max timestamp của từng block entry.
5. Bỏ qua block không giao time range.
6. Đọc block phù hợp, kiểm tra CRC32 và giải nén timestamp/value.
7. Hợp nhất dữ liệu từ nhiều file/cache theo quy tắc storage engine.

Index được sắp xếp theo key và time giúp tìm block hiệu quả. Nếu nhiều file có block time overlap, engine phải xử lý thứ tự và precedence khi hợp nhất dữ liệu. Vì vậy compaction có vai trò vừa tối ưu nén vừa giảm số file/block chồng lấn cần xét.

### 9.1. TSM index và TSI không phải cùng một thứ

- **TSM index:** nằm trong mỗi TSM file, ánh xạ TSM key và time range đến offset/size của block trong chính file đó.
- **TSI (Time Series Index):** chỉ mục series ở cấp shard/bucket, giúp tìm measurement, tag, field và series keys khi cardinality lớn.
- **In-memory index:** cấu trúc chỉ mục trong bộ nhớ được engine sử dụng; cách triển khai phụ thuộc cấu hình/version.

TSI không thay thế block index của TSM. Một query thường cần xác định series keys trước, sau đó mới định vị block dữ liệu tương ứng trong TSM files.

## 10. Compaction: vì sao nhiều file nhỏ được hợp nhất?

Snapshot tạo TSM file từ cache/WAL. Theo thời gian, nhiều file TSM xuất hiện với các dải key và time có thể giao nhau. Compaction hợp nhất các file để dữ liệu được tổ chức tốt hơn cho đọc và nén.

Tài liệu InfluxDB 1 OSS mô tả các giai đoạn:

| Giai đoạn | Mục đích |
|---|---|
| Snapshot | Chuyển cache/WAL thành TSM để giải phóng bộ nhớ và WAL segment |
| Level compaction | Hợp nhất các TSM file theo level, giảm file nhỏ và cải thiện tổ chức block |
| Index optimization | Phân bố series/index để giảm index lặp và gom dữ liệu cùng series gần nhau hơn |
| Full compaction | Tạo tập file tối ưu, áp dụng các tối ưu index/level và loại dữ liệu đã bị xóa |

Ở các level thấp, compaction có thể tránh giải nén/ghép lại block để giảm CPU. Ở các giai đoạn cao hơn, block có thể được tái kết hợp nhằm tăng compression ratio và giảm overlap. Tài liệu 1 OSS mô tả level 1–4; chi tiết lịch chạy và ngưỡng là nội bộ engine, có thể thay đổi theo phiên bản.

### 10.1. Tombstone và dữ liệu đã xóa

Khi xóa measurement/series/time range, engine ghi thông tin xóa và tạo tombstone để reader bỏ qua block bị xóa. Dữ liệu vật lý có thể còn trong TSM file cho tới khi compaction loại bỏ hoàn toàn.

Vì vậy, dung lượng đĩa không nhất thiết giảm ngay sau một thao tác delete. Query có thể đã không trả dữ liệu bị xóa trong khi block cũ vẫn còn chờ compaction.

### 10.2. Compaction ảnh hưởng hiệu năng như thế nào?

Compaction tiêu thụ CPU, I/O và có thể cần bộ nhớ để đọc/ghi block. Khi ingest liên tục cao, snapshot/compaction không theo kịp có thể làm cache tăng, WAL giữ lâu hơn và write chịu backpressure. Ngược lại, quá nhiều file nhỏ và index trùng lặp làm query phải kiểm tra nhiều file hơn.

Theo dõi tình trạng compaction cùng với write throughput, cache/WAL, disk I/O và query latency; không đánh giá sức khỏe TSM chỉ bằng kích thước file cuối cùng.

## 11. Những yếu tố ảnh hưởng đến compression ratio

### 11.1. Chu kỳ timestamp

Timestamp đều thường tạo delta lặp lại và giúp RLE hoặc Simple8b hiệu quả. Timestamp jitter, sai clock hoặc precision quá chi tiết có thể tạo delta lớn và khó nén.

Dùng precision thô nhất phù hợp với độ chính xác thực của phép đo. Không tự tạo nanosecond khác nhau chỉ để tránh collision nếu sự kiện không có độ chính xác đó.

### 11.2. Giá trị lặp và giá trị gần nhau

- Boolean lặp lại tận dụng bit packing.
- Integer hằng định có thể dùng RLE.
- Integer nhỏ tận dụng ZigZag/Simple8b.
- Float thay đổi nhẹ có thể tận dụng XOR.
- String có nội dung lặp tận dụng Snappy.

Dữ liệu ngẫu nhiên hoặc có entropy cao không thể nén nhiều mà không mất thông tin. TSM không dùng nén mất dữ liệu để làm tròn giá trị đo.

### 11.3. Field type ổn định

Một field nên giữ kiểu nhất quán. Nếu cùng field key bị gửi với kiểu khác nhau, write có thể gặp type conflict hoặc hành vi khác theo shard/version; đó là vấn đề schema, không phải một cách để chọn encoder linh hoạt từng điểm.

Không chuyển số thành string chỉ để “dễ nén” hoặc đưa mọi giá trị vào một field chung. Kiểu field rõ ràng giúp engine chọn encoder phù hợp và query xử lý đúng kiểu.

### 11.4. Sắp xếp tag và cấu trúc line protocol

Tài liệu line protocol khuyến nghị sắp tag key theo thứ tự phù hợp trước khi gửi để giảm chi phí xử lý. Đây không phải encoder nén timestamp/value, nhưng giúp dữ liệu đầu vào nhất quán và có thể cải thiện hiệu quả ingest.

Không tạo tag có giá trị biến đổi theo từng point nếu không cần lọc theo nó. Cardinality lớn làm tăng số series và chi phí index; TSM block compression không loại bỏ chi phí quản lý series key.

## 12. Kiểm tra TSM file và chẩn đoán vận hành

### 12.1. Dùng influxd inspect report-tsm

InfluxDB OSS 2.x cung cấp lệnh inspect để báo cáo thông tin TSM file. Ví dụ:

```bash
influxd inspect report-tsm \
  --data-path /var/lib/influxdb/engine/data \
  --detailed
```

Đường dẫn trên chỉ là ví dụ cài đặt Linux package; hãy thay bằng data path thật của deployment. Lệnh có thể báo cáo:

- Tên file TSM.
- Cardinality series trong file.
- Số series lần đầu xuất hiện trong file.
- Timestamp nhỏ nhất/lớn nhất.
- Thời gian load TSM index và áp dụng tombstone.
- Cardinality theo organization/bucket/measurement, field keys và tag values khi dùng --detailed.

Lệnh này phục vụ kiểm tra/đọc metadata; không phải công cụ sửa file TSM hoặc ép compaction tùy ý.

### 12.2. Đọc dấu hiệu bất thường

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| Nhiều TSM file nhỏ | Snapshot/compaction liên tục, shard mới hoặc workload ghi dày |
| Index load time tăng | Nhiều series/index entries hoặc nhiều file cần mở |
| Cardinality tăng nhanh | Tag values tăng không kiểm soát hoặc ID động được đưa vào tag |
| Disk tăng dù query đã delete | Tombstone chưa được compaction loại bỏ |
| Query time range hẹp vẫn đọc nhiều file | File/block overlap hoặc query chọn quá nhiều series |
| Cache/WAL tăng kéo dài | Snapshot/compaction không theo kịp tốc độ write |
| Compression ratio giảm | Timestamp jitter, value ngẫu nhiên, field string dài hoặc thay đổi pattern dữ liệu |

Không kết luận nguyên nhân chỉ từ một chỉ số. Đối chiếu cardinality, số TSM files, time range, write rate, compaction và query plan/log.

### 12.3. Không thao tác trực tiếp trên file đang chạy

TSM file là thành phần nội bộ của storage engine. Không chỉnh byte, đổi tên, xóa hoặc di chuyển TSM/WAL/tombstone thủ công khi server đang hoạt động. Dùng backup/restore, retention, delete API và công cụ inspect/administration được hỗ trợ. Sao chép file dữ liệu đang mở mà không tuân thủ quy trình backup có thể tạo bản sao không nhất quán giữa WAL, TSM, index và metadata.

## 13. Phân biệt TSM 1.x/2.x với InfluxDB 3

| Chủ đề | InfluxDB OSS 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
|---|---|---|---|
| Storage format | TSM | TSM | Parquet storage engine |
| Write durability path | WAL + cache rồi snapshot TSM | WAL + cache rồi snapshot TSM | WAL/buffer và persistence thành Parquet theo pipeline riêng |
| File organization | TSM header, blocks, index, footer | TSM format và compaction | Parquet files/partitions, không phải TSM |
| Index | In-memory index; TSI tùy cấu hình | In-memory index/TSI | Catalog/table index và cơ chế của engine 3 |
| Compression | Encoder TSM theo timestamp và field type | TSM compression; chi tiết nội bộ theo version | Parquet columnar encoding/compression |

InfluxDB OSS 2.x vẫn dùng TSM, dù các API, bucket model, CLI, Flux và một số thành phần quản trị khác với 1.x. Tài liệu 1 OSS mô tả chi tiết định dạng và các encoder; tài liệu 2 OSS xác nhận TSM vẫn là định dạng lưu trữ và nhấn mạnh việc tổ chức field values theo series key/time.

InfluxDB 3 Core lưu dữ liệu bằng Parquet. Không tìm TSM file, không chạy report-tsm để kiểm tra Parquet và không áp dụng sơ đồ header/blocks/index/footer TSM cho InfluxDB 3. Enterprise 3 có các lựa chọn storage engine theo phiên bản/triển khai; cần đọc tài liệu đúng edition thay vì suy từ tên “InfluxDB 3”.

## 14. Bài thực hành: dự đoán encoder phù hợp

### 14.1. Chuẩn bị dữ liệu mẫu

Xét bốn field có cùng nhịp lấy mẫu:

```text
sensor,device=s07 temperature=25.1 1735689600000000000
sensor,device=s07 temperature=25.2 1735689610000000000
sensor,device=s07 temperature=25.2 1735689620000000000
sensor,device=s07 temperature=25.3 1735689630000000000

sensor,device=s07 door_open=true 1735689600000000000
sensor,device=s07 door_open=true 1735689610000000000
sensor,device=s07 door_open=false 1735689620000000000
sensor,device=s07 door_open=false 1735689630000000000

sensor,device=s07 pulse_count=100i 1735689600000000000
sensor,device=s07 pulse_count=101i 1735689610000000000
sensor,device=s07 pulse_count=102i 1735689620000000000
sensor,device=s07 pulse_count=103i 1735689630000000000

sensor,device=s07 state="idle" 1735689600000000000
sensor,device=s07 state="idle" 1735689610000000000
sensor,device=s07 state="running" 1735689620000000000
sensor,device=s07 state="running" 1735689630000000000
```

Các line chỉ minh họa kiểu dữ liệu và pattern; khi ghi thực tế cần bảo đảm precision API tương ứng với timestamp nanosecond.

### 14.2. Phân tích từng field

| Field | Pattern | Encoder có thể phù hợp | Lý do |
|---|---|---|---|
| temperature | Float thay đổi nhỏ | Gorilla-style XOR | Bit pattern liên tiếp có thể gần nhau |
| door_open | Boolean lặp theo đoạn | Bit packing | Mỗi giá trị chỉ cần một bit |
| pulse_count | Integer nhỏ, tăng đều | ZigZag + Simple8b | Giá trị nguyên nhỏ, dễ đóng gói |
| state | String lặp lại | Snappy | Nội dung chuỗi lặp trong block |

Tất cả field dùng timestamp có delta 10 giây, nên phần timestamp có thể tận dụng delta/scaling và RLE nếu block có chuỗi delta đồng nhất.

### 14.3. Thay đổi dữ liệu để quan sát hiệu quả

Tạo hai nhóm dữ liệu thử nghiệm:

- Nhóm A: timestamp đều 10 giây, nhiệt độ dao động nhỏ, trạng thái boolean/string lặp.
- Nhóm B: timestamp jitter ngẫu nhiên, float ngẫu nhiên, string UUID khác nhau ở mỗi point.

Sau khi ingest đủ dữ liệu vào môi trường lab InfluxDB OSS 2.x, so sánh dung lượng TSM, số block/file và báo cáo inspect. Không giả định một tỷ lệ nén cố định; kết quả phụ thuộc số điểm, series cardinality, block boundaries, compaction và phiên bản engine.

### 14.4. Câu hỏi thực hành

1. Timestamp nào tạo delta dễ RLE hơn: 10 giây đều hay khoảng cách 9,8/10,4/9,9 giây?
2. Field nào có lợi nhất từ bit packing: temperature float hay door_open boolean?
3. Vì sao UUID string ngẫu nhiên khó nén hơn state lặp?
4. Nếu giảm precision xuống giây, hai event cùng giây có thể gặp vấn đề gì?
5. Nếu device_id là tag, field TSM key của temperature thay đổi thế nào khi device thay đổi?

**Gợi ý:** trả lời dựa trên delta timestamp, encoder theo kiểu field và series key. Không dùng “nén tốt” làm lý do để làm mất độ chính xác sự kiện.

## 15. Lỗi thường gặp khi đọc cấu trúc TSM

| Hiểu nhầm | Thực tế |
|---|---|
| Một point tương ứng một block | Block chứa một dải timestamp/value cho một TSM key; nhiều point có thể nằm chung block |
| Một TSM key chỉ là measurement | Key gồm measurement, tag set và field key |
| Series key và TSM key giống hệt nhau | Series key là measurement + tag set; TSM key bổ sung field key |
| Index lưu toàn bộ value | Index lưu key và metadata block; value nằm trong block data |
| CRC32 nén dữ liệu | CRC32 dùng phát hiện lỗi block, không phải encoder nén |
| Tất cả timestamp luôn dùng 8 byte | Timestamp được delta/scaling và có thể RLE/Simple8b; raw 8 byte là fallback |
| Float dùng Simple8b | Float dùng Gorilla-style XOR; integer mới dùng ZigZag/Simple8b trong mô tả TSM |
| Boolean lưu một byte mỗi mẫu | Boolean có thể bit-pack một bit mỗi giá trị |
| Compaction chỉ giảm dung lượng | Compaction còn tối ưu index, gom series, giảm overlap và loại dữ liệu tombstone |
| Delete làm file giảm ngay | Tombstone có thể khiến dữ liệu bị ẩn trước khi compaction xóa vật lý |
| TSM là engine của InfluxDB 3 | InfluxDB 3 Core dùng Parquet storage engine |
| Có thể chỉnh TSM bằng text editor | Đây là binary internal format; dùng tool được hỗ trợ |

## 16. Bài tập và lời giải

### Bài 1 — Xác định TSM key

Point có measurement disk, tag host=web01, field used_pct và free_bytes.

**Đáp án:** có một series key disk,host=web01; TSM có hai key riêng, một cho used_pct và một cho free_bytes.

### Bài 2 — Tìm vùng chứa block

Index entry cho key cpu,host=api-01 usage_idle ghi min time 10:00, max time 10:05. Query yêu cầu 11:00–12:00.

**Đáp án:** block không giao time range nên engine có thể bỏ qua mà không cần giải nén payload.

### Bài 3 — Timestamp delta

Các timestamp cách nhau 15 giây liên tục. Encoder có cơ hội sử dụng chiến lược nào?

**Đáp án:** delta encoding tạo dãy delta lặp 15 giây; sau scaling, nếu mọi delta bằng nhau, RLE có thể được chọn.

### Bài 4 — Float hay integer?

Field lưu nhiệt độ 23.1, 23.2, 23.1 dưới dạng float. Encoder nào phù hợp theo mô tả TSM?

**Đáp án:** Gorilla-style XOR cho float. Integer encoder ZigZag/Simple8b không phải encoder float.

### Bài 5 — Chuỗi boolean

Một field boolean có 10.000 giá trị true/false. Vì sao bit packing hiệu quả?

**Đáp án:** mỗi giá trị cần một bit trong phần dữ liệu được pack, thay vì biểu diễn từng giá trị bằng byte/word riêng; số lượng giá trị vẫn được lưu để decoder biết độ dài.

### Bài 6 — Tác động của jitter

Sensor dự kiến gửi mỗi giây nhưng timestamp dao động ngẫu nhiên quanh lịch. Điều gì có thể xảy ra?

**Đáp án:** delta timestamp không còn lặp đều, nên RLE kém phù hợp; encoder có thể dùng Simple8b hoặc fallback ít nén hơn. Cần kiểm tra clock và lịch gửi, nhưng không được làm tròn timestamp nếu điều đó làm mất độ chính xác nghiệp vụ.

### Bài 7 — Xóa dữ liệu nhưng dung lượng không giảm

Sau delete, query không thấy điểm cũ nhưng file TSM vẫn chiếm dung lượng.

**Đáp án:** tombstone có thể đã khiến reader bỏ qua dữ liệu; compaction sau đó mới loại block đã xóa khỏi file và thu hồi dung lượng.

### Bài 8 — InfluxDB 3 không có TSM?

Một operator tìm file .tsm trong data directory của InfluxDB 3 Core.

**Đáp án:** Core dùng Parquet storage engine. TSM là định dạng của OSS 1.x/2.x, không phải định dạng file lưu trữ của Core 3.

### Câu hỏi tự kiểm tra

1. **TSM là gì?** Time-Structured Merge Tree, định dạng lưu trữ time-series của InfluxDB OSS 1.x/2.x.
2. **TSM file có mấy vùng chính?** Header, blocks, index và footer.
3. **Header dùng để làm gì?** Nhận diện file và version.
4. **CRC32 nằm ở đâu?** Đi kèm block data để phát hiện block hỏng.
5. **Index sắp xếp theo gì?** Key theo thứ tự từ điển rồi theo time.
6. **TSM key gồm gì?** Measurement, tag set và một field key.
7. **Footer chứa gì?** Offset trỏ tới đầu index.
8. **Vì sao timestamp được delta-encode?** Timestamp liền nhau thường cách nhau ít hơn rất nhiều so với giá trị tuyệt đối.
9. **Khi delta giống nhau, encoder có thể dùng gì?** Run-length encoding.
10. **Simple8b dùng cho mục tiêu nào?** Đóng gói nhiều số nguyên nhỏ vào word 64-bit.
11. **Float dùng encoder nào?** Gorilla-style XOR.
12. **Integer dùng những chiến lược nào?** ZigZag, Simple8b và RLE khi thích hợp.
13. **Boolean được mã hóa thế nào?** Bit packing, một bit cho mỗi giá trị.
14. **String được nén thế nào?** Snappy trên chuỗi ghép trong block.
15. **Compaction làm gì?** Hợp nhất file, tối ưu index/block, cải thiện nén và loại dữ liệu bị tombstone.
16. **TSI khác TSM index thế nào?** TSI tìm series keys ở cấp shard; TSM index tìm block trong một TSM file.
17. **Vì sao không nên dùng precision nhỏ hơn nhu cầu?** Timestamp đều và ít delta giả thường nén tốt hơn; precision thô không phù hợp có thể làm va chạm thời điểm.
18. **InfluxDB 3 Core có dùng TSM không?** Không; Core lưu dữ liệu bằng Parquet storage engine.

## 17. Tài liệu tham khảo chính thức

- [InfluxDB OSS 1.x — In-memory indexing and the Time-Structured Merge Tree (TSM)](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/).
- [InfluxDB OSS 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/).
- [InfluxDB OSS 2.x — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/).
- [InfluxDB OSS 2.x — influxd inspect report-tsm](https://docs.influxdata.com/influxdb/v2/reference/cli/influxd/inspect/report-tsm/).
- [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
- [InfluxDB OSS 2.x — Line protocol tutorial](https://docs.influxdata.com/influxdb/v2/write-data/get-started/).
- [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/).
- [InfluxDB 3 Core — Data durability and write path](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).

**Ghi nhớ:** TSM file gom dữ liệu theo measurement + tag set + field, lưu các block có CRC32 và dùng index để định vị block theo time range. Timestamp được delta/scaling rồi chọn RLE, Simple8b hoặc fallback; float dùng Gorilla-style XOR, integer dùng ZigZag/Simple8b/RLE, boolean dùng bit packing và string dùng Snappy. WAL/cache đảm bảo write mới có thể truy vấn trước khi snapshot; compaction biến nhiều file ghi tối ưu thành cấu trúc đọc/nén hiệu quả hơn. Các chi tiết này thuộc InfluxDB OSS 1.x/2.x TSM, còn InfluxDB 3 Core dùng Parquet.
