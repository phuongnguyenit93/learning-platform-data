# Viết keep rule theo nhu cầu thay vì giữ toàn bộ mã

Một ứng dụng ghi chú Android chạy bình thường với `debug`. Bản `release` đã bật R8 vẫn cài được, giao diện **Jetpack Compose** vẫn mở, Room vẫn đọc được danh sách; nhưng tính năng **nhập ghi chú từ một plugin cũ** ném `ClassNotFoundException`, còn một trường JSON bị đọc thành `null`. Một đồng nghiệp đề xuất:

```proguard
# PHẢN VÍ DỤ: làm mất lợi ích tối ưu và che nguyên nhân.
-keep class ** { *; }
-dontwarn **
```

Vài lỗi biến mất, APK/AAB tăng kích thước, khả năng xóa mã chết và làm rối tên giảm mạnh; những lỗi phát hành khác vẫn có thể tồn tại. Đó không phải cách giải quyết bền vững.

Bài **“Viết keep rule theo nhu cầu thay vì giữ toàn bộ mã”** thuộc chương **Ký và đóng gói** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Trong phạm vi ứng dụng viết bằng **Kotlin/Jetpack Compose**, tổ chức màn hình qua **ViewModel/Flow**, lưu bằng **Room**, đồng bộ offline bằng **WorkManager**, kiểm thử trên thiết bị và đóng gói **Android App Bundle (AAB)** để phát hành qua Google Play, ta sẽ dùng **R8 keep rules có phạm vi hẹp**, dựa trên đường truy cập thực tế và bằng chứng từ bản build đã tối ưu.

> **Nguyên tắc:** Chỉ giữ **class, constructor, field, method, tên hoặc metadata thật sự cần tại runtime**. Đừng giữ cả package để khắc phục một lời gọi reflection. Không có keep rule “đúng cho mọi ứng dụng”: cần hiểu framework/thư viện đã cung cấp consumer rules nào, xác định chính xác thứ bị R8 loại bỏ/đổi tên, sửa tối thiểu rồi kiểm thử lại **minified release-like variant**.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt code shrinking, optimization, obfuscation và resource shrinking.
2. Giải thích vì sao ứng dụng chạy được trên debug nhưng lỗi trong release đã bật R8.
3. Nhận diện đường gọi mà static analysis thấy được và đường gọi gián tiếp qua reflection/JNI/string name.
4. Xác định phần nào của mã **không** cần keep rule chỉ vì nó thuộc Room, Compose, Hilt hoặc Retrofit.
5. Đọc cấu hình `isMinifyEnabled`, `isShrinkResources` và `proguardFiles` trong Gradle Kotlin DSL.
6. Phân biệt app-level `proguard-rules.pro`, mặc định Android/AGP và thư viện `consumerProguardFiles`.
7. Giải thích keep rule bắt đầu từ **runtime contract**, không từ việc chọn nguyên cả package.
8. Viết rule tối thiểu cho một class được gọi bằng `Class.forName(dynamicName)`.
9. Viết rule chỉ giữ constructor và method được gọi qua reflection.
10. Hiểu `-keep`, `-keepclassmembers`, `-keepclasseswithmembers`, `-keepnames` và điều mỗi rule **không** bảo đảm.
11. Phân biệt `allowshrinking`, `allowoptimization`, `allowobfuscation`.
12. Dùng `-keepattributes` khi thật sự cần runtime annotations/generic signatures.
13. Xử lý legacy Gson DTO: JSON field name ổn định và hạn chế tác động R8.
14. Phân biệt Moshi codegen, kotlinx.serialization plugin và serializer dùng reflection.
15. Nhận diện JNI/native registration cần giữ class/method names.
16. Hiểu class name của Worker và ràng buộc tương thích khi app nâng phiên bản.
17. Không tự thêm rule giữ toàn bộ cho Room DAO, Kotlin Flow hay Compose runtime.
18. Đọc `mapping.txt`, deobfuscate stack bằng `retrace`, dùng `-whyareyoukeeping`.
19. Phân biệt `missing_rules.txt`, missing classes và lỗi runtime reflection.
20. Hiểu `-dontwarn` không sinh class còn thiếu hoặc sửa mã đã bị xóa.
21. Phân biệt keep code với giữ resource bằng `tools:keep`.
22. Xây quy trình tái hiện có chứng cứ và kiểm chứng sau mỗi rule.
23. Tạo test chạy trên app **minified release-like** thay vì chỉ debug.
24. Đo trade-off kích thước artifact, startup, trace và tính đúng.
25. Bảo quản mapping file đúng version cho crash reporting.
26. Giải quyết bài tập độc lập về shrinking, field obfuscation, dynamic loading, JNI và nghiệm thu.

## 2. Bối cảnh Notes Offline: một lỗi, ba đường truy cập

Ứng dụng minh họa có:

- `NotesHomeScreen` dựng danh sách bằng Compose.
- `NotesViewModel` nhận `StateFlow` từ repository.
- `Room` lưu `A:N01` và `B:N01` theo `(accountId,noteId)`; A/B là hai tài khoản độc lập.
- `WorkManager` chạy `UploadPendingNotesWorker` để gửi outbox.
- Một tính năng nhập file CSV cũ tải plugin bằng tên lớp trong metadata.
- Một API legacy dùng Gson/JSON để đọc cấu hình nhập.
- Một thư viện native nhỏ có thể được gọi từ bridge Java/Kotlin.
- Release bundle bật R8; bản debug thường không minify.

Ví dụ chẩn đoán giả lập:

| Luồng | Debug | Release minified | Dấu hiệu |
| --- | --- | --- | --- |
| Compose notes list | OK | OK | Không cần suy “Compose phải keep toàn bộ” |
| Room list/query | OK | OK | Codegen/consumer rules phù hợp |
| Legacy CSV importer | OK | Crash | `ClassNotFoundException` khi load bằng tên |
| Legacy JSON settings | OK | Trường null | Có thể mất field/annotation/name; phải xác minh |
| WorkManager upload | OK | OK hoặc lỗi sau update | Phân biệt DI/factory/renamed Worker |
| JNI compatibility | OK | Có thể `UnsatisfiedLinkError` | Kiểm tra symbol/native registration |

**Không** tự suy mọi lỗi release là R8. Nguyên nhân khác gồm khác `BuildConfig`, network security config, thiếu resource theo variant, backend environment, targetSdk restrictions, signing hoặc dependency packaging. Cần chứng minh **minification là biến phân biệt**.

## 3. R8 thật sự làm những gì?

R8 là công cụ tối ưu mã trong Android build pipeline. Khi minify, R8 có thể:

- **Shrinking:** loại class, method, field mà phân tích tĩnh cho rằng không reachable.
- **Optimization:** inline, devirtualize, constant folding và biến đổi khác tùy phiên bản.
- **Obfuscation:** đổi tên class/member để giảm metadata.
- **Tái cấu trúc:** gộp và biến đổi class/method khi an toàn theo phân tích.

```mermaid
flowchart TD
    A[Kotlin/Java + generated code] --> B[R8 Android build]
    C[Manifest + framework entry points] --> B
    D[Library consumer rules] --> B
    E[App keep rules] --> B
    B --> G[DEX shrink/optimize/obfuscate]
    G --> H[Release APK/AAB]
    B --> I[mapping.txt và báo cáo]
    H --> J[Device tests và Play delivery]
```

### 3.1. R8 không phải resource shrinker

Resource shrinking là bước khác trong Android Gradle Plugin, có thể phối hợp với R8 để loại resources không dùng. **Keep rule mã Java/Kotlin không thay việc giữ `@drawable`/`@layout` truy cập bằng tên động**. Hai vấn đề được tách ở phần sau.

### 3.2. R8 không thể biết mọi hợp đồng runtime

Lời gọi Kotlin trực tiếp:

```kotlin
val importer = CsvNoteImporter()
importer.importText("A", "a,b")
```

được compiler và R8 phân tích reachability. Nhưng:

```kotlin
val pluginName = configuration.importerClassName
val importerClass = Class.forName(pluginName)
val importer = importerClass
    .asSubclass(NoteImporter::class.java)
    .getDeclaredConstructor()
    .newInstance()
```

lấy **tên lớp ở runtime**. Nếu rule/tooling khác không thông báo, R8 không thể dự đoán mọi giá trị chuỗi hợp lệ. Class hoặc constructor có thể bị loại/đổi tên, do đó có nhu cầu keep rule.

### 3.3. Keep rule là ngoại lệ đối với tối ưu

Càng giữ nhiều, R8 càng ít cơ hội shrinking/optimization/obfuscation. Mỗi rule nên có **lý do, owner, tính năng phụ thuộc, phép kiểm**, thay vì một khối copy từ Internet không ai biết tại sao còn tồn tại.

## 4. Cấu hình Gradle: bật minification có chủ đích

Ví dụ module `:app` với Android Gradle Plugin tương thích:

```kotlin
// app/build.gradle.kts — khung minh họa.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.notes"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.notes"
        minSdk = 26
        targetSdk = 35
    }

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

Đây là **khung minh họa**, không phải khuyến nghị đặt cố định API 35 trong mọi dự án. Phải chọn `compileSdk/targetSdk/minSdk` và phiên bản AGP/Kotlin theo module thật. Nếu dự án dùng plugin aliases/version catalog, giữ cấu hình đó thay vì thay toàn bộ `plugins`.

### 4.1. Các cờ làm gì?

| Cấu hình | Ý nghĩa |
| --- | --- |
| `isMinifyEnabled = true` | Bật R8 code shrinking/optimization/obfuscation cho variant |
| `isShrinkResources = true` | Yêu cầu resource shrinking theo AGP/build setup |
| `proguard-android-optimize.txt` | Rules mặc định tối ưu do Android build tools cung cấp |
| `proguard-rules.pro` | Rules riêng của app |
| `consumerProguardFiles` | Rules thư viện gửi tới app tiêu thụ |
| `release` | Variant cần kiểm thử với cấu hình gần sản phẩm |

Không đặt `isMinifyEnabled = false` cho production chỉ để né crash, trừ khi đó là biện pháp khôi phục tạm thời đã được duyệt. Mục tiêu bài là sửa căn nguyên và giữ lợi ích tối ưu.

### 4.2. Vì sao cần test minified variant?

Nếu QA chỉ cài `debug` còn user nhận `release` đã R8, QA bỏ sót lỗi runtime reflection. Cần một **release-like minified test variant** dùng test signing key và mock backend, không cho PR/CI kiểm thử tiếp xúc upload key production.

## 5. Ba nguồn rules và quyền sở hữu

R8 rules có thể đến từ:

1. **Android/AGP defaults:** entry points hệ thống và rules chung.
2. **Libraries/AndroidX dependencies:** consumer rules được đóng gói trong AAR/JAR và áp dụng theo build tooling.
3. **Application rules:** `proguard-rules.pro` do đội app sở hữu, chỉ thêm nhu cầu riêng chưa được mặc định/thư viện bao phủ.

### 5.1. Thư viện biết contract của nó

Nếu thư viện dùng reflection để tạo adapter/worker, tác giả thư viện nên cung cấp consumer rules. Trước khi thêm rules cho Room, Retrofit, Moshi, Hilt hoặc WorkManager, kiểm tra versions/consumer rules đã có.

### 5.2. Không chữa library code bằng wildcard app

SDK release crash do thiếu class optional có thể cần update SDK, thêm dependency hoặc sửa cách dùng. `-keep class com.sdk.** { *; }` có thể che triệu chứng mà không sửa missing class. Đừng “giải quyết” missing dependency bằng giữ tất cả.

## 6. Cú pháp cơ bản của rules

```proguard
# Giữ một class cụ thể và public no-arg constructor.
-keep class com.example.notes.importer.CsvNoteImporter {
    public <init>();
}
```

Một rule gồm directive (`-keep`), class specification, member specification trong `{ ... }` và modifiers tùy chọn (`allowobfuscation`, `allowoptimization`, `allowshrinking`). Wildcards có ích khi giải quyết nhiều class cùng hợp đồng, nhưng phải giới hạn phạm vi.

### 6.1. Từ hẹp đến rộng

| Rule | Mức độ | Nhận xét |
| --- | --- | --- |
| Một class + một constructor | Hẹp | Đủ cho nhiều `Class.forName` + `newInstance` |
| Một class + một method reflective | Hẹp | Dùng với `getDeclaredMethod` |
| Annotated fields trong một DTO | Hẹp vừa | Reflective serializer cụ thể |
| Toàn package `com.example.notes.importer.**` | Rộng | Giữ cả lớp không còn dùng |
| `-keep class ** { *; }` | Cực rộng | Gần như triệt tiêu shrinking |
| `-dontwarn **` | Tắt warning toàn cục | Không phải keep; che thiếu dependency |

### 6.2. Hai hợp đồng reflection khác nhau

Nếu runtime chỉ gọi `Class.forName(dynamicName).getDeclaredConstructor().newInstance()`, nó cần **class và constructor** còn đúng. Nếu sau đó gọi `getDeclaredMethod("parse", String::class.java)`, thì **method parse với tên/chữ ký xác định** cũng trở thành runtime contract.


## 7. Phân biệt bốn họ keep directives

| Directive | Tác dụng chính | Điều không bảo đảm |
| --- | --- | --- |
| `-keep class X { ... }` | Giữ class X và members được liệt kê theo default constraints | Không tự hiểu một runtime protocol không được mô tả |
| `-keepclassmembers class X { ... }` | Giữ members nêu ra **nếu class X sống sót** | **Không** tự giữ class X |
| `-keepclasseswithmembers class X { ... }` | Giữ class **khi class khớp các member specifications** | Không phải lựa chọn tốt nếu không có điều kiện members |
| `-keepnames class X` | Giữ tên nếu class còn tồn tại | **Không** ngăn class bị shrink |

R8 là trình tối ưu liên tục phát triển; điều kiện cuối cùng cần kiểm trên **build variant và dependency versions** của ứng dụng thật.

### 7.1. `-keep class X` khác `-keep class X { *; }`

```proguard
# Giữ class identity, nhưng không yêu cầu giữ mọi member.
-keep class com.example.notes.importer.CsvNoteImporter

