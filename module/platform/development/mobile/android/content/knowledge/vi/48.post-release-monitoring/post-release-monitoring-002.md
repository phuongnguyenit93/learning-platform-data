# Giải mã stack trace theo mapping đúng phiên bản

> **Học phần:** Theo dõi sau phát hành  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển Android bằng Kotlin và Jetpack Compose, ViewModel/StateFlow, Room, WorkManager, kiểm thử thiết bị, đo hiệu năng và phát hành qua Google Play.  
> **Trọng tâm:** tìm **đúng R8/ProGuard `mapping.txt` của APK/AAB đã gây lỗi** rồi dùng ReTrace giải mã tên class/method/line trong crash stack trace. Phân biệt Java/Kotlin mapping với native debug symbols, Google Play Console và Crashlytics, đồng thời bảo quản artifact trong CI.
>
> **Giới hạn:** tất cả package, versionCode, commit, hash và sự cố trong bài là **giả định**. Các lệnh là minh họa theo công cụ Android; không phải bằng chứng đã chạy trên một project cụ thể.

## 1. Tình huống: crash chỉ xuất hiện trên bản Play

Ứng dụng **Sổ Tay** dùng Compose hiển thị ghi chú, ViewModel/StateFlow điều phối state, Room lưu note/outbox, WorkManager đồng bộ khi có mạng.

Bản `0.9.8`, `versionCode=108`, application ID `com.example.sotay`, variant `prodRelease` được đưa lên Google Play và bật R8. Khi kết nối mạng trở lại, một số người dùng thấy crash:

```text
Fatal Exception: java.lang.IllegalStateException: Owner mismatch
    at a.b.c(SourceFile:41)
    at a.b.d(SourceFile:49)
    at a.c.a(SourceFile:16)
    at androidx.work.impl.utils.taskexecutor.b.run(SourceFile:...)
```

Tên `a.b.c` không xuất hiện trong source Kotlin. Một developer lấy mapping từ build `0.9.9` mới tạo, kết quả giải mã lại chỉ sang hàm Compose không liên quan.

**Nguyên tắc:** crash của artifact bản `108` cần **mapping được sinh trong chính build đã tạo artifact đó**. Không chọn mapping “gần đúng” hoặc rebuild từ source hôm nay rồi coi là tương đương.

## 2. Kết quả học tập

Sau bài, bạn có thể:

1. Giải thích stack trace, R8 shrinking/optimization/obfuscation và deobfuscation.
2. Đọc exception type, message, frames, `Caused by`, `Suppressed` và line numbers.
3. Nhận biết khi cần `mapping.txt`, khi nào ứng dụng không bị obfuscate.
4. Phân biệt mapping DEX/Kotlin/Java với NDK C/C++ symbolication.
5. Ghép đúng package, variant, versionCode, AAB/APK hash, mapping hash và commit.
6. Tránh nhầm build mới hoặc variant khác, dù versionName/short names giống nhau.
7. Sử dụng Android SDK `retrace` trên một stack trace text nguyên vẹn.
8. Hiểu giới hạn của retracing sau R8 inlining/class merging/line optimization.
9. Giải thích khác biệt của Kotlin coroutines, Compose synthetic frames, Room/WorkManager callbacks.
10. Nắm cách Google Play nhận mapping từ AAB và khi cần upload thủ công.
11. Nắm cách Firebase Crashlytics Gradle plugin tự upload mapping theo variant.
12. Xử lý Native/ANR/mixed traces đúng loại symbols.
13. Bảo quản mapping bất biến trong CI/CD để điều tra các bản cũ.
14. Tránh rò crash payload, token, note body và thông tin nội bộ khi chia sẻ evidence.
15. Thiết kế triage, hotfix/regression test và kiểm hiệu quả theo version/build.
16. Luyện các tình huống ghép sai mapping, mất mapping, crash A→B→A và timeout.
17. Biết phân biệt “retrace xong” với “đã xác định nguyên nhân lỗi”.
18. Viết release/incident report có nguồn chứng cứ rõ.

## 3. Stack trace chứa những gì?

Ví dụ đã giải mã, chỉ để minh họa:

```text
java.lang.IllegalStateException: Owner mismatch
    at com.example.sotay.sync.OutboxUploader.requireOwner(OutboxUploader.kt:88)
    at com.example.sotay.sync.OutboxUploader.sendPending(OutboxUploader.kt:114)
    at com.example.sotay.sync.SyncWorker.doWork(SyncWorker.kt:57)
Caused by: java.lang.IllegalArgumentException: Invalid account scope
    at com.example.sotay.data.OwnerValidator.validate(OwnerValidator.kt:32)
```

- **Exception type:** loại lỗi JVM/Kotlin như `IllegalStateException` hoặc `NullPointerException`.
- **Message:** thông điệp, có thể chứa dữ liệu nhạy cảm; không tự đưa vào issue public.
- **Frame:** class/method/file/line nếu metadata hiện diện.
- **`Caused by`:** exception bên trong; có thể quan trọng hơn wrapper ngoài.
- **`Suppressed`:** lỗi phụ liên quan, phải giữ khi đọc bản gốc.
- **Async boundaries:** WorkManager/coroutines có thể tách call stack qua thread/process.

**Stack snapshot không phải lịch sử đầy đủ.** Để phân tích sync offline cần thêm command ID, correlation ID, Room/outbox state, session/account generation và backend ACK.

## 4. Vì sao release có `a.b.c` thay vì tên Kotlin?

R8 có thể:

- **Shrink:** loại bỏ mã không còn reachable.
- **Optimize:** inline methods, merge classes, đổi control flow.
- **Obfuscate:** rút gọn tên class/method/field.
- **Remap line/source metadata:** ánh xạ lại thông tin phục vụ retracing.

```kotlin
package com.example.sotay.sync

class OutboxUploader {
    fun requireOwner(expected: String, actual: String) {
        check(expected == actual) { "Owner mismatch" }
    }
}
```

Một bản build R8 có thể biểu diễn frame từ method trên thành `a.b.c(SourceFile:41)`. Các tên/line chỉ mang tính mô phỏng.

**Không phải mọi release đều obfuscate**: có thể `isMinifyEnabled=false`, rules giữ tên, hoặc trace đã qua bước retrace của công cụ. Xác minh cấu hình/release artifact trước khi chạy thêm công cụ.

## 5. `mapping.txt` thực chất chứa gì?

Mapping tương thích ReTrace mô tả quan hệ từ tên source Java/Kotlin sang tên sau obfuscation, có thể kèm method/line ranges và R8 metadata. Ví dụ **đã giản lược để học**:

```text
com.example.sotay.sync.OutboxUploader -> a.b:
    41:41:void requireOwner(java.lang.String,java.lang.String):88:88 -> c
    49:49:void sendPending():114:114 -> d
com.example.sotay.sync.SyncWorker -> a.c:
    16:16:java.lang.Object doWork(kotlin.coroutines.Continuation):57:57 -> a
```

Mapping thật có thể có `#` metadata, dải dòng phức tạp, inlined method information và các trường phụ trợ. **Không tự tay viết hoặc sửa mapping sản phẩm thật**: phải lưu nguyên vẹn bản R8 đã sinh.

| Artifact | Phục vụ | Không thay thế |
|---|---|---|
| `mapping.txt` | Giải mã Java/Kotlin obfuscated DEX frames. | Native C/C++ symbol file. |
| Unstripped `.so`/native debug symbols | Khôi phục native function/file/line theo ABI/build ID. | R8 mapping. |
| Git source commit | Xem source logic đúng thời điểm crash. | Mapping đúng bytes của artifact. |
| APK/AAB | Mã/resource/manifest được phát hành. | Dữ liệu retrace nếu mapping không được lưu. |

## 6. Mapping nằm ở đâu trong build output?

Thông thường, nếu R8 tạo mapping cho app module và variant release:

```text
app/build/outputs/mapping/release/mapping.txt
```

Với flavor `prodRelease`:

```text
app/build/outputs/mapping/prodRelease/mapping.txt
```

Đường dẫn thực phụ thuộc AGP/plugin/module/variant. **Lưu ý quan trọng trong tài liệu Android:** file mapping tại `build/outputs` có thể **bị ghi đè khi build lại**. Phải archive khi đóng gói release, không để mapping của phiên bản cũ chỉ còn trong workspace CI tạm.

Nếu build không R8 obfuscate thì có thể không có mapping phù hợp; đừng “chữa” bằng mapping của một bản khác.

## 7. Khóa nhận diện mapping: nhiều hơn versionName

```text
applicationId
versionCode
versionName (để đọc, không phải khóa duy nhất)
build variant/flavor
AAB/APK artifact SHA-256
mapping.txt SHA-256
source commit SHA
AGP/R8/Kotlin toolchain versions
CI run/build ID
release track/distribution channel
```

| Trường | Giá trị | Bẫy |
|---|---|---|
| `applicationId` | Phân biệt app Play và app debug/test. | `.debug` là package khác. |
| `versionCode` | Chọn bản phát hành được report. | Local builds có thể tái sử dụng code. |
| `versionName` | Đọc dễ cho QA. | Có thể trùng/lặp qua nhiều build. |
| `variant` | Chọn rules/dependencies đúng. | `stagingRelease` khác `prodRelease`. |
| `artifact hash` | Đối chiếu bytes artifact đã release. | Rebuild có thể tạo bytes khác. |
| `mapping hash` | Đảm bảo mapping không bị thay/mất. | Hash phải liên kết release manifest đáng tin. |
| `commit SHA` | Mở source đúng revision. | Source giống không bảo đảm mapping giống. |
| `CI run ID` | Truy provenance/toolchain. | Không thay hash/cert/versionCode. |

**VersionCode là đầu mối lọc, không phải bằng chứng duy nhất để chọn mapping.**

## 8. Tại sao rebuild cùng versionCode vẫn nguy hiểm?

Tình huống:

