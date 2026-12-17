# Lưu mapping để đọc lỗi của bản đã rút gọn

Trong bản `debug`, một lỗi khi người dùng mở ghi chú có thể hiển thị stack trace rõ ràng: `NoteDetailViewModel.open(NoteDetailViewModel.kt:83)`. Nhưng sau khi phát hành bản `release` đã được **R8 rút gọn, tối ưu và đổi tên mã**, báo cáo trên thiết bị có thể chỉ hiện `a.b.c(Unknown Source:42)`. Nếu nhóm phát triển không lưu đúng **`mapping.txt` của chính bản đã phát hành**, việc xác định class, method và dòng nguồn gốc có thể trở nên rất khó hoặc sai lệch.

Bài này thuộc chương **Ký và đóng gói**, trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel/Flow, lưu dữ liệu bằng Room, đồng bộ offline bằng WorkManager, kiểm thử và phát hành lên Google Play. Trọng tâm là **lưu tệp mapping để đọc crash của bản R8-obfuscated**, từ khi đóng gói APK/AAB, lưu trữ artifact, tới khi phân tích stack trace production bằng **R8 Retrace, Play Console và Firebase Crashlytics**.

> **Nguyên tắc không được phá vỡ:** Một tệp mapping chỉ đáng tin khi ghép đúng với **output R8 sinh ra APK/AAB cụ thể**. Giữ đúng tên `mapping.txt` nhưng lấy từ một lần build khác, dù cùng Git commit hoặc cùng `versionName`, **không đủ** để kết luận stack trace đã được giải mã chính xác.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân biệt `shrinking`, `obfuscation` và `optimization` của R8.
2. Hiểu vì sao stack trace bản release có tên như `a.b.c` hoặc dòng nguồn khác bản debug.
3. Giải thích mapping là gì, mapping **không** chứa gì, và tại sao phải lưu lại.
4. Xác định đường dẫn `<module>/build/outputs/mapping/<variant>/mapping.txt` khi build rút gọn.
5. Kiểm tra Gradle `isMinifyEnabled` và variant thực sự được xuất bản.
6. Phân biệt `mapping.txt` với `configuration.txt`, `usage.txt`, `seeds.txt`, APK/AAB, keystore và native debug symbols.
7. Ghép mapping với `applicationId`, `versionCode`, `versionName`, flavor/build type, commit, CI run và hash của artifact.
8. Xây dựng chính sách **mỗi bản phát hành một bộ artifact không ghi đè**.
9. Hiểu vì sao build lại từ cùng source không bảo đảm thay thế mapping cũ.
10. Đề xuất lưu artifact an toàn, kiểm soát truy cập và thời hạn lưu hợp lý.
11. Viết checkpoint CI thất bại khi mapping thiếu/rỗng hoặc không được lưu.
12. Tính checksum SHA-256 để kiểm tra tệp mapping không bị thay đổi khi lưu/chuyển.
13. Dùng lệnh `retrace` với đúng mapping và trace.
14. Đọc lại Java/Kotlin exception chain sau retrace và định vị source tương ứng.
15. Hiểu giới hạn khi code được inline, tối ưu hóa hoặc thiếu line metadata.
16. Biết cách Google Play tự lấy mapping từ AAB hợp lệ khi dùng AGP hỗ trợ.
17. Biết cách gắn/upload deobfuscation file cho APK hoặc khi Play Console yêu cầu.
18. Hiểu Crashlytics Gradle plugin tự tải mapping lên và cách kiểm tra trạng thái.
19. Phân biệt Play Console mapping upload và Crashlytics mapping upload là **hai đích khác nhau**.
20. Không công khai mapping trong kho mã hoặc gói giao cho khách hàng khi không cần thiết.
21. Nhận biết crash Java/Kotlin khác native SIGSEGV, ANR và lỗi nghiệp vụ được xử lý.
22. Thực hành khôi phục crash trong màn hình ghi chú từ một trace giả định.
23. Xử lý incident khi mapping thất lạc, nhầm version, upload trễ hoặc công cụ tự retrace sai.
24. Viết báo cáo chẩn đoán có bằng chứng, điều chưa chắc chắn và regression test.
25. Chỉ xác nhận thành công sau khi kiểm chứng **mapping đúng** và **trace thực sự giải mã**.

## 2. Tình huống chuẩn: sổ tay offline-first phát hành trên Google Play

Ứng dụng Notebook có màn hình danh sách ghi chú Compose, màn hình chi tiết lấy `noteId` từ Navigation/SavedStateHandle, ViewModel đọc Room, WorkManager đồng bộ các ghi chú `pendingSync`. Nhóm đã xuất bản phiên bản `2.4.7`. Vài người dùng báo ứng dụng tự đóng khi mở một thông báo cũ trỏ đến ghi chú đã bị xóa.

**Dữ kiện ví dụ hoàn toàn giả định**:

| Thuộc tính | Giá trị fixture | Ý nghĩa |
| --- | --- | --- |
| Package / application ID | `com.example.notebook` | Phân biệt ứng dụng. |
| Phát hành | `2.4.7` | `versionName` để hiển thị. |
| Version code | `247` | Định danh phiên bản trong Play. |
| Variant đã build | `prodRelease` | Flavor `prod` + build type `release`. |
| Git commit | `8f12c9e` | Nhãn commit giả định, không phải hash thật. |
| CI run | `build-8421` | Một lần build cụ thể. |
| Artifact gửi Play | `app-prod-release.aab` | Tên ví dụ, thực tế phụ thuộc Gradle. |
| Mapping gốc | `app/build/outputs/mapping/prodRelease/mapping.txt` | Output của đúng lần build. |
| Note ID được mở | `note-a-404` | Ghi chú đã xóa trong Room test. |
| Account đang dùng | `user-a` | Cần truy vấn theo owner. |
| Báo cáo lỗi | `NullPointerException` trong màn hình note detail | Cần retrace để biết nơi throw. |
| Trace bị rút gọn | `a.b.c(Unknown Source:42)` | Chưa biết class gốc. |

Trong sản phẩm thật, **không** sử dụng note/account ID, nội dung ghi chú hoặc token người dùng để đặt tên artifact hay trace. Các nhãn trên chỉ phục vụ học tập.

### 2.1. Bài toán có hai phần độc lập

- **Bảo toàn khả năng giải mã:** lưu mapping và bằng chứng mapping khớp AAB đã xuất bản.
- **Sửa nguyên nhân crash:** sau retrace, điều tra Room null/deep link/owner, patch UI và viết regression test.

Có mapping đúng **không tự sửa crash**; sửa crash mà **không giữ mapping** sẽ khiến nhóm khó giải quyết các incident về sau.

## 3. R8 thực hiện những công việc gì?

Trong bản build được cấu hình tối ưu, R8 có thể:

- **Shrinking:** bỏ code và các thành phần mà phân tích thấy không cần.
- **Obfuscation:** đổi tên class/method/field thành tên ngắn, ví dụ `a.b.c`.
- **Optimization:** inline, gộp, sắp xếp hoặc viết lại một số cấu trúc để mã tốt hơn.
- **Resource shrinking:** cơ chế phối hợp tương ứng ở Android Gradle Plugin nếu được cấu hình/phù hợp.

Sự thay đổi không nhất thiết chỉ là đổi tên chữ. Khi optimizer inline hoặc gộp class, call stack sau R8 có thể khác cấu trúc source ban đầu. Vì vậy mapping không chỉ là một danh sách tên đơn giản; R8 lưu metadata giúp retrace khôi phục thông tin có thể khôi phục từ build đó.

### 3.1. Ví dụ trước và sau rút gọn

Mã Kotlin nguồn (mang tính minh họa):

```kotlin
package com.example.notebook.ui

class NoteDetailViewModel(
    private val repository: NoteRepository
) {
    suspend fun open(noteId: String): String {
        val note = repository.findById(noteId)
        return note!!.title
    }
}
```

`NoteRepository` là interface của app giả định. `!!` là **anti-pattern cố ý để minh họa crash**, không phải cách được khuyến nghị khi repository trả null hợp lệ.

Trace dễ đọc từ build không rút gọn:

```text
FATAL EXCEPTION: main
java.lang.NullPointerException
    at com.example.notebook.ui.NoteDetailViewModel.open(
        NoteDetailViewModel.kt:83
    )
    at com.example.notebook.ui.NoteRouteKt.NoteDetailRoute(
        NoteRoute.kt:56
    )
```

Trace dạng release có thể thấy:

```text
FATAL EXCEPTION: main
java.lang.NullPointerException
    at a.b.c(Unknown Source:42)
    at d.e.f(Unknown Source:18)
```

Hai trace trên là **fixture khái niệm**, chưa khẳng định là cùng một exception từ một bản R8 thật. Chỉ mapping đúng cho build `prodRelease` mới cho phép xác định chúng có liên hệ không.

### 3.2. Đừng tắt tối ưu chỉ vì crash khó đọc

Giải pháp đúng là lưu và sử dụng mapping. Không nên giữ nguyên toàn bộ tên với những keep rules quá rộng chỉ để báo lỗi “đẹp”, vì có thể làm giảm hiệu quả shrinking/optimization. Nếu có vấn đề do reflection/serialization bị R8 phá, sửa **keep rules có phạm vi cần thiết** và test release, không vô hiệu toàn bộ R8 theo phản xạ.

## 4. `mapping.txt` dùng làm gì?

`mapping.txt` là tệp kết quả của R8/ProGuard-compatible obfuscation, chứa thông tin ánh xạ tên gốc sang tên đã đổi và metadata khác khi được sinh. Công cụ `retrace` dùng nó để đọc ngược stack trace.

Một đoạn **giản lược** minh họa hình dạng file:

```text
com.example.notebook.ui.NoteDetailViewModel -> a.b:
    80:85:java.lang.String open(java.lang.String):80:85 -> c
com.example.notebook.ui.NoteRouteKt -> d.e:
    56:56:void NoteDetailRoute():56:56 -> f
```

Đây là **mapping giả để giải thích ký hiệu**, không phải output R8 thật cần đưa vào `retrace`. Cú pháp/method range/metadata thực tế phụ thuộc compiler, optimizer và phiên bản tool. Một tệp thật có thể có nhiều dòng, comments/version markers, signatures và inline mappings.

### 4.1. Những gì mapping có thể giúp khôi phục

- Tên class/method/field ở mã do R8 đổi tên.
- Một số thông tin file và line number khi build giữ/emits metadata.
- Các frames gốc cho trường hợp inline/optimization mà mapping đủ thông tin.
- Nhận diện code app so với tên obfuscated không có ngữ nghĩa.

### 4.2. Những gì mapping không thể làm thay

- Không chứa source code Kotlin để đọc business logic.
- Không chứng minh người dùng đã thao tác gì trước khi crash.
- Không thay thông tin `applicationId`, `versionCode` hay build SHA.
- Không khôi phục bằng chứng log đã bị thiếu nếu crash reporter không thu được trace.
- Không chứng minh một frame đã retrace chính xác khi mapping lấy từ release khác.
- Không giải mã trực tiếp native `SIGSEGV` trong `.so`.
- Không là keystore, upload key, app signing key, chứng chỉ hay mật khẩu ký.
- Không là phương án bảo vệ người dùng khỏi mất note hoặc sync duplicate.

### 4.3. Mapping đúng nhưng source đang xem sai revision

Nếu trace retrace trỏ `NoteDetailViewModel.kt:83`, hãy mở **source của commit đã build**. Dòng 83 trên nhánh `main` hiện tại có thể đã đổi; nhìn vào nhánh mới rồi đổ lỗi cho một hàm khác là sai. Cần lưu commit/build identifier song hành với mapping.

## 5. Ranh giới: mapping, cấu hình R8 và native symbols

| Artifact | Sinh ra/tồn tại ở đâu | Dùng để | Không dùng để |
| --- | --- | --- | --- |
| **`mapping.txt`** | `build/outputs/mapping/<variant>/` | Retrace Java/Kotlin obfuscation. | Ký AAB/APK hoặc native symbolication. |
| `configuration.txt` | Cùng thư mục mapping, tùy build | Xem rules R8 đã merge khi tối ưu. | Đổi obfuscated class thành source name. |
| `usage.txt` | R8 output tùy cấu hình | Xem thành phần bị remove. | Retrace stack frames. |
| `seeds.txt` | Output tùy cấu hình | Phân tích mục được giữ bởi rules. | Retrace thay `mapping.txt`. |
| APK/AAB | Build outputs | Phân phối/cài app. | Thay thế private mapping archive trong mọi trường hợp. |
| `*.so` + native debug symbols | NDK/AGP/CI | Symbolicate native frames/addresses. | Retrace Kotlin class names. |
| Keystore/signing key | Kho khóa riêng | Ký artifacts phát hành. | Giải mã stack trace. |
| Source revision/Git commit | VCS | Đọc code thật của release. | Thay mapping bị thất lạc. |
| Metrics/crash events | Play Console/Crashlytics/logcat | Biết thời điểm, thiết bị, tần suất, impact. | Tự xác định R8 class name không cần mapping. |

