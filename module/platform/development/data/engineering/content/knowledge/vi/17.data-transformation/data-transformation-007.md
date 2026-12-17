# Chuẩn hóa múi giờ và phân biệt thời gian phát sinh với thời gian cập nhật

Một quan sát xảy ra lúc 23:55 có thể chỉ được ghi vào hệ thống sau nửa đêm. Vài giờ sau, nguồn sửa số lượng nhưng thời điểm sự kiện không đổi. Nếu dùng một cột timestamp cho cả ba ý nghĩa, pipeline có thể gán sai ngày báo cáo, bỏ lỡ bản sửa hoặc tính độ trễ sai.

Chuẩn hóa thời gian có hai nhiệm vụ: **xác định đúng thời điểm mà giá trị biểu diễn** và **giữ đúng vai trò nghiệp vụ của từng mốc thời gian**. Chuyển mọi cột về UTC chỉ giải quyết cách so sánh instant; nó chưa quyết định phải nhóm theo ngày nào hoặc chọn cột nào cho incremental.

Sau bài học, bạn có thể:

- Phân biệt event time, source update time, ingestion time và processing time.
- Chọn đúng kiểu instant, local datetime, date và timezone metadata.
- Chuẩn hóa offset/zone sang thời điểm chuẩn mà không dịch giờ hai lần.
- Xử lý thời gian thiếu zone, giờ lặp và giờ không tồn tại khi đổi DST.
- Thiết kế ngày nghiệp vụ, cửa sổ lọc và incremental không bỏ dữ liệu sửa muộn.
- Lưu metadata đủ để giải thích và tái hiện kết quả.

## 1. Đặt tên thời gian theo ý nghĩa, không theo thói quen

Một model có cột `timestamp` chưa nói rõ nó là gì. Dùng tên và mô tả gắn với sự kiện cụ thể.

| Trường khái niệm | Ý nghĩa cần được đặc tả | Cách dùng điển hình |
| --- | --- | --- |
| event_occurred_at | Khi sự kiện nghiệp vụ được coi là xảy ra | Phân tích theo thời điểm xảy ra |
| source_created_at | Khi bản ghi được tạo tại nguồn | Theo dõi vòng đời bản ghi |
| source_updated_at | Khi trạng thái/phiên bản nguồn được ghi thay đổi | Phát hiện bản sửa theo hợp đồng nguồn |
| source_committed_at | Khi giao dịch được commit, nếu thật sự có mốc này | Theo dõi log/giao dịch |
| ingested_at | Khi hạ tầng nhận dữ liệu tại ranh giới đã chọn | Đo độ trễ tiếp nhận và quản lý cutoffs |
| processed_at | Khi một lần xử lý chạy qua record | Audit lần chạy và năng lực pipeline |
| published_at | Khi kết quả được công bố cho người dùng | Đo độ tươi và truy vết phiên bản |

Tên không tự tạo bảo đảm. Một cột updated_at do ứng dụng đặt trước commit có thể không phải commit time. Một cột created_at của database không nhất thiết bằng thời gian sự kiện mà thiết bị ghi ngoại tuyến.

### 1.1 Ví dụ một sự kiện có bản sửa

```text
Sự kiện đo: 00:05
Nguồn ghi bản đầu: 00:06
Pipeline nhận: 00:06:10
Nguồn sửa quantity: 02:00
Pipeline nhận bản sửa: 02:02
```

Ở bản sửa, event_occurred_at vẫn có thể là 00:05. source_updated_at mới là 02:00. Nếu ghi event_occurred_at=02:00 để record trông “mới”, báo cáo theo giờ sẽ đổi ý nghĩa.

### 1.2 Thời gian phát sinh không luôn là một cột bất biến

Một số nguồn cho phép sửa chính thời điểm sự kiện, chẳng hạn chỉnh giờ đo do đồng hồ thiết bị sai. Khi đó cần giữ lịch sử revision và quy tắc:

- Bản sửa thay event time của cùng sự kiện hay tạo sự kiện mới?
- Dữ liệu cũ bị gỡ khỏi cửa sổ/ngày nào?
- Có phải tính lại cả ngày cũ và ngày mới không?
- Người dùng có cần xem “theo thông tin đã biết lúc báo cáo” không?

Không áp dụng giả định event time bất biến cho mọi module. Fixture của bài sẽ nói rõ revision nào giữ nguyên event time.

### 1.3 Không dùng timestamp làm version tuyệt đối nếu nguồn không cam kết

Hai thay đổi có thể có cùng timestamp do độ phân giải. Đồng hồ có thể lùi; dữ liệu từ hai máy có thể lệch nhau. Thứ tự nhận của mạng cũng khác thứ tự nghiệp vụ.

Nếu cần chọn phiên bản hiện hành, ưu tiên version/sequence hoặc vị trí log nguồn có hợp đồng phù hợp. Timestamp vẫn hữu ích nhưng không tự là định danh duy nhất hay thứ tự toàn cục.

“Lấy updated_at lớn nhất” chỉ đúng khi hợp đồng nguồn đủ mạnh và có quy tắc xử lý bằng nhau, xung đột và clock skew.

## 2. Instant, local datetime, offset và timezone là những khái niệm khác nhau

### 2.1 Instant: một thời điểm trên trục thời gian

Hai biểu diễn sau là cùng instant:

```text
2026-11-12T00:05:00+07:00
2026-11-11T17:05:00Z
```

UTC date khác nhưng thời điểm không đổi. Chuyển đổi múi giờ không phải thay việc gì đã xảy ra.

Một instant phù hợp cho sự kiện, thời điểm cập nhật, tiếp nhận và công bố khi nguồn cung cấp đủ thông tin để xác định nó.

### 2.2 Local datetime: giờ trên đồng hồ tại một nơi

`2026-11-12 00:05:00` chỉ có ngày/giờ local, chưa đủ xác định instant. Cần biết zone/offset và xử lý các thời điểm chuyển giờ nếu có.

Không tự gắn UTC chỉ vì cột đầu ra muốn lưu UTC. Nếu nguồn là local +07:00 mà bạn gắn Z, thời điểm đã bị dịch bảy giờ.

### 2.3 Offset không thay thế toàn bộ zone

