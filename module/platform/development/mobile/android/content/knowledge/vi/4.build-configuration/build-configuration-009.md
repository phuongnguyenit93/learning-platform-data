# Tìm nguyên nhân xung đột dependency từ cây phụ thuộc

Trong dự án **Android Application Development** bằng Kotlin và Jetpack Compose, ứng dụng thường sử dụng đồng thời AndroidX Lifecycle/ViewModel, Compose, Room, WorkManager, Kotlin Coroutines và các thư viện bên thứ ba. Khi bổ sung một tính năng, Gradle có thể kéo theo các thư viện **gián tiếp** (*transitive dependencies*) mà bạn không khai báo trực tiếp. Kết quả có thể là lỗi build, lỗi `Duplicate class`, hoặc ứng dụng biên dịch thành công nhưng gặp `NoSuchMethodError` khi chạy.

Để xử lý có căn cứ, cần biết **dependency nào yêu cầu phiên bản nào, Gradle cuối cùng chọn phiên bản nào, vì sao chọn và lựa chọn đó xuất hiện ở cấu hình bản dựng nào**. Bài học trong chương **Cấu hình bản dựng** này dùng cây phụ thuộc Gradle và báo cáo `dependencyInsight` để tìm nguyên nhân trước khi quyết định cách sửa.

## 1. Mục tiêu và kiến thức nền

Sau bài học, bạn có thể:

1. Phân biệt dependency trực tiếp, dependency gián tiếp, phiên bản được yêu cầu và phiên bản được chọn.
2. Chạy báo cáo phụ thuộc đúng **module**, **variant** và **classpath** của lỗi Android.
3. Đọc ký hiệu trên cây `dependencies` để lần theo nhánh đưa thư viện xung đột vào dự án.
4. Dùng `dependencyInsight` xác định lý do Gradle chọn hoặc từ chối một phiên bản.
5. Đề xuất biện pháp sửa phù hợp và kiểm tra rằng kết quả phân giải lẫn hành vi ứng dụng đã đúng.

**Giả định:** bạn đang làm việc trong dự án Android dùng Gradle và Kotlin DSL (`build.gradle.kts`), có Gradle Wrapper (`gradlew`/`gradlew.bat`) tại thư mục gốc và module ứng dụng tên `:app`. Nếu dự án dùng tên module khác, thay `:app` trong các lệnh.

## 2. Hiểu cây phụ thuộc trước khi điều tra

Một khai báo trong `app/build.gradle.kts` như:

```kotlin
dependencies {
    implementation("com.example:screen-a:1.0.0")
    implementation("com.example:screen-b:1.0.0")
}
```

chỉ cho biết ứng dụng phụ thuộc **trực tiếp** vào `screen-a` và `screen-b`. Mỗi thư viện lại có thể yêu cầu một phiên bản `shared-core` khác nhau. Ví dụ giả định, **không phải thư viện thật**:

```text
:app
├── com.example:screen-a:1.0.0
│   └── com.example:shared-core:1.1.0 (yêu cầu)
└── com.example:screen-b:1.0.0
    └── com.example:shared-core:1.3.0 (yêu cầu)

Gradle phân giải cùng module shared-core thành một phiên bản được chọn:
com.example:shared-core:1.3.0
```

Khi nhiều nhánh yêu cầu những phiên bản khác nhau của **cùng một module**, Gradle thường chọn phiên bản cao nhất trong các phiên bản phù hợp với quy tắc phân giải mặc định. Tuy nhiên, **không được mặc định kết luận “cao nhất luôn thắng”**: dependency constraints, platform/BOM, `strictly`, `force`, dependency substitution, metadata và các quy tắc khác có thể thay đổi kết quả hoặc khiến quá trình phân giải thất bại.

