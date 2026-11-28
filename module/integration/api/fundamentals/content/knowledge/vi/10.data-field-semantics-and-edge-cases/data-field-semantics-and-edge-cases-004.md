# Biểu diễn ngày, thời điểm, thời lượng và múi giờ

## 1. Vì sao ngày giờ dễ làm hỏng hợp đồng API?

Một API tích hợp có thể nhận một request rất đơn giản:

~~~json
{
  "deliveryDate": "2026-11-28",
  "deliveryTime": "09:00",
  "expiresIn": 3600
}
~~~

Nhìn qua, dữ liệu có vẻ rõ ràng. Nhưng hệ thống nhận vẫn phải hỏi: ngày giao là **ngày lịch ở đâu**; 09:00 là **giờ tại kho, nơi giao hay UTC**; `expiresIn` đo bằng **giây hay mili giây**; và nếu địa điểm chuyển sang một múi giờ có đổi giờ mùa hè (DST), thời điểm thực tế nào sẽ được chọn?

Những nhầm lẫn này có thể khiến đơn giao lệch ngày, token hết hạn sai, hệ thống đặt lịch trùng cuộc hẹn hoặc quá hạn thanh toán. Khác với lỗi cú pháp JSON dễ phát hiện, lỗi ngữ nghĩa thời gian đôi khi chỉ xuất hiện khi qua nửa đêm, qua năm mới hoặc chuyển múi giờ.

Trong chương **“Ngữ nghĩa của trường dữ liệu và các trường hợp biên”** của **INTEGRATION_API_FUNDAMENTALS**, mục tiêu không chỉ là chọn một định dạng ngày giờ trông đẹp. Vì API là **hợp đồng giao tiếp giữa các hệ thống**, cần quy định đầy đủ kiểu giá trị, múi giờ, đơn vị, độ chính xác, cách so sánh, trường hợp biên, lỗi và khả năng tương thích. Các ví dụ trong bài là giả định phục vụ học tập, không áp đặt lên một hệ thống thực tế.

Sau bài học, bạn có thể phân biệt ngày lịch, giờ địa phương, thời điểm tuyệt đối, offset, múi giờ có quy tắc lịch sử và thời lượng; thiết kế schema rõ ràng; và đánh giá các tình huống dễ lỗi khi tích hợp.

## 2. Bảy khái niệm cần phân biệt trước khi chọn field

| Khái niệm | Nó trả lời câu hỏi gì? | Ví dụ | Cẩn trọng |
| --- | --- | --- | --- |
| **Ngày lịch (calendar date)** | “Ngày nào trên lịch?” | `2026-11-28` | Không tự nói đến một thời điểm UTC |
| **Giờ trong ngày (local time)** | “Mấy giờ trên đồng hồ?” | `09:30:00` | Chưa có ngày và múi giờ |
| **Ngày–giờ địa phương (local date-time)** | “Ngày nào, mấy giờ theo đồng hồ địa phương?” | `2026-11-28T09:30:00` | Không xác định duy nhất một instant nếu thiếu zone/offset |
| **Thời điểm tuyệt đối (instant)** | “Sự kiện xảy ra ở điểm nào trên trục thời gian?” | `2026-11-28T02:30:00Z` | Cần offset hoặc quy tắc giải sang UTC |
| **Độ lệch UTC (UTC offset)** | “Đồng hồ địa phương lệch UTC bao nhiêu?” | `+07:00`, `-05:00` | Offset không chứa quy tắc đổi theo mùa |
| **Múi giờ có quy tắc (time zone)** | “Địa điểm/vùng dùng quy tắc đồng hồ nào?” | `Asia/Ho_Chi_Minh`, `America/New_York` | Offset có thể thay đổi theo thời điểm |
| **Khoảng thời gian (duration)** | “Hai instant cách nhau bao lâu?” | `PT45M`, `2700` giây | Khác với “thêm một tháng lịch” |

**Ngày–giờ địa phương** là tổ hợp của ngày và giờ, nhưng vẫn phải được mô hình hóa riêng với instant.

### 2.1. Cùng biểu diễn, khác ý nghĩa nghiệp vụ

Các trường sau đều có vẻ là “ngày giờ”, nhưng **không cùng kiểu ngữ nghĩa**:

- `birthDate`: ngày sinh theo lịch, ví dụ `1998-02-15`. Không nên lưu thành `1998-02-15T00:00:00Z` rồi hiển thị theo mọi múi giờ; ở một số nơi sẽ thành ngày trước đó.
- `createdAt`: một **instant** để audit và sắp xếp giao dịch.
- `storeOpensAt`: giờ mở cửa **theo đồng hồ tại địa điểm**, thường cần zone và quy tắc lặp theo ngày.
- `deliveryWindowStart`: instant bắt đầu cửa sổ giao hàng, hoặc local date-time kèm zone nếu hợp đồng muốn giữ giờ theo địa phương.
- `retryAfterSeconds`: **khoảng thời gian chờ**, không phải timestamp.
- `billingPeriod`: **khoảng kỳ kế toán theo lịch**, có ngày bắt đầu và kết thúc.

Không nên sử dụng một kiểu `string` tên `dateTime` cho mọi trường mà không mô tả sự khác biệt.

## 3. Biểu diễn ngày và instant bằng chuỗi tiêu chuẩn

### 3.1. Ngày lịch: YYYY-MM-DD

Ngày `2026-11-28` theo mẫu mở rộng ISO 8601 thường được dùng cho giá trị **date-only**:

~~~json
{
  "shippingDate": "2026-11-28",
  "billingDate": "2026-11-30"
}
~~~

Hãy công bố rõ rằng các trường trên là **ngày theo lịch Gregorian** và nêu **múi giờ nghiệp vụ hoặc địa điểm được dùng để quyết định ngày** nếu quy tắc có liên quan. Một ngày lịch **không tự mang offset**. Việc gán `T00:00:00Z` để “cho đủ timestamp” có thể làm sai ý nghĩa ban đầu.

Ngày lịch phải được **kiểm tra tính hợp lệ**: `2026-02-29` không tồn tại, vì 2026 không phải năm nhuận. Regex chỉ kiểm tra hình dạng bốn chữ số–hai chữ số–hai chữ số chưa đủ xác nhận giá trị lịch.

### 3.2. Instant: RFC 3339 / ISO 8601 có offset

Với thời điểm tạo đơn, API JSON nên dùng chuỗi ngày giờ có **offset rõ ràng**, thường theo dạng RFC 3339:

~~~json
{
  "createdAt": "2026-11-27T09:30:00+07:00",
  "receivedAt": "2026-11-27T02:30:00Z"
}
~~~

