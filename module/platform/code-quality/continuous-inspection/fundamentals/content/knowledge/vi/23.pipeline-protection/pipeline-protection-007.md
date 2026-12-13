# Cố định phiên bản công cụ và xác minh artifact khi cần

## 1. Vì sao cần kiểm soát phiên bản và artifact?

Continuous inspection phụ thuộc vào nhiều thành phần: CI runner, hệ điều hành, JDK, build tool, compiler, dependency resolver, test framework, scanner, plugin, rule profile và máy chủ phân tích. Pipeline cũng tạo ra các artifact như JAR/WAR, container image, test report, coverage report, SBOM và gói phát hành.

Nếu một thành phần thay đổi âm thầm, cùng một commit có thể tạo kết quả khác nhau giữa hai lần chạy. Tag container có thể trỏ tới image mới; action hoặc plugin có thể đổi nội dung; dependency range có thể resolve ra version khác; scanner mới có thể thay đổi parser, rule hoặc cách tính metric. Khi đó, nhóm khó phân biệt thay đổi do source với thay đổi do môi trường.

Artifact cũng cần được xác minh trước khi sử dụng. Một file report có tên đúng chưa chắc đến từ build đáng tin cậy, đúng commit hoặc chưa bị thay đổi. Nếu pipeline lấy nhầm artifact, bị thay thế hoặc hỏng trong quá trình truyền, coverage, test và analysis có thể sai. Package phát hành thậm chí có thể khác binary đã được kiểm tra.

Hai lớp kiểm soát cần được áp dụng:

- **Cố định phiên bản (version pinning):** chỉ định phiên bản hoặc định danh bất biến của công cụ và đầu vào ảnh hưởng đến kết quả.
- **Xác minh artifact (artifact verification):** kiểm tra tính toàn vẹn, nguồn gốc và danh tính của artifact trước khi đọc, phân tích, promote hoặc phát hành.

Hai việc này giúp pipeline có thể tái lập, kết quả dễ giải thích và chuỗi cung ứng phần mềm có thể truy nguyên.

## 2. Phân biệt pinning, locking và verification

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Version pinning | Chỉ định version công cụ cụ thể | JDK 21.0.x, scanner 6.x.y |
| Dependency locking | Ghi lại dependency đã được resolve | Gradle lock, package lockfile |
| Digest pinning | Gắn tài nguyên với nội dung bất biến | Container image theo SHA-256 digest |
| Checksum verification | Phát hiện bytes bị thay đổi | So SHA-256 thực tế với giá trị tin cậy |
| Signature verification | Xác minh chữ ký và publisher | Chữ ký artifact theo trust policy |
| Provenance verification | Xác minh artifact được tạo từ source/workflow nào | Attestation ghi commit và builder |
| Reproducible build | Tái lập output từ đầu vào đã kiểm soát | Hai build độc lập tạo output tương ứng |

Pinning cho biết pipeline định dùng đầu vào nào. Verification kiểm tra đầu vào hoặc output nhận được có đúng như kỳ vọng không. Một version được pin vẫn có thể tải từ nguồn bị xâm phạm; checksum lấy từ cùng nguồn không đáng tin cũng không chứng minh publisher.

## 3. Lập inventory công cụ

Trước khi pin version, xác định các thành phần thực sự tham gia build, test, scan và publish.

| Thành phần | Ví dụ | Rủi ro nếu không kiểm soát |
|---|---|---|
| CI runner/agent | Hosted hoặc self-hosted runner | OS image và phần mềm nền thay đổi |
| Runner/container image | Build image, scanner image | Tag có thể trỏ tới nội dung mới |
| Runtime/toolchain | JDK, Node.js, .NET SDK | Compiler/runtime tạo hành vi khác |
| Build tool | Maven, Gradle, npm, pnpm | Resolver và task behavior thay đổi |
| Build plugin | Compiler, test, coverage plugin | Report hoặc binary thay đổi |
| CI action/task | Checkout, upload artifact, setup JDK | Logic pipeline thay đổi |
| Scanner CLI/plugin | Static analyzer, SCA, language analyzer | Rule, parser và metric thay đổi |
| Quality profile/gate | Rule set, threshold, exclusions | Kết quả pass/fail thay đổi |
| Dependencies | Direct/transitive packages | Resolution không ổn định |
| Artifact tooling | Archive, signing, SBOM generator | Cách đóng gói/xác minh thay đổi |

Inventory nên có tên, version, nguồn tải, digest hoặc commit reference, owner, phạm vi sử dụng và lịch nâng cấp. Ưu tiên pin các thành phần có thể thay đổi kết quả, quyền thực thi hoặc tính toàn vẹn của pipeline.

