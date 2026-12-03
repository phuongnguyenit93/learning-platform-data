# Locale, múi giờ và quy ước mã hóa văn bản

Một chương trình có thể chạy đúng trên máy phát triển nhưng hiển thị ngày tháng sai khi triển khai ở khu vực khác, sắp xếp tên không đúng quy tắc địa phương, hoặc đọc một tệp thành ký tự lỗi. Những vấn đề này thường không bắt nguồn từ thuật toán nghiệp vụ mà từ cấu hình môi trường: **locale**, **timezone** và **text encoding**. Ba khái niệm có liên quan khi xử lý dữ liệu người dùng, nhưng mỗi khái niệm giải quyết một bài toán khác nhau.

Bài thuộc chương **Cấu hình môi trường** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Bài giải thích cách môi trường chạy cung cấp quy ước vùng miền, dữ liệu múi giờ và bảng ánh xạ ký tự; cách chương trình sử dụng chúng khi parse, hiển thị, so sánh và lưu dữ liệu; đồng thời chỉ ra các lỗi phổ biến khi chuyển môi trường, cập nhật dữ liệu timezone hoặc trao đổi văn bản giữa các hệ thống.

Sau bài học, bạn có thể:

- Phân biệt locale, timezone và text encoding.
- Hiểu locale identifier, language tag và quá trình locale negotiation/fallback.
- Phân biệt định dạng hiển thị với format dùng để trao đổi dữ liệu.
- Giải thích sự khác nhau giữa instant, local date-time, UTC offset và timezone.
- Xử lý thời điểm không tồn tại hoặc bị lặp khi chuyển giờ mùa hè.
- Phân biệt wall clock với monotonic clock.
- Nhận diện UTF-8, UTF-16, Unicode code point, grapheme cluster và normalization.
- Chọn encoding rõ ràng tại ranh giới file, terminal, network và API.
- Thiết kế kiểm thử cho nhiều locale, timezone và dữ liệu Unicode.
- Tránh phụ thuộc ngầm vào cấu hình mặc định của máy chạy.

## 1. Ba quy ước môi trường, ba câu hỏi khác nhau

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Locale** | Ngôn ngữ/vùng miền dùng quy tắc nào để hiển thị, phân loại và diễn giải dữ liệu? | Ngày tháng, số thập phân, tiền tệ, collation |
| **Timezone** | Một thời điểm được biểu diễn thành giờ dân sự ở khu vực nào? | UTC, Asia/Ho_Chi_Minh, Europe/Paris |
| **Text encoding** | Ký tự được biểu diễn thành byte như thế nào? | UTF-8, UTF-16LE |

Ba lớp có thể cùng tham gia một thao tác. Ví dụ, khi hiển thị thời điểm tạo hóa đơn:

1. Dữ liệu lưu trữ xác định một instant.
2. Timezone chuyển instant thành ngày/giờ dân sự ở khu vực người dùng.
3. Locale quyết định thứ tự ngày/tháng, tên tháng, dấu phân cách và cách hiển thị.
4. Text encoding biến chuỗi kết quả thành byte để gửi hoặc ghi ra thiết bị.

~~~mermaid
flowchart TD
    A["Dữ liệu thời gian / văn bản"] --> B["Timezone: instant → local date-time"]
    B --> C["Locale: định dạng và quy tắc vùng miền"]
    C --> D["Unicode text"]
    D --> E["Text encoding: Unicode → bytes"]
    E --> F["File / terminal / network"]
~~~

Sơ đồ là một ví dụ hiển thị dữ liệu. Khi đọc dữ liệu đầu vào, thứ tự xử lý có thể ngược lại: giải mã byte, parse theo format đã xác định, rồi diễn giải ngày giờ theo timezone và quy tắc nghiệp vụ.

## 2. Locale là gì?

**Locale** là tập quy ước theo ngôn ngữ và vùng miền mà phần mềm có thể dùng khi định dạng, phân loại hoặc diễn giải dữ liệu. Locale không chỉ là tên ngôn ngữ của giao diện.

Locale có thể ảnh hưởng tới:

- Định dạng ngày, tháng, năm và thứ trong tuần.
- Dấu phân cách phần nguyên và phần thập phân.
- Cách nhóm chữ số.
- Ký hiệu, vị trí và quy tắc hiển thị tiền tệ.
- Định dạng phần trăm và số âm.
- Thứ tự sắp xếp chuỗi (collation).
- Chuyển chữ hoa/thường theo quy tắc ngôn ngữ.
- Phân đoạn từ hoặc ký tự trong một số tác vụ văn bản.
- Thông điệp và nhãn hiển thị.

Ví dụ cùng một giá trị số có thể được hiển thị là `1,234.56` hoặc `1.234,56` tùy locale. Hai chuỗi này là hai cách biểu diễn của cùng một giá trị số, không phải hai giá trị số khác nhau.

### 2.1. Locale không đồng nghĩa ngôn ngữ giao diện

Ứng dụng có thể hiển thị giao diện tiếng Việt nhưng định dạng tiền tệ theo quy ước của một quốc gia khác. Một người dùng có thể muốn:

- Ngôn ngữ giao diện: tiếng Anh.
- Định dạng ngày: theo quy ước Việt Nam.
- Tiền tệ: VND.
- Timezone: Asia/Ho_Chi_Minh.

Các lựa chọn này có liên quan nhưng không bắt buộc phải lấy từ cùng một thiết lập.

### 2.2. Locale không tự quyết định timezone

Locale Việt Nam không chứng minh người dùng đang ở Việt Nam hoặc muốn dùng giờ Việt Nam. Người dùng có thể đang đi công tác, làm việc từ xa hoặc xem lịch của một khu vực khác. Nên cấu hình locale và timezone thành hai thuộc tính độc lập khi nghiệp vụ cần.

## 3. Locale identifier và language tag

Một locale identifier thường chứa thông tin về ngôn ngữ và có thể thêm script, region, variant hoặc extension. Trong môi trường quốc tế hóa hiện đại, language tag theo BCP 47 là một cách phổ biến để nhận diện ngôn ngữ và biến thể.

Ví dụ:

| Tag | Ý nghĩa khái quát |
|---|---|
| `vi` | Tiếng Việt |
| `vi-VN` | Tiếng Việt, vùng Việt Nam |
| `en-US` | Tiếng Anh, vùng Hoa Kỳ |
| `en-GB` | Tiếng Anh, vùng Vương quốc Anh |
| `zh-Hans` | Tiếng Trung, chữ giản thể |
| `zh-Hant-TW` | Tiếng Trung, chữ phồn thể, vùng Đài Loan |
| `sr-Latn` | Tiếng Serbia, chữ Latin |

Không phải mọi thư viện đều dùng chính xác cùng cú pháp hoặc cùng tập locale identifier. Một số API cũ có dạng riêng; hệ thống có thể cần chuyển đổi tag giữa các chuẩn.

### 3.1. Language, script và region có ý nghĩa khác nhau

- **Language:** ngôn ngữ, ví dụ tiếng Anh hoặc tiếng Việt.
- **Script:** hệ chữ, ví dụ Latin, Cyrillic, Simplified Han.
- **Region:** vùng/quốc gia dùng để chọn quy ước, ví dụ US, GB, VN.

Không nên tự suy ra region chỉ từ language. Cùng một ngôn ngữ có thể có cách viết, từ vựng, định dạng ngày hoặc tiền tệ khác nhau giữa các vùng.

### 3.2. Locale negotiation

Khi client yêu cầu một locale, ứng dụng có thể cần chọn locale gần nhất mà nó hỗ trợ. Quá trình này gọi là locale negotiation.

Ví dụ:

1. Người dùng yêu cầu một biến thể ngôn ngữ cụ thể.
2. Ứng dụng kiểm tra có bản dịch/locale data chính xác không.
3. Nếu không có, ứng dụng thử biến thể ít cụ thể hơn.
4. Nếu vẫn không có, dùng locale fallback đã công bố.

Fallback cần có quy tắc ổn định. Không nên âm thầm dùng locale của server vì kết quả có thể thay đổi khi request được chuyển sang node khác.

## 4. Locale fallback và nguồn cấu hình

Locale có thể được chọn từ:

- Thiết lập trong tài khoản người dùng.
- Ngôn ngữ/locale do client gửi trong request.
- Cấu hình của tenant hoặc tổ chức.
- Cấu hình mặc định của ứng dụng.
- Locale môi trường của process hoặc hệ điều hành.

Thứ tự ưu tiên phải phù hợp sản phẩm và được tài liệu hóa. Một ứng dụng web đa người dùng thường không nên dựa duy nhất vào locale mặc định của host.

### 4.1. Fallback cho bản dịch khác fallback cho formatting

Ứng dụng có thể không có bản dịch cho một locale nhưng vẫn có locale data để định dạng ngày/số. Ngược lại, có thể có bản dịch giao diện nhưng thư viện formatting không hỗ trợ đầy đủ quy tắc tương ứng.

Nên tách:

- Locale dùng để chọn message/catalog.
- Locale dùng để format số/ngày/tiền tệ.
- Locale hoặc collation dùng để sắp xếp.
- Locale dùng cho quy tắc casing/segmentation nếu có.

### 4.2. POSIX locale environment

Trên nhiều hệ Unix-like, các biến môi trường locale thường gặp gồm:

- `LANG`: locale mặc định.
- `LC_ALL`: ghi đè các category locale khác khi được đặt.
- `LC_CTYPE`: phân loại ký tự và một số quy tắc liên quan encoding.
- `LC_COLLATE`: quy tắc so sánh/sắp xếp.
- `LC_TIME`: định dạng ngày giờ.
- `LC_NUMERIC`: quy tắc số.
- `LC_MONETARY`: quy tắc tiền tệ.
- `LC_MESSAGES`: locale thông điệp.

Chi tiết và mức hỗ trợ phụ thuộc hệ điều hành, libc và locale data được cài. Một locale được khai báo trong biến môi trường nhưng không có dữ liệu tương ứng có thể khiến process rơi về mặc định hoặc phát sinh lỗi tùy nền tảng.