Hai chuỗi trên chỉ **cùng một instant**:

~~~text
2026-11-27 09:30 tại UTC+07:00
                  |
                  | trừ 7 giờ
                  v
2026-11-27 02:30 tại UTC
~~~

- `T` ngăn cách ngày và giờ.
- `+07:00` là offset so với UTC ở thời điểm được biểu diễn.
- `Z` biểu thị UTC với độ lệch bằng không.
- Phần giây và phần thập phân giây có thể thể hiện độ chính xác phù hợp, ví dụ `2026-11-27T02:30:00.125Z`.

Một trường công bố là **instant** không nên nhận chuỗi thiếu offset như `2026-11-27T09:30:00`, vì client khác có thể tự coi đó là UTC, giờ local máy chủ hoặc giờ local người dùng.

### 3.3. Chuỗi đồng dạng không bảo đảm cùng kiểu

~~~json
{
  "localMeetingTime": "2026-11-27T09:30:00",
  "eventInstant": "2026-11-27T09:30:00Z"
}
~~~

`localMeetingTime` là **ngày–giờ địa phương chưa gắn zone**, có thể cần bổ sung `timeZone` để chuyển sang instant. `eventInstant` đã định nghĩa điểm thời gian bằng UTC.

Cả hai đều là JSON string. **Tên trường, schema và lời mô tả trong hợp đồng** quyết định client phải xử lý kiểu nào. Không suy ngữ nghĩa chỉ từ việc parser trả về một đối tượng ngày giờ.

### 3.4. Chuẩn hóa về UTC không phải xóa ngữ cảnh địa phương

Với sự kiện đã xảy ra, lưu instant theo UTC thường hữu ích cho log, audit, sắp xếp và so sánh giữa hệ thống. Tuy nhiên, nếu nghiệp vụ cần hiển thị “09:30 sáng tại cửa hàng”, hãy giữ thêm zone hoặc thông tin hiển thị gốc khi cần. Chỉ lưu instant UTC đôi khi không đủ để giải thích **vì sao người dùng chọn giờ đó**, đặc biệt với lịch đặt hẹn trong tương lai.

## 4. UTC offset và time zone có quy tắc lịch sử là hai thứ khác nhau

Một offset như `+07:00` chỉ nói rằng đồng hồ địa phương chênh UTC bảy giờ tại **một thời điểm được biểu diễn**. Nó không nói vùng đó có luật giờ mùa hè, sự thay đổi lịch sử hoặc quy tắc mới trong tương lai hay không.

Một định danh IANA time zone, ví dụ:

