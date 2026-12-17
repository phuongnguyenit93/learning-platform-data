# Phân biệt tài nguyên đóng gói với dữ liệu tạo trong lúc chạy

> **Chương:** Manifest và tài nguyên  
> **Phạm vi:** Phát triển ứng dụng Android bằng Kotlin và Jetpack Compose. Bài học phân biệt tài nguyên được đưa vào gói cài đặt với thông tin phát sinh sau khi người dùng chạy ứng dụng. Từ đó, bạn sẽ biết khi nào nên đọc **resources/assets**, khi nào cần lưu bằng **files**, **DataStore**, **Room**, và cách đặt trách nhiệm dữ liệu ở ViewModel/repository để chuẩn bị cho đồng bộ bằng WorkManager.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích được sự khác biệt giữa **tài nguyên đóng gói khi build** và **dữ liệu được tạo, tải xuống hoặc chỉnh sửa lúc chạy**.
2. Nhận diện vai trò của **AndroidManifest.xml**, **res/**, **assets/**, **filesDir**, **cacheDir**, **DataStore** và **Room**.
3. Truy xuất chuỗi/ảnh/tệp mẫu từ tài nguyên đóng gói mà không nhầm chúng với nơi lưu dữ liệu có thể ghi.
4. Sao chép một ghi chú mẫu từ **res/raw** sang bộ nhớ riêng của ứng dụng rồi chỉnh sửa và mở lại sau khi khởi động ứng dụng.
5. Chọn cách lưu thích hợp cho ghi chú, tùy chọn, tệp tạm và tệp người dùng cần chia sẻ.

**Tình huống xuyên suốt:** một ứng dụng sổ tay có logo, tên ứng dụng và lời nhắc mặc định khi mới cài. Người dùng viết ghi chú, thay đổi nội dung mẫu và có thể tải thêm dữ liệu qua mạng. Những thông tin này không có cùng vòng đời; nếu lưu sai chỗ, ghi chú sẽ mất hoặc ứng dụng sẽ hiểu nhầm nội dung mẫu là dữ liệu thật của người dùng.

## 2. Hai nhóm dữ liệu có nguồn gốc và vòng đời khác nhau

**Tài nguyên đóng gói** được thêm vào dự án trước khi build, sau đó được công cụ Android đóng vào sản phẩm cài đặt. Ví dụ: chuỗi ngôn ngữ, màu sắc, biểu tượng, hình ảnh và tệp mẫu. Phiên bản đã cài thông thường chỉ **đọc** những tài nguyên này; muốn thay chúng trong gói ứng dụng, bạn phải build và phân phối một phiên bản mới.

**Dữ liệu lúc chạy** xuất hiện sau khi ứng dụng hoạt động: ghi chú do người dùng nhập, cấu hình người dùng chọn, dữ liệu nhận từ API, bản tải về, cache ảnh và bản ghi cơ sở dữ liệu. Dữ liệu này thường cần một hệ thống lưu trữ có thể **ghi** và có quy tắc giữ/xóa riêng. Không phải mọi dữ liệu lúc chạy đều cần lưu bền vững: một giá trị trong RAM chỉ phục vụ giao diện, còn một ảnh xem trước có thể là cache.

| Tiêu chí | Tài nguyên đóng gói | Dữ liệu lúc chạy |
| --- | --- | --- |
| Được tạo khi nào? | Trước hoặc trong quá trình build ứng dụng. | Khi ứng dụng chạy, người dùng thao tác hoặc máy chủ trả dữ liệu. |
| Nằm ở đâu? | Thường trong **res/** và **assets/** của mã nguồn, sau đó được đóng gói trong APK/split APK. | RAM, bộ nhớ riêng của ứng dụng, cơ sở dữ liệu hoặc vùng lưu trữ chia sẻ. |
| Có thể sửa trực tiếp khi chạy? | **Không** sửa được nội dung gốc đã đóng gói bằng cách ghi vào **res/** hay **assets/**. | Có, tùy nơi lưu và quyền truy cập. |
| Có còn sau khi khởi động lại? | Có, miễn phiên bản ứng dụng chứa tài nguyên còn được cài. | Tùy hình thức lưu: RAM có thể mất; file/Room/DataStore thường còn. |
| Có thay đổi khi cập nhật ứng dụng? | Có thể thay theo phiên bản gói mới. | Thông thường được giữ khi cập nhật, trừ khi mã ứng dụng chủ động thay đổi/xóa hoặc quá trình nâng cấp gặp sự cố. |
| Ví dụ sổ tay | Logo, tiêu đề màn hình, mẫu hướng dẫn ban đầu. | Ghi chú đã viết, giao diện tối/sáng đã chọn, bản nháp lưu trên máy. |

**Điểm cốt lõi:** một tệp mẫu nằm trong gói ứng dụng có thể được **sao chép** sang nơi lưu có thể ghi. Sau đó, hai bản có vòng đời độc lập: bản gốc đi cùng phiên bản ứng dụng, bản sao là dữ liệu lúc chạy.

## 3. Sơ đồ thư mục và nguồn dữ liệu

Giả sử dự án có cấu trúc rút gọn:

~~~text
app/src/main/
├── AndroidManifest.xml
├── java/com/example/sotay/
│   └── ...
├── res/
│   ├── values/
│   │   └── strings.xml
│   ├── drawable/
│   │   └── notebook_icon.xml
│   └── raw/
│       └── starter_note.txt
└── assets/
    └── guides/
        └── onboarding.txt
~~~

Các đường dẫn trên thuộc **mã nguồn dự án**. Khi ứng dụng đã được cài, bạn truy cập nội dung gói thông qua API **Resources** hoặc **AssetManager**, chứ không ghi trực tiếp vào đường dẫn mã nguồn trên thiết bị.

Ngược lại, khi chạy, Android cấp những vị trí lưu trữ ứng dụng có thể sử dụng:

~~~text
Ứng dụng đã cài
│
├── Tài nguyên gói (đọc)
│   ├── res/values, drawable, raw → Resources / R
│   └── assets/                  → AssetManager
│
└── Dữ liệu khi chạy (đọc và ghi)
    ├── filesDir                 → file riêng cần lưu lâu dài
    ├── cacheDir                 → dữ liệu tạm, có thể bị xóa
    ├── databases                → cơ sở dữ liệu Room/SQLite
    └── dữ liệu cấu hình         → DataStore hoặc cơ chế tương ứng
~~~

Đây là sơ đồ **khái niệm**, không phải đường dẫn tuyệt đối cố định trên mọi thiết bị. Luôn lấy thư mục qua Android API như **context.filesDir** hay **context.cacheDir**; không tự ghép một đường dẫn hệ thống giả định.

### AndroidManifest.xml có phải nơi lưu dữ liệu người dùng?

**Không.** Manifest khai báo thông tin và khả năng của ứng dụng: component như Activity/Service/Receiver, quyền mà ứng dụng yêu cầu, bộ lọc intent, cấu hình hiển thị, v.v. Android build tools còn có thể **merge manifest** từ module và thư viện trước khi đóng gói. Một thuộc tính như **android:label="@string/app_name"** tham chiếu chuỗi đóng gói, không tạo ra nơi lưu tên ghi chú của người dùng.

Ứng dụng không thể chỉnh sửa manifest đã cài để lưu lựa chọn lúc chạy. Nếu cần lưu lựa chọn, hãy dùng cơ chế dữ liệu thích hợp; nếu cần thay cấu hình khai báo trong manifest, hãy chỉnh dự án và phân phối bản cập nhật.

## 4. Tài nguyên trong res/: sử dụng bằng mã R

Các tài nguyên trong **res/** được Android xử lý khi build để ứng dụng có thể tham chiếu bằng các định danh như **R.string.app_name**, **R.drawable.notebook_icon** hoặc **R.raw.starter_note**. Một số loại tài nguyên có thể có nhiều biến thể theo ngôn ngữ, kích thước màn hình, mật độ điểm ảnh hoặc chế độ giao diện; Android chọn biến thể phù hợp theo cấu hình thiết bị.

| Thư mục | Vai trò điển hình | Cách tham chiếu |
| --- | --- | --- |
| **res/values/** | Chuỗi, màu sắc, kích thước, style, theme. | **R.string...**, **R.color...**, v.v. |
| **res/drawable/** | Hình ảnh và vector drawable. | **R.drawable...** |
| **res/mipmap/** | Các biến thể biểu tượng launcher. | **R.mipmap...** |
| **res/raw/** | Tệp dữ liệu thô đóng gói, chẳng hạn văn bản mẫu. | **R.raw...** và **openRawResource(...)** |
| **res/xml/** | Tệp XML cấu hình được Android hoặc thư viện sử dụng. | **R.xml...** |

### Ví dụ: chuỗi đóng gói và chuỗi sinh khi chạy

Tạo hoặc chỉnh **app/src/main/res/values/strings.xml**:

~~~xml
<resources>
    <string name="app_name">Sổ tay Kotlin</string>
    <string name="home_title">Sổ tay của tôi</string>
    <string name="note_count">Có %1$d ghi chú</string>
</resources>
~~~

Trong một composable, dùng **stringResource**:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource

@Composable
fun NoteCountHeader(count: Int) {
    Text(text = stringResource(R.string.home_title))
    Text(text = stringResource(R.string.note_count, count))
}
~~~

Ở đây, **"Có %1$d ghi chú"** là **mẫu chuỗi** đóng gói, còn **count** được tính từ dữ liệu lúc chạy. Gọi **stringResource** kết hợp hai phần để hiển thị nội dung hoàn chỉnh; không cần sửa **strings.xml** mỗi khi người dùng thêm một ghi chú.

Khi có bản dịch, bạn có thể tạo các biến thể như **res/values-vi/strings.xml** và **res/values-en/strings.xml**. Các tệp này vẫn là tài nguyên đóng gói, được chọn theo cấu hình ngôn ngữ; chúng không phải nơi lưu ngôn ngữ mà người dùng tùy chỉnh cho một ghi chú.

Trong Kotlin thông thường có **Context**, lời gọi tương đương là **context.getString(R.string.note_count, count)**. Với ảnh drawable trong Compose, có thể dùng **painterResource(R.drawable.notebook_icon)** khi loại ảnh được hỗ trợ. Nội dung ảnh được đóng gói; việc người dùng tự chọn ảnh đại diện mới là dữ liệu lúc chạy và cần lưu riêng.

## 5. Tệp thô res/raw và thư mục assets/: đều là đầu vào chỉ đọc

Hai nơi này thường gây nhầm lẫn vì có thể chứa các tệp như văn bản, JSON hoặc dữ liệu mẫu:

| Tiêu chí | **res/raw** | **assets** |
| --- | --- | --- |
| Truy cập | Bằng ID **R.raw.tên_tệp**. | Bằng đường dẫn tương đối qua **context.assets.open(...)**. |
| Tên và cấu trúc | Tuân thủ quy tắc đặt tên tài nguyên Android; tệp raw không tạo cấu trúc thư mục tùy ý bên dưới **res/raw**. | Có thể chứa các thư mục con như **guides/onboarding.txt**. |
| Biến thể cấu hình | Có thể tận dụng cơ chế resource qualifiers của Android. | Không tự được hệ thống chọn biến thể theo qualifier như **res/**. |
| Chỉnh sửa trong lúc chạy | Không ghi đè bản đóng gói. | Không ghi đè bản đóng gói. |
| Trường hợp phù hợp | Tệp mẫu nhỏ cần tham chiếu bằng ID. | Bộ tệp có cấu trúc thư mục hoặc cần truy cập theo đường dẫn. |

Ví dụ nội dung tệp **res/raw/starter_note.txt**:

~~~text
Chào mừng đến với sổ tay!
Hãy sửa hoặc xóa ghi chú mẫu để bắt đầu.
~~~

Đọc tài nguyên raw với Kotlin:

~~~kotlin
val sampleText = context.resources
    .openRawResource(R.raw.starter_note)
    .bufferedReader(Charsets.UTF_8)
    .use { it.readText() }
~~~

Đọc tệp trong assets:

~~~kotlin
val guide = context.assets
    .open("guides/onboarding.txt")
    .bufferedReader(Charsets.UTF_8)
    .use { it.readText() }
~~~

**use** đóng luồng sau khi đọc hoặc khi xảy ra lỗi. Những lời gọi này **đọc nội dung trong gói**, không tạo ra dữ liệu có thể chỉnh sửa. Trong ứng dụng thực tế, không nên đọc tệp lớn từ bộ nhớ hoặc thực hiện I/O đáng kể ngay trên luồng giao diện; hãy đưa công việc đọc/ghi sang luồng I/O phù hợp.

## 6. Dữ liệu tạo trong lúc chạy được lưu ở đâu?

Với ứng dụng sổ tay, hãy phân loại dữ liệu theo nhu cầu sử dụng và thời gian sống:

| Nhu cầu | Nơi lưu thường phù hợp | Hành vi cần nhớ |
| --- | --- | --- |
| Chuỗi đang nhập chưa cần lưu bền vững | State giao diện **remember** hoặc **rememberSaveable** theo đúng mục đích | State trong RAM không phải kho lưu ghi chú lâu dài; **rememberSaveable** chỉ hỗ trợ khôi phục trạng thái nhỏ trong một số trường hợp tái tạo. |
| Một tệp văn bản do người dùng tạo | **context.filesDir** | File riêng của ứng dụng, thường được giữ qua lần mở lại và cập nhật ứng dụng. |
| Nhiều ghi chú có tìm kiếm, sắp xếp, quan hệ dữ liệu | **Room** trên SQLite | Có truy vấn, giao dịch và quản lý schema; có thể phát thay đổi qua Flow. |
| Tùy chọn nhỏ như chế độ hiển thị | **DataStore** | Phù hợp dữ liệu tùy chọn, thay đổi nhỏ, có API bất đồng bộ. |
| Thumbnail tải về có thể tạo lại | **context.cacheDir** | Hệ thống có thể xóa cache khi cần; không coi là nguồn dữ liệu duy nhất. |
| Ảnh hoặc tài liệu người dùng muốn chia sẻ/mở bằng ứng dụng khác | **MediaStore** hoặc **Storage Access Framework (SAF)** tùy loại và quy trình | Cần làm việc theo URI và quyền truy cập phù hợp; không coi URI là đường dẫn file tuyệt đối. |

### filesDir và cacheDir: giống đường dẫn, khác hợp đồng

- **filesDir** chứa tệp cần giữ trong bộ nhớ riêng của ứng dụng; dữ liệu thường tồn tại sau khi ứng dụng kết thúc và khi cập nhật phiên bản. Khi người dùng gỡ cài đặt hoặc xóa dữ liệu ứng dụng, các tệp này thông thường bị xóa. Quy tắc sao lưu/khôi phục có thể ảnh hưởng đến dữ liệu sau khi cài lại.
- **cacheDir** dành cho thông tin có thể tải lại hoặc tính lại. Android có thể xóa cache khi thiếu dung lượng; ứng dụng cũng phải chủ động dọn dữ liệu cũ. Không lưu ghi chú duy nhất của người dùng ở đây.
- **getExternalFilesDir(...)** là vị trí riêng của ứng dụng trên bộ nhớ ngoài theo cách Android định nghĩa, khác với bộ sưu tập chia sẻ công khai. Khả năng sẵn có và quyền truy cập phụ thuộc thiết bị/phiên bản; dữ liệu ở đây cũng thường bị xóa khi gỡ ứng dụng.

**Ghi nhớ:** chữ **external** trong Android không nhất thiết có nghĩa là thẻ SD rời; nó chỉ một nhóm vùng lưu trữ và quy tắc truy cập. Với tệp cần người dùng xem hoặc chia sẻ ngoài ứng dụng, cân nhắc MediaStore/SAF thay vì cố tự ghép đường dẫn trên bộ nhớ ngoài.

## 7. Thực hành: biến ghi chú mẫu đóng gói thành ghi chú có thể sửa

Yêu cầu: khi người dùng mở ứng dụng sổ tay lần đầu, ứng dụng hiển thị một mẫu ghi chú có sẵn. Sau khi người dùng sửa thành **"Ôn Kotlin lúc 19:00"**, nội dung đã sửa phải còn khi mở lại ứng dụng. Mỗi lần khởi động, ứng dụng **không** được chép lại bản mẫu và ghi đè nội dung của người dùng.

Giải pháp gồm hai bản tách biệt:

~~~text
Lúc build:
res/raw/starter_note.txt  ──► tài nguyên trong gói cài đặt
                                        │
                                        │ lần chạy đầu, nếu chưa có file
                                        ▼
Lúc chạy:                        filesDir/note.txt
                                        │
                         người dùng sửa và lưu lại
                                        ▼
                                 filesDir/note.txt
                                  (nội dung mới)
~~~

### Bước 1 — Chuẩn bị tệp mẫu

Tạo tệp **app/src/main/res/raw/starter_note.txt** với nội dung đã nêu ở mục 5. Đảm bảo tên tệp raw dùng chữ thường và dấu gạch dưới, phù hợp quy tắc tên tài nguyên Android. Nếu thư mục **raw** chưa có, hãy tạo nó dưới **res/**.

### Bước 2 — Viết repository đọc/ghi riêng

Tạo **NoteTemplateRepository.kt** trong package của ứng dụng. Mã dưới đây dùng **Context**, **File** và Kotlin Coroutines; với dự án Android/Compose, hãy dùng phiên bản thư viện coroutines phù hợp với cấu hình Gradle hiện có.

~~~kotlin
package com.example.sotay

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

class NoteTemplateRepository(context: Context) {
    private val appContext = context.applicationContext
    private val noteFile: File
        get() = File(appContext.filesDir, "note.txt")

    suspend fun loadNote(): String = withContext(Dispatchers.IO) {
        val file = noteFile

        if (!file.exists()) {
            appContext.resources.openRawResource(R.raw.starter_note).use { source ->
                file.outputStream().use { destination ->
                    source.copyTo(destination)
                }
            }
        }

        file.readText(Charsets.UTF_8)
    }

    suspend fun saveNote(text: String): Unit = withContext(Dispatchers.IO) {
        noteFile.writeText(text, Charsets.UTF_8)
    }
}
~~~

**Giải thích các quyết định trong đoạn mã:**

1. **applicationContext** phù hợp với repository cần dùng Context lâu hơn một màn hình, tránh giữ tham chiếu không cần thiết đến Activity.
2. **filesDir** lấy đúng thư mục file riêng của ứng dụng trên thiết bị đang chạy. Không hard-code đường dẫn hệ thống.
3. **if (!file.exists())** chỉ chép từ tài nguyên khi chưa có bản dữ liệu lúc chạy. Người dùng sửa xong thì lần tải tiếp theo sẽ đọc bản đã lưu.
4. **resources.openRawResource** chỉ mở luồng đọc tệp mẫu đóng gói. **outputStream** và **writeText** ghi vào file trong **filesDir**, không sửa **res/raw**.
5. **withContext(Dispatchers.IO)** chuyển công việc file I/O ra khỏi Main thread; các hàm được khai báo **suspend** để nơi gọi sử dụng trong coroutine phù hợp.
6. **use** đảm bảo các luồng được đóng.

Đây là ví dụ một file, một luồng thao tác đơn giản. Trong sản phẩm thực tế, nếu có nhiều nơi cùng ghi, nguy cơ bị ngắt giữa lúc ghi hoặc cần bảo toàn dữ liệu quan trọng, hãy dùng cơ chế ghi an toàn/giao dịch thích hợp; với nhiều ghi chú và truy vấn, **Room** thường là lựa chọn tốt hơn việc quản lý nhiều file thủ công.

### Bước 3 — Gọi từ ViewModel, hiển thị bằng Compose

Khi tích hợp vào màn hình, một **ViewModel** có thể gọi **loadNote()** trong coroutine để cập nhật UI state, và gọi **saveNote(text)** khi người dùng nhấn Lưu. Composable nhận state và phát sự kiện, ví dụ:

~~~kotlin
@Composable
fun NoteEditor(
    text: String,
    onTextChange: (String) -> Unit,
    onSave: () -> Unit
) {
    Column {
        OutlinedTextField(
            value = text,
            onValueChange = onTextChange,
            label = { Text("Ghi chú") }
        )
        Button(onClick = onSave) {
            Text("Lưu ghi chú")
        }
    }
}
~~~

Đoạn **NoteEditor** giả định bạn đã import các thành phần Compose cần thiết và tầng trên đã kết nối **onTextChange**/**onSave** với UI state và ViewModel. Nó minh họa đúng ranh giới trách nhiệm: composable trình bày giao diện và phát sự kiện; repository chịu trách nhiệm I/O. Không gọi **loadNote()** hoặc **saveNote()** trực tiếp trong thân composable mỗi lần tái hợp thành (*recomposition*).

