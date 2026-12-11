# Quản lý mã test cùng source và cấu hình thực thi

Mã kiểm thử, mã sản phẩm và cấu hình thực thi cùng tạo nên một kết quả kiểm thử. Khi source code thay đổi nhưng test đi theo một phiên bản khác, hoặc test chạy với cấu hình và dependency không được quản lý, nhóm khó biết chính xác kết quả CI phản ánh tổ hợp nào. Một lần chạy có thể xanh trên máy phát triển nhưng thất bại ở CI vì khác runtime, browser, dữ liệu, feature flag hoặc phiên bản service phụ thuộc.

Quản lý mã test cùng source và cấu hình thực thi giúp nhóm truy vết mối quan hệ giữa thay đổi sản phẩm, test, dữ liệu, dependency và môi trường. Mục tiêu là mỗi lần chạy có thể xác định được chính xác revision đã kiểm tra, tái lập được điều kiện cần thiết và giải thích được kết quả sau này.

## 1. Những thành phần cần được quản lý phiên bản

Một test run thường phụ thuộc vào nhiều thành phần hơn file test:

| Thành phần | Ví dụ | Thông tin cần quản lý |
| --- | --- | --- |
| Product source | Java, TypeScript, service code | Commit SHA, branch, release/tag |
| Test source | Unit, API, integration, UI, contract tests | Commit SHA, suite/module version |
| Build configuration | Maven/Gradle, npm scripts, compiler options | File cấu hình và plugin version |
| Dependency | JUnit, Playwright, testcontainers, mock libraries | Version và lockfile |
| Runtime/toolchain | JDK, Node.js, Python, browser, driver | Version hoặc image digest |
| Test configuration | Profile, timeout, feature flag, endpoint | File cấu hình, schema và revision |
| Test data | Fixture, seed, factory, dataset | Version, checksum hoặc dataset ID |
| Environment definition | Container, service compose, infrastructure code | Commit và image digest |
| CI pipeline | Workflow, job, reusable action | Revision của pipeline và action |
| Test result/artifact | JUnit XML, logs, traces, screenshots | Run ID, attempt ID, checksum và nguồn tạo |

Không phải mọi dữ liệu đều nên lưu trực tiếp trong Git. Mã nguồn, manifest, cấu hình không bí mật, migration và fixture nhỏ thường phù hợp với version control. Secret, dữ liệu cá nhân thật và artifact lớn cần được lưu trong hệ thống chuyên dụng với quyền truy cập, retention và reference rõ ràng.

## 2. Vì sao test nên đi cùng source?

Khi test được dùng để xác minh một thay đổi sản phẩm, hai phần thường có quan hệ chặt chẽ. Một pull request thay đổi business rule nên cập nhật test tương ứng trong cùng change set. Reviewer có thể xem implementation và bằng chứng kiểm tra trong một ngữ cảnh; CI chạy test trên đúng commit đang được review.

Các lợi ích:

- Test và source được review cùng nhau.
- Có thể checkout một commit để lấy đúng code và test tương ứng.
- Git history cho biết thay đổi nào làm behavior và test thay đổi.
- CI kiểm tra chính xác candidate commit thay vì một nhánh test độc lập có thể đã trôi phiên bản.
- Có thể dùng bisect hoặc revert để tìm revision gây regression.
- Thay đổi API, schema hoặc contract có thể đi kèm test và migration tương ứng.

Đưa test vào cùng repository không có nghĩa mọi test đều phải ở cùng thư mục với production code. Có thể tổ chức test theo module hoặc tầng, miễn là quan hệ phiên bản và build được quản lý rõ.

## 3. Khi nào nên dùng cùng repository và khi nào nên tách?

### Cùng repository

Phù hợp khi test phụ thuộc trực tiếp vào cấu trúc, API hoặc behavior của sản phẩm và cần thay đổi đồng bộ. Đây thường là lựa chọn đơn giản cho unit test, component test, integration test và phần lớn regression test của một ứng dụng.

### Repository riêng

