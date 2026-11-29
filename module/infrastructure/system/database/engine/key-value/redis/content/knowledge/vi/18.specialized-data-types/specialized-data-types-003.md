# TS.ADD, TS.RANGE và truy vấn theo khoảng trong Redis TimeSeries

> **Chương:** Dữ liệu chuyên biệt  
> **Phạm vi:** RedisTimeSeries, cách lưu điểm đo theo thời gian bằng `TS.ADD`, đọc theo khoảng với `TS.RANGE`, lọc dữ liệu, aggregation, retention, chính sách timestamp trùng, truy vấn nhiều chuỗi, compaction, Redis Cluster và Java Jedis.  
> **Bối cảnh module:** `DATABASE_ENGINE_KEY_VALUE_REDIS` — Redis là hệ thống khóa–giá trị hỗ trợ nhiều cấu trúc như String, Hash, Set, Sorted Set và Streams. TimeSeries mở rộng khả năng lưu chuỗi đo theo thời gian, đặc biệt hữu ích khi thiết kế hệ thống giám sát, IoT và phân tích chỉ số vận hành.

Một máy chủ gửi nhiệt độ cứ 10 giây, một dịch vụ Java gửi độ trễ xử lý sau mỗi phút, hoặc một hệ thống điện ghi công suất theo từng thời điểm. Khi cần truy vấn “từ 08:00 tới 09:00 nhiệt độ biến động ra sao?”, yêu cầu không còn là đọc một giá trị theo key. Ứng dụng cần **một chuỗi các mẫu có timestamp**, lựa chọn khoảng thời gian và đôi khi tổng hợp theo phút hoặc giờ.

RedisTimeSeries cung cấp kiểu dữ liệu chuyên dụng cho nhiệm vụ này. Một series lưu các mẫu dạng **`(timestamp, value)`**, trong đó timestamp tính bằng **mili giây từ Unix epoch**, value thường được biểu diễn bằng số thực. Lệnh `TS.ADD` thêm mẫu, `TS.RANGE` truy vấn mẫu trong khoảng, còn các lệnh khác hỗ trợ đọc giá trị gần nhất, lọc theo labels, tổng hợp và lưu chuỗi đã rút gọn.

Ví dụ:

```text
Key: metrics:server17:cpu

Timestamp (ms)       Value (%)
1000                 20.0
1500                 24.0
2000                 30.0
2500                 32.0
3000                 28.0

TS.RANGE key 1500 2500
→ [(1500,24), (2000,30), (2500,32)]
```

**Điểm quan trọng:** `TS.ADD` không phải một event log tổng quát như Streams; `TS.RANGE` không phải SQL với mọi toán tử có thể tưởng tượng; và retention của TimeSeries khác TTL thông thường trên Redis key. Bài học sẽ làm rõ các cam kết và giới hạn đó.

## 1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

- Kiểm tra Redis endpoint có hỗ trợ `TS.ADD`, `TS.RANGE` và các lệnh RedisTimeSeries cần thiết hay không.
- Giải thích mô hình series, timestamp theo mili giây, đơn vị đo, labels và cách đặt key.
- Sử dụng `TS.CREATE`/`TS.ADD` để xây chuỗi dữ liệu theo thời gian.
- Đọc bằng `TS.RANGE` với `fromTimestamp`, `toTimestamp`, ký hiệu `-`/`+` và `COUNT`.
- Dùng `FILTER_BY_TS` và `FILTER_BY_VALUE` để thu hẹp mẫu.
- Tính `avg`, `sum`, `min`, `max`, `count` theo bucket, hiểu `ALIGN` và các bucket rỗng.
- Chọn retention, xử lý duplicate timestamp và mẫu đến không theo thứ tự.
- Phân biệt `TS.RANGE`, `TS.REVRANGE`, `TS.GET`, `TS.MRANGE` và compaction rule.
- Viết Java Jedis để ghi và đọc một khoảng, xử lý lỗi và lập chỉ số vận hành.
- Phân tích chi phí bộ nhớ, Redis Cluster, quyền truy cập và khả năng mất dữ liệu.

## 2. Redis TimeSeries có sẵn trên mọi Redis không?

Không nên suy ra “kết nối Redis thành công” đồng nghĩa các lệnh `TS.*` được hỗ trợ. Các hệ thống trước Redis 8 có thể cần thành phần **RedisTimeSeries** được phân phối qua Redis Stack, module hoặc sản phẩm được cấp quyền tương ứng. Redis Open Source 8 đã tích hợp khả năng TimeSeries, nhưng endpoint managed service, binary và user ACL thực tế vẫn phải được kiểm tra.

Trên môi trường được phép:

```redis
PING
INFO server
COMMAND INFO TS.ADD TS.RANGE TS.CREATE TS.MRANGE
```

Một `PING` trả `PONG` chỉ xác nhận kết nối, không chứng minh TimeSeries sẵn sàng. `COMMAND INFO` có thể giúp xác minh sự hiện diện của lệnh; user ứng dụng vẫn có thể bị từ chối bởi ACL. Tại một số Redis cũ, `MODULE LIST` giúp xác định module được nạp; nhưng **không dùng MODULE LIST là tiêu chí duy nhất** để kết luận tính năng tích hợp ở Redis 8 có hay không.

### 2.1. Smoke test trên namespace học tập

Nếu có RedisTimeSeries và được phép ghi:

```redis
TS.CREATE lab:ts:003:smoke
TS.ADD lab:ts:003:smoke 1000 10
TS.RANGE lab:ts:003:smoke - +
TS.INFO lab:ts:003:smoke
```

Kết quả mong đợi:

- `TS.CREATE` trả thành công khi key chưa tồn tại.
- `TS.ADD` trả timestamp `1000`.
- `TS.RANGE` trả mẫu `(1000, 10)`.
- `TS.INFO` cung cấp cấu hình và metadata của series.

Không tạo một Redis key có cùng tên dưới kiểu String/Hash rồi gọi `TS.ADD`, vì lệnh sẽ gặp lỗi kiểu dữ liệu. Nếu lệnh báo `unknown command` hoặc `NOPERM`, dừng bài thử tương ứng và xác minh phiên bản, edition, ACL trước khi sửa code Java.

## 3. TimeSeries so với String, Hash, Sorted Set và Streams

| Cấu trúc | Mô hình | Ưu điểm | Giới hạn khi lưu số liệu thời gian |
| --- | --- | --- | --- |
| String | Một giá trị trên một key | Đọc nhanh giá trị mới nhất, TTL đơn giản | Không lưu lịch sử điểm đo theo khoảng nếu không tự thiết kế |
| Hash | Nhiều field → value | Phù hợp snapshot nhiều metric | Không phải index thời gian chuyên dụng |
| Sorted Set | Member + score | Có thể dùng timestamp làm score, range theo score | Phải tự xử lý payload, timestamp trùng, nén, aggregation |
| Streams | Entry ID + field–value | Event log, consumer group, ACK, replay | Không mặc định tối ưu cho mẫu số theo thời gian và downsampling |
| TimeSeries | Mẫu timestamp → numeric value | Range, retention mẫu, compaction, labels | Không thay thế transaction nghiệp vụ hoặc event log đầy đủ |

Một TimeSeries phù hợp với **một phép đo định lượng nhất quán theo thời gian**. Với temperature, CPU, độ ẩm, số request mỗi phút hoặc điểm đo IoT, lệnh `TS.ADD` và `TS.RANGE` thường biểu đạt yêu cầu rõ hơn một tập hợp key tự xây.

Nếu cần phân phối sự kiện đơn hàng tới nhiều worker, có retry/ACK/consumer group, **Streams** phù hợp hơn. Nếu cần lưu giao dịch tiền chính xác từng đơn vị và bảo toàn quan hệ với nhiều bảng, hãy cân nhắc database có transaction thay vì dùng số thực TimeSeries làm sổ cái.

### 3.1. Một mẫu có ý nghĩa gì?

```text
Series: sensors:room17:temperature_c
  (time_ms=1700000000000, value=25.2)
  (time_ms=1700000060000, value=25.5)
  (time_ms=1700000120000, value=25.1)
```

Ứng dụng cần định nghĩa:

- Timestamp là **thời điểm đo tại thiết bị** hay thời điểm server **nhận mẫu**?
- Value là °C, °F, %, millisecond hay số lượng?
- Một timestamp có thể có nhiều lần gửi lại không? Nếu trùng, giá trị nào thắng?
- Phép đo thiếu mẫu có được coi là 0 hay chưa biết?
- Trong bao lâu cần giữ raw samples? Có cần lưu aggregate lâu hơn?
- Khi thiết bị mất kết nối và gửi dữ liệu cũ, chính sách nhận mẫu ra sao?

Chính sách trả lời các câu hỏi này quan trọng không kém việc thuộc lệnh.

## 4. Timestamp: mili giây, múi giờ và nguồn thời gian

Cú pháp `TS.ADD` sử dụng **Unix timestamp tính bằng mili giây**, không phải giây và cũng không phải chuỗi ISO-8601.

```text
Unix epoch:    1970-01-01T00:00:00Z
Milliseconds:  1700000000000
Seconds:       1700000000
```

Nếu Java nhận `Instant`, có thể chuyển:

```java
import java.time.Instant;

long timestampMs = Instant.parse("2023-11-14T22:13:20Z").toEpochMilli();
```

Không nhân 1000 hai lần, không truyền `System.nanoTime()` vì đó không phải Unix epoch, và không lưu thời điểm hiển thị đã điều chỉnh +07:00 vào trường timestamp mà không hiểu cách chuyển UTC.

### 4.1. Hai cách lấy timestamp

