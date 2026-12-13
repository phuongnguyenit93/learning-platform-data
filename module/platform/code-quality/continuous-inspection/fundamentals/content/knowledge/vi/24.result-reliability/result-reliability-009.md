# Kiểm tra cache hoặc artifact cũ không bị dùng nhầm

Trong continuous inspection, kết quả build và phân tích thường được tạo ra nhiều lần trên cùng một repository. Để tiết kiệm thời gian, CI có thể tái sử dụng dependency đã tải, output build có thể tái sử dụng từ build cache, và artifact có thể được chuyển giữa các job. Cơ chế này giúp pipeline nhanh hơn, nhưng nếu cache key, đầu vào hoặc metadata không đầy đủ, hệ thống có thể sử dụng output từ lần chạy trước như thể đó là kết quả của commit hiện tại.

Một build xanh không đủ để chứng minh commit đã được kiểm tra nếu test report, coverage report hoặc static analysis report thực ra thuộc một revision cũ. Tương tự, một cache hit không tự động là lỗi: tái sử dụng output là hợp lệ khi hệ thống chứng minh được đầu vào của task không thay đổi theo cách ảnh hưởng đến kết quả.

Cần phân biệt ba khái niệm:

- **Dependency cache:** lưu thư viện, plugin hoặc tool đã tải để tránh tải lại.
- **Build cache:** lưu output của task/build có thể tái sử dụng khi các đầu vào tương ứng giống nhau.
- **Artifact:** file được tạo ra bởi một lần build hoặc analysis, như JAR, test report, coverage report, scanner report và package.

Bài học này giải thích cách nhận diện dữ liệu cũ, thiết kế cache key, quản lý artifact theo commit và build ID, xử lý workspace CI, xác minh report, cũng như điều tra khi pipeline có dấu hiệu dùng nhầm output của lần chạy trước.

## 1. Cache và artifact có vai trò khác nhau

Cache là cơ chế tối ưu để tránh thực hiện lại công việc có thể tái sử dụng. Artifact là kết quả được tạo ra và lưu lại để dùng cho bước sau, triển khai, review hoặc audit.

| Loại | Mục đích | Ví dụ | Điều kiện tái sử dụng |
|---|---|---|---|
| Dependency cache | Tránh tải lại đầu vào | Maven local repository, Gradle dependency cache | Dependency coordinates, repository và nội dung artifact còn hợp lệ |
| Tool/distribution cache | Tránh tải lại công cụ | Gradle distribution, Maven distribution, JDK | Phiên bản và checksum đúng |
| Build output cache | Tái sử dụng output của task | Compiled classes, generated output | Task inputs và implementation tương ứng |
| Workspace output | File sinh trong workspace hiện tại | target/, build/ | Phải được tạo hoặc xác minh trong đúng run |
| Pipeline artifact | Chuyển output giữa các job | JAR, test XML, coverage XML | Phải gắn với run/commit và được lấy đúng producer |
| Analysis report | Bằng chứng từ analyzer | Findings, metrics, quality gate result | Phải gắn với đúng commit, tool và profile |
| Deployment artifact | Gói được phát hành | JAR, container image | Phải có provenance và bất biến theo phiên bản |

### 1.1. Dependency cache thường an toàn hơn build output cache

Nếu dependency có phiên bản bất biến và checksum được xác minh, việc dùng lại thư viện đã tải thường hợp lý. Nhưng dependency mutable như snapshot, dynamic version hoặc image tag thay đổi theo thời gian có thể làm kết quả khác dù cache key không đổi.

Build output cache phức tạp hơn vì output phụ thuộc vào:
- Source files.
- Compiler và toolchain.
- Compiler flags.
- Dependency graph.
- Generated source.
- Environment variables.
- Build scripts và plugin.
- Configuration files.
- Inputs bên ngoài mà task đọc.

Nếu một đầu vào ảnh hưởng kết quả nhưng không được khai báo, cache có thể trả output cũ.

### 1.2. Artifact không phải cache

Một JAR được lưu làm artifact của build #812 có thể được tải lại để deploy hoặc test ở job khác. Điều đó đúng nếu job downstream đang tiêu thụ chính artifact build #812 theo yêu cầu.

Nhưng dùng JAR từ build #811 để xác minh commit của build #812 là sai, dù file có cùng tên. Artifact cần định danh theo build ID, commit SHA và provenance, không chỉ theo tên file hoặc đường dẫn.

## 2. Các dấu hiệu cho thấy cache hoặc artifact cũ bị dùng nhầm

Những dấu hiệu thường gặp:

- Source code đã đổi nhưng test report vẫn có timestamp hoặc commit cũ.
- Coverage không thay đổi sau khi thêm hoặc xóa test.
- Static analysis report không có finding ở file mới.
- Pipeline báo test pass nhưng log cho thấy task test bị skipped hoặc không chạy.
- Build output chứa class file không còn tương ứng với source hiện tại.
- Artifact được tải từ một run khác hoặc một branch khác.
- CI hiển thị cache hit dù compiler, JDK hoặc build script vừa đổi.
- Kết quả local và CI khác nhau dù cùng commit và cấu hình.
- Một lần chạy clean vẫn cho kết quả khác thường so với incremental build.
- Report upload thành công nhưng metadata ghi SHA khác với SHA của PR.
- Một job tổng hợp report lấy nhầm file từ workspace dùng chung.
- Sau khi đổi quality profile, report vẫn phản ánh rule set cũ.

