# Bật R8 và resource shrinking rồi kiểm tra luồng quan trọng

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **R8 code shrinking / optimization / obfuscation** với **Android resource shrinking** và với **ký APK/AAB**; hiểu các bước này phục vụ những mục tiêu khác nhau.
2. Bật `isMinifyEnabled` và `isShrinkResources` trong Android Gradle Plugin (AGP) cho variant phát hành; nhận diện rủi ro dùng cấu hình debug khác release.
3. Sử dụng bộ quy tắc mặc định `proguard-android-optimize.txt` và `proguard-rules.pro` có giới hạn, không thêm `-keep class ** { *; }` để che mọi lỗi.
4. Hiểu vì sao **reflection**, class được tạo qua chuỗi tên, generic metadata, JSON serializer, JNI, WebView bridge và tài nguyên tra cứu động có thể bị ảnh hưởng bởi quá trình tối ưu.
5. Biết khi nào ưu tiên quy tắc được cung cấp bởi thư viện, khi nào cần **keep rule tối thiểu** dành cho lớp ứng dụng và khi nào cần sửa kiến trúc để tránh reflection.
6. Phân biệt một lỗi **thiếu class** với lỗi **đổi tên field serialization**, **mất annotation**, **thiếu resource** hoặc **khác biệt do build variant / environment**.
7. Thiết kế bản build **minified QA** để chạy thử với dữ liệu giả, đồng thời không đánh đồng nó với APK/AAB production cuối cùng.
8. Kiểm các luồng quan trọng của ứng dụng sổ tay: đăng nhập, Compose navigation, ghi chú Room, lưu ngoại tuyến, Outbox, WorkManager, notification, chia sẻ tệp và đồng bộ khi mạng trở lại.
9. Kiểm **tính đúng dữ liệu**, quyền tài khoản và kết quả backend ACK bên cạnh việc chỉ nhìn màn hình không crash.
10. Đọc và bảo vệ `mapping.txt`, `usage.txt`, `seeds.txt` hay báo cáo tương tự khi được build tool tạo; dùng **Retrace** cho stack trace đã bị đổi tên.
11. Phân biệt kiểm thử APK cài trực tiếp và kiểm thử AAB / **Play App Signing** với cấu hình splits, locale, density, ABI và dynamic features.
12. Tìm nguyên nhân bằng **A/B build matrix** (không shrink, chỉ code shrinking, cả hai) và **binary search keep rules** thay vì bật/tắt ngẫu nhiên.
13. Đặt chính sách xuất bản: kiểm variant, artifacts, version, signing identity, kích thước, crash và rollback trong quy trình CI/CD có kiểm soát.
14. Viết checklist nghiệm thu tái lập được, chứng minh vì sao thay đổi bảo toàn hành vi từ debug sang minified release-like build.
15. Phân biệt tài liệu học thuật và lệnh chạy minh họa với một bản build thật đã được kiểm định trên thiết bị.

## 1. Bối cảnh: bản debug chạy tốt nhưng bản release lỗi

Dịch vụ **ANDROID_APPLICATION_DEVELOPMENT** xây dựng Android bằng **Kotlin và Jetpack Compose**, tổ chức trạng thái với ViewModel/Flow, lưu trữ bằng Room, đồng bộ ngoại tuyến với WorkManager, kiểm trên thiết bị và phát hành qua Google Play.

Trong chương **Ký và đóng gói**, bài này tập trung vào bước **bật R8 và resource shrinking rồi kiểm tra luồng quan trọng**, không phải chỉ hướng dẫn tạo một tệp APK nhỏ.

Ứng dụng minh họa là sổ tay offline-first:

| Thành phần | Dữ kiện minh họa |
| --- | --- |
| Ứng dụng | `com.example.notebook` (tên giả) |
| Tài khoản thử | **A** |
| Tài khoản khác | **B** |
| Ghi chú | `N01` — “Kế hoạch tuần” |
| Room local revision | **7 → 8** sau khi sửa và lưu |
| Outbox command | `C01` ở trạng thái `PENDING` |
| Sync worker | `SyncNoteWorker` |
| API giả | MockWebServer / fake sync gateway, không production |
| Kết quả mong đợi sau local save | Đã lưu trên thiết bị, **chờ đồng bộ** |
| Kết quả khi backend giả ACK C01 | Sau xác minh ACK và Room commit mới **SYNCED** |
| UI | Compose Home → Editor N01 → Offline → Reconnect |
| Package phát hành | APK/AAB đã minify và shrink resources |

Một kỹ sư phát hiện `debug` hoạt động, nhưng phiên bản `release` bật tối ưu bị một trong các lỗi:

- Retrofit trả JSON nhưng mapper/serializer đọc sai tên field.
- Worker được enqueue thành công nhưng không thể khởi tạo khi hệ thống chạy lại.
- Icon/trạng thái trong UI biến mất vì resource chỉ được tham chiếu bằng chuỗi.
- Deep link mở được Activity nhưng màn đích không giải mã đúng route.
- Crash stack trace chỉ còn tên class ngắn, khó xác định lỗi.

**Câu hỏi đúng** không phải “làm thế nào để R8 không xóa gì?”, mà là: **giữ chức năng đúng trong bản thực sự đóng gói, đồng thời loại bỏ code/resource không cần thiết một cách có kiểm soát**.

## 2. R8, D8, resource shrinker và signing khác nhau thế nào?

| Công cụ / bước | Mục đích chính | Có thể ảnh hưởng gì? |
| --- | --- | --- |
| Kotlin/Java compiler | Tạo bytecode từ source | API, generics, annotation output |
| D8/desugaring | Biên dịch bytecode sang DEX, hỗ trợ API Java phù hợp Android | DEX format, desugaring behavior |
| **R8** | Shrink, optimize, obfuscate code và dữ liệu liên quan | Class/method/field bị loại/đổi tên/tối ưu |
| **Resource shrinker** | Loại resource được xác định là không dùng | Drawable, XML, raw, string, font, v.v. |
| AAPT2 / packaging | Biên dịch/đóng gói resource, manifest, DEX, assets | IDs, resources table, split packaging |
| APK/AAB packaging | Tạo artifact cài trực tiếp hoặc gói phân phối | Split APKs theo thiết bị |
| **Signing** | Ký artifact bằng khóa/certificate phù hợp | Identity/update trust, không sửa business logic |
| Google Play App Signing | Play quản lý khóa ký ứng dụng phân phối khi được bật | Upload key và app signing key khác vai trò |

Một cách nhìn đơn giản:

```mermaid
flowchart LR
    S["Kotlin / Java / XML / Assets"] --> C["Compile + resources processing"]
    C --> R["R8: code shrinking + optimization + obfuscation"]
    R --> RS["Resource shrinking (phụ thuộc AGP)"]
    RS --> PK["Package APK / AAB"]
    PK --> SIG["Signing / upload identity"]
    SIG --> TEST["Test đúng artifact + distribute"]
```

Đây là **sơ đồ khái niệm**, không cam kết thứ tự nội bộ chính xác của mọi phiên bản Android Gradle Plugin. Trong các phiên bản AGP mới, code và resource shrinking có thể được tối ưu tích hợp chặt hơn. Kết quả phải kiểm qua **artifact thật** và tài liệu phiên bản đang dùng.

### Hai hiểu lầm phổ biến

- **Obfuscation không phải mã hóa hoặc DRM mạnh.** APK vẫn có thể bị phân tích; không lưu API secret hay private key trong ứng dụng rồi tin rằng R8 bảo vệ.
- **Signing không thay keep rules.** Artifact ký đúng vẫn crash nếu R8 xóa class được tạo qua reflection.

## 3. Chốt luồng quan trọng trước khi thay build configuration

Trước khi bật shrinker, hãy viết một **acceptance matrix**. Với N01:

| Mốc | Thao tác | Bằng chứng thành công |
| --- | --- | --- |
| F01 | Cold launch | App mở Home, không crash ở Application/DI |
| F02 | Đăng nhập A bằng fake | Session A active, không gọi API production |
| F03 | Home tải notes từ Room | Có đúng N01 của A |
| F04 | Mở N01 bằng navigation | Route nhận đúng noteId/account |
| F05 | Sửa title và lưu khi offline | Room rev8, outbox C01 PENDING |
| F06 | Quay lại Home | Title mới qua Flow/Compose |
| F07 | Mở lại app/process | Local note/outbox tồn tại đúng |
| F08 | Có mạng giả, worker chạy | Worker khởi tạo đúng, gọi fake gateway |
| F09 | Backend giả ACK C01 | Room chuyển SYNCED sau ACK hợp lệ |
| F10 | Mất mạng/HTTP 503 | Vẫn PENDING/retry, không mất note |
| F11 | Đăng xuất A, đăng nhập B | B không thấy N01, response A không ghi sang B |
| F12 | Mở deep link tới N01 | Routing/authorization đúng |
| F13 | Thông báo/click action | Receiver/PendingIntent mở đúng màn và payload |
| F14 | Chia sẻ attachment thử | FileProvider URI/permission hoạt động |
| F15 | Xoay màn, đổi locale | State, string, icon và theme không bị mất |
| F16 | Cài artifact mô phỏng phát hành | APK/AAB-splits khởi động đúng trên máy thật |

**Không có PRACTICE_CONTEXT riêng** trong đầu vào; dữ liệu trong bảng là fixture học tập được xác định ngay trong bài. Những bài tập độc lập ở cuối sẽ không cộng dồn trạng thái.

## 4. Cấu hình Gradle: bật hai tùy chọn ở đúng build type

Ví dụ **Kotlin DSL** trong `app/build.gradle.kts` của **ứng dụng** Android:

```kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true

            proguardFiles(
                getDefaultProguardFile(
                    "proguard-android-optimize.txt"
                ),
                "proguard-rules.pro"
            )
        }
    }
}
```

Ý nghĩa:

- `isMinifyEnabled = true`: cho phép R8 shrinking/optimization/obfuscation theo AGP và rules.
- `isShrinkResources = true`: bật resource shrinking; thông thường cần code shrinking cùng bật.
- `proguard-android-optimize.txt`: bộ rule mặc định dành cho cấu hình tối ưu, không phải bảo đảm mọi thư viện tùy biến đều được xử lý.
- `proguard-rules.pro`: nơi app thêm quy tắc **đã chứng minh cần thiết**, tránh giữ quá rộng.

**Không tự sao chép đoạn này vào module library**: Android library có quy tắc riêng về `consumerProguardFiles`, không có cùng một gói release APK để shrink resource như application module.

