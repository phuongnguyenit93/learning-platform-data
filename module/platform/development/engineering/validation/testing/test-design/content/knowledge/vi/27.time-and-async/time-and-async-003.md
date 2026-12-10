# Múi giờ, DST, lịch và ranh giới ngày tháng

## Mục tiêu và phạm vi

Thời gian thường xuất hiện trong yêu cầu nghiệp vụ dưới những cách diễn đạt như “trong ngày hôm nay”, “trước nửa đêm”, “sau 30 ngày”, “ngày làm việc kế tiếp”, “đúng 9 giờ sáng tại chi nhánh” hoặc “mỗi tháng vào ngày cuối cùng”. Những câu này có vẻ đơn giản nhưng có thể mang nhiều ý nghĩa khác nhau. Một thời điểm tuyệt đối, một ngày trên lịch địa phương và một giờ trên đồng hồ địa phương không phải cùng một loại dữ liệu. Nếu hệ thống coi chúng như nhau, lỗi có thể xuất hiện ở ranh giới ngày, khi đổi múi giờ, trong giai đoạn chuyển giờ mùa hè (Daylight Saving Time - DST), vào cuối tháng hoặc khi áp dụng lịch nghỉ lễ.

Thiết kế test cho thời gian cần bắt đầu bằng việc làm rõ đại lượng mà requirement đang nói đến. Hệ thống đang xử lý một instant trên dòng thời gian, một local date, một local time, một khoảng thời gian đã trôi qua, hay một quy tắc lịch? Múi giờ nào có thẩm quyền? DST được áp dụng theo quy tắc nào? Khi thời gian địa phương bị lặp hoặc không tồn tại, hệ thống phải xử lý ra sao? Ranh giới ngày được tính theo UTC hay theo múi giờ nghiệp vụ? Những câu hỏi này quyết định dữ liệu đầu vào, expected result và phạm vi kiểm thử.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào cách biến yêu cầu về thời gian thành test case rõ ràng, đặc biệt ở múi giờ, DST, lịch và ranh giới ngày tháng. Nội dung bao gồm phân biệt instant với thời gian lịch, chuyển đổi giữa UTC và giờ địa phương, xử lý giờ không tồn tại hoặc bị lặp, phép cộng theo ngày/tháng, lịch làm việc, serialization và persistence. Test cần dùng quy tắc múi giờ có nguồn xác định, kiểm soát clock và kiểm tra cả thời điểm sát ranh giới. Không tự suy ra timezone, chính sách DST hoặc cách làm tròn lịch nếu requirement chưa quy định.

Sau bài học, người học có thể:

- Phân biệt instant, local date, local time, local datetime, offset và time zone.
- Xác định khi nào cần lưu UTC instant và khi nào cần giữ timezone nghiệp vụ.
- Phân biệt offset cố định với timezone có quy tắc lịch sử và DST.
- Thiết kế test cho DST gap và DST overlap.
- Xác định expected result cho ngày bắt đầu/kết thúc theo múi giờ địa phương.
- Kiểm thử ranh giới nửa đêm, cuối tháng, năm nhuận và chuyển năm.
- Phân biệt thời lượng đã trôi qua với phép cộng trên lịch.
- Kiểm tra lịch làm việc, cuối tuần và ngày nghỉ.
- Kiểm soát clock, timezone database và locale trong test.
- Thiết kế test cho serialization, API, database và lịch chạy định kỳ.
- Sử dụng khoảng thời gian nửa mở để tránh sai lệch ở ranh giới.
- Truy vết mỗi quy tắc thời gian đến requirement và chính sách có thẩm quyền.
- Phân loại lỗi do logic, dữ liệu timezone, cấu hình hoặc môi trường.

## 1. Phân biệt các khái niệm thời gian

### 1.1. Instant: một thời điểm tuyệt đối

Instant là một điểm xác định trên dòng thời gian, độc lập với cách hiển thị ở múi giờ nào. Ví dụ cùng một instant có thể được biểu diễn là 09:00 ở một khu vực và 02:00 UTC ở khu vực khác.

Một instant phù hợp với các sự kiện đã xảy ra hoặc thời điểm cần so sánh toàn cục:

- Thời điểm đơn hàng được tạo.
- Thời điểm thanh toán được xác nhận.
- Thời điểm một message được nhận.
- Thời điểm token hết hạn.
- Thời điểm một phiên đăng nhập bắt đầu.

Nếu hai hệ thống cần xác định sự kiện nào xảy ra trước, nên so sánh instant. Không so sánh chuỗi thời gian địa phương chưa chuẩn hóa vì cùng một chuỗi giờ có thể đại diện cho các instant khác nhau ở timezone khác nhau.

### 1.2. Local date: ngày trên lịch địa phương

Local date là ngày lịch như 2026-12-10, không chứa giờ hoặc timezone. Ví dụ:

- Ngày giao hàng.
- Ngày sinh.
- Ngày nghỉ lễ.
- Ngày ghi nhận doanh thu theo lịch kế toán.
- Ngày làm việc tại một chi nhánh.

Local date không tự chuyển thành UTC. Nếu một hệ thống lưu ngày sinh dưới dạng timestamp lúc 00:00 UTC rồi hiển thị theo timezone khác, người dùng có thể thấy ngày hôm trước hoặc hôm sau. Ngày sinh thường là ngày lịch, không phải một instant.

### 1.3. Local time: giờ trên đồng hồ địa phương

Local time là giờ như 09:30 hoặc 17:00, không tự xác định một instant nếu thiếu ngày và timezone. Ví dụ “quầy mở cửa lúc 09:00” là quy tắc giờ địa phương; để xác định instant mở cửa vào một ngày cụ thể, cần ngày và timezone của địa điểm.

Local time thường dùng cho:

- Giờ mở cửa.
- Giờ bắt đầu ca.
- Thời gian nhắc việc hằng ngày.
- Giờ cutoff nhận đơn.
- Khung giờ hỗ trợ khách hàng.

### 1.4. Local datetime: ngày và giờ địa phương

Local datetime kết hợp ngày và giờ, ví dụ 2026-12-10 09:30. Nó vẫn chưa luôn xác định được một instant nếu thiếu timezone và quy tắc xử lý DST.

Trong một số timezone, một local datetime có thể:
- Tương ứng với đúng một instant.
- Không tương ứng với instant nào vì đồng hồ nhảy qua khoảng đó.
- Tương ứng với hai instant vì đồng hồ quay lùi và giờ bị lặp.

Đây là lý do không nên coi local datetime là timestamp hoàn chỉnh.

