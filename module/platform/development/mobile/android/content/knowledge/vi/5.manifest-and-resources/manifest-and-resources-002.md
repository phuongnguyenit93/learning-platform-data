# Thiết kế intent filter theo hành động ứng dụng cần tiếp nhận

Trong Android, một ứng dụng có thể được mở từ biểu tượng trên màn hình chính, từ liên kết HTTPS trong trình duyệt, từ thao tác **Chia sẻ** của ứng dụng khác, hoặc từ một sự kiện hệ thống phù hợp. Mỗi đường vào thường mang một **`Intent`**: thông điệp mô tả hành động cần thực hiện và, nếu có, dữ liệu đi kèm. **`<intent-filter>`** trong `AndroidManifest.xml` khai báo loại intent *ngầm định* (*implicit intent*) mà một thành phần ứng dụng muốn nhận.

Bài học thuộc chương **Manifest và tài nguyên** của mô-đun phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**. Ví dụ xuyên suốt là một ứng dụng học tập có màn hình Compose, ViewModel và `StateFlow`, dùng Room lưu ghi chú ngoại tuyến và WorkManager đồng bộ khi có mạng. Ta cần cho ứng dụng tiếp nhận **ba hành động cụ thể**: mở từ biểu tượng ứng dụng, mở một ghi chú qua liên kết HTTPS và nhận văn bản được chia sẻ từ ứng dụng khác. Mỗi hành động sẽ có bộ lọc và quy tắc kiểm tra dữ liệu riêng.

## 1. Phân biệt explicit intent và implicit intent

**Explicit intent** chỉ rõ thành phần đích (ví dụ lớp `NoteEditorActivity`). Ứng dụng dùng nó khi đã biết nơi cần mở:

~~~kotlin
val intent = Intent(this, NoteEditorActivity::class.java)
startActivity(intent)
~~~

Trong trường hợp này, Android không phải tìm thành phần bằng `<intent-filter>`. Một Activity chỉ dành cho điều hướng nội bộ thường **không cần intent filter** và có thể khai báo `android:exported="false"`.

**Implicit intent** mô tả yêu cầu theo một hành động và thuộc tính đi kèm, không gọi tên lớp đích:

~~~kotlin
val intent = Intent(Intent.ACTION_SEND).apply {
    type = "text/plain"
    putExtra(Intent.EXTRA_TEXT, "Ghi chú về StateFlow")
}
startActivity(Intent.createChooser(intent, "Chia sẻ ghi chú"))
~~~

Android tìm các thành phần đã đăng ký bộ lọc phù hợp và cho người dùng chọn nơi xử lý nếu cần. Đoạn code trên là hành vi **gửi nội dung ra ngoài**; để *nhận* nội dung từ ứng dụng khác, ứng dụng học tập phải khai báo bộ lọc nhận `ACTION_SEND` tương ứng.

| Tình huống | Intent thường gặp | Có cần intent filter ở thành phần nhận? |
| --- | --- | --- |
| Mở màn hình sửa ghi chú nội bộ bằng lớp đích | Explicit intent | Không. |
| Mở ứng dụng từ biểu tượng launcher | `ACTION_MAIN` + `CATEGORY_LAUNCHER` | Có, để launcher nhận diện điểm mở. |
| Nhấn liên kết `https://learn.example.com/notes/note-123` | `ACTION_VIEW` + URI | Có, để Android có thể định tuyến liên kết vào ứng dụng. |
| Chọn ứng dụng từ bảng Share của ứng dụng khác | `ACTION_SEND` + MIME type | Có, để ứng dụng hiện diện trong danh sách nhận chia sẻ. |
| Ứng dụng của mình gửi ghi chú sang app khác | `ACTION_SEND` + MIME type | Bên **nhận** cần khai báo filter; bên **gửi** không cần khai báo filter cho hành vi này. |

**Không phải mọi intent đều được gửi đến Activity.** Thành phần `<service>` và `<receiver>` cũng có thể có intent filter. Tuy nhiên, background service và broadcast receiver chịu các quy tắc bảo mật/vòng đời khác nhau; không nên dùng chúng làm điểm nhận tương đương Activity cho thao tác mở màn hình từ người dùng.

## 2. Ba phần chính của intent filter: action, category, data

