# Chuỗi thời gian: mẫu đo, nhãn và chính sách lưu giữ trong Redis

Một dịch vụ Java có thể phát ra hàng nghìn điểm đo theo thời gian: độ trễ API, tỷ lệ lỗi, CPU, số học viên đang hoạt động, số giao dịch đã xử lý hoặc nhiệt độ phòng máy. Nếu mỗi điểm đo là một Redis key riêng, ứng dụng phải tự quản lý tên khóa, sắp xếp timestamp, truy vấn khoảng và dọn dữ liệu cũ. **Redis TimeSeries** cung cấp mô hình chuyên biệt để lưu các cặp **timestamp–value**, gắn **labels** cho từng chuỗi và áp dụng **retention** để giới hạn lịch sử.

Bài thuộc chương **Dữ liệu chuyên biệt** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Khác với String counter, Hash, Set, Sorted Set hay Streams, một time series tối ưu cho câu hỏi: “chỉ số này thay đổi thế nào trong khoảng thời gian?”, “các máy chủ thuộc cùng dịch vụ có chỉ số ra sao?” và “cần giữ mẫu đo chi tiết trong bao lâu?”. Mục tiêu là biết tạo chuỗi, ghi và đọc mẫu, truy vấn theo nhãn, kiểm soát dữ liệu trùng timestamp, phân biệt lưu giữ mẫu với TTL cấp key, tổng hợp theo cửa sổ thời gian và vận hành an toàn bằng Redis CLI hoặc Java client.

**Ba khái niệm cốt lõi:** *sample* là điểm đo tại một thời điểm; *label* mô tả chuỗi để lọc/nhóm; *retention* là chính sách giữ lịch sử mẫu theo **timestamp**, không phải lời hứa xóa key sau N giây tính từ lúc tạo.

## 1. Kiểm tra khả năng TimeSeries của Redis

Lệnh `TS.CREATE`, `TS.ADD`, `TS.RANGE`, `TS.MRANGE` không tồn tại trong mọi cài đặt Redis lõi đời cũ. Các lệnh này thuộc **Redis TimeSeries**, được cung cấp qua Redis Stack/module hoặc các bản phân phối Redis hỗ trợ TimeSeries. Việc ứng dụng đã kết nối thành công với Redis bằng `PING` **không chứng minh** server đã hỗ trợ TimeSeries.

Kiểm tra trên **đúng server** mà ứng dụng sẽ dùng:

```redis
PING
INFO server
COMMAND INFO TS.CREATE
COMMAND INFO TS.ADD
COMMAND INFO TS.RANGE
COMMAND INFO TS.MRANGE
```

| Điều cần kiểm tra | Vì sao quan trọng |
| --- | --- |
| `redis_version` trong `INFO server` | Là phiên bản **server**, không phải phiên bản công cụ `redis-cli` |
| `COMMAND INFO TS.ADD` | Xác minh server biết lệnh TimeSeries |
| Module/edition và cấu hình thực tế | Một số môi trường hỗ trợ TimeSeries qua module, bản khác tích hợp sẵn |
| Redis ACL | Quyền ghi sample/đọc nhãn có thể bị giới hạn |
| Client Java | Phiên bản Jedis/Lettuce/Spring Data Redis có thể không cung cấp đầy đủ API `TS.*` |

Nếu server trả `ERR unknown command 'TS.CREATE'`, không thể sửa bằng cách chỉ thêm một thư viện Java; cần một **Redis server có hỗ trợ TimeSeries** hoặc chọn giải pháp lưu trữ khác. Nếu lệnh bị từ chối bởi ACL, cần phối hợp quản trị để cấp quyền tối thiểu, không tùy tiện mở quyền trên Redis production.

Các phần lab cuối bài sử dụng **Redis Stack Server trong Docker**, không publish cổng ra host. Cú pháp lệnh và những tùy chọn mới có thể thay đổi theo phiên bản; trước khi triển khai thực tế hãy kiểm tra tài liệu lệnh dành cho bản server đang chạy.

## 2. Mô hình một chuỗi thời gian và một mẫu đo

Ví dụ, `lab:ts:cpu:node-a` lưu tỷ lệ sử dụng CPU của một node:

```text
Redis key: lab:ts:cpu:node-a

Timestamp (ms)    Value (% CPU)
1000              40
2000              50
3000              60

Labels của toàn series:
  tenant=acme
  metric=cpu
  service=learning
  node=a
```

Một mẫu đo thường có dạng:

\[
(\text{timestamp},\ \text{value})
\]

Trong Redis TimeSeries:

- **Timestamp** là Unix time bằng **mili giây** kể từ 1970-01-01 00:00:00 UTC. Dùng `*` trong `TS.ADD` để Redis lấy thời gian hiện tại của **server**.
- **Value** là giá trị số, thường được xử lý dưới dạng **double**. Trong bài học dùng số nguyên để dễ kiểm tra bằng tay, nhưng kiểu lưu không phải Java `int`.
- **Một series là một Redis key**. Các mẫu đo là dữ liệu nằm bên trong key đó.
- **Labels thuộc về series**, không phải mỗi sample. Nếu node đổi vai trò, cần quyết định tạo series mới hoặc cập nhật metadata, thay vì nghĩ một sample riêng lẻ đã có label khác.
- Các mẫu được truy vấn theo timestamp; việc thêm mẫu đến muộn không đồng nghĩa nó đứng cuối theo thời điểm ứng dụng gửi.

Các timestamp `1000`, `2000`, `3000` trong ví dụ chỉ là **số giả lập để thực hành**, không đại diện thời điểm hiện tại. Chúng vẫn hữu ích vì cơ chế retention của TimeSeries dựa trên **timestamp lớn nhất của các mẫu trong series**, không dựa trực tiếp vào giờ đồng hồ khi ta chạy lab.

### TimeSeries khác những kiểu Redis quen thuộc ra sao?

| Cấu trúc | Đơn vị dữ liệu | Mẫu truy vấn phù hợp |
| --- | --- | --- |
| String + `INCR` | Một số đếm hiện tại | Tổng request đang tăng, không cần lịch sử từng thời điểm |
| Hash | Nhiều field của một đối tượng | Trạng thái hiện tại của một máy chủ |
| Sorted Set | Member duy nhất và score | Xếp hạng, tập sự kiện theo score/ID |
| Stream | Các entry có ID và trường dữ liệu | Nhật ký sự kiện, fan-out và consumer group |
| **TimeSeries** | Nhiều mẫu `(timestamp, value)` trong một chuỗi | Khoảng thời gian, trung bình theo cửa sổ, retention mẫu, truy vấn theo nhãn |

Một TimeSeries không thay thế Streams khi cần event payload nhiều field hoặc workflow xử lý theo consumer group. Ngược lại, Streams cũng không tự có lệnh tính trung bình theo mỗi 60 giây giống TimeSeries.

## 3. TS.CREATE: tạo series với retention, encoding và nhãn

Cú pháp thường dùng:

```text
TS.CREATE key
  [RETENTION retention_milliseconds]
  [ENCODING COMPRESSED | UNCOMPRESSED]
  [CHUNK_SIZE bytes]
  [DUPLICATE_POLICY BLOCK | FIRST | LAST | MIN | MAX | SUM]
  [LABELS label value [label value ...]]
```

Các dòng trên là **mẫu giải thích**; khi nhập trong `redis-cli` tương tác hãy đưa toàn bộ thành một lệnh.

Tạo ba series mẫu:

```redis
TS.CREATE lab:ts:cpu:node-a RETENTION 600000 ENCODING COMPRESSED LABELS tenant acme metric cpu service learning node a
TS.CREATE lab:ts:cpu:node-b RETENTION 600000 ENCODING COMPRESSED LABELS tenant acme metric cpu service learning node b
TS.CREATE lab:ts:cpu:node-c RETENTION 600000 ENCODING COMPRESSED LABELS tenant beta metric cpu service billing node c
```

`TS.CREATE` trả `OK` khi tạo thành công. `RETENTION 600000` biểu diễn **600.000 mili giây = 10 phút** dữ liệu mẫu theo quy tắc của TimeSeries; `COMPRESSED` lưu các chunk dạng nén; `LABELS` xác định các cặp tên–giá trị để truy vấn nhiều series.

| Thuộc tính | Mục đích | Lưu ý |
| --- | --- | --- |
| `RETENTION 600000` | Giữ cửa sổ lịch sử khoảng 10 phút | Không phải `EXPIRE key 600` |
| `RETENTION 0` | Không hết hạn mẫu theo retention | Dữ liệu có thể tăng không giới hạn nếu không có chính sách khác |
| `ENCODING COMPRESSED` | Tận dụng nén mẫu theo chunk | Thường là lựa chọn khởi đầu hợp lý |
| `ENCODING UNCOMPRESSED` | Dùng chunk không nén | Cần benchmark nếu có lý do đặc biệt |
| `CHUNK_SIZE` | Kích thước cấp phát khởi đầu cho chunk | Không tùy tiện đặt rất lớn cho hàng triệu series ít mẫu |
| `DUPLICATE_POLICY` | Cách xử lý mẫu trùng timestamp | Ảnh hưởng việc retry và dữ liệu gửi lặp |
| `LABELS` | Chỉ mục metadata cho series | Phân loại tenant, metric, node, service; không chứa sample |

**Tạo key trùng:** nếu key đã tồn tại, `TS.CREATE` báo lỗi; không tự xóa key để “sửa” khi chưa biết đó có phải dữ liệu thật. Kiểm tra bằng `EXISTS` và `TS.INFO` trước khi quyết định triển khai migration.

**TS.ADD có thể tự tạo series** nếu key chưa tồn tại, nhưng những tùy chọn cấu hình trong lần gọi ấy chỉ có hiệu lực khi tạo series. Trên hệ thống nghiêm túc, nên khởi tạo schema/label/retention trước để tránh việc một request bất kỳ vô tình tạo series thiếu metadata.

## 4. TS.ADD, TS.MADD: ghi một hoặc nhiều mẫu

### 4.1. Ghi mẫu có timestamp tường minh

```redis
TS.ADD lab:ts:cpu:node-a 1000 40
TS.ADD lab:ts:cpu:node-a 2000 50
TS.ADD lab:ts:cpu:node-a 3000 60

TS.ADD lab:ts:cpu:node-b 1000 20
TS.ADD lab:ts:cpu:node-b 2000 30
TS.ADD lab:ts:cpu:node-b 3000 40

TS.ADD lab:ts:cpu:node-c 1000 90
TS.ADD lab:ts:cpu:node-c 2000 95
```

Mỗi lệnh `TS.ADD` trả timestamp mẫu đã ghi. Ba key được cấu hình `RETENTION 600000` nên khoảng dữ liệu giả lập 1000–3000 ms **không bị loại** bởi retention.

### 4.2. Ghi theo đồng hồ của Redis

```redis
TS.CREATE lab:ts:requests:live RETENTION 3600000 LABELS tenant acme metric requests service learning
TS.ADD lab:ts:requests:live * 12
TS.GET lab:ts:requests:live
```

`*` yêu cầu server điền timestamp **thời điểm ghi** bằng mili giây. Đây là cách đơn giản cho số đo tại thời điểm nhận dữ liệu; nhưng nếu sensor thu thập dữ liệu lúc 10:00 rồi gửi lúc 10:05, dùng `*` sẽ ghi **thời gian đến Redis**, không phải **thời gian đo tại nguồn**.

Với telemetry, nên xác định rõ timestamp có nghĩa là *event time*, *measurement time* hay *ingestion time*. Không trộn ba loại trong cùng một series mà không có tài liệu hóa.

### 4.3. TS.MADD: đưa nhiều mẫu vào một lời gọi

```redis
TS.CREATE lab:ts:errors:node-a LABELS tenant acme metric errors node a
TS.CREATE lab:ts:errors:node-b LABELS tenant acme metric errors node b
TS.MADD lab:ts:errors:node-a 1000 1 lab:ts:errors:node-b 1000 2 lab:ts:errors:node-a 2000 3
```

`TS.MADD` nhận một danh sách bộ ba **key timestamp value** và trả các timestamp tương ứng. Nó giảm số round trip so với gửi nhiều `TS.ADD` tuần tự. Nhưng:

- Những key phải đã được khởi tạo theo yêu cầu của lệnh/phiên bản; đừng dùng `TS.MADD` để thay migration metadata.
- Các mẫu có thể bị chặn bởi retention hoặc duplicate policy.
- Trong Redis Cluster, thao tác đa key có giới hạn phân vùng; không mặc định có thể ghi mọi series khác slot trong một `TS.MADD`.
- Bảo đảm mẫu đã gửi không bị tạo lặp khi retry sau timeout bằng cách xác định idempotency theo timestamp và duplicate policy.

## 5. TS.GET, TS.RANGE, TS.REVRANGE: đọc mẫu theo thời gian

### TS.GET lấy mẫu có timestamp lớn nhất

```redis
TS.GET lab:ts:cpu:node-a
TS.GET lab:ts:cpu:node-b
```

Với dữ liệu ở phần 4, `TS.GET ... node-a` trả mẫu **(3000, 60)**, còn node-b trả **(3000, 40)**. Đây là mẫu có **timestamp lớn nhất đang có**, không nhất thiết là gói tin ứng dụng nhận gần nhất nếu dữ liệu đến không theo thứ tự.

### TS.RANGE truy vấn một khoảng

```redis
TS.RANGE lab:ts:cpu:node-a 1000 3000
TS.RANGE lab:ts:cpu:node-a 1500 2500
TS.RANGE lab:ts:cpu:node-a - +
TS.REVRANGE lab:ts:cpu:node-a 1000 3000
```

| Lệnh | Mẫu nhận được |
| --- | --- |
| `TS.RANGE ... 1000 3000` | (1000,40), (2000,50), (3000,60) |
| `TS.RANGE ... 1500 2500` | (2000,50) |
| `TS.RANGE ... - +` | Toàn bộ mẫu hiện còn, theo timestamp tăng |
| `TS.REVRANGE ... 1000 3000` | (3000,60), (2000,50), (1000,40) |

`TS.RANGE` dùng **mốc timestamp tính bằng mili giây**, không phải rank của Sorted Set. Ký hiệu `-` và `+` tương ứng cận thời gian không giới hạn. Hai đầu khoảng được bao gồm với dạng mốc thông thường. `TS.REVRANGE` đảo **thứ tự kết quả**, nhưng đối số vẫn biểu diễn **fromTimestamp** rồi **toTimestamp**.

### Giới hạn dữ liệu trả về

```redis
TS.RANGE lab:ts:cpu:node-a - + COUNT 2
TS.REVRANGE lab:ts:cpu:node-a - + COUNT 2
```

