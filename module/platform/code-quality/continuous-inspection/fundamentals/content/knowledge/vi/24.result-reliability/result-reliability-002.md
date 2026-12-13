# Giữ đúng mã nguồn, bytecode, báo cáo và cấu hình của cùng một lần build

Kết quả phân tích chất lượng mã chỉ đáng tin khi các đầu vào liên quan mô tả cùng một trạng thái build. Với dự án Java, scanner có thể cần source code, bytecode đã biên dịch, test execution, báo cáo coverage, đường dẫn module và cấu hình phân tích. Nếu source đến từ commit này nhưng bytecode hoặc JaCoCo report đến từ build khác, scanner có thể đưa ra issue sai vị trí, bỏ qua mã, tính coverage không chính xác hoặc đánh giá quality gate dựa trên dữ liệu không đồng nhất.

Nguyên tắc cốt lõi là **giữ source, bytecode, test reports, coverage reports và cấu hình trong cùng một build context có thể truy vết**. Một commit SHA giống nhau là điều kiện quan trọng nhưng chưa đủ: JDK, compiler options, dependency lockfile, generated sources, build flags, test suite và cấu hình scanner cũng có thể làm thay đổi kết quả. Nhóm cần xác định build identity, ghi nhận provenance của từng artifact và xác minh chúng trước khi scanner nhập dữ liệu.

Trong module **Continuous Inspection Fundamentals**, điều này bảo vệ độ tin cậy của coverage, duplication, complexity, rule findings và quality gate. Mục tiêu là để mỗi kết luận của scanner có thể truy ngược về đúng source revision, binary, report, toolchain và cấu hình đã tạo ra nó.

## 1. Vì sao các đầu vào phải thuộc cùng một lần build?

Một lần phân tích Java thường kết hợp nhiều loại dữ liệu:

- **Source code:** các file `.java`, source được sinh tự động và source root của module.
- **Bytecode:** các file `.class` được compiler tạo từ source và dependency tương ứng.
- **Test execution:** kết quả unit test, integration test và dữ liệu thực thi của test runner.
- **Coverage report:** dữ liệu JaCoCo được ánh xạ từ execution data về class và source.
- **Build metadata:** module, source set, compiler options, JDK, dependency và generated source.
- **Analysis configuration:** project key, source/binary paths, exclusions, rule profile, baseline và scanner settings.

Các đầu vào có quan hệ với nhau. Bytecode là kết quả biên dịch source dưới một toolchain và tập dependency cụ thể. Coverage được tạo khi test thực thi bytecode đó. XML report ánh xạ kết quả về class và source. Scanner dùng những dữ liệu này để hiểu cấu trúc, vị trí và mức độ kiểm thử của mã.

Nếu các thành phần không khớp, lỗi có thể không làm pipeline thất bại ngay. Scanner đôi khi vẫn hoàn tất nhưng bỏ qua report, không ánh xạ được source hoặc hiển thị measures bất thường. Vì vậy, cần xác minh tính nhất quán thay vì chỉ kiểm tra task exit code.

### 1.1. Ví dụ source và bytecode không cùng revision

Giả sử:

```text
Build A:
  commit = 7f3a91c
  source = PaymentService.java (revision A)
  bytecode = PaymentService.class (compiled from revision A)
  coverage = jacoco-A.xml

Build B:
  commit = c82d440
  source = PaymentService.java (revision B)
  bytecode = PaymentService.class (compiled from revision B)
  coverage = jacoco-B.xml
```

Nếu scanner checkout source của B nhưng nhận bytecode và coverage của A, nó đang phân tích một tổ hợp chưa từng được build/test như vậy. Ví dụ, B thêm một nhánh `if` nhưng bytecode A chưa có nhánh đó; report A không thể chứng minh nhánh mới đã được test. Scanner có thể báo thiếu bytecode, không nhận diện đúng line hoặc tính coverage không phản ánh revision B.

### 1.2. Cùng commit vẫn có thể tạo kết quả khác

