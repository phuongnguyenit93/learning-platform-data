# Chuẩn hóa ngày giờ, múi giờ và độ chính xác thời gian

**Chương:** Chuẩn hóa dữ liệu  
**Module:** `DATA_QUALITY`

Giả sử ba hệ thống gửi cùng một thời điểm đơn hàng được tạo:

~~~text
Hệ thống A: 2026-11-01T09:15:30.123+07:00
Hệ thống B: 2026-11-01T02:15:30.123Z
Hệ thống C: 2026-11-01 09:15:30.123
            source_zone_id = Asia/Ho_Chi_Minh
~~~

Theo hợp đồng nguồn đã xác nhận, cả ba có thể biểu diễn cùng một **thời điểm tuyệt đối (instant)**: `2026-11-01T02:15:30.123Z`. Tuy vậy, nếu hệ thống C **không** có thông tin múi giờ, chuỗi của nó **không đủ căn cứ** để khẳng định cùng instant. Nếu hệ thống D gửi một giá trị chỉ chính xác đến **giây** và ứng dụng tự thêm `.000`, độ phân giải của nguồn **không tự tăng thành millisecond**.

Trong các pipeline dữ liệu, lỗi chuẩn hóa thời gian gây ảnh hưởng dây chuyền: sai thứ tự sự kiện, ghép nhầm phiên bản lịch sử, đếm doanh thu vào sai ngày, phát hiện dữ liệu đến muộn giả, tính sai SLA và làm trùng hoặc bỏ sót bản ghi ở ranh giới batch.

**Chuẩn hóa dữ liệu thời gian** là quá trình chuyển những biểu diễn khác nhau về một **mô hình chung có định nghĩa rõ**, bảo toàn **ý nghĩa nghiệp vụ**, **múi giờ/offset**, **đơn vị epoch**, **độ phân giải** và **nguồn gốc** để có thể kiểm tra, so sánh và tái lập. Chuẩn hóa **không đồng nghĩa** với việc tự sửa thời gian nguồn cho khớp kỳ vọng hoặc chứng minh đồng hồ nguồn chính xác.

Bài học thuộc `DATA_QUALITY`: người học kết hợp kiểm tra **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** với data profiling, hợp đồng dữ liệu, quy tắc SQL/Java, nhận diện bất thường và kiểm soát pipeline.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **ngày lịch**, **giờ địa phương**, **offset**, **zone ID**, **instant UTC**, **thời điểm phát sinh** và **thời điểm ghi nhận**.
2. Thiết kế schema canonical và hợp đồng nguồn cho timestamp ISO 8601, epoch, date-only và local-time có zone.
3. Chuẩn hóa về UTC mà không làm mất **giờ/ngày nghiệp vụ địa phương** và bằng chứng raw.
4. Xử lý local-time **mơ hồ/không tồn tại** khi đổi giờ mùa hè (DST), offset không khớp zone, epoch sai đơn vị và ngày không hợp lệ.
5. Phân biệt **độ phân giải nguồn**, **độ chính xác lưu trữ**, **làm tròn** và **cắt bớt phần giây**; định lượng mất thông tin.
6. Viết PostgreSQL và Java 17+ triển khai chuyển đổi, phân loại kết quả, kiểm thử ranh giới, đếm tỷ lệ chuẩn hóa thành công và giám sát chất lượng.
7. Triển khai chuẩn hóa có version và khả năng nạp lại, không tạo timestamp giả hoặc vô tình thay đổi ý nghĩa thời gian lịch sử.

## 1. Xác định loại dữ liệu thời gian trước khi chuẩn hóa

Không phải mọi giá trị trông giống ngày-giờ đều có thể chuyển ngay thành UTC. Cần xác định **ý nghĩa** và **đơn vị** từng trường.

| Loại | Ví dụ | Ý nghĩa | Dạng canonical phù hợp |
| --- | --- | --- | --- |
| **Instant** | `2026-11-01T02:15:30.123Z` | Một thời điểm duy nhất trên trục UTC. | `TIMESTAMPTZ`/`Instant` kèm provenance. |
| **Offset date-time** | `2026-11-01T09:15:30.123+07:00` | Ngày-giờ địa phương cộng offset xác định instant. | UTC instant, giữ offset/raw. |
| **Zoned date-time** | Local `09:15` kèm `Asia/Ho_Chi_Minh` | Local time theo quy tắc một vùng; cần kiểm tra DST. | UTC instant và zone ID, nếu xác định duy nhất. |
| **Local date-time** | `2026-11-01 09:15:30` không có zone | Không xác định được instant nếu không có hợp đồng vùng. | Giữ local time và trạng thái `UNKNOWN_ZONE`. |
| **Local date** | `2026-11-01` | Một ngày theo lịch; không có một instant duy nhất. | `DATE`/`LocalDate`; kèm zone nghiệp vụ nếu cần. |
| **Local time-of-day** | `09:30:00` | Một giờ trong ngày, không gắn với ngày/instant. | `TIME`/`LocalTime`, không tự đổi sang UTC. |
| **Epoch timestamp** | `1793499330123` (ví dụ kiểu millisecond) | Số đơn vị tính từ mốc epoch xác định. | UTC instant **chỉ sau khi xác minh đơn vị và epoch**. |
| **Duration** | `PT15M` hoặc 900 giây | Khoảng thời gian dài bao nhiêu, **không phải ngày-giờ**. | `INTERVAL`/`Duration` hoặc số với đơn vị rõ. |
| **Business schedule** | `delivery_date = 2026-11-02` | Ngày giao dự kiến, không chứng minh sự kiện đã xảy ra. | Local date theo vùng và lịch nghiệp vụ; không gắn cờ “event time tương lai” tùy ý. |

### 1.1. Sự kiện xảy ra và sự kiện được xử lý là hai mốc khác nhau

Một bản ghi có thể mang:

- `event_at_raw`: giá trị nguồn tuyên bố thời điểm nghiệp vụ xảy ra.
- `event_at_utc`: instant được **parse/chuẩn hóa** từ nguồn, khi đủ điều kiện.
- `gateway_received_at`: khi hệ thống tiếp nhận ghi nhận sự kiện.
- `ingested_at`: khi dữ liệu được nạp/ghi bền vững.
- `ready_at`: khi kết quả được dùng ở downstream.
- `as_of`: mốc đánh giá/snapshot.

Đổi tất cả thành `TIMESTAMPTZ` **không làm chúng có cùng ngữ nghĩa**. Nếu `event_at_raw` thiếu zone, thay bằng `ingested_at` rồi vẫn gọi là “event time” là **thay đổi ý nghĩa dữ liệu**; cần lưu trường suy diễn tách biệt và chính sách rõ.

### 1.2. Chuẩn hóa khác với xác minh sự thật

Khi chuỗi `2026-11-01T09:15:30+07:00` được parse thành `2026-11-01T02:15:30Z`, phép chuyển này có thể **đúng kỹ thuật**. Nhưng thiết bị nguồn vẫn có thể chạy nhanh 7 phút hoặc gắn nhầm timestamp của lần upload thay vì sự kiện.

Vì vậy nên tách:

| Kiểm soát | Câu hỏi | Trạng thái ví dụ |
| --- | --- | --- |
| **Parse/format validity** | Chuỗi có tuân thủ định dạng và là ngày-giờ có thật không? | `PARSED` / `INVALID_FORMAT`. |
| **Zone resolution** | Có xác định được instant duy nhất không? | `RESOLVED` / `AMBIGUOUS_LOCAL_TIME` / `UNKNOWN_ZONE`. |
| **Precision preservation** | Có phải giảm độ chi tiết khi chuẩn hóa/lưu không? | `LOSSLESS` / `TRUNCATED_PRECISION`. |
| **Clock trust/accuracy** | Nguồn có gắn thời gian đúng sự thật không? | `VERIFIED_CLOCK` / `CLOCK_UNVERIFIED`. |
| **Timeliness** | Dữ liệu có tới điểm dùng trước SLA không? | `READY_ON_TIME` / `LATE` / `UNKNOWN`. |

**Chuẩn hóa thành công chỉ là điều kiện cần** cho một số phép đo timeliness/accuracy, không phải bằng chứng tất cả phép đo ấy đều PASS.

## 2. UTC, offset, zone ID và giờ địa phương

### 2.1. Một instant có nhiều cách biểu diễn

~~~text
2026-11-01T02:15:30.123Z
2026-11-01T09:15:30.123+07:00
2026-10-31T22:15:30.123-04:00
~~~

Ba chuỗi trên cùng mô tả một instant. Phần ngày theo địa phương **khác nhau**: một sự kiện thuộc **01/11 theo giờ Việt Nam** nhưng **31/10 theo offset -04:00**. Vì vậy việc chuẩn hóa instant và việc báo cáo theo **ngày nghiệp vụ** là hai tác vụ khác nhau.

- **UTC/`Z`:** mốc quy chiếu cho instant.
- **Offset `+07:00`:** chênh lệch của đồng hồ địa phương so với UTC tại thời điểm cụ thể.
- **Zone ID `Asia/Ho_Chi_Minh`:** quy tắc thời gian của vùng, có thể dựa vào lịch sử và cơ sở dữ liệu múi giờ.
- **Local date-time:** biểu diễn ngày-giờ thiếu thông tin để trở thành một instant nếu không có offset/zone xác định.

Không được lưu `2026-11-01 09:15` và coi máy nào đọc cũng tự hiểu là giờ Việt Nam. Cùng một chuỗi không có zone có thể được giải thích khác giữa hai server.

### 2.2. Offset không phải zone ID

Tại một thời điểm, `America/New_York` có thể dùng `-04:00`; vào một thời điểm khác dùng `-05:00`. Offset `-04:00` trong một bản ghi cho phép suy ra instant **của bản ghi đó**; nhưng không tự nói được quy tắc zone cho các tháng sau.

Đối với hệ thống phải tái tính **ngày địa phương**, lịch xử lý theo địa phương hoặc thời điểm có hiệu lực, nên giữ:

1. `source_zone_id` nếu được nguồn hoặc data contract xác nhận.
2. `source_offset_text` nếu input có offset tường minh.
3. `event_at_raw` để truy vết biểu diễn ban đầu.
4. `event_at_utc` để so sánh/sắp thứ tự trên cùng trục instant.
5. `business_local_date` được xác định theo **zone nghiệp vụ được duyệt**, không tự lấy ngày UTC.

### 2.3. DST: giờ địa phương có thể có hai hoặc không có instant

Ví dụ trong `America/New_York` năm 2026:

| Dữ liệu nguồn | Kết quả đúng |
| --- | --- |
| `2026-11-01T01:30:00`, zone New York, **không có offset** | **AMBIGUOUS_LOCAL_TIME**: giờ 01:30 xảy ra hai lần khi kết thúc DST. |
| `2026-11-01T01:30:00-04:00`, zone New York | UTC `2026-11-01T05:30:00Z`. |
| `2026-11-01T01:30:00-05:00`, zone New York | UTC `2026-11-01T06:30:00Z`. |
| `2026-03-08T02:30:00`, zone New York, thiếu offset | **NONEXISTENT_LOCAL_TIME**: giờ này bị bỏ qua khi bắt đầu DST. |
| `2026-11-01T01:30:00-06:00`, zone New York | **OFFSET_ZONE_CONFLICT** theo quy tắc New York tại thời điểm này. |

**Không tự**:

- Chọn offset đầu tiên hoặc cuối cùng trong giờ DST overlap.
- Đẩy `02:30` không tồn tại lên `03:30` để “parse thành công”.
- Giả định offset hiện tại của một vùng đúng cho mọi thời điểm trong lịch sử.

Nếu hợp đồng nguồn có quy tắc giải mơ hồ được phê duyệt, lưu **quy tắc, version và trạng thái đã áp dụng**; một phép suy đoán không có căn cứ không phải chuẩn hóa lossless.

### 2.4. Giờ Việt Nam trong ví dụ

Với các ngày năm 2026 trong bài, `Asia/Ho_Chi_Minh` tương ứng UTC+07 và không có lần chuyển DST. Dù vậy, nếu nguồn gửi `2026-11-01 09:15` **không có offset và không có zone đáng tin**, vẫn phải để `UNKNOWN_ZONE`. Việc ứng dụng được triển khai ở Việt Nam **không tự xác nhận** mọi nguồn đều dùng giờ Việt Nam.

### 2.5. Ngày nghiệp vụ phải được xác định riêng

Giả sử có instant:

~~~text
event_at_utc = 2026-11-01T18:30:00Z
~~~

- Theo UTC: ngày **01/11/2026**.
- Theo `Asia/Ho_Chi_Minh`: **02/11/2026 01:30**.

Nếu KPI doanh thu được chốt theo ngày ở Việt Nam, bản ghi phải thuộc **02/11**, không phải 01/11. Một hệ thống lưu đúng UTC nhưng tính `DATE(event_at_utc)` phụ thuộc session timezone vẫn có thể tạo **ngày báo cáo khác nhau** giữa các môi trường.

Quy tắc nghiệp vụ phải nêu: **ngày theo UTC, ngày cửa hàng, ngày tenant, ngày tại nơi phát sinh hay ngày theo billing cycle**? Nếu hợp đồng chỉ lưu `LocalDate`, không tự tạo instant 00:00 UTC rồi cho rằng đã tái hiện được ngày theo vùng.

## 3. Hợp đồng định dạng và độ chính xác của thời gian

### 3.1. Định dạng canonical được khuyến nghị

Với một trường biểu diễn **instant**, hợp đồng có thể yêu cầu:

~~~text
event_at_raw                = "2026-11-01T09:15:30.123456+07:00"
event_at_utc                = 2026-11-01T02:15:30.123456Z
source_offset               = "+07:00"
source_zone_id              = "Asia/Ho_Chi_Minh"
source_precision            = "MICROSECOND"
stored_precision            = "MICROSECOND"
normalization_state         = "NORMALIZED_EXACT"
normalization_rule_version  = "TS-NORM-v1"
~~~

Đây là **ví dụ về hợp đồng**, không phải một định dạng bắt buộc cho mọi hệ thống. Những trường `LocalDate` hoặc `LocalTime` có ngữ nghĩa riêng và **không** nên bị ép vào schema instant.

Nguyên tắc:

- **Nhận dạng đầu vào rõ:** offset ISO 8601, local+zone, epoch millis, date-only; không đoán kiểu chỉ bằng số ký tự.
- **Yêu cầu định nghĩa source:** field mô tả thời điểm gì, ai gắn timestamp, có thể sửa không?
- **Chuẩn hóa có xác nhận:** date-time có offset tường minh thường xác định instant; local-time cần zone và kiểm tra DST.
- **Giữ bản gốc:** không thay `event_at_raw` bằng chuỗi chuẩn hóa.
- **Ghi trạng thái và version:** có thể tái tạo kết quả khi parser, schema hoặc tzdb thay đổi.
- **Không nhân tạo độ phân giải:** biết ngày mà tự thêm 00:00:00 không biến nó thành đo ở độ chính xác giây.

### 3.2. ISO 8601 và cú pháp nên chấp nhận

Ví dụ hợp đồng ưu tiên những chuỗi ISO có offset:

~~~text
2026-11-01T02:15:30Z
2026-11-01T09:15:30+07:00
2026-11-01T09:15:30.123456+07:00
~~~

Không tự coi những chuỗi sau là tương đương:

~~~text
01/11/2026 09:15       -- có thể bị hiểu ngày/tháng hoặc tháng/ngày
2026-11-01 09:15       -- local time thiếu offset/zone
2026-02-30T09:15:00Z   -- ngày không tồn tại
2026-11-01T09:15:00    -- thiếu offset nếu hợp đồng là instant
~~~

Nếu hệ thống bắt buộc nhận nhiều định dạng legacy, nên khai báo **`source_format_version` / `date_pattern`** theo nguồn, chứ không đoán kiểu tùy ý: một parser “thử mọi format đến khi thành công” có thể biến `03/04/2026` thành **03/04** hoặc **04/03** mà không có cách kiểm toán.

### 3.3. Epoch phải khai báo đơn vị

Unix epoch thường lấy mốc `1970-01-01T00:00:00Z`, nhưng giá trị số có thể biểu thị:

| Cách ghi | Đơn vị | Cách chuyển chuẩn |
| --- | --- | --- |
| `epoch_seconds` | Giây kể từ epoch. | `Instant.ofEpochSecond(seconds)`. |
| `epoch_millis` | Millisecond kể từ epoch. | `Instant.ofEpochMilli(milliseconds)`. |
| `epoch_micros` | Microsecond kể từ epoch. | Chia theo `floorDiv/floorMod` khi có thời điểm trước 1970. |
| `epoch_nanos` | Nanosecond kể từ epoch. | Cần kiểu dữ liệu đủ biên và chuẩn hóa theo độ phân giải lưu. |

**Không suy đơn vị bằng “13 chữ số là millis” như một chuẩn tuyệt đối**: dữ liệu lịch sử rất gần epoch, thời điểm ở xa hoặc ID không phải timestamp đều có thể phá vỡ heuristic. Schema phải ghi **đơn vị** và **mốc quy chiếu**; nếu thiếu, trả `UNKNOWN_EPOCH_UNIT`.

Ví dụ cùng một số:

~~~text
epoch_seconds = 1000      -> 1970-01-01T00:16:40Z
epoch_millis  = 1000      -> 1970-01-01T00:00:01Z
~~~

Hai cách hiểu khác **999 giây**, dù cùng trường số nguyên. Sai đơn vị có thể đẩy sự kiện sang năm không hợp lý, làm hỏng thứ tự, kiểm tra dữ liệu trễ và nạp bù.

### 3.4. Ngày chỉ có DATE không nên ép thành timestamp

`2026-11-02` là một **ngày lịch**. Nó không xác định một thời điểm duy nhất nếu không kèm quy tắc chuyển như “bắt đầu ngày theo `Asia/Ho_Chi_Minh`”.

Nếu cần truy vấn sự kiện trong **ngày nghiệp vụ**, tạo hai instant đại diện ranh giới **[đầu ngày, đầu ngày kế tiếp)** theo zone đã duyệt. Đó là **khoảng lọc**, không phải việc tuyên bố một date-only tự thân mang timestamp chính xác đến nanosecond.

## 4. Độ phân giải, độ chính xác lưu trữ và mất thông tin

Trong dữ liệu thời gian, ba khái niệm thường bị trộn:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Resolution nguồn** | Mức nhỏ nhất nguồn phân biệt/ghi nhận được. | Thiết bị chỉ báo thời gian đến **giây**. |
| **Precision biểu diễn** | Số chữ số phần giây được cung cấp hoặc hỗ trợ trong kiểu dữ liệu. | `2026-11-01T09:15:30.123456+07:00` có 6 chữ số phần giây. |
| **Accuracy thực tế** | Mốc ghi có gần thời điểm sự kiện thực không? | Timestamp có 6 chữ số nhưng đồng hồ lệch **4 phút** vẫn không chính xác. |

**Sáu chữ số thập phân không có nghĩa đồng hồ chính xác đến microsecond**. Các chữ số có thể do phần mềm tự điền hoặc đồng hồ bị sai.

### 4.1. Cắt bớt và làm tròn là hai chính sách khác nhau

Giả sử timestamp nguồn:

~~~text
2026-11-01T09:15:30.123789+07:00
~~~

Nếu đầu ra chỉ lưu **millisecond**:

- **Cắt bớt/truncate:** `09:15:30.123` (mất 789 microsecond).
- **Làm tròn gần nhất/round:** `09:15:30.124` (lệch +211 microsecond).

Cả hai đều là phép chuyển **có mất thông tin**. Phải chốt policy có version, không mặc định rằng cắt và làm tròn tạo cùng kết quả.

Với `09:15:30.999789`, phép **làm tròn millisecond** có thể chuyển sang **09:15:31.000** và làm đổi thứ tự so với những sự kiện ở ranh giới. Một timestamp gần cuối ngày có thể chuyển **sang ngày kế tiếp**.

### 4.2. Độ phân giải nguồn không tăng khi thêm chữ số 0

~~~text
Nguồn gốc:        2026-11-01T09:15:30+07:00
Sau khi thêm .000: 2026-11-01T09:15:30.000+07:00
~~~

Chưa có bằng chứng nguồn biết sự kiện xảy ra tại đúng **millisecond 000**. Dấu `.000` chỉ là cách biểu diễn **thêm chữ số**, không tạo thông tin đo mới. Nên giữ `source_precision=SECOND` dù lưu canonical bằng kiểu có thể biểu diễn microsecond.

Tương tự, một cột `DATE` không tự đủ cho SLA 5 phút. Trường chỉ có ngày phải được xử lý như **calendar date**, hoặc có chính sách gán thời điểm diễn giải và trạng thái `INFERRED_TIME`, không gọi là timestamp từ nguồn.

### 4.3. Quy tắc so sánh sau giảm precision

