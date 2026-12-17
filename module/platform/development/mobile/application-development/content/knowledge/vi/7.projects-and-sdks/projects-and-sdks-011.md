# Đọc tài liệu SDK, deprecation và hướng dẫn di trú

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tìm đúng **API reference**, **guide**, **release notes**, **behavior changes** và **migration guide** cho phiên bản SDK đang dùng.
2. Đọc một mục API theo các yếu tố quan trọng: phạm vi nền tảng, phiên bản khả dụng, hợp đồng tham số/kết quả, luồng thực thi, quyền truy cập, vòng đời và ghi chú **deprecated**.
3. Phân biệt **deprecated**, **removed**, **breaking change**, **thay đổi hành vi theo target** và **cảnh báo công cụ**.
4. Lập kế hoạch di trú SDK cho Android/iOS có kiểm soát: kiểm kê, kiểm chứng tương thích, nâng từng phần, kiểm thử trên thiết bị và chuẩn bị đường khôi phục.
5. Đánh giá tác động khi dùng SDK gốc hoặc Flutter, React Native, Kotlin Multiplatform và các plugin tích hợp nền tảng.
6. Ghi lại bằng chứng và quyết định kỹ thuật để người khác có thể tái kiểm tra sau khi SDK phát hành phiên bản mới.

**Bối cảnh:** Khi thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS, nhóm phụ thuộc vào SDK, công cụ build, thư viện, quyền truy cập, cơ chế lưu trữ ngoại tuyến và lịch thực thi nền. Một đoạn mã từng chạy ổn định có thể phát sinh cảnh báo deprecated, không biên dịch sau khi nâng cấp hoặc vẫn biên dịch nhưng hành xử khác trên hệ điều hành mới. Kỹ năng quan trọng là **đọc đúng tài liệu cho đúng môi trường và kiểm chứng thay đổi bằng thực nghiệm**.

## 1. Tài liệu SDK giải quyết những câu hỏi khác nhau

SDK (*Software Development Kit*) là tập hợp API, công cụ và tài nguyên phục vụ xây dựng ứng dụng cho một nền tảng hoặc framework. **SDK documentation** không phải một tài liệu duy nhất; từng loại tài liệu trả lời một câu hỏi khác nhau.

| Loại tài liệu | Câu hỏi chính | Khi nào đọc? |
| --- | --- | --- |
| **Overview / Getting Started** | SDK dùng làm gì, điều kiện cài đặt nào? | Khi bắt đầu tích hợp hoặc học tính năng mới |
| **API reference** | Lớp/hàm/thuộc tính này nhận gì, trả gì, có sẵn từ phiên bản nào? | Khi viết code, sửa lỗi compile, kiểm tra deprecated |
| **Guide / Codelab / Sample** | Dùng API đúng trong một luồng thực tế như thế nào? | Khi cần vòng đời, callback, quyền, trạng thái hoặc ví dụ tích hợp |
| **Release notes / Changelog** | Phiên bản mới đã thêm, đổi và sửa gì? | Trước mỗi lần nâng SDK, compiler, framework hoặc plugin |
| **Behavior changes** | Ứng dụng cũ sẽ chạy khác đi ở điều kiện nào? | Khi nâng Android targetSdk, iOS/Xcode hoặc OS trên thiết bị |
| **Migration / Upgrade guide** | Di chuyển từ cách cũ sang cách mới theo thứ tự nào? | Khi gặp breaking change hoặc khuyến nghị thay API |
| **Compatibility / Requirements** | Phiên bản IDE, compiler, Gradle, SDK, OS, thư viện nào tương thích? | Trước khi thay toolchain hoặc thêm dependency |
| **Security / Privacy guidance** | Quyền, dữ liệu nhạy cảm và thông tin khai báo có yêu cầu nào? | Khi dùng camera, vị trí, Keychain/Keystore, thông báo hoặc dữ liệu người dùng |
| **Known issues / Issue tracker** | Có lỗi đã biết, giới hạn hoặc giải pháp tạm thời nào? | Khi code đúng tài liệu nhưng chỉ lỗi trên một nhóm thiết bị/phiên bản |

Ví dụ: một mục **API reference** có thể nói hàm lập lịch công việc hỗ trợ tham số thời điểm dự kiến, nhưng **guide** về nền lại nêu hệ điều hành quyết định thời gian thực thi. Đọc một chữ ký hàm mà bỏ qua điều kiện nền có thể tạo ra cam kết sai với sản phẩm.

### 1.1. Thứ tự ưu tiên nguồn

Khi cần ra quyết định, hãy ưu tiên:

1. **Tài liệu chính thức, đúng phiên bản, đúng sản phẩm**, bao gồm API reference và migration guide.
2. **Release notes, ghi chú thay đổi hành vi, tài liệu yêu cầu hệ thống** của nhà cung cấp SDK hoặc chủ dự án mã nguồn mở.
3. **Ví dụ và kiểm thử chính thức**, đối chiếu với SDK đang dùng.
4. **Mã nguồn, annotation deprecation, header/metadata và test thực tế** khi tài liệu chưa nói rõ.
5. **Issue tracker và thảo luận cộng đồng** để nhận diện ca đặc biệt, nhưng phải xác minh lại với phiên bản và môi trường của mình.

Một blog hoặc câu trả lời từ nhiều năm trước có thể đúng tại thời điểm xuất bản nhưng không còn đúng với toolchain mới. Ngược lại, tài liệu “latest” có thể mô tả API **chưa tồn tại ở SDK đang được dự án khóa phiên bản**.

### 1.2. Ba phạm vi phiên bản phải ghi riêng

Đừng chỉ ghi “ứng dụng dùng Android mới” hay “Swift mới”.

- **Phiên bản công cụ phát triển:** Android Studio, Android Gradle Plugin (AGP), Gradle, JDK, Kotlin plugin; hoặc Xcode, Swift compiler và các công cụ quản lý package.
- **Phiên bản API/SDK dùng để biên dịch:** Android compileSdk, AndroidX và các thư viện; hoặc iOS SDK trong bản Xcode thực tế đang sử dụng.
- **Phiên bản hệ điều hành mà ứng dụng chạy và mục tiêu hỗ trợ:** Android minSdk/targetSdk, mức Android trên máy; iOS deployment target và bản iOS của thiết bị.

Ba nhóm có quan hệ nhưng **không đồng nghĩa**. Một hàm có thể biên dịch với SDK mới nhưng không có trên thiết bị chạy OS cũ; một thay đổi Android có thể chỉ kích hoạt khi **targetSdk** đạt mức nhất định.

## 2. Đọc một trang API reference theo quy trình

Thay vì sao chép nhanh đoạn code đầu tiên, dùng bảng câu hỏi cố định:

| Điều phải đọc | Câu hỏi để tự kiểm tra |
| --- | --- |
| **Tên đầy đủ** | API thuộc package/module/framework nào? Có trùng tên với thư viện khác không? |
| **Chữ ký** | Input, output, nullability/optional, generic, asynchronous callback, exception/error là gì? |
| **Availability** | Có từ API level/OS nào? Có khác biệt theo nền tảng hoặc kiến trúc CPU không? |
| **Deprecated/Replacement** | Trạng thái deprecated xuất hiện từ khi nào; có hướng thay thế chính thức không? |
| **Điều kiện gọi** | Có yêu cầu main thread, Activity/Scene, quyền truy cập, login/session hay cấu hình manifest/entitlement không? |
| **Vòng đời** | Nếu app vào nền, Activity bị tái tạo hoặc Task bị hủy, callback và tài nguyên còn hiệu lực không? |
| **Tài nguyên** | Có phải đóng stream, giải phóng listener, giữ hoặc sao chép file/URI không? |
| **Lỗi và hủy** | Có thể phát sinh lỗi nào; người dùng hủy được xem như lỗi hay kết quả bình thường? |
| **Bảo mật/riêng tư** | Dữ liệu được gửi/lưu ở đâu, thông báo quyền và chính sách truy cập ra sao? |
| **Hướng dẫn liên quan** | Trang API có liên kết guide, sample, migration hay known issues không? |

### 2.1. Ví dụ đọc API bộ chọn ảnh

Yêu cầu: người dùng chọn ảnh để đính kèm vào biên bản, có thể tiếp tục tải ảnh lên sau khi rời màn hình.

Đọc tài liệu bộ chọn ảnh không chỉ để biết **làm thế nào mở picker**. Phải trả lời thêm:

- API hỗ trợ Android/iOS và các phiên bản mục tiêu nào?
- Người dùng hủy picker trả về gì?
- Kết quả là **URI/URL tham chiếu** hay nội dung tệp? Quyền truy cập tồn tại bao lâu?
- Nếu cần tải lên khi app đã được đưa vào nền, có cần **sao chép ảnh vào vùng lưu trữ do ứng dụng quản lý** hay cơ chế giữ quyền truy cập được nền tảng cho phép?
- Có cần xin quyền toàn bộ thư viện ảnh không, hay bộ chọn hệ thống đã giải quyết nhu cầu?
- Có xử lý ảnh lớn, xoay ảnh, metadata vị trí và dữ liệu cá nhân không?

Một ví dụ chạy được trong màn hình đơn giản **chưa chứng minh** ứng dụng có thể tải tệp đó vào ngày hôm sau sau khi tiến trình bị hệ điều hành kết thúc.

### 2.2. Ghi chú kết quả đọc tài liệu

Một bản ghi ngắn giúp người khác tái kiểm tra:

~~~text
Tính năng: Chọn ảnh cho biên bản
API được khảo sát: <tên đầy đủ + link tài liệu chính thức>
SDK / framework: <phiên bản đang build>
OS mục tiêu: <danh sách phiên bản hoặc dải được hỗ trợ>
Yêu cầu quyền: <đã xác nhận từ guide>
Giới hạn vòng đời: <đã xác nhận hoặc chưa biết>
Cách xử lý hủy: <đã xác nhận từ API>
Điều kiện lưu tệp lâu dài: <đã thử nghiệm>
Trạng thái deprecation: <không / có + phiên bản>
Thời điểm kiểm chứng: <ngày thực tế>
Bằng chứng: <test / PR / tài liệu>
~~~

Không điền “đã xác nhận” khi mới suy đoán. Ghi **chưa kiểm chứng** và tạo một tác vụ thử nghiệm nhỏ cho phần còn thiếu.

## 3. Phân biệt deprecated, removed và breaking change

**Deprecation** là thông báo API/cách làm không còn được khuyến nghị cho mã mới hoặc có kế hoạch thay thế. Mức hỗ trợ, thời điểm gỡ bỏ và mức độ cấp bách **tùy nhà cung cấp và phiên bản**.

| Khái niệm | Có thể vẫn biên dịch? | Điều cần làm |
| --- | --- | --- |
| **Deprecated** | Thường có, nếu API vẫn hiện diện | Đọc lý do, replacement, phiên bản, phạm vi hỗ trợ và kế hoạch thay thế |
| **Removed** | Có thể không, với SDK đã loại API | Thay lời gọi hoặc đổi dependency; kiểm tra đường tương thích |
| **Breaking API change** | Thường phát sinh lỗi compile hoặc hợp đồng không tương thích | Đọc migration guide, sửa chữ ký, kiểu dữ liệu, init, lifecycle hoặc cấu hình |
| **Behavior change** | Có thể vẫn biên dịch và chạy | Kiểm thử hành vi trên OS/target mới; đặc biệt permissions, background, privacy |
| **Deprecated dependency** | Có thể vẫn build nhưng rủi ro bảo trì/bảo mật | Kiểm tra tình trạng hỗ trợ, phiên bản thay thế và lộ trình di trú |
| **Security advisory** | Không nhất thiết phát cảnh báo compile | Ưu tiên phân loại rủi ro và nâng bản vá theo quy trình an toàn |

**Deprecated không có nghĩa “bị xóa ngay phiên bản kế tiếp”.** Cũng không có nghĩa “cứ bỏ qua mãi cũng được”. Thời hạn hỗ trợ và đường thay thế phải tìm từ thông báo chính thức.

### 3.1. Cách đọc thông báo deprecation

Khi thấy cảnh báo trong IDE:

1. Ghi **tên API đầy đủ**, đường dẫn và số vị trí xuất hiện trong mã nguồn.
2. Mở định nghĩa hoặc tài liệu chính thức; đọc **since/deprecated version**, **replacement** và lý do.
3. Kiểm tra replacement có cùng ngữ nghĩa không: input, output, threading, kết quả hủy và quyền.
4. Kiểm tra replacement đòi OS tối thiểu hoặc dependency mới nào.
5. Tìm migration guide và known issues áp dụng cho phiên bản của dự án.
6. Xếp mức ưu tiên dựa trên rủi ro: security, build failure, behavior, compliance, UX, chi phí kỹ thuật.
7. Viết kế hoạch thay đổi và ca kiểm thử, không chỉ làm cảnh báo biến mất.

Một câu như **“Use newApi instead”** trong annotation chưa chắc mô tả đầy đủ cách chuyển callback, thời điểm đăng ký hoặc cách lưu trạng thái giữa các lần tái tạo UI.

### 3.2. Deprecation có thể được công cụ biểu diễn thế nào?

**Kotlin** có annotation **@Deprecated** và có thể chỉ định **ReplaceWith**:

~~~kotlin
@Deprecated(
    message = "Hãy dùng createNote()",
    replaceWith = ReplaceWith("createNote(text)")
)
fun saveNote(text: String) = createNote(text)

fun createNote(text: String) {
    // Triển khai mới
}
~~~

Đây là ví dụ **API do ứng dụng tự định nghĩa**, không khẳng định một Android SDK cụ thể đã deprecate các hàm này. Gợi ý ReplaceWith hỗ trợ chỉnh mã; vẫn phải kiểm tra kết quả và tác dụng phụ.

**Swift** hỗ trợ thuộc tính availability/deprecation:

