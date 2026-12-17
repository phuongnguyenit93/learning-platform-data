# Xác minh bản cập nhật đã ký cài lên bản cũ mà vẫn giữ dữ liệu

## 1. Bối cảnh: APK mới cài được chưa đủ để nói người học không mất ghi chú

Một ứng dụng Android **Sổ tay khóa học** được xây dựng bằng **Kotlin và Jetpack Compose**. `ViewModel` quan sát dữ liệu từ `Room` qua `Flow`; người học ghi chú khi offline, ứng dụng lưu một `outbox` trong Room rồi dùng `WorkManager` để đồng bộ khi có mạng. Một số lựa chọn như chế độ hiển thị hoặc sắp xếp được lưu trong `DataStore`; tài liệu người học đã chọn được lưu trong thư mục nội bộ của ứng dụng.

Nhóm chuẩn bị chuyển phiên bản phát hành cũ `versionCode=120` sang `versionCode=121`. Lập trình viên nói: “Em đã cài APK mới, mở lên thấy màn hình Compose bình thường, vậy cập nhật đạt”. Nhưng kết quả đó **chưa chứng minh**:

- APK mới có thể **cập nhật trực tiếp bản cũ**, thay vì chỉ cài mới sau thao tác gỡ ứng dụng;
- bản mới được ký bằng **đúng app-signing identity** để Android chấp nhận update;
- `applicationId` không bị thay bằng suffix của bản debug/staging;
- `Room` đã migrate schema đúng, không xóa bảng ghi chú hoặc hàng đợi đồng bộ;
- `DataStore`, file nội bộ và trạng thái đăng nhập còn hoạt động như yêu cầu;
- mutation đang chờ vẫn có **cùng identity và payload**, tránh gửi lặp sau khi khởi động lại;
- người dùng đang sử dụng app từ **Google Play App Signing** cũng nâng cấp được, chứ không chỉ máy có bản APK self-signed riêng.

Bài **“Xác minh bản cập nhật đã ký cài lên bản cũ mà vẫn giữ dữ liệu”** thuộc chương **Ký và đóng gói**, mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Nội dung gắn với quy trình xây dựng app bằng Kotlin/Jetpack Compose, quản lý state trong ViewModel, lưu trữ Room, đồng bộ WorkManager, kiểm thử trên thiết bị và phát hành Google Play.

**Mục tiêu thực hành:** xây dựng một **upgrade-in-place test có bằng chứng** từ **bản cũ thật đã cài** → **dữ liệu sentinel được tạo trên bản cũ** → **cài bản mới đè lên** → **đọc lại dữ liệu trên bản mới**, và biết phân biệt lỗi chữ ký, package, version với lỗi migration/khởi tạo sau cài.

### 1.1. Sau bài này người học có thể

