# Phân biệt cache dependency với dữ liệu và kết quả test

Trong CI/CD, từ “cache” thường được dùng cho nhiều loại dữ liệu được giữ lại giữa các lần chạy pipeline. Tuy nhiên, cache dependency, cache dữ liệu test và cache kết quả test có mục đích, vòng đời và rủi ro khác nhau. Nếu gộp chúng thành một khái niệm hoặc dùng cùng quy tắc key/invalidation, pipeline có thể tải nhầm thư viện, dùng dữ liệu cũ hoặc bỏ qua một test cần chạy lại.

Cache dependency giúp tránh tải lại các package đã được xác định phiên bản. Cache dữ liệu test lưu hoặc tái sử dụng dữ liệu phục vụ việc chuẩn bị test, nhưng dữ liệu đó có thể thay đổi theo schema, tenant, thời gian và Run ID. Cache kết quả test tái sử dụng output của lần thực thi trước; nó chỉ an toàn khi hệ thống xác định đầy đủ mọi đầu vào ảnh hưởng đến kết quả và test có tính xác định phù hợp.

Bài này phân biệt các loại cache trong pipeline, cách xây dựng cache key, quy tắc restore/save/invalidation, cách cô lập test data, điều kiện để tái sử dụng test result, cùng cách kiểm tra cache hit/miss và phát hiện false green trong CI/CD.

## 1. Vì sao cần phân biệt các loại cache?

Mỗi loại cache lưu một thứ khác nhau:

| Loại | Nội dung được lưu | Mục tiêu | Rủi ro khi dùng sai |
|---|---|---|---|
| Dependency cache | Package/library đã tải | Giảm thời gian tải dependency | Dùng artifact sai version hoặc không đáng tin cậy |
| Build cache | Output build theo input | Tránh compile/package lại | Output cũ nếu cache key thiếu input |
| Test data cache | Fixture, snapshot hoặc dữ liệu đã chuẩn bị | Giảm thời gian tạo dataset | Dữ liệu stale, shared state hoặc rò dữ liệu giữa run |
| Test result cache | Kết quả test/task đã chạy | Tránh thực thi lại test hợp lệ | Bỏ qua test cần chạy, tạo false green |
| Test report/artifact | Log, report, screenshot, trace | Điều tra và lưu bằng chứng | Nhầm artifact lưu trữ với kết quả có thể tái sử dụng |

Không phải mọi thứ được giữ lại giữa các job đều là cache. Test report thường là artifact phục vụ truy vết; nó không chứng minh rằng test có thể được bỏ qua ở lần chạy sau. Một database snapshot có thể là fixture đầu vào, nhưng khi nó chứa trạng thái mutable của run trước thì cần xử lý như dữ liệu có vòng đời, không phải package bất biến.

## 2. Dependency cache là gì?

Dependency cache lưu các package đã được tải từ repository hoặc package registry để những lần chạy sau không phải tải lại cùng artifact.

Ví dụ dependency của dự án Java có thể gồm:

- Maven artifacts trong local repository.
- Gradle dependency artifacts và metadata.
- Plugin đã tải về.
- Wrapper distribution hoặc toolchain archive nếu pipeline được cấu hình cache.
- Package của npm, pnpm, Yarn, pip, NuGet hoặc các ecosystem khác.

Dependency cache thường chứa file package được định danh bằng group/artifact/version, checksum, lockfile hoặc metadata repository. Pipeline vẫn cần thực hiện bước resolve dependency để xác định project yêu cầu gì. Cache chỉ cung cấp lại artifact phù hợp; nó không thay thế dependency declaration hoặc lockfile.

Ví dụ với Maven, cache local repository có thể chứa các thư viện đã tải. Khi `pom.xml` và version không đổi, Maven có thể dùng lại artifact trong repository cục bộ thay vì tải lại từ remote.

Với Gradle, dependency cache lưu các artifact và metadata phục vụ dependency resolution. Gradle build cache là cơ chế khác, lưu output của task dựa trên input đã khai báo. Không nhầm Gradle dependency cache với Gradle build cache.

## 3. Dependency cache không phải cache kết quả build

Một dependency cache trả lời câu hỏi: “Có package phù hợp với dependency graph hiện tại trong cache không?”

Build cache trả lời câu hỏi: “Với input của task này, output đã được tạo và còn hợp lệ không?”

Ví dụ:

~~~text
Source code + compiler options + dependency classpath
                    |
                    v
                Compile task
                    |
                    v
               Class files
~~~

Nếu dependency cache hit nhưng source code đổi, compile task vẫn phải chạy hoặc lấy output phù hợp từ build cache. Nếu build cache hit, output compile có thể được tái sử dụng khi mọi input của task khớp.

Không nên cache toàn bộ thư mục build output như một dependency cache tùy tiện. Build output thường phụ thuộc source, compiler, flags, generated sources, environment và dependency classpath. Cache key hoặc build tool cần theo dõi các input đó.

## 4. Cache dữ liệu test là gì?

Cache dữ liệu test giữ dữ liệu hoặc cấu trúc được tạo trước để test có thể bắt đầu nhanh hơn. Ví dụ:

- Dataset mẫu bất biến được đóng gói thành artifact.
- File fixture lớn đã được giải nén.
- Snapshot database chuẩn để clone thành database riêng cho một run.
- Search index hoặc object storage fixture được chuẩn bị sẵn.
- Bộ dữ liệu tổng hợp dùng chung để khởi tạo môi trường test.

Dữ liệu test có thể mang trạng thái nghiệp vụ và thay đổi theo thời gian. Một snapshot có thể chứa user, order, timestamp, sequence hoặc ID được tạo ở lần chạy trước. Nếu nhiều test dùng trực tiếp cùng một dataset mutable, một test có thể ảnh hưởng test khác.

Cần phân biệt:

- **Immutable fixture:** dữ liệu nguồn đã version hóa, không được test sửa trực tiếp.
- **Per-run working data:** bản sao riêng mà test có thể thay đổi.
- **Shared reference data:** dữ liệu nền được nhiều test đọc, có quy tắc bảo vệ riêng.
- **Generated test data:** dữ liệu tạo theo Run ID hoặc seed.
- **Test result data:** output được test tạo ra, không phải fixture đầu vào.

Một cách an toàn là cache immutable fixture rồi clone hoặc seed vào namespace riêng cho mỗi test run.

## 5. Cache kết quả test là gì?

Test result cache giữ kết quả của lần thực thi trước và cho phép build tool hoặc pipeline bỏ qua việc chạy lại một test/task nếu xác định rằng đầu vào không thay đổi.

Một kết quả có thể gồm:

- Trạng thái PASS/FAIL.
- Output files của test task.
- Test report.
- Metadata về input và tool version.
- Hash hoặc fingerprint dùng để xác định tính hợp lệ.

Cơ chế này có thể tiết kiệm thời gian đáng kể với test thuần, deterministic và có input đầy đủ. Nhưng nếu test phụ thuộc vào clock, database dùng chung, external service, queue, network hoặc trạng thái ngoài không được khai báo, cache result có thể bị tái sử dụng dù điều kiện thực tế đã thay đổi.

Ví dụ test xác minh quyền truy cập có thể phụ thuộc vào role policy từ service ngoài. Nếu cache key chỉ gồm source code, pipeline có thể tái sử dụng kết quả PASS từ trước khi policy thay đổi. Test đã không thực sự kiểm tra policy mới.

## 6. Phân biệt test result cache với test report artifact

Test report artifact được lưu để xem kết quả đã xảy ra. Test result cache được dùng để quyết định có cần thực thi lại hay không.

| Đặc điểm | Test report/artifact | Test result cache |
|---|---|---|
| Mục đích | Lưu bằng chứng và phục vụ điều tra | Tái sử dụng kết quả thực thi |
| Có thể giữ sau khi pipeline kết thúc | Có | Có thể có |
| Có làm test bị skip ở lần chạy sau | Không tự động | Có thể |
| Cần key theo input | Cần metadata để truy vết | Cần key/fingerprint đầy đủ để bảo đảm tính hợp lệ |
| Dùng cho debugging | Có | Chỉ khi lưu kèm evidence |
| Rủi ro chính | Lưu thiếu hoặc lộ dữ liệu nhạy cảm | Tái sử dụng kết quả không còn hợp lệ |

Không lấy việc “report cũ tồn tại” làm lý do bỏ qua test. Report chỉ mô tả một lần chạy cụ thể, với commit, môi trường, dữ liệu và thời điểm cụ thể.

## 7. Cache key quyết định dữ liệu nào được tái sử dụng