### Chú ý về phiên bản plugin

Tên properties ở trên phù hợp với nhiều phiên bản AGP dùng Kotlin DSL, nhưng build scripts thực tế có thể dùng product flavors, convention plugins hoặc cơ chế cấu hình variant mới. Các tối ưu resource có thể thay đổi theo phiên bản AGP; cần kiểm tài liệu phiên bản project đã ghim và đầu ra thực, không suy từ một bài blog cũ.

### Cảnh báo signing

Đoạn cấu hình trên **chưa định nghĩa khóa ký release**. Đó là chủ ý: bài tập không thêm keystore, không ghi password vào source và không tự phát hành. Việc ký production phải dùng quy trình được ủy quyền và secret management riêng.

## 5. Vì sao bật release mà chỉ test debug là chưa đủ?

`debug` thường có:

- `isMinifyEnabled = false` và `isShrinkResources = false` (trừ khi team đổi).
- `isDebuggable = true`, dễ attach debugger.
- Log/test helpers hoặc build config khác release.
- Có thể lấy fake data theo debug graph trong khi release dùng graph khác.
- Signing certificate debug không đại diện signing identity cuối.

Do đó, **test debug xanh không chứng minh artifact đã shrink cũng đúng**.

### Chiến lược ba tầng

1. **Unit tests/debug**: phát hiện logic sai nhanh, sửa trước khi minify.
2. **Minified QA build**: thật sự bật R8 + resource shrinking, dùng dữ liệu giả, không có production credential; chạy smoke/functional tests.
3. **Release-like cuối cùng**: kiểm APK/AAB phát hành trong môi trường được kiểm soát, đúng signing/packaging/profile và tập thiết bị; không giả định QA debug build tương đương tuyệt đối.

**Điểm quan trọng:** một QA build có `isDebuggable=true` để hỗ trợ instrumentation dù vẫn bật minify **không tương đương** release artifact về hiệu năng, đường khởi tạo, tối ưu và policy. Vì vậy vẫn cần kiểm artifact release-like cuối cùng.

## 6. Tạo build QA minified nhưng không chạm production

Ví dụ **minh họa** có flavors `mock` và `prod` đã được dự án định nghĩa trước:

```kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile(
                    "proguard-android-optimize.txt"
                ),
                "proguard-rules.pro"
            )
        }

        create("minifiedQa") {
            initWith(getByName("release"))

            isMinifyEnabled = true
            isShrinkResources = true
            isDebuggable = true

            // Chỉ khóa debug của Android, không phải signing prod.
            signingConfig = signingConfigs.getByName("debug")

            applicationIdSuffix = ".qa"
            matchingFallbacks += listOf("release")
        }
    }

    // Chỉ bật khi bộ instrumentation tests của project
    // được thiết kế để chạy với buildType này.
    testBuildType = "minifiedQa"
}
```

**Không mặc định dùng được ngay.** `initWith(release)` sao chép nhiều thuộc tính, có thể mang theo signing/config không mong muốn. Team phải rà soát cả `merged manifest`, runtime URLs, flavor, `BuildConfig`, resource overlays, WorkerFactory và signing config **trước khi cài**.

Nếu flavor `mock` có backend giả:

```text
:app:assembleMockMinifiedQa
:app:connectedMockMinifiedQaAndroidTest
```

Lưu ý task name phụ thuộc variants/AGP/module. `mockMinifiedQa` dùng package riêng `.qa` và network/DB fixture riêng; **không tạo APK QA bằng cách gắn keystore production**.

### Tránh lỗi giao thoa variant

Một build type QA còn tạo được `prodMinifiedQa` nếu không có variant filter. CI phải gọi **chính xác** task `mockMinifiedQa`, không chạy tất cả variants theo mặc định. Nếu có cấu hình production endpoint/secret kế thừa release, job phải **fail closed** hoặc không có quyền sản phẩm để tránh side effect.

## 7. Thử bật từng yếu tố để phân biệt lỗi

Để tìm nguyên nhân crash, sử dụng ba cấu hình **được xây trên cùng nguồn code**, cùng fixture và điều kiện:

| Build | R8 `minify` | Resource shrink | Dùng để suy luận |
| --- | --- | --- | --- |
| **A** — control | Tắt | Tắt | Baseline chức năng |
| **B** — code shrink | Bật | Tắt | Phát hiện lỗi class/reflection/serialization |
| **C** — both | Bật | Bật | Phát hiện lỗi resource lookup/splits |

Mức support để bật/tắt riêng từng tính năng phụ thuộc AGP. Nếu một phiên bản AGP mới dùng resource shrinker tích hợp, hãy xác nhận artifact thực của B/C; không suy rằng chỉ một flag đơn giản luôn tách hai pipeline nội bộ.

### Một cách diễn giải thận trọng

- A pass, B fail, C fail → **nghi R8/code rules**, chưa chắc resource.
- A pass, B pass, C fail → **nghi resource shrink** hoặc tương tác với packaging; kiểm resource table/lookup.
- A fail, B fail, C fail → lỗi chức năng/fixture/môi trường chung, đừng quy cho shrink.
- A pass, B fail, C pass → nhiều yếu tố tương tác hoặc test không xác định; cần tái hiện lại, không coi C đã giải quyết root cause.
- A/B/C cùng pass → tốt trong các đường đã thử, **chưa chứng minh toàn app an toàn**.

**Không kiểm lần lượt trên các APK khác dữ liệu hoặc process state** rồi quy chênh lệch cho R8. Mỗi lượt phải reset tài khoản/Room/outbox test và ghi version của artifacts.

## 8. R8 loại gì và tại sao runtime vẫn cần?

R8 phân tích tham chiếu trong code và metadata để loại thành phần được coi không dùng. Nó hiểu rất nhiều pattern Android nhưng **không thể biết tất cả điều xảy ra qua chuỗi tên dựng ở runtime hoặc reflection tùy biến**.

Ví dụ:

```kotlin
val impl = Class.forName(
    "com.example.notebook.sync.LegacySyncHandler"
)
val instance = impl.getDeclaredConstructor().newInstance()
```

Một class được sử dụng **chỉ thông qua chuỗi tên** có thể cần rule bảo tồn tên/sự tồn tại nếu R8 không suy ra kết nối. Lỗi có thể xuất hiện chỉ ở minified variant dưới dạng `ClassNotFoundException` hoặc `NoSuchMethodException`.

### Những trường hợp cần rà soát

- `Class.forName()` với tên từ config/JSON/manifest.
- `getDeclaredMethod()/getDeclaredField()` trong thư viện hoặc code nội bộ.
- JSON serializer phụ thuộc tên field và generic runtime.
- Retrofit interfaces dùng dynamic proxy và annotation.
- Worker/Service/Receiver được tạo theo tên lớp.
- JNI gọi tên Java methods/fields.
- WebView JavaScript interface và annotation.
- Navigation route được mã hóa/giải mã theo tên class hoặc serializer.
- Model reflection được truyền qua IPC/saved state.
- Plugin/extension tự khám phá implementation.

**Không tự thêm keep rule cho mọi code Kotlin.** Phần lớn code được gọi trực tiếp vẫn được R8 theo dõi; giữ toàn bộ làm mất lợi ích và che lớp cần sửa.

## 9. Vì sao proguard-rules.pro không phải danh sách “giữ hết”?

Một phương án chữa cháy phổ biến:

```proguard
# KHÔNG NÊN DÙNG: giữ toàn ứng dụng.
-keep class com.example.notebook.** { *; }
```

Nó có thể làm crash do reflection biến mất, nhưng:

- Kích thước APK/AAB tăng, gần như mất code shrinking trong package app.
- Optimizations có thể bị hạn chế mạnh.
- Không chứng minh bạn hiểu class/field nào được truy cập động.
- Chưa chắc giữ resource được tra cứu động.
- Có thể che bug dependency, configuration hoặc serializer contract.

### Quy trình sửa một keep rule

1. Tái hiện **trên build B** (minify on, resource shrink off) với dữ liệu giả.
2. Đọc stack/exception, tìm **class/field/method thực bị thiếu hoặc đổi tên**.
3. Kiểm thư viện đã cung cấp **consumer rules** qua AAR chưa.
4. Xác định cơ chế reflection, codegen hoặc string-based class name.
5. Viết **rule hẹp nhất** đủ giữ phần cần thiết.
6. Rebuild rồi test luồng Fxx, không chỉ bấm lại hành động gây crash.
7. Đo tác động kích thước và thử thu hẹp rule tiếp.
8. Ghi **lý do** cạnh rule và thêm regression test tránh bị xóa khi refactor.

Không dùng `-dontwarn` để loại lỗi thực do thiếu class chỉ vì muốn build xanh. Cần phân biệt **optional dependency thực sự không dùng** với lớp runtime bắt buộc.

## 10. Keep rules: giữ tên, giữ thành viên, giữ metadata

Các dạng quy tắc phổ biến (mang tính minh họa):

```proguard
# Giữ một class được tạo qua reflection theo tên đầy đủ,
# chỉ khi đã chứng minh R8 không thể tự nhận ra tham chiếu.
-keep class com.example.notebook.sync.LegacySyncHandler {
    public <init>();
}

# Ví dụ hẹp cho adapter được framework nạp theo tên:
-keep class com.example.notebook.integrations.LegacyBridge {
    *;
}
```

### Ý nghĩa và giới hạn

- `-keep class ...` thường giữ class theo rule; tập member trong ngoặc quyết định những thành viên được bảo toàn.
- `-keepnames` chỉ giữ tên trong các điều kiện nhất định; nó **không bảo đảm class tồn tại** nếu shrinker xác định class không được dùng.
- `-keepclassmembers` giữ một số member của class tồn tại, **không tự giữ toàn class** nếu bị loại.
- `-keepattributes` kiểm metadata có thể cần cho reflection/serialization, nhưng attribute tồn tại không thay việc giữ class/field thực.

Không sao chép rule rộng từ Stack Overflow mà không hiểu cơ chế. Các AGP/R8 versions và thư viện đã có consumer rules riêng; viết rule mới chỉ sau khi chứng minh sự thiếu hụt.

### Khi thay reflection bằng tham chiếu trực tiếp được

```kotlin
// Ít rủi ro hơn vì class được tham chiếu trực tiếp.
val handler: SyncHandler = LegacySyncHandler()
```