### Bước 4 — Kiểm tra kết quả

1. Cài và mở ứng dụng. Tải lần đầu bằng **loadNote()** phải trả về lời chào của tệp **starter_note.txt**.
2. Thay nội dung thành **"Ôn Kotlin lúc 19:00"**, gọi **saveNote(...)**, sau đó gọi lại **loadNote()**: kết quả phải đúng chuỗi vừa lưu.
3. Thoát và mở lại ứng dụng; ghi chú đã sửa phải còn vì file nằm trong **filesDir**.
4. Thay nội dung **res/raw/starter_note.txt** trong mã nguồn rồi build/cập nhật ứng dụng. Khi **note.txt** đã tồn tại trong **filesDir**, **loadNote()** vẫn trả về nội dung người dùng đã lưu, không tự ghi đè bằng mẫu mới.
5. Trên emulator hoặc thiết bị thử nghiệm không có dữ liệu quan trọng, nếu xóa dữ liệu ứng dụng trong phần cài đặt hệ thống rồi mở lại, ứng dụng sẽ tạo bản sao mới từ tài nguyên đóng gói.

**Cần phân biệt:** thao tác sửa file tài nguyên trên máy phát triển chưa làm nội dung tài nguyên thay đổi trên thiết bị. Phải build/cài phiên bản chứa tài nguyên mới thì thay đổi đó mới đến thiết bị.