Có thể phù hợp khi test framework được nhiều sản phẩm dùng chung, test được phát hành như một sản phẩm độc lập, hoặc nhóm kiểm thử cần lịch phát hành riêng. Khi tách, cần quản lý compatibility contract giữa test package và phiên bản sản phẩm.

| Tiêu chí | Cùng repository | Repository riêng |
| --- | --- | --- |
| Đồng bộ source/test | Dễ cập nhật trong cùng pull request | Cần phối hợp revision hoặc package release |
| Lịch sử thay đổi | Một commit có thể thể hiện thay đổi xuyên suốt | Lịch sử chia ở nhiều repository |
| Tái lập | Checkout một commit lấy được source và test | Cần manifest pin nhiều repository |
| Tái sử dụng test | Cần module/package nội bộ | Dễ phát hành package dùng chung |
| Rủi ro chính | Repository lớn, pipeline phức tạp | Version drift và compatibility mismatch |

Nếu test được tách riêng, không tham chiếu một nhánh luôn thay đổi như main để chạy kiểm thử phát hành. Hãy pin test repository vào commit SHA hoặc immutable tag, rồi lưu reference đó trong manifest của run.

## 4. Cấu trúc thư mục và ranh giới sở hữu

Cấu trúc nên thể hiện test thuộc module nào và cấu hình nào áp dụng cho từng tầng. Ví dụ:

~~~text
project/
  src/
    main/
    test/
      unit/
      component/
      integration/
      contract/
      e2e/
  test-support/
    fixtures/
    builders/
    assertions/
  config/
    test/
      defaults.yml
      local.example.yml
      ci.yml
  infra/
    test-environment/
      compose.yml
      containers/
  .github/
    workflows/
      test.yml
  pom.xml
  mvnw
  mvnw.cmd
~~~

Đây chỉ là một cách tổ chức. Dự án Gradle, npm hoặc monorepo có thể dùng cấu trúc khác. Điều quan trọng là mỗi test suite có owner, lệnh chạy, dependency và cấu hình xác định. Test support dùng chung cần được quản lý như API nội bộ: thay đổi helper có thể ảnh hưởng nhiều suite và nên có review cùng kiểm tra tương thích.

## 5. Đồng bộ thay đổi source và test trong commit

Khi một thay đổi source làm thay đổi behavior, pull request nên chứa test xác nhận behavior mới hoặc cập nhật test hiện có. Quy trình tham khảo:

1. Tạo branch từ revision nền đã xác định.
2. Sửa source và test liên quan trong cùng change set khi chúng phụ thuộc trực tiếp.
3. Cập nhật migration, fixture hoặc cấu hình nếu thay đổi yêu cầu.
4. Chạy test mục tiêu và test liên quan tại local.
5. Kiểm tra diff để bảo đảm test vẫn assert đúng contract.
6. Mở pull request với mô tả behavior thay đổi và bằng chứng chạy.
7. CI checkout chính xác commit được review và chạy test theo policy.
8. Chỉ merge khi các gate bắt buộc và review đã đạt.

Không cập nhật expected value chỉ để làm test xanh nếu chưa xác minh requirement đã thay đổi. Nếu behavior mới là chủ đích, ghi rõ thay đổi contract, compatibility và migration cần thiết.

Một test-only commit vẫn có thể hợp lệ, ví dụ tăng coverage cho behavior hiện có. Commit đó cần mô tả requirement hoặc risk được bổ sung và chạy trên đúng source revision.

## 6. Branch, commit và tag

Dùng branch để cô lập thay đổi, commit nhỏ có ý nghĩa và tag bất biến để xác định các mốc phát hành.

Quy ước hữu ích:

- Branch name gắn với issue hoặc mục tiêu thay đổi.
- Commit message mô tả behavior hoặc cấu hình được thay đổi.
- Pull request liên kết issue, requirement hoặc defect.
- Tag release không bị di chuyển sau khi đã phát hành.
- Build artifact ghi commit SHA và version thay vì chỉ ghi tên branch.
- Test report ghi source revision và test revision thực tế.

Ví dụ:

~~~text
git switch -c fix/order-total-rounding
git add src test
git commit -m "Fix order total rounding and add regression coverage"
git rev-parse HEAD
~~~

Các lệnh trên minh họa thao tác trên branch hiện tại. Trong pipeline, lấy SHA từ checkout thực tế và đưa vào metadata report. Không dùng tên branch làm định danh duy nhất vì nội dung branch có thể thay đổi theo commit mới.

## 7. Version hóa test suite

Không phải mọi dự án cần một số version riêng cho từng file test. Nếu test và source cùng repository, commit SHA thường đủ để xác định chính xác cả hai. Một version riêng hữu ích khi test suite được phát hành hoặc tiêu thụ độc lập.

Cần phân biệt:

- Product version: phiên bản ứng dụng hoặc service đang được kiểm tra.
- Test suite version: phiên bản bộ test hoặc package test.
- Test data version: phiên bản fixture/dataset.
- Environment version: phiên bản image, runtime và hạ tầng.
- Pipeline version: revision của workflow và reusable action.

Nếu phát hành test suite độc lập, có thể dùng semantic versioning theo compatibility contract:

| Thay đổi test suite | Mức version tham khảo |
| --- | --- |
| Sửa lỗi nội bộ, không đổi interface sử dụng | Patch |
| Thêm test, option hoặc report field tương thích | Minor |
| Đổi interface, config schema hoặc behavior runner gây breaking change | Major |

Không tăng version chỉ vì một test case mới được thêm nếu suite không có quy ước phát hành độc lập. Commit SHA và manifest vẫn là bằng chứng chính xác hơn một nhãn version tổng quát.

## 8. Quản lý dependency và lockfile

Dependency test có thể ảnh hưởng trực tiếp đến kết quả. Thay JUnit, Playwright, browser driver, testcontainers hoặc plugin build có thể làm thay đổi discovery, timing, assertion, report format và cách xử lý retry.

Thực hành nên áp dụng:

- Khai báo version dependency tường minh.
- Commit lockfile hoặc dependency lock khi hệ sinh thái hỗ trợ.
- Pin version của plugin build và toolchain.
- Tránh version động như latest hoặc range không được kiểm soát trong CI quan trọng.
- Cập nhật dependency qua pull request riêng hoặc change set có thể review.
- Chạy test suite liên quan sau nâng cấp.
- Ghi lại dependency resolution trong build log hoặc manifest.
- Có quy trình cập nhật bảo mật và xử lý dependency hết hỗ trợ.

Ví dụ Maven khai báo version cụ thể:

~~~xml
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <version>5.11.4</version>
  <scope>test</scope>
</dependency>
~~~

Ví dụ Gradle dùng version catalog:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
~~~

Version trong ví dụ chỉ minh họa cú pháp, không phải khuyến nghị chọn phiên bản hiện hành. Hãy dùng version đã được dự án kiểm tra và phê duyệt.

## 9. Quản lý cấu hình thực thi

Cấu hình ảnh hưởng kết quả cần được quản lý cùng lịch sử source. Ví dụ: profile test, timeout, locale, timezone, feature flag, base URL, browser options, parallelism, retry policy và endpoint của service phụ thuộc.

Nguyên tắc:

- Lưu cấu hình mặc định và cấu hình CI không chứa secret trong repository.
- Tách giá trị riêng theo môi trường bằng overlay có tên rõ ràng.
- Ghi schema hoặc validation cho cấu hình để phát hiện key sai và giá trị thiếu.
- Tránh để cùng một key có default khác nhau giữa local và CI mà không công bố.
- Ghi giá trị hiệu lực vào report nếu nó ảnh hưởng behavior.
- Dùng biến môi trường hoặc secret manager cho thông tin nhạy cảm.
- Không commit token, password, private key hoặc dữ liệu cá nhân thật.
- Có file example để người chạy biết các biến bắt buộc.

Ví dụ file cấu hình test:

~~~yaml
test:
  timeoutSeconds: 30
  locale: vi-VN
  timezone: Asia/Ho_Chi_Minh
  parallelism: 4
  retry:
    maxAttempts: 1