Một bộ lọc trong manifest có cấu trúc:

~~~xml
<intent-filter>
    <action android:name="..." />
    <category android:name="..." />
    <data android:scheme="..." android:host="..." />
</intent-filter>
~~~

Android so khớp intent ngầm định với các ràng buộc bộ lọc, nổi bật là:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `<action>` | Ứng dụng đồng ý xử lý **loại hành động** nào? | `android.intent.action.VIEW`, `android.intent.action.SEND` |
| `<category>` | Bối cảnh hoặc loại thành phần có thể xử lý hành động | `android.intent.category.DEFAULT`, `BROWSABLE`, `LAUNCHER` |
| `<data>` | Kiểu dữ liệu, scheme URI, host, path và/hoặc MIME type | `https`, `learn.example.com`, `/notes/`, `text/plain` |

### Action: bắt đầu từ yêu cầu nghiệp vụ

Một filter có thể nêu một hoặc nhiều action, nhưng chỉ thêm action ứng dụng **thực sự xử lý**:

- `ACTION_MAIN`: điểm bắt đầu chính; thường kết hợp `CATEGORY_LAUNCHER`.
- `ACTION_VIEW`: hiển thị hoặc mở nội dung, ví dụ một ghi chú xác định bằng URI.
- `ACTION_SEND`: nhận một đối tượng chia sẻ, ví dụ đoạn văn bản.
- `ACTION_SEND_MULTIPLE`: nhận nhiều đối tượng; **không** mặc định tương đương với `ACTION_SEND`.
- `ACTION_EDIT` hoặc action tùy biến: chỉ dùng khi có hợp đồng dữ liệu và đối tượng gửi/nhận rõ ràng.

Đừng thêm `ACTION_SEND_MULTIPLE` nếu mã hiện chỉ đọc một `EXTRA_TEXT`. Đừng thêm `ACTION_VIEW` với mọi kiểu dữ liệu khi ứng dụng chỉ có khả năng mở liên kết ghi chú.

### Category: ngữ cảnh gọi

Với Activity được gọi bằng implicit intent thông thường qua `startActivity`, filter cần có `CATEGORY_DEFAULT` để tham gia xử lý. Đặc biệt:

- `CATEGORY_LAUNCHER` kết hợp `ACTION_MAIN` để ứng dụng xuất hiện trên launcher.
- `CATEGORY_BROWSABLE` cho phép Activity được mở qua các liên kết mà nguồn bên ngoài, như trình duyệt, có thể gửi; rất quan trọng khi xử lý web links.
- `CATEGORY_DEFAULT` thường đi kèm `ACTION_VIEW` và `ACTION_SEND` để nhận các implicit intent thông dụng.

Một chi tiết dễ nhầm: **category của intent phải được bộ lọc chấp nhận**, nhưng filter có thêm category không có nghĩa intent bắt buộc tự chứa tất cả category đó. Với `startActivity`, hệ thống yêu cầu filter của Activity có `DEFAULT` để đủ điều kiện phân giải.

### Data: mô tả chính xác dữ liệu sẽ nhận

- `android:scheme="https"`: chấp nhận URI có scheme HTTPS.
- `android:host="learn.example.com"`: giới hạn host hợp lệ.
- `android:pathPrefix="/notes/"`: chỉ khớp URI có đường dẫn bắt đầu bằng `/notes/`.
- `android:mimeType="text/plain"`: chấp nhận văn bản thuần khi kiểu dữ liệu của intent phù hợp.

**Các điều kiện của `<data>` phối hợp với nhau**, không chỉ so từng trường độc lập. Nếu đặt nhiều phần tử `<data>` cùng một filter, Android có thể tổng hợp thuộc tính thành các tổ hợp scheme/host/path/MIME ngoài dự kiến. Muốn định nghĩa **hai cặp URL khác nhau có quy tắc riêng**, thường nên tạo **hai intent filter tách biệt** thay vì gom tất cả `<data>` trong một filter. Như vậy, phạm vi tiếp nhận dễ đọc và dễ kiểm thử hơn.

Bộ lọc chỉ hỗ trợ Android **tìm thành phần nhận**. Nó không tự xác thực rằng người gửi đáng tin, URI có bản ghi thật hoặc người dùng được quyền đọc ghi chú đó.

