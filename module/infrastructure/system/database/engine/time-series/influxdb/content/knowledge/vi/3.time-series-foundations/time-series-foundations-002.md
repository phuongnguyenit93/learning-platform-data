# Unix timestamp, RFC3339 và cách biểu diễn một thời điểm

> **Chương:** Nền tảng thời gian  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Ngữ cảnh học tập:** Tổ chức và truy vấn dữ liệu chuỗi thời gian trong InfluxDB cho metrics, cảm biến và sự kiện; hiểu tags, fields, timestamp, các thế hệ InfluxDB và ngôn ngữ truy vấn tương ứng. Bài này đi sâu vào **thời điểm (instant)**, cơ sở để thu thập bằng Telegraf, thiết lập khoảng truy vấn, retention, dashboard và cảnh báo một cách chính xác.

## 1. Vì sao một thời điểm là dữ liệu quan trọng nhất của time series?

Với một phép đo nhiệt độ **26,4°C**, câu hỏi quan trọng không chỉ là *bao nhiêu*, mà còn là *đo lúc nào*. Hai bản ghi cùng giá trị nhưng cách nhau một giây có thể tạo xu hướng tăng nhiệt khác hẳn hai bản ghi cách nhau một ngày. InfluxDB cần timestamp để đặt từng point trên trục thời gian, giới hạn khoảng truy vấn, gom cửa sổ, xác định mẫu mới nhất và áp dụng retention.

Sau bài học, người học có thể:

1. Phân biệt **instant**, ngày/giờ địa phương (wall-clock time), múi giờ, độ lệch UTC (offset) và khoảng thời gian (duration).
2. Giải thích Unix epoch, chuyển đổi **giây, mili giây, micro giây, nano giây** mà không nhầm bậc độ lớn.
3. Đọc, viết và so sánh mốc **RFC3339 có Z hoặc offset**; nhận ra chuỗi thiếu múi giờ là thông tin không đủ để xác định instant.
4. Chọn **timestamp precision** đúng khi gửi line protocol qua API InfluxDB 1.x, 2.x hoặc 3 Core.
5. Viết điều kiện thời gian bằng **InfluxQL (1.x), Flux (OSS 2.x), SQL (3 Core)** với cùng khoảng thời gian.
6. Giải thích các lỗi phổ biến: timestamp lệch bảy giờ, ngày bị dịch khi hiển thị, milli/nano bị nhầm, dữ liệu đến muộn, khoảng truy vấn thiếu điểm biên và cảnh báo dựa trên đồng hồ sai.

Một point gồm measurement (hoặc table trong InfluxDB 3), tags, fields và **time**. Timestamp là thành phần xác định *khi nào điểm dữ liệu tồn tại theo thời gian*, độc lập với cách người dùng địa phương đọc đồng hồ.

## 2. Instant, giờ địa phương, timezone và duration

### 2.1. Năm khái niệm dễ bị trộn lẫn

| Khái niệm | Câu hỏi nó trả lời | Ví dụ | Có đủ để biết một instant? |
| --- | --- | --- | --- |
| **Instant** | Sự kiện xảy ra tại vị trí nào trên trục thời gian toàn cầu? | 2025-01-01T00:00:00Z | Có |
| **Local date-time / wall-clock** | Đồng hồ trên tường chỉ mấy giờ, ngày nào? | 07:00 ngày 01/01/2025 | **Không**, thiếu nơi áp dụng đồng hồ |
| **UTC offset** | Giờ địa phương chênh UTC bao nhiêu tại thời điểm đó? | +07:00 | Kết hợp với ngày/giờ sẽ xác định instant |
| **Timezone (IANA)** | Khu vực áp dụng quy tắc offset theo lịch sử và tương lai? | Asia/Ho_Chi_Minh, America/New_York | Có thể xác định instant khi giờ địa phương hợp lệ và không mơ hồ |
| **Duration** | Khoảng cách dài bao lâu giữa các thời điểm? | 10s, 5m, 24h | Không; chỉ là khoảng thời gian |

**UTC** là thang thời gian tham chiếu thường dùng để truyền và lưu dữ liệu hệ thống. **Offset** chỉ nêu chênh lệch tại một thời điểm (chẳng hạn +07:00), trong khi **timezone** có thể chứa nhiều quy tắc offset theo mùa hoặc lịch sử. Hai vùng có cùng +07:00 hôm nay không nhất thiết có cùng lịch sử điều chỉnh giờ.

Cùng một instant có thể xuất hiện dưới các cách viết khác nhau:

~~~text
2025-01-01T00:00:00Z       (UTC)
2025-01-01T07:00:00+07:00  (giờ Việt Nam)
2024-12-31T19:00:00-05:00  (một offset UTC-05:00)
~~~

Ba chuỗi trên cùng chỉ **một thời điểm**: thay đổi số trên đồng hồ là thay đổi cách *biểu diễn*, không phải tạo ra sự kiện khác. Trái lại, **2025-01-01T00:00:00+07:00** khác **2025-01-01T00:00:00Z** đúng **7 giờ**.

### 2.2. Vì sao “2025-01-01 07:00:00” chưa đủ?

Chuỗi **2025-01-01 07:00:00** là một ngày-giờ địa phương không kèm offset/timezone. Một server ở Việt Nam, một server ở London và một máy tại Mỹ có thể diễn giải nó thành các instant khác nhau. Không được âm thầm coi một chuỗi thiếu thông tin múi giờ là UTC hoặc là giờ của máy đang chạy.

