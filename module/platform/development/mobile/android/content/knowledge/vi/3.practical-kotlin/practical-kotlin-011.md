# Kiểm tra hàm chuẩn hóa tiêu đề bằng các trường hợp đầu vào cụ thể

## Mục tiêu bài học

Trong ứng dụng Android bằng **Kotlin và Jetpack Compose**, tiêu đề của ghi chú, công việc hoặc bài viết thường đi từ ô nhập liệu đến **ViewModel**, được lưu trong **Room** và có thể được đồng bộ qua **WorkManager**. Nếu đầu vào chứa nhiều khoảng trắng, tab hoặc xuống dòng, dữ liệu lưu trữ có thể thiếu nhất quán.

Bài **Kotlin thực hành** này tập trung vào **kiểm tra hàm chuẩn hóa tiêu đề bằng những cặp đầu vào và đầu ra rõ ràng**. Sau bài học, bạn có thể:

- Biến yêu cầu “làm sạch tiêu đề” thành một đặc tả có thể kiểm thử.
- Chọn ca thử cho chuỗi rỗng, khoảng trắng, tiếng Việt, Unicode, dấu câu và đầu vào đã hợp lệ.
- Viết **JUnit 4 unit test** cho một hàm Kotlin thuần chạy trên JVM, không cần thiết bị Android.
- Hiểu giới hạn của test với ví dụ cố định và bổ sung kiểm tra tính chất lặp lại ổn định.
- Áp dụng hàm trong luồng Compose → ViewModel → Repository → Room/WorkManager.

> **Giả định của bài:** Đề bài không đưa ra thuật toán chuẩn hóa cụ thể, nên phần dưới đây định nghĩa một **hợp đồng hành vi mẫu** cho hàm **normalizeTitle(rawTitle: String): String**. Trong dự án thực tế, hãy thống nhất yêu cầu sản phẩm trước khi chốt giá trị kỳ vọng. Không tự thay đổi kỳ vọng chỉ để làm cho test vượt qua.

## 1. Đặc tả hàm trước khi viết test

Định nghĩa hàm nhận một chuỗi Kotlin không nullable và trả về chuỗi mới sau khi chuẩn hóa theo đúng các bước:

1. **Unicode NFC:** chuyển những biểu diễn Unicode tương đương về dạng chuẩn kết hợp (*Normalization Form C*). Ví dụ, chữ **a** kèm dấu sắc kết hợp được chuẩn hóa thành **á** khi Unicode có ký tự ghép tương ứng.
2. **Gộp dấu trắng:** mỗi dãy liên tiếp gồm tab, xuống dòng, dấu cách ASCII thuộc nhóm **\s** của Java regex và các dấu cách Unicode thuộc nhóm **Zs** trở thành **một dấu cách thông thường**.
3. **Xóa dấu cách đầu và cuối:** sau bước gộp, bỏ dấu cách bao quanh tiêu đề.
4. **Giữ nội dung:** không đổi chữ hoa/thường, không bỏ dấu tiếng Việt, không xóa emoji, dấu câu hoặc chữ số.
5. **Đầu vào không có nội dung:** chuỗi rỗng hoặc chỉ có các ký tự trắng thuộc tập vừa định nghĩa trả về **chuỗi rỗng**.

Hàm này **không** thực hiện Title Case, chuyển thành slug, kiểm tra dữ liệu HTML, xác thực tài khoản hay quyết định có cho phép lưu một tiêu đề trống. Những trách nhiệm đó thuộc yêu cầu riêng.

Đặc tả hiện tại chưa xử lý các ký tự vô hình nằm ngoài **\s** và **Zs**, chẳng hạn zero-width space **U+200B**. Muốn thay đổi điều đó phải bổ sung yêu cầu và test riêng.

### Các ví dụ tối thiểu

| Đầu vào | Đầu ra kỳ vọng | Lý do |
|---|---|---|
| **"  Kotlin  "** | **"Kotlin"** | Bỏ khoảng trắng ở đầu và cuối |
| **"Jetpack    Compose"** | **"Jetpack Compose"** | Gộp bốn dấu cách thành một |
| **"KOTLIN"** | **"KOTLIN"** | Bảo toàn chữ hoa |
| **""** | **""** | Đầu vào rỗng trả rỗng |

