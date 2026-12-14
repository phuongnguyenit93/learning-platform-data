# Không dùng việc cache trúng như bằng chứng kết quả đã được kiểm tra

Trong module `DEVSECOPS_PIPELINE_SECURITY`, cache giúp giảm thời gian tải dependency, biên dịch và xử lý dữ liệu trung gian. Một cache hit chỉ cho biết hệ thống tìm thấy dữ liệu được lưu dưới key hoặc phạm vi khôi phục phù hợp. Nó không chứng minh test đã chạy cho commit hiện tại, lỗ hổng đã được đánh giá theo cơ sở dữ liệu mới nhất, policy hiện hành đã được áp dụng hay artifact sắp phát hành chính là nội dung đã kiểm tra.

Rủi ro xuất hiện khi pipeline dùng cache để bỏ qua security gate, khôi phục file `passed.json` hoặc scan report cũ rồi đánh dấu job thành công. Báo cáo đó có thể thuộc source revision khác, artifact digest khác, scanner version khác hoặc bộ quy tắc đã lỗi thời. Ngay cả khi cache key chứa commit SHA, kết quả scan vẫn có thể cũ vì vulnerability database và policy thay đổi độc lập với source.

Nguyên tắc của bài học là **cache có thể tăng tốc phép tính, nhưng bằng chứng kiểm tra phải được tạo hoặc xác minh lại cho đúng đối tượng, đúng công cụ, đúng policy và đúng thời điểm**. Khi tái sử dụng kết quả tính toán, pipeline phải chứng minh tính đầy đủ của input, tính toàn vẹn của output, nguồn tạo, phạm vi tin cậy và độ mới. Nếu không chứng minh được, chạy lại kiểm tra hoặc từ chối gate.

## 1. Phân biệt cache hit, kết quả tính toán và bằng chứng kiểm tra

Ba khái niệm này thường bị trộn lẫn trong pipeline:

- **Cache hit:** cache backend tìm thấy entry theo key, prefix hoặc quy tắc lookup của nền tảng và khôi phục dữ liệu.
- **Kết quả tính toán:** file hoặc output do một lần chạy trước tạo ra, ví dụ object file, test report, scan JSON hoặc SBOM.
- **Bằng chứng kiểm tra:** bản ghi có thể xác minh rằng một kiểm tra cụ thể đã được thực hiện hoặc được tái sử dụng hợp lệ cho một đối tượng xác định, bởi công cụ và policy xác định, với kết quả có thể truy vết.

Cache hit không tự chứng minh hai khái niệm còn lại. Cache service thường không biết file trong entry được tạo bởi test runner nào, report gắn với image digest nào hoặc scanner đã dùng bộ dữ liệu lỗ hổng nào. Key có thể trùng nhưng nội dung bị ghi sai; nội dung có thể đúng nhưng đã cũ; report có thể hợp lệ nhưng không áp dụng cho artifact hiện tại.

| Tình huống | Cache có thể giúp? | Có thể coi cache hit là gate pass? |
|---|---|---|
| Tải lại package đã khóa bằng lockfile | Có | Không; package manager vẫn phải kiểm tra integrity và cài theo lockfile |
| Tái sử dụng compiler object theo input đầy đủ | Có | Không; cache hit chỉ là tối ưu build, các gate yêu cầu vẫn chạy |
| Khôi phục file test report từ commit trước | Có thể lưu để tham khảo | Không; report phải gắn đúng source/test config và có bằng chứng hợp lệ |
| Khôi phục `scan-passed.json` theo branch name | Có thể xảy ra | Không; branch name không định danh artifact, scanner hay policy |
| Tái sử dụng vulnerability database đã kiểm tra freshness | Có | Chỉ khi scanner xác minh version/age và vẫn scan artifact hiện tại |
| Khôi phục SBOM cũ theo tag mutable | Có thể xảy ra | Không; SBOM phải gắn digest của artifact đang xét |
| Tái sử dụng attestation đã ký cho cùng artifact digest | Có thể | Có thể, nếu chữ ký, signer, subject, claims, policy và freshness đều được xác minh |

### Bằng chứng phải nói rõ điều gì đã xảy ra

Một dấu `success` của job không đủ nếu không biết job thực sự chạy scanner hay chỉ restore một file cũ. Bằng chứng cần chỉ ra phép kiểm tra, đối tượng được kiểm tra, công cụ/phiên bản, policy/rule set, thời điểm, nguồn dữ liệu và danh tính thực hiện. Nếu kết quả được tái sử dụng từ một phép tính trước, phải ghi rõ đó là reuse, nguồn gốc của kết quả và lý do kết quả vẫn còn hiệu lực.

