# Xử lý số nhiều, tham số và thứ tự câu theo ngôn ngữ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **một câu đã dịch đúng từ vựng vẫn có thể sai ngữ pháp** khi giá trị đếm, tên người, trạng thái hoặc thứ tự tham số thay đổi.
2. Phân biệt **plural cardinal** (bao nhiêu), **plural ordinal** (thứ mấy), **exact-number branch**, **ngữ pháp giống/cách/xưng hô** và **biến thể nội dung**; không coi tất cả là phép thử `count == 1`.
3. Sử dụng dữ liệu Unicode CLDR và plural resolver của nền tảng để xử lý tiếng Anh, Việt, Nga, Ba Lan, Ả Rập, Pháp và Nhật trong những ví dụ cụ thể.
4. Nhận biết các nhóm plural `zero/one/two/few/many/other` và hiểu chúng **không tương ứng cố định** với các số 0/1/2/3/5 trên mọi ngôn ngữ.
5. Mô tả cách plural selection có thể khác giữa **số nguyên, số thập phân, cách viết có số 0 cuối**, cardinal và ordinal.
6. Viết **template trọn câu**, không ghép các chuỗi rời như `"You have" + n + "photos"`, đồng thời cung cấp ngữ cảnh cho người dịch.
7. Thiết kế **schema tham số có tên, kiểu, đơn vị, định dạng, tính tùy chọn và độ nhạy cảm** để kiểm bản dịch trên Android/iOS/backend.
8. Hiểu placeholder **có vị trí** như `%1$s`/`%2$d` trên Android và cách đổi thứ tự mà không đổi định danh đối số.
9. Sử dụng Android `<plurals>`, `getQuantityString()`, Compose `pluralStringResource()` và lưu ý giới hạn của từng định dạng resource.
10. Sử dụng iOS **String Catalog (`.xcstrings`)** để quản plural variation/interpolation, phân biệt đường tương thích `.stringsdict` và `.strings`.
11. Phân biệt **ICU MessageFormat** và các cú pháp của Android XML, Foundation, SwiftUI/String Catalog; không sao chép một template giữa chúng rồi kỳ vọng tự chạy.
12. Xử lý đúng thứ tự câu khi bản dịch chuyển vị trí tên người/mã biên bản/thời điểm, kể cả **text hai chiều RTL/LTR** và chuỗi do người dùng nhập.
13. Phân biệt **message localization**, **number/date/currency/unit formatting** và **wire/storage representation**, tránh dùng chuỗi đã format làm giá trị nghiệp vụ.
14. Giải thích vì sao tham số phải được **escape theo rendering context**, hạn chế HTML/Markdown/URL injection và không ghi dữ liệu cá nhân vào bản dịch/telemetry.
15. Thiết kế copy an toàn cho các trạng thái **offline PENDING**, **local saved**, **server ACKED**, **retryable failure**, không dịch sai thành đồng bộ thành công.
16. Thiết kế contract backend/client khi truyền `message_key + typed_params` hoặc content đã localize, xử lý **offline cache, locale changes, schema versions và old clients**.
17. Xây **CI checks, pseudolocalization, native linguistic QA, property/boundary tests**, kèm ma trận **64 ca thử** và **16 điều kiện nghiệm thu**.
18. Ra quyết định GO/NO GO qua tình huống nhiều ngôn ngữ có số liệu nhất quán, rồi tự giải bài tập riêng với tập locale/plural và dữ liệu offline khác.

Bài thuộc chương **Quốc tế hóa** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS bằng SDK gốc, xử lý vòng đời, quyền, lưu trữ ngoại tuyến, background work và xem xét giải pháp đa nền tảng. Chủ đề này tập trung vào **ngữ nghĩa của một thông điệp thay đổi theo dữ liệu**, thay vì chỉ thêm nhiều locale vào danh sách bản dịch. Việc lựa chọn câu sai như “7 ảnh đã đồng bộ” khi backend mới chỉ nhận request có thể khiến người dùng xóa ảnh gốc trước ACK.

> **Nguyên tắc:** *Người dịch phải nhận được **câu hoàn chỉnh và ngữ cảnh**, ứng dụng phải cung cấp **tham số đúng kiểu và quy tắc plural của locale**, còn hệ thống nghiệp vụ phải giữ **trạng thái và dữ liệu gốc** độc lập với câu đang hiển thị.*

**Giả định và giới hạn:** ví dụ Android/iOS/ICU phụ thuộc API, CLDR version và toolchain khi triển khai. Mọi app, mã, bản build, câu dịch ví dụ, số liệu và kết quả test đều **giả lập để học**, không phải bản dịch đã được native linguist xác nhận hay chứng cứ một bản production đã được thử. Các tình huống được xây dựng tự chứa với dữ kiện cụ thể, tách biệt và không đại diện cho dữ liệu khách hàng thật.

## 1. Câu chuyện xuyên suốt: SurveyTrail Mobile có ảnh chưa đồng bộ

### 1.1. Tình huống sản phẩm

**SurveyTrail Mobile** cho kỹ thuật viên tạo phiếu khảo sát, ghi chú và chụp ảnh hiện trường khi mất mạng. Khi có mạng, một tác vụ nền gửi các ảnh/biên bản lên backend. Giao diện cần giải thích chính xác:

- **0 ảnh đang chờ:** không có original pending.
- **1 ảnh đang chờ:** câu có số lượng phù hợp từng ngôn ngữ.
- **2, 3, 5, 11, 21, 100 ảnh:** cách nói **không giống tiếng Anh** ở nhiều locale.
- **Đã lưu cục bộ:** dữ liệu bền trên máy, **chưa đồng nghĩa** server đã ACK.
- **Server xác nhận:** chỉ khi đúng operation/owner đã commit trên backend.
- **Không xóa ảnh:** cảnh báo critical nếu original chưa được xác nhận và lưu giữ đủ.

Nếu đội ghép `"You have " + n + " pending photos"`, native reviewers không thể thay đổi hoàn chỉnh cấu trúc câu; RTL, CLDR plural và screen-reader announcements cũng dễ sai.

### 1.2. Các locale để học cùng một bộ tình huống

| Locale | Lý do chọn | Kiểm thử cốt lõi |
| --- | --- | --- |
| `vi-VN` | Tiếng Việt | Hình thức câu theo số không nhất thiết chọn one/other như tiếng Anh |
| `en-US` | Tiếng Anh | 1 vs 0/2 ở cardinal; dạng ordinal riêng |
| `ru-RU` | Tiếng Nga | one/few/many/other; nhóm 11/12/14 và số thập phân |
| `pl-PL` | Tiếng Ba Lan | one/few/many/other, không giống hoàn toàn tiếng Nga |
| `ar-EG` | Tiếng Ả Rập | zero/one/two/few/many/other, layout RTL và Bidi |
| `fr-FR` | Tiếng Pháp | Không dùng quy tắc `count == 1` từ tiếng Anh |
| `ja-JP` | Tiếng Nhật | Cardinal thường dùng other, trật tự câu và đơn vị đếm |

Đây là **7 locale được đội giả định hỗ trợ**, không phải tuyên bố mọi variant vùng/script có cùng quy tắc. Tiếng Nga, Ba Lan và Arabic có cách ngữ pháp liên quan danh từ/phần câu, không chỉ một nhãn category.

### 1.3. Dữ liệu thử giả định

| Mục | Giá trị | Vai trò |
| --- | --- | --- |
| Case ID | `surveytrail-grammar-2026r1` | Bản xét giả |
| Android applicationId | `com.example.surveytrail` | ID minh họa |
| iOS Bundle ID | `com.example.surveytrail` | ID minh họa |
| Candidate Android | `3.4.0 (340000)` | versionName/versionCode |
| Candidate iOS | `3.4.0 (240)` | marketing/CFBundleVersion |
| Target locales | **7** | Bảng mục 1.2 |
| Message keys | **120** | Bao gồm plurals, placeholders và copy thường |
| Critical keys | **18** trong 120 | Cảnh báo data/privacy/destructive |
| Required locale-key cells | **840** | 120 × 7 |
| Missing/invalid cells | **5** | 3 ru-RU, 2 ar-EG |
| Critical invalid trong 2 ar-EG | **1** | `pending_originals_delete_warning` |
| Critical missing ở ru-RU | **0** | 3 noncritical |
| Backend dynamic messages | **14** | Có schema/version khác asset app |
| QA records before update | **28 bản ghi** | Bền qua locale switch |
| Original pending photos | **7 ảnh** | Không xóa trước server ACK |
| Business record | `SURV-034`, revision **5** | Owner-scoped |
| Operation ID | `OP-SURV-034-1` | Idempotent business upload |
| Owner | `TECH-A / TEAM-ALPHA` | Dữ liệu của A |
| Other account | `TECH-B / TEAM-BETA` | Negative access |

Giả định mọi cell còn lại đã có **review approval**. Đây là cách đơn giản hóa để tính coverage, **không** coi “có chuỗi” mặc nhiên tương đương “đúng ngữ pháp/đã được duyệt” ở dự án thật. Một `critical` bị thiếu hoặc sai vẫn có thể gây **NO GO** dù tổng đạt trên 99%.

### 1.4. Các trường hợp lỗi dễ đánh lừa

1. UI nói “0 ảnh” nhưng source ảnh vẫn còn 7 pending do count lấy từ server, không phải local outbox.
2. App render “1 photos” trong en-US vì bỏ qua plural.
3. App render category `few` cho 11 ở ru-RU vì lấy chữ số cuối = 1 mà không xét nhóm 11–14.
4. Android XML `plurals` chọn category đúng nhưng code quên truyền đối số cho `%d`.
5. iOS string catalog đã có singular/other nhưng không có variation phù hợp cho Arabic.
6. Translator chuyển `%1$s` thành `%1$d` khiến render fail.
7. Câu tiếng Ả Rập chèn ID Latin `SURV-034` khiến dấu gạch ngang/ngoặc bị xáo.
8. Người dùng đổi locale, app tái tạo Activity/Scene và xóa 1/7 ảnh chưa upload.
9. Client cũ nhận template/backend parameter mới, không hiểu được mà hiển thị raw key.
10. Cảnh báo `PENDING_UPLOAD` bị dịch thành “Đã đồng bộ”; người dùng tưởng có thể gỡ app.

### 1.5. Các nguyên tắc kiểm được

- **State nguồn:** `PENDING_UPLOAD`, `ACKED`, `FAILED_RETRYABLE` là stable domain states; translation không thay semantic.
- **One message per meaning:** `pending_photos_count` và `sync_confirmed_message` là hai keys khác.
- **Parameters typed:** `photoCount:Int`, `recordCode:OpaqueString`, `syncedAt:Instant`, không truyền raw định dạng tùy locale.
- **Plural chosen by locale/runtime**, không chọn theo if English.
- **Data safety:** trước ACK phải giữ **7/7 original photos**, regardless UI language.
- **Review:** tất cả **18 × 7 = 126 critical cells** phải approved; một critical invalid là **NO GO**.

## 2. Vì sao số nhiều là vấn đề ngữ pháp, không phải một if

### 2.1. Số đếm cardinal khác số thứ tự ordinal

**Cardinal** trả lời “Có bao nhiêu?”: *1 ảnh, 2 ảnh, 5 ảnh*. **Ordinal** trả lời “Thứ mấy?”: *lần thứ nhất, lần thứ hai*. Plural category của hai kiểu **không thể dùng thay nhau**. Tiếng Anh có dạng ordinal khác nhau cho 1st, 2nd, 3rd, 4th; 11th/12th/13th là các ngoại lệ đáng kiểm. Không lấy `cardinal one` để tạo hậu tố ordinal.

### 2.2. Category là tên nhóm ngữ pháp, không là giá trị n

Unicode CLDR dùng các nhãn `zero, one, two, few, many, other` để nhóm **các giá trị có cách diễn đạt giống nhau trong locale đó**. Một locale có thể không dùng đủ các nhóm, và `other` luôn là nhóm fallback. Tên nhóm không đảm bảo `zero` chỉ dành cho `0` hay `one` luôn dành cho `1` ở mọi locale.

### 2.3. Bảng ví dụ với số nguyên

| Locale | 0 | 1 | 2 | 3 | 5 | 11 | 21 | 100 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| en-US | other | one | other | other | other | other | other | other |
| vi-VN | other | other | other | other | other | other | other | other |
| ru-RU | many | one | few | few | many | many | one | many |
| pl-PL | many | one | few | few | many | many | many | many |
| ar-EG | zero | one | two | few | few | many | many | other |
| fr-FR | one | one | other | other | other | other | other | other |
| ja-JP | other | other | other | other | other | other | other | other |

Đây là các **kết quả kỳ vọng theo quy tắc cardinal CLDR điển hình cho số nguyên đã chọn**. Đối chiếu khi implementation dùng CLDR version/OS locale khác; **không** sao chép bảng để viết một engine plural riêng. Với locale có form đọc/chữ dạng đặc biệt, các categories vẫn cần review native.

### 2.4. Phản ví dụ tiếng Nga: 1, 11, 21

Nếu code chỉ xét `count % 10 == 1`, ta gán 11 vào one và sai. Quy tắc cardinal cho số nguyên tiếng Nga còn phụ thuộc hai chữ số cuối và trường hợp 11–14; ví dụ 1, 21 thường one; 2, 3 few; 5, 11 many. Cách viết số thập phân và số có chữ số phân số có thể chuyển sang category khác. **Dùng CLDR/runtime**, không duy trì hàng chục if tự chế.

### 2.5. Phản ví dụ Ba Lan: số 21 không giống tiếng Nga

Trong mẫu cardinal tiếng Ba Lan, **21 thuộc many**, khác ru-RU (21 one). Điều này cho thấy không thể gom “các ngôn ngữ Slav” vào một rule. Native grammatical choice cũng có thể cần danh từ thay đổi hình thái, không chỉ thêm "s" như tiếng Anh.

### 2.6. Phản ví dụ Arabic: sáu nhóm

Với số nguyên điển hình, 0→zero, 1→one, 2→two, 3–10→few, 11–99→many trong một số dải theo modulo, 100→other. Arabic text còn cần **RTL/Bidi** và đúng dạng danh từ; không chỉ chọn category rồi giữ câu tiếng Anh theo thứ tự cũ.

### 2.7. Phản ví dụ tiếng Việt và tiếng Nhật

Tiếng Việt và Nhật có thể dùng cardinal `other` cho mọi số trong bảng, nhưng câu vẫn có **cấu trúc, classifier/đơn vị đếm và trật tự** khác nhau. “Chỉ dùng other” **không** đồng nghĩa có thể ghép nguyên câu tiếng Anh và thay danh từ.

### 2.8. Quy tắc dùng bảng trong thiết kế

Mỗi thông điệp cần kiểm **locale + count + sentence rendered + a11y speech**, không chỉ kiểm tên category. Bảng category hữu ích để lập test coverage nhưng **người dịch phải cung cấp các câu có nghĩa**, còn runtime/plural resolver quyết định nhánh theo số thực và locale.

## 3. Cardinal, ordinal, exact match và giá trị thập phân

### 3.1. Cardinal

`pending_photos_count` là câu cardinal. Với mỗi locale, runtime có thể chọn các category khác nhau. Các biến số như `0`, `1`, `2`, `3`, `11` phải được test; không yêu cầu translator tự viết một đoạn source code chọn category.

### 3.2. Ordinal

Thông điệp “Đây là lần tải lên thứ N” là ordinal. Một quy tắc tiếng Anh:

~~~text
1st, 2nd, 3rd, 4th
11th, 12th, 13th
21st, 22nd, 23rd
~~~

Không xây hậu tố ordinal bằng `n % 10` vì 11–13. Các locale khác có thể dùng cấu trúc hoàn toàn khác; gọi formatter hỗ trợ ordinal hoặc bản dịch theo locale/semantics, không dùng Android `<plurals>` cardinal như hệ ordinal hoàn chỉnh.

### 3.3. Exact-number branch là quy tắc nội dung riêng

Product có thể muốn câu đặc biệt khi `0`: “Không có ảnh nào đang chờ”, trong khi số nhiều cho `1/2/...` theo category. Trong ICU MessageFormat, `=0` có thể là một **exact selector**, không nhất thiết giống category `zero`. Nếu product chọn override `=0`, kiểm branch priority và cả các số khác. Android XML plurals không có selector `=0` tương đương trực tiếp cho mọi locale; có thể điều kiện nghiệp vụ ngoài plural hoặc key riêng có review.

### 3.4. Số thập phân làm rule khó hơn

CLDR phân biệt biểu diễn dạng số và các operands như `n/i/v/f/t` (giá trị tuyệt đối, phần nguyên, số chữ số phần phân số, v.v.). `1`, `1.0`, `1.00` có thể được gán category khác nhau trong một số locale dù bằng nhau về giá trị toán học. Nếu sản phẩm đo `1.5 giờ` hoặc `0.75 kg`, cần formatter có thông tin representation/precision phù hợp; **không** ép số thập phân qua integer `getQuantityString(count.toInt())` rồi bảo đúng.

### 3.5. Zero của sản phẩm không luôn là plural zero

Một UI có thể muốn Empty state khi **chưa có ảnh** và câu đếm khi **có ảnh**. Đây có thể là **hai nhánh UX khác nhau** (ảnh pending=0 không cần banner), không nhất thiết chỉ là translation category. Đừng gọi `quantity="zero"` trên Android rồi giả nó luôn được chọn với 0; Android sẽ chọn theo rules locale, và với en-US 0 thường thuộc `other`.

### 3.6. Giá trị âm có ý nghĩa không?

Count ảnh pending phải **không âm**. Nếu backend trả `-1` vì unknown/error, không đưa vào plural formatter như count thật. Hệ thống nên dùng type `KnownCount(nonnegative Int)` hoặc trạng thái `UNKNOWN` riêng, hiển thị câu “Không thể kiểm tra số ảnh” đã dịch; không giả "-1 ảnh đang chờ".

### 3.7. Số lớn và fractional precision

`1000`, `1001`, `10000` có thể xuất hiện ở hệ thống nhiều hồ sơ; formatter phải chịu nhóm số/language choice. Với currency/measurements, làm tròn hiển thị có thể đổi plural choice so với raw value; sản phẩm cần policy chọn **số đã hiển thị** hay source exact quantity nhất quán, không render “1 ảnh” khi domain count 1.6.

### 3.8. Cần versioned CLDR khi nghiên cứu khác biệt

Android OS/runtime, Apple Foundation và backend ICU có thể dùng **các phiên bản dữ liệu locale khác nhau**. Nếu category ở một trường hợp ranh giới khác nhau, ghi **platform/OS/CLDR/runtime/version**, không vội sửa code bằng một if khó bảo trì. Khi API không hỗ trợ đúng form, tạo safe message contract/translation resolution riêng và test.

## 4. Câu hoàn chỉnh, context, key và hợp đồng tham số

### 4.1. Phản mẫu cắt câu

~~~kotlin
// WRONG: translators cannot reorder a complete grammatical sentence.
val ui = getString(R.string.you_have) +
    " " + count.toString() +
    " " + getString(R.string.pending_photos)
~~~

Thay vì ba keys không có ngữ cảnh, cung cấp một `pending_photos_count` có các forms và tham số. Dịch câu phải hỗ trợ **người dịch đảo vị trí số, danh từ, đại từ, giới từ**, nếu ngôn ngữ cần.

### 4.2. Hợp đồng một key có nhiều forms

