# Lựa chọn kiểu bàn phím và cách nhập theo dữ liệu

## 1. Vì sao một biểu mẫu đúng cần bàn phím đúng?

Trên điện thoại, bàn phím phần mềm thường chiếm một phần lớn màn hình. Người dùng phải tìm ký tự, chuyển giữa các nhóm phím, đọc hướng dẫn, sửa lỗi và đi sang trường tiếp theo. Chỉ cần chọn kiểu bàn phím không phù hợp, một tác vụ nhập liệu vốn đơn giản có thể trở nên chậm, dễ sai và khó dùng với công cụ trợ năng.

Ví dụ, trường **địa chỉ email** nên gợi ý các ký tự như @ và dấu chấm; trường **số điện thoại** nên có các chữ số và dấu gọi quốc tế; trường **mã thiết bị** có thể chứa số 0 ở đầu và chữ cái, vì thế không thể mặc nhiên xem là số nguyên; trường **số tiền** cần quan tâm dấu thập phân theo ngôn ngữ/vùng; còn **ngày kiểm tra** thường hợp với bộ chọn ngày hơn một ô bàn phím số không có hướng dẫn.

Bài học thuộc chương **Biểu mẫu và nhập liệu** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Trọng tâm là **chọn đúng bàn phím và phương thức nhập dựa trên bản chất dữ liệu**, chứ không chỉ trang trí TextField.

**Ví dụ xuyên suốt:** ứng dụng giả định **FieldNotes** cho kỹ thuật viên hiện trường. Màn hình tạo biên bản gồm tên thiết bị, mã tài sản, người liên hệ, email, số điện thoại, ngày kiểm tra, số lượng phụ tùng, chi phí dự kiến, ghi chú và ảnh. Người dùng có thể nhập khi mất mạng, chuyển ứng dụng để nghe điện thoại rồi quay lại, hoặc dùng bàn phím vật lý trên tablet. Biểu mẫu phải giữ dữ liệu đã cam kết lưu, không phụ thuộc loại bàn phím hoặc một lần dựng lại UI.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **ngữ nghĩa dữ liệu**, **kiểu bàn phím**, **phương thức nhập**, **định dạng hiển thị** và **validation**.
2. Chọn bàn phím chữ, email, URL, điện thoại, số, số thập phân, mật khẩu và mã xác thực theo mục đích.
3. Dùng **Android inputType/imeOptions**, **Compose KeyboardOptions/KeyboardActions** và **SwiftUI keyboardType/submitLabel/textContentType** trong tình huống phù hợp.
4. Hiểu **UITextInputTraits** của UIKit, các gợi ý autofill và giới hạn của bàn phím phần mềm.
5. Thiết kế luồng **Next/Done, focus, nút hành động khi numeric keyboard không có Return**, tránh bị bàn phím che trường.
6. Xử lý **locale, dấu thập phân, số 0 đầu, nhập tiếng Việt có dấu, IME composition** mà không làm mất dữ liệu.
7. Tách **input hint** khỏi validation và lưu trữ nghiệp vụ; xử lý ngoại tuyến, quyền riêng tư và lifecycle.
8. Viết test matrix cho keyboard, paste, hardware keyboard, accessibility và các biến thể Android/iOS.

**Điều kiện áp dụng:** tên API, kiểu bàn phím và cách OEM hiển thị phím có thể đổi giữa bản Android/iOS, thư viện và ứng dụng bàn phím. Các ví dụ là mẫu theo SDK phổ biến; cần đối chiếu phiên bản trong dự án và thử trên thiết bị thật trước khi phát hành.

## 2. Năm lớp cần quyết định cho mỗi trường

Một trường nhập liệu có ít nhất năm lớp trách nhiệm:

| Lớp | Câu hỏi thiết kế | Ví dụ: chi phí dự kiến |
|---|---|---|
| **Kiểu dữ liệu miền** | Giá trị đại diện điều gì? | Số tiền có đơn vị tiền tệ, quy tắc precision. |
| **Phương thức nhập** | Nên gõ, chọn, quét hay dùng dữ liệu hệ thống? | Bàn phím thập phân, lựa chọn từ danh mục hoặc tính tự động. |
| **Gợi ý bàn phím/IME** | Phím nào và hành động Next/Done nên ưu tiên? | Decimal keyboard; có cách xác nhận hoàn tất rõ ràng. |
| **Chuẩn hóa và validation** | Giá trị nào hợp lệ, phản hồi lỗi ở đâu? | Không âm nếu nghiệp vụ yêu cầu, giới hạn hai chữ số thập phân nếu hợp đồng quy định. |
| **Lưu và xử lý** | Lưu dạng nào, khi nào coi đã lưu? | Decimal/minor units được ghi bởi repository sau xác nhận. |

**Bàn phím là một gợi ý tương tác, không phải bộ kiểm tra tính hợp lệ và không phải cơ chế bảo mật.** Người dùng còn có thể paste, nhập bằng giọng nói, dùng bàn phím vật lý, điền tự động hoặc gửi dữ liệu qua API. Do đó mọi trường vẫn cần validation phù hợp và không nên tin rằng keyboard type đã loại bỏ mọi ký tự sai.

### 2.1. Khác nhau giữa giá trị thô, giá trị đang gõ và giá trị đã xác nhận

Giả sử người dùng gõ chi phí có phần thập phân:

~~~text
Chuỗi đang nhập:       "12,"
Chuỗi đã hoàn chỉnh:   "12,5"   (ví dụ locale dùng dấu phẩy thập phân)
Giá trị nghiệp vụ:     12.5    (dạng decimal/canonical có quy ước)
Hiển thị thành tiền:   phụ thuộc locale, tiền tệ và chính sách làm tròn
~~~

Chuỗi **12,** có thể là một bước nhập dở hợp lệ, dù chưa phải một giá trị hoàn chỉnh. Nếu mỗi lần onChange đều ép về **12** hoặc loại dấu phẩy, người dùng sẽ không thể nhập phần thập phân một cách tự nhiên. Hãy giữ **text đang nhập** trong UI state, chỉ chuyển sang giá trị miền ở điểm thích hợp hoặc khi cần validation mềm.

## 3. Bảng chọn phương thức nhập theo bản chất dữ liệu

| Loại dữ liệu | Gợi ý bàn phím / thành phần | Điểm cần chú ý |
|---|---|---|
| **Họ tên, tên thiết bị** | Văn bản thông thường, hỗ trợ ngôn ngữ tự nhiên | Không tự ép chữ hoa hoặc xóa dấu tiếng Việt. |
| **Ghi chú dài** | Nhập nhiều dòng, IME có phím xuống dòng | Enter có thể tạo dòng mới; cần nút Lưu tường minh. |
| **Email** | Email keyboard, gợi ý autofill phù hợp | Không tự viết hoa; validation không được quá hạn chế địa chỉ hợp lệ. |
| **URL** | URL keyboard, có thể có dấu /, . và ký tự liên quan | Phân biệt URL hợp lệ với địa chỉ chỉ có domain; kiểm tra scheme/chính sách. |
| **Số điện thoại** | Phone keypad | Cho phép +, mã quốc gia, định dạng trình bày; không lưu như số nguyên. |
| **Mã tài sản, mã bưu chính** | Text hoặc ASCII-capable theo tập ký tự thực | Có thể chứa chữ, dấu gạch và số 0 đầu; không mặc định numeric. |
| **Số lượng nguyên** | Number keypad khi phù hợp | Giá trị âm/0/giới hạn do nghiệp vụ quyết định; paste vẫn có thể chứa ký tự lạ. |
| **Số thập phân** | Decimal keypad nếu người dùng cần gõ | Dấu phẩy/dấu chấm theo locale, trạng thái nhập dở, precision. |
| **Tiền tệ** | Decimal input hoặc control nhập tiền chuyên dụng | Đơn vị tiền tệ rõ, tránh Float cho tính toán tiền. |
| **Mật khẩu** | Secure input, password semantics/autofill | Không chỉ đổi bàn phím: phải che nội dung và bảo vệ dữ liệu. |
| **OTP/mã xác minh** | Number keypad nếu mã toàn số, one-time-code autofill | Không xin quyền SMS rộng nếu không cần, hạn sử dụng và thử sai do server kiểm soát. |
| **Ngày/giờ** | Date/time picker của hệ thống | Tránh bắt người dùng gõ định dạng dễ lẫn tháng/ngày; xử lý múi giờ. |
| **Chọn một giá trị trong danh mục** | Menu, radio, picker, autocomplete | Không ép nhập tự do khi giá trị chỉ có trong danh sách cố định. |
| **Địa chỉ** | Text với gợi ý địa chỉ nếu phù hợp, chọn từ nguồn tin cậy tùy bài toán | Không giả định tất cả địa chỉ có cấu trúc như nhau; tránh autofill sai. |
| **Ảnh/chứng từ** | System photo picker hoặc camera theo yêu cầu | Liên quan quyền, lưu file và lifecycle hơn là bàn phím. |
| **Mã QR/barcode** | Quét mã có fallback nhập tay | Kiểm tra định dạng/độ tin cậy của kết quả quét, xử lý permission. |

**Quyết định bắt đầu từ dữ liệu, không bắt đầu từ hình ảnh bàn phím mong muốn.** Với trường có quy tắc phức tạp, cách nhập phù hợp có thể là picker hoặc scanner, hoàn toàn không cần bàn phím.

## 4. Hai nguyên tắc: tối ưu nhập liệu nhưng không tự ý sửa dữ liệu

### 4.1. Gợi ý nhập liệu không phải hợp đồng validation

Một keyboard number có thể giảm lỗi nhập chữ trong UI, nhưng:

- Bàn phím vật lý vẫn có thể tạo ký tự khác.
- Paste và autofill có thể đưa chuỗi chưa đúng định dạng.
- Dữ liệu từ server, database cũ hoặc deep link không đi qua bàn phím.
- Một số app bàn phím của bên thứ ba hiển thị phím khác nhau.
- Screen reader, voice input và các IME ngôn ngữ có quy trình nhập riêng.

Validation phải chạy ở **ranh giới nghiệp vụ** trước khi lưu hoặc gửi dữ liệu. Nếu backend nhận dữ liệu nhạy cảm, nó vẫn phải kiểm tra lại phía server.

### 4.2. Không “lọc ký tự khi gõ” một cách thô bạo