Một ứng dụng có JNI/C++ có thể cần **cả mapping Java/Kotlin và native symbols**, nhưng đây là hai loại tệp khác nhau và quy trình upload khác nhau.

### 5.1. Vì sao nằm trong chương Ký và đóng gói?

Mapping là **artifact đi kèm mỗi gói phát hành**. Công đoạn build release không hoàn tất về khả năng hỗ trợ vận hành nếu chỉ lưu AAB và bỏ mapping, dù AAB đã ký đúng. Lưu mapping phải nằm trong release checklist bên cạnh kiểm versionCode, signing identity, kiểm thử và upload Play.

## 6. Bật R8 cho đúng variant phát hành

Ví dụ phần cấu hình Kotlin DSL của module `:app`:

```kotlin
android {
    buildTypes {
        getByName("release") {
            isMinifyEnabled = true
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

Đây là **đoạn chèn trong `android { }` của project Android Gradle Plugin**; không phải tệp Gradle hoàn chỉnh. Tên `prodRelease` chỉ xuất hiện nếu dự án có flavor `prod`. Với dự án không có flavors, variant thường là `release`.

### 6.1. Điều phải kiểm tra trước khi lưu mapping

1. `applicationId` của variant này là package thực sự phát hành.
2. `versionCode`/`versionName` đúng với bản được upload.
3. Variant `prodRelease` có `isMinifyEnabled=true`.
4. `proguardFiles` và consumer rules thực tế đã được áp dụng.
5. Không nhầm `debug` hoặc `stagingRelease` với `prodRelease`.
6. CI tạo chính artifact sẽ publish, không build lại sau khi archived mapping.
7. Đường output mapping thực có trong lần build đó và không rỗng.
8. Source revision/release tag ở trạng thái nhất quán.
9. AAB/APK checksum được ghi ngay sau build.
10. Archive mapping cùng run đó, **trước một Gradle build khác có thể ghi đè output**.

### 6.2. Không nhầm `shrinkResources` với `minifyEnabled`

Một build có thể cấu hình resource shrinking hoặc minification riêng theo AGP/version. Tệp R8 mapping liên quan **code optimization/obfuscation**, không phải chỉ vì app có ảnh/file resources được loại bỏ. Kiểm actual variant artifacts và AGP docs, không suy từ việc AAB có kích thước nhỏ.

### 6.3. Nếu mapping không được sinh

Không tự tạo một file `mapping.txt` rỗng hay copy mapping debug để pass CI. Hãy tìm nguyên nhân: variant build chưa minify, task build không chạy, output nằm ở variant khác, pipeline copy sớm hoặc plugin config khác. Nếu bản không obfuscate, xác định rõ `mapping not applicable` theo policy, không báo “mapping đã lưu” khi thực ra không có.

## 7. Mapping nằm ở đâu sau build?

Android Gradle Plugin xuất tệp mapping ở một đường đi dạng:

```text
<app-module>/build/outputs/mapping/<variant>/mapping.txt

Ví dụ không có flavor:
app/build/outputs/mapping/release/mapping.txt

Ví dụ có flavor prod:
app/build/outputs/mapping/prodRelease/mapping.txt
```

**Đường dẫn trên là mẫu và ví dụ**, không phải pathname cam kết cho mọi custom build. AGP/plugin cấu hình đặc biệt có thể đổi module/variant/output. Phải xác minh output thật.

### 7.1. Một lần build có nhiều output

```text
app/build/outputs/
├── bundle/
│   └── prodRelease/
│       └── app-prod-release.aab
├── apk/
│   └── prod/
│       └── release/
│           └── app-prod-release.apk
└── mapping/
    └── prodRelease/
        ├── mapping.txt
        └── configuration.txt
```

Đây là **cây thư mục minh họa**, không khẳng định AGP luôn sinh cả APK và AAB trong cùng task, hoặc luôn có mọi tệp phụ. Mapping của `prodRelease` không thể dùng cho `stagingRelease` chỉ vì hai variants cùng commit.

### 7.2. Tại sao phải lưu **ngay** khi có bản phát hành?

Khi build lại, file tại `build/outputs/mapping/<variant>/mapping.txt` có thể **bị ghi đè**. Build cache, R8 version, input dependencies, flags, classpath, toolchain hoặc code khác cũng có thể làm mapping khác. Không dựa vào khả năng build lại “gần giống” để giải mã một release đang phục vụ hàng triệu người dùng.

### 7.3. Khác biệt giữa source revision và binary identity

Hai artifacts có thể cùng Git commit nhưng khác:

- VersionCode và build config.
- Product flavor/dynamic feature contents.
- Dependencies được resolve.
- Version Gradle/AGP/R8/Kotlin.
- Resigning/repackaging hoặc split generation.
- Environment variables và codegen inputs.
- Thứ tự build hoặc intermediate artifacts.

Ngay cả khi tên mapping trùng, phải ưu tiên **chính mapping được lưu từ lần tạo binary đã phát hành**.

## 8. Release identity: khóa ghép mapping với AAB/APK

Một metadata record tốt cần trả lời: “Tệp này dùng để giải mã trace của gói nào?”

| Field | Ví dụ fixture | Có cần? |
| --- | --- | --- |
| `applicationId` | `com.example.notebook` | **Bắt buộc** để chọn app. |
| `versionCode` | `247` | **Bắt buộc** để chọn release. |
| `versionName` | `2.4.7` | Hữu ích, không đủ một mình. |
| `variant` | `prodRelease` | **Bắt buộc** khi có nhiều variants. |
| `CI build ID` | `build-8421` | Định danh lần build cụ thể. |
| `Git commit` | `8f12c9e` | Xác định source revision. |
| `artifact type/name` | `AAB: app-prod-release.aab` | Phân biệt artifact. |
| `artifact SHA-256` | `<hex SHA-256 thực>` | Kiểm tính toàn vẹn binary. |
| `mapping SHA-256` | `<hex SHA-256 thực>` | Kiểm tính toàn vẹn mapping. |
| `toolchain` | `AGP/R8/Kotlin/JDK versions` | Phục vụ điều tra khác biệt. |
| `created UTC` | `2026-12-15T...Z` | Audit. |
| `Play track/upload state` | `internal/production/...` | Xác nhận đúng artifact đã publish. |
| `Crashlytics mapping upload` | `verified/not verified` | Xác minh luồng báo crash. |

**Không tự bịa hash.** Trong bài, `<hex SHA-256 thực>` là placeholder để người học lấy từ chính artifact khi chạy thực tế; không copy một chuỗi hex giả rồi trình bày như fingerprint đã kiểm.

### 8.1. Vì sao versionCode không đủ khi build lại?

Play quản lý versionCode để định danh phiên bản phân phối, nhưng **mapping thuộc một kết quả build cụ thể**. Nếu CI tạo AAB một lần để test, rồi build AAB mới cùng `versionCode=247` để upload, mapping của bản kiểm thử có thể không khớp binary đã publish. Cách xử lý là **build một lần, promote đúng artifact**, không tùy tiện rebuild khi đưa qua tracks.

### 8.2. Dynamic features/flavors cần xác minh output

Với Android App Bundle có dynamic feature modules, R8/AGP xử lý các module cùng cấu hình bundle. Cần lưu mapping **cuối cùng phù hợp với AAB được xuất bản**, không lấy một mapping trung gian ở library/feature module rồi dùng cho stack toàn app. Test bằng một trace thật trong feature nếu ứng dụng có.

## 9. Quy trình lưu trữ an toàn theo từng release

Một release pipeline nên làm:

```mermaid
flowchart TD
    A["Chốt source commit + versionCode + variant"] --> B["Build AAB/APK rút gọn MỘT lần"]
    B --> C{"mapping.txt tồn tại và không rỗng?"}
    C -- Không --> X["Block release / điều tra cấu hình"]
    C -- Có --> D["Tính SHA-256 artifact + mapping"]
    D --> E["Lưu package, mapping, metadata vào archive bất biến"]
    E --> F{"Đọc lại / checksum khớp?"}
    F -- Không --> X
    F -- Có --> G["Upload AAB/APK của đúng lần build"]
    G --> H["Xác minh Play/Crashlytics deobfuscation"]
    H --> I["Giữ archive theo vòng đời support của release"]
```

### 9.1. Cấu trúc archive minh họa

```text
release-artifacts/
└── com.example.notebook/
    └── versionCode-247/
        └── prodRelease/
            └── build-8421/
                ├── mapping.txt
                ├── app-prod-release.aab
                ├── SHA256SUMS
                ├── release-info.txt
                └── upload-verification.txt
```

Đây là **đường dẫn tư duy**, không yêu cầu lưu trong working tree của Git. Thực tế nên chọn **private artifact repository/object storage có versioning, retention và quyền truy cập**, được tổ chức theo mỗi build để không đè tệp cũ.

### 9.2. Không ghi đè archive

- Key lưu archive có `applicationId`/`versionCode`/`variant`/`buildId`.
- Từ chối upload nếu key đã tồn tại mà hash khác.
- Nếu cần sửa metadata, dùng **append-only audit record** hoặc versioned metadata, không thay mapping.
- CI tránh tác vụ cleanup vô ý xóa mapping trước khi đưa lên kho.
- Đặt retention đủ dài cho phiên bản còn được cài đặt và khoảng thời gian điều tra incident.
- Quản lý lifecycle xóa artifact theo policy của tổ chức, không dùng “keep 7 days” mặc định của một CI nếu app được hỗ trợ lâu hơn.

### 9.3. Tách quyền truy cập

Mapping có thể tiết lộ tên các lớp/hàm và cấu trúc code. Nó không phải private key, nhưng **không nên công khai** nếu không có lý do. Giới hạn quyền đọc cho nhóm phát hành/điều tra, mã hóa khi lưu/chuyển theo hạ tầng, ghi audit ai tải, không commit vào public repository. Những người xử lý crash chỉ cần quyền đọc mapping và source tương ứng, không cần keystore hay token Play.

## 10. Ví dụ CI trên Linux: sao lưu mapping và kiểm checksum

Mã shell sau là **mẫu hướng dẫn**, không được chạy trong bước soạn bài. Nó giả định một build `prodRelease` đã tạo output tại đúng đường dẫn ví dụ và chạy trên Linux có `sha256sum`.

```bash
#!/usr/bin/env bash
set -euo pipefail

app_id="com.example.notebook"
version_code="247"
variant="prodRelease"
build_id="build-8421"

mapping="app/build/outputs/mapping/$variant/mapping.txt"
bundle="app/build/outputs/bundle/$variant/app-prod-release.aab"

# Phải kiểm tra đúng outputs vừa sinh từ một lần build.
test -s "$mapping" || {
    echo "ERROR: mapping missing or empty" >&2
    exit 1
}
test -s "$bundle" || {
    echo "ERROR: app bundle missing or empty" >&2
    exit 1
}

# Đây phải là PRIVATE artifact workspace, không phải Git repo public.
archive="private-release-artifacts/$app_id/versionCode-$version_code/$variant/$build_id"
test ! -e "$archive" || {
    echo "ERROR: archive already exists" >&2
    exit 1
}

mkdir -p "$archive"
cp -- "$mapping" "$archive/mapping.txt"
cp -- "$bundle" "$archive/app-prod-release.aab"

(
    cd "$archive"
    sha256sum mapping.txt app-prod-release.aab > SHA256SUMS
    sha256sum -c SHA256SUMS
)

printf '%s\n' \
    "applicationId=$app_id" \
    "versionCode=$version_code" \
    "variant=$variant" \
    "buildId=$build_id" \
    "gitCommit=<actual-ci-source-commit>" \
    "uploadedToPlay=NOT_VERIFIED" \
    > "$archive/release-info.txt"

