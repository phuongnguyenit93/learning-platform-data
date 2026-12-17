# Kiểm tra đường nâng cấp dữ liệu từ bản người thử đang cài

Một ứng dụng đã cài thành công phiên bản mới từ Google Play **chưa chắc giữ được dữ liệu của người thử**. Người thử có thể đang dùng bản phát hành cũ hơn nhiều so với bản mới; cơ sở dữ liệu Room của họ có schema cũ, bản nháp chưa đồng bộ, lệnh upload còn trong WorkManager hoặc URI ảnh đính kèm chưa được xử lý xong. Nếu đội chỉ cài mới ứng dụng trên máy sạch và kiểm màn hình mở được, mọi lỗi chuyển đổi dữ liệu có thể bị bỏ sót.

Bài **“Kiểm tra đường nâng cấp dữ liệu từ bản người thử đang cài”** thuộc chương **Phát hành Google Play**, trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin/Jetpack Compose, tổ chức màn hình với ViewModel/Flow, lưu trữ với Room, đồng bộ ngoại tuyến qua WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play. Trọng tâm là **đường nâng cấp thực tế trên thiết bị đã cài app**, từ xác định phiên bản đang chạy, tải bản mới qua testing track, chạy migration, giữ dữ liệu local, đến bảo vệ danh tính tài khoản và kiểm trạng thái đồng bộ sau nâng cấp.

> **Hợp đồng cốt lõi:** Nâng cấp ứng dụng là chuyển từ **trạng thái đã tồn tại của người thử** sang một phiên bản phần mềm mới, **không phải** tạo lại trạng thái sạch. Bằng chứng đạt phải bao gồm **đường cài hợp lệ, dữ liệu trước/sau, lỗi được xử lý và kết quả UI**, không chỉ kết quả “Installation successful”.

Các con số ứng dụng, phiên bản, schema và tài khoản trong bài là **fixture giả định**, không phản ánh một bản Play release đã thực sự được tải lên. Quy định Google Play về track, target API, review và thời điểm phân phối thay đổi; kiểm tra quy định chính thức tại thời điểm phát hành thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **fresh install**, **in-place update**, **reinstall**, **downgrade** và **OS upgrade**, cũng như khả năng giữ dữ liệu của từng đường.
2. Xác định **versionCode, package, source track, signing lineage, Room schema** của bản người thử đang cài, không đoán theo tên release mới nhất.
3. Tạo một **upgrade matrix** từ các phiên bản từng đến tay tester sang bản release candidate, bao gồm những lượt nhảy qua nhiều bản.
4. Phân biệt **app versionCode** với **Room database version** và không giả định hai giá trị tăng cùng nhịp.
5. Viết migration Room có thể kiểm, bảo toàn khoá dữ liệu, bản nháp, revision, outbox và các ràng buộc/index.
6. Dùng Room `MigrationTestHelper` kiểm đường migration từ schema thực đã export.
7. Dùng thiết bị thật hoặc emulator có **file database từ bản cũ** để xác minh nâng cấp không mất dữ liệu.
8. Kiểm DataStore/SharedPreferences, session, encryption key và quyền URI ảnh đính kèm theo chính sách đã định.
9. Xác minh WorkManager persisted work và kế hoạch phục hồi outbox khi Worker cũ không còn chạy được.
10. Bảo đảm server ACK cho lệnh cũ không làm mất bản nháp mới hơn, và account B không đọc/gửi dữ liệu của A.
11. Kiểm tính đúng của Navigation/Compose UiState sau cập nhật, kể cả khi app cold-start hoặc offline.
12. Phân biệt lỗi signature/package/versionCode/track khỏi lỗi Room migration.
13. Xây kịch bản tester nhận cập nhật qua **Google Play testing track** với bằng chứng thiết bị đã cài bản mới.
14. Phân loại P0/P1/P2, lập điều kiện Go/No-Go, staged rollout và forward-fix phù hợp.
15. Tạo báo cáo có thể tái hiện: phiên bản nguồn → đích, trạng thái ban đầu, phép đo, kết quả và giới hạn.

## 2. StudyNotes: một người thử có dữ liệu chưa đồng bộ

StudyNotes là ứng dụng giả định cho người học lưu ghi chú Kotlin offline. Màn danh sách và editor dùng **Jetpack Compose**, ViewModel kết hợp Room Flow/StateFlow; lưu nháp và hàng đợi đồng bộ dùng **Room**; `WorkManager` đảm nhiệm gửi command khi có mạng.

### 2.1. Định danh và lịch sử phát hành dùng trong bài

| Thuộc tính | Giá trị **giả định** |
|---|---|
| App ID / package | `com.example.studynotes` |
| Bản cũ nhất còn có tester | `versionCode=104`; Room schema **3** |
| Bản đã đến một số tester | `versionCode=105`; Room schema **4** |
| Bản nhiều tester đang dùng | `versionCode=106`, tên 1.6.0; Room schema **4** |
| Bản ứng viên tiếp theo | `versionCode=107`, tên 1.7.0; Room schema **5** |
| Phân phối thử | Google Play **Internal testing** hoặc track phù hợp, theo chính sách tổ chức |
| API hỗ trợ giả định | `minSdk=26`; `targetSdk=35` của ứng viên (mốc học tập) |
| Account đang sử dụng | `A` |
| Notebook / note | `S12` / `N42` |
| Nội dung bản nháp | `Kotlin Flow\n- Ôn lại StateFlow` |
| Local revision | **6** |
| Revision cuối server xác nhận | **5** |
| Hàng đợi | Command `C6` trạng thái `QUEUED`, server chưa ACK |
| Account đối chứng | `B` với note B/N42 có body khác A |
| Mạng ở ca offline | Không có kết nối hoặc fake server không ACK |
| Ghi chú đính kèm | Tùy chọn; có ca URI ảnh cần kiểm quyền qua restart |

**Ba nhóm người thử khác nhau** có thể nâng thẳng `104→107`, `105→107` hoặc `106→107`. Không giả định người dùng đã từng chạy mọi version trung gian. Trong Room, việc nâng từ schema3 lên schema5 cần **đường migration liên tục, có hiệu lực**; không phải hệ điều hành sẽ lần lượt mở app version105 và 106 để tự migrate.

### 2.2. Các bất biến khi chưa có server ACK

~~~text
Trước cập nhật (trên bản đang cài):
  owner = A
  note = A/S12/N42
  body = "Kotlin Flow\n- Ôn lại StateFlow"
  localRevision = 6
  lastAckedLocalRevision = 5
  outbox C6 = QUEUED
  server chưa xác nhận C6

Sau cập nhật (app107, vẫn offline):
  body giữ nguyên
  localRevision = 6
  lastAckedLocalRevision = 5
  C6 giữ commandId, owner, payload và trạng thái unresolved
  UiState đọc Room => "Đã lưu trên thiết bị • Chưa đồng bộ"
  Không kết luận SYNCED chỉ vì app hay WorkManager đã khởi động
~~~

Một số state có thể được chuyển mã theo schema mới (ví dụ enum `QUEUED` thành trạng thái mới tương đương), nhưng ý nghĩa nghiệp vụ phải được giữ. Không yêu cầu byte-for-byte nếu migration có chuyển đổi được chứng minh đúng; phải kiểm các trường/quan hệ quan trọng và sự tương đương của command.

### 2.3. Account B là fixture âm tính bắt buộc

B/N42 có cùng `noteId` nhưng khác `accountId`. Sau update, nếu session là B, UI chỉ được đọc dữ liệu B; Worker không được gửi C6 của A bằng token B. Nếu chỉ test một tài khoản, lỗi migration đánh rơi account scope hoặc query không filter owner có thể không bị phát hiện.

## 3. Kiểm đúng phiên bản người thử đang cài, không suy từ “bản gần nhất”

Câu hỏi “người thử đang ở bản nào?” là điều kiện đầu vào. Họ có thể chưa cập nhật vì offline, đã opt out một track, giữ một APK bản cũ, hoặc đang ở `versionCode=108` từ track khác.

### 3.1. Các giá trị phải phân biệt

| Giá trị | Nguồn đáng kiểm | Dùng để |
|---|---|---|
| Installed `versionCode` | PackageManager/thiết bị | Xác định phần mềm **đang có** |
| `versionName` | Package metadata | Thông tin hiển thị, không đủ cho so thứ tự |
| Package/applicationId | PackageManager/manifest | Kiểm đường in-place update |
| Signing certificate/lineage | Package signing info/đường phân phối | Đánh giá khả năng update hợp lệ |
| Track source | Tester opt-in/release metadata từ Play | Xác định eligibility của bản mới |
| Room `user_version`/schema | DB file từ bản cũ/test harness | Xác định đường migration |
| App session/account | Repository/auth state | Kiểm owner bảo vệ dữ liệu |
| Outbox/Work state | Room/WorkManager DB test state | Xác nhận command chưa mất |

### 3.2. Xác nhận versionCode trong app test

~~~kotlin
fun installedVersionCode(
    context: Context
): Long {
    val packageInfo =
        context.packageManager.getPackageInfo(
            context.packageName,
            0
        )
    return PackageInfoCompat.getLongVersionCode(
        packageInfo
    )
}
~~~

Ví dụ dùng AndroidX Core `PackageInfoCompat` và cần imports/compatibility API phù hợp. Trên Android API mới, PackageManager có overload flags mới; chọn cách gọi tương thích với `minSdk` của dự án. Khi test chỉ chấp nhận versionCode 107 nếu đó là artifact đang kiểm; khi test source version106, phải assert 106 trước khi update.

### 3.3. Không đồng nhất app version với DB schema

Một app code có thể thay UI mà **không đổi Room schema**. Ngược lại, từ 106→107 có thể Room đổi 4→5. Bảng ví dụ:

| Version code | Tên version | Room schema |
|---:|---|---:|
| 104 | 1.4.0 | 3 |
| 105 | 1.5.0 | 4 |
| 106 | 1.6.0 | 4 |
| 107 | 1.7.0 | 5 |

Do đó, đường `104→107` cần `3→4→5`, trong khi `105→107` và `106→107` đều cần `4→5`. Nếu chỉ viết và test `MIGRATION_4_5`, nhóm user code104 có thể crash dù code106 upgrade xanh.

### 3.4. Không tự lấy versionCode cao nhất trong Play làm baseline

Một tester có thể tham gia internal và closed tracks, hoặc đã cài bản cao hơn từ internal sharing/đường khác. Play quyết định release tương ứng theo eligibility và versionCode; không hứa Play tự downgrade một bản cao hơn. Kiểm installed code và đường cập nhật thực tế trước khi seed dữ liệu.

## 4. “Cài bản mới” có những đường rất khác nhau

| Đường cài | Dữ liệu app trước đó | Có chứng minh in-place update không? |
|---|---|---|
| **Play in-place update**: nhận bản 107 lên 106 cùng app ID/signing phù hợp | Được giữ theo điều kiện thông thường của app update | **Có**, nếu không xóa data và kiểm trước/sau |
| `adb install -r` với APK **đúng package/signature/version** | Có thể giữ data | Có thể giúp test local, nhưng **không** chứng minh Play track/phân phối |
| Install bản 107 trên máy chưa từng có app | DB mới | **Không** |
| Uninstall bản 106 rồi cài 107 | App data có thể bị xóa | **Không**, trừ ca đặc biệt về backup/restore |
| `pm clear` rồi cài/khởi động lại | Xóa app data | **Không** |
| Upgrade Android OS nhưng giữ app version | Dữ liệu có thể còn, OS behavior thay đổi | Đây là **OS upgrade**, test riêng |
| Cố downgrade 107→106 | Có thể bị OS/Play từ chối và schema không tương thích | Không phải đường phát hành mặc định |

### 4.1. Vì sao Play App Signing quan trọng?

Người thử có thể đang cài APK 106 được **Play ký bằng app signing key**, còn một APK 107 local được ký bằng debug/upload key khác. Khi sideload local lên Play install, Android có thể từ chối do signature mismatch. Đừng chẩn đoán Room migration từ lỗi `INSTALL_FAILED_UPDATE_INCOMPATIBLE` khi app mới **chưa được cài**.

### 4.2. Upload key khác app signing key

Trong Play App Signing, `upload key` xác thực AAB developer gửi lên Play; APK đến thiết bị được Play ký bằng `app signing key`. Với đường update qua Play cùng package, hệ thống ký/cập nhật theo cơ chế hợp lệ. Không đề nghị dùng private app signing key của Play để ký local APK nếu team không giữ khóa đó.

### 4.3. Backup restore là một kịch bản riêng

Nếu uninstall/cài lại hoặc đổi máy, Android backup/restore có thể khôi phục một phần dữ liệu tùy cấu hình, phiên OS, thiết bị và tài khoản. Đây **không** phải in-place update. Test migration thuần cần thiết bị/fixture có dữ liệu cũ được giữ tại chỗ; nếu backup can thiệp, phải ghi rõ nguồn dữ liệu.