| Khái niệm | Cách nhận diện | Ý nghĩa |
| --- | --- | --- |
| Dependency trực tiếp | Xuất hiện trong `dependencies { ... }` của module đang xét. | Do dự án chủ động khai báo. |
| Dependency gián tiếp (*transitive*) | Đi vào từ dependency khác. | Nguồn xung đột thường nằm ở nhánh sâu. |
| Phiên bản yêu cầu (*requested*) | Phiên bản do một nhánh hoặc constraint đưa ra. | Có thể khác phiên bản cuối cùng được sử dụng. |
| Phiên bản được chọn (*selected/resolved*) | Phiên bản Gradle giải quyết cho classpath. | Phiên bản thực tế cần điều tra về tương thích. |
| Configuration | Tập dependency cho một mục đích như compile/runtime, debug/release, test. | Cùng một thư viện có thể có kết quả phân giải khác ở từng configuration. |

Một `build.gradle.kts` có thể khai báo `implementation`, `api`, `runtimeOnly`, `testImplementation`, `androidTestImplementation`… Đây là **cách khai báo phạm vi sử dụng**; khi điều tra, bạn sẽ xem các **configuration có thể phân giải** do Gradle/Android Gradle Plugin tạo ra, ví dụ `debugRuntimeClasspath` và `debugCompileClasspath`.

## 3. Xác định đúng module và configuration đang lỗi

Trước khi chạy lệnh, hãy trả lời: lỗi xảy ra ở module nào, trong variant nào, ở bước biên dịch hay khi chạy?

| Triệu chứng | Configuration nên xem trước | Lý do |
| --- | --- | --- |
| Build APK debug bị lỗi liên quan đến thư viện runtime hoặc khi chạy debug | `:app` / `debugRuntimeClasspath` | Thể hiện những gì cần được phân giải vào runtime classpath của variant debug. |
| Lỗi unresolved reference, type hoặc API trong mã nguồn khi biên dịch debug | `:app` / `debugCompileClasspath` | Kiểm tra thư viện khả dụng lúc biên dịch. |
| Chỉ bản release bị lỗi | `:app` / `releaseRuntimeClasspath` hoặc `releaseCompileClasspath` | Variant có thể dùng dependency, rule hoặc build type khác debug. |
| Chỉ unit test/instrumentation test bị lỗi | Configuration test tương ứng của variant/module | Dependency test có phạm vi riêng; tên cụ thể phụ thuộc cấu hình dự án và plugin. |
| Lỗi ở module thư viện `:core:data` | Classpath của `:core:data`, không mặc định lấy cây của `:app` | Gradle phân giải classpath theo module và mục đích sử dụng. |

Tên configuration có thể thay đổi theo plugin, variant và version công cụ. Nếu không tìm thấy tên dự kiến, liệt kê những configuration có thể phân giải của module (với phiên bản Gradle hỗ trợ tác vụ này):

```powershell
.\gradlew.bat :app:resolvableConfigurations
```

Các lệnh sau dùng **PowerShell trên Windows** tại thư mục gốc dự án. Trên macOS/Linux, dùng `./gradlew` thay `.\gradlew.bat`.

```powershell
# Xem cây phụ thuộc của ứng dụng khi chạy bản debug
.\gradlew.bat :app:dependencies --configuration debugRuntimeClasspath

# Nếu lỗi liên quan đến API lúc biên dịch
.\gradlew.bat :app:dependencies --configuration debugCompileClasspath
```

Gradle Wrapper dùng phiên bản Gradle được cấu hình cho dự án, giúp các thành viên nhóm dùng môi trường nhất quán. Lệnh `dependencies` **in báo cáo** chứ không sửa file build; trong dự án Android việc khởi tạo Gradle có thể mất thời gian hoặc cần tải metadata/thư viện lần đầu.

> **Mẹo đọc báo cáo:** hãy chạy lần đầu **không lọc** để nhìn đầy đủ nhánh và chú thích của Gradle. Sau khi biết artifact nghi vấn, dùng `dependencyInsight` thay vì chỉ tìm tên bằng `Select-String` rồi mất ngữ cảnh của cây.