`COUNT 2` giới hạn số mẫu trong response; lệnh thứ nhất trả hai mẫu cũ nhất trong phạm vi, lệnh thứ hai trả hai mẫu mới nhất. Trên series lớn, tránh tải toàn bộ lịch sử về Java chỉ để vẽ một màn hình 100 điểm.

Nếu key chưa tồn tại hoặc không phải time series, phản hồi có thể là lỗi hoặc rỗng tùy lệnh và trạng thái; hãy kiểm tra `EXISTS`, `TYPE`, `TS.INFO` và xử lý lỗi phù hợp, **không tự map mọi lỗi thành một giá trị đo bằng 0**.

## 6. Chính sách RETENTION: lưu giữ mẫu, không phải TTL của key

Đây là phần quan trọng nhất của bài.

**`RETENTION n` đặt một cửa sổ lịch sử n mili giây so với timestamp lớn nhất đã ghi vào chính series đó.** Khi có sample mới làm tăng mốc timestamp lớn nhất, TimeSeries có thể loại các mẫu quá cũ so với mốc mới. Nó **không** có nghĩa là “mỗi mẫu hết hạn đúng n mili giây theo đồng hồ thực kể từ khi nhận” và **không** có nghĩa Redis tự xóa cả key sau n mili giây.

### 6.1. Thí nghiệm có thể dự đoán kết quả bằng tay

```redis
DEL lab:ts:retention:short
TS.CREATE lab:ts:retention:short RETENTION 2000 LABELS tenant lab metric latency
TS.ADD lab:ts:retention:short 1000 10
TS.ADD lab:ts:retention:short 2000 20
TS.ADD lab:ts:retention:short 3000 30
TS.RANGE lab:ts:retention:short - +
TS.ADD lab:ts:retention:short 4500 45
TS.RANGE lab:ts:retention:short - +
TS.INFO lab:ts:retention:short
```

Diễn giải:

| Mốc lớn nhất đã ghi | Retention | Mốc cũ hơn cửa sổ giữ | Các mẫu còn lại dự kiến |
| ---: | ---: | --- | --- |
| 3000 ms | 2000 ms | Các mẫu trước khoảng 1000 ms | 1000, 2000, 3000 |
| 4500 ms | 2000 ms | Các mẫu trước khoảng 2500 ms | 3000, 4500 |

Sau khi thêm mẫu tại 4500, mẫu 1000 và 2000 đã vượt khỏi cửa sổ 2000 ms; `TS.RANGE` dự kiến chỉ còn **(3000,30)** và **(4500,45)**. **Không cần đợi 2 giây đồng hồ thực** mới thấy thay đổi vì đây là thí nghiệm theo timestamp của các mẫu.

Thử gửi một mẫu quá cũ so với mốc mới nhất:

```redis
TS.ADD lab:ts:retention:short 1000 99
```

Lệnh bị từ chối vì timestamp nằm ngoài retention hiện tại so với mẫu mới nhất, thay vì “đặt lại một mẫu đã hết hạn”. Đừng dùng một series retention ngắn để tùy ý backfill dữ liệu cổ mà không thay đổi chính sách.

### 6.2. Không có mẫu mới thì chuyện gì xảy ra?

Giả sử một sensor dừng gửi lúc 10:00. Nếu timestamp lớn nhất không tiến lên, cơ chế retention **không phải đồng hồ hẹn giờ** để xóa mẫu đúng lúc 10:10. Trong các cấu hình TimeSeries thông thường, việc loại mẫu cũ theo retention gắn với sự tiến triển của timestamp khi có những lần ghi mẫu mới.

Vì vậy, một series im lặng có thể giữ các mẫu cuối lâu hơn “10 phút kể từ bây giờ” theo cách diễn giải của người mới học. Để quản lý **sự tồn tại của cả key không còn hoạt động**, cần chính sách khác, ví dụ TTL cấp key, một tác vụ dọn metadata/series hoặc lifecycle quản trị riêng.

### 6.3. `RETENTION 0` có nghĩa gì?

`RETENTION 0` thường có nghĩa **không giới hạn tuổi mẫu theo retention**. Nó không tương đương `EXPIRE key 0` (xóa key) và cũng không đảm bảo bộ nhớ vô hạn. Nếu số mẫu tăng liên tục, RAM và persistence/replication sẽ tăng theo; phải có chính sách lưu giữ hoặc compact/downsample khác.

## 7. So sánh retention, TTL và downsampling

Ba cơ chế quản lý vòng đời có mục đích khác nhau:

| Cơ chế | Lệnh điển hình | Đơn vị | Phạm vi tác động |
| --- | --- | --- | --- |
| **Sample retention** | `TS.CREATE ... RETENTION 600000` | Mili giây **timestamp** | Loại các mẫu quá cũ trong một series khi mốc dữ liệu tiến lên |
| **Key TTL** | `EXPIRE key 600` | Giây đồng hồ Redis | Xóa **toàn bộ key TimeSeries** khi hết hạn |
| **Downsampling/compaction** | `TS.CREATERULE ... AGGREGATION avg 60000` | Bucket mili giây | Tạo **series khác** chứa mẫu đã tổng hợp theo cửa sổ |

### Cùng một series có thể có cả retention và TTL

```redis
TS.CREATE lab:ts:ttl:demo RETENTION 60000 LABELS tenant lab metric requests
TS.ADD lab:ts:ttl:demo 1000 10
EXPIRE lab:ts:ttl:demo 300
TTL lab:ts:ttl:demo
TS.INFO lab:ts:ttl:demo
```

Trong ví dụ:

- `TS.INFO` có `retentionTime = 60000`, tức khoảng cửa sổ lịch sử 60 giây **theo timestamp mẫu**.
- `TTL` khoảng **300 giây**, tức key được dự kiến hết hạn theo thời gian thực.
- Nếu key hết hạn trước khi quy tắc retention loại hết lịch sử, **toàn bộ series cùng labels và các mẫu** biến mất.

### Tránh nhầm TTL với “mỗi mẫu sống 5 phút”

Một ứng dụng gửi mẫu liên tục có thể đặt `EXPIRE key 300` **một lần** lúc tạo rồi vô tình để key mất sau 5 phút dù vẫn đang có dữ liệu mới. Ngược lại, liên tục làm mới TTL sau mỗi lần ghi sẽ giúp series tồn tại nhưng **không thay thế retention mẫu**. Cần lựa chọn chủ đích:

- Series chỉ tồn tại khi thiết bị còn sống: TTL cấp key có thể hữu ích nhưng phải định nghĩa heartbeat và hành vi khi dừng gửi.
- Series cần giữ lịch sử 7 ngày: sử dụng retention theo timestamp và xem xét độ lớn dữ liệu.
- Dữ liệu chi tiết giữ ngắn, dữ liệu tổng hợp giữ dài: tạo series compaction riêng, với retention riêng.

Không áp dụng cùng một chính sách TTL cho mọi metric nếu nhóm dữ liệu có yêu cầu retention/audit khác nhau.

## 8. TS.INFO và TS.ALTER: kiểm tra và sửa cấu hình

`TS.INFO` mô tả metadata và trạng thái series:

```redis
TS.INFO lab:ts:cpu:node-a
TS.INFO lab:ts:retention:short
```

Những field đáng đọc:

| Trường TS.INFO | Mục đích |
| --- | --- |
| `totalSamples` | Số mẫu hiện còn trong series |
| `firstTimestamp`, `lastTimestamp` | Mốc đầu/cuối dữ liệu còn được lưu |
| `retentionTime` | Retention theo **mili giây** |
| `chunkCount`, `chunkSize`, `chunkType` | Thông tin tổ chức chunk, nén và cấp phát |
| `duplicatePolicy` | Chính sách xử lý timestamp trùng |
| `labels` | Danh sách tên–giá trị đã đăng ký |
| `memoryUsage` | Ước tính bộ nhớ mà series đang chiếm |
| `sourceKey`, `rules` (nếu có) | Quan hệ giữa series nguồn và compaction |

`totalSamples` không giống số điểm từng được gửi từ ngày đầu: các mẫu cũ có thể đã bị retention xóa, sửa trùng timestamp hoặc bị xóa theo yêu cầu.

### Thay retention của series đang tồn tại

```redis
TS.ALTER lab:ts:cpu:node-a RETENTION 3600000
TS.INFO lab:ts:cpu:node-a
```

Lệnh này đổi retention sang **3.600.000 ms = 1 giờ**, không thay đổi metadata labels hay duplicate policy nếu không truyền các tùy chọn đó. Tuy nhiên, đổi retention **không khôi phục những mẫu đã bị loại trước đây**, và cũng không nên giả định tất cả mẫu ngoài cửa sổ mới bị xóa ngay tại thời điểm `TS.ALTER`. Kiểm tra hành vi trim khi tiếp tục có dữ liệu mới.

### TS.ALTER LABELS có thể làm mất nhãn cũ

Lưu ý rất quan trọng: **danh sách LABELS được truyền vào `TS.ALTER` thay thế danh sách labels hiện có**, không chỉ tự động thêm một cặp mới.

Giả sử series đang có `tenant=acme`, `metric=cpu`, `service=learning`, `node=a`. Lệnh:

```redis
TS.ALTER lab:ts:cpu:node-a LABELS tenant acme metric cpu service learning node a region south
TS.INFO lab:ts:cpu:node-a
```

giữ bốn nhãn cũ và thêm `region=south` vì đã **liệt kê lại toàn bộ**. Nhưng nếu chỉ gọi:

```text
TS.ALTER lab:ts:cpu:node-a LABELS region south
```

thì các nhãn `tenant`, `metric`, `service`, `node` không có trong danh sách mới có thể **bị loại khỏi index labels**. Dòng trên là cảnh báo, không phải bước nên chạy trong lab nếu đang muốn kiểm tra truy vấn theo tenant. Trước migration labels, hãy đọc `TS.INFO`, tạo danh sách labels đầy đủ và kiểm thử `TS.QUERYINDEX`.

## 9. Labels: metadata cấp series và chỉ mục truy vấn

Một **label** là cặp tên–giá trị như `tenant=acme`, `metric=cpu`, `node=a`, `service=learning`. Các labels được lưu và lập chỉ mục để lọc **những key TimeSeries**, không gắn độc lập cho từng mẫu.

```text
lab:ts:cpu:node-a -> tenant=acme, metric=cpu, service=learning, node=a, region=south
lab:ts:cpu:node-b -> tenant=acme, metric=cpu, service=learning, node=b
lab:ts:cpu:node-c -> tenant=beta, metric=cpu, service=billing, node=c
```

### Đặt tên nhãn theo nghiệp vụ

| Label | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `tenant` | `acme` | Phạm vi khách hàng/dữ liệu |
| `metric` | `cpu`, `requests`, `latency_ms` | Loại chỉ số và đơn vị |
| `service` | `learning`, `billing` | Dịch vụ phát sinh |
| `node` | `a`, `b` | Nguồn đo |
| `env` | `dev`, `prod` | Môi trường |
| `region` | `south` | Vùng triển khai |

Labels nên dùng các giá trị **ổn định, có quy ước**. Tránh tạo một label có giá trị ngẫu nhiên như request UUID cho mỗi series nếu không có lợi ích truy vấn, vì nó làm tăng số chuỗi/metadata và cardinality của chỉ mục.

### TS.QUERYINDEX lọc danh sách series theo labels

```redis
TS.QUERYINDEX tenant=acme
TS.QUERYINDEX tenant=acme metric=cpu
TS.QUERYINDEX service=learning metric=cpu
TS.QUERYINDEX tenant=beta metric=cpu
```

Kết quả kỳ vọng:

- `tenant=acme metric=cpu` chọn **node-a** và **node-b**.
- `tenant=beta metric=cpu` chọn **node-c**.
- Nhiều điều kiện label được kết hợp theo phép **AND**.

Các kết quả danh sách key không nhất thiết được sắp thứ tự; đừng viết code Java dựa vào thứ tự key trả về. Bộ lọc `label=value` khớp chính xác giá trị nhãn chứ không phải tìm substring trong payload của sample.

Các biểu thức nâng cao có thể có `label=(v1,v2)` hoặc `label!=value`, nhưng có ràng buộc cú pháp và cần **ít nhất một điều kiện khẳng định dạng `label=value` hoặc một danh sách giá trị**. Không tự ghép biểu thức filter trực tiếp từ input HTTP không tin cậy hoặc cho phép người dùng truy vấn nhãn của tenant khác.

**Chú ý về ACL:** công cụ liệt kê index labels có thể làm lộ tên key/metadata rộng hơn nội dung giá trị mà ứng dụng được phép đọc. Không coi label là cơ chế phân quyền; cần thực hiện lọc tenant và kiểm soát quyền ở nhiều lớp.

## 10. TS.MGET và TS.MRANGE: xem nhiều series theo labels

### TS.MGET: mẫu gần nhất của các series được chọn

```redis
TS.MGET WITHLABELS FILTER tenant=acme metric=cpu
```

Lệnh chọn **hai series node-a, node-b** theo labels và trả **mẫu mới nhất** của mỗi chuỗi cùng thông tin labels. Với fixture:

| Series | Mẫu gần nhất |
| --- | --- |
| `lab:ts:cpu:node-a` | (3000, 60) |
| `lab:ts:cpu:node-b` | (3000, 40) |

`WITHLABELS` yêu cầu trả labels trong kết quả; nếu không cần metadata, tránh tăng payload không cần thiết. `TS.MGET` không tự gom hai series thành một con số trung bình; nó trả mẫu của **từng series**.

### TS.MRANGE: nhiều series trong cùng khoảng thời gian

```redis
TS.MRANGE 1000 3000 WITHLABELS FILTER tenant=acme metric=cpu
```

Lệnh này trả các mẫu trong khoảng timestamp **1000–3000** của hai series. Khác với `TS.RANGE` (một key), `TS.MRANGE` nhận **mốc thời gian rồi điều kiện FILTER labels**, không nhận trực tiếp một key cố định.

### Gom nhiều node theo một label chung

Vì node-a và node-b có mẫu tại cùng timestamp, có thể nhóm chúng theo `service`:

```redis
TS.MRANGE 1000 3000 FILTER tenant=acme metric=cpu GROUPBY service REDUCE avg
```

Nhóm `service=learning` có ba điểm trung bình:

| Timestamp | node-a | node-b | Trung bình |
| ---: | ---: | ---: | ---: |
| 1000 | 40 | 20 | 30 |
| 2000 | 50 | 30 | 40 |
| 3000 | 60 | 40 | 50 |

`GROUPBY service REDUCE avg` ở đây là **tổng hợp nhiều series theo cùng timestamp**. Nó không có nghĩa tự động tính trung bình **theo thời gian**. Nếu các node báo mẫu lệch timestamp hoặc mỗi node có tần suất khác nhau, hãy cân nhắc **AGGREGATION theo bucket trước**, rồi mới GROUPBY/REDUCE.