```text
Release A:
  source commit C108
  R8 toolchain T1 + dependency graph D1
  artifact hash H108
  mapping hash M108

Developer rebuild:
  source commit C108
  R8 toolchain T2 hoặc dependency D2
  artifact hash H108b
  mapping hash M108b
```

Kể cả source không đổi, Gradle/AGP/R8/Kotlin/rules/generation/flags/dependencies có thể thay đổi output. Tên rút gọn `a.b.c` trong M108b có thể mô tả **một method khác**.

Không chạy Gradle hôm nay nhằm “tái sinh mapping đúng bản 108” rồi tự nhận đó là bản gốc. Nếu M108 thật sự mất, báo thiếu mapping và điều tra bằng evidence khác, không lấp chỗ trống bằng đoán.

## 9. Bộ fixture xuyên suốt bài

```text
App:           com.example.sotay
Version name:  0.9.8
Version code:  108
Variant:       prodRelease
Channel:       Google Play
Commit:        C108  (ký hiệu)
AAB hash:      H108  (ký hiệu)
Mapping hash:  M108  (ký hiệu)
Account A:     A/N01, pending command R1, correlation C1
Account B:     B/N01, cùng noteId nhưng owner khác
Crash:         a.b.c(SourceFile:41)
```

Bản tiếp theo:

```text
0.9.9 / versionCode 109 / mapping M109
Có thể có a.b.c, nhưng ánh xạ chưa chắc giống M108.
```

`H108`/`M108` không phải SHA-256 thật. Trong vận hành cần hash hex từ công cụ kiểm file.

## 10. Quy trình chọn mapping đúng

```mermaid
flowchart TD
    A["Nhận crash/ANR obfuscated"] --> B["Xác định app ID, versionCode, track"]
    B --> C["Truy chính artifact AAB/APK phát hành"]
    C --> D{"Có build record + artifact hash?"}
    D -->|Có| E["Đối chiếu mapping hash và variant"]
    D -->|Chưa| F["Tìm Play/CI provenance, chưa đoán"]
    F --> E
    E --> G{"Có mapping gốc đáng tin?"}
    G -->|Có| H["Chạy ReTrace / xem dashboard đã retrace"]
    G -->|Không| I["BLOCKED: không dùng mapping build khác"]
    H --> J["Đọc Caused by, candidate frames, coroutine"]
    J --> K["Đối chiếu source C108 + Room/server logs"]
    K --> L["Regression test và fix trên release-like"]
```

Một stack “nhìn dễ hiểu” sau retrace **không chứng minh mapping đúng** nếu provenance sai.

## 11. Giữ nguyên stack trace trước khi xử lý

```text
java.lang.IllegalStateException: Owner mismatch
    at a.b.c(SourceFile:41)
    at a.b.d(SourceFile:49)
    at a.c.a(SourceFile:16)
Caused by: java.lang.IllegalArgumentException: Invalid account scope
    at a.d.b(SourceFile:22)
    ... 3 more
```

Nguyên tắc:

1. Giữ **exception header** và các dòng `at`, `Caused by`, `Suppressed`, `... N more`; đừng chỉ chụp frame đầu.
2. Không đổi line numbers/tên class cho đẹp trước khi truy mapping.
3. Lấy text trace từ nguồn được phép; screenshot có thể không đủ.
4. Nếu message chứa email/note/token, **redact nội dung nhạy cảm** trong bản chia sẻ; giữ cấu trúc frame cần cho ReTrace.
5. Ghi nguồn: Play Console, Crashlytics, Logcat, test run, thời điểm UTC.
6. Truy build version/OS/device/ABI qua metadata đã có quyền truy cập; không tự phát tán dữ liệu user.

## 12. Release/incident record cần có dữ liệu gì?

```yaml
incident:
  id: "INC-108-CRASH-01"
  applicationId: "com.example.sotay"
  versionCode: 108
  versionName: "0.9.8"
  distribution: "Google Play"
  variant: "prodRelease"  # Kiểm từ CI/manifest
  artifactSha256: "<actual-value>"
  mappingSha256: "<actual-value>"
  commitSha: "<actual-value>"
  crashSource: "Play Console"
  sampleTimeUtc: "<timestamp>"
```

Không in private API keys hoặc full note body. Nếu dữ liệu artifact/mapping không có, ghi `UNKNOWN`/`BLOCKED`, không điền giá trị suy đoán từ một file mới nhất trong local workspace.

## 13. Kiểm hash artifact và mapping

Linux/macOS:

```bash
sha256sum app-release.aab
sha256sum mapping.txt
```

Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "app-release.aab"
Get-FileHash -Algorithm SHA256 -LiteralPath "mapping.txt"
```

Hash AAB và hash mapping là **hai hash khác nhau**; mỗi cái được so với trường tương ứng ở release manifest.

Một kho lưu trữ nội bộ có thể dùng:

```text
release-artifacts/
  com.example.sotay/
    108/
      prodRelease/
        app-release.aab
        mapping.txt
        manifest.json
```

Đây là **cấu trúc tham khảo**, không phải file cần tạo trong nhiệm vụ viết bài. Kho mapping có ACL, immutable object versioning, retention đủ để điều tra các bản còn lưu hành; không public mapping trên website vô kiểm soát.

## 14. R8 ReTrace: cú pháp chính thức

Android SDK Command-line Tools cung cấp công cụ `retrace` (khi cài phiên bản có hỗ trợ). Cú pháp:

```text
retrace <path-to-mapping-file> [path-to-stack-trace-file] [options]
```

Bash:

```bash
"$ANDROID_HOME/cmdline-tools/latest/bin/retrace" "mapping.txt" "incident-108.txt"
```

Windows PowerShell (một dòng, tùy cách SDK cài executable):

```powershell
& "$env:ANDROID_HOME\cmdline-tools\latest\bin\retrace.bat" "mapping.txt" "incident-108.txt"
```

Nếu tool không có, cài/kiểm Android SDK Command-line Tools bằng SDK Manager; không chạy R8/Gradle build để “tạo lại” mapping.

Nguồn: [Android Developers — R8 retrace](https://developer.android.com/tools/retrace).

## 15. Kết quả retrace mẫu và cách đọc

Nếu dùng **M108 đúng artifact** với stack và mapping đơn giản ở mục 5, kết quả **có thể** giống:

```text
java.lang.IllegalStateException: Owner mismatch
    at com.example.sotay.sync.OutboxUploader.requireOwner(OutboxUploader.kt:88)
    at com.example.sotay.sync.OutboxUploader.sendPending(OutboxUploader.kt:114)
    at com.example.sotay.sync.SyncWorker.doWork(SyncWorker.kt:57)
```

Tên source file/line thực tế phụ thuộc R8 metadata, keep rules và input; đây là **giả lập để học**, không phải output đã được tool chạy.

Sau retrace:

- Mở **source đúng commit C108**.
- Kiểm hàm owner validation, outbox command R1 và session generation A→B→A.
- Xem `Caused by`/frames sâu, biết top frame có thể chỉ là lớp wrapper.
- Thu Room transaction/HTTP response/server idempotency evidence.
- Viết deterministic test, fix, kiểm lại build release-like obfuscated.
- Không tuyên bố đã tìm root cause chỉ vì tên hàm được phục hồi.

## 16. Nhầm mapping vẫn có thể tạo tên nhìn hợp lý

Ví dụ:

```text
Stack thực versionCode 108:
    at a.b.c(SourceFile:41)

M108: a.b.c → OutboxUploader.requireOwner
M109: a.b.c → NotesListAdapter.bind

Dùng M109 → kết luận crash UI Compose.
Dùng M108 → truy về owner mismatch trong sync.
```

Đây là ví dụ giả định. Cơ chế sai là **ánh xạ short name của một binary vào từ điển của binary khác**.

Một kết quả có tên class Kotlin quen thuộc **không** chứng minh bạn chọn đúng file; cần manifest/hash/variant và sanity-check source.

## 17. Ba cấp giải mã: class, method và line

| Dữ liệu runtime | Mapping có thể phục hồi | Giới hạn |
|---|---|---|
| `a.b` | Tên class nguồn. | R8 có thể merge nhiều classes. |
| `c` | Tên/method signature. | Inline/overload gây ambiguity. |
| `SourceFile:41` | Filename/line number nếu metadata đủ. | Có thể thiếu hoặc biến đổi sau optimize. |
| Exception message | Không thuộc trách nhiệm chính của mapping. | Có thể đã redact vì privacy. |
| Native `libfoo.so+PC` | **Không** dùng R8; cần NDK symbols. | ABI/build ID phải trùng. |
| Coroutine/WorkManager boundary | Frame Java/Kotlin được deobfuscate. | Không khôi phục đầy đủ lịch sử async. |

**Một file mapping không biến crash text thành lịch sử phân tán đầy đủ**.

## 18. Inlining và class merging có thể tạo nhiều candidate frames

R8 có thể inline:

```text
NotesRepository.save()
  → ScopeValidator.requireAccount()
  → OutboxDao.insert()
