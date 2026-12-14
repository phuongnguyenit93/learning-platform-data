# Đồng hồ, múi giờ, locale và dữ liệu phụ thuộc thời điểm

Một học viên nộp bài lúc 23:58 theo giờ Việt Nam, nhưng máy chủ lưu timestamp theo UTC. Giảng viên xem lịch sử vào ngày hôm sau và thấy bản ghi nằm ở ngày khác. Một lịch học định kỳ lúc 09:00 tại Thành phố Hồ Chí Minh có thể bị hiển thị thành 10:00 sau khi người dùng đổi múi giờ. Một bài kiểm tra hạn nộp chạy đúng vào thời điểm deadline có thể lúc PASS, lúc FAIL nếu đồng hồ test và đồng hồ ứng dụng khác nhau vài giây. Một báo cáo doanh thu theo tháng có thể sai khi hệ thống dùng timezone hoặc lịch làm việc không đúng.

Thời gian là dữ liệu có ngữ nghĩa, không chỉ là một chuỗi ký tự hoặc con số. Muốn kiểm thử đúng, cần phân biệt **thời điểm tuyệt đối (instant)** với **ngày giờ dân sự (civil date/time)**, hiểu UTC, offset và timezone, kiểm soát đồng hồ, xác định locale, lịch và quy tắc định dạng, đồng thời chuẩn bị dữ liệu phụ thuộc thời điểm có thể tái hiện.

Bài học này trình bày cách thiết kế và thực hiện kiểm thử cho chức năng liên quan đồng hồ, múi giờ, locale và dữ liệu biến đổi theo thời gian. Nội dung bao gồm timestamp, daylight saving time (DST), ngày giờ mơ hồ hoặc không tồn tại, phép tính lịch, ngày làm việc, thời điểm hết hạn, dữ liệu hiệu lực theo thời gian, clock skew giữa các service, độ chính xác lưu trữ và các kỹ thuật kiểm soát thời gian trong test.

Bài học thuộc chương **Độ ổn định và tin cậy** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Mục tiêu là làm cho các kết quả phụ thuộc thời gian có thể kiểm chứng, tái hiện và giải thích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt instant, local date/time, date-only, time-only, duration và period.
2. Giải thích vai trò của UTC, timezone identifier, UTC offset và daylight saving time.
3. Nhận diện thời điểm mơ hồ hoặc không tồn tại khi chuyển đổi timezone.
4. Phân biệt locale với timezone và chọn quy tắc định dạng/parsing phù hợp.
5. Thiết kế test cho deadline, expiry, lịch định kỳ, ngày làm việc và khoảng thời gian.
6. Dùng fixed clock, controllable clock và time provider để tạo test có tính xác định.
7. Kiểm tra độ chính xác timestamp, rounding, clock skew và thứ tự sự kiện.
8. Chuẩn bị fixture cho dữ liệu có hiệu lực theo thời gian, dữ liệu lịch sử và dữ liệu thay đổi theo ngày.
9. Phân biệt lỗi ứng dụng với sai lệch đồng hồ, timezone, locale hoặc môi trường.
10. Xây dựng ma trận kiểm thử thời gian theo boundary, timezone, locale và rủi ro.

## 1. Thời gian là một phần của test data

Một test case có thể có input là ngày sinh, deadline, thời điểm tạo đơn, ngày thanh toán, thời gian phiên đăng nhập hoặc lịch chạy job. Các giá trị này có thể thay đổi ý nghĩa tùy timezone, locale, calendar và thời điểm thực thi.

Ví dụ, chuỗi 2026-12-14T09:00:00 có thể là:

- 09:00 theo UTC.
- 09:00 theo giờ Việt Nam.
- 09:00 theo timezone của người dùng.
- Một local date/time chưa được gắn timezone.

Nếu hệ thống không xác định rõ ngữ nghĩa, hai thành phần có thể hiểu cùng chuỗi theo hai cách khác nhau.

### 1.1. Các khái niệm thời gian cơ bản

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Instant | Một điểm duy nhất trên trục thời gian toàn cầu | 2026-12-14T02:00:00Z |
| Local date/time | Ngày và giờ theo lịch/đồng hồ địa phương, chưa nhất thiết xác định instant | 2026-12-14 09:00 |
| Date-only | Một ngày lịch, không có giờ | 2026-12-14 |
| Time-only | Giờ trong ngày, không có ngày | 09:00 |
| Duration | Khoảng thời gian đo được giữa hai instant | 90 phút |
| Period | Khoảng theo đơn vị lịch | 1 tháng, 1 năm |
| Timezone | Quy tắc ánh xạ giữa instant và giờ địa phương theo địa điểm/lịch sử | Asia/Ho_Chi_Minh |
| UTC offset | Chênh lệch tại một thời điểm so với UTC | +07:00 |
| Locale | Quy tắc ngôn ngữ và trình bày dữ liệu | vi-VN |

Không nên thay thế các kiểu này cho nhau. Một ngày sinh thường là date-only; một thời điểm thanh toán là instant; lịch học hằng tuần lúc 09:00 có thể là local time gắn với timezone của cơ sở đào tạo.

### 1.2. Instant và local date/time khác nhau

