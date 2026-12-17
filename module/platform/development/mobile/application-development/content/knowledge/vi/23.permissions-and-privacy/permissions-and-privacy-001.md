# Lập danh mục dữ liệu và năng lực thiết bị cần truy cập

Một ứng dụng khảo sát hiện trường tên **FieldNotes** cho phép nhân viên viết phiếu, đính kèm ảnh, gắn vị trí, quét mã thiết bị và đồng bộ khi có mạng. Nếu nhóm phát triển bắt đầu bằng danh sách quyền `CAMERA`, `ACCESS_FINE_LOCATION`, `READ_MEDIA_IMAGES` hay `NSPhotoLibraryUsageDescription` rồi mới hỏi sản phẩm cần gì, app dễ xin **quá nhiều quyền**, bị từ chối trên thiết bị, khiến người dùng mất tin tưởng hoặc vô tình chuyển dữ liệu nhạy cảm sang server/SDK bên thứ ba.

Cách thiết kế đúng bắt đầu từ **danh mục dữ liệu và năng lực thiết bị**: mỗi luồng chức năng cần gì, truy cập ở đâu, vì mục đích nào, độ chính xác ra sao, thời điểm nào cần quyền, dữ liệu được lưu/chia sẻ trong bao lâu và khi bị từ chối thì dùng cách nào khác. Chỉ sau khi có bản kiểm kê đã duyệt mới quyết định Android Manifest, iOS Info.plist, entitlements, lời giải thích cho người dùng và biểu mẫu quyền riêng tư của cửa hàng ứng dụng.

Bài thuộc chương **Quyền và riêng tư** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, tập trung vào phát triển, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu ngoại tuyến, tác vụ nền và đánh giá lựa chọn đa nền tảng. Ví dụ sử dụng **Android Kotlin/Jetpack**, **iOS Swift/SwiftUI** và dữ liệu giả định `test-A`, `F-204`; không có thông tin cá nhân hay thiết bị thật.

> **Nguyên tắc nền:** Quyền OS chỉ là *cửa kiểm soát một năng lực*. Nó không tự tạo sự đồng ý cho mọi mục đích, không chứng minh người dùng được phép truy cập dữ liệu của người khác, và không thay việc bảo vệ dữ liệu đã thu thập. Giải pháp tốt thường là **không thu thập**, dùng **picker do hệ điều hành cung cấp**, hoặc chỉ xin **mức truy cập hẹp nhất trong ngữ cảnh cần thiết**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Liệt kê tất cả **dữ liệu đầu vào, dẫn xuất, metadata, log, cache, bản sao lưu** và các SDK có khả năng đọc/đưa dữ liệu ra khỏi thiết bị.
2. Xác định **năng lực thiết bị** ứng dụng cần: camera, ảnh/tệp, vị trí, microphone, Bluetooth, mạng cục bộ, thông báo, cảm biến, danh bạ, lịch, sức khỏe, sinh trắc học, tác vụ nền…
3. Phân biệt **có API/capability**, **quyền do OS cấp**, **quyền nghiệp vụ từ backend**, **đồng ý theo mục đích** và **nghĩa vụ công bố thông tin**.
4. Lập **data inventory**, **capability inventory** và **data-flow map**, gắn feature ID → nguồn → đích → retention → owner → căn cứ sử dụng.
5. Chọn giải pháp **ít quyền hơn** (Android Photo Picker/SAF, iOS PhotosPicker, nhập tay, coarse location) trước khi xin quyền rộng.
6. Liên kết từng năng lực với cấu hình theo **Android version/target SDK** hoặc **iOS framework/Info.plist/entitlement**.
7. Thiết kế thời điểm xin quyền, diễn giải mục đích, hành vi khi `denied/limited/revoked` và cách kiểm tra lại khi lifecycle thay đổi.
8. Đánh giá tác động của **SDK phân tích, crash reporting, quảng cáo, bản đồ, cloud và dịch vụ AI** lên danh mục dữ liệu.
9. Xác định bản kiểm kê cần thiết cho **Google Play Data safety** và **Apple App Privacy/PrivacyInfo.xcprivacy**, không nhầm chúng với runtime permission.
10. Lập ma trận kiểm thử trên Android/iOS để chứng minh ứng dụng vẫn đúng khi không được cấp quyền, thiết bị không có năng lực hoặc người dùng rút quyền.

## 2. Bắt đầu từ nhu cầu, không từ danh sách permission

Trình tự thiết kế:

~~~mermaid
flowchart TD
    F["Feature / kết quả người dùng mong muốn"] --> Q{"Cần dữ liệu hay capability nào?"}
    Q --> MIN["Giảm độ nhạy, tần suất, phạm vi và thời gian"]
    MIN --> ALT{"Có đường ít quyền hơn?"}
    ALT -->|"Có"| SYS["System picker, nhập tay, app-scoped API"]
    ALT -->|"Không"| PERM["Ánh xạ permission + Info.plist/entitlement"]
    SYS --> FLOW["Đánh dấu data flow và trách nhiệm"]
    PERM --> FLOW
    FLOW --> RISK["Kiểm tra retention, SDK, server, consent, security"]
    RISK --> TEST["Test allow/deny/revoke/partial/no capability"]
    TEST --> DOC["Inventory được duyệt + store declarations"]
~~~

Ví dụ: yêu cầu “đính kèm một ảnh cho F-204” **không đồng nghĩa** “đọc toàn bộ thư viện ảnh”. Nếu người dùng chủ động chọn một ảnh bằng **system photo picker**, app thường chỉ được phép truy cập ảnh được chọn và không cần quyền đọc cả thư viện.