## 4. Chọn định danh ổn định

| Định danh | Mức ổn định | Ghi chú |
|---|---|---|
| Nhánh như `main` | Thay đổi theo commit | Không phù hợp làm định danh runtime cố định |
| Tag di động như `latest` | Có thể bị di chuyển | Tránh dùng trong pipeline cần tái lập |
| Version cụ thể | Ổn định hơn | Cần kiểm tra registry có cho republish không |
| Commit SHA đầy đủ | Gắn với revision | Phù hợp với action/script từ Git |
| Container digest | Gắn với nội dung image | Ưu tiên digest thay cho tag |
| Package version + checksum | Gắn với release và bytes | Lấy checksum từ nguồn tin cậy |
| Artifact ID nội bộ + digest | Gắn với bản lưu cụ thể | Bảo vệ registry và metadata |

Pin theo version chưa chắc bất biến nếu registry cho phép thay package cùng version. Khi hệ sinh thái hỗ trợ, kết hợp version với checksum hoặc digest. Không tự tạo digest hay đoán commit SHA; lấy từ nguồn phát hành đáng tin cậy.

## 5. Cố định runtime và toolchain

Runtime ảnh hưởng trực tiếp tới compile, test và scanner. Chọn version rõ ràng và giữ nhất quán giữa local, CI và release khi yêu cầu tương thích.

| Thành phần | Cấu hình mong muốn | Cách xác minh |
|---|---|---|
| JDK | Version và vendor đã chọn | In version và kiểm tra distribution |
| Maven | Maven Wrapper với distribution cụ thể | Kiểm tra wrapper properties/checksum |
| Gradle | Gradle Wrapper với distribution cụ thể | Kiểm tra wrapper properties/checksum |
| Node.js | Version file/toolchain manager | Kiểm tra runtime thực tế trong job |
| .NET SDK | global.json với policy rõ | In SDK version sau khi cài |
| Python | Runtime version và dependency lock | Kiểm tra interpreter/package set |

Không chỉ ghi “Java 21” nếu tổ chức cần kiểm soát vendor, patch level hoặc distribution. Mức chi tiết phải phù hợp compatibility matrix và lịch vá bảo mật.

### 5.1. Maven Wrapper và Gradle Wrapper

Wrapper giúp repository chỉ định distribution của build tool. Ví dụ minh họa cho wrapper properties:

~~~properties
distributionUrl=https://repo.example.org/maven/apache-maven-3.9.x-bin.zip
distributionSha256Sum=<sha256-da-duoc-xac-minh>
~~~

Gradle Wrapper cũng hỗ trợ checksum distribution:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.x-bin.zip
distributionSha256Sum=<sha256-da-duoc-xac-minh>
~~~

URL và checksum phải lấy từ bản phân phối đã được tổ chức chấp thuận. Không dùng placeholder làm giá trị thật. Giữ wrapper files trong source control và review thay đổi như build code. Nếu dùng internal mirror, kiểm tra mirror đồng bộ đúng release và bảo vệ quyền publish.

### 5.2. SDK và compiler

Ghi nhận runtime vendor/version, compiler/toolchain, target bytecode, build flags, locale/timezone nếu ảnh hưởng output, OS và architecture khi có native dependency. Nếu CI dùng image có sẵn JDK, pin image digest; chỉ pin JDK trong setup step nhưng để runner image trôi nổi vẫn có thể tạo khác biệt.

## 6. Cố định scanner, plugin và quality policy

Scanner là một phần của bằng chứng continuous inspection. Version scanner có thể ảnh hưởng parser, rule implementation, issue lifecycle, coverage import và metric.

Quản lý version cho scanner CLI, Maven/Gradle plugin, language analyzer, dependency scanner, coverage importer, report converter, SBOM generator và CI integration.

Ngoài version, ghi nhận:

- Quality profile key và revision nếu nền tảng hỗ trợ.
- Quality gate và điều kiện.
- Rule parameters.
- Exclusions/inclusions.
- New-code definition và baseline.
- Server version và plugin compatibility.
- Thời điểm analysis.

Nếu server tự động cập nhật analyzer plugin, kết quả có thể đổi dù scanner client không đổi. Quản lý server-side version/policy hoặc ghi nhận revision tại thời điểm analysis.

Pinning không có nghĩa đóng băng vô thời hạn. Mỗi pin cần owner, lý do, ngày rà soát và kế hoạch nâng cấp. Theo dõi security advisory và compatibility matrix để cập nhật có kiểm soát.

## 7. Cố định CI actions, tasks và scripts