Instant xác định một thời điểm không phụ thuộc nơi hiển thị. Local date/time biểu diễn điều con người nhìn thấy trên đồng hồ và lịch ở một nơi.

Ví dụ:

- Instant: 2026-12-14T02:00:00Z.
- Tại Asia/Ho_Chi_Minh: 2026-12-14 09:00 +07:00.

Hai cách viết trên biểu diễn cùng một instant. Nhưng local date/time 2026-12-14 09:00 nếu không có timezone thì chưa đủ để xác định instant.

### 1.3. Date-only không phải midnight UTC

Ngày sinh 2000-05-10 thường chỉ là ngày trên lịch. Nếu lưu thành 2000-05-10T00:00:00Z rồi hiển thị ở timezone khác, ngày có thể thành 09-05 hoặc 10-05 tùy offset. Điều đó có thể làm sai tuổi hoặc báo cáo.

Hãy dùng kiểu date-only cho khái niệm chỉ có ngày. Chỉ chuyển thành instant khi nghiệp vụ xác định một thời điểm cụ thể, ví dụ bắt đầu hiệu lực lúc 00:00 tại timezone của tổ chức.

## 2. UTC, offset và timezone

### 2.1. UTC là mốc tham chiếu

UTC (Coordinated Universal Time) là mốc tham chiếu phổ biến để lưu và trao đổi instant. Hệ thống thường lưu timestamp theo UTC rồi chuyển sang local time khi hiển thị.

Ví dụ:

~~~text
Instant UTC:       2026-12-14T02:00:00Z
Local time HCMC:   2026-12-14T09:00:00+07:00
~~~

Khi test API hoặc database, cần xác minh hệ thống có chuyển đổi nhất quán hay không. Không nên giả định mọi timestamp có hậu tố Z hoặc offset đều được xử lý đúng chỉ vì chuỗi có vẻ hợp lệ.

### 2.2. UTC offset là gì?

UTC offset là độ chênh lệch tại một thời điểm giữa local time và UTC. Ví dụ +07:00 nghĩa là local time nhanh hơn UTC bảy giờ.

Offset đơn lẻ không mô tả đầy đủ timezone. Một timezone có thể đổi offset theo lịch sử hoặc quy tắc DST. Nếu lưu chỉ +07:00, hệ thống không thể tự suy ra quy tắc lịch sử/tương lai của một địa điểm.

### 2.3. Dùng timezone identifier thay vì offset cố định khi cần quy tắc địa phương

Timezone identifier như Asia/Ho_Chi_Minh hoặc Europe/Paris đại diện bộ quy tắc timezone có tên, bao gồm các thay đổi theo lịch sử và chính sách. Tên timezone được cung cấp bởi cơ sở dữ liệu timezone như IANA Time Zone Database.

Nếu nghiệp vụ là “lớp bắt đầu lúc 09:00 tại địa điểm tổ chức”, nên lưu local time và timezone identifier, sau đó tính instant tương ứng cho từng ngày. Nếu chỉ lưu +07:00, ứng dụng có thể không đáp ứng đúng khi quy tắc timezone thay đổi trong tương lai.

### 2.4. Test chuyển đổi UTC ↔ local

Kiểm tra cả hai chiều:

1. Gửi instant UTC và xác minh local time hiển thị đúng.
2. Nhập local date/time cùng timezone và xác minh instant được lưu đúng.
3. Đọc lại dữ liệu và xác minh round-trip không làm đổi instant.
4. Kiểm tra offset được áp dụng tại đúng ngày, không dùng offset hiện tại cho ngày lịch sử.

Ví dụ test:

~~~python
instant = parse_instant("2026-12-14T02:00:00Z")
local = convert_to_zone(instant, "Asia/Ho_Chi_Minh")

assert local.date == "2026-12-14"
assert local.time == "09:00"
assert local.offset == "+07:00"
~~~

Mã trên minh họa ý tưởng; API cụ thể phụ thuộc ngôn ngữ và thư viện thời gian.

## 3. Daylight saving time và các local time đặc biệt

Một số timezone thay đổi đồng hồ theo mùa. Khi đồng hồ chuyển sang giờ mùa hè hoặc trở lại giờ chuẩn, có thể xuất hiện khoảng local time không tồn tại hoặc lặp lại hai lần.

### 3.1. Nonexistent local time

Khi đồng hồ nhảy tiến, một khoảng giờ địa phương có thể bị bỏ qua. Ví dụ, tại một timezone giả định chuyển từ 01:59 lên 03:00, local time 02:30 không tồn tại trong ngày đó.

Hệ thống phải có chính sách:

- Từ chối local time không tồn tại.
- Tự điều chỉnh tới thời điểm hợp lệ kế tiếp.
- Áp dụng quy tắc khác đã được nghiệp vụ quy định.

Test cần xác minh chính sách cụ thể, không giả định mọi thư viện đều xử lý giống nhau.

### 3.2. Ambiguous local time

Khi đồng hồ quay lùi, một khoảng giờ địa phương có thể xuất hiện hai lần. Local time 01:30 có thể tương ứng hai instant khác nhau, mỗi instant có offset khác nhau.

Hệ thống cần biết cách phân giải:

- Chọn offset sớm hơn.
- Chọn offset muộn hơn.
- Yêu cầu người dùng chọn.
- Lưu lựa chọn hoặc fold/disambiguation flag theo API.

Nếu không có chính sách rõ, dữ liệu lịch hoặc giao dịch có thể bị tạo ở instant sai.

### 3.3. Ma trận kiểm thử DST

Với timezone có DST, chọn ít nhất:

- Thời điểm ngay trước khi chuyển đồng hồ.
- Local time nằm trong khoảng bị bỏ qua.
- Thời điểm ngay sau khi chuyển.
- Local time xuất hiện hai lần.
- Hai instant tương ứng với hai lần local time lặp.
- Một ngày bình thường ở mùa còn lại.

Không chỉ test ngày hiện tại. Quy tắc DST thay đổi theo năm và có thể được cập nhật trong timezone database.

### 3.4. Timezone database có thể thay đổi

Một thay đổi chính sách có thể làm timezone database được cập nhật. Kết quả chuyển đổi một local date/time trong tương lai có thể thay đổi theo phiên bản dữ liệu timezone mới.

Với hệ thống lập lịch dài hạn, ghi nhận timezone identifier và chính sách xử lý khi quy tắc địa phương thay đổi. Test nên bao gồm việc cập nhật timezone database ở môi trường kiểm thử và đánh giá các lịch đã lưu.

## 4. Locale không phải timezone

Locale quyết định cách ngôn ngữ và dữ liệu được trình bày hoặc phân tích. Timezone quyết định cách ánh xạ instant sang giờ địa phương. Hai khái niệm độc lập.

Ví dụ:

- Locale vi-VN và timezone Asia/Ho_Chi_Minh.
- Locale en-US và timezone Asia/Ho_Chi_Minh.
- Locale vi-VN và timezone America/Los_Angeles.

Một người dùng có thể chọn ngôn ngữ tiếng Việt nhưng đang ở một timezone khác. Không suy ra timezone chỉ từ locale hoặc ngôn ngữ.

### 4.1. Định dạng ngày

Cùng một ngày có thể được trình bày:

- 14/12/2026.
- 12/14/2026.
- 2026-12-14.
- 14 tháng 12, 2026.

Nếu test so sánh chuỗi hiển thị, cần đặt locale rõ. Nếu test kiểm tra API contract, nên ưu tiên định dạng chuẩn được hợp đồng quy định, thường là ISO 8601 cho timestamp.

### 4.2. Parsing ngày mơ hồ

Chuỗi 04/05/2026 có thể được hiểu là ngày 4 tháng 5 hoặc ngày 5 tháng 4 tùy locale. Test parsing cần xác định:

- Locale được áp dụng.
- Format được chấp nhận.
- Có cho phép format mơ hồ không.
- Khi sai format, error code/message nào được trả.
- Input có được normalize trước khi lưu không.

Không dùng locale mặc định của máy chạy test làm expected. Đặt locale tường minh trong fixture hoặc request context.

### 4.3. Định dạng số và tiền tệ

Locale có thể ảnh hưởng:

- Dấu phân cách hàng nghìn.
- Dấu thập phân.
- Vị trí ký hiệu tiền.
- Khoảng trắng và ký tự Unicode.
- Số chữ số thập phân.

Ví dụ số 1.234,50 và 1,234.50 có thể biểu diễn cùng giá trị theo quy ước khác nhau. Test cần phân biệt numeric value với formatted string.

### 4.4. Ngôn ngữ, plural và calendar

Locale còn có thể ảnh hưởng:

- Tên tháng và thứ.
- Quy tắc số ít/số nhiều.
- Lịch được dùng.
- First day of week.
- Lịch hiển thị theo tuần.
- Chữ số và cách viết.

Nếu sản phẩm hỗ trợ nhiều locale, cần có ma trận cho các format quan trọng. Không cần nhân toàn bộ test nghiệp vụ theo mọi locale; ưu tiên format/parsing, ngày giờ, tiền tệ và luồng có rủi ro.

## 5. Phép tính thời gian: duration và calendar period

### 5.1. Duration là khoảng thời gian đo được

Duration thường được biểu diễn bằng số giây, mili giây hoặc đơn vị nhỏ hơn. Ví dụ:

- Timeout 30 giây.
- Session tồn tại 15 phút.
- Thời gian xử lý 2,4 giây.

Phép cộng duration với instant thường xác định được:

~~~text
expires_at = issued_at + 15 minutes
~~~

Nhưng nếu tính theo local calendar, không phải lúc nào một ngày cũng tương đương 24 giờ do DST hoặc quy tắc lịch.

### 5.2. Period là khoảng theo lịch

Period như một tháng hoặc một năm được tính theo calendar, không phải một số giây cố định.

Ví dụ:

- Thêm một ngày vào ngày 10 tháng 3.
- Thêm một tháng vào ngày 31 tháng 1.
- Gia hạn một năm cho ngày 29 tháng 2.

Các trường hợp này cần chính sách khi ngày đích không tồn tại:

- Chuyển tới ngày cuối cùng của tháng.
- Giữ ngày trong tháng kế tiếp nếu hợp lệ.
- Từ chối.
- Áp dụng quy tắc nghiệp vụ riêng.