```

Khi release tối ưu, một runtime frame có thể đại diện cho nhiều vị trí source. Retrace cố phục hồi thông tin từ mapping nhưng có thể hiển thị một chuỗi inlined frames hoặc nhiều khả năng.

**Không loại bỏ candidate “trông ít hợp lý” chỉ vì muốn có một stack sạch**. Cần source commit, test và nghiệp vụ để khoanh vùng; class merging/line remapping không nhất thiết 1–1.

## 19. Kotlin coroutines/suspend làm stack khác code source

Ví dụ repository:

```kotlin
class SyncRepository(
    private val api: SyncApi
) {
    suspend fun sendPending(command: OutboxCommand): ServerAck =
        api.upload(
            commandId = command.commandId,
            ownerId = command.ownerId
        )
}
```

Stack có thể chứa `BaseContinuationImpl.resumeWith`, `DispatchedTask.run` và generated continuation/synthetic class. Retrace phục hồi tên source khi đủ mapping nhưng **không thể tạo lại mọi call-site trước và sau suspend**.

Các khuyến nghị:

- Xem original exception và `Caused by`.
- Dùng `commandId`/`correlationId` bền ở Room outbox để nối các attempts/process.
- Không suy thứ tự HTTP/Room hoàn toàn từ stack snapshot.
- Không log nội dung ghi chú hoặc token chỉ để bổ sung context.
- WorkManager run ID không được nhầm với outbox logical command ID.

## 20. Compose, lambda và generated code

Compose có thể sinh synthetic functions/lambdas, runtime stack chứa các tên như `ComposableLambdaImpl.invoke` hay `ComposerImpl`.

- Một frame `NotesScreen` không tự chứng minh UI là root cause; có thể là callback Save từ Compose dẫn sang Room/WorkManager.
- R8 mapping có thể phục hồi class/method app nhưng không khôi phục đầy đủ lifecycle/recomposition history.
- Reproduce cùng use case trên build **release-like đã minify**.
- Nếu Android Studio Logcat đã tự retrace, tránh hiểu stack đang hiển thị là raw obfuscated input.
- Ghi toolchain/version vì hỗ trợ filename/line retracing có cải thiện qua các đời AGP/R8.

## 21. Google Play Console: lúc nào tự có mapping?

Google Play hỗ trợ giải mã crash/ANR cho ứng dụng obfuscated. Theo [Play Console Help — Deobfuscate or symbolicate crash stack traces](https://support.google.com/googleplay/android-developer/answer/9848633):

- Với **Android App Bundle** được build bằng **AGP 4.1 trở lên** theo điều kiện nêu trong hướng dẫn, Google Play **có thể tự lấy deobfuscation file từ bundle**; nhà phát triển không cần upload một `mapping.txt` riêng trong luồng hỗ trợ đó.
- Với **APK upload** hoặc build system/điều kiện không đáp ứng cơ chế tự động, cần **upload mapping tương ứng với từng app version**.
- Việc Play tự lấy mapping **không miễn kiểm tra**: vào đúng App bundle explorer/version và xem crash được deobfuscate trong Android vitals.
- Việc upload mapping sai có thể dẫn đến trace không đúng hoặc tiếp tục bị obfuscate; phải sửa đúng version/file.

**Không viết “Play luôn tự tải mapping trong mọi app”**: hành vi phụ thuộc cách đóng gói, phiên bản công cụ và nguồn crash. Với Firebase Crashlytics, quy trình upload mapping là **riêng** và cần kiểm độc lập.

## 22. Nơi kiểm deobfuscation trong Play Console

Quy trình theo tài liệu Play Console hiện hành (nhãn UI có thể thay đổi):

```text
Play Console → Select app
  → Test and release → App bundle explorer
  → Chọn đúng artifact/version trong selector
  → Downloads → Assets
  → Deobfuscation file / Mapping file / Debug symbols
```

Nếu phiên bản phải upload thủ công, dùng mục upload mapping/symbols ở đúng artifact. **Không upload `M109` vào versionCode 108**. Nếu lỡ chọn nhầm, làm theo hướng dẫn Play để xóa file deobfuscation sai và upload file đúng; ghi lại incident change.

Để xem stack:

```text
Play Console → Monitor and improve
  → Android vitals → Crashes & ANRs
  → Chọn issue → Stack traces
```

**Quan trọng:** hướng dẫn Play nêu rằng **sau khi bổ sung mapping**, chỉ các crash/ANR **phát sinh sau đó** cho phiên bản tương ứng được deobfuscate trên Console. Những sự cố **trước thời điểm upload** không nhất thiết tự được xử lý lại trên dashboard. Nếu có raw stack cũ, vẫn có thể **ReTrace offline** bằng mapping đúng.

## 23. Tại sao phải kiểm versionCode thay vì chỉ màn Crashes & ANRs?

Một nhóm crash có thể gom nhiều phiên bản:

```text
Issue "IllegalStateException" grouped across:
  0.9.7 / versionCode 107
  0.9.8 / versionCode 108
  0.9.9 / versionCode 109
```

Nếu UI mặc định đang hiển thị crash mới nhất của 109, developer có thể kết luận 108 đã được fix dù dữ liệu 108 còn bất thường.

Khi xử lý:

1. Lọc **app version/versionCode** theo metadata nguồn.
2. Ghi đường phân phối (internal, closed, production) nếu có.
3. Tách số event và số người dùng/thiết bị bị ảnh hưởng.
4. Đọc **từng representative stack đã retrace với mapping đúng bản đó**.
5. Nếu nhóm issue sau retrace thay đổi, đừng coi việc số nhóm giảm đồng nghĩa số crash giảm.
6. Theo dõi fix rate trên 109 nhưng tiếp tục quan sát người dùng chưa cập nhật ở 108.

**Issue grouping là cơ chế của công cụ, không phải định danh bug nghiệp vụ tuyệt đối**.

## 24. Firebase Crashlytics: cơ chế mapping là pipeline riêng

Theo [Firebase Crashlytics — Get readable crash reports (Android)](https://firebase.google.com/docs/crashlytics/android/get-deobfuscated-reports), khi tích hợp **Firebase Crashlytics Gradle plugin** đúng và app dùng R8/ProGuard-compatible mapping:

- Plugin có thể **phát hiện obfuscation và tự upload mapping** khi build variant tương ứng.
- Crashlytics server dùng mapping để hiển thị tên class/method/line dễ đọc.
- Nếu tắt mapping upload cho một variant, crash từ variant đó có thể xuất hiện **obfuscated** trong Crashlytics.
- Phải kiểm plugin version, project/app registration, variant/release build task, network/credentials và kết quả upload; **đừng suy “Gradle SUCCESS” = mapping chắc đã có trên Crashlytics**.
- Crashlytics và Play Console là **hai nơi thu báo cáo riêng**; mapping có ở một bên không chứng minh bên còn lại đã nhận.

Nếu app **không tích hợp Crashlytics**, đừng viết như thể dịch vụ này tự tồn tại. Bạn vẫn có thể dùng Play Console và ReTrace offline.

## 25. Cấu hình Crashlytics upload theo variant

Một ví dụ **mang tính hướng dẫn**, dựa trên kiểu extension hiện được mô tả trong tài liệu Firebase (cần kiểm plugin/AGP version và áp plugin thật):

```kotlin
import com.google.firebase.crashlytics.buildtools.gradle.CrashlyticsExtension

android {
    buildTypes {
        getByName("debug") {
            configure<CrashlyticsExtension> {
                mappingFileUploadEnabled = false
            }
        }
        getByName("release") {
            configure<CrashlyticsExtension> {
                mappingFileUploadEnabled = true
            }
        }
    }
}
```

**Đoạn này không phải `build.gradle.kts` đầy đủ**; cần có Firebase/Crashlytics plugins và cú pháp DSL tương thích phiên bản cụ thể. Nếu có flavor `prodRelease`/`stagingRelease`, kiểm extension của **đúng variant** thay vì mặc định root `release`.

**Cảnh báo:** tắt upload cho release làm mất khả năng deobfuscate trong Crashlytics, dù Play Console có thể vẫn có mapping từ AAB. Ngược lại, upload vào Crashlytics không tự cung cấp mapping cho một dashboard third-party khác.

## 26. Giữ thông tin source line phù hợp cho crash reports

Firebase hướng dẫn ProGuard/DexGuard configurations có thể cần:

```pro
-keepattributes SourceFile,LineNumberTable
```

Chúng phục vụ việc giữ source file/line info cần thiết cho report; chi tiết phụ thuộc R8/AGP và toolchain hiện hành.

**Không khuyên thêm `-keep class *` hoặc tắt R8 toàn cục chỉ để thấy tên đẹp hơn.** Làm vậy thay đổi kích thước, tốc độ và hành vi release; có thể che bug R8 keep rules. Tốt hơn là giữ tối ưu hóa và **lưu mapping** đúng bản, bổ sung keep rules có căn cứ cho reflection/serialization nếu thực sự có lỗi runtime.

**Không khẳng định `-keepattributes` có thể phục hồi những metadata chưa từng được tạo** hoặc lấp mapping đã bị mất; nó chỉ là một phần cấu hình tạo build.

## 27. Lỗi “Crashlytics đã bật nhưng vẫn thấy a.b.c”

Checklist theo thứ tự:

1. Xác minh crash thuộc **đúng Firebase app/project** (application ID/config).
2. Xem **versionCode/variant** của event, không chỉ tên release.
3. Kiểm R8 minify/obfuscation có bật ở build đó không.
4. Kiểm plugin Crashlytics có được áp vào module tạo release không.
5. Kiểm mapping upload có bị disabled do build type/flavor/CI flags.
6. Kiểm build log có task upload/mapping file, lỗi network/quyền/SDK config.
7. Đối chiếu archive `mapping.txt` của artifact với manifest hash.
8. Kiểm release build thật được phát có đúng commit/variant đã upload mapping.
9. Nếu chỉ vài frames không giải mã, xét third-party already-obfuscated code hoặc mapping thiếu.
10. Khi hệ thống không tự giải mã được, dùng **offline ReTrace** của cùng mapping để xác định vấn đề nằm ở file hay ở đường upload.

**Không ép crash production để “xem mapping có hoạt động không”**. Dùng app/test track và test exception có kiểm soát, không làm crash người dùng thật.

## 28. Play Console và Crashlytics có thể hiển thị nhóm lỗi khác nhau

Các nguồn có thể khác nhau về:

- Cách thu report/consent/SDK versions.
- Điều kiện gửi sau khi process crash hoặc khi app được mở lại.
- ANR detection/time window và thiết bị hỗ trợ.
- Sampling, retention, delay trong pipeline.
- Cách nhóm issue/signature và cách retrace.
- Version/OS filters và số event vs số affected users.

Firebase documentation ghi nhận **ANR counts giữa Crashlytics và Play Console có thể khác** do cách thu và thời điểm gửi; không cần kết luận một công cụ sai chỉ vì con số không bằng nhau.

**Đối chiếu các tập dữ liệu cùng phạm vi/định nghĩa**, không cố buộc p95 hoặc crash rate ở hai dịch vụ phải trùng tuyệt đối.

## 29. ANR có stack trace không?

ANR (*Application Not Responding*) không nhất thiết là một Java exception. Báo cáo ANR có thể bao gồm thread stacks, thời gian block main thread, binder, lock, disk I/O hoặc thông tin hệ thống.

- Khi có obfuscated app frames, mapping đúng có thể giúp đọc class/method.
- Khi Android/Play không thu được stack, **không có gì để ReTrace**; cần tái hiện bằng traces/StrictMode/Perfetto và logs.
- Một ANR do main thread chờ database/network có thể liên quan Room Flow, WorkManager contention hoặc synchronous binder.
- Dùng mapping là bước **đọc stack**, còn chẩn đoán block cần **thread timeline**.
- Không biến ANR thành crash type `IllegalStateException` nếu report không có exception đó.

Nếu sau upload mapping trong Play chỉ các ANR mới được hiển thị deobfuscated, xử lý offline raw ANR cũ (khi có dữ liệu) vẫn là hướng khác.

## 30. Native crash: R8 mapping không giải mã `libfoo.so+0x...`

Một native tombstone thường có dạng:

```text
signal 11 (SIGSEGV), code 1 (SEGV_MAPERR)
backtrace:
  #00 pc 0000000000012abc  /data/app/.../lib/arm64/libnotescodec.so
  #01 pc 000000000000f123  /data/app/.../lib/arm64/libnotescodec.so
