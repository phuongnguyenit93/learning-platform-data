# Kiểm thử nhập liệu dài, ký tự Unicode và dữ liệu không hợp lệ

Ứng dụng di động thường được thử với vài dòng văn bản dễ đoán: “Công việc 1”, “Nguyễn Văn A” hoặc một địa chỉ email ngắn. Trong thực tế, người dùng có thể dán một đoạn dài hàng chục nghìn ký tự, nhập tiếng Việt bằng bộ gõ đang ở trạng thái ghép dấu, đặt emoji có nhiều thành phần vào tiêu đề, nhập chữ Ả Rập hoặc Nhật, chèn xuống dòng từ ứng dụng khác, hay gửi dữ liệu không hợp lệ do phiên bản ứng dụng cũ hoặc kết nối mạng trả về. Nếu chỉ kiểm thử chuỗi ASCII bình thường, ứng dụng có thể **cắt đôi emoji**, **đếm sai độ dài**, **mất dấu tiếng Việt**, **đóng băng khi dán văn bản dài**, **lưu sai dữ liệu** hoặc **hiển thị lỗi không thể tiếp cận**.

Bài thuộc chương **Biểu mẫu và nhập liệu** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, bao quát thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, dùng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Trọng tâm ở đây là **kiểm thử đầu vào theo hợp đồng dữ liệu**, không phải chỉ đặt một thuộc tính `maxLength` rồi coi biểu mẫu đã an toàn.

**Nguyên tắc:** một đầu vào phải được đánh giá ở nhiều tầng: **thao tác gõ/dán → trạng thái đang chỉnh sửa → chuẩn hóa và validation khi gửi → repository/database → API/backend → khôi phục và hiển thị**. Cùng một chuỗi cần có kết quả nhất quán giữa Android và iOS, nhưng cách framework biểu diễn chuỗi và xử lý IME có thể khác nhau.

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

1. Phân biệt **byte UTF-8**, **code unit UTF-16**, **Unicode scalar/code point** và **extended grapheme cluster** (cụm ký tự người dùng thường cảm nhận như một ký tự).
2. Thiết kế một **hợp đồng dữ liệu có giới hạn rõ** cho text field và multiline input, bao gồm khoảng trắng, xuống dòng, Unicode normalization, chuỗi trống và ký tự điều khiển.
3. Viết validation Kotlin/Android và Swift/iOS không làm vỡ emoji hoặc mất dấu, đồng thời hiểu giới hạn của từng API đếm ký tự.
4. Kiểm thử thao tác **nhập, dán, xóa, undo/redo, nhập bằng IME đang ghép dấu**, kiểm tra selection/caret và trạng thái UI.
5. Kiểm thử dữ liệu không hợp lệ từ **UI, deep link, local storage và backend**, kể cả dữ liệu quá dài hoặc encoding sai.
6. Bảo vệ trải nghiệm offline và vòng đời màn hình: không mất nháp khi xoay, chuyển nền, quyền bị từ chối hoặc ghi thất bại.
7. Thiết kế ma trận test với input cụ thể, expected/actual, bằng chứng và tiêu chí PASS/FAIL/BLOCKED.

## 2. Tình huống xuyên suốt và hợp đồng nhập liệu

Ứng dụng ví dụ **Nhật ký công việc** có biểu mẫu tạo/sửa:

| Trường | Mục đích | Quy tắc ví dụ của bài |
|---|---|---|
| **Tên công việc** | Hiển thị trên danh sách, bắt buộc | 1–80 **extended grapheme clusters** sau khi cắt khoảng trắng ASCII ở hai đầu và chuẩn hóa NFC; phải có ít nhất một chữ cái Unicode hoặc chữ số thập phân; không cho ký tự điều khiển |
| **Ghi chú** | Văn bản nhiều dòng, không bắt buộc | 0–4.000 extended grapheme clusters; chuyển CRLF/CR thành LF, chuẩn hóa NFC; cho phép LF và Tab, từ chối các control C0/C1 khác |
| **Mã công việc** | ID do repository/server cấp | Không cho người dùng tự sửa; khi nhận từ bên ngoài, parse bằng schema ID riêng, không áp quy tắc “văn bản tự do” |
| **Trạng thái đồng bộ** | Hiển thị nghiệp vụ | Không nhận từ text field; chỉ repository/backend cập nhật theo giao dịch |

**Giới hạn bảo vệ tài nguyên bổ sung của ví dụ:**

- Input thô của **Tên công việc** tối đa **4.096 byte UTF-8**.
- Input thô của **Ghi chú** tối đa **262.144 byte UTF-8** (256 KiB).
- Với dữ liệu không hợp lệ về encoding, **không âm thầm biến thành nội dung đã lưu** rồi tuyên bố hợp lệ.
- Nếu ô đang trong quá trình ghép ký tự bằng IME, **không tự cắt chuỗi sau mỗi lần gõ**; xác thực tại thời điểm gửi và phản hồi bằng lỗi có nghĩa.
- Sau khi hợp lệ, dữ liệu được **lưu với NFC** theo hợp đồng ví dụ; nếu một sản phẩm có yêu cầu lưu nguyên văn (chữ ký, tài liệu pháp lý, password), **không áp chính sách này máy móc**.

Đây là **đặc tả dùng riêng cho bài tập**, không phải giới hạn mặc định của Android, iOS hay chuẩn Unicode. Dự án thật phải chốt giới hạn với backend, UX, database và yêu cầu nghiệp vụ; một bên đếm code unit còn bên kia đếm grapheme sẽ gây lỗi ở ranh giới 80.

### Dữ liệu mẫu dùng trong kiểm thử

| ID | Tên mẫu | Ghi chú |
|---|---|---|
| `CV-101` | Gọi khách hàng | “Hẹn trao đổi vào thứ Sáu.” |
| `CV-102` | Gửi báo cáo 📄 | Nội dung nhiều dòng bằng tiếng Việt |
| `CV-103` | Kiểm tra thiết bị 👩‍👩‍👧‍👦 | Lưu offline, chờ đồng bộ |

Emoji trong CV-103 là một **chuỗi gồm nhiều code point**; không được tự rút gọn hoặc cắt theo số code unit mà không xác định ranh giới grapheme.

## 3. Vì sao “80 ký tự” là một mô tả chưa đủ?

Unicode có nhiều cách đo độ dài một chuỗi:

| Đơn vị | Ý nghĩa | Ví dụ API |
|---|---|---|
| **Byte UTF-8** | Số byte truyền/lưu khi mã hóa UTF-8 | Kotlin: `toByteArray(Charsets.UTF_8).size`; Swift: `utf8.count` |
| **Code unit UTF-16** | Số đơn vị 16-bit của chuỗi UTF-16 | Kotlin/JVM: `String.length`; Swift: `utf16.count` |
| **Unicode code point / scalar** | Giá trị Unicode trừ vùng surrogate theo định nghĩa scalar | Kotlin/JVM: `codePointCount(...)`; Swift: `unicodeScalars.count` |
| **Extended grapheme cluster** | Một cụm hiển thị hoặc thao tác như một “ký tự” theo quy tắc phân đoạn Unicode | Swift: `String.count`; Android: ICU character BreakIterator, với phiên bản phù hợp |

**Không đồng nhất code point với grapheme.** Một chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc nhiều code point ghép dấu. Một emoji gia đình là nhiều emoji kết nối bằng U+200D (zero-width joiner), nhưng thường được người dùng nhìn thấy như một ký tự.

### 3.1. Bảng quan sát cụ thể

| Chuỗi | Grapheme (thông thường) | Code point | UTF-16 units | UTF-8 bytes |
|---|---:|---:|---:|---:|
| `A` | 1 | 1 | 1 | 1 |
| `á` (U+00E1, NFC) | 1 | 1 | 1 | 2 |
| `a◌́`, thực tế `a\u0301` (a + U+0301) | 1 | 2 | 2 | 3 |
| `ớ` (U+1EDB, NFC) | 1 | 1 | 1 | 3 |
| `🙂` | 1 | 1 | 2 | 4 |
| `🇻🇳` | 1 | 2 | 4 | 8 |
| `👩‍👩‍👧‍👦` | 1 | 7 | 11 | 25 |

Hàng biểu diễn a + dấu ghép được hiển thị bằng các ký tự văn bản `a\u0301` để người học có thể tạo input chính xác; cách font render phụ thuộc hệ thống. Những con số cho emoji gia đình/flag áp dụng theo quy tắc grapheme của Unicode hiện đại; **phiên bản bộ phân đoạn Unicode/ICU và cách hiển thị có thể khác theo hệ điều hành**. Vì thế một hợp đồng cross-platform cần chốt cách phân đoạn hoặc kiểm thử tương thích bằng bộ dữ liệu chuẩn trên các phiên bản thực tế.

Ví dụ trong Kotlin:

```kotlin
val emoji = "🙂"
println(emoji.length)                                  // 2 UTF-16 units
println(emoji.codePointCount(0, emoji.length))         // 1 code point
println(emoji.toByteArray(Charsets.UTF_8).size)         // 4 bytes

val splitAccent = "a\u0301" // a + combining acute accent
println(splitAccent.length)                             // 2 UTF-16 units
println(splitAccent.codePointCount(0, splitAccent.length)) // 2
```