## 4. Đọc ký hiệu của báo cáo `dependencies`

Với các thư viện `com.example` giả định ở phần trên, một đoạn báo cáo rút gọn có thể trông như sau:

```text
debugRuntimeClasspath - Runtime classpath of the debug variant.
+--- com.example:screen-a:1.0.0
|    \--- com.example:shared-core:1.1.0 -> 1.3.0
\--- com.example:screen-b:1.0.0
     \--- com.example:shared-core:1.3.0 (*)

(*) - Indicates repeated occurrences of a transitive dependency subtree.
```

Các ký hiệu quan trọng:

- `+---` và `\---` biểu diễn cấu trúc cây; khoảng trắng cùng `|` cho biết cấp cha/con.
- `1.1.0 -> 1.3.0` có nghĩa nhánh này **yêu cầu** `1.1.0`, nhưng Gradle **chọn** `1.3.0` cho module `shared-core` ở configuration đang xem.
- `(*)` thường đánh dấu một cây dependency gián tiếp đã được mở rộng trước đó; đây là ký hiệu rút gọn, **không có nghĩa dependency bị loại bỏ**.
- `(c)` (nếu xuất hiện) biểu thị **dependency constraint**, không phải một artifact đang được tải chỉ vì có dòng constraint.
- `FAILED` ở một dòng nghĩa là Gradle không phân giải được dependency đó; đọc thêm lỗi cụ thể thay vì coi đây là một phiên bản đã chọn.

Từ cây ví dụ có thể kết luận **hai đường dẫn cùng yêu cầu `shared-core`**, và đường `screen-a` yêu cầu phiên bản cũ hơn phiên bản đã chọn. Không thể chỉ từ dòng `->` kết luận đó là lỗi: nhiều thư viện hoạt động bình thường với bản được chọn. Bạn cần thông điệp lỗi hoặc chứng cứ tương thích để xác định *xung đột thực sự*.

Một nhánh `implementation(project(":core:data"))` cũng có thể kéo dependency gián tiếp từ module nội bộ. Vì vậy, đừng chỉ tìm chuỗi phiên bản trong `app/build.gradle.kts`: hãy **lần từ module ứng dụng đến dependency cha gần nhất** chịu trách nhiệm đưa artifact cần điều tra vào.

## 5. Dùng `dependencyInsight` để biết vì sao phiên bản được chọn

`dependencies` giúp nhìn toàn cảnh; `dependencyInsight` giúp trả lời **“thư viện này đến từ đâu và vì sao kết quả phân giải như vậy?”**.

```powershell
.\gradlew.bat :app:dependencyInsight --configuration debugRuntimeClasspath --dependency com.example:shared-core
```

Khi nghi vấn về AndroidX, thay tọa độ giả định bằng tọa độ thực tế trong cây, ví dụ:

```powershell
.\gradlew.bat :app:dependencyInsight --configuration debugRuntimeClasspath --dependency androidx.lifecycle:lifecycle-runtime
```

Nên ghi đủ `group:artifact` để giảm số kết quả trùng. Tùy phiên bản Gradle và đồ thị cụ thể, báo cáo có thể gồm:

```text
com.example:shared-core:1.3.0
   Selection reasons:
      - By conflict resolution: between versions 1.3.0 and 1.1.0

com.example:shared-core:1.3.0
\--- com.example:screen-b:1.0.0
     \--- debugRuntimeClasspath

com.example:shared-core:1.1.0 -> 1.3.0
\--- com.example:screen-a:1.0.0
     \--- debugRuntimeClasspath
```

Đây là **ví dụ minh họa cấu trúc**; nội dung và thứ tự của `dependencyInsight` thực tế có thể khác. Cách đọc: `screen-a` yêu cầu `1.1.0`, `screen-b` yêu cầu `1.3.0`; lý do chọn được báo là *conflict resolution*. Như vậy, có thể bắt đầu kiểm tra **khả năng tương thích của `screen-a` với `shared-core:1.3.0`**.