### 4.4. Device/OS có thể tác động kết quả

Một bản cập nhật ứng dụng code106→107 trên Android API26 có thể khác API35 về permission/lifecycle, nhưng **hợp đồng bảo toàn Room vẫn phải được thỏa** trên các OS app hỗ trợ. Không lấy pass trên một emulator API35 thay toàn bộ tập thiết bị thật.

## 5. Các bước xác minh đường nâng cấp qua Google Play testing track

Một quy trình kiểm soát cho một người thử cụ thể:

1. **Trước khi update:** trên thiết bị D1, xác minh StudyNotes versionCode106, account A, note N42, revision6/ACK5, C6 pending.
2. **Ghi lại bằng chứng riêng tư an toàn:** fixture body giả, Room metadata, work state, OS/ABI, track opt-in, account Google Play tester, session StudyNotes.
3. **Giữ dữ liệu:** không uninstall, không `pm clear`, không reset Room/WorkManager.
4. **Chuẩn bị bản 107:** AAB đúng applicationId, upload signature, versionCode tăng hợp lệ; migration và release candidate đã được kiểm local.
5. **Phát hành tới testing track:** thực hiện các bước Play Console cần thiết theo quyền và trạng thái review/publishing; không coi upload xong là đã phân phối.
6. **Trên cùng thiết bị:** tester đủ điều kiện nhận update từ Google Play; kiểm versionCode chuyển 106→107 qua con đường Play.
7. **Mở bản 107:** xác minh không crash startup/migration, đọc lại Room, kiểm editor và badge pending.
8. **Thử lifecycle:** background/foreground, process restart/cold launch khi cần; pending work giữ đúng.
9. **Khi mạng có lại:** kiểm WorkManager dùng đúng owner A, server ACK có đúng command ID/revision, không làm mất text mới.
10. **Ghi kết luận:** PASS/FAIL/NOT_RUN theo evidence; nếu blocker P0, không mở rộng rollout.

### 5.1. Phân biệt người thử Google Play và account của app

Google Play tester T1 dùng Google account để tham gia internal track. StudyNotes account A dùng để đọc ghi chú. Hai danh tính không nhất thiết là cùng người/tên; entitlement nhận release **không** là quyền xem A/N42.

### 5.2. Release draft không đồng nghĩa tester đã nhận 107

Nếu máy vẫn hiển thị 106, kiểm tester opt-in, track release state, version eligibility, thiết bị supported, quốc gia và các bước managed publishing. Đừng dùng kết quả test ở 106 để đánh giá data migration lên 107.

### 5.3. Mỗi phiên bản nguồn cần đường thử riêng

Khi nhóm biết tester T2 đang ở 104, hãy seed/vận hành trên **app104** rồi update thẳng tới 107. Không giả vờ kiểm 104→107 bằng cách tạo database 106 mới rồi đổi `PRAGMA user_version=3`, vì schema và nội dung thực của 104 có thể khác.

## 6. Ma trận nâng cấp tối thiểu theo version đang có thực

| Case | Version đang cài | Schema cũ | Đích | Migration cần | Bằng chứng |
|---|---:|---:|---:|---|---|
| U1 | 104 | 3 | 107 / schema5 | 3→4→5 | DB bản104 + update thật |
| U2 | 105 | 4 | 107 / schema5 | 4→5 | DB bản105 + update thật |
| U3 | 106 | 4 | 107 / schema5 | 4→5 | DB bản106 + update thật |
| U4 | Chưa cài | Không có | 107 / schema5 | Tạo DB schema5 mới | Fresh install, **không phải migration** |
| U5 | 106 | 4 | 107 | 4→5 | Offline, C6 đang QUEUED |
| U6 | 106 | 4 | 107 | 4→5 | Có URI attachment/permission |
| U7 | 106 | 4 | 107 | 4→5 | Có persisted WorkManager work |
| U8 | 106 | 4 | 107 | 4→5 | Account A logout, B login |

### 6.1. Nhiều versionCode có cùng schema vẫn đáng kiểm

Mặc dù 105 và 106 đều có schema4, code của chúng có thể lưu giá trị enum, preference, JSON payload hoặc session state khác nhau. Test `MIGRATION_4_5` bằng schema4 không thay thế hoàn toàn **real-device update từ bản105 và 106**.

### 6.2. Không tự loại bản cũ khỏi ma trận

Nếu một nhóm tester đang ở 104 nhưng release manager chỉ test 106→107, khoảng trống là thực tế. Có thể quyết định không hỗ trợ một đường cụ thể khi có chính sách/phương án dữ liệu hợp lệ, nhưng không được lặng lẽ crash/xóa dữ liệu của tester đó rồi gọi release đạt.

### 6.3. Ưu tiên nhóm rủi ro

- **P0:** bản nháp/outbox mất; sai owner; database không mở; upload nhầm dữ liệu account; lỗi app không thể chạy.
- **P1:** account phải đăng nhập lại mà không có UX hợp lý, attachment mất khả năng đọc theo lời hứa, worker không retry, mất thiết lập quan trọng.
- **P2:** filter/sort UI về mặc định khi policy cho phép hoặc nhãn hiển thị tạm chưa đúng nhưng không gây mất dữ liệu.

Severity thực tế do nhóm xác nhận. Nếu app hứa giữ một preference, mất preference đó vẫn là regression, dù không nghiêm trọng như mất ghi chú.

## 7. Phân loại dữ liệu phải giữ qua nâng cấp

| Loại dữ liệu | Nơi lưu thường gặp | Tiêu chí bảo toàn |
|---|---|---|
| Note body/title | Room | Nội dung/owner/note ID và phiên bản đúng |
| Local/ACK revisions | Room | Không giảm/sai revision hoặc tự nhận ACK |
| Outbox command | Room | Stable ID, owner, payload, ordering, retry semantics |
| Notebook membership | Room | A/N42 vẫn thuộc S12 nếu chưa có thao tác di chuyển |
| Pending delete/tombstone | Room | Không phục hồi note đã xóa chỉ do migration |
| Session/account info | DataStore, DB, credential storage | Đúng owner, bảo mật, không tự đăng nhập sai |
| UI preferences | DataStore/SharedPreferences | Bộ lọc, theme/locale theo policy |
| Work requests | WorkManager internal DB | Tồn tại/xử lý hoặc reconcile từ Room |
| Attachment content/URI | App-private storage hoặc URI grant | Đọc được theo hợp đồng đã cam kết |
| Notification channels | OS/app config | Không mặc định app update xóa mọi channel |
| Server ACK/idempotency state | DB/backend | Retry không nhân đôi lệnh hoặc clear mới sai |

### 7.1. Không cần giữ mọi UI transient state

Vị trí cuộn, animation frame hoặc focus có thể có policy riêng; không đồng nghĩa bản nháp phải lưu trong `rememberSaveable`. Bản nháp đã báo “Đã lưu trên thiết bị” cần **persistent storage**, không được phụ thuộc Activity/ViewModel còn sống.

### 7.2. Khi quyền/credential không còn hợp lệ

Một token hết hạn sau update không cho phép dùng credential của account B để gửi command A. App có thể yêu cầu đăng nhập lại, nhưng vẫn cần bảo vệ nội dung offline được lưu phù hợp security policy; báo trạng thái `WAITING_AUTH` thay vì xóa dữ liệu hoặc gán SYNCED.

### 7.3. Dữ liệu có thể được chuyển cấu trúc, không mất nghĩa

Ví dụ schema5 bổ sung `attemptCount`; command C6 cũ mặc định 0 lần thử là hợp lý nếu backend/client không có lịch sử trước đó. Nhưng **không** hợp lý nếu migration reset `localRevision=6` thành 0 chỉ vì cột mới hoặc đổi `status=QUEUED` thành `ACKNOWLEDGED` không có server evidence.

## 8. Room schema migration phải có đường liên tục

Ứng viên 107 dùng Room schema5. Bản 106 dùng schema4 và bản 104 dùng schema3. Đường nâng cấp cần có migration thích hợp:

~~~mermaid
flowchart LR
    S3["App104 • Room schema3"] --> M34["Migration 3→4"]
    M34 --> S4["Room schema4"]
    A105["App105 • schema4"] --> S4
    A106["App106 • schema4"] --> S4
    S4 --> M45["Migration 4→5"]
    M45 --> S5["App107 • Room schema5"]
~~~

**Cảnh báo:** sơ đồ `3→4` là migration của dự án ví dụ, không suy từ số app104→105. Những database schema khác nhau cần migration thực được xác minh bằng exports và data. Không tự tạo một migration “đánh dấu version” khi chưa biết schema cũ.

### 8.1. Ví dụ additive migration từ 4 sang 5

Giả định schema4 có hai bảng `notes` và `sync_outbox` với các cột riêng ổn định. Schema5 chỉ bổ sung:

- `notes.lastViewedAt` là Long non-null, default 0.
- `sync_outbox.attemptCount` là Int non-null, default 0.

~~~kotlin
val MIGRATION_4_5 = object : Migration(4, 5) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes " +
                "ADD COLUMN lastViewedAt INTEGER NOT NULL DEFAULT 0"
        )
        db.execSQL(
            "ALTER TABLE sync_outbox " +
                "ADD COLUMN attemptCount INTEGER NOT NULL DEFAULT 0"
        )
    }
}
~~~

Đoạn mã dành cho cách dùng `androidx.room.migration.Migration` và `SupportSQLiteDatabase` theo các API Room tương ứng. Room 2.x/3.x có thể có API/KMP signature migration khác; dùng theo phiên thư viện đang được xây dựng. **Đây là ví dụ có giả định schema cụ thể, không copy cho DB không có đúng table names.**

### 8.2. Default mới không được thay dữ liệu cũ

Các cột mới có default hợp lý, còn `body`, `accountId`, `noteId`, `localRevision`, `lastAckedLocalRevision`, `commandId`, `status` và `payload` không bị đụng. Phép test phải đối chiếu các cột đó.

### 8.3. Migration 3→4 cần dựa vào schema thật

Bài không giả định chi tiết schema3 để bịa SQL. Nếu hệ thống thực từng có bản104/schema3, phải lấy **schema export/DB fixture thật của bản đó** và cung cấp `MIGRATION_3_4` tương thích. Không đổi `PRAGMA user_version` từ 3 sang 4 rồi gọi là hoàn tất migration.

### 8.4. Số phiên bản database không phải versionCode

Room `@Database(version=5)` là một metadata schema; nó không cần bằng versionCode107. Dùng hai vùng đặt tên khác nhau để review không nhầm lẫn.

## 9. Đăng ký migration và bảo vệ rủi ro mất dữ liệu

Room chỉ dùng những migration đã được đăng ký khi xây dựng database. Ví dụ:

~~~kotlin
@Database(
    entities = [
        NoteEntity::class,
        OutboxEntity::class
    ],
    version = 5,
    exportSchema = true
)
abstract class StudyNotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}

fun createDatabase(
    context: Context
): StudyNotesDatabase =
    Room.databaseBuilder(
        context,
        StudyNotesDatabase::class.java,
        "studynotes.db"
    )
        .addMigrations(
            MIGRATION_3_4,
            MIGRATION_4_5
        )
        .build()
~~~

Ở đây `NoteEntity`, `OutboxEntity`, DAO và `MIGRATION_3_4` là thành phần của **dự án giả định**; ví dụ chỉ minh họa chỗ cấu hình. Muốn compile, cần khai báo đủ entities phù hợp schema export, imports, DI và Room version thực. Dự án dùng auto migrations có thể tổ chức đăng ký khác; vẫn phải test chính đường thật.

### 9.1. Đừng bật fallback destructive migration chỉ để app mở

Một lựa chọn như `fallbackToDestructiveMigration()` có thể cho ứng dụng tạo DB mới khi thiếu đường migration trong những điều kiện áp dụng. Với ứng dụng ghi chú ngoại tuyến, điều này có thể **xóa dữ liệu chưa đồng bộ**. Không dùng fallback destructive để biến một bản release crash thành “green build” nếu không có một sản phẩm/luồng khôi phục dữ liệu được chấp thuận.

### 9.2. Migration phải giữ constraints và indices

Khi rebuild table (ví dụ đổi primary key/NOT NULL/foreign key), migration cần copy data chính xác, tạo bảng mới, indexes, triggers, foreign keys và xử lý row lỗi phù hợp. Room schema validation có thể giúp tìm sai định nghĩa, nhưng cần assertions nghiệp vụ để biết payload/owner còn đúng.

### 9.3. Đừng che mất lỗi bằng reset lúc khởi động

Một code path kiểu `catch (SQLiteException) { context.deleteDatabase("studynotes.db") }` có thể khiến app hết crash nhưng xóa notes. Phải phân biệt lỗi migration, disk corruption thật, khóa mã hóa và I/O trước khi quyết định xử lý; một bản cập nhật không được tự xóa dữ liệu quan trọng chỉ để mở màn.