## 2. Vì sao cache key đúng vẫn chưa đủ

Cache key thường đại diện cho một tập input được chọn trước. Nếu bỏ sót một input có ảnh hưởng đến kết quả, key có thể giữ nguyên dù kết quả cần được tính lại. Nếu input bên ngoài thay đổi, key source-based cũng có thể giữ nguyên.

Ví dụ key chỉ gồm commit SHA có thể không phản ánh:

- Scanner version, plugin hoặc rule set.
- Vulnerability database, threat feed hoặc advisory snapshot.
- Policy version, threshold và exception list.
- Build flags, target platform, compiler hoặc runtime.
- Test harness, fixture, environment variable và service dependency.
- Base image digest hoặc package đã resolve.
- Identity/permission context và trust domain.
- Thời gian tối đa mà một kết quả được phép tái sử dụng.

Hash của lockfile không thể đại diện cho vulnerability database được cập nhật hằng ngày. Hash của source không thể đại diện cho policy vừa thay đổi. Hash của workflow không thể đại diện cho artifact đã bị thay thế sau build. Vì vậy, mỗi loại kết quả cần định nghĩa input set và điều kiện freshness riêng.

### Key xác định dữ liệu; policy xác định tính hợp lệ

Key giúp tìm một entry. Policy quyết định entry đó có được dùng cho mục đích hiện tại hay không. Không để quy tắc lookup cache tự trở thành quy tắc chấp nhận security gate.

## 3. Những loại kiểm tra không nên bị bỏ qua chỉ vì cache hit

Các kiểm tra sau thường phải được thực hiện cho source hoặc artifact hiện tại:

| Kiểm tra | Vì sao cần thực hiện lại hoặc xác minh riêng |
|---|---|
| Unit/integration test bắt buộc | Source, test, fixture hoặc môi trường có thể thay đổi; report cũ không chứng minh commit hiện tại đã chạy |
| SAST | Rule set, engine và source có thể đổi; incremental cache phải được công cụ quản lý và tạo kết quả mới cho revision hiện tại |
| Secret scanning | Secret có thể được thêm, di chuyển, encode hoặc thay rule; cache report cũ không thấy thay đổi mới |
| Dependency/SCA scan | Advisory database và policy thay đổi độc lập với lockfile |
| Container/image scan | Phải scan đúng image digest; tag hoặc tên image không đủ |
| IaC/configuration scan | Module, provider, policy và target environment có thể thay đổi |
| License/compliance check | Danh mục license, exception và quy tắc pháp lý có thể được cập nhật |
| SBOM validation | SBOM phải mô tả đúng artifact digest và generator/schema hiện hành |
| Provenance verification | Cần xác minh attestation, signer, subject digest và trust policy cho artifact hiện tại |
| Release approval | Approval phải gắn với đúng digest và môi trường, không chỉ tên version |

Một số công cụ có cơ chế incremental analysis hoặc task cache chính thức. Có thể dùng chúng để giảm lượng tính toán nếu công cụ bảo đảm input tracking và xuất ra kết quả mới cho revision hiện tại. Tuy nhiên, pipeline vẫn cần xác minh execution record, report identity, coverage và gate status. Không tự bỏ qua job chỉ vì một file report tồn tại.

## 4. Rủi ro khi cache trạng thái pass/fail

Các file như `passed`, `scan-ok`, `test-success`, `policy-approved.json` hoặc marker tương tự đặc biệt nguy hiểm khi được dùng làm điều kiện skip. Một file có thể tồn tại dù job tạo nó đã kiểm tra source khác, dùng scanner cũ hoặc chạy trong môi trường có quyền khác.

Ví dụ anti-pattern:

```yaml
steps:
  - uses: actions/cache/restore@<FULL_COMMIT_SHA>
    id: old-scan
    with:
      path: .ci-cache/scan-passed.json
      key: scan-${{ github.ref_name }}

  - name: Run scanner only on cache miss
    if: steps.old-scan.outputs.cache-hit != 'true'
    run: ./ci/scan.sh

  - name: Mark gate passed
    run: test -f .ci-cache/scan-passed.json
```

Mẫu này sai vì cache key theo branch name không ràng buộc report với source SHA, artifact digest, scanner version, database, policy hoặc signer. Cache hit có thể bỏ qua scanner và chỉ kiểm tra file tồn tại.