## 3. Khai báo ba hành động trong AndroidManifest.xml

Giả sử package ID phát hành là `com.example.learning`, app có ba Activity:

- `MainActivity`: màn hình ứng dụng chính, mở từ launcher.
- `NoteLinkActivity`: xử lý liên kết HTTPS tới ghi chú.
- `ImportTextActivity`: nhận đoạn văn bản từ Share Sheet, hiển thị giao diện xem trước trước khi người dùng lưu thành ghi chú.

Một manifest minh họa:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:label="@string/app_name"
        android:theme="@style/Theme.Learning">

        <!-- Mở từ biểu tượng launcher -->
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <!-- Mở ghi chú từ một liên kết HTTPS đã xác minh -->
        <activity
            android:name=".NoteLinkActivity"
            android:exported="true">
            <intent-filter android:autoVerify="true">
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data
                    android:scheme="https"
                    android:host="learn.example.com"
                    android:pathPrefix="/notes/" />
            </intent-filter>
        </activity>

        <!-- Nhận đoạn văn bản do ứng dụng khác chia sẻ -->
        <activity
            android:name=".ImportTextActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.SEND" />
                <category android:name="android.intent.category.DEFAULT" />
                <data android:mimeType="text/plain" />
            </intent-filter>
        </activity>

        <!-- Chỉ mở bằng explicit intent nội bộ -->
        <activity
            android:name=".NoteEditorActivity"
            android:exported="false" />
    </application>
</manifest>
~~~

Giá trị `@string/app_name`, `@style/Theme.Learning` và các lớp Activity cần được tạo phù hợp với dự án thực. Đây là ví dụ thiết kế manifest, chưa phải một ứng dụng chạy độc lập. Tên miền `learn.example.com` cũng là **tên miền minh họa**: liên kết xác minh tự động chỉ hoạt động khi thay bằng domain thực do ứng dụng sở hữu và cấu hình liên kết với Google/Android như phần sau.

### Vì sao cần android:exported?

`android:exported` cho biết thành phần có thể được ứng dụng bên ngoài gọi hay không:

- `true`: cho phép các bên ngoài yêu cầu mở Activity đó nếu cơ chế gọi/kiểm tra quyền cho phép. Dùng cho launcher, deep link và màn hình nhận chia sẻ.
- `false`: ngăn ứng dụng khác trực tiếp mở Activity theo cách thông thường; phù hợp với màn hình nội bộ không cần công khai.

Với ứng dụng **target Android 12 (API 31) trở lên**, mọi Activity, Service hoặc BroadcastReceiver có khai báo `<intent-filter>` phải chỉ định `android:exported` rõ ràng; thiếu thuộc tính này có thể gây lỗi cài đặt hoặc xử lý manifest. Vì vậy, ngay cả filter launcher cũng cần khai báo.

**`exported="true"` mở ra bề mặt tương tác từ bên ngoài, không phải cơ chế cấp quyền nghiệp vụ.** Người gửi có thể cố ý tạo intent chứa dữ liệu bất thường, giả mạo ID ghi chú hoặc gửi đi gửi lại cùng thông điệp. Activity phải xác thực input trước khi chuyển sang ViewModel/Repository. Không được dùng một intent filter như lớp bảo mật cho ghi chú riêng tư.

## 4. Thiết kế bộ lọc liên kết: từ web link đến Android App Link

Giả sử hệ thống học tập có trang:

`https://learn.example.com/notes/note-123`

Khi người học nhấn liên kết, ứng dụng có thể mở `NoteLinkActivity` rồi tải ghi chú `note-123`. Cần phân biệt:

- **Web link**: URL `http`/`https` có thể được Android xử lý trong trình duyệt hoặc ứng dụng.
- **Android App Link**: web link qua HTTPS đã được xác minh quan hệ giữa **domain** và **ứng dụng Android**, hỗ trợ mở trực tiếp trong ứng dụng theo lựa chọn và chính sách của hệ thống.
- **Custom scheme** (ví dụ `learning://notes/123`): có thể dùng cho liên kết ứng dụng riêng nhưng không có cơ chế xác minh website giống Android App Links và dễ xung đột khi nhiều app đăng ký cùng scheme.