Ví dụ lỗi:

~~~text
onTextChanged(newText):
    chỉ giữ ký tự ASCII 0-9
    ép về số nguyên
    gán ngay lại vào TextField
~~~

Đoạn logic này phá dấu thập phân, làm mất số 0 đầu, có thể gây nhảy con trỏ và xung đột với **IME composition** khi người dùng gõ tiếng Việt/Japanese/Korean. Nếu cần giới hạn đầu vào, hãy định nghĩa tập dữ liệu hợp lệ, quản lý cursor/selection và giai đoạn composition đúng với API framework. Thường tốt hơn là **hiển thị lỗi/hint và chuẩn hóa khi hoàn tất** thay vì sửa dữ liệu quá sớm.

## 5. Android Views: inputType và imeOptions

Trong giao diện XML/Android Views, **EditText** có các thuộc tính như **android:inputType**, **android:imeOptions**, **android:singleLine** (hoặc cấu hình dòng theo API hiện hành), autofill hints và nhãn/trợ năng. Chúng hướng dẫn IME chọn bàn phím và hành động phù hợp.

~~~xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical">

    <EditText
        android:id="@+id/contact_email"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="@string/contact_email_hint"
        android:inputType="textEmailAddress"
        android:imeOptions="actionNext"
        android:autofillHints="emailAddress" />

    <EditText
        android:id="@+id/contact_phone"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="@string/contact_phone_hint"
        android:inputType="phone"
        android:imeOptions="actionNext" />

    <EditText
        android:id="@+id/part_quantity"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="@string/part_quantity_hint"
        android:inputType="number"
        android:imeOptions="actionDone" />
</LinearLayout>
~~~

**Điều kiện ví dụ:** các resource string phải tồn tại, XML cần được đặt trong layout hợp lệ và app cần xử lý validation/lưu. Các giá trị inputType **gợi ý** bàn phím, còn autofillHints giúp dịch vụ autofill nhận biết ngữ nghĩa; không ép người dùng phải có dịch vụ autofill.

### 5.1. Các cờ inputType quan trọng

| Android Views inputType | Phù hợp với | Cảnh báo |
|---|---|---|
| **text** | Nhập văn bản chung | Chưa đủ nếu email/URL/phone có nhu cầu đặc biệt. |
| **textCapWords / textCapSentences** | Gợi ý viết hoa từ hoặc đầu câu | Dùng theo ngôn ngữ/nội dung, không với email và mã định danh. |
| **textEmailAddress** | Email | Chỉ gợi ý bố cục; vẫn validation. |
| **textUri** | URL/URI | Không thay việc kiểm tra scheme và canonicalization. |
| **phone** | Số điện thoại | Có thể cần ký tự +, khoảng trắng, dấu ngoặc theo format. |
| **number** | Số nguyên không âm theo ngữ nghĩa | Không chứa thập phân hoặc âm nếu thiếu flag tương ứng. |
| **numberDecimal** kết hợp thích hợp với number | Số có dấu thập phân | Phải xử lý separator của locale và input đang dở. |
| **numberSigned** kết hợp thích hợp với number | Số âm khi nghiệp vụ cho phép | Có IME không đưa dấu âm ở vị trí dễ thấy. |
| **textPassword** | Mật khẩu dạng text | Còn cần xử lý an toàn và autofill phù hợp. |
| **textMultiLine** | Ghi chú nhiều dòng | Enter thường cần là xuống dòng, không phải tự lưu. |

Với XML, **android:inputType="number|numberDecimal|numberSigned"** kết hợp lớp nhập số và các cờ hỗ trợ thập phân/số âm; không dùng cờ signed nếu domain cấm âm. Tập phím thực tế còn phụ thuộc keyboard app và thiết bị.

### 5.2. IME action và event

Các gợi ý **actionNext, actionDone, actionSearch, actionGo, actionSend** thể hiện hành động hợp lý của phím tương tác trên bàn phím phần mềm. Nhưng:

1. Không phải IME nào cũng vẽ nhãn giống nhau.
2. Với ghi chú nhiều dòng, Enter có thể là xuống dòng.
3. Numeric keypad có thể không có phím Done theo cách mong đợi.
4. Người dùng vẫn có thể nhấn nút Lưu bằng touch, bàn phím vật lý hoặc trợ năng.

Do đó, **không lấy sự kiện IME Done làm con đường duy nhất để hoàn thành biểu mẫu**. Luôn có nút hành động rõ trong UI và kiểm thử các đường tương đương.

## 6. Jetpack Compose: KeyboardOptions và KeyboardActions

Trong Compose, **OutlinedTextField/TextField** nhận **KeyboardOptions** để gợi ý loại bàn phím, IME action và một số input traits. **KeyboardActions** định nghĩa ứng xử khi IME phát hành động; **FocusManager/FocusRequester** hỗ trợ di chuyển focus.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType

@Composable
fun ContactFields(
    email: String,
    onEmailChange: (String) -> Unit,
    phone: String,
    onPhoneChange: (String) -> Unit
) {
    val focusManager = LocalFocusManager.current

    Column {
        OutlinedTextField(
            value = email,
            onValueChange = onEmailChange,
            label = { Text("Email liên hệ") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Email,
                capitalization = KeyboardCapitalization.None,
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = {
                    focusManager.moveFocus(FocusDirection.Next)
                }
            ),
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = phone,
            onValueChange = onPhoneChange,
            label = { Text("Số điện thoại") },
            singleLine = true,
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Phone,
                imeAction = ImeAction.Done
            ),
            keyboardActions = KeyboardActions(
                onDone = { focusManager.clearFocus() }
            ),
            modifier = Modifier.fillMaxWidth()
        )
    }
}
~~~

**Đoạn mã là component minh họa:** state được **hoist** ra owner qua value/callback, chưa có validation, strings.xml hoặc nút Lưu. Di chuyển focus tới **Next** phụ thuộc thứ tự focus thực tế; ứng dụng nhiều cột/ẩn hiện trường có thể cần **FocusRequester** và focus properties rõ thay vì chỉ mặc định theo thứ tự cấu trúc.

### 6.1. Chọn KeyboardType trong Compose

| Compose KeyboardType | Trường phù hợp | Lưu ý |
|---|---|---|
| **Text** | Tên, nội dung chung | IME và ngôn ngữ tự quyết định layout. |
| **Ascii** | Chỉ khi domain thật sự cần đầu vào ASCII | Không áp đặt cho tên tiếng Việt, ghi chú có dấu. |
| **Email** | Email | Tắt capitalizing theo yêu cầu; validate riêng. |
| **Uri** | URL/URI | Đừng dùng để tự tin input luôn là URL hợp lệ. |
| **Phone** | Số điện thoại | Không lưu như numeric primitive. |
| **Number** | Số nguyên hoặc mã OTP toàn số | Một mã có số 0 đầu vẫn cần lưu dạng String. |
| **Decimal** | Số có phần thập phân | Locale và phân tách dấu vẫn cần xử lý. |
| **Password** | Mật khẩu dạng text | Kết hợp che ký tự và semantics phù hợp; bàn phím thôi chưa bảo mật. |
| **NumberPassword** | Mã bí mật dạng số khi UX yêu cầu | Không suy ra OTP luôn cần che hoặc auto-submit. |

Không gọi **KeyboardType.Decimal** là một bộ parser decimal. Khi người dùng paste **1,25** hay dùng hardware keyboard, code vẫn nhận được String và phải chuẩn hóa theo policy.

### 6.2. Số lượng và giá trị thập phân

~~~kotlin
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType

@Composable
fun QuantityInput(
    text: String,
    onTextChange: (String) -> Unit,
    isValid: Boolean
) {
    OutlinedTextField(
        value = text,
        onValueChange = onTextChange,
        label = { Text("Số lượng") },
        isError = !isValid,
        singleLine = true,
        keyboardOptions = KeyboardOptions(
            keyboardType = KeyboardType.Decimal,
            imeAction = ImeAction.Done
        )
    )
}
~~~

**Lựa chọn thực tế:** nếu số lượng bắt buộc là số nguyên, đổi sang **KeyboardType.Number**; nếu bán phụ tùng theo trọng lượng có phần lẻ thì Decimal phù hợp hơn. **isValid** phải được tính từ domain rules: cho phép rỗng khi chưa submit, giới hạn giá trị, kiểm tra dấu và locale. Đừng biến mọi input đang dở như dấu **-** thành lỗi đỏ liên tục khi người dùng còn nhập.

## 7. Android: TextFieldValue, composition và tiếng Việt có dấu

Một trường Compose có thể quản lý **String** hoặc trạng thái nhập phong phú hơn như **TextFieldValue**/API text field hiện hành, tùy phiên bản thư viện. String đơn giản phù hợp nhiều biểu mẫu; nhưng khi cần kiểm soát **cursor, selection và IME composition**, phải hiểu các khái niệm đó thay vì thay text ngay trong callback.

Ví dụ người dùng gõ **“Kỹ thuật viên”** bằng bộ gõ tiếng Việt. Trong khi IME đang kết hợp dấu và ký tự, chuỗi hiển thị có thể trải qua các trạng thái trung gian. Logic sau rất dễ gây lỗi:

~~~text
Người dùng đang gõ "Kỹ..."
    → onValueChange cập nhật nội dung tạm của IME
    → app xóa tất cả dấu/chuẩn hóa mọi ký tự ngay lập tức
    → IME mất composition và cursor nhảy
~~~

**Nguyên tắc:** không ép bỏ dấu, không tự viết hoa, không tách ký tự trong lúc IME đang composition chỉ để “sạch dữ liệu”. Nếu cần chuẩn hóa, ưu tiên thời điểm **blur/submit** và bảo đảm không làm biến đổi thông tin tên riêng hoặc mã định danh ngoài chính sách. Kiểm thử trên Gboard, các IME Việt khác và bàn phím vật lý nếu nhóm người dùng có sử dụng.

### 7.1. Autofill trong Android

Android cung cấp Autofill Framework và các hint/semantics liên quan; API Compose Autofill có thay đổi theo phiên bản. Với email, username, password hoặc địa chỉ, chọn **content type/hint** phù hợp để dịch vụ autofill biết ý nghĩa trường. Không lưu password trong ViewModel dài hạn hay analytics chỉ vì autofill cần một String tạm.