Định dạng **2025-01-01T07:00:00+07:00** làm rõ offset ngay trong giá trị. Nếu hệ thống cần lịch làm việc địa phương (chẳng hạn ca làm việc 08:00 sáng tại nhà máy), nên giữ thêm **IANA timezone** trong cấu hình nghiệp vụ. Offset +07:00 cho biết quan hệ với UTC của *mốc cụ thể*; không tự mô tả quy tắc timezone cho tất cả các ngày.

### 2.3. Mốc thời gian và độ dài thời gian

Giả sử sensor ghi tại **10:00:00Z**, lại ghi lúc **10:00:10Z**: khoảng cách là **10 giây**. Một lệnh “lấy mẫu trong 1 giờ gần nhất” dùng **duration 1h** để tạo mốc đầu từ thời điểm hiện tại. Còn “lấy dữ liệu ngày 01/01 tại Việt Nam” là **khoảng lịch địa phương**, cần chuyển *hai ranh giới ngày* sang UTC.

Cẩn thận: **1 ngày lịch (calendar day)** không luôn tương đương **24 giờ** tại những timezone có quy tắc chuyển giờ mùa hè (DST). Một ngày có thể kéo dài 23 hoặc 25 giờ. Việt Nam hiện dùng UTC+07:00 quanh năm, nhưng ứng dụng đa khu vực phải xử lý DST theo timezone, không chỉ cộng cứng một offset.

## 3. Unix timestamp: biểu diễn số của instant

### 3.1. Unix epoch là gì?

**Unix epoch** có mốc **1970-01-01T00:00:00Z**. Unix timestamp đếm lượng thời gian tính từ mốc này theo một **đơn vị được quy định**. Thường gặp nhất là **số giây** từ epoch; InfluxDB line protocol cho phép độ chính xác nhỏ hơn nhiều khi chỉ rõ precision.

Một Unix timestamp là **một số**, không mang tên timezone. Timestamp âm biểu thị thời điểm trước epoch (ví dụ **-1 s = 1969-12-31T23:59:59Z**). Nó cũng không tự chứa biểu diễn dạng ngày/tháng theo địa phương.

Cần phân biệt **thời điểm (timestamp)** với **giá trị thời lượng (duration)**: 60 giây là khoảng cách; 60 giây kể từ epoch là instant **1970-01-01T00:01:00Z**.

### 3.2. Cùng một thời điểm, bốn độ chính xác

Lấy instant **2025-01-01T00:00:00Z**:

| Precision | Ký hiệu | Unix timestamp | Độ dài số minh họa | Quan hệ với giây |
| --- | --- | --- | --- | --- |
| Giây | s | **1735689600** | 10 chữ số | giá trị gốc |
| Mili giây | ms | **1735689600000** | 13 chữ số | s × 1.000 |
| Micro giây | us hoặc µs | **1735689600000000** | 16 chữ số | s × 1.000.000 |
| Nano giây | ns | **1735689600000000000** | 19 chữ số | s × 1.000.000.000 |

Độ dài chữ số ở bảng là của **mốc năm 2025**, không phải quy tắc tổng quát để suy ra đơn vị. Với thời điểm gần epoch, số âm hoặc dữ liệu tương lai rất xa, việc “đếm chữ số rồi đoán precision” không đáng tin. Hãy luôn có **hợp đồng dữ liệu ghi rõ đơn vị**.

Nếu đo lúc **2025-01-01T00:00:00.123456789Z**, timestamp chính xác ở đơn vị ns là:

~~~text
1735689600123456789 ns
= 1735689600 s + 123456789 ns
~~~

Nếu nguồn chỉ hỗ trợ precision **ms**, nó có thể giữ **.123** nhưng làm mất **.000456789** giây phía sau. **Precision** (đơn vị biểu diễn) không đồng nghĩa **accuracy** (đồng hồ đo đúng đến đâu): con số nhiều chữ số vẫn có thể sai hàng phút do đồng hồ sensor lệch.

### 3.3. Quy tắc chuyển đổi có thể tính bằng số nguyên

~~~text
ns = s  × 1_000_000_000
ns = ms × 1_000_000
ns = us × 1_000

ms = s  × 1_000
us = s  × 1_000_000
~~~

Nếu đổi ngược từ nano sang giây, phải quyết định **làm tròn hay cắt phần thập phân**, đặc biệt đối với timestamp âm. Các thư viện có thể dùng chia nguyên theo quy tắc khác nhau. Với dữ liệu nhiệt độ ghi mỗi 10 giây, precision giây thường đủ; với latency/request tracing, milli hoặc micro giây có thể cần thiết. Không tăng precision chỉ để “có vẻ chính xác”.

**Giới hạn số học:** một signed 64-bit integer chứa nanosecond Unix timestamp có miền thời gian xấp xỉ **1677-09-21 đến 2262-04-11 UTC**. Giới hạn khả dụng chính xác còn tùy engine, phiên bản, API. JavaScript **Number** chỉ bảo đảm chính xác mọi số nguyên đến **2^53 − 1**; Unix ns hiện đại lớn hơn mức này nhiều. Khi truyền nanosecond qua JavaScript, nên dùng **BigInt**, kiểu số nguyên 64-bit thích hợp hoặc chuỗi để tránh mất vài nanosecond.

## 4. RFC3339: cách viết instant cho con người và API

### 4.1. Cú pháp cơ bản