Nếu kiến trúc cho phép tạo instance qua DI hoặc factory codegen, ưu tiên cách đó thay vì duy trì tên class bằng string. Tuy nhiên Android framework/third-party libraries vẫn có một số trường hợp reflection chính đáng.

## 11. Gson/JSON: code shrink có thể làm sai dữ liệu mà không crash

Giả sử backend giả trả:

```json
{
  "note_id": "N01",
  "title": "Kế hoạch tuần",
  "local_revision": 8,
  "sync_state": "PENDING"
}
```

Một DTO Kotlin parse bằng thư viện reflection-based có thể là:

```kotlin
import com.google.gson.annotations.SerializedName

data class NoteWireDto(
    @SerializedName("note_id")
    val noteId: String,

    @SerializedName("title")
    val title: String,

    @SerializedName("local_revision")
    val localRevision: Long,

    @SerializedName("sync_state")
    val syncState: String
)
```

**Rủi ro:** một serializer dựa trên reflection, tên field, generic metadata hoặc constructor có thể bị ảnh hưởng nếu R8 thay cấu trúc cần thiết. Đối với Gson, việc dùng `@SerializedName` giúp xác định tên JSON độc lập tên field JVM, nhưng **không phải bảo đảm mọi DTO, generic adapter hoặc reflection pattern đều hoạt động**.

### Ví dụ keep rule khoanh vùng tạm cho DTO

```proguard
# Chỉ dùng khi đã chứng minh bộ serializer thiếu quy tắc
# và project cần giữ riêng DTO reflection-based.
-keep class com.example.notebook.network.dto.** { *; }
```

Rule này **rộng trong package DTO**, chỉ nên dùng như **bước chẩn đoán hoặc ngoại lệ được giải trình**. Sau khi xác định phiên bản Gson, adapter và annotation support, thu hẹp theo class/field thực cần, hoặc dùng serialization codegen như Kotlin Serialization/Moshi adapters nếu phù hợp.

### Hành vi phải kiểm

- JSON đọc N01 có `noteId = "N01"`, `title` và `localRevision = 8`.
- Field optional/nullable, list generic và nested DTO parse đúng.
- JSON encode để gửi `C01` có keys đúng contract, không phải tên field obfuscated.
- Không có silently null/default values dẫn đến **mất note khi đồng bộ**.
- Test cùng fixtures trên **build minified**, không chỉ JVM debug tests.

## 12. Retrofit, annotations và generic signatures

Retrofit sử dụng dynamic proxy, annotation ở interface/method/parameters và converter xử lý generic types. Với tổ hợp thư viện cũ hoặc custom factory, R8 có thể làm mất metadata hoặc interface mà đường runtime cần.

Điều cần kiểm:

1. Đã dùng phiên bản Retrofit/OkHttp/converter có **consumer keep rules** phù hợp chưa?
2. Method API có được gọi từ đường code reachable và không bị thiếu annotation?
3. Converter Gson/Moshi/Kotlin Serialization có metadata/codegen cần thiết không?
4. Response `List<NoteWireDto>` hoặc `ApiResponse<NoteWireDto>` có giữ type information mà converter trông đợi?
5. Khi minified, `GET /notes/N01`, `PATCH /notes/N01` có đúng HTTP method, URL, headers và JSON body không?

### Một ví dụ Retrofit interface

```kotlin
interface NotesApi {
    @retrofit2.http.GET("v1/notes/{noteId}")
    suspend fun getNote(
        @retrofit2.http.Path("noteId") noteId: String
    ): NoteWireDto

    @retrofit2.http.PATCH("v1/notes/{noteId}")
    suspend fun updateNote(
        @retrofit2.http.Path("noteId") noteId: String,
        @retrofit2.http.Body body: NoteWireDto
    ): NoteWireDto
}
```

**Không mặc định thêm `-keep class retrofit2.** { *; }`**: thư viện thường đã đóng gói quy tắc riêng. Nếu một stack trace từ minified APK chỉ rõ interface/annotation bị mất, hãy kiểm version/consumer rules rồi mới tạo rule hẹp.

### Các metadata phải xét đúng ngữ cảnh

Những keep attributes như `Signature`, `InnerClasses`, `EnclosingMethod` hoặc runtime annotations đôi khi cần cho reflection/generic adapters. Đừng bật toàn bộ ngẫu nhiên; thư viện có thể đã khai báo chính xác, và các bản R8/AGP có cách bảo toàn metadata khác nhau.

## 13. Room, SQL và annotation processing sau khi tối ưu

Room thường tạo code DAO/database qua KSP hoặc KAPT; đường truy cập được sinh ra trong compile stage và R8 nhìn thấy nhiều tham chiếu trực tiếp. Điều đó **không chứng minh mọi đường Room luôn an toàn dưới minify**.

Kiểm theo 3 lớp:

| Lớp | Rủi ro có thể gặp | Bằng chứng |
| --- | --- | --- |
| Schema/DAO | Thay đổi migration/schema do cấu hình build | Room migration test |
| Generated implementation | Custom reflection/service loader không được giữ | Tạo/open DB ở minified APK |
| Model/projection | Mapper/serializer/field name không khớp | Query/Flow kết quả đúng |
| Outbox | Ghi note và command không atomically | Transaction + rollback test |
| Account scope | Query thiếu accountId | A/N01 không xuất hiện ở B |
| Reopen | Crash sau process death/migration | Cold reopen với test DB |

Ví dụ DAO:

```kotlin
@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    fun observeNote(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>
}
```

`NoteEntity` là entity do project khai báo; đoạn này là snippet contract. Room compiler xử lý annotation/schema, còn serializer JSON có thể xử lý **đúng hoặc sai riêng biệt**; đừng quy lỗi DTO remote thành lỗi Room vì cả hai cùng có từ “model”.

### Không sửa bằng cách tắt shrink toàn ứng dụng

Nếu minified build không mở được Room, kiểm exception/class name, scope `Database`, version/schema/DI, generated code và consumer rules trước. Một cấu hình `-keep class *` rộng có thể che nguyên nhân và làm artifact phình ra.


## 14. Compose: code shrinking không giống recomposition

Jetpack Compose dùng compiler để chuyển các hàm `@Composable` thành code có thể được R8 tối ưu. Thông thường không phải viết `-keep` cho **mọi Composable**.

Ví dụ:

```kotlin
@Composable
fun NoteSyncBadge(syncState: SyncState) {
    val label = when (syncState) {
        SyncState.PENDING -> "Chờ đồng bộ"
        SyncState.SENDING -> "Đang đồng bộ"
        SyncState.SYNCED -> "Đã đồng bộ"
        SyncState.CONFLICT -> "Có xung đột"
    }

    Text(text = label)
}
```

Nếu `minified` thấy badge cũ, trước hết xem:

- `StateFlow` thực sự phát trạng thái mới chưa?
- Composable có đang dùng `remember { ui.syncState }` không có key hay không?
- Màn đang collect Flow theo lifecycle đúng scope không?
- Có code dùng reflection hoặc resource lookup động bên trong Composable không?
- Cấu hình flavor có dùng dữ liệu/endpoint khác debug không?

**Không biến mọi lỗi Compose thành R8 bug.** Một app minified có bug state mà debug không tái hiện vì timing khác cũng cần test dòng dữ liệu.

### Test khẳng định giá trị hiển thị

Trong UI test, chờ Room/fake Repository phát `PENDING`, rồi kiểm `Text("Chờ đồng bộ")`. Sau fake ACK, đợi UI đổi `SYNCED`. Không chỉ kiểm icon hiện diện vì icon có thể tồn tại ở cả hai trạng thái.

## 15. Navigation: tên route và typed route có thể là dữ liệu runtime

Có nhiều kiểu Navigation Compose:

1. Route string tường minh như `"note/{noteId}"`.
2. Deep link qua URI/intent filter.
3. Typed routes có Kotlin Serialization hoặc adapter do thư viện sinh.
4. Route được lưu/khôi phục trong saved state.

Ví dụ typed route:

```kotlin
import kotlinx.serialization.Serializable

@Serializable
data class NoteRoute(
    val noteId: String
)
```

Khi dùng Navigation Compose phiên bản hỗ trợ typed destinations, app có thể gọi `navController.navigate(NoteRoute("N01"))`. Ở đây codegen/runtime serialization và Kotlin plugin versions phải tương thích.

### Những gì cần kiểm trên minified APK

- Mở N01 từ Home; destination nhận `noteId="N01"`.
- Deep link giả đến `notes/N01` khi app đang tắt.
- Điều hướng qua bước đăng nhập nếu session chưa hợp lệ.
- Chuyển A → B khi N01 vẫn còn trên back stack: không hiện note A.
- Process recreation/rotation không đánh mất route hoặc tự rơi về màn khác.
- Navigation arguments không phụ thuộc vào tên class đã bị obfuscate theo cách custom.

**Không tự viết keep rule giữ toàn bộ `androidx.navigation.**`**. Hãy dùng phiên bản thư viện/codegen/consumer rules phù hợp; nếu dùng reflection custom theo tên lớp, khoanh vùng class route/serializer có bằng chứng cụ thể.

## 16. Hilt / DI và generated code

Hilt/DI frameworks có thể dùng code generation, service loading hoặc reflection ở các ranh giới khác nhau. Không nên đoán rằng tất cả đều cần `-keep`; nhiều thư viện đóng gói consumer rules tương ứng.

### Luồng cần kiểm

```text
Application
  -> Hilt/DI component
    -> SessionProvider
    -> RoomDatabase / DAO
    -> NotebookRepository
    -> SyncGateway
    -> ViewModel
  -> Compose Home/Editor
```

Ở bản minified, kiểm:

- `Application` khởi tạo được; không có `ClassNotFoundException` ở startup.
- `ViewModel` được tạo đúng constructor/dependency.
- Test graph/production graph dùng đúng variant; không lấy mock graph trong production.
- Không dùng class name được dựng bằng string để thay implementation mà không có rule.
- WorkerFactory được khởi tạo đúng, không tạo một worker mặc định mất dependency.

### Đừng sửa lỗi DI bằng cách bỏ optimizations của cả app

Nếu lỗi chỉ xuất hiện với minify, xem **stack trace, generated entry point, dependency version và consumer rules**. Nếu lỗi đã xuất hiện với QA không minify, nguyên nhân có thể là manifest/variant/initialization chứ không liên quan R8.

## 17. WorkManager và lớp Worker lưu theo tên trong database

Đây là một ranh giới quan trọng cho ứng dụng offline-first. WorkManager lưu công việc còn chờ giữa các phiên, có thể cần **khởi tạo lại worker theo tên class** từ thông tin đã được lưu.