Test cần nêu rõ expected theo policy.

### 5.3. Inclusive và exclusive boundaries

Deadline có thể được định nghĩa:

- Cho phép nộp khi now <= deadline.
- Chỉ cho phép nộp khi now < deadline.

Hai quy tắc khác nhau đúng tại thời điểm deadline. Test nên có:

1. Một instant trước deadline.
2. Chính xác tại deadline.
3. Một instant sau deadline.

Tương tự, khoảng hiệu lực có thể là [start, end), nghĩa là start inclusive và end exclusive. Không suy đoán từ cách hiển thị ngày.

### 5.4. Ngày làm việc và ngày nghỉ

Một quy tắc “xử lý trong ba ngày làm việc” cần calendar, timezone và danh sách ngày nghỉ. Ba ngày lịch không tương đương ba ngày làm việc.

Test phải xác định:

- Calendar quốc gia hoặc tổ chức.
- Ngày cuối tuần.
- Holiday set và version.
- Giờ bắt đầu/kết thúc ngày làm việc.
- Cut-off time.
- Timezone của tổ chức.
- Cách tính khi bắt đầu vào cuối tuần/ngày nghỉ.

Holiday calendar là dữ liệu phụ thuộc thời điểm, cần version hóa hoặc ghi nguồn cập nhật.

## 6. Clock control: làm cho test có tính xác định

### 6.1. Vì sao không nên phụ thuộc đồng hồ thật?

Test dùng thời gian thực có thể:

- Chạy qua boundary trong lúc thực thi.
- Thất bại khi máy chậm hoặc CI queue lâu.
- Phụ thuộc timezone của runner.
- Khó kiểm tra token hết hạn mà không chờ.
- Khó tái hiện bug xảy ra tại một thời điểm cụ thể.

Thay vì chờ, dùng clock abstraction để test chọn instant.

### 6.2. Fixed clock

Fixed clock luôn trả cùng instant:

~~~python
class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now(self):
        return self.instant
~~~

Test có thể đặt instant trước deadline, tại deadline hoặc sau deadline. Cùng fixture cho kết quả lặp lại.

### 6.3. Mutable/controllable clock

Một clock có thể tiến hoặc lùi theo kịch bản:

~~~python
class TestClock:
    def __init__(self, instant):
        self.current = instant

    def now(self):
        return self.current

    def advance_seconds(self, seconds):
        self.current += seconds
~~~

Ví dụ test session:

1. Cố định clock tại 09:00.
2. Phát hành session có TTL 15 phút.
3. Xác minh session còn hợp lệ ở 09:14:59.
4. Tiến clock tới 09:15:00.
5. Xác minh chính sách expiry tại boundary.

Nếu nghiệp vụ dùng wall clock và monotonic clock khác nhau, không nên dùng một loại clock cho mọi phép đo.

### 6.4. Wall clock và monotonic clock

Wall clock biểu diễn thời gian lịch (ví dụ timestamp UTC), có thể được điều chỉnh bởi đồng bộ thời gian hoặc quản trị hệ thống. Monotonic clock chỉ đảm bảo tiến về phía trước và phù hợp đo elapsed duration/timeout.

Dùng:

- Wall clock cho timestamp, deadline theo lịch, thời điểm tạo.
- Monotonic clock cho timeout, elapsed time và đo thời lượng.

Không đo timeout bằng cách trừ hai wall-clock timestamps nếu đồng hồ có thể bị chỉnh lùi hoặc nhảy tiến.

### 6.5. Tiêm clock ở một ranh giới thống nhất

Nếu mỗi module tự gọi system clock, test có thể đặt clock cho service A nhưng service B vẫn đọc giờ thật. Hãy đưa time provider qua dependency injection hoặc một abstraction thống nhất ở ranh giới phù hợp.

Đối với hệ thống nhiều service, clock test của một process không tự động điều khiển clock của service khác. Cần test interface hoặc cơ chế mô phỏng riêng cho từng service.

## 7. Kiểm thử deadline, expiry và time-to-live

### 7.1. Deadline

Với deadline D, thiết kế ba condition:

| Condition | Instant test | Expected |
| --- | --- | --- |
| Trước hạn | D trừ một đơn vị precision | Được chấp nhận |
| Đúng hạn | D | Theo quy tắc inclusive/exclusive |
| Quá hạn | D cộng một đơn vị precision | Bị từ chối |

Chọn đơn vị precision theo contract, ví dụ giây hoặc mili giây. Không dùng sleep 1 second nếu có thể điều khiển clock.

### 7.2. Session/token expiry

Kiểm tra:

- Token hợp lệ ngay sau khi phát hành.
- Token còn hiệu lực ngay trước expiry.
- Token tại expiry theo semantics.
- Token sau expiry.
- Clock skew allowance nếu có.
- Refresh token và access token có TTL khác nhau.
- Thu hồi token trước expiry.

Nếu hệ thống cho phép clock skew grace period, test cả trước và sau biên grace.

### 7.3. Cache TTL

Cache có thể hết hạn theo thời gian hoặc được làm mới khi truy cập. Test cần phân biệt:

- TTL bắt đầu lúc ghi hay lúc đọc.
- Sliding expiration hay absolute expiration.
- Cache stale được phục vụ hay bị loại bỏ.
- Invalidation thủ công.
- Clock nguồn của cache.

Không giả định cache hết hạn đúng từng millisecond nếu implementation có scheduler/cleanup bất đồng bộ. Expected cần phản ánh contract và độ trễ cho phép.

### 7.4. License, subscription và quyền theo thời hạn

Test subscription:

- Có hiệu lực từ start inclusive hay exclusive.
- Hết hạn tại instant nào.
- Gia hạn trước/sau expiry.
- Grace period.
- Thay đổi timezone hiển thị nhưng không thay instant.
- Thanh toán chậm hoặc event đến trễ.

Đây là nhóm rủi ro cao vì có thể ảnh hưởng quyền truy cập và doanh thu.

## 8. Lịch định kỳ và background jobs

### 8.1. Lịch theo instant hay local time?

“Chạy lúc 02:00 UTC mỗi ngày” là lịch theo UTC. “Gửi thông báo lúc 09:00 giờ địa phương của học viên” là lịch theo local time và timezone của người dùng.

Hai loại có hành vi khác nhau khi timezone thay đổi hoặc DST xảy ra. Test cần ghi rõ lịch được định nghĩa theo:

- UTC.
- Timezone của tổ chức.
- Timezone của người dùng.
- Local time không gắn timezone.

### 8.2. Daily/weekly/monthly schedules

Các trường hợp:

- Hàng ngày vào một giờ.
- Thứ Hai hàng tuần.
- Ngày đầu tháng.
- Ngày cuối tháng.
- Ngày làm việc đầu tiên.
- Mỗi 24 giờ kể từ lần chạy trước.

“Mỗi ngày” có thể có nghĩa cùng local time mỗi ngày hoặc cứ sau 24 giờ. Hai nghĩa khác nhau quanh DST.

### 8.3. Missed execution và catch-up

Nếu worker ngừng hoạt động trong thời gian lịch cần chạy, khi khởi động lại:

- Có chạy bù mọi lần bị lỡ?
- Chỉ chạy lần gần nhất?
- Bỏ qua nếu quá hạn?
- Có giới hạn số lần catch-up?
- Làm sao tránh chạy trùng khi nhiều worker cùng hoạt động?

Test nên mô phỏng clock, scheduler và worker restart; kiểm tra số lần thực thi và idempotency.

### 8.4. Scheduler không phải đồng hồ

Clock xác định thời điểm; scheduler quyết định khi nào công việc được dispatch. Test clock không tự động làm scheduler thật chạy ngay. Cần abstraction hoặc test harness cho scheduler, đồng thời có integration test để xác minh scheduler thật được cấu hình đúng.

## 9. Timestamp, precision và thứ tự sự kiện

### 9.1. Độ chính xác lưu trữ

Các hệ thống có thể lưu timestamp ở precision khác nhau:

- Giây.
- Millisecond.
- Microsecond.
- Nanosecond.

Nếu ứng dụng phát timestamp nanosecond nhưng database lưu microsecond, round-trip có thể mất phần precision. Test phải xác định precision contract và expected sau khi lưu/đọc.

### 9.2. Rounding và truncation

Rounding làm tròn theo quy tắc; truncation cắt phần precision vượt mức. Hai phép này có thể tạo kết quả khác nhau.

Ví dụ một timestamp 10:00:00.987654 có thể được lưu:

- 10:00:00.987 nếu truncate tới millisecond.
- 10:00:00.988 nếu round tới millisecond theo quy tắc gần nhất.

Test boundary để xác minh semantics. Không dùng so sánh gần đúng nếu contract yêu cầu quy tắc rounding cụ thể.

### 9.3. Clock skew giữa các service

Hai máy có thể lệch đồng hồ vài mili giây hoặc nhiều hơn. Nếu service A phát event với timestamp, service B nhận event và ghi timestamp riêng, thứ tự timestamp không nhất thiết phản ánh thứ tự nhân quả.

Test cần phân biệt:

- Event creation time.
- Event publication time.
- Receive time.
- Processing time.
- Database commit time.

Không dùng timestamp đơn lẻ để suy ra thứ tự nhân quả nếu hệ thống không bảo đảm clock synchronization. Có thể dùng sequence number, version, offset hoặc correlation/causation ID.

### 9.4. Monotonicity và ordering

Một số hành vi cần timestamp không giảm hoặc sequence tăng:

- Version cập nhật record.
- Số thứ tự event.
- Thời gian audit.
- Lịch sử thay đổi.

Nếu contract chỉ bảo đảm thứ tự theo sequence, hãy assert sequence. Nếu cần timestamp tăng, định nghĩa cách xử lý nhiều event cùng instant hoặc precision bị làm tròn.

### 9.5. NTP và môi trường

NTP hoặc cơ chế đồng bộ thời gian giúp máy chủ gần cùng một chuẩn. Tuy nhiên, môi trường test vẫn có thể có clock drift hoặc đồng hồ bị điều chỉnh. Ghi nhận nguồn đồng bộ và độ lệch khi kiểm thử timeout, distributed systems hoặc audit chronology.

## 10. Dữ liệu phụ thuộc thời điểm và dữ liệu có hiệu lực