Không phải dấu hiệu nào cũng chứng minh stale data. Chúng là tín hiệu để kiểm tra provenance, task execution và metadata trước khi kết luận.

## 3. Cache key phải phản ánh đầu vào ảnh hưởng đến kết quả

Cache key là định danh dùng để tìm một cache entry. Nếu key chỉ dựa vào branch name hoặc tên thư mục, nó có thể tái sử dụng output không phù hợp.

Một cache key cần phản ánh những yếu tố ảnh hưởng đến nội dung cache.

### 3.1. Dependency cache key

Đối với dependency cache, các thành phần có thể gồm:
- Hệ điều hành và kiến trúc nếu cache có nội dung phụ thuộc nền tảng.
- Phiên bản build tool.
- JDK hoặc runtime khi cần.
- Dependency lockfile.
- POM hoặc build configuration ảnh hưởng resolve.
- Repository configuration.
- Checksum hoặc metadata xác minh dependency.

Ví dụ, đổi Gradle version hoặc lockfile có thể yêu cầu cache namespace mới. Chỉ dùng branch name làm key không đủ vì nhiều commit trên cùng branch có thể thay đổi dependency.

### 3.2. Build output cache key

Build output cache cần nhận diện:
- Nội dung source và resource.
- Compiler/toolchain version.
- Compiler arguments.
- Dependency classpath.
- Build script và plugin implementation.
- Generated source inputs.
- Environment/configuration inputs được task sử dụng.
- Task implementation và output format.

Một task có input declaration không đầy đủ có thể tạo cache key giống nhau cho hai lần chạy nhưng output thực tế khác nhau. Khi đó, cache hit không còn đúng.

### 3.3. Artifact identity

Artifact cần có định danh rõ:
- Repository/project.
- Commit SHA.
- CI run/build ID.
- Job hoặc workflow.
- Artifact name và version.
- Build tool/JDK.
- Analysis ID nếu là report.
- Profile/rule revision nếu là analysis.
- Checksum hoặc digest.

Không nên dùng tên chung như latest.jar hoặc coverage.xml làm định danh duy nhất. Những tên này có thể bị ghi đè bởi run khác.

### 3.4. Cache key ví dụ

Một key khái niệm cho dependency cache:

~~~text
deps-{os}-{build-tool-version}-{jdk-version}-{lockfile-hash}
~~~

Một key khái niệm cho artifact của build:

~~~text
{repository}-{commit-sha}-{run-id}-{job-name}
~~~

Đây là cách đặt tên minh họa. Cache build output thực tế nên dựa vào input fingerprint do build tool tạo, còn artifact cần gắn với run và commit cụ thể.

## 4. Cache key quá rộng và quá hẹp

Cả hai kiểu thiết kế đều có rủi ro.

### 4.1. Key quá rộng

Ví dụ key chỉ dùng branch name:

~~~text
cache-main
~~~

Nhiều commit khác nhau trên main có thể dùng cùng key. Nếu cache chứa build output, test report hoặc analysis report, pipeline có thể lấy dữ liệu không còn đúng với source hiện tại.

Key quá rộng có thể phù hợp cho một số dependency cache nếu nội dung cache được kiểm tra và công cụ có cơ chế cập nhật đúng, nhưng không phù hợp để nhận diện kết quả của một commit.

### 4.2. Key quá hẹp

Nếu key chứa toàn bộ commit SHA cho mọi loại cache, mỗi commit có thể tạo cache hoàn toàn mới. Điều này giảm khả năng tái sử dụng dependency đã tải và làm cache phình to.

Không phải cache nào cũng cần key theo commit:
- Dependency cache thường có thể dùng lockfile/build configuration.
- Tool distribution cache dùng version/checksum.
- Build output cache nên dùng task input fingerprint.
- Report và release artifact phải gắn với commit/build cụ thể.

Thiết kế key cần phù hợp với loại dữ liệu và semantics của cache.

### 4.3. Restore key dạng fallback

Một số CI cho phép tìm cache theo prefix hoặc restore key. Fallback hữu ích cho dependency cache, vì sau khi khôi phục cache gần nhất, package manager có thể xác minh và tải phần còn thiếu.

Không nên dùng fallback rộng để khôi phục:
- Test report.
- Coverage report.
- Static analysis report.
- Quality gate result.
- Build artifact cần đại diện chính xác cho commit hiện tại.

Những dữ liệu này cần được tạo hoặc tải từ đúng run/commit thay vì lấy từ cache gần giống.

## 5. Phân biệt cache miss, cache hit hợp lệ và cache hit sai