**Không tự phát triển một password manager trong form.** Hãy dùng cơ chế đăng nhập/credential/autofill được nền tảng hỗ trợ khi phù hợp; người dùng có quyền từ chối dịch vụ hoặc không có dữ liệu đề xuất.

## 8. SwiftUI: keyboardType, autocapitalization và submitLabel

SwiftUI cung cấp các modifier như **keyboardType**, **textInputAutocapitalization**, **autocorrectionDisabled**, **textContentType**, **submitLabel** và **onSubmit**.

~~~swift
import SwiftUI

struct ContactForm: View {
    private enum Field: Hashable {
        case email, phone
    }

    @State private var email = ""
    @State private var phone = ""
    @FocusState private var focusedField: Field?

    var body: some View {
        Form {
            TextField("Email liên hệ", text: $email)
                .keyboardType(.emailAddress)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled(true)
                .textContentType(.emailAddress)
                .submitLabel(.next)
                .focused($focusedField, equals: .email)
                .onSubmit {
                    focusedField = .phone
                }

            TextField("Số điện thoại", text: $phone)
                .keyboardType(.phonePad)
                .textContentType(.telephoneNumber)
                .focused($focusedField, equals: .phone)

            Button("Tiếp tục") {
                focusedField = nil
                // Kiểm tra và lưu từ form model/repository thật.
            }
        }
    }
}
~~~

**Điều kiện:** ví dụ dùng SwiftUI APIs được hỗ trợ ở các phiên bản iOS phù hợp; khi deployment target thấp hơn phải chọn cách tương đương. **phonePad** không nhất thiết có phím Return/Done; nút **Tiếp tục** độc lập với bàn phím là đường thao tác bắt buộc. Với UX hoàn chỉnh, nhãn phải được localization, validation hỗ trợ VoiceOver và form data lưu ở owner đúng.

### 8.1. Các kiểu keyboard SwiftUI/iOS thường gặp

| SwiftUI keyboardType | Ví dụ | Lưu ý |
|---|---|---|
| **.default** | Tên thiết bị, văn bản tự do | Ngôn ngữ bàn phím do người dùng chọn. |
| **.emailAddress** | Email | Không viết hoa tự động; kiểm tra định dạng sau. |
| **.URL** | Địa chỉ web | Phím có thể tối ưu cho dấu / và . |
| **.phonePad** | Số điện thoại | Không kỳ vọng phím Return; dấu + có thể khác theo bàn phím. |
| **.numberPad** | Số nguyên/mã toàn số | Không có dấu thập phân; không lưu mã có số 0 đầu như Int. |
| **.decimalPad** | Giá trị thập phân | Phụ thuộc locale; có thể không có Done. |
| **.numbersAndPunctuation** | Chuỗi cần dấu câu/số | Không thay thế keyboard riêng cho ngày hoặc mã đặc thù. |
| **.asciiCapable** | Mã kỹ thuật giới hạn ASCII có lý do | Không dùng cho tên/ngôn ngữ tự nhiên. |

**Không có một “bàn phím iOS tiêu chuẩn” duy nhất** cho mọi người dùng: input method, locale, bàn phím ngoài và các dịch vụ hỗ trợ thay đổi hành vi. Các modifier là yêu cầu/gợi ý đầu vào, không phải phép kiểm tra cứng.

## 9. UIKit: UITextInputTraits và UITextField

Một ứng dụng iOS dùng UIKit có thể đặt thuộc tính trực tiếp trên **UITextField/UITextView**. Chúng tuân thủ các **UITextInputTraits** liên quan đến bàn phím, Return key, autocorrection, capitalization và secure input.

~~~swift
import UIKit

func configureContactFields(
    emailField: UITextField,
    phoneField: UITextField
) {
    emailField.keyboardType = .emailAddress
    emailField.textContentType = .emailAddress
    emailField.autocapitalizationType = .none
    emailField.autocorrectionType = .no
    emailField.returnKeyType = .next

    phoneField.keyboardType = .phonePad
    phoneField.textContentType = .telephoneNumber
    phoneField.autocapitalizationType = .none
}
~~~

**Đoạn mã không xử lý navigation:** cần UITextFieldDelegate hoặc cơ chế phù hợp để focus sang trường tiếp theo khi nhấn Next. Với **phonePad/decimalPad**, thêm nút tiếp tục rõ ngoài keyboard hoặc một input accessory có thao tác được truy cập bằng VoiceOver; không dựa duy nhất vào Return key.

### 9.1. UITextView cho ghi chú nhiều dòng

Ghi chú công việc cần xuống dòng, hỗ trợ bàn phím tiếng Việt, chọn văn bản và paste. Trong UIKit, **UITextView** phù hợp hơn một UITextField một dòng; trong SwiftUI, có thể dùng **TextEditor**. Nút lưu nên nằm ngoài vùng nhập với vị trí dễ tiếp cận khi bàn phím mở. Không biến phím Enter của ghi chú thành một lệnh submit bất ngờ.

### 9.2. Bridging UIKit và SwiftUI

Nếu chuyển từng phần từ UIKit sang SwiftUI qua **UIViewRepresentable**, phải đồng bộ input mới trong **updateUIView** và delegate output qua **Coordinator**, tránh vòng setText ↔ delegate liên tục. Với trường mật khẩu hay dữ liệu nhạy cảm, bảo đảm không log giá trị trong callback. Không tạo UITextField mới ở mỗi body update chỉ để đổi kiểu bàn phím.

## 10. Mật khẩu: không chỉ chọn password keyboard

Một trường mật khẩu cần kết hợp:

- **Che nội dung** bằng control bảo mật phù hợp.
- Chọn input traits để tránh autocorrection/capitalization không mong muốn.
- Hỗ trợ **password manager/credential autofill** khi có thể.
- Không tiết lộ giá trị trong log, telemetry, crash report hoặc screenshot debug.
- Không giữ password quá lâu ở state chia sẻ, lưu trữ thường hoặc saved state.
- Validation phù hợp với chính sách xác thực; không tự hạn chế ký tự Unicode vô lý.

### 10.1. SwiftUI

~~~swift
import SwiftUI

struct PasswordFieldExample: View {
    @State private var password = ""

    var body: some View {
        SecureField("Mật khẩu", text: $password)
            .textContentType(.password)
            .submitLabel(.done)
    }
}
~~~

**SecureField** là ví dụ về hiển thị và input traits, không phải thiết kế quản lý secret hoàn chỉnh. Với **tạo mật khẩu**, xem xét textContentType dành cho new password theo chính sách app, tránh bật gợi ý sai ngữ nghĩa.

### 10.2. Compose

~~~kotlin
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation

@Composable
fun PasswordInput(
    password: String,
    onPasswordChange: (String) -> Unit
) {
    OutlinedTextField(
        value = password,
        onValueChange = onPasswordChange,
        label = { Text("Mật khẩu") },
        singleLine = true,
        keyboardOptions = KeyboardOptions(
            keyboardType = KeyboardType.Password
        ),
        visualTransformation = PasswordVisualTransformation()
    )
}
~~~

**PasswordVisualTransformation** che ký tự render, không tự mã hóa state, không bảo vệ khỏi mọi hình thức chụp màn hình và không thay authentication policy. Một số phiên bản Compose cung cấp API **SecureTextField** chuyên dụng; chọn API phù hợp với phiên bản thư viện và yêu cầu bảo mật của dự án.

## 11. OTP và mã xác minh một lần

Một mã xác minh **6 chữ số** nhìn giống một số nguyên nhưng về ngữ nghĩa là **chuỗi ký tự**: mã **003921** phải giữ đủ số 0 đầu. Khi OTP có thể chứa chữ cái, không được gợi ý Number keypad chỉ vì phiên bản trước toàn số.

| Nền tảng | Gợi ý nhập mã | Giới hạn và an toàn |
|---|---|---|
| **iOS SwiftUI/UIKit** | TextField với **textContentType(.oneTimeCode)** hoặc thuộc tính tương ứng, numberPad khi mã toàn số | OS/autofill gợi ý theo điều kiện; không đảm bảo code luôn hiện. |
| **Android Views/Compose** | KeyboardType.Number hoặc inputType number nếu mã toàn số; hỗ trợ Autofill/SMS Retriever/User Consent theo tích hợp | Không cần xin quyền đọc toàn bộ SMS chỉ để autofill OTP; không hứa SMS luôn tới. |
| **Mọi nền tảng** | Cho phép paste, nhập tay, đọc lỗi và yêu cầu mã mới | Server quyết định thời hạn, giới hạn thử sai, chống replay và xác thực. |

### 11.1. Ví dụ SwiftUI về gợi ý OTP

~~~swift
import SwiftUI

struct VerificationCodeInput: View {
    @State private var code = ""

    var body: some View {
        TextField("Mã xác minh", text: $code)
            .keyboardType(.numberPad)
            .textContentType(.oneTimeCode)
            .textInputAutocapitalization(.never)
    }
}
~~~

**Không auto-submit ngay khi một callback thấy đủ 6 ký tự** nếu sản phẩm cần review, hoặc nếu input có thể là một chuỗi autofill chưa được xác minh. Có thể chủ động xác minh khi người dùng yêu cầu, hoặc dùng flow tự động có trạng thái đang xử lý/idempotent và feedback rõ. Không log OTP hay lưu lâu trong preference.

## 12. Trường số: integer, decimal, tiền tệ và mã định danh

Các chuỗi nhìn như số có thể thuộc những domain khác nhau:

| Chuỗi đầu vào | Kiểu dữ liệu đúng thường gặp | Sai lầm |
|---|---|---|
| **000012** (mã tài sản) | String | Chuyển sang Int rồi mất bốn số 0 đầu. |
| **+84 90…** (điện thoại) | String đã chuẩn hóa theo chính sách liên hệ | Bỏ dấu + hoặc lưu thành Long. |
| **7** (số lượng nguyên) | Int/Long sau validation | Chấp nhận giá trị âm dù domain cấm. |
| **7,5** (số lượng lẻ, locale dùng dấu phẩy) | Decimal/giá trị có độ chính xác xác định | Gọi toDouble trực tiếp với dấu phẩy rồi báo sai. |
| **1.234,56** (một định dạng vùng) | Decimal với locale nhất quán | Xóa mọi dấu chấm/phẩy không xem ý nghĩa. |
| **123456** (OTP) | String | Làm lộ mã qua log hoặc lưu như dữ liệu nghiệp vụ dài hạn. |
| **01/02/2027** (ngày dạng text) | Ngày theo lịch/locale đã biết | Không rõ ngày 1 tháng 2 hay tháng 1 ngày 2. |

