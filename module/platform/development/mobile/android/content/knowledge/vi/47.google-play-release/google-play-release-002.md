# Đối chiếu quyền, SDK và hành vi dữ liệu với mục Data safety

## Mục tiêu học tập

Bài thuộc chương **Phát hành Google Play** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng Kotlin và Jetpack Compose, quản lý màn hình bằng ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ offline-first qua WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play.

Mục tiêu duy nhất của bài là **đối chiếu bằng chứng kỹ thuật từ bản Android thực sự sẽ phát hành với những khai báo trong phần Data safety của Google Play**. Ứng dụng ví dụ là **Sổ tay học tập**, cho phép viết ghi chú offline, gắn ảnh tùy chọn, đăng nhập và đồng bộ; tùy cấu hình có thể dùng các SDK phân tích hiệu năng, báo cáo lỗi hoặc dịch vụ bên thứ ba.

Sau bài, bạn có thể:

1. Giải thích sự khác nhau giữa **quyền Android**, **truy cập dữ liệu trên máy**, **thu thập dữ liệu (collection)**, **chia sẻ (sharing)**, **Data safety** và **privacy policy**.
2. Không suy luận “không thu thập dữ liệu” chỉ vì không khai báo dangerous permissions; không suy luận “thu thập dữ liệu” chỉ vì một permission xuất hiện.
3. Kiểm **merged manifest của đúng release variant/AAB**, xác định permission do app hay thư viện/SDK thêm vào.
4. Lập inventory phiên bản SDK, transitive dependencies, auto-initializers, data endpoints và cài đặt tùy chọn analytics/crash/ads.
5. Theo luồng dữ liệu từ Compose/ViewModel/Room tới repository/WorkManager, HTTP request, server, storage, provider và các bên nhận tiếp theo.
6. Biết **giữ dữ liệu chỉ trong Room trên thiết bị** khác với **upload/backup/telemetry qua mạng**; một tác vụ WorkManager chưa chạy không phủ nhận khả năng thu thập khi điều kiện mạng có.
7. Ánh xạ từng luồng đã xác minh sang data type, purpose, required/optional, collected/shared, encrypted in transit và deletion controls trong biểu mẫu.
8. Xử lý ngoại lệ có điều kiện như xử lý thoáng qua (ephemeral), dữ liệu mã hóa đầu-cuối, service provider, user-initiated sharing mà **không áp dụng máy móc**.
9. Kiểm tra khả năng xóa dữ liệu/tài khoản, chính sách lưu giữ, đường dẫn yêu cầu xóa từ trong app và bên ngoài khi ứng dụng cho phép tạo tài khoản.
10. Đối chiếu Data safety với privacy policy, disclosure/consent, permission declarations và **hành vi thực tế của mọi phiên bản còn phân phối trên Play**.
11. Xây quy trình kiểm thử có chứng cứ: manifest merger, dependency report, network trace, server/SDK documentation, runtime flags, account test và audit checklist.
12. Ghi lại các trường hợp chưa xác minh thay vì tự đánh dấu “No collection” hay “Encrypted in transit” và khẳng định quá mức.
13. Giải các tình huống thực hành, lập bảng kiểm trước khi gửi bản phát hành lên Google Play.

**Nguyên tắc cốt lõi:** *Bản Data safety phải phản ánh hành vi của sản phẩm thực tế — bao gồm mã app, SDK, backend và luồng gửi dữ liệu — chứ không đơn thuần là danh sách permissions hay một mẫu khai báo được sao chép từ dự án khác.*

> **Lưu ý thời điểm và phạm vi:** chính sách, câu hỏi và giao diện Play Console có thể được cập nhật. Bài sử dụng những khái niệm trong tài liệu chính thức của Google Play và hướng dẫn kiểm chứng theo từng release. Khi nộp, đối chiếu các lựa chọn và trường bắt buộc với **Play Console đang áp dụng cho ứng dụng**, các phiên bản đang phân phối và tài liệu policy mới nhất; đây không phải xác nhận một app cụ thể đã được Google duyệt.

---

## 1. Vì sao một bản AAB chạy tốt vẫn có thể khai báo Data safety sai?

### 1.1. Tình huống của Sổ tay

~~~text
Sổ tay, app release variant:
  - Viết note trong Room khi offline.
  - Đăng nhập bằng email; đồng bộ note khi có mạng.
  - Chọn ảnh để đính kèm bằng Photo Picker.
  - WorkManager upload outbox khi reconnect.
  - Có một SDK crash-reporting khi bật tính năng.
  - Có tùy chọn chia sẻ note qua Android Sharesheet.

Play Console:
  Nhóm phát triển chọn "Không thu thập dữ liệu",
  vì "ghi chú trước tiên đều lưu ở Room".
~~~

Chọn như vậy **không được chứng minh bởi Room**: đăng nhập và đồng bộ đưa dữ liệu off-device, WorkManager có thể upload sau, SDK crash-reporting có thể gửi diagnostic logs/device IDs, và hành vi chia sẻ cần phân tích riêng. Thậm chí nếu SDK không xin permission nguy hiểm, nó có thể truyền sự kiện qua quyền Internet.

Ở chiều ngược lại, ứng dụng dùng Photo Picker để hiển thị ảnh local, **không tải ảnh đi đâu**, không tự động có nghĩa “thu thập photos” chỉ vì app đọc URI ảnh. Cần xem hành vi thật.

### 1.2. Bốn lớp bằng chứng cần khớp

~~~mermaid
flowchart TD
    A[Source/build variant + merged manifest] --> B[SDK inventory / permissions]
    B --> C[Runtime app & SDK behavior]
    C --> D[Data flow to backend, third parties]
    D --> E[Data safety form]
    E --> F[Privacy policy / disclosure / deletion]
    F --> G[Release gate & evidence]
    G --> A
~~~

- **Permission inventory:** khả năng truy cập do hệ thống cho phép.
- **Runtime SDK inventory:** code nào dùng quyền, khởi tạo tự động, gửi telemetry hoặc bắt sự kiện.
- **Data flow inventory:** dữ liệu nào rời máy, đi đến đâu, để làm gì, lưu giữ bao lâu, có chia sẻ tiếp không.
- **Khai báo:** chọn đúng loại dữ liệu/purpose/required/optional/controls; privacy policy và các disclosure khác phải nhất quán.

Bốn lớp không đồng nhất. Một quyền `INTERNET` không chỉ ra website nhận dữ liệu; một network trace thấy request HTTP cũng chưa chắc biết backend xử lý tiếp như thế nào.

### 1.3. Hai kiểu sai nghiêm trọng

**Khai thiếu:** app upload ghi chú và crash logs nhưng Data safety nói “không thu thập dữ liệu”; bản khai thiếu cả SDK dù SDK tự gửi log.

**Khai sai loại/đặc tính:** app gửi dữ liệu chẩn đoán qua kết nối không mã hóa nhưng tick “all data encrypted in transit”, hoặc tuyên bố người dùng có thể xóa toàn bộ dữ liệu trong khi backend giữ dữ liệu không có quy trình xóa.

Không khắc phục chỉ bằng câu “chúng tôi quan tâm quyền riêng tư”; phải sửa **hành vi hoặc biểu mẫu** và bằng chứng liên quan.

---

## 2. Data safety không phải bảng permissions

### 2.1. Định nghĩa cần dùng đúng

Theo hướng dẫn Google Play:

- **Collect:** truyền dữ liệu người dùng từ ứng dụng **ra khỏi thiết bị**; bao gồm dữ liệu do SDK/library gửi tới server của nhà phát triển hoặc bên thứ ba.
- **Share:** truyền dữ liệu người dùng tới bên thứ ba theo định nghĩa của Play, bao gồm một số truyền trực tiếp sang app khác trên máy và các luồng server-to-server; có **những ngoại lệ cần đủ điều kiện**.
- **Local-only processing:** app chỉ đọc/xử lý dữ liệu trên thiết bị và không gửi đi; theo phạm vi định nghĩa, không phải **collection**.
- **Permission:** quyền truy cập tài nguyên do Android cấp hoặc khai báo trong manifest; không phải bằng chứng tự động của collection/sharing.
- **Privacy policy:** phạm vi rộng hơn, mô tả thực tế truy cập, thu thập, dùng, chia sẻ, biện pháp an toàn, lưu giữ, xóa; **không thay** biểu mẫu Data safety.