### 9.4. Migration mang tính nguyên tử nhưng test vẫn cần lỗi

SQLite/Room chạy migration theo cơ chế transaction/validation thích hợp; nếu lỗi, app có thể không mở DB. Không tự khẳng định mọi trường hợp process chết giữa chừng đều an toàn nếu code mở thêm file/URI hay DataStore bên ngoài transaction. Test restart/retry và log errors an toàn, đặc biệt khi đổi storage format.

## 10. Dữ liệu Room nào cần so trước và sau migration?

**Kiểm schema pass không có nghĩa dữ liệu pass.** Một migration có thể tạo đầy đủ các columns/indexes đúng Room mong đợi nhưng lỡ chuyển `status=QUEUED` thành `ACKNOWLEDGED`, bỏ một notebookId hoặc thay commandId. Test phải đọc data và đối chiếu **nghĩa nghiệp vụ**.

### 10.1. Bảng đối chiếu bất biến

| Thuộc tính trước update | Sau update vẫn phải đúng |
|---|---|
| `A/N42` tồn tại | Còn một bản A/N42 đúng owner |
| `notebookId=S12` | N42 vẫn thuộc S12 |
| Body hai dòng | Không mất, không đổi hoặc được chuyển đúng định dạng |
| `localRevision=6` | Vẫn 6 nếu không có edit mới |
| `lastAckedLocalRevision=5` | Vẫn 5 nếu chưa có ACK |
| `C6.commandId` | Không tự sinh ID khác cho cùng lệnh |
| `C6.accountId=A` | Không được đổi sang account đang active mới |
| `C6.payload` | Dữ liệu gửi đúng revision6 |
| `C6.status=QUEUED` | Vẫn unresolved hoặc trạng thái nghiệp vụ tương đương |
| `C6.baseServerVersion` | Không tự reset version guard của server |
| Attachment metadata | URI/content/owner còn đúng theo chính sách |

### 10.2. Kiểm số lượng không đủ

Nếu trước update có 50 notes và sau vẫn có 50 notes, chưa chắc đúng: một note A có thể bị thay bằng note B, nội dung bị cắt hoặc các bản ghi xóa/tombstone bị khôi phục. Dùng **khóa owner + noteId**, ID/lifecycle của command, body assertions và quan hệ foreign keys.

### 10.3. Snapshot trước/sau cần bảo vệ thông tin riêng tư

Trên môi trường QA, seed text giả và các ID kỹ thuật. Nếu thu trên thiết bị người thử thực, không tự sao chép nội dung ghi chú vào log/bug report. Tốt hơn là một test screen đọc metadata đã được thiết kế để lộ ít dữ liệu, hoặc test bằng tài khoản/dataset chuyên dụng có sự cho phép.

### 10.4. Đếm unresolved commands và duplicate

Sau migration, một note có thể có nhiều commands hợp lệ cho nhiều local revisions. Không gộp hoặc xóa chúng chỉ vì cùng `noteId`, trừ khi thuật toán compaction được định nghĩa và kiểm đúng idempotency/baseRevision/order. Đếm từng commandId để phát hiện duplicate hoặc loss.

## 11. MigrationTestHelper: chứng minh schema cũ mở được bằng code mới

Room cung cấp `MigrationTestHelper` cho kiểm thử migration trên Android instrumentation. Nó có thể tạo DB theo **exported schema cũ**, seed dữ liệu, chạy migration đến schema mới và validate cấu trúc.

### 11.1. Lưu schema exports theo từng phiên bản

Bật `exportSchema = true` trên Room database, cấu hình nơi xuất JSON schema tương ứng với Gradle plugin/KSP hoặc kapt version đang dùng và **version control các schema exports**. Không tự xây schema3 bằng trí nhớ khi bản 104 đã có JSON/schema file thật.

Một cấu trúc thường gặp:

~~~text
schemas/
  com.example.studynotes.data.StudyNotesDatabase/
    3.json
    4.json
    5.json
~~~

Đây là cây **ví dụ**; package path, thư mục và cách add test assets phụ thuộc cấu hình Room/Gradle. Các schema JSON phải đến từ **bản build tương ứng**, không được chỉnh tay cho khớp migration mới.

### 11.2. Skeleton instrumentation test

~~~kotlin
@RunWith(AndroidJUnit4::class)
class StudyNotesMigrationTest {
    private val testDbName = "migration-test"

    @get:Rule
    val helper = MigrationTestHelper(
        InstrumentationRegistry.getInstrumentation(),
        StudyNotesDatabase::class.java,
        FrameworkSQLiteOpenHelperFactory()
    )

    @Test
    fun fromSchema4To5KeepsPendingNote() {
        val oldDb = helper.createDatabase(
            testDbName,
            4
        )

        // Seed theo schema4 đã export:
        seedSchema4NoteAndOutbox(oldDb)
        oldDb.close()

        val upgraded = helper.runMigrationsAndValidate(
            testDbName,
            5,
            true,
            MIGRATION_4_5
        )
        try {
            assertSchema5DraftAndOutbox(upgraded)
        } finally {
            upgraded.close()
        }
    }
}
~~~

`seedSchema4NoteAndOutbox` và `assertSchema5DraftAndOutbox` là **helpers do dự án viết**, không thuộc Room. Constructor/signature của `MigrationTestHelper` khác nhau giữa các thế hệ AndroidX Room; sử dụng phiên bản theo dependency đang có, imports và schema assets thật. Đây là khung phương pháp, không phải test có thể chạy nguyên xi khi chưa có các helpers/schema fixtures.

### 11.3. Kịch bản 3→5 phải chạy cả chain

~~~kotlin
@Test
fun fromSchema3To5KeepsMeaning() {
    val oldDb = helper.createDatabase(
        testDbName,
        3
    )

    seedSchema3Dataset(oldDb)
    oldDb.close()

    val upgraded = helper.runMigrationsAndValidate(
        testDbName,
        5,
        true,
        MIGRATION_3_4,
        MIGRATION_4_5
    )
    try {
        assertSchema5DataEquivalent(upgraded)
    } finally {
        upgraded.close()
    }
}
~~~

Dự án phải có `MIGRATION_3_4` thật từ bản cũ; `seedSchema3Dataset` phải dùng columns tồn tại trong schema3, không cố insert `lastViewedAt` của schema5 vào DB cũ.

### 11.4. Migration test khác whole-app update

`MigrationTestHelper` tốt cho **SQLite schema/data migration**, nhưng không tự kiểm:
- Google Play đưa đúng version 107 tới tester.
- WorkManager internal database và Worker class có hợp lệ.
- DataStore session có được đọc sau update.
- Tệp ảnh đính kèm có còn quyền URI.
- UI Compose hiển thị đúng owner/account.
- App có chạy thành công trên API26/35.

Vì vậy, test migration **bổ sung**, không thay in-place update trên thiết bị thực.

## 12. Viết test assertion cho revision và command

Để phát hiện dữ liệu bị thay sai, helper nên đọc từng cột có nghiệp vụ quan trọng. Với SQLite query result:

~~~kotlin
private fun assertSchema5DraftAndOutbox(
    db: SupportSQLiteDatabase
) {
    db.query(
        "SELECT body, localRevision, " +
            "lastAckedLocalRevision, lastViewedAt " +
            "FROM notes " +
            "WHERE accountId='A' AND noteId='N42'"
    ).use { cursor ->
        check(cursor.moveToFirst())
        check(
            cursor.getString(0) ==
                "Kotlin Flow\n- Ôn lại StateFlow"
        )
        check(cursor.getLong(1) == 6L)
        check(cursor.getLong(2) == 5L)
        check(cursor.getLong(3) == 0L)
        check(!cursor.moveToNext())
    }

    db.query(
        "SELECT accountId, noteId, " +
            "localRevision, status, attemptCount " +
            "FROM sync_outbox " +
            "WHERE commandId='C6'"
    ).use { cursor ->
        check(cursor.moveToFirst())
        check(cursor.getString(0) == "A")
        check(cursor.getString(1) == "N42")
        check(cursor.getLong(2) == 6L)
        check(cursor.getString(3) == "QUEUED")
        check(cursor.getInt(4) == 0)
        check(!cursor.moveToNext())
    }
}
~~~

Câu lệnh trên giả định schema5 có đúng tên columns đã mô tả; với database thật cần thêm asserts `payload, baseRevision/server validator, notebookId`, B/N42 và các ràng buộc. Không dùng literal string interpolation từ input không tin cậy để tạo SQL trong production; mẫu này chỉ chạy **fixture cố định của test**.

### 12.1. Test dữ liệu B không bị hợp nhất

Gieo `A/N42` và `B/N42` với body khác nhau trước migration. Sau đó query A và B riêng, xác minh mỗi key trả đúng một row và không cross-account. Nếu schema mới thay primary key/indices, test quan hệ này càng quan trọng.

### 12.2. Test rollback khi migration lỗi

Tạo ca schema4 không phù hợp với giả định migration, ví dụ cột đã đổi tên ngoài ý muốn. Test phải fail **minh bạch**, không tự rơi vào destructive fallback. Ghi rõ bản nào bị ảnh hưởng và cơ chế phục hồi có giám sát; không coi app tự reset DB là hành vi chấp nhận được cho ghi chú offline.

### 12.3. Test cột mới default

Sau migration, notes cũ có `lastViewedAt=0` và commands cũ có `attemptCount=0` như hợp đồng. Nếu Room entity khai `@ColumnInfo(defaultValue="0")` cho các cột tương ứng, kiểm schema matches với migration và cách Room tạo DB mới; **fresh install schema5** cũng phải có các defaults đúng hoặc logic khởi tạo nhất quán.

### 12.4. Đừng chỉ assert SQL không ném exception

Câu lệnh `ALTER TABLE` có thể chạy xong mà giá trị nghiệp vụ vẫn sai do transform code khác. Đối chiếu body/owner/revisions/outbox và thử tiếp runtime repository/Flow.

## 13. Khi phải đổi khóa chính hoặc chia bảng

Không phải mọi migration đều chỉ thêm cột. Một ứng dụng note lâu năm có thể từng có khóa `noteId` đơn lẻ, rồi chuyển thành `(accountId, noteId)` để hỗ trợ nhiều tài khoản.

### 13.1. Migration thay khóa chính là thay mô hình định danh

Nếu cả A và B có `N42`, một bảng khóa chỉ theo noteId có thể không biểu diễn cả hai đồng thời. Không tự “thêm accountId='currentAccount'” cho mọi row rồi coi là đã migrate đúng. Cần biết **nguồn owner của dữ liệu cũ**, quy tắc xử lý owner thiếu và chính sách bảo vệ dữ liệu khi đổi account.

### 13.2. Chiến lược rebuild table có kiểm chứng

Một migration kiểu rebuild table thường gồm:

1. Tạo bảng mới với primary/foreign key và columns đúng.
2. Copy rows có mapping owner/notebook rõ ràng.
3. Xác minh không drop rows hoặc merge hai owners khác nhau.
4. Chuyển liên kết notes↔outbox/tombstone/attachments.
5. Tạo indices, constraints và kiểm tính nhất quán.
6. Drop/rename bảng cũ trong transaction theo API/schema áp dụng.
7. Kiểm sau migration cả với dataset bị lỗi/thiếu owner.

**Không có một đoạn SQL tổng quát an toàn** cho mọi dự án khi data model thay đổi; phải viết dựa trên schema exports và business invariant thật.

### 13.3. Nếu không suy được owner?

Không gán mặc định sang account đang login B cho những note cũ có nguồn gốc chưa rõ. Có thể cần quarantine/unassigned data, yêu cầu xác minh trước khi gắn owner hoặc phương án khôi phục được team privacy/security phê duyệt. Sai owner là **lỗi bảo mật**, nghiêm trọng hơn việc một note bị ẩn.

### 13.4. Test cùng ID, khác owner

Bộ dữ liệu tối thiểu phải gồm A/N42 và B/N42 có nội dung khác nhau, đồng thời có outbox A/C6. Sau update, không chỉ query nội dung mà phải kiểm WorkManager không gửi payload của A bằng credential của B.

## 14. DataStore, SharedPreferences và session không có trong Room migration

Ứng dụng có thể lưu theme, filter, session account và login state ngoài Room. Room migration PASS không chứng minh người thử giữ đúng quyền/tùy chọn sau update.

### 14.1. Bảng cần kiểm

| Trường | Trạng thái trước update | Kỳ vọng sau update |
|---|---|---|
| Chế độ theme | `DARK` | Vẫn DARK nếu policy giữ |
| Lọc sổ tay | `S12` | Không tự hiển thị dữ liệu account B |
| Last opened note | `A/N42` | Reopen phải kiểm session/owner hợp lệ |
| Session account | `A` | Không trở thành `B` |
| Access token | Có thể hết hạn sau thời gian | Refresh/relogin đúng policy, không lộ |
| Encryption key handle | Có thể phụ thuộc Android Keystore | Data decrypt được hoặc có đường recovery an toàn |

