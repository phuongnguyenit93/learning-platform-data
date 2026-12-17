# Chuẩn bị bản sửa có versionCode mới và kiểm tra đường cập nhật

Ứng dụng Notes Offline viết bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow** để hiển thị, **Room** để lưu dữ liệu và **WorkManager** để gửi các mutation còn chờ. Bản production đang ở `versionCode = 10420`, `versionName = "1.4.3"`. Sau phát hành, đội phát hiện khi mở sâu từ thông báo, một số thiết bị vào sai ghi chú; đồng thời một thay đổi migration sắp tới phải không làm mất outbox của người dùng đang offline.

Đội sửa xong một dòng điều hướng, build một AAB và chuẩn bị tải lên Google Play. Nhưng AAB vẫn mang `versionCode = 10420`. Có người đề nghị xóa app rồi cài bản mới để kiểm tra; người khác đề nghị ký bằng keystore debug vì “test thôi”; người thứ ba đề nghị nếu release lỗi thì tải lại AAB cũ `10420` lên production để rollback.

**Cả ba hướng đều có thể bỏ sót hoặc phá đúng mục tiêu của bản sửa.** Bản cập nhật phải có định danh phiên bản phù hợp, đi qua đúng đường phân phối/chữ ký, nâng cấp trên dữ liệu **đang tồn tại** và có kế hoạch theo dõi sau phát hành.

Bài **“Chuẩn bị bản sửa có versionCode mới và kiểm tra đường cập nhật”** thuộc chương **Theo dõi sau phát hành** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Đây là kỹ năng kết nối **phát hiện lỗi production → sửa tối thiểu → tăng versionCode → đóng gói/ký → kiểm đường cập nhật → triển khai có kiểm soát → giám sát → xử lý khi có regression**. Tính đúng của Kotlin/Compose, Room, WorkManager và Google Play quan trọng hơn việc đơn thuần thấy “Build successful”.

> **Bất biến:** Không coi “mở được khi cài mới” là bằng chứng cập nhật an toàn. Một update hợp lệ phải hướng từ bản đang được phân phối sang **phiên bản có versionCode cao hơn**, có **cùng applicationId** và **chuỗi chữ ký được Android chấp nhận**, vượt yêu cầu phân phối thiết bị/track, và bảo toàn dữ liệu người dùng theo chính sách.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt `versionCode` (thứ tự cập nhật), `versionName` (nhãn cho người dùng), Room schema version và API version.
2. Giải thích vì sao mã sửa nhỏ vẫn cần `versionCode` mới khi upload bản cập nhật.
3. Hiểu giới hạn `versionCode` do Google Play đặt ra và kiểm tra mã đang dùng trên các tracks.
4. Chọn versionCode mới **không va chạm** với artifacts đã tải lên, các track test và chính sách nhiều biến thể.
5. Giữ `applicationId` đúng để Android coi đây là bản cập nhật cùng ứng dụng.
6. Phân biệt APK signing certificate trên máy và **upload certificate** khi sử dụng Play App Signing.
7. Nhận diện vì sao build debug và APK ký bằng upload key không nhất thiết cập nhật được app đã cài từ Play.
8. Khóa ref/source/dependency để hotfix chỉ chứa các thay đổi được duyệt.
9. Dựng AAB đã ký và kiểm tra metadata package/version trước upload.
10. Kiểm tra eligibility của thiết bị: minSdk, target SDK, ABI, feature requirements, split APKs và phân phối theo track.
11. Chọn test track phù hợp mà không gửi bản hotfix đến người dùng production trước khi duyệt.
12. Kiểm tra **đường nâng cấp** từ bản production có dữ liệu Room thực tế sang bản hotfix.
13. Phân biệt nâng `versionCode` với nâng Room `@Database(version=...)`.
14. Thiết kế migration không phá dữ liệu và test đầy đủ từ các schema versions đang hỗ trợ.
15. Giữ outbox chưa ACK, mutation IDs, accountId và WorkManager state qua nâng cấp.
16. Hiểu hậu quả của việc đổi tên `Worker` khi WorkSpec cũ đã được lưu.
17. Kiểm tra DataStore, SavedState, notification/deep link, permissions và đăng nhập sau update.
18. Kiểm tra backend/API contract khi nhiều phiên bản app cùng tồn tại.
19. Phân biệt cài sạch, `adb install -r`, Play testing-track update và internal app sharing.
20. Hiểu `versionCode` tăng nhưng `versionName` có thể đặt theo quy ước release rõ ràng.
21. Kiểm thử downgrade không được dùng làm “rollback” thông thường trên Play.
22. Biết staged rollout, tạm dừng, mở rộng và cách phục hồi khi bản hotfix lỗi.
23. Thiết kế số đo crash/ANR, failed sync, login, startup và business correctness theo **versionCode**.
24. Không nhầm hoạt động của Play Console với cập nhật đã thực sự cài lên mọi thiết bị.
25. Lập release checklist, ma trận nghiệm thu, ca tự luyện và lời giải độc lập.

## 2. Dữ kiện xuyên suốt: từ v1.4.3 sang v1.4.4

| Thuộc tính | Bản đang phát hành | Bản sửa đề xuất |
| --- | --- | --- |
| `applicationId` | `com.example.notes` | **Giữ nguyên** |
| `versionCode` | `10420` | `10421` |
| `versionName` | `1.4.3` | `1.4.4` |
| Android build | AAB, Play App Signing | AAB, cùng Play app |
| Upload key | `U1` đã đăng ký | `U1` hoặc upload key mới đã reset đúng quy trình |
| App signing key trên thiết bị | `S1` do Play quản lý | `S1`/signing lineage hợp lệ |
| Room schema | `8` | `8` nếu không đổi schema; `9` nếu thêm cột |
| Backend | Hỗ trợ v1.4.3 | Tiếp tục hỗ trợ v1.4.3 và v1.4.4 |
| Phân phối | production rollout đã hoàn tất | internal/closed test → production staged rollout |
| Người dùng | Có data/outbox tồn tại | **Không xóa dữ liệu** |

### 2.1. Dữ liệu cần sống qua update

Tại thời điểm chuẩn bị cập nhật:

| Account | Note | Nội dung tóm tắt | Mutation |
| --- | --- | --- | --- |
| A | N01 | “Ghi chú đang sửa offline” | `a-101 UPDATE PENDING` |
| A | N02 | “Đã lưu máy chủ” | Không |
| B | N01 | “Bản riêng của B” | Không |
| A | N03 | “Ảnh đính kèm” | `a-102 UPLOAD PENDING` |

**Lưu ý:** `A:N01` và `B:N01` là hai thực thể khác nhau dù `noteId` giống nhau. Bản hotfix không được chuyển `a-101` sang B, không được tự báo ACK khi WorkManager chỉ báo SUCCESS, không được xóa file đính kèm local chỉ để migration “sạch”.

### 2.2. Tiêu chí hoàn thành

Bản sửa chỉ đạt khi:

- Người dùng cài `10420` từ **đường phân phối đang dùng** có thể lên `10421` đúng chữ ký và package.
- Room notes/outbox/DataStore/account state tồn tại, migration chính xác.
- WorkManager xử lý pending work đúng policy; không mất hoặc nhân đôi mutation do đổi worker factory/identity.
- Deep link/notification vốn lỗi đã được sửa và regression tests khác không hỏng.
- Play acceptance/track/device eligibility được xác minh.
- Có giám sát theo versionCode và điều kiện dừng rollout.

## 3. Bốn con số dễ bị nhầm

| Giá trị | Ví dụ | Ai sử dụng | Khi nào đổi? |
| --- | --- | --- | --- |
| **`versionCode`** | `10421` | Android/Play để xác định thứ tự version | Mỗi artifact cập nhật mới cần mã phù hợp, tăng khi release |
| **`versionName`** | `"1.4.4"` | Nhãn hiển thị/marketing | Theo chính sách versioning của nhóm |
| **Room schema version** | `9` | Room migration/open database | **Chỉ** khi schema DB thay đổi |
| **Backend/API version** | `v2` | HTTP contract và server | Khi protocol thay đổi có quản lý tương thích |

Một hotfix Compose đổi cách xử lý `NavHost` thường chỉ cần versionCode/versionName mới, **không cần tăng Room schema**. Ngược lại, một thay đổi cấu trúc bảng Room cần tăng schema version và migration tương ứng; tăng versionCode của ứng dụng **không tự tạo migration**.

### 3.1. Vì sao `versionName` không thay `versionCode`?

```kotlin
defaultConfig {
    versionCode = 10421
    versionName = "1.4.4"
}
```

Android dùng mã số để so thứ tự nâng cấp. `versionName` có thể trùng, không có ý nghĩa số học, thậm chí chứa text; Play không dựa vào `"1.4.4" > "1.4.3"` để cho phép cài update. Dù vậy, nên chọn versionName dễ hiểu, giúp support và user phân biệt bản đã sửa.

### 3.2. Không dùng ngày giờ trong versionCode mà không kiểm giới hạn

```text
20261215   -> 20,261,215 (số nguyên còn trong giới hạn)
2026121501 -> 2,026,121,501 (có thể vẫn trong giới hạn)
202612150101 -> 202,612,150,101 (vượt giới hạn Play)
```

**Đây chỉ là các phép tính ví dụ**, không phải khuyến nghị format. Google Play có giới hạn versionCode (thường tối đa **2.100.000.000** theo tài liệu Play), nên không dùng timestamp dài tùy ý. Kiểm tra chính sách mới nhất trong Play Console/Android Developers trước khi chọn scheme và nhớ dành không gian cho flavors/ABI splits nếu project dùng.

## 4. Cấu trúc phiên bản theo release policy

Một chính sách có thể:

```text
versionCode: 10420 -> 10421 -> 10422
versionName: 1.4.3 -> 1.4.4 -> 1.4.5
```

Không bắt buộc versionCode phải liên tục +1; quan trọng là **duy nhất/không trùng artifact đã dùng theo Play policy** và **cao hơn phiên bản thiết bị phải nâng từ đó**. Nếu tracks khác đã dùng `10500`, chọn `10421` có thể gây tình trạng test/production precedence khó hiểu hoặc không nhận update ở một nhóm người dùng. Một phương án đơn giản là chọn **mã mới lớn hơn mã cao nhất đã phát hành/upload trong phạm vi ứng dụng và các biến thể liên quan**, đồng thời kiểm giới hạn.

### 4.1. Ví dụ nhiều tracks

| Track | versionCode đã được upload/active | Ghi chú |
| --- | ---: | --- |
| Production | 10420 | Bản cần sửa |
| Internal | 10430 | Một thử nghiệm có sẵn |
| Closed | 10425 | Bản thử pre-release |
| Hotfix candidate | 10421 | Không còn là mã tăng an toàn cho tất cả testers |

Nếu hotfix gửi `10421`, user đang có `10430` **không thể coi `10421` là upgrade**. Với chính sách “mọi tester có thể lên hotfix”, nên cân nhắc mã mới **lớn hơn 10430**, ví dụ `10431` (nếu chưa dùng). Nhưng cần điều phối với nội dung khác: nâng từ code nhánh thử `10430` lên hotfix có thể làm mất thay đổi riêng của nhánh thử nếu không có kế hoạch. **Mã số cao hơn là điều kiện phiên bản, không phải bằng chứng đường migration hợp lệ**.

### 4.2. Không tùy ý tái sử dụng mã đã upload

Không sửa một AAB `10420` rồi upload lại như một artifact mới cùng mã để “ghi đè production”. Google Play quản lý version codes theo lịch sử upload/release; một mã đã dùng không được xem là chỗ trống tùy ý. Nếu phát hành hotfix mới, cấp mã mới được reserve và xác minh trên Console.

## 5. Ba bất biến Android không thể lách bằng versionName

Một update thông thường phải thỏa:

1. **Cùng package name/applicationId** (`com.example.notes`). Đổi sang `com.example.notes.hotfix` tạo **app khác** song song, không thay app cũ.
2. **Chữ ký tương thích** theo cơ chế xác minh Android/Play. Với Play App Signing, APK trên thiết bị thường được Google ký bằng **app signing key** đã đăng ký, không phải upload key mà CI dùng ký AAB.
3. **Version code hợp lệ cho nâng cấp** và thiết bị thỏa điều kiện compatibility/delivery.

### 5.1. Tại sao ký đúng AAB vẫn có thể không cập nhật được local debug app?

```text
App debug cài từ Android Studio:
  package com.example.notes
  signer DEBUG_CERT

Play APK:
  package com.example.notes
  signer APP_SIGNING_CERT S1

Dù Play versionCode=10421 > debug versionCode=10420,
signatures không tương thích -> cài đè thất bại.
```

**Không** khuyên tester “uninstall debug và cài Play” rồi nói đã kiểm đường update, vì uninstall xóa app-private data (trừ những cơ chế backup/restore có điều kiện). Để test update thật, bắt đầu từ **bản đã cài bằng Play** hoặc một fixture APK cũ và APK mới có signing lineage đúng.

### 5.2. Upload key không phải app signing key

Khi dùng **Play App Signing**:

- CI ký AAB bằng **upload key** được Play chấp nhận.
- Google Play tạo/ký APKs phân phối bằng **app signing key**.
- Reset upload key không tự đổi app signing key trên máy.
- Nếu app signing key có key upgrade/rotation, phải kiểm đúng Android/Play signing lineage/device behavior và tài liệu hiện hành, không tự áp giả thiết một cert cho mọi thế hệ thiết bị.

Nếu ứng dụng phát hành ngoài Play, cơ chế ký/certificate có thể khác, không sao chép kết luận cho tất cả stores.

## 6. Vòng đời của một bản hotfix sau phát hành

```mermaid
flowchart TD
    A[Production monitoring: bug + affected versions] --> B[Triage severity/scope]
    B --> C{Có cần hotfix binary?}
    C -- Không --> D[Server config/operational mitigation nếu an toàn]
    C -- Có --> E[Chọn reviewed fix + regression tests]
    E --> F[Reserve versionCode mới]
    F --> G[Build & sign AAB]
    G --> H[Kiểm package/version/certificate]
    H --> I[Test nâng cấp từ bản đã phát hành]
    I --> J{Room/outbox/Worker/Deep link đúng?}
    J -- Không --> E
    J -- Có --> K[Play testing track + eligibility]
    K --> L[Production staged rollout + monitoring]
    L --> M{SLO/guardrail đạt?}
    M -- Không --> N[Halt rollout + mitigation + versionCode cao hơn]
    M -- Có --> O[Expand rollout + close incident]
```