~~~json
{
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

cho biết **vùng quy tắc đồng hồ**. Dữ liệu time zone do hệ điều hành/thư viện cung cấp thường đến từ **IANA Time Zone Database (tzdb)**. Nó cho phép xác định offset theo một thời điểm cụ thể và các quy tắc lịch sử được dữ liệu múi giờ hỗ trợ.

### 4.1. Khi nào một offset là đủ?

Nếu ta chỉ cần chỉ ra **instant đã xảy ra**:

~~~json
{
  "paymentCapturedAt": "2026-11-27T16:45:12+07:00"
}
~~~

offset là đủ để quy đổi thành UTC. Nếu mục tiêu là **lịch lặp theo vùng địa lý** như “mỗi thứ Hai lúc 09:00 ở New York”, một offset cố định **không đủ**, vì offset của vùng có thể đổi theo mùa và theo quy định địa phương.

### 4.2. Khi nào phải lưu time zone?

Ví dụ đối tác muốn lấy hàng lúc **09:00 theo giờ địa phương của cửa hàng**, bất kể ngày nào:

~~~json
{
  "pickupLocalTime": "09:00:00",
  "timeZone": "America/New_York",
  "recurrence": "WEEKDAYS"
}
~~~

Quy tắc này cần một time zone, không nên thay bằng `utcOffset: "-05:00"` áp dụng vĩnh viễn. Tại những ngày áp dụng daylight saving time, `America/New_York` có thể dùng offset `-04:00` thay vì `-05:00`.

Một field `timeZone` nên công bố dùng **IANA zone ID**, không tự trộn với nhãn viết tắt như `EST`, `CST` hay `IST`, vốn có thể mơ hồ hoặc bị hiểu khác nhau tùy ngôn ngữ/thư viện.

### 4.3. Múi giờ là dữ liệu có thể tiến hóa

Quy định giờ địa phương có thể thay đổi, và bản tzdb của các máy có thể khác nhau. Nếu một lịch hẹn tương lai phải giữ đúng **giờ đồng hồ** ở địa điểm, việc chuyển thành instant có thể cần tính toán lại khi quy tắc địa phương thay đổi. Hợp đồng nên chỉ rõ bên nào chịu trách nhiệm xử lý những thay đổi này, thay vì giả định `+07:00` hay `-05:00` là danh tính vùng bất biến.

## 5. Ngày lịch và giờ địa phương: các trường hợp dễ sai khi hiển thị

### 5.1. Ngày sinh, ngày hóa đơn và hạn cuối theo ngày

Một `dueDate` như `2026-12-01` có thể có ý nghĩa:

- Hạn đến **hết ngày 01/12** theo giờ trụ sở ở Việt Nam.
- Hạn đến **đầu ngày 01/12** theo UTC.
- Hạn đến cuối ngày ở **múi giờ của khách hàng**.

Các kết quả khác nhau đáng kể. Nếu quy tắc tính hạn có ảnh hưởng tài chính, phải ghi **ngày bao gồm hay không**, vùng áp dụng và cách xử lý ngày nghỉ.

Ví dụ hợp đồng rõ hơn:

~~~json
{
  "paymentDueDate": "2026-12-01",
  "businessTimeZone": "Asia/Ho_Chi_Minh",
  "dueDatePolicy": "INCLUSIVE_CALENDAR_DAY"
}
~~~

Nếu hệ thống cần một instant thực tế để từ chối giao dịch muộn, có thể tính một **mốc kết thúc độc quyền** ở đầu ngày kế tiếp theo time zone nghiệp vụ, thay vì dựng chuỗi `23:59:59.999` và vô tình bỏ sót dữ liệu có độ chính xác cao hơn.

### 5.2. Local time không mang ngày hoặc zone

`"09:00:00"` có thể phù hợp với “cửa hàng mở lúc 09:00 mỗi ngày”. Nhưng dùng nó cho “chuyến bay rời lúc 09:00” là thiếu dữ liệu nếu chưa có ngày, zone và quy tắc xử lý thay đổi giờ.

Khi có quy tắc lặp, có thể cần thêm lịch áp dụng, ngày hiệu lực, ngày nghỉ và time zone. Một chuỗi giờ đơn lẻ không diễn tả đầy đủ lịch làm việc.

## 6. Timestamp số: Unix epoch, giây, mili giây và độ chính xác

Một số API dùng **Unix timestamp** để biểu diễn instant theo số đơn vị thời gian từ Unix epoch (1970-01-01T00:00:00Z). Dù tiện cho tính toán, cách này có nhiều bẫy hợp đồng.

~~~json
{
  "createdAtEpochSeconds": 1795746600,
  "createdAtEpochMilliseconds": 1795746600000
}
~~~

Hai số trên minh họa **cùng một instant** khi được dùng với đúng đơn vị. Lưu ý rằng việc đổi từ giây sang mili giây không thay đổi ý nghĩa instant, nhưng **giá trị số lớn hơn 1000 lần**. Client không được đoán đơn vị qua “số chữ số”; hãy quy định rõ bằng tên trường và schema.

### 6.1. Chọn chuỗi hay số?

| Phương án | Điểm mạnh | Rủi ro/cần quy định |
| --- | --- | --- |
| Chuỗi RFC 3339 có offset | Dễ đọc, tự mô tả zone/offset trong giá trị, được nhiều hệ thống hỗ trợ | Cần parser nghiêm, thống nhất độ chính xác và format |
| Epoch seconds | Phù hợp giao thức yêu cầu số giây; dễ so sánh instant | Dễ nhầm milliseconds, phần lẻ giây |
| Epoch milliseconds | Tiện cho một số runtime | Dễ nhầm seconds, vấn đề precision ở các mức lớn |
| Epoch microseconds/nanoseconds | Độ chính xác cao | Dễ vượt phạm vi integer chính xác của nền tảng, cần kiểu đặc biệt |

JSON định nghĩa `number` nhưng không tự bảo đảm mọi môi trường giữ chính xác tất cả số nguyên 64-bit. Trong JavaScript, kiểu `Number` chỉ biểu diễn chính xác số nguyên trong giới hạn `Number.MAX_SAFE_INTEGER` (2^53 - 1). Với epoch microseconds/nanoseconds hoặc ID lớn, có thể cần chuỗi số thập phân hoặc kiểu thư viện hỗ trợ số nguyên lớn theo hợp đồng.

**Độ chính xác** khác với **độ đúng của đồng hồ**: timestamp có chín chữ số thập phân không có nghĩa đồng hồ thực sự được đồng bộ đến nano giây. Hợp đồng cần nêu độ phân giải, độ chính xác và hành vi làm tròn khi cần.

### 6.2. Không lưu timestamp như số thực thiếu hợp đồng

Một giá trị `1795746600.125` có thể được hiểu là epoch seconds có phần lẻ; nhưng nếu hệ thống khác coi là milliseconds hoặc làm tròn, sẽ lỗi. Nên nêu trực tiếp `epochSeconds` hoặc dùng RFC 3339 và kiểm thử các giá trị trước/sau epoch, dấu âm, giây lẻ và số quá lớn.

### 6.3. Không giả định đồng hồ của hai hệ thống tuyệt đối đồng bộ

Client và server có thể lệch vài giây hoặc nhiều hơn nếu cấu hình đồng hồ sai. Các sự kiện phân tán không nên được sắp xếp hay loại bỏ **chỉ theo timestamp từ client không đáng tin**, nhất là khi cần xử lý idempotency, thanh toán hoặc audit. Nên có thời điểm server nhận/ghi, event ID, sequence hoặc version khi nghiệp vụ cần thứ tự đáng tin cậy.

## 7. Duration, period và lịch: “một ngày” chưa chắc là 24 giờ

**Duration** đo thời gian đã trôi qua giữa các instant. Một số nghiệp vụ lại cần **calendar period**: thêm một ngày lịch, một tháng lịch hoặc một năm lịch theo múi giờ/quy tắc lịch.

### 7.1. Các biểu diễn thường gặp

| Biểu diễn | Ý nghĩa dự kiến | Chú ý |
| --- | --- | --- |
| `3600` với tên `timeoutSeconds` | Thời lượng 3600 giây | Đơn vị bắt buộc phải được công bố |
| `PT45M` | ISO 8601 duration: 45 phút | Phù hợp thời lượng cố định |
| `PT24H` | 24 giờ thực | Không luôn trùng với “ngày lịch kế tiếp” ở vùng có DST |
| `P1D` | Một ngày theo cách diễn giải calendar duration/period của API | Phải nêu cộng trên lịch hay quy đổi ra thời lượng cố định |
| `P1M` | Một tháng lịch | Số ngày biến đổi theo tháng và năm |
| `P1Y` | Một năm lịch | Cần quy tắc với ngày 29/02 |

ISO 8601 có cú pháp `P` cho khoảng thời gian, `T` tách phần giờ-phút-giây; chữ `M` **trước `T` là tháng**, còn **sau `T` là phút**. Một API không nên chấp nhận tùy ý “1m” nếu không thống nhất `m` nghĩa là minute hay month.

### 7.2. P1D và PT24H có thể khác nhau

Ở một vùng có đổi DST, khi đồng hồ chuyển thẳng từ 02:00 lên 03:00, **một ngày lịch** có thể chỉ tương ứng với **23 giờ thực** giữa hai mốc cùng giờ địa phương. Khi đồng hồ quay lại, có ngày tương ứng với **25 giờ thực**.

Do đó:

- “Token hết hạn sau đúng 24 giờ” nên dùng **duration theo giây** hoặc instant hết hạn.
- “Lịch gặp mỗi ngày lúc 09:00 địa phương” nên dùng **ngày/giờ lịch + time zone**, không cộng 86.400 giây mãi mãi.
- “Hóa đơn kỳ kế tiếp một tháng” cần quy tắc **cộng tháng lịch**, không thay bằng 30 ngày cố định.

### 7.3. Các mốc tháng không có ngày tương ứng

Nếu một khoản thuê bắt đầu ngày 31/01 và lặp hàng tháng, tháng 02 có thể không có ngày 31. Hợp đồng phải chọn rõ chính sách: **chuyển sang ngày cuối tháng**, **bỏ kỳ**, **dời sang tháng tiếp theo**, hay **báo lỗi**. Không để mặc định khác nhau của từng thư viện quyết định nghĩa vụ tài chính.

### 7.4. Khoảng thời gian và interval

Một khoảng hiệu lực có thể biểu diễn bằng hai instant:

~~~json
{
  "validFrom": "2026-11-27T02:00:00Z",
  "validUntil": "2026-11-27T03:00:00Z"
}
~~~

Khuyến nghị quy ước **nửa mở** `[validFrom, validUntil)`: bao gồm đầu, không bao gồm cuối, để hai khoảng kề nhau không chồng lấn. Phải công bố quy ước và xử lý trường hợp hai mốc bằng nhau, đầu sau cuối hoặc thiếu một đầu mốc.

## 8. DST: giờ không tồn tại và giờ xảy ra hai lần

DST (*Daylight Saving Time*) là một trường hợp dễ gây lỗi với **local date-time + time zone**. Một số vùng điều chỉnh đồng hồ theo mùa, khiến có những giờ đồng hồ không tồn tại hoặc lặp lại.

### 8.1. Thời điểm địa phương không tồn tại (gap)

Tại `America/New_York`, vào ngày chuyển sang DST mùa xuân năm 2026, đồng hồ nhảy từ khoảng 02:00 lên 03:00. Vì vậy local time:

~~~json
{
  "localDateTime": "2026-03-08T02:30:00",
  "timeZone": "America/New_York"
}
~~~

là **giờ địa phương không tồn tại** theo quy tắc múi giờ áp dụng ngày đó. Không nên âm thầm tự coi đây là `03:30` hoặc “giữ nguyên 02:30” nếu hợp đồng chưa quyết định chính sách.

Các lựa chọn cần công bố có thể là: từ chối đầu vào, dịch đến instant hợp lệ kế tiếp, hoặc áp dụng một chính sách nghiệp vụ riêng có cảnh báo.

### 8.2. Thời điểm địa phương mơ hồ (overlap)

Khi đồng hồ quay lại vào mùa thu, một số giờ xảy ra **hai lần**. Ví dụ `2026-11-01T01:30:00` ở `America/New_York` có thể tương ứng với hai offset:

~~~text
2026-11-01T01:30:00-04:00 = 2026-11-01T05:30:00Z
2026-11-01T01:30:00-05:00 = 2026-11-01T06:30:00Z
~~~

Nếu client chỉ gửi local date-time và zone, server chưa thể biết chắc người dùng chọn lần thứ nhất hay thứ hai. Hợp đồng cần một cách phân biệt: gửi offset kèm zone, chọn `earlier`/`later` theo chính sách, hoặc yêu cầu người dùng xác nhận.

### 8.3. Mô hình đặt lịch rõ hơn

Một request cho cuộc hẹn tại New York có thể là:

~~~json
{
  "startLocalDateTime": "2026-11-01T01:30:00",
  "timeZone": "America/New_York",
  "preferredOffset": "-04:00",
  "durationSeconds": 1800
}
~~~

Nếu API chấp nhận offset và zone cùng lúc, **phải kiểm tra chúng nhất quán** theo dữ liệu múi giờ ở ngày đó. Một số lịch cần lưu cả **instant đã chốt** và **ý định giờ địa phương**, vì hai giá trị phục vụ những mục tiêu khác nhau.

Time zone của Việt Nam `Asia/Ho_Chi_Minh` hiện không dùng DST, nhưng API phục vụ đối tác toàn cầu không được suy rộng quy tắc một địa phương ra mọi nơi. Dữ liệu lịch sử và thay đổi chính sách tương lai vẫn cần thư viện thời gian đúng chuẩn.

## 9. Thiết kế trường thời gian trong JSON và OpenAPI

### 9.1. Phân loại theo ý nghĩa, không theo tên chung

Giả sử hệ thống điều phối giao hàng công bố dữ liệu:

~~~json
{
  "orderId": "ord-501",
  "createdAt": "2026-11-27T02:30:00Z",
  "deliveryDate": "2026-11-28",
  "slotLocalTime": "09:00:00",
  "timeZone": "Asia/Ho_Chi_Minh",
  "scheduledAt": "2026-11-28T02:00:00Z",
  "processingTimeoutSeconds": 45,
  "reservationExpiresAt": "2026-11-27T03:00:00Z"
}
~~~

Ý nghĩa:

| Field | Loại | Điều quan trọng |
| --- | --- | --- |
| `createdAt` | Instant RFC 3339 | Do server cấp, dùng audit |
| `deliveryDate` | Calendar date | Ngày giao theo lịch vùng nghiệp vụ |
| `slotLocalTime` | Local time | Giờ hiển thị tại địa điểm nhận/giao |
| `timeZone` | IANA zone ID | Quy tắc múi giờ áp dụng |
| `scheduledAt` | Instant đã chốt | Được server tính từ ngày, giờ, zone và chính sách |
| `processingTimeoutSeconds` | Duration bằng giây | Thời gian tương đối, không có offset |
| `reservationExpiresAt` | Instant hết hạn | Mốc tuyệt đối để kiểm tra hiệu lực |

`scheduledAt` và `deliveryDate` phục vụ hai nhu cầu khác nhau; nếu server thay đổi cách tính, cần xem xét tính nhất quán với lịch giao mà người dùng đã chọn.

### 9.2. OpenAPI 3.1 mô tả date và date-time

Ví dụ rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Delivery Integration API
  version: 1.0.0
paths:
  /v1/deliveries:
    post:
      summary: Tạo yêu cầu giao hàng
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [deliveryDate, slotLocalTime, timeZone]
              properties:
                deliveryDate:
                  type: string
                  format: date
                  description: Ngày giao theo lịch của timeZone
                  example: "2026-11-28"
                slotLocalTime:
                  type: string
                  description: Giờ địa phương, dạng HH:mm:ss
                  example: "09:00:00"
                timeZone:
                  type: string
                  description: IANA time zone ID
                  example: Asia/Ho_Chi_Minh
                requestedAt:
                  type: string
                  format: date-time
                  description: Instant theo RFC 3339 có offset rõ
                  example: "2026-11-27T02:30:00Z"
                timeoutSeconds:
                  type: integer
                  minimum: 1
                  maximum: 300
                  description: Thời lượng chờ theo giây
      responses:
        "201":
          description: Tạo yêu cầu thành công
        "422":
          description: Thời gian không hợp lệ theo quy tắc nghiệp vụ
~~~

Trong OpenAPI/JSON Schema, `format: date` và `format: date-time` giúp mô tả cấu trúc theo chuẩn; **không nên mặc định mọi validator đều thực thi format** chỉ vì có khai báo. Cần kiểm tra hành vi công cụ triển khai và bổ sung validation thật cho ngày hợp lệ, zone tồn tại, DST, độ dài chuỗi, thời hạn quá khứ và mọi quy tắc nghiệp vụ.

Lưu ý: `format: date-time` thường tương ứng với RFC 3339 có offset; một **local date-time không có offset** cần schema/diễn giải riêng, không được tự trộn với field instant.

### 9.3. Duration string hoặc seconds?

Hai thiết kế đều có thể hợp lệ:

~~~json
{
  "cooldownDuration": "PT45M"
}
~~~

~~~json
{
  "cooldownSeconds": 2700
}
~~~

Nếu chọn chuỗi duration ISO 8601, phải công bố **tập biểu diễn được hỗ trợ** (có cho tháng/năm không, có phần lẻ giây không, có số âm không). Nếu chọn số, tên field phải chứa đơn vị và có giới hạn giá trị rõ ràng. Tránh hỗ trợ nhiều biến thể không cần thiết khiến parser và client dễ không thống nhất.

## 10. Ngày giờ trong HTTP headers khác trường JSON

Một số metadata HTTP có quy tắc ngày giờ riêng. Ví dụ:

~~~http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 09:00:00 GMT
Last-Modified: Thu, 26 Nov 2026 18:00:00 GMT
Expires: Fri, 27 Nov 2026 09:05:00 GMT
ETag: "catalog-v42"
Cache-Control: public, max-age=300
~~~

Các header như `Date`, `Last-Modified` và `Expires` dùng **HTTP-date**, với cách phát sinh phổ biến theo **IMF-fixdate** trong RFC 9110, không phải giá trị RFC 3339 giống JSON field `createdAt`.

### 10.1. Retry-After có hai dạng

Theo HTTP semantics, `Retry-After` có thể là **số giây trì hoãn** hoặc một **HTTP-date**:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
~~~

hoặc:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 09:01:00 GMT
~~~

Client phải phân biệt hai dạng theo đặc tả; **`30` ở header này là giây**, không phải mili giây hoặc epoch timestamp. Đối với lỗi 429/503 và hệ thống nhiều bên, có thể cần giới hạn retry, exponential backoff và jitter phù hợp để tránh gây quá tải.

### 10.2. If-Modified-Since và cache

Một conditional GET có thể dùng `If-Modified-Since` với **HTTP-date**, không phải timestamp JSON:

~~~http
GET /v1/catalog HTTP/1.1
If-Modified-Since: Thu, 26 Nov 2026 18:00:00 GMT
~~~

Server có thể trả `304 Not Modified` khi điều kiện phù hợp. Với cache, `ETag`/`If-None-Match` thường là lựa chọn mạnh hơn so với độ phân giải thời gian theo giây của `Last-Modified`. Không nhầm **HTTP Date header**, **ngày lịch nghiệp vụ** và **instant RFC 3339 trong JSON** chỉ vì cùng chứa ngày và giờ.

## 11. Trường hợp biên: ranh giới ngày, tháng, năm và độ chính xác

### 11.1. Chuyển ngày ở múi giờ khác nhau

Instant `2026-11-27T23:30:00Z` tại `Asia/Ho_Chi_Minh` tương ứng **06:30 ngày 28/11/2026**. Nếu nhóm sản phẩm dùng ngày UTC để thống kê “đơn bán hôm nay” trong khi cửa hàng dùng ngày địa phương, báo cáo có thể lệch một ngày.

Hợp đồng cần định nghĩa “ngày bán hàng” dựa vào **zone nghiệp vụ**, không dùng `date(instantUTC)` theo thói quen.

### 11.2. Năm nhuận và ngày cuối tháng

Các bộ kiểm thử nên có `2024-02-29` hợp lệ, `2026-02-29` không hợp lệ; `2026-04-31` không hợp lệ. Quy tắc thêm tháng đối với ngày 29/30/31 phải được xác định, nhất là với thanh toán định kỳ.

### 11.3. Mốc bằng nhau và quy ước khoảng nửa mở

Nếu API lọc lịch sử `from` đến `to`, cần nói rõ:

- Bao gồm cả hai đầu `[from, to]`?
- Chỉ bao gồm đầu `[from, to)`?
- Có cho `from == to` không?
- Độ chính xác là giây, mili giây hay micro giây?

Khoảng **nửa mở** `[start, end)` thường thuận tiện để ghép các phân đoạn thời gian liền kề mà không bị đếm trùng sự kiện đúng tại biên.

### 11.4. Giây nhuận và parser nghiêm ngặt

Một số định dạng dựa trên RFC 3339 có quy tắc liên quan **leap seconds**. Nhiều thư viện không hỗ trợ giây `60`; server không nên tùy tiện nhận rồi chuẩn hóa âm thầm. Hợp đồng phải quyết định cách xử lý input như `23:59:60` và phân biệt nó với lỗi cú pháp/giá trị sai. Không dựa vào một parser tùy ý để quyết định nghiệp vụ.

### 11.5. Độ chính xác khác nhau

Một hệ thống lưu `2026-11-27T02:30:00.123456Z`, hệ thống khác chỉ lưu tới mili giây hoặc giây. Nếu cắt bớt phần thập phân, có thể làm sai thứ tự sự kiện gần nhau, thay đổi giá trị so sánh hoặc chữ ký. Cần nêu **độ chính xác mà API nhận/trả/lưu**, quy tắc làm tròn hay cắt và định dạng nhất quán.

### 11.6. Thời điểm rất xa hoặc trước Unix epoch

Một số môi trường dùng integer 32-bit cho Unix seconds và có giới hạn quanh năm 2038; các runtime khác có phạm vi thời gian rộng hơn. Không mặc định mọi client hỗ trợ cùng phạm vi năm. Cần kiểm thử lịch sử, tương lai xa và dữ liệu trước 1970 nếu miền có nhu cầu.

## 12. Bảo mật, TTL, token và đồng hồ phân tán

Ngày giờ có thể quyết định **quyền truy cập và tác dụng phụ nghiệp vụ**, nên phải xác thực cẩn thận.

### 12.1. Hạn token không phải ngày theo lịch

Các claim thời gian trong JWT như `exp`, `nbf` và `iat` dùng kiểu **NumericDate**, thường là số giây từ Unix epoch theo định nghĩa JWT. **Không tự coi đó là milliseconds** chỉ vì một thư viện frontend thường dùng milliseconds.

Ví dụ:

~~~json
{
  "sub": "partner-a",
  "iat": 1795746600,
  "exp": 1795750200
}
~~~

Số này minh họa token có khoảng hiệu lực một giờ, **không phải JWT hoàn chỉnh hay mẫu để tin cậy**. Server phải kiểm tra chữ ký, issuer, audience, quyền và chính sách hết hạn phù hợp. Có thể áp dụng một khoảng dung sai clock skew nhỏ theo chính sách, nhưng không bỏ qua `exp` vì máy client gửi một timestamp khác.

### 12.2. Dùng đồng hồ phù hợp với loại câu hỏi

- **Instant/UTC clock:** hữu ích để ghi nhận khi sự kiện xảy ra và so sánh với thời điểm hết hạn.
- **Monotonic clock:** phù hợp để đo **khoảng thời gian đã trôi qua** trên một tiến trình (timeout, latency), vì không bị nhảy lùi/tiến bởi việc điều chỉnh đồng hồ hệ thống như wall clock. Không dùng monotonic value làm timestamp để trao đổi giữa hai máy.
- **Local calendar clock:** phù hợp để tính giờ mở cửa, ngày kinh doanh, lịch lặp theo zone.

Nếu đo thời lượng một request bằng cách lấy `Date.now()` cuối trừ đầu, điều chỉnh đồng hồ hệ thống có thể khiến kết quả bất thường. Khi runtime hỗ trợ monotonic clock, ưu tiên nó cho đo elapsed time.

### 12.3. Không tin thời gian client để quyết định quyền hoặc thứ tự

Một client có thể gửi `submittedAt`, nhưng server không nên dựa duy nhất vào giá trị này để quyết định “còn trong hạn thanh toán” hay “được giảm giá”. Dùng **thời gian server đáng tin**, transaction/version hoặc nguồn thời gian nghiệp vụ đã thống nhất. Audit có thể lưu cả `clientReportedAt` và `serverReceivedAt` nếu cần đối soát, với ý nghĩa riêng cho từng trường.

### 12.4. Retry, idempotency và cửa sổ thời gian

Nếu khóa chống trùng có TTL 24 giờ, phải công bố **24 giờ thực** hay đến **ngày lịch tiếp theo**. Nếu client gửi lại đúng một thao tác sau timeout mà cửa sổ TTL đã hết, API có thể xử lý trùng. Vì vậy thời gian lưu idempotency key, phạm vi định danh và cách tra cứu kết quả là một phần của hợp đồng độ tin cậy.

## 13. Kiểm tra dữ liệu và thiết kế lỗi cho trường thời gian

Một request không hợp lệ cần lỗi rõ ràng, thay vì âm thầm đổi giờ hay áp dụng timezone của máy chủ.

Ví dụ client gửi:

~~~http
POST /v1/appointments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "localDateTime": "2026-03-08T02:30:00",
  "timeZone": "America/New_York"
}
~~~