Ngược lại, “ứng dụng phân tích hàng nghìn ảnh trong thư viện để tạo album” có thể thực sự cần truy cập rộng, nhưng phải mô tả rõ tại sao, loại dữ liệu, cách từ chối/thu hồi và tác động chính sách. Tài liệu Android chính thức khuyến nghị giảm số quyền yêu cầu và dùng picker khi phù hợp: [Minimize permission requests](https://developer.android.com/privacy-and-security/minimize-permission-requests).

## 3. Bốn lớp quyết định không được trộn lẫn

| Lớp | Câu hỏi | Ví dụ | Ai quyết định? |
| --- | --- | --- | --- |
| **Capability** | Thiết bị/API có thể thực hiện thao tác không? | Máy có camera, BLE, NFC hay AR? | Phần cứng + OS + API |
| **OS permission / entitlement** | App có được truy cập tài nguyên được bảo vệ không? | Android `RECORD_AUDIO`, iOS `NSCameraUsageDescription`/authorization | OS, user, MDM/policy, entitlement |
| **Business authorization** | Người dùng được phép xem/sửa tài nguyên nào? | Có được đọc phiếu `F-204` thuộc tenant A? | Backend/identity/roles |
| **Purpose, privacy và disclosure** | Dữ liệu có được dùng/giữ/chia sẻ đúng mục đích? | Ảnh chỉ dùng cho báo cáo, không gửi SDK quảng cáo | Product, privacy/legal, SDK policy, store |

**Quyền đã cấp không phải một “vé vĩnh viễn”.** Người dùng có thể đổi quyền trong Settings, chỉ cho ảnh được chọn, chọn vị trí gần đúng hoặc chỉ cấp quyền một lần; OS có thể reset quyền không còn dùng và policy doanh nghiệp có thể chặn truy cập. Client phải kiểm tra **trạng thái thực tế tại thời điểm sử dụng**, không chỉ dựa vào boolean lưu trong database.

**Không có permission prompt không có nghĩa là không có dữ liệu cá nhân.** Email người dùng tự nhập, IP/diagnostics, account ID hoặc ảnh được chọn qua picker vẫn có thể là dữ liệu cần kiểm kê và bảo vệ.

## 4. Kết quả bắt buộc của bước kiểm kê

Đừng kết thúc buổi họp bằng câu “cần quyền camera và location”. Một bản inventory dùng được phải có ít nhất ba tài liệu logic (có thể là các bảng trong cùng một bản thiết kế):

1. **Feature–Capability Matrix:** từng hành động dùng năng lực gì, Android/iOS API nào, thay thế khi không có quyền.
2. **Data Register:** từng loại dữ liệu và metadata xuất hiện ở nguồn nào, có gửi/lưu/chia sẻ không, trong bao lâu, ai là owner.
3. **Data-Flow Map + Decision Log:** đường đi từ device/input đến local store, backend, SDK, telemetry, backup và quyết định giảm quyền/giảm dữ liệu.

Mỗi hàng nên có **ID ổn định** để liên kết với backlog, code review, manifest, Info.plist, privacy notices, tests và store declarations.

### 4.1. Template Data Register có thể dùng lại

| Trường | Ý nghĩa và câu hỏi cần trả lời |
| --- | --- |
| `dataId` | Định danh không đổi giữa các lần review (ví dụ D-PHOTO-01) |
| `featureId` | Tính năng/điểm kích hoạt nào sử dụng nó? |
| `dataType` | Dữ liệu thực, dẫn xuất, metadata, định danh, diagnostics? |
| `source` | Người dùng nhập, camera, GPS, OS, backend, SDK? |
| `purpose` | Một mục đích cụ thể, có thể giải thích cho user |
| `required` | Bắt buộc/tuỳ chọn; có cách làm không cần dữ liệu? |
| `precision/scope` | Ví dụ tọa độ chính xác hay tỉnh/thành; 1 ảnh hay thư viện |
| `collectionTiming` | Khi user bấm, khi app mở, chạy nền, định kỳ? |
| `processingLocation` | Chỉ trên thiết bị, backend hay cả hai? |
| `storage` | RAM, Room/Core Data, app file, Keychain/Keystore, server |
| `retention` | Bao lâu, điều kiện xóa, backup/offline cần giữ gì? |
| `recipients` | Backend do công ty kiểm soát, nhà cung cấp, analytics SDK? |
| `identityLink` | Có liên kết tài khoản, thiết bị, location, IP hay không? |
| `sensitivity` | Mức độ rủi ro và biện pháp giảm rủi ro |
| `permissionOrAccess` | OS permission/picker/role hoặc “none” |
| `userControl` | Chọn/từ chối/xem/xóa/rút quyền được không? |
| `owner` | Nhóm chịu trách nhiệm, người duyệt/kiểm tra |
| `evidence` | Tài liệu SDK, test, nguồn code, config, network trace đã lọc |
| `reviewTrigger` | Feature/SDK/OS/data destination thay đổi thì review lại |

**Không trộn “lưu trên máy” với “được thu thập và gửi khỏi máy”**. Các store có định nghĩa disclosure khác nhau; inventory phải ghi **thực tế luồng truyền**, rồi mới phân loại theo Play/App Store rules.

### 4.2. Template Capability Register

~~~text
CapabilityEntry {
  capabilityId: "CAP-PHOTO-01"
  featureId: "FEAT-ATTACH-PHOTO"
  userAction: "Nhấn Đính kèm ảnh"
  minimumScope: "1 ảnh do người dùng chọn"
  preferredMechanism:
    android: "Photo Picker"
    ios: "PhotosPicker"
  requiredOsPermission: "Không cần quyền thư viện rộng"
  fallback: "Chụp ảnh mới / thêm tệp từ app Files"
  failureStates: ["no-selection", "uri-inaccessible", "file-too-large"]
  dataIds: ["D-PHOTO-01", "D-EXIF-01"]
  triggers: ["user-click"]
  owner: "Mobile FieldNotes"
}
~~~

Record này là **mẫu thiết kế**, không phải schema YAML/JSON bắt buộc hoặc API có sẵn. `capabilityId` phải gắn rõ **cơ chế**; cùng nhu cầu thêm ảnh nhưng chọn dùng camera trực tiếp sẽ có permission/capability khác picker.

## 5. Một phương pháp kiểm kê theo feature, không theo file mã nguồn

Với mỗi user journey:

1. **Mô tả hành động** theo ngôn ngữ người dùng: “Chọn một ảnh làm bằng chứng”.
2. **Liệt kê inputs**: ảnh, file name, kích thước, loại media, có EXIF/GPS không.
3. **Xác định tối thiểu cần thiết**: một ảnh kích thước giới hạn, không cần cả album.
4. **Chọn API thích hợp**: Photo Picker/PhotosPicker thay vì quyền đọc thư viện.
5. **Vẽ đường đi**: URI → đọc bytes → xử lý EXIF → app-private file → outbox → backend → nơi backup/CDN.
6. **Phân loại dữ liệu**: PII/sensitive metadata, account association, risk of misuse.
7. **Quyết định lưu và chia sẻ**: chỉ local hay upload, storage encryption, expiration/retention.
8. **Thiết kế control**: chọn lại, rút, xóa, không lưu EXIF, retry, offline behavior.
9. **Gán người chịu trách nhiệm**: mobile + backend + security/privacy + product.
10. **Viết test**: allow/deny/no selection/permission revoked/file unavailable/lifecycle.

### 5.1. Không chỉ quan sát app màn hình foreground

Cần kiểm cả những đường **không có nút bấm ngay trước đó**:

- Scheduled WorkManager / BackgroundTasks / background URLSession.
- Push notification handlers, deep links, widgets, extensions, app shortcuts.
- Analytics/crash reporting/ads SDK tự khởi tạo lúc startup.
- Upload retry của offline outbox sau khi user logout/đổi account.
- Cache/thumbnails và logs còn lại sau khi user xóa record.
- Backup, restore, device migration và temporary/share files.
- Ứng dụng đa nền tảng hoặc native bridges chỉ gọi API trên một OS.

## 6. Data taxonomy: dữ liệu người dùng, dữ liệu dẫn xuất, metadata

| Nhóm | Dữ liệu ví dụ | Vì sao vẫn phải kiểm kê? |
| --- | --- | --- |
| **Người dùng tự nhập** | Tên, số điện thoại, ghi chú, file đính kèm | Có thể là PII/sensitive dù không xin OS permission |
| **Sensor/raw** | Tọa độ, âm thanh, khung camera, gia tốc | Có thể tiết lộ môi trường, hành vi và địa điểm |
| **Dẫn xuất/inference** | Quãng đường, vùng làm việc, phân loại ảnh AI | Suy ra thông tin riêng tư từ dữ liệu gốc |
| **Metadata** | EXIF, timestamp, kích thước, filename, IP | Có thể chứa vị trí hoặc định danh |
| **Account/identity** | User ID, tenant ID, auth scope, session | Liên kết records với cá nhân |
| **Device/telemetry** | App instance ID, crash logs, network events | Có thể nhận diện hoặc suy luận hành vi |
| **Local persistence** | Database, file, thumbnails, cache, outbox | Vẫn tồn tại khi app đóng/offline |
| **Remote/third-party** | Object storage, CDN, crash SDK, analytics | Có recipients và policy khác app |
| **Backup/export** | iCloud/Google backup, ZIP xuất, share sheet | Vượt ra khỏi vòng đời một màn hình |
| **Deletion traces** | Server tombstone, error log, queued work | Phải biết xóa gì, giữ gì theo policy |

### 6.1. Mức độ nhạy cảm mang tính hướng dẫn nội bộ

Một nhóm có thể dùng các tier để ưu tiên review:

| Tier | Ví dụ | Biện pháp điển hình |
| --- | --- | --- |
| **T0 — Công khai/không liên kết** | Danh mục thiết bị công khai | Integrity, versioning |
| **T1 — Dữ liệu tính năng có thể liên kết** | Draft ID + account, usage event | Access control, retention, redaction |
| **T2 — Thông tin cá nhân/nhạy cảm** | Contact, vị trí, ảnh mặt người, dữ liệu sức khỏe | Data minimization, encryption, limited sharing |
| **T3 — Secrets hoặc dữ liệu tác động nghiêm trọng** | Refresh token, private key, ảnh/tài liệu đặc biệt nhạy cảm | Secure store, strict scope, no logging, incident policy |

Đây chỉ là **taxonomy nội bộ của bài**, không thay phân loại pháp lý hoặc category của Play/App Store. Dữ liệu T1 khi kết hợp nhiều nguồn có thể trở nên rất nhạy cảm; tier phải xét **khả năng liên kết và suy luận**, không chỉ tên cột.

### 6.2. Metadata ẩn không hề “miễn phí”

Ví dụ ảnh người dùng chọn có thể chứa GPS EXIF, tên file, ngày tạo, serial camera hoặc dữ liệu gương mặt. Nếu mục đích chỉ là “xem tình trạng thiết bị”, hãy cân nhắc:

- Chỉ giữ pixels đã scale phù hợp, bỏ GPS EXIF nếu không cần.
- Không lấy mọi ảnh trong thư viện; chỉ bytes ảnh được chọn.
- Không giữ bản gốc ở mọi cache/analytics/CDN khi một bản chứng cứ giới hạn là đủ.
- Không tự động đọc OCR, geotag hoặc nhận diện người trong ảnh nếu không có purpose/permission/business requirement tương ứng.
- Giữ metadata cần audit **tối thiểu và có kiểm soát**.

## 7. FieldNotes: danh mục năng lực theo hành động

Bảng dưới là **kết quả mẫu** từ quá trình khảo sát feature, không phải danh sách quyền phải xin toàn bộ vào lúc khởi động.

| Feature ID | Nhu cầu | Android (ưu tiên) | iOS (ưu tiên) | Khi không được cấp |
| --- | --- | --- | --- | --- |
| F01 | Viết ghi chú phiếu | Bàn phím + Room | SwiftUI TextEditor + Core Data | Vẫn dùng offline; không xin sensor |
| F02 | Chọn ảnh đã có | Photo Picker / SAF | PhotosPicker | Không chọn ảnh, vẫn lưu phiếu |
| F03 | Chụp ảnh bằng camera của app | CameraX + CAMERA khi app tự mở camera | AVFoundation/UIImagePicker camera + usage description | Cho đính kèm từ picker hoặc ghi chú |
| F04 | Gắn vị trí hiện tại một lần | Coarse/fine theo độ chính xác cần | Core Location When In Use | Nhập địa điểm/kéo pin thủ công |
| F05 | Quét mã QR thiết bị | CameraX/Google Code Scanner tùy availability | Camera/AVFoundation hoặc cơ chế OS phù hợp | Nhập mã thiết bị |
| F06 | Ghi lời nói cho phiếu | RECORD_AUDIO khi app trực tiếp record | AVAudioSession/AVFoundation + mic usage | Nhập văn bản |
| F07 | Nhắc việc đã đăng ký | Notification API; POST_NOTIFICATIONS trên Android 13+ khi cần | UserNotifications authorization | Nhắc trong app; core form vẫn dùng |
| F08 | Đọc tài liệu do user chọn | ACTION_OPEN_DOCUMENT/SAF | fileImporter/document picker | Nhập text/chọn lại |
| F09 | Kết nối thiết bị BLE được hỗ trợ | Scan/connect permissions theo API level | CoreBluetooth + purpose description | Nhập số đo thủ công |
| F10 | Tự đồng bộ khi có mạng | INTERNET + WorkManager/network constraints | URLSession + background scheduling | Hàng đợi offline chờ mạng |
| F11 | Tìm điểm khảo sát theo tên | Search server/local, không cần GPS | Search server/local, không cần GPS | Vẫn tìm theo tên |
| F12 | Gửi phản hồi hỗ trợ | User-initiated form, attachment picker | User-initiated form, file picker | Không thu log riêng tư tự động |
| F13 | Theo dõi sức khỏe người dùng | **Không thuộc sản phẩm, không truy cập** | **Không thuộc sản phẩm, không truy cập** | Không xin Health permissions |
| F14 | Cá nhân hóa quảng cáo | **Không thuộc sản phẩm, không bật SDK** | **Không cần ATT** nếu không tracking | Không phát sinh flow |

**Kết quả phân tích:** một sản phẩm khảo sát thông thường **không cần quyền danh bạ, lịch, sức khỏe, full photos, background location hay tracking** chỉ để viết phiếu và gửi ảnh theo lựa chọn người dùng. Nếu roadmap bổ sung chức năng thật, mở **inventory review mới** chứ không tự thêm quyền “để dành”.

## 8. FieldNotes: bảng dữ liệu đi kèm capability

| Data ID | Nguồn → đích | Mục đích | Bắt buộc? | Retention đề xuất để thảo luận | Rủi ro / quyết định |
| --- | --- | --- | --- | --- | --- |
| D01 — `draft.note` | Người dùng → Room/Core Data → backend khi sync | Nội dung khảo sát | Có với phiếu có ghi chú | Theo vòng đời phiếu đã được phê duyệt | Có thể chứa PII do nhập tự do; bảo vệ logs |
| D02 — `photo.bytes` | Picker/camera → local file → object storage | Bằng chứng tùy chọn | Không | Giữ khi phiếu còn cần theo policy | Giới hạn size/type, account isolation |
| D03 — `photo.EXIF` | Ảnh nhập → xử lý cục bộ | Kiểm tra định dạng | Không cho GPS | **Không lưu GPS EXIF nếu không cần** | Metadata có thể tiết lộ location |
| D04 — `location` | OS location → phiếu → server | Gắn điểm khảo sát | Không | Theo phiếu nếu user chọn | Ưu tiên coarse/manual, không theo dõi nền |
| D05 — `deviceQRCode` | Camera frame → local parser → phiếu | Tìm ID thiết bị | Không | Chỉ lưu mã đã giải mã | Không upload video frame khi không cần |
| D06 — `voiceClip` | Microphone → local file → upload | Ghi chú thoại | Không | Theo policy tệp đính kèm | Không ghi mic khi màn hình không sử dụng |
| D07 — `pushToken` | OS → backend | Chuyển thông báo opt-in | Không với core app | Thu hồi/xóa khi logout theo policy | Token liên kết thiết bị; không đưa analytics |
| D08 — `auth.refreshToken` | Identity provider → Keychain/Keystore-backed store | Duy trì phiên | Cần khi provider cấp RT | Cho tới logout/expiry/revoke | Secret; không log/backup plaintext |
| D09 — `sync.outbox` | App database → backend khi hợp lệ | Gửi thao tác offline | Có nếu user sửa offline | Cho tới ack/recovery/retention | Không xóa do deny một sensor |
| D10 — `crashReport` | SDK → crash service | Điều tra lỗi | Tùy cấu hình | Ngắn và có review | Có thể chứa device info/stack/PII |
| D11 — `locationSearch` | Text user nhập → backend | Tìm điểm bằng tên | Không | Hạn chế/trả về theo policy | Search query có thể nhạy cảm |
| D12 — `exportFile` | Local DB → user-chosen destination | Xuất phiếu | Tùy chọn | Theo user/system share destination | File ngoài sandbox không do app kiểm soát |

**Không coi thời hạn trong bảng là yêu cầu pháp lý hay giá trị cố định.** Retention phải được product, security/privacy và nghĩa vụ liên quan phê duyệt. Với một ảnh chứa biển số, tài liệu y tế hoặc vị trí nhạy cảm, chính sách có thể khác hẳn một ảnh thiết bị vô danh.

## 9. Android: phân biệt loại quyền và cơ chế truy cập

Trước khi thêm một dòng `uses-permission`, phân biệt:

| Loại/cơ chế | Ví dụ | Đặc điểm |
| --- | --- | --- |
| **Normal permissions** | `INTERNET`, `ACCESS_NETWORK_STATE` | Khai báo khi cần, thường không có runtime dialog theo cơ chế normal |
| **Dangerous/runtime permissions** | `CAMERA`, `RECORD_AUDIO`, `ACCESS_COARSE_LOCATION` | Khai báo manifest **và** request trong ngữ cảnh dùng trên API phù hợp |
| **Special app access** | Overlay, all-files access, exact alarms tùy use case/OS | Có Settings/policy riêng; không thay bằng runtime dialog thường |
| **User-mediated grant** | Photo Picker, Storage Access Framework, intent | User chọn resource cụ thể; nhiều trường hợp không cần broad runtime permission |
| **Manifest features** | `uses-feature android:name="android.hardware.camera"` | Khai báo nhu cầu phần cứng/khả năng; không phải quyền runtime |
| **API capabilities / role** | BiometricPrompt, Autofill, credential flows | Có thể cần API, role, config hoặc user gesture chứ không phải thêm một permission tùy ý |
| **Store policy** | Play Data safety, restricted permissions | Disclosure/approval; **không phải** Android permission grant |

**Version/target SDK rất quan trọng.** Cùng feature có thể có cách xin quyền khác giữa Android 10, 12, 13, 14+; Google Play còn có quy tắc riêng cho permission nhạy cảm. Luôn ghi cột `minSdk`, `targetSdk`, `testedOsVersions` và tài liệu SDK được dùng.

### 9.1. Bảng ánh xạ Android theo nhu cầu, không phải wishlist

| Nhu cầu | Hướng ưu tiên | Quyền/API có thể liên quan | Lưu ý |
| --- | --- | --- | --- |
| Chọn 1 ảnh/video | **Android Photo Picker** | `PickVisualMedia`; thường không cần quyền thư viện | Chỉ URI đã chọn; kiểm tra khả năng đọc |
| Chọn PDF/tệp từ nơi khác | **Storage Access Framework** | `ACTION_OPEN_DOCUMENT` / `OpenDocument` | URI grant, có thể lưu persistable grant khi cơ chế hỗ trợ |
| Đọc toàn thư viện media bằng gallery riêng | MediaStore + quyền thích hợp | `READ_MEDIA_IMAGES`/`VIDEO` (Android 13+), `READ_MEDIA_VISUAL_USER_SELECTED` (Android 14+) khi phù hợp | Có limited selection, review store policy |
| Chụp bằng camera trong app | CameraX/Camera2 | `CAMERA` runtime và feature availability | Dùng hệ thống camera qua intent có thể có permission behavior khác |
| Ghi âm trực tiếp | MediaRecorder/AudioRecord | `RECORD_AUDIO` runtime | Có indicator/mic privacy, thiết bị có thể bị tắt mic |
| Vị trí hiện tại gần đúng | FusedLocation/LocationManager | `ACCESS_COARSE_LOCATION` | Ưu tiên so với precise nếu đủ |
| Vị trí chính xác | FusedLocation/LocationManager | `ACCESS_FINE_LOCATION` cùng khai báo/request thích hợp | User có thể chỉ cho approximate |
| Vị trí nền | Background location API | `ACCESS_BACKGROUND_LOCATION` khi thực sự cần; foreground/location service policy | Nhạy cảm, điều kiện nền và Play policy riêng |
| BLE scan/connect | Bluetooth APIs | `BLUETOOTH_SCAN`/`CONNECT` từ Android 12+ theo use case | Scan để suy vị trí có thể còn cần location |
| Wi-Fi nearby device discovery | Wi-Fi API theo use case | `NEARBY_WIFI_DEVICES` từ Android 13+ khi áp dụng | Không nhầm mọi Wi-Fi/network request đều cần |
| Push notification thông thường | NotificationManager | `POST_NOTIFICATIONS` từ Android 13+ | App core không nên phụ thuộc việc user cho push |
| Health data | Health Connect APIs | Health Connect permissions theo data type | Không cấp carte blanche toàn bộ health |
| Camera-less QR input | Nhập mã thủ công / một số scanner tích hợp có điều kiện | Có thể tránh app tự quản lý camera | Kiểm availability/dịch vụ trên thiết bị |
| Network API HTTPS | OkHttp/Retrofit | `INTERNET` normal | Không có nghĩa được đọc local Wi-Fi devices |
| App-private files | App-specific storage | Thường không cần external storage permission | Vẫn cần mã hóa/retention phù hợp |

Bảng nêu những trường hợp điển hình chứ **không phải bộ manifest copy nguyên xi**. API, OS version, foreground service type, một số nhóm permission, chính sách cửa hàng và lựa chọn thư viện có thể thêm điều kiện. Một app **không dùng BLE/health/location nền** thì không nên khai báo các quyền đó.

### 9.2. Android Manifest tối thiểu cho bản FieldNotes ban đầu

Giả định bản đầu chỉ có nhập phiếu, đồng bộ, picker ảnh và **tùy chọn** chụp camera:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Cần cho backend sync, không cần xin runtime dialog. -->
    <uses-permission android:name="android.permission.INTERNET" />

    <!-- Chỉ giữ nếu app trực tiếp điều khiển camera. -->
    <uses-permission android:name="android.permission.CAMERA" />

    <!-- Cho phép thiết bị không có camera vẫn cài app,
         vì nhập phiếu và chọn ảnh vẫn hoạt động. -->
    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <application
        android:label="FieldNotes">
        <!-- Activity, provider, services do dự án khai báo. -->
    </application>
</manifest>
~~~

**Không có `READ_MEDIA_IMAGES`, `ACCESS_FINE_LOCATION` hay `READ_CONTACTS`** nếu những chức năng đó chưa được triển khai theo contract thực. Nếu camera không cần nữa, xóa cả khai báo không sử dụng; manifest cuối phải được audit vì SDK dependencies có thể **merge thêm permissions**.

### 9.3. Khai báo camera có thể ảnh hưởng phân phối

`uses-feature` không phải quyền. Nếu manifest/SDK khiến Google Play coi camera là yêu cầu bắt buộc, thiết bị không có camera có thể bị loại khỏi phân phối. Với feature camera tùy chọn, khai báo `required="false"` khi đúng cấu hình và kiểm tra `PackageManager.hasSystemFeature(...)`/khả năng CameraX thực tế trước khi hiện nút.

## 10. Android: chọn ảnh/tệp với quyền hẹp trước

### 10.1. Photo Picker bằng Activity Result API

~~~kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

class AttachPhotoActivity : ComponentActivity() {
    private val photoPicker = registerForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { selected: Uri? ->
        if (selected == null) {
            // User hủy chọn; phiếu vẫn sử dụng được.
            return@registerForActivityResult
        }

        // Bảo đảm URI thuộc kết quả người dùng chọn,
        // sau đó copy/stream an toàn vào app-private
        // storage với size/type/checksum constraints.
        importSelectedImage(selected)
    }

    fun selectPhoto() {
        photoPicker.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }

    private fun importSelectedImage(uri: Uri) {
        // Project-specific bounded importer, không giữ
        // quyền URI vĩnh viễn hoặc đọc cả file vào RAM.
    }
}
~~~

**Không cần yêu cầu quyền đọc toàn bộ thư viện ảnh** cho flow này. Android Photo Picker cấp quyền truy cập scoped cho media người dùng chọn; Activity Result library có thể fallback sang document picker trên thiết bị không hỗ trợ. Nguồn: [Android Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).

**Điểm bảo mật quan trọng:** URI grant có thể hết hạn hoặc thay đổi; nếu cần offline outbox/upload sau nhiều giờ, xử lý quyền truy cập/`takePersistableUriPermission` **chỉ khi cơ chế grant hỗ trợ**, hoặc copy file đã chọn vào app-private storage với giới hạn dung lượng và xóa sau khi không còn cần. Không lưu mỗi `content://...` rồi mặc định bất kỳ WorkManager Worker nào cũng mở được sau process death.

### 10.2. Documents không đồng nghĩa full storage

Chọn tài liệu qua `ACTION_OPEN_DOCUMENT`/`ActivityResultContracts.OpenDocument()`. Nếu app cần mở lại sau process restart, hệ thống có thể cấp persistable URI permission, **nhưng vẫn cần xử lý trường hợp user xóa/di chuyển/revoke provider file**. Tránh `MANAGE_EXTERNAL_STORAGE` hoặc quét toàn bộ storage chỉ để người dùng chọn một PDF.

### 10.3. Chụp ảnh: so sánh camera trong app và camera app hệ thống

| Cách làm | Capability cần | Quyết định quyền |
| --- | --- | --- |
| CameraX preview/scanner do app quản lý | Camera sensor, CameraX lifecycle | Thường cần `CAMERA` runtime |
| System camera intent/contract | Camera app bên ngoài, output URI | Permission behavior khác theo contract/target; kiểm thử và quyền URI |
| Chọn ảnh có sẵn | Photo Picker | Không cần full photo library permission |

Nếu chức năng chỉ cần nhận một ảnh, có thể bắt đầu bằng picker. Nếu cần **scanner real-time**/overlay hoặc chụp với custom UI thì mới cân nhắc CameraX + runtime camera request. Không xin camera “để dự phòng” chỉ vì có nút đính kèm.

## 11. Android: xin quyền khi hành động thực sự cần

Android khuyến nghị kiểm tra `ContextCompat.checkSelfPermission`, giải thích ngắn khi `shouldShowRequestPermissionRationale` phù hợp và dùng Activity Result contract để yêu cầu. **Không tự hiện dialog quyền cho cả camera, location, mic vào lần mở đầu tiên.**

### 11.1. Kotlin flow xin camera bằng RequestPermission

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

class CameraFeatureActivity : ComponentActivity() {
    private val askCamera = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            startCameraFeature()
        } else {
            // Giữ app usable: mở chọn ảnh hoặc nhập ghi chú.
            offerPhotoPickerOrTextFallback()
        }
    }

    fun onScanButtonClicked() {
        val granted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

        if (granted) {
            startCameraFeature()
        } else {
            // Nếu cần, giải thích rõ vì sao quét mã cần camera
            // trước khi gọi request launcher.
            askCamera.launch(Manifest.permission.CAMERA)
        }
    }

    private fun startCameraFeature() {
        // CameraX setup; kiểm availability/lifecycle/errors.
    }

    private fun offerPhotoPickerOrTextFallback() {
        // UI cung cấp lựa chọn khác; không ép người dùng.
    }
}
~~~