Một tính chất quan trọng là **idempotence**: nếu gọi hàm hai lần trên kết quả, đầu ra vẫn không đổi. Viết bằng ký hiệu: **f(f(x)) = f(x)**. Tuy nhiên, một hàm sai luôn trả chuỗi rỗng cũng có tính chất này. Vì vậy, phải kiểm tra **kết quả cụ thể** trước rồi mới thêm test tính chất.

## 2. Bảng trường hợp đầu vào cụ thể

Bảng dùng cú pháp escape của Kotlin: **\t** là tab, **\n** là xuống dòng LF, **\r\n** là CRLF, **\u00A0** là khoảng trắng không ngắt dòng (NBSP), **\u3000** là ideographic space và **\u0301** là dấu sắc kết hợp. Trong chuỗi Kotlin, escape Unicode được thay bằng ký tự tương ứng.

| Mã | Đầu vào biểu diễn theo Kotlin | Đầu ra kỳ vọng | Mục tiêu kiểm tra |
|---|---|---|---|
| T01 | **""** | **""** | Rỗng |
| T02 | **" \t\r\n "** | **""** | Chỉ có khoảng trắng |
| T03 | **"Android"** | **"Android"** | Đã đúng chuẩn |
| T04 | **"  Android  "** | **"Android"** | Khoảng trắng ở hai đầu |
| T05 | **"Jetpack    Compose"** | **"Jetpack Compose"** | Nhiều khoảng trắng liên tiếp |
| T06 | **"\tRoom\nvà\r\nWorkManager\t"** | **"Room và WorkManager"** | Tab và xuống dòng |
| T07 | **"  Lập   trình Android  "** | **"Lập trình Android"** | Kết hợp trim, gộp trắng, chữ có dấu |
| T08 | **"KOTLIN Compose"** | **"KOTLIN Compose"** | Không thay hoa/thường |
| T09 | **"Kotlin  +  Compose"** | **"Kotlin + Compose"** | Giữ dấu câu |
| T10 | **"Kotlin\u00A0\u00A0Compose"** | **"Kotlin Compose"** | NBSP Unicode |
| T11 | **"\u3000Android\u3000Studio\u3000"** | **"Android Studio"** | Dấu cách toàn chiều rộng |
| T12 | **"Ca\u0301ch viết"** | **"Cách viết"** | Unicode NFC |
| T13 | **"Cách viết"** | **"Cách viết"** | Tiếng Việt đúng chuẩn |
| T14 | **"Compose 1.7 / Room"** | **"Compose 1.7 / Room"** | Giữ chữ số, dấu chấm, gạch chéo |
| T15 | **"💡   Kotlin"** | **"💡 Kotlin"** | Giữ emoji |
| T16 | **"a   b\t c"** | **"a b c"** | Nhiều nhóm trắng trong một câu |

Mỗi ca cần nhận diện ít nhất một kiểu lỗi. Ví dụ **T04** bắt lỗi thiếu trim; **T05–T06** bắt lỗi không xử lý nhiều kiểu dấu trắng; **T08** bắt lỗi chuyển chữ hoa ngoài yêu cầu; **T10–T11** bắt lỗi xử lý Unicode; **T12** bắt lỗi bỏ qua chuẩn hóa NFC; **T14–T15** bắt lỗi xóa nội dung không cần thiết.

**Ranh giới cần nhớ:** theo đặc tả, **"Báo cáo—2026"** phải được giữ nguyên; không tự biến thành **"Báo cáo — 2026"** nếu chưa có quy tắc thêm khoảng trắng quanh dấu gạch ngang.

## 3. Hàm Kotlin làm đối tượng kiểm thử

Có thể đặt logic thuần Kotlin trong tầng tiện ích/domain của ứng dụng. Ví dụ, với module tên **app**:

~~~text
app/
  src/
    main/java/com/example/notes/text/TitleNormalizer.kt
    test/java/com/example/notes/text/TitleNormalizerTest.kt
~~~

Mã minh họa:

~~~kotlin
package com.example.notes.text

import java.text.Normalizer

private val whitespaceRun = Regex("[\\s\\p{Zs}]+")

fun normalizeTitle(rawTitle: String): String {
    val nfcTitle = Normalizer.normalize(
        rawTitle,
        Normalizer.Form.NFC
    )
    return whitespaceRun.replace(nfcTitle, " ").trim()
}
~~~

Giải thích:

- **Normalizer.Form.NFC** chuẩn hóa biểu diễn Unicode. Điều này có ích khi hai chuỗi hiển thị giống nhau nhưng khác chuỗi code point.
- Biểu thức **[\\s\\p{Zs}]+** biểu diễn dãy gồm một hoặc nhiều dấu trắng thông dụng hoặc dấu cách Unicode. Dấu **+** quan trọng để thay cả dãy bằng một dấu cách.
- Trong chuỗi Kotlin thông thường, cần **\\** để biểu diễn một dấu gạch chéo trong regex.
- **replace** gộp dấu trắng, **trim** bỏ phần đầu/cuối sau khi thay.
- Hàm không dùng **Context**, API Compose hoặc cơ sở dữ liệu nên phù hợp với **local JVM unit test**.

Đừng nhầm **chuẩn hóa tiêu đề** với **tạo slug**: kết quả **"Lập trình Android"** vẫn có dấu, khoảng trắng và chữ hoa. Đừng dùng riêng tiêu đề làm khóa duy nhất của bản ghi Room vì nhiều bản ghi có thể trùng tên.

### Một cách làm sai để so sánh

~~~kotlin
fun normalizeTitleWrong(rawTitle: String): String {
    return rawTitle.trim().replace("  ", " ")
}
~~~

Hàm trên có thể chưa gộp hết một dãy bốn dấu cách sau một lượt thay, không xử lý tab và xuống dòng ở giữa chuỗi, bỏ sót dấu cách Unicode và không chuẩn hóa NFC. Các ca **T05, T06, T10, T11, T12** được thiết kế để nhận diện vấn đề này.

## 4. JUnit 4: biến bảng thành test chạy được