**Cảnh báo Redis Cluster:** các lệnh TimeSeries truy vấn nhiều key qua label index có đặc điểm triển khai/giới hạn khác với lệnh một key. Cần kiểm thử trên đúng phiên bản Redis Cluster và sản phẩm Redis đang dùng; không suy rằng một lệnh đa series sẽ có khả năng truy vấn toàn cluster giống lab một node.

## 11. Tổng hợp theo khoảng thời gian: bucket và độ phân giải

Một dashboard thường không cần toàn bộ 60.000 mẫu trong một giờ. Có thể dùng `AGGREGATION` để tính một điểm mỗi **bucket**:

```redis
TS.RANGE lab:ts:cpu:node-a 1000 3000 AGGREGATION avg 2000
TS.RANGE lab:ts:cpu:node-a 1000 3000 AGGREGATION max 2000
```

Với `bucketDuration = 2000 ms` và alignment mặc định từ mốc 0:

```text
Bucket [0,2000):     mẫu timestamp 1000 = 40
Bucket [2000,4000):  mẫu 2000 = 50 và 3000 = 60
```

| Bucket start | AVG | MAX |
| ---: | ---: | ---: |
| 0 | 40 | 40 |
| 2000 | 55 | 60 |

Timestamp của điểm aggregate mặc định là **đầu bucket**, nên giá trị 0 ở bảng trên **không phải timestamp của một mẫu nguồn**. Bucket không nhất thiết bắt đầu đúng tại tham số `fromTimestamp`. Nếu cần căn theo mốc khác, kiểm tra tùy chọn `ALIGN`; nếu cần timestamp đại diện cuối/giữa bucket, một số phiên bản hỗ trợ `BUCKETTIMESTAMP`.

Một số phép tổng hợp:

| Aggregation | Ý nghĩa |
| --- | --- |
| `avg` | Trung bình các mẫu của bucket |
| `sum` | Tổng giá trị của các mẫu |
| `min` / `max` | Giá trị thấp nhất/cao nhất |
| `count` | Số mẫu có trong bucket |
| `first` / `last` | Giá trị mẫu theo timestamp đầu/cuối bucket |
| `range` | Chênh lệch max − min |
| `twa` | Trung bình có trọng số thời gian ở các phiên bản hỗ trợ |

**Không nhầm `sum` với tổng tích lũy kinh doanh.** Nếu metric là CPU %, cộng ba tỷ lệ phần trăm thường không có ý nghĩa báo cáo. Nếu metric là counter tăng liên tục, muốn tính số request trong một khoảng thường phải xét **độ chênh lệch counter, reset, missing sample và rate**; cộng trực tiếp các giá trị counter sẽ cho kết quả sai.

### Khoảng dữ liệu không đều

Nếu node A có mẫu mỗi giây còn node B mỗi phút, trung bình đơn giản trên toàn bộ mẫu có thể ưu tiên node A quá nhiều. Trước khi quyết định `avg`, cần xác định:

1. Độ phân giải báo cáo (1 giây, 1 phút hay 1 giờ).
2. Có dùng `twa` để tính trung bình theo thời gian hay không.
3. Một bucket không có mẫu nên **bị bỏ trống**, để null hay được nội suy.
4. Độ chính xác mong muốn và giới hạn dữ liệu bị retention loại.

Không tự động điền các khoảng thiếu bằng 0 khi 0 mang ý nghĩa “CPU không hoạt động” khác với “sensor mất kết nối”.

## 12. Downsampling: giữ dữ liệu chi tiết ngắn, tổng hợp dài

Với lượng dữ liệu lớn, một chiến lược phổ biến:

```text
Mẫu raw mỗi 1 giây
    ├── RETENTION: vài giờ / vài ngày
    └── Compaction theo cửa sổ 1 phút
              └── RETENTION: vài tuần / vài tháng
```

`TS.CREATERULE` tạo quy tắc **tự động tổng hợp** từ series nguồn sang một series đích đã được tạo trước:

```text
TS.CREATERULE sourceKey destKey AGGREGATION avg bucketDuration
```

### Lab compaction độc lập, không trộn fixture ở phần 4

```redis
TS.CREATE lab:ts:compact:raw RETENTION 7000 LABELS tenant lab metric latency stage raw
TS.CREATE lab:ts:compact:avg RETENTION 20000 LABELS tenant lab metric latency stage avg
TS.CREATERULE lab:ts:compact:raw lab:ts:compact:avg AGGREGATION avg 2000

TS.ADD lab:ts:compact:raw 1000 20
TS.ADD lab:ts:compact:raw 1500 22
TS.ADD lab:ts:compact:raw 2500 24
TS.ADD lab:ts:compact:raw 4000 28

TS.RANGE lab:ts:compact:raw - +
TS.RANGE lab:ts:compact:avg - +
TS.INFO lab:ts:compact:raw
TS.INFO lab:ts:compact:avg
```

Với các bucket 2000 ms:

- Bucket `[0,2000)` có giá trị **20, 22**, trung bình **21**.
- Bucket `[2000,4000)` có **24**, trung bình **24**.
- Mẫu tại timestamp `4000` **bắt đầu bucket tiếp theo** và giúp đóng bucket trước; bucket mới còn mở.

Kết quả compaction dự kiến lúc này chứa các điểm **(0,21)** và **(2000,24)**. Giá trị của bucket mới nhất có thể **chưa xuất hiện** nếu bucket chưa đóng; phiên bản hỗ trợ tùy chọn `LATEST` cho một số lệnh đọc để xem bucket đang còn mở theo quy tắc của chúng.

**Những cảnh báo quan trọng:**

- Phải tạo series đích **trước khi** tạo rule.
- Rule thông thường chỉ tổng hợp **những mẫu thêm vào sau khi rule được tạo**. Không trông chờ nó tự động backfill toàn bộ dữ liệu raw đã có từ trước.
- Không ghi tay vào series đích compaction: các lần tổng hợp tiếp theo có thể ghi đè hoặc làm kết quả không nhất quán.
- Retention của series raw và series aggregate là **hai chính sách riêng**.
- Dữ liệu raw đã bị retention xóa không thể được tái tạo nguyên vẹn chỉ từ series trung bình.

Nếu cần backfill lịch sử khi triển khai rule mới, hãy lập kế hoạch tái tính và nạp dữ liệu có kiểm soát ở hệ thống có thẩm quyền; không giả định chỉ một `TS.CREATERULE` đã hoàn tất migration lịch sử.

## 13. Chính sách xử lý timestamp trùng và dữ liệu đến muộn

Trong telemetry thực tế, retry, trùng gói tin hoặc nhiều collector có thể gửi **hai sample với cùng timestamp**. Một series cần quy tắc rõ ràng:

| Policy | Khi đã có sample cùng timestamp | Ví dụ nhu cầu |
| --- | --- | --- |
| `BLOCK` | Báo lỗi thay vì ghi trùng | Phát hiện sự kiện đo bị gửi lại |
| `FIRST` | Giữ giá trị đầu, bỏ bản ghi sau | Không cho phép nguồn đến sau sửa số đo |
| `LAST` | Ghi đè bằng giá trị mới nhất được gửi | Cho phép correction |
| `MIN` | Giữ giá trị nhỏ hơn | Lưu cực tiểu tại một thời điểm |
| `MAX` | Giữ giá trị lớn hơn | Lưu cực đại tại một thời điểm |
| `SUM` | Cộng vào giá trị đã có | Cộng các đóng góp có chủ đích, **không an toàn với retry mù quáng** |