Trong manifest đã có `ACTION_VIEW`, `DEFAULT`, `BROWSABLE`, `https`, host và pathPrefix. Đặt `android:autoVerify="true"` để hệ thống thử xác minh liên kết domain–ứng dụng. **Thuộc tính này không đủ để xác minh thành công**: chủ domain phải cung cấp Digital Asset Links.

### Liên kết miền với ứng dụng

Website thật cần phục vụ một file công khai qua HTTPS tại:

`https://learn.example.com/.well-known/assetlinks.json`

Nội dung có thể theo cấu trúc sau (SHA-256 giả định, phải thay bằng fingerprint chính xác):

~~~json
[
  {
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.learning",
      "sha256_cert_fingerprints": [
        "AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99"
      ]
    }
  }
]
~~~

Dấu vân tay trong ví dụ chỉ là **chuỗi minh họa**; phải thay bằng fingerprint SHA-256 của chứng chỉ ký **bản thực sự được cài**. Với bản phân phối bằng **Play App Signing**, chứng chỉ ký ứng dụng từ Play Console có thể khác **upload key** dùng để tải AAB. Nếu kiểm thử bản debug ký bằng khóa debug, fingerprint của debug cũng khác bản phát hành.

Những điều cần lưu ý khi triển khai:

1. Domain HTTPS phải truy cập được và file `assetlinks.json` phải có cấu trúc hợp lệ, đúng package và fingerprint.
2. Mỗi host muốn xác minh cần quan hệ website–ứng dụng tương ứng; cấu hình manifest phải khớp host.
3. Trình duyệt, lựa chọn mở mặc định của người dùng và phiên bản Android có thể ảnh hưởng kết quả mở liên kết.
4. `android:pathPrefix="/notes/"` giúp giới hạn đường dẫn Android định tuyến nhưng **không chứng minh đường dẫn đó chứa ghi chú hợp lệ**.
5. Không đặt cả một liên kết có token bí mật lâu dài vào URL chỉ để ứng dụng tự động đăng nhập; liên kết có thể bị lưu lịch sử, gửi tiếp hoặc lộ qua nhật ký.

### Tách filter khi muốn thêm host hoặc loại liên kết khác

Ví dụ ứng dụng cũng có một trang khóa học ở domain thứ hai với path khác. Một filter chứa nhiều `<data>` có thể kết hợp thuộc tính sai mục đích. Thiết kế rõ hơn là:

~~~xml
<activity
    android:name=".NoteLinkActivity"
    android:exported="true">

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="learn.example.com"
            android:pathPrefix="/notes/" />
    </intent-filter>

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="courses.example.com"
            android:pathPrefix="/lessons/" />
    </intent-filter>
</activity>
~~~

Hai domain ví dụ đều cần cấu hình xác minh khi chuyển thành domain thật. Trong Kotlin, phải **kiểm tra host và path tương ứng**, không chỉ cho phép một danh sách host chung rồi chấp nhận mọi path.

## 5. Đọc và xác thực intent bằng Kotlin

### Xử lý liên kết ghi chú theo quy tắc rõ ràng

Với đường dẫn mong đợi `/notes/{noteId}`, parser có thể chỉ nhận URL HTTPS đúng host, đúng số phân đoạn và ID có định dạng cho phép:

~~~kotlin
import android.content.Intent

fun readNoteIdFromLink(intent: Intent?): String? {
    if (intent?.action != Intent.ACTION_VIEW) return null

    val uri = intent.data ?: return null
    if (uri.scheme != "https") return null
    if (uri.host != "learn.example.com") return null

    val parts = uri.pathSegments
    if (parts.size != 2 || parts[0] != "notes") return null

    val noteId = parts[1]
    val validId = Regex("^[A-Za-z0-9_-]{1,64}$")
    return noteId.takeIf(validId::matches)
}
~~~

Các kiểm tra này có mục đích khác nhau:

- Kiểm tra `action` để tránh xử lý nhầm một hành động khác.
- Kiểm tra `scheme` và `host` để không tiếp nhận URL từ domain không được phép.
- Kiểm tra các phân đoạn path để không xem `/notes/123/other` là ghi chú `123`.
- Kiểm tra độ dài/ký tự của `noteId` để dữ liệu đầu vào nằm trong hợp đồng đã thiết kế.

