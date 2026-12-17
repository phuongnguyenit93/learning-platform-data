# Quản lý múi giờ thiết bị với thời gian lưu trên máy chủ

Một kỹ thuật viên ở Thành phố Hồ Chí Minh lưu biên bản lúc 08:30. Đồng nghiệp đang công tác tại Paris đọc chính biên bản đó và thấy 03:30. Một người ở New York thấy 21:30 của ngày hôm trước. Cả ba giao diện đều có thể **đúng**, bởi chúng biểu diễn **cùng một thời điểm tuyệt đối (instant)** trong ba múi giờ khác nhau. Lỗi xuất hiện khi ứng dụng lấy “08:30” không có múi giờ làm thời điểm trên máy chủ, dùng offset `+07:00` như một định danh vùng thời gian, hoặc tính “ngày mai” bằng cách cộng cứng 86.400 giây qua ngày đổi giờ mùa hè.

Bài thuộc chương **Quốc tế hóa** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android và iOS; sử dụng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá lựa chọn đa nền tảng. Đề bài trực tiếp là **“Quản lý múi giờ thiết bị với thời gian lưu trên máy chủ”**. Bài sử dụng Kotlin/`java.time` và Swift/`Foundation`, mô hình API/backend và tình huống đồng bộ ghi chú ngoại tuyến để làm rõ sự phân biệt giữa **thời điểm lưu trữ**, **thời gian lịch địa phương** và **cách trình bày theo thiết bị**.

> **Quy tắc trọng tâm:** với một sự kiện đã thực sự xảy ra, lưu **instant UTC đáng tin** trên máy chủ; khi hiển thị, chuyển instant sang **time zone có chủ đích** của người xem. Với một lịch hẹn mang ý nghĩa “09:00 mỗi sáng ở Paris”, lưu **ngày/giờ lịch + IANA zone ID + chính sách DST**, không chỉ một instant, không chỉ offset, cũng không lấy múi giờ điện thoại hiện tại làm sự thật cố định.

Toàn bộ mã ứng dụng, tên miền, tài khoản, lịch, thời điểm, ngưỡng và các ca kiểm thử ở đây là **dữ liệu học tập tổng hợp (synthetic)**. Chưa có build Android/iOS, hệ thống backend, thiết bị hay user data thực tế nào được thao tác. Quy tắc thời gian theo IANA TZDB có thể được cập nhật khi chính phủ đổi quy định; các mốc DST của bài được chọn từ quy tắc đã biết để minh họa và phải được kiểm lại bằng TZDB/toolchain của môi trường triển khai.

## 1. Mục tiêu học tập và kết quả đầu ra

Sau bài này, người học có thể:

1. Phân biệt **instant**, **local date**, **local time**, **local date-time**, **UTC offset**, **IANA time zone** và **locale**.
2. Giải thích vì sao `2026-03-29T01:30:00Z` là một thời điểm duy nhất nhưng có nhiều cách hiển thị tùy vùng.
3. Định nghĩa API contract lưu timestamp trên server bằng ISO 8601/RFC 3339 UTC hoặc số epoch có **đơn vị được chỉ rõ**, không dùng chuỗi thời gian mơ hồ.
4. Dùng Android `java.time.Instant`, `ZoneId`, `ZonedDateTime`, `LocalDate`, `LocalDateTime`, `Clock` để parse, format, phân nhóm ngày và kiểm DST.
5. Dùng iOS `Foundation.Date`, `TimeZone`, `Calendar`, `DateFormatter`/`ISO8601DateFormatter` theo đúng ngữ nghĩa, không đánh đồng `Date` và một chuỗi giờ địa phương.
6. Tách thời điểm máy chủ ghi nhận/commit khỏi thời gian do thiết bị tự báo và khỏi đồng hồ monotonic đo latency.
7. Xử lý **giờ không tồn tại** khi DST spring-forward và **giờ lặp lại** khi DST fall-back, bằng chính sách người dùng/sản phẩm có thể kiểm thử.
8. Xác định khoảng UTC cho một ngày lịch tại một time zone mà **không giả mọi ngày dài 24 giờ**.
9. Quản lý đổi múi giờ thiết bị, đi du lịch, tự đổi giờ, thay locale, restore/reinstall và tài khoản khác múi giờ.
10. Thiết kế tác vụ nhắc lịch/tác vụ nền theo ý định **fixed instant** hay **recurring wall clock**, không hứa OS chạy chính xác thời điểm đã tính.
11. Lưu và đồng bộ lịch hẹn ngoại tuyến có đủ nguồn gốc, quản lý timestamp chưa được server xác nhận, drift và xung đột đúng tài khoản.
12. Viết test deterministic cho chuyển đổi UTC, giới hạn ngày, DST, clocks và notification rescheduling trên cả Android/iOS.

## 2. Tình huống xuyên suốt: “Nhật ký hiện trường”

Ứng dụng **Nhật ký hiện trường** giúp kỹ thuật viên kiểm tra máy móc, ghi chú, chụp ảnh, lưu nháp khi không có mạng rồi đồng bộ. Mỗi bản ghi có thời điểm máy chủ xác nhận, có thể có thời điểm thiết bị tạo nội dung, cùng những buổi kiểm tra được **lên lịch theo giờ địa phương của một địa điểm**. Người sử dụng có thể làm việc ở Việt Nam, sang Pháp hoặc Mỹ, đổi múi giờ điện thoại hoặc đăng nhập một tài khoản khác.

### 2.1. Fixture có định danh rõ

| Thuộc tính | Giá trị tổng hợp |
|---|---|
| Fixture ID | `TZ-318` |
| Account owner | `ACCOUNT-A`; `ACCOUNT-B` dùng ở nhánh kiểm tách biệt |
| Ghi chú | `NOTE-318` — “Kiểm tra bơm cấp nước số 2” |
| Operation offline | `OP-318` — idempotent sync operation |
| Server commit instant | **`2026-03-29T01:30:00Z`** |
| Đồng hồ authoritative | UTC clock phía server/database trong fixture |
| Device zone Việt Nam | `Asia/Ho_Chi_Minh` |
| Device zone Pháp | `Europe/Paris` |
| Device zone New York | `America/New_York` |
| Server resource | `https://api.example.test/v1/notes/NOTE-318` — địa chỉ minh họa, không phải API thật |
| Nguồn timestamp | `committedAtUtc` từ server receipt, khác `deviceCreatedAt` của offline draft |

**Không áp một `deviceCreatedAt` chưa xác minh lên `committedAtUtc`.** Nếu user tạo nháp trong lúc offline và sau đó máy chủ nhận dữ liệu, hai instant hợp lệ có thể khác nhau hàng giờ hoặc nhiều ngày. Với nháp chưa đồng bộ, giao diện phải trung thực về mức độ tin cậy thời điểm.

### 2.2. Một instant, ba màn hình

Với `2026-03-29T01:30:00Z`:

| IANA zone của người xem | Offset áp dụng tại instant | Hiển thị lịch địa phương |
|---|---|---|
| `Asia/Ho_Chi_Minh` | `+07:00` | **29/03/2026, 08:30** |
| `Europe/Paris` | `+02:00` (CEST, sau chuyển DST) | **29/03/2026, 03:30** |
| `America/New_York` | `-04:00` (EDT) | **28/03/2026, 21:30** |
| `UTC` | `+00:00` | **29/03/2026, 01:30** |

Người xem ở New York thấy **ngày 28**, không phải ngày 29. Nếu UI chỉ hiển thị `03/29 01:30` không có múi giờ/locale, họ có thể hiểu sai đây là thời gian công trường. **Ba màn hình không có ba bản ghi khác nhau**; server giữ một `instant`, client chuyển sang zone thích hợp khi format.

### 2.3. Câu hỏi nghiệp vụ phải trả lời trước khi lập trình

| Người dùng muốn biết | Loại thời gian cần | Ví dụ |
|---|---|---|
| “Ghi chú này được server xác nhận lúc nào?” | **Server authoritative instant** | `2026-03-29T01:30:00Z` |
| “Tôi thấy bản ghi lúc mấy giờ trên máy?” | Instant → display zone của người xem | `08:30 GMT+7` |
| “Tôi đã tạo nháp offline lúc nào?” | Device-reported instant, **provisional** | Có thể sai vì clock device |
| “Nhắc tôi 09:00 sáng hằng ngày ở Paris” | Local time + IANA zone + recurrence/DST policy | `09:00 Europe/Paris` |
| “Ngày 29/03 tại Paris có bao nhiêu ghi chú?” | Local-date boundaries → UTC range | Ngày DST có 23 giờ |
| “Trong 60 phút vừa qua đã có sync nào?” | Instant interval hoặc monotonic elapsed | Không dựa chuỗi HH:mm |
| “Buổi kiểm tra ngày 25/10 lúc 02:30 ở Paris” | Local date-time ambiguous, phải chọn offset | Hai instant khác nhau |

Chọn **loại dữ liệu trước**, rồi mới chọn API. Nếu trộn những câu hỏi này thành một chuỗi `created_at` không có kiểu rõ, không SDK nào tự giải được ý định.

## 3. Sáu khái niệm thời gian bắt buộc phân biệt

### 3.1. Instant — thời điểm tuyệt đối

`Instant` là một điểm trên timeline; biểu diễn tiêu biểu bằng timestamp UTC (ví dụ `2026-03-29T01:30:00Z`) hoặc một số epoch seconds/milliseconds có đơn vị rõ ràng. Instant **không có múi giờ trình bày cố định**. Một event server commit, payment processed hay audit log thường là instant.

UTC là thang thời gian chung để trao đổi timestamps; lưu instant dưới dạng ISO UTC/epoch không có nghĩa mọi người dùng phải **nhìn thấy UTC**. Client sẽ format trong zone phù hợp theo ngữ nghĩa.

### 3.2. Local date — ngày lịch không kèm thời điểm

`2026-03-29` là một ngày lịch. Sinh nhật hoặc “ngày đến hạn” có thể chỉ cần `LocalDate`/calendar date; gắn thêm `00:00Z` sẽ khiến hiển thị sang vùng UTC âm thành ngày hôm trước. Không thêm offset/instant nếu bài toán không cần một thời điểm tuyệt đối.

### 3.3. Local time — giờ trên đồng hồ tường

`09:00` mô tả giờ trong ngày nhưng chưa nói **ngày nào/ở đâu**. Với nhắc lịch “09:00 mỗi sáng”, giữ local time và recurrence rule; không thể thay bằng một epoch millis duy nhất mà vẫn giữ giờ sau khi DST đổi.

### 3.4. Local date-time — chưa đủ để là một instant

`2026-03-29 02:30` tại Paris là một local date-time, nhưng **không tồn tại** trong quy tắc DST ngày đó. `2026-10-25 02:30` tại Paris lại xuất hiện **hai lần**. Chỉ chuỗi ngày+giờ chưa đủ ánh xạ thành instant ở các zone có DST.

### 3.5. UTC offset — độ lệch tại một thời điểm

`+07:00` hoặc `-04:00` là offset tính từ UTC; **không phải tên vùng**. `Europe/Paris` có thể là `+01:00` mùa đông và `+02:00` mùa hè. Nếu lưu “Paris = +01:00” rồi nhắc 09:00 suốt năm, mùa hè sẽ lệch một giờ. Offsets hữu ích để serialize một occurrence **đã được chọn**, nhưng không thay thế zone rules cho lịch tương lai.

### 3.6. IANA time zone và locale — hai vấn đề khác

`Asia/Ho_Chi_Minh`, `Europe/Paris`, `America/New_York` là định danh múi giờ IANA, chứa lịch sử/quy tắc offset theo thời điểm trong TZDB. `vi-VN` hoặc `fr-FR` là **locale**, tác động cách biểu diễn ngày/tháng, tên tháng, chữ số, ngôn ngữ và quy ước 12h/24h. Một người có thể dùng locale tiếng Việt trong múi giờ Paris; **locale không xác định time zone**.

| Dữ liệu | Ví dụ | Quyết định điều gì? |
|---|---|---|
| Instant UTC | `2026-03-29T01:30:00Z` | **Khi nào** sự kiện xảy ra |
| LocalDate | `2026-03-29` | **Ngày lịch** |
| LocalTime | `09:00` | **Giờ lịch** |
| LocalDateTime | `2026-10-25T02:30` | Ngày+giờ chưa giải ambiguity |
| UTC offset | `+02:00` | Chênh UTC tại occurrence |
| IANA ZoneId | `Europe/Paris` | Quy tắc thời gian theo vùng |
| Locale | `vi-VN` | Cách trình bày theo ngôn ngữ/văn hóa |

## 4. Chính sách sản phẩm: chọn vùng hiển thị có chủ đích

### 4.1. Không luôn lấy múi giờ thiết bị

Một ứng dụng công trường có thể cho người dùng chọn:

1. **Theo múi giờ thiết bị:** hữu ích khi muốn thấy “thời gian địa phương nơi tôi đang đứng”; khi đi nước khác, hiển thị có thể đổi.
2. **Theo múi giờ tài khoản:** mỗi tài khoản có `preferredZoneId`, đồng nhất qua nhiều máy, không được lẫn account A/B.
3. **Theo múi giờ địa điểm công việc:** kiểm tra ở Paris cần hiển thị giờ Paris ngay khi kỹ thuật viên đang ở Việt Nam.
4. **Luôn UTC** cho màn hình audit/kỹ thuật khi thực sự cần, có nhãn rõ.

Lưu **policy** thay vì chốt zone device ở lần cài đầu. Một cấu hình `DEVICE_AUTO` khác `ACCOUNT_FIXED(Asia/Ho_Chi_Minh)` hoặc `SITE_FIXED(Europe/Paris)`.

### 4.2. Ưu tiên diễn giải tại một màn hình

| Màn hình | Chính sách ví dụ | Tránh lỗi |
|---|---|---|
| Danh sách note “đã đồng bộ lúc…” | Zone của người xem | Không cho rằng timestamp là local server |
| Lịch kiểm tra công trường Paris | Site zone = Europe/Paris | Không đổi thành giờ máy khi đi công tác |
| Ghi chú có ngày/giờ do kỹ thuật viên khai báo | Lưu zone/source đã lựa chọn | Không gán zone khác khi mở lại |
| Audit/incident logs | UTC instant, có thể thêm display zone | Không đặt nhãn “UTC” cho local string |
| Nhắc 09:00 hằng ngày | Scheduled zone + wall-time rule | Không lặp bằng 86.400 giây |
| Dashboard “ngày 29/03 ở Paris” | Bounds tính theo Paris local day | Không dùng 00:00Z→00:00Z |

### 4.3. Cách lưu lựa chọn zone

Một cấu hình hợp lệ có thể là:

```json
{
  "timeDisplayPolicy": "SITE_FIXED",
  "siteTimeZoneId": "Europe/Paris",
  "timeFormatPolicy": "FOLLOW_DEVICE_LOCALE",
  "showZoneLabel": true
}
```

Đây là schema tự thiết kế cho bài học, **không phải cấu hình chuẩn của Apple/Android**. Validate `siteTimeZoneId` bằng danh sách TZDB khi đọc; không parse “Paris time” hoặc một chữ viết tắt mơ hồ như `CST` làm ID.

### 4.4. Người dùng đổi múi giờ khi app đang mở

Nếu chọn `DEVICE_AUTO`, thay đổi time zone cần làm mới:

- Time formatters/time zone đang cache.
- “Today”, “Yesterday”, ngày chia nhóm và filters.
- Các lịch nhắc theo device zone khi policy yêu cầu.
- Các khoảng ngày truyền lên backend (nếu filter theo local day).
- Màn hình đang hiển thị cùng một instant (chuỗi giờ có thể đổi).

**Không ghi lại server instants chỉ vì máy đổi zone**. Nếu người dùng đã chọn `SITE_FIXED`, đổi zone máy không được âm thầm thay lịch công trường. Sự kiện OS/timezone change có giới hạn lifecycle; app cần revalidate khi foreground trở lại, không chỉ mong một broadcast bất kỳ luôn đến.

### 4.5. Locale không phải bằng chứng múi giờ

Người dùng tại New York có thể để điện thoại ngôn ngữ tiếng Việt. Lúc đó chuỗi UI có thể là `28/03/2026, 21:30` trong `America/New_York`. Nếu app dựa `Locale("vi", "VN")` để cộng `+07:00`, kết quả sai. **Luôn truyền zone và locale như hai cấu hình riêng** vào formatter.

## 5. API client–server: bản hợp đồng thời gian không được mơ hồ

### 5.1. Phân loại các trường nên có

| Trường | Loại | Ai có thẩm quyền? |
|---|---|---|
| `committedAtUtc` | Instant UTC | Máy chủ khi transaction commit thành công |
| `serverReceivedAtUtc` | Instant UTC | Server lúc nhận request; chưa chắc commit |
| `deviceReportedCreatedAtUtc` | Instant theo clock client, **provisional** | Client chỉ báo thời gian thiết bị tự biết |
| `localInspectionDate` | LocalDate | Người dùng/chính sách site chọn |
| `inspectionLocalDateTime` | LocalDateTime | Ngày+giờ tường khi chọn lịch |
| `inspectionTimeZoneId` | IANA zone ID | Business site/user schedule owner |
| `inspectionDisambiguation` | Chính sách khi local hour ambiguous | User/sản phẩm |
| `syncState` | Pending/acknowledged/conflict | Client sau đối chiếu server receipt |
| `operationId` | Opaque idempotency key | Client tạo, server validate theo account |

Không dùng một field `timestamp` duy nhất cho cả lịch nhắc và thời điểm server xác nhận. Nếu API cũ đã như vậy, phải có quy tắc migration/contract-versioning, không tự diễn giải mỗi nơi một cách.

### 5.2. Mẫu response UTC

```json
{
  "schemaVersion": "notes-v2-demo",
  "noteId": "NOTE-318",
  "operationId": "OP-318",
  "ownerScope": "ACCOUNT-A",
  "syncState": "ACKNOWLEDGED",
  "revision": 91,
  "committedAtUtc": "2026-03-29T01:30:00Z",
  "serverReceivedAtUtc": "2026-03-29T01:29:59.750Z",
  "scheduledInspection": {
    "localDateTime": "2026-03-30T09:00:00",
    "timeZoneId": "Europe/Paris",
    "disambiguation": "NOT_NEEDED",
    "resolvedInstantUtc": "2026-03-30T07:00:00Z"
  }
}
```

Ngày 30/03/2026 tại Paris là CEST `UTC+02:00`, vì vậy `09:00 Europe/Paris` tương ứng `07:00Z`. Đây là **JSON fixture**, không phải server thật hoặc thư viện API đã chạy. Trong API thực cần validate revision/owner, schema và quyền, cũng như xác định `serverReceivedAtUtc` chỉ phục vụ telemetry/audit khi cần.

### 5.3. Chuẩn hóa timestamp UTC dạng chữ

Ưu tiên timestamp rõ chuẩn, chẳng hạn:

```text
2026-03-29T01:30:00Z
2026-03-29T01:30:00.250Z
2026-03-29T01:30:00+00:00
```

Các biểu diễn trên là cùng timeline instant nếu fractional part phù hợp. **Không parse** các chuỗi:

```text
03/29/26 01:30
29-03-2026 01:30
2026-03-29 01:30
2026-03-29T01:30:00
```

thành server UTC bằng cách mặc định locale/zone của máy. Chuỗi cuối **không có offset**, nên nó là local date-time chưa được định nghĩa vùng; một server API tuyên bố “UTC” nhưng quên ký tự Z/offset vẫn là contract thiếu rõ ràng. Nếu phải tương thích một API legacy, sửa ở lớp adapter với explicit server-zone config và giám sát, không truyền chuỗi mơ hồ sâu vào app.

### 5.4. Epoch seconds, milliseconds, microseconds

Một instant có thể gửi bằng epoch number:

```json
{
  "committedAtEpochSeconds": 1774747800,
  "committedAtEpochMilliseconds": 1774747800000,
  "timeUnit": "explicit-demonstration"
}
```

**Kiểm phép tính:** `2026-03-29T01:30:00Z` cần đúng epoch seconds, và giá trị này phải được xác minh trước khi code production copy. Nhiều SDK sử dụng milliseconds, một số hệ thống seconds/microseconds/nanoseconds; nếu nhầm seconds→milliseconds sẽ ra năm 1970 hoặc một năm tương lai phi lý. Dùng tên trường có unit và unit tests cho date fixture, không nhận `timestamp: 1774747800` không đơn vị.

Với một số runtime JavaScript, epoch nanoseconds vượt độ chính xác an toàn của IEEE-754 number; nếu cần nanosecond precision, cân nhắc integer/string contract phù hợp. Không tự tăng precision của server nếu nguồn chỉ ghi đến giây.

### 5.5. Client không có quyền quyết định server commit time

