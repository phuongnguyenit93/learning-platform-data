# Timestamp sai precision, sai múi giờ hoặc nằm ngoài khoảng truy vấn

## Mục tiêu và phạm vi

Một điểm dữ liệu có thể được ghi thành công nhưng vẫn xuất hiện ở thời điểm sai, nằm ở năm 1970, nằm trong tương lai rất xa hoặc không xuất hiện trên dashboard. Ba nhóm nguyên nhân thường gặp là:

1. **Sai precision:** giá trị epoch được tạo theo giây, mili giây, micro giây hoặc nano giây nhưng API hiểu theo đơn vị khác.
2. **Sai múi giờ:** thời gian địa phương bị coi là UTC, offset bị cộng/trừ sai, hoặc bộ lọc ngày được tính theo múi giờ khác với người xem.
3. **Sai khoảng truy vấn:** điểm dữ liệu có timestamp hợp lệ nhưng nằm ngoài `WHERE`, `range()`, time picker, khoảng mặc định hoặc thời gian lưu giữ.

Bài học này hướng dẫn chẩn đoán từ giá trị thời gian ở nguồn, qua line protocol và write API, đến dữ liệu đã lưu và bộ lọc truy vấn. Phạm vi bao gồm InfluxDB 1.x, 2.x và 3.x; cần ghi đúng sản phẩm, phiên bản và edition vì quy tắc precision/API có khác biệt.

## 1. Hiểu timestamp trước khi sửa dữ liệu

InfluxDB lưu thời gian của điểm dữ liệu dưới dạng Unix epoch: số đơn vị thời gian tính từ 00:00:00 UTC ngày 1/1/1970. Timestamp trong line protocol là số nguyên; đơn vị của số nguyên phải được hiểu theo precision mà write API nhận.

| Đơn vị | Ký hiệu thường gặp | Một giây bằng | Độ dài epoch hiện nay thường thấy |
|---|---|---:|---:|
| Giây | s | 1 | 10 chữ số |
| Mili giây | ms | 1.000 | 13 chữ số |
| Micro giây | us hoặc µs | 1.000.000 | 16 chữ số |
| Nano giây | ns | 1.000.000.000 | 19 chữ số |

Số chữ số chỉ là dấu hiệu kiểm tra nhanh, không phải cách xác định precision đáng tin cậy cho mọi thời điểm. Hãy xác nhận từ kiểu dữ liệu và hợp đồng của ứng dụng gửi dữ liệu.

Ví dụ, cùng một thời điểm:

- 2024-01-01 02:00:00 UTC
- 2024-01-01 09:00:00 tại Việt Nam (UTC+07:00)
- Epoch giây: `1704074400`
- Epoch mili giây: `1704074400000`
- Epoch micro giây: `1704074400000000`
- Epoch nano giây: `1704074400000000000`