Các mũi tên là **chính sách đề xuất**, không phải tự động mọi lần phát hành. Một sự cố bảo mật nghiêm trọng có thể cần disable server endpoint ngay, nhưng vẫn phải bảo toàn quyền người dùng và khả năng sync/recovery.

### 6.1. Chọn scope hotfix

Nếu lỗi chỉ ở một deep link, thay đổi nên hẹp: route parsing, auth/session guard, test hành vi A/B. Tránh trộn nâng AGP/Kotlin/Room, đổi targetSdk và refactor networking trong cùng release khẩn cấp nếu không cần. Mỗi thay đổi ngoài scope tăng số đường cần test và khó tìm regression.

### 6.2. Định nghĩa mức nghiêm trọng bằng dữ liệu

| Mức tham khảo | Ví dụ | Ứng xử |
| --- | --- | --- |
| Blocker dữ liệu/bảo mật | A:N01 có thể mở dưới account B | Chặn/mitigate ngay; hotfix ưu tiên |
| Major | Crash > ngưỡng theo phiên bản | Đánh giá halt staged rollout và sửa |
| Medium | Một deep link hiếm không hoạt động | Hotfix theo lịch ngắn và test |
| Minor | Căn lề không đều trên một thiết bị | Gom release kế tiếp nếu không gây hại |

Không tự đặt ngưỡng crash phổ quát cho mọi sản phẩm. Đội cần có **guardrails được duyệt** trước release, dựa baseline của ứng dụng.

## 7. Chuẩn bị source hotfix được kiểm soát

Một workflow nguồn tin cậy:

1. Xác định đúng production commit/tag chứa `10420`.
2. Mở nhánh `hotfix/1.4.4` từ commit đó hoặc từ nhánh release phù hợp.
3. Cherry-pick/áp dụng **chỉ** fix, unit/integration tests.
4. Review cả code, Gradle/build logic, manifests, migrations, dependencies.
5. Xác nhận không vô tình rollback một thay đổi API/DB bắt buộc từ những build trên track khác.
6. Dựng bản QA minified có dữ liệu fixture.
7. Reserve `versionCode` mới qua một nguồn phát hành duy nhất và audit.
8. Chỉ khi đạt, ký bằng môi trường CI được bảo vệ.

Không sửa trực tiếp release tag `v1.4.3`. Tag bất biến giúp truy vết versionCode và mapping R8; thay tag sau khi user đã nhận APK khiến support không thể xác định binary.

## 8. Chọn versionCode có kiểm tra xung đột

Giả sử các codes đã upload được phép theo metadata release hiện tại:

```text
production: 10420
internal:   10430
closed:     10425
reserved:   10431 (release candidate khác)
```

Đừng dùng `10421` hoặc `10431` cho hotfix mới trong ví dụ này. Một code kế tiếp phù hợp với policy “cao hơn mọi code đã biết” là `10432`, sau khi kiểm không có artifact song song lấy code đó.

### 8.1. Hàm kiểm nội bộ đơn giản

```kotlin
data class VersionReservation(
    val currentInstalledCode: Long,
    val codesAlreadyUsedOrReserved: Set<Long>,
    val candidateCode: Long
)

fun validateUpdateCode(input: VersionReservation) {
    require(input.candidateCode > input.currentInstalledCode) {
        "Hotfix must be newer than installed code"
    }
    require(input.candidateCode !in input.codesAlreadyUsedOrReserved) {
        "versionCode already uploaded or reserved"
    }
    require(input.candidateCode in 1L..2_100_000_000L) {
        "versionCode outside supported Play range"
    }
}
```

**Giới hạn của helper:** Hàm này chỉ kiểm dữ liệu **đầu vào đã biết**; nó không tự truy vấn Play Console, không khóa reservation khi hai pipeline chạy đồng thời, không tự xác định eligibility của các tracks, không tính special multi-APK version codes. Trong sản phẩm cần **một nguồn phân phối code trung tâm** hoặc cơ chế khóa/reserve atomic để không có hai release jobs cùng chọn số.

### 8.2. Vì sao chọn max + 1 vẫn cần kiểm?

- Có người đã reserve code nhưng chưa upload.
- Track thử nghiệm có code cao hơn production.
- Dynamic feature/multi-APK scheme cần khoảng mã dự trữ.
- Một flavor khác có cùng `applicationId` do cấu hình sai.
- Play API/Console metadata có độ trễ hoặc run chưa hoàn tất.
- Code chạm trần Play cho phép.

Kết luận đúng là **“dùng mã duy nhất, hợp lệ, tăng với người dùng mục tiêu”**, không phải “lấy ngày hôm nay làm versionCode và hy vọng”.

## 9. Gradle Kotlin DSL: version thuộc artifact build

Một cấu hình minh họa cho project `:app`:

```kotlin
// app/build.gradle.kts — phần bên trong android { }
android {
    namespace = "com.example.notes"

    defaultConfig {
        applicationId = "com.example.notes"
        minSdk = 26
        targetSdk = 35

        versionCode = 10421
        versionName = "1.4.4"
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
        }
    }
}
```

`10421` ở đây phù hợp tình huống **chỉ có production 10420 và không có code cao hơn**. Nếu tracks đã có `10430` như phần 8, phải dùng code đã reserve khác (`10432` hoặc mã khác hợp lệ). Các số SDK là minh họa; thực tế dùng cấu hình module đã duyệt. Phần `signingConfigs` và `proguardFiles` có thể được định nghĩa riêng theo project.

### 9.1. Nguồn version code từ CI không phải secret

Một mẫu có thể inject qua Gradle project properties:

```kotlin
// app/build.gradle.kts — khai trong module Gradle,
 // ngoài android { }:
val ciVersionCode = providers
    .gradleProperty("releaseVersionCode")
    .orNull
val ciVersionName = providers
    .gradleProperty("releaseVersionName")
    .orNull

android {
    defaultConfig {
        if (ciVersionCode != null) {
            val parsed = ciVersionCode.toIntOrNull()
                ?: error("releaseVersionCode must be an integer")
            require(parsed in 1..2_100_000_000) {
                "releaseVersionCode out of range"
            }
            versionCode = parsed
        } else {
            versionCode = 10420
        }
        versionName = ciVersionName ?: "1.4.3"
    }
}
```

Các đoạn `android { }` ở phần 9 và 9.1 là **hai phương án**, không dán cả hai vào project. Production CI phải **bắt buộc** cung cấp code/name đã reserve cho release; fallback `10420` trong ví dụ chỉ cho phép build/test local, **không được âm thầm release lại mã cũ**.

### 9.2. Cần ràng buộc code và source commit

Một release manifest lưu metadata **không nhạy cảm**:

```yaml
appId: com.example.notes
sourceCommit: "approved-commit-sha"
versionCode: 10432
versionName: "1.4.4"
targetTrack: internal
roomSchemaVersion: 9
expectedUploadCertificate: "approved-public-cert-fingerprint"
```

Đây là dữ liệu minh họa, không yêu cầu tạo file trong bài. CI kiểm artifact thực tế cùng manifest/Play reservation, không cho user sửa riêng Gradle code rồi phát hành code khác mà manifest vẫn ghi cũ.

## 10. Các kiểm tra trước khi dựng AAB

| Check | Vì sao |
| --- | --- |
| `applicationId` đúng | Nếu sai, Play coi là app khác |
| `versionCode` đã reserve | Tránh trùng và downgrade |
| `versionName` đúng release note | Đối chiếu support |
| minSdk/targetSdk phù hợp | Không loại bỏ thiết bị mục tiêu ngoài ý muốn |
| ABI/native dependencies | Đường cài split APK không thiếu .so |
| Manifest merged đúng | Deep link/Activity/Service/permissions |
| Room schema/migrations | Nâng cấp không làm mất DB |
| WorkManager worker name/factory | Persistent WorkSpec chạy được |
| R8 rules minified | Không crash do reflection/DI |
| Upload key/Play App Signing | Artifact được Play nhận và APK cập nhật được |
| Release notes/rollout plan | Có thể thông báo và phản ứng sau phát hành |

Bản hotfix nhỏ vẫn cần check các lớp trên vì Android build/packaging có thể thay đổi do dependency hay configuration khác giữa branches.


## 11. Dựng artifact release đúng variant

Thông thường Android App Bundle được tạo bằng Gradle task:

```bash
# Lệnh minh họa; thực hiện trong project Android thật.
./gradlew --no-daemon :app:lintRelease :app:bundleRelease
```

Tên lint task có thể khác khi dùng flavors và build variants. `bundleRelease` chỉ đáng tin khi cấu hình release đúng, Gradle wrapper/AGP/Kotlin dependencies được kiểm soát, và CI chạy từ commit đã duyệt.

### 11.1. Signing config thuộc một đường bảo mật riêng

Với Play App Signing, release job được bảo vệ có thể cấp **upload keystore** cho Gradle signing config qua environment secrets. Không đặt keystore/mật khẩu trong repository hay PR workflow. Bài hotfix phải phân biệt:

| Đường | Key | Mục đích |
| --- | --- | --- |
| Debug/JVM/unit/instrumentation QA | Debug/test key | Kiểm code, migration, device behavior |
| Release AAB upload Play | Upload key đã đăng ký `U1` | Cho Play xác nhận uploader |
| APK đưa đến user qua Play | App signing key/lineage do Play quản lý `S1` | Android xác minh cập nhật |

Không ép production upload key xuống mọi máy developer chỉ để thử migration. Keystore có thể bị thu hồi/reset theo quy trình riêng; việc `jarsigner` xác minh chữ ký AAB hợp lệ **không chứng minh** đó là upload certificate đã đăng ký.

### 11.2. Kết quả cần giữ

```text
Source commit: reviewed SHA
versionCode:   10421 (hoặc mã khác đã reserve)
versionName:   1.4.4
Output:        app/build/outputs/bundle/release/app-release.aab
SHA-256:       [digest của artifact]
Signer:        [upload certificate fingerprint được duyệt]
Track:         internal / closed / production
Build:         Android Gradle Plugin + Kotlin + JDK versions
```

Không đăng private key, password, access token hay account credentials trong metadata. SHA-256 của AAB giúp nhận dạng file, **không** tự chứng minh package/cert/commit là đúng.

## 12. Xác minh manifest và version thực tế trong AAB

Đừng tin chỉ đoạn `build.gradle.kts`: flavors, build types, build scripts hoặc CI properties có thể thay `versionCode` ở artifact cuối.

### 12.1. Dùng bundletool đọc manifest của app bundle

Ví dụ:

```bash
# Phải có bundletool phù hợp trong môi trường build.
bundletool dump manifest \
  --bundle=app/build/outputs/bundle/release/app-release.aab \
  --module=base \
  --xpath=/manifest/@android:versionCode

bundletool dump manifest \
  --bundle=app/build/outputs/bundle/release/app-release.aab \
  --module=base \
  --xpath=/manifest/@package
```

Các tùy chọn `--xpath`/`--module` phụ thuộc bundletool version; hãy kiểm syntax bằng `bundletool help dump manifest` ở toolchain thật. Mục đích là đọc **giá trị được đóng gói**, không lấy giá trị mặc định trong Gradle rồi tự suy artifact giống vậy.

### 12.2. Kiểm AAB được ký

```bash
# AAB có JAR-style signature.
jarsigner -verify \
  app/build/outputs/bundle/release/app-release.aab

sha256sum \
  app/build/outputs/bundle/release/app-release.aab
```

`jarsigner -verify` cần kết hợp kiểm **public certificate fingerprint** với fingerprint upload key đã đăng ký ở Play Console. `apksigner verify` dành cho **APK**, không dùng trực tiếp để xác minh AAB. Nếu artifact chưa signed, fail release job; không dùng debug key fallback để cho pipeline xanh.

### 12.3. Phân biệt signing test và Play-signed artifact

Khi dùng Play App Signing, AAB ký bằng U1 sẽ được Google xử lý và phân phối APK ký S1. Bạn **không thể coi APK tự build/ký bằng U1** là tương đương APK đã cài qua Play bằng S1 cho mục đích kiểm tra cập nhật thực tế.

## 13. Kiểm tra versionCode của bản đang cài trên thiết bị

Có thể đọc `versionCode` qua `PackageManager`. Với AndroidX Core, `PackageInfoCompat.getLongVersionCode(info)` xử lý cách truy cập phù hợp across API levels:

```kotlin
import android.content.Context
import android.os.Build
import androidx.core.content.pm.PackageInfoCompat

data class InstalledAppBuild(
    val appId: String,
    val versionCode: Long,
    val versionName: String?
)

fun getInstalledAppBuild(
    context: Context
): InstalledAppBuild {
    val packageName = context.packageName
    val packageInfo = if (
        Build.VERSION.SDK_INT >= 33
    ) {
        context.packageManager.getPackageInfo(
            packageName,
            android.content.pm.PackageManager
                .PackageInfoFlags.of(0)
        )
    } else {
        @Suppress("DEPRECATION")
        context.packageManager.getPackageInfo(
            packageName, 0
        )
    }

    return InstalledAppBuild(
        appId = packageName,
        versionCode =
            PackageInfoCompat.getLongVersionCode(packageInfo),
        versionName = packageInfo.versionName
    )
}
```

**Giới hạn:** Hàm dùng để app tự đọc metadata của nó, không đòi package visibility đặc biệt cho app hiện tại. Khi kiểm **một app khác**, giới hạn package visibility từ Android 11 có thể ảnh hưởng truy vấn; test harness nên dùng ADB/OS tooling theo quyền hợp lệ. Việc log versionCode cho crash triage không cần kèm note contents, token, email hay account ID.

### 13.1. Quan sát bằng ADB

```bash
# Lệnh minh họa trên máy có ADB và thiết bị thử nghiệm:
adb shell dumpsys package com.example.notes
```

Output lớn và thay đổi theo Android version; tìm versionCode, firstInstallTime, lastUpdateTime, signatures/install source khi phù hợp. Không tự coi `dumpsys` có một field giống nhau trên mọi API. Một bản update có thể được tải về nhưng **chưa cài**; chỉ khi device báo `10421` mới xác nhận trạng thái đã cập nhật.

## 14. Đường cập nhật: update ≠ uninstall + install

```mermaid
sequenceDiagram
    participant U as Thiết bị tester
    participant P as Google Play
    participant A as Android Package Manager
    participant D as App private data/Room
    participant W as WorkManager DB

    U->>P: Đang cài production versionCode 10420
    P-->>U: Update 10421 đủ eligibility
    U->>A: Install update package cùng appId/chữ ký
    A->>A: Kiểm versionCode/signing lineage
    A->>D: Giữ app data (không uninstall)
    A->>W: Giữ persistent WorkSpec
    A-->>U: App versionCode 10421
    U->>D: Room mở DB và chạy migration nếu cần
    U->>W: Khôi phục và thực thi work theo constraints
```