Cache key là định danh dùng để tìm nội dung cache. Nếu key không bao gồm một input có thể ảnh hưởng đến nội dung, cache có nguy cơ trả kết quả sai.

Dependency cache key có thể dựa trên:

- Lockfile hoặc dependency manifest.
- Build tool và plugin version.
- JDK/runtime hoặc package manager version khi ảnh hưởng resolution.
- Operating system/architecture nếu artifact phụ thuộc nền tảng.
- Repository configuration hoặc profile nếu chúng ảnh hưởng artifact.
- Hash các file cấu hình dependency.

Build cache key thường cần phản ánh:

- Source inputs.
- Compiler/build tool version.
- Compile options.
- Dependency classpath.
- Generated source inputs.
- Environment input được task khai báo.
- Task implementation/version.

Test data cache key có thể cần:

- Dataset version.
- Schema/migration version.
- Generator version.
- Seed.
- Locale/timezone nếu ảnh hưởng dữ liệu.
- Tenant hoặc namespace policy.
- Data format và compression version.

Test result cache key cần mọi input ảnh hưởng kết quả, bao gồm test code, application code, fixture, config, runtime, test framework, relevant dependency, environment fingerprint và các resource có thể làm thay đổi assertion. Nếu không thể mô tả hoặc kiểm soát các input ngoài, không nên cache kết quả test đó.

## 8. Ví dụ dependency cache key

Ví dụ khái niệm cho một pipeline Java:

~~~text
dependency-cache-key =
  OS
  + JDK major version
  + hash(pom.xml)
  + hash(maven-wrapper.properties)
~~~

Ví dụ khái niệm cho Gradle:

~~~text
dependency-cache-key =
  OS
  + JDK version
  + hash(gradle-wrapper.properties)
  + hash(settings.gradle / settings.gradle.kts)
  + hash(build.gradle files)
  + hash(gradle/libs.versions.toml)
~~~

Đây là ví dụ để giải thích thành phần của key, không phải biểu thức cấu hình bắt buộc. Dự án thực tế có thể cần thêm lockfile, init script hoặc file cấu hình repository.

Nếu dùng restore key prefix, chỉ dùng fallback để khôi phục dependency artifact có thể được package manager xác minh và resolve lại. Không dùng fallback lỏng để tái sử dụng test result hoặc dữ liệu mutable. Khi exact key không khớp, package manager có thể resolve dependency graph mới và tải artifact còn thiếu.

## 9. Hash lockfile và dependency manifest

Lockfile ghi nhận phiên bản dependency đã được resolve, thường kèm integrity/checksum. Cache key dựa trên lockfile giúp invalidation khi dependency graph thay đổi.

Ví dụ các file thường được theo dõi:

| Ecosystem | File thường dùng |
|---|---|
| Maven | pom.xml và các file dependency management liên quan |
| Gradle | build.gradle(.kts), settings.gradle(.kts), gradle.lockfile, version catalog |
| npm | package-lock.json |
| pnpm | pnpm-lock.yaml |
| Yarn | yarn.lock |
| Python | requirements lock/poetry.lock/uv.lock tùy công cụ |
| .NET | packages.lock.json hoặc project files phù hợp |

Không chỉ hash file ở root nếu monorepo có nhiều project với lockfile riêng. Cần xác định dependency scope của từng job. Nếu lockfile thay đổi nhưng cache key không đổi, pipeline có thể khôi phục cache không tương ứng và tạo hành vi khó dự đoán.

## 10. Restore key và fallback cache

Một số CI cho phép tìm cache theo thứ tự:

1. Exact key.
2. Prefix/restore key gần nhất.
3. Cache miss và tạo cache mới.

Fallback có thể hữu ích cho dependency cache vì package manager có thể kiểm tra và bổ sung artifact thiếu. Nhưng fallback không nên được dùng cho mọi loại cache.

Ví dụ:

- Dependency cache: có thể dùng fallback nếu package manager xác minh version/checksum và resolve lại.
- Build cache: chỉ dùng theo semantics của build tool, input fingerprint và cache trust.
- Immutable fixture cache: chỉ dùng khi dataset version/content hash được xác minh.
- Mutable test data: không dùng fallback để lấy trạng thái của run cũ.
- Test result cache: không dùng prefix fallback; cần exact fingerprint hoặc build tool tự xác minh toàn bộ input.