### Ví dụ minh họa LAST

```redis
TS.CREATE lab:ts:duplicates RETENTION 60000 DUPLICATE_POLICY LAST LABELS tenant lab metric pressure
TS.ADD lab:ts:duplicates 1000 10
TS.ADD lab:ts:duplicates 1000 12
TS.RANGE lab:ts:duplicates - +
TS.INFO lab:ts:duplicates
```

Kết quả còn **một** mẫu tại timestamp 1000, giá trị **12**. Nếu policy là `BLOCK`, lần ghi thứ hai sẽ báo lỗi. Với `TS.ADD`, có thể dùng tùy chọn `ON_DUPLICATE` để ghi đè policy của **riêng một lời gọi**:

```redis
TS.ADD lab:ts:duplicates 1000 9 ON_DUPLICATE MAX
TS.RANGE lab:ts:duplicates - +
```

Vì policy override là `MAX`, giá trị tại 1000 vẫn là **12** thay vì giảm về 9; policy mặc định của series vẫn là `LAST`.

**Không nhầm timestamp trùng với timestamp đến muộn:** một mẫu timestamp 1500 đến sau mẫu 2000 vẫn có timestamp **khác** và có thể được chèn theo thứ tự thời gian nếu còn nằm trong retention. Mẫu quá cũ so với mốc lớn nhất có thể bị từ chối. Một số phiên bản còn có cấu hình `IGNORE` cho mẫu gần như trùng; cần kiểm tra đúng version và các điều kiện của chính sách đó trước khi dùng.

### Idempotency và retry ở Java

- Với một sự kiện đo tuyệt đối, `LAST` có thể phù hợp nhưng correction gửi đến muộn có thể ghi đè số liệu đã xác nhận.
- Với metric cộng dồn, `SUM` trên timestamp trùng có thể **đếm đôi** khi network timeout rồi client retry.
- Nếu sensor có event ID duy nhất ngoài timestamp, Redis TimeSeries một mình không lưu tự động ID đó cho mỗi sample; ứng dụng có thể cần kho dedup và giao dịch/logic tích hợp riêng.
- Đừng chọn duplicate policy chỉ để “cho lệnh chạy thành công”; phải khớp ý nghĩa đo lường.

## 14. Tối ưu memory, labels và số lượng chuỗi

TimeSeries nén các mẫu trong **chunk** và hỗ trợ truy vấn theo labels, nhưng không có nghĩa lưu vô hạn điểm đo là miễn phí.

| Vấn đề | Hệ quả | Hướng kiểm soát |
| --- | --- | --- |
| `RETENTION 0` trên metric tần suất cao | Lịch sử tăng không giới hạn | Chọn retention hợp lý, downsample hoặc archive |
| Tạo series theo mọi request ID | Nhiều key, labels/chunk overhead và cardinality cao | Chỉ tách series theo các chiều cần truy vấn |
| Label thay đổi thường xuyên | Index và metadata khó quản lý | Dùng label ổn định, version/migration rõ ràng |
| `TS.RANGE key - +` trên series lớn | Response rất lớn | Giới hạn khoảng, `COUNT` hoặc AGGREGATION |
| `TS.MRANGE` quét hàng nghìn series | CPU và băng thông tăng | Filter label có chọn lọc, giới hạn báo cáo |
| Có quá nhiều compaction rules | Tăng chi phí ghi mẫu và bộ nhớ | Chọn số mức tổng hợp thực sự cần |
| `CHUNK_SIZE` không phù hợp | Lãng phí bộ nhớ hoặc quá nhiều chunk | Benchmark; giữ mặc định khi chưa có số liệu |
| Nhầm sample retention với key TTL | Mất toàn bộ series hoặc giữ dữ liệu ngoài dự định | Kiểm tra đồng thời `TS.INFO` và `TTL` |

Lệnh chẩn đoán:

```redis
TS.INFO lab:ts:cpu:node-a
TYPE lab:ts:cpu:node-a
MEMORY USAGE lab:ts:cpu:node-a
INFO memory
INFO stats
```

`TYPE` sẽ hiển thị kiểu/module type của key theo Redis/TimeSeries đang dùng, không phải `zset` hay `stream` thông thường. `MEMORY USAGE` chỉ phản ánh một key và có thể không bao gồm toàn bộ chi phí index labels/module, replication buffer và AOF/RDB. Để tối ưu, đo cả p95/p99 của `TS.ADD`/`TS.MRANGE`, tỉ lệ lỗi duplicate, số series, số mẫu, memory và thời gian khôi phục.

### Cardinality cao dễ nguy hiểm

Nếu có `1000` node × `20` loại metric × `10` tenant × `4` môi trường, ta có thể tạo tới **800.000 series**. Một series chỉ có vài mẫu vẫn phải chịu overhead metadata/index/chunk. Vì vậy, không nên tạo các nhãn mới theo mọi giá trị HTTP request, URL động hoặc session ID khi mục tiêu chỉ là dashboard tổng quan.

Chọn cách phân vùng theo **tenant, service, metric và node** dựa trên cách báo cáo thực sự cần; nếu cần ghi event rời rạc của từng request, Streams hoặc hệ thống observability có thể phù hợp hơn.

## 15. Redis Cluster, replication và an toàn dữ liệu

### Một series là một Redis key

Một key TimeSeries trên Redis Cluster được gán vào một hash slot. Nhiều worker Java gửi mẫu vào **cùng một key** vẫn có thể tạo một **hot key** trên cùng một shard; số client lớn không tự chia series đó ra toàn cluster. Có thể tách theo node hoặc service, nhưng truy vấn nhiều series sẽ cần cơ chế tổng hợp/điều phối phù hợp của sản phẩm Redis đang dùng.

Với `TS.MADD` và các lệnh đa series có label index, phải kiểm thử **đúng chế độ Cluster/module/edition** vì hành vi định tuyến nhiều key và truy vấn phân tán có giới hạn riêng. Không suy từ việc `TS.RANGE` một key chạy tốt rằng `TS.MRANGE` trên toàn cluster sẽ hoạt động giống một Redis node đơn.

### Không nhầm dữ liệu monitoring với dữ liệu nghiệp vụ có thẩm quyền

- Redis persistence (RDB/AOF) và replication phụ thuộc cấu hình; TimeSeries không bảo đảm tự có backup đầy đủ.
- Một replica có thể đọc chậm hơn primary sau thời điểm ghi mẫu.
- TTL, eviction, thao tác quản trị hoặc sự cố có thể khiến key/series biến mất.
- Sample retention loại lịch sử **có chủ đích**; không dùng nó thay kho lưu audit yêu cầu dữ liệu bất biến lâu dài.
- Nếu các số liệu phục vụ tính tiền/billing, cần cơ chế ghi sự kiện nguồn, dedup, đối soát và phục hồi riêng.

**Bảo mật labels và tenant:** filter `tenant=acme` là điều kiện chọn dữ liệu, không phải hệ thống ACL theo tenant. Tài khoản Redis có quyền truy vấn nhãn rộng có thể nhìn thấy key/metadata tenant khác. Hạn chế quyền truy cập, xác thực tenant từ ứng dụng và cân nhắc tách hạ tầng khi cần cách ly mạnh.

## 16. Tích hợp Java: quy trình nên thiết kế