Với Swift:

```swift
let emoji = "🙂"
print(emoji.count)                  // 1 Character/grapheme
print(emoji.unicodeScalars.count)   // 1 scalar
print(emoji.utf16.count)            // 2 UTF-16 units
print(emoji.utf8.count)             // 4 bytes

let splitAccent = "a\u{0301}"
print(splitAccent.count)            // 1 grapheme
print(splitAccent.unicodeScalars.count) // 2 scalars
```

**Bài học thiết kế:** nếu backend khai báo giới hạn “80 characters”, phải hỏi “80 theo đơn vị nào?”. Cơ sở dữ liệu cũng có thể giới hạn theo **byte**, **code point** hoặc **character** theo quy tắc riêng. Không viết giới hạn ở UI là 80 rồi tin chắc backend sẽ luôn chấp nhận.

## 4. Unicode normalization: cùng chữ nhìn thấy, biểu diễn khác nhau

Unicode có các dạng chuẩn hóa, trong đó **NFC** thường ghép các tổ hợp tương đương canonical thành dạng dựng sẵn khi có. Ví dụ:

```text
"á"               = U+00E1 (dạng dựng sẵn)
"a" + "◌́"         = U+0061 U+0301 (dạng decomposed)

NFC("a\u0301") -> "á"    (trong trường hợp này)
```

Trong tiếng Việt, các chữ như “ớ”, “ắ”, “ậ” có thể được gửi bằng dạng dựng sẵn hoặc bằng chữ gốc + dấu ghép. Nếu hệ thống so sánh chuỗi theo byte mà không có chính sách, người dùng có thể nhìn hai chuỗi giống nhau nhưng thao tác tìm kiếm/dedupe trả kết quả khác.

### 4.1. Chọn chính sách nhất quán

Với **Tên công việc** và **Ghi chú** trong ví dụ:

1. Nhận raw text người dùng đang nhập mà **không chuẩn hóa mỗi phím gõ**.
2. Khi người dùng bấm Lưu, kiểm tra input không chứa chuỗi UTF-16 hỏng trên Android và chưa vượt giới hạn bảo vệ tài nguyên.
3. Cắt **chỉ** U+0020 (space), U+0009 (Tab), U+000A (LF), U+000D (CR) ở hai đầu của tên công việc.
4. Chuẩn hóa NFC cho text dùng trong bản ghi.
5. Đếm grapheme **sau khi chuẩn hóa** và áp giới hạn theo hợp đồng.
6. Sau khi ghi local thành công, UI báo “Đã lưu trên thiết bị”. Việc đồng bộ server là bước khác.

Ghi chú chuyển CRLF và CR về LF **trước NFC**; tên công việc không được có line break ở giữa. Những luật này phải được chạy **ở tầng nghiệp vụ/repository trước commit**, không chỉ trong một modifier hoặc thuộc tính giao diện.

### 4.2. Điều gì không nên tự động chuẩn hóa?

| Dữ liệu | Cảnh báo |
|---|---|
| **Password, OTP, khóa, chữ ký, token** | Không tự trim/NFC/lowercase nếu giao thức không quy định; thay đổi byte có thể làm sai xác thực |
| **ID, mã số, đường dẫn tài nguyên** | Dùng schema/allowlist riêng, không coi là nội dung Unicode tự do |
| **Mã file hoặc định danh backend** | Không sửa dấu, dạng chữ, khoảng trắng vì “đẹp hơn” nếu ID có tính chính xác byte |
| **Nội dung pháp lý hoặc cần lưu nguyên văn** | Cần chính sách preservation rõ; có thể lưu bản raw và bản chuẩn hóa riêng |
| **Text hiển thị/ghi chú thông thường** | Có thể NFC khi đã được chấp thuận; vẫn phải bảo đảm UX khi người dùng đang gõ |

**NFKC/NFKD** là dạng chuẩn hóa *compatibility*, có thể thay đổi cách biểu diễn một số ký tự mang tính phân biệt (ví dụ một số dạng chữ, ký tự tương thích). Không thay NFC bằng NFKC chỉ vì “muốn tất cả giống nhau”; phải có yêu cầu nghiệp vụ và test tương ứng.

## 5. Unicode khó: emoji, ZWJ, dấu tổ hợp và ký tự không nhìn thấy

### 5.1. Emoji không chỉ là một mã Unicode

Các chuỗi cần thử:

- Emoji đơn `🙂`.
- Emoji kèm biến thể/skin tone `👍🏽`.
- Flag `🇻🇳` tạo từ hai regional indicators.
- Chuỗi kết hợp bằng ZWJ `👩‍👩‍👧‍👦`.
- Dấu ghép tiếng Việt viết theo dạng NFD, ví dụ `a\u0301`, `o\u031B\u0301`.

Một hàm `substring(0, 80)` trên Kotlin/Java **có thể cắt ở giữa cặp surrogate hoặc cụm emoji**. Trong Swift, `String.prefix(80)` thao tác theo `Character`, gần với grapheme theo quy tắc Swift hiện hành, nhưng **cắt tự động trong lúc IME đang compose vẫn có thể làm mất trải nghiệm nhập**. Bài này ưu tiên **giữ nguyên raw draft** và báo lỗi ở thời điểm Lưu thay vì cắt ngay.

### 5.2. Ký tự khoảng trắng và ký tự “vô hình”

Không phải mọi thứ trông như khoảng trắng là U+0020:

| Nhóm | Ví dụ | Điều cần xác định |
|---|---|---|
| ASCII whitespace | Space, Tab, LF, CR | Trường nào cho phép? Có trim đầu/cuối không? |
| Unicode whitespace | NBSP U+00A0, em space U+2003 | Có được giữ như nội dung hay cấm theo nghiệp vụ? |
| Zero-width format | U+200B, U+200D | Không xóa tùy tiện vì ZWJ còn dùng tạo emoji |
| Bidi controls | Một số ký tự điều khiển hướng chữ | Có thể gây nhầm lẫn hiển thị; phân biệt text tự do và ID |
| Control C0/C1 | NUL U+0000, Backspace U+0008, DEL U+007F | Thông thường không nên lưu trong tiêu đề; note phải có chính sách riêng |

Trong hợp đồng của bài, **tên công việc phải chứa ít nhất một chữ cái Unicode hoặc chữ số thập phân**, vì vậy chuỗi chỉ có NBSP, zero-width spaces hoặc dấu ghép rời không được chấp nhận. Đây là **quyết định nghiệp vụ**: nếu sản phẩm muốn cho phép tiêu đề chỉ gồm emoji/punctuation thì phải sửa đặc tả và test cùng lúc, không lén thay kết quả expected.

Đối với văn bản có chữ Ả Rập/Do Thái và số Latin, không được tự xóa các mã định dạng một cách mù quáng rồi cho rằng đã hỗ trợ RTL. Cần kiểm tra **bidi rendering**, thứ tự con trỏ, selection, đọc bằng screen reader và khả năng hiển thị ID trong câu. Với định danh kỹ thuật thì dùng allowlist hẹp; với nội dung tự do thì dùng UI xử lý text/bidi an toàn.

### 5.3. Surrogate không ghép cặp và encoding hỏng

Trong JVM/Android, `String` sử dụng các đơn vị UTF-16. Một chuỗi có thể chứa **high surrogate hoặc low surrogate đơn lẻ**, chẳng hạn dữ liệu hỏng từ adapter, file nhập hoặc test. Đây **không phải Unicode scalar hợp lệ**. Khi chuyển sang UTF-8, một encoder có thể thay thế ký tự hỏng, làm thay đổi dữ liệu mà UI không nêu lỗi.

Swift `String` cung cấp mô hình chuỗi Unicode hợp lệ; khi đọc byte không hợp lệ từ mạng/file, phải chọn chiến lược decode:

- **Strict:** từ chối payload UTF-8 hỏng và trả lỗi có nghĩa.
- **Lossy/replacement:** thay byte hỏng bằng U+FFFD theo một chính sách đã công bố, không âm thầm coi nó là dữ liệu nguyên bản của người dùng.

**Không để chỉ một nền tảng từ chối còn nền tảng kia tự sửa rồi lưu khác nội dung** nếu API cần kết quả nhất quán.

## 6. Kiểm thử nhập liệu dài: giới hạn, chi phí và trạng thái

Độ dài tối đa có **ít nhất hai mục đích khác nhau**:

1. **Giới hạn nghiệp vụ:** tên 1–80 grapheme, ghi chú 0–4.000 grapheme.
2. **Giới hạn bảo vệ tài nguyên:** input raw quá lớn phải từ chối sớm để tránh vòng phân tích Unicode không cần thiết, bộ nhớ tăng đột biến hoặc request quá tải.

Chỉ thử 80 và 81 chưa đủ. Nên tạo bộ điểm biên: **0, 1, 79, 80, 81**, cùng 4.000/4.001 cho ghi chú; thêm chuỗi **rất nhiều byte nhưng ít grapheme** (ví dụ một chữ có hàng nghìn dấu ghép), **rất nhiều emoji**, và dữ liệu dán từ clipboard.

### 6.1. Những đường nhập khác nhau