Khi offline, client có thể gửi:

```json
{
  "operationId": "OP-318",
  "noteId": "NOTE-318",
  "deviceReportedCreatedAtUtc": "2026-03-29T01:20:00Z",
  "deviceTimeZoneIdAtCreation": "Asia/Ho_Chi_Minh",
  "changes": {
    "inspectionStatus": "CHECKED"
  }
}
```

Server phải **xác thực account/operation/idempotency/revision** và dùng clock đáng tin để gán `committedAtUtc` khi chốt; không lấy `deviceReportedCreatedAtUtc` làm bằng chứng an ninh, thứ tự giao dịch, expiry token hoặc quyền truy cập. Thông tin thiết bị có thể hữu ích cho UX (“đã tạo nháp trên máy lúc…”), nhưng **phải gắn nhãn provisional** nếu đồng hồ chưa được kiểm và không mang ý nghĩa server commit.

### 5.6. HTTP 202 khác server commit

Một response `202 Accepted` có thể chỉ nói yêu cầu đã được đưa vào queue, không bảo đảm note đã được commit. Lúc này:

- `acceptedAtUtc` có thể là server-side instant.
- `committedAtUtc` vẫn **null/chưa có**.
- `syncState` chưa phải `ACKNOWLEDGED` nếu API contract đòi final receipt.
- Client cần poll/subscribe/reconcile bằng `operationId` theo idempotent contract.
- UI không được đổi “đã đồng bộ lúc 08:30” nếu mới nhận 202.

Nếu server đã commit rồi response ACK bị mất, retry phải dùng cùng operation key và đối chiếu receipt; không tạo một note mới chỉ vì timeout. Đồng hồ UTC không tự giải được duplicate/retry bug nếu không có idempotency.

### 5.7. Chỉ parse timestamp ở biên mạng

Kiến trúc khuyến nghị:

```text
HTTP JSON timestamp string
    -> strict timestamp parser (ISO UTC/offset contract)
    -> domain Instant / Date
    -> immutable repository entity + server revision
    -> presentation(zone policy, locale)
    -> localized text on screen
```

Không lưu chuỗi đã format theo `vi-VN` vào local DB như canonical timestamp rồi parse ngược bằng locale khác. Trường domain `committedAt` cần mang ý nghĩa instant ngay từ adapter/repository. Một màn hình có thể cache text để vẽ, nhưng khi zone/locale thay đổi phải reformat từ instant gốc.

### 5.8. Versioning và dữ liệu legacy

Nếu API V1 từng gửi `"2026-03-29 01:30"` theo time zone mặc định của server không được document, migration phải:

1. Xác định server zone trong từng khoảng lịch sử (có thể đổi theo deployment).
2. Tìm evidence offset/zone từ server logs, data provenance hoặc user-entered site.
3. Phân loại rows xác định, ambiguous và không thể khôi phục.
4. Không âm thầm áp timezone máy khách để đoán instant quá khứ.
5. Chuyển dần sang schema có `committedAtUtc` và `timeZoneId` nếu là lịch.
6. Gắn cờ dữ liệu không chắc chắn, có đường sửa/đối soát dưới quyền phù hợp.
7. Test app builds cũ/mới trong giai đoạn cùng tồn tại; không phá offline outbox.

Một giá trị ambiguous cần giữ uncertainty thay vì viết đè bằng một timestamp “có vẻ đúng” để làm sạch bảng.

## 6. Backend và cơ sở dữ liệu: lưu thời điểm, không lưu giao diện

### 6.1. SQL database nên giữ kiểu thời gian thích hợp

Với PostgreSQL, `TIMESTAMPTZ` biểu diễn một instant (PostgreSQL chuẩn hóa thời điểm; cách **hiển thị** phụ thuộc session time zone), còn `TIMESTAMP WITHOUT TIME ZONE` chứa local date-time không ràng buộc vùng. `DATE` là ngày lịch. Không hiểu tên `TIMESTAMPTZ` là “tự lưu mã `Europe/Paris` cho mỗi hàng”: nó **không** thay thế cột `time_zone_id` cho lịch site/recurrence.

```sql
-- Illustrative PostgreSQL schema; no database is executed.
CREATE TABLE notes (
    note_id TEXT PRIMARY KEY,
    owner_scope TEXT NOT NULL,
    revision BIGINT NOT NULL,
    server_committed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE site_inspections (
    inspection_id TEXT PRIMARY KEY,
    site_time_zone_id TEXT NOT NULL,
    local_date DATE NOT NULL,
    local_time TIME WITHOUT TIME ZONE NOT NULL,
    dst_resolution_policy TEXT NOT NULL,
    next_occurrence_utc TIMESTAMPTZ
);
```

Trường `dst_resolution_policy` và `site_time_zone_id` cần validate ở domain/server; SQL CHECK một mình không đủ biết TZDB validity. `next_occurrence_utc` là một **occurrence đã tính**, có thể cần tính lại khi rule change; lịch recurrence authoritative vẫn là local date/time/zone/policy.

### 6.2. Server tự gán thời điểm commit

Ví dụ transaction:

```text
BEGIN
  authenticate ACCOUNT-A and validate note ownership
  idempotency key OP-318 is not duplicated or returns previous receipt
  apply revision 91
  set committed_at using authoritative server/database clock policy
COMMIT
return receipt with note/revision/committedAtUtc
```

Thời điểm DB clock lấy trong transaction có thể không đúng nanosecond vật lý của lệnh COMMIT (ví dụ PostgreSQL `now()` có semantics thời điểm bắt đầu transaction). Nếu hợp đồng đòi “thời điểm commit chính xác”, phải thiết kế semantics/DB instrumentation đúng; trong đa số nghiệp vụ cần **server-assigned durable commit/revision ordering** chứ không tuyên bố độ chính xác giả đến microsecond.

### 6.3. Khoảng ngày địa phương nên biến thành UTC ở boundary

Người dùng hỏi: **“Các ghi chú được commit trong ngày 29/03/2026 tại Việt Nam”**. Ngày ở `Asia/Ho_Chi_Minh` là:

```text
Local start: 2026-03-29 00:00 +07
UTC start:   2026-03-28T17:00:00Z
Local end:   2026-03-30 00:00 +07
UTC end:     2026-03-29T17:00:00Z

Filter:
  [2026-03-28T17:00:00Z, 2026-03-29T17:00:00Z)
```

Áp dụng **half-open interval** `[start, end)` để một event đúng 00:00 ngày kế tiếp không bị đếm vào hai ngày:

```sql
SELECT note_id, server_committed_at
FROM notes
WHERE server_committed_at >= '2026-03-28T17:00:00Z'::timestamptz
  AND server_committed_at <  '2026-03-29T17:00:00Z'::timestamptz
  AND owner_scope = 'ACCOUNT-A';
```

Trong production, giá trị `owner_scope` đến từ server authorization context (không chỉ query param do client tùy ý chọn); server verify tenant/account. Có index phù hợp trên owner/time khi cần, và không format date trong điều kiện WHERE theo từng row nếu có thể chuyển boundary trước để query index-friendly.

### 6.4. Paris có ngày dài 23 hoặc 25 giờ

Ngày **29/03/2026 tại Europe/Paris** (spring-forward):

```text
Paris 2026-03-29 00:00 CET (UTC+01) = 2026-03-28T23:00:00Z
Paris 2026-03-30 00:00 CEST (UTC+02) = 2026-03-29T22:00:00Z
UTC interval length = 23 hours.
```

Ngày **25/10/2026 tại Europe/Paris** (fall-back):

```text
Paris 2026-10-25 00:00 CEST (UTC+02) = 2026-10-24T22:00:00Z
Paris 2026-10-26 00:00 CET (UTC+01)  = 2026-10-25T23:00:00Z
UTC interval length = 25 hours.
```

**Không tính endUTC = startUTC + 86400 seconds** cho mọi local day. Thay vào đó lấy **LocalDate hôm sau tại cùng ZoneId**, chuyển cả hai boundary sang instants. Với các vùng từng đổi ngày/giờ giữa đêm hoặc bỏ một ngày lịch, cần chính sách lịch/zone-aware và library validation; không mặc định startOfDay luôn là 00:00 hợp lệ ở mọi địa điểm/năm.

### 6.5. Nhóm theo ngày trên server

Khi dashboard nhóm event theo local date tại site:

```sql
-- Example: site-local date using a known IANA zone.
SELECT
    (server_committed_at AT TIME ZONE 'Europe/Paris')::date
        AS paris_calendar_day,
    COUNT(*) AS notes_committed
FROM notes
WHERE owner_scope = 'ACCOUNT-A'
GROUP BY paris_calendar_day
ORDER BY paris_calendar_day;
```

Truy vấn phụ thuộc zone và lịch TZDB mà DB có; khi người dùng đổi site zone hoặc zone rules được cập nhật, grouping quá khứ có thể đổi cách diễn giải. Tùy sản phẩm, có thể lưu thêm **business-local date được xác nhận lúc nhập** để audit, nhưng không thay canonical UTC instant.

### 6.6. UTC timestamp và thứ tự xung đột

Hai operation A/B có cùng `committedAtUtc` đến giây vì backend precision thấp. **Không dùng timestamp so sánh dạng > để quyết định bản cập nhật nào thắng** khi app offline sync; dùng server revision/sequence/causal ordering và conflict policy. Device clock có thể sai nên không dùng `lastWriteWins(deviceClock)` để overwrite dữ liệu của tài khoản khác. Time là metadata, không phải security/consistency mechanism tự đủ.

### 6.7. Đổi TZDB trên server và client

Timezone rules có thể đổi. Nếu mobile và backend dùng TZDB versions khác:

- Cùng `instant` vẫn là cùng thời điểm, nhưng local rendering cho vùng chịu thay đổi rule có thể khác.
- Cùng local scheduled time trong tương lai có thể resolve sang instant khác.
- Backend nên nắm lịch authoritative và communicate resolved occurrence/update khi cần.
- Lưu zone ID và policy để tái tính, không chỉ offset hiện tại.
- QA trên toolchain/OS versions mà app hỗ trợ.
- Các bản lịch nhạy cảm cần thông báo khi chính phủ đổi quy định, tránh silent reschedule ngoài ý định.

Không nhúng hardcoded offset `+01` cho Paris vào database rồi coi đó là dữ liệu vĩnh viễn.

## 7. Android/Kotlin: phân tích và hiển thị một instant

### 7.1. Sử dụng `java.time` cho kiểu domain

Android hiện đại cung cấp các kiểu `java.time` như `Instant`, `ZoneId`, `LocalDate`, `LocalTime`, `ZonedDateTime` và `DateTimeFormatter` ở các API levels được hỗ trợ. Với Android đời cũ, dự án có thể cần **core library desugaring** phù hợp Android Gradle Plugin và Java API usages. Không dùng `java.util.Date`/`SimpleDateFormat` mutable một cách chia sẻ nhiều threads rồi hy vọng không có lỗi parse/locale.

Một hàm đơn giản:

```kotlin
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun formatServerInstantForViewer(
    serverUtc: String,
    zoneId: String,
    locale: Locale
): String {
    val instant = Instant.parse(serverUtc)
    val zone = ZoneId.of(zoneId)
    val localized = instant.atZone(zone)
    val formatter = DateTimeFormatter
        .ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(locale)
        .withZone(zone)
    return formatter.format(localized)
}
```

**Đặc tính:** Hàm parse chuỗi UTC contract thành `Instant`, chọn `ZoneId` hợp lệ, định dạng theo locale nhưng **không sửa giá trị instant**. Output text cụ thể (kiểu hiển thị dấu chấm/phẩy, tên tháng và chuỗi timezone) phụ thuộc locale, Android API và dữ liệu quốc tế hóa; kiểm bằng semantic fields trong tests thay vì hardcode chính tả trên mọi bản OS.

### 7.2. Unit test cho conversion, không kiểm screenshot mù

```kotlin
import java.time.Instant
import java.time.ZoneId
import org.junit.Assert.assertEquals
import org.junit.Test

class InstantConversionTest {
    private val committed = Instant.parse("2026-03-29T01:30:00Z")

    @Test fun vietnamIs0830SameDay() {
        val local = committed.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        assertEquals(2026, local.year)
        assertEquals(3, local.monthValue)
        assertEquals(29, local.dayOfMonth)
        assertEquals(8, local.hour)
        assertEquals(30, local.minute)
    }

    @Test fun parisIs0330AfterSpringForward() {
        val local = committed.atZone(ZoneId.of("Europe/Paris"))
        assertEquals(3, local.hour)
        assertEquals(30, local.minute)
        assertEquals(7200, local.offset.totalSeconds)
    }

    @Test fun newYorkIsPreviousCalendarDay() {
        val local = committed.atZone(ZoneId.of("America/New_York"))
        assertEquals(28, local.dayOfMonth)
        assertEquals(21, local.hour)
        assertEquals(30, local.minute)
    }
}
```

Các test chỉ là **mẫu chưa chạy**. Nếu hệ thống test JVM dùng tzdb khác dự án thật, cần ghi runtime/TZDB metadata. Trên thiết bị, còn phải test formatter/locale, dynamic zone changes và UI state update, không chỉ `Instant.atZone`.

### 7.3. Domain model nên giữ instant, không giữ chuỗi hiển thị

```kotlin
data class NoteSyncReceipt(
    val noteId: String,
    val operationId: String,
    val serverRevision: Long,
    val committedAt: Instant
)

sealed interface ViewerZonePolicy {
    data object DeviceAuto : ViewerZonePolicy
    data class AccountFixed(val zone: ZoneId) : ViewerZonePolicy
    data class SiteFixed(val zone: ZoneId) : ViewerZonePolicy
}

fun resolveViewerZone(policy: ViewerZonePolicy): ZoneId =
    when (policy) {
        ViewerZonePolicy.DeviceAuto -> ZoneId.systemDefault()
        is ViewerZonePolicy.AccountFixed -> policy.zone
        is ViewerZonePolicy.SiteFixed -> policy.zone
    }
```

Model này minh họa Kotlin syntax hiện đại `data object`; với compiler cũ có thể dùng `object`. Khi account switch, phải thay `AccountFixed` của account A bằng đúng B hoặc đóng băng màn hình cho tới khi owner được xác nhận. Không share formatter/view model state từ A sang B gây rò date/time metadata.

### 7.4. Parse với adapter rõ lỗi

Một server trả malformed `"29/03/2026 01:30"` hoặc `"2026-03-29T01:30:00"` không nên bị app âm thầm diễn giải thành local. Ở network adapter:

```kotlin
sealed interface TimestampParseResult {
    data class Success(val instant: Instant) : TimestampParseResult
    data class Invalid(val reason: String) : TimestampParseResult
}

fun parseCommittedAt(value: String): TimestampParseResult =
    try {
        TimestampParseResult.Success(Instant.parse(value))
    } catch (e: java.time.format.DateTimeParseException) {
        TimestampParseResult.Invalid("INVALID_INSTANT_FORMAT")
    }
```

Trong app thật, không cần log `value` raw khi nó có thể chứa dữ liệu không đáng tin/nhạy cảm; log safe reason class, app build, contract version, request correlation ref. Nếu API chấp nhận offset `+02:00`, định nghĩa parser theo RFC3339 contract và normalize về instant thay vì chỉ gọi `Instant.parse` mà không có test coverage tương ứng.

### 7.5. `LocalDate.now()` chỉ đúng theo zone đang dùng

Ví dụ:

```kotlin
import java.time.Clock
import java.time.LocalDate
import java.time.ZoneId

fun todayAtSite(clock: Clock, siteZone: ZoneId): LocalDate {
    return LocalDate.now(clock.withZone(siteZone))
}
```

Tránh dùng `LocalDate.now()` không truyền zone trong business logic tính ngày site Paris vì nó lấy system default. Dùng injectable `Clock` để test deterministic và **lấy instant “now” từ nguồn phù hợp**; trong các thao tác security-sensitive, server xác minh mốc hết hạn chứ không tin clock của client.

### 7.6. Android thời gian hệ thống thay đổi khi app foreground/background

Các intent như `Intent.ACTION_TIMEZONE_CHANGED`, `Intent.ACTION_TIME_CHANGED` hoặc `Intent.ACTION_DATE_CHANGED` có liên quan sự kiện thay đổi zone/clock/date, nhưng **không thể giả mọi broadcast luôn được nhận khi app bị kill/background**. Giải pháp thực tế:

1. Chỉ đăng ký lifecycle-aware receiver phù hợp OS/targetSdk nếu cần.
2. Re-read `ZoneId.systemDefault()` khi Activity/Compose screen trở lại foreground.
3. So với cached zone ID để invalidate localized strings, date groupings và filters.
4. Nếu user chọn `SITE_FIXED`, không thay chính sách theo zone của thiết bị.
5. Test người dùng đổi time zone trong Settings rồi quay lại app.
6. Không xóa các `Instant` đã persist hoặc đổi API receipt vì timezone notification.
7. Re-evaluate **next occurrence** của reminder dùng local wall clock nếu có chính sách đó.

Một màn hình có thể giữ text ở cache; khi phát hiện zone thay đổi, update UI state/recompose/rebind. Giao diện báo `“hôm nay”` cũng phải kiểm lại **local day boundary**, không chỉ time formatter.

### 7.7. Android clock APIs không thay thế nhau

| API/khái niệm | Mục đích | Cảnh báo |
|---|---|---|
| `Instant.now()` / `Clock.systemUTC()` | Nhận wall-clock instant theo hệ thống | Có thể bị user/network time sync thay |
| `System.currentTimeMillis()` | Epoch millis theo wall clock | Không dùng để đo elapsed chính xác khi clock đổi |
| `SystemClock.elapsedRealtime()` | Đo elapsed kể cả deep sleep theo API Android | Monotonic, **không** phải UTC timestamp |
| `SystemClock.elapsedRealtimeNanos()` | Monotonic duration độ phân giải cao | Không so trực tiếp với server epoch |
| `SystemClock.uptimeMillis()` | Monotonic uptime với semantics sleep khác elapsedRealtime | Chọn đúng measurement contract |
| `ZoneId.systemDefault()` | Time zone hiện tại của thiết bị | Có thể thay, không là site zone mặc định |
| `Locale.getDefault()` | Locale hiển thị | Không phải định danh múi giờ |

Đo “save action đến ACK UI” bằng monotonic durations theo cùng tiến trình, không lấy `wallClockEnd-wallClockStart` nếu người dùng vừa thay giờ. Đừng dùng uptime monotonic làm instant server commit. Clock client có thể chậm/nhanh nên deadline bảo mật phải do server quyết định.

### 7.8. API của LocalDateTime có thể tự chọn offset — phải kiểm trước

Một biểu thức như:

```kotlin
val appointmentLocal =
    java.time.LocalDateTime.of(2026, 10, 25, 2, 30)
val paris = java.time.ZoneId.of("Europe/Paris")
val resolved = appointmentLocal.atZone(paris)
```

có thể **tự chọn một offset trong giờ lặp** theo quy tắc thư viện, nhưng người dùng có thể muốn occurrence thứ hai. Không dùng default library policy làm nghiệp vụ không công bố. Với gap, một số thư viện **dịch local time đến thời điểm hợp lệ kế tiếp**; nếu sản phẩm cần báo “giờ này không tồn tại”, phải kiểm `ZoneRules.getValidOffsets` trước.

### 7.9. Kiểm UTC/local round-trip

Với timestamp server:

```kotlin
val source = Instant.parse("2026-03-29T01:30:00Z")
val zone = ZoneId.of("Europe/Paris")
val view = source.atZone(zone)
val roundTrip = view.toInstant()
check(source == roundTrip)
```

Lấy `LocalDateTime` rồi quên offset/zone trước khi roundtrip có thể mất thông tin vào fall-back. Khi serialize occurrence đã được chọn, giữ `Instant` hoặc offset+zone+policy theo contract; không roundtrip từ formatted `"02:30"`.

## 8. iOS/Swift: `Date` là instant, `TimeZone` và `Calendar` quyết định diễn giải

### 8.1. Dùng đúng kiểu Foundation

Trong Foundation, `Date` đại diện một thời điểm tuyệt đối theo reference date nội bộ, **không mang time zone cố định để hiển thị**. `TimeZone` chứa zone identifier/offset rules, `Calendar` tạo các components ngày/tháng/giờ cho zone và calendar system. `DateFormatter`/`ISO8601DateFormatter` dùng parse/format theo cấu hình; chúng không biến `Date` thành “một ngày địa phương có timezone riêng”.

Điều quan trọng:

- `Date()` lấy wall-clock “now” từ thiết bị, không phải server-authoritative timestamp.
- `DateFormatter.timeZone` ảnh hưởng cách hiển thị/parse chuỗi cục bộ.
- `Calendar.timeZone` ảnh hưởng cách lấy components và start-of-day.
- `Locale` ảnh hưởng ngôn ngữ và presentation; có thể dùng locale tiếng Việt với zone Paris.
- `TimeZone(identifier:)` cần validate, không tự lấy abbreviation ambiguous làm IANA ID.

### 8.2. Parse server UTC với ISO8601DateFormatter

```swift
import Foundation

enum ServerTimestampError: Error {
    case invalidFormat
}

func parseServerUtc(_ text: String) throws -> Date {
    let parser = ISO8601DateFormatter()
    parser.timeZone = TimeZone(secondsFromGMT: 0)!
    parser.formatOptions = [.withInternetDateTime]
    if let date = parser.date(from: text) {
        return date
    }

    let fractional = ISO8601DateFormatter()
    fractional.timeZone = TimeZone(secondsFromGMT: 0)!
    fractional.formatOptions = [
        .withInternetDateTime,
        .withFractionalSeconds
    ]
    if let date = fractional.date(from: text) {
        return date
    }
    throw ServerTimestampError.invalidFormat
}
```

Đây là **mẫu Swift chưa chạy**; parser cần tuân một API contract rõ (nếu server chỉ gửi UTC với Z, validate Z hoặc explicit offset theo RFC3339). `ISO8601DateFormatter` options và accept/reject cụ thể phụ thuộc platform/library version; cần test cả fractional/non-fractional, malformed, timezone absent và timezone offsets theo contract. Đừng “nếu lỗi thì Date()” vì sẽ biến một timestamp hỏng thành thời gian hiện tại, che data corruption.

### 8.3. Format theo zone và locale

```swift
import Foundation

func formatInstant(
    _ instant: Date,
    timeZoneId: String,
    localeId: String
) throws -> String {
    guard let zone = TimeZone(identifier: timeZoneId) else {
        throw ServerTimestampError.invalidFormat
    }

    let formatter = DateFormatter()
    formatter.locale = Locale(identifier: localeId)
    formatter.timeZone = zone
    formatter.dateStyle = .medium
    formatter.timeStyle = .short
    return formatter.string(from: instant)
}

let instant = try parseServerUtc("2026-03-29T01:30:00Z")
let vnLabel = try formatInstant(
    instant,
    timeZoneId: "Asia/Ho_Chi_Minh",
    localeId: "vi_VN"
)
let parisLabel = try formatInstant(
    instant,
    timeZoneId: "Europe/Paris",
    localeId: "vi_VN"
)
```

`vnLabel` và `parisLabel` dùng **cùng locale** nhưng zone khác. Text format chính xác có thể đổi theo iOS version và user preferences; **assert calendar components/instant conversion trong unit test**, kiểm text bằng UI localization test ở môi trường xác định thay vì hardcode dấu câu across all platforms.

### 8.4. Lấy local components bằng Calendar với zone rõ

```swift
import Foundation

func localComponents(
    for instant: Date,
    in zoneId: String
) -> DateComponents? {
    guard let zone = TimeZone(identifier: zoneId) else {
        return nil
    }
    var calendar = Calendar(identifier: .gregorian)
    calendar.timeZone = zone
    return calendar.dateComponents(
        [.year, .month, .day, .hour, .minute],
        from: instant
    )
}

let components = localComponents(
    for: instant,
    in: "America/New_York"
)
// Fixture expectation: 2026-03-28, 21:30 at UTC-04.
```

Khi sản phẩm cần calendar system khác Gregorian, phải quyết định domain contract: một `LocalDate` Gregorian dùng cho backend/query khác cách user muốn hiển thị lịch khu vực. Không tự lấy formatter locale là toàn bộ quy tắc lịch tôn giáo/văn hóa; bài chọn Gregorian cho fixture.

### 8.5. iOS zone change và lifecycle

Ứng dụng SwiftUI/UIKit nên:

1. Chọn `TimeZone.autoupdatingCurrent` hoặc đọc `TimeZone.current` lại theo chính sách đã định, không cache vĩnh viễn.
2. Quan sát thông báo thay đổi time zone/locale do Foundation phát khi phù hợp và bảo đảm observers được cleanup.
3. Recompute localized labels/date grouping khi scene chuyển sang active.
4. Với account/site fixed zone, không bị đổi bởi device zone event.
5. Đọc `Calendar` với explicit zone cho calendar-day filtering.
6. Không serialize `DateFormatter.string(from:)` thành canonical timestamp trong local DB.

Với SwiftUI, `Environment` có thể cung cấp locale/time zone/calendar theo môi trường; cần thống nhất dữ liệu presentation với **domain policy** nếu site zone khác zone của thiết bị. Nếu UI preview dùng một zone nhưng repository filter dùng zone khác, user sẽ thấy notes của “ngày 29” không khớp SQL query.

### 8.6. iOS DateComponents không luôn ánh xạ một instant

`DateComponents(year:2026,month:10,day:25,hour:2,minute:30)` cùng `Europe/Paris` là ambiguous. `Calendar.date(from:)` có behavior resolution của Foundation; **không giả** nó hỏi user chọn first/second occurrence. Nếu app nhận một appointment đúng giờ DST overlap, product cần chính sách:

- Cho người dùng chọn lần đầu/lần thứ hai (kèm offset).
- Hoặc định nghĩa hệ thống chọn earlier/later và hiển thị cảnh báo.
- Hoặc không chấp nhận giờ ambiguous cho lịch quan trọng.

Với DST gap, nếu một API tự điều chỉnh `02:30` sang `03:30`, phải quyết định product có chấp nhận tự sửa hay hiển thị lỗi rõ. Test với device/time zone/Calendar và kiểm **round-trip components**, không chỉ xem `date(from:) != nil`.

### 8.7. DateFormatter và concurrency

`DateFormatter` mutable cần quản lý lifecycle/thread safety phù hợp: có thể tạo instance theo formatter owner, cache theo tuple `(locale, zone, style, calendar)` với synchronization nếu chia sẻ, hoặc dùng API formatting hiện đại theo Swift/Foundation khi toolchain hỗ trợ. Không dùng formatter static cấu hình zone cũ rồi tái sử dụng sau travel/account switch mà không invalidation.

### 8.8. Time intervals trên iOS

`Date.timeIntervalSince1970` là số **giây** kể từ Unix epoch (Double). Nếu backend cần epoch milliseconds, chuyển đổi có unit/precision policy và dùng kiểu integer đủ rộng; không gọi milliseconds là seconds. Để đo performance durations cùng quá trình, dùng monotonic measurement API thích hợp như `ContinuousClock` theo Swift Concurrency/toolchain hoặc signposts, không lấy hiệu hai giá trị `Date()` khi device wall clock vừa nhảy.

### 8.9. Đừng dùng zone của server để format cho user

Nếu backend deploy tại một cloud region UTC, điều đó chỉ ảnh hưởng default environment nếu code thiếu cấu hình. User ở Paris cần thấy 03:30 tại thời điểm fixture, không phải “server đặt tại Singapore nên +08:00”. Server **lưu instant** và gửi zone metadata khi nghiệp vụ yêu cầu; UI giải quyết display theo chính sách đã chọn. Thay cloud region không nên làm đổi giờ hiển thị.

## 9. Giờ mùa hè (DST): giờ thiếu và giờ lặp

### 9.1. Spring-forward: 02:30 không tồn tại ở Paris

Theo quy tắc Europe/Paris được fixture sử dụng, ngày **29/03/2026**, đồng hồ nhảy từ **01:59:59 CET** trực tiếp đến **03:00:00 CEST**. Thời điểm UTC chuyển là `2026-03-29T01:00:00Z`:

```text
2026-03-29T00:59:59Z -> Paris 01:59:59 +01:00
2026-03-29T01:00:00Z -> Paris 03:00:00 +02:00

There is no instant corresponding to:
  Paris 2026-03-29 02:30 (wall clock)
```

Nếu kỹ thuật viên chọn lịch kiểm tra **29/03 lúc 02:30 tại Paris**, có nhiều chính sách sản phẩm khả thi:

- **REJECT_AND_RESELECT:** báo giờ này không tồn tại, yêu cầu chọn giờ khác; phù hợp tác vụ cần chính xác.
- **SHIFT_TO_NEXT_VALID:** chuyển sang 03:30 hoặc thời điểm hợp lệ gần nhất theo quy tắc *được document rõ*; không âm thầm sửa.
- **SKIP_OCCURRENCE:** với lịch lặp, bỏ occurrence ngày đó rồi chạy lần sau.
- **FIXED_INSTANT:** nếu người dùng thực sự chọn một instant UTC trước đó, không có khái niệm “02:30 local” để resolve; chỉ hiển thị nó.

Không có một chính sách DST đúng cho tất cả ứng dụng. Lịch uống thuốc, giờ làm việc, thanh toán, cảnh báo an toàn và lịch nhắc mềm có mức rủi ro khác nhau. Giao diện phải giải thích khi người dùng chọn một local time không tồn tại.

### 9.2. Fall-back: 02:30 xuất hiện hai lần

Ngày **25/10/2026**, ở Paris đồng hồ chuyển từ `03:00 CEST` về `02:00 CET` tại `2026-10-25T01:00:00Z`:

| Local date-time ở Paris | Offset | Instant UTC |
|---|---|---|
| **2026-10-25 02:30 (lần thứ nhất)** | `+02:00` | **`2026-10-25T00:30:00Z`** |
| **2026-10-25 02:30 (lần thứ hai)** | `+01:00` | **`2026-10-25T01:30:00Z`** |

Hai instants khác nhau **60 phút**, nhưng cùng chuỗi đồng hồ `02:30`. Nếu app chỉ lưu `"2026-10-25 02:30"` rồi deserialize lần sau, không có đủ thông tin để biết user đã chọn occurrence nào. Cần offset/disambiguation choice hoặc instant đã resolve, cùng IANA zone/rule provenance.

### 9.3. Policy cho overlap

| Chính sách | Hành vi với 25/10 02:30 Paris | Hệ quả |
|---|---|---|
| `EARLIER_OFFSET` | Chọn `+02:00` → `00:30Z` | Occurrence thứ nhất |
| `LATER_OFFSET` | Chọn `+01:00` → `01:30Z` | Occurrence thứ hai |
| `ASK_USER` | Hỏi rõ “lần đầu/lần hai” với zone label | Thích hợp lịch quan trọng |
| `REJECT_AMBIGUOUS` | Không nhận lựa chọn thiếu offset | Tránh đoán |
| `RUN_ONCE_LOCAL_DAY` | Với recurrence, chỉ một occurrence theo policy | Tránh nhắc hai lần |

Không chỉ dùng `UTC+2`/`UTC+1` để mô tả ý nghĩa lịch **các ngày về sau**, vì offset của zone còn thay. Cần lưu `Europe/Paris` nếu recurrence tiếp tục sang mùa khác.

### 9.4. Kotlin kiểm valid offsets trước khi resolve

```kotlin
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.ZonedDateTime

sealed interface LocalTimeResolution {
    data class Unique(val instant: Instant) : LocalTimeResolution
    data class Gap(val local: LocalDateTime) : LocalTimeResolution
    data class Overlap(
        val earlier: Instant,
        val later: Instant
    ) : LocalTimeResolution
}

fun classifyLocalTime(
    local: LocalDateTime,
    zone: ZoneId
): LocalTimeResolution {
    val offsets = zone.rules.getValidOffsets(local)
    return when (offsets.size) {
        0 -> LocalTimeResolution.Gap(local)
        1 -> LocalTimeResolution.Unique(
            ZonedDateTime.ofStrict(local, offsets[0], zone).toInstant()
        )
        2 -> {
            val first = ZonedDateTime
                .ofStrict(local, offsets[0], zone)
                .toInstant()
            val second = ZonedDateTime
                .ofStrict(local, offsets[1], zone)
                .toInstant()
            LocalTimeResolution.Overlap(
                earlier = minOf(first, second),
                later = maxOf(first, second)
            )
        }
        else -> error("UNEXPECTED_ZONE_RULE_OFFSETS")
    }
}
```

Đây là mã Kotlin minh họa **chưa compile/run**. Nó **không tự chọn** offset trong overlap; UI/domain phải gọi chính sách `EARLIER`/`LATER` hay yêu cầu người dùng. Với gap, cần xử lý theo policy thay vì ép `Instant.now()` hoặc `local.atZone(zone)` không kiểm. Cũng cần validate zone ID trước khi gọi; zone rules ở thiết bị có thể khác server TZDB nếu rules được cập nhật.

### 9.5. Test Kotlin với gap và overlap

```kotlin
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId
import org.junit.Assert.*
import org.junit.Test

class ParisDstResolutionTest {
    private val paris = ZoneId.of("Europe/Paris")

    @Test fun springGapIsNotMappedSilently() {
        val local = LocalDateTime.of(2026, 3, 29, 2, 30)
        assertTrue(
            classifyLocalTime(local, paris) is LocalTimeResolution.Gap
        )
    }

    @Test fun fallOverlapHasTwoInstants() {
        val local = LocalDateTime.of(2026, 10, 25, 2, 30)
        val result = classifyLocalTime(local, paris)
        require(result is LocalTimeResolution.Overlap)
        assertEquals(
            Instant.parse("2026-10-25T00:30:00Z"),
            result.earlier
        )
        assertEquals(
            Instant.parse("2026-10-25T01:30:00Z"),
            result.later
        )
    }
}
```

Test phải chạy với TZDB chứa rules tương ứng; kiểm build/runtime/OS nếu expected khác. Giá trị có thể được xác minh qua công cụ/tzdb độc lập khi triển khai thật. Không lấy “library mặc định chọn earlier” làm bằng chứng giao diện đã hỏi đúng người dùng.

### 9.6. Swift kiểm local components thay vì tin DateFormatter tự đoán

Trong Foundation, có thể giải local date-time bằng `Calendar` đặt zone, xem `nextDate(after:matching:matchingPolicy:repeatedTimePolicy:direction:)` và áp *matching/repeated-time policy* thích hợp; nhưng các API này có semantics về **tìm kiếm occurrence sau một anchor date**, không chỉ biến local components thành Date. Một triển khai cần:

1. Dùng `TimeZone(identifier: "Europe/Paris")` hợp lệ.
2. Tạo `Calendar(identifier: .gregorian)` với zone cố định.
3. Từ local components, xác định các candidate instants trong vùng chuyển giờ theo rule data/tool phù hợp.
4. **Round-trip** từng instant về local components để kiểm khớp ngày/giờ đã chọn.
5. Nếu zero candidates → gap; hai candidates → overlap; một → unique.
6. Theo policy ASK/EARLIER/LATER/REJECT/SHIFT, không chấp nhận implicit normalization không kiểm.
7. Test trên các iOS versions/TZDB mà sản phẩm hỗ trợ.

Không tự gọi `calendar.date(from: components)` là “bắt buộc chọn occurrence thứ nhất” nếu thiếu hợp đồng và test. Dữ liệu scheduled occurrence gửi server cần ghi cả **zone ID, local date-time, policy** và instant resolved nếu đã được chọn.

### 9.7. DST không chỉ có một giờ hoặc một số quốc gia

Các vùng có thể đổi offset khác một giờ hoặc đổi luật bất thường; một số nơi không dùng DST. `Asia/Ho_Chi_Minh` theo quy tắc hiện đại không có DST nhưng vẫn nên dùng IANA zone thay vì hardcode `+07:00` cho dữ liệu có bối cảnh lịch sử/tương lai dài hạn. Không viết test duy nhất dựa Paris rồi kết luận đã hỗ trợ mọi múi giờ thế giới.

### 9.8. Chuyển múi giờ vs chuyển DST

Hai sự kiện khác nhau:

- **Travel/device zone change:** người dùng chọn `Asia/Ho_Chi_Minh` → `Europe/Paris`; cùng instant hiển thị khác.
- **DST rule transition:** người dùng vẫn ở `Europe/Paris` nhưng zone offset thay vào một mốc UTC.

Một ứng dụng chỉ reformat khi `zoneId` string thay đổi sẽ **không nhất thiết** xử lý đầy đủ “today” hay next occurrence sau DST boundary. Cần recompute theo **current instant** và zone rules, có lifecycle refresh/next scheduled updates. Không phụ thuộc một timer 24 giờ khi ngày local dài 23/25 giờ.

## 10. Lọc dữ liệu theo “hôm nay” và nhóm ngày ở UI

### 10.1. “Hôm nay” phụ thuộc instant hiện tại và chosen zone

Để xác định note thuộc hôm nay tại `Europe/Paris`:

1. Có “now instant” phù hợp từ clock/nguồn.
2. Chuyển now sang zone Paris để ra `todayLocalDate`.
3. Tính start-of-local-day và start-of-next-local-day trong Paris.
4. Chuyển cả hai boundaries sang UTC instants.
5. Lọc server timestamps bằng `[startInclusive, endExclusive)`.

**Không dùng** `LocalDate.now()` theo device nếu người dùng đã chọn SITE_FIXED(Paris). **Không dùng** `between 00:00Z and 23:59:59Z` nếu mục tiêu là ngày Paris hoặc Việt Nam.

### 10.2. Kotlin tính day boundary zone-aware

```kotlin
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

data class InstantRange(
    val startInclusive: Instant,
    val endExclusive: Instant
)

fun localDayUtcRange(
    day: LocalDate,
    zone: ZoneId
): InstantRange {
    val start = day.atStartOfDay(zone).toInstant()
    val end = day.plusDays(1).atStartOfDay(zone).toInstant()
    return InstantRange(start, end)
}
```

Lưu ý `atStartOfDay(zone)` chọn *earliest valid time* theo java.time ZoneRules; ở vùng có chuyển lịch bất thường hoặc **bỏ hẳn một local day**, domain cần quyết định semantics và validate length. Với các ngày Paris fixture, kết quả rõ ràng:

```kotlin
val paris = ZoneId.of("Europe/Paris")
val spring = localDayUtcRange(LocalDate.of(2026, 3, 29), paris)
check(spring.startInclusive == Instant.parse("2026-03-28T23:00:00Z"))
check(spring.endExclusive == Instant.parse("2026-03-29T22:00:00Z"))

val fall = localDayUtcRange(LocalDate.of(2026, 10, 25), paris)
check(fall.startInclusive == Instant.parse("2026-10-24T22:00:00Z"))
check(fall.endExclusive == Instant.parse("2026-10-25T23:00:00Z"))
```

Đoạn `check` minh họa expected outcomes, chưa được chạy. Ngày spring dài `23×3600=82.800` giây; ngày fall dài `25×3600=90.000` giây. **Không sửa thành 86.400 giây** vì muốn hợp một định dạng calendar.

### 10.3. Swift tính khoảng ngày bằng Calendar có zone cố định

```swift
import Foundation

struct UtcDateRange {
    let start: Date
    let endExclusive: Date
}

func utcRangeForLocalDay(
    containing instant: Date,
    zoneId: String
) -> UtcDateRange? {
    guard let zone = TimeZone(identifier: zoneId) else {
        return nil
    }
    var calendar = Calendar(identifier: .gregorian)
    calendar.timeZone = zone

    guard let interval = calendar.dateInterval(
        of: .day,
        for: instant
    ) else { return nil }
    return UtcDateRange(
        start: interval.start,
        endExclusive: interval.end
    )
}
```

Hàm này lấy **ngày chứa instant đã cho** trong zone đã chọn; nếu UI có một `LocalDate` cụ thể không chứa now, cần tạo anchor đúng ngày/lịch/zone và kiểm DST/gap, không truyền máy móc `Date()`. Khi hiển thị date range ở UI, format từ `Date` theo zone, đừng đặt GMT+7 giả định. Test `interval.duration` cho Paris spring/fall là 23h/25h.

### 10.4. Nên lưu date-only field cho nghiệp vụ date-only

Nếu kỹ thuật viên chọn **ngày kiểm tra 29/03** nhưng không định giờ, hãy lưu `"2026-03-29"` dưới dạng LocalDate/domain date. Không gán `2026-03-29T00:00Z` rồi khi ở New York thấy ngày 28/03 — đó là tự tạo bug. Khi cần filter date-only records theo zone, phải định nghĩa **date đó thuộc lịch site hay user** trước.

### 10.5. Relative label “vừa xong”, “hôm qua”

“Hôm qua” phụ thuộc **local date trong chosen zone**, trong khi “5 phút trước” phụ thuộc khoảng instant elapsed. Cùng commit instant có thể là “hôm nay” tại Việt Nam, “hôm qua” tại New York. Cần:

- Relative-time formatter dùng now instant và target instant, với source clocks thích hợp.
- Calendar labels dùng zone policy, không cached “Yesterday” lâu sau midnight/zone change.
- Không dùng thời gian thiết bị để quyết định server token expired hoặc access control.
- Nếu clock device bị chỉnh sai, UI có thể báo “trong tương lai”; hiển thị state/uncertainty thay vì sửa server data.