Các client như **Jedis**, **Lettuce** hoặc **Spring Data Redis** có thể dùng TimeSeries qua API chuyên dụng hoặc giao diện gửi lệnh theo phiên bản. Vì chữ ký thay đổi, ví dụ dưới đây là **pseudocode**, không phải code có thể biên dịch nguyên xi:

```java
// Pseudocode: tên phương thức tùy bản Jedis/Lettuce/Spring Data Redis.
String key = "edu:v1:ts:{tenant-acme}:cpu:node-a";

// Migration/init idempotent: TS.CREATE chỉ chạy nếu series chưa có.
timeSeries.ensureCreated(
    key,
    retentionMillis = 3_600_000L,
    labels = Map.of(
        "tenant", "acme",
        "metric", "cpu",
        "service", "learning",
        "node", "a"
    )
);

// Thời điểm đo (event time) được ghi theo mili giây UTC.
long measuredAtMillis = sensorMeasurement.timestampMillis();
double cpuPercent = sensorMeasurement.cpuPercent();

timeSeries.add(key, measuredAtMillis, cpuPercent);

var points = timeSeries.range(key, fromMillis, toMillis);
var latest = timeSeries.get(key);
var metadata = timeSeries.info(key);

// Kiểm tra policy, limit và giới hạn tenant trước khi trả API response.
```

**Không chạy nguyên xi mã giả**: Java không hỗ trợ kiểu gán tham số có tên `retentionMillis = ...` trong lời gọi thông thường. Khi triển khai thực, dùng API đúng của client, kiểu timestamp đúng và xử lý output theo cấu trúc trả về. Chú ý:

1. Dùng mili giây UTC, không trộn Unix giây với mili giây (lệch **1000 lần**).
2. Validate giá trị đo, đơn vị, khoảng hợp lệ và timestamp tương lai/quá khứ.
3. Xác định duplicate policy và retry trước khi cho collector gửi dữ liệu thật.
4. Chuẩn hóa labels, không nhận `tenant` tùy ý từ HTTP body khi thiếu xác thực.
5. Đảm bảo migration không gọi `TS.CREATE` một cách mù quáng trên key đã tồn tại.
6. Theo dõi lỗi do retention, timeout, mất kết nối, replication và độ trễ p95/p99.
7. Không tạo hàng triệu key theo mỗi request chỉ để lưu một phép đo duy nhất.

### API báo cáo nên tách ba lớp

```mermaid
flowchart TD
    A["Java telemetry producer"] --> B["Validate timestamp, value, labels"]
    B --> C["TS.ADD / TS.MADD"]
    C --> D["TimeSeries keys + retention"]
    D --> E["TS.RANGE / TS.MRANGE / aggregation"]
    E --> F["Dashboard + alerting"]
    D --> G["Compaction series giữ lâu hơn"]
    G --> F
```

Việc ứng dụng đọc `TS.MRANGE` theo nhãn không tự bảo đảm quyền truy cập. Tầng API cần gắn tenant từ danh tính đã xác thực, giới hạn khoảng thời gian trả về và áp dụng timeout/rate limit cho những truy vấn có chi phí cao.

## 17. Bài lab hoàn chỉnh: tạo, đọc, lọc và retention

Các lệnh dưới đây là **hướng dẫn để người học tự chạy**, không phải thao tác đã được thực thi khi soạn tài liệu. Chỉ thực hành trên Redis chuyên dụng. Với Docker:

```bash
docker pull redis/redis-stack-server:latest
docker run --name redis-ts-lab --rm -d redis/redis-stack-server:latest
docker exec redis-ts-lab redis-cli PING
docker exec -it redis-ts-lab redis-cli
```

Container không publish cổng Redis ra host. Tag `latest` tiện cho lab nhưng có thể thay đổi; khi triển khai hoặc cần chạy lại đúng kết quả nên **pin image tag/digest** đã kiểm thử. Sau lệnh cuối, bạn đang ở `redis-cli` tương tác, nhập các dòng `redis` sau đây. Nếu tên container đã có, xác minh quyền sở hữu trước khi dừng/xóa.

### Bài A — Tạo hai series có nhãn khác nhau

```redis
TS.CREATE lab:ts:exercise:a RETENTION 5000 LABELS tenant lab metric latency node a service learning
TS.CREATE lab:ts:exercise:b RETENTION 5000 LABELS tenant lab metric latency node b service learning
TS.ADD lab:ts:exercise:a 1000 10
TS.ADD lab:ts:exercise:a 2000 20
TS.ADD lab:ts:exercise:a 3000 30
TS.ADD lab:ts:exercise:b 1000 30
TS.ADD lab:ts:exercise:b 2000 40
TS.ADD lab:ts:exercise:b 3000 50
TS.GET lab:ts:exercise:a
TS.RANGE lab:ts:exercise:a - +
```

**Dự kiến:** `TS.GET a` trả (3000,30); `TS.RANGE a` có ba mẫu 10, 20, 30. Cả hai series có cùng labels `tenant=lab, metric=latency, service=learning` nhưng khác `node`.

### Bài B — Truy vấn theo nhãn, tổng hợp hai nguồn

```redis
TS.QUERYINDEX tenant=lab metric=latency
TS.MGET WITHLABELS FILTER tenant=lab metric=latency
TS.MRANGE 1000 3000 FILTER tenant=lab metric=latency GROUPBY service REDUCE avg
```

**Dự kiến:** `QUERYINDEX` chọn hai key exercise a/b; `MGET` trả mẫu (3000,30) của a và (3000,50) của b. `MRANGE ... GROUPBY service REDUCE avg` trả nhóm learning với ba mẫu **(1000,20), (2000,30), (3000,40)**.

### Bài C — Thử thay nhãn đúng cách

```redis
TS.ALTER lab:ts:exercise:a LABELS tenant lab metric latency node a service learning region south
TS.INFO lab:ts:exercise:a
TS.QUERYINDEX tenant=lab metric=latency
```

**Dự kiến:** a có thêm `region=south`; b vẫn giữ nhãn cũ. Vì `TS.ALTER LABELS` thay **cả danh sách**, cần lặp lại các nhãn khác khi chỉ muốn thêm một nhãn. Tránh gọi `TS.ALTER ... LABELS region south` đơn lẻ rồi làm mất nhãn dùng cho các truy vấn chung.

### Bài D — Retention dựa vào timestamp, không chờ đồng hồ

```redis
TS.CREATE lab:ts:exercise:retention RETENTION 1000 LABELS tenant lab metric retention_test
TS.ADD lab:ts:exercise:retention 1000 1
TS.ADD lab:ts:exercise:retention 1500 2
TS.ADD lab:ts:exercise:retention 2500 3
TS.RANGE lab:ts:exercise:retention - +
TS.INFO lab:ts:exercise:retention
```

Tại timestamp mới nhất 2500, mẫu 1000 **quá cũ** so với cửa sổ 1000 ms, nên kết quả dự kiến còn **(1500,2), (2500,3)**. Hãy giải thích vì sao thí nghiệm không cần đợi đúng 1 giây đồng hồ mới có dữ liệu bị loại.

### Bài E — So sánh TTL cấp key với retention của mẫu

```redis
EXPIRE lab:ts:exercise:retention 90
TTL lab:ts:exercise:retention
TS.INFO lab:ts:exercise:retention
```

**Dự kiến:** `TTL` xấp xỉ 90 giây, còn `retentionTime` của `TS.INFO` là **1000 ms**. Hai trường mô tả **hai vòng đời khác nhau**. Nếu toàn key hết hạn, mọi sample và labels mất theo.