# Giữ class và mọi member: rộng hơn nhiều.
-keep class com.example.notes.importer.CsvNoteImporter {
    *;
}
```

Nếu runtime cần constructor, khai rõ constructor. **Đừng suy `-keep class X` không có member block sẽ tự bảo đảm mọi constructor hay method còn đúng tên/chữ ký.**

### 7.2. Đọc rule từ góc nhìn một người mới

```proguard
-keep class com.example.notes.importer.CsvNoteImporter {
    public <init>();
}
```

Đọc thành câu: “Cần lớp có tên JVM này còn tồn tại, và giữ public no-argument constructor; các members khác có thể được tối ưu nếu không có lý do khác để giữ”. Không đọc thành “tắt R8 cho toàn package”.

## 8. Modifiers: mở lại một số phép tối ưu khi an toàn

| Modifier | Điều cho phép | Cẩn trọng |
| --- | --- | --- |
| `allowshrinking` | Phần tử có thể bị xóa nếu R8 thấy không cần | Sai với class chỉ được load từ dynamic string |
| `allowobfuscation` | Tên có thể được đổi | Sai nếu `Class.forName`/`getDeclaredMethod` cần tên gốc |
| `allowoptimization` | R8 có thể tối ưu code dù có keep directive | Cần kiểm chứng optimization không thay runtime contract |

### 8.1. Ví dụ chỉ giữ field, cho phép đổi tên JVM field

```proguard
# JSON key do @SerializedName quyết định,
# không phụ thuộc tên JVM của field.
-keepclassmembers,allowobfuscation class com.example.notes.network.LegacyNoteDto {
    @com.google.gson.annotations.SerializedName <fields>;
}
```

Rule này **không giữ class nếu class có thể bị shrink vì lý do khác**. Nó hợp lý khi `LegacyNoteDto::class.java` được tham chiếu trực tiếp và Gson dùng đúng các annotated fields. Runtime annotations còn phải được giữ theo consumer rules/`-keepattributes`.

### 8.2. Một rule nhìn “đã keep” nhưng không đủ cho reflection

```proguard
# PHẢN VÍ DỤ khi loader dùng tên class từ server.
-keep,allowshrinking class com.example.notes.importer.CsvNoteImporter
```

`allowshrinking` cho phép xóa class không có static reachability. Nếu chỉ có chuỗi runtime, bạn vừa bỏ điều cần bảo đảm.

### 8.3. Khi nào `allowobfuscation` phù hợp?

Nếu chỉ serializer đọc field có `@SerializedName`, tên field JVM có thể đổi mà JSON vẫn dùng annotation value. Nhưng nếu runtime gọi `Class.forName("com.example.notes.importer.CsvNoteImporter")`, phải giữ đúng class name. **Hợp đồng quyết định modifier**, không phải sở thích giảm kích thước.

## 9. Tình huống 1 — plugin CSV được nạp bằng tên

Một plugin được gọi từ metadata cũ:

```kotlin
package com.example.notes.importer

interface NoteImporter {
    fun importText(
        accountId: String,
        text: String
    ): List<String>
}

class CsvNoteImporter : NoteImporter {
    override fun importText(
        accountId: String,
        text: String
    ): List<String> =
        text.lineSequence().toList()
}
```

Loader:

```kotlin
fun createImporter(
    configuredClassName: String
): NoteImporter {
    val importerClass =
        Class.forName(configuredClassName)
            .asSubclass(NoteImporter::class.java)

    return importerClass
        .getDeclaredConstructor()
        .newInstance()
}
```

**Dữ kiện:** `configuredClassName` đến từ cấu hình plugin và không là class literal trong mã app. Tên JVM là một contract của plugin catalog.

### 9.1. Rule targeted

```proguard
# Class.forName(dynamic name) + zero-arg constructor.
-keep class com.example.notes.importer.CsvNoteImporter {
    public <init>();
}
```

Nếu sau khi tạo, app gọi `importText` **qua interface `NoteImporter`**, R8 có thể thấy lời gọi interface và giữ implementation cần thiết. Không mặc định giữ toàn bộ private helpers. Nếu một SDK gọi method bằng string reflection, thêm member ở phần 10.

### 9.2. Kiến trúc tốt hơn: tránh tên JVM trong runtime config

```kotlin
fun createImporterById(
    importerId: String
): NoteImporter = when (importerId) {
    "csv" -> CsvNoteImporter()
    else -> error("Không hỗ trợ importer")
}
```

R8 thấy constructor trực tiếp, có thể đổi tên class mà không phá contract `"csv"`. ID nghiệp vụ ổn định hơn tên JVM; đôi khi **giảm reflection** là cách thu hẹp keep rules tốt nhất.

## 10. Tình huống 2 — reflection tới một method cụ thể

Một SDK cũ gọi:

```kotlin
val clazz = Class.forName(dynamicName)
val instance = clazz
    .getDeclaredConstructor()
    .newInstance()

val parsed = clazz.getDeclaredMethod(
    "parse",
    String::class.java
).invoke(instance, rawText)
```

Và lớp mục tiêu:

```kotlin
package com.example.notes.importer

class LegacyTextParser {
    fun parse(text: String): String =
        text.trim()

    fun unusedInternalHelper(): Int = 42
}
```

### 10.1. Rule hẹp đúng contract

```proguard
-keep class com.example.notes.importer.LegacyTextParser {
    public <init>();
    public java.lang.String parse(java.lang.String);
}
```

Giữ tên lớp, constructor và **đúng method `parse(String): String`**. Không bắt buộc `unusedInternalHelper` sống nếu không có caller khác.

### 10.2. Nếu class đã chắc chắn reachable theo đường khác

```proguard
-keepclassmembers class com.example.notes.importer.LegacyTextParser {
    public java.lang.String parse(java.lang.String);
}
```

Chỉ dùng nếu class đã sống vì một lý do độc lập. Rule members **không sửa** lỗi `ClassNotFoundException` do lớp chỉ được load từ dynamic string.

## 11. Tình huống 3 — Gson reflection và tên trường JSON

Một API legacy trả:

```json
{
  "note_id": "N01",
  "title": "Ghi chú A"
}
```

DTO dùng Gson:

```kotlin
package com.example.notes.network

import com.google.gson.annotations.SerializedName

class LegacyNoteDto {
    @field:SerializedName("note_id")
    var noteId: String? = null

    @field:SerializedName("title")
    var title: String? = null
}
```

Tại call site:

```kotlin
val dto: LegacyNoteDto =
    gson.fromJson(jsonText, LegacyNoteDto::class.java)
```

**Ý nghĩa:** Gson có thể dựa reflection để truy cập fields; `@SerializedName` là tên JSON mong đợi. Nếu R8 xóa các field chỉ được đọc bằng reflection hoặc annotation runtime không còn, dữ liệu có thể sai.

### 11.1. Chỉ viết rule bổ sung khi consumer rules chưa đủ

```proguard
# Minh họa targeted cho app-specific DTO.
-keepclassmembers,allowobfuscation class com.example.notes.network.LegacyNoteDto {
    @com.google.gson.annotations.SerializedName <fields>;
}
```

Tại đây:

- `LegacyNoteDto` đã được call site nhắc bằng class literal.
- Rule giữ annotated fields nếu class còn.
- `allowobfuscation` cho phép JVM field name đổi, vì Gson đọc `@SerializedName("note_id")`.
- Phải xác minh runtime annotation retention theo thư viện/consumer rules. Ví dụ khi **thực sự cần** giữ annotation:

```proguard
# Chỉ bổ sung các attributes đã xác định cần thiết.
-keepattributes *Annotation*
```

**Không** tự thêm `-keep class com.example.notes.network.** { *; }`. Với phiên bản Gson hiện đại có consumer rules tương ứng, có thể **không cần** thêm app rule nào. Phải đọc release crash/behavior và test DTO sau R8.

### 11.2. Constructor và Kotlin default values

Gson phản chiếu trên các fields/constructors có thể bỏ qua Kotlin constructor hoặc dùng fallback instantiation tùy model/phiên bản. Do đó ví dụ dùng class với default-initialized nullable vars cho dễ hiểu; **không** xem keep rule như công cụ bảo đảm non-null validation, constructor invariant, data migration hoặc server schema.

### 11.3. Nếu không có `@SerializedName`

```kotlin
class FragileDto {
    var noteId: String? = null
}
```

Nếu server dùng JSON key `"noteId"` mà Gson dùng **JVM field name**, obfuscation có thể thay tên và làm mapping sai. Các lựa chọn: thêm `@SerializedName` ổn định hoặc giữ tên field bằng rule hẹp:

```proguard
-keepclassmembers class com.example.notes.network.FragileDto {
    java.lang.String noteId;
}
```

Đây là compatibility workaround. Ưu tiên contract serialization rõ ràng; đừng giữ nguyên tên mọi field của mọi entity chỉ vì một DTO.

## 12. Reflection vào generic signatures và runtime annotations

Một số SDK đọc:

- `clazz.genericSuperclass` hoặc `getGenericInterfaces()`.
- `ParameterizedType`, generic type arguments.
- Annotations của class/method/field lúc runtime.
- Nested class metadata để suy kiểu.
- Interface generic của adapter tạo phản chiếu.

Nếu bị R8 loại metadata cần cho reflection, class và method có thể **vẫn tồn tại** nhưng SDK suy kiểu sai.

### 12.1. Các attribute thường gặp

```proguard
# Ví dụ minh họa; chỉ giữ khi thư viện cần.
-keepattributes Signature
-keepattributes InnerClasses,EnclosingMethod
-keepattributes *Annotation*
```

Không có một lời khuyên “luôn bật hết” vì retention/impact phụ thuộc SDK và cách parser hoạt động. Kiểm tra consumer rules trước, và dùng test release-minified để chứng minh cần từng loại metadata.

### 12.2. Cảnh báo về TypeToken

```kotlin
val type = object :
    com.google.gson.reflect.TypeToken<List<LegacyNoteDto>>() {}.type