Parser này mới xác thực **hình thức liên kết**. Sau đó ViewModel/Repository phải kiểm tra người dùng đã đăng nhập, ghi chú có tồn tại trong Room hoặc dịch vụ hay không và tài khoản có quyền xem hay không. **Không tin rằng URL đã được Android App Links xác minh thì người gửi đã được cấp quyền đọc dữ liệu.**

Trong Jetpack Compose, Activity có thể chuyển một ID hợp lệ thành sự kiện điều hướng:

~~~mermaid
flowchart LR
    A["Nhấn liên kết HTTPS"] --> B["Android phân giải intent-filter"]
    B --> C["NoteLinkActivity"]
    C --> D{"Kiểm tra action / scheme / host / path"}
    D -->|Sai| E["Thông báo / không điều hướng"]
    D -->|Hợp lệ| F["ViewModel nhận noteId"]
    F --> G["Repository xác minh quyền & đọc Room / mạng"]
    G --> H["StateFlow cập nhật UI Compose"]
~~~

Nếu Activity đang tồn tại và nhận intent mới qua `onNewIntent(intent)` (chẳng hạn khi dùng launch mode/flag thích hợp), hãy xử lý intent mới ở đó, gọi `setIntent(intent)` nếu mã khác còn truy cập `activity.intent`, và gửi sự kiện đến cùng cơ chế điều hướng. Cần tránh xử lý **hai lần** khi Activity được tạo lại do thay đổi cấu hình hoặc khi người dùng mở lại liên kết. ViewModel có thể quản lý trạng thái màn hình và sự kiện điều hướng, nhưng không được tự động lưu hay đồng bộ ghi chú chỉ vì Activity nhận được một ID trong URL.

### Xử lý văn bản nhận từ ACTION_SEND

Với filter nhận `text/plain`, có thể tách logic đọc văn bản thành một hàm dễ kiểm thử:

~~~kotlin
import android.content.Intent

fun readSharedText(intent: Intent?): String? {
    if (intent?.action != Intent.ACTION_SEND) return null
    if (intent.type != "text/plain") return null

    val raw = intent.getCharSequenceExtra(Intent.EXTRA_TEXT)
        ?.toString()
        ?: return null

    return raw.trim()
        .take(4_000)
        .takeIf { it.isNotEmpty() }
}
~~~

`EXTRA_TEXT` thường là `CharSequence` nên `getCharSequenceExtra()` phù hợp hơn việc chỉ giả định người gửi đặt `String`. Giới hạn `4_000` ký tự trong ví dụ là **quy tắc sản phẩm giả định** để bảo vệ giao diện và tránh xử lý văn bản quá lớn; không phải giới hạn chuẩn của Android.

Luồng phù hợp:

1. `ImportTextActivity` đọc và kiểm tra nội dung; nếu không hợp lệ, hiển thị thông báo hoặc kết thúc an toàn.
2. ViewModel tạo **bản nháp** ghi chú, cho Compose hiển thị nội dung và tên bài học cần gắn.
3. Người dùng xem và xác nhận lưu.
4. Repository ghi Room và lên lịch WorkManager đồng bộ khi đủ điều kiện mạng.

Không ghi thẳng mọi `EXTRA_TEXT` nhận được vào Room ngay khi Activity mở. Dữ liệu chia sẻ là **đầu vào không đáng tin**, có thể trùng lặp, quá lớn hoặc mang nội dung người dùng không muốn lưu.

**Nhận nhiều loại dữ liệu cần hợp đồng riêng.** Nếu ứng dụng nhận ảnh/PDF, không chỉ đổi filter sang `image/*` hoặc `application/pdf` rồi giữ nguyên parser văn bản. Cần đọc URI theo `EXTRA_STREAM` hoặc `ClipData` khi phù hợp, xử lý quyền truy cập tạm thời với `ContentResolver`, giới hạn dung lượng/định dạng và không phụ thuộc đường dẫn file cục bộ của ứng dụng gửi.

## 6. Intent filter và bảo mật thành phần

Thiết kế filter là một phần của kiến trúc an toàn:

| Rủi ro | Sai lầm điển hình | Cách xử lý |
| --- | --- | --- |
| Bị gọi từ ứng dụng khác | Nghĩ rằng chỉ trình duyệt mới gửi được `ACTION_VIEW` | Xem mọi input của Activity `exported=true` là không đáng tin; kiểm tra lại action, URI, extras. |
| Đọc ghi chú không có quyền | Dựa vào ID trong deep link để mở dữ liệu | Kiểm tra quyền trên Repository/backend; không để link vượt qua xác thực. |
| Vô tình nhận quá nhiều URL | Thêm nhiều `<data>` trong cùng filter | Chia filter theo cặp host/path mong muốn và xác minh parser tương ứng. |
| Lộ khóa hoặc token | Gắn token dài hạn vào link/log | Dùng cơ chế đăng nhập/ủy quyền và token ngắn hạn khi có yêu cầu bảo mật cụ thể. |
| Sửa dữ liệu bằng implicit intent | Cho phép `ACTION_EDIT` rồi tự ghi Room | Xác nhận danh tính/quyền và hành động của người dùng; tránh thao tác ghi tự động. |
| Dữ liệu chia sẻ quá lớn | Nhận text/file không giới hạn | Kiểm tra MIME thực tế, giới hạn dữ liệu, xử lý lỗi và cấp phát bộ nhớ. |
| Expose màn hình nội bộ | Đặt mọi Activity `exported=true` để “cho dễ” | Chỉ công khai Activity thật sự là cửa vào từ bên ngoài. |
| Trộn hai phiên bản ứng dụng | Link thực tế gọi vào app debug thay vì release | Kiểm tra package ID, fingerprint, tình trạng App Links và ứng dụng đang được chọn mở mặc định. |

Ngoài `android:exported`, một số tình huống cần **permission ở cấp thành phần**. Ví dụ receiver nhận broadcast nội bộ hoặc service có hành động nhạy cảm cần thiết kế riêng về permission, quyền hạn, cơ chế gửi/nhận và giới hạn chạy nền. Intent filter chỉ là bộ lọc định tuyến, **không phải cơ chế xác thực**.

## 7. Kiểm thử intent filter trước khi phát hành

Dùng ma trận kiểm thử kết hợp **đường đi hợp lệ, sai định dạng, không xác minh được và hành vi trên Android khác nhau**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Nhấn biểu tượng ứng dụng | Launcher mở `MainActivity`, không mở màn hình import. |
| Mở `https://learn.example.com/notes/note-123` | Khi App Links đã xác minh và hệ thống cho phép, mở đúng Activity và hiển thị ghi chú được phép xem. |
| Mở `https://learn.example.com/notes/` | Parser từ chối vì thiếu note ID, không crash. |
| Mở `https://evil.example/notes/note-123` | Không được app chấp nhận làm link nội bộ. |
| Mở `http://learn.example.com/notes/note-123` | Không khớp filter chỉ khai báo HTTPS. |
| Chia sẻ văn bản thuần | Ứng dụng có thể xuất hiện trong Share Sheet; hiện màn hình xem trước, chưa tự lưu. |
| Chia sẻ ảnh | Ứng dụng chỉ đăng ký `text/plain` không nên nhận ảnh như text. |
| Mở liên kết khi chưa đăng nhập | Yêu cầu đăng nhập/giải thích quyền; không hiển thị ghi chú riêng tư. |
| Đổi hướng màn hình hoặc mở lại URL | Không điều hướng lặp lại hoặc tự nhân đôi ghi chú. |
| Máy không có mạng | Có thể xem dữ liệu Room đã được phép lưu offline; xử lý thiếu dữ liệu và đồng bộ qua WorkManager khi mạng trở lại. |

### Dùng adb để gửi intent thử nghiệm

Các lệnh dưới đây giả định thiết bị/giả lập đã được kết nối qua `adb`, ứng dụng được cài bằng `applicationId = "com.example.learning"` và manifest có filter như ví dụ:

~~~shell
# Thử đúng host/path, giới hạn kết quả trong package của ứng dụng:
adb shell am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "https://learn.example.com/notes/note-123" -p com.example.learning

# Thử path sai, Activity/parser phải xử lý an toàn:
adb shell am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "https://learn.example.com/notes/" -p com.example.learning