### 14.2. Migration preference phải idempotent

Nếu chuyển từ SharedPreferences sang DataStore, dùng cơ chế migration được thư viện hỗ trợ hoặc adapter rõ ràng, kiểm khi app bị kill giữa quá trình và chạy lại. Không tự xóa SharedPreferences source trước khi xác nhận DataStore đã ghi thành công theo contract.

### 14.3. Không dựa vào một Boolean “loggedIn”

Một bản code mới có thể đổi authentication/session serialization. Nếu không đọc được session cũ, app nên xử lý trạng thái chưa xác thực và bảo vệ local data. Đừng lấy bất kỳ token hiện tại nào rồi gửi toàn bộ pending commands cho account đó. Worker cần scope owner A và auth context hợp lệ.

### 14.4. Khóa mã hóa là vấn đề riêng

Nếu app mã hóa Room/attachments bằng SQLCipher hoặc key được bọc qua Android Keystore, phải kiểm key alias, encryption scheme, migration và các trường hợp key không sử dụng được. Không tự đặt passphrase mặc định hoặc drop encrypted DB khi decryption fail. Cần recovery/reauth rõ theo sản phẩm, và test trước khi phát hành.

## 15. WorkManager persisted jobs từ bản cũ

WorkManager có cơ sở dữ liệu/lịch sử work riêng. Một `OneTimeWorkRequest` được enqueue từ bản106 có thể chưa được hệ thống thực thi khi APK107 được cài. Bản mới phải xử lý tình huống job cũ còn chờ.

### 15.1. Những yếu tố dễ thay đổi khi refactor

- Tên/class của `CoroutineWorker`.
- WorkerFactory/Hilt worker injection.
- Kiểu `Data` đầu vào như account ID, command batch ID.
- Unique work names và `ExistingWorkPolicy`.
- Constraints/network/charging rules.
- Worker result semantics, retry/backoff.
- Các quyền FGS nếu Worker là long-running foreground work.

Nếu đổi class/package worker, persisted work cũ có thể không khởi tạo được nếu không có migration/worker factory mapping phù hợp. **Không tự sửa WorkManager internal DB bằng SQL** như một cách dễ dàng để đổi class name.

### 15.2. Room outbox là nguồn sự thật độc lập

Sau khi Room đã commit C6, việc enqueue WorkManager có thể bị gián đoạn. Khi app107 khởi động, một **reconciliation scheduler** kiểm outbox unresolved và yêu cầu work thích hợp. Nó giúp phục hồi cả trường hợp:
- App bị kill sau DB commit nhưng trước enqueue.
- Worker cũ không còn load được do refactor.
- Work bị cancel có chủ đích nhưng command chưa ACK.
- Constraints thay đổi và cần reschedule đúng.

Đừng hứa WorkManager sẽ tự chạy mọi job trước khi user mở app; OS scheduling có điều kiện. Hợp đồng dữ liệu vẫn là “draft và command còn bền khi chưa ACK”.

### 15.3. Ví dụ kiểm unfinished outbox khi bootstrap

~~~kotlin
suspend fun reconcilePendingSync(
    accountId: String,
    dao: OutboxDao,
    scheduler: SyncScheduler
) {
    val hasPending = dao.hasUnresolvedCommands(
        accountId
    )
    if (hasPending) {
        scheduler.ensureEnqueued(accountId)
    }
}
~~~

`OutboxDao.hasUnresolvedCommands` và `SyncScheduler` là interface của dự án; `ensureEnqueued` cần idempotent và có account scoping. Nếu app không còn credential A, scheduler phải tôn trọng WAITING_AUTH, không cố gửi bằng account B.

### 15.4. Tránh duplicate khi job cũ và mới cùng tồn tại

Nếu trước update có work `sync_account_A` và bản mới đổi thành `sync_notes_A`, cả hai có thể cùng chạy. Unique work name khác nhau không tự ngăn duplicate. Command ID và server idempotency, lease/order trong repository giúp đảm bảo retry an toàn; test concurrent workers và lost ACK.

### 15.5. Worker `Result.success()` không phải server ACK

Worker có thể kết thúc lượt do không còn command đủ điều kiện (ví dụ tất cả WAITING_AUTH/CONFLICT). UI chỉ nên báo `SYNCED` khi **local revision mới nhất đã được server ACK** và không còn command unresolved cần thiết theo policy. `WorkInfo.State.SUCCEEDED` không đủ.

## 16. Đồng bộ bất đồng bộ trong khi người thử nâng cấp

C6 có thể đang gửi đúng lúc app được thay APK, hoặc server đã commit nhưng ACK response thất lạc. Một cách xử lý migration sai có thể tạo nhiều command mới cho cùng chỉnh sửa.

### 16.1. Timeline lost ACK

~~~text
T0 app106: Room A/N42 rev6/ACK5, C6 QUEUED.
T1 Worker gửi C6 với idempotency key ổn định.
T2 Server có thể đã xử lý C6, nhưng response thất lạc.
T3 App107 được cài, process cũ kết thúc.
T4 Worker app107 thấy C6 unresolved.
Expected:
  Retry/reconcile giữ cùng command identity.
  Không tự tạo C6-new với cùng nội dung như một edit khác.
  Server dedupe/đối chiếu theo contract.
  Không đánh dấu ACK nếu không có xác nhận đáng tin.
~~~

### 16.2. ACK rev6 đến sau local rev7

~~~text
T0: localRev6/C6 đang gửi.
T1: Người học sửa tiếp, localRev7/C7 QUEUED.
T2: Server ACK C6 về.
Expected:
  Có thể đánh dấu C6 ACK theo đúng command.
  lastAckedLocalRevision tiến lên tối đa 6 theo policy.
  Body rev7 không bị ghi đè.
  C7 vẫn unresolved; UI vẫn "Chưa đồng bộ".
~~~

### 16.3. Transaction ở app107 phải biết schema mới

Không chỉ schema migration, code xử lý ACK có thể thay thuật toán. Test old outbox payload từ schema4 được parser v107 giải mã đúng commandId, accountId, baseServerVersion và localRevision. Không biến lỗi parse thành “drop command đã lỗi”.

### 16.4. App update không đồng nghĩa server đã đồng bộ

Một bản cài Play thành công là hành động installer, không phải ACK cho ghi chú. Nếu UI sau update hiển thị `SYNCED` do khởi tạo UiState mặc định hoặc reset pending boolean, đó là lỗi dù Room data chưa mất.

## 17. File attachment và URI permission qua cập nhật

Trong StudyNotes, note N42 có thể đính kèm một ảnh được chọn qua Android Photo Picker hoặc Storage Access Framework. Room chỉ lưu `content://...` không có nghĩa URI luôn còn được đọc sau restart/update.

### 17.1. Hai chính sách giữ nội dung

1. **Copy content vào app-private storage** rồi commit metadata; app cần quản lý dung lượng, mã hóa nếu cần, cleanup và quyền truy cập theo owner.
2. **Giữ URI với grant/persistable permission hợp lệ** theo provider/picker/API contract; phải xử lý khi provider bị xóa hoặc quyền bị thu hồi.

Không tự gọi `takePersistableUriPermission` trên mọi URI rồi tin đã thành công; loại URI/picker và flags được cấp có điều kiện. Với bản nháp offline cần dài hạn, copy dữ liệu theo chính sách được định nghĩa thường dễ kiểm tính bền hơn.

### 17.2. Ca update có ảnh offline

~~~text
Before:
  App106 đã chọn một ảnh fixture.
  Note A/N42 tham chiếu attachment ATT1.
  Attachment được đánh dấu "đã lưu trên thiết bị".
  Upload ATT1 còn pending.

Action:
  Update qua Play lên app107, không uninstall.
  Network offline.

Expected:
  Note và ATT1 metadata còn.
  Mở ATT1 theo cơ chế grant/copy đã cam kết.
  Không render thumbnail của B khi đang xem A.
  Không đánh dấu uploaded/ACK nếu server chưa xác nhận.
~~~

### 17.3. Khi chuyển directory hoặc file format

Nếu app107 thay thư mục lưu attachment, quá trình migrate filesystem không nằm trong **Room SQLite transaction** theo nghĩa đơn giản. Cần chiến lược idempotent: copy trước, verify checksum/content, cập nhật DB reference an toàn, cleanup file cũ sau khi đã có nơi mới, xử lý crash giữa chừng. Không xóa file cũ trước khi xác nhận bản mới còn nguyên.

### 17.4. Không dump URI riêng tư vào CI logs

URI có thể tiết lộ provider hoặc path/định danh. Dùng fixture và mã hóa/ẩn trong báo cáo, không đưa raw content user vào issue tracker công khai.

## 18. UI Compose sau nâng cấp: read persisted state, không lấy state mặc định

App107 có thể đổi cấu trúc `UiState` của màn editor. Sau update, nếu màn Loading nhảy ngay sang “Đã đồng bộ” trước khi đọc Room, người thử sẽ hiểu sai tình trạng dữ liệu.

### 18.1. State tách lưu local và sync remote

~~~kotlin
data class NoteEditorUiState(
    val text: String,
    val localSavePhase: LocalSavePhase,
    val syncPhase: SyncPhase
)

enum class LocalSavePhase {
    UNSAVED,
    SAVING,
    SAVED_ON_DEVICE,
    FAILED
}

enum class SyncPhase {
    PENDING,
    SENDING,
    WAITING_AUTH,
    CONFLICT,
    SYNCED
}
~~~

Khi Room note rev6/ACK5, C6 còn unresolved: UI thích hợp là **SAVED_ON_DEVICE + PENDING**. `SAVED_ON_DEVICE` không có nghĩa server có bản mới. `SYNCED` không được suy chỉ từ WorkManager.

### 18.2. Mở lại sổ tay từ app107

~~~text
App107 cold start:
  1. Session gate xác định account hợp lệ.
  2. Room mở DB và hoàn tất migration nếu cần.
  3. DAO Flow đọc A/N42 + unresolved outbox C6.
  4. ViewModel tạo UiState READY với body đúng.
  5. Compose hiển thị nội dung hai dòng.
  6. Badge "Chưa đồng bộ" tồn tại tới ACK thật.
~~~

Nếu app chưa đọc xong Room, UI hiển thị Loading, không render một note rỗng rồi ghi đè local draft. SavedStateHandle/route có thể giữ IDs ngắn, nhưng không thay nguồn sự thật Room cho body/ACK.

### 18.3. Kiểm editor và danh sách notebook

Sau update, card S12 có thể cần chỉ báo “1 ghi chú chưa đồng bộ”, N42 trong list vẫn có excerpt của bản nháp, editor vẫn có body hai dòng. Test chỉ đọc direct DAO chưa chứng minh người học nhìn thấy đúng thông tin.

### 18.4. Nếu account A chưa xác thực

UI nên xử lý cần đăng nhập theo policy, không đưa nội dung A lên B chỉ vì Room còn cache A và route chứa `accountId=A`. Giữ cache an toàn và quyền truy cập là hai quyết định khác nhau.

## 19. Hai loại migration test: database-level và full installed-app

Một release candidate cần cả **kiểm schema theo phiên bản database** và **kiểm đường cập nhật toàn ứng dụng**. Chúng có câu hỏi khác nhau.

| Lớp kiểm | Dữ liệu đầu vào | Điều chứng minh | Giới hạn |
|---|---|---|---|
| **Room MigrationTestHelper** | Schema JSON cũ + row fixture | Migration SQL tạo schema5 hợp lệ, giữ cột/row đã assert | Không kiểm Play, DataStore, WorkManager, file/URI |
| **Repository integration** | File DB hoặc DB test sau migration | DAO/Flow/transaction code mới đọc đúng | Không chứng minh cài APK qua Play |
| **Instrumented fresh install** | App107 mới | Khởi động/config mới không lỗi | Không kiểm nâng từ 104/105/106 |
| **Local APK in-place update** | App cũ với DB thật trên cùng máy | App binary mới có thể mở dữ liệu cũ nếu signing/path hợp lệ | Không chứng minh track/signing Play cuối |
| **Play testing-track update** | App106 Play-signed đã cài, dữ liệu thật của fixture | End-to-end app update thực nhận qua Play, kiểm dữ liệu/UX | Có thể khó kiểm mọi path hiếm; cần automation/bằng chứng |
| **Cold process restart sau update** | App107 và file DB giữ nguyên | Dữ liệu còn khi process mới | Không phải OS upgrade |
| **OS upgrade test** | App và data giữ nguyên, Android OS đổi | Hành vi theo OS mới | Không cô lập riêng app code migration |

### 19.1. Room test không đủ khi preferences đổi

Màn có thể đọc note đúng từ Room nhưng chọn sai account do DataStore key đổi. Cần thêm test repository/session và instrumented flow; không lấy schema validation green làm tín hiệu Go.

### 19.2. Full update test không đủ khi tập tester đa phiên bản

Một thiết bị code106→107 pass chưa chứng minh code104→107. Room schema3 có thể còn trên máy khác. Chạy từ **từng trạng thái nguồn còn có user** theo version inventory.