Code là **sườn cho một Activity**: manifest phải khai báo `CAMERA` khi dùng CameraX; cần kết nối với UI, rationale khi thích hợp, runtime camera errors và lifecycle. **Không coi response `granted=true` là camera chắc chắn sẵn sàng**: sensor có thể hỏng, bị chính sách thiết bị tắt hoặc đang được app khác sử dụng.

### 11.2. Đừng lưu trạng thái quyền lâu dài

~~~text
Sai:
  sharedPrefs.cameraGranted = true (từ tháng trước)
  hôm nay bỏ qua check, mở camera ngay

Đúng:
  userAction → OS permission check / current authorization
  → request/rationale khi cần → sử dụng API
  → handle SecurityException / revoke / lifecycle
~~~

Android có **one-time permission**, **auto-reset** cho ứng dụng không dùng và các chính sách khác; permission có thể bị thay đổi khi app background hoặc khi user vào Settings. Khi người dùng cấp approximate thay precise, app không được tự giả định fine.

### 11.3. Android 13+ notification là một quyết định độc lập

Từ Android 13 (API 33), app gửi **nhiều loại notification không được miễn trừ** cần `POST_NOTIFICATIONS` runtime permission theo cấu hình target/OS. Một số trường hợp và foreground service có quy tắc riêng; không coi đây là một quyền phải xin khi user chỉ nhập phiếu. Cho người dùng hiểu loại notification, chỉ xin khi feature nhắc việc/báo đồng bộ hữu ích; **core editing và local save vẫn hoạt động khi từ chối**.

## 12. Android: location tối thiểu và quyền bị giới hạn

Một yêu cầu “gắn địa điểm” có ít nhất ba phương án:

1. **User chọn địa điểm/nhập địa chỉ thủ công** — không cần xin location sensor.
2. **Vị trí gần đúng trong lúc dùng** — ưu tiên `ACCESS_COARSE_LOCATION` nếu đủ yêu cầu.
3. **Vị trí chính xác hoặc nền** — chỉ khi bài toán có bằng chứng cần thiết, user value rõ, policy và background constraints tương ứng.

### 12.1. Không giả định precise khi xin fine

Từ Android 12, người dùng có thể chọn **approximate** dù app yêu cầu precise. App cần kiểm `ACCESS_COARSE_LOCATION`/`ACCESS_FINE_LOCATION` và response theo thiết bị/API/target. Nếu user chọn coarse, đừng cố tiếp tục re-request fine liên tục; UI có thể chấp nhận điểm gần đúng hoặc yêu cầu user tự chỉnh map pin.

### 12.2. Background location là lựa chọn riêng, nhạy cảm

`ACCESS_BACKGROUND_LOCATION` xuất hiện từ Android 10 theo mô hình quyền cụ thể; việc xin vị trí trong background đòi điều kiện riêng và bị Google Play giới hạn. Một nhân viên **chủ động gắn vị trí khi bấm “Lấy tọa độ”** không cần background tracking chỉ để app vẫn đồng bộ. WorkManager đồng bộ một phiếu đã có tọa độ **không phải lý do cần GPS nền**.

**Không coi Foreground Service là đường vòng bỏ qua background location restrictions.** Nếu use case thật đòi theo dõi liên tục, phải mô tả mục đích, UI, thời điểm, notification, foreground service types, OS/target rules và store policy.

## 13. Android: Bluetooth, Wi-Fi, cảm biến và quyền khác

### 13.1. Bluetooth: discovery khác “kết nối Internet”

Android 12+ (API 31+) có `BLUETOOTH_SCAN`, `BLUETOOTH_CONNECT` và `BLUETOOTH_ADVERTISE` theo use case; các quyền này có cơ chế Nearby devices runtime. Nếu BLE scan dùng để suy **vị trí vật lý**, còn có thể cần location permission theo quy tắc. Trên Android cũ hơn, manifest declarations/API khác; viết **matrix theo OS/target**, không sao chép một danh sách quyền cho mọi phiên bản.

### 13.2. Nearby Wi-Fi không phải INTERNET

App gọi HTTPS backend thông thường chỉ cần `INTERNET` normal và policy networking; việc dò/ghép thiết bị Wi-Fi gần đó có thể dùng `NEARBY_WIFI_DEVICES` từ Android 13+ khi API yêu cầu. **Không khai báo nearby Wi-Fi chỉ vì app đồng bộ trên Wi-Fi.**

### 13.3. Sensor, health và hệ thống khác

- Accelerometer/gyroscope không có cùng permission model với camera/microphone ở mọi API; một số sensors bị giới hạn theo sampling rate hoặc loại sensor đặc biệt. Kiểm loại dữ liệu và API thực.
- NFC, UWB, activity recognition, body sensors, health data, calendar/contacts, call logs, SMS đều có **capabilities/roles/permissions/policies riêng**; không xin vì “có thể cần trong tương lai”.
- App dùng **BiometricPrompt** để xác minh người dùng thường không cần thu hoặc giữ ảnh dấu vân tay/gương mặt; OS thực hiện xác thực và trả kết quả. **Không tự kết luận từ BiometricPrompt success rằng backend đã cấp quyền truy cập phiếu.**
- Android Health Connect yêu cầu scope theo loại data và policy riêng. FieldNotes không làm về sức khỏe nên quyết định đúng là **không truy cập**.

### 13.4. Android 14+ Selected Photos Access

Nếu app xây **gallery picker riêng** và cần MediaStore access trên Android 14+ (với target tương ứng), `READ_MEDIA_VISUAL_USER_SELECTED` là một phần của cơ chế selected-photos access. Cần xử lý trạng thái full/partial/denied, user re-selection, URI tạm thời và lifecycle. **Ưu tiên Android Photo Picker** nếu chỉ cần người dùng chọn vài ảnh. Không lưu permanent boolean “đã cấp quyền ảnh” rồi giả định không đổi.

## 14. iOS: cùng nhu cầu, nhưng permission model khác Android

Trên iOS, nhiều protected resources yêu cầu **usage description** trong Info.plist và một lời gọi framework cụ thể để yêu cầu authorization. Một số capability có **entitlement**, role hoặc cơ chế user interaction riêng. **Thêm `NSCameraUsageDescription` vào Info.plist không tự cấp camera.**

| Nhu cầu | Framework / cách ít quyền | Cấu hình/quyền khi thực sự dùng | Lưu ý |
| --- | --- | --- | --- |
| Chọn ảnh/video có sẵn | **SwiftUI PhotosPicker** / PHPicker | Thường không cần cấp quyền đọc toàn thư viện cho picker selection | Chỉ items user chọn, không coi full PhotoKit access |
| Truy vấn thư viện bằng PhotoKit | `PHPhotoLibrary` | `NSPhotoLibraryUsageDescription` + auth readWrite thích hợp | Authorized/limited/denied/restricted |
| Chỉ thêm nội dung vào Photos | PhotoKit add-only API | `NSPhotoLibraryAddUsageDescription` khi applicable | Không tự xin readWrite vì chỉ ghi |
| Chụp ảnh trong app | AVFoundation/Camera API | `NSCameraUsageDescription`, request camera auth | Kiểm thiết bị có camera, capture session |
| Ghi âm | AVFAudio/AVFoundation | `NSMicrophoneUsageDescription` + record permission | Tắt mic/Settings/interruptions |
| Vị trí trong lúc sử dụng | Core Location | `NSLocationWhenInUseUsageDescription` + requestWhenInUseAuthorization | Reduced/full accuracy; location services disabled |
| Vị trí nền khi thật sự cần | Core Location + Background Modes khi phù hợp | Always usage description và authorization tương ứng | Không xin Always chỉ để sync HTTP |
| Bluetooth | CoreBluetooth | Usage description tương ứng (ví dụ `NSBluetoothAlwaysUsageDescription`) và auth/state | Bluetooth off/unsupported/unauthorized |
| Local network discovery | Network/Bonjour APIs | `NSLocalNetworkUsageDescription`; `NSBonjourServices` khi cần | Không tự coi mọi HTTPS internet là local network discovery |
| Push notification | UserNotifications | `UNUserNotificationCenter.requestAuthorization` theo options | Denied không chặn core app |
| Chọn file | `fileImporter` / document picker | User chọn file + security-scoped access khi phù hợp | Không có quyền “đọc toàn bộ Files” chung |
| Health data | HealthKit | HealthKit entitlement và data-type authorization | Chỉ nếu sản phẩm thuộc use case sức khỏe |
| Face ID xác thực lại | LocalAuthentication | `NSFaceIDUsageDescription` khi dùng Face ID theo API | Không đọc sinh trắc học thô |
| Tracking | App Tracking Transparency | `NSUserTrackingUsageDescription` và ATT khi tracking applicable | Permission **khác** privacy/data consent nói chung |
| Remote backend/network | URLSession + ATS | HTTPS và App Transport Security | Không có runtime prompt kiểu `INTERNET` Android |
| Periodic/background tasks | BackgroundTasks/URLSession | Background modes/identifiers theo use case | Không mặc nhiên được chạy bất kỳ lúc nào |