CI action/task có thể thực thi code với quyền của job. Nếu workflow tham chiếu action bằng tag di động, nội dung action có thể đổi mà không cần sửa workflow.

Thực hành:

- Pin action Git bằng commit SHA đầy đủ khi provider hỗ trợ.
- Dùng version tag chỉ khi tổ chức chấp nhận rủi ro và kiểm soát được tag.
- Review thay đổi action như review dependency.
- Hạn chế quyền mặc định của workflow.
- Ghi nhận action source và commit.
- Ưu tiên action chính thức hoặc đã được kiểm tra.
- Kiểm tra script tải động trước khi thực thi.

Ví dụ cú pháp minh họa:

~~~yaml
steps:
  - uses: vendor/checkout-action@<full-commit-sha>
  - uses: vendor/setup-java@<full-commit-sha>
~~~

Placeholder phải được thay bằng SHA đã xác minh. Nếu action đến từ repository nội bộ, vẫn cần kiểm tra commit, review và quyền ghi vào repository đó.

## 8. Pin container image bằng digest

Container image thường được tham chiếu bằng tag:

~~~text
registry.example.org/ci/java-build:21
~~~

Tag giúp con người nhận biết nội dung nhưng có thể được cập nhật. Với build cần tái lập, dùng digest:

~~~text
registry.example.org/ci/java-build@sha256:<image-digest>
~~~

Digest định danh nội dung image theo manifest. Với multi-architecture image, cần hiểu digest trỏ tới image index hay platform-specific manifest. Runtime có thể chọn manifest khác theo kiến trúc; ghi nhận platform nếu output phụ thuộc.

Quy trình:

1. Chọn image từ registry tin cậy.
2. Kiểm tra publisher và release metadata.
3. Xác minh signature/provenance nếu có.
4. Ghi digest vào cấu hình.
5. Dùng digest trong CI.
6. Quét image và cập nhật digest qua PR có review.
7. Giữ digest cũ để rollback.

Không coi tag như stable, lts hoặc latest là bất biến nếu registry không bảo đảm điều đó.

## 9. Dependency locking và transitive dependencies

Build không chỉ phụ thuộc dependency khai báo trực tiếp. Transitive dependencies, plugin dependencies và build extensions cũng ảnh hưởng kết quả.

Nên dùng lockfile khi package manager hỗ trợ, commit lockfile theo policy, chạy CI ở chế độ frozen/immutable, bật dependency verification/checksum, giới hạn repository nguồn, tránh version range không cần thiết và review dependency graph khi thêm/nâng package.

Ví dụ với npm, pnpm hoặc Yarn, dùng chế độ frozen/immutable lockfile đúng với package manager. Với Gradle, cân nhắc dependency locking và dependency verification. Với Maven, quản lý version qua dependency management/BOM và áp dụng repository policy; nếu cần kiểm soát checksum, cấu hình resolver/repository phù hợp.

Lockfile giúp ổn định lựa chọn version; nó không chứng minh package an toàn. Vulnerability, license và publisher trust vẫn cần được đánh giá.

## 10. Kiểm soát repository và nguồn tải

Cùng một version có thể được lấy từ nhiều repository hoặc mirror. Cần quyết định nguồn nào được phép cung cấp dependency và tool.

Một policy có thể quy định:

- Chỉ dùng registry nội bộ hoặc upstream đã phê duyệt.
- Giới hạn repository được phép resolve.
- Không cho phép HTTP không mã hóa.
- Xác thực TLS và chứng thư theo policy.
- Ghi repository URL trong build metadata.
- Kiểm tra checksum hoặc signature của package khi hỗ trợ.
- Không tải dependency động từ URL tùy ý trong build script.

Internal mirror giúp kiểm soát và cache nhưng cũng cần được bảo vệ. Giới hạn ai có thể publish, bật immutable artifact policy và audit thay đổi.

## 11. Phân biệt các loại artifact

| Loại artifact | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|
| Build output | JAR, WAR, binary, package | Tạo từ commit và toolchain dự kiến? |
| Container image | OCI image | Digest, publisher và platform đúng? |
| Test report | JUnit XML | Thuộc test run nào, đầy đủ và parse được? |
| Coverage report | JaCoCo XML, LCOV | Cùng commit/binary với source đang scan? |
| Static analysis report | SARIF hoặc report riêng | Scanner/version/scope đúng? |
| SBOM | CycloneDX, SPDX | Mô tả đúng artifact và dependency nào? |
| Provenance/attestation | Build metadata có chữ ký | Builder nào tạo artifact và từ input nào? |
| Release bundle | Package kèm manifest | Các thành phần khớp digest/version? |