- **Cache miss:** không tìm thấy entry phù hợp; task hoặc package manager phải tạo/tải dữ liệu mới.
- **Cache hit hợp lệ:** key và input fingerprint khớp; output được tạo từ cùng đầu vào có liên quan và có thể tái sử dụng.
- **Cache hit sai:** key không phản ánh đủ input hoặc cache entry bị ghi nhầm, khiến output không tương ứng với công việc hiện tại.

Cache hit sai thường khó nhận ra vì pipeline có thể kết thúc nhanh và báo xanh. Cần có log cho biết cache key, hit/miss, task nào được tái sử dụng và input fingerprint nếu build tool hỗ trợ.

### 5.1. Cách xác minh một cache hit

Hãy kiểm tra:
1. Cache key đầy đủ.
2. Nguồn cache entry và thời điểm tạo.
3. Build tool và toolchain version.
4. Các input đã được đưa vào key.
5. Task nào được đánh dấu up-to-date hoặc from cache.
6. Output path được khôi phục.
7. Có input ẩn nào không được khai báo không?
8. Report có được tạo mới trong run hiện tại không?
9. Kết quả có gắn đúng commit SHA không?

Một cache hit chỉ nên được coi là hợp lệ khi có thể giải thích vì sao output cũ vẫn đúng cho đầu vào hiện tại.

## 6. Quản lý dependency cache trong Maven

Maven thường lưu dependency và plugin đã tải trong local repository, mặc định thường là thư mục .m2/repository của người dùng. Trong CI, thư mục này có thể được cache giữa các lần chạy để giảm thời gian resolve.

Dependency cache không phải nơi lưu report chất lượng của commit. Maven vẫn cần chạy các phase/goal cần thiết và tạo output trong target của workspace hiện tại.

### 6.1. Những yếu tố cần xem xét

- Phiên bản Maven Wrapper.
- POM và parent POM.
- Dependency management.
- Plugin versions.
- Repository và mirror configuration.
- Snapshot hoặc dynamic version.
- Checksum policy.
- Local repository được chia sẻ hay cô lập.

### 6.2. Dependency mutable

Dependency version bất biến giúp build có thể tái lập hơn. Các phiên bản SNAPSHOT hoặc version range có thể trỏ đến nội dung thay đổi theo thời gian.

Nếu dùng SNAPSHOT:
- Hiểu update policy của repository và Maven.
- Không dựa vào local cache vô thời hạn.
- Ghi nhận resolved artifact version/checksum khi cần.
- Dùng dependency lock/verification strategy phù hợp nếu có.
- Tránh dùng SNAPSHOT cho release artifact cần tái lập nghiêm ngặt.

### 6.3. Không cache nhầm thư mục target

Thư mục target chứa output build của project hiện tại, có thể gồm class files, generated source, test report, JaCoCo execution data và package. Nếu chia sẻ hoặc restore target từ run khác mà không xác minh, output cũ có thể bị dùng lại.

Trong CI, nên tạo workspace sạch hoặc xóa đúng output directory trước khi thực hiện full verification khi pipeline cần bằng chứng độc lập. Không nhất thiết phải xóa dependency cache.

### 6.4. Ví dụ Maven CI

Một luồng khái niệm:

~~~bash
./mvnw -B -U clean verify
~~~

- Wrapper chọn Maven version đã khai báo.
- Dependency cache có thể giúp resolve nhanh hơn.
- clean xóa target output cũ.
- verify chạy các phase trước đó và các plugin đã bind đến verify.
- Test, coverage và analysis report cần được tạo trong run hiện tại.

Tùy chính sách, không nhất thiết phải dùng -U ở mọi lần chạy; tùy chọn này yêu cầu kiểm tra cập nhật snapshot/release theo quy tắc Maven và có thể tăng tải repository. Điều quan trọng là không để dependency mutable thay đổi âm thầm mà không có kiểm soát.

## 7. Quản lý cache trong Gradle

Gradle có nhiều loại cache khác nhau:
- Dependency cache.
- Gradle distribution cache.
- Local/remote build cache.
- Configuration cache.
- Daemon và các cache metadata khác.

Không nên coi mọi cache của Gradle là cùng một loại.

### 7.1. Dependency cache

Dependency cache lưu metadata và artifact dependency đã resolve. Gradle sử dụng repository, version và dependency resolution rules để quản lý nội dung.

Dependency locking giúp giữ phiên bản resolve ổn định. Dependency verification có thể xác minh checksum/signature theo cấu hình.

### 7.2. Build cache

Build cache lưu output task để tái sử dụng khi Gradle xác định task inputs và implementation tương ứng. Task cần khai báo inputs/outputs đúng.

Nếu custom task đọc file ngoài nhưng không khai báo input, Gradle có thể cho rằng task không thay đổi và dùng output cũ.

Ví dụ task có input file:

~~~kotlin
@CacheableTask
abstract class GenerateConfig : DefaultTask() {
    @get:InputFile
    abstract val sourceConfig: RegularFileProperty

    @get:OutputFile
    abstract val generatedFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val input = sourceConfig.get().asFile.readText()
        generatedFile.get().asFile.writeText(input.uppercase())
    }
}
~~~