# Gửi đoạn text qua ACTION_SEND:
adb shell am start -W -a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT "Kotlin Compose" -p com.example.learning

# Kiểm tra trạng thái xác minh các domain trên Android hỗ trợ lệnh này:
adb shell pm get-app-links com.example.learning
~~~

Đối với lệnh thử URL, tùy bộ lọc Android, Activity có thể được mở ngay cả khi parser trả về `null` (ví dụ pathPrefix cho phép path chỉ có `/notes/`). Đây là lúc kiểm tra xử lý lỗi trong Kotlin. Tùy phiên bản Android, tên/ý nghĩa trạng thái từ `pm get-app-links` có thể khác; đọc trạng thái thực tế thay vì coi mọi thông báo đều đồng nghĩa liên kết đã xác minh.

**Lưu ý về `-p`:** cờ này giới hạn phạm vi tìm ứng dụng để kiểm tra filter của chính package. Nó **không chứng minh** hệ thống sẽ tự chọn ứng dụng cho web link thật. Để kiểm tra **App Links đã được xác minh** và trải nghiệm người dùng, mở URL từ trình duyệt/ứng dụng khác mà không ép package, quan sát hành vi và lựa chọn mở mặc định. Với link minh họa `example.com`, phải thay bằng domain thật và thiết lập `assetlinks.json` trước khi kỳ vọng xác minh.

### Kiểm tra manifest cuối của bản build

Khi build, AGP có thể **merge manifest** từ module ứng dụng, source set, thư viện và build variant. Vì vậy hãy kiểm tra **Merged Manifest** trong Android Studio hoặc báo cáo manifest merger của đúng biến thể `debug`/`release`. Điều cần xác nhận là các filter, `android:exported`, package ID và quyền xuất hiện trong **manifest đã hợp nhất**, không chỉ trong file `src/main/AndroidManifest.xml` bạn vừa sửa.

Trước khi đưa AAB lên Google Play, cần kiểm thử trên **bản release đã ký** và đối chiếu fingerprint của chứng chỉ ký ứng dụng. Debug thường dùng application ID có suffix và debug signing key; kết quả App Links trên bản debug có thể khác bản release.

## 8. Bài thực hành: chọn đúng filter theo nhu cầu tiếp nhận

**Đề bài.** Ứng dụng học tập có ba yêu cầu:

1. Mở màn hình chính qua launcher.
2. Từ URL `https://study.example.com/lessons/kotlin-01`, mở màn hình chi tiết bài học. Chỉ hỗ trợ HTTPS với host `study.example.com` và path bắt đầu `/lessons/`.
3. Nhận **văn bản thuần** được chia sẻ từ ứng dụng khác để tạo bản nháp ghi chú. Không tiếp nhận ảnh, không tự lưu bản nháp nếu người dùng chưa xác nhận.

Hãy xác định cặp action/category/data của từng yêu cầu, viết các `<intent-filter>` phù hợp, chọn `android:exported`, và liệt kê ít nhất **ba kiểm thử âm tính** (input phải bị từ chối). Phân biệt việc khai báo `android:autoVerify="true"` với việc link thực sự được xác minh.

### Gợi ý tự đối chiếu

| Điểm vào | Action | Category | Data | Exported |
| --- | --- | --- | --- | --- |
| `MainActivity` | `ACTION_MAIN` | `LAUNCHER` | Không cần | `true` |
| `LessonLinkActivity` | `ACTION_VIEW` | `DEFAULT`, `BROWSABLE` | HTTPS, `study.example.com`, pathPrefix `/lessons/` | `true` |
| `ImportTextActivity` | `ACTION_SEND` | `DEFAULT` | MIME `text/plain` | `true` |

Filter của màn hình bài học:

~~~xml
<activity
    android:name=".LessonLinkActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="study.example.com"
            android:pathPrefix="/lessons/" />
    </intent-filter>
</activity>
~~~

Bộ lọc launcher và nhận văn bản áp dụng cấu trúc như mục 3. Ba kiểm thử âm tính có thể là `http://study.example.com/lessons/kotlin-01`, `https://unknown.example/lessons/kotlin-01` và `https://study.example.com/lessons/`; trường hợp cuối có thể *khớp filter* nhưng parser nghiệp vụ vẫn phải từ chối vì không có mã bài học. Thử thêm intent có action sai, MIME `image/png` hoặc văn bản rỗng/quá dài.