echo "Archive ready: $archive"
```

### 10.1. Điều cần sửa khi áp dụng thật

- `build_id`, `version_code`, source commit phải lấy từ **CI/Gradle release metadata thực**, không hardcode ví dụ.
- Đường `bundle` phụ thuộc module, flavors, task và output naming; xác minh sau build.
- Mẫu chưa upload lên remote artifact store; chỉ copy trong workspace. Trong CI thật, cần **upload archive lên kho riêng an toàn, đọc lại/xác minh checksum**, kiểm quyền và retention.
- Gắn trạng thái upload Play/Crashlytics sau khi thực sự nhận xác nhận; không tự đổi `NOT_VERIFIED` chỉ vì Gradle exit 0.
- Không xóa bản archive đã lưu chỉ vì lần build/release sau chạy.
- Nếu nhiều CI jobs chạy song song, dùng key khóa/conditional create ở remote storage để tránh overwrite race.
- Nếu bundle được ký/upload ở một bước khác, bảo đảm nó là **cùng artifact** (theo checksum), không rebuild lại.

### 10.2. Vì sao không chỉ `cp mapping.txt mapping-release.txt`?

Một tệp tên `mapping-release.txt` không chứa thông tin version/variant/artifact đủ tin cậy. Sau 10 releases, sẽ có nhiều tên như `mapping-final-final2.txt` và không biết mapping thuộc bản nào. Cần **định danh máy đọc được và bất biến**.

## 11. Ví dụ Windows PowerShell để kiểm tra checksum

Với nhóm build Android trên Windows, PowerShell có thể tính SHA-256 mà không cần shell Linux.

```powershell
$mapping = "app/build/outputs/mapping/prodRelease/mapping.txt"
$bundle  = "app/build/outputs/bundle/prodRelease/app-prod-release.aab"

if (-not (Test-Path -LiteralPath $mapping)) {
    throw "Mapping missing: $mapping"
}
if (-not (Test-Path -LiteralPath $bundle)) {
    throw "Bundle missing: $bundle"
}

$mappingFile = Get-Item -LiteralPath $mapping
if ($mappingFile.Length -eq 0) {
    throw "Mapping is empty"
}

Get-FileHash -Algorithm SHA256 -LiteralPath $mapping
Get-FileHash -Algorithm SHA256 -LiteralPath $bundle
```

Kết quả hiển thị hash là **output bạn phải ghi vào metadata**. Mẫu không tự sao lưu lên kho; bước archive phải gắn với buildId/variant, hạn chế quyền và so hash sau khi copy. Đừng sử dụng một giá trị hash bịa trong tài liệu để chứng minh integrity.

## 12. Phân biệt hash và signing certificate fingerprint

- **Artifact SHA-256:** tính trên bytes của AAB/APK đã phát hành; phát hiện thay đổi file.
- **Mapping SHA-256:** tính trên bytes của mapping đã lưu; phát hiện file sai/hỏng/thay đổi.
- **Signing certificate SHA-256 fingerprint:** nhận diện chứng chỉ ký ứng dụng, không chứng minh mapping ghép đúng.
- **Git commit hash:** chỉ vị trí source revision, không thay fingerprint của binary.
- **Keystore:** tài sản khóa bí mật; **không lưu chung kho tùy tiện với mapping** và không in mật khẩu/key vào CI logs.

Một release manifest có thể chứa certificate fingerprint (public metadata) khi chính sách yêu cầu, nhưng việc **cùng signing certificate không đồng nghĩa cùng R8 mapping**. Tương tự, một bản AAB đã được Play App Signing ký/phân phối cũng vẫn cần mapping chính xác để đọc Java/Kotlin obfuscated traces.

## 13. Kiểm tra bản phát hành không bị tráo mapping

Tình huống:

1. Build `prodRelease` trên commit A → mapping `M-A`, AAB `B-A`.
2. CI kiểm thử `B-A`; người phụ trách quyết định release.
3. Một job khác build lại `prodRelease` trên commit B → mapping tại đường cũ thành `M-B`.
4. Người upload Play lấy nhầm `B-A` từ kho nhưng lưu `M-B` vào archive.
5. Incident từ `B-A` xảy ra; `retrace M-B` trả ra class/phương thức **có vẻ hợp lý nhưng sai**.

**Cách phòng tránh:** Tạo một bộ bất biến `{binary, mapping, metadata, hash}` tại **cùng bước build**, promote nguyên bộ, kiểm checksum trước upload. Không có quy tắc “mapping mới nhất dùng cho crash mới nhất”.

### 13.1. Định danh một release bằng tuple

Có thể dùng:

```text
(applicationId, versionCode, variant, buildId, artifactSHA256)

com.example.notebook
247
prodRelease
build-8421
<actual-artifact-sha256>
```

Tuple này giúp tra đúng archive. Để dùng cho một crash production, lấy thông tin app version (và build identifier nếu telemetry/packaging có) rồi tra release registry. **Không** dùng `versionName` riêng lẻ, vì nó có thể trùng hoặc không phản ánh khác biệt flavor.

### 13.2. Không sửa mapping bằng tay

Nếu dòng retrace không hiểu được, **không sửa tên class trong mapping.txt thủ công**. Việc đó phá bằng chứng build. Nếu cần notes/annotations về một frame, lưu trong file báo cáo riêng và giữ mapping bytes + checksum nguyên vẹn.

## 14. Trước khi đọc stack trace: chọn mapping nào?

Trong incident thực, thu thập tối thiểu:

1. Package/application ID của app gặp crash.
2. `versionCode`/`versionName` từ crash reporter/Play.
3. Track hoặc distribution channel nếu có khác biệt.
4. Flavor/build type hoặc build ID nếu app có nhiều biến thể.
5. Thời gian, Android API, ABI và device family nếu liên quan.
6. Stack trace **nguyên bản, chưa retrace**.
7. Mapping archive theo metadata và SHA.
8. Source revision tương ứng.
9. Biết crash là managed Java/Kotlin, native hay ANR.

### 14.1. Case có nhiều flavors cùng versionCode

Nếu `com.example.notebook` và `com.example.notebook.beta` là hai application IDs riêng, crash reporter có thể phân biệt. Nhưng các flavor có chung applicationId hoặc sử dụng kênh phân phối khác có thể khó tra hơn; phải ghi thêm variant/build ID/hashes từ release registry. Chọn mapping bằng **identity của artifact đã cài**, không chỉ dựa vào ngày xảy ra lỗi.

### 14.2. Dùng crash raw và retraced song song

Không ghi đè original stack trace. Lưu:

```text
crash-issue-102/
  raw-trace.txt
  retraced-trace.txt
  mapping-archive-reference.txt
  investigation.md
```

Đây chỉ là **cấu trúc báo cáo minh họa**, không phải file cần tạo trong bài. `mapping-archive-reference` nên chứa chỉ dẫn tới artifact có quyền truy cập và checksum, không sao chép bí mật vào báo cáo public.


## 15. Chạy `retrace` để giải mã stack trace thủ công

**R8 Retrace** là công cụ Android SDK Command-line Tools giúp khôi phục tên gốc và frame information từ trace obfuscated bằng mapping tương ứng. Nó hữu ích khi nhận log qua ticket khách hàng, ADB, hệ thống crash riêng hoặc khi dashboard chưa deobfuscate.

### 15.1. Chuẩn bị đầu vào

- `mapping.txt` từ archive **của đúng release**, đã kiểm hash.
- `raw-trace.txt` chứa text trace gốc, không bị chép thiếu `Caused by`.
- Android SDK Command-line Tools có `retrace`.
- Source tree ở commit đã được build.
- App ID, versionCode, variant và buildId tra từ release registry.

Tạo raw stack file **trong môi trường lab được kiểm soát**, không dán raw token/nội dung ghi chú hoặc thông tin nhạy cảm vào dịch vụ bên thứ ba chỉ để giải mã.

### 15.2. Linux/macOS: lệnh cơ bản

Theo tài liệu Android:

```bash
retrace path/to/mapping.txt path/to/raw-trace.txt
```

Hoặc dùng đường dẫn SDK:

```bash
"$ANDROID_HOME/cmdline-tools/latest/bin/retrace" \
  "release-archive/versionCode-247/prodRelease/build-8421/mapping.txt" \
  "raw-trace.txt" \
  > "retraced-trace.txt"
```

**Đường dẫn là ví dụ**; chỉ chạy sau khi xác minh đúng tệp và SDK location. Đầu ra được ghi thành tệp mới, không ghi đè raw trace.

### 15.3. Windows PowerShell: lệnh cơ bản

```powershell
$tool = Join-Path $env:ANDROID_HOME "cmdline-tools\latest\bin\retrace.bat"
$mapping = "C:\private-release-archive\247\mapping.txt"
$rawTrace = "C:\incident\raw-trace.txt"
& $tool $mapping $rawTrace --verbose
```

Tên executable và đường SDK tùy cài đặt. Nếu `ANDROID_HOME` chưa khai báo, lấy Android SDK location từ Android Studio hoặc cấu hình CI. Không copy mapping chứa code internals vào một đường dẫn public.

### 15.4. Tùy chọn hữu ích

- `--verbose`: in thêm signature/parameters/return type nếu mapping có.
- `--quiet`: bớt diagnostics ít liên quan.
- `--info`: thêm thông tin chẩn đoán.
- `--regex`: dùng với trace format khác chuẩn, sau khi hiểu cú pháp.

`retrace` cũng có thể đọc trace từ **stdin** nếu không cung cấp file, nhưng lưu raw trace trước giúp truy vết và tái thực hiện.

### 15.5. Kết quả cần được kiểm tra

Ví dụ **minh họa đầu ra kỳ vọng**, không phải lệnh đã chạy:

```text
FATAL EXCEPTION: main
java.lang.NullPointerException
    at com.example.notebook.ui.NoteDetailViewModel.open(
        NoteDetailViewModel.kt:83
    )
    at com.example.notebook.ui.NoteRouteKt.NoteDetailRoute(
        NoteRoute.kt:56
    )
```

Mapping đơn giản hóa ở mục 4 là fixture học tập, **không được giả là mapping R8 thật có thể tái tạo kết quả này**. Khi thực hành phải lấy mapping từ một build minified thật. Sau retrace, điều tra vì sao `note!!` bị null; không coi retrace là bản sửa nghiệp vụ.

## 16. Đọc kết quả retrace mà không kết luận nhầm

Một stack trace có thể giúp nhận diện:

1. Exception type: `NullPointerException`, `IllegalStateException` hoặc `SQLiteException`.
2. Frame app gần nơi throw.
3. Hàm Compose/Navigation/ViewModel gọi tới lỗi.
4. `Caused by` nếu exception được wrap.
5. `Suppressed` nếu có lỗi phụ.
6. Các frame framework Compose/coroutine/Room/WorkManager.
7. Inline mappings hoặc nhiều phương án khi optimizer đã thay đổi call stack.
8. Dòng source **trong commit build tương ứng**.

### 16.1. Wrapper không phải lúc nào là root cause

```text
java.lang.RuntimeException: Unable to start activity
    at android.app.ActivityThread.performLaunchActivity(...)
Caused by: java.lang.IllegalStateException:
    A migration from 3 to 4 was required but not found.
    at com.example.notebook.data.NotebookDbFactory.open(
        NotebookDbFactory.kt:71
    )