### 19.3. Không chỉ kiểm sau update ngay lập tức

Một số lỗi xuất hiện sau khi process app107 chết và khởi động lại, khi Worker retry hoặc khi truy cập attachment chưa mở trong lần launch đầu. Bổ sung các pha:
- Immediate first launch.
- Rời màn rồi mở lại.
- Activity recreation.
- **Cold process launch** với file DB còn nguyên.
- Có mạng trở lại rồi sync.
- Account switch.

Mỗi pha phải có expected state theo timeline, không gộp mọi ca như thể backend luôn offline.

## 20. Test harness cho nâng cấp thật trên thiết bị

Một instrumentation test JUnit chạy bên trong app khó tự mình cài đè APK mới rồi tiếp tục như không có gì xảy ra: process runner có thể bị hủy trong lúc package update. Vì vậy nên tách **Phase Before** và **Phase After** với external runner/manual protocol.

### 20.1. Hai pha độc lập nhưng cùng dữ liệu

~~~text
External QA runner / kiểm thử viên:

PHASE BEFORE:
  Cài app106 từ đường ký hợp lệ.
  Launch app106, login account A fixture.
  Tạo A/N42 rev6/ACK5, C6 QUEUED.
  Kiểm dữ liệu đã commit.
  Ghi build/session/DB metadata không nhạy cảm.

UPDATE:
  Không uninstall; không clear app storage.
  Qua Play tester track: nhận/cài app107.
  Xác minh installed versionCode thật = 107.

PHASE AFTER:
  Launch app107.
  Đọc lại Room và outbox.
  Mở S12/N42, assert text/status pending.
  Thử cold restart và account B.
  Mở mạng, kiểm ACK và idempotency.
~~~

### 20.2. Dữ liệu seed phải được commit trước update

Nếu test chỉ gõ chữ trong TextField rồi update ngay khi autosave debounce chưa xong, bản nháp chưa chắc đã ở Room; lỗi mất chữ có thể xảy ra **trước** update. Tùy mục tiêu:
- **Migration test:** chờ UI “Đã lưu trên thiết bị” **sau transaction**, assert DB.
- **Race test riêng:** update/process kill trong khi edit buffer chưa commit để kiểm chính sách bảo vệ mất dữ liệu; không gọi đó là DB migration fail.

### 20.3. Một file snapshot DB từ version cũ

Có thể giữ fixture DB được xuất từ app104/105/106 dưới môi trường test được phép. Không tự chỉnh schema version để “giống code cũ”, không đưa dữ liệu thực của tester vào repository công khai. Snapshot cần khớp schema, WAL/sidecar state và app-specific encryption format nếu có.

### 20.4. Test external harness ghi phiên bản thực trước/sau

Phải xác minh `installedVersionCode==106` trước update và `==107` sau update. Nếu machine đang ở code108 hoặc package khác, không cố tiếp tục rồi tính PASS. Xử lý việc Play không cho downgrade bằng một thiết bị/snapshot đã chuẩn bị đúng state, không phá dữ liệu thật.

## 21. Lệnh ADB quan sát phiên bản và cài đặt, không làm thay Play test

Trên môi trường thử nghiệm có quyền ADB, có thể dùng:

~~~bash
adb devices
adb shell dumpsys package com.example.studynotes
adb shell pm path com.example.studynotes
~~~

Các lệnh dùng để **quan sát** package/version/path; output có thể dài và chứa dữ liệu thiết bị, nên lọc trong hệ thống báo cáo phù hợp. Nếu kiểm source signing với tools Android, sử dụng bản APK/AAB có nguồn gốc xác định và chứng chỉ công khai, không chia sẻ private key.

### 21.1. `adb install -r` là một phép thử có điều kiện

~~~bash
adb install -r app-release-signed.apk
~~~

Đây là ví dụ cho APK được ký phù hợp, versionCode update hợp lệ và cùng package; **không chạy** nếu tester đang cài Play-signed app có chữ ký không tương thích. Không dùng lệnh này để cài tệp `.aab` trực tiếp; với bundle, phải tạo bộ APK thích hợp hoặc nhận từ Play.

### 21.2. Không dùng lệnh hủy dữ liệu cho ca upgrade

~~~text
KHÔNG dùng trong ca giữ dữ liệu:
  adb uninstall com.example.studynotes
  adb shell pm clear com.example.studynotes

Vì:
  Chúng xóa/trạng thái lại dữ liệu theo cơ chế tương ứng.
  Bài test không còn đo migration của dữ liệu đang được người thử dùng.
~~~

Không biến lệnh ví dụ thành một script setup tự động cho mọi test; cần phân biệt fresh install với update.

### 21.3. Khi update bị từ chối trước khi app chạy

Nếu installer/Play báo chữ ký không tương thích, version downgrade, không đủ dung lượng, thiết bị không compatible hoặc app chưa đủ eligibility, ghi **INSTALL_BLOCKER** riêng. Room migration chưa chạy nên không thể tuyên bố migration fail. Xử lý lớp cài đặt trước.

### 21.4. Khi Play test track chưa phân phối

Tester phải có opt-in hợp lệ, release ở trạng thái có hiệu lực, device supported và version eligibility; đồng thời có thể chịu policy/country constraints. Nếu bản 107 còn draft hoặc review, status là **PENDING_DISTRIBUTION**, không phải “database migration failed”.

## 22. Trường hợp app đang chạy khi hệ thống cài bản mới

Android có thể kết thúc process app hoặc khiến nó được khởi động lại sau update, tùy trạng thái/thiết bị. Không thiết kế một chuỗi write/update dựa trên giả định `onDestroy()` chắc chắn chạy để flush dữ liệu.

### 22.1. Save-before-leave và persistence

Dữ liệu đã được app báo “Đã lưu trên thiết bị” phải có bằng chứng Room transaction thành công. Bản nháp chỉ trong ViewModel/`rememberSaveable` chưa phải dữ liệu bền. Nếu app bảo đảm bảo vệ cả unsaved buffer khi bị kill, cần cơ chế autosave/checkpoint bền hơn; không hứa lifecycle callbacks luôn chạy.

### 22.2. Update trong lúc Room transaction đang diễn ra

Test lỗi/crash có điều khiển trong môi trường QA có thể kiểm transaction nguyên tử: hoặc body+outbox commit cùng nhau, hoặc rollback. Nhưng test phải xác định T0 khi trước transaction, T1 khi commit, không thể quy một bản nháp chưa commit mất sau update cho Room migration.

### 22.3. App mới mở lần đầu có thể chạy công việc bootstrap

Một số app tự tạo default settings, schedule WorkManager, seed sample notes hoặc cleanup cache ở startup. Những code path này cũng có thể xóa hoặc overwrite dữ liệu cũ nếu không guard. Test cần chứng minh:
- Không seed lại demo DB lên user DB cũ.
- Không reset account/session khi gặp field mới.
- Không xóa outbox vì `isFirstRunAfterUpdate`.
- Không gán local synced khi WorkManager enqueue thành công.

### 22.4. Không phụ thuộc callback sau install

Hệ thống có broadcasts/callbacks liên quan package replacement trong một số điều kiện, nhưng không nên để **chỉ một event** chịu trách nhiệm migration/scheduler reconciliation nếu app có thể bị force-stop hoặc callback không được xử lý. Khởi tạo idempotent ở lần DB mở/app bootstrap là đường an toàn hơn cho state bắt buộc.

## 23. Failure modes cần phân loại trước khi sửa

| Triệu chứng | Đường điều tra | Không tự kết luận |
|---|---|---|
| APK không cập nhật được | Package/signature/versionCode/track | Room migration sai |
| App107 crash khi mở DB | Missing migration, schema validation, DB corruption/encryption | VersionCode không tăng |
| Room mở được nhưng note N42 mất | Copy SQL/DAO query/owner/key/cleanup | Migration pass vì không crash |
| Note còn nhưng outbox C6 mất | Table migration/cleanup/reconciler/compaction | Đã sync |
| UI hiện “Đã đồng bộ” sai | UiState default/ACK guard/reducer | Worker success là ACK |
| User bị đăng xuất | Token expiry/DataStore migration/Keystore | Dữ liệu Room cũng mất |
| Worker cũ không chạy | Worker class rename/factory/constraints/FGS | C6 không còn |
| Attachment preview lỗi | URI permission/provider/copy path | Room notes bị mất |
| B thấy text A | Session gate/DAO owner composite key | Đơn thuần layout bug |
| Chỉ API26 crash | API guards/native ABI/dependency | Mọi tester đều không dùng được |
| Chỉ sau cold launch lỗi | Initialization/DB/session/work retry | Activity recreation đã kiểm đủ |
| Có duplicate upload | Stable command ID/2 workers/lost ACK | Server tự sửa được |
| Version107 không thấy trên Play | Release state/tester/track/eligibility | Dữ liệu cũ lỗi |

### 23.1. Bước đầu tiên: tìm nơi lỗi xảy ra

Installer đã chạy app chưa? Room database open thành công chưa? Migration code nào được gọi? UiState nhận note từ DAO chưa? Worker đã gửi lệnh chưa? Dựa vào mỗi một dòng log “upgrading database” mà suy nguyên nhân sẽ khiến nhóm sửa sai lớp.

### 23.2. Ghi lỗi có thể tái hiện mà không log dữ liệu thật

Ghi sourceVersionCode, targetVersionCode, Room schema source/dest, OS API, call stack, migration step, commandId đã được giả lập/ẩn và outcome. Tránh ghi note body thật, token, passphrase, raw attachment URI vào crash analytics.

### 23.3. Khi dữ liệu cũ thật sự bị hỏng

Không viết code auto-reset tất cả app data như bản sửa nóng. Cần phân loại khả năng khôi phục từ server/backup, bảo toàn phần data còn đọc được, ngăn ghi đè, và theo quy trình sản phẩm thông báo cho người dùng/đội support nếu cần. Một migration phá dữ liệu là P0.

## 24. Các biến thể kiểm thử theo trạng thái mạng và ACK

Để kiểm update dữ liệu, cần ít nhất ba trạng thái **tách biệt**:

| Ca | Trước update | Sau update | Ý nghĩa |
|---|---|---|---|
| **Offline pending** | rev6/ACK5, C6 QUEUED | Vẫn rev6/ACK5/C6 pending | Kiểm bản nháp chưa đồng bộ |
| **Already synced** | rev6/ACK6, C6 ACKNOWLEDGED | Vẫn synced, không tạo command mới | Kiểm không enqueue lại vô cớ |
| **In-flight/lost ACK** | C6 SENDING hoặc timeout, server có thể đã commit | Reconcile bằng ID cũ, không duplicate | Kiểm retry/idempotency |
| **Conflict** | C6 CONFLICT, baseVersion cũ | Giữ local và trạng thái cần giải quyết | Không overwrite |
| **Waiting auth** | Token A hết hạn | Giữ A/C6, yêu cầu xác thực A | Không dùng token B |

### 24.1. Không cộng dồn ba ca độc lập

Một test nói “offline C6 chưa được ACK” không được vô tình chạy fake backend trả ACK trước khi assert UI pending. Một ca “already synced” cũng không được dùng DB còn C6 QUEUED từ ca trước. Reset fixture/server fake/WorkManager test state giữa các ca.

### 24.2. Nếu WorkManager chạy khi test đang mở UI

Dùng fake network boundary/scheduler có kiểm soát để giữ C6 pending tới lúc assertion; với test real OS scheduling, kiểm outcome dựa vào điều kiện, không áp deadline vài giây cố định. Tránh `Thread.sleep` để “đợi” một job không có bảo đảm thời điểm chạy.

### 24.3. Mở lại offline sau update là một phép thử độc lập

Ngay cả khi backend không thể kết nối, Room source of truth phải hiển thị A/N42 và badge pending. Nếu app mới bắt buộc gọi server trước khi vào editor, user có thể mất quyền đọc note offline dù DB vẫn còn—đó là regression chức năng.

## 25. Những đường nâng cấp cần thêm theo hệ điều hành

Một ứng dụng minSdk26 thường chạy trên nhiều Android versions, nhưng versionCode/DB migration không tự đảm bảo runtime compatibility.

### 25.1. API thấp nhất đang hỗ trợ

Trên Android API26, kiểm:
- Room/SQLite migration câu lệnh tương thích SQLite version của thiết bị.
- AndroidX APIs hoặc runtime guards khi app107 dùng API mới.
- WorkManager constraints/JobScheduler theo OS.
- Quyền/URI handling và notification channel.
- Session/Keystore nếu dùng mã hóa.
- UI Compose hiển thị đúng, không crash startup.

### 25.2. API cao như Android15

Trên API35 với app target35 (mốc ví dụ), kiểm:
- Edge-to-edge/WindowInsets, IME và gesture Back trong editor.
- POST_NOTIFICATIONS và notification tap/deep link khi áp dụng.
- Foreground service restrictions nếu WorkManager dùng long-running foreground work.
- Session/URI grants và behavior chung của OS.
- Room migration/outbox độc lập với thay đổi target.