Các biến thể cũng nguy hiểm:

- Dùng cache key theo tên tag `latest` hoặc branch `main`.
- Cache test report rồi bỏ qua test khi report có mặt.
- Cache `exit-code=0` hoặc marker `gate-passed`.
- Chỉ so sánh timestamp file mà không xác minh nguồn tạo.
- Dùng cache report do pull request ghi trong job release.
- Cho phép `continue-on-error` hoặc `always()` làm gate pass dù scanner không chạy.

Không lưu trạng thái quyết định bảo mật như một file tùy ý rồi coi file đó là authority. Nếu cần lưu evidence, dùng hệ thống attestation/report có schema, chữ ký, digest và verifier policy.

## 5. Gắn kết quả với đúng source và artifact

Kết quả kiểm tra cần gắn với đối tượng bất biến. Với source, dùng repository URI và commit SHA; với container/package/file, dùng digest; với cấu hình, dùng digest của các file/parameter có ảnh hưởng.

Một record kết quả nên xác định:

- Repository/project và source commit SHA.
- Build definition/workflow revision và invocation ID.
- Artifact subject name cùng digest nếu kiểm tra artifact.
- Scanner/test runner và phiên bản chính xác.
- Rule set/policy version hoặc digest.
- Vulnerability/advisory database version, digest hoặc timestamp snapshot.
- Input/materials đã resolve, gồm lockfile, base image và dependency digest khi liên quan.
- Thời điểm bắt đầu/kết thúc và trạng thái thực thi.
- Kết quả, mức độ nghiêm trọng, coverage và lỗi kỹ thuật.
- Identity phát hành report/attestation và vị trí bằng chứng.

Không chỉ ghi branch hoặc version string. Branch có thể di chuyển; tag có thể bị thay; version có thể được publish lại nếu registry không khóa immutable. Nếu artifact được đóng gói lại hoặc ký lại làm digest đổi, kết quả scan/approval gắn với digest cũ không tự động áp dụng cho digest mới.

### Ví dụ về ràng buộc kết quả

```text
source = repo:acme/payments-api@<COMMIT_SHA>
artifact = registry.example.internal/payments/api@sha256:<IMAGE_DIGEST>
scanner = image-scanner@<VERSION>
rules = security-policy@sha256:<POLICY_DIGEST>
database = vuln-db@sha256:<DATABASE_DIGEST>
invocation = ci://runs/<RUN_ID>/jobs/image-scan
result = PASS
```

Đây là mô hình định danh minh họa. Hệ thống thực tế cần dùng schema report/attestation đã thống nhất và lưu bằng chứng ở nơi có quyền truy cập, retention và audit phù hợp.

## 6. Freshness của kết quả bảo mật

Độ mới không chỉ phụ thuộc source revision. Một kết quả có thể còn đúng về mặt source nhưng không còn đủ mới theo dữ liệu bảo mật hoặc policy.

Các nguồn thay đổi độc lập gồm:

- Vulnerability database, vendor advisory và threat intelligence.
- Scanner engine, parser, plugin và rule pack.
- Security baseline, severity threshold và policy exception.
- Danh sách package/registry bị cấm hoặc license policy.
- Trust root, signer revocation và builder allowlist.
- Certificate, issuer và policy xác minh attestation.
- Môi trường triển khai và cấu hình runtime.

Mỗi loại evidence cần có freshness rule. Ví dụ, một SCA report có thể yêu cầu vulnerability database không cũ hơn một khoảng thời gian do tổ chức quy định; một attestation chữ ký có thể cần kiểm tra trạng thái signer/revocation tại thời điểm xác minh; test report có thể cần khớp hoàn toàn source/test configuration và không có TTL thay thế cho revision matching.

### Không dùng TTL chung cho mọi bằng chứng

TTL là một điều kiện hữu ích nhưng không đủ. Một report mới một giờ vẫn vô dụng nếu thuộc digest khác. Một report cũ vài ngày có thể vẫn hợp lệ cho một phép kiểm tra deterministic nếu tất cả input bất biến và policy cho phép; ngược lại, vulnerability scan có thể cần chạy lại ngay khi advisory mới xuất hiện. Freshness cần được xác định theo loại kiểm tra và rủi ro.

## 7. Cache dữ liệu scanner khác với cache kết quả scanner

Có thể cache dữ liệu phục vụ scanner để giảm tải tải xuống, nhưng phải phân biệt rõ:

- **Scanner database/cache:** dữ liệu tham chiếu để scanner tra cứu, ví dụ vulnerability DB hoặc rule package.
- **Scan result/report:** kết quả scanner tính trên một source/artifact cụ thể.

Cache database không có nghĩa được bỏ qua scan. Scanner vẫn phải chạy trên đúng đối tượng, kiểm tra database version/age và ghi nhận database snapshot đã dùng. Cache report cần được coi là evidence riêng và chỉ tái sử dụng nếu mọi điều kiện hợp lệ đều được xác minh.

Ví dụ một luồng an toàn:

1. Khôi phục vulnerability database cache theo scanner/database version.
2. Kiểm tra database timestamp, digest hoặc metadata freshness theo scanner.
3. Nếu database cũ hoặc không xác minh được, cập nhật hoặc fail closed theo policy.
4. Scan artifact hiện tại bằng digest bất biến.
5. Ghi report mới, scanner version, database identity và artifact digest.
6. Đánh giá policy hiện hành và phát hành evidence gắn với invocation.

Không dùng cache key theo commit SHA để quyết định vulnerability database còn mới hay không. Nguồn dữ liệu bảo mật thay đổi mà source commit không thay đổi.

## 8. Cache test và build task có điều kiện

Một số build system hỗ trợ task cache hoặc remote build cache. Cơ chế này có thể bỏ qua việc thực thi task khi hệ thống cho rằng input giống lần trước. Đối với task tạo output deterministic như compile, đây có thể là tối ưu hợp lệ nếu input tracking đầy đủ và cache được bảo vệ. Với task kiểm tra bảo mật, test có side effect hoặc phụ thuộc dịch vụ ngoài, cần thận trọng hơn.

Trước khi cho phép task cache, xác minh:

- Tất cả source, test, fixture, config, environment và dependency ảnh hưởng kết quả đều được khai báo là input.
- Output được xác định rõ, không bao gồm secret hoặc trạng thái ngoài task.
- Task deterministic hoặc có semantics tái sử dụng được chứng minh.
- Không có network call, thời gian, randomness, external service hoặc state ẩn làm thay đổi kết quả mà task engine không theo dõi.
- Cache writer và reader thuộc trust domain phù hợp.
- Build system có thể xác minh entry integrity và task key.
- Evidence ghi nhận task được thực thi hay output được tái sử dụng.

### Test có phụ thuộc môi trường

Integration test phụ thuộc database, service version, feature flag, test data hoặc thời điểm có thể cho kết quả khác dù source không đổi. Cache kết quả của test như vậy dễ tạo false pass. Chạy lại test hoặc tạo môi trường test hermetic có input được định danh đầy đủ.

### Incremental static analysis

Incremental SAST có thể chỉ phân tích file thay đổi dựa trên database trạng thái trước. Cần xác minh công cụ đã xử lý đúng merge base, rename/delete, generated code và rule update. Nếu scanner/rule set đổi, phải invalidate trạng thái incremental hoặc chạy full scan theo policy. Báo cáo cuối phải đại diện cho toàn bộ source revision hiện tại, không chỉ diff nếu release policy yêu cầu full coverage.

## 9. Cache và test report trong CI

Test report có thể được lưu làm artifact để phục vụ điều tra, nhưng không nên dùng một report cũ như dấu hiệu test đã chạy ở lần hiện tại.

Một pipeline hợp lý:

- Cache dependency/tool download để giảm thời gian setup.
- Build/test theo source và test configuration hiện tại.
- Xuất report mới trong thư mục run-specific.
- Gắn report với source SHA, test suite/version, environment và invocation ID.
- Upload report làm artifact có retention và access control phù hợp.
- Required check chỉ thành công khi test step chạy hoặc có cơ chế reuse được build system xác minh, và kết quả đáp ứng policy.

Nếu tổ chức cho phép reuse task result, record phải phân biệt `executed` và `reused`. Không giả mạo thời gian chạy hiện tại cho kết quả từ cache; không gán run ID mới cho report cũ nếu không có quan hệ provenance rõ ràng.

## 10. Cache và SAST/secret scanning

SAST và secret scanning có thể dùng cache để tăng tốc parsing hoặc incremental analysis. Tuy nhiên, thay đổi source, rule, scanner, baseline hoặc ignore list có thể làm thay đổi kết quả.

Các yêu cầu:

- Report cuối phải tham chiếu source commit hiện tại và scanner/rule version.
- File mới, rename, delete và generated source phải được xử lý đúng.
- Thay đổi `.gitignore`, scanner config, suppression và baseline phải kích hoạt review.
- Rule update cần invalidate cache hoặc chạy lại phần phân tích bị ảnh hưởng.
- Secret scan phải xem xét cả lịch sử/working tree theo mục tiêu policy; không dùng report cũ để bỏ qua file mới.
- Suppression phải có owner, lý do và thời hạn; không cache marker `no-findings`.
- Nếu incremental state thiếu hoặc không tin cậy, chạy full scan.

Một report SAST `0 findings` chỉ có ý nghĩa khi chứng minh scanner đã đánh giá phạm vi cần thiết với rule set được yêu cầu. Cache hit không chứng minh coverage.

## 11. Cache và SCA/dependency scanning

SCA phụ thuộc cả dependency graph lẫn nguồn advisory. Lockfile có thể không đổi trong khi một lỗ hổng mới được công bố. Vì vậy, cache kết quả SCA theo lockfile hash mà không xét database/policy version sẽ tạo false assurance.

Một SCA evidence record cần gắn:

- Repository/source SHA và lockfile digest.
- Dependency graph đã resolve, package version và checksum khi có.
- Scanner/version và rule/policy version.
- Advisory database identity, digest hoặc timestamp.
- Platform/target nếu dependency khác theo OS/arch.
- Thời điểm scan, kết quả và exception áp dụng.

Nếu advisory database thay đổi, chạy lại đánh giá trên dependency graph hiện tại hoặc chứng minh kết quả được tính lại bằng database snapshot mới. Có thể cache package metadata và database download để tiết kiệm mạng, nhưng scanner vẫn phải đánh giá graph theo policy hiện hành.

## 12. Cache và container/image scanning

Container image cần được định danh bằng digest. Không gắn scan result với tag `latest`, tên image hoặc version string đơn lẻ.

- Scan đúng digest của image được promote/deploy.
- Ghi scanner version, database version, config, platform và thời gian.
- Nếu image layer hoặc manifest thay đổi, digest thay đổi và cần scan lại.
- Nếu vulnerability database hoặc policy thay đổi vượt freshness threshold, đánh giá lại digest đã lưu.
- Nếu scanner dùng layer cache, xác minh engine vẫn tổng hợp report đầy đủ cho toàn image và không bỏ sót layer mới/đổi.
- Không lấy `scan-passed` marker từ cache để skip image scan.
- Gắn report với subject digest và lưu như evidence bất biến.

Nếu một image đa kiến trúc có manifest list và nhiều platform-specific manifest, xác định policy scan áp dụng cho manifest index, từng child manifest hay cả hai. Tránh scan một platform rồi dùng kết quả cho image khác.

## 13. Cache SBOM và kết quả compliance

SBOM là danh sách thành phần của một artifact. SBOM được cache theo source SHA có thể không khớp artifact cuối nếu build output, package, base image hoặc bước đóng gói thay đổi.

Yêu cầu:

- SBOM phải được tạo hoặc xác minh cho đúng artifact digest.
- Ghi generator/tool version, format/schema và materials được phát hiện.
- Nếu artifact digest thay đổi, tạo SBOM mới hoặc chứng minh SBOM áp dụng chính xác.
- Nếu license policy hoặc danh mục bị cấm thay đổi, chạy lại compliance evaluation trên SBOM hiện tại.
- Lưu SBOM riêng như artifact/evidence có access policy; không coi cache entry là hồ sơ phát hành.
- Nếu reuse SBOM, xác minh subject digest, generator identity, materials completeness và policy freshness.

Một SBOM cũ có thể vẫn hữu ích để so sánh, nhưng không tự chứng minh artifact hiện tại có cùng thành phần. Một kết quả license pass có thể mất hiệu lực khi policy hoặc exception thay đổi.

## 14. Cache provenance và chữ ký

Provenance/attestation đã ký có thể được lưu và truy xuất như bằng chứng, nhưng không được tin chỉ vì nó nằm trong cache. Verifier cần kiểm tra chữ ký, issuer, signer identity, builder ID, subject digest, source revision, build definition, materials và policy.

Khi xác minh lại:

1. Tính hoặc lấy digest của artifact đang được xét.
2. Lấy attestation theo subject digest từ kho có nguồn gốc xác định.
3. Xác minh chữ ký và trust root; kiểm tra issuer và certificate identity.
4. Kiểm tra builder identity và workflow/build definition revision.
5. Kiểm tra source/materials/parameters theo release policy.
6. Kiểm tra signer revocation, trust policy version và yêu cầu thời gian nếu có.
7. Lưu kết quả verification mới hoặc reference tới attestation đã xác minh.