Ngay cả khi source SHA giống nhau, build có thể khác vì:

- JDK hoặc compiler version khác.
- Compiler flags hoặc annotation processor khác.
- Dependency được resolve sang phiên bản khác do thiếu lock/verification.
- Generated source thay đổi theo environment hoặc input ngoài Git.
- Test suite hoặc test configuration khác.
- Feature flags, system properties hoặc environment variables khác.
- Exclusions, source roots, report paths hoặc scanner settings khác.
- Phiên bản scanner/analyzer hoặc quality profile thay đổi.

Do đó, commit SHA là một phần của build identity, không phải toàn bộ build identity.

## 2. Xây dựng khái niệm build identity

Build identity là tập định danh và metadata đủ để xác định đầu vào, công cụ và cấu hình của một lần build. Không có một schema chung bắt buộc cho mọi hệ thống, nhưng một manifest có thể ghi các trường sau:

| Thành phần | Thông tin nên ghi |
|---|---|
| Source | Repository, commit SHA, tree state, submodule revisions |
| Build run | Pipeline ID, run ID, attempt, job ID, thời điểm bắt đầu/kết thúc |
| Toolchain | JDK vendor/version, Gradle wrapper, compiler version và flags |
| Dependencies | Lockfile/verification metadata, dependency graph hoặc checksum manifest |
| Build inputs | Build properties, source sets, generated-source inputs và non-secret flags |
| Test | Test tasks/suites, framework version, test result identifiers |
| Coverage | JaCoCo version, execution data identity, XML report path và digest |
| Binary | Class output directories, module mapping và digest/manifest |
| Analysis | Scanner version, project key, source/binary paths, exclusions và report paths |
| Quality policy | Profile/rule configuration, baseline/reference branch và gate definition nếu có revision |

Một build ID có thể là ID do CI cấp hoặc ID nội bộ được tạo từ các metadata đã chuẩn hóa. Điều quan trọng là mọi artifact được tạo hoặc chuyển qua pipeline đều có thể liên kết về cùng build ID.

### 2.1. Commit SHA và build ID giải quyết hai vấn đề khác nhau

- Commit SHA nhận diện nội dung Git tại một revision.
- Build ID nhận diện lần thực thi cụ thể với toolchain, dependency, flags và môi trường của lần đó.

Một commit có thể được build nhiều lần với JDK, dependency cache hoặc cấu hình khác nhau. Mỗi lần cần có build/run identity riêng để so sánh và điều tra.

### 2.2. Không ghi secret vào manifest

Manifest chỉ nên lưu metadata không nhạy cảm. Không ghi token, mật khẩu, private key hoặc giá trị secret vào file provenance. Nếu cần xác nhận một cấu hình bí mật đã được chọn, chỉ lưu tên secret reference hoặc version identifier không tiết lộ giá trị, theo chính sách tổ chức.

## 3. Source code phải khớp với bytecode

Với Java, scanner có thể dùng source để phân tích cấu trúc và bytecode để hiểu symbol, type, call graph hoặc thông tin cần thiết khác. Đường dẫn bytecode cần trỏ tới output được tạo từ chính source revision và cấu hình build đang phân tích.

### 3.1. Các nguyên nhân gây mismatch

- Scanner checkout commit mới nhưng tải class files từ artifact của commit trước.
- Workspace được tái sử dụng và không xóa class output cũ.
- Module compile task không chạy sau khi source thay đổi do khai báo input/output sai.
- Scanner trỏ tới nhầm `build/classes` của module khác.
- Multi-module build chỉ upload bytecode của một số subproject.
- Generated source được tạo sau compile hoặc scanner dùng source khác với source đã compile.
- Build dùng compiler flags khác với scanner context hoặc binary artifact.

### 3.2. Xác minh class output

Trước khi scanner chạy, xác minh:

1. Checkout SHA đúng với revision của lần phân tích.
2. Compile task đã chạy hoặc output được tái sử dụng từ cache hợp lệ theo input hiện tại.
3. Class directories chứa file `.class` của module cần phân tích.
4. Class output được tạo từ source và generated source tương ứng.
5. Scanner binary path không trỏ nhầm thư mục hoặc module.
6. Không có output cũ còn sót trong workspace.

Ví dụ, scanner Java có thể cần đường dẫn class output tương ứng như `module-a/build/classes/java/main`. Tên property cụ thể tùy scanner/plugin; hãy cấu hình theo tài liệu sản phẩm và cấu trúc Gradle thực tế.

### 3.3. Không compile source khác rồi phân tích source hiện tại

Một pipeline nhiều job đôi khi checkout source ở job scanner nhưng tải bytecode từ job build. Đây là mô hình hợp lệ nếu cả hai job dùng cùng commit và cùng build inputs. Nếu source checkout lại theo branch head đang di chuyển, hoặc build artifact được tạo từ revision khác, scanner có thể kết hợp sai dữ liệu.

Hãy truyền commit SHA/build ID trong artifact manifest và xác minh ở job scanner trước khi dùng class files.

## 4. Test execution và coverage report phải khớp bytecode

Coverage không chỉ là một file XML. Nó là kết quả của test chạy trên class files được instrument hoặc quan sát bởi coverage agent, sau đó được ánh xạ qua execution data và class/source metadata.

Luồng khái niệm:

```mermaid
flowchart TD
    A[Source + generated source] --> B[Compile với toolchain xác định]
    B --> C[Bytecode của build hiện tại]
    C --> D[Unit/integration tests chạy trên bytecode đó]
    D --> E[JaCoCo execution data]
    E --> F[JaCoCo XML report với class/source mapping]
    B --> G[Scanner đọc source và bytecode]
    F --> H[Scanner nhập coverage report]
    G --> I[Analysis task]
    H --> I
```

Nếu test chạy trên bytecode A nhưng XML report được tạo từ execution data B hoặc scanner dùng class output C, coverage mapping có thể sai.

### 4.1. JaCoCo execution data và XML report

JaCoCo agent thu thập dữ liệu thực thi khi JVM chạy test. Task report kết hợp execution data với class files và source directories để tạo report. Cần bảo đảm:

- Agent và JaCoCo report task tương thích.
- Execution data thuộc test run hiện tại.
- Class directories là bytecode được test thực thi.
- Source directories là source tương ứng với bytecode.
- Report XML được tạo sau khi test hoàn tất.
- Scanner import đúng XML report path.

File XML có thể tồn tại nhưng vẫn không hợp lệ nếu class/source mapping sai hoặc execution data rỗng. Cần kiểm tra log và nội dung report, không chỉ kiểm tra file tồn tại.

### 4.2. Unit test và integration test

Nếu coverage cần tổng hợp nhiều test suite, execution data từ các suite phải thuộc cùng build identity và cùng class output. Test chạy trong container/service process riêng cần được instrument và xuất execution data về bước aggregate. Không cộng report từ các build khác nhau chỉ vì chúng có cùng tên module.

### 4.3. Test report cũng cần revision identity

JUnit XML hoặc report khác cần được gắn với commit/build/run. Nếu pipeline tải test report cũ, dashboard có thể hiển thị test pass dù test không chạy trên code hiện tại. Lưu test task ID, report digest, module và run metadata giúp phát hiện trường hợp này.

## 5. Cấu hình build và toolchain là một phần của bằng chứng

Source giống nhau chưa đủ để kết luận binary giống nhau. Compiler và build environment có thể thay đổi bytecode, generated source hoặc test behavior.

### 5.1. JDK và compiler options

Ghi nhận:

- JDK vendor và version.
- Java toolchain version mà Gradle chọn.
- `sourceCompatibility`/`targetCompatibility` hoặc `--release`.
- Compiler flags và annotation processor.
- Encoding và các tùy chọn ảnh hưởng đến compilation.
- Plugin version có tham gia compile hoặc generate source.