Cache miss thường là kết quả bình thường khi input thay đổi hoặc cache hết hạn. Không nên cố khôi phục cache cũ bằng mọi giá.

## 11. Cache dependency trong Maven và Gradle

Với Maven, local repository thường nằm trong thư mục `.m2/repository`. Pipeline có thể lưu thư mục này giữa các lần chạy. Tuy nhiên, Maven vẫn cần resolve dependency và có thể cần kiểm tra snapshot hoặc metadata theo policy.

Đặc biệt, dependency dạng SNAPSHOT, version range hoặc dynamic version có thể trỏ đến artifact/metadata thay đổi dù file `pom.xml` không đổi. Với các dependency này, cache key chỉ dựa trên manifest chưa đủ để bảo đảm nội dung giống nhau giữa hai lần chạy. Ưu tiên version bất biến và lock dependency khi hệ sinh thái hỗ trợ; nếu buộc dùng version động, cần quy định rõ update/check interval, repository metadata và cách xác minh checksum. Không dùng dependency cache cũ để khẳng định đã lấy phiên bản mới nhất.

Với Gradle, dependency cache nằm trong Gradle user home; build cache là một cơ chế riêng có thể bật local hoặc remote. Không nên cache cả Gradle user home một cách thiếu chọn lọc nếu trong đó có lock, daemon state, logs hoặc dữ liệu không phù hợp để chia sẻ.

Các nguyên tắc:

- Dùng wrapper và pin version build tool.
- Commit lockfile/version catalog khi dự án áp dụng.
- Cache phần artifact/metadata phù hợp.
- Không đưa credential repository vào cache key hoặc cache payload.
- Không chia sẻ cache ghi được giữa các mức tin cậy khác nhau.
- Cho phép package manager xác minh checksum/integrity.
- Khi nghi cache hỏng, thử resolve từ cache sạch để so sánh.

Cache dependency tăng tốc quá trình tải; build vẫn phải xác minh dependency graph và chạy các task cần thiết.

## 12. Cache npm và package manager khác

Với npm, cache thường chứa package tarball và metadata; `npm ci` dựa trên package-lock để cài đặt đúng dependency đã khóa. Cache package không thay thế thư mục `node_modules` một cách mặc định. Cần dùng cơ chế cache được khuyến nghị của CI hoặc package manager.

Với pnpm, store dùng content-addressable packages; cùng nội dung package có thể được chia sẻ hiệu quả. Với Yarn, cache package phụ thuộc phiên bản và cấu hình Yarn.

Với Python, cache wheel/download có thể giúp cài đặt nhanh hơn, nhưng native extension có thể phụ thuộc Python version, ABI, platform và compiler. Cache key phải phản ánh các điều kiện này nếu cache chứa artifact đã build.

Không dùng chung cache giữa các phiên bản runtime hoặc architecture không tương thích chỉ vì package name/version giống nhau.

## 13. Dữ liệu test cần version hóa và cô lập

Dữ liệu test có thể thay đổi theo schema và quy tắc nghiệp vụ. Một dataset cache cần metadata rõ ràng:

~~~yaml
test_dataset:
  dataset_id: orders-regression
  dataset_version: v7
  schema_version: migration-2026-12
  generator_version: 3.4.1
  seed: 4815162342
  content_hash: sha256:example
  created_at: "2026-12-11T04:00:00Z"
~~~

Đây là manifest minh họa. Dữ liệu thực tế cần xác minh content hash và version. Không lưu thông tin cá nhân, token hoặc bí mật trong fixture/cache.

Nếu test thay đổi dataset, hãy clone dataset vào database/schema/tenant riêng. Không ghi trực tiếp vào cache nguồn. Sau test, cleanup namespace theo Run ID hoặc hủy database ephemeral.

Dataset cache cần invalidation khi schema migration, generator, seed, data contract hoặc business rule thay đổi. Một dataset cũ có thể vẫn load được nhưng không còn đại diện cho dữ liệu hợp lệ của phiên bản hiện tại.

## 14. Snapshot database và cache dữ liệu mutable

Snapshot database giúp khởi tạo test nhanh, nhưng cần xem xét:

- Snapshot có được tạo từ schema version nào?
- Có migration nào chạy sau khi snapshot được tạo?
- Snapshot có sequence/identity state đúng không?
- Có dữ liệu tenant hoặc secret không?
- Snapshot có chứa trạng thái job, queue hoặc lock còn dang dở?
- Nhiều test có thể cùng sửa snapshot không?
- Có clone riêng trước khi ghi không?
- Cleanup và retention được quản lý thế nào?