## 8. Một số tình huống dễ nhầm

### Tình huống A — Thay đổi tên ứng dụng sau khi người dùng đổi tên sổ tay

**Tên ứng dụng** do manifest tham chiếu **@string/app_name** là tài nguyên đóng gói. **Tên cuốn sổ tay do người dùng tự đặt** là dữ liệu lúc chạy. Bạn có thể dùng tên ứng dụng cố định cho launcher và lưu tên sổ tay trong Room/DataStore tùy mô hình dữ liệu; thay tên sổ tay không đòi sửa manifest hoặc tệp **strings.xml**.

### Tình huống B — Ảnh minh họa có sẵn và ảnh chụp mới

Một ảnh hướng dẫn được đóng gói trong **res/drawable**; người dùng chụp ảnh đính kèm ghi chú sau khi cài ứng dụng. Ảnh chụp là dữ liệu lúc chạy, nên cần lưu URI hoặc tệp theo cơ chế lưu trữ ảnh phù hợp và giải quyết quyền truy cập. Không thể tạo ra một **R.drawable** mới bằng cách chụp ảnh trong lúc chạy.

### Tình huống C — Danh sách ghi chú lấy từ API

JSON phản hồi API không nằm trong **res/raw**, ngay cả khi cấu trúc dữ liệu giống tệp JSON mẫu. Đây là dữ liệu lúc chạy. Nếu ứng dụng cần hoạt động ngoại tuyến, có thể lưu bản dữ liệu cần thiết trong Room và dùng repository phối hợp nguồn cục bộ với nguồn mạng. WorkManager phù hợp để lập lịch tác vụ đồng bộ nền có thể trì hoãn; **WorkManager không phải là cơ sở dữ liệu** và không tự biến cache thành lưu trữ bền vững.

