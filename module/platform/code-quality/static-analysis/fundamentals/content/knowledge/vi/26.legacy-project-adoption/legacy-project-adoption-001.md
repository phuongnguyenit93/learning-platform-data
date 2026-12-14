# Khảo sát cách build, phạm vi mã và các quy tắc đang được sử dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lập bản đồ cách build một dự án Java lâu năm: Maven, Gradle, Ant, script, module, profile, JDK và compiler flags.
- Phân biệt mã nguồn được quản lý, mã sinh tự động, mã test, mã vendor và bytecode/artifact thực sự được phân tích.
- Xác định phạm vi hiện tại của các công cụ: module, source roots, classpath, entry points, file bị exclude, chế độ full/incremental và các bước CI.
- Kiểm kê rule/profile/checker đang bật, severity, source/sink model, baseline, suppression, waiver và quality gate.
- Tìm khác biệt giữa cấu hình trong Git, cấu hình hiệu lực khi chạy local và cấu hình CI/server.
- Xây dựng baseline đáng tin cho mã cũ mà không tự động hợp thức hóa mọi finding thành nợ đã chấp nhận.
- Đề xuất lộ trình áp dụng phân tích tĩnh theo giai đoạn: khảo sát, advisory, gate cho mã mới, mở rộng coverage và duy trì.
- Nhận diện rủi ro build không tái lập, dependency thiếu, incremental capture không đầy đủ, thời gian chạy, memory, false positive và false negative.
- Tạo hồ sơ khảo sát có thể bàn giao, gồm lệnh tái chạy, phiên bản công cụ, phạm vi, rule, trạng thái scan và câu hỏi còn mở.

Bài thuộc chương **Áp dụng dự án cũ** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode Java qua luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng và các quy tắc phát hiện lỗi/nguy cơ bảo mật; học đọc cảnh báo, nhận diện false positive và tích hợp công cụ vào build, IDE, CI. Với dự án cũ, bước đầu tiên là hiểu **nó được build và phân tích như thế nào hôm nay** trước khi thay đổi quy tắc hoặc quality gate.

> **Nguyên tắc:** Đừng bắt đầu bằng cách bật hàng loạt rule rồi chặn build. Trước hết hãy dựng bức tranh có thể kiểm chứng về **build, mã được quét, rule đang có hiệu lực và kết quả CI hiện tại**. Nếu chưa biết scanner đã nhìn thấy những gì, report rỗng có thể chỉ là một lần quét thiếu.

## 1. Vì sao dự án cũ cần khảo sát riêng?

Một dự án mới thường có cấu trúc module, JDK, build pipeline và quy tắc chất lượng tương đối rõ. Dự án đã tồn tại nhiều năm có thể có:

- Nhiều hệ build: Maven ở module chính, Ant cho thư mục cũ, script riêng cho code generation.
- Module không được build trong pipeline mặc định nhưng vẫn được đóng gói hoặc triển khai ở nơi khác.
- Một phần source đã chuyển sang Java mới, phần khác vẫn dùng language level cũ.
- Dependency nội bộ tải từ artifact repository riêng hoặc được copy thủ công vào thư mục lib.
- Source sinh bởi annotation processor, generator, plugin hoặc bước build trước đó.
- Nhiều profile CI, nhánh release và cách build local khác nhau.
- Rule cũ đã bị tắt, suppression được thêm qua nhiều năm và baseline không có người sở hữu.
- Scanner chỉ chạy trên changed files hoặc một module, trong khi dashboard hiển thị như thể đã quét toàn repository.

Nếu không khảo sát, việc tích hợp công cụ mới có thể:

1. **Bỏ sót mã** vì module hoặc source root không được capture.
2. **Tạo finding giả** vì thiếu classpath, annotation hoặc framework model.
3. **Tái phân tích bytecode cũ** do build incremental không biên dịch lại.
4. **Làm CI chậm hoặc không ổn định** vì scan toàn bộ mã trong một job vốn đã sát giới hạn.
5. **Che finding cũ** khi baseline được tạo từ một lần scan chưa hoàn chỉnh.
6. **Phá release** nếu gate mới không phản ánh quy trình release hiện tại.

Khảo sát là bước xác định **đầu vào và giới hạn của phép phân tích**, không phải thủ tục hành chính.

## 2. Bốn bản đồ cần có

| Bản đồ | Câu hỏi chính | Kết quả bàn giao |
|---|---|---|
| **Build** | Source nào tạo artifact nào, bằng JDK và dependency nào? | Build map và lệnh tái chạy |
| **Code scope** | Module/file/class nào thuộc phạm vi phân tích? | Scope inventory và exclusions |
| **Existing rules** | Rule/profile/tool nào đang bật, bị tắt, suppress hoặc baseline? | Rule inventory và effective config |
| **CI/release** | Phân tích chạy ở đâu, gate quyết định ra sao, report lưu ở đâu? | Pipeline map và trạng thái hiện tại |

Các bản đồ cần liên kết. Một module có thể nằm trong build graph nhưng **không nằm trong scanner scope**; một rule có thể được bật trong file cấu hình nhưng **bị override ở CI**.

```text
Repository
   |
   +--> Build graph --> Modules --> Source/Generated code
   |                      |                |
   |                      v                v
   |                 Artifacts/JAR --> Analyzer capture
   |                                      |
   +--> Rule config --> Effective profile |
                                          v
                                Findings + scan status
                                          |
                                          v
                                 Baseline / gate / CI
```

**Đừng coi một trong bốn bản đồ là đại diện cho ba bản đồ còn lại.**