Không phải mọi report đều cần chữ ký số độc lập. Nhưng report dùng để quyết định gate/release cần gắn với run, commit và artifact cụ thể; nguồn lưu trữ và quyền ghi phải được kiểm soát.

## 12. Digest và checksum: xác minh bytes

Checksum là giá trị tính từ nội dung file. Khi tải file, pipeline tính lại checksum và so sánh với giá trị mong đợi.

Ví dụ dùng SHA-256:

~~~text
expected = SHA256 từ manifest đáng tin cậy
actual   = SHA256(file vừa tải)

if actual != expected:
    reject artifact
~~~

Checksum phát hiện bytes bị thay đổi, lỗi truyền hoặc artifact không khớp manifest. Nhưng checksum không tự chứng minh ai tạo file. Nếu kẻ tấn công thay cả file lẫn checksum ở cùng một nguồn, phép so sánh vẫn có thể pass.

Do đó:

- Lấy checksum từ kênh tin cậy độc lập hoặc manifest đã được ký.
- Gắn digest với artifact identity.
- Dùng thuật toán hash được chấp thuận như SHA-256 hoặc mạnh hơn theo policy.
- So sánh digest chính xác trên bytes được tải.
- Ghi digest đã xác minh vào build/release metadata.
- Không tiếp tục xử lý nếu digest mismatch.

Không dùng MD5 hoặc SHA-1 làm cơ chế bảo đảm toàn vẹn chống tấn công khi policy yêu cầu thuật toán hiện đại.

## 13. Signature verification và danh tính publisher

Chữ ký số giúp kiểm tra artifact được ký bởi identity có khóa phù hợp và bytes chưa bị thay đổi sau khi ký.

Một quy trình xác minh cần kiểm tra:

- Chữ ký hợp lệ trên đúng artifact/digest?
- Certificate hoặc public key thuộc trust root được chấp thuận?
- Identity ký đúng publisher/project/release?
- Chứng thư còn hiệu lực hoặc bị thu hồi?
- Timestamp đáng tin và nằm trong policy?
- Signature format và thuật toán được hỗ trợ?

Chỉ kiểm tra “có file signature” là chưa đủ. Pipeline phải xác minh chữ ký bằng trust policy và xác nhận signer identity mong đợi.

### 13.1. Key management

Private signing key cần được bảo vệ trong KMS/HSM hoặc signing service phù hợp. Không commit private key vào repository, không đưa vào artifact và không cấp quyền đọc key cho mọi build job.

Ưu tiên signing credential ngắn hạn hoặc keyless signing nếu hệ sinh thái hỗ trợ. Trust policy cần giới hạn repository, workflow, branch/tag, builder identity và audience. Nếu key bị lộ, cần revoke, rotate và đánh giá artifact đã ký trong thời gian bị ảnh hưởng.

## 14. Provenance và build attestation

Provenance mô tả cách artifact được tạo. Attestation có thể liên kết:

- Artifact subject và digest.
- Source repository và commit SHA.
- Builder identity.
- CI workflow và run ID.
- Build parameters.
- Build materials/dependencies.
- Toolchain hoặc container image.
- Thời điểm tạo.
- Kết quả xác minh hoặc policy.

Provenance trả lời “artifact này được tạo như thế nào và từ đâu?”. Signature giúp xác minh attestation do identity tin cậy phát hành và chưa bị thay đổi.

Một provenance hữu ích phải được tạo bởi builder hoặc hệ thống đáng tin cậy. Một file JSON do job không tin cậy tự viết rồi upload không tự trở thành bằng chứng đáng tin.

Trước khi promote package, kiểm tra digest trong attestation bằng digest package nhận được; repository đúng; commit SHA đúng với commit đã review/merge; workflow identity thuộc builder được phê duyệt; build parameters/materials nằm trong policy; signature hợp lệ; artifact đến từ run được phép. Nếu không đạt, reject hoặc quarantine theo policy.

## 15. SBOM bổ sung thông tin gì?

Software Bill of Materials (SBOM) liệt kê các thành phần phần mềm được nhận diện trong artifact hoặc hệ thống, thường gồm package, version, quan hệ dependency và metadata theo định dạng.

SBOM giúp biết artifact chứa dependency nào, đối chiếu vulnerability advisory, hỗ trợ license review, theo dõi component khi có CVE mới, so sánh dependency giữa release và hỗ trợ incident response.

SBOM không tự chứng minh artifact an toàn, không thay thế signature/provenance và có thể không đầy đủ nếu generator không nhìn thấy mọi dependency hoặc component được đóng gói. Ghi tool/version, scope, format và digest artifact mà SBOM mô tả.

## 16. Xác minh artifact ngay trước khi tiêu thụ