~~~swift
@available(*, deprecated, renamed: "createNote(_:)")
func saveNote(_ text: String) {
    createNote(text)
}

func createNote(_ text: String) {
    // Triển khai mới
}
~~~

Với SDK Apple, thông báo deprecation có thể đi cùng điều kiện hệ điều hành và gợi ý thay thế. Không được suy luận chỉ từ tên hàm mới rằng nó tương thích với mọi iPhone còn được hỗ trợ.

**Java**, **Dart**, **TypeScript** và các ngôn ngữ khác cũng có cơ chế đánh dấu deprecated trong source/doc hoặc cảnh báo tooling, nhưng cú pháp, độ nghiêm trọng và hỗ trợ tự động sửa khác nhau. Hãy đọc hướng dẫn **đúng ngôn ngữ + công cụ phân tích** đang chạy.

## 4. Android: hiểu minSdk, compileSdk và targetSdk

Trong dự án Android, ba thuộc tính này giải quyết **ba bài toán khác nhau**:

| Thuộc tính | Ý nghĩa thực tế | Điều thường cần kiểm tra khi thay đổi |
| --- | --- | --- |
| **minSdk** | Mức Android thấp nhất ứng dụng tuyên bố hỗ trợ/có thể cài theo cấu hình | Tỷ lệ thiết bị bị loại khỏi hỗ trợ; kiểm tra API runtime và phương án fallback |
| **compileSdk** | Bộ Android API dùng để **biên dịch** mã ứng dụng | Khả năng nhìn thấy API mới và cảnh báo deprecation; sự tương thích với AGP/toolchain |
| **targetSdk** | Mức Android mà ứng dụng tuyên bố đã thiết kế và kiểm thử theo hành vi nền tảng tương ứng | **Behavior changes**, permissions, restrictions và yêu cầu phát hành của cửa hàng ứng dụng |

Ví dụ khái niệm, **không phải file Gradle chạy trực tiếp**:

~~~text
minSdk     = mức Android thấp nhất nhóm còn hỗ trợ
compileSdk = mức API SDK dùng khi biên dịch
targetSdk  = mức hành vi Android ứng dụng nhắm đến
~~~

Một ứng dụng có thể biên dịch bằng SDK mới trong khi vẫn hỗ trợ các máy có API level thấp hơn, nhưng gọi API chỉ có trên OS mới **phải kiểm tra khả dụng ở runtime** hoặc dùng API tương thích. Không dùng compileSdk như bằng chứng mọi điện thoại đều có API.

### 4.1. Đọc những tài liệu nào trước khi nâng Android SDK?

Theo thứ tự thực hành:

1. **Android release notes** và các mục **Behavior changes for all apps** / **Changes for apps targeting...** tương ứng.
2. **Android SDK Upgrade Assistant / version-upgrade guidance** để nắm yêu cầu toolchain và những thay đổi đã biết.
3. **API diff** hoặc trang reference của API bị ảnh hưởng; xem deprecation và replacement.
4. **Compatibility** của AGP, Gradle, Kotlin, JDK, AndroidX, Compose và các plugin liên quan.
5. **Permissions/privacy** liên quan tính năng: camera, vị trí, ảnh, thông báo, nền.
6. **Play publishing requirements** tại thời điểm phát hành, kiểm tra trực tiếp từ tài liệu chính thức.

Không thay đồng thời tất cả các thành phần mà không ghi nhận những phiên bản nào đã được thử cùng nhau. Khi build lỗi, nhóm cần biết lỗi do AGP, Kotlin, Gradle, một thư viện AndroidX hay thay đổi target behavior.

### 4.2. Ví dụ API: chuyển từ startActivityForResult

Trong AndroidX Activity, cách làm mới được hướng dẫn cho việc nhận kết quả từ Activity là **Activity Result APIs**, thay cho các luồng cũ dựa trên **startActivityForResult / onActivityResult**.

Đoạn Kotlin sau minh họa việc chọn ảnh với **ComponentActivity** và contract **GetContent**:

~~~kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class EditReportActivity : ComponentActivity() {

    private val selectImage = registerForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri != null) {
            acceptSelectedImage(uri)
        } else {
            // Người dùng hủy: giữ nguyên biểu mẫu.
        }
    }

    private fun acceptSelectedImage(uri: Uri) {
        // Đọc nội dung bằng ContentResolver theo quyền đã cấp.
        // Nếu cần tải lên về sau, lưu bản sao bền vững phù hợp.
    }

    private fun openImagePicker() {
        selectImage.launch("image/*")
    }
}
~~~

**Điều cần rút ra từ migration guide:**

- Việc đăng ký launcher liên quan vòng đời và phải thực hiện theo **quy tắc đăng ký của Activity/Fragment**, không chỉ đổi tên lời gọi.
- Kết quả có thể là **null** khi người dùng không chọn; đó không nhất thiết là lỗi hệ thống.
- URI nhận được không mặc nhiên là đường dẫn tệp có quyền truy cập vĩnh viễn.
- Nếu công việc upload phải tồn tại sau khi màn hình đóng, xem xét sao chép nội dung vào vùng lưu do ứng dụng quản lý và lưu metadata hàng đợi theo chính sách.
- Khi dùng Jetpack Compose, có API tích hợp phù hợp với composable và vòng đời; **không đưa nguyên mẫu Activity ở trên vào mọi màn hình Compose**.

Ví dụ chỉ minh họa việc đọc tài liệu và nhận diện những phần cần kiểm chứng; chưa có giao diện gọi openImagePicker, xử lý kích thước tệp hoặc xin các quyền khác khi nghiệp vụ yêu cầu. Với tình huống chỉ chọn ảnh, cần đánh giá **Android Photo Picker** và các contract tương ứng theo mức OS và nhu cầu, tránh đòi quyền ảnh rộng một cách không cần thiết.

### 4.3. Một thay đổi không làm compile fail vẫn có thể phá trải nghiệm

Giả sử sau khi nâng **targetSdk**, cách xin quyền hoặc chính sách nền thay đổi. Mã vẫn build và unit test vẫn xanh nhưng:

- Người dùng không nhận được thông báo như trước.
- Dữ liệu upload bị trì hoãn do điều kiện tác vụ nền.
- File người dùng chọn không còn truy cập được sau khi app đóng.
- Một màn hình không được hiển thị đúng khi thay đổi cấu hình.

Vì vậy, checklist nâng Android phải có **instrumentation/UI tests và kiểm tra trên thiết bị thật** ở những luồng phụ thuộc OS; không dừng ở lint/build.

## 5. iOS: phân biệt Xcode, iOS SDK, deployment target và runtime

Trong hệ sinh thái Apple, cần đọc bảng **Xcode SDK and system requirements** để hiểu:

- Phiên bản **Xcode** và macOS phù hợp.
- Phiên bản **iOS SDK** được bundle cùng Xcode.
- Dải **deployment target** có thể cấu hình.
- Khả năng hỗ trợ thiết bị thật và simulator.
- Phiên bản **Swift compiler/language mode** liên quan.