Không nên chỉ ghi version Java trên runner nếu Gradle toolchain có thể chọn JDK khác. Ghi cả runtime dùng chạy Gradle và toolchain dùng compile nếu chúng khác nhau.

### 5.2. Dependency resolution

Dependency có thể thay đổi giữa hai build nếu version range, dynamic version hoặc repository state cho phép resolve phiên bản mới. Điều đó có thể làm compile/test khác dù source SHA không đổi.

Nên:

- Dùng dependency locking khi phù hợp.
- Bật dependency verification/checksum theo chính sách.
- Pin plugin và build tool version.
- Lưu lockfile và dependency metadata trong provenance.
- Kiểm soát repository/mirror và tránh phụ thuộc không rõ nguồn.

### 5.3. Build flags và environment

Các property như feature flag, profile, locale, timezone, environment variable hoặc system property có thể thay đổi generated source và test behavior. Ghi lại những giá trị không nhạy cảm có ảnh hưởng đến build. Không đưa secret vào provenance; nếu secret làm thay đổi nội dung build, cần thiết kế để tránh build output phụ thuộc vào secret không thể tái lập.

### 5.4. Generated source

Generated source cần được xem như một phần của source/binary pair. Ghi nhận generator version, schema/template input và output path. Đảm bảo scanner phân tích source đã sinh và bytecode được compile từ đúng source đó. Nếu generated source không được lưu trong Git, artifact hoặc build step cần tái tạo nó một cách nhất quán.

## 6. Cấu hình scanner cũng phải được gắn với build context

Ngay cả khi source, bytecode và report khớp nhau, scanner có thể tạo kết quả khác nếu cấu hình thay đổi.

Các mục cần ghi nhận:

- Scanner/plugin version.
- Project key và module mapping.
- Source roots và test source roots.
- Binary/class directories.
- Coverage report paths.
- Exclusions và inclusions.
- Rule profile và tham số có hiệu lực.
- New-code definition/reference branch/baseline.
- Server-side analyzer version hoặc profile revision nếu hệ thống cung cấp.

### 6.1. Cấu hình trong repository và cấu hình ngoài

Một phần cấu hình có thể nằm trong `build.gradle`, `sonar-project.properties` hoặc workflow YAML. Phần khác có thể nằm trên server như quality profile, gate hoặc project settings. Để tái hiện kết quả, cần biết cả hai phần và thời điểm chúng có hiệu lực.

Nếu profile hoặc gate thay đổi giữa lúc build và lúc server xử lý, ghi nhận revision/version hoặc ít nhất thời điểm và cấu hình áp dụng theo khả năng sản phẩm. Không giả định project key tự nó xác định một cấu hình bất biến.

### 6.2. Exclusions ảnh hưởng tới cách diễn giải measures

Coverage exclusion, source exclusion và duplication exclusion có thể thay đổi scope hoặc denominator. Nếu cấu hình thay đổi, tỷ lệ coverage/duplication có thể thay đổi dù source không đổi. Lưu danh sách hoặc digest của exclusions giúp so sánh các lần phân tích công bằng.

## 7. Build once, analyze the same outputs

Một nguyên tắc hữu ích trong pipeline nhiều job là build một lần rồi chuyển đúng outputs sang bước phân tích. Điều này giảm khả năng job build và job scanner tạo binary khác nhau do môi trường hoặc dependency resolution khác.

Mô hình:

```mermaid
flowchart LR
    A[Checkout revision] --> B[Build/test job]
    B --> C[Bytecode + reports + manifest]
    C --> D[Upload immutable artifacts]
    D --> E[Analysis job]
    E --> F[Verify manifest and digests]
    F --> G[Checkout same source SHA]
    G --> H[Scanner imports exact outputs]
    H --> I[Quality gate for this build]
```

Job scanner cần source để phân tích, nên có thể checkout đúng commit SHA đã ghi trong manifest. Bytecode và reports được tải từ build job. Trước khi scan, xác minh manifest của chúng khớp với source checkout.

### 7.1. Khi nào nên build lại ở job scanner?