```

Đường code này dựa generic signature để biểu diễn `List<LegacyNoteDto>`. Nếu metadata bị loại và consumer rules không bao quát, việc parse có thể hỏng. Hãy kiểm tra **Gson version + bundled consumer rules** và test đúng `TypeToken` trên minified build, thay vì copy một rule TypeToken wildcard từ hướng dẫn đã cũ.

### 12.3. Không dùng `-keepattributes` thay keep class

Giữ `Signature` không tự giữ lớp chỉ xuất hiện trong dynamic `Class.forName`. Ngược lại, giữ class có thể vẫn không giữ metadata phản chiếu. Hai loại contract cần được chứng minh riêng.

## 13. Moshi và kotlinx.serialization: cách build model ảnh hưởng rules

| Serializer | Mô hình phổ biến | Tác động keep rules |
| --- | --- | --- |
| Gson reflection | Đọc fields/annotations bằng reflection | Kiểm tra consumer rules, field names/annotations |
| Moshi reflection | Reflection/Kotlin adapter tùy version | Có thể cần targeted keep rules cho reflective DTO |
| Moshi codegen | Generated adapter tại build time | Thường giảm nhu cầu reflection keep; phải kiểm đúng config |
| kotlinx.serialization | Compiler plugin sinh serializer | Thường không cần giữ toàn DTO chỉ để parse JSON |
| Handwritten parser | Gọi code trực tiếp | R8 thấy reachability nếu không có dynamic plugin loading |

### 13.1. Lời khuyên chọn công nghệ

Chọn serializer theo nhu cầu schema, code generation, Kotlin nullability, performance và bảo trì. Đừng “thay toàn bộ Gson bằng kotlinx.serialization chỉ để khỏi viết keep rule” nếu migration tạo lỗi lớn. Trước hết phải xác định **DTO nào**, API response nào và test release nào đang fail.

### 13.2. Không suy plugin tự sinh mọi rule

Kể cả generated serializers, app vẫn có thể dùng reflection string ở đường khác — ví dụ loader chọn serializer bằng fully-qualified class name từ remote config. **Có codegen không đồng nghĩa mọi reflection đã biến mất.**

## 14. Retrofit, OkHttp và reflective API interfaces

Retrofit dùng interface/annotations/proxy để mô tả endpoints, có các consumer keep rules phù hợp phiên bản thư viện. Ví dụ:

```kotlin
interface NotesApi {
    @retrofit2.http.GET("notes")
    suspend fun getNotes():
        retrofit2.Response<List<LegacyNoteDto>>
}
```

Không mặc định:

```proguard
# PHẢN VÍ DỤ:
-keep class retrofit2.** { *; }
-keep interface com.example.notes.** { *; }
```

Khi release gặp lỗi đọc annotation/signature, phải:

1. Xác định stack là Retrofit interface, converter hay DTO serializer.
2. Kiểm tra Retrofit/converter/OkHttp dependency versions và consumer rules.
3. Kiểm tra `Signature`, method annotations và coroutine generic metadata thật sự được đọc.
4. Chỉ thêm rule cho **API interface/model cụ thể** nếu thư viện không xử lý đầy đủ.
5. Test lời gọi API thực với MockWebServer trên build minified.

Đừng dùng `-dontwarn retrofit2.**` để nuốt một `NoSuchMethodError` do dependency mismatch. Warning là tín hiệu cần phân loại, không tự là root cause.

## 15. Room, Hilt, Compose và WorkManager: tránh giữ cả framework

| Thành phần | Cơ chế chính | Tư duy đúng |
| --- | --- | --- |
| Room | Annotation processing/KSP tạo DAO/Database code | Kiểm tra codegen và consumer rules; không giữ mọi Entity |
| Hilt/Dagger | Generated dependency graph/factory | Kiểm tra Hilt plugin/factories trước khi giữ package DI |
| Jetpack Compose | Compiler transforms và runtime | Không viết `-keep class androidx.compose.** { *; }` |
| ViewModel/StateFlow | Gọi trực tiếp, lifecycle libraries | Không giữ toàn ViewModel vì chỉ “có state” |
| WorkManager | Worker class creation/factory, persisted work | Kiểm tra tên Worker, factory, consumer rules, update compatibility |
| Retrofit/OkHttp | Interface reflection/HTTP runtime | Kiểm tra bundled consumer rules và DTO/converter |

### 15.1. Sự cố do không có generated code khác R8

Nếu release báo thiếu `Hilt_NotesApplication` hoặc Room `NotesDatabase_Impl`, phải kiểm plugin/KSP/KAPT, variant source sets, generated artifact hoặc dependency configuration. Không giả định ngay “R8 xóa generated class” khi lỗi đã tồn tại từ compile/build.

### 15.2. Vì sao không giữ tất cả Room entities?

Room query có thể tạo column mapping từ generated code, không luôn cần reflective field names. Nếu bạn thêm `-keep class com.example.notes.db.** { *; }` chỉ vì Room tồn tại, bạn đang đánh đổi footprint mà không có chứng cứ. **Ngoại lệ**: một entity đồng thời được legacy Gson reflective serializer dùng; lúc đó keep đúng **DTO/field contract** (tốt hơn tách entity khỏi network DTO), không giữ toàn Room.


## 16. WorkManager: Worker class được tạo thế nào?

WorkManager có thể lưu thông tin work vào database để chạy lại sau process death, app restart hoặc constraint thay đổi. `Worker`/`CoroutineWorker` có thể được tạo qua `WorkerFactory` hoặc cơ chế mặc định dựa tên class và constructor.

Ví dụ **không dùng Hilt**:

```kotlin
package com.example.notes.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class UploadPendingNotesWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        // Đọc Room outbox, gửi mutation,
        // ACK bằng transaction sau khi server xác nhận.
        return Result.success()
    }
}
```

**Ví dụ `doWork` chỉ là skeleton**; production phải có xử lý account, network, retry, idempotency/ACK. Không gửi mutation bằng token của tài khoản B khi row thuộc A.

### 16.1. Consumer rules trước, app rule sau

WorkManager/AndroidX cung cấp các hỗ trợ và consumer rules khác nhau theo phiên bản. Nếu đã có factory và rules đầy đủ, không cần thêm gì chỉ vì lớp này kế thừa `CoroutineWorker`.

Khi thực sự có **runtime contract phải bảo toàn class/constructor name** và điều tra cho thấy nó chưa được cover, một rule có thể là:

```proguard
# Chỉ thêm sau khi xác nhận cần thiết.
-keep class com.example.notes.sync.UploadPendingNotesWorker {
    public <init>(android.content.Context, androidx.work.WorkerParameters);
}
```

Nếu Worker dùng `@HiltWorker`, constructor có thể là assisted injection, factory được sinh tự động và giữ theo một contract khác. **Đừng copy rule cho constructor trên vào Hilt Worker** rồi cho rằng đã sửa DI.

### 16.2. Lỗi sau nâng phiên bản không nhất thiết là shrink

Giả sử v1 đã lưu `worker_class_name` vào WorkDatabase, v2 đổi package/class mà không migrate công việc cũ. Worker từ v1 còn pending, v2 không tìm thấy tên cũ — ngay cả khi v2 đã được giữ class mới bằng rule. Đây là **vấn đề compatibility dữ liệu bền**, không chỉ optimization.

Cách xử lý có thể là giữ class alias/adapter với tên cũ trong một thời gian, xây migration/cancel-and-reschedule an toàn theo chính sách, hoặc bảo đảm WorkManager consumer rules giữ tên tương thích. Cần kiểm thử bằng **upgrade với WorkSpec thật còn pending**, không chỉ fresh install.

### 16.3. Cần kiểm những gì cho Worker?

- WorkManager khởi tạo đúng `WorkerFactory` của Hilt/manual DI.
- WorkRequest có constraints, unique work policy, inputData hợp lệ.
- Room outbox vẫn giữ mutation khi Worker không khởi tạo được.
- Retry không tạo mutation mới với ID khác một cách vô thức.
- Lớp Worker mới hoặc alias cũ tương thích WorkDatabase qua cập nhật app.
- Release minified trên thiết bị có thể thực sự instantiate Worker và chạy đến kết quả có xác nhận.

## 17. JNI/native bridge và tên symbol

Một thư viện native có thể liên kết native method bằng **tên Java/JNI symbol**. Nếu class/method JVM bị obfuscate, bridge tên cũ có thể không còn khớp.

Kotlin:

```kotlin
package com.example.notes.nativebridge

class LegacyNativeBridge {
    external fun nativeHash(
        input: ByteArray
    ): ByteArray
}
```

Native method có thể được cung cấp trong `libnotescrypto.so` qua JNI tên kiểu `Java_com_example_notes_nativebridge_LegacyNativeBridge_nativeHash`.

### 17.1. Rule targeted nếu tên JNI là contract

```proguard
# Giữ tên class và đúng native method cần ABI cũ.
-keep class com.example.notes.nativebridge.LegacyNativeBridge {
    public native byte[] nativeHash(byte[]);
}
```

Không cần giữ `com.example.notes.**` hay mọi class trong module. Phải kiểm tra JNI library thực tế có dùng symbol-by-name hay `RegisterNatives` với bảng mapping runtime; cơ chế đăng ký khác nhau sẽ có ràng buộc tên khác nhau.

### 17.2. `UnsatisfiedLinkError` có nhiều nguyên nhân

| Nguyên nhân | Biểu hiện | Giải pháp |
| --- | --- | --- |
| Class/method obfuscate không khớp symbol | Không tìm được native entry | Preserve names theo contract |
| `.so` không đóng gói cho ABI thiết bị | Không load được thư viện | Kiểm tra packaging, ABI splits |
| `System.loadLibrary` thiếu/sai | Lỗi load trước khi gọi method | Kiểm tra initializer/name |
| Chữ ký JNI khác type/calling convention | Runtime không tìm đúng overload | Kiểm tra signature/headers |
| Native library crash | SIGSEGV/abort | Native symbols/tombstone, không chỉ keep rule |

**Không** thêm `-keep` để “sửa” thư viện `.so` không được đóng gói. Đó là vấn đề Android packaging/ABI.

## 18. App Components, Manifest và startup entry points

Android system có thể instantiate `Activity`, `Service`, `BroadcastReceiver`, `ContentProvider` dựa manifest. Android Gradle Plugin/R8 xét các entry points/framework contracts và rules từ manifest theo công cụ.

Ví dụ:

```xml
<application
    android:name=".NotesApplication">
    <service
        android:name=".sync.SyncForegroundService"
        android:exported="false" />
</application>
```

**Không** mặc định cần:

```proguard
# PHẢN VÍ DỤ RỘNG:
-keep class * extends android.app.Activity { *; }
-keep class * extends android.app.Service { *; }
```

Nếu release không tạo được một component, kiểm tra:

1. `AndroidManifest.xml` **sau manifest merge** của đúng variant.
2. `android:name`, package/namespace và component enabled/exported flags.
3. R8/AGP/consumer rules đã giữ entry point phù hợp.
4. Component thực sự có constructor/lifecycle signature Android yêu cầu.
5. Dependency và dynamic feature module có chứa class không.
6. Minified run và logcat stack cụ thể.

Khi cần bổ sung rule vì custom startup/reflection không được mặc định bao phủ, keep chính xác component và member contract, không cả `android.app.`.

## 19. Annotation-driven plugin discovery

Một thư viện có thể scan class annotations bằng reflection ở runtime:

```kotlin
@Target(AnnotationTarget.CLASS)
@Retention(AnnotationRetention.RUNTIME)
annotation class NotePlugin(
    val format: String
)

@NotePlugin("csv")
class CsvNoteImporter : NoteImporter {
    override fun importText(
        accountId: String,
        text: String
    ): List<String> = text.lines()
}
```

Nếu scan classpath tại runtime bằng tên dynamic và annotation:

- Phải bảo đảm class ứng viên **còn** để được tìm.
- Cần runtime annotation metadata còn.
- Nếu loader gọi public no-arg constructor, constructor phải còn.
- Không giữ toàn bộ mã không có `@NotePlugin` chỉ vì package importer chứa nhiều helpers.

Một rule theo annotation có thể được dùng khi thư viện/tooling hỗ trợ pattern phù hợp; nhưng nếu chỉ **một plugin** cần ở app, rule hẹp theo tên class như phần 9 dễ audit hơn. Nếu có hàng trăm plugins, **generated registry** ở compile time thường dễ kiểm soát shrinking, versioning và lazy loading hơn runtime classpath scanning.

## 20. `@Keep` annotation: thuận tiện nhưng không phải câu trả lời mặc định

AndroidX cung cấp `androidx.annotation.Keep`. Nếu sử dụng đúng dependency/build tooling, annotation có thể biểu đạt intent giữ một element.

```kotlin
import androidx.annotation.Keep

@Keep
class LegacyEntryPoint {
    @Keep
    fun launchLegacyMode(): Boolean = true
}
```

**Cảnh báo:**

- Một annotation ở mức **class** có thể giữ rộng hơn rule chỉ cần một method.
- Cần kiểm tra consumer/default rules và compiler phiên bản thực nhận `@Keep` ra sao.
- Annotation làm source code phụ thuộc AndroidX tooling; app có thể ưu tiên file keep rules để phân tách nghiệp vụ khỏi packaging.
- `@Keep` không thay test runtime reflection sau R8 và không sửa thư viện thiếu dependency.
- Nếu annotation là API của một library được publish, cần đánh giá tính tương thích cho người tiêu thụ.

**Lựa chọn theo bằng chứng:** Nếu chỉ một constructor/method dùng tên chuỗi, một rule cụ thể thường dễ review hơn đánh dấu `@Keep` cho cả class.

## 21. Sự khác nhau giữa app rule và consumer rule khi viết library

Nếu đội Notes Offline tạo **thư viện Android** `:legacy-importer` để nhiều apps dùng, rule cần đi kèm thư viện nếu contract runtime nằm trong chính nó.

```kotlin
// build.gradle.kts của một Android library module
plugins {
    id("com.android.library")
}

android {
    defaultConfig {
        consumerProguardFiles(
            "consumer-rules.pro"
        )
    }
}
```

Ví dụ `consumer-rules.pro`:

```proguard
# Thư viện đảm bảo class này có thể được nạp bởi
# runtime plugin registry thông qua tên JVM đã công bố.
-keep class com.example.notes.importer.CsvNoteImporter {
    public <init>();
}
```

### 21.1. Không lạm dụng consumer rules

Một library publish rules `-keep class com.example.** { *; }` ép **mọi app tiêu thụ** giữ rất nhiều class. Đó là gánh nặng dài hạn. Library author nên:

- Phân biệt entry points phản chiếu với implementation gọi tĩnh.
- Viết rule hẹp theo API contract thật.
- Có **test app consumer minified** trong CI.
- Kiểm tra khi đổi version library/AGP/R8.
- Ghi lý do và đường test bên cạnh rule, để có thể gỡ khi không còn reflection.

### 21.2. Đừng copy consumer rule vào app khi đã áp dụng

Trùng rule thường không tạo thêm lợi ích nhưng khiến team tưởng rule tự viết là lý do hoạt động đúng. Khi cần chẩn đoán, xem effective configuration/bundled consumer rules theo tooling hiện hành, sau đó chỉ giữ phần thiếu.

## 22. Dynamic feature, plugin APK và class loader

Android App Bundle có thể chứa dynamic feature modules. Một class không tồn tại tại thời điểm loader gọi có thể vì **module chưa được cài**, không phải R8 đã loại.

Các tình huống khác nhau:

| Nguồn class | Rủi ro | Cách phân biệt |
| --- | --- | --- |
| Base module, static call | R8 có thể tối ưu đúng | Check mapping/release |
| Base module, dynamic name | Thiếu reachability/tên giữ | Targeted keep rule |
| On-demand dynamic feature chưa install | ClassLoader không thấy class | Kiểm tra Play Feature Delivery/install |
| External plugin APK/classloader | Khác loader và trust boundary | Kiểm packaging/loading/permission |
| Worker persisted từ version cũ | Đổi class name giữa versions | Upgrade/migration compatibility |

Không thêm `-keep class **` để sửa dynamic feature chưa tải. Và không tải executable code tùy ý từ server vì muốn “thêm plugin” nếu chính sách Google Play và yêu cầu bảo mật không cho phép; static registry thường phù hợp hơn với nhiều ứng dụng.

## 23. Làm sao biết rule nào đang giữ class?

Một rule lớn có thể khiến toàn bộ package tồn tại. R8 có tùy chọn chẩn đoán như `-whyareyoukeeping`, giúp truy nguyên **vì sao class/member đang được giữ**.

```proguard
# Diagnostic, không cần giữ vĩnh viễn:
-whyareyoukeeping class com.example.notes.importer.CsvNoteImporter
```

Khi chạy minified build trên phiên bản R8 hỗ trợ, xem output chẩn đoán để tìm:

- Root/keep rule trực tiếp.
- Chuỗi reachability từ call site.
- Consumer rule từ library.
- Một default rule hay annotation giữ class.

### 23.1. Kiểm “đang giữ” không đồng nghĩa “nên giữ”

Nếu `-whyareyoukeeping` cho thấy một wildcard từ app đang giữ `CsvNoteImporter`, đó là bằng chứng rule **đang tác dụng**, không chứng minh wildcard **cần thiết**. Thu hẹp theo class/constructor rồi chạy lại test release.

### 23.2. `-printusage` chỉ là công cụ phân tích

```proguard
# Chỉ dùng trên diagnostic build nếu R8/tooling hỗ trợ.
-printusage build/reports/r8-unused.txt
```

Báo cáo removal có thể giúp phân biệt class bị shrink hay chỉ đổi tên. **Đường output phải phù hợp Gradle working directory**, và không nên cam kết tất cả versions báo cáo cùng nội dung/định dạng. Xử lý report như build artifact nội bộ, không cần publish cùng AAB.

## 24. `mapping.txt`: đổi tên gì, retrace thế nào?

AGP thường sinh mapping cho build minified tại đường dẫn dạng:

```text
app/build/outputs/mapping/release/mapping.txt
```

Ví dụ minh họa:

```text
com.example.notes.importer.LegacyTextParser -> a.b:
    java.lang.String parse(java.lang.String) -> c