### 10.1. Effective-dated data

Một bản ghi có thể có:

- valid_from: thời điểm bắt đầu hiệu lực.
- valid_to: thời điểm hết hiệu lực.
- recorded_at: thời điểm hệ thống ghi nhận.
- updated_at: thời điểm cập nhật.

Các trường này không đồng nghĩa. Ví dụ một mức học phí có hiệu lực từ ngày 01/01 nhưng được nhập vào hệ thống ngày 15/12 trước đó. Test cần xác định query tại thời điểm nào và theo chiều thời gian nào.

### 10.2. Valid time và transaction time

Trong mô hình temporal data:

- Valid time mô tả thời gian một sự kiện/giá trị có hiệu lực trong thế giới nghiệp vụ.
- Transaction time mô tả thời gian dữ liệu được lưu hoặc ghi nhận trong hệ thống.

Ví dụ một quyết định có hiệu lực từ ngày 1 tháng 3 nhưng được nhập ngày 5 tháng 3. Báo cáo “điều gì có hiệu lực ngày 2 tháng 3?” khác báo cáo “hệ thống đã biết gì vào ngày 2 tháng 3?”.

Test cần chọn đúng chiều thời gian. Với dữ liệu hai chiều, có thể cần truy vấn theo cả valid time và transaction time.

### 10.3. Dữ liệu lịch sử và dữ liệu hiện tại

Khi một giá trị thay đổi theo thời gian, test cần biết:

- Giá trị hiện tại.
- Giá trị tại một instant trong quá khứ.
- Giá trị dự kiến trong tương lai.
- Lịch sử thay đổi.
- Quy tắc backdate hoặc future-date.

Không chỉ cập nhật fixture hiện tại nếu mục tiêu là kiểm tra lịch sử. Dùng dữ liệu có các mốc hiệu lực rõ và không chồng lấn ngoài quy tắc.

### 10.4. Dữ liệu bên ngoài thay đổi theo thời gian

Ví dụ:

- Tỷ giá.
- Lịch ngày nghỉ.
- Giá sản phẩm theo thời kỳ.
- Hạn mức.
- Subscription status.
- Danh sách khóa học mở đăng ký.
- Chính sách thuế.

Để test tái hiện, ghi version/source và thời điểm snapshot của dữ liệu. Không lấy tỷ giá hoặc holiday calendar trực tiếp từ nguồn live trong test regression mà không cố định expected.

## 11. Locale và timezone trong test environment

### 11.1. Cấu hình tường minh

Mỗi test có liên quan nên khai báo:

- Locale.
- Timezone identifier.
- Calendar system nếu khác mặc định.
- Clock instant.
- Decimal/currency format nếu có.
- Encoding.

Không để kết quả phụ thuộc cấu hình máy runner hoặc trình duyệt cá nhân.

### 11.2. Ma trận locale/timezone

Chọn các cặp đại diện theo risk:

| Locale | Timezone | Mục tiêu |
| --- | --- | --- |
| vi-VN | Asia/Ho_Chi_Minh | Định dạng và giờ địa phương chính |
| en-US | Asia/Ho_Chi_Minh | Tách locale khỏi timezone |
| vi-VN | UTC | Kiểm tra timezone khác locale |
| en-GB | Europe/London | Kiểm tra format và DST |
| ja-JP | Asia/Tokyo | Locale và lịch/format khác |

Đây là ma trận ví dụ. Chọn locale và timezone thực sự được sản phẩm hỗ trợ, không cần chạy mọi test nghiệp vụ trên mọi cặp.

### 11.3. Browser và server có thể khác locale/timezone

Frontend có thể định dạng theo browser locale/timezone; backend có thể dùng timezone tổ chức. Test cần ghi rõ nguồn của từng giá trị:

- Client gửi local date/time hay instant?
- Server parse theo timezone nào?
- API trả UTC hay local time?
- UI format theo preference nào?

Một lỗi thường gặp là browser hiển thị đúng nhưng backend lưu sai instant, hoặc API đúng nhưng UI dùng timezone máy chạy test không như kỳ vọng.

## 12. Thiết kế test case cho hành vi phụ thuộc thời gian

### 12.1. Các bước thiết kế

1. Xác định loại dữ liệu: instant, date-only, local time, duration hay period.
2. Xác định timezone/locale/calendar có ảnh hưởng.
3. Đọc rule về boundary, precision, DST và default.
4. Chọn clock có thể kiểm soát.
5. Chuẩn bị fixture với timestamp tường minh.
6. Xác định expected theo oracle độc lập.
7. Chạy các điểm trước, tại và sau boundary.
8. Thu actual ở response, persisted state và side effect.
9. Kiểm tra round-trip và chuyển đổi nếu có.
10. Lưu timezone database version, environment và clock context khi cần.

### 12.2. Boundary-value analysis

Với deadline D và precision một giây, chọn:

- D - 1 giây.
- D.
- D + 1 giây.

Với TTL 15 phút:

- 14:59.
- 15:00.
- 15:01.

Với ngày cuối tháng:

- Ngày 28/29/30/31 tùy tháng.
- Thêm một tháng.
- Thêm một ngày.

Với DST:

- Trước gap.
- Trong gap.
- Sau gap.
- Hai occurrence của ambiguous local time.