### 10.6. Backend query vẫn cần authorization

Một API `GET /notes?fromUtc=...&toUtc=...` có thể chấp nhận UTC boundaries do client tính từ zone. Nhưng server **phải** kiểm account/site permission và validate range/max width, không tin `ownerId` hoặc `siteTimeZoneId` tự báo để cấp quyền. Múi giờ là **display/query interpretation**, không phải authorization.

### 10.7. Cache theo day-grouping cần invalidation

Nếu repository cache danh sách theo khóa `date=2026-03-29` nhưng không có zone, ứng dụng sẽ dùng cache Paris cho màn hình New York hoặc account B. Tối thiểu phải tách:

```text
cache key =
  authorized owner scope
  + date/grouping intent
  + calendar ID (if relevant)
  + selected zone ID
  + API filter/source revision
```

Không đưa secret/account raw ID lên public logs; nội bộ cache key phải có owner fencing. Khi zone thay đổi, cached UTC note instants vẫn đúng nhưng nhóm ngày/text cần tính lại. Không cần refetch mọi server record chỉ vì locale đổi nếu backend query chưa thay; tuy nhiên date-filtered ranges có thể phải fetch range mới.

## 11. Offline-first: timestamp của thiết bị không thay server receipt

### 11.1. Ba mốc của một ghi chú offline

Người dùng tạo `NOTE-318` khi mất mạng:

```text
User edits NOTE-318 on phone (offline)
   |
   v
Local DB commits draft + OP-318 (PENDING_LOCAL)
   |
   v
Network becomes available; background work may be deferred by OS
   |
   v
Server receives idempotent operation OP-318 (IN_FLIGHT)
   |
   v
Server validates account and commits NOTE-318 rev 91
   |  authoritative committedAtUtc=2026-03-29T01:30:00Z
   v
Client receives receipt, persists ACK and revision transactionally
   |
   v
UI shows synchronized status and localized server commit time
```

**Không có một instant duy nhất** mô tả mọi bước. Nếu app offline một ngày, `deviceCreatedAtUtc` và `committedAtUtc` có thể chênh 24 giờ. UI nên có hai nhãn khi cần: “đã tạo trên thiết bị lúc…” (provisional) và “đã đồng bộ lúc…” (server-confirmed).

### 11.2. Fixture nhánh đồng hồ thiết bị sai 7 phút

Giả sử clock Android của kỹ thuật viên **nhanh hơn UTC thực 7 phút**, nhưng máy vẫn chọn `Asia/Ho_Chi_Minh`:

```text
True time when draft created:      2026-03-29T01:18:00Z
Device-reported UTC at creation:   2026-03-29T01:25:00Z
Device wall clock shown locally:   2026-03-29 08:25 +07
Actual local civil time:           2026-03-29 08:18 +07

Server commit later:              2026-03-29T01:30:00Z
Server commit shown in Vietnam:   2026-03-29 08:30 +07
```

Không có cách “đổi +07 sang UTC” nào tự phát hiện **device clock chạy nhanh 7 phút**: time zone transformation chỉ sửa offset, không sửa clock accuracy. Nếu dùng `deviceReportedCreatedAtUtc` để sắp xếp audit security, hết hạn token, duplicate detection hoặc overwrite revision, bạn sẽ có bug.

### 11.3. Mô hình dữ liệu local cho nháp

```text
DraftTimestampMetadata:
  deviceReportedCreatedAtUtc: "2026-03-29T01:25:00Z"
  deviceZoneIdAtCreation: "Asia/Ho_Chi_Minh"
  clientClockConfidence: "UNVERIFIED"
  createdInOfflineState: true
  localOperationId: "OP-318"
  ownerScope: "ACCOUNT-A"
  syncState: "PENDING_LOCAL"
  serverCommittedAtUtc: null
  serverRevision: null

After verified server receipt:
  syncState: "ACKNOWLEDGED"
  serverCommittedAtUtc: "2026-03-29T01:30:00Z"
  serverRevision: 91
```

Đây là hợp đồng tự thiết kế để giải thích; không nhất thiết phải thu `deviceZoneIdAtCreation` cho mọi note nếu không cần. Ghi zone khi nó phục vụ diễn giải một **local wall-time do user nhập** hoặc audit UX rõ ràng, không dùng nó làm user tracking identifier. Nếu local creation time không quan trọng, giảm collection.

### 11.4. ACK bị mất sau khi server commit

```text
Server: OP-318 committed, revision=91, time=01:30Z
Network: ACK response lost
Client: saw timeout, outbox still PENDING/UNKNOWN

Next attempt:
  same OP-318 idempotency key under ACCOUNT-A
  server returns same committed receipt (not a second note)
  client validates owner/revision and commits ACK locally
```

Không lấy `deviceCreatedAtUtc` hoặc thời gian retry làm `committedAtUtc` mới; thời gian commit của operation gốc phải giữ ổn định. Nếu server commit trùng nhưng receipt trả timestamp khác giữa retries, cần kiểm API contract. Retry không được tạo `NOTE-318-duplicate`.

### 11.5. Thiết bị đổi zone khi còn PENDING

Giả sử user tạo nháp tại Việt Nam, cất máy, bay tới Paris và đồng bộ sau:

- Canonical local draft creation instant (nếu có) **không đổi** khi đổi zone.
- Local display string của nháp có thể chuyển từ 08:25 sang 03:25 tại Paris theo device policy; nếu cần “giờ tại thời điểm tạo”, dùng zone ID at creation một cách có chủ đích.
- Server commit instant được gán khi server xác nhận, không liên quan zone hiện tại.
- Nếu note có **lịch kiểm tra tại công trường Paris**, giữ site zone `Europe/Paris` dù điện thoại đã về Việt Nam.
- Account owner không được thay đổi vì zone change hoặc network callback về muộn.

Đây là lý do phân biệt **timestamp dữ liệu** với **chính sách trình bày** ở domain layer.

### 11.6. Account switch và late response

Fixture:

```text
t1: ACCOUNT-A submits OP-318; API request in flight
t2: user logs out A, logs in ACCOUNT-B
t3: response for A arrives with committedAtUtc=01:30Z

Correct:
  verify operation owner/session generation
  do not write A's receipt to B's repository/screen
  do not show A's localized timestamps in B's note list
  reconcile A in its authorized scope when appropriate
```

Một bug này vừa là **data leakage** vừa là **sync correctness**; đo UTC đúng không cứu được nếu owner fencing sai. Dùng session epoch/generation, owner-scoped repositories/outbox và server auth trên mọi operation.

### 11.7. Local database transaction trước UI “đã đồng bộ”

Khi nhận receipt:

1. Validate response status, operation ID, owner, revision, parse `committedAtUtc`.
2. Persist server revision/instant và outbox ACK trong transaction phù hợp.
3. Chỉ sau DB commit, UI chuyển `SYNCED` và format timestamp.
4. Nếu parse timestamp thất bại, không được dùng `Date()` thay rồi nói đã ACK hợp lệ; log safe parse failure, retry/handle contract error.
5. Nếu app bị kill sau server commit trước local commit, reconciling receipt khi mở lại.

Một màn hình “đã sync 08:30” không có persisted receipt có thể quay về PENDING sau restart, mất niềm tin của người dùng.

## 12. Clock skew, monotonic time và server-synchronized deadlines

### 12.1. Tách ba đồng hồ

| Đồng hồ/nguồn | Mô tả | Dùng |
|---|---|---|
| Server/database UTC clock | Được backend vận hành, có time synchronization | Commit/audit/expiry theo chính sách |
| Device wall clock | Người dùng/OS/network time sync có thể thay | UI local “now”, provisional draft timestamp |
| Device monotonic clock | Elapsed time trong một phạm vi process/device | Đo request/screen duration, backoff tương đối |

Không lấy sự chính xác tuyệt đối của wall-clock thiết bị làm giả định an ninh. Không dùng monotonic 100.000ms kể từ boot làm Unix epoch, cũng không gửi `elapsedRealtimeNanos()` để server “hiểu” giờ ở Việt Nam.

### 12.2. Ví dụ đo latency đúng

Một thao tác bắt đầu và kết thúc trong cùng process:

```text
Android monotonic start: 145,000 ms
Android monotonic ACK:   147,450 ms
Elapsed:                 2,450 ms

Device wall clock was edited during request:
  irrelevant to elapsedRealtime measurement
```

\[
147\,450-145\,000=2\,450\ \mathrm{ms}=2{,}45\ \mathrm{s}.
\]

Đây là **duration của đoạn client được instrument**, không chắc là thời gian xử lý server: gồm request queuing, network, response parsing/local DB commit/UI tùy start/end event. Server trace latency phải đo bằng server clocks với contract riêng. Không tính `serverReceiptUTC-deviceStartUTC` khi hai clocks có skew.

### 12.3. Ước lượng skew có sai số

Một phương pháp đồng bộ sơ bộ có thể lấy sample server time giữa request/response, ước lượng offset và uncertainty theo network round-trip. Nhưng:

- Không chắc RTT đối xứng.
- Clock có thể đổi sau sample.
- Mạng cellular/tunnel/proxy có buffering.
- Server có thể trả timestamp tại nhận, xử lý hoặc gửi, khác nhau.
- Một số API HTTP `Date` header chỉ có độ phân giải giây và proxy behavior riêng.

Ước lượng skew **chỉ nên phục vụ UX/diagnostics** trong phạm vi đã định, không thay server-side authorization/expiry. Nếu cần security-grade time, thiết kế server verification, không “tin client cộng 7 phút”.

### 12.4. Countdown và token expiry

Một token hết hạn tại UTC instant do server cấp:

- Backend vẫn phải quyết định token có hợp lệ hay không.
- Client có thể dùng expiry/clock offset ước lượng để chủ động refresh, nhưng phải chịu sai số.
- Countdown UI nên dùng monotonic elapsed cùng observation anchor khi đang foreground.
- Sau process death/app restore cần lấy lại authoritative expiry hoặc recalculate có caveat.
- Không kéo dài token vì thiết bị chỉnh giờ lùi; cũng không khóa vĩnh viễn user khi clock chạy nhanh.

Thời gian client là hỗ trợ trải nghiệm, không thay quyền server.

### 12.5. TTL và dữ liệu cache

Khi thiết kế cache:

- TTL dựa elapsed duration và validation tại thời điểm sử dụng, không chỉ UTC string hiển thị.
- Qua reboot/process death, monotonic reference cũ có thể không còn có cùng meaning; cần strategy revalidation.
- Cache per-account phải fence khi logout/switch.
- Bản ghi server có `expiresAtUtc` phải được server xác minh nếu security-sensitive.
- Device timezone change không được làm “hết hạn ngay” một cache chỉ vì local hour nhảy từ 02 sang 03.

### 12.6. Background scheduler không phải một chiếc đồng hồ báo thức chính xác

Android WorkManager và iOS BGTaskScheduler bị hệ điều hành hạn chế bởi pin, mạng, trạng thái thiết bị và quota. Một work request “chạy sau khoảng X” không bảo đảm đúng giây, càng không tự giữ “09:00 mỗi sáng Paris” qua DST. Tách:

1. **Business occurrence due instant** được resolver tính từ schedule.
2. **OS execution eligibility/actual run** có thể muộn.
3. **Server reconciliation** khi task chạy lại.
4. **User-visible overdue/pending state**, không báo đã gửi reminder chỉ vì tới giờ.

Nếu yêu cầu thông báo đúng giờ cho người dùng, dùng notification APIs phù hợp OS/permissions và delivery constraints; vẫn không cam kết tuyệt đối khi device off, permission denied hoặc Focus/Doze khác.

## 13. Lịch lặp và thông báo: “09:00 mỗi sáng” không phải một epoch cố định

### 13.1. Hai ý định khác nhau

**Ý định A — nhắc tại một thời điểm tuyệt đối:** “Gửi thông báo lúc `2026-03-29T01:30:00Z`.” Khi người dùng bay sang New York, giờ hiển thị thay đổi nhưng instant vẫn giữ nguyên.

**Ý định B — nhắc 09:00 mỗi ngày ở Paris:** khi DST đổi, các instants UTC của occurrences đổi theo offset Paris; nếu người dùng bay về Việt Nam, lịch site vẫn 09:00 Paris, không bỗng biến thành 09:00 Việt Nam.

| Thuộc tính | Fixed instant | Recurring wall-clock |
|---|---|---|
| Canonical input | Instant UTC | Local time + IANA zone + recurrence |
| Khi zone người xem đổi | Chỉ cách trình bày đổi | Không đổi site schedule nếu SITE_FIXED |
| Khi DST đổi | Instant không đổi | UTC occurrence có thể đổi |
| Có gap/overlap? | Không khi đã có instant | Có, cần resolution policy |
| Lưu một `epochMillis` là đủ? | Thường đủ cho một occurrence | **Không** cho toàn bộ recurrence |
| App offline/OS hoãn work | Delivery có thể muộn | Delivery có thể muộn, phải reconcile |

### 13.2. Ví dụ lịch 09:00 Paris qua spring-forward

```text
Schedule: every local calendar day at 09:00 Europe/Paris
Policy: one occurrence per local day, no gap at this time

2026-03-28 09:00 CET  (+01) => 2026-03-28T08:00:00Z
2026-03-29 09:00 CEST (+02) => 2026-03-29T07:00:00Z
2026-03-30 09:00 CEST (+02) => 2026-03-30T07:00:00Z
```

Khoảng giữa occurrence đầu và thứ hai là **23 giờ**, không phải 24 giờ; giữa thứ hai và thứ ba là **24 giờ**. Nếu backend cứ `previousInstant + 86400s`, ngày 29 sẽ báo lúc **10:00 Paris**, trái kỳ vọng 09:00.

### 13.3. Mẫu schedule lưu trữ

```json
{
  "scheduleId": "SCHEDULE-318",
  "ownerScope": "ACCOUNT-A",
  "siteTimeZoneId": "Europe/Paris",
  "localTime": "09:00:00",
  "calendar": "GREGORIAN",
  "recurrence": "DAILY",
  "gapPolicy": "REJECT_OR_SKIP",
  "overlapPolicy": "RUN_ONCE_EARLIER_OFFSET",
  "tzdbPolicy": "RECOMPUTE_FUTURE_OCCURRENCES_WHEN_RULES_CHANGE",
  "nextOccurrenceUtc": "2026-03-29T07:00:00Z"
}
```

Đây là **schema giả định**, không phải giao diện mặc định của WorkManager, AlarmManager, UNCalendarNotificationTrigger hay server cron. `nextOccurrenceUtc` chỉ là một giá trị đã resolve, **derived** từ schedule và rules. Nếu người dùng sửa schedule hoặc TZDB update, cần tính lại occurrences chưa thực thi với audit/notification behavior.

### 13.4. Android local notification và OS scheduling

Các API Android liên quan có thể gồm `AlarmManager`, notifications, calendar rules hoặc WorkManager tùy loại yêu cầu:

- Với công việc có thể chạy muộn, `WorkManager` thích hợp cho deferred/background jobs, **không đảm bảo exact local wall-clock time**.
- Với cảnh báo thực sự cần giờ chính xác, cần xét Android exact alarm policy, permissions, battery/app standby restrictions, tính phù hợp và quyền được cấp trên OS hiện hành.
- Tự tính instant kế tiếp bằng `ZonedDateTime`/ZoneRules từ business schedule, sau đó đăng ký với API phù hợp.
- Sau boot, timezone/rule/schedule changes, quyền notification bị thu hồi và app upgrade, cần kiểm lại registrations.
- Nếu OS không cho exact alarms, phải cung cấp fallback hoặc thông báo giới hạn, không âm thầm hứa “chính xác 09:00”.
- Không dùng một recurring 24h interval để thay “09:00 Paris” qua DST.

Mỗi lần scheduler chạy, **kiểm schedule ID, owner, occurrence ID và trạng thái đã thực thi**; tránh gửi hai reminder nếu app bị restart hoặc báo lại một job do OS. Nếu là sự kiện an toàn cao, có thể cần server-side orchestration/audit thay vì chỉ tin notification thiết bị.

### 13.5. iOS local notifications và calendar triggers

Trên iOS, `UNCalendarNotificationTrigger` nhận `DateComponents` và recurrence semantics theo OS. Cần đặt calendar/time zone/components thích hợp khi nghiệp vụ yêu cầu site zone thay vì mặc định device, đồng thời:

- Kiểm user notification authorization; không gửi khi chưa được phép.
- Kiểm repeated local time có DST policy được OS API bảo đảm thế nào, hoặc tự resolve occurrences theo business rules nếu không thể diễn đạt policy.
- Kiểm pending/delivered notifications khi user sửa lịch.
- Không giả background app sẽ được launch chính xác để gửi network trước notification.
- Khi người dùng travel, device zone change có thể thay behavior của calendar components nếu schedule vốn “device local 09:00”; với site-fixed schedule phải bảo tồn ý định.
- Nếu OS không thể bảo đảm `RUN_ONCE_EARLIER` trong overlap theo yêu cầu, có thể lập các occurrences có absolute trigger theo policy và refresh an toàn; cần test scheduling limits/permissions.

Swift pseudo-flow:

```text
read schedule(localTime=09:00, timeZoneId=Europe/Paris)
  -> compute next local date with Calendar configured for site zone
  -> resolve local occurrence with DST policy
  -> persist occurrenceId + UTC instant + owner scope
  -> request authorized local notification scheduling
  -> on schedule/timezone/TZDB change, cancel outdated occurrence IDs
  -> schedule next valid occurrences without duplicates
```

Không giả `UNCalendarNotificationTrigger` tự gửi server receipt; đó là cơ chế notification cục bộ theo OS. Tác vụ nền đồng bộ và reminder delivery là hai trạng thái khác nhau.

### 13.6. Lịch “09:00 theo thiết bị” có chủ đích

Một app thói quen cá nhân có thể chọn “09:00 ở bất cứ nơi đâu tôi đang ở”: `DEVICE_WALL_CLOCK`. Khi user du lịch, reminder chuyển theo device zone. Nhưng một lịch kiểm tra thiết bị công nghiệp ở Paris nên chọn `SITE_WALL_CLOCK`. Cả hai đều hợp lệ **nếu người dùng hiểu và policy rõ**; không tự thay một kiểu bằng kiểu kia sau bản cập nhật.

### 13.7. Khi timezone rules được chính phủ sửa

Nếu vùng X bỏ DST sau khi người dùng tạo lịch sáu tháng tới:

1. Dữ liệu schedule vẫn giữ `zoneId + localTime + recurrence + policy`.
2. Server/mobile nhận TZDB mới có thể resolve future instants khác trước.
3. Có cách đánh dấu/kiểm lịch sắp tới và thông báo khi thay đổi đáng kể.
4. Không sửa những occurrences đã thực thi/audit thành thời điểm khác.
5. App/offline user trên TZDB cũ có thể dự đoán khác server, nên cần server-authoritative occurrence khi online và hiển thị trạng thái.
6. Giữ version/rule provenance nếu cần điều tra lịch sử.

Không bảo đảm thư viện ở mọi Android/iOS phiên bản cập nhật TZDB cùng lúc. Đây là lý do backend không chỉ lưu offset lúc tạo schedule.

### 13.8. Tính ngày hằng ngày không phải cộng 24 giờ

Một thuật toán recurrence:

```text
function nextDailySchedule(schedule, afterInstant):
    zone = lookupIanaZone(schedule.siteTimeZoneId)
    localDay = dateOf(afterInstant at zone)
    for future local calendar days:
        candidateLocal = localDay + schedule.localTime
        validOffsets = zone.rules.validOffsets(candidateLocal)
        if no offsets:
            apply documented GAP policy
        else if two offsets:
            apply documented OVERLAP policy (once or other)
        else:
            use the unique instant
        return first occurrence AFTER afterInstant
    otherwise error/alert; never spin forever
```

Đây là **pseudocode** chưa chạy, không có trách nhiệm xử lý mọi calendar/shift quy tắc. Nếu product muốn chạy hai lần trong overlap, phải định nghĩa explicit và idempotency per occurrence; không nên để mặc định do thư viện tạo duplicate notifications.

## 14. Biểu mẫu nhập ngày/giờ và quy tắc xác thực

### 14.1. Không nhập instant bằng chuỗi “dd/MM/yyyy HH:mm” thiếu zone

Một biểu mẫu kiểm tra có thể có các trường:

```text
Date:         2026-10-25
Time:         02:30
Time zone:    Europe/Paris
DST choice:   First 02:30 (+02) / Second 02:30 (+01)
Description:  Check pumping system (synthetic)
```

Phải dùng **date/time picker theo locale** cho input khi phù hợp, nhưng value domain là local date/time/zone chứ không phải text hiển thị. Nếu người dùng paste `25/10/26 2:30`, parser cần locale và validation rõ, không đoán theo US `MM/dd`.