```

Nếu mapping giúp giải mã `NotebookDbFactory`, nguyên nhân vẫn có thể là Room thiếu migration. Cần thử nâng DB cũ có note/draft/outbox; không dùng destructive migration tùy tiện.

### 16.2. Đừng tin một kết quả chỉ vì thấy tên Kotlin

Mapping sai có thể cho tên hàm **trông hợp lý**. Kiểm bằng:

- Metadata/CI release manifest của cùng artifact.
- Hash archive và bản ghi từ lúc build.
- Source commit phù hợp version/variant.
- Exception/call path hợp lý.
- Controlled smoke trace từ đúng loại build khi có.
- Nhiều traces cùng version giải mã nhất quán.

**Trông hợp lý không thay cho bằng chứng mapping đúng.**

### 16.3. R8 có thể inline/merge

R8/compiler có thể inline, outline hoặc merge class. Retrace có thể trả nhiều frames, thiếu file/line hoặc có ambiguity; không hứa một-to-một từ source sang obfuscated stack. Nếu thiếu metadata, chỉ dùng kết quả như một giả thuyết và xác minh bằng source/reproduction.

## 17. Google Play App Bundle có thể đính kèm mapping tự động

Theo Google Play Help, khi phát hành **AAB** với **Android Gradle Plugin 4.1 trở lên**, Play thường tự lấy deobfuscation mapping được AGP đóng gói cùng bundle, nên không cần upload thủ công mapping Java/Kotlin cho đường phân phối đó. Dù vậy, **vẫn phải giữ mapping độc lập** ở kho private để truy nguyên crash lịch sử, xử lý report ngoài Play và đối chiếu chính binary.

### 17.1. Vì sao Play auto mapping không thay archive?

- Incident đến qua Firebase, QA, APK kênh khác, hoặc ticket khách hàng.
- Nhóm cần truy lại mapping khi quyền Play Console thay đổi.
- Phiên bản cũ vẫn có thể được cài đặt lâu sau khi CI đã xóa artifacts.
- Cần hash + commit để xác minh source line và matching.
- Có thể gặp custom/legacy build không đóng gói mapping theo luồng chuẩn.
- Upload tự động không có nghĩa đã **kiểm chứng** dashboard báo deobfuscated đúng.

### 17.2. Kiểm mapping trong Play Console

1. Chọn đúng app trong Play Console.
2. Vào **Test and release → App bundle explorer** (menu có thể đổi theo giao diện).
3. Chọn đúng bản artifact/version, không nhầm artifact mới nhất.
4. Mở tab **Downloads**.
5. Trong **Assets**, kiểm tệp deobfuscation liên quan và trạng thái.
6. Ghi release ID/version/variant vào checklist sau khi thực sự xem.
7. Khi có crash thực, kiểm trên **Android vitals → Crashes/ANRs** theo phiên bản.

Không dùng screenshot của `2.4.8` để xác nhận mapping `2.4.7`.

### 17.3. Nếu phát hành bằng APK

Đối với APK, Play Help yêu cầu **upload mapping của từng version** nếu muốn Play Console giải mã crashes/ANRs của bản đã obfuscate. Chọn đúng artifact trong App bundle explorer, tab Downloads/Assets, tải `mapping.txt` của release đó và xác minh tình trạng.

### 17.4. Nếu upload mapping nhầm

Google Play hướng dẫn có thể xóa deobfuscation file sai ở Assets của artifact và upload tệp đúng. Lưu ý: việc cập nhật mapping trên Play chủ yếu áp dụng cho **crashes/ANRs xảy ra sau khi upload bản đúng**; không được hứa mọi báo cáo lịch sử tự được giải mã trở lại. Với incidents cũ, có thể retrace riêng từ raw logs bằng mapping archive.

## 18. Firebase Crashlytics là một kênh upload riêng

Nếu app cấu hình Firebase Crashlytics và Crashlytics Gradle plugin phù hợp, plugin có thể **tự phát hiện khi R8 obfuscate và upload mapping** cho backend Crashlytics để trả stack trace dễ đọc.

**Đây không phải bằng chứng Play Console đã có mapping**, và Play Console có mapping cũng không bảo đảm Firebase tự có nó.

### 18.1. Điều kiện cần kiểm

- Crashlytics SDK và Gradle plugin được apply cho app module.
- Firebase app/project đúng với `applicationId`/variant.
- Build release có obfuscation.
- Mapping upload enabled cho variant đó.
- CI có quyền và kết nối để upload.
- Artifact/mapping được lưu riêng dù Crashlytics auto-upload thành công.
- Báo cáo thử nghiệm từ đúng build được giải mã khi SDK thu thập hợp lệ.

### 18.2. Ví dụ cấu hình Gradle cho release

```kotlin
import com.google.firebase.crashlytics.buildtools.gradle.CrashlyticsExtension

android {
    buildTypes {
        getByName("release") {
            configure<CrashlyticsExtension> {
                mappingFileUploadEnabled = true
            }
        }
    }
}
```

Đây là **đoạn Kotlin DSL chèn vào cấu hình app** (đã apply plugin), không phải `build.gradle.kts` đầy đủ. Cú pháp phụ thuộc phiên bản plugin; đối chiếu docs của Firebase đang dùng. Đặt `mappingFileUploadEnabled=false` sẽ tắt upload của variant đó và có thể khiến crash reports vẫn bị obfuscated.

### 18.3. Không chỉ nhìn log “build successful”

CI build PASS không nhất thiết có nghĩa task upload mapping tới Firebase PASS nếu không có/tắt upload task. Ghi receipt/log trạng thái cho đúng variant và kiểm kết quả trên Crashlytics QA dashboard khi được phép. Nếu plugin upload fail, xử lý trước release hoặc nêu blocker/rủi ro.

### 18.4. Upload thủ công qua Firebase CLI

Firebase CLI có các lệnh `crashlytics:mappingfile:generateid` và `crashlytics:mappingfile:upload` dùng mapping ID từ Android resource file và đúng Firebase app ID, theo quy trình riêng.

Ví dụ **cú pháp tham khảo**, không chạy khi soạn bài:

```bash
firebase crashlytics:mappingfile:upload \
  --app "FIREBASE_APP_ID_OF_ANDROID_APP" \
  --resource-file "path/to/android/resource.xml" \
  "path/to/mapping.txt"
```

Phải chuẩn bị resource chứa **mapping ID phù hợp với binary đã build**, không upload mapping tự do vào một project rồi hy vọng nó ghép tự động theo filename. Đây **không phải** `crashlytics:sourcemap:upload` dành cho JavaScript web source maps.

## 19. Android Studio Logcat có thể tự giải mã trong cấu hình mới

Tài liệu Android mới mô tả: từ **Android Studio Otter 3 Feature Drop với AGP 9.0**, Logcat có khả năng **tự deobfuscate stack traces** theo điều kiện hỗ trợ. Với Studio/AGP cũ, mapping không có tại máy, hoặc bản crash đến từ binary khác, dùng `retrace` độc lập.

### 19.1. Không dựa hoàn toàn vào mapping trong build folder

Nếu Android Studio hiện tại đang mở branch `2.4.8` nhưng thiết bị test chạy `2.4.7`, cần chắc chắn mapping được chọn đúng. Tệp local ở `build/outputs/mapping/release/mapping.txt` có thể đã bị thay bằng bản khác. Lấy mapping từ **archive theo release**, đừng chỉ dùng “mới nhất”.

## 20. Các frame Kotlin/Compose/Room/WorkManager sau retrace

Trong app sổ tay, trace có thể chứa:

- `NoteDetailScreenKt` / `ComposableLambda` / `ComposerImpl`.
- Coroutine `invokeSuspend` / `BaseContinuationImpl`.
- Room generated `NoteDao_Impl`.
- WorkManager `CoroutineWorker` / `ListenableWorker`.
- Android `ActivityThread`/framework wrappers.

Sau retrace, tiếp tục tìm invariant nghiệp vụ bị phá. Stack framework không tự chứng minh lỗi của framework.

### 20.1. Notification cũ trỏ note bị xóa

```text
Raw:
java.lang.NullPointerException
    at a.b.c(Unknown Source:42)

Retraced illustration:
java.lang.NullPointerException
    at com.example.notebook.ui.NoteDetailViewModel.open(
        NoteDetailViewModel.kt:83
    )
```

Nếu `note!!` ở dòng 83 bị null vì repository query note đã xóa, cần UI state `NotFound` và kiểm owner. Không sửa bằng cách bắt mọi NPE hoặc mở note bất kỳ khi không tìm thấy ID.

### 20.2. Room migration

Một trace chỉ xảy ra khi nâng app có DB v3 nhưng bản mới v4 thiếu migration. Mapping giúp mở tên factory, **không thay Room migration test** với note/draft/outbox seed theo schema cũ.

### 20.3. WorkManager constructor

`NoSuchMethodException` hoặc `Could not instantiate Worker` sau R8 có thể do WorkerFactory/DI/keep rules, nhưng phải test với đúng build minified. Không dùng keep rule toàn ứng dụng chỉ để tránh một lỗi reflection hẹp.

### 20.4. Native crash

```text
Fatal signal 11 (SIGSEGV)
backtrace:
    #00 pc ... libnotebook.so
```

`mapping.txt` **không giải mã địa chỉ native**. Cần native debug symbols của `.so` theo đúng ABI/build, tombstone và NDK tools. Ứng dụng vừa Kotlin vừa JNI có thể phải giữ **cả hai loại symbols**.


## 21. Khi retrace thiếu tên class hoặc line number

Có thể gặp stack dạng:

```text
java.lang.IllegalStateException
    at a.b.a(Unknown Source)
    at c.d.b(Unknown Source)
```

Những khả năng cần phân biệt:

1. Mapping thực sự của đúng release nhưng line metadata không có hoặc bị giới hạn.
2. Trace thô thiếu line numbers do cách crash reporter thu thập/định dạng.
3. Mapping sai version, variant hoặc build.
4. Stack trace bị cắt, thiếu `Caused by` hoặc frames.
5. Method bị inline/merge, khiến một số frames không khôi phục duy nhất.
6. Frame phát sinh từ native library hoặc process khác không thuộc mapping app.

### 21.1. Source và line attributes

Theo hướng dẫn Crashlytics cho ProGuard-compatible tools, có thể cần giữ `SourceFile` và `LineNumberTable`:

```proguard
-keepattributes SourceFile,LineNumberTable
```

Đây là **rule minh họa**. Tài liệu và cấu hình R8/AGP hiện hành quyết định metadata nào được giữ; không thể lấy rule này để hứa rằng mọi dòng Kotlin luôn khôi phục chính xác. Kiểm merged configuration, trace thô và mapping trước khi thay rules.

### 21.2. Xử lý nhiều kết quả retrace

R8 có thể inline hoặc class-merge. Nếu Retrace trả nhiều candidates hoặc thiếu line, ghi **AMBIGUOUS**; dùng call path, exception type, source checkout, test reproduction và R8 metadata để điều tra. Không sửa mapping bằng tay hoặc tự chọn một kết quả “nghe giống lỗi”.

### 21.3. Khi không có mapping đúng

Đừng lấy mapping “cùng versionName” từ một repo khác để tạo tên class đẹp. Ghi **UNVERIFIED_MAPPING**, tìm archive/bundle/download assets theo release identity, và dùng raw exception/logs/release binary để điều tra những điều vẫn xác minh được.

## 22. Smoke test việc lưu mapping trước khi phân phối

Một pipeline tốt có bước kiểm **R8 mapping round-trip** trên build QA minified gần production, bằng một exception được cố ý kích hoạt trong **test-only code path**.

### 22.1. Test-only exception

```kotlin
/**
 * Chỉ dùng trong build QA hoặc instrumented test.
 * Không đưa action gây crash chủ động vào production.
 */