Cách an toàn thường là giữ snapshot bất biến, clone thành database/schema riêng cho mỗi run rồi chạy migration/seed phù hợp. Không cho test ghi vào một snapshot cache được chia sẻ trực tiếp.

Với database ephemeral, có thể tạo một instance/container mới từ image và seed artifact version hóa. Nếu cần cache volume, phải bảo đảm state được reset và không mang transaction, sequence hoặc dữ liệu của run trước sang run sau.

## 15. Test result cache chỉ an toàn khi test có tính xác định phù hợp

Để tái sử dụng kết quả test, hệ thống phải biết cùng một tập input sẽ cho cùng kết quả theo contract.

Các test có thể phù hợp hơn:

- Unit test thuần, không phụ thuộc clock thật.
- Test logic với fixture bất biến.
- Test có seeded random và lưu seed.
- Test không gọi network hoặc external service.
- Test không dùng shared database state.
- Test output được chuẩn hóa và khai báo đầy đủ.

Các test thường không phù hợp để cache result:

- Integration test phụ thuộc database dùng chung.
- E2E test phụ thuộc môi trường đang chạy.
- Test kiểm tra service availability hoặc health.
- Test phụ thuộc clock, scheduler hoặc timeout thật.
- Test phụ thuộc queue, webhook hoặc external API.
- Test concurrency/load/performance.
- Test xác minh deployment vừa được triển khai.
- Test kiểm tra quyền hoặc policy có thể đổi ngoài source code.

Nếu mục tiêu là xác minh hệ thống đang hoạt động ở thời điểm hiện tại, phải thực thi test thật. Tái sử dụng kết quả cũ không chứng minh trạng thái hiện tại.

## 16. Vì sao cache result có thể tạo false green?

Giả sử test xác minh migration và query:

1. Commit A chạy test thành công.
2. Test result được cache với key chỉ dựa trên tên task.
3. Commit B sửa migration nhưng cache key không thay đổi.
4. Pipeline khôi phục PASS của commit A và bỏ qua test.
5. Pipeline báo xanh dù migration mới chưa được kiểm tra.

Các nguồn false green khác:

- Test code thay đổi nhưng key không bao gồm test source.
- Fixture thay đổi nhưng key không bao gồm fixture.
- Environment variable hoặc feature flag đổi nhưng không được fingerprint.
- Database schema đổi ngoài repository.
- Dependency hoặc runtime đổi.
- External service state đổi.
- Test phụ thuộc thời gian hoặc random không được seed.
- Test bị skip nhưng report không phân biệt cached result và executed result.

Một cache result hợp lệ phải chứng minh input fingerprint khớp. Nếu không thể chứng minh, chạy test lại.

## 17. Cache build tool và test task

Một số build tool hỗ trợ cache output của task test. Khi bật, cần hiểu task input/output annotations và semantics của build cache.

Ví dụ Gradle có thể cache task output nếu task được đánh dấu cacheable và input/output được khai báo chính xác. Nhưng test task có thể tương tác với external service hoặc shared state không được biểu diễn trong task input. Trong trường hợp đó, cache hit có thể bỏ qua test dù môi trường đã thay đổi.

Nguyên tắc:

- Chỉ bật test task caching khi input đầy đủ và output tái sử dụng an toàn.
- Không cache integration/E2E task có trạng thái ngoài không được fingerprint.
- Đưa test source, runtime, fixture và config vào input.
- Xem xét tắt caching cho task kiểm tra trạng thái môi trường.
- Kiểm tra build scan/log để biết task executed, up-to-date hay FROM-CACHE.
- Không coi task skipped vì cache là một lần test thực thi mới.

Ví dụ cấu hình Gradle minh họa:

~~~kotlin
tasks.test {
    // Chỉ dùng cache nếu task thực sự hermetic
    // và mọi input ảnh hưởng kết quả đã được khai báo.
    outputs.cacheIf { providers.gradleProperty("cacheUnitTestResults").isPresent }
}
~~~

Đây chỉ là minh họa cơ chế opt-in; cần kiểm tra API Gradle version và task input/output thực tế của dự án trước khi dùng. Không bật cache test result toàn cục chỉ để giảm thời gian CI.

## 18. Cache key và invalidation cho test result