| Đường nhập | Rủi ro | Kiểm thử |
|---|---|---|
| Gõ từ từ | Đếm lỗi theo mỗi ký tự, mất caret | Gõ đến đúng ngưỡng và vượt ngưỡng |
| Dán clipboard | Một sự kiện thêm hàng nghìn ký tự | Dán đoạn vừa quá giới hạn và đoạn rất lớn |
| IME đang ghép dấu | Chuỗi tạm chưa phải văn bản cuối | Nhập tiếng Việt có dấu và chuyển caret |
| Autocorrect/đề xuất | Framework thay một đoạn text | Thử hoàn tác/chấp nhận gợi ý |
| Drag/drop text | Nhập lượng lớn ngoài bàn phím, nếu nền tảng hỗ trợ | Giữ state và kiểm tra dung lượng |
| Điền từ accessibility/voice dictation | Text được chèn theo cách khác | Kết quả validation giống với gõ/dán |
| Khôi phục bản nháp | Data cũ dài hơn giới hạn phiên bản mới | Không crash, có thông báo xử lý rõ |
| API/import/database | Bỏ qua validation ở UI | Backend và repository phải validate lại |

### 6.2. Không “tối ưu” bằng cắt trong mỗi lần render

**Phản ví dụ Kotlin:**

```kotlin
// Không nên làm như một chính sách Unicode chung:
title = newText.take(80) // take(80) theo UTF-16 Char, không theo grapheme.
```

**Phản ví dụ về xử lý IME:**

```kotlin
// Không nên biến mọi lần onValueChange thành một lần "sửa" Unicode:
onValueChange = { value ->
    title = java.text.Normalizer.normalize(
        value,
        java.text.Normalizer.Form.NFC
    ).take(80)
}
```

Các cách này có thể khiến caret nhảy, composing range bị mất hoặc một emoji bị chia. Nếu UI cần đếm số ký tự khi gõ, nên **hiển thị bộ đếm tham khảo** (và thông báo lỗi khi vượt) thay vì cố sửa chuỗi trong lúc người dùng đang nhập. Dùng các API text field/IME đúng nền tảng; đừng tạo một TextWatcher hoặc observer tự phát lại thay đổi liên tục.

### 6.3. Kịch bản hiệu năng

Với một tệp ghi chú có hàng chục nghìn ký tự, hãy xác định trước:

- Thời gian paste đến khi UI phản hồi.
- Thời gian validation trước khi hiển thị lỗi.
- Bộ nhớ/GC và khả năng scroll/di chuyển caret.
- Có gây ANR trên Android hoặc làm treo main thread trên iOS không?
- Có tạo bản sao toàn bộ chuỗi hoặc chạy regex quá tốn kém ở mỗi recomposition/`body` không?

**Không tự đưa 1 triệu emoji vào form production** để “thử độ bền”. Thực hiện stress test trong môi trường kiểm soát, có giới hạn dữ liệu, thiết bị thử và quy trình dừng nếu hiệu năng bất thường. Đừng dùng một giá trị thời gian “chuẩn chung cho mọi máy”; đặt ngân sách hiệu năng riêng và đo trên thiết bị mục tiêu.

## 7. Android: bộ đếm grapheme theo ICU và giới hạn phiên bản

Trên Android, `String.length` là **số UTF-16 code units** chứ không phải grapheme. Với các API Android có ICU tích hợp (`android.icu.text.BreakIterator` từ API 24), có thể dùng character boundary iterator để phân đoạn văn bản:

```kotlin
import android.icu.text.BreakIterator
import java.util.Locale

fun graphemeCount(text: String): Int {
    val iterator = BreakIterator.getCharacterInstance(Locale.ROOT)
    iterator.setText(text)
    var count = 0
    iterator.first()
    while (iterator.next() != BreakIterator.DONE) {
        count++
    }
    return count
}
```

**Quan trọng:** thuật toán grapheme của ICU phụ thuộc phiên bản Unicode/ICU trên Android OS; những quy tắc mới cho emoji có thể chưa hiện diện trên thiết bị cũ. Hàm này minh họa cách **đếm theo ranh giới ký tự của ICU**, không phải bằng chứng mọi Android/iOS/backend đều cho cùng kết quả ở mọi phiên bản. Nếu sản phẩm cần kết quả tuyệt đối cho nhiều OS đời cũ, cần một thư viện phân đoạn có phiên bản cố định hoặc một giao thức rõ ràng giữa client và server; làm test hồi quy với dữ liệu Unicode dùng trong sản phẩm.

`java.text.BreakIterator` trên JVM/Android cũng có hành vi phụ thuộc implementation/version; không mặc định nó xử lý mọi chuỗi emoji ZWJ hiện đại giống Swift. Nếu minSdk thấp hơn mức hỗ trợ `android.icu`, cần thư viện hoặc chiến lược tương thích khác.

### 7.1. Kiểm tra input UTF-16 bị hỏng

Ví dụ Kotlin không ghi chuỗi có surrogate không ghép cặp:

```kotlin
fun hasUnpairedSurrogate(text: String): Boolean {
    var index = 0
    while (index < text.length) {
        val current = text[index]
        if (Character.isHighSurrogate(current)) {
            if (index + 1 >= text.length ||
                !Character.isLowSurrogate(text[index + 1])
            ) {
                return true
            }
            index += 2
        } else {
            if (Character.isLowSurrogate(current)) return true
            index++
        }
    }
    return false
}
```

Thử với `"\uD83D"` (high surrogate đơn lẻ) và `"\uDE42"` (low surrogate đơn lẻ) trong unit test. Hai chuỗi này **không phải emoji hợp lệ** dù có thể được hiển thị thành ký tự thay thế ở một số thành phần.

### 7.2. Phát hiện control và nội dung “chỉ vô hình”

```kotlin
fun hasDisallowedControl(
    text: String,
    allowNoteLineBreaks: Boolean
): Boolean = text.any { character ->
    Character.isISOControl(character) &&
        !(allowNoteLineBreaks &&
            (character == '\n' || character == '\t'))
}

fun hasLetterOrDecimalDigit(text: String): Boolean =
    text.codePoints().anyMatch { codePoint ->
        Character.isLetter(codePoint) ||
            Character.getType(codePoint) == Character.DECIMAL_DIGIT_NUMBER.toInt()
    }
```

Kiểm tra có chữ cái/chữ số thập phân là **quy định ví dụ** cho tên công việc. Nó cho phép tiếng Việt, CJK và nhiều script khác; nó không làm “sạch” dữ liệu tùy ý. Với một ô chỉ nhập mã nội bộ/identifier, dùng **schema riêng** (chẳng hạn allowlist ASCII) thay vì tái sử dụng quy tắc tên hiển thị.

## 8. Android: hàm validation ở tầng nghiệp vụ

Một hàm validation nên trả **dữ liệu đã chuẩn bị** hoặc **lỗi cụ thể theo trường**, để UI và repository dùng thống nhất. Đừng chỉ trả `true/false` rồi buộc mọi màn hình tự đoán nguyên nhân.

```kotlin
import java.text.Normalizer

sealed class TaskInputResult {
    data class Accepted(
        val title: String,
        val note: String
    ) : TaskInputResult()

    data class Rejected(
        val titleError: String? = null,
        val noteError: String? = null
    ) : TaskInputResult()
}

private const val TITLE_RAW_MAX_BYTES = 4096
private const val NOTE_RAW_MAX_BYTES = 262144

private fun prepareTitle(raw: String): Pair<String?, String?> {
    if (hasUnpairedSurrogate(raw)) {
        return null to "Tên chứa chuỗi Unicode không hợp lệ"
    }
    if (raw.toByteArray(Charsets.UTF_8).size > TITLE_RAW_MAX_BYTES) {
        return null to "Tên có dữ liệu đầu vào quá lớn"
    }

    val trimmed = raw.trim(' ', '\t', '\r', '\n')
    val normalized = Normalizer.normalize(trimmed, Normalizer.Form.NFC)
    if (hasDisallowedControl(normalized, allowNoteLineBreaks = false)) {
        return null to "Tên không được chứa ký tự điều khiển"
    }
    if (!hasLetterOrDecimalDigit(normalized)) {
        return null to "Tên phải có ít nhất một chữ cái hoặc chữ số"
    }
    if (graphemeCount(normalized) !in 1..80) {
        return null to "Tên cần từ 1 đến 80 ký tự hiển thị"
    }
    return normalized to null
}

private fun prepareNote(raw: String): Pair<String?, String?> {
    if (hasUnpairedSurrogate(raw)) {
        return null to "Ghi chú chứa chuỗi Unicode không hợp lệ"
    }
    if (raw.toByteArray(Charsets.UTF_8).size > NOTE_RAW_MAX_BYTES) {
        return null to "Ghi chú có dữ liệu đầu vào quá lớn"
    }

    val withLf = raw.replace("\r\n", "\n").replace('\r', '\n')
    val normalized = Normalizer.normalize(withLf, Normalizer.Form.NFC)
    if (hasDisallowedControl(normalized, allowNoteLineBreaks = true)) {
        return null to "Ghi chú chứa ký tự điều khiển không được hỗ trợ"
    }
    if (graphemeCount(normalized) > 4000) {
        return null to "Ghi chú tối đa 4.000 ký tự hiển thị"
    }
    return normalized to null
}

fun validateTaskInput(titleRaw: String, noteRaw: String): TaskInputResult {
    val (title, titleError) = prepareTitle(titleRaw)
    val (note, noteError) = prepareNote(noteRaw)
    return if (titleError == null && noteError == null) {
        TaskInputResult.Accepted(
            title = requireNotNull(title),
            note = requireNotNull(note)
        )
    } else {
        TaskInputResult.Rejected(titleError, noteError)
    }
}
```