```

Cần **native symbolication**, thường dùng NDK `ndk-stack` với unstripped native libraries hoặc công cụ symbolizer phù hợp, không dùng Java/Kotlin `mapping.txt`.

```bash
ndk-stack -sym "<unstripped-libs-directory>" -dump "native-tombstone.txt"
```

Đây là ví dụ lệnh; tên/đường dẫn unstripped symbols phải lấy từ **chính NDK build/ABI/build ID** tương ứng.

**Điều kiện:** nếu app có Kotlin + JNI/native SDK, có thể cần **cả mapping R8 và native symbols**. Không gộp hai file làm một hoặc đưa `mapping.txt` vào `ndk-stack`.

## 31. Sinh native debug symbols cho Google Play khi có native code

Với ứng dụng có C/C++ code/NDK, Android Gradle Plugin hỗ trợ cấu hình mức symbols, ví dụ:

```kotlin
android {
    defaultConfig {
        ndk {
            debugSymbolLevel = "FULL"
        }
    }
}
```

Tùy Android Gradle Plugin, lựa chọn thường có `FULL` hoặc `SYMBOL_TABLE`. `FULL` thường giữ được nhiều thông tin hơn như file/line, đổi lại dung lượng symbols lớn hơn. **Không thêm cấu hình này vào một app Kotlin không có nhu cầu native** chỉ vì có crash stack Java.

Khi build APK, output thường có dạng:

```text
app/build/outputs/native-debug-symbols/release/native-debug-symbols.zip
```

Với AAB/AGP hỗ trợ, Play có thể lấy symbols được đóng gói; kiểm App bundle explorer/Play Console theo bản release. **Native symbols không phải R8 mapping**; hai artifact phải được lưu theo build/ABI riêng.

Tham khảo [Play Console — Symbolicate native crashes](https://support.google.com/googleplay/android-developer/answer/9848633).

## 32. Build ID và ABI: hai native `.so` khác nhau không dùng chung symbols

Ví dụ:

```text
Device X: arm64-v8a
  libnotescodec.so Build ID = N108-arm64

Device Y: armeabi-v7a
  libnotescodec.so Build ID = N108-armv7
```

Cùng tên library/versionCode **không chứng minh** binary code/layout giống nhau giữa ABI hoặc rebuild. Symbol lookup phải theo đúng:

```text
(package, versionCode, nativeLibName, ABI, native Build ID / binary hash)
```

Khi thấy native offset `pc 0x12abc`, không lấy unstripped `.so` của bản 109/ABI khác rồi kết luận hàm crash. Một offset có thể trỏ tới vị trí hoàn toàn khác.

**R8 `mapping.txt` không giải mã được native PC** dù cả hai thuộc cùng app Sổ Tay.

## 33. Crash mixed Java/Kotlin + JNI/native: tách đường xử lý

Một sự cố có thể đi qua cả:

```text
Compose callback
  → Kotlin repository
    → JNI native codec
      → SIGSEGV
```

Trong incident record:

- Dùng `M108` cho **Kotlin/Java `at a.b.c` frames** nếu có.
- Dùng `N108-arm64` symbols cho **`libnotescodec.so` PC/Build ID**.
- Đối chiếu thời điểm và call context; thread stacks có thể khác nhau.
- Kiểm generated JNI bindings, native memory lifetime, callback thread và input validation.
- Không dựa vào retraced Kotlin frame để nói chính xác dòng C++ crash nếu native symbols chưa khớp.

Một native fatal signal không tự có thông điệp exception Java; tránh “bịa” cause từ tên `sendPending`.

## 34. Dải ngày và release track: không lấy crash bản cũ áp cho build mới

Ví dụ tình huống theo lịch:

```text
2026-12-01: Production 108 được rollout 20%.
2026-12-03: Internal 109 đã build, mapping M109 xuất hiện trong CI.
2026-12-04: Production user 108 gặp crash a.b.c.
2026-12-05: Developer tải M109 vì "mapping mới nhất".
```

Thời gian crash mới hơn **không có nghĩa version mới hơn**: user có thể chưa update, staged rollout chưa hoàn tất, hoặc chạy trên thiết bị không đủ điều kiện update.

Cách xử lý:

1. Lấy versionCode/report metadata tại **thời điểm crash của client**.
2. Truy mapping từ release record của bản **108**, không theo ngày file tạo.
3. Ghi người dùng/thiết bị/OS đang ở bản nào.
4. Theo dõi hotfix 109 riêng và xác minh lỗi không còn.
5. Nếu nhiều users còn 108, cân nhắc giảm rollout/đẩy fix theo policy, không tự kết luận sự cố đã hết.

## 35. ReTrace kết quả cũ vs Play Console nhận mapping muộn

Một mốc thời gian khác:

```text
T0: 108 phát hành, mapping M108 có trong secure archive.
T1: User gặp crash; Play Console hiện a.b.c.
T2: Team nhận ra mapping chưa có ở console.
T3: Team upload M108 vào artifact 108.
T4: Crash mới được deobfuscate trên Play.
```

Theo hướng dẫn Play, **crashes và ANRs xảy ra trước khi upload mapping không tự được deobfuscate lại** trên Console theo cách hiển thị đã mô tả. Vì vậy:

- Tải raw obfuscated stack từ incident T1 (nếu có).
- Dùng `retrace M108 raw-stack-T1.txt` offline.
- Không upload M109 chỉ để thấy frame cũ đọc được.
- Giữ bản kết quả offline và ghi provenance trong incident record.
- Sau upload, chờ dữ liệu mới; **không tạo fake crash trong production** để “kích” công cụ.

## 36. Khi truy mapping từ AAB có gì cần biết?

Một AAB do AGP hỗ trợ có thể chứa deobfuscation metadata phục vụ Play. Tuy nhiên:

- Không có nghĩa mọi APK sideload ngoài Play có cùng đường auto deobfuscation.
- Crashlytics upload mapping có đường riêng.
- CI vẫn nên **lưu mapping.txt riêng cùng release record**, vì điều tra offline/third-party dashboard có thể cần.
- File mapping trong `app/build/outputs/mapping/...` có thể bị overwrite sau build mới dù AAB cũ còn trong Play.
- Một AAB có nhiều module/dynamic features cần kiểm mapping coverage và variant config của **toàn app**.
- `applicationId` + versionCode + artifact SHA không phải tên file `app-release.aab` duy nhất: nhiều artifacts được gọi cùng tên theo build.

**Không giải mã bằng mapping của universal APK tự build lại** nếu nó không tương ứng với binary đã được Play phát hành.

## 37. CI/CD: map file là release artifact phải lưu cùng binary

Một release pipeline hợp lý:

```mermaid
flowchart TD
    A["Trusted source SHA"] --> B["Pinned Gradle/AGP/R8 + release variant"]
    B --> C["Build minified signed AAB"]
    C --> D["Generate mapping.txt"]
    D --> E["Compute AAB/mapping SHA-256"]
    E --> F["Store immutable release manifest + mapping"]
    F --> G["Upload AAB to Play test/production track"]
    G --> H["Check Play deobfuscation asset"]
    F --> I["Crashlytics mapping upload where configured"]
    H --> J["Release QA gate"]
    I --> J
    J --> K["Monitor crashes/ANRs per version"]
```

**Quan trọng:** một release build có thể sinh AAB và mapping trong cùng task graph; sơ đồ là quan hệ trách nhiệm, không bắt buộc thao tác chạy đúng tuần tự cơ học từng ô.

- Không đánh dấu success chỉ vì AAB upload xong nếu **mapping bị mất** khi app minify.
- Không ghi mapping vào public artifact bucket; bảo vệ vì nó mô tả class/method nguồn.
- Lưu checksum cả mapping và binary với retention đủ dài cho các bản còn cài.
- Nếu crash reporter cần upload, xác nhận task kết thúc thành công, dashboard nhận mapping đúng app/version.
- Không để untrusted PR/fork chạy release job có signing key/Crashlytics private credentials.

## 38. Release manifest giúp tìm mapping mà không phải đoán

Mẫu record nội bộ:

```yaml
release:
  appId: "com.example.sotay"
  versionCode: 108
  versionName: "0.9.8"
  variant: "prodRelease"
  sourceCommit: "<sha>"
  gradleVersion: "<wrapper-version>"
  agpVersion: "<version>"
  r8Version: "<version-if-recorded>"
  kotlinVersion: "<version>"
  artifact:
    file: "app-prod-release.aab"
    sha256: "<full-sha256>"
  mapping:
    file: "mapping.txt"
    sha256: "<full-sha256>"
    archiveRef: "<immutable-protected-object-reference>"
  crashSystems:
    play: "MAPPING_VERIFIED"
    crashlytics: "MAPPING_VERIFIED_IF_USED"
  distribution:
    playTrack: "production"
    uploadedVersionCode: 108