## 5. Định dạng hiển thị: ngày, số và tiền tệ

Locale chủ yếu ảnh hưởng cách hiển thị một giá trị cho con người. Giá trị nội bộ nên giữ kiểu dữ liệu phù hợp, rồi mới format tại ranh giới giao diện.

### 5.1. Ngày tháng

Cùng một ngày có thể được hiển thị theo nhiều thứ tự:

- Ngày/tháng/năm.
- Tháng/ngày/năm.
- Năm-tháng-ngày.

Chuỗi như `03/04/2026` có thể mơ hồ nếu không biết quy ước. Không nên parse ngày nhập từ người dùng bằng một format không được chỉ định rõ.

### 5.2. Số và dấu phân cách

Các locale có thể khác nhau ở:

- Dấu thập phân.
- Dấu nhóm hàng nghìn.
- Kích thước nhóm chữ số.
- Ký hiệu phần trăm.
- Dấu âm và vị trí dấu.

Không nên parse dữ liệu máy bằng cách loại dấu phẩy/dấu chấm theo locale mặc định của process.

### 5.3. Tiền tệ

Format tiền tệ có thể khác về:

- Ký hiệu hoặc mã tiền tệ.
- Vị trí ký hiệu trước/sau số.
- Khoảng trắng.
- Số chữ số thập phân.
- Quy tắc làm tròn.

Giá trị tiền nên được lưu bằng representation chính xác phù hợp nghiệp vụ, chẳng hạn integer đơn vị nhỏ nhất hoặc decimal có scale được định nghĩa. Không nên lưu một chuỗi đã format rồi dùng nó làm giá trị tính toán.

### 5.4. Display format không phải wire format

Chuỗi hiển thị dành cho người dùng thường không phù hợp làm dữ liệu trao đổi giữa các hệ thống. API hoặc file machine-readable nên có schema và quy tắc biểu diễn ổn định, ví dụ số theo format chuẩn hoặc timestamp theo ISO 8601/RFC 3339.

## 6. Collation, casing và so sánh chuỗi

So sánh chuỗi theo byte/code point không luôn giống sắp xếp theo quy tắc ngôn ngữ.

### 6.1. Collation

Collation xác định thứ tự so sánh chuỗi trong một locale. Quy tắc có thể xét:

- Chữ cái cơ bản.
- Dấu phụ.
- Chữ hoa/chữ thường.
- Ký tự tương đương theo ngôn ngữ.
- Trọng số phụ và mức so sánh.

Thứ tự phù hợp cho danh sách người dùng có thể khác thứ tự byte hoặc thứ tự Unicode code point.

### 6.2. Collation không phải identity comparison

Hai chuỗi có thể được coi tương đương ở một mức collation để sắp xếp/tìm kiếm nhưng vẫn khác nhau về byte hoặc code point. Không nên dùng collation để tạo khóa định danh duy nhất nếu semantics không được thiết kế cho mục đích đó.

### 6.3. Casing phụ thuộc ngôn ngữ

Chuyển chữ hoa/thường không phải lúc nào cũng là phép biến đổi một-một đơn giản. Một số ngôn ngữ có quy tắc đặc biệt theo locale; một ký tự có thể chuyển thành một chuỗi ký tự hoặc có cách xử lý khác theo ngữ cảnh.

Không nên dùng phép lower-case mặc định như một cách chuẩn hóa định danh bảo mật. Với identifier kỹ thuật, nên định nghĩa một quy tắc chuẩn hóa độc lập với locale và áp dụng nhất quán.

## 7. Locale data và tính nhất quán giữa môi trường

Locale behavior không chỉ đến từ mã ứng dụng. Nó còn phụ thuộc bộ dữ liệu của hệ điều hành hoặc thư viện quốc tế hóa.

Nguồn locale data có thể gồm:

- Locale database của OS/libc.
- CLDR data.
- ICU hoặc thư viện tương đương.
- Message catalog của ứng dụng.
- Database collation của hệ quản trị dữ liệu.

### 7.1. Cùng locale tag chưa chắc cùng kết quả

Hai máy cùng khai báo một locale tag nhưng có thể dùng phiên bản locale data khác nhau. Quy tắc hiển thị, collation hoặc ký hiệu tiền tệ có thể thay đổi theo cập nhật dữ liệu.

### 7.2. Ảnh hưởng tới sắp xếp và index

Nếu database index được tạo theo collation version cũ nhưng ứng dụng hoặc database sau nâng cấp dùng quy tắc mới, thứ tự so sánh có thể khác. Hệ thống cần biết liệu index hoặc dữ liệu đã được xây dựng theo collation version nào và có cần rebuild/reindex không.

### 7.3. Ghi nhận môi trường

Với hệ thống cần kết quả lặp lại được, nên ghi nhận:

- Locale tag được chọn.
- Locale data provider và version nếu có.
- Collation name/version.
- Quy tắc fallback.
- Phiên bản message catalog.

## 8. Timezone và thời gian dân sự