**Deployment target** là mức iOS tối thiểu mà ứng dụng dự định chạy. Biên dịch với SDK mới **không** bảo đảm API mới có trên iOS cũ.

### 5.1. Đọc availability của API Swift

Một đoạn Swift minh họa bảo vệ đường gọi API chỉ có từ iOS 16:

~~~swift
import SwiftUI
import PhotosUI

@available(iOS 16.0, *)
struct ModernPhotoPicker: View {
    @State private var selected: PhotosPickerItem?

    var body: some View {
        PhotosPicker(selection: $selected, matching: .images) {
            Text("Chọn ảnh")
        }
    }
}
~~~

Trong màn hình có hỗ trợ iOS cũ hơn, nơi gọi view này cần **kiểm tra phiên bản** và cung cấp nhánh tương thích phù hợp:

~~~swift
if #available(iOS 16.0, *) {
    ModernPhotoPicker()
} else {
    Text("Cần một luồng chọn ảnh tương thích iOS cũ")
}
~~~

Nhánh **Text** trong ví dụ là chỗ đánh dấu cần thiết kế fallback, **không phải giải pháp sản phẩm hoàn chỉnh**. Nếu ứng dụng thật sự hỗ trợ iOS thấp hơn, cần triển khai luồng chọn ảnh tương thích theo tài liệu chính thức. Đồng thời, chọn ảnh và đọc nội dung ảnh là hai thao tác: phải xử lý hủy, dung lượng, quyền và vòng đời của dữ liệu đã chọn.

### 5.2. Khi Xcode phát cảnh báo deprecated

Với một phương thức Swift/Objective-C bị deprecate:

1. Mở **API reference** và phần **Availability**: deprecation gắn với iOS/macOS nào?
2. Đọc gợi ý **renamed** hoặc thay API và các phần liên quan (async, callback, main actor, quyền).
3. Xác định **deployment target**: replacement có tồn tại ở phiên bản thấp nhất không?
4. Nếu phải hỗ trợ OS cũ, thiết kế đường **#available** hoặc abstraction có implementation phù hợp cho từng hệ.
5. Kiểm thử trên thiết bị hoặc simulator đại diện cho **iOS thấp nhất còn hỗ trợ** và một phiên bản mới được nhóm chọn.
6. Đọc **Xcode release notes** về Swift compiler, signing, build settings và những thay đổi công cụ.

Không tự động thay một callback bằng async/await nếu code mới làm thay đổi thời điểm hoàn tất, luồng gọi hoặc hành vi hủy mà chưa kiểm thử.

### 5.3. Quyền, entitlement và chính sách phát hành

Khi một API mới đụng tới camera, vị trí, ảnh, Bluetooth, notification, Keychain hoặc tác vụ nền, tài liệu thường không chỉ nằm ở trang lớp/hàm. Cần kiểm tra thêm:

- **Info.plist privacy usage descriptions** và cơ chế xin quyền ở runtime, nếu loại API yêu cầu.
- **Entitlements/capabilities** của app nếu tính năng cần.
- Quy định lưu/đọc **Keychain** hoặc tệp bảo vệ.
- Giới hạn **BackgroundTasks**, sự kiện vòng đời và điều kiện OS.
- Yêu cầu ký ứng dụng, provisioning và quy trình phát hành phù hợp.

Việc một API có sẵn trên SDK **không đồng nghĩa ứng dụng đã được cấp quyền sử dụng** hoặc sẽ được chạy ở nền theo mọi điều kiện.

## 6. Migration guide là kế hoạch chuyển hợp đồng, không chỉ đổi tên API

Một hướng dẫn di trú tốt cần đọc theo những chiều sau:

| Chiều thay đổi | Trước/sau có thể khác gì? | Câu hỏi kiểm thử |
| --- | --- | --- |
| **Chữ ký** | Tên, tham số, kiểu trả về, generic, nullability | Mã có compile và xử lý đúng kiểu lỗi không? |
| **Thời điểm thực thi** | Sync → async, callback → stream, actor/main thread | UI có bị block hoặc gọi sai thread không? |
| **Vòng đời** | Đăng ký trước/sau tạo màn hình, release tài nguyên | Xoay màn hình, background, app bị OS kết thúc có ổn không? |
| **Permission/privacy** | Quyền được xin khác, dữ liệu giới hạn hơn | Người dùng từ chối/rút quyền thì sao? |
| **Dữ liệu** | Format, schema, ID, cache, migration | Nâng app có giữ được dữ liệu cũ không? |
| **Network/behavior** | Retry, timeout, error codes, redirect | Tác vụ thất bại có được báo đúng và phục hồi không? |
| **Compatibility** | OS tối thiểu, compiler, binary ABI, plugin bridge | Có phá bản build Android/iOS khác không? |
| **Build/release** | Gradle plugin, Xcode settings, signing | CI và app store pipeline còn hoạt động không? |

### 6.1. Tài liệu “breaking changes” có giới hạn thời gian

Một migration guide thường được viết **cho một bước chuyển cụ thể**, ví dụ từ phiên bản A sang B. Giải pháp tạm thời được khuyến nghị ở B **có thể đã thay đổi** khi dự án chuyển tiếp lên C. Khi di trú nhiều phiên bản:

1. Xác định phiên bản **đang có** và phiên bản **đích**.
2. Đọc **tất cả bước thay đổi cần đi qua**, đặc biệt các breaking changes ở phiên bản trung gian.
3. Khi tài liệu có workaround, kiểm tra nó còn phù hợp ở phiên bản đích không.
4. Đối chiếu với API reference **của phiên bản đích**.
5. Dùng công cụ sửa mã tự động nếu nhà cung cấp hỗ trợ, nhưng vẫn review diff và chạy test.

Ví dụ, Flutter ghi rõ tài liệu breaking changes được viết cho từng thời điểm phát hành và workaround cũ có thể không còn phù hợp về sau. Vì thế **chạy một lệnh upgrade** không thay thế việc đọc migration guide.

## 7. Quy trình nâng cấp SDK có kiểm soát

### Bước 1 — Chụp hiện trạng và lý do nâng

Ghi lại baseline trước khi sửa:

- Phiên bản SDK và toolchain ở **Android** và **iOS**.
- Các thư viện chính, lockfile và plugin.
- Phiên bản OS tối thiểu và các thiết bị mục tiêu.
- Trạng thái build, test, crash, quyền và phát hành hiện tại.
- Lý do nâng: yêu cầu phát hành, bảo mật, tính năng mới, lỗi cần sửa, hết hỗ trợ.

**Không nên đặt mục tiêu “nâng mọi thứ lên mới nhất”** khi chưa có giới hạn và tiêu chí kiểm chứng. Đích phải là một tập phiên bản đã xác định.

### Bước 2 — Kiểm kê phần chịu ảnh hưởng

Dùng tìm kiếm trong mã, cảnh báo compile/lint và công cụ phân tích dependency để ghi:

| Thành phần | Hiện trạng | Khả năng ảnh hưởng |
| --- | --- | --- |
| API deprecated | Lời gọi tại các module màn hình, service | Sửa chữ ký, vòng đời, behavior |
| Native SDK | Camera, notification, storage, background | Permission và runtime behavior |
| Build tool | AGP/Gradle/JDK hoặc Xcode/Swift | Lỗi build, signing, cấu hình |
| Thư viện bên thứ ba | AndroidX, KMP, Flutter plugin, RN module | Tương thích phiên bản và mã native |
| Dữ liệu lưu trên máy | SQLite, Room, Core Data/SwiftData, file | Migration schema và khả năng đọc dữ liệu cũ |
| CI/CD | Runner, cache, certificates, provisioning | Build release và ký app |
| Backend contract | API, auth, idempotency, versioning | Lỗi tương tác và đồng bộ |

Nếu thư viện cũ không còn được duy trì, chỉ thay version có thể không đủ; cần cân nhắc di trú thư viện hoặc thay thiết kế.

### Bước 3 — Đánh giá rủi ro theo tính năng, không theo số warning

Ưu tiên:

1. Lỗi bảo mật, mất dữ liệu, hỏng đăng nhập, permission không đúng.
2. Thay đổi có khả năng phá build/phát hành hoặc yêu cầu store.
3. Behavior changes ảnh hưởng người dùng trên OS mới.
4. Deprecation có thông báo thời hạn gỡ bỏ, API không còn hỗ trợ.
5. Cảnh báo ít ảnh hưởng hiện tại nhưng làm tăng chi phí bảo trì.

Một cảnh báo deprecated xuất hiện ở 100 chỗ có thể xử lý bằng một abstraction; một thay đổi behavior ở **một** dòng lưu dữ liệu cũng có thể gây mất dữ liệu. Số warning không phải thang ưu tiên duy nhất.

### Bước 4 — Lập kế hoạch di trú và vùng ảnh hưởng

Chia thay đổi sao cho review được:

- Cập nhật **toolchain** cần thiết và xác nhận build cơ bản.
- Cập nhật **dependency** theo compatibility matrix.
- Di trú **API/SDK** theo nhóm chức năng, giữ unit test/integration test.
- Kiểm tra các luồng có state: authentication, camera, file, offline, background, push.
- Kiểm tra việc phát hành, backward compatibility và thu thập telemetry.

Không nhất thiết cập nhật từng thành phần hoàn toàn độc lập nếu nhà cung cấp yêu cầu nâng đồng bộ một cặp phiên bản. Nhưng phải ghi rõ **những thay đổi có phụ thuộc nhau** và các bước kiểm chứng ở từng mốc.

### Bước 5 — Triển khai bằng thay đổi nhỏ, có thể đối chiếu

- Dùng nhánh/PR phù hợp, giải thích **before → after** và nguồn tài liệu.
- Duy trì compatibility wrapper nếu cần hỗ trợ OS cũ.
- Tránh chạy công cụ auto-fix rồi commit toàn bộ mà không review những thay đổi quan trọng.
- Không che mọi cảnh báo bằng annotation suppress; nếu buộc giữ API cũ, ghi lý do, phạm vi và trigger gỡ bỏ.
- Với database, di trú schema phải kiểm tra dữ liệu thật từ phiên bản cũ; code mới compile không chứng minh dữ liệu cũ đọc được.

### Bước 6 — Kiểm thử theo ma trận môi trường

~~~mermaid
flowchart TD
    A["Chốt phiên bản đích + baseline"] --> B["Đọc changelog / behavior / migration"]
    B --> C["Kiểm kê API, plugin, build, dữ liệu"]
    C --> D["Cập nhật từng nhóm có phụ thuộc rõ"]
    D --> E["Build + unit / integration tests"]
    E --> F{"Đạt?"}
    F -- "Chưa" --> G["Khoanh vùng diff + sửa lỗi"]
    G --> D
    F -- "Đạt" --> H["Thiết bị Android/iOS<br/>OS cũ và mới"]
    H --> I{"Hành vi và dữ liệu đúng?"}
    I -- "Chưa" --> G
    I -- "Đạt" --> J["Release có kiểm soát + telemetry"]
    J --> K["Theo dõi / rollback hoặc fix forward"]
~~~

Ma trận tối thiểu nên bao gồm **OS thấp nhất còn hỗ trợ** và **OS mới trong phạm vi kiểm thử**, cộng với thiết bị có đặc điểm quan trọng với tính năng (camera, quyền, bộ nhớ, vùng lưu trữ, mạng chập chờn).

### Bước 7 — Phát hành và theo dõi

Các chỉ số nên theo dõi sau release:

- Crash và lỗi ứng dụng theo OS, phiên bản app và thiết bị.
- Tỷ lệ đăng nhập/khôi phục phiên thành công.
- Lỗi permission, camera/file picker, navigation và background task.
- Tỷ lệ lưu local thất bại, hàng đợi đồng bộ tồn đọng, xung đột hoặc trùng dữ liệu.
- Hiệu năng khởi động, điều hướng, tiêu thụ tài nguyên quan trọng.
- Lỗi phát hành, signing, symbolication và khả năng gửi bản sửa.

**Rollback** trên mobile không giống rollback server: người dùng có thể đã cài phiên bản mới và dữ liệu đã được migration. Cần chuẩn bị **backward-compatible schema, feature flag hoặc phương án fix forward** khi phù hợp; đừng hứa có thể ép mọi máy quay về phiên bản trước ngay lập tức.

## 8. Ví dụ thực tế: đọc deprecation và di trú bộ chọn ảnh Android

**Tình huống minh họa:** Một app Android cũ dùng startActivityForResult để chọn ảnh; nhóm nâng thư viện Activity, thấy cảnh báo deprecated và muốn chuyển sang cách được khuyến nghị.

### 8.1. Phân tích sai thường gặp

Thay tên phương thức nhưng không đọc phần lifecycle có thể dẫn đến:

- Launcher được đăng ký sai thời điểm.
- Callback nhận kết quả khi trạng thái màn hình không còn giống lúc mở picker.
- Người dùng bấm Hủy bị xem là lỗi.
- URI được giữ trong bộ nhớ nhưng upload background không còn quyền đọc.
- Ảnh lớn được đọc toàn bộ trên main thread gây giật ứng dụng.

Đây là lý do **API reference + guide + thực nghiệm** phải đi cùng nhau.

### 8.2. Ma trận trước/sau cần xác nhận

| Đặc tính | Luồng cũ | Luồng mới cần xác minh |
| --- | --- | --- |
| Mở picker | Intent + request code | Activity Result launcher + contract phù hợp |
| Nhận kết quả | onActivityResult xử lý request code và result | Callback nhận kiểu trả về do contract định nghĩa |
| Hủy thao tác | Kiểm tra result và data | Kiểm tra giá trị kết quả rỗng/null tùy contract |
| Vòng đời | Cần xử lý hồi phục ở Activity/Fragment | Tuân thủ quy tắc đăng ký launcher, quản lý state theo lifecycle |
| Quyền với nội dung ảnh | Tùy nguồn URI/Intent và quyền được cấp | Vẫn phải hiểu chính sách URI và thời hạn truy cập |
| Khả năng gửi sau khi app đóng | Không mặc định đảm bảo | Cần bản sao bền vững/giải pháp quyền phù hợp và outbox nếu yêu cầu |