Với Android project dùng Gradle, test Kotlin thuần thường nằm dưới **src/test/** và chạy bằng JVM. Instrumented test dưới **src/androidTest/** dành cho tình huống cần thiết bị hoặc framework Android. Bảo đảm module có dependency JUnit 4 ở cấu hình **testImplementation**.

Tệp **TitleNormalizerTest.kt**:

~~~kotlin
package com.example.notes.text

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class TitleNormalizerTest {

    private data class Case(
        val id: String,
        val input: String,
        val expected: String
    )

    @Test
    fun normalizeTitle_handlesConcreteInputs() {
        val cases = listOf(
            Case("T01 empty", "", ""),
            Case("T02 only whitespace", " \t\r\n ", ""),
            Case("T03 already normal", "Android", "Android"),
            Case("T04 outer spaces", "  Android  ", "Android"),
            Case("T05 repeated spaces", "Jetpack    Compose", "Jetpack Compose"),
            Case(
                "T06 tabs and lines",
                "\tRoom\nvà\r\nWorkManager\t",
                "Room và WorkManager"
            ),
            Case(
                "T07 Vietnamese and spaces",
                "  Lập   trình Android  ",
                "Lập trình Android"
            ),
            Case("T08 preserve case", "KOTLIN Compose", "KOTLIN Compose"),
            Case("T09 punctuation", "Kotlin  +  Compose", "Kotlin + Compose"),
            Case(
                "T10 non-breaking spaces",
                "Kotlin\u00A0\u00A0Compose",
                "Kotlin Compose"
            ),
            Case(
                "T11 ideographic spaces",
                "\u3000Android\u3000Studio\u3000",
                "Android Studio"
            ),
            Case("T12 composed accent", "Ca\u0301ch viết", "Cách viết"),
            Case("T13 preserve accents", "Cách viết", "Cách viết"),
            Case(
                "T14 numbers and slash",
                "Compose 1.7 / Room",
                "Compose 1.7 / Room"
            ),
            Case("T15 preserve emoji", "💡   Kotlin", "💡 Kotlin"),
            Case("T16 mixed runs", "a   b\t c", "a b c")
        )

        cases.forEach { case ->
            assertEquals(
                case.id,
                case.expected,
                normalizeTitle(case.input)
            )
        }
    }

    @Test
    fun normalizeTitle_isIdempotent() {
        val samples = listOf(
            "",
            "  Lập  trình \t Android ",
            "Kotlin\u00A0\u00A0Compose",
            "Ca\u0301ch viết",
            "💡   Room"
        )

        samples.forEach { input ->
            val once = normalizeTitle(input)
            assertEquals(once, normalizeTitle(once))
        }
    }

    @Test
    fun normalizeTitle_hasNoExtraAsciiSpacesAtBoundaries() {
        val samples = listOf(
            "   Compose  ",
            "\t Room \n",
            "\u3000Kotlin\u3000Studio\u3000",
            "",
            "  "
        )

        samples.forEach { input ->
            val result = normalizeTitle(input)
            assertFalse(result.startsWith(" "))
            assertFalse(result.endsWith(" "))
            assertFalse(result.contains("  "))
        }
    }
}
~~~

Mỗi ca trong bảng được ghi bằng **ID, input, expected**. Khi assertion sai, JUnit đưa ra ID tương ứng trong thông báo lỗi, giúp khoanh vùng vấn đề. Việc so sánh **chuỗi chính xác** quan trọng hơn chỉ kiểm tra kết quả có khác rỗng hay không.

Ví dụ này có **16 cặp đầu vào–đầu ra** trong **một phương thức JUnit** và **hai phương thức bổ sung** kiểm tra tính chất. JUnit thông thường báo theo **số phương thức test**, không tự tách 16 phần tử của vòng lặp thành 16 test riêng; vòng lặp cũng dừng tại assertion lỗi đầu tiên. Nếu nhóm cần kết quả riêng cho từng dữ liệu trong báo cáo CI, có thể dùng **parameterized tests**.

## 5. Đọc báo cáo thất bại để tìm nguyên nhân

Giả sử một người sửa hàm và chỉ gọi **trim()**. Ca **T05** có thể báo:

~~~text
Case:     T05 repeated spaces
Expected: Jetpack Compose
Actual:   Jetpack    Compose
~~~

Khi đó, hệ thống không sai ở đầu/cuối chuỗi mà sai ở **việc gộp khoảng trắng bên trong**.

| Dấu hiệu | Ca phát hiện | Nguyên nhân cần kiểm tra |
|---|---|---|
| Có dấu cách ở đầu/cuối | T04, T07, T11 | Thiếu trim sau bước thay |
| Còn nhiều dấu cách giữa các từ | T05, T16 | Chưa gộp cả chuỗi dấu trắng |
| Tab hoặc CRLF còn nguyên | T06 | Chỉ thay ký tự dấu cách thông thường |
| Chữ hoa bị chuyển về chữ thường | T08 | Gọi lowercase ngoài yêu cầu |
| NBSP hoặc dấu cách toàn chiều rộng không được gộp | T10, T11 | Chưa nhận nhóm Zs |
| Dấu sắc tách rời vẫn chưa được ghép | T12 | Thiếu Normalizer.Form.NFC |
| Bị mất emoji, dấu câu hoặc số | T09, T14, T15 | Lọc ký tự quá rộng |

Quy trình xử lý một test đỏ:

1. Đọc **input** và **expected** của ca đầu tiên thất bại.
2. Kiểm tra lại **quy tắc** nào trong mục 1 đang bị vi phạm.
3. Tìm bước biến đổi thiếu hoặc sai thứ tự trong code.
4. Sửa hàm và chạy lại **toàn bộ** bộ kiểm thử.
5. Chỉ đổi giá trị kỳ vọng khi **yêu cầu sản phẩm đã được cập nhật**, không sửa expected để che lỗi.

Với những khác biệt khó nhìn như khoảng trắng Unicode, có thể dùng debugger hoặc quan sát từng Unicode code point trên **dữ liệu thử**. Tránh ghi tiêu đề thật của người dùng vào log vì có thể chứa nội dung riêng tư.

## 6. Chạy unit test trên Windows và Android Studio

Tại thư mục gốc dự án có Gradle Wrapper, nếu module tên **app** và có variant **debug**, lệnh minh họa trên PowerShell là:

~~~powershell
.\gradlew.bat :app:testDebugUnitTest
~~~

Nếu tên module hoặc variant khác, phải điều chỉnh task tương ứng với dự án. Trong Android Studio, có thể dùng nút **Run** cạnh lớp hoặc phương thức test.

Hàm ví dụ chỉ dùng Kotlin và thư viện Java chuẩn nên test ở mục 4 là **local JVM unit test**, không cần Emulator, Compose UI hay máy thật. Nếu sau này hàm phụ thuộc vào **Context**, filesystem Android hoặc Room thật, hãy cân nhắc tách phần biến đổi chuỗi thành hàm thuần và kiểm thử riêng, rồi kiểm tra phần tích hợp bằng công cụ thích hợp.

**Lưu ý:** đây là hướng dẫn và mã mẫu để người học chạy. Bài học không khẳng định bộ test đã được thực thi trong một dự án Android cụ thể.

### Kiểm thử hồi quy bằng cách đưa lỗi vào có chủ đích

Trong bài tập riêng, tạm thay triển khai đúng bằng **normalizeTitleWrong** ở mục 3 rồi chạy cùng bộ test. Các ca về chuỗi dấu cách dài, xuống dòng và Unicode sẽ chỉ ra tại sao test cần kiểm tra nhiều nhóm dữ liệu. Khôi phục triển khai đúng sau khi quan sát lỗi.

## 7. Chia miền dữ liệu để thiết kế test

Không cần thử ngẫu nhiên hàng trăm tiêu đề khi chưa kiểm tra đủ các **nhóm tương đương**:

| Nhóm | Câu hỏi | Ca đại diện |
|---|---|---|
| Rỗng | Có xử lý an toàn chuỗi rỗng và chuỗi chỉ chứa khoảng trắng? | T01, T02 |
| Đã chuẩn | Có giữ nguyên dữ liệu vốn đã hợp lệ? | T03, T08, T13, T14 |
| Đầu/cuối | Có bỏ khoảng trắng ở hai đầu? | T04, T07, T11 |
| Khoảng trắng nội bộ | Có gộp cả dãy, gồm tab/xuống dòng? | T05, T06, T16 |
| Unicode | Có xử lý NBSP, ideographic space, NFC? | T10, T11, T12 |
| Nội dung cần giữ | Có bảo toàn dấu câu, số và emoji? | T09, T14, T15 |
| Thuộc tính | Chuẩn hóa nhiều lần có giữ nguyên kết quả? | Test idempotence |

Khi yêu cầu thực tế mở rộng, nên cân nhắc thêm:

- **Giới hạn độ dài:** tiêu đề dài hàng nghìn ký tự cần ràng buộc riêng ở tầng sản phẩm hoặc API. Không tự cắt chuỗi trong hàm nếu đặc tả chưa yêu cầu.
- **Ký tự vô hình khác:** quy tắc với U+200B, các dạng ký tự điều khiển hoặc phân cách ngoài tập đang xét phải được chốt trước.
- **Vấn đề ngôn ngữ:** nếu muốn đổi hoa/thường, cần lựa chọn locale và quy tắc rõ ràng; bài này cố ý không đổi case.
- **Giá trị null:** hàm nhận String; dữ liệu String? của API Android phải được xử lý ở tầng gọi.
- **Đồng bộ nhiều thiết bị:** client và server cần thống nhất về thời điểm/định dạng chuẩn hóa nếu cùng quản lý tiêu đề.

## 8. Kết nối với ViewModel, Room và WorkManager

Một luồng hợp lý cho ứng dụng ghi chú ngoại tuyến:

~~~mermaid
flowchart LR
    UI["Compose UI<br/>người dùng nhập tiêu đề"] --> VM["ViewModel<br/>xử lý thao tác Lưu"]
    VM --> N["normalizeTitle<br/>hàm Kotlin thuần"]
    N --> R["Repository<br/>kiểm tra dữ liệu"]
    R --> DB["Room<br/>lưu bản ghi"]
    R --> WK["WorkManager<br/>đồng bộ khi có mạng"]
    WK --> API["API máy chủ<br/>kiểm tra phía server"]
~~~

Nếu sản phẩm **không cho phép lưu tiêu đề trống**, tạo thêm kiểm tra ở tầng use case hoặc repository:

~~~kotlin
fun prepareTitleForSaving(rawTitle: String): String {
    val title = normalizeTitle(rawTitle)
    require(title.isNotEmpty()) {
        "Tiêu đề không được để trống"
    }
    return title
}
~~~

Đây là **hai quy tắc độc lập**:

- **normalizeTitle()** là phép biến đổi thuần; theo bộ test T01/T02, hàm phải được phép trả chuỗi rỗng.
- **prepareTitleForSaving()** là kiểm tra quy tắc nghiệp vụ; nó từ chối tiêu đề rỗng. Với giao diện Compose, có thể đưa lỗi này thành trạng thái của ViewModel để hiển thị thông báo thân thiện thay vì để exception thoát từ nút Lưu.

Nếu ứng dụng cần giữ tiêu đề gốc do người dùng nhập, hãy lưu hai trường có ý nghĩa rõ ràng hoặc thống nhất việc chỉ lưu bản chuẩn hóa. **Room** không tự biết khi nào cần gộp dấu trắng; phải thiết kế luồng xử lý ở repository/use case. Tiêu đề không nên là primary key do có thể trùng nhau.

**WorkManager** có thể chạy lại công việc đồng bộ sau mất mạng. Tính idempotence giúp việc gọi lại chuẩn hóa không làm tiêu đề tiếp tục biến đổi. Tuy nhiên, idempotence của **hàm chuỗi** không tự bảo đảm request mạng là idempotent; server vẫn cần xử lý định danh bản ghi, retry, trùng lặp và xung đột đúng cách.

## 9. Bài tập độc lập: viết ca test mới

**Đề bài.** Sử dụng nguyên đặc tả ở mục 1. Chưa xem lời giải, hãy tự viết bốn assertion và dự đoán chính xác đầu ra cho:

1. Đầu vào **" \t Jetpack   Compose \n"**.
2. Đầu vào **"  Room\u00A0Database  "**.
3. Đầu vào **"Ca\u0301ch dùng WorkManager"**.
4. Đầu vào **"KOTLIN-2026"**.

Tiếp theo, chọn hai đầu vào có nhiều loại dấu trắng khác nhau và viết test kiểm tra tính chất **f(f(x)) = f(x)**.

### Tự đối chiếu

~~~kotlin
assertEquals(
    "Jetpack Compose",
    normalizeTitle(" \t Jetpack   Compose \n")
)

assertEquals(
    "Room Database",
    normalizeTitle("  Room\u00A0Database  ")
)

assertEquals(
    "Cách dùng WorkManager",
    normalizeTitle("Ca\u0301ch dùng WorkManager")
)

assertEquals(
    "KOTLIN-2026",
    normalizeTitle("KOTLIN-2026")
)
~~~

Để chạy bằng JUnit 4, đặt các assertion trong một phương thức có **@Test** và import **org.junit.Assert.assertEquals**.

## 10. Lỗi phổ biến trong cách kiểm tra hàm

**Lỗi 1 — Tự tính expected bằng chính hàm đang thử:**

~~~kotlin
val expected = normalizeTitle(input)
assertEquals(expected, normalizeTitle(input))
~~~

Test kiểu này có thể PASS ngay cả khi hàm luôn trả kết quả sai. Giá trị expected phải **độc lập** và suy ra từ đặc tả, như bảng T01–T16.

**Lỗi 2 — Chỉ kiểm tra một ví dụ có hai dấu cách đầu/cuối.** Một hàm chỉ gọi trim có thể vượt qua nhưng vẫn sai ở tab, xuống dòng, NFC và khoảng trắng Unicode.

**Lỗi 3 — Chỉ kiểm tra chuỗi không rỗng.** Một kết quả sai như **"JETPACK COMPOSE"** vẫn khác rỗng. Phải so sánh đúng từng ký tự theo yêu cầu.

**Lỗi 4 — Nhầm null với chuỗi rỗng.** Hàm nhận **String** không nullable. Nếu nguồn đầu vào là **String?**, xử lý ở nơi gọi:

~~~kotlin
fun titleOrEmpty(raw: String?): String =
    raw?.let(::normalizeTitle).orEmpty()
~~~

Đây là hàm khác và cần có test riêng nếu được dùng thực tế.

**Lỗi 5 — Dùng UI test để kiểm tra mọi phép biến đổi chuỗi.** Kiểm thử màn hình Compose hữu ích cho hành vi nhập, lưu và thông báo lỗi. Nhưng phép biến đổi thuần Kotlin được kiểm tra nhanh và dễ định vị hơn bằng local JVM test.

**Lỗi 6 — Coi việc chuẩn hóa là biện pháp bảo mật.** Hàm này không thay thế kiểm tra quyền API, giới hạn dữ liệu, xử lý HTML an toàn, truy vấn SQL tham số hóa hoặc mã hóa thông tin nhạy cảm.

## 11. Checklist hoàn thành

- [ ] Đặc tả nêu rõ Unicode NFC, tập dấu trắng và việc bảo toàn chữ hoa, dấu câu.
- [ ] Có bảng các cặp input/expected cụ thể, viết trước hoặc độc lập với triển khai.
- [ ] Có ca cho chuỗi rỗng, chỉ có dấu trắng và tiêu đề đã hợp lệ.
- [ ] Có ca cho khoảng trắng ở rìa, ở giữa, tab và CRLF.
- [ ] Có ca tiếng Việt, Unicode NFC, NBSP, ideographic space, dấu câu và emoji.
- [ ] Mỗi assertion cung cấp đủ thông tin để nhận diện ca sai.
- [ ] Có thêm test idempotence, nhưng không dùng nó thay thế các cặp kết quả cụ thể.
- [ ] Các test chạy PASS trên JVM của dự án thực tế trước khi tích hợp thay đổi.
- [ ] Nếu không cho phép tiêu đề trống, kiểm tra nghiệp vụ được viết và thử riêng.

## 12. Tổng kết kiến thức

Một bài kiểm thử tốt bắt đầu từ câu hỏi **“với đúng chuỗi này, kết quả bắt buộc là gì?”**. Các ca **"Jetpack    Compose" → "Jetpack Compose"**, **"KOTLIN" → "KOTLIN"** và **"Ca\u0301ch" → "Cách"** kiểm tra ba quy tắc độc lập: gộp dấu trắng, giữ chữ hoa và Unicode NFC.

Trong phát triển Android, đặt hàm **normalizeTitle** trong Kotlin thuần giúp chạy bộ unit test nhanh ở **src/test/**. ViewModel và repository có thể dùng cùng một hợp đồng trước khi ghi Room hoặc đồng bộ bằng WorkManager. Khi yêu cầu đổi, hãy cập nhật đặc tả, giá trị kỳ vọng và triển khai cùng nhau để tránh sai lệch dữ liệu giữa màn hình, bộ nhớ cục bộ và máy chủ.

### Tài liệu đọc thêm

- [Kotlin — Unit testing](https://kotlinlang.org/docs/jvm-test-using-junit.html)
- [Android Developers — Build local unit tests](https://developer.android.com/training/testing/local-tests)
- [Android Developers — Test your app](https://developer.android.com/training/testing)
- [Java SE — java.text.Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)

