# Tạo pipeline ký, build và phân phối bản beta cho hai nền tảng

Một bản beta hữu ích phải đến được đúng người thử nghiệm, mang đúng mã nguồn và cấu hình, có thể cài đặt, đồng thời để lại đủ dấu vết để nhóm giải thích một lỗi. Lệnh build trả mã 0 mới chứng minh một công đoạn đã hoàn tất. Nó chưa chứng minh chữ ký đúng, gói đã được cửa hàng xử lý, tester có quyền tải, hay ứng dụng đang gọi đúng backend.

Dự án này xây pipeline cho **FieldNotes Beta**, một ứng dụng ghi chú hiện trường trên Android và iOS. Pipeline kiểm tra thay đổi, tạo bản phát hành có định danh bất biến, ký trong môi trường được bảo vệ, lưu artifact cùng symbols và đưa bản beta đến nhóm thử nghiệm. Người học phải xử lý cả nhánh lỗi: credential hết hạn, build number trùng, upload mất phản hồi và một nền tảng thành công trong khi nền tảng kia bị chặn.

Bài thuộc chương **Dự án thực hành**, mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền; cân nhắc giải pháp đa nền tảng khi phù hợp. Đề bài trực tiếp là **“Tạo pipeline ký, build và phân phối bản beta cho hai nền tảng”**.

> **Hợp đồng của dự án:** chỉ mã nguồn đã qua cổng kiểm tra mới được tiếp cận quyền ký và phân phối; mỗi artifact truy được về source, toolchain, cấu hình và kết quả kiểm thử; upload, sẵn sàng phân phối và cài thành công là ba bằng chứng khác nhau.

Tên ứng dụng, IDs, số liệu, timeline và biên bản trong bài là **giả định học tập**. Các đoạn lệnh là mẫu cần điều chỉnh theo repository, phiên bản công cụ và tài khoản được cấp quyền. Chưa có build, ký, upload, mời tester hay chạy thiết bị nào được thực hiện trong bài. Mặc định mọi ca kiểm thử là **NOT_RUN**.

## 1. Kết quả cần đạt và phạm vi

Sau dự án, người học có thể:

1. Vẽ luồng CI từ pull request đến beta khả dụng trên hai nền tảng.
2. Tách kiểm tra mã không tin cậy khỏi job có credential.
3. Định nghĩa source identity, candidate identity và platform build identity.
4. Cấp version/build number an toàn khi nhiều pipeline chạy đồng thời.
5. Phân biệt upload key Android, app signing key và quyền Google Play API.
6. Phân biệt certificate/private key, provisioning profile và App Store Connect API key.
7. Build Android App Bundle và archive/export iOS theo cấu hình beta.
8. Kiểm nội dung, chữ ký, app ID, endpoint và symbols trước upload.
9. Phân phối có giới hạn đến Play internal testing và TestFlight.
10. Resume một lần phân phối mà không vô tình thay artifact.
11. Chứng minh tester cài đúng build bằng smoke test có evidence.
12. Dừng phân phối và phát hành bản sửa khi phát hiện lỗi.

### 1.1. Sản phẩm đầu ra

| Đầu ra | Điều người đánh giá cần thấy |
|---|---|
| Release contract | Đối tượng tester, môi trường, app IDs và điều kiện NO-GO. |
| CI workflows | PR validation, candidate build, package verification và distribution tách rõ. |
| Scripts có giao diện | Input, output, exit code và policy khi retry của từng bước. |
| Artifact manifest | Commit, versions, hashes, toolchain, reports, symbols và provenance. |
| Distribution journal | Từng lần thử, remote ID, trạng thái và bằng chứng đối chiếu. |
| Smoke report | Cài mới, nâng cấp, đăng nhập, offline và lỗi có chủ đích. |
| Runbook | Credential, duplicate build, processing delay, partial release và sự cố dữ liệu. |

Đây là dự án phát hành beta. Không đưa ứng dụng lên production, không tự mở public link và không mở rộng đối tượng tester ngoài contract.

### 1.2. Kiến thức tiền đề

Người học cần có ứng dụng Android/iOS build được ở máy phát triển, biết Git, biến môi trường và cấu trúc test report. Tài khoản cửa hàng, app records và quyền thử nghiệm được quản trị viên chuẩn bị trong dự án thật. Không yêu cầu người học nộp private key hay mật khẩu làm bài.

Một pipeline có thể được xây bằng GitHub Actions, GitLab CI, Xcode Cloud hoặc dịch vụ CI tương đương. Ví dụ trong bài dùng GitHub Actions để minh họa các ranh giới. Cơ chế platform và hợp đồng artifact vẫn áp dụng khi thay nhà cung cấp.

## 2. Brief giả định: FieldNotes Beta

### 2.1. Cấu hình sản phẩm

| Thuộc tính | Giá trị minh họa |
|---|---|
| Release train | `FIELDNOTES-0.8` |
| Marketing version | `0.8.0` |
| Android beta application ID | `example.fieldnotes.beta` |
| iOS beta bundle ID | `example.fieldnotes.beta` |
| Backend | `https://api.beta.example.invalid` |
| Tester audience | Nhóm nội bộ đã được cấp quyền, không công khai. |
| Android channel | Play internal testing của app beta riêng. |
| iOS channel | TestFlight internal group của app beta riêng. |
| Dữ liệu | Tài khoản và ghi chú tổng hợp, có reset/retention policy. |
| Tính năng trọng yếu | Đăng nhập, tạo note offline, restart, sync và đổi account. |

Miền `.invalid` được dùng để không tạo ngụ ý có endpoint đang hoạt động. Người học thay bằng staging được cấp quyền khi triển khai thật, rồi ghi config digest vào manifest.

### 2.2. Vì sao chọn app beta riêng?

Trong bài, beta và production có app ID khác để cùng cài trên thiết bị, phân biệt backend và giảm khả năng tester dùng nhầm dữ liệu thật. Đổi app ID cũng làm thay đổi deep links, push, OAuth callbacks và các capabilities liên quan; nhóm phải cấu hình riêng các dịch vụ này.

Đó là lựa chọn của project, không phải yêu cầu bắt buộc của Play hay TestFlight. Nếu thử beta trong cùng app ID với production, phải đánh giá đường nâng cấp, chữ ký, dữ liệu local và việc tester quay lại bản ổn định. Không được giữ giả định “hai app độc lập” trong test plan khi đã đổi chiến lược.

### 2.3. Các giới hạn chủ động

- Chỉ một Android app module và một iOS application target ở mốc đầu.
- Không có Watch app, App Clip hoặc extension ở mốc đầu.
- Không dùng quyền admin toàn bộ tài khoản cho job upload.
- Không đồng thời chỉnh store listing, giá hay production rollout.
- Không coi emulator/simulator là bằng chứng cài beta qua cửa hàng.
- Không sửa database migration trong bài này; yêu cầu report tương thích làm input gate.
- Không chấm điểm native hay đa nền tảng bằng thời gian build.

Nếu dự án có extension, mỗi target cần kiểm bundle ID, entitlement, profile, version và symbols riêng. Độ phức tạp đó phải được bổ sung vào manifest và test matrix, không bị bỏ qua vì pipeline chỉ có hai job.

## 3. Release contract và cổng chặn

Viết contract trước workflow giúp nhóm tránh định nghĩa “xong” theo công đoạn dễ nhất. Contract dưới đây là **thiết kế yêu cầu**, chưa phải kết quả đạt được.

### 3.1. Các invariant

| Mã | Invariant | Khi vi phạm |
|---|---|---|
| R01 | Commit được chọn là commit đã qua required checks. | Không cấp quyền ký. |
| R02 | Candidate có mapping duy nhất đến từng platform build. | Chặn build/upload, đối chiếu ledger. |
| R03 | App ID, environment và endpoints khớp beta contract. | Không phân phối. |
| R04 | Artifact có chữ ký đúng policy, không dùng debug identity. | Không phân phối. |
| R05 | Hash artifact/symbols và provenance được lưu có quyền. | Không kết luận release-ready. |
| R06 | Mandatory tests đã chạy đúng candidate/config. | FAIL/BLOCKED chặn release. |
| R07 | Credential chỉ khả dụng trong trust boundary được cho phép. | Dừng job, xử lý credential incident. |
| R08 | Remote build và audience khớp manifest trước khi báo ready. | Chưa thông báo tester. |
| R09 | Có ít nhất smoke evidence trên thiết bị thật mỗi nền tảng. | Chưa đánh dấu end-to-end PASS. |
| R10 | Lỗi một nền tảng không bị che bởi job tổng hợp xanh. | Báo PARTIAL hoặc BLOCKED. |

### 3.2. Trạng thái cổng kiểm tra

Dùng `PASS`, `FAIL`, `NOT_RUN`, `BLOCKED` và `N/A` với semantics thống nhất:

- `PASS`: đã chạy, expected và observed khớp, evidence tồn tại.
- `FAIL`: đã chạy và phát hiện sai khác với contract.
- `NOT_RUN`: chưa thực thi, kể cả khi script đã được viết.
- `BLOCKED`: không thể chạy do điều kiện thiếu, như thiếu thiết bị.
- `N/A`: không áp dụng theo scope đã được ghi và có người chịu trách nhiệm.

Không tự chuyển test thành N/A vì nó chậm hay tài khoản hiện tại không có quyền. Thiếu iPhone để smoke test là BLOCKED; app không có push feature có thể làm push test N/A theo scope.

### 3.3. Cổng nào đặt ở đâu?

```text
PR gate
  compile + static checks + unit/contract tests
  không ký, không upload, không đọc signing secrets
Candidate gate
  chọn protected commit + cấp identity + build release config
Package gate
  kiểm artifact + chữ ký + symbols + config + test reports
Distribution gate
  đối chiếu destination + audience + remote state
Installation gate
  tester cài đúng build + smoke + report
```

Một kiểm tra sai endpoint nên chặn trước upload. Một vấn đề entitlement chỉ xuất hiện trên thiết bị cần được chặn ở smoke gate. Cổng sau bổ sung bằng chứng cho cổng trước; nó không sửa được artifact đã sai.

## 4. Kiến trúc pipeline và ranh giới tin cậy

### 4.1. Luồng chính

```mermaid
flowchart TD
  PR[Pull request] --> V[Validate without release secrets]
  V --> M[Protected commit]
  M --> I[Allocate candidate identity]
  I --> A[Android release build and sign]
  I --> X[iOS archive and export]
  A --> AV[Verify AAB and mapping]
  X --> XV[Verify IPA archive and dSYM]
  AV --> G[Release gates]
  XV --> G
  G --> P[Play internal distribution]
  G --> T[TestFlight internal distribution]
  P --> S[Remote state reconciliation]
  T --> S
  S --> D[Install and smoke on real devices]
  D --> E[Evidence and candidate outcome]
```

Hai nền tảng có thể build song song. Chúng dùng chung candidate identity và release intent nhưng tạo binary khác nhau. Không tồn tại một file “mobile beta” dùng chung cho cả Android lẫn iOS.

### 4.2. Bốn loại quyền