### 25.3. Những máy có 16 KB memory pages

Nếu app107 chứa native libraries (kể cả từ dependency), có những thiết bị OS mới sử dụng memory page size khác và yêu cầu ABI/build phù hợp. Đây là nhánh compatibility native riêng, không nên quy thành lỗi SQLite migration chỉ vì app crash trước khi DB mở.

### 25.4. OEM và storage low-space

Thiết bị gần hết bộ nhớ có thể làm update/DB migration thất bại hoặc performance giảm, cần test fail-safe khi phù hợp. Không mặc định mọi máy có đủ dung lượng để tạo bảng mới/copy file attachments; thông báo lỗi hợp lý và tránh xóa dữ liệu chưa ACK.

## 26. Theo dõi hiệu năng migration và first launch

Một migration có thể **đúng dữ liệu** nhưng làm app mất hàng phút mới mở được khi database có hàng trăm nghìn notes. Cần đo trên dataset đại diện mà không đánh đổi tính đúng.

### 26.1. Các mốc có nghĩa

| Mốc | Cần đo |
|---|---|
| Start app107 sau update | Bắt đầu first launch |
| Mở DB / migration begin | Thời điểm bắt đầu chuyển schema |
| Migration end + validation | Thời gian DB sẵn sàng |
| DAO first emission | Room Flow trả note N42 |
| Compose Ready | ViewModel có nội dung |
| Frame với nội dung | Người dùng thấy note |
| WorkManager bootstrap | Có enqueue/reconcile nhưng không block Main quá mức |

### 26.2. Không làm migration lớn trên Main

Room database builder/migration thường cần tránh chặn Main thread lâu; dùng kiến trúc mở DB/khởi tạo trong lifecycle thích hợp và hiển thị Loading không che trạng thái lỗi. Nếu UI bị ANR khi app first launch, đo trace/thread states và schema migration time.

### 26.3. Benchmark không thay data correctness

Bản 107 mở nhanh vì xóa sạch database còn tệ hơn bản 106 mở chậm nhưng giữ dữ liệu. Báo latency cùng assertions note/outbox và coverage, không tối ưu bằng cách bỏ migration hoặc bỏ checks.

### 26.4. Cold launch khác Activity recreation

Activity recreation có thể giữ ViewModel hoặc memory state, chưa chứng minh file DB đã migrate đúng qua app process restart. Dùng external harness/chia giai đoạn để kiểm cold process khi instrumentation runner không thể tự kill process rồi tiếp tục cùng test method.

## 27. Kiểm sau một bản update thất bại giữa chừng

Không phải mọi bản cập nhật đều hoàn tất; có thể bị hết bộ nhớ, mạng/Play download bị gián đoạn hoặc lỗi install trước khi app107 được chạy.

### 27.1. Phân biệt thất bại trước và sau install

- **Download/installation thất bại:** bản cũ có thể vẫn là app đang cài; kiểm installed versionCode và data không đổi trước khi retry.
- **App107 cài thành công nhưng DB migration lỗi ở launch:** phần mềm mới đã có, cần xử lý migration/schema; không thể chỉ “retry Play install” và mong SQL tự đúng.
- **Data file đang migrate rồi process chết:** cần kiểm khả năng mở lại/idempotency theo cơ chế DB/extra files; nếu error, bảo vệ dữ liệu, không auto-clear.

### 27.2. Không chủ quan với downgrade

Nếu bản107 đã mở DB ở schema5, một APK106 có code chỉ hiểu schema4 có thể **không mở lại được DB**. Android/Play còn có quy định version/signing khi cài downgrade. Vì thế, nếu release lỗi, thường cần **forward-fix bản108** kèm migration compatibility, thay vì hứa cài ngược bản106 an toàn.

### 27.3. Chuẩn bị failure test

Trong QA, có thể tạo tình huống disk full, migration exception, corrupt fixture hoặc fake failure ở bước copy attachment. Mỗi test có **hợp đồng an toàn rõ**: app không xóa dữ liệu chưa ACK, báo lỗi có thể xử lý, không dùng token sai, không claim sync success.

### 27.4. Transaction không bao phủ mọi hệ thống

Room migration transaction chỉ xử lý phần DB trong phạm vi; việc copy file, đổi DataStore hoặc upload server **không tự nằm trong cùng transaction**. Nếu quá trình bị gián đoạn giữa DB update và file copy, cần recovery/idempotency. Không tạo illusion “migration atomic” cho cả database + filesystem + network.

## 28. Ma trận 80 tình huống kiểm đường nâng cấp dữ liệu

Các ca sau là **test inventory**, không phải kết quả đã chạy. Chọn ca theo phiên bản tester thật và những tính năng có trong app; chức năng không tồn tại được ghi `N/A` có lý do. **Một ca độc lập phải reset fixture**; không lấy kết quả ACK của test online áp cho test offline.

| # | Trạng thái / hành động | Kỳ vọng hoặc bằng chứng cần có |
|---:|---|---|
| 1 | Xem app trên máy tester trước update | Ghi installed versionCode thật |
| 2 | Tester đang ở code104 | Kiểm update 104/schema3→107/schema5 |
| 3 | Tester đang ở code105 | Kiểm update 105/schema4→107/schema5 |
| 4 | Tester đang ở code106 | Kiểm update 106/schema4→107/schema5 |
| 5 | Máy đã có code108 | Không gọi 108→107 là update bình thường |
| 6 | App versionName đổi, code không đổi | Không suy version mới từ tên |
| 7 | Source package khác target package | Không có in-place update đúng app |
| 8 | Play-signed 106, local debug-signed 107 | Nhận diện signature mismatch trước DB |
| 9 | Upload key khác app signing key | Kiểm đúng vai trò của từng chứng chỉ |
| 10 | Release107 còn draft/review | Không coi tester chưa nhận là migration fail |
| 11 | Tester chưa opt in track | Chẩn đoán eligibility, không sửa SQL |
| 12 | Tester đã opt in, Play có version | Xác minh code107 được cài thật |
| 13 | Device unsupported/excluded | Chẩn đoán manifest/catalog trước upgrade |
| 14 | Fresh install107 | Startup pass nhưng không đại diện migration |
| 15 | Uninstall106 rồi cài107 | Không dùng làm bằng chứng giữ data |
| 16 | `pm clear` trước update | Reject test migration vì mất precondition |
| 17 | OS upgrade, app code giữ nguyên | Phân loại riêng với app upgrade |
| 18 | Local `adb install -r` hợp lệ | Có thể test update path local, không thay Play |
| 19 | Code104 Room schema3 | Migration 3→4→5 tồn tại |
| 20 | Code105/106 Room schema4 | Migration 4→5 tồn tại |
| 21 | Export schema3 bị thiếu | Không bịa SQL trên schema không biết |
| 22 | Schema JSON đã sửa tay | Test provenance không hợp lệ |
| 23 | DB schema version khác app versionCode | Dùng đúng giá trị riêng |
| 24 | Schema5 thêm lastViewedAt | Default 0 đúng cho row cũ |
| 25 | Schema5 thêm attemptCount | Command cũ default 0 |
| 26 | Room schema validate pass | Còn cần data assertions |
| 27 | Migration không đăng ký | App không auto-clear DB để mở |
| 28 | Destructive fallback bật vô tình | Block release đối với offline notes |
| 29 | A/N42 body hai dòng trước update | Nội dung sau update y nguyên |
| 30 | localRevision=6, ACK=5 | Không tự nâng ACK floor |
| 31 | C6 QUEUED | C6 unresolved còn đúng owner/payload |
| 32 | C6 baseServerVersion | Không reset thành “mới nhất” giả |
| 33 | Command ID trùng sau migration | Không sinh duplicate không kiểm |
| 34 | Tombstone chưa sync | Không resurrect note bị xóa |
| 35 | A/N42 và B/N42 cùng noteId | Không gộp hai owners |
| 36 | Notebook S12 association | Không mất quan hệ note–notebook |
| 37 | Foreign key/index thay đổi | Migrate và validate constraints |
| 38 | DB schema4 có row data bất thường | Không âm thầm drop row |
| 39 | Room transaction đang commit khi update | Check commit hoặc rollback nguyên tử |
| 40 | App107 khởi động lần đầu | Không seed/reset user DB |
| 41 | App107 cold launch lần hai | DB còn và UI đúng |
| 42 | Activity recreation sau update | Không lệ thuộc chỉ state RAM |
| 43 | User Back ngay trước autosave | Chính sách giữ buffer/flush đúng |
| 44 | User mở sổ tay S12 sau update | Pending badge và list item đúng |
| 45 | UiState Loading khi Room chưa phát | Không báo SYNCED mặc định |
| 46 | WorkManager work cũ còn ENQUEUED | Có strategy xử lý/reschedule |
| 47 | Worker class bị đổi tên | Có compatibility/migration hoặc reconcile |
| 48 | Đổi unique work name | Không gửi command trùng |
| 49 | DB commit trước enqueue, process chết | Bootstrap khôi phục C6 |
| 50 | Worker Result.success, C6 pending | UI vẫn Chưa đồng bộ |
| 51 | Mất mạng trong update | Room vẫn mở, C6 bền |
| 52 | Có mạng lại sau update | Retry đúng owner/idempotency |
| 53 | Server ACK C6, không có revision mới | Chỉ lúc đó có thể SYNCED |
| 54 | ACK C6 khi local rev7/C7 | Rev7 vẫn pending |
| 55 | Lost ACK, server đã nhận C6 | Retry/reconcile bằng ID ổn định |
| 56 | Server conflict 409/412 | Giữ draft, không overwrite tự động |
| 57 | C6 WAITING_AUTH | Không xóa command khi thiếu token |
| 58 | A logout, B login | B không thấy note A |
| 59 | Worker C6 chạy lúc B active | Không dùng token B |
| 60 | Deep link cũ A/N42 sau logout | Route qua auth gate |
| 61 | DataStore schema/pref key đổi | Giữ setting/session theo contract |
| 62 | SharedPreferences→DataStore | Migration idempotent, không mất nguồn trước commit |
| 63 | Token hết hạn sau update | Reauth hợp lý, không lẫn owner |
| 64 | Keystore key unavailable | Không reset encrypted DB mù quáng |
| 65 | Attachment URI còn grant | Mở được theo contract |
| 66 | URI bị revoke/provider xóa | Báo lỗi và đường khôi phục |
| 67 | Migrate attachment file app-private | Copy/verify/update metadata an toàn |
| 68 | App update khi hết dung lượng | Không xóa notes/outbox chưa ACK |
| 69 | App update bị ngắt trước install | Kiểm version thực và data cũ |
| 70 | Migration exception sau install | Phân loại DB failure, không coi upload fail |
| 71 | API26 source→target update | Không crash do API mới không guard |
| 72 | API35 update target35 | Insets/permissions/FGS được kiểm |
| 73 | Thiết bị 16 KB page, app có native libs | Kiểm compatibility native riêng |
| 74 | Migration với 50.000 notes | Đo first launch và correctness |
| 75 | CI test trên DB rỗng | Không coi đủ coverage của DB cũ |
| 76 | Test trên device giả nhưng không Play | Đánh dấu chỉ là local validation |
| 77 | Pre-launch report xanh | Không thay multi-version update test |
| 78 | Bug P0 phát hiện trong testing | No-Go, không mở rộng rollout |
| 79 | Rollout đã tới một số người | Forward fix thay vì hứa downgrade an toàn |
| 80 | Release candidate được đề nghị Go | Có evidence version→version, DB, owner, UX, policy |

### 28.1. Nhóm theo mức test

| Nhóm | Các ca ví dụ | Công cụ/bằng chứng |
|---|---|---|
| Installer/Play | 1–18 | Play testing track, PackageManager, signing/release state |
| Room migration | 19–40 | Exported schemas, MigrationTestHelper, DB integration |
| UI/lifecycle | 41–45 | Compose UI tests, cold process harness |
| Worker/network | 46–57 | WorkManager tests + fake HTTP + Room outbox |
| Session/security | 58–64 | Auth/DAO/keystore tests |
| Attachments/storage | 65–70 | File/URI/provider tests trên device |
| OS/performance | 71–75 | API26/35, device tests/trace/benchmark |
| Release gate | 76–80 | Evidence, owner, Go/No-Go |

Một test có thể bao phủ vài hàng, nhưng không dùng một **test tổng hợp duy nhất** để thay mọi ca; nó sẽ khó biết chính xác lỗi xảy ra ở migration, installer, auth hay worker.

### 28.2. Điều kiện FAIL có thể quan sát

Đường 106→107 fail nếu note N42 biến mất, body bị cắt, ACK floor tự nhảy 6, C6 mất, UI ghi SYNCED sai, Worker dùng account B, signature làm update không thể cài hoặc app107 không mở được DB. “Không crash” là **cần nhưng chưa đủ**.

