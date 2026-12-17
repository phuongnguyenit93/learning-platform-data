# Thiết lập ứng dụng và thông tin cửa hàng trong Play Console

Một nhóm Android đã hoàn thành ứng dụng **Study Notes**: viết bằng **Kotlin/Jetpack Compose**, màn hình sử dụng **ViewModel và StateFlow**, dữ liệu ghi chú được lưu với **Room**, có thể dùng khi ngoại tuyến và đồng bộ qua **WorkManager** khi đủ điều kiện mạng. Ứng dụng chạy tốt trên máy thử nghiệm và đội đã có bản **Android App Bundle (AAB)** phát hành. Tuy nhiên, chỉ có file AAB không đồng nghĩa người dùng tìm được ứng dụng trên Google Play: đội còn phải **tạo hồ sơ ứng dụng trong Play Console**, thiết lập **thông tin cửa hàng (store listing)**, **quyền riêng tư và khai báo chính sách**, chuẩn bị thông tin để người kiểm duyệt truy cập app, rồi mới chọn quy trình kiểm thử/phát hành phù hợp.

Bài thuộc chương **Phát hành Google Play** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Trọng tâm là **“Thiết lập ứng dụng và thông tin cửa hàng trong Play Console”**, không phải mẹo tăng lượt tải bằng cách nhồi từ khóa hay chỉ upload file rồi ấn Publish. Một listing tốt phải **đúng chức năng app đang có**, **đúng đối tượng người dùng**, **không lộ ghi chú cá nhân qua ảnh minh họa** và **nhất quán với cách ứng dụng xử lý dữ liệu**. Học xong, người học có thể tự kiểm một hồ sơ ứng dụng từ lúc tạo tới khi sẵn sàng gửi kiểm duyệt.

**Lưu ý thời điểm:** Các yêu cầu cụ thể trong bài được đối chiếu với tài liệu chính thức Google Play tính tới **tháng 12/2026**. Play Console, chính sách Target API và điều kiện phát hành có thể thay đổi; **mỗi lần nộp bản mới phải kiểm lại trang Help Center/Policy status trong chính Play Console**, đặc biệt với điều kiện theo loại tài khoản, ngày tạo tài khoản và danh mục ứng dụng.

> **Nguyên tắc xuyên suốt:** **Code/artifact thực tế → cách người dùng sử dụng → thông tin listing/đồ họa → Data safety/App content → quyền truy cập review → track kiểm thử → trạng thái review/publish.** Không khai “không thu thập dữ liệu” nếu app gửi ghi chú lên server; không ghi “hoàn toàn offline” nếu tính năng đồng bộ yêu cầu mạng; không quảng cáo tính năng chưa triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò **Google Play Console**, hồ sơ developer, hồ sơ ứng dụng và **Google Play Store listing** trong chuỗi phát hành Android.
2. Tạo bản ghi ứng dụng mới với **tên app, package name, ngôn ngữ mặc định, app/game, miễn phí/trả phí và email liên hệ**, rồi kiểm các tác vụ còn thiếu trên dashboard.
3. Phân biệt **tên app hiển thị trên Google Play** với tên launcher; phân biệt **package/applicationId**, **app signing identity** và **tên hiển thị**.
4. Thiết lập **Main store listing** gồm app name, short description, full description đúng giới hạn và đúng công năng.
5. Chuẩn bị **app icon, feature graphic, screenshots, video tùy chọn** đúng thông số/độ trung thực và không rò rỉ dữ liệu ghi chú.
6. Phân loại **app category, tags, developer contact email/website**, quốc gia phân phối và ngôn ngữ/địa phương hóa.
7. Tìm và hoàn thành các mục **App content/Policy declarations** theo tính năng: privacy policy, Data safety, ads, app access, content rating, target audience và sensitive permissions nếu áp dụng.
8. Lập **data inventory** từ Kotlin/Compose, Room, backend sync, WorkManager và cả SDK bên thứ ba trước khi trả lời **Data safety**.
9. Phân biệt lưu cục bộ trong Room với **user data rời khỏi thiết bị** khi sync; hiểu vì sao các bản ghi có thể được khai báo là collected ngay cả khi app ưu tiên offline.
10. Định nghĩa đúng đường **xóa tài khoản trong app và bên ngoài app** nếu sản phẩm cho tạo tài khoản trong app; không nhầm logout với deletion.
11. Cung cấp **demo account/reviewer access** hợp lệ cho màn hình đăng nhập, bao gồm trường hợp có 2FA/OTP và paywall.
12. Nêu điều kiện phát hành qua **internal/closed/open/production tracks**, bao gồm yêu cầu kiểm thử có điều kiện với **tài khoản personal mới**.
13. Kiểm **AAB upload, Play App Signing, package, versionCode, targetSdk**, không nhầm việc cấu hình listing với việc ký/phát hành binary.
14. Chuẩn bị checklist kiểm duyệt và giải thích status **Draft/Ready to send for review/In review/Approved/Published** theo tình huống thay vì mặc định “Save nghĩa là live”.
15. Dùng **ma trận lỗi** để phát hiện listing không trung thực, screenshot sai, URL privacy hỏng, khai báo Data safety thiếu SDK và app review không đăng nhập được.
16. Giải bài tập Study Notes: tạo listing tiếng Việt, chuẩn bị asset inventory, Data safety theo luồng dữ liệu, App access và đánh giá tính sẵn sàng phát hành.

## 2. Dữ kiện bài xuyên suốt: Study Notes trên Google Play

Tất cả tên miền có đuôi **`.example`**, dữ liệu tài khoản, số hiệu và thời điểm dưới đây đều là **fixture để học**, không phải thông tin công ty hoặc Play Console có thật.

| Thành phần | Dữ kiện ca cơ sở |
| --- | --- |
| Tên sản phẩm | **Study Notes** |
| Module Android | Kotlin, Compose, ViewModel, Room, WorkManager |
| Package production | **`com.example.studynotes`** |
| App type | **App**, không phải Game |
| Loại phân phối ban đầu | **Free** (app miễn phí, **không có ads, không có in-app purchases** trong fixture) |
| Danh mục dự kiến | **Productivity / Năng suất** |
| Ngôn ngữ mặc định | **Tiếng Việt (vi)**, có thể thêm bản địa hóa `en-US` |
| Mô hình dữ liệu | Người dùng tạo tài khoản bằng email; note lưu Room và có thể sync với backend |
| Điểm mạnh có thật | Tạo/sửa/xem ghi chú **offline**, khi có mạng thì đồng bộ theo tài khoản |
| Hành trình review | Đăng nhập demo → thấy note-17 → chỉnh sửa offline → khởi động sync khi có mạng |
| Không có trong app | Không có thanh toán, quảng cáo, mạng xã hội, microphone, camera, vị trí |
| Room/outbox | Ghi chú đọc từ Room; lệnh đồng bộ R5 có thể PENDING sau Save offline |
| Backend giả định | `https://api.studynotes.example/`, chỉ là URL minh họa |
| Privacy policy giả định | `https://studynotes.example/privacy`, **phải có trang thật trước khi nộp** |
| Account-deletion web giả định | `https://studynotes.example/delete-account`, **phải có trang thật trước khi nộp** |
| Support email giả định | `support@studynotes.example`, **phải là hộp thư hoạt động** |
| Reviewer access | Demo account riêng, nội dung giả, không dùng credential người dùng thật |
| Release candidate | `productionRelease` signed AAB, versionName `1.0.0`, versionCode `100` |
| Signing | Play App Signing; upload certificate khác hoặc có thể khác app signing certificate |
| Target API | Với **app Android phone mới vào tháng 12/2026**, theo chính sách được tra cứu, nhắm tới **Android 16 / API 36+** trước khi nộp, trừ ngoại lệ nhóm thiết bị được Play quy định |
| Trạng thái ban đầu | Chưa tạo hồ sơ app, chưa nhập listing, chưa gửi review |
| Kết quả mong muốn | Có hồ sơ app đầy đủ, declarations trung thực, test track và AAB hợp lệ, **chưa đồng nghĩa đã Published** |

Trong hệ thống thực, mục tiêu thị trường, tài khoản nhà phát triển, pháp nhân, mô hình kiếm tiền và các SDK **phải được xác nhận từ code và business owner**. Không suy từ ví dụ này rằng mọi app ghi chú đều “không quảng cáo”, “dành cho người lớn” hoặc dùng đúng danh mục trên.

### Bốn lớp phải khớp nhau

~~~mermaid
flowchart TD
    A["Android artifact: package, AAB, permissions, SDKs"] --> E["Play Console readiness"]
    B["App UX: create/edit offline, account, cloud sync"] --> E
    C["Store listing: text, screenshots, graphics, locale"] --> E
    D["Policy: Data safety, app access, privacy, deletion"] --> E
    E --> F{"Có mâu thuẫn?"}
    F -->|Có| G["Sửa code, listing hoặc declarations; kiểm lại"]
    F -->|Không| H["Chọn testing/release track phù hợp"]
    H --> I["Gửi review; chờ kết quả và kiểm trạng thái publish"]
~~~

## 3. Play Console là gì và không làm thay những việc nào?

**Google Play Console** là giao diện quản lý sản phẩm Android phân phối qua Google Play: danh tính ứng dụng, metadata cửa hàng, tracks, AAB/release, chính sách, đánh giá, Android vitals và dữ liệu hiệu suất phân phối. **Store listing** chỉ là một phần; nhiều điều kiện khác phải được hoàn tất trước khi app tới người dùng.

| Thành phần | Vai trò | Không bảo đảm |
| --- | --- | --- |
| **Developer account** | Danh tính chủ tài khoản/đơn vị phát hành, quyền truy cập, khai báo xác minh | Không thay quyền với code repository |
| **App record** | Hồ sơ Study Notes trong Console gắn loại app và package identity | Chưa có APK/AAB đã kiểm |
| **Main store listing** | Tên, mô tả, icon, screenshot, video | Không chứng minh app thực chạy như quảng cáo |
| **App content** | Privacy, ads, Data safety, target audience, review access, rating | Không thay bảo mật backend |
| **Release tracks** | Internal/closed/open/production | Không bảo đảm mọi tài khoản được mở production |
| **Play App Signing** | Quản lý việc ký APK gửi người dùng | Không sửa lỗi signing/identity OAuth |
| **Android vitals** | Theo dõi stability/performance khi có dữ liệu | Không thay test trước release |
| **Publishing overview** | Theo dõi thay đổi cần gửi review, trạng thái xuất bản | Save metadata không tự xuất bản |
| **Policy status** | Thông báo và vấn đề policy/restrictions | Không có cảnh báo lúc này không đồng nghĩa tuân thủ mọi luật vĩnh viễn |

### “Có hồ sơ” khác “đã phát hành”

~~~text
DRAFT APP
  ↓ tạo record + store listing + declarations
READY TO PREPARE RELEASE
  ↓ upload AAB + chọn track + hoàn tất policy/setup
CHANGES READY FOR REVIEW / UNDER REVIEW
  ↓ được duyệt, tùy publishing controls
APPROVED / READY TO PUBLISH
  ↓ publish hoặc managed publishing action
PUBLISHED TO SELECTED TRACK/COUNTRIES
~~~

Tên nhãn/đường dẫn UI có thể đổi theo Console và trạng thái app. **Đừng coi một flowchart là thuật toán trạng thái chính thức**: một app đã xuất bản có thể tiếp tục có bản update đang review; store listing update cũng có thể qua review riêng và thời điểm hiển thị có độ trễ.

## 4. Chuẩn bị tài khoản nhà phát triển và quyền thao tác

Trước khi chọn **Create app**, người chịu trách nhiệm cần có một Google Play developer account được xác minh và được phép phát hành. Việc tạo tài khoản developer **khác** đăng nhập Google thường. Trong doanh nghiệp cần rõ **chủ pháp lý**, quyền quản trị và ai được phép ký/gửi bản production.

### Những việc phải xác minh ở cấp tài khoản

- Đúng **loại tài khoản** personal/organization theo pháp nhân thực tế và điều kiện xác minh.
- Developer profile, contact details, thông tin xác minh người/tổ chức, website nếu được yêu cầu đã hoàn tất.
- Người thực hiện có quyền **tạo app, xem App content, chỉnh store listing, tạo release** phù hợp.
- Email hỗ trợ và email pháp lý/nhà phát triển đang hoạt động, có người xử lý khi Google Play liên hệ.
- Chính sách phân quyền: không dùng một tài khoản admin chia sẻ mật khẩu cho cả nhóm; cấp quyền theo vai trò trong Console.
- Release job/upload key và Play Console API access, nếu dùng, cần bảo vệ bằng nguyên tắc **least privilege**.
- Nếu tài khoản **personal** được tạo sau **13/11/2023**, xem yêu cầu thử nghiệm closed test để xin production access (mục 19), không suy áp dụng chung cho mọi tài khoản organization.

### Chọn giá và thông tin business có hậu quả lâu dài

Theo flow tạo app của Play Console, chủ app lựa chọn **App/Game**, **Free/Paid**, mặc định ngôn ngữ, email, các declarations/điều khoản. **Việc chọn Free/Paid cần được quyết định cẩn thận**: khả năng thay đổi kiểu định giá của cùng app đã phát hành chịu ràng buộc Google Play, không phải tên marketing tùy ý. Bài fixture chọn **Free**, không sử dụng Google Play Billing, để tách bài store setup khỏi bài monetization.

Không tạo thêm một app record với package khác chỉ vì muốn đổi Store listing text. **Tên hiển thị có thể đổi trong giới hạn policy; package name/app identity là yếu tố cập nhật hệ thống**, có thể khó hoặc không thể chuyển trên cùng listing sau phân phối.

## 5. Tạo app record: đi đúng thứ tự, không nhầm app name với package