### 1.5. UTC offset và timezone

UTC offset là độ lệch tại một thời điểm so với UTC, ví dụ +07:00 hoặc -05:00. Offset cho biết cách chuyển đổi một timestamp cụ thể sang UTC.

Timezone là tập quy tắc gắn với một khu vực, thường được định danh bằng tên IANA như **Asia/Ho_Chi_Minh**, **Europe/Paris** hoặc **America/New_York**. Timezone có thể chứa:

- Offset hiện tại.
- Các lần thay đổi offset trong lịch sử.
- Quy tắc DST.
- Quy tắc thay đổi do quyết định pháp lý.
- Quy tắc trong tương lai theo phiên bản timezone database.

Một offset cố định không thay thế được timezone. Ví dụ, lưu offset -05:00 không đủ để áp dụng quy tắc DST của một khu vực khi tạo lịch vào các tháng khác nhau.

### 1.6. Duration và calendar period

Duration là khoảng thời gian đã trôi qua, thường được đo bằng giây hoặc đơn vị nhỏ hơn. Ví dụ 90 phút là 5.400 giây nếu đo thời lượng tuyệt đối.

Calendar period là phép dịch chuyển theo lịch, như:
- Thêm một ngày lịch.
- Thêm một tháng.
- Sang ngày làm việc kế tiếp.
- Đến ngày cuối quý.
- Cùng ngày trong tháng tiếp theo.

“Sau 24 giờ” và “ngày mai cùng giờ địa phương” có thể cho kết quả khác nhau khi đi qua DST. Không thay thế hai quy tắc này cho nhau.

### 1.7. Bảng phân biệt

| Kiểu | Ví dụ | Có xác định instant? | Dùng cho |
|---|---|---|---|
| Instant | 2026-12-10T02:30:00Z | Có | Sự kiện, expiry, thứ tự toàn cục |
| Local date | 2026-12-10 | Không | Ngày sinh, ngày nghỉ, ngày kế toán |
| Local time | 09:30 | Không | Giờ mở cửa, giờ nhắc |
| Local datetime | 2026-12-10 09:30 | Chưa chắc | Lịch hẹn tại địa điểm |
| Offset | +07:00 | Không tự nó | Diễn giải một timestamp cụ thể |
| Timezone | Asia/Ho_Chi_Minh | Cần ngày/giờ để xác định instant | Quy tắc địa phương |
| Duration | 90 phút | Là khoảng đã trôi qua | Timeout, SLA, thời gian xử lý |
| Calendar period | 1 tháng | Phụ thuộc lịch và chính sách | Chu kỳ hóa đơn, kỳ hạn |

## 2. Xác định timezone có thẩm quyền

### 2.1. Timezone có thể đến từ nhiều nguồn

Một hệ thống có thể gặp timezone từ:

- Cấu hình của tenant hoặc tổ chức.
- Địa chỉ chi nhánh hoặc địa điểm giao hàng.
- Hồ sơ người dùng.
- Header hoặc tham số do client gửi.
- Cấu hình máy chủ/container.
- Dữ liệu được lưu cùng sự kiện.
- Chính sách của hệ thống đối tác.

Không mặc định timezone của máy chủ là timezone nghiệp vụ. Máy chủ có thể chạy UTC trong khi người dùng làm việc theo giờ địa phương. Nếu requirement nói “cuối ngày tại chi nhánh”, timezone của chi nhánh thường là nguồn phù hợp hơn timezone của browser hoặc server.

### 2.2. Thứ tự ưu tiên nguồn timezone

Requirement nên quy định nguồn có thẩm quyền. Ví dụ:

- Ngày giao hàng theo timezone của địa chỉ giao hàng.
- Báo cáo tài chính theo timezone được cấu hình cho legal entity.
- Thời điểm hết hạn token theo instant UTC.
- Lịch nhắc theo timezone đã chọn trong hồ sơ người dùng.
- Log kỹ thuật lưu instant UTC và có thể hiển thị theo timezone người xem.

Nếu request gửi timezone khác với timezone đã lưu, cần xác định hệ thống:
- Từ chối.
- Bỏ qua giá trị từ client.
- Chỉ dùng nó cho hiển thị.
- Cho phép đổi timezone theo quyền.
- Chuẩn hóa và lưu lại theo policy.

Đây là điều kiện cần test, không phải lựa chọn tùy ý của người viết test.

### 2.3. Tên timezone thay vì offset cố định

Khi nghiệp vụ phụ thuộc quy tắc địa phương, lưu timezone ID cùng với dữ liệu lịch hoặc lịch hẹn. Offset tại thời điểm tạo có thể được lưu thêm để audit, nhưng không thay thế timezone ID nếu cần tính lịch tương lai.

Ví dụ một cuộc hẹn “09:00 tại New York vào ngày cụ thể” cần timezone **America/New_York**. Nếu chỉ lưu offset tại ngày tạo lịch, một lần thay đổi DST hoặc luật địa phương có thể khiến giờ hẹn tương lai lệch khỏi 09:00 địa phương.

### 2.4. Timezone database và phiên bản

Các runtime thường dựa vào timezone database (thường là IANA tz database) để chuyển đổi offset. Quy tắc có thể thay đổi do luật pháp. Hai máy có phiên bản database khác nhau đôi khi tính instant tương lai khác nhau.

Test nên ghi:
- Runtime và phiên bản.
- Phiên bản timezone database nếu có thể xác định.
- Timezone ID.
- Ngày kiểm thử.
- Expected offset hoặc instant theo dữ liệu chuẩn của test.

Đối với lịch tương lai xa, cần xác định chính sách khi timezone database cập nhật: tính lại theo quy tắc mới, giữ instant đã chốt hay yêu cầu người dùng xác nhận lại.

### 2.5. Kiểm tra nguồn timezone sai hoặc không hợp lệ

Các case nên cân nhắc:

- Thiếu timezone bắt buộc.
- Timezone ID không tồn tại.
- Offset không hợp lệ theo format.
- Client gửi timezone khác với tenant policy.
- User đổi timezone sau khi đã tạo lịch.
- Địa điểm chuyển sang timezone khác do dữ liệu địa chỉ được cập nhật.
- Máy chủ chạy timezone khác nhưng kết quả nghiệp vụ phải giữ nguyên.

Không chỉ kiểm tra lỗi parse; cần xác minh hệ thống không âm thầm rơi về timezone máy chủ.

## 3. Chuyển đổi giữa instant và giờ địa phương

### 3.1. Chuyển instant sang local datetime