RFC 3339 mô tả một profile rõ ràng của ISO 8601 cho dấu thời gian trao đổi trên Internet. Dạng phổ biến:

~~~text
YYYY-MM-DDTHH:mm:ss[.phần_lẻ](Z|+HH:MM|-HH:MM)

2025-01-01T00:00:00Z
2025-01-01T00:00:00.123Z
2025-01-01T00:00:00.123456789Z
2025-01-01T07:00:00.123+07:00
~~~

- **YYYY-MM-DD**: năm-tháng-ngày theo lịch Gregory.
- **T**: dấu phân tách ngày và giờ.
- **HH:mm:ss**: giờ-phút-giây theo định dạng 24 giờ.
- **.phần_lẻ**: tùy chọn, từ một chữ số trở lên theo ngữ pháp RFC; số chữ số được một phần mềm thực tế chấp nhận có thể hạn chế.
- **Z**: UTC, tương đương offset **+00:00** trong các trường hợp thông thường.
- **+07:00**: giờ được ghi **nhanh hơn UTC 7 giờ**; muốn tìm UTC thì trừ 7 giờ.
- **-05:00**: giờ được ghi **chậm hơn UTC 5 giờ**; muốn tìm UTC thì cộng 5 giờ.

**2025-01-01T07:00:00+07:00 = 2025-01-01T00:00:00Z**. Tuy nhiên **2025-01-01T07:00:00Z** là một instant khác, muộn hơn 7 giờ.

Theo RFC 3339, **-00:00** còn có ý nghĩa đặc biệt: có thời điểm UTC xác định nhưng offset địa phương gốc không được biết. Không nên tự động coi -00:00 là mã timezone của một địa điểm.

### 4.2. Chuỗi dễ nhầm

| Chuỗi | Nhận xét |
| --- | --- |
| **2025-01-01T07:00:00+07:00** | RFC3339 có offset, xác định instant |
| **2025-01-01T00:00:00Z** | RFC3339 ở UTC, cùng instant với dòng trên |
| **2025-01-01 07:00:00** | Thiếu offset, không phải biểu diễn RFC3339 đầy đủ cho instant |
| **2025-01-01T07:00:00** | Thiếu offset, có thể được parser riêng chấp nhận nhưng **không đủ ngữ cảnh** |
| **2025-01-01T07:00:00+0700** | Thiếu dấu **:** trong offset; không dùng làm ví dụ RFC3339 chuẩn |
| **2025-13-01T07:00:00Z** | Tháng 13 không tồn tại |
| **2025-01-01T24:00:00Z** | Không phải giờ 00–23 theo dạng RFC3339 này |

RFC3339 cho phép biểu diễn **giây nhuận** trong các điều kiện nhất định (giây **:60**). Nhiều parser, thư viện và cơ sở dữ liệu không hỗ trợ chuỗi đó một cách đồng nhất; không nên giả định InfluxDB hay hệ điều hành có thể ghi/truy vấn giây nhuận như một instant riêng. Unix/POSIX time thông dụng không mã hóa một giây nhuận thành một giây có danh tính tách biệt theo cách trực quan.

### 4.3. Offset không đồng nghĩa timezone

Ví dụ khu vực **America/New_York** có hai instant khác nhau cùng là “01:30 sáng” vào ngày đổi DST:

~~~text
2024-11-03T01:30:00-04:00 = 2024-11-03T05:30:00Z
2024-11-03T01:30:00-05:00 = 2024-11-03T06:30:00Z
~~~

Nếu chỉ lưu **2024-11-03 01:30:00** và chuỗi timezone New York, bản ghi có thể vẫn **mơ hồ** vì xuất hiện hai lần trên đồng hồ. Ngược lại, một số giờ địa phương **không tồn tại** khi đồng hồ nhảy sang DST. Vì thế với metrics, cảm biến và sự kiện nên gửi **instant UTC hoặc RFC3339 có offset** từ nguồn; lưu riêng timezone nghiệp vụ nếu cần báo cáo theo ngày/ca địa phương.

## 5. Biểu diễn thời gian trong line protocol của InfluxDB

### 5.1. Một bản ghi với timestamp có đơn vị tường minh

~~~text
environment,site=plant-a,device=s-17 temperature_c=26.4 1735689600123
~~~

Đây là một dòng **line protocol** gồm:

| Thành phần | Giá trị | Nghĩa |
| --- | --- | --- |
| Measurement (1.x/2.x) hoặc table (3 Core) | **environment** | Loại quan sát |
| Tags | **site=plant-a**, **device=s-17** | Nhãn dùng lọc/nhóm series |
| Field | **temperature_c=26.4** | Giá trị đo |
| Timestamp | **1735689600123** | Unix timestamp dạng **ms**, nếu request khai báo **precision=ms** |

Khi ghi với **precision=ms**, InfluxDB diễn giải đây là **2025-01-01T00:00:00.123Z**. Nếu API mặc định **ns** nhưng client không khai báo, con số trên lại bị hiểu thành **1735,689600123 giây sau epoch**, tức **1970-01-01T00:28:55.689600123Z**; dữ liệu có thể “biến mất” khỏi khoảng hiển thị hiện tại hoặc bị retention xóa.

**Line protocol dùng số nguyên timestamp**, không dùng trực tiếp RFC3339 ở vị trí timestamp cuối dòng. RFC3339 thích hợp để diễn giải, nhập khoảng truy vấn hoặc làm giá trị trong các API khác. Hãy chuyển RFC3339 sang Unix integer đúng precision trước khi viết line protocol.