### Tình huống D — Ghi chú biến mất sau khi xoay màn hình

Nếu ghi chú chỉ nằm trong **remember { mutableStateOf(...) }**, thay đổi cấu hình hoặc quá trình hệ thống tạo lại màn hình có thể làm state khởi tạo lại. **rememberSaveable** giúp khôi phục một số trạng thái nhỏ phù hợp với saved instance state, nhưng không thay Room hoặc filesDir cho dữ liệu người dùng phải tồn tại lâu dài.

### Tình huống E — Cache còn trên một thiết bị nhưng mất trên thiết bị khác

Một thumbnail trong **cacheDir** có thể tồn tại qua nhiều lần mở ứng dụng, nhưng hệ thống được phép dọn cache khi cần. Vì vậy, việc ảnh tạm vẫn còn sau một lần khởi động lại **không chứng minh** rằng cache là nơi lưu trữ lâu dài đáng tin cậy.

## 9. Quy tắc chọn nơi lưu trước khi viết mã

Hãy đặt lần lượt các câu hỏi:

~~~text
Nội dung có cố định theo phiên bản ứng dụng?
    │
    ├── Có ──► res/ (ID R) hoặc assets/ (đường dẫn)
    │
    └── Không
         │
         ├── Chỉ để hiển thị tạm thời?
         │      └──► UI state/RAM
         │
         ├── Có thể tải hoặc tạo lại khi bị xóa?
         │      └──► cacheDir (kèm chiến lược tái tạo)
         │
         ├── Cấu hình/tùy chọn nhỏ?
         │      └──► DataStore
         │
         ├── Dữ liệu có cấu trúc, nhiều bản ghi và truy vấn?
         │      └──► Room
         │
         ├── Tệp riêng cần giữ trong ứng dụng?
         │      └──► filesDir
         │
         └── Tài liệu/ảnh cần người dùng hoặc ứng dụng khác truy cập?
                └──► SAF / MediaStore theo trường hợp