**Lưu ý versioning:** keys, behavior và submission policies có thể thay đổi theo iOS deployment target, loại extension, entitlement và API cụ thể. Kiểm tra tài liệu Apple cho framework thật, không coi bảng trên là danh sách mọi key/condition.

### 14.1. Lời giải thích phải nói về lợi ích cụ thể

Usage description yếu: “Ứng dụng cần truy cập vị trí”.

Usage description tốt hơn: “FieldNotes dùng vị trí khi bạn bấm ‘Gắn địa điểm’ để điền tọa độ phiếu khảo sát. Bạn có thể nhập địa điểm thủ công.”

Nội dung phải phản ánh **thực tế** code và mục đích; không hứa “chỉ dùng khi mở màn hình” nếu SDK vẫn truy cập trong nền. Strings cần được địa phương hóa và kiểm tra trên thiết bị bằng ngôn ngữ người dùng.

## 15. iOS: chọn ảnh bằng PhotosPicker không xin full library permission

~~~swift
import SwiftUI
import PhotosUI

struct PhotoAttachmentPicker: View {
    @State private var selection: PhotosPickerItem?
    @State private var selectedImageData: Data?

    var body: some View {
        VStack {
            PhotosPicker(
                selection: $selection,
                matching: .images
            ) {
                Label("Chọn một ảnh", systemImage: "photo")
            }

            if selectedImageData != nil {
                Text("Đã chọn ảnh để đính kèm")
            }
        }
        .onChange(of: selection) { _, newItem in
            guard let newItem else { return }
            Task {
                do {
                    let data = try await newItem.loadTransferable(
                        type: Data.self
                    )
                    selectedImageData = data
                } catch {
                    selectedImageData = nil
                    // UI: báo lỗi đọc ảnh; vẫn cho lưu phiếu.
                }
            }
        }
    }
}
~~~

**Sườn SwiftUI này minh họa user-mediated selection**, không phải image import pipeline production. Một ảnh có thể rất lớn; app thật nên giới hạn size/MIME, xử lý theo file/stream nếu phù hợp, tránh giữ ảnh lớn trong `@State` lâu dài, strip metadata không cần và copy vào app-private storage nếu cần outbox offline.

User chọn `PhotosPicker` **không phải cấp quyền truy vấn toàn bộ `PHPhotoLibrary`**. Nếu chức năng thực sự cần đọc/quét toàn bộ thư viện bằng PhotoKit, đó là **entry riêng** trong capability inventory cùng `NSPhotoLibraryUsageDescription` và limited access handling.

## 16. iOS: Core Location và quyền truy cập có mức độ

Ví dụ location owner dùng Core Location khi user bấm “Gắn vị trí”:

~~~swift
import CoreLocation
import Foundation

final class OneShotLocationOwner: NSObject,
    CLLocationManagerDelegate {
    private let manager = CLLocationManager()

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy =
            kCLLocationAccuracyHundredMeters
    }

    func onAttachLocationClicked() {
        guard CLLocationManager.locationServicesEnabled()
        else {
            // UI: Nhập địa điểm thủ công.
            return
        }

        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()

        case .notDetermined:
            manager.requestWhenInUseAuthorization()

        case .denied, .restricted:
            // UI: Hướng dẫn Settings hoặc nhập thủ công.
            break

        @unknown default:
            // Fail-safe; không tự coi được cấp.
            break
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        if manager.authorizationStatus ==
           .authorizedWhenInUse {
            // Tiếp tục nếu user còn đang ở luồng gắn vị trí.
            manager.requestLocation()
        }
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard let result = locations.last else { return }
        // Check horizontalAccuracy, timestamp, account
        // and explicit user intent before using/storing.
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        // Fall back to manual input; do not invent GPS.
    }
}
~~~

**Yêu cầu** `NSLocationWhenInUseUsageDescription` cho use case này theo cấu hình iOS/target. Code là sườn, cần handle authorization transition, request in-flight, dịch vụ bị tắt và vị trí quá cũ; xử lý `accuracyAuthorization` nếu reduced accuracy. Nếu một dòng `requestLocation()` trả tọa độ chính xác thấp hơn kỳ vọng, app không được tự tạo tọa độ giả rồi coi là GPS đáng tin.

### 16.1. Reduced accuracy và temporary full accuracy

iOS cho phép người dùng chọn approximate/reduced accuracy; có API yêu cầu temporary full accuracy trong trường hợp có mục đích rõ, cùng key cấu hình purpose tương ứng khi dùng. **Không xin độ chính xác đầy đủ chỉ để gắn tên thành phố**. Nếu user từ chối, hiển thị kết quả gần đúng hoặc cho kéo ghim thủ công. User có thể thay đổi authorization trong Settings khi app đang chạy.

### 16.2. Always không phải yêu cầu của offline sync

URLSession/BackgroundTasks upload một phiếu đã lưu vị trí **không cần tiếp tục truy vấn GPS nền**. Chỉ cân nhắc Always/background location nếu chính tính năng đòi theo dõi vị trí liên tục khi app không được sử dụng, và có policy/UX/security review riêng. Apple khuyến nghị ưu tiên **When In Use** khi đáp ứng mục đích.

## 17. Thiết kế luồng xin quyền: vừa đúng lúc, vừa có đường từ chối

Một quyền **không nên được xin ở splash** chỉ vì sản phẩm có nút dùng nó đâu đó. Ví dụ:

~~~mermaid
flowchart TD
    ACTION["User bấm Quét mã thiết bị"] --> AVAILABLE{"Thiết bị có camera?"}
    AVAILABLE -->|"Không"| MANUAL["Nhập mã thủ công"]
    AVAILABLE -->|"Có"| CHECK{"Quyền hiện được cấp?"}
    CHECK -->|"Có"| START["Mở scanner"]
    CHECK -->|"Chưa"| WHY["Giải thích ngắn: quét mã trên tem"]
    WHY --> OS["OS authorization prompt"]
    OS -->|"Granted"| START
    OS -->|"Denied / Restricted"| MANUAL
    START --> RESULT{"Scan thành công?"}
    RESULT -->|"Không"| MANUAL
    RESULT -->|"Có"| STORE["Lưu ID đã giải mã, không lưu mọi frame"]
~~~

Các trạng thái cần inventory/test:

| Permission/access state | Hành vi được thiết kế |
| --- | --- |
| Chưa hỏi | Giải thích đúng trong ngữ cảnh, cho user trigger |
| Đã cấp | Kiểm availability và dùng API trong phạm vi |
| Từ chối lần đầu | Fallback; không khóa cả app nếu feature tùy chọn |
| Từ chối lâu dài / restricted bởi policy | Hướng dẫn Settings khi phù hợp, không spam dialog |
| Limited/selected photos | Chỉ dùng data cho phép, có UI chọn thêm |
| Approximate location | Giảm precision, cho nhập thủ công |
| One-time grant | Không dựa vào status khi app khôi phục |
| Revoke trong Settings / auto-reset | Recheck sau resume và handle API failure |
| Device không có capability | Không show broken feature; fallback |
| Device có hardware nhưng resource busy | Retry/cancel/fallback, không gán là denied |
| Account logout / permission còn cấp | Chặn data cross-account dù OS permission vẫn được cấp |

**Thông báo quyền và consent không phải cùng một thứ.** Một `CAMERA` grant không cho phép app âm thầm upload frames lên SDK bên thứ ba. Consent theo mục đích/marketing/tracking phải được thiết kế riêng khi applicable; có thể cần pháp lý/Privacy team phê duyệt.

## 18. Vẽ data flow: quyền thiết bị chỉ là điểm bắt đầu

Một feature cần được xét từ khi dữ liệu **được tạo ra** cho tới lúc **được xóa**:

~~~mermaid
flowchart LR
    SOURCE["User / Camera / Photo Picker / GPS"] --> APP["Mobile capture + validation"]
    APP --> RAM["RAM / UI state"]
    APP --> LOCAL["Room/Core Data + app-private file"]
    APP --> SDK["SDK bên thứ ba?"]
    LOCAL --> OUTBOX["Outbox: PENDING"]
    OUTBOX --> API["HTTPS Backend API"]
    API --> DB["Server DB / Object Storage"]
    API --> LOG["Server logs / monitoring"]
    SDK --> VENDOR["Third-party endpoint"]
    LOCAL --> BACKUP["Backup / restore policy"]
    DB --> DELETE["Delete / retention / export"]
    LOCAL --> DELETE
~~~

**Cùng một ảnh, có thể có nhiều bản sao ngoài dự tính**: bản gốc trên photo provider, URI selection, ảnh tạm để crop, thumbnail cache, file outbox, file đã upload lên backend, thumbnail CDN, crash screenshot, backup. Một quyền hẹp trên Android/iOS không tự giới hạn **các bản sao app tạo ra sau khi nhận dữ liệu**.

### 18.1. Danh mục theo hướng nguồn → các điểm lưu → bên nhận

Cho mỗi Data ID, điền:

~~~text
D-PHOTO-01
  Source: user-selected image URI
  On-device:
    - temporary import (bounded, scrub metadata)
    - private attachment file, account-scoped
    - outbox references file ID
    - optional thumbnail cache
  Transmitted:
    - HTTPS upload to company backend
    - object storage under authorized tenant
  Third parties:
    - none, unless SDK/image processing actually receives bytes
  Retention:
    - pending until upload/recovery
    - remote per approved record policy
    - delete cache/temp after processing
  Failure:
    - URI expired, download failed, logout, revocation
  Tests:
    - no EXIF GPS in uploaded derivative
    - no image bytes in logs
    - account B cannot read A's attachment
~~~

Không ghi “không chia sẻ” trong bản công bố nếu ảnh thực tế được xử lý bởi nhà cung cấp OCR/AI/cloud bên ngoài mà chưa được kiểm kê và phê duyệt. **Chuyển cho backend riêng** và **chuyển cho third-party processor** cũng cần phân biệt đúng theo định nghĩa chính sách áp dụng.

### 18.2. Data flow khi người dùng chưa cấp quyền

Một luồng tối ưu:

~~~text
App open:
    Không khởi chạy camera/GPS/mic chỉ để lấy “status”.

User opens F-204 editor:
    Đọc local note theo đúng account, không xin sensor.

User taps Attach Photo:
    System photo picker; only selected file is imported.

User cancels:
    Không có photo data; note và offline save vẫn dùng được.

User taps Attach Location:
    Có thể chọn điểm/nhập địa chỉ hoặc quyết định xin location.
~~~

**Giảm thu thập ở nguồn** hiệu quả hơn chỉ mã hóa một lượng dữ liệu quá lớn đã được thu thập.

## 19. Data minimization: ít hơn theo bốn chiều

Không chỉ giảm số loại dữ liệu. Cần giảm **phạm vi, độ chính xác, tần suất và thời gian giữ**.

| Chiều | Thu thập rộng | Thu thập hẹp hơn |
| --- | --- | --- |
| Scope | Toàn bộ thư viện ảnh | 1–3 ảnh user chủ động chọn |
| Precision | GPS chính xác liên tục | Một vùng/coarse location, hoặc địa điểm nhập tay |
| Frequency | Microphone background luôn mở | Chỉ record từ nút Start đến Stop |
| Retention | Log/ảnh giữ vô hạn | Xóa theo approved policy và user controls |
| Identity linkage | Tất cả analytics gắn email + device ID | Aggregate metrics không định danh nếu đủ mục đích |
| Recipient | Gửi ảnh đầy đủ cho nhiều SDK | Chỉ backend cần thiết, có hạn chế processor |
| Payload | Lưu raw camera frames và OCR text | Chỉ lưu mã QR đã giải mã nếu đó là mục đích |
| Exposure | Attachments trong public storage mặc định | App-private storage, chia sẻ qua scoped URI |

### 19.1. Một bài toán sản phẩm có thể đổi hướng kỹ thuật

Yêu cầu ban đầu: “Chúng tôi muốn biết nhân viên đã đến địa điểm khảo sát.”

Không nên tự suy rằng cần tracking GPS nền:

1. Có đủ nếu user **bấm Gắn vị trí một lần** khi tạo phiếu?
2. Có đủ nếu chọn site ID từ danh sách?
3. Có cần tọa độ chính xác tới 5 m hay chỉ quận/huyện?
4. Có cần giữ lịch sử đường đi qua từng phút?
5. Ai có quyền xem dữ liệu vị trí và trong bao lâu?
6. Người dùng từ chối thì có thể xác nhận thủ công bằng mã/QR/site check-in không?

**Nếu định nghĩa lại requirement giúp bỏ được background location**, đó là kết quả kỹ thuật có giá trị, không phải “thiếu chức năng”.

### 19.2. Data derived từ sensor vẫn có thể nhạy cảm

Một chuỗi GPS **không cần chứa tên người** để suy ra nhà riêng hoặc giờ làm việc. Một đoạn audio có thể chứa giọng người khác, thông tin khách hàng; ảnh thiết bị có thể lộ giấy tờ/badge người bên cạnh. Data classification cần xem cả **khả năng suy luận và chủ thể bị ảnh hưởng**, không chỉ owner của tài khoản.

## 20. Kiểm kê third-party SDK và transitive dependencies

Một ứng dụng có thể **không tự gọi location API** nhưng một SDK quảng cáo/analytics lại thu thập định danh, IP, usage events, sensor signals hoặc dữ liệu thuộc nhóm cần khai báo. Vì vậy kiểm kê không dừng ở code do nhóm mobile viết.

### 20.1. Template SDK register

| Field | Cần ghi |
| --- | --- |
| `sdkId/version` | Package/SDK và bản chính xác |
| `supplier` | Tổ chức cung cấp và sản phẩm |
| `purpose` | Crash, maps, payment, auth, analytics, image processing… |
| `initTrigger` | Startup, explicit feature, remote config? |
| `dataRead` | API/data SDK có khả năng truy cập |
| `dataTransmitted` | Dữ liệu thực tế gửi ra, endpoint/recipient |
| `defaultCollection` | Bật mặc định hay tắt cho tới khi user action/consent? |
| `permissionsMerged` | Android Manifest permissions được dependency thêm |
| `privacyManifest` | Apple SDK `PrivacyInfo.xcprivacy`, required reason APIs |
| `retention/region` | Điều khoản và lưu trữ theo hợp đồng |
| `configuration` | Toggle collection, sampling, redaction, retention |
| `evidence` | Docs + build artifact + network test + settings |
| `owner/reviewDate` | Ai chịu trách nhiệm khi SDK version đổi |

