# Giới hạn quyền truy cập dữ liệu theo nhu cầu tính năng trên Android

## Mục tiêu học tập

Một ứng dụng **Android xây dựng bằng Kotlin và Jetpack Compose** cho phép người dùng ghi chú, gắn ảnh, xuất tài liệu, đồng bộ bằng WorkManager và đọc ghi chú offline trong Room. Mỗi tính năng có thể cần sử dụng một phần dữ liệu trên thiết bị hoặc máy chủ. Tuy nhiên, **có thể truy cập được dữ liệu** không có nghĩa ứng dụng **nên xin quyền truy cập tất cả dữ liệu cùng loại**.

Bài học thuộc chương **Bảo vệ dữ liệu**, với chủ đề **“Giới hạn quyền truy cập dữ liệu theo nhu cầu tính năng”**. Nguyên tắc xuyên suốt là **least privilege**: chỉ xin quyền và lấy đúng dữ liệu cần thiết để thực hiện một hành động cụ thể, trong khoảng thời gian cần thiết, cho đúng tài khoản, và chấm dứt quyền truy cập khi không còn mục đích hợp lệ.

Sau bài, bạn có thể:

1. Phân biệt **quyền hệ điều hành (Android permission)**, **URI grant**, **app sandbox**, **quyền tài khoản trên server** và **phạm vi dữ liệu bên trong ứng dụng**.
2. Lập **bản đồ dữ liệu → mục đích tính năng → cách truy cập có phạm vi nhỏ nhất**.
3. Chọn **Photo Picker**, **Storage Access Framework (SAF)**, **system intent** thay vì quyền truy cập rộng khi nhiệm vụ không cần.
4. Đưa ra quy trình xin runtime permission **đúng thời điểm, có lý do, có xử lý từ chối và thu hồi quyền**.
5. Phân tích quyền về **ảnh, vị trí, camera, micro, thông báo, danh bạ**, và điều kiện khác nhau giữa các API level.
6. Thiết kế **ContentResolver, content URI, FileProvider** và các exported components tránh làm lộ tệp private.
7. Giới hạn truy vấn **Room**, token/scope API và job **WorkManager** theo tài khoản và workspace hiện hành.
8. Xác định vòng đời **tệp, bản sao lưu, bộ nhớ đệm, token và dữ liệu đã được chọn**, không giữ thừa.
9. Test cả **grant, deny, only-this-time, partial selection, revoke, logout** và phiên bản Android khác nhau.
10. Giải thích cho người dùng vì sao ứng dụng dùng dữ liệu, nhưng không ép họ cấp quyền rộng để dùng những tính năng không liên quan.

> **Bối cảnh kỹ thuật:** Ứng dụng ghi chú offline-first có Compose UI, ViewModel/StateFlow, Room entities, WorkManager sync và API máy chủ. Snippet trong bài là các ví dụ Kotlin/XML/SQL minh họa một thiết kế; cần imports, dependency AndroidX, DI, backend authorization và kiểm thử tương thích phiên bản Android cụ thể. Đây không phải source code của một ứng dụng đã build.

## 1. Least privilege là gì và vì sao không chỉ là chuyện hộp thoại quyền?

**Least privilege** nghĩa mỗi thành phần chỉ có những quyền truy cập tối thiểu cần thiết để hoàn thành nhiệm vụ hợp lệ, không được mặc định nhận khả năng đọc nhiều hơn chỉ vì nền tảng cho phép.

Ví dụ một ứng dụng ghi chú có chức năng **Gắn một ảnh**:

- Nhu cầu hợp lệ: **người dùng chọn một ảnh cụ thể** và ứng dụng đọc bytes của ảnh đó.
- Quyền quá rộng: đọc **toàn bộ thư viện ảnh** bất cứ lúc nào ứng dụng muốn.
- Thiết kế tốt hơn: mở **Android Photo Picker** và nhận URI của ảnh người dùng đã chọn; không xin quyền truy cập ảnh toàn thư viện chỉ vì có một nút Gắn ảnh.

Tương tự:

- **Xuất PDF:** người dùng chọn vị trí file thông qua **SAF CreateDocument**, ứng dụng chỉ ghi vào URI đầu ra, không yêu cầu quyền quản lý mọi tệp trên máy.
- **Chia sẻ một tệp private:** cấp **URI read permission tạm thời** cho app nhận, không public toàn bộ directory.
- **Xem ghi chú workspace X:** truy vấn Room theo **workspaceId/accountId** và API server kiểm tra quyền workspace X; không để client chọn bất kỳ accountId nào rồi server tin.
- **Đồng bộ nền:** WorkManager chỉ lấy operation có quyền của account hiện hành và payload cần gửi, không truyền toàn bộ token/note body vào WorkManager Data.

**Định nghĩa quyền truy cập theo bốn chiều:**

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Dữ liệu** | Được đọc/ghi đối tượng nào? | Một URI ảnh, một note, một workspace |
| **Mục đích** | Vì sao cần? | Đính ảnh vào note-42 |
| **Thời gian** | Cần giữ bao lâu? | Trong lúc import, hoặc đến khi người dùng xóa attachment |
| **Chủ thể** | Thành phần/tài khoản nào được dùng? | App UID, user-A, recipient được cấp URI tạm |

Một thiết kế có **permission prompt đúng** nhưng backend cho phép người dùng đọc note của tài khoản khác vẫn **không an toàn**. Ngược lại, backend phân quyền tốt nhưng Android app xin quyền đọc toàn bộ media vô cớ vẫn **không tuân theo nguyên tắc giới hạn truy cập**.

## 2. Phân biệt các lớp kiểm soát quyền

Các từ “quyền truy cập” ở Android có thể chỉ các cơ chế rất khác nhau:

| Cơ chế | Ai cấp/kiểm tra? | Giới hạn điều gì? |
|---|---|---|
| **App sandbox / UID** | Hệ điều hành Android | Dữ liệu app-private của các app khác nhau |
| **Manifest permission** | Android package/permission model | Khả năng dùng API nhạy cảm hoặc đặc quyền |
| **Runtime permission** | Người dùng + hệ điều hành | Một số dữ liệu/tác vụ nhạy cảm như vị trí, micro |
| **Picker / content URI grant** | System picker/provider + hệ điều hành | Chỉ những file/record/URI được chọn |
| **Exported component / provider rule** | Android component security | App khác có thể gọi Activity/Service/Provider nào |
| **Room query + repository guard** | Chính ứng dụng | Note nào được đưa vào màn hình từ local database |
| **Backend authorization** | Máy chủ | Tài khoản thực sự có quyền đối với tài nguyên nào |
| **WorkManager worker scope** | Scheduler + app logic | Operation nào được xử lý nền bằng credential nào |
| **Encryption/Key management** | Hệ thống và thiết kế ứng dụng | Bảo vệ nội dung lưu ở trạng thái nghỉ, không thay thế kiểm tra quyền |

**Một runtime permission không phải quyền của user trên backend.** Có **READ_MEDIA_IMAGES** không cho phép đọc ghi chú tài khoản khác trên server; có token API không cho app tự động đọc micro.

### App sandbox bảo vệ mặc định những gì?

Trên Android hiện đại, dữ liệu trong **internal app-specific storage** của ứng dụng được sandbox theo UID và cơ chế nền tảng. Đối với một app ghi chú:

~~~text
App-private storage
  /databases/notes.db
  /files/attachments/<opaque-id>
  /cache/thumbnails/<opaque-id>
~~~

Đây chỉ là **cấu trúc minh họa**, đường dẫn thực lấy từ Context và không nên hardcode. App khác thông thường không được truy cập trực tiếp các tệp internal private này.

Nhưng sandbox **không tự** giải quyết:

- Thiết bị bị xâm nhập/root hoặc debug build rò dữ liệu.
- Bản sao lưu có thể chứa dữ liệu cần bảo vệ theo policy.
- Ứng dụng tự chia sẻ một URI rộng cho app khác.
- ContentProvider/Activity exported thiếu kiểm tra quyền.
- Truy vấn Room hiển thị dữ liệu sai tài khoản **bên trong cùng UID**.
- Token server bị đưa vào log hoặc Intent.
- Mã hóa dữ liệu nhạy cảm theo threat model.

## 3. Lập bảng dữ liệu và quyền trước khi viết Manifest

Trước khi thêm một dòng **uses-permission**, hãy đặt câu hỏi: “Hành động người dùng muốn làm là gì, API có cách nào đạt được mà không cấp quyền rộng không?”

| Tính năng cụ thể | Dữ liệu tối thiểu | Cơ chế đề xuất | Quyền rộng có cần? |
|---|---|---|---|
| Viết/xem note offline | Room trong sandbox của app | DAO/Repository, account-scope | Không cần quyền đọc lưu trữ ngoài |
| Chọn một ảnh cho note | Ảnh user chỉ định | **Photo Picker** | Không cần READ_MEDIA_IMAGES cho luồng chọn bằng picker |
| Xuất tệp Markdown/PDF | URI đích do user chọn | **SAF CreateDocument** | Không cần MANAGE_EXTERNAL_STORAGE |
| Mở một tài liệu người dùng chọn | URI đích do user chọn | **SAF OpenDocument** | Không cần quét mọi thư mục |
| Ghi file private mới | bytes do app tạo | **filesDir** | Không cần quyền truy cập lưu trữ ngoài |
| Chia sẻ một attachment | Một file private cụ thể | **FileProvider + temporary URI grant** | Không cần public toàn bộ directory |
| Xem vị trí gần đúng cho ghi chú chuyến đi | Vị trí xấp xỉ | **ACCESS_COARSE_LOCATION** nếu thật sự cần | Không cần fine/background nếu không có nhu cầu |
| Ghi âm trong app | Micro khi người dùng chủ động ghi | **RECORD_AUDIO** đúng lúc | Không xin từ lúc mở app |
| Gửi thông báo đồng bộ | Permission notification tùy API/target | **POST_NOTIFICATIONS** trên phiên bản áp dụng | Không xin nếu không cần gửi notification |
| Chọn một liên hệ để chia sẻ | Một contact được chọn | System contact picker/URI grant | Thường không cần READ_CONTACTS cho luồng picker |
| Tìm tất cả ảnh để xây gallery riêng | Tập media rộng theo sản phẩm | MediaStore + permission phù hợp API/partial access | Phải chứng minh vì sao picker không đủ |
| Đồng bộ note qua mạng | Dữ liệu account được phép | API auth + **INTERNET** trong manifest | INTERNET là normal permission, không runtime prompt |

**Nguyên tắc đảo ngược:** không tạo danh sách permission trước rồi tìm cách sử dụng; bắt đầu từ tính năng, mục đích, tập dữ liệu và UX từ chối quyền.