### 12.1. Số thập phân không nên chuyển qua Float cho tiền

Tiền tệ có yêu cầu precision và làm tròn theo nghiệp vụ. Nên dùng kiểu **Decimal/BigDecimal**, hoặc **minor currency units** theo đơn vị/scale được xác định, thay vì Float/Double cho việc tính tiền yêu cầu chính xác. Nếu có các đồng tiền với số chữ số thập phân khác nhau, không hardcode mọi khoản tiền thành hai chữ số sau dấu thập phân.

### 12.2. Dấu âm và dấu thập phân

Với số đo có thể âm, cần gợi ý bàn phím có dấu âm khi OS hỗ trợ; đồng thời cung cấp cách nhập thay thế nếu một IME không hiển thị dấu. Với số lượng phụ tùng chỉ cho giá trị không âm, không nên để ký tự **-** gây hiểu lầm, nhưng vẫn phải validate khi paste.

### 12.3. Không dùng một parser cho mọi ngữ cảnh

Một trường lưu “chi phí” và một trường lưu “số serial” có thể đều gồm chữ số nhưng **quy tắc khác nhau**. Chi phí cần số học và tiền tệ; serial cần bảo toàn ký tự chính xác, kể cả số 0 đầu, chữ hoa/thường theo quy ước hãng. Bàn phím số chỉ là lựa chọn input, không thể thay kiểu dữ liệu miền.

## 13. Ngày, giờ và danh mục: khi nào không nên mở bàn phím?

Chọn keyboard thích hợp là một kỹ năng; **biết lúc nào không nên dùng keyboard** còn quan trọng hơn. Với những trường có cấu trúc cố định, picker/selection control thường giảm số lần gõ và tránh nhập một chuỗi không thể diễn giải.

| Giá trị | Phương thức nhập thường phù hợp | Lưu ý nghiệp vụ |
|---|---|---|
| **Ngày kiểm tra** | DatePicker/DatePickerDialog hoặc picker trong form | Lưu **ngày lịch** nếu không có giờ, đừng vô tình chuyển ngày do UTC. |
| **Thời điểm kiểm tra** | Date-time input có múi giờ và calendar rõ | Xác định là giờ địa phương hay một instant UTC. |
| **Khoảng thời gian** | Chọn ngày/giờ bắt đầu và kết thúc | Kiểm tra thứ tự, DST, giới hạn thời gian. |
| **Trạng thái thiết bị** | Radio/menu/chip với danh sách trạng thái hữu hạn | Không yêu cầu người dùng gõ lại những giá trị có sẵn. |
| **Số lượng ít với giới hạn nhỏ** | Stepper/counter có thể kết hợp text input | Cần hỗ trợ giá trị lớn hoặc nhập chính xác bằng bàn phím nếu cần. |
| **Địa điểm trên bản đồ** | Map picker, địa chỉ được tìm/đối chiếu | Vẫn cho sửa tay và bảo vệ quyền location. |
| **Mã tài sản có barcode** | Scanner với đường nhập tay thay thế | Kết quả quét phải được kiểm tra, không mặc định đúng. |

### 13.1. SwiftUI DatePicker

~~~swift
import SwiftUI

struct InspectionDateInput: View {
    @State private var selectedDate = Date()

    var body: some View {
        DatePicker(
            "Ngày kiểm tra",
            selection: $selectedDate,
            displayedComponents: .date
        )
    }
}
~~~

**Date** của Foundation đại diện thời điểm, còn một “ngày không có giờ” là ngữ nghĩa lịch. Nếu backend chỉ cần ngày **2027-02-01**, cần chuẩn hóa thành một kiểu date-only/hợp đồng định dạng rõ ràng, không tùy tiện gửi **Date** ở UTC rồi phát sinh ngày trước đó trên máy chủ.

### 13.2. Android DatePicker

Android có các thành phần chọn ngày trong SDK/Material; chọn theo UI stack và phiên bản thực tế. Với Compose, có thể dùng Material date picker trong phiên bản thư viện hỗ trợ, hoặc gọi dialog tương thích. Ở tầng miền, quy đổi kết quả thành **LocalDate** nếu thực sự là ngày không có giờ; nếu lịch công việc gắn thời điểm, cần múi giờ và offset phù hợp.

**Không nhập chuỗi ngày kiểu 01/02/2027 mà không ghi rõ cách hiểu.** Ngày 01/02 có thể được một thiết bị diễn giải là ngày 1 tháng 2, thiết bị khác là tháng 1 ngày 2. Ngôn ngữ hiển thị và định dạng truyền dữ liệu nên được tách.

## 14. Locale, dấu phân cách và nhập số trong nhiều ngôn ngữ

Android/iOS hỗ trợ người dùng với các **locale** khác nhau. Bàn phím thập phân, grouping separator, chữ số và định dạng tiền tệ có thể thay đổi theo locale hoặc lựa chọn IME, không nhất thiết giống ngôn ngữ đang hiển thị của ứng dụng.

### 14.1. Một dữ liệu số có nhiều cách biểu diễn

| Ví dụ hiển thị | Ý nghĩa có thể có | Điều cần xác định |
|---|---|---|
| **1234.5** | Một nghìn hai trăm ba mươi tư phẩy năm | Có dùng dấu chấm thập phân không? |
| **1,234.5** | Cách nhóm nghìn trong một số locale | Có phải grouping comma và decimal dot? |
| **1.234,5** | Cách nhóm nghìn ở các locale khác | Có phải grouping dot và decimal comma? |
| **1 234,5** | Có thể dùng khoảng trắng làm grouping | Loại khoảng trắng và quy ước nhập là gì? |
| **001234** | Có thể là mã tài sản | Không tự parse thành số rồi mất số 0 đầu. |

**Không thay mọi dấu phẩy thành dấu chấm một cách mù quáng.** Chuỗi **1,234** có thể là một nghìn hai trăm ba mươi tư hoặc một phẩy hai ba bốn tùy locale. Nếu người dùng nhập theo locale của họ, hãy dùng parser theo đúng locale và chính sách UI; nếu dữ liệu truyền qua API, dùng một **canonical format tường minh** độc lập locale.

### 14.2. Kotlin: ví dụ parse theo locale có kiểm tra tiêu thụ toàn chuỗi

~~~kotlin
import java.math.BigDecimal
import java.text.DecimalFormat
import java.text.NumberFormat
import java.text.ParsePosition
import java.util.Locale

fun parseLocalDecimal(
    raw: String,
    locale: Locale
): BigDecimal? {
    val input = raw.trim()
    if (input.isEmpty()) return null

    val formatter = NumberFormat.getNumberInstance(locale)
        as? DecimalFormat ?: return null
    formatter.isParseBigDecimal = true

    val position = ParsePosition(0)
    val number = formatter.parse(input, position) as? BigDecimal
        ?: return null

    if (position.index != input.length || position.errorIndex >= 0) {
        return null
    }
    return number
}
~~~

**Giới hạn:** đây là ví dụ parser hoàn chỉnh về mặt **tiêu thụ chuỗi**, không phải validation cuối cùng của nghiệp vụ. NumberFormat có thể cho phép một số cách nhóm chữ số theo chính sách parser; cần kiểm tra riêng scale, dấu, range, số chữ số, ký tự không mong muốn và cách biểu diễn khi API yêu cầu nghiêm ngặt. Không tạo **Locale.getDefault()** rồi giả định nó chắc chắn khớp locale người dùng dùng để nhập nếu app có locale tùy chọn riêng.

### 14.3. iOS: NumberFormatter và Decimal

Trên iOS, **NumberFormatter** có thể parse chuỗi theo locale và numberStyle phù hợp; giá trị kết quả nên được chuyển sang **Decimal**/mô hình miền đúng precision thay vì dùng Double cho tiền. SwiftUI/UITextField vẫn cần giữ **chuỗi đang gõ** cho những trạng thái dở dang như **1,** và chỉ xác nhận khi đầu vào đủ điều kiện.

~~~swift
import Foundation

func parseLocalDecimal(
    _ text: String,
    locale: Locale
) -> Decimal? {
    let formatter = NumberFormatter()
    formatter.locale = locale
    formatter.numberStyle = .decimal
    formatter.generatesDecimalNumbers = true

    guard let number = formatter.number(from: text) else {
        return nil
    }
    return number.decimalValue
}
~~~

**Đừng coi hàm trên là strict input validator.** Tùy hành vi NumberFormatter, code sản xuất phải kiểm tra thêm ràng buộc định dạng, khoảng giá trị và việc xử lý toàn bộ chuỗi/những ký tự ngoài dự kiến, kèm unit test theo locale và thiết bị. Nó minh họa **parse theo locale**, không thay các quy tắc nghiệp vụ.

### 14.4. Quy tắc hiển thị sau khi parse

1. Trong lúc nhập, hiển thị chuỗi người dùng đang gõ để không làm con trỏ nhảy.
2. Khi blur/submit hợp lệ, chuyển sang domain value.
3. Khi hiển thị bản ghi đã lưu, format từ domain value theo locale và đơn vị phù hợp.
4. Trong API/database, dùng canonical representation được hợp đồng dữ liệu quy định.
5. Không đổi locale giữa lúc nhập rồi tự parse lại chuỗi cũ dưới locale mới mà không có chính sách chuyển đổi an toàn.

## 15. Validation: chọn thời điểm báo lỗi phù hợp

Validation trả lời **giá trị có hợp lệ theo yêu cầu không**, tách khỏi việc bàn phím có cho người dùng gõ tiện hay không.

### 15.1. Các tầng validation