Các lý do thường gặp trong báo cáo:

| Dấu hiệu trong *selection reasons* | Điều tra tiếp |
| --- | --- |
| `By conflict resolution` | Có nhiều phiên bản cạnh tranh; lần ngược các nhánh đưa từng phiên bản vào. |
| `By constraint` | Có phiên bản/ràng buộc từ Gradle dependency constraint hoặc platform/BOM; tìm nơi khai báo constraint. |
| `Forced` | Có thể có `force`, `enforcedPlatform` hoặc cơ chế áp phiên bản mạnh; xác định chủ sở hữu và lý do áp. |
| `Selected by rule` | Có quy tắc phân giải hoặc thành phần tương tự điều chỉnh kết quả; tìm cấu hình rule liên quan. |

Một kết quả khác dự kiến trong báo cáo có thể do **capability conflict**, **component selection rule**, **dependency substitution** hoặc metadata khác, không đơn giản là hai số phiên bản. Hãy dựa vào *thông điệp thực tế* Gradle cung cấp. Ngoài ra, `--dependency` là bộ lọc của lệnh: nếu không thấy artifact, kiểm tra tên và configuration trước khi kết luận thư viện không tồn tại trong cả dự án.

## 6. Quy trình điều tra lỗi thực tế

Giả sử người dùng mở màn hình danh sách ghi chú Compose, sử dụng `ViewModel` và `StateFlow`. Ứng dụng biên dịch nhưng khi chạy xuất hiện:

```text
java.lang.NoSuchMethodError: ...
```

Thông điệp trên **chưa đủ** để khẳng định thư viện nào gây ra lỗi. Cần đọc đầy đủ stack trace, xác định tên lớp/phương thức bị thiếu, package chứa lớp đó và các dependency có liên quan. Sau đó tiến hành theo trình tự:

1. **Ghi nhận hiện tượng:** trích nguyên văn lỗi, phiên bản build (debug/release), module và cách tái hiện. Nếu chỉ xảy ra khi chạy, ưu tiên runtime classpath.
2. **Đọc cây dependency:** chạy `:app:dependencies --configuration debugRuntimeClasspath` và tìm tên artifact chứa lớp đáng nghi hoặc nhóm thư viện liên quan.
3. **Tìm yêu cầu khác nhau:** tìm các dòng có dạng `x -> y`; ghi lại từng dependency cha đưa artifact vào và phiên bản được chọn cuối cùng.
4. **Xác minh lý do:** chạy `:app:dependencyInsight` cho đúng artifact/configuration; đọc phần *selection reasons*, các nhánh và constraint.
5. **Đối chiếu tương thích:** kiểm tra yêu cầu phiên bản được thư viện công bố, thay đổi API/ABI, BOM và các quy tắc version trong dự án. Nếu kết quả đã phù hợp, mở rộng điều tra sang nguyên nhân khác.
6. **Sửa tại nơi gây vấn đề:** cập nhật dependency trực tiếp, đồng bộ phiên bản cùng họ thư viện hoặc điều chỉnh constraint/loại dependency trùng tùy kết quả điều tra.
7. **Kiểm chứng:** chạy lại báo cáo để xác nhận phiên bản được chọn và nhánh phụ thuộc; build và chạy lại tình huống gây lỗi trên thiết bị hoặc emulator.

Tóm lại, không nên nhìn thấy `NoSuchMethodError` rồi lập tức ép phiên bản mới hơn hoặc xóa cache. Một trường hợp khác là `Duplicate class`, khi hai artifact **khác nhau** cung cấp cùng một lớp: nâng phiên bản của một artifact có thể không giải quyết được việc cả hai cùng hiện diện. Lúc đó phải truy tìm **hai đường dẫn** và quyết định tập thư viện nào được phép tồn tại.

### 6.1. Phiếu điều tra: ghi đủ bằng chứng