1. Giải thích ba điều kiện nhận dạng bản cập nhật của Android: `applicationId`, signing certificate/proof-of-rotation và `versionCode`.
2. Phân biệt **upload key**, **app signing key**, private key, keystore, certificate và SHA-256 fingerprint.
3. Phân biệt **APK cài được**, **AAB dùng để phân phối**, **APK splits**, file được Play ký và APK ký cục bộ.
4. Dùng `apksigner verify --print-certs`, `aapt dump badging` hoặc `apkanalyzer` cùng ADB để kiểm tra đúng artifact và bản đã cài.
5. Thực hiện `adb install -r` trên thiết bị thử mà **không uninstall/clear storage** giữa hai bản.
6. Tạo bằng chứng trước/sau cho Room records, schema, DataStore settings, file nội bộ, pending outbox và UI state.
7. Test đường migration Room và kiểm soát nguy cơ `fallbackToDestructiveMigration`.
8. Phân biệt dữ liệu **còn trên đĩa** với dữ liệu **được UI đọc/diễn giải đúng** và dữ liệu **đã sync lên server**.
9. Nhận diện lỗi `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, `INSTALL_FAILED_VERSION_DOWNGRADE`, package mismatch, missing split và Play signing mismatch.
10. Thiết kế test local APK, Play Internal Testing, multi-user/work profile và các phiên bản nguồn cũ cần hỗ trợ.
11. Chọn tiêu chí release gate để chặn mất dữ liệu và tránh workaround gỡ ứng dụng rồi cài lại.
12. Giải các bài tập timeline và bảng pass/fail với dữ kiện, đầu ra và đáp án rõ.

### 1.2. Fixture dùng xuyên suốt

Các ID trong bài là **giả lập**, không liên quan tài khoản người học thật:

~~~text
Application ID:          com.example.studyjournal
Old release:             versionCode=120, versionName=1.2.0
New release:             versionCode=121, versionName=1.2.1
Old Room schema:         3
New Room schema:         4
Expected app signing:    cert C (SHA-256 fingerprint giả định)
DataStore preference:    theme=dark, sort=modified_desc
Internal file:           filesDir/drafts/N-42.txt
Room note:               N-42 body="Ôn StateFlow", localRevision=8
Pending outbox:          op-8 / N-42 / rev8 / bodySnapshot="Ôn StateFlow"
Account scope:           account-A (fixture test)
Server at start:         chưa ACK op-8
~~~

**Quan trọng:** những ký hiệu `cert C` và `op-8` chỉ là tên gợi nhớ. Không chứa khóa riêng, token hoặc certificate SHA-256 thật trong ví dụ. Mỗi bài tập cuối có thể bổ sung dữ kiện riêng; không cộng những ca độc lập với nhau.

## 2. Hai lớp thành công: PackageManager chấp nhận update và app giữ đúng dữ liệu

### 2.1. Điều kiện nhận bản cập nhật trên Android

Tài liệu Android Developers **How app updates work** mô tả Android nhận bản cập nhật khi:

1. `applicationId` của bản mới **trùng** bản đã cài;
2. signing certificate **trùng**, hoặc có **proof-of-rotation hợp lệ được nền tảng tương ứng hỗ trợ**;
3. `versionCode` của bản mới **lớn hơn hoặc bằng** bản đã cài; một số trường hợp cần người dùng chấp thuận.

~~~mermaid
flowchart TD
    A["Thiết bị có versionCode 120"] --> B{"applicationId bản mới trùng?"}
    B -->|"Không"| C["Ứng dụng khác: không phải update-in-place"]
    B -->|"Có"| D{"Chữ ký tương thích theo Android?"}
    D -->|"Không"| E["Install update bị từ chối"]
    D -->|"Có"| F{"versionCode hợp lệ?"}
    F -->|"Không"| G["Install bị từ chối / downgrade policy"]
    F -->|"Có"| H["PackageManager có thể cài đè"]
    H --> I["Khởi chạy bản mới"]
    I --> J{"Room/DataStore/files/outbox được giữ và đọc đúng?"}
    J -->|"Không"| K["LỖI dữ liệu / migration / application logic"]
    J -->|"Có"| L["Upgrade-in-place đạt khi các kiểm chứng khác pass"]
~~~

**Định nghĩa hai lớp kiểm thử:**

- **Lớp A — install identity:** hệ thống nhận bản mới là cập nhật cùng ứng dụng.
- **Lớp B — data behavior:** ứng dụng mới vẫn có thể truy cập và sử dụng dữ liệu được sinh ở phiên bản cũ theo hợp đồng.

**Lớp A PASS không kéo theo lớp B PASS.** Một migration sai có thể làm app crash hoặc tự xóa ghi chú **sau khi Android đã cài update thành công**.

### 2.2. `versionCode` bằng nhau vẫn có ngoại lệ, nhưng đừng dùng để chứng minh release

Theo tài liệu Android, nền tảng có thể chấp nhận **bằng** version code trong một số tình huống. Tuy nhiên:

- Quy trình phát hành **Google Play** yêu cầu sử dụng các version codes phù hợp chính sách, bản mới phân phối tới người dùng cần có version code **tăng lên**.
- `adb install -r` cùng version code có thể hữu ích cho vòng debug nội bộ nhưng **không chứng minh** nâng cấp đúng `120→121`.
- Với bản mới `versionCode=119` so với `120`, đó là **downgrade**, không thuộc bài test nâng cấp.
- `versionName` như “1.2.1” chỉ là nhãn hiển thị; Android dùng **integer versionCode** cho logic version, không so chuỗi “1.2.1” với “1.2.0”.

Trong ví dụ này, rule release test là **`121 > 120`**. Đừng làm mờ yêu cầu bằng flag downgrade để biến case bất hợp lệ thành xanh.

### 2.3. `applicationId` không phải `namespace`

Trong Gradle Kotlin DSL, có thể có:

~~~kotlin
android {
    namespace = "com.example.studyjournal.ui"

    defaultConfig {
        applicationId = "com.example.studyjournal"
        versionCode = 121
        versionName = "1.2.1"
    }
}
~~~

- `applicationId` là identity Android/Google Play của app đã cài.
- `namespace` ảnh hưởng tổ chức classes generated trong source/build; đổi nó **không tự đổi application ID**.
- `applicationIdSuffix = ".debug"` hoặc `".staging"` làm package của variant khác đi: `com.example.studyjournal.debug` là **ứng dụng khác**, cài cạnh release, không update release.
- Đổi tên package Kotlin/source folders không tự chứng minh Android identity giữ nguyên; phải **đọc manifest được đóng gói cuối cùng**.

### 2.4. Điều gì được “giữ” khi update-in-place?

Với một **cập nhật đúng identity, cùng user/profile**, Android bình thường giữ private app data directory của ứng dụng (databases, `filesDir`, DataStore preferences, v.v.). Tuy nhiên:

- Code bản mới **có thể tự xóa, thay đổi hoặc không còn đọc được** dữ liệu.
- Migration có thể fail, app crash, hoặc destructive fallback xóa Room tables.
- Đổi đường dẫn/tên file, key DataStore hoặc format có thể làm dữ liệu cũ “biến mất” khỏi logic mới dù bytes vẫn ở đâu đó trên đĩa.
- Một database được encrypt có thể không giải mã được nếu ứng dụng quản lý key sai.
- Dữ liệu trong **cacheDir** chỉ mang nghĩa cache và có thể bị OS dọn, không phải nơi lưu ghi chú quan trọng.
- Files ở shared/external storage do SAF/MediaStore/quyền khác quản lý, không có cùng bảo đảm với private app files.

Bởi vậy khái niệm **“giữ dữ liệu”** phải được kiểm bằng giá trị/record/bytes thực và trải nghiệm người dùng, không chỉ kiểm tra package directory còn tồn tại.

### 2.5. Update không phải backup/restore

Ba tình huống khác nhau:

| Tình huống | App data trong lần kiểm thử | Kết luận |
| --- | --- | --- |
| **Cài đè bản mới đúng identity** | Dữ liệu app cũ thường tiếp tục tồn tại, ứng dụng phải migrate đúng | **Update-in-place** |
| **Uninstall rồi cài lại** | Private app data thường bị xóa; backup/restore nếu có là quá trình khác | **Không chứng minh update** |
| **Xóa dữ liệu ứng dụng/`pm clear`** | Xóa dữ liệu cục bộ của app | **Không chứng minh giữ dữ liệu** |
| **Thiết bị mới khôi phục từ backup** | Phụ thuộc backup rules, user, encryption, restore | **Backup/restore test** |
| **Cài appId có suffix khác** | Hai sandbox riêng, không cùng app | **Side-by-side install** |

Nghiêm cấm dùng **uninstall → install** làm “sửa nhanh” khi `INSTALL_FAILED_UPDATE_INCOMPATIBLE` xuất hiện trên thiết bị thử cần bảo toàn dữ liệu. Đó là bỏ qua chính failure mode bài đang kiểm tra.

## 3. APK, AAB, split APK và khóa nào thực sự xác định khả năng cập nhật?

### 3.1. Đừng nhầm artifact upload với artifact thiết bị cài

| Artifact | Ai tạo/dùng? | Có cài thẳng bằng `adb install`? |
| --- | --- | --- |
| **APK** | Bộ cài Android, có signature phù hợp | **Có**, nếu APK đơn hợp lệ cho thiết bị |
| **AAB (`.aab`)** | Artifact tối ưu phân phối, Google Play hoặc bundletool sinh APKs | **Không**, AAB không phải APK cài trực tiếp |
| **APK set (`.apks`)** | Bundletool đóng gói APKs theo cấu hình | Dùng **bundletool install-apks**; không `adb install app.apks` |
| **Base/split APKs** | APK theo ABI/density/language/features | Cần bộ splits đúng thiết bị; không chỉ cài một split |
| **Play-distributed APKs** | Google Play sinh từ AAB và ký bằng app signing key | Identity chữ ký của **app trên máy người dùng** |

Google Play App Signing tách **upload key** (để xác thực artifact bạn gửi Google) với **app signing key** (để ký các APK Google phân phối). Đó là điểm cốt lõi khi thử cập nhật một app **đã cài từ Google Play**.

### 3.2. Hai khóa trong Play App Signing

~~~mermaid
flowchart LR
    A["CI: bundleRelease .aab"] --> B["Ký AAB bằng UPLOAD KEY"]
    B --> C["Google Play xác thực upload certificate"]
    C --> D["Play tạo base + split APKs"]
    D --> E["Play ký APKs bằng APP SIGNING KEY"]
    E --> F["Thiết bị: Android kiểm tra signing identity để update"]
~~~

- **Upload private key**: người phát triển bảo vệ và dùng ký artifact upload. Nếu mất/compromised, có quy trình **upload key reset** trong Play Console.
- **App signing private key**: dùng ký APK tới thiết bị; Google quản lý khi dùng Play App Signing. Không đồng nhất nó với upload key.
- **Public certificate/fingerprint**: dùng so sánh identity, đăng ký API integrations. SHA-256 certificate digest có thể công khai; **không chứa private key**.
- **Key alias**: tên entry trong keystore; **không** là identity package. Hai alias khác nhau có thể trỏ tới các keys khác nhau, còn cùng alias không chứng minh cùng key nếu keystores khác.

**Điểm gây lỗi thật:** nếu `old v120` được cài từ Play (ký bằng **Play app signing key C**) còn bạn chạy `adb install -r new-v121.apk` ký bằng **upload key U**, Android có thể báo **`INSTALL_FAILED_UPDATE_INCOMPATIBLE`**, dù AAB upload mới hoàn toàn hợp lệ với Play. Đây **không** phải lỗi Room.

### 3.3. Ba luồng thử nghiệm tách biệt

**Luồng 1 — Local signing key tự quản lý:**

~~~text
old-release.apk signed by test release key K
  -> install on dedicated device -> seed fixtures
new-release.apk signed by SAME test release key K
  -> adb install -r -> verify private app data
~~~

**Luồng 2 — Play App Signing:**

~~~text
Play Internal Testing old release (app signing cert C)
  -> install via Play -> seed fixtures
Play Internal Testing updated release (app signing cert C/approved rotation)
  -> update via Play -> verify private app data
~~~

**Luồng 3 — AAB/bundletool local simulation:**

~~~text
old.aab -> bundletool build-apks with test signing K
        -> bundletool install-apks -> seed
new.aab -> build-apks with SAME test signing K
        -> install-apks on same device -> verify
~~~

Luồng 3 mô phỏng cách tạo và cài các splits theo bundletool, nhưng **không tự xác minh chính sách Play rollout hoặc chữ ký thực của Google Play**. Nếu app có Play Asset Delivery/Feature Delivery, cần theo đúng giới hạn local testing của từng loại delivery; một số **Play Asset Delivery local-test flows không hỗ trợ updates** và yêu cầu uninstall. Chúng **không thể dùng làm bằng chứng upgrade-in-place** của bài này.

### 3.4. Proof-of-rotation không phải “ký key mới tùy ý”

Hệ sinh thái Android hỗ trợ **signing certificate lineage/proof-of-rotation** ở các version/đường phân phối tương thích. Khi khóa được nâng cấp đúng quy trình:

- Android có thể chấp nhận update với lineage hợp lệ; **đừng** chỉ so SHA-256 fingerprints rồi tự kết luận mọi thay đổi key là sai.
- **Một APK ký bằng key mới không có lineage hợp lệ** không tự update được app cũ.
- Android OS version và mức signing schemes quyết định compatibility; cần test trên API matrix sản phẩm hỗ trợ.
- Với Play App Signing key upgrade, Google Play có cơ chế dùng signing key mới trên các thiết bị Android mới và key cũ cho một số OS cũ theo tài liệu hiện hành.
- Cần xác nhận **thực tế cài update và data retention trên device**, không suy từ cấu hình certificate trên Play Console.

**Không tự tạo giả một “certificate rotation” bằng cách đổi `storeFile` hoặc `keyAlias`.** Đây là thay đổi identity nhạy cảm, cần quy trình bảo mật/phát hành riêng.

## 4. Các bất biến cần giữ qua cập nhật

### 4.1. Định nghĩa kết quả test theo bốn tầng

Một upgrade test có bằng chứng rõ:

~~~text
Tầng 1: Bản cũ đã cài thật
    package=com.example.studyjournal
    versionCode=120
    signing identity C/K
    user/profile xác định

Tầng 2: Dữ liệu được bản cũ commit thật
    N-42, theme=dark, draft file bytes hash,
    pending mutation op-8 với bodySnapshot
    bằng chứng readback + timestamp/test marker

Tầng 3: Bản mới update tại chỗ
    adb install -r / Play update thành công
    package identity vẫn như cũ
    versionCode=121, signature compatible
    không uninstall/pm clear giữa hai bản

Tầng 4: Dữ liệu và hành vi sau upgrade
    Room migration 3->4 pass
    N-42 body/revision đúng
    DataStore theme/sort đúng
    file bytes/hash đúng
    op-8 vẫn pending nếu chưa ACK
    WorkManager resume/reconcile an toàn
    UI đọc/hiển thị đúng, không crash
~~~

### 4.2. Bảng các invariant

| Mã | Điều bắt buộc bảo toàn | Oracle |
| --- | --- | --- |
| **UPG-01** | `applicationId` giữ nguyên | App ID của installed package và artifact |
| **UPG-02** | Chữ ký update tương thích | `apksigner`/Play certificate + cài update thật |
| **UPG-03** | Version code tăng từ 120 lên 121 | APK metadata + `dumpsys package` |
| **UPG-04** | Không uninstall/clear giữa test | Test runner log/harness policy |
| **UPG-05** | Note N-42 body và revision được giữ | Room DAO readback |
| **UPG-06** | Migration Room 3→4 có integrity, không destructive | MigrationTestHelper + on-device readback |
| **UPG-07** | DataStore theme/sort còn | DataStore readback |
| **UPG-08** | File nháp bytes còn như cũ | SHA-256 hash/byte compare |
| **UPG-09** | Mutation op-8 chưa ACK vẫn còn | Outbox DAO identity + payload + pending |
| **UPG-10** | Không gửi mutation lặp thành hai hiệu ứng server | Backend idempotency test |
| **UPG-11** | UI Compose/ViewModel hiện đúng dữ liệu và trạng thái | UI semantics + Flow/Repository |
| **UPG-12** | App khởi chạy không crash/ANR sau update | Instrumentation/logcat test |
| **UPG-13** | Auth/session và encryption keys còn dùng được đúng policy | Test login/Keystore behavior, không leak secrets |
| **UPG-14** | Đường Play update đúng cert/splits/version | Play Internal Testing/Test track |
| **UPG-15** | Tài khoản khác không nhìn thấy dữ liệu cũ sai scope | Account switching test |

**Điều kiện đủ của bài không phải “app launch PASS” mà là tập invariant phù hợp với release**. Ghi rõ trường hợp không áp dụng, không đánh dấu mọi item PASS bằng mặc định.

### 4.3. Một bản update có thể vừa giữ file vừa làm mất nội dung khỏi UI

Giả sử `N-42` vẫn nằm trong Room nhưng code mới:

~~~kotlin
// Minh họa lỗi logic: thay vì đọc đúng account,
val visibleNotes = noteDao.observeNotes(
    accountId = "wrong-account"
)
~~~

Người học thấy danh sách rỗng. Android và SQLite đã giữ dữ liệu, nhưng sản phẩm vẫn thất bại **UPG-11/UPG-15**. Test phải đọc cả **nguồn dữ liệu** lẫn **màn hình**, không chọn một phía.

### 4.4. Tính đúng và tính bền vững của WorkManager khác nhau

Ứng dụng mới có thể đổi tên Worker class, input data keys hoặc WorkManager configuration. Một job persisted cũ có thể không chạy được sau update nếu class bị đổi mà không có tương thích. Nhưng **Room outbox mới là nguồn sự thật** cho mutation chưa ACK.

Thiết kế nên có:

- On-start/re-login/reconnect **reconciliation** kiểm tra Room pending.
- Worker mới có khả năng đọc payload cũ/migrate nếu format thay đổi.
- Retry dùng **cùng mutationId** nếu server commit trước update nhưng ACK bị mất.
- Không đặt toàn bộ payload quan trọng chỉ trong WorkManager `Data`, ViewModel RAM hay một pending WorkRequest.
- Không coi `WorkInfo.SUCCEEDED` là bằng chứng `op-8` đã được server ACK; kiểm tra Room state và backend.

Bằng chứng update pass phải xét **giữ dữ liệu** cả khi job cũ không được OS khởi chạy ngay trong cửa sổ test.


## 5. Thiết kế dữ liệu sentinel trước khi cập nhật

### 5.1. Sentinel là gì?

**Sentinel** là một giá trị thử đặc trưng được bản **cũ** ghi vào đúng hệ thống lưu trữ của app, giúp nhận ra mất hoặc thay đổi dữ liệu sau upgrade. Sentinel phải:

- không chứa dữ liệu cá nhân thật;
- có identity ổn định, ví dụ `noteId=N-42`, `mutationId=op-8`;
- có giá trị không trùng giá trị mặc định của app mới, để **không thể tạo lại một cách tình cờ**;
- được **commit và đọc lại trên bản cũ** trước khi cài bản mới;
- có oracle rõ: text, numeric revision, boolean pending, hash file;
- được kiểm tra qua **cùng tài khoản/test user profile** trước và sau upgrade.

Nếu bạn tạo sẵn dữ liệu trực tiếp bằng code **bản mới** rồi mở version 121, bạn đang kiểm tra khởi tạo ở version 121, **không phải đọc lại dữ liệu của version 120**.

### 5.2. Manifest sentinel tối thiểu

| Storage | Sentinel tạo ở v120 | Oracle sau v121 |
| --- | --- | --- |
| **Room `notes`** | `N-42`, body `"Ôn StateFlow"`, rev8 | Body/revision giữ nguyên |
| **Room `outbox`** | `op-8`, rev8, payload B, pending | MutationId/payload vẫn còn nếu chưa ACK |
| **DataStore** | `theme=dark`, `sort=modified_desc` | Đọc đúng hai giá trị, không fallback về default |
| **Private file** | `filesDir/drafts/N-42.txt` ghi bytes cố định | SHA-256 bằng hash trước update |
| **User account scope** | `account-A` (test fixture) | Dữ liệu không bị lẫn account-B |
| **UI visible state** | Card note hiện Pending | Sau update hiện Pending, không giả Synced |
| **Local settings** | App bar/sort order từ DataStore | Màn render đúng settings cũ |

Không dùng `cacheDir` làm sentinel bất khả mất; OS có thể xóa cache độc lập với update. Nếu sản phẩm lưu document bằng SAF, cần bài test quyền `Uri`/persistent grants khác; không lấy test `filesDir` làm bằng chứng đủ cho mọi nơi lưu trữ.

### 5.3. Timeline an toàn trên thiết bị chuyên dụng

~~~mermaid
sequenceDiagram
    participant Q as QA Harness
    participant PM as Android PackageManager
    participant Old as Old app v120
    participant DB as App private data
    participant New as New app v121

    Q->>PM: Cài old APK/splits trên test device
    PM->>Old: Khởi chạy v120
    Q->>Old: Seed note N-42 + outbox op-8
    Old->>DB: Commit Room, DataStore, private file
    Q->>Old: Đọc lại manifest & file hash
    Note over Q,DB: Không uninstall, không clear, không đổi user
    Q->>PM: Install update -r (đúng cert/appId/vCode)
    PM->>New: Bản v121 thay code, giữ app data
    New->>DB: Room migrate 3 -> 4
    Q->>New: Verify Room/DataStore/file/UI/outbox
    Q->>PM: Check installed package v121
    Note over Q,New: PASS nếu install identity + data invariants
~~~

**Thứ tự bắt buộc:** seed + readback trên **old app** rồi mới cài **new app**. Thứ tự ngược lại sẽ không phát hiện migration làm hỏng dữ liệu.

### 5.4. Bằng chứng trước update phải thật và độc lập

Một fixture record:

~~~text
testRunId=upgrade-2026-001  (giả định)
deviceSerial=qa-device-01
userProfile=primary-user-0
installedAppId=com.example.studyjournal
installedVersionCode=120
signingCertSha256=<redacted or stored test cert fingerprint>
roomSchemaVersion=3
noteId=N-42
noteBodySha256=<hash of fake note body>
localRevision=8
pendingSync=true
mutationId=op-8
outboxBodySnapshotSha256=<hash of fake payload>
theme=dark
sort=modified_desc
privateFileSha256=<sha256 of fake draft file>
expectedServerAckForOp8=false
~~~

Có thể giữ **hash + marker + kiểm tra giá trị fake** trong test artifact thay vì lưu nguyên nội dung người học. Chỉ dùng hash cho dữ liệu có fixture công khai/không bí mật; với dữ liệu thật entropy thấp, hash có thể bị đoán ngược qua dictionary attack. Tốt nhất là **không dùng dữ liệu thật**.

### 5.5. Tránh để một Worker “dọn sạch” fixture trước khi update

Nếu WorkManager đang online và backend ACK op8 ở v120 trước khi seed readback, outbox không còn; test “giữ outbox” sẽ không đúng dữ kiện. Có thể:

1. Dùng **test backend** cố định trả retryable hoặc giữ ACK, hoặc test network state phù hợp.
2. Seed mutation ngay khi app offline, kiểm tra outbox còn.
3. Tạm hoãn **test-only sync scheduling**, không ghi đè production behavior.
4. Đánh dấu run invalid nếu op8 đã ACK trước snapshot.

Không sửa app để **luôn** xóa job/queue trên update. Mục tiêu là kiểm tra bảo toàn dữ liệu chưa đồng bộ, không chỉ dữ liệu đã gửi thành công.

## 6. Mô hình Kotlin/Room/DataStore/file có thể dùng trong test

### 6.1. Room entity cũ và mới cần có migration

Mô hình giản lược của note bản cũ:

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val body: String,
    val localRevision: Long,
    val pendingSync: Boolean,
    val pendingMutationId: String?,
    // Cột mới chỉ có ở DB schema 4.
    val archived: Boolean = false
)
~~~

**Lưu ý phiên bản:** class trên mô tả **entity ở bản mới** với `archived`; bản cũ v120/schema3 **chưa có cột này**. Trong test nâng cấp thật, **build v120 từ code/schema3 cũ** và seed dữ liệu qua DAO/ứng dụng cũ; không lấy bản mới sửa entity rồi ép khai báo schema3.

Entity outbox bản mới vẫn giữ payload:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "note_outbox",
    indices = [
        Index(value = ["mutationId"], unique = true)
    ]
)
data class OutboxEntity(
    @PrimaryKey(autoGenerate = true)
    val sequenceId: Long = 0,
    val accountId: String,
    val noteId: String,
    val mutationId: String,
    val localRevision: Long,
    val bodySnapshot: String,
    val createdAtMillis: Long
)
~~~

`sequenceId` là thứ tự local và `mutationId` là identity của thao tác; **không tạo mutationId mới khi chỉ nâng version app**. Nếu migration cần đổi schema outbox, phải giữ đúng mapping account/note/revision/snapshot và idempotency identity.

### 6.2. Migration Room 3→4 không xóa bảng cũ

Ví dụ với **AndroidX Room 2.x API sử dụng SupportSQLiteDatabase**:

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_3_4 = object : Migration(3, 4) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            """
            ALTER TABLE notes
            ADD COLUMN archived INTEGER NOT NULL DEFAULT 0
            """.trimIndent()
        )
    }
}
~~~

Code trên **chỉ minh họa một schema chính xác như fixture**. Một migration thật phải phù hợp `Entity`, indices, foreign keys và exported schemas của dự án. Với **Room 3 hoặc driver-based APIs** có chữ ký/method khác, sử dụng ví dụ và dependency đúng version; không copy API Room 2.x sang Room 3 rồi kết luận migration sai.

Khi khởi tạo database mới:

~~~kotlin
import androidx.room.Room
import android.content.Context

fun openNotesDb(context: Context): NotesDatabase =
    Room.databaseBuilder(
        context,
        NotesDatabase::class.java,
        "study_notes.db"
    )
        .addMigrations(MIGRATION_3_4)
        .build()
~~~

`NotesDatabase` phải được định nghĩa với entities/schemas tương ứng và `version=4` trong build mới. **Tên file `study_notes.db` phải giữ nguyên** nếu dữ liệu cũ lưu dưới tên đó, trừ khi có migration file/database được thiết kế, kiểm thử và backup phù hợp.

### 6.3. Cạm bẫy destructive migration

Không giải quyết thiếu migration bằng:

~~~kotlin
// CỐ Ý NGUY HIỂM nếu ghi chú người học quan trọng:
Room.databaseBuilder(
    context,
    NotesDatabase::class.java,
    "study_notes.db"
)
    .fallbackToDestructiveMigration()
    .build()
~~~

Khi không có migration path, destructive fallback có thể xóa dữ liệu Room rồi tạo lại tables. Android vẫn **cài APK mới thành công**; người dùng sau đó thấy danh sách trống. Ở Room mới, overload/signature của destructive fallback có thể thay đổi; **đừng copy cách gọi mẫu trên như một khuyến nghị triển khai**.

Đối với dữ liệu ghi chú/offline outbox, test phải xem destructive migration là **failure nghiêm trọng**, không như workaround cho schema mới.

### 6.4. DataStore phải giữ tên file và key

Ví dụ Preferences DataStore với tên cố định:

~~~kotlin
import android.content.Context
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore

private val Context.studySettings by preferencesDataStore(
    name = "study_settings"
)

object SettingsKeys {
    val THEME = stringPreferencesKey("theme")
    val SORT = stringPreferencesKey("sort")
}
~~~

Đọc lại từ bản mới:

~~~kotlin
import kotlinx.coroutines.flow.first

suspend fun readSettings(context: Context): Pair<String?, String?> {
    val preferences = context.studySettings.data.first()
    return preferences[SettingsKeys.THEME] to
        preferences[SettingsKeys.SORT]
}
~~~

Nếu bản mới đổi tên DataStore thành `study_settings_v2` hoặc key `theme` thành `ui_theme` mà không migrate, UI có thể quay về mặc định dù file cũ còn. **Test oracle phải kiểm tra giá trị**, không chỉ xem app không crash. Với **Proto DataStore**, cần kiểm thử schema evolution/serializer/corruption policy phù hợp.

### 6.5. File nội bộ cần byte hash, không chỉ tên file

Ví dụ ghi và đọc một file **trong test harness**, không dùng dữ liệu thật:

~~~kotlin
import android.content.Context
import java.io.File
import java.security.MessageDigest

fun draftFile(context: Context): File =
    File(context.filesDir, "drafts/N-42.txt")

fun sha256(bytes: ByteArray): String =
    MessageDigest.getInstance("SHA-256")
        .digest(bytes)
        .joinToString(separator = "") { b ->
            "%02x".format(b.toInt() and 0xff)
        }

fun writeFakeDraft(context: Context, content: String) {
    val file = draftFile(context)
    checkNotNull(file.parentFile).mkdirs()
    file.writeText(content, Charsets.UTF_8)
}

fun draftSha256(context: Context): String =
    sha256(draftFile(context).readBytes())
~~~

Trong quá trình test:

~~~text
old v120:
  writeFakeDraft(context, "Bản nháp #N-42 / seed-8")
  hashBefore = draftSha256(context)
  => lưu hashBefore trong report/test harness ngoài app.

new v121:
  hashAfter = draftSha256(context)
  assertEquals(hashBefore, hashAfter)
  => đồng thời kiểm tra file tồn tại và đọc được.
~~~

Một hash trùng **không chứng minh mọi file đều còn**; nó chỉ chứng minh file được chọn giữ nguyên bytes. Nếu upgrade cố ý **thay đổi định dạng** file, oracle nên kiểm tra content/domain tương đương sau migration, không nhất thiết bit-identical.

### 6.6. Dữ liệu sau upgrade không chỉ là số hàng

Ví dụ:

~~~text
Count notes before = 12, after = 12.
Nhưng body của N-42 bị đổi sang rỗng.
=> Count bằng nhau KHÔNG đủ.

Outbox before = 3, after = 3.
Nhưng op-8 được tái tạo thành op-8-new với payload khác.
=> Count bằng nhau KHÔNG bảo đảm idempotency.

DataStore file vẫn tồn tại.
Nhưng app đọc key khác và hiển thị light thay vì dark.
=> File tồn tại KHÔNG bảo đảm dữ liệu được sử dụng đúng.
~~~

Dùng **value, revision, identity, byte hash, UI state** để bảo vệ invariant, không dựa vào thống kê sơ sài.

## 7. Kiểm tra artifact trước khi chạm vào dữ liệu trên thiết bị

### 7.1. Danh sách trước khi chạy `adb install -r`

- Old APK/AAB cần là **bản v120 thật** tương ứng deployment path.
- New artifact cần dùng **`applicationId=com.example.studyjournal`**, `versionCode=121`, variant release-like.
- Không trộn old Play app signing cert với new local upload cert.
- Nếu có rotated signing key, xác định lineage và OS support trước.
- Xác định **device serial + Android user/profile**; tránh cài nhầm lên máy cá nhân.
- Xác định test plan cho dữ liệu cũ, migration và backup evidence.
- Không yêu cầu lệnh có side effects phá dữ liệu như `adb uninstall`/`pm clear` trong upgrade path.

### 7.2. Build artifact theo variant

Ví dụ trên dự án Gradle Android thông thường (không chạy trong STEP 4):

~~~powershell
# Chạy trong thư mục gốc dự án Android, khi có gradlew.
.\gradlew.bat :app:assembleRelease

# Tạo App Bundle để gửi Play nếu project đã setup signing.
.\gradlew.bat :app:bundleRelease

# Kiểm tra thông tin signing theo variant.
.\gradlew.bat :app:signingReport
~~~

Lệnh build **không được coi là bằng chứng đã ký đúng certificate** cho artifact v121. Kiểm tra **APK cuối cùng** và signed artifact/Play Console certificate.

### 7.3. Khóa signing release không nằm trong mã nguồn

Ví dụ cấu hình chỉ mô tả cách inject values qua môi trường bảo mật:

~~~kotlin
android {
    signingConfigs {
        create("release") {
            storeFile = file(
                providers.gradleProperty("SIGNING_STORE_PATH").get()
            )
            storePassword =
                providers.gradleProperty("SIGNING_STORE_PASSWORD").get()
            keyAlias =
                providers.gradleProperty("SIGNING_KEY_ALIAS").get()
            keyPassword =
                providers.gradleProperty("SIGNING_KEY_PASSWORD").get()
        }
    }

    buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("release")
        }
    }
}
~~~

**Đây là fragment**, không phải `build.gradle.kts` hoàn chỉnh; dự án cần cấu hình plugins/Android/Kotlin và phân quyền CI secrets phù hợp. Không commit private keystore, `gradle.properties` chứa password hoặc export secrets ra public CI logs. Tên `release` trong signing config **không bảo đảm** certificate cuối cùng trùng app đã phân phối.

### 7.4. Đọc identity của APK bằng các tools chính thức

Giả sử SDK build-tools chứa `apksigner` và `aapt`:

~~~powershell
# Dùng đúng apksigner trong SDK build-tools đã pin.
apksigner verify --verbose --print-certs old-release.apk
apksigner verify --verbose --print-certs new-release.apk

# Đọc package/version code đã đóng gói trong manifest.
aapt dump badging old-release.apk
aapt dump badging new-release.apk
~~~

Trong phần `aapt dump badging`, tìm dòng ví dụ:

~~~text
package: name='com.example.studyjournal' versionCode='120'
package: name='com.example.studyjournal' versionCode='121'
~~~

Với `apksigner`, xem **certificate SHA-256 digest**, signature scheme compatibility và mức API mà APK hỗ trợ. SHA-256 fingerprint là **digest của certificate**, không phải private key hoặc checksum của toàn APK.

**Đặc biệt khi rotation:** fingerprints khác nhau chưa đủ để quyết định FAIL nếu APK có signing lineage hợp lệ và OS test support; kiểm chứng bằng **cài update thật + apksigner/lineage metadata**.

### 7.5. Cũng cần kiểm tra APK từ Play

Nếu old được tải từ Google Play, certificate cần so với **App signing key certificate** ở Play Console, không phải **Upload key certificate**. `apksigner verify --print-certs` trên APK tự ký bằng upload key sẽ hiện U; người dùng cài Play APK mang cert C, nên kết quả không đồng nhất là **dấu hiệu cần thay delivery path**.

Không kết luận “upload key sai nên release Play không được” chỉ vì `adb install -r` upload-signed APK thất bại khi update một Play install. Hãy dùng **Play Internal Testing** cho luồng phân phối Play hoặc chuẩn bị locally generated APKs với đúng key mà app cũ trên test device đã dùng.

### 7.6. Xác minh identity không đồng nghĩa giữ dữ liệu

Có thể mọi lệnh trên đều cho:

~~~text
old: appId correct, v120, cert C
new: appId correct, v121, cert C
signature verified

=> PackageManager có thể chấp nhận update.
=> CHƯA chứng minh Room/DataStore/file còn nguyên.
~~~

Bước quan trọng nhất là **lưu snapshot cũ rồi cài đè và so lại dữ liệu**, được hướng dẫn ở mục kế tiếp.


## 8. Quy trình ADB cập nhật đè: từ v120 đến v121 trên cùng thiết bị

### 8.1. Chỉ chạy trên thiết bị/hồ sơ thử nghiệm có quyền

Đây là **bài thực hành có tác động thật lên app đã cài**. Các lệnh minh họa cho QA device đã cấu hình; **không chạy trên máy cá nhân đang chứa dữ liệu quan trọng**. Trong STEP 4 này, không có thiết bị nào được truy cập hoặc lệnh nào được thực thi.

Chuẩn bị:

- Chọn **dedicated test device** hoặc Android emulator phù hợp.
- Xác định serial nếu nhiều thiết bị: dùng `adb -s QA_SERIAL ...`.
- Kiểm tra appId đã cài; nếu máy có app thật với dữ liệu cần bảo vệ, **dừng và chọn thiết bị khác**, không xóa.
- Bảo đảm old v120 và new v121 có signing identity tương thích trên OS thử.
- Tắt mọi **test automation có hành động reset app data** giữa hai bước.
- Lưu test evidence bên ngoài app.

### 8.2. Cài bản cũ trước (chỉ khi dedicated device đang sạch)

Giả định máy test **chưa có** package `com.example.studyjournal`:

~~~powershell
# Có thể thêm "-s QA_SERIAL" khi nhiều thiết bị.
adb devices

# Kiểm tra package trước khi cài old.
adb shell pm list packages com.example.studyjournal

# Nếu chưa cài, cài APK cũ đã được ký K.
adb install old-v120-release.apk

# Đọc thông tin package sau cài.
adb shell dumpsys package com.example.studyjournal
adb shell pm path com.example.studyjournal
~~~

**Không dùng `adb uninstall` trong bước này để “làm sạch” máy đã có package không thuộc test.** Với dedicated device có quyền reset môi trường, clean setup có thể diễn ra **trước khi test bắt đầu**, nhưng log phải ghi rõ `clean setup` khác với `upgrade path`.

`pm path` chỉ trả về đường APK đã cài (thường dưới `/data/app`), **không** chứng minh private data còn. `dumpsys package` cho xem version và package details; format output khác nhau theo Android, không parse cứng một dòng duy nhất.

### 8.3. Mở v120 và tạo sentinel từ UI hoặc test-only harness

Ví dụ thao tác thủ công:

~~~text
1. Launch old v120.
2. Chọn account-A thử.
3. Mở N-42 và lưu text "Ôn StateFlow" khi backend chưa ACK.
4. Chọn theme dark, sort modified_desc.
5. Tạo một file nháp test và xác nhận checksum.
6. Đọc lại từ UI + test-only snapshot:
   note ID, rev8, pending=true,
   outbox op-8/payload, DataStore, file SHA-256.
7. Export snapshot ra secure test report ngoài app.
~~~

QA build có thể seed qua UI automation/test-only commands được bảo vệ; **không** thêm unprotected exported receiver/service vào bản phát hành chỉ để test nhanh. Nếu thử đúng non-debuggable Play app, ưu tiên seed qua **UI sản phẩm**; không giả định `run-as` đọc được private data.

### 8.4. Cài bản mới đè lên bản cũ

~~~powershell
# TUYỆT ĐỐI không uninstall hay pm clear giữa hai bản.
adb install -r new-v121-release.apk

# Nếu trả "Success", tiếp tục xác minh bản đã cài.
adb shell dumpsys package com.example.studyjournal
adb shell pm path com.example.studyjournal
~~~

`-r` yêu cầu **replace existing package mà giữ data** theo cơ chế update. Khi signature/appId/version hợp lệ, đó là thao tác cài đè; **Success không tự chứng minh Room migrate đúng** vì Room có thể chỉ được mở sau khi install.

**Tránh trong bài test update chính:**

~~~text
adb uninstall com.example.studyjournal       <-- XÓA app/private data
adb shell pm clear com.example.studyjournal  <-- XÓA app data
adb install -d new.apk                        <-- downgrade, sai mục tiêu
adb install -t new.apk                        <-- testOnly, không sửa cert
cài variant có applicationIdSuffix khác      <-- hai ứng dụng riêng
~~~

`-d` không ép một update sai thành hợp lệ, và kể cả môi trường debug cho phép downgrade thì Room downgrade không bảo đảm an toàn. `-t` chỉ cho phép cài package `testOnly` khi cần; **không** khắc phục signature mismatch.

### 8.5. Đọc lại v121 và so sentinel

~~~powershell
# Launch bằng launcher intent trên QA device.
adb shell monkey -p com.example.studyjournal 1

# Đọc package version sau update.
adb shell dumpsys package com.example.studyjournal
~~~

Trên UI hoặc test-only evidence extractor:

~~~text
Expected AFTER v121 update:
  installedVersionCode = 121
  currentAppId = com.example.studyjournal
  same Android user/profile
  Room schema = 4
  note N-42.body = "Ôn StateFlow"
  note N-42.localRevision = 8
  note N-42.pendingSync = true
  outbox mutationId = op-8
  outbox bodySnapshot = "Ôn StateFlow"
  DataStore theme = dark
  DataStore sort = modified_desc
  SHA256(filesDir/drafts/N-42.txt) = old hash
  UI note = present, status Pending (if op8 not ACK)
  crash/ANR = none
~~~

Nếu WorkManager được phép gửi op8 sau update và backend trả ACK hợp lệ, **outbox có thể được xóa đúng** và UI chuyển Synced. Trường hợp đó không tự là data loss, nhưng sẽ **không còn phù hợp oracle “pending vẫn còn”**. Hãy:

1. Verify **local retention trước khi backend trả ACK**.
2. Sau đó cho backend ACK và chạy **sync recovery verification**.
3. Kiểm tra **một logical server effect**, đúng mutationId; không xóa mutation mới chưa ACK.
4. Ghi timeline rõ ràng để không nhầm dữ liệu thay đổi hợp lệ với bị mất.

### 8.6. Success criteria phân lớp

~~~text
Install identity:
  [PASS] applicationId + versionCode
  [PASS] compatible signing identity
  [PASS] in-place, no data wipe

Local retention:
  [PASS] note body/revision + schema4
  [PASS] DataStore settings
  [PASS] draft SHA-256
  [PASS] pending outbox op8 before ACK

Recovery:
  [PASS] reconciliation recognizes op8
  [PASS] exactly one logical remote effect
  [PASS] note marks Synced only after correct ACK

UX:
  [PASS] Compose screen + settings
  [PASS] no crash, no cross-account leak
~~~

**“Install SUCCESS, data NOT VERIFIED” khác hẳn “upgrade PASS”**. CI nên thể hiện trạng thái từng nhóm, không gộp một bit xanh.

### 8.7. ADB test không thay UX phân phối thực

`adb install -r` có thể thành công trên developer device; còn cần thử nếu sản phẩm có:

- Play Internal Testing / Play App Signing;
- split APK theo ABI/density/language;
- dynamic feature modules;
- multiple Android user profiles;
- Activity state restoration/foreground update;
- thiết bị Android cũ trong minSdk/targetSdk đã công bố.

Không một lần `adb install -r` nào đại diện cho mọi đường phát hành.

## 9. Thử AAB/split APK và luồng Google Play

### 9.1. Bundletool cho test AAB

AAB phải được chuyển thành APK set trước khi cài:

~~~powershell
# Ví dụ trên máy test, đường dẫn và artifacts giả.
# Phải cung cấp SAME release test signing key K an toàn
# cho cả hai lần build-apks để thực sự test update.
# Dòng dưới CHƯA cung cấp --ks và chỉ mô tả luồng.
java -jar bundletool-all.jar build-apks --bundle=old-v120.aab --output=old-v120.apks
java -jar bundletool-all.jar install-apks --apks=old-v120.apks

# Seed fixture + snapshot ngay trong old app.

java -jar bundletool-all.jar build-apks --bundle=new-v121.aab --output=new-v121.apks
java -jar bundletool-all.jar install-apks --apks=new-v121.apks
~~~

**Lưu ý về signing:** `bundletool build-apks` có thể dùng debug key mặc định nếu không cấu hình `--ks`; vì vậy **đoạn lệnh chưa đủ điều kiện test release identity**. Khi chạy thật phải cung cấp một **test app-signing keystore K nhất quán**, bí mật qua CI/test harness có quản lý (không đưa password vào command logs), rồi verify signer thực trên APKs trước install. Nếu old app là Play-signed, không mặc nhiên dùng upload key trong bundletool.

**Không** giải nén và chọn ngẫu nhiên `base.apk` rồi `adb install -r` nếu app gồm nhiều splits. Dùng `bundletool install-apks` hoặc Play installer theo targeting thiết bị.

### 9.2. Khi nào local bundletool chưa đủ?

Bundletool giúp sinh splits theo ABI/density/locale và mô phỏng một số cơ chế delivery. Nhưng:

- Không tự thử Google Play signing/rollout nếu bạn chỉ dùng local test key.
- Không thay Play internal tester eligibility hoặc track enrollment.
- Không bảo đảm mọi kịch bản Play Asset Delivery `--local-testing` hỗ trợ update; **một số flow local testing yêu cầu uninstall**, nên **không thể** dùng làm bằng chứng upgrade-in-place.
- Không thay backup/restore tests của dữ liệu trên thiết bị khác.

Nếu một local testing flow không hỗ trợ cập nhật, dùng đường APK/splits phù hợp hoặc **Play Internal Testing** để test đúng yêu cầu bảo toàn data.

### 9.3. Xem splits đã cài

~~~powershell
adb shell pm path com.example.studyjournal
~~~

Output có thể gồm `base.apk` và các `split_config` theo thiết bị/language/features. Không giả định mọi AAB tạo cùng một danh sách splits; phải kiểm tra resources/dynamic features app thực sự sử dụng sau update.

### 9.4. Play Internal Testing: đường quan trọng với Play App Signing

1. Publish old v120 trên track test phù hợp (hoặc dùng bản cũ đã được phê duyệt).
2. Tester có quyền/opt-in; Play cài APK **được Play ký bằng app signing identity**.
3. Đọc lại version/cert và seed dữ liệu trong **old v120**.
4. Upload AAB v121 **ký bằng upload key U**, cấu hình track/rollout hợp lệ.
5. Trên **cùng tester/device/profile**, cập nhật bằng Google Play.
6. **Không uninstall**, không reset storage giữa hai lần.
7. Verify Room/DataStore/file/outbox, UI và sync recovery.
8. Nếu Play chưa cài v121, kiểm tra availability/rollout/version trước; **không kết luận data retention FAIL khi update chưa xảy ra**.

Quy trình này là **kế hoạch học tập**, không có release nào được upload hoặc publish bởi bài STEP 4.

### 9.5. Upload certificate và app signing certificate

~~~text
Play Console:
  Upload certificate SHA-256: UUU... (giả định)
  App signing SHA-256:       CCC... (giả định)

Installed Play version:
  signer C (hoặc approved lineage)

Locally built upload-signed new APK:
  signer U; U không mặc nhiên update C.

New Play-distributed APK:
  signer C / approved rotated lineage
  => được xem xét update nếu appId/version hợp lệ.
~~~

Reset **upload key** trong Play Console không thay **app signing key**, và cũng không đồng nghĩa xóa dữ liệu người dùng. Xem hướng dẫn chính thức: [Sign your app](https://developer.android.com/studio/publish/app-signing).


## 10. Kiểm thử Room migration và các phiên bản nguồn đã phát hành

### 10.1. Hai lớp test bổ sung cho nhau

**Migration test** tạo database cũ từ exported schema rồi chạy migration sang schema mới. **Full install-upgrade test** cài **app v120 thật** rồi cài đè **v121 thật** trên cùng Android user/profile.

| Lớp | Bắt lỗi nào? | Không thể chứng minh một mình |
| --- | --- | --- |
| Room `MigrationTestHelper` | SQL/cột/index/foreign keys, thiếu migration path | Signing/appId/installer |
| DAO/Repository integration | Giữ body, revision, outbox, CAS ACK | Máy người dùng có nhận APK update không |
| Full v120→v121 device | PackageManager, private data, app startup, UI | Mọi schema/version từng phát hành |
| Play Internal Testing | App signing/splits/Play install route | Mọi Android API/device |
| Backup/restore scenario | Dữ liệu qua device change/reinstall | Không đồng nghĩa upgrade-in-place |

Cả hai loại test đầu và full device đều cần vì schema đúng trong isolation **không bảo đảm** code khởi động trong app v121 không tự xóa dữ liệu.

### 10.2. Đoạn test migration theo API Room 2.x (phác thảo)

~~~kotlin
// Ví dụ cho Android instrumentation và Room 2.x.
// MigrationTestHelper constructor và driver khác nhau giữa
// các phiên bản; theo đúng tài liệu Room project sử dụng.

@Test
fun migration3To4KeepsNoteAndOutbox() {
    // 1. helper.createDatabase(TEST_DB, 3) dựa trên
    //    exported schema 3 đã được commit trước đây.
    // 2. INSERT note N-42 và op-8 bằng SQL schema 3.
    // 3. close() database version 3.
    // 4. runMigrationsAndValidate(TEST_DB, 4, true, MIGRATION_3_4).
    // 5. SELECT note + outbox sau migration.
    // 6. Assert body, localRevision, mutationId, payload.
    // 7. Assert archived=0, indices và foreign keys hợp lệ.
}
~~~

Để triển khai thực tế:

- Export schema của các bản release cũ vào version control.
- Dùng `androidx.room:room-testing` cho Room 2.x hoặc artifact `room3-testing` tương ứng Room 3.x; **đừng** ghép constructor/framework API của hai thế hệ.
- Build v121 với database `version=4` và đường migrations đúng.
- Dựng dữ liệu cũ theo **schema 3 thực**, không dùng Entity v121 để giả schema3.
- Assert **giá trị cụ thể**, không chỉ “migration không throw exception”.
- Chạy test cho các phiên bản nguồn còn thực tế ở production, không chỉ bản liền trước.

### 10.3. Oracle SQL cho note và outbox

Sau schema3→4:

~~~sql
SELECT accountId, noteId, body,
       localRevision, pendingSync,
       pendingMutationId, archived
FROM notes
WHERE accountId = 'account-A'
  AND noteId = 'N-42';

SELECT accountId, noteId, mutationId,
       localRevision, bodySnapshot
FROM note_outbox
WHERE accountId = 'account-A'
  AND mutationId = 'op-8';
~~~

Oracle tương ứng fixture:

~~~text
notes:
 account-A | N-42 | Ôn StateFlow | 8 | 1 | op-8 | 0

note_outbox:
 account-A | N-42 | op-8 | 8 | Ôn StateFlow
~~~

`archived=0` là giá trị mặc định của cột thêm mới, không phải một yêu cầu từ Android OS. Nếu app chọn default khác, phải cập nhật oracle theo **business migration contract**.

### 10.4. Test đường nâng cấp từ nhiều phiên bản nguồn

Giả sử hiện tại `v121/schema4`, nhưng người học có:

~~~text
v102 / Room schema2  -> v121 / Room schema4
v115 / Room schema3  -> v121 / Room schema4
v120 / Room schema3  -> v121 / Room schema4
~~~

Phải có migration path `2→3→4` cho người dùng v102, `3→4` cho v115/v120, và full binary upgrade tests chọn đại diện. App `versionCode` và Room `version` là **hai trục độc lập**; một số beta releases có thể tạo dữ liệu khác ngay cả khi cùng Room schema number.

Nếu một migration thiếu, Room có thể ném exception khi mở DB; nếu cấu hình destructive fallback, người dùng có thể **mất ghi chú**. Cả hai đều không được đánh dấu PASS cho user-data retention.

### 10.5. Test migration không nhất thiết chứng minh vẫn sync được

Giả sử schema migration giữ `op-8` và `bodySnapshot`, nhưng code Worker v121 đổi JSON serialization rồi gửi sai field sang server. Migration test **PASS**; remote sync vẫn FAIL.

Sau migration cần có integration test:

~~~text
Given:
  Outbox op8/rev8 có payload B từ schema cũ.
When:
  v121 worker đọc mutation, serializes, gửi HTTPS.
Then:
  Backend nhận same logical operation identity.
  Server áp dụng một lần (kể cả retry).
  ACK đúng account/note/revision.
  Room CAS chỉ clear pending của revision được ACK.
~~~

Đây là lý do dữ liệu “còn trong DB” và “vẫn sử dụng được để hoàn thành công việc” là **hai lớp oracle**.

### 10.6. Dữ liệu copy/move vẫn phải atomic

Nếu đổi từ `study_notes.db` sang một database mới, hoặc chuyển DataStore giữa Preferences/Proto:

1. Tạo công cụ migration có transaction/journaling phù hợp.
2. Xác nhận **source** còn cho tới khi **target** đã được ghi và kiểm tra.
3. Có recovery khi app bị kill giữa chừng.
4. Không tạo duplicate mutation identities hoặc dùng lại mutationId với payload khác.
5. Test idempotent re-entry: migration chạy lại không làm hỏng dữ liệu.
6. Chỉ xóa nguồn cũ theo policy sau khi xác nhận thành công và có backup/rollback plan phù hợp.

**Không thực hiện file copy rồi xóa nguồn ngay** như một cách chuyển Room/DataStore không có crash recovery. Cài đặt app có thể xảy ra bất cứ khi nào thiết bị thiếu pin hoặc OS kill process.

### 10.7. Dữ liệu từ đường backup/restore phải được phân loại riêng

Android có Auto Backup, device-to-device transfer và các chính sách backup/exclusion tùy OS/app. Nếu test uninstall rồi reinstall và “vẫn thấy một số settings” do restore, điều đó **không** chứng minh update không xóa dữ liệu. Ngược lại, nếu backup bị disable rồi reinstall mất note, cũng **không** chứng minh update sẽ mất note.

Trong report ghi rõ `installMode=IN_PLACE_UPDATE` hoặc `installMode=RESTORE_NEW_INSTALL`, không gộp những lần chạy này thành một tỷ lệ pass.

## 11. Pending sync/WorkManager sau update: identity mới của binary, identity cũ của thao tác

### 11.1. Lost ACK ngay trước khi bản mới được cài

~~~mermaid
sequenceDiagram
    actor User as Người học
    participant Old as v120
    participant DB as Room Outbox
    participant S as Backend
    participant PM as PackageManager
    participant New as v121

    User->>Old: Save B
    Old->>DB: Commit rev8 + op8
    Old->>S: Send op8
    S->>S: Commit op8 exactly once
    S--xOld: ACK bị mất
    PM->>New: Install v121 in place
    New->>DB: Read same pending op8
    New->>S: Retry op8 same ID/payload
    S-->>New: Idempotent replay ACK8
    New->>DB: CAS clear rev8/op8
~~~

Worker v121 **không được tạo mutationId mới** vì code Worker mới được deploy. Đây vẫn là thao tác `op-8` mà backend có thể đã lưu.

### 11.2. Khi user sửa thêm trước khi ACK cũ về

~~~text
T0  Old v120: Save B -> rev8/op8 pending.
T1  Update to v121.
T2  User Save C -> rev9/op9 pending; outbox op8+op9.
T3  Server ACK op8/rev8.
T4  Conditional SQL WHERE localRevision=8
    AND pendingMutationId='op8' -> 0 row.
T5  Delete only ACKed outbox op8; keep op9 pending.
T6  Send op9/rev9; after correct ACK9, note clean.
~~~

Nếu v121 dùng `UPDATE notes SET pending=0 WHERE noteId=:id` ở T4, nó sẽ làm sạch rev9 **trước khi server ACK**, gây mất trạng thái cần gửi dù app vẫn còn Room file.

### 11.3. Các thay đổi Worker class có thể phá work đã persist

WorkManager lưu WorkSpec/input về công việc đang chờ, nhưng:

- Nếu đổi tên package/class của Worker từ `LegacySyncWorker` sang `NotesSyncWorker`, một work đã persist có thể không instantiate được nếu không có mapping/tương thích.
- Nếu đổi key inputData từ `accountId` sang `accountScope`, Worker mới có thể đọc thiếu input.
- Nếu unique work chain policy đổi, queue có thể bị cancel/failed.
- OS có thể trì hoãn job do constraints/Doze, không hứa chạy ngay sau update.

Vì vậy cần **outbox reconciliation** trên ứng dụng mới, không coi work schedule là dữ liệu cốt lõi. Có thể giữ alias/WorkerFactory mapping có kiểm soát trong giai đoạn chuyển đổi, hoặc migrate/cancel/re-enqueue work cũ theo chính sách test rõ.

### 11.4. Chứng minh phục hồi dù process bị giết

Một ca test:

~~~text
Before:
  Old v120 offline, Room op8 pending.
  Process v120 killed, NOT app uninstalled.

Update:
  Install signed v121 in place.

After:
  Launch v121 offline.
  Note N-42, op8 still present.
  Kill app process again without clearing data.
  Launch v121 offline, verify same op8.

Recover:
  Enable controlled backend ACK.
  ReconcileWork(); Worker sends same op8.
  Server effect count=1, Room pending=false after ACK.
~~~

**Phân biệt kill process với force-stop:** Android có trạng thái stopped/JobScheduler semantics riêng khi force-stop. Không kỳ vọng WorkManager tự chạy trong khi app bị force-stop và chưa được mở lại; điều đó không phải bằng chứng outbox đã mất.

### 11.5. Bảo vệ nhiều tài khoản

Giả sử account-A tạo N-42 trước update, người dùng chuyển account-B ngay sau update:

- UI B không hiển thị note A.
- Worker B không gửi `op-8` của A bằng token B.
- Outbox A không được xóa chỉ vì logout.
- Khi A login lại, có thể tiếp tục op8 theo policy.
- Keystore/DataStore cũng phải có scope phù hợp; một file còn tồn tại nhưng bị app phân quyền đọc sai là regression.

Một upgrade có thể bảo toàn **bytes** mà vẫn gây **lộ dữ liệu**, nên account isolation là **release gate riêng**.

### 11.6. Không đồng nhất việc sync thành công với dữ liệu giữ nguyên lúc snapshot

Với bài kiểm tra `UPG-09`, cần giữ backend chưa ACK cho đến khi chụp snapshot hậu update. Sau đó mở một **giai đoạn sync recovery** riêng. Nếu WorkManager được phép chạy trong khi verify local retention, outbox có thể tự rút đúng; vì vậy “outbox = 0” không đủ để kết luận loss hoặc success nếu thiếu event/ACK log.

Đánh giá bằng **timeline và nguồn sự thật backend/Room**, không bằng đúng một SELECT vào thời điểm ngẫu nhiên.


## 12. Ma trận kiểm thử cập nhật: positive, negative và đường phân phối

### 12.1. Nguyên tắc

Bộ test phải có cả **negative cases** để chứng minh:

- hệ thống từ chối update không cùng signing identity;
- QA không phá data bằng workaround uninstall;
- migration đọc dữ liệu cũ thật;
- pending sync giữ identity/payload qua upgrade;
- Play certificate và splits đúng đường phân phối;
- UI không lộ ghi chú sang account khác.

Các negative cases chỉ chạy trên QA device với dữ liệu thử có thể tạo lại, **không chạy trên thiết bị chứa ghi chú thật**.

### 12.2. Bộ 24 trường hợp mẫu

| Test ID | Trước cập nhật | Kích hoạt | Oracle chính | Priority |
| --- | --- | --- | --- | --- |
| **UPD-01** | v120/K, đầy đủ sentinel | v121/K qua `adb install -r` | Update, giữ Room/DataStore/file/outbox | **P0** |
| **UPD-02** | v120/K | v121 ký key X, không lineage | Install bị từ chối, old app/data còn | **P0** |
| **UPD-03** | appId `com.example.studyjournal` | v121 suffix `.debug` | Ứng dụng riêng, **không tính là update** | **P0** |
| **UPD-04** | v120/K | `versionCode=119` | Downgrade bị chặn trong normal update | P1 |
| **UPD-05** | v120/K | `versionCode=120` | Dù reinstall được, không đáp ứng release v121 | P1 |
| **UPD-06** | Play-signed v120/C | Local upload-signed v121/U≠C | Signature mismatch, không uninstall | **P0** |
| **UPD-07** | Play-signed v120/C | Play Internal Testing v121/C | Cài update và giữ data | **P0** |
| **UPD-08** | v120/K, schema3 | v121 migration 3→4 | Body/revision/default + outbox giữ | **P0** |
| **UPD-09** | v102/K, schema2 | v121 migration 2→3→4 | Dữ liệu từ schema2 còn | **P0** |
| **UPD-10** | v120/K, schema3 | v121 thiếu migration path | Test phát hiện crash/exception | **P0** |
| **UPD-11** | v120/K, schema3 | v121 destructive fallback | Test phát hiện data bị xóa | **P0** |
| **UPD-12** | v120/K, pending op8 offline | Update v121, chưa ACK | Same ID/payload và note pending | **P0** |
| **UPD-13** | Server đã commit op8, ACK mất | Update, retry same op8 | Server 1 effect, clean sau ACK | **P0** |
| **UPD-14** | Pending op8, user edit rev9 sau update | ACK8 về trễ | Không clear rev9/op9 | **P0** |
| **UPD-15** | DataStore dark/modified_desc | Update không đổi key/file | Settings giữ và UI đúng | P1 |
| **UPD-16** | Private file hash H | Update | File còn và SHA-256=H | **P0** nếu là dữ liệu quan trọng |
| **UPD-17** | v120/K foreground | Update/relaunch | Không crash, vẫn thấy dữ liệu | P1 |
| **UPD-18** | Pending old Worker class | Rename/rewrite worker v121 | Reconciliation không mất queue | P1 |
| **UPD-19** | Account A có private note | Update rồi login account B | Không leak A sang B | **P0** |
| **UPD-20** | Encrypted file/Keystore alias | Update key management | Decrypt thành công/migrate an toàn | **P0** nếu critical |
| **UPD-21** | v120/K gồm splits | Update qua APK set/bundletool | Splits hợp lệ, data còn | P1 |
| **UPD-22** | Play track rollout chưa tới tester | Check eligibility | Không gọi data retention FAIL khi chưa update | P1 |
| **UPD-23** | v120/K trong work profile | Update user/profile khác | Không coi đó là cùng sandbox | P1 |
| **UPD-24** | v120 signed old key và có lineage | v121 signed rotated key | API matrix tương thích, giữ data | **P0** khi rotate |

**Ở negative test, PASS không nhất thiết là install success.** UPD-02 **PASS khi Android từ chối APK không tương thích và dữ liệu v120 vẫn được giữ**.

### 12.3. Release gates được nhóm theo invariant

| Nhóm | Điều cần có bằng chứng | Test đại diện |
| --- | --- | --- |
| **Identity** | appId/version/signature/no-wipe | UPD-01–07, UPD-24 |
| **Schema/data** | Room migration, DataStore và file bytes | UPD-08–11, 15–16 |
| **Offline/backend** | pending identity, stale ACK, 1 effect | UPD-12–14, 18 |
| **Security/UX** | account scope, encrypted data, UI state | UPD-17, 19–20 |
| **Delivery** | AAB/splits/Play track, profiles | UPD-07, 21–23 |

Không thay nhóm identity bằng screenshot Compose. Một ảnh màn hình không chứng minh package đã cài đè đúng certificate.

### 12.4. Device/OS matrix có chủ đích

- Android API **thấp nhất được support** để bắt signing scheme/rotation compatibility.
- Android API **cao nhất được support** để bắt package install policy, permissions và targetSdk behavior.
- Các ABI/density/language đại diện khi dùng App Bundle splits.
- Local APK route và Play route nếu phân phối qua Play.
- v120→v121 cùng **oldest supported source schema**.
- Work profile nếu sản phẩm dùng managed devices.
- Key rotation nếu release thật sự rotate.
- Offline→online để kiểm chứng outbox và idempotency.

Không cần tích mọi OS × mọi version × mọi locale nếu chi phí quá lớn và rủi ro không tăng tương ứng. Chọn test có **oracle mạnh** và mở rộng theo lỗi thực.

### 12.5. Phiên bản nguồn lâu đời là rủi ro riêng

Người học dùng `v102/schema2` lâu ngày có thể nhảy lên `v121/schema4` trong một lần. App cần migration chain hợp lệ, DataStore/file backward compatibility, WorkManager input/class compatibility, và khả năng retry mutation cũ **không thay ID**.

Một migration test từ v120/schema3 không chứng minh đường v102/schema2 hoạt động. Hãy chọn các source versions từ **phân phối sản phẩm thật** và lưu fixture tương ứng.


## 13. Chẩn đoán lỗi cài đặt và dữ liệu theo từng tầng

### 13.1. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Tầng lỗi thường gặp | Cách xác minh và xử lý |
| --- | --- | --- |
| **`INSTALL_FAILED_UPDATE_INCOMPATIBLE`** | Signing identity khác, package incompatibility | So appId/cert/lineage; chú ý Play C vs upload U |
| **`INSTALL_FAILED_VERSION_DOWNGRADE`** | New versionCode thấp hơn | Build versionCode cao hơn, không dùng `-d` để né test |
| v121 cài cạnh v120 | `applicationIdSuffix` hoặc đổi appId | So final manifest và package thực |
| **`INSTALL_FAILED_MISSING_SPLIT`** | Split/dependency thiếu | Dùng bundletool full APK set hoặc Play delivery |
| Chữ ký không verify | APK unsigned/corrupted/signing scheme | `apksigner verify` bằng SDK build-tools phù hợp |
| Device từ chối vì SDK/ABI | minSdk/targeting/native libs | Kiểm tra manifest/splits/device support |
| `adb install -r` thành công, launch crash | Room migration hoặc startup code | Logcat, exported schema, dữ liệu cũ |
| Note count đúng nhưng body rỗng | Mapping/migration/upsert lỗi | Assert body + revision + ID |
| UI trống nhưng Room còn rows | ViewModel account filter hoặc query sai | DAO readback + Compose semantics |
| DataStore trở về light | Đổi file/key/serializer | Đọc key cũ và migration |
| Private draft mất | Đổi file path, startup cleanup, nhầm cache | Before/after hash và path |
| Outbox trống ngay sau update | Worker ACK hợp lệ hoặc migration xóa | Controlled backend + timestamped ACK |
| Worker fail sau rename class | Persisted WorkSpec class/input cũ | WorkerFactory/reconciliation |
| Server ghi note hai lần | Mutation ID mới hoặc backend dedupe sai | Backend idempotency ledger |
| UI báo Synced khi rev9 pending | CAS chỉ match noteId | Stale ACK/regression test |
| Login lỗi sau update | Token/Keystore format hoặc policy | Auth/crypto migration test |
| Play chưa phân phối v121 | Track/rollout/eligibility/version | Play Console + installed version |
| Upload key đổi rồi APK local không update Play app | Upload U khác signing C | Test qua Play delivery, không uninstall |
| “Sửa” bằng uninstall/install làm trống app | Đã xóa app sandbox | Ghi run invalid, không claim upgrade |
| Same versionCode nhưng màn mở | Chỉ reinstall, không chứng minh release 121 | Kiểm tra installed versionCode |

### 13.2. Install fail không tự làm dữ liệu mất

Android từ chối một update có certificate không phù hợp; bản cũ thường **vẫn còn** và dữ liệu không bị xóa chỉ vì lệnh install bị từ chối. Bước nguy hiểm là người thử sửa bằng `adb uninstall` hoặc `pm clear`.

~~~text
Given:
  v120/K cài sẵn, N-42 body B, outbox op-8.
When:
  adb install -r v121/X (X không trùng K, không lineage).
Then:
  Install FAIL như dự kiến.
  Installed version vẫn = 120.
  v120 vẫn mở và đọc được N-42/op-8.
  Không có uninstall hoặc clear storage.
~~~

**Test PASS khi installer từ chối input sai mà giữ old data.** Không đánh đồng “test PASS” với “ADB install Success”.

### 13.3. Đổi appId tạo hai launcher icons giống hệt

Nếu staging dùng `applicationIdSuffix=".staging"`, Android có thể cài nó cạnh production với cùng app icon/title. Phải đọc **cả hai package IDs** và versionCode; chỉ bấm icon không đủ chứng minh update đúng package.

### 13.4. APK file khác installed Play artifact

`apksigner` xác minh **APK file đang có**. `dumpsys package` và Play Console xác định package đã cài/đường phát hành. File APK build local bằng upload key không phải bản Play-distributed. Ghi provenance:

~~~text
old source = PLAY_INTERNAL_TEST
new source = PLAY_INTERNAL_TEST
old signer = Play app signing C
new signer = C hoặc approved signing lineage
installedVersionCodeAfter = 121
~~~

So upload certificate U với installed signer C rồi kết luận app “ký sai” là thiếu ngữ cảnh.

### 13.5. Không chữa migration bằng cách xóa database

~~~kotlin
// CỐ Ý SAI cho dữ liệu ghi chú:
try {
    openNotesDb(context)
} catch (error: Exception) {
    context.deleteDatabase("study_notes.db")
    openFreshDatabase(context)
}
~~~

Khi Room migration fail:

1. Thu stack trace/schema detail đã loại PII/secrets.
2. Chặn rollout nếu có nguy cơ mất dữ liệu người dùng.
3. Sửa migration hoặc chuẩn bị recovery với backup/bằng chứng.
4. Test lại từ old **binary** và dữ liệu tạo bằng old app.
5. Không gọi “app chạy lại được sau khi xóa DB” là thành công.

### 13.6. Mã lỗi install chỉ hỗ trợ triage

Các chuỗi `INSTALL_FAILED_...` có thể khác theo Android OS/installer, nên oracle chính của test là **installed package state + dữ liệu vẫn đọc được**, không chỉ regex stderr. Khi cài thất bại, kiểm tra v120 vẫn mở và dữ liệu tồn tại.


## 14. Tổ chức CI nâng cấp: cấm reset giữa old và new

### 14.1. Pipeline có kiểm tra từng giai đoạn

~~~mermaid
flowchart TD
    A["Thu old artifact V120"] --> B["Preflight signature/appId/version"]
    B --> C["Provision dedicated test device"]
    C --> D["Install old V120 trong clean setup"]
    D --> E["Seed Room/DataStore/files/outbox"]
    E --> F["Readback old + save evidence"]
    F --> G["Install new V121 IN PLACE"]
    G --> H["Verify installed package/certificate"]
    H --> I["Launch new + migrate Room"]
    I --> J["Readback local data khi ACK bị giữ"]
    J --> K["Enable backend ACK + sync recovery"]
    K --> L["Verify one effect + UI state"]
    L --> M{"All invariants pass?"}
    M -->|"No"| N["Block release, retain evidence"]
    M -->|"Yes"| O["Play track + device matrix review"]
~~~

**Nếu một bước thất bại, không tự chạy uninstall/clear để retry rồi vẫn ghi kết quả PASS.** Một run mới trên dedicated clean fixture có thể được tạo với test ID khác, nhưng phải seed từ old app **từ đầu** và lưu lại run lỗi.

### 14.2. Hai loại CI job khác mục đích

**Job A — Static artifact verification:**

~~~text
Input:
  old APK/AAB/source version + new APK/AAB.
Checks:
  appId, versionCode, signing cert/lineage, final manifest,
  ABI/split compatibility, build variant, artifact provenance.
Output:
  PASS / FAIL install identity contract.
~~~

**Job B — Device upgrade evidence:**

~~~text
Input:
  exact artifacts đã được Job A xác minh,
  dedicated device + test backend + fixture.
Checks:
  install old -> seed/readback -> install new -r ->
  Room/DataStore/file/outbox/UX -> sync recovery.
Output:
  PASS / FAIL retention and behavioral contract.
~~~

Job A pass **không** được bỏ Job B. Job B local APK signing **không** thay Play Internal Testing với Play app signing identity.

### 14.3. Test runner có thể tự xóa trạng thái cũ

Một số Android/Gradle test workflows có thể:

- cài lại target app từ **build khác** trước `connectedAndroidTest`;
- chạy `pm clear` để cô lập mỗi test;
- uninstall target/test app sau suite;
- cài `applicationIdSuffix` khác;
- dùng managed emulator snapshot không tương ứng với old app đã seed.

Các thao tác này có thể đúng cho unit/UI tests thông thường, nhưng **không phù hợp ngay giữa old→new update test**. Để bảo vệ:

1. Tách phase old install/seed/snapshot với new install/verify.
2. Cấm implicit uninstall/clear trong khoảng giữa.
3. Ghi mọi lệnh cài đặt.
4. Lease device để CI jobs khác không can thiệp.
5. Dùng test fixture có thể tái tạo nhưng **không reset giữa hai phase**.
6. Nếu instrumentation runner cài target app, verify lại installed package version/cert trước assertion.

### 14.4. CI nên lưu manifest bằng chứng

Ví dụ output giả lập:

~~~yaml
runId: "upgrade-test-042"
device: "qa-device-01"
androidUser: 0
artifactOld: "old-v120-release.apk"
artifactNew: "new-v121-release.apk"
applicationIdBefore: "com.example.studyjournal"
applicationIdAfter: "com.example.studyjournal"
versionCodeBefore: 120
versionCodeAfter: 121
signingCompatible: true
installMode: "REPLACE_IN_PLACE"
clearedDataBetween: false
roomVersionBefore: 3
roomVersionAfter: 4
notesSentinelEqual: true
dataStoreValuesEqual: true
draftSha256Equal: true
outboxOp8PresentBeforeAck: true
backendEffectsAfterRecovery: 1
crashOrAnr: false
result: "PASS"
~~~

Report không lưu private key, password, auth token, dữ liệu ghi chú thật hoặc ảnh nhạy cảm. Hash chỉ dành cho test fixtures; quyền truy cập và thời hạn lưu CI artifacts cần được giới hạn.

### 14.5. Release gates cần chặn khi

- `applicationId` hoặc signer/lineage không tương thích với old production install;
- test đòi `uninstall`/`pm clear` giữa hai phiên bản;
- migration từ một source version được hỗ trợ xóa dữ liệu hoặc không mở được;
- DataStore/file/outbox quan trọng mất hoặc bị đổi identity;
- pending mutation bị tạo lại làm duplicate server effect;
- stale ACK xóa sửa đổi mới;
- update làm rò dữ liệu giữa accounts hoặc không decrypt được dữ liệu quan trọng;
- luồng Play signed update/splits không hoạt động trên target devices cần hỗ trợ.

**P0 dữ liệu/quyền không thể được bỏ qua chỉ vì “màn hình Compose vẫn mở được”.**

### 14.6. Staged rollout và rollback không phải “cứu hộ tự động”

Ngay cả khi local và Play Internal Testing pass, migration lớn cần xem xét:

- staged rollout với cơ chế giám sát và tạm dừng;
- crash/ANR và Room migration failures theo versionCode/Android API;
- pending sync backlog, unexpected logout, file-read errors;
- kế hoạch hỗ trợ người dùng bị ảnh hưởng;
- **không** dựa vào downgrade binary để khôi phục database: schema mới có thể không tương thích với code cũ.

Rollback APK (nếu một kênh phân phối cho phép) không tự quay Room/DataStore schema về phiên bản cũ. Trước khi release cần quyết định cách xử lý data đã migrate, thay vì hứa có thể “cài lại bản cũ”.

### 14.7. Kế hoạch chống nhầm pipeline “xanh”

~~~text
Case:
  CI Job A PASS - signatures/appId/version đúng.
  CI Job B FAIL - Room migration xóa op-8.

Decision:
  BLOCK RELEASE, dù Job A PASS.

Case:
  Job B FAIL ở Play vì v121 chưa được rollout tới tester.

Decision:
  INCONCLUSIVE/NON-DELIVERED, kiểm tra track.
  Không gọi dữ liệu bị mất khi new version chưa hề cài.

Case:
  Local APK upgrade PASS, Play update chưa test.

Decision:
  LOCAL PASS / PLAY NOT VERIFIED.
  Không kết luận Play release update đã được xác minh.
~~~

Mỗi kết quả phải có **scope**. Một công cụ cài đặt success không thể xác nhận cả signing, migration, WorkManager và Play eligibility ở mọi OS.


## 15. Bài thực hành tổng hợp: chứng minh cập nhật không mất dữ liệu

### Quy ước chung

Sử dụng ứng dụng giả định **Sổ tay khóa học**:

~~~text
Old APK/app:
  appId=com.example.studyjournal
  versionCode=120
  old signing key=K; certificate fingerprint=KKK...
  Room schema=3

New release:
  appId=com.example.studyjournal
  versionCode=121
  intended signing key=K/approved lineage
  Room schema=4

User data:
  accountId=account-A
  noteId=N-42
  body="Ôn StateFlow"
  localRevision=8
  pendingSync=true
  pendingMutationId=op-8
  outbox payload="Ôn StateFlow"
  DataStore theme=dark, sort=modified_desc
  filesDir/drafts/N-42.txt SHA-256=HASH-H
  backend chưa ACK op-8

Expected Room migration:
  ADD archived INTEGER NOT NULL DEFAULT 0

Test rule:
  Cài đè trên same Android device/user/profile.
  Không uninstall hoặc pm clear giữa old/new.
  Data verification xảy ra sau app upgrade.
  Mọi account/token/note trong đề đều là dữ liệu giả.
~~~

**Các phần A–H độc lập**, trừ timeline ghi rõ trong từng phần. Không lấy một ACK trong phần D áp vào outbox của phần B, và không tính nhầm một ca package khác thành update thành công.

### Phần A — xác định update compatibility

Thiết bị ban đầu có `com.example.studyjournal/v120` ký bằng key `K`. Các artifact bên dưới là **tình huống độc lập**:

| Case | `applicationId` new | `versionCode` new | Signing identity |
| --- | --- | ---: | --- |
| **A1** | `com.example.studyjournal` | 121 | K |
| **A2** | `com.example.studyjournal` | 121 | X (khác K, không lineage) |
| **A3** | `com.example.studyjournal.debug` | 121 | K |
| **A4** | `com.example.studyjournal` | 119 | K |
| **A5** | `com.example.studyjournal` | 120 | K |
| **A6** | `com.example.studyjournal` | 121 | L (approved proof-of-rotation từ K, OS hỗ trợ) |
| **A7** | `com.example.studyjournal` | 121 | L, nhưng OS không hỗ trợ update lineage đó |
| **A8** | `com.example.studyjournal` | 121 | U (upload key khác app signing key C khi old cài từ Play/C) |

Câu hỏi:

1. Những ca nào **đáp ứng điều kiện update-in-place** theo fixture?
2. Ca A5 có thể reinstall cùng version code trong một môi trường thích hợp không? Có chứng minh v120→v121 không?
3. Vì sao A3 không thể “giữ dữ liệu của appId cũ” như một update?
4. Với A8, cách test nào đúng cho **Play-signed install**?
5. Khi key L khác K, việc so digest SHA-256 đơn giản có đủ kết luận sai không?

### Phần B — sentinel trước và sau migration

Bài **độc lập** bắt đầu với old v120 đã seed/readback:

~~~text
Before:
  notesCount=12
  outboxCount=3 (có op-8)
  N-42 body="Ôn StateFlow", rev8, pending=true
  op-8 payload="Ôn StateFlow", rev8
  theme=dark, sort=modified_desc
  draftSha256=HASH-H
  backend chưa ACK bất kỳ mutation nào trong cửa sổ đo.
~~~

Cài `v121/K` bằng `adb install -r`, Room migrate schema3→4 thêm `archived=0`; giữ backend **chưa ACK** cho đến khi đọc hậu update.

Yêu cầu:

1. Kết quả tối thiểu của installed package ở v121?
2. `notesCount` và `outboxCount` hậu update bằng bao nhiêu?
3. Những trường cụ thể nào phải match ngoài row count?
4. Giá trị `N-42.archived` mong đợi?
5. Nếu theme bị light nhưng file DataStore vẫn tồn tại, test nào fail?
6. Nếu hash draft khác dù note vẫn đúng, có được gọi data retention PASS không?
7. Nếu cài thành công nhưng `outboxCount=0` trong khi backend chưa ACK, kết luận gì?

### Phần C — các đường migration nguồn

App `v121/schema4` chỉ chứa `MIGRATION_3_4`. Có ba nguồn người học:

~~~text
C1: app v102, Room schema2
C2: app v115, Room schema3
C3: app v120, Room schema3
~~~

1. Ca nào có đường migration từ schema cũ lên schema4?
2. Cần bổ sung migration nào cho C1?
3. Nếu đội thêm `fallbackToDestructiveMigration`, vì sao “app không crash” chưa phải PASS?
4. Nếu app đã có dữ liệu ở schema4 trên một beta trước, có được dùng cùng giả định migration 3→4 cho mọi app `versionCode` dưới 121 không?
5. Một test `MigrationTestHelper` PASS có thay được full APK update test không?

### Phần D — ACK cũ, idempotency và bản mới

Ca độc lập:

~~~text
T0  v120 Save B -> rev8/op-8 pending trong Room.
T1  v120 gửi op-8, server commit một lần.
T2  ACK8 bị mất trước khi đến v120.
T3  Android update v121 in place.
T4  User Save C -> rev9/op-9 pending.
T5  v121 retry op-8 với cùng ID/payload B.
T6  Server trả cached ACK8/rev8.
T7  Room applyAck(op8, ACK8) bằng CAS revision+ID.
T8  v121 gửi op-9/payload C, server ACK9 hợp lệ.
T9  Room applyAck(op9, ACK9).
~~~

Câu hỏi:

1. Server đã áp dụng op-8 mấy lần sau T5 nếu idempotency đúng?
2. T7 CAS update `pending=false` ảnh hưởng mấy hàng?
3. Sau T7, Room note body/rev/pending/outbox còn gì?
4. Sau T9, note state/outbox như thế nào?
5. Server có **hai** business effects sau T9 là lỗi gửi lặp không? Vì sao?
6. Nếu v121 tạo ID `op-8-new` khi retry, nó phá invariant nào?
7. Điều gì xảy ra nếu v121 dùng `UPDATE notes SET pendingSync=0 WHERE noteId='N-42'` ở T7?

### Phần E — Play App Signing và upload key

Old app được **cài từ Play Internal Testing** với **app signing certificate C**, `versionCode=120`. Developer có upload key `U` với certificate fingerprint khác C.

1. Nếu build local APK v121 ký bằng U rồi `adb install -r` lên old Play app, kết quả có thể là gì?
2. Việc đó có chứng minh AAB v121 upload lên Play chắc chắn sai không?
3. Cách làm đúng để thử upgrade từ Play v120→v121?
4. Reset upload key U có đồng nghĩa rotate app signing key C không?
5. Nếu dùng app signing key upgrade có lineage trên Android mới, cần kiểm thử những OS nào?
6. `.aab` có thể cài trực tiếp bằng `adb install` không? Dùng công cụ nào để thử splits?

### Phần F — xác định sai trong quy trình QA

Từng tình huống độc lập:

- **F1:** Test harness chạy `adb uninstall` sau khi seed v120, rồi `adb install` v121, sau đó thấy 0 notes.
- **F2:** CI dùng `adb shell pm clear` trước mỗi test; dữ liệu v120 biến mất giữa hai phase.
- **F3:** `apksigner verify` new APK pass; UI mới mở được nhưng chưa seed dữ liệu trên old app.
- **F4:** Room migration test schema3→4 pass nhưng full app mới thay tên DataStore file.
- **F5:** Upload-signed APK local không đè Play app, QA gỡ old app rồi cài APK local.
- **F6:** New APK có đúng package/cert/version nhưng schema migration bị thiếu.
- **F7:** Play release chưa tới tester vì chưa opt-in, QA báo “đã update, mất dữ liệu”.
- **F8:** Old v120 và new v121 có signer tương thích, old private file vẫn còn trên đĩa nhưng code v121 đổi path và không đọc được.

Yêu cầu: đối với mỗi case, chỉ rõ **vì sao không thể claim upgrade PASS**, tầng lỗi, điều cần sửa/thử lại và nguy cơ mất dữ liệu.

### Phần G — chọn fast gate trong 25 phút

Giả sử chi phí chỉ **minh họa**, không phải benchmark dự án:

| Test | Mục đích | Phút |
| --- | --- | ---: |
| **G1** | Static appId/cert/version audit | 2 |
| **G2** | v120→v121 install-in-place + Room/DataStore/file | 6 |
| **G3** | v102/schema2→v121 migration path | 7 |
| **G4** | Play Internal Testing signed update | 10 |
| **G5** | Lost ACK + retry same op8 across upgrade | 5 |
| **G6** | Compose UI pending/theme smoke | 3 |
| **G7** | Negative wrong-signature installer | 4 |
| **G8** | Multi-account private-data isolation | 8 |

Câu hỏi:

1. Nhóm **G1+G2+G3+G5+G6** mất bao nhiêu phút, còn bao nhiêu buffer?
2. Nhóm **G1+G2+G4+G5** mất bao nhiêu phút?
3. Nhóm nào **đủ để khẳng định phát hành Play an toàn cho mọi người dùng**?
4. G7 có thể chạy trên dedicated QA device sau baseline như negative test không? Nếu fail install, đó là kết quả test PASS hay FAIL?
5. Nếu G2 fail vì Room mất note, nhưng G1/G4 xanh, quyết định release?
6. Nếu phiên bản nguồn cũ nhất nằm ngoài G2/G3, phải bổ sung gì?

### Phần H — lập bản test plan của chính bạn

Viết **ít nhất 12 test cases** theo mẫu:

~~~text
Test ID:
Source appId/versionCode/signer/Room schema:
Target appId/versionCode/signer/Room schema:
Install route:
Seed before update:
Action / deliberately injected fault:
Expected PackageManager result:
Expected Room/DataStore/file/outbox result:
Expected backend/UX result:
Safety rule (no uninstall/clear?):
Priority / release gate:
~~~

Bắt buộc có: same signer update, wrong signer, version downgrade, appId suffix, Play C vs upload U, Play internal update, Room 3→4, Room 2→4, DataStore rename, file hash change, lost ACK with stable key, stale ACK after rev9, và account isolation.

**Giữ test độc lập**, trừ khi đề có timeline rõ. Test chỉ in chữ “Success” trên ADB mà không đọc lại dữ liệu **không đủ**.


## 16. Đáp án bài thực hành và lập luận

### Đáp án A — app identity, signing và versionCode

**A1.** Old K/v120 → new K/v121 cùng appId: **đủ điều kiện identity/version để update-in-place**. Vẫn phải kiểm tra actual install và data retention.

**A2.** X không trùng K và không có lineage hợp lệ: **update bị từ chối**. Không uninstall/clear để né lỗi. Old v120/data phải còn.

**A3.** `com.example.studyjournal.debug` là app ID khác: **có thể cài cạnh app cũ**, không phải update. Sandbox và dữ liệu không đồng nhất.

**A4.** `versionCode119 < 120`: là downgrade, không phải đường upgrade bình thường. Không dùng `-d` để lấy PASS.

**A5.** `versionCode120 == 120`: Android có thể chấp nhận reinstall cùng code nếu đủ các điều kiện, nhưng **không chứng minh release v121**. Play pipeline yêu cầu version code mới thích hợp để phân phối update.

**A6.** Signing key L có **proof-of-rotation hợp lệ** từ K và OS hỗ trợ: có thể cập nhật. Cần xác minh trên device/API thực và giữ dữ liệu.

**A7.** OS không hỗ trợ dạng lineage/rotation đưa ra: không thể giả định update hợp lệ; nếu signer khác key cũ và không có đường tương thích, **install bị từ chối**. Release rotation phải có API matrix và delivery strategy đúng.

**A8.** Old ở Play ký bằng **C**, new local bằng **U** khác C: có thể bị `INSTALL_FAILED_UPDATE_INCOMPATIBLE`. Test đúng là Play Internal Testing với **app signing identity C** hoặc lineage được Play phân phối, không ép sideload U.

**A, câu 5.** SHA-256 digest của hai certificates khác là dấu hiệu keys khác, nhưng **không tự loại trừ approved proof-of-rotation**. Phải kiểm tra metadata lineage và behavior trên API/installer thực.

### Đáp án B — dữ liệu giữ qua Room migration

**B1.** Sau update: `applicationId=com.example.studyjournal`, `versionCode=121`, signing identity tương thích, **không uninstall/clear** và cùng user/profile.

**B2.** Trước và sau khi giữ ACK: `notesCount=12` và `outboxCount=3`. Điều này là điều kiện cần, chưa đủ.

**B3.** N-42 phải giữ body **“Ôn StateFlow”**, rev **8**, `pending=true`, `pendingMutationId=op-8`; outbox op8 giữ ID/rev/bodySnapshot; DataStore **dark/modified_desc**; file `HASH-H`; UI Pending. Các note/outbox khác cũng phải đáp ứng contract, không chỉ một hàng sentinel nếu release yêu cầu.

**B4.** `archived=0` do `ALTER TABLE ... DEFAULT 0`.

**B5.** DataStore value đã thay → **UPG-07 FAIL**, dù file còn; có thể do đổi preference key, filename hoặc serializer/migration.

**B6.** File hash khác trước update mà không có migration nội dung đã được phê duyệt → **UPG-08 FAIL**, không được gọi data retention đầy đủ PASS.

**B7.** Nếu backend bị giữ ACK nên outbox không được rút, `outboxCount=0` là **data-loss/migration bug hoặc fixture setup không đúng**. Điều tra/đánh dấu test FAIL/invalid, không báo “đã đồng bộ thành công”.

### Đáp án C — nhiều phiên bản schema nguồn

**C1.** C2 và C3 từ schema3 có `MIGRATION_3_4` nên có đường migration. C1 từ schema2 **thiếu đường 2→3**.

**C2.** Cần `MIGRATION_2_3` (và kiểm chứng chain `2→3→4`) hoặc một migration tương đương đã test từ 2→4.

**C3.** Destructive fallback có thể xóa note/outbox rồi app chạy được; đó là **data retention FAIL**, không được coi “không crash” đủ.

**C4.** Không. `versionCode` không tự cho biết Room schema. Beta, hotfix hoặc lịch sử migration có thể khác. Dựa vào schema thực/data fixtures cho các nguồn version đã phát hành.

**C5.** Không. MigrationTestHelper chỉ kiểm tra DB schema/data trong test environment, không kiểm tra PackageManager, signing, Play splits, DataStore/file/UI hoặc ứng dụng cũ binary. Phải test cài đè thật thêm.

### Đáp án D — ACK cũ sau upgrade và rev9

**D1.** `op-8` đã commit ở server tại T1, T5 retry cùng key/payload nên **server áp dụng op-8 một lần**, requestAttempts có thể là 2.

**D2.** T7 note đang `rev9/op-9`, CAS kiểm `rev8/op-8` nên update **0 hàng**, không thể clear pending của rev9.

**D3.** Sau T7:

~~~text
Room note N-42:
  body="Bản C"
  localRevision=9
  pendingSync=true
  pendingMutationId=op-9

Room outbox:
  op-8 đã được ACK/xóa đúng row.
  op-9 vẫn còn, payload="Bản C".
~~~

**D4.** Sau T9, nếu không có edit mới: note body C, rev9, `pending=false`, `pendingMutationId=null`, outbox op9 đã được xóa đúng sau ACK9, không còn hàng pending cho N-42 trong fixture.

**D5.** Tổng **hai business effects** là hợp lệ: **op-8** và **op-9** là **hai thao tác khác nhau**. Duplicate chỉ xảy ra nếu cùng một mutationId bị áp dụng hai lần.

**D6.** Tạo `op-8-new` khi retry sẽ làm backend tưởng đây là thao tác mới, có thể áp dụng cùng payload lần hai. Phá **UPG-09/UPG-10** và idempotency contract.

**D7.** SQL `WHERE noteId='N-42'` sẽ đánh dấu rev9 sạch ở T7 dù op9 chưa ACK, phá pending correctness. Cần CAS match **accountId, noteId, localRevision và mutationId**.

### Đáp án E — Play App Signing

**E1.** New APK ký bằng upload key U khác installed app signer C: update có thể bị từ chối vì **signature mismatch**.

**E2.** Không. AAB ký bằng U là **quy trình upload hợp lệ**; Google Play sau đó ký APK phân phối bằng C/lineage theo Play App Signing.

**E3.** Cài old v120 **qua Play Internal Testing**, seed/readback dữ liệu, rollout v121 AAB tới tester, update **qua Play trên cùng device/profile**, verify data và recovery. Không gỡ app.

**E4.** **Không.** Reset upload key là thay credentials upload, **không thay app signing key** Google dùng cho người dùng.

**E5.** Test ở những Android API/OS versions app hỗ trợ, đặc biệt nơi Play key upgrade phân phối **khác cert theo OS generation** và nơi lineage compatibility khác. Không giả định một Android mới pass thì mọi OS cũ cũng pass.

**E6.** `.aab` không cài trực tiếp bằng `adb install`. Dùng **bundletool build-apks + install-apks**, hoặc Google Play Internal Testing để đánh giá APKs do Play ký.

### Đáp án F — lỗi quy trình QA

| Ca | Vì sao không PASS | Việc cần làm |
| --- | --- | --- |
| **F1** | Uninstall đã xóa private sandbox; đó là fresh install | Rerun với old seed và `adb install -r` |
| **F2** | `pm clear` xóa data giữa old/new | Chặn cleanup trong upgrade interval |
| **F3** | Chỉ verify signer + launch new; chưa có dữ liệu old | Seed/readback v120 thật rồi upgrade |
| **F4** | Room pass nhưng DataStore filename đổi → có thể mất settings logic | Test DataStore file/key migration + UI |
| **F5** | Upload U không thay Play C; uninstall phá dữ liệu | Dùng Play Internal Testing, không gỡ |
| **F6** | Android install pass, Room open/migrate fail | Bổ sung migration path + device test |
| **F7** | Tester chưa nhận new version nên **không có update event** | Chỉnh opt-in/rollout rồi test lại |
| **F8** | Bytes có nhưng app đổi path nên người dùng không đọc được | File path/content migration + post-update read |

Ở F1/F2/F5, **nguy cơ mất dữ liệu đã xảy ra trong quy trình QA**, không thể dùng kết quả để nói app update tự làm mất dữ liệu. Log nguyên nhân thật và không che bằng một run xanh khác.

### Đáp án G — fast gate 25 phút

**G1.** `2+6+7+5+3 = 23 phút`, còn **2 phút** buffer (giả định chưa tính CI startup).

**G2.** `2+6+10+5 = 23 phút`, còn **2 phút**.

**G3.** **Không nhóm nào đủ** tự tuyên bố Play release an toàn cho *mọi* user. Nhóm một thiếu Play path; nhóm hai thiếu oldest schema path và account/negative tests. Fast gate chỉ phản hồi sớm; P0 release suite đầy đủ phải chạy ở pipeline khác nếu không đủ 25 phút.

**G4.** G7 có thể chạy trên **dedicated QA device** có old fixture và **expected install rejection**. Nếu Android từ chối v121 sai signer và old data vẫn còn, **negative test PASS**, dù adb install command FAIL theo nghĩa command exit.

**G5.** **BLOCK RELEASE.** G2 mất note là P0; G1/G4 xanh chỉ cho biết identity/delivery, không sửa lỗi migration.

**G6.** Bổ sung schema/source version còn được support vào migration testing + representative full upgrade. Không đánh dấu coverage đủ khi chưa có dữ liệu từ source version đó.

### Đáp án H — 13 ca test plan mẫu

| Test | Given → When | Then oracle | Layer / Priority |
| --- | --- | --- | --- |
| **H01** | v120/K, seed đầy đủ → v121/K `-r` | appId/vCode đúng, Room/DataStore/file/outbox còn | Device / P0 |
| **H02** | v120/K → v121/X không lineage | Install rejected, v120/data giữ | Installer / P0 |
| **H03** | v120/K → v119/K | No normal upgrade; old state giữ | Installer / P1 |
| **H04** | v120 appId A → v121 appId A.debug | Side-by-side, không gọi update | Package/Device / P0 |
| **H05** | Play v120/C → local v121/U | Không tự update Play install, không gỡ | Play/Installer / P0 |
| **H06** | Play v120/C → Play v121/C | App update thành công, data giữ | Play Internal Testing / P0 |
| **H07** | v120/schema3 → v121/schema4 | Migration, archived=0, op8 còn | Room + Device / P0 |
| **H08** | v102/schema2 → v121/schema4 | Chain migration giữ data, không destructive | Migration + Device / P0 |
| **H09** | Theme dark ở DataStore cũ → filename/key mới | Test phát hiện mất settings, yêu cầu migration | DataStore / P1 |
| **H10** | Draft hash H → v121 thay path/bytes | File check phát hiện regression | File/Device / P0 |
| **H11** | Server commit op8, ACK lost → upgrade/retry | Same ID, 1 server effect, clean sau ACK | Backend/Room / P0 |
| **H12** | Update rồi edit rev9/op9, ACK8 trễ | CAS0, rev9 pending, op9 giữ | Room/Worker / P0 |
| **H13** | A có private note → upgrade rồi login B | Không leak A, Worker B không gửi op8 A | Auth/Room/UI / P0 |

Mỗi case cần ghi **source/target build/cert/version**, device profile, seed/readback, install mode, expected installer outcome và **dữ liệu còn hay mất**. Một test “cài app mới rồi mở lên” không có oracle dữ liệu **không chứng minh mục tiêu bài học**.


## 17. Bảo vệ khóa ký, artifacts và dữ liệu test khi phát hành

### 17.1. Certificate digest được chia sẻ, private key thì không

Một release pipeline thường cần ba loại thông tin:

| Loại | Ví dụ | Chính sách phù hợp |
| --- | --- | --- |
| **Identity công khai** | appId, versionCode, cert SHA-256 digest | Có thể ghi vào test report để so khớp |
| **Bí mật ký** | `.jks` chứa private key, password, key password | Secret manager, hạn quyền, audit access; không commit/log |
| **Dữ liệu người học** | Ghi chú thật, file cá nhân, tokens | Không dùng trong upgrade fixtures hay CI artifacts |

`apksigner --print-certs` có thể công bố public cert digest. Nó **không cần** in private key và không chứng minh ai đã được phép dùng key. Nếu một người có private signing key và mật khẩu, họ có thể tạo package trông như bản cập nhật hợp lệ; vì thế bảo vệ key là yêu cầu an toàn, không chỉ thao tác build.

### 17.2. Không dùng debug key cho release retention của Play app

Debug keystore thường được tạo/tái tạo theo máy hoặc CI environment. Dù hai APK debug cùng máy có thể update nhau, điều đó **không chứng minh** chúng tương thích với bản phát hành Play đã được app signing key ký.

Thiết kế test hợp lý:

- **QA signed release-like**: old/new cùng test key được bảo vệ, cùng `applicationId` test được cấp quyền, để kiểm tra install-in-place cục bộ.
- **Play track**: old/new đã được Play ký, để kiểm tra signing thực và split delivery.
- **Debug UI tests**: được chạy riêng, không dùng làm bằng chứng chữ ký release tương thích với production.

Không copy private production app-signing key sang một máy cá nhân để test. Khi Play giữ key, không cần có private app-signing key trong CI local để chứng minh đường cập nhật Play.

### 17.3. Mất upload key khác mất app signing key

Khi dùng **Play App Signing**:

- Mất/compromised **upload key** → có quy trình **reset upload key** trong Play Console, người dùng vẫn dùng APK ký bằng app-signing key.
- **App signing key** là nền tảng tin cậy để Android nhận update; nếu quản lý tự ký và mất key, khả năng cập nhật users cũ có thể bị ảnh hưởng nghiêm trọng.
- App signing key upgrade/rotation phải đi đúng quy trình Play/lineage và OS compatibility; không “thay key alias” rồi kỳ vọng tất cả máy nhận.

Nếu hai certificate SHA-256 digests thay đổi ở một release được công bố là “không rotation”, đó là sự kiện phải **điều tra và chặn** trước rollout.

### 17.4. Khóa mã hóa dữ liệu và khóa ký APK là hai phạm trù

**App signing key** dùng chứng minh bản cập nhật thuộc identity hợp lệ. **Android Keystore key hoặc khóa ứng dụng** có thể dùng giải mã dữ liệu người dùng. Chúng **không phải một**.

- Giữ app signing cert **không tự bảo đảm** ứng dụng giải mã file cũ nếu code đổi alias/format.
- Đổi token/session/API auth có thể làm user cần đăng nhập lại; test hợp đồng UX riêng.
- Khi biometric/lock screen thay đổi, một số Keystore keys có thể invalidated theo policy.
- Một sự cố mất key giải mã có thể khiến bytes file còn nguyên nhưng nội dung không đọc được; đây vẫn là **dữ liệu không sử dụng được**.

Nên có regression test cho encrypted file/database nếu sản phẩm thực sự dùng; không giả định **UPG-08 file SHA-256 bằng nhau** là đủ chứng minh decrypt thành công.

### 17.5. Không để quy trình bảo mật tự phá dữ liệu kiểm thử

Một quy trình an toàn cần:

1. Mỗi test device có owner và quyền hạn rõ.
2. Tạo dữ liệu giả, test account không chứa PII.
3. Phân biệt cleanup **trước/bên ngoài test** với **giữa old/new** (bị cấm).
4. Không lưu `keystore.properties` chứa password, private key hoặc signed token trong repo.
5. Giới hạn lưu trữ Logcat, bugreports, files được trích từ thiết bị.
6. Khi chạy Play Internal Testing, dùng testers/track được cấp quyền; không tự thực hiện rollout production.
7. Nếu test thất bại, giữ bằng chứng tối thiểu đã khử nhạy cảm; không trích toàn bộ sandbox app ra public artifact.

### 17.6. Release readiness không phải một command duy nhất

Một build release đạt cần **nhiều xác nhận phối hợp**:

~~~text
Source + build:
  Correct appId/versionCode, signed artifact, reproducible provenance.

Platform:
  In-place update accepted on supported OS/device.

Storage:
  Room migrations and old data values survive.
  DataStore & private file content readable.

Offline:
  Pending mutation identity survives.
  Retry remains idempotent and account-scoped.

Distribution:
  Play App Signing and split delivery update correctly.

User:
  Compose UI renders old notes/settings,
  no unexpected logout/privacy leak,
  no crash or migration failure.
~~~

Nếu một nhóm quan trọng chưa test, báo **NOT VERIFIED** cho nhóm đó thay vì tô cả release thành xanh.

## 18. Checklist trước khi kết luận “cập nhật đã ký và giữ dữ liệu”

### 18.1. Preflight artifact

- [ ] Old artifact thật đúng source version được hỗ trợ, không phải code mới giả dạng old.
- [ ] New artifact đúng variant, appId và version code theo release plan.
- [ ] Đã xem `aapt dump badging` hoặc manifest analyzer cho **cả hai APKs**.
- [ ] Đã chạy/check `apksigner verify --verbose --print-certs` trên APK signed cần xét.
- [ ] Signing cert trùng **hoặc** lineage/key upgrade được test theo OS/version phù hợp.
- [ ] Không nhầm upload certificate với Play app signing certificate.
- [ ] AAB không được dùng như APK cài trực tiếp.
- [ ] Nếu dùng bundletool, các APKs được ký nhất quán bằng test app-signing key đã biết.
- [ ] Đã kiểm tra split requirements của thiết bị.
- [ ] Bí mật `.jks`/password không xuất hiện trong code/CI logs.
- [ ] Đã ghi provenance: local APK, bundletool hay Play-distributed.

### 18.2. Trước khi update

- [ ] Dùng dedicated QA device/profile được phép.
- [ ] `applicationId=com.example.studyjournal` v120 thực sự đã cài.
- [ ] Đã ghi versionCode và signing identity của **installed old package**.
- [ ] Đã tạo sentinel bằng **bản cũ**: N-42, op8, DataStore, draft file.
- [ ] Đã xác nhận old app commit và readback dữ liệu trước update.
- [ ] Đã giữ backend ACK chưa phát để outbox pending có oracle rõ.
- [ ] Đã lưu snapshot/manifest/hash bên ngoài app một cách an toàn.
- [ ] Không có test runner khác chuẩn bị uninstall/clear trên cùng device.

### 18.3. Trong bước update

- [ ] Đã sử dụng `adb install -r`, Play update hoặc bundletool install-apks **theo đường hợp lệ**.
- [ ] **Không uninstall**, **không `pm clear`** giữa các phiên bản.
- [ ] Không dùng `-d` để ép downgrade hoặc suffix appId khác.
- [ ] Sau install, appId/versionCode/signing identity đúng.
- [ ] Đã ghi kết quả installer, không nhầm command fail với test fail.
- [ ] Cùng Android user/profile được giữ trong suốt test.
- [ ] Nếu install fail, old app/data được kiểm tra còn nguyên, không tự retry bằng xóa dữ liệu.

### 18.4. Sau khi cài bản mới

- [ ] Room schema đúng version, migration không destructive.
- [ ] Note N-42 giữ body/localRevision/account scope.
- [ ] Outbox `op-8` giữ mutationId/bodySnapshot trước ACK.
- [ ] DataStore theme/sort đọc đúng, không fallback ngầm.
- [ ] File draft tồn tại, byte hash đúng hoặc migration nội dung được xác minh.
- [ ] Nếu có encrypted data, code mới giải mã/đọc được theo policy.
- [ ] ViewModel/Compose hiện note/settings và pending state đúng.
- [ ] Không crash/ANR khi mở app/database.
- [ ] Sau khi cho backend ACK, Worker/reconciliation gửi đúng identity.
- [ ] Server áp dụng một lần cho cùng mutationId; client clear đúng rev.
- [ ] ACK rev8 không xóa sửa mới rev9.
- [ ] Chuyển account không rò dữ liệu hoặc gửi sai token.
- [ ] Đã thử lại khi app bị kill/restart mà không clear data.

### 18.5. Quyết định phát hành

- [ ] Có release report ghi rõ **PASS/FAIL/NOT VERIFIED** cho identity, data, offline, Play, UX.
- [ ] Chạy test từ schema/version nguồn cũ nhất được hỗ trợ.
- [ ] Play Internal Testing đã xác minh đường signer/splits thực nếu app dùng Play.
- [ ] Các negative cases quan trọng không gây xóa dữ liệu.
- [ ] Không bypass lỗi P0 bằng “fresh install cũng chạy”.
- [ ] Có kịch bản staged rollout/monitoring migration failures.
- [ ] Có owner điều tra crash, pending backlog hoặc cross-account leak.
- [ ] Không hứa rollback data đơn giản bằng downgrade binary.
- [ ] Không có private key, token, ghi chú thật trong artifact và logs.
- [ ] Bài test đã được chạy thật khi quyết định publish; viết quy trình chưa bằng kết quả đo.

### 18.6. Mẫu báo cáo tóm tắt cho PR/release

~~~text
Release candidate: v121, com.example.studyjournal
Source: v120, Room schema3, signing cert K/C
Test route: LOCAL_APK / PLAY_INTERNAL (ghi rõ)
Device/API/user: ...
Pre-update sentinel: note N-42, op-8, DataStore, file hash
Install: IN_PLACE_REPLACE, no uninstall/clear
Certificate/version result: PASS/FAIL
Room3->4 migration/readback: PASS/FAIL
DataStore readback: PASS/FAIL
Private file hash/read: PASS/FAIL
Outbox before ACK: PASS/FAIL
Backend idempotency after recovery: PASS/FAIL
UI/account isolation: PASS/FAIL
Oldest source migration tested: YES/NO
Play delivery tested: YES/NO
Overall: PASS / FAIL / INCOMPLETE
Blockers: ...
Owner/reviewer: ...
~~~

Nếu report chỉ có dòng **“Install Success”**, release vẫn thiếu bằng chứng bảo toàn dữ liệu.


## 19. Tổng kết và tài liệu chính thức

### 19.1. Quy tắc nhận biết một bài test nâng cấp đáng tin

~~~mermaid
flowchart TD
    A["Bản cũ đang cài trên test device"] --> B["Verify old appId/version/signing identity"]
    B --> C["Seed và READBACK Room/DataStore/file/outbox"]
    C --> D["Snapshot bằng chứng từ old app"]
    D --> E{"Artifact new compatible?"}
    E -->|"Không"| F["Không update; sửa signing/version/appId"]
    E -->|"Có"| G["Install IN PLACE, không uninstall/clear"]
    G --> H["Verify installed new version + signer"]
    H --> I["Open new app + migrate schema"]
    I --> J{"Dữ liệu cũ còn và đọc đúng?"}
    J -->|"Không"| K["Block release: migration/data regression"]
    J -->|"Có"| L["Resume controlled sync"]
    L --> M{"Idempotency, UX, account scope pass?"}
    M -->|"Không"| N["Block release: behavior/security"]
    M -->|"Có"| O["Play/test-device matrix + final review"]
~~~

### 19.2. Mười hai nguyên tắc chốt

1. **Cùng `applicationId`** là điều kiện bắt đầu để bản mới được coi là cập nhật, không phải ứng dụng khác có icon giống.
2. **Chữ ký cần tương thích**, nghĩa là cùng signing certificate hoặc lineage/proof-of-rotation hợp lệ trên nền tảng phù hợp.
3. **`versionCode` dùng cho thứ tự phiên bản**, không phải `versionName`. Nền tảng có thể cho phép bằng code; release v121 phải tăng từ v120 để thử đúng update mới.
4. **Upload key khác app signing key** ở Play App Signing: AAB upload bằng U, APK Play phân phối thường ký bằng C.
5. **AAB không cài trực tiếp bằng adb**; cần Play hoặc bundletool/APK splits phù hợp.
6. **`adb install -r` được dùng để cài đè**, không chạy uninstall hoặc `pm clear` giữa old/new.
7. **Seed/readback trên bản cũ trước update** là điều kiện tiên quyết. Seed dữ liệu bằng bản mới không chứng minh backward compatibility.
8. **Giữ file không có nghĩa giữ giá trị có thể đọc**: Room migration, DataStore keys, file paths và encryption cần được kiểm tra.
9. **Outbox mutation giữ cùng identity/payload qua update**. ACK mất hoặc Worker đổi code không phải lý do tạo mutation mới.
10. **Một ACK cũ không được clear sửa đổi mới**, nên CAS cần match revision + mutation identity.
11. **Local APK upgrade và Play signed update là hai đường test riêng**; cần đúng đường phân phối trước release.
12. **PASS chỉ khi package identity và data behavior cùng đạt**; người dùng không mất ghi chú, settings, file, pending sync hay quyền riêng tư.

### 19.3. Các tài liệu chính thức để kiểm chứng và mở rộng

1. [Android Developers — How app updates work](https://developer.android.com/google/play/app-updates) — application ID, signing identity, proof-of-rotation, version code và đường Play updates.
2. [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing) — app signing key, upload key, keystore, certificate và key upgrade.
3. [Android Developers — apksigner](https://developer.android.com/tools/apksigner) — verify signatures, `--print-certs`, signing schemes và certificate lineage.
4. [Android Developers — ADB](https://developer.android.com/tools/adb) — cài APK, truy cập thiết bị, lệnh `install` và quản lý package.
5. [Android Developers — Build and test Android App Bundles](https://developer.android.com/guide/app-bundle/test) — bundletool `build-apks`, `install-apks` và thiết bị splits.
6. [Android Developers — Android App Bundle overview](https://developer.android.com/guide/app-bundle) — package format và Google Play delivery.
7. [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning) — `versionCode` và `versionName`.
8. [Android Developers — Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions) — migration paths, exported schemas, MigrationTestHelper, nguy cơ destructive fallback.
9. [Android Developers — Room overview](https://developer.android.com/training/data-storage/room) — Entity, DAO, database/version và lưu trữ nội bộ.
10. [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore) — Preferences/Proto, file/key, corruption và migration.
11. [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific) — internal files, cache và app sandbox.
12. [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore) — key material, user authentication và lifecycle/security.
13. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — persisted work, constraints/retries và background scheduling.
14. [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room as source of truth, offline queue và conflict resolution.
15. [Android Developers — Test your app](https://developer.android.com/training/testing) — test layers và instrumentation.
16. [Android Developers — Test app bundle asset delivery](https://developer.android.com/guide/playcore/asset-delivery/test) — giới hạn local testing, một số flow không hỗ trợ updates.
17. [Android Developers — Prepare your app for release](https://developer.android.com/studio/publish/preparing) — signing, release readiness và artifact preparation.
18. [Android Developers — Auto Backup](https://developer.android.com/identity/data/autobackup) — backup/restore là cơ chế khác với update-in-place.
19. [Android Developers — App architecture](https://developer.android.com/topic/architecture) — ViewModel, Repository, Room/Flow và UI state.
20. [Android Developers — Google Play release tracks](https://support.google.com/googleplay/android-developer/answer/9845334) — internal/closed/open testing và tester distribution.

Những trang tài liệu có thể được thay đổi theo phiên bản Android, AGP, Room và chính sách Play. Khi triển khai, luôn kiểm tra **SDK/build-tools/OS/library version** của dự án thật, nhất là API signing lineage, Play key upgrade và MigrationTestHelper khác thế hệ.

### 19.4. Ghi chú về phạm vi triển khai

- Tất cả `versionCode` 120/121, signer K/C/U/X/L, package `com.example.studyjournal`, notes N-42, outbox op-8, server behavior và `HASH-H` là **dữ liệu hư cấu** của bài học.
- Kotlin/Gradle snippets chỉ mô tả phần liên quan signing, migration, DataStore, files và WorkManager; chưa cấu thành Android project có đầy đủ plugins, dependencies, DI, test runner và API backend.
- Các lệnh ADB/apksigner/aapt/bundletool là **ví dụ để thực hành trên dedicated test device**; **không** có lệnh nào đã được chạy trên thiết bị trong lượt soạn này.
- Không đọc hoặc sửa bất kỳ metadata/module khác ngoài đúng cặp file bài được giao. Không chạy Gradle, instrumentation tests, Play Console rollout hoặc migration thật.
- Đây là **STEP 4** — soạn một bài knowledge. Sau **full Markdown readback**, chỉ đổi `status` của YAML sang `WRITTEN`. **Content QA chuyên môn tại STEP 6 chưa được chạy.**