Khi hiển thị một instant, hệ thống cần timezone đích:

    localDateTime = convert(instant, timezone)

Cùng một instant có thể tạo ra local datetime khác nhau ở các khu vực. Test nên cố định instant rồi kiểm tra kết quả ở nhiều timezone nếu sản phẩm hỗ trợ người dùng ở nhiều nơi.

### 3.2. Chuyển local datetime sang instant

Chiều ngược lại phức tạp hơn:

    instant = resolve(localDateTime, timezone, disambiguationPolicy)

Nếu local datetime nằm trong DST gap, không có instant tương ứng. Nếu nằm trong DST overlap, có hai instant. Hệ thống cần policy rõ ràng:
- Từ chối.
- Dịch tới thời điểm hợp lệ kế tiếp.
- Chọn offset trước hoặc sau.
- Yêu cầu người dùng chọn một trong hai.
- Dùng một quy tắc nghiệp vụ đã công bố.

Không để thư viện mặc định quyết định thay requirement mà không có kiểm tra.

### 3.3. Round-trip không phải lúc nào cũng giữ nguyên local representation

Chuyển local datetime sang instant rồi quay lại timezone có thể:
- Giữ nguyên local datetime khi nó hợp lệ và không mơ hồ.
- Trả về local datetime khác nếu policy dịch qua gap.
- Chọn một trong hai offset nếu overlap.
- Mất thông tin về lựa chọn ban đầu nếu không lưu offset/fold indicator.

Vì vậy, test round-trip cần xác định thuộc tính nào phải giữ: instant, local date/time, offset hay lựa chọn DST.

### 3.4. So sánh instant, không so sánh chuỗi

Hai chuỗi timestamp có thể biểu diễn cùng một instant nhưng khác offset. Nếu contract yêu cầu cùng thời điểm, parse và so sánh instant. Nếu contract yêu cầu giữ nguyên offset đầu vào để audit, so sánh cả offset hoặc representation.

Ví dụ:
- 2026-12-10T09:00:00+07:00
- 2026-12-10T02:00:00Z

Hai chuỗi này biểu diễn cùng instant. Nhưng chúng không phải cùng representation.

## 4. Daylight Saving Time: giờ không tồn tại và giờ bị lặp

### 4.1. DST gap: đồng hồ nhảy tới

Khi đồng hồ tiến lên để bắt đầu DST, một khoảng local time có thể không tồn tại. Ví dụ đồng hồ chuyển từ 01:59:59 sang 03:00:00; local time 02:30 không xuất hiện trong ngày đó.

Nếu người dùng đặt lịch 02:30 tại timezone này, hệ thống phải áp dụng policy:
- Từ chối vì thời điểm không hợp lệ.
- Tự động đẩy tới 03:00.
- Dịch giữ phút, ví dụ thành 03:30.
- Dùng một quy tắc đã được nghiệp vụ phê duyệt.

Các cách xử lý này tạo expected result khác nhau. Test không được giả định cách dịch.

### 4.2. DST overlap: đồng hồ quay lùi

Khi đồng hồ lùi lại, một khoảng local time có thể xuất hiện hai lần. Ví dụ 01:30 có thể xảy ra một lần trước khi offset đổi và một lần sau khi offset đổi.

Hai instant khác nhau có thể cùng hiển thị là 01:30. Hệ thống cần xác định:
- Chọn lần thứ nhất hay lần thứ hai.
- Dùng offset nào.
- Lưu lựa chọn nào để tái hiện.
- Hiển thị cho người dùng thế nào để tránh mơ hồ.

Nếu người dùng chọn một lịch hẹn ở giờ bị lặp, chỉ lưu local datetime và timezone có thể chưa đủ; cần lưu thêm lựa chọn offset/fold hoặc instant đã được giải quyết.

### 4.3. Không giả định DST luôn thay đổi một giờ

Một số khu vực thay đổi offset không đúng một giờ; một số khu vực không áp dụng DST; quy tắc lịch sử có thể khác hiện tại. Không hardcode “cộng một giờ” trong test. Dùng timezone database và ngày chuyển đổi của timezone mục tiêu.

### 4.4. Test matrix cho DST

| Case | Đầu vào | Điều cần xác minh |
|---|---|---|
| Trước gap | Local time ngay trước khi nhảy | Offset và instant đúng |
| Trong gap | Local time không tồn tại | Theo policy: reject hoặc resolve |
| Sau gap | Local time hợp lệ ngay sau chuyển đổi | Không dịch sai |
| Trước overlap | Local time trước khi lùi | Offset trước chuyển đổi |
| Trong overlap, lần 1 | Cùng local time, offset thứ nhất | Chọn instant thứ nhất |
| Trong overlap, lần 2 | Cùng local time, offset thứ hai | Chọn instant thứ hai |
| Sau overlap | Local time sau khi lùi | Offset sau chuyển đổi |
| Không có DST | Timezone không đổi offset | Không tự áp dụng DST |

### 4.5. Ví dụ test cho giờ bị lặp

Giả sử requirement yêu cầu người dùng chọn rõ offset khi giờ địa phương bị lặp. Test có thể:

1. Chọn timezone có overlap theo timezone database đã cố định.
2. Tạo local datetime nằm trong khoảng lặp.
3. Gửi request không có offset/fold choice.
4. Kỳ vọng hệ thống báo mơ hồ và không tự tạo lịch.
5. Gửi lại với lựa chọn offset thứ nhất.
6. Xác minh instant được lưu tương ứng.
7. Gửi với lựa chọn offset thứ hai.
8. Xác minh instant khác nhưng local display giống nhau.

Không hardcode ví dụ DST của một thành phố nếu timezone đó không phải miền sản phẩm đang hỗ trợ. Dùng fixture có tên timezone và ngày chuyển đổi được kiểm soát.

## 5. Ranh giới ngày theo timezone

### 5.1. “Hôm nay” phụ thuộc timezone

Một instant có thể là ngày 10 ở timezone này và ngày 11 ở timezone khác. Vì vậy, điều kiện “đơn được tạo hôm nay” phải nêu hôm nay theo timezone nào.

Ví dụ:
- Server chạy UTC.
- Chi nhánh hoạt động theo timezone **Asia/Ho_Chi_Minh**.
- Request xảy ra gần nửa đêm UTC.
- Ngày nghiệp vụ của chi nhánh có thể khác ngày UTC.

Test cần cố định instant và tính expected local date theo timezone nghiệp vụ.

### 5.2. Xác định khoảng một ngày

Với một local date D trong timezone Z, khoảng instant của ngày thường được xác định bằng:

    [startOfDay(D, Z), startOfDay(D + 1 day, Z))