Ví dụ:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class SyncNoteWorker(
    appContext: Context,
    parameters: WorkerParameters
) : CoroutineWorker(appContext, parameters) {

    override suspend fun doWork(): Result {
        // Đọc C01 từ outbox thuộc account A.
        // Gọi gateway được inject (không trình bày ở snippet).
        // Chỉ ACK hợp lệ mới đổi trạng thái Room SYNCED.
        return Result.success()
    }
}
```

**Đây là khung API**, chưa phải Worker đúng nghiệp vụ: `doWork()` không được thực tế trả success trước khi xử lý command/điều kiện theo policy. Với Hilt Worker, constructor sẽ do assisted injection/factory xử lý, không copy nguyên mẫu constructor trên.

### Rủi ro khi tên lớp thay đổi

- WorkSpec chưa chạy được tạo bởi APK v1 lưu `com.example.notebook.sync.SyncNoteWorker`.
- Sau update v2, R8 đổi tên Worker hoặc đội ngũ rename/move package không tương thích.
- WorkerFactory không resolve được tên lớp cũ, tạo lỗi/không xử lý command C01.
- App có thể hoạt động trong test “cài mới” nhưng lỗi trên **thiết bị nâng cấp có pending work**.

**Cần kiểm upgrade path**, không chỉ fresh install.

### Mẫu giữ một Worker khi có bằng chứng runtime lookup theo tên

```proguard
# CHỈ là biện pháp tạm khi WorkManager/factory/custom reflection
# không bảo tồn được worker theo tên đã lưu qua bản phát hành.
-keep class com.example.notebook.sync.SyncNoteWorker { *; }
```

Rule này giữ nhiều hơn mức tối thiểu, dùng như **diagnostic/compatibility exception**. Cần kiểm bản WorkManager và consumer rules trước; không giữ toàn bộ package worker khi không có nhu cầu. Đổi package/tên source **vẫn có thể làm pending work cũ hỏng** dù class mới được giữ: phải có chiến lược migrate/cancel/reschedule hoặc compatibility factory cho tên cũ theo chính sách.

### Kiểm nâng cấp worker

1. Cài APK **v1** trong sandbox, enqueue C01 nhưng **chưa chạy** (giữ constraint offline).
2. Không xóa data, nâng cấp APK **v2 minified** cùng applicationId và signing identity tương thích.
3. Bật điều kiện mạng giả hoặc dùng test scheduler phù hợp.
4. Xác minh worker khởi tạo và xử lý command đúng owner, không crash.
5. Không gọi production endpoint; dùng fake/MockWebServer trong QA.
6. Assert Room/outbox sau ACK; không chỉ assert `WorkInfo.State.SUCCEEDED`.

## 18. Android manifest, App Startup và class entry points

Android có các thành phần được hệ thống khởi tạo: Activity, Service, BroadcastReceiver, ContentProvider, các startup initializers.

Ví dụ:

```xml
<application ...>
    <activity
        android:name=".MainActivity"
        android:exported="true">
        ...
    </activity>

    <provider
        android:name="androidx.core.content.FileProvider"
        android:authorities="${applicationId}.files"
        android:exported="false"
        android:grantUriPermissions="true" />
</application>
```

### Chú ý

- Với AGP, manifest-merging và hệ thống R8 có thể biết nhiều class được manifest tham chiếu; **không mặc định viết keep rule cho mọi Activity**.
- Manifest placeholders khác nhau giữa mock/prod variants có thể gây lỗi mà không liên quan shrinker.
- ContentProvider có thể khởi tạo trước Application và dùng resource/XML file path; phải test đúng artifact.
- WorkManager/AndroidX Startup có thể tự khởi tạo từ manifest; trong QA, cần fake dependencies từ trước khi side effect chạy.
- Không bật `android:exported="true"` chỉ để deep link hoạt động; đặt exported đúng yêu cầu và kiểm permission/intent filter.

**Dòng XML trên chỉ minh họa**, không phải manifest đầy đủ để paste. FileProvider còn cần `android.support.FILE_PROVIDER_PATHS` metadata và cấu hình paths phù hợp ứng dụng thật.

## 19. Resource shrinking: vì sao một icon có thể biến mất?

Khi `isShrinkResources=true`, công cụ có thể loại những resource không tìm thấy tham chiếu sống. Với code tham chiếu tĩnh:

```kotlin
@Composable
fun PendingBadge() {
    Icon(
        painter = painterResource(R.drawable.ic_sync_pending),
        contentDescription = "Chờ đồng bộ"
    )
}
```

Việc tham chiếu qua `R.drawable.ic_sync_pending` thường dễ được shrinker nhận diện.

Nhưng code tìm động:

```kotlin
fun resolveIconId(
    context: Context,
    status: String
): Int {
    val name = "ic_sync_" + status.lowercase()
    return context.resources.getIdentifier(
        name,
        "drawable",
        context.packageName
    )
}
```

Có thể khiến resource shrinker không chứng minh được `ic_sync_pending` cần tồn tại, đặc biệt khi tên đến từ server hoặc plugin. `getIdentifier()` trả **0 nếu không tìm thấy**. Nếu app chuyển thẳng 0 vào `painterResource(0)`, có thể crash hoặc hiển thị sai ở bản minified.

### Cách sửa tốt nhất: mapping tĩnh

```kotlin
@androidx.annotation.DrawableRes
fun iconForState(state: SyncState): Int =
    when (state) {
        SyncState.PENDING -> R.drawable.ic_sync_pending
        SyncState.SENDING -> R.drawable.ic_sync_sending
        SyncState.SYNCED -> R.drawable.ic_sync_done
        SyncState.CONFLICT -> R.drawable.ic_sync_conflict
    }
```

Giải pháp này:

- Làm resource references **hiện rõ cho build tools**.
- Biểu đạt domain states và icon mapping trong type system.
- Tránh sử dụng bất kỳ tên drawable nào tùy ý đến từ API.
- Dễ viết unit test, không cần đoán `getIdentifier()` ở runtime.

Nếu phải giữ dynamic lookup vì kiến trúc/plugin, xem mục 20.

## 20. tools:keep khi bắt buộc tham chiếu resource động

Resource shrinker hỗ trợ file XML mô tả resource phải giữ trong các cấu hình tương ứng. Một ví dụ đặt trong **application module** `src/main/res/raw/resource_keep.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<resources xmlns:tools="http://schemas.android.com/tools"
    tools:keep="@drawable/ic_sync_pending,@drawable/ic_sync_sending,@drawable/ic_sync_done,@drawable/ic_sync_conflict" />
```

### Cách áp dụng có trách nhiệm

1. Xác nhận resource bị thiếu **chỉ khi bật shrinkResources**, không phải missing import/flavor resource.
2. Xác nhận tên resource thực trong APK/merged resources.
3. Viết `tools:keep` cho **những resource phải giữ vì dynamic lookup**.
4. Build lại bản QA minified, inspect APK để chứng minh resource tồn tại.
5. Chạy Fxx liên quan, đặc biệt badge/icon/theming và locale/density.
6. Ghi lý do; khi thay dynamic lookup bằng static mapping, thử bỏ keep file.

`tools:discard` có thể ép loại resource, rất nguy hiểm với tài nguyên đang dùng. Không dùng bừa để “giảm size” rồi chỉ test một màn Home.

### Keep rule cho code khác keep rule cho resource

`-keep class ...` trong `proguard-rules.pro` **không tương đương** `tools:keep="@drawable/..."`. Nếu icon biến mất, giữ DTO/Worker class không phải hướng sửa hợp lý.

**Tên/đường file keep XML và khả năng support phụ thuộc phiên bản AGP**; xác minh tài liệu shrinker phù hợp và output thực thay vì tin rằng công cụ chắc chắn tiêu thụ file trong mọi môi trường.

## 21. Resource từ strings, plurals, fonts, raw và navigation XML

Không chỉ drawable bị ảnh hưởng. Ứng dụng Android có thể nạp resource động qua:

- `getIdentifier("note_label_" + code, "string", ...)`.
- `resources.getQuantityString()` cho plurals.
- Dynamic font/style/font-family.
- `res/raw` với file template, seed data hoặc asset test config.
- XML dùng bởi FileProvider paths, Network Security Config, notifications, widgets.
- Resource được load bởi plugin WebView hoặc third-party SDK.

### Quy tắc đúng

- **Strings / locales**: ưu tiên `stringResource(R.string.note_saved)`, không tạo tên key từ server rồi lookup tự do.
- **Plurals**: khai báo và tham chiếu `R.plurals` trực tiếp.
- **Fonts**: dùng `Font(R.font...)` tĩnh trong Compose font family.
- **Raw templates**: tham chiếu `R.raw...` trong code hoặc keep resource thật sự được load qua chuỗi tên.
- **Config XML**: xác nhận Android manifest/metadata đang tham chiếu đúng resource cho **variant cuối**, không chỉ build debug.

### Locale và resource splits

AAB phát hành qua Play có thể tạo split APK cho nhiều ngôn ngữ/density/ABI. Vì vậy:

- Build `release` trên máy dev có icon/string không đồng nghĩa đúng **split APK set** trên thiết bị nhận từ Play.
- Tài nguyên chỉ tồn tại trong locale khác có thể không sẵn khi app dùng locale mặc định.
- Nếu dùng Android per-app language, đổi language rồi đóng/mở màn thử.
- Không giữ mọi locale/density bằng keep rules rộng nếu chỉ do test setup lỗi.
- Thử cài generated APKs theo thiết bị hoặc internal test track phù hợp.

## 22. res/ và assets/ không vận hành hoàn toàn giống nhau

`res/` được AAPT/AGP quản lý resource ID và có thể chịu resource shrinking. `assets/` thường được truy cập bằng đường dẫn chuỗi từ `AssetManager`, không dùng cùng cách tham chiếu `R.drawable`.

Ví dụ asset:

```kotlin
context.assets.open("templates/note_export.html").use { input ->
    // Đọc template giả, xử lý trong scope gọi.
}
```

### Điều cần kiểm

- File asset có tồn tại trong final APK/package không?
- Source set/flavor nào cung cấp asset đó?
- Build script có vô tình exclude/transform asset không?
- Nếu dùng `assets.open()` với filename lấy từ runtime, có kiểm input/không path traversal không?
- Nếu content được đính kèm từ URI người dùng, **nó không phải resource build-time**, không thêm `tools:keep` để giữ tệp người dùng.

Đừng coi lỗi asset do packaging là resource shrinking bug nếu shrinker không xử lý asset đó theo cách bạn tưởng.

## 23. Kiểm màn hình Compose và đường dữ liệu thực sau minify

Một test chỉ mở Home rồi chụp screenshot chưa đủ. Với Note Editor N01:

```kotlin
@Test
fun offlineSaveShowsPendingState() {
    composeRule.onNodeWithTag("note-N01")
        .performClick()

    composeRule.onNodeWithTag("note-title-input")
        .performTextReplacement("Kế hoạch tuần mới")

    composeRule.onNodeWithTag("save-note")
        .performClick()

    composeRule.waitUntil(timeoutMillis = 5_000) {
        noteRepository.observeCurrentSaveState()
            .value == "SAVED_LOCAL"
    }

    composeRule.onNodeWithText("Chờ đồng bộ")
        .assertIsDisplayed()
}
```

**Đây là mã test minh họa**: `noteRepository.observeCurrentSaveState()` cần là state holder/adapter có `value` được project định nghĩa; không gọi một suspend Flow collector mới ở mỗi lần `waitUntil`. Ngữ nghĩa tag và thao tác `performTextReplacement` phụ thuộc Compose UI testing version; điều chỉnh theo project.

### Kiểm cả database

Sau click:

```text
Room (account=A, note=N01):
  title = "Kế hoạch tuần mới"
  localRevision = 8
  syncState = PENDING