### 20.2. Audit đúng hai hướng: cấu hình và hành vi

**Static audit:**

- Android: xem **Merged Manifest** trong Android Studio/build artifacts, tìm `uses-permission`/`uses-feature` phát sinh từ AAR/transitive SDK. Có thể dùng công cụ phân tích manifest của bản Release thực tế.
- iOS: xem final Info.plist, Signing & Capabilities, entitlements, các SDK privacy manifests được Xcode aggregate, frameworks thật được link.
- Tìm API calls đến camera, microphone, CoreLocation, contacts, media, clipboard, advertising ID, sensor APIs và native bridges.
- Xác minh dependency versions, SDK initialization defaults, opt-out APIs và remote config.

**Dynamic audit (test accounts/dữ liệu giả):**

- Mở app nhưng **chưa cấp quyền**: có network request nào gửi device identifiers, location hoặc tài liệu?
- Cho phép và từ chối từng feature: SDK nào thay đổi hành vi?
- Chuyển background/logout: request SDK có còn gửi không?
- Test crash report: có note/filename/photo URI/token trong stack/custom keys không?
- Dùng HTTPS inspection **chỉ trong môi trường thử nghiệm có quyền**, không tắt certificate verification trong Release.
- So sánh lời khai của vendor với observed traffic; nếu không thể quan sát vì mã hóa/pinning, yêu cầu thêm tài liệu, contract/test hooks từ vendor.

### 20.3. “SDK không tự gửi ảnh” cần có bằng chứng

Nếu một SDK xử lý ảnh **trên thiết bị** thật sự, ghi dữ liệu local/in-memory và có thể được xem là khác với xử lý qua cloud. Nhưng không dựa vào từ khóa “on-device AI” trong marketing: kiểm tra API, model update telemetry, image embeddings, error logs và network recipients.

### 20.4. Plugin và giải pháp đa nền tảng

Flutter/React Native/KMP có thể dùng wrappers cho camera, photo, geolocation, analytics. **Một API chung không tạo ra một chính sách permission chung**: Android Manifest và iOS Info.plist/entitlements vẫn khác; native dependency có thể thêm permission ngoài dự kiến. Trong inventory phải ghi **bridge/plugin** nào tạo ra mỗi native call và kiểm thử bản build cuối trên cả hai OS.

## 21. Google Play Data safety: dữ liệu thu thập và chia sẻ

Google Play yêu cầu developer khai báo các loại dữ liệu/purpose theo định nghĩa của **Data safety form**. Điểm cần phân biệt:

- Theo hướng dẫn Google Play, **collect** thường liên quan dữ liệu truyền ra khỏi thiết bị của người dùng; cần xem cả code do app và **SDK bên thứ ba** gửi.
- “App có permission CAMERA” **không đủ** để kết luận app đã upload ảnh; ngược lại, “app không xin CAMERA” **không đủ** để kết luận app không thu thập ảnh (vì ảnh có thể được user chọn qua picker rồi upload).
- Phần **shared** có định nghĩa/ngoại lệ riêng về chuyển dữ liệu tới bên thứ ba; không tự suy “cứ qua backend = shared” hoặc “vendor là processor thì khỏi cần kiểm”.
- Ephemeral processing, dữ liệu tùy chọn và các ngoại lệ công bố cần đối chiếu **đúng phiên bản chính sách** trước khi chọn ô.
- Dữ liệu gửi từ webview do app kiểm soát hoặc SDK vẫn phải nằm trong kiểm kê khi định nghĩa policy áp dụng.

Thông tin chính thức: [Google Play — Provide information for the Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469).

### 21.1. Cách map Data Register sang Play form

~~~text
D01 note text:
    local only until sync?
    when synced, company backend retains content?
    linked to account?
    used for app functionality only?
    shared with third party processors?

D02 photo:
    Android Photo Picker, no broad media permission,
    BUT photo uploaded to backend when user submits?
    Does image processor/CDN see photo bytes?
    What is retention and ability to delete?

D10 crash report:
    SDK sends device/app identifiers, stack traces?
    Are custom log keys scrubbed?
    Does SDK send data even before user signs in?
~~~

**Không copy nhãn privacy từ một ứng dụng khác.** Các lựa chọn trong Play Console phải phản ánh **bản phát hành cụ thể và SDK versions**. Nếu SDK update thay đổi data collection, inventory và Data safety answers cũng có thể cần cập nhật, ngay cả khi UI tính năng không thay đổi.

### 21.2. Privacy policy và runtime disclosure

Store Data safety không thay privacy policy/notice hoặc **in-app prominent disclosure & consent** khi một chính sách khác yêu cầu. Nếu tính năng truy cập sensitive data ngoài kỳ vọng thông thường, cần trình bày rõ **loại dữ liệu, mục đích, bên nhận** trước hành động theo chính sách hiện hành, không hy vọng một OS permission dialog đã bao phủ hết.

## 22. Apple App Privacy, privacy manifest và required reason APIs

Apple có **ba tầng dễ nhầm**:

| Tầng | Mục đích | Không thay thế |
| --- | --- | --- |
| **Info.plist usage description** | Giải thích vì sao xin protected resource | App Privacy label hoặc legal notice |
| **App Privacy details trên App Store** | Công bố dữ liệu app/partners thu thập, linked/tracking và mục đích | Runtime OS authorization |
| **`PrivacyInfo.xcprivacy`** | Khai báo dữ liệu thu thập và các **required reason APIs** của app/SDK theo yêu cầu | App Store Connect privacy questionnaire |

Apple hướng dẫn khai báo data collection của third-party code cũng như code của app. Một loại dữ liệu xử lý **chỉ trên thiết bị, không truyền ra ngoài** có thể không được coi là “collected” cho App Privacy theo định nghĩa Apple, nhưng vẫn là dữ liệu **phải bảo vệ và có thể cần quyền OS**.

Nguồn: [App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/), [Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files) và [Required reason APIs](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api).

### 22.1. Required reason APIs không phải tập permissions mới

Một số API có khả năng được lạm dụng để **fingerprinting** cần được mô tả lý do approved trong `PrivacyInfo.xcprivacy`. Việc thêm reason string vào manifest **không cấp quyền** truy cập photo/location/mic; và có quyền camera **không cho phép** dùng dữ liệu/API cho fingerprinting trái policy.

App và SDK có thể phải **tự khai báo lý do** cho những APIs chúng thực sự dùng. Không giả định manifest của app bao trùm mọi lỗi của SDK hoặc ngược lại. Luôn đánh giá **binary cuối và SDK manifest signatures/requirements** theo phiên bản phân phối.

### 22.2. App Tracking Transparency là một luồng khác

Nếu app **thực hiện tracking theo định nghĩa Apple**, có thể phải dùng **App Tracking Transparency** và `NSUserTrackingUsageDescription`. Một ứng dụng FieldNotes **không dùng quảng cáo/tracking** thì không nên thêm prompt ATT cho có. ATT permission cũng không tự khiến mọi việc xử lý dữ liệu cá nhân trở nên hợp pháp/đúng mục đích; các nghĩa vụ privacy khác vẫn tồn tại.

### 22.3. Dữ liệu có linked identity dù “không ghi tên”

Ví dụ error event chứa stable app instance ID + tenant ID, server có thể liên kết với người dùng theo hệ thống. Không chọn “not linked” chỉ vì payload không có trường `email`. Cần xét **khả năng liên kết thực tế** và vendor behavior.

## 23. Lưu trữ ngoại tuyến và bản sao dữ liệu

Ứng dụng offline-first phải có **retention policy** ngay cả khi server không có mạng.

~~~text
User selects photo
  → temporary import file
  → app-private attachment + metadata
  → outbox PENDING (may survive process death)
  → remote upload and server acknowledgement
  → temporary import removed
  → permanent local copy retained/deleted by policy
  → remote record/file retained/deleted by approved policy
~~~

### 23.1. Đừng đồng nhất “bấm Xóa phiếu” với “mọi bản sao đã biến mất”

Có thể tồn tại:

- Phiếu và ảnh trong Room/Core Data/SwiftData.
- Thumbnail/caches trong thư mục tạm.
- Outbox job chưa gửi, background URLSession file transfer đã enqueue.
- Server DB, object storage và CDN.
- Crash/analytics logs và backup snapshots.
- File user đã xuất ra Files/Drive hoặc chia sẻ ngoài app.

Cần ghi trong Data Register: **delete trigger**, **phạm vi xóa**, **bản sao/nhà cung cấp**, **retention exceptions**, **đường xác minh** và phản hồi trung thực nếu xóa remote chưa hoàn tất. Không tự tuyên bố đã xóa hết nếu worker chỉ xóa một local row.

### 23.2. Cache và backup không cùng mục đích

Cache có thể xóa rồi tái tải, nhưng draft offline chưa đồng bộ **không thể phục hồi từ server**. Backup có thể làm dữ liệu tồn tại lâu hơn bản local và làm tăng nguy cơ lộ nếu không có encryption/key policy. Xác định loại dữ liệu nên exclude backup, dữ liệu được phục hồi khi chuyển máy, key nào không chuyển và UX khi restore không đọc được.

### 23.3. Media processing và EXIF

Chỉ lưu một ảnh “đã làm mờ mặt người” nếu thực sự đã kiểm tra pipeline xử lý đúng, không vô tình đính kèm bản gốc từ URI khác. Nếu app quyết định strip EXIF, test bằng fixture có GPS/time/camera metadata. **Thumbnail và crash screenshots cũng có thể lộ thông tin**.

## 24. Background access, lifecycle và nguyên tắc ít quyền

Một tính năng có thể dùng dữ liệu đã thu trước đó trong nền mà **không cần xin lại sensor**:

- User gắn tọa độ khi foreground; WorkManager/URLSession chỉ upload tọa độ đã lưu sau.
- User chọn ảnh; app copy file vào vùng riêng và upload khi mạng có lại.
- Notification được gửi theo event/schedule; user có thể từ chối OS push permission mà phiếu vẫn được lưu.
- Background fetch dữ liệu từ backend không đồng nghĩa cần location/camera/mic access.
- File đã chọn có thể cần user grant/persistable URI hoặc copy vào vùng riêng trước khi task nền đọc.

**Không tự khởi chạy camera/mic/GPS nền** chỉ vì đã có quyền ở một thời điểm. Mọi background collection phải có **feature requirement, time window, OS constraints và user-facing control** đã duyệt.

### 24.1. Foreground service và iOS background modes

Android foreground service types có quy tắc permission/manifest và restrictions theo OS/target SDK. iOS Background Modes/BackgroundTasks cũng phải đúng entitlement/capability/điều kiện. Chúng **không phải giấy phép chung để đọc sensor tùy ý**. Với FieldNotes, đồng bộ outbox thông thường **không phải một yêu cầu GPS nền**.

### 24.2. User thay đổi quyền trong lúc app background

Ứng dụng phải chịu được tình huống user revoke quyền camera/location khi một Activity/scene đã bị dừng. Khi resume hoặc khi bắt đầu operation mới, kiểm tra current authorization, xử lý exceptions và cleanup streams. Không gửi một location point cũ rồi gán mốc “vừa đo” nếu không có timestamp/accuracy validation.

## 25. Account scoping: permission OS không thay backend authorization

Ví dụ OS đã cấp camera cho app. User A logout và user B login. App **vẫn có thể mở camera** nếu quyền còn hiệu lực, nhưng một ảnh được chụp dưới context A **không được tự upload dưới account B** chỉ vì ứng dụng có camera permission.

~~~mermaid
sequenceDiagram
    participant U as User
    participant OS as Mobile OS
    participant APP as FieldNotes
    participant DB as Local data/outbox
    participant API as Backend
    U->>OS: Grant camera permission
    U->>APP: Attach photo to F-204 (account A)
    APP->>DB: Store file + account A + operation ID
    U->>APP: Logout A, login B
    APP->>DB: Account epoch/scope changes
    DB-->>APP: Pending upload for A
    APP->>APP: Cannot use B's token for A's upload
    APP-->>U: A's job requires valid A session/policy
    U->>APP: Camera permission still granted
    APP->>APP: Permission != authorization of F-204
~~~

**Hai kiểm tra độc lập:**

- **OS access:** app có được dùng camera/photo URI/location sensor không?
- **Domain/backend:** account/session có được xem/sửa phiếu F-204 và gửi data tới tenant nào không?

Outbox/cache và capability usage đều nên gắn `accountId`/`tenantId`/`sessionEpoch` theo domain. Không lưu raw token trong outbox. Client-side checks giảm lộ UI nhưng **server phải authorize mỗi request** và validate ownership.

## 26. Cross-platform: phần nào dùng chung, phần nào luôn native?

| Có thể chia sẻ ở domain/cross-platform | Vẫn phụ thuộc Android/iOS |
| --- | --- |
| Feature ID, Data ID, purpose, retention, recipient | OS permission request API/Info.plist |
| Data classification, least-privilege decisions | Hardware/feature availability |
| State machine Denied/Ready/Unavailable ở mức domain | Limited/approximate/one-time permission semantics |
| Outbox/account scope, business authorization | Camera/PhotoKit/Location/CoreBluetooth adapters |
| Validation file size/type/metadata policy | URI grants, security-scoped bookmarks |
| Privacy notices/consent intent ở mức sản phẩm | ATT, Google Play policies, OS prompt timing |
| Test cases và acceptance criteria | Manifest merger, entitlement signing, device test matrix |

Kotlin Multiplatform có thể dùng chung registry và state mapping, còn Android/iOS implement các adapter tương ứng. Flutter/React Native có plugin wrappers; **vẫn phải audit native dependency, permission declarations, data flows và build artifacts**. Nếu plugin tự thêm quyền không cần, config hoặc thay plugin là một mục kiểm kê cần giải quyết, không phải lý do giữ quyền rộng.

### 26.1. Một capability gateway giúp code testable

~~~kotlin
sealed interface CapabilityState {
    data object Available : CapabilityState
    data object NotGranted : CapabilityState
    data object NotSupported : CapabilityState
    data object RestrictedByPolicy : CapabilityState
}