Nếu scanner yêu cầu compile trong cùng workspace hoặc plugin quản lý compile task, có thể để scanner job chạy build và scan trong một job. Khi đó, task graph phải đảm bảo compile/test/report chạy đúng thứ tự. Nếu tách job, không nên build lại bytecode một cách độc lập trừ khi toolchain, dependency và mọi build input được cố định và tương thích.

### 7.2. Không trộn output từ nhiều run

Artifact name nên chứa build/run ID hoặc commit prefix. Không tải `latest-coverage.xml` từ storage dùng chung mà không xác minh manifest. Một job chạy muộn có thể ghi đè file cùng tên của run mới.

### 7.3. Artifact immutable

Sau khi upload, không nên ghi đè artifact cùng ID. Nếu cần build lại, tạo artifact mới với run/attempt ID khác. Điều này giữ lịch sử và cho phép xác định chính xác scanner đã dùng dữ liệu nào.

## 8. Manifest provenance cho một lần phân tích

Manifest giúp liên kết các đầu vào và phát hiện mismatch. Ví dụ YAML minh họa:

```yaml
build:
  id: "ci-5812-attempt-1"
  repository: "commerce/order-service"
  commit_sha: "c82d440-full-sha"
  source_tree: "tree-object-id"
  started_at: "2026-12-13T09:00:00Z"

toolchain:
  gradle_wrapper: "8.x"
  gradle_runtime_jdk: "17.x"
  compile_jdk: "17.x"
  compiler_release: "17"

inputs:
  dependency_lock_digest: "sha256:..."
  build_config_digest: "sha256:..."
  generated_source_manifest: "generated-sources.json"

outputs:
  - name: "main-classes"
    path: "service/build/classes/java/main"
    digest: "sha256:..."
  - name: "jacoco-xml"
    path: "service/build/reports/jacoco/test/jacocoTestReport.xml"
    digest: "sha256:..."
  - name: "junit-results"
    path: "service/build/test-results/test"
    digest: "sha256:..."

analysis:
  scanner_version: "pinned-version"
  project_key: "commerce-order-service"
  profile_revision: "profile-revision-if-available"
  baseline: "main"
```

Đây là cấu trúc minh họa, không phải schema bắt buộc. Giá trị phải được tạo từ CI/build tool và không được điền bằng giả định. Có thể dùng JSON, YAML hoặc attestation format chính thức của nền tảng.

### 8.1. Digest giúp xác minh artifact

Có thể tính SHA-256 cho report, class archive hoặc manifest. Khi tải artifact ở job scanner, tính lại digest và so sánh với giá trị đã ghi. Digest giúp phát hiện file bị thay đổi hoặc lấy nhầm, nhưng không chứng minh artifact được tạo từ source đúng nếu build job ban đầu không ghi provenance đáng tin.

### 8.2. Manifest cần được bảo vệ

Manifest được tạo cùng artifact và truyền qua pipeline. Nếu nguồn tạo manifest là job không tin cậy, job phân tích không nên coi nội dung manifest là bằng chứng tin cậy chỉ vì file hợp lệ về cú pháp. Cần xác định nguồn workflow, run ID và commit từ CI platform; kiểm tra metadata với event/API hoặc attestation khi cần.

## 9. Gradle: liên kết compile, test, JaCoCo và scanner

Với Gradle, task graph giúp tạo đầu vào theo thứ tự. Ví dụ khái niệm:

```groovy
plugins {
    id 'java'
    id 'jacoco'
    id 'org.sonarqube' version '<compatible-pinned-version>'
}

tasks.named('test') {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn(tasks.named('test'))
    reports {
        xml.required = true
    }
}

sonar {
    properties {
        property 'sonar.java.binaries',
            layout.buildDirectory.dir('classes/java/main').get().asFile.absolutePath
        property 'sonar.coverage.jacoco.xmlReportPaths',
            layout.buildDirectory.file('reports/jacoco/test/jacocoTestReport.xml')
                .get().asFile.absolutePath
    }
}

tasks.named('sonar') {
    dependsOn(tasks.named('classes'))
    dependsOn(tasks.named('jacocoTestReport'))
}
```