```redis
TS.ADD lab:ts:003:explicit 1700000000000 25.5
TS.ADD lab:ts:003:server-time * 25.5
```

- Timestamp tường minh: theo thời điểm do producer cung cấp, phù hợp dữ liệu cảm biến có event time.
- `*`: Redis gán thời gian từ đồng hồ server khi thực thi lệnh, phù hợp một số metric cần ingestion time.

Kết quả lệnh là **timestamp của mẫu được thêm/cập nhật** theo semantics và policy, không nhất thiết là đồng hồ máy client. Nếu cần kiểm soát event out-of-order, thường phải dùng timestamp/sequence từ nguồn đã xác minh.

### 4.2. Cùng timestamp nhưng nhiều lần gửi

Một series chứa **tối đa một giá trị cho cùng timestamp** theo cấu trúc logic. Nếu producer gửi lại cùng timestamp, kết quả phụ thuộc **duplicate policy**, không phải tự động tạo hai mẫu độc lập như Stream. Có thể chặn, giữ giá trị đầu, ghi đè giá trị cuối hoặc áp phép tổng hợp theo policy.

Nếu thực tế có nhiều phép đo khác nhau ở cùng mili giây, cân nhắc:
- Tách series theo sensor hoặc loại phép đo.
- Chọn độ phân giải/timestamp theo đặc tính nguồn.
- Dùng event log nếu phải lưu **mọi sự kiện kể cả trùng thời điểm**.
- Xác định rõ cách các phép đo hợp nhất nếu chọn policy `SUM`, `MIN`, `MAX`.

## 5. TS.CREATE: khai báo series, retention và labels

Cú pháp cơ bản:

```redis
TS.CREATE key
  [RETENTION retentionPeriod]
  [ENCODING COMPRESSED|UNCOMPRESSED]
  [CHUNK_SIZE size]
  [DUPLICATE_POLICY policy]
  [LABELS label value ...]
```

Viết một dòng trong `redis-cli`:

```redis
TS.CREATE lab:ts:003:room17:temp RETENTION 86400000 DUPLICATE_POLICY BLOCK LABELS site lab room 17 metric temperature unit celsius
```

Trong đó:

- `RETENTION 86400000`: cửa sổ dữ liệu raw theo thời gian **24 giờ tính bằng mili giây**, theo timestamp lớn nhất của series và cơ chế retention của TimeSeries.
- `DUPLICATE_POLICY BLOCK`: không chấp nhận một phép ghi trùng timestamp đã tồn tại.
- `LABELS ...`: metadata cho phép lựa chọn series trong truy vấn nhiều series.
- `ENCODING COMPRESSED`: dữ liệu có thể được nén theo cơ chế của TimeSeries; không đồng nghĩa dữ liệu nghiệp vụ tự nén hoặc mã hóa bảo mật.

**Không hiểu RETENTION là TTL của Redis key.** Nó quản lý lịch sử mẫu theo timestamp trong series. TTL của key, nếu được đặt bằng `EXPIRE`, có thể xóa luôn series cùng tất cả mẫu và cấu hình của nó.

### 5.1. Vì sao tạo series trước thay vì để TS.ADD tự tạo?

`TS.ADD` có thể tự tạo series khi key chưa tồn tại, nhưng `TS.CREATE` hữu ích khi cần đảm bảo ngay từ đầu:

- Cửa sổ retention chính xác.
- Chính sách timestamp trùng.
- Metadata labels.
- Kích thước chunk/encoding theo workload.
- Phạm vi quyền sở hữu và quy ước tên key.

Đối với production, nên có bước provisioning/schema migration cho series quan trọng thay vì để client đầu tiên tự tạo bằng cấu hình mặc định không kiểm soát.

### 5.2. TS.ALTER không phải lệnh thêm mẫu

`TS.ALTER` chỉnh cấu hình series đã tồn tại (ví dụ retention, labels, duplicate policy). Trong khi đó `TS.ADD` thêm mẫu. Một option `RETENTION`/`LABELS` đi kèm `TS.ADD` **chỉ có tác dụng khi lệnh đang tạo series mới**; khi series đã tồn tại, nó không thay thế cấu hình được đặt trước. Muốn thay đổi retention hoặc labels của series hiện hữu, dùng `TS.ALTER` đúng phạm vi.

## 6. TS.ADD: thêm mẫu vào series

Cú pháp trọng tâm:

```redis
TS.ADD key timestamp value
  [RETENTION retentionPeriod]
  [ENCODING COMPRESSED|UNCOMPRESSED]
  [CHUNK_SIZE size]
  [DUPLICATE_POLICY policy]
  [ON_DUPLICATE policy]
  [LABELS label value ...]
```

Các tùy chọn phụ thuộc phiên bản còn có `IGNORE` và một số khác; cần xem tài liệu endpoint thực tế. Ba đối số bắt buộc là:

| Đối số | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `key` | Tên TimeSeries key | `lab:ts:003:cpu` |
| `timestamp` | Unix milliseconds hoặc `*` | `1000` |
| `value` | Số thực đại diện mẫu | `23.5` |

Ví dụ có kết quả xác định khi chạy trên key mới:

```redis
TS.CREATE lab:ts:003:cpu
TS.ADD lab:ts:003:cpu 1000 20
TS.ADD lab:ts:003:cpu 1500 24
TS.ADD lab:ts:003:cpu 2000 30
TS.ADD lab:ts:003:cpu 2500 32
TS.ADD lab:ts:003:cpu 3000 28
TS.ADD lab:ts:003:cpu 3500 26
```

Các lần `TS.ADD` trả lần lượt timestamp `1000`, `1500`, `2000`, `2500`, `3000`, `3500`. Tập mẫu:

```text
t(ms)   v
1000    20
1500    24
2000    30
2500    32
3000    28
3500    26
```

Điều quan trọng: Redis cho phép nhiều mẫu ở những timestamp khác nhau, nhưng một series chỉ có một giá trị logic tại **mỗi timestamp**. `TS.ADD` không tự đếm số lần gọi hay lưu tất cả lần retry như message queue.

### 6.1. Tự tạo series trong một lệnh

```redis
TS.ADD lab:ts:003:new 1000 25.5 RETENTION 60000 LABELS metric temperature room 18
TS.INFO lab:ts:003:new
```

Nếu `lab:ts:003:new` chưa tồn tại, Redis tạo series rồi thêm mẫu với option đã cho. Nếu series **đã tồn tại**, các option chỉ dành cho lúc tạo như `RETENTION` và `LABELS` không có tác dụng cập nhật cấu hình cũ. Vì vậy không dùng mẫu này như cách “đặt lại retention sau mỗi lần ghi”.

### 6.2. Ghi dữ liệu đến trễ và thứ tự timestamp

TimeSeries cho phép ghi mẫu có timestamp không tăng liên tục trong một số điều kiện. Ví dụ nếu series đang giữ mẫu ở `1000` và `2000`, một mẫu `1500` có thể được chèn vào đúng vị trí thời gian nếu không vi phạm retention hoặc quy tắc khác.

```redis
TS.CREATE lab:ts:003:late
TS.ADD lab:ts:003:late 1000 10
TS.ADD lab:ts:003:late 3000 30
TS.ADD lab:ts:003:late 2000 20
TS.RANGE lab:ts:003:late - +
```

`TS.RANGE` hiển thị theo thứ tự timestamp `1000, 2000, 3000`, **không** theo thứ tự lệnh tới Redis. Nếu nghiệp vụ cần biết mẫu nào **được gửi đến Redis trước**, TimeSeries đơn thuần không giữ một event log đầy đủ về thứ tự ingest.

## 7. TS.RANGE: truy vấn khoảng thời gian

Cú pháp cốt lõi:

```redis
TS.RANGE key fromTimestamp toTimestamp
  [LATEST]
  [FILTER_BY_TS timestamp ...]
  [FILTER_BY_VALUE min max]
  [COUNT count]
  [[ALIGN align] AGGREGATION aggregator bucketDuration [BUCKETTIMESTAMP mode] [EMPTY]]
```

Trong đó:

- `fromTimestamp` và `toTimestamp` là Unix milliseconds.
- `-` làm mốc đầu tiên có trong series; `+` làm mốc cuối cùng.
- Khoảng truy vấn **bao gồm cả hai đầu**: `[fromTimestamp, toTimestamp]`.
- Mặc định sắp kết quả theo **timestamp tăng dần**.
- Không cần cung cấp một timestamp có mẫu đúng tại ranh giới; Redis trả các mẫu nằm trong khoảng.

Ví dụ với key `lab:ts:003:cpu` đã có ở mục 6:

```redis
TS.RANGE lab:ts:003:cpu 1500 3000
```

Kỳ vọng:

```text
[(1500,24), (2000,30), (2500,32), (3000,28)]
```

Thử toàn bộ:

```redis
TS.RANGE lab:ts:003:cpu - +
```

Kỳ vọng sáu mẫu có timestamp 1000 tới 3500 theo thứ tự tăng. Các mẫu không nằm trong khoảng sẽ không được trả về.

### 7.1. Dấu `-` và `+` không phải dấu âm/dương cho thời gian thực

Trong cú pháp `TS.RANGE`, `-` và `+` là ký hiệu đặc biệt cho cận bắt đầu/kết thúc trong series. Không truyền chuỗi `"+"` như một timestamp để tính cộng/trừ trong Java.

### 7.2. Không có dữ liệu không giống key sai kiểu

Nếu series tồn tại nhưng vùng truy vấn không có mẫu, kết quả có thể là danh sách rỗng. Nhưng gọi `TS.RANGE` lên một key không tồn tại, hoặc lên key String/Hash thông thường, có thể trả **lỗi**. Client cần phân biệt:

1. Kết quả hợp lệ nhưng không có mẫu trong khoảng.
2. Key TimeSeries không tồn tại.
3. Sai kiểu key hoặc thiếu lệnh/ACL.
4. Timeout, mất kết nối hoặc lỗi server.

Không tự ghi số `0` vào biểu đồ chỉ vì Redis không trả sample. **Không có mẫu** thường mang ý nghĩa “chưa biết/thiếu dữ liệu”, khác với “giá trị đo bằng 0”.

### 7.3. Khi cần đọc giá trị mới nhất

`TS.GET key` đọc mẫu có timestamp lớn nhất đã lưu trong series, còn `TS.RANGE key - +` có thể trả toàn bộ lịch sử. Đừng dùng full-range cho một endpoint chỉ cần nhiệt độ gần nhất:

```redis
TS.GET lab:ts:003:cpu
```

Nếu ứng dụng cần *mẫu mới nhất vừa được đo trong 30 giây*, phải kiểm tra timestamp trả về so với đồng hồ tin cậy; “mới nhất trong Redis” không nhất thiết là “còn mới theo SLO”.

## 8. TS.REVRANGE và COUNT: chọn vài mẫu gần nhất

`TS.REVRANGE` truy vấn theo timestamp **giảm dần**:

```redis
TS.REVRANGE lab:ts:003:cpu - + COUNT 2
```

Kỳ vọng:

```text
[(3500,26), (3000,28)]
```

Trong khi:

```redis
TS.RANGE lab:ts:003:cpu - + COUNT 2
```

Kỳ vọng:

```text
[(1000,20), (1500,24)]
```

`COUNT 2` giới hạn **số mẫu được báo cáo** trong câu không có aggregation. Do đó thứ tự `RANGE`/`REVRANGE` quyết định mẫu đầu hay cuối được ưu tiên.

**Không nhầm `COUNT` là giới hạn tuyệt đối chi phí của mọi truy vấn**. Trong aggregation, `COUNT` giới hạn **số bucket được trả**; server vẫn cần đọc những dữ liệu cần thiết để tính các bucket theo phạm vi. Khi cần phân trang sâu hoặc trả hàng triệu mẫu, phải thiết kế cursor thời gian, giới hạn cửa sổ và số dòng API thay vì `TS.RANGE - +` vô hạn.

### 8.1. Phân trang theo timestamp

Một cách lặp đọc lịch sử:

1. Gọi `TS.RANGE key start end COUNT batchSize`.
2. Lấy timestamp của mẫu cuối vừa nhận.
3. Ở lượt tiếp theo dùng `start = lastTimestamp + 1` để không lặp mẫu đã trả.
4. Dừng khi hết khoảng hoặc không còn mẫu.

Cách này hợp lý nếu dữ liệu timestamp được quản lý bằng số nguyên mili giây và mỗi timestamp có tối đa một mẫu. **Đây không phải snapshot**: nếu writer chèn một mẫu cũ sau khi bạn đã vượt qua mốc đó, vòng phân trang có thể bỏ sót nó. Với hệ thống yêu cầu snapshot ổn định, cần chiến lược checkpoint/reconciliation hoặc lưu dữ liệu ở hệ thống có transaction phù hợp.

## 9. FILTER_BY_TS và FILTER_BY_VALUE

Hai option giúp thu hẹp dữ liệu **trong khoảng thời gian đã chọn**.

### 9.1. Chỉ lấy những timestamp cụ thể

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 FILTER_BY_TS 1500 2500 3500
```

Kỳ vọng:

```text
[(1500,24), (2500,32), (3500,26)]
```

`FILTER_BY_TS` là phép lọc **bằng chính xác timestamp**, không phải “lọc theo bước thời gian 500 ms”. Các timestamp phải có sample và nằm trong `[fromTimestamp, toTimestamp]`.

Không dùng danh sách timestamp dài vô hạn; nếu chỉ cần lấy đều mỗi phút, aggregation theo bucket thường hợp lý hơn.

### 9.2. Chỉ lấy mẫu có giá trị trong một khoảng

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 FILTER_BY_VALUE 25 32
```

Kỳ vọng:

```text
[(2000,30), (2500,32), (3000,28), (3500,26)]
```

Filter này giữ các mẫu thỏa điều kiện giá trị trong khoảng yêu cầu. Nó không tạo chỉ mục tìm kiếm số thực trên toàn bộ series một cách tổng quát; Redis vẫn xử lý phạm vi thời gian và lọc những mẫu tương ứng.

### 9.3. Lọc trước khi aggregation

Khi kết hợp `FILTER_BY_VALUE` hoặc `FILTER_BY_TS` với `AGGREGATION`, tài liệu Redis mô tả **lọc mẫu trước, sau đó mới tổng hợp**. Vì vậy:

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 FILTER_BY_VALUE 25 32 AGGREGATION avg 1000
```

không phải “tính trung bình mọi mẫu theo bucket rồi chỉ giữ bucket có average 25..32”. Đây là “loại mẫu ngoài 25..32 trước, rồi tính average các mẫu còn lại trong bucket”. Hai cách cho kết quả có thể khác hẳn.

## 10. Aggregation: biến nhiều mẫu thành điểm theo bucket

Một biểu đồ dashboard thường cần mỗi phút một giá trị, không cần 600 mẫu thô/giây. `TS.RANGE` hỗ trợ aggregation trực tiếp:

```redis
TS.RANGE key from to AGGREGATION avg bucketDuration
```

`bucketDuration` tính bằng **mili giây**:

| Bucket duration | Ý nghĩa |
| --- | --- |
| `1000` | 1 giây |
| `60000` | 1 phút |
| `300000` | 5 phút |
| `3600000` | 1 giờ |
| `86400000` | 24 giờ |

Các aggregator phổ biến:

| Aggregator | Mục đích | Ví dụ nghiệp vụ |
| --- | --- | --- |
| `avg` | Trung bình các mẫu trong bucket | Nhiệt độ trung bình |
| `sum` | Tổng mẫu trong bucket | Tổng lượng request mỗi sampling interval (nếu dữ liệu đầu vào có nghĩa cộng được) |
| `min` | Giá trị nhỏ nhất | Điện áp thấp nhất |
| `max` | Giá trị lớn nhất | Peak CPU |
| `count` | Số mẫu hợp lệ | Mức độ đầy đủ thu thập |
| `first` | Mẫu có timestamp nhỏ nhất | Giá trị đầu kỳ |
| `last` | Mẫu có timestamp lớn nhất | Giá trị cuối kỳ |
| `range` | `max - min` | Biên độ dao động |
| `std.p`, `std.s` | Độ lệch chuẩn | Độ phân tán |
| `twa` | Trung bình có trọng số thời gian | Metric lấy mẫu không đều, nếu phiên bản hỗ trợ |

Các phiên bản Redis mới có thể bổ sung aggregator và cách xử lý NaN; cần kiểm tra tài liệu của endpoint đang chạy.

### 10.1. Ví dụ tổng hợp một giây

Với mẫu:

```text
1000 → 20
1500 → 24
2000 → 30
2500 → 32
3000 → 28
3500 → 26
```

Gọi:

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 AGGREGATION avg 1000
```

Kỳ vọng:

```text
(1000, 22)   // (20+24)/2
(2000, 31)   // (30+32)/2
(3000, 27)   // (28+26)/2
```

Các bucket theo mặc định được căn theo mốc 0 của Unix epoch, vì vậy ba bucket tương ứng `[1000,2000)`, `[2000,3000)` và `[3000,4000)`. **Bucket là khoảng nửa mở**, còn phạm vi `TS.RANGE 1000 3500` chọn mẫu với hai cận bao gồm; sau đó các mẫu được đặt vào bucket phù hợp.

### 10.2. COUNT cùng aggregation

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 AGGREGATION max 1000 COUNT 2
```

Kỳ vọng hai bucket đầu được báo cáo:

```text
[(1000,24), (2000,32)]
```

`COUNT 2` khi có aggregation là **hai bucket**, không phải hai mẫu thô. Nếu endpoint cần biểu đồ 24 giờ với bucket 1 phút, cần giới hạn số bucket dự kiến và trả về định dạng phù hợp UI.

### 10.3. Chọn phép tổng hợp dựa trên đơn vị dữ liệu

Một số phép tổng hợp có thể **sai về nghiệp vụ** dù Redis trả số hợp lệ:

- `sum` của **CPU utilization %** trong một phút không phải “% CPU của phút đó”.
- `avg` của tổng counter tăng dần không phải rate request/second.
- `sum` của các điểm đo công suất tức thời không trực tiếp là điện năng tiêu thụ nếu khoảng sampling không đều.
- `avg` của nhiệt độ ghi không đều thời gian khác `twa` trong các trường hợp cần trọng số theo thời gian.

Định nghĩa metric (gauge, counter, event count, rate), unit và sampling interval trước khi chọn aggregator.

## 11. ALIGN và timestamp đại diện bucket

Mặc định bucket có gốc tại timestamp `0`. Nhưng một dashboard có thể muốn bucket bắt đầu từ thời điểm một ca làm việc, một chu kỳ đo hoặc mốc API yêu cầu. Tùy chọn `ALIGN` điều chỉnh mốc căn bucket:

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 ALIGN 1000 AGGREGATION avg 2000
```

Với 6 mẫu ban đầu, bucket 2000 ms bắt đầu tại `1000` và `3000`:

```text
[1000,3000): 20,24,30,32 → avg = 26.5 → timestamp bucket = 1000
[3000,5000): 28,26       → avg = 27   → timestamp bucket = 3000
```