**Các mũi tên biểu diễn kỳ vọng**, không bảo đảm WorkManager chạy tức thì sau update. Android có thể trì hoãn background work, ngăn network theo constraints, hoặc xử lý process lifecycle khác nhau.

### 14.1. Uninstall phá điều cần test

```text
Cách sai:
  Cài 10420 -> uninstall -> cài 10421 -> mở app
Kết quả:
  App chạy được trên thiết bị sạch.
Không chứng minh:
  Room data còn, outbox còn, Worker cũ còn,
  DataStore/migrations/notifications vẫn đúng.
```

Đối với hotfix, phải **cài đè** lên bản cũ, giữ dữ liệu. Nếu app dùng Android Auto Backup/restore, đây là một bài toán riêng; backup restore **không tương đương** app upgrade tại chỗ.

### 14.2. `adb install -r` test được gì?

```bash
# Chỉ khi hai APK thật sự tương thích signing và appId.
adb install -r notes-v10420-test.apk
adb install -r notes-v10421-test.apk
```

`-r` yêu cầu cập nhật ứng dụng nếu đủ điều kiện; nếu certificate hoặc version không phù hợp sẽ fail. Cặp **test-signed APK** có cùng key giúp test migration/persistence ở local. Nó **chưa chứng minh** APK đã phân phối từ Play (ký S1) cập nhật được, nên cần kiểm nghiệm Play track song song.

### 14.3. Không dùng downgrade flag để “thành công cho bằng được”

ADB có các cách debug cho phép downgrade trong những điều kiện nhất định, nhưng đường đó **không đại diện Play update production** và có thể hỏng schema/data. Không đưa `adb install -d` vào quy trình xác minh update thông thường chỉ để ép versionCode thấp hơn cài đè.

## 15. Kiểm thử nâng cấp qua Google Play testing track

Để khẳng định đường phân phối thật:

1. Chuẩn bị tài khoản tester được cấp quyền vào app/track tương ứng.
2. Cài **bản production 10420** qua Google Play và xác minh thiết bị báo đúng `10420`.
3. Tạo dữ liệu đặc trưng trong Room/Datastore; enqueue mutation offline có kiểm soát.
4. Đảm bảo tester **được nhận** build `10421` hoặc mã mới phù hợp từ internal/closed track; track eligibility/priority có thể ảnh hưởng.
5. Upload AAB mới, hoàn thành review/process của Play và rollout trên testing track.
6. Chờ Play phân phối; mở Play listing để **Update** thay vì uninstall.
7. Kiểm Android versionCode thực tế sau update.
8. Mở app, xác minh Room data, account A/B isolation, pending outbox, WorkManager.
9. Thử bản sửa deep link và các regression cases.
10. Ghi thời điểm, track, nguồn cài, version trước/sau, device/OS và kết quả.

Không mô tả bước “chờ Play” bằng một thời lượng cố định vì xử lý release, cache, track và Play Store refresh thay đổi theo điều kiện. Quan trọng là **không kết luận update thất bại chỉ vì thiết bị chưa được phục vụ bản mới ngay**, cũng không kết luận thành công chỉ vì Console báo “Available”.

### 15.1. Vì sao internal app sharing không luôn đại diện track update?

**Internal app sharing** và **internal testing track** là hai chức năng khác nhau. Internal app sharing có thể dùng signing/cơ chế phân phối đặc biệt, không áp cùng rules/kiểm chứng như Play track thông thường. Nó hữu ích để smoke artifact nhanh, nhưng **không mặc nhiên thay thế** phép thử cập nhật từ production-signed install lên AAB qua testing track.

### 15.2. Tester đang ở track cao hơn

Một tester đã cài `10430` từ internal track **không thể cập nhật xuống `10421`** chỉ vì `10421` gắn nhãn “hotfix”. Cần kiểm code đang cài trước, eligibility của account và track hiện tại; hoặc chọn code hợp lệ cao hơn theo policy và test phù hợp. Đừng bật downgrade/cài sạch rồi báo đường Play update đã qua.

## 16. Play release tracks, device targeting và eligibility

Một account có thể tham gia nhiều tracks; bản nào có thể nhận phụ thuộc **track eligibility, version codes, device constraints và Play delivery rules**. Không chỉ nhìn production `10420` rồi suy mọi thiết bị được `10421`.

| Yếu tố | Ví dụ lỗi | Cần kiểm |
| --- | --- | --- |
| Track/opt-in | Tester chưa opt-in internal | Account và URL opt-in, track release state |
| versionCode | User đã có 10430 | Hotfix 10421 không là upgrade |
| Application ID | Build có suffix `.qa` | Không cập nhật package production |
| Signing | Local debug vs Play S1 | Signer mismatch |
| `minSdk` | Tăng từ 26 lên 29 | Android 8/9 không còn eligible |
| Required feature | Thêm camera required | Tablet không camera bị lọc |
| ABI | Chỉ đóng gói arm64 | Thiết bị x86_64/armeabi bị loại |
| Country/device catalog | Tài khoản khu vực bị loại | Play Console targeting/availability |
| Review/processing | AAB đang xử lý | Chưa được phân phối |
| Managed publishing | Đã approved nhưng chưa publish | Phải hoàn tất bước phát hành |
| App bundle splits | Thiếu native library trong split | Test thiết bị thật/bundletool |

### 16.1. Cảnh báo khi thay `targetSdk`

`targetSdk` không phải chỉ một số dùng để Play chấp nhận upload. Nâng target SDK có thể đổi runtime behavior: notifications, background services, permissions, implicit intents, storage hoặc foreground service requirements. Nếu hotfix không bắt buộc nâng, tránh trộn thay đổi platform behavior vào bản sửa khẩn cấp. Nếu chính sách Play yêu cầu target mới, lập migration/permission tests riêng.

### 16.2. Kiểm dynamic features/asset packs

Nếu deep link vào màn nằm trong feature giao theo nhu cầu, phải bảo đảm module được cài trước khi navigate và có fallback. `versionCode` đúng không có nghĩa user đã nhận mọi on-demand module. AAB/device targeting cần kiểm riêng.

## 17. Room schema version không tăng theo versionCode

Giả sử phiên bản app:

```text
App code 10420 -> Room database version 8
App code 10421 -> Room database version 8
```

Nếu chỉ sửa navigation/Compose, Room schema không đổi. **Không tăng Room version lên 9 chỉ vì `versionCode` tăng.**

Ngược lại:

```text
App code 10420 -> Room schema 8
App code 10421 -> thêm column isArchived -> schema 9
```

Trong trường hợp đổi schema, phải có migration thích hợp.

### 17.1. Room manual migration ví dụ

```kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_8_9 = object : Migration(8, 9) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE notes ADD COLUMN " +
                "isArchived INTEGER NOT NULL DEFAULT 0"
        )
    }
}
```

Trong `Room.databaseBuilder(...)`:

```kotlin
val db = Room.databaseBuilder(
    context,
    NotesDatabase::class.java,
    "notes-db"
)
    .addMigrations(MIGRATION_8_9)
    .build()
```

Tùy phiên bản Room/Kotlin/SQLite APIs, chữ ký `Migration` có thể dùng `SQLiteConnection` (Room mới) hoặc `SupportSQLiteDatabase` (API cũ). Chọn **hợp đồng tương thích với dependency thật**; đây là ví dụ giải thích nguyên lý. Migration chỉ thêm cột default, không xóa `accountId`, `noteId`, `body` hay bảng outbox.

### 17.2. Không dùng destructive migration cho data thật

```kotlin
// PHẢN VÍ DỤ khi DB chứa notes/outbox chưa ACK.
Room.databaseBuilder(
    context, NotesDatabase::class.java, "notes-db"
)
    .fallbackToDestructiveMigration()
    .build()
```

Một lỗi schema có thể khiến Room xóa và tạo lại DB, làm mất ghi chú offline, pending mutations, cached attachments metadata. Một số app có DB chỉ là **cache server có thể tái tải** và được phép reset theo policy; nhưng với Notes Offline có dữ liệu chưa sync, destructive fallback **không chấp nhận**.

## 18. Migration không chỉ từ “bản cũ ngay trước”

Đội đang phân phối 10420 có schema 8, nhưng một số thiết bị có thể cập nhật trực tiếp từ code `10300` với schema 6, vì người dùng đã bỏ qua các phiên bản trung gian. Nếu app cho phép nâng trực tiếp 10300 → 10421, cần migration path 6→7→8→9 (hoặc migration trực tiếp được kiểm chứng).

| Bản cài trên máy | Schema | Bản mới | Schema mới | Yêu cầu |
| --- | ---: | --- | ---: | --- |
| 10420 | 8 | 10421 | 9 | Migration 8→9 |
| 10410 | 7 | 10421 | 9 | 7→8→9 |
| 10300 | 6 | 10421 | 9 | 6→7→8→9 |
| 10421 fresh install | — | 10421 | 9 | Tạo DB mới hợp schema |
| 10430 internal | 10 | 10421 | 9 | **Không** coi là nâng cấp; nguy cơ downgrade DB |

### 18.1. Không đồng nhất schema 8 của mọi APK

Nếu hai nhánh cùng dùng `@Database(version=8)` nhưng schema thật khác, Room schema identity hash có thể báo lỗi. Đó là dấu hiệu process release/schema governance sai, không được “fix” bằng tăng app versionCode đơn thuần. Cần schema export, kiểm lịch sử schema/branch và migration path phù hợp.

### 18.2. Lưu schema exports phục vụ test

Room có thể export schema JSON khi `exportSchema=true` và Gradle Room plugin/annotation processor được cấu hình. **Đây là generated schema metadata** giúp MigrationTestHelper kiểm nâng cấp; không cần sao chép private note data vào repository để tạo fixture.


## 19. Test migration bằng Room thật, không mock DAO

Khi hành vi cần kiểm là migration, fake repository/DAO không chứng minh được schema SQL đúng. AndroidX Room cung cấp `MigrationTestHelper` (thường trong dependency `room-testing`) để tạo database cũ từ exported schema rồi mở bằng migration mới.

### 19.1. Ví dụ ý tưởng instrumentation test

```kotlin
// AndroidJUnit4 instrumentation, Room version tương thích.
// Đoạn minh họa khung test; tham số helper tùy
// AndroidX Room dependency/version hiện có.
@get:Rule
val helper = MigrationTestHelper(
    InstrumentationRegistry.getInstrumentation(),
    NotesDatabase::class.java
)

@Test
fun migration8to9PreservesAccountAndNoteData() {
    val name = "notes-migration-test"

    helper.createDatabase(name, 8).apply {
        execSQL(
            "INSERT INTO notes (" +
                "accountId, noteId, title" +
            ") VALUES ('A','N01','Bản offline')"
        )
        close()
    }

    helper.runMigrationsAndValidate(
        name,
        9,
        true,
        MIGRATION_8_9
    )

    // Mở Room database ở version 9 và assert:
    // A:N01 vẫn tồn tại, isArchived=0;
    // B:N01 độc lập; outbox còn đủ a-101.
}
```

**Không copy nguyên fixture SQL nếu schema 8 thật yêu cầu thêm NOT NULL columns.** Test phải tạo đầy đủ dữ liệu hợp schema cũ và import các API đúng phiên bản (Room cũ có constructor/`createDatabase` overload khác Room mới). Thực tế nên viết các `assertEquals` bằng DAO/SQLite query để kiểm cả row content, tombstones và outbox. Sơ đồ ở đây cho thấy **kiểm tra trên database thật**, không phải API giả lập.

### 19.2. Những assertion không được bỏ

- `A:N01` và `B:N01` vẫn tồn tại, không nhập chung khóa.
- `A:N01` còn body/draft local và `a-101` trong outbox.
- `isArchived` có default đúng `0` cho records cũ.
- Các foreign keys, indices, constraints và unique keys đúng.
- Sau migration có thể insert, update và query rows mới bình thường.
- WorkManager database là vùng lưu riêng; nếu đổi Worker names cần upgrade test riêng.
- Migration 6→9 và 7→9 cũng được kiểm nếu còn người dùng ở schema đó.

### 19.3. Test file-backed update cũng cần

Room in-memory test chỉ chứng minh schema migration trên DB của test. Đường **cài đè binary** còn phụ thuộc app data path, Android storage và lifecycle; cần một E2E fixture file-backed từ version thật (được tạo bằng v10420 test app) và cài v10421 đè lên.

## 20. Outbox offline: dữ liệu phải sống qua binary update

Kịch bản:

```text
T0 v10420, account A:
   local note A:N01, revision 7
   outbox mutation a-101 UPDATE PENDING
   network unavailable

T1 người dùng chuyển sang account B
   B:N01 là ghi chú riêng của B

T2 Play cập nhật binary lên v10421
   không uninstall, Room DB vẫn có cả hai owner

T3 WorkManager/SyncController tái khởi động
   active account B
   outbox vẫn có A:a-101

T4 mạng trở lại
   chính sách sync S1 active-only
   KHÔNG được gửi A:a-101 bằng token B
```

Một bản cập nhật đúng có thể chưa gửi `a-101` ngay nếu người dùng đang B và chính sách **active-account-only**. **Đây không phải mất mutation**. Tiêu chí là row/outbox còn bền và sẽ được gửi khi account A active hợp lệ (hoặc theo chính sách sync đa account có credentials phù hợp).

### 20.1. Không suy WorkManager SUCCESS là ACK mutation

```text
WorkManager Worker result: Success
  !=
Server ACK committed to A:a-101
```

Một Worker có thể kết thúc do không có công việc được phép gửi ở active account hiện tại. Nguồn truth về mutation là Room outbox + protocol server ACK/idempotency. Khi test update, assert `a-101` không tự biến mất chỉ vì Worker được khởi động.

### 20.2. HTTP in-flight qua app update

Nếu `a-101` đang gửi khi process bị dừng để cập nhật app:

- Request có thể đã tới server và được commit.
- Client chưa chắc đã nhận ACK.
- Process restart/cancel không rollback server.
- Outbox cần trạng thái `UNCERTAIN`/lease expiry/reconciliation theo thiết kế.
- Retry phải dùng **cùng idempotency key/mutationId**, không tạo yêu cầu mới làm double effect.

Không thêm mã “trên startup v10421: clear all pending work” để dọn state cũ.

## 21. WorkManager và tên Worker đã persist qua update

WorkManager có thể lưu `worker_class_name`/input data trong database riêng. Nếu v10420 đã enqueue `UploadPendingNotesWorker` nhưng v10421 đổi package thành `UploadNotesWorker`, tên Worker cũ trong WorkSpec vẫn có thể được dùng khi task được chạy lại.