- Offset như +07:00 cho biết độ lệch tại biểu diễn cụ thể.
- Zone như Asia/Ho_Chi_Minh là một bộ quy tắc theo lịch sử/thời gian.
- Một zone có thể có nhiều offset qua các giai đoạn.
- Nhiều zone có thể cùng offset ở một thời điểm.

IANA tzdb lưu các quy tắc lịch sử; mục Asia/Ho_Chi_Minh cũng có nhiều giai đoạn offset trong lịch sử. Không dùng offset hiện tại để xử lý mọi dữ liệu quá khứ. Xem [IANA tzdb: dữ liệu các vùng châu Á](https://data.iana.org/time-zones/tzdb/asia).

Các ví dụ tháng 11/2026 trong bài dùng zone Asia/Ho_Chi_Minh với offset +07:00 theo dữ liệu đã tham chiếu. Lịch chạy tương lai cần quản lý việc cập nhật tzdb nếu quy tắc dân sự thay đổi.

### 2.4 Date và giờ lịch không nên bị biến thành instant tùy tiện

| Dữ liệu | Cách mô hình thường phù hợp |
| --- | --- |
| Ngày sinh | Date |
| Ngày báo cáo của một vùng | Date kèm lịch/zone dùng để phân ngày |
| Giờ mở cửa 08:00 hằng ngày | Local time và zone/lịch |
| Lịch hẹn tương lai 09:00 tại thành phố X | Local datetime + zone + quy tắc giải nghĩa |
| Sự kiện đã xảy ra có offset | Instant, giữ metadata nguồn khi cần |
| Khoảng thời gian chờ 15 phút | Duration theo định nghĩa thích hợp |

Một lịch “09:00 mỗi ngày tại New York” không tương đương một lịch cố định theo UTC quanh năm. Ngược lại, một sự kiện đã xảy ra cần được xác định bằng instant để so sánh giữa vùng.

## 3. Hợp đồng thời gian và metadata cần giữ

Một đặc tả ngắn:

```yaml
time_contract:
  version: 1
  event_time:
    field: event_occurred_at
    meaning: physical-observation-time
    accepted_input: ISO-8601-with-explicit-offset
    canonical: UTC-instant
    precision: microsecond
  source_update_time:
    field: source_updated_at
    meaning: application-record-update-time
    not_assumed_to_be_commit_order: true
  business_calendar:
    zone: Asia/Ho_Chi_Minh
    day_start_local: "00:00:00"
  missing_zone:
    action: reject-unless-source-profile-supplies-zone
  ambiguous_local_time:
    action: require-disambiguation
  nonexistent_local_time:
    action: reject-or-explicitly-resolve-with-audited-policy
```

Đây là đặc tả minh họa, không phải cấu hình chạy trực tiếp của một engine.

### 3.1 Giữ raw và quyết định parse

Một record chuẩn có thể tham chiếu:

```text
event_time_raw
event_time_utc
source_zone hoặc source_offset
timezone_inference_source nếu phải suy từ profile
parse_status
source_profile_version
timezone_rules_version nếu cần tái hiện
normalization_version
raw_reference
```

Không nhất thiết lặp mọi metadata dài trên từng hàng nếu có manifest bất biến. Nhưng từ kết quả cần tìm được quy tắc đã dùng.

Nếu input đã có offset rõ và hợp lệ, đừng đồng thời áp thêm offset profile như một phép cộng thứ hai.

### 3.2 Lỗi cần phân biệt

| Tình huống | Trạng thái ví dụ |
| --- | --- |
| Không có giá trị bắt buộc | TIME_MISSING |
| Chuỗi không đọc được | TIME_FORMAT_INVALID |
| Ngày ngoài lịch | TIME_VALUE_INVALID |
| Local time thiếu zone/profile | TIMEZONE_MISSING |
| Tên zone không nhận diện | TIMEZONE_UNKNOWN |
| Local time lặp, thiếu phân xử | TIME_AMBIGUOUS |
| Local time không tồn tại | TIME_NONEXISTENT |
| Precision ngoài hợp đồng | TIME_PRECISION_UNSUPPORTED |
| Giá trị không hợp lý với miền nguồn | TIME_OUT_OF_DOMAIN |

Không dồn mọi lỗi thành null rồi lấy ingested_at thay event time. Làm vậy khiến dữ liệu có vẻ đầy đủ nhưng thay ý nghĩa báo cáo.

Một nguồn có thể cho phép event time chưa biết. Khi đó dùng trạng thái unknown rõ, không giả vờ thời gian tiếp nhận là thời gian phát sinh.

### 3.3 Kiểm tra định dạng và lịch riêng

Regex có thể kiểm tra hình dạng, nhưng không chứng minh ngày 31/02 tồn tại. Cần parser lịch và zone phù hợp, cộng kiểm tra miền nguồn.

Không suy định dạng 03/04/2026 từ một record đơn lẻ. Nó có thể là ngày 3 tháng 4 hoặc ngày 4 tháng 3. Cần profile nguồn hoặc input chuẩn không nhập nhằng.

Epoch cần đơn vị: giây, mili giây, micro giây hoặc nano giây. Độ dài chuỗi có thể giúp phát hiện bất thường nhưng không thay hợp đồng. Chuyển qua floating point có thể mất phần chính xác khi giá trị epoch lớn.

## 4. Kiểu lưu trữ và chuyển đổi trong engine

### 4.1 PostgreSQL: timestamptz và timestamp không cùng nghĩa

Trong PostgreSQL, timestamp không kèm chỉ định là timestamp without time zone. Timestamptz biểu đạt thời điểm với chuyển đổi timezone; cách hiển thị phụ thuộc session TimeZone và không giữ nguyên zone gốc như một thuộc tính riêng. Input thiếu zone hoặc định dạng ngày mơ hồ có thể chịu cấu hình session. Xem [PostgreSQL: date/time types](https://www.postgresql.org/docs/current/datatype-datetime.html).

Vì vậy, tên cột `event_time_utc` chưa đủ. Cần kiểu, cách parse và cấu hình rõ.

Lưu thêm source_zone/raw nếu cần biết nguồn từng gửi “00:05 tại Asia/Ho_Chi_Minh”, không chỉ instant tương đương.

### 4.2 AT TIME ZONE có hai hướng tùy kiểu đầu vào

Trong PostgreSQL:

| Kiểu đầu vào | Ý nghĩa của AT TIME ZONE zone | Kiểu đầu ra |
| --- | --- | --- |
| timestamp without time zone | Diễn giải giờ local là thuộc zone đó | timestamptz |
| timestamptz | Biểu diễn instant dưới giờ local của zone | timestamp without time zone |

Xem [PostgreSQL: AT TIME ZONE](https://www.postgresql.org/docs/current/functions-datetime.html).

SQL minh họa:

```sql
SET TIME ZONE 'UTC';

-- Input có offset: trực tiếp xác định instant.
SELECT TIMESTAMPTZ '2026-11-12 00:05:00+07:00';
-- Hiển thị trong session UTC: 2026-11-11 17:05:00+00.

-- Input local: chỉ dùng khi profile đã xác nhận zone.
SELECT TIMESTAMP '2026-11-12 00:05:00'
       AT TIME ZONE 'Asia/Ho_Chi_Minh';
-- Instant tương đương 2026-11-11 17:05:00+00.

-- Instant về local để phân ngày/hiển thị.
SELECT TIMESTAMPTZ '2026-11-11 17:05:00+00'
       AT TIME ZONE 'Asia/Ho_Chi_Minh';
-- Local datetime: 2026-11-12 00:05:00.
```

Không sao chép chuỗi AT TIME ZONE liên tiếp mà không theo dõi kiểu sau mỗi bước. Một lần thêm zone và một lần chuyển cách hiển thị có cùng cú pháp nhưng không cùng thao tác.

Các đoạn SQL là ví dụ để thực hành, không phải kết quả một database đã được chạy trong bài.

### 4.3 Hệ thống khác cần kiểm tra kiểu logic riêng

Spark phân biệt các kiểu timestamp có ngữ nghĩa local-time-zone và without-time-zone; kiểu mặc định còn liên quan cấu hình. Không giả định tên timestamp luôn có cùng nghĩa với kiểu của PostgreSQL. Xem [Spark SQL: data types](https://spark.apache.org/docs/latest/sql-ref-datatypes.html).

Khi trao đổi qua Parquet, JSON, JDBC hoặc một table format:

- Kiểm tra logical type và precision.
- Kiểm tra engine có điều chỉnh timezone lúc đọc/ghi không.
- Kiểm tra session zone ở tác vụ biến đổi và tác vụ đọc.
- Thử round-trip với instant biết trước, gần nửa đêm và thời điểm DST.

Một chuỗi hiển thị khác không nhất thiết là instant khác. Một chuỗi giống nhau cũng không chứng minh instant giống nếu bị mất zone.

## 5. DST: giờ local có thể thiếu hoặc lặp

Không phải mọi địa phương đều có DST, nhưng một pipeline nhiều nguồn cần xử lý được dữ liệu từ nơi có chuyển giờ.

### 5.1 Giờ không tồn tại

Tại America/New_York ngày 2018-03-11, đồng hồ nhảy từ 02:00 sang 03:00. Local time 02:30 không tương ứng một thời điểm dân sự trong zone đó.

Một parser có thể từ chối, tự dịch giờ hoặc chọn một offset. Ví dụ PostgreSQL có quy tắc giải nghĩa cho input này thay vì luôn báo lỗi. Vì vậy “cast thành công” chưa chứng minh local time nguồn hợp lệ. Xem [PostgreSQL: invalid và ambiguous timestamps](https://www.postgresql.org/docs/current/datetime-invalid-input.html).

Chính sách chuẩn hóa có thể là:

- Yêu cầu nguồn bổ sung instant/offset đúng.
- Cách ly với TIME_NONEXISTENT.
- Áp dụng quy tắc dịch lịch đã được chủ nghiệp vụ chọn, lưu dấu việc điều chỉnh.

Không tự sửa thành 03:30 rồi gọi đó là thời gian nguồn gửi.

### 5.2 Giờ lặp

Tại America/New_York ngày 2018-11-04, local 01:30 có hai khả năng:

```text
2018-11-04T01:30:00-04:00 = 2018-11-04T05:30:00Z
2018-11-04T01:30:00-05:00 = 2018-11-04T06:30:00Z
```

Cùng giờ local nhưng hai instant cách nhau một giờ. Nếu chỉ giữ local 01:30, thông tin phân biệt đã mất.

Cần một offset, thuộc tính phân xử lần lặp hoặc bằng chứng nguồn tương đương. Nếu engine mặc định chọn một khả năng, đó là hành vi kỹ thuật phải được biết, không tự là quyết định nghiệp vụ đúng.

### 5.3 Offset và zone không khớp nhau

Nếu record gửi cả zone và offset, kiểm tra tính nhất quán tại ngày/giờ đã cho. Một offset có thể xác định instant nhưng không đúng với zone mà nguồn tuyên bố.

Có thể giữ instant từ offset cùng trạng thái bất nhất để điều tra hoặc từ chối theo hợp đồng. Không âm thầm bỏ một trong hai trường nếu người dùng cần nguồn gốc thời gian.

Một round-trip local→instant→local có thể giúp phát hiện một số giờ bị tự điều chỉnh, nhưng không tự phân biệt hai khả năng giờ lặp. Cần chính sách và metadata rõ.

### 5.4 Ngày lịch không luôn dài 24 giờ

Ở vùng chuyển DST, khoảng giữa hai local midnight liên tiếp có thể khác 24 giờ. Một lịch “ngày địa phương” và một duration 24 giờ là hai loại khoảng.

Để lọc ngày nghiệp vụ, tính instant của **đầu ngày local và đầu ngày local kế tiếp** bằng zone đã chọn. Không mặc định end=start+24 giờ cho mọi zone/ngày.

Nếu muốn duration đúng 24 giờ kể từ một instant, mô tả điều đó riêng. Không dùng tên “một ngày” để che sự khác nhau.

## 6. Fixture: thời gian phát sinh giữ nguyên khi dữ liệu được sửa

Bốn record sau là giả định học tập độc lập.

Mỗi event_id nhận diện một quan sát sản lượng. Revision mới thay quantity của cùng quan sát. Trong fixture, bản sửa E1 giữ nguyên event time. Quantity tính bằng sản phẩm.

### 6.1 Dữ liệu nguồn

| Row | Event/revision | Quantity | Event time nguồn | Source updated time | Ingested_at UTC |
| --- | --- | --- | --- | --- | --- |
| R1 | E1/v1 | 10 | 2026-11-12 00:05:00+07:00 | 2026-11-12 00:06:00+07:00 | 2026-11-11 17:06:10Z |
| R2 | E2/v1 | 20 | 2026-11-11 23:55:00+07:00 | 2026-11-12 00:20:00+07:00 | 2026-11-11 17:21:00Z |
| R3 | E1/v2 | 12 | 2026-11-12 00:05:00+07:00 | 2026-11-12 02:00:00+07:00 | 2026-11-11 19:02:00Z |
| R4 | E3/v1 | 5 | 2026-11-12 08:00:00+07:00 | 2026-11-12 08:01:00+07:00 | 2026-11-12 01:01:05Z |

Event time mô tả khi quan sát xảy ra. Source updated time mô tả lúc nguồn ghi phiên bản này. Không giả định nó là thứ tự commit tuyệt đối.

Ingested_at là lần tiếp nhận đầu của revision tại ranh giới tin cậy đã chọn. Một lần replay sau đó có processed_at/run_id mới, nhưng không ghi đè mốc tiếp nhận đầu nếu muốn tái hiện lịch sử quan sát.

### 6.2 Chuẩn hóa về UTC

| Row | Event_at UTC | Source_updated_at UTC | Ingested_at UTC |
| --- | --- | --- | --- |
| R1 | 2026-11-11 17:05:00Z | 2026-11-11 17:06:00Z | 2026-11-11 17:06:10Z |
| R2 | 2026-11-11 16:55:00Z | 2026-11-11 17:20:00Z | 2026-11-11 17:21:00Z |
| R3 | 2026-11-11 17:05:00Z | 2026-11-11 19:00:00Z | 2026-11-11 19:02:00Z |
| R4 | 2026-11-12 01:00:00Z | 2026-11-12 01:01:00Z | 2026-11-12 01:01:05Z |

R1 và R3 có cùng event instant vì cùng một quan sát được sửa quantity. R3 không phải quan sát sản lượng mới phát sinh lúc 02:00.

### 6.3 Trạng thái hiện hành sau đủ dữ kiện

Chọn revision hợp lệ mới nhất theo event:

```text
E1 = v2, quantity 12, event time local 2026-11-12 00:05
E2 = v1, quantity 20, event time local 2026-11-11 23:55
E3 = v1, quantity 5, event time local 2026-11-12 08:00
Tổng current = 37 sản phẩm
```

Không cộng 10 và 12 của E1 như hai quan sát độc lập. Nếu cộng mọi revision, tổng thành 47.

Chọn revision là nhiệm vụ riêng với chuẩn hóa timezone. Chuyển mọi timestamp đúng sang UTC không tự giải quyết bản sửa.

### 6.4 Báo cáo theo ngày nào?

Theo ngày event ở Asia/Ho_Chi_Minh:

| Business date | Event current | Quantity |
| --- | --- | --- |
| 2026-11-11 | E2 | 20 |
| 2026-11-12 | E1, E3 | 17 |

Theo UTC date của event:

| UTC date | Event current | Quantity |
| --- | --- | --- |
| 2026-11-11 | E1, E2 | 32 |
| 2026-11-12 | E3 | 5 |

Cả hai cách phân nhóm có thể hợp lệ nếu tên và câu hỏi rõ. Báo cáo “sản lượng ngày 12 tại địa điểm vận hành” của fixture cần 17, không phải 5.

Nếu thay event time bằng source_updated_at rồi nhóm theo ngày local, cả E1/E2/E3 có bản cập nhật mới nhất vào 2026-11-12 và có thể bị báo thành 37 cho ngày đó. Đó là báo cáo hoạt động cập nhật, không phải sản lượng phát sinh theo ngày.

## 7. Tính ngày nghiệp vụ từ instant chuẩn

### 7.1 Chuyển zone trước khi lấy date

Với cột event_at kiểu timestamptz trong PostgreSQL:

```sql
SELECT
    event_id,
    event_at,
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS event_business_date,
    (event_at AT TIME ZONE 'UTC')::date
        AS event_utc_date
FROM current_events;
```

Không dùng `event_at::date` để kỳ vọng ngày nghiệp vụ cố định nếu session timezone có thể thay đổi. Gắn zone của báo cáo một cách tường minh.

Cột business date có thể được materialize để tối ưu, nhưng cần lưu calendar/zone version hoặc quy tắc đủ để tính lại khi thay đổi.

### 7.2 Chọn current event rồi mới tổng hợp

Giả sử validated_event_revisions đã kiểm tra định danh/revision duy nhất, cùng revision không có xung đột và phạm vi input đã được chốt.

```sql
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, event_id
            ORDER BY revision DESC
        ) AS rn
    FROM validated_event_revisions r
),
current_events AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
)
SELECT
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    SUM(quantity) AS quantity
FROM current_events
GROUP BY
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
ORDER BY business_date;
```

Fixture cho 20 ở ngày 11 và 17 ở ngày 12. Query không dùng source_updated_at để quyết định ngày phát sinh.

ROW_NUMBER ở đây chỉ chọn revision theo hợp đồng đã kiểm tra. Nếu cùng revision có hai nội dung khác nhau, cần báo xung đột trước; không chọn ngẫu nhiên một hàng rồi gọi đó là current.

### 7.3 Lọc ngày bằng khoảng nửa mở

Muốn lấy ngày 2026-11-12 tại Asia/Ho_Chi_Minh:

```text
Local start: 2026-11-12 00:00:00
Local end:   2026-11-13 00:00:00

UTC range: [2026-11-11 17:00:00Z, 2026-11-12 17:00:00Z)
```

SQL:

```sql
WITH bounds AS (
    SELECT
        TIMESTAMP '2026-11-12 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS start_at,
        TIMESTAMP '2026-11-13 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh' AS end_at
)
SELECT e.*
FROM current_events e
CROSS JOIN bounds b
WHERE e.event_at >= b.start_at
  AND e.event_at < b.end_at;
```

Không cần đặt end thành 23:59:59.999. Cách đó phụ thuộc precision và có thể bỏ record ở phần lẻ còn lại. BETWEEN có hai đầu đóng nên dễ tính trùng record đúng midnight nếu dùng cho các ngày liền nhau.

Tính hai boundary local riêng còn phù hợp với ngày DST không dài 24 giờ.

### 7.4 Ngày theo vùng không phải ngày theo server

Một doanh nghiệp nhiều site có thể dùng business zone riêng cho từng site. Khi đó calendar mapping phải có chủ sở hữu và có thể có hiệu lực theo thời gian.

Không dùng timezone của worker được scheduler chọn làm timezone nghiệp vụ. Một job chuyển sang máy ở vùng khác không được làm ngày báo cáo đổi theo.

Nếu ngày nghiệp vụ bắt đầu lúc 06:00 thay vì 00:00, mô tả lịch/ca và suy boundary tương ứng. Không chỉ trừ 6 giờ toàn cục rồi cho rằng mọi ca ở mọi zone đều có cùng nghĩa.

## 8. Đo độ trễ bằng đúng cặp thời gian

Với fixture, có thể phân rã:

```text
source_recording_delay =
    source_updated_at - event_at

transport_delay =
    ingested_at - source_updated_at

event_age_at_ingest =
    ingested_at - event_at
```

Hai phép trừ đầu chỉ có ý nghĩa theo cách trường nguồn được định nghĩa. Không dùng tên “transport delay” để bảo đảm đây là độ trễ mạng thuần túy; nó có thể gồm connector, queue và replication.

### 8.1 Đáp án độ trễ fixture

| Row | Từ event đến source update | Từ source update đến ingest | Tuổi event lúc ingest |
| --- | --- | --- | --- |
| R1 | 1 phút | 10 giây | 1 phút 10 giây |
| R2 | 25 phút | 1 phút | 26 phút |
| R3 | 1 giờ 55 phút | 2 phút | 1 giờ 57 phút |
| R4 | 1 phút | 5 giây | 1 phút 5 giây |

R3 là correction của một quan sát cũ. Event age 1 giờ 57 phút không có nghĩa pipeline đã mất 1 giờ 57 phút để chuyển bản sửa từ nguồn. Theo hai mốc nguồn/nhận của bài, phần đó là 2 phút.

Báo cáo chất lượng nên tách initial observation, correction và replay nếu chúng có hành vi thời gian khác nhau.

### 8.2 Clock skew và ngữ nghĩa có thể làm số âm

Một phép trừ âm có thể do:

- Đồng hồ nguồn và hạ tầng không đồng bộ.
- Source timestamp do ứng dụng gán khác nghĩa dự kiến.
- Nhầm timezone hoặc đơn vị epoch.
- Record biểu diễn sự kiện tương lai theo hợp đồng.
- Timestamp lỗi.

Không tự clamp mọi số âm về 0. Giữ bằng chứng và phân loại; nếu loại khỏi một thống kê, công bố số lượng/phạm vi bị loại.

### 8.3 Thời gian connector không phải event time nghiệp vụ

Trong Debezium PostgreSQL, các trường thời gian của source và thời gian connector xử lý có ý nghĩa khác nhau. Không lấy timestamp của connector rồi đặt tên occurred_at cho sự kiện nghiệp vụ mà chưa có mapping. Xem [Debezium: source và processing timestamps](https://debezium.io/documentation/reference/stable/connectors/postgresql.html).

Một envelope cũng có thể chứa cột event_time của ứng dụng. Ba lớp “nghiệp vụ xảy ra”, “hàng database đổi” và “connector xử lý” cần được giữ rõ trong lineage.

### 8.4 Processing time thay đổi theo mỗi lần chạy

Replay ngày hôm sau có processed_at mới. Điều đó hữu ích để điều tra đợt tính lại, nhưng không đổi event date của E2 từ ngày 11 thành ngày chạy lại.

Có thể giữ:

```text
first_ingested_at
last_seen_at
processed_at
run_id
```

Các trường có mục đích khác nhau. Nếu overwrite ingested_at mỗi lần retry, cần thừa nhận nó đang là “lần nhận hiện tại”, không còn là thời điểm nhận đầu dùng cho cutoff hay lịch sử.

## 9. Incremental: cột phát hiện thay đổi khác cột phân ngày

Một model incremental có hai câu hỏi:

1. Bản ghi nào thay đổi kể từ lần lấy dữ liệu trước?
2. Bản ghi đó thuộc ngày/cửa sổ nghiệp vụ nào?

Source update time hoặc vị trí CDC có thể phục vụ câu hỏi 1. Event time cùng business calendar phục vụ câu hỏi 2. Không buộc một cột làm cả hai việc.

### 9.1 Vì sao incremental theo event time có thể mất dữ liệu?

Giả sử sau R1, job ghi watermark trích xuất là event time lớn nhất đã thấy: 2026-11-11 17:05:00Z. Lần sau nó đọc:

```sql
WHERE event_at > :largest_event_time_seen
```

Nó có thể bỏ:

- R2: event time 16:55 cũ hơn, nhưng record được nguồn ghi muộn.
- R3: event time vẫn 17:05 như R1, nhưng quantity đã đổi từ 10 thành 12.

Dùng `>=` chỉ xử lý phần bằng nhau, chưa cứu mọi sự kiện có event time cũ hơn. Event-time lookback có thể giảm rủi ro trong một phạm vi đã cam kết, nhưng không chứng minh bao phủ mọi correction.

Không gọi mốc trích xuất này là watermark của một streaming operator nếu nó chỉ là giá trị max dùng trong query batch. Hai khái niệm có cơ chế và bảo đảm khác nhau.

### 9.2 Chọn updated_at cũng cần hợp đồng

Một query khái niệm:

```sql
SELECT *
FROM source_records
WHERE source_updated_at >= :lower_inclusive
  AND source_updated_at <  :upper_exclusive;
```

Khoảng nửa mở giúp chia phạm vi rõ. Nhưng nó chưa giải quyết mọi trường hợp:

- Nhiều record có cùng updated_at.
- Giao dịch commit muộn nhưng trường updated_at được gán từ trước.
- Clock lùi hoặc ứng dụng quên cập nhật trường.
- Delete vật lý không còn hàng để query.
- Precision bị cắt trong hệ thống trung gian.
- Snapshot của query không đồng nhất giữa các trang.

Vì vậy, updated_at phải là một nguồn phát hiện thay đổi có cam kết phù hợp, không chỉ một cột trông có vẻ tiện dùng.

### 9.3 Tie-breaker giúp paging, không tạo commit order

Trong một snapshot hữu hạn ổn định, có thể phân trang theo cặp:

```text
(source_updated_at, primary_key)
```

Thứ tự này giúp không bỏ record cùng timestamp khi page boundary cắt ngang. Nó không tự bảo vệ một giao dịch chưa hiển thị có updated_at cũ, xuất hiện sau khi job đã đi qua cặp đó.

Có thể cần CDC position/sequence có hợp đồng, source frontier, lookback kết hợp idempotent upsert và đối soát định kỳ. Chọn theo nguồn và mức độ đầy đủ yêu cầu.

Không tuyên bố “dùng timestamp + id là không bao giờ mất dữ liệu” nếu chưa giải quyết visibility và timestamp được gán lúc nào.

### 9.4 Trích xuất theo thay đổi, cập nhật partition theo event date

Một luồng xử lý hợp lý:

```mermaid
flowchart LR
    C[Phát hiện thay đổi bằng CDC/cursor có hợp đồng]
    C --> R[Giữ revision và metadata nguồn]
    R --> N[Chuẩn hóa các instant]
    N --> M[Merge đúng event/version]
    M --> D[Xác định business date bị ảnh hưởng]
    D --> A[Tính lại hoặc cập nhật aggregate]
    A --> P[Công bố với manifest và lineage]
```

R2 được tiếp nhận sau nửa đêm nhưng cần cập nhật event business date 2026-11-11. Nếu job chỉ ghi partition theo ngày ingested_at local là ngày 12, báo cáo ngày 11 sẽ thiếu.

Nếu correction sửa chính event_at từ ngày 11 sang ngày 12, cần gỡ đóng góp ở ngày 11 và thêm ở ngày 12. Không chỉ upsert ngày mới mà để tổng cũ giữ nguyên.

### 9.5 Lưu đủ hai trục khi cần giải thích bản đã phát hành

Một câu hỏi là “sản lượng thực tế ngày 11 theo dữ liệu đã được hiệu chỉnh hiện nay”. Câu khác là “báo cáo đã công bố lúc 00:10 ngày 12 biết gì về ngày 11?”.

Câu thứ hai cần lịch sử hệ thống biết/nhận thông tin hoặc artifact báo cáo có phiên bản. Chỉ giữ current row với event_at không đủ.

Có thể lưu revision history và publication manifest chứa cutoff/frontier, code version, calendar version. Không lấy processed_at mới của replay để viết lại lịch sử những gì người dùng từng được thấy.

## 10. Partition lưu trữ, lịch nghiệp vụ và phạm vi đọc

### 10.1 Partition theo UTC không tự là partition ngày nghiệp vụ

Nếu lakehouse partition theo UTC event date, ngày nghiệp vụ 2026-11-12 ở zone của fixture trải qua:

```text
UTC date 2026-11-11 từ 17:00 trở đi
UTC date 2026-11-12 trước 17:00
```

Một query chỉ đọc partition UTC date=2026-11-12 sẽ mất các sự kiện từ local 00:00 tới trước 07:00 của ngày nghiệp vụ.

Cần chọn đủ partition ứng viên rồi áp điều kiện instant chính xác. Partition pruning là tối ưu, không được thay điều kiện nghiệp vụ.

### 10.2 Partition theo ngày ingest phục vụ nhu cầu khác

Ngày ingest giúp quản lý đợt nạp và dữ liệu muộn. Ngày event giúp truy vấn lịch sử sự kiện. Có thể cần cả hai trong thiết kế metadata hoặc các bảng khác nhau.

Không đổi event date thành ngày ingest chỉ để record nằm trong partition mới và job dễ cập nhật hơn. Nếu table format hoặc hệ thống hiện tại khó sửa partition cũ, cần giải quyết ở thiết kế ghi/backfill.

### 10.3 Ca làm việc và lịch đặc thù

Một ca từ 22:00 tới 06:00 hôm sau cần định nghĩa ca được gắn ngày bắt đầu hay ngày kết thúc. Không chỉ lấy event_at::date rồi gọi đó là shift_date.

Có thể dùng calendar/shift dimension có khoảng instant được tạo từ lịch local đã xác định. Cần không chồng khoảng nếu mỗi event chỉ thuộc một ca, hoặc công bố quan hệ nhiều ca nếu nghiệp vụ yêu cầu.

Điểm biên dùng khoảng nửa mở giúp sự kiện đúng 06:00 chỉ thuộc một ca theo quy tắc. Múi giờ vẫn là phần của lịch, không phải thuộc tính trang trí.

## 11. Replay và thay đổi timezone rules

### 11.1 Bất biến của instant đã xác định

Nếu raw có offset rõ, replay cùng quy tắc parse phải giữ cùng instant. Processed_at có thể mới; event_at/source_updated_at đúng nghĩa không được tự đổi.

Nếu raw chỉ có local datetime và zone, việc giải nghĩa phụ thuộc bộ quy tắc thời gian và chính sách gap/fold. Khi cần tái hiện, lưu đủ phiên bản hoặc quyết định đã áp dụng.

Một hệ thống không giữ raw/zone và đã lưu nhầm local như UTC có thể khó phân biệt dữ liệu sai với dữ liệu thật ở UTC. Sửa cần giới hạn scope theo source/profile/version, không trừ bảy giờ cho toàn bộ kho.

### 11.2 Lịch tương lai và sự kiện quá khứ

Với lịch hẹn tương lai, có thể cần giữ local time + zone để lịch vẫn đúng “09:00 tại địa điểm” nếu luật timezone thay đổi. Với một sự kiện đã xảy ra, instant đã quan sát là dữ kiện cần bảo toàn.

Hệ thống có thể lưu cả instant dự kiến và lịch local, nhưng phải nói khi timezone rules đổi sẽ tính lại trường nào và ai chịu trách nhiệm xác nhận.

Không coi cập nhật tzdb là một thay đổi không ảnh hưởng dữ liệu trong mọi trường hợp.

### 11.3 Khi sửa lỗi timezone

Một quy trình có thể đối soát:

1. Xác định profile/đợt dữ liệu bị diễn giải sai.
2. Giữ raw và kết quả cũ làm bằng chứng.
3. Chốt quy tắc đúng, zone và phiên bản biến đổi.
4. Tính lại vào staging.
5. So instant, business date, phạm vi bị chuyển ngày và tổng chỉ số.
6. Xác định các aggregate/partition/report cần sửa.
7. Công bố thế hệ mới và lineage.
8. Theo dõi consumer có còn dùng trường cũ hoặc session zone sai không.

Nếu một record từ ngày 11 chuyển sang ngày 12, tổng toàn kho có thể không đổi. Kiểm tra tổng toàn tập sẽ không phát hiện báo cáo theo ngày bị sai. Cần đối soát cả phân bố theo ngày/ca và từng key.

## 12. Kiểm tra chất lượng thời gian có ý nghĩa

### 12.1 Bộ kiểm tra nên bao gồm

| Ca | Điều cần chứng minh |
| --- | --- |
| Hai chuỗi khác offset cùng instant | So sánh instant bằng nhau |
| Sự kiện gần local midnight | Business date khác UTC date đúng dự kiến |
| Timestamp local thiếu zone | Không bị tự nhận timezone máy |
| Local time trong DST gap | Đúng chính sách reject/resolve, có bằng chứng |
| Local time trong DST fold | Không mất thông tin phân xử |
| Date không hợp lệ | Không được normalize âm thầm |
| Epoch sai đơn vị | Có lỗi hoặc phát hiện miền bất thường |
| Hai update cùng timestamp | Cursor/version không làm mất record |
| Correction giữ nguyên event time | Incremental vẫn bắt được |
| Replay có processed_at mới | Event date không đổi |
| Đổi session timezone | Kết quả instant và business date tường minh không đổi |
| Record ở đúng boundary ngày | Chỉ vào một khoảng theo quy tắc |

Không cần mọi ca đều dùng cùng một cơ chế test. Parser, model SQL, connector và lịch công bố có ranh giới khác nhau.

### 12.2 Đối soát nhiều lớp

Với fixture:

```text
Input revisions: 4
Current logical events: 3
Current total quantity: 37

Event business date:
2026-11-11 → 20
2026-11-12 → 17

Event UTC date:
2026-11-11 → 32
2026-11-12 → 5
```

Một test “timestamp không null” không kiểm tra được các kết quả này. Cần so instant đã biết, revision và tổng theo đúng lịch.

Nếu lỗi parse bị thay bằng ingested_at, cột vẫn không null nhưng E2 có thể bị chuyển sang ngày 12. Đó là lỗi ngữ nghĩa cần fixture gần biên để phát hiện.

### 12.3 Chỉ số vận hành

Theo dõi theo source/profile:

- Tỷ lệ thiếu/parse lỗi/zone chưa biết.
- Số local time ambiguous/nonexistent.
- Chênh lệch event–update–ingest–publish.
- Số correction ảnh hưởng ngày cũ.
- Số record event time tương lai hoặc quá xa miền dự kiến.
- Số row đổi business date sau một lần nâng cấp quy tắc.
- Phiên bản timezone rules giữa các engine nếu cần đồng nhất.
- Backlog và phạm vi correction chưa được công bố.

Độ trễ âm hoặc tăng gấp 1000 lần có thể là dấu hiệu clock/epoch sai. Hãy điều tra nguồn và đơn vị; không tự “sửa” mọi giá trị cho histogram đẹp.

### 12.4 Test cấu hình session và serialize

Một cách thực hành hữu ích là chạy cùng tập instant chuẩn dưới hai session timezone, rồi:

- So instant hoặc biểu diễn UTC tường minh.
- So business_date được tính bằng zone tường minh.
- Kiểm tra xuất/nhập qua định dạng đang dùng.
- Xác nhận không mất precision ngoài mức đã cam kết.

Chuỗi hiển thị của timestamptz có thể khác theo session; đó không tự là lỗi. Ngược lại, nếu ngày nghiệp vụ đổi theo session trong khi hợp đồng cố định zone, đó là lỗi cần sửa.

Bài cung cấp đặc tả và SQL minh họa, không khẳng định đã chạy các kiểm tra này trên môi trường thật.

## 13. Bài tập

Làm trước khi xem phần hướng dẫn đáp án.

### Bài 1 — Chọn đúng trường thời gian

Với mỗi yêu cầu, chọn trường/metadata thích hợp và nêu điều kiện:

a. Báo cáo số sản phẩm xảy ra trong ngày tại site.

b. Tìm row đã bị nguồn sửa kể từ lần nạp trước.

c. Đo chậm trễ từ nguồn cập nhật tới hạ tầng nhận.

d. Biết một backfill đã chạy lúc nào.

e. Giải thích con số báo cáo mà người dùng đã xem tối qua.

### Bài 2 — Chuẩn hóa instant

a. Đổi 2026-11-12T00:05:00+07:00 sang UTC.

b. Đổi 2026-11-11T23:55:00+07:00 sang UTC.

c. Hai giá trị local đều là 2018-11-04 01:30 ở New York, một giá trị có offset -04:00, một -05:00. Chúng có cùng instant không?

d. Với local datetime không có zone, có được gắn Z để đạt schema UTC không?

### Bài 3 — Tính fixture

Dùng R1–R4:

a. Tổng nếu cộng mọi revision là bao nhiêu?

b. Current events và tổng đúng là gì?

c. Tổng theo event business date là gì?

d. Tổng theo event UTC date là gì?

e. Vì sao dùng source_updated_at để nhóm ngày sản lượng sẽ thay câu hỏi?

### Bài 4 — Lọc ngày và DST

a. Ngày nghiệp vụ 2026-11-12 của fixture tương ứng khoảng UTC nào?

b. Record đúng đầu ngày kế tiếp có thuộc khoảng đó không?

c. Vì sao không nên dùng end=23:59:59.999?

d. Vì sao không mặc định mọi ngày local đều là 24 giờ?

e. Nếu PostgreSQL cast một local time nằm trong gap thành công, có thể kết luận nguồn gửi một giờ hợp lệ không?

### Bài 5 — Độ trễ và bản sửa

a. Với R3, event age tại ingest là bao nhiêu?

b. Từ source update đến ingest của R3 là bao nhiêu?

c. Vì sao hai giá trị không thể dùng thay nhau để kết luận pipeline chậm?

d. Nếu độ trễ âm, có nên đổi ngay thành 0 không?

### Bài 6 — Incremental có bỏ dữ liệu không?

Job sau R1 chỉ đọc những record có event_at lớn hơn 2026-11-11T17:05:00Z.

a. R2 và R3 có bị bỏ không? Vì sao?

b. Chỉ đổi > thành >= có giải quyết đầy đủ không?

c. Dùng updated_at + primary_key đã bảo đảm không mất mọi giao dịch commit muộn chưa?

d. Cần tách cột phát hiện thay đổi với cột phân ngày ra sao?

### Bài 7 — Sửa một thiết kế sai

Nhóm đề xuất:

```text
- Bỏ offset khỏi chuỗi rồi lưu vào timestamp_utc.
- Mọi timestamp thiếu thì thay bằng ingested_at.
- Mọi bản sửa đổi event_time thành thời gian sửa.
- Group theo event_at::date, để timezone session mặc định.
- Incremental theo max event_time.
- Replay ghi đè first_ingested_at bằng thời gian hiện tại.
- Chỉ kiểm tra tổng toàn kho trước/sau.
```

Nêu rủi ro từng ý và đề xuất một thiết kế có thể replay, sửa và đối soát.

## 14. Hướng dẫn đáp án

### Bài 1

a. Event time chuẩn hóa + business calendar/zone của site, sau chọn đúng revision và phạm vi đầy đủ.

b. Source update/CDC position hoặc cursor có hợp đồng phát hiện thay đổi, không mặc định event time. Cần xử lý timestamp ties, visibility, delete và clock.

c. Ingested_at trừ source_updated_at khi hai trường có nghĩa và đồng hồ đủ tin cậy; metric có thể gồm nhiều công đoạn.

d. Processed_at/run_id của đợt backfill; không ghi thay event time.

e. Publication artifact/generation và input cutoff/frontier, lịch sử revision/tiếp nhận cùng logic/calendar version. Current row đơn lẻ thường không đủ.

### Bài 2

a. 2026-11-11T17:05:00Z.

b. 2026-11-11T16:55:00Z.

c. Không. Chúng lần lượt là 05:30Z và 06:30Z, cách nhau một giờ.

d. Không. Gắn Z là một quyết định diễn giải local như UTC, có thể làm sai instant. Cần zone/profile hoặc trạng thái thiếu thông tin.

### Bài 3

a. 10+20+12+5=47.

b. E1v2=12, E2v1=20, E3v1=5; tổng 37.

c. Ngày 2026-11-11: 20. Ngày 2026-11-12: 17.

d. UTC date 2026-11-11: 32. UTC date 2026-11-12: 5.

e. Updated_at mô tả hoạt động ghi/sửa. Nó có thể đưa quan sát phát sinh ngày trước sang ngày nguồn cập nhật, như E2.

### Bài 4

a. [2026-11-11T17:00:00Z, 2026-11-12T17:00:00Z).

b. Không; end mở.

c. Nó phụ thuộc precision và dễ bỏ phần thời gian sau giá trị đã chọn. Dùng đầu ngày kế tiếp làm end độc quyền.

d. Chuyển DST có thể làm khoảng giữa hai local midnight khác 24 giờ. Tính hai boundary bằng zone và ngày tương ứng.

e. Không. Engine có thể tự giải nghĩa/điều chỉnh. Cần chính sách kiểm tra gap/fold của ứng dụng.

### Bài 5

a. 1 giờ 57 phút.

b. 2 phút.

c. Event age còn gồm thời gian tới lúc nguồn ghi bản sửa của một quan sát cũ. Nó không chỉ đo phần pipeline vận chuyển bản sửa.

d. Không. Giữ bằng chứng và kiểm tra clock, timezone, epoch và ngữ nghĩa trường. Nếu loại khỏi một metric, công bố phần bị loại.

### Bài 6

a. Có. R2 có event time 16:55 cũ hơn cursor; R3 giữ cùng event time 17:05 dù revision mới.

b. Không. >= có thể nhận lại R3 tại điểm bằng nhau nhưng vẫn bỏ R2 và các event cũ hơn nằm ngoài điều kiện.

c. Chưa. Nó có thể hỗ trợ paging ổn định trong snapshot, không tạo commit order hoặc giải quyết giao dịch lộ ra sau với updated_at cũ.

d. Trích xuất theo cơ chế thay đổi đáng tin cậy; merge theo identity/version; tính business date từ event time để cập nhật đúng scope/partition, kể cả ngày cũ.

### Bài 7

- Bỏ offset làm mất ngữ cảnh và có thể dịch instant.
- Thay mọi thiếu bằng ingested_at làm lỗi/unknown trông như event vừa xảy ra.
- Đổi event time ở mọi bản sửa làm thay thời gian nghiệp vụ.
- Cast date theo session có thể đổi ngày khi môi trường đổi zone.
- Max event time bỏ dữ liệu ghi muộn và correction giữ nguyên event time.
- Ghi đè first_ingested_at làm mất lịch sử tiếp nhận và thay cutoff.
- Tổng toàn kho không phát hiện chuyển nhầm ngày hoặc sai phân bố.

Thiết kế phù hợp giữ raw, phân loại mốc thời gian theo nghĩa, chuẩn hóa instant với offset/zone xác định, lưu metadata parse/calendar/rules version, dùng ngày nghiệp vụ tường minh và cơ chế incremental có hợp đồng. Replay giữ các mốc nguồn, tạo audit lần chạy mới, rồi đối soát cả từng event/revision, instant và tổng theo ngày/ca.