Đây là khoảng nửa mở: bao gồm thời điểm bắt đầu và loại trừ thời điểm bắt đầu ngày kế tiếp. Không nên luôn cộng 24 giờ vào start vì ngày địa phương có thể dài hoặc ngắn hơn 24 giờ khi chuyển DST.

### 5.3. Tránh 23:59:59.999

Cách lọc “đến 23:59:59.999” phụ thuộc độ chính xác timestamp. Database có thể lưu microsecond hoặc nanosecond, làm mất các bản ghi ở phần cuối ngày.

Ưu tiên:
- timestamp >= start
- timestamp < nextStart

Cách này không cần đoán độ chính xác nhỏ nhất của hệ thống và hoạt động tốt với nhiều precision.

### 5.4. Test boundary ngày

Với khoảng [start, nextStart), kiểm tra:

- Ngay trước start: bị loại.
- Đúng start: được nhận.
- Ngay sau start: được nhận.
- Ngay trước nextStart: được nhận.
- Đúng nextStart: bị loại.
- Ngay sau nextStart: bị loại.

Dùng độ chính xác thực tế của storage và API để tạo giá trị sát ranh giới. Nếu hệ thống lưu milliseconds, kiểm tra millisecond; nếu lưu microseconds, kiểm tra microsecond.

### 5.5. Ngày có DST

Ngày địa phương có DST gap hoặc overlap có thể không dài 24 giờ. Tính start của ngày và start của ngày kế tiếp bằng timezone rules. Không tính start + 24h để thay cho startOfDay(D+1).

Test cần bao gồm một ngày ngắn hơn và một ngày dài hơn trong timezone có DST, đồng thời xác minh:
- Khoảng ngày không bị hở.
- Hai ngày kề nhau không chồng lấn.
- Mỗi instant thuộc đúng một ngày theo timezone đã chọn.
- Query database trả đủ bản ghi ở cả hai đầu.

## 6. Ranh giới tuần, tháng, quý và năm

### 6.1. Đầu tuần

Không phải hệ thống nào cũng coi tuần bắt đầu vào thứ Hai. Quy tắc có thể phụ thuộc:
- Chuẩn ISO week.
- Locale.
- Quốc gia.
- Lịch kế toán.
- Cấu hình tenant.

Test phải ghi rõ ngày bắt đầu tuần và cách xử lý ngày nằm sát ranh giới năm.

### 6.2. Cuối tháng

Phép cộng một tháng từ ngày 29, 30 hoặc 31 cần policy. Ví dụ từ ngày 31 tháng 1 cộng một tháng có thể:
- Kẹp về ngày cuối tháng 2.
- Báo lỗi vì ngày không tồn tại.
- Chuyển sang ngày tương ứng theo một quy tắc khác.
- Giữ ngày cuối tháng nếu đầu vào là ngày cuối tháng.

Không tự giả định thư viện date arithmetic đang dùng policy đúng với nghiệp vụ.

### 6.3. Năm nhuận

Năm nhuận ảnh hưởng đến ngày 29 tháng 2 và phép tính số ngày. Quy tắc Gregorian:
- Năm chia hết cho 4 thường là năm nhuận.
- Năm chia hết cho 100 không phải năm nhuận.
- Năm chia hết cho 400 vẫn là năm nhuận.

Test nên bao gồm:
- 28/02 năm thường.
- 01/03 năm thường.
- 28/02 năm nhuận.
- 29/02 năm nhuận.
- 01/03 năm nhuận.
- Chuyển từ năm nhuận sang năm thường.
- Quy tắc anniversary cho ngày 29/02 nếu nghiệp vụ có.

### 6.4. Cuối năm và ISO week-year

Ngày đầu tháng 1 có thể thuộc ISO week-year trước đó; ngày cuối tháng 12 có thể thuộc ISO week-year tiếp theo. Nếu báo cáo dùng ISO week, test cần kiểm tra cả calendar year và week-based year, tránh chỉ dựa trên số tuần.

### 6.5. Ranh giới quý và kỳ kế toán

Kỳ báo cáo có thể theo:
- Quý dương lịch.
- Năm tài chính bắt đầu ở tháng khác.
- Kỳ 4-4-5.
- Chu kỳ kế toán tùy chỉnh.

Test phải sử dụng lịch thực tế được cấu hình. Không suy ra quý tài chính từ tháng dương lịch nếu policy khác.

### 6.6. Test matrix cho calendar boundaries

| Nhóm | Giá trị đại diện | Kỳ vọng |
|---|---|---|
| Cuối tháng 30 ngày | Ngày cuối và ngày kế tiếp | Chuyển tháng đúng |
| Tháng 31 ngày | 30, 31 và ngày đầu tháng sau | Không mất/nhân đôi ngày |
| Tháng 2 thường | 28/02 và 01/03 | Quy tắc năm thường |
| Tháng 2 nhuận | 28/02, 29/02, 01/03 | Quy tắc năm nhuận |
| Cuối năm | 31/12 và 01/01 | Chuyển năm đúng |
| Đầu tuần | Ngày trước và ngày bắt đầu tuần | Theo cấu hình tuần |
| ISO week-year | Những ngày sát ranh giới năm | Week và year chính xác |
| Kỳ tài chính | Ngày trước, đúng và sau cutoff | Theo fiscal calendar |

## 7. Duration khác calendar arithmetic

### 7.1. Sau 24 giờ và ngày kế tiếp

Giả sử lịch hẹn là 09:00 địa phương vào ngày trước khi DST bắt đầu. Hai quy tắc sau khác nhau:

- Thêm 24 giờ duration vào instant.
- Thêm một ngày lịch và giữ 09:00 local time.

Nếu offset thay đổi trong khoảng đó, hai kết quả có thể lệch nhau một giờ. Requirement cần dùng đúng khái niệm.

### 7.2. Timeout và deadline

Timeout thường là duration hoặc deadline dựa trên monotonic clock. Ví dụ request được phép chạy tối đa 3 giây. Không nên dùng wall clock có thể nhảy do đồng bộ NTP hoặc thay đổi giờ hệ thống để đo elapsed duration.

Phân biệt:
- **Wall clock:** thời điểm lịch như 2026-12-10T02:00Z.
- **Monotonic clock:** đồng hồ tăng liên tục dùng đo elapsed time, không đại diện ngày giờ.
- **Calendar clock:** ngày/giờ theo lịch và timezone.

Test timeout nên dùng fake monotonic clock hoặc scheduler điều khiển được.