### 14.2. Bảng validation cho form

| Input | Kết quả mong đợi |
|---|---|
| `2026-03-29 02:30 Europe/Paris` | GAP, yêu cầu policy hoặc giờ khác |
| `2026-10-25 02:30 Europe/Paris` | AMBIGUOUS, yêu cầu chọn occurrence/policy |
| `2026-03-30 09:00 Europe/Paris` | UNIQUE = `2026-03-30T07:00Z` |
| `2026-03-29 08:30 Asia/Ho_Chi_Minh` | UNIQUE = `2026-03-29T01:30Z` |
| `2026-03-29 08:30 Mars/Space` | INVALID_ZONE; không fallback âm thầm |
| `2026-02-30 09:00` | INVALID_DATE; không normalize sang tháng khác |
| `2026-03-29 25:00` | INVALID_TIME |
| `2026-03-29T01:30Z` cho event occurrence | Valid instant; không hỏi DST choice |
| Date-only `2026-03-29` | Giữ LocalDate, không tự gán 00:00Z |

Không sửa dữ liệu có nghĩa vụ audit theo cách “tự hợp lệ hóa” nếu date/time nhập sai. Giao diện nên nêu chính xác múi giờ đã chọn và tác động khi lịch đi qua DST.

### 14.3. Android date/time picker: nhận components, resolve sau

```kotlin
data class LocalAppointmentInput(
    val date: java.time.LocalDate,
    val time: java.time.LocalTime,
    val zoneId: String
)

fun inspectAppointment(input: LocalAppointmentInput): LocalTimeResolution {
    val zone = java.time.ZoneId.of(input.zoneId)
    val local = java.time.LocalDateTime.of(input.date, input.time)
    return classifyLocalTime(local, zone)
}
```

DatePicker/TimePicker chỉ chọn **components**; việc resolve sang instant phải làm theo zone policy. Nếu app dùng Compose Material DatePicker, đừng giả timestamp của picker (nếu API trả epoch UTC midnight) đã là giờ “00:00 tại site”; kiểm tài liệu widget, giữ calendar date độc lập cho business.

### 14.4. iOS DatePicker và Calendar phải phối hợp

Một `DatePicker` có thể tạo `Date` tùy configuration/displayedComponents của SwiftUI/UIKit. Nếu cần ý nghĩa “giờ tường tại site”, không chỉ lưu Date phát sinh từ environment zone của máy khi user chọn `Europe/Paris`. Có thể:

1. Cho user chọn site zone rõ ràng.
2. Hiển thị picker trong calendar/time zone thích hợp nếu API/UI cho phép.
3. Lấy components trong calendar của site zone, kèm choice khi DST ambiguous.
4. Server validate lại local date/time/zone/policy.
5. Hiển thị confirmation gồm địa phương và UTC khi đó là nghiệp vụ nhạy cảm.

Nếu widget không thể diễn đạt giờ gap/overlap đúng yêu cầu, cần bổ sung UI chọn occurrence hoặc kiểm input trước submit, không giả mọi local time đều unique.

### 14.5. Định dạng theo locale nhưng serialize không theo locale

| Mục đích | Ví dụ | Nguyên tắc |
|---|---|---|
| API timestamp | `2026-03-29T01:30:00Z` | Machine-readable, canonical |
| UI tiếng Việt | `29/03/2026, 08:30 (GMT+7)` | Theo locale/zone |
| UI tiếng Anh US | `Mar 28, 2026, 9:30 PM EDT` | Theo locale/zone |
| LocalDate API | `2026-03-29` | ISO date-only, không UTC midnight |
| Schedule API | local 09:00 + `Europe/Paris` | Không chuyển recurrence thành một epoch |

Chỉ số `hour=9` không cho biết đó là 09:00 sáng hay tối nếu formatter dùng 12h mà không có AM/PM; để framework localization chọn biểu diễn đúng, không hardcode `AM`/`PM` tiếng Anh trên mọi locale. Với accessibility, nội dung đọc ngày/giờ phải rõ time zone/context.

### 14.6. Lịch và số tuần trong năm

Một ứng dụng quốc tế hóa có thể phải hỗ trợ hệ lịch/tên tuần khác nhau. Bài sử dụng Gregorian/ISO civil date để nhất quán với backend; nếu user locale có calendar khác, **không** dùng text đã format để suy lại Gregorian date. Domain model nên ghi loại lịch và quy tắc business (ví dụ ISO week vs locale first weekday) trước khi nhóm “tuần này”.

### 14.7. “Hôm nay” khi đi máy bay qua đường đổi ngày

Nếu user ở New York ngay trước nửa đêm rồi chuyển thiết bị sang Tokyo, local date có thể nhảy hơn một ngày theo zone. Ghi chú có timestamp UTC vẫn giữ nguyên, nhưng “Today/Yesterday” grouping sẽ được tính lại. Đừng gửi lại note lên server để “sửa ngày” chỉ vì presentation group đổi. Với lịch deadline site-fixed, vẫn theo site zone.

### 14.8. Time zone abbreviation có thể gây nhầm

`CST` có thể được dùng cho nhiều vùng/độ lệch; `IST` cũng có nhiều cách hiểu. Không chấp nhận chữ viết tắt làm định danh canonical. Trong UI, có thể hiển thị **tên thành phố/vùng + UTC offset tại thời điểm đang chọn**, ví dụ “Paris — UTC+02:00 (giờ mùa hè)” thay vì chỉ “CET” nếu người dùng cần chắc chắn.

## 15. Tổ chức kiến trúc thời gian dùng chung trên Android/iOS và backend

### 15.1. Tách bốn ranh giới

```mermaid
flowchart TD
  A["UI: user chooses local date/time and zone policy"] --> B["Domain: calendar intent, DST resolution, owner"]
  B --> C["API: canonical UTC instants and explicit local schedule fields"]
  C --> D["Server: authorization, TZDB rules, revision and commit clock"]
  D --> E["Receipt: UTC instant, operation ID and server revision"]
  E --> F["Local repository: persist instant + owner in transaction"]
  F --> G["Presentation: zone policy + locale + app lifecycle"]
  G --> H["UI: time text, day grouping, reminders"]
  I["Device zone and clock changes"] --> G
  I --> J["Refresh future schedule occurrences when policy requires"]
  J --> B
```

Từng lớp có trách nhiệm riêng:

- UI không tự quyết định server commit time.
- Domain không tự lấy `systemDefault()` cho lịch site khi zone đã được người dùng chọn.
- Network adapter không đưa text địa phương vào nơi cần instant.
- Repository không cache formatted string như source of truth.
- Backend không tin client clock cho authorization/revision ordering.
- Scheduler không đánh dấu job completed chỉ vì instant “đã đến”.

### 15.2. Interface domain giả định, không gắn SDK

```text
interface TimeSource:
    nowInstant() -> Instant
    monotonicNow() -> MonotonicTick

interface SiteTimeZoneResolver:
    resolveZone(siteId, authorizedAccount) -> IanaZoneId

interface CalendarResolver:
    resolve(localDateTime, zone, dstPolicy) ->
        UniqueInstant | GapError | OverlapChoiceRequired
    dayRange(localDate, zone) -> [startUtc, endUtc)

interface ReceiptRepository:
    commitVerifiedReceipt(operationId, owner, revision, committedAtUtc)

interface TimePresentation:
    format(instant, zonePolicy, locale) -> localizedLabel
```

Không truyền `MonotonicTick` qua server API như UTC. Để test, inject `TimeSource` deterministic cho domain, còn UI/system integration kiểm clock/timezone change thật. Các interfaces chỉ là pseudocode, không phải một framework đã được tạo.

### 15.3. Android và iOS dùng kiểu native riêng, cùng semantics

| Khái niệm domain | Android/Kotlin | iOS/Swift | Server |
|---|---|---|---|
| Instant | `java.time.Instant` | `Foundation.Date` | UTC timestamp/epoch |
| Local date | `LocalDate` | `DateComponents` + Calendar | SQL DATE |
| Local time | `LocalTime` | `DateComponents` hour/minute | SQL TIME |
| IANA time zone | `ZoneId` | `TimeZone(identifier:)` | TZDB ID |
| UTC offset | `ZoneOffset` | `TimeZone.secondsFromGMT(for:)` | Offset only at occurrence |
| Date-time display | `DateTimeFormatter` | `DateFormatter` / format styles | Không phải source of truth |
| Calendar-day range | `atStartOfDay(zone)` for both dates | `Calendar.dateInterval(of:.day,for:)` | Half-open UTC query |
| Clock injection | `Clock`/fake | Clock abstraction/fake | Server time interface |
| Monotonic duration | `elapsedRealtimeNanos` | `ContinuousClock`/instrumentation | Process-local monotonic |

Đừng cố serialize native Date/Instant object qua wire như JSON object có internal fields; dùng **stable contract UTC**. Một bản app Flutter/React Native/KMP có thể share business code nhưng vẫn phải kiểm timezone/Calendar/DST của từng runtime/platform.

### 15.4. Giữ backend và mobile tương thích khi TZDB khác phiên bản

Giả sử server tính một lịch nhắc Paris tương lai, còn điện thoại chưa nhận TZDB update. Có hai cách sản phẩm:

1. **Server-authoritative occurrences:** server gửi next scheduled UTC instant/occurrence ID; client dùng để hiển thị/đăng notification, định kỳ reconcile khi online.
2. **Client-resolved offline occurrences:** client tính từ local rule của TZDB đang cài, ghi rule/version metadata và đồng bộ/reconcile khi online.

Chọn dựa nhu cầu offline, mức nghiêm trọng và UX; không nói cả hai luôn cho kết quả giống nhau. Nếu có xung đột, người dùng cần được thông báo thay đổi thời gian theo site policy, và lịch sử đã thực thi không bị thay âm thầm.

### 15.5. API change cần backward compatibility

Một bản Android V0 có thể chưa biết `timeZoneId` trong lịch, nhưng backend V1 cần nhận trường đó. Chiến lược:

- Version API schema; buộc field mới ở endpoint mới hoặc migration có default được xác định rõ.
- Không lấy zone từ locale hoặc IP để bù nếu không có căn cứ.
- Với records thiếu zone, báo “timezone unspecified”/review thay vì gán chắc chắn.
- Test clients old/new khi backend deploy trước app update.
- Cẩn thận extra unknown fields trong JSON; parser của V0 có thể bỏ qua hoặc fail tùy implementation.
- Gắn app build/schema version trong safe logs để triage.
- Account/site permissions vẫn server-controlled.

### 15.6. Trạng thái không chắc chắn là dữ liệu có ích

Một domain model có thể lưu:

```text
TemporalValue:
  VERIFIED_SERVER_INSTANT
  PROVISIONAL_DEVICE_INSTANT
  USER_LOCAL_SCHEDULE_WITH_ZONE
  LEGACY_LOCAL_TIME_UNSPECIFIED_ZONE
  INVALID_TIMESTAMP
  MISSING
```

Không có căn cứ thì `LEGACY_LOCAL_TIME_UNSPECIFIED_ZONE` **không thể** trở thành `VERIFIED_SERVER_INSTANT`. UI có thể yêu cầu người dùng sửa hoặc support đối soát; dashboard nên tính tỷ lệ timestamp invalid/unknown, không che bằng thời gian hiện tại.

## 16. Bảo mật, riêng tư và tính toàn vẹn dữ liệu thời gian

### 16.1. Múi giờ thiết bị có thể là dữ liệu nhạy cảm theo ngữ cảnh

Một zone ID như `Asia/Ho_Chi_Minh` không chính xác bằng GPS nhưng có thể gợi vùng cư trú/làm việc khi kết hợp app/device/account/timestamp. Không cần gửi zone device trong mọi API nếu mục đích chỉ để local rendering. Khi event liên quan công trường:

- Chỉ thu site zone khi cần lịch/nhóm ngày.
- Không đồng nhất device zone với địa chỉ thường trú người dùng.
- Tránh liên kết zone+rare device+timestamp chính xác trong public dashboards.
- Có retention/access policy cho logs.
- Không chèn raw account IDs/note text/token vào telemetry time conversion.

### 16.2. Không dùng timestamp client làm chứng cứ định danh/quyền

Đồng hồ thiết bị có thể bị sửa. Không cho phép:

- Gia hạn quyền bằng `deviceNow < expiresAt` nếu server không xác minh.
- Bỏ qua kiểm tài khoản vì timestamp đến trước/sau một mốc.
- Dùng “last write wins” từ device clocks để overwrite ghi chú không cùng owner.
- Đánh dấu note đã sync chỉ vì local time trùng server receipt dự kiến.
- Tính billing/subscription entitlement bằng local wall-clock như nguồn duy nhất.

Server-side authorization, revisions, validated receipts và idempotency luôn là lớp bảo vệ riêng.

### 16.3. Phân tách tài khoản và lựa chọn time zone

Tài khoản A có thể chọn site Paris, B chọn site Việt Nam. Khi chuyển A→B:

1. Hủy/invalidate cached account time preferences.
2. Không re-render notes A vào B với zone B chỉ vì data còn trong memory.
3. Chỉ xem server receipts có owner scope hợp lệ cho tài khoản active.
4. Server reauthorize queries date filters.
5. Nếu tài khoản B không có zone preference, dùng policy fallback đã định và hiển thị nhãn rõ.
6. Kiểm late network response/task scheduling của A không phát sinh notification chứa dữ liệu A trong session B.

Tuy đây là bài múi giờ, account isolation là bắt buộc vì time-related UI metadata có thể tiết lộ hoạt động của người dùng.

### 16.4. Audit logs nên ổn định

Một record forensic nên có:

```text
operationRef: OP-318
ownerScope: ACCOUNT-A (restricted, authorized audit)
serverCommittedAtUtc: 2026-03-29T01:30:00Z
serverRevision: 91
eventType: NOTE_COMMITTED
sourceClock: AUTHORIZED_SERVER
timestampPrecision: SECOND_IN_FIXTURE
userDisplayZone: NOT_STORED_AS_AUDIT_TRUTH
```

Hiển thị audit ở Paris/Vietnam tùy reviewer nhưng giữ raw UTC instant và resolution provenance. Nếu service clocks đa vùng có sai lệch, không coi server timestamp duy nhất là total order toàn hệ thống; dùng sequence/transaction order khi cần và ghi clock sync status.

### 16.5. Local date input không tự có authority

Một user có thể chọn “hoàn thành kiểm tra ngày 28/03” trong app. Đó là **user-declared business date**, không chứng minh kiểm tra thật xảy ra ngày đó. Lưu rõ `enteredInspectionDate` riêng với `serverCommittedAtUtc`; tùy compliance có thể cần approval/attestation. Không gộp user-entered date vào server audit time hay bỏ history khi người dùng sửa.

### 16.6. DST policy thay đổi cần audit

Nếu doanh nghiệp sửa rule “giờ trùng chọn earlier” thành “hỏi người dùng”, những schedules cũ phải xử lý theo migration policy. Lưu schema/rule version và các occurrences đã phát. Không tự gửi reminder lần thứ hai khi job replay sau DST fall-back nếu policy cũ là RUN_ONCE; dùng occurrence ID và idempotency.

### 16.7. Date/time trong crash reports và support tickets

Một support ticket có thể ghi “lỗi lúc 08:30” không kèm zone. Khi điều tra:

- Hỏi zone/locale tại thời điểm ghi nếu phù hợp và được phép.
- Dùng server UTC/operation refs để truy evidence.
- Ghi client clock confidence nếu thiết bị sai giờ.
- Không sửa raw logs để khớp time người dùng mô tả.
- Chuyển đổi timestamp trong một công cụ đã xác minh, không parse text theo locale đoán.
- Khi log đã scrub/truncated, ghi uncertainty thay vì bịa correlation.

### 16.8. Không dựa vào cùng local day để xác định cùng event

Hai logs có cùng chuỗi `02:30 Paris` trong ngày 25/10/2026 có thể cách nhau một giờ UTC. Correlation phải dựa instant/trace/operation ID, không chỉ display time. Trong incident involving payments/data loss, bỏ offset sẽ tạo timeline ngược hoặc kết luận sai ai làm trước.

## 17. Quan sát sau phát hành và chẩn đoán lỗi múi giờ

### 17.1. Những chỉ số nên theo dõi (không cần PII)

| Metric an toàn | Nói được gì | Không tự suy |
|---|---|---|
| `invalid_server_timestamp_count` | API response vi phạm schema | Người dùng đổi zone là nguyên nhân |
| `unknown_zone_id_count` | Zone ID không hợp lệ/missing | Chắc chắn zone device nào |
| `ambiguous_schedule_count` | Người dùng chọn giờ overlap | Lịch đã gửi sai |
| `nonexistent_schedule_count` | Người dùng chọn giờ DST gap | DST rule bị lỗi |
| `zone_change_ui_refresh_failures` | UI không invalidate khi zone change | Mọi màn hình đều sai |
| `schedule_occurrence_mismatch_count` | Server/client resolved UTC khác nhau | Nguồn nào đúng nếu TZDB differs chưa rõ |
| `clock_skew_warning_count` | Device clock estimated drift lớn | Server commitment sai |
| `local_day_filter_mismatch_count` | UI day group vs backend query range khác | Xảy ra cho mọi zone |
| `receipt_parse_failures` | Client không parse authoritative time | Mọi sync failed permanently |
| `reminder_overdue_count` | Scheduler notification đến muộn | API lịch tự hỏng |

Metrics phải có source/version, code path và privacy review, sample/coverage. Không upload raw GPS/note text để “biết time zone”, và không biến `zoneId` có cardinality lớn thành user identifier.

### 17.2. Runbook: user nói “ghi chú tôi lưu sáng nay lại hiện tối qua”

1. Xác định note/operation từ support reference được cấp quyền, **không** đăng raw PII vào ticket công khai.
2. Đọc server `committedAtUtc` và revision — source of truth cho sync.
3. Xác định UI được thiết kế `DEVICE_AUTO`, `ACCOUNT_FIXED` hay `SITE_FIXED`.
4. Xác minh device/app zone ID tại thời điểm hiển thị, có thay đổi vì travel/Settings không.
5. Kiểm user locale và date/time formatter.
6. So instant→zone components trong unit fixture.
7. Xem màn hình lọc “hôm nay” có tạo UTC boundaries đúng zone.
8. Nếu local draft chưa ACK, kiểm server receipt/outbox/clock skew thay vì sửa display.
9. Reproduce trên thiết bị bằng synthetic note, không cần export database thực của user.
10. Fix/time migration và monitor new build; không sửa server commit timestamp để làm giao diện giống thiết bị.

### 17.3. Runbook: hai thông báo cho một lịch trong DST fall-back

1. Đọc schedule ID/local time/zone/DST overlap policy.
2. Kiểm hai UTC occurrences có cùng local 02:30 hay không.
3. Kiểm OS đã deliver hai notifications hay app scheduling duplicate.
4. Đối chiếu occurrence IDs, app process recreation, notification rescheduling.
5. Nếu rule `RUN_ONCE`, xác minh chỉ một chosen instant được đăng.
6. Kiểm TZDB versions server/client.
7. Hủy duplicate pending schedules đúng quyền mà không xóa future recurring rule.
8. Tái hiện trên test devices/simulator có kiểm soát bằng future fixture hoặc injected clock; không gửi thông báo cho tài khoản thật.

### 17.4. Runbook: UI hiển thị “hôm nay” nhưng query trống

Các nguyên nhân:

- UI dùng device zone nhưng backend query dùng site zone.
- Start/end UTC tính bằng cộng 24h sai ngày DST.
- Cache key thiếu zone/owner.
- Event chính xác nằm tại end boundary nhưng query dùng `<=` gây double-count/skip.
- Server timestamp parse không có Z/offset.
- Mobile/DB TZDB rules khác version.
- Device clock lệch qua ngày local.
- Auth filter/tenant context sai, không phải lỗi thời gian.

Thứ tự kiểm: **meaning of day → zone policy → local boundaries → UTC range → authorized server results → client grouping**. Đừng đổi time zone database mặc định chỉ để thử sửa trống list.

### 17.5. Release gate cho thay đổi time library/TZDB

Khi nâng cấp Android/iOS toolchain, timezone library hoặc backend image:

- Chạy fixtures Paris spring/fall và Hồ Chí Minh UTC+7.
- Kiểm New York có local date hôm trước cho cùng instant.
- Kiểm clients cũ/mới đọc cùng UTC schema.
- Kiểm form gap/overlap confirmation.
- Kiểm schedule occurrence UTC và duplicate notifications.
- Kiểm login A/B và receipt owner fencing.
- Kiểm date-only rows không bị dịch ngày.
- Kiểm local-day filters 23h/25h.
- Kiểm UI đổi zone/locale trong lúc foreground và sau resume.
- Nếu các test quan trọng chưa chạy, **NOT_RUN/BLOCKED**, không đánh release READY.