| Tầng | Ví dụ | Hành vi UX |
|---|---|---|
| **Khi đang nhập** | Hạn chế độ dài hiển thị, hỗ trợ phát hiện lỗi rõ | Tránh báo đỏ liên tục cho giá trị đang dở có thể hoàn thành. |
| **Khi rời trường (blur)** | Email thiếu @, số lượng không hợp lệ | Hiển thị lỗi cạnh trường khi người dùng đã có cơ hội hoàn thiện. |
| **Khi nhấn Lưu/Gửi** | Kiểm tra tất cả trường bắt buộc và tương quan | Đưa focus đến lỗi đầu, giữ dữ liệu để sửa. |
| **Repository/domain** | Chuẩn hóa và kiểm tra invariant trước ghi | Không tin input từ UI luôn hợp lệ. |
| **Server** | Xác thực, phân quyền, business constraints | Không tin client kể cả khi keyboard phù hợp. |

### 15.2. Empty, null, zero và không áp dụng

Không coi bốn ý nghĩa này là một:

- **Rỗng chưa nhập:** người dùng chưa cung cấp giá trị.
- **Không áp dụng:** trường không cần cho loại báo cáo hiện tại.
- **Số 0:** một giá trị hợp lệ hoặc không hợp lệ tùy nghiệp vụ.
- **Lỗi parse:** người dùng đã nhập nhưng chuỗi không thể diễn giải.

Ví dụ số lượng phụ tùng có thể là **0** vì không thay gì, nhưng **rỗng** có thể nghĩa là chưa biết. Khi mã nghiệp vụ biến rỗng thành 0 trong onValueChange, app mất khả năng phân biệt hai trạng thái.

### 15.3. Hiển thị lỗi cạnh đúng trường

Thông báo “Dữ liệu không hợp lệ” ở cuối màn hình gây khó dùng. Hãy gắn lỗi với field, nói ngắn gọn **cần sửa gì**, ví dụ “Số lượng phải là số nguyên không âm” hay “Email chưa đúng định dạng”. Không dùng chỉ màu đỏ; phải có text/hint/semantics và thông báo phù hợp cho VoiceOver/TalkBack.

**Tránh validation quá mức** như bắt email chỉ chứa ký tự ASCII đơn giản theo regex lỗi thời, từ chối tên tiếng Việt hoặc tự biến số điện thoại thành một format của một quốc gia. Với dữ liệu được chuẩn hóa theo tiêu chuẩn bên ngoài, dùng thư viện/định nghĩa được kiểm thử phù hợp nghiệp vụ.

## 16. Focus, Next, Done và đường hoàn thành biểu mẫu

Một luồng nhập liệu tốt cho phép đi qua trường theo thứ tự hợp lý, dùng phím **Next** nếu có, và vẫn có nút hành động khi phím Next/Done không xuất hiện.

~~~mermaid
flowchart TD
    START["Focus trường hiện tại"] --> TYPE["Nhập / paste / autofill / bàn phím ngoài"]
    TYPE --> ACTION{"Người dùng muốn làm gì?"}
    ACTION -- "Next" --> NEXT["Đưa focus tới trường kế tiếp hợp lệ"]
    ACTION -- "Done" --> CLOSE["Đóng keyboard nếu phù hợp"]
    ACTION -- "Lưu" --> VALIDATE["Validate theo domain"]
    VALIDATE -- "Có lỗi" --> ERROR["Giữ text, hiển thị lỗi và focus trường cần sửa"]
    VALIDATE -- "Hợp lệ" --> SAVE["Ghi qua repository"]
    SAVE -- "Thành công" --> OK["Hiện Đã lưu trên thiết bị"]
    SAVE -- "Thất bại" --> RETRY["Giữ dữ liệu và có Retry"]
    NEXT --> TYPE
    CLOSE --> ACTION
~~~

### 16.1. Trạng thái nút Next và Done

| Vị trí | Keyboard action hợp lý | Hành vi |
|---|---|---|
| Email, còn trường phone sau | Next | Focus sang phone. |
| Số điện thoại, còn trường ghi chú | Next hoặc Done tùy bố cục | Đi sang ghi chú hoặc đóng keyboard khi cần. |
| Ghi chú nhiều dòng | Return để xuống dòng | Có nút Lưu tường minh; không gửi khi người dùng muốn xuống dòng. |
| Mật khẩu trong form đăng nhập | Done/Go theo ngữ nghĩa | Trigger hành động xác thực có validation, không gửi trùng. |
| Search | Search | Thực thi truy vấn tìm kiếm theo chính sách. |
| Decimal/phone pad trên iPhone | Có thể không có Return | Nút Tiếp tục/Lưu ở UI hoặc accessory phù hợp. |

### 16.2. Không ép focus sai thời điểm

Tự mở bàn phím ngay khi màn hình khởi động có thể che hướng dẫn, nút hành động hoặc gây khó chịu với VoiceOver. Chỉ tự focus khi tác vụ thật sự là nhập liệu ngay và người dùng kỳ vọng. Nếu validation thất bại, có thể focus trường lỗi đầu tiên, nhưng cần phối hợp với scroll/insets để trường đó còn nhìn thấy được.

### 16.3. Focus và identity

Trong danh sách biểu mẫu động, dùng **ID ổn định** của trường/bản ghi. Nếu dùng index làm key rồi thêm một hàng ở đầu, focus có thể nhảy sang giá trị khác. Trên Compose, **remember**/FocusRequester theo identity phù hợp; trên SwiftUI, **@FocusState** theo enum/ID giúp kiểm soát trường được focus. Cả hai vẫn phải quản lý trường bị xóa/ẩn và tránh giữ focus vào một node không còn hiển thị.

## 17. Bàn phím che nội dung: insets, scroll và viewport

Một form có thể hoạt động đúng khi bàn phím đóng nhưng mất nút Lưu khi IME mở. Điều này đặc biệt dễ xảy ra trên màn hình nhỏ, khi chữ lớn, trên điện thoại gập và khi người dùng đổi ngôn ngữ bàn phím.

### 17.1. Android Views và Compose

Trong ứng dụng Android dùng Views, hành vi resize/pan phụ thuộc **windowSoftInputMode**, edge-to-edge và cách app xử lý WindowInsets. Với Compose, có thể dùng các modifier như **imePadding** và thành phần cuộn phù hợp; khi focus trường ở cuối form, có thể cần cơ chế **BringIntoViewRequester** hoặc scroll tới trường.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun ScrollableReportForm(content: @Composable () -> Unit) {
    Column(
        modifier = Modifier
            .verticalScroll(rememberScrollState())
            .imePadding()
    ) {
        content()
    }
}
~~~

**Giới hạn:** đoạn mã chỉ minh họa một cột scroll được và nhận IME insets; ứng dụng edge-to-edge có thể cần phối hợp WindowInsets ở root để **không padding hai lần**, cùng chỗ đặt nút Lưu và hệ điều hướng. Nếu view con dùng Scaffold hoặc container đã tiêu thụ insets, cần đo lại thay vì thêm imePadding ở mọi nơi.

### 17.2. SwiftUI và UIKit

SwiftUI có cơ chế layout/keyboard avoidance theo container và phiên bản OS. Với form cuộn, cân nhắc **Form/ScrollView**, **safeAreaInset** cho nút quan trọng và phương án đóng bàn phím không làm mất dữ liệu. UIKit có thể theo dõi keyboard frame notifications để điều chỉnh scroll view/insets theo vòng đời, nhưng không nên hardcode chiều cao bàn phím.

~~~swift
import SwiftUI

struct ReportNoteForm: View {
    @State private var note = ""

    var body: some View {
        ScrollView {
            VStack(alignment: .leading) {
                Text("Ghi chú hiện trường")
                TextEditor(text: $note)
                    .frame(minHeight: 180)
            }
            .padding()
        }
        .safeAreaInset(edge: .bottom) {
            Button("Lưu bản nháp") {
                // Lưu qua repository thực tế.
            }
            .buttonStyle(.borderedProminent)
            .padding()
        }
    }
}
~~~

Đây là mẫu cấu trúc, không phải lời hứa nút luôn hiện trong mọi cấu hình; phải thử khi có bàn phím ngoài, iPhone SE/màn hình nhỏ, Dynamic Type lớn, landscape và split view. Nếu thêm shortcut **Done** trên toolbar bàn phím, đừng để đó là cách duy nhất kết thúc tác vụ.

### 17.3. Bàn phím vật lý và phương thức nhập thay thế

Một tablet có thể không hiển thị soft keyboard dù field đang focus. Do đó:

- Không xác định “đang nhập” chỉ dựa vào **keyboard visible**.
- Hỗ trợ Tab/Shift+Tab hoặc điều hướng bằng bàn phím theo môi trường và framework.
- Nút Lưu và lỗi phải truy cập được bằng focus/keyboard và công cụ trợ năng.
- Không cần tự mở soft keyboard khi phát hiện người dùng có hardware keyboard.
- Khi đổi từ bàn phím cứng sang phần mềm, bố cục phải thích ứng mà không reset text.

## 18. Autofill, gợi ý dữ liệu và quyền riêng tư

Autofill có thể giúp giảm gõ và lỗi, đặc biệt với email, username, password, số điện thoại hoặc địa chỉ. Nhưng nó phải được gắn **đúng ngữ nghĩa trường**, và việc đưa dữ liệu vào form vẫn cần validation.

| Dữ liệu | Hint/content type nên cân nhắc | Tránh |
|---|---|---|
| Email liên hệ | Email address | Chọn telephone number chỉ vì field chứa ký tự số. |
| Số điện thoại | Telephone number | Lưu thành Int/Long, bỏ dấu + và số 0 đầu. |
| Username | Username | Đánh đồng username với email khi hệ thống cho phép tên không phải email. |
| Mật khẩu hiện có | Password | Đưa vào telemetry và UI state không cần thiết. |
| Mật khẩu mới | New password nếu đúng flow tạo password | Dùng content type đăng nhập cho tạo tài khoản. |
| OTP | One-time code theo khả năng OS | Xin quyền đọc toàn bộ SMS không cần thiết. |
| Địa chỉ | Address-related hints phù hợp theo SDK | Tự điền và gửi mà người dùng chưa xem/đồng ý. |

### 18.1. Nguyên tắc bảo vệ dữ liệu

1. Không log mật khẩu, OTP, dữ liệu định danh cá nhân hoặc ảnh nhạy cảm trong callback TextField.
2. Không ghi những giá trị này vào saved UI state hay preference thiếu bảo vệ chỉ để khôi phục form.
3. Không chụp screenshot test có dữ liệu thật nếu không có quy trình xử lý an toàn.
4. Tôn trọng quyền truy cập vào autofill/credential provider; có đường nhập tay khi autofill vắng mặt.
5. Với dữ liệu đã điền tự động, cho người dùng xem/sửa trước khi gửi nếu nghiệp vụ cần.