**Timezone** là bộ quy tắc dùng để chuyển đổi giữa thời điểm tuyệt đối và giờ địa phương. Nó không chỉ là một số giờ lệch cố định so với UTC.

Một timezone khu vực có thể có:

- UTC offset thay đổi theo thời điểm.
- Quy tắc chuyển giờ mùa hè (DST) hoặc thay đổi chính sách giờ.
- Lịch sử offset trong quá khứ.
- Các thay đổi do quyết định hành chính/chính trị.

Ví dụ, timezone theo khu vực có thể được định danh bằng IANA Time Zone Database, như `Asia/Ho_Chi_Minh` hoặc `Europe/Paris`.

### 8.1. Instant, local date-time và offset

Ba khái niệm cần phân biệt:

- **Instant:** một thời điểm xác định trên timeline, thường biểu diễn theo UTC hoặc epoch.
- **Local date-time:** giờ dân sự như 09:30 ngày 15 tháng 6, chưa xác định được instant nếu thiếu timezone và quy tắc.
- **UTC offset:** độ lệch tại một thời điểm, ví dụ +07:00.

Một offset không chứa toàn bộ quy tắc timezone. Offset +01:00 không cho biết khu vực đó có DST hay offset sẽ thay đổi trong tương lai.

### 8.2. Timezone region khác fixed offset

Fixed offset luôn dùng một độ lệch xác định. Region timezone dùng bộ quy tắc theo khu vực và ngày tháng.

Nếu nghiệp vụ cần giờ địa phương theo một thành phố/khu vực, hãy lưu timezone ID phù hợp. Nếu chỉ cần biểu diễn một instant đã biết, timestamp UTC có thể đủ.

## 9. DST: giờ không tồn tại và giờ bị lặp

Khi đồng hồ địa phương chuyển sang giờ mùa hè hoặc thay đổi offset theo quyết định của khu vực, có thể xuất hiện hai tình huống đặc biệt.

### 9.1. Gap: local time không tồn tại

Khi đồng hồ nhảy tiến, một khoảng giờ dân sự bị bỏ qua. Ví dụ, sau 01:59 có thể là 03:00; giờ 02:30 không tồn tại ở ngày đó trong timezone ấy.

Nếu người dùng tạo lịch vào local time không tồn tại, hệ thống cần chính sách rõ:

- Từ chối và yêu cầu chọn giờ khác.
- Dịch sang thời điểm hợp lệ tiếp theo.
- Áp dụng một quy tắc nghiệp vụ được công bố.

Không nên để thư viện tự điều chỉnh mà không biết semantics sản phẩm.

### 9.2. Fold: local time xuất hiện hai lần

Khi đồng hồ lùi, một khoảng giờ dân sự có thể xuất hiện hai lần. Ví dụ, 01:30 có thể tương ứng với hai instant khác nhau.

Hệ thống cần thêm thông tin để chọn lần thứ nhất hay thứ hai, hoặc yêu cầu người dùng xác nhận offset/instant.

### 9.3. Không giả định một ngày luôn có 24 giờ

Ngày dân sự ở một timezone có thể ngắn hơn hoặc dài hơn 24 giờ khi offset thay đổi. Không nên tính “ngày mai cùng giờ” bằng cách luôn cộng 24 giờ nếu nghiệp vụ muốn giữ giờ địa phương.

## 10. Lưu trữ và truyền thời gian đúng semantics

Chọn representation theo ý nghĩa dữ liệu.

### 10.1. Sự kiện đã xảy ra

Với event đã xảy ra, thường lưu instant theo UTC cùng độ chính xác cần thiết. Ví dụ:

~~~json
{
  "event_time": "2026-12-03T04:30:00Z"
}
~~~

UTC giúp so sánh và sắp xếp sự kiện xuyên timezone. Nếu cần hiển thị, chuyển instant sang timezone của người xem.

### 10.2. Lịch hẹn hoặc giờ nghiệp vụ trong tương lai

Một lịch hẹn “09:00 tại Paris vào ngày X” có thể cần lưu:

- Local date-time.
- Timezone region ID.
- Quy tắc giải quyết gap/fold.
- Instant đã được tính tại thời điểm xác nhận nếu nghiệp vụ cần audit.

Nếu chỉ lưu UTC instant, hệ thống có thể không giữ được ý nghĩa “luôn lúc 09:00 giờ địa phương” khi luật timezone thay đổi trước ngày diễn ra.

### 10.3. Timestamp có offset không thay thế timezone ID

Chuỗi timestamp có offset cho biết offset tại thời điểm đó. Nó không cho biết tên timezone hoặc bộ quy tắc tương lai. Nếu cần tái tạo lịch dân sự, cần lưu region timezone riêng.

### 10.4. Độ chính xác và định dạng

Timestamp cần quy định:

- Đơn vị và độ chính xác: giây, millisecond, microsecond...
- Time scale hoặc convention sử dụng.
- Có timezone/offset hay không.
- Cách biểu diễn giá trị thiếu/không hợp lệ.
- Cách xử lý leap second theo nền tảng nếu nghiệp vụ yêu cầu độ chính xác cao.