com.example.notes.network.LegacyNoteDto -> a.d:
    java.lang.String noteId -> e
```

`mapping.txt` giúp liên hệ class/member obfuscated với symbol nguồn. Nhưng mapping chỉ phản ánh **một build version**; nó không đảm bảo class đã bị xóa sẽ có mapping entry.

### 24.1. Khi nào dùng Retrace?

Log crash release:

```text
java.lang.IllegalStateException: Cannot create importer
 at a.b.c(Unknown Source:12)
```

Dùng **Retrace**/Android Studio deobfuscation với đúng mapping của **versionCode/build đó** để khôi phục stack. Với Google Play, cấu hình upload mapping/debug symbols theo pipeline crash reporting và Play Console. Không dùng mapping của version mới để diễn giải crash của version cũ.

### 24.2. Mapping không phải public README

Mapping có tên class/method nội bộ, nên có thể tăng khả năng reverse engineering nếu phát tán. Quy định **access, retention, encryption và association với build ID**. Không chứa upload signing private key trong mapping, nhưng vẫn là artifact nhạy cảm với quy trình phát hành và điều tra.

### 24.3. Không nhầm mapping với root-cause evidence

R8 đổi `LegacyTextParser` thành `a.b` **có thể hoàn toàn bình thường**. Nếu caller truy cập lớp qua class literal, tên đổi không gây lỗi. Nếu caller dùng dynamic string gốc, đó mới là điều cần keep. Xem **cách gọi runtime** trước khi kết luận “obfuscation là bug”.

## 25. `missing_rules.txt` và missing classes

Khi R8 không giải quyết được một tham chiếu đến class/member, build có thể báo missing class và, tùy phiên bản AGP/R8, xuất tệp gợi ý rules tại:

```text
app/build/outputs/mapping/release/missing_rules.txt
```

Vị trí/định dạng có thể khác theo toolchain. **Đừng copy toàn bộ tệp gợi ý rồi commit không đọc**.

### 25.1. Ba loại tình huống

| Tình huống | Cách xử lý |
| --- | --- |
| Dependency bắt buộc thật sự thiếu | Thêm/sửa dependency, không dùng keep |
| Class optional chỉ có trong môi trường khác | Xác minh SDK contract, có thể cần scoped `-dontwarn` nếu thật sự an toàn |
| Class sống ở dynamic feature/plugin | Kiểm module install, runtime loader, packaging; cân nhắc targeted keep |

### 25.2. `-dontwarn` không tạo class

```proguard
# PHẢN VÍ DỤ: dập mọi warnings.
-dontwarn **
```

`-dontwarn` chỉ điều khiển cảnh báo ở build; nó không làm class thiếu bỗng xuất hiện, không sửa `NoClassDefFoundError` và không ngăn R8 xóa class cần reflection. Với một optional dependency **đã được xác minh** là không dùng trên thiết bị mục tiêu, có thể dùng `-dontwarn com.vendor.OptionalType` **rất hẹp** kèm comment/test. Tránh dùng nó như giải pháp mặc định.

## 26. Chẩn đoán `ClassNotFoundException`, `NoSuchMethodException` và `NoSuchFieldException`

| Runtime symptom | Giả thuyết | Kiểm chứng |
| --- | --- | --- |
| `ClassNotFoundException` | Class shrink/rename, module chưa install, tên config sai | Runtime string, mapping, app bundle module |
| `NoSuchMethodException` | Method shrink/rename/chữ ký khác | `getDeclaredMethod` signature, Kotlin/JVM method shape |
| `NoSuchFieldException` | Field shrink/rename | Reflection field name, DTO rules |
| Gson field trở thành null | Field/annotation name mismatch; model/JSON schema | Test parse với fixture, mapping, annotated fields |
| `ClassCastException` | Tải nhầm class/interface hoặc version mismatch | Loader/contract, dependency versions |
| `UnsatisfiedLinkError` | JNI symbol/ABI/linker/native lib missing | Native loading, ABI splits, names |
| Worker instantiate fail | Factory/DI mismatch; class renamed; persisted WorkSpec | WorkManager logs, upgrade test, consumer rules |
| R8 missing class warning | Dependency/optional API/feature | `missing_rules.txt`, build graph |

### 26.1. Quy trình thử nghiệm đối chứng

Nếu crash chỉ có khi minify:

1. **Giữ nguyên** build inputs/backend/variant ngoài cờ minify khi làm phép thử tạm.
2. Tái hiện lỗi trong minified build và lưu stack/steps.
3. Nếu tắt minify làm lỗi biến mất, có thêm bằng chứng R8 liên quan, nhưng chưa chắc xác định class/method nào.
4. Xem cách truy cập runtime, mapping và consumer rules.
5. Thêm **một rule hẹp**, bật lại minify và chạy cùng hành trình.
6. Nếu pass, thử giảm rule thêm nếu có thể; đảm bảo feature khác không regression.
7. Ghi lý do/test/owner của rule trong source.
8. **Không ship bản chưa minify** làm “fix” cuối cùng nếu không có quyết định release riêng.


## 27. Keep code khác resource shrinking

Giả sử Android app dùng tên drawable động:

```kotlin
val iconName = settings.iconResourceName
val resId = context.resources.getIdentifier(
    iconName, "drawable", context.packageName
)
```

Resource shrinker có thể không suy ra mọi tên động; đây là **vấn đề resource reachability**, không phải thiếu class Java/Kotlin. Một cách là bỏ dynamic names để dùng `R.drawable.` trực tiếp; nếu cần compatibility, giữ **resource cụ thể** bằng công cụ resource keep:

```xml
<!-- app/src/main/res/raw/keep.xml — ví dụ -->
<resources
    xmlns:tools="http://schemas.android.com/tools"
    tools:keep="@drawable/legacy_note_icon" />
```

**Đây là tài liệu giải thích, không yêu cầu tạo file XML trong nhiệm vụ này.** `tools:keep` là hướng dẫn cho resource shrinker, không làm `Class.forName` tìm lại class. Khi AGP resource shrinking thay đổi theo phiên bản, phải kiểm tra behavior cụ thể.

### 27.1. Cần phân biệt rõ hai loại tên động

| Code | Cơ chế | Giải pháp nếu thiếu |
| --- | --- | --- |
| `Class.forName(dynamicName)` | Reflection JVM | Class/member keep hoặc registry tĩnh |
| `Resources.getIdentifier(name, ...)` | Lookup Android resources | Code reference hoặc tools:keep targeted |
| `System.loadLibrary("notescrypto")` | Native .so packaging | ABI/native library configuration |
| `WorkManager` lưu tên Worker | Persisted runtime class identity | Factory/keep/migration/compatibility |
| `@SerializedName("note_id")` | JSON schema key | Runtime annotation/DTO contract |

Một keep rule `-keep class ** { *; }` không giải quyết tất cả các trường hợp trong bảng.

## 28. Đừng tắt optimizer/obfuscator toàn cục

Các lựa chọn như:

```proguard
# PHẢN VÍ DỤ: che nguyên nhân và tăng footprint.
-dontshrink
-dontobfuscate
-dontoptimize
-dontwarn **
```

có thể làm một vấn đề biến mất tạm thời, nhưng không xác định lý do. Một vài công cụ có thể cho phép các cờ này trong cấu hình hiện hành, một số hành vi khác nhau theo R8/AGP; **không dùng như giải pháp mặc định**. Nếu phải cô lập lỗi, thay đổi **một biến** trong một nhánh diagnostic, ghi kết quả rồi quay lại minified production configuration.

### 28.1. Không ép giữ class chỉ vì tên stacktrace khó đọc

`mapping.txt` và Retrace giúp đọc stack crash. Không cần `-keepnames class com.example.notes.**` chỉ để log đẹp; nó hạn chế obfuscation và vẫn không ngăn code bị xóa. Có thể giữ những public API names được sử dụng qua reflection/integration, còn class nội bộ nên để R8 tối ưu.

### 28.2. Không tạo “rule cứu hộ” cho một biểu hiện chưa tái hiện

Nếu release một lần crash từ một thiết bị nhưng không có full stack/variant/dependency version, rule wildcard chỉ tạo ảo giác an toàn. Thay vào đó thu thập metadata phát hành, reproduce trên build có mapping và làm small change có test.

## 29. Chẩn đoán không nên dựa vào cảm giác “debug OK”

Một báo cáo có thể kiểm chứng:

```text
Case: Import CSV của account A
App: Notes Offline, versionCode 180
Device: Android API 35, ABI arm64-v8a
Build:
  debug    minify=false -> OK
  qaMinified minify=true -> FAILED
  release  minify=true -> FAILED

Error:
  java.lang.ClassNotFoundException:
    com.example.notes.importer.CsvNoteImporter

Runtime name:
  configuredClassName =
    com.example.notes.importer.CsvNoteImporter

Evidence:
  - R8 mapping không giữ tên như contract cần.
  - Plugin class chỉ có dynamic loader.
  - Rule broad đã từng được thêm để che lỗi.

Hypothesis:
  R8 không nhìn thấy entry point dynamic.
Fix:
  -keep class ...CsvNoteImporter { public <init>(); }
Validation:
  - qaMinified import CSV thành công.
  - So A/B account ownership, Room transaction.
  - Check classes removed/size delta.
  - Không còn blanket keep rule.
```

### 29.1. Chẩn đoán từng giả thuyết

| Giả thuyết | Phép kiểm |
| --- | --- |
| Class bị shrink | So outputs/R8 reports và runtime class loading |
| Class bị rename | Mapping và tên runtime string |
| Constructor bị remove/rename | Reflection constructor test trên minified app |
| JSON field bị đổi | Parse fixture trên minified vs debug; inspect metadata |
| JNI method bị rename | Native symbol/call path, minified APK trên ABI thật |
| WorkManager factory sai | WorkManager init/factory logs, release worker test |
| Resource bị shrink | Resource ID và packaged APK contents |
| Dependency khác variant | Resolve release runtime classpath và manifest/packaging |

Không “sửa” mọi dòng trong bảng bằng cùng một rule.

## 30. Kiểm thử minified build nhưng không dùng upload key production

Một cách thực hành an toàn là có variant QA giống release ở phần liên quan đến R8 nhưng ký bằng test key.

```kotlin
// app/build.gradle.kts — đoạn bổ sung vào android { ... }.
// Yêu cầu release buildType đã khai như phần 4.
buildTypes {
    create("qaMinified") {
        initWith(getByName("release"))
        matchingFallbacks += listOf("release")

        // Chỉ ký build QA bằng DEBUG/TEST key.
        // Không upload variant này lên Google Play.
        signingConfig =
            signingConfigs.getByName("debug")
    }
}
```

Là ví dụ cần tích hợp vào cùng `android { buildTypes }`, **không thêm một block khác** xung đột trong file thật. Khi xây nhiều product flavors, nên có các tên variants rõ và chọn source sets/config tương ứng. Xác minh `qaMinified` vẫn **bật `isMinifyEnabled=true` và cùng rule files** như release; nếu tắt minify hoặc build config khác thì test không còn đúng mục tiêu.

### 30.1. Một bộ lệnh để người học tự chạy

```bash
# Chỉ là các lệnh gợi ý; không được chạy khi soạn bài.
./gradlew :app:assembleQaMinified
./gradlew :app:bundleRelease

# Chọn đúng máy đã kết nối và APK output thật:
adb install -r app/build/outputs/apk/qaMinified/app-qaMinified.apk
```

`bundleRelease` ở dự án thật cần signing config phù hợp, không chạy trên PR với khóa production. `assembleQaMinified` để test reflection/JSON/JNI/Room/WorkManager bằng **test signing key**. Đường output thay đổi theo AGP/flavors/version; kiểm tra artifact do Gradle sinh thay vì giả định cố định.

### 30.2. Không so QA với release bằng một khác biệt không liên quan

Nếu QA dùng API mock còn release dùng production, có thể khác JSON schema. Với test R8, đặt cùng fixture/đường code, tách khác biệt môi trường và signing. Khi đo performance, QA gần release nhưng debug/profileable status có thể khác; không lấy kết quả benchmark từ variant đã thêm instrumentation nặng làm baseline production.

## 31. Kiểm thử từ AAB, không chỉ một APK cục bộ

Android App Bundle chứa code/resources để Play tạo APKs phù hợp thiết bị. R8 chạy trước khi bundle được phân phối; một lỗi reflective class có thể xuất hiện trên APK split được tạo cho thiết bị.

### 31.1. Mô hình xác minh

```text
Source reviewed + known toolchain
    -> R8 optimize release-like variant
    -> Build AAB / APK for test
    -> Install generated APKs on device/emulator
    -> Exercise reflection/DTO/JNI/Worker flows
    -> Check mapping & crash reports
    -> Measure size/performance
    -> Approve signing/publishing separately
```

### 31.2. Dùng bundletool khi cần kiểm đường AAB

```bash
# Ví dụ, cần bundletool đã cài và artifact thử nghiệm.
bundletool build-apks \
  --bundle=app-release.aab \
  --output=notes-test.apks \
  --mode=universal

bundletool install-apks --apks=notes-test.apks
```

Khi dùng `bundletool` cục bộ, signing của APKs cho test có thể khác signing mà Play áp dụng tới người dùng. Không dùng thử nghiệm bundletool thay toàn bộ test Play delivery/signing-update compatibility. Nếu AAB đang ký production, phải tuân thủ quyền truy cập/triage; tốt nhất dùng **release-like test AAB** với test signing identity.

### 31.3. Khi nào cần test nhiều ABI?

Nếu app có `libnotescrypto.so` JNI, kiểm ít nhất các ABI mà sản phẩm phát hành. Một APK chạy được trên x86_64 emulator không chứng minh arm64-v8a device có native library và symbols phù hợp. R8 keep class cũng không thay việc đóng gói đúng ABI split.

## 32. Đặt phép kiểm ngay trên điểm reflection

Một test **thực sự có ý nghĩa** cần gọi đúng đường reflection runtime và chứng minh output, không chỉ `assertNotNull(Class.forName(...))` trong source debug.

### 32.1. Kiểm plugin loader

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

// Test này phải chạy như instrumentation/in-app test
// trên biến thể đã minify, không chỉ local JVM debug.
class CsvImporterMinifiedTest {

    @Test
    fun importerCanBeConstructedByRuntimeClassName() {
        val plugin = createImporter(
            "com.example.notes.importer.CsvNoteImporter"
        )

        val values = plugin.importText(
            accountId = "A",
            text = "N01\nN02"
        )

        assertEquals(listOf("N01", "N02"), values)
    }
}
```