Nếu API không cho phép giờ nằm trong DST gap, phản hồi minh họa:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/nonexistent-local-time",
  "title": "Giờ địa phương không hợp lệ",
  "status": 422,
  "detail": "Giờ 02:30 không tồn tại tại múi giờ đã chọn vào ngày này.",
  "code": "NONEXISTENT_LOCAL_TIME",
  "field": "localDateTime"
}
~~~

`code` và `field` là **trường mở rộng do API minh họa định nghĩa**; RFC 9457 không bảo đảm mọi server dùng cùng danh mục mã lỗi.

Các trường hợp lỗi cần phân biệt:

| Trường hợp | Hướng xử lý |
| --- | --- |
| `2026-02-29` không tồn tại | Lỗi validation ngày lịch |
| Instant thiếu offset khi hợp đồng yêu cầu | Lỗi format/schema |
| Zone ID không được hỗ trợ | Lỗi validation zone |
| Local time nằm trong DST gap | Từ chối hoặc áp dụng chính sách chuyển đổi đã công bố |
| Local time rơi vào DST overlap | Yêu cầu phân biệt offset hoặc theo chính sách sẵn có |
| `durationSeconds` âm hoặc quá lớn | Lỗi giới hạn/ngữ nghĩa |
| `validUntil` trước `validFrom` | Lỗi quan hệ hai trường |
| Epoch seconds bị hiểu thành milliseconds | Lỗi contract/serialization; cần ngăn bằng kiểu và tên rõ |
| Thời hạn quá khứ | Có thể lỗi nghiệp vụ, tùy tác vụ |
| Hệ thống timezone lookup không sẵn sàng | Xử lý lỗi hệ thống, không tự gán UTC để “chạy tiếp” |