Đây là ví dụ minh họa khai báo input/output và đánh dấu task có thể dùng build cache. Task thật cần xử lý encoding, lỗi I/O, tính xác định (determinism) và các input khác mà output phụ thuộc vào. Chỉ thêm @CacheableTask khi task có thể tái tạo output từ các input đã khai báo và không có tác dụng phụ không an toàn khi tái sử dụng.

### 7.3. Configuration cache

Configuration cache lưu kết quả cấu hình Gradle để giảm thời gian cấu hình ở lần chạy sau. Nó không phải cache test report hoặc artifact ứng dụng.

Nếu build logic không tương thích hoặc có input cấu hình không được khai báo đúng, cần xem log và tài liệu Gradle để xử lý. Không xóa toàn bộ cache một cách máy móc mỗi khi build có vấn đề.

### 7.4. Task up-to-date không giống build cache hit

Gradle có thể đánh dấu task UP-TO-DATE vì output hiện có phù hợp với input đã khai báo. Task có thể FROM-CACHE khi output được khôi phục từ build cache. Cả hai trạng thái đều có thể hợp lệ.

Nếu input declaration thiếu, UP-TO-DATE có thể sai. Nếu cache key bị tính thiếu input, FROM-CACHE có thể sai. Vì vậy, phải review task inputs/outputs và log thực thi.

### 7.5. Lệnh kiểm tra hữu ích

~~~bash
./gradlew clean check --info
./gradlew check --rerun-tasks
./gradlew check --no-build-cache
~~~

- clean loại bỏ output build cũ trong các thư mục được task clean quản lý.
- --info cung cấp log chi tiết hơn về task.
- --rerun-tasks yêu cầu chạy lại task thay vì chỉ dựa vào trạng thái up-to-date.
- --no-build-cache tắt việc lấy output từ build cache cho lần chạy đó.

Các lệnh này hỗ trợ điều tra. Không nên tắt cache vĩnh viễn nếu chưa xác định nguyên nhân.

## 8. Test report và coverage report phải thuộc đúng run

Test report và coverage report là bằng chứng chất lượng. Nếu lấy nhầm report cũ, pipeline có thể báo test pass hoặc coverage đạt dù commit hiện tại chưa được kiểm tra.

### 8.1. Test report

Cần xác minh:
- Test task có thực sự chạy không.
- Số test discovered, executed, skipped, failed.
- Report path thuộc workspace hiện tại.
- Report timestamp và build ID.
- Commit SHA.
- Test suite/module tương ứng.
- Không có report cũ được giữ lại khi task bị skip.

Nếu test task không chạy, pipeline không nên đọc XML từ lần chạy trước rồi coi đó là kết quả mới.

### 8.2. Coverage report

Coverage report cần gắn với:
- Commit SHA.
- Analysis/build ID.
- Test execution data của run.
- Source files và module được tính.
- JaCoCo/tool version.
- Exclusion configuration.
- Test tasks được thực thi.

JaCoCo execution data cũ có thể làm report phản ánh test run trước. Nếu pipeline merge nhiều execution data, cần xác định rõ những file nào được kết hợp và từ run nào.

### 8.3. Tránh stale report trong workspace

Một lỗi phổ biến:
1. Run trước tạo coverage.xml.
2. Run sau bỏ qua test hoặc coverage task do điều kiện sai.
3. File coverage.xml cũ vẫn còn.
4. Upload step thấy file tồn tại và upload.
5. Dashboard hiển thị coverage như thể thuộc run mới.

Cách phòng tránh:
- Dùng workspace sạch cho job cần report độc lập.
- Xóa report path trước khi chạy task tạo report.
- Chỉ upload khi task hiện tại xác nhận đã tạo file.
- Ghi commit SHA và run ID vào metadata đi kèm.
- Không dùng existence check đơn thuần làm bằng chứng report mới.
- Khi thiếu report, đánh dấu incomplete/error.

## 9. Static analysis report và quality gate result

Static analyzer có thể tạo report dưới dạng file, gửi kết quả trực tiếp lên server hoặc cả hai. Dù cách nào, cần xác định analysis nào tương ứng với commit nào.

### 9.1. Metadata cần lưu

- Repository/project key.
- Branch hoặc PR ID.
- Commit SHA.
- Merge result SHA nếu có.
- Analysis ID.
- Analyzer version.
- Rule/profile revision.
- Exclusion/scope configuration.
- Thời điểm bắt đầu/kết thúc.
- Quality gate result.
- Report artifact ID hoặc URL.

### 9.2. Không dùng analysis result của commit cũ

Nếu developer push commit mới, report của commit trước không còn là bằng chứng cho head mới. Nếu target branch tiến, merge result cũ cũng có thể stale.

Status check phải gắn với đúng SHA đã phân tích. Dashboard cần hiển thị stale khi report không khớp revision hiện tại.

### 9.3. Profile và rule thay đổi

Nếu quality profile thay đổi nhưng code không đổi, kết quả analysis có thể khác. Cần ghi profile revision để giải thích số finding tăng/giảm.

