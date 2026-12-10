# Kiểm tra ngày giờ, múi giờ và lịch hợp lệ

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **giá trị ngày giờ hợp lệ về cú pháp**, **hợp lệ trên lịch**, **hợp lệ trong múi giờ** và **hợp lệ theo quy tắc nghiệp vụ**.
2. Giải thích cách dùng **UTC, offset UTC, múi giờ IANA, thời gian địa phương** và những khác biệt khi lưu hoặc hiển thị timestamp.
3. Phát hiện **ngày không tồn tại, năm nhuận, thời gian ngoài khoảng, giờ DST bị bỏ qua (gap) hoặc lặp lại (overlap)**.
4. Thiết kế quy tắc theo sáu chiều chất lượng dữ liệu, đặc biệt phân biệt **validity** với **completeness, accuracy, consistency và timeliness**.
5. Kiểm tra ngày giờ từ dữ liệu thô bằng **PostgreSQL**, xác thực nghiêm ngặt timestamp kèm múi giờ bằng **Java 17**.
6. Áp dụng **lịch nghiệp vụ, ngày nghỉ, ngày hiệu lực, cutoff, SLA**, đồng thời công bố chỉ số, nguyên nhân lỗi và cách xử lý bản ghi không đạt.

## 1. Ngày giờ “đúng định dạng” vẫn có thể sai

Trong module **DATA_QUALITY**, kiểm tra định dạng chỉ là một phần của **tính hợp lệ (validity)**. Khi làm data profiling hoặc kiểm soát pipeline bằng SQL/Java, cần đánh giá dữ liệu có **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** cho mục đích sử dụng.

Hãy xét bốn giá trị:

~~~text
2026-02-29T10:30:00+07:00
2024-02-29T10:30:00+07:00
2026-03-08T02:30:00-05:00   [America/New_York]
2026-12-09T10:30:00+08:00   [Asia/Ho_Chi_Minh]
~~~

Tất cả trông giống một timestamp ISO có offset, nhưng:

- **2026-02-29** không tồn tại vì năm 2026 không nhuận.
- **2024-02-29** là ngày hợp lệ.
- **08/03/2026 lúc 02:30 tại New York** là một **thời gian địa phương không tồn tại** do đồng hồ chuyển từ 01:59:59 lên 03:00:00 vào ngày đó; chỉ có `-05:00` trong chuỗi chưa làm thời gian địa phương ấy hợp lệ cho múi giờ New York.
- **09/12/2026 lúc 10:30 tại TP.HCM** dùng offset `+08:00` trong ví dụ cuối, không phù hợp với múi giờ `Asia/Ho_Chi_Minh` tại thời điểm đó (UTC+07:00).

Kiểm tra đơn giản bằng biểu thức chính quy chỉ có thể xác nhận **hình dạng chuỗi**, không xác nhận lịch, thay đổi múi giờ hay chính sách nghiệp vụ.

### 1.1. Bốn lớp xác thực cần thiết

| Lớp | Câu hỏi | Ví dụ không đạt | Nguồn quy tắc |
|---|---|---|---|
| **Cú pháp / kiểu (syntactic)** | Chuỗi có theo hợp đồng, đủ năm–tháng–ngày–giờ–offset không? | `2026/12/09 10:30` khi bắt buộc ISO 8601 có offset | Data contract, parser |
| **Lịch và phạm vi (calendar/range)** | Ngày có thật không, giờ–phút–giây có thuộc miền được phép không? | `2026-02-29`, `25:00:00`, tháng 13 | Lịch Gregorian và chính sách trường |
| **Múi giờ (zoned time)** | Thời gian địa phương có tồn tại trong zone đó, offset có khớp không? | Giờ DST gap, offset `+08:00` gắn với TP.HCM năm 2026 | Cơ sở dữ liệu múi giờ IANA/tzdb |
| **Nghiệp vụ (business calendar)** | Thời gian có nằm trong kỳ, ngày làm việc, giờ giao dịch hoặc hiệu lực không? | Giao dịch được ghi vào ngày nghỉ khi hợp đồng cấm | Lịch nghiệp vụ có phiên bản |

**Kết luận “PASS” phải ghi rõ đang PASS ở lớp nào.** Một thời gian hoàn toàn có thật vẫn có thể bị cấm bởi hợp đồng nghiệp vụ; một thời gian hợp lệ trong lịch Gregorian chưa chắc xác định được một **thời điểm tuyệt đối** nếu thiếu múi giờ/offset.

## 2. Các kiểu thời gian phải được phân biệt

| Khái niệm | Ý nghĩa | Ví dụ | Khi nào dùng |
|---|---|---|---|
| **Local date** | Một ngày theo lịch, chưa gắn giờ/múi giờ | `2026-12-09` | Ngày sinh, ngày nghỉ theo khu vực |
| **Local date-time** | Ngày và giờ trên đồng hồ địa phương, chưa đủ thông tin xác định instant | `2026-12-09 10:30:00` | Giờ đặt lịch ở chi nhánh |
| **UTC offset** | Độ lệch của đồng hồ địa phương so với UTC tại một thời điểm | `+07:00`, `-05:00` | Chuyển local date-time thành instant khi offset đáng tin |
| **IANA time zone** | Tập quy tắc offset có thể đổi theo lịch sử và thời gian | `Asia/Ho_Chi_Minh`, `America/New_York` | Lịch làm việc/đặt lịch địa phương, DST |
| **Instant** | Một thời điểm duy nhất trên dòng thời gian | `2026-12-09T03:30:00Z` | Sự kiện, đối soát, tính độ trễ |
| **Business date** | Ngày nghiệp vụ theo luật chốt kỳ, không nhất thiết ngày UTC | `2026-12-09` | Hạch toán, đối soát cuối ngày |
| **Calendar version** | Phiên bản ngày nghỉ/giờ mở cửa theo địa phương hoặc doanh nghiệp | `VN-SETTLEMENT-v3` | Tái lập quyết định hợp lệ theo thời điểm |

Ví dụ:

~~~text
2026-12-09 10:30:00 +07:00
           = 2026-12-09 03:30:00 UTC
2026-12-09 03:30:00 UTC
           = 2026-12-08 22:30:00 -05:00
~~~

Ba biểu diễn trên mô tả **cùng một instant**; ngày địa phương có thể khác nhau. Khi thống kê theo ngày, phải nói rõ đang dùng **ngày UTC, ngày địa phương của nguồn hay ngày nghiệp vụ**.

### 2.1. Offset không đồng nghĩa múi giờ

Offset `-05:00` không nói rõ địa điểm hoặc quy tắc DST. Ở New York, offset mùa đông thường khác mùa hè; nhiều vùng khác cũng có thể dùng `-05:00` nhưng có luật giờ khác. Nếu chỉ lưu `-05:00`, ứng dụng có thể chuyển thành instant nhưng **không thể suy ra chắc chắn** cách đặt lịch địa phương trong tương lai.

IANA zone như `America/New_York` có quy tắc lịch sử và cập nhật. Với lịch hẹn trong tương lai, lưu **local date-time + zone ID** và chính sách xử lý khi quy tắc thay đổi; nếu người dùng đã xác nhận offset cụ thể, có thể lưu thêm offset/instant và phiên bản quy tắc để truy vết.

### 2.2. PostgreSQL và Java lưu gì?