Tùy hợp đồng, dữ liệu sai cú pháp có thể dùng `400 Bad Request`, dữ liệu đúng cú pháp nhưng không đáp ứng ngữ nghĩa có thể dùng `422 Unprocessable Content`; xung đột trạng thái có thể dùng `409 Conflict`. API cần chọn và tài liệu hóa cách phân biệt, không dựa vào chuỗi thông báo có thể thay đổi.

## 14. Khả năng tương thích và lưu trữ qua nhiều hệ thống

### 14.1. Các thay đổi dễ phá vỡ client

| Thay đổi | Rủi ro |
| --- | --- |
| `createdAt` từ epoch seconds sang milliseconds | Sai instant theo hệ số 1000 |
| Date-only thành timestamp UTC nửa đêm | Người dùng ở zone khác có thể nhìn sai ngày |
| Timestamp thiếu offset chuyển thành có offset | Parser cũ hoặc logic giả định giờ local có thể thay đổi |
| Chuyển field từ seconds sang chuỗi duration ISO 8601 | Client cũ không parse được |
| Đổi độ chính xác từ giây sang microseconds | Parser hoặc database có thể cắt/đổi thứ tự |
| Đổi zone tính “ngày kinh doanh” | Báo cáo và deadline thay đổi |
| Thêm quy tắc xử lý DST gap/overlap | Lịch hẹn có thể chuyển instant |
| Đổi inclusive end thành exclusive end | Lọc dữ liệu có thể thiếu/trùng bản ghi |