### Dọn đúng phạm vi thử nghiệm

```redis
UNLINK lab:ts:cpu:node-a lab:ts:cpu:node-b lab:ts:cpu:node-c lab:ts:requests:live lab:ts:errors:node-a lab:ts:errors:node-b lab:ts:retention:short lab:ts:ttl:demo lab:ts:compact:raw lab:ts:compact:avg lab:ts:duplicates lab:ts:exercise:a lab:ts:exercise:b lab:ts:exercise:retention
```

`UNLINK` chỉ gỡ những **key được chỉ định**; số khóa được gỡ có thể ít hơn số tên liệt kê do chưa chạy mọi ví dụ hoặc key đã hết hạn. Không dùng `FLUSHDB`/`FLUSHALL` trên Redis đang chia sẻ. Rời CLI bằng `exit`, sau đó dừng container lab do chính bạn tạo bằng `docker stop redis-ts-lab` từ terminal host.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `ERR unknown command 'TS.CREATE'` | Server chưa hỗ trợ TimeSeries | `COMMAND INFO TS.CREATE`, bản Redis/Stack đang dùng |
| Timestamp hiển thị sai hàng chục năm | Dùng giây Unix thay cho mili giây | Chuẩn hóa timestamp UTC ×1000 |
| `TS.ADD` báo duplicate sample | Hai lần ghi cùng timestamp với policy `BLOCK` | Xem `TS.INFO duplicatePolicy`, xác định retry |
| `TS.ADD` mẫu cũ báo lỗi retention | Timestamp nằm ngoài cửa sổ so với mốc mới nhất | Xem `lastTimestamp` và `retentionTime` |
| Series không tự “hết hạn” sau 10 phút ngừng ghi | Nhầm retention mẫu với TTL cấp key | Xem `TS.INFO` và `TTL`; xác định vòng đời key |
| TS.QUERYINDEX không tìm được series | Thiếu/sai labels hoặc đã `TS.ALTER LABELS` không đủ danh sách | `TS.INFO`, kiểm tra bộ lọc |
| MGET/MRANGE trả thêm tenant khác | Bộ lọc nhãn không giới hạn tenant | Ràng buộc tenant từ tài khoản xác thực |
| AVG giữa hai node không đúng mong đợi | Timestamp lệch, có bucket trống, đơn vị không đồng nhất | Kiểm tra timestamps, `AGGREGATION` và quy tắc kết hợp |
| Compaction mới tạo không có dữ liệu lịch sử | Rule chỉ xử lý mẫu đến **sau khi tạo rule** | Lập kế hoạch backfill và thời điểm deploy |
| Bucket compaction mới nhất chưa hiện ra | Chưa đóng bucket bằng mẫu của bucket tiếp theo | Kiểm tra `TS.INFO`/`LATEST` theo phiên bản |
| Dữ liệu mất sau `EXPIRE` | TTL xóa toàn bộ series | Không áp TTL nếu series cần tồn tại liên tục |
| Memory tăng dù retention đã đặt | Timestamp không tiến, nhiều series/labels, nhiều rules hoặc dữ liệu mới quá dày | `TS.INFO`, `MEMORY USAGE`, `INFO memory` |
| `WRONGTYPE`/`TSDB` error | Key không phải TimeSeries hoặc cấu hình/cú pháp sai | `TYPE key`, `TS.INFO key`, tài liệu theo server version |

## 19. Câu hỏi tự kiểm tra

1. Một sample TimeSeries gồm những phần gì? Timestamp tính bằng **giây** hay **mili giây**?
2. Vì sao `TS.CREATE ... LABELS tenant acme metric cpu` gắn nhãn cho **series** chứ không phải từng mẫu?
3. `TS.GET` lấy mẫu mới nhất theo thời điểm nhận ở Java hay theo **timestamp lớn nhất**?
4. `RETENTION 600000` và `EXPIRE key 600` khác nhau thế nào dù cùng gợi ý khoảng 10 phút?
5. Nếu không có mẫu mới, retention có bắt buộc xóa sample theo đồng hồ thực sau đúng 10 phút không? Vì sao?
6. Trên series với retention 2000 ms, sau khi thêm mẫu tại timestamp 4500, những mẫu timestamp 1000, 2000, 3000 có còn không?
7. `TS.ALTER key LABELS region south` có giữ các labels khác của key không? Làm sao thêm nhãn mà không xóa nhãn cũ?
8. `TS.QUERYINDEX tenant=acme metric=cpu` và `TS.MRANGE ... FILTER tenant=acme metric=cpu` trả loại dữ liệu gì khác nhau?
9. Vì sao `TS.MRANGE ... GROUPBY service REDUCE avg` không đương nhiên giống `TS.RANGE ... AGGREGATION avg 60000`?
10. Khi hai sample cùng timestamp được gửi do retry, `LAST`, `BLOCK` và `SUM` tạo những rủi ro nào khác nhau?
11. Vì sao tạo compaction rule mới không tự bảo đảm có đủ dữ liệu lịch sử đã ghi trước lúc tạo rule?
12. Hệ thống có 1000 node, 20 metric và 10 tenant. Bạn sẽ cân nhắc số lượng series, labels, retention và memory ra sao?
13. Nếu số liệu là counter request tăng liên tục, tại sao `AGGREGATION sum` trên các mức counter không nhất thiết là tổng request trong khoảng?
14. Khi số đo thuộc tenant nhạy cảm, tại sao label `tenant=acme` không được xem là một chính sách phân quyền đầy đủ?

**Ghi nhớ:** Redis TimeSeries lưu những mẫu **(timestamp mili giây, giá trị số)** trong một key, gắn **labels ở cấp series** để truy vấn nhiều chuỗi, và dùng **RETENTION** để giữ lịch sử theo timestamp mẫu mới nhất. `TS.CREATE` khai báo cấu hình; `TS.ADD`/`TS.MADD` ghi mẫu; `TS.GET`/`TS.RANGE` đọc một chuỗi; `TS.QUERYINDEX`/`TS.MGET`/`TS.MRANGE` chọn nhiều chuỗi theo nhãn; `TS.INFO`/`TS.ALTER` quan sát và thay cấu hình; `TS.CREATERULE` tạo compaction. **Retention mẫu, TTL của cả key và downsampling là ba cơ chế khác nhau**. Khi vận hành với Java và Redis Cluster, luôn kiểm tra capability, thời gian/đơn vị, timestamp trùng, nhãn, memory, retention và nguồn dữ liệu đáng tin trước khi tin vào báo cáo.

### Tài liệu chính thức để tra cứu

- [TS.CREATE — retention, labels, encoding và duplicate policy](https://redis.io/docs/latest/commands/ts.create/).
- [TS.ADD — timestamp, ON_DUPLICATE và cập nhật mẫu](https://redis.io/docs/latest/commands/ts.add/).
- [TS.RANGE — truy vấn khoảng và aggregation](https://redis.io/docs/latest/commands/ts.range/).
- [TS.QUERYINDEX — lọc key theo labels](https://redis.io/docs/latest/commands/ts.queryindex/).
- [TS.MRANGE — truy vấn nhiều chuỗi, GROUPBY/REDUCE](https://redis.io/docs/latest/commands/ts.mrange/).
- [TS.ALTER — lưu ý thay thế toàn bộ LABELS](https://redis.io/docs/latest/commands/ts.alter/).
- [TS.CREATERULE — tạo compaction](https://redis.io/docs/latest/commands/ts.createrule/).