Nếu **không** ALIGN trong ví dụ này:

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 AGGREGATION avg 2000
```

Bucket mặc định `[0,2000)` có average 22, còn bucket `[2000,4000)` có average 29. Các phép tính đều đúng theo **hai cách chia khoảng khác nhau**.

### 11.1. ALIGN start và end

Có thể dùng `ALIGN start` hoặc `ALIGN -` với mốc `fromTimestamp` **cụ thể**, và `ALIGN end` hoặc `ALIGN +` với mốc `toTimestamp` cụ thể. Không thể sử dụng một cận mở `-`/`+` làm mốc căn tương ứng mà không có timestamp thực.

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 ALIGN start AGGREGATION avg 2000
```

Để hiển thị đúng ngày theo múi giờ Việt Nam, đừng chỉ cộng trừ string biểu diễn giờ. Quy tắc bucket theo Unix milliseconds và timezone cần được xác định ở tầng ứng dụng; với múi giờ có daylight saving time, một “ngày địa phương” không nhất thiết luôn là 24 giờ tuyệt đối.

### 11.2. BUCKETTIMESTAMP và EMPTY

Một số phiên bản RedisTimeSeries hỗ trợ `BUCKETTIMESTAMP` chọn timestamp đại diện cho bucket và `EMPTY` để hiển thị bucket không có mẫu. Giá trị/tùy chọn chi tiết cần được kiểm tra theo version server.

`EMPTY` có ích khi UI muốn biết **khoảng không có dữ liệu**, nhưng không nên mặc định điền giá trị 0 để biểu diễn “không có mẫu”. Nếu các khoảng trống phải được nội suy, cần quy tắc nghiệp vụ rõ ràng tại tầng truy vấn/hiển thị hoặc pipeline dữ liệu.

## 12. Chính sách timestamp trùng: BLOCK, FIRST, LAST, MIN, MAX, SUM

Một loạt phép đo có thể bị gửi lại khi client timeout. Nếu timestamp trùng với mẫu đã có, Redis áp chính sách `DUPLICATE_POLICY` của series hoặc tùy chọn `ON_DUPLICATE` cho **lần `TS.ADD` cụ thể**.

| Policy | Hành vi khi timestamp đã tồn tại | Khi phù hợp |
| --- | --- | --- |
| `BLOCK` | Không chấp nhận bản ghi trùng; trả lỗi | Phép đo có timestamp duy nhất, cần phát hiện writer lỗi |
| `FIRST` | Giữ giá trị đầu, bỏ giá trị gửi sau | Chỉ chấp nhận giá trị đầu tiên |
| `LAST` | Dùng giá trị mới nhất được gửi cho cùng timestamp | Sensor gửi correction |
| `MIN` | Giữ giá trị nhỏ nhất | Phép đo minimum theo timestamp |
| `MAX` | Giữ giá trị lớn nhất | Phép đo maximum theo timestamp |
| `SUM` | Cộng giá trị mới vào giá trị cũ | Những nguồn định nghĩa phép cộng tại cùng mốc |

### 12.1. Thử trên series riêng

```redis
TS.CREATE lab:ts:003:duplicate DUPLICATE_POLICY BLOCK
TS.ADD lab:ts:003:duplicate 1000 21
TS.ADD lab:ts:003:duplicate 1000 22
TS.RANGE lab:ts:003:duplicate - +
```

Lần thêm thứ hai cùng timestamp dự kiến báo lỗi do `BLOCK`; mẫu `1000` vẫn có giá trị `21`.

Dùng override riêng lẻ:

```redis
TS.ADD lab:ts:003:duplicate 1000 22 ON_DUPLICATE LAST
TS.RANGE lab:ts:003:duplicate - +
```

Giá trị mẫu trở thành `22`. Lệnh `ON_DUPLICATE LAST` không tự sửa chính sách `DUPLICATE_POLICY` lâu dài của series.

### 12.2. SUM có thể tạo double count sau retry

Giả sử producer gửi điểm đếm sự kiện là `5` tại timestamp 1000, nhưng không nhận phản hồi do timeout, nên gửi lại đúng điểm đó:

```text
TS.ADD count 1000 5 → Redis đã nhận
TS.ADD count 1000 5 → client retry
```

Nếu policy `SUM`, giá trị tại timestamp 1000 có thể thành `10`. Việc này **không idempotent**, dù cả hai lệnh riêng lẻ được Redis xử lý nguyên tử.

Chọn `SUM` khi thực sự có nhiều đóng góp độc lập cần cộng, và producer có cơ chế idempotency/sequence nếu một đóng góp có thể bị gửi lại. Với billing/sổ cái, nên dùng database giao dịch theo business event ID; đừng chỉ dựa vào timestamp là dấu chống trùng.

### 12.3. Timestamp trùng không đồng nghĩa duplicate business event

Hai thiết bị khác nhau gửi cùng timestamp là **hai nguồn riêng**, nên cần series hoặc dimension khác nhau. Một thiết bị gửi lại cùng `event_id` nhưng vô tình đổi timestamp thành thời điểm retry có thể tạo **hai mẫu khác timestamp**. TimeSeries không cung cấp duy nhất một field event ID để chống lặp nghiệp vụ như unique constraint của database.

## 13. RETENTION: tuổi mẫu theo timestamp lớn nhất, không phải EXPIRE

Retention là yếu tố rất dễ hiểu sai.

Giả sử:

```redis
TS.CREATE lab:ts:003:retained RETENTION 3000
TS.ADD lab:ts:003:retained 1000 10
TS.ADD lab:ts:003:retained 2000 20
TS.ADD lab:ts:003:retained 4000 40
TS.ADD lab:ts:003:retained 6000 60
TS.INFO lab:ts:003:retained
```

`RETENTION 3000` tương ứng cửa sổ **3000 ms tính theo timestamp cao nhất** trong series. Khi timestamp mới tăng lên, những mẫu quá cũ so với mốc lớn nhất có thể bị loại theo cơ chế quản lý chunk/retention của RedisTimeSeries.

Nếu giờ đồng hồ thật là nhiều năm sau timestamp mẫu demo, điều đó **không tự khiến toàn bộ mẫu bị xóa chỉ vì một truy vấn đọc**. Retention chủ yếu được thúc đẩy bởi những thao tác ghi/cập nhật mẫu trong series; việc dọn dữ liệu theo chunk có thể ảnh hưởng thời điểm mẫu được loại khỏi bộ nhớ.

### 13.1. Không dùng RETENTION như TTL 3 giây từ khi nhận

| Tính chất | `RETENTION 3000` trên series | `EXPIRE key 3` |
| --- | --- | --- |
| Thời gian cơ sở | Timestamp lớn nhất của mẫu | Đồng hồ Redis tại khi đặt TTL |
| Đơn vị | **Mili giây** | **Giây** |
| Phạm vi xóa | Các mẫu cũ của một series, series còn tồn tại | Toàn bộ Redis key (và tất cả mẫu/metadata) |
| Thời điểm tác động | Theo cơ chế retention và hoạt động ghi | Khi key hết hạn theo key expiration |
| Mục đích | Giới hạn lịch sử mẫu | Vòng đời cả key |

Không thể dùng `TS.RANGE` làm cơ chế tự gia hạn retention hay key TTL. Nếu một series đo dài hạn cần lưu 30 ngày raw, hãy thiết kế retention 30 ngày theo **mili giây**, kết hợp compaction để giữ báo cáo 1 giờ trong 1 năm nếu cần.

### 13.2. Chèn dữ liệu cũ hơn retention

Khi thêm mẫu có timestamp nằm ngoài retention so với timestamp lớn nhất hiện tại, `TS.ADD` có thể báo lỗi thay vì nhận mẫu. Vì vậy, thiết bị IoT offline quá lâu rồi gửi backlog cũ không nhất thiết được lưu vào series cấu hình retention ngắn.

Cách xử lý phải theo chính sách:
- Chấp nhận dữ liệu cũ trong cửa sổ cho phép.
- Đưa dữ liệu quá cũ vào kho lưu trữ lịch sử khác (nếu nghiệp vụ cần).
- Không tự thay timestamp bằng “thời điểm nhận” chỉ để vượt retention nếu cần bảo toàn event time.
- Ghi metric cho số mẫu bị từ chối, timestamp skew và độ trễ từ nguồn.

### 13.3. RETENTION 0 và tăng trưởng bộ nhớ

Theo cấu hình thông dụng, retention bằng `0` nghĩa là **không tự loại mẫu theo giới hạn tuổi**. Một series nhận 1 mẫu/giây có thể tích lũy hàng chục triệu mẫu nếu chạy liên tục. Khi chưa có retention, cần dự trù RAM, persistence, replica và kế hoạch archival.

Không dùng chính sách eviction của Redis như thay thế an toàn cho retention nếu dữ liệu không được phép mất ngẫu nhiên.

## 14. Truy vấn nhiều series bằng labels: TS.MRANGE

`TS.RANGE` truy vấn **một key series**. Nếu ứng dụng cần các series theo nhóm, ví dụ nhiệt độ của mọi phòng thuộc một site, có thể dùng `TS.MRANGE` và các metadata labels.

### 14.1. Tạo hai series có labels

```redis
TS.CREATE lab:ts:003:siteA:room1 RETENTION 0 LABELS site labA room 1 metric temperature unit celsius
TS.CREATE lab:ts:003:siteA:room2 RETENTION 0 LABELS site labA room 2 metric temperature unit celsius

TS.ADD lab:ts:003:siteA:room1 1000 20
TS.ADD lab:ts:003:siteA:room1 2000 22
TS.ADD lab:ts:003:siteA:room2 1000 24
TS.ADD lab:ts:003:siteA:room2 2000 26
```