### 21.1. Vấn đề không giải được bằng versionCode

```text
App 10420:
  WorkSpec worker_class_name =
    com.example.notes.sync.UploadPendingNotesWorker

App 10421:
  chỉ còn com.example.notes.sync.UploadNotesWorker

=> WorkManager không tạo được lớp cũ,
   dù code mới có worker tương đương.
```

Giải pháp có thể giữ compatibility alias/WorkerFactory mapping hoặc thiết kế **migration/cancel-and-reschedule** dựa nguồn outbox bền, theo version WorkManager và policy cụ thể. Không xóa WorkSpec rồi bỏ luôn mutation; không giữ một Worker cũ bất cứ giá nào nếu nó không còn thực hiện an toàn với schema/token mới.

### 21.2. Nếu sử dụng Hilt Worker

`@HiltWorker`/assisted injection cần factory và dependencies đúng sau update. Khả năng instantiate Worker trong clean install không chứng minh được **WorkSpec cũ** chạy đúng tên/payload. Thử bằng fixture pending work của v10420 trên thiết bị không xóa app data.

### 21.3. Kiểm unique work không tạo storm

Nếu v10421 khởi động `enqueueUniqueWork("sync-A", KEEP, ...)` trước khi worker cũ được giải quyết, có thể có sự khác biệt do WorkManager WorkSpec cũ còn active. Một bản hotfix phải hiểu `ExistingWorkPolicy` đang dùng; đừng assume `KEEP` luôn đánh thức queue vừa thêm khi Worker hoàn tất gần thời điểm enqueue. Nên có reconciliation/wake-up policy rõ, test race thực tế.

## 22. DataStore, preferences và session qua update

Room không phải toàn bộ app data. Một bản nâng cấp cần quan sát:

| Nguồn | Dữ liệu ví dụ | Test |
| --- | --- | --- |
| Preferences DataStore | Theme, sort order, onboarding flag | Vẫn đọc đúng sau update |
| Proto DataStore | User settings message schema | Serializer/default/migration |
| Android Keystore | Key dùng mã hóa token hoặc DB | Decrypt policy và key alias còn hợp lệ |
| Encrypted local storage | Account-scoped token/ciphertext | Không mất khóa do alias/build khác |
| Files | Attachment URI, local imports | File còn và quyền đọc còn |
| Navigation saved state | Draft route/scroll nếu được lưu | Không buộc giữ mọi UI ephemeral state |
| WorkManager DB | Existing WorkSpecs | Không mất task chờ |
| Room | Notes/outbox/remote keys | Không trộn A/B, migration thành công |

### 22.1. Token/biometric không mặc nhiên là tài nguyên “cứ phải sống”

Nếu sản phẩm buộc người dùng đăng nhập lại sau security update, đó là **chính sách hợp lệ có thể kiểm soát**, nhưng không được âm thầm coi mất token là bình thường trong mọi hotfix. Ghi rõ expected session behavior và test đường login/recovery. Đặc biệt, không lấy token B để xử lý outbox A chỉ vì B là active sau cập nhật.

### 22.2. URI/attachment permissions

Nếu note dùng `content://` từ Storage Access Framework hoặc Photo Picker, quyền truy cập có giới hạn khác nhau theo API và cách cấp quyền. Update thông thường giữ app data, nhưng không chứng minh mọi URI grant vẫn hợp lệ qua mọi lifecycle/provider change. Test file open thực trên v10421 và có fallback khi quyền bị thu hồi.

## 23. Deep links, notifications và pending intents sau update

Lỗi gốc bài học là deep link vào sai note sau khi app chuyển tài khoản. Một hotfix cần test:

1. Fresh notification tạo bởi v10421.
2. **Notification/PendingIntent tạo bởi v10420** còn tồn tại khi binary đã cập nhật.
3. Link mở app từ Chrome/gmail/other app với `https://...`.
4. Nếu URL chứa noteId N01, phải xác định owner account từ nguồn đáng tin; không lấy active account B muộn rồi mở A:N01.
5. Khi user chưa đăng nhập, pending navigation phải chờ auth và quyền.
6. Nếu note bị xóa/tombstone, màn xử lý NotFound đúng.
7. Khi process cold start sau update, intent flags/back-stack đúng.
8. Khi app ở foreground B, notification từ A không flash nội dung A dưới B.
9. URI encoding, host/path, app links verification và manifest merge không đổi ngoài ý muốn.
10. Không gửi PII/token qua analytics deep-link fields.

### 23.1. Ví dụ guard owner trong route resolution

```kotlin
data class NoteIdentity(
    val accountId: String,
    val noteId: String
)

sealed interface OpenNoteResult {
    data class Allowed(
        val identity: NoteIdentity
    ) : OpenNoteResult
    data object SignInRequired : OpenNoteResult
    data object AccessDenied : OpenNoteResult
    data object NotFound : OpenNoteResult
}

suspend fun resolveDeepLinkNote(
    requested: NoteIdentity,
    session: SessionSnapshot,
    access: NoteAccessRepository
): OpenNoteResult {
    if (session.activeAccountId == null) {
        return OpenNoteResult.SignInRequired
    }

    if (session.activeAccountId != requested.accountId) {
        return OpenNoteResult.AccessDenied
    }

    if (!access.mayOpen(requested)) {
        return OpenNoteResult.NotFound
    }
    return OpenNoteResult.Allowed(requested)
}
```

`SessionSnapshot` và `NoteAccessRepository` là **hợp đồng minh họa** cần định nghĩa trong kiến trúc thật. Production phải kiểm authorization từ backend/verified local policy khi cần; việc URL chứa accountId **không tự cấp quyền**. Không log link chứa account/note ID nếu policy bảo mật không cho phép.

## 24. Backend phải hỗ trợ nhiều app versions cùng lúc

Không phải tất cả user cập nhật ngay trong một giờ. Trong giai đoạn hotfix:

```text
User 1: app 10420 (old)
User 2: app 10421 (hotfix)
User 3: app 10300 (older supported)
Server: API đang xử lý request từ cả ba
```

Nếu backend lập tức đổi field JSON, endpoint, mutation semantics hoặc auth requirements chỉ phù hợp v10421, user v10420 vẫn có thể không sync được. Vì vậy:

- Dùng backward-compatible server changes khi có thể.
- Không ép client mới gửi payload làm server cũ hiểu sai khi rollout phân tán.
- Có capability negotiation/API versioning nếu breaking change thật.
- Sửa lỗi server với feature flag/kill switch được audit nếu có, không giả binary hotfix có hiệu lực ngay lập tức.
- Có error handling rõ với `401`, `409`, `429`, `5xx`.
- Giữ idempotency contract qua các version; cùng mutationId không sinh side effect kép.
- Nếu phải chặn client cũ vì security issue, có **minimum supported version policy** và UX/telemetry rõ, tránh mất dữ liệu offline.

### 24.1. Không xóa bảng outbox do server trả conflict

`409 Conflict` hoặc revision mismatch không mặc nhiên là “mutation hỏng, bỏ đi”. Cần conflict resolution/reconciliation theo chính sách notes. Một hotfix navigation không nên thay đổi protocol sync chỉ vì muốn “làm sạch” record PENDING.

## 25. Release notes và thông tin hỗ trợ

Một bản hotfix nên có release note rõ, không lộ cấu trúc nội bộ hay dữ liệu riêng:

```text
Phiên bản 1.4.4
- Sửa lỗi mở ghi chú từ thông báo trong một số trường hợp.
- Cải thiện độ ổn định khi quay lại ứng dụng.
- Giữ nguyên dữ liệu ghi chú đã lưu trên thiết bị khi cập nhật.
```

Câu cuối chỉ nên công bố nếu **đã kiểm chứng** chính sách/migration. Không hứa “không thể mất dữ liệu trong mọi điều kiện” khi app có storage/media provider/server failures ngoài kiểm soát.

### 25.1. Chuỗi provenance của bản sửa

Một release record nên gắn: source SHA, tag, versionCode/versionName, Room schema, AAB SHA-256, certificate fingerprints, CI run ID, Play release ID/track, reviewer, known issues, monitoring dashboard và rollback/forward-fix runbook.

## 26. Staged rollout không bảo đảm tất cả máy đã cập nhật

Trong Play Console, production rollout có thể phân phối đến một tỷ lệ người dùng đủ điều kiện. Hệ thống còn phụ thuộc Play delivery, thiết bị online, lịch tự động cập nhật, user settings và các điều kiện khác. Do đó:

- Console hiển thị rollout 10% **không** có nghĩa đúng 10% toàn bộ install base đã chạy code mới.
- Người dùng có thể chưa cập nhật vì Play chưa phục vụ hoặc vì họ tắt auto-update.
- Một số người dùng trong testing track có version cao hơn, không nằm trong mẫu production tương tự.
- Phần trăm rollout chỉ là **policy phân phối**, không là telemetry phiên bản đã cài.
- Cần phân nhóm Crashlytics/Android vitals hoặc hệ quan sát được phép theo **versionCode đang chạy**.

### 26.1. Halt rollout là giảm tiếp xúc, không tự hạ version

Khi tạm dừng staged rollout, những người đã cài hotfix vẫn tiếp tục dùng nó. Play không tự chuyển app đang cài từ `10421` về `10420`. Nếu cần khắc phục cho thiết bị đó, thường phải phát hành **một bản sửa mới có versionCode cao hơn** (ví dụ `10422`) và đường cập nhật hợp lệ, hoặc dùng server-side mitigation an toàn.

### 26.2. Không mô tả “rollback” mà thiếu nghĩa

Ba thao tác khác nhau:

| Tên sử dụng | Tác động | Chú ý |
| --- | --- | --- |
| **Halt/pause rollout** | Hạn chế phân phối thêm bản lỗi | Không gỡ trên máy đã cài |
| **Server-side mitigation** | Tắt/reroute một tính năng khi an toàn | Không sửa tất cả binary bugs |
| **Forward-fix release** | Bản mới `versionCode` lớn hơn khắc phục lỗi | Phải test migration/upgrade từ bản lỗi |

“Upload lại AAB cũ 10420” không phải rollback chuẩn để cập nhật người đã cài 10421. Nếu cần phục hồi hành vi code cũ, có thể **build lại mã cũ đã chỉnh tương thích**, cấp code mới `10422`, kiểm DB schema downgrade/forward migration và ký/phân phối như một release mới.

## 27. Xử lý một hotfix có migration xấu

Giả sử `10421` thêm `isArchived` (schema 9), nhưng có crash trên một số thiết bị. Bạn muốn dựng mã chức năng từ `10420` nhưng nó dùng Room schema 8. Nếu đóng gói mã cũ thành `10422` mà không sửa Room:

```text
Device đã cài 10421:
  Room database schema = 9

Binary "rollback code" 10422:
  Room @Database(version = 8)

=> Không phải nâng cấp DB thông thường;
   Room có thể báo downgrade/mismatch và không mở được.
```

Giải pháp: bản **10422 forward-fix** phải đọc schema 9 (giữ version 9 hoặc có kế hoạch tương thích hợp lệ) và sửa lỗi ở layer ứng dụng. **Đừng dùng destructive downgrade** chỉ để app mở lại, vì có thể mất dữ liệu offline.

### 27.1. Rule “forward-only” thực dụng

Khi có persistent local state, rollback binary về code cũ mà không xét schema/WorkManager/format DataStore không an toàn. Mọi bản sửa kế tiếp phải biết **state bền mới nhất đã từng ghi trên thiết bị**, kể cả khi logic feature được đưa về hành vi trước.

## 28. Theo dõi sức khỏe theo versionCode

Giám sát đúng phải trả lời: “với những người **thật sự đang chạy** hotfix, lỗi được sửa chưa, và có lỗi mới không?”

| Metric | Mục tiêu | Cách phân tách |
| --- | --- | --- |
| Crash-free users/sessions | Phát hiện crash regression | versionCode, OS/API, device |
| ANR rate | Không làm Main thread chặn | versionCode, device class |
| Note open success | Deep link fix hoạt động | route category, versionCode |
| WorkManager sync outcome | Outbox được xử lý đúng | versionCode, account-scoped aggregate không PII |
| Pending mutations age | Phát hiện backlog tăng | v10420 vs v10421, network class |
| Auth/sign-in success | Session flow không vỡ | versionCode, OS |
| Room migration failures | Không mất dữ liệu | fromSchema→toSchema, versionCode |
| Startup/frame timing | Không tạo jank | versionCode, device/refresh rate |
| Installer/update failure | Phân biệt ký/tracks/device | appId/signer/source/troubleshooting |
| Retention/support complaints | User experience thực | version, ngày, kênh |

### 28.1. Lấy mẫu và mẫu số

Đừng so thô:

```text
v10420: 10 crashes / 100.000 sessions
v10421: 2 crashes / 100 sessions
```

Hai tỷ lệ là `0.01%` và `2%` nếu cùng định nghĩa crash/session, nhưng sample nhỏ của hotfix có độ bất định lớn và người dùng được chọn rollout có thể khác nhau. Không chỉ nhìn “10 lớn hơn 2” để kết luận hotfix tốt hơn. Phải quan sát **rates, denominators, confidence/uncertainty và cohorts**, cùng thời gian kể từ install/activation.

### 28.2. Đừng ghi account identifiers vào telemetry

Những sự kiện đủ để phân tích có thể là:

```json
{
  "appVersionCode": 10421,
  "event": "note_deep_link_result",
  "result": "access_denied",
  "hasPendingOutbox": true,
  "deviceApi": 35
}
```

Không gửi nội dung note, access tokens, full deep-link URL hoặc stable account IDs vào analytics mặc định. Chỉ thu thập dữ liệu phù hợp consent/privacy policy và quyền truy cập dashboard.

## 29. Guardrails và điều kiện dừng rollout

Ví dụ **ngưỡng minh họa**, đội sản phẩm phải duyệt theo baseline riêng:

| Tín hiệu | Guardrail minh họa | Hành động |
| --- | --- | --- |
| Crash rate hotfix tăng đáng kể so control | Vượt ngưỡng đã thống nhất trong window có sample đủ | Halt và triage |
| Room migration crash | Chỉ một sự kiện hợp lệ có nguy cơ mất dữ liệu | Ưu tiên dừng, không chờ thống kê lớn |
| A/B cross-account content | Bất kỳ báo cáo xác nhận được | Security incident, halt/mitigate |
| Pending outbox age tăng bất thường | Vượt baseline theo network/active account | Kiểm worker/retry |
| Deep link open failure | Không giảm so baseline | Kiểm fix/case coverage |
| Device-specific ANR | Spike ở API/device cụ thể | Phân cohort/halt nếu nghiêm trọng |