### 28.3. Test N/A cần lý do

Nếu StudyNotes không mã hóa DB hoặc không có attachment, các hàng encryption/URI có thể N/A. Nhưng không coi một kiểm thử WorkManager thành N/A chỉ vì Wi-Fi offline; chính offline pending là một hành trình cốt lõi của module.

## 29. Bài thực hành: xác minh nâng từ bản người thử đang cài

**Đề bài:** Bạn là QA engineer của nhóm StudyNotes. Release candidate 107 được chuẩn bị cho Google Play testing track. Một số tester vẫn ở 104/105/106, với dữ liệu ghi chú cá nhân có thể chưa đồng bộ. Hãy xây kế hoạch kiểm để không mất dữ liệu hoặc đưa trạng thái sync sai.

### 29.1. Dữ liệu chung

| Mục | Giá trị dùng trong bài |
|---|---|
| Application ID | `com.example.studynotes` |
| Bản 104 | `versionCode=104`, Room schema3 |
| Bản 105 | `versionCode=105`, Room schema4 |
| Bản 106 | `versionCode=106`, Room schema4 |
| Bản mới 107 | `versionCode=107`, Room schema5 |
| Schema change | Thêm `notes.lastViewedAt=0` và `sync_outbox.attemptCount=0` |
| Room migrations | Cần 3→4 theo schema thật và 4→5 |
| App account A | A/S12/N42, body hai dòng |
| Local/ACK | 6 / 5 |
| Outbox | C6 QUEUED, server chưa ACK |
| App account B | B/N42 có nội dung khác |
| Tester Play account | T1 opt-in track theo điều kiện |
| Network fixture | Offline trong các ca chỉ định |
| Device coverage | D1 Android API35; D2 Android API26 |

Các ca **A–G độc lập**: reset phù hợp giữa các ca. Không sử dụng ACK trong ca F để thay expected pending của ca A hoặc B.

### Ca A — Người thử ở bản 106 cập nhật qua Play

~~~text
T0: D1 có app106 Play-signed, account A.
    Room A/N42 rev6/ACK5, C6 QUEUED.
T1: T1 có quyền nhận release107 từ testing track.
T2: Play cập nhật app trên cùng package; không uninstall.
T3: Xác minh installed code107.
T4: Mở A/S12/N42 khi offline.

Expected:
  DB schema5 mở được từ schema4.
  N42 body không đổi.
  C6 vẫn unresolved với ID/owner/payload đúng.
  Badge vẫn "Chưa đồng bộ".
~~~

**Yêu cầu:** ghi ít nhất ba bằng chứng *trước* và ba bằng chứng *sau* update; phân loại kết quả `install pass` và `data pass` riêng.

### Ca B — Bỏ qua hai bản phát hành

~~~text
T0: D2 có app104, Room schema3 đã lưu fixture.
T1: Người thử chưa từng mở app105/106.
T2: Cài app107 hợp lệ, không xóa dữ liệu.

Expected:
  Room chạy đường migration 3→4→5,
  không giả định bản105/106 đã chạy.
  Note và outbox được giữ đúng.
~~~

**Yêu cầu:** giải thích vì sao chỉ test `MIGRATION_4_5` không đủ. Cần thêm test input nào từ schema3?

### Ca C — Cập nhật nhưng Worker còn chờ

~~~text
T0: App106 đã enqueue một WorkRequest cho C6.
T1: OS chưa chạy work do constraint network.
T2: App107 được cài và mở khi offline.
T3: Worker class tên mới khác bản106.

Expected:
  Work cũ có thể cần compatibility/reconcile.
  Không mất C6 trong Room.
  Không tạo hai uploads với ID khác nhau.
  Khi đủ điều kiện, sync đúng owner A.
~~~

**Yêu cầu:** nêu vì sao không sửa trực tiếp database nội bộ WorkManager để “chuyển tên worker”.

### Ca D — Người thử vừa đổi tài khoản

~~~text
T0: A/N42 còn rev6/C6 QUEUED.
T1: User logout A rồi login B.
T2: Update app106→107.
T3: App mở B/N42.

Expected:
  B không nhìn thấy A/N42.
  C6 không được gửi với token B.
  A cache được giữ hoặc xử lý theo privacy policy,
  không tự gắn vào account B.
~~~

**Yêu cầu:** nêu nơi kiểm authorization ở UI, repository và backend.

### Ca E — Attachment chưa upload

~~~text
T0: App106 có ảnh ATT1 gắn vào A/N42.
T1: Room lưu URI hoặc copy app-private đúng contract.
T2: Update lên app107 và cold launch khi offline.

Expected:
  ATT1 vẫn mở được nếu app đã cam kết lưu bền.
  URI revoke/file missing có lỗi hợp lý.
  ATT1 chưa ACK vẫn pending, không bị mất metadata.
~~~

**Yêu cầu:** đề xuất phương án migration khi đổi thư mục file và cách phục hồi nếu app chết giữa lúc copy.

### Ca F — ACK cũ đến muộn

~~~text
T0: App107 đã mở, localRev6/C6 đang gửi.
T1: User sửa N42, tạo localRev7/C7.
T2: Server ACK đúng C6.

Expected:
  C6 ACK.
  ACK floor tối đa lên 6 theo policy.
  Body rev7 còn.
  C7 chưa ACK, UI "Chưa đồng bộ".
~~~

**Yêu cầu:** xác định một câu SQL/update sai có thể làm mất pending của rev7 và cách guard.

### Ca G — Update thất bại sau khi đã đổi APK

~~~text
T0: Play cài app107 thành công.
T1: App107 crash khi Room mở DB schema4:
    "Missing migration from 4 to 5".
T2: Nhóm đề nghị bật destructive fallback để app không crash.

Expected:
  Không chấp nhận destructive reset cho offline notes.
  Đưa release về trạng thái No-Go.
  Cung cấp đúng migration + tests, build artifact sửa.
~~~

**Yêu cầu:** giải thích vì sao không thể kết luận đây là lỗi Play signing hoặc chỉ rollback về app106 một cách an toàn.

### 29.2. Hướng tự đối chiếu

| Ca | Bất biến và đáp án |
|---|---|
| A | Installed code106→107 thực; Room body/revision/owner/C6 và UI pending còn |
| B | Cần DB fixture/schema export thật của bản104, migration 3→4→5 |
| C | WorkManager state có thể lỗi, nhưng Room outbox + stable commandId và reconciliation giữ dữ liệu |
| D | Auth/session/owner guard ở UI, DAO/repository và server; không lấy token B cho C6 |
| E | URI grant/copy bền; migration file cần copy/verify trước cleanup, idempotent |
| F | ACK C6 không đồng nghĩa localRev7 ACK; guard theo commandId/revision |
| G | Missing migration là lỗi data layer sau install, destructive reset là P0 cho offline notes |

### 29.3. Bài làm bổ sung

Viết một bảng test run gồm: `sourceCode`, `sourceSchema`, `targetCode`, `targetSchema`, `OS API`, `installMethod`, `preUpdateFixture`, `postUpdateAssertions` và `result`. Khi không đủ bằng chứng cho một field, ghi `NOT_VERIFIED` thay vì đoán.

### 29.4. Tiêu chí đạt

Người học phải chứng minh được **app thực sự được cập nhật từ bản người thử đã cài** và dữ liệu có trước đó vẫn đúng sau migration; hiểu rằng Play update, Room schema, DataStore/session và WorkManager state là các lớp khác nhau. Một test “app107 chạy được trên máy mới” không đạt bài này.

## 30. Hướng triển khai test tự động và phân lớp trách nhiệm

Một pipeline có thể chia thành các phần:

~~~mermaid
flowchart TD
    Old["App104/105/106 fixtures"] --> Verify["Kiểm schema + data snapshots"]
    Verify --> Mig["Room migration tests 3→5, 4→5"]
    Mig --> Build["Build app107 candidate + provenance"]
    Build --> TestInstall["Fresh install + local update tests"]
    TestInstall --> Play["Play testing-track update trên device"]
    Play --> Data["Kiểm Room/outbox/attachment/session"]
    Data --> UI["Kiểm Compose editor + notebook badge"]
    UI --> Network["Fake ACK/retry/account security"]
    Network --> Gate{"Có P0 hoặc blocker?"}
    Gate -->|Có| Fix["No-Go, sửa release candidate"]
    Gate -->|Không| Review["Human QA/release review"]
~~~

### 30.1. Các việc thích hợp tự động

- Room MigrationTestHelper cho từng source schema.
- DAO integration test giữ body/revisions/outbox.
- Unit test sync status reducer và ACK guards.
- Compose rendering tests cho SAVED_ON_DEVICE + PENDING.
- Instrumented test trên API26/API35 đại diện.
- CI build artifact/manifest/signing metadata checks.
- External harness trước/sau update ở lab devices nếu tổ chức có hạ tầng.

### 30.2. Các việc cần evidence từ Play/người thử

- Tester thực đang cài versionCode nào.
- Eligibility của tester/track và release hiện hành.
- Đường update **qua Play** đã hoàn tất với package/signing hợp lệ.
- Những phiên bản cũ còn ngoài lab đang được người dùng thật sử dụng.
- Chính sách Play/review/rollout thực tế lúc phát hành.

Đừng tự tạo một report “Play tested” khi chỉ chạy bundletool hoặc local `adb install -r`. Local update có giá trị, nhưng báo đúng lớp đã kiểm.

### 30.3. Với máy thử có dữ liệu riêng

Ưu tiên test bằng account/notes giả, sự đồng ý của người thử và hệ thống quản lý test devices. Nếu cần chẩn đoán vấn đề người dùng thật, không tự động trích toàn bộ SQLite database, token hoặc attachment vào CI artifacts. Tối thiểu hóa evidence nhạy cảm.

## 31. Mẫu xử lý một failure report

Giả sử một người thử báo: “Sau khi cập nhật từ 105 lên 107, ghi chú nháp biến mất”.

### 31.1. Xác minh hiện tượng trước khi sửa

~~~text
User reports:
  App previously installed: unknown until verified.
  Claimed versions: 105 → 107.
  Device: Android API35 (to verify).
  Note: fixture A/N42 (in QA repro only).
  Expected: local revision6/ACK5/C6 pending retained.
  Actual: editor blank (need DB/owner verification).

Initial classification: SUSPECTED DATA LOSS / P0 pending evidence.
~~~

### 31.2. Các giả thuyết có thể bác bỏ

1. Migration 4→5 chưa đăng ký, database không mở được.
2. Migration chạy nhưng một SELECT/COPY làm mất row.
3. DB còn A/N42, nhưng app khởi động bằng session B/DAO lọc sai.
4. Room còn note, nhưng UI initial state rỗng/Flow chưa collect.
5. App đã bị clear data/uninstall chứ không phải in-place update.
6. App chạy nhầm package/flavor hoặc reset user DB trong first-run logic.

### 31.3. Thứ tự thu bằng chứng

- Installed package, source version/candidate, signing/update path.
- DB mở thành công hay không, Room schema version.
- Row A/N42, C6 có còn trong DB test copy/fixture không.
- Session state; B/N42 có bị trả nhầm không.
- DAO/Flow emission và Compose UI.
- Backend ACK records (nếu cần) để xem user đã đồng bộ thực hay chưa.

Nếu DB còn nhưng UI blank, không nên vội viết SQL migration mới; cần sửa ViewModel/query/session. Nếu DB bị xóa bởi destructive fallback, đó là lỗi data handling nghiêm trọng; phải ngừng rollout và đánh giá khôi phục.

### 31.4. Mẫu kết luận có giới hạn

~~~text
Observed:
  Source app105 Room schema4 → target app107 schema5.
  Update path: Play internal track, same package.
  Migration log: successful OR failed (record result).
  Post-update A/N42 row: present OR missing.
  UI result: editor blank on first launch.
  Root cause: NOT YET CONFIRMED until data/session checked.

Decision:
  No-Go pending evidence and corrective action.
~~~

Đây là **mẫu**, không phải kết quả kiểm thử thật; không điền `successful` hoặc `present` khi không có bằng chứng.

## 32. Điều kiện Go/No-Go cho một bản update có dữ liệu cũ

Một release candidate có thể được Play chấp nhận upload nhưng vẫn chưa đủ an toàn để mở rộng tester hoặc production. Người phê duyệt cần xem **từng đường nâng cấp còn có người dùng**, không chỉ kết quả fresh install.

### 32.1. Những trường hợp No-Go bắt buộc