Boundary phải dựa trên precision và policy thực tế, không dùng mốc tùy tiện.

### 12.3. Equivalence partitions

Có thể chia các input:

- Instant hợp lệ trước hạn.
- Instant đúng hạn.
- Instant quá hạn.
- Timezone hợp lệ.
- Timezone identifier không hỗ trợ.
- Local time tồn tại.
- Local time không tồn tại.
- Local time mơ hồ.
- Locale được hỗ trợ.
- Locale không được hỗ trợ.

Chọn đại diện từ mỗi partition và bổ sung boundary/risk cao.

### 12.4. Kết hợp thời gian và dữ liệu nghiệp vụ

Test deadline không chỉ kiểm tra timestamp. Có thể cần:

- Actor có đúng role.
- Assignment ở trạng thái OPEN.
- Submission có dữ liệu hợp lệ.
- Deadline lấy từ đúng timezone.
- Trạng thái sau thao tác đúng.
- Không tạo bản ghi nếu đã quá hạn.

Giữ objective rõ: nếu mục tiêu là boundary của deadline, các dữ liệu khác cần được cố định để không làm nhiễu.

## 13. Các lỗi thường gặp và cách phân loại

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Ngày hiển thị lệch một ngày | Date-only bị đổi thành instant, timezone sai | Kiểm tra kiểu dữ liệu và conversion |
| Deadline lúc được lúc không | Clock thật, precision hoặc boundary không rõ | Fixed clock, log instant và timezone |
| Lịch họp lệch sau DST | Lưu instant thay vì local schedule hoặc ngược lại | Kiểm tra semantics lịch và timezone ID |
| Timestamp không tăng | Clock skew hoặc precision thấp | So sequence, monotonic clock và storage precision |
| Token hết hạn sớm | Clock skew, TTL hoặc grace policy | So issue/expiry/validation time |
| Báo cáo tháng sai | Timezone và khoảng ngày inclusive/exclusive | Xác định start/end instant của kỳ |
| Ngày nghỉ bị tính là ngày làm việc | Holiday dataset cũ hoặc sai calendar | Kiểm tra version holiday set |
| Locale parsing sai | Dùng locale mặc định của runner | Đặt locale tường minh |
| Job chạy hai lần | Catch-up hoặc scheduler concurrency | Idempotency và execution key |
| Test flaky quanh midnight | Test chạy qua boundary thật | Fixed clock hoặc timestamp fixture |

Không kết luận ngay đây là defect ứng dụng. Xác minh clock của runner, timezone, locale, timezone database, precision và dữ liệu fixture trước; sau đó đối chiếu actual với contract.

## 14. Ví dụ xuyên suốt: hạn nộp bài và lịch học

### 14.1. Hạn nộp bài

Một assignment có deadline được công bố là 23:59:59 ngày 14/12/2026 theo timezone Asia/Ho_Chi_Minh. Hệ thống lưu instant UTC.

Quy trình test:

1. Khai báo timezone identifier Asia/Ho_Chi_Minh.
2. Chuyển local deadline sang instant UTC bằng timezone database.
3. Inject fixed clock.
4. Tạo học viên ACTIVE và assignment OPEN.
5. Chạy test ở instant trước deadline, tại deadline và sau deadline.
6. Xác minh response, submission record và trạng thái.

Nếu policy cho phép nộp tới hết giây 23:59:59, cần xác định precision của clock và API. Nếu API nhận timestamp mili giây, mốc 23:59:59.500 có thể vẫn nằm trong ngày deadline nhưng sau thời điểm 23:59:59 chính xác. Expected phải làm rõ cách cắt hoặc làm tròn.

### 14.2. Lịch học định kỳ lúc 09:00

Một lớp học diễn ra lúc 09:00 mỗi thứ Hai tại timezone của cơ sở đào tạo.

Thiết kế dữ liệu nên lưu:

- Local time: 09:00.
- Ngày trong tuần: Monday.
- Timezone identifier của cơ sở.
- Quy tắc bắt đầu/kết thúc.
- Khoảng hiệu lực của lịch.

Khi sinh occurrence, hệ thống chuyển local date/time của từng ngày thành instant. Nếu timezone có DST, instant giữa các tuần có thể lệch nhau một số giờ nhưng local time vẫn giữ 09:00.

Nếu yêu cầu thực tế là “cứ sau 168 giờ”, đó là duration schedule khác. Test phải phân biệt hai semantics.

### 14.3. Báo cáo theo tháng

Báo cáo tháng 12 theo timezone của tổ chức cần xác định:

- Start instant: đầu ngày 01/12 theo timezone tổ chức.
- End instant: đầu ngày 01/01 tháng tiếp theo theo timezone đó.
- Quy tắc khoảng: start inclusive, end exclusive.

Query nên chọn record có instant nằm trong [start, end). Tránh tạo end bằng start cộng 30 ngày vì tháng có độ dài khác nhau.

## 15. Bài tập thực hành: kiểm thử ngày giờ và dữ liệu hiệu lực

Một hệ thống quản lý subscription có các quy tắc:

- Subscription có start date và end date theo timezone của tổ chức.
- Người dùng có thể xem thời hạn theo locale cá nhân.
- Quyền truy cập có hiệu lực từ start instant, hết tại end instant.
- Gia hạn một tháng theo calendar.
- Báo cáo doanh thu được nhóm theo tháng của tổ chức.

Thông tin ban đầu:

- Tổ chức dùng timezone Europe/Paris.
- Người dùng chọn locale vi-VN.
- API lưu timestamp UTC.
- Một subscription bắt đầu vào ngày cuối tháng.
- Nhóm phát hiện test gia hạn thất bại ở một số tháng nhưng không phải tháng khác.

### Câu hỏi

1. Vì sao locale vi-VN không có nghĩa timezone là Asia/Ho_Chi_Minh?
2. Cần phân biệt instant và date-only ở trường nào?
3. Cần test những boundary nào quanh start/end?
4. Vì sao gia hạn một tháng không thể thay bằng cộng 30 ngày?
5. Báo cáo tháng cần xác định khoảng thời gian ra sao?
6. Cần kiểm tra gì nếu failure chỉ xuất hiện quanh ngày cuối tháng hoặc khi timezone đổi DST?

### Lời giải định hướng

**1. Locale và timezone độc lập:** vi-VN quyết định format/ngôn ngữ; Europe/Paris quyết định quy tắc giờ địa phương của tổ chức. Người dùng có thể đọc tiếng Việt nhưng subscription vẫn theo timezone tổ chức.

**2. Kiểu dữ liệu:** start/end của quyền truy cập cần được chuyển thành instant rõ ràng; ngày bắt đầu theo lịch có thể được lưu như date-only cùng timezone/policy nếu nghiệp vụ định nghĩa theo ngày. UI display dùng locale người dùng nhưng không đổi instant nguồn.

**3. Boundary:** ngay trước start, tại start, ngay sau start; ngay trước end, tại end, ngay sau end. Xác định start/end inclusive hay exclusive và precision của timestamp.

**4. Calendar month khác 30 days:** tháng có 28, 29, 30 hoặc 31 ngày. Gia hạn từ ngày 31 cần policy khi tháng đích không có ngày 31, ví dụ chuyển tới ngày cuối tháng hoặc quy tắc khác được duyệt.

**5. Báo cáo tháng:** tính start instant của ngày đầu tháng và end instant của ngày đầu tháng kế tiếp theo timezone Europe/Paris; dùng khoảng [start, end) để tránh trùng record ở ranh giới.

**6. Điều tra:** kiểm tra timezone database version, DST gap/overlap, quy tắc ngày cuối tháng, local time mơ hồ, timezone của dữ liệu fixture, precision/rounding và clock của runner. Tái hiện bằng fixed clock và fixture có timezone rõ.

## 16. Checklist kiểm thử thời gian, timezone và locale

### Mô hình thời gian

- [ ] Đã xác định field là instant, date-only, local date/time, time-only, duration hay period?
- [ ] Có timezone identifier khi cần quy tắc địa phương?
- [ ] UTC offset và timezone được phân biệt?
- [ ] Start/end inclusive hoặc exclusive đã rõ?
- [ ] Precision và rounding/truncation đã được xác định?

### Timezone và lịch

- [ ] Có test UTC ↔ local round-trip?
- [ ] Có test timezone lịch sử/tương lai nếu nghiệp vụ cần?
- [ ] DST gap và ambiguous local time được xử lý theo policy?
- [ ] Ngày cuối tháng, năm nhuận và calendar period được kiểm tra?
- [ ] Business day và holiday calendar có version/source?

### Locale

- [ ] Locale được cấu hình tường minh?
- [ ] Parsing ngày mơ hồ được kiểm tra?
- [ ] Format số, tiền tệ và ngày phù hợp locale?
- [ ] Locale không bị dùng thay cho timezone?
- [ ] Browser/client và server có semantics nhất quán?

### Clock và tính xác định

- [ ] Test dùng fixed/controllable clock khi phù hợp?
- [ ] Timeout dùng monotonic clock?
- [ ] Clock skew giữa service được tính đến?
- [ ] Random seed và thời gian fixture được lưu khi cần?
- [ ] Test không phụ thuộc midnight hoặc thời gian chạy thực?

### Dữ liệu và evidence

- [ ] Effective date, valid time và transaction time được phân biệt?
- [ ] Snapshot dữ liệu ngoài có version và thời điểm?
- [ ] Evidence ghi actual instant, timezone, locale và run ID?
- [ ] Dependency và scheduler được kiểm soát?
- [ ] Failure có thể tái hiện và phân loại giữa product/environment/setup?

**Ghi nhớ:** kiểm thử thời gian đáng tin cậy bắt đầu từ việc xác định đúng ngữ nghĩa dữ liệu. Instant, local date/time, date-only, duration và period không thể thay thế tùy tiện. UTC là mốc tham chiếu; timezone identifier chứa quy tắc địa phương; locale quyết định cách trình bày và parsing. Hãy điều khiển clock, kiểm tra boundary, DST, ngày cuối tháng, precision, clock skew và dữ liệu hiệu lực. Khi lưu evidence, luôn ghi rõ instant, timezone, locale và điều kiện môi trường để kết quả có thể tái hiện và giải thích.