**Đặc biệt:** Play vẫn yêu cầu form Data safety và privacy policy theo chính sách ngay cả khi app xác minh không thu thập dữ liệu. Mục Data safety trên listing mô tả tổng hành vi các phiên bản đang được phân phối qua Google Play, không phải chỉ bản thử mới nhất. Xem [Play Console Help — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469) và [User Data Policy](https://support.google.com/googleplay/android-developer/answer/10144311).

### 2.2. So sánh theo hành vi

| Tình huống | Có permission/khả năng? | Dữ liệu rời thiết bị? | Kết luận bước đầu |
|---|---|---|---|
| Ghi note text vào Room, không đồng bộ/backup | Room local | Không | Không khai **collection** chỉ vì Room |
| Đăng nhập: gửi email tới backend | `INTERNET` | Có | Phải xét loại personal info và mục đích |
| WorkManager upload note qua HTTPS | `INTERNET` | Có khi network thỏa | Phải xét user-generated content và loại dữ liệu thật |
| Photo Picker chỉ render ảnh trong màn hình | Grant URI ảnh | Không | Không tự khai photos collected |
| Ảnh được upload làm attachment | Grant URI + network | Có | Phải xét photos/videos hoặc loại phù hợp |
| SDK crash gửi diagnostic log/device metadata | Có thể chỉ network | Có nếu SDK bật và gửi | Phải xét app info/performance, identifiers… |
| SDK quảng cáo đọc ID và gửi ad server | Có thể không có dangerous permission | Có | Kiểm device IDs, mục đích advertising và sharing |
| Android Sharesheet xuất note tới ứng dụng khác | User action | Chuyển cho app khác | Xem điều kiện **user-initiated sharing exemption**, không mặc định “No sharing” |
| Local notification chỉ lấy note từ Room | Có thể xin post-notifications | Không nhất thiết | Quyền notification ≠ collection |
| Remote push token/FCM | Có thể liên quan notification | Có thể gửi token/định danh | Kiểm SDK/backend/ý nghĩa dữ liệu |

Mỗi kết luận cần dựa trên **build variant cụ thể** và hành vi đã kiểm; bảng là ví dụ lớp học chứ không khẳng định app thực có những SDK đó.

### 2.3. Một quyền không tự trả lời “Data safety có Yes không?”

Giả sử merged manifest có:

~~~xml
<uses-permission
    android:name="android.permission.INTERNET" />
~~~

`INTERNET` chỉ nói app có thể dùng network. Nó không chỉ rõ **ai nhận, payload là gì, vì sao gửi, khi nào gửi**. Muốn khai đúng cần kiểm repository, HTTP client, analytics/crash/ads SDK, WebView, background work, backend và logs.

Ngược lại, **không có** `READ_CONTACTS` không loại trừ việc user tự nhập số liên lạc vào note rồi app upload nó; loại dữ liệu cần khai phụ thuộc nội dung, mục đích và cách xử lý theo định nghĩa Data safety.

### 2.4. Data safety khác các biểu mẫu permissions/declarations khác

Một bản release có thể phải trả lời nhiều nhóm Play Console khác nhau:

- **App content → Data safety**: tập trung collection/sharing/handling.
- **Privacy policy**: đường dẫn chính sách và nội dung rộng hơn.
- **App access**: cung cấp thông tin cho reviewer nếu app yêu cầu đăng nhập.
- **Permissions declaration**: một số quyền nhạy cảm như location/background location, photo/video permissions hoặc quyền hạn chế khác có chính sách riêng.
- **Ads declaration**, **Target audience**, **Health/financial claims** hoặc nhóm chính sách khác tùy tính năng.

Không nhầm “đã khai Data safety” là đã được cho phép yêu cầu một restricted permission; cũng không xem đã có permission declaration là đủ Data safety.

---

## 3. Lập phạm vi kiểm chứng trước khi bắt đầu

### 3.1. Kiểm **bản thực sự phát lên Play**, không chỉ debug

Ví dụ Sổ tay có variants:

~~~text
internalDebug:          dev/QA, debug endpoints và logging.
productionRelease:      ứng viên Google Play, có SDK/build flags khác.

Data safety target:
  productionRelease và các bản production đang phát hành,
  không suy trực tiếp từ internalDebug.
~~~

Dùng **release candidate chính xác** — AAB/APK, versionCode, package name, build variant, feature modules và dependency versions. Một SDK chỉ có trong debug có thể không vào production. Ngược lại, SDK ads chỉ ở production sẽ bị bỏ sót nếu chỉ test debug.

### 3.2. Phạm vi rộng hơn một APK

Phải xét:

1. APK/AAB base và dynamic feature modules phân phối thực tế.
2. Code/Kotlin/Compose/ViewModel/Room/WorkManager trong app.
3. Third-party SDKs và transitive dependencies trong variant release.
4. WebView mà app kiểm soát nội dung/hành vi; SDKs được load/khởi tạo khi runtime.
5. Backend của nhà phát triển: API, logs, storage, processors, server-to-server transfers.
6. Cấu hình vùng lãnh thổ, server feature flags, người dùng khác nhau và **các version còn phân phối trên Play**.
7. User-initiated exports/Android intents, auto backup, telemetry và crash reporting.
8. Chính sách thực sự về xóa account, retention, data download/sharing và support.

Không thể kết luận bằng một lần chạy smoke test hoặc một file manifest duy nhất.

### 3.3. Định danh một mốc audit

~~~text
Application ID: com.example.notes
Release variant: productionRelease
VersionCode: 108 (giả định)
Source revision: <full Git SHA của release>
AAB checksum: <SHA-256 đã đo trên file>
SDK inventory timestamp: <ngày kiểm tra>
Backend configuration: production
Data safety form revision: <version/ngày xác nhận>
Privacy policy revision: <ngày/URL>
Responsible reviewers: Android / backend / privacy / release
~~~

Các giá trị placeholder trên **không** phải thực trạng project người học. Mục đích là ghi được mốc audit, để lần sau SDK update hoặc feature bật lên còn biết bản khai đã dựa vào điều kiện nào.

---

## 4. Kiểm tra merged manifest của đúng release variant

### 4.1. Không chỉ đọc `src/main/AndroidManifest.xml`

Android Gradle Plugin ghép manifest từ application, flavors, build type, libraries và SDK dependencies. Quyền và thành phần có thể được thêm từ thư viện, dù bạn không viết `<uses-permission>` trong manifest chính.

~~~mermaid
flowchart TD
    Main[app/src/main/AndroidManifest.xml] --> Merge[Manifest merger]
    Flavor[production flavor manifest] --> Merge
    Type[release build type manifest] --> Merge
    SDK[SDK/library manifests] --> Merge
    Merge --> Final[Final merged manifest in AAB/APK]
    Final --> Audit[Permission and component inventory]
    Audit --> Behavior[Check real data access + transmission]
~~~

Vì vậy audit phải dựa trên **manifest kết quả của productionRelease**, không suy từ source XML một mình.

### 4.2. Cách kiểm bằng Android Studio

1. Chọn build variant tương ứng với bản phát hành.
2. Mở `AndroidManifest.xml` của module app.
3. Xem tab **Merged Manifest** trong Android Studio; lựa chọn và vị trí tab có thể thay đổi theo IDE.
4. Lọc `uses-permission`, `uses-feature`, `provider`, `service`, `receiver` và `meta-data`.
5. Bấm vào một permission đáng nghi để xem **Manifest Sources/Merging Log**: app tự thêm hay dependency nào góp phần.
6. Ghi lại lý do chính đáng, hành vi runtime, cờ điều kiện và người sở hữu SDK.
7. Sau khi build bản release, xác minh lại manifest của **artifact cuối**, vì preview trong IDE có thể không phản ánh artifact bạn tải nhầm.

Theo Android Developers, manifest merger còn có thể bổ sung **implicit system permissions** do tương thích SDK cũ; không nên suy quyền đó luôn do mã app chủ động yêu cầu. Xem [Manage manifest files](https://developer.android.com/build/manage-manifests).

### 4.3. Lệnh kiểm bằng Gradle/SDK (để người học chạy trong project thật)

Ví dụ dự án có variant `productionRelease`:

~~~bash
./gradlew :app:processProductionReleaseMainManifest
./gradlew :app:bundleProductionRelease
~~~

Tên task/output path có thể thay theo AGP, project và flavor. Đừng hardcode một đường build intermediates rồi coi là bất biến.

Để xem manifest của APK từ build riêng khi đã có tệp và Android SDK Build Tools:

~~~bash
apkanalyzer manifest permissions app-production-release.apk
apkanalyzer manifest application-id app-production-release.apk
~~~

`apkanalyzer` có khả năng/flags phụ thuộc version Build Tools; nếu sử dụng **AAB** thay vì APK, dùng Android Studio APK Analyzer/bundletool hoặc extract/split đúng cách để kiểm manifest đóng gói. Không giả định một công cụ đọc được mọi loại bundle với cùng cú pháp.

### 4.4. Mẫu inventory quyền

| Permission/kỹ thuật | Nguồn (ví dụ) | Quyền dùng làm gì? | Chỉ riêng permission có chứng minh collection không? |
|---|---|---|---|
| `INTERNET` | App/HTTP SDK | API sync, telemetry | **Không** |
| `POST_NOTIFICATIONS` | App/SDK | Xin phép thông báo trên Android hỗ trợ | **Không** |
| `CAMERA` | Camera flow/custom SDK | Chụp ảnh; có thể tránh nếu chỉ dùng system picker | **Không** |
| `READ_MEDIA_IMAGES` / `READ_MEDIA_VIDEO` | App/library | Đọc ảnh/video trong phạm vi phiên bản Android | **Không** |
| `READ_MEDIA_VISUAL_USER_SELECTED` | Android 14+ access flow | Truy cập media được chọn theo policy | **Không** |
| `ACCESS_COARSE_LOCATION` / `ACCESS_FINE_LOCATION` | Feature/SDK | Vị trí, tìm nội dung gần người dùng | **Không** |
| `READ_CONTACTS` | Feature/library | Truy cập danh bạ | **Không** |
| `com.google.android.gms.permission.AD_ID` | SDK quảng cáo | Liên quan advertising ID trong môi trường hỗ trợ | **Không** |
| `QUERY_ALL_PACKAGES` | App/SDK | Có thể truy vấn danh sách ứng dụng | **Không**, nhưng là quyền hạn chế cần giải trình theo policy |
| `FOREGROUND_SERVICE` + subtype | Work/background feature | Điều kiện vận hành foreground service | **Không** |

**Không được làm:** nhìn thấy `READ_MEDIA_IMAGES` rồi khai ngay “collect Photos and Videos”; hoặc không thấy permission nguy hiểm rồi khai “collects nothing” trong khi analytics gửi device IDs.

### 4.5. Ví dụ quyền không cần thiết do SDK thêm

Giả sử ảnh đính kèm của Sổ tay chỉ được chọn qua **Android Photo Picker**, còn một SDK cũ thêm quyền đọc media rộng:

~~~xml
<!-- Chỉ là ví dụ cấu hình sau khi xác minh
     feature và SDK không dùng permission này. -->
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <uses-permission
        android:name="android.permission.READ_MEDIA_IMAGES"
        tools:node="remove" />

</manifest>
~~~

**Điều kiện trước khi remove:**

1. Biết permission từ manifest nào và vì sao.
2. Xác minh mọi code paths của **release variant** không cần quyền đó, kể cả SDK và phiên bản OS hỗ trợ.
3. Kiểm runtime hành vi chọn/đọc/restore ảnh sau khi remove.
4. Kiểm lại manifest merged **và artifact cuối**.
5. Nếu SDK thật sự cần quyền, không thể “fix compliance” bằng cách remove XML rồi để tính năng crash; thay SDK/thiết kế hoặc khai/đáp ứng policy đúng.

`tools:node="remove"` thay đổi manifest output; nó **không tự tắt code SDK đang gửi dữ liệu**. Tương tự giảm permission có thể giảm khả năng truy cập nhưng không thay thế Data safety audit.

### 4.6. Permission request tại runtime cũng phải kiểm

Một permission trong manifest không bảo đảm user đã cấp. Ở thiết bị thực, app có thể:

~~~text
Sổ tay mở:
  1. Không yêu cầu quyền vị trí.
  2. User nhấn "Đính kèm ảnh".
  3. Hệ thống Photo Picker trả URI ảnh đã chọn.
  4. App đọc ảnh chỉ để preview.
  5. Nếu người dùng bật sync attachments,
     WorkManager upload file khi có mạng.
~~~

Data safety cần xét **bước 5** dù user chỉ cấp URI ở bước 3. Nếu tính năng upload hoàn toàn optional, phải kiểm tiêu chí optional của Play cho **mọi người dùng/region/version** trước khi chọn optional; không suy “user có thể không nhấn nút” là tự động optional trong mọi trường hợp.

### 4.7. Quyền nhạy cảm và Data safety là hai cổng khác nhau

Các chính sách như quyền ảnh/video, location in background, SMS/call log, `QUERY_ALL_PACKAGES` hay foreground service có thể có yêu cầu riêng trong Play Console. Mục tiêu audit gồm hai câu hỏi tách biệt:

- **Có cần permission này để tính năng hợp lệ hoạt động không, và đủ điều kiện theo Play policy không?**
- **Khi được dùng, data có rời thiết bị/được share không và Data safety đã phản ánh đúng chưa?**

Trả lời đúng câu hỏi thứ hai không tự chứng minh câu hỏi thứ nhất đã đạt.

---

## 5. Inventory SDK: những gì dependency tree không nói hết

### 5.1. Ba mức inventory

**Mức A — Dependency:** xác định chính xác phiên bản thư viện trực tiếp và transitives được compile/package trong production.

**Mức B — Initialization/configuration:** SDK có tự khởi tạo bằng `ContentProvider`/AndroidX Startup/manifest metadata không? Có bật analytics, crash, diagnostics, auto-events hoặc advertisement theo cấu hình không?

**Mức C — Runtime/server:** SDK có thực sự đọc và **gửi** loại dữ liệu nào, khi nào, tới endpoint nào; backend/SDK vendor có chia sẻ tiếp với ai không? Đối chiếu version documentation và contract.

Không thể bỏ qua B/C và kết luận “SDK X chỉ có trong dependency nên chắc không gửi gì”, hoặc “SDK có dependency nhưng tôi chưa gọi function nên chắc hoàn toàn tắt”.

### 5.2. Gradle kiểm dependency theo biến thể

~~~bash
./gradlew :app:dependencies \
  --configuration productionReleaseRuntimeClasspath
~~~

Kết quả cần được lưu vào hồ sơ phát hành của **chính version được nộp**. Source-set/flavor names khác sẽ có configuration khác; Android Gradle Plugin và dependency variants có thể ảnh hưởng tên.

Cách đọc:

~~~text
:app productionReleaseRuntimeClasspath
  androidx.room:room-runtime ...
  androidx.work:work-runtime-ktx ...
  image-loader:... ...
  crash/analytics SDK ... [nếu có]
  authentication SDK ... [nếu có]
  transitive transport/network libraries ...
~~~

Các tên/phiên bản trong ví dụ là lớp chức năng minh họa, **không** chứng minh Sổ tay đang dùng analytics hoặc advertising SDK.

Có thể chạy `dependencyInsight` cho artifact đáng nghi:

~~~bash
./gradlew :app:dependencyInsight \
  --configuration productionReleaseRuntimeClasspath \
  --dependency play-services-ads-identifier
~~~

Đây là lệnh điều tra “ai kéo thư viện này vào”; tên dependency thực phải lấy từ output project. Có dependency không tự chứng minh SDK được init và truyền dữ liệu, nhưng cảnh báo cần xác minh.

### 5.3. SDK auto-initialization

Ví dụ một SDK có manifest `provider` được Android tạo trước `Application.onCreate`. Nếu bạn chỉ search trong code app:

~~~kotlin
fun onCreate() {
    // Không hề thấy call initAnalytics() tại đây.
}
~~~

…thì vẫn **chưa** chứng minh analytics không chạy. Phải kiểm merged manifest và tài liệu SDK/auto-init, cũng như network trace ở clean install/first launch/after consent.

### 5.4. “SDK thu thập gì?” phải hỏi theo cấu hình/phiên bản

Một vendor SDK có thể có modules:

~~~text
crash reporting:
  crash stacktrace, device model, OS version,
  app version, diagnostics / identifiers (tùy config)

analytics:
  event name, screen interaction, session/pseudonymous ID,
  optional custom user property

advertising:
  ad interactions, device identifiers,
  purpose quảng cáo / đo lường (tùy tích hợp)

authentication:
  account identifier/email/credential flow,
  có thể qua first-party hoặc identity provider
~~~

**Không điền loại dữ liệu dựa trên tên SDK đơn độc.** Cần tài liệu Data safety của đúng phiên bản, SDK Index/provider disclosure, actual instrumentation và cấu hình đã dùng; kiểm xem code của app có thêm custom fields/note content/token vào crash logs hay events không.

### 5.5. Mẫu bảng audit SDK

| Trường | Ví dụ ghi nhận |
|---|---|
| SDK/artifact/version | `vendor-analytics 3.x` (giả định) |
| Owner trong nhóm | Android + privacy reviewer |
| Có trong productionRelease? | Y/N, chứng cứ dependency |
| Auto-init từ manifest? | Y/N, source merged manifest |
| Data accessed | app events, device IDs… (cần xác minh) |
| Network endpoints | endpoint thực thu từ docs/trace |
| User data transmitted | loại/payload đã xác minh |
| Required/optional | init/consent behavior thực |
| Processing role | first-party processor/service provider/third party? |
| Sharing exemptions | Có/không, lý do và bằng chứng |
| SDK retention/deletion | vendor contract và cách gửi yêu cầu |
| Docs checked | URL, SDK version, ngày kiểm |
| Decision | Kept / configured off / replaced / unresolved |

**Unresolved** là kết quả hợp lệ trong quá trình audit nhưng là **blocker trước khi nộp** đối với thông tin bắt buộc. Đừng tự điền No để cho form nhanh hoàn thành.

### 5.6. Google Play SDK Index và SDK declaration

Khi áp dụng, sử dụng thông tin chính thức từ **Google Play SDK Index/SDK Console** và tài liệu nhà cung cấp SDK để hiểu policy warnings và cách thư viện xử lý dữ liệu. Đây là dữ liệu hỗ trợ, **không thay trách nhiệm của nhà phát triển**: SDK có thể xử lý khác theo init flags, app custom events và phiên bản sử dụng. Xem [Google Play SDK Index](https://play.google.com/sdks) và [Play Data safety guidance](https://support.google.com/googleplay/android-developer/answer/10787469).

---

## 6. Tạo data-flow inventory trước khi chạm biểu mẫu

### 6.1. Một bảng dữ liệu phải trả lời bảy câu hỏi

Đối với **mỗi** luồng có thể truy cập thông tin người dùng:

1. **Dữ liệu gì?** Email, note text, ảnh, crash log, device identifier…
2. **Nguồn nào?** Input UI, Room, file local, OS/device, SDK/auto-event, backend…
3. **Khi nào xảy ra?** First launch, login, bật sync, Wi-Fi trở lại, crash, consent…
4. **Đi đâu?** Chỉ RAM/Room trên thiết bị, first-party API, SDK vendor, backend processor, app khác…
5. **Để làm gì?** App functionality, analytics, security, advertising, personalization, account management…
6. **Ai giữ/nhận tiếp?** First-party backend, service provider, independent third party; retention và deletion.
7. **Bằng chứng nào?** Code path, captured request, server log schema, SDK documentation, backend architecture, test kết quả.

Ghi rõ luồng **có thể xảy ra**, không chỉ luồng đã quan sát ở một lần chạy.

### 6.2. Sơ đồ Sổ tay offline-first

~~~mermaid
flowchart TD
    User[User enters note/email/photo] --> UI[Compose + ViewModel]
    UI --> Room[Room notes/outbox on device]
    UI --> Auth[Authentication flow]
    Auth --> First[First-party API / identity service]
    Room --> Worker[WorkManager when network returns]
    Worker --> API[HTTPS sync API]
    API --> Store[Server storage / logs]
    Store --> Processor[Contracted processor if any]
    UI --> Picker[Photo Picker local URI]
    Picker --> Room
    Picker --> Upload[Attachment upload if enabled]
    Upload --> API
    App[App runtime] --> Crash[Crash / analytics SDK if present]
    Crash --> Vendor[Vendor endpoint]
    UI --> Share[System Sharesheet if user requests]
    Share --> Other[Another app]
~~~

Các hộp “nếu có” chỉ là nhánh có thể xảy ra. **Không** coi sơ đồ này là bằng chứng app đang dùng SDK hoặc backend nào; khi audit cần thay chúng bằng dữ liệu thực của release và khai chính xác.

### 6.3. Ma trận minh họa để người học điền

| Flow ID | Hành vi giả định | Lưu/có dữ liệu trên máy | Đi off-device? | Đích/khả năng chia sẻ | Nhận xét |
|---|---|---|---|---|---|
| DF-01 | Tạo note khi tắt sync và không backup | Room | Không theo nhánh giả định | Không | Local-only không đồng nghĩa collection |
| DF-02 | Tài khoản gửi email login | UI/temporary auth state | Có | Auth API/identity provider | Kiểm role identity provider |
| DF-03 | Sync note text | Room/outbox | Có | Server API và data store | Xét user-generated content |
| DF-04 | Upload ảnh tự chọn | Local URI/file | Có | API/storage provider | Xét photos/videos hoặc loại phù hợp |
| DF-05 | Crash SDK active | Stack/app info | Có nếu SDK upload | SDK vendor | Xét crash logs/diagnostics/IDs thực |
| DF-06 | Analytics active | Events/session IDs | Có nếu SDK upload | SDK endpoint | Xét app activity/device IDs thực |
| DF-07 | Local notification | Text/metadata local | Không bắt buộc | Không | Permission notification chưa đủ để kết luận |
| DF-08 | User chia sẻ note qua Sharesheet | Note content | Chuyển sang app khác | App nhận do user chọn | Kiểm user-initiated exception |
| DF-09 | Server gửi logs sang support provider | Đã ở server | Server-to-server | Bên nhận ngoài app | Xét sharing và service-provider exemption |
| DF-10 | Backup notes lên cloud | Local DB/files | Có nếu backup thực xảy ra | Dịch vụ backup | Xem chính sách backup và quyền truy cập/dữ liệu thực |
| DF-11 | Push token | App/service state | Có thể có | Push infrastructure/backend | Kiểm device IDs và purpose nếu cần |

Đây là **mười một tình huống giả định**, không phải một bản Data safety đã được điền cho ứng dụng thực. Một bản release có thể không có DF-05/DF-06/DF-10; ngược lại có thể có thêm flows chưa nằm trong bảng.

### 6.4. Room không tự động đồng nghĩa dữ liệu không rời thiết bị

~~~kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val noteId: String,
    val accountId: String,
    val title: String,
    val body: String,
    val pendingSync: Boolean
)
~~~

`@Entity` chỉ cho biết dữ liệu tồn tại trong SQLite do Room quản lý. Khi UI tạo note:

~~~kotlin
suspend fun saveDraft(note: NoteEntity) {
    noteDao.upsert(note)
    // Lưu locally; chưa có bằng chứng đã gửi mạng.
}
~~~

Khi WorkManager chạy:

~~~kotlin
class SyncNotesWorker(
    appContext: Context,
    workerParams: WorkerParameters,
    private val repository: NotesRepository
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result =
        try {
            repository.uploadPendingNotes()
            Result.success()
        } catch (e: IOException) {
            Result.retry()
        }
}
~~~

Mẫu Worker ở đây giả định dùng **WorkerFactory/DI** phù hợp để inject repository, không có một public constructor chuẩn tự được WorkManager tạo với đối số thứ ba nếu chưa cấu hình. Cần phân tích `repository.uploadPendingNotes()` để biết **payload, server, account, encryption, log và retention**.

Kể cả WorkManager chưa chạy trong một phiên test vì offline, bản phát hành vẫn có thể **thu thập dữ liệu khi online**. Tính năng đồng bộ, nếu hoạt động, phải được khai theo khả năng thực của app, không theo trạng thái mạng của test hiện tại.

### 6.5. Upload không giống chia sẻ cho third party

~~~text
Phone → first-party API
  → first-party database:
     thường là "collection" nếu truyền user data ra thiết bị.

First-party API → vendor support/analytics:
     có thể là "sharing" nếu vendor là third party
     theo định nghĩa Play.

First-party API → contracted service provider
  xử lý theo chỉ dẫn của developer:
     có thể thuộc ngoại lệ service provider,
     nhưng cần xác minh hợp đồng/vai trò/giới hạn sử dụng.
~~~

Không kết luận “sử dụng cloud vendor thì mọi dữ liệu đều là sharing” hoặc “vendor có DPA thì chắc chắn không share”. Vai trò first-party/service provider/third party và thực tế xử lý quyết định ngoại lệ.

### 6.6. Ảnh chọn qua Photo Picker

~~~text
A. User chọn ảnh:
   Photo Picker cung cấp URI + quyền truy cập có giới hạn.

B. App chỉ render thumbnail local:
   Ảnh không rời thiết bị trong nhánh này.

C. User bật cloud attachment sync:
   App gửi bytes/metadata tới server.

D. Server tạo thumbnails, lưu originals:
   Có lưu giữ/processing off-device.

E. App chia sẻ ảnh trực tiếp sang ứng dụng khác:
   Xem user-initiated sharing và vai trò app đích.
~~~

**Không suy:** một URI luôn persist qua reboot/WorkManager; xem contract Photo Picker/SAF và app-private import nếu cần. **Không suy:** vì user chủ động chọn ảnh nên mọi lần upload đều được miễn khai collection. User action có thể ảnh hưởng câu hỏi sharing exemption; **collection** phải xét theo quy định của form.

### 6.7. SDK crash và khả năng log ghi chú nhạy cảm

Một stack trace có thể chứa:

- Tên class, exception, OS/device model, app build.
- Identifiers/installation IDs tùy SDK.
- URL hay custom events do app đính kèm.
- **Nội dung ghi chú** nếu app vô tình dùng `Log.d("Note", note.body)` hoặc add custom keys trong crash reporting.

SDK documentation nói “chỉ gửi crash logs” không đảm bảo app không tự thêm PII vào log. Audit phải bao gồm code custom logging và log redaction. Tránh đưa note body, token, authorization header, tài khoản thật vào logs hoặc telemetry.

---

## 7. Ánh xạ dữ liệu thực sang loại trong Data safety

### 7.1. Danh mục là taxonomy của Play, không phải tên Kotlin field

Một `NoteEntity.body` có thể là **user-generated content** trong nhóm **App activity** khi nội dung ghi chú được truyền ra ngoài; một file ảnh đính kèm có thể thuộc **Photos and videos**. Email đăng nhập thường thuộc **Personal info → Email address**. Nhưng việc phân loại cuối cùng phải căn cứ đúng định nghĩa của Play, các payload và use case.

Không coi `String` là “personal info” chỉ vì kiểu dữ liệu Kotlin. Một `String` có thể chứa email, note content, session ID hoặc log; taxonomy mô tả **nội dung/ý nghĩa**, không phải kiểu ngôn ngữ.

### 7.2. Những nhóm cần rà soát cho Sổ tay

| Nhóm Data safety | Ví dụ payload | Tình huống cần kiểm |
|---|---|---|
| **Location** | Precise/approximate location | Location SDK, geotag, IP-derived signals nếu được dùng như vị trí |
| **Personal info** | Name, email, user ID, phone, address | Login/profile/account backend |
| **Financial info** | Purchase history/payment info | Billing, receipts, paid plans; xác minh phạm vi dữ liệu app tự nhận |
| **Health and fitness** | Health/fitness info | Nội dung feature thực, không suy từ ghi chú text chung |
| **Messages** | Emails, SMS/MMS, other messages | Tính năng gửi/đọc messages thực tế |
| **Photos and videos** | Uploaded photos/videos | Attachment sync/cloud backup |
| **Audio files** | Voice recordings/music/audio | Voice note nếu có |
| **Files and docs** | Tệp PDF/doc user upload | File attachments |
| **Calendar** | Calendar events | Kết nối calendar nếu có |
| **Contacts** | Contacts saved/shared | Address book integration nếu có |
| **App activity** | App interactions, user-generated content, in-app search history, other actions | Notes synced, analytics events/search |
| **Web browsing** | Web browsing history | WebView/browsing feature nếu có |
| **App info and performance** | Crash logs, diagnostics, performance metrics | Crash/performance SDK |
| **Device or other IDs** | Installation/device/ad identifiers | Analytics, ads, push/other SDKs tùy dữ liệu |

Tên lựa chọn/chia nhỏ nhóm trong Play Console có thể thay đổi; **không** chọn mọi nhóm theo kiểu "có thể xảy ra". Chỉ chọn các data types thực sự collected/shared theo bằng chứng.

### 7.3. Phân loại theo mục đích sử dụng

Các nhóm purpose thường gặp trong Data safety gồm:

- **App functionality:** đăng nhập, sync note, lưu attachment phục vụ core features.
- **Analytics:** đo sử dụng, crash/performance analysis tùy mục đích thực.
- **Developer communications:** gửi thông báo/email từ nhà phát triển theo use case.
- **Advertising or marketing:** đo/hiển thị quảng cáo, chiến dịch tiếp thị.
- **Fraud prevention, security, and compliance:** xác thực/bảo vệ hệ thống.
- **Personalization:** gợi ý nội dung hoặc tùy biến theo dữ liệu.
- **Account management:** quản lý tài khoản, đăng nhập/đăng xuất/xóa.

Một data type có thể có **nhiều mục đích**, cần phản ánh toàn bộ mục đích thực. `Email address` dùng cho login khác email được gửi thêm tới marketing provider. Đừng chọn một nhãn “App functionality” để che mục đích analytics/advertising nếu chúng cũng có.

### 7.4. Required hay optional?

Ví dụ:

~~~text
Email:
  Nếu mọi người dùng bắt buộc phải đăng nhập
  và gửi email để sử dụng Sổ tay,
  thường là required cho flow đó.

Attachment photo:
  Nếu người dùng tự quyết định có upload
  và tất cả người dùng/regions/versions
  có khả năng không cung cấp ảnh mà vẫn dùng app,
  có thể là optional theo tiêu chí Play.

Auto-crash reporting:
  Nếu SDK luôn bật và không có opt-out phù hợp,
  không gọi optional chỉ vì "đây là SDK phụ".
~~~

Play yêu cầu kiểm điều kiện optional cho **toàn bộ người dùng** và các bản phân phối, không chỉ một quốc gia hoặc một build feature-flagged. Nếu version cũ vẫn gửi dữ liệu bắt buộc, nhãn app-level không thể chỉ phản ánh version mới đã thêm opt-out.

### 7.5. Một dữ liệu dùng hai mục đích

~~~text
Data type: Device or other IDs
Flow 1: dùng nhận diện cài đặt khi gửi diagnostics
Flow 2: dùng theo dõi phân tích sự kiện

Nếu cả hai hoạt động:
  không chỉ khai "Analytics" hoặc "Diagnostics"
  theo suy đoán; kiểm purpose của từng flow và
  chọn các purpose tương ứng trong UI Play Console.
~~~

Không gộp mọi dữ liệu của một SDK thành “Others” khi taxonomy có nhóm cụ thể. Ngược lại, không phân loại quá cụ thể mà payload không hề chứa.

### 7.6. Form tổng hợp hành vi nhiều phiên bản

Giả sử:

~~~text
Version 100 đang ở production:
  Analytics SDK active, gửi app interactions.

Version 101 vừa đưa vào staged rollout:
  Analytics được bỏ hoàn toàn.

Chừng nào version 100 còn phân phối trên Play,
  Data safety có thể vẫn phải phản ánh tổng
  hành vi của các phiên bản đang phân phối.
~~~

Theo hướng dẫn chính thức, Data safety mô tả **tổng collection/sharing của các phiên bản app hiện còn phân phối trên Google Play**; thay code của bản mới không tự động cho phép cập nhật form thành “No analytics” khi bản cũ vẫn còn trong phạm vi đó.

---

## 8. Ngoại lệ của collection và sharing: phải chứng minh điều kiện

### 8.1. Không phải “cứ gửi đi là sharing”

Theo Google Play, **collection** và **sharing** là hai câu hỏi khác nhau. Một ứng dụng gửi note tới chính server của nhà phát triển có thể là collection, nhưng không nhất thiết là sharing với **third party** theo định nghĩa. Nếu backend sau đó gửi dữ liệu cho bên thứ ba độc lập, phải xét sharing và các ngoại lệ cụ thể.

~~~mermaid
flowchart LR
    Device[App Sổ tay] -->|Note upload| First[First-party server]
    First -->|Xử lý theo hợp đồng| Processor[Service provider]
    First -->|Event/targeting| External[Independent third party]
    Device -->|User selects Share| Other[Other app]
~~~

Không thể đánh dấu “No sharing” chỉ vì dữ liệu đi qua server của mình trước. Ngược lại không được đánh dấu “Yes sharing” cho mọi nhà cung cấp cloud mà không hiểu vai trò service provider và hướng dẫn ngoại lệ.

### 8.2. Service provider exemption

Một bên nhận có thể được xem là **service provider** khi xử lý dữ liệu **thay mặt nhà phát triển và theo chỉ dẫn của nhà phát triển**, theo tiêu chí Play. Ví dụ một hạ tầng lưu trữ đối tác chỉ lưu notes cho nhà phát triển và không tự dùng nội dung cho mục đích riêng.

Checklist điều kiện:

- Có xác định rõ first party (nhà phát triển/đơn vị công bố app).
- Vendor thực sự xử lý **on behalf of** và theo **developer instructions**.
- Dữ liệu và mục đích được giới hạn, hợp đồng/dịch vụ mô tả rõ.
- Vendor không tự sử dụng dữ liệu như third party độc lập cho marketing/profiling nếu muốn áp ngoại lệ.
- Có chứng cứ về onward transfers/subprocessors, retention và deletion.
- Privacy policy vẫn phải phản ánh những gì cần phản ánh; **exemption khỏi nhãn sharing không có nghĩa được bỏ qua mọi disclosure hoặc collection**.

Không suy “SDK vendor nổi tiếng”, “server dùng đám mây”, “có hợp đồng” là đủ điều kiện exemption.

### 8.3. User-initiated sharing exemption

Sổ tay có nút:

~~~text
Chọn note-17
  → "Chia sẻ"
  → Android Sharesheet
  → Người dùng chọn ứng dụng nhận
  → App truyền text/document/URI với grant phù hợp
~~~

Theo tài liệu Data safety, truyền dữ liệu cho bên thứ ba theo **hành động cụ thể do người dùng khởi xướng**, khi người dùng hợp lý hiểu rằng dữ liệu sẽ được chia sẻ, có thể thuộc ngoại lệ phải khai "sharing" theo điều kiện chính sách. Cần phân biệt:

- **Hợp lý để xem là user-initiated:** người dùng bấm Share và tự chọn app nhận tài liệu.
- **Không tương đương:** app tự động gửi note body tới analytics vendor khi người dùng bấm Save; người dùng không kỳ vọng đó là chia sẻ dữ liệu của note.
- **Không đương nhiên miễn mọi khai báo:** nếu cùng dữ liệu còn được upload lên backend để sync/analysis, các luồng ấy cần xét collection/sharing riêng.

Trong số tình huống, có đường truyền từ app sang app khác trên cùng thiết bị được xem là sharing theo phạm vi form, **dù không có request Internet**; xem ngoại lệ cụ thể trước khi đánh dấu.

### 8.4. Xử lý thoáng qua (ephemeral processing)

Google Play mô tả ephemeral processing là xử lý dữ liệu chỉ ở bộ nhớ, trong thời gian **không lâu hơn cần thiết để phục vụ yêu cầu thời gian thực**, và không dùng để xây quảng cáo/hồ sơ người dùng. Dữ liệu gửi off-device theo kiểu này có hướng dẫn khai trong form và có thể được xử lý khác với mục được hiển thị công khai nếu đáp ứng tiêu chí. Cần đọc **câu hỏi thực tế ở Play Console** và hướng dẫn chính thức tại thời điểm nộp; không tự loại bỏ việc đánh giá chỉ vì request xong là xóa.

Ví dụ:

~~~text
Ứng dụng gửi thời tiết/vị trí đến server để
trả câu trả lời tức thời và không giữ/log/profile
thông tin sau khi phục vụ yêu cầu.

Có thể xem xét ephemeral processing theo tiêu chí;
nhưng phải xác minh server/edge/CDN/logs và SDK.

Nếu server ghi location vào analytics, log lâu dài
hoặc tạo hồ sơ:
  không gọi việc xử lý ấy là ephemeral.
~~~

Với note sync Sổ tay, backend **lưu nội dung để đồng bộ** là giữ dữ liệu có chủ đích, **không phải** ephemeral chỉ vì HTTP request kéo dài dưới một giây.

### 8.5. End-to-end encryption exemption không phải HTTPS

Theo hướng dẫn Data safety, nếu dữ liệu được mã hóa **đầu-cuối** mà **chỉ người gửi và người nhận** có thể đọc, và nhà phát triển/các trung gian không đọc được, một số dữ liệu có thể thuộc ngoại lệ collection tương ứng.

**Sai:**

~~~text
App -- HTTPS --> Developer API
Developer API giải mã, đọc và lưu note content.

Tuyên bố "không collect vì dùng HTTPS":
  SAI. Đây là transport encryption, không phải E2EE
  theo điều kiện nêu trên.
~~~

**Cần xác minh trước khi xét ngoại lệ:**

- Ai sở hữu các khóa giải mã?
- Developer/server có thể đọc plaintext không?
- Cloud backups hoặc key escrow có làm mất điều kiện "chỉ sender/recipient"?
- Metadata/identifiers còn được gửi và xử lý không?
- SDK có gửi dữ liệu phụ không được E2EE bảo vệ không?

Ngay cả khi note body E2EE, email login/device identifiers có thể là những flows khác cần khai. Không dùng một nhãn E2EE để miễn toàn ứng dụng.

### 8.6. Anonymous khác pseudonymous

~~~text
Random installation ID gắn với một thiết bị,
được server giữ để liên kết hành vi qua thời gian:
  có thể là pseudonymous user/device data.

Thống kê tổng hợp thực sự không thể liên kết
ngược với cá nhân:
  có thể là anonymous theo tiêu chí phù hợp.
~~~

Chỉ hash email bằng SHA-256 **không tự biến nó thành anonymous** nếu có thể đối chiếu hoặc liên kết ngược. Dữ liệu pseudonymous có khả năng tái liên kết vẫn thuộc phạm vi cần xét disclosure.

### 8.7. Bảng quyết định ngoại lệ

| Luồng | Điểm khởi đầu | Có thể áp ngoại lệ? | Cần thêm chứng cứ |
|---|---|---|---|
| Note upload lên first-party để sync | App → first-party | Không dùng ngoại lệ ephemeral khi lưu lâu | Data stored/retention |
| First-party gửi dữ liệu qua cloud storage vendor | Server → processor | Service provider **nếu đủ điều kiện** | Contract + behavior |
| Crash SDK dùng logs cho quảng cáo riêng | App → SDK vendor | Không tự coi là service provider | SDK purpose/terms |
| Android Sharesheet do user chọn | App → app khác | User-initiated **nếu đáp ứng tiêu chí** | UI intent, expectation |
| Gửi vị trí để xử lý tức thời, không giữ | App → service | Ephemeral **nếu đủ tiêu chí** | Server logs/retention |
| Note sync qua HTTPS, server đọc plaintext | App → own server | Không phải E2EE exemption | API behavior |
| App chỉ chỉnh ảnh local | Chỉ on-device | Không collection theo định nghĩa | Không có hidden upload |
| ID được hash nhưng vẫn theo dõi thiết bị | App → analytics | Không tự coi anonymous | Linkability/documentation |

**Kết luận:** ngoại lệ là **phân tích có chứng cứ**, không phải công tắc giảm số dòng khai báo.

---

## 9. Mã hóa khi truyền: kiểm *toàn bộ* outbound flows

### 9.1. Câu hỏi của Play là cấp ứng dụng, gồm SDK

Google Play có câu hỏi về việc **toàn bộ dữ liệu người dùng mà app thu thập/truyền off-device có được mã hóa khi truyền hay không**. Không đủ để nói “API chính dùng HTTPS” nếu SDK, analytics endpoint, WebView được kiểm soát hoặc upload diagnostics có luồng không mã hóa.

~~~text
Flow A: note sync API dùng HTTPS.
Flow B: auth API dùng HTTPS.
Flow C: analytics SDK dùng HTTPS.
Flow D: custom image upload gửi HTTP plaintext.

Không được trả "All data encrypted in transit"
chỉ dựa trên A, B, C nếu D chứa user data.
~~~

Không đồng nhất **encrypted in transit** với **encrypted at rest**, và không nhầm transport TLS với end-to-end encryption của mục 8.

### 9.2. Kiểm Network Security Config và code

Trong release nên audit:

- `android:usesCleartextTraffic` và Network Security Config.
- HTTP client/Retrofit/OkHttp base URLs, redirects, WebView loads.
- Content upload endpoints, GraphQL, websocket, analytics/crash SDK traffic.
- Remote config, feature flags, background/WorkManager reconnect.
- TLS verification; không để custom trust-all certificate verifier/hardcode disable host verification.
- Mạng qua các vùng địa lý, rollout và cờ feature khác nhau.
- Kết quả network trace với dữ liệu giả và tài liệu SDK.

Một cấu hình phòng vệ ví dụ:

~~~xml
<application
    android:usesCleartextTraffic="false"
    android:networkSecurityConfig="@xml/network_security_config"
    ... >
</application>
~~~

Dấu `...` trong XML minh họa **không phải đoạn manifest hoàn chỉnh để copy trực tiếp**. Khi cấu hình file Network Security Config thật, đánh giá ngoại lệ cho debug localhost và domain đặc biệt; không dùng một rule cho production rồi vô tình phá login/web content. **Cấu hình “cấm cleartext” không tự chứng minh mọi đường truyền bên SDK đã được mã hóa đúng**, vì implementation có thể dùng protocol khác hoặc có traffic chưa bị trace.

### 9.3. Kiểm bằng dữ liệu giả, không bằng token người dùng thật

Mô hình đo:

~~~text
1. Cài production-like release build.
2. Clear app data với test account.
3. Ghi các endpoint, scheme HTTPS/HTTP,
   loại payload ở mức schema (không log giá trị PII).
4. First launch, login, sync, add photo, logout.
5. Chạy background WorkManager sau reconnect.
6. Kích hoạt lỗi giả/telemetry nếu SDK cho phép.
7. So request trace với SDK/server docs.
8. Với traffic không quan sát được do pinning
   hoặc encryption, yêu cầu vendor/backend evidence;
   không suy "không thấy" nghĩa là "không gửi".
~~~

Tránh đưa raw packet capture chứa credentials/note text lên issue công khai. Không gợi ý vô hiệu hóa certificate pinning trong production để dễ đo. Dùng debug test environment có control phù hợp, kết hợp SDK docs, server logs schema và source review.

### 9.4. Mất mạng không loại bỏ collection

WorkManager có thể chờ network constraints:

~~~kotlin
val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(
                NetworkType.CONNECTED
            )
            .build()
    )
    .build()
~~~

Ở chế độ offline, chưa có request network. Nhưng nếu `SyncNotesWorker` được chạy khi mạng trở lại, note content rời máy. Audit phải kiểm **deferred transfer**, không chỉ traffic tại lúc save.

### 9.5. Encryption, user-data protection và deletion là các câu hỏi riêng

- TLS encrypts **in transit**.
- Room/SQLCipher/Android Keystore hoặc file encryption xử lý **at rest on device**, nếu có.
- Backend encryption-at-rest phụ thuộc hạ tầng.
- E2EE đòi model khóa/khả năng đọc mạnh hơn TLS.
- Deletion cần các luồng thực thi, không dựa vào việc “dữ liệu được mã hóa”.

Đừng coi một điểm mạnh (HTTPS) là bằng chứng hoàn thành những điểm khác.

---

## 10. Xóa dữ liệu và tài khoản: cần kiểm toàn bộ đường đi

### 10.1. Hai câu hỏi khác nhau

**Data deletion controls** hỏi người dùng/nhà phát triển có thể yêu cầu xóa dữ liệu đã thu thập không, theo cách thực tế của app và form.

**Account deletion requirement** của Google Play: với ứng dụng cho phép tạo **app account từ trong app** theo phạm vi chính sách, phải có đường **yêu cầu xóa tài khoản và dữ liệu liên quan** trong app, và một **web resource ngoài app** để gửi yêu cầu; chỉ deactivate/freeze không được tính là xóa. Có những ngoại lệ phạm vi/khả năng lưu giữ hợp lệ được chính sách mô tả; phải đối chiếu ứng dụng cụ thể. Xem [Google Play account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111).

### 10.2. Một luồng xóa hợp lệ cho Sổ tay có đăng ký tài khoản

~~~mermaid
flowchart TD
    UI[Settings: Delete account] --> Auth[Verify identity and explain consequences]
    Web[Public web deletion request] --> Auth
    Auth --> Server[Authenticated deletion request]
    Server --> Jobs[Remove account + cloud notes + attachments]
    Jobs --> Processors[Request service-provider deletion if applicable]
    Jobs --> Audit[Record allowed minimal compliance audit]
    Server --> Client[Invalidate session, wipe account-scoped local data]
    Client --> Work[Cancel account-scoped pending WorkManager jobs]
    Work --> Cache[Clear/partition account thumbnail and token caches]
    Audit --> Confirm[Inform user of deletion status/retention exceptions]
~~~

Đây là **một thiết kế khả thi**, không phải khẳng định xử lý xóa đã được implement. Đường web phải dùng được khi người dùng đã gỡ app, và không bắt người dùng cài lại app mới gửi yêu cầu.

### 10.3. Xóa local Room không xóa cloud data

Sai:

~~~kotlin
suspend fun fakeDeleteAccount() {
    noteDao.deleteAllNotes()
    authRepository.logout()
    // Backend notes/attachments/SDK logs vẫn còn!
}
~~~

Đây chỉ là **xóa dữ liệu local và logout**, không chứng minh tài khoản và dữ liệu off-device đã được xóa. Nếu app có cloud sync cần kiểm:

- First-party account/profile.
- Cloud notes, revisions/outbox state, attachments/object storage.
- Search indexes và derived data, nếu có.
- Processor/service provider retention/deletion requests.
- Logs/analytics/diagnostics, theo chính sách và điều kiện giữ hợp pháp.
- Backup/retention windows và trạng thái xử lý yêu cầu.
- Token/session invalidation, WorkManager pending requests và caches.

### 10.4. WorkManager không được làm sống lại dữ liệu đã xóa

Tình huống nguy hiểm:

~~~text
T0: Account A có note-17 pending upload trong Room.
T1: User A yêu cầu xóa account.
T2: App xóa backend account và ghi chú trên server.
T3: WorkManager job cũ còn pending.
T4: Khi network trở lại, worker upload note-17,
    làm dữ liệu xuất hiện lại nếu backend nhận sai.
~~~

Một thiết kế an toàn cần:

1. Worker input có account scope/operation IDs thay vì giữ plaintext.
2. Khi xóa account: dừng/cancel work thuộc account (unique work names/tags phù hợp).
3. Dọn outbox local đúng account, revoke credentials/tokens.
4. Backend từ chối requests từ tài khoản đã xóa/credentials không còn hiệu lực.
5. Các job đang chạy đồng thời được xử lý race condition/idempotency.
6. UI báo tiến trình xóa đúng thực trạng, không tuyên bố success khi backend chưa hoàn tất.

Chỉ `WorkManager.cancelAllWork()` có thể xóa cả việc của tài khoản B hoặc các tác vụ không liên quan; nên định danh/tag work theo owner và áp dụng chính sách xóa có kiểm soát.

### 10.5. Chính sách lưu giữ có ngoại lệ hợp lệ nhưng phải minh bạch

Google Play cho phép một số loại dữ liệu được giữ vì lý do hợp lệ như security, fraud prevention hoặc yêu cầu pháp lý, **nếu được giải thích rõ** trong retention policy. Không viết “mọi dữ liệu bị xóa tức thì” nếu backend giữ audit logs hoặc backup trong khoảng thời gian nhất định; cũng không viện “bảo mật” để giữ vô thời hạn mọi dữ liệu không cần thiết.

Với service providers, phải có quy trình yêu cầu bên xử lý xóa theo chính sách. Cần phân biệt **đã nhận yêu cầu**, **đã xử lý ở hệ thống chính**, **các bản sao/backup/processor còn trong thời hạn xử lý**, và **xác nhận hoàn tất**.

### 10.6. Web deletion path phải thật sự dùng được

~~~text
Play Console account deletion URL:
  public HTTPS page, hiển thị tên app/developer,
  có cách gửi yêu cầu rõ, không bị geoblock,
  không chỉ trỏ đến marketing homepage.
~~~

Trên trang web có thể dùng form, support flow hoặc đường dẫn xóa trực tiếp phù hợp chính sách; phải cho người dùng đã uninstall app vẫn yêu cầu được. Không điền URL giả chỉ để qua form. Nếu app không cho tạo tài khoản thì yêu cầu account deletion có thể áp dụng khác; nhưng vẫn phải trả lời các câu hỏi xóa dữ liệu tương ứng của Play Console.

### 10.7. Privacy policy phải nhất quán

Một privacy policy tốt phải nêu:

- App/developer rõ danh tính và kênh liên hệ privacy.
- Các loại user/device data được **truy cập, thu thập, sử dụng, chia sẻ**, kể cả SDK.
- Dùng dữ liệu cho mục đích nào và những bên nhận liên quan.
- Biện pháp an toàn, quy trình consent/disclosure theo quy định.
- Retention và deletion practices, bao gồm các ngoại lệ hợp lệ.
- Cách người dùng yêu cầu xóa dữ liệu/tài khoản khi áp dụng.
- URL công khai, hoạt động, không bị geo-restrict, không phải PDF đối với yêu cầu Google Play; trong app cũng phải truy cập được link/text policy.

Data safety label có phạm vi ngắn hơn; **nó không thay privacy policy** và không thay prominent in-app disclosure/consent khi policy riêng yêu cầu.

---

## 11. Quy trình audit end-to-end cho một release candidate

### 11.1. Bảy bước từ artifact tới bản khai

**Bước 1 — Đóng băng phạm vi:** ghi AAB SHA-256, versionCode, applicationId, productionRelease dependency lockfile/manifest, server flags và versions đang phát hành trên Play.

**Bước 2 — Kiểm manifest/permissions:** mở Merged Manifest của productionRelease, kiểm manifest cuối, xác định nguồn permission và các Android components/auto-initializers.

**Bước 3 — Inventory dependencies/SDK:** ghi SDK direct/transitive, phiên bản, các auto-init points, feature flags, vendor data disclosure và contact owner.

**Bước 4 — Lập data-flow mapping:** từng loại payload, origin, target endpoint, purpose, retention, third-party onward transfer, required/optional, consent, encryption, deletion. Đánh dấu **UNVERIFIED** khi thiếu.

**Bước 5 — Đo runtime và đối chiếu backend:** first launch, đăng nhập, tạo note offline, reconnect/WorkManager, đính kèm ảnh, force error, telemetry, logout/xóa account; đo traffic bằng test account và review server/SDK logs schema.

**Bước 6 — Điền và review Data safety:** mapping theo taxonomy/câu hỏi thực tế của Play Console, cùng privacy policy, app permissions declarations, in-app disclosure/consent và account deletion URL.

**Bước 7 — Chạy release gate:** test evidence checklist, reviewer sign-off, lưu snapshot form + version/timestamp + docs; khi SDK/feature/backend thay, audit lại trước bản cập nhật.

~~~mermaid
flowchart TD
    Artifact[Release candidate AAB + SHA] --> Manifest[Release merged manifest]
    Manifest --> SDK[SDK inventory + auto initialization]
    SDK --> Flow[App/SDK/backend data flows]
    Flow --> Trace[Runtime tests + server evidence]
    Trace --> Decide{Any unresolved fields?}
    Decide -->|Yes| Block[BLOCK: investigate / change SDK / code]
    Block --> Trace
    Decide -->|No| Form[Data safety + privacy/deletion disclosures]
    Form --> Review[Android + backend + privacy + release review]
    Review --> Publish[Submit to Play Console]
    Publish --> Monitor[SDK updates and behavior drift]
    Monitor --> Artifact
~~~

### 11.2. Bảng audit chính thức của dự án

Mẫu “evidence ledger” cho một release, **không được điền bằng phỏng đoán**:

| Flow ID | Data type | Action/purpose | Recipient | Collection? | Sharing? | Optional? | Encrypted? | Deletion? | Evidence/status |
|---|---|---|---|---|---|---|---|---|---|
| DF-02 | Email address | Login/account mgmt | Auth API | Y | Review provider role | Review UX | Check transport | Account delete flow | API spec/test |
| DF-03 | User-generated content | Note sync/app functionality | First-party server | Y | Review onward transfers | Review account/sync modes | TLS check | Delete notes/account | Outbox trace |
| DF-04 | Photos and videos | Attachment upload | API/object storage | Y if uploaded | Review cloud processor | User chooses upload? | TLS check | Delete attachments | UI + API |
| DF-05 | Crash logs | Diagnostics | SDK endpoint | Y if enabled/sent | Review vendor role | Review opt-out | Vendor evidence | SDK retention/delete | SDK docs/test |
| DF-06 | App interactions | Analytics | SDK endpoint | Y if enabled/sent | Review vendor role | Review consent behavior | Vendor evidence | SDK controls | SDK docs/test |

Bảng trên thể hiện những **ví dụ có điều kiện**, không phải đáp án form cuối cùng. Mỗi ô “Review” là một việc phải kiểm, **không** được tự động biến thành “No”. Nếu SDK bị loại khỏi release, xóa row/đánh dấu Not applicable có bằng chứng về artifact thay vì giữ khai thiếu logic.

### 11.3. Nguồn bằng chứng theo thứ tự ưu tiên

1. **Hành vi runtime của đúng release artifact**, nhất là data off-device và endpoint thực.
2. **Source code + SDK runtime configuration + manifest/dependency tree** của đúng variant.
3. **Backend logs schema, retention configuration, processor contract** và data flow thực.
4. **Tài liệu nhà cung cấp SDK** về phiên bản/module cụ thể.
5. **Play policies/SDK Index** và form field definitions mới nhất.
6. **Hồ sơ consent/privacy, account deletion và support procedures** được test.

Một network trace đơn lẻ chưa chắc bao quát các nhánh code hiếm hoặc hành vi server-to-server. Documentation chung của SDK chưa chắc phản ánh custom event app tự thêm. Phải **kết hợp nguồn**, không dùng một nguồn duy nhất thay toàn bộ.

### 11.4. Sổ kiểm chứng SDK cần phân biệt trạng thái

~~~text
SDK: vendor-analytics
Version: <đang dùng>
Variant: productionRelease
Status:
  DISCOVERED → cần xác minh có được khởi tạo?
  INITIALIZED → cần xác minh các luồng gửi.
  TRAFFIC_OBSERVED → ghi payload types/purposes,
                     không lưu plaintext cá nhân.
  SERVER_REVIEWED → xem vendor/processor policies.
  DECLARED → mapping form đã được reviewer duyệt.
  NOT_APPLICABLE → bằng chứng SDK không có trong
                   release hoặc feature hoàn toàn không dùng.
  UNRESOLVED → release blocker nếu liên quan form.
~~~

Không dùng `NOT_APPLICABLE` để che SDK mà bản cũ vẫn còn trong phạm vi Play. Cần xem **tổng các phiên bản đang phân phối**, không chỉ variant mới.

### 11.5. Dùng bộ dữ liệu thử không chứa PII thật

Bộ dữ liệu mẫu:

~~~text
Account: play-audit-a@example.invalid
Note: "audit-note-17"
Attachment: placeholder-17.png (generated test image)
WorkManager operationId: audit-op-42
Server region: testing
Consent: allow / deny / revoke
Network: online / offline / reconnect
App install: fresh / update from prior release
~~~

Tên miền `example.invalid` là **dữ liệu minh họa** và không có account thật; khi test cần cung cấp email test trên hệ thống riêng. Không trộn payload thật của khách hàng vào packet captures hoặc issue.

### 11.6. Mapping mỗi flow phải có người chịu trách nhiệm

- **Android engineer:** merged manifest, SDK init, UI permissions, WorkManager, traffic from app.
- **Backend engineer:** downstream processors, storage/retention/logging, account deletion, encryption endpoints.
- **Privacy/compliance reviewer:** category/purpose/exemption/required/optional, privacy policy và consent.
- **Release owner:** version đang phân phối, form submission, URL, artifact/test sign-off.
- **SDK vendor contact:** data collection, sharing, encryption/retention/deletion của SDK.

Người điền Play Console cuối cùng vẫn phải bảo đảm câu trả lời đúng; nhiều người review giúp giảm bỏ sót. Không giao toàn bộ Data safety cho một Android dev mà không cho xem backend và SDK contracts.

---

## 12. Kiểm thử runtime phải bao phủ đường không thường xuyên

### 12.1. Ma trận trạng thái cần chạy

| Trạng thái | Hành vi có thể kích hoạt | Cần quan sát |
|---|---|---|
| Fresh install, first launch | SDK auto-init/remote config | Request trước consent/login |
| Không đăng nhập | Anonymous IDs/analytics | Có truyền dữ liệu không |
| Đăng nhập | Auth API, device tokens | Types/recipient/purpose |
| Tạo note offline | Room/outbox | Chỉ local tại thời điểm này |
| Reconnect | Worker retry/upload | Notes/attachments off-device |
| Reinstall/restore | Backup/SDK IDs | Data còn/được restore thế nào |
| Đính kèm ảnh | Local picker/read file | Có upload không/bao giờ |
| Tắt/bật analytics option | SDK collection settings | Luồng còn chạy khi opt-out? |
| Deny runtime permission | Media/location/notification | App fallback và SDK behavior |
| Logout | Tokens/session/cache | SDK collection có tiếp diễn? |
| Yêu cầu xóa account | Server/API/outbox/processor | Delete toàn bộ scope |
| Crash/test error | Crash SDK | Diagnostics/device IDs gửi ra sao |
| Old app version still live | Legacy SDK | Tổng các phiên bản phân phối |
| Vùng địa lý khác | Feature flags/data residency | Collection khác nhau? |

Một clean install smoke test **không** đại diện cho WorkManager deferred uploads, crash reporting hoặc SDK start trong lần mở thứ hai.

### 12.2. Unit/integration tests cho khả năng đồng bộ

Ví dụ abstraction cho nguồn event, dùng fake ở tests:

~~~kotlin
data class AuditSyncInput(
    val accountId: String,
    val noteIds: List<String>,
    val attachmentsEnabled: Boolean
)

interface NotesSyncGateway {
    suspend fun uploadPending(
        accountId: String,
        noteIds: List<String>
    )
}

class NotesSyncUseCase(
    private val gateway: NotesSyncGateway
) {
    suspend fun run(input: AuditSyncInput) {
        if (input.noteIds.isEmpty()) return

        gateway.uploadPending(
            accountId = input.accountId,
            noteIds = input.noteIds
        )
    }
}
~~~

Đây là một ví dụ **kiểm điều kiện gửi request theo input**, không đủ chứng minh payload thật không chứa dữ liệu nhạy cảm. Test network adapter/serialization riêng để đối chiếu fields JSON; trong production, gateway có thể lấy note content từ Room rồi upload nên cần xem adapter.

### 12.3. Test “offline không gửi ngay, reconnect thì gửi”

~~~kotlin
// Pseudocode integration test, không phải API runnable
// độc lập nếu chưa cấu hình WorkManagerTestInitHelper.
@Test
fun pendingNoteUploadsAfterNetworkReturns() = runTest {
    val dao = fakeDao()
    val gateway = FakeGateway()

    dao.insert(notePending("audit-note-17"))
    // Lúc offline, worker constraint chưa met.
    assertEquals(0, gateway.uploadCalls)

    // TestDriver.setAllConstraintsMet(workId)
    // khi network có và worker được enqueue.
    runPendingWorkWithTestDriver()

    assertEquals(1, gateway.uploadCalls)
}
~~~

**Kết luận audit:** app có cơ chế upload note về server khi network có. Bài test không tự gán data type/purpose; reviewer dựa trên **payload thực** để khai collection. Chú ý trong integration thật WorkManager constraint test cần init `WorkManagerTestInitHelper`, `TestDriver` và đúng `WorkRequest ID`; không chỉ comment là chạy xong.

### 12.4. Kiểm quyền theo OS/target SDK

- Android 13+: behavior của `POST_NOTIFICATIONS` khác phiên bản trước; quyền này không tự chứng minh analytics.
- Android 13/14+: Photo Picker, media granular permissions và selected-photo access có semantics khác, kiểm flow thực tế trên các Android versions liên quan.
- Background location/camera/microphone và các quyền hạn chế khác có policy, foreground/background restrictions riêng.
- Play target API requirements thay đổi theo lịch Play; không lấy một con số targetSdk bất biến trong bài này làm bằng chứng tuân thủ mọi release sau này.

Luôn xác minh **release targetSdk/minSdk/manifest** trên artifact và policy hiện hành, nhất là khi thay SDK có thể thêm permissions.

### 12.5. Test permission deny không chứng minh không có collection

~~~text
Ở máy test:
  READ_MEDIA_IMAGES = denied.
  App không đọc thư viện ảnh rộng.

Nhưng:
  WorkManager vẫn upload note text,
  auth SDK vẫn gửi email/device token,
  crash SDK vẫn upload diagnostics.
~~~

Không đánh dấu Data safety No dựa trên một permission bị deny hoặc một tính năng media bị tắt; collection từ luồng khác vẫn xảy ra.

### 12.6. Kiểm backend bằng metadata thay vì lưu nội dung thật

Một log audit an toàn có thể ghi **schema**:

~~~json
{
  "flowId": "DF-03",
  "event": "notes_sync_upload",
  "destinationClass": "first_party_api",
  "fieldNames": ["noteId", "body", "updatedAtMillis"],
  "containsTestUserData": true,
  "accountScope": "audit",
  "evidence": "test-run-42"
}
~~~

Không log giá trị `body`, email, token vào audit tracker. Field name `body` đã là đủ để chỉ ra luồng user-generated content. Nếu server dùng logging middleware ghi request body thật, cần kiểm và giảm logging ở release; đó vừa là data safety/retention concern, vừa là vấn đề bảo vệ người dùng.

### 12.7. SDK có certificate pinning/traffic không quan sát được

Nếu công cụ MITM không đọc được một luồng vì TLS/pinning, **đó không phải bằng chứng không thu thập dữ liệu**. Dùng vendor docs, SDK telemetry configuration, server-side schema, DNS/endpoint metadata được phép thu, test hooks hoặc một build QA có instrumentation hợp lệ. Không tắt TLS verification ở bản release chỉ để qua audit.

---

## 13. Play Console: từ ma trận sang câu trả lời

### 13.1. Chuỗi thao tác mang tính hướng dẫn

Giao diện có thể đổi, nhưng quy trình thường là:

1. Vào ứng dụng đúng **applicationId** trong Play Console.
2. Tìm **App content → Data safety** (tên/đường dẫn có thể cập nhật).
3. Xác nhận app thu thập/chia sẻ dữ liệu nào, chính sách xử lý và các câu hỏi liên quan deletion.
4. Chọn các **data types** phù hợp với **ma trận evidence** của mọi version đang phân phối.
5. Với từng loại: chọn **collected/shared**, **purposes**, **required/optional** và các tùy chọn form khác theo quy định hiển thị.
6. Kiểm encryption in transit và data deletion bằng **test+policy thực tế**, không dựa trên giả định.
7. Kiểm privacy policy URL trong app/store và account deletion web URL nếu thuộc phạm vi.
8. Review bản xem trước (nếu có), lưu dấu ngày chỉnh sửa và version/evidence.
9. Phê duyệt qua nhóm Android/backend/privacy/release rồi mới submit/publish.
10. Nếu form thay đổi hoặc policy yêu cầu thông tin mới, điều chỉnh theo hướng dẫn hiện tại, không lấy tutorial cũ thay form.

**Không** tự ghi tắt “No data collected” nếu ma trận đã có một flow gửi email/notes/crash logs off-device.

### 13.2. Form phản ánh hành vi đang phát hành, không phải lời hứa

~~~text
Sai:
  "Chúng tôi sẽ xóa analytics SDK ở bản sau",
  nên Data safety hiện tại khai không có analytics.

Đúng:
  Khi analytics còn trong các bản app đang phân phối
  và thực sự gửi dữ liệu, form phản ánh thực tế đó.
  Khi feature/SDK đã bỏ khỏi phạm vi phân phối
  và xác minh backend/versions phù hợp, mới audit lại.
~~~

Tương tự khi thêm SDK mới, **không** chờ Google Play phát hiện mới sửa form. Quy trình release phải coi Data safety review là một phần thay đổi sản phẩm.

### 13.3. Đối chiếu privacy policy từng loại dữ liệu

Mẫu để review:

| Phần | Data safety | Privacy policy | Bằng chứng |
|---|---|---|---|
| Đăng nhập email | Personal info/email, purpose | Nêu auth/account processing | API payload/docs |
| Notes synced | User-generated content/app function | Nêu cloud sync + retention | Room/API schema |
| Attachments | Photos/videos hoặc files/docs | Nêu lưu trữ/khả năng chia sẻ | Upload/storage architecture |
| Crash logs | App info/performance | Nêu SDK, diagnostic purposes | SDK version/docs/trace |
| Identifiers | Device/other IDs nếu có | Nêu mục đích và bên nhận | Analytics SDK audit |
| Sharing | Third-party transfers/exemptions | Nêu bên nhận/chính sách | Server/vendor roles |
| Deletion | Option/path đúng thực | Chính sách retention/deletion | End-to-end delete test |
| Encryption | All collected data encrypted? | Nêu security controls chính xác | TLS audit |
| Older versions | Tổng hành vi đang phân phối | Không mâu thuẫn/thiếu | Play release inventory |

Nếu có xung đột, **sửa app/SDK/backend hoặc lời khai/tài liệu tùy root cause**. Đừng chỉ sửa một từ trong policy để né kết quả audit.

### 13.4. Nên lưu lịch sử “vì sao chọn Yes/No”

~~~text
Data Safety Decision Record: DS-2026-Example

Data type: Photos and videos
Collected: YES (nếu sync ảnh bật và bytes được upload)
Purpose: App functionality (attachment sync)
Required/optional: REVIEW (phụ thuộc UX/version/regions)
Shared: REVIEW (phụ thuộc backend processor/recipient)
Encryption: HTTPS seen for first-party upload;
            third-party endpoints not yet verified
Deletion: Backend delete path exists;
          attachments/backup/provider deletion pending

Evidence:
  UI test: attachment-flow-12
  API schema: attachment-upload
  SDK inventory: productionRelease version 108
Status: UNRESOLVED → block publish until complete
~~~

Mẫu dữ liệu cố ý có REVIEW và UNRESOLVED, để thể hiện **không được tự điền** khi thiếu bằng chứng. Không khai theo chủ nghĩa “chọn tất cả Yes cho an toàn” vì cũng có thể sai: người dùng cần thông tin trung thực, đúng mục đích và đúng điều kiện optional.

### 13.5. Công thức đánh giá mâu thuẫn

~~~text
For every data type and behavior:
  Actual release behavior
       == Data safety answer?
  SDK/vendor behavior
       == Data safety answer?
  Backend/processor behavior
       == Data safety answer?
  Privacy policy
       == description of reality?
  Consent/deletion options
       == UI/API actually works?

If any essential answer is unknown:
  RELEASE_BLOCKER = TRUE.
~~~

Đây là **tiêu chí quản trị release**, không phải một thuật toán có thể suy toàn bộ dữ liệu từ source code. Một người review vẫn cần đánh giá định nghĩa/ngoại lệ của Google Play.

---

## 14. Ma trận nghiệm thu 60 ca khi đối chiếu Data safety

Mỗi dòng là một checkpoint **độc lập**. Với từng release ghi **PASS / FAIL / NOT_APPLICABLE / UNVERIFIED**, ID evidence và owner. Không hiểu ma trận là khẳng định app thực có mọi SDK/quyền được nhắc đến.

| Mã | Tình huống kiểm | Tiêu chí chấp nhận |
|---|---|---|
| DS-01 | Chỉ đọc `src/main/AndroidManifest.xml` | Chưa đủ; xem merged release manifest |
| DS-02 | SDK transitive thêm permission | Xác định nguồn từ Manifest merger |
| DS-03 | `INTERNET` có trong APK | Không suy tự động data collection |
| DS-04 | `READ_MEDIA_IMAGES` có trong manifest | Không tự suy photos collected |
| DS-05 | Không có dangerous permissions | Vẫn kiểm SDK/network flows |
| DS-06 | Photo Picker chỉ preview local | Không tự khai photos collected |
| DS-07 | Ảnh Photo Picker được upload | Xét photos/videos collection |
| DS-08 | SDK thêm quyền không dùng | Loại sau khi xác minh code path |
| DS-09 | `tools:node="remove"` permission | Không xem đó là tắt SDK telemetry |
| DS-10 | Chỉ kiểm debug variant | Phải kiểm productionRelease |
| DS-11 | AAB có feature modules | Bao gồm code/SDK được phân phối |
| DS-12 | SDK provider auto-init | Kiểm cả trước `Application.onCreate` |
| DS-13 | SDK analytics nằm trong release classpath | Xác minh cấu hình/traffic |
| DS-14 | SDK chỉ là transitive dependency | Không tự bỏ qua audit |
| DS-15 | SDK docs khác version dùng | Chưa đủ evidence |
| DS-16 | SDK gửi installation ID | Xét Device or other IDs |
| DS-17 | Crash SDK gửi stacktrace | Xét crash logs/diagnostics |
| DS-18 | App log note body vào crash keys | Xem nội dung và giảm lộ dữ liệu |
| DS-19 | SDK bỏ ở new release, old vẫn phân phối | Audit tổng các versions |
| DS-20 | Không thấy traffic trong một lần chạy | Chưa loại trừ crash/background behavior |
| DS-21 | Room lưu note chỉ local | Không tự là collection |
| DS-22 | WorkManager chờ mạng | Xét upload khi constraint met |
| DS-23 | Worker upload note body | Xét user-generated content |
| DS-24 | Auth gửi email | Xét Personal info/email address |
| DS-25 | Upload attachment ảnh | Xét photos/videos hoặc file type |
| DS-26 | Local notification đọc từ Room | Permission notification ≠ collection |
| DS-27 | Analytics gửi app interactions | Xét app activity |
| DS-28 | Ads SDK gửi IDs | Xét identifiers/advertising/sharing |
| DS-29 | Cloud backup gửi database | Kiểm backup config/thực tế |
| DS-30 | WebView do app kiểm soát xử lý dữ liệu | Xét hướng dẫn WebView Play |
| DS-31 | Server lưu note sync lâu dài | Không gọi ephemeral |
| DS-32 | HTTPS nhưng developer đọc plaintext | Không gọi E2EE exemption |
| DS-33 | Pseudonymous ID còn relink được | Không xem anonymous |
| DS-34 | App gửi tới own server | Xét collection; sharing riêng |
| DS-35 | Server gửi dữ liệu cho independent third party | Xét sharing |
| DS-36 | Cloud service provider | Áp ngoại lệ chỉ nếu đủ điều kiện |
| DS-37 | User chọn app nhận bằng Sharesheet | Xét user-initiated exemption |
| DS-38 | Vendor dùng data để quảng cáo riêng | Không mặc định service provider |
| DS-39 | Data xử lý tạm trong RAM server | Kiểm đúng ephemeral và form |
| DS-40 | Một data type dùng nhiều purposes | Khai đầy đủ purposes |
| DS-41 | Ảnh upload được chọn tùy ý | Optional phải thỏa mọi version/region |
| DS-42 | Analytics luôn bật | Không tự gọi optional |
| DS-43 | HTTP plaintext gửi user data | Không tick all encrypted |
| DS-44 | API HTTPS, SDK chưa xác minh | Chưa kết luận all encrypted |
| DS-45 | `usesCleartextTraffic=false` | Chưa tự chứng minh mọi flow |
| DS-46 | Account chỉ bị freeze | Không là account deletion |
| DS-47 | Chỉ xóa Room, cloud còn | Chưa đạt cloud deletion |
| DS-48 | App cho tạo tài khoản | Kiểm in-app + external web path |
| DS-49 | User đã uninstall | Web deletion path vẫn phải dùng được nếu áp dụng |
| DS-50 | Worker upload sau khi user xóa | Chặn resurrection/race |
| DS-51 | Service provider giữ bản copy | Có deletion/retention process |
| DS-52 | Retention vì nghĩa vụ hợp pháp | Công khai và giới hạn theo policy |
| DS-53 | Privacy policy không có trong app | Chưa đạt |
| DS-54 | Policy chỉ là PDF hoặc geoblocked | Không đạt yêu cầu URL công khai |
| DS-55 | Form nói no collect nhưng traffic có | Sửa khai báo hoặc hành vi |
| DS-56 | Form chỉ phản ánh version mới nhất | Kiểm các versions đang phân phối |
| DS-57 | Capture network chứa thông tin thật | Dùng dữ liệu giả/redact |
| DS-58 | SDK/feature flag đổi sau audit | Cập nhật audit và form |
| DS-59 | Vendor không xác nhận data collection | UNVERIFIED, blocker liên quan |
| DS-60 | Manifest, SDK, backend, form, policy khớp | Lưu evidence/sign-off release |

### 14.1. “PASS” phải có bằng chứng

~~~text
DS-23:
  STATUS=PASS
  variant=productionRelease
  versionCode=108
  source=NotesRepository.uploadPendingNotes
  networkEvidence=trace-audit-042 (test account)
  payloadSchema=[noteId, title, body]
  backendEndpointClass=first_party_sync
  reviewer=android+backend
  declaration=App activity / user-generated content
              purpose=App functionality
~~~

Đây là **record giả định**. Nếu một flow còn chưa được kiểm, ghi `UNVERIFIED`, không biến thành PASS vì người viết form nghĩ SDK “chắc chỉ gửi dữ liệu kỹ thuật”.

### 14.2. Definition of Done

Không đủ khi chỉ đánh dấu:

~~~text
Manifest checked: YES
SDK checked: YES
Data safety checked: YES
~~~

Cần có artifact/version, data types, nguồn, nơi nhận, mục đích, encryption, retention/deletion, quyền người dùng, evidence và review owner. Một trường bắt buộc chưa xác minh là blocker nội bộ trước release; không tự điền `No` để hoàn tất form nhanh hơn.

---

## 15. Bài thực hành: sáu tình huống độc lập

### 15.1. Quy tắc và cách làm

Các tình huống A–F là **giả định học tập**. Chúng **độc lập với nhau**: không gộp SDK/permissions/luồng network từ một case sang case khác để kết luận cho một app không tồn tại. Không giả rằng bất kỳ dữ liệu nào là của khách hàng thật.

Với mỗi case, xác định:

1. Loại dữ liệu được truy cập trên máy.
2. Dữ liệu nào thực sự hoặc có thể **rời thiết bị**.
3. Có third-party transfer không, và exemption nào cần chứng minh.
4. Những trường Data safety có thể kết luận; những trường còn **UNVERIFIED**.
5. Các bằng chứng cần thu (manifest/SDK/runtime/backend/privacy/deletion).
6. Hành động tối thiểu trước khi phát hành.

### 15.2. Case A — Room local và cloud sync trì hoãn

**Dữ kiện:**

~~~text
Sổ tay:
  User A lưu note-17 "ghi chú học Kotlin".
  Room lưu note-17 và outbox op-42 trên máy.
  Khi offline: không gửi request.
  Khi Wi-Fi trở lại: WorkManager gửi qua HTTPS:
    PUT /v1/notes/note-17
    fields: noteId, title, body, updatedAtMillis
  Server first-party lưu ghi chú để sync đa thiết bị.
  Không có SDK analytics/crash nào được mô tả trong case.
  Chưa có thông tin backend có processors hay không.
~~~

**Câu hỏi A:**

1. Có thể chọn “No data collected” vì lúc lưu offline không có network?
2. Loại dữ liệu nào cần xét cho note text khi upload?
3. Đã biết HTTPS của flow này; có thể tick **all data encrypted in transit cho toàn app** chưa?
4. Đã đủ bằng chứng quyết định sharing third-party chưa?
5. Chỉ xóa note khỏi Room có đủ chứng minh đã xóa cloud note không?
6. Cần kiểm thêm gì tại repository, server và WorkManager?

### 15.3. Case B — Media permission do SDK thêm nhưng app chỉ preview local

**Dữ kiện:**

~~~text
productionRelease:
  App dùng Android Photo Picker.
  User chọn ảnh và xem preview local trong Compose.
  Không có tính năng upload ảnh trong bản này.
  Trace đã kiểm flow preview không thấy upload ảnh.
  Thư viện cũ thêm READ_MEDIA_IMAGES vào merged manifest.
  Nhóm phát triển đã xác minh các feature đang dùng
  không cần quyền đọc media rộng.
  Nhưng chưa kiểm đủ các nhánh SDK telemetry.
~~~

**Câu hỏi B:**

1. Chỉ có `READ_MEDIA_IMAGES` là đủ khai Photos collected?
2. Có thể xử lý quyền thừa thế nào?
3. Remove quyền có làm “No data collected” tự đúng không?
4. Phải kiểm gì về SDK trước release?
5. Tại sao phải test trên nhiều Android API versions?

### 15.4. Case C — Crash SDK và encryption

**Dữ kiện:**

~~~text
Sổ tay production:
  API note sync dùng HTTPS.
  API login dùng HTTPS.
  Crash-X SDK version 6 (giả định) tự khởi tạo.
  Vendor docs của đúng version cho biết có thể gửi:
    crash stacktrace, OS/device model, installation ID.
  Chưa kiểm transport/retention/vendor role của Crash-X.
  App còn gán custom crash key "noteBody"
  từ nội dung note do user nhập.
  Play Console draft hiện:
    No data collected.
    All user data encrypted in transit.
~~~

**Câu hỏi C:**

1. Có thể coi bản khai No data collected là đủ cơ sở không?
2. Những data types nào phải xét?
3. Có thể chọn all data encrypted in transit chưa?
4. Những rủi ro nào phát sinh từ custom key `noteBody`?
5. Cần sửa app/SDK/biểu mẫu như thế nào?

### 15.5. Case D — Service provider và Android Sharesheet

**Dữ kiện:**

~~~text
First-party API lưu notes để sync.
Nhà phát triển thuê CloudStore lưu ảnh:
  Hợp đồng giả định nói chỉ xử lý theo chỉ dẫn,
  không dùng ảnh cho mục đích riêng.
  Chưa xác minh subcontractors và retention.

Sổ tay có nút Share:
  User chủ động chọn note.
  User bấm Chia sẻ, chọn app đích ở Sharesheet.
  Text note được chuyển tới app họ chọn.
  Không có auto-share trong nhánh mô tả.
~~~

**Câu hỏi D:**

1. CloudStore có tự động là sharing với independent third party không?
2. Cần bằng chứng gì để áp service-provider exemption?
3. User Sharesheet có thể xét user-initiated exemption không?
4. Upload note lên first-party vẫn là collection không?
5. Privacy policy cần mô tả gì dù có sharing exemption?

### 15.6. Case E — Xóa account nhưng Worker chạy lại

**Dữ kiện:**

~~~text
Sổ tay cho đăng ký tài khoản trong app.
User A yêu cầu xóa tài khoản ở Settings.
Server xóa profile và notes trong DB chính.
App chỉ logout, outbox op-42 vẫn trong Room.
Unique Work "sync-A" vẫn ENQUEUED.
Khi mạng trở lại, Worker dùng token cũ;
backend bug cho phép tạo lại account A và nhận op-42.
Không có web URL nhận yêu cầu xóa ngoài app.
Một processor giữ thumbnails trong TTL,
nhưng chưa có retention policy giải thích.
~~~

**Câu hỏi E:**

1. Luồng xóa đạt yêu cầu của Play chưa?
2. Tại sao logout không tương đương deletion?
3. Làm sao ngăn dữ liệu bị “resurrect”?
4. Cần web deletion path như thế nào?
5. Cần kiểm gì ở processor/retention policy?
6. Nêu một integration test quan trọng.

### 15.7. Case F — Hai phiên bản còn phân phối

**Dữ kiện:**

~~~text
Version 100:
  Có Analytics-A SDK active.
  Gửi app interactions + pseudonymous installation ID
  qua HTTPS.
  Còn 20% users ở version này qua Play.

Version 101 staged rollout:
  Đã bỏ Analytics-A.
  Không thấy Analytics-A traffic qua các test đã chạy.
  80% users nhận version này.

Draft Data safety app-level:
  No data collected.
  No data shared.
  No device/other IDs.
~~~

**Câu hỏi F:**

1. Có được cập nhật form chỉ theo version 101 không?
2. Data types nào phải xem xét từ version 100?
3. Có thể biết ngay Analytics-A là sharing third-party không?
4. Khi nào có thể xem xét bỏ khai analytics/IDs khỏi form?
5. Bằng chứng nào cần giữ khi rollout và khi remove SDK?

---

## 16. Đáp án có giải thích

### 16.1. Đáp án A — Room local, WorkManager upload

1. **Không.** Đề đã nêu WorkManager gửi `title/body` ra first-party server khi Wi-Fi có, nên việc không có request lúc offline **không phủ định collection**. Data safety phải phản ánh hành vi được thực hiện khi điều kiện cho phép, không chỉ lần test offline.
2. Note text/title được người dùng tạo là **user-generated content** cần xem xét theo nhóm App activity; `noteId`/metadata có thể còn chứa identifiers tùy implementation. Không tự khai mỗi trường ID là “device ID” nếu nó chỉ là internal note identifier.
3. Có chứng cứ endpoint sync dùng **HTTPS**, nhưng không đủ chứng minh **mọi user data** của toàn app được mã hóa khi truyền. Còn auth/SDK/backup/other endpoints chưa được xác minh theo case.
4. Chưa đủ kết luận sharing. Đề chỉ biết flow tới first-party. Phải kiểm backend gửi onward transfers tới processors/independent vendors và điều kiện exemptions.
5. **Không.** Xóa Room local không chứng minh server lưu notes đã xóa. Cần API deletion/retention, file attachments, backup/service provider nếu có, và trạng thái xóa.
6. Kiểm schema payload thực của `uploadPendingNotes`, WorkManager retry/idempotency/account scope, server storage/logging/processor role, TLS ở mọi endpoints và account deletion. **Kết luận đúng mức:** *collection của note content đã có cơ sở; sharing/toàn bộ encryption/deletion chưa đủ evidence*.

### 16.2. Đáp án B — Permission thừa, ảnh local

1. **Không.** Manifest có `READ_MEDIA_IMAGES` cho biết app có thể yêu cầu quyền đọc media, không chứng minh đã **transmit photos off-device**. Trong flow preview được mô tả, ảnh chỉ ở thiết bị.
2. Xác định permission đến từ library nào trong merged manifest; nếu đã chứng minh không có code path nào cần, có thể update/remove library hoặc dùng `tools:node="remove"` có kiểm soát rồi xem final manifest.
3. **Không.** Remove permission không thay đổi SDK analytics/HTTP/diagnostics khác. “No data collected” là khẳng định cấp toàn app, cần audit toàn bộ flows.
4. Kiểm auto-init, runtime network, SDK docs theo version, cấu hình optional modules, crash/telemetry và backend tương ứng, kể cả trước đăng nhập.
5. Quyền Photo Picker/granular media/selected-photo access khác nhau theo API/target SDK; cần test picker/preview/reboot/URI permission trên các phiên bản hỗ trợ và bảo đảm không hỏng tính năng.
   
**Kết luận đúng mức:** chưa có bằng chứng **photos collected** trong flow mô tả, nhưng cũng **chưa đủ** để tuyên bố không có dữ liệu nào được thu thập bởi app/SDK khác.

### 16.3. Đáp án C — Crash SDK, custom noteBody

1. **Không.** Theo tài liệu version SDK, có khả năng gửi crash logs/device model/installation ID, còn app chủ động gán note body vào custom key. Phải xác minh thực tế truyền, nhưng bản khai “No data collected” **không có cơ sở** nếu SDK active và gửi các payload đó.
2. Cần xét **App info and performance (crash logs/diagnostics)**, **Device or other IDs** nếu có installation ID phù hợp, và **user-generated content** nếu `noteBody` đi cùng report. Các metadata khác phải đánh giá theo schema thật, không khai theo tên SDK đơn thuần.
3. **Chưa thể tick** “all data encrypted in transit”, vì Crash-X chưa được kiểm transport; HTTPS của hai API first-party chưa đại diện cho mọi SDK.
4. `noteBody` có thể chứa nội dung riêng tư, token do user dán, ghi chú nhạy cảm; khiến crash upload ngoài mục tiêu ban đầu. Cần bỏ custom key chứa plaintext, giảm log, redaction/troubleshoot an toàn và kiểm SDK retention.
5. Kiểm manifest auto-init, network/server/vendor docs, contract sharing/service-provider, TLS, retention và deletion; làm sạch custom fields rồi cập nhật Data safety và privacy policy đúng hành vi cuối cùng, không chỉ sửa câu trả lời mà bỏ dữ liệu nhạy cảm không cần thiết.

**Kết luận đúng mức:** form draft mâu thuẫn với khả năng thực đã biết; encryption/vendor role còn cần evidence, và privacy logging nên được sửa trước release.

### 16.4. Đáp án D — CloudStore và Sharesheet

1. **Không tự động.** Nhà cung cấp cloud có thể đáp ứng ngoại lệ **service provider** nếu chỉ xử lý data theo chỉ dẫn của first party và đủ các tiêu chí Play. Nhưng role/hợp đồng phải kiểm, không suy chỉ vì tên dịch vụ.
2. Kiểm thực tế dùng dữ liệu, quyền vendor reuse, subprocessors, contract/DPA, retention/deletion, các third-party transfers khác và mục đích sử dụng. Nếu CloudStore dùng ảnh cho mục đích độc lập không thuộc chỉ dẫn, cần đánh giá sharing theo thực tế.
3. **Có thể xét** ngoại lệ user-initiated khi user chủ động bấm Share, chọn app nhận và hợp lý hiểu dữ liệu sẽ chuyển cho app ấy. Không suy exemption này cho mọi upload khác của note.
4. **Có.** Gửi note lên first-party server để lưu/sync là collection khi user data đi off-device, dù không đồng nghĩa sharing với independent third party.
5. Privacy policy vẫn cần minh bạch về cloud storage, loại dữ liệu, purpose, các bên nhận, security, retention/deletion và UI share behavior theo phạm vi chính sách. **Sharing exemption không xóa nghĩa vụ minh bạch về data practices.**

### 16.5. Đáp án E — Account deletion không triệt để

1. **Chưa.** App có tạo tài khoản nhưng không có web deletion path; backend cho phép dữ liệu tái xuất hiện; retention processor chưa được giải thích. Freeze/logout không thay deletion.
2. Logout chỉ xóa/đổi session client; cloud profile, notes, attachment, audit và processor data có thể còn. Bản demo thậm chí còn outbox trên máy.
3. Cancel work theo account, xóa outbox/local account-scoped data, invalidate tokens, backend ngăn tái tạo account qua requests cũ, xử lý race/idempotency và audit dữ liệu đã được xóa đúng thời điểm. Không dùng `cancelAllWork` bừa bãi nếu có work của account khác.
4. Cung cấp web resource công khai, nhận yêu cầu mà người đã uninstall vẫn dùng được; liên kết đường web trong Play Console, đồng thời có in-app path dễ tìm. Quy trình xác minh danh tính phải hợp lý và không cản trở việc yêu cầu xóa.
5. Kiểm service-provider deletion/TTL, backup retention, dữ liệu gắn account, legit retention exceptions và giải thích trong policy/confirmation.
6. Integration test:
   - Tạo account A với pending `op-42`.
   - Yêu cầu xóa.
   - Kiểm API/Room/outbox/work cancellation và session invalidation.
   - Bật mạng lại, ép job cũ thử chạy nếu có.
   - Assert backend **không nhận và không resurrect** account/notes A; các bản sao processor theo policy không được tự hồi sinh dữ liệu.

**Kết luận đúng mức:** case fail cả yêu cầu xóa account lẫn kiểm soát dữ liệu sau khi xóa, cần sửa workflow trước release.

### 16.6. Đáp án F — Staged rollout và version cũ

1. **Không.** Data safety phản ánh tổng hành vi của các bản còn phân phối qua Google Play; version 100 active còn gửi dữ liệu.
2. Cần xét **App activity (app interactions)** và **Device or other IDs** (installation ID còn gắn lại được) của Analytics-A. Pseudonymous không mặc định anonymous.
3. Không thể biết chỉ từ việc có analytics vendor. Xem vai trò xử lý, hợp đồng, SDK purpose, onward transfer và sharing exemption nếu có; không tự đánh Yes/No.
4. Chỉ khi version cũ có hành vi đó **không còn thuộc phạm vi các phiên bản đang phân phối** theo Play, và đã xác minh SDK/luồng backend tương ứng không còn áp dụng/không còn xử lý theo nghĩa form; lúc đó review lại Data safety. Không dựa duy nhất vào tỷ lệ rollout 80%.
5. Lưu release/version distribution, SDK inventory và docs theo version, traffic evidence, config flags, form revision/privacy policy, retention/deletion của dữ liệu đã thu trước đó.

**Kết luận đúng mức:** draft “No collection / No identifiers” chưa phù hợp với behavior của version 100; sharing cần chứng cứ thêm.

### 16.7. Bảng đối chiếu rút gọn

| Case | Có bằng chứng collection? | Sharing đã quyết định? | Blocker cần xử lý |
|---|---|---|---|
| A | Có, note sync off-device | Chưa | Backend recipients/encryption/deletion |
| B | Không cho ảnh preview local; toàn app chưa rõ | Chưa | SDK auto-telemetry và manifest |
| C | Rất có cơ sở SDK/crash, cần kiểm payload thực | Chưa | SDK transport/custom PII/form |
| D | Có, cloud notes | Cần kiểm exemptions | Vendor role/subprocessors |
| E | Có cloud account data | Tùy backend | Delete flow, resurrection, web link |
| F | Có ở version 100 | Chưa | Form tổng versions, vendor role |

**Không** cộng các dòng A–F thành “tất cả flows của Sổ tay” — đó là các **bài toán độc lập**, mỗi case có dữ kiện và giới hạn riêng.

### 16.8. Câu hỏi tự đánh giá thêm

1. App chỉ dùng local Room nhưng OS/cloud backup được cấu hình: cần xác minh điều gì trước khi nói No collection?
2. Một SDK vendor được gắn nhãn “processor” trong sales deck có đủ để áp sharing exemption không?
3. App dùng TLS cho first-party API nhưng một SDK gửi request HTTP: câu trả lời encryption toàn app thay đổi thế nào?
4. Tại sao data type `user-generated content` có thể liên quan note body dù app không xin permission nguy hiểm?
5. Khi người dùng chỉ share note qua Sharesheet, cần phân biệt user-initiated transfer với auto-upload cho analytics ra sao?
6. Khi app có đăng ký tài khoản nhưng không có web deletion path, điều gì cần bổ sung?
7. Nếu version 101 bỏ SDK nhưng version 100 còn phân phối, có thể tick No IDs ngay không?
8. Tại sao không thể audit deletion chỉ bằng `noteDao.deleteAll()`?
9. Những bước nào cần có khi quyền bị merged manifest thêm từ transitive library?
10. Bằng chứng nào chứng minh **mọi user-data outbound flow** đều encrypted in transit?

**Gợi ý đối chiếu:** phân biệt source/transport, vendor role, backend retention, all-version scope, SDK auto-init và thực tế được test; không đưa ra đáp án tuyệt đối khi đề chưa đủ chứng cứ.

---

## 17. Các sai lầm phổ biến khi khai Data safety

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| “Room lưu offline nên không collect” | WorkManager có thể upload sau | Kiểm deferred network |
| “App không xin Contacts/Location nên không collect gì” | SDK/network có thể gửi identifiers/notes | Audit data flows, không suy từ permission |
| “Có `READ_MEDIA_IMAGES` nên chắc collect photos” | Truy cập local khác transmission | Kiểm URI/SDK/upload thực |
| Chỉ kiểm manifest `src/main` | Bỏ qua merge từ SDK/variant | Audit merged production manifest |
| Remove permission và coi như hết thu thập | SDK có thể vẫn gửi dữ liệu khác | Kiểm runtime/config/SDK |
| Chỉ kiểm debug build | Release SDK/flavor có thể khác | Dùng release candidate |
| Quên SDK transitive | Vendor code được đóng gói gián tiếp | Dependency inventory |
| Search code không thấy `initAnalytics` | SDK có thể auto-init | Check providers/Startup |
| Chỉ đọc SDK docs bản mới nhất | Version tích hợp có hành vi khác | Pin docs theo SDK version |
| Cho rằng không thấy traffic là không gửi | Crash/background/consent/geoflags | Test nhiều kịch bản và server logs |
| Chỉ xem app → first-party API | Backend có onward sharing | Server/processor audit |
| Mọi cloud vendor đều là third-party sharing | Có service-provider exemption theo điều kiện | Phân tích vai trò cụ thể |
| Tất cả SDK đều là service provider | Có SDK tự dùng data | Kiểm purpose/contract |
| Chia sẻ Sharesheet được miễn mọi khai báo | Exemption chỉ theo điều kiện flow | Tách user-initiated với auto-upload |
| Gọi server sync “ephemeral” | Backend lưu notes lâu dài | Kiểm thời gian/kiểu processing |
| Gọi HTTPS là E2EE | Server còn giải mã plaintext | Kiểm key management/readers |
| Hash email rồi coi anonymous | Có thể tái liên kết | Xét pseudonymous data |
| Chọn optional vì “user có thể logout” | Có thể required ở nhóm user/version | Check mọi version/region |
| Chọn mục đích App functionality cho mọi SDK | Analytics/advertising có mục đích riêng | Map từng purpose |
| Tick “encrypted” vì Retrofit dùng HTTPS | SDK/custom upload khác có thể HTTP | Audit all outbound |
| Chỉ xóa Room khi xóa tài khoản | Backend/processor còn dữ liệu | Xóa account/cloud dữ liệu |
| Logout được coi là account deletion | Chỉ vô hiệu session | Thực hiện account deletion |
| Không có web deletion path | User uninstall không thể gửi yêu cầu | Bổ sung public web resource |
| Không dừng WorkManager khi xóa | Outbox có thể resurrect data | Cancel/tag + backend revoke |
| Bỏ qua backups và processors | Dữ liệu vẫn được giữ | Xem retention/deletion |
| Nói “xóa ngay tất cả” dù backup còn | Khai quá mức | Minh bạch giữ dữ liệu hợp lệ |
| Chỉ sửa privacy policy mà không sửa app | Hành vi vẫn mâu thuẫn | Sửa root cause + form |
| Chỉ sửa Data safety mà privacy policy cũ | Thông tin tới user mâu thuẫn | Update cả hai |
| Chỉ nhìn version code mới nhất | Version cũ vẫn đang phân phối | Cumulative version audit |
| SDK đổi nhưng form không review lại | Data flows có thể thay | Release trigger bắt buộc |
| Cho rằng Play chấp nhận form = mọi dữ liệu an toàn | Review không thay audit trách nhiệm | Giữ evidence/monitor |
| Thu packet trace bằng user thật | Lộ PII/token/content | Dùng test accounts/redaction |
| Dùng tên `CrashSDK` để đoán data types | Tùy version/config/custom keys | Payload schema + docs |
| Điền No khi thiếu bằng chứng | Sai khai báo và mất traceability | `UNVERIFIED` → release blocker |
| Copy form từ app khác | Data/SDK/backend khác nhau | Chọn theo bản app thực |

### 17.1. Khi SDK vendor không cung cấp thông tin

Không tự điền `No sharing` hoặc `encrypted=Yes` nếu SDK liên quan và không biết:

1. Xác định exact version/module.
2. Đọc docs Data safety/SDK policy mới nhất; hỏi support vendor nếu thiếu.
3. Kiểm runtime traffic hợp lệ và payload **ở mức schema**.
4. Kiểm backend/processor hợp đồng, mục đích, TLS, retention/deletion.
5. Nếu vẫn thiếu: cân nhắc **disable/remove/replace SDK** hoặc hoãn release cho tới khi có cơ sở khai đúng.
6. Ghi reason, reviewer và evidence; đừng tự làm nhẹ vấn đề bằng “nhiều app khác cũng dùng SDK này”.

### 17.2. Khi Google Play cảnh báo khai báo không khớp

Luồng điều tra:

~~~mermaid
flowchart TD
    Warning[Play policy warning] --> Evidence[Read exact discrepancy and affected version]
    Evidence --> SDK[Identify SDK, permission, endpoint or payload]
    SDK --> Reality[Check release behavior + backend]
    Reality --> Choice{Data flow actually necessary?}
    Choice -->|Yes| Update[Update data disclosure / protections / policy]
    Choice -->|No| Remove[Remove/disable unused SDK or collection]
    Update --> Validate[Re-test all variants and versions]
    Remove --> Validate
    Validate --> Submit[Update Play Console with evidence]
~~~

Không mặc định cảnh báo do Google “nhận nhầm” hay do SDK “không liên quan”. Kiểm thực tế trước; sửa form, code hoặc cả hai theo kết luận. Nếu chính sách yêu cầu deactivate bản cũ, thực hiện theo thông báo và trạng thái Play Console thay vì chỉ cập nhật bản mới.

---

## 18. Checklist trước khi gửi Google Play

### Bản phát hành và quyền

- [ ] Có source revision, artifact checksum, applicationId, versionCode và build variant **productionRelease**.
- [ ] Đã kiểm merged manifest **của đúng release** và cả AAB/APK cuối.
- [ ] Đã ghi nguồn của từng sensitive/restricted permission do app hoặc SDK thêm.
- [ ] Đã xác minh permission thừa có thể loại mà không hỏng feature.
- [ ] Không suy dữ liệu được thu thập từ permission list một mình.
- [ ] Đã kiểm runtime permission requests/fallback trên Android API liên quan.
- [ ] Đã rà soát các Play permission declaration forms độc lập với Data safety.
- [ ] Đã kiểm dynamic feature modules, splits và SDK chỉ có ở release.

### SDK inventory

- [ ] Đã chạy xem `productionReleaseRuntimeClasspath` hoặc inventory tương đương.
- [ ] Đã ghi exact versions của SDK trực tiếp và transitive.
- [ ] Đã tìm `ContentProvider`/AndroidX Startup auto-initializers.
- [ ] Đã kiểm SDK network behavior ở first launch, sau consent, crash, offline/reconnect.
- [ ] Đã đọc SDK vendor Data safety docs theo đúng version/config.
- [ ] Đã kiểm custom events/logging có chứa email/note body/token không.
- [ ] Đã xác định vendor roles/service providers/third parties với bằng chứng.
- [ ] Đã ghi retention, deletion, subprocessors và đường hỗ trợ từ SDK.
- [ ] Không có SDK data-flow quan trọng còn `UNVERIFIED` khi release.

### Data flows và Data safety taxonomy

- [ ] Đã kiểm local-only Room flows riêng với server sync.
- [ ] Đã kiểm WorkManager upload sau reconnect, kể cả retry và account scope.
- [ ] Đã kiểm auth account email/user IDs, note text, attachments, device IDs, crash/analytics.
- [ ] Đã kiểm nội dung WebView khi app kiểm soát code/hành vi.
- [ ] Đã kiểm backup/export và system sharing flows theo phạm vi policy.
- [ ] Mỗi flow có nguồn, payload schema, recipient, purpose, retention và evidence.
- [ ] Từng Data safety data type được chọn từ **hành vi thực**, không từ kiểu Kotlin.
- [ ] Required/optional được review với mọi users/regions/versions.
- [ ] Sharing được xét riêng collection và bên nhận third party.
- [ ] Service-provider/user-initiated/legal/anonymous exemptions có phân tích cụ thể.
- [ ] Ephemeral processing không dùng để che data stored/logged.
- [ ] HTTPS không bị nhầm với E2EE.
- [ ] Pseudonymous identifiers vẫn được xét nếu có thể tái liên kết.
- [ ] Data safety xem **tổng tất cả các phiên bản còn phân phối trên Play**.

### Mã hóa, xóa và privacy policy

- [ ] Đã kiểm encryption in transit cho **mọi flow off-device**, gồm SDK.
- [ ] Đã rà soát `usesCleartextTraffic`, Network Security Config và TLS behavior.
- [ ] Không tin “all encrypted” chỉ vì first-party API dùng HTTPS.
- [ ] Đã kiểm xóa tài khoản cloud, ghi chú, attachments và dữ liệu phụ thuộc.
- [ ] Nếu app cho tạo tài khoản: có in-app deletion path và external web deletion resource phù hợp.
- [ ] Xóa account không chỉ logout/freeze.
- [ ] Outbox WorkManager không gửi/tái tạo dữ liệu sau khi account bị xóa.
- [ ] Backend từ chối requests với credentials đã revoke hoặc account deleted.
- [ ] Có quy trình yêu cầu service providers xóa data, retention exceptions minh bạch.
- [ ] Privacy policy có developer contact, data practices, security, retention/deletion.
- [ ] Privacy policy URL công khai, không geo-restricted, không chỉ PDF; có trong app.
- [ ] Data safety, privacy policy, app disclosure/consent và hành vi runtime **không mâu thuẫn**.

### Kiểm thử và phát hành

- [ ] Test account/notes/attachments là dữ liệu giả; logs/traces đã redact.
- [ ] Test fresh install, background/resume, login, offline, reconnect, attach, crash, delete.
- [ ] Test khi deny permission và khi opt-out analytics/ads nếu app hỗ trợ.
- [ ] Test Android versions/target SDK/feature flags/regions có liên quan.
- [ ] Đã kiểm staging và production có thể khác các SDK/endpoints ra sao.
- [ ] Đã đối chiếu old versions còn phân phối trước khi đổi form.
- [ ] Evidence ledger cho mỗi dòng có trạng thái, người duyệt, source/build và thời điểm.
- [ ] Android/backend/privacy/release owners đã review các nhánh thuộc trách nhiệm.
- [ ] Policy/form được kiểm theo Play Console **hiện hành** trước khi nộp.
- [ ] Khi SDK/feature/backend/version distribution thay đổi, có trigger audit lại.
- [ ] Không tuyên bố “Google Play đã duyệt” nếu chỉ mới hoàn thành checklist nội bộ.

---

## 19. Tổng kết: ba lớp bằng chứng phải đồng nhất

**Lớp 1 — Có thể truy cập:** Android permissions, manifest components, SDK dependencies và cấu hình variant cho thấy app *có thể* làm gì.

**Lớp 2 — Thực sự xử lý:** Kotlin/Compose/ViewModel/Room, WorkManager, HTTP, analytics/crash SDK và backend cho thấy *thực sự* dùng, truyền, lưu, chia sẻ dữ liệu nào, khi nào và vì sao.

**Lớp 3 — Công khai và kiểm soát:** Data safety, privacy policy, disclosures/consent, encryption và deletion paths cho thấy *người dùng được thông báo và thực sự có quyền kiểm soát* như thế nào.

Khi ba lớp không khớp, sửa **hành vi, khai báo hoặc cả hai**. Một permission bị loại bỏ không tự làm SDK dừng gửi telemetry; một SDK mới có thể thay đổi data flows mà không xuất hiện trong màn hình UI; một bản release bỏ analytics vẫn phải xem phiên bản cũ trên Play. Mục tiêu của kỹ sư Android là tạo **bằng chứng có thể kiểm lại**, không chọn câu trả lời ít dòng nhất.

Đối với **Sổ tay học tập**, đường kiểm chứng đáng tin cậy là: *đọc merged release manifest và SDK inventory → test local notes/WorkManager reconnect/attachments/crash flows → kiểm recipients và backend retention → ánh xạ Data safety taxonomy và exemptions → kiểm encryption/deletion/account scope → đối chiếu privacy policy và các bản Play đang phát hành → sign-off*. Đây là nền tảng để phát hành Google Play mà không đưa người dùng vào tình trạng khai thiếu, khai sai hoặc không thể xóa dữ liệu khi cần.

---

## Tài liệu tham khảo chính thức

Những trang dưới đây là **nguồn để kiểm quy định tại thời điểm nộp**, không thay bằng suy luận từ mã ví dụ. Google Play có thể cập nhật policy, biểu mẫu và phiên bản SDK/target requirements.

### Google Play: Data safety và user data

- [Google Play Console Help — Provide information for Google Play's Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469)
- [Google Play Console Help — User Data policy, Data safety và Privacy Policy](https://support.google.com/googleplay/android-developer/answer/10144311)
- [Google Play Console Help — Understanding app account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111)
- [Google Play Developer Program Policies — Policy Center](https://play.google.com/about/developer-content-policy/)
- [Google Play SDK Index](https://play.google.com/sdks)
- [Android Developers — Google Play developer policy resources](https://developer.android.com/distribute/play-policies)

### Android permissions, privacy và build artifacts

- [Android Developers — Manage manifest files and merged manifest](https://developer.android.com/build/manage-manifests)
- [Android Developers — Permissions on Android](https://developer.android.com/guide/topics/permissions/overview)
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting)
- [Android Developers — Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker)
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider)
- [Android Developers — Network Security Configuration](https://developer.android.com/privacy-and-security/security-config)
- [Android Developers — App data and file backup](https://developer.android.com/identity/data/autobackup)
- [Android Developers — Inspect APKs with APK Analyzer](https://developer.android.com/studio/build/apk-analyzer)
- [Android Developers — Manage dependencies with Gradle](https://developer.android.com/build/dependencies)
- [Android Developers — Build variants](https://developer.android.com/build/build-variants)

### Offline-first và kiểm thử

- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Offline-first apps](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Testing WorkManager integration](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing)
- [Android Developers — Android app testing](https://developer.android.com/training/testing)
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Data security best practices](https://developer.android.com/privacy-and-security)

**Điểm nhớ cuối cùng:** *không phải mọi permission đều tương ứng collection, nhưng mọi flow user data off-device có liên quan — kể cả do SDK và WorkManager tạo ra — đều phải được đánh giá theo Data safety, bên nhận, mục đích và hành vi thực của ứng dụng trước khi phát hành.*