Outbox:
  commandId = C01
  owner = A
  noteId = N01
  state = PENDING
```

Nếu UI hiển thị “Đã lưu” nhưng Room không có C01, minified build vẫn **không đạt yêu cầu offline-first**. Nếu backend chưa ACK, tuyệt đối không assert Synced chỉ vì Worker trả `SUCCEEDED`.

## 24. Notification, PendingIntent và deep links

Notification có thể chứa:

- Small icon `R.drawable.ic_notification`.
- Intent mở `MainActivity`.
- Nav deep link tới note.
- Action receiver/service khởi tạo từ hệ thống.
- Notification channel ID hoặc string resource.

### Smoke test tối thiểu

1. Trong QA sandbox, tạo notification thử cho **A/N01**.
2. Đảm bảo icon và text có mặt; trên Android mới, kiểm runtime notification permission theo API/target tương ứng.
3. Đặt app ở background và bấm notification.
4. Xác minh đúng Note Editor N01, không mở nhầm tài khoản.
5. Đổi sang B trước khi bấm: yêu cầu đăng nhập/quyền hợp lệ; không lộ title A.
6. Thử một action receiver nếu app có sử dụng, kiểm manifest class/intent.
7. Thử sau force-stop/restart khi phù hợp với OS behavior, không đoán rằng OS luôn giao notification như nhau.

Nếu icon bị mất ở variant shrink, kiểm static/dynamic reference và APK resource table. Nếu receiver không được tìm thấy, kiểm manifest merged/class name/intent exported. Hai vấn đề cần cách điều tra khác nhau.

## 25. FileProvider, tệp đính kèm và chia sẻ an toàn

Khi chia sẻ một tệp ghi chú giả:

```kotlin
val uri = FileProvider.getUriForFile(
    context,
    "${context.packageName}.files",
    exportFile
)

val intent = Intent(Intent.ACTION_SEND).apply {
    type = "text/plain"
    putExtra(Intent.EXTRA_STREAM, uri)
    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
}
```

Ở đây `exportFile` là file được tạo **trong sandbox ứng dụng** và được định nghĩa trước; dùng MIME đúng nội dung thực.

### Những lỗi packaging/shrink cần tìm

- XML paths của FileProvider không nằm trong final artifact.
- Authority còn gắn `applicationId` khác khi QA có `.qa` suffix.
- Chia sẻ thiếu `FLAG_GRANT_READ_URI_PERMISSION` hoặc ClipData tương ứng tùy flow.
- Resource XML được tham chiếu bằng metadata sai flavor.
- Tệp/URI nguồn đã bị xóa hoặc quyền cấp hết hạn.
- Một ContentProvider/plugin custom chỉ được tìm qua tên runtime không còn.

**Tuyệt đối không chia sẻ file người dùng thật trong CI.** Mọi test dùng file tạm chứa dữ liệu giả và xóa đúng sandbox sau test.

## 26. AAB, split APK và bản cài cuối

Android App Bundle (`.aab`) là định dạng **phân phối**, không phải file để cài trực tiếp bằng `adb install app.aab` như APK thường.

Thường gặp:

| Artifact | Dùng khi nào | Điều cần kiểm |
| --- | --- | --- |
| APK | Cài trực tiếp trong lab, debug/QA theo signing phù hợp | Launch, permissions, resources, runtime |
| AAB | Upload lên Google Play / nền tảng hỗ trợ | Signing, module, generated device splits |
| Split APK set | Các APK được sinh cho thiết bị | Locale, density, ABI, dynamic features |
| Universal APK | Một dạng APK đóng gói rộng hơn dùng trong một số công cụ | Không đại diện mọi chiến lược Play delivery |

### Bundletool và đường kiểm thử

Một workflow kỹ thuật có thể dùng **bundletool** để dựng APK set từ AAB và cài lên thiết bị thử:

```text
# PSEUDOCOMMAND / ví dụ khái niệm:
bundletool build-apks --bundle=app.aab \
  --output=app.apks --mode=default \
  --ks=<test-keystore> --ks-key-alias=<alias>
bundletool install-apks --apks=app.apks
```

Cú pháp ký và cơ chế mật khẩu phụ thuộc phiên bản bundletool/shell; **không nhúng mật khẩu vào CLI logs**. Đây chỉ là đường kiểm artifact trong môi trường QA được ủy quyền; người học phải kiểm hướng dẫn bundletool phiên bản đang dùng.

### Vì sao phải thử AAB?

Resource đã có trong universal APK nhưng có thể bị phân phối thành các split khác nhau. Với ứng dụng có dynamic feature hoặc per-app language, test artifact được tạo theo **đúng cấu hình thiết bị** sẽ phát hiện lỗi mà chỉ cài một APK QA thông thường có thể bỏ sót.

## 27. Ký ứng dụng, upload key và App Signing: không trộn trách nhiệm

Có hai chủ đề liên quan nhưng khác nhau:

1. **Minification / resource shrinking**: tối ưu cách code/resource nằm trong artifact.
2. **Signing identity**: cho phép hệ thống và cửa hàng xác minh nguồn/update của artifact.

Khi sử dụng **Play App Signing**:

- Nhà phát triển thường ký AAB upload bằng **upload key**.
- Google Play quản lý **app signing key** dùng để ký APK phân phối theo cấu hình chương trình.
- Upload key và app signing key có thể khác nhau; quy trình key rotation/recovery tùy tình huống.
- Muốn cập nhật app đã cài, cần giữ đúng điều kiện **package/application ID và signing lineage/identity** theo platform và Play.
- Một APK QA ký bằng debug keystore **không nên** cài đè app production vì package/signature có thể không tương thích, cũng không chứng minh flow upgrade production.

### Bảo vệ khóa và mapping

- Không commit keystore, `storePassword`, `keyPassword` vào Git.
- Không đưa secrets vào PR job chưa tin cậy, Gradle logs hoặc test artifact.
- Không yêu cầu quyền phát hành chỉ để kiểm R8.
- Ký QA bằng **khóa thử** và sandbox app ID riêng, không lấy upload key thật.
- `mapping.txt` của release cần lưu an toàn cùng version/build; nó không phải bí mật ngang private key, nhưng có thể chứa thông tin nội bộ giúp phân tích code.

**R8 không giải quyết vấn đề ký sai.** Nếu thiết bị báo `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, kiểm app ID/signature và đường cài trước khi đổ lỗi cho shrinker.


## 28. Kiểm tra kết quả R8 và resource shrinking trong artifact

Sau khi bật hai lựa chọn, **phải kiểm đầu ra** chứ không chỉ dựa vào Gradle trả exit code 0.

### Những loại artifact / báo cáo cần tìm

| Kết quả | Dùng để làm gì | Lưu ý |
| --- | --- | --- |
| `mapping.txt` | Ánh xạ tên class/member đã bị obfuscate về tên gốc | Phải khớp chính xác build |
| `usage.txt` hoặc report sử dụng | Gợi ý code đã bị loại nếu tool tạo | Không mặc định tồn tại mọi bản AGP |
| `seeds.txt` hoặc report rules | Gợi ý phần được keep khi được yêu cầu | Không coi seeds = mọi class runtime |
| Resource shrink report | Xem resource được giữ/loại khi tool cung cấp | Đường dẫn/định dạng theo phiên bản |
| Merged manifest | Kiểm Activity/Provider/Receiver/permissions | So **đúng variant** |
| APK Analyzer | Kiểm DEX, resources, manifest, assets và size | Phân biệt download size và file size |
| AAB / APK set | Kiểm đóng gói/splits theo thiết bị | Bundle install khác APK đơn |
| Baseline Profile metadata | Kiểm các profile được đóng gói theo chính sách | Performance thay đổi dù chức năng đúng |

Một đường thường gặp của một bản AGP là dạng:

```text
app/build/outputs/mapping/<variant>/mapping.txt
app/build/outputs/apk/<variant>/...
app/build/outputs/bundle/<variant>/...
```

**Không hardcode đường này như điều kiện kiểm cuối**, vì AGP version, flavor name và convention plugins có thể thay output. Nếu build chưa tạo mapping hoặc tên variant khác, xác định report thực từ Gradle outputs trước khi viết script kiểm.

### APK Analyzer dùng để xác minh gì?

1. APK có DEX và application components được mong đợi.
2. Tên obfuscated xuất hiện đúng theo R8 settings.
3. Resource `ic_sync_pending` hoặc raw XML cần thiết có trong artifact.
4. Manifest provider/authorities trỏ đúng package test/release.
5. Kích thước theo code/resources thay đổi hay không.
6. Assets không bị bỏ nhầm bởi packaging rules.
7. Các ABIs/densities/assets đặc biệt có trong artifact hoặc đúng split.

**Không kết luận file giảm 4 MB nghĩa ứng dụng tốt hơn 4 MB trên mọi máy.** AAB delivery, compression và split selection ảnh hưởng download/install size thực tế.

## 29. Retrace: đọc crash sau obfuscation

Khi R8 đổi tên:

```text
java.lang.IllegalStateException: Unexpected missing field
    at a.b.c(Unknown Source:47)
    at d.e.f(Unknown Source:12)
```