Nếu hai nguồn có độ chi tiết khác nhau:

~~~text
Nguồn A: 2026-11-01T09:15:30+07:00
Nguồn B: 2026-11-01T09:15:30.700+07:00
~~~

**Không thể mặc nhiên nói hai sự kiện có cùng instant** chỉ vì đều thuộc giây 30. Có ít nhất ba cách dùng:

1. **Exact instant equality:** yêu cầu hai instant sau parse bằng nhau; dữ liệu A tương ứng mốc `09:15:30.000` khi biểu diễn, khác B.
2. **Same time bucket:** so hai bản ghi thuộc cùng **giây** với quy tắc cắt ở độ chi tiết giây đã duyệt.
3. **Tolerance comparison:** so sai lệch không vượt một ngưỡng do nghiệp vụ duyệt, với đơn vị và độ bất định rõ.

Tùy mục đích, cả ba cách đều có thể hữu ích, nhưng **kết luận khác nhau**. Quy tắc `same-second` không chứng minh một thiết bị có đồng hồ chính xác đến millisecond.

### 4.4. Precision và cửa sổ batch

Giả sử cửa sổ nạp được định nghĩa `[10:00:00.000,10:01:00.000)`. Một event tại `10:00:59.999789` thuộc cửa sổ đầu. Nếu **làm tròn đến giây** trước khi xác định cửa sổ, nó có thể thành `10:01:00` và bị đưa sang cửa sổ kế.

**Nguyên tắc:** dùng **instant gốc có độ chi tiết tốt nhất có sẵn** cho chọn khoảng và sắp thứ tự khi phù hợp; chuẩn hóa/làm tròn theo chính sách downstream **sau** khi đã xác định grain và cửa sổ nghiệp vụ. Nếu hệ thống cố ý định nghĩa window trên timestamp đã làm tròn, phải công bố rõ và kiểm thử biên.

## 5. Thiết kế mô hình canonical không đánh mất provenance

Một bảng chuẩn hóa nên giữ cả **giá trị gốc**, **ý nghĩa**, **biểu diễn đã chuẩn** và **trạng thái**.

~~~text
standardized_event_times(
    ingest_id               BIGINT,
    tenant_id               TEXT,
    source_system           TEXT,
    event_id                TEXT,
    raw_event_time          TEXT,
    input_kind              TEXT,         -- OFFSET_DATETIME / LOCAL_WITH_ZONE
                                         -- EPOCH_MILLIS / DATE_ONLY / ...
    source_zone_id          TEXT,
    source_offset_text      TEXT,
    source_precision        TEXT,         -- DATE / SECOND / MILLISECOND / ...
    target_precision        TEXT,
    event_at_utc            TIMESTAMPTZ,
    business_local_date     DATE,
    normalization_state     TEXT,
    precision_loss          BOOLEAN,
    normalization_version   TEXT,
    gateway_received_at     TIMESTAMPTZ,
    recorded_at             TIMESTAMPTZ
)
~~~

**Quy định minh họa:**

- Với `OFFSET_DATETIME` và `EPOCH_MILLIS` hợp lệ, có thể tạo `event_at_utc`.
- Với `LOCAL_WITH_ZONE`, chỉ tạo instant nếu zone có căn cứ và thời điểm không thuộc DST gap/overlap, hoặc được giải theo chính sách có version.
- Với `DATE_ONLY`, có thể giữ `business_local_date` nhưng **không** tự tạo `event_at_utc`. Đây có thể là bản ghi **hợp lệ** cho field ngày, nhưng không đủ điều kiện cho rule instant.
- Với đầu vào lỗi, giữ raw và ghi `normalization_state`; không gán `event_at_utc=NOW()`.
- `source_precision` mô tả **độ chi tiết nguồn**, không chỉ độ dài chuỗi sau xuất.
- `precision_loss` ghi nhận thay đổi độ chi tiết; cần thêm `precision_policy_version` hoặc ghi policy trong `normalization_version`.
- `gateway_received_at` dùng để đo pipeline khi được hệ thống kiểm soát, không thay thế `event_at_utc` do nguồn khai báo.

### 5.1. Phân loại trạng thái

| Trạng thái | Khi nào | Có instant canonical? |
| --- | --- | --- |
| `NORMALIZED_EXACT` | Parse, xác định instant, giữ nguyên độ chi tiết được biểu diễn. | **Có**. |
| `NORMALIZED_TRUNCATED` | Parse được nhưng giảm precision có chủ ý (có ghi policy). | **Có**, nhưng **có mất thông tin**. |
| `DATE_ONLY` | Đầu vào là ngày lịch hợp lệ, không có giờ. | **Không**; chỉ có `LocalDate`. |
| `UNKNOWN_ZONE` | Input local date-time nhưng thiếu vùng được xác nhận. | Không. |
| `AMBIGUOUS_LOCAL_TIME` | Local-time khớp hai offset trong DST overlap. | Không, trừ khi có chính sách giải mơ hồ. |
| `NONEXISTENT_LOCAL_TIME` | Local-time thuộc DST gap. | Không, trừ khi chính sách nguồn có cách xử lý có căn cứ. |
| `OFFSET_ZONE_CONFLICT` | Input có offset nhưng offset không hợp lệ cho zone được xác nhận tại local-time đó. | Không cho phép công bố như chuẩn hóa xác thực theo zone. |
| `UNKNOWN_EPOCH_UNIT` | Có số epoch nhưng hợp đồng không nêu giây/millisecond/... | Không. |
| `INVALID_INPUT` | Ngày không tồn tại, chuỗi sai định dạng, epoch ngoài miền kiểu dữ liệu. | Không. |
| `CHECK_ERROR` | Parser/registry hoặc snapshot bị lỗi, không thể kiểm tra. | Chưa xác minh; không coi PASS. |

**Không nên dùng một trạng thái `PASS` cho mọi việc**. Một dòng có `NORMALIZED_EXACT` vẫn có thể bị nghi **clock skew**, sai timezone nguồn, trùng event ID hoặc đến muộn. Các rule khác cần dữ kiện này nhưng phải trả trạng thái riêng.

### 5.2. Khi nhiều nguồn biểu diễn cùng instant

Sau khi chuẩn hóa thành instant, có thể kiểm tra **nhất quán** giữa hai nguồn: `event_at_utc` của A và B trùng nhau đến precision theo hợp đồng. Nhưng đó **không tự chứng minh** cả hai đang nói về **cùng một sự kiện**. Cần khóa đối tượng logic, loại timestamp (created/paid/settled), namespace và mốc event-time tương ứng.

## 6. Quy trình chuẩn hóa có thể tái lập

### 6.1. Các bước theo thứ tự có lý do

1. **Thu thập raw và hợp đồng nguồn:** tên trường, loại timestamp, zone/offset, epoch unit, precision, ý nghĩa nghiệp vụ và version.
2. **Kiểm tra dữ liệu bắt buộc:** raw input, khóa nguồn, trường đơn vị/zone khi loại input yêu cầu; thiếu → trạng thái cụ thể.
3. **Parse chặt:** kiểm tra cú pháp và ngày-giờ có thật; không tự chấp nhận `2026-02-30` hay đổi `03/04` theo locale server.
4. **Resolve time zone:** offset tường minh, hoặc local-time + zone được xác nhận; kiểm tra DST overlap/gap và offset-zone consistency.
5. **Chuẩn hóa instant:** xuất UTC; giữ original offset, zone và raw.
6. **Xử lý precision theo chính sách:** cắt/làm tròn có chủ ý, ghi mất thông tin và source resolution; không tùy tiện thay timestamp khi thiếu dữ liệu.
7. **Tính business local date khi cần:** dùng zone nghiệp vụ của nguồn/tenant, không dùng session timezone ngầm.
8. **Kiểm tra tính hợp lý khác:** clock trust, event time trong khoảng hợp đồng, thứ tự mốc, duplicate event, SLA; những kết quả này **không gộp** vào việc parse.
9. **Xuất bản có trạng thái:** chỉ đưa instant đã đạt ngưỡng yêu cầu vào downstream; dòng lỗi được cách ly/giữ raw để sửa.
10. **Giám sát và nạp lại:** báo tỷ lệ theo nguồn, ghi version, sửa contract/parser có kiểm chứng rồi reprocess idempotent.

### 6.2. Ví dụ dữ liệu cần phân loại

| ID | Đầu vào | Metadata | Kết quả |
| --- | --- | --- | --- |
| T1 | `2026-11-01T09:15:30.123+07:00` | `OFFSET_DATETIME` | `NORMALIZED_EXACT` → `2026-11-01T02:15:30.123Z`. |
| T2 | `2026-11-01T02:15:30.123Z` | `OFFSET_DATETIME` | `NORMALIZED_EXACT` → cùng instant T1. |
| T3 | `2026-11-01T09:15:30.123` | `LOCAL_WITH_ZONE`, `Asia/Ho_Chi_Minh` | `NORMALIZED_EXACT` → cùng instant T1. |
| T4 | `2026-11-01T09:15:30.123` | Không có zone được duyệt | `UNKNOWN_ZONE`. |
| T5 | `2026-11-01T01:30:00` | `LOCAL_WITH_ZONE`, `America/New_York` | `AMBIGUOUS_LOCAL_TIME`. |
| T6 | `2026-03-08T02:30:00` | `LOCAL_WITH_ZONE`, `America/New_York` | `NONEXISTENT_LOCAL_TIME`. |
| T7 | `2026-11-01T01:30:00-04:00` | `OFFSET_DATETIME`, zone New York | UTC `05:30Z`, `NORMALIZED_EXACT`. |
| T8 | `2026-11-01T01:30:00-05:00` | `OFFSET_DATETIME`, zone New York | UTC `06:30Z`, `NORMALIZED_EXACT`. |
| T9 | `2026-11-01T01:30:00-06:00` | `OFFSET_DATETIME`, zone New York | `OFFSET_ZONE_CONFLICT`. |
| T10 | `2026-02-30T09:00:00Z` | `OFFSET_DATETIME` | `INVALID_INPUT`. |
| T11 | `2026-11-02` | `DATE_ONLY` | `LocalDate(2026-11-02)`, không có instant. |
| T12 | Số `1000` | `EPOCH_MILLIS` | Instant `1970-01-01T00:00:01Z`. |
| T13 | Số `1000` | Không nêu epoch unit | `UNKNOWN_EPOCH_UNIT`. |
| T14 | `2026-11-01T09:15:30.123789+07:00` | Source microsecond, output millisecond, truncate | `NORMALIZED_TRUNCATED` → `02:15:30.123Z`; mất 789 µs. |