**Quan trọng:** Test code có **class literal/đường gọi trực tiếp** đến plugin ngoài đường runtime cần thử có thể làm R8 giữ class và tạo false positive. Ví dụ test gọi qua `createImporter` và string name, không gọi `CsvNoteImporter()` trực tiếp. Tuy nhiên, cách test được packaged có thể làm test rules giữ class; vì vậy cần thêm **end-to-end smoke chạy app production minified**, không chỉ AndroidTest APK được xây với rule khác.

### 32.2. Kiểm cả constructor và method names

```kotlin
@Test
fun legacyParserKeepsNamedMethod() {
    val clazz = Class.forName(
        "com.example.notes.importer.LegacyTextParser"
    )
    val parser = clazz
        .getDeclaredConstructor()
        .newInstance()
    val method = clazz.getDeclaredMethod(
        "parse",
        String::class.java
    )

    assertEquals(
        "N01",
        method.invoke(parser, " N01 ")
    )
}
```

Đặt test trong class/runner thích hợp, giữ code path test gần thực tế. Nếu test APK tự có rules của test runner làm thay đổi shrink behavior, bổ sung app-side smoke/harness.

## 33. Kiểm DTO serializer với fixture cố định

Test:

```kotlin
@Test
fun gsonReadsLegacySnakeCaseFields() {
    val json = """
        {
          "note_id": "N01",
          "title": "Ghi chú A"
        }
    """.trimIndent()

    val dto = Gson().fromJson(
        json,
        LegacyNoteDto::class.java
    )

    assertEquals("N01", dto.noteId)
    assertEquals("Ghi chú A", dto.title)
}
```

Test dùng Gson được import `com.google.gson.Gson`, `LegacyNoteDto` và JUnit. Khi chạy minified:

- Nếu mất annotated field, nhận null hoặc lỗi tùy cách converter.
- Nếu runtime annotations không giữ, JSON mapping có thể khác.
- Nếu server trả khác schema, test vẫn giúp phân biệt R8 vs API contract.
- Không giữ toàn bộ app `network.**` khi chỉ một DTO fail.

### 33.1. Cần test cả danh sách và generic

```kotlin
val type = object :
    TypeToken<List<LegacyNoteDto>>() {}.type
val rows: List<LegacyNoteDto> =
    Gson().fromJson(jsonArray, type)
```

Test này giúp phát hiện generic signature/TypeToken assumptions; không xem parse một DTO đơn đã đủ cho mọi response. API `TypeToken` ở đây là `com.google.gson.reflect.TypeToken`; phải import đúng phiên bản Gson.

## 34. Kiểm WorkManager với một bản cài nâng cấp

Test chỉ enqueue Worker trên một app mới vừa cài chưa đủ. Cần tình huống:

1. Cài **version v1** dùng class name cũ trong WorkDatabase, có một WorkRequest đang `ENQUEUED` hoặc chờ constraint.
2. Đảm bảo Room outbox có mutation `a-101` của A:N01 chưa ACK.
3. Cập nhật cài đặt lên **v2 minified** (không xóa app data).
4. Thỏa constraint/trigger Worker chạy.
5. Kiểm WorkerFactory/class loader tạo được instance hoặc có compatibility policy rõ.
6. Kiểm mutation `a-101` vẫn an toàn, không gửi trùng nếu outcome bất định.
7. Kiểm server ACK/Room transaction, không lấy `WorkInfo.SUCCEEDED` làm bằng chứng duy nhất của mutation ACK.
8. Kiểm trạng thái phiên A/B và quyền token khi tài khoản đã đổi.
9. Phân loại lỗi nếu WorkManager fail do class rename vs missing DI/provider.
10. Ghi kết quả trên **release-like build**, không chỉ debug.

**Không** dùng `pm clear` trong thử nghiệm update durability vì nó xóa WorkDatabase/outbox trước khi bạn quan sát. Không thêm một keep rule cho tên lớp **mới** rồi khẳng định mọi WorkSpec cũ sẽ tự migrates.

## 35. Performance: khi bỏ blanket rule đo những gì?

Một blanket keep rule có thể để lại code/tên/metadata không cần thiết. Sau khi thu hẹp rules, cần đo ít nhất:

| Metric | Vì sao |
| --- | --- |
| DEX size / method count | Đánh giá footprint code còn lại |
| APK/AAB size theo output tương ứng | Đánh giá packaging tổng thể |
| Installed size trên thiết bị | AAB cho split APKs, không luôn tương đương AAB size |
| Startup/first screen latency | Class loading/initialization có thể bị ảnh hưởng |
| P95/P99 frame timing | Tránh tối ưu package mà gây jank |
| Memory/GC pressure | Giữ object/code không cần có thể ảnh hưởng gián tiếp |
| Crash-free sessions | Phát hiện reflection/JNI/DI regressions |
| Import feature success | Quy tắc mới vẫn bảo toàn runtime contract |
| WorkManager completion + outbox invariants | Không mất mutation qua update |
| App bundle/Play publishing acceptance | Đúng signed build/target devices |

### 35.1. Bảng ví dụ **số liệu giả lập**

| Quan sát | Blanket keep | Targeted rules |
| --- | ---: | ---: |
| App DEX compressed size | 18.4 MB | 12.1 MB |
| Total release AAB | 42.8 MB | 35.9 MB |
| Mở màn note P95 | 310 ms | 275 ms |
| CSV importer A:N01 | Pass | Pass |
| Legacy Gson N01/title | Pass | Pass |
| Pending WorkSpec sau app update | Pass | Pass |
| JNI arm64-v8a | Pass | Pass |

Đây là ví dụ **không phải kết quả đo**. Việc giảm DEX không cho phép suy chắc mỗi device sẽ cải thiện startup đúng 35 ms. Cần so cùng build inputs, AGP/R8, phiên bản dependency, device, cache/cold-warm state và fixture.

### 35.2. Mục tiêu không phải nén bằng mọi giá

Nếu một rule targeted làm giảm artifact thêm 0.2 MB nhưng phá khả năng khôi phục các tác vụ chưa ACK, đó là regression nghiêm trọng hơn lợi ích. **Tính đúng của dữ liệu trước, performance sau**; mục tiêu là keep tối thiểu **đủ** chứ không phải rule ít dòng bằng mọi giá.


## 36. Quy trình review một keep rule mới

Trước khi chấp nhận thay đổi `proguard-rules.pro`, người review hỏi:

1. **Triệu chứng:** Lỗi gì, trên variant nào, trace/stack nào?
2. **Runtime contract:** Có `Class.forName`, `getDeclaredMethod`, JNI, serializer reflection hoặc SDK registration nào?
3. **Thành phần được cần:** Class identity, constructor, field, method, annotation hay generic signature?
4. **Đã có rule chưa:** Android/AGP defaults, AAR consumer rules, `@Keep` hoặc registry generated?
5. **Mức nhỏ nhất:** Có thể viết tên class, member signature cụ thể thay wildcard?
6. **Modifier:** Có thể `allowobfuscation` cho field annotated JSON? Có cần name stable?
7. **Kiểm chứng:** Minified device test nào chứng minh rule đủ và đúng?
8. **Ảnh hưởng:** Bao nhiêu code/metadata được giữ? Có giữ thừa không?
9. **Tương thích:** WorkDatabase/server config/old class names có cần sống qua update?
10. **Vòng đời:** Ai sở hữu rule? Khi bỏ legacy SDK/plugin, rule được xóa ra sao?

### 36.1. Ghi lý do ngay bên cạnh rule

```proguard
# OWNER: Android release / import subsystem
# CONTRACT: legacy plugin config stores fully-qualified JVM name.
# TEST: CsvImporterMinifiedTest and A/B import smoke.
# REMOVE WHEN: plugin registry no longer uses Class.forName.
-keep class com.example.notes.importer.CsvNoteImporter {
    public <init>();
}
```

Một comment ngắn tránh “cargo-cult rule” sống nhiều năm dù code đã đổi. Người reviewer thấy **lý do dựa trên runtime contract**, không phải tên framework.

### 36.2. Dùng một tập hợp keep rules nhỏ, có cấu trúc

```proguard
# --- Legacy CSV plugin dynamic loader ---
-keep class com.example.notes.importer.CsvNoteImporter {
    public <init>();
}

# --- Legacy named parser method ---
-keep class com.example.notes.importer.LegacyTextParser {
    public <init>();
    public java.lang.String parse(java.lang.String);
}

# --- Specific Gson DTO annotated fields ---
-keepclassmembers,allowobfuscation class com.example.notes.network.LegacyNoteDto {
    @com.google.gson.annotations.SerializedName <fields>;
}
```

Đây là **mẫu tổng hợp** cho các lớp giả định của bài. Chỉ dùng mỗi rule khi project thật có đúng tính năng/consumer-rules gap tương ứng. Không sao chép cả khối vào app không có CSV/Gson legacy.

## 37. Các ví dụ rule tưởng hợp lý nhưng sai

| Rule/ý tưởng | Vì sao sai hoặc thiếu | Hướng chính xác |
| --- | --- | --- |
| `-keep class ** { *; }` | Giữ mọi class và member | Class/member có runtime contract |
| `-keep class com.example.notes.** { *; }` | Chặn tối ưu cả app package | Narrow importer/DTO/JNI |
| `-keepnames class CsvNoteImporter` | Class vẫn có thể bị xóa | `-keep class ... { public <init>(); }` |
| `-keepclassmembers class CsvNoteImporter { <init>(); }` | Không giữ class | Cần giữ class khi runtime name-only |
| `-keep,allowshrinking class CsvNoteImporter` | Có thể shrink | Không allowshrinking khi chỉ dynamic reflection |
| `-keep,allowobfuscation class CsvNoteImporter` | Class.forName tên cũ có thể fail | Giữ tên class |
| `-dontwarn **` | Che missing dependency | Xử lý dependency/optional API |
| `-keep class androidx.room.** { *; }` | Giữ rộng thư viện Room | Dựa codegen/consumer rules |
| `-keep class androidx.compose.** { *; }` | Phá tối ưu Compose | Không thêm nếu không có bằng chứng |
| Giữ mọi DTO để tránh Gson fail | Bloat/sai schema vẫn có thể còn | Annotated fields/serializer contract |
| `-keepattributes *` | Giữ metadata không cần thiết | Chỉ attributes runtime dùng |
| Tắt minify trên release | Mất tối ưu, che root cause | Test và sửa hẹp |
| Chỉ test debug | Không kích hoạt R8 | QA minified/release-like |
| Đọc mapping của version khác | Deobfuscation sai | Mapping đúng versionCode/build SHA |
| Thêm keep rule khi .so thiếu | Không tạo native library | Sửa ABI packaging |
| Thêm keep rule khi feature chưa install | Không tạo class loader module | Sửa delivery/install |
| Giữ Worker class mới để chạy job v1 | Không giải quyết persisted class name cũ | Upgrade test/compatibility policy |
| Chỉ xét APK size | Có thể phá dữ liệu offline | Functionality + size/perf |
| Đổi tên field trong DTO mà không test JSON | Server contract mismatch | Golden fixture release test |
| Đánh dấu `@Keep` cho cả package | Phạm vi lớn/khó audit | Targeted rule hoặc registry |
| Giữ mọi method để giữ constructor | Không cần | `public <init>();` |
| Thấy class obfuscated là lỗi | Obfuscation có thể đúng | Kiểm runtime string/call path |
| Thấy stack khó đọc rồi giữ tên toàn app | Che mục tiêu R8 | Retrace với mapping |
| Copy `missing_rules.txt` mà không đọc | Có thể che thiếu dependency | Phân loại missing class |

## 38. Cây quyết định: có thật sự cần một keep rule?

```mermaid
flowchart TD
    A[Minified release gặp lỗi] --> B{Debug cùng đường code OK?}
    B -- Không --> C[Sửa logic/variant/dependency trước]
    B -- Có --> D[Đọc stack + mapping + runtime call]
    D --> E{Đường dùng class/member là reflection/JNI/metadata?}
    E -- Không --> F[Kiểm dependency, packaging, resource, build config]
    E -- Có --> G{Bundled consumer/default rule đã bao phủ?}
    G -- Có --> H[Kiểm signature/version/serialization contract]
    G -- Không --> I[Viết rule hẹp nhất]
    H --> J[Test release-like trên device]
    I --> J
    F --> J
    J --> K{Đường lỗi được sửa và regression tests xanh?}
    K -- Không --> D
    K -- Có --> L[Đo footprint và review rule]
    L --> M[Commit kèm lý do, owner, test]
```

Cây này không thay thực tế debugging: có thể có **hai lỗi cùng lúc** (ví dụ class bị obfuscate và `.so` cũng thiếu trên arm64), vì vậy sau một keep rule thành công ở emulator vẫn cần test các điều kiện phát hành còn lại.

## 39. Ma trận nghiệm thu R8 keep rules

