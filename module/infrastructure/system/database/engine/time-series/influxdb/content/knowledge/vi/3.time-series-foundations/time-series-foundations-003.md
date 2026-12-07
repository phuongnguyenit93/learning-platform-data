# Độ chính xác giây, mili giây, micro giây và nano giây trong InfluxDB

> **Chương:** Nền tảng thời gian. **Phạm vi thực hành:** InfluxDB 3 Core, cùng những khác biệt thiết yếu của API InfluxDB 1.x và 2.x. Bài tập sử dụng line protocol, CLI và HTTP API trên máy chủ thử nghiệm `http://localhost:8181`. Những giới hạn và cờ API phải được kiểm tra theo **đúng phiên bản và edition** đang triển khai.

Trong hệ thống giám sát máy chủ, cảm biến công nghiệp hoặc nhật ký sự kiện, timestamp quyết định một mẫu dữ liệu thuộc **thời điểm nào**. Hai điểm có cùng nhiệt độ nhưng khác nhau 1 mili giây có thể là hai lần đo riêng biệt; ngược lại, gửi sai đơn vị timestamp có thể đẩy cả loạt metrics về năm 1970 hoặc làm server từ chối ghi. Vì thế, phân biệt **giây (s)**, **mili giây (ms)**, **micro giây (µs/us)** và **nano giây (ns)** là điều kiện đầu tiên để thu thập và truy vấn InfluxDB chính xác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt timestamp Unix, múi giờ, **độ phân giải timestamp**, độ chính xác của đồng hồ và chu kỳ lấy mẫu.
2. Chuyển đổi có kiểm soát giữa `s`, `ms`, `µs` và `ns` mà không làm mất phần thời gian thập phân hoặc tràn số.
3. Đọc đúng timestamp trong **line protocol** và chỉ định `precision` khi ghi dữ liệu vào InfluxDB 1.x, 2.x hoặc 3 Core.
4. Giải thích cách InfluxDB 3 Core tự phát hiện đơn vị theo độ lớn timestamp và trường hợp cần **bắt buộc chỉ định đơn vị rõ ràng**.
5. Truy vấn, kiểm tra, khắc phục dữ liệu sai thời gian; lựa chọn độ phân giải phù hợp với metrics, cảm biến và sự kiện có tần suất cao.

## 2. Timestamp là một thời điểm, đơn vị chỉ là cách biểu diễn

### 2.1. Unix epoch và UTC

**Unix epoch** là mốc **1970-01-01T00:00:00Z**. Một Unix timestamp là lượng thời gian kể từ mốc đó, thể hiện bằng số nguyên với một đơn vị đã quy ước. Cùng một thời điểm có thể có bốn giá trị nguyên khác nhau tùy chọn đơn vị.

Ví dụ, thời điểm cố định **2025-01-01T00:00:00Z** tương ứng:

| Đơn vị | Ký hiệu | Một đơn vị bằng | Unix timestamp của cùng một thời điểm | Số chữ số thường gặp quanh năm 2025 |
| --- | --- | --- | --- | --- |
| Giây | `s` | `1 s` | `1735689600` | 10 |
| Mili giây | `ms` | `10⁻³ s` = 1/1.000 giây | `1735689600000` | 13 |
| Micro giây | `µs` hoặc `us` | `10⁻⁶ s` = 1/1.000.000 giây | `1735689600000000` | 16 |
| Nano giây | `ns` | `10⁻⁹ s` = 1/1.000.000.000 giây | `1735689600000000000` | 19 |

Lưu ý: số chữ số chỉ là **mẹo nhận biết trong khoảng thời gian hiện đại**, không phải định nghĩa đơn vị. Các timestamp gần 1970, trong tương lai xa hoặc trước Unix epoch không theo bảng 10/13/16/19 chữ số này.

Với hai đơn vị liên tiếp:

~~~text
1 giây (s)         = 1 000 mili giây (ms)
1 mili giây (ms)   = 1 000 micro giây (µs)
1 micro giây (µs)  = 1 000 nano giây (ns)

1 giây             = 1 000 000 000 nano giây
~~~

**Múi giờ không đổi timestamp Unix của một thời điểm.** Hai cách viết sau biểu diễn cùng một thời điểm:

~~~text
2025-01-01T00:00:00Z       # UTC
2025-01-01T07:00:00+07:00  # Việt Nam, UTC+07:00

Unix seconds: 1735689600  # giống nhau
~~~