Artifact có thể đi qua build, upload, download, unpack, scan, promote và deploy. Xác minh lúc tạo không đủ nếu artifact sau đó có thể bị thay đổi.

~~~mermaid
flowchart TD
    A[Build từ commit đã xác định] --> B[Tạo artifact và digest]
    B --> C[Tạo provenance và ký attestation]
    C --> D[Lưu artifact store bất biến]
    D --> E[Download artifact]
    E --> F[Kiểm tra digest]
    F --> G[Kiểm tra signature và provenance]
    G --> H{Policy hợp lệ?}
    H -->|Không| I[Reject hoặc quarantine]
    H -->|Có| J[Scan, test hoặc promote]
    J --> K[Deploy đúng digest đã xác minh]
~~~

Mỗi consumer cần xác minh theo mức rủi ro. Scanner job cần xác minh coverage report và source snapshot; release job cần xác minh package, SBOM và provenance; deployment cần dùng đúng image digest đã qua gate.

## 17. Kiểm tra report trong continuous inspection

Coverage và test report thường được tạo ở một job rồi chuyển cho scanner/dashboard job. Hãy kiểm tra:

- Report thuộc đúng commit SHA và pipeline run.
- Test task đã hoàn tất thành công.
- File có định dạng được hỗ trợ và parse được.
- Report không bị cắt cụt hoặc rỗng ngoài dự kiến.
- Module/source scope khớp với analysis.
- Coverage report khớp với binary và source đã test.
- Không dùng report cũ từ cache hoặc build khác.
- Manifest ghi rõ report path, digest và producer.

Coverage XML hợp lệ về cú pháp vẫn có thể sai ngữ nghĩa nếu được tạo từ commit khác. Digest nhận diện bytes; metadata commit/run xác định ngữ cảnh; cả hai đều cần thiết.

Nếu pipeline yêu cầu coverage cho bốn module, không chỉ xác nhận có một XML. Kiểm tra expected module list và xác nhận từng report cần thiết đã được tạo, tải xuống và parse. Thiếu report phải là missing/failed theo policy, không chuyển thành coverage zero hoặc pass giả. Nếu module không áp dụng, N/A cần có lý do.

## 18. Artifact store và chain of custody

Artifact store là một phần của chuỗi cung ứng. Cần bảo vệ dữ liệu và metadata.

- Bật immutable/versioned storage khi phù hợp.
- Giới hạn quyền upload, overwrite, delete và promote.
- Tách quyền producer khỏi quyền release approver.
- Dùng artifact ID hoặc digest thay cho tên file dễ trùng.
- Ghi uploader identity, run ID và timestamp.
- Bật audit log và retention policy.
- Không cho PR không tin cậy ghi đè artifact release.
- Dùng namespace riêng theo project, branch và run.
- Xác minh artifact sau khi tải từ store.

Chain of custody là lịch sử artifact đi qua các bước và identity nào. Nó giúp điều tra khi digest thay đổi, report không khớp hoặc package phát hành khác package đã test.

## 19. Promotion: build một lần, promote cùng artifact

Nếu mỗi môi trường tự build lại package, artifact ở staging có thể khác production dù cùng source branch. Khác biệt có thể đến từ dependency resolution, environment variables, build time, toolchain hoặc generated metadata.

Quy trình đáng tin cậy:

1. Build artifact từ commit và toolchain đã pin.
2. Tạo digest, provenance, SBOM và test/analysis evidence.
3. Xác minh và lưu artifact.
4. Promote đúng artifact/digest qua staging và production.
5. Chạy environment-specific validation mà không thay đổi package bytes.
6. Ghi nhận digest được deploy ở từng môi trường.

Nếu phải rebuild vì target platform hoặc cấu hình khác, coi đó là artifact mới, tạo provenance mới và chạy lại kiểm tra cần thiết. Không gắn evidence của artifact A cho artifact B chỉ vì cùng version string.

## 20. Kiểm soát cache và artifact tái sử dụng

Cache giúp pipeline nhanh hơn nhưng có thể làm sai kết quả nếu cache chứa output không tương ứng với đầu vào.

- Dependency cache: lưu package tải về; cần lock/version/checksum.
- Build cache: cache key phải bao gồm inputs cần thiết.
- Test/coverage artifact: gắn với commit, test execution và binary.
- Scanner cache: dùng theo semantics/version của scanner.
- Release artifact: không dùng chung vùng cache ghi đè.

Không dùng cache key chỉ theo tên branch nếu branch có thể thay đổi. Không dùng tên artifact như `latest-build.zip` làm định danh duy nhất. Gắn run ID và digest, sau đó xác minh trước khi tái sử dụng.