Không nên trộn epoch seconds, milliseconds và microseconds mà không có schema/đơn vị rõ ràng.

## 11. Wall clock và monotonic clock

Runtime thường cung cấp nhiều loại clock vì chúng giải quyết mục tiêu khác nhau.

- **Wall clock/realtime clock:** biểu diễn thời gian dân sự hoặc thời gian hệ thống; có thể được điều chỉnh bởi đồng bộ thời gian, quản trị viên hoặc thay đổi cấu hình.
- **Monotonic clock:** chỉ dùng để đo khoảng thời gian; không đi lùi theo các lần chỉnh wall clock và thường không mang ý nghĩa ngày giờ lịch.

### 11.1. Dùng đúng loại clock

| Nhu cầu | Clock phù hợp |
|---|---|
| Ghi timestamp sự kiện | Wall clock/realtime clock |
| Hiển thị ngày giờ cho người dùng | Wall clock + timezone + locale |
| Đo duration/latency | Monotonic clock |
| Timeout/deadline trong process | Monotonic clock hoặc API deadline có semantics tương đương |
| Lên lịch theo giờ địa phương | Local date-time + timezone rules |

### 11.2. Vì sao timeout không nên dựa vào wall clock?

Nếu đồng hồ hệ thống bị chỉnh lùi hoặc nhảy tiến, phép trừ hai wall-clock timestamp có thể cho duration sai. Timeout cần đo thời gian trôi qua bằng monotonic clock hoặc cơ chế deadline của runtime.

### 11.3. Monotonic timestamp không dùng để trao đổi giữa máy

Monotonic clock thường có epoch riêng của process/boot hoặc hệ thống. Giá trị của nó không có ý nghĩa như timestamp UTC và không nên gửi sang máy khác để so sánh trực tiếp.

## 12. Timezone database và cập nhật quy tắc

Timezone region được diễn giải bằng dữ liệu quy tắc, thường đến từ IANA Time Zone Database (tzdb) hoặc dữ liệu được nền tảng ánh xạ tương đương.

### 12.1. Quy tắc timezone có thể thay đổi

Chính phủ có thể đổi giờ chính thức, bỏ hoặc áp dụng DST, hoặc thay đổi ngày hiệu lực. Do đó:

- Kết quả chuyển đổi tương lai có thể đổi sau khi cập nhật tzdb.
- Hai node dùng phiên bản dữ liệu khác nhau có thể tính local time khác nhau.
- Một lịch hẹn dài hạn cần chính sách khi timezone rules thay đổi.

### 12.2. Cập nhật tzdb là cập nhật dữ liệu runtime

Không nhất thiết phải sửa mã ứng dụng để cập nhật timezone rules, nhưng cần bảo đảm process dùng đúng dữ liệu mới. Một số runtime nạp dữ liệu khi startup hoặc cache timezone object; thay file tzdata có thể chưa tác động tới process đang chạy.

### 12.3. Ghi nhận timezone data version

Với hệ thống lịch, giao dịch hoặc báo cáo cần audit, nên ghi nhận nguồn/version timezone data hoặc lưu cả instant đã xác nhận và local-time intent theo nhu cầu nghiệp vụ.

## 13. Unicode và mô hình ký tự

Văn bản hiện đại thường được xử lý theo Unicode, nhưng “một ký tự” có thể được hiểu theo nhiều đơn vị:

- **Byte:** đơn vị dữ liệu trong file/network.
- **Code unit:** đơn vị của một encoding như UTF-16.
- **Unicode code point:** giá trị mã trong không gian Unicode.
- **Grapheme cluster:** đơn vị người dùng thường cảm nhận như một ký tự hiển thị.

Một grapheme cluster có thể gồm nhiều code point. Ví dụ, một chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một chữ cái cộng với combining mark.

### 13.1. Byte length không phải character count

Một chuỗi UTF-8 có thể dùng số byte khác nhau cho các code point. Chuỗi có emoji hoặc ký tự ngoài ASCII thường chiếm nhiều byte hơn số ký tự người dùng nhìn thấy.

Không nên dùng byte length để quyết định số ký tự cho phép trong tên người dùng hoặc giới hạn giao diện, trừ khi yêu cầu thật sự là giới hạn số byte.

### 13.2. Code point count cũng không phải độ dài hiển thị

Một emoji có thể gồm nhiều code point nối bằng zero-width joiner. Một chữ có combining mark có thể gồm nhiều code point nhưng được hiển thị như một grapheme. Khi giới hạn độ dài theo trải nghiệm người dùng, cần grapheme segmentation phù hợp.

## 14. UTF-8, UTF-16 và encoding khác

**Encoding** quy định cách chuyển Unicode code point thành byte/code unit.

| Encoding | Đặc điểm |
|---|---|
| UTF-8 | Độ dài biến thiên 1–4 byte cho một code point; tương thích ASCII ở vùng byte ASCII |
| UTF-16 | Dùng code unit 16-bit; một code point có thể cần một hoặc hai code unit (surrogate pair) |
| UTF-32 | Dùng code unit 32-bit cho mỗi code point; tốn dung lượng hơn với nhiều văn bản phổ biến |
| Legacy encoding | Bộ ký tự hạn chế hoặc quy tắc riêng, thường phụ thuộc nền tảng/vùng miền |