| Quyền | Nơi cần | Điều không nên cấp kèm |
|---|---|---|
| Read source | Validator và builder | Không mặc nhiên có quyền cửa hàng. |
| Ký binary | Job release được bảo vệ | Không cần quyền sửa store listing. |
| Upload/assign beta | Distributor | Không cần private key ký nếu artifact đã hoàn tất. |
| Quản trị credentials/audience | Người hoặc hệ thống quản trị riêng | Không trao cho mọi workflow run. |

Tách signing credential khỏi store credential làm giảm số job phải giữ cả hai. Tuy nhiên build script và dependency code có thể thực thi ngay trong job ký. Vì vậy chỉ tách job không đủ: source, actions và scripts chạy trong job có quyền cũng phải được review.

### 4.3. Pull request không tin cậy

Một pull request có thể sửa `gradlew`, build plugin, Xcode Run Script, dependency URL hay script CI. Không được checkout mã đó vào job có quyền ký chỉ vì workflow file ở nhánh chính. PR validation phải dùng quyền tối thiểu và không có release secrets.

Với GitHub Actions, cần đặc biệt thận trọng khi kết hợp `pull_request_target` hoặc `workflow_run` với checkout/download nội dung từ PR. Đầu vào đi qua artifact cũng có thể chứa executable hoặc metadata giả. GitHub khuyến nghị quyền token tối thiểu và pin action đến full commit SHA; masking không bảo đảm che mọi dạng secret đã biến đổi. [GitHub — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).

### 4.4. Bảo vệ source được phát hành

- Branch/ruleset yêu cầu review và các checks bắt buộc.
- Workflow và release scripts có người chịu trách nhiệm review.
- Candidate resolver nhận commit đầy đủ, kiểm commit thuộc nhánh được phép.
- Checkout đúng commit, không lấy `main` di động ở giữa pipeline.
- Không dùng nội dung title/body của PR làm shell command.
- Release environment giới hạn branch và credential phù hợp.
- Nếu có approval theo policy tổ chức, approval tham chiếu candidate cụ thể.

Một tag có thể giúp người dùng nhận diện release intent. Nó chỉ đáng tin khi policy ngăn di chuyển trái phép và resolver ghi lại commit thật. Tên `v0.8.0-beta` không thay thế immutable source SHA.

## 5. Định danh candidate và đánh số phiên bản

### 5.1. Ba cấp định danh

```text
Source identity
  repository + full commit + dependency lock digests
Candidate identity
  release train + source + config digest + attempt policy
Platform build identity
  application ID + marketing version + platform build number
Artifact identity
  platform build identity + file type + SHA-256
```

Cùng commit vẫn có thể tạo binary khác nếu thay Xcode, JDK, build flags hoặc environment. Vì vậy commit SHA cần thiết nhưng chưa đủ để định danh artifact. Candidate chứa intent chung; manifest ghi các yếu tố thực tế của từng platform build.

### 5.2. Version hiển thị và build number