Một query:

```redis
TS.MRANGE 1000 2000 WITHLABELS FILTER site=labA metric=temperature
```

Kết quả về mặt logic gồm hai series và mẫu tương ứng; cấu trúc RESP2/RESP3 có thể khác. `FILTER` dùng **labels của series**, không tự lọc theo mỗi sample và không mặc định có mọi field metadata của ứng dụng.

### 14.2. TS.QUERYINDEX và nhóm label

```redis
TS.QUERYINDEX site=labA metric=temperature
```

Lệnh có thể trả các key TimeSeries phù hợp labels. Không dùng `KEYS *` để tìm các series trong production nếu đã có label index phù hợp.

Khi muốn tổng hợp nhiều series theo phòng/loại metric, `TS.MRANGE` hỗ trợ `GROUPBY label REDUCE reducer` ở những phiên bản phù hợp:

```redis
TS.MRANGE 1000 2000 WITHLABELS FILTER site=labA metric=temperature GROUPBY site REDUCE avg
```

Trên nhóm label `site=labA`, kết quả reducer theo timestamp có thể biểu diễn average giữa các phòng, ví dụ ở `1000` là 22 và `2000` là 24. Với timestamp không trùng nhau, phải hiểu rõ cách Redis xử lý mẫu/bucket thiếu dữ liệu; không giả định mọi series đều có cùng sampling interval.

### 14.3. Khi nào dùng AGGREGATION và GROUPBY?

Hai thao tác giải quyết hai chiều khác nhau:

- `AGGREGATION avg 60000`: **gộp theo thời gian** trên từng series thành bucket 1 phút.
- `GROUPBY site REDUCE avg`: **gộp giữa các series** có chung label `site`.
- Kết hợp được ở những phiên bản hỗ trợ: tổng hợp thời gian trên từng series, rồi reducer trên các series trong group.

Đặt câu hỏi “trung bình nhiệt độ của mỗi phòng theo phút” khác “trung bình tất cả phòng theo phút”. Phải định nghĩa rõ dimension, sampling và missing data trước khi dùng reducer.

### 14.4. Giới hạn fan-out

Một `TS.MRANGE - + FILTER metric=temperature` trên hàng chục nghìn series có thể trả dữ liệu rất lớn. Labels giúp tìm series nhưng **không tự bảo đảm chi phí thấp** nếu bộ lọc rộng. Giới hạn site/tenant, cửa sổ thời gian, `COUNT`/aggregation và số series được phép truy vấn; đo kết quả trong workload gần production.

## 15. Compaction: lưu các bucket tổng hợp trong series riêng

Nếu dashboard liên tục yêu cầu dữ liệu raw cả ngày rồi tính `avg 1 minute`, chi phí truy vấn có thể lớn. RedisTimeSeries có **compaction rule** với `TS.CREATERULE` để tự tạo series tổng hợp.

```mermaid
flowchart LR
    A[Producer mẫu raw] --> B[(TimeSeries raw)]
    B -->|TS.CREATERULE avg 1000 ms| C[(TimeSeries compacted)]
    B --> D[TS.RANGE raw để điều tra]
    C --> E[TS.RANGE để vẽ biểu đồ]
```

### 15.1. Ví dụ compaction đơn giản

Trên Redis test:

```redis
TS.CREATE lab:ts:003:{temp-lab}:raw
TS.CREATE lab:ts:003:{temp-lab}:avg-1s
TS.CREATERULE lab:ts:003:{temp-lab}:raw lab:ts:003:{temp-lab}:avg-1s AGGREGATION avg 1000

TS.ADD lab:ts:003:{temp-lab}:raw 1000 10
TS.ADD lab:ts:003:{temp-lab}:raw 1500 20
TS.ADD lab:ts:003:{temp-lab}:raw 2000 30

TS.RANGE lab:ts:003:{temp-lab}:raw - +
TS.RANGE lab:ts:003:{temp-lab}:avg-1s - +
```

Trong trường hợp các mẫu đến như trên, bucket `[1000,2000)` có average 15 và có thể đã được chốt khi mẫu timestamp `2000` mở bucket tiếp theo. Bucket đang mở `[2000,3000)` **chưa nhất thiết xuất hiện** trong series compaction như một bucket hoàn chỉnh.

### 15.2. LATEST và bucket chưa đóng

```redis
TS.RANGE lab:ts:003:{temp-lab}:avg-1s - + LATEST
```

`LATEST` cho phép báo cáo giá trị của bucket compaction mới nhất **có thể còn một phần** khi bucket đó nằm trong khoảng truy vấn. Nó không làm việc giống một `TS.ADD` mới và không bảo đảm bucket đó sẽ không thay đổi khi raw sample tiếp tục đến.

Với một series raw không phải compaction, `LATEST` không có ý nghĩa đặc biệt tương đương việc “đọc mới nhất của mọi chuỗi”; `TS.GET` là lựa chọn rõ hơn khi chỉ cần mẫu gần nhất.

### 15.3. Compaction không backfill tự động toàn bộ lịch sử

Quy tắc `TS.CREATERULE` chỉ tổng hợp **các sample được thêm mới sau khi tạo rule**. Nếu tạo rule sau khi đã nạp hàng triệu điểm raw, đừng cho rằng dữ liệu lịch sử tự được backfill sang destination. Cần quy trình migration/backfill riêng có kiểm soát nếu báo cáo cũ cần đầy đủ.

Không ghi thủ công lung tung vào series destination đang được compaction rule quản lý: các update sau đó có thể ghi đè hoặc khiến dữ liệu tổng hợp và raw không nhất quán.

### 15.4. Redis Cluster và hai key compaction

`TS.CREATERULE` liên quan **sourceKey và destKey**. Trong Redis Cluster cần hash tag để cả hai key cùng **hash slot**:

```text
metrics:{room17}:raw
metrics:{room17}:avg-1m
```

Nếu đặt chúng trên hai slot khác nhau, compaction có thể thất bại hoặc dữ liệu tổng hợp không được cập nhật như kỳ vọng. Không đưa toàn bộ series của hệ thống vào một hash tag chung vì điều đó có thể tạo hot node.

## 16. Thiết kế tên series, labels và độ lớn cardinality

Một quy ước:

```text
metrics:<tenant>:<service>:<entity>:<metric>:<unit>
```

Ví dụ:

```text
metrics:tenant42:api:node17:latency_ms
metrics:tenant42:api:node17:cpu_percent
metrics:tenant42:room:room17:temperature_c
```

Metadata labels:

```text
tenant=tenant42
service=api
node=node17
metric=latency
unit=ms
environment=prod
```

**Series cardinality** có thể phình to theo tích số dimension:

```text
1.000 devices × 20 metrics × 4 environments × 5 tags
= có thể trở thành rất nhiều series khác nhau nếu mỗi tổ hợp tạo key riêng
```

Không tạo label với giá trị cực nhiều và liên tục thay đổi như `request_id`, `trace_id`, raw URL hoặc timestamp tự do nếu nó khiến hệ thống sinh series/index theo từng request. Những giá trị high-cardinality thường phù hợp event log/tracing hơn.

### 16.1. Không dùng một series cho nhiều metric khác đơn vị

Một series không nên lúc thì giữ nhiệt độ °C, lúc giữ độ ẩm %, lúc giữ điện áp V. Dù tất cả đều là số thực, phép `avg`/`max` trên chúng không có ý nghĩa. Mỗi metric và unit cần định nghĩa rõ trong key/label và schema.

### 16.2. Labels là index dữ liệu, không phải authorization

`TS.MRANGE ... FILTER tenant=tenant42` là một điều kiện truy vấn. Nó **không thay thế** xác thực và phân quyền tenant ở tầng API. Service phải lấy tenant từ session/token đã kiểm tra, không nối thẳng thông số tự khai báo từ user vào `FILTER` để đọc dữ liệu của tenant khác.

Redis ACL bảo vệ quyền command/key của **Redis client**. Nếu một service account được truy cập nhiều series, ứng dụng vẫn phải kiểm tra authorization theo người dùng cuối.

## 17. Java Jedis: ghi mẫu và đọc theo khoảng

Các bản Jedis hiện đại có API RedisTimeSeries như `tsAdd`, `tsRange`, `tsGet` và các lớp `TSElement`, `TSRangeParams`. Chữ ký và các option aggregation nâng cao có thể khác theo phiên bản. Ví dụ sau chỉ dùng những API cơ bản đã được mô tả trong tài liệu Jedis.

```java
import java.util.List;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.timeseries.TSElement;

public final class TemperatureService {
    private static final String KEY = "metrics:room17:temperature_c";
    private final JedisPool pool;

    public TemperatureService(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public long record(long timestampMs, double temperatureC) {
        if (timestampMs < 0 || !Double.isFinite(temperatureC)) {
            throw new IllegalArgumentException("Invalid sample");
        }
        try (Jedis jedis = pool.getResource()) {
            // Yêu cầu RedisTimeSeries đã có trên server.
            // Key có thể được tạo trước bằng TS.CREATE với retention, labels.
            return jedis.tsAdd(KEY, timestampMs, temperatureC);
        }
    }

    public List<TSElement> range(long fromMs, long toMs) {
        if (fromMs < 0 || toMs < fromMs) {
            throw new IllegalArgumentException("Invalid time range");
        }
        if (toMs - fromMs > 86_400_000L) {
            throw new IllegalArgumentException("Range is too large");
        }

        try (Jedis jedis = pool.getResource()) {
            return jedis.tsRange(KEY, fromMs, toMs);
        }
    }
}
```