Theo [Create and set up your app](https://support.google.com/googleplay/android-developer/answer/9859152), quy trình có thể gồm:

1. Mở **Play Console** bằng tài khoản đã có quyền → **Create app**.
2. Nhập **App name** ban đầu, ví dụ **Study Notes**. Đây là tên xuất hiện trên Google Play; có thể chỉnh theo chính sách metadata.
3. Nhập **package name** khi Console yêu cầu hoặc xác lập ở lần upload bundle tùy giao diện; mục tiêu phải là **`com.example.studynotes`** khớp `applicationId` của `productionRelease`.
4. Chọn **default language = Vietnamese (vi)**; chọn **App**, không phải Game.
5. Chọn **Free** cho fixture này; không tự đánh dấu Paid khi app chưa thiết lập giao dịch.
6. Nhập **developer contact email** có thể nhận thư thực tế.
7. Đọc/xác nhận các declarations và điều khoản phù hợp (developer policies, export laws, Play App Signing khi hiển thị).
8. Bấm **Create app**, sau đó trở lại **Dashboard** để xem danh sách setup items cần hoàn thành.

Các mục/cách hiển thị trong flow có thể khác theo loại tài khoản/đợt thay đổi UI; **Dashboard trong app record đang thao tác là source of truth** về những phần còn thiếu.

### Đối chiếu với Gradle

~~~kotlin
// app/build.gradle.kts — ví dụ nhận diện artifact.
android {
    namespace = "com.example.studynotes"
    defaultConfig {
        applicationId = "com.example.studynotes"
        versionCode = 100
        versionName = "1.0.0"
        // targetSdk = 36 hoặc lớn hơn theo chính sách tại ngày nộp
        // và compatibility tests của dự án.
    }
}
~~~

`namespace` xác định package nguồn tạo `R` và `BuildConfig` trong Android Gradle Plugin; `applicationId` là danh tính app khi cài/Play listing. **Không dùng package `com.example.studynotes.sandbox` hoặc suffix `.debug` cho listing production.** Nếu backend OAuth/App Links dựa vào cert, cần kiểm **Play app signing certificate**, có thể khác **upload certificate** dùng để ký AAB.

### Điều phải làm trước khi app đã có user

Đặt đúng application ID và chiến lược ký từ đầu. Sau khi người dùng cài `com.example.studynotes`, thay applicationId tạo **app khác** với data directory riêng; không thể coi là update tự nhiên. Dữ liệu Room/outbox có thể không được chuyển theo dự định. Thay tên hiển thị Store listing khác hoàn toàn với thay package identity.

## 6. Main store listing và giới hạn ký tự

Vào **Grow users → Store presence → Main store listing / Store listings** (tên menu có thể thay theo UI). Các trường quan trọng:

| Trường | Giới hạn được Play công bố | Mục đích |
| --- | ---: | --- |
| **App name** | **30 ký tự** | Tên hiện trên Google Play |
| **Short description** | **80 ký tự** | Một câu nêu giá trị chính |
| **Full description** | **4.000 ký tự** | Giải thích tính năng, cách dùng và giới hạn đúng thực tế |

Giới hạn áp dụng cho ký tự full-width và half-width theo Play Console. App name trong Store listing **không** đồng nghĩa `android:label` của icon launcher; nên giữ nhận diện nhất quán để người dùng không thấy hai sản phẩm khác tên. <https://support.google.com/googleplay/android-developer/answer/9859152>

### Bản nháp listing tiếng Việt cho fixture Study Notes

**Tên ứng dụng:** Study Notes

**Mô tả ngắn đề xuất:**

> “Ghi chú dễ dàng khi offline, đồng bộ khi có kết nối mạng”

**Mô tả đầy đủ đề xuất:**

> “Study Notes giúp bạn viết, sắp xếp và đọc ghi chú ngay trên điện thoại, kể cả khi chưa có Internet.
>
> **Ghi chú ngay khi ngoại tuyến:** Tạo và chỉnh sửa nội dung; các thay đổi được lưu cục bộ để bạn tiếp tục công việc.
>
> **Đọc và tìm lại nội dung:** Xem danh sách ghi chú, mở từng ghi chú và tiếp tục chỉnh sửa.
>
> **Đồng bộ khi có kết nối:** Nếu đăng nhập và bật tính năng đồng bộ, ứng dụng gửi những thay đổi đang chờ tới tài khoản của bạn khi mạng và điều kiện hệ thống cho phép. Việc đồng bộ không phải lúc nào cũng diễn ra ngay.
>
> **Kiểm soát tài khoản và dữ liệu:** Xem chính sách quyền riêng tư và cách yêu cầu xóa tài khoản trong phần cài đặt ứng dụng.
>
> Việc tạo và xem ghi chú có thể hoạt động ngoại tuyến; chức năng đăng nhập và đồng bộ cần kết nối Internet.”

**Đây là bản nháp cho bài tập**, không phải khẳng định app bất kỳ đã có tính năng “tìm kiếm”: chỉ giữ dòng tìm kiếm nếu **đã có UI/logic tìm kiếm trong build thực**. Nếu Study Notes chỉ có list/detail chứ chưa search, chỉnh thành “Xem lại nội dung ghi chú đã lưu” để tránh quảng bá sai. Cụm “đồng bộ khi có kết nối” cần chính sách retry chính xác; không nói “đồng bộ tức thì trên mọi thiết bị” khi WorkManager có thể trì hoãn.

### Viết metadata có trách nhiệm

- Bắt đầu bằng **lợi ích thực**: offline notes, danh sách, chỉnh sửa và sync có điều kiện.
- Không nhồi lặp từ khóa “notes, note, best note, top #1” hoặc khoe hạng, tải xuống không chứng minh.
- Không ghi **“Miễn phí vĩnh viễn”** khi điều khoản monetization chưa được xác nhận, và tránh nội dung kêu gọi “Cài ngay”.
- Không mô tả app có **end-to-end encryption** nếu backend thực có thể đọc plaintext và không có cơ chế E2EE tương ứng.
- Không dùng ảnh chụp/số liệu chứ danh tính tài khoản thật.
- Nếu có thay đổi chức năng lớn, cập nhật listing và ảnh để người dùng không bị hiểu sai.
- Nếu thêm ads/Billing, cần cập nhật mô tả/khai báo và đúng các chính sách liên quan, không chỉ thêm SDK.

## 7. Danh sách tài sản cửa hàng và thông số hình ảnh

Một listing Play không chỉ cần text. Theo [Play preview assets](https://support.google.com/googleplay/android-developer/answer/9866151), bản cho **Android phone app** trong bài có các tài sản quan trọng:

| Asset | Yêu cầu/thông số | Ví dụ nội dung Study Notes |
| --- | --- | --- |
| **Store app icon** | **512 × 512 px**, PNG 32-bit có alpha, tối đa **1.024 KB** | Biểu tượng ghi chú không chứa text “#1” |
| **Feature graphic** | **1.024 × 500 px**, JPEG hoặc PNG 24-bit **không alpha** | Hình minh họa tổ chức note và offline |
| **Phone screenshots** | **2–8 ảnh**, PNG/JPEG, tối đa **8 MB/ảnh**, mỗi cạnh **320–3.840 px** | Danh sách, detail, trạng thái đang chờ đồng bộ |
| **Preview video** | **Tùy chọn** cho ca phone thông thường; YouTube URL theo quy định | Demo app thật với dữ liệu giả |
| **Tablet/Chromebook/foldable assets** | Điều kiện và số ảnh riêng theo thiết bị nếu target/phân phối tương ứng | Layout 2-pane nếu app đã hỗ trợ |
| **Alt text** | Khuyến nghị nội dung mô tả ngắn hữu ích (tài liệu gợi ý ≤140 ký tự với nhiều graphic) | “Danh sách ghi chú trong Study Notes” |

**Không nhầm Store icon với adaptive launcher icon**: store icon là asset riêng trên listing; launcher icon nằm trong APK/AAB/resources. Nên cùng brand visual nhưng không cần cùng file kích thước.

### Bộ ảnh gợi ý thực tế

- **Danh sách ghi chú:** 500 note dữ liệu giả, tên trung tính, icon và typography rõ; không có tên/email thật.
- **Màn chi tiết:** “Room và Flow” — “Ghi chú phiên bản thử nghiệm”, không có dữ liệu cá nhân.
- **Soạn thảo khi offline:** UI hiện nội dung và thông điệp “Đã lưu cục bộ”.
- **Trạng thái sync:** Thông báo “Đang chờ đồng bộ”, không tự chụp “Đã đồng bộ” khi R5 chưa ACK.
- **Màn cài đặt tài khoản:** Có đường truy cập chính sách/xóa tài khoản nếu tính năng thực sự có.

Chụp **giao diện app thật** từ build gần với bản phát hành, trên màn hình phù hợp. Dùng fake notes, trạng thái nhất quán; **không tạo ảnh quảng cáo tính năng chưa chạy** bằng cách chỉnh sửa UI screenshot để thêm nút không tồn tại. Xem cả màu nền/foreground, clipping, font scale và nội dung trong các ngôn ngữ khác nhau.

### Mẫu chuẩn bị ảnh

~~~text
ASSET INVENTORY — Study Notes / vi
  store-icon.png
    512 x 512 px; PNG 32-bit alpha; <=1024 KB
  feature-graphic.png
    1024 x 500 px; PNG 24-bit; no alpha
  phone-list.png
    phone portrait; PNG/JPEG, 320..3840 px per side
  phone-detail.png
    phone portrait; same device family
  phone-offline-save.png
    no real personal notes/contacts/tokens
  phone-sync-pending.png
    state must match WorkManager/Room fixture

QA:
  Icon matches launcher brand (not necessarily same asset).
  Each screenshot matches actual app behavior.
  No ads/ratings/ranking/reviews falsely overlaid.
  No third-party copyrighted art without permission.
  Alt text/localizations reviewed for accessibility.
~~~

**Không viết “phải chụp đủ 5 ảnh”**: yêu cầu cơ bản cho phone là **2–8**; 5 chỉ là một bộ đề xuất để thể hiện các hành trình. Nếu app phân phối Android TV/Automotive/Wear OS/XR, cần đọc yêu cầu asset **riêng cho form factor đó**, không suy từ bảng phone.

## 8. Địa phương hóa listing: ngôn ngữ mặc định và nội dung theo thị trường

Study Notes chọn **tiếng Việt (vi)** làm ngôn ngữ mặc định khi tạo app. Sau đó đội có thể thêm **English (United States) – en-US** nếu ứng dụng thực sự hỗ trợ người dùng tiếng Anh. Listing đa ngôn ngữ không đơn giản là chạy dịch máy một lần rồi bỏ mặc:

- **App name** và description phải tự nhiên trong ngôn ngữ tương ứng, không nhồi tên khóa học hoặc keyword lặp.
- Nếu screenshot có text Việt, cần xem có nên tạo **screenshots riêng cho locale tiếng Anh** để không làm người dùng hiểu sai giao diện.
- UI language mà app hỗ trợ cần khớp: có một listing tiếng Anh không chứng minh mọi string trong app đã localized.
- Privacy policy/support/account deletion phải người dùng mục tiêu đọc hiểu; xử lý ngôn ngữ trong web link theo thị trường.
- Nếu chỉ hỗ trợ một locale ở bản đầu, vẫn có thể thiết lập listing trung thực rồi thêm locale sau; không khẳng định mọi ngôn ngữ đều được hỗ trợ.

### Bảng đối chiếu vi/en ví dụ

| Trường | `vi` | `en-US` |
| --- | --- | --- |
| App name | Study Notes | Study Notes |
| Short description | Ghi chú dễ dàng khi offline, đồng bộ khi có kết nối mạng | Take notes offline and sync when connected |
| Core description | Viết, đọc, chỉnh sửa ghi chú đã lưu cục bộ | Write, read, and edit locally saved notes |
| Offline statement | Lưu cục bộ không yêu cầu Internet | Local saving works without an internet connection |
| Sync statement | Đồng bộ cần kết nối và có thể chờ tác vụ nền | Sync requires connectivity and may be deferred |
| Support | Hướng dẫn/tài khoản/xóa dữ liệu bằng tiếng Việt | English support/deletion instructions if offered |

**Không dịch máy thông điệp chính sách theo cách làm sai thuật ngữ** “offline”, “synced”, “saved locally” hoặc quyền xóa dữ liệu. Với ứng dụng offline-first, “Ghi chú được lưu cục bộ” và “Ghi chú đã đồng bộ” là **hai trạng thái khác nhau** trong cả UI lẫn listing.

### Main listing, custom listing và nhóm người dùng

Trong Play Console có thể có **Main store listing** và các phương án **custom store listings** tùy khả năng tài khoản/chính sách. Custom listing có thể phục vụ thị trường, URL, chiến dịch hoặc nhóm người dùng; không tự tạo khả năng khác trong app. Ví dụ một trang quảng bá nhấn mạnh offline cho thị trường có mạng yếu **vẫn phải** phản ánh code hiện tại, không được nói “không bao giờ dùng Internet” nếu cloud sync đang hoạt động.

**Đừng nhầm test tracks với custom listings:** internal/closed/production dùng để chọn **ai nhận binary nào**; store listings chủ yếu là nội dung người dùng nhìn thấy trên Google Play. Theo tài liệu, store listing assets có thể được dùng giữa nhiều tracks; đổi screenshot không đồng nghĩa đổi AAB đang chạy trên thiết bị tester.

## 9. Store settings: category, tags, contact details và phạm vi phân phối

### Category và tags

Đối với Study Notes, lựa chọn có cơ sở là:

~~~text
App type: App
Category: Productivity
Tags: chọn theo chức năng thực có trong menu Play Console
Default language: Vietnamese
Free/Paid: Free (theo fixture)
~~~

**Productivity** phù hợp vì ứng dụng tập trung ghi và quản lý ghi chú. Không chọn **Education/Finance/Health** chỉ để tìm lượng tìm kiếm lớn hơn nếu chức năng không thuộc danh mục đó. Tags cũng phải phản ánh trải nghiệm thực; Play Console kiểm danh sách tag được hỗ trợ theo ngành/locale.

### Thông tin liên hệ

| Trường | Ví dụ trong bài | Điều cần xác minh |
| --- | --- | --- |
| **Contact email** | `support@studynotes.example` | **Bắt buộc**, hòm thư có người nhận/xử lý |
| Website | `https://studynotes.example/` | Được khuyến nghị nếu có, hoạt động và đáng tin |
| Phone | Không khai trong fixture nếu không cung cấp | Tùy điều kiện Play Console và chính sách tương ứng |
| Privacy policy URL | `https://studynotes.example/privacy` | **Phải có trang công khai hợp lệ** |
| Account deletion URL | `https://studynotes.example/delete-account` | **Phải cho người dùng yêu cầu xóa** nếu app tạo account |
| Developer name/address | Theo hồ sơ pháp nhân/xác minh | Không dùng địa chỉ giả trong account thật |

Email liên hệ trong listing là **công khai** cho người dùng. Không lấy email nội bộ của một cá nhân/nhân viên vô tình làm điểm hỗ trợ chính thức rồi khi nghỉ việc không ai nhận thư. Các yêu cầu hiển thị **địa chỉ/cách liên hệ developer** phụ thuộc loại account/quy định thị trường; kiểm account-level compliance khi đưa vào từng quốc gia.

### Quốc gia, khu vực và đường phát hành

Chọn quốc gia/khu vực phân phối là quyết định **khác** chọn default language và different from where tester lives. App tiếng Việt **có thể** xuất hiện tại nhiều thị trường nếu nhóm có thể hỗ trợ điều khoản/chính sách ở các nơi đó, nhưng không nên chọn “toàn thế giới” mặc định nếu backend, quyền riêng tư, hỗ trợ và các nghĩa vụ pháp lý chưa sẵn.

Kiểm:

1. App có được phép phân phối trong mỗi quốc gia theo chính sách/dịch vụ? 
2. Người dùng ở vùng đó có thể đăng nhập/nhận OTP và truy cập `https://api.studynotes.example/` không?
3. Privacy policy và support đáp ứng ngôn ngữ/đối tượng?
4. Chính sách dữ liệu/khu vực lưu dữ liệu/backend đúng với mô tả?
5. Có giới hạn thiết bị/form factor cần công bố rõ không?
6. Nếu sản phẩm có paid items/Subscriptions sau này, hệ thống thanh toán, thuế và pricing country availability phải được cấu hình riêng.

## 10. App content không phải biểu mẫu marketing

Đường vào thường được gọi **Policy and programs → App content** hoặc thấy từ Dashboard “Set up your app”. Đây là nơi đội khai thông tin phục vụ **đánh giá chính sách và pháp lý**, không phải một chỗ viết lại mô tả ngắn để bán hàng.

| Mục | Với Study Notes fixture | Vì sao |
| --- | --- | --- |
| Privacy policy | **Có** URL công khai/đúng | Có email, ghi chú và sync |
| Data safety | **Khai đúng** email/notes/SDK transfers | Có data truyền off-device |
| Ads | **No** vì fixture không có ads | Đổi nếu thêm ad SDK/ads |
| App access/Sign-in details | **Cung cấp demo access** | Màn note bị khóa sau login |
| Target audience | **Người trưởng thành** theo fixture | Không tự khai cho trẻ em nếu không thiết kế cho họ |
| Content rating | Trả bảng hỏi trung thực | Xếp hạng dựa trên nội dung/interaction thực |
| Account deletion | Đường in-app + external web URL | App cho tạo account |
| Permissions declarations | Chỉ mục nào hiện ra theo permissions/tính năng | Không khai “không dùng” nếu manifest còn permission |
| Data deletion questions | Trả theo retention/xóa dữ liệu thật | Liên quan Data safety |
| Financial/health/government/News/AI declarations | **Theo tính năng và yêu cầu Play mới nhất nếu có** | Không đánh dấu đại khi không thuộc sản phẩm |
| Families policy | Không thuộc target trong fixture | Nếu chọn trẻ em, phải đánh giá toàn bộ policy liên quan |

Không phải mọi app đều nhìn thấy cùng danh sách cards trong Console; Play có thể yêu cầu declarations mới theo SDK, target audience, API, permissions và ngành ứng dụng. **Tất cả cards hiển thị là source of truth cho một submission cụ thể**, và một màn “Complete” không xóa trách nhiệm đảm bảo đáp án luôn đúng sau khi app cập nhật.

### Trình tự nên làm

~~~mermaid
flowchart TD
    A["Chốt code/SDKs và backend thật"] --> B["Lập data inventory, permissions inventory"]
    B --> C["Đăng privacy policy, tạo deletion web route"]
    C --> D["App content: Data safety + delete + ads"]
    D --> E["Rating, audience, app access và declarations"]
    E --> F["Store listing copy/graphics khớp chức năng"]
    F --> G{"Review nội bộ thấy mâu thuẫn?"}
    G -->|Có| H["Sửa chức năng/tài liệu/declarations"]
    H --> B
    G -->|Không| I["Chọn testing track, upload AAB, gửi review"]
~~~

### Một lỗi phổ biến: nhìn library nhưng không thấy hành vi runtime

App dùng AndroidX Room và WorkManager để lưu/sync dữ liệu, nhưng phần **Data safety** không được quyết định bằng việc “Room là local” hay “WorkManager là background”. Phải phân tích **đường truyền dữ liệu thực** của Retrofit/HTTP/SDK. Một lệnh R5 ở Room PENDING chưa rời thiết bị, nhưng chức năng sync được triển khai để gửi khi có mạng; bộ khai báo cho **bản phát hành** phải phản ánh việc thu thập khi chức năng được dùng.

## 11. Lập bảng dữ liệu trước khi điền Data safety

Google Play định nghĩa “collected” theo hướng dẫn là **dữ liệu được truyền ra khỏi thiết bị** (có các quy tắc/ngoại lệ cụ thể). Không chỉ backend của bạn: **SDK analytics, crash reporting, authentication, ads, WebView app-controlled** có thể truyền dữ liệu. Ngược lại một note chỉ nằm trong Room, chưa bao giờ ra khỏi thiết bị và không bị SDK nào gửi đi, không thể mặc định coi là “đã chuyển lên cloud”. <https://support.google.com/googleplay/android-developer/answer/10787469>

### Data inventory cho fixture Study Notes

| Dữ liệu | Tạo/đọc ở đâu | Có truyền khỏi thiết bị? | Cần xét trong Data safety |
| --- | --- | --- | --- |
| Email đăng nhập | Form/identity backend | **Có** | Personal info/email, auth purpose, retention |
| Account/user ID | Backend/session | **Có**, khi gọi API | User IDs/identifiers tùy taxonomy |
| Title/content note | Room + sync API | **Có khi sync**, user có thể offline | Files/docs hoặc app activity/other user content theo taxonomy hiện tại; kiểm loại chính xác |
| Note edit timestamps | Room/outbox/backend | **Có khi sync** | Metadata user content/app activity tùy use |
| WorkManager operationId/R5 | Room + API retry | **Có khi gửi** | Identifier gắn dữ liệu/account, đánh giá theo taxonomy |
| Crash diagnostics (nếu dùng SDK) | SDK | **Tùy SDK cấu hình thực** | Crash logs/diagnostics/device IDs nếu SDK gửi |
| Analytics events (nếu dùng SDK) | SDK | **Tùy SDK thực** | App interactions/analytics and identifiers |
| Device location | Không dùng trong fixture | **Không** | Không khai có Location nếu code/SDK thật không thu |
| Camera/microphone | Không dùng trong fixture | **Không** | Không khai có ảnh/audio nếu không truy cập/thu |
| Content qua Android Clipboard | Chỉ in-app nếu tính năng có | Tùy app | Kiểm tính năng/sync chứ không suy từ permission |
| User-provided screenshots trên Play | Tài sản marketing do team tạo | Không là SDK collection | Kiểm privacy/metadata, không nằm trong Data safety như user telemetry |

**Phân loại user-generated note contents:** Taxonomy Play Console có các loại cụ thể (ví dụ `Files and docs`, `Other user-generated content` tùy nội dung/định dạng), không thể kết luận tự động loại nào **chỉ từ chữ “ghi chú”**. Phải đọc bảng loại dữ liệu trong Form và xác minh với SDK/backend thực; không chọn sai type để bảng trông ít dữ liệu.

### Ma trận nguồn SDK bắt buộc kiểm

~~~text
RELEASE DATA INVENTORY
- APK/AAB production libraries from Gradle dependency graph
- Auth SDK / login method
- Retrofit / OkHttp and backend request models
- Room entity, outbox, WorkManager Worker payload
- Crash/analytics SDK initializers (if present)
- Ads SDK (fixture says absent; verify code)
- Network SDK/device identifiers/telemetry
- Embedded WebViews controlled by app, if any
- Feature flags and remote config
- Account deletion/retention service
- Permissions in final merged manifest

For each off-device data type:
  collected? shared? purpose? optional/required?
  encrypted in transit? storage/retention?
  can user request deletion?
  transmitted by which SDK/controller?
~~~

### Offline ≠ “không thu thập dữ liệu”

Khi người dùng mở note offline, Room có thể đọc mà không truyền mạng. Khi họ có mạng, `NotesSyncWorker` gửi outbox R5 tới server. **Đáp án Data safety phải phản ánh cả kịch bản sync**, không chỉ ảnh chụp network monitor lúc đang ở airplane mode. Nếu sync là tùy chọn và người dùng có thể dùng toàn bộ chức năng local mà không đăng nhập, Form có khái niệm optional collection; vẫn cần khai đúng logic “optional” và cách người dùng điều khiển, thay vì trả No Collection cho cả app.

## 12. Cách trả lời Data safety mà không suy đoán

**Data safety** là tờ khai cấp ứng dụng do developer chịu trách nhiệm, được hiển thị một phần trên Play Store. Play yêu cầu khai cả dữ liệu thu thập/chia sẻ qua SDK của bên thứ ba. Không nên trả lời dựa vào tên thư viện, tên loại app hoặc cảm giác “chúng tôi không bán dữ liệu”.

### Khung câu hỏi kiểm trước khi nhập Form

1. **Data type**: email? user ID? note content? diagnostic/device identifiers? loại nào theo taxonomy của Play?
2. **Collected?** Dữ liệu có được truyền từ thiết bị ra backend/SDK không? Đường nào, khi nào?
3. **Shared?** Có chuyển tới bên thứ ba vì mục đích của họ không? Kiểm chính xác **ngoại lệ của Play** với service providers, user-initiated sharing, legal compliance; không tự đánh đồng mọi HTTP request với “shared”.
4. **Purpose:** account management, app functionality, analytics, fraud prevention, personalization… chọn đúng từng loại.
5. **Required or optional:** Người dùng có lựa chọn dùng chức năng mà không gửi data đó không? “Có thể tắt network của điện thoại” không tự động làm collection là optional theo Play.
6. **Encryption in transit:** Có truyền dữ liệu qua kênh được mã hóa cho **tất cả** dữ liệu/SDK mà Form yêu cầu không? Chỉ một API dùng HTTPS chưa đủ nếu một SDK khác dùng HTTP.
7. **Data deletion:** Có hỗ trợ yêu cầu xóa dữ liệu tài khoản? Cơ chế retention và exceptions là gì?
8. **Ephemeral processing/other exceptions:** Chỉ áp dụng nếu thỏa định nghĩa chính thức, có bằng chứng kỹ thuật.
9. **Data linking:** Data có gắn tài khoản hay định danh không, theo tiêu chí form?
10. **Version sensitivity:** Tính năng/SDK của **AAB sắp nộp** có làm đáp án thay đổi không?

### Ví dụ ba tuyên bố cần tránh

| Tuyên bố sai | Tại sao sai | Cách sửa |
| --- | --- | --- |
| “Không thu thập dữ liệu vì Room lưu cục bộ” | WorkManager gửi email/account/notes lên backend | Khai các data types truyền đi |
| “Dữ liệu được mã hóa trong quá trình truyền” chỉ vì Retrofit base URL HTTPS | Analytics/crash SDK có thể truyền riêng | Audit toàn bộ network paths/SDKs |
| “Không chia sẻ dữ liệu vì dùng dịch vụ bên thứ ba” | Phải xét định nghĩa sharing và ngoại lệ service provider riêng | Xem agreement, SDK behavior, Form hướng dẫn |

**Kết quả Data safety không thể suy ra đầy đủ từ bài mô tả sản phẩm.** Với Study Notes fixture, ta biết **email và note sync ra backend**, nên không được khai No Collection. Nhưng lựa chọn cụ thể của từng taxonomy/Sharing/Optional/Encryption **phải được đội kiểm theo implementation hiện hành** trước khi bấm Save và gửi review.

Tài liệu: [Provide information for Google Play's Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469).

## 13. Privacy policy và xóa tài khoản: nội dung phải hoạt động thật

Google Play yêu cầu ứng dụng có **privacy policy** truy cập bằng URL công khai, hoạt động, không bị geofence hay đăng nhập chặn; tài liệu policy nêu **không dùng PDF** và trang không được tùy ý chỉnh sửa bởi người xem. Chính sách phải định danh app hoặc developer đúng tên trên Store listing, mô tả **dữ liệu thu thập, mục đích, chia sẻ, bảo vệ, lưu giữ và xóa** theo hành vi thực. <https://support.google.com/googleplay/android-developer/answer/10144311>

**`https://studynotes.example/privacy` chỉ là placeholder trong bài, không thể gửi lên Google Play như một URL thật.**

### Mẫu cấu trúc privacy policy cần có

~~~text
STUDY NOTES — PRIVACY POLICY (dàn ý, không phải legal text đã phê duyệt)
1. Tên ứng dụng / developer / thông tin liên hệ
2. Dữ liệu do user nhập: email, note titles/bodies
3. Local storage: Room, bảo vệ thiết bị và backups
4. Cloud sync: khi nào gửi, backend nhận gì, đối tượng nhận
5. SDKs: crash/analytics nếu có, purpose và retention
6. Security in transit / at rest và giới hạn thực tế
7. User choices: optional features/consents nếu thực có
8. Xem, tải xuống, chỉnh sửa, yêu cầu xóa dữ liệu
9. Account deletion, deletion URL, các ngoại lệ lưu giữ hợp pháp
10. Thời hạn retention, contact và ngày cập nhật chính sách
11. Chính sách cho trẻ em nếu app hướng tới trẻ em
12. Điều khoản theo quốc gia nếu có
~~~

Dàn ý chỉ phục vụ học thuật, **không thay tư vấn pháp lý/kiểm chính sách** cho sản phẩm thật.

### Account deletion nếu app cho tạo account

Vì Study Notes cho người dùng **tạo tài khoản trong app**, chính sách yêu cầu người dùng có thể **khởi tạo yêu cầu xóa tài khoản và dữ liệu liên quan** qua:

- **Đường trong app dễ tìm:** ví dụ `Settings → Account → Delete account`, có thông báo hậu quả, xác thực lại khi cần nhưng không tạo trở ngại vô lý.
- **Đường web bên ngoài app:** URL functional `/delete-account`, cho phép request ngay cả khi đã uninstall app; link khai vào trường Data deletion của Play Console.
- **Thực thi backend:** xóa account và dữ liệu liên quan theo policy; chỉ giữ dữ liệu khi có căn cứ hợp pháp/kinh doanh phù hợp và **công khai rõ retention**.
- **Ứng xử local:** Room/outbox/session được dọn/khóa theo đúng identity và đồng bộ deletion, tránh gửi lệnh R5 của account đã bị xóa như thể còn quyền.

**Logout, disable account, freeze hoặc uninstall không phải là account deletion.** Nếu người dùng còn outbox R5 PENDING trong thiết bị, thao tác xóa account phải có thiết kế xử lý lệnh đó: hủy/không gửi theo contract, bảo đảm backend không tự hồi sinh account hay tạo ghi chú sau khi xóa. Đây là bài toán nghiệp vụ/thiết kế riêng, không thể giải bằng một checkbox trong Console.

### Khác biệt khi app không tạo account

Nếu một sản phẩm khác **chỉ lưu ghi chú local và không có account creation**, đường account deletion theo policy nêu có thể không áp dụng giống trường hợp Study Notes. **Vẫn phải hoàn tất Data deletion questions và privacy policy phù hợp**, không tự bỏ khai. Nếu app chỉ cho **login một account tạo bên ngoài**, kiểm chính xác cách Google Play áp dụng policy trên sản phẩm đó, không suy từ fixture này.

Nguồn: [Understanding app account deletion](https://support.google.com/googleplay/android-developer/answer/13327111) và [User data policy](https://support.google.com/googleplay/android-developer/answer/10144311).

## 14. Target audience, content rating và quảng cáo: ba câu hỏi độc lập

**Target audience** trả lời **ứng dụng hướng tới nhóm tuổi nào**, không đơn thuần là nhãn content rating. **Content rating** phản ánh tính chất nội dung/interaction theo bảng hỏi và hệ thống phân loại, không phải lời hứa “trẻ 13 tuổi có thể sử dụng an toàn”. **Ads declaration** cho biết app có quảng cáo hay không, không phải một mục chọn để cải thiện marketing.

### Chọn nhóm tuổi dựa trên sản phẩm thực

Study Notes fixture được thiết kế cho **người trưởng thành**, không có giao diện/hành trình cố ý hướng tới trẻ em:

~~~text
Target audience (fixture):
  Nhắm tới người lớn theo nhóm tuổi có trong Console.
  Không chủ động thiết kế/market cho trẻ em.

Content rating:
  Trả bảng hỏi về nội dung thật, các tính năng tương tác,
  nội dung do user tạo và liệu có chia sẻ với người khác.

Ads:
  No (fixture không có quảng cáo/Ad SDK).
~~~

**Không có nghĩa app lưu ghi chú thì luôn được xếp “Everyone”.** Một tính năng cho đăng tải ghi chú công khai, chat với người lạ hay chia sẻ media có thể ảnh hưởng content rating/child safety policy. Trong bài, ghi chú là **nội dung riêng của người dùng**, không có feed công khai; đó là thông tin cần trả trong rating questionnaire theo cách Play yêu cầu.

### Khi nào phải xem Families policy?

Nếu một phiên bản sản phẩm **cố ý nhắm tới trẻ em** hoặc chọn nhóm tuổi bao gồm trẻ em, cần đánh giá yêu cầu **Families Policy** về quảng cáo, SDK, dữ liệu trẻ em, nội dung và trải nghiệm. Không chọn tuổi “18+” để né trách nhiệm nếu sản phẩm/ảnh quảng bá/UX thực thu hút trẻ em. Ngược lại không chọn “3–5 tuổi” chỉ vì muốn thêm nhiều người dùng.

### Quảng cáo có thể xuất hiện gián tiếp

| Thành phần | Kết luận “Contains ads”? |
| --- | --- |
| Fixture không có quảng cáo, không dùng Ad SDK | Có cơ sở khai **No**, sau khi audit release artifact |
| App có AdMob/banner/interstitial | Thường **Yes**, không phụ thuộc ads có hiện ở lần test |
| SDK/đối tác hiển thị quảng cáo trong WebView hoặc phần app | Phải xét chính sách quảng cáo và điều kiện thực |
| Có nút “Nâng cấp phiên bản trả phí” | Không tự là quảng cáo trong nghĩa Play; kiểm quy định theo tình huống |
| Có liên kết bên ngoài đến website developer | Không mặc định là ads; đánh giá nội dung và commercial policy |

Đối với build đang khai No Ads, thêm Ad SDK ở bản update phải kích hoạt **re-review App content/Data safety**. Một app có ads ở region A nhưng không hiện trên region B **không được khai No dựa vào một lượt kiểm tại B**.

Nguồn: [Prepare app for review](https://support.google.com/googleplay/android-developer/answer/9859455), [Target audience and content](https://support.google.com/googleplay/android-developer/answer/9285070).

## 15. App access: người kiểm duyệt có thực sự đọc được note?

Trong Study Notes, phần lớn tính năng nằm **sau đăng nhập**. Play reviewer không thể tự đoán một email test, nhận mã OTP cá nhân hoặc khôi phục password đã hết hạn. Khi app cần login, phải khai **Sign-in details/App access** đủ để reviewer truy cập **các tính năng cần đánh giá**.

### Checklist tài khoản review

| Cần có | Cách làm trong fixture |
| --- | --- |
| Account test riêng | Tạo một account demo trên production/test environment có thể truy cập |
| Email/password hoặc phương thức login | Cung cấp qua **trường bảo mật trong Play Console**, không qua listing public |
| Điều kiện 2FA/MFA | Dùng tài khoản reviewer có cơ chế hợp lệ và **không đòi OTP một lần gửi đến điện thoại cá nhân** |
| Nội dung sẵn để kiểm | Có note-17 với data giả, không có thông tin thật |
| Đăng nhập lại | Credential ổn định, không hết hạn giữa review |
| Region/device access | Hoạt động từ khu vực reviewer/thiết bị tương ứng |
| Hướng dẫn tiếng Anh | Play yêu cầu sign-in instructions bằng **English**; có thể bổ sung tiếng Việt nếu cần |
| Màn cần đi tới | “Sign in → Notes → Open note-17 → Edit → Save offline” |
| Định danh backend | Reviewer access đúng **app production** tương ứng AAB; không trỏ nhầm sandbox |
| Paywall/Subscriptions (nếu có) | Có đường truy cập thử các tính năng bị khóa đúng policy |

**Không đặt mật khẩu demo trong bài Markdown/README public hoặc screenshot.** Đưa credential thực qua trường App access của Console; trong tài liệu học tập chỉ mô tả **các loại thông tin phải cấp**. Tài khoản demo cần được phép tạo/khôi phục; đừng cho reviewer đăng nhập account thật của người dùng hoặc account admin backend.

### Mẫu hướng dẫn reviewer (không chứa credentials)

~~~text
REVIEWER ACCESS — Study Notes
1. Install the release under review.
2. Select "Sign in".
3. Use the demo credentials supplied securely
   in the Play Console Sign-in details fields.
4. Open the "Notes" list.
5. Tap "Room và Flow" (demo note-17).
6. Edit the title/content and tap Save.
7. Disable network to verify local note editing;
   the screen should say "Saved locally".
8. Re-enable network and allow background sync
   to process when constraints permit.
9. The demo account contains synthetic data only.
10. There is no production purchase or paywall in this build.
~~~

**Hướng dẫn là tiếng Anh** để reviewer có thể làm theo dù listing default tiếng Việt. Nếu app có PIN/biometrics hoặc bảo mật không hỗ trợ reviewer, phải đưa cách truy cập hợp lệ đã được phê duyệt, không mở một backdoor công khai trong production chỉ để thông qua review.

### Mọi đường đăng nhập phải usable

- Kiểm demo credentials từ **một thiết bị sạch, session mới**, không chỉ máy dev đã giữ refresh token.
- Hạn chế rate limit/captcha của test account để không vô tình chặn reviewer, nhưng không tắt các kiểm soát bảo mật cho người dùng thường.
- Nếu đăng nhập qua Google/Facebook, cung cấp accounts + instructions tương ứng.
- Nếu app cung cấp nội dung chỉ cho tổ chức/địa phương, cần hướng dẫn/demo path mà reviewer có thể truy cập.
- Nếu app không cần sign-in để xem nội dung nhưng cần sign-in để sync, reviewer vẫn phải có cách xem tính năng sync khi khai review access.
- Nếu backend production chưa hoạt động, **không** gửi review với một login flow không thể hoàn tất.

Nguồn: [Requirements for providing sign-in details for review](https://support.google.com/googleplay/android-developer/answer/15748846).

## 16. Permissions và các declarations có điều kiện

Khai “Study Notes chỉ dùng INTERNET” dựa vào những dòng code người viết nhớ được **không đủ**: Google Play review xét **manifest cuối** và hành vi thực, gồm permissions/dependencies có thể được AndroidManifest merger thêm.

### Bản kiểm bản phát hành

~~~text
FINAL PRODUCTION AAB / MERGED MANIFEST
- android.permission.INTERNET (app sync)
- Không có ACCESS_FINE_LOCATION/ACCESS_COARSE_LOCATION
  nếu app không dùng location.
- Không có CAMERA/RECORD_AUDIO nếu không có tính năng.
- Không có READ_SMS/READ_CALL_LOG nếu không có chức năng.
- Không đưa debug-only receiver/permission vào release.
- Không dùng all-files access chỉ vì ghi chú lưu bằng Room.
- Android 13+ notification permission chỉ khi
  thực sự dùng notification và policy phù hợp.
- WorkManager background behavior phù hợp targetSdk.
- Device IDs/SDK identifiers cần review Data safety.
~~~

Đây là **target của fixture**, không phải lệnh được chạy trên project thật. Tính năng đính kèm tệp/ảnh có thể dùng **Android Photo Picker hoặc Storage Access Framework** theo UX mà không cần truy cập toàn bộ thư viện ảnh; nếu mở rộng quyền phải đánh giá riêng Play Photos/Videos/All files policy.

### Tính năng nào dễ phát sinh biểu mẫu mới?

| Thay đổi tính năng | Hệ quả cần xem xét |
| --- | --- |
| Thêm location hoặc geofencing | Location permissions, background access, Data safety và rationale |
| Thêm file picker toàn bộ thiết bị | Scoped storage/All files access restriction |
| Thêm photos/videos access rộng | Photo/Video permissions policy, cân nhắc Photo Picker |
| Thêm SMS/Call Log | Restricted permissions/declaration và use-case eligibility |
| Thêm microphone/camera | Privacy/permission UX, Data safety và metadata |
| Thêm health/financial functionality | Declarations và các chính sách lĩnh vực tương ứng |
| Thêm AI content generation | Content/policy disclosures hoặc features tùy thay đổi Console |
| Thêm quảng cáo cá nhân hóa | Ads, consent, SDK data types, target age policy |
| Thêm đăng ký trả phí | Billing policy, app access/review và pricing |
| Thêm chia sẻ ghi chú công khai | User-generated content moderation và content rating |

**Không tự khai các permissions nhạy cảm vì “có thể sau này cần”.** Một release nên chỉ yêu cầu quyền cần cho feature đang phát hành. Nếu Console yêu cầu video/screenshot minh họa use-case với permission bị hạn chế, sử dụng đường upload/tài liệu Play chỉ định, không gắn thêm quyền tùy tiện để qua review.

Nguồn: [Declare permissions](https://support.google.com/googleplay/android-developer/answer/9214102) và [Google Play Developer Program Policy](https://play.google.com/about/developer-content-policy/).

## 17. Pricing, monetization và tính nhất quán của listing

Fixture Study Notes được tạo với lựa chọn **Free** và không có ads/in-app purchases. “Free” là trạng thái giá cài ứng dụng, **không tự chứng minh app không xử lý dữ liệu** hoặc mọi tính năng miễn phí vĩnh viễn. Nếu sau này có tính năng Premium, phải xem đúng quy tắc **Google Play Billing**, pricing/country availability, refund/purchase UX và account access.

### Ba quyết định khác nhau

| Quyết định | Ví dụ fixture | Nội dung phải khớp |
| --- | --- | --- |
| Giá cài đặt app | Free | Play Console app-level pricing |
| Có quảng cáo trong app | No | App content ads, SDKs, privacy |
| Có mua hàng trong app | No | Billing implementation, item/product availability |

**Đừng nhầm Free với “không có IAP”:** một app miễn phí có thể bán subscription/add-ons; phải khai và thể hiện điều đó khi sản phẩm thực làm vậy. Ngược lại không tự đưa giá hoặc lời hứa “mua một lần, dùng mãi” vào Store listing nếu chưa có business model và billing flow thật.

### Cấu hình theo thị trường và thiết bị

Nếu app có phân phối nhiều quốc gia, giá/currency, legal entity, language và các quyền truy cập thị trường có thể thay đổi. **Giá ứng dụng và doanh thu không phải thiết lập ở Main store listing text**; phần pricing/monetization có workflow riêng. Vì ca Study Notes chưa có Billing, bài không triển khai product IDs hoặc quy trình giao dịch — tránh tạo yêu cầu mới ngoài phạm vi đề bài.

## 18. AAB, package name, versionCode, target API và Play App Signing

Sau khi Store listing đúng, nhóm vẫn phải chuẩn bị **bản Android App Bundle production** phù hợp. Với app mới đưa lên Google Play, **AAB** là chuẩn phát hành; khi dùng **Play App Signing**, đội ký artifact upload bằng **upload key**, còn Play sử dụng **app signing key** ký APK phân phối đến người dùng.

### Preflight từ artifact phát hành

| Thuộc tính | Kỳ vọng của Study Notes |
| --- | --- |
| Build variant | `productionRelease` |
| Application ID | **`com.example.studynotes`** |
| VersionName/versionCode | **1.0.0 / 100** theo fixture |
| Target API cho phone mới tháng 12/2026 | **API 36+** theo chính sách đã tra |
| Upload format | AAB, không phải debug APK |
| Signature | Signed AAB với upload certificate đã đăng ký |
| Play App Signing | Đã cấu hình khi tạo bản phát hành đầu |
| Cleartext network | Không; dùng HTTPS đúng production |
| Account backend | Production test account/reviewer access |
| Room/WorkManager | Không crash, offline note local vẫn đọc/sửa |
| Data safety | Đáp án khớp SDKs/network actual release |
| Asset/listing | Nhất quán với tính năng trong AAB đã upload |

**Chính sách target API có thời hạn:** Theo [Play target API requirements](https://support.google.com/googleplay/android-developer/answer/11926878), từ **31/8/2026**, các **ứng dụng phone mới và bản cập nhật** cần target **Android 16/API 36+**, với ngoại lệ khác cho một số hệ sinh thái TV/Wear/Automotive/XR. **Không biến số 36 thành giá trị bất biến cho các năm sau**; khi phát hành ở kỳ chính sách khác, đọc Console Help và banner Policy status mới nhất. Nếu target được nâng, phải chạy compatibility tests với permission/background behavior thay đổi.

### Lệnh build minh họa — chưa thực thi

~~~bash
# POSIX:
./gradlew :app:bundleProductionRelease

# Windows:
gradlew.bat :app:bundleProductionRelease
~~~

Đây là lệnh gợi ý cho **module có flavors production/release**. Dự án không có flavors có thể có task khác; không suy từ tên file output ra appId. Trong Step 4 này **không chạy Gradle**, không ký AAB và không upload Play. Khi triển khai thật cần kiểm **merged manifest, package/version, ký, file hash**; Play review không tự sửa artifact bị sai endpoint hoặc signing identity.

### Dùng reviewer access để xác nhận chính app binary

Nên cài AAB qua một **Play testing track** để xem hành vi **Play-signed app**, nhất là login qua App Links/OAuth có thể ràng buộc **Play app signing certificate fingerprint**. Một local APK upload-signed có thể khác signing certificate của APK từ Play; **không dùng việc local APK đăng nhập được làm bằng chứng cho bản Play-signed**.

Nếu app đã có người dùng, quy trình tiếp theo phải giữ `applicationId`/signing lineage và tăng `versionCode`, kiểm Room migration/outbox khi cập nhật tại chỗ. Ca này là **app mới**, nhưng workflow xây listing nên tạo điều kiện để các bản update không phải đổi package.

## 19. Testing tracks và trường hợp tài khoản personal mới

Play Console hỗ trợ các đường kiểm thử/phát hành. Một tài khoản **organization** và một tài khoản **personal mới** có thể có điều kiện mở production khác nhau; **đừng suy rằng chỉ cần upload internal test là lập tức có nút Production**.

| Track | Mục đích | Với Study Notes |
| --- | --- | --- |
| **Internal testing** | Gửi nhanh bản cho nhóm tester tin cậy | Kiểm installer/login/Room/sync với test account |
| **Closed testing** | Nhóm tester được mời/opt-in | Kiểm nhiều thiết bị, UX, account deletion, reviewer paths |
| **Open testing** | Bản thử cho nhóm rộng hơn nếu được cho phép | Chỉ khi app/console đủ điều kiện |
| **Production** | Phát hành đến người dùng theo quốc gia/rollout | Chỉ sau gates và quyền production |
| **Pre-registration** | Tùy điều kiện tính năng/app | Không mặc định cần cho Study Notes |

### Quy định có điều kiện: 12 testers / 14 ngày

Theo [App testing requirements for new personal accounts](https://support.google.com/googleplay/android-developer/answer/14151465), với **tài khoản nhà phát triển dạng personal được tạo sau ngày 13/11/2023**, trước khi được quyền phát hành production, thường cần:

- Tổ chức **closed test** cho app.
- Có **ít nhất 12 testers** đã opt-in **liên tục ít nhất 14 ngày** khi nộp yêu cầu quyền production.
- Sau khi thỏa điều kiện, **Apply for production** trên Dashboard và trả lời các câu hỏi về app/việc test/độ sẵn sàng; **không có chuyện đủ 14 ngày là tự động Published**.

**Điều này không được áp dụng đồng loạt cho mọi tài khoản developer**; loại tài khoản và ngày tạo tài khoản quyết định. Trong bài **chưa cung cấp loại tài khoản của nhóm**, nên lời giải sẽ đưa **hai nhánh**: nếu personal mới thuộc phạm vi thì làm closed test và xin quyền; nếu organization/được miễn thì theo Dashboard/Console requirements thực, vẫn nên test trước khi release.

### 12 testers phải được tính đúng

- “Mời 12 email” **không đồng nghĩa** “12 người đã opt-in”.
- Một người rút khỏi closed test có thể làm điều kiện **liên tục** không còn đạt với người đó.
- **Internal testing không thay closed test** trong trường hợp chính sách yêu cầu.
- Có đủ opt-ins chưa có nghĩa team nhận được feedback; cần hướng dẫn tester dùng note offline, đăng nhập, đồng bộ, xóa account.
- **Production access** là quyết định riêng khi gửi đơn; không tự đặt `status=granted` trong tài liệu vì dashboard chưa xác nhận.

### Bản kế hoạch kiểm thử Study Notes

~~~text
Internal test:
  - Sign-in demo, note list/detail, offline Save.
  - Kiểm app signing, OAuth callback, device compatibility.
  - Crash, ANR, permission UX, privacy link, deletion URL.

Closed test (nếu cần hoặc tự nguyện):
  - Tester nhóm điện thoại RAM thấp và cấu hình phổ thông.
  - Tạo/sửa 500 notes, mất mạng, R5 PENDING.
  - Bật mạng, WorkManager retry idempotently, ACK đúng scope.
  - Góp ý ảnh/mô tả listing có đúng ứng dụng hay không.
  - Test data deletion trên account giả.
  - Ghi opt-in durations nếu tài khoản chịu yêu cầu 12/14.

Apply for production (chỉ khi điều kiện tài khoản yêu cầu):
  - Mô tả feedback, fixes, app readiness trung thực.
  - Không tự bịa testers/reviews, không dùng paid-fake installs.
~~~

## 20. Review, publishing overview và theo dõi trước/sau khi xuất bản

Nhập đủ nội dung không có nghĩa metadata/binary đã được **gửi để review**. Trong Play Console, các thay đổi có thể nằm ở **Publishing overview → Changes ready to send for review**, sau đó chuyển qua review, được duyệt và xuất bản tùy workflow. Nếu dùng **Managed publishing**, thời điểm phát hành sau approval có thể được kiểm soát bằng hành động publish riêng. Cần kiểm trạng thái thực tại thời điểm thực hiện. <https://support.google.com/googleplay/android-developer/answer/9859455>

### Quy trình review có kiểm soát

~~~mermaid
flowchart TD
    A["Tạo app record + Store listing"] --> B["App content/policy declarations hoàn chỉnh"]
    B --> C["Upload signed productionRelease AAB vào test track"]
    C --> D["Test sign-in, Room offline, WorkManager sync, deletion"]
    D --> E{"Có issue policy/correctness?"}
    E -->|Có| F["Sửa source/listing/declaration/URL"]
    F --> B
    E -->|Không| G["Chọn track và gửi thay đổi để review"]
    G --> H["Play review / status notification"]
    H --> I{"Được duyệt?"}
    I -->|Không| J["Đọc rejection/policy reason, sửa và gửi lại"]
    J --> B
    I -->|Có| K["Publish hoặc managed publishing action"]
    K --> L["Kiểm store live/track/countries + vitals/feedback"]
~~~

### Nếu bị từ chối

1. Đọc **lý do chính xác** trong Policy status/Publishing overview/rejection notice, không đoán do ảnh hay keyword.
2. Xác định lỗi thuộc metadata (hình ảnh/mô tả), declarations (Data safety/App access) hay binary behavior.
3. Nếu **App access credentials không hợp lệ**, cập nhật trường review access, thử từ fresh device; không gửi password trong phần mô tả public.
4. Nếu Data safety sai, đối chiếu data inventory + SDKs; sửa Form hoặc implementation cho nhất quán.
5. Nếu Privacy policy URL lỗi/không public, sửa website và kiểm mở ở browser chưa đăng nhập/quốc gia tương ứng.
6. Nếu permission restricted, kiểm use-case, declaration, video/access details và giải pháp permission ít xâm phạm hơn.
7. Nếu AAB sai package/target API, cần build mới; sửa Store listing **không** thay binary.
8. Gửi lại theo workflow Console, lưu ngày/version/các thay đổi review để tránh quay vòng lỗi.

### Sau khi live: công việc vẫn chưa xong

- Xem **Google Play store listing** từ khu vực/locale mục tiêu, kiểm app name, ảnh, các URL và thông tin developer.
- Theo dõi **Android vitals crash/ANR/slow startup/slow rendering** theo phiên bản và nhóm thiết bị.
- Theo dõi login, error rate, WorkManager pending age, server sync ACK và data deletion requests trong các hệ thống được phép.
- Trả lời feedback/reviews với dữ liệu công khai phù hợp; không công bố email/nội dung note trong câu trả lời.
- Khi phát hiện sự cố nghiêm trọng, **pause/halt rollout** theo khả năng Console; chuẩn bị **hotfix versionCode cao hơn**, đừng giả định có thể downgrade app và khôi phục Room đã migration.
- Review lại **privacy/data safety/listing** khi thêm SDK, tính năng hoặc nguồn thu; một lần “Complete” không kéo dài vĩnh viễn.

### Chính sách vận hành phù hợp bài học

**Ai tạo listing?** Product/content owner chuẩn bị copy và media; Android engineer xác minh feature match; privacy/security/legal kiểm declarations; Play Console admin bảo vệ account/release signing; QA kiểm reviewer flow; release owner ra quyết định gửi review/publish. Không để một người copy screenshot giả và tự điền Data safety khi chưa biết backend/SDK.

## 21. Ma trận kiểm thử Store listing và Play Console readiness

Các case dùng **fixture Study Notes** ở mục 2, trừ khi hàng ghi rõ một biến thể khác. Kết quả cần được chứng minh ở **lớp phù hợp**: kiểm lời viết/ảnh, quét artifact, xem website, Play Console declaration, test review account, hoặc thử binary trên thiết bị. Không dùng một câu “Play Console đã báo Complete” để thay tất cả bằng chứng.

| Mã | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| P01 | Tạo hồ sơ với tên Study Notes | Tên đúng, không vượt 30 ký tự |
| P02 | Chọn Game thay App | Sai mục đích fixture; sửa app type |
| P03 | Chọn Paid khi chưa có quyết định pricing | Dừng, xác nhận business model trước |
| P04 | Default language vi nhưng toàn bộ copy tiếng Anh | Xem lại ngôn ngữ mặc định/translation |
| P05 | Upload `sandboxRelease` thành production listing | Fail package `.sandbox`; dùng đúng AAB |
| P06 | App record appId khác `com.example.studynotes` | Không coi cùng ứng dụng sẽ cập nhật được |
| P07 | `versionCode` không tăng khi cập nhật | Fail update requirement |
| P08 | App icon chỉ có launcher resource 48px | Cần store icon 512×512 PNG đúng spec |
| P09 | Store icon có logo “#1 Best App” | Không dùng ranking/claim gây hiểu sai |
| P10 | Feature graphic 1024×500 có alpha | Sai định dạng: cần JPEG/PNG 24-bit no alpha |
| P11 | Chỉ có một phone screenshot | Chưa đạt 2–8 ảnh phone |
| P12 | Screenshot 4.500 px một cạnh | Ngoài giới hạn phone 3.840px |
| P13 | Screenshot quá 8MB | Nén/đổi ảnh theo giới hạn |
| P14 | Ảnh chụp chứa email/notes thật | Privacy FAIL, thay dữ liệu giả |
| P15 | Ảnh cho thấy thanh toán chưa có | Misleading listing, xóa claim/feature |
| P16 | Ảnh có “Synced” dù R5 còn PENDING | Sai trạng thái sync; sửa fixture/ảnh |
| P17 | Ảnh chỉ có mockup không tồn tại trong app | Không dùng ảnh như thể là UI đã phát hành |
| P18 | Short description vượt 80 ký tự | Rút gọn, giữ core value |
| P19 | Full description vượt 4.000 ký tự | Cắt nội dung; không nhồi keyword |
| P20 | App name thêm từ “Free 100%” làm ranking claim | Chỉ dùng tên thương hiệu hợp lệ |
| P21 | Mô tả “hoàn toàn offline, không Internet” | Sai: Study Notes có login/sync qua backend |
| P22 | Mô tả “đồng bộ ngay lập tức” | Sai với WorkManager/constraints |
| P23 | Mô tả “E2EE” nhưng server đọc nội dung | Xóa claim hoặc có bằng chứng E2EE thật |
| P24 | Kêu gọi “Download now” trong short description | Tránh CTA/metadata bị cấm/không khuyến nghị |
| P25 | Quảng bá search nhưng bản build chưa có search | Sửa listing hoặc hoàn thiện chức năng |
| P26 | Category chọn Finance chỉ vì cạnh tranh thấp | Không phù hợp; Productivity |
| P27 | Thêm tags khác chức năng app | Sửa theo category/tags được hỗ trợ |
| P28 | Contact email là hộp thư không tồn tại | Fail, phải có email hoạt động |
| P29 | Privacy URL trả 404 | Fail, cần URL public functional |
| P30 | Privacy URL yêu cầu đăng nhập | Fail công khai theo policy |
| P31 | Privacy policy chỉ có PDF | Fail theo yêu cầu URL privacy policy |
| P32 | Privacy policy không nêu app/developer | Bổ sung danh tính đúng listing |
| P33 | Dữ liệu email gửi backend nhưng Data safety “No collection” | Fail: khai đúng truyền off-device |
| P34 | Note chỉ trong Room và không sync ở một phiên | Không suy app vĩnh viễn không thu thập vì chức năng sync |
| P35 | WorkManager gửi R5 khi mạng trở lại | Xét note content/user ID trong Data safety |
| P36 | SDK crash gửi diagnostic data | Xem SDK Data safety, kê khai theo loại/purpose |
| P37 | Team không kiểm thư viện bên thứ ba | Inventory chưa đủ, không hoàn tất declaration |
| P38 | Một SDK gửi HTTP nhưng nhóm khai all transit encrypted | Fail, audit mọi truyền tải |
| P39 | Dữ liệu gửi service provider | Xác định sharing exceptions theo chính sách, không chọn bừa |
| P40 | SDK mới được thêm sau khi Data safety đã hoàn tất | Re-review declarations |
| P41 | App tạo account nhưng không có Delete account trong app | Fail account deletion |
| P42 | Có Delete account trong app nhưng không có web resource | Fail external deletion requirement |
| P43 | Link deletion chỉ mở app đã uninstall | Fail: web phải cho request độc lập |
| P44 | Nút Delete account chỉ logout | Fail: logout ≠ deletion |
| P45 | Backend xóa account nhưng R5 cũ tự sync hồi sinh note | Fail domain/data deletion consistency |
| P46 | Có retention ngoại lệ nhưng Privacy policy không khai | Fail transparency |
| P47 | App khai Ads=No nhưng Ad SDK hiển thị banner | Fail ads declaration |
| P48 | App miễn phí nhưng có subscription mới | Xem Billing policy/declaration/description |
| P49 | Chọn target audience 3–5 tuổi cho app người lớn | Sai đối tượng, có thể kích hoạt Families |
| P50 | Có UGC public nhưng content rating khai private-only | Sửa rating questionnaire/policy |
| P51 | Reviewer chỉ thấy màn Login | Cung cấp App access details |
| P52 | Demo login password đã hết hạn | Fail reviewer access |
| P53 | Login cần OTP gửi điện thoại cá nhân | Cung cấp reviewer path ổn định hợp lệ |
| P54 | Demo credentials dùng account user thật | Không được; dùng synthetic account |
| P55 | Hướng dẫn reviewer chỉ có tiếng Việt | Bổ sung English instructions |
| P56 | Review access chỉ hoạt động ở một region | Sửa, test từ nơi độc lập |
| P57 | App yêu cầu sensitive permission chưa khai | Hoàn thành declaration có điều kiện |
| P58 | Manifest có All files access không cần thiết | Loại quyền/đánh giá Play policy |
| P59 | QA khai không có location nhưng SDK thực lấy location | Fail data/permission declaration |
| P60 | App target API 35 nộp phone app mới 12/2026 | Chưa đạt target API36+ theo policy lúc nộp |
| P61 | Upload debug APK thay signed AAB | Không phải release flow được chọn |
| P62 | AAB ký upload key nhưng reviewer OAuth fingerprint dùng upload cert | Kiểm app signing cert của Play-installed app |
| P63 | Internal test PASS nhưng personal account mới chưa closed test | Chưa đủ điều kiện production nếu thuộc yêu cầu |
| P64 | Mời 12 người nhưng chỉ 8 opted-in | Không đạt 12 testers thực |
| P65 | 12 testers opt-in 13 ngày | Chưa đủ 14 ngày liên tục |
| P66 | Đủ 12/14 nhưng không Apply for production | Không tự được cấp production access |
| P67 | Team là organization account, tự áp mọi yêu cầu personal | Kiểm loại account, không suy chung |
| P68 | Play test track có AAB khác artifact QA | Release provenance/hash mismatch |
| P69 | Store listing có “Complete”, AAB vẫn sai target SDK | Không được nộp/được chấp nhận chỉ vì listing đủ |
| P70 | App access đủ nhưng server production offline | Reviewer không sử dụng app được; sửa môi trường |
| P71 | Đã Save listing nhưng chưa Send for review | Chưa xem là đã gửi kiểm duyệt |
| P72 | App Approved dưới managed publishing | Có thể cần hành động Publish riêng |
| P73 | Store hiện ở vi locale nhưng screenshot en-US có UI khác | Kiểm localizations/ảnh theo app thật |
| P74 | Người dùng trên Play không thấy app do country availability | Kiểm quốc gia, device targeting, trạng thái publish |
| P75 | App nhận rejection | Đọc policy reason, sửa đúng thành phần và resubmit |
| P76 | Bản update thêm permissions/SDK mới | Update Data safety/metadata/Privacy trước review |
| P77 | Review account xóa sau lần test đầu | Maintain reviewer access cho các đợt review |
| P78 | App update Room schema làm mất R5 PENDING | Release integration FAIL dù Store listing đẹp |
| P79 | Staged rollout crash/ANR tăng cao | Dừng rollout, điều tra vitals, hotfix |
| P80 | QA chụp screenshot thật từ user account | Thay test fixture, xử lý rò dữ liệu theo policy |

### Các gate tối thiểu

| Nhóm | Các case đại diện |
| --- | --- |
| **App identity & binary** | P02–P07, P60–P62, P68–P69 |
| **Listing & asset chất lượng** | P01, P08–P28, P73 |
| **User data & declarations** | P29–P50, P57–P59, P76 |
| **Reviewer & testing** | P51–P56, P63–P67, P70–P72, P77 |
| **Phát hành & hậu kiểm** | P74–P75, P78–P80 |

**Không cần 80 UI tests cho 80 hàng**: đơn vị test đúng là tính chất được kiểm. Ví dụ P33 cần data-flow/SDK audit và Form; P62 cần xác minh cert của Play-signed APK; P78 cần Room migration integration test; P71 cần kiểm workflow trong Console. Đánh dấu FAIL nếu thiếu bằng chứng, không cố lách bằng ảnh marketing hoặc đổi một checkbox.

### Phân nhóm lỗi thường làm trì hoãn kiểm duyệt

1. **Metadata mismatch:** ảnh hoặc mô tả hứa tính năng không có.
2. **Policy mismatch:** Privacy/Data safety sai so với implementation.
3. **Review access failure:** không vào được app sau login/OTP.
4. **Binary mismatch:** appId, target API, AAB/signing hoặc permissions không hợp lệ.
5. **Testing eligibility:** chưa có closed-test/prod access khi tài khoản thuộc chính sách.
6. **Publishing flow:** chưa gửi review hoặc approved chưa publish theo settings.

Việc chẩn đoán đúng tầng giúp tránh cách sửa sai như “tạo listing mới để bỏ cảnh báo” trong khi gốc là package/SDK hoặc reviewer login.

## 22. Bài thực hành: thiết lập hồ sơ Play Console cho Study Notes

### Đề bài và dữ kiện đầy đủ

Bạn đóng vai **Android release engineer và người kiểm tra listing** của Study Notes. Bài yêu cầu đưa một app mới từ **chưa có hồ sơ trong Play Console** tới **đủ dữ liệu chuẩn bị gửi review**; **không** yêu cầu công khai app ngay. Tên miền/email là placeholder, chưa có website backend thực.

| Thông tin | Giá trị cố định trong ca cơ sở |
| --- | --- |
| Service | `ANDROID_APPLICATION_DEVELOPMENT` |
| Tên Google Play | **Study Notes** |
| Package production | **`com.example.studynotes`** |
| Loại app | App, không phải Game |
| Giá | **Free** |
| Default language | **Vietnamese (vi)** |
| Danh mục dự kiến | **Productivity** |
| Short description | “Ghi chú dễ dàng khi offline, đồng bộ khi có kết nối mạng” |
| Full description | Chỉ nói tính năng list/detail/edit, save offline, sync khi có mạng |
| Icon | 512×512 PNG 32-bit alpha, ≤1.024 KB |
| Feature graphic | 1.024×500 JPEG/PNG 24-bit không alpha |
| Phone screenshots | **4 ảnh minh họa** trong ca, đều ảnh thật từ app với note giả |
| Email liên hệ | `support@studynotes.example` — phải được thay bằng email live |
| Privacy policy | `https://studynotes.example/privacy` — **placeholder**, chưa đủ |
| Account deletion web | `https://studynotes.example/delete-account` — **placeholder**, chưa đủ |
| Tạo account | **Có**, sign up bằng email trong app |
| Data lưu cục bộ | Ghi chú trong Room; `note-17` có thể được sửa offline |
| Cloud sync | WorkManager gửi R5 từ Room outbox tới production backend khi có mạng |
| Quảng cáo | **Không có** trong fixture |
| Thanh toán/IAP | **Không có** trong fixture |
| Ads SDK | Không có, còn phải xác nhận trong release dependency graph |
| SDK crash/analytics | **Chưa cung cấp inventory**; phải kiểm trước Data safety |
| Target audience | Người lớn theo mục tiêu fixture |
| Content rating | **Chưa hoàn tất** bảng hỏi |
| App access | Reviewer cần login, demo account phải chuẩn bị |
| AAB | `productionRelease`, versionName 1.0.0, versionCode 100 |
| Target SDK | Chưa được kiểm trên AAB; yêu cầu phone new app 12/2026 là API 36+ |
| Distribution | Đầu tiên dùng internal testing; production chỉ sau gate |
| Developer account type | **Chưa biết**; xét hai nhánh personal mới và account khác |
| Trạng thái Play Console | App record chưa có, form chưa nộp, chưa published |
| Country scope | Chưa xác nhận; không tự chọn toàn thế giới |

**Điều kiện riêng của bài:** Thực tế phải thay toàn bộ email/URL `.example` bằng nguồn hợp lệ trước submission. Không thể đạt **release-ready** chỉ bằng cách viết câu “đã có privacy policy” trong một bảng Excel hoặc Markdown.

### Timeline nhiệm vụ giả định

~~~text
10:00  Play Console account được cấp quyền hợp lệ.
       Android engineer xác nhận production appId.

10:10  Tạo App record: Study Notes / vi / App / Free.
       Chọn package com.example.studynotes.

10:20  Nhập Main store listing:
       app name, short/full descriptions,
       icon + feature graphic + 4 screenshots.

10:35  Chọn category Productivity và contact email.
       Vẫn chưa có privacy/deletion website live.

10:45  Đội privacy bắt đầu data inventory.
       Biết email và note content được gửi backend
       qua sync; chưa audit crash/analytics SDK.

11:00  Demo reviewer login chưa cấp.
       Content rating/target declarations chưa hoàn tất.
       Account type personal/organization chưa xác định.

11:10  Có productionRelease AAB nhưng chưa kiểm
       targetSdk/signing/permissions on final artifact.

11:20  Không gửi review/publish; liệt kê blockers.
       Chuẩn bị website, privacy, testing/QA;
       quyết định tiếp chỉ sau khi xác minh.
~~~

### Câu hỏi

1. **Tại 10:00**, team cần kiểm những quyền developer account nào trước khi Create app? Ai phải được phép gửi review và publish?
2. Phân biệt **app name**, **namespace**, **applicationId** và tên launcher. Giá trị nào định danh app trong Google Play/update?
3. Ở Create app, phải chọn những giá trị nào cho type, pricing, language, email contact?
4. Vì sao không tạo một record khác với `com.example.studynotes.debug` để đỡ thao tác release?
5. Nêu giới hạn ký tự của **app name**, **short description**, **full description** theo Play.
6. Hãy đánh giá câu short description “Ghi chú dễ dàng khi offline, đồng bộ khi có kết nối mạng”: có đúng năng lực của WorkManager/Room không? Có vượt 80 ký tự không?
7. Viết ít nhất **4 ý** cho full description bảo đảm trung thực, gồm một giới hạn của cloud sync.
8. Với icon 512×512 và feature 1024×500, phân biệt định dạng/alpha/giới hạn của hai asset.
9. Bốn ảnh screenshot trong đề có vượt yêu cầu phone **2–8** không? Cần kiểm những điều gì ngoài kích thước?
10. Nếu ảnh chụp hiển thị dữ liệu người dùng thật, cách xử lý đúng là gì?
11. Tại sao không nên chọn category Finance hoặc Education để tăng tìm kiếm khi app là ghi chú đa dụng?
12. Những trường contact nào bắt buộc/khuyến nghị? `support@studynotes.example` có thể gửi lên Console như thông tin thật không?
13. Tại sao privacy link `https://studynotes.example/privacy` hiện nay **chưa đủ**?
14. Nêu **những data types/đường truyền** phải xét trước khi trả lời Data safety cho Study Notes.
15. Khi chỉ thấy Room ghi local trong lần test offline, có thể khai “No Data Collected” không?
16. Nếu crash reporting SDK gửi device diagnostics, đó có liên quan Data safety không dù SDK không do app tự viết?
17. Đặt **5 câu hỏi** để phân biệt `collected`, `shared`, `optional`, encryption in transit và deletion.
18. Vì app cho tạo tài khoản, người dùng phải có hai đường nào để yêu cầu **account deletion**? Logout/uninstall có thay thế được không?
19. Nội dung privacy policy cần khớp những gì với Data safety và backend?
20. Với fixture không quảng cáo và không mua hàng, chọn Ads/monetization theo nguyên tắc nào? Có phải app Free luôn là No Ads?
21. Khai target audience/content rating dựa vào gì? Đánh dấu nhóm trẻ em chỉ để tăng khám phá có hợp lệ không?
22. Reviewer phải nhận các thông tin gì để đăng nhập và vào màn ghi chú? Credentials nên đặt ở đâu?
23. Nếu reviewer phải nhận OTP gửi điện thoại cá nhân một lần, team cần thay đổi gì?
24. Nêu một lý do **targetSdk API35** trong AAB phone new app tháng 12/2026 là blocker.
25. Những thuộc tính của `productionRelease` cần so với app record trước khi upload Play?
26. Phân biệt **upload signing key** và **Play app signing key** khi review OAuth/App Links.
27. Internal/Closed/Open/Production testing tracks khác nhau ở mục đích nào?
28. Nếu tài khoản **personal tạo 01/12/2024**, 12 người được mời nhưng chỉ 10 người đã opt-in, có được apply production chưa? Cần điều kiện gì thêm?
29. Nếu tài khoản **organization** đã đủ điều kiện khác, có thể bỏ qua hết app content/review/QA vì chính sách 12/14 không áp dụng không?
30. Sau khi điền Store listing và thấy màn hình ghi “Saved”, app đã published chưa? Nêu bước còn lại trong Publishing overview.
31. Tại 11:20, liệt kê **tối thiểu 7 blockers cụ thể** khiến chưa nên gửi review/production.
32. Hãy viết **một kết luận release-readiness** phân biệt những gì đã chuẩn bị, những gì thiếu và hai nhánh theo developer account type.

### Bảng tình trạng tự đối chiếu trước đáp án

| Hạng mục | Trạng thái lúc 11:20 | Có đủ để gửi review? |
| --- | --- | --- |
| App identity | Đã dự kiến `com.example.studynotes` | Chỉ khi package trong AAB khớp |
| Main store listing text | Đã có bản nháp | Cần kiểm ký tự/chức năng và dịch theo locale |
| Icon/graphic/4 screenshots | Đã chuẩn bị trong bài | Cần kiểm file thật/kích thước/privacy |
| Category | Productivity phù hợp | Cần Save và tags đúng |
| Contact email | **`.example` placeholder** | **Chưa** |
| Privacy policy | **`.example` placeholder** | **Chưa** |
| Account deletion | **`.example` placeholder** | **Chưa** |
| Data inventory | Email/notes biết; SDK chưa audit | **Chưa** |
| Ads declaration | No theo fixture | Chỉ sau khi kiểm SDK/runtime |
| App access | Không có demo login thật | **Chưa** |
| Content rating | Chưa điền | **Chưa** |
| Target audience | Người lớn là mục tiêu | Cần điền theo Console và xác nhận |
| Permissions/target API | AAB chưa inspect | **Chưa** |
| Version/signing/AAB | Mới có candidate | Cần artifact checks và Play track test |
| Developer account | Loại chưa xác nhận | **Chưa** thể kết luận quyền production |
| Publishing | Chưa submit review | **Chưa** |

## 23. Đáp án tự đối chiếu và các biến thể độc lập

### Đáp án cho tình huống ca cơ sở

**Câu 1 — quyền tài khoản:** Kiểm developer account đúng chủ thể, được xác minh theo loại account, người thao tác có quyền tạo app/chỉnh store listing/App content và một release owner được phép submit/publish. Với doanh nghiệp, chủ quyền/pháp lý/2FA/admin và quyền CI phải phân rõ; không chia sẻ một tài khoản quản trị để mọi người tự upload.

**Câu 2–4 — app identity:** **App name** là text trên Play, **launcher label** là resource trong app, **namespace** là package cho `R`/`BuildConfig`, **applicationId** là danh tính package cài đặt/Play listing. Dùng `com.example.studynotes` của **productionRelease**; `com.example.studynotes.debug` là app riêng, không phải bản phát hành/chuyển data của production.

**Câu 3 — thiết lập Create app:** App name “Study Notes”; type **App**; giá **Free**; default language **Vietnamese**; contact email **hoạt động** thay cho `.example`; package identity đúng và xác nhận declarations theo Console. Không upload asset khi chưa xác định bản build mục tiêu hoặc tên thương hiệu.

**Câu 5–6 — giới hạn copy và câu ngắn:** Google Play listing công bố **30** ký tự app name, **80** ký tự short description, **4.000** ký tự full description. Câu “Ghi chú dễ dàng khi offline, đồng bộ khi có kết nối mạng” dài **56 ký tự** theo cách đếm ký tự trong fixture và không vượt 80. Câu nói đúng **khi có khả năng lưu local và sync có điều kiện**, nhưng không hứa “tức thì”; nếu WorkManager có thể chờ, câu vẫn trung thực.

**Câu 7 — cấu trúc full description:** Nêu (i) tạo/sửa note; (ii) đọc danh sách/chi tiết; (iii) lưu local offline; (iv) đăng nhập/đồng bộ khi có Internet và hệ thống cho phép; (v) cách xem privacy/account deletion. **Không** quảng cáo E2EE, search, export, attachment hoặc “sync mọi thiết bị ngay lập tức” nếu chưa có trong bản phát hành. Nếu app chỉ làm một số việc khi đã đăng nhập, mô tả giới hạn rõ.

**Câu 8–10 — asset:**

| Asset | Điều kiện kỹ thuật | Điều kiện nội dung |
| --- | --- | --- |
| App icon | **512×512**, PNG **32-bit có alpha**, ≤1.024 KB | Không có ranking/price claims, đúng brand |
| Feature graphic | **1.024×500**, JPEG hoặc PNG **24-bit no alpha** | Phản ánh app, bố cục không bị cắt |
| Phone screenshots | **2–8**, PNG/JPEG ≤8MB, cạnh 320–3.840px | App UI thật, note/test data giả, không lộ email/token |

Bốn ảnh là **đủ theo số lượng**, nhưng không mặc định đạt nếu ảnh mờ, sai ratio/kích thước, biểu thị tính năng chưa có hoặc chứa dữ liệu thật. Với PII trong screenshot, **loại khỏi package/tài nguyên marketing**, thay fixture và xem chính sách xử lý lộ thông tin nếu đã công khai.

**Câu 11–13 — category và contact:** Study Notes là **Productivity** chứ không phải Finance/Education chỉ để hack discovery. Email liên hệ Play **bắt buộc** và phải hoạt động; website/phone tùy nội dung và quy định account/region, website support được khuyến nghị khi có. `support@studynotes.example` và `/privacy` là placeholder, không đủ điều kiện nộp; trang privacy phải accessible public, nội dung phù hợp và không chỉ có PDF/đường chặn login.

**Câu 14–17 — Data safety:**

- **Email** gửi auth/backend; **account/user ID** và **title/content note** gửi khi sync; **R5 metadata** liên quan account có thể được chuyển đi.
- **Crash/analytics SDK** nếu có cũng được xem như data collection của app ở mức Play Form; cần phân tích thư viện release chứ không chỉ xem Compose/Room.
- **Offline Room-only trong một phiên** không chứng minh không có data collection: chức năng cloud sync vẫn truyền dữ liệu khi có mạng.
- Năm câu hỏi mẫu: (1) Loại data nào rời thiết bị? (2) Có trao cho bên thứ ba ngoài service provider exception không? (3) User có thể chọn không truyền một loại data theo contract không? (4) Tất cả network transmissions liên quan có mã hóa trong transit theo Form không? (5) Có cơ chế deletion và retention hợp lệ không?

**Lưu ý về taxonomy:** Không tự tick ô cụ thể cho `Other user-generated content` hoặc `Files and docs` nếu chưa đối chiếu định nghĩa Play hiện hành và loại dữ liệu thật; trong bài đã xác định **phải khai việc note đi tới backend**, còn lựa chọn taxonomy cuối cần xác minh.

**Câu 18–19 — deletion/privacy:** Vì app tạo tài khoản, cần (i) đường request deletion **trong app** dễ tìm, (ii) **web URL bên ngoài app** usable sau khi uninstall; backend phải thực thi xóa dữ liệu liên quan và công khai ngoại lệ retention hợp lệ. Logout, disable và uninstall **không** là deletion. Privacy policy phải khớp Data safety và hành vi lưu note Room/cloud, SDKs, dữ liệu gì được gửi/giữ/chia sẻ, mục đích, bảo mật, quyền user, thời gian retention và liên hệ.

**Câu 20 — Ads/Pricing:** Fixture không có quảng cáo/Ad SDK nên **Ads=No khi audit xác nhận**; Free chỉ là giá cài đặt, **không** suy app miễn phí luôn không quảng cáo hoặc không có IAP. Thêm Ads/Billing ở release mới thì cần update declarations và có thể cả listing/privacy.

**Câu 21 — audience/rating:** Chọn nhóm tuổi **theo trải nghiệm/marketing thực**, đáp Content rating questionnaire trung thực. Không chọn trẻ em để tăng traffic hoặc chọn người lớn chỉ để tránh Families policy. Một app có chia sẻ user notes công khai có thể cần review UGC/rating khác app private notes.

**Câu 22–23 — reviewer access:** Cấp demo login qua **Play Console App access/Sign-in details**, có **English instructions**, account hoạt động, nội dung test, đường vào list/detail/sync, giải pháp hợp lệ cho OTP/2FA. Không đặt credential vào public Store listing. Nếu OTP chỉ gửi thiết bị cá nhân một lần, tạo demo/reviewer path ổn định theo policy, không tắt bảo mật cho mọi user.

**Câu 24 — targetSdk:** Theo policy đã đối chiếu **tháng 12/2026**, app phone mới và update gửi Play cần **API 36+** từ **31/8/2026** (ngoại lệ riêng một số form factors). AAB targetSdk 35 sẽ không đáp ứng khi nộp, trừ trường hợp ngoại lệ/extension thật áp dụng và được Play xác nhận. Phải build lại và test behavior khi tăng target SDK; sửa listing không thay bytecode/manifest trong AAB.

**Câu 25–26 — artifact/signing:** Kiểm `productionRelease` đúng **appId**, `versionCode`, targetSdk, signed AAB/Play App Signing, release flags và đúng backend. **Upload key** ký AAB gửi Play, **app signing key** được Play dùng để ký APK đến user. OAuth/App Links provider cần fingerprint của APK cài từ Play khi yêu cầu; có thể **khác upload cert**.

**Câu 27–29 — testing:** Internal dành cho nhóm nhỏ; Closed dành cho testers opted-in và kiểm thử đầy đủ; Open/Production có eligibility riêng. Nếu personal account tạo **01/12/2024**, đã mời 12 nhưng chỉ **10 opt-ins** thì chưa đạt điều kiện ít nhất 12 testers liên tục 14 ngày và chưa thể xin production access theo yêu cầu đó. Cần tester thực sự opt-in đủ và trả lời **Apply for production** sau khi đạt. Với account organization không thuộc điều kiện specific này, vẫn cần **app content, policy, AAB, review, QA** đầy đủ; không được bỏ vì không phải làm 12/14.

**Câu 30 — trạng thái xuất bản:** “Saved” nghĩa dữ liệu đã được lưu trong console; có thể vẫn ở **Changes ready to send for review**. Cần chọn track, upload app bundle, hoàn thành setup/declarations, **Send for review** khi được yêu cầu, được duyệt và **Publish** hoặc managed publishing action tùy trạng thái. Không đoán app đã live từ một nhãn.

**Câu 31 — blockers cụ thể tại 11:20:**

1. Email hỗ trợ `.example` chưa active.
2. Privacy policy URL `.example` chưa có website thật.
3. Account deletion web URL `.example` chưa hoạt động.
4. Chưa xác nhận đường delete account trong app và backend deletion behavior.
5. Data inventory thiếu thông tin SDK crash/analytics/transport.
6. Data safety chưa trả lời nhất quán với email/notes sync.
7. Chưa có demo reviewer account + English instructions.
8. Content rating questionnaire chưa hoàn tất.
9. Target audience chưa khai/chốt trong Console.
10. AAB chưa inspect `targetSdk`/permissions/signing/package.
11. Chưa xác minh 4 screenshot/icon/feature graphic files thực.
12. Chưa kiểm loại/ngày tạo developer account, eligibility testing tracks.
13. Chưa xác định country availability/test region.
14. Chưa chạy internal/closed test và kiểm offline/WorkManager/Privacy URLs trên Play-signed binary.
15. Chưa gửi changes for review/được duyệt/publish.

**Câu 32 — kết luận có điều kiện:**

> “Study Notes đã có **bản nháp nội dung Store listing và thiết kế phát hành**, nhưng **chưa release-ready** lúc 11:20 vì URL/email còn placeholder, Data safety/SDK audit chưa hoàn tất, reviewer access/content rating còn thiếu và AAB chưa được kiểm. Cần hoàn tất các phần này, test trên Play testing track rồi mới gửi review. Nếu tài khoản personal mới thuộc quy định 12/14, cần closed test đủ testers liên tục và xin production access; nếu không thuộc điều kiện đó, làm theo Dashboard thực, **không bỏ các policy/review/QA gates**.”

### Các biến thể độc lập

Mỗi biến thể thay **một hoặc một nhóm điều kiện được nêu rõ** và **không được cộng dồn** vào ca cơ sở hoặc biến thể khác.

**Biến thể A — ứng dụng hoàn toàn local, không tài khoản/cloud**

Thay sản phẩm: Study Notes chỉ lưu note trong Room; không tạo account, không đồng bộ, không có SDK thu dữ liệu và không truyền user data khỏi thiết bị.

**Đáp án:** Tuyên bố “offline-only” có thể đúng **nếu audit cả SDK và network**, và mục Data safety phải theo dữ liệu thực. Account creation/deletion requirement có thể không áp dụng theo cách app tạo account của ca cơ sở, nhưng vẫn phải hoàn tất Data safety/deletion questions và **privacy policy** phù hợp. Không giữ mô tả cloud sync cũ.

**Biến thể B — thêm Analytics SDK ở bản cập nhật**

Thay: app mới thêm SDK gửi event và device identifier off-device, trong khi Data safety vẫn chỉ nói email và note.

**Đáp án:** Audit behavior/SDK terms và update Data safety trước submission, xác nhận encryption/purpose/sharing; cập nhật privacy policy khi cần. Không khai “No new data” chỉ vì dòng Retrofit không đổi.

**Biến thể C — screenshot có email thật**

Thay: ảnh số 2 chụp từ tài khoản cá nhân của QA, lộ email và nội dung ghi chú riêng tư.

**Đáp án:** Không dùng ảnh, thay bằng screenshot từ synthetic test account; nếu đã upload/public, xử lý việc lộ dữ liệu theo policy. Số lượng 4 ảnh đạt không cứu privacy failure.

**Biến thể D — người dùng phải tạo account nhưng chưa có web deletion**

Thay: chức năng Delete account trong app hoạt động đúng, nhưng `/delete-account` trên website trả 404.

**Đáp án:** **FAIL account deletion** vì cần cả đường bên ngoài app. Làm web resource rõ ràng, accessible sau khi uninstall, cập nhật URL trong Play Console và thử request; không gửi link chỉ redirect tới Google Play Install.

**Biến thể E — 12 người được mời nhưng 11 opted-in**

Giữ loại tài khoản personal tạo 2024; nhóm đã mời 12 email nhưng một người chưa bấm opt-in, 11 người còn lại đã đủ 14 ngày.

**Đáp án:** **Chưa đạt** số lượng opt-ins (11, không phải 12). Thêm người opt-in hợp lệ và đảm bảo liên tục 14 ngày theo yêu cầu khi apply. Không tính email invitation là tester activity.

**Biến thể F — organization account**

Thay loại tài khoản: doanh nghiệp có organization developer account đã được xác minh và mở Production theo Dashboard, không thuộc diện kiểm thử personal mới ở mục 19.

**Đáp án:** Không áp máy móc 12/14; nhưng **vẫn** cần store listing đầy đủ, chính sách, Data safety, reviewer access, đúng AAB/target API, test sản phẩm và Play review. “Không cần closed test theo diện personal” không có nghĩa “không cần QA”.

**Biến thể G — QA upload nhầm sandbox AAB**

Thay AAB: `applicationId=com.example.studynotes.sandbox`, URL staging, nhưng Console app record là `com.example.studynotes`.

**Đáp án:** Đúng là **artifact sai**; cần `productionRelease`, không đổi package name bằng cách rename file. Kiểm upload cert/endpoint/versionCode trước upload; store listing text đúng không sửa binary.

**Biến thể H — TTFD và screenshot không giống app**

Thay: Store listing quảng bá xem danh sách 500 ghi chú tức thì, nhưng app cold launch chỉ hiện màn trắng rồi bắt chờ backend online.

**Đáp án:** Đây là **sai lời hứa offline-first**. Cần sửa implementation hoặc metadata, đo local startup/list-ready, không quảng cáo chức năng chưa có. Đừng hạ targetSDK để che lỗi startup.

**Biến thể I — reviewer login cần OTP tới số cá nhân**

Thay: demo account phải nhận OTP qua điện thoại cá nhân của release owner, code hết hạn sau 60 giây, reviewer ở nơi khác không truy cập được.

**Đáp án:** App access chưa hợp lệ. Tạo đường review credential/OTP ổn định, được phép và an toàn theo nhà cung cấp; đưa English instructions vào Console. Không chèn test OTP vào app public hoặc in credential trên screenshot.

**Biến thể J — khai không có ads dù ad SDK hiển thị khi ở quốc gia khác**

Thay: QA ở Việt Nam không thấy ads, nhưng quốc gia B có interstitial.

**Đáp án:** Ads declaration **phải dựa trên app behavior ở các region được phân phối**, không chỉ một phiên test. Cần đánh dấu đúng, khai SDK data, kiểm consent/target audience và privacy theo chính sách.

**Biến thể K — tài khoản bị xóa nhưng outbox pending vẫn gửi**

Thay: user xóa account trên web, nhưng máy offline còn R5 PENDING; khi kết nối, Worker gửi R5 tới server và tái tạo dữ liệu.

**Đáp án:** **FAIL account deletion/correctness**. Cần thiết kế deletion tombstone/epoch/revoked auth, chặn stale operations, backend enforce disabled/deleted account và policy retention. Form Data safety không thay logic này.

**Biến thể L — app đã Approved nhưng managed publishing đang bật**

Thay: Google Play review phê duyệt, nhưng team chọn Managed publishing và chưa bấm hành động xuất bản.

**Đáp án:** Không thể khẳng định app đã live. Mở Publishing overview, kiểm changes ready/publish control và track/region, xác nhận published thật rồi mới thông báo người dùng.

**Biến thể M — target API thay đổi ở kỳ phát hành sau**

Thay thời điểm phát hành sang **năm sau** khi chính sách Play có thể cập nhật mức target API.

**Đáp án:** Không sao chép kết luận “API 36+ trong tháng 12/2026” cho năm mới. Kiểm **Play Console target API policy** và yêu cầu theo form factor/ngày nộp mới, nâng target và chạy compatibility tests rồi mới gửi review.

**Biến thể N — app có gói subscription mới, nhưng mô tả vẫn “mọi tính năng miễn phí”**

Thay: Release mới thêm Premium subscription cho đồng bộ đa thiết bị.

**Đáp án:** Cần Google Play Billing/monetization policy và cập nhật metadata/feature accessibility, pricing/review access/Data safety nếu SDK thay đổi. Không để lời quảng cáo “miễn phí tất cả” khi có tính năng bị khóa trả phí.

## 24. Checklist Play Console, tài liệu chính thức và tổng kết

### Checklist trước khi gửi review

| Nhóm | Câu hỏi đối chiếu | Điều kiện PASS |
| --- | --- | --- |
| **Developer account** | Đúng chủ pháp lý, verified, đủ quyền thao tác? | Có; không chia sẻ admin password |
| **Account type** | Personal mới có ràng buộc closed test không? | Đã kiểm ngày tạo/loại account và Dashboard |
| **App name** | Đúng thương hiệu, ≤30 ký tự? | Có |
| **App/Game** | Study Notes là App? | Có |
| **Free/Paid** | Giá cài đặt khớp mô hình thực? | Có |
| **Default language** | `vi` và copy thực tế nhất quán? | Có |
| **Application ID** | `com.example.studynotes` đúng AAB? | Có; không dùng sandbox/debug suffix |
| **Upload cert** | Upload key đúng app record/Play signing flow? | Có |
| **App signing cert** | Provider OAuth/App Links dùng fingerprint đúng? | Có |
| **VersionCode/targetSdk** | AAB đáp ứng chính sách tại ngày nộp? | Có; đọc policy theo tháng hiện tại |
| **Short description** | ≤80 ký tự, rõ chức năng, không spam? | Có |
| **Full description** | ≤4.000 ký tự, chỉ nói tính năng thật? | Có |
| **Store icon** | PNG 512×512 32-bit alpha, ≤1.024 KB? | Có |
| **Feature graphic** | 1.024×500 JPG/PNG 24-bit no alpha? | Có |
| **Phone screenshots** | 2–8 ảnh đúng kích thước và dữ liệu giả? | Có |
| **Screenshot truthfulness** | UI/feature/state sync có thật? | Có |
| **Localization** | Tên/mô tả/ảnh theo locale thị trường? | Đúng với những locale được công bố |
| **Category/tags** | Productivity/tags theo chức năng? | Có |
| **Country availability** | Đúng nơi có thể hỗ trợ backend/chính sách? | Có |
| **Contact email** | Email thật có người trả lời? | Có |
| **Privacy URL** | Website public, hoạt động, nội dung khớp app? | Có; không dùng `.example` |
| **Account deletion** | Có đường trong app và web bên ngoài? | Có nếu app cho tạo account |
| **Data safety** | Inventory đầy đủ app/SDK/backend/Worker? | Có, form khớp release |
| **Transit security** | Encryption claim đúng mọi path liên quan? | Có |
| **Ads declaration** | Có ads hay không đã được audit? | Có |
| **Content rating** | Questionnaire theo nội dung/interaction thật? | Đã hoàn tất |
| **Target audience** | Tuổi theo người dùng mục tiêu/marketing thực? | Đúng |
| **Restricted permissions** | Merged manifest chỉ có permissions cần thiết? | Có; declarations được hoàn tất khi áp dụng |
| **Reviewer access** | Demo login còn dùng được, hướng dẫn English? | Có |
| **Testing track** | Đã test internal/closed theo điều kiện account? | Có |
| **QA offline** | Room Save không đợi Internet, WorkManager không mất R5? | Có |
| **Account isolation** | Account A/B cùng note ID không trộn dữ liệu? | Có |
| **User data deletion** | Backend xóa đúng, không hồi sinh từ pending outbox? | Có |
| **Signed AAB** | Production bundle hợp lệ, đã inspect final artifact? | Có |
| **Play track install** | Đăng nhập và chạy trên APK được Play phân phối? | Có |
| **Publishing overview** | Đã gửi review/chờ approval/publish đúng? | Có bằng chứng trạng thái |
| **Incident plan** | Có người theo dõi crash, policy, support, sync? | Có |

**Nếu chỉ một trường critical FAIL** (privacy URL không tồn tại, Data safety khai sai, reviewer không login, binary sai target SDK), không nên gửi review/production chỉ để “thử xem Play có chấp nhận không”. Sửa đúng nguồn và chạy lại gate trước khi upload/promote.

### Mẫu bản ghi thiết lập app không chứa dữ liệu nhạy cảm

~~~text
GOOGLE PLAY CONSOLE — STUDY NOTES SETUP PLAN

App identity:
  Play name: Study Notes
  Type: App
  Price: Free
  Language: vi
  Package: com.example.studynotes
  Category: Productivity

Store listing:
  Short description: "Ghi chú dễ dàng khi offline,
                      đồng bộ khi có kết nối mạng"
  Full description: chỉ feature đã có trong AAB
  Store icon: 512x512 PNG / compliant
  Feature graphic: 1024x500 PNG/JPEG / compliant
  Phone screenshots: 4 from synthetic demo notes

Account/policy:
  Email contact: REAL WORKING EMAIL REQUIRED
  Privacy policy: PUBLIC WORKING URL REQUIRED
  Account deletion in app: FUNCTIONALITY REQUIRED
  Account deletion website: PUBLIC FUNCTIONAL URL REQUIRED
  Data safety: AUDIT SDKs, emails, note sync and metadata
  Ads: No only after production SDK audit
  Content rating: COMPLETE QUESTIONNAIRE
  Target audience: CONFIRM WITH PRODUCT/POLICY OWNER
  App access: DEMO LOGIN + ENGLISH INSTRUCTIONS

Artifact:
  Variant: productionRelease
  VersionName: 1.0.0
  VersionCode: 100
  Target API: verify Play policy for submission date
  Upload: signed AAB with registered upload key
  Play App Signing: configured
  Binary QA: local-save, sync, login, deletion, crash

Publishing:
  Internal test first
  Check account-specific eligibility for closed/prod
  Send changes for review
  Publish only when approved/authorized
  Monitor vitals, support and data handling

STATUS: DRAFT UNTIL ALL REQUIRED ITEMS VERIFIED
No real credentials, notes, tokens or private keys here.
~~~

### Tài liệu chính thức để đối chiếu

Nguồn Google có thể thay đường dẫn menu hoặc thêm policy mới. Những trang dưới đây là điểm kiểm trước khi thao tác thật trong Play Console:

- [Play Console Help — Create and set up your app](https://support.google.com/googleplay/android-developer/answer/9859152): tạo app, App/Game, pricing, default language, store fields và contact email.
- [Play Console Help — Add preview assets to showcase your app](https://support.google.com/googleplay/android-developer/answer/9866151): icon, feature graphic, screenshots, preview video và nguyên tắc hình ảnh.
- [Play Console Help — Prepare your app for review](https://support.google.com/googleplay/android-developer/answer/9859455): App content, ads, sign-in details, target audience và các khai báo cần thiết.
- [Play Console Help — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469): collected/shared types, SDKs, encrypted in transit và deletion disclosures.
- [Play Console Help — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): Privacy policy, user data use, account deletion và retention.
- [Play Console Help — Account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111): đường in-app/web, xóa dữ liệu liên quan và nội dung URL hợp lệ.
- [Play Console Help — Sign-in details for review](https://support.google.com/googleplay/android-developer/answer/15748846): demo access, English instructions, OTP/MFA và paywall.
- [Play Console Help — App testing requirements for new personal developer accounts](https://support.google.com/googleplay/android-developer/answer/14151465): điều kiện **12 opt-ins/14 days** và apply for production với tài khoản thuộc diện áp dụng.
- [Play Console Help — Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878): chính sách target SDK theo **thời hạn/form factor**, cần đọc lại tại ngày nộp.
- [Play Console Help — Declare permissions](https://support.google.com/googleplay/android-developer/answer/9214102): trường hợp cần giải thích quyền hạn chế, yêu cầu chứng minh core functionality.
- [Play Console Help — Content ratings](https://support.google.com/googleplay/android-developer/answer/9859655): rating questionnaire, phân nhóm nội dung theo cơ chế Console.
- [Play Console Help — Target audience/content](https://support.google.com/googleplay/android-developer/answer/9285070): nhóm tuổi và Families policy.
- [Play Console Help — Publishing overview](https://support.google.com/googleplay/android-developer/answer/9859751): thay đổi cần gửi review, trạng thái và publishing controls.
- [Play Console Help — Test your app](https://support.google.com/googleplay/android-developer/answer/9845334): các testing tracks và điều kiện.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): upload key vs app signing key và đường Play App Signing.
- [Android Developers — App Bundle](https://developer.android.com/guide/app-bundle): Android App Bundle và APK splits từ Play.
- [Android Developers — Build variants](https://developer.android.com/build/build-variants): production vs sandbox, build types/flavors và applicationId.
- [Android Developers — Room overview](https://developer.android.com/training/data-storage/room): nguồn ghi chú cục bộ và migration.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền, constraints và retry.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth và đồng bộ qua network khi có thể.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): chất lượng app sau phát hành.

### Tóm tắt kiến thức quan trọng

**Thiết lập ứng dụng và thông tin cửa hàng trong Play Console** là công việc liên kết giữa **kỹ thuật, nội dung sản phẩm, quyền riêng tư, kiểm duyệt và phân phối**. Với Study Notes, đội cần tạo hồ sơ **App/Free/vi** cho **`com.example.studynotes`**, đặt tên/mô tả đúng giới hạn, tải icon/feature graphic/screenshots thật, khai **Productivity** và email hỗ trợ hoạt động. Vì app cho tạo tài khoản và gửi ghi chú từ **Room/WorkManager** lên backend, **Data safety không thể khai “No data collected”** chỉ vì có chức năng offline; cũng cần **privacy policy và cơ chế xóa tài khoản trong app lẫn trên web**.

Cuối cùng, phải có **demo reviewer access**, content rating/target audience trung thực, kiểm các policy declarations đúng tính năng và **AAB productionRelease** với package/signing/target API hợp lệ. Chọn **internal/closed/production** theo điều kiện tài khoản; với tài khoản personal mới thuộc chính sách, **12 testers opt-in liên tục 14 ngày** và **Apply for production** là những bước tách biệt, không phải hành động tự động. **Save listing không có nghĩa Published**: cần gửi review, được duyệt và hoàn tất publishing flow. Nếu chưa có website privacy/deletion thật, SDK inventory, reviewer login hoặc binary đã kiểm, câu trả lời đúng là **“chưa sẵn sàng phát hành”**, không phải tích tạm các ô trống để vượt Dashboard.