Android dùng `versionName` cho phiên bản người dùng và `versionCode` là số nguyên dương cho thứ tự phiên bản; Play giới hạn giá trị `versionCode` và không cho tái dùng mã đã phát hành trước đó. Trong policy dự án này, mỗi candidate mới nhận một mã tăng dần chưa dùng, kể cả khi vẫn hiển thị `0.8.0`. [Android — Version your app](https://developer.android.com/studio/publish/versioning).

Trên iOS, ghi riêng marketing version và build string; lấy giá trị thực từ app bundle sau export để đối chiếu. App Store Connect dùng bundle ID/version để gắn bản upload vào app record và dùng build string để nhận diện build. Pipeline phải tuân theo định dạng và ràng buộc của Xcode/App Store Connect đang dùng. [Apple — Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds).

Ví dụ **giả định**:

| Candidate | Source | Android | iOS |
|---|---|---|---|
| `FN-BETA-0421` | `COMMIT_A` | `0.8.0`, code `421` | `0.8.0`, build `421` |
| `FN-BETA-0422` | `COMMIT_B` | `0.8.0`, code `422` | `0.8.0`, build `422` |
| Retry upload 0422 | Giữ `COMMIT_B` | Vẫn artifact `422` | Vẫn artifact `422` |
| Sửa config sau lỗi | `COMMIT_B`, config mới | Candidate mới `423` | Candidate mới `423` |

Hai nền tảng dùng cùng số trong ví dụ để dễ đọc. Đây là policy nội bộ, không phải yêu cầu số Android/iOS phải bằng nhau. Nếu có nhiều dòng ứng dụng hoặc quy tắc store khác, ledger lưu hai counter độc lập và mapping rõ.

### 5.3. Cấp số có tính nguyên tử

Không tính số bằng “đọc remote max rồi cộng 1” mà không có khóa. Hai job có thể đọc cùng max và cùng xin số 422. CI run number cũng chỉ phù hợp nếu đã chứng minh phạm vi duy nhất qua mọi workflow, repository migration và upload thủ công.

Một allocator tối thiểu cần:

1. Nhận `requestId` ổn định của release intent.
2. Mở transaction hoặc compare-and-set có khóa theo app/train.
3. Nếu requestId đã có mapping, trả lại mapping đó.
4. Nếu chưa có, reserve số kế tiếp hợp lệ.
5. Ghi source/config/requester cùng thời điểm cấp.
6. Commit trước khi job build bắt đầu.
7. Không tái dùng số đã reserve cho nội dung khác.

Pseudo-code là **thiết kế**, không phải API đã triển khai:

```text
allocate(requestId, source, config):
  begin atomic transaction
  existing = findByRequestId(requestId)
  if existing exists:
    assert existing.source == source
    assert existing.config == config
    return existing.identity
  next = reserveNextCounter(appIdentity)
  insert immutable mapping:
    requestId -> next, source, config
  commit
  return next
```

Khoảng trống trong chuỗi số không phải lỗi dữ liệu. Nếu build 422 thất bại trước upload, giữ reservation 422 và dùng candidate mới khi nội dung thay đổi. Không lấy lại 422 để “làm đẹp lịch sử”.

### 5.4. Ledger minh họa

```yaml
# Dữ liệu tổng hợp, chưa có ledger thật.
candidateId: FN-BETA-0422
requestId: release-intent-2026-12-15-02
source:
  commit: COMMIT_B_PLACEHOLDER
  refAtResolution: refs/heads/main
configuration:
  environment: beta
  digest: TO_BE_CALCULATED
versions:
  marketing: 0.8.0
  androidCode: 422
  iosBuild: "422"
reservation:
  state: RESERVED
  allocatedAt: TO_BE_CAPTURED
  allocatorRevision: TO_BE_CAPTURED
artifacts:
  android: NOT_BUILT
  ios: NOT_BUILT
distribution:
  android: NOT_STARTED
  ios: NOT_STARTED
```

Ledger điều phối có thể cập nhật trạng thái. Mapping identity và artifact được chốt phải giữ bất biến hoặc có revision history. Đừng đặt cả hai yêu cầu “bất biến tuyệt đối” và “ghi đè trạng thái” lên cùng file mà không định nghĩa event model.

### 5.5. Khi nào retry, khi nào tạo candidate mới?

| Thay đổi | Quyết định dự án |
|---|---|
| Upload timeout, artifact gốc còn nguyên | Đối chiếu remote rồi retry upload cùng artifact nếu cần. |
| Group assignment bị lỗi tạm thời | Retry assignment với remote build ID đã biết. |
| Sửa endpoint, feature flag được compile | Candidate/build number mới. |
| Sửa mã nguồn hoặc dependency | Candidate/build number mới. |
| Rebuild cùng source nhưng hash khác | Ghi attempt mới, không thay artifact đã chốt âm thầm. |
| Mất artifact gốc trước lần upload đầu | Quay lại build policy, tạo candidate mới nếu không bảo đảm identity. |
| Muốn chuyển audience nội bộ sang bên ngoài | Intent mới, kiểm điều kiện phân phối và review; không tự mở rộng. |

Không tuyên bố bit-for-bit reproducible chỉ vì đã pin lockfiles. Chữ ký, timestamps và công cụ đóng gói có thể ảnh hưởng bytes. Mục tiêu bắt buộc của bài là **truy vết và không tráo artifact**, còn tái lập bit-for-bit cần thí nghiệm riêng.

## 6. Toolchain, dependency và cache

### 6.1. Ghi phiên bản thực tế

```yaml
# Toolchain contract minh họa.
android:
  runnerImage: PINNED_IMAGE_TO_SELECT
  javaDistribution: TO_SELECT
  javaVersion: PIN_EXACT_SUPPORTED_VERSION
  gradleWrapper: FROM_REPOSITORY
  wrapperChecksum: REQUIRED
  androidGradlePlugin: FROM_LOCKED_BUILD
  compileSdk: FROM_PROJECT_CONTRACT
  buildTools: RECORD_RESOLVED_VERSION
ios:
  runnerImage: PINNED_MACOS_IMAGE
  xcodeVersion: PIN_EXACT_SUPPORTED_VERSION
  developerDirectory: SELECTED_XCODE_PATH
  swiftVersion: RECORD_ACTUAL
  sdkVersion: RECORD_ACTUAL
  packageResolvedDigest: REQUIRED
ci:
  workflowCommit: RECORD_FULL_SHA
  actions: FULL_COMMIT_SHA_ONLY
  scriptsDigest: REQUIRED
```

Không chép số SDK từ ví dụ trên mạng vào app rồi coi đó là yêu cầu cửa hàng hiện hành. Trước lần triển khai thật, đối chiếu yêu cầu submission chính thức và compatibility giữa Android Gradle Plugin, Gradle, JDK, Xcode, SDK và deployment targets. Ghi ngày kiểm tra cùng version cụ thể.

### 6.2. Dependency inputs

- Gradle wrapper và checksum distribution được review.
- Plugin và dependency versions được chốt theo cơ chế của project.
- Tránh dynamic versions trong release lane.
- Swift Package Manager giữ `Package.resolved` phù hợp workflow.
- Nếu dùng CocoaPods, quản lý lockfile và Ruby/Bundler theo policy.
- Nếu dùng fastlane, pin Ruby/gems bằng lockfile, không cài `latest` ngẫu nhiên.
- Khi dùng cross-platform stack, ghi thêm compiler/runtime/plugin locks.

Lockfile giúp giảm thay đổi ngoài ý muốn nhưng không xác thực mọi code build. Package repository, script tải binary, plugin build và action CI cũng thuộc nguồn cung cấp mã cần xem xét.

### 6.3. Cache là tối ưu có thể bỏ

Một cache miss phải khiến build chậm hơn, không làm sai kết quả. Không cache keystore, private key, provisioning secrets hoặc file chứa token. Tách cache của mã PR khỏi release theo trust boundary; artifact từ job ít quyền không tự trở thành input đáng tin của job ký.

Cache key nên xét các yếu tố có ảnh hưởng:

```text
platform
runner architecture
toolchain version
dependency lock digest
relevant build settings
cache schema version
trust scope
```

Restore prefix quá rộng có thể đưa derived data cũ vào build. Khi nghi ngờ cache, chạy một candidate chẩn đoán không cache và giữ evidence, thay vì xóa tùy tiện rồi gọi failure cũ là PASS.

### 6.4. Tránh dependency resolve sau khi cấp credential

Resolve dependencies ở bước ít quyền nếu kiến trúc cho phép, xác thực outputs và dùng source/lock đúng revision. Tuy vậy compiler/plugin/build scripts vẫn có thể thực thi khi ký. “Đã tải dependency từ trước” không biến mã chưa review thành mã an toàn.

Pipeline phải thất bại nếu phát hiện lockfile thay đổi ngoài policy trong release build. Không tự commit lockfile mới từ job đang upload, vì hành động đó làm source được báo cáo khác source thật được build.

## 7. Credential và vòng đời secret

### 7.1. Danh mục tách theo mục đích

| Nhóm | Thành phần | Quyền cần quản lý |
|---|---|---|
| Android signing | Keystore, alias, password | Tạo chữ ký upload/release theo chiến lược. |
| Play distribution | Credential API hoặc identity federation được hỗ trợ | Upload và quản lý beta đúng app. |
| iOS signing | Certificate và private key hoặc signing service phù hợp | Ký app/embedded targets. |
| iOS provisioning | Profile cho app IDs/capabilities | Ràng buộc ký và khả năng của target. |
| App Store Connect | API key và metadata xác thực | Upload/quản lý build theo role. |
| Crash service | Token upload symbols | Chỉ upload symbols đúng project/environment. |

API key cửa hàng không phải key ký binary. Có quyền upload không bảo đảm có signing identity; có certificate public không bảo đảm có private key để ký.

### 7.2. Secret store và file tạm

- Lưu secret ở secret manager hoặc CI environment được phân quyền.
- Ưu tiên credential ngắn hạn nếu dịch vụ và mô hình quyền hỗ trợ.
- Khi buộc dùng khóa tĩnh, giới hạn app/role, rotation và người quản trị.
- Decode vào thư mục tạm riêng của job với quyền truy cập hạn chế.
- Không đưa secret vào command line nếu tool hỗ trợ file/input an toàn hơn.
- Không bật shell tracing quanh secret materialization hoặc signing.
- Cleanup chạy cả khi build fail/cancel trong phạm vi runner cho phép.
- Runner tự quản cần policy dọn disk, keychain, profiles và workspace rõ.

Base64 chỉ là cách mã hóa biểu diễn dữ liệu; nó không mã hóa bảo mật. Keystore base64 và `.p12` base64 vẫn phải được quản lý như secret.

### 7.3. Logs và artifacts

Masking là lớp hỗ trợ, không phải biện pháp duy nhất. Không dump `env`, không in JSON credential, không upload toàn bộ workspace/thư mục tạm. Whitelist các file đầu ra được phép lưu, thay vì zip mọi thứ rồi hy vọng secret scanner loại hết.

Có thể lưu fingerprint certificate, profile UUID cần thiết hoặc key identifier trong hồ sơ có quyền theo policy. Không lưu private key, password, JWT còn dùng được hay refresh token trong manifest. Redact report trước khi chia sẻ công khai.

### 7.4. Rotation cần kiểm đường khôi phục

Một lần diễn tập rotation nên chứng minh job đọc credential mới, fingerprint/role đúng, credential cũ đã bị thu hồi theo kế hoạch và build/upload giả lập không dùng secret đã cache. Không tạo key production chỉ để làm bài; dùng tài khoản sandbox hoặc mô tả trạng thái BLOCKED nếu chưa được cấp quyền.

Khi có dấu hiệu secret lộ, dừng job có quyền, thu hồi/rotate credential bị ảnh hưởng và xác định artifact nào đã được tạo hoặc phân phối. Xóa log không tự thu hồi khả năng sử dụng khóa đã lộ. Giữ audit evidence được redaction ở nơi được phép.

## 8. Android: từ release variant đến AAB đã xác minh

### 8.1. Chọn đúng loại artifact

- AAB là gói xuất bản; không cài trực tiếp bằng `adb install`.
- Google Play tạo các APK phù hợp thiết bị từ bundle.
- APK dành cho cài trực tiếp phải được ký theo kênh phân phối tương ứng.
- Debug APK hữu ích cho phát triển nhưng không thay AAB của candidate.
- APK tạo cục bộ từ AAB giúp kiểm logic đóng gói, chưa chứng minh Play delivery.

Android yêu cầu APK được ký trước khi cài/cập nhật. Với Play App Signing, nhóm dùng upload key để ký bundle gửi lên, còn Play ký APK phân phối bằng app signing key. Fingerprint của hai certificate có thể khác. [Android — Sign your app](https://developer.android.com/studio/publish/app-signing).

### 8.2. Hệ quả với API keys và nâng cấp

OAuth, Maps hoặc dịch vụ khác có thể ràng buộc package name cùng certificate fingerprint. APK cài trực tiếp bằng upload key có thể chạy khác APK cài từ Play. Vì vậy smoke test qua đúng channel phải kiểm cả đăng nhập/deep link, không chỉ mở màn hình đầu.

Trong app beta riêng của project, giữ một signing policy ổn định cho các bản nâng cấp beta. Nếu đổi key hoặc đổi application ID, xác định lại có thể cài đè và giữ dữ liệu hay không theo cơ chế ký của nền tảng. Không xử lý lỗi update bằng cách yêu cầu xóa app trước khi đã thu bằng chứng dữ liệu.

### 8.3. Gradle signing config minh họa

Đoạn dưới đặt trong Android app module Kotlin DSL của **project mẫu** có flavor `beta`. Các plugins, SDK settings, build types khác và dependencies do project định nghĩa. Không phải file Gradle hoàn chỉnh.

```kotlin
val betaSigningRequested = providers
    .gradleProperty("signBeta")
    .map(String::toBoolean)
    .getOrElse(false)

fun requiredEnv(name: String): String =
    providers.environmentVariable(name).orNull
        ?.takeIf { it.isNotBlank() }
        ?: error("Missing required signing input: $name")

val releaseCode = providers
    .gradleProperty("ciVersionCode")
    .orNull
    ?.toIntOrNull()

val releaseName = providers
    .gradleProperty("ciVersionName")
    .orNull

android {
    defaultConfig {
        if (releaseCode != null) {
            require(releaseCode > 0)
            versionCode = releaseCode
        }
        if (releaseName != null) {
            versionName = releaseName
        }
    }

    if (betaSigningRequested) {
        signingConfigs {
            create("betaUpload") {
                storeFile = file(
                    requiredEnv("ANDROID_KEYSTORE_PATH")
                )
                storePassword = requiredEnv(
                    "ANDROID_STORE_PASSWORD"
                )
                keyAlias = requiredEnv(
                    "ANDROID_KEY_ALIAS"
                )
                keyPassword = requiredEnv(
                    "ANDROID_KEY_PASSWORD"
                )
            }
        }
    }

    buildTypes {
        getByName("release") {
            if (betaSigningRequested) {
                signingConfig = signingConfigs
                    .getByName("betaUpload")
            }
        }
    }
}
```

PR lane không truyền `signBeta=true` và không nhận các secret trên. Release lane phải kiểm version inputs tồn tại, đúng reservation và đúng range trước Gradle. Việc snippet cho phép dùng version mặc định phục vụ local development không có nghĩa pipeline được phép ký bản thiếu identity.

Nếu project có nhiều release variants dùng signing khác nhau, không gắn cùng signing config cho tất cả một cách máy móc. Thiết kế từng variant, chặn task không được phép và kiểm artifact sau build. Không dùng tên task do người dùng nhập tự do trong job có signing secrets.

### 8.4. Các bước build minh họa

Các lệnh Bash dưới đây chỉ chạy trong CI thật sau khi project và toolchain đã được chuẩn bị. Chúng **chưa được thực thi** trong bài.

```bash
set -euo pipefail

: "${CI_VERSION_CODE:?missing allocated code}"
: "${CI_VERSION_NAME:?missing marketing version}"
: "${ANDROID_KEYSTORE_PATH:?missing keystore file}"

test -f "$ANDROID_KEYSTORE_PATH"

./gradlew \
  --no-daemon \
  :app:testBetaReleaseUnitTest \
  :app:lintBetaRelease

./gradlew \
  --no-daemon \
  :app:bundleBetaRelease \
  -PsignBeta=true \
  -PciVersionCode="$CI_VERSION_CODE" \
  -PciVersionName="$CI_VERSION_NAME"
```

Tên tasks phụ thuộc flavors/build types thật. Nếu test lane build với version khác, report đó không tự trở thành evidence cho candidate cuối. Chạy test tương ứng với source/config hoặc ghi rõ mối liên hệ và giới hạn của từng lớp test.

Gradle wrapper là entry point thích hợp để dùng phiên bản Gradle của repository. Android hỗ trợ build bundle bằng Gradle và ký bundle qua signing config hoặc công cụ phù hợp; `apksigner` dành cho APK, còn AAB có cơ chế ký JAR. [Android — Build from the command line](https://developer.android.com/build/building-cmdline).

### 8.5. Kiểm package bằng nhiều lớp

```bash
set -euo pipefail

AAB="app/build/outputs/bundle/betaRelease/app-beta-release.aab"
: "${BUNDLETOOL_JAR:?missing vetted bundletool}"

test -s "$AAB"

java -jar "$BUNDLETOOL_JAR" \
  validate \
  --bundle="$AAB"

jarsigner -verify -verbose -certs "$AAB"
keytool -printcert -jarfile "$AAB"
sha256sum "$AAB"
```

`bundletool validate` kiểm cấu trúc bundle, không chứng minh đúng người ký. Verification của JAR và certificate fingerprint là lớp khác. Android upload certificates thường không dựa trên public CA trust giống website; không coi mọi cảnh báo trust chain của `jarsigner -strict` là bằng chứng bundle sai, cũng không bỏ qua lỗi integrity. Script dự án phải phân loại kết quả theo policy và certificate allowlist đã review.

### 8.6. Nội dung cần đối chiếu

| Kiểm tra | Nguồn observed | Nguồn expected |
|---|---|---|
| Application ID | Manifest trong bundle | Beta release contract. |
| Version code/name | Manifest đã merge | Candidate reservation. |
| Debuggable | Manifest/package inspection | False theo beta policy. |
| Endpoint/environment | Config được nhúng và smoke | Beta config digest. |
| Upload certificate | Signature/certificate inspection | Allowlist credential đang hiệu lực. |
| Permissions | Manifest hợp nhất | Permission inventory được review. |
| Native libraries | ABI/package contents | Device support contract. |
| R8 mapping | Output của build minified | Cùng source/variant/build identity. |

Không chỉ kiểm `build.gradle.kts` vì manifest merge, flavor overrides hay generated config có thể làm output khác ý định. Đọc artifact cuối là cách kiểm những gì thực sự được gửi lên.

### 8.7. Mapping và native symbols

Nếu build dùng R8/obfuscation, lưu mapping của chính build đó và ghi hash vào manifest. Mapping khác build có thể tạo stack trace sai. Nếu không minify, ghi `NOT_APPLICABLE_BY_CONFIG`, không tạo file rỗng rồi coi symbols gate PASS.

Nếu app có native libraries, xác định native debug symbols cần cho crash diagnosis. Thư viện bên thứ ba có thể cần symbol artifact riêng theo khả năng nhà cung cấp. Không đánh đồng R8 mapping với symbols cho C/C++.

```text
android/
  fieldnotes-0422.aab
  fieldnotes-0422.aab.sha256
  mapping.txt                 # nếu minified
  native-symbols.zip          # nếu có và được hỗ trợ
  package-inspection.json
  signature-inspection.json
  test-report-index.json
  build-metadata.json
```

Danh sách trên là layout đầu ra dự kiến. Chỉ file thật đã tồn tại và kiểm checksum mới được tham chiếu trong final manifest. Một đường dẫn đẹp trong YAML không chứng minh file symbols đã được tạo.

## 9. iOS: archive, export và kiểm signing

### 9.1. Những thành phần phải khớp

```text
App Store Connect app record
  bundle ID của application
Apple Developer team
  quyền sở hữu App ID và capabilities
Signing identity
  certificate hợp lệ + private key tương ứng
Provisioning profile
  loại distribution, App ID, certificate, entitlements
Xcode target
  bundle ID, team, build configuration và signed entitlements
```

Trong phương án manual signing của project, quản trị viên chuẩn bị profile và identity đúng app beta. Profile không thay private key. App Store Connect API key không tự trở thành distribution certificate.

Apple yêu cầu app record và explicit App ID phù hợp khi upload; nếu dùng automatic signing, Xcode có thể quản lý distribution profiles theo workflow được cấp quyền. Không trộn manual/automatic bằng cách thêm cờ sửa provisioning ngẫu nhiên khi build lỗi. [Apple — Create an App Store Connect provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile).

### 9.2. Chọn manual hoặc automatic có chủ đích

| Phương án | Điều cần ghi trong contract |
|---|---|
| Manual signing | Profile, identity, target mapping, thời hạn và cách rotation. |
| Automatic signing | Service/account được cấp quyền, tài nguyên được phép tạo/cập nhật. |
| Cloud-managed signing | Nhà cung cấp, quyền truy cập, provenance và giới hạn export. |

Bài dùng manual signing để nhìn rõ inputs. Dự án có thể chọn automatic/cloud-managed khi phù hợp. Dù chọn cách nào, phải kiểm output và không cho job PR tự tạo signing resources.

### 9.3. Keychain tạm và cleanup

Trên macOS runner, dùng keychain riêng cho job và profile cần thiết, rồi dọn cả khi fail. GitHub có hướng dẫn import certificate/profile và yêu cầu chú ý cleanup trên self-hosted runner. [GitHub — Sign Xcode applications](https://docs.github.com/en/actions/how-tos/deploy/deploy-to-third-party-platforms/sign-xcode-applications).

Ví dụ Bash **rút gọn để giải thích vòng đời**, chưa phải script import hoàn chỉnh:

```bash
set -euo pipefail
set +x

: "${RUNNER_TEMP:?missing temporary root}"
: "${KEYCHAIN_PASSWORD:?missing temporary password}"

KEYCHAIN_PATH="$RUNNER_TEMP/fieldnotes-beta.keychain-db"
CERT_PATH="$RUNNER_TEMP/fieldnotes-signing.p12"
PROFILE_PATH="$RUNNER_TEMP/fieldnotes-beta.mobileprovision"

cleanup_signing() {
  security delete-keychain "$KEYCHAIN_PATH" >/dev/null 2>&1 || true
  rm -f "$CERT_PATH" "$PROFILE_PATH"
  # Remove only the installed profile owned by this job.
  # Restore the previous search list on persistent runners.
}
trap cleanup_signing EXIT

security create-keychain \
  -p "$KEYCHAIN_PASSWORD" \
  "$KEYCHAIN_PATH"

security unlock-keychain \
  -p "$KEYCHAIN_PASSWORD" \
  "$KEYCHAIN_PATH"

# Materialize secret files using the CI secret mechanism.
# Import p12, configure codesign access and install profile.
# Verify expected identity, profile UUID and expiration.
# Archive/export while this keychain is available.
```

Script thật phải quản lý keychain search list và codesign access phù hợp runner, kiểm mọi đường dẫn dưới vùng job sở hữu và chỉ xóa profile do job cài. Không dùng wildcard xóa toàn bộ profiles/keychains trên máy chung. `trap EXIT` là một lớp cleanup; runner bị hủy đột ngột vẫn cần cơ chế thu hồi môi trường của nền tảng CI.

### 9.4. Test không ký trước archive

Simulator tests kiểm logic và UI nhưng không xác nhận distribution signing trên thiết bị. Job test sử dụng scheme/configuration tương ứng, simulator destination được chọn rõ và result bundle có run identity.

```bash
set -euo pipefail

: "${SIMULATOR_DESTINATION:?select a supported simulator}"
: "${RESULT_BUNDLE_PATH:?missing report path}"

xcodebuild test \
  -workspace ios/FieldNotes.xcworkspace \
  -scheme FieldNotesBeta \
  -configuration Release \
  -destination "$SIMULATOR_DESTINATION" \
  -resultBundlePath "$RESULT_BUNDLE_PATH" \
  CODE_SIGNING_ALLOWED=NO
```

Scheme phải shared và có test action đúng. Tên workspace/scheme chỉ là minh họa. Nếu app dùng project thay workspace, đổi entry point nhất quán và ghi vào build metadata.

### 9.5. Archive cho iOS device

```bash
set -euo pipefail

: "${CI_VERSION_NAME:?missing marketing version}"
: "${CI_IOS_BUILD:?missing reserved build string}"
: "${ARCHIVE_PATH:?missing archive output}"

xcodebuild archive \
  -workspace ios/FieldNotes.xcworkspace \
  -scheme FieldNotesBeta \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath "$ARCHIVE_PATH" \
  MARKETING_VERSION="$CI_VERSION_NAME" \
  CURRENT_PROJECT_VERSION="$CI_IOS_BUILD"
```

Các build settings signing được project/config quản lý. Không truyền credential như một build setting rồi để nó xuất hiện trong log. Khi thêm extension, xác minh version/build của embedded targets theo yêu cầu hiện hành, thay vì giả định override ở command line đã tác động đúng mọi target.

Apple archive chứa sản phẩm build và thông tin debug, sau đó được đóng gói theo phương thức distribution. TestFlight qua App Store Connect là một phương thức khác với phân phối trực tiếp đến registered devices. [Apple — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases).

### 9.6. Export options là input có version

Trong dự án thật, tạo một export hợp lệ bằng Xcode/toolchain đã chọn, review options và kiểm `xcodebuild -help` của chính bản đó. Các tên method/options có thể thay đổi theo Xcode; không coi plist từ blog cũ là hợp đồng hiện hành.

Plist **minh họa cần xác minh với Xcode đã pin**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>method</key>
  <string>app-store-connect</string>
  <key>destination</key>
  <string>export</string>
  <key>signingStyle</key>
  <string>manual</string>
  <key>teamID</key>
  <string>TEAM_ID_PLACEHOLDER</string>
  <key>provisioningProfiles</key>
  <dict>
    <key>example.fieldnotes.beta</key>
    <string>PROFILE_NAME_OR_UUID_PLACEHOLDER</string>
  </dict>
  <key>manageAppVersionAndBuildNumber</key>
  <false/>
  <key>uploadSymbols</key>
  <true/>
</dict>
</plist>
```

Policy của project giữ build identity do allocator cấp. Nếu toolchain tự thay build number trong export/upload, pipeline phải phát hiện và đối chiếu lại; không báo build 422 trong manifest khi binary hoặc remote record là 423.

```bash
set -euo pipefail

xcodebuild -exportArchive \
  -archivePath "$ARCHIVE_PATH" \
  -exportOptionsPlist ci/ExportOptions.beta.plist \
  -exportPath "$EXPORT_PATH"
```

### 9.7. Kiểm app sau export

Giải nén IPA vào thư mục inspection tạm do job sở hữu, xác định đúng `.app`, rồi kiểm:

```bash
# APP_PATH points to the app extracted from the exported IPA.
: "${APP_PATH:?missing exported app path}"

codesign --verify --strict "$APP_PATH"
codesign --display --verbose=4 "$APP_PATH"
codesign --display --entitlements :- "$APP_PATH"

/usr/libexec/PlistBuddy \
  -c 'Print :CFBundleIdentifier' \
  "$APP_PATH/Info.plist"

/usr/libexec/PlistBuddy \
  -c 'Print :CFBundleShortVersionString' \
  "$APP_PATH/Info.plist"

/usr/libexec/PlistBuddy \
  -c 'Print :CFBundleVersion' \
  "$APP_PATH/Info.plist"
```

Đây là inspection commands, chưa phải toàn bộ policy engine. Script cần kiểm nested frameworks/extensions theo cấu trúc app và phân loại lỗi. Một `codesign --verify` thành công không tự chứng minh profile/entitlements phù hợp với destination hoặc App Store Connect chấp nhận binary.

Kiểm signed entitlements thực tế, không chỉ file `.entitlements` trong source. Application identifier, keychain groups, App Groups, push environment và capabilities cần khớp profile và beta contract nếu feature sử dụng. Khi có lỗi, truy ngược nguồn entitlement thay vì xóa capability để upload qua. [Apple — Entitlements Troubleshooting](https://developer.apple.com/library/archive/technotes/tn2415/_index.html).

### 9.8. dSYM và UUID

```bash
# Paths are selected from the archive and verified export.
dwarfdump --uuid "$APP_EXECUTABLE_PATH"
dwarfdump --uuid "$APP_DSYM_PATH"
shasum -a 256 "$EXPORTED_IPA_PATH"
```

Binary và dSYM liên kết qua build UUID; cần so theo architecture và binary tương ứng. Framework/extension có thể có UUID/dSYM riêng. Không lấy dSYM “mới nhất trên disk” theo tên app. [Apple — Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information).

```text
ios/
  FieldNotes-0422.xcarchive.zip
  FieldNotes-0422.ipa
  dSYMs.zip
  export-options.plist
  signed-entitlements.plist
  uuid-map.json
  package-inspection.json
  test-results.xcresult.zip
  build-metadata.json
```

Giữ archive/symbols ở nơi có kiểm soát truy cập và retention. Export/upload có thể xử lý lại packaging/signing, nên không yêu cầu hash app trong archive bằng hash IPA. Phải ghi rõ hash thuộc đối tượng nào và linkage giữa các đối tượng.

## 10. Workflow CI: chia job theo quyền và đầu ra

Các workflow dưới đây là **khung thiết kế**. Mọi `REVIEWED_FULL_SHA`, runner label và script là chỗ phải hoàn thiện bằng repository thật. Không dán nguyên khung rồi tuyên bố pipeline đã chạy. Bài không chọn một action version chưa kiểm chứng thay người học.

### 10.1. PR validator không có quyền phát hành

```yaml
name: validate-mobile
on:
  pull_request:
permissions:
  contents: read
concurrency:
  group: validate-${{ github.event.pull_request.number }}
  cancel-in-progress: true
jobs:
  android:
    runs-on: PINNED_LINUX_RUNNER
    steps:
      - uses: actions/checkout@REVIEWED_FULL_SHA
        with:
          persist-credentials: false
      - name: Set up reviewed Android toolchain
        run: ci/setup-android.sh
      - name: Validate without signing inputs
        run: ci/validate-android.sh
  ios:
    runs-on: PINNED_MACOS_RUNNER
    steps:
      - uses: actions/checkout@REVIEWED_FULL_SHA
        with:
          persist-credentials: false
      - name: Select reviewed Xcode toolchain
        run: ci/setup-ios.sh
      - name: Simulator checks without signing
        run: ci/validate-ios.sh
```

Không đặt environment có signing secrets ở PR jobs. Nếu setup script nhận credentials tải dependency nội bộ, đó cũng là trust boundary phải thiết kế riêng; không vì không có keystore mà coi mọi secret khác có thể cấp cho fork PR.

### 10.2. Candidate workflow được bảo vệ

Để ngắn gọn, phần dưới mô tả quan hệ jobs; steps thực hiện build/sign đã trình bày ở hai phần platform. Cần bổ sung checkout, toolchain, artifact transfer và báo cáo theo interfaces trước khi chạy.

```yaml
name: beta-candidate-design
on:
  workflow_dispatch:
    inputs:
      source_sha:
        required: true
        type: string
      release_intent:
        required: true
        type: string
permissions:
  contents: read
concurrency:
  group: fieldnotes-beta-release
  cancel-in-progress: false
jobs:
  resolve:
    runs-on: PINNED_LINUX_RUNNER
    outputs:
      candidate_id: ${{ steps.resolve.outputs.candidate_id }}
      source_sha: ${{ steps.resolve.outputs.source_sha }}
    steps:
      - uses: actions/checkout@REVIEWED_FULL_SHA
        with:
          persist-credentials: false
      - id: resolve
        env:
          REQUESTED_SHA: ${{ inputs.source_sha }}
          RELEASE_INTENT: ${{ inputs.release_intent }}
        run: ci/resolve-candidate.sh
  android:
    needs: resolve
    environment: beta-signing-android
    runs-on: PINNED_LINUX_RUNNER
    steps:
      - name: Build interface
        env:
          CANDIDATE_ID: ${{ needs.resolve.outputs.candidate_id }}
          SOURCE_SHA: ${{ needs.resolve.outputs.source_sha }}
        run: ci/build-android-candidate.sh
  ios:
    needs: resolve
    environment: beta-signing-ios
    runs-on: PINNED_MACOS_RUNNER
    steps:
      - name: Build interface
        env:
          CANDIDATE_ID: ${{ needs.resolve.outputs.candidate_id }}
          SOURCE_SHA: ${{ needs.resolve.outputs.source_sha }}
        run: ci/build-ios-candidate.sh
  package_gate:
    needs: [resolve, android, ios]
    runs-on: PINNED_LINUX_RUNNER
    steps:
      - name: Verify immutable inputs and reports
        run: ci/evaluate-package-gates.sh
  distribute:
    needs: [resolve, package_gate]
    environment: beta-distribution
    runs-on: APPROPRIATE_RUNNER_OR_SPLIT_PLATFORM_JOBS
    steps:
      - name: Reconcile then distribute
        run: ci/distribute-verified-candidate.sh
```

Đây không phải workflow đầy đủ: job build phải checkout **resolved source** đúng cách, lấy candidate record có xác thực, materialize signing inputs và lưu outputs có integrity. Job gate/distributor phải tải artifact theo run/candidate ID cụ thể. Không thêm một `checkout main` ngầm rồi quên nguồn đã resolve.

### 10.3. Contract scripts

| Script | Input bắt buộc | Output bắt buộc | Quyền |
|---|---|---|---|
| `resolve-candidate` | Full SHA, release intent, policy revision | Reservation, verified source, config digest | Read checks + allocator scope. |
| `build-android-candidate` | Candidate record, source, Android toolchain | AAB, mapping/symbol refs, report | Android signing trong thời gian cần. |
| `build-ios-candidate` | Candidate record, source, Xcode/profile policy | Archive, IPA, dSYM, report | iOS signing trong thời gian cần. |
| `evaluate-package-gates` | Hai manifests, reports, policy | Quyết định có reason codes | Không cần signing keys. |
| `distribute-verified-candidate` | Approved package digest, destination | Journal và remote IDs | Quyền beta distribution. |
| `reconcile-candidate` | Journal, remote identity | State mới kèm evidence | Remote read; write khi bước được phép. |

Mọi script phải fail khi thiếu input bắt buộc hoặc gặp placeholder. Không chấp nhận default sang production, tự dùng build mới nhất hoặc tự đổi channel khi input sai.

### 10.4. Exit codes và report có cấu trúc

```json
{
  "isExample": true,
  "stage": "package-verification",
  "candidateId": "FN-BETA-0422",
  "status": "NOT_RUN",
  "reasonCodes": [],
  "expectedArtifactDigest": "TO_BE_CALCULATED",
  "observedArtifactDigest": null,
  "evidenceRefs": [],
  "retryClass": "UNDETERMINED"
}
```

Exit code báo thành công/thất bại cho CI, còn structured report giải thích nguyên nhân cho bước kế tiếp. Không chỉ grep chữ `success` trong log. Một job có `continue-on-error` phải giữ failure state trong gate, không biến kiểm tra bắt buộc thành trang trí.

### 10.5. Cancellation và concurrency

PR build mới có thể hủy build PR cũ để tiết kiệm tài nguyên. Candidate đã bắt đầu upload cần policy khác: hủy local process không hoàn tác remote side effect. Không dùng cùng cancellation rule cho validation và distribution.

Khi job bị hủy giữa upload, reconciler nhận trạng thái `UNKNOWN_AFTER_ATTEMPT`, truy remote theo app/version/build và journal. Nếu tìm thấy đúng remote build, tiếp tục processing/assignment. Nếu chưa rõ, giữ UNKNOWN/BLOCKED; không lập tức tạo build number mới chỉ để pipeline có màu xanh.

### 10.6. Không chèn input thành mã

```bash
# Values arrive via environment, not source interpolation.
: "${CANDIDATE_ID:?missing candidate}"

case "$CANDIDATE_ID" in
  FN-BETA-[0-9][0-9][0-9][0-9]) ;;
  *) echo 'Invalid candidate format' >&2; exit 2 ;;
esac

# Quote values; pass structured files to APIs.
ci/reconcile-candidate.sh --candidate "$CANDIDATE_ID"
```

Kiểm định dạng là bước đầu, không thay kiểm authorization. Candidate hợp định dạng nhưng thuộc app khác vẫn phải bị từ chối. Không gọi `eval` trên release notes, branch names, JSON từ artifact hay output của API.

## 11. Manifest, provenance và lưu artifact

### 11.1. Manifest không chứa secret

Manifest mẫu dưới đây mô tả **schema dữ liệu dự kiến**, không phải bằng chứng build thật. `TO_BE_*` làm candidate thật bị chặn; nhãn `NOT_RUN` chỉ hợp lệ trong hồ sơ kế hoạch học tập.

```yaml
schemaVersion: 1
isSynthetic: true
candidateId: FN-BETA-0422
releaseIntent: release-intent-2026-12-15-02
source:
  repositoryId: FIELDNOTES_REPOSITORY_PLACEHOLDER
  commit: FULL_SOURCE_SHA_TO_BE_CAPTURED
  cleanCheckout: TO_BE_VERIFIED
  dependencyLockDigests: []
  workflowCommit: FULL_WORKFLOW_SHA_TO_BE_CAPTURED
configuration:
  environment: beta
  digest: TO_BE_CALCULATED
  featureFlagSnapshotRef: TO_BE_CAPTURED
  backendContractRevision: TO_BE_CAPTURED
platforms:
  android:
    applicationId: example.fieldnotes.beta
    versionName: 0.8.0
    versionCode: 422
    variant: betaRelease
    artifact:
      type: aab
      objectRef: TO_BE_CAPTURED
      sha256: TO_BE_CALCULATED
      bytes: TO_BE_MEASURED
    signing:
      role: upload-key
      certificateSha256: TO_BE_CAPTURED
      privateKeyIncluded: false
    symbols:
      mappingRef: TO_BE_CAPTURED_OR_JUSTIFIED_NA
      nativeSymbolsRef: TO_BE_CAPTURED_OR_JUSTIFIED_NA
    toolchainRef: TO_BE_CAPTURED
    verificationReportRef: TO_BE_CAPTURED
  ios:
    bundleId: example.fieldnotes.beta
    marketingVersion: 0.8.0
    buildString: "422"
    scheme: FieldNotesBeta
    archive:
      objectRef: TO_BE_CAPTURED
      sha256: TO_BE_CALCULATED
    artifact:
      type: ipa
      objectRef: TO_BE_CAPTURED
      sha256: TO_BE_CALCULATED
      bytes: TO_BE_MEASURED
    signing:
      teamId: TEAM_ID_PLACEHOLDER
      identityFingerprint: TO_BE_CAPTURED
      profileReference: TO_BE_CAPTURED
      entitlementsDigest: TO_BE_CALCULATED
      privateKeyIncluded: false
    symbols:
      dsymsRef: TO_BE_CAPTURED
      uuidMapRef: TO_BE_CAPTURED
    toolchainRef: TO_BE_CAPTURED
    verificationReportRef: TO_BE_CAPTURED
gates:
  mandatoryTests: NOT_RUN
  packageVerification: NOT_RUN
  configurationVerification: NOT_RUN
  deviceSmoke: NOT_RUN
distributionIntent:
  androidTrack: internal
  iosAudience: internal
  testerGroupReference: GROUP_PLACEHOLDER
  productionAllowed: false
actualExecution: NOT_RUN
```

### 11.2. Hash trả lời một câu hỏi cụ thể

SHA-256 giúp phát hiện bytes bị thay đổi khi chuyển file, tải artifact hoặc retry upload. Nó không chứng minh file an toàn, đúng source hay do builder đáng tin tạo. Provenance và quyền sửa manifest phải được bảo vệ tương ứng; kẻ có thể đổi cả file và hash không bị chặn bởi phép so đơn giản.

Trước upload:

```text
1. Lấy immutable manifest revision đã qua gate.
2. Tải artifact bằng object ID cụ thể.
3. Tính lại digest trên file local vừa tải.
4. So với digest trong manifest.
5. Kiểm application/build identity từ package.
6. Kiểm destination/audience từ release intent.
7. Ghi upload attempt trước khi gọi API.
8. Chỉ gửi file đã được đối chiếu.
```

Artifact object nên có retention và quyền sửa/xóa phù hợp, tránh alias `latest.aab` hoặc `latest.ipa` làm nguồn authoritative. UI có thể hiển thị “latest beta”, nhưng resolver phải chuyển alias đó thành candidate/object identity cụ thể trước mọi hành động.

### 11.3. Build artifact và store-delivered artifact

AAB upload không có cùng bytes với APK Play tạo cho thiết bị. IPA/archive và app được xử lý qua App Store Connect cũng không nên bị giả định đồng nhất file. Lưu hash của **đối tượng gốc đã upload**, remote build ID và metadata delivery để nối chuỗi, không tuyên bố hash của điện thoại phải bằng hash AAB.

```text
source + config + toolchain
  -> original upload artifact digest
  -> upload receipt / remote build identity
  -> store processing state
  -> tester installation build identity
  -> smoke report and crash symbol linkage
```

### 11.4. Retention và quyền truy cập

| Nhóm dữ liệu | Lý do giữ | Kiểm soát |
|---|---|---|
| AAB/IPA/archive | Điều tra, retry đúng artifact, đối chiếu | Artifact store có quyền, retention rõ. |
| Mapping/dSYM/native symbols | Giải mã lỗi của build đã cài | Theo thời gian build còn được hỗ trợ. |
| Test/inspection reports | Giải thích gate và regression | Redact dữ liệu nhạy cảm. |
| Journal/remote IDs | Reconcile và audit | Không ghi token hoặc response PII thô. |
| Secret material | Chỉ dùng trong job cần thiết | Không giữ trong release artifacts. |
| Tester feedback | Phân tích lỗi theo mục đích | Consent, access, retention/deletion policy. |

Không đặt thời hạn xóa symbols ngắn hơn thời gian còn cần chẩn đoán build beta. Đồng thời không lưu vô hạn email/tester screenshots vì “có thể cần”. Hai loại retention có mục đích khác nhau.

## 12. Môi trường beta và kiểm cấu hình

### 12.1. Những gì compile vào app đều phải coi là có thể đọc

Endpoint, feature flags, public client IDs và analytics environment có thể nằm trong binary. Không nhúng server secret hoặc private API credential vào app rồi coi obfuscation là bảo vệ. Client phải được server xác thực/phân quyền theo thiết kế sản phẩm.

Một config snapshot nên ghi:

```yaml
# Dữ liệu giả định, không có credential.
environment: beta
apiBaseUrl: https://api.beta.example.invalid
analyticsEnvironment: beta
crashProjectReference: FIELDNOTES_BETA_PLACEHOLDER
featureFlags:
  offlineNotes: true
  experimentalExport: false
dataPolicy:
  syntheticAccountsOnly: true
  resetPolicyReference: TO_BE_DEFINED
compatibility:
  minimumBackendContract: TO_BE_DEFINED
  localSchemaReportRef: TO_BE_ATTACHED
```

### 12.2. Kiểm tra môi trường từ ba phía

1. **Source/config:** review snapshot và allowlist domains.
2. **Artifact:** inspect giá trị được build vào package khi có thể.
3. **Runtime:** smoke xác nhận request tới staging được cho phép.

Không log Authorization headers để chứng minh endpoint. Có thể ghi domain, environment badge, build identity và correlation ID không chứa dữ liệu riêng tư. Cảnh báo beta trong UI giúp tester nhận diện app, nhưng không thay server-side isolation.

### 12.3. Upgrade và offline compatibility là release input

Lấy report migration/upgrade từ phần dữ liệu của project, kiểm nó tham chiếu đúng candidate và các source app/schema được hỗ trợ. Smoke tối thiểu cần note đã lưu offline tồn tại sau cập nhật, restart và sync không duplicate.

Nếu beta dùng app ID riêng, dữ liệu production không tự trở thành fixture beta. Nếu thử cùng app ID, phải đánh giá thật khả năng quay về bản ổn định sau schema upgrade. Dừng rollout không đảo ngược database đã nâng cấp trên máy tester.

## 13. Phân phối beta và đối chiếu trạng thái remote

### 13.1. State machine của project

Tên trạng thái sau là mô hình nội bộ, không phải toàn bộ tên trạng thái của Google/Apple. Adapter phải ánh xạ remote state và giữ raw status cần thiết đã redaction.

```mermaid
stateDiagram-v2
  [*] --> PREPARED
  PREPARED --> UPLOAD_ATTEMPTED
  UPLOAD_ATTEMPTED --> RECEIVED
  UPLOAD_ATTEMPTED --> UNKNOWN_AFTER_ATTEMPT
  UNKNOWN_AFTER_ATTEMPT --> RECEIVED: reconcile receipt
  UNKNOWN_AFTER_ATTEMPT --> BLOCKED: identity unresolved
  RECEIVED --> PROCESSING
  PROCESSING --> AVAILABLE_FOR_AUDIENCE
  PROCESSING --> ACTION_REQUIRED
  AVAILABLE_FOR_AUDIENCE --> INSTALLED_AND_SMOKED
  AVAILABLE_FOR_AUDIENCE --> STOPPED: incident action
  INSTALLED_AND_SMOKED --> STOPPED: incident action
```

`AVAILABLE_FOR_AUDIENCE` chỉ nói đúng nhóm có thể tiếp cận build theo bằng chứng remote, chưa nói mọi tester đã cài. `INSTALLED_AND_SMOKED` phải gắn với thiết bị/tester case cụ thể, không là suy luận từ số lượt gửi lời mời.

### 13.2. Play internal testing

Chuẩn bị app record, Play App Signing, tester group/opt-in và các điều kiện tài khoản hiện hành trước tự động hóa. Internal testing là channel của project này; không đánh đồng với internal app sharing hoặc APK gửi qua chat. Testing links và thay đổi có thể cần thời gian mới khả dụng. [Google Play — Set up an open, closed, or internal test](https://support.google.com/googleplay/android-developer/answer/9845334?hl=en).

Quyền API cần thiết lập ở Cloud và Play Console theo hướng dẫn hiện hành; có service account không đồng nghĩa đã có quyền trên app đích. Chỉ cấp phạm vi cần cho beta workflow đã chọn. [Google — Play Developer API Getting Started](https://developers.google.com/android-publisher/getting_started).

Luồng API dưới đây là **pseudo-flow**, không phải HTTP client hoàn chỉnh:

```text
assert package == approved beta application ID
assert target track == internal
load and verify exact AAB digest
read current remote application/track state
create edit and persist edit ID
upload verified bundle or reconcile an existing receipt
verify returned version code and available checksums
prepare intended internal-track change
validate edit where API supports the required validation
commit edit
persist response and reconcile track/build availability
```

Publishing API dùng `edit` để gom thay đổi; thay đổi thuộc edit chưa live trước commit. Console changes trong lúc edit đang mở có thể làm edit hiện tại bị loại bỏ. Vì vậy cần điều phối thao tác thủ công và tự động, không mở hai luồng sửa track mà không có ownership. [Google — Publishing API Edits](https://developers.google.com/android-publisher/edits).

Khi cập nhật track, đọc trạng thái hiện hành và review desired state. Không gửi một danh sách releases rút gọn bằng code thiếu hiểu biết rồi vô tình bỏ những release cần giữ. Không tự chỉnh production track, country availability, pricing hoặc listing trong beta job.

### 13.3. TestFlight internal testing

Upload IPA đã xác minh bằng công cụ Apple hoặc adapter đã pin, sử dụng phương thức xác thực được hỗ trợ. Persist remote/build identity và theo dõi processing. Gói đã được server nhận vẫn có thể cần xử lý hoặc cần bổ sung thông tin trước testing.

Internal testers là App Store Connect users đủ quyền truy cập nội dung, không phải bất kỳ email nào. Build upload theo lựa chọn **TestFlight Internal Only** bị giới hạn cho internal groups; không thể tự coi nó là build có thể mở external sau đó. [Apple — Add internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers).

Nếu project đổi sang external testing, tạo intent mới, kiểm beta information và TestFlight App Review cho build theo quy trình hiện hành. Không hứa mọi bản upload có thể lập tức gửi ra ngoài hoặc review chắc chắn xong trong một số giờ cố định. [Apple — TestFlight](https://developer.apple.com/testflight/).

### 13.4. Processing cần timeout có semantics

```text
poll(remoteBuildId):
  read current remote status
  if usable for approved audience:
    persist AVAILABLE_FOR_AUDIENCE + evidence
    stop polling
  if invalid/rejected/action required:
    persist ACTION_REQUIRED + reason
    stop polling and notify release owner
  if deadline reached:
    persist PROCESSING_TIMEOUT_UNKNOWN
    schedule authorized reconciliation
    do not rebuild automatically
  otherwise:
    wait bounded interval with jitter
    poll again within retry budget
```

Timeout không chứng minh upload thất bại. Dịch vụ remote có thể tiếp tục xử lý sau khi job local kết thúc. Tách thời hạn CI với vòng đời build remote để reconciler có thể chạy lại có chủ đích.

App Store Connect có các trạng thái như invalid binary, ready to submit, testing và expired; build TestFlight có cửa sổ khả dụng 90 ngày theo tài liệu hiện hành. Theo dõi status/expiration của build cụ thể, thay vì coi URL mời là hợp đồng dùng vô hạn. [Apple — App build statuses](https://developer.apple.com/help/app-store-connect/reference/app-uploads/app-build-statuses).

### 13.5. Journal cho từng attempt

```yaml
# Event minh họa, không phải upload receipt thật.
eventId: EVENT-EXAMPLE-007
candidateId: FN-BETA-0422
platform: ios
operation: upload
attempt: 2
artifactDigest: EXPECTED_IPA_SHA256_PLACEHOLDER
startedAt: TO_BE_CAPTURED
endedAt: TO_BE_CAPTURED
localOutcome: RESPONSE_TIMEOUT
remoteOutcome: UNKNOWN
remoteBuildId: null
requestCorrelationId: SAFE_REFERENCE_IF_AVAILABLE
nextAction: RECONCILE_BEFORE_RETRY
credentialReference: KEY_IDENTIFIER_ONLY
secretMaterialIncluded: false
```

Journal nên append sự kiện hoặc lưu revisions, không ghi đè attempt timeout thành success và xóa mất lịch sử. Remote app/version/build trùng chỉ là một phần đối chiếu; nếu có uploader khác và không có receipt/digest đủ chứng minh nguồn gốc, giữ trạng thái ambiguous và nhờ release owner điều tra.

### 13.6. Idempotency do workflow quản lý

Không giả định mọi upload API hỗ trợ cùng kiểu idempotency key. Workflow có thể giữ một outbox operation gồm candidate, artifact digest, destination và attempt journal. Trước side effect mới, đọc lại remote state và quyết định hành động còn cần thiết.

| Tình huống | Hành động đúng |
|---|---|
| Upload nhận timeout, remote đã có đúng receipt | Chuyển sang theo dõi processing, không upload thêm. |
| Artifact chưa được server nhận, lỗi mạng xác định | Retry cùng file/digest trong ngân sách. |
| Remote build có identity trùng nhưng nguồn chưa rõ | BLOCKED/điều tra, không tự nhận của mình. |
| API trả duplicate build/version | Reconcile, không chỉ tăng số ngay trong adapter. |
| API credential hết hạn, artifact không đổi | Sửa credential và resume operation được phép. |
| Phải ký/export lại vì profile khác | Tạo artifact/candidate theo policy; không thay file cũ. |

### 13.7. Partial release hai nền tảng

Không có transaction chung giữa Play và App Store Connect. Giả sử Android đã available còn iOS bị invalid binary: candidate tổng là **PARTIAL/ACTION_REQUIRED**, không phải “mobile beta success”. Giữ outcome từng nền tảng, nguyên nhân và đối tượng đã được tiếp cận.

Release owner chọn giữ Android trong nhóm cho phép hay dừng phân phối theo contract. Nếu sửa source/config, tạo candidate mới; nếu chỉ vấn đề API role và artifact hợp lệ còn nguyên, có thể resume phần iOS theo journal. Không sửa báo cáo cũ để hai nền tảng trông như thành công cùng lúc.

## 14. Smoke qua đúng kênh phân phối

### 14.1. Một phiên smoke tối thiểu

```text
S01  Tester có quyền vào đúng beta audience.
S02  Cài từ Play internal/TestFlight, không dùng bản local khác.
S03  Đọc app ID, version/build và environment trong màn chẩn đoán.
S04  Đăng nhập bằng account synthetic A.
S05  Tạo note offline, kill/restart và kiểm note còn.
S06  Bật mạng, sync và kiểm một logical note ở backend staging.
S07  Đổi sang account B, không nhìn thấy note riêng của A.
S08  Mở deep link hoặc capability trong scope nếu áp dụng.
S09  Upgrade từ bản beta trước có dữ liệu fixture.
S10  Thu report gồm build, OS/device và expected/observed.
```

Khôi phục dữ liệu giả định giữa các ca, ghi trạng thái mạng và có cleanup được phép. Không dùng nội dung người dùng thật để chứng minh sync hay account isolation.

### 14.2. Symbols smoke

Nếu scope có crash collection, gây một lỗi kiểm soát trong build/thao tác được phép của môi trường thử, kiểm report gắn đúng environment/build và symbolication dùng đúng mapping/dSYM. Không chủ động crash ứng dụng trên thiết bị người dùng thật ngoài kế hoạch test.

Crash report có thể đến trễ hoặc phụ thuộc điều kiện upload. Ghi thời điểm, correlation và trạng thái NOT_OBSERVED/BLOCKED nếu chưa nhận, không bịa stack trace đã symbolicate. Mapping/dSYM có file tồn tại và hash đúng chưa thay bằng chứng pipeline crash service đã nhận.

### 14.3. Báo cáo smoke minh họa

```yaml
isSynthetic: true
caseId: S05
candidateId: FN-BETA-0422
platform: android
installationChannel: play-internal
installedVersion: TO_BE_CAPTURED
deviceReference: ANONYMIZED_DEVICE_REFERENCE
osVersion: TO_BE_CAPTURED
fixture: synthetic-note-offline-01
expected: note survives process restart
observed: NOT_OBSERVED
status: NOT_RUN
evidenceRefs: []
```

Không gửi tester email, access token, raw database hoặc ảnh có note riêng tư vào artifact public. Release notes nên cho biết điều cần thử, giới hạn đã biết và đường phản hồi; thông tin debug chỉ thêm khi nó giúp tester thực hiện nhiệm vụ.

## 15. Ma trận 40 ca kiểm thử pipeline

Các ca **BETA-01…BETA-40** là test designs, mặc định **NOT_RUN**. Với mỗi ca, lưu candidate/run ID, platform, fixture, expected/observed, trạng thái và evidence. Không dùng số lượng ca này để khẳng định bao phủ mọi lỗi release.

### 15.1. Source, quyền và định danh

| Mã | Tác động có chủ đích | Kết quả cần chứng minh |
|---|---|---|
| BETA-01 | PR từ fork sửa build script | Không nhận signing/store secrets. |
| BETA-02 | PR sửa workflow để xin quyền cao | Required review/policy chặn đường phát hành. |
| BETA-03 | Nhập SHA chưa qua required checks | Resolver từ chối trước cấp quyền ký. |
| BETA-04 | Nhánh chính tiến thêm sau resolve | Hai builders vẫn dùng SHA đã resolve. |
| BETA-05 | Hai request cấp số đồng thời | Mapping duy nhất, không cấp trùng số. |
| BETA-06 | Retry cùng requestId/source/config | Trả lại reservation cũ. |
| BETA-07 | Cùng requestId nhưng config khác | Conflict, không ghi đè mapping. |
| BETA-08 | Artifact từ workflow PR bị đưa sang ký | Provenance/trust gate từ chối. |
| BETA-09 | Action ref không pin theo policy | Workflow check chặn thay đổi. |
| BETA-10 | Branch/release note chứa shell syntax | Chỉ là dữ liệu, không được thực thi. |

### 15.2. Build, ký và nội dung package

| Mã | Tác động có chủ đích | Kết quả cần chứng minh |
|---|---|---|
| BETA-11 | Android thiếu keystore input | Fail rõ trước ký, không fallback debug. |
| BETA-12 | AAB ký bằng certificate ngoài allowlist | Signature policy FAIL. |
| BETA-13 | AAB đúng cấu trúc nhưng sai app ID | Package gate FAIL. |
| BETA-14 | Version trong artifact khác reservation | Chặn upload cả candidate theo policy. |
| BETA-15 | iOS certificate thiếu private key | Không ký được, lý do signing rõ. |
| BETA-16 | iOS profile hết hạn hoặc sai target | Fail có phân loại, không bỏ capability. |
| BETA-17 | Signed entitlements khác contract | Package gate FAIL trước phân phối. |
| BETA-18 | dSYM không khớp UUID binary | Symbols gate FAIL. |
| BETA-19 | Mapping không thuộc build minified | Từ chối evidence symbols. |
| BETA-20 | Endpoint production lọt vào beta | Config gate FAIL dù binary ký hợp lệ. |

### 15.3. Artifact, retry và remote state

| Mã | Tác động có chủ đích | Kết quả cần chứng minh |
|---|---|---|
| BETA-21 | File bị thay một byte sau gate | Hash check trước upload phát hiện. |
| BETA-22 | Manifest còn placeholder | Không cho candidate thật qua gate. |
| BETA-23 | Cache miss và clean build | Output logic đúng, toolchain được ghi. |
| BETA-24 | Upload nhận timeout sau server nhận | Reconcile, không tạo artifact mới. |
| BETA-25 | API trả duplicate version/build | Đối chiếu receipt/remote state. |
| BETA-26 | Processing vượt thời hạn CI | UNKNOWN/TIMEOUT, không giả FAIL binary. |
| BETA-27 | Credential API hết hạn giữa phiên | Không leak, resume có journal sau sửa quyền. |
| BETA-28 | Console sửa track khi edit mở | Phát hiện edit conflict, đọc lại state. |
| BETA-29 | Hủy job sau upload attempt | Có sự kiện cho reconciler xử lý. |
| BETA-30 | Android available, iOS rejected | Outcome tổng PARTIAL/ACTION_REQUIRED. |

### 15.4. Tester, dữ liệu và vận hành

| Mã | Tác động có chủ đích | Kết quả cần chứng minh |
|---|---|---|
| BETA-31 | Build có nhưng sai tester group | Chưa báo AVAILABLE cho audience dự kiến. |
| BETA-32 | Tester cài nhầm bản local cũ | Smoke phát hiện build/channel sai. |
| BETA-33 | OAuth fingerprint khác bản Play | Test qua store phát hiện lỗi cấu hình. |
| BETA-34 | Tạo note offline rồi restart | Note đã commit được giữ. |
| BETA-35 | Nâng cấp beta trước có fixture | Dữ liệu/khả năng sync còn hợp lệ. |
| BETA-36 | Đổi account A sang B sau sync | Không lộ note của A. |
| BETA-37 | Gửi controlled crash theo test plan | Build/environment/symbol linkage đúng. |
| BETA-38 | Job thất bại/cancel trên runner tự quản | Secret files/keychain/profile được xử lý. |
| BETA-39 | Dừng phân phối build có lỗi | Remote state và nhóm đã tiếp cận được ghi. |
| BETA-40 | Artifact retention hết trước điều tra | Policy/report phát hiện thiếu evidence. |

## 16. Runbook các nhánh lỗi trọng yếu

### 16.1. Sai endpoint hoặc app ID

**Dấu hiệu:** package inspection hoặc runtime smoke thấy production domain/app identity ngoài contract. **Xử lý:** NO-GO; nếu đã phân phối thì dừng phần được phép, ghi đối tượng đã tiếp cận và thời gian. Giữ artifact hash cùng config digest; sửa source/config, tạo candidate mới và kiểm lại package lẫn runtime. Không sửa remote release notes để che việc binary vẫn chứa endpoint sai.

### 16.2. Signing failure

**Dấu hiệu:** thiếu identity/private key, profile không hợp lệ hoặc certificate ngoài policy. **Xử lý:** xác định lỗi credential, profile, entitlement hay target mapping trước. Không tải một certificate bất kỳ hoặc ký debug để vượt gate. Nếu chỉ khôi phục quyền đọc credential cũ và chưa đổi binary, tiếp tục theo build policy; nếu ký/export lại tạo bytes mới thì ghi artifact/candidate mới đúng contract.

### 16.3. Upload timeout hoặc duplicate build

**Dấu hiệu:** local timeout nhưng remote có thể đã nhận. **Xử lý:** khóa operation theo candidate, đọc journal, truy remote app/version/build và receipt, đối chiếu nguồn gốc. Retry cùng artifact chỉ khi biết side effect còn thiếu và API cho phép. Nếu remote record không chứng minh đủ identity, giữ BLOCKED thay vì đoán.

### 16.4. Thiếu symbols sau khi tester báo crash

**Dấu hiệu:** stack trace chỉ có địa chỉ hoặc tên không đúng. **Xử lý:** lấy installed build identity, binary UUID/architecture hoặc Android build mapping tương ứng; tìm đúng artifact store, kiểm checksum, upload symbols qua đường được cấp quyền. Rebuild mới không tái tạo chắc chắn dSYM/mapping cũ; thiếu file cũ là limitation phải báo.

### 16.5. Dừng phân phối và bản sửa tiếp theo

**Dấu hiệu:** crash nghiêm trọng, dữ liệu lỗi hoặc beta vượt audience. **Xử lý:** chặn job phân phối tiếp, dùng thao tác dừng phù hợp channel và lưu evidence. Với TestFlight có thao tác Expire Build để build không tiếp tục được cài bởi internal/external testers. [Apple — Stop testing a build](https://developer.apple.com/help/app-store-connect/test-a-beta-version/stop-testing-a-build).

Dừng download không đồng nghĩa đã gỡ mọi bản cài hoặc rollback dữ liệu local. Xác định thiết bị đã tiếp cận, backend compatibility và cách phát hành forward fix. Không yêu cầu mọi tester xóa app khi còn note offline chưa được bảo toàn theo policy.

### 16.6. Credential lộ trong log

**Dấu hiệu:** scanner hoặc người vận hành thấy secret chưa redact. **Xử lý:** dừng đường có quyền, hạn chế tiếp cận log, revoke/rotate credential bị ảnh hưởng và đối chiếu các hoạt động từ khi có khả năng lộ. Sửa cách materialize/log/upload artifact, rồi diễn tập bằng dữ liệu giả. Không đưa chính secret vào ticket để chứng minh lỗi.

## 17. Bài tập độc lập P1–P8

Mọi số liệu dưới đây là **fixture giả định**, các nhánh độc lập. Hãy viết quyết định và phép tính trước khi đọc phần tự đối chiếu. Không có ca nào mô tả kết quả chạy thật của repository.

### 17.1. P1 — Critical path và runner minutes

Thời lượng dự kiến, đủ runner để các nhánh chạy song song:

| Công đoạn | Phút | Phụ thuộc |
|---|---:|---|
| Resolve identity | 3 | Bắt đầu. |
| Android build/sign | 17 | Resolve xong. |
| iOS archive/export | 29 | Resolve xong. |
| Package gate chung | 4 | Cả hai build xong. |
| Android upload | 2 | Gate xong. |
| iOS upload | 5 | Gate xong. |
| Android remote processing | 7 | Android upload xong. |
| iOS remote processing | 16 | iOS upload xong. |
| Android smoke | 8 | Android available. |
| iOS smoke | 8 | iOS available. |

Giả định remote processing không chiếm runner; các công đoạn khác có một runner, không overhead. Tính lúc mỗi nền tảng available, thời gian hoàn tất hai smoke và tổng runner minutes. Giảm Android build 10 phút có làm tổng thời gian giảm 10 phút không?

### 17.2. P2 — Hai job cùng cấp build number

Remote hiện có build 421. Job A và B cùng đọc 421, cùng chọn 422; A dùng `COMMIT_A`, B dùng `COMMIT_B`. A upload trước. B nhận duplicate và định ghi “reuse 422” trong manifest.

Nêu hai invariant bị đe dọa, cách sửa allocator và cách xử lý B. Có cần xóa A để lấp lịch sử cho B không?

### 17.3. P3 — Báo cáo coverage

Candidate có 20 mandatory cases. Report ghi 18 PASS, 1 FAIL, 1 BLOCKED. Định nghĩa executed chỉ gồm PASS và FAIL. Tính execution coverage, pass rate trong executed và pass fraction trên planned. Có được release vì pass rate làm tròn thành 95% không?

### 17.4. P4 — Upload timeout

IPA của candidate 422 có digest `DIGEST_X` trong immutable manifest. Upload attempt 1 timeout. Job sau không tải artifact cũ mà rebuild cùng commit thành `DIGEST_Y`, giữ build 422 rồi retry. Remote xuất hiện build 422 nhưng chưa xác định receipt của attempt nào.

Chỉ ra tối thiểu bốn vấn đề; đề xuất bước tiếp theo không giả định remote artifact là X hay Y.

### 17.5. P5 — Job PR có secret

Workflow dùng `pull_request_target`, checkout source từ fork, chạy Gradle plugin của PR rồi đưa keystore và API token vào cùng job. Output chỉ upload một file AAB nên người viết cho rằng không có đường leak.

Vẽ trust boundary mới và nêu vì sao artifact whitelist hoặc masking chưa đủ để hợp thức hóa workflow hiện tại.

### 17.6. P6 — Build iOS và symbols

Binary app ở architecture arm64 có UUID `UUID-A`; dSYM cùng tên app có arm64 UUID `UUID-B`. Certificate/profile hợp lệ, `codesign --verify` thành công. Report đánh symbols PASS vì có file dSYM và chuẩn bị upload.

Nêu kết luận về ba lớp: signature integrity, symbols linkage và readiness của candidate. Người học có được rebuild app để lấy dSYM mới rồi dùng cho binary cũ không?

### 17.7. P7 — Partial release và migration

Android build 422 đã available; iOS build 422 bị invalid binary. Ba tester Android đã cài, hai người đã tạo note offline ở schema mới. Nhóm đề xuất xóa release, đưa binary 421 trở lại và ghi rollback complete.

Viết biên bản quyết định: điều gì có thể dừng, điều gì chưa được chứng minh, khi nào tạo candidate mới và evidence cần giữ.

### 17.8. P8 — Audience và completion

Tại T0, TestFlight upload thành công; build ready nhưng chưa gán nhóm. Sau khi adapter gán đúng nhóm, có 12 người được mời, 9 người chấp nhận lời mời và 7 người đã cài theo fixture. Chỉ 5 trong 7 người nộp smoke report đúng build. Không có failure report, 2 người chưa phản hồi.

Xác định các tầng trạng thái và mẫu số. Tính acceptance rate, install fraction trên invited, smoke evidence coverage trên installed. Có thể suy ra 100% installed builds không lỗi không?

## 18. Đáp án tự đối chiếu P1–P8

### 18.1. P1 — Đường găng

Hai build xong tại phút 20 và 32; gate kết thúc phút **36**. Android available tại **36+2+7=45**, smoke xong **53**. iOS available tại **36+5+16=57**, smoke xong **65**. Tổng thời gian theo giả định là **65 phút**; đường găng đi qua iOS build, upload, processing và smoke.

Runner minutes = **3+17+29+4+2+5+8+8=76**. Remote waits không được cộng vào runner minutes theo đề, nhưng vẫn kéo dài elapsed time. Android build giảm 10 phút chỉ giảm runner minutes xuống **66**, không giảm mốc 65 vì iOS vẫn quyết định gate. Không suy từ fixture rằng mọi CI provider có cùng cách tính phí.

### 18.2. P2 — Reservation conflict

B đe dọa mapping source/build identity duy nhất và invariant không tráo artifact. Allocator cần atomic reserve cùng requestId idempotency; A/B nhận số khác nhau. B phải đối chiếu conflict, giữ attempt history rồi tạo reservation mới cho source B. Không xóa artifact A để giả B sở hữu số 422.

### 18.3. P3 — Mẫu số và hard gate

Executed **19**, coverage **19/20=95%**. Pass trong executed **18/19≈94,74%**; pass trên planned **18/20=90%**. Không release: một mandatory FAIL và một BLOCKED vẫn còn, bất kể làm tròn pass rate. Fix merge chỉ đưa case tới trạng thái chờ verify, chưa tạo PASS.

### 18.4. P4 — Không biết remote nhận artifact nào

Các lỗi gồm rebuild thay vì reuse, đổi digest dưới cùng identity, không reconcile sau timeout, không có receipt đủ chứng minh remote source và nguy cơ ghi đè lịch sử. Dừng retry tự động, giữ X/Y và journals, kiểm app/version/build/receipts cùng audit uploader. Nếu không phân giải được, ghi BLOCKED; không chọn ngẫu nhiên X hoặc Y làm artifact đã upload. Nội dung mới phải có identity mới theo policy.

### 18.5. P5 — Ranh giới quyền

Plugin có thể đọc environment/file hoặc gửi dữ liệu ra mạng ngay khi chạy; whitelist artifact không ngăn side effect đó. PR validator không nhận release secrets. Sau review/required checks, resolver chọn protected commit; job ký chỉ chạy source/scripts/dependencies được phép, job distributor nhận verified artifact. Masking không chứng minh không leak dưới dạng biến đổi.

### 18.6. P6 — Ba kết luận khác nhau

Signature integrity check được mô tả là thành công, nhưng chưa chứng minh mọi distribution requirement. Symbols linkage **FAIL** vì UUID-A khác UUID-B. Candidate chưa qua symbols gate. Tìm dSYM arm64 đúng UUID-A từ archive/artifact gốc; rebuild mới không bảo đảm tạo dSYM dùng được cho binary cũ.

### 18.7. P7 — Partial và dữ liệu đã cài

Ghi Android available/3 installs, iOS action required và candidate tổng PARTIAL. Có thể dừng phân phối tiếp theo policy channel; chưa chứng minh gỡ app hay downgrade schema. Giữ hashes, remote IDs, install scope và offline-data evidence. Sửa source/config cần candidate mới; xử lý dữ liệu theo compatibility/recovery plan trước khi yêu cầu cài lại. Không ghi rollback complete chỉ từ thao tác store.

### 18.8. P8 — Funnel chưa chứng minh chất lượng

T0 upload/ready chưa là available cho nhóm dự kiến. Sau gán nhóm, acceptance **9/12=75%**, installed trên invited **7/12≈58,33%**, smoke evidence trên installed **5/7≈71,43%**. Hai người chưa phản hồi là thiếu evidence, không là PASS và cũng không tự là FAIL. Không có failure report không chứng minh không có lỗi.

## 19. Milestones và hồ sơ nộp

| Mốc | Deliverable | Exit criterion dự kiến |
|---|---|---|
| M0 | Contract, app IDs, audience, config, trust diagram | Reviewer xác định được mọi quyền và NO-GO. |
| M1 | Validator hai nền tảng, toolchain locks | Không cần release secrets để kiểm PR. |
| M2 | Allocator, signing builds, package reports | Identity và output khớp, không placeholder. |
| M3 | Manifests, symbols, artifact storage | Tải lại đúng file và kiểm provenance/digest. |
| M4 | Adapters, journal, reconcile | Timeout/duplicate không làm tráo build. |
| M5 | Store-channel smoke và upgrade evidence | Đúng build, dữ liệu và audience đã verify. |
| M6 | Incident drill, retention và runbooks | Có owner, giới hạn và hành động rõ. |

Hồ sơ gồm workflow/scripts revision, release contract, candidate manifest, inspection/test reports, journal, smoke reports và runbook. Không nộp secret, production data hoặc token trong screenshots. Chỗ chưa chạy ghi NOT_RUN/BLOCKED cùng lý do.

Rubric học tập: **20%** trust/credential boundaries, **20%** identity/provenance, **20%** Android/iOS packaging/signing, **20%** distribution/retry, **15%** smoke/failure evidence, **5%** tài liệu vận hành. Tổng **100%**; điểm số không bù mandatory gate fail.

## 20. Cách dùng tài liệu và điều kiện hoàn tất

Các nguồn chính thức đã được đối chiếu ngày **15/12/2026** ở từng cơ chế tương ứng. Khi triển khai, kiểm lại submission requirements, roles, tool options và trạng thái dịch vụ trên phiên bản đang dùng. Link tới [Android build documentation](https://developer.android.com/build) và [Apple distribution documentation](https://developer.apple.com/documentation/xcode/distribution) là điểm bắt đầu kiểm chứng công cụ, không chứa kết quả FieldNotes giả định.

Dự án hoàn tất khi người đánh giá có thể lần từ source/config đến original upload artifact, remote build, đúng nhóm tester và smoke evidence; đồng thời thấy pipeline xử lý timeout, credentials, symbols và partial release mà không làm sai identity. Build xanh là một bằng chứng trong chuỗi đó. Chỉ gắn kết quả thành công khi các cổng bắt buộc đã được thực thi với artifact cụ thể và giới hạn còn lại được ghi trung thực.