**Phân biệt T5/T6/T9:** T5 có **hai instant khả dĩ**, T6 **không có instant phù hợp**, T9 có offset xác định một instant nhưng **mâu thuẫn với zone được xác nhận**. Hành động điều tra có thể khác nhau, không gộp chúng thành “timestamp sai format”.

## 7. PostgreSQL: xử lý timestamp có offset và zone

Trong PostgreSQL:

- `TIMESTAMP WITHOUT TIME ZONE` lưu ngày-giờ **không gắn instant**.
- `TIMESTAMP WITH TIME ZONE` (`TIMESTAMPTZ`) biểu diễn **instant**, và khi hiển thị đổi theo `TimeZone` của session. Cột này **không giữ nguyên zone ID hoặc offset đầu vào**.
- `DATE` là ngày lịch, không phải timestamp lúc 00:00 UTC.
- Độ chính xác phần giây của `TIMESTAMP(p)`/`TIMESTAMPTZ(p)` dùng `p` chữ số, với `p` từ 0 đến 6 trong PostgreSQL. Không coi `p=6` là chứng nhận đồng hồ nguồn chính xác đến microsecond.

**SQL dưới đây minh họa trên PostgreSQL**, không chạy vào production. Truy vấn áp dụng cho giá trị đã có offset hợp lệ hoặc đã được xác nhận zone; không coi cast tự động là công cụ xác minh clock trust.

### 7.1. Hai offset biểu diễn cùng instant

~~~sql
SELECT
    TIMESTAMPTZ '2026-11-01 09:15:30.123+07'
        = TIMESTAMPTZ '2026-11-01 02:15:30.123+00'
        AS same_instant,
    TIMESTAMPTZ '2026-11-01 02:15:30.123+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS local_vietnam,
    TIMESTAMPTZ '2026-11-01 02:15:30.123+00'
        AT TIME ZONE 'America/New_York'
        AS local_new_york;
~~~

Kết quả `same_instant = true`. Thời gian địa phương Việt Nam là `09:15:30.123` ngày 01/11; ở New York là `22:15:30.123` ngày 31/10 (theo offset đúng của thời điểm này).

### 7.2. Hai chiều của `AT TIME ZONE` khác nhau

~~~sql
-- Dạng 1: instant -> local timestamp theo zone.
SELECT
    TIMESTAMPTZ '2026-11-01 02:15:30.123+00'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS local_display;

-- Dạng 2: local timestamp -> instant, CHỈ khi source zone đáng tin.
SELECT
    TIMESTAMP '2026-11-01 09:15:30.123'
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS interpreted_instant;
~~~

Khi toán hạng đầu là `TIMESTAMPTZ`, `AT TIME ZONE` trả **`TIMESTAMP WITHOUT TIME ZONE`** để biểu diễn giờ địa phương. Khi đầu là `TIMESTAMP WITHOUT TIME ZONE`, toán tử diễn giải local time theo zone và trả **`TIMESTAMPTZ`**.

**Lưu ý DST:** PostgreSQL có cách giải một số thời điểm local-time mơ hồ/không tồn tại theo quy tắc engine. Đối với nguồn cần độ chính xác cao, **kiểm tra DST overlap/gap trước** (ví dụ ở Java) thay vì chỉ cast/`AT TIME ZONE` rồi giả định instant luôn đúng.

### 7.3. Ngày nghiệp vụ theo zone, không phụ thuộc session

~~~sql
WITH events(event_id, event_at_utc) AS (
    VALUES
        ('A', TIMESTAMPTZ '2026-11-01 18:30:00+00'),
        ('B', TIMESTAMPTZ '2026-11-01 02:15:30.123+00')
)
SELECT
    event_id,
    event_at_utc,
    (event_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS vietnam_business_date,
    (event_at_utc AT TIME ZONE 'America/New_York')::date
        AS new_york_business_date
FROM events
ORDER BY event_id;
~~~

Với A, `vietnam_business_date = 2026-11-02`, còn `new_york_business_date = 2026-11-01`. Đừng dùng `event_at_utc::date` với session timezone mặc định khi hợp đồng yêu cầu ngày theo zone cụ thể.

### 7.4. Truy vấn ngày nghiệp vụ dùng ranh giới [start, end)

Khi lọc ngày **01/11/2026 theo Việt Nam**, chuyển **hai đầu ngày** từ local date của zone sang instant:

~~~sql
WITH bounds AS (
    SELECT
        TIMESTAMP '2026-11-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS from_utc,
        TIMESTAMP '2026-11-02 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS to_utc
)
SELECT
    COUNT(*) AS events_in_vietnam_day
FROM standardized_events AS e
CROSS JOIN bounds AS b
WHERE e.event_at_utc >= b.from_utc
  AND e.event_at_utc < b.to_utc
  AND e.normalization_state IN (
      'NORMALIZED_EXACT', 'NORMALIZED_TRUNCATED'
  );
~~~

**Quy ước:** ngày nghiệp vụ là khoảng **[đầu ngày địa phương, đầu ngày kế tiếp)**. Không dùng `BETWEEN 00:00 AND 23:59:59` vì có thể bỏ microsecond cuối ngày hoặc chồng biên.

Với vùng có DST, **không cộng `INTERVAL '24 hours'` vào một instant đầu ngày rồi giả định luôn được đầu ngày hôm sau**. Ngày kết thúc DST có thể dài 25 giờ, ngày bắt đầu DST có thể 23 giờ. Hãy chuyển **mỗi đầu ngày địa phương** sang instant theo zone.

### 7.5. Truncation và rounding trong PostgreSQL

~~~sql
SELECT
    TIMESTAMPTZ '2026-11-01 09:15:30.123789+07'
        AS original_instant,
    date_trunc(
        'milliseconds',
        TIMESTAMPTZ '2026-11-01 09:15:30.123789+07'
    ) AS truncated_to_millisecond,
    TIMESTAMPTZ(3) '2026-11-01 09:15:30.123789+07'
        AS stored_with_three_fraction_digits;
~~~

Trong ví dụ dương theo lịch hiện đại:

- `date_trunc('milliseconds', ...)` cắt xuống `.123`.
- `TIMESTAMPTZ(3)` giới hạn **ba chữ số phần giây** khi lưu/ép kiểu, có thể **làm tròn** thành `.124`.

**Hai phép không tương đương.** Trước khi áp dụng xuống dữ liệu thật, xác nhận behavior của kiểu đích và JDBC/driver. Không chọn `TIMESTAMPTZ(3)` rồi tuyên bố dữ liệu đã được “truncate” nếu thực tế engine làm tròn.

### 7.6. Epoch: chuyển đổi có đơn vị

~~~sql
SELECT
    to_timestamp(1000::double precision)
        AS epoch_seconds_1000,
    to_timestamp(
        1000::double precision / 1000.0
    ) AS epoch_millis_1000;
~~~

Truy vấn chỉ để chứng minh **đơn vị khác nhau cho kết quả khác nhau**. `to_timestamp(double precision)` dùng số giây Unix epoch và biểu diễn dạng floating point trong ví dụ; với yêu cầu precision cao hoặc giá trị cực lớn, cần chiến lược số nguyên/`NUMERIC` được thử nghiệm để tránh lỗi làm tròn do dấu phẩy động, ví dụ chuyển sang `Instant.ofEpochMilli` ở Java rồi gửi qua JDBC bằng kiểu thời gian phù hợp.

Không để hệ thống tự suy đơn vị bằng số chữ số rồi gọi đó là hợp đồng nguồn.

## 8. SQL: schema chuẩn hóa và kiểm tra chất lượng

### 8.1. Ví dụ bảng canonical có kiểm soát trạng thái

Giả sử ingestion giữ raw ở bảng riêng với `ingest_id`; phần chuẩn hóa được lưu vào:

~~~sql
CREATE TABLE standardized_events (
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT,
    raw_event_time TEXT,
    input_kind TEXT NOT NULL CHECK (
        input_kind IN (
            'OFFSET_DATETIME', 'LOCAL_WITH_ZONE',
            'EPOCH_MILLIS', 'DATE_ONLY'
        )
    ),
    source_zone_id TEXT,
    source_precision TEXT NOT NULL,
    normalization_version TEXT NOT NULL,
    event_at_utc TIMESTAMPTZ(6),
    business_local_date DATE,
    normalization_state TEXT NOT NULL,
    precision_loss BOOLEAN NOT NULL DEFAULT FALSE,
    gateway_received_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT chk_normalization_state CHECK (
        normalization_state IN (
            'NORMALIZED_EXACT',
            'NORMALIZED_TRUNCATED',
            'DATE_ONLY',
            'UNKNOWN_ZONE',
            'AMBIGUOUS_LOCAL_TIME',
            'NONEXISTENT_LOCAL_TIME',
            'OFFSET_ZONE_CONFLICT',
            'UNKNOWN_EPOCH_UNIT',
            'INVALID_INPUT',
            'CHECK_ERROR'
        )
    ),
    CONSTRAINT chk_instant_presence CHECK (
        (
            normalization_state IN (
                'NORMALIZED_EXACT', 'NORMALIZED_TRUNCATED'
            )
            AND event_at_utc IS NOT NULL
        )
        OR (
            normalization_state NOT IN (
                'NORMALIZED_EXACT', 'NORMALIZED_TRUNCATED'
            )
            AND event_at_utc IS NULL
        )
    ),
    CONSTRAINT chk_precision_loss_state CHECK (
        (normalization_state = 'NORMALIZED_TRUNCATED'
             AND precision_loss = TRUE)
        OR (normalization_state <> 'NORMALIZED_TRUNCATED'
             AND precision_loss = FALSE)
    )
);
~~~

**Giới hạn cố ý của schema minh họa:**

- Nếu `DATE_ONLY` là trạng thái, chỉ dùng `business_local_date` và không có `event_at_utc`; một ràng buộc bổ sung có thể yêu cầu date có mặt trong nhánh này.
- `normalization_state=NORMALIZED_EXACT` xác nhận **phép chuẩn hóa biểu diễn**. Không bảo đảm đồng hồ nguồn đáng tin hoặc reference event đúng.
- `source_precision` ở ví dụ chưa bị ràng buộc enum; production có thể dùng bảng registry để quản trị giá trị, version và compatibility.
- Đầu vào `LOCAL_WITH_ZONE` chưa được ràng buộc buộc có `source_zone_id` ở DDL; parser và các rule completeness phải kiểm tra, không để thiếu zone trở thành `NORMALIZED_EXACT`.
- `event_id` có thể trùng do retry. `ingest_id` duy nhất theo lần nhận, không có nghĩa sự kiện logic đã unique; cần kiểm tra business key/idempotency riêng.
- `gateway_received_at` không được thay bằng thời điểm nguồn nếu mục đích là giám sát pipeline do nền tảng kiểm soát.

### 8.2. Data profiling theo trạng thái và độ mất precision

Giả sử đã có các dữ liệu chuẩn hóa của tháng trong `standardized_events`, cần đo đúng grain của **lần nhận vật lý**:

~~~sql
SELECT
    source_system,
    normalization_version,
    COUNT(*) AS receipts,
    COUNT(*) FILTER (
        WHERE normalization_state = 'NORMALIZED_EXACT'
    ) AS exact_normalization,
    COUNT(*) FILTER (
        WHERE normalization_state = 'NORMALIZED_TRUNCATED'
    ) AS truncated_precision,
    COUNT(*) FILTER (
        WHERE normalization_state = 'DATE_ONLY'
    ) AS date_only,
    COUNT(*) FILTER (
        WHERE normalization_state NOT IN (
            'NORMALIZED_EXACT',
            'NORMALIZED_TRUNCATED',
            'DATE_ONLY'
        )
    ) AS unresolved,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE normalization_state IN (
                'NORMALIZED_EXACT',
                'NORMALIZED_TRUNCATED'
            )
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS instant_resolution_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE normalization_state = 'NORMALIZED_EXACT'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE normalization_state IN (
                    'NORMALIZED_EXACT',
                    'NORMALIZED_TRUNCATED'
                )
            ), 0
        ), 2
    ) AS lossless_among_resolved_pct