## 19. Khi nhập bằng scanner, picker hoặc quyền hệ thống

Một trường “mã thiết bị” có thể có biểu tượng **Quét QR**. Thao tác này khác gõ text:

~~~text
Người dùng chọn Quét mã
    → ứng dụng kiểm tra/cấp quyền camera khi cần
    → mở workflow camera/scanner theo lifecycle
    → nhận chuỗi mã
    → kiểm tra schema/định dạng/độ tin cậy
    → cập nhật field state bằng ID ổn định
    → người dùng xem/sửa và lưu qua repository
~~~

Nếu bị từ chối quyền camera, form vẫn cần đường **Nhập mã bằng tay** nếu nghiệp vụ cho phép. Không tự xem mọi chuỗi QR là URL an toàn hoặc command đáng tin; dữ liệu quét vẫn cần validation và phân quyền khi gọi backend.

### 19.1. Chọn ảnh không đồng nghĩa phải xin quyền thư viện rộng

Trên Android, có **system Photo Picker** cho nhiều tình huống chọn ảnh không cần xin quyền truy cập rộng. Trên iOS, dùng cơ chế chọn ảnh hệ thống thích hợp như **PhotosPicker/PHPicker** khi phù hợp. Nếu người dùng phải chụp ảnh mới, camera permission và lifecycle là vấn đề riêng.

Khi nhận ảnh, ứng dụng cần lưu file/tham chiếu ở nơi có lifetime phù hợp với bản nháp. **URI tạm hoặc ảnh chỉ giữ trong composable/@State** không đủ làm bằng chứng rằng ảnh đã được lưu bền vững.

## 20. Lifecycle và lưu nháp trong lúc người dùng nhập

Người dùng có thể nhận cuộc gọi, chuyển sang ứng dụng bản đồ, khóa màn hình hoặc bị hệ điều hành kết thúc tiến trình khi đang điền form. Bàn phím phù hợp không giúp tránh mất dữ liệu nếu ownership sai.

### 20.1. Ba loại trạng thái cần tách

| Trạng thái | Ví dụ | Nơi sở hữu phù hợp |
|---|---|---|
| **Raw input UI** | Chuỗi **12,** đang gõ, focus/cursor | TextField/field state của editor theo lifetime phù hợp. |
| **Validated form/domain state** | Số lượng 12.5 hợp lệ, ID báo cáo | Editor model/ViewModel và domain use case. |
| **Saved draft** | Biên bản và ảnh đã xác nhận ghi | Repository/database/file bền vững. |

Không tự ghi raw input đã xác nhận sai vào kho nghiệp vụ mà không có trạng thái lỗi; đồng thời không được đánh mất dữ liệu người dùng đang nhập chỉ vì một render mới hoặc thay đổi orientation. Nếu sản phẩm cho phép **autosave**, cần có debounce/order/version và xác nhận thật, không chỉ một coroutine không ai sở hữu.

### 20.2. Ranh giới vòng đời

- **Android:** Activity/Fragment và Fragment **viewLifecycleOwner** có lifetime khác nhau; Compose composition có thể bị hủy khi View bị hủy. Form state quan trọng cần owner đủ sống và dữ liệu đã lưu phải nằm ở repository.
- **iOS:** SwiftUI view identity có thể thay khi cấu trúc điều hướng đổi; @State không phải persistence qua process death. UIKit UIViewController cũng có thể bị đóng. Cần chính sách lưu rõ.
- **Tác vụ nền:** WorkManager trên Android, BGTaskScheduler/những cơ chế được iOS hỗ trợ có giới hạn và điều kiện thực thi. **Không đặt lệnh gửi báo cáo trong callback hiện bàn phím, onFocus hay render.**

### 20.3. Giao thức lưu minh họa

~~~mermaid
flowchart TD
    IN["Người dùng nhập trường dữ liệu"] --> RAW["Raw text + selection trong editor state"]
    RAW --> VALIDATE["Parse và validate theo locale/domain"]
    VALIDATE -- "Lỗi" --> ERROR["Lỗi cạnh field, giữ raw input"]
    VALIDATE -- "Hợp lệ" --> READY["Form data đã chuẩn hóa"]
    READY --> SAVE["Command Lưu"]
    SAVE --> REPO["Repository ghi vào storage bền vững"]
    REPO -- "Thành công" --> LOCAL["Đã lưu trên thiết bị"]
    REPO -- "Thất bại" --> RETRY["Giữ dữ liệu, cho thử lại"]
    LOCAL --> QUEUE["Hàng đợi sync có idempotency"]
    QUEUE --> SERVER["Backend"]
    SERVER -- "Xác nhận" --> SYNCED["Đã đồng bộ"]
~~~

**IME Next/Done, SwiftUI onSubmit hay Compose KeyboardActions không được coi là sự kiện server xác nhận.** Một thao tác nhập chỉ tạo dữ liệu; lưu nháp và đồng bộ phải có command, lỗi và xác nhận riêng.

## 21. Kiến trúc form: tách input state khỏi business rules

Một màn hình có nhiều kiểu dữ liệu sẽ dễ bảo trì hơn khi tách **form field presentation** khỏi **form model** và **repository**.

~~~text
TextField / DatePicker / Barcode scanner
    → raw input + focus/selection
    → field parser và validator
    → form model với domain values
    → Save command / use case
    → repository
    → database / upload queue
~~~

### 21.1. Giao thức field state

~~~kotlin
data class FieldState<T>(
    val rawText: String,
    val parsedValue: T?,
    val errorMessage: String? = null,
    val hasBeenTouched: Boolean = false
)
~~~

Đây là mô hình tối giản để minh họa sự khác nhau giữa **rawText**, **parsedValue** và lỗi hiển thị, không nhất thiết phải dùng chính xác kiểu generic này trong mọi dự án. Với dữ liệu có selection hoặc IME composition phức tạp, field state cần thêm thông tin hoặc dùng API text state phù hợp.

Một form có thể quyết định chỉ hiển thị lỗi sau khi **hasBeenTouched** và người dùng blur, trong khi validation cuối cùng vẫn chạy khi bấm Lưu. Điều này tránh ô số lượng trống bị báo lỗi ngay lúc màn hình vừa mở.

### 21.2. State và event đơn hướng

| Hướng | Ví dụ | Bảo đảm cần có |
|---|---|---|
| Repository → FormModel | Tải bản nháp, trạng thái đã lưu | Không ghi đè raw input đang gõ mà không có merge policy. |
| FormModel → UI | Giá trị, field error, nút Lưu enabled | UI render theo state, không tự quyết định nghiệp vụ. |
| UI → FormModel | onEmailChanged, onQuantityChanged, onSave | Action có ý nghĩa, xử lý một lần theo contract. |
| FormModel → Repository | saveDraft(reportID, data) | Ghi có revision, phản hồi thành công/lỗi rõ. |
| Repository → Sync system | Enqueue đồng bộ nếu cần | Tránh tạo giao dịch trùng; biết khi nào server xác nhận. |

Không tạo listener tự ghi database ở mỗi lần **onValueChange** mà thiếu chính sách throttle/debounce/order. Nếu autosave được chọn, nó phải có hợp đồng về khi nào người dùng nhìn thấy **đã lưu** và những trường hợp mất điện/kill process có thể ảnh hưởng.

### 21.3. Đổi bản ghi khi form vẫn đang mở

Khi người dùng đang nhập biên bản A nhưng notification mở biên bản B:

1. Bảo vệ thay đổi của A theo chính sách lưu/đặt câu hỏi xác nhận.
2. Đổi owner/identity của editor sang ID B một cách có chủ đích.
3. Nạp raw display của B từ repository.
4. Kiểm tra quyền B trước khi hiển thị nội dung nhạy cảm.
5. Bỏ kết quả tải A đến muộn nếu không còn hợp lệ.

Nếu chỉ thay label từ A thành B nhưng giữ nguyên **@State/remember** của form A, nguy cơ là người dùng sửa nhầm dữ liệu của A trong màn hình B. Việc chọn keyboard đúng không khắc phục được lỗi state identity.

## 22. Ma trận kiểm thử thực tế cho kiểu bàn phím và cách nhập