interface PhotoSelectionGateway {
    suspend fun selectSinglePhoto(): SelectedPhoto?
}

data class SelectedPhoto(
    val contentReference: String, // opaque handle, not raw bytes
    val mimeType: String,
    val sizeBytes: Long?
)
~~~

Sườn interface này là **domain adapter contract**, không phải `Uri` hay `PhotosPickerItem` thật. Native adapter chịu trách nhiệm scope/permissions, xử lý URI/bookmark, copy/stream, metadata, file size; domain chỉ cần biết user chọn file nào và chính sách có cho xử lý không.

Không chuyển raw `contentReference` vào backend/analytics hoặc coi một string handle còn dùng mãi. Một fake gateway có thể trả `null` để test user hủy mà không cần kích hoạt OS permission dialog.

## 27. Quy trình biến inventory thành đầu việc triển khai

Một bản kiểm kê chỉ có giá trị nếu nó thay đổi cách nhóm viết code và phát hành. Đề xuất 7 cổng:

| Gate | Ai chịu trách nhiệm chính | Bằng chứng đầu ra |
| --- | --- | --- |
| G0 — Feature definition | Product/UX | User journey và mục đích cụ thể |
| G1 — Data & capability inventory | Mobile + backend | Data IDs, capability IDs, source/destination |
| G2 — Minimize/alternatives | Mobile architect + UX | Quyết định picker/manual/coarse/no collection |
| G3 — Privacy/security review | Security/privacy và các owner liên quan | Risk assessment, retention, recipients, store disclosures |
| G4 — Implementation | Android/iOS/backend/SDK owners | Code/API, manifest/Info.plist, error/fallback |
| G5 — Verification | QA/test/security | Permission matrix, data-flow/SDK tests |
| G6 — Release/change control | Release owner | Merged manifest, archive privacy report, approved inventory version |

Không cần mọi feature có một hội đồng phê duyệt dài. Nhưng những thay đổi **thêm background location, micro, danh bạ, health, tracking, gửi ảnh sang vendor** nên có review sâu, rationale/recipient/retention cụ thể và evidence được ghi lại.

### 27.1. Definition of Done cho mỗi capability

Một feature chỉ đạt khi:

1. Có `featureId`, `capabilityId`, `dataIds` và owner.
2. Lý do thu thập nằm trong requirement, không chỉ text cho permission dialog.
3. Có `minimumScope` và đã đánh giá **permissionless alternative**.
4. Có cấu hình đúng cho Android/iOS và mapping theo OS/target versions.
5. Có fallback khi denied/restricted/no hardware/no file access.
6. Có data-flow/retention/recipient/account isolation đã duyệt.
7. SDKs và transitive dependencies đã được audit.
8. Có test thực tế bằng build phát hành và store disclosures chính xác.
9. Có hướng dẫn support và nút settings/xóa nếu cần.
10. Không có dữ liệu nhạy cảm được log hoặc gửi ngoài mục đích.

### 27.2. Inventory là tài liệu sống, không viết một lần

Các sự kiện phải trigger review:

- Thêm/xóa feature hoặc thay đổi purpose.
- Chuyển từ user-selected photo sang gallery browsing.
- Thay SDK maps/ads/analytics/crash hoặc bật remote config mới.
- Thêm background task truy cập sensor.
- Thay backend recipient, data processor, object storage location.
- Tăng precision location hoặc retention.
- Thay version Android/iOS, target SDK, third-party plugin.
- Thay auth flow, account switch, export/delete/backup.
- App Store/Google Play thay đổi quy tắc khai báo hoặc permission.

**Nếu feature bị xóa, quyền/SDK tương ứng cũng phải được đánh giá để loại bỏ**. “Không dùng nữa nhưng cứ để trong manifest” làm tăng phạm vi và rủi ro review.

## 28. Kiểm toán cấu hình bản build cuối

### 28.1. Android: phân tích merged manifest

Developer có thể khai báo rất ít quyền trong `src/main/AndroidManifest.xml` nhưng một SDK dependency lại merge thêm. Audit phải nhìn **manifest của variant Release** và tất cả flavors:

~~~text
Checklist for Android release artifact:
    What permissions are actually present?
    Which dependency contributed each permission?
    Are uses-feature flags accidentally required=true?
    Which SDK version/targetSdk/minSdk/manifest placeholders?
    Is any permission deprecated/restricted or unused?
    Does the runtime actually request/access the capability?
    Are Data safety answers aligned with network behavior?
~~~

**Không chạy một lệnh xóa permission theo tên mà chưa kiểm tra feature thật dùng nó**; cần nhận diện owner. Trong dự án Android có thể dùng Android Studio Merged Manifest view, artifact tools và test app để thấy permission state.

### 28.2. iOS: kiểm thử archive và entitlements

~~~text
Checklist for iOS release archive:
    Final Info.plist usage descriptions present & localized?
    Entitlements match implemented capabilities?
    Any SDK requires privacy manifest/signature?
    PrivacyInfo.xcprivacy explains required reason APIs?
    App Privacy answers include third-party data collection?
    Does the actual SDK/network traffic match declaration?
    Has ATT been added ONLY if tracking applicable?
    Can user deny each protected resource and continue safely?
~~~

Kiểm tra **app target, extensions, embedded frameworks và SDK bundles** khi thích hợp. Một thư viện có privacy manifest không làm app tự động được cấp camera, và một usage description không thay việc xử lý `.denied`.

### 28.3. Data-flow test với tài khoản giả

Trong test environment có sự cho phép:

1. Reset permission states/test account, chạy bản Release-like.
2. Chụp network logs/SDK telemetry đã được **redact**.
3. Mở app và không bấm feature: kiểm tra có sự kiện bất ngờ không.
4. Bấm feature với allow; so dataIds/recipients quan sát được.
5. Từ chối; xác minh không vẫn truy cập/không upload dữ liệu bị từ chối.
6. Logout; bảo đảm background callback không upload dữ liệu A bằng credential B.
7. Xóa ảnh/draft; kiểm tra local cache/outbox và backend deletion contract.
8. So sánh với Data Register đã duyệt và privacy declarations.

Không dùng real customer data hoặc tắt TLS validation trong build phát hành. Một số SDK có pinning/opaque traffic; khi không thể xác minh qua network inspection, cần yêu cầu tài liệu vendor và test instrumentation phù hợp.

## 29. Ma trận kiểm thử quyền và năng lực Android/iOS

Các ca test nên kết hợp **permission status + thiết bị + user journey + data flow**. Test OS alert được hiển thị là chưa đủ.

| Case | Android | iOS | Bằng chứng cần xác minh |
| --- | --- | --- | --- |
| Không có camera hardware | Emulator/device không camera | Simulator/device không camera | Manual entry/photo picker vẫn hoạt động |
| Camera permission chưa cấp | Runtime denied | NotDetermined | Chỉ request khi user bấm Scan/Camera |
| User từ chối camera | Denied | Denied/restricted | Không crash, không upload frame, fallback |
| User rút quyền trong Settings | Revoked/auto-reset | Changed authorization | Recheck khi resume; không dựa state cũ |
| Chọn 1 ảnh | Android Photo Picker | PhotosPicker | Không xin full library permission |
| User hủy chọn ảnh | URI null | Selected item nil | Không tạo attachment rỗng/upload |
| Photo URI/file mất truy cập | Provider revokes/deletes | File unavailable/transfer fails | Giữ draft, báo chọn lại và dọn temp |
| Thư viện ảnh limited | Android 14 selected access khi gallery riêng | PhotoKit limited | Chỉ truy cập allowed items |
| Location gần đúng | Coarse/approximate | Reduced accuracy | Không tuyên bố tọa độ chính xác |
| Location off/no fix | Location services off | Location services off | Cho nhập tay, không fake coordinate |
| Mic permission denied | RECORD_AUDIO denied | Record permission denied | Không khởi chạy capture, text fallback |
| Bluetooth off/unavailable | BT adapter/nearby permission | CBManager state | Manual device ID, không đơ UI |
| Notification denied | POST_NOTIFICATIONS 13+ | UNUserNotificationCenter denied | Phiếu/đồng bộ vẫn hoạt động |
| App chuyển background giữa capture | Activity lifecycle | Scene lifecycle/interruption | Release media resources, không record lén |
| App bị OS kill rồi restore | Permission có thể bị reset | Permission/state có thể đổi | Check lại, không tin persisted boolean |
| Logout A → login B | WorkManager/Room | BackgroundTask/Core Data | Không chuyển dữ liệu A sang B |
| Offline → online | Outbox local | URLSession/outbox | Không xin GPS chỉ để upload lại |
| SDK init khi app chưa được user cho phép | Android SDK audit | iOS SDK audit | Không đọc/gửi dữ liệu ngoài approved flow |
| App update có SDK mới | Merged Manifest changed | Privacy manifest/entitlements changed | Inventory và store declarations cập nhật |
| User xóa phiếu | Local + backend cleanup | Local + backend cleanup | Không còn preview/cache/outbox trái retention |
| Device policy hạn chế sensor | MDM/enterprise restrictions | Restricted state | Rõ lỗi/fallback; không workaround chính sách |

### 29.1. Automated unit test cho capability state

Có thể đưa state vào use case thuần và test chính sách hiển thị:

~~~kotlin
enum class CameraCapability {
    AVAILABLE,
    PERMISSION_NEEDED,
    DENIED,
    UNSUPPORTED
}

sealed interface ScanAction {
    data object OpenCamera : ScanAction
    data object AskPermissionInContext : ScanAction
    data object OfferManualEntry : ScanAction
}

fun nextScanAction(
    state: CameraCapability
): ScanAction = when (state) {
    CameraCapability.AVAILABLE ->
        ScanAction.OpenCamera
    CameraCapability.PERMISSION_NEEDED ->
        ScanAction.AskPermissionInContext
    CameraCapability.DENIED,
    CameraCapability.UNSUPPORTED ->
        ScanAction.OfferManualEntry
}
~~~

Test JUnit:

~~~kotlin
@Test
fun cameraDeniedStillOffersManualEntry() {
    assertEquals(
        ScanAction.OfferManualEntry,
        nextScanAction(CameraCapability.DENIED)
    )
}

@Test
fun unavailableCameraDoesNotAskForPermission() {
    assertEquals(
        ScanAction.OfferManualEntry,
        nextScanAction(CameraCapability.UNSUPPORTED)
    )
}
~~~

**Đây chỉ là domain policy test**, không chứng minh Android system dialog, Activity Result callback, device has camera hoặc iOS request authorization code chạy đúng. Cần device/instrumentation/XCTest test theo permissions, API level và lifecycle.

### 29.2. Kiểm thử system prompt có giới hạn

OS permission dialogs do hệ điều hành hiển thị; test automation API/behavior thay đổi theo OS/CI setup. Không dựa vào ảnh/chữ của dialog trên một máy duy nhất để khẳng định cross-version. Trong test cần reset/grant/deny permission có kiểm soát, sử dụng thiết bị giả/test app, không can thiệp vào thiết bị người dùng thật.

### 29.3. Test data collection, không chỉ permission

Một app có thể **được cấp camera nhưng vẫn vi phạm privacy** nếu upload frame ngoài mục đích. Test quan trọng:

- Khi chỉ quét QR, server chỉ nhận **mã đã giải mã**, không nhận stream camera nếu không yêu cầu.
- Khi chọn một ảnh, SDK analytics không nhận full file path/EXIF/photo bytes.
- Khi location denied, network trace không lén gửi tọa độ cached như “vừa ghi nhận”.
- Khi người dùng logout, worker account A không dùng token B.
- Khi user xóa dữ liệu, test retention/cleanup của temp files và server theo contract.
- Khi không cấp permission, core screen và offline editing vẫn có thể sử dụng.

## 30. Case Study: thiết kế kiểm kê cho phiếu F-204

### 30.1. Bối cảnh và dữ kiện

Ứng dụng FieldNotes có nhân viên `test-A` chỉnh phiếu `F-204` offline. Product mô tả ba user stories:

~~~text
US-01: Tôi muốn đính kèm 1 ảnh đã chụp trước đó.
US-02: Tôi muốn lưu địa điểm khảo sát vào phiếu.
US-03: Tôi muốn quét mã QR trên tem thiết bị.

Constraints giả định:
- Có thể mất mạng 24 giờ.
- Một phiếu có thể lưu không có ảnh/vị trí/QR.
- Đồng bộ bằng HTTPS khi có mạng.
- Ảnh và phiếu chỉ thuộc tài khoản/tenant hợp lệ.
- Không chạy tracking/location/camera nền.
- Không có SDK ads; analytics tối thiểu.
- Data retention do nhóm product/privacy phê duyệt.
~~~

Nhiệm vụ **không phải** “xin camera/location ngay khi khởi động”. Hãy lập inventory, chọn API hẹp nhất và thiết kế luồng offline/fallback.

### 30.2. Quyết định cho US-01: chọn một ảnh

**Requirement:** một ảnh minh họa trong phiếu. **Minimum access:** user-chosen image.

- Android: Photo Picker, trả một URI đã chọn; không xin `READ_MEDIA_IMAGES` chỉ cho flow này.
- iOS: PhotosPicker, item được user chọn; không xin full PhotoKit library read.
- Data: image bytes, thumbnail, file metadata/EXIF, note liên kết, account ID, upload operation ID.
- Giảm dữ liệu: giới hạn kích thước, loại ảnh, cân nhắc strip GPS EXIF nếu không dùng; copy tạm vào app-private storage khi cần offline upload.
- Data path: picker → local file → Room/Core Data outbox → HTTPS backend → object storage.
- Failures: user cancel, provider không còn file, import fail/disk full, app kill trước upload.
- Fallback: vẫn lưu note; UI hiển thị “Chưa có ảnh” và nút chọn lại.
- Retention: temp file dọn sau khi import/commit; bản chính và backup theo phiếu/chính sách.

**Không có full media permission** không đồng nghĩa không có image data processing. Store disclosures vẫn phải xem upload backend và vendor.

### 30.3. Quyết định cho US-02: điểm khảo sát

Product ban đầu ghi “cần GPS”. Sau review:

- Cho user **chọn site trên danh sách/kéo ghim trên bản đồ**.
- Có nút “Lấy vị trí hiện tại” tùy chọn, chỉ thực hiện một lần khi user bấm.
- Đề xuất coarse/approximate cho nhu cầu nhận diện khu vực; precise chỉ nếu quy trình khảo sát có tiêu chí sai số đã được phê duyệt.
- Không dùng background location, không theo dõi đường đi, không lưu mọi GPS points.
- Store: chỉ một coordinate đã xác nhận, timestamp và accuracy (nếu cần provenance), không lưu 60 location samples.
- User từ chối hoặc location service tắt: nhập địa chỉ/site ID thủ công, không giả GPS.
- Server dùng account/tenant để phân quyền đối với phiếu/tọa độ.

Kết quả: **bản đầu sản phẩm không cần background location**. Nếu roadmap đòi geofencing/nhiều điểm tự động trong nền, mở review mới với purpose và quyền phù hợp.

### 30.4. Quyết định cho US-03: quét QR

- Nếu quét trong app bằng camera preview/scanner: Android CameraX + `CAMERA` runtime; iOS AVFoundation + `NSCameraUsageDescription`/camera auth.
- Có thể đánh giá scanner hệ thống/dịch vụ hỗ trợ permissionless tùy môi trường, nhưng availability/SDK privacy/OS behavior cần kiểm chứng; không coi là universal.
- **Không gửi mọi khung camera** lên backend chỉ để lấy QR text. Giải mã on-device, lưu `deviceId`/validation result.
- Không lưu ảnh gương mặt/người bên cạnh trong log hoặc analytics.
- Nếu không có camera/permission: cho nhập mã từ tem, có validation và xử lý lỗi.
- User đóng scanner: giải phóng capture session; không tiếp tục chạy camera background.

### 30.5. Bảng quyết định sau review

| Feature | Quyền rộng ban đầu bị đề xuất | Quyết định tối thiểu | Evidence |
| --- | --- | --- | --- |
| US-01 ảnh | Full photo library read | Photo Picker/PhotosPicker | Picker flow + denied tests |
| US-02 địa điểm | Fine + background location | Manual site; optional foreground/coarse | Location matrix + no background reads |
| US-03 QR | Camera on app launch | Runtime only on scan; manual code fallback | Prompt timing + camera resource test |
| Offline sync | GPS + network | Chỉ đồng bộ dữ liệu đã có qua HTTPS | WorkManager/URLSession tests |
| Analytics | Device identifiers + raw notes | Aggregate/sanitized events hoặc bỏ | SDK/network audit |

### 30.6. Data flow và lưu ngoại tuyến có kiểm soát

~~~mermaid
sequenceDiagram
    participant U as User test-A
    participant OS as Picker / Camera / Location
    participant APP as FieldNotes UI
    participant DB as App-private DB / Files
    participant SYNC as Offline Outbox
    participant API as Backend
    U->>APP: Open F-204
    APP-->>U: Local draft, no sensor prompt
    U->>APP: Attach one photo
    APP->>OS: Open user-mediated picker
    OS-->>APP: Selected photo only
    APP->>DB: Import bounded file, link account A
    U->>APP: Attach location optionally
    APP->>OS: Request foreground location only if chosen
    OS-->>APP: Approximate location or denial
    APP->>DB: Save selected/manual site
    U->>APP: Save draft
    APP->>DB: Atomic local commit + outbox operation
    DB-->>U: Đã lưu ngoại tuyến
    SYNC->>API: Upload later with A's authorized token
    API-->>SYNC: Ack operation/revision
    SYNC->>DB: Mark matching operation SYNCED
~~~

Người dùng **không cấp location hoặc hủy chọn ảnh** vẫn được lưu phiếu. Permission denial không xóa draft hoặc invalidate token nghiệp vụ. Khi user A logout và B login, outbox A không được gửi bằng token B; permission OS còn cấp không thay account policy.

### 30.7. Acceptance criteria cụ thể

| Mã | Điều kiện chấp nhận | Loại test |
| --- | --- | --- |
| AC-01 | Mở app và editor không kích hoạt camera/mic/GPS | Device + SDK audit |
| AC-02 | Chọn một ảnh không xin full library read permission | Android/iOS UI + manifest audit |
| AC-03 | Hủy picker vẫn lưu được F-204 | UI/repository |
| AC-04 | URI tạm mất quyền không làm xóa note/outbox | Fault injection |
| AC-05 | Ảnh upload không mang GPS EXIF nếu policy loại bỏ | Fixture + backend payload |
| AC-06 | Location denied vẫn nhập site ID thủ công | UI/device |
| AC-07 | Reduced/approximate location được gắn nhãn đúng | Device |
| AC-08 | Quét QR xin camera trong ngữ cảnh và dừng khi rời màn | Runtime/lifecycle |
| AC-09 | Thiết bị không camera vẫn tạo được phiếu | Hardware availability |
| AC-10 | Không có background location requests | Static+dynamic instrumentation |
| AC-11 | Account B không thấy/không upload ảnh của A | Auth/storage tests |
| AC-12 | Analytics/crash logs không chứa ảnh/tọa độ/note/token chưa duyệt | Privacy SDK audit |
| AC-13 | Cả Data safety và App Privacy khớp luồng upload thật | Release review |
| AC-14 | File và backup có retention/deletion policy được phê duyệt | Data lifecycle test |
| AC-15 | Android/iOS build cuối không chứa quyền không sử dụng | Manifest/archive audit |

## 31. Decision log: biến review thành lịch sử có thể audit

Không chỉ ghi kết luận, hãy ghi **tại sao**:

~~~text
DEC-PRIV-001 (Approved for FieldNotes v1)
Feature: F02 Attach one existing photo
Options:
  A) Broad media/library read authorization
  B) Android Photo Picker / iOS PhotosPicker
Decision: B
Reason: User needs to attach 1 photo, not enumerate library.
Data: D02 image bytes, D03 EXIF metadata.
Retention: Product/privacy policy ref (to be approved).
Fallback: Cancel selection -> draft still saves.
Security: Private file + account-scoped outbox.
Test: picker cancel, huge image, EXIF strip,
      old URI invalid, logout A/login B.
Review trigger: adding automatic gallery search.
Owner: Android/iOS + privacy reviewers.
~~~

### 31.1. Khi quyết định thay đổi

Nếu F02 trở thành “tự tìm 100 ảnh chụp máy móc trong thư viện”, decision `DEC-PRIV-001` **không còn bao phủ use case**. Cần quyết định mới về access breadth, selected photos/limited library, scan scope, on-device vs server inference, user consent, retention và store declarations.

Không giả định một lần OS grant cho PhotoKit/MediaStore là user đã đồng ý dùng ảnh cũ cho quảng cáo hoặc training model. Purpose mới yêu cầu review mới.

## 32. Anti-patterns và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Thêm mọi permission vào manifest từ đầu | Xin quá mức, tăng review/attack surface | Capability inventory và minimal manifest |
| Xin camera/GPS/mic tại splash | Không rõ mục đích, người dùng từ chối | Xin lúc user trigger feature |
| Coi permission grant = privacy consent | Dùng dữ liệu sai mục đích | Purpose/recipient disclosure riêng |
| Coi permission grant = backend authorization | Lộ dữ liệu khác account/tenant | Server authorization + account isolation |
| Chọn 1 ảnh nhưng xin full library access | Tiếp xúc dư dữ liệu | Photo Picker/PhotosPicker |
| Đưa mọi URI ra worker mà không copy/giữ quyền | Upload fail sau process death | Persistable grant khi hỗ trợ hoặc scoped copy |
| Lưu ảnh lớn vào `@State`/ViewModel | Memory pressure/OOM | File/stream importer, bounded size |
| Không xử lý EXIF | Vô tình lộ GPS metadata | Scrub/limit metadata theo purpose |
| App tắt location nhưng vẫn lưu last GPS làm “hiện tại” | Kết quả sai, thu thập không minh bạch | Timestamp/accuracy + manual fallback |
| Background sync bị gộp với background tracking | Xin vị trí nền không cần | Đồng bộ dữ liệu đã lưu, không đọc GPS |
| Kết nối Internet bị nhầm với Nearby Wi-Fi | Manifest quyền dư | Phân biệt INTERNET và nearby discovery |
| BiometricPrompt bị coi là thu thập biometrics thô | Privacy inventory sai | Ghi device authentication outcome |
| Không test restricted/no hardware | App crash trên một nhóm thiết bị | Availability checks + fallback |
| Lưu permissionGranted vào preferences mãi | Sử dụng API sau khi revoke | Recheck current OS state |
| Một SDK merge thêm READ_CONTACTS mà không ai biết | Review/permission surprise | Merged manifest audit |
| Chỉ đọc SDK docs, không xem network traffic | Bỏ sót collection mặc định | Static + dynamic + vendor evidence |
| Dùng privacy labels của bản app cũ | Khai báo sai release hiện hành | Reconcile data register mỗi release |
| Có `PrivacyInfo.xcprivacy` nên khỏi App Privacy questionnaire | Sai nghĩa vụ phát hành | Tách manifest và store declaration |
| Ghi token, note và ảnh vào crash logs | Dữ liệu nhạy cảm bị truyền cho vendor | Redaction, sampling, review SDK |
| Xóa record DB nhưng giữ mọi thumbnail/temp/outbox | Xóa không đầy đủ | Lifecycle map + deletion tests |
| B dùng token mới để upload outbox A | Cross-account leak | Account-scoped work + epoch checks |
| Plugin cross-platform được tin “tự lo quyền” | Native policy mismatch | Audit Android/iOS implementation |
| Thêm ATT dù app không tracking | User confusion, sai purpose | Chỉ dùng ATT khi applicable |
| Một dialog quyền bị từ chối là khóa cả app | Core workflow không dùng được | Permissionless/manual fallback |
| “Không dùng Internet” để né inventory | Dữ liệu local vẫn nhạy cảm | Kiểm kê cả local processing/storage |
| “Chỉ gửi backend nội bộ” nên bỏ store disclosures | Khai báo không đúng definitions | Đối chiếu định nghĩa Play/App Store |
| Permissions được duyệt từ năm trước nên không review | SDK/OS policy drift | Versioned decision log + release gate |

## 33. Bài tập thực hành

### Bài A — Tạo Data Register từ user story

Một app giao hàng cho phép người dùng “bấm thêm ảnh để xác nhận giao hàng”. Tính năng không cần gallery browsing. Hãy viết **ít nhất 8 field** cho bản ghi dữ liệu ảnh, gồm nguồn, loại metadata, mục đích, nơi lưu local, backend recipient, retention, consent/control và rủi ro. Chọn cơ chế Android và iOS **không yêu cầu full photo library read**.

### Bài B — Phân biệt năm lớp quyền

Với người dùng B chưa có quyền đọc phiếu `F-204` của A nhưng OS đã cấp camera, hãy phân biệt **camera hardware available**, **camera permission**, **user intent**, **backend authorization** và **data purpose approval**. Có được upload ảnh vào F-204 dưới tài khoản B không? Vì sao?

### Bài C — Location coarse hay fine?

Product muốn ghi lại “quận/huyện nơi khảo sát” để phân loại thống kê. Một developer muốn xin precise location liên tục và background location “cho chắc”. Hãy thiết kế **minimum precision**, frequency, retention, fallback và chính sách app background.

### Bài D — Thiết kế permission denial flow

Với tính năng quét QR, user từ chối camera lần đầu, sau đó vào Settings rút quyền khi app đang background. Vẽ state transition/UX khi resume, kiểm tra lại permission ở đâu, và khi không có camera trên emulator thì làm gì?

### Bài E — Android Manifest audit

Ứng dụng chỉ dùng Photo Picker và HTTPS nhưng merged manifest của Release có `READ_MEDIA_IMAGES`, `ACCESS_FINE_LOCATION` và `READ_CONTACTS` do một AAR thêm vào. Bạn cần điều tra những gì trước khi phát hành? Có được xóa mọi permission ngay mà không kiểm tra dependency use case?

### Bài F — iOS purpose string

Viết hai câu `NSCameraUsageDescription` và `NSLocationWhenInUseUsageDescription` cho FieldNotes. Chúng cần thể hiện hành động nào, lợi ích nào và phương án từ chối nào? Có thể viết một câu “để ứng dụng hoạt động tốt hơn” không?

### Bài G — Selected photos và file URI

User chọn một ảnh trên Android nhưng app dự kiến upload khi có mạng sau 24 giờ. URI tạm không còn đọc được sau process restart. Thiết kế import/local copy hoặc persistable grant khi được hỗ trợ, cùng size limit, metadata cleanup, storage/account scope.

### Bài H — Play Data safety khác Android Manifest

Một app không xin `CAMERA` mà user upload ảnh qua picker lên backend. Nó có xử lý dữ liệu ảnh không? Có thể chọn “không collect” chỉ vì không xin permission? Nêu các câu hỏi cần trả lời trước khi điền Play Console.

### Bài I — Apple App Privacy, privacy manifest và ATT

Phân biệt ba đầu việc App Privacy details, `PrivacyInfo.xcprivacy` và `NSUserTrackingUsageDescription`/ATT. Với app không quảng cáo hay tracking nhưng dùng URLSession và PhotosPicker, có cần thêm ATT chỉ để hợp pháp hóa việc user chọn ảnh không?

### Bài J — Dữ liệu bị “ẩn” trong SDK

Một crash reporting SDK ghi cả URL đầy đủ, account ID, nội dung note và ảnh thumbnail vào custom keys, rồi gửi về vendor. Vì sao inventory chỉ liệt kê “Crash diagnostics” là chưa đủ? Thiết kế cách audit và redaction.

### Bài K — Xóa dữ liệu khi offline

User xóa phiếu F-204 khi offline; app đã có attachment local, thumbnail, outbox PENDING và bản server cũ. Hãy vẽ deletion flow phân biệt “đã yêu cầu xóa trên máy”, “đang chờ xóa server”, “server xác nhận” và retention exceptions. Những dữ liệu nào không thể tuyên bố đã xóa ngay?

### Bài L — Chuyển tài khoản và quyền hệ điều hành

Camera permission vẫn granted sau logout A/login B. Một worker giữ ảnh F-204 của A trong outbox. Nêu 5 điều kiện để worker **không** gửi ảnh đó bằng token B và cách test race callback đến muộn.