`Z` nghĩa là UTC. Nếu dữ liệu đến từ thiết bị ghi “2025-01-01 07:00:00” mà **không kèm múi giờ**, phải biết thiết bị dùng UTC hay giờ địa phương trước khi chuyển sang epoch; thêm chữ `Z` một cách tùy tiện có thể lệch 7 giờ. Khi lưu log, phát sự kiện, đồng bộ nhiều site, nên chuẩn hóa thời điểm về UTC và chỉ đổi múi giờ ở lớp hiển thị.

### 2.2. Độ phân giải, độ chính xác và tần suất lấy mẫu là ba thứ khác nhau

| Thuật ngữ | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Độ phân giải (precision/resolution) timestamp** | Có thể biểu diễn bước thời gian nhỏ đến đâu? | 1 s, 1 ms, 1 µs, 1 ns |
| **Độ chính xác đồng hồ (accuracy)** | Thời điểm ghi sát thời gian thực bao nhiêu? | Đồng hồ cảm biến lệch thực tế ±50 ms |
| **Chu kỳ/tần suất lấy mẫu** | Bao lâu lấy một giá trị? | Mỗi 10 s hoặc 100 mẫu/giây |
| **Độ trễ thu thập (ingestion latency)** | Mẫu đến InfluxDB chậm hơn thời điểm đo bao lâu? | Gửi qua mạng sau 300 ms |

Một cảm biến lấy mẫu mỗi 10 giây không “trở nên chính xác đến nano giây” chỉ vì thêm 9 chữ số thập phân `.000000000`. Ngược lại, ứng dụng phát 500 sự kiện/giây có thể mất thông tin thứ tự nếu gán timestamp tròn giây cho mọi sự kiện.

InfluxDB 3 có thể **lưu timestamp ở độ phân giải nano giây**, nhưng độ chính xác thực tế vẫn phụ thuộc nguồn đo, chất lượng đồng hồ, cách tạo timestamp và cách đồng bộ thời gian. Precision biểu diễn không thay thế việc đồng bộ NTP/PTP khi hệ thống yêu cầu so sánh chính xác giữa các máy.

## 3. Chuyển đổi giữa s, ms, µs và ns

### 3.1. Công thức chuyển đổi

Với `T_ns` là số nano giây kể từ Unix epoch:

~~~text
T_ns = T_us × 1 000
T_ns = T_ms × 1 000 000
T_ns = T_s  × 1 000 000 000
~~~

Khi chuyển từ đơn vị **thô sang mịn** (s → ms → µs → ns), nhân với 1.000 mỗi bước. Khi chuyển từ đơn vị **mịn sang thô**, chia 1.000 mỗi bước và quyết định rõ quy tắc **làm tròn, cắt phần dư hoặc lấy floor**.

Ví dụ thời điểm có phần lẻ:

~~~text
2025-01-01T00:00:00.123456789Z
~~~

| Biểu diễn | Timestamp | Phần thời gian giữ lại |
| --- | --- | --- |
| Giây nguyên | `1735689600` | `.000000000` |
| Mili giây nguyên | `1735689600123` | `.123000000` |
| Micro giây nguyên | `1735689600123456` | `.123456000` |
| Nano giây nguyên | `1735689600123456789` | `.123456789` |

Bảng minh họa cách **bỏ phần nhỏ hơn độ phân giải đích**; nó không khẳng định mọi SDK đều tự động cắt theo cùng quy tắc. Một số thư viện làm tròn đến đơn vị gần nhất. Nếu ứng dụng yêu cầu tính ổn định và tái lập, phải định nghĩa quy tắc chuyển đổi trong pipeline và thử các tình huống sát ranh giới.

Nếu hai thiết bị báo `00:00:00.123400000Z` và `00:00:00.123900000Z` thì:

- Khi biểu diễn bằng **mili giây nguyên theo cách bỏ phần dư**, cả hai thành `00:00:00.123Z`.
- Khi biểu diễn bằng **micro giây**, chúng lần lượt là `00:00:00.123400Z` và `00:00:00.123900Z`.
- Trong cùng table, nếu cả hai điểm có **cùng tag set** sau khi lượng tử hóa thời gian, chúng có thể trùng định danh điểm. Vì thế chọn đơn vị quá thô có hậu quả về tính toàn vẹn dữ liệu, không chỉ thẩm mỹ.

### 3.2. Đừng dùng số thực để vận chuyển nano giây

Timestamp nano giây hiện đại thường gần `1,7 × 10¹⁸`. Đây là số nguyên 64 bit và vượt giá trị nguyên chính xác tối đa của kiểu `Number` trong JavaScript (`2^53 - 1 = 9007199254740991`). Nếu làm tròn thầm lặng, khoảng cách 1 ns giữa hai sự kiện có thể biến mất.

Ví dụ trong JavaScript/Node.js:

~~~javascript
// Date.now(): mili giây, kiểu Number; phù hợp khi hệ thống chỉ cần ms.
const epochMs = Date.now();

// Nếu nhận epoch nanosecond, giữ ở string hoặc BigInt.
const epochNs = BigInt("1735689600123456789");
const epochMsFromNs = epochNs / 1_000_000n; // 1735689600123n

// JSON không tự serialize BigInt. Chuyển thành chuỗi khi truyền API.
const payload = JSON.stringify({ timestamp_ns: epochNs.toString() });
~~~

Còn trong Python, `time.time_ns()` trả về số nguyên nanosecond, tiện cho việc giữ nguyên dữ liệu thời gian khi timestamp lấy từ đồng hồ của hệ điều hành:

~~~python
import time

observed_at_ns = time.time_ns()
observed_at_ms = observed_at_ns // 1_000_000
print(observed_at_ns, observed_at_ms)
~~~

Lưu ý `time.time_ns()` cung cấp cách biểu diễn nguyên ns; độ chính xác của đồng hồ thực tế vẫn tùy hệ điều hành và phần cứng. `datetime` tiêu chuẩn Python thể hiện phần giây lẻ đến **micro giây**; đừng dùng nó để định dạng 9 chữ số nano giây mà không có logic bổ sung.

### 3.3. Giới hạn miền giá trị

Các cột timestamp của InfluxDB 3 dựa trên biểu diễn nanosecond có giới hạn kiểu số nguyên 64 bit. Dải thông dụng tương ứng xấp xỉ **1677-09-21 đến 2262-04-11**. Thời gian lịch sử trước khoảng này hoặc thời điểm sau khoảng này có thể không thể mã hóa thành Unix nanosecond timestamp trong cột `time`; hãy xử lý bằng mô hình dữ liệu khác nếu bài toán cần các niên đại đó.

Đối với timestamp trước 1970, giá trị Unix có thể **âm**. Phép chia số âm để lấy bucket theo thời gian cần quy ước rõ (floor hay truncate về 0). Đặc biệt, không nên dựa vào tự phát hiện đơn vị khi gửi timestamp âm hoặc có độ lớn bất thường: hãy chỉ định `precision` rõ ràng.

## 4. Timestamp trong line protocol của InfluxDB

Line protocol là định dạng văn bản để ghi point. Trong InfluxDB 3, tên measurement kiểu cũ được gọi là **table**; nội dung line protocol vẫn có cấu trúc:

~~~text
<table>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [<unix_timestamp>]
~~~

Một điểm của cảm biến:

~~~text
environment,site=plant-a,device=s01 temp_c=25.3,humidity_pct=62.0 1735689600123456789
~~~

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Table | `environment` | Bảng lưu mẫu dữ liệu |
| Tags | `site=plant-a,device=s01` | Khu vực và nguồn gửi |
| Fields | `temp_c=25.3,humidity_pct=62.0` | Hai giá trị được đo |
| Timestamp | `1735689600123456789` | `2025-01-01T00:00:00.123456789Z`, **nếu** đơn vị là ns |

**Timestamp trong line protocol là số nguyên**, không ghi chuỗi RFC3339 trực tiếp vào vị trí timestamp. Một timestamp khác đơn vị phải kèm `precision` tương ứng ở **write API** hoặc cấu hình client. Hãy phân biệt timestamp số ở cuối dòng với giá trị field kiểu integer (field integer có hậu tố `i`, ví dụ `sample_count=7i`).

Nếu bỏ phần timestamp ở cuối:

~~~text
environment,site=plant-a,device=s01 temp_c=25.3
~~~

InfluxDB sẽ dùng **thời gian của máy chủ khi nhận/ghi điểm**. Cách này hợp lý với một số metrics không cần bảo toàn thời gian nguồn, nhưng dễ làm sai trục thời gian của sự kiện gửi trễ, batch dữ liệu cũ hoặc bản tin phát lại. Đối với dữ liệu cảm biến, nên gửi *thời điểm đo thực tế* nếu nguồn có đồng hồ đáng tin.

## 5. Đơn vị timestamp tùy API và phiên bản InfluxDB

Một lỗi đặc biệt nguy hiểm khi chuyển từ InfluxDB 1.x/2.x sang 3 Core là tưởng rằng API nào cũng đọc đơn vị timestamp như nhau.

| API ghi | Mặc định nếu không chỉ rõ `precision` | Giây | Mili giây | Micro giây | Nano giây |
| --- | --- | --- | --- | --- | --- |
| **v1 compatible:** `POST /write` | `ns` | `precision=s` | `precision=ms` | `precision=u` hoặc `µ` | `precision=ns` |
| **v2 compatible:** `POST /api/v2/write` | `ns` | `precision=s` | `precision=ms` | `precision=us` | `precision=ns` |
| **InfluxDB 3 Core v3:** `POST /api/v3/write_lp` | `auto` | `precision=second` | `precision=millisecond` | `precision=microsecond` | `precision=nanosecond` |