| Mã | Ca kiểm thử | Kỳ vọng |
| --- | --- | --- |
| KR01 | Debug không minify mở list | Đúng baseline, không chứng minh release |
| KR02 | QA minified mở list | Compose/Room vẫn render |
| KR03 | CSV class load qua dynamic name | Constructor giữ đúng, import pass |
| KR04 | CSV importer không có direct reference | R8 vẫn giữ theo rule hẹp |
| KR05 | CSV importer dùng factory tĩnh | Có thể gỡ rule nếu test chứng minh |
| KR06 | Legacy parser getDeclaredMethod | Tên/chữ ký parse giữ nguyên |
| KR07 | Parser unusedInternalHelper | Không buộc giữ nếu thật sự unused |
| KR08 | Rule chỉ `-keepnames` cho dynamic loader | Không chấp nhận là bảo đảm class sống |
| KR09 | Rule chỉ `-keepclassmembers` | Không đủ khi class không static reachable |
| KR10 | Rule thêm `allowshrinking` | Không dùng khi reflection thuần |
| KR11 | Rule cho `@SerializedName` fields | JSON keys đúng trên minified build |
| KR12 | JSON không có annotation | Migrate explicit name hoặc targeted name keep |
| KR13 | Gson TypeToken List DTO | Generic signatures hoạt động |
| KR14 | Moshi codegen | Test generated adapter, không giữ toàn package |
| KR15 | kotlinx.serialization | Test serializer; không keep tràn lan |
| KR16 | Retrofit interface suspend | Network response parse đúng release |
| KR17 | Room DAO generated implementation | Đọc/ghi A:N01 và B:N01 đúng owner |
| KR18 | Hilt WorkerFactory | Worker instantiate và DI đúng |
| KR19 | WorkSpec từ v1 sau app update | Không bị mất pending work vì class rename |
| KR20 | WorkManager timeout/retry | Room outbox không mất khi Worker fail |
| KR21 | JNI nativeHash trên arm64 | Link/method signature đúng |
| KR22 | JNI trên x86_64 | ABI packages và symbol đúng |
| KR23 | Native .so thiếu | Không “sửa” bằng code keep rule |
| KR24 | Dynamic feature chưa install | Xác minh module, không wildcard keep |
| KR25 | Manifest Service startup | Kiểm merged manifest/component/variant |
| KR26 | Resources.getIdentifier | Dynamic resource tồn tại nếu cần |
| KR27 | `tools:keep` XML | Không bị nhầm với Java keep |
| KR28 | `-keepattributes Signature` | Chỉ giữ khi generic reflection cần |
| KR29 | Runtime annotation trong Gson | Annotation value đọc được |
| KR30 | `@Keep` được sử dụng | Phạm vi hẹp, dependency/rules đúng |
| KR31 | Library consumer rules | Tránh duplicate app wildcard |
| KR32 | App proguard-rules.pro | Chỉ những rules thuộc app contract |
| KR33 | `-dontwarn **` xuất hiện | Fail code review hoặc yêu cầu lý do ngoại lệ |
| KR34 | R8 missing class warning | Phân loại dependency/optional/dynamic module |
| KR35 | `-whyareyoukeeping` | Truy được root giữ class, không giữ thừa |
| KR36 | mapping.txt output | Lưu theo version/build hash |
| KR37 | Retrace crash release | Dùng đúng mapping |
| KR38 | Bỏ blanket keep | Artifact nhỏ hơn mà tests vẫn pass |
| KR39 | R8 rename class được gọi trực tiếp | Không coi rename là regression |
| KR40 | Reflection method được R8 rename | Test fail nếu thiếu targeted keep |
| KR41 | Source A/B cùng noteId | R8 không làm sai local data/account |
| KR42 | Offline Room outbox chưa ACK | Không mất mutation sau update |
| KR43 | Release minified Worker job đã chờ | Có đường recovery/compatibility |
| KR44 | Install APK từ AAB | Test path Play-like/ABI |
| KR45 | APK/AAB release signing | Không dùng upload key prod cho QA |
| KR46 | Small DTO modified field | JSON schema regressions bị bắt |
| KR47 | App process death/relaunch | Persistent data còn, class loader đúng |
| KR48 | Performance compare | Cùng build inputs/fixture/device |
| KR49 | Keep rule owner/comment/test | Có thể audit và gỡ |
| KR50 | R8/AGP/dependency upgrade | Release-like regression suite chạy lại |

**Một rule được chấp nhận khi:** nó diễn đạt runtime contract có thật, không che warning/dependency lỗi, vượt qua kiểm thử trên build minified, và không giữ phần code/metadata không cần thiết.


## 40. Bài thực hành: thu hẹp keep rules cho Notes Offline

### 40.1. Dữ kiện chung

Ứng dụng giả lập có:

| Thành phần | Giá trị |
| --- | --- |
| App | `com.example.notes`, Kotlin/Compose/Room/WorkManager |
| Account fixture | A:N01 và B:N01 là hai ghi chú khác nhau |
| Build debug | `isMinifyEnabled=false` |
| Build qaMinified/release | `isMinifyEnabled=true`, cùng logic app |
| Môi trường | JDK/AGP/R8/SDK cố định trong từng ca |
| API legacy | Gson, importer class reflection, optional JNI |
| Keystore QA | Test signing key, **không** phải upload key prod |
| Kết luận | Chỉ từ dữ kiện từng ca, không tự giả định các rule khác |

**Mỗi ca A–M là độc lập.** Trước ca mới, quay lại cấu hình ban đầu; **không cộng dồn** rules, crash, WorkSpec, versionCode hoặc size metrics của ca trước. Các số đo, JSON và class names là **dữ kiện giả lập** của bài học, không phải kết quả đo thật. Nếu tình huống không cung cấp đủ stack/runtime contract, trả lời **chưa đủ bằng chứng** chứ không tự đặt rule toàn cục.

### 40.2. Ca A — importer chỉ được gọi bằng tên từ cấu hình

```text
Config ngoài code cung cấp:
  com.example.notes.importer.CsvNoteImporter
Runtime loader:
  Class.forName(name)
       .asSubclass(NoteImporter::class.java)
       .getDeclaredConstructor()
       .newInstance()
Debug: pass.
qaMinified: ClassNotFoundException.
Class có public no-arg constructor và
không có direct constructor call site khác.
```

**Hỏi:**

1. Vì sao debug chạy nhưng minified fail?
2. Viết rule nhỏ nhất giữ tên class và public zero-arg constructor.
3. `-keepnames class ...CsvNoteImporter` có đủ không? Vì sao?
4. Có cần `{ *; }` để giữ mọi helper của importer không?

### 40.3. Ca B — parser có method phản chiếu theo chuỗi

```text
Runtime:
  Class.forName(dynamicName)
  getDeclaredConstructor().newInstance()
  getDeclaredMethod("parse", String::class.java)
  invoke(instance," N01 ")
Target:
  com.example.notes.importer.LegacyTextParser
  public parse(String): String
  unusedInternalHelper(): Int
Debug: "N01".
Minified: NoSuchMethodException.
```

**Hỏi:**

5. Viết một keep rule đủ cho class, constructor và method `parse`.
6. Chỉ dùng `-keepclassmembers` có chắc đủ không nếu class không có static reference?
7. Thêm `allowobfuscation` cho `parse` có an toàn với `getDeclaredMethod("parse")` không?
8. Có phải giữ `unusedInternalHelper` không, và làm sao kiểm?

### 40.4. Ca C — Gson DTO có tên JSON minh bạch

```text
Payload:
  {"note_id":"N01","title":"Ghi chú A"}
Code:
  Gson.fromJson(json, LegacyNoteDto::class.java)
LegacyNoteDto có hai fields @SerializedName:
  noteId -> "note_id"
  title  -> "title"
Minified:
  một field bị loại khỏi metadata/reflective access.
```

**Hỏi:**

9. Rule hẹp nào giúp giữ hai annotated fields?
10. Vì sao có thể cho phép obfuscate **JVM field name**?
11. Ngoài field reachability, metadata nào có thể cần giữ và cần kiểm ở đâu?
12. Nếu server đổi JSON `note_id` thành `noteId` không báo trước, keep rule có tự sửa schema không?

### 40.5. Ca D — Gson DTO không annotation

```text
class FragileDto {
  var noteId: String? = null
}
JSON key = "noteId".
Gson dùng tên JVM field.
Debug đọc đúng.
Release R8 đổi field name; parsing trả null.
```

**Hỏi:**

13. Nguyên nhân gốc liên quan contract nào?
14. Đưa ra **hai** cách sửa cụ thể, trong đó ít nhất một cách không cần giữ tên JVM field.
15. Có nên giữ toàn bộ `com.example.notes.network.**` không?
16. Viết phép kiểm tái hiện để tránh regression khi R8/serializer upgrade.

### 40.6. Ca E — generic list qua TypeToken

```text
Gson parser:
  object : TypeToken<List<LegacyNoteDto>>() {}.type
Minified build:
  Generic type metadata không đủ để suy
  List<LegacyNoteDto>.
DTO đơn dùng Class literal vẫn parse được.
```

**Hỏi:**

17. Attribute loại nào cần được kiểm tra đầu tiên?
18. Chỉ `-keep class LegacyNoteDto { *; }` có chắc giải quyết `TypeToken` không?
19. Vì sao phải test generic list ngoài test DTO đơn?
20. Trước khi thêm rules từ một blog cũ, cần kiểm điều gì từ Gson version?

### 40.7. Ca F — Worker đã ghi tên class vào WorkDatabase

```text
v1 tạo WorkSpec ENQUEUED:
  com.example.notes.sync.UploadPendingNotesWorker
WorkSpec chưa chạy vì offline.
v2 đổi tên/package thành:
  com.example.notes.sync.SyncPendingNotesWorker
v2 minified chạy trên dữ liệu nâng cấp, Worker
không instantiate từ class name v1.
Room vẫn giữ outbox A:N01 mutation a-101.
```

**Hỏi:**

21. Đây chỉ là shrink của v2 hay còn là compatibility issue?
22. Nêu hai hướng xử lý để không làm mất pending mutation.
23. Vì sao keep class mới của v2 chưa bảo đảm giải quyết WorkSpec v1?
24. Viết các điểm chính của test nâng cấp đáng tin.

### 40.8. Ca G — JNI lỗi chỉ trên thiết bị arm64

```text
Debug x86_64 emulator: nativeHash OK.
qaMinified arm64 device:
  java.lang.UnsatisfiedLinkError:
  couldn't find "libnotescrypto.so" for arm64-v8a.
Symbol/class name chưa được kiểm tra.
```

**Hỏi:**

25. Đã đủ bằng chứng để thêm JNI keep rule chưa?
26. `-keep class com.example.notes.nativebridge.** { *; }` có giúp đóng gói `.so` bị thiếu không?
27. Kiểm ba điều gì trước khi nghĩ đến obfuscation?
28. Khi nào rule giữ class/native method name mới là đúng hướng?

### 40.9. Ca H — resource được tìm bằng tên động

```text
App dùng:
  resources.getIdentifier(
    "legacy_note_icon", "drawable", packageName)
Debug: id > 0.
Release bật isShrinkResources=true: id=0.
Không có ClassNotFoundException.
```

**Hỏi:**

29. Đang gặp code shrinking hay resource shrinking?
30. Cho ví dụ rule/resource hint phù hợp hơn Java `-keep`.
31. Có cách thiết kế code nào an toàn hơn việc dùng resource name động?
32. Giữ mọi Java class có giúp `R.drawable.legacy_note_icon` xuất hiện không?

### 40.10. Ca I — thiếu class ở R8 build

```text
R8 báo:
  Missing class com.vendor.optional.PlatformHook
Tệp missing_rules.txt gợi ý -dontwarn.
Vendor SDK chỉ dùng hook trên một nền tảng khác,
theo SDK docs và kiểm thử đã xác minh
trên mọi Android target hiện hành là optional.
```

**Hỏi:**

33. `-dontwarn **` có nên thêm không?
34. `missing_rules.txt` cho biết điều gì và không tự cho biết điều gì?
35. Khi nào có thể dùng `-dontwarn com.vendor.optional.PlatformHook` hẹp?
36. Nếu hook thật ra bắt buộc cho Android release, phải sửa theo hướng nào?

### 40.11. Ca J — đo sau khi bỏ blanket keep

```text
Cùng device, AGP/R8, dependency, fixture.

Before (-keep class ** { *; }):
  release AAB = 46.0 MB
  P95 startup = 320 ms
  CSV/Gson/JNI/Worker tests = PASS

After (targeted rules):
  release AAB = 34.5 MB
  P95 startup = 275 ms
  CSV/Gson/JNI/Worker tests = PASS
```

**Hỏi:**

37. AAB giảm bao nhiêu MB?
38. Tỷ lệ giảm kích thước tính theo baseline 46.0 MB bằng bao nhiêu %?
39. P95 startup cải thiện bao nhiêu ms?
40. Có đủ bằng chứng nói mọi máy cải thiện đúng mức này không?

### 40.12. Ca K — thư viện dùng reflection được chia sẻ cho nhiều apps

```text
Library module :legacy-importer
khai báo plugin loader bằng runtime JVM name.
Hai app cùng tiêu thụ AAR.
App X có copy wildcard keep cho cả package.
App Y release crash vì thiếu importer.
```

**Hỏi:**

41. Rule sở hữu contract này hợp lý nhất nên đặt ở đâu?
42. Vì sao không để mỗi app tự dùng `-keep class importer.** { *; }`?
43. Làm sao chứng minh consumer rule đủ cho app tiêu thụ?
44. Nếu dùng `@Keep` trong library, trade-off gì cần review?

### 40.13. Ca L — QA chỉ test debug, release dùng R8

```text
CI:
  lintDebug PASS
  testDebugUnitTest PASS
  assembleDebug PASS
Release:
  bundleRelease minify=true,
  app uses production upload key.
Một người đề xuất cấp production keystore cho PR
để chạy minified tests trên emulator.
```

**Hỏi:**

45. Cần thêm loại build/test nào để phát hiện lỗi reflection?
46. Có cần cung cấp production upload key cho PR không? Vì sao?
47. Mapping file được quản lý thế nào khi release crash?
48. Vì sao còn cần test WorkSpec/Room sau app update, không chỉ fresh install?

### 40.14. Ca M — thay reflection bằng registry tĩnh

```text
Trước:
  server gửi fully-qualified JVM class name,
  Class.forName(...).newInstance().

Sau:
  server gửi importerId="csv".
  Kotlin factory: when(id) {
     "csv" -> CsvNoteImporter()
  }
Code path test PASS trên qaMinified.
Các tính năng nhập A:N01 và B:N01 được
kiểm tra đúng owner; không còn dynamic class name.
```

**Hỏi:**