**Chú ý:** Không dùng một ngưỡng crash “0.1%” cho mọi app, vì mức độ rủi ro/data loss và đặc tính cơ sở người dùng khác nhau. Tập trung vào **bất biến dữ liệu và sức khỏe phát hành**.

### 29.1. Ai có quyền ra quyết định?

Release owner, on-call engineer và người phụ trách data/security cần có quyền dừng rollout, xem dashboard, liên hệ support và xác nhận forward-fix. Không để một script không có giám sát tự promote đến 100% chỉ vì pipeline xanh trong 5 phút.

## 30. Điều tra “Play báo available nhưng thiết bị không thấy Update”

Xác minh theo thứ tự:

1. Thiết bị đang cài **đúng package** nào?
2. Đọc installed `versionCode`, không dựa vào versionName màn cài đặt.
3. App có được cài từ Play hay từ debug/APK ngoài?
4. Account Play có opt-in track đúng và trong khu vực/thiết bị được phép không?
5. Target release đã được publish/processed (không chỉ draft/managed publishing)?
6. Có versionCode cao hơn đang cài trong track khác không?
7. minSdk/ABI/required features có loại thiết bị không?
8. Signing lineage có tương thích với app cài trước không?
9. Play Store cache/timing/update settings có thể trì hoãn; kiểm lại sau khi điều kiện khác đúng.
10. Có app bundle split/feature packaging issue chỉ xảy ra trên device đó không?

Không “giải quyết” bằng uninstall nếu mục tiêu là **kiểm đường cập nhật**. Cài sạch có thể làm error biến mất nhưng cũng xóa chứng cứ migration/outbox.


## 31. Unit test cho chính sách chọn versionCode

Đây là phần nên có test tự động ngay cả khi Play Console là nguồn dữ liệu phiên bản cuối cùng.

### 31.1. Fixture không có code cao hơn production

```kotlin
import org.junit.Assert.assertThrows
import org.junit.Test

class VersionReservationTest {

    @Test
    fun newHotfixCodeIsAccepted() {
        validateUpdateCode(
            VersionReservation(
                currentInstalledCode = 10420,
                codesAlreadyUsedOrReserved =
                    setOf(10419, 10420),
                candidateCode = 10421
            )
        )
    }

    @Test
    fun reusedVersionCodeIsRejected() {
        assertThrows(IllegalArgumentException::class.java) {
            validateUpdateCode(
                VersionReservation(
                    currentInstalledCode = 10420,
                    codesAlreadyUsedOrReserved =
                        setOf(10420, 10430),
                    candidateCode = 10430
                )
            )
        }
    }

    @Test
    fun downgradeVersionCodeIsRejected() {
        assertThrows(IllegalArgumentException::class.java) {
            validateUpdateCode(
                VersionReservation(
                    currentInstalledCode = 10430,
                    codesAlreadyUsedOrReserved =
                        setOf(10420, 10430),
                    candidateCode = 10421
                )
            )
        }
    }

    @Test
    fun codeBeyondPlayLimitIsRejected() {
        assertThrows(IllegalArgumentException::class.java) {
            validateUpdateCode(
                VersionReservation(
                    currentInstalledCode = 10420,
                    codesAlreadyUsedOrReserved =
                        setOf(10420),
                    candidateCode = 2_100_000_001
                )
            )
        }
    }
}
```

Đây là JVM unit tests dùng `org.junit.Assert.assertThrows` có từ phiên bản JUnit phù hợp. Nếu project có JUnit cũ, dùng `assertFailsWith` của Kotlin test hoặc `try/catch` có kiểm chứng. Test này **không thay việc reserve code trên Play**, vì nguồn `codesAlreadyUsedOrReserved` vẫn phải được lấy và khóa đồng thời theo policy thật.

### 31.2. Hai release jobs cùng chạy: một race ngoài hàm kiểm

```text
Job X đọc used={10420,10430}, chọn 10431
Job Y đọc used={10420,10430}, chọn 10431
X reserve/upload 10431
Y reserve/upload 10431 -> conflict

Hàm validate riêng từng job: cả hai PASS.
```

Giải pháp cần **atomic reservation/lock/serial release queue** ở CI hoặc release database, không chỉ một `Set<Long>` trong mỗi process. GitHub Actions `concurrency` giúp tuần tự job theo group được chọn, nhưng nếu release code còn được cấp bằng công cụ/đội khác, cần một cơ chế chung hơn.

## 32. Test Room và WorkManager theo trạng thái trước/sau

Một test có ý nghĩa phải khởi tạo **v10420** có DB thực, sau đó kiểm **v10421** sau cài đè.

### 32.1. Kịch bản tích hợp

```text
Setup v10420:
  Room A:N01 title="Bản thảo của A"
  Room B:N01 title="Riêng của B"
  Room A:N03 attachmentUri="content://..."
  Outbox a-101 UPDATE A:N01 PENDING
  Outbox a-102 UPLOAD A:N03 PENDING
  DataStore theme=dark, sort=recent
  WorkSpec upload worker waiting for NETWORK
  Active account=B
  Network OFF

Action:
  Cài v10421 đè lên v10420
  Giữ app data, không clear cache/Room/WorkDatabase

Assert ngay sau mở:
  Installed versionCode==10421
  A:N01 và B:N01 không trộn
  A body/metadata không mất
  a-101/a-102 còn, trạng thái hợp lệ
  theme=dark, sort=recent
  WorkSpec/worker compatibility theo policy
  Không gửi a-101 bằng token B
  App không crash khi migration
```

### 32.2. Test đường reconnect

```text
T0 network OFF, active B, A:a-101 still pending
T1 user switches to account A, valid token A
T2 network ON, WorkManager conditions met
T3 send same mutationId a-101
T4 server may commit, response delayed
T5 app may retry/reconcile without duplicate side effect
T6 Room ACK transaction clears only A:a-101
T7 B:N01 remains unchanged
```

**Expected:** Server ACK đúng owner + mutation ID + sequence mới cho phép hoàn tất. Nếu response timeout, không xóa outbox chỉ vì request đã được thử. Việc update ứng dụng giữa các bước không làm mất idempotency key.

### 32.3. MockWebServer vs backend staging

- MockWebServer/fake transport cho phép test deterministic 200/401/409/429/5xx, timeout, duplicated ACK.
- Backend staging cần kiểm real auth, version compatibility, account isolation, change feed/remote cursor.
- Một integration test fake network xanh không chứng minh production backend đang hỗ trợ v10420 và v10421 đồng thời.
- Không dùng tài khoản/ghi chú thật chứa PII để test hotfix nếu có thể dùng fixture tổng hợp.

## 33. Compose UI test cho deep link sau update

Nếu lỗi ban đầu là bấm thông báo A:N01 khi active account B rồi vô tình thấy B:N01, chỉ test một composable độc lập với noteId sẽ không bắt được toàn bộ.

### 33.1. Ma trận UI

| Foreground | Link | Kỳ vọng |
| --- | --- | --- |
| A đã đăng nhập | A:N01 | Mở đúng A:N01 |
| B đã đăng nhập | A:N01 | Không hiển thị B:N01 như thể là A; yêu cầu đổi account/quyền |
| Chưa đăng nhập | A:N01 | Sign-in rồi resolve quyền lại |
| A có N01 tombstone | A:N01 | NotFound/deleted state |
| B có N01, A không có | A:N01 | Không fallback sang B:N01 |
| Process death từ v10420 | Pending link A:N01 | Khôi phục theo policy, không leak |

### 33.2. Sử dụng fake coordinator để test guard

```kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DeepLinkAfterUpdateTest {

    @Test
    fun linkFromAccountADoesNotOpenSameIdInB() =
        runTest {
            val session = SessionSnapshot(
                activeAccountId = "B"
            )
            val result = resolveDeepLinkNote(
                requested = NoteIdentity("A", "N01"),
                session = session,
                access = FakeNoteAccessRepository()
            )

            assertEquals(
                OpenNoteResult.AccessDenied,
                result
            )
        }

    @Test
    fun validOwnerCanOpenExactNote() = runTest {
        val session = SessionSnapshot(
            activeAccountId = "A"
        )
        val result = resolveDeepLinkNote(
            requested = NoteIdentity("A", "N01"),
            session = session,
            access = FakeNoteAccessRepository(
                permitted = setOf(NoteIdentity("A", "N01"))
            )
        )
        assertTrue(result is OpenNoteResult.Allowed)
    }
}
```

`SessionSnapshot`/`FakeNoteAccessRepository` là các **test contracts minh họa**, không phải classes Android SDK. Production phải có source-of-truth account/session và check quyền trên data layer; một fake ACL unit test không thay Compose instrumentation test khi process nhận PendingIntent cũ sau update.

### 33.3. Đừng viết test khiến bản lỗi thành “đúng”

Nếu testcase chỉ assert `noteId="N01"`, nó sẽ xanh cả khi mở B:N01 thay vì A:N01. Assert **accountId + noteId + data owner**, và xác minh không có flash UI của account sai.

## 34. CI checks để release job fail closed

Ví dụ các bước có thể tự động hóa:

```text
Static checks:
  - Reviewed source SHA/commit
  - Version code from reserved release manifest
  - No duplicate code across known app tracks/reservations
  - appId exactly com.example.notes
  - Room exported schema expected
  - No unauthorized permission/target SDK changes

Build:
  - :app:lintRelease
  - :app:testReleaseUnitTest (nếu variant có task)
  - QA minified Android instrumented tests
  - :app:bundleRelease on protected signing runner

Post-build:
  - AAB exists and non-empty
  - bundletool dump manifest: package + versionCode
  - Verify upload signature/certificate
  - Artifact SHA-256 digest, source SHA, CI run ID
  - No keystore/password/service token in artifacts
  - Play upload acceptance to intended test track

Manual/approval:
  - Upgrade-on-device matrix
  - Production staged rollout approval
  - Monitor guardrails
```

### 34.1. Fail khi code không khớp reservation

Một shell example nhận code mong đợi từ CI config không nhạy cảm:

```bash
set -euo pipefail

: "${EXPECTED_VERSION_CODE:?Missing expected code}"
: "${ACTUAL_VERSION_CODE:?Missing artifact code}"

if [[ "$ACTUAL_VERSION_CODE" != "$EXPECTED_VERSION_CODE" ]]; then
  echo "::error::Artifact versionCode mismatch"
  exit 1
fi
```

`EXPECTED_VERSION_CODE` lấy từ release reservation và `ACTUAL_VERSION_CODE` phải **được parse từ artifact**, không tự đọc cùng giá trị từ Gradle property rồi so với chính nó. Không thêm `set -x` trong release job có upload secrets. Đây là logic minh họa, không tự gọi bundletool trong shell snippet.

### 34.2. Quy trình bảo vệ nguồn

Job PR chỉ chạy lint/test/debug hoặc QA minified **ký test key**. Release signing job mới nhận upload keystore trong protected environment, không execute PR source hoặc untrusted artifacts. Sau khi ký, upload Play dùng identity quyền tối thiểu theo app/track và required approval riêng nếu tổ chức yêu cầu.

## 35. Play Pre-launch Report và kiểm thử thiết bị

Google Play Console có công cụ **Pre-launch report** cho một số test tracks/app configurations để tự động hóa smoke trên thiết bị. Nó giúp phát hiện crash, accessibility/performance issues, nhưng:

- Không bảo đảm kích hoạt đúng account A/B và pending outbox fixture của bạn.
- Không tạo WorkSpec v10420 đang chờ để test upgrade v10421.
- Không bảo đảm bắt đúng deep link hiếm nếu test không đi qua.
- Không thay kiểm ký/cập nhật trên thiết bị đang cài production app.
- Không thay manual/device matrix cho features native, Room migrations và file permissions.

Kết hợp pre-launch checks với **targeted integration tests** và một danh sách devices có đủ OS/API/ABI/storage/font-size/performance tiers.

## 36. Ma trận thiết bị và đường đi cần test

| Nhóm | Ví dụ | Yêu cầu |
| --- | --- | --- |
| Oldest supported API | Android 8 nếu minSdk 26 | Cài đè, Room migration, permissions |
| Current Android | API level target/testing mới | Notifications/deep links/background constraints |
| Low-end RAM/storage | Thiết bị gần đầy bộ nhớ | DB migration/GC/startup không lỗi |
| Tablet/foldable | Window size thay đổi | Compose adaptive navigation vẫn đúng |
| x86_64 emulator | Tự động hóa CI | JNI/ABI split tương thích |
| arm64 real device | Đường người dùng phổ biến | Native libs/perf/UI/Play delivery |
| Account A→B | Same noteId ở hai account | Không lộ nội dung |
| Offline/online | Pending outbox/worker | Mutation idempotency, retry |
| Older skipped versions | 10300→10421 | Migration path nhiều bước |
| Testing track users | 10430→10421 | **Không** giả đây là upgrade |
| Play-installed production | 10420→10421 | Chữ ký, delivery, data persistence |
| Debug-installed local | Debug→Play | Không coi thất bại cert là lỗi hotfix production |

### 36.1. Ma trận không có nghĩa phải mua mọi thiết bị

Có thể kết hợp emulator, device farm, máy nội bộ và beta testers theo rủi ro. Nhưng không được bỏ qua **ít nhất một đường Play-installed production→hotfix** nếu mục tiêu là xác minh khả năng cập nhật trong Play.

## 37. Runbook khi hotfix mới gây lỗi

Nếu sau rollout 10421 xuất hiện crash/mất sync:

1. **Xác định có phải regression của 10421:** phân tách versionCode, device, cohorts, backend change và ngày update.
2. **Halt/pause staged rollout** theo quyền Play khi rủi ro vượt ngưỡng; không nói với user “đã rollback về 10420” khi máy họ vẫn ở 10421.
3. **Giảm thiểu server-side** nếu có kill switch tương thích, không phá dữ liệu hay bảo mật.
4. **Giữ bằng chứng:** source SHA, mapping.txt, AAB hash, Room schema, logs đã lọc PII, replication steps.
5. **Không xóa Room/outbox** trên user devices để làm crash biến mất; đánh giá recovery path.
6. **Sửa forward** bằng code 10422 hoặc mã mới cao hơn mọi code cần được cập nhật.
7. **Test nâng cấp 10420→10422 và 10421→10422**, nhất là nếu 10421 đã nâng Room schema 9 hoặc đổi WorkSpec.
8. Kiểm certificate/appId/Play eligibility giống release thông thường.
9. Ra production staged rollout nhỏ, đo những guardrails vừa bị phá.
10. Ghi postmortem và cập nhật CI/test matrix để ngăn tái diễn.