~~~

Đây là các lựa chọn **điển hình**, không phải luật tuyệt đối: một ứng dụng có thể sử dụng nhiều cơ chế cùng lúc. Chẳng hạn file ảnh gốc được lưu qua MediaStore, metadata của ghi chú và URI liên kết được lưu trong Room, còn thumbnail được lưu vào cache.

## 10. Bài tập thực hành và tự đối chiếu

### Bài 1 — Phân loại dữ liệu

Với một ứng dụng sổ tay hỗ trợ giao diện tối, ảnh đính kèm và hoạt động ngoại tuyến, hãy chọn nhóm **tài nguyên đóng gói**, **dữ liệu bền vững lúc chạy** hoặc **dữ liệu tạm lúc chạy** cho:

1. Biểu tượng launcher đã chuẩn bị khi build.
2. Nội dung ghi chú người dùng viết hôm qua.
3. Ảnh xem trước có thể tạo lại từ ảnh gốc.
4. Tùy chọn bật giao diện tối.
5. Đoạn hướng dẫn mặc định hiển thị khi chưa có ghi chú.
6. Kết quả lọc tạm khi người dùng gõ từ khóa.

### Bài 2 — Chọn hành vi cập nhật

Ứng dụng đóng gói tệp mẫu **starter_note.txt** và chép sang **filesDir/note.txt** trong lần chạy đầu. Sau đó người dùng sửa bản sao. Hãy giải thích:

- Vì sao không gọi **resources.openRawResource(...)** để ghi nội dung mới vào tệp mẫu?
- Vì sao cần kiểm tra file đã tồn tại trước khi chép mẫu?
- Vì sao cập nhật bản mẫu trong APK không tự cập nhật ghi chú người dùng đã chỉnh?

### Bài 3 — Nâng cấp kiến trúc

Giả sử ứng dụng có 10.000 ghi chú, hỗ trợ tìm kiếm toàn văn cơ bản, trạng thái đã lưu trữ và đồng bộ khi có mạng. Hãy nêu nơi bạn sẽ dùng **Room**, **Flow**, **ViewModel**, **WorkManager** và tệp tài nguyên đóng gói. Đưa ra lý do dựa trên trách nhiệm của từng thành phần.

### Gợi ý đáp án

| Mục bài 1 | Nhóm | Nơi lưu thường phù hợp |
| --- | --- | --- |
| 1 | Tài nguyên đóng gói | **res/mipmap** hoặc tài nguyên launcher tương ứng. |
| 2 | Dữ liệu bền vững lúc chạy | **Room** hoặc file riêng tùy yêu cầu. |
| 3 | Dữ liệu tạm lúc chạy | **cacheDir**. |
| 4 | Dữ liệu bền vững lúc chạy | **DataStore**. |
| 5 | Tài nguyên đóng gói | **res/values**, **res/raw** hoặc **assets**. |
| 6 | Dữ liệu tạm lúc chạy | UI state; kết quả có thể được tính từ dữ liệu gốc khi cần. |