Khi cần đổi biểu diễn, hãy xem đây là **thay đổi hợp đồng**: công bố field mới, giữ field cũ trong thời gian chuyển tiếp nếu cần, đối chiếu dữ liệu thực, kiểm thử client cũ và đặt lịch migration. **Không chỉ đổi tên trường** mà vẫn giữ giá trị cùng ý nghĩa cũ nếu bản chất temporal type đã thay đổi.

### 14.2. Database và ứng dụng có thể hiểu timestamp khác nhau

Các hệ quản trị dữ liệu dùng tên kiểu như `timestamp`, `datetime`, `timestamp with time zone` hoặc `timestamp without time zone`, nhưng **ngữ nghĩa cụ thể tùy DBMS**. Chẳng hạn, kiểu lưu instant và kiểu lưu local date-time có thể khác nhau; một số DB lưu một instant chuẩn hóa chứ không giữ nguyên tên IANA zone ban đầu.

Không nên giả định “cột có chữ timezone” nghĩa là giữ cả `America/New_York` lẫn ý định giờ địa phương. Cần xác minh driver, ORM, kiểu cột, quy tắc đọc/ghi và chuyển zone trong chính stack đang triển khai. Với lịch hẹn quan trọng, có thể cần lưu **instant + timeZone + local time gốc**, tùy miền.