Với App Links, phải xuất bản file `.well-known/assetlinks.json` hợp lệ ở **domain thật**, khai báo đúng package và fingerprint của chứng chỉ ký. `autoVerify` chỉ yêu cầu Android thực hiện xác minh; nó không tạo quan hệ tin cậy nếu website chưa đáp ứng điều kiện.

## 9. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể có | Hướng điều tra |
| --- | --- | --- |
| Không tìm thấy ứng dụng trong Share Sheet | Thiếu `ACTION_SEND`, `CATEGORY_DEFAULT` hoặc MIME không khớp | Kiểm tra manifest đã hợp nhất và type của intent gửi. |
| Build/cài đặt thất bại từ Android 12 | Thành phần có filter nhưng chưa khai báo `android:exported` | Đặt `true`/`false` theo nhu cầu tiếp nhận từ bên ngoài. |
| Nhấn web link chỉ mở trình duyệt | Chưa xác minh domain, không khớp filter, lựa chọn mặc định của người dùng | Xem App Links state, assetlinks.json, package và signing fingerprint. |
| App mở nhiều URL không dự kiến | Filter gom nhiều `<data>` hoặc phạm vi path quá rộng | Tách filter theo nhóm URL, kiểm tra lại parser. |
| Crash khi mở link thiếu ID | Giả định luôn có `intent.data`, `pathSegments[1]` | Dùng kiểm tra `null` và số phân đoạn trước khi truy cập. |
| Nhận share nhưng dữ liệu bị mất | Chỉ đọc `EXTRA_TEXT` như `String`, hoặc không xử lý vòng đời | Đọc `CharSequence` phù hợp, chuyển thành state bản nháp và quản lý khi Activity bị tạo lại. |
| Link private mở ghi chú của người khác | Tin ID trong URI hoặc tin filter là cơ chế phân quyền | Kiểm tra phiên đăng nhập/quyền ở Repository và backend. |
| Debug nhận link nhưng release không nhận | Khác application ID hoặc chứng chỉ ký, cấu hình merged manifest khác | Kiểm tra package, source set, fingerprint và bản release đã ký. |

## 10. Tài liệu chính thức để tra cứu

- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters): phân biệt explicit/implicit intent, action, category, data và matching.
- [Android Developers — Manifest intent-filter element](https://developer.android.com/guide/topics/manifest/intent-filter-element): các thuộc tính XML và cách các `<data>` phối hợp.
- [Android Developers — Create deep links to app content](https://developer.android.com/training/app-links/deep-linking): deep links và bộ lọc VIEW/DEFAULT/BROWSABLE.
- [Android Developers — About App Links](https://developer.android.com/training/app-links/about): quan hệ domain–ứng dụng, xác minh và mở liên kết.
- [Android Developers — Verify Android App Links](https://developer.android.com/training/app-links/verify-android-applinks): `assetlinks.json`, trạng thái xác minh và kiểm thử.
- [Android Developers — Receive simple data from other apps](https://developer.android.com/training/sharing/receive): `ACTION_SEND`, MIME type và xử lý nội dung chia sẻ.
- [Android Developers — Behavior changes for Android 12](https://developer.android.com/about/versions/12/behavior-changes-12): yêu cầu công khai `android:exported`.
- [Android Developers — Manage app manifest files](https://developer.android.com/build/manage-manifests): kiểm tra merged manifest theo biến thể build.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): xử lý dữ liệu nhận từ bên ngoài qua Repository/Room/WorkManager.

**Nguyên tắc thiết kế:** bắt đầu từ **hành động ứng dụng thực sự có thể xử lý**, chọn `action` và `category` phù hợp, thu hẹp `data` đến đúng loại nội dung cần nhận, sau đó **kiểm tra lại toàn bộ dữ liệu ở runtime**. Chỉ công khai thành phần thật sự cần nhận intent bên ngoài; kiểm thử cả trường hợp hợp lệ lẫn cố ý gửi sai dữ liệu trên bản Android đã hợp nhất manifest và phát hành thực tế.