### 37.1. Sửa một tính năng không làm hỏng đường cứu dữ liệu

Một phiên bản 10422 “tắt đồng bộ hoàn toàn” có thể giảm crash nhưng làm outbox tăng mãi. Nếu cần tạm disable upload để bảo vệ dữ liệu, UX cần nói rõ và có reconciliation/recovery plan. Không xóa mutation chưa ACK để làm số pending về 0 và báo hệ thống khỏe.

## 38. Phân loại lỗi upgrade theo tầng

| Triệu chứng | Tầng nghi ngờ | Bước đầu |
| --- | --- | --- |
| Play không hiện Update | Tracks/version/eligibility | Installed code, track opt-in, publish state |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Package signer mismatch | Nguồn cài/cert và appId |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | Version code đi lùi | So installed vs candidate |
| App có hai icons | applicationId khác | Kiểm package/flavor suffix |
| Room mở DB báo migration missing | SQLite/Room schema | Old schema, migration graph |
| Room data trống sau update | Uninstall/destructive migration/storage | Kiểm backup/DB file path |
| Worker cũ không khởi tạo | WorkSpec persisted class name/DI | Factory, rename/compat policy |
| Outbox A bị gửi bằng token B | Session/account isolation | Auth scoped theo owner, sync policy |
| Note N01 sai account | Deep link identity guard | Compare accountId + noteId |
| DataStore reset | Preference path/schema/serializer | Migration/compatibility tests |
| Link từ notification cũ fail | PendingIntent/manifest/back-stack | Update test với notification cũ |
| Crash ở một ABI | Native lib/split | AAB bundletool/device targeting |
| Crash sau R8 minify | Reflection/consumer rules | mapping/retrace, QA minified |
| ANR tăng chỉ trên low-end | Performance/DB/WorkManager | System Trace, frame/StrictMode |
| Release approved nhưng không available | Managed publishing/processing | Console state, review |
| Console rollout 10% nhưng metrics ít | Cohort/activation/timing | Installed version telemetry, denominator |

**Chẩn đoán luôn bắt đầu từ dữ kiện thiết bị và artifact đã cài**, không dùng tên branch hoặc release note làm bằng chứng chắc chắn.


## 39. Ma trận nghiệm thu bản sửa và đường cập nhật

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| UP01 | Bug production được xác nhận ở 10420 | Có reproduction/device/version/source |
| UP02 | Hotfix source code | Chỉ chứa fix và tests được review |
| UP03 | `versionCode` 10420→10421 | Candidate cao hơn installed production |
| UP04 | Code 10421 đã upload trước đó | Không reuse; reserve code khác |
| UP05 | Internal track đang ở 10430 | Không coi 10421 là update cho tester 10430 |
| UP06 | Hai release jobs reserve code cùng lúc | Reservation atomic/serial, không trùng |
| UP07 | Code vượt giới hạn Play | Validation chặn trước build |
| UP08 | `versionName` đổi 1.4.3→1.4.4 | Dễ truy vết, không thay vai trò versionCode |
| UP09 | Room schema không đổi | Không tăng DB version chỉ vì app version |
| UP10 | Room thêm cột | Migration/schema version phù hợp |
| UP11 | `applicationId` đổi thành `.qa` | Không được xem là update production |
| UP12 | APK debug ký khác Play S1 | Không dùng làm chứng cứ Play update |
| UP13 | AAB ký upload key U1 | Play chấp nhận upload certificate hợp lệ |
| UP14 | Play APK ký S1 | Thiết bị xác minh lineage tương thích |
| UP15 | Upload keystore mới chưa reset Play | Không giả auto accepted |
| UP16 | AAB manifest báo code cũ | Release gate fail |
| UP17 | AAB appId sai | Gate fail |
| UP18 | AAB đúng appId/code nhưng unsigned | Gate fail |
| UP19 | Signature valid nhưng certificate sai | Fingerprint allowlist fail |
| UP20 | CI artifact bị đổi sau build | SHA-256/provenance mismatch phát hiện |
| UP21 | Install update vào clean device | Chỉ là smoke, chưa chứng minh upgrade |
| UP22 | Cài 10420 rồi uninstall rồi 10421 | **Không đạt** durability upgrade test |
| UP23 | Local test-signed APK `adb -r` | Cùng signer, DB giữ qua update |
| UP24 | Play-installed 10420→Play test 10421 | Ghi nhận installed code và dữ liệu còn |
| UP25 | Internal app sharing | Không tự coi tương đương testing track |
| UP26 | Tester chưa opt-in track | Giải quyết eligibility, không đổi package |
| UP27 | Tester đang có code 10430 | Không ép downgrade để làm đẹp test |
| UP28 | minSdk tăng làm mất device | Phát hiện target coverage regression |
| UP29 | Native .so thiếu ở ABI | Test AAB-generated APK trên ABI thực |
| UP30 | Room DB 8→9 | Migration giữ A/B notes/outbox |
| UP31 | Room DB 6→9 | Có đường migration nhiều phiên bản |
| UP32 | Destructive fallback mất notes | **FAIL**, không chấp nhận |
| UP33 | WorkSpec cũ vẫn ENQUEUED | Tạo worker/compatibility/recover được |
| UP34 | Worker đổi tên v10421 | Test nâng cấp, không chỉ fresh install |
| UP35 | A:a-101 PENDING khi B active | Không gửi A bằng token B |
| UP36 | Request timeout trước update | Retry/UNCERTAIN dùng mutationId cũ |
| UP37 | Attachment local file | Vẫn mở được hoặc UX quyền thất bại rõ |
| UP38 | DataStore theme/sort | Còn sau update |
| UP39 | Notification cũ kích hoạt deep link mới | Resolve đúng account/note |
| UP40 | User chưa đăng nhập khi mở link | Sign-in rồi recheck access |
| UP41 | Server vẫn nhận v10420 | Backward compatibility được kiểm |
| UP42 | 10421 rollout 10% | Không khẳng định 10% installed đã cập nhật |
| UP43 | Crash/ANR v10421 | So rates/denominator/cohort vs baseline |
| UP44 | Báo cáo A/B cross-account leak | Halt/security incident và fix |
| UP45 | Pause rollout | Không giả app đã tự downgrade |
| UP46 | Roll back logic code cũ | Forward-fix code mới, vẫn đọc DB mới |
| UP47 | PR CI thiếu signing secret | Test vẫn chạy; release CI mới có quyền |
| UP48 | AAB/provenance không có cert/source | Gate chưa hoàn tất |
| UP49 | Play pre-launch report PASS | Vẫn test upgrade/outbox đặc thù |
| UP50 | Khép sự cố | Có health evidence, release record, postmortem |

### 39.1. Tại sao chỉ smoke test trên bản mới không đủ?

`UP21` có thể PASS khi cài sạch 10421, nhưng `UP30` vẫn FAIL vì migration thiếu. `UP42` có thể báo Console rollout 10% và `UP43` vẫn chưa có đủ mẫu để kết luận. **Các ca kiểm thử phục vụ những bất biến khác nhau**, không thể lấy “mở được màn hình” làm thay chứng cứ cập nhật hoặc dữ liệu.

### 39.2. Định nghĩa ba loại PASS

| Loại | Phép kiểm | Có thể kết luận |
| --- | --- | --- |
| Build PASS | Lint/test/bundle/sign/package metadata | Artifact được tạo hợp quy trình build |
| Update PASS | Thiết bị cài từ source đúng, version tăng, data giữ | Đường nâng cấp trên cohort/thiết bị đã thử hợp lệ |
| Rollout PASS | Guardrails đủ thời gian/mẫu, release accepted, monitoring khỏe | Có cơ sở mở rộng rollout theo policy |

Không suy **Build PASS ⇒ Update PASS ⇒ Rollout PASS**; mỗi mũi tên cần test/bằng chứng riêng.

## 40. Bài thực hành độc lập: chuẩn bị và kiểm bản hotfix Notes Offline

### 40.1. Dữ kiện chung

Trong mỗi bài nhỏ:

| Thuộc tính | Dữ kiện |
| --- | --- |
| App production | `com.example.notes` |
| Play App Signing | Bật; upload key `U1`, app signing key `S1` |
| Bản production | `versionCode=10420`, `versionName="1.4.3"` |
| Bản đề xuất cơ bản | `10421`, `"1.4.4"` |
| Room production | Schema 8, primary key `(accountId,noteId)` |
| Outbox | `A:a-101 UPDATE A:N01 PENDING` khi offline |
| Hai account | A:N01 và B:N01 khác dữ liệu/chủ sở hữu |
| Worker | `com.example.notes.sync.UploadPendingNotesWorker` |
| CI | PR verify không có production upload key; signing job protected |
| Vấn đề | Deep link từ notification mở nhầm note nếu active account thay đổi |
| Đơn vị | `versionCode` là integer; time metric là ms nếu có ghi |
| Con số Play | Giả định giới hạn code `2.100.000.000` trong bài |

**Mỗi ca A–M là độc lập**, quay về các dữ kiện gốc trước khi giải ca tiếp theo. Chỉ các thay đổi nói **trong ca** mới có hiệu lực. Không cộng dồn mã code, track, DB schema, mutation hay lỗi từ ca trước. Những số liệu metric và phiên bản dưới đây là **dữ kiện luyện tập**, không phải kết quả đo từ hệ thống thật.

### 40.2. Ca A — một bản sửa nhỏ có cần versionCode mới?

```text
Production AAB v1.4.3 đã upload/active:
  versionCode=10420

Developer sửa deep-link guard trong NavHost,
không đổi Room schema/HTTP API.
VersionName muốn đổi thành 1.4.4.
Gradle vẫn versionCode=10420.
```

**Hỏi:**

1. AAB mới có thể tái sử dụng code 10420 để thay binary cũ trên Play không?
2. Candidate versionCode hợp lý nhất nếu không có track/code cao hơn?
3. Room schema nên giữ ở số mấy và vì sao?
4. Điều gì cần test ngoài việc code compile?

### 40.3. Ca B — track test đã dùng mã cao hơn

```text
Production active: 10420
Internal already uploaded: 10430
Closed already uploaded: 10425
Reserved by another release job: 10431
Hotfix chưa reserve.
Tester đang cài 10430.
```

**Hỏi:**

5. Vì sao candidate 10421 không nâng cấp được tester 10430?
6. Đề xuất một candidate code theo policy max-known + 1.
7. Giải thích vì sao không thể để hai jobs cùng tự tính max+1 mà không có lock.
8. Có thể khẳng định tester 10430 lên hotfix mới chắc chắn an toàn chỉ vì code lớn hơn không?

### 40.4. Ca C — versionName, appId và signing bị nhầm

```text
AAB hotfix:
  versionCode=10421
  versionName="2.0.0"
  applicationId=com.example.notes.hotfix
  ký bằng debug keystore D1
App hiện cài từ Play:
  applicationId=com.example.notes
  signer S1
```

**Hỏi:**

9. Tăng versionName thành 2.0.0 có giúp đây là update không?
10. Hai điều kiện nào làm artifact không thay app đã cài?
11. Trong Play App Signing, uploader ký AAB bằng loại key nào?
12. Cần chuẩn bị lại artifact ra sao?

### 40.5. Ca D — local APK test và Play update

```text
Máy 1 cài APK v10420 bằng debug D1.
Máy 2 cài v10420 từ Play bằng app signing S1.
QA có AAB v10421 ký upload key U1
và APK tự build ký U1.
```

**Hỏi:**

13. `adb install -r` APK ký U1 lên Máy 1 có chắc pass không?
14. Cùng APK U1 có chứng minh được đường update Máy 2 từ Play không?
15. Cách nào xác minh đường Play thực sự?
16. Vì sao không uninstall Máy 2 để làm test “dễ pass”?

### 40.6. Ca E — Room thay schema trong hotfix

```text
v10420: Room schema 8.
v10421: thêm notes.isArchived INTEGER NOT NULL DEFAULT 0
v10421 @Database(version=9).
App có user còn ở schema 6 và schema 7.
Migration 8→9 đã viết; 6→7→8 còn tồn tại
trong production source hiện tại.
```

**Hỏi:**

17. Vì sao tăng versionCode không tự migrate Room?
18. Cần test những đường schema nào?
19. Có được dùng fallbackToDestructiveMigration nếu outbox chứa a-101?
20. Những dữ liệu/thứ tự nào cần assert sau migration?

### 40.7. Ca F — app update khi offline, đang active B

```text
T0 v10420, A:N01 draft revision7,
   a-101 UPDATE PENDING (offline).
T1 User chuyển sang B; B:N01 khác dữ liệu.
T2 Play update v10421, giữ app data.
T3 Worker được schedule, active account B.
Sync policy: active-account-only (S1).
```

**Hỏi:**

21. Có được gửi a-101 bằng token B không?
22. Không gửi a-101 ngay sau update có phải làm mất mutation không?
23. Điều gì chứng minh a-101 đã thật sự sync?
24. Nếu HTTP request của a-101 timeout ngay lúc update, cần xử lý thế nào?

### 40.8. Ca G — Worker đổi tên sau app update

```text
v10420 WorkDatabase đã lưu pending:
  com.example.notes.sync.UploadPendingNotesWorker
v10421 chỉ còn:
  com.example.notes.sync.SyncPendingNotesWorker
Code mới có @HiltWorker và factory mới.
Không có migration/compat alias.
```

**Hỏi:**

25. Lỗi tiềm năng là gì ngay cả khi bản cài mới chạy tốt?
26. Vì sao versionCode 10421 không tự sửa WorkSpec đã lưu?
27. Nêu hai cách khôi phục mà không làm mất outbox.
28. Mô tả test nâng cấp bắt buộc cho ca này.

### 40.9. Ca H — Play không hiện nút Update

```text
Internal track đã publish v10421.
Tester nói đã opt-in nhưng Play không hiện Update.
Trên máy có versionCode=10430 từ một release cũ.
MinSdk và appId đều đúng.
```

**Hỏi:**

29. Nguyên nhân phiên bản quan trọng nhất là gì?
30. Tăng versionName "1.4.4" lên "9.9.9" có giải quyết không?
31. Khi kiểm eligibility, cần thêm các trạng thái nào?
32. Vì sao không dùng `adb install -d` để kết luận Play update thành công?

### 40.10. Ca I — deep link từ thông báo cũ

```text
T0 v10420 tạo PendingIntent mở A:N01.
T1 User chuyển active account sang B.
T2 App cập nhật lên v10421.
T3 User bấm notification cũ.
B cũng có noteId="N01".
```