### 17.6. Trình bày uncertainty trong telemetry

Nếu Android client báo `deviceCreatedAt=01:25Z` và server commit `01:30Z`, không kết luận “mất đúng 5 phút để sync” khi device clock có thể nhanh 7 phút. Chỉ có thể nói:

- Theo client-reported timestamp: khoảng cách apparent = 5 phút.
- Clock confidence: unverified.
- Server commit: 01:30Z authoritative trong fixture.
- Nếu có monotonic operation start/ACK duration 2.45s, nói đúng segment được đo.
- Chỉ ước lượng end-to-end từ offline creation khi có time source đáng tin hoặc error bound được xác minh.

Điều tra lỗi múi giờ rất dễ bị che bởi việc trừ hai wall-clock timestamps thiếu căn cứ; ghi rõ độ tin cậy là một phần chất lượng kỹ thuật.

## 18. Bài thực hành tổng hợp `TZ-318`: từ UTC sang lịch thật

### 18.1. Quy ước chung

Bạn là mobile engineer phụ trách Android/iOS của **Nhật ký hiện trường**. Có một note `NOTE-318` của `ACCOUNT-A`, operation `OP-318` đã được server xác nhận commit lúc **`2026-03-29T01:30:00Z`**. Các nhánh A–L dưới đây là **bài tập độc lập**, trừ khi nói rõ dùng cùng dữ kiện. Không cộng thời gian/latency/operations giữa các nhánh. App có thể chạy trên thiết bị đặt `Asia/Ho_Chi_Minh`, `Europe/Paris` hoặc `America/New_York`; hiển thị tùy **policy** chứ không mặc định thiết bị luôn đúng.

Mỗi bài:

- Ghi loại dữ liệu (instant, date-only, local schedule, provisional client time).
- Tính giá trị với offset/TZDB đúng thời điểm.
- Nêu end-user label và API/storage contract.
- Nêu trường hợp không đủ thông tin hoặc không được suy.
- Nêu cách test và tác động với offline/account/privacy nếu liên quan.

### 18.2. Nhánh A — ba vùng nhìn cùng server commit

**Đề:** Chuyển `2026-03-29T01:30:00Z` sang Việt Nam, Paris và New York. Local date có giống nhau không?

**Tự đối chiếu:**

```text
UTC:                2026-03-29 01:30
Asia/Ho_Chi_Minh:   2026-03-29 08:30 +07:00
Europe/Paris:       2026-03-29 03:30 +02:00 (CEST)
America/New_York:   2026-03-28 21:30 -04:00 (EDT)
```

New York là **ngày 28**, hai vùng còn lại là ngày 29. UI không được sửa `committedAtUtc` theo local date; chỉ format khác. Nếu dùng locale tiếng Việt ở New York, text có thể theo `dd/MM/yyyy` nhưng vẫn là zone New York.

### 18.3. Nhánh B — tính epoch và đơn vị

**Đề:** Server muốn gửi `2026-03-29T01:30:00Z` thành Unix epoch seconds và milliseconds. Tính và kiểm trailing zeros.

**Tự đối chiếu:**

```text
Unix seconds:      1774747800
Unix milliseconds: 1774747800000
Relationship:      milliseconds = seconds * 1000
```

Nhầm hai đơn vị tạo date sai nhiều thập kỷ hoặc gần năm 1970. Tên field phải nêu đơn vị và unit test phải parse cả bản ISO UTC để đối chiếu. Không suy `nanoseconds` là một JavaScript Number luôn có precision an toàn.

### 18.4. Nhánh C — ngày 29/03 theo Việt Nam

**Đề:** Lọc note được commit trong **ngày 29/03/2026 tại Việt Nam**. Tính UTC start/end và điều kiện WHERE.

**Tự đối chiếu:**

```text
VN start:  29/03 00:00 +07 = 2026-03-28T17:00:00Z
VN end:    30/03 00:00 +07 = 2026-03-29T17:00:00Z
Predicate: committedAtUtc >= start AND committedAtUtc < end
Duration: 24 hours = 86,400 seconds for this fixture day/zone
```

Instant commit `01:30Z` nằm trong khoảng; filter dùng half-open, không `BETWEEN` inclusive end làm event 00:00 ngày sau xuất hiện ở hai ngày.

### 18.5. Nhánh D — ngày DST spring ở Paris

**Đề:** Ngày local 29/03/2026 tại Paris bắt đầu/kết thúc UTC lúc nào và kéo dài bao nhiêu giờ?

**Tự đối chiếu:**

\[
\begin{aligned}
\text{startUTC}&=\text{2026-03-28T23:00:00Z},\\
\text{endUTC}&=\text{2026-03-29T22:00:00Z},\\
\text{duration}&=23\ \text{giờ}=82\,800\ \text{giây}.
\end{aligned}
\]

Không cộng cứng 86.400s. Instant `2026-03-29T01:30Z` thuộc ngày Paris 29/03, được hiển thị 03:30.

### 18.6. Nhánh E — ngày DST fall ở Paris

**Đề:** Ngày local 25/10/2026 tại Paris bắt đầu/kết thúc UTC lúc nào, kéo dài bao lâu?

**Tự đối chiếu:**

```text
Start: 2026-10-24T22:00:00Z  (local 25/10 00:00 +02)
End:   2026-10-25T23:00:00Z  (local 26/10 00:00 +01)
Length: 25 hours = 90,000 seconds.
```

Khoảng có **hai lần local 02:00–02:59**, nên grouping theo local day không được bỏ mất second occurrence. Không đặt mỗi “day” cố định 24h ở server.

### 18.7. Nhánh F — giờ 02:30 không tồn tại

**Đề:** User chọn 29/03/2026 02:30 tại Paris cho lịch kiểm tra. Server có thể tự lưu `2026-03-29T01:30Z` như occurrence tương ứng không?

**Tự đối chiếu:** **Không.** `2026-03-29T01:30Z` là **03:30 CEST**, không phải 02:30. Local 02:30 **không tồn tại** vào ngày này. Sản phẩm phải có policy (báo lỗi và chọn lại, shift được công bố, hoặc skip occurrence). Không được gắn một instant bất kỳ rồi khẳng định user đã chọn đúng.

### 18.8. Nhánh G — hai lần giờ 02:30

**Đề:** User chọn 25/10/2026 02:30 Paris. Hãy đưa ra cả hai instants, giải thích nếu business chọn `LATER_OFFSET`.

**Tự đối chiếu:**

| Lần | Offset | Instant UTC |
|---|---|---|
| Thứ nhất | `+02:00` | `2026-10-25T00:30:00Z` |
| Thứ hai | `+01:00` | `2026-10-25T01:30:00Z` |

Policy `LATER_OFFSET` chọn **01:30Z**. Cần lưu policy hoặc resolved occurrence; text “02:30 Paris” alone không cho biết lựa chọn. Với nhắc hằng ngày `RUN_ONCE`, đừng gửi hai notifications chỉ vì giờ bị lặp.

### 18.9. Nhánh H — lịch hằng ngày 09:00

**Đề:** Tính instants cho nhắc “09:00 mỗi sáng Paris” ngày 28/03, 29/03 và 30/03/2026; khoảng giữa các occurrences?

**Tự đối chiếu:**

```text
Mar 28 09:00 CET  -> Mar 28 08:00Z
Mar 29 09:00 CEST -> Mar 29 07:00Z
Mar 30 09:00 CEST -> Mar 30 07:00Z

Mar28->Mar29 = 23 hours.
Mar29->Mar30 = 24 hours.
```

Không dùng `lastInstant+86400s` để tính recurrence, vì ngày chuyển DST sẽ tới **10:00 địa phương** thay 09:00.

### 18.10. Nhánh I — offline clock nhanh 7 phút

**Đề:** Device fast +7 phút: true creation `01:18Z`, device reports `01:25Z`, server commit `01:30Z`. Có thể báo chính xác user mất 5 phút để đồng bộ dựa hai trường cuối không?

**Tự đối chiếu:** **Không.** Khoảng apparent device→server là **5 phút**, nhưng true creation→server commit trong fixture là **12 phút**. Nếu hệ thống không biết skew, không thể suy true elapsed từ hai wall clocks khác nguồn. Client có thể đo một đoạn request/ACK bằng monotonic clock, còn server commit time vẫn là UTC authoritative. Không sửa device reported time thành server time.

### 18.11. Nhánh J — monotonic latency trong một process

**Đề:** Android monotonic start `145000ms` và ACK `147450ms`. Tính duration; device wall clock nhảy lùi một giờ giữa chừng có ảnh hưởng không?

**Tự đối chiếu:**

\[
147450-145000=2450\ \mathrm{ms}=2{,}45\ \mathrm{s}.
\]

Đây là elapsed duration trong phạm vi source, không thay đổi khi wall clock nhảy. Không dùng 145000 làm Unix milliseconds hoặc cộng với 01:30Z để ra server commit time.

### 18.12. Nhánh K — đổi tài khoản khi ACK về muộn

**Đề:** `ACCOUNT-A` gửi `OP-318`, user chuyển sang `ACCOUNT-B` trước khi receipt có `committedAtUtc=01:30Z` đến. Có được hiển thị “đã đồng bộ 08:30” trên màn hình note của B không?

**Tự đối chiếu:** **Không.** Response thuộc owner A; client phải validate owner/session generation, không cập nhật DB/UI/account B. Việc parse UTC đúng không thay yêu cầu phân quyền. Nếu A còn pending, reconcile trong owner scope A theo policy khi được phép, không leak content/metadata sang B.

### 18.13. Nhánh L — day-only field và timezone change

**Đề:** User nhập “ngày kiểm tra 29/03/2026” không có giờ, rồi mở app ở New York. Nếu backend lưu `2026-03-29T00:00:00Z` thay date-only, UI có thể bị gì?

**Tự đối chiếu:** `00:00Z` tương ứng **20:00 ngày 28/03/2026** ở New York (EDT, UTC−4). Nếu UI convert instant sang local date, sẽ hiện **28/03**, trái ngày kinh doanh user chọn. Đúng là lưu **LocalDate 2026-03-29**; nếu sau này cần một instant giao deadline, phải có zone+time/policy bổ sung chứ không ngầm gán UTC midnight.

### 18.14. Phiếu đáp án và chứng cứ

```text
EXERCISE: TZ-318 / branch [A-L]
SYNTHETIC_DATA: YES

INPUT:
  business intent: fixed instant / local date / local schedule
  owner/account: [...]
  UTC instant or local date/time + zone ID: [...]
  locale (only if formatting): [...]
  time source/clock confidence: [...]

EXPECTED:
  parsed Instant (if available): [...]
  local date/time/offset: [...]
  DST classification: UNIQUE / GAP / OVERLAP / NOT_APPLICABLE
  UTC day bounds/recurrence occurrence: [...]
  sync/receipt state: [...]
  ambiguity/uncertainty: [...]

EVIDENCE:
  source contract/TZDB version/toolchain: [...]
  automated test run ID: NOT_RUN in this lesson
  actual device/build: NOT_RUN
  actual server/API: NOT_RUN
  privacy/owner-scope verified in integration: NOT_RUN

CONCLUSION:
  correct conversion and limitation: [...]
  next action if clock/zone cannot be trusted: [...]
```

**Cách chấm đề nghị (10 điểm):** đúng loại dữ liệu (2), đúng phép chuyển đổi/interval/DST (3), không trộn client/server clocks (2), phân quyền/lịch và xử lý lỗi rõ (2), không bịa việc đã test hay dữ liệu thật (1). Một câu trả lời “không thể xác định” có lý do khi thiếu zone/policy **đúng hơn** một giá trị timestamp được đoán.

## 19. Ma trận 80 ca kiểm thử thời gian và múi giờ

Các mã **`TZT-01…TZT-80`** là **thiết kế kiểm thử, chưa thực thi**. Để chạy thật, cần ghi target Android/iOS/toolchain, TZDB version/runtime, backend API/schema, device zone/locale, input/expected/observed, run ID và evidence. Với tests cần server, dùng service/test data được phép, không đưa thông tin cá nhân vào logs.

Ký hiệu kết quả:

- **PASS:** có execution thực + evidence khớp expected.
- **FAIL:** có execution thực + evidence trái expected.
- **NOT_RUN:** mới có thiết kế, chưa thực thi (**tình trạng mặc định của các rows dưới đây**).
- **BLOCKED:** thiếu môi trường/permissions/TZDB data/API.
- **N/A:** một nền tảng/tính năng không áp dụng, ghi lý do và reviewer.

Không đánh PASS chỉ vì bảng có expected result hoặc snippet Kotlin/Swift trông hợp lệ. Unit test không chứng minh notification OS đã deliver đúng giờ; server-mock pass không chứng minh data isolation trên production.

### 19.1. Timestamp serialization và khái niệm domain (TZT-01…TZT-16)

| Mã | Input/tình huống | Expected result | Lớp |
|---|---|---|---|
| **TZT-01** | Parse `2026-03-29T01:30:00Z` | Một UTC instant hợp lệ | Parser |
| **TZT-02** | Parse `2026-03-29T01:30:00.250Z` | Fractional precision theo API contract | Parser |
| **TZT-03** | Nhận offset `+00:00` cho cùng thời điểm | Normalize về instant tương ứng nếu API cho phép | Parser |
| **TZT-04** | String `2026-03-29 01:30` không offset | Reject/legacy adapter, không assume device zone | Contract |
| **TZT-05** | String `29/03/2026 01:30` gửi trong UTC field | Invalid, không locale-guess | Contract |
| **TZT-06** | Epoch seconds `1774747800` | 2026-03-29T01:30:00Z | Unit |
| **TZT-07** | Epoch milliseconds `1774747800000` | Cùng instant, không nhầm với seconds | Unit |
| **TZT-08** | Epoch nanoseconds vượt numeric safe precision | Dùng phù hợp contract integer/string, không silently round | Precision |
| **TZT-09** | LocalDate `2026-03-29` chưa có giờ/zone | Không tự tạo `00:00Z` | Domain |
| **TZT-10** | LocalTime `09:00` cho recurring schedule | Không biểu diễn bằng một instant cố định | Domain |
| **TZT-11** | Invalid zone `Mars/Space` | Validation error, không fallback âm thầm | TZDB |
| **TZT-12** | Dùng `CST` làm zone identifier | Từ chối ambiguous name hoặc yêu cầu IANA | Time zone |
| **TZT-13** | `Locale(vi-VN)` khi zone New York | Hiển thị theo locale VN nhưng offset New York | Localization |
| **TZT-14** | Server field `committedAtUtc` thiếu | Missing/error theo receipt contract, không Date.now() | Safety |
| **TZT-15** | Parse `2026-02-30` date-only | Reject invalid date | Validation |
| **TZT-16** | Legacy local timestamp không biết zone | `UNKNOWN/REVIEW`, không bịa UTC instant | Migration |

### 19.2. Conversion Android/iOS và thay đổi device zone (TZT-17…TZT-32)

| Mã | Input/tình huống | Expected result | Lớp |
|---|---|---|---|
| **TZT-17** | 01:30Z → `Asia/Ho_Chi_Minh` | 29/03/2026 08:30 +07 | Kotlin/java.time |
| **TZT-18** | 01:30Z → `Europe/Paris` | 29/03/2026 03:30 +02 | Kotlin/java.time |
| **TZT-19** | 01:30Z → `America/New_York` | 28/03/2026 21:30 −04 | Kotlin/java.time |
| **TZT-20** | ZonedDateTime → Instant round-trip | Giữ nguyên 01:30Z | Round-trip |
| **TZT-21** | iOS `ISO8601DateFormatter` UTC Z | Parse thành cùng Date instant | Swift |
| **TZT-22** | iOS parse fractional/non-fractional API timestamps | Options validated, không auto Date() | Swift |
| **TZT-23** | iOS Calendar components New York | Day=28, hour=21, minute=30 | Swift |
| **TZT-24** | Swift locale `vi_VN`, zone Paris | Calendar components vẫn giờ Paris | Swift/i18n |
| **TZT-25** | Device zone VN→Paris trong foreground | DEVICE_AUTO reformat, canonical instant giữ nguyên | Lifecycle |
| **TZT-26** | Device zone VN→Paris khi app bị kill | On next resume re-read zone and update labels | Lifecycle |
| **TZT-27** | SITE_FIXED Paris, device chuyển New York | Lịch site vẫn Paris | Policy |
| **TZT-28** | ACCOUNT_FIXED của A→B khác zone | Time labels theo B, A data không rò | Security |
| **TZT-29** | Device locale en-US→vi-VN không đổi zone | Chỉ presentation text đổi, instant/date components zone giữ | Locale |
| **TZT-30** | Reuse formatter cache sau zone change | Formatter invalidated hoặc key gồm zone+locale | Cache |
| **TZT-31** | Android API cũ cần java.time desugaring | Build/runtime support config rõ, không crash do missing API | Compatibility |
| **TZT-32** | Same server instant Android/iOS | Same local calendar components for same zone/calendar rules | Cross-platform |

### 19.3. DST, local-day ranges và recurrence (TZT-33…TZT-48)

| Mã | Input/tình huống | Expected result | Lớp |
|---|---|---|---|
| **TZT-33** | Paris `2026-03-29 02:30` | GAP, không instant hợp lệ | DST |
| **TZT-34** | Spring transition `00:59:59Z` | Paris 01:59:59 +01 | DST |
| **TZT-35** | Spring transition `01:00:00Z` | Paris 03:00:00 +02 | DST |
| **TZT-36** | Paris `2026-10-25 02:30` | OVERLAP, hai offsets +02/+01 | DST |
| **TZT-37** | Overlap earlier offset | 2026-10-25T00:30:00Z | DST |
| **TZT-38** | Overlap later offset | 2026-10-25T01:30:00Z | DST |
| **TZT-39** | UI chọn overlap nhưng không có policy | Block/ask; không auto default vô thông báo | UX |
| **TZT-40** | UI chọn spring gap 02:30 | Error/shift/skip theo explicit product policy | UX |
| **TZT-41** | VN local day 29/03 start | 2026-03-28T17:00:00Z | Date range |
| **TZT-42** | VN local day 29/03 end exclusive | 2026-03-29T17:00:00Z | Date range |
| **TZT-43** | Paris local day 29/03 start/end | Mar28 23:00Z → Mar29 22:00Z | Date range |
| **TZT-44** | Paris spring local day duration | 82.800s, 23h, không 86.400s | Date range |
| **TZT-45** | Paris fall local day start/end | Oct24 22:00Z → Oct25 23:00Z | Date range |
| **TZT-46** | Paris fall local day duration | 90.000s, 25h | Date range |
| **TZT-47** | Paris daily 09:00 Mar28→Mar29 | 08:00Z→07:00Z hôm sau, 23h elapsed | Recurrence |
| **TZT-48** | Paris daily 09:00 Mar29→Mar30 | 07:00Z→07:00Z hôm sau, 24h elapsed | Recurrence |

### 19.4. Offline, skew, sync receipt, background và scheduler (TZT-49…TZT-64)

| Mã | Input/tình huống | Expected result | Lớp |
|---|---|---|---|
| **TZT-49** | Device clock fast +7min, reports 01:25Z | Client timestamp provisional, not server authoritative | Clock |
| **TZT-50** | True creation 01:18Z, commit 01:30Z | Elapsed true 12min in fixture; 5min apparent not valid | Clock |
| **TZT-51** | Monotonic start 145000ms, ACK 147450ms | 2450ms duration independent of wall-clock edit | Performance |
| **TZT-52** | Device wall clock jumps back one hour during request | Monotonic duration unaffected; UTC event parsing unchanged | Time |
| **TZT-53** | Client mistakenly sends monotonic ticks as UTC | Schema reject, not a valid committedAt | Contract |
| **TZT-54** | Offline draft created one day before sync | Created/committed timestamps remain separate | Offline |
| **TZT-55** | Server 202 accepted, no final receipt | `PENDING/ACCEPTED`, not `SYNCED` | API |
| **TZT-56** | Server commits OP-318, ACK packet lost | Retry/reconcile idempotently, same committedAt | Reliability |
| **TZT-57** | Local DB fails before persisting ACK | UI not falsely SYNCED; later reconcile | Persistence |
| **TZT-58** | User A→B before response A returns | Owner/session fencing, no A receipt in B | Security |
| **TZT-59** | Device zone changes while outbox pending | Canonical instant/op unchanged, labels reformat | Offline |
| **TZT-60** | Client tries to set `committedAtUtc` itself | Server authority, reject/ignore and audit | Security |
| **TZT-61** | Same revision, two server timestamps rounded to second | Use server revision/sequence for conflict ordering | Consistency |
| **TZT-62** | Device clock ahead 7m and token expiry | Server authorizes; client skew only UX estimate | Auth |
| **TZT-63** | WorkManager/BGTask scheduling delayed by OS | Do not claim exact execution/notification delivery | Background |
| **TZT-64** | Daily Paris 09:00 rule after DST update | Recalculate future occurrence with TZDB, no 86400 loop | Recurrence |