- PostgreSQL `DATE` lưu ngày; `TIME` lưu thời gian đồng hồ; `TIMESTAMP WITHOUT TIME ZONE` là **local date-time**; `TIMESTAMPTZ` biểu diễn **instant** và được trình bày theo timezone của session.
- **`TIMESTAMPTZ` không lưu lại tên múi giờ gốc** như `Asia/Ho_Chi_Minh`. Muốn truy ngược zone người dùng cung cấp, phải lưu cột riêng.
- Java `LocalDate`, `LocalDateTime`, `Instant`, `OffsetDateTime`, `ZonedDateTime` diễn đạt các khái niệm khác nhau. Nên dùng các kiểu `java.time` thay vì ép mọi giá trị về chuỗi hoặc `java.util.Date`.
- Cả PostgreSQL và Java đều phụ thuộc quy tắc múi giờ có thể được cập nhật. Khi đối chiếu dữ liệu lâu dài, cần biết **tzdb version** và chính sách cập nhật/chốt số liệu.

**Không nên lấy timezone mặc định của server làm timezone nghiệp vụ**. Một job chạy trên máy chủ UTC, một job khác ở châu Á có thể phân ngày khác nhau nếu code không chỉ định timezone.

## 3. Kiểm tra lịch Gregorian và năm nhuận

### 3.1. Ngày tồn tại theo lịch

Với lịch Gregorian (dùng cho các ví dụ trong bài):

- Tháng 1, 3, 5, 7, 8, 10, 12 có **31 ngày**.
- Tháng 4, 6, 9, 11 có **30 ngày**.
- Tháng 2 có **28 ngày**, hoặc **29 ngày** trong năm nhuận.

Quy tắc năm nhuận:

\[
\operatorname{leap}(y)
= (y \bmod 400 = 0)
\lor ((y \bmod 4 = 0)\land(y \bmod 100 \ne 0)).
\]

Vì vậy:

| Năm | Nhận xét | 29/02 |
|---|---|---|
| 2024 | Chia hết cho 4, không chia hết cho 100 | Hợp lệ |
| 2026 | Không chia hết cho 4 | Không hợp lệ |
| 1900 | Chia hết cho 100 nhưng không chia hết cho 400 | Không hợp lệ |
| 2000 | Chia hết cho 400 | Hợp lệ |

Một regex như `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` **không đủ** để phát hiện `2026-02-29` hoặc `2026-04-31`. Parser phải kiểm tra lịch thực hoặc một bộ quy tắc tương đương.

### 3.2. Giới hạn năm và ký hiệu lịch

Câu hỏi “ngày 0000-01-01 có hợp lệ không?” phụ thuộc vào **hệ lịch, kiểu dữ liệu và hợp đồng đầu vào**. Nên đặt rõ phạm vi, chẳng hạn `0001-01-01` tới `9999-12-31` đối với nguồn chỉ hỗ trợ năm bốn chữ số dương. Java có thể biểu diễn phạm vi năm rộng hơn; các hệ CSDL cũng có miền khác. Không suy khả năng lưu trữ lớn của phần mềm thành nghiệp vụ chấp nhận mọi năm.

Khi xuất/nhập dữ liệu cổ, ngày sinh, ngày hiệu lực pháp lý hoặc lịch không phải Gregorian, cần chính sách riêng. Ví dụ lịch Nhật, lịch âm hoặc ngày tài chính 4-4-5 **không thể kiểm tra chỉ bằng quy tắc ngày dương lịch và thứ trong tuần**.

### 3.3. Kiểm tra giờ, phút, giây và độ phân giải

| Thành phần | Khoảng thường dùng trong hợp đồng `HH:mm:ss` | Ghi chú |
|---|---|---|
| Giờ | 00–23 | Một vài chuẩn cho phép `24:00` với nghĩa riêng; không tự chấp nhận khi hợp đồng cấm |
| Phút | 00–59 | `12:60` không hợp lệ |
| Giây | 00–59 | Giây nhuận `23:59:60` có chính sách/hệ thống hỗ trợ khác nhau |
| Phần lẻ giây | Theo độ chính xác hợp đồng | Nanosecond, microsecond hoặc millisecond; tránh tự cắt gây sai thời điểm |

Trong bài, định dạng hợp đồng minh họa dùng giây **00–59**, không chấp nhận `24:00` và **không chấp nhận giây nhuận ký hiệu `:60` trong chuỗi đầu vào**. Nếu tích hợp nguồn hỗ trợ leap second hoặc đồng hồ smear, phải bổ sung quy ước chuyển đổi chính thức; không tự cho qua hoặc sửa ngầm.

### 3.4. Giá trị vô nghĩa về mặt nghiệp vụ dù đúng lịch

- `1900-01-01` có thể là placeholder “chưa có ngày sinh” của hệ thống cũ.
- Ngày giao hàng trước ngày đặt đơn có thể trái ràng buộc nghiệp vụ.
- Ngày hiệu lực hợp đồng có thể được đặt trong tương lai, **không có quy tắc chung cấm mọi ngày tương lai**.
- Timestamp trong quá khứ rất xa vẫn parse được nhưng có thể nằm ngoài thời gian hệ thống bắt đầu vận hành.

Cần tách **calendar_validity** (ngày tồn tại) với **business_validity** (hợp đồng cho phép) để không gắn nhãn lỗi sai.

## 4. DST: giờ địa phương không tồn tại hoặc bị lặp

**Daylight Saving Time (DST)** là quy tắc điều chỉnh đồng hồ ở một số khu vực, thường tạo hai tình huống quan trọng cho kiểm tra validity.

### 4.1. Giờ bị bỏ qua (*gap*)

Tại **`America/New_York`**, ngày **08/03/2026**, đồng hồ chuyển từ 01:59:59 lên 03:00:00. Vì vậy:

~~~text
2026-03-08 01:30:00 America/New_York  -> tồn tại
2026-03-08 02:30:00 America/New_York  -> KHÔNG tồn tại
2026-03-08 03:30:00 America/New_York  -> tồn tại
~~~

**Không nên âm thầm đổi 02:30 thành 03:30** để “cứu” một lịch hẹn nếu chưa có chính sách nghiệp vụ và dấu vết điều chỉnh. Một số API có thể tự dịch chuyển local time trong DST gap; với kiểm soát chất lượng nghiêm ngặt, cần nhận diện và gắn lỗi rõ ràng.

### 4.2. Giờ bị lặp (*overlap*)

Ngày **01/11/2026** tại New York, đồng hồ lùi từ 02:00 về 01:00. Thời gian địa phương **01:30** xảy ra **hai lần**:

~~~text
2026-11-01T01:30:00-04:00 [America/New_York]
2026-11-01T01:30:00-05:00 [America/New_York]
~~~

Đây là hai **instant khác nhau, cách nhau một giờ**, dù cùng local date-time.

Nếu dữ liệu chỉ chứa:

~~~text
2026-11-01 01:30:00  America/New_York
~~~

thì **không đủ thông tin** để biết nó là lần 01:30 đầu tiên hay thứ hai. Hệ thống có thể trả `UNKNOWN_AMBIGUOUS`, yêu cầu offset cụ thể hoặc áp dụng một chính sách chọn offset đã thỏa thuận và ghi rõ trong metadata. Không coi local time này là một instant duy nhất theo mặc định.

### 4.3. Không áp dụng DST tùy tiện cho Việt Nam

`Asia/Ho_Chi_Minh` đang sử dụng UTC+07:00 trong giai đoạn hiện đại của các ví dụ; không dùng quy tắc đổi giờ ở New York để kiểm tra timestamp tại TP.HCM. Nhưng cũng không nên mặc định **mọi nơi trên thế giới luôn có offset cố định**, hoặc dùng một bảng offset gắn cứng theo quốc gia cho mọi giai đoạn lịch sử.

### 4.4. Đối chiếu local date-time, zone ID và offset

Nếu một đầu vào cung cấp cả:

~~~text
local time : 2026-12-09T10:00:00
zone      : Asia/Ho_Chi_Minh
offset    : +08:00
~~~