Kiểm thử phải trải qua **các kiểu input** chứ không chỉ chạy một lần trên một bàn phím mặc định. Các ca sau là gợi ý cho iOS/Android, cần điều chỉnh theo domain rules của FieldNotes:

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| **K01 — Email** | Focus email trên Android/iPhone | Có gợi ý bàn phím email phù hợp, @ và dấu chấm dễ nhập. |
| **K02 — Email uppercase** | Nhập email bằng chữ hoa/đề xuất từ IME | App không tự sửa nội dung bất hợp lệ ngoài policy; validation phù hợp. |
| **K03 — Email paste** | Paste chuỗi chứa khoảng trắng/URL vào trường email | Có xử lý và thông báo lỗi, không dựa vào bàn phím để chặn. |
| **K04 — Phone plus** | Nhập số có dấu + và mã quốc gia | Không mất dấu +; không ép parse thành Int/Long. |
| **K05 — Phone formatting** | Nhập dấu cách, dấu ngoặc hoặc dấu gạch | Chuẩn hóa theo policy/lib chuyên dụng, không mất dữ liệu liên lạc. |
| **K06 — Asset leading zeros** | Nhập mã **000102A** | Lưu nguyên chuỗi hợp lệ, giữ số 0 đầu. |
| **K07 — Quantity integer** | Nhập số nguyên hợp lệ và giá trị vượt giới hạn | Validation/range theo domain; có lỗi dễ hiểu. |
| **K08 — Decimal comma** | Locale dùng dấu phẩy, nhập **1,5** | Parse đúng theo locale; không biến thành **15**. |
| **K09 — Decimal dot** | Locale dùng dấu chấm, nhập **1.5** | Không hiểu nhầm với grouping theo locale khác. |
| **K10 — Decimal partial** | Đang nhập **12,** hoặc **12.** | Cho phép trạng thái đang dở và không tự xóa separator. |
| **K11 — Numeric negative** | Trường có thể âm, thử ký tự **-** | Có cách nhập hợp lệ; khi không cho âm phải báo lỗi đúng. |
| **K12 — Decimal paste** | Paste **1.234,5** trong locale tương ứng | Không tự bỏ dấu sai; parser/validator xử lý có căn cứ. |
| **K13 — Money precision** | Nhập số tiền lớn có nhiều chữ số thập phân | Scale/rounding theo hợp đồng; không sai do Float. |
| **K14 — OTP leading zeros** | Nhập **003921** | Giữ đủ 6 ký tự, không biến thành số 3921. |
| **K15 — OTP autofill** | Nhận mã qua gợi ý OS khi điều kiện cho phép | Có thể điền thuận tiện, không yêu cầu đọc toàn bộ SMS. |
| **K16 — OTP fallback** | Không có SMS/autofill | Vẫn paste/nhập tay được, có Retry/resend theo chính sách. |
| **K17 — Password** | Focus và nhập mật khẩu | Ký tự được che đúng; không auto-capitalize không mong muốn. |
| **K18 — Password autofill** | Dùng credential provider hoặc không dùng | Login vẫn hoạt động; không ghi password vào log. |
| **K19 — Long note** | Gõ ghi chú tiếng Việt nhiều dòng | Enter thêm dòng, IME không làm mất dấu và con trỏ đúng. |
| **K20 — Vietnamese IME** | Gõ nhanh văn bản có dấu, sửa giữa chuỗi | Không phá IME composition hoặc tự bỏ dấu. |
| **K21 — Next** | Nhấn Next từ email | Focus đúng field kế tiếp, không submit toàn form. |
| **K22 — No Return key** | Focus phone/decimal pad iOS | Vẫn có nút Tiếp tục/Lưu truy cập được. |
| **K23 — Keyboard insets** | Focus field cuối trên màn hình nhỏ | Field, lỗi và nút quan trọng không bị che không thể thao tác. |
| **K24 — Hardware keyboard** | Dùng bàn phím vật lý với Tab, Return, paste | Không phụ thuộc soft keyboard visibility. |
| **K25 — Voice input** | Nhập bằng voice input hoặc trợ năng | Validation và text vẫn đúng, không crash. |
| **K26 — Autofill** | Điền email/phone từ OS | Trường đúng được điền; người dùng có thể sửa và lưu. |
| **K27 — Locale switch** | Đổi locale giữa các lượt nhập | Giá trị đã lưu giữ ngữ nghĩa; chuỗi hiển thị được format phù hợp. |
| **K28 — Offline draft** | Nhập khi không có mạng và bấm Lưu | Repository xác nhận lưu cục bộ, không báo đã đồng bộ. |
| **K29 — Interruption** | Đang gõ rồi nhận cuộc gọi/chuyển app | Giữ giá trị theo policy, không nhảy con trỏ hay gửi trùng. |
| **K30 — Process death** | Lưu nháp, đưa app nền rồi OS kết thúc process | Dữ liệu đã cam kết lưu được phục hồi từ nguồn bền vững. |
| **K31 — Permission denied** | Từ chối camera, thử quét mã | Có đường nhập mã tay/fallback, không crash. |
| **K32 — Accessibility** | Dùng VoiceOver/TalkBack với lỗi validation | Nhãn, lỗi, focus và hành động được đọc/tiếp cận đúng. |
| **K33 — Tablet layout** | Mở form trên iPad/Android tablet, xoay/chia cửa sổ | Không mất text hoặc focus sai trường vì layout đổi. |
| **K34 — Clipboard edge** | Paste ký tự lạ, xuống dòng vào single-line field | Có validation/fallback; không lộ dữ liệu hay crash. |

### 22.1. Test trên những môi trường nào?

- **Android:** emulator cùng ít nhất một thiết bị thật, API level mục tiêu, Gboard và nếu người dùng có nhu cầu thì một IME khác, portrait/landscape, edge-to-edge, font scale lớn.
- **iOS:** Simulator và thiết bị iPhone thật, keyboard tiếng Việt và English, phone/decimal pad, Dynamic Type lớn, bàn phím ngoài trên iPad nếu có, VoiceOver.
- **Dữ liệu:** có bản nháp offline, có bản nháp đã đồng bộ, không có quyền camera, có/không có autofill, nhiều locale.
- **Mạng:** online ổn định, offline, mất mạng giữa lúc lưu/gửi, phản hồi backend đến muộn.

**Không có một kết quả bàn phím duy nhất cho mọi IME.** Kiểm thử cần ghi rõ OS, phiên bản, keyboard app, locale, keyboard hardware và môi trường chạy. So sánh logic/khả năng hoàn tất tác vụ quan trọng hơn việc bắt mọi nhà sản xuất hiển thị đúng cùng một dấu phím.

## 23. Kịch bản nghiệm thu theo Gherkin

~~~gherkin
Feature: Chọn cách nhập và giữ dữ liệu đúng trên Android và iOS

  Scenario: Nhập email dễ dàng và kiểm tra độc lập bàn phím
    Given kỹ thuật viên đang mở form tạo báo cáo
    When kỹ thuật viên chọn trường Email liên hệ
    Then ứng dụng yêu cầu kiểu bàn phím email phù hợp
    And người dùng có thể paste hoặc nhập bằng bàn phím vật lý
    And địa chỉ được validation khi cần chứ không chỉ dựa vào keyboard type

  Scenario: Mã tài sản giữ số không ở đầu
    Given mã tài sản hợp lệ có thể chứa số 0 đầu và chữ cái
    When kỹ thuật viên nhập mã "000102A"
    And bấm Lưu
    Then repository lưu đúng chuỗi "000102A"
    And không tự biến mã thành một số nguyên

  Scenario: Số thập phân theo locale
    Given thiết bị dùng locale có dấu phẩy thập phân
    When kỹ thuật viên nhập số lượng "12,5"
    And xác nhận biểu mẫu
    Then giá trị được parse và validate theo locale hợp lệ
    And ứng dụng không lưu nhầm thành giá trị 125

  Scenario: Numeric keyboard không có Return
    Given kỹ thuật viên đang nhập số điện thoại trên iPhone
    And bàn phím hiện tại không có phím Return
    When kỹ thuật viên muốn hoàn tất biểu mẫu
    Then có nút Tiếp tục hoặc Lưu truy cập được
    And không cần dựa vào sự kiện Return để lưu dữ liệu

  Scenario: IME tiếng Việt không bị phá composition
    Given kỹ thuật viên dùng bộ gõ tiếng Việt
    When nhập và sửa giữa câu "Kiểm tra thiết bị"
    Then dấu và nội dung được giữ chính xác
    And con trỏ không bị reset vô cớ bởi bộ lọc onChange

  Scenario: Lưu bản nháp offline rồi khôi phục
    Given kỹ thuật viên đang ngoại tuyến
    And form có số lượng, ghi chú và mã thiết bị hợp lệ
    When kỹ thuật viên chọn Lưu và repository xác nhận thành công
    And hệ điều hành kết thúc tiến trình khi app ở nền
    And kỹ thuật viên mở lại ứng dụng
    Then bản nháp được nạp từ lưu trữ bền vững
    And ứng dụng không báo "Đã đồng bộ" khi backend chưa xác nhận

  Scenario: OTP không dựa vào quyền đọc SMS rộng
    Given người dùng cần nhập mã xác minh
    When autofill không khả dụng hoặc người dùng không chọn autofill
    Then người dùng vẫn có thể nhập và paste mã bằng tay
    And ứng dụng không yêu cầu quyền đọc toàn bộ SMS chỉ để cho nhập mã
    And server chịu trách nhiệm xác minh và hạn dùng mã

  Scenario: Quyền camera bị từ chối
    Given kỹ thuật viên chưa cho phép dùng camera
    When chọn nút quét mã thiết bị
    Then ứng dụng xử lý trạng thái quyền hệ thống đúng cách
    And cung cấp đường nhập mã thủ công nếu quy trình cho phép
    And không tự coi kết quả quét hay chuỗi nhập là quyền truy cập dữ liệu
~~~

## 24. Bài thực hành: form báo cáo thiết bị FieldNotes

### 24.1. Dữ kiện

Nhóm phát triển FieldNotes cho Android và iOS. Một kỹ thuật viên cần tạo biên bản với các trường sau (đây là **quy tắc giả định của bài tập**, không phải tiêu chuẩn bắt buộc của mọi sản phẩm):

| Trường | Bắt buộc? | Quy tắc mẫu | Input gợi ý |
|---|---|---|---|
| **Tên thiết bị** | Có | Văn bản tiếng Việt hoặc tên kỹ thuật không rỗng | Text bình thường. |
| **Mã tài sản** | Có | Chữ và số, được phép có số 0 đầu | Text hỗ trợ nhập ký tự ASCII khi thực sự cần, kèm quét mã tùy chọn. |
| **Email liên hệ** | Không | Nếu có thì kiểm tra định dạng email | Email keyboard/autofill. |
| **Điện thoại** | Không | Nếu có thì có thể chứa + và mã quốc gia | Phone keypad; lưu String. |
| **Ngày kiểm tra** | Có | Ngày lịch không mang giờ | DatePicker theo locale. |
| **Số lượng vật tư** | Có | Số nguyên không âm, được phép 0 | Number keypad; validation số nguyên. |
| **Khối lượng đo** | Không | Số thập phân không âm theo locale, đơn vị kg | Decimal keypad; parse về Decimal. |
| **Chi phí dự kiến** | Không | Tiền tệ theo policy nội bộ | Decimal input hoặc control tiền tệ. |
| **Ghi chú** | Không | Văn bản nhiều dòng có dấu tiếng Việt | Multiline, Enter tạo dòng. |
| **Ảnh chứng minh** | Không | Ảnh được lưu bền vững khi thêm | System picker/camera có fallback. |

Kỹ thuật viên có thể **không có mạng**, dùng **IME tiếng Việt**, nhận **cuộc gọi** khi đang nhập, và chuyển giữa điện thoại/tablet. Khi nhấn Lưu, ứng dụng chỉ được báo “Đã lưu trên thiết bị” sau khi repository xác nhận ghi thành công. Server xác nhận đồng bộ sau đó theo tiến trình riêng.

**Dữ liệu thử:**