### 7.3. Thêm ngày, tháng, năm

Các phép cộng lịch có quy tắc riêng:
- Thêm một ngày lịch giữ local time nếu có thể.
- Thêm 24 giờ giữ elapsed duration.
- Thêm một tháng cần policy cho ngày không tồn tại.
- Thêm một năm cần policy cho ngày 29/02.
- Thêm một ngày làm việc cần lịch nghỉ và cuối tuần.

Không dùng một hàm addSeconds cho mọi yêu cầu có chữ “sau”.

### 7.4. Test duration và calendar

| Requirement | Loại phép tính | Cách kiểm tra |
|---|---|---|
| Session hết hạn sau 30 phút | Duration | Instant expiry = issued instant + duration |
| Nhắc vào 09:00 ngày mai theo địa phương | Calendar | Local date + 1, giữ local time theo policy |
| Hóa đơn đến hạn sau một tháng | Calendar period | Quy tắc cuối tháng được xác định |
| API timeout sau 2 giây | Monotonic duration | Fake clock và deadline |
| Giao hàng ngày làm việc kế tiếp | Business calendar | Bỏ cuối tuần/ngày nghỉ theo lịch |

## 8. Lịch làm việc, ngày nghỉ và cutoff

### 8.1. Ngày làm việc không chỉ là thứ Hai đến thứ Sáu

Lịch làm việc có thể phụ thuộc:
- Quốc gia hoặc khu vực.
- Ngày lễ quốc gia.
- Ngày nghỉ địa phương.
- Ngày nghỉ của tổ chức.
- Ngày nghỉ đặc biệt một lần.
- Ca làm việc.
- Lịch của từng chi nhánh.
- Ngày làm bù.

Test “ngày làm việc tiếp theo” cần biết lịch nào được dùng và phiên bản lịch có hiệu lực.

### 8.2. Cutoff theo giờ địa phương

Ví dụ đơn hàng đặt trước 15:00 địa phương được xử lý trong ngày. Cần xác định:
- Đúng 15:00 có được tính không?
- Sau 15:00 chuyển sang ngày nào?
- Ngày không làm việc xử lý ra sao?
- Timezone lấy từ chi nhánh hay người dùng?
- Nếu DST làm giờ 15:00 thay đổi offset, giờ cutoff vẫn là 15:00 local hay là một instant cố định?

### 8.3. Ngày nghỉ và lịch phiên bản

Lịch nghỉ có thể được cập nhật. Nếu một kỳ hạn được tính từ lịch hiện hành, việc cập nhật holiday calendar có thể làm thay đổi kết quả. Cần xác định:
- Tính theo lịch tại thời điểm tạo hay lịch hiện tại?
- Kỳ hạn đã chốt có được tính lại không?
- Có lưu calendar version không?
- Ngày nghỉ bổ sung có áp dụng hồi tố không?

### 8.4. Test cho business calendar

Tạo fixture lịch rõ ràng, ví dụ:
- Thứ Bảy và Chủ Nhật là ngày nghỉ.
- Một ngày lễ vào thứ Hai.
- Một ngày làm bù vào thứ Bảy.
- Cutoff lúc 15:00.
- Một ngày đóng cửa đặc biệt.

Test:
- Thứ Sáu trước cutoff.
- Thứ Sáu đúng cutoff.
- Thứ Sáu sau cutoff.
- Thứ Bảy.
- Chủ Nhật.
- Ngày lễ.
- Ngày làm bù.
- Ngày liền sau ngày nghỉ.
- Lịch thay đổi phiên bản.

Không phụ thuộc lịch nghỉ thực tế đang có trên máy test; dùng calendar fixture được kiểm soát.

## 9. Kiểm thử lịch hẹn và tác vụ định kỳ

### 9.1. Lịch hẹn một lần

Lịch hẹn có thể lưu:
- Instant đã giải quyết.
- Local date/time người dùng chọn.
- Timezone ID.
- Offset hoặc fold choice nếu cần.
- Chính sách khi timezone rules thay đổi.

Nếu requirement chỉ quan tâm thời điểm đã chốt, instant có thể là dữ liệu chính. Nếu requirement nói “09:00 giờ địa phương của chi nhánh” ngay cả khi quy tắc timezone thay đổi, cần giữ local intent và timezone.

### 9.2. Recurring schedule

Lịch lặp như “mỗi ngày lúc 09:00” cần xác định:
- Theo timezone nào?
- Giữ giờ địa phương hay cách nhau đúng 24 giờ?
- Khi giờ đó nằm trong DST gap thì làm gì?
- Khi giờ đó bị lặp thì chạy một lần hay hai lần?
- Nếu hệ thống downtime, có chạy bù không?
- Các lần chạy bị bỏ lỡ có được gộp không?
- Có giới hạn catch-up không?

Không chuyển recurrence thành một instant cộng duration lặp lại nếu yêu cầu là giờ địa phương cố định.

### 9.3. Cron và timezone

Cron expression thường không đủ mô tả toàn bộ policy DST. Cần kiểm tra scheduler hỗ trợ timezone ID, cách xử lý gap/overlap, misfire và catch-up. Một cron chạy theo timezone máy chủ có thể khác lịch địa phương của tenant.

### 9.4. Idempotency của scheduled job

Job có thể được kích hoạt lặp do retry, failover hoặc nhiều scheduler. Test cần xác minh:
- Một logical occurrence có định danh ổn định.
- Retry cùng occurrence không tạo side effect trùng.
- Hai worker cạnh tranh không xử lý cùng occurrence vượt policy.
- Job bị trễ có hành vi catch-up đúng.
- Occurrence vào ngày DST không bị bỏ hoặc nhân đôi ngoài ý muốn.

## 10. Clock control và tính xác định của test

### 10.1. Không phụ thuộc thời gian hiện tại thật

Test dùng now() trực tiếp thường dễ flaky:
- Chạy sát nửa đêm có thể đổi ngày giữa setup và assertion.
- Test chạy qua tháng hoặc năm mới.
- DST thay đổi giữa các môi trường.
- Test phụ thuộc timezone máy.
- Thời gian thực làm khó tái hiện.

Inject clock hoặc time provider để test điều khiển được instant hiện tại.

### 10.2. Fixed clock

Fixed clock trả cùng một instant trong suốt test. Dùng khi cần xác minh:
- Hết hạn trước, đúng và sau thời điểm.
- Tính ngày hiện tại.
- Cutoff.
- Tạo timestamp audit.
- Tính kỳ báo cáo.

### 10.3. Mutable hoặc advancing clock