## 3. Nhận diện build system và entry point

| Dấu hiệu trong repository | Hệ build có thể liên quan | Cần xác minh |
|---|---|---|
| **pom.xml**, **.mvn/**, **mvnw** | Maven | Parent POM, modules, profiles, plugins, wrapper |
| **settings.gradle**, **build.gradle**, **gradlew** | Gradle | Included builds, subprojects, convention plugins, toolchains |
| **build.xml**, **ivy.xml** | Ant/Ivy | Targets, classpath, source sets, dependency resolution |
| **Makefile**, script **.sh/.ps1/.bat** | Script orchestration | Script gọi build nào và tạo artifact gì |
| **Dockerfile**, CI YAML | Build trong container/CI | Image, JDK, environment, cache và command thực tế |

Một repository có thể dùng **nhiều hệ build**. Không dừng ở việc thấy POM ở root; module triển khai có thể được build từ script riêng.

Lập danh sách:

- Lệnh developer dùng để build nhanh.
- Lệnh CI dùng để build PR.
- Lệnh release/package/deploy.
- Lệnh build từng module.
- Lệnh tạo source hoặc resource trước compile.
- Lệnh test/integration test.
- Lệnh analyzer hiện tại.

Nếu không biết entry point release, có nguy cơ bỏ sót module chỉ được build khi đóng gói.

## 4. Khảo sát Maven project

Với Maven, kiểm tra:

- **Parent POM** và quan hệ kế thừa.
- **modules** trong reactor.
- **profiles** được kích hoạt theo môi trường/CI.
- **pluginManagement** và **plugins** thực sự được áp dụng.
- **maven-compiler-plugin**, source, target, release và toolchain.
- Annotation processors, code generators, resource filtering.
- Dependency scopes: compile, provided, runtime, test.
- Surefire/Failsafe và cách chạy test.
- Plugin static analysis và execution thực sự được gọi.

Lệnh khảo sát tham khảo:

```bash
# Tại repository root, dùng Maven Wrapper nếu có.
./mvnw -version
./mvnw help:effective-pom
./mvnw help:active-profiles
./mvnw -pl app -am validate
```

Đây là ví dụ thao tác; cần plugin Maven tương ứng và tên module thực tế. **help:effective-pom** giúp nhìn cấu hình sau kế thừa/profile; **help:active-profiles** giúp nhận biết profile đang có hiệu lực. Cờ **-pl app -am** chọn project và các dependency project cần thiết nếu tọa độ module phù hợp.

### POM đơn lẻ chưa đủ

- Plugin có khai báo **không chứng minh execution đã chạy** trong job hiện tại.
- Profile có định nghĩa **không chứng minh đang active**.
- Dependency có trong POM **không chứng minh được resolve đúng version** khi có conflict/profile/repository khác nhau.
- Source/target không luôn cho biết JDK compiler thực tế; toolchain và compiler fork có thể ảnh hưởng.

Phải đối chiếu **effective POM, command line, log và artifact**.

## 5. Khảo sát Gradle project

Với Gradle, kiểm tra:

- Settings file và danh sách subprojects.
- Included builds, composite builds và convention plugins.
- Build file của root và từng module.
- Plugin versions, version catalogs, dependency constraints.
- Java toolchains, sourceCompatibility, targetCompatibility.
- Source sets, generated source directories và custom configurations.
- Task graph, task dependencies và điều kiện skip/up-to-date.
- Build cache, configuration cache và incremental compilation.
- Plugin analyzer và task thực sự được gọi.

Lệnh tham khảo:

```bash
# Tại repository root.
./gradlew --version
./gradlew projects
./gradlew tasks --all
./gradlew :app:dependencies
./gradlew :app:buildEnvironment
```

Tên **:app** là ví dụ, phải thay bằng project path thật. **projects** và **tasks --all** giúp lập bản đồ project/task; **dependencies** cho biết dependency graph của configuration được chọn; **buildEnvironment** giúp xem dependency của buildscript. Muốn xem configuration cụ thể, dùng đúng task/configuration theo phiên bản Gradle.

### Task tồn tại không có nghĩa đã chạy

Task analyzer có thể:

- Không nằm trong lifecycle check/build.
- Chỉ chạy ở một profile hoặc branch.
- Bị điều kiện onlyIf hoặc condition skip.
- Được đánh dấu UP-TO-DATE hoặc FROM-CACHE.
- Chỉ phân tích một source set.

Hãy xem **task graph và log của job thực tế**, không chỉ danh sách task.

## 6. Khảo sát Ant và build orchestration cũ

Một dự án Ant có thể không có dependency graph phong phú như Maven/Gradle. Kiểm tra:

- Build XML, imported XML và target mặc định.
- Target compile, test, jar, dist, clean.
- src, test, generated source và thư mục output.
- Classpath, path, fileset và thư viện trong lib.
- Compiler task, source, target, fork, executable.
- Property truyền qua command line, file properties và environment.
- Script gọi Ant từ nhiều thư mục hoặc tạo classpath động.

Ví dụ:

```bash
ant -p
ant -projecthelp
ant -verbose compile
```

Đây là lệnh tham khảo; target compile chỉ tồn tại nếu build định nghĩa. Với build cũ, verbose có thể sinh log dài và chứa đường dẫn/config nhạy cảm; chỉ lưu log theo chính sách.

Nếu CI gọi script release riêng:

1. Xác định working directory.
2. Liệt kê lệnh con và thứ tự gọi.
3. Ghi biến môi trường có ảnh hưởng, không ghi secret value.
4. Xác định artifact đầu ra.
5. Kiểm tra exit code có được truyền đúng không.
6. Tìm nhánh điều kiện khiến một module bị skip.

Không thể tái lập scanner chỉ bằng Maven/Gradle nếu **script trước đó tạo source, resource hoặc classpath** mà build trực tiếp không tạo.

## 7. Xác định JDK và Java language level thực tế

Một dự án lâu năm có thể dùng nhiều Java version:

- JDK chạy Maven/Gradle.
- JDK dùng để compile từng module.
- Java language level (release, source, target).
- JDK chạy test.
- JRE/JDK chạy ứng dụng production.
- JDK mà analyzer dùng để đọc source hoặc bytecode.

| Thành phần | Cần ghi |
|---|---|
| Build runtime | Vendor, version, build number |
| Compiler/toolchain | JDK thực tế, release/source/target |
| Module-specific | Module nào dùng level nào |
| Test runtime | JDK và JVM arguments |
| Production runtime | Version được triển khai, nếu biết |
| Analyzer runtime | Version Java mà công cụ yêu cầu/chạy |

Lệnh cơ bản:

```bash
java -version
javac -version
./gradlew --version
./mvnw -version
```

Các lệnh này phản ánh môi trường shell đang chạy; toolchain có thể chọn JDK khác cho compile. Cần kiểm log compiler/toolchain để xác nhận **JDK compile từng module**.

### Vì sao JDK quan trọng?

- Parser có thể không hỗ trợ syntax mới hoặc preview features.
- Bytecode target và class library khác nhau.
- Annotation nullness hoặc API contract có thể đổi theo dependency/JDK.
- Method summary có thể mô hình sai hành vi thư viện ở version khác.
- Generated code có thể khác theo compiler/processor.

Nếu analyzer không hiểu đúng ngữ nghĩa Java mà dự án dùng, kết quả có thể incomplete hoặc noisy.

## 8. Lập bản đồ module và dependency graph

Với mỗi module, xác định:

- Module nào tạo JAR/WAR/EAR hoặc executable artifact?
- Module nào chỉ chứa API, model, test fixture hoặc generated source?
- Module nào được triển khai độc lập?
- Module nào phụ thuộc module nội bộ khác?
- Module nào chỉ build khi release hoặc profile đặc biệt?
- Có dependency cycle hoặc module được resolve từ binary bên ngoài không?

Ví dụ:

```text
            :web
              |
              v
           :service
           /      \
          v        v
       :domain   :repository
          ^          |
          |          v
       :common    JDBC driver

    :legacy-importer ---> :common
```

Sơ đồ chỉ là ví dụ. Dependency graph thực tế phải lấy từ build tool và resolved configuration.

### Liên hệ với phân tích liên phương thức

Source ở module web có thể đi qua service và repository tới JDBC sink. Nếu scanner chỉ quét repository, nó có thể thấy sink nhưng **không thấy source/caller**. Nếu chỉ quét web, nó có thể thấy source nhưng **không thấy sink**.

Với nullness, contract trả về từ domain có thể ảnh hưởng caller ở service. Một module không đổi vẫn có thể nhận finding mới khi dependency thay đổi.

## 9. Phân loại phạm vi mã: source, test, generated, vendor

Không phải tất cả file Java đều có cùng vai trò.

| Loại mã | Ví dụ | Câu hỏi khi đưa vào analyzer |
|---|---|---|
| Production source | src/main/java | Có thuộc phạm vi chính không? |
| Test source | src/test/java | Quét riêng hay dùng làm fixture? |
| Integration test | src/it/java | Có chứa cấu hình/code gần production không? |
| Generated source | build/generated, target/generated-sources | Có cần quét hay source gốc đã được kiểm? |
| Vendor/third-party | lib, source bundle | Có source/license/quality và có cần phân tích không? |
| Decompiled source | Xuất từ JAR | Không nhầm với source gốc đã build |
| Migration/script | SQL, XML, shell | Rule Java có bao phủ không? |
| Example/sample | examples, demo | Có nằm trong artifact release không? |

### Generated code cần xử lý có chủ đích

- Có thể phân tích source gốc và coi generated code là artifact trung gian.
- Có thể cần quét generated code nếu nó được đóng gói và có rủi ro riêng.
- Tránh báo hàng nghìn finding lặp từ generator mà không có hướng sửa ở source.
- Nếu exclude generated source, ghi **đường dẫn và lý do**, không exclude mơ hồ mọi thư mục có chữ generated nếu trong đó có code viết tay.

### Đừng loại test code máy móc

Test code có thể chứa secret bị commit nhầm, SQL động, command execution, test helper được đóng gói vào artifact hoặc fixture mà analyzer regression suite cần kiểm. Tách profile production/test nếu cần, nhưng giữ rõ **scope và mục tiêu của từng profile**.

## 10. Source roots, generated source và classpath thực tế

Một analyzer có thể cần source roots, generated source roots, Java language level, classpath/module path, annotation processor output, JDK libraries, bytecode, dependency JAR, framework metadata hoặc custom model.

Thiếu classpath có thể khiến:

- Không resolve được method/type.
- Không nối được call graph.
- Không hiểu override/interface implementation.
- Không nhận diện framework annotation.
- Tạo finding giả hoặc bỏ sót finding.

Dấu hiệu của một lần quét thiếu đầu vào:

- Nhiều lỗi unresolved type/method.
- Module bị báo skipped hoặc no source files.
- Số procedure/class thấp bất thường.
- Finding biến mất sau khi chuyển từ clean build sang incremental build.
- Cảnh báo tập trung ở API của dependency không resolve.

**Không dùng suppression để xử lý unresolved symbols.** Trước hết hãy sửa build/classpath/capture hoặc ghi rõ unsupported scope.

## 11. Khảo sát bytecode và artifact được phát hành

Một dự án có thể có JAR chính, JAR test, shaded/fat JAR, WAR/EAR, plugin JAR nạp động hoặc artifact sinh trong release profile khác CI.

Hỏi:

1. Artifact nào thực sự được deploy?
2. Artifact có được shade/relocate/obfuscate không?
3. Có generated class hoặc bytecode weaving/instrumentation không?
4. Có code được tải qua plugin/reflection không?
5. Analyzer chạy trên source trước hay bytecode sau build?
6. Bytecode nào được lưu làm bằng chứng?

Source analysis thường giữ comment, tên biến, cấu trúc cú pháp và annotation. Bytecode analysis có thể bao phủ class đã compile khi source không có sẵn, nhưng cần mapping và mô hình JVM/metadata phù hợp.

Một lần source scan thành công **không chứng minh** mọi JAR trong release đã được quét. Một lần bytecode scan thành công **không tự chứng minh** source/generated source đã được kiểm theo mọi rule cần thiết.

## 12. Tìm các công cụ phân tích đang được dùng

Kiểm tra cấu hình, build plugin, CI scripts và báo cáo để lập inventory:

| Công cụ/nhóm | Trọng tâm thường gặp | Cần xác minh |
|---|---|---|
| **Checkstyle** | Quy ước/style và cấu trúc source | Ruleset, suppression, severity, source roots |
| **PMD** | Code patterns, bug-prone patterns, design rules | Rule set, custom rules, exclusions |
| **SpotBugs** | Phân tích bytecode và bug patterns | Class files, auxiliary classpath, effort/threshold |
| **Error Prone** | Kiểm tra Java trong compile | Compiler integration, javac/JDK compatibility |
| **NullAway** | Nullness checking theo cấu hình | Annotation/package settings |
| **Sonar analysis** | Nhiều loại issue và quality gate | Server profile, scanner version, branch/new-code policy |
| **CodeQL** | Query trên database mã, data flow/taint, rule packs | Database extraction, query pack, source/sink models |
| **Infer** | Checker phân tích liên thủ tục/abstract state | Capture build, checker/profile và Java support |

Đây là **nhóm ví dụ**, không phải yêu cầu dự án phải cài tất cả. Mỗi công cụ có phạm vi và cơ chế khác nhau; không thể suy ra hai rule cùng tên có semantics giống nhau.

### Tìm dấu vết cấu hình

- Plugin/dependency trong POM hoặc Gradle.
- File cấu hình riêng của tool.
- Script gọi CLI.
- Job CI và image/tool installer.
- Report JSON/XML/SARIF hoặc dashboard.
- Rule ID trong suppression/annotation.
- Server-side profile hoặc biến CI.

**Không chỉ dựa vào tên file.** Cấu hình có thể được truyền qua CLI, biến CI hoặc profile phía server.

## 13. Kiểm kê rule, profile và severity

Với mỗi công cụ, lập bảng:

| Trường | Nội dung cần thu |
|---|---|
| Tool/version | Engine, plugin, CLI |
| Profile/ruleset | Tên và revision/digest |
| Rule ID | ID ổn định nếu công cụ cung cấp |
| Enabled/disabled | Trạng thái hiệu lực |
| Severity/priority | Mức và cách ánh xạ sang policy |
| Scope | Module, file, source set, bytecode |
| Source/sink/model | API và framework được hiểu |
| Suppression | Cơ chế, phạm vi, lý do |
| Baseline | Revision và cách xác định finding cũ |
| Gate | Điều kiện PASS/FAIL |
| Owner | Nhóm chịu trách nhiệm |

### Rule khai báo không có nghĩa đã chạy

Một rule có thể nằm trong file cấu hình nhưng profile khác override; được bật nhưng không có file thuộc scope; chạy local nhưng không chạy CI; có finding thô nhưng bị baseline/suppression ẩn; hoặc có report nhưng task CI không dùng report đó để đánh giá gate.

Hãy ghi **effective configuration** và bằng chứng của lần chạy, không chỉ file config.

## 14. Khảo sát suppression, baseline và waiver

Trong dự án cũ có thể tồn tại annotation suppression trong Java, comment suppression theo tool, file exclusion/ignore pattern, baseline từ một lần quét, finding được đánh dấu false positive trong dashboard hoặc waiver/accepted risk có ticket/ngày hết hạn.

| Cơ chế | Ý nghĩa | Rủi ro |
|---|---|---|
| Suppression tại code | Ẩn finding trong phạm vi annotation hỗ trợ | Có thể lan sang finding mới ở cùng vùng |
| File/path exclusion | Không phân tích phần mã đó | Có thể bỏ qua lỗi thật |
| Baseline | Phân biệt finding cũ với finding mới | Có thể hấp thụ finding mới nếu cập nhật tùy tiện |
| False-positive disposition | Ghi nhận finding đã được xác minh là sai theo rule | Cần bằng chứng và rule revision |
| Accepted-risk waiver | Chấp nhận rủi ro còn tồn tại trong thời hạn | Không biến lỗi thành FP hay FIXED |

Với từng nhóm suppression/waiver, hỏi:

- Ai tạo và ai duyệt?
- Áp dụng cho rule/finding nào?
- Phạm vi là biểu thức, method, file hay package?
- Có lý do và bằng chứng không?
- Có issue sửa hoặc ngày review không?
- Có hết hạn/gia hạn không?
- Khi nâng tool/rule, finding có được đánh giá lại không?

Một dự án có nhiều suppression không nhất thiết có chất lượng thấp; nhưng **suppression vô chủ, không có lý do và không có thời hạn** là dấu hiệu cần điều tra.

## 15. Khảo sát CI: lệnh nào chạy ở đâu?

Vẽ lại pipeline hiện tại:

```text
Pull request
    |
    v
Checkout + JDK setup
    |
    v
Dependency resolution
    |
    v
Build selected modules
    |
    +------> Unit tests
    |
    +------> Static analysis
                 |
                 v
            Report export
                 |
                 v
           Baseline/gate
                 |
                 v
            PR status
```

Với từng job, ghi trigger (PR/push/nightly/release/manual), branch/path filters, runner image/OS/JDK, build command và working directory, module/task, analyzer command/profile/version, cache/incremental mode, timeout/memory budget, report artifact/retention, exit code/skip handling và điều kiện gate.

PR scan có thể chỉ phân tích changed code hoặc module liên quan; release scan có thể full scan. Cần ghi rõ **detection scope**, **reporting scope** và **gate scope**. Không nói “CI đã quét toàn dự án” nếu task graph không chứa tất cả module.

## 16. Tái dựng lệnh chạy thực tế

Một runbook khảo sát có thể dùng mẫu:

```text
Working directory: repository root
OS: Linux runner image EXAMPLE_IMAGE
JDK: EXAMPLE_JDK_VENDOR_BUILD
Commit: EXAMPLE_GIT_SHA
Build command:
  ./gradlew --no-daemon clean :app:classes
Analyzer command:
  ./gradlew --no-daemon :app:spotbugsMain
Profile:
  EXAMPLE_RULE_PROFILE_REVISION
Scope:
  :app main source/classes
Completion:
  COMPLETE / INCOMPLETE (record actual status)
```

Các giá trị EXAMPLE là placeholder. Thay bằng **giá trị quan sát được**, không suy đoán.

Khi developer cần chạy lại:

1. Checkout đúng commit.
2. Kiểm tra working tree sạch hoặc áp đúng patch.
3. Dùng đúng JDK/toolchain.
4. Resolve đúng dependency và profile.
5. Chạy đúng task/CLI và working directory.
6. Giữ nguyên mode full/incremental khi so kết quả.
7. Thu report/log và kiểm tra trạng thái hoàn thành.

Lệnh gợi ý ngắn hơn không thay thế exact invocation nếu kết quả đang được điều tra.

## 17. Đo trạng thái hiện tại trước khi thêm rule mới

Chạy hoặc thu thập một **baseline scan** có kiểm soát:

- Chọn commit đại diện, ví dụ nhánh release đang được duy trì.
- Dùng build và scope được xác nhận.
- Pin tool/rule profile/version.
- Lưu raw findings trước baseline/suppression nếu policy cho phép.
- Ghi module/file/procedure đã phân tích.
- Ghi timeout, unresolved symbols và phần bị skip.
- Lưu report, log và manifest.

Không tạo baseline từ run **INCOMPLETE** hoặc profile chưa biết.

### Baseline không phải danh sách lỗi đã được chấp nhận

Baseline có thể chỉ nói “finding này đã tồn tại tại snapshot X”. Nó không tự có nghĩa finding là false positive, rủi ro đã được chấp nhận, có kế hoạch sửa hoặc finding không còn liên quan.

Hãy phân loại finding trước khi dùng baseline để chặn **new findings**.

## 18. Triage finding trước khi quyết định bật gate

Không cần triage mọi finding trong lần khảo sát đầu tiên, nhưng cần chọn mẫu đại diện:

1. Finding mức nghiêm trọng cao.
2. Finding ở module cốt lõi.
3. Finding source-to-sink bảo mật.
4. Finding nullness/resource.
5. Finding bị suppress nhiều lần.
6. Finding mới xuất hiện do rule/model mới.
7. Finding có trace dài hoặc nhiều callee.
8. Finding ở generated/legacy/vendor code.

Với từng mẫu, xác định true positive, false positive, needs investigation, out of scope/unsupported hoặc accepted risk. Không gộp needs investigation vào FP chỉ vì chưa tái hiện được.

## 19. Phân biệt coverage với số lượng finding

Một scan có 5 finding không tự tốt hơn scan có 50 finding. Cần biết scan đã xử lý gì.

| Chỉ số | Câu hỏi |
|---|---|
| Module planned vs completed | Có module nào bị bỏ? |
| Source files/procedures captured | Có đủ code để phân tích? |
| Classpath resolution | Có unresolved types/methods? |
| Rule enabled count | Các rule trọng yếu có thực sự bật? |
| Entry points | Các luồng ứng dụng chính có được xét? |
| Generated/vendor exclusions | Những phần nào không thuộc scope? |
| Timeout/incomplete count | Có phân tích bị dừng giữa chừng? |
| Raw vs visible findings | Có filter/baseline/suppression? |

Ví dụ:

```text
Run A:
  18 modules planned
  18 modules completed
  required rules enabled
  0 raw findings
  status COMPLETE

Run B:
  18 modules planned
   3 modules captured
   5 modules skipped
  remaining modules not selected
  0 visible findings
  status INCOMPLETE
```

Hai report không thể được diễn giải giống nhau. Run B **không cung cấp bằng chứng** rằng 18 module không có lỗi.

## 20. Lập lộ trình áp dụng theo giai đoạn

| Giai đoạn | Việc làm | Tiêu chí đi tiếp |
|---|---|---|
| **0. Khảo sát** | Build map, scope, rule inventory, CI map | Có baseline scan hoàn chỉnh và lệnh tái chạy |
| **1. Advisory** | Chạy rule mới, hiển thị finding, chưa chặn toàn bộ | Có mẫu triage, owner và ước lượng noise |
| **2. New-code gate** | Chặn finding mới theo rule/priority đã chọn | Baseline/fingerprint đáng tin; scan hoàn tất |
| **3. Mở rộng** | Thêm module/rule, giảm backlog theo kế hoạch | Performance và precision phù hợp |
| **4. Duy trì** | Full scan định kỳ, rà soát waiver, nâng rule/tool | Có người sở hữu, metric và lịch review |

### Vì sao bắt đầu bằng advisory?

Advisory giúp nhóm thấy rule nào phù hợp với codebase, finding nào có nhiều FP do framework/model, module nào chưa build/capture được, CI mất thêm bao nhiêu thời gian và các đội cần bao lâu để triage/sửa.

Advisory không nên kéo dài vô hạn. Cần **mốc review và quyết định** chuyển sang gate hoặc điều chỉnh rule.

## 21. Chọn new-code gate và quản lý nợ cũ

```text
Full scan raw findings
        |
        v
Compare with reviewed baseline
        |
        +--> Existing findings --> backlog/owner
        |
        +--> New findings ------> policy gate
```

Điều kiện:

- Baseline tạo từ scan đầy đủ.
- Finding matching đủ ổn định qua refactor.
- Rule/profile revision được ghi.
- Suppression/waiver được phân biệt với baseline.
- New finding ở call site bị ảnh hưởng bởi dependency change vẫn được xem xét, dù dòng code caller không đổi.

Không nên tự thêm tất cả finding mới vào baseline khi CI fail. Một lần cập nhật baseline cần diff danh sách finding, phân loại finding mới, owner/lý do, review phù hợp và revision/snapshot tạo baseline.

## 22. Tích hợp mà không phá build cũ

Trước khi thêm analyzer vào lifecycle chính:

- Xác nhận build chạy trong môi trường CI sạch.
- Đo thời gian build hiện tại và thời gian analyzer.
- Kiểm tra task analyzer có yêu cầu compile/capture riêng.
- Xác định output report và đường dẫn artifact.
- Kiểm tra task có ảnh hưởng thứ tự compile/test/package.
- Đảm bảo scanner lỗi thì CI nhận được exit status phù hợp.
- Xác định cách chạy analyzer local trong IDE hoặc terminal.

### Tránh phụ thuộc bytecode cũ

Nếu task analyzer đọc thư mục class output nhưng compile task bị skip vì Gradle cache hoặc task graph không liên kết, analyzer có thể đọc **bytecode cũ**. Cần xác định dependency giữa analyzer task và compile task, kiểm input/output tracking, có clean/full run định kỳ và ghi hash/version artifact.

Không nên dùng clean như giải pháp vĩnh viễn cho mọi lần chạy nếu nó làm CI quá chậm; hãy cấu hình task graph và cache đúng trước.

## 23. Xác định ngân sách hiệu năng và tài nguyên

Trước khi áp gate rộng, đo:

- Wall-clock time.
- CPU time/utilization.
- Peak RSS/memory.
- Disk/database size.
- Số module/file/procedure.
- Thời gian build/capture riêng với analysis.
- Thời gian xuất report.
- Timeout và số phần incomplete.

Ví dụ ngân sách ban đầu:

```text
PR analysis budget (example only):
  build + capture: tracked separately
  analyzer wall time: target <= 4 minutes
  memory: within runner limit
  required modules: all completed
  timeout: INCOMPLETE, never PASS
  nightly full scan: broader scope
```

Ngân sách thực tế cần dựa trên runner và dự án. Không dùng ngưỡng ví dụ làm chuẩn chung.

Nếu dự án quá lớn, có thể quét module theo dependency group, dùng PR scan hẹp và nightly full scan, tách rule nhanh với rule global/interprocedural, dùng cache có invalidation được kiểm chứng. Nhưng phải ghi **coverage trade-off**; quét một phần không được báo cáo như full scan.

## 24. Rủi ro phổ biến khi đưa static analysis vào legacy project

| Rủi ro | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Build không tái lập | Local và CI ra artifact khác | Pin JDK/dependencies/toolchain |
| Thiếu classpath | Unresolved symbols, findings bất thường | Sửa build/capture và dependency resolution |
| Module bị bỏ sót | Task graph không chứa module | Đối chiếu release artifact và scan scope |
| Generated code nhiễu | Finding lặp hàng loạt | Phân loại source gốc/generated, exclude có chủ đích |
| Rule quá rộng | FP nhiều, developer bỏ qua | Tinh chỉnh source/sink/model và fixture |
| Rule quá hẹp | Positive control không được phát hiện | Mở rộng model và test liên phương thức |
| Baseline không tin cậy | Finding mới tự thành cũ | Review baseline và scan completion |
| Suppression vô chủ | Warning biến mất không giải thích | Inventory, owner, reason, expiry |
| CI timeout | Report rỗng hoặc partial | INCOMPLETE gate và phân bổ budget |
| Incremental capture thiếu | Clean scan và incremental scan khác mạnh | Kiểm task dependency/cache invalidation |
| Server profile drift | Local/CI khác rule | Pin revision/digest effective config |
| Secret trong log | Token xuất hiện trong command/output | Redaction và secret manager |

## 25. Mẫu hồ sơ khảo sát dự án cũ

Một bản bàn giao có thể dùng mẫu:

```markdown
# Legacy static-analysis adoption survey

## Repository/build
- Repository / commit:
- Working tree state:
- Build systems:
- Build entry points:
- JDK/toolchain per module:
- Dependency resolution:
- Generated source:
- Release artifacts:

## Module and code scope
- Modules planned:
- Modules built:
- Modules scanned:
- Production/test/generated/vendor roots:
- Include/exclude patterns:
- Bytecode/source mode:
- Known unscanned areas:

## Existing analysis
- Tools and versions:
- Rule profiles/revisions:
- Enabled/disabled rules:
- Source/sink/library models:
- Baseline revision:
- Suppressions and waivers:
- Current quality gates:

## CI/reproducibility
- CI jobs/triggers:
- Exact commands and working directories:
- Runner image/OS/JDK:
- Cache/incremental behavior:
- Time/memory budgets:
- Reports/log artifacts:
- Completion/skip/timeout status:

## Baseline findings
- Raw findings:
- Visible findings:
- New/existing:
- Sample triage:
- False positives confirmed:
- Needs-investigation:
- Accepted risks:

## Adoption plan
- Advisory scope:
- New-code gate:
- Rollout owners:
- Performance budget:
- Review date:
- Open questions:
```

Các trường chưa biết phải ghi **UNKNOWN/NOT VERIFIED**, không điền bằng suy đoán. Hồ sơ phải liên kết với commit và lần chạy tạo dữ liệu.

## 26. Ví dụ khảo sát repository nhiều năm tuổi

Giả sử repository có:

```text
legacy-platform/
  pom.xml
  settings.gradle
  modules/
    web/
    service/
    repository/
    batch-import/
  legacy/
    build.xml
  scripts/
    release.sh
  .github/workflows/
```

CI PR chạy Gradle cho web, service, repository; release script gọi Ant để build legacy rồi đóng gói cùng artifact.

### Những phát hiện từ khảo sát

1. batch-import có trong build graph nhưng không nằm trong PR analyzer task.
2. legacy chỉ được compile ở release, chưa có static analysis job.
3. repository dùng JDBC wrapper nội bộ chưa có source/sink model.
4. service dùng JDK toolchain khác JDK chạy Gradle.
5. Một profile CI tắt rule resource leak do quá nhiều warning.
6. Baseline được tạo từ scan chỉ gồm ba module, nhưng dashboard ghi tên full scan.

### Kế hoạch phù hợp

- Xác minh release build và đưa legacy vào build/capture riêng.
- Bổ sung wrapper model và positive/negative fixture cho JDBC.
- Tách rule resource leak thành advisory, triage mẫu finding.
- Tạo baseline mới từ scope đã xác minh; không kế thừa nhãn full cũ.
- Chạy nightly full scan cho tất cả module và PR gate cho nhóm rule đã ổn định.
- Ghi rõ module chưa hỗ trợ cho đến khi build/capture đạt.

**Các dữ kiện và tên module trong tình huống này hoàn toàn giả lập.** Mục đích là minh họa chênh lệch giữa build graph, release artifact và scan scope.

## 27. Bài tập tự kiểm tra

Với mỗi tình huống, hãy nêu **bằng chứng cần thu**, **rủi ro nếu kết luận sớm** và **bước tiếp theo**.

### Bài A — Chỉ thấy một POM

Repository có POM ở root. Có đủ kết luận toàn bộ dự án được build bằng Maven không?

### Bài B — Plugin đã khai báo

POM có plugin SpotBugs nhưng CI report không có finding. Cần kiểm tra những gì trước khi kết luận rule không phát hiện lỗi?

### Bài C — Gradle task tồn tại

spotbugsMain xuất hiện trong tasks all, nhưng không thấy trong log job PR. Có thể nói PR đã chạy SpotBugs không?

### Bài D — Module release-only

Một module chỉ được build từ release script bằng Ant. Vì sao chỉ khảo sát Gradle build là thiếu?

### Bài E — JDK khác nhau

Gradle chạy trên JDK 21 nhưng module compiler toolchain dùng JDK 17. Nên ghi version nào trong hồ sơ?

### Bài F — Generated source

Một thư mục generated-sources chứa class được đóng gói vào JAR. Có nên exclude toàn bộ mà không kiểm tra không?

### Bài G — Classpath thiếu

Analyzer báo nhiều unresolved methods trong framework. Có nên suppress các finding phát sinh không?

### Bài H — Scan bằng 0

Job ghi 0 finding nhưng 5/18 module bị skip. Trạng thái nên là gì?

### Bài I — Baseline cũ

Baseline được tạo từ scan chỉ quét web và service, nhưng nay dùng cho full repository. Rủi ro nào xuất hiện?

### Bài J — Rule bị tắt

Một rule bảo mật được tắt ở CI nhưng vẫn bật trong file config Git. Vì sao effective config quan trọng?

### Bài K — Source-to-sink

Source nằm ở web, sink ở repository. Nếu chỉ scan repository, điều gì có thể xảy ra?

### Bài L — Suppression

Một package có nhiều suppression không owner và không lý do. Hãy đề xuất cách inventory và xử lý.

### Bài M — New-code gate

Dự án cũ có 2.000 finding. Vì sao có thể bắt đầu bằng gate cho finding mới, và điều kiện nào phải có trước?

### Bài N — Incremental build

Analyzer đọc class files nhưng compile task được skip vì UP-TO-DATE. Cần kiểm tra gì để tránh đọc bytecode cũ?

### Bài O — Local và CI khác nhau

Developer không thấy finding ở local, CI có finding. Hãy nêu ít nhất sáu nguyên nhân có thể.

### Bài P — Release artifact

PR scan quét source của ba module, nhưng release JAR còn chứa một plugin JAR tải động. Cần khảo sát thêm gì?

### Bài Q — Full scan không hoàn tất

Nightly scan timeout sau khi xử lý 70% module. Có thể tạo baseline từ report partial không?

### Bài R — Công cụ khác nhau

PMD và SpotBugs báo số lượng khác nhau. Có thể kết luận một công cụ kém hơn không?

### Bài S — Advisory kéo dài

Team đã bật advisory sáu tháng nhưng không có người triage hoặc mốc review. Vấn đề của rollout là gì?

### Bài T — Hồ sơ bàn giao

Hãy liệt kê ít nhất tám nhóm dữ liệu cần có trong legacy adoption survey.

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Không.** Có thể còn Gradle/Ant/script hoặc build con. Kiểm release script, CI và module entry points. |
| **B** | Kiểm task execution, plugin execution binding, active profile, scope, bytecode/classpath, rule enabled, log và completion. |
| **C** | **Không.** Task tồn tại không chứng minh đã chạy. Kiểm task graph, condition, job command và log. |
| **D** | Release artifact có thể chứa module không xuất hiện trong Gradle build; cần theo dõi build thật và phạm vi artifact. |
| **E** | Ghi cả JDK chạy Gradle (21) và JDK compiler toolchain (17), cùng version/module áp dụng. |
| **F** | **Không.** Phải xác định nguồn sinh, artifact inclusion và khả năng sửa ở source generator; exclude có lý do và scope hẹp. |
| **G** | **Không.** Trước tiên sửa classpath/build/capture và xác minh type resolution; suppression sẽ che vấn đề đầu vào. |
| **H** | **INCOMPLETE**, không được coi là scan sạch hoặc tạo baseline đầy đủ. |
| **I** | Finding trong module chưa từng quét có thể bị coi nhầm là mới hoặc baseline không đại diện full scope. Tạo baseline mới sau scan complete. |
| **J** | CLI/server override có thể thắng config trong Git; phải ghi effective config của run thực tế. |
| **K** | Có thể thấy sink nhưng thiếu source/caller, dẫn đến bỏ sót taint path; cần scope liên module hoặc model phù hợp. |
| **L** | Inventory theo rule/path/reason/owner, xác minh FP hay accepted risk, thu hẹp suppression, thêm expiry/review và test hồi quy. |
| **M** | Giảm gián đoạn do legacy debt; cần baseline đáng tin, scan complete, finding matching ổn định, rule profile pin và quy trình review new findings. |
| **N** | Kiểm task dependency, input/output tracking, cache invalidation, artifact hash; so incremental với clean/full scan. |
| **O** | Commit/dirty state, JDK/toolchain, dependencies/classpath, active profile, scope/module, build task, analyzer version, baseline/suppression, cache và completion. |
| **P** | Xác định plugin JAR, nguồn, build/resolve, version, entry point, scan scope và cách nạp dynamic/reflection; kiểm artifact thực. |
| **Q** | **Không** dùng làm baseline đầy đủ. Ghi partial/incomplete, hoàn tất phần còn thiếu rồi mới tạo baseline. |
| **R** | **Không.** Khác biệt có thể do thuộc tính, rule set, scope và semantics khác nhau; phải so cùng rule/ground truth. |
| **S** | Advisory thiếu owner, triage và mốc review không tạo chuyển đổi; cần metric, deadline và quyết định gate/điều chỉnh. |
| **T** | Build system/entry points, JDK/toolchain, module graph, source scope, dependencies/classpath, generated/vendor code, tools/rules, baseline/suppression, CI commands, completion, reports và adoption plan. |

## 28. Checklist trước khi bật quality gate cho dự án cũ

### Build và đầu vào

1. Đã xác định mọi build system và release entry point?
2. Đã pin wrapper, JDK/toolchain và compiler language level?
3. Đã lập dependency graph và resolved classpath?
4. Đã xác định generated source, annotation processors và code vendor?
5. Đã biết artifact thực sự được release/deploy?
6. Đã tái lập được build trong CI sạch?

### Phạm vi và rule

7. Đã liệt kê module/source roots/test roots?
8. Đã ghi include/exclude và lý do?
9. Đã xác minh bytecode/source scan mode?
10. Đã kiểm effective rule profile và các override?
11. Đã kiểm source/sink/library model và các rule quan trọng?
12. Đã inventory baseline, suppression và waiver?

### CI và governance

13. Đã lưu exact command, working directory và runner image?
14. Đã xác minh task thực sự chạy, không chỉ tồn tại?
15. Đã phân biệt COMPLETE/INCOMPLETE/SKIPPED?
16. Đã có report/log artifact và manifest?
17. Đã triage mẫu finding và ước lượng false-positive noise?
18. Đã đo wall time, memory và budget?
19. Baseline có được tạo từ scan đầy đủ và được review?
20. Có owner, lịch review và lộ trình advisory → gate?

**Ghi nhớ:** Áp dụng phân tích tĩnh cho dự án cũ bắt đầu bằng **khảo sát thực tế**, không bắt đầu bằng việc bật mọi rule. Hãy xác định **build nào tạo artifact nào, mã nào được quét, rule nào thực sự chạy, finding nào bị lọc và CI có hoàn tất hay không**. Khi bản đồ này đáng tin, nhóm mới có thể tạo baseline, chọn rule phù hợp, đặt gate cho mã mới và mở rộng coverage mà không nhầm **thiếu phân tích** với **không có lỗi**.