**Phạm vi và yêu cầu tích hợp:**

- Cần ghép mã `graphemeCount`, `hasUnpairedSurrogate`, `hasDisallowedControl`, `hasLetterOrDecimalDigit` ở các mục trước, với imports và module phù hợp.
- Chỉ chạy trên Android API có `android.icu` hoặc dùng implementation phù hợp minSdk. `Normalizer.normalize(..., NFC)` dùng chuẩn hóa canonical, không phải bộ lọc bảo mật chung.
- Với dữ liệu cực lớn, tạo `ByteArray` để đếm byte cũng tốn tài nguyên. Ở tầng tiếp nhận dữ liệu, **giới hạn kích thước request/payload trước khi decode** và tránh cấp phát vô hạn. Ngưỡng ở ví dụ giúp validation có giới hạn nhưng không thay thế an toàn của HTTP/parser/database.
- `requireNotNull` ở nhánh Accepted chỉ hợp lệ vì các hàm prepare **luôn trả giá trị khác null khi error null**; đây là invariant cần giữ khi refactor.
- Lưu ở repository phải sử dụng kết quả `Accepted` thay vì tự chuyển về raw text. Có thể cần giữ raw draft riêng để user sửa sau khi báo lỗi.
- Với string 81 grapheme nhưng ít byte, lỗi nghiệp vụ là “quá 80”; với raw string vài nghìn dấu ghép vượt ngưỡng byte, lỗi kích thước có thể xuất hiện trước lỗi grapheme. Thứ tự này **đã được đặc tả**, cần kiểm thử và phản hồi rõ.

### 8.1. Unit test biên của Android

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TaskInputValidationTest {
    @Test
    fun titleAt80GraphemesIsAccepted() {
        val result = validateTaskInput("a".repeat(80), "")
        assertTrue(result is TaskInputResult.Accepted)
    }

    @Test
    fun titleAt81GraphemesIsRejected() {
        val result = validateTaskInput("a".repeat(81), "")
        assertTrue(result is TaskInputResult.Rejected)
    }

    @Test
    fun decomposedVietnameseIsNormalized() {
        val result = validateTaskInput("a\u0301", "")
        assertTrue(result is TaskInputResult.Accepted)
        assertEquals("á", (result as TaskInputResult.Accepted).title)
    }

    @Test
    fun nulInNoteIsRejected() {
        val result = validateTaskInput("Gọi khách hàng", "Dòng 1\u0000Dòng 2")
        assertTrue(result is TaskInputResult.Rejected)
    }

    @Test
    fun noteLineEndingsBecomeLf() {
        val result = validateTaskInput("Gọi khách hàng", "A\r\nB\rC")
        assertTrue(result is TaskInputResult.Accepted)
        assertEquals("A\nB\nC", (result as TaskInputResult.Accepted).note)
    }

    @Test
    fun loneSurrogateIsRejected() {
        val result = validateTaskInput("\uD83D", "")
        assertTrue(result is TaskInputResult.Rejected)
    }
}
```

Vì `graphemeCount` trong ví dụ dùng `android.icu`, các unit test này nên chạy bằng **instrumented test trên Android** hoặc môi trường test có ICU/Android runtime tương thích. Một JVM local unit test thuần không có Android framework có thể gặp lỗi mock/stub; có thể tách bộ phân đoạn thành interface rồi cung cấp implementation ICU tương thích cho test. **Không gọi một test “đã chạy” chỉ vì đoạn JUnit đã được viết ra.**

## 9. Android Compose: lưu raw draft, không phá IME

Trong Compose, state của text field nên phản ánh **input đang chỉnh sửa**, còn validation và chuẩn hóa dùng **bản sao khi người dùng gửi**. Đừng đặt một hàm tốn thời gian trong composable body để phân tích toàn bộ văn bản hàng nghìn lần khi framework recomposition.

### 9.1. Form Compose minh họa

```kotlin
@Composable
fun TaskForm(
    isSaving: Boolean,
    serverOrSaveError: String?,
    onSave: (title: String, note: String) -> Unit
) {
    var titleRaw by rememberSaveable { mutableStateOf("") }
    var noteRaw by rememberSaveable { mutableStateOf("") }
    var titleError by remember { mutableStateOf<String?>(null) }
    var noteError by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            "Tạo công việc",
            style = MaterialTheme.typography.titleLarge
        )

        OutlinedTextField(
            value = titleRaw,
            onValueChange = { changed ->
                titleRaw = changed  // Không take(80), không NFC mỗi lần gõ.
                titleError = null
            },
            label = { Text("Tên công việc") },
            isError = titleError != null,
            supportingText = {
                titleError?.let { Text(it) }
            },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = noteRaw,
            onValueChange = { changed ->
                noteRaw = changed
                noteError = null
            },
            label = { Text("Ghi chú") },
            isError = noteError != null,
            supportingText = {
                noteError?.let { Text(it) }
            },
            minLines = 3,
            maxLines = 8,
            modifier = Modifier.fillMaxWidth()
        )

        serverOrSaveError?.let {
            Text("Không lưu được: " + it)
        }

        Button(
            enabled = !isSaving,
            onClick = {
                when (val result = validateTaskInput(titleRaw, noteRaw)) {
                    is TaskInputResult.Accepted ->
                        onSave(result.title, result.note)
                    is TaskInputResult.Rejected -> {
                        titleError = result.titleError
                        noteError = result.noteError
                    }
                }
            }
        ) {
            Text(if (isSaving) "Đang lưu..." else "Lưu công việc")
        }
    }
}
```

Ví dụ dùng Compose Material, Foundation và `rememberSaveable`; cần imports và dependency theo phiên bản thực tế. Mô hình này **không triển khai repository**: callback `onSave` chuyển dữ liệu đã hợp lệ đến owner/use case. Owner phải có cơ chế chống gửi trùng, cập nhật `isSaving` và chỉ điều hướng hoặc thông báo “Đã lưu trên thiết bị” **sau khi giao dịch local hoàn tất**.

**Cần chỉnh cho sản phẩm thật:**

- Giới hạn raw input ngay tại lớp tiếp nhận trước khi một chuỗi quá lớn chiếm bộ nhớ, theo chính sách thống nhất với validation. Không tự sửa text trong IME composition một cách phá selection.
- Giữ error theo field và khiến TalkBack có thể tìm/đọc lỗi; việc Text hiển thị **không bảo đảm** screen reader tự nói lỗi ngay khi submit.
- Khi nhập dở rồi có dữ liệu cập nhật từ repository, không ghi đè bản nháp nếu user chưa chọn “Khôi phục từ server”.
- Với form sửa nhiều công việc, key state theo **ID công việc** và xác định cách khôi phục qua điều hướng. `rememberSaveable` không phải kho lưu bản nháp dài hạn hoặc dữ liệu đã commit.
- Text field hiển thị nội dung từ keyboard/IME; với trường có logic selection phức tạp, dùng API text editing phù hợp (ví dụ `TextFieldValue`/state-based text field trên phiên bản Compose hỗ trợ) để quản lý selection và composing ranges, không tự ghép substring.

### 9.2. Một bộ đếm ký tự không được cản nhập

Nếu UX cần cho biết còn bao nhiêu ký tự:

1. Dùng bộ đếm theo **cùng thuật toán grapheme** đã chốt với backend.
2. Không chạy thuật toán nặng với input vài trăm KiB trên main thread **sau từng ký tự**; đặt giới hạn/tối ưu và đo hiệu năng.
3. Nếu IME đang compose, đừng coi mọi thay đổi tạm thời là vi phạm cần cắt ngay.
4. Hiển thị lỗi theo field khi quá ngưỡng; không báo lỗi quá dài mỗi khi cursor di chuyển mà text không đổi.
5. Nếu có bộ đếm accessibility, tránh live region đọc từng số làm gián đoạn thao tác gõ.

## 10. Android Views: `EditText`, InputFilter và TextWatcher

Với màn hình XML dùng `EditText`, thuộc tính `android:maxLength` hoặc `InputFilter.LengthFilter` giới hạn số **UTF-16 code units** theo hợp đồng API, **không phải extended grapheme clusters**. Một emoji có thể dùng hai code units; family emoji có nhiều đơn vị hơn. Do đó đặt maxLength=80 không đồng nghĩa cho phép 80 emoji hoặc 80 cụm dấu tổ hợp.

**Cảnh báo:** các implementation `LengthFilter` hiện đại có logic tránh tách một surrogate pair ở biên trong một số trường hợp, nhưng **không nên suy rộng thành bảo vệ mọi grapheme ZWJ/combining sequence**. Hãy chọn cơ chế validation nghiệp vụ đúng thay vì tin thuộc tính XML giải quyết toàn bộ Unicode.

### 10.1. Lỗi thường gặp với TextWatcher

```kotlin
// PHẢN VÍ DỤ: sửa nội dung liên tục trong afterTextChanged.
override fun afterTextChanged(s: Editable?) {
    editText.setText(s.toString().take(80))
}
```

Cách này có thể làm con trỏ nhảy về vị trí bất ngờ, gây callback lặp, xóa selection hoặc sửa nội dung IME đang compose. Nếu cần sửa text có chủ đích, phải quản lý reentrancy, selection và composing span, đồng thời được UX chấp thuận. **Phương án mặc định:** chỉ phản hồi lỗi/đếm đúng đơn vị và validation tại thời điểm submit.

### 10.2. Bàn phím không phải cơ chế bảo mật

`inputType="number"` hay `keyboardType` chỉ gợi ý cách nhập; người dùng vẫn có thể dán dữ liệu khác hoặc client giả gửi API trực tiếp. Trường ngày/giờ/số có thể dùng picker hoặc bàn phím chuyên biệt nhưng **repository và server vẫn phải parse/validate** theo schema.

Đừng lấy `InputFilter` hoặc `TextWatcher` làm validator duy nhất: các nguồn nhập khác như import file, dữ liệu khôi phục hoặc network **không nhất thiết đi qua EditText**.

## 11. Swift: `Character` và validation với Foundation

Swift `String.count` đếm các `Character` theo grapheme segmentation của Swift hiện hành. Nó phù hợp với hợp đồng ví dụ hơn `NSString.length`, nhưng kết quả cần được đối chiếu với Android ICU/backend ở những Unicode phiên bản khác nhau.

### 11.1. Các helper kiểm tra

```swift
import Foundation