fun triggerTestOnlyCrash() {
    error("TEST_ONLY_MAPPING_VERIFICATION")
}
```

Đây là ví dụ hàm đơn, chưa có Gradle/UI test wiring. Có thể dùng trong một internal release-like build, thu raw trace của chính build đó rồi retrace bằng mapping archive cùng run. **Mapping QA không thay mapping production**.

### 22.2. Quy trình xác minh

1. Build một variant QA được minify/obfuscate tương tự production.
2. Đảm bảo test hook được giữ trong QA build và **không đi vào production**.
3. Trên emulator/thiết bị test, kích hoạt crash có kiểm soát.
4. Thu raw `FATAL EXCEPTION` đầy đủ và metadata package/version.
5. Retrace với `mapping.txt` của **chính QA build**.
6. Kiểm tên hàm test và source/line mong đợi xuất hiện.
7. Tính và so mapping SHA-256 sau khi download từ kho.
8. Lưu kết quả test/trace trong report test có quyền truy cập.
9. Với production, xác minh bộ binary+mapping+hash+commit độc lập.
10. Nếu dashboard có dữ liệu QA, kiểm mapping upload Play/Crashlytics tại đúng kênh.

### 22.3. Mức kết luận hợp lệ

Test retrace PASS cho một build nghĩa **quy trình giải mã** và artifact association của build đó hợp lệ. Nó **không chứng minh** bản release không có crash hoặc mọi Kotlin source line đã retrace một-một; cần regression tests và theo dõi thực tế riêng.

## 23. Khi lỗi chỉ xuất hiện sau khi bật R8

Một số bug thật xuất hiện trong release optimized build do reflection, keep rules hoặc generated code. Mapping giúp nhìn class gốc nhưng vẫn phải điều tra tại sao R8 thay đổi runtime behavior.

| Dấu hiệu | Giả thuyết đầu tiên | Cách xác minh |
| --- | --- | --- |
| Debug chạy, `prodRelease` báo `ClassNotFoundException`. | Reflection cần class bị rename/remove. | Test minified build + keep rules hẹp. |
| `NoSuchMethodException` ở Worker. | DI/WorkerFactory/constructor rules không đúng. | WorkManager integration on minified variant. |
| Serialization từ JSON ra trường null chỉ trên release. | Model field names bị R8 đổi, converter dựa reflection. | Converter round-trip test trên minified APK. |
| Room migration lỗi sau nâng schema. | Đường DB upgrade thiếu. | MigrationTestHelper với old fixture. |
| Deep link cũ dẫn đến `note!!` crash. | Missing-note state, không nhất thiết R8. | Room/Navigation tests. |
| Crash chỉ trên flavor A. | Variant-specific rule/dependency khác. | So merged rules, binaries và tests theo variant. |

### 23.1. Không “sửa” bằng keep-all

Rule kiểu `-keep class com.example.notebook.** { *; }` có thể làm báo lỗi dễ đọc, nhưng hạn chế optimization lớn và không giải quyết logic sai. Tập trung keep rules cần cho reflection/serialization/JNI theo docs, test release thật và lưu mapping mới sau hotfix.

### 23.2. Hotfix cũng là một build mới

Một bản `versionCode=248` có code sửa lỗi, R8 output và mapping riêng. Không ghi đè `mapping.txt` của version 247; crash cũ có thể tiếp tục được báo trong nhiều ngày/tháng sau rollout. Archive của cả 247 và 248 cần cùng tồn tại trong vòng đời hỗ trợ.

## 24. Chính sách bảo mật với mapping và crash logs

### 24.1. Mapping không phải private key nhưng vẫn cần kiểm soát

Mapping không dùng để ký app, nhưng có thể tiết lộ class/method names và kiến trúc nội bộ. Không commit vào public repository, không đăng toàn bộ mapping lên diễn đàn hoặc một web “deobfuscator” lạ. Lưu qua artifact repository/bucket private có TLS/encryption/authorization theo quy định tổ chức.

### 24.2. Crash report có thể chứa dữ liệu nhạy cảm

Khi ứng dụng log `noteId`, email, access token, `content://` URI hoặc body ghi chú trong exception message, dữ liệu đó có thể vào dashboard/crash export. Cần redact data không cần thiết; không copy raw report vào trợ giúp công khai.

Anti-pattern:

```kotlin
throw IllegalStateException(
    "Cannot save note body: " + note.body
)
```

Thay bằng loại lỗi không lộ dữ liệu:

```kotlin
throw IllegalStateException(
    "Local note save failed",
    cause
)
```

`cause` trong ví dụ thứ hai là Throwable đã biết của code gọi; source cần khai báo biến `cause` đúng trong catch. **Chỉ ghi nguyên nhân kỹ thuật cần thiết**, không bọc error mà vô tình giữ token/body trong cause message của thư viện khác.

### 24.3. Không lưu password/signing keys chung với mapping archive

Mapping nên thuộc archive phát hành nhưng keystore/Play upload key/credentials phải ở **hệ thống quản lý khóa và bí mật** độc lập, quyền tối thiểu. Ngay cả khi archive có artifact AAB đã ký, không nhất thiết có private signing key. Không in `storePassword`, `keyPassword`, service-account JSON trong `release-info.txt`.

### 24.4. Quyền của các vai trò

| Vai trò | Quyền cần | Tránh quyền |
| --- | --- | --- |
| Release CI | Tạo archive mới và ghi upload status. | Ghi đè archive release cũ. |
| Incident responder | Đọc mapping/source đúng version, chạy retrace. | Tải keystore/private secrets. |
| QA | Đọc mapping QA build, chạy synthetic crash. | Sửa mapping production. |
| Release operator | Upload đúng AAB/kiểm Play assets. | Xóa mọi mapping lịch sử. |
| Security reviewer | Audit access/retention/PII. | Tự động tiếp cận dữ liệu note người dùng khi không cần. |

## 25. Cần lưu mapping trong bao lâu?

Không có một số ngày chung thích hợp với mọi ứng dụng. Quy tắc thực tế:

- Giữ mapping khi binary còn đang được người dùng cài/sử dụng.
- Giữ thêm thời gian phục vụ crash reporting/incident investigations theo chính sách.
- Các release hotfix/rollbacks và long-tail Android devices cần mapping lịch sử.
- Phải phù hợp retention của tổ chức, chi phí storage, privacy/security policy.
- Nếu bị chuyển Git/CI provider, migrate mapping, metadata, hashes và test restore.
- Không dựa vào mặc định retention vài ngày của CI nếu app phát hành có thể được dùng nhiều năm.
- Trước khi xóa, kiểm release có còn đang active/distributed hay có incident mở không.

### 25.1. Lưu cả backup và khả năng truy xuất

- Dùng private object storage hoặc artifact repository versioned khi thích hợp.
- Mã hóa khi lưu/truyền và phân quyền theo team.
- Có quy trình cấp quyền đọc khi on-call incident.
- Thử download một mapping cũ và so `SHA256SUMS` định kỳ.
- Giữ bản ghi audit tạo/lấy/xóa artifact.
- Không đánh đổi khả năng giải mã bằng việc chỉ lưu một bản dưới tên `latest.txt`.

## 26. Release gate: điều kiện dừng đóng gói/publish

Một checklist **mang tính quy định nội bộ đề xuất**, cần team áp dụng rõ trong CI:

| Điều kiện | Hành động khi sai |
| --- | --- |
| Variant publish có `isMinifyEnabled=true` nhưng `mapping.txt` thiếu/rỗng. | **BLOCK** phát hành, kiểm task/variant/R8. |
| Mapping chưa được archive an toàn. | **BLOCK**, không xóa/ghi đè build outputs. |
| Hash sau lưu khác nguồn. | **BLOCK**, điều tra transfer/archive. |
| Không biết AAB nào sẽ publish. | **BLOCK**, yêu cầu exact binary SHA. |
| Bản release đã được rebuild sau lúc save mapping. | **BLOCK** hoặc build/save lại thành bộ mới. |
| VersionCode/applicationId sai. | **BLOCK** theo policy release. |
| Play APK mapping upload chưa xác minh. | **BLOCK/explicit risk sign-off** theo policy. |
| Crashlytics mapping upload đang disabled/failed. | **BLOCK/explicit risk sign-off** nếu phụ thuộc Crashlytics. |
| Production signing key không hợp lệ. | **BLOCK** riêng; mapping không giải quyết signing. |
| Native symbols thiếu cho app có JNI. | **BLOCK/explicit risk sign-off** theo policy native incident. |
| Release có mapping nhưng chưa test retrace lần nào. | Ghi NEEDS_VERIFICATION; bổ sung QA/release-like smoke. |
| Crash raw chứa token/body note. | Chặn chia sẻ không an toàn; sửa logging/privacy. |

**Không có nghĩa** Android Gradle Plugin tự block nếu mapping thiếu: đây là release gate mà đội chủ động thiết kế để giảm sự cố hỗ trợ.

### 26.1. Thứ tự publish hợp lý

Build → kiểm đúng minified variant → lưu AAB+mapping+SHA+metadata → xác minh archive → upload/promote **chính AAB đã hash** → xác minh Play/Crashlytics mapping status → giữ artifacts. Nếu CI mất quyền upload mapping nhưng vẫn muốn publish khẩn cấp, phải có **approval và rủi ro được ghi nhận** thay vì đổi báo cáo thành “PASS”.

## 27. Quy trình xử lý incident production bị obfuscate

```mermaid
flowchart TD
    A["Nhận crash/ANR từ Play, Crashlytics hoặc QA"] --> B["Xác định applicationId + versionCode + variant/build"]
    B --> C{"Loại lỗi là managed R8?"}
    C -- Native --> N["Dùng native symbols/tombstone, không chỉ mapping.txt"]
    C -- Chưa rõ --> U["Thu raw trace/logs, phân loại"]
    C -- Có --> D["Tra release registry và mapping archive"]
    D --> E{"Artifact hash/mapping identity đã xác minh?"}
    E -- Không --> F["UNVERIFIED_MAPPING; tìm AAB/Play archive, không suy tên"]
    E -- Có --> G["Chạy retrace hoặc kiểm dashboard deobfuscation"]
    G --> H["Mở source đúng commit và exception chain"]
    H --> I["Tái hiện nguyên nhân + viết regression test"]
    I --> J["Build hotfix mới + archive mapping mới"]
    J --> K["Publish/monitor theo release process"]
```

### 27.1. Case old-notification crash

1. Crash của `com.example.notebook`/`247`.
2. Tra registry xác định AAB `build-8421`.
3. Download mapping của build này, kiểm SHA.
4. Retrace raw `a.b.c(Unknown Source:42)`.
5. Mở đúng commit `8f12c9e`.
6. Kiểm `NoteDetailViewModel.open` có `note!!`.
7. Tái hiện note bị xóa rồi notification cũ được chạm.
8. Sửa UI/Room owner-scope xử lý NotFound.
9. Chạy unit/Room/Navigation E2E tests.
10. Build hotfix `248`, lưu mapping mới, không xóa mapping `247`.
11. Theo dõi crash trend theo version và thiết bị thực.

### 27.2. Ghi trạng thái sự cố theo bằng chứng

Nếu đã có retraced frame nhưng chưa tái hiện được, ghi `RETRACED / ROOT_CAUSE_UNCONFIRMED`. Nếu mapping từ một artifact nghi vấn, ghi `UNVERIFIED_MAPPING`. Nếu chỉ có suspected fix chưa test, không ghi `VERIFIED`. Phân biệt từng mức giúp release team không bị dẫn dắt bởi một kết luận chưa đủ.

## 28. Một tình huống sai mapping dễ đánh lừa

**Hai builds minh họa:**

| Thuộc tính | Build A (đã publish) | Build B (không publish) |
| --- | --- | --- |
| versionCode | 247 | 247 |
| Commit | `8f12c9e` | `cf900af` |
| Build ID | `build-8421` | `build-8429` |
| Bundle SHA | `HASH-A` | `HASH-B` |
| Mapping SHA | `MAP-A` | `MAP-B` |
| Tên local output | `mapping.txt` | `mapping.txt` |
| App trên thiết bị lỗi | **A** | Không |

Nếu Crashlytics nhận mapping B do pipeline lấy file mới nhất, `retrace` có thể trỏ sai `NoteListViewModel.kt:95` thay vì `NoteDetailViewModel.kt:83`. **Giá trị HASH-A/HASH-B chỉ là nhãn giả**, không phải SHA-256 thực.

### 28.1. Cách bác bỏ mapping B

- Tra artifact thực tế đã upload Play: `B-A` theo release registry.
- Mapping B có buildId/commit khác.
- SHA của file B không bằng mapping archived của build A.
- Source tại `NoteListViewModel.kt:95` không giải thích exception/context.
- Không thể kết luận bug NoteList dựa trên retrace B.

**Giải pháp:** chọn mapping A, giữ raw trace và retrace lại, ghi record vì sao bản cũ sai. Đừng “fix” NoteList chỉ vì mapping B tạo tên có vẻ đúng.

## 29. Khôi phục khi mapping đã bị thất lạc

Thứ tự tìm trong những nơi **có bằng chứng là cùng release**:

1. Private artifact repository có giữ bản gốc.
2. CI run artifacts/backup của build đã phát hành.
3. Play App bundle explorer/asset được đóng gói hoặc tải về đối với AAB/AGP hỗ trợ và account có quyền.
4. Nhóm release operator hoặc bộ lưu trữ khác với checksum.
5. Source commit/Gradle outputs từ môi trường đã build nếu chưa bị xóa.

### 29.1. Nếu chỉ còn binary và source

Không hứa có thể tạo lại đúng `mapping.txt` từ APK/AAB hoặc source bằng một build mới. Có thể phân tích binary/bytecode, debug behavior và tái hiện bug theo cách khác, nhưng mapping chính xác **có thể không thể phục hồi** nếu không được lưu. Ghi rõ phạm vi suy luận và xây release gate để không lặp lại.

### 29.2. AAB có chứa mapping hay không?

Với AGP 4.1+ và quy trình AAB chuẩn, mapping có thể được bundle. Cần **kiểm bản thực đã xuất bản**, không khẳng định mọi AAB tùy biến đều có. Nếu retrieval từ Play hoặc bundle hợp lệ, đối chiếu metadata/build và checksum trước khi dùng để truy nguyên trace.

### 29.3. Khi biết mapping bị upload nhầm

