# Quản lý cache mà không che lỗi dependency hoặc kết quả cũ

Một nhóm phát triển ứng dụng ghi chú **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager** chạy CI sau mỗi Pull Request. Một hôm họ nâng phiên bản thư viện Room, sửa schema và thêm migration, nhưng job trên một runner báo **BUILD SUCCESSFUL** chỉ sau vài giây. Máy khác báo **Could not resolve dependency**; job thứ ba vẫn tải được APK cũ và báo các kiểm thử đã pass. Câu hỏi không phải đơn thuần “xóa cache là xong”, mà là: **cache nào đã được dùng, key của nó dựa trên những đầu vào nào, và bằng chứng nào cho thấy artifact/test result thuộc đúng commit hiện tại?**

Bài thuộc chương **Tích hợp liên tục** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Phạm vi của bài là **quản lý cache trong pipeline Android** sao cho tăng tốc có kiểm soát mà không che **lỗi dependency, bản build lỗi, file sinh mã cũ, kết quả kiểm thử cũ hoặc các vấn đề bảo mật**.

**Nguyên tắc cốt lõi:** cache là tối ưu **có thể bỏ đi mà không thay đổi ý nghĩa của phép build/test**. Một pipeline đáng tin phải cho ra kết quả đúng với cùng nguồn, dependency, cấu hình toolchain và dữ liệu đầu vào dù bắt đầu từ runner sạch; cache hit không được tự biến thành bằng chứng “task vừa được chạy”.

> **Phạm vi phiên bản:** Ví dụ dùng Gradle Wrapper, Android Gradle Plugin (AGP), Kotlin/Compose Compiler, KSP, Room và GitHub Actions ở mức mô hình. Phiên bản action/Gradle/plugin/Android SDK thực tế phải được kiểm theo dự án; các lệnh và workflow dưới đây là **ví dụ học tập, chưa được thực thi trong bước biên soạn**. Không sao chép version placeholder vào pipeline thực.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dependency-resolution cache**, **Gradle task-output build cache**, **configuration cache** và **artifact của một CI run**.
2. Giải thích cách Gradle quyết định một task `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED` hay đã thực thi.
3. Không coi “cache hit”, “build thành công” hoặc “workflow xanh” là bằng chứng mọi test đã chạy mới.
4. Xác định những đầu vào phải làm cache vô hiệu khi đổi AGP, Gradle, Kotlin, Compose BOM, Room, KSP, schema và build variant.
5. Tránh dependency **dynamic/changing** không kiểm soát khiến cùng commit dùng phiên bản khác nhau.
6. Dùng **Gradle dependency locking**, dependency verification và repository allowlists trong phạm vi phù hợp.
7. Hiểu tác dụng chính xác của `--refresh-dependencies`, `--no-build-cache`, `--rerun-tasks`, `--no-configuration-cache` và `--offline`.
8. Thiết lập GitHub Actions với `gradle/actions/setup-gradle` và không nhân đôi cache `~/.gradle` bằng nhiều action.
9. Phân tách **caches có thể tái sử dụng** và **reports/APKs/AABs gắn với run/commit**.
10. Thiết kế workflow có unit tests, Lint, Room schema/migration validation và instrumentation/UI tests.
11. Bảo vệ pipeline khỏi cache poisoning từ Pull Request không tin cậy, secret leakage và sai quyền ghi remote cache.
12. Nhận diện lỗi **undeclared inputs/outputs** trong task custom làm tái dùng kết quả cũ.
13. Kiểm sự liên quan của cache tới KSP-generated code, Room schema, Compose build và test fixtures.
14. Tạo job **cold-path verification** định kỳ để chứng minh build không phụ thuộc bộ nhớ runner cũ.
15. Thu thập đủ evidence: commit SHA, dependency graph, task outcomes, cache events, test report và artifact checksum.
16. Chẩn đoán lỗi chỉ xuất hiện khi runner/cache nóng hoặc chỉ xuất hiện trên máy sạch.
17. Đặt tiêu chí cho phép/bác bỏ cache theo **độ tin cậy, an toàn và lợi ích thời gian**.
18. Viết báo cáo sự cố CI và bài test hồi quy sau khi sửa chính sách cache.

## 2. Case xuyên suốt: nâng Room làm pipeline báo xanh giả

Giả định module ứng dụng ghi chú có:

```text
Kotlin + Jetpack Compose
ViewModel + StateFlow
Room NoteEntity, NoteDao, OutboxDao
WorkManager SyncWorker
minSdk theo chính sách sản phẩm
CI kiểm unit tests, Lint, Android instrumentation
```

Một PR thay đổi:

- Thêm cột `syncRevision` vào `NoteEntity`.
- Thêm Room migration bảo toàn ghi chú cũ.
- Đổi phiên KSP/Room theo version catalog.
- Sửa `SyncWorker` để gửi revision mới.
- Thêm test A/n-42 và B/n-42 cùng noteId phải độc lập.

Có ba lỗi tiềm ẩn:

1. **Dependency mismatch:** runner dùng dependency động/metadata cache, kết quả resolution không nhất quán.
2. **Generated outputs cũ:** task tạo schema/mã nguồn khai báo input không đầy đủ, hoặc CI khôi phục cả build directory từ lần trước.
3. **Report cũ:** script CI upload XML/HTML nằm lại trong workspace rồi coi là test mới dù test task không chạy.

### Bằng chứng cần thu

```text
Commit: SHA của PR đang kiểm
Gradle: version từ wrapper
Toolchain: JDK/AGP/Kotlin/Compose/KSP/Room versions
Resolved dependencies: graph/lockfile của variant
Task outcomes: EXECUTED/UP-TO-DATE/FROM-CACHE/SKIPPED
Test report: sinh từ job nào, thời điểm nào, commit nào
APK/AAB: artifact hash/build provenance
Cold run: có cho kết quả đồng nhất không?
```

**Không xóa cache trước khi thu dấu vết nếu đang điều tra:** thao tác đó có thể khiến lỗi biến mất, làm mất cơ hội xác định cache key hoặc dependency không đúng.

## 3. Cache khác artifact và report như thế nào?

| Loại | Mục đích | Có thể dùng qua commit? | Được coi là bằng chứng pass? |
| --- | --- | --- | --- |
| Dependency cache | Giữ artifact/metadata đã resolve | Có, theo chính sách cache | **Không** |
| Gradle build cache | Tái dùng output task khi input hợp lệ | Có, theo fingerprint | **Không tự động** |
| Configuration cache | Tái dùng kết quả cấu hình Gradle | Có, khi inputs được theo dõi hợp lệ | **Không** |
| Kotlin/KSP incremental data | Hỗ trợ build tăng dần | Trong phạm vi build phù hợp | **Không** |
| Emulator snapshot | Rút ngắn boot/setup máy ảo | Có kiểm soát | **Không** |
| CI artifact (APK/AAB/XML) | Lưu đầu ra một run | Nên gắn run/SHA cụ thể | Có thể là **bằng chứng** nếu provenance đúng |
| Test summary | Diễn giải outcome tasks/tests | Phải gắn với run hiện tại | Chỉ khi xác minh task/report |
| Remote build cache | Chia sẻ outputs giữa runners tin cậy | Có, nếu cache key và write policy đúng | Không mặc định |

### Quy tắc

**Cache là dữ liệu hỗ trợ tái sử dụng; artifacts/reports là kết quả phải truy vết được về run cụ thể.** Không dùng CI cache làm kho phát hành APK mà không kiểm commit, signing và kiểm thử tương ứng.

## 4. Sơ đồ dữ liệu của một Android CI pipeline

```mermaid
flowchart TD
    SRC["Checkout commit SHA"] --> WRAP["Gradle Wrapper + JDK + SDK"]
    WRAP --> RES["Resolve dependencies"]
    DEP["Dependency cache"] --> RES
    RES --> CONF["Configure Gradle/AGP"]
    CC["Configuration cache"] --> CONF
    CONF --> TASK["Compile / KSP / test / lint"]
    BC["Task output build cache"] --> TASK
    TASK --> RESULT{"Tasks valid and checks pass?"}
    RESULT -- "Không" --> FAIL["Fail workflow + upload diagnostics"]
    RESULT -- "Có" --> REPORT["JUnit/Lint output, APK hash, run metadata"]
    REPORT --> ART["CI artifacts scoped by run/SHA"]
```

### Điểm kiểm soát

- Dependency resolution phải quyết định **đúng phiên** trước khi dùng output cache.
- Task outputs chỉ hợp lệ với **đầu vào đã được Gradle khai báo/được theo dõi**.
- Report được publish khi job hiện tại đã thu được từ các task và đường dẫn hợp lệ.
- Cache **không** tự thay quy trình test trên thiết bị thật/emulator.

## 5. Bốn lớp cache của Gradle dễ bị nhầm

### A. Dependency-resolution cache

Thường nằm trong Gradle User Home, ví dụ các vùng dưới `~/.gradle/caches`; chứa artifact và metadata phụ thuộc repository, version, timestamps, policies.

### B. Local task-output build cache

Giữ output của **cacheable tasks** để khôi phục khi task có fingerprint đầu vào trùng. Đây không phải một bản chụp tùy tiện toàn bộ thư mục `app/build`.

### C. Remote task-output build cache

Cho nhiều runners/máy dùng cùng output **nếu** task outputs có thể tái tạo chính xác từ đầu vào và hạ tầng cache đáng tin cậy.

### D. Configuration cache

Lưu kết quả của **giai đoạn configuration** để lần build sau bỏ qua phần cấu hình lặp; khác với cache bytecode hoặc dependency.

### Điều không nên làm

```text
"Để nhanh, restore toàn bộ:
  ~/.gradle
  app/build
  mọi file JUnit XML
rồi nếu file report tồn tại → PASS"
```

Cách này làm lẫn task outputs, report của run cũ, file sinh mã và kết quả build; nhiều thành phần **không có cache key an toàn** hoặc không nên được restore theo kiểu raw folder.

## 6. Bất biến “cache có thể xóa” của pipeline

Một chính sách cache tốt phải thỏa:

```text
BuildResult(source, dependencies, toolchain, env, fixtures)
  == BuildResult(with_any_valid_cache_or_without_cache)
```

Đây là **bất biến về ý nghĩa**, không có nghĩa byte output của mọi task luôn giống hệt nếu chứa timestamps/đường dẫn ngẫu nhiên. Với output cần reproducible, phải làm deterministic; với test ngẫu nhiên, phải có seed và quản lý biến động.

### Hệ quả thực hành

- Nếu cold build fail nhưng warm build xanh, **đừng chỉ tăng TTL cache**.
- Nếu runner A resolve khác runner B với cùng lockfile/config, phải điều tra nguồn repository/metadata.
- Nếu change `NoteEntity` nhưng KSP generated code không thay, kiểm task inputs/incremental KSP và build cache.
- Nếu job upload XML cũ, vấn đề nằm ở **report provenance**, không thể chữa chỉ bằng refresh dependencies.

## 7. Phân biệt lỗi do dependency và kết quả cũ

| Triệu chứng | Giả thuyết | Cần xác minh |
| --- | --- | --- |
| `Could not resolve ...` chỉ trên runner sạch | Artifact chưa khai báo đúng repo hoặc warm cache che thiếu repo | Repositories/lockfiles/network, cold run |
| Có API cũ dù version catalog đổi | Dependency graph/plugin/resolution cũ | `dependencyInsight`, locking, task inputs |
| KSP generated DAO sai schema mới | Incremental/generated output stale hoặc xử lý KSP lỗi | Clean controlled run, compiler/KSP logs |
| Tests XML PASS nhưng task test `SKIPPED` | Report cũ/logic gate sai | Timestamps, run ID, task outcome |
| `FROM-CACHE` và build pass | Cache hit hợp lệ **hoặc** custom task inputs thiếu | Fingerprint và task implementation |
| Cache miss dù không đổi code | Key quá rộng/unstable inputs | Cache debug/build scan |
| Different SHA but same APK file | Artifact mismatch hoặc thay đổi không ảnh hưởng binary | Hash + build metadata + provenance |
| Cold và warm đều fail | Lỗi code/dependency thật | Đọc nguyên nhân, không blame cache |