### 5.2. Nếu không ghi timestamp thì sao?

~~~text
environment,site=plant-a,device=s-17 temperature_c=26.4
~~~

Khi bỏ timestamp, InfluxDB gán thời gian của máy/server nhận (theo UTC). Cách đó tiện khi hệ thống thu thập tức thời và đồng hồ server đáng tin, nhưng không lý tưởng cho mẫu phát sinh trước đó rồi mới gửi lại.

Giả sử cảm biến đo lúc **10:00:00**, mạng đứt đến **10:02:30**:

- **Có event timestamp đáng tin:** biểu đồ đặt điểm tại **10:00:00**.
- **Bỏ timestamp:** server có thể đặt điểm tại **10:02:30**.
- **Có timestamp nhưng sai offset:** điểm bị dịch vài giờ, làm lệch ca, tổng hợp ngày và alert.

Không gắn timestamp thời điểm **retry** thay cho timestamp ban đầu của sự kiện, vì một mẫu được gửi lại sẽ xuất hiện như mẫu đo mới. Để phát hiện trễ, hệ thống có thể quan sát **received_at / ingest_at** riêng, nhưng không thay thế timestamp thực của phép đo.

## 6. Timestamp precision khác nhau giữa các thế hệ InfluxDB

### 6.1. Bảng tra API ghi

| Sản phẩm/endpoint | Tham số precision thông dụng | Mặc định khi **không khai báo** | Lưu ý |
| --- | --- | --- | --- |
| **InfluxDB OSS 1.x** — **/write** | **s**, **ms**, **u** (micro), **ns**; thêm **m**, **h** nếu cần | **ns** | Database + retention policy, InfluxQL |
| **InfluxDB OSS 2.x** — **/api/v2/write** | **s**, **ms**, **us**, **ns** | **ns** | Organization + bucket; Flux |
| **InfluxDB 3 Core** native — **/api/v3/write_lp** | **second**, **millisecond**, **microsecond**, **nanosecond**, **auto** | **auto**, suy theo độ lớn của số | Database + SQL/InfluxQL |
| **InfluxDB 3 Core** endpoint tương thích **v2** | Cú pháp precision theo API v2 | **ns** | Tham số bucket của API tương thích ánh xạ sang database v3 |

Bảng phân biệt **đơn vị số đầu vào** với **độ chính xác nội bộ**. InfluxDB 3 Core chuyển thời gian về nanosecond để xử lý/lưu nội bộ. Ghi dữ liệu chính xác đến giây không làm xuất hiện thông tin sub-second thật sự.

**InfluxDB 3 Core auto precision** có quy tắc nhận diện theo độ lớn (ví dụ số gần **1,7 × 10^9** thường được hiểu là giây; gần **1,7 × 10^12** là mili giây). Cách suy đoán có thể gây bất ngờ với dữ liệu lịch sử gần epoch, dữ liệu bất thường hoặc đầu vào lỗi. Đối với pipeline sản xuất, nên **khai báo precision rõ ràng** ngay cả khi API hỗ trợ auto.

### 6.2. Ví dụ ghi sang InfluxDB OSS 2.x

Giả định đã tạo bucket **time_lab** có retention cho phép giữ mốc thử nghiệm năm 2025, organization **plant-ops**, và biến môi trường **INFLUX_TOKEN** chứa token có quyền write. Ví dụ cho **Bash**:

~~~bash
curl --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=time_lab&precision=ms' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --data-binary 'environment,site=plant-a,device=s-17 temperature_c=26.4 1735689600123'
~~~

Tham số **precision=ms** khiến **1735689600123** được đọc đúng thành **2025-01-01T00:00:00.123Z**. Nếu đổi thành **precision=ns** thì payload cũng phải đổi timestamp thành **1735689600123000000**. Không thay mỗi URL mà quên biến đổi số ở cuối line protocol.

### 6.3. Ví dụ ghi sang InfluxDB 3 Core native

Giả định database **time_lab** tồn tại, server InfluxDB 3 Core nghe cổng **8181**, biến **INFLUXDB3_AUTH_TOKEN** có token ghi:

~~~bash
curl --request POST \
  'http://localhost:8181/api/v3/write_lp?db=time_lab&precision=millisecond' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-binary 'environment,site=plant-a,device=s-17 temperature_c=26.4 1735689600123'
~~~

Cùng point, nhưng **API v3 native** sử dụng tên precision **millisecond**, khác cú pháp **ms** ở endpoint v2. Khi dùng **CLI influxdb3**, cờ **--precision ms** vẫn là dạng rút gọn theo CLI; đừng suy rằng tên giá trị URL và CLI luôn giống nhau.

Các ví dụ trên sử dụng timestamp cố định để học chuyển đổi; nếu retention của bucket/database ngắn hoặc dữ liệu lịch sử ngoài khoảng lưu giữ, truy vấn sẽ không thấy điểm. Điều này không tự chứng minh write API bị lỗi.

## 7. Truy vấn theo thời gian: InfluxQL, Flux và SQL

Tình huống chung: lấy dữ liệu **environment** từ **2025-01-01T00:00:00Z** (bao gồm) đến **2025-01-01T00:01:00Z** (**không bao gồm**), lọc site **plant-a**. Cách diễn đạt **[start, stop)** giúp nối các cửa sổ liền kề mà không đếm trùng điểm ngay tại ranh giới.