Ví dụ lớp `TSElement` được nhập từ `redis.clients.jedis.timeseries`; các phương thức thường dùng:

```java
List<TSElement> samples = service.range(1000L, 3500L);
for (TSElement sample : samples) {
    System.out.printf(
        "timestampMs=%d value=%s%n",
        sample.getTimestamp(),
        sample.getValue()
    );
}
```

**Quan trọng về vận hành:**

- `JedisPool` có vòng đời theo application, không tạo `JedisPool` mới cho mọi request HTTP.
- Try-with-resources trả connection về pool khi dùng xong.
- Validate timestamp, value, giới hạn thời gian và tối đa số mẫu được trả.
- Đặt cấu hình ACL/TLS, connect timeout, command timeout và metrics từ môi trường.
- Lỗi duplicate/retention/WrongType/unknown command khác lỗi timeout/network. Retry không được mù quáng làm thay đổi dữ liệu.
- Với Redis Cluster dùng client cluster-aware và kiểm tra API TimeSeries của phiên bản Jedis thực tế.
- Nếu endpoint cần aggregation, xét `TSRangeParams` với aggregation/filter trên server thay vì tải hàng triệu mẫu về Java chỉ để tính trung bình.

### 17.1. Ghi theo thời gian do server cấp

Nếu ứng dụng muốn timestamp của Redis server, có thể dùng lệnh `TS.ADD key * value` qua API hoặc giao diện lệnh tương ứng. Khi dùng typed API Jedis, xem cách client biểu diễn ký hiệu `*` hoặc cung cấp overload thích hợp. Không tự thay bằng `System.currentTimeMillis()` rồi nói rằng đó là cùng đồng hồ Redis nếu độ lệch thời gian giữa JVM và Redis có thể quan trọng.

### 17.2. Cảnh báo về double cho nghiệp vụ tiền

Trong TimeSeries, value được diễn giải thành số thực dạng double; số tiền cần đúng từng đơn vị nhỏ nên ưu tiên biểu diễn integer ở nguồn giao dịch và chỉ đưa metric đã tổng hợp phù hợp lên TimeSeries. Không dùng các giá trị float TimeSeries làm sổ cái có yêu cầu đúng tuyệt đối.

## 18. Hiệu năng: giới hạn khoảng truy vấn và chi phí write

RedisTimeSeries dùng các chunk để lưu/nén mẫu, hỗ trợ range query theo mốc thời gian.

Theo tài liệu Redis:

- `TS.ADD` có độ phức tạp mô tả `O(1)` khi không có compaction rule, hoặc `O(M)` với `M` là số rule liên quan.
- `TS.RANGE` có độ phức tạp mô tả `O(n/m + k)`, trong đó `n` là số điểm dữ liệu, `m` liên quan kích thước chunk và `k` là số điểm thuộc khoảng truy vấn.

Đây là mô hình thuật toán; latency thực tế còn phụ thuộc:
- Số mẫu thực sự trả về.
- Kích thước khoảng và số chunk phải truy cập.
- Compression/encoding và CPU.
- Số compaction rules.
- Label/filter fan-out của `TS.MRANGE`.
- Network, RESP encoding, Java serialization và GC.
- Redis persistence, replication, CPU cạnh tranh và memory pressure.

### 18.1. Đừng trả toàn bộ raw samples cho đồ thị 1 ngày

Ví dụ một thiết bị gửi 10 mẫu mỗi giây:

```text
10 samples/second × 86.400 seconds/day = 864.000 samples/day
```

Nếu dashboard chỉ có 1.000 pixel ngang, trả gần một triệu điểm sẽ tốn tài nguyên và có thể không cải thiện trải nghiệm. Dùng aggregation phù hợp với độ phân giải hiển thị, ví dụ 1–5 phút hoặc một cấp compaction đã tính trước.

Một quy tắc giới hạn API:

```text
maxWindowMs     = 86_400_000
maxReturnedRows = 5_000
minBucketMs     = chọn theo độ dài cửa sổ và SLO
```

Các giá trị chỉ là ví dụ. Cần đo với tần suất ghi, kích thước dữ liệu và yêu cầu biểu đồ thực.

### 18.2. Không tối ưu bằng COUNT mà quên aggregation

`TS.RANGE key start end COUNT 100` sẽ lấy **100 mẫu đầu trong khoảng**, không phải tự chọn 100 mẫu đại diện cho cả khoảng. Nếu muốn thể hiện xu hướng toàn khoảng, hãy dùng `AGGREGATION avg/max/min bucketDuration` hoặc downsampling có định nghĩa.

### 18.3. Compression và chunk size

`ENCODING COMPRESSED` thường tiết kiệm bộ nhớ, đổi lại có thể có chi phí CPU tùy workload. `CHUNK_SIZE` ảnh hưởng phân bổ và hiệu quả khi có các mẫu out-of-order hoặc truy vấn vùng. Không có một kích thước chunk tốt cho mọi series; nên benchmark trên dữ liệu thật, đặc biệt ở nhiều series nhỏ so với ít series dài.

## 19. Redis Cluster và yêu cầu multi-series

Một TimeSeries là **một Redis key**. Trong Redis Cluster, mỗi key thuộc một hash slot tại một thời điểm. Mọi mẫu trong cùng series không tự phân tán qua nhiều node chỉ vì cluster có nhiều node.

```text
metrics:tenant42:node17:cpu -> một key / một slot
metrics:tenant42:node18:cpu -> có thể ở slot khác
metrics:tenant43:node19:cpu -> có thể ở slot khác
```

Các điểm:

- `TS.ADD`/`TS.RANGE` truy cập một key, client cluster-aware định tuyến tới node sở hữu key đó.
- `TS.MRANGE`/`TS.QUERYINDEX` dùng label filtering có hành vi khác nhau theo phiên bản và topology cluster; cần kiểm tra tài liệu multi-key và khả năng phân tán thật.
- `TS.CREATERULE` có source/destination nên cần hash tags **cùng slot**, nếu không compaction có thể lỗi hoặc âm thầm không cập nhật như mong đợi.
- Một hot series nhận lượng lớn `TS.ADD` trên cùng key có thể tạo hotspot; chia theo tenant/device/partition khi cần.
- Nếu phải tổng hợp qua nhiều series nằm trên node khác nhau, cần rõ ngữ nghĩa nhất quán, partial failures và chi phí fan-out.

Không đặt hàng nghìn device vào cùng hash tag `{all}` để thuận tiện truy vấn, vì như vậy toàn bộ key vào một slot gây lệch tải.

## 20. Tính đúng đắn với dữ liệu đo, retry và retention

### 20.1. Dữ liệu lỗi và NaN

Các bản RedisTimeSeries truyền thống chấp nhận giá trị số thực hữu hạn và từ chối Infinity. Redis 8.6+ bổ sung cách xử lý **NaN** và những phép tổng hợp đặc thù theo version. Không giả định mọi server chấp nhận NaN hay mọi aggregator xử lý nó giống nhau.

Để giảm bất ngờ, ứng dụng Java nên validate `Double.isFinite(value)` trừ khi nghiệp vụ có quy ước rõ về NaN, chất lượng cảm biến và schema cùng version hỗ trợ.

### 20.2. Clock skew và dữ liệu đến trễ

Nếu hai thiết bị có đồng hồ lệch nhau 5 phút, một biểu đồ có thể hiển thị mẫu sai thứ tự dù Redis sắp xếp timestamp “đúng”. Cần timestamp source đáng tin, giám sát chênh lệch clock và xác định có dùng ingestion time làm fallback không.

### 20.3. Duplicate policy không bảo đảm exactly-once

Ngay cả khi một lần `TS.ADD` trên cùng series là nguyên tử, hoạt động “ghi đo vào Redis → ghi database khác → trả HTTP response” không phải một transaction phân tán. Nếu timeout, client có thể không chắc Redis đã thực thi hay chưa. Tái gửi một timestamp khác tạo mẫu mới; policy `SUM` có thể cộng trùng cùng timestamp.

Cần event ID/sequence ngoài TimeSeries nếu nghiệp vụ thực sự cần chống trùng ở cấp message. Với dữ liệu cảm biến gần đúng, một sai số nhỏ có thể chấp nhận; với chỉ số thanh toán hoặc lưu trữ pháp lý, cần độ chính xác và audit cao hơn.

### 20.4. Persistence, backup và failover

RedisTimeSeries vẫn nằm trong Redis và chịu ảnh hưởng AOF/RDB, replication, failover và chính sách maxmemory. Một `TS.ADD` trả timestamp không chứng minh mẫu đã đồng bộ tới mọi replica hoặc đã fsync xuống đĩa theo mọi cấu hình. Hãy dựa vào yêu cầu durability, cấu hình thực tế và cách replay từ nguồn khi thiết kế.

Với dữ liệu cần khôi phục đầy đủ, dùng event log/kho dữ liệu có thẩm quyền để dựng lại TimeSeries nếu cần. Một compaction series có thể được tái tạo từ raw **chỉ khi raw còn đủ lịch sử**, vì rule không backfill tự động.

## 21. Giám sát và chẩn đoán