Một stack trace dạng này rất khó quy ngược vào `NoteWireDto` hoặc `SyncNoteWorker` nếu không có **mapping của đúng build**.

### Quy trình Retrace

1. Ghi `applicationId`, `versionCode`, build commit và variant của crash.
2. Tìm **mapping.txt ứng với chính artifact đó**; không dùng mapping của lần build sau.
3. Dùng **R8 Retrace tool** của bộ toolchain tương thích để deobfuscate stack trace.
4. Đọc frame đã truy vết lại, khoanh vùng class/exception thực.
5. Reproduce lỗi với dữ liệu giả trên minified QA hoặc release-like artifact.
6. Sửa rule/đường code và thêm regression test.
7. Lưu mapping của bản mới trong kho artifacts được kiểm soát.

### Không đưa mapping hoặc dữ liệu crash lên dịch vụ không được phép

- Mapping là dữ liệu nội bộ gắn với cấu trúc app. Lưu ở kho artifact có quyền truy cập và retention phù hợp.
- Log có thể chứa token, note body hoặc URI; phải redaction trước khi chia sẻ.
- Nếu dùng Google Play Console/Crashlytics hoặc hệ thống crash reporting khác, thiết lập upload symbols/mapping theo quy trình riêng của tổ chức.
- Không gửi private key/keystore cùng với mapping.
- Nếu crash ở Kotlin coroutine inline/suspend code, stack có thể chứa frames đã tối ưu; Retrace giúp định danh nhưng **không tự chỉ ra logic sai**.

**Lưu ý:** đường gọi CLI của Retrace thay đổi theo cách cài/bản R8. Dùng command đúng version đã được project quản lý; mục tiêu cốt lõi là **stack trace + mapping đúng artifact**.

## 30. Kiểm R8 rule bằng thu hẹp có phương pháp

Giả sử **B (R8 only)** crash khi gọi `NotesApi.getNote()`. Một chiến lược ngược kiểm soát:

```text
1) Cố định test: N01 + JSON fixture + minified APK B
2) Thu exception và mapping
3) Xác định DTO / converter / reflection path
4) Thử keep rule hẹp đúng component nghi ngờ
5) Build B với cùng tests/fixtures -> pass?
6) Bỏ hoặc thu hẹp từng phần keep rule
7) Đảm bảo lỗi quay lại khi rule thực sự cần bị bỏ
8) Chốt rule nhỏ nhất + comment + regression test
9) Chạy lại C (R8 + resource shrink)
```

### Ví dụ ghi chú cạnh rule

```proguard
# NOTE-142: Custom legacy adapter truy cập NoteWireDto bằng reflection.
# Xác minh trên mockMinifiedQa, test JSON round-trip N01/C01.
# TODO: chuyển adapter sang code-generated serializer rồi thu hẹp.
-keep class com.example.notebook.network.dto.NoteWireDto { *; }
```

Một rule có **ticket/evidence/test** dễ bảo trì hơn một rule thêm mà không biết vì sao tồn tại.

### Đừng ép mọi warning biến mất bằng -dontwarn

Một `Missing class` warning có thể xuất phát từ optional integration không dùng, hoặc do dependency bắt buộc thiếu. Cần kiểm class đó có thể được nạp ở các luồng F01–F16 không, manifest hoặc reflection có tham chiếu không, và có cần bổ sung dependency. `-dontwarn` chỉ tắt cảnh báo, không tạo class bị thiếu ở runtime.

### Nhận diện quy tắc từ thư viện

Nếu một bản library mới đã cung cấp consumer keep rules, rule ứng dụng cũ có thể dư. Khi nâng thư viện, kiểm lại `proguard-rules.pro`, thử xóa rule dư trong QA và chạy regression; không giữ vĩnh viễn một danh sách không ai hiểu.

## 31. Tổ chức kiểm thử cho bản minified

Ba cấp kiểm chứng khác nhau:

| Cấp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **JVM unit test** | Mapper, state, rule selection ở logic thuần | JSON fixtures, note state |
| **Android instrumentation QA minified** | Compose/UI, Room, WorkManager/manifest, resources trong APK có R8 | F01–F15 |
| **Release-like install/E2E** | Đúng artifact packaging/signing/splits, không có debug-only behavior | F01/F07/F12/F14/F16 |

### Vì sao unit test JVM không đủ?

Một JVM test không thông thường chạy **DEX đã qua R8 và resource shrinking từ APK**. Vì vậy một test JSON serializer ở JVM có thể pass, trong khi bản Android minified bị thiếu reflection metadata. Cần ít nhất một đường **instrumentation/smoke test trên variant đã minify** để bắt lỗi runtime đó.

### Một test minified phải kiểm dữ liệu, không chỉ không crash

```text
Input:
  account A, note N01 rev7, title="Kế hoạch tuần"
Action:
  mở Note Editor
  sửa title -> "Kế hoạch tuần mới"
  bấm Lưu offline
Expected:
  Room(A,N01).localRevision = 8
  Room(A,N01).title = "Kế hoạch tuần mới"
  Outbox C01 owner=A state=PENDING
  UI báo "Chờ đồng bộ"
  Không có outbound production call
```

Tiếp theo cho backend giả ACK C01, kiểm outbox/Room SYNCED, rồi logout A/login B và assert B không thấy N01.

## 32. Viết kiểm thử hồi quy giả lập cho serializer trên APK minified

Tạo fake HTTP response có đủ field dễ bị obfuscation làm sai:

```json
{
  "note_id": "N01",
  "title": "Kế hoạch tuần mới",
  "local_revision": 8,
  "sync_state": "PENDING"
}
```

Mẫu assertion (dùng `NotesApi` và `MockWebServer` được cấu hình trong Android test source set):

```kotlin
@Test
fun noteDtoStillParsesOnMinifiedApk() = runBlocking {
    val server = MockWebServer()
    server.start()
    try {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody(
                    """{"note_id":"N01","title":"Kế hoạch tuần mới","local_revision":8,"sync_state":"PENDING"}"""
                )
        )

        val api = createNotesApiForLocalServer(server)
        val actual = api.getNote("N01")

        assertEquals("N01", actual.noteId)
        assertEquals("Kế hoạch tuần mới", actual.title)
        assertEquals(8L, actual.localRevision)
        assertEquals("PENDING", actual.syncState)
        assertEquals(1, server.requestCount)
    } finally {
        server.shutdown()
    }
}
```

**Đây là cấu trúc kiểm thử**, cần project định nghĩa `createNotesApiForLocalServer()`, test dependencies/imports, serializer và mock network config. Nó **chỉ giúp phát hiện lỗi R8 nếu được chạy với bản app/test thật sự đã minify**; nếu chạy JVM test thường, chỉ chứng minh DTO và converter ở JVM.

### Phần dễ bị bỏ qua: encode chiều ngược

Thêm test `PATCH` ghi chú N01 và xác minh `RecordedRequest.body` có đúng key `"note_id"`, `"local_revision"` theo API contract. Một app có thể parse được response nhưng encode sai request sau obfuscation, làm server ACK lỗi hoặc tạo conflict.

## 33. CI gate: không phát hành khi luồng quan trọng thất bại

Một pipeline được phân tầng theo **trách nhiệm**:

```mermaid
flowchart TD
    C["Commit / Pull request"] --> U["Unit / lint / compile checks"]
    U --> Q["Assemble mockMinifiedQa"]
    Q --> SM["Instrumentation smoke F01-F15"]
    SM --> IN["Inspect APK/R8 mapping/resources"]
    IN --> C2{"Tests + artifact checks pass?"}
    C2 -->|No| STOP["Block merge / release"]
    C2 -->|Yes| PROD["Produce candidate release AAB"]
    PROD --> FINAL["Install/test release-like candidate + splits"]
    FINAL --> G{"Approval and release checks?"}
    G -->|No| STOP
    G -->|Yes| REL["Protected publishing workflow"]
```

### Những lệnh Gradle mang tính minh họa

```text
./gradlew :app:assembleMockMinifiedQa
./gradlew :app:connectedMockMinifiedQaAndroidTest
./gradlew :app:bundleMockRelease
```

Tên `bundleMockRelease` chỉ có khi dự án định nghĩa flavor `mock`. **Không chạy** `bundleProdRelease` trên untrusted PR job để tạo artifact có secrets/hành vi production; build compile-only cần quyền/cấu hình phù hợp và tách riêng mọi thao tác network/publish.

**Chưa có lệnh nào được thực thi trong bài học này.** Tất cả là hướng dẫn để người học áp dụng vào môi trường được phép sau này.

### Chứng cứ CI nên lưu

- Git commit/build variant, AGP/R8 versions.
- Kết quả test IDs F01–F16, thiết bị/API level, dataset fixture.
- Output APK/AAB checksum, size và path.
- Mapping.txt đúng artifact, được bảo vệ.
- Danh sách rules điều chỉnh và lý do.
- Báo cáo resource/manifest inspection nếu công cụ xuất.
- Crash/log từ dữ liệu tổng hợp, không có token/tên ghi chú thật.
- Kết luận có thể tái hiện và người phê duyệt release nếu cần.

## 34. Đo lợi ích và giá phải trả của shrinking

Bật R8 và resource shrinking có thể giảm code/resources và kích thước download, nhưng chi phí khác nhau theo ứng dụng và phiên bản tools:

- Build time có thể tăng, nhất là lần build đầu hoặc optimizer mạnh.
- APK/AAB size có thể giảm, nhưng mức giảm phụ thuộc dependencies/resource.
- Runtime có thể nhanh hơn hoặc chậm hơn ở một số đường code, không suy từ size.
- Reflection/serialization compatibility phải được giữ.
- Mapping/symbol file cần quản lý theo version.
- Debugging phiên bản minified khó hơn một phần.

### Ví dụ bảng số **giả**, chỉ dùng học cách báo cáo

| Metric | A: không shrink | C: code + resource shrink | Cách hiểu |
| --- | ---: | ---: | --- |
| APK file size | 24,0 MB | 18,0 MB | Giảm 6 MB, **25% file size** |
| Cold startup median | 760 ms | 745 ms | Chênh 15 ms; cần nhiều runs và thiết bị thực |
| Home → N01 UI | 180 ms | 181 ms | Gần tương đương trong ví dụ |
| Room save success | 100/100 | 100/100 | Giữ tính đúng trong phạm vi test giả |
| Sync C01 ACK | 100/100 | 100/100 | Giữ nghiệp vụ trên fake backend |
| Deep-link smoke | Pass | Pass | Chỉ luồng đã thử |