Bảng trên mô tả **endpoint do InfluxDB 3 Core cung cấp** để tương thích thế hệ cũ. InfluxDB 1.x gốc và InfluxDB 2.x gốc cũng dùng mặc định ns cho các write endpoint tương ứng. Một SDK hoặc agent như Telegraf có thể đặt mặc định riêng và chuyển đơn vị trước khi gọi API; hãy kiểm tra cấu hình của client.

Chú ý hai điểm thường gặp:

- `precision=u` ở endpoint v1 và `precision=us` ở v2 là viết tắt của **micro giây**; API v3 dùng chữ `microsecond`. Không nhầm `m` (phút trong một số API v1) với `ms` (mili giây).
- CLI riêng `influxdb3 write` của Core dùng giá trị rút gọn `--precision s`, `ms`, `us`, `ns`, **khác** với tham số chữ đầy đủ trong HTTP v3.

### 5.1. Auto precision của InfluxDB 3 Core

Với `/api/v3/write_lp`, khi bỏ `precision` hoặc gửi `precision=auto`, InfluxDB 3 Core dựa vào **độ lớn số timestamp** để suy ra đơn vị. Tài liệu chính thức mô tả các ngưỡng:

| Giá trị số timestamp | Suy đoán của auto | Hệ số quy đổi sang ns |
| --- | --- | --- |
| `timestamp < 5 × 10⁹` | Giây | × 1.000.000.000 |
| `5 × 10⁹ ≤ timestamp < 5 × 10¹²` | Mili giây | × 1.000.000 |
| `5 × 10¹² ≤ timestamp < 5 × 10¹⁵` | Micro giây | × 1.000 |
| `timestamp ≥ 5 × 10¹⁵` | Nano giây | × 1 |

Những mức này giúp auto nhận đúng các **số epoch dương hiện đại** phổ biến. Tuy vậy, chúng không phải cách xác định tuyệt đối: một số epoch quá cũ/quá xa, timestamp âm hay giá trị thử nghiệm nhỏ có thể bị hiểu sai. **Khuyến nghị cho pipeline nghiêm túc: gắn precision tường minh, không dựa vào đoán số chữ số.**

Ví dụ cùng một số `1735689600000`:

- Gửi vào `/api/v3/write_lp` với mặc định `auto` → được suy ra là **ms** → `2025-01-01T00:00:00Z`.
- Gửi vào `/api/v2/write` **không** đặt `precision` → được hiểu là **ns** → `1970-01-01T00:28:55.689600Z`.

Sai khác này không phải lỗi ở câu SQL truy vấn: dữ liệu đã được gắn **thời điểm khác** ngay từ lúc ghi. Chỉ sửa định dạng kết quả truy vấn không thể khôi phục timestamp đúng; phải xây lại các điểm từ timestamp nguồn và ghi lại đúng đơn vị.

### 5.2. Cách phòng sai đơn vị trong thiết kế API

Mỗi hệ thống gửi dữ liệu nên ghi rõ *hợp đồng timestamp*, ví dụ:

~~~text
field/event_time_ns: Unix epoch integer, nanosecond, UTC
HTTP write endpoint: /api/v3/write_lp
precision query parameter: nanosecond
Clock source: synchronized UTC clock at sensor gateway
Policy: preserve event_time_ns on retries and batch resend
~~~

Đặt tên biến như `epoch_ms`, `event_time_us`, `observed_at_ns` và gắn unit trong schema/contract. Nếu một batch chứa nhiều nguồn có các đơn vị khác nhau, **chuẩn hóa về một đơn vị duy nhất trước khi ghi** hoặc tách batch/request tương ứng; không gộp ngẫu nhiên các đơn vị và trông chờ `auto` phát hiện.

## 6. Thực hành InfluxDB 3 Core: ghi bốn đơn vị, kiểm chứng cùng một thời điểm

Thực hành sau dùng **Bash**, `curl`, CLI `influxdb3`, một server InfluxDB 3 Core đang chạy tại `http://localhost:8181` và token có quyền tạo database/ghi/truy vấn. Mỗi request chứa **một điểm**. Tên database thử nghiệm là `precision_lab`; nếu phiên Core đã đạt giới hạn số database hoặc tên đã tồn tại, chọn một database thử nghiệm có quyền quản lý phù hợp, không xóa dữ liệu của người khác.

### Bước 1. Tạo database thử nghiệm