enum TaskFormResult: Equatable {
    case accepted(title: String, note: String)
    case rejected(titleError: String?, noteError: String?)
}

private let asciiTrimSet = CharacterSet(charactersIn: " \t\r\n")
private let titleRawMaxBytes = 4096
private let noteRawMaxBytes = 262144

private func hasDisallowedControl(
    _ text: String,
    allowNoteLineBreaks: Bool
) -> Bool {
    text.unicodeScalars.contains { scalar in
        let value = scalar.value
        let isControl = value <= 0x1F || (0x7F...0x9F).contains(value)
        let allowedInNote =
            allowNoteLineBreaks && (value == 0x0A || value == 0x09)
        return isControl && !allowedInNote
    }
}

private func hasLetterOrDecimalDigit(_ text: String) -> Bool {
    text.unicodeScalars.contains { scalar in
        CharacterSet.letters.contains(scalar) ||
            CharacterSet.decimalDigits.contains(scalar)
    }
}

private func prepareTitle(_ raw: String) -> (String?, String?) {
    guard raw.utf8.count <= titleRawMaxBytes else {
        return (nil, "Tên có dữ liệu đầu vào quá lớn")
    }
    let trimmed = raw.trimmingCharacters(in: asciiTrimSet)
    let normalized = trimmed.precomposedStringWithCanonicalMapping
    if hasDisallowedControl(normalized, allowNoteLineBreaks: false) {
        return (nil, "Tên không được chứa ký tự điều khiển")
    }
    if !hasLetterOrDecimalDigit(normalized) {
        return (nil, "Tên phải có ít nhất một chữ cái hoặc chữ số")
    }
    guard (1...80).contains(normalized.count) else {
        return (nil, "Tên cần từ 1 đến 80 ký tự hiển thị")
    }
    return (normalized, nil)
}

private func prepareNote(_ raw: String) -> (String?, String?) {
    guard raw.utf8.count <= noteRawMaxBytes else {
        return (nil, "Ghi chú có dữ liệu đầu vào quá lớn")
    }
    let withLf = raw
        .replacingOccurrences(of: "\r\n", with: "\n")
        .replacingOccurrences(of: "\r", with: "\n")
    let normalized = withLf.precomposedStringWithCanonicalMapping
    if hasDisallowedControl(normalized, allowNoteLineBreaks: true) {
        return (nil, "Ghi chú chứa ký tự điều khiển không được hỗ trợ")
    }
    if normalized.count > 4000 {
        return (nil, "Ghi chú tối đa 4.000 ký tự hiển thị")
    }
    return (normalized, nil)
}

func validateTaskInput(titleRaw: String, noteRaw: String) -> TaskFormResult {
    let (title, titleError) = prepareTitle(titleRaw)
    let (note, noteError) = prepareNote(noteRaw)
    if titleError == nil, noteError == nil,
       let title, let note {
        return .accepted(title: title, note: note)
    }
    return .rejected(titleError: titleError, noteError: noteError)
}
```

Swift String hợp lệ đã quản lý Unicode scalar; **đoạn này không triển khai kiểm tra dữ liệu UTF-8 bị hỏng ở tầng network**. Với payload từ file/API, cần decode UTF-8 strict **trước khi** gọi validation. Nếu một decoder thay byte hỏng bằng U+FFFD thì phải ghi đó là chính sách sửa dữ liệu, không im lặng chấp nhận là dữ liệu gốc.

**Điều kiện tương thích:** cú pháp `if let title, let note` dùng shorthand optional binding ở các phiên bản Swift hỗ trợ. Dự án có Swift toolchain cũ cần viết `if let title = title, let note = note`. Những nội dung như capitalization, email, số thập phân hoặc URL cần validator **theo từng field**, không dùng `hasLetterOrDecimalDigit` của tên công việc.

### 11.2. Một ví dụ decode UTF-8 strict

```swift
import Foundation

func decodeStrictUtf8(_ bytes: Data) -> String? {
    String(data: bytes, encoding: .utf8)  // nil nếu dữ liệu không hợp lệ
}

// Đừng mặc định dùng String(decoding: bytes, as: UTF8.self)
// nếu hợp đồng yêu cầu từ chối thay vì thay byte hỏng bằng U+FFFD.
```

Ở Android, cũng cần chọn decoder có chính sách rõ (ví dụ decoder UTF-8 với `CodingErrorAction.REPORT` khi API hỗ trợ) thay vì luôn để replacement mặc định. Khi dữ liệu được truyền qua JSON/HTTP, còn phải kiểm tra size limit, schema và error response trước khi đưa vào màn hình.

## 12. SwiftUI và UIKit: form không phá selection khi nhập Unicode

### 12.1. SwiftUI lưu raw draft, validate khi Lưu

```swift
import SwiftUI

struct TaskEditorView: View {
    let isSaving: Bool
    let saveError: String?
    let onSave: (String, String) -> Void

    @State private var titleRaw = ""
    @State private var noteRaw = ""
    @State private var titleError: String?
    @State private var noteError: String?
    @FocusState private var titleFocused: Bool

    var body: some View {
        Form {
            Section("Thông tin công việc") {
                TextField("Tên công việc", text: $titleRaw)
                    .focused($titleFocused)
                    .accessibilityIdentifier("taskTitle")
                if let titleError {
                    Text(titleError)
                        .foregroundStyle(.red)
                        .accessibilityIdentifier("titleError")
                }

                TextEditor(text: $noteRaw)
                    .frame(minHeight: 120)
                    .accessibilityLabel("Ghi chú")
                    .accessibilityIdentifier("taskNote")
                if let noteError {
                    Text(noteError)
                        .foregroundStyle(.red)
                }
            }

            Section {
                if let saveError {
                    Text("Không lưu được: " + saveError)
                }
                Button(isSaving ? "Đang lưu..." : "Lưu công việc") {
                    switch validateTaskInput(
                        titleRaw: titleRaw,
                        noteRaw: noteRaw
                    ) {
                    case .accepted(let title, let note):
                        onSave(title, note)
                    case .rejected(let tError, let nError):
                        titleError = tError
                        noteError = nError
                        if tError != nil { titleFocused = true }
                    }
                }
                .disabled(isSaving)
                .accessibilityIdentifier("saveTask")
            }
        }
        .navigationTitle("Tạo công việc")
    }
}
```

Đây là form minh họa dùng SwiftUI, `@State` và `@FocusState`; cần deployment target và phiên bản SwiftUI hỗ trợ. Code này **không tự ghi dữ liệu**. `onSave` phải đi vào một owner/repository có trạng thái Saving/Success/Failure, bảo đảm không lưu trùng và không báo thành công giả. Trạng thái lỗi sau khi user sửa có thể được xóa phù hợp theo UX; ví dụ cố ý giữ lỗi cho đến submit tiếp để người học quan sát.

**IME và Unicode:** không gọi `String.prefix(80)` hoặc NFC trên `titleRaw` trong `onChange` ở mỗi phím, vì có thể tác động tới nhập tiếng Việt, tiếng Nhật, emoji và caret. Khi ứng dụng cần giới hạn cứng trong lúc gõ, cần xử lý **marked text/composing state** và selection đúng framework, với test trên bàn phím thật.

### 12.2. UIKit và `markedTextRange`

Với `UITextField`/`UITextView`, bộ gõ có thể đang giữ **marked text** trong quá trình người dùng chọn chữ hoặc ghép dấu. Nếu code tự cắt ngay trong `shouldChangeCharactersIn`, cần xác định trạng thái marked text và không phá phần đang compose.

```swift
import UIKit