Clock có thể tiến từng bước để kiểm tra:
- Timeout.
- Retry backoff.
- Polling.
- Scheduled task.
- Deadline tổng.
- Lease expiry.

Ưu tiên fake clock hoặc scheduler deterministic thay vì sleep thời gian thật.

### 10.4. Wall clock và monotonic clock

Một hệ thống có thể cần cả hai:
- Wall clock để lưu timestamp, hiển thị lịch và áp dụng timezone.
- Monotonic clock để đo duration, timeout và elapsed time.

Test phải kiểm tra đúng loại clock. Nếu wall clock bị chỉnh lùi, timeout không được kéo dài ngoài ý muốn. Nếu máy đổi timezone, instant đã lưu không được thay đổi.

### 10.5. Ví dụ dependency injection

~~~python
class SubscriptionService:
    def __init__(self, clock):
        self.clock = clock

    def is_expired(self, expires_at):
        return self.clock.now_instant() >= expires_at


def test_expiry_at_exact_boundary():
    clock = FixedClock("2026-12-10T02:00:00Z")
    service = SubscriptionService(clock)

    assert service.is_expired("2026-12-10T02:00:00Z") is True
~~~

Ví dụ minh họa cần dùng kiểu Instant thực tế của ngôn ngữ hoặc thư viện dự án. Không so sánh chuỗi nếu contract yêu cầu so sánh thời điểm.

## 11. Serialization, API và database

### 11.1. Định dạng timestamp

API có thể dùng RFC 3339/ISO 8601 hoặc format riêng. Cần xác định:
- Có bắt buộc timezone offset không?
- Có chấp nhận Z không?
- Precision tối đa?
- Có cho phép fractional seconds?
- Có normalize sang UTC khi trả response không?
- Có giữ offset đầu vào không?
- Giá trị không có timezone bị từ chối hay được hiểu theo policy?

Không để parser tự dùng timezone mặc định của máy.

### 11.2. Local date không phải timestamp UTC

Field như birthDate, invoiceDate hoặc businessDate thường nên giữ kiểu date-only nếu semantics là ngày lịch. Test serialization phải xác minh không xuất hiện chuyển đổi timezone làm lệch ngày.

### 11.3. Database storage

Các hệ quản trị database có kiểu timestamp khác nhau:
- Timestamp có timezone.
- Timestamp không timezone.
- Date-only.
- Time-only.
- Precision khác nhau.

Cần hiểu driver và database thực tế lưu/đọc giá trị thế nào. Một số kiểu lưu instant đã chuẩn hóa; kiểu khác lưu local fields và không giữ timezone ID. Integration test nên kiểm tra round-trip với database thật hoặc tương thích.

### 11.4. Precision và rounding

Nếu API nhận nanoseconds nhưng database chỉ lưu microseconds, round-trip có thể mất precision. Requirement cần quy định:
- Truncate hay round?
- Precision tối đa.
- Hai timestamp khác nhau dưới độ chính xác storage có được coi như nhau không?
- So sánh expected theo precision nào?

Test các giá trị sát ranh giới precision để tránh false failure hoặc che mất lỗi.

### 11.5. Khoảng thời gian truy vấn

Dùng khoảng nửa mở [start, end) khi hợp đồng cho phép. Test:
- Bản ghi đúng start được nhận.
- Bản ghi đúng end bị loại.
- Không mất bản ghi ở precision nhỏ nhất.
- Hai khoảng kề nhau không trùng và không hở.
- Chuyển đổi timezone không đổi tập kết quả mong đợi.

## 12. Các nhóm test case thời gian quan trọng

### 12.1. Boundary theo instant

- Một tick trước expiry.
- Đúng expiry.
- Một tick sau expiry.
- Đúng start của khoảng.
- Ngay trước end.
- Đúng end.
- Clock bị chỉnh tiến hoặc lùi nếu hệ thống phải xử lý.

### 12.2. Boundary theo local calendar

- 00:00:00 địa phương.
- Ngay trước nửa đêm.
- Ngày cuối tháng.
- Ngày đầu tháng.
- 28/02, 29/02 và 01/03.
- 31/12 và 01/01.
- Đầu/cuối tuần theo cấu hình.
- Ngày lễ và ngày làm bù.

### 12.3. Boundary theo timezone

- UTC.
- Offset dương và âm.
- Timezone không có DST.
- Timezone có DST.
- Ngày chuyển DST.
- Timezone ID không hợp lệ.
- Timezone thay đổi theo cấu hình tenant.
- Cùng instant ở hai timezone khác nhau.

### 12.4. Boundary theo lịch định kỳ

- Lần chạy đầu tiên.
- Lần chạy đúng giờ.
- Lần chạy bị trễ.
- Occurrence trong DST gap.
- Occurrence trong DST overlap.
- Job bị chạy lại.
- Hai worker cùng nhận một occurrence.
- Scheduler restart sau khi bỏ lỡ một lần chạy.

## 13. Ví dụ thực hành: báo cáo doanh thu theo ngày địa phương

Giả sử requirement quy định báo cáo ngày của mỗi chi nhánh phải chứa các giao dịch xảy ra trong ngày lịch tại timezone của chi nhánh. Database lưu transaction timestamp dưới dạng instant UTC.

### 13.1. Xác định điều kiện

| Field | Nội dung |
|---|---|
| Requirement ID | REP-DAY-01 |
| Condition ID | REP-TZ-01 |
| Trigger | Tạo báo cáo cho một local date |
| Input | Local date D và branch timezone Z |
| Precondition | Z là timezone được cấu hình cho chi nhánh |
| Expected range | startOfDay(D,Z) đến startOfDay(D+1,Z), end exclusive |
| Data source | Transaction instant UTC |
| Expected result | Tổng các giao dịch trong khoảng |
| Forbidden behavior | Không lấy theo ngày UTC hoặc timezone máy chủ |

### 13.2. Test boundary

Tạo giao dịch ở:
- Một instant ngay trước start.
- Đúng start.
- Một tick sau start.
- Một tick trước end.
- Đúng end.
- Một tick sau end.

Kỳ vọng:
- Start được bao gồm.
- End bị loại.
- Các giao dịch ngoài khoảng không được cộng.
- Không có giao dịch bị cộng hai lần vào hai ngày liên tiếp.

### 13.3. Test ngày có DST

Với timezone có DST, chọn một ngày chuyển đổi:
- Tính start của ngày theo timezone.
- Tính start của ngày kế tiếp theo timezone.
- Không cộng 24 giờ cố định.
- Xác minh tất cả instant trong khoảng được gán đúng local date.
- Xác minh ngày liền kề không chồng lấn.