service:
  baseUrl: http://localhost:8080
~~~

File cấu hình thực tế có thể dùng profile hoặc biến môi trường. Report cần ghi profile và giá trị cấu hình đã resolve; không ghi secret hoặc token vào log.

## 10. Quản lý test data và fixture

Test data là một phần của điều kiện thực thi. Nếu fixture thay đổi mà không được version hóa, cùng commit có thể tạo kết quả khác nhau theo thời gian.

Nên quản lý:

- Seed script và fixture file cùng lịch sử thay đổi.
- Dataset ID, version hoặc checksum.
- Schema version và migration cần áp dụng.
- Factory/builder code và quy tắc tạo dữ liệu.
- Test account và namespace riêng cho từng run.
- Quy trình reset, cleanup và cách xử lý dữ liệu sót lại.
- Synthetic data thay cho dữ liệu cá nhân thật.
- Reference tới dataset lớn trong artifact/data store có version.

Không commit bản sao database lớn hoặc secret để làm test reproducible. Có thể lưu script tạo dữ liệu xác định và reference tới snapshot được quản lý trong hệ thống phù hợp. Nếu snapshot không còn khả dụng, cần báo giới hạn tái lập.

## 11. Version hóa môi trường kiểm thử

Môi trường kiểm thử cần được định nghĩa bằng code và version. Container image, service image, browser, driver, runtime, database và message broker có thể làm kết quả thay đổi.

Ví dụ container image nên pin tag bất biến hoặc digest:

~~~yaml
services:
  database:
    image: postgres:16.4
  application:
    image: registry.example.test/app:1.8.2
~~~

Trong môi trường yêu cầu tái lập nghiêm ngặt, nên pin digest thay vì chỉ tag, vì tag có thể được cập nhật. Ví dụ trên minh họa cấu trúc; thay bằng registry và version đã được tổ chức phê duyệt.

Ghi nhận tối thiểu:

- OS hoặc base image.
- Runtime và toolchain version.
- Browser và driver version nếu có UI test.
- Database, broker và service dependency version.
- Infrastructure definition revision.
- Feature flags và cấu hình môi trường.
- Region/locale/timezone nếu ảnh hưởng behavior.

Không giả định local và CI giống nhau chỉ vì cùng dùng một lệnh test. Hãy so sánh environment fingerprint khi kết quả khác nhau.

## 12. Quản lý migration và tương thích schema

Khi source thay đổi schema database hoặc event, test và migration phải được version hóa đồng bộ. Nếu test chạy trên schema khác với application revision, kết quả có thể không phản ánh một hệ thống có thể triển khai thực tế.

Với database migration:

- Đưa migration vào version control cùng source sở hữu schema.
- Migration có thứ tự và định danh rõ ràng.
- Test nâng cấp từ schema đang được hỗ trợ, không chỉ tạo database trống mới.
- Kiểm tra dữ liệu hiện hữu sau migration.
- Xác minh rollback hoặc forward-fix strategy theo policy.
- Giữ compatibility trong giai đoạn rolling deployment nếu nhiều version cùng chạy.
- Gắn test run với schema/migration revision thực tế.

Với event/API contract, version hóa schema và kiểm tra consumer/provider compatibility. Thay đổi field bắt buộc hoặc semantics có thể là breaking change dù code compile thành công.

## 13. Version hóa pipeline CI/CD

Pipeline là một phần của môi trường thực thi. Một thay đổi workflow có thể làm test không được discovery, đổi profile, chạy sai commit hoặc bỏ qua artifact.

Cần quản lý version:

- Workflow YAML và script build/test.
- Reusable workflow hoặc shared action.
- Container image và action reference.
- Matrix OS/runtime/browser.
- Trigger và test selection.
- Timeout, retry, parallelism và fail-fast policy.
- Artifact upload, retention và report aggregation.
- Permission của runner và secret scope.

Nếu dùng action bên ngoài, ưu tiên pin theo immutable commit SHA hoặc cơ chế pin được tổ chức phê duyệt. Với reusable workflow nội bộ, lưu revision cụ thể để biết pipeline nào đã tạo report.