**Hỏi:**

33. Nếu chỉ dùng noteId để mở, có thể sai điều gì?
34. Cần xác minh owner/quyền theo những bước nào?
35. Cách test nào chứng minh behavior sau update?
36. Có nên log đầy đủ deep link, account ID và token để debug không?

### 40.11. Ca J — rollback sau hotfix có migration

```text
v10420 Room schema 8.
v10421 Room schema 9, release bị crash.
Một số user đã cài v10421.
Đội muốn upload lại binary v10420
với versionCode=10420 để "rollback".
```

**Hỏi:**

37. Upload lại 10420 có cập nhật được user 10421 không?
38. Tạm dừng rollout có đưa các máy đó về 10420 không?
39. Nếu cần phục hồi bằng bản 10422, cần chú ý gì ở Room?
40. Bản 10422 cần test những đường update nào?

### 40.12. Ca K — staged rollout và dữ liệu crash

```text
Play Console rollout hotfix v10421 10%.
Metrics sau cùng khoảng quan sát:
  v10420: 20 crashes / 40.000 sessions
  v10421:  6 crashes / 2.000 sessions
Hai tập người dùng có thể khác device/OS.
```

**Hỏi:**

41. Tính crash/session rate của 10420 theo %.
42. Tính crash/session rate của 10421 theo %.
43. Chỉ thấy 6 < 20 có đủ kết luận hotfix tốt hơn không?
44. Rollout 10% có đồng nghĩa 10% toàn bộ install base đang chạy 10421 không?

### 40.13. Ca L — đường update khác đường cài sạch

```text
Test 1:
  uninstall, install v10421, open app -> PASS.
Test 2:
  install v10420, seed Room outbox,
  install v10421 -r, open app -> FAIL migration.
Pre-launch Report chỉ phát hiện lỗi giao diện,
không tạo fixture outbox.
```

**Hỏi:**

45. Test 1 chứng minh gì, và không chứng minh gì?
46. Vì sao Test 2 là blocker dù Test 1 xanh?
47. Có thể dùng Pre-launch Report thay Test 2 không?
48. Cần ghi gì trong bug report để sửa migration đúng nguyên nhân?

### 40.14. Ca M — source release và artifact code không khớp

```text
Release manifest ghi:
  appId=com.example.notes
  versionCode=10432
  sourceCommit=SHA-R
Gradle job bị override versionCode=10421.
AAB xuất ra versionCode=10421.
CI kiểm checksum nhưng không dump manifest.
```

**Hỏi:**

49. Vì sao checksum pass chưa đủ?
50. Release gate phải so những cặp dữ liệu nào?
51. Nếu code 10421 trước đó đã upload, cần xử lý thế nào?
52. Đưa ra quy trình sáu bước để sửa pipeline này và phát hành lại an toàn.

### 40.15. Tự kiểm tra cuối chương

Khi tự giải các câu 1–52, luôn phân biệt: **cấu hình trong source**, **artifact thật**, **bản cài trên máy**, **điều kiện phân phối Play**, và **trạng thái dữ liệu bền**. Câu hỏi về signing không tự suy code DB; câu hỏi Room không tự suy app đã upload được; câu hỏi staged rollout không tự suy người dùng đã cài bản mới.


## 41. Đáp án chi tiết cho 13 tình huống

<details>
<summary>Xem lời giải cho 52 câu hỏi độc lập</summary>

**1.** Không. `10420` đã dùng cho production AAB, nên không coi nó là mã trống để upload lại bản sửa. Đổi code và tạo artifact được định danh mới; không “ghi đè” binary Play đang phân phối bằng cùng versionCode.

**2.** Nếu chỉ tồn tại production code `10420` và không có mã cao hơn hoặc đã reserve, `10421` là lựa chọn đơn giản. Trước khi upload vẫn phải đối chiếu tất cả release tracks và reservation store.

**3.** **Giữ Room schema 8**, vì ca này chỉ đổi deep-link/Compose, không đổi schema SQLite. `versionCode` là thứ tự bản ứng dụng, còn Room schema version là phiên bản cấu trúc DB. Chúng không tăng cùng nhau.

**4.** Test deep link/notification với account A/B, cold start, pending intents cũ, auth guard; test Play install upgrade và data persistence, Room/outbox/WorkManager, minified app, ký AAB/Play eligibility, sau đó giám sát crash/ANR theo versionCode.

**5.** Thiết bị đang có `10430`; `10421 < 10430` nên đó không là update. Việc candidate tên “hotfix” hoặc nằm trong internal track không biến versionCode thấp thành bản mới hơn.

**6.** Theo dữ kiện, max đã biết/reserved là `10431`; candidate mới có thể là **`10432`**, nếu chưa bị job khác reserve và nằm trong giới hạn Play. Cần kiểm tất cả variants/tracks liên quan.

**7.** Hai jobs đọc cùng snapshot `{10420,10425,10430,10431}` có thể cùng chọn `10432`. Nếu không reserve **atomic** hoặc tuần tự qua một cơ chế chung, một job sẽ trùng code khi upload. Kiểm tại build chỉ giảm lỗi, không giải quyết race phân bổ.

**8.** Không. `10432 > 10430` chỉ xử lý thứ tự version; dữ liệu của bản internal `10430` có thể đã đổi Room schema, WorkSpec hoặc API mà nhánh hotfix từ production không đọc được. Cần test **10430→10432** với fixture tương ứng hoặc tách chính sách test tracks.

**9.** Không. `versionName="2.0.0"` là nhãn hiển thị, không làm `com.example.notes.hotfix` thành cùng package với `com.example.notes` và cũng không làm debug cert D1 tương thích signer S1.

**10.** Hai lỗi là **applicationId khác** và **signing certificate/lineage không tương thích**. Android/Play sẽ coi package mới là app khác hoặc từ chối cập nhật có chữ ký không khớp.

**11.** Với Play App Signing, CI thường ký **AAB bằng upload key U1** đã đăng ký; Play ký các APK phân phối bằng **app signing key S1**. Không dùng debug keystore D1 để ký upload production AAB.

**12.** Dựng lại AAB với `applicationId=com.example.notes`, candidate code đã reserve, correct release variant, upload key U1 hợp lệ; kiểm manifest, AAB signature/fingerprint, test track acceptance và cài đè Play 10420→hotfix.

**13.** Không chắc, và **thường fail** vì Máy 1 đang có APK signer D1, còn candidate APK signer U1. Cùng package/code tăng không đủ khi chữ ký không tương thích.

**14.** Không. Máy 2 có APK signer S1 của Play, không phải U1. Một APK ký U1 không đại diện đường update từ Play `S1→S1`; test signer mismatch của APK U1 là kết quả kỳ vọng, không chứng minh Play AAB không cập nhật được.

**15.** Bắt đầu bằng **10420 đã cài từ Play** trên account đủ eligibility, seed dữ liệu, upload AAB hotfix U1 vào testing track, dùng Play Store Update, đọc installed versionCode mới và kiểm data/Worker/deep link. Có thể dùng test-signed pair riêng cho migration automation nhưng không thay Play path.

**16.** Uninstall thường xóa app-private data/WorkDatabase nên sẽ phá fixture nâng cấp, chỉ còn test clean install; dễ bỏ sót Room migration, pending outbox và session retention. Phải cài đè để test upgrade.

**17.** `versionCode` là metadata package; Room mở schema dựa `@Database(version=...)` và migration graph trong app. Không có cơ chế “app code +1 → SQLite tự sửa bảng”.

**18.** Test **8→9**, **7→8→9** và **6→7→8→9** bằng migration fixture có dữ liệu thật của từng schema; đồng thời fresh install schema 9. Nếu các migration 6→7→8 đã tồn tại thật và đúng, vẫn cần test toàn chuỗi sau khi nối 8→9.

**19.** Không. `fallbackToDestructiveMigration` có thể xóa bảng notes/outbox khi migration thiếu, làm mất `a-101` chưa ACK. Với offline-first data, đây là blocker; phải có migration giữ dữ liệu.

**20.** Assert `A:N01`, `B:N01` vẫn tách theo khóa ghép; body/draft/revision, mutationId `a-101`, sequence/status, các attachment references, foreign keys/indexes và default `isArchived=0` đúng. Kiểm Room transaction cập nhật được sau migration.

**21.** Không. Account B active không cho phép dùng token B gửi mutation `A:a-101`. Mỗi mutation phải gắn owner và credential cùng scope, hoặc đợi A active theo active-only policy.

**22.** Không. Trong chính sách S1 active-only, A:a-101 vẫn **PENDING** khi active B là hành vi hợp lệ. Mất mutation chỉ khi outbox/data bị xóa hoặc không còn đường gửi/reconcile theo chính sách.

**23.** Cần **server ACK hợp lệ** đúng account A + mutation ID/sequence được commit vào Room transaction; `WorkInfo.SUCCEEDED` hay Paging `NotLoading` không đủ. Test source-of-truth outbox/ACK, không chỉ log Worker.

**24.** Timeout tạo outcome **UNCERTAIN**: server có thể đã commit. Giữ cùng `mutationId=a-101` để retry/idempotency hoặc query reconciliation, không tạo operation mới có side effect kép và không clear outbox chỉ vì app được nâng cấp.

**25.** WorkSpec persisted chứa **fully-qualified old worker class name** `UploadPendingNotesWorker`. Sau nâng v10421 không còn class/factory mapping, WorkManager có thể không instantiate được, mặc dù fresh install chỉ dùng worker mới và chạy tốt.

**26.** `versionCode` không migrate WorkDatabase class names. Android cập nhật binary nhưng dữ liệu WorkManager vẫn tồn tại; WorkSpec old name phải được xử lý qua compatibility code/WorkerFactory/migration policy.

**27.** (a) Giữ alias/adapter an toàn với tên cũ đủ lâu để chạy/forward sang worker mới; hoặc (b) cancel/reschedule có điều kiện, lấy **Room outbox** làm nguồn công việc bền và giữ same idempotency keys. Test không mất/nhân đôi mutation ở cả hai hướng.

**28.** Cài v10420 và enqueue WorkSpec old class chờ network → giữ outbox → update v10421 **không clear data** → thỏa constraints → kiểm factory nhận class cũ hoặc migration thành công, Worker xử lý đúng scope, ACK/UNCERTAIN an toàn và record không mất.

**29.** Thiết bị đã cài code `10430`, còn internal mới chỉ có `10421`; đó không là update. Kiểm lại installed code trước khi điều tra timing/country/device catalog.

**30.** Không. VersionName không tham gia so sánh tăng/giảm của installer. Chỉ code mới hợp lệ, signer/package cùng update lineage, đúng track eligibility mới tạo đường update.

**31.** Kiểm Play account opt-in, track priority/eligibility, managed publishing/review state, country/device targeting, minSdk/ABI/feature requirements, package/installer source, thời điểm Play delivery và installed versionCode.

**32.** `adb install -d` là thao tác debug/downgrade đặc biệt, không phản ánh Play update hợp lệ. Ép downgrade có thể gây DB schema/data incompatibility; không dùng làm “bằng chứng” Play chấp nhận.

**33.** Nếu route chỉ nhận `noteId="N01"` rồi lấy active account B, có thể mở B:N01 hoặc phát nội dung B dưới link vốn dành cho A:N01. Đây là **lỗi định danh/authorization**, không phải lỗi hiển thị đơn thuần.

**34.** Route cần trusted owner account + noteId, kiểm session hiện tại, quyền mở note và trạng thái deleted/tombstone, xử lý login/account switch rồi **recheck authorization**. URL chứa A không tự là bằng chứng có quyền A.

**35.** Tạo PendingIntent/notification trên **v10420**, chuyển A→B, update v10421 không xóa app data, bấm notification cũ, assert không có flash A/B sai và kết quả AccessDenied/SignInRequired/Allowed theo policy. Kèm cold-start/process-death cases.

**36.** Không. Full URL, account IDs, note content hoặc token có thể là PII/secrets. Log versionCode, loại đường link và outcome đã phân loại/ẩn định danh, theo privacy policy/consent; dùng fixture tổng hợp cho test.

**37.** Không. `10420 < 10421`, và versionCode đã upload không được coi là số mới để ghi đè. Play không thực hiện rollback binary trên thiết bị đã cài 10421 bằng AAB versionCode cũ.

**38.** Không. Pause/halt staged rollout chỉ ngăn/giới hạn việc phục vụ thêm 10421; những máy đã cài 10421 vẫn đang chạy bản đó cho tới khi được nâng tiếp hoặc user thao tác khác.

**39.** 10422 phải **tương thích Room schema 9** đã được 10421 ghi xuống máy. Nếu code lấy từ 10420 chỉ đọc schema 8, Room có thể lỗi downgrade/mismatch; cần forward-compatible code/migration, không destructive downgrade.

**40.** Test **10420→10422** (user chưa từng cài 10421) và **10421→10422** (user đã bị lỗi/schema 9), kèm app old skips, WorkSpec/outbox và Play-signing compatibility. Không chỉ test clean install 10422.

**41.** `20 / 40.000 × 100% = 0,05%` crash/session của bản 10420, **nếu** session counting/definition đồng nhất.

**42.** `6 / 2.000 × 100% = 0,30%` crash/session của bản 10421. Theo dữ kiện rate mới cao **6 lần** rate cũ, nhưng cần xét độ bất định, cohorts và thời gian sử dụng.

**43.** Không. Tổng số crash mới **6 ít hơn 20**, nhưng mẫu số mới chỉ 2.000 so với 40.000 sessions. Phải dùng **rates/cohorts/uncertainty**, không kết luận bằng absolute counts. Đây là tín hiệu cần triage, chưa tự chứng minh mọi nguyên nhân do hotfix.

**44.** Không. Rollout 10% là policy phân phối đến một phần người dùng **đủ điều kiện**, không bảo đảm đúng 10% install base đang chạy 10421. Tốc độ update, track eligibility, Play processing và user online đều ảnh hưởng.

**45.** Test 1 chứng minh 10421 có thể cài sạch và mở app trong môi trường đó. Nó **không chứng minh** migration từ v10420 hay persistence của notes/outbox/WorkSpecs/Datastore.

**46.** Test 2 fail khi giữ data từ 10420; người dùng thật thường cập nhật **không uninstall**, nên đây là blocker dù clean install pass. Phải sửa migration/compatibility path, không khuyên user xóa dữ liệu.

**47.** Không. Pre-launch Report có thể phát hiện crash/UX chung nhưng không chắc tạo schema 8 thật cùng outbox `a-101` rồi cài binary mới đè lên. Cần targeted update test ngoài report.