Nếu pipeline restore report từ cache mà không nhận biết profile revision, dashboard có thể thể hiện kết quả theo rule cũ. Analysis report không nên được tái sử dụng chỉ vì source SHA giống nhau nếu policy hoặc analyzer version đã đổi.

## 10. Artifact giữa các job CI

CI thường tách thành nhiều job:
- Build.
- Unit test.
- Integration test.
- Coverage.
- Static analysis.
- Package.
- Deploy.

Job downstream có thể tải artifact từ job upstream. Cần xác minh artifact đến từ đúng producer và cùng pipeline run.

### 10.1. Artifact manifest

Có thể tạo manifest đi kèm:

~~~yaml
artifact:
  name: order-service
  build_id: ci-812
  repository: order-service
  commit_sha: 8a4f2c1
  branch: feature/order-status
  toolchain:
    java: 21
    gradle: 8.10
  outputs:
    - path: app.jar
      sha256: "<digest>"
    - path: reports/jacoco.xml
      sha256: "<digest>"
~~~

Đây là ví dụ khái niệm. Digest thực tế phải được tính từ file và manifest cần được tạo trong cùng run.

### 10.2. Tránh dùng latest

Tên artifact latest, current hoặc release-latest dễ bị ghi đè hoặc trỏ đến run khác. Ưu tiên artifact ID bất biến hoặc đường dẫn có run ID và commit SHA.

Nếu downstream cần lấy artifact mới nhất của một branch, phải xác minh metadata sau khi tải:
- Commit SHA.
- Branch.
- Run status.
- Workflow/job.
- Build toolchain.
- Digest.
- Producer identity.

### 10.3. Không trộn artifact giữa các PR

Workspace dùng chung hoặc artifact store dùng tên file giống nhau có thể gây nhầm lẫn khi nhiều PR chạy song song. Cần namespace theo repository, PR, run và job. Không để job của PR A đọc file được tạo bởi PR B.

## 11. Workspace isolation và dọn dẹp

Workspace là nơi CI checkout source và tạo output. Workspace tái sử dụng có thể giữ lại file từ lần chạy trước.

### 11.1. Các vùng dễ tồn tại dữ liệu cũ

- target/ của Maven.
- build/ của Gradle.
- generated source.
- test-results và test-reports.
- JaCoCo execution data.
- scanner working directory.
- coverage output.
- temporary config.
- downloaded artifact.
- local tool state.

### 11.2. Chiến lược workspace

Có thể chọn:
- Workspace mới cho mỗi job.
- Workspace riêng theo build ID.
- Dọn output directories trước bước tạo report.
- Giữ dependency cache ở vùng riêng.
- Không chia sẻ build output giữa job không có cơ chế provenance.
- Dùng container/runner ephemeral cho job không tin cậy.

Không cần xóa mọi cache mỗi lần chạy. Hãy tách cache có thể tái sử dụng khỏi output cần được tạo mới.

### 11.3. Concurrency và race condition

Khi hai job cùng ghi vào một cache key hoặc workspace:
- Một job có thể ghi đè artifact của job khác.
- Cache entry có thể được publish khi chưa hoàn tất.
- Report có thể bị upload trước khi file ghi xong.
- Job downstream có thể lấy nhầm producer.

Cần dùng cache namespace, lock/atomic publish khi phù hợp và workspace riêng. Artifact nên được publish sau khi hoàn tất và xác minh checksum.

## 12. Cache invalidation và thay đổi cấu hình

Cache invalidation là xác định khi nào một cache entry không còn hợp lệ. Đây là phần khó vì mọi input ảnh hưởng output phải được nhận diện.

### 12.1. Những thay đổi có thể làm cache mất hiệu lực

- Source file hoặc resource thay đổi.
- Build script thay đổi.
- Compiler flags thay đổi.
- JDK hoặc compiler version thay đổi.
- Dependency hoặc lockfile thay đổi.
- Plugin/analyzer version thay đổi.
- Environment variable ảnh hưởng output thay đổi.
- Code generation schema thay đổi.
- Quality profile hoặc rule revision thay đổi.
- Exclusion hoặc scope thay đổi.
- Test configuration hoặc fixture thay đổi.

### 12.2. Phân biệt input của build và input của analysis

Một thay đổi quality profile có thể không cần biên dịch lại source, nhưng cần chạy lại analyzer. Một thay đổi test source có thể cần chạy lại test và coverage. Một thay đổi compiler version có thể yêu cầu compile lại.

Không nên dùng một cache key duy nhất cho mọi bước. Mỗi task nên có input/output contract phù hợp.

### 12.3. Đừng dùng timestamp làm cache key duy nhất

Timestamp có thể thay đổi khi file được checkout hoặc restore và không đại diện đáng tin cho nội dung. Ngược lại, một số hệ thống giữ timestamp trong thao tác copy khiến thay đổi nội dung khó nhận diện nếu chỉ dựa vào metadata thời gian.

Hash nội dung, dependency lock, tool version và task input fingerprint thường đáng tin cậy hơn khi được build tool hỗ trợ.

## 13. Kiểm tra freshness và provenance