~~~bash
# INFLUX_TOKEN đã được cung cấp qua biến môi trường an toàn trên máy bạn.
influxdb3 create database \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  precision_lab
~~~

InfluxDB 3 Core tự tạo table khi ghi line protocol (schema `implicit`). Lab dùng thời điểm **cố định 2025-01-01** để so sánh số epoch, vì vậy database thử nghiệm cần giữ được dữ liệu lịch sử. Không đặt retention ngắn cho lab này; khi không cấu hình retention lúc tạo database ở Core, dữ liệu mặc định không hết hạn. Nếu Core đang dùng retention khác thì hãy chọn thời gian mới tương ứng và tính lại epoch.

### Bước 2. Ghi bốn giá trị tương ứng cùng một giây UTC

~~~bash
# 1. GIÂY: 10 chữ số
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=precision_lab&precision=second" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'precision_demo,unit=s temperature_c=25.0 1735689600'

# 2. MILI GIÂY: 13 chữ số
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=precision_lab&precision=millisecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'precision_demo,unit=ms temperature_c=25.1 1735689600000'

# 3. MICRO GIÂY: 16 chữ số
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=precision_lab&precision=microsecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'precision_demo,unit=us temperature_c=25.2 1735689600000000'

# 4. NANO GIÂY: 19 chữ số
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=precision_lab&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain" \
  --data-binary 'precision_demo,unit=ns temperature_c=25.3 1735689600000000000'
~~~

Phải dùng **bốn request** vì mỗi request có một giá trị `precision`. Tag `unit` cố ý khác nhau, giúp bốn điểm có định danh khác nhau trong cùng table dù timestamp trùng. Khi viết ứng dụng thật, tag là thuộc tính dữ liệu nghiệp vụ; không cần lưu tag `unit` nếu pipeline đã chuẩn hóa và không cần dùng nó để phân tích.

### Bước 3. Truy vấn SQL kiểm tra kết quả

~~~bash
influxdb3 query \
  --host http://localhost:8181 \
  --token "$INFLUX_TOKEN" \
  --database precision_lab \
  "SELECT unit, time, temperature_c
   FROM precision_demo
   WHERE time >= '2025-01-01T00:00:00Z'
     AND time <  '2025-01-01T00:00:01Z'
   ORDER BY unit"
~~~

**Kết quả kỳ vọng về ý nghĩa** (cách in timestamp có thể khác theo định dạng CLI):

| unit | time UTC | temperature_c |
| --- | --- | --- |
| `ms` | `2025-01-01T00:00:00Z` | 25.1 |
| `ns` | `2025-01-01T00:00:00Z` | 25.3 |
| `s` | `2025-01-01T00:00:00Z` | 25.0 |
| `us` | `2025-01-01T00:00:00Z` | 25.2 |

Toàn bộ có **cùng thời điểm**, bất chấp chiều dài số epoch khác nhau. Đây là kết quả của việc API quy đổi về đơn vị timestamp nội bộ trước khi lưu.

Với **InfluxQL** trên InfluxDB 3 Core, cùng cửa sổ thời gian có thể truy vấn bằng:

~~~sql
SELECT "temperature_c"
FROM "precision_demo"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:00:01Z'
ORDER BY time ASC;
~~~

Khi gửi qua CLI, thêm `--language influxql`. Câu truy vấn mẫu này dùng timestamp RFC3339 trong `WHERE`; nếu dùng **số epoch** trong biểu thức InfluxQL, cần biết quy tắc literal của InfluxQL (số nguyên trần mang ý nghĩa nanosecond; có thể dùng đơn vị thời lượng trong cú pháp InfluxQL). Đừng bê số epoch giây từ API ghi sang câu InfluxQL mà bỏ qua đơn vị.

### Bước 4. Kiểm chứng bằng hàm SQL theo từng đơn vị

Các hàm DataFusion SQL của InfluxDB 3 Core có thể chuyển số epoch nguyên theo đơn vị thành timestamp, tránh suy đoán:

~~~sql
SELECT
  to_timestamp_seconds(1735689600) AS from_seconds,
  to_timestamp_millis(1735689600000) AS from_millis,
  to_timestamp_micros(1735689600000000) AS from_micros,
  to_timestamp_nanos(1735689600000000000) AS from_nanos;
~~~

Kết quả của cả bốn biểu thức phải tương ứng **2025-01-01T00:00:00Z**. Hàm `to_timestamp` đơn thuần đọc input integer theo **nanosecond** trong InfluxDB 3 Core; khi cần chủ đích giây hoặc mili giây, sử dụng hàm có hậu tố đơn vị để code tự giải thích.