final class TaskInputDelegate: NSObject, UITextFieldDelegate {
    func textField(
        _ textField: UITextField,
        shouldChangeCharactersIn range: NSRange,
        replacementString string: String
    ) -> Bool {
        // Để UIKit/IME cập nhật văn bản, validate khi submit.
        // Không cắt String theo NSRange với offset của Swift Character.
        return true
    }
}
```

Trong UIKit, `NSRange`/`NSString` thường biểu diễn vị trí theo UTF-16. Không dùng `String.index(_:offsetBy:)` với offset từ `NSRange.location` một cách máy móc: một emoji có thể chiếm hai UTF-16 units. Nếu phải thao tác range:

```swift
func replacingText(
    in original: String,
    nsRange: NSRange,
    with replacement: String
) -> String? {
    guard let range = Range(nsRange, in: original) else {
        return nil
    }
    var result = original
    result.replaceSubrange(range, with: replacement)
    return result
}
```

Hàm trên xử lý chuyển NSRange sang Swift Range hợp lệ theo cơ chế Foundation; với range nằm trong một vùng mà chuỗi/selection thay đổi không còn hợp lệ, trả `nil` thay vì dùng offset sai. **Vẫn cần test với emoji, dấu ghép và IME marked text** trước khi triển khai một input mask phức tạp.

## 13. Đặc tả đúng nhưng UI phải hiển thị lỗi tốt

Một validator đúng mà người dùng không biết sửa gì vẫn là biểu mẫu kém. Ví dụ:

| Lỗi | Thông điệp hữu ích | Tránh |
|---|---|---|
| Tên rỗng hoặc chỉ khoảng trắng | “Nhập tên công việc có chữ hoặc số.” | “Invalid input” không ngữ cảnh |
| Tên 81 grapheme | “Tên tối đa 80 ký tự hiển thị.” | “Error 400” |
| Ghi chú quá dài | “Ghi chú tối đa 4.000 ký tự hiển thị.” | Cắt mất nội dung mà không thông báo |
| Dữ liệu chứa NUL/control | “Văn bản có ký tự không được hỗ trợ; vui lòng bỏ ký tự đặc biệt không hiển thị.” | Xóa hết text |
| Payload thô quá lớn | “Nội dung dán quá lớn; hãy rút gọn trước khi lưu.” | Treo app rồi tự đóng |
| Backend từ chối do quy tắc khác | Thông báo chính xác từ schema server hoặc lỗi chung an toàn | Tự chèn “Đã lưu” dù server/local báo lỗi |

### Accessibility cho thông báo lỗi

- **Android TalkBack:** text field có label; lỗi text gần trường và semantics có nghĩa; khi bấm Lưu có thể đưa keyboard focus tới trường lỗi, nhưng **keyboard focus không đồng nghĩa accessibility focus**. Test lời đọc thật.
- **iOS VoiceOver:** `TextField` có nhãn rõ, lỗi không chỉ dùng màu đỏ. `@FocusState` điều khiển input focus; cần kiểm tra cách VoiceOver tiếp nhận lỗi.
- **Cả hai:** không live-announce bộ đếm ký tự sau **mỗi** lần gõ, tránh ngắt screen reader liên tục. Thông báo “Đã lưu trên thiết bị” và “Đã đồng bộ” phải phân biệt.
- Khi form cuộn với bàn phím mở, trường lỗi và nút Lưu vẫn phải tiếp cận được, kể cả cỡ chữ lớn hoặc màn hình nhỏ.

Nếu người dùng gõ một chuỗi tiếng Việt dài rồi validation thất bại, **giữ nguyên bản nháp** để họ sửa. Xóa hết nội dung hoặc đưa focus về màn hình khác trái với yêu cầu bảo toàn dữ liệu.

## 14. Các dạng dữ liệu không hợp lệ ngoài Unicode

Không phải tất cả lỗi có thể giải quyết bằng `trim` hoặc `regex`:

| Trường/nguồn | Dữ liệu xấu ví dụ | Quy tắc đúng |
|---|---|---|
| Mã định danh | `../../secret`, `CV-103/../../x` | Parser allowlist và xác thực quyền phía server; không ghép vào path tùy ý |
| Số lượng | `99999999999999999999`, `1,2,3`, số âm ngoài phạm vi | Parse an toàn, kiểm tra overflow, miền giá trị và locale |
| Ngày/giờ | Ngày không tồn tại, DST ambiguity, chuỗi sai timezone | Dùng date/time API, chọn timezone và policy |
| URL | Sai scheme, host giả, query không mong muốn | Kiểm tra URI theo allowlist và authorization |
| Đường dẫn file | Ký tự điều khiển, tên đặc biệt | Dùng filename do app quản lý, lưu content URI/URL an toàn |
| HTML/Markdown | Input chứa thẻ hoặc cú pháp điều khiển | Render/escape phù hợp ngữ cảnh, không coi text tự do là markup tin cậy |
| SQL | `'); DROP TABLE tasks;--` | Parameterized query/Room/SQL binding; không nối chuỗi SQL |
| API JSON | Thiếu field, sai kiểu, số quá lớn, text ngoài schema | Validation ở ranh giới decode và backend; không tin UI |
| Local database cũ | Trường null/giá trị vượt limit sau nâng cấp | Migration/schema validation và luồng sửa dữ liệu |

Một dấu nháy đơn trong tên “Khách hàng O'Brien” **là input hợp lệ** nếu quy tắc tên cho phép. Không chặn dấu nháy hoặc các ký tự Unicode thay cho việc dùng query parameter an toàn. Tương tự, chuỗi trông giống SQL injection **không tự thực thi** nếu được lưu/đọc như dữ liệu bằng câu lệnh có tham số.

### 14.1. Ví dụ phân biệt schema ID và text tự do

```kotlin
// Ví dụ schema ID nhận từ deep link/backend, KHÔNG dùng cho tiêu đề tự do.
private val taskIdPattern = Regex("^[A-Z0-9-]{1,32}$")

fun parseTaskId(value: String): String? =
    value.takeIf { taskIdPattern.matches(it) }
```

Đừng biến regex của ID thành regex cho tên người, ghi chú, tiếng Việt hoặc tiêu đề công việc. Đồng thời, một ID đúng regex chỉ chứng minh **đúng cú pháp**, không phải người dùng có quyền xem tài nguyên đó.

## 15. Lưu trữ, API và offline: kiểm thử vòng đời của text

Trong ứng dụng di động, validation không kết thúc khi nút Lưu được bấm:

```mermaid
flowchart TD
    RAW["Gõ/dán/IME tạo raw draft"] --> CHECK["Validation + NFC theo hợp đồng"]
    CHECK -->|Sai| ERR["Giữ raw draft + lỗi theo field"]
    CHECK -->|Đúng| LOCAL["Repository commit database local"]
    LOCAL -->|Lỗi| ERR2["Giữ draft, hiển thị lỗi ghi"]
    LOCAL -->|Thành công| SAVED["Đã lưu trên thiết bị"]
    SAVED --> QUEUE["Pending sync nếu có backend"]
    QUEUE --> SERVER["Backend validate + authorize + xử lý"]
    SERVER -->|ACK| SYNCED["Đã đồng bộ"]
    SERVER -->|4xx/5xx/offline| RETRY["Giữ bản local, retry theo policy"]
```

### 15.1. Cùng một rule ở ba lớp

| Lớp | Trách nhiệm | Không nên làm |
|---|---|---|
| **UI** | Cho người dùng nhập, hiển thị lỗi, giữ caret/selection, hỗ trợ accessibility | Cắt mù Unicode hoặc tin UI là ranh giới an toàn duy nhất |
| **Repository/use case** | Validation theo schema, chuẩn hóa, transaction, xử lý lỗi local | Ghi raw chưa kiểm tra chỉ vì API UI đã validate |
| **Server/API** | Kiểm tra size/encoding/schema/authorization và dữ liệu đồng bộ | Tin một client không thể bị sửa; giới hạn khác mà không công bố |

Nếu backend trả lỗi schema (ví dụ HTTP 422 trong API có dùng semantics này) hoặc payload quá lớn (ví dụ HTTP 413), client cần diễn giải thành lỗi có thể xử lý, giữ nội dung local và chỉ đánh dấu sync khi backend xác nhận. Mã HTTP và cấu trúc lỗi thực tế do hợp đồng API định nghĩa; không tự gán mọi backend sử dụng chính xác 413/422.

### 15.2. Cross-platform và phiên bản Unicode

Một test quan trọng: Android và iOS gửi **cùng byte UTF-8 của dữ liệu hợp lệ đã chuẩn hóa** cho một số fixture như “ắ”, “a + dấu ghép”, emoji ZWJ và CJK. Nếu Android ICU phiên bản cũ đếm một emoji khác với Swift version mới, việc client từ chối/trình bày có thể khác nhau.

Các chiến lược khả dĩ:

1. **Chốt thư viện Unicode segmentation/version thống nhất** giữa client và backend (nếu nghiệp vụ yêu cầu bit-for-bit).
2. Coi kiểm tra độ dài client là **gợi ý UX**, còn backend là nguồn quyết định, nhưng phải thông báo lỗi server rõ và không cắt dữ liệu.
3. Thay quy định thành đơn vị khác **nếu được chấp thuận** (ví dụ byte sau NFC) và chỉnh đồng bộ UI/test; không âm thầm đổi nghĩa của “80 ký tự”.