| Test ID | Field | Giá trị nhập | Kỳ vọng |
|---|---|---|---|
| **T1** | Mã tài sản | **000127A** | Giữ nguyên bảy ký tự. |
| **T2** | Số lượng vật tư | **0** | Hợp lệ vì đề bài cho phép 0. |
| **T3** | Số lượng vật tư | **-1** | Không hợp lệ. |
| **T4** | Khối lượng đo | **1,25** | Hợp lệ nếu locale thập phân dùng dấu phẩy. |
| **T5** | Ghi chú | **Đã kiểm tra đường ống.** | Giữ dấu tiếng Việt. |
| **T6** | Email liên hệ | Chuỗi thiếu @ | Báo lỗi khi xác thực field/submit. |
| **T7** | Ngày kiểm tra | Chọn từ DatePicker | Lưu theo ngữ nghĩa ngày lịch. |
| **T8** | Số điện thoại | **+84 901 234 567** | Giữ khả năng biểu diễn mã quốc gia, chuẩn hóa theo policy. |

### 24.2. Nhiệm vụ

1. Chọn phương thức nhập, keyboard type, autofill hint và IME action cho tất cả trường; giải thích **lý do từ ngữ nghĩa dữ liệu**.
2. Viết một **Compose ContactFields** dùng KeyboardOptions, KeyboardActions và di chuyển focus email → phone.
3. Viết một **SwiftUI ContactForm** có keyboardType, textContentType, FocusState và nút Tiếp tục độc lập với Return.
4. Viết **Android XML EditText** cho email, số điện thoại, số lượng và ghi chú; chọn inputType/imeOptions đúng.
5. Phân biệt **mã tài sản**, **số lượng nguyên** và **khối lượng decimal** ở tầng miền.
6. Thiết kế parser số decimal theo locale; cho phép input đang dở như **1,** khi người dùng chưa submit.
7. Viết validation cho T1–T8, tách lỗi format, range và bắt buộc; không tự biến rỗng thành 0.
8. Phác thảo **state machine lưu nháp**: editing → validating → saving → saved/error; tách trạng thái đồng bộ backend.
9. Thiết kế cách giữ raw input và con trỏ khi đổi layout/nhận cuộc gọi; xác định điều kiện lưu bền vững.
10. Viết ít nhất **tám ca kiểm thử** gồm paste, OTP/hardware keyboard nếu tính năng hỗ trợ, locale decimal, IME tiếng Việt, no-Return, offline, process death và accessibility.
11. Nêu đường fallback nếu camera permission bị từ chối và chính sách lưu ảnh chọn từ picker.
12. Đề xuất những chỉ số UX nên theo dõi để cải thiện form mà không log thông tin liên hệ hoặc ghi chú thật.

### 24.3. Gợi ý tự đối chiếu

- Không dùng Number cho mã tài sản hoặc điện thoại, không làm mất số 0 đầu.
- Email có bàn phím phù hợp nhưng vẫn validation, paste và hardware keyboard đều hoạt động.
- Numeric pad trên iOS không làm người dùng mắc kẹt vì thiếu phím Done.
- Giá trị decimal được parse theo locale và lưu dưới dạng phù hợp precision.
- Không lọc dấu tiếng Việt hoặc ép chuyển String thành số ngay mỗi lần onChange.
- Ngày được chọn bằng picker và lưu đúng ý nghĩa date-only.
- Trường lỗi có thông điệp rõ và có thể được đọc bằng công cụ trợ năng.
- Lệnh Lưu độc lập với keyboard Done, chỉ báo thành công khi repository ghi bền vững.
- Ảnh/biên bản không được giữ duy nhất trong @State hoặc remember.
- Có kiểm thử người dùng ngoại tuyến, nhận cuộc gọi, process death và quyền bị từ chối.

## 25. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Tất cả trường đều dùng keyboard mặc định | Khó nhập @, số hoặc dấu + | Chọn theo ngữ nghĩa dữ liệu. |
| Dùng numeric keyboard như validation | Paste/hardware keyboard đưa dữ liệu sai vào form | Validation độc lập trong domain/server. |
| Lưu điện thoại, OTP, mã tài sản bằng Int/Long | Mất số 0 đầu, dấu + hoặc mã chứa chữ | Lưu String và chuẩn hóa có quy tắc. |
| Tự xóa mọi ký tự không phải ASCII | Phá tên và ghi chú tiếng Việt | Hỗ trợ Unicode/IME composition. |
| Ép format text ở mọi lần gõ | Nhảy cursor và khó nhập decimal | Giữ raw input; format khi blur/submit. |
| Tự thay dấu phẩy thành chấm | Nhầm nhóm nghìn với dấu thập phân | Parse theo locale/hợp đồng input. |
| Dùng Float/Double tính tiền không kiểm soát | Sai số làm tròn | Decimal/BigDecimal hoặc minor units theo currency. |
| Đánh đồng rỗng với số 0 | Mất phân biệt chưa nhập và giá trị 0 | Field state rõ raw/null/parsed. |
| Dùng email keyboard để ép email hợp lệ | Không kiểm được địa chỉ sai định dạng | Validator đúng mức; không regex quá chặt. |
| Không có nút Lưu ngoài phím Return | Mắc kẹt với phonePad/decimalPad | Nút hành động trong UI/accessory. |
| Dùng Enter của ghi chú nhiều dòng để gửi form | Mất khả năng xuống dòng | Enter là newline; lưu bằng action riêng. |
| Không quản lý focus/keyboard insets | Trường cuối/nút Lưu bị che | Scroll, insets và focus hợp lý. |
| Không thử keyboard vật lý | Không dùng được Tab/Submit khi soft keyboard ẩn | Test cả hardware và trợ năng. |
| Mật khẩu chỉ đặt Password keyboard | Text vẫn có thể hiển thị/được log | Secure input + privacy + credential semantics. |
| OTP lưu số nguyên hoặc log để debug | Mất số 0 đầu, rò mã | String tạm, không log, server verify. |
| Tự xin quyền SMS đọc toàn bộ để nhập OTP | Tăng rủi ro riêng tư/permission | Dùng API autofill/consent phù hợp và nhập tay. |
| Date nhập text thiếu định dạng | Nhầm ngày/tháng và múi giờ | Date picker và date-only/timezone model đúng. |
| Raw input chỉ giữ trong một View bất kỳ | Mất khi màn hình bị dựng lại | Form model/owner phù hợp và save policy. |
| Nhấn Done tự báo “Đã đồng bộ” | UI nói sai tình trạng backend | Tách input, lưu cục bộ và xác nhận server. |
| Cho quét mã nhưng không có fallback khi denied | Bị chặn tác vụ không cần thiết | Nhập tay nếu nghiệp vụ cho phép. |
| Chỉ kiểm thử trên một IME/locale | Lỗi với Gboard, tiếng Việt, decimal separator | Test matrix đa thiết bị/locale/input mode. |

## 26. Tài liệu kỹ thuật và nguồn tham khảo

Khi áp dụng ví dụ, nên đối chiếu tài liệu chính thức tương ứng phiên bản SDK:

- [Android Developers — Text fields trong Compose](https://developer.android.com/develop/ui/compose/text/user-input): nội dung TextField, state và nhập văn bản.
- [Android Developers — KeyboardOptions](https://developer.android.com/reference/kotlin/androidx/compose/foundation/text/KeyboardOptions): chọn kiểu bàn phím và IME action.
- [Android Developers — KeyboardActions](https://developer.android.com/reference/kotlin/androidx/compose/foundation/text/KeyboardActions): xử lý hành động IME trong Compose.
- [Android Developers — KeyboardType](https://developer.android.com/reference/kotlin/androidx/compose/ui/text/input/KeyboardType): các loại keyboard hint.
- [Android Developers — Android inputType](https://developer.android.com/reference/android/widget/TextView#attr_android:inputType): inputType trên View/XML.
- [Android Developers — Window insets trong Compose](https://developer.android.com/develop/ui/compose/system/insets): xử lý IME và system bars.
- [Android Developers — Autofill framework](https://developer.android.com/identity/autofill/autofill-framework): autofill và cách điền dữ liệu được OS hỗ trợ.
- [Apple — UITextInputTraits](https://developer.apple.com/documentation/uikit/uitextinputtraits): đặc điểm bàn phím, secure text và return key.
- [Apple — SwiftUI keyboardType](https://developer.apple.com/documentation/swiftui/view/keyboardtype(_:)): gợi ý bàn phím cho trường SwiftUI.
- [Apple — SwiftUI textContentType](https://developer.apple.com/documentation/swiftui/view/textcontenttype(_:)): ngữ nghĩa autofill/content.
- [Apple — SwiftUI FocusState](https://developer.apple.com/documentation/swiftui/focusstate): quản lý focus khai báo.
- [Apple — SwiftUI DatePicker](https://developer.apple.com/documentation/swiftui/datepicker): nhập ngày/giờ.
- [Apple — NumberFormatter](https://developer.apple.com/documentation/foundation/numberformatter): parse/format số theo locale.

Một số tài liệu thay đổi URL hoặc cấu trúc theo cập nhật SDK. Không sử dụng API chỉ vì ví dụ nhắc tới nếu **deployment target, minSdk hoặc dependency của dự án** chưa hỗ trợ; kiểm chứng trên thiết bị và IME thực tế.

## 27. Tổng kết

**Chọn bàn phím là chọn một công cụ hỗ trợ nhập phù hợp với ý nghĩa dữ liệu, không phải chọn validator.** Email, điện thoại, số nguyên, thập phân, mật khẩu, OTP, mã thiết bị, ngày tháng và ghi chú có đặc điểm khác nhau; một số trường tốt nhất dùng picker hoặc scanner thay vì bàn phím. Trên Android, sử dụng inputType/imeOptions hoặc Compose KeyboardOptions/KeyboardActions; trên iOS, dùng keyboardType, textContentType, submitLabel, FocusState hoặc UITextInputTraits. Nhưng phải luôn có **validation độc lập, parser theo locale, xử lý IME composition, focus và insets**, cùng đường nhập thay thế khi bàn phím không có phím Done hoặc permission bị từ chối. Cuối cùng, dữ liệu đang gõ là UI state, dữ liệu đã xác nhận lưu thuộc repository và trạng thái đồng bộ chỉ đến từ backend. Khi các trách nhiệm được tách đúng, biểu mẫu của ứng dụng Android/iOS sẽ dễ nhập, an toàn với dữ liệu và ổn định qua đổi bàn phím, chuyển ứng dụng, offline và process death.