## 7. Truy vấn thời gian: lọc ranh giới, nhóm cửa sổ và xuất kết quả

### 7.1. Dùng khoảng nửa mở [start, end)

Với dashboard, batch processing và phân trang theo thời gian, viết:

~~~sql
SELECT time, unit, temperature_c
FROM precision_demo
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
ORDER BY time;
~~~

Khoảng **bao gồm đầu, loại trừ cuối** giúp ghép cửa sổ kế tiếp `[00:01:00, 00:02:00)` mà không đếm trùng điểm đúng 00:01:00. Với timestamps có ns, đừng lấy mốc cuối bằng `23:59:59` rồi cộng “0,999...” vì dễ bỏ sót dữ liệu có phần lẻ; hãy dùng ranh giới đầu của khoảng tiếp theo.

### 7.2. Gom nhóm không thay đổi dữ liệu gốc

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 second', time) AS second_start,
  AVG(temperature_c) AS mean_temperature_c,
  COUNT(*) AS sample_count
FROM precision_demo
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:01:00Z'
GROUP BY 1
ORDER BY second_start;
~~~

`DATE_BIN(INTERVAL '1 second', time)` gộp các timestamp vào những bucket 1 giây **trong kết quả truy vấn**. Điều này không tự giảm độ phân giải hay xóa các nano giây đã lưu trong các điểm gốc. Để lưu dữ liệu tổng hợp lâu dài phải thiết kế pipeline/downsampling riêng; nó không phát sinh chỉ từ câu `SELECT` trên.

### 7.3. “Epoch output” không phải “write precision”

Trong API truy vấn tương thích InfluxQL v1 (`/query`), tham số `epoch=s`, `epoch=ms`, `epoch=u`, `epoch=ns` có thể dùng để **trả timestamp dưới dạng số** theo độ phân giải được chọn thay vì RFC3339. Đây là **tùy chọn biểu diễn kết quả trả về**, không đổi timestamp đã lưu và không phải tham số `precision` của endpoint ghi.

Khi nhận kết quả JSON/CSV, nên ghi rõ timezone/đơn vị của timestamp trả về. Nếu chuyển thành epoch ns để gửi JavaScript, đừng để hệ thống JSON tự diễn giải thành `Number` thiếu chính xác; có thể chuyển về chuỗi nguyên hoặc dạng RFC3339 ở biên hệ thống.

## 8. Chọn độ phân giải phù hợp cho metrics, cảm biến và sự kiện

| Bài toán | Độ phân giải thường cân nhắc | Lý do và điều kiện |
| --- | --- | --- |
| Metrics CPU/RAM mỗi 10–60 giây | `s` hoặc `ms` | Mẫu thưa; ưu tiên độ thô nhất vẫn tách được các điểm |
| Nhiệt độ/độ ẩm gửi mỗi giây | `s` hoặc `ms` | Nếu một thiết bị có thể ghi nhiều lần trong cùng giây, cần ms hoặc hơn |
| Telemetry máy móc 100–1.000 mẫu/giây | `ms` hoặc `µs` | Bảo toàn khoảng cách giữa các mẫu; 1.000 mẫu/giây có bước danh nghĩa 1 ms |
| Giao dịch, span, sự kiện rất ngắn | `µs` hoặc `ns` | Chỉ chọn khi clock, SDK và pipeline thực sự phân biệt được |
| Log ứng dụng từ JavaScript `Date.now()` | `ms` | `Date.now()` vốn trả millis; nhân ×1.000.000 không tạo dữ liệu nanosecond thực |
| Event được đệm và gửi sau nhiều giờ | Độ phân giải của **event_time gốc** | Ghi thời điểm phát sinh, không thay bằng thời điểm nhận batch |

Quy tắc chọn: **dùng độ phân giải thô nhất còn giữ được thông tin cần thiết**. InfluxData cũng khuyến nghị chọn precision thô nhất phù hợp để tối ưu ingest. Tuy vậy, không cố làm thô đến mức các lần ghi của cùng series trùng timestamp.

Trong InfluxDB 3 Core, điểm được xác định bởi **table + tag set + timestamp**. Nếu lặp cùng một khóa định danh và ghi field chồng lấp, giá trị field cuối cùng được giữ **không được bảo đảm**. Đây là lý do cần tránh lượng tử hóa quá thô, dùng timestamp không đổi cho nhiều sự kiện, hoặc dựa vào việc ghi đè để cập nhật trạng thái. Với event có thể xuất hiện cùng ns trên một nguồn, thiết kế thêm định danh sự kiện vào schema/tag thích hợp hoặc bảo đảm thời điểm/định danh là duy nhất theo nhu cầu nghiệp vụ.