Đây là ví dụ cho một module Java tiêu chuẩn. Property binary/report path và tên task cần được đối chiếu với phiên bản SonarScanner for Gradle và cấu trúc dự án. Nếu dự án có custom source set, generated source hoặc nhiều test suite, phải mở rộng class directories và report inputs tương ứng.

### 9.1. Kiểm tra task graph

```bash
./gradlew sonar --dry-run
```

Lệnh này cho biết các task nào được đưa vào graph và thứ tự dự kiến. Nó không chạy compile/test/report, nên chưa chứng minh output tồn tại hoặc khớp revision.

### 9.2. Chạy build và kiểm tra report

```bash
./gradlew clean test jacocoTestReport sonar --info
```

Trong build thật, kiểm tra log cho biết task nào chạy, task nào up-to-date, report được ghi ở đâu và scanner có nhập report hay không. Nếu `sonar` đã phụ thuộc đúng task, CI có thể gọi task cuối theo cấu trúc chuẩn của dự án; tránh chạy các task theo nhiều job khác nhau mà không truyền artifact và metadata.

### 9.3. Xác minh source/binary paths

Nếu scanner yêu cầu class directories, kiểm tra các thư mục đó có class files tương ứng với source đang phân tích. Không cấu hình một đường dẫn chung quá rộng nếu nó chứa output cũ hoặc bytecode của module khác.

## 10. Multi-module build và aggregate reports

Trong Gradle multi-project, mỗi module có source, class output, test task và report riêng. Root scanner có thể phân tích nhiều module, vì vậy manifest cần ghi mapping module-to-output.

Ví dụ:

| Module | Source | Bytecode | Coverage report |
|---|---|---|---|
| `order-domain` | `order-domain/src/main/java` | `order-domain/build/classes/java/main` | `order-domain/build/reports/jacoco/test/jacocoTestReport.xml` |
| `order-api` | `order-api/src/main/java` | `order-api/build/classes/java/main` | `order-api/build/reports/jacoco/test/jacocoTestReport.xml` |
| `order-service` | `order-service/src/main/java` | `order-service/build/classes/java/main` | `order-service/build/reports/jacoco/test/jacocoTestReport.xml` |

Các đường dẫn chỉ là ví dụ. Điều quan trọng là report, source và bytecode của từng module phải cùng build identity. Nếu dùng aggregate report, task aggregate phải nhận execution data/class/source tương ứng của các module cùng build.

### 10.1. Tránh trộn module output

Hai module có thể có class cùng tên hoặc package tương tự. Nếu scanner trỏ nhầm binary directory, nó có thể ánh xạ source với bytecode không thuộc module đó. Giữ module mapping rõ và kiểm tra project structure.

### 10.2. Module không có coverage

Một module có thể không có test hoặc không thuộc phạm vi coverage. Hãy ghi rõ trạng thái và lý do; không tạo report rỗng rồi coi như coverage 0% hợp lệ nếu thực tế module không tham gia phép đo. Cũng không loại module âm thầm vì làm gate fail.

### 10.3. Submodule và generated source

Nếu repository dùng Git submodule, lưu revision của từng submodule. Nếu build sinh source từ schema hoặc generator, lưu version và input identity. Hai build cùng superproject SHA nhưng submodule hoặc generator input khác vẫn có thể tạo bytecode khác.

## 11. Cấu hình CI nhiều job

Khi build/test và scanner chạy ở các job khác nhau, artifact transfer phải giữ nguyên mối liên hệ giữa các đầu vào.

Một luồng ví dụ:

```mermaid
flowchart TD
    A[Checkout commit SHA] --> B[Capture build manifest]
    B --> C[Compile và test]
    C --> D[JaCoCo XML + JUnit + class outputs]
    D --> E[Compute digests]
    E --> F[Upload immutable artifacts]
    F --> G[Analysis job checkout same SHA]
    G --> H[Download artifacts by run/build ID]
    H --> I[Verify manifest, SHA và digests]
    I --> J[Configure scanner paths]
    J --> K[Submit analysis]
    K --> L[Wait for exact task and quality gate]
```