49. Có khả năng bỏ targeted importer keep rule không?
50. Cần xác minh điều gì trước khi xóa rule?
51. Vì sao registry tĩnh còn lợi cho tính đúng/security, ngoài kích thước?
52. Nếu xóa rule, cần để lại tài liệu/điều kiện gì cho người bảo trì?

### 40.15. Câu hỏi thảo luận mở rộng

- Một rule hẹp chỉ giữ **constructor** có đủ cho `getDeclaredMethod("parse")` không? Nêu lý do.
- Dùng `-keepnames` để giữ một class chỉ được gọi bằng chuỗi runtime là đủ hay chưa?
- Nếu `mapping.txt` cho thấy class bị rename, khi nào việc rename là an toàn?
- Một keep rule có thể làm mất lợi ích tối ưu nhưng **không** ngăn lỗi dữ liệu account A/B bằng cách nào?
- Vì sao mọi phép kiểm định lượng về R8 nên chạy trên **cùng toolchain/dependency/fixture**, và người QA cần ghi điều gì vào bug report?


## 41. Đáp án bài thực hành

<details>
<summary>Xem lời giải chi tiết cho 13 tình huống và 52 câu hỏi</summary>

**1.** Debug không minify nên tên/lớp được giữ theo build thường. Trong ca A, release R8 có thể xóa hoặc đổi tên `CsvNoteImporter` vì chỉ có đường gọi `Class.forName(dynamicName)` mà static analysis không nhận diện đầy đủ. Phải xác minh class thực sự bị shrink/rename bằng output và runtime stack, nhưng dữ kiện đã đủ để đề xuất keep rule hẹp.

**2.** Rule:

```proguard
-keep class com.example.notes.importer.CsvNoteImporter {
    public <init>();
}
```

Nó giữ đúng tên class và public no-argument constructor mà loader cần. Không dùng `{ *; }` nếu không có member phản chiếu khác.

**3.** Không. `-keepnames` cho phép class vẫn bị shrinking; với only-dynamic runtime name, ta cần bảo đảm **class còn tồn tại** chứ không chỉ tên gốc nếu class sống.

**4.** Không mặc định. Nếu importer gọi methods thông qua `NoteImporter` với reachability nhận diện được, không cần giữ mọi helper. Test full import trên qaMinified để chứng minh; nếu SDK phản chiếu thêm method cụ thể, thêm member rule tương ứng.

**5.** Rule:

```proguard
-keep class com.example.notes.importer.LegacyTextParser {
    public <init>();
    public java.lang.String parse(java.lang.String);
}
```

Vì runtime dùng class name, constructor và method string `"parse"`, cả ba đều là contract.

**6.** Không chắc. `-keepclassmembers` không giữ class nếu class chỉ có thể tìm thấy qua tên động. Có thể cần kết hợp với `-keep class` hoặc dùng một rule `-keep class X { ... }` đã đủ.

**7.** Không. `allowobfuscation` cho method được tìm bằng `getDeclaredMethod("parse")` có thể đổi tên, khiến reflection không tìm thấy. Chỉ cho phép khi runtime không phụ thuộc tên gốc.

**8.** Không phải giữ `unusedInternalHelper` nếu không có caller hoặc runtime contract khác. R8 có thể loại bỏ sau rule hẹp; xác minh bằng tests và diagnostic output/size. Không làm phép chứng minh chỉ bằng nhận xét “method này trông thừa”.

**9.** Nếu consumer rules của Gson chưa đủ, dùng:

```proguard
-keepclassmembers,allowobfuscation class com.example.notes.network.LegacyNoteDto {
    @com.google.gson.annotations.SerializedName <fields>;
}
```

Nó giữ annotated fields **trong class còn sống**. Với DTO tham chiếu qua class literal ở đề, không mặc định cần `-keep` toàn bộ class. Xác minh cả hai fields sau minify.

**10.** Vì JSON key không dựa vào tên JVM field, mà là giá trị `@SerializedName("note_id")`/`"title"`. Trường có thể được obfuscate nhưng Gson vẫn map JSON theo annotation, nếu annotation runtime được giữ/đọc đúng.

**11.** Có thể cần runtime annotation attributes như `*Annotation*`; với generic reflective API còn có thể cần `Signature`. **Đầu tiên kiểm bundled consumer rules** của Gson và phiên bản R8, sau đó chỉ thêm attributes thật cần khi test chứng minh.

**12.** Không. Server đổi `"note_id"` thành `"noteId"` là **JSON schema contract change**. Keep rule không tự map khóa mới; cần versioned DTO/custom adapter hoặc cập nhật `@SerializedName`/alternate policy theo yêu cầu API, rồi test cả hai schema nếu hỗ trợ backward compatibility.

**13.** Gson đang dựa **tên field JVM `noteId`** khi không có annotation. R8 được phép obfuscate field, làm JSON key không còn khớp. Đây là **contract tên field** chưa được khai rõ, không phải Room hay network outage.

**14.** Cách 1 (ưu tiên): thêm `@field:SerializedName("noteId")` và consumer metadata rules đúng. Cách 2 (tương thích): giữ tên JVM field bằng:

```proguard
-keepclassmembers class com.example.notes.network.FragileDto {
    java.lang.String noteId;
}
```

Sau đó chạy minified JSON fixture test. Không dùng `allowobfuscation` nếu serializer vẫn dùng tên JVM field.

**15.** Không. Chỉ một DTO/field có contract tên. Giữ toàn `network.**` làm tăng footprint và che các lỗi mapping khác. Narrow rule hoặc annotation rõ là đủ cho ca này.

**16.** Test `Gson().fromJson("""{"noteId":"N01"}""", FragileDto::class.java)` trên qaMinified, assert `dto.noteId == "N01"`. Chạy lại khi nâng Gson/AGP/R8, không chỉ test debug. Nếu code test được R8 giữ khác app production, thêm smoke trong app release-like.

**17.** Kiểm `Signature` để generic `List<LegacyNoteDto>` còn biểu diễn được qua `TypeToken`. Tùy TypeToken nested class, kiểm thêm các attributes `InnerClasses/EnclosingMethod` và consumer rules của Gson.

**18.** Không. `-keep` toàn DTO giữ class/members nhưng không tự bảo đảm **generic type signature metadata** của anonymous TypeToken. Cần kiểm đúng metadata path, không bù bằng `{ *; }` trên mọi DTO.

**19.** Test DTO đơn chỉ cần `LegacyNoteDto::class.java`, còn `TypeToken<List<LegacyNoteDto>>` phụ thuộc generic metadata; hai đường đi khác nhau. Unit/instrumented minified test phải parse array và kiểm type các item/field.

**20.** Xem **Gson version, built-in consumer rules/TypeToken handling** và R8/AGP version đang dùng. Tránh copy rule wildcard TypeToken của phiên bản cũ nếu thư viện mới đã xử lý; ưu tiên test thực trước khi bổ sung app rule.

**21.** Đây còn là **compatibility của tên class đã persist trong WorkDatabase**, không chỉ v2 shrinking. WorkSpec cũ ghi tên `UploadPendingNotesWorker`; v2 không có tên đó thì WorkerFactory không tìm được dù class mới còn sống.

**22.** Hai hướng: (a) giữ **compatibility alias/Worker cũ** đủ lâu để tạo được work cũ, xử lý hợp lệ; (b) thiết kế migration/cancel-and-reschedule đúng policy, dựa Room outbox source of truth để không mất mutation và ngăn duplicate. Phải tôn trọng outcome ACK bất định.

**23.** `-keep class SyncPendingNotesWorker` chỉ giữ **tên mới**; WorkDatabase v1 vẫn chứa fully-qualified **tên cũ**. Nếu không có mapping/adapter/migration, class loader vẫn không tìm thấy old name.

**24.** Cài v1 → enqueue WorkSpec chưa đủ network → seed Room outbox `a-101` → upgrade v2 minified **không xóa data** → cho constraints thỏa → kiểm WorkerFactory/compatibility path và mutation ACK hoặc pending hợp lệ → kiểm A/B account scope và idempotency. Không dùng `pm clear`.

**25.** Chưa. Error nêu rõ **không có `libnotescrypto.so` cho arm64-v8a**, là dấu hiệu packaging ABI trước tiên, không chứng minh class/method bị rename.

**26.** Không. Code keep rules không thêm file native `.so` vào APK/AAB. Cần sửa build/packaging ABI/native libs.

**27.** Kiểm ít nhất: (1) `.so` có trong split/APK cho arm64; (2) ABI filters/splits và đường load `System.loadLibrary`; (3) runtime symbol/signature/names nếu library đã có. Có thể kiểm thêm native crash logs và device ABI.

**28.** Khi lib đã được đóng gói và load đúng, nhưng symbol-by-name/`RegisterNatives` không tìm được native method do JVM class/method đổi tên, targeted keep cho `LegacyNativeBridge.nativeHash(byte[])` mới là hướng phù hợp.

**29.** Đây là **resource shrinking** với dynamic `Resources.getIdentifier`, không phải code R8 `ClassNotFoundException`.

**30.** Ví dụ `res/raw/keep.xml`:

```xml
<resources
    xmlns:tools="http://schemas.android.com/tools"
    tools:keep="@drawable/legacy_note_icon" />
```

Với AGP/resource shrinker tương thích, đây là hint giữ đúng drawable; không thêm Java wildcard.

**31.** Thay dynamic name bằng tham chiếu `R.drawable.legacy_note_icon` hoặc một map enum/ID tĩnh sang resource IDs; shrinker có thể nhận diện reachability tốt hơn, code refactor an toàn hơn với typo.

**32.** Không. `-keep class ** { *; }` chỉ bảo vệ code tree, không tự làm `@drawable` sống lại sau resource shrinking.

**33.** Không. `-dontwarn **` có thể che tất cả cảnh báo missing classes khác, khiến build pass nhưng runtime sai. Phải phân loại một class cụ thể.

**34.** `missing_rules.txt` cung cấp **gợi ý cảnh báo từ R8**, có thể có rule đề xuất. Nó không tự chứng minh class là optional, không tự thêm dependency và không chứng minh suppress sẽ an toàn trên mọi device.

**35.** Khi tài liệu vendor và test release đã xác minh `PlatformHook` thật sự optional trên Android targets của app, có thể dùng `-dontwarn com.vendor.optional.PlatformHook` phạm vi hẹp, có comment/owner/test và review khi SDK version đổi.

**36.** Nếu class bắt buộc, cần **thêm/sửa dependency hoặc packaging/source-set/vendor SDK integration** để class thực sự tồn tại. `-dontwarn` không tạo class.

**37.** AAB giảm `46.0 - 34.5 = 11.5 MB`.

**38.** Tỷ lệ giảm so baseline `11.5 / 46.0 × 100% = 25%`. Không lấy mẫu số 34.5 khi đề hỏi phần trăm **so với trước**.

**39.** Startup P95 giảm `320 - 275 = 45 ms` trên setup đã nêu.

**40.** Không. Mới có dữ liệu trên **cùng** device/toolchain/fixture; không thể suy mọi điện thoại sẽ cải thiện đúng 45 ms hoặc kích thước AAB sẽ luôn 34.5 MB. Cần nhiều devices/iterations và theo dõi crash, memory, offline invariants.

**41.** Library `:legacy-importer` sở hữu contract runtime bằng tên JVM; hợp lý để publish targeted rule trong `consumerProguardFiles("consumer-rules.pro")` để mọi app dùng AAR được hỗ trợ.

**42.** Mỗi app copy wildcard khiến code thừa tồn tại, dễ lệch rules giữa X/Y, khó nâng SDK và gây bloat. Consumer rule hẹp tập trung trách nhiệm ở nơi định nghĩa runtime API, dễ test/version.

**43.** Tạo **consumer test app** dùng AAR qua dependency thực, bật minify và chạy `Class.forName(dynamicName)` + importer function trên thiết bị; đảm bảo X/Y không cần app-wide wildcard. Kiểm effective rules và size.

**44.** `@Keep` đặt trên class có thể giữ rộng hơn cần và tăng coupling với AndroidX/build tooling. Cần xem retention/rule support, class vs method scope, readability và khả năng gỡ; không coi annotation thay cho minified test.

**45.** Cần **qaMinified/release-like** variant có `isMinifyEnabled=true`, test signing key và cùng rules/đường code phát hành. Chạy instrumentation/smoke plugin, DTO, WorkManager, JNI, Room; debug tests vẫn hữu ích nhưng không thay thế.

**46.** Không. Minified QA có thể ký bằng debug/test key; production upload key chỉ thuộc protected release job. PR chưa review không nên có khả năng ký sản phẩm upload lên Play.

**47.** Lưu `mapping.txt` đúng versionCode/commit/build SHA, bảo vệ quyền truy cập/retention, dùng Retrace hoặc Crash reporter với mapping **cùng bản**. Không dùng mapping v2 cho crash v1.

**48.** WorkManager persist class name/WorkSpec và Room persist pending mutation; fresh install không chứa job/data cũ. Chỉ upgrade test mới thấy đổi tên Worker, migration, idempotency và tính bền của A/B outbox.

**49.** Có thể. Static factory `CsvNoteImporter()` là call site compiler/R8 nhìn thấy; không còn dynamic JVM name contract của importer. Nếu không có reflection path khác, targeted rule có thể không còn cần.

**50.** Search các call paths/configs đang dùng importer, xác minh không còn legacy loader, kiểm minified app có thể import `csv` cho A/B, kiểm thiếu class ở các variants/dynamic features, và xem size/`-whyareyoukeeping` trước-sau. Gỡ rule theo thay đổi code và rerun test.

**51.** Registry tĩnh chỉ cho phép **IDs được app chủ động hỗ trợ**, không để remote config chọn arbitrary JVM class; code dễ review/version, giảm runtime reflection failures, phù hợp app security. Vẫn phải kiểm accountId và input CSV để không ghi sai A/B.

**52.** Ghi lý do bỏ: plugin JVM name contract đã thay bằng registry IDs, test đường importer A/B trong minified build, owner chịu trách nhiệm và điều kiện nếu sau này đưa reflection trở lại. Giữ regression test, không giữ một rule vô nghĩa “để an tâm”.

</details>

### 41.1. Gợi ý tự đánh giá năm câu thảo luận