### 14.1. UTF-8 không phải một byte cho mọi ký tự

ASCII nằm trong một byte UTF-8. Nhiều ký tự có dấu, chữ viết khác và emoji cần nhiều byte. Nếu cắt chuỗi UTF-8 tùy ý theo byte, có thể cắt giữa một sequence và tạo văn bản không hợp lệ.

### 14.2. UTF-16 có surrogate pair

UTF-16 dùng một code unit cho nhiều code point phổ biến nhưng dùng hai code unit cho code point ngoài Basic Multilingual Plane. Không nên giả định một code unit UTF-16 luôn là một Unicode character.

### 14.3. BOM và byte order

Một số encoding hoặc định dạng có thể dùng Byte Order Mark (BOM) để nhận diện encoding/byte order. UTF-8 BOM có thể xuất hiện trong một số file, nhưng không phải mọi parser đều xử lý giống nhau. Cần quy định rõ file format có cho phép BOM hay không.

### 14.4. Encoding phải được xác định tại boundary

Không nên giả định encoding mặc định của OS, terminal hoặc thư viện là UTF-8. Hãy xác định encoding cho:

- File đọc/ghi.
- HTTP request/response body.
- Message queue payload.
- Database connection và column.
- Command-line input/output.
- Log và telemetry.
- Clipboard hoặc giao tiếp với ứng dụng desktop.

## 15. Unicode normalization

Cùng một văn bản có thể có nhiều chuỗi code point tương đương về mặt hiển thị hoặc ý nghĩa. Unicode normalization tạo representation chuẩn theo một quy tắc xác định.

Các dạng phổ biến:

- **NFC:** canonical decomposition rồi composition.
- **NFD:** canonical decomposition.
- **NFKC:** compatibility decomposition rồi composition.
- **NFKD:** compatibility decomposition.

### 15.1. Vì sao normalization quan trọng?

Hai chuỗi có thể nhìn giống nhau nhưng có byte/code point khác nhau. Nếu hệ thống so sánh byte trực tiếp, có thể:

- Tạo hai khóa trùng về hiển thị.
- Không tìm thấy tên đã lưu dưới representation khác.
- Tạo duplicate khi nhập liệu từ nhiều nguồn.
- Không nhất quán giữa database, cache và ứng dụng.

### 15.2. Chọn normalization theo semantics

Không nên tự động áp dụng NFKC cho mọi nội dung văn bản vì compatibility normalization có thể gộp các khác biệt mà một số nghiệp vụ cần giữ. Cần xác định normalization cho từng loại dữ liệu, ví dụ identifier, search key hoặc nội dung nguyên văn.

### 15.3. Normalization không giải quyết mọi vấn đề bảo mật

Ký tự nhìn giống nhau từ các script khác nhau (confusables), ký tự điều khiển hướng chữ và ký tự vô hình vẫn có thể gây nhầm lẫn. Với username, domain hoặc identifier nhạy cảm, cần chính sách Unicode security phù hợp thay vì chỉ normalize.

## 16. Encoding và locale tại ranh giới dữ liệu

Lỗi encoding thường xuất hiện khi dữ liệu đi qua nhiều thành phần có giả định khác nhau.

### 16.1. File

File cần có quy ước encoding rõ ràng trong format hoặc metadata. Nếu không, reader có thể đoán sai encoding và tạo mojibake (văn bản hiển thị sai do giải mã bằng encoding không đúng).

### 16.2. Network/API

Protocol hoặc content type cần quy định encoding. Với JSON, ecosystem thường dùng UTF-8 cho trao đổi; hệ thống vẫn cần tuân theo chuẩn và kiểm tra parser thực tế thay vì dựa vào locale máy chủ.

### 16.3. Database

Database, database client và ứng dụng cần thống nhất encoding. Cần kiểm tra:

- Database encoding.
- Client connection encoding.
- Column/type semantics.
- Collation.
- Normalization policy nếu cần.
- Cách xử lý dữ liệu cũ không hợp lệ.

### 16.4. Terminal và log

Terminal có thể dùng code page hoặc encoding khác với file/log. Một chuỗi UTF-8 hợp lệ có thể hiển thị sai nếu terminal giải mã theo encoding khác. Log nên có encoding nhất quán và pipeline thu thập phải giữ nguyên byte hoặc giải mã đúng.

### 16.5. Locale không phải encoding

Locale có thể ảnh hưởng cách phân loại/format ký tự và trong một số môi trường liên quan tới encoding mặc định, nhưng nó không thay thế khai báo encoding. Một locale không tự biến byte đã lưu thành UTF-8.

## 17. Cấu hình runtime trong container và môi trường triển khai

Container hoặc image tối giản có thể thiếu locale data, timezone database hoặc certificate bundle dù ứng dụng đã được đóng gói.

### 17.1. Locale data có thể không được cài