**Tiêu chí nghiệm thu:** chọn ảnh thành công; hủy không làm mất form; từ chối hoặc thu hồi quyền được xử lý; xoay màn hình hoặc tái tạo Activity không làm mất nội dung đã lưu; sau khi đóng app, công việc upload vẫn truy cập được bản sao ảnh đúng chính sách; không ghi dữ liệu cá nhân ra log.

## 9. Ví dụ thực tế: đọc availability khi thêm chức năng iOS mới

**Tình huống minh họa:** Sản phẩm muốn dùng một API SwiftUI chỉ xuất hiện ở phiên bản iOS mới, nhưng một phần người dùng vẫn dùng iOS thấp hơn.

### 9.1. Quy trình đọc tài liệu

1. Đọc mục **Availability** trên Apple Developer Documentation.
2. Đối chiếu với **deployment target** và danh sách thiết bị đang được hỗ trợ.
3. Kiểm tra phiên bản Xcode/Swift đang build có nhận diện API hay không.
4. Thiết kế nhánh **#available** và thực hiện fallback thật nếu tiếp tục hỗ trợ iOS cũ.
5. Kiểm thử cả nhánh mới và nhánh cũ với dữ liệu, quyền, VoiceOver và trạng thái bị hủy.
6. Ghi rõ trong ADR hoặc quyết định tính năng khi nào được phép bỏ fallback.

Nếu đội quyết định **tăng deployment target** thay vì giữ fallback, đó là quyết định sản phẩm về tập người dùng không còn được hỗ trợ; cần có dữ liệu và phê duyệt phù hợp.

### 9.2. Đừng nhầm “có API mới” với “nên dùng API đó ngay”

Một API mới có thể đem lại UX tốt hơn nhưng:

- Chưa có trên OS tối thiểu của sản phẩm.
- Cần entitlements hoặc cơ chế quyền khác.
- Thay đổi ngữ nghĩa async/hủy và vòng đời.
- Thư viện đa nền tảng chưa hỗ trợ đầy đủ.
- Khi dùng file hoặc dữ liệu nhạy cảm, phải kiểm chứng cơ chế bảo vệ và khôi phục.

Nếu chưa có phương án tương thích hoặc chưa thể kiểm thử, việc tạm giữ API cũ **có thể là quyết định có lý do**, nhưng phải ghi rõ phạm vi, nguy cơ và mốc đánh giá lại.

## 10. Di trú SDK trong Flutter, React Native và Kotlin Multiplatform

Việc dùng framework đa nền tảng làm giảm mã trùng lặp nhưng không biến SDK Android/iOS thành một hệ đồng nhất.

### 10.1. Flutter

Khi nâng Flutter:

- Đọc **Flutter Upgrade**, **Breaking changes and migration guides**, phiên bản Dart và yêu cầu dự án.
- Kiểm tra **pubspec.yaml**, lockfile, các package/plugin và native Android/iOS integration.
- Dùng công cụ như **flutter pub outdated**, các lệnh upgrade và **dart fix** khi phù hợp, nhưng đọc diff và kiểm thử vì không phải thay đổi nào cũng được sửa tự động.
- Kiểm tra Android build/Gradle, iOS/Xcode, permissions, background behavior và plugin registration.
- Đối chiếu guide với **phiên bản đích**; không dùng workaround của release cũ mà chưa xác minh lại.

Ví dụ: plugin camera có thể cập nhật API Dart nhưng đồng thời thay yêu cầu cấu hình iOS hoặc Android. Test widget chạy tốt không chứng minh camera và hệ thống lưu tệp trên thiết bị thật hoạt động đúng.

### 10.2. React Native

Khi nâng React Native:

- Đọc **Upgrading to New Versions**, release notes và **Upgrade Helper** giữa **hai phiên bản cụ thể**.
- Đánh giá dependency JavaScript, Android Gradle project, Xcode/iOS project và các native modules.
- Với Expo, làm theo **hướng dẫn tương thích phiên bản Expo SDK/React Native** tương ứng; không giả định cập nhật từng package tự do là an toàn.
- Kiểm tra thay đổi template cấu hình, native integration, performance, navigation và các SDK thiết bị.
- Kiểm thử đường gọi từ TypeScript/JavaScript sang native trên **cả Android lẫn iOS**.

Không chỉ nhìn lỗi TypeScript: một native module có thể build ở một hệ và lỗi ở hệ còn lại.

### 10.3. Kotlin Multiplatform (KMP) và Compose Multiplatform

Khi nâng KMP:

- Xem khả năng tương thích của **Kotlin compiler, Gradle/AGP, plugin Multiplatform, Compose Multiplatform và target**.
- Kiểm tra thư viện dùng trong **commonMain** có hỗ trợ cả Android/iOS theo mức tối thiểu đã chấp nhận.
- Test code gọi từ Swift, bridge bất đồng bộ/lỗi và kết quả được export; tránh giả định mọi exception Kotlin được chuyển sang Swift theo cùng một cách.
- Đánh giá phần **platform-specific implementation**: camera, permissions, Keychain/Keystore, background scheduler.
- Chạy cả test logic dùng chung và build/test sản phẩm iOS thật, không chỉ biên dịch Android.

### 10.4. Bảng trách nhiệm sau nâng

| Kiểu dự án | Phần có thể dùng chung | Phần vẫn cần xác minh riêng |
| --- | --- | --- |
| Android/iOS native | Đặc tả API, quy tắc nghiệp vụ và test contract | Toolchain, UI, permission, lifecycle, signing |
| KMP + native UI | Domain/use case, dữ liệu và hợp đồng dùng chung | Swift integration, UI iOS, API Android, scheduler |
| Flutter | Phần lớn UI và logic Dart | Plugin native, manifest/Info.plist, camera, background, build |
| React Native | Phần lớn JavaScript/TypeScript và UI component | Native module, SDK, build config và vòng đời mỗi OS |

**Kết luận kỹ thuật:** Dù tỷ lệ dùng chung mã cao, mỗi lần nâng cấp vẫn phải có **hai đường kiểm chứng Android/iOS**.

## 11. Mẫu hồ sơ di trú SDK

Một kế hoạch migration có thể dùng cấu trúc Markdown như sau:

~~~markdown
# Migration: <SDK/framework> từ <phiên bản A> sang <phiên bản B>

## Vì sao cần nâng
- Yêu cầu sản phẩm/cửa hàng/bảo mật/lỗi đang gặp:
- Hạn chót thực tế:
- Chủ sở hữu:

## Hiện trạng
- Android: minSdk, compileSdk, targetSdk, AGP, Gradle, JDK, Kotlin:
- iOS: Xcode, iOS SDK, deployment target, Swift:
- Framework/plugins/lockfile:
- CI/build baseline và phiên bản app đang phát hành:

## Tài liệu và bằng chứng
- API reference:
- Release notes / behavior changes:
- Migration guide:
- Known issues:
- Ngày xác minh và phiên bản được dùng:

## Kiểm kê rủi ro
- APIs deprecated/removed:
- Permission/privacy:
- Lifecycle/background:
- Local database/schema:
- Native plugins và build:
- Phát hành/rollback:

## Kế hoạch thay đổi
1. <thay toolchain nếu cần>
2. <thay API và cấu hình theo hướng dẫn>
3. <test các nhánh và di trú dữ liệu>
4. <release theo quy trình được chấp thuận>

## Tiêu chí đạt
- Build Android/iOS:
- Unit/integration/UI tests:
- Thiết bị OS thấp nhất + mới:
- Không mất dữ liệu và không báo sai trạng thái:
- Lỗi/crash và hiệu năng sau phát hành:

## Kế hoạch giảm rủi ro
- Feature flag / compatibility path:
- Cách xử lý schema đã được nâng:
- Cách khắc phục nếu người dùng đã cài bản mới:
- Người quyết định chấp nhận rủi ro:

## Kết quả cuối cùng
- PR/commit và ngày:
- Những điểm chưa được giải quyết:
- Trạng thái: Proposed / Implemented / Verified / Released
~~~

Đây là mẫu học tập, không yêu cầu tạo thêm tệp trong module. Các phiên bản và hạn chót phải được lấy từ dự án thực tế, không suy từ hướng dẫn chung.

## 12. Tình huống kết hợp: ứng dụng biên bản ngoại tuyến

**Đề bài ví dụ:** Một ứng dụng Android/iOS cho nhân viên kiểm tra máy móc có các chức năng: đăng nhập, chọn ảnh, tạo biên bản offline, gửi lên máy chủ khi có kết nối. Nhóm quyết định nâng Android target SDK, Xcode/iOS SDK và một plugin chọn ảnh.

Sau nâng, build thành công nhưng người dùng phản ánh ảnh đã chọn bị mất khi mở app trở lại và bản ghi đồng bộ trễ.

### 12.1. Xác định lớp tài liệu cần đọc

| Triệu chứng | Tài liệu cần đối chiếu | Ranh giới kiểm thử |
| --- | --- | --- |
| Ảnh không còn đọc được | Picker API reference, URI/file access, plugin release notes | Chọn ảnh, đóng app, mở lại, upload |
| Quyền xin lại nhiều lần | Permission guide và behavior changes theo target/OS | Lần đầu, từ chối, rút quyền trong Settings |
| Đồng bộ chậm | WorkManager/BackgroundTasks guides, điều kiện scheduler | Thiết bị offline, pin yếu, app foreground/background |
| UI kẹt sau khi quay lại từ picker | Lifecycle và activity result / scene handling | Hủy, xoay màn hình, tái tạo app |
| Không gửi được khi đăng nhập lại | Auth/session SDK, key storage, API contract | Token hết hạn, đổi tài khoản, phân quyền |
| Lỗi sau khi tăng deployment target | Xcode requirements, API availability | Các nhóm iOS được còn hỗ trợ |

### 12.2. Phân tích nguyên nhân theo dữ liệu

**Đừng kết luận ngay:** “Plugin mới bị lỗi” hoặc “SDK mới làm đồng bộ chậm”. Cần xác minh:

1. Trước nâng, ảnh được lưu trong cache tạm hay một vùng tệp bền vững?
2. Sau nâng, ứng dụng có còn quyền đọc URL/URI vào lúc đồng bộ không?
3. Khi người dùng bấm Lưu, biên bản và metadata ảnh đã được commit cục bộ chưa?
4. Tác vụ nền có bị OS trì hoãn theo chính sách bình thường, hay có crash/lỗi xác thực?
5. Phiên bản app nào, OS nào, thiết bị nào tái hiện được?
6. Có thay đổi nào khác trong cùng đợt nâng liên quan bộ lập lịch hay dữ liệu không?

Nếu thấy lỗi xảy ra khi upload cần đọc ảnh tạm đã mất quyền, khắc phục bằng cách **quản lý bản sao ảnh bền vững theo chính sách** có thể giải quyết nguyên nhân tốt hơn việc ép scheduler chạy thường xuyên hơn.

### 12.3. Tiêu chí nghiệm thu

- Chọn ảnh và hủy picker không làm mất nội dung biên bản đang nhập.
- Ghi local thành công mới hiển thị **“Đã lưu trên thiết bị”**.
- Khi mất mạng, biên bản/ảnh đã được lưu theo chính sách vẫn còn sau khi đóng/mở ứng dụng.
- Khi mạng trở lại, công việc được thử đồng bộ theo điều kiện OS; không hứa chạy đúng từng phút.
- Nếu server đã nhận nhưng phản hồi bị mất, cơ chế retry không tạo biên bản trùng khi backend hỗ trợ idempotency.
- Khi đổi tài khoản, dữ liệu riêng của tài khoản trước không bị lộ hoặc gửi dưới phiên mới.
- Tính năng được kiểm thử ở Android/iOS theo ma trận phiên bản còn hỗ trợ.

## 13. Những sai lầm cần tránh khi đọc SDK và di trú

**1. Chép đoạn code từ kết quả tìm kiếm mà không kiểm tra phiên bản.** Mã có thể dùng API đã removed hoặc một tính năng chỉ có trên OS mới.

**2. Nghĩ compileSdk, targetSdk và minSdk là một.** Một giá trị điều khiển API lúc build, một giá trị ảnh hưởng behavior/target, một giá trị điều kiện hỗ trợ thiết bị.

**3. Đổi tên API theo gợi ý IDE mà không đọc lifecycle.** Callback, quyền, luồng và thời điểm đăng ký có thể thay đổi.

**4. Coi deprecated như removed ngay lập tức.** Cần đọc lịch sử và chính sách hỗ trợ; chỉ số warning không thay thế phân tích rủi ro.

**5. Suppress mọi cảnh báo để build xanh.** Có thể che đường di trú bắt buộc và rủi ro khi phát hành.

**6. Chỉ đọc changelog của thư viện trực tiếp.** Dependency bắc cầu, native module, Xcode/Gradle và phiên bản compiler cũng có thể gây lỗi.

**7. Dùng migration guide cũ như tài liệu bất biến.** Workaround có thể lỗi thời; luôn đối chiếu với API reference/release notes của phiên bản đích.

**8. Chỉ chạy unit test.** Các lỗi permissions, camera, background, storage, signing và vòng đời thường đòi kiểm thử tích hợp/thiết bị.

**9. Nâng nhiều phiên bản cùng lúc mà không có baseline.** Khi lỗi, khó xác định thay đổi gây ra nguyên nhân.

**10. Nhầm “thư viện đa nền tảng có plugin” với “không cần đọc SDK Android/iOS”.** Plugin vẫn phải tuân thủ API, quyền, điều kiện OS và chính sách phát hành.