**Một cache hit không nhất thiết sai.** Điều cần kiểm là **nó có hợp lệ và có tương đương với chạy task từ đầu hay không**.

## 8. Ba dạng “xanh giả” trong CI

### 8.1 Dependency tồn tại chỉ vì runner từng tải

Gradle có artifact đã lưu trên runner, trong khi build scripts không khai báo repository còn chứa dependency đó. Offline/warm build dùng cache nhưng máy sạch không tải được.

### 8.2 Task output không khai báo đủ input

Một custom Gradle task sinh `BuildEnvironment.kt` dựa vào `API_BASE_URL` nhưng không khai báo biến môi trường ấy là `@Input`. Build cache có thể khôi phục file được sinh cho staging trong khi đang build production.

### 8.3 Report XML từ lần trước

Script ngoài Gradle chỉ kiểm:

```bash
test -f app/build/test-results/testDebugUnitTest/TEST-example.xml
```

File tồn tại **không chứng minh test vừa chạy, đúng revision và pass**.

### Cách bảo vệ

- Giải quyết đúng metadata/repository.
- Khai báo mọi input/output của task.
- Dùng kết quả exit code task/test runner trong job hiện tại.
- Upload reports như artifacts gắn với run sau khi task hoàn tất hoặc thất bại; không tự suy từ file tồn tại.

## 9. Gradle dependency cache chứa cả artifact và metadata

Cache resolution không chỉ là “file JAR ở đâu”.

Gradle cần xác định:

- Group/artifact/version, repository và metadata.
- Biến thể/attributes/capabilities.
- Transitive dependencies.
- POM/Gradle Module Metadata.
- Chuyển đổi artifact và dependency substitution nếu có.
- Chính sách TTL cho dynamic/changing modules.

### Ví dụ

```kotlin
dependencies {
    implementation("androidx.room:room-runtime:<room-version>")
    ksp("androidx.room:room-compiler:<room-version>")
}
```

`<room-version>` là **placeholder**; trong dự án hãy dùng version catalog/lockfile chứa phiên cố định. Nếu runtime và processor vô tình lệch phiên, warm cache không làm chúng tương thích một cách thần kỳ.

### Lời khuyên

Đọc **resolved dependency graph** thay vì chỉ nhìn một file JAR trong Gradle cache. Cùng tên thư viện có thể tồn tại nhiều phiên trong cache; Gradle chọn phiên theo graph/configuration/attributes.

## 10. Repository order và nguồn dependency phải rõ

Gradle có thể dùng Maven Central, Google Maven, repository nội bộ hoặc mirrors theo cấu hình.

### Ví dụ `settings.gradle.kts`

```kotlin
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(
        RepositoriesMode.FAIL_ON_PROJECT_REPOS
    )
    repositories {
        google()
        mavenCentral()
    }
}
```

### Vì sao cần quản lý?

- Ngăn module con bất ngờ thêm repository không được review.
- Giảm rủi ro cùng coordinates được phục vụ từ các nguồn khác nhau.
- Bảo đảm cold runner có cấu hình tải dependency đầy đủ.
- Cho phép cấu hình repository credentials ở môi trường an toàn theo chính sách.
- Dễ tái hiện resolution trên laptop và CI.

### Không nhầm

Thay thứ tự repositories **không phải lúc nào** cũng khiến cache key đổi theo cách bạn tưởng; Gradle còn ghi origin của module/metadata. Cần dùng `--refresh-dependencies` và/hoặc isolated Gradle User Home khi điều tra thay đổi nguồn.

## 11. Dynamic versions và changing modules là rủi ro tính tái lập

Ví dụ **nên tránh trong release CI**:

```kotlin
implementation("com.example:notes-core:1.+")
implementation("com.example:sync-sdk:latest.release")
```

Cùng commit có thể resolve phiên bản khác nếu metadata cache hết hạn hoặc repository xuất bản bản mới.

### Snapshot/changing dependency

Một build dùng module được đánh dấu changing/SNAPSHOT cũng có thể nhận nội dung khác dù coordinates giữ nguyên. Gradle có cache policy riêng cho dynamic/changing, nhưng policy đó **không biến nội dung mutable thành immutable**.

### Ưu tiên

- Dùng phiên **fixed** từ version catalog.
- Lock graph nơi cần deterministic CI.
- Với snapshot nội bộ, gắn commit hash/build immutable hoặc chính sách cập nhật rõ ràng.
- Định kỳ cập nhật dependencies bằng PR có review/test, không “lén” resolve latest mỗi lần.
- Nếu vẫn phải dùng changing module, ghi origin/checksum/datetime và test cold-path; đừng xem warm cache là bằng chứng phiên đang mới nhất.

## 12. Dependency locking: cố định graph đã resolve

Gradle hỗ trợ **dependency locking** để lưu các phiên bản được resolve, kiểm soát thay đổi graph trong build tiếp theo.

### Khái niệm

```text
Source commit X
  + lockfiles của X
  + repositories/configurations
  → dependency versions đã chốt
```

Khi nâng Room/Compose, PR phải cập nhật lockfiles có chủ đích rồi CI review diff.

### Skeleton cấu hình

```kotlin
// Trong một cấu hình Gradle phù hợp:
dependencyLocking {
    lockAllConfigurations()
}
```

Một số plugin/configurations có cơ chế resolution riêng hoặc được tạo động; cần kiểm lock behavior của variant Android thật và cách generate lockfiles theo phiên Gradle.

### Đừng nhầm với verification

**Locking chốt version**, nhưng không tự bảo đảm nội dung artifact đáng tin. Nếu artifact cùng coordinates bị thay hoặc repository bị xâm nhập, cần **dependency verification**/repository trust để kiểm integrity.

## 13. Dependency verification kiểm tính toàn vẹn

Gradle có cơ chế **dependency verification metadata**, thường lưu trong `gradle/verification-metadata.xml`, để xác minh checksum/chữ ký theo chính sách.

### Lợi ích

- Chặn artifact bị thay ngoài dự kiến.
- Tăng khả năng tái lập giữa runner và máy dev.
- Phát hiện một số tình huống dependency compromise/cache poisoning.
- Khi dependency mới vào graph, thay đổi verification metadata trở thành việc cần review.

### Cẩn thận

- Không tự bỏ verification khi cache miss hoặc mạng lỗi.
- Không thêm checksum “cho pass” mà không xác minh nguồn/phê duyệt.
- Verification không thay việc khóa version, không thay SBOM/vulnerability review.
- Không lưu secret ký release vào cache để “dễ verify”.
- Các lệnh bootstrap/update verification cần thực hiện trên môi trường/trust phù hợp và review diff.

## 14. Gradle Wrapper là một phần của chain of trust

CI Android nên chạy qua **Gradle Wrapper của repository**:

```bash
./gradlew --version
./gradlew :app:testDebugUnitTest
```

Trên Windows: `gradlew.bat`. Wrapper phân phối phiên Gradle đã khai báo trong repository; không dùng Gradle cài sẵn không rõ phiên rồi nói là build cùng toolchain.

### Kiểm tính đúng

- Review `gradle-wrapper.properties` khi thay Gradle version.
- Cân nhắc `distributionSha256Sum` để xác minh distribution zip theo chính sách.
- Pin JDK major version tương thích AGP.
- Pin AGP/Kotlin/Compose Compiler/KSP/Room theo version catalog và kiểm matrix compatibility.
- Không tự tăng Gradle/JDK/SDK bằng cache restore.
- Review thay đổi wrapper JAR/script trong PR thay vì cho nguồn không tin cậy tùy ý chạy.

## 15. Các mảnh toolchain cùng tạo ra build hiện hành

Một binary Android phụ thuộc vào nhiều yếu tố hơn `app/src`:

| Đầu vào | Ví dụ thay đổi | Hệ quả |
| --- | --- | --- |
| Gradle Wrapper | 8.x → phiên khác | Cấu hình/cache compatibility |
| JDK | 17 → 21 nếu toolchain hỗ trợ | Compiler/runtime/task behavior |
| AGP | Nâng plugin | D8/R8/manifest/build tasks |
| Kotlin | Compiler/plugin | Bytecode, metadata, Compose codegen |
| Compose Compiler | Compiler plugin config | Skipping/recomposition output |
| Compose BOM | Version UI libraries | Runtime/test APIs |
| KSP | Processor API/runtime | Generated sources |
| Room | Schema/DAO/compiler | Migration/entity code |
| Android SDK/build tools | compileSdk/packaging | Manifest, resources, bytecode |
| Build variant | debug/staging/release | Flavors, flags, resource values |
| Environment | API endpoint, locale, file path | Có thể ảnh hưởng generated outputs |

### Không giải quyết bằng “cache key chỉ là SHA của src”

Gradle task cache key từ inputs/actions/task implementation, nhưng custom tasks, CI manual caches và scripts ngoài Gradle có thể thiếu các chiều trên. **Đảm bảo inputs được theo dõi đúng** quan trọng hơn key dài.

## 16. Task-output build cache là cache theo công việc

Gradle có thể khôi phục output của một **cacheable task** từ local/remote cache nếu input fingerprint khớp. Điều này khác với:

- Phát hiện output hiện tại đã **UP-TO-DATE** mà không cần chạy.
- Incremental compilation trên workspace.
- Dependency artifact đã lưu trong user home.
- Configuration cache phục hồi graph configuration.

### Ví dụ kết quả task

```text
> Task :app:compileDebugKotlin FROM-CACHE
> Task :app:mergeDebugResources UP-TO-DATE
> Task :app:testDebugUnitTest EXECUTED
BUILD SUCCESSFUL
```

Những dòng này là **minh họa**; log Gradle thật có thể hiển thị chỉ tên task khi thực thi bình thường, không nhất thiết literal `EXECUTED`. Quan trọng là **biết task nào làm gì, vì sao skip và đầu ra nào được dùng**.

### Kết luận đúng

`FROM-CACHE` có thể là hợp lệ nếu task đầy đủ inputs và implementation cache-safe. Không nên xóa mọi cache chỉ vì thấy dòng đó; kiểm đầu ra liên quan đã phản ánh thay đổi code/schema chưa.

## 17. Đọc task outcomes chính xác

| Outcome | Ý nghĩa thường gặp | Điều không tự chứng minh |
| --- | --- | --- |
| `UP-TO-DATE` | Inputs/outputs phù hợp trạng thái hiện tại | Task vừa chạy |
| `FROM-CACHE` | Output khôi phục từ task cache | Task vừa chạy trên runner này |
| `NO-SOURCE` | Task không có source được xem xét | Test đã thực thi |
| `SKIPPED` | Task không thực hiện theo điều kiện/rule | Build đã kiểm toàn bộ |
| `FAILED` | Task không hoàn thành | Những task khác chắc chắn thất bại |
| Không có nhãn đặc biệt | Có thể task đã chạy bình thường | Mọi assertions của test pass nếu không xem report |

### Ví dụ sai

```text
"Task :app:testDebugUnitTest SKIPPED; upload old XML.
Pipeline GREEN → all tests passed."
```

Cách đúng là gate trên exit code/test runner và **đối chiếu report mới với task/run**, không tính `SKIPPED` như pass khi test đó bắt buộc.