### 19.5. Localized UI, privacy, lifecycle, release và cross-platform (TZT-65…TZT-80)

| Mã | Input/tình huống | Expected result | Lớp |
|---|---|---|---|
| **TZT-65** | Date-only 29/03 converted to 00:00Z and shown NY | Catch bug 28/03; preserve LocalDate | Forms |
| **TZT-66** | Form `2026-02-30` hoặc `25:00` | Validation rejects, no normalization silently | Forms |
| **TZT-67** | Formatter displays date without zone at ambiguous time | Add explicit zone/offset confirmation where needed | UX |
| **TZT-68** | UI “Today” in Paris vs New York for same instant | Different local grouping allowed by zone policy | Localization |
| **TZT-69** | Site date filter SQL end includes next midnight | Reject inclusive end; use half-open | Query |
| **TZT-70** | Cache key missing zone on site-filtered notes | Invalidate/segregate cache by zone/owner | Cache |
| **TZT-71** | User swaps locale en-US↔vi-VN | Format changes; canonical data unchanged | Locale |
| **TZT-72** | iOS Calendar.dateInterval for Paris DST day | 23h/25h per fixture; not fixed day duration | iOS |
| **TZT-73** | SQL TIMESTAMPTZ in session with different zone | Same instant even if query text display differs | Database |
| **TZT-74** | Legacy timestamp lacks zone | Flag UNKNOWN, do not invent history | Migration |
| **TZT-75** | TZDB newer on backend than old mobile | Flag mismatch/reconcile future schedule, preserve past | Compatibility |
| **TZT-76** | App activity timestamps carry GPS/note/token in telemetry | Privacy gate FAIL; minimize fields | Privacy |
| **TZT-77** | Post-release spike INVALID_INSTANT_FORMAT on V1 | Alert contract regression and investigate app build | Monitoring |
| **TZT-78** | Account B opens A's cached time metadata | Owner isolation, not just reformat with B zone | Security |
| **TZT-79** | Same UTC server receipt on Android and iOS | Equivalent civil fields with same zone/TZDB, UI format may differ | Cross-platform |
| **TZT-80** | Exercise branches A–L are synthetic and independent | Do not combine mismatched clocks, dates, or claim real tests | Exercise |

### 19.6. Chọn tầng kiểm thử cho đúng câu hỏi

| Tầng | Ví dụ | Chứng minh được | Chưa chứng minh |
|---|---|---|---|
| Pure unit | Instant⇄zone, gap/overlap classification, UTC local-day range | Logic và arithmetic của TZDB runtime trong test | UI text/OS scheduling trên thiết bị thật |
| Serialization contract | ISO Z, offsets, epoch seconds vs millis, invalid fields | Parser và API schema adapters | Server đã commit thật |
| Backend integration | Server UTC receipt/idempotency/revision/authorized query | Transaction/receipt theo fixture | Client UI đã hiển thị đúng |
| Android device UI | Zone change, date picker, Compose/view labels, notifications | Android behavior cụ thể/permissions | Mọi OEM, device settings, TZDB versions |
| iOS device UI | Calendar/TimeZone/locale, SwiftUI/UIKit, notification behavior | iOS behavior theo build/OS test | Thông báo chắc đến với mọi user |
| Offline/reliability | Process death, clock skew, reconnect, account switch | Safe local state/reconciliation trong test | Network luôn có sẵn ở production |
| Cross-platform | Same instant, identical site policy, two clients | Domain consistency trong phạm vi TZDB kiểm | Tương lai rules không bao giờ đổi |
| Post-release observability | Invalid timestamp counts, reminders overdue, support reports | Evidence trong population được quan sát | Source không lỗi và mọi users gửi data |

Test có thể giả định mock server response `2026-03-29T01:30Z` và pass, nhưng **không** xác nhận PostgreSQL/production server trả đúng sau retry. Cần contract/integration tests riêng. Ngược lại, backend round-trip chính xác không chứng minh người dùng nhìn thấy đúng giờ nếu formatter dùng zone sai.

### 19.7. Tổ chức dữ liệu test

Nên có một bộ synthetic facts bất biến:

```text
Fixture TZ-318:
  source instant UTC = 2026-03-29T01:30:00Z
  Unix seconds      = 1774747800
  VN display        = 2026-03-29 08:30 +07
  Paris display     = 2026-03-29 03:30 +02
  NewYork display   = 2026-03-28 21:30 -04

Spring Paris local day 2026-03-29:
  [2026-03-28T23:00Z, 2026-03-29T22:00Z), 23h
  02:30 local = GAP

Fall Paris local day 2026-10-25:
  [2026-10-24T22:00Z, 2026-10-25T23:00Z), 25h
  02:30 local = 00:30Z earlier OR 01:30Z later

Daily 09:00 Paris:
  Mar28 -> 08:00Z, Mar29 -> 07:00Z, Mar30 -> 07:00Z

Clock skew:
  deviceReportedCreation=01:25Z, actual=01:18Z
  committedAt=01:30Z
  monotonic duration=2450ms
```

Hãy luôn gắn timezone library/runtime version khi test, để khi TZDB thay đổi có thể phân biệt **rule update hợp lệ** với regression. Không thay source facts sau khi test fail nếu chưa xác minh với nguồn timezone hiện hành và chính sách sản phẩm.

## 20. Checklist triển khai từ API đến màn hình và release

### 20.1. Thiết kế hợp đồng domain và API

- [ ] Mỗi field thời gian có tên/kiểu rõ: instant, local date, local time, local date-time hay schedule.
- [ ] Server commit timestamp được gán bằng nguồn clock có thẩm quyền, kèm revision/operation receipt.
- [ ] ISO timestamps có Z/offset theo contract; không accept chuỗi locale mơ hồ.
- [ ] Nếu API dùng epoch, tên field nói rõ seconds/milliseconds/microseconds và có unit tests.
- [ ] LocalDate không được ép thành UTC midnight nếu business chỉ cần ngày.
- [ ] Schedule tái diễn lưu local wall time, IANA zone, recurrence và DST resolution policy.
- [ ] Khi user nhập overlap/gap, UI/domain có cách xử lý có thể giải thích.
- [ ] Server validate time zone ID và rule/source; không tin client zone làm authorization.
- [ ] Sửa API legacy thiếu zone bằng migration/uncertainty, không đoán theo locale.
- [ ] Chính sách account zone/site zone/device zone được mô tả và dùng nhất quán.
- [ ] Khi API trả 202, client không tự có final `committedAtUtc`.
- [ ] Receipt sau retry idempotent trả same operation/revision/commit semantics.
- [ ] DB timestamp vs timezone ID cho recurrence được tách rõ.
- [ ] Data precision/audit semantics được document, không tuyên bố nanosecond nếu chỉ có second.
- [ ] Schema/server backward compatibility với Android/iOS builds còn được dùng.

### 20.2. Android/Kotlin

- [ ] Dùng `java.time.Instant/ZoneId/ZonedDateTime/LocalDate` theo đúng mục đích.
- [ ] Project có java.time runtime/desugaring support phù hợp minSdk.
- [ ] `Instant.parse`/adapter reject malformed server timestamps.
- [ ] Display formatter nhận explicit zone và locale, không dùng locale để suy zone.
- [ ] DeviceAuto re-read zone khi app foreground, handling time/date change hợp lý.
- [ ] SITE_FIXED không đổi zone khi thiết bị đi du lịch.
- [ ] DATE filter dùng UTC start/end từ local-day boundaries, không 86.400s cứng.
- [ ] Check `ZoneRules.getValidOffsets` cho user-entered local time nhạy cảm.
- [ ] UI hiển thị DST gap/overlap choice một cách rõ ràng.
- [ ] Dùng injectable `Clock` cho tests.
- [ ] Dùng monotonic elapsedRealtime family đúng semantics khi đo durations.
- [ ] Không dùng wall-clock device làm security expiry/commit time.
- [ ] Compose/Views reformat text khi zone/locale/account policy thay đổi.
- [ ] Reminder logic không dùng `periodicWork=24h` để giả fixed wall-clock DST.
- [ ] WorkManager/AlarmManager usage tuân permissions/scheduling constraints OS.
- [ ] Test timezone change trên device mà không ghi ảnh/notes thật.

### 20.3. iOS/Swift

- [ ] Foundation `Date` được hiểu là instant; không coi là local date string.
- [ ] `ISO8601DateFormatter` test timestamp Z/offset/fraction theo API schema.
- [ ] `DateFormatter` và `Calendar` nhận zone/locale cụ thể theo policy.
- [ ] `TimeZone(identifier:)` được validate.
- [ ] Không dùng một `DatePicker` `Date` mặc định khi business chọn site wall-clock.
- [ ] Date components cho gap/overlap được phân loại/giải policy.
- [ ] `Calendar.dateInterval(of:.day,for:)` hoặc tương đương tính đúng ngày DST.
- [ ] Locale/zone changes được phản ánh khi scene active, formatter cache invalidated.
- [ ] Đồng hồ monotonic dùng cho durations, `Date()` wall-clock không phải nguồn an ninh.
- [ ] UNCalendarNotificationTrigger/UNUserNotificationCenter permissions và DST behavior được test.
- [ ] Background tasks không được mô tả như chạy chính xác từng phút.
- [ ] Owner/context của URLSession background completion được fencing.
- [ ] iOS Date/TimeZone/calendar tests chạy trên target iOS versions.
- [ ] SwiftUI/UIKit accessibility labels có zone/context khi cần.

### 20.4. Backend, offline, sync và bảo mật

- [ ] `serverCommittedAtUtc` lưu cùng revision và note owner.
- [ ] `deviceReportedCreatedAtUtc` có nhãn provisional nếu dùng.
- [ ] Không overwrite `committedAtUtc` bằng client retry/current device time.
- [ ] Server status 202 vs final receipt có state machine rõ.
- [ ] Outbox local được persist trước request; idempotency across retries/process death.
- [ ] ACK được ghi trong transaction, UI SYNCED sau local commit.
- [ ] Clock skew không làm mất draft, thay owner hoặc kéo dài auth expiry.
- [ ] Logout/switch A→B invalidate owner-scoped temporal caches/requests.
- [ ] Timestamp parser failures/invalid zone IDs có safe error handling, không fallback Date.now().
- [ ] UTC range query có half-open semantics; account/site filter authorized.
- [ ] Conflict resolution dùng revision/ordering, không dùng device clock alone.
- [ ] Reconcile time-zone changes cho future schedule occurrences, tránh duplicates.
- [ ] Audit giữ canonical instants và metadata/source confidence.
- [ ] Không gửi token, note body, ảnh, GPS chính xác trong telemetry.
- [ ] Local date-only field không bị shift khi device zone change.

### 20.5. Trước khi phát hành nâng cấp time library

- [ ] Re-run fixed TZ-318 and unit tests trên backend/Android/iOS toolchains.
- [ ] VN 08:30, Paris 03:30, NY 28/03 21:30 từ UTC 01:30Z.
- [ ] Epoch seconds=1774747800 và milliseconds=1774747800000.
- [ ] Paris spring gap 29/03 02:30 bị nhận diện, không silently accepted.
- [ ] Paris fall overlap 25/10 02:30 có đúng hai instants.
- [ ] Paris local-day 29/03 dài 23h, 25/10 dài 25h.
- [ ] UTC date ranges dùng endExclusive, note chính xác tại boundary không double count.
- [ ] Site daily 09:00 Paris qua DST giữ 09:00 local, UTC shift 1h.
- [ ] Date-only 29/03 vẫn là 29/03 khi UI zone NY.
- [ ] Device zone change/locale change/account switch test.
- [ ] Reminder scheduling/delivery tests phân biệt policy vs actual OS behavior.
- [ ] Offline draft/ACK lost/server receipt/app process death test.
- [ ] API invalid/malformed/legacy timestamps xử lý có provenance.
- [ ] Các DST tests dựa TZDB version đã xác minh, không chỉ một simulator.
- [ ] Missing coverage/hardware/permission được báo NOT_RUN/BLOCKED, không tự PASS.
- [ ] Release artifact có exact app build IDs và notes về timezone library/TZDB changes.

### 20.6. Cách kiểm một timestamp trước khi viết tài liệu hỗ trợ

```text
FIELD: committedAtUtc
RAW VALUE: 2026-03-29T01:30:00Z
TYPE: server-authoritative Instant
SOURCE: server receipt OP-318 rev91 (synthetic)
DISPLAY ZONE: Europe/Paris
OFFSET AT INSTANT: +02:00
LOCALE: vi-VN
RESULTING CIVIL TIME: 2026-03-29 03:30
USER DISPLAY TEXT: localized according to formatter
USER ACCOUNT SCOPE: ACCOUNT-A
SOURCE CLOCK CONFIDENCE: SERVER_IN_FIXTURE
TZDB VERSION IN ACTUAL TEST: NOT_RUN
```

Không đổi RAW UTC value để khớp locale, không dùng sự khác nhau về nhãn 03:30/08:30 để kết luận dữ liệu “được tạo hai lần”. Trong tài liệu hỗ trợ, kết quả format phải có time zone context nếu người nhận ở nhiều quốc gia.

## 21. Những sai lầm thường gặp và hướng sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Lưu `2026-03-29 08:30` không có zone/offset | Không biết instant, có thể parse sai sau travel | Lưu UTC instant hoặc local+zone tùy ngữ nghĩa |
| Đổi timestamp UTC thành local text rồi persist | Source of truth phụ thuộc locale/device | Persist Instant, format ở presentation |
| Đổi UTC bằng cách cộng `+7` cố định cho mọi users | Sai Paris/New York và DST | IANA zone conversion at instant |
| Coi `+01:00` = `Europe/Paris` | Sai sau spring-forward | Lưu IANA zone ID cho lịch |
| Dùng `vi-VN` làm time zone | Locale không quyết định nơi sống | Separate zone & locale |
| Lấy server deployment zone làm UI zone | Users thấy giờ cloud region | Viewer/site policy |
| Parse `29/03/2026` theo US locale | Đảo ngày/tháng, lỗi silent | ISO canonical input hoặc explicit locale |
| Parse timestamp thiếu Z bằng timezone máy | Cùng server data ra instants khác ở các máy | Strict UTC/offset contract |
| Epoch seconds coi là milliseconds | Về năm 1970 | Explicit units & tests |
| Epoch nanoseconds vào floating point precision thấp | Mất phần thời gian | Integer/string precision contract |
| Lưu LocalDate thành `00:00Z` | Date-only bị đổi sang hôm trước tại NY | Giữ LocalDate |
| Dùng `Date()` sau parse fail | Data corruption thành “giờ hiện tại” giả | Validation error/provenance |
| Dùng `LocalDateTime.atZone` không kiểm DST | Gap/overlap bị auto resolve | Check ZoneRules/explicit policy |
| Chọn 29/03 02:30 Paris và báo lịch thành công | Giờ không tồn tại | Reject/shift/skip được giải thích |
| Chỉ lưu 25/10 02:30 Paris | Không biết occurrence nào | Offset/instant/disambiguation |
| Mỗi ngày luôn 86.400s | Sai ngày DST 23/25h | Calendar day boundaries zone-aware |
| Recurrence `previous+86400s` | Nhắc lệch giờ sau DST | Resolve next local date/time by zone |
| Lấy `DatePicker Date` như site instant | Local picker dùng zone máy | Calendar zone policy + roundtrip |
| Dùng UTC 00:00→00:00 cho “hôm nay VN” | Nhóm nhầm ngày | Local day→UTC interval |
| `<= endUtc` | Midnight event bị đếm 2 ngày | Half-open interval |
| UI group Paris, backend filter VN | Màn hình trống/sai note | Shared explicit zone policy |
| Cache date text không invalidation | Travel vẫn thấy giờ cũ | Reformat on zone/locale changes |
| Tin OS broadcast luôn tới app đã kill | UI stale sau resume | Refresh lifecycle + event observation |
| Device wall-clock dùng tính latency | Clock edit gây âm/khổng lồ | Monotonic elapsed |
| Monotonic tick gửi làm Unix time | Server hiểu sai UTC | Separate time sources |
| Trust client clock for expiry/auth | User chỉnh giờ bypass rule | Server-side authorization/expiry |
| Server commit lấy `deviceCreatedAt` | Audit và conflict sai | Authoritative server timestamp |
| HTTP 202 gán SYNCED | Chưa commit | Wait/reconcile final server receipt |
| ACK timeout suy chắc chưa commit | Retry tạo duplicate | Stable idempotency, receipt query |
| Retry tạo committedAt mới | Sự kiện gốc bị đổi lịch sử | Same operation/result receipt |
| Conflict resolution theo clock client | Skew có thể overwrite đúng note | Server revision/causal order |
| A logout, response A vào B | Data breach | Owner/session generation fencing |
| Notification OS đúng giờ tuyệt đối | OS may defer/permission denied | Explicit delivery uncertainty |
| User travel làm đổi site wall-clock schedule | Lịch công trường lệch | SITE_FIXED zone |
| Đổi TZDB mà không kiểm next occurrence | Future schedule sai | Recalculate and audit |
| Lưu abbreviation `CST` làm zone | Nhiều nghĩa | IANA ID |
| Quá tin formatted string ở test | iOS/Android locale khác dấu câu | Assert instant/components, UI local QA |
| Đếm same local 02:30 = same event | Fall overlap có 2 instants | UTC+offset/operation ID |
| Thu mọi device zone+GPS+note IDs | Privacy leakage | Minimal telemetry and permissions |
| “App release fixed” dù tests chưa chạy | False release readiness | NOT_RUN/BLOCKED, proper QA |

### 21.1. Vì sao có lúc “giờ 08:30 trên máy” là đúng nhưng số ghi chú hôm nay sai?

Formatter có thể đúng `08:30 +07` nhưng query group vẫn dùng `UTC midnight`. Hai phần phải cùng **zone policy**. Kiểm:

1. Raw instant trong DB.
2. Display zone/locale của màn hình.
3. Local day được user chọn.
4. Start/end UTC tính từ local day.
5. Backend WHERE account scope + UTC boundaries.
6. Cache key và timezone change invalidation.

Không sửa formatter để bù cho SQL sai. Cùng nguyên nhân có thể tạo “sáng nay” text đúng mà note bị đưa vào danh sách “hôm qua”.

### 21.2. Vì sao timezone không giúp sửa đồng hồ thiết bị?

Offset `+07:00` giải quyết **khác biệt giờ tường giữa vùng**. Nếu clock trên máy chạy nhanh 7 phút, nó vẫn chạy nhanh sau khi chuyển UTC. Trong fixture, device báo 01:25Z nhưng true time là 01:18Z, nên apparent device→server time difference 5 phút khác true elapsed 12 phút. Không tính latency bằng trừ UTC client/server nếu chưa biết skew, nhất là khi offline.

### 21.3. Vì sao “đúng giờ Paris” không chỉ là cộng DST?

Paris có lịch sử và tương lai rules trong IANA TZDB; offset là hàm theo **instant**. Với local time lịch:

- Cần ngày để biết offset.
- Cần xử lý gap/overlap.
- Cần biết lịch có lặp theo local wall-clock hay UTC.
- Cần chính sách khi TZDB thay đổi.
- Cần biết user muốn site zone hay device zone.

Một phép cộng +1h/+2h hardcode hoặc cố tìm DST bằng “tháng 3 đến tháng 10” sẽ sai ở ngày chuyển, vùng khác hoặc khi nhà nước đổi luật.

### 21.4. Vì sao giữ cả zone ID và resolved instant?

Khi tạo một appointment cụ thể ở Paris 25/10 02:30:

- **Resolved UTC instant** bảo toàn occurrence đã chọn ngay cả khi UI ở zone khác.
- **Local date/time + Europe/Paris + policy** bảo toàn **ý định lịch** và cho phép audit/điều chỉnh theo quy định tương lai nếu user muốn.
- Chỉ lưu resolved instant có thể đủ cho one-off absolute alarm, nhưng sẽ mất ý định “02:30 site time” khi người dùng sửa schedule.
- Chỉ lưu zone+local thiếu DST choice không đủ cho overlap.

Không có một representation tối giản phục vụ mọi use case; chọn theo ý nghĩa nghiệp vụ và retention/privacy.

### 21.5. Khi hai client dùng TZDB khác nhau