- App107 không thể cập nhật bản Play-signed hợp lệ do package, signing hoặc versionCode sai.
- Một nhóm tester còn ở code104/schema3 nhưng không có migration 3→5 và kết quả kiểm thích hợp.
- Room DB bị xóa/reset hoặc mất note/outbox sau cập nhật.
- `localRevision=6, ACK5` tự biến thành `ACK6` khi chưa có server evidence.
- C6 bị xóa, tạo command trùng với ID mới sai idempotency hoặc gửi bằng token B.
- Account B nhìn thấy A/N42 do migration, session hoặc DAO lọc sai.
- App không mở được DB hoặc crash startup trên Android version cam kết hỗ trợ.
- Attachment đã cam kết lưu bền không còn đọc được và app không có đường phục hồi hợp lệ.
- Worker class/input thay đổi khiến outbox kẹt mà không có reconciliation.
- Destructive fallback migration được bật ngoài chính sách bảo vệ dữ liệu đã phê duyệt.
- Chưa xác minh các yêu cầu phát hành/target API Play hiện hành và trạng thái track thực.

### 32.2. Những lỗi có thể đánh giá theo rủi ro

Ví dụ một bộ lọc UI mất lựa chọn cũ nhưng không làm lộ hoặc mất dữ liệu có thể là P2 nếu product policy cho phép. WorkManager bị trì hoãn trong giới hạn OS có thể chấp nhận khi C6 vẫn bền và UI báo pending đúng. Nhưng **không bao giờ** đánh đồng work delayed với command đã ACK.

### 32.3. Số liệu cần tách

| Chỉ số | Câu hỏi đo |
|---|---|
| Install/update success | Tester nào thực sự nhận và cài code107? |
| First-launch DB open | App107 mở schema cũ có lỗi không? |
| Migration data integrity | Body, owner, revisions, outbox còn đúng? |
| UI after upgrade | Người dùng có thấy nội dung và nhãn đúng? |
| Work recovery | Pending command có thể retry và ACK đúng? |
| Post-update crashes/ANRs | Thiết bị/OS/source app version nào bị ảnh hưởng? |
| Attachment availability | Tệp đã lưu có mở lại được? |
| Account boundary failures | Có tình huống nào B đọc dữ liệu A? |
| Release state | Track draft/review/rollout đang ở đâu? |

Không dùng chỉ số “cài thành công” thay cho “không mất dữ liệu”. Thu metrics trên người dùng thật phải tôn trọng quyền riêng tư; tránh gửi raw note body/token hoặc URI nhạy cảm vào telemetry.

## 33. Phát hành theo giai đoạn và xử lý sự cố

### 33.1. Tách thử trong lab khỏi release thực

Sau Room/DAO/instrumented tests, dùng Google Play internal/closed testing nếu phù hợp. Đảm bảo người thử có dữ liệu nguồn thực và opt-in hợp lệ để kiểm **đường update qua Play**. Play Console có thể có review, managed publishing hoặc các yêu cầu tùy app; không coi upload AAB là người thử đã nhận bản.

### 33.2. Theo dõi theo phiên bản nguồn

Một tỷ lệ cập nhật thành công tổng thể cao có thể che lỗi `104→107` nếu nhóm code104 ít người. Khi có dữ liệu được phép thu, phân nhóm lỗi theo installed source version, DB schema/OS/device. Không chỉ báo “99% update success” khi nhánh nhỏ mất bản nháp 100%.

### 33.3. Dừng rollout không tự hoàn nguyên database

Nếu người dùng đã nhận app107 và mở DB schema5, dừng rollout không giúp họ trở lại schema4. Bản code106 có thể không mở schema5 và Play/Android có thể không chấp nhận downgrade. Cần chuẩn bị **forward fix** (ví dụ code108) và kế hoạch recovery; không hứa hạ versionCode để sửa ngay.

### 33.4. Nếu phải tạm dừng đồng bộ

Một cơ chế feature flag có thể tạm ngừng sync không cốt lõi trong một số tình huống, nhưng phải giữ C6 và mọi unsynced draft. Khi sửa, WorkManager reconciler tiếp tục xử lý đúng command/account. Không xóa outbox hoặc báo “Đã đồng bộ” chỉ để hạ số lỗi trên dashboard.

### 33.5. Cổng compliance và dữ liệu tách biệt

Đạt chính sách target API, Play App Signing hoặc App content không chứng minh Room migration pass. Cả **phát hành hợp lệ** và **bảo toàn dữ liệu** đều phải được kiểm với bằng chứng phù hợp.

## 34. Checklist trước khi chấp nhận đường nâng cấp

### 34.1. Phiên bản nguồn và cài đặt

- [ ] Có danh sách versionCode còn được tester sử dụng.
- [ ] Đã kiểm installed versionCode thực trước update.
- [ ] Đã kiểm đúng applicationId, versionName và signing lineage.
- [ ] Tester opt-in đúng track, release có trạng thái cho phép.
- [ ] Không dùng local debug-signed APK để test đè Play-signed khi key không tương thích.
- [ ] Đã kiểm `104→107`, `105→107` và `106→107` nếu các source còn tồn tại.
- [ ] Không giả định người thử đã chạy version trung gian.
- [ ] Có fresh install107 riêng, không thay cho migration test.
- [ ] Không uninstall, clear storage hoặc reset DB trong ca in-place update.
- [ ] Installed versionCode sau update đúng 107, không phải bản cũ hoặc code108.
- [ ] Thử thiết bị Android API thấp nhất hỗ trợ và OS mới đại diện.

### 34.2. Room và dữ liệu offline

- [ ] Đã có schema exports/fixtures thật từ Room schema3/4.
- [ ] Migration 3→4 và 4→5 được đăng ký đúng với app107.
- [ ] MigrationTestHelper kiểm 3→5 và 4→5.
- [ ] Schema validation pass và data assertions pass riêng.
- [ ] New columns `lastViewedAt/attemptCount` có default hợp lệ.
- [ ] Không dùng destructive fallback để che missing migration.
- [ ] Body A/N42 vẫn có hai dòng, cùng owner A và notebook S12.
- [ ] localRevision6 và lastAckedLocalRevision5 giữ nguyên trong ca offline.
- [ ] C6 còn stable commandId, owner, payload, server validator và unresolved state.
- [ ] Không mất tombstone/foreign key/index quan trọng.
- [ ] A/N42 và B/N42 cùng ID không bị merge/cross-account.
- [ ] Có test case DB hỏng/migration lỗi không tự xóa dữ liệu.
- [ ] Có test first launch trên dataset đại diện về kích thước.

### 34.3. Session, WorkManager và attachments

- [ ] DataStore/SharedPreferences migration có policy rõ.
- [ ] Account A không tự chuyển sang B sau update.
- [ ] Token hết hạn được xử lý bằng reauth đúng owner.
- [ ] Nếu app dùng encryption, Keystore/key migration được thử.
- [ ] Persisted WorkManager jobs từ bản cũ có chiến lược tương thích/reconcile.
- [ ] App khởi động lại có thể thấy unresolved outbox và reschedule an toàn.
- [ ] Không gửi trùng C6 với ID mới, kể cả khi Worker cũ và mới đều chạy.
- [ ] WorkInfo SUCCEEDED không tự làm note SYNCED.
- [ ] ACK rev6 không clear local rev7 hoặc C7.
- [ ] Worker của account A không dùng token B.
- [ ] Attachment URI/content còn đọc được theo hợp đồng sau update.
- [ ] Nếu di chuyển file, có cơ chế copy/verify/cleanup và crash recovery.

### 34.4. UI và quyết định release

- [ ] Mở A/S12/N42 trên app107 vẫn thấy đúng nội dung.
- [ ] Badge “Đã lưu trên thiết bị”/“Chưa đồng bộ” phản ánh Room.
- [ ] UI Loading không tự vẽ note rỗng/ACK giả.
- [ ] Activity recreation không được coi là process-death test.
- [ ] Có cold-process restart sau update với file DB còn nguyên.
- [ ] Có ca network offline, reconnect/ACK, waiting auth và conflict.
- [ ] Deep link/notification cũ không mở note A khi B active.
- [ ] Đã kiểm IME/Back/WindowInsets nếu target/library thay đổi.
- [ ] Có báo cáo PASS/FAIL/NOT_RUN/N/A kèm environment/evidence.
- [ ] Không còn P0 về mất dữ liệu, security hoặc app không mở được.
- [ ] Chính sách Play tại thời điểm phát hành đã xác minh.
- [ ] Có người phê duyệt Go/No-Go và kế hoạch forward fix/monitoring.
- [ ] Báo cáo không chứa thông tin riêng tư người thử.

## 35. Mẫu báo cáo bàn giao release candidate

Báo cáo sau sử dụng **placeholder**, không phải kết quả đã chạy:

~~~text
RELEASE:
  App: StudyNotes / com.example.studynotes
  Candidate: versionCode107 / 1.7.0
  Source commit: <record actual build SHA>
  Room target schema: 5
  Install route: Play internal testing
  Play release state: NOT_YET_VERIFIED

UPGRADE SOURCE PATHS:
  104/schema3 → 107/schema5: NOT_RUN
  105/schema4 → 107/schema5: NOT_RUN
  106/schema4 → 107/schema5: NOT_RUN
  Fresh install107: NOT_RUN (separate)

FIXTURE:
  A/S12/N42 body two lines
  localRevision=6, lastAckedLocalRevision=5
  C6 QUEUED; server offline
  Account B/N42 has different text

ASSERTIONS:
  Real installed source and target versions: NOT_VERIFIED
  Play/signing update path: NOT_VERIFIED
  Room migration chain: NOT_RUN
  Note body and owner retained: NOT_RUN
  C6 identity/revision/status retained: NOT_RUN
  Compose editor and notebook pending UI: NOT_RUN
  Cold-process restart: NOT_RUN
  WorkManager retry/recovery: NOT_RUN
  A/B account isolation: NOT_RUN
  Attachment if applicable: NOT_RUN

BLOCKERS:
  Not evaluated.

DECISION:
  NO-GO pending required evidence.
~~~

### 35.1. Một PASS thực phải có provenance

Ghi test run ID, OS/API, sourceCode/sourceSchema, targetCode/targetSchema, package/signing/install method, thời điểm và những assertions đã thực hiện. Không biến một lệnh/test scaffold có thể chạy thành “đã kiểm” khi chưa có log/results thực.

### 35.2. Chỉ số tổng hợp phải giữ nhánh nguồn

Một bản update có thể đạt 99% số máy nhưng lỗi 100% với nhóm schema3 còn lại. Release gate phải xem từng source/schema path trọng yếu; lỗi mất dữ liệu không chấp nhận chỉ vì số người ảnh hưởng ít.

### 35.3. Trách nhiệm phê duyệt

Người viết migration, QA và release approver có thể khác nhau. Các hành động tải lên/publish Google Play phải đi theo quyền và phê duyệt của tổ chức. Bài này chỉ hướng dẫn lập kế hoạch và kiểm chứng, **không tuyên bố đã upload hay rollout thật**.

## 36. Tài liệu tham khảo chính thức

Các liên kết là điểm bắt đầu cho thư viện/công cụ; cần xác nhận tài liệu theo phiên AndroidX, AGP và chính sách Play đang dùng:

- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): manual/auto migration và schema export.
- [Android Developers — Test a Room database](https://developer.android.com/training/data-storage/room/testing-db): MigrationTestHelper, schema/DAO assertions.
- [Android Developers — Save data using Room](https://developer.android.com/training/data-storage/room): entity, DAO, database lifecycle.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): migration preferences và typed data.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): transient state vs persistent storage.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room source of truth và outbox sync.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent work, constraints, retry.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent-testing): WorkManager testing APIs.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): app signing/upload key và APK update.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): Play distribution.
- [Android Developers — Publish your app](https://developer.android.com/studio/publish): chuẩn bị và quản lý bản release.
- [Android Developers — Test app compatibility](https://developer.android.com/guide/app-compatibility/test-debug): OS/target behaviors.
- [Android Developers — Testing fundamentals](https://developer.android.com/training/testing/fundamentals): các tầng kiểm thử.
- [Android Developers — Android Keystore](https://developer.android.com/privacy-and-security/keystore): key storage và bảo mật.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): quyền truy cập ảnh URI.
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing): test state và hành trình.
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/): testing tracks, release state.
- [Google Play Console](https://play.google.com/console/): kiểm trạng thái track/phiên bản thực.
- [Google Play — Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878): chính sách hiệu lực lúc upload.
- [Google Play Policy Center](https://play.google.com/about/developer-content-policy/): khai báo và quy định phát hành.

**Ghi nhớ:** kiểm nâng cấp phải bắt đầu từ **phiên bản thực tế người thử đang cài**, không phải từ một app107 vừa được cài sạch. Với StudyNotes cần theo dõi đường `104→107`, `105→107` và `106→107` theo nguồn vẫn còn người dùng, giữ nguyên app data giữa hai pha. Room migration chỉ đạt khi **body, owner, revision, outbox và quan hệ dữ liệu** được giữ đúng; session, WorkManager và attachments cần kiểm riêng. Play testing track xác minh đường phân phối, còn **mở lại A/N42 ngoại tuyến sau cập nhật, giữ C6 pending tới ACK hợp lệ và không hiển thị/gửi dữ liệu A dưới account B** mới là bằng chứng đường nâng cấp an toàn.