**Các số này là minh họa tưởng tượng**, không phải số chạy trên dự án hoặc thiết bị. Với app thật cần đo lặp lại, so cùng hardware/build/data, tránh chỉ chọn một lần đo đẹp. Kích thước file APK không bằng download size của Play AAB splits.

### Đừng hy sinh UX hoặc security để giảm vài MB

Nếu C giảm size nhưng làm người dùng mất ghi chú khi offline hoặc mở deep link sai account, tối ưu **không đạt**. Nếu B/C làm một luồng runtime hiếm bị hỏng, cần thêm test thay vì bỏ luồng ra khỏi acceptance matrix.


## 35. Bài thực hành: bản minified phải giữ nguyên luồng N01

### Dữ kiện chung

Một ứng dụng Android dùng Kotlin/Compose, ViewModel/Flow, Room, WorkManager có tình huống sau:

| Dữ kiện | Giá trị minh họa |
| --- | --- |
| Account hiện tại | **A** |
| Account khác | **B** |
| Note đang chỉnh | **N01** |
| Tiêu đề ban đầu | “Kế hoạch tuần” |
| Tiêu đề sau sửa | “Kế hoạch tuần mới” |
| Local revision | **7 → 8** khi commit |
| Outbox | **C01**, owner A/N01, trạng thái PENDING |
| Mạng lúc lưu | **Offline** |
| Worker | `SyncNoteWorker` |
| HTTP khi reconnect | MockWebServer ACK C01 giả |
| Trạng thái UI khi offline save xong | **Đã lưu trên thiết bị / Chờ đồng bộ** |
| Khi được phép Synced | ACK C01 hợp lệ đã được commit vào Room |
| Build A | `minify=false`, `shrinkResources=false` |
| Build B | `minify=true`, `shrinkResources=false` |
| Build C | `minify=true`, `shrinkResources=true` |
| Kiểm thử | Tất cả build dùng cùng fixture/mock backend/đường thao tác |

**12 tình huống A–L sau đây độc lập**, mỗi câu quay lại dữ kiện chung, chỉ áp thay đổi riêng ghi trong câu đó. Đây là dữ liệu học tập, không phải production credentials hay kết quả test đã chạy.

### Câu A — kích thước giảm nhưng app crash

Build C nhỏ hơn A 25%, nhưng crash khi user mở N01. Có thể coi tối ưu thành công không? Những bằng chứng đầu tiên cần thu thập là gì?

### Câu B — phân biệt R8 với resource shrinking

Build A pass; build B fail trong lúc Gson đọc `NoteWireDto`; build C cũng fail. Nhánh nào đáng điều tra trước? Có nên thêm `tools:keep` cho drawable?

### Câu C — mất icon trạng thái

Build A và B hiển thị `ic_sync_pending`, nhưng C mất icon. Code dùng `getIdentifier("ic_sync_" + status, "drawable", ...)`. Hãy đề xuất bản sửa ít phụ thuộc build-tool heuristics nhất.

### Câu D — keep class toàn app

Một developer thêm `-keep class com.example.notebook.** { *; }` thì test pass. Có nên giữ rule đó không? Quy trình thu hẹp thế nào?

### Câu E — Worker lỗi chỉ khi upgrade

Cài mới build C thì sync ổn; nâng cấp từ app v1 có C01 pending sang v2 minified thì WorkManager không tìm được tên Worker đã lưu. Đâu là nguyên nhân có thể, và cần test nào?

### Câu F — JSON có giá trị mặc định sai

Build minified parse JSON thành `noteId=""` nhưng không crash. Tại sao chỉ assert HTTP 200 hoặc UI không crash là không đủ? Cần assertion nào?

### Câu G — minified QA có debug signing

Một QA APK có `isMinifyEnabled=true` và ký bằng debug key, chạy đúng trên emulator. Có thể kết luận AAB ký/được Play phân phối sẽ luôn đúng không?

### Câu H — mapping.txt bị dùng sai

Crash xảy ra ở `versionCode=105`, nhưng người debug dùng mapping của `versionCode=106` để Retrace. Vì sao kết quả có thể gây hiểu nhầm?

### Câu I — FileProvider authority

Bản QA có `applicationIdSuffix=".qa"`; app mở chia sẻ file thì báo `IllegalArgumentException` do không tìm được provider cho authority. Nên kiểm đâu trước khi đổ lỗi cho R8?

### Câu J — Room vẫn ghi được, outbox bị mất

Build C lưu title rev8 thành công, nhưng outbox C01 không tồn tại và UI tự báo “Đã đồng bộ”. Bản build có đạt luồng offline không? Cần test gì?

### Câu K — cảnh báo missing class

Build báo missing class do một thư viện optional. Một developer thêm `-dontwarn` không điều tra. Hãy nêu khi nào cách này nguy hiểm và quy trình đúng.

### Câu L — chạy benchmark

Build A 24 MB, C 18 MB trên máy giả. Một lần đo startup A 760ms, C 745ms. Có được kết luận C nhanh hơn 15ms trên toàn bộ Android devices không? Cần điều kiện nào?

## 36. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Không đạt.** Đo size không thay tính đúng. Thu crash stack, đúng variant/build, mapping để Retrace, tái hiện F04 trên fake N01; kiểm nguyên nhân trước khi thêm rule. |
| **B** | Ưu tiên **R8/serialization** vì B đã fail khi chưa shrink resource. Kiểm DTO/reflection/converter/consumer rules, không thêm resource keep không liên quan. |
| **C** | Thay `getIdentifier()` bằng `when(SyncState)` trả `R.drawable` tĩnh. Chỉ dùng `tools:keep` cho resource thật sự phải lookup động. |
| **D** | **Không nên giữ lâu dài.** Khoanh lớp/method gây lỗi, thử rule hẹp, chạy lại B/C, ghi lý do + regression test và so size. |
| **E** | Pending WorkSpec có thể chứa **tên class cũ**. Test nâng cấp giữ nguyên DB/work và signing identity; cần compatibility factory/migration/cancel-reschedule hoặc keep rules thích hợp. |
| **F** | Parse sai có thể làm ghi nhầm note dù không crash. Assert `noteId=N01`, revision 8, sync=PENDING và JSON encode PATCH đúng contract trên minified APK. |
| **G** | **Chưa.** QA debug-signing chưa đại diện release-like AAB, split resources, signing identity, dynamic feature hay Play delivery. Kiểm artifact cuối riêng. |
| **H** | Mapping khác build không ánh xạ đúng obfuscated symbols; Retrace có thể đưa ra tên/frame sai. Dùng mapping của **chính build 105**. |
| **I** | Kiểm merged manifest, authority dùng `applicationId`, FileProvider paths XML và source set. Đây có thể là lỗi variant/package, không phải code shrink. |
| **J** | **Không đạt.** Offline local note + outbox phải cùng transaction; không ACK thì chưa SYNCED. Test Room transaction và Worker/ACK state. |
| **K** | Nguy hiểm nếu runtime thực cần class đó. Kiểm stack/dependency/reflection/manifest, xác minh optional hoàn toàn không reachable rồi mới xét `-dontwarn` có giới hạn. |
| **L** | **Không.** Kích thước giảm **25% file size** trong bảng giả, không suy ra startup nhanh toàn hệ sinh thái. Phải repeated benchmark cùng thiết bị/compilation/fixture, báo median/p90/variation và đúng artifact. |

### Bài tập áp dụng

1. Tạo 3 biến thể A/B/C theo mục 7, không cấp production secrets.
2. Seed A/N01, B độc lập, outbox C01; dùng fake backend.
3. Chạy F01–F05 để kiểm launch, navigation và local save.
4. Thử resource lookup động rồi sửa bằng `R.drawable` mapping tĩnh.
5. Tạo JSON contract test Gson/Retrofit cả GET và PATCH trên variant minified.
6. Thêm một keep rule hẹp cho lớp được tạo qua reflection trong fixture, test với và không có rule.
7. Đọc mapping/report output, phân biệt artifact nào đang xét.
8. Tạo WorkManager pending job trên v1, nâng cấp v2 minified mà không clear data.
9. Kiểm FileProvider share với `.qa` applicationId suffix.
10. Đóng gói thử AAB, cài APK set theo thiết bị, kiểm icon/locale/route.
11. Ghi bảng kích thước và kiểm correctness trước khi so hiệu năng.
12. Viết báo cáo quyết định chấp nhận/chặn release dựa trên **đường chức năng** chứ không chỉ APK size.

**Tiêu chí đạt:** B/C bảo toàn đúng các bất biến của N01, outbox, session, network, UI, Worker và resources; có bằng chứng artifact mapping/size; không cần đọc/ghi dữ liệu người dùng thật.

## 37. Kiểm thử riêng resource lookup trên Android

Một instrumentation test ngắn giúp phát hiện drawable dynamic lookup bị mất trong artifact đã shrink:

```kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ResourceAvailabilityTest {

    @Test
    fun syncStatusDrawablesExistInPackagedApp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val expected = listOf(
            "ic_sync_pending",
            "ic_sync_sending",
            "ic_sync_done",
            "ic_sync_conflict"
        )

        expected.forEach { resourceName ->
            val resourceId = context.resources.getIdentifier(
                resourceName,
                "drawable",
                context.packageName
            )

            assertTrue(
                "Missing drawable: " + resourceName,
                resourceId != 0
            )
        }
    }
}
```

### Điều kiện để test có ý nghĩa

- Nó **phải chạy trên target APK đã bật resource shrinking** (hoặc một artifact tương đương). Chạy debug mặc định chưa chứng minh gì về shrinker.
- Tên resource trong `expected` phải khớp feature thật, không phải list tùy ý.
- `getIdentifier()` trong **test code** không nhất thiết giúp shrinker giữ resource trong target APK; nếu test APK tham chiếu qua manifest khác, cần kiểm packaging thực.
- Khi app đã đổi sang static mapping và một icon không còn cần nữa, test cần cập nhật theo contract mới thay vì giữ tài nguyên thừa.
- Test không xác minh hình ảnh đúng màu/kích thước; thêm screenshot/golden test hoặc visual review khi đây là yêu cầu UX.
- Với AAB split, chạy thêm kiểm thử trên cấu hình thiết bị/locale được phân phối thực.

### Kiểm Compose UI có semantic badge và icon