## 18. Vì sao task input/output declarations rất quan trọng?

Gradle chỉ có thể quyết định cache đúng trên thông tin nó biết:

```text
Task result = f(declared inputs, implementation, environment modeled)
```

Một task đọc file hoặc biến môi trường **không khai báo** có thể cache sai.

### Ví dụ anti-pattern

```kotlin
tasks.register("generateEnvironment") {
    val output = layout.buildDirectory.file(
        "generated/config/BuildEnvironment.kt"
    )

    outputs.file(output)

    doLast {
        val endpoint =
            System.getenv("API_BASE_URL") ?: "https://example.invalid"
        output.get().asFile.apply {
            parentFile.mkdirs()
            writeText(
                """object BuildEnvironment { const val endpoint = "$endpoint" }"""
            )
        }
    }
}
```

Ở đây task chưa khai báo `API_BASE_URL` là input, và `tasks.register` mặc định **không tự động biến task thành cacheable**. Dù task output cache không bật, up-to-date checking vẫn có thể bỏ chạy khi Gradle cho rằng outputs còn hợp lệ. Nếu về sau developer đánh dấu task cacheable mà vẫn thiếu input, lỗi sẽ nghiêm trọng hơn.

### Cách sửa khái niệm

- Khai báo `inputs.property("apiBaseUrl", ...)` hoặc `@Input` trên task class.
- Khai báo `outputs.file`/`@OutputFile`.
- Đưa config thành convention/Gradle property thay vì đọc môi trường tùy tiện trong `doLast`.
- Không đưa secret thật vào generated source/build cache.
- Test đổi endpoint/staging/release với cùng workspace để chắc chắn output đổi đúng.

## 19. Viết custom task có input/output được khai báo

Một task tạo **nhãn công khai, không chứa secret** nên khai báo những gì nó đọc và tạo. Mẫu sau đặt trong một Gradle Kotlin DSL phù hợp:

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class GeneratePublicBuildLabel : DefaultTask() {
    @get:Input
    abstract val publicLabel: Property<String>

    @get:OutputFile
    abstract val targetFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val target = targetFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(
            "publicBuildLabel=${publicLabel.get()}\n"
        )
    }
}

tasks.register<GeneratePublicBuildLabel>(
    "generatePublicBuildLabel"
) {
    publicLabel.set(
        providers.gradleProperty("publicBuildLabel")
            .orElse("development")
    )
    targetFile.set(
        layout.buildDirectory.file(
            "generated/public-build-label/label.txt"
        )
    )
}
```

### Lợi ích

- `publicLabel` là `@Input`, đổi property làm task cần tính lại.
- `targetFile` là `@OutputFile`, Gradle theo dõi output.
- `@CacheableTask` chỉ áp dụng khi output **deterministic và an toàn để tái sử dụng**.
- Tránh đọc `System.currentTimeMillis()`/biến môi trường không khai báo trong action.
- Không sinh file chứa token, key hay mật khẩu vào build cache.

### Đường lỗi vẫn có thể xuất hiện

Nếu task đọc thêm một file `notes-config.json` nhưng quên `@InputFile`, cache fingerprint vẫn thiếu. Đừng coi thêm `@CacheableTask` là “Gradle tự hiểu mọi dependency”; phải audit **mọi nguồn ảnh hưởng kết quả**.

## 20. Kiểm custom task bằng thí nghiệm thay đầu vào

Ví dụ:

```bash
./gradlew generatePublicBuildLabel -PpublicBuildLabel=staging
./gradlew generatePublicBuildLabel -PpublicBuildLabel=production
```

Sau mỗi lần chạy, kiểm nội dung output:

```text
generated/.../label.txt
  publicBuildLabel=staging

generated/.../label.txt
  publicBuildLabel=production
```

### Test mạnh hơn

1. Chạy lần đầu trên workspace/test directory sạch.
2. Chạy cùng input lần hai; kiểm outcome hợp lệ `UP-TO-DATE` hoặc `FROM-CACHE`.
3. Đổi `publicBuildLabel`; output phải đổi.
4. Xóa đúng output rồi chạy cùng input; Gradle có thể restore cache hợp lệ.
5. Chạy `--rerun-tasks --no-build-cache` để so kết quả tự tính với kết quả đã restore.
6. Với remote cache, so checksum output (đối với file deterministic) giữa runner A/B.

Chỉ kiểm “task SUCCESSFUL” chưa chứng minh input tracking đúng. **Output phải chứa đúng cấu hình của build hiện tại**.

## 21. Configuration cache không phải build cache

Gradle configuration cache tối ưu **giai đoạn cấu hình project/task graph**, không phải bytecode/classes hay JAR.

Ví dụ chạy thử:

```bash
./gradlew help --configuration-cache
./gradlew help --configuration-cache

# So đường không dùng configuration cache:
./gradlew help --no-configuration-cache
```

Tùy Gradle/AGP/plugin version, task graph và các plugin có thể không tương thích hoặc cần migration. Đọc report của Gradle thay vì bỏ qua warning.

### Đầu vào configuration

- Build scripts, settings, version catalogs, plugin versions.
- Gradle properties/providers và một số environment/system inputs mà Gradle theo dõi.
- Cấu hình task/variants được chọn.
- Custom plugin/task logic.

**Không kết luận rằng mọi lần dùng `System.getenv` đều bị Gradle bỏ qua:** các phiên Gradle có cơ chế theo dõi một số configuration inputs. Nhưng đọc environment tại sai thời điểm hay lưu state không được hỗ trợ vẫn là nguồn lỗi; dùng Provider APIs và tuân contract configuration cache của plugin.

## 22. Configuration cache và thông tin nhạy cảm

Configuration cache có thể serialize trạng thái cấu hình Gradle/plugin, trong đó có dữ liệu mà một task/config vô tình giữ lại. Dù Gradle có các biện pháp bảo vệ, bạn vẫn phải:

- Không in token/keystore password vào logs.
- Không serialize credentials dưới dạng fields không cần thiết trong custom tasks.
- Dùng Gradle Provider APIs phù hợp và secret injection theo CI policy.
- Không upload/chia sẻ thô thư mục configuration cache ngoài vùng trust.
- Không dùng một cache snapshot cấu hình production cho công việc từ PR không tin cậy.
- Khi nghi lộ secret, **thu hồi/rotate secret**; xóa cache đơn thuần không đủ.

### Kết luận

Tốc độ configuration không đáng để đổi lấy rủi ro rò signing keys, tokens hoặc sai build environment.

## 23. KSP và Room: đừng cache raw generated sources thủ công

Khi sửa `NoteEntity` hoặc `@Dao`, KSP sinh hoặc hỗ trợ sinh mã Room phù hợp schema.

```text
NoteEntity.kt / NoteDao.kt
  └─ KSP processor Room
       ├─ generated Kotlin/Java sources
       ├─ schema metadata/output khi cấu hình
       └─ inputs vào compile task
```

### Anti-pattern CI

```text
restore app/build/generated/ksp/
skip KSP nếu thư mục đã tồn tại
compile từ files cũ
```

File tồn tại không chứng minh KSP đã kiểm schema hiện hành. Để Gradle/KSP quản lý incremental inputs và cache của task đúng contract; **không tự thêm cache folder build/generated nếu không hiểu invalidation**.

### Kiểm đúng

- Thay entity/DAO làm task liên quan nhận diện input change.
- Migration/schema export được validate.
- Không merge file generated từ variant không tương ứng.
- Unit/instrumentation tests kiểm dữ liệu cũ và mới.
- Khi nghi bug incremental KSP, chạy controlled cold build rồi báo bug có version/trace, không xóa hàng loạt cache trên mọi PR để che nguyên nhân.

## 24. Room schema là artifact nguồn cần review

Trong app ghi chú offline-first, migration sai có thể **mất bản nháp chưa đồng bộ**.

### Chiến lược

1. Cấu hình Room schema export theo setup plugin/processor tương ứng.
2. Đưa schema JSON do Room export vào version control nếu chính sách dự án yêu cầu.
3. PR sửa entity phải cập nhật schema/migration tương ứng.
4. CI chạy migration test với **schema cũ thực** và **data fixture cũ**.
5. Không dùng `fallbackToDestructiveMigration()` để làm test upgrade pass.
6. Không coi generated schema từ runner cache cũ là bản mới.

### Trường hợp flavors

Nếu app dùng nhiều variant có schema khác nhau, cấu hình schema path/variant đúng theo hỗ trợ Room plugin. Đừng để output của `demoDebug` bị dùng cho `productionRelease` chỉ vì tên file schema giống.

## 25. Kotlin/Compose Compiler đổi thì task outputs phải được xét lại

Nâng Kotlin, Compose Compiler plugin hoặc Compose BOM có thể làm:

- Codegen khác.
- Runtime stability/skipping behavior khác.
- Test APIs thay đổi.
- Dependency graph khác.
- Incremental compiler caches có thể bị vô hiệu một phần theo plugin version.

Không viết cache key tùy tiện chỉ dựa vào `hashFiles('app/src/**')` rồi bỏ `libs.versions.toml`, `build.gradle.kts`, `settings.gradle.kts`, wrapper và compiler options.

### Build correctness

Một APK compile thành công với compiler mới vẫn cần **Compose UI tests** về editing/Back/IME, và **Room tests** nếu phiên thư viện data layer thay đổi. Cache hit không nói gì về test coverage.

## 26. Android manifest, resources và R8 cũng là inputs

Những thay đổi không nằm trong `src/main/java` vẫn quan trọng:

- `AndroidManifest.xml`, merged manifest và permission declarations.
- Resource qualifiers `values-vi`, theme, drawables, adaptive layouts.
- Gradle product flavors, applicationIdSuffix.
- BuildConfig/resValue/public environment config.
- ProGuard/R8 keep rules.
- Native libraries/ABI split và packaging options.
- Version catalog và plugin DSL.

### Ví dụ lỗi

Một cache thủ công dùng key là hash Kotlin sources. PR đổi `POST_NOTIFICATIONS` trong manifest, cache restore APK cũ và CI upload lại. Đây là **cache key thiếu input**; không thể chứng minh behavior quyền mới bằng APK đó.

## 27. Test tasks và kết quả đã cache

Trong Gradle, một test task có thể được đánh giá `UP-TO-DATE` hoặc trong điều kiện phù hợp nhận output từ cache, tùy cacheability, inputs và setup.

### Rủi ro

- CI tuyên bố “đã chạy test trên commit này” dù thực tế reuse output.
- Test phụ thuộc thời gian/network/secret ngoại sinh không được khai báo đầy đủ.
- Cache test result đến từ môi trường khác nhưng test cần kiểm tương thích OS/device.
- Script đọc XML cũ khi test task bị skip/không tồn tại ở variant hiện tại.

### Chính sách

- Unit tests thuần deterministic có thể tận dụng cơ chế cache hợp lệ **nếu** tất cả inputs được theo dõi và release policy cho phép.
- Test về network thật, backend health, thiết bị Android và hệ thống quyền thường **phải được chạy trên môi trường đích**, không thay bằng cached result.
- Ghi outcome rõ: `PASS (executed)` khác `REUSED VALID OUTPUT` theo policy.
- Critical tests có thể được buộc chạy bằng job/cấu hình cụ thể, nhưng phải hiểu chi phí.

## 28. Instrumentation/Compose tests không phải một tập XML có thể copy

App dùng AndroidJUnit4/Compose UI test sẽ tương tác với:

- Emulator/thiết bị vật lý, Android API và OEM image.
- Runtime permissions, app data, locale, IME.
- Activity lifecycle/process recreation.
- Room file-backed database.
- WorkManager OS scheduling.
- Notification/system UI.
- Cấu hình màn hình/đồ họa.

### Không cache “kết quả UI test” như đầu vào pass

Nếu hôm qua API 33 emulator pass, hôm nay PR sửa BackHandler, phải **chạy lại** test liên quan để quan sát behavior mới. Có thể cache **emulator system image downloads** hoặc snapshot đã kiểm soát để tăng tốc boot, nhưng **không restore report PASS** để thay việc thực thi.

### Clean test state

- Xóa/seed app test data theo kịch bản.
- Tránh chạy nối tiếp các test dựa vào dữ liệu test trước.
- Không reuse account thật/URI nhạy cảm.
- Đảm bảo emulator snapshot không chứa credential sản phẩm.
- Test report gắn API/image profile và commit.

## 29. Emulator snapshot: tăng tốc máy ảo, không tăng bằng chứng

Một snapshot đã boot sẵn có thể giúp CI tránh khởi động máy ảo từ đầu. Nhưng snapshot cũng có thể chứa:

- App version cũ.
- Room data/test account cũ.
- Runtime permission cũ.
- Background WorkManager jobs còn queue.
- Clock/locale/time zone không như fixture.
- System image/SDK chưa đúng profile đang cần.

### Chính sách tốt

- Snapshot chỉ là **môi trường nền** được xác định rõ image/API/ABI.
- Sau restore, cài **APK và test APK của commit hiện tại**.
- Reset/seed app state, permission/locale trước mỗi case.
- Không dựa vào một kết quả test đã chạy trong snapshot.
- Khi update emulator/system image/tooling, invalid snapshot hoặc rebuild theo chính sách.

## 30. Phân biệt CI cache, CI artifacts và package phát hành

```text
Cache:
  download artifacts / task outputs
  → có thể bị evict/restore theo key
  → không phải bằng chứng phát hành