## 21. Policy khi verification thất bại

| Tình huống | Trạng thái | Hành động |
|---|---|---|
| Digest mismatch | Integrity failure | Reject artifact, điều tra nguồn |
| Signature invalid | Untrusted | Reject hoặc quarantine |
| Signer ngoài trust policy | Unauthorized publisher | Không promote |
| Provenance thiếu | Unverified origin | Chặn bước yêu cầu provenance |
| Commit SHA không khớp | Wrong source revision | Tạo lại từ đúng commit |
| Report không parse được | Invalid evidence | Fail check hoặc tạo report mới |
| SBOM thiếu metadata bắt buộc | Incomplete evidence | Tạo lại hoặc đánh dấu incomplete |
| Tool version ngoài allowlist | Policy violation | Dừng job, cập nhật pin qua review |
| Registry không truy cập được | Verification unavailable | Pending/fail theo policy, không tự pass |
| Chữ ký hết hạn/thu hồi | Trust failure | Kiểm tra timestamp policy và phát hành lại nếu cần |

Không tự động bỏ qua verification vì pipeline đang gấp. Emergency override cần approver có thẩm quyền, lý do, phạm vi, thời hạn và audit. Override không nên thay đổi artifact hoặc xóa bằng chứng thất bại.

## 22. Quản lý version drift và nâng cấp

Pinning tạo ổn định nhưng cần được cập nhật. Thiết lập chu kỳ review:

- Theo dõi release và security advisory.
- Xác định version đang dùng và version còn được hỗ trợ.
- Kiểm tra compatibility giữa JDK, build tool, plugin và scanner.
- Nâng trong branch/PR riêng.
- Chạy test và full analysis trên project đại diện.
- So sánh findings, coverage import, runtime và thời gian pipeline.
- Review digest/checksum mới.
- Phê duyệt và cập nhật manifest/pin.
- Theo dõi sau rollout và giữ phương án rollback.

Nếu scanner update làm tăng findings, xác định đó là rule mới, parser thay đổi hay source regression. Ghi version và policy revision để so sánh công bằng.

Định kỳ so sánh version khai báo với version thực tế trong job. Pipeline có thể pin JDK nhưng runner lại dùng JDK khác đứng trước trong PATH. In version và binary path ở đầu job để phát hiện. Tương tự, kiểm tra image digest, action commit, scanner plugin version và server-side analyzer revision.

## 23. Ví dụ pipeline Java: pin tool và xác minh report/artifact

Giả sử repository Java dùng Gradle, JDK, scanner và container image. Một workflow có thể:

1. Checkout đúng commit đã trigger.
2. Dùng CI action đã pin theo commit SHA.
3. Chạy JDK version đã phê duyệt.
4. Chạy Gradle Wrapper với distribution version và checksum được kiểm tra.
5. Resolve dependencies theo lock/verification policy.
6. Build và chạy tests.
7. Tạo JaCoCo XML và JUnit report.
8. Tạo manifest chứa commit SHA, run ID, tool versions và report digests.
9. Upload artifact vào store có quyền ghi giới hạn.
10. Scanner job lấy source đúng SHA và tải report.
11. Xác minh digest, manifest và expected module scope.
12. Chạy scanner version đã pin, chờ analysis hoàn tất.
13. Release job xác minh package digest, signature/provenance và SBOM trước khi promote.

Ví dụ cấu hình khái niệm:

~~~yaml
build:
  source:
    commit: "<reviewed-commit-sha>"
  runner_image:
    reference: "registry.example.org/ci/java@sha256:<approved-digest>"
  toolchain:
    jdk: "<approved-version>"
    gradle_wrapper: "<pinned-distribution>"
  dependency_policy:
    lockfile_required: true
    verification_required: true

evidence:
  reports:
    - path: "build/reports/jacoco/test/jacocoTestReport.xml"
      sha256: "<computed-digest>"
    - path: "build/test-results/test/"
      manifest: "reports-manifest.json"

release:
  artifact_digest: "<package-digest>"
  provenance_required: true
  signature_required: true
  sbom_required: true
~~~

Các giá trị trong ngoặc nhọn là placeholder, không phải cấu hình có thể chạy ngay. Workflow thật cần dùng cú pháp và tính năng mà CI provider, build tool, registry và signing service hỗ trợ.

## 24. Ví dụ manifest artifact

~~~yaml
artifact:
  name: order-service
  version: 2.4.0
  media_type: application/java-archive
  sha256: "<package-digest>"

source:
  repository: "https://git.example.org/commerce/order-service"
  commit: "<full-commit-sha>"