### Kết nối với Telegraf và dữ liệu thực tế

Telegraf thu thập metrics qua input plugin rồi xuất đến InfluxDB bằng các output plugin tương thích phiên bản; cấu hình timestamp precision có thể phụ thuộc **plugin và phiên bản Telegraf**. Khi tích hợp, xác định rõ:

1. Mẫu được timestamp bởi ứng dụng/cảm biến, Telegraf hay InfluxDB?
2. Telegraf xuất timestamp theo đơn vị nào, và endpoint nhận của InfluxDB kỳ vọng `precision` nào?
3. Khi retry/buffer, timestamp có giữ nguyên thời điểm đo hay bị thay thành thời điểm gửi lại?
4. Đồng hồ của agent và cảm biến có đồng bộ UTC/NTP không?

Kiểm tra các câu hỏi này bằng **một mẫu có epoch đã biết** trước khi bật lưu lượng lớn. Khi cảnh báo như “nhiệt độ vượt ngưỡng liên tiếp trong 30 giây”, timestamp sai đơn vị hoặc lệch đồng hồ có thể khiến cửa sổ lọc sai, dù giá trị nhiệt độ hoàn toàn đúng.

## 9. Xử lý sự cố khi timestamp không xuất hiện đúng

| Triệu chứng | Nguyên nhân hay gặp | Cách xác minh và khắc phục |
| --- | --- | --- |
| Dữ liệu hiển thị khoảng năm **1970** | Epoch `ms` hoặc `s` bị hiểu là `ns` | Kiểm tra URL write, `precision`, số epoch ban đầu; ghi lại đúng đơn vị |
| Dữ liệu bị đẩy quá xa tương lai hoặc bị từ chối | Epoch `ns` bị hiểu là `s`/`ms`; tràn miền timestamp | Kiểm tra giá trị gốc và đơn vị trước khi nhân/chia |
| Dashboard thiếu dữ liệu mới | Timestamp nằm ngoài `WHERE time ...`, sai múi giờ, hoặc dữ liệu gửi trễ | Truy vấn một cửa sổ đủ nhỏ quanh **event time** đã biết; so UTC với giờ nguồn |
| Nhiều sự kiện “biến mất” khi làm tròn về s | Nhiều điểm cùng table/tags/timestamp → va chạm định danh | Chọn precision đủ mịn hoặc bổ sung định danh theo schema |
| Hai nguồn không cùng trục thời gian | Clock drift, timezone sai, không đồng bộ NTP/PTP | So `event_time` và `received_at`, hiệu chỉnh clock và chuẩn hóa UTC |
| Timestamp ns bị thay đổi vài chữ số cuối trong JSON/JS | Parse 19 chữ số bằng `Number` | Giữ ở string/BigInt, không chuyển qua float |
| Đã đổi `epoch=ms` nhưng dữ liệu vẫn “sai năm” | Tùy chọn `epoch` chỉ đổi **output format** | Sửa precision tại bước ghi và xử lý dữ liệu sai đã lưu |

**Quy trình kiểm tra ngắn**:

~~~text
1. Xác nhận event time thật dưới dạng ISO 8601 + timezone.
2. Lấy đúng số epoch do thiết bị/SDK gửi, giữ nguyên kiểu số.
3. Xác định endpoint và tham số precision thực tế của request.
4. Quy đổi epoch sang UTC một cách độc lập (theo đơn vị khai báo).
5. Truy vấn database bằng khoảng [start, end) quanh thời điểm dự kiến.
6. Đối chiếu tag set, timestamp và số lượng điểm khi nhiều sự kiện trùng giờ.
7. Khi cần sửa dữ liệu: tái nhập từ nguồn gốc đã chuẩn hóa;
   không trông chờ chỉnh định dạng đọc sẽ sửa được thời điểm đã ghi.
~~~

Với InfluxDB 3 Core, một truy vấn có vùng thời gian rộng cũng có thể gặp **giới hạn khoảng truy vấn xấp xỉ 72 giờ** (kể cả truy vấn vùng lịch sử). Đây là giới hạn **độ dài khoảng truy vấn của edition Core**, khác hẳn đơn vị timestamp `s/ms/µs/ns` và retention. Khi kiểm tra dữ liệu lịch sử, sử dụng khoảng nhỏ (ví dụ 1 phút như lab) để không nhầm giới hạn edition với lỗi precision.

## 10. Bài tập tự kiểm tra và đáp án

### Bài 1. Đọc giá trị epoch

Cho `1735689600123`, giả định người gửi xác nhận đơn vị là `ms`. Hãy đổi sang UTC và sang epoch `ns`.