Ở bài 2, bản gốc trong **res/raw** chỉ đọc được khi ứng dụng chạy; kiểm tra tồn tại giúp không ghi đè nội dung người dùng; việc cập nhật gói chỉ đổi bản gốc, không tự sửa file lưu riêng. Ở bài 3, dùng **Room** để lưu và truy vấn ghi chú, **Flow** để phát cập nhật dữ liệu, **ViewModel** để quản lý trạng thái màn hình, **WorkManager** cho tác vụ đồng bộ nền phù hợp và **res/assets** cho hình ảnh/hướng dẫn cố định theo phiên bản ứng dụng.

## 11. Ghi nhớ

Đường ranh quan trọng nằm ở **nguồn gốc, khả năng ghi và vòng đời dữ liệu**. **Manifest** khai báo ứng dụng; **res/** và **assets/** cung cấp tài nguyên đã đóng gói; **filesDir**, **Room** và **DataStore** lưu dữ liệu có thể thay đổi khi chạy; **cacheDir** giữ bản có thể tái tạo. Một tài nguyên mẫu có thể khởi tạo dữ liệu, nhưng từ lúc được sao chép và chỉnh sửa, bản sao đó là dữ liệu lúc chạy độc lập.

Phân biệt rõ các nhóm này giúp ứng dụng Kotlin/Jetpack Compose quản lý giao diện và dữ liệu đúng trách nhiệm, giảm mất dữ liệu khi cập nhật ứng dụng, tạo nền tảng cho thiết kế ViewModel/Flow, lưu ngoại tuyến bằng Room và đồng bộ tác vụ nền bằng WorkManager. Khi kiểm thử trên thiết bị thật, đo hiệu năng I/O và chuẩn bị phát hành qua Google Play, hãy kiểm tra cả dữ liệu mới cài, dữ liệu đã chỉnh sửa, nâng cấp phiên bản và các trường hợp dọn cache để bảo đảm hành vi phù hợp với kỳ vọng của người dùng.