Freshness cho biết dữ liệu có mới so với revision cần đánh giá hay không. Provenance cho biết dữ liệu được tạo từ đâu, bằng công cụ nào và qua những bước nào.

### 13.1. Freshness check

Một report hoặc artifact được coi là phù hợp khi:
- Commit SHA khớp revision cần kiểm tra.
- Build/run ID khớp pipeline hiện tại.
- Job producer là job được tin cậy.
- Analyzer/build tool version đúng policy.
- Profile/rule revision đúng.
- Report được tạo sau khi task cần thiết hoàn tất.
- Artifact checksum khớp manifest.
- Không có trạng thái skipped/error/incomplete bị che giấu.

Không nên dùng timestamp một mình. Commit SHA và run identity quan trọng hơn thời điểm upload.

### 13.2. Provenance manifest

Với artifact quan trọng, có thể lưu:
- Source repository và commit.
- Build workflow/run.
- Build toolchain.
- Dependency lock state.
- Build arguments.
- Producer job.
- Artifact digest.
- Test/analysis status.
- Policy revision.
- Thời điểm tạo.

Provenance giúp trả lời artifact có thực sự được tạo từ source và quy trình được phê duyệt hay không.

### 13.3. Kết quả analysis có thể tái lập

Khi cần điều tra, nhóm nên biết cách tái chạy cùng revision với:
- Tool versions.
- Build arguments.
- Dependency state.
- Environment.
- Scope và exclusion.
- Profile/rule revision.

Không phải mọi hệ thống đều tái lập bit-for-bit, nhưng metadata đầy đủ giúp giải thích khác biệt.

## 14. Cách điều tra khi nghi ngờ dùng nhầm dữ liệu cũ

Không nên xóa toàn bộ cache ngay khi kết quả bất thường. Trước tiên, xác định dữ liệu nào có thể bị cũ và task nào đã tiêu thụ nó.

### 14.1. Quy trình điều tra

1. Ghi lại commit SHA và CI run ID.
2. Xác định artifact/report đang bị nghi ngờ.
3. Kiểm tra metadata và checksum.
4. Xem log cache hit/miss và task execution.
5. Xác định cache key và restore key.
6. Kiểm tra input fingerprint và toolchain.
7. Kiểm tra workspace có file từ run trước không.
8. Chạy lại task liên quan với output sạch.
9. So sánh report mới và report cũ.
10. Xác định input nào chưa được khai báo hoặc namespace nào bị dùng chung.
11. Sửa cache key, task input hoặc artifact selection.
12. Chạy lại pipeline và xác minh status gắn với đúng SHA.

### 14.2. Chẩn đoán theo biểu hiện

| Biểu hiện | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Coverage không đổi sau khi sửa test | Report cũ hoặc test task bị skip | Run ID, test execution data, report timestamp |
| Finding không phản ánh file mới | Scanner dùng report cũ hoặc scope thiếu | Analysis ID, commit SHA, scanner log |
| Build xanh nhưng class không khớp source | Build output cache key thiếu input | Task inputs, compiler/toolchain version |
| Artifact từ branch khác | Dùng latest hoặc workspace chung | Producer run, branch, SHA, digest |
| Chỉ clean build mới đúng | Incremental output hoặc task input khai báo thiếu | Compare clean và incremental run |
| Dependency khác giữa local và CI | Mutable version hoặc lock state khác | Resolved dependency graph/checksum |
| Report mới nhưng policy cũ | Profile revision không nằm trong analysis metadata | Rule/profile revision |
| Test pass dù test không chạy | Report cũ được upload lại | Test task status, output directory cleanup |
| Kết quả thay đổi giữa hai job cùng commit | Environment hoặc cache khác nhau | Toolchain, env vars, inputs, cache logs |

## 15. Khi nào nên tắt cache để xác minh?

Tắt cache là biện pháp chẩn đoán hữu ích khi nghi ngờ cache output sai, nhưng không phải giải pháp mặc định cho mọi lỗi.

Có thể chạy một lần xác minh:
- Workspace sạch.
- Build output được tạo mới.
- Build cache bị tắt hoặc task được rerun.
- Dependency state được giữ cố định.
- Cùng commit và toolchain.
- Report output path mới.

Mục tiêu là cô lập biến số. Nếu kết quả khác giữa cached và uncached run, hãy tìm input thiếu hoặc artifact selection sai.

### 15.1. Phân biệt dependency cache với build cache khi điều tra

Nếu chỉ nghi ngờ build output cache, không nhất thiết phải xóa dependency cache. Xóa dependency cache có thể làm build chậm và đưa thêm biến số do resolve lại dependency.

Nếu nghi ngờ dependency bị thay đổi:
- Kiểm tra version và checksum.
- Kiểm tra lockfile.
- Dùng repository state đã biết.
- Chỉ refresh dependency theo quy trình.
- Ghi lại resolved graph.

Một lần chạy “không cache gì” có thể làm thay đổi nhiều điều cùng lúc, khiến khó tìm nguyên nhân gốc.