### Bản đồ quyết định

~~~mermaid
flowchart TD
    F["Người dùng kích hoạt tính năng"] --> NEED["Cần loại dữ liệu nào?"]
    NEED --> PICK{"Có system picker/intent cho đúng đối tượng?"}
    PICK -->|Có| URI["Sử dụng URI/item được user chọn"]
    PICK -->|Không| API{"API restricted thực sự cần?"}
    API -->|Không| PRIVATE["Sandbox / API không đòi permission rộng"]
    API -->|Có| SCOPE["Chọn permission ít nhạy cảm nhất"]
    SCOPE --> PROMPT["Hỏi đúng lúc + rationale + fallback"]
    URI --> CHECK["Kiểm tra scope/lifetime và xử lý lỗi"]
    PRIVATE --> CHECK
    PROMPT --> CHECK
    CHECK --> DONE["Dùng đúng mục đích, giữ tối thiểu, dọn khi xong"]
~~~

## 4. Manifest: chỉ khai báo quyền thực sự dùng

Ứng dụng ghi chú có đồng bộ qua HTTPS thường cần **INTERNET**:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.INTERNET" />

    <application
        android:allowBackup="false"
        android:theme="@style/Theme.Notes">
        <!-- Activities, providers và components cần thiết -->
    </application>

</manifest>
~~~

**Đây là ví dụ manifest chính sách backup cực thận trọng**, không phải lời khuyên luôn đặt allowBackup=false cho mọi ứng dụng. Nếu sản phẩm cần backup/restore, hãy cấu hình **dataExtractionRules/backup policy** đúng yêu cầu và test nội dung nhạy cảm, thay vì vô hiệu hóa dựa trên thói quen.

**INTERNET là normal permission**: khai báo trong manifest, không xuất hiện hộp thoại runtime để người dùng chấp thuận giống quyền vị trí hoặc micro. Sự tồn tại của INTERNET **không cho phép** backend bỏ xác thực/phân quyền.

### Những permission không nên thêm cho ví dụ ghi chú cơ bản

Nếu chỉ có tính năng **chọn một ảnh bằng Photo Picker**, **xuất tài liệu qua SAF**, **Room notes**, **WorkManager upload**, thường **không cần**:

~~~xml
<!-- KHÔNG đưa vào manifest chỉ để làm các tính năng trên -->
<uses-permission
    android:name="android.permission.READ_MEDIA_IMAGES" />
<uses-permission
    android:name="android.permission.READ_EXTERNAL_STORAGE" />
<uses-permission
    android:name="android.permission.MANAGE_EXTERNAL_STORAGE" />
<uses-permission
    android:name="android.permission.ACCESS_FINE_LOCATION" />
<uses-permission
    android:name="android.permission.READ_CONTACTS" />
~~~

Đây là **đoạn minh họa những khai báo cần tránh**, không phải fragment cần copy vào AndroidManifest.xml. Khi một tính năng khác thật sự cần đọc thư viện ảnh rộng, vị trí chính xác hay danh bạ, phải thiết kế và kiểm thử quyền cho riêng tính năng ấy.

### Permissions có thể đến từ dependency

Ứng dụng Android có thể bị thêm quyền qua **manifest merging** của thư viện. Vì vậy chỉ nhìn AndroidManifest.xml của app **chưa đủ** để biết APK thực khai báo gì.

Khi audit:

- Kiểm **Merged Manifest** cho đúng build variant.
- Xác định từng uses-permission đến từ app hay dependency nào.
- Loại permission không có mục đích hợp lệ hoặc chỉnh manifest merge policy có chủ đích.
- Kiểm tra thay đổi khi nâng targetSdk, nâng dependency hoặc đổi plugin.
- Không vô cớ xóa permission bắt buộc cho tính năng thật; thay bằng một thiết kế có phạm vi hẹp nếu phù hợp.

**Ví dụ:** một SDK phân tích có thể đề xuất permission phụ mà app không cần. Việc chấp nhận mọi permission của thư viện làm tăng phạm vi dữ liệu và có thể tăng nghĩa vụ privacy disclosure.

## 5. Khi nào cần runtime permission?

Không phải mọi permission Android đều có hộp thoại xin quyền. Một **dangerous/runtime permission** phải được kiểm tra và xin khi app cần thực hiện thao tác nhạy cảm tương ứng, theo API level/targetSdk và nhóm quyền hiện hành.

Luồng UX nên là:

1. Người dùng bấm **một tính năng cụ thể**.
2. App xác định tính năng có cần permission thật hay có picker thay thế.
3. Kiểm tra permission đang được cấp **ngay trước khi sử dụng**.
4. Nếu chưa có, giải thích ngắn tại sao tính năng cần quyền, nhất là khi người dùng từng từ chối hoặc dễ nhầm mục đích.
5. Mở **system permission prompt**, không tự vẽ hộp thoại giả hệ thống.
6. Nếu được cấp, thực thi tính năng trong phạm vi cần.
7. Nếu bị từ chối, cho phép sử dụng phần không cần quyền, hoặc giải thích chức năng nào không thể tiếp tục.
8. Nếu quyền bị thu hồi trong lúc app chạy hoặc giữa các phiên, dừng đọc dữ liệu không còn quyền và xử lý lỗi an toàn.

### Không xin tất cả permission lúc khởi động

Một ứng dụng vừa cài đặt chưa hề mở phần “Đính kèm ảnh” thì không nên lập tức xin quyền truy cập ảnh rộng. Người dùng càng khó hiểu câu hỏi “Cho phép truy cập vị trí?” nếu họ đang gõ một note bình thường không cần vị trí.

**Hộp thoại quyền đúng thời điểm** còn giúp giảm số lượt từ chối do người dùng chưa thấy giá trị của tính năng.

### Rationale và quyền từ chối

**shouldShowRequestPermissionRationale(permission)** có thể giúp xác định khi nào nên giải thích thêm. Nhưng **false không tự chứng minh “từ chối vĩnh viễn”**: một số thời điểm trước lần xin đầu cũng là false. Không viết logic suy diễn đơn giản:

~~~kotlin
// Anti-pattern: kết luận sai trong lần chạy đầu.
val permanentlyDenied =
    !activity.shouldShowRequestPermissionRationale(
        Manifest.permission.RECORD_AUDIO
    )
~~~

Muốn phân biệt “chưa từng hỏi”, “đã hỏi và bị từ chối”, “hệ thống không hiển thị prompt nữa” có thể cần state tối thiểu do app lưu để **hướng dẫn**, nhưng **không dùng state đó thay kiểm tra permission hiện tại**. Nếu người dùng đã từ chối nhiều lần, cung cấp hành động mở **App Settings** khi họ chủ động muốn cấp lại; không bật Settings ép buộc mỗi lần.

### One-time permissions và tự thu hồi

Android hỗ trợ tùy chọn **Only this time** cho một số quyền nhạy cảm như vị trí/camera/micro trên các phiên bản phù hợp; quyền có thể hết hiệu lực khi vòng đời/điều kiện thay đổi. Android cũng có cơ chế **auto-reset** quyền runtime của ứng dụng không dùng lâu.

**Không cache một Boolean granted=true rồi giả định quyền tồn tại mãi**. Kiểm tra gần thời điểm sử dụng API và xử lý SecurityException/permission denial phù hợp. Quyền có thể bị thay đổi trong Settings khi app chạy nền.

## 6. Mẫu xin một quyền trong Jetpack Compose

Ví dụ một màn hình ghi chú hỗ trợ **gắn vị trí gần đúng** khi người dùng chủ động yêu cầu; ứng dụng chỉ cần **ACCESS_COARSE_LOCATION**.

Manifest nếu tính năng tồn tại:

~~~xml
<uses-permission
    android:name="android.permission.ACCESS_COARSE_LOCATION" />
~~~

Composable quản lý launcher và callback:

~~~kotlin
@Composable
fun ApproximateLocationButton(
    onPermissionAvailable: () -> Unit
) {
    val context = LocalContext.current

    val permissionLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) {
                onPermissionAvailable()
            }
            // Nếu bị từ chối: UI giữ tính năng chính
            // và có thể giải thích lựa chọn khác.
        }

    Button(
        onClick = {
            val permission =
                Manifest.permission.ACCESS_COARSE_LOCATION

            val granted =
                ContextCompat.checkSelfPermission(
                    context,
                    permission
                ) == PackageManager.PERMISSION_GRANTED

            if (granted) {
                onPermissionAvailable()
            } else {
                permissionLauncher.launch(permission)
            }
        }
    ) {
        Text("Gắn vị trí gần đúng")
    }
}
~~~

**Import chính:** Activity Compose **rememberLauncherForActivityResult**, Activity Result API **RequestPermission**, **ContextCompat**, **Manifest.permission**, **PackageManager**, Compose Material3 Button/Text/LocalContext. Ví dụ cố ý không yêu cầu quyền khi Composable vừa hiện; chỉ xin sau click.

**Mã trên chỉ minh họa bước kiểm tra/xin quyền.** Chưa chứa rationale UI, xử lý Settings, lấy location, cập nhật ViewModel hoặc báo lỗi provider. Khi triển khai thực tế cần:

- Đặt logic lấy vị trí vào repository/service thích hợp; tránh I/O trực tiếp trong Composable.
- Không tự động lấy vị trí liên tục sau khi cấp một lần nếu người dùng chỉ muốn gắn một lần.
- Xử lý trường hợp location provider tắt, location=null, timeout, lỗi permission bị thu hồi.
- Có nút **Bỏ qua vị trí** để người dùng vẫn lưu note.
- Đưa lời giải thích theo hành động “Gắn vị trí” và phạm vi xấp xỉ, không nói “cần để ứng dụng hoạt động” nếu thực tế chỉ tính năng phụ cần.

### Khi có rationale

Nếu Context là Activity và **shouldShowRequestPermissionRationale** trả true, có thể hiện dialog giải thích mục đích, sau đó chỉ gọi launcher khi người dùng chọn **Tiếp tục**. Giữ sự kiện xin quyền ngoài thân render; không gọi permissionLauncher.launch trong mỗi lần recomposition hoặc trong một LaunchedEffect không được user kích hoạt.

## 7. Photo Picker: chọn ảnh thay vì xin đọc toàn bộ thư viện

Đối với ứng dụng ghi chú cần **một ảnh để đính kèm**, **Android Photo Picker** là lựa chọn có phạm vi nhỏ: người dùng chọn ảnh/video muốn chia sẻ với ứng dụng; app nhận **content URI** được cấp quyền đọc tương ứng.

Với **Activity Result API** và Compose:

~~~kotlin
@Composable
fun AttachPhotoButton(
    onPhotoSelected: (Uri) -> Unit
) {
    val photoPicker =
        rememberLauncherForActivityResult(
            ActivityResultContracts.PickVisualMedia()
        ) { uri ->
            if (uri != null) {
                onPhotoSelected(uri)
            }
            // null nghĩa user không chọn hoặc hủy.
        }

    Button(
        onClick = {
            photoPicker.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts
                        .PickVisualMedia.ImageOnly
                )
            )
        }
    ) {
        Text("Chọn một ảnh")
    }
}
~~~

**Không cần xin READ_MEDIA_IMAGES** chỉ để thực hiện luồng chọn bằng Photo Picker này. AndroidX có cơ chế fallback phù hợp theo khả năng thiết bị/phiên bản; cần test trên API level/Google Play services và cấu hình cụ thể.

Từ ViewModel hoặc repository, đọc URI qua **ContentResolver**, không chuyển URI thành một file path tự suy đoán:

~~~kotlin
suspend fun importPhoto(
    context: Context,
    uri: Uri,
    destination: File
) = withContext(Dispatchers.IO) {
    context.contentResolver.openInputStream(uri)
        ?.use { source ->
            destination.outputStream().use { target ->
                source.copyTo(target)
            }
        } ?: throw IOException(
            "Không mở được ảnh đã chọn"
        )
}
~~~

**Destination phải được tạo bởi app từ ID an toàn**, trong vùng file private thích hợp, có quota/size/type validation, staging và cleanup khi lỗi. Snippet mới minh họa stream; không phải chiến lược ghi nguyên tử hoặc xác thực media hoàn chỉnh.

### Đừng giữ URI như một quyền đọc mãi mãi

Photo Picker cấp quyền truy cập theo cơ chế URI và vòng đời; quyền không mặc định tồn tại vô hạn. Nếu ảnh **phải được giữ để dùng offline**, một cách đơn giản là **copy bytes vào app-private filesDir**, lưu metadata trong Room và quản lý cleanup/backup phù hợp.

Một số luồng/phiên bản hỗ trợ **persistable read grant** cho URI được trả và điều kiện cụ thể. Chỉ dùng nếu contract thực sự cho phép; đừng gọi takePersistableUriPermission tùy tiện trên mọi URI Photo Picker rồi giả định thành công. Copy vào private storage có tính độc lập với URI nguồn cao hơn, nhưng app phải chịu trách nhiệm bảo vệ bytes đã sao chép.

### Chọn ảnh khác với quản lý thư viện ảnh

Nếu app là **trình quản lý media/gallery** thật sự, cần liệt kê rộng dữ liệu media, thì Photo Picker có thể không đủ. Khi đó phải nghiên cứu **READ_MEDIA_IMAGES/READ_MEDIA_VIDEO** (Android 13+), **Selected Photos Access / READ_MEDIA_VISUAL_USER_SELECTED** (Android 14+ với trường hợp tương ứng), quyền đã cấp từng phần, target SDK và khả năng user chọn lại. Đây là **tính năng khác** với “chọn một ảnh đính kèm”.

**Không xin quyền đọc mọi ảnh chỉ để tránh thêm một callback Picker.**

## 8. Storage Access Framework: cấp quyền theo tài liệu được chọn

Nếu người dùng muốn **mở một tệp** hoặc **xuất một tệp** ra vị trí do họ chọn, **Storage Access Framework (SAF)** thường phù hợp hơn việc xin đọc/ghi mọi tệp trong bộ nhớ dùng chung.

Ba luồng tiêu biểu:

| Hành động | Activity Result contract | Phạm vi truy cập |
|---|---|---|
| Mở tài liệu do user chọn | **OpenDocument** | URI một tài liệu; có thể giữ grant phù hợp với contract |
| Tạo tài liệu đích | **CreateDocument** | URI tài liệu mới user chọn nơi và tên |
| Chọn nhiều tài liệu | **OpenMultipleDocuments** | Những URI cụ thể user đã chọn |

### Xuất ghi chú ra một tệp JSON

Trong Composable:

~~~kotlin
@Composable
fun ExportNotesButton(
    onDestinationChosen: (Uri) -> Unit
) {
    val createDocument =
        rememberLauncherForActivityResult(
            ActivityResultContracts.CreateDocument(
                "application/json"
            )
        ) { uri ->
            if (uri != null) {
                onDestinationChosen(uri)
            }
        }

    Button(
        onClick = {
            createDocument.launch("notes-export.json")
        }
    ) {
        Text("Xuất ghi chú")
    }
}
~~~

Sau khi user chọn URI, repository có thể mở stream:

~~~kotlin
suspend fun exportDocument(
    context: Context,
    uri: Uri,
    writeJson: suspend (OutputStream) -> Unit
) = withContext(Dispatchers.IO) {
    val output =
        context.contentResolver.openOutputStream(
            uri,
            "w"
        ) ?: throw IOException("Không thể ghi tài liệu")

    output.use { stream ->
        writeJson(stream)
    }
}
~~~

**Giới hạn của snippet:** Định dạng output, chế độ mở **"w"**, hỗ trợ stream/seek và khả năng thay thế dữ liệu tùy **DocumentProvider**. Nên sử dụng API theo contract provider, xử lý lỗi/tệp một phần và kiểm thử export lớn; hàm **writeJson** thực tế phải stream dữ liệu với serializer thích hợp. Với create/export, việc mở hoặc ghi lỗi không có nghĩa provider đã rollback nội dung từng ghi; cần thông báo chính xác cho user.

**URI không phải file path**. Một URI như **content://.../document/...** được quản lý bởi ContentProvider; **File(uri.path)** không phải cách truy cập hợp lệ. Luôn dùng **ContentResolver.openInputStream/openOutputStream/openFileDescriptor** theo nhu cầu và quyền đã cấp.

### Mở tài liệu và giữ quyền hợp lệ

Nếu app cần tiếp tục đọc lại một tài liệu do user chọn ở các phiên sau, **ACTION_OPEN_DOCUMENT** có cơ chế **persistable URI permission** khi provider/Intent grant đáp ứng điều kiện. Khi nhận URI, có thể gọi:

~~~kotlin
fun persistReadAccess(
    context: Context,
    uri: Uri
) {
    context.contentResolver
        .takePersistableUriPermission(
            uri,
            Intent.FLAG_GRANT_READ_URI_PERMISSION
        )
}
~~~

**Chỉ gọi trên URI có persistable grant được cấp**, như luồng OpenDocument phù hợp; lời gọi có thể ném **SecurityException** nếu không đủ điều kiện. Không dùng hàm này cho mọi URI tùy ý.

**Persisted permission không có nghĩa tài liệu tồn tại mãi hoặc app còn được user cho phép theo chính sách mới**: file có thể bị xóa, provider không còn sẵn, quyền bị thu hồi hoặc scope tài khoản thay đổi. Luôn xử lý file missing/permission error và cho người dùng chọn lại.

### Khi nào nên copy tài liệu vào app-private storage?

- Khi người dùng muốn **đính tệp** vào note và cần đọc offline lâu dài.
- Khi URI của nguồn có thể không còn tồn tại hoặc grant không bền.
- Khi ứng dụng cần một snapshot nội dung bất biến để upload sau.

Khi copy:

1. Thông báo rõ rằng app sẽ lưu một bản sao.
2. Chọn đường dẫn private an toàn dựa trên opaque ID.
3. Giới hạn kích thước, loại tệp và kiểm tra nội dung nếu phù hợp.
4. Copy bằng I/O dispatcher, staging và cleanup lỗi.
5. Ghi metadata trong Room theo note/account, không dùng tên file nguồn như khóa duy nhất.
6. Xóa bản sao theo retention/logout/delete policy.

## 9. App-private files và chia sẻ tối thiểu bằng FileProvider

Một tệp trong **filesDir** không tự mở được từ ứng dụng khác bằng raw file path. Khi người dùng chủ động chọn **Chia sẻ ghi chú**, có thể cấp một **content URI** cho riêng tệp cần gửi bằng **FileProvider**.

### FileProvider trong Manifest

~~~xml
<provider
    android:name=".sharing.NotesFileProvider"
    android:authorities="com.example.notes.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">

    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/share_paths" />
</provider>
~~~

Khai báo lớp provider riêng kế thừa **androidx.core.content.FileProvider**, thay vì dùng trực tiếp lớp cơ sở (tài liệu AndroidX lưu ý việc dùng trực tiếp có thể gặp lỗi trên một số thiết bị):

~~~kotlin
package com.example.notes.sharing

import androidx.core.content.FileProvider

class NotesFileProvider : FileProvider()
~~~

**Authority** và package trong đoạn ví dụ là giá trị minh họa. Trong app thật, nên tạo authority từ applicationId/config phù hợp để không collision giữa build variants. FileProvider cho phép chia sẻ URI tạm dù **android:exported=false**, nhờ grant URI đúng cách.

Một cấu hình **share_paths.xml** giới hạn chỉ thư mục tệp đã chuẩn bị để chia sẻ:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="shareable_notes"
        path="shared/" />
</paths>
~~~

**Đây là đoạn tham chiếu trong tài liệu**, không được tạo file XML ngoài phạm vi bài được giao. Điểm an toàn là **chỉ expose subtree cần chia sẻ**, tránh **path="."** cho mọi nội dung filesDir nếu ứng dụng không thật sự cần; không đưa secret tokens hoặc database vào directory được FileProvider expose.

### Tạo Intent chia sẻ

~~~kotlin
fun shareOneTextFile(
    context: Context,
    file: File
) {
    val authority =
        context.packageName + ".fileprovider"

    val uri = FileProvider.getUriForFile(
        context,
        authority,
        file
    )

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_STREAM, uri)
        addFlags(
            Intent.FLAG_GRANT_READ_URI_PERMISSION
        )
        clipData = ClipData.newUri(
            context.contentResolver,
            "Shared note",
            uri
        )
    }

    context.startActivity(
        Intent.createChooser(send, "Chia sẻ ghi chú")
    )
}
~~~

**File** phải nằm trong path đã cho phép bởi FileProvider; ví dụ trên giả định authority trong Manifest khớp **packageName + ".fileprovider"**. Nếu dùng applicationIdSuffix hoặc authority khác, cần một nguồn cấu hình thống nhất.

**Không dùng file:// URI** để cố vượt cơ chế provider. **Không cho FLAG_GRANT_WRITE_URI_PERMISSION** khi người nhận chỉ cần đọc. Không trả về toàn bộ danh sách filesDir khi người dùng chỉ muốn chia sẻ một tệp.

### Chia sẻ URI không có nghĩa người nhận không lưu được nội dung

Permission URI là khả năng đọc **tạm thời**, nhưng app nhận có thể **sao chép nội dung trong thời gian được cấp quyền**. Vì vậy:

- Không chia sẻ file có thông tin cá nhân ngoài mục đích người dùng xác nhận.
- Có màn hình xem trước hoặc cảnh báo với tài liệu nhạy cảm.
- Giảm metadata không cần thiết trong bản export.
- Sau khi chia sẻ, revoke grant theo vòng đời và chính sách tương ứng, nhưng không hứa thu hồi những bản sao đã được người nhận lưu.

## 10. Components exported và đường đi dữ liệu ngoài UI

Một **Activity**, **Service**, **BroadcastReceiver** hoặc **ContentProvider** xuất ra bên ngoài có thể trở thành cửa vào dữ liệu, ngay cả khi app không xin bất kỳ runtime permission nhạy cảm nào.

### Mẫu Activity nội bộ

~~~xml
<activity
    android:name=".ui.InternalNoteDetailsActivity"
    android:exported="false" />
~~~

Nếu component chỉ dùng trong app, **exported=false** ngăn app khác trực tiếp gọi component này như một entry point thông thường.

**Các launcher/activity có intent filter** và một số use case tương tác bên ngoài thật sự cần exported=true. Khi ấy phải xác thực input, caller và quyền với tài nguyên, không mặc định intent đến từ người dùng đáng tin cậy.

### ContentProvider bảo vệ dữ liệu

Nếu app cung cấp provider cho app khác, cần kiểm soát:

- **android:exported** có thực sự cần true?
- **android:permission / readPermission / writePermission** hoặc URI grants có giới hạn đúng?
- Provider có expose đường dẫn, SQL selection, file descriptor hoặc dữ liệu của tài khoản khác không?
- **Uri** có được parse/validate và canonicalize thay vì ghép đường dẫn không an toàn?
- Các quyền grant có được thu hồi khi đối tượng được xóa hoặc người dùng thay đổi phạm vi không?

**ContentProvider exported=false** vẫn có thể cấp quyền URI tạm khi cấu hình grantUriPermissions đúng. Với FileProvider, đó là mẫu mặc định thích hợp.

### PendingIntent và Intent extras

Với notification “Mở ghi chú”, tránh đưa **access token**, body đầy đủ hay secrets vào Intent extras. Chỉ truyền **ID tối thiểu**, sau đó Activity/Repository **kiểm tra lại user đang đăng nhập có quyền đọc ID ấy**. Không tin dữ liệu đi qua Intent chỉ vì nó được app tạo trước đó.

Đối với **PendingIntent**, chọn **FLAG_IMMUTABLE** khi không cần bên nhận sửa intent, và chỉ dùng mutable khi use case bắt buộc và đã được kiểm soát. Với notification/action có exported components, kiểm tra khả năng giả mạo/tái sử dụng trên API level áp dụng.

### Không coi ID khó đoán là phân quyền

Một URI chứa UUID khó đoán **không thay thế auth**. Nếu một endpoint server **GET /notes/{id}** trả nội dung chỉ vì người gọi biết ID, đó vẫn là lỗi kiểm soát truy cập (IDOR/BOLA) dù ID dài 128 bit.

## 11. Giới hạn dữ liệu Room theo account và workspace

Android permission quản lý những khả năng của app đối với dữ liệu hệ điều hành. **Bên trong cùng app**, tất cả dữ liệu Room thường thuộc một UID; Room **không tự biết** user-A có quyền xem note nào của user-B.

Giả sử ứng dụng có thể đăng nhập nhiều tài khoản và một tài khoản có nhiều workspace:

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = [
        "accountId",
        "workspaceId",
        "noteId"
    ],
    indices = [
        Index(value = ["accountId", "workspaceId"])
    ]
)
data class NoteEntity(
    val accountId: String,
    val workspaceId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val deleted: Boolean
)
~~~

DAO phải lọc theo scope được repository kiểm soát:

~~~kotlin
@Dao
interface ScopedNoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :account
          AND workspaceId = :workspace
          AND deleted = 0
        ORDER BY noteId
        """
    )
    fun observeNotes(
        account: String,
        workspace: String
    ): Flow<List<NoteEntity>>
}
~~~

**Không đủ** để chỉ ẩn các note khác tài khoản trong Compose sau khi DAO đã trả tất cả:

~~~kotlin
// Anti-pattern: DAO lấy mọi note rồi Compose
// tự lọc account bằng Kotlin. Dữ liệu đã
// vượt qua ranh giới repository/UI.
val allNotes = noteDao.getAllNotes()
val visible = allNotes.filter { it.accountId == accountId }
~~~

Truy vấn theo account/workspace ngay tại DAO hạn chế dữ liệu chảy vào các layer không cần. **Tuy nhiên đây không phải security boundary giống backend** khi mã độc thực thi trong cùng app UID; kiểm tra backend quyền độc lập vẫn là bắt buộc.

### Tài khoản và workspace không được lấy từ input không tin cậy

Repository nên lấy **currentAccount/currentWorkspace** từ session đã xác thực và kiểm tra, không cho một deep link hoặc thông số điều hướng tự ghi đè accountId rồi tin đó là scope hợp lệ.

~~~kotlin
data class SessionScope(
    val accountId: String,
    val workspaceId: String
)

class NotesReader(
    private val dao: ScopedNoteDao,
    private val session: SessionProvider
) {
    fun visibleNotes(): Flow<List<NoteEntity>> =
        session.activeScope.flatMapLatest { scope ->
            if (scope == null) {
                flowOf(emptyList())
            } else {
                dao.observeNotes(
                    account = scope.accountId,
                    workspace = scope.workspaceId
                )
            }
        }
}
~~~

**SessionProvider** là abstraction do ứng dụng định nghĩa. Khi đăng xuất, **activeScope=null** phải làm UI dừng hiển thị note cũ ngay. Nếu session/permission backend bị thay đổi, client cũng phải có cơ chế invalidate local cache theo policy.

### File bytes phải có cùng scope với Room metadata

Nếu Room query đã theo account nhưng attachment path lưu như **filesDir/attachmentId** và attachmentId có thể trùng giữa account, app có thể đọc nhầm file. Cần **account/workspace-scoped storage namespace** hoặc mapping với opaque unique ID do repository kiểm soát. Không ghép raw accountId do người dùng nhập trực tiếp vào path để tránh traversal/collision.

## 12. Backend authorization và least privilege token

Ngay cả khi Android không cấp quyền đọc thư viện ảnh, một token server có quyền **read/write all notes** vẫn có thể tạo phạm vi lớn hơn cần thiết. Backend phải xác minh **ai đang gọi** và **tài nguyên nào họ được phép dùng** cho mỗi request.

| Thao tác | Quyền nghiệp vụ cần | Kiểm tra tại server |
|---|---|---|
| GET note-42 | Read note-42 trong workspace hiện hành | User là thành viên có quyền đọc |
| PATCH note-42 | Write note-42 | Quyền sửa, revision/version khi cần |
| DELETE note-42 | Delete note-42 | Quyền xóa và precondition |
| POST upload attachment | Add attachment cho note được phép | Loại file, size, quota, ownership |
| GET delta changes | Read đúng workspace/stream | Cursor và auth scope nhất quán |
| Export note | Export/read collection được phép | Quyền, audit và hạn mức thích hợp |

**Không để client gửi accountId="user-B" rồi backend tin nó mà không so token/session.** Backend phải derive principal từ auth, kiểm tra quan hệ principal–resource; việc client truyền accountId để route chỉ là gợi ý cần xác minh.

### Token scope và vòng đời

Nếu backend hỗ trợ **OAuth scopes/claims/roles**, cấp quyền theo mục đích và audience phù hợp; không cấp quyền quản trị cho một app mobile chỉ vì nó cần đọc ghi chú. Token ngắn hạn, refresh token, device auth và revocation là các mảnh riêng cần thiết kế theo threat model.

**HTTPS/TLS bảo vệ đường truyền, không thay cho authorization.** **Token trong DataStore** cũng không tự được mã hóa chỉ vì dùng DataStore. Với secrets, cân nhắc **Android Keystore** và hệ thống lưu credential phù hợp, bảo vệ khỏi log/clipboard/backup và định nghĩa cách logout/xóa key.

### Phân quyền còn áp dụng sau khi đồng bộ về máy

Nếu user mất quyền truy cập workspace X nhưng Room vẫn giữ note X offline:

1. Dừng hiển thị ngay sau khi biết phiên quyền bị revoke.
2. Hủy/quản lý sync work có scope không còn hợp lệ.
3. Dọn/xóa cache và local files theo chính sách bảo mật, retention và offline semantics.
4. Không gửi lại outbox đã mất quyền chỉ vì mạng trở lại.
5. Nếu cần bảo toàn bản nháp chưa gửi, xem xét nghĩa vụ privacy và chính sách sản phẩm; **không tự mặc định giữ lại dữ liệu đã bị thu hồi quyền**.

## 13. WorkManager: tác vụ nền không được có quyền vượt người dùng

WorkManager có thể chạy **sau khi màn hình đóng**, hoặc sau khi mạng trở lại. Điều đó không có nghĩa Worker có quyền tiếp tục upload mọi dữ liệu trong mọi hoàn cảnh.

Ví dụ worker dùng một outbox theo account:

~~~kotlin
class ScopedSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: ScopedSyncRepository
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val scope = repository.validCurrentScope()
            ?: return Result.failure()

        return try {
            repository.uploadPendingFor(
                accountId = scope.accountId,
                workspaceId = scope.workspaceId
            )
            Result.success()
        } catch (io: IOException) {
            Result.retry()
        }
    }
}
~~~

**ScopedSyncRepository là contract ứng dụng tự định nghĩa**; WorkerFactory/DI phải cung cấp dependency. Ví dụ này chưa xử lý 401/403/conflict/cancellation; production phải phân loại chính xác, kiểm tra scope **trước khi gửi từng batch** và **trước khi commit response** để không lấy response A ghi vào trạng thái account B.

### Không gửi token/PII trong WorkManager Data

~~~kotlin
val request =
    OneTimeWorkRequestBuilder<ScopedSyncWorker>()
        .setInputData(
            workDataOf(
                "sync_kind" to "notes"
            )
        )
        .build()
~~~

**InputData** ở đây chỉ chứa loại job không nhạy cảm; Worker lấy session/token hợp lệ từ credential provider ở thời điểm chạy. Nếu phải truyền scoped identifier, dùng ID opaque và luôn xác minh owner. Không đưa **bearer token, body note, mật khẩu, raw URI cá nhân** vào WorkManager input/progress/outputData.

### Network constraint không tạo quyền

~~~kotlin
val constraints =
    Constraints.Builder()
        .setRequiredNetworkType(
            NetworkType.CONNECTED
        )
        .build()
~~~

CONNECTED chỉ nghĩa scheduler chờ network constraint, **không** cấp quyền đọc account khác hoặc bảo đảm server nhận request. Worker phải dùng auth/token/permission tương ứng nghiệp vụ.

### User logout trong lúc upload

~~~text
T0: Worker đọc 5 operation của user-A
T1: User logout A và login B
T2: HTTP response cho A về muộn
T3: Không được ghi response A vào projection/outbox của B
~~~

Thiết kế cần **account-scoped transaction**, session generation hoặc lease, work name theo account, và response commit có predicate kiểm ownership. Không chỉ kiểm currentAccount ở đầu doWork rồi giả định nó không đổi trong hàng chục giây tiếp theo.

## 14. Độ nhạy cảm của dữ liệu, cache và backup

Giảm quyền không chỉ là Manifest. Một bức ảnh được người dùng chọn bằng Photo Picker vẫn có thể chứa **GPS EXIF**, tên người, văn bản nhạy cảm. Một file export có thể chứa email, số điện thoại hoặc bản nháp nội bộ. Cần giới hạn **dữ liệu thật sự lưu hoặc gửi đi**.

### Phân loại dữ liệu

| Loại dữ liệu | Ví dụ | Chính sách gợi ý |
|---|---|---|
| Public | Icon, tài liệu hướng dẫn chung | Có thể cache theo chính sách |
| Personal | Tiêu đề và nội dung ghi chú, attachment | Scope/account, retention, backup policy |
| Sensitive | Token, credentials, note được khóa, tài liệu riêng | Không log, giảm lifetime, mã hóa theo threat model |
| Ephemeral | Thumbnail tái tạo được, temporary export | cacheDir, dọn khi hết sử dụng |
| User-owned exported | Tệp user chọn xuất qua SAF | Giải thích nơi lưu/khả năng chia sẻ |

**Không xem filesDir hoặc Room là tự động mã hóa ứng dụng.** Android cung cấp sandbox và mã hóa thiết bị theo nền tảng, nhưng bảo vệ dữ liệu ứng dụng theo yêu cầu có thể đòi key management và lớp encryption riêng, nhất là khi hỗ trợ backup, nhiều tài khoản hoặc threat model đặc biệt.

### Xóa dữ liệu khi không còn nhu cầu

- Người dùng xóa ảnh đính kèm: Room metadata và bytes private cần cleanup nhất quán, không để orphan file vô hạn.
- Logout: cần chính sách xóa/giữ cache account, key và pending work minh bạch.
- Người dùng hủy chọn ảnh: không tạo bản sao private ngoài ý định.
- Thumbnail có thể tái tạo: giữ trong cacheDir với TTL/quota phù hợp.
- Dữ liệu được chọn từ URI: không sao chép luôn toàn bộ metadata hoặc file ngoài mục đích.
- Export tạm: hạn chế file trung gian; xóa bản sao không còn dùng sau khi tạo đích SAF.

### Backup là một đường đi dữ liệu riêng

Dữ liệu private có thể được đưa vào backup hoặc device transfer tùy cấu hình Android/targetSdk và policy. Phải xác định **những bảng/file nào được phép backup**, loại trừ token/khóa hoặc các nội dung cần không đồng bộ ra khỏi thiết bị theo chính sách. Nếu app tự mã hóa dữ liệu, cần thiết kế **key recovery/restore**: Keystore key có thể không đi cùng bản backup và dữ liệu được phục hồi có thể không giải mã được nếu không có chiến lược phù hợp.

**Không khẳng định “app-private nên không bao giờ rời thiết bị”**; backup, chia sẻ, analytics, crash logs và đồng bộ server là những đường xuất dữ liệu phải được đánh giá riêng.

## 15. Permission và lựa chọn thay thế theo phiên bản Android

Cùng một tính năng có thể cần cách xử lý khác nhau theo **device API level, target SDK** và loại dữ liệu. Vì vậy không nên viết một luồng “xin storage permission” dùng chung cho mọi Android từ cũ đến mới.

### Bảng đối chiếu nhanh

| Chủ đề | Điểm cần nhớ | Thiết kế giới hạn quyền |
|---|---|---|
| Android 10+ / scoped storage | Quyền truy cập shared storage thay đổi theo API level, target và đường đi dữ liệu | Dùng SAF/MediaStore/Photo Picker đúng mục đích |
| Android 11+ / one-time | Một số permission nhạy cảm cho phép “Only this time” | Kiểm tra tại lúc dùng, không giữ granted=true vĩnh viễn |
| Android 12+ / location | Người dùng có thể chọn approximate thay vì precise | Chỉ xin coarse nếu không cần tọa độ chính xác |
| Android 13+ / notifications | Có runtime permission **POST_NOTIFICATIONS** theo target/điều kiện tương ứng | Chỉ xin khi app thực sự cần notification; có UX khi từ chối |
| Android 13+ / visual media | **READ_MEDIA_IMAGES** và **READ_MEDIA_VIDEO** liên quan truy cập media rộng theo trường hợp | Với chọn một ảnh, ưu tiên Photo Picker không xin permission rộng |
| Android 14+ / Selected Photos Access | Người dùng có thể cho phép một tập ảnh/video được chọn; custom gallery cần xử lý partial access | Dùng Photo Picker hoặc hỗ trợ **READ_MEDIA_VISUAL_USER_SELECTED** nếu thật sự quản lý media theo quyền |
| Nhiều API level / system picker | SAF và Photo Picker cấp quyền theo đối tượng | Không suy ra quyền đọc mọi tệp hoặc media |

**READ_MEDIA_VISUAL_USER_SELECTED** được giới thiệu ở Android 14, thường cần quan tâm khi app **tự xây gallery picker** và yêu cầu **READ_MEDIA_IMAGES/VIDEO** trong những điều kiện API/target thích hợp. Nó **không phải permission bắt buộc để dùng Android Photo Picker** thông thường. Khi app dùng custom gallery, hãy test cả truy cập **full, selected/partial, denied**, thay đổi lựa chọn trong Settings và grant hết hiệu lực.

### Nếu cần đọc thư viện ảnh rộng thật sự

Ứng dụng quản lý ảnh có thể có lý do chính đáng để đọc nhiều ảnh, nhưng phải:

1. Giải thích tại sao chọn từng ảnh bằng Photo Picker không đủ.
2. Xác định nhóm dữ liệu ảnh/video thực sự dùng.
3. Yêu cầu permission đúng API level/target và phạm vi người dùng cho phép.
4. Xem partial access là tập hợp ảnh hữu hạn, không xem là mọi ảnh của thiết bị.
5. Hỗ trợ user **chọn thêm ảnh** hoặc điều chỉnh quyền mà không khiến UI lỗi.
6. Kiểm tra lại permission khi app resume; không dùng kết quả check đã cache.
7. Không cố chuyển sang **MANAGE_EXTERNAL_STORAGE** chỉ để đơn giản hóa việc lấy file path.

### Camera và micro

**Một ứng dụng tự điều khiển camera bằng CameraX/Camera2** thường cần khai báo/xin **CAMERA** đúng lúc tính năng chụp được kích hoạt. Nhưng nếu mục đích chỉ là yêu cầu **ứng dụng camera hệ thống chụp rồi trả kết quả**, một Intent/ActivityResult contract phù hợp có thể thực hiện mà **app gọi không cần quyền CAMERA trực tiếp**, tùy thiết kế và target/API. Nếu app đã khai báo CAMERA, phải kiểm tra hành vi permission tương ứng thay vì giả định Intent luôn bỏ qua mọi permission check.

**RECORD_AUDIO** chỉ nên xin khi người dùng thực sự bắt đầu tính năng thu âm; cần giải thích phạm vi và cung cấp điều khiển dừng rõ ràng. Không xin micro để ghi note văn bản bình thường.

### Vị trí chính xác và nền

Nếu ứng dụng muốn gắn **thành phố/khu vực** vào note, quyền **coarse location** có thể đủ. Nếu muốn định vị ở độ chính xác cao, cần chứng minh vì sao fine location cần thiết và xử lý người dùng chỉ cho phép approximate. **Background location** là mức xâm nhập cao hơn, thường chỉ dành cho tính năng cốt lõi có nhu cầu truy cập khi app không được dùng trực tiếp; cần tuân theo luồng permission và chính sách nền tảng/Google Play tương ứng.

**Không xin ACCESS_BACKGROUND_LOCATION** chỉ vì ứng dụng có WorkManager đồng bộ qua mạng; đồng bộ ghi chú không cần vị trí nền.

## 16. Luồng thiết kế từ tính năng tới quyền

Một quy trình review giúp mọi thành viên Android, backend và sản phẩm thống nhất:

### Bước 1 — Mô tả mục đích bằng một câu

Ví dụ: **“Người dùng gắn một ảnh cụ thể vào note họ đang soạn”**, không phải câu mơ hồ “ứng dụng cần ảnh”.

### Bước 2 — Xác định đối tượng nhỏ nhất

- Một file do user chọn.
- Một note đang mở.
- Một workspace được cấp quyền.
- Một vị trí gần đúng tại lúc user nhấn nút.
- Một contact recipient do user chỉ định.

### Bước 3 — Kiểm tra API hẹp trước

- Photo Picker thay quyền media rộng.
- SAF OpenDocument/CreateDocument thay duyệt filesystem toàn bộ.
- Contact picker thay READ_CONTACTS khi chỉ chọn một người.
- Intent chụp ảnh bởi app camera hệ thống thay điều khiển camera trực tiếp nếu use case phù hợp.
- filesDir thay truy cập shared storage cho file private.

### Bước 4 — Chọn quyền và thời điểm

Nếu thực sự cần dangerous permission, khai báo đúng manifest, kiểm tại runtime và chỉ hỏi sau sự kiện user liên quan. Có rationale trung thực, xử lý từ chối và đường thay thế.

### Bước 5 — Bảo vệ dữ liệu sau khi nhận

Khi app đã đọc được một ảnh, không có nghĩa nên giữ ảnh vô hạn hoặc gửi ảnh lên mọi dịch vụ analytics. Định nghĩa:

- Nơi lưu.
- Ai đọc được.
- Có copy vào app-private không.
- Có upload không, upload đến server nào.
- Giữ trong bao lâu.
- Cách xóa/thay thế.
- Cách user kiểm soát và thu hồi.

### Bước 6 — Đánh giá backend và background

Kiểm quyền **người dùng đăng nhập** trên server cho mỗi resource. Kiểm worker chỉ xử lý đúng account/workspace sau khi session đổi.

### Bước 7 — Kiểm thử đường thất bại

Từ chối quyền, chỉ cấp một phần, revoke trong Settings, file biến mất, provider crash, permission hết hiệu lực, server trả 403, mất mạng, backup/restore hoặc user logout.

### Ví dụ bản đồ dữ liệu đầu-cuối

~~~mermaid
flowchart TD
    TAP["User nhấn Gắn ảnh cho note-42"] --> PICKER["Photo Picker"]
    PICKER --> URI["URI ảnh được chọn"]
    URI --> VALIDATE["Kiểm MIME/size/scope"]
    VALIDATE --> COPY["Copy app-private vào staging"]
    COPY --> ROOM["Room metadata account + note"]
    ROOM --> WORK["WorkManager outbox"]
    WORK --> AUTH["Kiểm session + API authorization"]
    AUTH --> SERVER["Upload attachment note-42"]
    SERVER --> ACK["ACK → Room cập nhật"]
    ROOM --> UI["Compose: preview + tiến độ"]
    PICKER -->|Hủy chọn| NOOP["Không tạo attachment"]
    AUTH -->|Mất quyền| STOP["Dừng upload / scope cleanup"]
~~~

**Một bước thất bại không cấp quyền rộng hơn:** nếu Photo Picker URI hết hạn trước khi upload, app nên dùng bản sao đã được người dùng cho phép lưu, hoặc mời chọn lại ảnh; **không tự xin quyền đọc toàn bộ thư viện** để né lỗi.

## 17. Quan sát/audit quyền mà không thu thập quá nhiều dữ liệu

Cần đo tính ổn định và sự tôn trọng lựa chọn người dùng, nhưng không biến hệ thống analytics thành nguồn rò rỉ thông tin.

Những chỉ số có thể hữu ích:

- Tỷ lệ người dùng hủy chọn ảnh hoặc tài liệu.
- Tỷ lệ quyền được cấp/từ chối theo tính năng (ở mức tổng hợp, không gắn nội dung nhạy cảm).
- Số lần gặp SecurityException từ URI bị thu hồi.
- Tỷ lệ export thành công/thất bại, loại lỗi được ẩn danh.
- Số lần worker bị dừng vì không còn quyền workspace.
- Số lần truy cập resource bị backend từ chối, phân loại lỗi mà không log toàn bộ body.

**Không nên log:** raw bearer token, tên tệp chứa thông tin cá nhân, bytes ảnh, note body, nguyên URI có thể lộ thông tin, nội dung clipboard, tọa độ GPS chính xác khi không cần.

### Permission audit nên ghi điều gì?

Một bảng review cho team kỹ thuật có thể chứa:

| Hạng mục | Ví dụ điền |
|---|---|
| Tính năng | Gắn ảnh vào note |
| Chủ thể dữ liệu | Ảnh user chọn |
| Lựa chọn API | Photo Picker |
| Manifest permission | Không cần quyền media rộng |
| Grant lifetime | Theo URI/contract; copy để offline |
| Storage | app-private filesDir + Room metadata |
| Backend scope | user có quyền sửa note |
| Xóa dữ liệu | Khi xóa attachment/note và theo policy |
| Từ chối/hủy | UI quay lại note, không tạo attachment |
| Chủ sở hữu review | Android team + Security/Product |

Bảng này có giá trị hơn một checklist “xin tất cả quyền và đã có popup” vì nó buộc người thiết kế nghĩ tới **phạm vi, vòng đời, nơi dữ liệu đi tới**.

## 18. Kiểm thử từng lớp quyền

Không có một test duy nhất chứng minh toàn bộ thiết kế least privilege. Nên chia thành các lớp:

| Lớp | Test gì? | Công cụ phù hợp |
|---|---|---|
| **Manifest/APK** | Quyền cuối cùng sau manifest merge | Merged Manifest, build variant inspection |
| **Runtime** | Check/Request/deny/one-time/revoke | Instrumentation, emulator, kiểm thử Settings |
| **Photo Picker/SAF** | Hủy, URI grant, content stream, provider lỗi | ActivityResult test/fake và test trên thiết bị |
| **FileProvider** | URI chỉ cho phép thư mục share, FLAG_GRANT_READ_URI_PERMISSION | Instrumented integration test |
| **Room** | Không lẫn account/workspace, logout Flow clear | Room in-memory/instrumentation + repo test |
| **Backend** | 401/403/BOLA, quyền thay đổi giữa request | API integration/authz tests |
| **WorkManager** | Worker có session phù hợp, không commit sai account | Worker test + fake API/Room transaction |
| **Backup/restore** | Token/key/cache/attachment được giữ/xóa đúng policy | Test backup/restore trên API mục tiêu |
| **Accessibility/UX** | Rationale, từ chối, chọn dữ liệu và fallback | Compose UI tests/manual accessibility |

### Unit test quyết định khả năng cần quyền

Để kiểm tra rule thiết kế mà không cần Android runtime, tạo một hàm thuần:

~~~kotlin
enum class FeatureAction {
    PICK_ONE_PHOTO,
    EXPORT_ONE_DOCUMENT,
    ADD_APPROXIMATE_LOCATION,
    RECORD_AUDIO,
    SYNC_NOTES
}

enum class AccessMechanism {
    PHOTO_PICKER,
    SAF_CREATE_DOCUMENT,
    COARSE_LOCATION_PERMISSION,
    RECORD_AUDIO_PERMISSION,
    INTERNET_NORMAL_PERMISSION
}

fun accessForFeature(
    action: FeatureAction
): AccessMechanism = when (action) {
    FeatureAction.PICK_ONE_PHOTO ->
        AccessMechanism.PHOTO_PICKER

    FeatureAction.EXPORT_ONE_DOCUMENT ->
        AccessMechanism.SAF_CREATE_DOCUMENT

    FeatureAction.ADD_APPROXIMATE_LOCATION ->
        AccessMechanism.COARSE_LOCATION_PERMISSION

    FeatureAction.RECORD_AUDIO ->
        AccessMechanism.RECORD_AUDIO_PERMISSION

    FeatureAction.SYNC_NOTES ->
        AccessMechanism.INTERNET_NORMAL_PERMISSION
}
~~~

Test:

~~~kotlin
class LeastPrivilegeDecisionTest {

    @Test
    fun singlePhotoUsesPicker() {
        assertEquals(
            AccessMechanism.PHOTO_PICKER,
            accessForFeature(
                FeatureAction.PICK_ONE_PHOTO
            )
        )
    }

    @Test
    fun exportUsesDocumentUri() {
        assertEquals(
            AccessMechanism.SAF_CREATE_DOCUMENT,
            accessForFeature(
                FeatureAction.EXPORT_ONE_DOCUMENT
            )
        )
    }

    @Test
    fun coarseLocationAvoidsFineByDefault() {
        assertEquals(
            AccessMechanism.COARSE_LOCATION_PERMISSION,
            accessForFeature(
                FeatureAction.ADD_APPROXIMATE_LOCATION
            )
        )
    }
}
~~~

**Giới hạn:** Đây là mô hình quyết định ban đầu, không phải permission framework cho mọi Android. Nó không thay kiểm tra API level, targetSdk, manifest, UI event, Device Policy, user approval hoặc backend security.

### Test runtime permission đã được thu hồi

Một ca đo được:

~~~text
GIVEN:
  User đang ở màn hình Gắn vị trí gần đúng.
  ACCESS_COARSE_LOCATION đang được cấp.

WHEN:
  User vào Settings và thu hồi quyền.
  Sau đó quay lại app và bấm Gắn vị trí.

THEN:
  App không crash hoặc tự dùng vị trí cũ như mới.
  Check permission hiện tại thấy denied.
  UI xin quyền theo đúng thời điểm hoặc cho Bỏ qua.
  Ghi chú vẫn lưu được nếu không có vị trí.
~~~

**Test phải chạy ở API level có hành vi đó.** Khi Android terminate process do permission revoke, test cần khôi phục app và kiểm tra state đã lưu, không giả định Activity tiếp tục chạy trong cùng process.

### Test server authorization độc lập với UI

Một API không nên tin một client Android đã ẩn nút sửa; dùng HTTP test trực tiếp:

~~~http
GET /v1/workspaces/workspace-B/notes/note-42
Authorization: Bearer <token-of-user-A>
~~~

Nếu user-A không có quyền workspace-B, server **phải từ chối** theo authz policy, kể cả khi client giả mạo tham số để gọi API. Trả 403/404 theo contract và tránh rò rỉ thông tin tồn tại tài nguyên tùy threat model; không có một mã response duy nhất cho mọi hệ thống.

## 19. Ma trận 30 ca độc lập để nghiệm thu

| Mã | Dữ liệu/sự kiện ban đầu độc lập | Kỳ vọng |
|---|---|---|
| L01 | Mở app ghi chú lần đầu, chưa chọn ảnh | Không xin quyền đọc toàn bộ media |
| L02 | User bấm Gắn ảnh và chọn 1 ảnh | App chỉ xử lý URI ảnh được chọn |
| L03 | User mở Photo Picker rồi hủy | Không tạo attachment hay bản sao ngoài ý |
| L04 | Photo Picker trả URI không mở được | UI thông báo chọn lại, không xin full media vô cớ |
| L05 | Chọn ảnh offline, app cần upload sau | Có bản copy private được user biết, metadata Room |
| L06 | Ảnh 200 MB vượt quota nghiệp vụ | Từ chối rõ, dọn staging và không leak dữ liệu |
| L07 | App là note editor nhưng khai báo READ_MEDIA_IMAGES không dùng | Audit/giảm quyền manifest |
| L08 | User chỉ cho selected photos trên Android phù hợp | Custom gallery không giả định full access |
| L09 | User đổi partial media permission trong Settings | Refresh quyền/URI, UI không crash |
| L10 | Export JSON bằng SAF CreateDocument | Chỉ ghi URI user chọn |
| L11 | User hủy CreateDocument | Không tự ghi tệp sang Downloads |
| L12 | DocumentProvider không mở output stream | Báo lỗi, không khẳng định export thành công |
| L13 | OpenDocument persist grant bị thu hồi sau nhiều ngày | Mở lỗi an toàn, cho chọn lại |
| L14 | Share note private cho app khác | FileProvider URI chỉ cho một file, read grant tạm |
| L15 | App nhận cố đọc file khác ngoài share subtree | Provider không expose file ấy |
| L16 | Intent gửi file có token trong extra | Test phát hiện và loại dữ liệu bí mật |
| L17 | User xin gắn vị trí xấp xỉ | Chỉ coarse location nếu đủ |
| L18 | User từ chối location | Vẫn cho lưu note không có vị trí |
| L19 | User thu hồi location trong Settings | Recheck, xử lý revoke, không dùng grant cũ |
| L20 | Chụp ảnh bằng system camera intent | Không tự thêm quyền CAMERA không cần thiết |
| L21 | Tính năng không ghi âm, app xin RECORD_AUDIO lúc khởi động | Permission audit phát hiện vi phạm least privilege |
| L22 | App có thông báo trên Android 13+ | Xử lý POST_NOTIFICATIONS đúng theo tính năng/target |
| L23 | URI Contact picker chỉ có một contact | Không query toàn bộ contacts |
| L24 | Room có note của A và B, UI A truy vấn | DAO/Repository chỉ trả data của A |
| L25 | Deep link sửa note workspace B từ user A | Backend và repository chặn truy cập |
| L26 | Worker của A nhận HTTP response sau logout/login B | Không commit vào projection của B |
| L27 | App-private backup có token không được phép backup | Backup policy loại trừ và test restore |
| L28 | User xóa attachment trong Room | File copy private cũng được cleanup theo policy |
| L29 | Session bị revoke, offline cache còn note nhạy cảm | Che/dọn scope theo chính sách, không tiếp tục upload |
| L30 | Runtime permission bị auto-reset | Luồng yêu cầu lại theo ngữ cảnh, không crash |

**Mỗi trường hợp độc lập**, khởi tạo phiên ứng dụng, tài khoản, phiên bản Android và dữ liệu riêng. L02 không mặc nhiên đã cấp quyền cho L09; L26 bắt đầu với user-A có worker đang chạy và user-B vừa đăng nhập; L30 cần môi trường mô phỏng permission reset.

## 20. Bài thực hành: thiết kế quyền cho ứng dụng ghi chú offline-first

### Đề bài và dữ kiện

Một ứng dụng học tập có ba tài khoản: **A, B và C**. A sở hữu **workspace-1** với **120 ghi chú**, B không có quyền workspace-1, C có quyền **chỉ đọc** workspace-1. Ứng dụng có:

- **Tính năng 1:** Người dùng bấm “Đính một ảnh” và chọn đúng một JPEG từ thiết bị.
- **Tính năng 2:** Người dùng xuất một ghi chú thành PDF vào thư mục họ tự chọn.
- **Tính năng 3:** Người dùng bật tùy chọn “Gắn khu vực hiện tại” khi tạo note; chỉ cần vị trí gần đúng.
- **Tính năng 4:** Đồng bộ ghi chú khi có mạng bằng WorkManager.
- **Tính năng 5:** Chia sẻ một tệp PDF private cho một app email được người dùng chọn.
- **Tính năng 6:** Một deep link có thể mở màn hình chi tiết note.
- **Tính năng 7:** Người dùng đăng xuất A, đăng nhập B khi một Worker A vẫn có request đang bay.

Dữ kiện cụ thể:

| Hạng mục | Giá trị |
|---|---|
| Số note trong workspace-1 | 120 |
| Quyền A | Read, Write, Delete |
| Quyền B | Không có quyền |
| Quyền C | Chỉ Read |
| Ảnh chọn | Một file JPEG 2 MB |
| PDF export | Một file do app tạo, người dùng chọn nơi lưu |
| Vị trí | Chỉ cần approximate |
| Offline | Room có thể còn cache của A trong lúc đăng xuất |
| Sync | WorkManager gửi batch ở nền và lưu trạng thái ACK vào Room |

**Yêu cầu:** Chọn cách truy cập dữ liệu tối thiểu, quyền Manifest nào thật sự cần, cách xử lý khi user từ chối và kiểm tra ở backend, Room và Worker.

### Phần A — Lập ma trận quyền

1. Ảnh JPEG 2 MB nên được chọn bằng API nào? Có cần READ_MEDIA_IMAGES chỉ để chọn một ảnh không?
2. Nếu cần giữ ảnh offline tới khi mạng có, app nên làm gì với URI và file bytes?
3. Khi xuất PDF, dùng URI của SAF như thế nào? Có cần MANAGE_EXTERNAL_STORAGE không?
4. Khi lấy vị trí gần đúng, nên xin COARSE hay FINE? Điều gì xảy ra nếu user từ chối?
5. Khi chia sẻ PDF private, FileProvider nên expose đường dẫn nào và cấp quyền đọc hay ghi?
6. Đồng bộ WorkManager cần INTERNET; có nên ghi access token vào WorkManager Data không?
7. Deep link mở note-42 thuộc workspace-1 cần kiểm gì trước khi hiển thị?

### Phần B — Tài khoản và bảo mật

8. B gửi request GET note-42 thuộc workspace-1 lên backend bằng token của B. Server nên làm gì?
9. C cố gửi PATCH note-42 mặc dù chỉ có quyền Read. Vì sao ẩn nút Sửa trong UI chưa đủ?
10. Khi A logout và B login, Room Flow và WorkManager A cần xử lý thế nào?
11. Nếu URI được chia sẻ cho app email, app email có thể sao chép nội dung PDF trong thời gian được cấp grant không?
12. Nếu user xóa PDF private sau khi chia sẻ, app có thể đảm bảo xóa bản sao mà bên nhận đã lưu không?
13. Nếu permission location đã được cấp rồi bị thu hồi, ViewModel nên làm gì trước khi lấy vị trí lần nữa?
14. Nếu trong Merged Manifest có quyền READ_CONTACTS từ thư viện nhưng app không có tính năng danh bạ, nên xử lý ra sao?

### Phần C — Thiết kế kiểm thử

15. Viết ba ca test cho Photo Picker: chọn ảnh thành công, hủy, URI không mở được.
16. Viết hai ca test backend: B truy cập note của A và C sửa note của A.
17. Viết một ca test logout A → login B khi WorkManager response A về muộn.
18. Thử trên Android 13+ với trạng thái notification denied: các tính năng tạo/lưu note có còn hoạt động không?
19. Chỉ ra ba dữ liệu tuyệt đối không nên đưa vào analytics log.
20. Phân tích vì sao một runtime permission được user cấp không thay thế authorization trên server.

### Tự đối chiếu đáp án gợi ý

| Tính năng / tình huống | Quyết định an toàn hơn |
|---|---|
| Đính ảnh JPEG 2 MB | **Photo Picker**, chỉ URI được chọn |
| Cần ảnh offline/WorkManager | Copy vào **filesDir** private, metadata Room, staging/cleanup |
| Xuất PDF | **SAF CreateDocument**, ContentResolver output stream |
| Gắn vị trí xấp xỉ | **ACCESS_COARSE_LOCATION** theo thời điểm user chọn |
| User từ chối vị trí | Lưu note **không có tọa độ** |
| Chia sẻ PDF private | **FileProvider** một subtree/tệp, READ URI grant tạm |
| Đồng bộ | INTERNET normal permission + authz server + account-scope outbox |
| Deep link | Chỉ truyền ID, xác minh session/Room/backend trước khi đọc |
| User B không có quyền | Backend từ chối GET workspace-1; UI không hiển thị cache A |
| User C chỉ đọc | Backend từ chối PATCH/DELETE |
| A logout, B login | Ẩn ngay A; Worker A không ghi state vào B |
| Bên nhận lưu PDF | Có thể sao chép khi có grant; không hứa thu hồi bản sao |
| Permission bị thu hồi | Check lại; xử lý lỗi và fallback |
| Permission từ dependency không dùng | Audit Merged Manifest, loại trừ đúng build config |

**Phần quan trọng nhất:** Có thể hoạt động với **Photo Picker + SAF + FileProvider + Room + INTERNET** mà không cần xin quyền đọc toàn bộ media, tài liệu và vị trí khi người dùng chưa bật các tính năng tương ứng. Nếu một tính năng mới thật sự cần camera/micro/location hay media-library access, làm một review quyền riêng cho tính năng ấy.

**Không cộng dồn các ca trái ngữ cảnh:** Quyền của C chỉ đọc là giả định độc lập với việc B bị từ chối; việc A logout là tình huống WorkManager riêng, không có nghĩa server tự chuyển quyền B thành quyền A.

### Câu hỏi tự kiểm

1. Least privilege áp dụng ở những tầng nào ngoài AndroidManifest?
2. Vì sao Photo Picker thích hợp hơn READ_MEDIA_IMAGES khi chỉ chọn một ảnh?
3. Content URI có phải là file path không?
4. Khi nào takePersistableUriPermission có thể dùng và vì sao có thể thất bại?
5. Permission đã được cấp một lần có bảo đảm còn được cấp mãi không?
6. Vì sao shouldShowRequestPermissionRationale=false chưa chứng minh “đã từ chối vĩnh viễn”?
7. App-private Room có tự bảo vệ dữ liệu tài khoản B khỏi code đang chạy trong cùng app UID không?
8. Vì sao FileProvider exported=false vẫn có thể cấp quyền đọc tạm cho app khác?
9. Vì sao một file sau khi được chia sẻ không thể bị thu hồi khỏi tất cả bản sao đã lưu?
10. Vì sao cần audit Merged Manifest thay vì chỉ đọc file Manifest gốc?
11. Worker chạy khi UI đóng có phải được cấp quyền backend mãi mãi không?
12. POST_NOTIFICATIONS có phải luôn cần xin từ Android 1 trở đi không?

## 21. Những sai lầm thường gặp và cách sửa

| Sai lầm | Rủi ro / sai kỳ vọng | Cách sửa |
|---|---|---|
| Xin tất cả dangerous permissions khi mở ứng dụng | Gây mất tin tưởng, scope quá rộng | Xin tại hành động thật sự cần |
| Cần một ảnh nhưng xin READ_MEDIA_IMAGES | Truy cập rộng hơn mục đích | Dùng Photo Picker |
| Muốn xuất PDF nên xin MANAGE_EXTERNAL_STORAGE | Quyền đặc biệt quá rộng, không cần | SAF CreateDocument |
| Dùng raw URI.path như đường dẫn file | File không mở được hoặc sai provider | ContentResolver |
| Cho Photo Picker URI là quyền đọc vĩnh viễn | Không đọc được sau vòng đời/grant đổi | Copy private khi cần offline hoặc persist có điều kiện |
| Gọi takePersistableUriPermission cho mọi URI | SecurityException, sai hợp đồng | Chỉ dùng grant cho phép, xử lý revoke |
| Không cho phép từ chối vị trí | Ép người dùng cấp quyền không cần cho note | Fallback lưu không có vị trí |
| Xin FINE khi chỉ cần khu vực gần đúng | Thu dữ liệu chính xác thừa | Ưu tiên COARSE |
| Xin BACKGROUND_LOCATION chỉ vì có WorkManager | Phạm vi xâm nhập không liên quan | Bỏ quyền nếu sync không dùng location |
| Giữ Boolean permissionGranted mãi mãi | Crash hoặc truy cập sai sau revoke | Check tại thời điểm dùng, bắt lỗi |
| Nghĩ rationale=false là bị từ chối vĩnh viễn | UX sai ngay lần xin đầu | Lưu trạng thái đã hỏi tối thiểu, kiểm grant thật |
| Không xử lý user chỉ chọn vài ảnh trên Android mới | Gallery trống/lỗi do partial access | Photo Picker hoặc hỗ trợ partial access đúng API |
| Gán tên file user cung cấp trực tiếp thành path | Path traversal/collision | Dùng opaque ID, kiểm path |
| FileProvider expose toàn bộ filesDir | Tăng bề mặt file có thể chia sẻ | Chỉ một subtree được duyệt |
| Gửi file:// URI | Rủi ro policy/không cấp quyền đúng | content:// URI + grant |
| Cho FLAG_GRANT_WRITE_URI_PERMISSION khi chỉ chia sẻ xem | Người nhận có thể ghi ngoài ý định | Chỉ grant READ cần thiết |
| Provider/Activity exported=true không cần thiết | Tăng entry points bên ngoài | Đặt exported=false, bảo vệ component phải public |
| Cho Intent extras tự chọn accountId | Có thể đọc sai tài khoản | Xác minh session + resource quyền |
| Query Room lấy mọi note rồi lọc UI | Dữ liệu không cần thiết vào UI memory | Scope tại DAO/repository |
| Tin Room/sandbox tự phân quyền giữa user A/B | Cùng UID app vẫn có thể đọc cache lẫn | Phân vùng theo account và clear on logout |
| Backend dựa vào việc nút Sửa đã bị ẩn | Client giả mạo HTTP vẫn sửa được | Authorization server mỗi request |
| Token có quyền admin cho app chỉ cần đọc note | Blast radius lớn nếu token lộ | Scope/token phù hợp use case |
| Đưa token/note body vào WorkManager Data | Lộ dữ liệu và quá giới hạn Data | Credential provider + opaque IDs |
| Worker chỉ check account ở đầu job | Response về muộn có thể commit sai scope | Revalidate lúc gửi và commit |
| Cho app email đọc một file rồi hứa không thể copy | Người nhận có thể lưu bản sao | Truyền đạt giới hạn chia sẻ trung thực |
| Xóa Room metadata nhưng không xóa tệp riêng | Orphan file giữ dữ liệu không cần | Cleanup lifecycle, reconciliation |
| Không xem backup là đường rời thiết bị | Token/private files có thể được backup sai policy | Audit rules/restore |
| Chỉ audit Manifest nguồn, không audit merged manifest | Permission từ dependency bị bỏ sót | Kiểm merged manifest theo variant |
| Chỉ test khi quyền đã được cấp | Bỏ lỗi deny/revoke/partial | Test ma trận độc lập, nhiều API |
| Tin “có permission” nghĩa đã đủ bảo mật | Vẫn có IDOR, backup, token leaks | Threat model đa tầng |

### Ba câu hỏi để tự review bất kỳ permission mới

1. **Tính năng nào thật sự mất chức năng nếu bỏ permission này?**
2. **System picker hoặc dữ liệu có phạm vi hẹp hơn có đáp ứng cùng mục đích không?**
3. **Nếu user từ chối, quyền bị thu hồi hoặc tài khoản đổi, dữ liệu có còn được bảo vệ và UX có tiếp tục phù hợp không?**

Nếu chưa trả lời được ba câu trên, chưa nên thêm permission rộng chỉ để “làm chức năng chạy nhanh hơn”.

## 22. Checklist nghiệm thu

### Mục đích và quyền hệ điều hành

- [ ] Mỗi permission khai báo có ít nhất một tính năng/mục đích cụ thể.
- [ ] Không xin runtime permission khi mở app nếu chưa cần dữ liệu nhạy cảm.
- [ ] Ưu tiên Photo Picker, SAF và system intents khi chỉ cần dữ liệu user chọn.
- [ ] Không xin READ_MEDIA_IMAGES chỉ để đính một ảnh bằng Photo Picker.
- [ ] Không dùng MANAGE_EXTERNAL_STORAGE cho luồng đọc/xuất một tài liệu.
- [ ] Chỉ xin COARSE nếu độ chính xác gần đúng đã đủ; không xin BACKGROUND_LOCATION vô cớ.
- [ ] Đúng target/API cho notification, media partial access và quyền nguy hiểm khác.
- [ ] Merged Manifest từng build variant đã được audit permission từ dependency.
- [ ] RequestPermission được gọi sau hành động của user, có rationale/fallback hợp lý.
- [ ] Không cache Boolean granted như một quyền tồn tại mãi; kiểm lại khi dùng.

### URI, tệp và thời hạn dữ liệu

- [ ] Mọi content URI được mở qua ContentResolver, không suy thành File(uri.path).
- [ ] Uri grants được sử dụng đúng vòng đời, persist chỉ khi contract cho phép.
- [ ] Từ chối/hủy picker không tạo bản sao ngoài ý định.
- [ ] Tệp private dùng ID an toàn, có size/type/quota/staging/cleanup.
- [ ] FileProvider giới hạn path chia sẻ, exported=false và READ grant tạm.
- [ ] Không cấp WRITE grant nếu người nhận chỉ cần đọc.
- [ ] Chia sẻ có giải thích người nhận có thể tạo bản sao trong thời gian truy cập.
- [ ] Xóa attachment và logout xử lý cả metadata Room lẫn bytes riêng.
- [ ] Cache tái tạo được, dữ liệu gốc cần bền vững được phân biệt đúng.
- [ ] Backup/restore rules không đưa secret/key/dữ liệu ngoài policy.

### App components, Room, backend và Worker

- [ ] Activity/Service/Provider chỉ exported khi có lý do và đã bảo vệ entry point.
- [ ] Deep links/Intents không được dùng làm bằng chứng user có quyền.
- [ ] Room DAO/Repository giới hạn accountId và workspaceId cho từng query.
- [ ] App xử lý noteId trùng giữa các tài khoản theo composite key/mapping an toàn.
- [ ] Backend kiểm principal và quyền resource cho mỗi GET/PATCH/DELETE/upload.
- [ ] Token có scope thích hợp và không được log hoặc truyền trong WorkManager Data.
- [ ] WorkManager lấy auth tại thời điểm chạy, revalidate scope sau đổi session.
- [ ] HTTP response từ worker cũ không được commit vào projection account mới.
- [ ] Quyền bị revoke dẫn đến che/dọn cache và dừng access theo policy rõ ràng.
- [ ] ViewModel/StateFlow chỉ phát dữ liệu của session hợp lệ; Compose không tự làm security boundary.
- [ ] Không gửi raw PII/URI/tokens qua analytics hoặc crash logs.

### Kiểm thử và trải nghiệm

- [ ] Có test success, cancel, deny, partial grant, auto-reset và revoke trong Settings.
- [ ] Có test SAF URI mất quyền hoặc không đọc/ghi được.
- [ ] Có test FileProvider không expose file ngoài subtree đã cho phép.
- [ ] Có test Room account isolation và backend IDOR/BOLA/authorization.
- [ ] Có test logout giữa WorkManager request và response commit.
- [ ] Có test backup/restore theo targetSdk/API level và threat model.
- [ ] Có UX fallback để người dùng dùng các tính năng không liên quan khi từ chối permission.
- [ ] UI và lời giải thích quyền có localization, accessibility, tránh dark pattern.
- [ ] Các quảng bá “không cần quyền” hoặc “chỉ dùng một lần” phản ánh đúng hoạt động thật của app.

## 23. Tổng kết

**Giới hạn quyền truy cập theo nhu cầu tính năng** có nghĩa ứng dụng phải giảm phạm vi ở mọi tầng: **chọn đúng API hệ điều hành, xin permission đúng thời điểm, nhận chỉ dữ liệu user chọn, dùng URI grant có vòng đời, giới hạn FileProvider, phân vùng Room theo account, kiểm authorization tại server và bảo vệ tác vụ WorkManager chạy nền**.

Với ứng dụng ghi chú Kotlin/Jetpack Compose, luồng **“Đính một ảnh”** thường dùng **Photo Picker** thay vì quyền đọc toàn thư viện; **“Xuất PDF”** dùng **SAF CreateDocument**; **“Chia sẻ PDF private”** dùng **FileProvider + READ URI grant tạm**; **“Gắn vị trí gần đúng”** chỉ xin **ACCESS_COARSE_LOCATION** khi người dùng bật; **“Đồng bộ”** cần INTERNET và backend authorization chứ không cần quyền truy cập ảnh/vị trí tự động.

**Room** vẫn cần truy vấn theo account/workspace dù nằm trong sandbox. **WorkManager** phải kiểm tra session/permission khi chạy và khi commit response, giữ operation IDs/credentials hợp lệ mà không lộ token qua Data. **DataStore, filesDir và backup** phải được xem xét về độ nhạy cảm, vòng đời và chính sách lưu/xóa; không có cơ chế nào trong số chúng tự động thay thế toàn bộ bảo mật dữ liệu.

Một ứng dụng được xem là đáng tin khi người dùng **từ chối quyền** mà phần không liên quan vẫn hoạt động, khi permission **bị thu hồi** thì không crash hoặc đọc lén, khi **chuyển tài khoản** không hiển thị sai cache, và khi **chia sẻ dữ liệu** app không hứa vượt quá giới hạn quyền của hệ điều hành. Câu hỏi thiết kế cuối cùng luôn là: **“Tính năng này cần đúng phần dữ liệu nào, trong thời gian bao lâu, và ai phải có quyền xác thực để nhận nó?”**

### Tài liệu Android chính thức và tiêu chuẩn liên quan

- [Android Developers — Minimize your permission requests](https://developer.android.com/privacy-and-security/minimize-permission-requests)
- [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview)
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting)
- [Android Developers — App permissions best practices](https://developer.android.com/training/permissions/usage-notes)
- [Android Developers — Android Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker)
- [Android Developers — Partial photo and video access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access)
- [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files)
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific)
- [Android Developers — Access media from shared storage](https://developer.android.com/training/data-storage/shared/media)
- [Android Developers — FileProvider API reference](https://developer.android.com/reference/androidx/core/content/FileProvider)
- [Android Developers — Content provider manifest element](https://developer.android.com/guide/topics/manifest/provider-element)
- [Android Developers — Share files securely](https://developer.android.com/training/secure-file-sharing)
- [Android Developers — Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions)
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission)
- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore)
- [Android Developers — Back up user data](https://developer.android.com/identity/data/backup)
- [Android Developers — Offline-first app architecture](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Security checklist](https://developer.android.com/privacy-and-security/security-tips)
- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/)