Không khẳng định “Unicode thì tất cả nền tảng đếm giống nhau” khi chưa kiểm thử các phiên bản thực tế.

### 15.3. Lưu nháp và process death

Trạng thái nhập có thể nằm trong `rememberSaveable`/ViewModel/`@State` trong phiên UI. Nhưng nếu người dùng cần khôi phục nháp sau process death, nền tảng **không bảo đảm callback cleanup cuối sẽ chạy**. Cần có cơ chế lưu nháp bền vững theo chính sách và bảo vệ quyền riêng tư; phân biệt:

- **Raw draft:** văn bản người dùng đang sửa, có thể chưa hợp lệ.
- **Validated content:** bản đã chuẩn hóa, đủ điều kiện commit.
- **Committed local data:** dữ liệu thật đã ghi thành công.
- **Synced data:** backend đã xác nhận.

Khi user hủy lưu hoặc đổi tài khoản, cần xử lý nháp theo chính sách bảo mật, không tự đưa nội dung của tài khoản cũ sang tài khoản mới chỉ vì text field được restore.

## 16. Chiến lược tạo test data có thể lặp

Dữ liệu Unicode phải được tạo **theo code point/escape rõ** để người khác tái hiện. Copy/paste bằng mắt dễ vô tình chuyển NFC ↔ NFD hoặc thay emoji variant.

### 16.1. Các fixture cốt lõi

| Mã fixture | Input | Vì sao cần? |
|---|---|---|
| `TEXT-A` | `"a".repeat(80)` | Đúng biên tiêu đề |
| `TEXT-B` | `"a".repeat(81)` | Vượt biên 1 grapheme |
| `TEXT-C` | `"a\u0301"` | Một grapheme, hai code point trước NFC |
| `TEXT-D` | `"o\u031B\u0301"` | Chữ Việt tổ hợp nhiều dấu |
| `TEXT-E` | `"🙂"`, `"👍🏽"` | Emoji supplementary/skin tone |
| `TEXT-F` | `"👩‍👩‍👧‍👦"` | Emoji ZWJ nhiều thành phần |
| `TEXT-G` | `"🇻🇳"` | Flag gồm hai regional indicators |
| `TEXT-H` | `"A\r\nB\rC"` | Chính sách chuẩn hóa xuống dòng của note |
| `TEXT-I` | `"A\u0000B"` | NUL bị từ chối |
| `TEXT-J` | `"\uD83D"` trên Kotlin | High surrogate đơn lẻ |
| `TEXT-K` | Chuỗi 100.000 ký tự được tạo bằng code | Stress có kiểm soát |
| `TEXT-L` | `"مرحبا 123"` | RTL trộn chữ và số |
| `TEXT-M` | `"東京で点検する"` | CJK, không phụ thuộc khoảng trắng |
| `TEXT-N` | NBSP U+00A0 hoặc U+200B lặp lại | Nội dung vô hình, giới hạn ý nghĩa |

**Lưu ý:** đầu vào cho trường Tên phải có ít nhất một chữ cái/chữ số, nên các fixture chỉ gồm emoji hoặc dấu ghép rời **bị từ chối theo hợp đồng bài tập** dù emoji đó là một grapheme hợp lệ. Muốn kiểm tra **khả năng đếm** emoji, dùng kết hợp `"Ảnh " + emoji` hoặc test hàm phân đoạn riêng.

### 16.2. Kiểm tra fixture sau qua hệ thống

Với một input thử có dấu ghép, không chỉ chụp màn hình:

1. Ghi lại chuỗi thử dưới dạng escape code point hoặc dạng hex cho những chỗ quan trọng.
2. Validation trả Accepted/Rejected theo hợp đồng.
3. Dữ liệu local sau commit có NFC, đúng newline và đủ nội dung.
4. App đóng/mở lại: dữ liệu không biến đổi bất ngờ.
5. Nếu đồng bộ, server lưu và trả cùng nội dung theo chính sách encoding.
6. UI đọc lại, selection/IME và screen reader không bị lỗi.

Không ghi nội dung người dùng thật vào test logs; dùng dữ liệu tổng hợp.

## 17. Ma trận kiểm thử nhập liệu dài, Unicode và dữ liệu xấu

Các mã sau là **ca cần thực thi**, chưa phải kết quả. Quy ước `PASS` khi có bằng chứng thực nghiệm đúng expected, `FAIL` nếu đã chạy và sai, `BLOCKED` nếu thiếu môi trường/thiết bị, `N/A` nếu không thuộc phạm vi có giải thích.

| Mã | Input / thao tác | Expected theo hợp đồng | Mức kiểm thử |
|---|---|---|---|
| **INP-01** | Tên rỗng `""` | Rejected, có lỗi “cần tên” | Unit + UI |
| **INP-02** | Tên chỉ gồm space/Tab/newline ở hai đầu | Sau trim rỗng, Rejected | Unit |
| **INP-03** | Tên `"A"` | Accepted, 1 grapheme | Unit |
| **INP-04** | Tên `"a".repeat(79)` | Accepted, 79 | Unit |
| **INP-05** | Tên `"a".repeat(80)` | Accepted, 80 | Unit |
| **INP-06** | Tên `"a".repeat(81)` | Rejected, vượt 80 | Unit |
| **INP-07** | Ghi chú `"a".repeat(4000)` | Accepted | Unit |
| **INP-08** | Ghi chú `"a".repeat(4001)` | Rejected, vượt 4.000 | Unit |
| **INP-09** | Tên `"a\u0301"` | Accepted, lưu NFC thành `"á"` | Unit + local DB |
| **INP-10** | Tên `"o\u031B\u0301"` | Accepted, NFC thành chữ Việt tương ứng | Unit |
| **INP-11** | Tên `"Kiểm tra 🙂"` | Accepted; emoji không bị chia surrogate | Android/iOS UI |
| **INP-12** | Tên `"Ảnh 👩‍👩‍👧‍👦"` | Hiển thị không vỡ chuỗi; đếm theo grapheme của implementation đã chốt | Android/iOS device |
| **INP-13** | Tên `"Quốc kỳ 🇻🇳"` | Hiển thị, caret/delete không gây ký tự thay thế | UI/IME |
| **INP-14** | Tên gồm chỉ U+200B hoặc NBSP | Rejected do thiếu chữ/số có nghĩa | Unit |
| **INP-15** | Tên `"A\u0000B"` | Rejected, không lưu NUL | Unit + repository |
| **INP-16** | Ghi chú có U+0008 hoặc DEL | Rejected, nêu lỗi control | Unit |
| **INP-17** | Ghi chú `"A\r\nB\rC"` | Accepted; lưu `"A\nB\nC"` | Unit + DB |
| **INP-18** | Tên có newline ở **giữa** `"A\nB"` | Rejected, không xóa âm thầm | Unit |
| **INP-19** | Tên `"Gọi khách hàng"` kèm space ASCII hai đầu | Accepted; chỉ cắt các loại khoảng trắng ASCII được liệt kê trong hợp đồng | Unit |
| **INP-20** | Tên chứa chữ Ả Rập/CJK và số | Accepted theo chữ/số Unicode; layout bidi đúng | Unit + device |
| **INP-21** | Dữ liệu Kotlin có surrogate lẻ | Rejected trước mã hóa UTF-8 | Unit Android |
| **INP-22** | Payload UTF-8 sai từ file/API | Strict decoder từ chối; UI không báo đã lưu | Network/integration |
| **INP-23** | Tên raw vượt 4.096 byte | Rejected sớm dù số grapheme ít | Unit + boundary |
| **INP-24** | Ghi chú raw vượt 262.144 byte | Rejected sớm; app không treo | Unit + controlled perf |
| **INP-25** | Dán đoạn 81 grapheme rồi Undo/Redo | Raw draft còn nguyên cho sửa, không cắt hoặc vỡ selection | Device/IME |
| **INP-26** | Gõ tiếng Việt bằng IME đang ghép dấu | Không mất dấu/caret, validation sau submit đúng | Android/iOS thực tế |
| **INP-27** | Dán emoji ZWJ rồi xóa ở giữa/cuối | Không crash hoặc sinh ký tự hỏng do logic app tự cắt | Device/IME |
| **INP-28** | Lưu hợp lệ khi offline | Commit local thành công; hiển thị “Đã lưu trên thiết bị” | Integration |
| **INP-29** | Local write failure giữa lúc lưu | Giữ bản nháp, không báo Saved/Sync giả | Repository fake + UI |
| **INP-30** | Server trả lỗi schema/size | Bản local/pending không bị xóa; báo lỗi, retry theo policy | API integration |
| **INP-31** | ID nhận từ deep link chứa path traversal | Parser từ chối; không truy cập file qua raw path | Security/unit |
| **INP-32** | Tên có dấu nháy đơn/ký tự giống SQL | Được xử lý như text, database query dùng parameter | Repository/integration |
| **INP-33** | Xoay/chuyển nền khi đang nhập chuỗi dài | Bản nháp giữ theo yêu cầu; không ghi trùng | Lifecycle UI |
| **INP-34** | Bật TalkBack/VoiceOver, submit input lỗi | Có lời báo/đường tới trường lỗi, không chỉ viền đỏ | Accessibility manual |
| **INP-35** | So cùng fixture NFC/emoji trên Android, iOS, server | Chính sách Accepted/Rejected và bytes lưu đúng hợp đồng | Cross-platform |