**48.** Ghi appId/10420→10421, source build SHA, Room from/to schema, test data/account IDs giả, stacktrace/migration exception, DB schema exported, các steps cài đè, device/API, không dùng uninstall/pm clear và expected data after migration. Không đưa nội dung ghi chú thật vào bug log.

**49.** Checksum chỉ định danh file được hash. Nó không kiểm `versionCode` trong manifest, package name, certificate, room schema hay source provenance một cách độc lập. AAB sai mã 10421 vẫn có SHA-256 hợp lệ.

**50.** Release gate phải so: manifest `appId` với expected, **manifest versionCode 10421 vs reserved 10432**, versionName, signer upload cert vs allowlist, source commit SHA vs approved SHA, artifact digest vs stored record, Play app/track target và Room/schema policy.

**51.** Nếu `10421` đã upload, không cố tái sử dụng code đó. Cần lấy/reserve code mới chưa dùng (theo ca là `10432` nếu vẫn khả dụng), dựng lại artifact có đúng mã, verify trước upload và ghi nhận SHA mới.

**52.** Quy trình sáu bước: (a) freeze source SHA-R và reservation 10432; (b) sửa Gradle property/override để đúng 10432 rồi build từ reviewed source; (c) dump AAB manifest xác nhận `com.example.notes/10432/1.4.4`; (d) verify upload signer/certificate và checksum; (e) chạy minified + Room/WorkManager/Play update tests từ bản cũ; (f) publish lên testing track rồi staged rollout production có approval/monitoring. Nếu một bước fail, **dừng**, không fallback mã cũ.

</details>

### 41.1. Đáp án nguyên tắc tổng quát

Cần phân biệt ba tình huống rất dễ lẫn: **(a)** AAB hợp lệ nhưng Play chưa publish; **(b)** Play đã publish nhưng thiết bị chưa được phục vụ update; **(c)** thiết bị đã cài bản mới nhưng Room/WorkManager không tương thích. Cùng câu than phiền “không cập nhật được” nhưng điều tra ở các tầng khác nhau; không sửa cả ba bằng cách tăng `versionName` hay yêu cầu uninstall.


## 42. Checklist phát hành hotfix và xác minh cập nhật

### 42.1. Chuẩn bị source và chọn mã phiên bản

- [ ] Xác nhận production source SHA và đúng lỗi cần sửa.
- [ ] Có severity/risk assessment và release owner.
- [ ] Chỉ đưa các thay đổi cần thiết vào hotfix; tránh refactor lớn không liên quan.
- [ ] Unit/integration regression tests cho lỗi đã được thêm.
- [ ] Branch/tag/review/dependency locks phù hợp chính sách CI.
- [ ] `applicationId` giữ nguyên app cần cập nhật.
- [ ] `versionCode` candidate lớn hơn installed code của cohort mục tiêu.
- [ ] Không trùng versionCode đã upload/reserved ở tracks liên quan.
- [ ] Có reservation atomic/serial nếu nhiều CI jobs hoặc người phát hành.
- [ ] Code trong giới hạn Play và phù hợp versioning scheme (flavors/ABI).
- [ ] `versionName` đúng release note, không nhầm vai trò với versionCode.
- [ ] Đã kiểm Room schema version **độc lập** với app version.
- [ ] Có release metadata source SHA, code, name, target track.
- [ ] Không sửa tag phiên bản đã phát hành.
- [ ] Không dùng debug key hoặc keystore production trong PR/test jobs.

### 42.2. Đóng gói và chữ ký

- [ ] Build đúng release/minified variant.
- [ ] `bundleRelease` kết thúc thành công với upload key được cho phép.
- [ ] AAB output tồn tại, không rỗng, đúng appId.
- [ ] Đọc versionCode **từ manifest trong AAB**, không chỉ từ Gradle config.
- [ ] VersionName trong artifact đúng.
- [ ] MinSdk/targetSdk/required features được đối chiếu với coverage cũ.
- [ ] Native libs/ABI splits và dynamic features được kiểm theo thiết bị.
- [ ] AAB signature được xác minh; fingerprint upload cert đúng allowlist.
- [ ] Biết Play App Signing ký APK phân phối bằng app signing key khác upload key.
- [ ] Không dùng `apksigner` cho AAB; dùng công cụ phù hợp loại artifact.
- [ ] Lưu AAB SHA-256, source SHA, build ID và signer certificate metadata.
- [ ] Không upload secret/keystore/log nhạy cảm vào artifacts.
- [ ] Play publisher credential giới hạn quyền theo app/track và approval.
- [ ] CI fail khi thiếu secret/code mismatch, không tự fallback debug signing.
- [ ] Mapping/R8 symbol files được lưu theo đúng build để chẩn đoán crash.

### 42.3. Đường nâng cấp trên thiết bị

- [ ] Có ít nhất một thiết bị/test account cài bản production cũ **từ Play**.
- [ ] Đã ghi installed versionCode trước update.
- [ ] Đã xác minh tester opt-in/track eligibility đúng.
- [ ] Nếu tester có code cao hơn hotfix, không gọi đây là update thành công.
- [ ] Đã phân biệt internal testing với internal app sharing.
- [ ] Bản test phát hành qua Play testing track, không chỉ APK local.
- [ ] Đã chọn nút **Update**/cài đè, không uninstall.
- [ ] Đã đọc installed versionCode mới sau update.
- [ ] Cùng applicationId và signing lineage hợp lệ.
- [ ] Room DB vẫn tồn tại, đúng dữ liệu/owner.
- [ ] Đã thử schema migrations từ các phiên bản cũ còn hỗ trợ.
- [ ] Không dùng `fallbackToDestructiveMigration` cho notes/outbox chưa sync.
- [ ] Đã mở được app cold start và sau process death.
- [ ] DataStore/secure storage/files/attachment permissions có kết quả theo policy.
- [ ] WorkManager pending WorkSpecs từ phiên bản cũ được xử lý hoặc migrate an toàn.
- [ ] Không dùng token B gửi mutation thuộc A.
- [ ] Không xóa outbox vì Worker báo SUCCESS khi chưa có server ACK.
- [ ] Xử lý timeout/UNCERTAIN bằng mutationId/idempotency cũ.
- [ ] Notification/PendingIntent cũ vẫn mở đúng route hoặc fallback hợp lệ.
- [ ] Deep link không mở B:N01 khi user yêu cầu A:N01.
- [ ] Backend tiếp tục phục vụ các client versions đang được hỗ trợ.
- [ ] Có test đường cập nhật qua lỗi và forward-fix, không chỉ clean install.

### 42.4. Chất lượng sản phẩm và tối ưu

- [ ] CI lint/unit/Room/WorkManager/Compose tests xanh.
- [ ] Test QA minified/release-like trên thiết bị cần thiết.
- [ ] R8/reflection/DI/JNI có regression tests phù hợp.
- [ ] Android Pre-launch report đã được xem, không coi là đủ cho upgrade.
- [ ] Thử thiết bị low-end, tablet, API cũ nhất và native ABI quan trọng.
- [ ] Có baseline startup/frame/ANR trước bản sửa.
- [ ] Không làm giật màn Notes hoặc block Main khi migration/WorkManager chạy.
- [ ] Nếu có Room migration lớn, đánh giá thời gian chạy/bộ nhớ/đĩa trống.
- [ ] Khi app cần ghi DB offline, không dọn cache/data nhầm thành giảm footprint.
- [ ] Hành vi accessibility/font lớn/notification permissions phù hợp.
- [ ] Đã kiểm bản hotfix không làm đổi quyền/targetSdk ngầm ngoài scope.
- [ ] Bản sửa không phát tán PII/tokens qua logs, telemetry, deep links.
- [ ] Dữ liệu backend/HTTP response không phụ thuộc chỉ một client version.

### 42.5. Rollout và quan sát sau phát hành

- [ ] Có release summary và reviewer/phê duyệt production.
- [ ] Play review/managed publishing/track state được xác nhận.
- [ ] Staged rollout bắt đầu với tỷ lệ và guardrails theo policy.
- [ ] Dashboard chia theo **installed versionCode**, không chỉ ngày.
- [ ] Crash/ANR rates có mẫu số, sample window và device cohorts.
- [ ] Theo dõi deep link thành công, auth, Room migration và pending outbox.
- [ ] Có ngưỡng dừng riêng cho data loss/cross-account leak.
- [ ] Support/on-call có hướng dẫn xác minh installed code và track.
- [ ] Người có quyền có thể halt rollout và xem source SHA/artifact.
- [ ] Hiểu halt **không downgrade** những thiết bị đã cài bản lỗi.
- [ ] Có sẵn kế hoạch forward-fix bằng versionCode cao hơn.
- [ ] Test forward-fix từ cả bản cũ và bản lỗi, kể cả Room schema mới.
- [ ] Không tự mở rollout 100% chỉ vì build xanh.
- [ ] Đã lưu log phê duyệt, quyết định, guardrails và post-release findings.
- [ ] Đóng sự cố bằng bằng chứng kết quả/health, không bằng “Play Available” đơn lẻ.

## 43. Tài liệu tham khảo chính thức

### 43.1. Versioning, package và signing

- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning): `versionCode`, `versionName`, cách Android/Play dùng phiên bản.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): Android signing, upload key vs app signing key, Play App Signing.
- [Android Developers — App Bundle overview](https://developer.android.com/guide/app-bundle): AAB và Play phân phối APK splits.
- [Android Developers — bundletool](https://developer.android.com/tools/bundletool): đọc bundle, tạo APKs, kiểm device targeting.
- [Android Developers — Build from the command line](https://developer.android.com/build/building-cmdline): Gradle tasks/APK/AAB.
- [Android Developers — Configure build variants](https://developer.android.com/build/build-variants): build types, product flavors, application ID.
- [Android Developers — Android Gradle Plugin release notes](https://developer.android.com/build/releases/gradle-plugin): biến thể, API hỗ trợ và thay đổi công cụ.

### 43.2. Google Play release, testing và monitoring

- [Google Play Console Help — Release app updates](https://support.google.com/googleplay/android-developer/answer/9859751): quản lý release và cập nhật.
- [Google Play Console Help — Set up testing](https://support.google.com/googleplay/android-developer/answer/9845334): internal, closed, open testing.
- [Google Play Console Help — Internal app sharing](https://support.google.com/googleplay/android-developer/answer/9844679): internal sharing khác testing tracks.
- [Google Play Console Help — Staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149): cách triển khai theo tỷ lệ và dừng/tiếp tục.
- [Google Play Console Help — Managed publishing](https://support.google.com/googleplay/android-developer/answer/9859654): kiểm khi nào thay đổi được public.
- [Google Play Console Help — Pre-launch report](https://support.google.com/googleplay/android-developer/answer/9842754): automated testing trước phát hành.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): theo dõi crash, ANR và chất lượng sau phát hành.
- [Google Play Android Developer API](https://developers.google.com/android-publisher): Releases, edits/tracks, artifact publishing APIs.

### 43.3. Room, WorkManager, Compose và độ bền dữ liệu

- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): manual/auto migration, schema export và test.
- [Android Developers — Room migration tests](https://developer.android.com/training/data-storage/room/migrating-db-versions#test): `MigrationTestHelper` và đường nâng cấp từ schema cũ.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, sync/mutation queue.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work và constraints.
- [Android Developers — Testing WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): WorkManager test APIs/driver.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): preference/proto persistence và migrations.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): ViewModel/Flow, data/domain/UI layers.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): NavHost, deep links, destination arguments.
- [Android Developers — App links](https://developer.android.com/training/app-links): Android App Links/verification.
- [Android Developers — Testing your app](https://developer.android.com/training/testing): unit/instrumentation/device tests.
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing): tìm ANR/jank sau hotfix.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo performance release-like.
- [Android Developers — Privacy best practices](https://developer.android.com/privacy-and-security): an toàn dữ liệu và logging.

### 43.4. Những điều phải kiểm lại khi áp dụng

Tài liệu, UI Play Console và policy release có thể thay đổi theo thời gian, loại ứng dụng, tài khoản và khu vực. Đặc biệt cần kiểm **giới hạn versionCode, yêu cầu target API, signing key upgrade, testing-track eligibility, staged rollout/managed publishing, bundletool flags và Room migration APIs** theo phiên bản công cụ/tài khoản hiện dùng. Ví dụ trong bài giải thích nguyên lý và trách nhiệm kiểm chứng; chúng không thể thay trạng thái Play Console hoặc tài liệu release thực tế của sản phẩm.

## 44. Tổng kết: một bản sửa phải đi qua được đường cập nhật

Một bản hotfix **không** hoàn thành chỉ vì sửa đúng dòng Kotlin hoặc Gradle báo “BUILD SUCCESSFUL”. Hệ thống Android và Google Play cần **artifact phiên bản mới thực sự**, còn ứng dụng offline-first cần **nâng cấp dữ liệu tại chỗ** mà không làm mất ghi chú/mutation.

Quy trình ngắn gọn:

1. **Triage:** xác nhận bug/version/users bị ảnh hưởng và chọn fix hẹp có tests.
2. **Version:** reserve `versionCode` mới, không trùng, tăng với người dùng mục tiêu; `versionName` chỉ là nhãn dễ đọc.
3. **Build:** giữ `applicationId`, ký đúng upload key, kiểm manifest/certificate/AAB SHA-256 và thiết bị eligible.
4. **Upgrade test:** cài bản production cũ từ đúng đường Play, seed dữ liệu, cập nhật **không uninstall**, kiểm version đang cài.
5. **Data safety:** migration Room từ mọi schema cần hỗ trợ, WorkSpec cũ, A/B isolation, DataStore/files và pending outbox còn bền.
6. **Delivery:** testing track trước, production staged rollout có approval/monitoring, không nhầm Console “Available” với máy đã update.
7. **Response:** nếu lỗi, halt/mitigate; thiết bị đã cài bản lỗi cần **forward-fix bằng code cao hơn**, vẫn tương thích schema đã ghi.
8. **Close:** chỉ đóng sự cố khi có bằng chứng đúng chức năng, tỷ lệ lỗi theo version/device/cohort và không còn regression dữ liệu.

**Thông điệp cuối:** `versionCode` mới cho phép thiết bị nhận bản sửa; **chữ ký/applicationId và track eligibility** quyết định bản sửa có được cài đè hay không; **Room/WorkManager/session compatibility** quyết định dữ liệu người dùng có an toàn sau khi cài; **giám sát staged rollout** quyết định có nên đưa bản sửa đến nhiều người hơn. Bỏ qua bất kỳ tầng nào cũng có thể biến một hotfix nhỏ thành một sự cố lớn hơn.