### 14.3. Serialization nên nhất quán

Quy định các lựa chọn như:

- Instant trong JSON trả theo UTC `Z` hay giữ offset của nguồn?
- Có cho phần thập phân giây? Tối đa bao nhiêu chữ số?
- Có chấp nhận chữ thường `t`/`z` trong input dù output chuẩn hóa dạng `T`/`Z`?
- Có bắt buộc giây trong local time không?
- Cách so sánh hai timestamp có offset khác nhau?
- Khi input parse xong, hệ thống trả lại đúng chuỗi gốc hay serialize chuẩn hóa?

Hợp đồng nên nêu **dạng chuẩn khi phát sinh output**, đồng thời quyết định rõ mức chấp nhận input để tránh các parser khác nhau diễn giải khác nhau.

## 15. Tình huống xuyên suốt: đặt lịch giao hàng cho nhiều quốc gia

Hệ thống A bán hàng tại Việt Nam và Mỹ; hệ thống B phụ trách giao hàng. A gửi yêu cầu “giao lúc 09:00 theo giờ địa phương ngày mai”. Nếu B chỉ nhận:

~~~json
{
  "deliveryAt": "2026-11-28T09:00:00"
}
~~~

thì chưa đủ để xác định instant. Server B không nên tự diễn giải giá trị theo múi giờ của trung tâm dữ liệu.

### 15.1. Hợp đồng đề xuất

~~~json
{
  "orderId": "ord-501",
  "deliveryDate": "2026-11-28",
  "deliveryLocalTime": "09:00:00",
  "deliveryTimeZone": "Asia/Ho_Chi_Minh",
  "estimatedServiceDurationSeconds": 1800
}
~~~

B xử lý:

1. Kiểm tra ngày có thực, giờ hợp lệ, zone có hỗ trợ.
2. Xác thực quyền tạo lịch cho đơn và địa điểm.
3. Kiểm tra DST gap/overlap; áp dụng chính sách được công bố.
4. Tính instant từ ngày + giờ + zone và chính sách.
5. Kiểm tra slot còn trống, xung đột nghiệp vụ, giới hạn đặt trước.
6. Trả instant đã chốt và giữ ngữ cảnh local-time nếu cần hiển thị/đối soát.

Response minh họa:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/deliveries/dlv-801

{
  "deliveryId": "dlv-801",
  "deliveryDate": "2026-11-28",
  "deliveryLocalTime": "09:00:00",
  "deliveryTimeZone": "Asia/Ho_Chi_Minh",
  "scheduledAt": "2026-11-28T02:00:00Z",
  "estimatedServiceDurationSeconds": 1800
}
~~~

**Lưu ý:** các thời điểm được xác định bằng quy tắc zone áp dụng cho ngày đó. Khi A chuyển sang cửa hàng ở một vùng có DST, cần kiểm tra trường hợp giờ không tồn tại hoặc lặp lại.

### 15.2. Tại sao không chỉ gửi offset?

Nếu lịch lặp “giao hàng mỗi thứ Hai lúc 09:00 theo giờ New York”, offset của tuần này không thể làm quy tắc cho mọi tuần. Cần zone cùng quy tắc lặp, và có thể thêm ngày bắt đầu, ngày kết thúc, ngày nghỉ và chính sách khi thay đổi giờ.

### 15.3. Tại sao không chỉ gửi instant UTC?

Nếu chỉ định một **chuyến giao duy nhất đã được chốt**, `scheduledAt` UTC có thể đủ để thực thi. Nhưng nếu nghiệp vụ yêu cầu giữ nguyên “09:00 theo giờ cửa hàng” khi lịch được dời sang tuần sau, cần thêm **ý định lịch địa phương**. Tùy use case, có thể lưu cả hai và nêu rõ field nào là nguồn sự thật.

### 15.4. Tiêu chí nghiệm thu

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Chuỗi `2026-11-28` cho deliveryDate | Được parse thành date-only, không tự đổi ngày vì UTC |
| `2026-11-27T09:30:00+07:00` | Tương đương instant `2026-11-27T02:30:00Z` |
| `2026-02-29` | Bị từ chối vì ngày không tồn tại |
| Local time New York tại DST gap | Bị từ chối hoặc theo chính sách được mô tả, không âm thầm suy đoán |
| Local time New York tại DST overlap | Chọn đúng instant theo offset/chính sách |
| Thời lượng `1800` giây | Được hiểu là 30 phút thực, không phải 1800 milliseconds |
| Khoảng nửa mở `[start,end)` | Sự kiện đúng bằng `end` không thuộc khoảng trước |
| Giao dịch qua nửa đêm UTC | Ngày kinh doanh vẫn dùng zone đã công bố |
| Client clock sai | Không vượt qua kiểm tra quyền/hết hạn chỉ bằng thời gian client |
| Chuỗi timestamp độ chính xác cao | Được làm tròn/cắt theo quy tắc đã công bố |

## 16. Ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Date-only là nửa đêm UTC.” | Date-only là ngày lịch, không tự có instant |
| “Time zone và UTC offset giống nhau.” | Offset chỉ là độ lệch ở một thời điểm; zone chứa quy tắc thời gian |
| “Có `Z` nghĩa là giờ của người dùng.” | `Z` là UTC, phải đổi sang zone hiển thị phù hợp |
| “Local date-time luôn đổi được thành đúng một instant.” | DST có thể tạo gap hoặc overlap |
| “Mỗi ngày luôn dài đúng 24 giờ.” | Ngày lịch ở một số zone có thể dài 23/25 giờ do DST |
| “Một tháng bằng 30 ngày.” | Calendar month có số ngày biến đổi |
| “Unix timestamp không cần ghi đơn vị.” | Seconds/milliseconds/microseconds dễ bị nhầm |
| “JSON number biểu diễn chính xác mọi 64-bit integer.” | Nhiều runtime dùng số thực double có giới hạn integer an toàn |
| “String date hợp regex là ngày hợp lệ.” | Cần kiểm tra ngày lịch, leap year và giá trị range |
| “JWT exp dùng milliseconds của JavaScript.” | NumericDate dùng đơn vị giây theo JWT |
| “Nếu DB lưu timestamp thì giữ cả IANA zone.” | Tùy kiểu dữ liệu và DBMS, không nên tự suy ra |
| “Nhiều chữ số sau dấu chấm nghĩa là đồng hồ chính xác hơn.” | Độ phân giải serialization khác độ đúng của đồng hồ |
| “Dùng thời gian client để quyết định hạn là đủ.” | Cần nguồn thời gian tin cậy và quy tắc server |
| “Đổi epoch seconds sang ISO string chỉ là đổi hình thức.” | Có thể phá schema, client và ngữ nghĩa nếu chuyển sai |
| “`Retry-After: 30` là một timestamp.” | Đây là delta-seconds, tức thời gian chờ 30 giây |