InfluxDB chuẩn hóa timestamp lưu trữ nội bộ về nano giây. Việc gửi giá trị ở precision mili giây không tạo ra độ chính xác nano giây mới; nó chỉ biểu diễn một thời điểm có độ phân giải mili giây trong hệ thống lưu trữ có đơn vị nano giây ([line protocol v2](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/), [write API v3](https://docs.influxdata.com/influxdb3/core/api/write-data/)).

### 1.1. Nhận biết lỗi do nhầm đơn vị

Giả sử ứng dụng tạo timestamp mili giây `1704074400000` nhưng gửi lên endpoint mặc định hiểu nano giây. InfluxDB sẽ coi đó là 1.704.074.400.000 nano giây, tương ứng khoảng 28 phút sau Unix epoch, tức năm 1970, thay vì ngày 1/1/2024.

Nếu giá trị mili giây lại được hiểu là giây, timestamp có thể vượt khỏi miền thời gian biểu diễn được và bị từ chối hoặc gây lỗi khi xử lý.

Các dấu hiệu thường gặp:

- Điểm mới ghi bỗng nằm gần năm 1970: thường là mili giây/micro giây bị hiểu thành nano giây.
- Điểm nằm xa trong tương lai hoặc vượt giới hạn timestamp: thường là giây bị hiểu thành mili giây/nano giây, hoặc nano giây bị hiểu thành mili giây.
- Timestamp cùng nguồn có lúc đúng, lúc sai: producer thay đổi kiểu dữ liệu, SDK hoặc precision giữa các phiên bản; một batch có dữ liệu từ nhiều nguồn.
- Timestamp mất phần lẻ: ứng dụng đã làm tròn về giây/mili giây trước khi gửi; InfluxDB không thể phục hồi phần precision đã mất.

Với timestamp nano giây dạng signed 64-bit, miền biểu diễn xấp xỉ từ 1677-09-21 đến 2262-04-11 UTC. Nếu kết quả sau khi quy đổi nằm ngoài miền này, kiểm tra precision và overflow trước khi điều tra query ([InfluxQL time syntax](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)).

## 2. Kiểm tra precision theo write API và thế hệ InfluxDB

Không có một quy tắc mặc định chung cho mọi endpoint. Cần đối chiếu đúng path, tham số `precision` và định dạng timestamp trong từng request.

| Sản phẩm/endpoint | Precision mặc định | Giá trị precision thường dùng |
|---|---|---|
| InfluxDB 1.x `POST /write` | Nano giây | `n`, `u`, `ms`, `s`, `m`, `h` |
| InfluxDB 2.x `POST /api/v2/write` | Nano giây | `ns`, `us`, `ms`, `s` |
| InfluxDB 3 `POST /api/v3/write_lp` | `auto` (đoán theo độ lớn) | `second`, `millisecond`, `microsecond`, `nanosecond` |
| InfluxDB 3 compatibility `/write` | Theo API v1, mặc định nano giây | Dùng quy ước v1 |
| InfluxDB 3 compatibility `/api/v2/write` | Theo API v2, mặc định nano giây | Dùng quy ước v2 |

InfluxDB 1.x và 2.x không tự suy đoán đơn vị từ độ dài timestamp: nếu không chỉ định precision, chúng giả định nano giây. InfluxDB 3 Core có auto detection trên native write endpoint; tài liệu hiện hành mô tả ngưỡng suy đoán theo magnitude: nhỏ hơn `5e9` là giây, nhỏ hơn `5e12` là mili giây, nhỏ hơn `5e15` là micro giây, còn lại là nano giây. Với tích hợp cần kết quả ổn định, hãy truyền precision tường minh và không dựa vào suy đoán tự động, nhất là khi batch có nhiều producer hoặc dữ liệu lịch sử ([bảng precision và auto detection v3](https://docs.influxdata.com/influxdb3/core/api/write-data/)).

### 2.1. Ví dụ ghi dữ liệu đúng precision

Dòng line protocol dưới đây có timestamp mili giây:

```text
temperature,site=hcmc value=29.5 1704074400000
```

InfluxDB 1.x:

```bash
curl --request POST \
  'http://localhost:8086/write?db=metrics&precision=ms' \
  --header 'Content-Type: text/plain' \
  --data-binary 'temperature,site=hcmc value=29.5 1704074400000'
```

InfluxDB 2.x:

```bash
curl --request POST \
  'http://localhost:8086/api/v2/write?org=ORG&bucket=metrics&precision=ms' \
  --header 'Authorization: Token <TOKEN>' \
  --header 'Content-Type: text/plain' \
  --data-binary 'temperature,site=hcmc value=29.5 1704074400000'
```

InfluxDB 3 Core native API:

```bash
curl --request POST \
  'http://localhost:8181/api/v3/write_lp?db=metrics&precision=millisecond' \
  --header 'Authorization: Bearer <TOKEN>' \
  --header 'Content-Type: text/plain' \
  --data-binary 'temperature,site=hcmc value=29.5 1704074400000'
```

Các ví dụ dùng token giả định; lấy credential từ secret store của môi trường thử nghiệm. Với InfluxDB 3 compatibility endpoint, chọn đúng đơn vị theo hợp đồng v1 hoặc v2 tương ứng. Không thay endpoint mà quên đổi tham số precision.

### 2.2. Không trộn precision trong cùng batch

Một tham số precision áp dụng cho cả request/batch. Không gửi một số dòng theo mili giây và dòng khác theo nano giây trong cùng payload rồi mong server tự nhận biết từng dòng. Chuẩn hóa tại producer hoặc tách thành các request có precision riêng.

Kiểm tra thêm:

- Timestamp là số nguyên, không có dấu phân cách hàng nghìn, dấu phẩy thập phân hoặc ký hiệu khoa học.
- Không truyền chuỗi ngày giờ như thể đó là epoch.
- Không nhân timestamp nhiều lần qua các lớp adapter.
- Không lấy epoch mili giây rồi gắn hậu tố `Z` mà không chuyển thành chuỗi RFC3339 thực.
- Không dùng precision cấu hình của query output để suy ra precision của write request.

### 2.3. Lưu ý khi tạo timestamp trong ứng dụng

Một số runtime trả về thời gian ở đơn vị khác nhau:

| Nền tảng | API thường gặp | Đơn vị trả về |
|---|---|---|
| JavaScript | `Date.now()`, `Date.getTime()` | Mili giây |
| Python | `time.time()` | Giây dạng số thực |
| Python | `time.time_ns()` | Nano giây dạng số nguyên |
| Go | `time.Now().UnixNano()` | Nano giây |
| Java | `Instant.toEpochMilli()` | Mili giây |
| Java | `Instant.getEpochSecond()` và `getNano()` | Giây và phần nano giây |

JavaScript `Number` không thể biểu diễn chính xác mọi số nguyên nano giây hiện tại vì timestamp nano giây vượt quá giới hạn integer an toàn. Không tính `Date.now() * 1_000_000` bằng Number rồi giả định các chữ số cuối vẫn chính xác. Có thể dùng BigInt khi cần tạo epoch nano giây:

```javascript
const epochMs = BigInt(Date.now());
const epochNs = epochMs * 1_000_000n;
const line = `temperature,site=hcmc value=29.5 ${epochNs}`;
```

Trong Python, ưu tiên `time.time_ns()` khi cần nano giây. Tránh lấy `datetime.timestamp()` (float), nhân với một tỷ rồi kỳ vọng giữ nguyên nano giây; số thực có thể làm tròn. Nếu nguồn chỉ có mili giây, gửi mili giây cùng precision `ms` thay vì thêm các số 0 để giả tạo độ chính xác.

## 3. Phân biệt UTC với giờ địa phương

InfluxDB làm việc với timestamp tuyệt đối theo UTC. Múi giờ là cách biểu diễn một thời điểm cho con người hoặc quy tắc lịch, không phải một phép cộng/trừ tùy ý lên dữ liệu đã lưu.

Ví dụ cùng một thời điểm:

```text
2024-01-01T02:00:00Z
2024-01-01T09:00:00+07:00
```

Hai chuỗi trên biểu diễn cùng một instant. Khi ghi, hãy gửi timestamp epoch đã được chuyển đổi chính xác hoặc chuỗi thời gian có offset rõ ràng qua lớp ứng dụng/SDK hỗ trợ. Không gửi `2024-01-01 09:00:00` rồi giả định server tự biết đó là giờ Việt Nam. Chuỗi không có offset có thể được hiểu là UTC theo ngữ nghĩa của API/query; hãy tránh timestamp mơ hồ.

### 3.1. Lỗi cộng hoặc trừ offset hai lần

Với múi giờ Việt Nam UTC+07:00:

- Chuyển giờ địa phương sang UTC: trừ 7 giờ.
- Chuyển UTC sang giờ địa phương: cộng 7 giờ.

Nếu thiết bị gửi `09:00+07:00` nhưng ứng dụng lại trừ 7 giờ trước khi gắn offset `+07:00`, thời điểm bị lệch thêm 7 giờ. Nếu dữ liệu đã là UTC mà dashboard lại coi đó là local time rồi chuyển lần nữa, người xem cũng thấy lệch.

Hãy ghi log ba giá trị ở producer: thời gian nguồn, offset/timezone nguồn và instant UTC sau chuyển đổi. Đối chiếu với thời gian hiển thị của một điểm cụ thể, không suy luận từ ảnh dashboard tổng quát.

### 3.2. Chọn múi giờ theo tên IANA

Với nghiệp vụ theo ngày địa phương, dùng tên múi giờ IANA như `Asia/Ho_Chi_Minh`, `Europe/Berlin` hoặc `America/New_York`. Một offset cố định như `-05:00` không thể đại diện cho khu vực có daylight saving time (DST), vì offset có thể thay đổi theo mùa.

Việt Nam hiện dùng UTC+07:00 quanh năm. Tuy nhiên, hệ thống có người dùng ở nhiều quốc gia nên vẫn nên lưu tên timezone của nghiệp vụ, không tự xây dựng quy tắc DST bằng cách cộng một offset cố định.

## 4. Xác minh khoảng thời gian truy vấn

Một điểm đã được ghi đúng vẫn có thể không xuất hiện vì truy vấn chỉ chọn một khoảng khác. Khi chẩn đoán, tách ba giá trị:

- **Event time:** thời điểm sự kiện thực sự xảy ra ở thiết bị/ứng dụng.
- **Ingestion time:** thời điểm InfluxDB nhận điểm.
- **Query time range:** khoảng thời gian mà query hoặc dashboard yêu cầu.

Nếu dữ liệu đến trễ 20 phút nhưng timestamp vẫn là thời điểm sự kiện, query “15 phút gần nhất” có thể không chứa nó. Nếu producer bỏ timestamp, InfluxDB dùng thời gian UTC của host tại lúc ghi; thời gian nhận dữ liệu lúc đó bị dùng thay cho thời gian sự kiện ([line protocol v1](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/), [line protocol v3](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)).

### 4.1. Khoảng nửa mở giúp tránh trùng biên

Với một cửa sổ từ `t0` đến `t1`, cách lọc thường an toàn là:

```text
time >= t0 AND time < t1
```

Khoảng nửa mở bao gồm thời điểm bắt đầu nhưng loại trừ thời điểm kết thúc. Hai cửa sổ liền nhau không lấy trùng điểm ở biên. Nếu dùng `<= t1` cho cửa sổ thứ nhất và `>= t1` cho cửa sổ thứ hai, điểm đúng tại `t1` có thể xuất hiện ở cả hai kết quả.

Các ngôn ngữ truy vấn có quy tắc khác nhau:

| Ngôn ngữ | Cách chỉ định thời gian | Biên khoảng |
|---|---|---|
| InfluxQL | `WHERE time >= ... AND time < ...` | Toán tử do người viết chọn |
| Flux | `range(start: ..., stop: ...)` | start bao gồm, stop loại trừ |
| SQL InfluxDB 3 | `WHERE time >= ... AND time < ...` | Toán tử do người viết chọn |

Đặc biệt, số nguyên trong Flux `range()` được hiểu là Unix timestamp theo **giây**; số nguyên epoch trong InfluxQL mặc định là **nano giây**. Không sao chép một số epoch từ InfluxQL sang Flux mà không đổi đơn vị ([Flux range](https://docs.influxdata.com/flux/v0/stdlib/universe/range/), [InfluxQL time syntax](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)).

### 4.2. Query ví dụ cho từng thế hệ

InfluxQL:

```sql
SELECT "value"
FROM "temperature"
WHERE "site" = 'hcmc'
  AND time >= '2023-12-31T17:00:00Z'
  AND time <  '2024-01-01T17:00:00Z'
ORDER BY time ASC
```

Flux:

```flux
from(bucket: "metrics")
    |> range(
        start: 2023-12-31T17:00:00Z,
        stop: 2024-01-01T17:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "temperature" and r.site == "hcmc"
    )
    |> keep(columns: ["_time", "_value", "site"])
```

SQL trong InfluxDB 3:

```sql
SELECT time, value, site
FROM temperature
WHERE site = 'hcmc'
  AND time >= '2023-12-31T17:00:00Z'
  AND time <  '2024-01-01T17:00:00Z'
ORDER BY time
```

Các truy vấn trên chọn ngày 1/1/2024 theo giờ Việt Nam, tức từ 00:00 ngày 1/1 đến trước 00:00 ngày 2/1 UTC+07. Khi chuyển thành UTC, khoảng đó là 17:00 ngày 31/12/2023 đến trước 17:00 ngày 1/1/2024. Đối với ngày địa phương ở khu vực có DST, hãy tính hai mốc bằng thư viện timezone/IANA thay vì giả định mọi ngày đều dài đúng 24 giờ.

### 4.3. Mặc định truy vấn có thể loại dữ liệu tương lai

- Trong Flux, `range()` mặc định dùng `now()` làm `stop`; điểm có timestamp tương lai không được trả về nếu không đặt stop lớn hơn.
- Trong InfluxQL, truy vấn có `GROUP BY time()` mặc định có upper bound là `now()`; muốn xem dữ liệu tương lai cần chỉ định giới hạn trên rõ ràng.
- Trong SQL, bỏ hoàn toàn điều kiện time có thể quét lượng dữ liệu rất lớn; khi điều tra, dùng khoảng cụ thể hoặc `LIMIT` phù hợp.

Vì vậy, nếu điểm nằm trong tương lai do đồng hồ producer chạy nhanh, query mặc định có thể không thấy nó. Mở rộng khoảng truy vấn tạm thời để xác nhận, sau đó sửa đồng hồ nguồn; không biến việc mở rộng range thành cách che lỗi clock skew ([Flux range](https://docs.influxdata.com/flux/v0/stdlib/universe/range/), [InfluxQL time zone và query range v3](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)).

## 5. Múi giờ trong từng ngôn ngữ truy vấn

### 5.1. InfluxQL: `tz()` thay đổi cách trả timestamp

Mặc định InfluxDB lưu và trả timestamp theo UTC. Mệnh đề `tz('Asia/Ho_Chi_Minh')` gắn offset múi giờ vào timestamp trong kết quả. Nó không tự chuyển các mốc trong `WHERE time ...` từ giờ địa phương sang UTC.

Ví dụ:

```sql
SELECT "value"
FROM "temperature"
WHERE time >= '2023-12-31T17:00:00Z'
  AND time <  '2024-01-01T17:00:00Z'
tz('Asia/Ho_Chi_Minh')
```

Bộ lọc vẫn dùng instant UTC. Mệnh đề `tz()` giúp timestamp trả về hiển thị theo offset địa phương. Nếu đổi `tz()` nhưng giữ nguyên bộ lọc vốn đã lệch, query vẫn chọn sai khoảng ([InfluxQL time zone v1](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/), [InfluxQL time zone v3 Core](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)).

### 5.2. Flux: `location` ảnh hưởng biên cửa sổ

Flux lưu giá trị `_time` theo UTC. Tùy chọn `location` chỉ ảnh hưởng các biên dùng cho windowing, nhất là khi xử lý chuyển đổi giờ mùa hè. Nó không thay đổi timestamp trong cột `_time`.

Ví dụ tạo cửa sổ ngày theo giờ Việt Nam:

```flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "metrics")
    |> range(start: -7d)
    |> filter(fn: (r) => r._measurement == "temperature")
    |> aggregateWindow(every: 1d, fn: mean, createEmpty: false)
```

Hãy kiểm tra phiên bản Flux đang chạy trước khi dùng package/function mới. `timezone.location()` có từ Flux 0.134.0. Nếu query dùng `aggregateWindow` theo ngày/tháng, cần xác định cửa sổ nghiệp vụ theo UTC hay local time; hai lựa chọn có thể tạo ra ranh giới khác nhau ([timezone.location](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/), [Flux options](https://docs.influxdata.com/flux/v0/spec/options/)).

### 5.3. SQL InfluxDB 3: điều chỉnh mốc lọc bằng `AT TIME ZONE`

Kiểu timestamp trong SQL của InfluxDB 3 biểu diễn UTC. `AT TIME ZONE` có thể chuyển mốc giờ địa phương thành instant dùng trong điều kiện `WHERE`. Nó không tự đổi các giá trị ở cột `time` trong kết quả sang timezone của người xem; ứng dụng hiển thị phải định dạng theo timezone cần thiết.

```sql
SELECT time, value
FROM temperature
WHERE time >= '2024-01-01 00:00:00'::TIMESTAMP
                   AT TIME ZONE 'Asia/Ho_Chi_Minh'
  AND time <  '2024-01-02 00:00:00'::TIMESTAMP
                   AT TIME ZONE 'Asia/Ho_Chi_Minh'
ORDER BY time
```

Không nhầm `AT TIME ZONE` với việc sửa dữ liệu đã ghi. Nếu timestamp gốc sai, cần xác định và sửa ở nguồn hoặc thực hiện quy trình backfill có kiểm soát ([SQL basic query và timezone](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/), [SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/)).

## 6. Kiểm tra đồng hồ nguồn và độ trễ ghi

Ngay cả khi precision và timezone đúng, đồng hồ thiết bị hoặc server không đồng bộ vẫn tạo timestamp lệch.

Kiểm tra:

- Đồng hồ thiết bị, máy chạy Telegraf, ứng dụng, InfluxDB host và scheduler.
- NTP/chrony hoặc Windows Time đang hoạt động; thời điểm đồng bộ gần nhất và offset hiện tại.
- Container có sử dụng clock của host hay không; VM vừa resume có bị lệch giờ.
- Thiết bị mất mạng, lưu buffer và gửi bù dữ liệu cũ; thời điểm sự kiện khác thời điểm nhận.
- Ứng dụng có tạo timestamp ở frontend/browser rồi gửi về backend qua timezone khác hay không.
- Dữ liệu được import/backfill có timestamp lịch sử nhưng query dashboard chỉ lấy khoảng gần đây.

InfluxDB dùng thời gian UTC của host để gán timestamp khi line protocol không có timestamp. Tài liệu InfluxData khuyến nghị đồng bộ host bằng NTP để tránh ghi sai thời gian ([line protocol reference v1](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)).

Không tự động thay timestamp sự kiện bằng thời điểm nhận dữ liệu khi phát hiện clock skew. Trước hết phải xác định trường nào là event time, trường nào là ingest time, mức sai lệch và liệu có thể tái tạo thời điểm đúng từ log nguồn.

## 7. Quy trình chẩn đoán từ đầu đến cuối

Thực hiện theo thứ tự dưới đây để tránh sửa query trong khi dữ liệu đã được ghi sai.

### Bước 1: Chọn một điểm có thể đối chiếu

Chọn một event có thời gian nguồn xác định được, ví dụ log thiết bị ghi nhận `2024-01-01T09:00:00+07:00`. Ghi lại:

- ID thiết bị/host và measurement/table.
- Giá trị field để nhận diện điểm.
- Thời gian event ở nguồn và timezone/offset.
- Timestamp số nguyên trước khi serialize.
- Line protocol thực tế sau serialize.
- Endpoint, query parameter precision và thời điểm request được gửi.

Không dùng một dashboard tổng hợp làm bằng chứng duy nhất; hãy lấy một điểm gốc và trace nó qua từng lớp.

### Bước 2: Quy đổi timestamp độc lập

Chuyển timestamp từ nguồn sang UTC bằng thư viện chuẩn, sau đó so sánh với chuỗi RFC3339. Kiểm tra độ dài/magnitude của epoch để phát hiện nhầm đơn vị. Nếu kết quả lệch khoảng 1.000, 1.000.000 hoặc 1.000.000.000 lần, nghi ngờ precision.

Đối với giá trị ngoài miền 1677–2262 của timestamp nano giây, kiểm tra overflow và đơn vị trước khi sửa dữ liệu.

### Bước 3: Đối chiếu payload và write API

Kiểm tra request thật trong log ứng dụng hoặc trace:

- Path là `/write`, `/api/v2/write` hay `/api/v3/write_lp`?
- Precision có được truyền tường minh không?
- Tham số có bị proxy/client loại bỏ hoặc ghi đè không?
- SDK có tự đổi đơn vị trước khi gửi không?
- Có batch chứa timestamp từ nhiều producer với precision khác nhau không?

Ghi một dòng thử nghiệm vào database/table thử bằng timestamp đã biết và precision tường minh. Không thử sửa hàng loạt dữ liệu production chỉ để xác nhận giả thuyết.

### Bước 4: Đọc lại timestamp đã lưu

Query đúng measurement/table, bỏ các bộ lọc tag không cần thiết và dùng một khoảng UTC rộng nhưng có giới hạn. So sánh timestamp trả về với thời điểm UTC mong đợi. Nếu có thể, dùng `RFC3339` hoặc định dạng timestamp dễ đọc để tránh nhìn nhầm epoch nano giây.

- Nếu điểm nằm ở năm 1970 hoặc năm bất thường: quay lại precision và serialization.
- Nếu điểm đúng UTC nhưng hiển thị lệch giờ: kiểm tra timezone của client/dashboard.
- Nếu điểm có timestamp đúng nhưng query không trả về: chuyển sang bước kiểm tra range.

### Bước 5: Kiểm tra query và dashboard

Tạm dùng khoảng UTC rõ ràng, không dựa vào time picker:

- Đặt `start` và `stop` tường minh.
- Xác nhận biên start/stop, inclusive/exclusive.
- So sánh với `now()` và timestamp mới nhất.
- Kiểm tra dashboard có áp dụng relative range, timezone, variable hoặc macro riêng.
- Xem query có `GROUP BY time()`, `aggregateWindow`, fill hoặc offset làm thay đổi cách gom nhóm hay không.

Nếu query trả dữ liệu với khoảng rộng nhưng dashboard không trả, lỗi nằm ở bộ lọc/hiển thị của dashboard hoặc query khác nhau. Nếu query rộng vẫn không có điểm, tiếp tục kiểm tra retention, dữ liệu nguồn và write result.

### Bước 6: Kiểm tra retention và dữ liệu đã hết hạn

InfluxDB 1.x dùng retention policy; InfluxDB 2.x dùng retention của bucket; InfluxDB 3.x dùng retention period của database theo sản phẩm/edition. Điểm cũ hơn thời gian lưu có thể đã bị xóa, vì vậy mở rộng query range không thể khôi phục nó.

Đối chiếu thời điểm event với retention, chính sách xóa, backup và lịch backfill. Không nhầm dữ liệu đã hết hạn với dữ liệu chỉ nằm ngoài time picker.

### Bước 7: Xác nhận sửa lỗi bằng dữ liệu đối chứng

Sau khi sửa producer/query, kiểm tra ít nhất:

- Một event mới có timestamp đúng.
- Một event có offset timezone khác hoặc ở ranh giới ngày.
- Một event có phần mili/micro/nano giây nếu nghiệp vụ cần độ phân giải đó.
- Một event đến trễ hoặc backfill.
- Khoảng truy vấn liền nhau không bị bỏ sót hoặc trùng ở biên.

Lưu lại precision, timezone, query range và kết quả trước/sau để tránh lỗi quay lại khi nâng SDK, Telegraf hoặc InfluxDB.

## 8. Bảng triệu chứng và hướng xử lý nhanh

| Triệu chứng | Nguyên nhân nên kiểm tra đầu tiên | Hướng xác minh |
|---|---|---|
| Điểm mới xuất hiện năm 1970 | ms/us bị hiểu là ns | Kiểm tra magnitude và tham số precision |
| Điểm ở tương lai rất xa | s/ms/ns bị hiểu nhầm đơn vị; nhân hệ số hai lần | Quy đổi epoch về RFC3339, kiểm tra overflow |
| Mọi điểm lệch đúng 7 giờ | Giờ địa phương và UTC bị nhầm; offset áp dụng hai lần | Đối chiếu chuỗi RFC3339 có offset và instant UTC |
| Chỉ sai ở một số thiết bị | Clock thiết bị lệch hoặc firmware serialize khác | So sánh NTP, payload và SDK của từng thiết bị |
| Query có dữ liệu, dashboard trống | Time picker, timezone, variable hoặc macro khác | Sao chép query thực tế, cố định UTC start/stop |
| Query chỉ thiếu dữ liệu tương lai | stop mặc định là now() hoặc upper bound quá sớm | Thêm upper bound lớn hơn timestamp cần tìm |
| Query ngày địa phương thiếu vài giờ | Biên ngày được tạo theo UTC thay vì local timezone | Chuyển 00:00 local sang UTC cho cả hai đầu |
| Dữ liệu backfill không xuất hiện | Range chỉ lấy dữ liệu gần đây hoặc retention đã xóa | Kiểm tra event time, retention và khoảng query |
| Timestamp bị mất phần lẻ | Producer làm tròn về giây/mili giây | Kiểm tra API tạo timestamp và kiểu số |
| Kết quả Flux lệch so với InfluxQL | Epoch integer khác đơn vị hoặc range stop khác semantics | Flux integer là seconds; stop exclusive |
| Điểm không có timestamp nguồn | Server gán thời điểm nhận theo UTC | Kiểm tra line protocol có timestamp hay không |
| Một phần batch bị lỗi khi ghi v3 | Precision/payload sai ở một số dòng hoặc API khác semantics | Đọc response body và kiểm tra từng line |

## 9. Ví dụ thực tế: thiết bị Việt Nam ghi sai ngày

Một cảm biến ở TP. Hồ Chí Minh ghi nhận nhiệt độ lúc 09:00 ngày 1/1/2024. Firmware tạo epoch mili giây `1704074400000`, nhưng ứng dụng gọi endpoint v2 mà quên thêm `precision=ms`.

**Hiện tượng:** request có thể được chấp nhận nhưng query thấy điểm ở năm 1970. Người vận hành nghi ngờ dashboard sai timezone và thử thêm `tz('Asia/Ho_Chi_Minh')`; kết quả vẫn không đúng vì timestamp đã được lưu sai ngay từ bước ghi.

**Cách xử lý:**

1. Đọc payload gốc và xác nhận timestamp là mili giây.
2. Xác nhận endpoint `/api/v2/write` mặc định hiểu nano giây nếu không truyền precision.
3. Gửi lại dữ liệu thử với `precision=ms` trên database thử nghiệm; đọc lại timestamp theo RFC3339 và xác nhận là `2024-01-01T02:00:00Z`.
4. Sửa cấu hình producer để luôn truyền precision đúng; kiểm tra các batch khác và mọi writer dùng chung SDK.
5. Nếu cần sửa dữ liệu đã ghi, xác định khoảng điểm sai, xuất bản sao lưu, quy tắc chuyển đổi và cách loại bỏ/ghi lại có kiểm soát. Không chạy backfill trên toàn measurement khi chưa chứng minh phạm vi và tính lặp an toàn.
6. Query ngày 1/1 theo giờ Việt Nam bằng khoảng UTC từ `2023-12-31T17:00:00Z` đến trước `2024-01-01T17:00:00Z`.
7. Kiểm tra dashboard có dùng cùng khoảng UTC và timezone hiển thị hay không.

**Kết quả mong đợi:** điểm mới được lưu ở instant UTC đúng, dashboard hiển thị 09:00 giờ Việt Nam, và truy vấn ngày địa phương lấy đủ dữ liệu trong cả ngày.

## 10. Những lưu ý khi sửa dữ liệu đã ghi sai

Sửa timestamp lịch sử là thao tác dữ liệu có ảnh hưởng lớn. Trước khi thực hiện:

- Sao lưu hoặc export phạm vi dữ liệu liên quan.
- Xác định nguồn sự thật: timestamp từ thiết bị, log ứng dụng hay hệ thống upstream.
- Xác định sai số là hằng số (ví dụ lệch 7 giờ) hay do precision thay đổi theo từng batch.
- Phân biệt đổi timestamp với đổi timezone hiển thị. Nếu instant đúng mà chỉ định dạng sai, không rewrite dữ liệu.
- Xác định khả năng trùng điểm sau khi chuyển đổi. Nhiều điểm khác nhau có thể rơi vào cùng series/timestamp sau khi làm tròn.
- Chạy thử trên bản sao, so sánh số điểm, giá trị field, tag set và khoảng thời gian trước/sau.
- Ghi lại phương án rollback và theo dõi writer để dữ liệu mới không tiếp tục bị ghi sai.

Với dữ liệu lịch sử đã bị gắn sai precision, không phải lúc nào cũng suy ra được thời điểm gốc. Nếu timestamp gốc bị làm tròn hoặc đã mất chữ số, cần dữ liệu từ upstream để khôi phục; không tự thêm số 0 và coi đó là độ chính xác thật.

## 11. Checklist vận hành phòng ngừa

- [ ] Hợp đồng giữa producer và InfluxDB quy định rõ epoch unit và timezone.
- [ ] Mọi writer dùng precision tường minh; v3 auto detection được cân nhắc theo đúng loại dữ liệu.
- [ ] Mỗi batch chỉ có một precision.
- [ ] Timestamp được tạo bằng kiểu số nguyên đủ chính xác; JavaScript dùng BigInt nếu cần epoch nano giây.
- [ ] Nguồn dữ liệu đồng bộ NTP; clock skew được giám sát.
- [ ] Event time và ingest time được phân biệt.
- [ ] Mọi chuỗi ngày giờ có offset hoặc timezone được xác định rõ.
- [ ] Query dùng UTC instant rõ ràng; khoảng ngày địa phương được chuyển đổi bằng timezone database.
- [ ] Flux integer range được hiểu theo giây; InfluxQL epoch integer mặc định nano giây.
- [ ] Query có upper bound khi cần xem dữ liệu tương lai.
- [ ] Dashboard timezone và time picker được kiểm tra độc lập với query.
- [ ] Retention policy/bucket/database retention phù hợp với khoảng truy vấn nghiệp vụ.
- [ ] Có kiểm thử ở biên ngày, biên cửa sổ và dữ liệu đến trễ.

## Tài liệu tham khảo chính thức

- [InfluxDB 1.x: line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
- [InfluxDB 1.x: Write API và precision](https://docs.influxdata.com/influxdb/v1/api/write/)
- [InfluxDB 1.x: time syntax và timezone](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
- [InfluxDB 2.x: line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
- [InfluxDB 2.x: time and timezone queries](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/time-and-timezone/)
- [InfluxDB 3 Core: write API và precision theo endpoint](https://docs.influxdata.com/influxdb3/core/api/write-data/)
- [InfluxDB 3 Core: line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/)
- [InfluxDB 3 Core: InfluxQL time syntax và timezone](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/)
- [InfluxDB 3 Core: SQL query và AT TIME ZONE](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/)
- [InfluxDB 3 Core: SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/)
- [Flux: range()](https://docs.influxdata.com/flux/v0/stdlib/universe/range/)
- [Flux: timezone.location()](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/)
- [Flux: options và location](https://docs.influxdata.com/flux/v0/spec/options/)