Run artifacts:
  JUnit XML, Lint HTML, APK test, screenshots
  → gắn workflow run/attempt + commit SHA
  → dùng để audit một run

Release artifacts:
  AAB/APK signed, SBOM/provenance/checksum
  → có policy signing và approval riêng
  → được phát hành theo đúng source revision
```

### Quy tắc sống còn

**Không publish AAB chỉ vì tìm thấy một file `app-release.aab` trong workspace cache.** File phải được tạo/khôi phục theo build pipeline có provenance đúng, ký bằng key được quản lý và qua release gates.

## 31. GitHub Actions: ví dụ CI Android cache rõ ràng

Ví dụ workflow sau dùng Gradle Wrapper và **`gradle/actions/setup-gradle` để quản lý Gradle User Home cache**, không thêm `actions/cache` đè lên cùng folder.

```yaml
name: Android CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout current commit
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Set up Gradle and cache
        uses: gradle/actions/setup-gradle@v4
        with:
          cache-read-only: ${{ github.ref != 'refs/heads/main' }}

      - name: Verify Gradle Wrapper
        uses: gradle/actions/wrapper-validation@v4

      - name: Unit tests and lint
        run: |
          ./gradlew --no-daemon --stacktrace --build-cache \
            :app:testDebugUnitTest :app:lintDebug

      - name: Archive current-run reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: reports-${{ github.run_id }}-${{ github.run_attempt }}
          if-no-files-found: warn
          path: |
            app/build/test-results/testDebugUnitTest/**
            app/build/reports/tests/testDebugUnitTest/**
            app/build/reports/lint-results-debug.*
```

### Giới hạn của ví dụ

- **JDK 17** là ví dụ, phải phù hợp AGP/Gradle thực.
- Các action `@v4` là ký hiệu major version minh họa; khi đưa vào production, xác minh version hiện hành và **pin commit SHA** theo threat model của tổ chức.
- Tasks `testDebugUnitTest`/`lintDebug` tồn tại với variant debug thông thường, nhưng flavors/modules khác có tên khác.
- Runner cần Android SDK/các packages đúng; setup/installation phụ thuộc project và runner image. **Workflow này chưa bảo đảm instrumentation tests hoặc release build đã được chạy.**
- `if: always()` cho phép upload diagnostics kể cả khi test fail; **nó không chuyển failure thành success**.
- `if-no-files-found: warn` chỉ cảnh báo khi file không có; nếu test report là release gate, cần kiểm rõ report/execution theo chính sách.

## 32. Vì sao không cache Gradle hai lần trong một job?

Không nên kết hợp một cách mặc định:

```yaml
# Ví dụ anti-pattern:
- uses: actions/setup-java@v4
  with:
    distribution: temurin
    java-version: "17"
    cache: gradle

- uses: gradle/actions/setup-gradle@v4

- uses: actions/cache@v4
  with:
    path: ~/.gradle
    key: homemade-gradle
```

Ba lớp có thể cùng quản lý Gradle User Home; rủi ro gồm:

- Cache restore/write chồng nhau.
- Key/invalidation policy không nhất quán.
- Không biết cache nào phục hồi output thật.
- Tốc độ/nén network lãng phí.
- Dễ làm lưu folder không an toàn như daemon state/credentials.

### Đường đề xuất

Dùng một cơ chế chính (thường **`gradle/actions/setup-gradle`**) cho Gradle cache; chỉ thêm custom caches cho công cụ/thư mục **khác** có nhu cầu và invalidation đã được định nghĩa. Đọc các flags/cache cleanup của action chính thức trước khi tự viết file globs.

## 33. Trust boundary: PR không tin cậy được đọc/ghi gì?

Một PR từ fork có thể sửa build script để chạy mã trong CI. Do vậy:

- Không cung cấp signing keys, Play publishing tokens hoặc production credentials cho PR workflow.
- Không cho PR không tin cậy **ghi remote build cache dùng bởi protected main/release**.
- Mặc định CI code review kiểm quyền `GITHUB_TOKEN` và permissions tối thiểu.
- Dùng read-only cache cho job PR khi phù hợp; chỉ trusted branch tạo entries chia sẻ.
- Không dùng `pull_request_target` để checkout/execute mã PR không tin cậy với quyền/secrets của base repo.
- Không tin cached report/APK từ PR là input cho workflow phát hành.

### Cache poisoning là gì?

Khi một actor có thể ghi output/metadata độc hại vào cache mà job tin cậy phục hồi, pipeline có thể dùng lại nội dung không được phép. Hạn chế người ghi, kiểm provenance/verification và không chia sẻ caches giữa các trust domains quá rộng.

## 34. Remote build cache: ai được quyền ghi?

Một remote cache có thể hữu ích cho monorepo Android nhiều runners nhưng cần chính sách:

| Nguồn job | Remote cache read | Remote cache write | Vì sao |
| --- | --- | --- | --- |
| Main protected, code reviewed | Cho phép | Có thể cho phép | Producer đáng tin |
| Release trusted | Cho phép | Theo policy | Build release cần kiểm provenance |
| Internal PR chưa merge | Có thể | Thường hạn chế | Chưa được review |
| Fork/untrusted PR | Chỉ cache được cho phép, cân nhắc scope | **Không** vào shared trusted cache | Chống poisoning |
| Local developer | Tùy môi trường | Hạn chế nếu không được tin cậy | Tránh đưa output không xác minh |

### Đừng suy từ cache hit “cache đáng tin”

Task key đúng và server cache đáng tin là **hai điều kiện khác nhau**. Một remote cache bị cho phép ghi bừa bãi có thể phục vụ nội dung sai/độc hại ngay khi key trùng.

## 35. Secrets, `local.properties` và caches

Tránh lưu vào Gradle/CI cache:

- Google Play service account JSON.
- Android signing keystore và store/key passwords.
- Production auth tokens, session cookies, API secrets.
- Máy người dùng/test account mật khẩu.
- `local.properties` nếu chứa đường dẫn nội bộ/credential.
- Report/log chứa body ghi chú cá nhân hoặc customer data.
- Firebase/analytics config có nội dung bí mật theo chính sách sản phẩm.

### Phân biệt public config và secret

Một string resource public hoặc URL endpoint công khai thường không phải secret. Nhưng **token có quyền write/publish** phải được cấp đúng thời điểm cho job tin cậy, không ghi thành file rồi cache lại.

### Nếu nghi cache đã lộ dữ liệu

Vô hiệu/evict cache và **rotate secret**, audit jobs/logs và permissions. Chỉ đổi cache key không thu hồi được secret đã bị sao chép.

## 36. Không để key quá rộng hoặc quá hẹp

Nếu tổ chức cần cache thủ công **khác Gradle User Home**, key cần phản ánh identity:

```text
cache kind
OS / architecture
tool version
dependency lock/checksums
target SDK/image version khi liên quan
trust scope (branch/repository)
```

### Key quá rộng

```text
android-cache
```

Có thể trộn Windows/Linux, AGP/Kotlin khác, caches từ nhiều trust domains.

### Key quá hẹp

```text
gradle-<commit SHA>
```

Gần như mỗi commit đều miss, không tận dụng sharing giữa commits dù dependencies không đổi.

### Điều quan trọng

Gradle task build cache đã tự tính fingerprint cho tasks. Đừng cố mô phỏng nó bằng một chuỗi GitHub cache key thiếu inputs rồi restore raw `app/build`. CI cache key chỉ tổ chức **container caches**; chính Gradle phải quyết định output nào hợp lệ.

## 37. Cùng tọa độ dependency nhưng bytes khác nhau

Giả sử tổ chức publish `com.company:sync-core:1.4.0` rồi **ghi đè** artifact cùng version.

Rủi ro:

- Runner có bản cũ trong cache.
- Runner sạch tải bản mới.
- Cùng source/lockfile vẫn có kết quả khác.
- Cache hit gây cảm giác “build luôn xanh”.

### Cách đúng

- Publish immutable versions; không overwrite release coordinates.
- Dùng dependency verification/checksum.
- Với snapshot/changing, chính sách refresh/TTL rõ và tránh làm baseline release.
- Tách cache metadata khỏi artifact bytes khi điều tra.
- So resolved graph **và artifact checksum**, không chỉ version string.
- Nếu artifact đã được thay không hợp lệ, dừng release/điều tra supply chain.

## 38. Quản lý cache không được thay đổi nhiệm vụ của CI

CI có thể có nhiều mục tiêu:

- **Fast PR feedback:** ưu tiên speed với cache hợp lệ.
- **Correctness gate:** compile/unit/Lint/migration test với dependencies đã khóa.
- **Compatibility:** instrumentation trên nhiều API/device profiles.
- **Release build:** dependency verification, provenance, artifact signing.
- **Periodic reproducibility:** cold install/resolve/build từ môi trường độc lập.

Không cố nhét tất cả vào một job chạy cực chậm rồi tắt cache toàn bộ, và cũng không biến một smoke job warm-cache thành bằng chứng thay cho release gate đầy đủ.

## 39. Năm lệnh Gradle thường bị dùng sai

| Cờ / lệnh | Tác dụng chính | Không tự làm |
| --- | --- | --- |
| `--refresh-dependencies` | Yêu cầu kiểm tra lại trạng thái dependency resolution/cache metadata | Không bắt buộc tải lại mọi artifact có checksum/nội dung không đổi |
| `--rerun-tasks` | Bỏ qua up-to-date checks để buộc các tasks được chọn chạy lại | Không xóa dependency cache |
| `--no-build-cache` | Không dùng Gradle task-output build cache cho invocation | Không tự vô hiệu `UP-TO-DATE` |
| `--no-configuration-cache` | Không dùng configuration cache trong invocation | Không xóa dependency/build cache |
| `--offline` | Chỉ resolve dependency từ thông tin/artifacts local khả dụng | Không kiểm được repository hiện tại đang có dependency |

### Các tổ hợp có ý nghĩa

```bash
# Điều tra dependency resolution:
./gradlew :app:dependencies \
  --configuration debugRuntimeClasspath \
  --refresh-dependencies

# Buộc task thực thi lại, không dùng task build cache:
./gradlew :app:testDebugUnitTest \
  --rerun-tasks --no-build-cache

# Tách thêm configuration cache:
./gradlew :app:assembleDebug \
  --rerun-tasks --no-build-cache \
  --no-configuration-cache
```

**Các cờ là công cụ điều tra**, không phải “bật toàn bộ mọi lúc để chắc chắn”. Việc bật `--refresh-dependencies` mọi PR có thể tốn request/metadata và làm pipeline phụ thuộc network nhiều hơn.

## 40. Cold-path verification: chạy bằng Gradle User Home mới

Một runner thật sự mới/isolated Gradle User Home có giá trị vì nó không thể dựa vào artifact/metadata đã được tải trong home cũ.

### Ví dụ Bash trên máy CI được phép

```bash
# Chỉ minh họa trong Linux/macOS CI:
fresh_home="$(mktemp -d)"

GRADLE_USER_HOME="$fresh_home" \
  ./gradlew --no-daemon \
  --no-build-cache \
  --no-configuration-cache \
  --rerun-tasks \
  :app:assembleDebug :app:testDebugUnitTest
```

### Cần hiểu giới hạn

- Đây là **Gradle User Home mới**, không nhất thiết làm sạch mọi external cache như OS package cache, Android SDK images, proxy repository hay caches của daemon khác.
- Nếu repository có build outputs cũ ở workspace, `--rerun-tasks` giúp buộc task paths được gọi chạy lại; test có thể vẫn phụ thuộc dữ liệu ngoại sinh không kiểm soát.
- Để kiểm thật sự “cold checkout”, tạo **workspace/checkout mới** hoặc runner ephemeral theo policy.
- Nếu Gradle wrapper cần tải distribution và CI không có mạng, cold test có thể fail do **môi trường**, cần phân loại nguyên nhân.
- Không chạy lệnh xóa `~/.gradle` trên máy người dùng như quy trình mặc định.
- `fresh_home` là biến test shell, không cấu hình dùng chung cho toàn tổ chức mà không biết disk cleanup/retention.

### Mục đích

Nếu job bình thường xanh và cold job fail vì thiếu repository/lock mismatch, **pipeline có vấn đề** dù đa số PR xanh.

## 41. `--refresh-dependencies` không phải nút “xóa mọi thứ”

Gradle refresh kiểm lại resolution và trạng thái dependency cache theo cơ chế của nó; khi server trả metadata/checksum cho thấy artifact không đổi, Gradle có thể **tái dùng artifact đã lưu** thay vì tải lại bytes.

### Đặt đúng câu hỏi

- Dependency dynamic có phiên bản mới không?
- Changing module content trên repository có khác không?
- Metadata/repository origin có thay không?
- Có vấn đề network/proxy/auth không?
- Đã resolve sai version ngay từ build script/lockfile chưa?

### Những điều refresh **không sửa**

- Custom task thiếu input.
- `app/build` chứa test XML cũ được script đọc sai.
- Sai code trong Room migration.
- Test bị đánh dấu `SKIPPED` hoặc job không thực thi task.
- Gradle `--offline` trên runner không có artifact cần thiết.
- Token hoặc keystore từng bị rò trong cache.

**Không dùng refresh làm cách chữa tổng quát thay cho chẩn đoán.**

## 42. `--rerun-tasks --no-build-cache` để kiểm output

Khi nghi output của compile/KSP task bị stale, một thí nghiệm hợp lý là:

```bash
./gradlew :app:assembleDebug \
  --rerun-tasks --no-build-cache \
  --no-configuration-cache \
  --stacktrace --info
```

Sau đó so:

- Task outcomes và các KSP/compile tasks đã chạy.
- APK file/manifest của build variant.
- Room schema/generated code/DAO test.
- Nếu có deterministic files, checksum outputs.

### Hai lỗi suy luận

1. `--no-build-cache` riêng **không buộc task UP-TO-DATE chạy lại**.
2. `clean` không xóa Gradle User Home dependency cache, và build sau `clean` vẫn có thể lấy output từ task build cache nếu được bật.

**Đặt phép thử đúng lớp cache mà bạn đang nghi.**

## 43. `--offline` chỉ xác nhận cache local có đủ hay không

```bash
./gradlew --offline :app:assembleDebug
```

Nếu pass, điều đó chứng minh các dependencies/config cần thiết có thể được resolve **từ local cache hiện tại**. Nó **không chứng minh** repository online vẫn giữ phiên này, artifact không bị thu hồi, dependency metadata đang mới nhất hay cold runner tải được.

Nếu fail vì một dependency chưa có sẵn, đó có thể là hành vi đúng của `--offline` chứ không phải dependency bị khai báo sai.

### Hai ý nghĩa “offline” phải tách

- **Gradle `--offline`:** build tool không tiếp cận repositories để resolve thiếu.
- **Ứng dụng ghi chú offline-first:** người dùng không có mạng, Room + outbox lưu thay đổi, WorkManager chờ điều kiện sync.

Một test ứng dụng offline-first không cần mặc định Gradle chạy `--offline`; đừng để nhầm hai khái niệm khiến CI trở nên khó hiểu.

## 44. Cold vs warm: so cùng commit và môi trường

Một bảng so sánh ví dụ:

| Điều kiện | Input cố định | Thay đổi | Kết quả cần ghi |
| --- | --- | --- | --- |
| Cold checkout, empty GRADLE_USER_HOME | SHA X, JDK/SDK cố định | Không có cache | Resolve và compile từ đầu |
| Warm local cache | SHA X | Dependency cache nóng | Resolution/download time |
| Warm task build cache | SHA X | Có output hợp lệ | `FROM-CACHE`, build time |
| Configuration cache enabled | SHA X | Reused configuration | Config time, compatibility |
| Different source SHA Y | Y đổi NoteEntity | Inputs mới | KSP/compile invalidation đúng |
| Different toolchain | SHA X nhưng Kotlin/AGP đổi | Plugin input | Không phục hồi output không tương thích |

### Không so chéo

Nếu cold test trên API 30 và warm test trên API 35, **test correctness theo OS** có thể khác. Cần khóa cùng môi trường khi kết luận cache có làm sai binary/task outcome.

## 45. Ma trận invalidation chủ động

| Thay đổi | Cache có thể còn dùng an toàn? | Phải xác minh |
| --- | --- | --- |
| Kotlin file trong `:app` | Dependency downloads có thể vẫn dùng | Compile/KSP task nhận input mới |
| Room Entity/DAO | Artifact libraries có thể tái dùng | Generated sources/schema/migration tests mới |
| `libs.versions.toml` đổi Room | Artifact cũ vẫn tồn tại trong cache | Resolved version mới và dependency verification |
| Compose Compiler option | Dependency cache tùy graph | Compiler task outputs tính lại đúng |
| `AndroidManifest.xml` thêm permission | Artifact downloads có thể dùng | Merged manifest/APK hiện hành |
| `res/values-vi` đổi string | Runtime deps có thể dùng | Resource merge và UI test mới |
| `proguard-rules.pro` đổi | JAR deps có thể dùng | R8/release outputs khác khi cần |
| `API_BASE_URL` public config đổi | Download cache có thể dùng | Custom generator input được theo dõi |
| `targetSdk`/`compileSdk` đổi | Một phần artifact cache hợp lệ | Manifest/compile/SDK behavior |
| JDK/AGP/Gradle đổi | Không tự xóa mọi cache | Toolchain phù hợp và task reuse đúng |
| Test fixture/expectation đổi | Dependency cache vẫn dùng | Test task inputs/report mới |
| Account A→B trong UI test | Dependency cache không liên quan | App data/credentials test state reset |
| Emulator API image đổi | Gradle deps có thể dùng | Device test phải chạy trên image mới |

### Cách thiết kế một bài test invalidation

Thực hiện **một thay đổi có chủ đích**, quan sát đúng task invalidated và output, sau đó rollback test fixture. Không trộn thay đổi compiler, schema, manifest và SDK trong một thí nghiệm rồi không biết yếu tố nào gây miss.

## 46. Build scan và log `--info` giúp truy nguyên cache

Gradle có thể cung cấp lý do task không up-to-date hoặc không cacheable. Dùng `--info`/`--debug` khi cần và, nếu tổ chức cho phép, **Build Scan** với cấu hình bảo mật phù hợp.

```bash
./gradlew :app:compileDebugKotlin \
  --build-cache --info --stacktrace
```

### Những điều nên trích

- Task path, task outcome.
- Reason không up-to-date/cache miss nếu tool hiển thị.
- Input property hoặc changed files.
- Compiler/KSP/AGP versions.
- Dependency resolution errors.
- Time spent in configuration/download/compilation.
- Remote cache hit/miss nếu có.

### Dữ liệu cần bảo vệ

Build scans/logs có thể lộ environment, repository URLs, file paths và custom task inputs. Không publish token, customer data hoặc proprietary repository URL ra ngoài mà không được phép.

## 47. `dependencyInsight` trả lời “Gradle chọn phiên nào?”

Ví dụ trên một app variant debug:

```bash
./gradlew :app:dependencies \
  --configuration debugRuntimeClasspath

./gradlew :app:dependencyInsight \
  --dependency androidx.room \
  --configuration debugRuntimeClasspath
```

### Ý nghĩa

- Xem version thực được chọn.
- Xem transitive conflict/resolution rules khi báo cáo cung cấp.
- So giữa machine A/B dưới cùng lockfile.
- Kiểm thư viện Room runtime có thuộc graph hiện hành.

### Không kết luận từ một configuration duy nhất

KSP processor, test runtime, debug/release variants có thể là **configurations khác nhau**. `debugRuntimeClasspath` không đại diện cho mọi artifact của `kspDebug` hay `androidTest`. Hãy hỏi đúng configuration/variant của dependency đang điều tra.

## 48. Tại sao “mở project trên máy tôi thì build được” không đủ?

Máy developer thường có:

- Dependency cache qua nhiều tháng.
- Repository mirror credentials.
- Android SDK/JDK versions khác CI.
- File `local.properties`.
- Biến môi trường và Gradle daemon state.
- Generated sources từ build trước.
- Gradle init scripts ở user home.

### Cách xác nhận

1. Kiểm build bằng wrapper và toolchain đã chốt.
2. Chạy trong isolated workspace/Gradle User Home khi cần.
3. So repositories/credentials có được khai báo đúng CI không.
4. Không copy riêng file JAR trong `~/.gradle` vào repo để “chữa”.
5. Nếu dependency private yêu cầu auth, cấp **read-only CI credential** đúng scope từ secrets manager cho trusted job.
6. Không đổi release dependency về dynamic version để hết lỗi tạm thời.

## 49. Report XML cũ: cách gate sai

Ví dụ script tự viết:

```bash
# SAI:
if [ -f app/build/test-results/testDebugUnitTest/TEST-sample.xml ]; then
  echo "Tests PASS"
fi
```

Đây là sai vì:

- XML có thể do run hôm qua để lại.
- Test task có thể không được gọi.
- XML có thể ghi failure.
- File có thể thuộc biến thể/commit khác.
- Test runner có thể fail trước khi ghi file.

### Nguyên tắc gate đúng

- Job phải **gọi test task bắt buộc**.
- Trạng thái job phụ thuộc exit code của runner/Gradle.
- Reports được publish như diagnostic artifacts có liên kết run ID/attempt.
- Nếu test bắt buộc bị skip hoặc reports thiếu, policy phải làm rõ lý do và thường không tính pass.
- Với sharded tests, aggregate theo **test suites/success/failure/skip** và không bỏ qua shard fail.

## 50. Shell script có thể vô tình nuốt failure

Anti-pattern:

```bash
# SAI: shell luôn trả success cho build lỗi.
./gradlew :app:testDebugUnitTest || true
echo "Build succeeded"
```

Hoặc:

```yaml
- name: Tests
  continue-on-error: true
  run: ./gradlew :app:testDebugUnitTest
```

Nếu test là release gate, `continue-on-error: true` phải được quản lý bằng điều kiện policy riêng; không để bước cuối tự tuyên bố mọi thứ pass.

### Đường đúng

```bash
set -euo pipefail
./gradlew --no-daemon :app:testDebugUnitTest
echo "Current-run unit test task succeeded"
```

### Nhưng `set -e` không phải phép màu

Phải hiểu shell pipelines, conditional commands, background tasks và cách Gradle/runner trả exit codes. Nếu test không tồn tại, bị skip hoặc bị reuse output, vẫn cần kiểm **task coverage và provenance** theo chính sách CI.

## 51. Upload reports kể cả khi fail là tốt, nhưng phải gắn run

```yaml
- name: Upload test diagnostics
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: junit-${{ github.run_id }}-${{ github.run_attempt }}
    path: |
      app/build/test-results/**
      app/build/reports/tests/**
    if-no-files-found: warn
```

Lợi ích:

- Có stack traces để debug failed tests.
- Có run ID/attempt, không trộn với lần retry khác.
- Có thể liên kết tới build SHA qua workflow metadata.

### Điều không nên làm

- Không viết script tìm “file XML mới nhất trong toàn bộ caches” rồi upload.
- Không coi upload success là test success.
- Không upload keystore, token, customer note data hoặc snapshot thiết bị chứa dữ liệu thật.
- Không cho artifacts hết hạn theo chính sách một cách ngẫu nhiên nếu cần phục vụ audit/release provenance.

## 52. Provenance của APK/AAB: cache không phải nguồn phát hành

Một release artifact cần biết:

```text
Artifact name: app-production-release.aab
Commit SHA: X
Workflow run ID/attempt: R/A
Gradle wrapper/JDK/AGP/Kotlin: pinned versions
Variant: productionRelease
Dependency lock/verification metadata: commit X
Signing identity: authorized protected release job
Checksum: SHA-256 of final artifact
Tests/gates: reference to current-run reports
```

### Kiểm checksum

```bash
sha256sum app/build/outputs/bundle/productionRelease/*.aab
```

`sha256sum` là ví dụ Linux; trên Windows có thể dùng `Get-FileHash`. Checksum dùng để **đối chiếu bytes**, không tự chứng minh test đúng hay artifact do trusted pipeline tạo. Cần giữ cả run provenance và chain of trust.

## 53. Cache poisoning từ PR là lỗi bảo mật, không chỉ performance

Ví dụ:

```text
Untrusted PR modifies build.gradle.kts.
PR workflow can write shared remote build cache.
Trusted release restores output from same shared cache.
Release artifact may contain unreviewed content.
```

### Phòng ngừa theo lớp

- Không expose signing/publishing credentials cho untrusted code.
- Bảo vệ remote cache write bằng quyền chỉ cho protected branches.
- Scope cache theo project/trust domain.
- Dependency verification + artifact origin controls.
- Trusted release thực thi từ revision đã review, không dùng artifacts trực tiếp từ untrusted PR.
- Pin actions/runner image khi phù hợp và audit third-party actions.
- Review cache invalidation/task declarations của custom plugins.

### Không có “một flag” giải quyết hết

`--refresh-dependencies` không ngăn cached malicious task output; `--no-build-cache` không sửa secret đã bị lộ. Chọn biện pháp theo **nguồn đe dọa**.

## 54. CI Android có ba “độ mới” khác nhau

| Độ mới cần kiểm | Câu hỏi | Công cụ |
| --- | --- | --- |
| Dependency freshness | Dùng đúng phiên đã khóa và artifact đáng tin? | Lockfiles, verification, dependencyInsight |
| Build-output freshness | Compile/KSP/resource outputs phản ánh inputs hiện tại? | Task outcomes, declared inputs, forced run |
| Test-result freshness | Test được thực thi/được reuse đúng policy cho commit/device? | Runner status, reports, run ID/SHA |

Ví dụ: dependency graph đúng nhưng KSP output stale vẫn sai; APK đúng nhưng test XML cũ được upload vẫn sai. Ba lớp phải được đánh giá độc lập.

## 55. Chiến lược cache theo tầng pipeline

| Tầng | Cache nên dùng? | Test evidence |
| --- | --- | --- |
| PR unit tests | Dependency + task outputs hợp lệ | Task/reports theo policy |
| PR Lint | Cache hợp lệ khi inputs/versions đúng | Lint run/result |
| Compose preview/tooling | Cache build outputs khi tương thích | Không thay instrumentation |
| Nightly instrumentation | Cache download/emulator setup | **Chạy test trên thiết bị mới** |
| Room migration verification | Cache dependencies | Dùng DB/schema fixture cũ, chạy validation |
| Release | Trusted caches theo policy | Provenance/signing/gates |
| Cold reproducibility | Cố ý hạn chế cache | Fresh dependency resolution/build |
| Performance benchmark | Cache công cụ/SDK hợp lý | Benchmark thực trên profile cố định |

### Phân biệt “dùng cache” và “skip test”

Cache tool downloads là tối ưu chi phí hạ tầng; nó không phải là quyết định bỏ qua kiểm thử thay đổi code. Với release-critical flows, báo cáo phải nói rõ test nào **đã thực thi**, test nào **reuse hợp lệ**, test nào **not run**.

## 56. Runbook điều tra cache gây build xanh giả

**Khi có kết quả CI mâu thuẫn:**

1. **Dừng phát hành** build nghi sai nếu nó liên quan dependency, signing hoặc migration.
2. Ghi commit SHA, workflow run ID, runner OS/JDK/SDK, tool versions.
3. Lưu logs và task outcomes hiện hành trước khi thay đổi cache.
4. Xác định lỗi thuộc **dependency resolution, task outputs, config cache, report hoặc device state**.
5. So `dependencyInsight` và lockfiles.
6. So task inputs/outputs, logs `--info`/cache events, Room generated code.
7. Chạy controlled no-build-cache/re-run hoặc isolated cold checkout.
8. So checksums/artifacts và test report provenance.
9. Sửa repository/config/lockfiles/task declarations/report gate, không chỉ purge.
10. Hạn chế cache writes nếu nghi poisoning và rotate secrets nếu lộ.
11. Viết regression test, sau đó mới bật cache có giám sát trở lại.
12. Ghi nguyên nhân đã chứng minh, hành động khắc phục và phạm vi ảnh hưởng.

### Nếu chưa biết nguyên nhân?

Báo **INCONCLUSIVE** cùng bằng chứng còn thiếu, không ghi “cache corrupted” chỉ vì clean build chạy lại được.

## 57. Tình huống tổng hợp: một PR nâng Room/KSP

```text
Given:
  PR thay NoteEntity thêm syncRevision.
  Room/KSP versions được nâng có chủ đích.
  Migration test phải giữ note A/n-42 offline.
  Main CI warm cache, optional cold verification.

Observed:
  Main CI xanh nhanh, :app:kspDebugKotlin FROM-CACHE.
  Cold job fail khi resolve một plugin nội bộ.
  Một XML test cũ vẫn được upload trong job lỗi.

Investigation:
  - Chỉ đọc report của hiện tại, không nhìn XML cache cũ.
  - dependencyInsight/lockfiles/repositories.
  - Compare task cache input fingerprints.
  - Controlled forced KSP/compile/test.
  - Validate schema/migration and A/B isolation.

Fix:
  - Khai báo repository internal đúng scope.
  - Cố định versions/verification metadata.
  - Khai báo input còn thiếu của generator nếu có.
  - Không restore raw app/build/test-results.
  - Gate trên current-run Gradle/test status.

Expected:
  Warm và cold cho kết quả tương đương.
  Note+outbox không mất qua migration.
  Test failure vẫn làm CI red.
  Cache vẫn rút thời gian khi an toàn.
```

Các điều kiện và kết quả là **tình huống mô phỏng**. Không mặc định `FROM-CACHE` là nguyên nhân: phải xác minh task fingerprint và kết quả forced run mới quyết định cache output có sai.

## 58. Thực hành dẫn đường: tìm “đúng lớp cache đang gây lỗi”

Dùng **một checkout test** của dự án Android, không chứa dữ liệu sản phẩm. Trước hết ghi lại:

```text
git commit SHA:
Gradle Wrapper version:
JDK major version:
AGP / Kotlin / Compose / Room / KSP:
Android SDK / compileSdk:
Task & variant:
CI runner OS:
Cache read/write policy:
Expected dependency graph:
```

### Bước A — Baseline

```bash
./gradlew --no-daemon --stacktrace \
  :app:testDebugUnitTest :app:lintDebug
```

- Quan sát build success/failure và task outcomes.
- Nếu unit test bị skip, không tự ghi PASS; kiểm rule và yêu cầu của gate.
- Lưu report trong **current run**.
- Chỉ tập trung một module/variant trước khi mở rộng.

### Bước B — Kiểm phiên dependency

```bash
./gradlew :app:dependencyInsight \
  --dependency androidx.room \
  --configuration debugRuntimeClasspath
```

Ghi **resolved version** và đường conflict resolution. Với KSP, kiểm đúng configuration/variant có processor, không chỉ runtime graph.

### Bước C — Phân biệt task output cache

```bash
./gradlew :app:assembleDebug \
  --rerun-tasks --no-build-cache \
  --no-configuration-cache --stacktrace
```

So outputs và version/schema với baseline; không kết luận cache có lỗi chỉ vì build sau rerun khác về **timestamp**. Kiểm nội dung/semantic artifact và input tracking.

### Bước D — Cold environment

Chạy cùng SHA trên checkout sạch/isolated Gradle User Home hoặc runner ephemeral do CI quản lý. Nếu cold fail, đọc nguyên nhân resolve hoặc build; **không sửa bằng cách copy Gradle cache của đồng nghiệp**.

### Bước E — Ghi quyết định

```text
Observation:
  Warm / Cold outcomes, exact error, task outcomes.

Hypothesis:
  Missing repository / stale generated output / old report / other.

Evidence:
  Logs, graph, checksums, input properties, current run tests.

Change:
  Fix dependency declaration, task input, or report gate.

Verification:
  Warm + Cold consistency, required tests executed,
  no data loss or account leak.

Decision:
  Cache kept / scoped / temporarily disabled / replaced.
```

## 59. Bài thực hành

Các tình huống dưới đây **độc lập**, trừ khi đề nói rõ một fixture được dùng chung. Hãy tự ghi **Observed → Root-cause hypothesis → Tool/check → Fix → Regression check** trước khi xem đáp án ở mục 60.

### Bài 1 — Chỉ chạy được khi cache nóng

Một runner lâu năm build được `com.example:notes-api:1.2.0`. Runner ephemeral mới báo `Could not find ...`. Repositories hiện tại chỉ khai báo `google()` và `mavenCentral()`, trong khi thư viện ở Maven nội bộ.

**Yêu cầu:** Đây là loại cache nào che lỗi? Nên sửa gì thay vì chia sẻ `~/.gradle`?

### Bài 2 — `--refresh-dependencies` có xóa mọi JAR?

Developer nói: “Chạy `--refresh-dependencies` sẽ xóa toàn bộ Gradle cache và tải lại mọi byte.”

**Yêu cầu:** Sửa lại mô tả đúng; nêu một trường hợp công cụ này không giúp.

### Bài 3 — Không đổi source nhưng Room version tự thay

Project có `room-runtime:2.+`; dependency metadata cache hết hạn nên cùng commit resolve phiên mới ở runner B.

**Yêu cầu:** Làm sao đảm bảo hai runner dùng cùng graph và nội dung đáng tin?

### Bài 4 — Build cache bị đổ oan

Job có `:app:compileDebugKotlin FROM-CACHE`, APK chạy đúng và test hiện hành pass. Team muốn tắt tất cả cache chỉ vì chữ `FROM-CACHE`.

**Yêu cầu:** Vì sao chưa đủ lý do? Bằng chứng nào cần để xác minh cache hit hợp lệ?

### Bài 5 — Hai trạng thái task gây nhầm

Logs có `:app:mergeDebugResources UP-TO-DATE` và `:app:testDebugUnitTest SKIPPED`; pipeline vẫn ghi “Tests passed”.

**Yêu cầu:** Phân biệt hai outcome và cách đặt gate.

### Bài 6 — Custom generator thiếu input

Task sinh `Environment.kt` đọc biến `API_BASE_URL` nhưng chỉ khai báo output file. Cùng workspace chuyển `staging→production` mà generated file không đổi.

**Yêu cầu:** Sửa task declaration và thiết kế test invalidation.

### Bài 7 — `--no-build-cache` chưa đủ

Sau khi chạy `./gradlew --no-build-cache :app:assembleDebug`, team vẫn thấy `UP-TO-DATE`.

**Yêu cầu:** Đây có phải Gradle bỏ qua flag không? Lệnh nào dùng để buộc task chạy lại?

### Bài 8 — `clean` rồi vẫn FROM-CACHE

Team gọi `./gradlew clean assembleDebug` và thấy `compileDebugKotlin FROM-CACHE`.

**Yêu cầu:** Vì sao có thể xảy ra? `clean` đã xóa lớp cache nào và chưa xóa lớp nào?

### Bài 9 — `--offline` pass

Một laptop đã tải đủ dependencies chạy `./gradlew --offline assembleDebug` thành công.

**Yêu cầu:** Nó chứng minh điều gì và chưa chứng minh điều gì về repository online?

### Bài 10 — KSP generated sources cũ

PR thêm `syncRevision` vào `NoteEntity`, nhưng script CI restore `app/build/generated/ksp` từ cache có key chỉ là hash `src/main/res` rồi bỏ qua KSP nếu folder tồn tại.

**Yêu cầu:** Chỉ ra lỗi và thay bằng cơ chế nào.

### Bài 11 — Room migration vẫn “xanh”

Build báo success sau khi đổi Room entity, nhưng migration test không được chạy; ứng dụng người dùng cũ có thể mất note offline.

**Yêu cầu:** Cache và build success có chứng minh dữ liệu cũ an toàn không? Release gate cần thêm gì?

### Bài 12 — Báo cáo XML cũ

Workspace còn `TEST-NoteDaoTest.xml` từ commit X. Job commit Y fail trước khi chạy JUnit nhưng script `if [ -f file ]; then PASS`.

**Yêu cầu:** Thiết kế lại gate và report retention.

### Bài 13 — `continue-on-error` che lỗi

Workflow đặt `continue-on-error: true` cho test step rồi publish AAB nếu bước upload báo success.

**Yêu cầu:** Vì sao nguy hiểm và chỉnh workflow theo nguyên tắc nào?

### Bài 14 — Cache hai lần

Workflow dùng `actions/setup-java cache: gradle`, `gradle/actions/setup-gradle` và `actions/cache ~/.gradle`.

**Yêu cầu:** Có vấn đề gì? Phương án đơn giản hơn?

### Bài 15 — Fork PR ghi cache release

Untrusted PR được cấp quyền ghi remote cache chung với job phát hành production.

**Yêu cầu:** Đây là rủi ro nào, phân quyền read/write thế nào?

### Bài 16 — Lộ signing key

Một script copy `release.keystore` và `play-service-account.json` vào `~/.gradle` để tiện build rồi cache User Home lên CI.

**Yêu cầu:** Hành động khẩn cấp và quy tắc lưu secret đúng là gì?

### Bài 17 — Emulator snapshot cũ

Snapshot emulator API 33 chứa app test version X, Room data account A và permission đã grant. CI restore snapshot rồi chạy test trên code Y mà không cài lại app.

**Yêu cầu:** Vì sao không thể tin kết quả? Cần reset/định danh những gì?

### Bài 18 — Artifact cùng tên nhưng sai SHA

Workflow upload `app-release.aab` lấy từ folder có thể được restore trên một nhánh cũ, nhưng không ghi commit SHA hay checksum.

**Yêu cầu:** Thiết kế artifact provenance tối thiểu.

### Bài 19 — Đo tốc độ cache

Cold CI mất 11 phút, warm CI mất 5 phút, nhưng một thay đổi trong cache policy khiến 20% PR thất bại không tái hiện trên runner sạch.

**Yêu cầu:** Có nên chấp nhận cache vì nhanh hơn không? Cần metric và tiêu chí nào?

### Bài 20 — Kế hoạch toàn diện

Một dự án Android có Kotlin, Compose, Room/KSP, WorkManager, unit tests, UI tests nhiều API, keystore release và GitHub Actions. Team muốn dùng cache để giảm thời gian CI nhưng không che dependency hoặc test cũ.

**Yêu cầu:** Thiết kế chiến lược gồm ít nhất **8 kiểm soát**: cache type, version pinning, lock/verification, task inputs, trust boundary, cold-path, test report gate, instrumentation, artifact provenance và phản ứng sự cố.

## 60. Tự đối chiếu và hướng giải

**Bài 1:** Dependency-resolution cache trên runner cũ có artifact đã tải, che việc build script thiếu Maven nội bộ. Khai báo repository/internal credentials với scope read-only đúng policy; kiểm cold runner và lock/verification. Không copy `~/.gradle` vào repository.

**Bài 2:** `--refresh-dependencies` kiểm lại dependency metadata/resolution theo cơ chế Gradle và có thể không tải lại bytes artifact nếu không đổi; không xóa toàn bộ Gradle User Home. Không sửa custom task thiếu input hoặc report XML cũ.

**Bài 3:** Tránh `2.+`; chọn phiên Room cố định trong version catalog, dùng dependency locking để chốt resolved graph, dependency verification để kiểm checksum/integrity, review update qua PR.

**Bài 4:** `FROM-CACHE` có thể là tái sử dụng task output hợp lệ. Kiểm SHA, resolved graph, declared inputs, task implementation, artifact bytes và forced task run để chứng minh output tương đương. Không tắt cache nếu chưa có bằng chứng sai.

**Bài 5:** `UP-TO-DATE` là task output hiện tại phù hợp input; `SKIPPED` có thể không chạy task kiểm thử. Gate không được tính required test `SKIPPED` là PASS; phải gọi task, kiểm reasons/exit code, test reports và quy định coverage.

**Bài 6:** Khai báo endpoint thành `@Input`/`inputs.property`, output là `@OutputFile`, ưu tiên Provider/Gradle property và không ghi secret vào output. Test hai lần cùng workspace `staging→production` và cả cold/warm, assert content thay đổi đúng.

**Bài 7:** Không. `--no-build-cache` tắt task-output cache, **không bỏ up-to-date checks**. Dùng `--rerun-tasks --no-build-cache`; thêm `--no-configuration-cache` nếu muốn tách ảnh hưởng configuration cache.

**Bài 8:** `clean` xóa build outputs do clean task quản lý ở project, nhưng không tự xóa task-output build cache hay dependency cache trong Gradle User Home. Task output hợp lệ có thể restore từ cache sau clean. Đây có thể là hành vi đúng.

**Bài 9:** `--offline` pass cho thấy cache local có đủ dependency/metadata để giải quyết build hiện tại. Không chứng minh repository online còn có artifact, checksum hiện hành không đổi hoặc cold runner tải được.

**Bài 10:** Raw folder cache có key không phản ánh entity/schema/KSP/toolchain nên tái dùng generated code sai. Bỏ script “folder exists → skip”, dùng Gradle/KSP task inputs/cache hợp lệ, kiểm schema/migration và forced/cold build.

**Bài 11:** Không. Build success không kiểm migration preserve dữ liệu. Cần schema export đúng, test migration từ DB cũ có note/outbox pending, kiểm PK/account, không destructive migration, instrumentation Room và feature flow.

**Bài 12:** Gọi test task hiện hành và gate trên exit code/test results, không suy từ XML tồn tại; cô lập workspace/report path, upload artifact theo run ID/attempt/SHA kể cả khi job fail để debug, không đánh dấu PASS từ file cũ.

**Bài 13:** `continue-on-error` làm test failure không chặn job tùy workflow; publishing có thể chạy dù release gate fail. Tách test/checks và protected release job cần status success thực, dùng `if: always()` chỉ để upload diagnostics, không cho phép phát hành khi test fail.

**Bài 14:** Ba cache mechanisms chồng lên `~/.gradle` gây mơ hồ, lãng phí và rủi ro data. Dùng một cơ chế chính như `gradle/actions/setup-gradle`; bỏ `setup-java cache: gradle` và manual cache User Home nếu không có nhu cầu riêng được chứng minh.

**Bài 15:** Rủi ro **cache poisoning/supply-chain compromise**. Chỉ trusted/protected branches có thể ghi shared remote cache, untrusted PR read-only hoặc scoped riêng; không cấp secrets/production token, không chạy mã PR trên `pull_request_target` với quyền cao.

**Bài 16:** Coi secrets đã bị lộ; vô hiệu/rotate keystore/credentials theo quy trình tổ chức và Google Play phù hợp, kiểm audit logs/artifacts/cache history, hạn chế quyền truy cập, xóa cache theo retention policy. Inject secrets vào protected release job đúng thời điểm, không đưa vào Gradle User Home cache.

**Bài 17:** Snapshot không bảo đảm chứa APK/test APK của code Y hoặc state sạch. Cài lại code Y, reset/seed app data/permission, ghi API/system image/ABI/locale và tests run IDs; snapshot chỉ tối ưu boot, không thay test execution.

**Bài 18:** Ghi SHA, workflow run ID/attempt, variant, Gradle/JDK/AGP/Kotlin versions, lock/verification metadata, SHA-256 của AAB, signing identity và link test gates. Không publish file cũ chỉ vì trùng tên.

**Bài 19:** Tiết kiệm 6 phút/run là lợi ích tốc độ, **không bù cho 20% kết quả sai/không tái lập**. Ưu tiên reliability/supply chain, thu cache hit rate, cold/warm failure divergence, report freshness, key invalidation, task durations và security incidents; sửa policy rồi benchmark lại.

**Bài 20:** Mẫu gồm: (1) wrapper/JDK/AGP/Kotlin pinning; (2) fixed versions + locks + verification; (3) một setup-gradle cache; (4) task inputs/outputs được audit; (5) remote cache write chỉ trusted; (6) không cache secrets/test reports/raw build folders; (7) unit/lint/Room migration tests gate bằng current-run outcome; (8) instrumentation thực theo API/device; (9) cold-path job định kỳ; (10) APK/AAB provenance và checksum; (11) diagnostic commands/runbook và secret rotation khi nghi poisoning. Chỉ giữ cache khi warm/cold tương đương và lỗi không bị che.

## 61. Ma trận tin cậy và tính mới trước khi merge

| Kiểm soát | PR thường | Protected main | Release | Cold verification |
| --- | --- | --- | --- | --- |
| Dependency cache | Read theo policy | Read/write trusted | Read trusted | Không phụ thuộc warm |
| Task output cache | Read trusted, write hạn chế | Write nếu cache-safe | Read/write theo policy | Disable hoặc kiểm soát |
| Configuration cache | Có thể dùng khi compatible | Có thể | Theo kiểm chứng | Có thể tắt để cách ly |
| Dependency locking | Bắt buộc nếu policy áp dụng | Bắt buộc | Bắt buộc | Bắt buộc |
| Dependency verification | Bắt buộc nếu đã triển khai | Bắt buộc | Bắt buộc | Bắt buộc |
| Unit + Lint | Test outcomes rõ | Test outcomes rõ | Gate | Chạy lại |
| Room migration | Với PR data/định kỳ | Gate | Gate | Test schema cũ |
| Instrumentation | Smoke theo rủi ro | Ma trận theo policy | Gate trên thiết bị đích | Theo phạm vi |
| Release secrets | Không | Không mặc định | Chỉ protected job | Không |
| Artifacts | SHA/run/attempt | SHA/run/attempt | Signed + provenance | Diagnostics |

Bảng là **đề xuất chính sách**, không phải behavior mặc định của GitHub Actions/Gradle. Mức độ “bắt buộc” phải do đội xác định dựa vào yêu cầu sản phẩm và rủi ro.

## 62. Cách viết báo cáo sự cố cache có thể kiểm chứng

```text
INCIDENT: CI dependency/build-result mismatch

Scope:
  ANDROID_APPLICATION_DEVELOPMENT, app module
  PR SHA: <sha>
  Runner OS/JDK/SDK: <versions>
  Gradle/AGP/Kotlin/Room/KSP: <versions>

Observed:
  Runner A warm: success, task ... FROM-CACHE
  Runner B cold: failure resolving ...
  Required tests: executed/skipped/reused per task
  Artifacts: checksum and run provenance

Evidence:
  Gradle --info logs; dependencyInsight
  Lockfiles and verification metadata
  Custom task declared inputs/outputs
  Cold checkout comparison
  JUnit XML/report timestamps and CI job status

Cause:
  Confirmed / Hypothesis / Inconclusive
  Include the specific missing input/repository/gate.

Fix:
  Repository or dependency policy change
  Cache scope / task input / artifact provenance fix

Verification:
  Warm/cold consistency
  Room schema and migration pass
  UI/instrumentation and account isolation pass
  Release job rejects failed/skipped required tests

Decision:
  Cache retained/scoped/disabled
  Responsible owner and follow-up
```

Không chèn token, internal secrets, body ghi chú hoặc full customer account data vào báo cáo này. Khi checksum/URL repository riêng tư được dùng, chỉ đưa vào hệ thống nội bộ có quyền phù hợp.

## 63. KPI cache: tăng tốc nhưng phải nhìn correctness

| KPI | Mục đích | Cần tránh |
| --- | --- | --- |
| Cache hit rate | Mức tái dùng outputs | Không dùng riêng làm “điểm chất lượng” |
| Build duration p50/p95 | Thời gian CI người dùng chờ | Không trộn cold/warm thiếu nhãn |
| Dependency download time | Hiệu quả resolution/cache | Không tắt verification để giảm thời gian |
| Task executed vs cached | Minh bạch công việc | Không gọi cached result “đã chạy” |
| Cold/warm divergence | Phát hiện tính không tái lập | Không bỏ qua fail do thiếu repo |
| Report provenance gaps | Phát hiện XML/APK không rõ nguồn | Không coi artifact tồn tại = pass |
| Flaky test rate | Chất lượng tests và môi trường | Không đổ mọi flaky cho cache |
| Cache restore/save failures | Hạ tầng cache | Không mặc định CI fail nếu policy cho phép fallback |
| Remote cache write violations | Supply-chain risk | Không cho untrusted PR write |
| Release artifact traceability | Audit build/commit | Không publish file thiếu SHA/signature |

### Mục tiêu thành công

**Giảm thời gian p95 của CI nhưng giữ tỷ lệ warm/cold sai khác do cache ở mức chấp nhận theo policy, và không có trường hợp required test fail/skip bị tính PASS.** Không cần đặt một tỷ lệ cache hit “90%” nếu nó khuyến khích che inputs hoặc reuse kết quả rủi ro.

## 64. Checklist triển khai cho Android CI

| Hạng mục | Tiêu chí PASS |
| --- | --- |
| Scope | Cache được phân loại dependency/task/config/emulator |
| Wrapper | Chạy đúng Gradle Wrapper, integrity được kiểm theo policy |
| Toolchain | JDK/AGP/Kotlin/Compose/Room/KSP versions xác định |
| Dynamic deps | Không dùng phiên động vô kiểm soát trong release |
| Lockfiles | Resolved graph chốt và diff được review |
| Verification | Artifact integrity được kiểm đúng policy |
| Repositories | Google/Maven/internal repo được khai báo rõ |
| Custom tasks | Mọi input/output ảnh hưởng kết quả được theo dõi |
| Room/KSP | Entity/DAO thay đổi làm generated code/schema đúng |
| Build variant | Debug/staging/release không restore nhầm output |
| Configuration cache | Compatibility report được review |
| CI cache owner | Không cache Gradle trùng action |
| Trust boundary | Untrusted PR không ghi shared release cache |
| Secrets | Không lưu keystore/tokens/private data vào cache |
| Cache fallback | Cache miss vẫn có đường build đúng |
| Cold check | Có job định kỳ/test khi nghi ngờ |
| Test gate | Exit code/current-run outcomes là nguồn sự thật |
| Test skips | Required test `SKIPPED` không bị tính pass |
| Reports | JUnit/Lint artifacts gắn run/attempt/SHA |
| Device tests | Thực thi trên API/emulator/thiết bị đã chọn |
| Emulator snapshot | Reset app/permissions/fixtures trước khi test |
| Release | AAB/APK có checksum, signature/provenance |
| Performance | Có before/after build duration và hit metrics |
| Incident response | Lưu evidence, sửa nguyên nhân, test hồi quy |
| Privacy | Logs/reports/artifacts đã được rà thông tin nhạy cảm |

## 65. Những câu kết luận nên tránh

| Kết luận thiếu căn cứ | Phát biểu đúng hơn |
| --- | --- |
| “`FROM-CACHE` nghĩa là build sai.” | Cần kiểm task inputs và cache-safe outputs. |
| “Không thấy tải dependency là thiếu kiểm thử.” | Dependency có thể được tái dùng hợp lệ; test cần kiểm riêng. |
| “`--refresh-dependencies` xóa hết cache.” | Nó làm mới resolution/metadata theo cơ chế Gradle, không xóa toàn bộ. |
| “`clean` đảm bảo build lại mọi task không cache.” | Task vẫn có thể restore build cache sau clean. |
| “`--no-build-cache` ép mọi task chạy.” | Cần thêm `--rerun-tasks` nếu muốn bỏ up-to-date checks. |
| “`--offline` pass tức repo online đúng.” | Chỉ chứng minh local cache đủ cho build đó. |
| “File TEST.xml tồn tại nên test pass.” | Phải xét current-run runner status và XML nội dung/provenance. |
| “Trên laptop chạy được nên CI thiếu cache.” | Có thể laptop đang che một repo/secret/toolchain thiếu. |
| “Bỏ migration test vẫn được vì APK build xanh.” | Build success không chứng minh nâng cấp DB an toàn. |
| “Một PR có quyền ghi cache shared không sao.” | Rủi ro cache poisoning và supply chain phải được kiểm. |
| “Cache secrets rồi thêm TTL ngắn là an toàn.” | Secrets không nên lưu; TTL không thu hồi dữ liệu đã lộ. |
| “Cache hit 100% là pipeline hoàn hảo.” | Cần reliability, correctness, trust và provenance. |

## 66. Tài liệu tham khảo

Các trang chính thức sau là điểm bắt đầu để kiểm API/flag/action theo phiên mà dự án đang dùng:

1. [Gradle — Dependency caching](https://docs.gradle.org/current/userguide/dependency_caching.html): metadata, artifacts, dynamic và changing dependencies.
2. [Gradle — Build cache](https://docs.gradle.org/current/userguide/build_cache.html): task outputs, fingerprints, local/remote cache.
3. [Gradle — Configuration cache](https://docs.gradle.org/current/userguide/configuration_cache.html): tái sử dụng configuration và compatibility.
4. [Gradle — Dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html): cố định resolved versions.
5. [Gradle — Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/signatures và integrity policy.
6. [Gradle Actions — setup-gradle](https://github.com/gradle/actions/tree/main/setup-gradle): cách sử dụng và quyền cache trong GitHub Actions.
7. [GitHub Actions — Dependency caching](https://docs.github.com/en/actions/using-workflows/caching-dependencies-to-speed-up-workflows): restore scope, cache key và security considerations.
8. [GitHub Actions — Artifacts](https://docs.github.com/en/actions/using-workflows/storing-workflow-data-as-artifacts): outputs theo từng workflow.
9. [Android Developers — Configure your build](https://developer.android.com/build): AGP, Gradle và Android variants.
10. [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): migrations và schema correctness.
11. [Android Developers — Test your Room database](https://developer.android.com/training/data-storage/room/testing-db): Room/SQLite instrumentation tests.
12. [Android Developers — Build-managed devices](https://developer.android.com/studio/test/managed-devices): emulator/device test setup.
13. [Android Developers — App architecture](https://developer.android.com/topic/architecture): Room/Flow/ViewModel, testability và offline-first boundaries.

> **Giới hạn học tập:** Workflow GitHub Actions dùng ví dụ `@v4` và JDK 17, các đoạn Kotlin custom task, shell scripts, paths, notes API và phiên dependency là minh họa. Cần xác minh phiên actions/AGP/Gradle/Kotlin/Compose/KSP/Room và tên task/variant thực tế của repository. Các ví dụ có dấu hiệu anti-pattern là mã **cố tình sai** để học nhận diện; không copy nguyên vào production. Trong bước STEP 4 này **không chạy Gradle, test runner hoặc truy cập CI secrets**; việc Content QA học thuật thuộc bước tiếp theo.

## 67. Ghi nhớ

**Cache tốt tăng tốc mà không đổi ý nghĩa kết quả.** Phân biệt cache tải dependency, Gradle build cache theo task, configuration cache và artifacts có provenance của từng CI run. Dùng Gradle Wrapper, dependencies phiên cố định/lockfiles/verification, khai báo chính xác input/output của custom tasks và để Gradle/KSP/Room quản lý generated outputs. Không restore thô thư mục build hoặc XML cũ rồi suy ra build hiện tại đã pass.

Khi kết quả CI đáng nghi, **đừng xóa cache vô tội vạ trước khi thu bằng chứng**. Ghi commit SHA, task outcomes, dependency graph, cache events và reports; dùng `--refresh-dependencies` để điều tra resolution, `--rerun-tasks --no-build-cache` để kiểm task outputs, `--no-configuration-cache` để tách configuration, và isolated Gradle User Home/checkout để xác nhận đường cold. Hiểu `--offline` chỉ dùng local dependencies, không chứng minh trạng thái repository online.

Với app ghi chú **Kotlin/Compose + Room + WorkManager**, cache không được che test migration, note+outbox atomicity, dữ liệu offline, retry/idempotency hay chuyển tài khoản A→B. Instrumentation phải thật sự chạy trên thiết bị/API theo ma trận; report/APK/AAB phải gắn **đúng run, attempt, commit và checksum**. PR không tin cậy không được ghi cache production hoặc nhận signing secrets.

**Bất biến cuối cùng:** cùng source, dependency đã khóa, toolchain và môi trường kiểm thử phải cho kết quả build/test đúng dù cache hit hay miss. Chỉ giữ chính sách cache khi nó tiết kiệm thời gian **và** mọi dependency failure, schema regression, test failure hoặc artifact mismatch vẫn được phát hiện và báo lỗi minh bạch. Đó là một pipeline Android CI nhanh **nhưng đáng tin cậy**.