| Mục | Ví dụ điền từ tình huống giả định |
| --- | --- |
| Nơi xảy ra lỗi | `:app`, debug, runtime |
| Artifact nghi vấn | `com.example:shared-core` |
| Nhánh 1 | `:app → screen-a:1.0.0 → shared-core:1.1.0` |
| Nhánh 2 | `:app → screen-b:1.0.0 → shared-core:1.3.0` |
| Phiên bản cuối cùng | `shared-core:1.3.0` |
| Lý do Gradle chọn | `By conflict resolution` |
| Bằng chứng lỗi | Stack trace/chữ ký API hoặc lỗi build thực tế (cần bổ sung) |
| Cách sửa dự kiến | Kiểm tra compatibility của `screen-a`; cập nhật `screen-a` nếu có phiên bản hỗ trợ `shared-core:1.3.0` |
| Cách xác nhận | So sánh cây sau sửa, build lại và chạy lại màn hình |

Phiếu điều tra giúp phân biệt **sự khác phiên bản trong cây** với **nguyên nhân đã được chứng minh của lỗi**. Chỉ ghi “dependency conflict” khi có bằng chứng kết nối được phiên bản chọn với hành vi hỏng.

## 7. Chọn cách sửa dựa trên nguyên nhân

### 7.1. Ưu tiên cập nhật dependency trực tiếp hoặc chọn bộ phiên bản tương thích

Trong ví dụ giả định, nếu `screen-a:1.0.0` không hỗ trợ API của `shared-core:1.3.0`, giải pháp tốt có thể là cập nhật `screen-a` lên phiên bản đã được nhà phát triển kiểm thử với `shared-core:1.3.0`. Nếu chưa có bản phù hợp, cân nhắc chọn một tổ hợp thư viện cùng tương thích và được hỗ trợ.

Với AndroidX, hãy kiểm tra các thư viện liên quan, ví dụ Lifecycle, Compose, Navigation, Room hoặc WorkManager, thay vì chỉ cập nhật một artifact rời rạc. Các họ thư viện **không nhất thiết dùng cùng một số phiên bản**, nên không ép mọi `androidx.*` về một số chung.

**Version catalog** (`libs.versions.toml`) giúp tập trung khai báo phiên bản/alias, nhưng **không tự loại bỏ** các yêu cầu phiên bản gián tiếp khác nhau. Việc thay một số phiên bản trong catalog chỉ có ý nghĩa khi cây phân giải sau đó chứng minh phiên bản chọn đã thay đổi như mong muốn.

### 7.2. Dùng BOM/platform đúng phạm vi

Với Compose, BOM giúp quản lý một tập phiên bản thư viện **Compose** được công bố cùng nhau. Ví dụ Kotlin DSL:

```kotlin
dependencies {
    // Phiên bản minh họa; thay bằng BOM đã được dự án kiểm chứng.
    implementation(platform("androidx.compose:compose-bom:2024.09.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
}
```

Sau khi khai báo BOM như một platform, các dependency Compose mà BOM quản lý có thể được khai báo không kèm số phiên bản. Tuy vậy, BOM **không thay thế** việc quản lý tương thích của Android Gradle Plugin (AGP), Kotlin compiler, Compose compiler plugin hoặc các thư viện ngoài phạm vi BOM như Room/WorkManager. Nếu một nhánh có constraint chặt hơn hoặc quy tắc đặc biệt, vẫn cần xem kết quả `dependencyInsight`.

### 7.3. `constraints` khi cần một ràng buộc có chủ đích

Gradle cho phép mô tả ràng buộc phiên bản có lý do rõ ràng. Ví dụ **minh họa**:

```kotlin
dependencies {
    constraints {
        implementation("com.example:shared-core:1.3.0") {
            because("Các thành phần dùng chung cần API đã kiểm thử ở 1.3.0")
        }
    }
}
```