| Mục tiêu | Lệnh / metric | Cần quan sát |
| --- | --- | --- |
| Series có cấu hình gì? | `TS.INFO key` | Retention, labels, chunk size/type, sample count, rule |
| Latest sample? | `TS.GET key` | Timestamp mới nhất có trong series |
| Có dữ liệu ở cửa sổ hiện tại? | `TS.RANGE key start end` | Mẫu thực tế, không biến thiếu mẫu thành 0 |
| Bao nhiêu series theo label? | `TS.QUERYINDEX ...` | Cardinality theo tenant/metric |
| Dùng bao nhiêu RAM? | `MEMORY USAGE key`, `INFO memory` | Phân biệt kích thước dữ liệu và overhead |
| Latency server? | `INFO commandstats`, `SLOWLOG GET` | Không gồm toàn bộ RTT client |
| Ingest lag? | Metric ứng dụng: `now - eventTimestamp` | Clock skew, backlog, thiết bị offline |
| Giá trị có bất thường? | Validation/alert theo metric | NaN, Infinity, đột biến |
| Mất dữ liệu do retention? | Rejected sample/retention metrics | Mẫu quá cũ hoặc cấu hình sai |
| Label fan-out? | Đếm số series và số mẫu trả về | Query bùng nổ dữ liệu |
| Compaction có cập nhật? | `TS.INFO` source/dest, `TS.RANGE` dest | Chưa đóng bucket hay rule sai slot |

Ví dụ trên Redis test:

```redis
TS.INFO lab:ts:003:cpu
TS.GET lab:ts:003:cpu
TS.RANGE lab:ts:003:cpu 1000 3500
INFO memory
INFO commandstats
SLOWLOG GET 10
```

Không kết luận một `TS.RANGE` có nhiều dữ liệu là Redis “chậm” nếu vấn đề thực tế nằm ở Java tải hàng triệu mẫu và vẽ biểu đồ. Đo p50/p95/p99 của Redis command và latency end-to-end ở API riêng.

### 21.1. Triệu chứng và xử lý

| Triệu chứng | Nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| `unknown command TS.ADD` | Server/edition chưa có TimeSeries | Server build, module/tích hợp, ACL |
| `NOPERM` | User không được gọi TimeSeries | ACL/role Redis, identity của service |
| `TS.ADD` báo duplicate | Timestamp có trước, policy BLOCK | `TS.INFO`, dữ liệu producer, `ON_DUPLICATE` |
| `TS.ADD` từ chối mẫu cũ | Ngoài retention tính theo max timestamp | Retention, max timestamp, clock skew |
| `TS.RANGE` rỗng | Không có mẫu trong khoảng | Mốc ms/seconds, namespace, giới hạn thời gian |
| `TS.RANGE` báo lỗi key | Key thiếu hoặc sai kiểu | `TYPE`, `EXISTS`, provisioning |
| Bucket cuối thiếu trong compaction | Bucket chưa đóng | `LATEST` và mốc bucket |
| Aggregation lệch so với dashboard | ALIGN, đơn vị, kiểu metric khác | Kiểm tra mẫu raw, bucket start, timezone |
| `TS.MRANGE` thiếu series | Labels không khớp, series không được tạo | `TS.INFO`/`TS.QUERYINDEX` |
| `TS.CREATERULE` không cập nhật trong Cluster | Source/dest khác hash slot | Hash tags, rules, logs và version |
| RAM tăng mãi | RETENTION 0, cardinality cao | `TS.INFO`/`INFO memory` và labels |
| Chart có lỗ | Thiết bị mất mẫu hoặc dữ liệu bị trim | Phân biệt missing, zero và retention |

## 22. Bài thực hành có kết quả đối chiếu

**Điều kiện:** Redis test riêng, server có RedisTimeSeries và quyền với lệnh `TS.*`. Chỉ dùng các key `lab:ts:003:...`, không chỉnh Redis production và không chạy `FLUSHDB`/`FLUSHALL`. Nếu đã thực hiện bài này trước đó, dùng môi trường mới hoặc dọn đúng key bài học sau khi xác nhận quyền sở hữu.

### 22.1. Tạo raw series và đọc toàn khoảng

```redis
TS.CREATE lab:ts:003:lab-raw DUPLICATE_POLICY BLOCK LABELS purpose lesson metric temperature
TS.ADD lab:ts:003:lab-raw 1000 20
TS.ADD lab:ts:003:lab-raw 1500 24
TS.ADD lab:ts:003:lab-raw 2000 30
TS.ADD lab:ts:003:lab-raw 2500 32
TS.ADD lab:ts:003:lab-raw 3000 28
TS.ADD lab:ts:003:lab-raw 3500 26
TS.RANGE lab:ts:003:lab-raw - +
```

**Kỳ vọng:** sáu mẫu theo timestamp tăng dần, bắt đầu `(1000,20)` và kết thúc `(3500,26)`.

### 22.2. Phạm vi bao gồm hai cận

```redis
TS.RANGE lab:ts:003:lab-raw 1500 3000
TS.RANGE lab:ts:003:lab-raw 1501 2999
```

- Lệnh thứ nhất: `1500,2000,2500,3000`.
- Lệnh thứ hai: `2000,2500`.

Kết quả xác nhận `TS.RANGE` sử dụng **cận đóng** đối với timestamp của mẫu.

### 22.3. COUNT và REVRANGE

```redis
TS.RANGE lab:ts:003:lab-raw - + COUNT 2
TS.REVRANGE lab:ts:003:lab-raw - + COUNT 2
TS.GET lab:ts:003:lab-raw
```

Kỳ vọng lần lượt:
- `RANGE`: hai mẫu sớm nhất.
- `REVRANGE`: hai mẫu muộn nhất, theo thứ tự giảm.
- `GET`: mẫu có timestamp lớn nhất, `(3500,26)`.

### 22.4. Lọc chính xác theo timestamp và giá trị

```redis
TS.RANGE lab:ts:003:lab-raw 1000 3500 FILTER_BY_TS 1000 2500 3500
TS.RANGE lab:ts:003:lab-raw 1000 3500 FILTER_BY_VALUE 26 30
```

Kỳ vọng:
- `FILTER_BY_TS`: `(1000,20)`, `(2500,32)`, `(3500,26)`.
- `FILTER_BY_VALUE`: `(2000,30)`, `(3000,28)`, `(3500,26)`.

### 22.5. Aggregation và ALIGN

```redis
TS.RANGE lab:ts:003:lab-raw 1000 3500 AGGREGATION avg 1000
TS.RANGE lab:ts:003:lab-raw 1000 3500 AGGREGATION max 1000
TS.RANGE lab:ts:003:lab-raw 1000 3500 ALIGN 1000 AGGREGATION avg 2000
```

Kỳ vọng:
- Average 1 giây: `(1000,22)`, `(2000,31)`, `(3000,27)`.
- Max 1 giây: `(1000,24)`, `(2000,32)`, `(3000,28)`.
- Average 2 giây căn tại 1000: `(1000,26.5)`, `(3000,27)`.

### 22.6. Duplicate policy BLOCK và LAST

```redis
TS.ADD lab:ts:003:lab-raw 1000 99
TS.RANGE lab:ts:003:lab-raw 1000 1000
TS.ADD lab:ts:003:lab-raw 1000 99 ON_DUPLICATE LAST
TS.RANGE lab:ts:003:lab-raw 1000 1000
```

Dự kiến lệnh đầu báo lỗi do `BLOCK`; sau override `LAST`, mẫu timestamp 1000 trở thành 99. Thử lại aggregation sau đó sẽ thấy bucket tương ứng đổi giá trị. Không chạy lại trên dữ liệu real mà không hiểu hậu quả ghi đè.

### 22.7. Thử nhiều series và label filter

```redis
TS.CREATE lab:ts:003:lab-room1 LABELS site lesson room 1 metric temp
TS.CREATE lab:ts:003:lab-room2 LABELS site lesson room 2 metric temp
TS.ADD lab:ts:003:lab-room1 1000 20
TS.ADD lab:ts:003:lab-room2 1000 24

TS.QUERYINDEX site=lesson metric=temp
TS.MRANGE 1000 1000 WITHLABELS FILTER site=lesson metric=temp
```

Kỳ vọng: có cả hai series đã tạo và mẫu tương ứng. Không hứa hẹn thứ tự giữa các series theo labels nếu API/phiên bản không bảo đảm.

### 22.8. Thử compaction với nguồn và đích cùng slot

```redis
TS.CREATE lab:ts:003:{lab-rule}:raw
TS.CREATE lab:ts:003:{lab-rule}:avg
TS.CREATERULE lab:ts:003:{lab-rule}:raw lab:ts:003:{lab-rule}:avg AGGREGATION avg 1000

TS.ADD lab:ts:003:{lab-rule}:raw 1000 10
TS.ADD lab:ts:003:{lab-rule}:raw 1500 20
TS.ADD lab:ts:003:{lab-rule}:raw 2000 30

TS.RANGE lab:ts:003:{lab-rule}:avg - +
TS.RANGE lab:ts:003:{lab-rule}:avg - + LATEST
```

Quan sát bucket đã đóng ở `1000` và bucket `2000` có thể còn partial. Phân biệt kết quả có/không có `LATEST`. Tài liệu Redis có ghi chú về việc compaction chỉ xử lý các mẫu thêm sau khi rule được tạo.

### 22.9. Dọn đúng key của bài

```redis
UNLINK lab:ts:003:smoke lab:ts:003:explicit lab:ts:003:server-time
UNLINK lab:ts:003:room17:temp lab:ts:003:cpu lab:ts:003:new
UNLINK lab:ts:003:late lab:ts:003:duplicate lab:ts:003:retained
UNLINK lab:ts:003:siteA:room1 lab:ts:003:siteA:room2
UNLINK lab:ts:003:{temp-lab}:raw lab:ts:003:{temp-lab}:avg-1s
UNLINK lab:ts:003:lab-raw lab:ts:003:lab-room1 lab:ts:003:lab-room2
UNLINK lab:ts:003:{lab-rule}:raw lab:ts:003:{lab-rule}:avg
```