### Bài M — Cross-platform plugin

Một plugin Flutter thêm quyền microphone vào Android manifest nhưng Info.plist iOS không có `NSMicrophoneUsageDescription`; màn hình chính của app không có chức năng record. Bạn cần kiểm tra gì ở code/plugin/native bridge, manifest, entitlement, runtime behavior và privacy declarations?

### Bài N — Bảo mật metadata

Một ảnh “thiết bị tại kho” có EXIF GPS, camera serial và timestamp. Product chỉ cần chứng minh vết nứt trên bề mặt thiết bị. Hãy thiết kế pipeline xử lý để loại metadata không cần, giới hạn kích thước và retention, nhưng vẫn giữ đủ bằng chứng nghiệp vụ.

### Bài O — Danh mục trước khi viết code

Một tính năng mới yêu cầu quét thiết bị qua BLE và tự động liên kết vị trí. Lập hai dòng **Capability Register** và **Data Register**, so sánh Android 11/12+/13+ với iOS CoreBluetooth/Core Location ở mức các nhóm permission cần nghiên cứu, và nêu trường hợp BLE scan suy ra vị trí.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Photo Picker/PhotosPicker, ảnh người dùng chọn, EXIF, account association, local copy, upload recipient, retention và xóa; không full gallery permission.
- **B:** OS cấp camera chỉ cho phép dùng camera theo API; user intent riêng; backend phải authorize B với F-204; purpose không tự thay đổi. Không dùng token B để upload ảnh cho phiếu thuộc A.
- **C:** Chọn nhập quận/huyện hoặc coarse/approximate một lần khi user chủ động; không tracking nền; retention đủ mục đích, chỉ precision cần thiết. Không xin fine nếu coarse đủ.
- **D:** Check OS current state khi trigger/resume; restricted/denied → nhập mã thủ công; camera missing → ẩn/scanner unavailable + manual entry. Không re-request liên tục.
- **E:** Xem Merged Manifest variant Release, SDK owner, thực tế code/SDK access và policy, remove/override permission có kiểm soát sau khi xác minh không phá core function; kiểm lại Data safety.
- **F:** Nêu chính xác “quét mã trên tem thiết bị” hoặc “điền vị trí khi bạn bấm Gắn địa điểm”; có fallback; không dùng purpose string chung chung che việc truy cập.
- **G:** Scoped importer stream/copy sang app-private file khi cần, giữ account/operation ID, dọn temp/EXIF, xử lý storage full và revoked URI, không giữ bytes khổng lồ trong RAM.
- **H:** Picker không xin broad permission nhưng ảnh vẫn được app xử lý/upload. Xác định off-device collection, retention, linked identity, third-party processors và disclosure exceptions theo Play definitions.
- **I:** App Privacy details là thông tin công bố; `xcprivacy` là privacy manifest/required reason APIs; ATT dành cho tracking theo định nghĩa Apple. Không cần ATT chỉ vì PhotosPicker.
- **J:** Custom keys có thể chứa PII, auth/account và sensitive image metadata; audit payload/SDK behavior, redaction config, retention/vendor, test with synthetic data, update disclosures.
- **K:** Local delete có thể làm ngay theo approved policy; server deletion cần authorized network ack, cache/backup/CDN/outbox cần đánh giá riêng. Không hứa xóa remote đã xong khi offline.
- **L:** Account/tenant scoping, session epoch, token audience, outbox isolation, backend ownership, worker guard trước upload; test logout A/login B khi A response đang chờ.
- **M:** Plugin transitive permission có thể không dùng; audit behavior và loại bỏ nếu không cần. Nếu có record microphone trên iOS, thiếu usage description có thể gây lỗi runtime/review; không chỉ thêm key cho có.
- **N:** Import có size/type limits, strip GPS/camera serial nếu không cần, copy bounded file, kiểm output và checksum khi cần; giữ ảnh chứng cứ theo policy, không lưu tất cả raw duplicates.
- **O:** Android BLE scan/connect permissions phân theo API level và location use; iOS CoreBluetooth purpose key/state và location permission riêng khi thật sự đọc GPS. Ghi rõ minimum scope, owner, data recipients và fallback, không copy permission list mù.

</details>

## 34. Tự đánh giá chất lượng bản kiểm kê

Một bảng inventory không nên được xem là “xong” chỉ vì có tên API. Có thể chấm **0–2 điểm mỗi tiêu chí**; cách chấm là công cụ học tập, không thay security/privacy review chính thức:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
| --- | --- | --- | --- |
| **Purpose rõ** | “Cần cho app” | Có feature chung | Gắn hành động, giá trị người dùng, purpose cụ thể |
| **Minimum access** | Toàn quyền mặc định | Có cân nhắc | Có alternative + lý do chọn scope tối thiểu |
| **Data coverage** | Chỉ dữ liệu chính | Có local/server | Có metadata, logs, caches, backups, SDKs |
| **Recipient/retention** | Không biết | Ghi chung chung | Ghi nơi nhận, owner, thời hạn và delete policy |
| **Platform mapping** | Sao chép Android/iOS như nhau | Có API/manifest | Có version/limited/denied/unavailable cases |
| **Authorization** | Chỉ dựa OS permission | Có account | Backend ownership, account switch, lifecycle |
| **Evidence/test** | Không test | Có happy path | Deny/revoke/partial/device/SDK/data flow verified |
| **Release controls** | Không có | Có file khai báo | Merged manifests, privacy labels và change trigger |

**Thang điểm tối đa 16:** 0–7 nghĩa là cần thiết kế lại; 8–12 còn lỗ hổng; 13–16 đủ cơ sở để vào vòng review thực tế, **không có nghĩa tự động tuân thủ mọi luật/quy tắc nền tảng**.

### 34.1. Một ví dụ tự chấm

`F02 — Chọn 1 ảnh` có photo picker, account-scoped app-private file, đã bỏ GPS EXIF và có retention/deletion, nhưng nhóm **chưa biết crash SDK có ghi file URI hay không**. Khi đó không thể chấm trọn điểm ở data coverage/evidence: phải hoàn thiện SDK audit trước release.

### 34.2. Bàn giao cho QA và privacy reviewer

Bản giao tối thiểu là một ma trận liên kết:

~~~text
Feature F02
  -> Capability CAP-PHOTO-01
  -> Data D02, D03
  -> Android Photo Picker / iOS PhotosPicker
  -> Manifest/Info.plist expectation
  -> Reviewer decision DEC-PRIV-001
  -> Test cases AC-02, AC-03, AC-04, AC-05
  -> Play Data safety and Apple App Privacy answers
  -> Runtime SDK/network audit evidence
~~~

Có thể lưu các bản ghi này trong issue tracker/review artifact phù hợp, nhưng **bài này không tạo file quản lý bổ sung**. Trong workflow tạo nội dung, đây là mẫu tài liệu để người học áp dụng.

## 35. Checklist thực hành và review trước release

**Feature và dữ liệu**

- [ ] Mỗi feature có purpose cụ thể và Data IDs/Capability IDs.
- [ ] Đã liệt kê dữ liệu nhập, sensor, dẫn xuất, metadata, cache, logs, backup, export.
- [ ] Có quyền sử dụng tối thiểu, frequency/precision/scope/retention.
- [ ] Ưu tiên user picker, manual input hoặc app-scoped API thay broad permission khi phù hợp.
- [ ] Không thêm quyền “để dành” cho feature chưa triển khai.
- [ ] Có recipient/processor/SDK audit, data flow và deletion policy.
- [ ] Có data owner, reviewer và evidence link/test rõ.
- [ ] Dữ liệu personal/sensitive được bảo vệ theo threat model.

**Android**

- [ ] Chỉ khai báo permissions/uses-feature thực sự cần trong **merged Release manifest**.
- [ ] Khớp minSdk/targetSdk/OS API với cách xin permission.
- [ ] Android 13+ `POST_NOTIFICATIONS` chỉ xin khi feature cần.
- [ ] Photo Picker/SAF được ưu tiên thay full photo/media access.
- [ ] Nếu dùng gallery riêng, xử lý Android 14+ selected photos/limited access.
- [ ] Location coarse/precise/background được quyết định theo requirement.
- [ ] BLE/Wi-Fi nearby được phân biệt với INTERNET.
- [ ] Runtime permission được check tại điểm sử dụng, không lưu booleans vĩnh viễn.
- [ ] Có rationale, denial/restricted/no hardware/one-time/auto-reset tests.
- [ ] Không đưa file bytes/raw token vào Worker input hoặc logs.

**iOS**

- [ ] Final Info.plist có đúng localized usage descriptions khi dùng protected resources.
- [ ] PhotosPicker được dùng khi chỉ cần user-selected media; không xin full PhotoKit access vô cớ.
- [ ] Location dùng When In Use/reduced accuracy khi đủ, không xin Always cho offline sync.
- [ ] CoreBluetooth, mic, camera, local network, HealthKit và các entitlement được kiểm theo use case.
- [ ] App Tracking Transparency chỉ bật khi tracking applicable.
- [ ] `PrivacyInfo.xcprivacy` và required reason API declarations khớp code/SDK.
- [ ] App Privacy details khớp dữ liệu thực tế được app và third parties thu thập.
- [ ] Test NotDetermined/Denied/Restricted/Limited/revoked/device unavailable.
- [ ] Không coi một SwiftUI scene/window là permission/session authority toàn app.

**Offline, bảo mật và vận hành**

- [ ] Local draft vẫn lưu được khi photo/location/camera optional bị từ chối.
- [ ] File URI/bookmark expiry và import failure có UX/fallback.
- [ ] EXIF/GPS/PII trong ảnh, logs và crash reports được giảm/lọc theo purpose.
- [ ] Outbox account A không upload dưới account B.
- [ ] Permission OS không bị coi là quyền đọc/sửa phiếu từ backend.
- [ ] Background task không tự truy cập sensor ngoài mục đích.
- [ ] Delete/retention xử lý local, server, temp, cache, backup, vendor theo contract.
- [ ] Có test data flow/network SDK và không dùng dữ liệu khách hàng thật.
- [ ] Store disclosures, privacy policy và in-app notices được cập nhật khi thay đổi data practices.
- [ ] Bản Release/TestFlight-like đã được kiểm trên device đại diện và OS versions hỗ trợ.
- [ ] Inventory có version/owner và trigger review khi feature, SDK, target SDK hoặc data recipient đổi.

## 36. Tổng kết

- **Quyền và riêng tư bắt đầu trước code**: hãy liệt kê nhu cầu của feature, nguồn dữ liệu, API thiết bị, người nhận và retention trước khi viết manifest/Info.plist.
- **Capability, OS permission, business authorization, mục đích sử dụng và store disclosure là các lớp khác nhau**. Một lớp được cho phép không thay lớp còn lại.
- **Giảm quyền hiệu quả nhất bằng thay đổi thiết kế**: Photo Picker/PhotosPicker, nhập thủ công, coarse location và xử lý on-device thường có giá trị hơn chỉ viết lời giải thích cho một quyền rộng.
- **Inventory phải bao trùm metadata và bản sao**: EXIF, thumbnail, cache, logs, SDK, outbox, backup và dữ liệu do server giữ.
- **Android và iOS có các cơ chế riêng**; OS/target versions, one-time/limited permissions, entitlements, privacy manifests và background restrictions ảnh hưởng quyết định.
- **Permissions có thể đổi sau khi app đã chạy**; phải có UI fallback, recheck lifecycle và xử lý camera/location/URI không sẵn sàng.
- **SDK và plugin có thể thêm quyền hoặc gửi dữ liệu** dù code ứng dụng không tự làm; audit merged manifest, archive và network behavior trên build cuối.
- **App Privacy/Data safety phản ánh data flow thực**, không thể suy chỉ từ danh sách quyền.
- **Offline-first không đồng nghĩa thu thập nền**: WorkManager/URLSession có thể gửi dữ liệu đã được user lưu mà không cần GPS/camera/mic liên tục.
- **Mỗi inventory entry cần owner, evidence và review trigger** để bản phát hành sau không làm thay đổi privacy practices âm thầm.

Câu hỏi quan trọng khi thiết kế ứng dụng di động không phải **“Xin được quyền nào?”**, mà là **“Người dùng muốn hoàn thành việc gì, cần quyền và dữ liệu ít đến mức nào, và chúng ta có thể chứng minh toàn bộ vòng đời dữ liệu đã được kiểm soát không?”**.

## Tài liệu tham khảo chính thức

- Android Developers — [Minimize your permission requests](https://developer.android.com/privacy-and-security/minimize-permission-requests).
- Android Developers — [Request runtime permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [Permissions overview](https://developer.android.com/guide/topics/permissions/overview).
- Android Developers — [Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).
- Android Developers — [Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
- Android Developers — [Grant partial access to photos and videos](https://developer.android.com/about/versions/14/changes/partial-photo-video-access).
- Android Developers — [Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions).
- Android Developers — [Request background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background).
- Android Developers — [Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions).
- Android Developers — [Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission).
- Android Developers — [Network security configuration](https://developer.android.com/privacy-and-security/security-config).
- Android Developers — [WorkManager for persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [Android Keystore System](https://developer.android.com/privacy-and-security/keystore).
- Google Play Console Help — [Provide information for Google Play's Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469).
- Apple Developer — [Protected resources](https://developer.apple.com/documentation/bundleresources/protected-resources).
- Apple Developer — [Requesting access to protected resources](https://developer.apple.com/documentation/uikit/requesting-access-to-protected-resources).
- Apple Developer — [PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
- Apple Developer — [Delivering an enhanced privacy experience in your Photos app](https://developer.apple.com/documentation/photokit/delivering-an-enhanced-privacy-experience-in-your-photos-app).
- Apple Developer — [Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media).
- Apple Developer — [Choosing Location Services authorization](https://developer.apple.com/documentation/bundleresources/choosing-the-location-services-authorization-to-request).
- Apple Developer — [NSLocalNetworkUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nslocalnetworkusagedescription).
- Apple Developer — [App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/).
- Apple Developer — [Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files).
- Apple Developer — [Required reason APIs](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api).
- Apple Developer — [User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain-services).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- OWASP — [Mobile Application Security Verification Standard (MASVS)](https://mas.owasp.org/MASVS/).