### 11.1. Build job

Build job cần checkout revision cố định, chọn toolchain và dependency state, compile/test, tạo reports và ghi manifest. Artifact cần bao gồm các output scanner cần dùng và metadata để xác minh.

### 11.2. Analysis job

Analysis job checkout cùng commit SHA, tải đúng artifact của run, kiểm tra manifest/digest, rồi cấu hình scanner với source/binary/report paths tương ứng. Không dùng artifact `latest` hoặc file từ workspace chung mà không xác minh.

### 11.3. Failure policy

Nếu report bắt buộc thiếu, digest không khớp, build ID không khớp hoặc source SHA khác, dừng phân tích hoặc đánh dấu kết quả không hợp lệ theo policy. Không tự thay thế bằng report cũ để làm pipeline pass.

## 12. Reproducible build và giới hạn của nó

Reproducible build là khả năng tạo output giống nhau từ cùng source và build inputs trong điều kiện được kiểm soát. Nó giúp phát hiện sai lệch và tăng độ tin cậy, nhưng không phải dự án nào cũng tạo byte-for-byte identical artifact do timestamp, archive ordering, environment hoặc công cụ.

Ngay cả khi không đạt reproducible build hoàn toàn, nhóm vẫn có thể cải thiện tính tái lập bằng cách:

- Pin Gradle wrapper, JDK, compiler và plugin.
- Khóa dependency và xác minh checksum.
- Chuẩn hóa locale, timezone và build flags liên quan.
- Kiểm soát generated source và schema inputs.
- Tránh dependency vào thời gian hiện tại hoặc network data không được version hóa.
- Lưu build manifest và digest cho các đầu vào/đầu ra quan trọng.
- Dùng artifact immutable giữa các job.

Nếu output digest khác nhau giữa hai build cùng commit, hãy so sánh toolchain, dependency, environment và task inputs trước khi kết luận có sự cố.

## 13. Những dấu hiệu đầu vào không nhất quán

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Scanner báo thiếu bytecode | Compile chưa chạy hoặc binary path sai | Xem task graph và class directories |
| Source được phân tích nhưng issue location bất thường | Bytecode/source revision không khớp | So sánh SHA, build ID và class output provenance |
| Coverage giảm về 0 hoặc thấp bất thường | JaCoCo report thiếu, rỗng hoặc mapping sai | Kiểm tra execution data, XML và source/class directories |
| Coverage cao bất thường sau khi đổi job | Report cũ được tái sử dụng | Kiểm tra run ID, commit SHA và digest |
| Module này nhận coverage của module khác | Aggregate path hoặc class mapping sai | Kiểm tra module manifest và report paths |
| Generated code không được phân tích | Generated source chưa được tạo hoặc source root thiếu | Kiểm tra generator task và scanner source roots |
| Cùng commit nhưng measures khác nhau | JDK, dependency, flags, profile hoặc exclusions thay đổi | So sánh build/analysis manifests |
| Scanner import report thành công nhưng gate sai | Report không khớp bytecode hoặc baseline/config khác | Kiểm tra task identity, profile và new-code definition |
| Build cache trả output không mong muốn | Task inputs/outputs khai báo thiếu hoặc cache key không đầy đủ | Kiểm tra Gradle task model và cache metadata |
| CI chỉ có report từ một module | Artifact collection thiếu subproject | Đối chiếu module inventory và aggregate task |
| Scanner job dùng artifact của run khác | Artifact name/storage selection không duy nhất | Xác minh run ID, artifact ID và manifest |

## 14. Quy trình điều tra khi nghi ngờ mismatch