Dọn key thuộc namespace test của bài và đã kiểm tra mình sở hữu. Không dùng `KEYS *`, xóa wildcard, `FLUSHDB` hay `FLUSHALL` trên Redis dùng chung.

## 23. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đưa timestamp giây vào `TS.ADD` thay vì mili giây | Mẫu lệch xa mốc thời gian thật | Chuyển từ `Instant.toEpochMilli()`, kiểm tra unit |
| Trộn timestamp server và sensor mà không quy ước | Dữ liệu đến trễ và chart lệch | Xác định event time/ingestion time |
| Dùng `TS.RANGE - +` cho mọi request dashboard | Tải quá nhiều raw data | Giới hạn khoảng, aggregation/downsampling |
| Nghĩ `TS.RANGE 1000 2000` loại mẫu đúng 2000 | Sai biên truy vấn | Khoảng bao gồm cả hai đầu |
| Nghĩ `COUNT 100` rút mẫu đều khắp range | Biểu đồ bỏ qua phần cuối | Dùng aggregation theo bucket |
| Tính `sum` của CPU% | Tổng không có nghĩa nghiệp vụ | Xác định loại metric, unit và aggregator |
| Quên `ALIGN` khi so sánh bucket theo ca | Kết quả nhóm sai mốc | Định nghĩa anchor và timezone |
| Dùng `RETENTION 3600` tưởng là 1 giờ | Thực tế là 3,6 giây | Retention tính bằng milliseconds |
| Nghĩ retention giống `EXPIRE` | Xóa hoặc giữ mẫu sai vòng đời | Phân biệt per-series sample retention với key TTL |
| `TS.ADD` với LABELS trên key đã có, tưởng cập nhật labels | Label index cũ giữ nguyên | Dùng `TS.ALTER` khi cần |
| Dùng `SUM` cho retry cùng mẫu | Double counting | Idempotency và duplicate policy phù hợp |
| Quên sample out-of-order | Latest/event-time có thể sai giả định | Chọn timestamp và retention theo nguồn |
| Tạo rule sau khi đã có raw lịch sử | Compaction thiếu dữ liệu cũ | Backfill riêng, tạo rule đúng thời điểm |
| Source/dest compaction khác slot | Rules lỗi/mất tổng hợp trên Cluster | Hash tag cùng slot |
| Xem một điểm mới nhất như điểm còn “fresh” | Thiết bị có thể offline | Kiểm tra age theo SLO |
| Sinh series theo mỗi request ID | Cardinality lớn, RAM tăng | Thiết kế labels/cardinality có giới hạn |
| Trả lỗi key không tồn tại thành giá trị 0 | Che giấu dữ liệu thiếu | Phân biệt absent/empty/zero |
| Coi Redis TimeSeries là sổ cái giao dịch | Double/retention không phù hợp | Transaction DB nguồn, audit và idempotency |

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Redis server trả `PONG`. Có thể kết luận `TS.ADD`/`TS.RANGE` được hỗ trợ không? Cần kiểm tra gì?

**Câu 2.** `TS.ADD series 1700000000 25` có thể sai gì nếu producer muốn timestamp Unix vào năm 2023? Cách đổi đúng trong Java?

**Câu 3.** Với mẫu `(1000,20)`, `(1500,24)`, `(2000,30)`, `(2500,32)`, `(3000,28)`, `(3500,26)`, `TS.RANGE key 1500 3000` trả mấy mẫu?

**Câu 4.** `TS.RANGE key - + COUNT 2` và `TS.REVRANGE key - + COUNT 2` khác nhau ở đâu?

**Câu 5.** `FILTER_BY_TS 1500 2500` có nghĩa lấy mẫu mỗi 1000 ms không? Nếu không, nó làm gì?

**Câu 6.** `FILTER_BY_VALUE 25 32` kết hợp `AGGREGATION avg 1000` có phải lọc theo giá trị average bucket sau khi tính trung bình không?

**Câu 7.** Với các mẫu ở câu 3, `AGGREGATION avg 1000` trả giá trị bucket timestamp 2000 bằng bao nhiêu?

**Câu 8.** `ALIGN 1000 AGGREGATION avg 2000` khác không dùng ALIGN thế nào?

**Câu 9.** `RETENTION 60000` với `EXPIRE key 60` có cùng ý nghĩa không?

**Câu 10.** Một cảm biến offline 2 ngày nhưng series retention 1 giờ. Tại sao một mẫu timestamp rất cũ có thể bị từ chối khi gửi bù?

**Câu 11.** `DUPLICATE_POLICY BLOCK` và `ON_DUPLICATE LAST` khác nhau thế nào? Tùy chọn nào chỉ ảnh hưởng một lời gọi?

**Câu 12.** Nếu `TS.ADD` với `SUM` bị retry sau timeout, vì sao counter có thể sai?

**Câu 13.** Khi cần tất cả series có `site=labA`, nên dùng một `TS.RANGE` cho từng key tự tìm bằng `KEYS *`, hay query dựa trên labels?

**Câu 14.** `TS.CREATERULE` có tự tính toàn bộ raw data **trước** khi rule được tạo không? Bucket mới nhất có luôn được xem là hoàn chỉnh không?

**Câu 15.** Tại sao source và dest compaction cần cùng hash slot trên Redis Cluster?

**Câu 16.** TimeSeries có ưu thế gì với dữ liệu sensor số so với Redis Streams? Khi nào Streams thích hợp hơn?

**Câu 17.** `TS.GET` trả sample mới nhất nhưng timestamp cách hiện tại 2 giờ. Có đủ để hiển thị “device online” không?

**Câu 18.** `TS.MRANGE` GROUPBY/REDUCE kết hợp AGGREGATION giải quyết những chiều tổng hợp nào?

**Gợi ý đáp án:** (1) Không, kiểm tra command, version/module và ACL trên endpoint thực tế. (2) Dùng nhầm giây thành mili giây; `Instant.toEpochMilli()`. (3) Bốn mẫu vì hai cận bao gồm. (4) Đầu và cuối series theo thứ tự tăng/giảm. (5) Không; chỉ lấy đúng các timestamp liệt kê. (6) Không; lọc mẫu trước khi aggregate. (7) `(30+32)/2 = 31`. (8) Dời gốc bucket, thay cách nhóm mẫu. (9) Không; retention theo max timestamp và key TTL theo đồng hồ. (10) Ngoài cửa sổ retention của max timestamp hiện có. (11) Policy của series so với override từng `TS.ADD`. (12) Hai lần đóng góp có thể được cộng, cần idempotency. (13) `TS.MRANGE`/`TS.QUERYINDEX` với labels và kiểm soát phạm vi. (14) Không backfill tự động; bucket cuối có thể partial, `LATEST` tùy nhu cầu. (15) Rule nhiều key cần cùng slot. (16) TimeSeries cho sample/range/aggregation; Streams cho event, consumer group, ACK/replay. (17) Không; cần kiểm tra freshness/health. (18) Theo thời gian trong mỗi series và theo label giữa các series.

## Tài liệu tham khảo

- [Redis Time series — tổng quan cấu trúc dữ liệu và mô hình sample](https://redis.io/docs/latest/develop/data-types/timeseries/)
- [Redis TS.ADD — timestamp, retention, duplicate policy và lỗi](https://redis.io/docs/latest/commands/ts.add/)
- [Redis TS.CREATE — retention, compression, chunk size và labels](https://redis.io/docs/latest/commands/ts.create/)
- [Redis TS.ALTER — điều chỉnh cấu hình series](https://redis.io/docs/latest/commands/ts.alter/)
- [Redis TS.RANGE — truy vấn khoảng, FILTER, COUNT, AGGREGATION, ALIGN, LATEST](https://redis.io/docs/latest/commands/ts.range/)
- [Redis TS.REVRANGE — truy vấn ngược](https://redis.io/docs/latest/commands/ts.revrange/)
- [Redis TS.GET — lấy sample gần nhất](https://redis.io/docs/latest/commands/ts.get/)
- [Redis TS.INFO — cấu hình và trạng thái series](https://redis.io/docs/latest/commands/ts.info/)
- [Redis TS.MRANGE — truy vấn nhiều series theo labels](https://redis.io/docs/latest/commands/ts.mrange/)
- [Redis TS.QUERYINDEX — tìm series bằng labels](https://redis.io/docs/latest/commands/ts.queryindex/)
- [Redis TS.CREATERULE — quy tắc compaction](https://redis.io/docs/latest/commands/ts.createrule/)
- [Redis TimeSeries configuration — retention và duplicate defaults](https://redis.io/docs/latest/develop/data-types/timeseries/configuration/)
- [Redis TimeSeries development — compaction, retention và dữ liệu đến trễ](https://redis.io/docs/latest/develop/data-types/timeseries/development/)
- [Redis Jedis API — RedisTimeSeriesCommands, tsAdd và tsRange](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/timeseries/RedisTimeSeriesCommands.html)
- [Redis Cluster specification — hash slot và multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis persistence — RDB/AOF và durability](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)

**Ghi nhớ:** `TS.ADD` thêm một mẫu số vào một TimeSeries ở timestamp **mili giây**, còn `TS.RANGE` lấy các mẫu trong khoảng **bao gồm hai cận** theo timestamp và có thể lọc/tổng hợp theo bucket. Để sử dụng đúng, phải xác định **ý nghĩa timestamp, đơn vị đo, duplicate policy, retention, giới hạn truy vấn, labels và compaction**; đồng thời bảo vệ tính đúng đắn khi producer retry, dữ liệu đến trễ, cluster/failover và sự khác nhau giữa dữ liệu đo theo thời gian với event log hoặc sổ cái giao dịch.