Một image có thể chỉ có locale mặc định hoặc tập locale rất nhỏ. Khi ứng dụng yêu cầu locale khác, thư viện có thể báo lỗi, fallback hoặc format theo quy tắc khác.

### 17.2. Timezone data có thể thiếu hoặc cũ

Nếu tzdb không có trong image hoặc không được cập nhật, timezone region có thể không resolve được hoặc quy tắc tương lai sai. Nên xác định package/dữ liệu timezone cần thiết và quy trình cập nhật.

### 17.3. Environment variables là một phần cấu hình

Trên Unix-like, biến `LANG`, `LC_ALL` và `TZ` có thể ảnh hưởng hành vi process hoặc thư viện. Không phải mọi runtime đều đọc lại biến môi trường sau startup; một số thiết lập chỉ được áp dụng khi khởi tạo.

### 17.4. Không phụ thuộc cấu hình ngầm của host

Một container nên khai báo rõ locale và timezone cần thiết, đồng thời cài đúng data package. Nếu ứng dụng cần output máy ổn định, nên dùng format invariant/explicit thay vì locale hiển thị của host.

## 18. Bảo mật và tính đúng đắn khi xử lý văn bản/thời gian

Locale, timezone và Unicode có thể tạo lỗi không chỉ ở giao diện mà cả xác thực, phân quyền, lưu trữ và audit.

### 18.1. Không dùng chuỗi hiển thị làm dữ liệu chuẩn

Chuỗi ngày, số hoặc tiền tệ đã format có thể mơ hồ hoặc thay đổi theo locale. Lưu giá trị typed/canonical và chỉ format khi hiển thị.

### 18.2. Kiểm soát Unicode trong identifier

Với username, hostname, domain, file path hoặc khóa định danh:

- Quy định tập ký tự được phép.
- Quy định normalization.
- Xử lý confusable và ký tự vô hình theo threat model.
- Dùng comparison semantics nhất quán giữa các tầng.
- Không để database collation và application comparison mâu thuẫn.

### 18.3. Timestamp và audit

Audit log nên giữ instant có timezone/UTC rõ ràng. Nếu cần chứng minh giờ dân sự đã được hiển thị cho người dùng, có thể lưu thêm timezone ID hoặc local-time context có liên quan.

### 18.4. Parse nghiêm ngặt ở ranh giới tin cậy

Với machine protocol, nên dùng format và encoding được chỉ định. Không nên thử nhiều encoding một cách tùy tiện rồi chọn kết quả “trông có vẻ đúng”; cách đó dễ tạo diễn giải khác nhau giữa các hệ thống.

## 19. Kiểm thử locale, timezone và encoding

Một bài test chạy duy nhất trên locale và timezone của máy phát triển không đủ để phát hiện lỗi môi trường.

### 19.1. Locale test matrix

Kiểm tra các nhóm:

- Ngôn ngữ và region khác nhau.
- Locale có dấu phân cách số khác nhau.
- Quy tắc ngày tháng khác nhau.
- Currency có vị trí/ký hiệu khác nhau.
- Collation và casing đặc thù.
- Locale data thiếu hoặc fallback.

### 19.2. Timezone test matrix

Kiểm tra:

- UTC và timezone có offset khác.
- Thời điểm trước/sau khi đổi DST.
- Local time nằm trong gap.
- Local time nằm trong fold.
- Ngày cuối tháng/năm và năm nhuận.
- Timestamp ở ranh giới ngày theo timezone khác nhau.
- Tzdb version cũ/mới khi nghiệp vụ lưu lịch tương lai.

### 19.3. Encoding/Unicode test matrix

Kiểm tra:

- ASCII và văn bản đa ngôn ngữ.
- UTF-8 nhiều byte.
- UTF-16 surrogate pair.
- Combining marks và normalization forms.
- Emoji/ZWJ/grapheme cluster.
- BOM có/không có theo format.
- Byte sequence sai hoặc bị cắt cụt.
- Ký tự điều khiển và confusable.
- Round-trip qua file, database, network và log.

### 19.4. Deterministic test

Đối với output máy, nên cố định:

- Locale invariant hoặc locale được chỉ định.
- Timezone/clock trong test.
- Encoding.
- Format version.
- Tzdb/locale data version nếu kết quả phụ thuộc chúng.

Không nên so sánh chuỗi hiển thị phụ thuộc host nếu test thực sự muốn kiểm tra giá trị nghiệp vụ.

## 20. Ví dụ tổng hợp: dịch vụ lịch đa khu vực

Một dịch vụ cho phép người dùng tạo lịch hẹn và gửi thông báo.

### 20.1. Dữ liệu cần lưu

Giả sử người dùng đặt cuộc hẹn lúc 09:00 tại Paris vào một ngày trong tương lai. Dịch vụ có thể lưu:

~~~json
{
  "local_date_time": "2027-03-28T09:00:00",
  "time_zone": "Europe/Paris",
  "gap_fold_policy": "reject_ambiguous",
  "confirmed_instant": "2027-03-28T07:00:00Z"
}
~~~

Các field trên minh họa một schema. Quy tắc thực tế cần xác định cách xử lý khi timezone rules thay đổi trước ngày hẹn.