~~~yaml
key: pending_photos_count
purpose: "Number of staged local photo originals awaiting backend ACK"
source_locale: en-US
source_reference: "Pending photos count in the offline safety banner"
plural_type: cardinal
parameters:
  photoCount:
    type: non_negative_integer
    required: true
    format: locale_number
  recordCode:
    type: opaque_display_identifier
    required: false
criticality: "P1_GENERAL_STATUS"
plural_categories: "from locale/runtime CLDR, not manual universal mapping"
context: "Photos are local and must remain until canonical ACK."
example_counts: [0, 1, 2, 3, 5, 11, 21, 100]
~~~

`P1_GENERAL_STATUS` minh họa cấp ưu tiên; câu `pending_originals_delete_warning` mang ý nghĩa destructive/safety riêng và được xem critical P0 trong case. Đừng dùng một key `pending_photos_count` để vừa nói pending vừa nói uploaded successful.

### 4.3. Typed params thay chuỗi tự do

Một API render nên nhận:

~~~text
MessageId = "sync.record_saved_at"
args = {
  recordCode: OpaqueDisplayId("SURV-034"),
  savedAt: Instant("2026-12-15T02:15:00Z")
}
locale = "ar-EG"
formattingLocale = "ar-EG"
timeZone = "Asia/Ho_Chi_Minh"
~~~

Renderer format `Instant` ra giờ địa phương theo policy và isolate recordCode LTR trong câu RTL. **Đừng** gửi raw email, signed URL, token, GPS hoặc nội dung biên bản cho third-party translation service để render.

### 4.4. Named vs positional parameters

| Cách | Lợi ích | Rủi ro |
| --- | --- | --- |
| Named `{recordCode}`/`{savedAt}` | Dễ review schema, không phụ thuộc vị trí | Cần runtime/exporter hỗ trợ đúng |
| Positional `%1$s`/`%2$s` | Android XML/formatter hỗ trợ reorder | Sai kiểu/index có thể crash |
| String interpolation `\(value)` | SwiftUI/Xcode extraction có thể nhận tham số | Phải xem generated catalog và plural variation |
| String concatenation | Nhanh | Không thể reorder/grammatical agreement |

**Mỗi định dạng có cú pháp riêng.** Một TMS có thể lưu named params rồi xuất sang Android positional, iOS catalog variation và backend ICU. Exporter phải **verify mapping**; đừng đặt raw `{count, plural,...}` vào một XML string rồi mong `getString()` tự hiểu.

### 4.5. Placeholder type không chỉ là `String`

Các typed kinds có thể là:

- `Count<Int>` dùng plural.
- `DateTime<Instant>` cần locale/timezone policy.
- `Money<Decimal,currencyISO>` do trusted price source.
- `Measurement<Decimal,unit>`.
- `OpaqueId` giữ bytes/hiển thị Bidi-safe.
- `UserDisplayName` có policy escaping/privacy.
- `StatusCode` dùng để chọn key, **không** phải raw translated string.

Điều kiện `required/optional` và contract version phải rõ. Optional param không được để bản dịch xuất hiện `"null"` hay `"undefined"`; dùng whole-message variant hoặc default đã duyệt.

### 4.6. Reordering là trách nhiệm translator và runtime

Một câu nguồn:

~~~text
"{recordCode} was saved at {savedAt}"
~~~

Một locale đích có thể muốn đưa `{savedAt}` lên trước `{recordCode}`. Nếu code ghép sẵn theo English word order, không có cách dịch tự nhiên. Placeholder names/positional indices là **định danh tham số**, không phải thứ tự cố định khi hiển thị.

### 4.7. Translator context tối thiểu

Với từng key cần mô tả:

1. Màn hình/luồng và hành động người dùng.
2. Trạng thái nguồn: local saved, pending, server ACK hay error.
3. Vai trò/số lượng/đơn vị của từng param.
4. Count có thể là 0, 1, 2, 11 hoặc rất lớn?
5. Record ID có ký tự Latin, Arabic, emoji hoặc user-entered?
6. Câu có destructive/security/legal meaning không?
7. Constraints visual/a11y và ảnh chụp màn hình **giả lập**.
8. Translation approval owner và source revision.

### 4.8. Không cho bản dịch quyết định quyền hoặc hành vi

Backend luôn giữ `status=PENDING_UPLOAD` và `serverAck=false` cho biên bản chưa sync. Dù một localized text nói nhầm “Đã gửi thành công”, **business state không được đổi**; đó là lỗi bản dịch phải fix, không phải trigger xóa ảnh. Client không parse string “Done”/“Đã xong” để quyết định cleanup. Permission/token/tenant checks hoàn toàn độc lập locale.

## 5. Android: định nghĩa resource plural và tham số positional

### 5.1. Đặt toàn bộ câu trong plurals.xml/strings.xml

Một ví dụ Android resource hợp lệ về cấu trúc:

~~~xml
<!-- res/values/plurals.xml: default English-style example -->
<resources>
    <plurals name="pending_photos_count">
        <item quantity="one">%1$d photo is pending</item>
        <item quantity="other">%1$d photos are pending</item>
    </plurals>
</resources>
~~~

Key `pending_photos_count` có một **tập câu**, không phải một từ “photo”. Dùng `getQuantityString()` để resolver chọn nhánh theo count/locale, sau đó truyền value để format phần `%1$d`. Hai việc này **là hai tham số khác nhau của API**.

### 5.2. Gọi API đúng: quantity và formatArg

~~~kotlin
import android.content.Context

fun pendingPhotosLabel(context: Context, pending: Int): String {
    require(pending >= 0) { "pending must be nonnegative" }
    return context.resources.getQuantityString(
        R.plurals.pending_photos_count,
        pending,  // selected plural category for current configuration
        pending   // formatted value inserted into %1$d
    )
}
~~~

Nếu gọi `getQuantityString(R.plurals.pending_photos_count, pending)` khi target string còn `%1$d`, bạn có thể nhận câu còn **placeholder** thay vì số được chèn. Đừng tự nối count vào kết quả, vì translator có thể đặt số ở giữa hoặc cuối câu.

### 5.3. Không dùng điều kiện `count==1` thay resolver

~~~kotlin
// WRONG outside a deliberately English-only message contract:
val label = if (count == 1) "1 photo" else "$count photos"

// CORRECT approach for configured supported locale resources:
val label = resources.getQuantityString(
    R.plurals.pending_photos_count, count, count
)
~~~

Ngay cả với count=0, Android **không bắt buộc** chọn `quantity="zero"`; selection dựa trên plural category locale. Nếu bạn muốn empty-state string riêng, đó là product decision: hãy định nghĩa key/branch riêng hoặc sử dụng công nghệ hỗ trợ exact selector theo policy.

### 5.4. Ví dụ resource theo tiếng Nga

~~~xml
<!-- res/values-ru/plurals.xml: pedagogical strings; native review required -->
<resources>
    <plurals name="pending_photos_count">
        <item quantity="one">Ожидает %1$d фотография</item>
        <item quantity="few">Ожидают %1$d фотографии</item>
        <item quantity="many">Ожидают %1$d фотографий</item>
        <item quantity="other">Ожидают %1$d фотографии</item>
    </plurals>
</resources>
~~~

Đây là **mẫu code/fallback structure, không là bản dịch production đã được duyệt**. Native linguist có thể thay cấu trúc câu tùy UI context; phạm vi lựa chọn branch cần xác minh trên version CLDR/Android. `other` vẫn nên có để tránh lỗi khi input không thuộc dạng số nguyên của ví dụ.

### 5.5. Ví dụ Arabic cần nhiều category

~~~xml
<!-- res/values-ar/plurals.xml: illustrative Arabic; native review required -->
<resources>
    <plurals name="pending_photos_count">
        <item quantity="zero">لا توجد صور معلقة</item>
        <item quantity="one">توجد صورة واحدة معلقة</item>
        <item quantity="two">توجد صورتان معلقتان</item>
        <item quantity="few">توجد %1$d صور معلقة</item>
        <item quantity="many">توجد %1$d صورة معلقة</item>
        <item quantity="other">توجد %1$d صورة معلقة</item>
    </plurals>
</resources>
~~~

Với category `zero/one/two`, câu có thể diễn đạt mà **không hiện chữ số**; chỉ truyền count vào formatter nếu branch chứa specifier thì Java formatting có thể bỏ qua đối số thừa, nhưng cần test từng nhánh. **Không ép mọi branch phải có `%1$d`**, vì người dịch có thể muốn một dạng tự nhiên hơn. Một câu `two` cần reviewer xác định chính xác grammatical agreement.

### 5.6. Plurals theo region/script

Resource qualifiers như `values-pt-rBR`, `values-pt-rPT`, `values-b+zh+Hant+TW` có thể chứa cùng key với các bản dịch khác nhau. Plural resolver theo locale và Android resource configuration; đừng tự parse `Locale.toString()` rồi quyết định nhánh bằng region substring. Ngoài số nhiều, câu hoàn chỉnh có thể khác đáng kể giữa hai vùng dù cùng category.

### 5.7. Placeholder positional cho đảo thứ tự câu

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <string name="record_saved_at">%1$s was saved at %2$s</string>
</resources>
~~~

~~~xml
<!-- A locale-specific resource can reverse the rendered order -->
<resources>
    <string name="record_saved_at">At %2$s, record %1$s was saved</string>
</resources>
~~~

Ứng dụng vẫn truyền **recordCode trước, savedAtDisplay sau**:

~~~kotlin
fun localizedSavedMessage(
    context: android.content.Context,
    recordCode: String,
    savedAtDisplay: String
): String = context.getString(
    R.string.record_saved_at, recordCode, savedAtDisplay
)
~~~

Hai XML trên **mô phỏng hai tệp locale khác nhau**, không đặt hai key cùng tên trong một resource file. Translator được phép đổi vị trí `%1$s` và `%2$s`, nhưng không đổi kiểu/specifier hoặc bỏ một đối số bắt buộc mà không có contract revision.

### 5.8. Lỗi placeholder phổ biến

| Lỗi | Hậu quả | Phòng ngừa |
| --- | --- | --- |
| `%1$s` đổi thành `%1$d` | Format mismatch hoặc crash | Typed placeholder validator |
| Mất `%2$s` | Không thấy giờ lưu | Compare required params |
| Dùng `%s` lặp không positional | Reordering không đáng tin | Require indices khi nhiều params |
| Thiếu formatArg ở `getQuantityString()` | UI lộ `%1$d` | Device/unit tests |
| Ghép số bên ngoài plural string | Ngữ pháp/thứ tự sai | One complete message |
| Dùng số âm như pending count | Nội dung vô nghĩa | Typed nonnegative validation |

## 6. Jetpack Compose, Android Views và định dạng số trong plural

### 6.1. Compose đọc Android plurals

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.pluralStringResource

@Composable
fun PendingPhotoSummary(photoCount: Int) {
    require(photoCount >= 0)
    Column {
        Text(
            pluralStringResource(
                R.plurals.pending_photos_count,
                photoCount,
                photoCount
            )
        )
    }
}
~~~

Đây là cách tham khảo cho Compose với Android resources và dependencies thích hợp. **Recomposition** có thể chạy nhiều lần; nó chỉ nên tính nội dung hiển thị, không phát một business event, gửi upload hay xóa ảnh mỗi khi locale thay.

### 6.2. Locale thay đổi có thể tái tạo Activity

Android user đổi ngôn ngữ app qua OS/AppCompat. Khi configuration change:

- Resources được resolve với configuration/context phù hợp.
- Hoạt động UI/ViewModel phải giữ state theo vòng đời.
- Form/drafts/ảnh gốc được lưu trong Room/file store bền.
- Business operation ID không đổi.
- Analytics không tạo activation/first_open mới chỉ vì labels đổi.
- Các cached string theo locale cũ được vô hiệu hóa.

Không gắn `pendingPhotoCount` vào một `Activity` field chưa persisted rồi giả đổi ngôn ngữ không thể mất dữ liệu.

### 6.3. Một count nên có một nguồn đáng tin

Nếu text “N ảnh đang chờ” nói về **original files chưa có canonical server ACK**, lấy count từ database/outbox state quản trị ảnh; không dùng số upload requests vừa gửi, số thumbnails trong gallery, hoặc count server chỉ biết những gì đã nhận. Thí dụ:

~~~text
local staged originals: 7
upload attempts: 3
backend canonical ACK: none
rendered pending original count: 7
rendered sync state: PENDING_UPLOAD
~~~

Một string đúng plural nhưng đếm **3** vì có ba upload attempts vẫn là **sai nghiệp vụ**.

### 6.4. Định dạng số nguyên trong nội dung

Người dùng có thể chọn numbering system dùng chữ số bản địa; Android `%d` và locale-aware formatters có quy tắc riêng theo SDK. Nếu số count đã format ngoài template, truyền **display string** có type và direction được hiểu; còn plural selection cần **quantity numeric gốc**. Đừng biến `"١١"` (Arabic-Indic digits) thành số qua ASCII-only parser rồi mặc định là 0.

### 6.5. Double, Decimal và các đếm không nguyên

`getQuantityString()` nhận `Int quantity`; nó phù hợp **đếm số ảnh nguyên**, không phải plural engine tổng quát cho `1.5 giờ` hay `0.75 kg`. Với fractional quantities, dùng message/formatter có plural support tương ứng, hoặc wording được review để tránh chia nhánh sai; không chuyển `1.5.toInt()==1` rồi hiển thị "1 hour".

### 6.6. ContentDescription cho screen readers

Nếu icon camera có `contentDescription`, lời đọc phải localize cùng meaning:

~~~kotlin
@Composable
fun PendingPhotoA11y(count: Int) {
    val description = pluralStringResource(
        R.plurals.pending_photos_count, count, count
    )
    androidx.compose.material3.Text(text = description)
}
~~~

Mẫu trên đặt `Text` để minh họa message render, **không phải widget camera hoàn chỉnh**. Trong app thật, đặt accessible label/semantics cho đúng control và test TalkBack; không đọc hai lần nếu visual text và icon cùng group.

### 6.7. Pseudolocale không phải tiếng Ả Rập thật

Android có pseudo locales `en-XA` và `ar-XB` trong môi trường test tùy build/device. Chúng phát hiện clipping/RTL assumptions, nhưng không kiểm đúng Arabic morphology hoặc category; phải QA `ar-EG` bằng copy được người bản ngữ duyệt, đồng thời test 0,1,2,3,11,100.

### 6.8. Resource keys và test identifiers

Không tìm UI button bằng label literal `"Save"` trong Espresso/Compose tests xuyên locale. Dùng stable test tag/accessibility identifier thích hợp cho selectors, còn **visible/announced text** phải được assert theo resource và behavior. Không dùng translated message làm database status hoặc event name vì update bản dịch sẽ thay logic.

## 7. iOS String Catalog: plural variation và localized interpolation

### 7.1. String Catalog khác một file JSON tùy ý

Xcode String Catalog `.xcstrings` là format/tooling để quản translations, substitutions, plural variations và source references. Xcode có thể extract localized literals từ Swift/SwiftUI tùy cách code/project được cấu hình. **Không tự tạo JSON catalog bằng schema phỏng đoán** và công bố là Xcode build được; dùng editor/exporter đúng toolchain, inspect output và QA iOS targets.

### 7.2. SwiftUI Text với tham số

~~~swift
import SwiftUI

struct PendingPhotosView: View {
    let pendingCount: Int

    var body: some View {
        Text("You have \(pendingCount) photos pending")
    }
}
~~~

Trong project cấu hình String Catalog phù hợp, Xcode có thể nhận localized interpolation và người dịch cấu hình plural variation theo locale. **Mẫu code chỉ cho thấy nguồn extraction**, không chứng minh iOS sẽ tự sinh đủ dạng Arabic/Russian, hoặc chọn câu đúng nếu catalog chưa có variation. Phải inspect các substitutions trong String Catalog thực và test runtime/VoiceOver.

### 7.3. Không tự ghép hai Text fragments để dịch một câu

~~~swift
// Anti-pattern: sentence grammar is split into fragments.
let label = String(localized: "you_have_prefix") +
    " " + String(pendingCount) +
    " " + String(localized: "photos_pending_suffix")

// Prefer one whole-message localized resource/interpolation.
let message = String(
    localized: "You have \(pendingCount) photos pending"
)
~~~

Cú pháp có thể thay theo Swift/Xcode target/deployment và catalog generation; kiểm đúng build. Mục tiêu không phải một API nhất định, mà là **toàn câu + typed param + locale-aware variation**, không cắt cấu trúc theo tiếng Anh.

### 7.4. Cấu hình variation cho singular/plural

Trong String Catalog:

1. Xác định key/source string có interpolation tham số count.
2. Thêm plural variation khi locale/ngữ pháp yêu cầu.
3. Translator có thể diễn đạt khác trật tự, thậm chí không hiện số ở branch one/two.
4. Kiểm named substitutions/format specifiers và translator comments.
5. Build target và test theo system/per-app language.
6. Thử count 0,1,2,3,5,11,21,100 và decimal nếu message hỗ trợ.

**Không** giả thao tác trong UI của Xcode giống nhau ở mọi version; quan trọng là Xcode tạo đúng variant rules và message được preview/render trên device.

### 7.5. Foundation LocalizedStringResource

Một key cố định có thể được khai báo với ngữ cảnh:

~~~swift
import Foundation

let localSaved = LocalizedStringResource(
    "inspection.local_saved",
    defaultValue: "Saved on this device",
    comment: "Shown after a durable local save, before server ACK."
)

let visibleCopy = String(localized: localSaved)
~~~

Ví dụ trên chỉ minh họa key/source/comment, không phải plural; key có **tham số động** cần API/template/variations tương ứng. Kiểm Swift/Foundation availability cho project deployment target và không dùng dynamic raw backend `message_key` như thể compile-time extractor luôn phát hiện.

### 7.6. Locale override trong SwiftUI có phạm vi

~~~swift
import SwiftUI

struct LocalizedPreview: View {
    let pendingCount: Int
    var body: some View {
        Text("You have \(pendingCount) photos pending")
            .environment(\.locale, Locale(identifier: "ar_EG"))
    }
}
~~~

Đây là một **subtree preview/override**: không tự bảo đảm `NSLocalizedString` ở mọi UIKit view, system permission alerts hoặc backend text đồng bộ theo environment. App language configuration phải thống nhất với bundle resources và lifecycle; không sửa business count/state khi đổi locale.

### 7.7. Không chỉ dựa vào simulator preview

Test trên iOS build release-like:

- Locale en-US, ru-RU, pl-PL, ar-EG, fr-FR, vi-VN, ja-JP.
- Font Dynamic Type và VoiceOver.
- Offline original count trước/sau background→foreground.
- App scene recreation và multi-window nếu supported.
- iOS String Catalog build output/target membership.
- Old-client compatibility nếu backend gửi localized template/code.

Nếu iOS phiên bản cũ không hỗ trợ một API String Catalog mới, chọn API/format phù hợp deployment target, **không silently suppress plural forms**.

### 7.8. Đừng sửa thông điệp hệ thống bằng String Catalog của app

Info.plist permission descriptions, push notifications do server dựng, App Store metadata và OS-generated prompts có **nguồn localizations khác nhau**. Việc sửa `pending_photos_count` trong main app catalog không thay chuỗi "Allow Photos Access" do iOS điều khiển; cũng không sửa bản push đã gửi và cache.