### 7.1. InfluxDB OSS 1.x — InfluxQL

~~~sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z'
  AND "site" = 'plant-a';
~~~

InfluxQL nhận chuỗi thời gian **RFC3339** trong dấu nháy đơn. Nếu dùng epoch trong biểu thức, số nguyên **mặc định thường được coi là nanosecond** trong ngữ cảnh InfluxQL, hoặc viết kèm duration literal phù hợp như **1735689600s**. Khi sử dụng InfluxDB 1.x **/query API**, timestamps trả về **RFC3339 mặc định**, có thể yêu cầu **epoch=ms** để nhận số; **InfluxQL shell** lại có quy tắc hiển thị mặc định khác và cho đổi bằng lệnh precision.

### 7.2. InfluxDB OSS 2.x — Flux

~~~flux
from(bucket: "time_lab")
  |> range(
    start: time(v: "2025-01-01T00:00:00Z"),
    stop: time(v: "2025-01-01T00:01:00Z"),
  )
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.site == "plant-a"
  )
~~~

**Flux range() bao gồm start, loại trừ stop.** Dữ liệu trả về có cột **_time** kiểu time, cùng các cột **_start** và **_stop** từ range. Cần phân biệt hai trường hợp dễ nhầm:

~~~flux
// Đối số int của time(v:) được hiểu là Unix NANOS.
t0 = time(v: 1735689600000000000)

// Nhưng số nguyên truyền trực tiếp cho range(start:) là Unix GIÂY.
from(bucket: "time_lab")
  |> range(start: 1735689600, stop: 1735689660)
~~~

Do đó không truyền nguyên số nano 19 chữ số vào **range(start: ...)** với kỳ vọng nó được tự hiểu giống **time(v:)**. Có thể lấy nanoseconds từ cột thời gian bằng **int(v: r._time)** khi cần chuyển đổi; nên dùng kiểu time cho truy vấn thực tế.

### 7.3. InfluxDB 3 Core — SQL

~~~sql
SELECT time, device, temperature_c
FROM environment
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:01:00Z'
  AND site = 'plant-a'
ORDER BY time;
~~~

Trong **InfluxDB 3 Core**, **time** là cột timestamp, có thể lọc bằng RFC3339 string phù hợp hoặc explicit timestamp cast. SQL dựa trên Apache Arrow DataFusion, **không dùng Flux** trong 3 Core. Truy vấn ví dụ trên giả định đã chọn database **time_lab** khi kết nối.

Để kiểm tra số nano và chuyển số trở lại một thời điểm:

~~~sql
SELECT
  time,
  CAST(time AS BIGINT) AS epoch_ns,
  to_timestamp_nanos(1735689600123000000) AS sample_instant
FROM environment
WHERE site = 'plant-a'
ORDER BY time
LIMIT 5;
~~~

**CAST(time AS BIGINT)** trong SQL của InfluxDB 3 trả Unix nanoseconds. **to_timestamp_nanos()** chuyển Unix nanoseconds thành timestamp dễ đọc. Chú ý phần mềm SQL khác có thể diễn giải cast/epoch khác; đây là ví dụ **theo InfluxDB 3 Core**.

### 7.4. Cùng instant, nhiều dạng ranh giới

~~~text
Bắt đầu: 2025-01-01T00:00:00Z
Kết thúc: 2025-01-01T00:01:00Z (loại trừ)

Tương đương ở Việt Nam:
Bắt đầu: 2025-01-01T07:00:00+07:00
Kết thúc: 2025-01-01T07:01:00+07:00 (loại trừ)
~~~

Nếu truy vấn bằng khoảng UTC nhưng dashboard hiển thị Asia/Ho_Chi_Minh, các nhãn trục thời gian có thể là **07:00–07:01**. Kết quả không thay đổi về instant. Nên kiểm tra cả **cấu hình timezone của dashboard** lẫn cú pháp query trước khi nghi ngờ InfluxDB đổi dữ liệu.

## 8. Ngày theo lịch, cửa sổ thời gian và timezone của dashboard

### 8.1. “Dữ liệu ngày 1/1 ở Việt Nam” bắt đầu ở đâu trong UTC?

Khoảng **ngày 01/01/2025 theo Asia/Ho_Chi_Minh**:

~~~text
Start local: 2025-01-01T00:00:00+07:00
Stop  local: 2025-01-02T00:00:00+07:00

Start UTC:   2024-12-31T17:00:00Z
Stop  UTC:   2025-01-01T17:00:00Z
~~~

Một truy vấn từ **2025-01-01T00:00:00Z** đến **2025-01-02T00:00:00Z** lại lấy *ngày UTC*, bị lệch so với ngày nghiệp vụ Việt Nam. Khi phân tích theo ca, hãy chuyển **ranh giới ca theo timezone đúng** thành instant rồi lọc; không chỉ cộng/trừ 7 giờ cho mọi quốc gia và mọi thời kỳ.

### 8.2. Cửa sổ 5 phút có thể lệch nhãn khi render

Giả sử mẫu tại **2025-01-01T00:04:59Z** và **2025-01-01T00:05:00Z**. Nếu dùng các cửa sổ chuẩn **[00:00, 00:05)** và **[00:05, 00:10)**, chúng thuộc **hai nhóm khác nhau**. Trong biểu đồ dùng time series, một điểm hiển thị ở **00:05** có thể là nhãn **cuối cửa sổ** hoặc **đầu cửa sổ**, tùy hàm và tùy công cụ.