1. Ghi lại commit SHA và build/run ID của analysis task.
2. Kiểm tra source checkout và submodule revisions.
3. Đọc build manifest để xác định JDK, Gradle, compiler flags và dependency state.
4. Xác minh class output directories và module mapping.
5. Kiểm tra test task nào đã chạy và execution data được tạo từ đâu.
6. Kiểm tra JaCoCo XML có parse được, có class/source mapping và thuộc run hiện tại không.
7. Đối chiếu digest của report/class artifact trước và sau khi chuyển job.
8. Kiểm tra scanner properties, exclusions, source roots, binary paths và profile/baseline.
9. Xem scanner log để biết report được nhập hay bị bỏ qua.
10. Chạy lại build/analysis với đầu vào nhất quán nếu không thể chứng minh provenance.

Không nên chỉ xóa cache hoặc chạy lại scanner mà không lưu bằng chứng. Nếu chạy lại, tạo run/build identity mới và giữ log/artifact của lần trước để so sánh.

## 15. Checklist bảo đảm tính nhất quán của build

- [ ] Source checkout khớp commit SHA đã ghi trong build manifest.
- [ ] Submodule và generated-source inputs được xác định.
- [ ] JDK runtime, compile toolchain và compiler flags được ghi nhận.
- [ ] Gradle wrapper, plugin và dependency state được pin/khóa phù hợp.
- [ ] Bytecode được tạo từ source và build inputs của cùng build ID.
- [ ] Scanner binary paths trỏ đúng class output của từng module.
- [ ] Test reports thuộc test run hiện tại.
- [ ] JaCoCo execution data được tạo khi chạy đúng bytecode.
- [ ] JaCoCo XML được tạo từ đúng execution data, class files và source roots.
- [ ] Scanner import đúng report path và xác nhận report được đọc.
- [ ] Exclusions, profile, baseline và scanner version được ghi nhận.
- [ ] Artifact có build/run ID và digest/provenance.
- [ ] Job scanner checkout đúng source SHA và tải artifact từ đúng run.
- [ ] Không ghép output từ nhiều build hoặc module không tương thích.
- [ ] Report thiếu hoặc mismatch làm pipeline báo lỗi/không hợp lệ theo policy.
- [ ] Quality gate được lấy từ đúng analysis task của build hiện tại.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Build identity | Tập định danh mô tả source, toolchain, inputs và lần build |
| Provenance | Thông tin truy vết nguồn gốc và quá trình tạo artifact |
| Source revision | Phiên bản source cụ thể được build/phân tích |
| Bytecode | Mã đã biên dịch, ví dụ Java `.class` files |
| Execution data | Dữ liệu thực thi do coverage agent thu thập |
| Coverage report | Báo cáo ánh xạ execution data về source/class |
| Generated source | Source được sinh từ schema, template hoặc generator |
| Toolchain | JDK, compiler, build tool và plugin tham gia build |
| Dependency locking | Cơ chế cố định phiên bản dependency được resolve |
| Artifact digest | Giá trị hash dùng kiểm tra artifact có bị thay đổi không |
| Aggregate report | Báo cáo tổng hợp từ nhiều module hoặc test suite |
| Reproducible build | Build có thể tái tạo output giống nhau từ cùng inputs trong điều kiện kiểm soát |
| Stale artifact | Artifact cũ không thuộc build/revision hiện tại |
| Analysis configuration | Cấu hình scanner, scope, profile, baseline và report paths |

Kết quả phân tích chỉ đáng tin khi source, bytecode, test execution, coverage report và cấu hình được liên kết với cùng build identity. Commit SHA là nền tảng nhưng cần thêm toolchain, dependency, generated-source inputs, module mapping, scanner settings và provenance. Hãy build một lần rồi chuyển đúng artifact bất biến sang bước phân tích, hoặc chạy các task trong cùng workspace với dependency graph rõ ràng. Trước khi scanner nhập dữ liệu, xác minh revision, build ID, report paths và digest; nếu có mismatch hoặc thiếu bằng chứng, không dùng report cũ để thay thế. Cách làm này giúp coverage, issue và quality gate phản ánh đúng mã đã được build và kiểm thử.