**11. Không tính đến rollback dữ liệu.** App di động có thể đã cập nhật database; khôi phục binary cũ không chắc đọc được schema mới.

**12. Viết tài liệu không ghi ngày và phiên bản.** Người sau không biết thông tin được xác minh khi nào và còn phù hợp không.

## 14. Bài tập thực hành

### 14.1. Bài tập A — Phân loại và chọn tài liệu

Một Android app dùng API nhận kết quả từ Activity kiểu cũ, có cảnh báo deprecated. Đồng thời, sau khi tăng targetSdk, một số tác vụ nền không chạy vào thời điểm mong muốn.

Hãy trả lời:

1. Với từng triệu chứng, cần mở **API reference, migration guide hay behavior changes** nào trước?
2. Vì sao sửa cảnh báo deprecated chưa chắc sửa được lỗi tác vụ nền?
3. Nêu bốn ca kiểm thử cho bộ chọn ảnh, có xét vòng đời và quyền truy cập URI.
4. Đề xuất một tiêu chí nghiệm thu thực tế cho việc đồng bộ nền.

### 14.2. Bài tập B — Nâng Flutter hoặc React Native

Một ứng dụng đa nền tảng dùng plugin camera, cơ sở dữ liệu local và login qua trình duyệt. Nhóm muốn nâng framework nhiều phiên bản.

Hãy lập bảng ghi:

- Phiên bản đầu và đích; nguồn release notes tương ứng.
- Các breaking changes và native dependencies có thể ảnh hưởng.
- Cấu hình Android Gradle/Kotlin/JDK và iOS Xcode/Swift.
- Ca kiểm thử camera, login redirect, offline storage và background.
- Rủi ro phát hành, dữ liệu local sau nâng và đường khôi phục.
- Những phần **chưa có bằng chứng** cần kiểm tra bằng prototype.

Không tự chọn một con số phiên bản chỉ để điền bảng. Nếu chưa biết môi trường dự án, ghi rõ **cần khảo sát**.

### 14.3. Bài tập C — Đọc availability trên iOS

Dự án cần hỗ trợ iOS cũ hơn phiên bản mà một API mới được giới thiệu.

1. Giải thích vì sao code vẫn có thể biên dịch với Xcode mới nhưng không chạy được trực tiếp trên iOS cũ.
2. Nêu hai cách quyết định kiến trúc: giữ fallback hoặc tăng deployment target.
3. Mỗi cách ảnh hưởng nhóm người dùng và test ra sao?
4. Khi dùng API liên quan quyền ảnh và tệp, cần đọc thêm tài liệu nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài A:** Cảnh báo ở startActivityForResult cần tham khảo AndroidX Activity Result APIs và hướng dẫn migration. Đồng bộ nền cần đọc WorkManager, behavior changes theo OS/target và điều kiện chạy. Không có bảo đảm scheduler chạy đúng từng phút. Với picker, test chọn thành công, hủy, Activity bị tái tạo và đọc ảnh sau khi app đã đóng/mở lại theo cơ chế lưu hợp lệ.

**Bài B:** Một upgrade đa nền tảng thực chất có ít nhất ba bề mặt: framework, dự án Android và dự án iOS. Migration guide có thể yêu cầu đổi plugin/build config; test JavaScript/Dart không thay thế kiểm thử native. Đường khôi phục phải tính migration database đã chạy trên máy khách.

**Bài C:** Compiler biết API nhờ iOS SDK mới nhưng bản iOS cũ không có implementation tương ứng. Cần availability guard + fallback thật hoặc quyết định bỏ hỗ trợ OS cũ bằng việc tăng deployment target sau khi đánh giá người dùng bị ảnh hưởng. Đọc tài liệu availability, PhotosUI/picker, quyền/Info.plist, vòng đời URL/tệp và testing.

</details>

## 15. Checklist thực hành trong dự án

- [ ] Ghi rõ **tên SDK/framework và phiên bản hiện tại/đích**, không dùng chữ “mới nhất” làm mốc kỹ thuật.
- [ ] Đọc **API reference + release notes + behavior changes + migration guide** phù hợp.
- [ ] Phân biệt deprecation, removal, breaking API change, runtime behavior và security advisory.
- [ ] Android: kiểm tra **minSdk, compileSdk, targetSdk**, AGP/Gradle/JDK/Kotlin/AndroidX.
- [ ] iOS: kiểm tra **Xcode, iOS SDK, deployment target, Swift**, availability và signing.
- [ ] Phân tích quyền truy cập, vòng đời, lưu trữ ngoại tuyến, tác vụ nền và SDK thiết bị.
- [ ] Với Flutter/RN/KMP, kiểm tra **plugin/native dependencies trên cả hai nền tảng**.
- [ ] Đọc điều kiện sử dụng và lỗi/hủy của API, không chỉ chữ ký hàm.
- [ ] Ghi nguồn chính thức, ngày xác minh, phần đã test và phần còn giả định.
- [ ] Nâng có baseline, kiểm kê, chia thay đổi hợp lý và review diff.
- [ ] Chạy unit/integration/UI tests và kiểm tra trên thiết bị OS cũ/mới theo ma trận hỗ trợ.
- [ ] Kiểm tra dữ liệu sau migration, khả năng restore/rollback/fix forward.
- [ ] Sau release, theo dõi lỗi thật và duy trì thông tin về SDK/plugin còn được hỗ trợ.

## Tài liệu tham khảo chính thức

Đọc theo **phiên bản đang sử dụng**; nội dung và yêu cầu hỗ trợ có thể thay đổi ở các lần phát hành sau.

1. [Android Developers — Upgrade dependency versions](https://developer.android.com/build/version-upgrade-strategies).
2. [Android Developers — Android API levels và các bản phát hành](https://developer.android.com/guide/topics/manifest/uses-sdk-element).
3. [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result).
4. [Android Developers — Android platform behavior changes](https://developer.android.com/about/versions).
5. [Android Developers — Permissions](https://developer.android.com/guide/topics/permissions/overview).
6. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started).
7. [Apple Developer — Documentation](https://developer.apple.com/documentation).
8. [Apple Developer — Xcode SDK and system requirements](https://developer.apple.com/xcode/system-requirements/).
9. [Apple Developer — Xcode release notes](https://developer.apple.com/documentation/xcode-release-notes).
10. [Apple Developer — PhotosUI](https://developer.apple.com/documentation/photosui).
11. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
12. [Flutter — Upgrade Flutter](https://docs.flutter.dev/install/upgrade).
13. [Flutter — Breaking changes and migration guides](https://docs.flutter.dev/release/breaking-changes).
14. [React Native — Upgrading to New Versions](https://reactnative.dev/docs/upgrading).
15. [Kotlin — Kotlin Multiplatform overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html).

**Ghi nhớ:** Một thay đổi SDK được di trú thành công khi **mã tương thích, hành vi trên thiết bị đúng, dữ liệu vẫn an toàn và quy trình phát hành kiểm soát được rủi ro**. Cảnh báo biến mất hoặc build xanh mới chỉ là một phần của bằng chứng.