Với **Flux OSS 2.x**, **aggregateWindow(every: 5m, fn: mean)** mặc định lấy timestamp đầu ra từ ranh giới **_stop** của cửa sổ. Muốn đổi cách gắn nhãn, có thể điều chỉnh **timeSrc** theo cú pháp được hỗ trợ. Với **SQL InfluxDB 3**, hàm **DATE_BIN(INTERVAL '5 minutes', time)** trả về ranh giới bin; chọn và ghi chú rõ quy ước. Khi so dashboard Flux với SQL, đừng nhìn nhãn thời gian rồi kết luận hai kết quả được tính từ cùng tập mẫu.

### 8.3. Giờ mùa hè (DST) và các cửa sổ theo lịch

Đối với dashboard “tổng hợp mỗi ngày tại New York”, một ngày chuyển DST có thể dài **23 hoặc 25 giờ**. Một phép **chia thành các cửa sổ 24 giờ cố định theo UTC** có thể không trùng “00:00 đến 00:00 ngày sau theo New York”. Flux có **timezone.location()** và tùy chọn **location** để đặt ranh giới cửa sổ lịch; SQL InfluxDB 3 có công cụ xử lý timezone/windowing theo hệ DataFusion nhưng cú pháp và hành vi phải được kiểm tra theo phiên bản.

Nguyên tắc:

- Lưu instant nguồn dưới dạng UTC có thể đối chiếu.
- Quy định timezone nghiệp vụ khi tính *ngày/tuần/ca*, không chỉ khi vẽ trục X.
- Khi tính **độ trễ hoặc thời gian chạy**, dùng chênh lệch giữa **hai instant**, tránh lấy hiệu giờ trên đồng hồ khi vượt DST.
- Với hệ thống nhiều site, ghi rõ timezone IANA theo từng site; không dùng timezone của máy người xem làm timezone nghiệp vụ mặc định.

## 9. Thu thập và vận hành: ba đồng hồ trong pipeline

Một hệ thống cảm biến thường có ba loại thời điểm:

| Trường/thời điểm | Được gán ở đâu | Ý nghĩa | Có nên thay timestamp đo? |
| --- | --- | --- | --- |
| **event_time** | Sensor hoặc gateway đo được sự kiện | Khi phép đo thực sự xảy ra | Đây là giá trị chính nếu đáng tin |
| **received_at** | Broker/gateway/Telegraf nhận message | Khi message đến pipeline | Không, dùng chẩn đoán độ trễ |
| **stored_at / query_visible_at** | InfluxDB hoặc hệ thống giám sát đo lường | Khi dữ liệu được chấp nhận/có thể truy vấn | Không, dùng theo dõi ingest |

Không phải mọi InfluxDB version tự lưu sẵn cả ba giá trị. Chúng là **khái niệm thiết kế**: nếu cần kiểm tra độ trễ, ứng dụng/gateway có thể giữ metadata riêng hoặc một measurement theo dõi pipeline. Cẩn thận không biến toàn bộ thông tin thời gian thành nhiều tags có cardinality cao.

### 9.1. Ví dụ Telegraf và dữ liệu đến muộn

Telegraf có thể nhận metric từ **inputs.mqtt_consumer**, **inputs.cpu**, **inputs.http** hoặc plugin khác. Khi payload line protocol đã có timestamp và parser **data_format = "influx"**, timestamp đó được đọc theo quy tắc của định dạng, không phải tự động trở thành giờ nhận message. Nếu payload không có timestamp, agent/parser sẽ dùng thời điểm hiện tại theo hành vi plugin tương ứng.

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/environment"]
  data_format = "influx"

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "plant-ops"
  bucket = "env_raw"
~~~

Đây là output cho **InfluxDB OSS 2.x**. Với **InfluxDB 3 Core**, dùng output native tương ứng hoặc API tương thích theo bản Telegraf; không đổi mỗi cổng và giữ nguyên các trường organization/bucket như thể đó là API native 3. Ví dụ TOML nhằm minh họa dòng thời gian, cần MQTT broker, bucket, token và Telegraf thực tế để chạy.

**Gợi ý vận hành:** đồng bộ đồng hồ bằng NTP, đo skew giữa nguồn và gateway, giới hạn độ trễ dữ liệu chấp nhận được. Khi điều tra dashboard trống, kiểm tra **time range** và **precision** trước khi kết luận MQTT, Telegraf hoặc API ghi đang hỏng.

### 9.2. Retention và backfill

Retention áp dụng theo timestamp/lưu trữ, không phải theo lúc người vận hành bấm “replay”. Nếu ghi một điểm từ năm 2025 vào bucket có retention 7 ngày trong năm 2026, điểm đó có thể bị từ chối hoặc nhanh chóng bị loại theo chính sách và hành vi engine. Vì thế một **write thành công** cũng chưa đủ chứng minh điểm lịch sử vẫn hiện khi truy vấn.

Khi cần backfill:

1. Chọn bucket/database có retention phù hợp.
2. Giữ nguyên **event_time** của phép đo, kèm precision chính xác.
3. Chia batch theo thời gian và theo dõi lỗi ghi/đến muộn.
4. Truy vấn lại theo khoảng lịch sử đúng, không chỉ “15 phút gần nhất”.
5. Xác định cách xử lý điểm trùng ở đúng phiên bản trước khi replay nhiều lần.