Xác định artifact/version, giữ lại bản sai để audit (không dùng cho điều tra), lấy mapping đúng từ archive rồi thực hiện thay thế theo công cụ Play/Crashlytics. Ghi rõ những báo cáo lịch sử nào không được backend tự retrace lại và cần xử lý thủ công.

## 30. Version/variant changes và bất biến mapping

| Thay đổi | Mapping cũ có chắc dùng được? | Giải thích |
| --- | --- | --- |
| Chỉ thay `versionName` rồi rebuild. | **Không thể mặc định** | Build khác có thể khác input/artifact. |
| Tăng `versionCode`, cùng source. | **Không thể mặc định** | Cần mapping từ output release mới. |
| Đổi `prodRelease` sang `stagingRelease`. | **Không** | Variant/rules/dependency khác. |
| Đổi R8/AGP/Kotlin. | **Không** | Optimization/mapping có thể khác. |
| Bật/tắt minification. | **Không** | Trace format/obfuscation khác. |
| Thêm reflection keep rule. | **Không** | Names/line mappings có thể thay đổi. |
| Re-sign đúng **cùng bytes DEX**. | **Phải xác minh artifact lineage** | Signing metadata đổi không tự đổi code mapping, nhưng phải chắc cùng minified DEX/pipeline. |
| Play tạo device-specific APKs từ cùng AAB. | **Thường dùng bundle-level mapping phù hợp** | Kiểm đúng AAB nguồn và distribution path. |
| Hotfix cùng tên feature. | **Không** | Là bản R8 build riêng. |
| Copy mapping từ debug không minify. | **Không** | Không giải mã release classes. |
| Mapping bị CI overwrite. | **Không thể tin** | Phải phục hồi từ archive exact build. |

### 30.1. Vì sao không khẳng định mapping thay đổi chắc chắn trong mỗi rebuild?

R8 có thể tạo kết quả giống nhau nếu mọi input/cấu hình deterministic; tuy vậy **đó không phải bằng chứng** của pipeline hiện tại. Quy trình đúng là **không phụ thuộc vào may mắn hai mapping tình cờ giống nhau**, mà lưu mapping của release thực và kiểm hash/lineage.

## 31. Bảo đảm mapping không che nguyên nhân lỗi Android

Sau khi retrace:

- Nếu lỗi `NullPointerException`, phân tích đường dữ liệu null và state.
- Nếu lỗi Room migration, test nâng database nhiều phiên bản.
- Nếu Worker constructor lỗi, kiểm DI/WorkerFactory và release R8 rules.
- Nếu `SecurityException`, kiểm permission tại thời điểm gọi.
- Nếu lỗi chỉ xuất hiện khi offline, kiểm Room/outbox/sync policy.
- Nếu ANR, dùng thread dumps/Perfetto chứ không dựa riêng vào một Java stack.
- Nếu native `SIGSEGV`, dùng NDK symbols/tombstone.

Mapping là **công cụ nhận diện vị trí trong code**, không thay unit/Room/Compose tests, crash triage hay rollout verification.


## 32. Ma trận 42 tình huống kiểm tra release mapping

**Mỗi tình huống là một ca độc lập**, trừ khi mô tả chuỗi rõ ngay trong dòng. Đây là **tiêu chí cần kiểm** chứ không phải test đã chạy.

| Mã | Tình huống | Kỳ vọng/bằng chứng |
| --- | --- | --- |
| **MP-01** | `prodRelease` bật R8 minification. | `mapping.txt` tồn tại và không rỗng. |
| **MP-02** | `debug` không minify. | Không giả định debug mapping dùng cho release. |
| **MP-03** | `stagingRelease` và `prodRelease` cùng commit. | Lưu archive riêng cho mỗi variant. |
| **MP-04** | Hai builds cùng versionCode khác commit. | Ghép bằng buildId/artifact hash, không nhầm mapping. |
| **MP-05** | Rebuild làm overwrite output `mapping.txt`. | Mapping release cũ còn trong archive bất biến. |
| **MP-06** | Build xong nhưng mapping rỗng. | CI release gate FAIL. |
| **MP-07** | AAB không có trong đường output dự kiến. | CI FAIL, kiểm actual artifact path. |
| **MP-08** | Mapping archive chưa upload lên private storage. | Không đánh dấu ARCHIVED. |
| **MP-09** | Hash mapping sau download khác manifest. | Quarantine/archive integrity FAIL. |
| **MP-10** | Binary SHA khác AAB được Play upload. | Không dùng mapping cho binary không khớp lineage. |
| **MP-11** | Metadata thiếu applicationId. | Không đủ để chọn app, gate FAIL. |
| **MP-12** | Metadata thiếu versionCode. | Không đủ để match release, gate FAIL. |
| **MP-13** | Metadata thiếu build ID khi có rebuild. | Cần bổ sung traceable release identity. |
| **MP-14** | Người dùng báo crash của version cũ. | Lấy mapping phiên bản cũ, không latest. |
| **MP-15** | Stack có `a.b.c`. | Retrace bằng mapping đúng, giữ raw trace. |
| **MP-16** | `retrace` trả tên Kotlin hợp lý nhưng mapping sai. | Báo UNVERIFIED_MAPPING, không nhận root cause. |
| **MP-17** | `retrace --verbose` có nhiều candidates. | Ghi ambiguity, xác minh source/call path. |
| **MP-18** | Trace thiếu `Caused by`. | Thu stack đầy đủ, không suy nguyên nhân từ wrapper. |
| **MP-19** | Trace chỉ `Unknown Source`. | Kiểm line attributes/metadata/trace reporter. |
| **MP-20** | Source local đã đổi sau release. | Checkout đúng commit trước khi đọc line. |
| **MP-21** | APK upload Play nhưng chưa có mapping. | Upload file cho đúng version/artifact. |
| **MP-22** | AAB AGP4.1+ trên Play. | Kiểm mapping asset tự đính kèm, vẫn giữ archive. |
| **MP-23** | AAB custom/legacy không có mapping. | Kiểm đường upload/manual theo yêu cầu thực. |
| **MP-24** | Mapping sai được upload trên Play. | Thay tệp ở đúng artifact; lưu audit. |
| **MP-25** | Play vừa nhận mapping đúng. | Không tự hứa deobfuscate mọi crash lịch sử. |
| **MP-26** | Crashlytics build thành công nhưng upload task disabled. | Crashlytics mapping chưa verified. |
| **MP-27** | Crashlytics dùng Firebase staging project. | Không ghép với Firebase prod app. |
| **MP-28** | Crashlytics upload fail vì auth/network. | Xử lý/đánh risk trước release. |
| **MP-29** | Firebase CLI manual mapping upload. | Có resource mapping ID đúng với binary. |
| **MP-30** | Dùng web sourcemap CLI cho Android R8. | Phát hiện nhầm công cụ, chuyển đúng workflow. |
| **MP-31** | Android Studio tự retrace logcat. | Xác minh build/mapping, không tin mặc định latest. |
| **MP-32** | Native `SIGSEGV` trong `.so`. | Dùng native symbols/tombstone, mapping là chưa đủ. |
| **MP-33** | Android ANR thiếu stack trace. | Thu ANR/thread/Perfetto evidence, không bịa frame. |
| **MP-34** | R8 issue với WorkerFactory. | Test minified WorkManager startup/constructor. |
| **MP-35** | Room migration crash. | Test upgrade schema với note/outbox dữ liệu cũ. |
| **MP-36** | Notification cũ mở note đã xóa. | NotFound/owner guard, unit + UI test. |
| **MP-37** | Mapping được commit vào public repo. | Quyền/retention không phù hợp, sửa quy trình. |
| **MP-38** | Keystore nằm cùng mapping archive. | Tách bí mật ký vào secret manager. |
| **MP-39** | Crash trace chứa note body/token. | Redact, hạn chế quyền báo cáo. |
| **MP-40** | Lần sau phát hành xóa mapping cũ. | Fail retention/audit; sửa CI. |
| **MP-41** | QA synthetic retrace PASS, production chưa publish. | Chỉ ghi QA mapping PASS, prod NOT VERIFIED. |
| **MP-42** | Không chạy lệnh/test nhưng report PASS. | Đổi NOT RUN; không bịa kết quả. |

### 32.1. Ưu tiên theo rủi ro

- **Không thể retrace:** MP-01, 04–14, 21–24, 26–29, 40.
- **Retrace sai:** MP-15–20, 31.
- **Không đúng tầng lỗi:** MP-32–36.
- **Bảo mật:** MP-37–39.
- **Bằng chứng:** MP-41–42.

Không có testcase nào được coi là PASS chỉ vì tìm thấy file tên `mapping.txt`; phải có release identity, checksum và kiểm chứng đủ theo yêu cầu.

## 33. Kiểm thử release trước khi tải lên store

Để tránh đưa một bản build không thể đọc crash ra production, nhóm có thể tạo một bộ kiểm tra:

### 33.1. Test metadata/artifact

```text
[ ] Đúng package/applicationId.
[ ] versionCode unique và versionName đã được chốt.
[ ] Variant release được tối ưu.
[ ] AAB/APK đúng path và không rỗng.
[ ] mapping.txt đúng variant và không rỗng.
[ ] Mapping archive tạo tại cùng CI run.
[ ] Archive key chưa tồn tại để tránh ghi đè.
[ ] Mapping + bundle SHA-256 đã được tính.
[ ] Download/đọc lại archive, checksum khớp.
[ ] Git commit/AGP/R8/Kotlin/buildId có metadata.
[ ] App signing state đã được kiểm tra riêng.
[ ] Mapping không chứa credentials và không public.
[ ] Play/Crashlytics mapping upload có trạng thái thật.
```

### 33.2. Test đúng đường crash

```text
[ ] Có controlled release-like QA crash.
[ ] Raw stack trace được lưu nguyên vẹn.
[ ] Retrace bằng mapping của cùng QA build.
[ ] Tên method/source dự kiến được khôi phục.
[ ] Nếu có inline frames, output được đọc đúng.
[ ] Source checkout đúng commit và dòng hợp lý.
[ ] Không publish test-only crash trigger.
[ ] Native symbols có quy trình riêng nếu app dùng JNI.
```

### 33.3. Test release app sau R8

```text
[ ] Compose Navigation mở ghi chú đúng noteId.
[ ] Room query theo account/owner chính xác.
[ ] Room migration từ bản được hỗ trợ giữ dữ liệu.
[ ] WorkManager WorkerFactory được instantiate.
[ ] JSON/Retrofit serialization không mất field sau R8.
[ ] Offline draft/outbox vẫn bền qua process restart.
[ ] Crash/ANR reporting tuân privacy consent.
[ ] Release performance và startup không hồi quy nghiêm trọng.
```

**Đây là checklist đề xuất**, không phải log CI đã chạy. Khi áp dụng, gắn từng ô với task/test artifact thay vì tick bằng tay vô căn cứ.

## 34. Bài thực hành: lưu mapping và giải một crash đã rút gọn

### 34.1. Mục tiêu bài tập

Học viên giả lập vai release engineer/Android developer của Notebook, phải:

1. Tạo build QA có R8 phù hợp.
2. Kiểm mapping output của variant.
3. Sao lưu mapping + AAB + metadata và hashes.
4. Chạy một phép retrace từ build QA thật.
5. Phân tích một sự cố giả định của bản production `2.4.7/247`.
6. Kiểm ngữ cảnh Play và Crashlytics.
7. Viết bản release/incident report có test statuses đúng bằng chứng.

### 34.2. Đề cho phần production giả định

```text
Application ID: com.example.notebook
VersionName: 2.4.7
VersionCode: 247
Published variant: prodRelease
Published AAB: app-prod-release.aab
Git commit: 8f12c9e
CI build: build-8421
User route: note-a-404
Current account: user-a
Room note-a-404: already deleted
Observed release trace:
  java.lang.NullPointerException
      at a.b.c(Unknown Source:42)
      at d.e.f(Unknown Source:18)
```

Hai kho mapping giả định:

| Bộ tệp | VersionCode | Commit | BuildId | Đã phát hành? |
| --- | ---: | --- | --- | --- |
| Archive A | 247 | `8f12c9e` | `build-8421` | **Có**, theo đề. |
| Archive B | 247 | `cf900af` | `build-8429` | Không. |

Đề cố tình **không cung cấp hash thật**. Học viên phải thu AAB/mapping thật từ CI khi thực hành, tính hash và so release registry; không tự tạo giá trị hash “cho đủ”.

### 34.3. Nhiệm vụ T1 — Build & archive