## 8. iOS legacy .stringsdict và tương thích plural

### 8.1. Tại sao vẫn cần biết .stringsdict?

Một dự án iOS lâu năm hoặc SDK target cũ có thể dùng `.stringsdict` (property list) với **NSStringLocalizedFormatKey**, **NSStringPluralRuleType** và **NSStringFormatValueTypeKey**. String Catalog hiện đại có tooling khác, nhưng người bảo trì cần đọc được resource legacy để migrate mà không phá plural/placeholder semantics.

### 8.2. Cấu trúc .stringsdict minh họa

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>pending_photos_count</key>
  <dict>
    <key>NSStringLocalizedFormatKey</key>
    <string>%#@photos@</string>
    <key>photos</key>
    <dict>
      <key>NSStringFormatSpecTypeKey</key>
      <string>NSStringPluralRuleType</string>
      <key>NSStringFormatValueTypeKey</key>
      <string>d</string>
      <key>one</key>
      <string>%d photo pending</string>
      <key>other</key>
      <string>%d photos pending</string>
    </dict>
  </dict>
</dict>
</plist>
~~~

Đây là một **English-style example** để hiểu structure; từng locale có thể cần additional variations, tiếng Ả Rập không chỉ one/other. File phải nằm trong bundle/localization đúng, chạy qua plutil/Xcode validation và thử runtime. **Không** thêm hai cùng-named entries giữa `.strings`/`.stringsdict` một cách mù quáng.

### 8.3. Runtime với format đã được localize

~~~swift
import Foundation

func pendingPhotosLegacy(count: Int) -> String {
    precondition(count >= 0)
    let format = NSLocalizedString(
        "pending_photos_count",
        comment: "Count of local original photos awaiting sync"
    )
    return String.localizedStringWithFormat(format, count)
}
~~~

Với `.stringsdict` được cấu hình/packaged phù hợp, Foundation dùng plural rule khi format. Nếu file bị thiếu/mismatch, có thể chỉ hiển thị key hoặc sai forms. **Không khẳng định snippet đã chạy**, test trên project thật với `en-US/ar-EG/ru-RU` và các giá trị biên.

### 8.4. Làm gì nếu count không phải Int?

`NSStringFormatValueTypeKey=d` phù hợp integer dạng khai báo. Nếu yêu cầu fractional values, phải thiết kế format spec đúng supported Foundation rules và domain semantics, **không** ép `Double(1.5)` thành `Int(1)` rồi đếm sai. Một số màn có thể dùng `MeasurementFormatter` hoặc number formatting riêng thay raw plural count.

### 8.5. Type mismatch giữa Swift và format spec

Khi translator thay `%d` thành `%@` hoặc thay plural format spec, code truyền `Int` có thể render không dự kiến. Trên CI, parse compiled catalogs/stringsdict và so parameter schema; test runtime trên target architecture. Không lược bỏ mismatch warning như “lỗi dịch thuật nhỏ” nếu có thể crash/hỏng action.

### 8.6. Migrate .stringsdict → .xcstrings

Quy trình:

1. Liệt kê keys và plural categories hiện có.
2. Bảo tồn source context và typed parameters.
3. Import/migrate bằng Xcode tool hỗ trợ thay vì tự đoán JSON.
4. Kiểm compiled bundle không có nguồn key trùng xung đột.
5. Lấy snapshots same locale/count trên build cũ và mới.
6. Kiểm code path Foundation/SwiftUI/legacy UIKit.
7. Cập nhật TMS mappings và translation approvals nếu form/meaning đổi.
8. Chỉ bỏ legacy resources khi backward/deployment compatibility đã kiểm.

### 8.7. Interpolation không phải data encryption

Một user-generated name/record title được chèn vào localized sentence vẫn có thể là PII hoặc dữ liệu khách. Không đưa bản dịch/args đầy đủ vào crash logs, analytics hay remote TMS chỉ vì lỗi format. IDs và error codes nên được redacted/allowlisted, đặc biệt ở preview screenshot.

### 8.8. So sánh Android và iOS

| Chủ đề | Android | iOS |
| --- | --- | --- |
| Static plural resource | `<plurals>` | String Catalog variation hoặc `.stringsdict` |
| Chọn plural | `getQuantityString(id,quantity,formatArgs)` | Catalog/Foundation localized format theo configured rules |
| Reorder params | `%1$s`/`%2$d` | Catalog substitutions/positional formatting khi supported |
| Locale resources | `values-xx`/qualifiers | Bundle localizations/catalog |
| UI declaration | Compose `pluralStringResource`/View | SwiftUI `Text`/Foundation/UIKit |
| Test | Android locale/config/device | Xcode locale/device + VoiceOver |
| Common hazard | Quên formatArg, wrong resource match | Catalog/stringsdict mismatch, missing variation |

**Cùng business message ID không đồng nghĩa dùng chung cú pháp.** Shared TMS phải xuất và kiểm từng target renderer.

## 9. ICU MessageFormat: plural, exact, select và nested choices

### 9.1. ICU MessageFormat là một ngữ pháp riêng

ICU MessageFormat (trong các runtime/thư viện có hỗ trợ) có thể mô tả một thông điệp có tham số và lựa chọn nhánh theo plural/select. Nó **không** đồng nhất Android XML `<plurals>`, Java `java.text.MessageFormat`, Xcode String Catalog JSON hoặc syntax `String.format()`. Các bản ICU MessageFormat/MessageFormat 2 đang phát triển, nên cần biết **dialect/runtime/version** và kiểm đúng parser đang dùng.

Ví dụ ICU MessageFormat dạng truyền thống:

~~~text
{photoCount, plural,
  =0 {No photos are waiting to upload}
  one {# photo is waiting to upload}
  other {# photos are waiting to upload}
}
~~~

Đây là **template nguồn en-US**, không phải Arabic/Russian translator-approved resource. Trong ICU, nhánh exact `=0` có thể được xét trước category plural. Dấu `#` trong plural branch được render thành giá trị count theo ngữ cảnh/locale; không hiểu `#` là ký tự literal nếu parser đang chạy trong plural context.

### 9.2. Exact `=0` khác CLDR `zero`

- `=0`: nhánh riêng khi **giá trị đúng bằng 0** theo rules của message format.
- `zero`: category plural của locale, có thể có ở Arabic.
- `other`: nhánh cần có làm fallback khi không có branch cụ thể.

Không chuyển mọi `=0` thành `zero` khi xuất sang Android resource. Ví dụ `en-US` count 0 thuộc `other` theo cardinal, nhưng product có thể muốn câu Empty state riêng. Exporter cần giữ **ý nghĩa** của exact-match branch bằng một lựa chọn business riêng khi native target không có syntax trực tiếp tương đương.

### 9.3. ICU select cho variant không phải number

~~~text
{audience, select,
  auditor {Review the pending survey}
  supervisor {Check the team's pending survey}
  other {Review the pending item}
}
~~~

`audience` là **enum được domain server/client xác thực**, không phải đoán giới tính/tên người/vị trí. Nếu chọn variant theo entitlement hoặc role, **authorization** phải được kiểm trước khi trả nội dung; translation select chỉ quyết định wording, không cấp quyền.

### 9.4. Lồng select và plural khi câu thực sự cần

~~~text
{taskType, select,
  inspection {
    {photoCount, plural,
      =0 {No inspection photos are pending}
      one {# inspection photo is pending}
      other {# inspection photos are pending}
    }
  }
  audit {
    {photoCount, plural,
      =0 {No audit photos are pending}
      one {# audit photo is pending}
      other {# audit photos are pending}
    }
  }
  other {
    {photoCount, plural,
      =0 {No photos are pending}
      one {# photo is pending}
      other {# photos are pending}
    }
  }
}
~~~

Nested pattern biểu diễn toàn bộ câu theo context. Nhưng tăng độ phức tạp làm translator dễ bỏ nhánh, sai dấu ngoặc/escaping và khó QA. Chỉ dùng nếu domain thật sự cần; đôi khi **tách message IDs theo task type** là dễ quản hơn. Exporter/CI phải parse **AST** đúng ICU dialect và kiểm tất cả required branches.

### 9.5. Plural offset là một bẫy

ICU có thể hỗ trợ `offset:1` trong plural. Khi dùng, `#` trong plural branch đại diện **giá trị sau trừ offset**, không phải count thô; nhánh exact `=1` có semantics theo giá trị gốc trong MessageFormat truyền thống. Ví dụ:

~~~text
{memberCount, plural, offset:1
  =1 {You are the only participant}
  one {You and # other participant}
  other {You and # other participants}
}
~~~

Nếu `memberCount=3`, `#` thường render **2**; nhưng từ “other participant(s)” vẫn phải theo CLDR category đúng của số sau offset và ICU version. Không đặt `offset` tùy tiện cho số lượng ảnh pending — không có “một ảnh là chính bạn” ở domain đó. Test 0,1,2,3/11 tại offset boundaries khi dùng.

### 9.6. Escape trong MessageFormat không như XML

Các ký tự `{}`, dấu nháy đơn, `#` và cú pháp ICU có escaping/quoting rules riêng. Ở Android XML lại có XML escaping; ở iOS String Catalog có catalog parser riêng; nếu template nằm trong JSON cũng cần JSON escaping. Một text literal chứa `{` hoặc `'` không nên được xử lý bằng cách thay toàn bộ ký tự bằng regex. Dùng **parser/serializer** theo format và unit tests.

### 9.7. Nguồn nội dung ngoài đáng tin đến đâu?

Một server gửi template:

~~~json
{
  "message_key": "sync.pending_photos_count",
  "message_format": "icu-messageformat-1",
  "template_version": 4,
  "locale": "en-US",
  "template": "{photoCount, plural, one {# photo pending} other {# photos pending}}",
  "parameter_schema": { "photoCount": "nonnegative_integer" }
}
~~~

**Không** tải một expression từ user input rồi cho interpreter thực thi bất kỳ code nào. ICU MessageFormat là định dạng văn bản, nhưng vẫn cần validation length/depth/branch count và authorized catalog sources để tránh CPU/memory abuse hoặc injection vào rich content. Đừng nhận `message_format` client-side tự khai là proof-of-trusted template.

### 9.8. Khi chọn renderer đa nền tảng

Nếu shared Kotlin Multiplatform/Flutter/React Native/JS muốn dùng một ICU renderer chung, cần xác minh **khả năng và CLDR/version** của library cho Android/iOS, số thập phân, ordinal, formatters và bidi. Dùng một TMS source có thể giảm khác biệt nhưng không miễn **native UI/a11y/system permission** QA. Giữ message contract ổn định qua versions và có fallback nếu native bundle/renderer không hỗ trợ nested syntax.

## 10. Thứ tự câu, giới từ, cách và ngữ pháp theo locale

### 10.1. Cùng tham số, thứ tự khác nhau

Source:

~~~text
"Record {recordCode} was saved at {savedAt}"
~~~

Một locale khác có thể ưu tiên:

~~~text
"At {savedAt}, record {recordCode} was saved"
~~~

Đặt câu trong một message template với named/positional params để translator **đảo câu mà không sửa business logic**. Nếu code tự nối `prefix + code + suffix + time`, bạn buộc mọi language theo thứ tự cứng của source.

### 10.2. Cách (case) của danh từ có thể đổi theo số

Tiếng Nga/Ba Lan có biến cách danh từ trong một số lượng cụ thể; plural category là **hướng dẫn lựa chọn form**, không có nghĩa chỉ thay đuôi "-s". Một UI như “3 ảnh” cần câu đích được native reviewer viết hoàn chỉnh để các từ xung quanh count đúng grammar. Đừng dùng Google-translated singular noun rồi thêm số vào trước cho mọi locale.

### 10.3. Giới tính (grammatical gender) không đồng nghĩa giới tính cá nhân

Một số language buộc tính từ/động từ hòa hợp **giống ngữ pháp của danh từ**; danh từ “biên bản” có giống của từ trong locale, không cần xác định giới tính user. Khi content bắt buộc nhắc đến người, ưu tiên phrasing trung tính nếu khả thi và tuân policy; **không** suy gender từ tên, ảnh, email hay vị trí để quyết định message. Nếu user tự cung cấp lựa chọn xưng hô hợp lệ, cần quyền/retention rõ và luôn có `other`/neutral fallback.

### 10.4. Formality, hierarchy và vùng

Ngữ pháp lịch sự có thể khác theo tuổi/quan hệ/region; team nên có **style guide**, không để translator suy cấu trúc từ `locale_tag` hay account role mà không có quy định. Nếu app hỗ trợ formal/informal variant, key theo `message_key + locale + style_variant`, không tạo BCP 47 tag giả `vi-VN-manager-formal`.

### 10.5. Câu mệnh lệnh có hệ quả dữ liệu

`delete_unsynced_originals_confirmation` phải mô tả **hậu quả thật**; không dịch “Delete local copy” thành “Close screen”. Nếu người dùng có 7 ảnh chưa ACK, string “7 ảnh đã gửi” là nguy hiểm. Một critical action cần:

- Stable business state/counter nguồn.
- Whole-message translation có review.
- Plural/noun agreement đúng.
- Explicit destructive/irreversible meaning.
- Accessible label và confirmation semantics nhất quán.
- Release gate riêng nếu locale còn thiếu.

### 10.6. Một key không nên gánh nhiều ngữ cảnh

`count_items` cho ảnh pending, file deleted, messages unread và tasks completed nghe tiện nhưng dễ sai nghĩa. Tạo `pending_original_photos_count`, `completed_inspection_count`, `unread_notification_count` vì **danh từ/động từ/trạng thái** khác; dictionary reuse có thể ở glossary, không là reuse message key bất chấp context.

### 10.7. Label ngắn, full sentence dài, accessible sentence

Một chip hiển thị `"7 pending"` có thể cần câu đầy đủ `"7 original photos are waiting to upload"` cho TalkBack/VoiceOver. Dùng message keys riêng theo UI context và a11y, không bắt người dịch nén câu cảnh báo dài xuống một từ gây sai nghĩa. Nếu không đủ chỗ, sửa layout thay vì xóa ý data safety.

### 10.8. Biến thể theo sản phẩm phải có tính nhất quán

Khi một feature flag đổi workflow và từ `pending upload` chuyển sang `awaiting review`, không chỉ thay một chữ trong source string và giữ `definition_version` cũ. Cần tạo/review message key/semantic version phù hợp; backend và client phải đồng thuận business state. A/B test copy không được đổi nghĩa "success" ở một nhóm để làm metric tốt hơn.

## 11. Văn bản RTL/LTR, isolate tham số và xử lý Unicode

### 11.1. Tại sao đúng chữ vẫn có thể sai thứ tự?

Một câu Arabic (RTL) có chèn mã Latin `SURV-034` và ngày `2026-12-15`. Unicode Bidirectional Algorithm sẽ quyết định thứ tự hiển thị theo directional classes; dấu gạch ngang, dấu hai chấm, ngoặc và số có thể trông không theo thứ tự mà user mong muốn nếu không cô lập chuỗi LTR.

### 11.2. Tách hướng câu và hướng mã

- **Whole sentence:** hướng RTL theo locale Arabic và cấu trúc UI.
- **Record code:** nên được giữ readable LTR theo ID syntax nếu là mã Latin.
- **Phone/email/URL:** dùng components xử lý phù hợp, không tự mirror kí tự.
- **Numeric quantities:** format theo numbering system và plural grammar đã chọn.
- **Icon arrows:** chỉ mirror khi mang ý nghĩa điều hướng, không mirror barcode/QR/logo.

### 11.3. Android BidiFormatter cho phần ID

Một đoạn Kotlin minh họa:

~~~kotlin
import android.text.BidiFormatter
import android.content.Context

fun directionSafeRecordCode(context: Context, code: String): String {
    // Use current resolved UI direction/configuration in the real app.
    val isRtl = context.resources.configuration.layoutDirection ==
        android.view.View.LAYOUT_DIRECTION_RTL
    return BidiFormatter.getInstance(isRtl).unicodeWrap(code).toString()
}
~~~

**Cảnh báo:** hướng UI và hướng nội tại của `code` không phải lúc nào đoán được. Với Opaque IDs từ nguồn tin cậy chỉ có ASCII, policy có thể định rõ LTR; với user-entered Unicode cần text-direction handling phù hợp. Không chèn Unicode control characters tùy tiện vào dữ liệu lưu/authorization; isolate chỉ ở **render layer**, giữ ID gốc cho backend.

### 11.4. SwiftUI/Foundation và Bidi

SwiftUI/UIKit hỗ trợ layoutDirection, alignment và attributed text, nhưng cách chèn Unicode LTR spans cần được kiểm bằng APIs/renderers phù hợp iOS target. Một cách chỉ dùng string interpolation mà không kiểm bidi có thể đảo dấu gạch/ngoặc. Không có một universal “thêm dấu LRM vào mọi ID” vì điều đó có thể lộ control characters trong copy/paste hoặc phá URL; lựa chọn isolation phải được test với VoiceOver và clipboard.

### 11.5. Bidi có thể bị lạm dụng để che nội dung

Unicode bidi overrides hoặc zero-width characters trong user-generated names có thể thay thứ tự display và che extension/file name. Với nội dung không tin cậy:

- Normalize/validate theo business policy, không sửa raw user content trái nghĩa.
- Sanitize/escape cho HTML/Markdown.
- Hiển thị explicit code/error ID trong vùng cô lập khi cần.
- Không ghép raw user input vào notification hoặc safety message mà thiếu review.
- Không log thông điệp chứa sensitive params vào remote analytics.

### 11.6. Text expansion, fonts và line breaking

Một câu Arabic hoặc Russian có thể dài hơn source English, và còn có diacritics/shaping. Test:

- Android fontScale lớn, landscape, multi-window.
- iOS Dynamic Type, iPad split view.
- Chinese glyph/Arabic shaping, Vietnamese diacritics.
- Plural 0/1 vs 100000, con số dài.
- Một bản dịch có tham số recordCode dài và URL.
- Các trạng thái lỗi offline ở màn nhỏ.

Đừng cắt `pending_originals_delete_warning` còn “Bạn có …” rồi ẩn phần cảnh báo xóa ảnh.

### 11.7. Accessibility là một câu mới có nghĩa

TalkBack/VoiceOver cần đọc **đúng câu, đúng đơn vị, đúng mã**. Một text màn hình `"7 ảnh"` có thể dùng a11y label `"Bảy ảnh gốc đang chờ đồng bộ; không xóa ứng dụng"` nếu product policy phù hợp. Đừng đọc số ảnh thành số upload attempts và không để VoiceOver đọc mã `SURV-034` lộn thứ tự đến mức người dùng không xác nhận được.

### 11.8. Dùng language/script đúng, không suy chủng tộc

Tag `ar-EG` thể hiện ngôn ngữ/cấu hình copy, không là bằng chứng ethnicity, quốc tịch hoặc vị trí. Không định tuyến account/tenant/currency/legal policy dựa duy nhất vào locale; language preference là personal context được xử lý tối thiểu và có mục đích.

## 12. Định dạng số, ngày, tiền và đơn vị bên trong câu

### 12.1. Plural count, displayed number và stored value khác nhau

Thông điệp có thể dùng:

~~~text
domain count: integer 1240
plural resolver input: numeric 1240
displayed count: formatted number according to locale
stored count: typed integer, not localized text
~~~

Không chuyển count thành `"1.240"` rồi parse bằng dấu chấm mặc định. API/backend phải dùng integer/decimal typed; locale chỉ quyết định **hiển thị**, không quyết định giá trị.

### 12.2. NumberFormatter/NumberFormat

Android/JVM:

~~~kotlin
import java.text.NumberFormat
import java.util.Locale

fun formattedCount(count: Int, localeTag: String): String {
    require(count >= 0)
    return NumberFormat.getIntegerInstance(
        Locale.forLanguageTag(localeTag)
    ).format(count)
}
~~~

iOS/Foundation:

~~~swift
import Foundation

func formattedCount(_ count: Int, localeTag: String) -> String {
    precondition(count >= 0)
    let formatter = NumberFormatter()
    formatter.locale = Locale(identifier: localeTag)
    formatter.numberStyle = .decimal
    return formatter.string(from: NSNumber(value: count)) ?? "—"
}
~~~

Nếu dùng một formatted display string trong message template, vẫn truyền **raw numeric count** cho plural selection ở lớp hỗ trợ. Không parse formatted string để lấy category; formatter/CLDR version có thể dùng digits khác ASCII và dấu nhóm khác.

### 12.3. Date/time là Instant + timezone, không phải chuỗi

`syncedAt` nên là server-confirmed timestamp từ trusted source khi event `ACKED`, không phải chuỗi `"15/12/2026 09:15"` đã format trước. Chọn timezone theo business (ví dụ `Asia/Ho_Chi_Minh`) hoặc user settings policy, format bằng locale-aware API. Một instant:

~~~text
2026-12-15T02:15:00Z (UTC)
2026-12-15 09:15 at Asia/Ho_Chi_Minh (+07:00)
~~~

Hai chuỗi chỉ khác representation. Locale change **không làm server ACK xuất hiện hay thay instant**.

### 12.4. Android java.time

~~~kotlin
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

fun displayAckTime(instant: Instant, localeTag: String): String =
    DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM)
        .withLocale(Locale.forLanguageTag(localeTag))
        .withZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .format(instant)
~~~

Kiểm API level/desugaring khi dùng java.time trên Android, và chốt source timezone/business policy. Không dùng `Locale` thay authorization/jurisdiction hoặc tự suy timezone thiết bị luôn đúng với địa điểm công việc.

### 12.5. iOS DateFormatter

~~~swift
import Foundation

func displayAckTime(_ instant: Date, localeTag: String) -> String {
    let formatter = DateFormatter()
    formatter.locale = Locale(identifier: localeTag)
    formatter.timeZone = TimeZone(identifier: "Asia/Ho_Chi_Minh")
    formatter.dateStyle = .medium
    formatter.timeStyle = .short
    return formatter.string(from: instant)
}
~~~

Trong project thật, validate timezone ID và formatter caching/thread-safety phù hợp. Nếu user dùng alternate calendar, cân nhắc `Calendar` policy chứ không giả mọi OS locale mặc định Gregorian. Rendering thông báo phải được QA với 12/24-hour preferences.

### 12.6. Money là Decimal + currency code

~~~text
amount: Decimal("1250.50")
currency: "EUR"
formatting_locale: "fr-FR"
server pricing source: trusted purchase/transaction system
~~~

Không đổi `EUR → VND` chỉ vì người dùng chọn `vi-VN`. Payment/subscription price cần lấy dữ liệu đúng từ StoreKit/Google Play Billing hoặc backend được ủy quyền theo luồng; bản dịch title/terms có chính sách riêng. Đừng dùng `Double` để tính tiền có yêu cầu decimal precision, và không gửi localized money string cho API để tính số tiền.

### 12.7. Units và fractions

“1,5 giờ”, “2 km”, “0,75 kg” có thể cần `MeasurementFormatter` (Foundation) hoặc ICU/locale-aware formatter thích hợp. Plural selection có thể khác theo fractional representation. Giữ domain values typed (meters, seconds, kilograms), dùng unit conversion policy hợp lý và test rounding; không giả mọi localizations chỉ cần đổi dấu thập phân.

### 12.8. Number in ID không là count

Mã `SURV-034` chứa số **034** nhưng không được đưa vào plural resolver hay number formatter để thành "34". Mã đơn hàng, mã voucher, serial, file name và operation ID là **opaque strings**; giữ nguyên bytes/leading zeros, isolate direction khi render và không dùng làm căn cứ chọn currency/timezone/user rights.

## 13. Backend và ứng dụng phải thống nhất message contract

### 13.1. Hai lựa chọn kiến trúc

**Phương án A — backend gửi semantic code và typed args, mobile render:** phù hợp khi thông báo liên quan UI/luồng offline cần hiển thị ngay:

~~~json
{
  "status_code": "UPLOAD_RETRYABLE",
  "message_key": "sync.retry_with_pending_count",
  "message_schema_version": 2,
  "params": {
    "photoCount": 7,
    "retryAfterSeconds": 30
  },
  "business_operation_id": "OP-SURV-034-1"
}
~~~

**Phương án B — backend render localized text** cho một campaign/banner hoặc thông báo gửi qua server:

~~~json
{
  "message_key": "sync.retry_with_pending_count",
  "resolved_locale": "ru-RU",
  "catalog_version": "server-copy-31",
  "message_text": "Example translated text, not approved",
  "expires_at_utc": "2027-01-01T00:00:00Z"
}
~~~

Hai phương án có tradeoff: A giữ offline/SDK-local resource nhưng đòi version compatibility; B đổi copy nhanh hơn nhưng cần network/cache/locale/approval/HTML safety. **Không dùng B để thay dữ liệu gốc** hoặc quyết định backend đã ACK dựa vào câu tiếng địa phương.

### 13.2. Chỉ mã lỗi được dùng cho logic

`UPLOAD_RETRYABLE`, `PENDING_UPLOAD`, `ACKED`, `AUTH_REQUIRED` là enums có ý nghĩa kỹ thuật. Không tìm text “Retry” hoặc “Thử lại” trong payload để quyết định gọi lại API. Translation can change without changing domain state or security decisions. Một user đổi `ru-RU` sang `ar-EG` không được reset retry counter hoặc operation ID.

### 13.3. Backend API nhận locale như preference, không là permission

~~~text
Accept-Language: ar-EG, ar;q=0.9, en;q=0.5
X-App-Catalog-Version: surveytrail-mobile-i18n-52
~~~

Server có thể trả localized resource theo request trong scope được phép. Parse language header với giới hạn độ dài/giá trị, không log raw header nếu chứa dữ liệu nhạy cảm hay bất thường. `Accept-Language` **không** chứng minh user ở Ai Cập hoặc được quyền xem tài liệu team khác; backend vẫn xác thực token/tenant/record owner.

### 13.4. Contract version và triển khai dần

Ví dụ:

~~~text
mobile 3.3.x supports schema 1:
  message_key=sync.pending_count, params={count:Int}

mobile 3.4.x supports schema 2:
  message_key=sync.retry_with_pending_count
  params={photoCount:Int, retryAfterSeconds:Int}

backend must support old/new during rollout and offline lag.
~~~

App 3.3.x không tự hiểu `retryAfterSeconds` và nested ICU select chỉ vì backend cập nhật template. Dùng **expand → observe → contract**: giữ schema cũ trong support window, thêm schema mới, quan sát clients còn dùng rồi loại dần theo policy; không buộc mọi user đang offline cập nhật tức thì.

### 13.5. Đừng đặt format code vào translator string

Nếu backend có thể render ICU trực tiếp, hạn chế quyền chỉnh **template syntax** theo TMS workflow. Không cho translator sửa name/type của `photoCount` hoặc lồng các placeholder tùy ý vượt độ sâu/độ dài. Thay lời văn có thể bình thường; sửa branch structure cần validation review và version bump nếu meaning thay.

### 13.6. Offline cache phải khóa theo locale và phiên bản

~~~text
cache key:
  catalog_id
  catalog_version
  resolved_locale
  message_key
  content_variant
  schema_compatibility
~~~

Nếu thiếu `resolved_locale`, người dùng vừa chuyển ru-RU→ar-EG có thể nhận bản Nga cũ. Nếu cache không phân biệt tenant/audience authorization, nó còn gây **rò dữ liệu**; các responses user-specific không được public-cache chỉ vì cùng locale. Áp ETag/Cache-Control/Vary theo thiết kế HTTP/CDN và security policy đã duyệt.

### 13.7. Khi backend không có message key

Có thể chọn:

- Noncritical: fallback **đã duyệt** trong packaged app theo message code có nghĩa.
- Critical: chặn destructive operation hoặc hiển thị approved safety wording, không giả đã sync.
- Error: render safe generic message đi kèm stable support code, không lộ raw JSON/key.
- Telemetry: ghi **missing_key + locale + catalog_version** ở mức dữ liệu tối thiểu được phép, không log raw record/PII.

Không fallback `pending_originals_delete_warning` thành câu `"Something went wrong"` nếu người dùng đang quyết định xóa dữ liệu chưa ACK.

### 13.8. Notification là kênh rendering khác

Server push có thể dùng locale preference đã lưu; app local notification dùng packaged resources/current config; OS-generated notification có cơ chế riêng. Một thông điệp đã queued bằng `ru-RU` có thể vẫn tới sau khi user đổi sang `ar-EG` lúc offline. Cần công bố behavior, không giả backend làm thay đổi bản đã gửi. Không đính kèm raw user data hoặc 7 original photo names vào lock-screen notification để tạo câu tự nhiên.

## 14. Kiểm tra cú pháp, TMS và review ngôn ngữ theo từng key

### 14.1. Từ điển key có trạng thái duyệt

Mỗi key/locale/variant nên có:

~~~yaml
message_key: "pending_photos_count"
source_locale: "en-US"
source_revision: 8
target_locale: "ru-RU"
target_revision: 4
translation_state: "linguistic_review_required"
message_kind: "plural_cardinal"
parameter_schema:
  photoCount: "Int >= 0"
required_categories: "derived_by_runtime_locale"
screen: "offline/outbox"
business_state: "PENDING_UPLOAD"
approval_owners: ["linguistic", "mobile", "data-integrity"]
~~~

Đây là **governance schema minh họa**, không phải cú pháp XML/String Catalog. Required branch categories tùy runtime/locale, không lấy danh sách toàn cầu rồi buộc mọi locale dịch đủ six categories nếu ngôn ngữ không có.

### 14.2. Translation state machine

~~~mermaid
flowchart TD
    SOURCE["Source message/params approved"] --> EX["Extract into TMS"]
    EX --> DRAFT["Draft translations + contextual screenshots"]
    DRAFT --> SYNTAX["Placeholder/plural/parser lint"]
    SYNTAX --> LING["Native linguistic review"]
    LING --> DOMAIN["Business/data safety review"]
    DOMAIN --> APPROVED{"Approved all mandatory variants?"}
    APPROVED -->|No| DRAFT
    APPROVED -->|Yes| EXPORT["Export Android, iOS, backend catalogs"]
    EXPORT --> DEVICE["Build + locale/device/a11y QA"]
    DEVICE --> SHIP["Release gate decision"]
~~~

Source text đổi từ “waiting to upload” thành “uploaded” là **semantic change**, làm target translations liên quan **stale**; không giữ approved vì key tên không đổi. Với critical P0 phải được domain owner xét duyệt.

### 14.3. Placeholder equality không phải text equality

Một CI có thể kiểm:

~~~text
source:
  "Record {recordCode} saved at {savedAt}"
expected params:
  recordCode: OpaqueId
  savedAt: LocalizedDateTime

translation valid:
  "At {savedAt}, record {recordCode} was saved"

translation INVALID:
  "Record {recordId} saved"
reason:
  undeclared recordId; missing savedAt; recordCode removed
~~~

CI nên so **schema và parsed placeholders** thay vì so raw text/order. Đổi thứ tự là tính năng cần hỗ trợ; thay tên/kiểu không được lặng lẽ chấp nhận.

### 14.4. AST validation cho ICU nested messages

Với ICU templates:

1. Parse bằng đúng dialect/version.
2. So toàn bộ argument names/types ở mọi branch.
3. Kiểm `other` branch và exact branch policies.
4. Giới hạn số nhánh/nesting depth và template length.
5. Kiểm escaped literals/braces/quotes.
6. Đảm bảo mọi supported locale có branch/data được native reviewer duyệt.
7. Bảo đảm một branch không chèn HTML/script/URL ngoài allowlist.
8. Lưu hash/version của approved template để đối soát artifact.

**Regex trên dấu ngoặc không đủ** để xác thực nested ICU MessageFormat. Các serializers/exporters cần kiểm mapping tới Android XML, iOS catalogs và backend parser.

### 14.5. Android lint và runtime tests

Kiểm `R.plurals` tồn tại, XML parse được, format indices hợp lệ, quantity category valid, resource qualifiers phù hợp. Unit test trên JVM chỉ kiểm text/algorithms đã mock; **Android instrumentation/emulator** cần verify resource selection ở target OS/locale. `aapt2`/resource merging có thể phát hiện nhiều lỗi cú pháp, nhưng không biết câu `PENDING_UPLOAD` bị dịch nhầm thành `ACKED`.

### 14.6. iOS String Catalog/stringsdict validation

Kiểm target membership, archived bundle resource, plural variations, Foundation formatting và UI renders. Nếu migrate legacy `.stringsdict`, giữ source key/parameter type và kiểm snapshots old/new với đúng count/locale. Không thay plural resource bằng một `.strings` generic chỉ để giảm warnings rồi tuyên bố đã hỗ trợ tiếng Ả Rập.

### 14.7. Native review cho những câu không thể kiểm tự động

Một script có thể xác minh **đủ 120 keys × 7 locales**, nhưng không thể chứng minh:

- Russian/Polish noun cases tự nhiên.
- Arabic dual form, word order và bidi thật sự dễ hiểu.
- Vietnamese classifier và xưng hô đúng flow.
- VoiceOver đọc count hoặc record ID chính xác.
- Cảnh báo xóa ảnh trước ACK diễn đạt đủ mức độ rủi ro.

Vì vậy cần **screenshots/video synthetic**, native reviewer, domain owner và testing device phù hợp. Machine translation có thể làm bản nháp, **không** là phê duyệt tự động cho P0.

### 14.8. Versioned proof, không dùng % coverage đơn độc

Một release memo phải ghi **app build, source revision, target catalog revision/hash, locale, message_key, criticality, test case/evidence**, cùng người duyệt. Một số như `99,40% present` **không** chứng minh key critical đúng. Phân biệt `present`, `approved`, `inherited-reviewed`, `fallback-unreviewed`, `stale` và `invalid`.

## 15. Các lỗi lifecycle, offline, quyền và dữ liệu người dùng

### 15.1. Chuyển locale là thay cách render, không thay record

SurveyTrail có:

~~~text
record: SURV-034 revision=5
owner: TECH-A / TEAM-ALPHA
operation: OP-SURV-034-1
status: PENDING_UPLOAD
local records: 28
original photos: 7
network: OFFLINE
server ACK: NONE
~~~

Người dùng chuyển vi-VN→ru-RU→ar-EG. App có thể **tái tạo Android Activity**, recompose Compose hoặc cập nhật iOS SwiftUI Scene. Kết quả đúng:

- Câu số nhiều được chọn lại theo locale/count.
- **28/28 records**, **7/7 original photos** còn bền.
- `OP-SURV-034-1`, owner và outbox state không đổi.
- Không gọi duplicate upload, không clear auth session.
- Không gắn record A vào account B vì callback đến muộn.
- No server ACK ⇒ không hiển thị “đã đồng bộ”, không cleanup.

### 15.2. Business outbox và translation cache khác nhau

Một app có thể xóa translation cache hết hạn theo policy mà **không** xóa ảnh gốc; ngược lại, server ACK cho business operation không phải lý do tự xóa toàn bộ localization catalog. Thiết kế storage namespaces và transaction boundaries riêng:

~~~text
business_db / photo_original_store / upload_outbox
  owner-scoped, durable until canonical ACK + retention

localized_resource_catalog / remote_copy_cache
  locale- and version-scoped, may be evicted/reloaded
~~~

Một bug “Clear caches when locale changes” mà xóa nhầm `photo_original_store` là **P0 data integrity failure**, không phải lỗi dịch thông thường.

### 15.3. Khi số ảnh thay đổi cùng lúc locale switch

Giả sử WorkManager/URLSession background operation hoàn tất server ACK cho một ảnh đúng lúc user đổi language. Count có thể từ 7→6 nếu business predicate xác thực đúng và product định nghĩa remaining originals theo item; nhưng:

- State/count phải được tính **từ database transaction/ack ledger**, không từ UI callback.
- UI render lại một câu hoàn chỉnh theo locale hiện tại.
- Không hiển thị inconsistent combination “6 pending” + “all uploaded” trong cùng screen.
- Nếu app không thể chứng minh ACK, vẫn giữ originals/status pending.
- Không suy từ log/event telemetry “upload completed” trước canonical confirmation.

### 15.4. Cancellation và scene lifecycle

Khi screen bị destroy giữa format/render, không nên làm business upload bị hủy nếu nó là tác vụ bền theo policy; đồng thời đừng giữ Activity Context cũ để lấy cached strings. Android lấy resources từ đúng configuration, iOS localized resources từ đúng bundle/environment. Nếu server content response cho ru-RU đến sau user đổi sang ar-EG, **stale response phải bị bỏ** hoặc cache đúng locale; không ghi đè UI hiện tại.

### 15.5. Consent/permission copy không được rút gọn mất nghĩa

Đối với thông điệp xin Camera/Photos/Location hoặc privacy consent:

- Copy phải mô tả mục đích thật, không dùng generic “Allow” gây hiểu nhầm.
- iOS usage descriptions có phần nằm trong bundle/InfoPlist localization, không thể chỉ thay remote copy.
- Android permission rationale có nguồn strings khác system OS prompt.
- Dù UI locale đổi, quyền OS vẫn do user/OS quyết định; app không auto grant.
- Không ghi consent state dựa vào text localization.
- Thiếu critical permission/privacy text có thể là release blocker.

### 15.6. Người dùng tạo text với Unicode

Tên bản ghi/ghi chú có thể chứa chữ Việt dấu, Arabic, Cyrillic, emoji và control characters. Không buộc `ASCII-only` chỉ để dễ chèn vào câu. Validate UTF-8/Unicode theo domain, escape/format ở output, isolate direction của ID khi cần, bảo vệ against HTML/Markdown injection. **Không** dùng localized display string làm primary key hoặc token.

### 15.7. Lỗi bản dịch không được thành lộ quyền tenant

TECH-A tạo record thuộc TEAM-ALPHA. TECH-B đăng nhập TEAM-BETA nhưng có header `Accept-Language: ru-RU`. Backend không được trả record của A chỉ vì cùng language, cache key hoặc message key. Authn/authz và object owner phải kiểm độc lập; với CDN content theo role/tenant, không public-cache data scoped chỉ theo locale.

### 15.8. Bản dịch sai làm lệch security/compliance

Ví dụ “Erase local originals” bị dịch thành “Dismiss warning”, hoặc “Data uploaded” bị dịch cho `PENDING_UPLOAD`. Điều đó có thể dẫn đến data loss hoặc privacy misconceptions. Khi phát hiện:

1. Dừng/giới hạn rollout khi khả thi.
2. Giữ old-client compatible resources/copy.
3. Xác định app/catalog versions affected.
4. Dùng approved safe copy/feature guard.
5. Sửa và re-QA với domain/native reviewer.
6. Bảo vệ dữ liệu đang pending, không khuyên gỡ app.

## 16. Quy trình kiểm thử thông điệp trên Android và iOS

### 16.1. Kiểm kỹ thuật và kiểm ngữ nghĩa riêng

**Technical QA** xác minh XML/catalog parse, param types, plural rules/branch selection, no crash, correct locale, no truncation. **Semantic QA** xác minh người dùng hiểu đúng “đã lưu trên máy” vs “server đã ACK”, trạng thái pending và destructive consequences. **Data QA** xác minh 7 original files vẫn còn sau locale switch, không bị upload/xóa trùng.

Một message có thể PASS technical grammar nhưng FAIL semantic/data safety, nên không được gộp thành một nhãn “translated”.

### 16.2. Một test record nên có

~~~text
case_id
platform / OS / app build / bundle or application ID
message_key / source revision / catalog version
requested and resolved locale / formatting locale
typed args and business state / result of plural resolver
expected visual text / expected VoiceOver or TalkBack
actual rendered text / screenshot synthetic
backend ACK + original count before/after if relevant
PASS | FAIL | BLOCKED | NOT_RUN | N/A
reviewer / evidence / tested_at
~~~

Không ghi **PASS** chỉ vì một source unit test đã kiểm `count=1`; cần xét supported locale, số lượng/variations, phiên bản build và paths thực. Khi không có native reviewer hay signed artifact, đánh **BLOCKED/NOT_RUN** theo đúng trạng thái.

### 16.3. Ma trận số ít/số nhiều chủ đích

| Locale | Giá trị tối thiểu nên thử | Ý định |
| --- | --- | --- |
| en-US | 0,1,2,11,21 | one/other và exact zero khác nhau |
| vi-VN | 0,1,2,100 | Câu/đơn vị đếm tự nhiên dù other |
| ru-RU | 0,1,2,5,11,21,101 | one/few/many và chữ số cuối |
| pl-PL | 0,1,2,5,11,21,22 | one/few/many khác ru |
| ar-EG | 0,1,2,3,11,21,100 | zero/one/two/few/many/other và RTL |
| fr-FR | 0,1,2 | Đặc thù 0 trong cardinal |
| ja-JP | 0,1,2,100 | other, classifier/trật tự câu |

Test **thập phân** (1.0, 1.5, 2.0) ở những message **có domain fractional count**, không ép các số đó vào `photoCount:Int` rồi nói đó là test đúng của ảnh nguyên.

### 16.4. Chạy hai vòng: source và localized

1. Test template/schema parser trên tất cả source/locales.
2. Test local renderer với static fixtures và pseudo text.
3. Test native emulator/device với actual locale.
4. Test large font, RTL/Bidi, screen reader, long codes.
5. Test offline, reconnect, app update và locale switch.
6. Test backend schema 1/2 với old/new client.
7. Test semantic PENDING/ACKED/FAILED captions bằng data state.
8. Test negative privacy/tenant constraints.

### 16.5. Cách tránh flakiness

Đặt fake clock, deterministic count/record IDs, local fake backend ACK ledger, known locale config; đừng phụ thuộc API trả số pending bất định trong UI assertions. Với backend integration, mô phỏng network 503/lost ACK để xác minh count không đổi trước canonical confirmation. Dùng screenshots có data giả, không copy customer records lên TMS.

### 16.6. Android instrumented vs JVM tests

Kotlin JVM tests có thể xác minh parameter schema/logic negative count nhưng **resource qualifier selection** thuộc Android runtime; cần emulator/device instrumentation với `context.resources`. AppCompat/Android 13 per-app language/Compose recomposition phải test thực với min/target SDK supported. Đừng chỉ mock `getQuantityString` trả string mong muốn rồi tuyên bố hỗ trợ ru-RU/Arabic.

### 16.7. iOS String Catalog/stringsdict tests

Unit tests Swift có thể kiểm data state, required parameters, định dạng số/time; UI/XCTest + bundle resources trên simulator/device kiểm plural variations của String Catalog hoặc legacy stringsdict. Test cả SwiftUI Text, UIKit alert, notification extension nếu sử dụng và VoiceOver. Xcode preview **không thay** QA trên final archived build.

### 16.8. Data invariants mới là tiêu chí cuối

Một suite render toàn bộ 7 locale mà làm mất **1/7 original file** khi đổi language ⇒ **NO GO**. Nếu cần debug, truy vết theo operation ID/owner trong môi trường QA, không đưa raw ảnh, signed URLs, authentication secrets hoặc record content thật vào localization logs. Measurement của i18n không được làm product ít an toàn hơn.

## 17. Hai mươi bốn phản mẫu plural, tham số và ngữ pháp

### 17.1. Chỉ viết `count == 1` cho toàn bộ locale

**Sai:** 21 ru-RU one nhưng pl-PL many; Arabic có nhiều category hơn. **Đúng:** plural selector theo CLDR/runtime + native reviewed sentence.

### 17.2. Coi tên category `zero` luôn tương đương số 0

**Sai:** en-US 0 cardinal thuộc other, product empty-state là policy khác. **Đúng:** phân biệt exact `=0`, CLDR category và UX state.

### 17.3. Dùng cardinal để tính ordinal

**Sai:** English 11th/12th/13th không xử lý như 1st/2nd/3rd. **Đúng:** ordinal formatter/rules riêng theo locale.

### 17.4. Ép số 1.5 thành integer 1 trước khi chọn plural

**Sai:** fraction bị mất và câu không còn đúng quantity. **Đúng:** numeric/domain type chính xác + plural/measurement formatter hỗ trợ decimal.

### 17.5. Nhét mọi thông điệp vào một key `items_count`

**Sai:** ảnh pending, lỗi retry và biên bản completed có hành động/ngữ pháp khác. **Đúng:** key gắn semantic business state.

### 17.6. Ghép prefix, count và suffix

**Sai:** translator không thể đảo vị trí câu hoặc thay dạng danh từ. **Đúng:** whole-message templates và typed placeholders.

### 17.7. Dịch một placeholder name như dịch văn bản

**Sai:** `{photoCount}` thành `{soAnh}` không có mapping/contract. **Đúng:** giữ argument identity, chỉ dịch văn bản xung quanh.

### 17.8. Đổi kiểu `%1$s` thành `%1$d`

**Sai:** format mismatch/crash khi code truyền String. **Đúng:** CI placeholder type checking và native runtime tests.

### 17.9. Quên formatArg ở `getQuantityString`

**Sai:** UI có thể còn `%1$d`. **Đúng:** truyền quantity cho chọn branch và các formatArgs cho chèn số.

### 17.10. Đưa raw ICU template vào Android `getString()`

**Sai:** Android XML strings không tự là ICU MessageFormat interpreter. **Đúng:** dùng renderer/exporter đúng dialect và test outputs.

### 17.11. Dùng `quantity="zero"` trên Android như exact zero

**Sai:** selection phụ thuộc plural locale, không phải mọi ngôn ngữ có category zero. **Đúng:** branch UX 0 riêng hoặc message format hỗ trợ exact nếu cần.

### 17.12. Thay .stringsdict bằng .strings generic để mất variation

**Sai:** iOS chỉ còn một form và plural wrong. **Đúng:** migrate qua String Catalog có plural variations và QA theo count/locale.

### 17.13. Tin Xcode extraction tự hoàn thiện Arabic translations

**Sai:** extract source không tạo native review hay missing plural forms. **Đúng:** build, inspect catalog, linguistic approval, device VoiceOver.

### 17.14. Sao chép plural rules tiếng Nga sang Ba Lan

**Sai:** 21 có thể thuộc hai categories khác nhau. **Đúng:** dùng locale-specific CLDR data, không nhóm theo họ ngôn ngữ.

### 17.15. Lấy giá trị từ text đã format để gửi API

**Sai:** `1.234,56` parse sai theo locale khác. **Đúng:** typed number/Decimal/wire protocol, format chỉ cho display.

### 17.16. Trộn ID có số với quantity

**Sai:** `SURV-034` bị biến thành `SURV-34`. **Đúng:** opaque display identifier và Bidi isolation theo render layer.

### 17.17. Dùng localized string làm trạng thái backend

**Sai:** dịch "Đã gửi" thành "Pending" khiến state machine đổi. **Đúng:** stable enums/code và mapping message IDs.

### 17.18. Dùng một message pending cho server ACKED

**Sai:** câu “7 ảnh đã gửi” trong khi `serverAck=false`. **Đúng:** distinct keys/conditions theo canonical state.

### 17.19. Đổi locale thì clear tất cả cache và drafts

**Sai:** xóa ảnh gốc/outbox trước ACK. **Đúng:** translation cache tách biệt business store, locale-only rerender.

### 17.20. Cache message chỉ theo key, không theo locale/version

**Sai:** người vừa đổi ru-RU→ar-EG vẫn thấy Russian, hoặc client cũ nhận template mới. **Đúng:** resolved-locale/version/schema scoped cache.

### 17.21. Render user input vào HTML/Markdown không escape

**Sai:** text name/record title có thể inject link/markup. **Đúng:** typed params, context-specific sanitization/escaping, URL allowlist.

### 17.22. Chỉ test English 0/1/2 và bỏ RTL/a11y

**Sai:** Arabic dual/11/100 và VoiceOver/TalkBack có thể sai. **Đúng:** locale/count matrix, native review và large-font/RTL testing.

### 17.23. Đánh mọi present string là approved critical

**Sai:** fallback chưa duyệt vẫn làm coverage đẹp. **Đúng:** tách present, approved, stale, inherited reviewed và critical coverage.

### 17.24. Đổi source meaning mà giữ target approval

**Sai:** “saved locally” bị đổi thành “synced” nhưng bản dịch cũ vẫn được cho qua. **Đúng:** source revision làm invalidation, domain/linguistic review và release gate mới.

## 18. Ma trận 64 ca thử plural, thứ tự câu và dữ liệu offline

### 18.1. Cách đọc test matrix

Mỗi hàng là **expected behavior cho fixture**, không phải báo cáo test đã chạy. Khi thực hiện, ghi app build/platform/OS, locale được chọn/được resolve, count hoặc param values, catalog revision, expected message và actual observed content/screenshot/a11y; có status `PASS/FAIL/BLOCKED/NOT_RUN/N/A`. Lỗi business state/data/privacy phải được kiểm **ngoài** việc text đúng ngữ pháp.

### 18.2. Nhóm A — cardinal/ordinal và category

| ID | Input/Thao tác | Expected/oracle | Phạm vi |
| --- | --- | --- | --- |
| PLU-01 | en-US count=0 | Cardinal other; không ép zero branch | CLDR |
| PLU-02 | en-US count=1 | Cardinal one, câu số ít có nghĩa | CLDR |
| PLU-03 | en-US count=2 | Cardinal other, câu số nhiều | CLDR |
| PLU-04 | vi-VN count=0/1/2 | Cardinal thường other; whole Vietnamese sentence | Locale |
| PLU-05 | ru-RU count=1 | One; dạng danh từ hợp ngữ cảnh | RU |
| PLU-06 | ru-RU count=2 | Few; không dùng other mặc định | RU |
| PLU-07 | ru-RU count=5 | Many | RU |
| PLU-08 | ru-RU count=11 | Many, không chọn one vì số cuối=1 | RU |
| PLU-09 | ru-RU count=21 | One theo integer cardinal rule | RU |
| PLU-10 | pl-PL count=21 | Many; khác ru-RU | PL |
| PLU-11 | pl-PL count=2/22 | Few theo rule số nguyên liên quan | PL |
| PLU-12 | ar-EG count=0 | Zero; Arabic native sentence | AR |
| PLU-13 | ar-EG count=1 | One; có thể không hiện chữ số | AR |
| PLU-14 | ar-EG count=2 | Two/dual reviewed wording | AR |
| PLU-15 | ar-EG count=3/11/100 | Few/many/other tương ứng, RTL | AR |
| PLU-16 | fr-FR 0 vs en-US 0 | Cardinal one vs other; không dùng English if | FR |

### 18.3. Nhóm B — ordinal, fractional, placeholders và formatters

| ID | Input/Thao tác | Expected/oracle | Phạm vi |
| --- | --- | --- | --- |
| PLU-17 | en-US ordinal 1,2,3 | 1st,2nd,3rd theo ordinal formatter/rule | Ordinal |
| PLU-18 | en-US ordinal 11,12,13 | 11th,12th,13th, không dùng last-digit only | Ordinal |
| PLU-19 | Cardinal 1.0 vs 1 | Không ép same category khi runtime cần v/f | Decimal |
| PLU-20 | Count=−1 từ backend | Invalid/UNKNOWN state, không render "−1 photos" | Input |
| PLU-21 | Count rất lớn (100000) | Correct formatting/no overflow/clipping | Scale |
| PLU-22 | ICU `=0` và category `zero` | Không đánh đồng two semantics | Exact |
| PLU-23 | ICU plural `offset:1` | # theo adjusted value, exact matching đúng | ICU |
| PLU-24 | ICU nested select + plural | Renderer parse đầy đủ branches, other fallback | ICU |
| PLU-25 | ICU template chứa dấu ngoặc/apostrophe | Escaping/quotation hợp dialect | Parser |
| PLU-26 | Android %1$d đúng Int | Chèn count không để raw placeholder | Android |
| PLU-27 | Android quên formatArg | Negative test fail, sửa call getQuantityString | Android |
| PLU-28 | Android đổi %1$s→%1$d | CI/type test FAIL | Placeholder |
| PLU-29 | Target đổi thứ tự %1$s/%2$s | Câu đúng, arguments giữ identity | Reorder |
| PLU-30 | Target bỏ required `{savedAt}` | Contract validation FAIL | Params |
| PLU-31 | iOS .stringsdict 1 vs 2 | Runtime chọn forms theo bundle/localization | iOS |
| PLU-32 | iOS String Catalog Arabic variations | Native approved forms, không chỉ source English | iOS |

### 18.4. Nhóm C — UX, Bidi, offline và data integrity

| ID | Input/Thao tác | Expected/oracle | Phạm vi |
| --- | --- | --- | --- |
| PLU-33 | Arabic sentence + SURV-034 | LTR ID readable, Arabic RTL grammar đúng | Bidi |
| PLU-34 | RTL UI có mã QR/barcode | Không mirror code/image, directional icon theo nghĩa | UI |
| PLU-35 | Font scale/Dynamic Type 200% | Count và warning không bị cắt | Layout |
| PLU-36 | TalkBack en-US/Russian count=11 | Nội dung nói đúng pending, không duplicate | A11y |
| PLU-37 | VoiceOver Arabic count=2 | Dual form/speech/focus đúng | A11y |
| PLU-38 | User name chứa HTML tag | Safe escaping, không inject markup/link | Security |
| PLU-39 | Opaque ID `SURV-034` | Giữ leading zeros, không number-format thành SURV-34 | Domain |
| PLU-40 | Typed local count=7, attempts=3 | Banner 7 pending, không 3 requests | Data |
| PLU-41 | Save local thành công, server ACK absent | Không nói đã đồng bộ | Semantics |
| PLU-42 | Backend ACK hợp lệ cho same operation | Chỉ khi đó hiển thị sync confirmed | Semantics |
| PLU-43 | Locale vi→ru→ar khi offline | 28/28 records, 7/7 originals còn | Offline |
| PLU-44 | Android Activity recreation | Không mất draft/outbox/counter | Lifecycle |
| PLU-45 | iOS scene refresh | Không duplicate upload/clear state | Lifecycle |
| PLU-46 | Analytics/TMS cache clear sau locale đổi | Không xóa business photo originals | Storage |
| PLU-47 | User A logout/B login | Không lộ record A hoặc upload bằng token B | Authz |
| PLU-48 | Remote locale response ru đến khi app đã chọn ar | Stale response không overwrite current UI | Async |

### 18.5. Nhóm D — backend, CI, governance và quyết định release

| ID | Input/Thao tác | Expected/oracle | Phạm vi |
| --- | --- | --- | --- |
| PLU-49 | 7 × 120 keys | Required pairs=840 | Math |
| PLU-50 | 5 invalid/missing cells | Approved=835; coverage≈99,40% | Math |
| PLU-51 | 7 × 18 critical | Critical expected=126 | Math |
| PLU-52 | 1 critical invalid ar-EG | 125/126≈99,21% ⇒ NO GO | Safety |
| PLU-53 | ar-EG warning bị dịch “uploaded” | Domain semantic FAIL despite valid grammar | Safety |
| PLU-54 | Backend sends v2 params to v1 client | Compatibility response/fallback, no raw key/crash | API |
| PLU-55 | CDN cache only by key, no locale | Test FAIL: wrong language contamination | Cache |
| PLU-56 | Locale header used as tenant ID | Authz reject; locale cannot grant rights | Security |
| PLU-57 | TMS new source revision | Existing targets stale/review required | Governance |
| PLU-58 | Target ICU lacks other branch | Parser/CI FAIL | CI |
| PLU-59 | Android plural XML malformed | Build/CI FAIL | CI |
| PLU-60 | iOS catalog not in signed archive | Release QA FAIL | iOS |
| PLU-61 | Fake source screenshot contains real token | Privacy FAIL; use synthetic fixture | Privacy |
| PLU-62 | Noncritical fallback approved | Can propose conditional exception with owner/date | Policy |
| PLU-63 | 6/7 originals before ACK | P0 data FAIL/NO GO independent of translation | Safety |
| PLU-64 | Full release gate by signed build/catalog/version | All mandatory evidence PASS before GO | Release |

### 18.6. Kiểm trạng thái có chứng cứ

| Status | Ý nghĩa | Qua mandatory gate? |
| --- | --- | --- |
| **PASS** | Đã chạy đúng target/platform/locale/params, actual=expected, evidence hợp lệ | Có trong phạm vi đó |
| **FAIL** | Sai grammar/format/meaning/data/security | Không |
| **BLOCKED** | Thiếu thiết bị/reviewer/catalog/bundle/quyền xác minh | Không |
| **NOT_RUN** | Chưa thực hiện | Không |
| **N/A** | Feature/platform không áp dụng, có lý do được duyệt | Không tự thành PASS |
| **ACCEPTED_RISK** | Noncritical exception có owner/expiry | Không thay critical/legal/P0 gate |

**63/64 PASS nhưng PLU-63 FAIL vì mất ảnh trước ACK ⇒ NO GO.** Tương tự, PLU-52 thiếu 1 critical Arabic warning ⇒ NO GO. Tính trung bình số tests PASS không thay policy an toàn.

### 18.7. Property tests cần biết giới hạn oracle

Có thể dùng property-based tests để đảm bảo:

- Với mọi `n≥0` trong phạm vi sản phẩm, renderer không crash và không trả raw `%1$d`/`{photoCount}`.
- Với mỗi locale được hỗ trợ, message không rỗng, placeholders đúng.
- Chuyển locale n lần không thay `recordId/owner/opId/pendingFiles`.
- Count 7 trong domain state không thành 3 chỉ vì 3 upload attempts.
- Không có user input làm HTML/Markdown injection.

Nhưng **không** thể coi một test property “string nonempty” là chứng minh câu tiếng Nga/Ả Rập đúng nghĩa. Native review và critical scenario QA vẫn cần.

### 18.8. Unit test Kotlin cho preconditions

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertFailsWith
import kotlin.test.assertEquals

class PendingPhotoContractTest {
    private fun validateCount(count: Int): Int {
        require(count >= 0)
        return count
    }

    @Test fun refusesNegativeCount() {
        assertFailsWith<IllegalArgumentException> {
            validateCount(-1)
        }
    }

    @Test fun preservesCountBeforeRendering() {
        assertEquals(7, validateCount(7))
    }
}
~~~

Đây là unit test nhỏ cho contract count, **không** kiểm Android locale resource selection. Dùng instrumented tests cho `R.plurals` thực.

### 18.9. Swift negative test cho domain state

~~~swift
import XCTest

struct PhotoCount {
    let value: Int
    init?(_ value: Int) {
        guard value >= 0 else { return nil }
        self.value = value
    }
}

final class PhotoCountContractTests: XCTestCase {
    func testNonnegativeCountsOnly() {
        XCTAssertNil(PhotoCount(-1))
        XCTAssertEqual(PhotoCount(7)?.value, 7)
    }
}
~~~

Đoạn này kiểm typed contract, không compile/test String Catalog hay thế Unicode Bidi; cần test riêng trên simulator/device/target app bundle.

## 19. Case study SurveyTrail 3.4.0: 7 locale và một câu cảnh báo sai

### 19.1. Mục tiêu nghiệp vụ và yêu cầu nghiệm thu

SurveyTrail muốn phát hành Android 3.4.0 (`versionCode 340000`) và iOS 3.4.0 (`CFBundleVersion 240`). Ứng dụng có **120 message keys** cho **7 locales**, bao gồm **18 critical keys**. Một thông báo nguy cơ mất ảnh gốc chưa đồng bộ cần có plural/câu trọn vẹn theo từng locale, và không được đánh giá thành công chỉ vì English message format đúng.

Toàn bộ dữ kiện, app IDs, catalog versions, câu đích và QA results của case là **giả lập**, không mô phỏng đã kiểm một signed APK/AAB/IPA thật hay tài khoản Store.

### 19.2. Manifest tình huống

~~~yaml
case_id: "surveytrail-grammar-2026r1"
android:
  application_id: "com.example.surveytrail"
  version_name: "3.4.0"
  version_code: 340000
ios:
  bundle_id: "com.example.surveytrail"
  marketing_version: "3.4.0"
  build_number: "240"
locales:
  - vi-VN
  - en-US
  - ru-RU
  - pl-PL
  - ar-EG
  - fr-FR
  - ja-JP
source_locale: en-US
key_count: 120
critical_key_count: 18
mobile_catalog_version: "surveytrail-i18n-52"
backend_message_schema_version: 2
critical_policy: "all critical locale-key cells approved"
release_state: "SYNTHETIC_NOT_APPROVED"
~~~

Một catalog revision riêng với build số: app release `3.4.0` không đồng nghĩa backend content schema=`2` hay CLDR version. Đội cần map source revision, approved target revisions và compatibility của client 3.3.x.

### 19.3. Bảng coverage theo locale

| Locale | Required keys | Missing/invalid | Approved | Critical invalid |
| --- | ---: | ---: | ---: | ---: |
| vi-VN | 120 | 0 | 120 | 0 |
| en-US | 120 | 0 | 120 | 0 |
| ru-RU | 120 | **3** | **117** | 0 |
| pl-PL | 120 | 0 | 120 | 0 |
| ar-EG | 120 | **2** | **118** | **1** |
| fr-FR | 120 | 0 | 120 | 0 |
| ja-JP | 120 | 0 | 120 | 0 |
| **Tổng** | **840** | **5** | **835** | **1** |

Giả định các bản dịch hiện có được linguistic/domain review đạt; trong thực tế cần kiểm **present != approved** và không đếm fallback chưa review là approved.

### 19.4. Công thức tổng và critical

\[
\mathrm{TotalExpected}=120\times7=840,\quad
\mathrm{Approved}=840-5=835.
\]

\[
\mathrm{ApprovedCoverage}=\frac{835}{840}\times100\%
\approx99.40\%.
\]

\[
\mathrm{CriticalExpected}=18\times7=126,\quad
\mathrm{CriticalApproved}=125.
\]

\[
\mathrm{CriticalApprovedCoverage}=\frac{125}{126}\times100\%
\approx99.21\%.
\]

Đây là **hai tỷ lệ khác nhau**. **99,40%** overall có thể trông đẹp; tuy nhiên release policy yêu cầu **126/126 critical approved**, hiện chỉ **125/126**, nên **NO GO**.

### 19.5. Key critical bị lỗi là gì?

`pending_originals_delete_warning` cần truyền đạt:

> Một hoặc nhiều ảnh gốc chưa được máy chủ xác nhận. Giữ ứng dụng và ảnh trên thiết bị cho tới khi đồng bộ hoàn tất; xóa dữ liệu có thể làm mất chứng cứ.

Đây là **ý nghĩa tiếng Việt nguồn minh họa**, không phải bản dịch chính thức cho ar-EG. Arabic resource còn missing/invalid nên không thể giả một câu Arabic tự chế là approved. Key này có thể có số lượng/biến thể, nhưng **trạng thái server ACK/ownership phải đúng** trước khi hiển thị.

### 19.6. Vì sao các câu đếm khác nhau vẫn có thể đúng?

Với `photoCount=21`:

- en-US: category **other**.
- ru-RU: category **one** trong bảng số nguyên mẫu.
- pl-PL: category **many**.
- ar-EG: category **many**.
- vi-VN/ja-JP: category **other** trong ví dụ.

Các kết quả category **không phải text đích**. Cùng `one` không buộc câu của ru-RU giống tiếng Anh; native reviewer phải kiểm danh từ/cách và trật tự câu.

### 19.7. Vì sao 0 không phải empty-state mặc định?

Một product có thể ẩn toàn bộ banner khi số ảnh pending=0. Nếu vẫn hiển thị, tiếng Pháp có thể chọn cardinal `one` cho 0 trong rule CLDR của trường hợp đó; nhưng câu “không còn ảnh chờ” có thể là **product exact-0 branch**. **Không sửa CLDR engine** để câu 0 nghe hay hơn; hãy định nghĩa explicit zero-state message/key hoặc ICU exact branch với bản dịch được review.

### 19.8. Dòng thời gian business minh họa

~~~text
2026-12-15 09:00 local:  TECH-A creates SURV-034 revision 5
2026-12-15 09:01 local:  7 originals are durably staged offline
2026-12-15 09:01 local:  OP-SURV-034-1 is PENDING_UPLOAD
2026-12-15 09:02 local:  UI locale vi-VN -> ru-RU
2026-12-15 09:03 local:  UI locale ru-RU -> ar-EG
2026-12-15 09:04 local:  process terminated and relaunched
2026-12-15 09:05 local:  backend still has NO canonical ACK
~~~

Những mốc giờ chỉ làm fixtures; không là lịch chạy background được Android/iOS bảo đảm. Đo kiểm:

- `photoCount=7` từ local pending originals, không từ request attempt count.
- 28/28 biên bản còn, 7/7 ảnh còn.
- `OP-SURV-034-1` không đổi qua locale changes/process death.
- UI không viết “Uploaded/ACKED” trong khi backend chưa ACK.
- TECH-B không xem được record của TECH-A.

### 19.9. Lost ACK và số lượng hiển thị

Giả sử client gửi `OP-SURV-034-1` nhưng response mất. Backend ledger có thể đã commit; client cần **đối chiếu canonical ACK** hoặc retry idempotent theo operation ID. Trước khi xác nhận, không xóa original hay hiển thị sync confirmed. **Plural count** từ business state vẫn phải nhất quán với policy: chẳng hạn 7 originals còn pending local, không render 0 chỉ vì request đã gửi.

### 19.10. Một thử nghiệm update gây P0

Fixture before:

~~~text
records = 28
staged originals = 7
server ACK = NONE
UI locale = ru-RU
business operation id = OP-SURV-034-1
~~~

Sau update candidate, user chuyển `ru-RU → ar-EG` và app chỉ giữ **6** original files trước ACK. Khi đó:

\[
\mathrm{OriginalRetention}=\frac67\times100\%
\approx85.71\%.
\]

**Decision: NO GO**, bất kể 125/126 critical translations đã được sửa thành 126/126 hay chưa. Mất một ảnh chưa ACK là lỗi dữ liệu nghiệp vụ, không thể được bù bằng đúng plural hoặc tăng language coverage.

### 19.11. Kế hoạch sửa hai vấn đề độc lập

**Lỗi translation (critical Arabic key):**

1. Gửi translator context và native review ar-EG cho toàn câu.
2. Kiểm các form 0,1,2,3,11,21,100 theo đúng renderer.
3. Kiểm thiếu/thừa placeholders, RTL/Bidi ID.
4. Build Android/iOS artifacts và test VoiceOver/TalkBack.
5. Cập nhật source/target revision, approval và catalog hash.

**Lỗi data integrity (6/7 originals):**

1. Xem Activity/Scene destruction và cache cleanup boundaries.
2. Kiểm local DB/file transaction và stable ownership/operation.
3. Reproduce locale switch khi offline, process death, app update.
4. Đảm bảo 28/28 records, 7/7 originals trước canonical ACK.
5. Test lost ACK/idempotent retry, A/B tenant negative.
6. Release hotfix/roll-forward theo platform nếu đã phát; không khuyên uninstall khi ảnh còn pending.

Hai track sửa phải được **xác minh riêng**, không đổi nhãn translation incident để che mất ảnh.

### 19.12. Vì sao “có câu ở UI” chưa đủ?

Một màn ar-EG có thể hiển thị default en-US nên **renderable coverage=100%**, trong khi **approved critical coverage=99,21%**. Nếu team chỉ screenshot một câu không rỗng và cho PASS, warning safety có thể bị đọc sai. Cần:

- Native semantic review.
- Critical translation approval.
- Correct CLDR categories/formatting.
- Rendering layout/a11y/RTL validation.
- Business state/data integrity assertions.
- Explicit fallback provenance và policy.

### 19.13. Mẫu một dòng release decision

~~~yaml
case: "surveytrail-grammar-2026r1"
expected_locale_key_cells: 840
approved_cells: 835
approved_coverage_percent: 99.4047619
critical_expected: 126
critical_approved: 125
critical_coverage_percent: 99.2063492
blocking_locale: "ar-EG"
blocking_message: "pending_originals_delete_warning"
data_fixture_expected_originals: 7
data_fixture_observed_after_bad_switch: 6
server_ack: false
synthetic_decision: "NO_GO"
signed_artifact_evidence: "NOT_AVAILABLE"
native_linguistic_approval: "NOT_COMPLETE"
~~~

Không thay `NOT_AVAILABLE` bằng PASS khi chưa thử build thật. Phép tính và câu hỏi có đủ dữ kiện để học, nhưng không chứng minh binary của một sản phẩm thật đã được phát hành.

## 20. Mười sáu điều kiện nghiệm thu trước release

### 20.1. Ma trận gates

| ID | Điều kiện bắt buộc | Bằng chứng/owner |
| --- | --- | --- |
| GRM-01 | Định nghĩa cardinal vs ordinal vs exact selector/UX zero-state rõ | Product/i18n message dictionary |
| GRM-02 | Plural categories cho mỗi locale do CLDR/runtime hợp lệ quyết định | Device/runtime tests, version notes |
| GRM-03 | Toàn câu có context, không ghép prefix/suffix theo English | Linguistic screenshots/keys |
| GRM-04 | Named/positional param types/order/optionality được validate | Schema CI/API tests |
| GRM-05 | Android `<plurals>`/getQuantityString/Compose đúng final build | Android QA/instrumentation |
| GRM-06 | iOS String Catalog/.stringsdict variation đúng final archive | iOS QA/Xcode bundle tests |
| GRM-07 | ICU MessageFormat dialect/branch/escaping/parser constraints rõ | Backend/frontend integration |
| GRM-08 | Number/date/currency/unit formatting tách khỏi typed domain values | Formatter/roundtrip tests |
| GRM-09 | Arabic RTL/Bidi ID + native review + TalkBack/VoiceOver đạt | A11y/linguistic QA |
| GRM-10 | PENDING/local saved/server ACK wording đúng canonical business state | Data/mobile/backend tests |
| GRM-11 | **126/126 critical locale-key cells approved** | Translation registry/reviewer |
| GRM-12 | Backend old/new message schema tương thích offline clients | API compatibility/rollout |
| GRM-13 | Remote catalog cache keyed by locale/revision, privacy/render safe | CDN/SDK/security tests |
| GRM-14 | Locale changes giữ **28/28 records và 7/7 originals**, stable operation | Offline lifecycle/fault injection |
| GRM-15 | Auth/tenant, permission/consent và customer data không bị leak | Security/privacy negative tests |
| GRM-16 | GO/NO GO có release artifact, owner, evidence và incident plan | Signed build/release dossier |

### 20.2. Điều kiện GO/NO GO

| Tình huống | Kết luận |
| --- | --- |
| 835/840 total và 125/126 critical | **NO GO**, thiếu critical Arabic |
| 126/126 critical đạt nhưng mất 1/7 ảnh trước ACK | **NO GO**, P0 data loss |
| Cả hai đạt, nhưng iOS catalog chưa có trong signed archive | **BLOCKED**, chưa có bằng chứng |
| Tất cả mandatory PASS, noncritical fallback được native review/owner phê duyệt | **GO hoặc CONDITIONAL GO** theo policy |
| Bản đã phát và sai warning làm user xóa ảnh | **INCIDENT/HOLD**, containment và hotfix |

Một gate `BLOCKED` hoặc `NOT_RUN` không tự trở thành PASS vì các gates khác đạt. Nếu incident đã xảy ra, phương án khắc phục phải bảo vệ users đang dùng app cũ/offline, không giả mọi thiết bị được update ngay.

### 20.3. Lưu ý về chỉ số translation coverage

**Present**, **approved**, **fallback renderable** là ba chỉ số khác:

| Tình trạng | Có chữ trên màn? | Tính approved? |
| --- | --- | --- |
| Translated and reviewed | Có | Có |
| Inherited and reviewed for that region/context | Có | Theo explicit policy |
| Fallback default chưa review | Có | **Không** |
| Invalid placeholder nhưng file tồn tại | Có thể có | **Không** |
| Stale sau source semantic change | Có | **Không** tới khi re-review |
| Missing | Không hoặc raw key | Không |

Như vậy **99,40% approved overall** ở fixture không là “99,40% mọi câu đúng nghĩa”; các số chỉ là giả định đơn giản hóa. Native reviewers/QA phải xác minh actual product.

### 20.4. Trạng thái report và người ký

~~~text
STATUS: SYNTHETIC NO GO
MODULE: MOBILE_APPLICATION_DEVELOPMENT / Quốc tế hóa
BUILD: SurveyTrail Android 3.4.0 (340000), iOS 3.4.0 (240)
CATALOG: surveytrail-i18n-52
CRITICAL: 125/126 (FAIL)
ORIGINALS AFTER BAD LOCALE SWITCH: 6/7 (FAIL)
AUTHZ: REQUIRED NEGATIVE TESTS (NOT_RUN IN THIS DOCUMENT)
I18N QA: PLU-01..PLU-64 are TEST ORACLES, not executed PASS
GRM-01..GRM-16: gates require real evidence
DECISION: NO GO until approved Arabic safety copy AND 7/7 originals
~~~

Trong project thật, bổ sung source hash, signing identity, target OS/device, translation source/target revisions, tester/owner và kết quả evidence. Không diễn đạt “đã duyệt” khi chỉ có một phép tính synthetic.

### 20.5. Đánh giá bản dịch sai nghĩa là lỗi chức năng

Nếu renderer chọn category đúng nhưng sentence Arabic khiến user hiểu pending ảnh **đã server ACK**, đó là semantic FAILURE. Điều này không khác logic hiển thị status sai đối với data integrity. Product/QA cần xem user action sau thông báo, không chỉ pass parser/plural branch.

### 20.6. Khi thay ngữ nghĩa từ local save sang sync confirmed

Đội có thể muốn từ “Đã lưu” sang “Đã đồng bộ”. Không nên chỉ sửa một chuỗi source dưới cùng key: tạo distinct `record_saved_local` và `record_synced_confirmed`, có trigger/business state riêng. Giữ versions để Android/iOS clients cũ và backend hiểu ý nghĩa, tránh thay đổi âm thầm khiến người dùng xóa originals trước ACK.

## 21. Bài tập độc lập: StockBeacon Mobile với Czech, Slovenian và Arabic

### 21.1. Sản phẩm và mục tiêu

**StockBeacon Mobile** giúp nhân viên kiểm kho ghi nhận thùng hàng, chụp chứng cứ và lưu kết quả offline. Khi một số ảnh cần gửi lên backend, ứng dụng phải hiển thị câu “Có N ảnh gốc chờ đồng bộ” bằng ngôn ngữ phù hợp. Người dùng có thể chọn tiếng Czech, Slovenian hoặc Arabic và cần xem đúng số ít/số nhiều mà **không** phá records/pending photos.

**Đây là tình huống tự chứa khác SurveyTrail**: app/record/owner/locale/build, số key và số ảnh đều khác. Không cộng hai bộ dữ liệu hoặc dùng `SURV-034`/`OP-SURV-034-1` trong bài tập này.

### 21.2. Manifest và số liệu synthetic

| Trường | Giá trị | Giải thích |
| --- | --- | --- |
| Case ID | `stockbeacon-grammar-2026r2` | Fixture giả |
| Android ID | `org.example.stockbeacon` | Minh họa |
| iOS Bundle ID | `org.example.stockbeacon` | Minh họa |
| Android build | `5.1.0 (510000)` | versionName/code |
| iOS build | `5.1.0 (310)` | marketing/CFBundleVersion |
| Locale targets | `en-GB, cs-CZ, sl-SI, ar-EG, vi-VN, ko-KR` | **6 locales** |
| Message keys | **84** | Source dictionary |
| Critical keys | **12** | Pending-data/privacy/destructive |
| Required cells | **504** | 84 × 6 |
| Missing/invalid | **4** | 2 cs-CZ, 2 ar-EG |
| Critical invalid | **1** ar-EG | `unsynced_evidence_warning` |
| Noncritical missing | **2** cs-CZ + **1** ar-EG | Tooltips/help |
| Local records | **19 phiếu** | Trước over-install/locale switch |
| Pending original photos | **5** | Giữ đến server ACK |
| Record | `BIN-BEACON-051`, revision 2 | Object giả |
| Operation ID | `OP-BEACON-051-1` | Stable business retry |
| Owner | `AUDITOR-C / WHS-NORTH` | Data owner |
| Other account | `AUDITOR-D / WHS-SOUTH` | Access negative |

Giả định những cells không thiếu đã được linguist/owner duyệt. Đây là phép đơn giản hóa cho bài tập, không là proof của binary thật.

### 21.3. Nhiệm vụ A — cardinal và ordinal

1. Lập bảng plural categories cho `cs-CZ` ở 0,1,2,3,4,5,11,101 theo CLDR/runtime kiểm được.
2. Lập bảng cho `sl-SI` ở 1,2,3,4,5,101,102; giải thích vì sao Slovenian không thể dùng một if English.
3. Lập bảng Arabic `ar-EG` ở 0,1,2,3,11,21,100, rồi mô tả các rủi ro RTL/Bidi.
4. So `en-GB` và `ko-KR`: count 1,2 cần loại câu/đơn vị đếm nào?
5. Giải thích tại sao `one` không phải “số 1” như một giá trị tuyệt đối cho mọi locale.
6. Thiết kế câu ordinal “lần kiểm kho thứ N” và liệt kê cách bạn kiểm 1st/2nd/3rd/11th trong en-GB.
7. Với 0 ảnh pending, chọn **empty-state branch** hay plural rendering? Giải thích policy sản phẩm.
8. Với count `-1` hoặc unknown, đề xuất một typed state khác, không render "-1 ảnh".

Không cần dịch toàn bộ tiếng Czech/Slovenian bằng máy rồi trình bày như bản native đã duyệt. Nộp category expectations và **message keys/contract**, còn câu đích phải qua linguistic review khi làm dự án thật.

### 21.4. Nhiệm vụ B — thiết kế schema và template

Thiết kế:

~~~yaml
message_key: "stock.pending_photos_count"
message_kind: "plural_cardinal"
criticality: "status"
args:
  photoCount: "Int >= 0"
source_context: "Original images kept locally until canonical ACK"
message_format: "platform-native-validated"
~~~

Và:

~~~yaml
message_key: "stock.unsynced_evidence_warning"
message_kind: "whole_sentence_with_count"
criticality: "P0_DATA_SAFETY"
args:
  photoCount: "Int >= 0"
  recordCode: "OpaqueId"
meaning: "Do not delete originals before backend ACK"
required_native_review: true
~~~

Các yêu cầu:

- Không dùng chung key cho `PENDING_UPLOAD` và `ACKED`.
- Cho translator đổi vị trí count/recordCode.
- Không sửa `{photoCount}` thành local-language parameter name.
- Không đưa raw image path/token/account email vào template/TMS.
- Khi UI ar-EG, isolate mã `BIN-BEACON-051` theo hướng LTR.
- Chọn renderer Android/iOS đúng syntax, không ép cùng source XML.

### 21.5. Nhiệm vụ C — Android

1. Tạo `<plurals name="stock_pending_photos">` trong `res/values` có default forms.
2. Thêm resource `values-cs`, `values-sl`, `values-ar` theo reviews.
3. Viết Kotlin `getQuantityString(id, count, count)` và guard nonnegative.
4. Viết Compose `pluralStringResource(id, count, count)` trong composable.
5. Kiểm positional formatting `%1$d` khi translator đảo trật tự câu.
6. Chạy Android pseudo locales en-XA/ar-XB khi môi trường hỗ trợ.
7. Đổi language AppCompat/Android 13+ khi draft đang mở, không reset data.
8. Thử lỗi ảnh mất sau Activity recreation, có expected database/file evidence.

### 21.6. Nhiệm vụ D — iOS

1. Khai báo `pending_photos_count` trong String Catalog hoặc đường legacy hỗ trợ.
2. Tạo plural variations và reviewer notes cho Czech, Slovenian, Arabic.
3. Viết SwiftUI `Text` với localized interpolation **một câu trọn vẹn**.
4. Nếu dùng `.stringsdict`, chỉ rõ `NSStringLocalizedFormatKey` và value type.
5. Kiểm cách `.environment(\.locale, ...)` giới hạn ở view scope.
6. Test VoiceOver, Dynamic Type và mã Latin trong Arabic.
7. Test locale switch/multi-scene và cached localized content.
8. Kiểm actual archived iOS bundle có resources, không chỉ source tree.

### 21.7. Nhiệm vụ E — số học coverage

Tính:

- `84×6` expected.
- Approved = expected −4.
- Overall approved coverage.
- `12×6` critical expected.
- Critical approved = expected −1.
- Critical approved coverage.
- Vì sao overall % trên 99% vẫn chưa đủ?
- Nếu sửa critical Arabic nhưng còn ba noncritical missing, có thể **CONDITIONAL GO** khi nào?
- Nếu mất 1/5 ảnh pending trước ACK, release decision có thay đổi không?

### 21.8. Nhiệm vụ F — tài liệu nghiệm thu

Đề xuất một bảng ít nhất **20 cases** gồm locale/count/formatter/RTL/a11y/backend/permission và offline data integrity. Mỗi test phải ghi:

~~~text
test_id / app and build
requested_locale / resolved_locale
message_key and schema version
typed args and business state
expected/actual rendered value and semantic meaning
offline record/photo count + server ACK evidence
PASS / FAIL / BLOCKED / NOT_RUN
reviewer / evidence timestamp
~~~

Phân biệt **synthetic expected** với **actual observed**, không invent screenshots hoặc phê duyệt native linguist.

### 21.9. Đáp án số học

\[
\mathrm{TotalRequired}=84\times6=504,\quad
\mathrm{Approved}=504-4=500.
\]

\[
\mathrm{OverallCoverage}=\frac{500}{504}\times100\%
\approx99.21\%.
\]

\[
\mathrm{CriticalRequired}=12\times6=72,\quad
\mathrm{CriticalApproved}=71.
\]

\[
\mathrm{CriticalCoverage}=\frac{71}{72}\times100\%
\approx98.61\%.
\]

**Đáp án quyết định:** **NO GO** vì `unsynced_evidence_warning` ở ar-EG thiếu/invalid và critical 71/72. Nếu sửa key critical, được native/domain approval, các test data/security/RTL/a11y/backend PASS, **ba missing noncritical** có thể được xét CONDITIONAL GO với reviewed fallback, owner và deadline; không tự động chấp nhận.

### 21.10. Khi mất 1 original

Nếu sau đổi ngôn ngữ `sl-SI → ar-EG` còn **4/5** ảnh original mà backend chưa ACK:

\[
\mathrm{OriginalRetention}=\frac45\times100\%=80.00\%.
\]

**NO GO**, không phụ thuộc việc đội đã đạt 72/72 critical approved. Nếu bản đã live, coi là incident, bảo vệ pending data và triển khai sửa phù hợp; không bắt user gỡ app để “reset bản dịch”.

### 21.11. Bài toán tương thích backend

StockBeacon 5.0.x (client cũ) hiểu `message_schema_version=1`, 5.1.0 hỗ trợ version 2 có thêm `recordCode` và nested selector. Khi 5.0.x offline nhiều ngày rồi có mạng, server không được gửi template mới không đọc được. Đề xuất **expand/observe/contract**, api returns stable code + compatible typed params, render fallback được duyệt.

Trong trường hợp người dùng C logout và D login sau đổi locale, không cache old-user content theo locale chung, không gửi upload C với D token; **locale không phải authorization namespace**.

### 21.12. Mười sáu câu hỏi tự kiểm

1. Cardinal và ordinal khác gì?
2. Vì sao Czech 2 và Slovenian 2 cần kiểm riêng?
3. Arabic 0/1/2/3/11/100 có thể dùng English two-branch rules không?
4. `other` có cần trong ICU MessageFormat không?
5. Exact `=0` khác plural category `zero` thế nào?
6. Named parameter có lợi gì khi đảo câu?
7. Tại sao `%1$d` không thể đổi thành `%1$s` tùy ý?
8. `getQuantityString` cần truyền count hai lần trong ví dụ nào?
9. iOS String Catalog có tự động làm reviewer cho Arabic không?
10. Tại sao `.stringsdict` không tương đương Android XML plurals?
11. Tại sao `BIN-BEACON-051` phải giữ leading zeros?
12. Vì sao `1.234,56` không là numeric API payload an toàn chung?
13. Cần cache key nào khi locale đang được đổi offline?
14. Vì sao 71/72 critical coverage là NO GO?
15. Vì sao 4/5 ảnh trước ACK là P0 ngay cả khi grammar đúng?
16. Bằng chứng nào cần có để công bố plural support trên app 5.1.0?

### 21.13. Sản phẩm cần nộp

Một bản giải hoàn chỉnh gồm **message dictionary 6 locales**, typed parameter schemas, bảng cardinal/ordinal category fixtures, Android resource/Compose ví dụ, iOS catalog/legacy plan, ICU parser compatibility, **ít nhất 20 test cases**, bảng coverage 500/504 và 71/72, offline original/tenant checks, một GO/NO GO memo và bản kế hoạch sửa. Không biến các text/câu native chưa review thành bản dịch được duyệt chỉ vì bài tập đã có đủ dữ liệu số học.

## 22. Runbook sự cố plural, placeholder, câu sai nghĩa và dữ liệu offline

### 22.1. Thu thập dữ kiện chung trước khi chẩn đoán

~~~text
incident_id / severity / owner
app_id / platform / signed build / OS and SDK
requested_locale / resolved_locale / formatting_locale
message_key / source revision / target revision
catalog_version / renderer and CLDR/runtime version when known
typed argument schema and non-sensitive example values
actual business state (PENDING/ACKED/FAILED) and pending count
visual + accessibility behavior on test device
expected result, observed result, reproduction path
privacy-safe evidence, release timing and mitigation options
~~~

**Không** đưa token, raw file ảnh, địa chỉ công trình, account email, GPS hay customer record text vào log/TMS để debug plural. Câu đầu tiên là **“Renderer dùng format nào và biến số nguồn có nghĩa gì?”**, không mặc định lỗi luôn do người dịch.

### 22.2. Runbook A — tiếng Nga 11 ảnh hiển thị như 1 ảnh

1. Kiểm `locale=ru-RU` thật, không phải `en-US` cached.
2. Kiểm category theo CLDR/runtime: 11 thuộc **many** trong fixture.
3. Tìm code `count % 10 == 1` tự chế, bỏ nếu dùng cho plural toàn locale.
4. Kiểm Android `R.plurals`/iOS catalog và branch many có mặt/approved.
5. Kiểm `%d` hoặc interpolation vẫn render đúng số **11**, không hiện 1.
6. So source key/context "pending original photos", không phải "uploaded files".
7. Test 1,2,5,11,21,101, và số decimal nếu domain có.
8. Ghi regression ID/locale/OS/catalog version, native reviewer xác nhận.

### 22.3. Runbook B — tiếng Ba Lan 21 bị chọn one như tiếng Nga

- Xác nhận resolver đang dùng `pl-PL` chứ không reuse rules `ru-RU`.
- Kiểm 21 ở Polish **many** trong bảng minh họa, khác ru-RU **one**.
- Kiểm translator không chỉ copy ru-RU forms vào Polish.
- Kiểm branch many/other theo đúng CLDR/version.
- Test 1,2,5,11,21,22 và sentence grammar native.
- Ghi rõ **language-specific rules**, không tạo shared generic Slavic plural function.

### 22.4. Runbook C — Arabic 0/2/11 hiển thị câu tiếng Anh

1. Kiểm `requested_locale=ar-EG`, `resolved_locale` và source of string.
2. Android: kiểm `values-ar` compiled bundle và selected resource.
3. iOS: kiểm approved catalog variations/legacy `.stringsdict`.
4. Kiểm categories zero/two/many và complete sentence Arabic.
5. Kiểm RTL layout, Bidi record ID và TalkBack/VoiceOver.
6. Nếu critical `pending_originals_delete_warning` chưa được native review, **NO GO**.
7. Không tự lấp bằng English fallback rồi coi 100% approved.

### 22.5. Runbook D — Android UI lộ `%1$d` hoặc crash formatter

- Kiểm `getQuantityString(id, quantity, formatArgs)`: có format argument chưa?
- Kiểm xml specifier `%1$d` có phù hợp `Int` đang truyền không?
- Kiểm translator đổi placeholder indices/types hoặc bỏ arguments.
- Kiểm code có thêm percent sign/escape sai không.
- Build `aapt2`/run instrumentation theo locale lỗi.
- Sửa source + target schema/translation, thêm negative CI test.
- Không che crash bằng câu rỗng ở cảnh báo quan trọng.

### 22.6. Runbook E — iOS String Catalog có key nhưng plural variation sai

1. Kiểm target membership và actual archived bundle.
2. Kiểm Xcode extraction có nhận count interpolation không.
3. Kiểm locale variation one/other/Arabic branches theo editor/runtime version.
4. Kiểm code path SwiftUI vs Foundation/legacy UIKit có dùng đúng key không.
5. Kiểm Unicode/signed format substitutions không đổi kiểu.
6. Test 0,1,2,3,11,100 trên simulator/device, VoiceOver.
7. Nếu mới migrate `.stringsdict`, so snapshots cũ/mới theo locale/count.
8. Gắn owner/approval và sửa artifact đúng release build.

### 22.7. Runbook F — thông báo 0 ảnh cần câu riêng

Phân biệt:

- **CLDR cardinal category** của 0 (ví dụ en-US other).
- **Product exact-zero state** muốn nói “Không còn ảnh chờ”.
- **Business count** 0 có thật hay vì dữ liệu chưa tải/permission denied?

Nếu count unknown, dùng status unknown riêng, không biến thành 0. Nếu product cần empty state, tạo key hoặc branch `=0` trong renderer hỗ trợ; không sửa CLDR locale rules để cố ép 0 vào `zero` với mọi language.

### 22.8. Runbook G — thứ tự câu bị lệch khi đổi ngôn ngữ

1. Kiểm source template có chứa **một câu hoàn chỉnh** không.
2. Tìm string concatenation/fragment keys.
3. Kiểm positional `%1$s/%2$s` hoặc named `{recordCode}/{savedAt}` đúng contract.
4. Kiểm translator được phép reorder, không đổi parameter identity.
5. Kiểm date/time đã được format theo locale/timezone policy.
6. Test user-supplied names và long record codes.
7. Với Arabic, isolate LTR ID, không sửa bytes business ID.
8. Native reviewer xem sentence cuối, không chỉ schema validation.

### 22.9. Runbook H — tham số thời gian/tiền hiển thị sai

- Kiểm numeric/date/currency source typed, không phải formatted text từ locale khác.
- Kiểm timezone IANA, instant UTC, alternate calendar policy.
- Kiểm currency code từ trusted transaction, không từ UI language.
- Kiểm Double/Decimal rounding cho tiền.
- Kiểm Android NumberFormat/DateTimeFormatter, iOS NumberFormatter/DateFormatter.
- Test copy/currency announcements trên screen reader.
- Không fix bằng cách thay các dấu "."/"," bằng regex trên API payload.

### 22.10. Runbook I — biến thể audience/select hiển thị sai quyền

Một template `audience=supervisor` không được tự cấp role supervisor:

1. Kiểm backend authn/authz/entitlement source.
2. Kiểm `audience` enum được validated và gắn đúng account/session generation.
3. Kiểm locale + variant cache key/ETag.
4. Kiểm callback A đến muộn sau B login không dùng data A.
5. Kiểm `other` branch safe, không lộ restricted content.
6. Kiểm TMS reviewer chỉ sửa wording, không đổi trusted URLs/permissions.
7. Nếu cross-tenant leak, xử lý **security incident**, không gọi localization typo.

### 22.11. Runbook J — ICU syntax bị crash sau cập nhật backend

1. Xác định dialect `icu-messageformat-1` hay renderer khác.
2. Kiểm parser/CLDR library version trên app/backend.
3. Kiểm nested braces, apostrophes, required `other`, `offset` và exact selectors.
4. Kiểm parameter schema có đáp ứng message v2 không.
5. Kiểm app cũ v1 đang online/offline trong support window.
6. Quarantine invalid catalog revision, dùng approved compatible fallback.
7. Parse/AST lint tất cả locales trên CI.
8. Không catch-all rồi hiển thị raw template chứa braces/params nhạy cảm.

### 22.12. Runbook K — đổi language mà câu vẫn ở locale cũ

- Kiểm user requested/resolved locale và OS per-app settings.
- Kiểm Android Activity Context/AppCompat resources cũ.
- Kiểm iOS SwiftUI subtree env khác UIKit/OS strings.
- Kiểm singleton cached display strings.
- Kiểm backend response cũ đến muộn; tránh stale overwrite.
- Invalidate cache **theo locale/catalog**, không xóa business outbox.
- Reproduce offline language switch/process death.
- Assert **28/28 records, 7/7 original photos** và stable op ID.

### 22.13. Runbook L — một bản dịch “Đã đồng bộ” cho state pending

1. Xác minh server canonical ACK và owner/operation ledger.
2. Xác minh event/domain status không bị gán theo text.
3. Tách `record_saved_local`, `pending_upload`, `record_synced_confirmed` keys.
4. Native/domain reviewer kiểm câu đích/priority.
5. Nếu user có thể xóa dữ liệu vì hiểu sai, đánh **P0 safety incident**.
6. Giữ originals tới ACK, không chạy cleanup theo localized string.
7. Phát fix/rollback dynamic copy hoặc binary hotfix theo nguồn.
8. Update semantic tests và source revision invalidation.

### 22.14. Runbook M — đổi locale làm mất một ảnh original

Xử lý như data incident:

1. Stop/hold release khi có thể và xác định app builds affected.
2. Ghi synthetic/test evidence record count/photo checksums.
3. Kiểm locale switch dẫn tới Activity/Scene recreation/cancel.
4. Kiểm cache cleanup namespace có xóa nhầm business original store không.
5. Kiểm DB migration/files/retention và log ACK.
6. Kiểm stable `OP-SURV-034-1`, lost ACK/retry idempotency.
7. Rerun 7/7 originals before ACK và A/B tenant negative tests.
8. Không khuyên gỡ app trước khi dữ liệu pending đã được bảo toàn.
9. Chỉ GO khi data invariant và translation gates đều PASS.

### 22.15. Runbook N — TMS báo 100% nhưng thiết bị còn English

Các khả năng:

- Resource không được đóng vào signed bundle.
- Key thuộc backend catalog, không phải app resource.
- Locale resolver fallback sang source do region/script mismatch.
- Source changed làm approval stale nhưng TMS chưa re-mark.
- Count branch ít dùng chưa có translator-approved text.
- CDN cache trả wrong version/locale.
- App code dùng hardcoded English concatenation ngoài registry.
- Accessibility label/notification dùng nguồn khác visible text.

Kiểm **key inventory → catalog exports → compiled artifacts → runtime source/locale → native QA**, không chỉ nhìn TMS %.

### 22.16. Runbook O — bản dịch chứa link, user data hoặc control characters

1. Phân loại payload là trusted catalog text hay user-supplied param.
2. Kiểm domain allowlist cho login/payment/help URLs.
3. Escape/sanitize theo HTML/Markdown/rendering context.
4. Kiểm bidi override/control characters có thể che text/file name.
5. Không đưa raw ID/token/customer screenshot vào error reporting.
6. Kiểm scope translator/TMS vendor và quyền truy cập.
7. Quarantine/rollback malformed catalog version, incident response nếu cần.
8. Bổ sung CI security/length/depth/property tests và reviewer instructions.

### 22.17. Quy tắc phân loại sự cố

| Mức | Ví dụ | Hành động |
| --- | --- | --- |
| **P0 data/privacy/security** | Mất original trước ACK, lộ tenant, sai destructive warning dẫn mất dữ liệu | NO GO / incident, bảo vệ users |
| **P1 core UX** | Arabic plural/crash cản nút Save, RTL che confirmation | Hold rollout/repair targeted locale |
| **P2 noncritical** | Tooltip hơi dài, thiếu câu phụ có reviewed fallback | Track owner/date, conditional approval nếu policy |
| **Unknown/blocked** | Không có native reviewer, signed build hay test evidence | BLOCKED, không tuyên bố PASS |

Không dùng số test pass cao hoặc overall translation coverage để hạ độ nghiêm trọng của P0.

## 23. Checklist kiểm thử và bàn giao template theo ngôn ngữ

### 23.1. Checklist định nghĩa ngôn ngữ và message

- [ ] Có danh sách BCP 47 locale target chính xác và fallback policy được duyệt.
- [ ] Phân biệt `cardinal`, `ordinal`, `exact-number`, `select` và content variant.
- [ ] Dùng CLDR/runtime locale rules, không tự dùng `count==1` cho mọi language.
- [ ] Không giả `zero/one/two/few/many/other` là các số cụ thể chung.
- [ ] Có key/message trọn câu và translator context, không cắt prefix/suffix.
- [ ] ID của key ổn định, tên mang nghĩa nghiệp vụ.
- [ ] Pending upload, local saved và server ACK là **ba meanings** khác nhau.
- [ ] Count ảnh pending đến từ đúng business data source/transaction.
- [ ] Các message có danh sách params + type/required/default/format/escapes.
- [ ] Named/positional param indices được phép reorder nhưng **không** đổi identity/type.
- [ ] Optional args có approved whole-message fallback, không render "null".
- [ ] Thay semantic message/source revision làm target translations stale.
- [ ] Critical copy có category/priority và review owner riêng.
- [ ] Có ví dụ 0,1,2,3,5,11,21,100 trong TMS context.

### 23.2. Checklist Android native

- [ ] `R.plurals` khai báo đúng Android `<plurals>` XML.
- [ ] `getQuantityString(id,quantity,formatArgs...)` dùng quantity và args đúng.
- [ ] Không bỏ `%1$d` ở UI hoặc ghép count bên ngoài câu.
- [ ] Integer counts được guard `>=0`; unknown có state riêng.
- [ ] Android `values`/qualifiers cho ru, pl, ar, vi, fr, ja được validate.
- [ ] `other` và các category cần cho locale được review.
- [ ] Positional `%1$s/%2$s` kiểu/indices khớp Kotlin call sites.
- [ ] Compose `pluralStringResource` lấy đúng resource, không tạo side effects ở recomposition.
- [ ] Không giả native `getString` xử lý ICU pattern tổng quát.
- [ ] Test resource resolution trên Android instrumented/device targets.
- [ ] AppCompat/OS app-language change không xóa forms/business outbox.
- [ ] Cached localized strings invalidated khi locale/catalog revision đổi.
- [ ] Android pseudo locales en-XA/ar-XB và Arabic actual device đã được QA.
- [ ] TalkBack/focus/RTL, long text/fontScale và mã Latin đã được QA.

### 23.3. Checklist iOS native

- [ ] String Catalog `.xcstrings` xuất đúng plural variation cho tất cả target locales.
- [ ] Interpolated SwiftUI Text sử dụng whole-message localization.
- [ ] Catalog substitutions/typed args không đổi bất ngờ sau translation import.
- [ ] Nếu dùng legacy `.stringsdict`, có `NSStringLocalizedFormatKey` và plural forms đúng.
- [ ] `.strings`/`.stringsdict`/catalog keys không trùng xung đột.
- [ ] Xcode extraction không bị coi là linguistic approval tự động.
- [ ] Source/target translations nằm trong đúng signed archive bundle.
- [ ] SwiftUI environment locale override không bị giả đổi OS prompt/All UIKit.
- [ ] Foundation/SwiftUI/UIKit dùng consistent message contract.
- [ ] Runtime plural tests 0,1,2,3,5,11,21,100 trên đúng iOS targets.
- [ ] Test VoiceOver, Dynamic Type, iPad/multi-scene và RTL/Bidi.
- [ ] Cache/backend copy response đến trễ không overwrite locale mới.
- [ ] Đổi language không reset original photos/business operation IDs.
- [ ] iOS permission usage description/system prompts có nguồn localization riêng được xét.

### 23.4. Checklist ICU/backend và tương thích

- [ ] MessageFormat dialect/version rõ: ICU 1, MessageFormat 2 hoặc platform-native khác.
- [ ] Parser đúng cú pháp `plural/select/other/=0/offset` theo contract.
- [ ] Dấu ngoặc/quote/escape/number style được kiểm bằng parser, không chỉ regex.
- [ ] Parser giới hạn nesting depth/length/argument count.
- [ ] Message schema version được client/backend đồng thuận.
- [ ] Mobile old/new builds trong support window được test với compatible schemas.
- [ ] Remote content cache keyed theo resolved locale, version, variant và auth scope.
- [ ] HTTP `Accept-Language` chỉ là preference; không cấp quyền/định giá từ locale.
- [ ] API trả stable error codes và typed params, không gửi raw English prose rồi parse.
- [ ] Stale catalog replies bỏ qua nếu locale/version không còn current.
- [ ] Fallback noncritical reviewed, critical fail-safe/approved copy.
- [ ] Dynamic HTML/Markdown/URLs được sanitize/allowlist.
- [ ] Push/local notification có policy locale và phiên bản rõ.
- [ ] Không public-cache response chứa tenant-specific data theo locale chung.

### 23.5. Checklist formatting và accessibility

- [ ] Count/Decimal/Instant/Money/Measurement là typed domain values.
- [ ] Không parse `"1.234,56"` như JSON number ở backend.
- [ ] Fractional plural được xử lý theo formatter phù hợp, không `.toInt()`.
- [ ] Các số bằng nhau nhưng cách hiển thị 1/1.0 có policy/CLDR handling rõ nếu domain yêu cầu.
- [ ] Ordinal rules được test độc lập cardinal.
- [ ] Thời gian lấy instant/timezone phù hợp business, không suy từ language.
- [ ] Currency từ nguồn có quyền, không đổi khi user chọn locale mới.
- [ ] Record IDs giữ leading zeros và original bytes.
- [ ] RTL sentence chứa LTR IDs có isolation/markup an toàn.
- [ ] Bidi controls/untrusted Unicode được xử lý theo output context.
- [ ] Không mirror barcode, QR, ảnh hoặc logo sai.
- [ ] Fonts có glyph/shaping cho Cyrillic/Arabic/Japanese/Vietnamese.
- [ ] TalkBack/VoiceOver nói đủ count/meaning/units và action.
- [ ] Text expansion/large font không cắt destructive warnings.

### 23.6. Checklist bảo toàn dữ liệu và security

- [ ] SurveyTrail 28/28 records sau locale switch/app update/process death.
- [ ] **7/7 original photos** bền trước canonical server ACK.
- [ ] `OP-SURV-034-1` giữ stable ID qua retry/locale changes.
- [ ] Local saved không tự thành server ACKED khi đổi copy.
- [ ] Các HTTP 503/timeout/lost ACK không xóa originals.
- [ ] TECH-B không xem/upload dữ liệu TECH-A bằng B token.
- [ ] Language/copy cache không bị trộn data user/tenant.
- [ ] Ảnh gốc không nằm trong translation cache có thể evict.
- [ ] Privacy/permission text không làm sai ý thu thập dữ liệu.
- [ ] Screen snapshots/TMS chỉ dùng dữ liệu synthetic, không log tokens/customer images.
- [ ] Không dùng translated strings để điều khiển authz/cleanup/retention.
- [ ] Khi user rút optional analytics consent, business upload vẫn hoạt động.
- [ ] Fail P0 hoặc critical semantic warning ⇒ **NO GO/incident**.

### 23.7. Checklist ký nhận release

- [ ] SurveyTrail có đúng **7 locales × 120 keys = 840 cells** trong scope.
- [ ] Critical **7×18 =126 cells**, yêu cầu **126/126 approved**.
- [ ] Missing 3 ru-RU +2 ar-EG được phân loại/rà soát.
- [ ] Critical `pending_originals_delete_warning` ar-EG đã được linguist/domain approval trước public.
- [ ] `PLU-01..PLU-64` có expected/actual/status/evidence.
- [ ] `GRM-01..GRM-16` được owner ký trên đúng app/catalog revision.
- [ ] Native reviewers cho Russian, Polish, Arabic và locale còn lại được chỉ định.
- [ ] Android/iOS final signed artifacts đã được QA với target versions.
- [ ] Backend renderer/CLDR/schema versions được ghi vào release notes nội bộ.
- [ ] Store/localization/privacy/permission sources không bị đồng nhất sai.
- [ ] Noncritical fallback có policy/owner/deadline; không giả approved.
- [ ] Incident on-call, kill switch/corrected copy và hotfix plans rõ.
- [ ] Nếu test thiếu evidence ghi **BLOCKED**, không invent PASS.

### 23.8. Bảng quyết định nhanh

| Dấu hiệu | Phản ứng |
| --- | --- |
| ru-RU 11 vào one | Kiểm CLDR/rule tự viết, test 11/21 |
| pl-PL 21 vào one | Không reuse Russian plural logic |
| ar-EG 0/2/11 hiện English | Kiểm catalog/category/fallback/native review |
| Android lộ %1$d | Kiểm formatArg và resource syntax |
| iOS catalog thiếu dual | Sửa variation + native/VoiceOver QA |
| ICU nested parser crash | Quarantine catalog, kiểm dialect/AST |
| Câu đảo thứ tự gây sai tên/giờ | Typed positional/named params |
| ID SURV-034 hiển thị đảo trong RTL | Bidi isolation và native QA |
| 1.234,56 gửi backend sai | Typed numeric/storage, locale display only |
| UI báo synced khi no ACK | Critical semantic FAIL/NO GO |
| Locale change làm mất ảnh | **P0 NO GO**, tách caches/data |
| Critical 125/126 | **NO GO**, dù total 835/840 |
| No signed build/native review | **BLOCKED** |
| Noncritical copy thiếu, approved fallback | Có thể CONDITIONAL GO theo policy |

### 23.9. Mẫu release dossier một trang

~~~text
PRODUCT / BUILDS:
  product, Android applicationId/versionCode:
  iOS Bundle ID/CFBundleVersion:
  app binary hash, source revision, target OS versions:

MESSAGE CONTRACT:
  source and target locales:
  cardinal/ordinal/exact/select definitions:
  key registry, typed parameter schema and revision:
  Android plural XML/Compose and iOS Catalog/stringsdict:
  ICU backend dialect/CLDR/runtime versions:
  critical key list and fallback policy:
  source/target linguistic + domain approvals:

EVIDENCE:
  plural categories and boundary-count matrix:
  RTL/Bidi, accessibility and font expansion screenshots:
  parsing/formatting/escape and cache compatibility:
  offline records/original photos and canonical server ACK:
  tenant security, privacy and consent negative tests:
  PLU-01..PLU-64 actual results and artifact IDs:
  GRM-01..GRM-16 approvals:
  GO / CONDITIONAL GO / NO GO / BLOCKED:
  owner, time and supporting evidence:
~~~

**Không có bằng chứng chạy thật thì ghi NOT_RUN/BLOCKED**; một dự án thật không được trình các số của SurveyTrail/StockBeacon như dữ liệu đã xuất từ CI hoặc Store.

## 24. Tài liệu chính thức và kết luận kỹ thuật

### 24.1. Unicode CLDR và quy tắc plural

Nguồn bắt đầu kiểm:

- [Unicode CLDR — Plural Rules](https://cldr.unicode.org/index/cldr-spec/plural-rules) — cardinal/ordinal rule design, minimal pairs, category definitions.
- [Unicode CLDR supplemental plural rules charts](https://unicode-org.github.io/cldr-staging/charts/latest/supplemental/language_plural_rules.html) — tham khảo categories theo locale/CLDR version.
- [Unicode Technical Standard #35](https://www.unicode.org/reports/tr35/) — locale data, plural operands, formatters theo standard version.
- [Unicode Technical Standard #35: Numbers](https://www.unicode.org/reports/tr35/tr35-numbers.html) — number/plural data semantics.
- [Unicode Bidirectional Algorithm UAX #9](https://www.unicode.org/reports/tr9/) — RTL/LTR, isolation và bidirectional text.
- [IETF RFC 5646 / BCP 47](https://www.rfc-editor.org/rfc/rfc5646) — language/script/region identifiers.

**Không** giả mọi OS đã cập nhật CLDR latest. Khi test khác bảng minh họa, kiểm runtime OS/toolchain/ICU/CLDR version và message type thực thay vì sửa câu theo một phiên bản online khác.

### 24.2. ICU MessageFormat

- [ICU User Guide — Formatting Messages](https://unicode-org.github.io/icu/userguide/format_parse/messages/) — MessageFormat, plural, select, escaping/quoting, arguments.
- [ICU Project](https://icu.unicode.org/) — các thư viện i18n/formatting và cập nhật version.
- [Unicode CLDR — Translation Guide](https://cldr.unicode.org/translation) — context, plural examples và localization data.

**Kiểm dialect đang dùng:** ICU MessageFormat 1, các đề xuất/triển khai MessageFormat 2, Java `java.text.MessageFormat`, Android Resources và iOS catalogs **không mặc nhiên tương thích cú pháp**. Nếu backend/mobile dùng library khác, cần test parser/exporter cụ thể.

### 24.3. Android

- [Android Developers — String resources](https://developer.android.com/guide/topics/resources/string-resource) — `<string>`, `<plurals>`, formatting và quantity strings.
- [Android Developers — Localization](https://developer.android.com/guide/topics/resources/localization) — l10n resources và configuration.
- [Android Developers — Providing resources](https://developer.android.com/guide/topics/resources/providing-resources) — qualifiers/resource resolution.
- [Android Developers — App languages](https://developer.android.com/guide/topics/resources/app-languages) — per-app language policy/OS support.
- [Android Developers — Pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales) — expansion và RTL pseudo testing.
- [Android Developers — Compose resources](https://developer.android.com/develop/ui/compose/resources) — đọc strings/plurals/drawables với Compose.
- [Android Developers — BidiFormatter](https://developer.android.com/reference/android/text/BidiFormatter) — xử lý text direction.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — background tasks không đảm bảo tức thì.

Kiểm `minSdk/targetSdk, Android Gradle Plugin, AndroidX/Compose`, locale config và actual device behavior trước khi chép API vào app. Các example resources trong bài không là bản dịch production đã được duyệt.

### 24.4. Apple

- [Apple Developer — Localizing and varying text with a string catalog](https://developer.apple.com/documentation/xcode/localizing-and-varying-text-with-a-string-catalog) — String Catalog và variations.
- [Apple Developer — Localizing your app](https://developer.apple.com/documentation/xcode/localizing-your-app) — Xcode localization/workflow.
- [Apple Developer — LocalizedStringResource](https://developer.apple.com/documentation/foundation/localizedstringresource) — Foundation localized resource.
- [Apple Developer — SwiftUI Text](https://developer.apple.com/documentation/swiftui/text) — UI text/interpolation.
- [Apple Developer — Foundation Locale](https://developer.apple.com/documentation/foundation/locale) — locale representation/formatting.
- [Apple Developer — NumberFormatter](https://developer.apple.com/documentation/foundation/numberformatter) — format numbers/currency.
- [Apple Developer — DateFormatter](https://developer.apple.com/documentation/foundation/dateformatter) — dates/timezones.
- [Apple Developer — Internationalization and localization](https://developer.apple.com/localization/) — tổng quan.
- [Apple Developer — Accessibility](https://developer.apple.com/accessibility/) — VoiceOver/a11y considerations.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — background scheduling limitations.

Kiểm phiên bản Xcode, Swift/iOS deployment target, String Catalog extraction/variation editor và compiled bundle. Các UI snippets không chứng minh đã chạy compiler hoặc có approval từ Apple.

### 24.5. Các vấn đề cần xác minh theo phiên bản

| Hạng mục | Lý do |
| --- | --- |
| CLDR cardinal/ordinal rules | Dữ liệu locale có thể thay đổi theo release |
| Android XML plural parsing | Resource merging, format args, SDK tool versions |
| Compose pluralStringResource | Dependency/API availability và runtime resource config |
| iOS String Catalog variations | Xcode version, target membership, catalog migration |
| Legacy .stringsdict | Foundation format spec, bundle placement |
| ICU MessageFormat parser | Dialect, escaping, offset, nested branches |
| Locale selection | Per-app language overrides/OS preference order |
| Arabic Bidi/VoiceOver/TalkBack | Actual Unicode/font/screen-reader behavior |
| Backend messages | Contract versions, cache, consent, authorization |
| Release safety | Original file retention, offline pending, ACK semantics |

Đây là **điểm bắt đầu tra cứu chính thức**, không phải nguồn đã được xác minh trực tuyến ở thời điểm biên soạn. Không dùng thông tin tổng quát để khẳng định mọi version Android/iOS đều có cùng parser/CLDR/rules.

### 24.6. Tóm tắt luồng xử lý đúng

~~~mermaid
flowchart TD
    B["Canonical business state and typed values"] --> K["Stable message key + parameter schema"]
    K --> L["Resolved language/locale and approved catalog"]
    L --> R["Android/iOS/ICU renderer with CLDR plural rules"]
    R --> F["Locale-aware numeric/date/unit format + Bidi safety"]
    F --> UI["Visual text and accessible announcement"]
    UI --> QA["Plural boundaries + native/domain QA"]
    QA --> G{"All critical and data/security gates PASS?"}
    G -->|No| STOP["NO GO / BLOCKED / incident if already public"]
    G -->|Yes| GO["Eligible for controlled release"]
~~~

Trong sơ đồ, **business data không được suy từ localized text trở lại**. Renderers chỉ tạo nội dung hiển thị; backend data ledger, canonical ACK, authz và retention policy mới xác định hành động được phép.

### 24.7. Tóm tắt một phút

| Việc phải nhớ | Quy tắc |
| --- | --- |
| Số nhiều | CLDR/runtime theo locale, không English `count==1` |
| Số thứ tự | Ordinal khác cardinal |
| 0 | Exact-0 UX branch khác plural `zero` |
| Tham số | Typed, named/positional, có thể reorder |
| Câu | Dịch trọn câu, không nối mảnh |
| Android | `<plurals>` + quantity + formatArgs |
| iOS | String Catalog variations hoặc validated `.stringsdict` |
| ICU | Parser riêng, kiểm dialect/offset/nested selectors |
| RTL | Isolate ID và kiểm native/a11y |
| Data | Typed count/instant/currency/opaque ID, không parse UI text |
| Offline | Giữ originals đến canonical ACK, locale switch chỉ rerender |
| Release | Critical approval + QA + security/data gates |

### 24.8. Kết luận

**Ghi nhớ:** Xử lý số nhiều và tham số trong ứng dụng di động là **bài toán ngữ pháp kết hợp với contract dữ liệu**. Với count 21, tiếng Nga có thể chọn category khác tiếng Ba Lan; tiếng Ả Rập có dạng dual và các nhóm zero/one/two/few/many/other; tiếng Việt và tiếng Nhật vẫn cần câu tự nhiên dù nhiều count cùng vào other. **Cardinal, ordinal và exact-zero** không thể thay thế cho nhau. Android `getQuantityString()`, iOS String Catalog/`.stringsdict` và ICU MessageFormat phải dùng **đúng parser/resource/format args** và cho phép translator **đảo tham số trong một câu hoàn chỉnh**. Giá trị số, ngày, tiền, mã biên bản và trạng thái upload vẫn phải là **typed business data**, không được suy ngược từ câu bản địa hóa. Bản dịch quan trọng phải có native/domain approval, test 0/1/2/3/11/21/100, RTL/a11y và tương thích offline/old clients. **Một UI đúng ngữ pháp nhưng báo “đã đồng bộ” khi chưa ACK hoặc làm mất ảnh gốc khi đổi ngôn ngữ vẫn là hệ thống sai và không đủ điều kiện phát hành.**