Nếu attestation đã ký và mọi claim bất biến, có thể tái sử dụng chính attestation đó cho cùng digest theo policy. Nhưng quyết định deploy vẫn cần kiểm tra policy hiện hành, signer trust và trạng thái thu hồi; một bản cache cũ không phải verifier.

## 15. Kiến trúc pipeline: cache dependency, luôn tạo evidence phù hợp

Sơ đồ sau minh họa cách đặt cache trong pipeline mà vẫn giữ các bước xác minh ở đúng điểm:

```mermaid
flowchart TD
    A[Checkout source SHA] --> B[Restore dependency cache]
    B --> C[Verify lockfile/package integrity]
    C --> D[Build artifact]
    D --> E[Compute artifact digest]
    E --> F[Run tests and security scans]
    F --> G[Generate SBOM and provenance]
    G --> H[Verify evidence and current policy]
    H --> I{All gates pass?}
    I -->|No| J[Reject release]
    I -->|Yes| K[Approve and promote same digest]
    K --> L[Verify digest/evidence before deploy]
```

Cache được dùng để giảm thời gian ở bước tải dependency hoặc dữ liệu scanner đã được xác minh freshness. Các gate tạo evidence cho source/artifact hiện tại. Nếu pipeline dùng incremental task cache, kết quả cần có execution/reuse metadata và được policy chấp nhận trước khi job thành công.

## 16. Ví dụ GitHub Actions: cache dependency, không cache kết quả scan

Ví dụ sau khôi phục package download cache, cài dependency theo lockfile và luôn chạy test/scan trên artifact của lần chạy hiện tại. Các action SHA là placeholder cần thay bằng commit SHA đầy đủ đã xác minh.

```yaml
name: verify-current-build

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<CHECKOUT_COMMIT_SHA>

      - name: Restore npm download cache
        uses: actions/cache/restore@<CACHE_COMMIT_SHA>
        with:
          path: ~/.npm/_cacache
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('package-lock.json') }}

      - name: Install locked dependencies
        run: npm ci

      - name: Run tests for this revision
        run: npm test

      - name: Build current artifact
        run: npm run build

      - name: Scan current artifact
        run: ./ci/scan-current-artifact.sh

      - name: Save dependency download cache
        if: success()
        uses: actions/cache/save@<CACHE_COMMIT_SHA>
        with:
          path: ~/.npm/_cacache
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ hashFiles('package-lock.json') }}
```

Ví dụ không cache `test-results`, `scan-passed.json` hoặc trạng thái gate. Script scan phải xác định artifact digest, scanner version, database freshness và policy version, rồi trả lỗi khi không thể xác minh. Với pull request không tin cậy, chạy trên runner cô lập và không cấp secret publish/deploy. Nếu dependency cache chứa dữ liệu nhạy cảm hoặc không đáp ứng integrity policy, không dùng path đó.

## 17. Ví dụ điều kiện freshness cho report

Nếu tổ chức có lý do để tái sử dụng report, verifier cần kiểm tra nhiều điều kiện trước khi cho phép reuse. Pseudocode:

```python
def reusable_scan_evidence(evidence, current):
    return all([
        evidence.subject_digest == current.subject_digest,
        evidence.source_commit == current.source_commit,
        evidence.scanner_id == current.scanner_id,
        evidence.scanner_version == current.scanner_version,
        evidence.policy_digest == current.policy_digest,
        evidence.database_digest == current.database_digest,
        evidence.scope_digest == current.scope_digest,
        evidence.result == "PASS",
        evidence.signature_verified,
        evidence.signer_identity in current.allowed_signers,
        evidence.created_at >= current.minimum_evidence_time,
    ])
```

Đây là pseudocode mô tả các điều kiện; không phải implementation production. Hệ thống thật cần parse schema an toàn, xác minh chữ ký trước khi tin fields, kiểm tra thời gian bằng nguồn tin cậy, xử lý revocation và xác định `minimum_evidence_time` theo loại kiểm tra. Không lấy boolean `signature_verified` từ chính file evidence; verifier phải tự tính kết quả.

Ngay cả khi report đủ điều kiện reuse, policy có thể yêu cầu scan lại theo lịch, sau advisory khẩn cấp hoặc trước production deploy. Khi không thể xác định digest/version/time hoặc thiếu signer trust, trả `NOT_REUSABLE` và chạy lại kiểm tra.