```

Đây là **schema minh họa**. Không đặt mật khẩu/keystore/API key trong manifest; archive reference không được là URL công khai tới mapping nếu policy không cho phép.

CI nên kiểm:

1. Mapping tồn tại khi `minifyEnabled`/obfuscation bật.
2. Artifact AAB và mapping được sinh **cùng build run**.
3. SHA-256 không đổi sau lưu trữ.
4. Đúng variant/app/versionCode.
5. Không xóa artifacts 108 khi build 109.
6. Crash tool upload status được ghi/truy xuất.

## 39. Gradle task/build options phải được xác minh trong chính project

Một app `:app` với variant release có thể chạy:

```bash
./gradlew :app:bundleProdRelease
```

Nếu không có flavor, task tương ứng có thể là `:app:bundleRelease`. Chọn tên từ:

```bash
./gradlew :app:tasks --all
```

**Không suy `bundleProdRelease` tồn tại chắc chắn** chỉ vì tên trong bài. Plugin versions/flavors/CI config khác nhau.

Tương tự, Crashlytics mapping upload tasks do plugin tạo có tên/behavior phụ thuộc version. Khi cần upload thủ công, dùng hướng dẫn chính thức tương ứng; đừng đoán task và đánh dấu upload thành công khi nó không chạy.

## 40. Build minify: đoạn cấu hình và cảnh báo

Ví dụ Android Gradle Kotlin DSL:

```kotlin
android {
    buildTypes {
        getByName("debug") {
            isMinifyEnabled = false
        }
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
}
```

Đây là **mẫu minh họa**, phải bổ sung Android plugin/compileSdk/namespace/signing/config dự án thật. Việc có mapping còn phụ thuộc build R8 actual và cách bật obfuscation/keep rules.

**Không** tắt minify toàn production chỉ vì crash stack khó đọc. Cách đáng tin là **quản trị mapping**, fix keep rules khi có lỗi reflection/serialization và kiểm full release-like test.

Cũng không coi có `mapping.txt` nghĩa app release chắc đã đúng: cần chứng minh mapping đó thuộc **file AAB đã thực sự phân phối**.

## 41. Lỗi “mất line number” sau khi đã giải mã tên

Một báo cáo có thể hiện:

```text
at com.example.sotay.sync.OutboxUploader.requireOwner(SourceFile)
at com.example.sotay.sync.SyncWorker.doWork(Unknown Source)
```

Nguyên nhân có thể là:

- Stack gốc không có số dòng.
- Mapping thiếu line information cần thiết cho công cụ.
- Cấu hình source file/line attributes không phù hợp.
- R8 tối ưu inline/merge khiến line không rõ ràng.
- Frame thuộc thư viện pre-obfuscated không có mapping đầy đủ.
- Crash reporting service cắt/giới hạn stack hoặc chỉ có vài frames.

**Không bịa `:88` chỉ vì code hiện tại có dòng 88.** Nếu thiếu line, kết luận hợp lệ có thể chỉ là class/method; phải kiểm code range, source revision và tái hiện test để tìm điểm lỗi.

## 42. Mapping sai, thiếu hoặc không đầy đủ: cách nhận biết

| Triệu chứng | Giả thuyết đầu tiên | Bằng chứng cần kiểm |
|---|---|---|
| `a.b.c` giữ nguyên sau retrace | Mapping không chứa class/method hoặc stack format không match. | Search trong mapping đã archive, R8 metadata, trace input. |
| Tên Kotlin lạ/không khớp chức năng | Sai mapping version/variant. | Artifact SHA, mapping SHA, CI manifest, versionCode. |
| Chỉ code app được giải mã, SDK vẫn `x.y.z` | SDK pre-obfuscated, mapping vendor thiếu hoặc vendor giữ tên riêng. | SDK docs, library mapping, build chain. |
| Class phục hồi được nhưng không có dòng | Line/source metadata thiếu hoặc bị biến đổi. | Mapping line entries, compiler flags, original trace. |
| Play Console vẫn obfuscated nhưng offline retrace tốt | Upload/ingestion/scope của Play chưa đúng. | App bundle explorer/version/Play Help. |
| Crashlytics obfuscated, Play Console đọc được | Crashlytics plugin upload/config chưa khớp. | Gradle tasks/logs, Firebase app/version, plugin docs. |
| Native `pc` còn địa chỉ | Thiếu native symbols/ABI/build ID. | Unstripped `.so`, NDK build record. |
| Tool tự động đã giải mã, retrace lần hai lạ | Input đã unobfuscated. | So raw event và dashboard version, source file suffix. |

Nếu công cụ không giải mã **một thư viện bên thứ ba**, không có nghĩa mapping toàn app sai. Nhưng cũng không thể suy mapping app đúng cho mọi frame từ một ví dụ duy nhất.

## 43. SDK đã obfuscate trước: mapping của app có thể không đủ

Giả sử app dùng SDK xử lý media `libvendor`. Nhà cung cấp đã rút gọn class names **trước khi** bạn đưa AAR vào app.

- R8 mapping của app thường chỉ phản ánh phép biến đổi ở build của bạn; nó **không tự phục hồi** mọi tên ban đầu của vendor.
- Nếu vendor cung cấp ReTrace-compatible mapping và cho phép sử dụng, cần ghép đúng SDK/version/build theo hướng dẫn.
- Có thể phải đối chiếu với provider trong trường hợp crash ở code SDK.
- Không cố suy classes vendor bằng cách lấy mapping của phiên bản SDK mới nhất.
- Với Java/Kotlin, kết quả có thể là **partial deobfuscation**; với native SDK phải dùng native symbols.

**Đừng upload mapping từ nguồn không tin cậy** lên hệ thống crash hoặc dùng một file công khai có nội dung không được xác minh provenance.

## 44. Mapping và stack trace cũng cần bảo mật

`mapping.txt` thường chứa tên class/method nội bộ, signatures và cấu trúc mã nguồn, vì vậy cần kiểm soát như **artifact nội bộ nhạy cảm về cấu trúc**. Crash reports có thể chứa:

- `Throwable.message` có email, note title/body hoặc URL có token.
- File paths/user IDs trong annotations/breadcrumbs.
- Device metadata, stack traces, network diagnostics.
- Session/account IDs hoặc crash custom keys.
- Backend correlation IDs có thể cho phép liên kết dữ liệu người dùng.

Chính sách:

1. Dùng repository/artifact vault **private, least privilege** cho mappings và raw crashes.
2. Không nhúng mapping và source vào app assets hay public website khi không cần.
3. Không gửi raw token, note content hoặc account email vào Crashlytics custom keys.
4. Sử dụng pseudonymous scope/command IDs được phép, với retention/access controls.
5. Chỉ share **redacted stack** trong bug tracker rộng; truy raw data qua access đã được cấp.
6. Trước khi upload crash data ra third-party, review Data safety/Privacy Policy, consent và SDK config thực tế.
7. Không đẩy mapping + user stack lên một website “deobfuscator online” không tin cậy.
8. Mappings phục vụ điều tra phải được giữ đủ lâu; đặt retention theo app version lifecycle/compliance.

**Không mặc định mọi crash report đều có quyền public** chỉ vì stack không có note body nhìn thấy ở vài dòng đầu.

## 45. Mapping không phải phương tiện ghi log nghiệp vụ

Có mapping đúng nhưng một sự cố offline sync vẫn có thể không tái hiện được nếu không có metadata nghiệp vụ:

```text
java.lang.IllegalStateException
  at OutboxUploader.requireOwner(OutboxUploader.kt:88)
```

Cần thêm (đã redact):

```text
appId=com.example.sotay versionCode=108
correlation=C1 command=R1
scopeTag=q7 sessionGeneration=41
outboxState=IN_FLIGHT
workAttempt=H2
serverAck=UNKNOWN
```

Đừng thêm raw note title/body, Authorization header, URL query hay password để “đủ thông tin debug”. Với ứng dụng có hai tài khoản A/B cùng `noteId=N01`, **note ID không đủ xác định owner**; hành vi phải được xác minh bằng composite key và backend auth.

Stack trace chỉ nói **chỗ crash**, log/Room/server evidence cho biết **vì sao trạng thái đến đó**.

## 46. Quy trình triage sự cố sau phát hành

Một runbook:

1. **Xác nhận scope:** crash vs ANR vs native signal; Play/Crashlytics/other.
2. **Xác nhận version:** app ID, versionCode, variant, track, thời gian UTC.
3. **Xác nhận artifact:** tìm signed AAB/APK đã phát, artifact hash từ release manifest.
4. **Xác nhận mapping:** mapping SHA khớp, lấy từ immutable archive; native thêm ABI/build ID.
5. **Giải mã:** dùng Play/Crashlytics khi đã map đúng, hoặc ReTrace/ndk-stack offline.
6. **Đọc root candidate:** exception/cause/threads; phân biệt wrapper vs critical frame.
7. **Đánh giá ảnh hưởng:** crash rate, affected users, thiết bị, OS, feature, severity.
8. **Thu evidence nghiệp vụ:** Room/outbox status, commandId, WorkManager/HTTP/backend request ledger nếu có.
9. **Tái hiện:** test trên release-like minified build, đúng seed/conditions, không dựa debugger pause.
10. **Sửa:** thêm assertion/authorization/transaction gate, không chỉ đổi tên class.
11. **Kiểm fix:** unit/integration/migration/device/perf test, mapping của **hotfix artifact mới**.
12. **Phát hành có kiểm soát:** internal/closed test, rollout, theo dõi bản cũ/mới theo versionCode.
13. **Đóng incident:** ghi căn cứ, thiếu dữ liệu, mapping source, fix/release decision.

**Không dùng việc issue biến mất khỏi dashboard như bằng chứng duy nhất lỗi đã được chữa**: có thể do sampling, user chưa mở app, mapping/grouping thay đổi hoặc rollout chưa đến đúng tập bị ảnh hưởng.

## 47. Phân loại mức ưu tiên và phạm vi, không chỉ nhìn số crash

| Mức nội bộ minh họa | Ví dụ | Điều tra |
|---|---|---|
| **P0** | Rò dữ liệu A→B, mất ghi chú, backend nhận R1 dưới credential sai. | Ngăn rollout và ưu tiên correctness/security, không chờ đủ số crash. |
| **P1** | Crash liên tục trên màn chính sau upgrade, nhiều người dùng không vào app. | Triage khẩn và fix/hotfix theo policy. |
| **P2** | Crash khi export PDF trên một nhóm thiết bị. | Khoanh ABI/feature, fix và test kênh phù hợp. |
| **P3** | Crash hiếm, có workaround rõ, không làm mất dữ liệu. | Lập backlog có evidence, theo dõi trend. |

Đây là **nhãn nội bộ ví dụ**, không là severity chuẩn của Google Play. Một crash rất ít event nhưng làm lộ dữ liệu vẫn có thể có mức ưu tiên cao hơn crash phổ biến nhưng chỉ làm mất animation.

## 48. Ví dụ nguyên nhân nghiệp vụ sau khi retrace

Stack đã giải mã trỏ tới `OutboxUploader.requireOwner`. Kịch bản:

```text
T0: Account A / sessionGeneration 41.
T1: User sửa A/N01 → Room commit R1 (owner A).
T2: Worker claim R1, chờ mạng/HTTP.
T3: User chuyển account B / generation 42.
T4: User quay lại A / generation 43.
T5: Response cũ A/gen41 đến, một callback cập nhật state sai.
T6: Hàm requireOwner phát hiện mismatch → crash.
```

**Các giả thuyết phải kiểm**, chưa được kết luận chỉ từ stack:

- Callback từ gen41 bị publish lên UI gen43 hoặc B/gen42?
- Worker lấy token sai owner khi xử lý R1?
- DAO ACK đang dùng `WHERE noteId=?` thay vì accountId/commandId/sequence?
- Room outbox có lưu scope và correlation bền không?
- Một retry nhầm tạo R9 mới thay vì gửi lại R1?
- Backend có xác thực owner hay tin payload client?

Cách sửa không phải “bỏ `check` để ngừng crash”. Nếu `check` đang bảo vệ bất biến an toàn dữ liệu, phải sửa **nguồn mismatch**, sau đó giữ guard phù hợp với UX/error handling.

## 49. Một hàm kiểm ACK có thể unit test trong CI

Code Kotlin **minh họa**, không là backend protocol chuẩn:

```kotlin
data class PendingCommand(
    val accountId: String,
    val commandId: String,
    val sequence: Long
)

data class CommandAck(
    val accountId: String,
    val commandId: String,
    val acknowledgedSequence: Long
)

fun ackMatches(
    pending: PendingCommand,
    ack: CommandAck
): Boolean =
    pending.accountId == ack.accountId &&
    pending.commandId == ack.commandId &&
    pending.sequence == ack.acknowledgedSequence
```

JUnit:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AckOwnerTest {
    private val r1 = PendingCommand(
        accountId = "A",
        commandId = "R1",
        sequence = 7
    )

    @Test
    fun correctAck() {
        assertTrue(
            ackMatches(r1, CommandAck("A", "R1", 7))
        )
    }

    @Test
    fun anotherOwnerCannotAck() {
        assertFalse(
            ackMatches(r1, CommandAck("B", "R1", 7))
        )
    }

    @Test
    fun anotherCommandCannotAck() {
        assertFalse(
            ackMatches(r1, CommandAck("A", "R2", 7))
        )
    }

    @Test
    fun staleSequenceCannotAck() {
        assertFalse(
            ackMatches(r1, CommandAck("A", "R1", 6))
        )
    }
}
```

Nếu server ACK theo range/sequence khác, phải **định nghĩa logic và test theo contract thật**, không lấy hàm demo làm quy tắc bắt buộc. Test này không chứng minh transaction Room/WorkManager thực; cần integration test riêng.

## 50. Test mapping/version bằng mô hình registry thuần Kotlin

Một kiểm tra giả lập về matching artifact:

```kotlin
data class ReleaseMapping(
    val appId: String,
    val versionCode: Long,
    val variant: String,
    val artifactSha256: String,
    val mappingSha256: String
)

data class IncidentIdentity(
    val appId: String,
    val versionCode: Long,
    val variant: String,
    val artifactSha256: String
)

fun selectMapping(
    incident: IncidentIdentity,
    mappings: List<ReleaseMapping>
): ReleaseMapping? =
    mappings.singleOrNull {
        it.appId == incident.appId &&
        it.versionCode == incident.versionCode &&
        it.variant == incident.variant &&
        it.artifactSha256 == incident.artifactSha256
    }
```

`singleOrNull` trả `null` nếu không có **hoặc có nhiều** record khớp. Đó là **fail-closed** hữu ích cho bài học, không chọn mapping mới nhất theo ngày.

Lưu ý:

- `artifactSha256` phải đến từ release provenance đáng tin; nếu crash tool không biết hash, cần tra qua Play/CI metadata.
- `mappingSha256` là hash dùng **verify file mapping** sau khi lookup, không nên nhập bừa.
- `variant` trong incident có thể được suy từ release manifest, nhưng phải xác minh.
- Không dùng registry này để tự động upload keys/mapping hay đọc file từ nguồn không tin cậy.
- Bài không triển khai storage/ACL hoặc E2E registry service, chỉ minh họa logic xác định.

## 51. Unit test fail-closed nếu mapping không khớp

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class MappingRegistryTest {
    private val m108 = ReleaseMapping(
        "com.example.sotay", 108, "prodRelease",
        "AAB_HASH_108", "MAP_HASH_108"
    )
    private val m109 = ReleaseMapping(
        "com.example.sotay", 109, "prodRelease",
        "AAB_HASH_109", "MAP_HASH_109"
    )

    @Test
    fun selectsExactMapping() {
        val incident = IncidentIdentity(
            "com.example.sotay", 108,
            "prodRelease", "AAB_HASH_108"
        )
        assertEquals(
            m108,
            selectMapping(incident, listOf(m108, m109))
        )
    }

    @Test
    fun doesNotFallbackToNewerBuild() {
        val unknown = IncidentIdentity(
            "com.example.sotay", 108,
            "prodRelease", "UNKNOWN_HASH"
        )
        assertNull(
            selectMapping(unknown, listOf(m108, m109))
        )
    }
}
```

Đây là test về **logic ánh xạ metadata**. Nó không xác nhận SHA thực hay công cụ ReTrace; kiểm đó cần một test CI khác dùng artifacts thật của release đã build.

## 52. Test end-to-end giữ mapping đúng sau hotfix

Một test kế hoạch release pipeline:

```text
GIVEN:
  Build 108:
    AAB H108, R8 mapping M108, commit C108
    Synthetic crash / raw stack S108
  Build 109:
    AAB H109, R8 mapping M109, commit C109

WHEN:
  CI builds + archives both releases.
  New build 109 is produced and cleanup runs.
  Incident from S108 is reported after 109 exists.

THEN:
  M108 still exists unchanged in secure archive.
  Mapping registry resolves S108 to M108, not M109.
  ReTrace with M108 produces expected test frames.
  M109 is used only for incident whose metadata maps to 109.
  Hash/provenance checks fail if mapping file swapped.
  Crash reporter mapping status is tracked separately.
```

**Không tái hiện bằng crash production thực**. Test CI nên dùng **synthetic obfuscated test fixture của một minified sample build** hoặc build test artifact có controlled crash ở test channel, rồi lưu expected retraced frames ở nơi riêng theo policy.

## 53. Bộ câu hỏi khi hai hệ thống hiển thị khác nhau

Giả sử Crashlytics hiển thị `OutboxUploader.requireOwner` còn Play Console hiển thị `a.b.c`:

1. Hai report có cùng `appId/versionCode` không?
2. Có cùng crash time window/device/ABI/OS không?
3. Một hệ thống đã nhận mapping, hệ kia chưa?
4. Crashlytics plugin upload đúng variant chưa?
5. Play có tự lấy mapping từ AAB AGP phù hợp chưa?
6. Một nơi đang hiển thị **sự cố trước khi mapping upload**?
7. Có partial retrace vì third-party SDK hoặc inlining không?
8. Có dùng raw stack gốc hay dashboard đã retrace?
9. Grouping khác nhau có khiến người xem tưởng “cùng incident” không?
10. Có evidence mapping SHA gắn đúng artifact không?

Không kết luận “Crashlytics đúng, Play sai” hoặc ngược lại nếu chưa đối chiếu phiên bản và đường thu.

## 54. Phân biệt giảm số lỗi do fix với thay đổi issue grouping

Giả định **số liệu minh họa**:

```text
Trước upload mapping:
  6 groups obfuscated
  120 crash events
  68 affected users

Sau upload mapping:
  3 groups deobfuscated
  119 crash events (cùng cửa sổ/phạm vi ví dụ)
  68 affected users
```

Nhóm giảm từ 6 xuống 3 **không chứng minh bug giảm 50%**. Mapping có thể làm thuật toán grouping nhận diện nhiều stacks là cùng root cause, trong khi số event/user gần như không đổi.

Để đánh giá hotfix, so trên **cùng định nghĩa**:

- Crash rate theo user/session/device đúng metric công cụ.
- Số affected users của **version 108 vs 109**.
- Theo cohort/time window đủ dài, rollout fraction và update adoption.
- Phân vùng OS/API/ABI/feature.
- Có regression test và evidence fix của code path.
- Theo dõi bản 108 còn người dùng, không coi production rollout 109 = 100% updated.

**Crash-free users** và **event count** cũng không cùng đơn vị; cần nêu mẫu số và khung thời gian.

## 55. Ma trận 32 ca kiểm thử truy mapping

| ID | Kịch bản | Kỳ vọng |
|---|---|---|
| **M01** | Crash 108 + M108 đúng. | Retrace thành source frames hợp lệ có provenance. |
| **M02** | Crash 108 + M109 sai. | Không dùng; registry fail-closed/kiểm hash. |
| **M03** | Crash 108 thiếu mapping. | Báo blocker, không build mapping từ source hôm nay rồi đoán. |
| **M04** | mapping.txt bị ghi đè sau build 109. | Secure archive M108 còn nguyên. |
| **M05** | versionName 0.9.8 trùng hai local builds. | Dùng versionCode, variant, artifact SHA. |
| **M06** | stagingRelease và prodRelease cùng source. | Không tráo mapping giữa flavors. |
| **M07** | app ID `.debug` vs Play. | Tách package identity. |
| **M08** | Crashlytics có mapping nhưng Play không. | Kiểm hai đường upload độc lập. |
| **M09** | Play AAB AGP phù hợp. | Xác minh mapping tự lấy trong Console. |
| **M10** | APK legacy upload. | Mapping từng version upload thủ công nếu cần. |
| **M11** | Play mapping upload sau crash cũ. | Offline retrace raw old stack; future incidents trên Console. |
| **M12** | Tên class phục hồi, line thiếu. | Không bịa line number. |
| **M13** | Một frame có nhiều inline alternatives. | Giữ candidate frames, kiểm source/test. |
| **M14** | Compose generated methods. | Không đổ lỗi UI chỉ từ callback frame. |
| **M15** | Kotlin continuation/coroutine boundary. | Dùng command/correlation context bổ sung. |
| **M16** | Partial SDK deobfuscation. | Kiểm vendor mapping/SDK version. |
| **M17** | Native `SIGSEGV` arm64. | Dùng đúng native symbols/ABI/build ID. |
| **M18** | JNI mixed crash. | R8 mapping + native symbols theo frames. |
| **M19** | ANR không có stack. | Không ReTrace được; điều tra Perfetto/thread evidence. |
| **M20** | Stack đã retrace trong Logcat. | Không xử lý lặp rồi đổi tên sai. |
| **M21** | Không có `mapping.txt` vì minify tắt. | Kiểm build config, không mượn mapping. |
| **M22** | Third-party class đã obfuscate trước. | Không coi app mapping là đầy đủ. |
| **M23** | Mismatch APK signer/App Bundle. | Xác minh actual release artifact trước mapping. |
| **M24** | CI cleanup xóa mapping 108. | Fail release preservation policy. |
| **M25** | PR fork muốn đọc mapping/raw crashes. | Least-privilege/trust boundary. |
| **M26** | Crash message chứa note title. | Redact, điều tra nguồn leak. |
| **M27** | Group count giảm sau retrace. | Không claim crash rate giảm nếu event/user không giảm. |
| **M28** | Crash issue gộp 108/109. | Filter từng versionCode, source revision. |
| **M29** | Owner A/B có cùng N01. | Source fix không cập nhật sai account. |
| **M30** | Timeout HTTP sau server commit. | Retrace giúp tìm frame; ledger xác minh idempotency. |
| **M31** | Hotfix 109 được phát nhưng 108 còn cài. | Mapping 108 vẫn phải lưu và monitor. |
| **M32** | Map upload/task báo PASS nhưng Console vẫn obfuscated. | Kiểm exact app/version/capture timing và pipeline. |

Ma trận là **bộ bài kiểm thực hành**, không phải tiêu chuẩn bắt buộc của Android. Chọn những ca phù hợp build/reporter/SDK của ứng dụng thật.

## 56. Bài tập thực hành

### Bài 1 — Chọn mapping đúng

Crash thuộc `com.example.sotay`, versionCode 108, variant prodRelease, artifact hash H108. Có M108 và M109. Bạn chọn file nào và vì sao?

### Bài 2 — Build lại mapping

Mapping gốc M108 đã mất. Developer build lại commit C108 bằng toolchain mới. Có thể coi output là M108 không?

### Bài 3 — Đọc short frame

Frame `at a.b.c(SourceFile:41)` có thể cho biết chắc tên hàm Kotlin nào trước khi có mapping không?

### Bài 4 — Debug không minify

Debug APK cho stack đầy đủ tên Kotlin; production AAB minify. Cần mapping cho nguồn nào, vì sao?

### Bài 5 — VersionName trùng

Hai variants stagingRelease/prodRelease cùng versionName 0.9.8, versionCode 108 nhưng mapping khác. Bạn sẽ nhận diện theo trường nào?

### Bài 6 — Hash

Tại sao phải hash cả AAB và mapping, nhưng không yêu cầu hai hash bằng nhau?

### Bài 7 — ReTrace CLI

Hãy viết cú pháp gọi `retrace` với mapping M108 và raw stack `incident108.txt` từ Android SDK command-line tools.

### Bài 8 — Kết quả “đẹp” nhưng sai

Dùng M109 cho trace 108 trả về `NotesListAdapter.bind` trông hợp lý. Có được kết luận root cause là UI không?

### Bài 9 — Inline frames

R8 inline `ScopeValidator.requireOwner` vào `NotesRepository.save`. Retrace cho nhiều candidate frames. Bạn nên xử lý thế nào?

### Bài 10 — Coroutine

Stack chỉ thấy `BaseContinuationImpl.resumeWith` và frame `a.c.a`. Retrace có tái dựng toàn bộ sequence gửi mạng/Room không?

### Bài 11 — Crashlytics vs Play Console

Crashlytics đọc được tên Kotlin, Play hiển thị `a.b.c` cho bản 108. Hãy nêu ba phép kiểm trước khi kết luận bên nào lỗi.

### Bài 12 — Play Console upload muộn

Crash 108 xảy ra T1, mapping M108 upload T3. Có chắc T1 tự trở thành deobfuscated trên Console không? Làm gì với raw stack T1?

### Bài 13 — AAB auto mapping

Google Play có thể lấy mapping tự động từ AAB với AGP phù hợp. Có thể bỏ khâu archive mapping trong CI không?

### Bài 14 — Crash native

Trace `#00 pc ... libnotescodec.so`. Dùng R8 mapping được không? Cần những metadata gì?

### Bài 15 — ANR thiếu trace

Play Console ghi ANR nhưng không có stack. Có thể tự tạo stack rồi chạy ReTrace không? Dùng công cụ nào khác?

### Bài 16 — Mất source line

ReTrace phục hồi class/method nhưng không có `.kt:line`. Có được lấy dòng 88 từ source mới nhất rồi ghi “crash line 88” không?

### Bài 17 — SDK third-party obfuscated

Stack còn `x.y.z` từ SDK Vendor version V1 dù app mapping M108 đúng. Hướng điều tra?

### Bài 18 — A→B→A

Một crash `OutboxUploader.requireOwner` chỉ xuất hiện khi A→B→A. Bạn cần các assertions nào ngoài stack trace để bảo vệ owner và pending outbox?

### Bài 19 — Báo cáo incident

Hãy liệt kê ít nhất tám trường trong một incident/release record để người khác tìm đúng mapping và source.

### Bài 20 — Bảo mật crash reports

Developer dán mapping, token và note body lên website deobfuscate công khai. Có rủi ro gì? Quy trình thay thế?

### Bài 21 — Hotfix

Release 109 đã fix, nhưng 108 còn nhiều user. Có nên xóa M108 để tiết kiệm storage không?

### Bài 22 — Số issue giảm

Trước retrace 6 nhóm/120 events; sau retrace 3 nhóm/119 events cùng phạm vi. Có thể tuyên bố giảm 50% crash không?

### Bài 23 — CI gate

Đề xuất ít nhất năm assertions để ngăn “release AAB có R8 nhưng mapping bị mất hoặc không khớp”.

### Bài 24 — Mapping cho APK vs AAB

Một app phân phối APK thủ công và AAB Play cùng code. Bạn nên quản lý mapping/Crashlytics/Play Console thế nào để không lẫn channels?

## 57. Lời giải gợi ý và tự đối chiếu

**Bài 1.** Chọn M108 **nếu** mapping hash và artifact/build provenance chứng minh nó thuộc H108/prodRelease/version 108. Không lấy M109 vì có versionName mới hơn.

**Bài 2.** Không. Rebuild mới có thể khác AGP/R8/dependencies/rules; muốn gọi là mapping của artifact cũ cần chứng cứ bytes chính xác. Báo missing mapping nếu không có.

**Bài 3.** Không. `a.b.c` là tên runtime obfuscated; phải có mapping của đúng build để biết method gốc và line tương ứng.

**Bài 4.** Production AAB có obfuscation cần mapping nếu stack bị rút gọn; debug non-minified thường không cần. Không dùng mapping production để “giải mã” stack debug đã đọc được.

**Bài 5.** Application ID, versionCode, variant/flavor, artifact SHA-256, mapping SHA-256 và CI run/commit. versionName không đủ.

**Bài 6.** Hai file có bytes và vai trò khác, hash không bằng nhau. Đối chiếu từng hash với release record nhằm phát hiện chọn nhầm/thay file.

**Bài 7.** `retrace mapping.txt incident108.txt` (hoặc đường dẫn đầy đủ tới `cmdline-tools/latest/bin/retrace`) với M108. Giữ nguyên raw stack.

**Bài 8.** Không. Một mapping sai vẫn có thể cho tên hợp lệ. Verify SHA/variant/commit, sau đó dùng M108 và test nghiệp vụ.

**Bài 9.** Giữ các frame/candidate hợp lệ theo tool, kiểm source commit và đường dữ liệu Room/outbox; inlining/merging không bảo đảm nghịch đảo một-một.

**Bài 10.** Không. Retrace phục hồi symbols của frames có mapping; async history cần correlation/command ID, WorkManager/Room/server logs và tests.

**Bài 11.** Kiểm same app/version/track, Play mapping asset/AGP AAB auto path, Crashlytics plugin upload status, raw vs already-retraced stack, capture time.

**Bài 12.** Không. Theo hướng dẫn Play hiện tại, chỉ các crash/ANR **phát sinh sau upload** mới được deobfuscate trên Console. Dùng ReTrace offline với raw T1 và M108.

**Bài 13.** Không nên. Play auto mapping phục vụ Console khi điều kiện phù hợp, nhưng CI archive bảo đảm điều tra offline, tool khác, audit/provenance và bản cũ.

**Bài 14.** Không. Dùng native symbols/unstripped `.so` và `ndk-stack`/symbolizer phù hợp, match ABI, build ID/binary hash và version.

**Bài 15.** Không bịa stack. Dùng Perfetto/system trace/StrictMode/thread analysis từ một lần tái hiện và các dấu hiệu ANR khác.

**Bài 16.** Không. Line có thể thiếu do metadata/R8. Chỉ báo method/range có chứng cứ; nếu tìm line sau tái hiện, ghi là candidate không phải mapped line chắc chắn.

**Bài 17.** Kiểm SDK V1 có mapping/symbol files do vendor cung cấp và integration build chain; mapping của app không nhất thiết phục hồi thư viện pre-obfuscated.

**Bài 18.** Assert B/N01 không đổi, R1 thuộc A vẫn pending/ACK theo owner, token B không gửi R1, stale generation callback không publish UI, backend auth bảo vệ owner và retry R1 idempotent.

**Bài 19.** app ID, versionCode, versionName, variant, build/artifact SHA, mapping SHA, commit SHA, toolchain/CI run, track, crash source/time, device/OS/ABI, incident ID.

**Bài 20.** Rò code structure, credentials, note PII và metadata. Chỉ chạy ReTrace nội bộ/đã phê duyệt, bảo vệ mapping và raw stack, redact token/note content.

**Bài 21.** Không. 108 còn lưu hành, có thể tạo incident mới; mapping phải lưu theo release lifecycle và retention đã duyệt, không bị cleanup bởi build 109.

**Bài 22.** Không. Grouping thay đổi sau deobfuscation; events/users không giảm tương ứng. Đánh giá theo metric denominator/time window/version chuẩn hóa.

**Bài 23.** Kiểm minify bật thì mapping tồn tại; mapping và AAB cùng CI build run; lưu hash bất biến; variant/app/version đúng; archive không overwrite; upload status được verify; thử ReTrace fixture.

**Bài 24.** Có release records riêng theo channel/artifact hash/version/variant, kiểm ký/cách phát hành, mapping cho mỗi artifact, upload Play mapping khi APK cần, Crashlytics mapping upload riêng và test deobfuscation đúng nguồn.

## 58. Checklist trước và sau release

- [ ] Biết bản nào thật sự bị crash: app ID, versionCode, variant, track.
- [ ] Lưu raw stack và metadata đủ, không chỉ screenshot frame đầu.
- [ ] Giữ exception, `Caused by`, `Suppressed`, line numbers trước retrace.
- [ ] Không đưa note body/token/account email vào crash message hoặc public issue.
- [ ] Xác định build R8/minification của đúng artifact; không giả định mọi release đều obfuscate.
- [ ] Khi có obfuscation, `mapping.txt` đúng variant được sinh trong **cùng build** với AAB/APK.
- [ ] Lưu archive mapping không bị Gradle build sau ghi đè.
- [ ] Release manifest chứa AAB/APK hash, mapping hash, commit/toolchain/build ID.
- [ ] Archive private có ACL/retention và chính sách quản trị phù hợp.
- [ ] Có cách truy mapping bản cũ sau nhiều tháng/hotfix.
- [ ] Kiểm Google Play AAB auto mapping theo AGP/điều kiện áp dụng, không chỉ suy đoán.
- [ ] Với APK/legacy upload, xử lý Play mapping thủ công theo bản nếu cần.
- [ ] Crashlytics plugin mapping upload được kiểm **riêng** theo variant nếu dùng.
- [ ] Phân biệt dashboard đã retrace với raw stack, không retrace hai lần tùy tiện.
- [ ] Chạy ReTrace offline bằng **mapping đúng build** nếu cần.
- [ ] Nếu thiếu mapping, báo BLOCKED; không giả tạo mapping mới từ source.
- [ ] Đọc cả exception/cause và các inline/ambiguous candidate frames.
- [ ] Không bịa source line nếu thiếu line metadata.
- [ ] Kotlin coroutine/Compose generated frames được giải thích đúng giới hạn.
- [ ] ANR không có stack thì dùng trace/log khác; không sáng tác stack.
- [ ] Native crash dùng symbols theo ABI/build ID, không dùng mapping R8.
- [ ] SDK đã obfuscate trước có thể cần vendor mapping.
- [ ] Crash issues được phân tích theo version/time/device/cohort và số affected users.
- [ ] Không coi grouping thay đổi là crash rate đã cải thiện.
- [ ] Với outbox/Room/WorkManager, có correlation/commandId, session/owner scope được redact.
- [ ] Tái hiện và sửa trên release-like **đã minify**, không chỉ debug APK.
- [ ] Regression tests kiểm A→B→A, ACK owner/sequence, retry idempotent, process death.
- [ ] Hotfix có mapping mới riêng, không overwrite mapping bản cũ.
- [ ] Release QA và rollout theo dõi cả bản đang phân phối lẫn bản người dùng chưa update.
- [ ] Báo cáo ghi rõ những điểm đã xác minh và các giả thuyết còn thiếu dữ liệu.

## 59. Nguồn chính thức và tài liệu tham khảo

1. [Android Developers — R8 retrace](https://developer.android.com/tools/retrace) — cú pháp công cụ, mapping file và output.
2. [Android Developers — Troubleshoot app optimization](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization) — cách xử lý R8 issues, truy mapping theo release.
3. [Android Developers — Enable app optimization with R8](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization) — minification/shrinking/optimization và cải thiện retracing.
4. [Google Play Console — Deobfuscate or symbolicate crash stack traces](https://support.google.com/googleplay/android-developer/answer/9848633) — upload mapping/native symbols, auto mapping cho AAB/AGP phù hợp, phiên bản ảnh hưởng.
5. [Firebase Crashlytics — Get readable crash reports (Android)](https://firebase.google.com/docs/crashlytics/android/get-deobfuscated-reports) — mapping upload bằng Gradle plugin/variant.
6. [Firebase Crashlytics — Troubleshooting](https://firebase.google.com/docs/crashlytics/troubleshooting) — issue grouping, stack labels và khác biệt ANR.
7. [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/vitals/anr) — lý do ANR và hướng điều tra.
8. [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing) — Perfetto/scheduling trong chẩn đoán blocking.
9. [Android NDK — ndk-stack](https://developer.android.com/ndk/guides/ndk-stack) — symbolize native crash stacks.
10. [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle) — bản Play phân phối từ AAB.
11. [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing) — signing và identity.
12. [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing) — test Worker và background tasks.
13. [Android Developers — Room](https://developer.android.com/training/data-storage/room) — transaction và dữ liệu bền.
14. [Android Developers — App architecture](https://developer.android.com/topic/architecture) — ViewModel/Flow/repository boundaries.
15. [Google Play — Pre-launch reports](https://support.google.com/googleplay/android-developer/answer/9842757) — crash/ANR của builds thử, mapping/symbolication.
16. [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals) — theo dõi chất lượng sau phát hành.
17. [Kotlin coroutines — Coroutine context](https://kotlinlang.org/docs/coroutine-context-and-dispatchers.html) — hiểu async thread/context.

Tài liệu trên cần đối chiếu với **phiên bản AGP, R8, SDK, Crashlytics Gradle plugin và Play Console đang dùng** khi triển khai. Những snippets trong bài chưa tạo thành project độc lập và **chưa được chạy trên thiết bị/CI** theo phạm vi nhiệm vụ biên soạn.

## 60. Tổng kết

**Giải mã stack trace theo mapping đúng phiên bản** là bước đầu để biến một báo cáo dạng `a.b.c(SourceFile:41)` thành các vị trí Kotlin/Java có thể phân tích. Nhưng độ tin cậy phụ thuộc trước hết vào **đúng app ID, versionCode, variant, artifact và hash của mapping từ build đã phát hành**. Một file mapping của bản mới, dù retrace ra tên rất quen thuộc, có thể dẫn điều tra đến **sai hoàn toàn class/line**.

Với Android có R8, dùng `mapping.txt` và **R8 ReTrace**; với native SIGSEGV dùng **native symbols/ABI/build ID**; với ANR cần thêm thread/system traces khi có. Google Play có thể tự nhận mapping từ AAB theo điều kiện AGP, còn Crashlytics quản lý upload mapping qua plugin riêng. Dù tự động hóa tốt đến đâu, vẫn nên **lưu mapping bất biến cùng AAB/APK, checksum, commit và build manifest** vì lỗi của bản cũ có thể tới nhiều tháng sau.

Cuối cùng, retrace phục hồi được **tên và dòng khả dĩ**, **không tự chứng minh nguyên nhân**. Hãy đối chiếu source đúng revision, Room/outbox R1, WorkManager attempts, backend ledger và các bất biến owner/session A→B→A, tái hiện bằng test có kiểm soát rồi kiểm hotfix trên bản release-like đã minify. **Không đánh đổi khả năng chẩn đoán lấy việc rò dữ liệu hoặc mất provenance của bản phát hành.**