thì một parser offset đơn thuần có thể chuyển thành instant `2026-12-09T02:00:00Z`, nhưng bản ghi **không nhất quán với zone được khai báo**. Xác thực phải lấy danh sách offset hợp lệ của **zone ở đúng local date-time**, rồi kiểm tra offset đầu vào có thuộc danh sách đó hay không.

- **0 offset hợp lệ:** giờ không tồn tại (gap), `FAIL`.
- **1 offset hợp lệ:** offset phải khớp, nếu không `FAIL`.
- **2 offset hợp lệ:** giờ lặp (overlap); nếu input có một offset hợp lệ thì có thể xác định instant, đồng thời ghi nhận đây là trường hợp overlap.
- Nếu **thiếu offset** trong một thời gian overlap: `UNKNOWN` hoặc xử lý theo chính sách phân giải đã phê duyệt.

Java `ZoneRules.getValidOffsets(LocalDateTime)` trực tiếp cung cấp thông tin này.

## 5. Hợp đồng dữ liệu ngày giờ và phân loại kết quả

Một sản phẩm dữ liệu cần quy định:

~~~text
field: payment_event_at
source: payment_gateway
type: timestamp with explicit offset
accepted_text_format: yyyy-MM-dd'T'HH:mm:ss[.fraction]+/-HH:mm or Z
zone_id_field: source_zone
approved_zones: registry of IANA zone IDs
calendar_system: proleptic Gregorian for supported range
allowed_years: 2000..2100 (business policy example)
offset_zone_match: required
dst_gap_policy: reject and quarantine
dst_overlap_policy: accept only if offset disambiguates
missing_time_policy: UNKNOWN for validity, FAIL for required completeness
clock_skew_tolerance: 2 minutes (example; not a universal rule)
business_date_basis: event_at localized to source_zone
owner: Payment Data Owner
rule_version: DQ-TIME-01-v1
~~~

Đây là **minh họa hợp đồng dữ liệu**, không phải một cấu hình bổ sung vào YAML metadata của bài học.

### 5.1. Bốn trạng thái đánh giá

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **PASS** | Có đủ bằng chứng và đáp ứng điều kiện | 29/02/2024 với offset hợp lệ |
| **FAIL** | Có bằng chứng vi phạm | 29/02/2026; offset sai zone; giờ DST gap |
| **UNKNOWN** | Thiếu thông tin để đánh giá | Không có timestamp, không có zone bắt buộc, thiếu lịch tham chiếu |
| **NOT_APPLICABLE** | Quy tắc không áp dụng theo điều kiện đã xác minh | Giờ đóng quầy không áp dụng cho sự kiện API 24/7 |

Nếu timestamp bắt buộc mà bị NULL, phép đo **completeness** có thể là FAIL, đồng thời phép đo **validity** là UNKNOWN. Không nên đổi NULL thành `1970-01-01`, `1900-01-01`, `0000-00-00` hay `Instant.EPOCH` chỉ để parser không lỗi.

### 5.2. Mỗi quy tắc cần một mã lỗi có thể hành động

Ví dụ:

| Mã | Loại | Hướng xử lý |
|---|---|---|
| `MISSING_EVENT_TIME` | Thiếu đầu vào | Đối soát nguồn, yêu cầu bổ sung |
| `INVALID_DATE_FORMAT` | Sai cú pháp | Kiểm tra contract và parser |
| `INVALID_CALENDAR_DATE` | Ngày không tồn tại | Kiểm tra mapping, dữ liệu gốc |
| `TIME_OUT_OF_RANGE` | Giờ/phút/giây ngoài miền | Kiểm tra đơn vị/thư viện chuyển đổi |
| `INVALID_ZONE_ID` | Múi giờ không được cho phép | Chuẩn hóa từ registry được phê duyệt |
| `NONEXISTENT_LOCAL_TIME` | DST gap | Cách ly hoặc sửa theo bằng chứng |
| `AMBIGUOUS_LOCAL_TIME` | DST overlap chưa phân giải | Yêu cầu offset/instant |
| `OFFSET_ZONE_MISMATCH` | Offset không phù hợp zone | Kiểm tra nguồn và quy tắc tzdb |
| `OUTSIDE_BUSINESS_CALENDAR` | Trái lịch nghiệp vụ | Kiểm tra lịch chi nhánh/ngoại lệ |
| `CLOCK_ORDER_INVALID` | Mốc thời gian trái thứ tự cho phép | Điều tra clock skew hoặc mapping |
| `REFERENCE_CALENDAR_MISSING` | Chưa có lịch đủ tin cậy | UNKNOWN, không tự mặc định ngày làm việc |

Mã lỗi giúp data profiling phát hiện kiểu bất thường, đánh giá tỷ trọng, xác định owner và nạp lại các sự kiện bị ảnh hưởng. Một bản ghi có thể chứa **nhiều loại lỗi**, nên khi đếm **số bản ghi lỗi phân biệt** cần đếm theo khóa logic, không cộng số lượng lỗi của từng rule.

## 6. Data profiling cho trường ngày giờ

Trước khi áp quy tắc chặn, hãy thống kê:

- Tỷ lệ NULL, rỗng, placeholder `0000-00-00`, `N/A`, `1900-01-01` theo từng hệ thống nguồn.
- Các định dạng thực gặp: ISO 8601 có offset, chuỗi local time thiếu offset, số epoch, chuỗi `dd/MM/yyyy` hoặc `MM/dd/yyyy`.
- Tỷ lệ parse được, lỗi lịch, lệch offset-zone, DST gap/overlap.
- Phân bố năm/tháng/ngày, số liệu ở biên năm, cuối tháng, 29/02, thời điểm chuyển DST.
- Độ lệch `event_at` so với `ingested_at` và `published_at`, theo nguồn và múi giờ.
- Số timestamp nằm ngoài giới hạn nghiệp vụ, đặc biệt các mốc mặc định bất thường.
- Số bản ghi bị phân loại UNKNOWN vì thiếu zone, lịch tham chiếu hoặc timestamp nguồn.

Một nhóm bản ghi thuộc vùng `America/New_York` có thể có tỷ lệ lỗi cao quanh tháng 3 và tháng 11, trong khi nhóm `Asia/Ho_Chi_Minh` không có loại lỗi DST tương tự trong các năm minh họa. Cần phân nhóm **nguồn × zone × ngày** trước khi kết luận lỗi do toàn bộ pipeline.

### 6.1. Cẩn thận với số epoch

~~~text
1730000000       -> thường là số giây Unix
1730000000000    -> thường là số mili giây Unix
~~~

Hai giá trị có tỷ lệ 1.000 nhưng **không được tự suy đơn vị chỉ từ số chữ số** nếu hợp đồng nguồn chưa rõ. Nhầm giây với mili giây có thể đưa dữ liệu đến năm rất xa hoặc gây overflow. Cần quy ước `epoch_unit` theo nguồn, kiểm tra phạm vi năm sau chuyển đổi, giữ đơn vị đã xác nhận và bản gốc.

Trong PostgreSQL, `to_timestamp(numeric)` nhận **giây Unix**, không phải mili giây. Muốn xử lý giá trị millisecond theo hợp đồng, phải chia cho **1000.0** trước:

~~~sql
SELECT
    to_timestamp(1730000000) AS from_seconds,
    to_timestamp(1730000000000 / 1000.0) AS from_milliseconds;
~~~

Hai biểu thức trên biểu diễn cùng instant theo ví dụ. Chúng không giải quyết được sai đơn vị nếu dữ liệu nguồn trộn cả hai loại mà không có metadata.

## 7. PostgreSQL: kiểm tra cú pháp và lịch trước khi chuyển kiểu