1. Đọc cấu hình variant sẽ publish.
2. Tạo hoặc dùng một QA build minified có thể kiểm soát.
3. Chốt `applicationId`/`versionCode`/`versionName`/`variant`/`buildId`.
4. Xác minh file `mapping.txt` đúng output và không rỗng.
5. Sao chép AAB và mapping vào private immutable archive.
6. Tính/check SHA-256 của cả hai sau khi lưu.
7. Ghi commit, toolchain và thời điểm UTC.
8. Kiểm release không tái build sau khi khóa artifact.
9. Xác minh archive đọc lại được qua quyền của incident responder.
10. Không lưu signing private keys trong folder này.

**Đầu ra:** release manifest (không có credentials), archive path và checksum thực.

### 34.4. Nhiệm vụ T2 — Retrace trong QA

1. Trên QA release-like app, tạo controlled test exception.
2. Thu raw stack và xác định version/variant của test build.
3. Dùng mapping của **chính build QA**.
4. Chạy `retrace` và lưu output riêng.
5. Kiểm method/source kỳ vọng đã khôi phục.
6. Nếu mapping không khớp hoặc output ambiguous, ghi rõ.
7. Không lấy mapping production giả định làm mapping QA nếu khác binary.
8. Không công bố test trace chứa dữ liệu cá nhân.
9. Report exact command/tool versions.
10. Không khẳng định test PASS nếu chỉ copy lệnh từ tài liệu.

**Đầu ra:** raw + retraced traces, source checkout reference, QA test status.

### 34.5. Nhiệm vụ T3 — Triage production trace

1. Đọc versionCode 247 và published build ID 8421.
2. Chọn Archive A; giải thích vì sao Archive B sai.
3. Nếu archive có hash, kiểm consistency với bundle/mapping manifest.
4. Retrace bằng **mapping A thật** nếu được cung cấp; nếu chỉ có metadata giả, mô tả phương pháp và ghi NOT RUN.
5. Tra source tại commit `8f12c9e`.
6. Giả sử retraced frame xác định `NoteDetailViewModel.open` với `note!!`, phân tích Room note missing.
7. Thiết kế UI state NotFound, account guard, unit/Room/E2E tests.
8. Không xóa note khác hoặc thay `noteId` bằng default.
9. Nếu hotfix, build versionCode 248 và lưu mapping mới.
10. Phân biệt `retrace verified` với `root cause confirmed`.

**Đầu ra:** một RCA có giả thuyết, bằng chứng, giới hạn và regression plan.

### 34.6. Nhiệm vụ T4 — Kiểm Play/Crashlytics

1. Nếu phát hành AAB qua AGP hỗ trợ, kiểm Play tự có deobfuscation file ở đúng artifact.
2. Nếu phát hành APK, xác minh mapping upload thủ công đúng version.
3. Với Firebase, kiểm Crashlytics Gradle plugin đã tự upload mapping đúng Firebase app.
4. Nếu upload fail, lập issue/gate theo quy trình.
5. Nếu mapping Play sai, mô tả cách thay tại Downloads/Assets và giới hạn đối với crashes lịch sử.
6. Không dùng `crashlytics:sourcemap:upload` cho Android R8.
7. Không coi Crashlytics thành công là Play Console thành công.
8. Nếu chỉ có simulated exercise, ghi `NOT RUN — NO_PLAY_ACCESS` hoặc lý do tương ứng.
9. Không yêu cầu học viên upload sản phẩm thật lên production chỉ để hoàn thành bài.
10. Báo cáo cuối cùng phải ghi rõ kênh đã kiểm và kênh chưa kiểm.

**Đầu ra:** checklist upload verification có artifact/version và trạng thái thật.

## 35. Hướng dẫn tự đối chiếu bài tập

### 35.1. T1 — Archive đúng

- `mapping.txt` của variant minified thực sự tồn tại, không rỗng.
- AAB và mapping được tạo trong **cùng build**, archived bất biến.
- Metadata gồm appId/versionCode/variant/commit/buildId/toolchain/hashes.
- Hash sau upload/download archive khớp lúc tạo.
- Không có keystore, token hoặc note body trong archive.
- Đã kiểm tệp không bị ghi đè bởi lần build sau.

### 35.2. T2 — Retrace đúng

- Dùng raw trace và mapping **cùng QA build**.
- Gọi Retrace đúng cú pháp và version tool.
- Output được xác minh bằng test-only method/source có thật.
- Nếu không có mapping thật, báo `NOT RUN`.
- Traces của release thực và QA không được giả là cùng binary.

### 35.3. T3 — Production mapping

- Archive A là lựa chọn theo **published build-8421**.
- Archive B cùng versionCode 247 nhưng commit/buildId khác, không được chọn.
- Nếu chưa có checksum/source/binary thật, phải nêu phần **UNVERIFIED**.
- Nếu retrace xác nhận `NoteDetailViewModel.open` và `note!!`, root cause cần kết hợp điều kiện deleted note, repository null và UI contract.
- Fix cần NotFound/owner guard cùng test, không chỉ catch-all.
- Hotfix 248 có mapping riêng; mapping 247 tiếp tục được giữ.

### 35.4. T4 — Upload trạng thái chính xác

- Play AAB AGP4.1+: kiểm asset, không tự tải thủ công khi auto-path hợp lệ.
- Play APK: manual upload mapping đúng version theo console.
- Crashlytics: xác minh plugin/task/app ID; giữ mapping archive.
- Uploaded mapping nhầm: sửa tệp đúng artifact, không hứa historical reports auto retrace.
- Không có quyền Play/Firebase: báo `NOT RUN`, không giả upload thành công.

### 35.5. Điểm người học dễ bị trừ

- Trả lời “lưu file mapping mới nhất là đủ”.
- Dùng mapping của QA để retrace production.
- Không giữ Git commit/build ID.
- Báo một `SHA256SUMS` không có SHA thực là verified.
- Tắt R8 toàn bộ thay vì tìm nguyên nhân.
- Trộn Java/Kotlin mapping với native symbols.
- Đưa keystore hoặc raw token vào release archive.
- Đánh dấu PASS cho test chưa chạy.

## 36. Phiếu nghiệm thu gồm 20 mục

| Mã | Bằng chứng cần thấy | Kết quả |
| --- | --- | --- |
| **E01** | Xác nhận variant release đúng với artifact publish. | PASS/FAIL/NOT RUN |
| **E02** | `isMinifyEnabled` đúng và mapping tồn tại. | PASS/FAIL/NOT RUN |
| **E03** | Mapping không rỗng, không lấy từ debug. | PASS/FAIL/NOT RUN |
| **E04** | Ghi `applicationId`/`versionCode`/`versionName`. | PASS/FAIL/NOT RUN |
| **E05** | Ghi variant/buildId/commit/toolchain. | PASS/FAIL/NOT RUN |
| **E06** | Hash SHA-256 của AAB/APK thực. | PASS/FAIL/NOT RUN |
| **E07** | Hash SHA-256 của mapping thực. | PASS/FAIL/NOT RUN |
| **E08** | Archive private không ghi đè. | PASS/FAIL/NOT RUN |
| **E09** | Download mapping từ archive và verify hash. | PASS/FAIL/NOT RUN |
| **E10** | Chỉ publish AAB/APK của chính bundle đã archive. | PASS/FAIL/NOT RUN |
| **E11** | Raw trace được giữ nguyên không PII. | PASS/FAIL/NOT RUN |
| **E12** | Retrace đúng QA build bằng mapping cùng run. | PASS/FAIL/NOT RUN |
| **E13** | Retraced source/method đối chiếu đúng commit. | PASS/FAIL/NOT RUN |
| **E14** | Không chọn mapping B cho published build A. | PASS/FAIL/NOT RUN |
| **E15** | Play mapping asset verified theo đúng version/kênh. | PASS/FAIL/NOT RUN |
| **E16** | Crashlytics mapping upload verified hoặc ghi rõ không dùng. | PASS/FAIL/NOT RUN |
| **E17** | Native symbols phân biệt với mapping Java/Kotlin. | PASS/FAIL/NOT RUN |
| **E18** | Không lưu signing keys/secrets trong archive. | PASS/FAIL/NOT RUN |
| **E19** | Bản hotfix mapping mới, bản cũ vẫn được giữ. | PASS/FAIL/NOT RUN |
| **E20** | Báo cáo không tuyên bố test/upload chưa chạy là PASS. | PASS/FAIL/NOT RUN |

**Ví dụ báo cáo trung thực:** `E01–E08=PASS` nếu đã thực sự kiểm output và hashes; `E15=NOT RUN — NO_PLAY_ACCESS` nếu người học không có quyền Play; `E16=NOT RUN — CRASHLYTICS_NOT_CONFIGURED` nếu app demo không dùng Firebase. Không được gọi toàn bộ bài “đã PASS” khi E15/E16 chưa thực hiện.


## 37. Mẫu báo cáo truy nguyên stack trace của release

Một báo cáo tốt giúp đội khác **lặp lại việc retrace** và đánh giá mức chắc chắn của kết luận.

```text
INCIDENT_ID: NOTE-RELEASE-CRASH-102
STATUS: INVESTIGATING

Observed:
  Android release app crashes when opening an old note link.
  Exception: NullPointerException
  Raw frame: a.b.c(Unknown Source:42)

Release identity:
  applicationId: com.example.notebook
  versionName: 2.4.7
  versionCode: 247
  variant: prodRelease
  buildId: build-8421
  gitCommit: 8f12c9e
  AAB artifact: app-prod-release.aab

Archive evidence:
  mapping source: private artifact archive [exact path]
  artifact SHA-256: [copy actual hash from CI]
  mapping SHA-256: [copy actual hash from CI]
  archive checksum verified: PASS/FAIL/NOT RUN
  Play deobfuscation asset: PASS/FAIL/NOT RUN
  Firebase mapping upload: PASS/FAIL/NOT RUN

Retrace evidence:
  raw trace reference: [private location]
  retrace command/tool version: [fill]
  retraced trace reference: [private location]
  map-to-binary identity verified: YES/NO/UNKNOWN
  source checkout: [exact commit]
  frame/function: [fill if verified]
  ambiguous frames: [list if any]

Root-cause investigation:
  hypothesis: note ID from old notification was deleted
  evidence: Room returns null; UI dereferences note!!
  counter-evidence/unknown: [fill]
  privacy: no note body/token included

Fix/verification:
  patch: NotFound state + account-scoped repository query
  JVM unit tests: PASS/FAIL/NOT RUN
  Room integration tests: PASS/FAIL/NOT RUN
  Navigation/notification E2E: PASS/FAIL/NOT RUN
  Release-like R8 test: PASS/FAIL/NOT RUN
  hotfix versionCode/buildId: [fill]
  new mapping archive: [fill]
  post-release crash trend: [fill]

Conclusion:
  RETRACED / ROOT_CAUSE_CONFIRMED / FIXED / VERIFIED
  or UNVERIFIED_MAPPING when lineage is missing.
```

**Các trường trong dấu ngoặc là vị trí học viên điền thông tin thực**, không phải bằng chứng đã có sẵn. Nếu chưa upload Play hoặc chưa chạy test thì ghi `NOT RUN`. Nếu thiếu exact mapping, ghi `UNVERIFIED_MAPPING` dù bạn có một class-name guess.

### 37.1. Thứ tự mức độ chắc chắn

- **RAW_ONLY:** chỉ có obfuscated crash; chưa xác định đúng mapping.
- **MAPPING_IDENTIFIED:** archive được ghép với release metadata, chưa retrace.
- **RETRACED:** đã retrace và giữ output, source revision đã kiểm.
- **ROOT_CAUSE_HYPOTHESIS:** có giả thuyết nghiệp vụ nhưng chưa được chứng minh bằng reproduction/trace.
- **ROOT_CAUSE_CONFIRMED:** bằng chứng về điều kiện thực gây throw.
- **FIXED_LOCALLY:** patch đã tạo, chưa bảo đảm regression/test.
- **VERIFIED:** tests phù hợp đã chạy và kết quả được ghi rõ.
- **MONITORED:** sau phát hành đã quan sát crash trend theo version trong thời gian phù hợp.

Đây là **workflow đề xuất**, không phải trạng thái bắt buộc của Play/Firebase.

### 37.2. Tránh ngôn ngữ quá mức

Kém:

> “Dòng 83 đã được retrace, chắc chắn Crashlytics lỗi nên mới crash.”

Tốt hơn:

> “Mapping A được xác minh trùng build 8421 của release 247. Retrace cho thấy `NoteDetailViewModel.open` tại dòng 83. Room query với note-a-404 đã xóa trả null; UI code sử dụng `!!`. Tái hiện được trên build minified, đã bổ sung NotFound state và regression tests. Đang theo dõi crash reports sau hotfix 248.”

Chỉ viết phiên bản “Tốt hơn” khi **thực sự** có đủ chứng cứ; trong tài liệu, đây vẫn là mẫu giả định.

## 38. Ba câu hỏi tình huống nâng cao

### 38.1. Tình huống A — Mapping vẫn còn nhưng không biết của build nào

Một người gửi `mapping.txt` từ thư mục Downloads, ngày sửa file muộn hơn ngày xuất bản. Không có manifest, hash hoặc CI run. Trong khi đó Play Console chỉ biết người dùng bị crash trên versionCode `247`.

**Câu hỏi:** Có nên chạy retrace rồi tạo hotfix ngay nếu đầu ra trỏ một class có thật?

**Hướng trả lời:** Có thể dùng mapping ấy để *khám phá giả thuyết* trong môi trường riêng, nhưng **không coi đầu ra là verified**. Trước tiên tìm artifact version 247 trong Play/CI/backup, khôi phục mapping/binary lineage, so hash và commit. Nếu chưa thể xác minh, báo `UNVERIFIED_MAPPING`; tiếp tục thu raw evidence/reproduce, không patch từ một class-name guess.

### 38.2. Tình huống B — Play giải mã đúng, Crashlytics vẫn obfuscated

Một AAB AGP hiện hành được Play nhận và Android vitals hiển thị trace dễ đọc. Firebase Crashlytics lại hiện `a.b.c`.

**Câu hỏi:** Có phải mapping bị R8 tạo sai?

**Hướng trả lời:** Chưa có bằng chứng. Đây là hai đích upload khác nhau. Kiểm Crashlytics Gradle plugin có apply đúng app module, `mappingFileUploadEnabled`, Firebase project/app ID, upload task/CI permissions/receipt và mapping ID. Xác minh plugin upload mà không làm thay binary đã publish; giữ archive để retrace incidents ngoài dashboard.

### 38.3. Tình huống C — Native crash sau nâng thư viện JNI

Crash trace hiển thị `Fatal signal 11 (SIGSEGV)`, `pc ... libnotebook.so`; nhóm chỉ có `mapping.txt` Kotlin.

**Câu hỏi:** Vì sao retrace không giải được frame?

**Hướng trả lời:** `retrace` xử lý obfuscated Java/Kotlin names. Địa chỉ PC của native `.so` cần **native symbols** phù hợp ABI/build và tombstone. Build release phải lưu/upload native symbols theo quy trình của NDK/Play/Crashlytics nếu dùng JNI; mapping vẫn hữu ích cho phần Java stack nếu có, nhưng không thay native symbolication.

## 39. Câu hỏi tự kiểm tra

1. Mapping được dùng để khôi phục điều gì trong release crash?
2. R8 khác ProGuard rule file ở điểm nào?
3. Shrinking khác obfuscation ra sao?
4. Tại sao optimization có thể làm stack khác source call chain?
5. R8 mapping output thường nằm ở đâu trong AGP?
6. Vì sao `build/outputs/mapping/<variant>/mapping.txt` không phải archive an toàn?
7. Nếu cùng commit nhưng khác buildId, mapping có chắc giống nhau không?
8. `versionName` có đủ để tra đúng mapping không?
9. Vì sao cần `versionCode` và `applicationId`?
10. Variant/flavor có vai trò gì?
11. Artifact SHA-256 dùng để làm gì?
12. Mapping SHA-256 dùng để làm gì?
13. Giữ mỗi mapping SHA có thể giải mã trace mà không có file mapping không?
14. Vì sao nên build AAB một lần rồi promote artifact đó?
15. Khi CI build lại sau khi lưu mapping, rủi ro gì?
16. Có nên lưu mapping trong public Git repo không?
17. Mapping là upload key hay keystore không?
18. `configuration.txt` có dùng retrace thay mapping được không?
19. `usage.txt` có dùng thay mapping được không?
20. Native `.so` cần gì để symbolicate?
21. Cú pháp cơ bản của Retrace là gì?
22. `--verbose` cho thêm thông tin gì?
23. Vì sao giữ raw trace trước khi retrace?
24. Khi nào retrace với mapping sai đặc biệt nguy hiểm?
25. Tại sao cần source checkout đúng commit?
26. `Caused by` có quan trọng sau retrace không?
27. Inline/class merging có thể làm kết quả retrace mơ hồ không?
28. Thiếu `LineNumberTable` có ảnh hưởng gì?
29. Với AAB/AGP 4.1+, Play có thể lấy mapping tự động không?
30. Nếu phát hành APK, mapping cho Play xử lý thế nào?
31. Mapping upload sai trên Play có thể được sửa không?
32. Upload mapping đúng hôm nay có chắc deobfuscate các crash cũ không?
33. Crashlytics Gradle plugin có thể làm gì với mapping?
34. `mappingFileUploadEnabled=false` ảnh hưởng gì?
35. Play đã có mapping có nghĩa Crashlytics cũng có không?
36. Firebase web source-map CLI có thay Android R8 mapping CLI không?
37. Android Studio Logcat ở một số bản mới có thể tự deobfuscate không?
38. Khi user click notification cũ dẫn đến `note!!` crash, mapping có tự sửa logic không?
39. Test QA mapping PASS có chứng minh mapping prod được upload đúng không?
40. Một bản hotfix dùng mapping cũ có ổn không?
41. Nếu không có matching mapping, incident nên ghi trạng thái gì?
42. Khi report chưa chạy lệnh/test, ghi `PASS` hay `NOT RUN`?

### 39.1. Đáp án ngắn

1. Class/method/field names và một phần frame/line metadata bị R8 đổi.
2. R8 là công cụ tối ưu; rule file chỉ điều khiển behavior của nó.
3. Shrinking bỏ code không dùng; obfuscation đổi tên.
4. Inline/outline/merge và rewrite có thể đổi cấu trúc frames.
5. `<module>/build/outputs/mapping/<variant>/mapping.txt`.
6. Có thể bị ghi đè bởi lần build sau.
7. Không thể mặc định; phải lưu mapping của đúng binary.
8. Không, có thể trùng/không chỉ rõ variant.
9. Định danh app và phiên bản phát hành.
10. Variant có input/rules/output riêng.
11. Kiểm bytes của APK/AAB không thay đổi.
12. Kiểm mapping bytes còn nguyên.
13. Không, checksum chỉ xác minh, không chứa mapping rules.
14. Để QA, archive và Play dùng đúng binary/minified code.
15. Archive có thể giữ mapping không tương ứng AAB đã upload.
16. Không mặc định; phải theo chính sách và quyền truy cập.
17. Không; nó không ký app và không là bí mật mật mã.
18. Không, configuration là rules đã merge.
19. Không, usage nói về code removed.
20. Native debug symbols + ABI/build/tombstone.
21. `retrace mapping.txt raw-trace.txt`.
22. Signatures/parameters/return types khi có.
23. Giữ bằng chứng và kiểm khả năng tái phân tích.
24. Khi output có class/line trông hợp lý nhưng thuộc binary khác.
25. Dòng và method có thể khác source `main` hiện tại.
26. Có, wrapper thường không là nguyên nhân gốc.
27. Có; không hứa một-một mọi frame.
28. Source/line retrieval có thể thiếu chi tiết.
29. Có, trên đường AAB/AGP được Play hỗ trợ.
30. Upload deobfuscation file đúng version/artifact nếu cần Play retrace.
31. Có, theo UI Downloads/Assets cho đúng artifact.
32. Không, Play docs cảnh báo chủ yếu các crashes/ANRs sau upload.
33. Tự upload mapping obfuscated build khi cấu hình đúng.
34. Tắt mapping upload của variant đó.
35. Không, là hai pipeline độc lập.
36. Không, web sourcemap khác Android R8 mapping.
37. Có, khi Studio/AGP và mapping association hỗ trợ.
38. Không, cần UI NotFound/owner guard và tests.
39. Không, QA binary/mapping khác release production.
40. Không, hotfix build phải có mapping riêng.
41. `UNVERIFIED_MAPPING` với các giới hạn đã biết.
42. `NOT RUN`, không bịa kết quả.

## 40. Tổng kết và tài liệu tham khảo

- **Mapping là tài sản chẩn đoán của từng build đã được tối ưu bởi R8**, không phải file có thể tái tạo tùy tiện từ source.
- **Lưu đúng lúc:** Ngay sau build, trước khi output bị ghi đè, cùng với AAB/APK và metadata.
- **Khóa ghép đáng tin:** `applicationId + versionCode + variant + buildId + artifact SHA-256`, thêm commit/toolchain và mapping checksum.
- **Archive an toàn:** Kho riêng, bất biến, versioned, có chính sách retention/backup và quyền đọc phù hợp; không chứa private keys.
- **Retrace đúng:** Dùng mapping của cùng binary và giữ raw trace; checkout đúng source commit; đọc `Caused by` và frame context.
- **Play và Crashlytics khác kênh:** AAB AGP 4.1+ có thể giúp Play lấy mapping tự động; APK thường cần manual mapping upload; Crashlytics cần plugin/upload của nó.
- **Native là loại khác:** `mapping.txt` không thay native debug symbols của JNI.
- **Hotfix là build mới:** Phải lưu mapping mới và không xóa archive bản cũ còn được dùng.
- **Không rút kết luận từ mapping sai:** Một kết quả retrace có tên class thật vẫn có thể là false attribution.
- **Trung thực về test:** Chỉ báo `PASS` khi có output và evidence; chưa chạy là `NOT RUN`.

### 40.1. Nguồn chính thức

Các liên kết sau phục vụ học, đối chiếu API/quy trình hiện hành và kiểm tra khi công cụ/giao diện thay đổi:

- [Android Developers — Fix optimization problems](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization): mapping output, overwritten file, Logcat và Retrace.
- [Android Developers — R8 retrace](https://developer.android.com/tools/retrace): CLI syntax, options, matching metadata.
- [Android Developers — Shrink, obfuscate, and optimize your app](https://developer.android.com/build/shrink-code): cấu hình R8 và AGP.
- [Android Developers — APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer): load `mapping.txt` để deobfuscate class names khi phân tích APK.
- [Google Play Console Help — Deobfuscate or symbolicate crash stack traces](https://support.google.com/googleplay/android-developer/answer/9848633?hl=en): AAB/AGP tự đính kèm, APK manual upload và cách thay mapping sai.
- [Firebase — Get readable crash reports on Android](https://firebase.google.com/docs/crashlytics/android/get-deobfuscated-reports): Gradle mapping upload, `mappingFileUploadEnabled`, rules.
- [Firebase — Get started with Crashlytics on Android](https://firebase.google.com/docs/crashlytics/android/get-started): plugin/SDK integration.
- [Firebase CLI reference](https://firebase.google.com/docs/cli): Android mappingfile generateid/upload commands.
- [Firebase — Crashlytics Android NDK](https://firebase.google.com/docs/crashlytics/android/get-started-ndk): native symbolication.
- [Android Developers — Analyze a stack trace](https://developer.android.com/studio/debug/stacktraces): đọc `Caused by` và frames.
- [Android Developers — App bundles](https://developer.android.com/guide/app-bundle): cơ chế bundle và distribution.
- [Android Developers — Play App Signing](https://developer.android.com/studio/publish/app-signing): phân biệt signing key/upload key với build artifacts.
- [Android Developers — Test Android apps](https://developer.android.com/training/testing): kiểm thử trên thiết bị và release-like builds.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): trách nhiệm WorkManager trong offline notebook.

### 40.2. Phạm vi và giới hạn

Các app IDs, versionCode, commit/buildId, URLs/đường dẫn archive và stack traces trong bài là **fixture sư phạm**. Các đoạn Gradle/shell/PowerShell mô tả quy trình, **không chứng minh đã build APK/AAB, tính SHA, upload Play/Crashlytics hay chạy Retrace**. Khi thực hành phải dùng artifact, mapping và source chính xác của từng release; khi chưa có môi trường thật, ghi **NOT RUN**. Nội dung này hướng dẫn kỹ thuật lưu mapping và phân tích crash, không thay thế toàn bộ quy trình ký, bảo vệ khóa và phân phối ứng dụng lên Google Play.