## 18. Quy tắc fail closed và xử lý lỗi

Một gate không được chuyển thành pass khi cache miss, scanner lỗi hoặc report không thể xác minh.

| Tình huống | Hành vi an toàn |
|---|---|
| Cache miss | Chạy phép tính/scan bình thường |
| Cache hit nhưng key thiếu input quan trọng | Không reuse kết quả; chạy lại |
| Report thiếu subject digest | Từ chối reuse |
| Report digest khác artifact hiện tại | Từ chối và scan lại |
| Scanner/database/policy version không xác định | Không chấp nhận report; cập nhật hoặc fail gate |
| Report quá tuổi theo policy | Chạy lại kiểm tra |
| Chữ ký hoặc signer không hợp lệ | Từ chối evidence và điều tra nguồn |
| Cache backend không khả dụng | Chạy không cache nếu có thể; giữ nguyên security gate |
| Scanner không khả dụng | Fail gate hoặc chuyển sang quy trình ngoại lệ được phê duyệt; không tự động pass |
| Cache report do trust domain thấp ghi | Từ chối reuse trong job đặc quyền |
| Kết quả có severity vượt ngưỡng | Từ chối phát hành theo policy |
| Evidence hợp lệ nhưng policy hiện tại thay đổi | Đánh giá lại theo policy mới |

Không dùng `continue-on-error`, `|| true`, `always()` hoặc một fallback cache để che lỗi scanner. Nếu tổ chức cho phép ngoại lệ vận hành khi scanner outage, ngoại lệ phải có người phê duyệt, thời hạn, scope artifact và audit record; không được tự phát sinh từ cache hit.

## 19. Kiểm thử các đường reuse và bypass

Test phải chứng minh cache không làm mất gate. Dùng artifact/commit giả lập trong môi trường sandbox và kiểm tra cả allow lẫn deny.

| Tình huống | Kết quả mong đợi |
|---|---|
| Dependency cache hit, lockfile hợp lệ | Cài dependency theo lockfile; test/scan vẫn chạy |
| Cache report thuộc commit cũ | Không reuse cho commit hiện tại |
| Cache report thuộc image digest khác | Từ chối |
| Source SHA giống nhưng scanner rule set đổi | Invalidate/re-scan theo policy |
| Source SHA giống nhưng vulnerability DB mới hơn | Đánh giá lại với DB mới |
| Policy threshold thay đổi | Không dùng kết quả pass theo policy cũ |
| Attestation đúng digest, signer được tin cậy | Có thể xác minh lại theo policy hiện tại |
| Attestation signer bị revoke | Từ chối |
| Cache được ghi bởi pull request | Job release không dùng làm evidence |
| Scanner bị lỗi hoặc timeout | Gate fail/blocked, không lấy marker cache thay thế |
| Report file có nội dung `PASS` nhưng thiếu signature | Từ chối |
| Artifact thay đổi sau scan | Digest mismatch; scan lại |
| Cache key cố tình va chạm hoặc restore prefix rộng | Integrity/source/trust checks ngăn reuse |
| Cache backend unavailable | Không cache nhưng security gate vẫn thực hiện |

### Kiểm thử tính bao phủ

- Thay một file source và xác nhận test/SAST nhận ra revision mới.
- Thay test fixture/config và xác nhận task cache không trả kết quả sai.
- Thay scanner/rule/database version và xác nhận freshness logic hoạt động.
- Thay image layer và xác nhận subject digest đổi.
- Thay policy exception/threshold và xác nhận report cũ không tự pass.
- Đưa marker `passed` vào cache giả lập và xác nhận pipeline bỏ qua marker đó.

## 20. Quan sát, audit và lưu evidence

Audit cần phân biệt rõ cache hit với execution và verification. Ghi nhận:

- Cache key, cache scope, hit/miss, writer identity và reader identity.
- Source repository, commit SHA, workflow revision và invocation ID.
- Artifact subject digest được kiểm tra.
- Test/scanner tool, version, config/rule/policy digest.
- Database/advisory snapshot và timestamp nếu có.
- Trạng thái task: executed, incrementally evaluated, reused hoặc skipped; lý do và task key.
- Report/evidence URI, digest, signer identity và verification result.
- Gate decision, policy version, exception/approval và deployment reference.
- Thời gian bắt đầu/kết thúc, lỗi kỹ thuật và lý do chạy lại.