### 20.2. Khi gửi thông báo

1. Dịch vụ đọc local date-time và timezone ID.
2. Dùng timezone database hiện hành để xác định instant theo policy.
3. Scheduler dùng clock/deadline phù hợp để chờ tới thời điểm thực thi.
4. Nội dung thông báo format ngày giờ theo locale người nhận.
5. Chuỗi được encode UTF-8 trước khi gửi qua API/message broker theo contract.

### 20.3. Các lỗi có thể xảy ra

- Image thiếu tzdb nên không resolve được Europe/Paris.
- Node dùng tzdb version cũ nên tính instant khác.
- Lịch nằm trong DST gap/fold nhưng không có policy.
- Worker dùng wall clock bị chỉnh để tính timeout.
- Template format ngày theo locale server thay vì locale người nhận.
- Message bị giải mã sai encoding và làm hỏng tên người nhận.

Tách rõ ba lớp giúp xác định lỗi nằm ở timezone rules, locale formatting hay byte encoding.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Locale chỉ là ngôn ngữ giao diện.” | Locale còn ảnh hưởng số, ngày, tiền tệ, collation và casing. |
| “Locale tự quyết định timezone.” | Locale và timezone là hai thiết lập độc lập. |
| “Một locale tag bảo đảm mọi máy format giống nhau.” | Locale data provider/version có thể khác nhau. |
| “Ngày 03/04 luôn có nghĩa giống nhau.” | Thứ tự ngày/tháng phụ thuộc format được chỉ định. |
| “Timestamp có offset là đủ để tái tạo timezone.” | Offset không chứa region rules hoặc lịch sử/tương lai DST. |
| “Một ngày luôn có 24 giờ.” | Ngày dân sự có thể ngắn/dài hơn khi offset thay đổi. |
| “UTC dùng được cho mọi lịch tương lai.” | Lịch giữ giờ địa phương có thể cần local time và region timezone. |
| “Wall clock phù hợp để đo timeout.” | Dùng monotonic clock/deadline để đo thời gian trôi qua. |
| “Một byte là một ký tự.” | Encoding như UTF-8 có độ dài biến thiên; byte count khác character count. |
| “Một UTF-16 code unit là một ký tự.” | Một code point có thể dùng surrogate pair; grapheme còn có thể gồm nhiều code point. |
| “Hai chuỗi nhìn giống nhau có cùng byte.” | Unicode có thể có nhiều representation; normalization có thể cần thiết. |
| “UTF-8 tự động được dùng ở mọi nơi.” | File, terminal, database và API cần encoding contract rõ. |
| “Locale sẽ tự sửa encoding sai.” | Locale không biến byte sai encoding thành văn bản đúng. |
| “Normalize là đủ để chống giả mạo Unicode.” | Confusables, bidi và ký tự vô hình cần chính sách riêng. |
| “Container có ứng dụng là có đủ locale/timezone data.” | Image tối giản có thể thiếu hoặc dùng dữ liệu cũ. |

## 22. Ghi nhớ và áp dụng

Khi triển khai chương trình ở môi trường có người dùng hoặc dữ liệu đa khu vực, hãy kiểm tra:

1. **Locale:** Locale nào dùng cho giao diện, format số/ngày/tiền tệ, collation và casing?
2. **Negotiation:** Locale đến từ user, client, tenant hay process default? Fallback có rõ không?
3. **Timezone:** Dữ liệu là instant hay local date-time? Có cần region timezone ID không?
4. **DST:** Gap/fold được xử lý thế nào? Lịch tương lai phản ứng ra sao khi timezone rules thay đổi?
5. **Clock:** Timestamp dùng wall clock; timeout và duration dùng monotonic clock chưa?
6. **Encoding:** File, network, database, terminal và log có encoding được chỉ định không?
7. **Unicode:** Byte length, code point, grapheme và normalization có được dùng đúng mục đích?
8. **Environment:** Container/host có locale data và timezone database đúng phiên bản không?
9. **Determinism:** Dữ liệu máy có dùng format invariant và output ổn định giữa node không?
10. **Testing:** Có test nhiều locale, timezone, DST boundary, Unicode và dữ liệu không hợp lệ không?

**Locale** quy định cách diễn giải và trình bày theo ngôn ngữ/vùng miền. **Timezone** quy định cách chuyển đổi giữa instant và giờ dân sự. **Text encoding** quy định cách biểu diễn văn bản thành byte. Chúng cần phối hợp nhưng không thể thay thế nhau; mỗi ranh giới dữ liệu phải có quy ước rõ ràng.

Trong **RUNTIME_FUNDAMENTALS**, runtime chịu ảnh hưởng của cấu hình và dữ liệu môi trường mà chương trình sử dụng khi chạy. Khai báo rõ locale, timezone và encoding giúp kết quả nhất quán giữa máy phát triển, server, container và dịch vụ khác; đồng thời tránh lỗi hiển thị, sai lệch lịch, hỏng văn bản và sai semantics khi trao đổi dữ liệu — độc lập với ngôn ngữ lập trình.