Không ép Java/Kotlin và Swift chắc chắn có cùng timezone rules vì cùng IANA ID. Nếu nhà nước thay quy định, một máy chưa cập nhật OS có thể resolve future schedule khác server. Trong hệ thống safety-critical, backend nên đưa authoritative resolved occurrences và kiểm version/mismatch; trong app offline, hiển thị cảnh báo “lịch đang chờ đồng bộ” khi chưa thể đảm bảo kết quả. Không tự sửa server history khi TZDB của client thay đổi.

## 22. Trường hợp nâng cao và lựa chọn đa nền tảng

### 22.1. Flutter, React Native và Kotlin Multiplatform

| Công nghệ | Thời gian trong code dùng chung | Vẫn phải xác minh ở platform |
|---|---|---|
| **Flutter/Dart** | DateTime/UTC, package time zone/TZDB khi cần wall-clock recurrence | Android/iOS lifecycle, Intl locale, local notifications, TZDB availability |
| **React Native/JS/TS** | ISO UTC strings, epoch ms, temporal/timezone library phù hợp | JS engine parsing, 53-bit precision, native DatePicker/notification, OS zone changes |
| **Kotlin Multiplatform** | Business model UTC instant/local schedule, shared clock abstraction nếu có | Android java.time/desugaring, iOS Foundation/interop, native scheduling |
| **Android native** | Kotlin/java.time domain | WorkManager/AlarmManager, Android Settings timezone broadcasts/reopen |
| **iOS native** | Swift/Foundation domain | Calendar/TimeZone/UNCalendarNotificationTrigger, scene lifecycle |

Không quyết định framework đa nền tảng chỉ vì có `DateTime`: phần khó là **time zone rules, schedule semantics, lifecycle/notification constraints, offline clock confidence, timezone UI và API compatibility**. App chạy trên hai OS vẫn cần test device behavior riêng. Một shared ISO parser tốt không chứng minh native notification sẽ gửi đúng lúc DST.

### 22.2. JavaScript Date và chuỗi local thiếu zone

Trong môi trường JS/React Native:

- ISO string có `Z` là UTC instant, nên parse theo contract.
- Chuỗi local không zone có thể bị hiểu theo runtime/system local hoặc không portable giữa parser implementations; tránh.
- `Date`/epoch millisecond là instant-based view; không đủ biểu diễn recurring wall clock với IANA zone.
- Khi làm lịch, dùng thư viện temporal/timezone được bảo trì và kiểm TZDB/rule updates.
- Nanosecond epoch có thể vượt safe integer range của JS Number; cần kiểu/representation phù hợp.
- Dùng locale formatting theo zone explicit, không dựa device locale tự suy time zone.

Không dùng `new Date("25/10/2026 02:30")` mà kỳ vọng mọi runtime hiểu Paris DST overlap như nhau.

### 22.3. iOS/Android native code bên trong Flutter/React Native

Một app đa nền tảng có thể chọn date/time picker bằng widget framework nhưng native plugin đặt notification. Nếu shared layer tính `2026-03-29 09:00 Paris` và native layer tiếp tục **đổi UTC instant theo device zone**, reminder có thể bị shift hai lần. Contract giữa shared/native nên rõ:

```text
Input type A:
  AbsoluteOccurrence(utcInstant, occurrenceId)

Input type B:
  WallClockSchedule(localDate, localTime, ianaZoneId, dstPolicy)

Native scheduler must know which input it receives.
Do not infer from a formatted string.
```

Shared app code cần unit tests; native plugin cần device integration tests. Khi phiên bản plugin thay đổi, kiểm lại DST and timezone change, không chỉ smoke test “notification đến sau 5 giây”.

### 22.4. Đổi giữa lịch Gregorian, lịch địa phương và ISO week

Một số ngôn ngữ/khu vực dùng hệ lịch khác. Với backend note timestamps, instant UTC vẫn độc lập calendar; với ngày nghiệp vụ, domain phải quyết định:

- Nếu site calendar Gregorian, lưu date-only theo Gregorian và cho phép UI format theo locale.
- Nếu business dựa hệ lịch địa phương cụ thể, lưu calendar identifier và chuyển đổi được xác minh.
- Nếu báo cáo theo tuần, ISO week có quy tắc tuần bắt đầu khác locale.
- Time zone ảnh hưởng ranh giới ngày, calendar system ảnh hưởng cách gọi năm/tháng/tuần.

Không suy `yyyy-MM-dd` tự biểu diễn mọi hệ lịch mà không có contract. Cũng không trừ 365 ngày để “một năm trước” nếu nghiệp vụ đòi calendar year với leap day.

### 22.5. Leap day và phép cộng ngày

Năm 2028 có ngày 29/02; một lịch “hằng năm ngày 29/02” cần policy khi năm không nhuận (bỏ occurrence, chuyển 28/02, chuyển 01/03...). Đây là dạng **invalid local calendar occurrence** tương tự tinh thần DST gap nhưng nguyên nhân khác. Không tự cộng `365×86400s` để tính annual recurrence, hoặc ép 29/02 thành 01/03 mà không hỏi yêu cầu.

### 22.6. Leap seconds, Unix epoch và độ chính xác

Các API POSIX/Unix epoch phổ biến không nhất thiết biểu diễn leap second `23:59:60` như một giây riêng; một số hệ thống smear time hoặc có clock/source semantics khác. Bài chọn UTC timestamps đến giây/millisecond theo contract bình thường, **không giả** client/server có hỗ trợ riêng leap seconds hay đủ chính xác cho khoa học/định vị. Nếu nghiệp vụ đòi timekeeping cực chính xác, cần một time scale/clock synchronization design chuyên ngành, không mở rộng `java.time.Instant`/`Foundation.Date` một cách suy đoán.

### 22.7. Lịch sử thời gian của từng vùng

`Asia/Ho_Chi_Minh` không nên được hiểu là “UTC+07 vĩnh viễn trong mọi năm”, vì dữ liệu lịch sử có thể có quy định offset khác. Nếu ứng dụng xử lý biên bản từ nhiều thập kỷ trước, kiểm TZDB/Calendar cho ngày thực đó, không dùng offset hiện tại để back-convert. Khi nguồn legacy chỉ có date/time địa phương và thiếu zone, có thể **không có một instant duy nhất khôi phục được**.

### 22.8. Lỗi do thiết bị đặt sai năm, không chỉ sai phút

Thiết bị offline có thể bị đặt sai ngày/tháng/năm. Client tạo một draft `deviceCreatedAtUtc` nằm tương lai 15 năm; không nên:

- Cho nó thắng mọi conflict vì timestamp lớn.
- Đổi retention/analytics cohort theo date đó mà không validation.
- Bỏ mất note vì timestamp quá cũ.
- Đánh server response invalid khi source chính là device clock sai.

Dùng server authoritative receipt/revision khi online. Với offline UX, báo “thời gian trên thiết bị có vẻ không chính xác”, giữ content bền vững, tránh tự sửa user timestamp nếu chưa có policy/evidence.

### 22.9. Time zone không thể suy chắc từ GPS, SIM hay IP

GPS/location, SIM quốc gia hoặc IP region có thể gợi vị trí nhưng:

- User có thể đang du lịch, dùng VPN, SIM nước khác hoặc đã chọn zone thủ công.
- Site/business zone có thể không trùng nơi người dùng đứng.
- Quyền vị trí là quyền riêng, không được xin chỉ để format server UTC instant.
- Trên Android/iOS thường có API lấy configured system time zone **không cần GPS**.
- Không thu location chính xác để giải bài toán mà `ZoneId.systemDefault()`/`TimeZone.current` và lựa chọn người dùng đã giải được.

Nếu site zone là trường hợp bắt buộc, hãy lấy từ site configuration có quyền, không suy từ IP.

### 22.10. Time formatting trong accessibility

Một label `“02:30”` ở Paris ngày DST overlap khó hiểu với người dùng dùng screen reader. Có thể cần:

- Nói rõ ngày, zone và occurrence: “02:30 sáng, Paris, giờ mùa hè, lần thứ nhất”.
- Hiển thị UTC offset cùng instant trong audit/confirmation.
- Không chỉ dùng màu khác để phân biệt occurrence.
- Bảo đảm Text Scaling/Dynamic Type/large font không cắt zone label.
- Kiểm 12/24h setting, ngôn ngữ và thứ tự ngày/tháng.
- Không đọc mã IANA `Europe/Paris` như một đoạn khó hiểu nếu có tên vùng thân thiện nhưng vẫn giữ exact ID trong dữ liệu.

Localization là chất lượng UX **và an toàn nghiệp vụ**, nhất là lịch cảnh báo liên quan công việc.

### 22.11. Tự động hóa bài test với fake clock

Đừng thay đồng hồ hệ điều hành của máy CI production để ép test time. Trong unit/domain tests:

```kotlin
import java.time.Clock
import java.time.Instant
import java.time.ZoneOffset

val fakeClock = Clock.fixed(
    Instant.parse("2026-03-29T01:30:00Z"),
    ZoneOffset.UTC
)

check(Instant.now(fakeClock) == Instant.parse("2026-03-29T01:30:00Z"))
```

Với Swift, có thể tạo protocol/closure giả lập `now` và một calendar/zone explicit, hoặc dùng các clock abstractions có sẵn theo toolchain; không ép production code dùng wall-clock mock global. Với integration tests trên thiết bị cần thời gian thực/OS delivery behavior, sử dụng môi trường test riêng, ghi timezone settings và cleanup sau chạy. Test riêng **time calculation** và **scheduler delivery**.

### 22.12. Không tự động chuyển tất cả timestamps sang zone mới trong migration

Một sản phẩm quyết định đổi display default từ DEVICE_AUTO sang SITE_FIXED sau bản cập nhật:

- Server UTC instants không đổi.
- Local date-only fields không đổi.
- Future recurring schedules giữ intended site zone có xác minh.
- Cached formatted text/date groupings cần invalidate.
- Những records thiếu site zone trước đó cần migration review.
- User-visible changes phải được giải thích khi app nâng cấp.

Nếu migration dùng `DateTimeFormatter`/`DateFormatter` để parse lại display text cũ rồi “chuyển” sang instant, có thể làm sai lịch sử một hoặc nhiều giờ. Giữ typed source data và versioned policies.

### 22.13. Giữ kỹ thuật đo và nghiệp vụ độc lập

Một monitoring dashboard có thể muốn nhóm lỗi theo ngày UTC để thống nhất với server; người dùng lại muốn lịch theo ngày Paris. Cả hai đúng nếu tên metric và timezone rõ:

```text
Backend incident window:
  2026-03-29 UTC (00:00Z to next 00:00Z)

Field engineer work day:
  2026-03-29 Europe/Paris
  UTC interval [2026-03-28 23:00Z, 2026-03-29 22:00Z)

These windows are NOT identical.
```

Không so counts mà bỏ qua window; một note ở `2026-03-28T23:30Z` thuộc ngày 28 UTC nhưng **ngày 29 Paris**. Biểu đồ “lỗi tăng ngày 29” có thể lệch khi chuyển giữa dashboard UTC và lịch công trường. Thống nhất window/timezone cùng định nghĩa trước khi đưa ra kết luận.

## 23. Câu hỏi tự kiểm tra

1. Instant UTC khác gì một chuỗi `dd/MM/yyyy HH:mm` do người dùng nhìn thấy?
2. Vì sao `2026-03-29T01:30:00Z` có thể hiển thị hai **ngày lịch khác nhau** ở Việt Nam và New York?
3. LocalDate `2026-03-29` có cần chuyển thành `2026-03-29T00:00Z` để lưu DB không? Khi nào?
4. LocalTime `09:00` có đủ tạo một reminder chính xác trong tương lai không?
5. `Europe/Paris` khác `+01:00` ở những khía cạnh nào?
6. `Locale("vi","VN")` có chứng minh thiết bị đang ở Việt Nam không?
7. Tại sao `CST` không nên là canonical IANA zone ID?
8. Mỗi trường trong API `committedAtUtc`, `deviceReportedCreatedAtUtc`, `scheduledLocalDateTime` cần loại thời gian nào?
9. Tại sao server commit timestamp không nên lấy từ clock điện thoại?
10. Có thể suy “đã sync” chỉ từ HTTP 202 Accepted không?
11. Nếu server đã commit nhưng ACK packet mất, client nên xử lý retry và committed time như thế nào?
12. Epoch seconds và milliseconds của `2026-03-29T01:30:00Z` là bao nhiêu?
13. Vì sao một chuỗi ISO thiếu `Z`/offset không được mặc định là server UTC?
14. Với viewer zone `Asia/Ho_Chi_Minh`, `01:30Z` hiển thị bao nhiêu giờ, ngày nào?
15. Với viewer zone `Europe/Paris` cùng instant, có DST không, offset bao nhiêu?
16. Với viewer zone `America/New_York` cùng instant, local date/hour/minute là gì?
17. Vì sao nên lưu `Instant`/`Date` trong domain và format text ở presentation?
18. Trên Android, `ZoneId.systemDefault()` và `Locale.getDefault()` giải quyết hai việc khác nhau như thế nào?
19. `Instant.parse`/`DateTimeFormatter` và `ISO8601DateFormatter` cần test những dạng timestamp nào?
20. Trên iOS, `Date` có “múi giờ nằm sẵn bên trong” không?
21. Trên iOS, `Calendar.timeZone` và `DateFormatter.timeZone` ảnh hưởng điều gì?
22. Nếu người dùng chọn SITE_FIXED Paris rồi bay tới New York, app nên hiển thị lịch site theo zone nào?
23. Nếu người dùng chọn DEVICE_AUTO, app phải làm gì khi time zone máy đổi lúc app đang background?
24. Khi device chỉ đổi locale mà không đổi zone, canonical UTC timestamp có thay không?
25. Chuyện gì xảy ra lúc 02:30 Paris ngày 29/03/2026 theo DST rules của fixture?
26. Chuyện gì xảy ra lúc 02:30 Paris ngày 25/10/2026 theo DST rules của fixture?
27. Hai UTC instants của local `2026-10-25 02:30 Europe/Paris` là những thời điểm nào?
28. Chính sách EARLIER_OFFSET và LATER_OFFSET tạo kết quả khác nhau thế nào?
29. Vì sao `LocalDateTime.atZone()` có thể không đủ an toàn cho lịch do user chọn?
30. Một lịch “09:00 hằng ngày Paris” cần lưu những fields gì để không sai sau DST?
31. UTC instants của lịch Paris 09:00 ngày 28/03 và 29/03/2026 là gì?
32. Vì sao khoảng giữa hai occurrences trên là 23 giờ, không phải 24 giờ?
33. Ngày 29/03/2026 ở Paris có start/end UTC nào và kéo dài bao nhiêu giờ?
34. Ngày 25/10/2026 ở Paris có start/end UTC nào và kéo dài bao nhiêu giờ?
35. Một range `[start,end)` khác `BETWEEN start AND end` khi event đúng midnight boundary thế nào?
36. Để lọc note trong ngày 29/03/2026 ở Việt Nam, UTC start/end là gì?
37. Vì sao query “hôm nay ở Paris” có thể trả khác query “hôm nay theo UTC”?
38. Khi người dùng lưu chỉ “ngày 29/03”, tại sao chuyển sang `00:00Z` rồi hiển thị ở New York gây sai?
39. Trong fixture clock nhanh 7 phút, true creation 01:18Z nhưng device báo bao nhiêu?
40. Tại sao trừ `serverCommitUTC-deviceCreatedUTC` chỉ cho 5 phút apparent, không phải 12 phút true elapsed trong fixture?
41. Monotonic start 145.000ms đến ACK 147.450ms tạo duration bao nhiêu?
42. Vì sao không dùng monotonic elapsedRealtimeNanos như Unix timestamp truyền server?
43. Một client token expiry nên được backend và client xử lý khác nhau như thế nào?
44. Khi account A logout rồi B login trước response A, cần bảo vệ note/receipt/timestamp ra sao?
45. Tại sao cache key của một local-day query cần có zone và owner scope?
46. Vì sao notification scheduler trên Android/iOS không nên hứa chạy đúng 09:00 tuyệt đối?
47. Khi TZDB trên server khác TZDB trên mobile, điều gì có thể khác với future recurring schedule?
48. Với Flutter, React Native, Kotlin Multiplatform, shared UTC model có tự thay thế native DST/notification tests không?
49. Trong một audit incident, vì sao nên dùng UTC instant/operation ID hơn chỉ chuỗi local `02:30 Paris`?
50. Những bằng chứng/kiểm thử nào cần đủ trước khi nói hệ thống Android+iOS đã quản lý **múi giờ thiết bị, server time, lịch nhắc, offline sync và đổi zone** đáng tin?

## 24. Kết luận: lưu đúng bản chất thời gian, hiển thị theo ý định

Quốc tế hóa thời gian không phải chỉ “trừ hay cộng UTC offset”. Một hệ thống quản lý dữ liệu di động đáng tin phải phân biệt:

```text
EVENT ALREADY HAPPENED
    -> authoritative UTC Instant (server)
    -> serialize ISO8601 with Z/offset or epoch with explicit unit
    -> persist as instant with owner + server revision
    -> format by viewer/site/account IANA zone + locale

DATE-ONLY BUSINESS VALUE
    -> LocalDate/calendar components
    -> no artificial 00:00Z
    -> remain same business date across device time zones

FUTURE OR RECURRING WALL-CLOCK EVENT
    -> LocalDate/LocalTime + IANA ZoneId + recurrence
    -> DST gap/overlap resolution policy
    -> resolved UTC occurrence + occurrence ID (when scheduled)
    -> reschedule/reconcile when rules or user intent change

OFFLINE CLIENT RECORD
    -> provisional device-reported time (clock may be wrong)
    -> persisted outbox with owner/idempotency
    -> server receipt with authoritative commit time
    -> local transaction ACK before UI says SYNCED

MEASUREMENT AND SAFETY
    -> monotonic clock for elapsed durations
    -> server clock/revision for audit/authorization
    -> privacy-safe logs, explicit uncertainty
    -> Android+iOS/TZDB/device/integration tests
```

Với **`TZ-318`**, server commit instant **`2026-03-29T01:30:00Z`** tương ứng **08:30 ngày 29/03 tại Việt Nam**, **03:30 ngày 29/03 tại Paris**, **21:30 ngày 28/03 tại New York**. Một note không cần tạo ba server timestamps để đáp ứng ba vùng. Múi giờ hiển thị là chính sách presentation, không thay server transaction/revision.

Lịch theo ngày cần lưu domain value đúng: `2026-03-29` date-only không tự chuyển `00:00Z`; một lịch **09:00 hằng ngày ở Paris** phải lưu **local time + `Europe/Paris` + recurrence policy**. Khi DST spring-forward 29/03/2026, giờ **02:30 Paris không tồn tại**, và ngày Paris 29/03 dài **23 giờ**. Khi DST fall-back 25/10/2026, **02:30 Paris xuất hiện hai lần**, tương ứng **`00:30Z`** và **`01:30Z`**, còn local day dài **25 giờ**. Những facts này chỉ ra vì sao không thể cộng 86.400 giây cho mọi ngày hoặc chọn offset bằng một hằng số.

Với đồng bộ ngoại tuyến, **device clock nhanh 7 phút** không được biến bản nháp thành một sự kiện server xảy ra trước/sau theo ý client; server xác thực `OP-318` và trả `committedAtUtc` khi commit. Một ACK muộn sau account switch không được xuất hiện trong repository của tài khoản khác. Phép đo monotonic **2.450ms** không thể được hiểu như UTC timestamp hay thời gian offline toàn phần. Khi timezone/locale/OS settings/TZDB thay đổi, app phải reformat UI và tính lại future occurrences theo policy **nhưng giữ canonical instants đã xác nhận**.

Tài liệu cung cấp **12 nhánh bài thực hành A–L**, **80 thiết kế kiểm thử TZT-01…TZT-80**, checklist cho Android/iOS/backend, Kotlin/Swift/SQL examples và **50 câu hỏi tự kiểm tra**. Tất cả là **nội dung học tập tổng hợp**, các code snippets chưa được build/test trên SDK/thiết bị và không có API/database thật. Công tác Content QA/refactor học thuật chuyên sâu và xác minh runtime thuộc các giai đoạn tiếp theo của quy trình.

**Nguyên tắc cuối:** quản lý thời gian đúng nghĩa là biết **cái nào là một instant đã xảy ra, cái nào là lịch địa phương chưa resolve, vùng thời gian nào do ai chọn, clock nào có thẩm quyền và mức độ không chắc chắn ở đâu**. Khi triển khai cùng một contract rõ trên Android, iOS và server, ứng dụng có thể hiển thị giờ đúng cho mỗi người, tránh lịch nhắc sai khi đổi DST và giữ an toàn cho dữ liệu ngoại tuyến dù người dùng đi lại giữa nhiều múi giờ.