### 13.4. Test timezone sai nguồn

Cho request gửi timezone khác với branch configuration. Theo policy, hệ thống phải:
- Bỏ qua timezone client và dùng timezone chi nhánh; hoặc
- Từ chối nếu client không được phép chỉ định; hoặc
- Dùng timezone client chỉ cho hiển thị, không cho tính tổng.

Expected result phải lấy từ requirement. Test không tự chọn một trong các hành vi.

## 14. Ví dụ thực hành: kỳ hạn một tháng và ngày cuối tháng

Giả sử requirement nói “hạn thanh toán là cùng ngày lịch của tháng kế tiếp; nếu ngày đó không tồn tại thì dùng ngày cuối tháng”.

### 14.1. Phát biểu quy tắc

- Input: local date và timezone của hóa đơn.
- Transformation: thêm một tháng theo calendar.
- Nếu ngày đích tồn tại: giữ số ngày.
- Nếu không tồn tại: clamp về ngày cuối tháng.
- Giữ local time nếu deadline chứa giờ.
- Resolve timezone theo policy gap/overlap nếu deadline rơi vào thời gian DST bất thường.

### 14.2. Test cases

| Input date | Expected date | Lý do |
|---|---|---|
| 2026-01-15 | 2026-02-15 | Ngày đích tồn tại |
| 2026-01-31 | 2026-02-28 | Clamp cuối tháng |
| 2024-01-31 | 2024-02-29 | Năm nhuận |
| 2026-03-31 | 2026-04-30 | Tháng đích có 30 ngày |
| 2026-12-31 | 2027-01-31 | Chuyển năm |

Các kết quả trên chỉ đúng với policy giả định của ví dụ. Nếu requirement nói “30 ngày” hoặc “một tháng kế toán”, expected result khác.

### 14.3. Tránh drift qua nhiều kỳ

Nếu mỗi lần gia hạn lấy ngày đã clamp của tháng trước làm cơ sở, lịch có thể trôi: ngày 31/01 thành 28/02, sau đó thành 28/03. Nếu requirement muốn luôn giữ ngày gốc 31 khi có thể, cần lưu anchor day hoặc quy tắc end-of-month. Test chuỗi nhiều kỳ, không chỉ một lần cộng tháng.

## 15. Ví dụ thực hành: lịch nhắc hằng ngày lúc 09:00

Giả sử user tạo nhắc việc “mỗi ngày lúc 09:00 theo timezone Asia/Ho_Chi_Minh”.

### 15.1. Các điều kiện cần xác định

- 09:00 là giờ địa phương hay cách nhau 24 giờ?
- Timezone có thay đổi khi user đi du lịch không?
- Nếu user đổi timezone profile, lịch cũ có đổi theo không?
- Nếu DST gap xảy ra ở timezone khác, nhắc việc dịch hay bỏ qua?
- Nếu overlap, gửi một hay hai lần?
- Nếu scheduler downtime, có catch-up không?
- Occurrence được định danh và deduplicate như thế nào?

### 15.2. Test recurrence

- Hai ngày bình thường: mỗi ngày một occurrence lúc 09:00 địa phương.
- Qua ngày có DST: giờ địa phương vẫn 09:00 nếu policy giữ local time.
- Scheduler restart: không tạo duplicate occurrence.
- Chạy trễ: catch-up theo policy.
- User đổi timezone: lịch xử lý theo policy đã công bố.
- Hai worker đồng thời: một logical occurrence chỉ tạo side effect trong giới hạn đã định.

### 15.3. Expected result cần ghi bằng cả local time và instant

Với mỗi occurrence, lưu:
- Occurrence ID.
- Local date/time dự kiến.
- Timezone ID.
- Resolved instant.
- Offset được dùng.
- Calendar/timezone database version nếu cần audit.

Điều này giúp điều tra trường hợp người dùng thấy nhắc việc chạy sai giờ.

## 16. Mẫu biểu thiết kế test thời gian

### 16.1. Temporal requirement record

| Field | Nội dung |
|---|---|
| Requirement ID | TIME-001 |
| Condition ID | TIME-001-A |
| Temporal type | Instant / LocalDate / LocalTime / LocalDateTime / Duration / Calendar |
| Timezone source | Tenant / Location / User / Fixed UTC |
| Timezone ID | IANA zone hoặc UTC |
| DST policy | Gap / Overlap resolution |
| Calendar policy | Week start, holiday, fiscal calendar |
| Precision | Second / Millisecond / Microsecond |
| Trigger | Hành động hoặc sự kiện |
| Expected behavior | Kết quả có thể kiểm chứng |
| Source/version | Requirement và timezone/calendar data |

### 16.2. Temporal test case

| Field | Nội dung |
|---|---|
| Test ID | TC-TIME-001 |
| Requirement ID | TIME-001 |
| Input instant | Giá trị instant cố định |
| Local representation | Ngày/giờ địa phương |
| Timezone | Timezone ID |
| Preconditions | DST, calendar và config |
| Transformation | Convert / Add duration / Add period |
| Expected instant/date | Kết quả mong đợi |
| Boundary relation | Before / At / After |
| Clock | Fixed / Mutable / Monotonic |
| Expected side effects | Event, schedule hoặc state |
| Evidence | Stored value, response, trace |

### 16.3. Mẫu DST case

| Field | Nội dung |
|---|---|
| DST Case ID | DST-001 |
| Timezone | IANA zone |
| Transition date | Ngày chuyển đổi trong fixture |
| Local datetime | Giá trị thử |
| Classification | Normal / Gap / Overlap |
| Resolution policy | Reject / Shift / Earlier / Later / Explicit choice |
| Expected instant | Instant sau khi resolve |
| Expected display | Local representation |
| Database value | Giá trị được lưu |
| Timezone data version | Phiên bản dữ liệu |

### 16.4. Mẫu calendar boundary

| Field | Nội dung |
|---|---|
| Calendar Case ID | CAL-001 |
| Calendar | Gregorian / Business / Fiscal / Custom |
| Input date | Ngày gốc |
| Operation | Add day/month/year / Next business day |
| Rule | Clamp / Reject / Preserve end-of-month |
| Holiday set | Phiên bản lịch nghỉ |
| Expected date | Ngày đích |
| Expected instant range | Nếu có giờ và timezone |
| Evidence | Output và persisted state |

### 16.5. Mẫu phân tích sai lệch thời gian