FROM standardized_events
WHERE gateway_received_at >=
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND gateway_received_at <
      TIMESTAMPTZ '2026-12-01 00:00:00+07'
GROUP BY source_system, normalization_version
ORDER BY receipts DESC;
~~~

**Quan trọng về mẫu số:**

- `instant_resolution_pct` = số bản ghi có instant canonical / **tổng lần nhận trong phạm vi**. Nếu nguồn có loại `DATE_ONLY` hợp lệ, không nên gọi phần còn lại là “lỗi”; báo theo **hợp đồng input_kind**.
- `lossless_among_resolved_pct` = bản ghi chuẩn hóa không giảm precision / số **bản ghi đã có instant**. Không gộp những bản date-only vào phép đo này.
- `unresolved` bao gồm các trạng thái lỗi zone, DST, unit, format hoặc hạ tầng; phải tách thêm từng lý do khi điều tra.
- Mẫu số bằng 0 tạo `NULL` thay vì 0%/100% bịa đặt.
- `COUNT(*)` là **số lần nhận**, không phải số event nghiệp vụ nếu broker gửi lại. Với KPI theo event logic, phải dedupe theo khóa được xác nhận và định nghĩa liệu lấy lần nhận đầu hay bản mới nhất.

### 8.3. Kiểm tra nguồn nào đang làm mất precision

~~~sql
SELECT
    source_system,
    source_precision,
    COUNT(*) AS rows_in_group,
    COUNT(*) FILTER (
        WHERE precision_loss
    ) AS lossy_rows,
    COUNT(*) FILTER (
        WHERE normalization_state = 'UNKNOWN_ZONE'
    ) AS missing_zone_rows,
    COUNT(*) FILTER (
        WHERE normalization_state IN (
            'AMBIGUOUS_LOCAL_TIME',
            'NONEXISTENT_LOCAL_TIME'
        )
    ) AS dst_unresolved_rows
FROM standardized_events
GROUP BY source_system, source_precision
ORDER BY lossy_rows DESC, rows_in_group DESC;
~~~

Nếu mọi event từ một connector đều bị giảm từ microsecond xuống millisecond sau bản cập nhật ETL, đây là dấu hiệu **thay đổi behavior chuẩn hóa** cần điều tra. Nếu một nguồn chỉ cung cấp **SECOND** từ đầu, không thể chê pipeline “làm mất millisecond” khi chưa từng có millisecond trong input.

### 8.4. Kiểm tra sự đồng nhất của ngày nghiệp vụ

Giả sử `source_zone_id` đã được xác thực và được ứng dụng xác định thuộc một tập zone cho phép. Để tránh input không đáng tin từ một cột tự do, ví dụ sau kiểm **chính sách cố định cho nguồn Việt Nam**:

~~~sql
SELECT
    ingest_id,
    event_at_utc,
    business_local_date,
    (event_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS expected_business_date
FROM standardized_events
WHERE source_system = 'VN_ORDER'
  AND normalization_state IN (
      'NORMALIZED_EXACT', 'NORMALIZED_TRUNCATED'
  )
  AND business_local_date IS DISTINCT FROM
      (event_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
~~~

`IS DISTINCT FROM` phát hiện cả trường hợp `business_local_date` thiếu. Query giả định `VN_ORDER` được xác nhận dùng ngày theo `Asia/Ho_Chi_Minh`; production nên dùng **registry cấu hình zone theo nguồn/tenant có version**, không suy zone từ tên source một cách ngẫu nhiên.

## 9. Java 17+: parser chuẩn hóa có trạng thái rõ ràng

Java `java.time` giúp phân biệt các loại:

- `Instant` cho thời điểm tuyệt đối.
- `OffsetDateTime` cho ngày-giờ đã có offset.
- `LocalDateTime` cho ngày-giờ không có zone.
- `LocalDate` cho ngày lịch.
- `ZoneId`/`ZoneRules` để kiểm tra tính hợp lệ của offset cho một vùng và DST gap/overlap.
- `ChronoUnit.MILLIS` để hạ precision bằng **truncation** có chủ ý.

### 9.1. Bộ chuẩn hóa minh họa

Mã sau là ví dụ **một file Java 17+**, phân biệt input kind rõ thay vì tự thử mọi parser. Nó yêu cầu zone khi input là local-time và không tự chọn offset trong giờ DST overlap.

~~~java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.util.List;

enum TimeInputKind {
    OFFSET_DATETIME,
    LOCAL_WITH_ZONE,
    EPOCH_MILLIS,
    DATE_ONLY
}

enum NormalizationState {
    NORMALIZED_EXACT,
    NORMALIZED_TRUNCATED,
    DATE_ONLY,
    UNKNOWN_ZONE,
    AMBIGUOUS_LOCAL_TIME,
    NONEXISTENT_LOCAL_TIME,
    OFFSET_ZONE_CONFLICT,
    INVALID_INPUT
}

record RawTime(
        String rawValue,
        TimeInputKind kind,
        String sourceZoneId) {}

record NormalizedTime(
        NormalizationState state,
        Instant instant,
        LocalDate localDate,
        boolean precisionLoss,
        String reasonCode) {}

final class TimeNormalizer {
    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    static NormalizedTime normalize(
            RawTime input,
            boolean truncateToMillis) {

        if (input == null || blank(input.rawValue())
                || input.kind() == null) {
            return unresolved(
                    NormalizationState.INVALID_INPUT, "INPUT_MISSING");
        }

        ZoneId zone = null;
        if (!blank(input.sourceZoneId())) {
            try {
                zone = ZoneId.of(input.sourceZoneId());
            } catch (DateTimeException e) {
                return unresolved(
                        NormalizationState.UNKNOWN_ZONE, "ZONE_ID_INVALID");
            }
        }

        try {
            if (input.kind() == TimeInputKind.DATE_ONLY) {
                LocalDate date = LocalDate.parse(
                        input.rawValue(),
                        DateTimeFormatter.ISO_LOCAL_DATE);
                return new NormalizedTime(
                        NormalizationState.DATE_ONLY,
                        null, date, false, "CALENDAR_DATE_NOT_INSTANT");
            }

            Instant resolved;
            if (input.kind() == TimeInputKind.OFFSET_DATETIME) {
                OffsetDateTime value = OffsetDateTime.parse(
                        input.rawValue(),
                        DateTimeFormatter.ISO_OFFSET_DATE_TIME);

                if (zone != null) {
                    List<ZoneOffset> offsets = zone.getRules()
                            .getValidOffsets(value.toLocalDateTime());
                    if (!offsets.contains(value.getOffset())) {
                        return unresolved(
                                NormalizationState.OFFSET_ZONE_CONFLICT,
                                "OFFSET_NOT_VALID_FOR_DECLARED_ZONE");
                    }
                }
                resolved = value.toInstant();

            } else if (input.kind() == TimeInputKind.LOCAL_WITH_ZONE) {
                if (zone == null) {
                    return unresolved(
                            NormalizationState.UNKNOWN_ZONE,
                            "LOCAL_TIME_NEEDS_TRUSTED_ZONE");
                }
                LocalDateTime local = LocalDateTime.parse(
                        input.rawValue(),
                        DateTimeFormatter.ISO_LOCAL_DATE_TIME);
                List<ZoneOffset> offsets = zone.getRules()
                        .getValidOffsets(local);
                if (offsets.isEmpty()) {
                    return unresolved(
                            NormalizationState.NONEXISTENT_LOCAL_TIME,
                            "DST_GAP");
                }
                if (offsets.size() != 1) {
                    return unresolved(
                            NormalizationState.AMBIGUOUS_LOCAL_TIME,
                            "DST_OVERLAP");
                }
                resolved = local.toInstant(offsets.get(0));

            } else if (input.kind() == TimeInputKind.EPOCH_MILLIS) {
                // Chỉ được vào nhánh này khi schema xác nhận unit = ms.
                long millis = Long.parseLong(input.rawValue());
                resolved = Instant.ofEpochMilli(millis);
            } else {
                return unresolved(
                        NormalizationState.INVALID_INPUT,
                        "UNSUPPORTED_INPUT_KIND");
            }

            if (truncateToMillis) {
                Instant truncated =
                        resolved.truncatedTo(ChronoUnit.MILLIS);
                boolean loss = !truncated.equals(resolved);
                return new NormalizedTime(
                        loss
                                ? NormalizationState.NORMALIZED_TRUNCATED
                                : NormalizationState.NORMALIZED_EXACT,
                        truncated, null, loss,
                        loss ? "MICRO_OR_NANO_PART_DISCARDED"
                             : "MILLISECOND_PRECISION_ALREADY_FITS");
            }

            return new NormalizedTime(
                    NormalizationState.NORMALIZED_EXACT,
                    resolved, null, false, "INSTANT_RESOLVED");

        } catch (DateTimeException
                 | NumberFormatException e) {
            return unresolved(
                    NormalizationState.INVALID_INPUT, "PARSE_OR_RANGE_ERROR");
        }
    }

    private static NormalizedTime unresolved(
            NormalizationState state, String reason) {
        return new NormalizedTime(
                state, null, null, false, reason);
    }
}
~~~

**Những bảo đảm của ví dụ:**

1. `OFFSET_DATETIME` xác định instant từ **offset có trong chuỗi**; nếu có zone ID do nguồn khai báo, mã kiểm tra offset hợp lệ theo zone tại local-time đó.
2. `LOCAL_WITH_ZONE` chỉ chấp nhận đúng **một offset**; DST overlap/gap không tự bị làm phẳng.
3. `DATE_ONLY` giữ `LocalDate` và `instant=null`. Không biến một ngày lịch thành một thời điểm 00:00 UTC.
4. `EPOCH_MILLIS` được chuyển bằng `Instant.ofEpochMilli`, **không dùng số thực double** để parse epoch millisecond.
5. Khi hạ về millisecond, `Instant.truncatedTo(MILLIS)` giữ đúng quy tắc **cắt** và ghi `precisionLoss` nếu thực sự có phần dưới millisecond bị loại.
6. Nếu input đã được ghi đến **giây**, việc nó phù hợp output millisecond vẫn phải lưu **`source_precision=SECOND` bên ngoài hàm**. Kết quả `NORMALIZED_EXACT` chỉ là không cắt thêm phần giây đã biểu diễn, **không khẳng định đồng hồ nguồn đo đến millisecond**.
7. Khi parse thất bại, instant là `null` và có reason code; không thay bằng `Instant.now()`.

**Giới hạn quan trọng:** ví dụ chưa mang hết `source_precision`, `source_zone_id` đã xác thực, `tzdb_version`, dữ liệu raw và `normalization_rule_version` vào `NormalizedTime`. Hệ thống thật phải lưu các metadata này. Mã cũng không tự xác minh **độ chính xác đồng hồ nguồn**, không chuẩn hóa chuỗi epoch ở đơn vị khác nếu schema chưa xác nhận. Khi nguồn nêu unit không rõ, tầng hợp đồng phải trả `UNKNOWN_EPOCH_UNIT`, không tự giả sử `EPOCH_MILLIS`.

### 9.2. Cách gọi minh họa

~~~java
NormalizedTime a = TimeNormalizer.normalize(
        new RawTime(
                "2026-11-01T09:15:30.123456+07:00",
                TimeInputKind.OFFSET_DATETIME,
                "Asia/Ho_Chi_Minh"),
        true);

// a.state() = NORMALIZED_TRUNCATED
// a.instant() = 2026-11-01T02:15:30.123Z
// a.precisionLoss() = true

NormalizedTime b = TimeNormalizer.normalize(
        new RawTime(
                "2026-11-01T01:30:00",
                TimeInputKind.LOCAL_WITH_ZONE,
                "America/New_York"),
        false);

// b.state() = AMBIGUOUS_LOCAL_TIME
// b.instant() = null
~~~

### 9.3. Phép chuyển từ instant sang ngày địa phương

Khi nghiệp vụ cần một **ngày** theo zone có căn cứ:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant utc = Instant.parse("2026-11-01T18:30:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate = utc.atZone(businessZone).toLocalDate();

// businessDate = 2026-11-02
~~~

Đối với dữ liệu đa tenant, zone cần đến từ **cấu hình theo tenant/đơn vị nghiệp vụ đã được version hóa**, không phải múi giờ hiện tại của server. Nếu hai trường có ý nghĩa **ngày thanh toán** và **ngày lập đơn** khác nhau, chúng không nhất thiết dùng cùng zone hay cùng mốc instant.

## 10. Bộ kiểm thử hồi quy cho parser và transform

### 10.1. Ma trận test tối thiểu

| Ca | Input / quy tắc | Kết quả mong đợi |
| --- | --- | --- |
| T01 | `2026-11-01T09:15:30.123+07:00` | UTC `2026-11-01T02:15:30.123Z`. |
| T02 | `2026-11-01T02:15:30.123Z` | Cùng instant với T01. |
| T03 | Local `2026-11-01T09:15:30.123`, zone `Asia/Ho_Chi_Minh` | Cùng instant T01. |
| T04 | Local time tương tự, thiếu zone | `UNKNOWN_ZONE`. |
| T05 | `2026-11-01T01:30:00` tại New York | `AMBIGUOUS_LOCAL_TIME`. |
| T06 | `2026-03-08T02:30:00` tại New York | `NONEXISTENT_LOCAL_TIME`. |
| T07 | `2026-11-01T01:30:00-04:00` tại New York | UTC `05:30Z`. |
| T08 | `2026-11-01T01:30:00-05:00` tại New York | UTC `06:30Z`; khác T07 một giờ. |
| T09 | Offset `-06:00` với local-time `01:30` và zone New York tại 01/11 | `OFFSET_ZONE_CONFLICT`. |
| T10 | `2026-02-30T09:00:00Z` | `INVALID_INPUT`; không sửa thành ngày 02/03. |
| T11 | Date-only `2026-11-02` | Giữ `LocalDate`, **không có instant**. |
| T12 | Epoch `1000`, unit `milliseconds` | UTC `1970-01-01T00:00:01Z`. |
| T13 | Epoch `1000`, unit `seconds` | UTC `1970-01-01T00:16:40Z`. |
| T14 | Epoch `1000` không có unit | `UNKNOWN_EPOCH_UNIT` theo hợp đồng. |
| T15 | `09:15:30.123789` sang millisecond bằng truncate | `09:15:30.123`, loss `789µs`. |
| T16 | `09:15:30.123789` sang millisecond bằng round-nearest | `09:15:30.124`, không giống T15. |
| T17 | `23:59:59.999789` round tới millisecond | Có thể sang `00:00:00.000` **ngày sau**. |
| T18 | Instant `2026-11-01T18:30:00Z` | Ngày Việt Nam `2026-11-02`, ngày UTC `2026-11-01`. |
| T19 | Ngày DST kết thúc tại New York, lọc theo ngày địa phương | Ranh giới đầu ngày đến đầu ngày sau có thể dài **25 giờ**. |
| T20 | Source chỉ có precision `SECOND` nhưng canonical hiển thị `.000` | Giữ `source_precision=SECOND`; không tuyên bố đo đến millisecond. |
| T21 | Cùng event ID nhận lại hai lần | Không nhân mẫu số event logic nếu rule đo trên business event; giữ số lần nhận raw. |
| T22 | Parser/zone registry không khả dụng | `CHECK_ERROR`; không coi timestamp hợp lệ. |

### 10.2. Kiểm tra thứ tự dữ liệu và precision ở ranh giới

Một số phép biến đổi có thể giữ đúng **ngày giờ** nhưng đổi **thứ tự**:

~~~text
Event A: 09:15:30.123400
Event B: 09:15:30.123800

Truncate millisecond -> cả hai cùng 09:15:30.123
Round millisecond    -> A = 09:15:30.123, B = 09:15:30.124
~~~

Khi truncate, hai event **khác instant** có thể trông như xảy ra **đúng cùng millisecond**. Điều này ảnh hưởng sắp thứ tự, grouping, join theo timestamp và uniqueness nếu timestamp bị dùng như khóa.

**Không dùng timestamp đã làm tròn làm khóa duy nhất**, trừ khi hợp đồng xác nhận độ phân giải đó và có các thành phần khóa bổ sung. Sự kiện cần có **event ID/sequence/transaction ID** thích hợp; timestamp chỉ hỗ trợ phân tích và định thứ tự có giới hạn.

### 10.3. Kiểm thử hợp đồng đa nguồn

Để phát hiện bất thường sau nâng cấp pipeline:

- Nguồn A chuyển từ epoch seconds sang milliseconds nhưng trường không đổi tên.
- Nguồn B bắt đầu gửi `Z` thay vì `+07:00` sau thay đổi cấu hình; phải so **instant**, không báo lỗi chỉ vì chuỗi khác.
- Nguồn C đổi từ timestamp microsecond sang millisecond; chỉ số `precision_loss` thay đổi.
- Nguồn D thay `America/New_York` bằng offset cố định `-05:00`; mùa hè có thể sai một giờ.
- Một file import chuyển `dd/MM/yyyy` sang `MM/dd/yyyy`, gây nhầm ngày khi cả ngày và tháng ≤12.
- JDBC/ORM chuyển `TIMESTAMPTZ` sang `LocalDateTime` rồi lưu lại theo session timezone khác.
- Runtime nâng cấp tzdb làm quy tắc vùng lịch sử/tương lai thay đổi; phải kiểm tra ảnh hưởng khi cần tái lập.

Không cần tự gán “lỗi” cho mọi thay đổi biểu diễn: nếu instant không đổi và contract vẫn hợp lệ, đó có thể chỉ là đổi format. Ngược lại, cùng format nhưng gắn sai zone có thể tạo lỗi rất nghiêm trọng.

## 11. Đánh giá các chỉ số trên một tập dữ liệu

Giả sử trong một ngày hệ thống nhận **10.000 lần tiếp nhận vật lý** đã được phân loại theo hợp đồng input:

| `normalization_state` | Số dòng | Diễn giải |
| --- | ---: | --- |
| `NORMALIZED_EXACT` | 8.800 | Có instant, không cắt precision. |
| `NORMALIZED_TRUNCATED` | 500 | Có instant, phải giảm precision theo policy. |
| `DATE_ONLY` | 200 | Ngày hợp lệ nhưng không phải instant. |
| `UNKNOWN_ZONE` | 200 | Local-time thiếu zone đáng tin. |
| `AMBIGUOUS_LOCAL_TIME` | 100 | Local-time thuộc DST overlap. |
| `NONEXISTENT_LOCAL_TIME` | 50 | Local-time thuộc DST gap. |
| `UNKNOWN_EPOCH_UNIT` | 80 | Epoch thiếu đơn vị. |
| `INVALID_INPUT` | 70 | Sai định dạng, ngày không có thật hoặc ngoài phạm vi. |
| **Tổng** | **10.000** | Một dòng tính đúng một lần. |

### 11.1. Độ bao phủ chuẩn hóa thành instant

\[
\text{Instant resolution coverage}
=\frac{8.800+500}{10.000}\times100\%
=93\%.
\]

Đây là tỷ lệ trên **tổng lần nhận vật lý trong scope**. Nó **không nói** 7% còn lại đều là dữ liệu lỗi: 200 dòng `DATE_ONLY` có thể hoàn toàn hợp lệ cho một trường business date nhưng **không đủ để đo SLA từ instant**.

### 11.2. Tỷ lệ không mất precision trên tập có instant

\[
\text{Lossless among resolved}
=\frac{8.800}{8.800+500}\times100\%
\approx94{,}62\%.
\]

\[
\text{Lossy among resolved}
=\frac{500}{9.300}\times100\%
\approx5{,}38\%.
\]

**Không cộng 200 DATE_ONLY vào mẫu số** khi đo phần bản ghi instant bị cắt precision. Nếu hợp đồng đầu vào chỉ yêu cầu `LocalDate`, việc không có timestamp không phải là mất precision do transform.

### 11.3. Nguồn chưa thể chuẩn hóa

Số dòng **chưa giải được theo hợp đồng** là:

\[
200+100+50+80+70=500,
\quad \text{unresolved rate}=5\%.
\]

Nếu nguồn là hệ thống tài chính, 80 timestamp epoch sai đơn vị có thể quan trọng hơn 500 dòng giảm microsecond xuống millisecond; severity cần theo **tác động sử dụng**, không chỉ số lượng. Muốn đánh giá data quality theo **event logic**, cần khử retry với business key và báo lại numerator/denominator theo grain đó.

### 11.4. Các KPI không nên suy từ số lượng parse thành công

- **Accuracy:** 9.300 instant có thể parse không chứng minh mốc nguồn phản ánh thời gian đúng.
- **Timeliness:** phải đo sự kiện tới/ready so với deadline, chứ không suy từ 93% resolution.
- **Consistency:** hai hệ thống có timestamp hợp lệ nhưng mô tả hai hành động khác nhau vẫn không phải là mâu thuẫn.
- **Completeness:** nguồn thiếu hẳn 1.000 sự kiện thì chúng không xuất hiện trong 10.000 lần nhận; cần đối chiếu manifest/sequence.
- **Uniqueness:** retry làm tăng số dòng raw, nên 10.000 lần nhận không tự đồng nghĩa 10.000 event logic.
- **Validity:** dữ liệu date-only có thể hợp lệ theo trường ngày nhưng không hợp lệ khi schema đòi instant.

## 12. Giám sát, cách ly và phục hồi pipeline

### 12.1. Luồng chuẩn hóa có bảo toàn dữ liệu gốc

~~~mermaid
flowchart TD
    A[Nhận raw timestamp + metadata nguồn] --> B[Kiểm tra input kind, unit, zone, precision]
    B --> C{Đủ hợp đồng và parse hợp lệ?}
    C -->|Không| D[INVALID_INPUT / UNKNOWN_UNIT / UNKNOWN_ZONE]
    C -->|Có| E{Loại thời gian?}
    E -->|DATE_ONLY| F[Giữ LocalDate - không tạo instant]
    E -->|Có offset hoặc epoch đã khai đơn vị| G[Resolve instant]
    E -->|Local + zone đáng tin| H[Kiểm tra DST gap/overlap]
    H -->|Mơ hồ/không tồn tại| I[AMBIGUOUS / NONEXISTENT: cách ly]
    H -->|Đúng một offset| G
    G --> J[Kiểm tra offset-zone và output precision]
    J --> K[UTC instant + loss flag + version]
    K --> L[Tính business local date theo zone nghiệp vụ]
    L --> M[Phát hành có trạng thái, kiểm tra các rule DQ khác]
    F --> M
    D --> N[Điều tra nguồn và cập nhật contract]
    I --> N
    N --> O[Nạp lại idempotent có bằng chứng]
    O --> M
    M --> P[Giám sát coverage, precision loss, timeliness]
~~~

Nếu parser, timezone registry hoặc kho metadata lỗi, cần một nhánh **`CHECK_ERROR`** ngoài sơ đồ rút gọn: giữ trạng thái chưa xác minh, không tạo `event_at_utc` giả và không phát hành như bản ghi đã chuẩn hóa thành công.

### 12.2. Chỉ số dashboard đề xuất

| Metric | Đơn vị và chiều nhóm | Mục đích |
| --- | --- | --- |
| `instant_resolution_pct` | % có instant / total theo nguồn, ngày nhận, input kind, version. | Phát hiện format/zone mới làm mất khả năng chuyển UTC. |
| `normalization_exact_pct` | % `NORMALIZED_EXACT` / tập đủ điều kiện. | Theo dõi chuyển không mất thông tin. |
| `precision_loss_pct` | % `NORMALIZED_TRUNCATED` / tập đã resolve, kèm precision nguồn/đích. | Phát hiện mất chi tiết sau deploy. |
| `unknown_zone_count` | Số dòng và mẫu theo source/tenant. | Phát hiện metadata zone thiếu hoặc cấu hình sai. |
| `dst_overlap_gap_count` | Số dòng theo zone và ngày. | Phân biệt đổi giờ mùa hè với invalid format. |
| `offset_zone_conflict_count` | Số dòng và cặp offset/zone. | Phát hiện nguồn gắn offset không khớp lịch zone. |
| `unknown_epoch_unit_count` | Số dòng theo producer/schema version. | Ngăn hiểu sai đơn vị hàng nghìn lần. |
| `invalid_date_format_count` | Số lỗi parse và loại lỗi, theo nguồn. | Theo dõi thay đổi định dạng hoặc ngày không có thật. |
| `business_date_mismatch_count` | Số dòng canonical ngày khác ngày kỳ vọng trong zone đã duyệt. | Ngăn KPI theo ngày bị sai. |
| `no_data / expected_event_gap` | Heartbeat, manifest, sequence và số event kỳ vọng. | Tránh 100% parse vì không có event nào tới. |
| `clock_skew_suspect_count` | Đánh giá riêng sau normalize. | Ngăn coi UTC parse đúng là đồng hồ chính xác. |
| `reprocessing_outcome` | Số dòng lỗi đã sửa/chưa sửa theo version. | Theo dõi phục hồi có thể tái lập. |

Đặt cảnh báo theo **cửa sổ và nguồn**, không chỉ tính tỷ lệ tổng. Ví dụ một connector có 100 dòng mà 90 dòng `UNKNOWN_ZONE` có rủi ro rất lớn dù toàn hệ thống 10 triệu dòng khiến tỷ lệ tổng nhỏ.

### 12.3. Điều tra và khôi phục

Khi số lỗi format/zone/precision tăng:

1. **Khoanh vùng** tenant, source, producer version, field, parser version, thời điểm deploy và khoảng event/ingest.
2. **Bảo toàn raw** và metadata: raw string, offset/zone, epoch unit, source precision, ingest ID, event ID, run ID.
3. **Xác minh hợp đồng nguồn**: đây là offset datetime, local-time, date-only, hay epoch? Ai chịu trách nhiệm gắn zone?
4. **Phân biệt lỗi cú pháp với lỗi ngữ nghĩa**: ngày không tồn tại, zone thiếu, DST overlap/gap, timestamp đúng cú pháp nhưng clock skew, hoặc output giảm precision.
5. **Kiểm tra tác động downstream**: sai ngày KPI, cửa sổ CDC, point-in-time join, thứ tự event, timeliness và idempotency.
6. **Sửa tại nguồn hoặc transform**, tạo rule version mới và kiểm thử trên **các ca biên**, không thay timestamp raw thành thời gian tiếp nhận để làm đẹp tỷ lệ.
7. **Nạp lại idempotent** theo business key/snapshot phù hợp; không nhân đôi event hoặc ghi đè bản sửa đúng bằng bản cũ.
8. **Đo trước/sau** theo cùng scope; lưu bằng chứng, phê duyệt đóng sự cố và tiếp tục giám sát nguồn đã ảnh hưởng.

### 12.4. Quản lý version khi thay timezone rules hoặc parser

Hệ thống nên ghi:

~~~text
normalization_rule_id
normalization_rule_version
raw_time_value
input_kind / source_format / epoch_unit
source_zone_id / original_offset
source_precision / stored_precision / rounding_policy
tzdb_version hoặc runtime version có liên quan
normalized_instant / business_date / state / reason
as_of / snapshot_id / run_id / evidence_ref
~~~

Khi một quốc gia đổi quy tắc timezone, hoặc parser được sửa để bắt lỗi DST mà trước đây bỏ qua, những bản ghi đã chuẩn hóa có thể cần **đánh giá lại**. Không xóa vết phiên bản cũ; ghi kết quả mới và phạm vi tác động, đặc biệt với dữ liệu lịch sử dùng cho đối soát tài chính hoặc báo cáo theo ngày.

## 13. Những lỗi thiết kế thường gặp

| Sai lầm | Tác hại | Cách tránh |
| --- | --- | --- |
| Dùng zone của máy chủ để parse mọi local time. | Sai instant khi nguồn ở vùng khác. | Hợp đồng zone theo nguồn/tenant, trạng thái `UNKNOWN_ZONE` khi thiếu. |
| Đổi local time thành UTC bằng cách gắn thêm `Z`. | Dịch thời gian nhiều giờ mà không có phép chuyển đúng. | Resolve theo offset/zone rồi mới xuất UTC. |
| Lưu chỉ `TIMESTAMPTZ` và nghĩ đã giữ zone gốc. | Mất bằng chứng offset/zone và lịch nghiệp vụ của nguồn. | Lưu raw, zone ID, offset riêng. |
| Coi `-05:00` luôn là offset New York. | Mùa hè có thể sai 1 giờ. | Dùng zone rules tại **ngày cụ thể**. |
| Parse local-time DST overlap bằng offset mặc định. | Chọn một trong hai instant không có căn cứ. | `AMBIGUOUS_LOCAL_TIME` hoặc chính sách giải mơ hồ có version. |
| Chỉnh local-time thuộc DST gap sang giờ tiếp theo. | Sửa lịch sử nguồn ngầm định. | `NONEXISTENT_LOCAL_TIME`; yêu cầu nguồn xác minh. |
| Đoán epoch unit từ số chữ số. | Nhầm seconds/milliseconds, sai năm và SLA. | Schema nêu rõ unit và epoch, kiểm tra range. |
| Chuyển epoch rất chính xác qua `double` không kiểm chứng. | Mất phần giây do biểu diễn floating point. | Dùng số nguyên/`BigDecimal` khi thích hợp, kiểm tra DB/JDBC. |
| Coi timestamp có `.000` là nguồn đo tới millisecond. | Báo chính xác/precision giả. | Giữ `source_precision` độc lập với storage precision. |
| Không phân biệt round và truncate. | Thay đổi mốc, thứ tự và ngày của sự kiện. | Version precision policy và kiểm thử ngưỡng. |
| So `LocalDateTime` của hai nguồn như instant. | Hai local time khác zone có thể bị coi khớp/sai tùy môi trường. | Chuẩn hóa instant trước khi so. |
| Dùng `event_at_utc::date` phụ thuộc session timezone. | Ngày báo cáo thay theo môi trường. | Chuyển theo **zone nghiệp vụ** tường minh rồi lấy DATE. |
| Coi ngày `DATE_ONLY` là 00:00 UTC. | Bịa thời điểm, ảnh hưởng batch và SLA. | Giữ `LocalDate`, chỉ tạo **ranh giới ngày theo zone** khi có mục đích. |
| Dùng `BETWEEN` cho timestamp cuối ngày. | Mất microsecond hoặc tính trùng ở ranh giới. | Khoảng `[start,end)`. |
| Ghi đè `event_at_raw` bằng instant chuẩn hóa. | Không thể kiểm toán/sửa parser. | Giữ raw và normalization version. |
| Parse thành công rồi kết luận timeliness PASS. | Đồng hồ nguồn có thể sai hoặc pipeline đến muộn. | Đo clock trust và SLA **riêng**. |
| Chỉ thống kê dòng parse được. | Loại tất cả lỗi zone/format khỏi mẫu số. | Đếm tổng input, trạng thái chưa resolve và KPI coverage. |
| Dùng timestamp sau round làm khóa duy nhất. | Gộp nhầm hai event cùng bucket. | Business key/sequence có thẩm quyền và rule uniqueness riêng. |
| Backfill không giữ version/khóa sự kiện. | Thay sai timestamp cũ hoặc nhân đôi record. | Nạp lại idempotent với lineage và rule version. |

## 14. Bài tập thực hành

### Tình huống A: chuẩn hóa dữ liệu đa nguồn

Một pipeline nhận các giá trị sau. Với local-time, chỉ dùng zone khi ghi rõ trong bảng. Với epoch, đơn vị phải được xác nhận trong hợp đồng. Đầu ra cần có `event_at_utc` khi xác định được instant và `business_local_date` nếu ngày nghiệp vụ theo `Asia/Ho_Chi_Minh`.

| ID | Raw input | Input kind / metadata |
| --- | --- | --- |
| A | `2026-11-01T09:15:30.123+07:00` | OFFSET_DATETIME |
| B | `2026-11-01T02:15:30.123Z` | OFFSET_DATETIME |
| C | `2026-11-01T09:15:30.123` | LOCAL_WITH_ZONE, `Asia/Ho_Chi_Minh` |
| D | `2026-11-01T09:15:30.123` | LOCAL_WITH_ZONE, zone không xác định |
| E | `2026-11-01T01:30:00` | LOCAL_WITH_ZONE, `America/New_York` |
| F | `2026-03-08T02:30:00` | LOCAL_WITH_ZONE, `America/New_York` |
| G | `2026-11-01T01:30:00-04:00` | OFFSET_DATETIME, `America/New_York` |
| H | `2026-11-01T01:30:00-05:00` | OFFSET_DATETIME, `America/New_York` |
| I | `2026-11-01T01:30:00-06:00` | OFFSET_DATETIME, `America/New_York` |
| J | `2026-11-02` | DATE_ONLY |
| K | `1000` | EPOCH_MILLIS |
| L | `1000` | Epoch unit không có trong schema |

**Câu hỏi:**

1. A/B/C có cùng instant không? Viết instant UTC.
2. D, E và F thuộc ba trạng thái không thể resolve nào? Vì sao chúng khác nhau?
3. G và H có cùng instant không? Chúng lệch bao nhiêu? I có thể coi là hợp lệ theo zone New York không?
4. J có phải một instant tại 00:00 UTC không? Nếu mục tiêu là lọc ngày Việt Nam, phải tạo khoảng thời gian nào?
5. K và L khác nhau thế nào về độ tin cậy khi chuyển epoch?
6. Nếu A được lưu thành `2026-11-01T02:15:30.123Z` rồi ghi business local date theo `Asia/Ho_Chi_Minh`, ngày nào phải được ghi?
7. Vì sao không thể kết luận tất cả giá trị parse được đều có đồng hồ chính xác?

### Tình huống B: tính chỉ số chuẩn hóa

Một pipeline có **2.000 lần nhận vật lý**, phân loại như sau:

| Trạng thái | Số dòng |
| --- | ---: |
| `NORMALIZED_EXACT` | 1.680 |
| `NORMALIZED_TRUNCATED` | 120 |
| `DATE_ONLY` | 80 |
| `UNKNOWN_ZONE` | 60 |
| `AMBIGUOUS_LOCAL_TIME` | 20 |
| `NONEXISTENT_LOCAL_TIME` | 10 |
| `UNKNOWN_EPOCH_UNIT` | 20 |
| `INVALID_INPUT` | 10 |
| **Tổng** | **2.000** |

**Câu hỏi:**

1. Có bao nhiêu dòng tạo được instant và tỷ lệ trên tổng 2.000 lần nhận?
2. Trong tập có instant, tỷ lệ **không mất precision** và **bị cắt precision** là bao nhiêu?
3. Có bao nhiêu dòng chưa resolve được theo hợp đồng? Có nên gộp 80 dòng DATE_ONLY vào nhóm đó?
4. Nếu nguồn mới bắt đầu chỉ gửi timestamp đến giây thay vì microsecond, theo dõi metric nào giúp phát hiện thay đổi?
5. Nếu các dòng bị gửi lại nhiều lần, dùng 2.000 như số event nghiệp vụ có đúng không?
6. Nếu một timestamp `23:59:59.999789` bị làm tròn đến millisecond, nó có thể đổi ngày không? Hậu quả với batch [start,end) là gì?

### Gợi ý đáp án

**Tình huống A**

1. **Có**, A/B/C cùng instant `2026-11-01T02:15:30.123Z` nếu zone C được nguồn xác nhận.
2. D là `UNKNOWN_ZONE`; E là `AMBIGUOUS_LOCAL_TIME` vì giờ New York 01:30 có hai offset vào ngày đổi DST; F là `NONEXISTENT_LOCAL_TIME` vì 02:30 không xảy ra tại New York vào ngày bắt đầu DST.
3. G = `2026-11-01T05:30:00Z`, H = `2026-11-01T06:30:00Z`, cách **1 giờ**. I có offset `-06:00` **không phù hợp** zone New York tại 01:30 ngày đó, nên `OFFSET_ZONE_CONFLICT`.
4. J là **ngày lịch**, không tự thành instant. Để lọc 02/11 ở Việt Nam, có thể dùng khoảng **[2026-11-02 00:00+07, 2026-11-03 00:00+07)** cho sự kiện theo ngày Việt Nam, không gán J là một sự kiện xảy ra lúc đầu ngày.
5. K có unit `millisecond` rõ → `1970-01-01T00:00:01Z`. L không nêu unit → `UNKNOWN_EPOCH_UNIT`; không đoán từ số 1000.
6. A là **ngày 01/11/2026** tại Việt Nam. Kết quả business date không lấy từ ngày UTC nếu mục đích là ngày theo nguồn Việt Nam.
7. Một chuỗi hợp lệ/instant resolve được vẫn có thể có **clock skew**, nguồn gắn nhầm trường hoặc thực tế sự kiện đã xảy ra ở mốc khác.

**Tình huống B**

1. Có **1.800** dòng có instant (`1.680+120`), tương ứng `1.800/2.000 = **90%**`.
2. Không mất precision trên tập có instant = `1.680/1.800 ≈ **93,33%**`; bị truncate = `120/1.800 ≈ **6,67%**`.
3. Nhóm chưa resolve instant do lỗi/thiếu metadata có **120 dòng** (`60+20+10+20+10`). **80 DATE_ONLY** có thể hoàn toàn hợp lệ như ngày lịch; cần báo **riêng**. Nếu field bắt buộc là instant, DATE_ONLY là **không phù hợp hợp đồng của field**, không phải parse failure.
4. Theo dõi phân bố `source_precision` theo nguồn/schema version; thêm tỷ lệ `NORMALIZED_TRUNCATED`/`precision_loss` và độ chi tiết thực của input. Dữ liệu đến giây không có microsecond để “mất” khi chuẩn hóa, nên có thể làm giảm số truncated dù nguồn nghèo thông tin hơn.
5. **Không.** 2.000 là số **lần nhận vật lý**; nếu retry xuất hiện, để đo theo event logic phải dedupe theo khóa nghiệp vụ có thẩm quyền và giữ metric replay riêng.
6. **Có.** Làm tròn `23:59:59.999789` đến millisecond có thể thành **00:00:00.000 ngày sau**, chuyển event sang cửa sổ tiếp theo hoặc làm sai phân bổ KPI. Cần chốt precision policy, so theo instant có độ chi tiết phù hợp và thử ca biên.

## Ghi nhớ

- **Chuẩn hóa ngày giờ không chỉ là đổi chuỗi sang UTC:** phải hiểu **ngữ nghĩa trường, offset/zone, loại giá trị, epoch unit, độ phân giải, precision policy và ngày nghiệp vụ**.
- **Instant, local date-time, local date và duration khác nhau.** Date-only không nên bị biến ngầm thành timestamp 00:00 UTC.
- Chỉ xác định UTC instant khi có **offset hoặc zone đáng tin** và giải được DST. Giờ DST overlap/gap hay offset-zone conflict cần trạng thái riêng.
- **Độ phân giải nguồn khác độ rộng kiểu dữ liệu.** Ghi thêm `.000` không làm thiết bị đo chính xác đến millisecond; truncate và round có kết quả khác nhau.
- **Giữ raw + canonical + zone/offset + precision + normalization version** để có thể kiểm toán, tái parse và nạp lại.
- Dùng PostgreSQL `TIMESTAMPTZ`/`AT TIME ZONE` và Java `Instant`/`ZoneRules` đúng ngữ nghĩa; tính ngày nghiệp vụ từ **zone được phê duyệt**, không phụ thuộc timezone máy chủ.
- Đo `instant_resolution_pct`, `precision_loss_pct` và từng lỗi parse/zone/DST/epoch theo **tử số, mẫu số, nguồn và version**; không gọi dữ liệu rỗng là PASS.
- Trong `DATA_QUALITY`, chuẩn hóa phải đi cùng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất, kịp thời**, giám sát pipeline, phát hiện bất thường và xử lý bản ghi lỗi theo hướng **bảo toàn bằng chứng, sửa nguyên nhân và nạp lại idempotent**.