**Không suy PASS từ đoạn mã mẫu.** Với `INP-12`/`INP-35`, nếu nền tảng dùng phiên bản Unicode khác nhau, ghi rõ version và kết quả thực; đây có thể là **lỗi hợp đồng hoặc điều kiện cần nâng cấp thư viện**, không nên âm thầm thay expected chỉ để bảng xanh.

### 17.1. Mẫu báo cáo kiểm thử

```text
Case: INP-12
App: [application/bundle ID, version, build thực tế]
Nền tảng: Android API [x] / iOS [y]
Thiết bị: [emulator/simulator/điện thoại thật]
IME/keyboard: [tên + phiên bản nếu có]
Unicode segmentation: [thư viện/Unicode hoặc OS version]
Input fixture: "Ảnh 👩‍👩‍👧‍👦" (có thể kèm code-point escape)
Precondition: form Tên công việc đang mở, repository test
Steps:
  1. Nhập hoặc dán fixture.
  2. Di chuyển caret, xóa và Undo.
  3. Lưu bản hợp lệ; mở lại sau khi đóng app.
Expected: không vỡ emoji; hợp đồng độ dài và dữ liệu lưu nhất quán.
Actual: [điền quan sát, log/ảnh đã làm sạch]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [đường dẫn bằng chứng trong môi trường test]
```

Không thu thập clipboard thật, mật khẩu, token, ảnh cá nhân hoặc nội dung ghi chú riêng tư để “test Unicode”. Với dữ liệu cần tái hiện, dùng fixture tổng hợp và log mã Unicode đã làm sạch.

## 18. Bài thực hành: bộ kiểm thử biểu mẫu Android/iOS

### Đề bài

Nhóm phát triển “Nhật ký công việc” có một form với hai trường: **Tên công việc** và **Ghi chú**. Hai nền tảng đã có bản UI gốc (Android Compose/Views và iOS SwiftUI/UIKit). Người dùng báo ba lỗi:

- Dán tên có emoji gia đình gần ngưỡng 80 khiến biểu tượng bị tách.
- Gõ tiếng Việt trên một bàn phím bên thứ ba làm dấu nhảy hoặc mất con trỏ.
- Ghi chú quá dài khi offline bị báo “Đã đồng bộ” dù backend chưa nhận bản ghi.

Bạn cần dùng **hợp đồng ở mục 2** để thiết kế kiểm thử và đề xuất sửa. Nếu project của bạn chỉ có một nền tảng, triển khai nền tảng đó và giải thích phần tương ứng ở nền tảng còn lại; **không báo đã kiểm thử iPhone nếu chỉ chạy Android**.

**Nhiệm vụ:**

1. Lập bảng độ dài của ít nhất bốn input `"A"`, `"a\u0301"`, `"🙂"`, `"👩‍👩‍👧‍👦"` theo grapheme, code point, UTF-16 và UTF-8.
2. Triển khai hàm validation nhận raw title/note và trả lỗi theo field; kiểm tra NFC/NFD, newline, NUL, surrogate/strict decode theo nền tảng.
3. Chạy ca biên 0, 1, 79, 80, 81 cho tiêu đề và 4.000, 4.001 cho ghi chú; phân biệt **giới hạn byte** và giới hạn grapheme.
4. Thêm ít nhất một test `a\u0301` và `o\u031B\u0301` chứng minh canonical normalization của tiếng Việt được xử lý nhất quán.
5. Kiểm tra IME đang ghép dấu, gõ nhanh, paste, Undo/Redo và di chuyển caret qua emoji; không sửa text bằng `take(80)`/`prefix(80)` trong mỗi lần gõ nếu làm hỏng composing.
6. Kiểm tra valid/invalid input của repository và server test double để chắc chắn không có đường ghi bỏ qua validation.
7. Thiết kế luồng offline: valid input được commit local; lỗi server không xóa bản local và không đổi trạng thái pending thành synced.
8. Bổ sung lỗi có text gần field; thử TalkBack/VoiceOver nếu sản phẩm hỗ trợ. Ghi rõ phương thức nhập và cỡ chữ.
9. Chọn ít nhất các ca `INP-01`, `INP-05`, `INP-06`, `INP-09`, `INP-12`, `INP-15`, `INP-17`, `INP-23`, `INP-26`, `INP-28`, `INP-34`, `INP-35` để thực hiện hoặc lập kế hoạch với trạng thái trung thực.
10. Nộp bảng expected/actual, thiết bị, OS, bàn phím/IME, phiên bản Unicode nếu biết, kết quả sau mở lại app và các rủi ro chưa kiểm chứng.

### Gợi ý tự đối chiếu

| Trường hợp | Kết quả theo hợp đồng bài |
|---|---|
| `"a".repeat(80)` | Accepted |
| `"a".repeat(81)` | Rejected do vượt 80 grapheme |
| `"a\u0301"` | Accepted; stored NFC `"á"` |
| `"Gửi báo cáo 🙂"` | Accepted nếu nằm trong giới hạn, emoji giữ nguyên |
| `"👩‍👩‍👧‍👦"` đơn độc | Rejected vì **không có chữ cái hoặc chữ số**, không phải vì emoji nhiều code unit |
| `"Ảnh 👩‍👩‍👧‍👦"` | Accepted nếu dưới ngưỡng byte/grapheme |
| Ghi chú `"A\r\nB"` | Accepted; stored `"A\nB"` |
| Tên có NUL | Rejected |
| Ghi chú có Tab | Accepted |
| Tên chỉ NBSP/U+200B | Rejected do thiếu chữ/số có nghĩa |
| Offline, local transaction thành công | “Đã lưu trên thiết bị”, pending sync nếu có |
| Server từ chối sync | Bản local vẫn còn, trạng thái chưa synced |

### Checklist nộp bài

- [ ] Đặc tả rõ **đơn vị đo độ dài** và giới hạn của mỗi field.
- [ ] Xử lý NFC/NFD, dấu tổ hợp, emoji supplementary, ZWJ và flag theo chính sách Unicode đã chọn.
- [ ] Không cắt chuỗi ở giữa surrogate/grapheme; không gây lỗi IME composing hoặc mất caret.
- [ ] Có giới hạn bảo vệ byte input thô và xử lý dữ liệu hỏng trước commit.
- [ ] Kiểm thử invalid control, newline, whitespace và ít nhất một trường hợp RTL/CJK.
- [ ] Gắn lỗi với đúng field, có text dễ hiểu cho TalkBack/VoiceOver.
- [ ] Repository/backend không tin UI là nơi validation duy nhất; query dữ liệu dùng parameter.
- [ ] Bản nháp không mất ngoài chính sách; dữ liệu local/synced được phân biệt.
- [ ] Có test boundary, test Unicode và test device/IME thực; ghi trung thực PASS/FAIL/BLOCKED.
- [ ] Không thu thập dữ liệu cá nhân thật hoặc secrets trong log/báo cáo.

### Câu hỏi tự kiểm tra

1. Vì sao `"🙂".length` trên Kotlin/JVM là 2, nhưng `"🙂".count` trên Swift là 1?
2. “80 ký tự” có thể mang ít nhất bốn ý nghĩa nào theo Unicode/encoding?
3. Vì sao `"a\u0301"` và `"á"` có thể giống nhau trên màn hình nhưng khác byte trước NFC?
4. Vì sao không nên chạy `take(80)` trong mỗi lần `onValueChange` của Android hoặc cắt `prefix(80)` lúc iOS IME đang đánh dấu văn bản?
5. Vì sao một emoji gia đình có thể là một grapheme nhưng nhiều UTF-16 code units? Tình huống nào khiến số grapheme khác nhau giữa OS cũ/mới?
6. Trong ví dụ, vì sao một tên chỉ có U+200B bị từ chối, dù không rỗng về mặt số code point?
7. Tại sao cùng dữ liệu không hợp lệ phải được từ chối cả khi đến từ import/API/database chứ không chỉ khi nhập bằng keyboard?
8. Vì sao thuộc tính `android:maxLength="80"` chưa đủ bảo đảm giới hạn 80 extended grapheme clusters?
9. Vì sao lỗi backend trả về sau khi local commit không được làm màn hình hiển thị “Đã đồng bộ”?
10. Khi một chuỗi từ clipboard chứa NUL, chuỗi RTL và emoji bị ghép sai, bạn cần lưu bằng chứng nào để tái hiện mà không ghi dữ liệu cá nhân?

**Kết luận:** kiểm thử biểu mẫu trên Android/iOS đòi hỏi nhiều hơn “rỗng hay không” và “dài hơn 80 hay không”. Cần **định nghĩa đơn vị đo ký tự**, chọn chính sách Unicode normalization, kiểm tra encoding và giới hạn byte, tôn trọng bộ gõ/selection, xử lý dữ liệu không hợp lệ ở repository/backend, rồi chứng minh dữ liệu còn nguyên qua offline, vòng đời và đồng bộ. Khi đặc tả cùng bộ fixture được chia sẻ giữa các nền tảng, các lỗi mất dấu, cắt emoji, treo khi dán và báo lưu sai trạng thái sẽ có cơ sở để phát hiện, tái hiện và sửa một cách có kiểm chứng.