| Field | Nội dung |
|---|---|
| Failure ID | TIME-FAIL-001 |
| Requirement | TIME-001 |
| Input | Instant/local datetime |
| Timezone source | Cấu hình thực tế |
| Expected | Ngày/giờ hoặc instant |
| Actual | Ngày/giờ hoặc instant |
| Runtime timezone | Zone của môi trường |
| Timezone database version | Phiên bản |
| Clock source | Wall/monotonic/fake |
| Suspected cause | Conversion / DST / Calendar / Precision |
| Evidence | Logs, request, DB row |
| Decision | Product defect / Config issue / Requirement gap |

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi local datetime là instant | Mơ hồ ở DST và timezone | Lưu timezone và resolve policy |
| Dùng offset cố định thay timezone | Lệch giờ khi quy tắc địa phương đổi | Dùng timezone ID khi cần calendar rules |
| Dùng timezone máy chủ cho ngày nghiệp vụ | Báo cáo lệch ngày | Dùng timezone có thẩm quyền |
| Cộng 24 giờ để lấy ngày kế tiếp | Sai trong ngày DST | Tính start của ngày kế tiếp theo timezone |
| Dùng 23:59:59.999 làm cuối ngày | Mất dữ liệu precision cao | Dùng khoảng nửa mở |
| Giả định DST luôn một giờ | Sai với timezone có thay đổi khác | Dựa vào timezone database |
| Không xử lý gap/overlap | Lịch bị từ chối hoặc chạy sai giờ | Định nghĩa policy rõ |
| Dùng now() trực tiếp trong test | Test flaky quanh ranh giới | Inject fixed/mutable clock |
| Dùng wall clock đo timeout | Nhạy với đồng bộ hoặc chỉnh giờ | Dùng monotonic clock |
| Coi 30 ngày là một tháng | Sai kỳ hạn và billing | Phân biệt duration với calendar period |
| Cộng tháng không có policy cuối tháng | Ngày kỳ hạn bị trôi | Xác định clamp/reject/anchor |
| Bỏ qua holiday calendar | Tính sai ngày làm việc | Dùng calendar fixture có version |
| Chỉ test timestamp serialization | Bỏ sót semantics local date | Test cả type và ý nghĩa |
| Không ghi timezone database version | Khó tái hiện lịch tương lai | Ghi runtime và timezone data |
| Chỉ test một ngày bình thường | Bỏ sót gap, overlap và leap day | Thêm boundary cases theo lịch |

## 18. Quy trình thiết kế test cho thời gian

1. **Đọc requirement:** tìm các cụm như hôm nay, ngày mai, cuối ngày, sau N giờ, tháng kế tiếp, ngày làm việc và giờ địa phương.
2. **Phân loại temporal type:** instant, local date, local time, local datetime, duration hoặc calendar period.
3. **Xác định timezone authority:** UTC, tenant, location, user hoặc timezone khác được phê duyệt.
4. **Xác định DST policy:** cách xử lý local time không tồn tại hoặc bị lặp.
5. **Xác định calendar:** lịch Gregorian, tuần, holiday, fiscal calendar hoặc lịch tùy chỉnh.
6. **Xác định precision:** giây, milliseconds, microseconds hoặc đơn vị khác.
7. **Xác định phép tính:** elapsed duration hay calendar arithmetic.
8. **Xác định boundary:** trước, đúng tại và sau thời điểm/ngày/chu kỳ.
9. **Cố định clock:** dùng fixed, mutable hoặc monotonic fake phù hợp.
10. **Cố định dữ liệu timezone/calendar:** ghi version hoặc fixture.
11. **Chọn test scope:** unit cho logic, integration cho storage/scheduler/query, contract cho API/event temporal semantics.
12. **Thiết kế expected result:** ghi cả local representation và instant khi cần.
13. **Kiểm tra round-trip:** request, serialization, database và response.
14. **Phân tích failure:** tách lỗi logic, timezone source, timezone data, precision và môi trường.
15. **Truy vết và bảo trì:** liên kết test với requirement, policy và phiên bản dữ liệu lịch.

## 19. Checklist trước khi bàn giao

- [ ] Requirement được phân loại thành instant, local date/time, duration hoặc calendar period.
- [ ] Nguồn timezone có thẩm quyền đã được xác định.
- [ ] Timezone ID được dùng khi cần quy tắc địa phương.
- [ ] Không dùng timezone máy chủ thay cho timezone nghiệp vụ.
- [ ] Offset và timezone không bị nhầm lẫn.
- [ ] DST gap có expected policy.
- [ ] DST overlap có expected policy.
- [ ] Không giả định mọi thay đổi DST đều một giờ.
- [ ] Ngày địa phương được ánh xạ thành khoảng instant đúng.
- [ ] Khoảng truy vấn dùng start inclusive và end exclusive khi phù hợp.
- [ ] Ranh giới trước, tại và sau được kiểm tra.
- [ ] Ngày 29/02 và cuối tháng được bao phủ.
- [ ] Quy tắc đầu tuần, cuối tuần và fiscal calendar rõ ràng.
- [ ] Duration được phân biệt với calendar arithmetic.
- [ ] Timeout dùng monotonic clock khi phù hợp.
- [ ] Test không phụ thuộc now() hoặc timezone máy.
- [ ] Fixed/mutable clock được inject và kiểm soát.
- [ ] Serialization và database precision được kiểm tra.
- [ ] Recurring schedule có policy cho gap, overlap, misfire và duplicate.
- [ ] Timezone database/calendar version được ghi khi cần tái hiện.
- [ ] Expected result truy vết đến requirement và policy.
- [ ] Failure evidence đủ phân biệt lỗi sản phẩm, cấu hình và dữ liệu môi trường.

## Kết luận

Test thời gian đáng tin cậy bắt đầu bằng việc xác định hệ thống đang xử lý instant, ngày/giờ địa phương, duration hay phép tính lịch. Timezone phải lấy từ nguồn có thẩm quyền; offset cố định không thay thế timezone khi cần quy tắc DST và lịch sử. DST gap, overlap, ngày có độ dài khác 24 giờ, cuối tháng, năm nhuận và ngày nghỉ đều cần expected behavior được requirement xác nhận.

Dùng khoảng nửa mở cho ranh giới ngày khi phù hợp, inject clock để test có thể tái hiện và phân biệt wall clock với monotonic clock. Kiểm tra dữ liệu qua cả API, adapter và database ở đúng phạm vi; lưu timezone/calendar version khi kết quả phụ thuộc dữ liệu lịch. Mỗi test cần ghi rõ temporal type, timezone, policy, precision, boundary và nguồn yêu cầu để kết quả có thể truy vết và bảo trì.