## 16. Ví dụ: report coverage cũ khiến PR vẫn xanh

Một PR thêm nhánh kiểm tra trạng thái đơn hàng nhưng coverage không tăng. Pipeline vẫn báo coverage 86%, bằng đúng giá trị của commit trước.

### 16.1. Nguyên nhân

- Workspace runner được tái sử dụng.
- Run trước tạo target/site/jacoco/jacoco.xml.
- Run hiện tại skip integration test do điều kiện workflow.
- Upload step chỉ kiểm tra file tồn tại.
- File cũ được upload và gắn vào PR run mới.

### 16.2. Cách xử lý

1. Kiểm tra test task status và report timestamp.
2. Xóa report path trước khi chạy coverage task.
3. Yêu cầu task coverage phụ thuộc test execution hiện tại.
4. Upload chỉ khi task đã tạo report trong run này.
5. Gắn metadata commit SHA và CI run ID.
6. Nếu report thiếu, trả trạng thái Incomplete/Error.
7. Chạy lại trên cùng commit và xác minh coverage mới.

### 16.3. Phòng ngừa

- Workspace riêng hoặc dọn output có kiểm soát.
- Không dùng report cache fallback.
- Required check xác nhận test và coverage task đã chạy.
- Report manifest có SHA, run ID và tool version.
- Dashboard cảnh báo report stale hoặc thiếu.

## 17. Ví dụ: Gradle task bị đánh dấu UP-TO-DATE sai

Một custom Gradle task sinh cấu hình từ file schema và biến môi trường. Developer sửa biến môi trường nhưng task không khai báo biến đó là input. Gradle cho rằng input không đổi và giữ output cũ.

### 17.1. Vì sao xảy ra?

Task input/output declaration không phản ánh đầy đủ dữ liệu mà task thực sự đọc. Build tool chỉ có thể cache hoặc đánh giá up-to-date dựa trên những input mà nó biết.

### 17.2. Cách khắc phục

- Khai báo schema file là input.
- Khai báo biến môi trường hoặc provider configuration ảnh hưởng output là input.
- Khai báo output file rõ ràng.
- Tránh đọc trạng thái bên ngoài không được mô hình hóa.
- Kiểm tra task rerun khi input thay đổi.
- Kiểm tra cache hit với input giống nhau vẫn cho output đúng.

Không nên giải quyết bằng cách luôn chạy mọi task nếu có thể khai báo input chính xác. Khai báo đúng vừa bảo đảm correctness vừa giữ hiệu năng.

## 18. Ví dụ: lấy nhầm artifact từ một CI run khác

Một workflow có job build và job deploy. Job deploy tải artifact tên app.jar từ artifact store. Nhiều run song song cùng publish tên app.jar nên job deploy có thể lấy artifact không thuộc commit đang được duyệt.

### 18.1. Cách thiết kế an toàn

- Dùng artifact ID hoặc path chứa run ID.
- Job deploy nhận run ID/build ID cụ thể từ job build.
- Kiểm tra commit SHA trong manifest.
- Kiểm tra digest.
- Chỉ deploy artifact từ workflow và branch được tin cậy.
- Không dùng latest nếu có thể có run song song.
- Ghi artifact digest vào deployment record.

### 18.2. Điều kiện trước deploy

Deploy chỉ tiếp tục khi:
- Build run thành công.
- Artifact được tạo bởi job được phép.
- Commit SHA khớp revision đã review.
- Required test và analysis status đạt.
- Digest khớp manifest.
- Artifact không bị thay đổi sau khi publish.

Artifact bất biến giúp downstream job tiêu thụ đúng kết quả đã được xác minh.

## 19. Kiểm tra cache và artifact trong pull request

PR pipeline cần chú ý cả source head và merge result.

### 19.1. Source head

Report cần gắn với source head SHA hiện tại. Khi developer push commit mới:
- Check cũ trở thành stale cho head mới.
- Test report và coverage phải tương ứng revision mới.
- Artifact cũ không được dùng làm bằng chứng.
- Cache dependency có thể tiếp tục tái sử dụng nếu hợp lệ.

### 19.2. Merge result

Nếu pipeline phân tích synthetic merge commit, metadata cần có:
- Source head SHA.
- Target tip SHA.
- Merge base nếu dùng.
- Synthetic merge SHA.
- Analysis/build ID.

Khi target branch tiến, merge result cũ có thể không còn đại diện cho candidate hiện tại. Không dùng report của merge result cũ chỉ vì source head không đổi.

### 19.3. Required status checks

Status check phải được gắn với SHA thực sự được kiểm tra. Không để status của run cũ hoặc report cache được xem như status của commit mới.

Nếu pipeline thiếu report hoặc task bị skip ngoài chính sách, status cần thể hiện incomplete/error thay vì pass.

## 20. Quản trị cache và artifact theo vòng đời

Cache và artifact đều cần chính sách vòng đời, nhưng mục tiêu khác nhau.

### 20.1. Cache lifecycle