### 9.3. Cảnh báo cần biết thời điểm mẫu cuối

Giả sử sensor đo mỗi **10 giây**; lần cuối thấy data là **10:00**, hiện tại **10:05**. Một dashboard vẫn có thể hiển thị “nhiệt độ gần nhất = 26,4°C” dù sensor đã mất kết nối. Rule cảnh báo nên đo **độ tuổi mẫu mới nhất** và có cảnh báo **không có dữ liệu**, bên cạnh cảnh báo **nhiệt độ vượt ngưỡng**.

Độ trễ đo được có thể tách thành **delay = ingest_time − event_time** và **staleness = now − last_event_time**. Nếu đồng hồ sensor sai, hai số này cũng có thể sai (thậm chí delay âm); luôn quan sát clock skew và phân biệt “mẫu cũ vì mạng” với “nguồn đo sai giờ”.

## 10. Chuyển đổi thời gian an toàn trong ứng dụng

### 10.1. Python: dùng datetime có timezone và tính milli giây bằng số nguyên

Ví dụ sử dụng **Python 3.9+**:

~~~python
from datetime import datetime, timezone

raw = "2025-01-01T07:00:00.123+07:00"
instant = datetime.fromisoformat(raw)  # offset-aware datetime
utc_dt = instant.astimezone(timezone.utc)

epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
delta = utc_dt - epoch
total_seconds = delta.days * 86400 + delta.seconds
epoch_ms = total_seconds * 1000 + delta.microseconds // 1000

print(utc_dt.isoformat())  # 2025-01-01T00:00:00.123000+00:00
print(epoch_ms)            # 1735689600123
~~~

Ví dụ tránh dùng **datetime.timestamp()** dưới dạng số thực để tạo **nanosecond** đòi hỏi chính xác tuyệt đối. Kiểu **datetime** chuẩn của Python chỉ biểu diễn đến **microsecond**, nên không thể giữ nguyên mọi chuỗi có **9 chữ số sau dấu chấm** nếu chuyển trực tiếp bằng datetime. Nếu cần ns chính xác, dùng parser/thư viện biểu diễn tới ns hoặc giữ phần lẻ dưới dạng số nguyên/chữ số.

Nếu nhập **datetime** không có timezone (naive), nhiều hàm có thể dựa vào timezone của host khi chuyển sang epoch. Hãy buộc người gửi cung cấp offset/timezone hoặc có chính sách xác nhận rõ, thay vì đoán.

### 10.2. JavaScript: Date theo milli giây, BigInt cho nano giây

~~~javascript
const iso = "2025-01-01T07:00:00.123+07:00";
const epochMs = Date.parse(iso);
const epochNs = BigInt(epochMs) * 1_000_000n;

console.log(epochMs);          // 1735689600123
console.log(epochNs.toString()); // 1735689600123000000
console.log(new Date(epochMs).toISOString());
// 2025-01-01T00:00:00.123Z
~~~

JavaScript **Date** thông thường có độ phân giải **milli giây**. Phép nhân bằng BigInt ở ví dụ trên chỉ đổi **đơn vị**, không thể tự phục hồi **micro/nano giây** đã không tồn tại trong đầu vào. Không parse số nano 19 chữ số thành Number rồi ghi lại vì có thể mất chính xác. Với JSON, BigInt không được stringify trực tiếp bằng JSON.stringify mặc định: chuyển thành **chuỗi**, hoặc dùng thư viện/serializer phù hợp với hợp đồng API.

## 11. Tình huống lỗi và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| Dữ liệu từ năm 2025 hiện thành năm 1970 | Gửi **ms** vào endpoint đang hiểu **ns** | So con số cuối line protocol với **precision** của URL/client |
| Điểm lệch đúng 7 giờ | Diễn giải giờ Việt Nam thành UTC hoặc ngược lại | So RFC3339 **có offset**, chuẩn hóa về Z |
| Dashboard ngày 01/01 có mẫu của 31/12 hoặc 02/01 | Lọc ngày UTC thay cho ngày địa phương | Đổi cả start/stop theo timezone nghiệp vụ |
| Ngày bị nhân đôi hoặc thiếu giờ trong báo cáo toàn cầu | DST hoặc thời gian địa phương mơ hồ | Dùng IANA timezone, ranh giới lịch đúng và instant UTC |
| InfluxDB ghi thành công nhưng không thấy mẫu | Sai range, retention, timestamp lịch sử hoặc giờ máy sai | Query khoảng tuyệt đối rộng và kiểm tra chính sách lưu giữ |
| Có điểm mới nhưng timestamp trông cũ | Mạng nghẽn, queue tồn, replay | So **event_time** với **received_at/now** |
| Truy vấn Flux và SQL khác nhãn thời gian | Khác quy ước gắn timestamp cửa sổ | So cửa sổ **[start, stop)** và vị trí gắn nhãn của từng hàm |
| Truyền timestamp ns qua JavaScript bị thay vài đơn vị | Number không giữ chính xác int64 nano | Dùng BigInt/chuỗi, kiểm tra serializer |
| Alert mất nhịp sensor không kích hoạt | Rule chỉ xét mẫu đang tồn tại | Thêm điều kiện thiếu dữ liệu/staleness |
| Dữ liệu chỉ sai vào ngày chuyển DST | Dùng 24h cố định thay cho ngày lịch | Dùng timezone và cửa sổ calendar-aware |
| Giá trị bị rút gọn .123456789 thành .123 | Client chỉ hỗ trợ millisecond | Chọn kiểu dữ liệu và parser giữ đủ precision |