```kotlin
// Trong Compose instrumentation test sau khi fake Room emit:
composeRule.onNodeWithText("Chờ đồng bộ")
    .assertIsDisplayed()

// Sau fake ACK hợp lệ + Room commit:
composeRule.onNodeWithText("Đã đồng bộ")
    .assertIsDisplayed()
```

**Không dùng text assertion thay cho permission/privacy test**: token/owner/backend vẫn phải được kiểm ở Repository/Worker.

## 38. Bảng tra nhanh lỗi của bản minified

| Triệu chứng | Nghi vấn đầu tiên | Bước kiểm chứng |
| --- | --- | --- |
| Build R8 báo Missing class | Dependency hoặc optional integration | Phân tích thông báo/đường runtime, không `-dontwarn` bừa |
| `ClassNotFoundException` ở factory | String-based reflection/keep | Check class name, stack, consumer rules |
| `NoSuchMethodException` | Constructor/member bị đổi hoặc không public | Inspect reflection contract, keep member |
| JSON parse ra null/default sai | DTO/generic/annotation metadata | GET/PATCH roundtrip, DTO rules |
| Retrofit method annotation không được nhận | Consumer rules/metadata/variant | Stack + interface/dependency version |
| Hilt component không init | Codegen/DI graph/manifest config | Chạy B, inspect Application/merged manifest |
| Compose icon thiếu nhưng text đúng | Dynamic resource đã bị shrink | Compare B/C, APK resources, static references |
| String dịch thuật bị thiếu | Resource packaging/locale split | Test locale/AAB APK set |
| `getIdentifier()` trả 0 | Resource name không tồn tại/đã shrink | Static mapping hoặc tools:keep |
| Raw XML FileProvider missing | Resource path/manifest placeholder | Inspect authority, XML, split |
| Worker không khởi tạo sau update | WorkSpec lưu class name cũ | Install v1 → upgrade v2, inspect WorkerFactory |
| App crash ở pending notification | Intent/receiver/resource/permission | Check manifest, permission, navigation |
| Deep link vào sai màn | Route/serializer/manifest/app state | Test cold launch, logged-out/in |
| Room mở DB lỗi | Schema/migration/DI/generated code | Room test + stack trace |
| N01 mất khi offline | Transaction/outbox/merge bug | DB assertions, không quy ngay R8 |
| QA APK cài đè prod thất bại | Signing/package mismatch | Kiểm app ID/certificate |
| APK chạy, AAB cài split lỗi | Split/locale/dynamic feature | Test generated APK set |
| Stack trace chỉ a.b.c | Obfuscation | Retrace với mapping đúng build |
| File size giảm nhưng cold launch chậm | Optimizer không bảo đảm perf | Repeated macrobenchmark |
| Chỉ minifiedQA lỗi nhưng release-like pass | Variant/debug graph khác | Kiểm A/B/C và environment |

### Quy trình 6 câu hỏi trước khi sửa

1. Lỗi có **chỉ xảy ra khi R8 bật** không?
2. Nó có **chỉ xảy ra khi resource shrinking bật** không?
3. Dữ liệu/variant/manifest có thực sự giống nhau không?
4. Class/field/resource nào **thiếu hay đổi tên**, có bằng chứng cụ thể không?
5. Có thể **đổi lookup động thành static reference/codegen** trước khi keep không?
6. Regression test nào chứng minh sửa lỗi mà vẫn giữ lợi ích shrink?

## 39. Checklist nghiệm thu kỹ thuật

- [ ] Mục tiêu minify/resource shrink và các luồng F01–F16 đã được chốt.
- [ ] Có ít nhất một bản **release-like minified** để test, không chỉ debug.
- [ ] `isMinifyEnabled=true` đúng variant application.
- [ ] `isShrinkResources=true` đúng variant và được AGP hỗ trợ theo cấu hình.
- [ ] Dùng bộ rules mặc định tối ưu phù hợp phiên bản Gradle/AGP.
- [ ] Không thêm keep rule toàn ứng dụng chỉ để tắt crash.
- [ ] Mọi keep rule tùy chỉnh có lý do, phạm vi và regression test.
- [ ] Kiểm consumer rules của Retrofit/Gson/Room/Hilt/WorkManager trước khi thêm.
- [ ] Missing-class warnings được điều tra, không bị che bằng `-dontwarn` vô cớ.
- [ ] DTO/JSON parse và encode trên minified runtime đúng contract.
- [ ] Generic/reflection/annotations cần thiết được giữ bởi configuration hợp lệ.
- [ ] Hilt/DI/Service/Receiver/Provider khởi tạo đúng trong minified APK.
- [ ] Compose Home/Editor/StateFlow/Navigation hoạt động.
- [ ] Deep links và route restore theo đúng account/note.
- [ ] Local Room commit và outbox C01 cùng transaction.
- [ ] Offline save N01 chuyển rev7→rev8, PENDING; không báo Synced sớm.
- [ ] WorkManager/WorkerFactory khởi tạo đúng sau cold start và app update.
- [ ] Fake ACK mới làm Room SYNCED; lỗi 503 vẫn PENDING/retry.
- [ ] Response cũ không ghi đè local edit mới.
- [ ] A logout/B login không làm lộ hoặc ghi sai N01.
- [ ] Resources trong drawable/string/plurals/raw/fonts/theme được kiểm.
- [ ] Dynamic `getIdentifier()` có static mapping hoặc keep rule đã được test.
- [ ] Không giữ tài nguyên không còn cần bằng keep file thừa.
- [ ] Notification icon, action receiver và PendingIntent được kiểm.
- [ ] FileProvider authority và paths XML đúng applicationId của variant.
- [ ] Locales/density/ABI/resource splits trên AAB được kiểm theo target device.
- [ ] AndroidTest chạy trên APK đã shrink; không chỉ JVM tests.
- [ ] Mapping.txt được giữ chính xác theo version/build và có thể Retrace.
- [ ] Không đính kèm private signing keys/token trong CI artifacts.
- [ ] QA dùng khóa test, không dùng upload/app signing key production.
- [ ] Test upgrade cài v1 → v2, không clear DB/work giữa chừng.
- [ ] Kiểm cùng package/signing lineage cho luồng update có thật.
- [ ] AAB candidate và generated APK set được smoke-test khi áp dụng.
- [ ] Kích thước được ghi rõ là APK/AAB/downloading size, không trộn số.
- [ ] Có baseline và đối chiếu size với phiên bản tối ưu.
- [ ] Nếu nói hiệu năng cải thiện, có repeated benchmarks đúng điều kiện.
- [ ] Không nhầm code shrinking, resource shrinking và signing thành một công cụ.
- [ ] Không dùng obfuscation như thay thế bảo mật/token storage.
- [ ] Không gọi production backend hay dùng ghi chú người dùng thật trong QA.
- [ ] Release/publish có quy trình bảo vệ và không nằm trong untrusted PR job.
- [ ] Có test failure/rollback strategy nếu một luồng quan trọng bị hỏng.
- [ ] Kết luận chỉ dựa trên artifact và đường kiểm thực sự đã chạy.
- [ ] Không coi bước soạn Markdown STEP 4 là đã build/test hay Content QA STEP 6.

## 40. Ghi nhớ

- **R8 tối ưu/loại/đổi tên code; resource shrinker loại tài nguyên được xác định không cần; signing bảo đảm identity**, không công cụ nào thay công cụ kia.
- **Bật shrink ở đúng build type bằng Gradle**, rồi thực sự chạy **minified variant** để kiểm luồng, không chỉ debug.
- **Kiểm A/B/C** để tách rủi ro code shrinking và resource shrinking; giữ cùng fixture, variant environment và device.
- **Không chữa bằng `-keep class ** { *; }`**. Thu hẹp rules theo nguyên nhân, ưu tiên static references và codegen khi phù hợp.
- **Reflection, JSON serializers, generic metadata và Worker class names** là những điểm phải quan sát; lỗi có thể xuất hiện sau upgrade thay vì fresh install.
- **Drawable/getIdentifier động** có thể cần chuyển thành `R.drawable` tĩnh hoặc `tools:keep` chính xác.
- **Room, WorkManager và offline-first phải đúng cả dữ liệu**: N01 rev8/PENDING và C01 PENDING, chỉ ACK hợp lệ mới thành SYNCED.
- **UI Compose không crash chưa đủ**: kiểm đúng title, badge, deep link, notification, FileProvider và account scope.
- **AAB và Play splits cần test riêng**; APK QA debug-signed không thể đại diện mọi điều kiện release.
- **Mapping.txt phải khớp chính xác artifact** để Retrace crash obfuscated; bảo vệ mapping và tuyệt đối không để lộ private signing key.
- **Kích thước giảm không bảo đảm hiệu năng tăng**; muốn kết luận performance phải đo lặp trên thiết bị/điều kiện thích hợp.
- **Chỉ ký, chạy và phát hành qua workflow được ủy quyền**; tài liệu/code snippet không tự chứng minh một candidate đã được kiểm.
- **STEP 4 là bước viết nội dung**. Content QA chuyên môn, build test và release validation vẫn là công việc riêng.

### Tài liệu tham khảo

- [Android Developers — Shrink, obfuscate, and optimize your app](https://developer.android.com/build/shrink-code): cấu hình R8, code shrinking, resource shrinking và keep rules.
- [Android Developers — Build variants](https://developer.android.com/build/build-variants): build types, product flavors và variants.
- [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle): AAB và phân phối APK cho thiết bị.
- [Android Developers — Bundletool](https://developer.android.com/studio/command-line/bundletool): tạo và kiểm APK sets từ AAB.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): APK/AAB signing, upload key và Play App Signing.
- [Android Developers — Release preparation](https://developer.android.com/studio/publish/preparing): kiểm tra trước phát hành.
- [Android Developers — Testing Jetpack Compose](https://developer.android.com/develop/ui/compose/testing): UI assertions theo semantics.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO/Flow/transaction và migration.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): worker scheduling, persistence và constraints.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): TestDriver/worker testing.
- [Android Developers — App startup](https://developer.android.com/topic/libraries/app-startup): initializers và manifest/DI.
- [Android Developers — Sharing files securely](https://developer.android.com/training/secure-file-sharing): FileProvider, URI grants và XML paths.
- [Android Developers — Notifications](https://developer.android.com/develop/ui/views/notifications): notifications, icons và permission.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo hiệu năng trên release-like artifacts.
- [Android Developers — App security best practices](https://developer.android.com/privacy-and-security/security-best-practices): tài khoản, key và dữ liệu riêng tư.