## 14. Manifest liên kết source, test và môi trường

Một manifest của run giúp người khác biết chính xác tổ hợp nào đã được kiểm tra. Ví dụ:

~~~yaml
run:
  id: regression-2026-12-11-0042
  pipeline_revision: ci-workflow-sha
source:
  repository: orders-service
  commit: product-commit-sha
test:
  repository: orders-service
  commit: product-commit-sha
  suite: regression
  selection: regression-manifest-v7
dependencies:
  lockfile_checksum: sha256-example
environment:
  image_digest: sha256-image-example
  runtime: jdk-21
  database: postgres-16
configuration:
  profile: ci
  config_revision: config-commit-sha
data:
  fixture_version: orders-fixture-v12
result:
  report_ref: artifacts/regression-0042/junit.xml
~~~

Đây là ví dụ cấu trúc. Reference và checksum trong report thật phải là giá trị lấy từ lần chạy thực tế. Không điền placeholder vào report được công bố như bằng chứng thực thi.

Manifest nên được tạo tự động từ checkout, build tool, container runtime và test runner. Tránh nhập tay các revision vì dễ ghi nhầm.

## 15. Tái lập một lần chạy cũ

Khi cần điều tra regression, hãy tái lập đúng tổ hợp ban đầu trước khi thay đổi từng yếu tố:

1. Lấy run ID và manifest của lần chạy.
2. Checkout đúng source commit.
3. Checkout đúng test revision nếu test nằm repository riêng.
4. Cài dependency theo lockfile đã lưu.
5. Dùng đúng runtime, browser, container image và service versions.
6. Nạp đúng test configuration và fixture version.
7. Khởi tạo dữ liệu ở trạng thái ban đầu đã xác định.
8. Chạy cùng test selection và execution policy.
9. So sánh raw report và artifact với lần chạy gốc.
10. Ghi rõ mọi yếu tố không còn tái lập được.

Nếu một dependency hoặc image đã bị xóa, không thể tuyên bố tái lập hoàn toàn. Hãy ghi phần thiếu và dùng artifact/cache đã được lưu nếu policy cho phép.

## 16. Phát hành và tương thích giữa test suite với sản phẩm

Nếu test suite được phát hành riêng, cần định nghĩa compatibility matrix. Ví dụ một phiên bản contract test có thể hỗ trợ một dải product version nhất định; phiên bản mới hơn có thể yêu cầu schema mới.

| Thành phần | Cần ghi nhận |
| --- | --- |
| Test suite release | Version, commit, ngày phát hành |
| Product release | Version hoặc commit được hỗ trợ |
| Runtime | Dải version đã kiểm tra |
| Test data/schema | Version tương thích |
| Environment | Image hoặc profile đã xác minh |
| Breaking changes | Config, command, report schema hoặc dependency API thay đổi |

Không giả định test suite mới nhất luôn phù hợp với product cũ. Khi chạy compatibility matrix, mỗi tổ hợp cần run ID và manifest riêng.

## 17. Xử lý khi source, test hoặc config lệch phiên bản

Version drift thường xuất hiện khi test suite được cập nhật độc lập, pipeline dùng branch khác hoặc cấu hình bị sửa ngoài repository.

Khi phát hiện lệch:

- Xác định revision thực tế của từng thành phần.
- So sánh với manifest hoặc release compatibility matrix.
- Kiểm tra test có đang assert contract của product version khác không.
- Kiểm tra config schema và migration.
- Chạy lại trên tổ hợp được hỗ trợ.
- Đánh dấu run NOT_COMPARABLE nếu tổ hợp không hợp lệ.
- Tạo change request để đồng bộ version và bổ sung kiểm tra tự động.

Không sửa test expected để che một mismatch version. Trước hết xác định product, test và config nào là nguồn đúng theo release đang được đánh giá.

## 18. Quản lý thay đổi và rollback

Mỗi thay đổi test/config cần có lịch sử và cách quay lại revision đã biết:

- Dùng pull request để review code, fixture, dependency và pipeline.
- Chia thay đổi lớn thành các commit có mục đích rõ.
- Giữ tag hoặc release artifact bất biến.
- Lưu manifest của run trước khi cập nhật toolchain.
- Nâng cấp dependency theo nhóm nhỏ để dễ xác định nguyên nhân.
- Khi regression xuất hiện, revert hoặc forward-fix theo quy trình release.
- Không force-update tag đã phát hành hoặc sửa report cũ để che lịch sử.
- Nếu rollback config, ghi revision được khôi phục và chạy lại gate liên quan.

Rollback test code và rollback product code cần được phối hợp. Một test mới có thể không chạy được trên product cũ; một product rollback có thể cần test revision tương thích. Manifest giúp xác định cặp revision phù hợp.

## 19. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ version source, không version test | Không biết test nào tạo ra kết quả | Ghi test commit hoặc suite release |
| Test repository riêng luôn chạy nhánh mới nhất | Kết quả không tái lập | Pin commit hoặc immutable tag |
| Không commit lockfile | Dependency resolution thay đổi theo thời gian | Dùng lockfile và version tường minh |
| Dùng tag container có thể bị thay đổi | Cùng config tạo môi trường khác | Pin digest khi cần tái lập nghiêm ngặt |
| Commit secret vào config | Rò rỉ thông tin xác thực | Dùng secret manager/CI secret |
| Chỉ lưu tên profile, không lưu giá trị đã resolve | Không giải thích được khác biệt local/CI | Lưu config fingerprint và giá trị không nhạy cảm |
| Fixture sửa mà không tăng version | Kết quả cũ khó tái lập | Version hóa seed/dataset |
| Pipeline đổi nhưng không review | Test bị bỏ qua hoặc chạy sai revision | Version hóa workflow và action |
| Chỉ chạy migration trên database trống | Bỏ sót lỗi nâng cấp dữ liệu thật | Test từ schema được hỗ trợ |
| Di chuyển tag release đã dùng | Mất tính bất biến của artifact | Phát hành tag mới |
| Chỉ lưu summary, bỏ raw report | Khó phân tích test/attempt cụ thể | Lưu report thô và artifact theo retention |

## 20. Checklist quản lý phiên bản mã test cùng source và cấu hình

- [ ] Xác định repository sở hữu source, test, fixture và cấu hình.
- [ ] Test thay đổi cùng behavior được cập nhật trong cùng change set khi phù hợp.
- [ ] Mỗi lần chạy ghi source commit và test revision.
- [ ] Test suite độc lập có version và compatibility contract.
- [ ] Dependency và plugin build có version tường minh.
- [ ] Lockfile được lưu và dùng trong CI.
- [ ] Runtime, browser, driver và container image được pin hoặc ghi nhận.
- [ ] Cấu hình mặc định và CI được version hóa; secret nằm ngoài repository.
- [ ] Test data, seed, fixture và schema revision được xác định.
- [ ] Migration và contract schema được kiểm tra tương thích.
- [ ] Pipeline, reusable action và test selection được version hóa.
- [ ] Run manifest liên kết source, test, config, environment và data.
- [ ] Raw report và artifact có run ID, retention và reference.
- [ ] Có thể checkout và tái lập một lần chạy cũ trong giới hạn đã công bố.
- [ ] Compatibility matrix được dùng khi test suite phát hành riêng.
- [ ] Pull request review bao gồm thay đổi source, test, config và pipeline liên quan.
- [ ] Rollback không làm mất lịch sử revision hoặc sửa report cũ.

Quản lý mã test cùng source và cấu hình thực thi là cách giữ cho kết quả kiểm thử gắn với đúng phiên bản và điều kiện đã tạo ra nó. Khi source/test được đồng bộ, dependency và môi trường được pin, fixture và cấu hình được version hóa, pipeline được quản lý như code và mỗi run có manifest đầy đủ, nhóm có thể tái lập kết quả, điều tra regression và phát hành thay đổi với bằng chứng truy vết rõ ràng.