**Quy trình kiểm tra nhanh:** (1) lấy payload thô; (2) ghi lại timestamp và **đơn vị**; (3) quy đổi thành RFC3339 **Z**; (4) kiểm tra event time so với server time; (5) xem retention; (6) chạy truy vấn [start, stop) theo UTC; (7) cuối cùng mới kiểm tra timezone và aggregation của dashboard.

## 12. Bài thực hành tự kiểm tra

**Bài 1 — Một instant, hai cách viết.** Hai chuỗi sau có giống instant không?

~~~text
A: 2025-01-01T07:00:00+07:00
B: 2025-01-01T00:00:00Z
~~~

**Đáp án:** Có, cả hai là **1735689600 giây** kể từ Unix epoch.

**Bài 2 — Phát hiện precision sai.** Client ghi **1735689600123** vào endpoint **/api/v2/write** nhưng quên **precision=ms**. Timestamp được hiểu thành gì?

**Đáp án:** API v2 mặc định **ns**, vì vậy số được hiểu là **1735689600123 nano giây** sau epoch, tức **1970-01-01T00:28:55.689600123Z**. Muốn ra **2025-01-01T00:00:00.123Z** thì dùng **precision=ms** hoặc chuyển timestamp thành **1735689600123000000 ns**.

**Bài 3 — Chọn khoảng lọc ngày địa phương.** Cần thống kê ngày 01/01/2025 tại Việt Nam. Nên dùng khoảng UTC nào?

**Đáp án:** **[2024-12-31T17:00:00Z, 2025-01-01T17:00:00Z)**. Cận dưới bao gồm; cận trên loại trừ.

**Bài 4 — Ranh giới truy vấn.** Một điểm đúng **2025-01-01T00:01:00Z** có thuộc cửa sổ **[00:00:00Z, 00:01:00Z)** không?

**Đáp án:** Không. Điểm đó thuộc cửa sổ tiếp theo bắt đầu lúc **00:01:00Z**.

**Bài 5 — Dữ liệu đến muộn.** Sensor đo lúc **10:00:00** và upload lúc **10:02:30**. Timestamp nên gắn ở point và chỉ số vận hành nào cần theo dõi?

**Đáp án:** Point nên mang **event time = 10:00:00** theo timezone/offset đã xác định; hệ thống theo dõi thêm **độ trễ ingest khoảng 150 giây** và độ tuổi của mẫu mới nhất. Nếu mất timestamp nguồn, cần công bố rằng dữ liệu đang được gắn **ingest time**, không diễn giải nhầm đó là lúc sensor đo.

## 13. Ghi nhớ và tài liệu chính thức

- **Một instant có thể có nhiều biểu diễn RFC3339; Unix timestamp đếm từ epoch và không chứa timezone.**
- **RFC3339 có offset hoặc Z** tránh mơ hồ khi trao đổi thời điểm giữa hệ thống.
- **Precision là hợp đồng API**, không đoán theo số chữ số; v1/v2 mặc định **ns**, native v3 Core mặc định **auto** nhưng nên khai báo rõ.
- **Giữ event time chuẩn** ở dữ liệu gốc; chọn timezone nghiệp vụ khi cần thống kê ngày/ca, còn timezone dashboard chỉ nên điều khiển cách hiển thị.
- **Chọn ngôn ngữ truy vấn đúng phiên bản:** InfluxQL ở 1.x, Flux ở OSS 2.x, SQL/InfluxQL ở 3 Core; quan sát quy tắc cận thời gian và kiểu epoch của từng hàm.

Tài liệu đối chiếu:

1. [RFC 3339 – Date and Time on the Internet: Timestamps (IETF)](https://datatracker.ietf.org/doc/html/rfc3339).
2. [InfluxDB OSS 2.x – Unix timestamp, precision, RFC3339 (glossary)](https://docs.influxdata.com/influxdb/v2/reference/glossary/).
3. [InfluxDB OSS 2.x – Write data with API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
4. [InfluxDB 3 Core – Write API và precision theo endpoint](https://docs.influxdata.com/influxdb3/core/api/write-data/).
5. [InfluxDB 3 Core – Line protocol](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
6. [Flux – time()](https://docs.influxdata.com/flux/v0/stdlib/universe/time/), [Flux – range()](https://docs.influxdata.com/flux/v0/stdlib/universe/range/), [Flux – int()](https://docs.influxdata.com/flux/v0/stdlib/universe/int/).
7. [InfluxDB OSS 1.x – Query API và epoch](https://docs.influxdata.com/influxdb/v1/api/query/), [InfluxQL time và timezone](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/).
8. [InfluxDB 3 Core – SQL CAST cho timestamp](https://docs.influxdata.com/influxdb3/core/query-data/sql/cast-types/), [Time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
9. [Flux timezone.location() và tác động lên cửa sổ](https://docs.influxdata.com/flux/v0/stdlib/timezone/location/).

> **Nguyên tắc vận hành:** Trước mọi câu hỏi “Dữ liệu ở đâu?”, hãy xác định **đơn vị timestamp**, **offset/timezone**, **lúc sự kiện xảy ra**, **ranh giới truy vấn** và **chính sách lưu giữ**. Năm thông tin này thường giải thích chính xác các sự cố dữ liệu chuỗi thời gian tưởng như mất hoặc sai.