- Tạo key theo loại cache.
- Giới hạn dung lượng và thời gian lưu.
- Xác minh checksum hoặc metadata khi phù hợp.
- Không lưu secret trong cache.
- Không cho job không tin cậy ghi vào cache được job tin cậy sử dụng.
- Xóa cache bị hỏng hoặc không còn tương thích.
- Theo dõi hit rate và lỗi cache.

### 20.2. Artifact lifecycle

- Gắn artifact với run và commit.
- Publish sau khi output hoàn tất.
- Lưu manifest và digest.
- Giới hạn quyền download/export.
- Thiết lập retention theo nhu cầu audit và release.
- Không ghi đè artifact bất biến.
- Lưu provenance cho artifact triển khai.
- Xóa theo policy và giữ evidence cần thiết.

### 20.3. Cache poisoning

Cache poisoning xảy ra khi dữ liệu cache bị ghi bởi nguồn không đáng tin hoặc bị sửa để ảnh hưởng job sau.

Biện pháp:
- Tách cache theo trust boundary.
- Không để PR từ fork ghi cache dùng cho protected branch.
- Kiểm soát quyền ghi cache.
- Dùng checksum và provenance.
- Không cache secret hoặc credential.
- Dùng runner/workspace cô lập cho code không tin cậy.
- Xem xét cache namespace theo repository và branch protection.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng branch name làm key cho mọi loại cache | Output giữa commit bị trộn | Chọn key theo semantics từng cache |
| Dùng restore prefix rộng cho report | Report cũ được khôi phục | Tạo report mới trong run hiện tại |
| Cache target/ hoặc build/ mà không kiểm tra input | Class/report cũ có thể tồn tại | Dùng task input tracking và clean output khi cần |
| Chỉ kiểm tra file tồn tại | File cũ bị upload | Kiểm tra run ID, SHA và task producer |
| Dùng latest artifact | Lấy nhầm run song song | Dùng artifact ID bất biến |
| Chia sẻ workspace giữa PR | Output bị ghi đè | Workspace riêng và namespace |
| Không khai báo input custom Gradle task | UP-TO-DATE sai | Khai báo input/output đầy đủ |
| Dùng SNAPSHOT hoặc dynamic dependency không kiểm soát | Nội dung dependency thay đổi | Lock/verify và ghi resolved graph |
| Report không lưu profile revision | Không giải thích được finding thay đổi | Gắn analyzer/profile metadata |
| Chỉ nhìn cache hit rate | Cache sai vẫn có thể hit tốt | Kiểm tra correctness và provenance |
| Xóa toàn bộ cache khi gặp lỗi | Tăng thời gian và che nguyên nhân | Cô lập loại cache và điều tra input |
| Pipeline xanh khi scan bị skip | Không có bằng chứng chất lượng | Required check xác nhận task và report |
| PR không tin cậy ghi cache protected | Có thể gây cache poisoning | Tách quyền và cache namespace |
| Không gắn artifact với commit | Deploy sai source revision | Manifest, digest và commit SHA |

## 22. Checklist xác minh cache và artifact

- [ ] Đã phân biệt dependency cache, build cache, workspace output và pipeline artifact.
- [ ] Cache key phản ánh đúng các input ảnh hưởng đến nội dung cache.
- [ ] Dependency version và lock state được kiểm soát.
- [ ] Toolchain/build tool/plugin version được ghi nhận.
- [ ] Custom build task khai báo đầy đủ input và output.
- [ ] Không dùng restore key rộng cho test, coverage hoặc analysis report.
- [ ] Workspace output cũ được dọn hoặc xác minh trước khi dùng.
- [ ] Test task thực sự chạy trong run hiện tại.
- [ ] Test report có run ID và commit SHA đúng.
- [ ] Coverage report được tạo từ execution data của run hiện tại.
- [ ] Static analysis report gắn đúng commit, analyzer và profile revision.
- [ ] Report thiếu hoặc stale được đánh dấu incomplete/error.
- [ ] Artifact có manifest, producer run ID và digest.
- [ ] Job downstream tải đúng artifact ID từ upstream run.
- [ ] Không dùng tên latest làm định danh duy nhất.
- [ ] Workspace được cô lập giữa các PR và job không tin cậy.
- [ ] Cache write permission được tách theo trust boundary.
- [ ] Cache hit/miss và task execution được ghi log.
- [ ] Có quy trình chạy uncached/clean để điều tra khi cần.
- [ ] Kết quả cuối được gắn với source SHA hoặc merge SHA đã kiểm tra.

Cache giúp continuous inspection nhanh hơn khi dữ liệu được tái sử dụng đúng điều kiện. Artifact giúp chuyển và lưu bằng chứng giữa các bước build, test, phân tích và triển khai. Cả hai chỉ đáng tin khi có input tracking, cache key phù hợp, workspace được quản lý, metadata theo commit/run, và provenance của artifact. Khi phân biệt rõ dependency cache với build output, tạo mới report bắt buộc trong run hiện tại, xác minh SHA/digest và không coi missing hoặc stale evidence là Passed, nhóm có thể giữ hiệu năng CI mà vẫn bảo đảm kết quả inspection phản ánh đúng mã đang được review.