Không ghi secret, token hoặc dữ liệu khách hàng vào report/audit. Bảo vệ log và evidence khỏi sửa/xóa trái phép. Giữ report theo retention phù hợp với vòng đời artifact và yêu cầu điều tra; cache TTL không phải retention policy cho bằng chứng phát hành.

### Phân biệt log vận hành và evidence phát hành

Log cho biết điều gì đã xảy ra trong một run; evidence có cấu trúc giúp verifier kiểm tra claim. Log có thể bị rotate hoặc giới hạn truy cập, còn attestation/report phát hành cần được lưu theo digest và retention rõ ràng. Không chỉ dựa vào một dòng `Cache restored successfully` để chứng minh gate.

## 21. Chỉ số chất lượng

Đo hiệu quả cache cùng với độ tin cậy của gate:

- Tỷ lệ cache hit theo loại dữ liệu, không gộp cache dependency với cache evidence.
- Tỷ lệ security gate thực sự chạy hoặc có reuse được xác minh.
- Tỷ lệ report gắn đúng source SHA và artifact digest.
- Tỷ lệ report có scanner version, policy digest và database freshness đầy đủ.
- Số lần report cũ bị từ chối vì source, digest, signer hoặc policy mismatch.
- Số lần scanner bị skip chỉ vì cache hit; mục tiêu là không có đường bypass ngoài policy.
- Thời gian phát hiện advisory mới và đánh giá lại artifact còn được triển khai.
- Tỷ lệ deployment có evidence được verifier xác minh tại thời điểm promote.
- Số exception do scanner outage và thời gian tồn tại của exception.

Không tối ưu cache hit rate bằng cách cache trạng thái pass/fail hoặc bỏ qua scan. Cache tốt làm giảm thời gian tải và tính toán có thể tái sử dụng, trong khi evidence tốt chứng minh gate đã áp dụng đúng đối tượng.

## 22. Checklist review pipeline

- [ ] Cache chỉ chứa dependency/tool/data trung gian được phép; không chứa gate marker tùy ý.
- [ ] Cache hit không tự chuyển test, scan, SBOM, provenance hoặc approval thành pass.
- [ ] Mỗi report/evidence gắn với source SHA và/hoặc artifact digest phù hợp.
- [ ] Scanner/test tool version, rule/policy digest và database freshness được ghi nhận.
- [ ] Task cache/incremental analysis có input tracking đầy đủ và ghi rõ executed/reused.
- [ ] Khi source, dependency, scanner, database hoặc policy đổi, kết quả liên quan được tính lại hoặc xác minh lại.
- [ ] Evidence có schema, digest, signer/identity và verifier độc lập.
- [ ] Report từ trust domain thấp không được dùng trong job publish/deploy.
- [ ] Artifact được scan và deploy bằng cùng digest.
- [ ] Cache miss/backend outage không làm bypass gate.
- [ ] Có test cho report cũ, digest mismatch, signer sai, policy đổi và scanner lỗi.
- [ ] Audit phân biệt cache hit, execution, reuse và gate decision.
- [ ] Evidence phát hành có retention riêng, không phụ thuộc cache TTL.

## 23. Câu hỏi tự đánh giá

1. Khi cache hit, pipeline biết chính xác file nào được khôi phục và ai đã tạo nó không?
2. Có job nào bỏ qua test hoặc scan chỉ vì report/marker đã tồn tại không?
3. Kết quả scan được gắn với commit SHA hay artifact digest nào?
4. Scanner version, rule set và vulnerability database có được kiểm tra freshness độc lập với source key không?
5. Nếu policy thay đổi mà source không đổi, pipeline có đánh giá lại không?
6. Task cache có theo dõi mọi input, fixture, environment và external dependency ảnh hưởng kết quả không?
7. Report được ký bởi identity nào và verifier có xác minh signer thay vì tin field trong file không?
8. Khi image được retag, copy hoặc rebuild, digest và scan evidence có được đối chiếu lại không?
9. Nếu scanner outage hoặc cache backend lỗi, gate có fail closed không?
10. Audit có phân biệt rõ kiểm tra đã chạy, kết quả được reuse và job bị skip không?

Cache hit là tín hiệu tối ưu hóa, không phải bằng chứng bảo mật. Khi pipeline luôn gắn kết quả với source revision và artifact digest, kiểm tra freshness của tool/database/policy, xác minh signer và giữ nguyên security gate khi cache không đáng tin, việc tái sử dụng dữ liệu sẽ không làm mất khả năng chứng minh artifact đã được kiểm tra đúng cách.