## 17. Câu hỏi tự kiểm tra

**Câu 1.** `2026-11-27T09:30:00+07:00` tương đương instant nào ở UTC?

**Trả lời:** `2026-11-27T02:30:00Z`. Offset +07:00 nghĩa là đồng hồ địa phương nhanh hơn UTC bảy giờ.

**Câu 2.** Ngày sinh `1998-02-15` nên lưu dưới dạng ngày lịch hay instant UTC nửa đêm?

**Trả lời:** Ngày lịch. Chuyển thành UTC nửa đêm dễ làm lệch ngày khi hiển thị ở zone khác.

**Câu 3.** Lịch “09:00 mỗi thứ Hai tại New York” có thể lưu một offset `-05:00` cho cả năm?

**Trả lời:** Không nên. Cần zone `America/New_York` và quy tắc lặp, vì offset thay đổi theo DST.

**Câu 4.** `P1M` và `PT1M` cùng là một phút?

**Trả lời:** Không. `P1M` là một tháng trong phần ngày lịch, còn `PT1M` là một phút.

**Câu 5.** Khi cửa hàng cần TTL chính xác 24 giờ, nên cộng một ngày lịch hay 86.400 giây?

**Trả lời:** Nên dùng elapsed duration 86.400 giây (hoặc instant hạn được tính từ duration) nếu hợp đồng thực sự yêu cầu đúng 24 giờ.

**Câu 6.** Local time `2026-11-01T01:30` trong `America/New_York` có thể có hai instant. API nên làm gì?

**Trả lời:** Yêu cầu offset hoặc áp dụng chính sách phân biệt giờ lặp đã công bố, không tự chọn tùy tiện.

**Câu 7.** Đối tác gửi `createdAt: 1795746600000`, còn API đang mong seconds. Có nên đoán từ độ dài số?

**Trả lời:** Không. Phải dùng tên/kiểu/đơn vị trong hợp đồng và validation. Đơn vị milliseconds có thể tạo sai lệch nghiêm trọng nếu được hiểu là seconds.

**Câu 8.** API trả `Retry-After: Fri, 27 Nov 2026 09:01:00 GMT` và JSON `expiresAt: "2026-11-27T09:01:00Z"`. Hai trường dùng cùng định dạng?

**Trả lời:** Không. Header dùng **HTTP-date**, còn JSON dùng chuỗi RFC 3339. Chúng có thể chỉ cùng instant nhưng cú pháp khác nhau.

## 18. Checklist thiết kế dữ liệu thời gian

- [ ] Mỗi field được phân loại rõ: **date-only, local time, local date-time, instant, duration hay period**.
- [ ] Timestamps biểu thị instant có **offset rõ ràng** hoặc dùng UTC `Z`.
- [ ] Date-only không bị tự đổi thành UTC midnight.
- [ ] Với lịch theo giờ địa phương, có **IANA time zone ID** và chính sách DST.
- [ ] Đã xác định cách xử lý **giờ không tồn tại, giờ lặp lại** và thời gian lịch thay đổi.
- [ ] Với epoch số, **đơn vị và độ chính xác** nằm trong tên/schema/hợp đồng.
- [ ] Tránh vượt giới hạn integer chính xác của các runtime liên quan.
- [ ] Duration và calendar period được phân biệt, nhất là **P1D/PT24H** và **P1M/PT1M**.
- [ ] Hạn cuối, cửa sổ hiệu lực và khoảng lọc có quy ước **inclusive/exclusive** rõ.
- [ ] Ngày cuối tháng, ngày nhuận và ranh giới năm được kiểm thử.
- [ ] Parse nghiêm các giá trị không hợp lệ, không lấy timezone mặc định của máy chủ khi thiếu input.
- [ ] OpenAPI/schema mô tả format phù hợp; server vẫn **thực thi validation thực tế**.
- [ ] Phân biệt **HTTP-date headers** với JSON RFC 3339; hiểu `Retry-After` hai dạng.
- [ ] TTL, token expiry, idempotency window và clock skew có chính sách nhất quán.
- [ ] Dùng monotonic clock cho elapsed time trong tiến trình khi thích hợp.
- [ ] Lưu giữ ý định giờ địa phương khi nghiệp vụ cần, không chỉ instant UTC.
- [ ] Các thay đổi định dạng, độ chính xác, offset hay chính sách zone được kiểm thử như **thay đổi tương thích hợp đồng**.

## 19. Kết luận

**“Ngày”, “giờ”, “thời điểm” và “thời lượng” không thể thay thế nhau.** Date-only trả lời câu hỏi ngày lịch; local time và time zone mô tả giờ theo đồng hồ địa phương; instant xác định điểm trên trục thời gian; duration đo thời gian đã trôi qua; calendar period diễn tả sự thay đổi theo lịch.

Một API tích hợp đáng tin phải ghi rõ **định dạng, offset/zone, đơn vị, độ chính xác, ranh giới khoảng, quy tắc DST và cách xử lý lỗi**. Với sự kiện đã xảy ra, instant UTC thường tiện cho audit và trao đổi. Với lịch hẹn tương lai hoặc hoạt động lặp, giữ **IANA zone và ý định giờ địa phương** khi cần. Với timeout/TTL, dùng **thời lượng thực** và cơ chế đồng hồ thích hợp. Khi những nghĩa này được thể hiện trong schema và ví dụ, các hệ thống có thể phối hợp đúng dù khác ngôn ngữ lập trình, nơi triển khai và quy tắc thời gian.

**Tài liệu tham khảo định hướng:** RFC 3339 (*Date and Time on the Internet: Timestamps*); ISO 8601 (biểu diễn ngày giờ và thời lượng); RFC 9110 (*HTTP Semantics*, HTTP-date và Retry-After); RFC 7519 (*JSON Web Token*, NumericDate); OpenAPI Specification 3.1/JSON Schema; IANA Time Zone Database. Các trường, URI, lỗi và chính sách minh họa trong bài cần được xác nhận lại với hợp đồng API thực tế.