builder:
  workflow: "build-and-inspect"
  run_id: "<ci-run-id>"
  identity: "approved-ci-builder"
  image_digest: "sha256:<builder-image-digest>"

tools:
  jdk: "<approved-version>"
  gradle: "<pinned-version>"
  scanner: "<pinned-version>"

evidence:
  sbom:
    path: "order-service.cdx.json"
    sha256: "<sbom-digest>"
  provenance:
    path: "provenance.json"
    sha256: "<attestation-digest>"
  test_report:
    path: "junit.xml"
    sha256: "<test-report-digest>"
  coverage_report:
    path: "jacoco.xml"
    sha256: "<coverage-report-digest>"
~~~

Manifest liên kết các file nhưng bản thân manifest cũng cần được bảo vệ. Với release yêu cầu provenance, ký hoặc attest manifest theo trust policy và xác minh trước khi sử dụng.

## 25. Reproducible builds và giới hạn thực tế

Reproducible build hướng tới việc tạo cùng output từ cùng source và đầu vào đã kiểm soát. Điều này hữu ích để kiểm tra tính nhất quán của builder và phát hiện khác biệt bất ngờ.

Không phải mọi build đều dễ tái lập byte-for-byte. Timestamp, archive ordering, absolute paths, generated metadata, locale, timezone, random identifiers, native compiler và dependency không cố định có thể làm output khác.

Để tăng khả năng tái lập:

- Pin toolchain và dependency.
- Dùng lockfile/verification.
- Chuẩn hóa timestamp và archive metadata nếu công cụ hỗ trợ.
- Kiểm soát locale/timezone.
- Không tải dependency động không được ghi nhận.
- Ghi build parameters và environment.
- Chạy independent rebuild cho artifact quan trọng.
- So sánh digest và điều tra khác biệt.

Nếu không thể tạo byte-identical output, provenance vẫn giúp truy nguyên cách build và materials. Đừng tuyên bố reproducible chỉ vì hai build có cùng version string.

## 26. Bảo mật khi giải nén và xử lý artifact

Xác minh digest không bảo đảm archive an toàn để giải nén. Artifact có thể chứa path traversal, symlink độc hại, file quá lớn hoặc cấu trúc bất thường.

Trước khi unpack artifact không hoàn toàn tin cậy:

- Kiểm tra định dạng và giới hạn kích thước.
- Chặn path tuyệt đối và path có segment đi lên ngoài destination.
- Xử lý symlink/hardlink theo policy.
- Giới hạn số file và tổng dung lượng giải nén.
- Không giải nén vào thư mục chứa secret hoặc file hệ thống.
- Không tự động thực thi script trong archive.
- Dùng workspace cô lập và dọn sau job.

Sau khi xác minh digest/signature, vẫn phải kiểm tra nội dung và xử lý artifact theo mức độ tin cậy của producer.

## 27. Audit, retention và rollback

Giữ metadata đủ để điều tra và tái tạo kết quả:

- Artifact digest và logical identity.
- Source commit và repository.
- Builder identity, workflow và run ID.
- Toolchain, scanner, plugin và policy revision.
- Signature/provenance verification result.
- SBOM và report references.
- Người hoặc job promote artifact.
- Thời điểm và môi trường deploy.

Retention cần phù hợp vòng đời release, điều tra incident và nghĩa vụ tổ chức. Artifact cũ cần được bảo vệ khỏi overwrite; nếu xóa theo retention, giữ metadata/audit theo policy.

Khi rollback, deploy lại digest đã được xác minh trước đó. Không rebuild cùng version tag rồi giả định bytes giống nhau. Ghi nhận rollback event và lý do.

## 28. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng `latest` cho scanner hoặc image | Kết quả thay đổi ngoài review | Pin version và digest |
| Pin tag action nhưng tag có thể di chuyển | Workflow code có thể đổi | Pin commit SHA và review update |
| Chỉ pin JDK, bỏ qua build plugin | Build vẫn thay đổi theo plugin | Inventory và pin toolchain quan trọng |
| Có lockfile nhưng CI không dùng frozen mode | Resolver có thể thay dependency | Bật chế độ immutable/frozen |
| So checksum lấy từ cùng nguồn không tin cậy | Kẻ tấn công có thể thay cả file và checksum | Dùng manifest ký hoặc kênh tin cậy |
| Chỉ kiểm tra signature tồn tại | Không biết signer có được tin cậy không | Verify chain, identity và trust policy |
| Có SBOM nhưng không gắn digest artifact | Không rõ SBOM mô tả package nào | Gắn SBOM với subject digest |
| Dùng report từ build khác commit | Coverage/findings không khớp source | Verify commit, run ID và digest |
| Build lại ở từng môi trường | Artifact có thể khác nhau | Promote cùng digest đã xác minh |
| Cache artifact không có manifest | Khó biết nguồn gốc và tính phù hợp | Gắn run metadata và verify trước khi dùng |
| Không nâng pin vì sợ thay đổi | Công cụ cũ và vulnerability tồn tại | Lập lịch update có kiểm soát |
| Tắt verification khi registry lỗi | Artifact chưa xác minh vẫn được sử dụng | Giữ pending/fail hoặc override có audit |
| Tin archive sau khi checksum pass | Có thể giải nén path traversal/script độc hại | Kiểm tra nội dung trong sandbox |