**Đáp án:** `2025-01-01T00:00:00.123Z`; `1735689600123000000` ns. Để chuyển chính xác, nhân **1.000.000**; không lấy giá trị đó rồi nhân thêm 1.000.000.000.

### Bài 2. Nhận biết sai đơn vị

Một bộ ghi InfluxDB 3 Core dùng endpoint `/api/v2/write` nhưng gửi timestamp `1735689600000` mà không có `precision`. Số này sẽ được đọc theo đơn vị nào? Làm sao sửa?

**Đáp án:** Endpoint v2 mặc định **nanosecond**. Số đầu vào vốn là **millisecond**, nên thời gian ghi rơi về năm 1970. Thêm `precision=ms` vào request, hoặc tự chuẩn hóa sang epoch ns trước khi ghi và dùng `precision=ns`. Đối với điểm đã ghi sai, cần tái nhập chính xác từ nguồn.

### Bài 3. Thiết kế cho dữ liệu 2.000 mẫu/giây

Mỗi cảm biến gửi 2.000 mẫu mỗi giây; thiết bị cung cấp thời gian đo có độ phân giải micro giây. Giữa `s`, `ms` và `µs`, nên chọn gì?

**Đáp án gợi ý:** `µs`. Khoảng cách trung bình giữa hai mẫu là 500 µs; đơn vị ms làm các mẫu có thể rơi vào cùng timestamp khi cùng tag set. Với đơn vị µs cần tiếp tục kiểm tra jitter, clock thực tế và khả năng trùng timestamp khi mẫu đến gần nhau hơn độ phân giải nguồn.

### Bài 4. Lọc cửa sổ mà không trùng ranh giới

Viết truy vấn SQL lấy dữ liệu từ 00:00:00.000 đến trước 00:00:01.000 ngày 2025-01-01 UTC, rồi viết khoảng liền sau.

~~~sql
-- Cửa sổ đầu [00:00:00, 00:00:01)
SELECT time, unit, temperature_c
FROM precision_demo
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:00:01Z';

-- Cửa sổ tiếp theo [00:00:01, 00:00:02)
SELECT time, unit, temperature_c
FROM precision_demo
WHERE time >= '2025-01-01T00:00:01Z'
  AND time <  '2025-01-01T00:00:02Z';
~~~

Điểm đúng `00:00:01.000Z` chỉ thuộc cửa sổ thứ hai. Điều này giữ nguyên với thời gian có phần lẻ đến nanosecond.

## 11. Ghi nhớ

- **s ↔ ms ↔ µs ↔ ns:** mỗi bước hơn/kém nhau **1.000 lần**. Epoch phải đi cùng **đơn vị được khai báo**.
- **Timestamp là một thời điểm UTC**; `Z` và một offset giờ địa phương đúng có thể biểu diễn cùng một thời điểm. Precision là độ phân giải biểu diễn, **không phải** độ chính xác đồng hồ.
- Với **InfluxDB 3 Core**, `/api/v3/write_lp` mặc định `precision=auto`; `/write` và `/api/v2/write` mặc định `ns`. Nên chỉ định đơn vị tường minh trong hệ thống sản xuất.
- Đơn vị quá thô có thể gây **va chạm timestamp** ở cùng table và tag set; không dựa vào overwrite để giữ đúng sự kiện.
- Giữ epoch ns dưới dạng **số nguyên chính xác**, tránh chuyển qua floating point/JavaScript `Number`.
- Các phép lọc `[start, end)`, việc đồng bộ đồng hồ và phép kiểm chứng UTC giúp dashboard, cảnh báo và xử lý dữ liệu thời gian hoạt động ổn định.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Write data: bảng precision cho v1, v2 và v3 write APIs](https://docs.influxdata.com/influxdb3/core/write-data/)
2. [InfluxDB 3 Core — v3 write_lp API, precision=auto và các ngưỡng tự phát hiện](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/)
3. [InfluxDB 3 Core — Line protocol: timestamp, cú pháp và khoảng giá trị](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
4. [InfluxDB 3 Core — influxdb3 write CLI và --precision](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/)
5. [InfluxDB 3 Core — SQL time/date functions: to_timestamp_seconds/millis/micros/nanos](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/)
6. [InfluxDB 3 Core — Time and time zones trong InfluxQL](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)
7. [InfluxDB 3 Core — Tạo database và retention](https://docs.influxdata.com/influxdb3/core/admin/databases/create/)
8. [InfluxDB 3 Core — Hướng dẫn tối ưu write precision](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/)

*Tài liệu thực hành nhắm InfluxDB 3 Core; cần đối chiếu lại endpoint, quyền, cách đặt retention và giới hạn của đúng phiên bản/edition đang triển khai trước khi áp dụng cho production.*