- **Constructor vs named method:** chỉ giữ constructor không đủ nếu code còn dùng `getDeclaredMethod("parse")`; phải giữ tên/chữ ký method.
- **`-keepnames`:** không bảo đảm class tồn tại, nên không đủ cho dynamic-only loader.
- **Class rename an toàn:** nếu tên chỉ dùng trong code R8 phân tích được và không là phần của contract/persisted state/external config, rename có thể hợp lệ.
- **Keep rules vs account correctness:** giữ Room/DTO class không tự sửa query thiếu `WHERE accountId` hoặc Worker dùng token B cho outbox A; cần data/business tests độc lập.
- **So sánh trước/sau:** ghi source commit, Gradle/AGP/R8/dependency versions, variant, signing mode, dataset, thiết bị/ABI/refresh rate, cache, network, kết quả từng feature và artifact-size methodology.


## 42. Checklist rà soát keep rules trước khi phát hành

### 42.1. Hiểu công cụ và phạm vi

- [ ] Đã bật `isMinifyEnabled=true` cho release variant cần phát hành.
- [ ] `isShrinkResources` được bật/chọn theo AGP và đã test dynamic resources.
- [ ] Build sử dụng Gradle/AGP/Kotlin/R8 versions được kiểm soát.
- [ ] Không thay tối ưu production bằng `-dontshrink` hoặc `-dontoptimize` vô điều kiện.
- [ ] Không có `-keep class ** { *; }` trong app rules nếu không có một ngoại lệ đặc biệt được phê duyệt và chứng minh.
- [ ] Không giữ nguyên `com.example.notes.**` chỉ vì app dùng Compose/Room/WorkManager.
- [ ] Hiểu ba nguồn rules: Android defaults, library consumer rules, app rules.
- [ ] Đã xác định rule nào là app-specific và rule nào cần thuộc library consumer file.
- [ ] Không copy mọi gợi ý `missing_rules.txt` mà không phân loại.
- [ ] Không có `-dontwarn **`; các scoped suppressions đều có lý do/test.
- [ ] Không giữ toàn bộ runtime annotation metadata nếu thư viện chỉ dùng một attribute cụ thể, trong mức có thể kiểm soát.
- [ ] Không dùng `-keepnames` như giải pháp duy nhất cho class chỉ có dynamic string lookup.
- [ ] Không dùng `allowshrinking` khi class phải tồn tại để reflection tạo instance.
- [ ] Không dùng `allowobfuscation` khi runtime contract cần chính tên JVM class/method/field gốc.
- [ ] Có lý do cụ thể cho mỗi rule và một người/nhóm sở hữu.

### 42.2. Reflection và serialization

- [ ] Đã tìm call site `Class.forName`/`getDeclaredConstructor`/`getDeclaredMethod`.
- [ ] Đã ghi đúng fully-qualified class name của plugin legacy.
- [ ] Rule chỉ giữ constructor/method/field mà reflection thật sự dùng.
- [ ] Nếu plugin được tạo qua factory tĩnh, đã thử gỡ rule cũ.
- [ ] Không giữ helpers không dùng chỉ vì cùng class.
- [ ] Gson DTO có JSON schema mapping rõ; test `@SerializedName` trên build minified.
- [ ] Nếu giữ annotated fields, đã kiểm class vẫn reachable theo đường khác.
- [ ] Runtime annotation/signature metadata được giữ **khi cần**, không theo cảm tính.
- [ ] Có test `TypeToken<List<Dto>>` nếu dùng generic reflection.
- [ ] Moshi/kotlinx.serialization generator/consumer rules được kiểm theo dependency version.
- [ ] Retrofit interface/converter tests chạy trên build minified với fixture ổn định.
- [ ] Room entity không bị giữ rộng chỉ vì tồn tại trong database.
- [ ] Khi DTO và Room entity dùng chung class, đã đánh giá tách model để giảm coupled runtime rules.
- [ ] Khi thay serializer/library version, test legacy JSON keys/schema vẫn pass.

### 42.3. Worker, JNI và Android runtime

- [ ] WorkerFactory/Hilt config đúng, kể cả bản release minified.
- [ ] Có test WorkManager tạo Worker thật trên thiết bị.
- [ ] Có test app upgrade với WorkSpec cũ còn chờ, không chỉ fresh install.
- [ ] Room outbox A/B và mutation IDs không bị mất khi Worker class rename/migration.
- [ ] Nếu runtime lấy Worker theo tên class, đã kiểm consumer/default rules và compatibility.
- [ ] JNI bridge dùng đúng method/class names theo hình thức registration.
- [ ] Native library được đóng gói đủ ABI theo thiết bị mục tiêu.
- [ ] Không “chữa” thiếu `.so` bằng Java keep rules.
- [ ] Manifest components vẫn tạo đúng sau minify/manifest merge.
- [ ] Dynamic feature được cài trước khi runtime load class.
- [ ] Resources được lấy theo tên động có solution resource shrinking phù hợp hoặc đã chuyển sang tham chiếu `R.` tĩnh.
- [ ] Nếu dùng `@Keep`, phạm vi annotation nhỏ nhất và quy tắc có hiệu lực trên toolchain.
- [ ] Release AAB/APK signing và R8 correctness được kiểm riêng; PR không cần upload key production.

### 42.4. Kiểm thử và chẩn đoán

- [ ] Có kịch bản tái hiện lỗi trên **qaMinified/release-like**, không chỉ debug.
- [ ] Tên class/field/method runtime string được ghi trong test fixture.
- [ ] Có stacktrace và versionCode/build SHA liên quan.
- [ ] `mapping.txt` cùng build được lưu và có thể Retrace.
- [ ] Đã so code path với `-whyareyoukeeping`/consumer rules khi cần.
- [ ] Đã phân biệt R8 removal, obfuscation, metadata loss, missing dependency, missing native library và missing resource.
- [ ] Không thêm nhiều rules cùng một lúc trước khi hiểu nguyên nhân, trừ khi có kế hoạch triage từng thay đổi.
- [ ] Thêm rule xong có chạy lại cùng lỗi/cùng thiết bị.
- [ ] Đã test CSV importer dynamic loading và named method reflection.
- [ ] Đã test Gson/JSON fields và generic list parsing.
- [ ] Đã test JNI trên ABI có hỗ trợ.
- [ ] Đã test Room + WorkManager trên bản minified và sau app upgrade.
- [ ] Đã test account A:N01/B:N01 không trộn dữ liệu sau đổi code/refactor.
- [ ] Đã test các dòng Room outbox chưa ACK còn bền qua process death/update.
- [ ] Có kiểm thử AAB-generated APKs/Play-like delivery nếu release dùng dynamic features/splits.
- [ ] Không coi test APK ký debug là bằng chứng upload certificate production đúng.
- [ ] Có thể phát hiện một rule bị gỡ khiến regression trong CI.
- [ ] Bug report lưu nguyên nhân, rule added, expected contract, test và kết quả.

### 42.5. Kích thước và chất lượng sau tối ưu

- [ ] Đã so compressed DEX và tổng APK/AAB size theo cùng phương pháp.
- [ ] Có số liệu trước/sau trên cùng toolchain/dependency/source changes phù hợp.
- [ ] Đã đo startup/frame metrics khi tối ưu ảnh hưởng đường nóng.
- [ ] Có test UI Compose/Room/Flow chính, không chỉ test một importer.
- [ ] Có regression tests cho WorkManager offline sync/ACK và network retry.
- [ ] Không chấp nhận giảm kích thước nếu dữ liệu/ACL bị sai.
- [ ] Không tuyên bố kết quả benchmark trên một máy áp dụng cho mọi máy.
- [ ] Đã lưu mapping/deobfuscation artifacts với quyền/retention phù hợp.
- [ ] Rule comment có owner, ticket/test reference và điều kiện gỡ.
- [ ] Đã review lại rules khi bỏ một library hoặc thay đổi reflection contract.
- [ ] Chỉ đánh dấu release ready khi vừa **đúng tính năng** vừa đạt hiệu năng/kích thước mong đợi.

## 43. Tài liệu tham khảo

Những liên kết sau giúp tra cứu quy tắc và hành vi của **phiên bản Android Gradle Plugin/R8 đang dùng**. Khi đọc ví dụ ProGuard từ nguồn cũ, đối chiếu lại vì library consumer rules và tối ưu có thể thay đổi theo toolchain.

### 43.1. Android và R8

- [Android Developers — Shrink, obfuscate, and optimize your app](https://developer.android.com/build/shrink-code): bật R8, resource shrinking, keep rules và build outputs.
- [Android Developers — App optimization](https://developer.android.com/topic/performance/app-optimization): nguyên lý tối ưu ứng dụng, R8 và hướng dẫn thực hành.
- [Android Developers — Keep rules overview](https://developer.android.com/topic/performance/app-optimization/keep-rules-overview): phạm vi rules, APIs/entry points cần giữ, vì sao không nên giữ quá rộng.
- [Android Developers — Keep rule examples](https://developer.android.com/topic/performance/app-optimization/keep-rule-examples): ví dụ reflection và giới hạn thành phần được giữ.
- [Android Developers — Configure build variants](https://developer.android.com/build/build-variants): minified release-like variant và source-set/build-type behavior.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): AAB/split APKs và đóng gói cho Google Play.
- [Android Developers — bundletool](https://developer.android.com/tools/bundletool): xây/test APKs từ app bundle.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): phân biệt upload key và app signing key.
- [Android Developers — Reduce your app size](https://developer.android.com/topic/performance/reduce-apk-size): đo/code/resource size và thực hành đóng gói.
- [Android Developers — Analyze your build](https://developer.android.com/build/build-analyzer): điều tra build/tooling bottlenecks theo Android Studio.

### 43.2. Library contracts, Kotlin và native

- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO/codegen, entity/SQLite và xây database.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): worker/factory, persistent work và test.
- [Android Developers — Hilt](https://developer.android.com/training/dependency-injection/hilt-android): generated DI, worker integration.
- [Android Developers — Jetpack Compose performance](https://developer.android.com/develop/ui/compose/performance): compiler/runtime và đo thay đổi UI.
- [Android Developers — JNI tips](https://developer.android.com/training/articles/perf-jni): class/method signatures, JNI register/native entry points.
- [Android Developers — Android NDK](https://developer.android.com/ndk): native packaging và ABI.
- [Gson — Troubleshooting](https://github.com/google/gson/blob/main/Troubleshooting.md): reflective serialization, R8/ProGuard và consumer rules theo version.
- [Moshi — Project README](https://github.com/square/moshi): reflection vs codegen, DTO parsing.
- [kotlinx.serialization — Guide](https://github.com/Kotlin/kotlinx.serialization/blob/master/docs/serialization-guide.md): compiler plugin generated serializers và schema.
- [Retrofit — Project repository](https://github.com/square/retrofit): proxy/annotation interfaces, converter và consumer rules theo release.

### 43.3. Diagnostics, kiểm thử và phát hành

- [Android Developers — Test apps on Android](https://developer.android.com/training/testing): unit/instrumentation/UI tests.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): performance test trên release-like build.
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing): phân tích startup/frame/CPU khi cần.
- [Firebase Crashlytics — Deobfuscate reports](https://firebase.google.com/docs/crashlytics/get-deobfuscated-reports): mapping/retrace artifact theo build.
- [Guardsquare — ProGuard manual](https://www.guardsquare.com/manual/configuration/usage): ngữ pháp keep directives và option semantics (đối chiếu với R8 behavior).
- [Android Gradle Plugin release notes](https://developer.android.com/build/releases/gradle-plugin): thay đổi R8/AGP/packaging/variant behavior.
- [Google Play Console Help — Android App Bundles](https://support.google.com/googleplay/android-developer/answer/9844279): phát hành AAB và kiểm tra package/update.

**Hướng sử dụng tài liệu:** Bắt đầu từ Android Developers/R8 cho rule syntax/build setup, sau đó tới **tài liệu chính xác phiên bản thư viện** cho Gson, Retrofit, Room/Hilt/WorkManager. Một đoạn keep rule lấy từ Stack Overflow nhiều năm trước không thay thế kiểm tra consumer rules hiện tại.

## 44. Tổng kết: giữ đúng contract, không giữ toàn bộ mã

R8 an toàn khi biết những gì runtime thực sự cần. Một mã gọi trực tiếp qua Kotlin/Java thường được R8 phân tích; một class được tải bằng **chuỗi runtime**, một method được tìm bằng **tên phản chiếu**, một field JSON được đọc qua **annotation**, một JNI method được nối bằng **tên symbol** hay một Worker class đã **lưu trong WorkDatabase** cần được xử lý theo từng contract riêng.

Quy trình ngắn nhất có thể tin cậy:

1. **Tái hiện:** cùng feature/input trên debug và minified release-like; ghi stack/version.
2. **Phân loại:** class/method/field bị remove/rename? metadata thiếu? hay native/resource/dependency/feature không có?
3. **Truy vết:** xem caller reflection/JNI/serializer, consumer rules, mapping và R8 diagnostics.
4. **Giữ tối thiểu:** class cụ thể + constructor/method/field cần thiết, modifiers chỉ khi contract cho phép.
5. **Kiểm thử:** chạy plugin, JSON, Worker, JNI, Room/Compose/outbox và app upgrade trên build đã R8.
6. **Đo lại:** kích thước DEX/AAB, startup/frame metrics, crash-free behavior trên thiết bị đại diện.
7. **Bảo trì:** comment lý do/owner/test, gỡ rule khi runtime contract thay đổi, không để wildcard tồn tại vô hạn.

**Điểm nhớ cuối cùng:** Một keep rule tốt không phải rule làm crash biến mất nhanh nhất bằng cách giữ mọi thứ. Đó là rule **nhỏ nhất bảo vệ đúng runtime contract có thật, được xác minh trên bản release đã tối ưu và không làm mất dữ liệu/khả năng cập nhật ứng dụng**. Giữ toàn bộ mã khiến quá trình đóng gói nặng hơn và che lỗi; giữ đúng thành phần giúp R8 làm việc mà ứng dụng vẫn an toàn khi đưa lên Google Play.