Constraint thông thường **không tự tạo dependency mới** nếu artifact chưa được yêu cầu bởi đường dẫn nào khác; nó ảnh hưởng đến quá trình chọn phiên bản khi dependency có mặt. Ràng buộc này chỉ có ích khi `1.3.0` thật sự tương thích với những nơi gọi nó. Để kiểm tra constraint có tác dụng, xem lại `dependencies` và `dependencyInsight`.

### 7.4. `exclude` chỉ khi biết chắc nhánh nào phải bị loại

Giả sử một thư viện kéo theo module không cần thiết và bạn đã xác định có thành phần thay thế phù hợp, có thể loại dependency gián tiếp **trên một nhánh cụ thể**:

```kotlin
dependencies {
    implementation("com.example:screen-a:1.0.0") {
        exclude(group = "com.example", module = "legacy-helper")
    }
}
```

Đừng dùng `exclude` để “chữa” mọi dòng `->` trong báo cáo: nếu thư viện gọi đến lớp bị loại, lỗi sẽ chuyển sang runtime. Hơn nữa, `legacy-helper` có thể vẫn xuất hiện vì **nhánh khác** cũng yêu cầu nó; cần kiểm tra lại đồ thị sau thao tác.

`resolutionStrategy.force(...)`, `strictly(...)` hoặc `enforcedPlatform(...)` có thể áp lựa chọn mạnh hơn quy tắc thông thường, nhưng cũng dễ che đi bất tương thích nếu thiếu bằng chứng. Chỉ sử dụng khi có yêu cầu tương thích/chính sách phiên bản cụ thể, ghi lại lý do và kiểm thử trên mọi variant liên quan. Đặc biệt, **đừng dùng `force` làm bước đầu tiên của việc tìm nguyên nhân**.

### 7.5. Vì sao xóa cache hoặc dùng `--refresh-dependencies` chưa phải cách giải quyết?

Nếu lỗi phát sinh do phiên bản được lựa chọn theo khai báo/constraint, xóa cache không thay đổi quy tắc đó. Lệnh `--refresh-dependencies` có thể yêu cầu Gradle kiểm tra lại metadata và artifact đã lưu trong cache; nó hữu ích khi nghi dữ liệu cache không còn đúng hoặc metadata nguồn đã thay đổi, nhưng **không sửa được xung đột logic của đồ thị**. Chạy lại `dependencyInsight` mới cho thấy lựa chọn phiên bản đã đổi hay chưa.

## 8. Xác minh bản sửa: kiểm tra từ báo cáo đến thiết bị

Sau khi thay đổi dependency trong file Gradle liên quan, tiến hành đối chiếu có trình tự:

```powershell
# 1. Xác định artifact còn được chọn phiên bản nào
.\gradlew.bat :app:dependencyInsight --configuration debugRuntimeClasspath --dependency com.example:shared-core

# 2. Xem lại toàn bộ nhánh runtime để kiểm tra đường dẫn còn tồn tại
.\gradlew.bat :app:dependencies --configuration debugRuntimeClasspath

# 3. Biên dịch bản debug với dependency mới
.\gradlew.bat :app:assembleDebug
```

Nếu lỗi xảy ra **lúc biên dịch**, thay `debugRuntimeClasspath` bằng `debugCompileClasspath` ở bước kiểm tra thích hợp. Nếu lỗi chỉ nằm trong `release` hoặc các test, cần kiểm tra đúng configuration và chạy tác vụ build/test liên quan. Với lỗi runtime như `NoSuchMethodError`, **`assembleDebug` thành công chưa đủ**: phải cài bản debug mới, mở lại màn hình gây lỗi và xem log nếu cần.

Một lượt xác minh được xem là có cơ sở khi:

- Artifact và phiên bản được chọn trong `dependencyInsight` đúng như phương án sửa đã xác định.
- Không còn nhánh đưa vào dependency cũ **ngoài ý muốn**, hoặc các nhánh đó được Gradle nâng lên phiên bản tương thích một cách giải thích được.
- Build/test liên quan thành công và tình huống lỗi trước đó không còn tái hiện trên thiết bị thích hợp.
- Không gây lỗi mới ở variant hoặc luồng chức năng bị ảnh hưởng, ví dụ màn hình Compose gọi ViewModel, Room truy cập dữ liệu, WorkManager chạy tác vụ nền.

Nếu dự án bật **dependency locking** hoặc **dependency verification**, việc thay phiên bản có thể yêu cầu cập nhật lock state/verification metadata theo quy trình của nhóm; đừng sửa hoặc tắt các cơ chế đó chỉ để bỏ qua lỗi mà chưa xác định nguyên nhân.

## 9. Thực hành: truy ra nhánh gây xung đột

**Bối cảnh độc lập:** một dự án Android Kotlin/Compose có module `:app`, dùng hai thư viện giả định `com.example:screen-a:1.0.0` và `com.example:screen-b:1.0.0`. Báo cáo `debugRuntimeClasspath` cho thấy:

```text
+--- com.example:screen-a:1.0.0
|    \--- com.example:shared-core:1.1.0 -> 1.3.0
\--- com.example:screen-b:1.0.0
     \--- com.example:shared-core:1.3.0 (*)
```

Khi chạy một chức năng của `screen-a`, ứng dụng báo `NoSuchMethodError` và stack trace (giả định) trỏ đến lời gọi trên một lớp thuộc `shared-core`. Không có thêm xác nhận tương thích từ nhà phát hành thư viện.

**Nhiệm vụ:**

1. Chỉ ra dependency trực tiếp, gián tiếp, phiên bản được yêu cầu bởi từng nhánh và phiên bản được chọn cuối cùng.
2. Viết lệnh Gradle dùng để xem lại cây và lệnh `dependencyInsight` kiểm tra lý do chọn `shared-core` của `:app` bản debug.
3. Giải thích liệu chỉ có dòng `1.1.0 -> 1.3.0` đã đủ để khẳng định nguyên nhân `NoSuchMethodError` chưa; nêu bằng chứng còn cần thu thập.
4. Đề xuất **một cách sửa ưu tiên** dựa vào việc kiểm chứng compatibility của `screen-a`, và nêu vì sao không nên bắt đầu bằng `force`/`exclude`.
5. Mô tả các bước xác minh sau sửa, bao gồm một bước trên thiết bị/emulator.

### Gợi ý tự đối chiếu

| Câu hỏi | Kết quả cần đạt |
| --- | --- |
| Phiên bản nào được chọn? | `shared-core:1.3.0`; nhánh `screen-a` yêu cầu `1.1.0`, nhánh `screen-b` yêu cầu `1.3.0`. |
| Lệnh xem cây? | `.\gradlew.bat :app:dependencies --configuration debugRuntimeClasspath` |
| Lệnh xác định lý do? | `.\gradlew.bat :app:dependencyInsight --configuration debugRuntimeClasspath --dependency com.example:shared-core` |
| Đã chứng minh nguyên nhân lỗi? | Chưa; cần stack trace đầy đủ, chữ ký API bị thiếu và tài liệu/kiểm thử tương thích của `screen-a` với phiên bản được chọn. |
| Hướng sửa hợp lý? | Ưu tiên phiên bản `screen-a` tương thích với `shared-core:1.3.0` hoặc tổ hợp thư viện được kiểm chứng; sau đó đọc lại cây và tái hiện luồng trên thiết bị. |

**Ghi nhớ:** cây `dependencies` cho biết **đường đi** tới thư viện; `dependencyInsight` giải thích **lựa chọn phiên bản**; log lỗi và kiểm thử cho biết **tác động thực tế**. Kết hợp ba nguồn bằng chứng đó mới giúp tìm đúng nguyên nhân xung đột dependency trong quá trình xây dựng ứng dụng Android.