## 29. Checklist cố định phiên bản và xác minh artifact

### Toolchain và dependency

- [ ] Runtime, compiler và build tool có version cụ thể.
- [ ] Maven/Gradle Wrapper được pin và checksum được xác minh.
- [ ] CI actions/tasks dùng revision bất biến khi hỗ trợ.
- [ ] Container image dùng digest cho pipeline quan trọng.
- [ ] Scanner CLI/plugin và analyzer policy có version/revision.
- [ ] Dependency lockfile được dùng ở chế độ frozen/immutable.
- [ ] Dependency verification và repository policy được cấu hình.
- [ ] Có owner, lịch review và quy trình nâng cấp pin.

### Artifact integrity và origin

- [ ] Artifact có digest được tính và lưu cùng metadata.
- [ ] Expected digest đến từ nguồn/manifest đáng tin cậy.
- [ ] Signature được verify theo trust policy nếu yêu cầu.
- [ ] Signer identity được kiểm tra.
- [ ] Provenance gắn đúng artifact digest, source commit và builder.
- [ ] SBOM gắn với đúng artifact và tool/version.
- [ ] Report gắn với đúng commit, run ID và analysis scope.
- [ ] Artifact được xác minh trước khi scan, promote hoặc deploy.

### Pipeline và lưu trữ

- [ ] Artifact store có quyền upload/overwrite/delete giới hạn.
- [ ] Artifact quan trọng được lưu bất biến hoặc có version.
- [ ] Build và release identity được tách theo nhiệm vụ.
- [ ] Promotion sử dụng cùng digest đã xác minh.
- [ ] Cache key phản ánh đầu vào và output cần thiết.
- [ ] Archive được kiểm tra trước khi giải nén.
- [ ] Audit log và retention đáp ứng nhu cầu truy nguyên.
- [ ] Có quy trình reject/quarantine và rollback.

### Governance và drift

- [ ] Có inventory công cụ và version đang dùng.
- [ ] So sánh version khai báo với version thực tế trong job.
- [ ] Theo dõi security advisory và end-of-support.
- [ ] Update pin được review và kiểm tra compatibility.
- [ ] Profile/gate revision được ghi nhận cùng analysis.
- [ ] Emergency override có owner, lý do, thời hạn và audit.

## 30. Nguyên tắc vận hành lâu dài

Cố định phiên bản giúp kiểm soát đầu vào; xác minh artifact giúp kiểm soát đầu ra và dữ liệu được chuyển giữa các job. Hai cơ chế cần được vận hành cùng nhau.

Duy trì inventory công cụ, version và digest; cập nhật qua pull request có review; kiểm tra version thực tế trong runtime; tạo manifest/provenance cho artifact quan trọng; xác minh digest, signature và nguồn gốc trước khi tiêu thụ. Với report inspection, gắn đúng commit, run và scope để tránh dùng bằng chứng cũ hoặc sai module.

Khi có bản vá bảo mật hoặc version mới, không giữ pin vô thời hạn. Thử nâng cấp trên môi trường đại diện, đo thay đổi của build và analysis, sau đó rollout có kiểm soát. Nếu verification thất bại, dừng hoặc quarantine artifact theo policy và giữ lại bằng chứng để điều tra.

## 31. Kết luận

Cố định phiên bản công cụ và xác minh artifact giúp continuous inspection tạo ra kết quả ổn định, có thể giải thích và truy nguyên. Pin runtime, build tool, plugin, scanner, CI action, container image và dependency theo version hoặc định danh bất biến phù hợp. Gắn report và package với commit, run ID và digest.

Checksum kiểm tra tính toàn vẹn của bytes; signature xác minh publisher theo trust policy; provenance mô tả builder, source và materials; SBOM mô tả thành phần của artifact. Không một cơ chế đơn lẻ nào thay thế các cơ chế còn lại. Khi pipeline xác minh bằng chứng trước khi scan, promote và deploy, nhóm có thể tin cậy hơn rằng artifact được kiểm tra chính là artifact đang được sử dụng.