Test result cache cần key nghiêm ngặt hơn dependency cache. Một key khái niệm có thể gồm:

~~~text
test-result-key =
  commit/source fingerprint
  + test source fingerprint
  + dependency lock fingerprint
  + runtime/toolchain version
  + test config and flags
  + immutable fixture version/hash
  + relevant environment fingerprint
~~~

Nếu test có database schema hoặc migration, thêm schema fingerprint. Nếu test có locale/timezone, thêm giá trị đó. Nếu test có seed, thêm seed và generator version.

Tuy nhiên, key đầy đủ không giải quyết được một dependency ngoài thay đổi liên tục mà không có fingerprint đáng tin cậy. Với loại test đó, hãy thực thi lại hoặc dùng một environment snapshot có version rõ ràng.

Invalidation phải xảy ra khi bất kỳ input liên quan nào thay đổi. Không dùng TTL ngắn như một cách thay thế cho key chính xác; TTL chỉ giới hạn tuổi cache, không chứng minh kết quả vẫn hợp lệ.

## 19. Cache trust boundary và nguy cơ cache poisoning

Cache được chia sẻ giữa các branch, pull request hoặc contributor có thể tạo rủi ro bảo mật.

Một job không đáng tin cậy có thể ghi nội dung vào cache được job release tin cậy khôi phục. Nếu pipeline dùng cache để chứa executable artifact, script, compiler output hoặc package chưa xác minh, cache poisoning có thể ảnh hưởng build.

Nguyên tắc:

- Tách cache theo mức tin cậy, repository và branch policy.
- Không cho untrusted pull request ghi vào cache dùng cho release.
- Không lưu credential hoặc secret trong cache.
- Xác minh checksum/signature khi ecosystem hỗ trợ.
- Dùng cache key có scope rõ.
- Không restore executable build output từ nguồn không tin cậy.
- Xem xét quyền đọc/ghi remote cache.
- Có cách purge cache khi nghi bị nhiễm hoặc hỏng.

Dependency cache cũng có thể chứa package executable. Chỉ cache package từ registry đáng tin cậy và kiểm soát source/verification.

## 20. Cache artifact có thể phụ thuộc nền tảng

Một số cache có thể chia sẻ giữa runner; một số phải tách theo OS, architecture hoặc runtime.

Ví dụ:

- Java bytecode thường có tính portable hơn native binary, nhưng build output vẫn có thể phụ thuộc toolchain.
- Python wheel có thể phụ thuộc ABI, Python version, OS và architecture.
- Node native addon phụ thuộc platform và ABI.
- Browser binary/driver phụ thuộc OS và version.
- Test data JSON/CSV có thể portable, nhưng database snapshot thường phụ thuộc engine/version.
- File path và line ending có thể khác giữa Windows/Linux.

Không dùng một key chung cho mọi runner nếu artifact không portable. Cache key cần có OS/architecture/runtime khi đó là input của artifact.

## 21. Phân biệt cache hit, restore và task skip

Một pipeline có thể ghi các trạng thái khác nhau:

- Cache hit: tìm thấy nội dung theo key và khôi phục được.
- Cache miss: không tìm thấy cache phù hợp.
- Cache restore fallback: khôi phục từ key gần đúng.
- Task up-to-date: build tool xác định output đã phù hợp với input hiện tại.
- Task FROM-CACHE: output được khôi phục từ build cache.
- Test executed: test thực sự được chạy.
- Test skipped: test không được thực thi vì điều kiện hoặc cấu hình.
- Test result reused: kết quả trước được tái sử dụng theo cơ chế result cache.

Cần báo cáo riêng những trạng thái này. “Cache hit” của dependency không có nghĩa test bị skip. “Task FROM-CACHE” cũng không có nghĩa test vừa chạy. Một dashboard chỉ hiển thị số test PASS mà không phân biệt executed/reused có thể khiến nhóm hiểu sai độ bao phủ của pipeline.

## 22. Quan sát cache hiệu quả và độ tin cậy

Các chỉ số hữu ích:

- Dependency cache hit rate.
- Số byte tải từ remote registry.
- Thời gian dependency resolution.
- Build cache hit rate và task FROM-CACHE.
- Test data preparation duration.
- Dataset clone/seed duration.
- Test executed, skipped và reused counts.
- Test result cache hit rate.
- Cache restore/save failure.
- Cache corruption hoặc checksum mismatch.
- Tỷ lệ invalidation sau dependency/schema change.
- Số lần false green được phát hiện.