### 7.1. Vì sao không cast ngay mọi chuỗi?

Một câu lệnh như:

~~~sql
SELECT raw_event_time::timestamp
FROM staging_event_times;
~~~

có thể **làm lỗi cả truy vấn** nếu gặp ngày không tồn tại. Mặt khác, việc một bộ parser chấp nhận chuỗi chưa chứng minh chuỗi tuân thủ **đúng chuẩn ISO** mà hợp đồng yêu cầu. Phải phân loại giá trị lỗi ngay ở vùng thô và chỉ chuyển kiểu sau khi đã xác minh đủ điều kiện.

Ví dụ sau tương thích cách xử lý của PostgreSQL thông dụng, không dùng tính năng kiểm tra input đặc thù của một phiên bản mới. Nó chứng minh nguyên tắc **regex hình dạng + giới hạn năm/tháng/ngày/giờ** trước khi dựng local timestamp.

### 7.2. Kiểm tra local date-time bằng các thành phần số

Đặt hợp đồng trong ví dụ là `YYYY-MM-DD HH:MM:SS`, năm `0001..9999`, giây `00..59`, không có offset. Bảng `VALUES` minh họa được đọc trực tiếp; trong pipeline thật thay bằng bảng staging.

~~~sql
WITH raw(event_id, local_text, zone_id) AS (
    VALUES
      ('E01', '2024-02-29 09:15:00', 'Asia/Ho_Chi_Minh'),
      ('E02', '2026-02-29 09:15:00', 'Asia/Ho_Chi_Minh'),
      ('E03', '2026-13-09 10:00:00', 'Asia/Ho_Chi_Minh'),
      ('E04', '2026-12-09 25:00:00', 'Asia/Ho_Chi_Minh'),
      ('E05', '2026/12/09 10:00:00', 'Asia/Ho_Chi_Minh'),
      ('E06', NULL,                  'Asia/Ho_Chi_Minh'),
      ('E07', '2026-03-08 02:30:00', 'America/New_York'),
      ('E08', '2026-11-01 01:30:00', 'America/New_York')
),
shape AS (
    SELECT *,
           COALESCE(
               local_text ~
                 '^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}$',
               FALSE
           ) AS shape_ok
    FROM raw
),
parts AS (
    SELECT *,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 1, 4)::int END AS yr,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 6, 2)::int END AS mon,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 9, 2)::int END AS dy,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 12, 2)::int END AS hr,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 15, 2)::int END AS mi,
           CASE WHEN shape_ok THEN SUBSTRING(local_text, 18, 2)::int END AS sec
    FROM shape
),
bounds AS (
    SELECT *,
           CASE
             WHEN mon IN (1,3,5,7,8,10,12) THEN 31
             WHEN mon IN (4,6,9,11) THEN 30
             WHEN mon = 2
               THEN CASE
                 WHEN MOD(yr,400) = 0
                   OR (MOD(yr,4) = 0 AND MOD(yr,100) <> 0)
                 THEN 29 ELSE 28 END
             ELSE 0
           END AS max_day
    FROM parts
),
validated AS (
    SELECT *,
           CASE
              WHEN local_text IS NULL OR BTRIM(local_text) = ''
                THEN 'UNKNOWN_MISSING'
              WHEN NOT shape_ok THEN 'FAIL_FORMAT'
              WHEN yr NOT BETWEEN 1 AND 9999
                OR mon NOT BETWEEN 1 AND 12
                OR dy NOT BETWEEN 1 AND max_day
                OR hr NOT BETWEEN 0 AND 23
                OR mi NOT BETWEEN 0 AND 59
                OR sec NOT BETWEEN 0 AND 59
                THEN 'FAIL_CALENDAR_OR_TIME_RANGE'
              ELSE 'PASS_CALENDAR'
           END AS calendar_status
    FROM bounds
)
SELECT
    event_id, zone_id, local_text, calendar_status,
    CASE WHEN calendar_status = 'PASS_CALENDAR'
      THEN make_timestamp(yr, mon, dy, hr, mi, sec)
    END AS local_timestamp
FROM validated
ORDER BY event_id;
~~~

Kết quả mong đợi:

| ID | Kết quả kiểm tra lịch | Lưu ý |
|---|---|---|
| E01 | PASS_CALENDAR | 29/02/2024 tồn tại |
| E02 | FAIL_CALENDAR_OR_TIME_RANGE | 29/02/2026 không tồn tại |
| E03 | FAIL_CALENDAR_OR_TIME_RANGE | Tháng 13 |
| E04 | FAIL_CALENDAR_OR_TIME_RANGE | Giờ 25 |
| E05 | FAIL_FORMAT | Sai dấu phân tách so với hợp đồng |
| E06 | UNKNOWN_MISSING | NULL; kiểm tra completeness riêng |
| E07 | PASS_CALENDAR | **Chưa kiểm tra DST**: 02:30 có thể không tồn tại tại New York |
| E08 | PASS_CALENDAR | **Chưa kiểm tra DST**: 01:30 mơ hồ tại New York |

**Đây mới là lớp kiểm tra lịch và đồng hồ**, chưa phải kiểm tra múi giờ. Không biến `PASS_CALENDAR` thành `PASS_ALL_RULES`. Dùng `make_timestamp` chỉ khi đã kiểm tra điều kiện nhằm tránh lỗi cast; với dữ liệu lớn nên lưu các trường hợp không đạt vào bảng lỗi có reason code.

### 7.3. Chuyển local time và kiểm tra lại zone

PostgreSQL có toán tử `AT TIME ZONE`:

~~~sql
SELECT
    TIMESTAMP '2026-12-09 10:30:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS event_instant,
    (
       TIMESTAMPTZ '2026-12-09 03:30:00+00'
         AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS local_in_vietnam;
~~~

- `timestamp WITHOUT time zone AT TIME ZONE zone` diễn giải local timestamp theo zone để tạo `timestamptz` (instant).
- `timestamptz AT TIME ZONE zone` chuyển một instant thành local timestamp trong zone.
- Phải xác minh `zone` từ **danh sách zone được phê duyệt**; zone không tồn tại có thể khiến truy vấn lỗi.
- Với DST gap/overlap, PostgreSQL có quy tắc tự phân giải thời gian địa phương. Không xem kết quả chuyển đổi thành instant là bằng chứng chắc chắn rằng local time ban đầu tồn tại và không mơ hồ.

Có thể dùng kiểm tra **vòng đi-vòng lại** làm tín hiệu phát hiện giờ DST gap sau khi đã xác thực zone:

~~~sql
WITH sample(local_time, zone_id) AS (
    VALUES
      (TIMESTAMP '2026-03-08 02:30:00', 'America/New_York'),
      (TIMESTAMP '2026-11-01 01:30:00', 'America/New_York')
)
SELECT
    local_time,
    zone_id,
    ((local_time AT TIME ZONE zone_id)
        AT TIME ZONE zone_id) AS round_trip_local_time,
    (
      ((local_time AT TIME ZONE zone_id)
          AT TIME ZONE zone_id) = local_time
    ) AS survives_round_trip
FROM sample;
~~~

Nếu không bảo toàn local time, đây là dấu hiệu local timestamp đã bị **điều chỉnh trong quá trình diễn giải**, có thể do gap. Nhưng **round-trip giữ nguyên không chứng minh local time không mơ hồ**: trong overlap, cả hai instant có thể cùng hiển thị một local time. Để xác định **0/1/2 offset hợp lệ** và khớp offset đầu vào, ví dụ Java ở phần sau thích hợp hơn.

## 8. SQL: xác minh ngày nghiệp vụ và dữ liệu đã chuẩn hóa

Giả sử dữ liệu đã được parser đáng tin chuẩn hóa thành:

~~~text
normalized_events(
    event_id TEXT,
    source_system TEXT,
    event_at TIMESTAMPTZ,
    source_zone TEXT,
    ingested_at TIMESTAMPTZ,
    business_date DATE,
    calendar_code TEXT,
    calendar_version TEXT
)

approved_time_zones(zone_id TEXT PRIMARY KEY)
business_calendar(
    calendar_code TEXT,
    calendar_version TEXT,
    local_date DATE,
    is_working_day BOOLEAN
)
~~~

Danh mục `approved_time_zones` là danh sách zone được nghiệp vụ chấp nhận; `business_calendar` là lịch theo **mã nghiệp vụ + phiên bản + ngày**, có duy nhất một hàng cho mỗi tổ hợp. Không dùng một lịch nghỉ toàn cầu cho mọi chi nhánh hoặc quốc gia.

### 8.1. Kiểm tra ngày nghiệp vụ theo múi giờ nguồn

~~~sql
SELECT
    e.event_id,
    e.source_system,
    e.source_zone,
    e.business_date,
    CASE
        WHEN e.event_at IS NULL THEN 'UNKNOWN_MISSING_EVENT_TIME'
        WHEN e.source_zone IS NULL
          OR BTRIM(e.source_zone) = ''
          THEN 'UNKNOWN_MISSING_ZONE'
        WHEN z.zone_id IS NULL THEN 'FAIL_UNAPPROVED_ZONE'
        WHEN e.business_date IS NULL
          THEN 'UNKNOWN_MISSING_BUSINESS_DATE'
        WHEN e.business_date IS DISTINCT FROM
             (e.event_at AT TIME ZONE z.zone_id)::date
          THEN 'FAIL_BUSINESS_DATE_MISMATCH'
        ELSE 'PASS'
    END AS business_date_check
FROM normalized_events AS e
LEFT JOIN approved_time_zones AS z
       ON z.zone_id = e.source_zone;
~~~

Chỉ dùng timezone từ bảng whitelist sau khi join, tránh truyền chuỗi nguồn chưa xác minh vào phép chuyển đổi. Độ hợp lệ của `event_at` dưới dạng instant **không chứng minh timestamp thô đã đúng zone**; lớp raw phải được kiểm tra trước đó.

Một ngày nghiệp vụ có thể **không bằng ngày địa phương của event time** nếu doanh nghiệp chốt lúc 03:00 hoặc dùng kỳ hạch toán khác. Khi ấy cần thay biểu thức so ngày ở trên bằng **quy tắc business cutoff có phiên bản**. Không mặc định mọi nghiệp vụ chốt lúc 00:00.

### 8.2. Kiểm tra ngày làm việc và lịch theo phiên bản

Giả sử hệ thống chỉ cho phép một loại sự kiện có `event_at` nằm trong ngày làm việc. Đây là **quy tắc nghiệp vụ riêng**, không phải yêu cầu áp dụng cho mọi giao dịch, vì nhiều dịch vụ hoạt động cả cuối tuần.

~~~sql
WITH local_events AS (
    SELECT e.*,
           z.zone_id AS verified_zone,
           CASE WHEN z.zone_id IS NOT NULL
                  AND e.event_at IS NOT NULL
             THEN (e.event_at AT TIME ZONE z.zone_id)::date
           END AS source_local_date
    FROM normalized_events AS e
    LEFT JOIN approved_time_zones AS z
           ON z.zone_id = e.source_zone
)
SELECT
    e.event_id,
    e.calendar_code,
    e.calendar_version,
    e.source_local_date,
    CASE
      WHEN e.event_at IS NULL OR e.verified_zone IS NULL
        THEN 'UNKNOWN_TIME_OR_ZONE'
      WHEN e.calendar_code IS NULL
        OR e.calendar_version IS NULL
        THEN 'UNKNOWN_CALENDAR_REFERENCE'
      WHEN c.local_date IS NULL
        THEN 'UNKNOWN_CALENDAR_DAY_MISSING'
      WHEN c.is_working_day IS NULL
        THEN 'UNKNOWN_CALENDAR_FLAG_MISSING'
      WHEN c.is_working_day THEN 'PASS_WORKING_DAY'
      ELSE 'FAIL_NON_WORKING_DAY'
    END AS business_calendar_check
FROM local_events AS e
LEFT JOIN business_calendar AS c
  ON c.calendar_code = e.calendar_code
 AND c.calendar_version = e.calendar_version
 AND c.local_date = e.source_local_date;
~~~

Nếu `business_calendar` thiếu ngày, hãy trả **UNKNOWN** và tạo cảnh báo về dữ liệu tham chiếu; **đừng mặc định** ngày đó là ngày làm việc. Nếu có ngoại lệ mở cửa ngày nghỉ, biểu thức phải xét **ngoại lệ của đúng chi nhánh và đúng phiên bản lịch**, không dựa duy nhất vào thứ Bảy/Chủ nhật.

### 8.3. Kiểm tra thứ tự thời gian và độ kịp thời

Bản ghi có event time sau ingest time có thể do lệch đồng hồ, đồng bộ sai hoặc dữ liệu bị gán timestamp của tương lai. Không nên khẳng định mọi sự kiện “ở tương lai” là không hợp lệ, vì ví dụ `scheduled_at` của lịch đặt hẹn có thể hợp lệ trong tương lai.

Riêng với **event thực sự đã xảy ra** và `ingested_at` là thời điểm nhận tại đích, có thể dùng hai ngưỡng minh họa:

- Clock skew cho phép **2 phút**: `event_at <= ingested_at + interval '2 minutes'`.
- Ingest SLA **15 phút**: `ingested_at <= event_at + interval '15 minutes'`.

~~~sql
SELECT
    event_id,
    event_at,
    ingested_at,
    CASE
      WHEN event_at IS NULL OR ingested_at IS NULL
        THEN 'UNKNOWN_MISSING_TIMESTAMP'
      WHEN event_at > ingested_at + INTERVAL '2 minutes'
        THEN 'FAIL_CLOCK_ORDER'
      ELSE 'PASS_CLOCK_ORDER'
    END AS clock_order_check,
    CASE
      WHEN event_at IS NULL OR ingested_at IS NULL
        THEN 'UNKNOWN_MISSING_TIMESTAMP'
      WHEN ingested_at < event_at
        THEN 'UNKNOWN_NEGATIVE_DELAY_INVESTIGATE'
      WHEN ingested_at <= event_at + INTERVAL '15 minutes'
        THEN 'PASS_TIMELY'
      ELSE 'FAIL_LATE'
    END AS ingest_timeliness
FROM normalized_events;
~~~

**Hai quy tắc này có phạm vi khác nhau:**

- `clock_order_check` cho phép event time chạy trước ingest tối đa 2 phút để phản ánh chính sách skew; cần xác minh độ lệch đồng hồ thực tế.
- `ingest_timeliness` trong ví dụ yêu cầu độ trễ **không âm** để kết luận PASS; khi phát hiện độ trễ âm, phân loại UNKNOWN và điều tra thay vì tự coi là đến sớm và đạt SLA. Tùy chính sách được phê duyệt, doanh nghiệp có thể xử lý độ trễ âm trong phạm vi skew khác đi.
- Timeliness là chiều **kịp thời**, khác với validity của ngày giờ và accuracy đối với thực tế.

Nếu muốn đo độ kịp thời đầu cuối cho cả **sự kiện chưa đến**, cần đối chiếu **manifest nguồn**. Query chỉ có hàng tại đích không thể tự đếm các sự kiện đã mất.

## 9. Java 17: phân tích nghiêm ngặt offset và quy tắc DST

Với lịch hẹn hoặc event có cả local date-time, offset và IANA zone, Java `java.time` cung cấp API để kiểm tra **thời gian hợp lệ trong zone**.

Ví dụ cho phép đúng định dạng ISO local date-time + giây + offset như `2026-12-09T10:30:00+07:00`. Đầu vào phải có **offset**, và zone ID phải nằm trong danh sách được phép; việc chấp nhận phần lẻ giây tối đa 9 chữ số là có chủ đích.

~~~java
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeFormatterBuilder;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.time.temporal.ChronoField;
import java.time.zone.ZoneRules;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class StrictTemporalValidator {
    private static final Set<String> APPROVED_ZONES = Set.of(
            "Asia/Ho_Chi_Minh", "America/New_York");

    private static final DateTimeFormatter INPUT_FORMAT =
            new DateTimeFormatterBuilder()
                    .appendPattern("uuuu-MM-dd'T'HH:mm:ss")
                    .optionalStart()
                      .appendFraction(
                          ChronoField.NANO_OF_SECOND, 1, 9, true)
                    .optionalEnd()
                    .appendOffsetId()
                    .toFormatter(Locale.ROOT)
                    .withResolverStyle(ResolverStyle.STRICT);

    enum Status { PASS, FAIL, UNKNOWN }

    record Validation(
            Status status,
            String reason,
            Instant instant,
            boolean dstOverlap
    ) {}

    static Validation check(String raw, String zoneText) {
        if (raw == null || raw.isBlank()) {
            return new Validation(
                    Status.UNKNOWN, "MISSING_EVENT_TIME", null, false);
        }
        if (zoneText == null || zoneText.isBlank()) {
            return new Validation(
                    Status.UNKNOWN, "MISSING_ZONE_ID", null, false);
        }
        if (!APPROVED_ZONES.contains(zoneText)) {
            return new Validation(
                    Status.FAIL, "UNAPPROVED_ZONE", null, false);
        }

        try {
            OffsetDateTime parsed =
                    OffsetDateTime.parse(raw, INPUT_FORMAT);
            ZoneId zone = ZoneId.of(zoneText);
            LocalDateTime local = parsed.toLocalDateTime();
            ZoneOffset claimedOffset = parsed.getOffset();

            ZoneRules rules = zone.getRules();
            List<ZoneOffset> offsets = rules.getValidOffsets(local);

            if (offsets.isEmpty()) {
                return new Validation(
                        Status.FAIL, "NONEXISTENT_LOCAL_TIME",
                        null, false);
            }
            if (!offsets.contains(claimedOffset)) {
                return new Validation(
                        Status.FAIL, "OFFSET_ZONE_MISMATCH",
                        null, offsets.size() == 2);
            }

            return new Validation(
                    Status.PASS,
                    offsets.size() == 2
                        ? "VALID_RESOLVED_DST_OVERLAP" : "VALID",
                    parsed.toInstant(), offsets.size() == 2);
        } catch (DateTimeParseException ex) {
            return new Validation(
                    Status.FAIL, "INVALID_FORMAT_OR_CALENDAR",
                    null, false);
        } catch (DateTimeException ex) {
            return new Validation(
                    Status.FAIL, "INVALID_DATE_OR_ZONE",
                    null, false);
        }
    }

    static String ingestSla(
            Validation validation,
            Instant ingestedAt,
            Duration maximumDelay
    ) {
        if (validation.status() != Status.PASS
                || ingestedAt == null) {
            return "UNKNOWN";
        }
        Duration delay = Duration.between(
                validation.instant(), ingestedAt);
        if (delay.isNegative()) {
            return "UNKNOWN_NEGATIVE_DELAY";
        }
        return delay.compareTo(maximumDelay) <= 0
                ? "PASS_TIMELY" : "FAIL_LATE";
    }

    public static void main(String[] args) {
        String[][] samples = {
            {"2024-02-29T10:30:00+07:00", "Asia/Ho_Chi_Minh"},
            {"2026-02-29T10:30:00+07:00", "Asia/Ho_Chi_Minh"},
            {"2026-03-08T02:30:00-05:00", "America/New_York"},
            {"2026-11-01T01:30:00-04:00", "America/New_York"},
            {"2026-12-09T10:30:00+08:00", "Asia/Ho_Chi_Minh"},
            {"2026-12-09T10:30:00+07:00", "Asia/Ho_Chi_Minh"}
        };
        for (String[] sample : samples) {
            System.out.printf("%s | %s => %s%n",
                    sample[0], sample[1],
                    check(sample[0], sample[1]));
        }
    }
}
~~~

**Kết quả mong đợi về ngữ nghĩa:**

| Trường hợp | Kết quả | Vì sao |
|---|---|---|
| 29/02/2024, `+07`, TP.HCM | PASS | Ngày nhuận có thật, offset phù hợp |
| 29/02/2026, `+07`, TP.HCM | FAIL | Ngày không tồn tại; parser STRICT từ chối |
| 08/03/2026, 02:30, New York | FAIL | Giờ DST gap không tồn tại |
| 01/11/2026, 01:30 `-04`, New York | PASS, overlap=true | Offset xác định được lần xuất hiện |
| 09/12/2026, 10:30 `+08`, TP.HCM | FAIL | Offset không nằm trong offset hợp lệ của zone |
| 09/12/2026, 10:30 `+07`, TP.HCM | PASS | Offset và zone tương thích |

**Những điểm cần chú ý trong đoạn Java:**

- Mẫu sử dụng `uuuu` (proleptic year) với `ResolverStyle.STRICT`, tránh parser tự chỉnh ngày không có thật. Tránh dùng bộ parser lenient khi kết quả cần dùng cho data-quality gate.
- Offset là thông tin **bắt buộc** của hợp đồng ví dụ; nếu nguồn chỉ cung cấp local time + zone, cần mô hình hóa trạng thái DST overlap chưa phân giải thay vì tự chọn offset.
- `getValidOffsets(local)` cho biết **0, 1 hoặc 2 offset** theo quy tắc zone ở local time đó; không suy bằng offset hiện tại của máy chủ.
- `ingestSla` là **quy tắc timeliness riêng**. Một timestamp PASS về calendar/zone chưa chắc PASS về SLA, và ngược lại.
- `APPROVED_ZONES` ở đây là danh sách nhỏ phục vụ bài tập; hệ thống thật nên dùng registry có chủ sở hữu và version.
- Catch lỗi parse gộp vào reason `INVALID_FORMAT_OR_CALENDAR`; sản phẩm thực tế có thể phân loại chi tiết hơn và lưu trường lỗi, không log dữ liệu nhạy cảm.
- Hãy lưu **input thô, zone ID, offset được cung cấp, instant chuẩn hóa, version của tzdb/rule và thời điểm đo**, để có thể điều tra khi thư viện hoặc quy tắc lịch thay đổi.

## 10. Kiểm tra lịch nghiệp vụ theo nguồn, vùng và ngày hiệu lực

Một timestamp có thể hợp lệ về mặt kỹ thuật nhưng không hợp lệ theo sản phẩm dữ liệu:

- Ngân hàng chỉ quyết toán một loại lệnh vào **ngày làm việc** và trước giờ cutoff.
- Kho hàng chỉ cho phép đặt lịch nhận hàng trong **giờ mở cửa từng chi nhánh**.
- Hợp đồng có **effective_from/effective_to**; các sự kiện ngoài khoảng hiệu lực phải bị phân loại.
- Hệ thống hỗ trợ khách hàng 24/7 có thể cho phép sự kiện cuối tuần, nên **không áp dụng** quy tắc nghỉ lễ của dịch vụ thanh toán.

### 10.1. Thiết kế bảng lịch có version

Một bảng lịch tham chiếu có thể có:

~~~text
calendar_id
calendar_version
region_or_branch
local_date
is_working_day
opening_time
closing_time
holiday_code
effective_from
effective_to
approved_by
~~~

Không được xem tất cả cuối tuần là ngày nghỉ nếu doanh nghiệp có lịch hoạt động khác, và không tự lấy lịch nghỉ năm nay để đánh giá lịch sử năm trước. Lịch ngày nghỉ có thể thay đổi do quy định hoặc thông báo mới; đánh giá và công bố phải có **phiên bản lịch**, **ngày hiệu lực** và chủ sở hữu.

Với giờ mở cửa, cần định nghĩa:

- Hai mốc biên có bao gồm hay không, ví dụ `[09:00,17:00)`.
- Thời gian qua nửa đêm, ví dụ ca `22:00–06:00`.
- Ngày có DST gap/overlap.
- Ngoại lệ do bảo trì, nghỉ lễ hoặc đơn vị kinh doanh.
- Thời điểm hiệu lực của lịch và timezone tương ứng.

Nếu thiếu bảng lịch của một chi nhánh, kết quả quy tắc là **UNKNOWN / REFERENCE_CALENDAR_MISSING**, không phải mặc định là làm việc hoặc nghỉ.

### 10.2. Thứ tự kiểm tra được khuyến nghị

~~~mermaid
flowchart LR
    A["Dữ liệu nguồn thô"] --> B["Kiểm tra thiếu / placeholder"]
    B --> C["Parse cú pháp STRICT"]
    C --> D["Kiểm tra lịch và phạm vi"]
    D --> E["Kiểm tra zone / offset / DST"]
    E --> F["Chuẩn hóa thành Instant"]
    F --> G["Áp dụng lịch nghiệp vụ có version"]
    G --> H["Kiểm tra quan hệ & timeliness"]
    H --> I["Lưu PASS / FAIL / UNKNOWN và bằng chứng"]
    I --> J["Cảnh báo / cách ly / đối soát / nạp lại"]
~~~

**Không nên chuyển sang thời điểm tuyệt đối trước khi giải quyết nhập nhằng địa phương** nếu nguồn chỉ có local date-time; điều đó có thể khiến chọn sai instant trong giờ overlap. Cũng không nên sửa một local time không tồn tại bằng cơ chế mặc định mà không ghi nhận.

## 11. Đo chất lượng và xây SLO cho ngày giờ

Một quy tắc validity trả kết quả ở một snapshot hoặc cửa sổ. Đặt:

- \(P\): số bản ghi đạt PASS.
- \(F\): số bản ghi có bằng chứng FAIL.
- \(U\): số bản ghi UNKNOWN vì thiếu timestamp, zone hoặc lịch tham chiếu.
- \(A\): số bản ghi NOT_APPLICABLE.

Có thể tính:

\[
\operatorname{PassAmongEvaluated}=\frac{P}{P+F},
\qquad
\operatorname{Evaluability}=\frac{P+F}{P+F+U}.
\]

\[
\operatorname{ConservativePass}=\frac{P}{P+F+U}.
\]

Nếu không có mẫu số, trả `NO_DATA` hoặc `NOT_APPLICABLE` theo hợp đồng, không tự gọi 100% PASS.

### Ví dụ 1.000 sự kiện nguồn

Giả sử manifest nguồn đã chốt có **1.000 event ID kỳ vọng**. Tại cutoff đích nhận **990 ID phân biệt**, trong đó:

- **960** timestamp PASS các quy tắc validity bắt buộc.
- **18** timestamp FAIL (ngày không tồn tại hoặc zone/offset sai).
- **12** timestamp UNKNOWN (thiếu một thành phần bắt buộc).
- **10** event ID chưa đến đích.

Các phép đo khác nhau:

| Metric | Phép tính | Kết quả |
|---|---:|---:|
| Coverage nguồn–đích | 990 / 1.000 | **99,0%** |
| PASS trong những bản ghi đã phân xử | 960 / (960 + 18) | **98,16%** |
| Khả năng đánh giá trong bản ghi đã nhận | 978 / 990 | **98,79%** |
| PASS bảo thủ trong bản ghi đã nhận | 960 / 990 | **96,97%** |
| PASS so với ID nguồn kỳ vọng | 960 / 1.000 | **96,0%** |

Hai dòng cuối trả lời **hai câu hỏi khác nhau**. Dòng cuối là một phép đo tổ hợp “có mặt và hợp lệ tại cutoff”, không phải tỷ lệ validity thuần túy của phần đã nhận. Mọi dashboard phải cho biết mẫu số là gì để không che mất 10 bản ghi chưa tới hoặc 12 bản ghi chưa thể xác minh.

### 11.1. Khi nào cần chặn dữ liệu?

- **Hard gate:** không công bố dữ liệu thanh toán có timestamp không thể xác định kỳ hạch toán, nếu có nguy cơ ghi nhận sai kỳ hoặc đối soát sai.
- **Quarantine:** giữ raw và metadata, không cho bản ghi lỗi làm hỏng bảng đã chuẩn hóa.
- **Defer:** nếu thiếu lịch tham chiếu hoặc timestamp dự kiến sẽ đến trong thời hạn cho phép.
- **Alert:** khi tỷ lệ lỗi ngày giờ tăng đột biến theo nguồn, zone hoặc thời điểm chuyển DST.
- **Correct and replay:** chỉ sửa theo bằng chứng nguồn, ghi phiên bản và nạp lại có tính idempotent.

Khi cách ly bản ghi không hợp lệ, **coverage tầng phục vụ** có thể giảm dù **validity trên phần được xuất bản** tăng. Phải đo đồng thời completeness và timeliness để tránh tỷ lệ đẹp giả.

### 11.2. Theo dõi drift và bất thường

Gợi ý dashboard theo **source × zone × ngày/cửa sổ**:

| Chỉ số | Mục đích |
|---|---|
| Số timestamp NULL/rỗng | Phát hiện lỗi completeness |
| Tỷ lệ parse strict đạt | Theo dõi thay đổi định dạng |
| Số `INVALID_CALENDAR_DATE` | Phát hiện lỗi lịch, năm nhuận |
| Số DST gap/overlap | Kiểm tra xử lý zone và offset |
| Số offset-zone mismatch | Phát hiện mapping sai zone |
| Tỷ lệ business calendar PASS/UNKNOWN | Giám sát lịch tham chiếu |
| Tỷ lệ business_date khớp event time | Kiểm tra tính nhất quán kỳ |
| Độ trễ p50/p95/p99 và số clock-order lỗi | Phát hiện sự cố timeliness/đồng hồ |
| Số bản ghi bị cách ly chưa xử lý | Theo dõi tác động và thời gian tồn đọng |

Trường `event_at` hoàn toàn có thể bị **sai thực tế** dù qua tất cả quy tắc validity. Độ chính xác cần đối chứng với thiết bị nguồn, log giao dịch có thẩm quyền hoặc các mốc nghiệp vụ độc lập; sự tồn tại của một timestamp không phải bằng chứng nó phản ánh đúng lúc sự kiện xảy ra.

## 12. Bài tập thực hành

### Tình huống A: phân loại ngày giờ

Giả sử hợp đồng yêu cầu ISO 8601 có **offset**, IANA zone được khai báo riêng, ngày hợp lệ theo Gregorian và offset phải khớp zone.

| ID | Timestamp | Zone |
|---|---|---|
| T1 | `2024-02-29T08:00:00+07:00` | Asia/Ho_Chi_Minh |
| T2 | `2026-02-29T08:00:00+07:00` | Asia/Ho_Chi_Minh |
| T3 | `2026-03-08T02:30:00-05:00` | America/New_York |
| T4 | `2026-11-01T01:30:00-04:00` | America/New_York |
| T5 | `2026-11-01T01:30:00-05:00` | America/New_York |
| T6 | `2026-12-09T08:00:00+08:00` | Asia/Ho_Chi_Minh |
| T7 | NULL | Asia/Ho_Chi_Minh |
| T8 | `2026/12/09 08:00:00` | Asia/Ho_Chi_Minh |

**Yêu cầu:**

1. Phân loại PASS/FAIL/UNKNOWN cho mỗi hàng và nêu mã lý do.
2. T4 và T5 có cùng local time, nhưng có phải cùng instant không?
3. Nếu dữ liệu chỉ ghi `2026-11-01 01:30:00 America/New_York` mà không có offset, có xác định được instant duy nhất không?
4. Nếu T6 có cú pháp đúng và giờ nằm trong 00–23, vì sao vẫn có thể FAIL?
5. T7 bị tính là FAIL ở chiều nào và UNKNOWN ở chiều nào?

**Lời giải:**

| ID | Phân loại | Giải thích |
|---|---|---|
| T1 | **PASS** | 2024 là năm nhuận; +07:00 phù hợp |
| T2 | **FAIL** | 29/02/2026 không tồn tại |
| T3 | **FAIL** | DST gap tại New York; local 02:30 không tồn tại |
| T4 | **PASS**, overlap đã phân giải | 01:30 `-04:00` là lần xuất hiện thứ nhất |
| T5 | **PASS**, overlap đã phân giải | 01:30 `-05:00` là lần xuất hiện thứ hai |
| T6 | **FAIL** | Offset `+08:00` không khớp `Asia/Ho_Chi_Minh` |
| T7 | **UNKNOWN** ở validity; **FAIL** ở completeness nếu thời gian bắt buộc | Thiếu timestamp |
| T8 | **FAIL_FORMAT** | Không theo ISO 8601 có offset của hợp đồng |

T4 và T5 **khác nhau một giờ trên dòng thời gian**. Nếu thiếu offset ở local time lặp, kết luận **UNKNOWN_AMBIGUOUS** hoặc cần chính sách phân giải được duyệt; không tự coi chúng là một thời điểm.

### Tình huống B: tính tỷ lệ và đánh giá tác động

Dữ liệu cho 1.000 sự kiện kỳ vọng có 990 ID tại đích. Trong phần đã nhận, 960 PASS, 18 FAIL, 12 UNKNOWN.

1. Coverage tại cutoff là bao nhiêu?
2. Validity pass rate trên các bản ghi đã đánh giá được?
3. Tỷ lệ UNKNOWN trong các bản ghi đã nhận?
4. Nếu chỉ báo `960 / (960+18)`, điều gì bị che?
5. Đề xuất một cảnh báo nguồn–múi giờ và một hành động với bản ghi không hợp lệ thuộc giao dịch thanh toán trọng yếu.

**Đáp án:**

1. `990/1.000 = 99%`.
2. `960/978 ≈ 98,16%`.
3. `12/990 ≈ 1,21%`.
4. Có **12 bản ghi chưa đủ bằng chứng** và **10 ID chưa tới đích**. Phải báo song song coverage và evaluability.
5. Cảnh báo tăng `OFFSET_ZONE_MISMATCH` ở một nguồn trong 15 phút; cách ly/gắn cờ, đối soát theo dữ liệu nguồn chuẩn rồi nạp lại có truy vết trước khi quyết toán.

### Tình huống C: ngày nghiệp vụ và ngày nghỉ

Một đơn được tạo ở TP.HCM lúc `2026-12-09T00:15:00+07:00`. Hệ thống lưu timestamp theo UTC và nhận dạng ngày bằng `event_at::date` trong session có timezone UTC.

**Câu hỏi:** ngày lấy từ `event_at::date` có luôn bằng ngày nghiệp vụ TP.HCM không? Nếu đơn thuộc lịch chỉ làm việc vào ngày đã duyệt, có thể kết luận hợp lệ chỉ bằng `EXTRACT(DOW FROM event_at)` không?

**Đáp án:** Không. Khi quy đổi sang UTC, thời điểm là `2026-12-08T17:15:00Z`, nên ngày UTC là **08/12**, trong khi ngày địa phương TP.HCM là **09/12**. Cần tính theo zone nghiệp vụ hoặc cutoff đã được xác định. Ngoài ra, chỉ dùng thứ trong tuần không đủ vì lịch có **ngày nghỉ, ngoại lệ, chi nhánh, phiên bản và thời hạn hiệu lực**.

## 13. Checklist kiểm soát ngày giờ trong pipeline

- [ ] Có hợp đồng rõ **kiểu, định dạng, độ phân giải, phạm vi năm và tính bắt buộc**.
- [ ] Giữ **raw timestamp, zone ID, offset, instant đã chuẩn hóa và trạng thái kiểm tra**.
- [ ] Dùng parser **STRICT**, không chỉ regex và không tự chuẩn hóa ngày không tồn tại.
- [ ] Kiểm tra **năm nhuận, tháng/ngày thực, giờ/phút/giây, epoch unit** và placeholder.
- [ ] Đối chiếu **offset với IANA zone** tại đúng thời điểm, kiểm tra DST gap/overlap.
- [ ] Không suy timezone từ **session database, máy chủ hay địa chỉ IP** khi hợp đồng đã quy định zone.
- [ ] Có quy tắc riêng cho **business date, giờ mở cửa, ngày nghỉ, lịch hiệu lực và phiên bản lịch**.
- [ ] Phân biệt **event time, ingest time, publish time** và không gọi timeliness là validity.
- [ ] Kiểm tra **completeness** cho timestamp NULL, và **accuracy** bằng nguồn đối chứng độc lập khi cần.
- [ ] Khi timestamp hoặc lịch tham chiếu thiếu, trả trạng thái **UNKNOWN** có lý do và deadline.
- [ ] Có tỷ lệ PASS, FAIL, UNKNOWN, coverage nguồn–đích, và số bản ghi bị cách ly.
- [ ] Phân tích lỗi theo **nguồn × múi giờ × cửa sổ thời gian**, nhất là ngày đổi DST.
- [ ] Có chính sách sửa/nạp bù **idempotent**, version, audit trail và xác minh downstream.
- [ ] Khi cập nhật tzdb hoặc lịch nghỉ, xem lại ảnh hưởng tới **lịch hẹn tương lai và báo cáo lịch sử**.

## Ghi nhớ

- **Đúng cú pháp không đồng nghĩa đúng lịch; đúng lịch không đồng nghĩa hợp lệ ở một múi giờ hoặc theo lịch nghiệp vụ.**
- UTC offset chỉ biểu diễn độ lệch tại một thời điểm, còn **IANA time zone** chứa quy tắc biến đổi offset; DST có thể tạo **giờ không tồn tại hoặc giờ lặp**.
- `TIMESTAMPTZ` lưu instant chứ không lưu IANA zone gốc. Cần lưu zone/offset và metadata khi phải giải thích hoặc tái lập cách hiểu thời gian.
- Khi đánh giá bằng SQL/Java, hãy **parse nghiêm ngặt, kiểm tra ngày thực, zone và lịch nghiệp vụ**, phân loại PASS/FAIL/UNKNOWN có mã nguyên nhân và công bố mẫu số rõ ràng.
- Tính hợp lệ của ngày giờ chỉ là **một chiều chất lượng**: phải đo song song completeness, accuracy, consistency, uniqueness và timeliness để tránh bản ghi hợp lệ về kỹ thuật nhưng không đáng tin cho nghiệp vụ.