Không tối ưu chỉ theo hit rate. Hit rate cao nhưng test result cache không an toàn có thể giảm thời gian và đồng thời giảm độ tin cậy. Mục tiêu là giảm thời gian mà vẫn giữ đầy đủ xác minh cần thiết.

## 23. Điều tra khi cache gây ra lỗi

Khi nghi cache làm test sai:

1. Ghi pipeline run ID, commit, branch và runner.
2. Xác định chính xác loại cache được restore.
3. Ghi cache key, restore key và cache scope.
4. Kiểm tra lockfile, dataset/schema version và test source fingerprint.
5. Chạy lại với cache sạch hoặc cache disabled.
6. So sánh dependency resolution và test output.
7. Kiểm tra có test nào bị skipped/FROM-CACHE không.
8. Kiểm tra quyền ghi cache từ branch/job khác.
9. Purge cache có kiểm soát nếu nội dung hỏng hoặc không tin cậy.
10. Sửa key/invalidation và thêm regression check.

Chỉ xóa cache có thể làm lỗi biến mất tạm thời. Cần xác định vì sao cache cũ được coi là hợp lệ và bổ sung input còn thiếu vào key hoặc thay đổi loại dữ liệu được cache.

## 24. Ví dụ phân loại cache trong pipeline

Một pipeline có thể tổ chức như sau:

~~~text
Checkout source
      |
      v
Restore dependency cache
      |
      v
Resolve/install dependencies
      |
      v
Compile and package
      |
      v
Restore immutable test fixture
      |
      v
Create isolated test dataset for Run ID
      |
      v
Execute unit tests
      |
      v
Execute integration / E2E tests
      |
      v
Publish reports and evidence
      |
      v
Cleanup per-run data
~~~

Các quy tắc:

- Dependency cache dùng lockfile/toolchain key.
- Build cache dùng task input/output fingerprint.
- Fixture cache dùng dataset version và content hash.
- Working test data được tạo riêng theo Run ID.
- Test result cache chỉ áp dụng cho task deterministic và hermetic đã xác minh.
- Integration/E2E test kiểm tra môi trường hiện tại phải thực thi.
- Report được publish thành artifact để truy vết, không dùng thay test execution.
- Cleanup xóa dữ liệu của Run ID, không xóa shared fixture nguồn.

## 25. Ví dụ manifest cache trong CI

Một manifest có thể ghi rõ cache nào đã được dùng:

~~~yaml
ci_run:
  run_id: RUN-2026-042
  commit: 4a81d9c
  runner: linux-x64
  runtime: JDK-21

caches:
  dependencies:
    key: linux-jdk21-pom-7a91
    result: HIT
    source: trusted-main-cache

  build:
    key: compile-input-9b20
    result: MISS
    action: EXECUTED

  test_data:
    dataset: orders-regression-v7
    content_hash: sha256:example
    action: CLONED_PER_RUN

  test_results:
    unit:
      result: EXECUTED
      cacheable: false
    integration:
      result: EXECUTED
      cacheable: false

evidence:
  report: junit-report-reference
  logs: pipeline-log-reference
~~~

Đây là ví dụ minh họa. Không ghi secret, token hoặc thông tin cá nhân. Manifest nên phân biệt cache hit, miss, restore fallback, task execution và result reuse.

## 26. Quy trình quyết định có nên cache hay không

Có thể dùng các câu hỏi:

1. Nội dung có bất biến theo version/hash không?
2. Tất cả input ảnh hưởng đến nội dung có được định danh không?
3. Nội dung có chứa dữ liệu mutable hoặc nhạy cảm không?
4. Cache được chia sẻ giữa những branch/job/tenant nào?
5. Nếu cache sai, hậu quả là chậm hơn hay kết quả kiểm thử sai?
6. Có thể xác minh checksum hoặc schema không?
7. Khi nào phải invalidate?
8. Có thể chạy lại không dùng cache để so sánh không?

Hướng quyết định:

| Nội dung | Khuyến nghị |
|---|---|
| Package dependency đã pin | Cache, kiểm tra integrity |
| Compiler/build output | Dùng build cache theo input fingerprint |
| Fixture bất biến đã version | Có thể cache và xác minh content hash |
| Database làm việc của test | Clone riêng theo run; không chia sẻ trạng thái mutable |
| Kết quả unit test hermetic | Chỉ cache khi build tool theo dõi đủ input |
| Integration/E2E result phụ thuộc môi trường | Thực thi lại |
| Test report, trace, screenshot | Lưu artifact theo run và retention policy |
| Credential/secret | Không cache |

## 27. Checklist phân biệt và quản lý cache

~~~markdown
# CI cache and test integrity checklist

## Dependency and build cache
- [ ] Dependency key dựa trên lockfile/manifest và toolchain liên quan
- [ ] Package manager vẫn resolve và xác minh dependency
- [ ] Build cache theo dõi source, compiler options và task inputs
- [ ] Cache được tách theo OS/runtime khi artifact phụ thuộc nền tảng
- [ ] Cache write/restore tuân thủ trust boundary

## Test data cache
- [ ] Fixture nguồn có version và content hash
- [ ] Schema/migration và generator version được ghi
- [ ] Test mutable data trên clone/namespace riêng
- [ ] Không dùng trực tiếp working database của run trước
- [ ] Cleanup theo Run ID và ownership

## Test result cache
- [ ] Chỉ cache test deterministic/hermetic đã xác minh
- [ ] Key bao gồm test source, code, fixture, config và toolchain
- [ ] External state không được fingerprint thì test phải chạy lại
- [ ] Integration/E2E kiểm tra môi trường hiện tại không bị skip do cache cũ
- [ ] Executed, skipped và reused được báo cáo riêng

## Security and observability
- [ ] Không lưu secret hoặc dữ liệu nhạy cảm trong cache
- [ ] Cache trust boundary theo branch/job được xác định
- [ ] Có checksum/integrity verification phù hợp
- [ ] Có cache hit/miss, key và restore source trong log
- [ ] Có quy trình purge và điều tra cache corruption
- [ ] Test reports/artifacts được lưu riêng với cache
~~~

Checklist cần điều chỉnh theo CI provider, build tool, package manager, mức tin cậy của branch và loại test suite.

## 28. Tích hợp chính sách cache vào CI/CD

Một chính sách cache nên được quản lý như một phần của pipeline contract:

- Mỗi cache type có namespace, key, retention và owner riêng.
- Dependency cache invalidation theo lockfile/toolchain.
- Build cache invalidation theo task inputs.
- Test data cache invalidation theo dataset/schema/generator version.
- Test result cache chỉ bật cho test đã chứng minh tính deterministic và hermetic.
- Integration/E2E suite chạy lại khi cần xác minh trạng thái môi trường hiện tại.
- Cache restore/save được log và hiển thị trong report.
- Cache của untrusted branch không được ghi vào cache tin cậy của release.
- Có thao tác purge khi cache bị corrupt hoặc lộ dữ liệu.
- Pipeline giữ test report và evidence theo run ID.

Định kỳ kiểm tra cache key khi thêm dependency, migration, feature flag hoặc environment variable. Thay đổi pipeline có thể khiến key cũ không còn đủ input. Cần có review cho mọi thay đổi cho phép skip test hoặc mở rộng phạm vi cache.

## 29. Nguyên tắc kết luận

Dependency cache, build cache, test data cache và test result cache không thể dùng thay thế cho nhau. Dependency cache tái sử dụng package đã tải; build cache tái sử dụng output task; test data cache tái sử dụng fixture hoặc snapshot đã version hóa; test result cache tái sử dụng kết quả thực thi nếu input được xác định đầy đủ. Test report là artifact bằng chứng và không tự quyết định test có thể được bỏ qua.

Cache key phải phản ánh mọi yếu tố ảnh hưởng đến nội dung. Dependency cache thường có thể dùng fallback nếu package manager xác minh và resolve lại. Test data mutable phải được clone/cô lập theo Run ID. Test result cache cần điều kiện nghiêm ngặt; nếu test phụ thuộc trạng thái ngoài không được fingerprint, phải thực thi lại để xác minh môi trường hiện tại.

Chuỗi kiểm soát nên duy trì từ **cache type → content ownership → key/input fingerprint → restore policy → validation → execution/reuse decision → evidence → invalidation/retention**. Khi các lớp cache được tách rõ, pipeline vừa tiết kiệm thời gian vừa giữ được tính chính xác, độ bao phủ và khả năng truy vết của kết quả kiểm thử.

