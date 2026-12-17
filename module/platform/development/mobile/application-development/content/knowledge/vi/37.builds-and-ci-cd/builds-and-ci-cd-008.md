# Thu artifact, log và kết quả kiểm thử cho từng commit

Một pipeline CI trên ứng dụng di động có thể hiển thị dấu tích xanh trong khi người phát triển vẫn không trả lời được các câu hỏi căn bản: **APK nào đã được kiểm thử? IPA nào được tạo từ commit nào? Lỗi trên iPhone xảy ra ở lần chạy nào? Tại sao nút “rerun” đã xanh nhưng test trước đó vẫn thất bại? Sau hai tuần còn đủ log, `.xcresult`, JUnit XML và bản ký hiệu để điều tra không?** Nếu không có chuỗi bằng chứng rõ ràng, CI/CD trở thành bảng đèn báo trạng thái chứ chưa phải hệ thống hỗ trợ quyết định phát hành.

Bài **“Thu artifact, log và kết quả kiểm thử cho từng commit”** thuộc chương **Build và CI/CD**, mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS, làm việc với native SDK, vòng đời, quyền, offline storage, background work và cân nhắc giải pháp đa nền tảng. Nội dung tập trung vào cách **thu, đặt tên, liên kết, bảo vệ, kiểm tra và tra cứu bằng chứng build/test cho chính xác từng commit và từng lần thực thi CI**, bao gồm những job bị lỗi, bị hủy, thiếu thiết bị hoặc chạy lại.

> **Nguyên tắc cốt lõi:** `commit SHA` xác định mã nguồn dự định kiểm; `run ID` và `run attempt` xác định một lần thực thi; `job/matrix variant` xác định môi trường và cấu hình; **checksum + metadata** gắn chúng với artifact thực; **test report + log + trạng thái thu thập** giải thích đã kiểm gì và chưa kiểm gì. **Không dùng một link “latest build” có thể thay đổi làm bằng chứng duy nhất.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **source revision, tested revision, PR head, synthetic PR merge commit, CI run ID, run attempt, job, platform, variant, device và release artifact**.
2. Xây dựng một **evidence manifest** liên kết mỗi file, test result và log với đúng commit SHA, build configuration, toolchain và attempt.
3. Thu APK/AAB, test XML, HTML coverage, lint/static analysis, native symbols, R8 mapping theo cấu hình Android thực.
4. Thu Xcode `.xcresult`, build/test logs, archive `.xcarchive`, IPA và dSYM tương ứng theo scheme/configuration/destination iOS.
5. Đảm bảo thao tác upload artifacts được kích hoạt ngay cả khi **build hoặc test fail**, đồng thời **không che giấu exit code** lỗi của tác vụ chính.
6. Phân biệt `PASSED`, `FAILED`, `NOT_RUN`, `CANCELLED`, `INFRA_FAILED`, `TIMED_OUT`, `FLAKY`, `QUARANTINED` và trạng thái upload/report bị lỗi.
7. Thiết kế chiến lược lưu trữ/retention, phân quyền truy cập, redaction và quản lý dữ liệu nhạy cảm trong logs, screenshots, crash traces, simulator/device captures.
8. Tổ chức PR checks, branch builds, reruns, matrix fan-out và release gates mà không gộp nhầm bằng chứng giữa commits/attempts.
9. Dùng ví dụ GitHub Actions, Gradle và `xcodebuild` như **tham khảo cấu hình**, xác định điểm cần điều chỉnh theo toolchain và quyền của dự án thực.
10. Tạo test plan, drill đối chiếu và báo cáo audit để trả lời “**file này được tạo từ đâu, đã qua test nào, còn thiếu bằng chứng gì?**”.

## 2. Tình huống xuyên suốt: “Nhật ký hiện trường”

Đội phát triển hai ứng dụng native cho cùng nghiệp vụ **Nhật ký hiện trường**. Android dùng Kotlin/Jetpack, iOS dùng Swift/SwiftUI. Người dùng chụp ảnh ghi chú, lưu offline và đồng bộ khi có mạng. Nhóm muốn xác nhận thay đổi xử lý `NOTE-073`/`OP-073` hoạt động ổn định trên cả hai nền tảng trước khi phát hành.

### 2.1. Dữ kiện ví dụ — tất cả là synthetic

| Nhãn | Giá trị giả định | Vai trò |
|---|---|---|
| Commit A | `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` | Bản nguồn trước thay đổi |
| Commit B | `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb` | Bản nguồn sau thay đổi |
| PR | `PR-73` | Gồm thay đổi offline sync/media |
| CI workflow | `mobile-verify` | Tên workflow giả định |
| Android variant | `qaDebug` | Build/test cho QA, **không mặc định là release** |
| Android release variant | `prodRelease` | Dùng để kiểm đóng gói phát hành khi cần |
| iOS scheme | `FieldNotes` | Scheme dự án minh họa, phải thay theo repo |
| iOS config test | `Debug` | Build simulator test |
| iOS config archive | `Release` | Archive/distribution |
| Android job | `android-qa` | Job CI minh họa |
| iOS job | `ios-sim` | Job CI minh họa |
| Run A | `RUN-4101`, attempt `1` | Chạy cho commit A |
| Run B | `RUN-4102`, attempt `1` | Chạy lần đầu cho commit B |
| Rerun B | `RUN-4102`, attempt `2` | Chạy lại **cùng run ID** khi CI hỗ trợ |
| Dữ liệu test | `NOTE-073`, `OP-073` | Dataset nội bộ giả, không dùng dữ liệu người thật |

Các giá trị `aaaaaaaa…` và `bbbbbbbb…` là **nhãn SHA dạng 40 ký tự hex giả**, không phải commit tồn tại trong repository. Một nhà cung cấp CI có thể dùng cách biểu diễn ID/attempt khác; mô hình dùng các trường **tách biệt** thay vì phụ thuộc tên biến của một hệ thống.

### 2.2. Kết quả giả định để học cách đọc báo cáo

| Evidence scope | Android QA unit tests | iOS simulator tests | Diễn giải |
|---|---|---|---|
| Commit A, `RUN-4101/1` | `PASS`, 240/240 tests | `FAIL`, 117 pass / 3 fail / 120 executed | Commit A **không đạt** tiêu chí cả hai nền tảng |
| Commit B, `RUN-4102/1` | `PASS`, 242/242 tests | `INFRA_FAILED`, simulator không khởi tạo, **0 executed** | Không thể tuyên bố iOS pass/fail chức năng |
| Commit B, `RUN-4102/2` | `PASS`, 242/242 tests nếu job được rerun | `PASS`, 120/120 tests | Có evidence mới cho B, nhưng phải giữ dấu vết attempt 1 |

Các con số chỉ dùng trong **bài tập**, không phải kết quả chạy thực tế. Với rerun chỉ chạy lại một số jobs, không được **giả** Android job ở attempt 2 đã chạy nếu provider chỉ rerun iOS. Trong trường hợp đó, manifest release phải nói rõ Android evidence lấy từ attempt 1 và iOS từ attempt 2, kèm policy cho phép gộp chứng cứ **cùng tested SHA** hay không.

### 2.3. Câu hỏi người duyệt phát hành phải trả lời

- File APK/AAB ở report này thuộc **commit A hay B**? Tested SHA hay PR head SHA?
- Bản Android được test ở `qaDebug` nhưng bản gửi store là `prodRelease`: điều gì đã được kiểm trực tiếp?
- iOS unit test có pass hay job chưa hề chạy được vì simulator lỗi?
- Log và `.xcresult` có thuộc **attempt 1 hay attempt 2**?
- Người bấm “Rerun” có làm mất bài kiểm thất bại trước không?
- Nếu CI có hai jobs đồng thời, có file tên `result.xml` nào overwrite lẫn nhau?
- Logs có vô tình chứa access tokens, signing secrets hoặc ảnh hiện trường người dùng không?
- Sau một tháng, team còn tìm được binary, mapping/dSYM và test report đúng version không?
- Nếu link artifact hết hạn, còn metadata/chứng cứ tồn tại theo retention policy không?

## 3. Từ commit tới evidence: định danh và những bất biến

### 3.1. Commit là gì, và tại sao branch name không đủ?

Một branch `main`, `release/2.4` hoặc `feature/offline-sync` là **tham chiếu có thể thay đổi**. Một commit SHA của Git xác định một đối tượng commit tại thời điểm nhất định; cùng một branch hôm nay và ngày mai có thể trỏ hai revisions khác. Vì vậy:

```text
BAD:
  mobile-android-latest.apk
  ios-tests-latest.zip
  build-from-main

BETTER:
  repo + tested SHA (full) + workflow + run ID + attempt
  + job + platform + variant + artifact type + content digest
```

Không chỉ dựa vào **7 ký tự đầu SHA** làm primary key trong kho lưu dài hạn; prefix có thể va chạm khi repo phát triển. Hiển thị short SHA cho người dùng được, nhưng manifest/audit cần **full revision ID**, repository identity và algorithm/hash format khi tích hợp nhiều VCS/hệ thống.

### 3.2. Tested SHA, source SHA và PR merge SHA

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `repository` | `example/field-notes-mobile` | Định danh repo/namespaced source |
| `sourceSha` | Commit B 40 ký tự | HEAD của nhánh tác giả gửi |
| `testedSha` | Một SHA khác khi CI dựng synthetic merge commit | Nội dung thực sự được checkout/build/test |
| `baseSha` | SHA nhánh đích khi dựng PR merge | Để tái hiện kết quả PR |
| `ref` | `refs/pull/73/merge` hoặc `refs/heads/main` | Tham chiếu workflow |
| `event` | `pull_request` / `push` / `workflow_dispatch` | Lý do chạy |
| `runId` | `4102` | Định danh workflow run |
| `runAttempt` | `2` | Lần chạy lại trong cùng run |
| `job` | `ios-sim` | Loại công việc |
| `matrix` | OS/toolchain/device/variant | Chia môi trường kiểm |

Trong **GitHub Actions**, ở event `pull_request`, `GITHUB_SHA` thường trỏ tới **merge commit do hệ thống dựng cho PR**, không nhất thiết `github.event.pull_request.head.sha`. Nếu workflow tự checkout HEAD rồi build thì tested SHA lại có thể là HEAD. **Không suy tested SHA từ tên event**; lấy `git rev-parse HEAD` sau checkout và lưu cùng head/base metadata. Với các provider khác, kiểm tài liệu về merge refs, merge queue và checkout strategy tương ứng.

### 3.3. Vì sao một commit chưa đủ làm khóa chính cho test?

Cùng tested SHA có thể được chạy trên:

- Android API 26 emulator và API mới hơn, ARM64 test device.
- iOS simulator phiên bản OS khác với iPhone thật.
- `qaDebug` có feature flags khác `prodRelease`.
- Lần `RUN-4102/1` lỗi hạ tầng; lần `RUN-4102/2` chạy bình thường.
- Gradle/Xcode/toolchain được cập nhật, tạo artifact khác từ **cùng nguồn**.
- Đầu vào backend test/feature configuration khác.

Vì vậy một evidence record phải nêu **commit + execution + configuration + toolchain**, không chỉ `sha=testedSha`.

### 3.4. Các bất biến nhận dạng

| Mã | Bất biến | Rủi ro khi vi phạm |
|---|---|---|
| INV-01 | Mỗi artifact record có full tested SHA và repository ID | Nhầm commit |
| INV-02 | Mỗi output có run ID, attempt, job và matrix scope | Ghi đè kết quả |
| INV-03 | Mỗi artifact nhị phân có content digest | Không biết file bị thay |
| INV-04 | Test result và build artifact được nối bằng execution identity | Chỉ thấy “test xanh”, không biết build nào |
| INV-05 | Status `NOT_RUN` khác `PASS` hoặc `SKIPPED` | Báo cáo sai coverage |
| INV-06 | Failed job vẫn cố thu evidence với status collection rõ | Không điều tra được lỗi |
| INV-07 | Rerun không sửa/xóa evidence attempt trước ngoài retention policy | Mất dấu vết flaky/infra |
| INV-08 | Secrets/PII không bị đóng gói trong logs/artifacts | CI thành nguồn rò dữ liệu |
| INV-09 | Promotion/release tham chiếu immutable artifact digest | Có thể phát hành file khác file đã test |
| INV-10 | Link và retention period được công bố, policy export dài hạn có owner | Không truy vết được sau hết hạn |

Một `PASS` chỉ có nghĩa **những test được chạy và được báo cáo có kết quả pass theo tiêu chí của hệ thống**. Không suy ra `app release safe` khi chưa chạy instrumentation, UI tests, store signing hoặc backend tests cần thiết.

## 4. Phân loại những thứ cần thu

### 4.1. Phân biệt build artifact và test evidence

| Loại | Ví dụ | Dùng làm gì |
|---|---|---|
| **Build binary** | Android APK/AAB, iOS IPA | Cài/phân phối, xác nhận exact bytes |
| **Build intermediate/release metadata** | Android mapping.txt, symbols, iOS dSYM, XCArchive metadata | Symbolicate crash, truy nguồn |
| **Test report máy đọc được** | JUnit XML, XCTest results trong `.xcresult` | Tổng hợp counts/failures |
| **Test attachments** | Screenshots/video/test recordings được phép | Chẩn đoán UI failures |
| **Quality report** | Android Lint, code analysis, coverage, API checks | Gate theo policy |
| **Raw build/test log** | Gradle stdout/stderr, xcodebuild transcript | Điều tra compile/test/infra failure |
| **Environment manifest** | Commit SHA, tools/OS/device/variant, dependency locks | Reproduce và so các runs |
| **Provenance/security evidence** | Hashes, SBOM, signed attestations khi áp dụng | Liên hệ build với nguồn/runner |
| **Pipeline status summary** | Job/test/upload/cancelled/timeout | Xác định điều gì thật sự đã hoàn thành |

Không gọi mọi file `.zip` là build artifact theo cùng nghĩa. Một zip gồm logs/screenshots có **nhạy cảm khác** một APK công khai; retention và quyền đọc phải theo mức data classification.

### 4.2. Các mức bằng chứng khác nhau

```text
CI run level
 ├─ Source identity: repo, sourceSha, testedSha, ref, event
 ├─ Execution identity: workflow, runId, attempt, timestamps
 ├─ Android job: qaDebug unit/lint/build, optional emulator tests
 │    ├─ APK/AAB outputs + SHA-256
 │    ├─ JUnit XML/HTML, lint/coverage reports
 │    └─ Gradle logs, environment metadata, symbols
 ├─ iOS job: scheme/configuration/destination
 │    ├─ .xcresult, test summary and attachments
 │    ├─ .xcarchive, IPA and matching dSYM when built
 │    └─ xcodebuild log, Xcode/iOS simulator details
 └─ Aggregator/release decision
      ├─ per-job statuses (including skipped/cancelled)
      ├─ artifact inventory + digests + retention
      └─ release gate and unresolved evidence gaps
```

**Một parent CI run không có nghĩa tất cả children đã chạy.** Ví dụ `android=PASS` và `ios=NOT_RUN` khi macOS runner không cấp máy; tổng hợp `all_required_passed=false` dù Android artifact có sẵn.

### 4.3. Binary, report và ký hiệu cần gắn đúng phiên bản

Android `mapping.txt` do R8 có thể khác mỗi lần build; iOS dSYM UUID phải khớp binary tương ứng. Nếu lấy mapping/dSYM từ **commit khác** để symbolicate crash, stack traces có thể sai hoặc vô nghĩa. Ghi:

- Full tested SHA, variant/configuration, build number/version.
- Hash của APK/AAB/IPA/archive.
- Android R8 mapping/symbol files và build output ID phù hợp.
- iOS dSYM UUID, archive identity và architecture.
- Toolchain (Gradle/AGP/Kotlin/JDK, Xcode/Swift, OS).
- Trạng thái ký: unsigned/debug/test-signed/store-signed; không gộp các loại.

Không upload private signing key, keystore, provisioning private key, API token hay `.p12` vào bucket log như “chứng cứ”.

## 5. Thiết kế evidence manifest cho mỗi job và commit

### 5.1. Một manifest đủ để người khác kiểm lại

Tối thiểu một record cho một job phải chứa:

```json
{
  "schemaVersion": "1.0",
  "repository": "example/field-notes-mobile",
  "sourceSha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "testedSha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "event": "push",
  "workflow": "mobile-verify",
  "runId": "RUN-4102",
  "runAttempt": 2,
  "job": "android-qa",
  "platform": "android",
  "variant": "qaDebug",
  "runner": {
    "os": "linux",
    "imageVersion": "RECORDED_IN_REAL_RUN",
    "jdk": "RECORDED_IN_REAL_RUN",
    "gradle": "RECORDED_IN_REAL_RUN",
    "agp": "RECORDED_IN_REAL_RUN"
  },
  "stages": {
    "build": "PASSED",
    "unitTests": "PASSED",
    "instrumentationTests": "NOT_RUN",
    "lint": "PASSED",
    "artifactUpload": "PASSED"
  },
  "tests": {
    "reported": 242,
    "passed": 242,
    "failed": 0,
    "skipped": 0
  },
  "artifacts": [
    {
      "kind": "apk",
      "path": "app/build/outputs/apk/qa/debug/app-qa-debug.apk",
      "sha256": "COMPUTE_FROM_ACTUAL_BYTES",
      "bytes": "COMPUTE_FROM_ACTUAL_BYTES",
      "retentionClass": "test-binary"
    },
    {
      "kind": "junit-xml",
      "path": "app/build/test-results/testQaDebugUnitTest/TEST-*.xml",
      "sha256": "PER_FILE_OR_MANIFEST_DIGEST",
      "retentionClass": "test-evidence"
    }
  ]
}
```

**Tất cả IDs, phiên bản và paths trong JSON là ví dụ**; `sha256` và `bytes` đang là **placeholder**, không được dùng một manifest như thế để tuyên bố đã kiểm integrity. Khi chạy thật, CI phải tính từ **file bytes thực sau khi build** và ghi giá trị thật; manifest schema có thể lưu một record cho từng JUnit XML thay vì glob. Một `sha256` không thể xác minh tính đúng của nội dung nếu file không được upload hoặc storage/object URL không còn. Với iOS thay `platform/variant/runner/artifacts` cho phù hợp.

### 5.2. Gắn manifest vào run chứ không vào tên branch

Một đường dẫn object storage minh họa:

```text
evidence/
  example/field-notes-mobile/
    tested-sha=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/
      workflow=mobile-verify/
        run=RUN-4102/
          attempt=2/
            job=android-qa/
              manifest.json
              logs/gradle.log
              reports/junit-xml/...
              outputs/app-qa-debug.apk
            job=ios-sim/
              manifest.json
              logs/xcodebuild.log
              tests/FieldNotes.xcresult/
```

Hệ thống CI có thể đóng gói artifact thành zip duy nhất; trong trường hợp đó ghi **digest của bundle và danh mục thành phần**. Key cấu trúc dùng các trường immutable để tránh overwrite, nhưng đường dẫn này **không tự mang bảo mật**: storage phải có IAM, encryption, retention, audit và **không cho fork PR ghi tùy ý vào bucket phát hành**.

### 5.3. Liên kết các mức: file → job → run → revision

```mermaid
flowchart LR
  C["Tested Git SHA + source metadata"] --> R["Workflow run + attempt"]
  R --> A["Android job + qaDebug + toolchain"]
  R --> I["iOS job + scheme + destination"]
  A --> J["JUnit XML / Lint / Gradle log"]
  A --> K["APK/AAB + digest + symbols"]
  I --> X["xcresult + xcodebuild log"]
  I --> Y["Archive / IPA / dSYM + digest"]
  J --> G["Verified evidence inventory"]
  K --> G
  X --> G
  Y --> G
  G --> D["Review/release gate per tested revision"]
```

Mỗi cạnh cần **evidence ID/digest hoặc provider URL có thể đối chiếu**. Một dashboard chỉ ghi “Tests: 242 passed” mà không biết runner, test command, test report và artifact digest **không đủ** cho phát hành có kiểm soát.

### 5.4. Các trường phiên bản công cụ đáng lưu

| Nền tảng | Toolchain/host cần ghi | Vì sao |
|---|---|---|
| Android | Gradle wrapper version | Resolution/build behavior |
| Android | AGP và Kotlin compiler versions | Bytecode/resources/shrinker khác |
| Android | JDK version/vendor | Gradle/JVM test behavior |
| Android | compileSdk/targetSdk/minSdk | OS/security behavior khi test |
| Android | Build variant/flavor, minification | Resource/feature flags/symbols khác |
| Android | Emulator/device model, API level, ABI, locale | Instrumentation khác theo OS/hardware |
| iOS | Xcode/Swift/SDK build versions | Compiler/test runner khác |
| iOS | Simulator runtime/UDID hoặc device model/iOS version | XCTest/UI capabilities |
| iOS | Scheme, configuration, destination | Đúng target/app binary |
| iOS | Signing team/type/provisioning policy metadata không bí mật | Release vs test build |
| Cả hai | Source revision, dependency lock state, runner image ID | Tái hiện, điều tra drift |
| Cả hai | Backend test environment/feature flags **không phải secrets** | Behavior phụ thuộc dịch vụ |

Không upload toàn bộ `env`/`printenv` để lấy tool versions; lệnh đó dễ rò CI tokens, signing passwords và API keys. Chỉ thu **các trường allowlisted** không có bí mật.

### 5.5. Vì sao artifact digest và checksum quan trọng?

Một lần build có thể tạo `app-qa-debug.apk`. Nếu file bị thay trong storage hoặc một job khác tải đè cùng tên, người kiểm không biết binary còn giống file vừa test hay không. Tính SHA-256 trên **bytes sau build**, ghi digest vào manifest, kiểm digest khi download và trước release promotion.

Lệnh minh họa, chạy trong môi trường build được phép:

```bash
sha256sum app/build/outputs/apk/qa/debug/app-qa-debug.apk
```

Trên macOS có thể dùng `shasum -a 256` hoặc công cụ SHA-256 phù hợp. Lệnh trên **không chạy trong lúc viết bài**. Checksum chỉ chứng minh file không đổi **so với digest được tin cậy**, không chứng minh code an toàn hoặc build được ký đúng khóa. Kết hợp source identity, trusted CI, signing/attestation và release process.

### 5.6. Metadata status cần phân tầng

Một bộ trạng thái gợi ý:

```text
runStatus:
  QUEUED | RUNNING | COMPLETED | CANCELLED

jobStatus:
  PASSED | FAILED | INFRA_FAILED | TIMED_OUT |
  CANCELLED | NOT_RUN

testStatus:
  PASSED | FAILED | SKIPPED | FLAKY |
  QUARANTINED | NOT_EXECUTED

evidenceStatus:
  AVAILABLE | MISSING_EXPECTED | UPLOAD_FAILED |
  EXPIRED | RESTRICTED | NOT_APPLICABLE

releaseGate:
  PASS | FAIL | BLOCKED | NEEDS_REVIEW
```

**Đây là taxonomy nội bộ đề xuất**, không phải schema GitHub Actions/Gradle/Xcode thật. Một job `COMPLETED` có thể kết thúc **FAILED**; một artifact `AVAILABLE` không có nghĩa tests pass; và `NOT_RUN` không đồng nghĩa `SKIPPED` của một test trong suite được chạy.

### 5.7. Đưa bằng chứng vào kho dài hạn

Một nhà cung cấp CI có thể xóa artifact sau retention period. Nếu có yêu cầu điều tra sau sáu tháng, team cần một nơi lưu riêng cho **bản release, symbol files, SBOM và metadata audit** với retention phù hợp. Không copy toàn bộ raw logs lâu dài theo mặc định: logs có thể chứa device identifiers, network metadata, stack traces, ảnh/screenshots và PII dù đã có redaction.

- **Run-level short-term:** raw logs, screenshots test synthetic, intermediate reports với hạn ngắn.
- **Release-level longer-term:** signed binaries/digests, mapping/dSYM, SBOM, test summary, approval/provenance theo policy.
- **Security incident evidence:** thời hạn/quyền truy cập riêng, legal hold nếu áp dụng.
- **Developer convenience:** link “latest” chỉ là shortcut UI, **không** thay immutable evidence ref.

## 6. Android: thu kết quả Gradle theo variant và test type

### 6.1. Chỉ rõ những task thực sự được chạy

Một pipeline Android có thể có:

| Task/phase | Điều nó chứng minh | Không chứng minh |
|---|---|---|
| `:app:assembleQaDebug` | Build APK variant QA Debug | ProdRelease AAB đã được test |
| `:app:testQaDebugUnitTest` | JVM/local unit tests thuộc variant | UI trên emulator/thiết bị thật |
| `:app:lintQaDebug` | Static Android lint theo config | Không còn mọi security bug |
| `:app:connectedQaDebugAndroidTest` | Instrumentation trên thiết bị được kết nối | Test trên mọi OS/model |
| `:app:assembleProdRelease` | Build prod release variant | Store signing/upload approved |
| `:app:bundleProdRelease` | Build Android App Bundle theo cấu hình | Đã được Play duyệt/cài vào user |
| `:app:testProdReleaseUnitTest` | Unit tests release variant nếu task có | Cùng kết quả runtime với debug |

**Task names phụ thuộc project modules, flavors, AGP và plugin versions.** Không đoán rằng tất cả tasks ở bảng đều tồn tại. Với `testQaDebugUnitTest`, xác minh báo cáo số lượng test thực chạy; trường hợp Gradle task `UP-TO-DATE` hoặc retrieved from cache vẫn cần provenance của kết quả/cache theo policy.

### 6.2. Một lệnh build và unit test minh họa

```bash
./gradlew \
  :app:assembleQaDebug \
  :app:testQaDebugUnitTest \
  :app:lintQaDebug \
  --no-daemon --console=plain
```

**Ví dụ lệnh, chưa chạy**. Nếu dự án không có flavor `qa`, thay bằng configuration thật. Trên Windows dùng `gradlew.bat`. Không tự ý thay settings ký release hoặc upload credentials để cho demo build chạy.

### 6.3. Những vị trí output thường thấy

```text
app/build/
  outputs/
    apk/qa/debug/...apk
    bundle/prodRelease/...aab
    mapping/prodRelease/mapping.txt
    lint-results-qaDebug.html or *.xml (varies)
    native-debug-symbols/... (if configured)
  test-results/
    testQaDebugUnitTest/TEST-*.xml
  reports/
    tests/testQaDebugUnitTest/index.html
    lint-results-qaDebug.html (depending on AGP)
    jacoco/... (only if coverage task/config enabled)
```

Đường dẫn/tên reports là **minh họa phổ biến, không là contract ổn định cho mọi AGP/plugin**. Không upload path không tồn tại và báo “pass vì folder rỗng”. Một job build failed trước task test có thể không tạo JUnit XML; report phải có `testStatus=NOT_EXECUTED`, `buildStatus=FAILED` và log compile failure.

### 6.4. Thu JUnit XML và HTML để vừa máy đọc vừa người đọc

JUnit XML có thể ghi theo suite/class các thuộc tính `tests`, `failures`, `errors`, `skipped` và test cases. HTML giúp kỹ sư xem stack traces, nhưng hệ thống aggregator cần **parser đúng schema, namespace và đường dẫn**. Có thể có:

- Nhiều XML files từ các modules/matrices.
- Test disabled/skipped mà không hề chạy.
- XML cũ còn trong workspace sau lần test không chạy.
- Một task unit test bị crash, trả nonzero nhưng **chưa kịp tạo XML**.
- Dynamic/parameterized tests tạo testcase names khác nhau.

**Không cộng counts từ cùng một report được upload hai lần.** Mỗi report phải gắn namespace job/attempt và SHA, dedupe theo file identity/digest. Không coi thiếu XML là “0 failures”.

### 6.5. Static analysis, coverage và quality gates

Nếu bật Android Lint, Detekt, ktlint, JaCoCo/Kover, API validation hoặc dependency scans, lưu:

- Tool/version và config/baseline.
- Report path/hash và loại kết quả.
- Exit code/run status.
- Số findings và severity theo tool, **không** tự quy tất cả thành CVEs.
- Coverage numerator/denominator/filters, không gọi coverage% là tỉ lệ code chắc chắn đúng.
- Việc `failOnWarning`, baseline hoặc ignore rules đang áp dụng.

Lỗi scanner vì không tải được database cần được ghi `SCAN_UNAVAILABLE`, không chuyển thành “0 security findings”. Nếu tool không chạy trên PR vì rule paths, ghi `NOT_RUN_BY_POLICY` và lý do.

### 6.6. Android App Bundle và split APK

Một `.aab` không phải file được cài trực tiếp như APK bằng lệnh `adb install`. Play/bundletool có thể tạo APK splits tùy device configuration. Nếu pipeline test bằng `qaDebug.apk` nhưng phát hành `prodRelease.aab`, evidence cần nêu **mức độ tương đương** và các thử nghiệm riêng cho release:

- Manifest/permission/component changes theo flavor.
- R8/ProGuard minification, resource shrinking.
- Signing, network endpoint, feature flag và secrets injection.
- ABI/split/dynamic feature behavior.
- Crash symbolication bằng mapping/native symbols của **chính release binary**.

Không ghi `testedBinarySha256=prodRelease.aab` nếu chỉ cài/test qaDebug APK; đó là hai bytes khác nhau. Có thể dùng release smoke/instrumentation/bundletool device tests khi policy yêu cầu.

### 6.7. Android instrumentation và report scope

Khi chạy trên emulator/device:

```bash
./gradlew :app:connectedQaDebugAndroidTest --no-daemon --console=plain
```

Lệnh cần thiết bị/emulator kết nối sẵn, API/ABI/permissions đúng và configuration có task tương ứng. Evidence nên ghi **device serial được pseudonymize**, model, OS API level, ABI, locale, animation settings nếu ảnh hưởng UI, test runner, permissions state và test data generation. Không thu IMEI, private device identifiers hoặc user photos nếu không được phép.

Instrumentation có thể fail vì emulator không boot, ADB mất kết nối hoặc test assertion fail — **ba nguyên nhân khác nhau**. Đừng gộp mọi nonzero exit thành “app có bug” hoặc tự rerun tới khi xanh mà xóa first failure.

### 6.8. Giữ exit code khi ghi log qua `tee`

Trên Bash, lệnh kiểu `./gradlew ... 2>&1 | tee gradle.log` có nguy cơ che exit code của Gradle nếu shell trả status của lệnh cuối trong pipeline. Một mẫu minh họa:

```bash
#!/usr/bin/env bash
set -o pipefail
mkdir -p ci-evidence/logs

./gradlew :app:testQaDebugUnitTest \
  --no-daemon --console=plain \
  2>&1 | tee ci-evidence/logs/android-unit.log

# With pipefail, an upstream Gradle failure makes the pipeline fail.
```

Nếu muốn tiếp tục thu một số metadata sau Gradle fail, lưu exit code ngay và trả exit code đó **sau khi thu evidence**; không bọc toàn bộ job bằng `|| true` rồi khiến release check xanh. Khi dùng PowerShell, pipeline exit semantics khác Bash; kiểm `$LASTEXITCODE` của native command và xử lý lỗi của `Tee-Object` theo shell version, không copy nguyên `set -o pipefail` sang PowerShell.

### 6.9. Test task fail sớm vẫn cần log

Các tình huống cần capture:

```text
Compilation error before tests start:
  buildStatus=FAILED
  testStatus=NOT_EXECUTED
  junitEvidence=MISSING_EXPECTED or N/A with reason
  logEvidence=AVAILABLE if upload succeeds

Assertion failure:
  buildStatus may be PASSED for test binary
  testStatus=FAILED, report XML/HTML AVAILABLE
  logEvidence=AVAILABLE

Runner killed / OOM:
  jobStatus=INFRA_FAILED or FAILED based on cause
  report XML may be partial/missing
  capture environment and partial logs
```

**Failure to upload logs** là một lỗi evidence riêng: không ghi `ALL_REPORTS_AVAILABLE` chỉ vì job có kết quả fail trong UI.

## 7. iOS: XCTest, `.xcresult`, archive và dSYM

### 7.1. Ba loại output không nên nhầm

| Output | Được tạo khi | Giá trị |
|---|---|---|
| `.xcresult` | `xcodebuild test` hoặc workflow có result bundle | Chi tiết XCTest, result statuses, attachments/logs tùy cấu hình |
| `.xcarchive` | `xcodebuild archive` cho target phù hợp | Bản app build để phân phối, kèm metadata, dSYM/symbols khi có |
| `.ipa` | Export từ archive theo distribution policy | Gói cài/phân phối tương ứng export method, signing, entitlements |

Một `.xcresult` chạy trên simulator **không chứng minh IPA store-signed đã được chạy trên thiết bị thật**. Một `.xcarchive` có thể tồn tại dù `xcodebuild test` chưa chạy; một IPA xuất từ archive có thể bị thay signing/export options. Cần các records phân biệt **test build, archive build và export**.

### 7.2. Xác định scheme và simulator đích

Lệnh tham khảo để **khảo sát trong project được phép**, không được thực thi trong bài này:

```bash
xcodebuild -list -workspace FieldNotes.xcworkspace
xcodebuild -showdestinations \
  -workspace FieldNotes.xcworkspace \
  -scheme FieldNotes
xcodebuild -version
xcrun simctl list devices available
```

Tên `FieldNotes.xcworkspace`/`FieldNotes` là **synthetic**; không có file project thực kèm bài. Có thể dự án sử dụng `.xcodeproj` thay `.xcworkspace`, và CI runner chỉ cài vài simulator runtimes. **Không hardcode máy iPhone cụ thể mà runner chưa có** rồi suy XCTest fail là bug app.

### 7.3. Chạy XCTest và tạo result bundle

Ví dụ Bash trên macOS CI, giả sử `SIMULATOR_UDID` đã được chọn từ máy có sẵn:

```bash
#!/usr/bin/env bash
set -o pipefail

mkdir -p ci-evidence/ios
xcodebuild test \
  -workspace FieldNotes.xcworkspace \
  -scheme FieldNotes \
  -configuration Debug \
  -destination "platform=iOS Simulator,id=${SIMULATOR_UDID}" \
  -derivedDataPath ci-evidence/DerivedData \
  -resultBundlePath ci-evidence/ios/FieldNotes.xcresult \
  2>&1 | tee ci-evidence/ios/xcodebuild.log
```

**Trong môi trường thật, biến `SIMULATOR_UDID` phải được gán giá trị ID của một simulator có sẵn trước khi chạy lệnh**; nếu chưa gán, lệnh không chọn được destination hợp lệ. Chuỗi lệnh là ví dụ để tùy chỉnh dự án, không phải workflow đã được chạy/xác thực. Điều quan trọng:

- `-resultBundlePath` phải trỏ tới **đường dẫn chưa tồn tại** cho mỗi lần test; không tái sử dụng thư mục cũ.
- `-derivedDataPath` tách theo run/attempt/job nếu runner tái sử dụng workspace.
- Ghi Xcode/Swift/iOS runtime/device/OS version vào manifest.
- Giữ exit code `xcodebuild` khi qua `tee`.
- Nếu job timeout/kill, `.xcresult` có thể chưa hoàn chỉnh; report `PARTIAL` nếu parser không đọc được.
- Không upload toàn bộ DerivedData mặc định: rất lớn và có thể chứa intermediate artifacts không cần thiết.

**Chú ý:** Chuỗi lệnh này là ví dụ khái niệm; thay exact workspace/scheme/simulator, signing và đường dẫn CI thực. **Không sử dụng device thật được người khác sở hữu** mà chưa có quyền.

### 7.4. Lấy test summary từ `.xcresult`

Một số phiên bản Xcode cung cấp:

```bash
xcrun xcresulttool get test-results summary \
  --path ci-evidence/ios/FieldNotes.xcresult
```

Các subcommands và JSON schema của `xcresulttool` **phụ thuộc phiên bản Xcode**. Với Xcode cũ, cú pháp khác; không cố dùng flags đã deprecated từ một bài blog mà không kiểm `xcrun xcresulttool help`. Một exporter/parser có thể chuyển test results sang JUnit XML, nhưng phải ghi **exporter version**, đảm bảo count/status bảo toàn và không làm mất attachment/context. `.xcresult` bản gốc vẫn hữu ích cho debug.

### 7.5. XCTest kết quả không chỉ “pass/fail”

Xcode có thể ghi:

- Unit tests và UI tests theo test plans/test configurations.
- Test skipped hoặc filtered (ví dụ `-only-testing`/`-skip-testing`).
- Failures do assertion, crash, timeout hoặc launch failure.
- Test retries và flaky result (tùy test runner/config).
- Attachments/screenshots/video, logs và performance metrics nếu được bật.
- Device/simulator information và run destinations.

Nếu job không thể boot simulator, suite có thể **0 tests executed**. Đừng đọc con số 0 failures rồi ghi “PASS”; kết luận phải xem **exit status, suite discovered/executed, test count expected và parser health**.

### 7.6. Lưu `.xcresult` và attachments an toàn

`.xcresult` có thể là **directory bundle**, chứa nhiều files và test attachments. Khi upload bằng CI plugin, nó có thể được lưu dưới dạng archive; cần kiểm:

- Không chỉ upload một file bên trong bundle làm hỏng khả năng mở.
- Không nén mất symlinks/metadata cần thiết cho tool tương ứng.
- Có checksum/bundle digest và cách khôi phục/giải nén được test.
- Screenshot/UI recordings dùng tài khoản/ảnh synthetic, không có personal data.
- Có retention khác nhau cho raw attachments và summary audit.
- Vì artifact có thể rất lớn, dùng filters chính xác thay vì upload toàn DerivedData.

Một báo cáo “iOS pass” nhưng `.xcresult` không được upload hoặc download hỏng vẫn còn **evidence gap**, dù job tool đã trả zero.

### 7.7. Archive cho thiết bị iOS

Ví dụ **tham khảo**:

```bash
xcodebuild archive \
  -workspace FieldNotes.xcworkspace \
  -scheme FieldNotes \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath ci-evidence/ios/FieldNotes.xcarchive
```

Thành công của archive phụ thuộc provisioning, signing team, entitlements, project settings và toolchain. **Không dùng production signing credentials trong fork PR**; nhiều teams tách unsigned/debug/test builds khỏi protected release job. Nếu archive fail do thiếu provisioning trong CI không được cấu hình signing, báo `ARCHIVE_NOT_RUN/BLOCKED_BY_SIGNING` thay vì tự yêu cầu developer đưa private key vào artifact bucket.

### 7.8. Export IPA là bước riêng

```bash
xcodebuild -exportArchive \
  -archivePath ci-evidence/ios/FieldNotes.xcarchive \
  -exportPath ci-evidence/ios/export \
  -exportOptionsPlist ci-config/ExportOptions.plist
```

`ci-config/ExportOptions.plist` là tên đường dẫn minh họa; file cấu hình export/phương thức phân phối hợp lệ phụ thuộc dự án và Xcode. **Không tạo/đọc file này trong nhiệm vụ viết Markdown hiện tại**. Record export method, signing/entitlements scope và output hash; không ghi credentials trong manifest. iOS App Store/TestFlight deployment có bước provider/upload riêng và không thể suy “published” từ việc có IPA.

### 7.9. Lưu dSYM và UUID của binary

Khi App Store crash report cần symbolication, dSYM tương ứng binary là rất quan trọng. Một lệnh xem UUID trên macOS:

```bash
dwarfdump --uuid ci-evidence/ios/FieldNotes.xcarchive/dSYMs/*.dSYM
```

Lệnh/dSYM paths là ví dụ: có build không sinh dSYM, dSYM có nhiều slices, export path khác; kiểm output thật. Một dSYM có tên app giống nhưng UUID khác **không được dùng thay**. Với CI artifact retention, thường giữ dSYM của bản release lâu hơn raw simulator screenshots theo chính sách support.

### 7.10. Simulator so với thiết bị iOS thật

| Khía cạnh | Simulator có thể kiểm | Chỉ simulator là chưa đủ |
|---|---|---|
| Unit/domain tests | Thường phù hợp | Không bảo đảm hardware-specific behavior |
| SwiftUI navigation/forms | Có thể chạy UI test | Khác keyboard/performance/permissions trên device |
| Camera/microphone/BLE | Có giới hạn/mocking | Cần thiết bị thật cho workflows thực |
| APNs/background execution | Một số mô phỏng có thể hỗ trợ | OS scheduling/notification/hardware behavior khác |
| Keychain/Secure Enclave/biometrics | Một số behavior mô phỏng | Không chứng minh hardware-backed key path |
| Memory/thermal/battery | Có metrics nhất định | Không thay đo hiệu năng thực |
| App Store signed IPA | Simulator dùng build khác | Store signing/distribution cần kiểm riêng |

Một matrix tốt nêu **test level** và **device coverage**. Với app có camera/media, offline sync và background upload, cần test thêm thiết bị thật ở những nhánh trọng yếu; report ghi rõ phần chưa chạy chứ không “mượn” kết quả simulator.

## 8. Mỗi job phải ghi thông tin môi trường và trạng thái trung thực

### 8.1. Lấy commit SHA sau checkout

```bash
git rev-parse --verify HEAD
git status --porcelain
git log -1 --format='%H%n%an%n%aI%n%s'
```

**Chỉ tham khảo lệnh, không chạy trong bài.** Nếu CI checkout synthetic merge commit của PR, `HEAD` là tested merge revision; các trường source branch/base phải ghi riêng. `git status --porcelain` giúp phát hiện working tree bị thay đổi trước build, nhưng **không chứng minh build deterministic**: generated sources, dependency caches, remote toolchain cũng có thể làm khác output.

Không đưa toàn bộ raw Git log author email/commit message vào public artifact nếu chứa dữ liệu nhạy cảm; đủ metadata/commit ref và quyền truy cập phù hợp là được.

### 8.2. Phần metadata cần lấy trước khi build

```text
repository + source/checkout identity
CI provider, workflow, event
run ID, run attempt, job key, matrix axis
runner OS/image identifier
tool versions (JDK/Gradle/AGP/Kotlin/Xcode/Swift)
configuration (Android flavor/build type or iOS scheme)
test destination (emulator/device/simulator)
dependency lockfile digest
safe environment tags (staging API, feature flag set)
start timestamp and expected stages
```

Nếu job fail giữa chừng, **metadata vẫn tồn tại** để biết nó đã định chạy gì. Một task log bắt đầu sau compilation có thể không chạy nếu Gradle sync lỗi; nên tạo run metadata ở đầu job, upload ở cuối theo điều kiện “always”. Với signed release, không đưa `secret values`, signing keys hoặc private provisioning artifacts vào manifest.

### 8.3. Không tự động coi mọi log là vô hại

Build/test logs có thể chứa:

- App URLs có query chứa authentication codes, signed object URLs.
- Failure output của unit test in nguyên request/response body.
- Stack traces có email, địa chỉ, note text, file path hoặc token.
- Certificate/provisioning metadata không phù hợp public distribution.
- Crash attachments chứa screenshots hoặc ảnh camera thật.
- CI environment dumps có tokens, cloud keys, publish credentials.

Cần đặt **rules về redact/allowlist và quyền access trước khi upload**, không chỉ rely GitHub/CI secret masking. Nhiều secret masking engines chỉ thay exact string, không xử lý base64/token partial hoặc một biến từng được định dạng lại. **Không in secret ra stdout để xem masking có hoạt động hay không.**

### 8.4. Trace/metadata đủ tìm nguyên nhân mà không cần raw payload

Một log entry an toàn hơn:

```json
{
  "event": "test_failure",
  "testedSha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "runId": "RUN-4102",
  "runAttempt": 1,
  "platform": "ios",
  "suite": "OfflineSyncTests",
  "testCase": "testResumeAfterReconnect",
  "errorCategory": "SIMULATOR_STARTUP_TIMEOUT",
  "requestReference": "test-request-73",
  "rawToken": "NOT_LOGGED",
  "screenshotContainsRealData": false
}
```

Không giả rằng tất cả test failures đều có `SIMULATOR_STARTUP_TIMEOUT`; đây chỉ là fixture. Dùng test account/synthetic image để debug, giữ correlation IDs và stack trace đã scrub. Nếu cần log nhạy cảm cho một incident đặc biệt, phải có access/retention/security approval khác với artifact thông thường.

## 9. Tổ chức pipeline cho từng commit và từng lần chạy

### 9.1. Tách các stages có ý nghĩa

```mermaid
flowchart TD
  C["Checkout verified source revision"] --> M["Record source/run/tool metadata"]
  M --> A["Android build + unit + lint"]
  M --> I["iOS build + XCTest"]
  A --> AA["Collect Android XML/APK/log/symbols"]
  I --> II["Collect iOS xcresult/log/archive when available"]
  AA --> V["Verify uploads, checksums and parse results"]
  II --> V
  V --> D{"All required evidence and tests passed?"}
  D -->|"Yes"| P["Review immutable artifact for promotion"]
  D -->|"No / unknown"| F["Block release and retain diagnostic evidence"]
```

Điều quan trọng là **khối thu thập evidence không phụ thuộc vào trạng thái pass**. Nó phải chạy khi build/test fail trong phạm vi hạ tầng còn hoạt động; không có CI platform nào bảo đảm upload khi runner bị tắt điện/force-kill hoàn toàn. Mọi lần không thu được evidence cần để lại status riêng cho việc điều tra.

### 9.2. Mỗi job có identity và outputs độc lập

Với Android `qaDebug` và iOS `FieldNotes/Debug`:

```text
CI run RUN-4102 / attempt 1
  android-qa:
    source/testedSha=B
    variant=qaDebug
    tests=242 PASSED
    APK checksum; XML; Gradle log
  ios-sim:
    source/testedSha=B
    scheme=FieldNotes, config=Debug
    simulator startup FAIL; tests=0 NOT_EXECUTED
    xcodebuild log and partial environment report
```

Không tạo một thư mục chung có tên `results` rồi để hai jobs cùng ghi `junit.xml`; khi upload/aggregate phải có scope theo **job/attempt/platform/variant/test suite**. Với Android test matrix API levels khác nhau, đặt tên `android-qa-api26` và `android-qa-api35` (chỉ là ví dụ OS level, không bắt buộc SDK cụ thể) hoặc dùng matrix axes trong manifest.

### 9.3. Dùng `always()` nhưng không che kết quả

Trong GitHub Actions, upload step có thể sử dụng điều kiện `if: always()` để cố gắng chạy sau step build/test thất bại. Điều này **không làm job test thành công** nếu Gradle/Xcode vẫn trả nonzero. Cần lưu ý:

- Canceled job hoặc runner crash có thể chặn upload dù có `always()`.
- Upload artifact phải có quyền filesystem và dung lượng quota.
- Artifact không tồn tại cần ghi `MISSING_EXPECTED` hoặc `NOT_APPLICABLE` đúng nguyên nhân.
- `if-no-files-found: warn` tiện thu log best-effort; với **required evidence** nên có bước validation chặn release.
- Khi một job không được schedule vì dependency failure, job status là `NOT_RUN/SKIPPED_BY_CI`, không có file test giả.
- Cần giữ kết quả ban đầu của một flaky test; rerun/aggregation không được overwrite.

Một câu như “job có dấu tích xanh và đã có artifact.zip” là **không đủ**. Đọc cả exit codes, parsed test counts, list artifacts và upload statuses.

### 9.4. Ví dụ GitHub Actions — cấu trúc không dùng credentials production

Ví dụ sau là **khung tham khảo**, cần thay tên repo, workspace, scheme, variant, simulator, runner image và kiểm các versions của actions theo thời điểm triển khai. Mẫu không có signing/deploy production. Khi dùng ở tổ chức, nên **pin actions theo commit SHA đáng tin** và duy trì quá trình update được review; version tags minh họa như `@v4` có thể di chuyển.

```yaml
name: mobile-verify

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  android-qa:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"
      - uses: gradle/actions/setup-gradle@v4
      - name: Identify the tested revision
        id: meta
        shell: bash
        run: |
          mkdir -p ci-evidence
          echo "tested_sha=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"
          {
            echo "tested_sha=$(git rev-parse HEAD)"
            echo "ci_event_sha=$GITHUB_SHA"
            echo "run_id=$GITHUB_RUN_ID"
            echo "run_attempt=$GITHUB_RUN_ATTEMPT"
            echo "job=android-qa"
            echo "variant=qaDebug"
            java -version 2>&1
            ./gradlew --version
          } > ci-evidence/android-metadata.txt
      - name: Build and test Android QA
        shell: bash
        run: |
          set -o pipefail
          ./gradlew \
            :app:assembleQaDebug \
            :app:testQaDebugUnitTest \
            :app:lintQaDebug \
            --no-daemon --console=plain \
            2>&1 | tee ci-evidence/android-build-test.log
      - name: Upload Android evidence (even after test failure)
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: android-qa-${{ steps.meta.outputs.tested_sha }}-${{ github.run_id }}-${{ github.run_attempt }}
          retention-days: 14
          if-no-files-found: warn
          path: |
            ci-evidence/
            app/build/test-results/
            app/build/reports/
            app/build/outputs/apk/qa/debug/
            app/build/outputs/lint-results*.xml

  ios-sim:
    runs-on: macos-latest
    steps:
      - uses: actions/checkout@v4
      - name: Identify the tested revision
        id: meta
        shell: bash
        run: |
          mkdir -p ci-evidence/ios
          echo "tested_sha=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"
          {
            echo "tested_sha=$(git rev-parse HEAD)"
            echo "ci_event_sha=$GITHUB_SHA"
            echo "run_id=$GITHUB_RUN_ID"
            echo "run_attempt=$GITHUB_RUN_ATTEMPT"
            echo "job=ios-sim"
            xcodebuild -version
          } > ci-evidence/ios/metadata.txt
      - name: Test on configured simulator
        shell: bash
        env:
          TEST_DESTINATION: "platform=iOS Simulator,name=iPhone 16"
        run: |
          set -o pipefail
          xcodebuild test \
            -workspace FieldNotes.xcworkspace \
            -scheme FieldNotes \
            -configuration Debug \
            -destination "$TEST_DESTINATION" \
            -resultBundlePath ci-evidence/ios/test-results.xcresult \
            2>&1 | tee ci-evidence/ios/xcodebuild.log
      - name: Upload iOS evidence (even after test failure)
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ios-sim-${{ steps.meta.outputs.tested_sha }}-${{ github.run_id }}-${{ github.run_attempt }}
          retention-days: 14
          if-no-files-found: warn
          path: |
            ci-evidence/ios/
```

**Các biến `github.run_id`, `github.run_attempt`, `GITHUB_SHA`, `GITHUB_OUTPUT` là ngữ cảnh GitHub Actions**, không dùng nguyên cho GitLab/CircleCI/Bitrise/Buildkite. Mẫu chỉ cho thấy metadata/upload:

- Không chọn emulator API/ABI cho Android instrumentation và **không chạy instrumentation**.
- Android `qaDebug` task names và reports cần có ở project; nếu không có sẽ fail.
- iOS simulator tên trong mẫu **có thể không có trên runner**; phải xem `xcrun simctl list devices available` và cấu hình đúng version/UDID.
- Xcode signing, dependencies, UI test configuration và feature flags cần điều chỉnh.
- Upload artifact `if-no-files-found: warn` không tự chặn release nếu thiếu binary/result; phải có **aggregator gate** kiểm expected outputs.
- Nếu `./gradlew --version` ở bước metadata lỗi, bước test có thể không chạy; upload metadata/logs còn lại vẫn best-effort.
- Không upload toàn DerivedData, test images thật hoặc sensitive environment.
- `@v4` chỉ là ví dụ tag; production pin exact trusted action hashes và kiểm compatibility.

Đặc biệt, nếu workflow checkout **PR synthetic merge revision**, tên artifact đặt theo `steps.meta.outputs.tested_sha` (lấy từ actual checkout) thay vì mặc định `github.event.pull_request.head.sha`. Khi cần biết source HEAD của PR, lưu riêng `sourceSha`/`baseSha` trong metadata; **không đặt tên file bằng một SHA rồi build từ SHA khác**.

### 9.5. Vì sao không dùng `continue-on-error: true` cho toàn bộ test?

Nếu đặt `continue-on-error: true` vào mọi bước test, pipeline có thể báo overall success dù tests fail, khiến branch protection hoặc release gate hiểu sai. Các chiến lược tốt hơn:

1. Test command trả đúng exit code.
2. Bước upload evidence có `if: always()` để cố gắng thu thập.
3. Aggregator đọc từng job status và report counts, **không dựa duy nhất vào upload success**.
4. Với flaky/quarantined tests, ghi riêng policy exception và failure history.
5. Với experimental non-blocking checks, đặt nhãn rõ **non-blocking**, không trộn vào required gate.

Không dùng một `exit 0` giả khi Xcode tests chưa chạy do missing simulator. Một test không được thực thi là **coverage gap**, không phải pass.

### 9.6. Khi pipeline fail trước checkout hoặc runner không có máy

Không thể luôn có evidence file nếu job bị hủy trước khi chạy, nhưng **provider run/job metadata** vẫn có thể ghi `QUEUED/CANCELLED/NOT_SCHEDULED/INFRA_FAILED`. Aggregator nên:

- Truy vấn provider API với quyền đọc CI metadata để biết scheduled/started/completed.
- Ghi missing artifact reason nếu runner chết trước upload.
- Không đánh `PASSED` vì không có failure XML.
- Cung cấp nút rerun/triage đúng nguyên nhân; không tự rerun vô hạn.
- Khi rerun, ghi attempt mới, không sửa report cũ.

Một khả năng thiết kế là có **aggregator job chạy theo điều kiện phù hợp** hoặc service ngoài pipeline để tổng hợp ngay cả khi một matrix job fail. Nếu aggregator phụ thuộc `needs: [android-qa, ios-sim]`, phải xử lý điều kiện chạy khi dependency fail; dùng provider semantics thực tế và kiểm trong staging trước khi coi production-ready.

## 10. Trạng thái test, retries, flaky và rerun theo commit

### 10.1. Taxonomy kết quả phải có nguồn

| Trạng thái | Định nghĩa gợi ý | Gợi ý điều tra |
|---|---|---|
| `PASSED` | Tests được chọn đã chạy và đạt, report parser valid | Xem còn test coverage thiếu không |
| `FAILED` | Assertion/crash functional hoặc gate test fail | Xem XML/xcresult/log/attachments |
| `SKIPPED` | Test discovered nhưng được bỏ qua có chủ đích | Vì sao disabled/condition? |
| `NOT_EXECUTED` | Test phase không bắt đầu | Lỗi build/runner/dependency |
| `INFRA_FAILED` | Runner/emulator/simulator/network/storage môi trường hỏng | Retry/repair infra, không quy app bug |
| `TIMED_OUT` | Hết time budget; có thể chưa có report đầy đủ | Captured partial logs, hanging test |
| `CANCELLED` | Người dùng/CI policy hủy job | Không coi xanh hoặc đỏ chức năng |
| `FLAKY` | Cùng test/input có kết quả thay đổi qua attempts | Giữ both outcomes và investigation |
| `QUARANTINED` | Test lỗi đã có waiver có owner/expiry | Không tính như production evidence full |
| `REPORT_INVALID` | XML/xcresult không parse hoặc schema invalid | Không tổng hợp số 0 mặc định |

Một flaky test bị rerun pass **không xóa được sự kiện thất bại ban đầu**. Báo cáo có thể nói `pass-after-retry`, nêu số attempts, error type, owner và ticket xử lý. Quy trình chặn release tùy risk: một test liên quan auth/privacy/data corruption dù flaky có thể cần xử lý nghiêm hơn animation screenshot test.

### 10.2. Rerun tạo execution mới, không tạo commit mới

```text
Commit B: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  RUN-4102 / attempt 1:
    Android: 242 passed
    iOS: simulator unavailable, 0 tests executed
  RUN-4102 / attempt 2:
    iOS: 120 passed if rerun actually happened
    Android: NOT_RUN if only failed job was rerun

Do not mix:
  iOS failure of commit A with Android pass of commit B.
  Attempt 1 xcresult with attempt 2 test summary.
  QA APK from run 4102 with prodRelease AAB from another SHA.
```

Nếu rerun whole workflow và Android cũng chạy lại, evidence Android attempt 2 phải tồn tại. Nếu rerun only failed job, aggregator có thể lựa chọn **composite evidence** từ Android attempt 1 + iOS attempt 2 **với cùng tested SHA** và policy ghi rõ. Nếu yêu cầu tất cả jobs của **cùng attempt**, B vẫn `BLOCKED`; không tự gộp để đạt gate.

### 10.3. Retries ở ba tầng khác nhau

| Loại retry | Ví dụ | Cách lưu |
|---|---|---|
| Test-level retry | XCTest/Gradle test case fail rồi chạy lại | Per-test attempt/result, flaky marker |
| Job-level rerun | Re-run iOS job sau simulator startup error | CI run attempt/job records |
| Workflow-level rerun | Chạy lại toàn bộ matrix cùng commit | Attempt mới và artifact names mới |

Mỗi tầng có **ngữ nghĩa thống kê khác**. Đừng cộng 120 tests lần 1 và 120 tests lần 2 thành “240 cases distinct”; đó là hai lần thực hiện **cùng bộ test**. Khi tính tỷ lệ flaky, nói rõ denominator là unique cases, executions hay rerun events.

### 10.4. Luật tổng hợp pass theo required checks

Một quy tắc conceptual:

```text
requiredChecks = [
  android-qa-build,
  android-qa-unit,
  android-qa-lint,
  ios-sim-test
]

for each check:
  choose allowed evidence from exact testedSha and policy-valid run/attempt
  require terminal PASS for that check
  require report parsed, expected files and coverage present
  require no unresolved high-risk block or missing evidence

releaseGate=PASS only if all required checks satisfied.
Otherwise releaseGate=FAIL / BLOCKED / NEEDS_REVIEW.
```

**Đây là pseudocode**, không phải biểu thức GitHub có thể copy nguyên. Một số checks không áp dụng một loại PR (ví dụ docs-only) có thể được skip theo policy; cần ghi lý do/gate version để không trở thành đường vòng phát hành mã không được kiểm.

### 10.5. Tránh status race khi hai commit được push liên tiếp

Khi commit A đang chạy CI, developer push B:

- A có thể vẫn hoàn thành sau B và upload artifacts về storage.
- Không cho A cập nhật nhãn `latest-approved` cho branch nếu branch đã trỏ B.
- Tối thiểu tại promotion phải **so SHA** với target ref/release candidate được phê duyệt.
- Với branch protection, status checks gắn đúng commit/tested revision.
- Có thể đặt CI concurrency policy cancel outdated jobs để tiết kiệm chi phí, nhưng **CANCELLED ≠ PASSED**.
- Chú ý GitHub merge queue có thể tạo merge-group SHA khác PR head; cần test/promote đúng SHA và version.

Một pipeline có tính chính xác cao **không bao giờ phát hành một file chỉ vì nó là file cuối cùng được upload**, mà phải dùng provenance/approved digest.

## 11. Artifact provenance, tính toàn vẹn và phát hành có kiểm soát

### 11.1. Source → build → test → approval → distribution

```mermaid
flowchart LR
  A["Full tested SHA"] --> B["Trusted CI job identity"]
  B --> C["Build output digest H1"]
  C --> D["Tests on binary H1 or documented equivalent"]
  D --> E["Required evidence and review PASS"]
  E --> F["Promote artifact H1 without hidden rebuild"]
  F --> G["Release delivery with provenance and signing"]
```

Điểm mấu chốt là **kiểm soát nguồn gốc của chính binary**. Nếu CI test APK digest `H1` rồi “release job” âm thầm build lại `H2` từ cùng SHA, dù cả hai dùng cùng commit nhưng **chưa chứng minh H2 giống H1**. Điều này đặc biệt quan trọng khi build không reproducible vì timestamps, signing, dependency resolution, toolchain và môi trường.

Các lựa chọn:

1. **Promote same bytes:** test và duyệt artifact hash H1 rồi sử dụng H1 cho distribution theo chính sách.
2. **Build release separately:** minh bạch rằng H2 là artifact khác; chạy các checks cần thiết trên H2, lưu provenance/metadata riêng.
3. **Reproducible build comparison:** so bytes/content equivalence trong phạm vi toolchain hỗ trợ, kèm giải thích khác biệt ký/timestamp.

Không gọi `SHA matched = build identical` nếu không có kiểm soát dependencies, signing, generated files và build tool versions.

### 11.2. Signed artifact và debug/test artifact khác nhau

| Loại | Ví dụ | Quan hệ với test |
|---|---|---|
| Unsigned/debug APK | QA tests | Thường cài cho emulator/dev |
| Release APK/AAB | ProdRelease minified/signed theo policy | Có thể cần smoke/instrumentation riêng |
| Simulator app | Xcode Debug simulator build | Không phát hành qua App Store |
| Xcode archive | Release device build | Cần test/archive/export evidence |
| IPA | Export qua signing/distribution options | Phải kiểm hash/signing/entitlements |
| TestFlight/App Store build | Provider nhận, xử lý và phân phối | Cần receipt/upload/build ID từ store |

Không upload debug keystore password hoặc iOS export credentials để “người review có thể cài lại”. Khi cần replay, cung cấp artifact được cho phép chia sẻ và hướng dẫn test distribution/sandbox.

### 11.3. SBOM, attestations và provenance

Một quy trình nâng cao có thể tạo:

- **SBOM** (CycloneDX/SPDX tùy chuẩn) liệt kê resolved components theo platform, native/binary coverage.
- **Build provenance/attestation** theo chuẩn/cơ chế tổ chức lựa chọn: source identity, builder, inputs, artifact digest.
- **Signed verification statement** nếu CI/provider hỗ trợ identity và trust policy.
- **Dependency lockfiles, toolchain IDs** và authorized approval record.
- **Artifact digest** được kiểm lại ở kho phát hành.

Đừng coi SBOM hoặc attestation chỉ là “thêm JSON là xong”: nguồn/tài khoản ký phải đáng tin, claims phải đối chiếu actual build, digest đúng bytes và verifier policy phải thực sự kiểm signatures. Một artifact có SBOM vẫn có thể chứa lỗ hổng hoặc data leak; SCA/privacy security QA là bước riêng.

### 11.4. Tách quyền PR, CI test và release

Một workflow an toàn thông thường:

```text
Untrusted PR:
  checkout + build + tests + restricted artifact storage
  no production signing keys / Play / App Store tokens
  no write access to release catalog

Protected release:
  approved source SHA and reviews
  isolated trusted build/signed artifact
  verify all required evidence
  scoped short-lived credentials where supported
  recorded sign/publish result
```

Nếu CI cho pull request từ fork chạy với secrets, kẻ đóng góp mã độc có thể khiến Gradle scripts/Xcode build phases gửi credentials ra ngoài. **Không cần một thư viện độc hại trong APK để có sự cố**: bản thân build scripts có thể truy cập môi trường CI. Hạn chế quyền chạy scripts và secrets phù hợp với trust boundary, không cho PR tạo release artifact thay thế bản đã duyệt.

### 11.5. Signature/chữ ký không thay kiểm thử

Signing giúp xác minh publisher/integrity theo trust chain của Android/iOS, nhưng không chứng minh:

- Test suite đã chạy trên binary đó.
- Không có crash/memory leak/security vulnerability.
- Tất cả dependencies được phê duyệt.
- App hoạt động offline và background đúng nghiệp vụ.
- Release metadata không nói sai commit.

Do đó release gate phải kết hợp **artifact identity + test evidence + security/privacy review + signing/distribution checks**, không dùng một điều kiện đơn lẻ.

### 11.6. Tên hiển thị và hash không chứa secret

Tên artifact nên chứa ít thông tin không nhạy cảm: platform, SHA prefix/full ID, job, run, attempt, variant. Không đưa:

- User email/phone/account ID.
- Token, signed URL hoặc ký tự private CI credential.
- Nội dung ghi chú/ảnh test thật.
- Internal production endpoint URL nếu policy coi nhạy cảm.
- Full device serial hoặc IMEI.

Nếu cần join với dữ liệu nội bộ, dùng **opaque refs** trong manifest an toàn, liên kết tới kho audit có phân quyền.

## 12. Bảo mật artifacts/logs và chính sách retention

### 12.1. Threat model của một kho lưu CI

| Đối tượng | Điều có thể nhìn thấy | Kiểm soát |
|---|---|---|
| Dev team | Test results/APK debug trong repo có quyền | Project-level read ACL |
| Release/incident team | Signed binaries, mapping/dSYM, security logs | Scoped role và audit |
| External contributor/fork | PR result summary hạn chế | Không cấp secrets/artifacts private |
| Support staff | Chỉ trạng thái/diagnostic refs phù hợp | Không truy cập raw crash PII mặc định |
| Public | Public CI status nếu repo công khai | Không để raw logs private/IPA secret |
| Attacker có compromised CI token | Có thể đọc/ghi artifact nếu IAM rộng | Short-lived scopes, immutable storage, audit |

Các artifact mặc định của một CI provider không nhất thiết phù hợp **mọi loại dữ liệu**. Với app chứa ảnh/media/health/location, screenshots và logs có thể thuộc nhóm nhạy cảm; dùng synthetic test data, kiểm quyền và scrub.

### 12.2. Retention theo loại dữ liệu

| Nhóm | Ví dụ | Chiến lược minh họa |
|---|---|---|
| PR troubleshooting | Stdout/stderr, screenshots test fake | Retention ngắn, tự xóa theo policy |
| Nightly regression | JUnit XML/xcresult test suites | Retention đủ so trends/flaky |
| Release audit | SHA, digests, test summary, approvals | Retention dài theo product/compliance |
| Crash symbolication | Mapping/dSYM matching release | Giữ trong thời gian release còn support |
| Security incident evidence | Log cần điều tra, metadata access | Special restricted vault/legal hold nếu áp dụng |
| Raw user-sensitive capture | Dữ liệu thật trong screenshot/log | Tránh thu; nếu bắt buộc phải có quyền đặc biệt |

Không có một con số retention bắt buộc cho mọi app. Trong ví dụ GitHub Actions có `retention-days: 14` **chỉ là lựa chọn minh họa** và chịu chính sách giới hạn của repository/provider; không suy team đã tuân luật lưu trữ khi đặt 14. Với release dSYM/mapping, có thể cần giữ lâu hơn và truy cập từ kho riêng.

### 12.3. Hai phép tính dung lượng minh họa

Giả sử **một evidence bundle tổng hợp của đúng một commit** bao gồm:

- APK debug: `28 MiB`.
- AAB release test/reference: `22 MiB`.
- iOS `.xcresult` được nén: `146 MiB`.
- Sanitized logs/metadata: `4 MiB`.

Tổng **giả định**:

\[
28 + 22 + 146 + 4 = 200\ \text{MiB / commit}.
\]

Nếu lưu 25 commits ở cùng footprint, không có reruns/duplicates/archives khác:

\[
25\times 200 = 5{,}000\ \text{MiB}
=\frac{5{,}000}{1{,}024}\ \text{GiB}
\approx 4.88\ \text{GiB}.
\]

Đây chỉ là **ước lượng lưu trữ**, không phải dung lượng đo, hóa đơn, hoặc số bắt buộc. Một `.xcarchive`/dSYM hoặc nhiều simulator result bundles có thể làm footprint lớn hơn rất nhiều. Nếu có hai attempts cho mỗi commit, dung lượng có thể tăng theo số artifact thực sự upload; không nhân hai cho những files không được tạo.

### 12.4. Tiết kiệm dung lượng mà không mất bằng chứng thiết yếu

Có thể:

1. Giữ JUnit XML/xcresult summary và raw failure attachments có chọn lọc.
2. Nén logs/xcresult phù hợp, ghi format/checksum.
3. Không upload full DerivedData/build cache.
4. Lưu mapping/dSYM một lần theo **artifact digest/UUID**, không theo “latest”.
5. Tách PR short-term và release long-term vault.
6. Tránh duplicate reports từ nhiều paths có cùng checksum.
7. Lưu index metadata nhỏ lâu hơn raw screenshots nếu được policy cho phép.
8. Quy định purge/expiry có audit, và thông báo link hết hạn rõ ràng.

Tối ưu chi phí không được đánh đổi khả năng điều tra lỗi **đã phát hành**. Khi có crash production, nếu dSYM/mapping đã bị xóa, team có thể không khôi phục được stack traces cần thiết.

### 12.5. Kiểm soát nội dung upload trước khi upload

Một scrubber/rule scanner có thể chặn:

```text
Authorization headers / OAuth bearer values
CI signing tokens, API keys, private key blocks
passwords, session cookies, recovery codes
real user screenshots, photos and raw note text
full request/response bodies containing PII
device identifiers not needed for QA
unapproved .p12/.mobileprovision/keystore exports
```

**Không thử in một secret thật vào stdout để kiểm secret masker**. Tạo fake token markers để test redaction. Kiểm cả filenames, JSON metadata, HTML reports và screenshots, không chỉ `.log` text. Nếu scrubber fail, theo policy chặn upload nhạy cảm hoặc chuyển vào kho restricted với incident review; đừng tự động xuất raw dữ liệu lên artifact public.

### 12.6. Tính toàn vẹn của kho lưu và link

- Artifact storage có namespace theo repo/SHA/run/attempt; không overwrite bất ngờ.
- IAM có read/write policy, write-once/immutability khi cần.
- Download URL có thể hết hạn; manifest lưu **logical ID/digest** thay URL tạm.
- Khi download, hash lại, đối chiếu digest từ trusted manifest.
- Lưu upload completion receipt và kích thước thực; upload started ≠ upload complete.
- Log các thao tác truy cập/xóa/thay đổi liên quan release/incident.
- Lưu UTC timestamps và retention expiry; có owner gia hạn.
- Mã hóa transit/at-rest theo platform, không tự xem encryption là thay thế quyền truy cập.

### 12.7. Quyền xem artifacts trên pull request công khai

Một public PR CI có thể hiện log/build outputs cho người ngoài. Nếu test app chứa staging endpoints, feature secrets hoặc private resources, **đừng upload chúng** chỉ vì repo public. Dùng mock services/synthetic credentials không có quyền, scope artifacts và policy theo event source. Một PR từ fork không nên có khả năng thay đổi/ghi đè artifacts của protected release branch.

## 13. Thiết kế kết quả test có thể tổng hợp và kiểm audit

### 13.1. Dùng per-suite records thay một dòng xanh/đỏ

Một test summary:

```json
{
  "testedSha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "runId": "RUN-4102",
  "runAttempt": 2,
  "job": "ios-sim",
  "destination": "SIMULATOR_RECORDED_IN_REAL_RUN",
  "suite": "OfflineSyncTests",
  "status": "PASSED",
  "discovered": 120,
  "executed": 120,
  "passed": 120,
  "failed": 0,
  "skipped": 0,
  "reportStatus": "AVAILABLE",
  "rawResultKind": "xcresult",
  "rawResultDigest": "ACTUAL_BUNDLE_DIGEST_REQUIRED"
}
```

Đây là **synthetic summary**, không phải output thực của `xcresulttool`. Trong project thực, `discovered` và `executed` có thể khác do test filtering/retry; khi retries xảy ra cần lưu **unique test cases vs executions**. Nếu source test reports không có field discovered chính xác, báo `UNKNOWN` thay vì gán bằng executed.

### 13.2. Phân biệt suite-level, case-level và execution-level

Ví dụ:

```text
Suite OfflineSyncTests has 120 unique test cases.
Original attempt: 117 PASS, 3 FAIL.
Retry 3 failed cases: 3 PASS.

Unique cases: 120 (not 123).
Total executions across retries: 123 (if exactly those 3 reran once).
Original attempt result: FAILED.
Retried outcome: PASS_AFTER_RETRY / FLAKY.
```

Không kết luận 123/123 cases pass vì số thực thi có retries. Test result parser phải phân biệt attempt number, case identity và framework retry behavior. Với test report chỉ giữ last outcome, phải lưu raw log hoặc bổ sung instrumentation để không mất lịch sử flaky.

### 13.3. Không cộng chéo Android và iOS như cùng bộ test

Android có 242 unit cases, iOS có 120 XCTest cases; cả hai có thể kiểm cùng nghiệp vụ nhưng **không phải 362 unique tests theo một taxonomy chung** trừ khi có mapping rõ. Một báo cáo tốt:

| Phạm vi | Cases/Executions | Bản chất |
|---|---|---|
| Android JVM `qaDebug` | 242/242 pass | JVM-level local tests |
| iOS Simulator `Debug` | 120/120 pass | XCTest trên simulator |
| Android instrumentation | NOT_RUN nếu chưa setup | Thiếu behavior trên Android OS |
| iOS physical device | NOT_RUN nếu không test | Thiếu hardware/OS coverage |
| ProdRelease AAB / signed IPA | Build khác; test theo chính sách | Không tự coi đã test chỉ vì debug pass |

Khi cần số tổng, trình bày **tổng executions theo scope** và ghi rõ platform/test kind; không gọi đó là coverage của mọi use cases hoặc % correctness.

### 13.4. Cột dữ liệu giúp điều tra thất bại

| Field | Mục đích |
|---|---|
| Test name + suite + framework | Định danh trường hợp |
| Timestamp/duration | Tìm hang, trend, timeout |
| Commit SHA + run/attempt/job | Truy nguồn |
| Device/OS/ABI/locale | Phân tích platform-specific |
| App binary digest | Biết bản nào đã chạy |
| Outcome + retry index | Phân biệt flaky và fail nhất quán |
| Failure category/stack | Phân loại lỗi |
| Attachment logical IDs | Xem screenshot/video có quyền |
| Backend fixture version/feature flags | Tái hiện môi trường |
| Quarantine ticket/owner/expiry | Không giấu test đang bị bỏ qua |

Với test runner không cung cấp exact **binary digest** của installed package, có thể bổ sung bước kiểm APK/IPA/file trước cài và ghi signing/version; đừng tự điền một digest của artifact khác.

### 13.5. Công thức quality gate có cảnh báo evidence gap

Một policy conceptual:

```text
gates:
  require_android_unit_pass = true
  require_android_lint_pass = true
  require_ios_sim_xctest_pass = true
  require_test_result_parsers_valid = true
  require_artifact_inventory_complete = true
  require_no_cross_sha_evidence = true

result:
  PASS only if required checks passed and evidence validated
  FAIL for confirmed required test/build failures
  BLOCKED for infra unavailable / missing required evidence
  NEEDS_REVIEW for approved deviations and quarantines
```

Không biến `BLOCKED` thành `PASS` do không có failure count. Khi không có file JUnit vì Gradle compile fail, tổng hợp vẫn chỉ rõ compile `FAILED` và test `NOT_EXECUTED`; không được “0 tests, 0 failures → PASS”.

## 14. Kiểm tra đầu ra trước và sau khi upload

### 14.1. Duyệt artifact paths bằng allowlist

Một bước cuối job có thể liệt kê các file **dự kiến**:

```text
ANDROID_QA_EXPECTED:
  ci-evidence/android-metadata.txt
  ci-evidence/android-build-test.log
  app/build/test-results/testQaDebugUnitTest/TEST-*.xml
  app/build/outputs/apk/qa/debug/*.apk
  optional lint report if task configured

IOS_SIM_EXPECTED:
  ci-evidence/ios/metadata.txt
  ci-evidence/ios/xcodebuild.log
  ci-evidence/ios/test-results.xcresult (when test runner started)
```

Nhưng “expected” còn phụ thuộc stage đã bắt đầu:

| Stage thực sự xảy ra | File report có thể hợp lệ | Thiếu file nên xử lý |
|---|---|---|
| Checkout fail | Không có metadata local | Provider-level failure, `NOT_RUN` |
| Gradle compile fail | Log, metadata; có thể không có JUnit | `BUILD_FAILED`, test `NOT_EXECUTED` |
| Gradle unit tests fail | JUnit + log; APK có thể đã build | `TEST_FAILED`, giữ XML |
| Xcode simulator boot fail | xcodebuild log; xcresult có thể thiếu | `INFRA_FAILED` và evidence gap rõ |
| Test pass | Report máy đọc được và log/metadata | Missing required report = `REPORT_INVALID` |
| Upload API fail | Files chỉ ở runner, không tới vault | `UPLOAD_FAILED`, không claim AVAILABLE |

**Đừng yêu cầu JUnit XML khi test còn chưa bắt đầu** rồi gắn kết luận “app test failed”; lỗi build là nguyên nhân khác. Nhưng cũng không bỏ qua việc thiếu XML nếu test tool đã nói thành công và pipeline chính sách yêu cầu có report.

### 14.2. Kiểm checksum của từng file trước upload

Một script minh họa để tạo checksum list **chỉ cho những file được chọn**:

```bash
mkdir -p ci-evidence
for file in app/build/outputs/apk/qa/debug/*.apk; do
  if [ -f "$file" ]; then
    sha256sum "$file" >> ci-evidence/android-artifact-sha256.txt
  fi
done
```

Lệnh ví dụ có thể chạy trong Bash trên Linux; với macOS dùng `shasum -a 256` hoặc công cụ tương đương. Manifest cuối cần ghi **file size, hash và path/role**; một SHA list với glob rỗng không đủ để suy binary tồn tại. Script thật nên kiểm glob không match và fail/mark missing khi binary là artifact bắt buộc.

### 14.3. Đọc lại artifact sau upload

Một upload “succeeded” chỉ là kết quả nhà cung cấp lưu trữ **đã nhận dữ liệu**. Với release quan trọng nên:

1. Xác nhận artifact ID/size/upload complete từ provider.
2. Download vào môi trường kiểm chứng có quyền.
3. Tính SHA-256 lại với **bytes vừa download**.
4. So với digest manifest trusted/record đã ký hoặc phê duyệt.
5. Với zip/xcresult, giải nén và mở tool nếu cần để kiểm nội dung không hỏng.
6. Lưu kết quả verification và thời gian/destination.
7. Mới cho release gate/promotion tham chiếu artifact ID/digest.

Không nhất thiết phải re-download mọi log của mọi PR cho mục đích phát triển, nhưng pipeline phát hành có rủi ro cao cần chính sách kiểm phù hợp. **Hash không giúp chống attacker có quyền thay cả file và manifest nếu không có trust boundary**.

### 14.4. Rủi ro artifact upload “rỗng nhưng xanh”

Ví dụ:

```text
Test job exits 0 but reports path changed after AGP upgrade.
upload-artifact path: app/build/test-results/testQaDebugUnitTest/*.xml
Found: 0 files
if-no-files-found: warn
Upload step status: success or warning according provider.

Correct report:
  unitTestProcess: COMPLETED
  unitTestOutcome: UNKNOWN_UNTIL_PARSED
  reportCoverage: MISSING_EXPECTED
  releaseGate: BLOCKED
```

Không chỉ dựa vào job exit code để hợp thức hóa việc parser không thấy XML. Một library version update/AGP migration có thể đổi đường dẫn report. Giải pháp là **test producer–consumer contract** trong CI: khi test stage pass, phải có file report hợp lệ và số tests expected theo policy.

### 14.5. Tránh báo cáo từ workspace bẩn/stale files

Runner tự host hoặc workspace tái sử dụng có thể giữ JUnit XML/xcresult từ commit trước. Cách phòng:

- Use clean checkout/workspace và output dir **unique per run/attempt**.
- Không dùng thư mục artifacts từ run trước làm nguồn mới.
- Kiểm file creation timestamps chỉ là phụ trợ (mtime có thể sai), dựa vào immutable workspace/source.
- Gắn report producer job ID và checksum.
- Xóa thư mục report cũ có kiểm soát trong **workspace riêng** trước test, không xóa thư mục dự án khác.
- Không dùng stale cache để “bù” report thiếu.
- Nếu cache test results được dùng hợp lệ, ghi cache key/toolchain/source provenance.

Trong bài học này **không chạy cleanup** hay sửa script nào khác; mọi lệnh là mẫu để vận hành trong repo thực có quyền.

### 14.6. Validate kết quả parse thay vì tin XML header

JUnit XML có thể:

- Không well-formed do runner kill giữa file.
- Ghi `tests=0` với test suite không discover cases.
- Có duplicate testcases trong retry.
- Ghi skipped/error tags khác nhau giữa frameworks.
- Có XML entity/attachment references cần parser an toàn.
- Không chứa source SHA; cần join bằng producer manifest.

Khi import XML/xcresult từ source không tin cậy, dùng parser được cấu hình an toàn, giới hạn kích thước và không thực thi test attachment/script lạ. Khi parse lỗi, `REPORT_INVALID` chứ không `NO_FAILURES`.

## 15. Runbook điều tra lỗi thường gặp của hệ thống thu evidence

### 15.1. “Android unit test xanh nhưng không thấy XML”

Kiểm tuần tự:

1. Đúng task `testQaDebugUnitTest` đã được chạy hay `SKIPPED/UP-TO-DATE`?
2. Đúng module/variant và output path theo Gradle/AGP thực không?
3. Test framework có discover tests không, counts bao nhiêu?
4. Report bị upload path exclude/permission/quota giới hạn không?
5. Có XML cũ từ run khác không?
6. Test command có đang bị `|| true` che exit code không?
7. Aggregator có đọc artifact của **đúng run attempt** không?

Ghi `REPORT_MISSING_EXPECTED` nếu bắt buộc; không tuyên bố 100% success chỉ vì `gradle test` exit 0.

### 15.2. “iOS test báo fail nhưng không mở được .xcresult”

- Bundle có thật được tạo và chưa bị ghi đè bởi lần chạy khác?
- Path `-resultBundlePath` trỏ tới directory không tồn tại trước khi chạy?
- Runner bị terminate trước khi bundle flush?
- Upload tool có hỗ trợ directory bundle hay cần archive nén?
- Download có giữ đúng cấu trúc/metadata?
- Xcode version của người mở có hỗ trợ result bundle format không?
- Bundle chứa test results hay build action với test phase chưa bắt đầu?

Đánh `REPORT_PARTIAL/INVALID` theo thực tế và giữ `xcodebuild.log` đã scrub, tool/version metadata. Không kết luận test logic failed nếu runner không khởi tạo simulator.

### 15.3. “Rerun đã xanh nhưng dashboard vẫn đỏ”

Có hai khả năng:

1. **Đúng policy:** attempt 1 thất bại vẫn hiện, và aggregate yêu cầu mọi required jobs cùng attempt hoặc test không flaky.
2. **Sai wiring:** dashboard vẫn đọc attempt 1 dù đang hỏi attempt 2, hoặc link artifact không đổi.

Kiểm:

- Tested SHA giống nhau hay không?
- Run ID/attempt/job đã chọn đúng chưa?
- Rerun toàn workflow hay only failed job?
- Parser artifact URL có immutable ID hay link `latest`?
- Có policy cho phép composite evidence across attempts không?
- Còn hidden required checks từ attempt 1 không?

Không sửa dashboard thành “luôn lấy kết quả pass mới nhất” mà bỏ qua SHA và policy; như vậy có thể trộn các commits.

### 15.4. “Tôi có một APK nhưng không biết có chạy test trên nó không”

Đọc metadata:

- APK digest/buildType/flavor/variant là gì?
- Tests chạy app package/hash nào và test runner nào?
- Unit tests trên JVM **không chạy APK trên Android OS**; tránh diễn đạt “APK đã được unit tested” theo nghĩa runtime.
- Instrumentation cài APK khác variant có cùng code nhưng bytes khác không?
- Có pre-release prodRelease smoke test/bundletool test không?
- Artifact QA hay signed release? Source tested SHA có khớp?

Nếu không có record kết nối binary–test, trạng thái là **EVIDENCE_GAP**, không suy từ tên file.

### 15.5. “Có dSYM nhưng crash vẫn không symbolicate”

Kiểm:

- dSYM UUID có khớp binary version/architecture không?
- Crash report build number/UUID nào?
- dSYM có thiếu slices hoặc chưa được tạo?
- Đã upload đúng dSYM tới crash symbolication vendor theo scope có quyền chưa?
- Có lấy file từ run/attempt/commit khác không?
- Release app bị re-export/re-sign nhưng binary khác với archive tham chiếu không?

Không thay dSYM bằng một file cùng tên rồi báo đã giải quyết. Một binary phù hợp cần identity **UUID/build artifact** cụ thể.

### 15.6. “Upload logs thành công nhưng không có trace của lỗi thật”

Một số lỗi làm runner chết trước flush hoặc command pipeline không bật `pipefail`. Hãy:

1. Xác minh provider job exit/stderr/log stream gốc.
2. Xem `tee` có ghi đúng file và giữ exit code không.
3. Kiểm upload step có chạy khi build fail không.
4. Kiểm log file có bị truncate do quota/size.
5. Truy provider infrastructure status/timeout/runner OOM.
6. Nếu thực sự không có log, ghi `EVIDENCE_UNAVAILABLE` và root cause, không tạo file “PASS.log”.

### 15.7. “Commit A chạy xong sau commit B”

Phải xử lý **out-of-order completion**:

```text
10:00 Commit A pushed, RUN-A starts.
10:02 Commit B pushed, RUN-B starts.
10:05 RUN-B completes and is approved.
10:10 RUN-A completes and uploads APK.

Incorrect:
  overwrite latest-approved with RUN-A APK at 10:10.

Correct:
  A and B artifacts remain immutable under their tested SHA.
  promotion checks approved SHA + digest before changing release ref.
```

Một “latest completed run” không nhất thiết là “latest approved commit”. Branch protection, compare-and-set release pointer hoặc equivalent guarded promotion giúp tránh race.

### 15.8. “PR merge SHA khác branch HEAD”

Kiểm checkout strategy, provider event và metadata. Có thể:

- Test synthetic merge commit A+B, tốt để phát hiện integration conflicts.
- Test PR head SHA, tốt cho tác giả nhưng không chứng minh code đã merge với target branch.
- Test merge queue ref, có thể khác cả hai.

Ghi **sourceSha, testedSha, baseSha** theo khả năng biết. Không lấy test report từ PR head rồi gắn cho merge queue commit khác trừ khi policy chứng minh tương đương.

### 15.9. “CI bị hủy hoặc timeout”

- `CANCELLED` không phải test pass hoặc fail logic.
- Bước upload có thể không chạy khi job bị force-killed; provider status vẫn cần lưu.
- Nếu artifacts partial tồn tại, ghi `PARTIAL` và kiểm parser chứ không dùng như full results.
- Điều chỉnh timeout/resource provisioning nếu do infrastructure; không tăng timeout vô hạn.
- Nếu cần rerun, ghi attempt mới với previous failure references.
- Đảm bảo cancellation không làm job phát hành continue độc lập từ evidence thiếu.

### 15.10. “Test screenshots chứa tài khoản thật”

Dừng distribution của artifact nhạy cảm theo incident/privacy process; giới hạn/xóa theo policy và audit access, không chia sẻ link thêm. Đổi test fixtures thành **synthetic accounts/notes/images**, implement scrubber/forbidden-pattern checks và review attachments. Nếu đã lộ token/PII, xử lý như security/privacy exposure tương ứng, không chỉ thay retention từ 30 xuống 7 ngày.

### 15.11. “Một module không còn test, nhưng counts vẫn không đổi”

Có thể:

- Test discovery giảm, nhưng tổng counts lấy từ XML cũ.
- Module bị loại khỏi Gradle task graph nhưng aggregator vẫn load stale report.
- iOS scheme test plan đã bỏ target nhưng dashboard dùng baseline cũ.
- Tests disabled/quarantined nhiều hơn.
- Một optional job không được schedule nhưng gate vẫn coi pass.

Yêu cầu so **expected suites/discovered cases per variant**, drift thresholds và output producer manifest. Không đánh giá coverage chỉ qua một tỉ lệ pass% luôn 100.

## 16. Ma trận kiểm thử hệ thống thu artifact/log/result

Các ca **`BCI-01…BCI-80`** là **kịch bản đề xuất**, chưa được thực thi. Mỗi ca cần metadata run/commit và expected evidence cụ thể. Ghi `PASS` chỉ khi chạy thử và có artifacts/logs/hashes đúng; `FAIL` khi không đạt; `NOT_RUN` khi chưa chạy; `BLOCKED` khi thiếu quyền/runner; `N/A` khi có lý do từ scope/policy. “Tài liệu đã có 80 test cases” **không nghĩa có 80 automated tests đang chạy trong repo**.

### 16.1. Commit identity, metadata và manifest (BCI-01…BCI-16)

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **BCI-01** | Build commit A synthetic | Manifest ghi full tested SHA A, repo và workflow | Metadata |
| **BCI-02** | Build commit B synthetic | Manifest ghi B, không giữ SHA A | Metadata |
| **BCI-03** | Branch main chuyển A→B lúc A đang chạy | Artifacts của A/B được phân tách, không overwrite | Race/CI |
| **BCI-04** | PR checkout merge commit khác head SHA | Ghi cả sourceSha, baseSha và testedSha thật | Git/CI |
| **BCI-05** | PR chạy test từ head SHA trực tiếp | TestedSha lấy từ checkout, không giả merge ref | CI |
| **BCI-06** | Một SHA có hai workflow runs | Run IDs khác, evidence không gộp mặc định | Metadata |
| **BCI-07** | Rerun RUN-4102 attempt 2 | Attempt không overwrite attempt 1 | Storage |
| **BCI-08** | Android/iOS jobs chạy song song | Job key và platform khác, không collision filename | Storage |
| **BCI-09** | Android qaDebug và prodRelease cùng SHA | Variant khác, không nhầm output | Build |
| **BCI-10** | iOS scheme/configuration khác | Report ghi scheme/config đúng | Xcode |
| **BCI-11** | Runner JDK/Xcode khác versions | Metadata ghi toolchain và runner image | Environment |
| **BCI-12** | Simulator ID không tồn tại | Ghi INFRA_FAILED và destination đã chọn | iOS CI |
| **BCI-13** | Device locale/API khác | Device/OS/locale scope có record không nhạy cảm | Device |
| **BCI-14** | Commit hash chỉ có prefix 7 chars | Manifest dùng full hash làm key, prefix chỉ hiển thị | Audit |
| **BCI-15** | Checkout working tree bị thay trước build | Manifest cảnh báo drift hoặc process chặn | Provenance |
| **BCI-16** | Artifact name thiếu attempt | Validator phát hiện không đủ unique identity | Naming |

### 16.2. Android build, reports và instrumentation (BCI-17…BCI-32)

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **BCI-17** | `assembleQaDebug` pass | APK đúng variant có path/size/hash thực | Android |
| **BCI-18** | Unit test 242/242 pass | JUnit XML parse được, pass counts khớp | JVM test |
| **BCI-19** | Một assertion fail | Job fail, XML/log được upload best-effort | JVM/CI |
| **BCI-20** | Compile fail trước unit test | Test NOT_EXECUTED, không tạo “0 failures pass” | Gradle |
| **BCI-21** | JUnit XML bị truncate | REPORT_INVALID và gate blocked | Parser |
| **BCI-22** | XML report path đổi do tool upgrade | MISSING_EXPECTED, không fallback stale XML | Android CI |
| **BCI-23** | Hai module cùng có `TEST-X.xml` | Upload namespace module/job riêng | Storage |
| **BCI-24** | Lint fail nhưng unit pass | Lint gate FAIL và report riêng | Quality |
| **BCI-25** | Coverage job không bật | NOT_RUN, không ghi coverage 0 hoặc 100% tùy ý | Reporting |
| **BCI-26** | Instrumentation runner có emulator | Ghi API/ABI/test results/device metadata | Android device |
| **BCI-27** | Emulator boot/ADB fail | INFRA_FAILED, không đổ lỗi app assertion | Android CI |
| **BCI-28** | `prodRelease.aab` khác `qaDebug.apk` | Test/build scopes khác và hash riêng | Android release |
| **BCI-29** | R8 mapping.txt thuộc prodRelease | Không nối nhầm mapping của SHA/variant khác | Symbols |
| **BCI-30** | Native symbols ABI khác | Inventory và build ID/ABI tương ứng | Native |
| **BCI-31** | Gradle lỗi nhưng Bash `tee` chạy thành công | Job vẫn fail nhờ pipefail/exit capture | Shell |
| **BCI-32** | Instrumentation dùng synthetic NOTE-073 | Không thu ảnh/người dùng thật trong attachments | Privacy |

### 16.3. iOS XCTest, archive và symbols (BCI-33…BCI-48)

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **BCI-33** | Xcode test chạy 120/120 | Có valid `.xcresult` và status PASS | XCTest |
| **BCI-34** | Simulator không boot | 0 executed, INFRA_FAILED, log retained | iOS CI |
| **BCI-35** | XCTest có 3 assertion failures | Record 117 pass/3 fail, raw evidence preserved | XCTest |
| **BCI-36** | `.xcresult` path tồn tại từ run cũ | Job không ghi đè, dùng unique path | Filesystem |
| **BCI-37** | Bundle bị nén/download sai cấu trúc | Detect invalid result bundle | Artifact |
| **BCI-38** | XCTest result parser version đổi | Tool/schema/version recorded, không drop failures | Parser |
| **BCI-39** | XCTest test disabled/filter | Ghi skipped/discovered/executed đúng | Reporting |
| **BCI-40** | Test runner crash/timeout | Giữ partial logs, không coi test PASS | iOS CI |
| **BCI-41** | Archive build Release thành công | `.xcarchive` hash/metadata gắn đúng build | Archive |
| **BCI-42** | Archive không thể signing trong PR fork | BLOCKED_BY_SIGNING/N/A theo policy, không xin secrets | CI security |
| **BCI-43** | Export IPA theo options hợp lệ | IPA hash, export method, archive reference | Release |
| **BCI-44** | dSYM từ commit A dùng với IPA B | UUID/digest mismatch bị chặn | Symbolication |
| **BCI-45** | dSYM có nhiều architectures | Ghi các UUID/slices để khớp crash | iOS symbols |
| **BCI-46** | iOS simulator pass nhưng device chưa chạy | Device tests NOT_RUN, không claim hardware PASS | Device |
| **BCI-47** | iOS UI screenshot chứa user PII | Redaction/privacy gate FAIL, không public upload | Privacy |
| **BCI-48** | Xcode/test destination khác attempt trước | Metadata cho phép so và điều tra flaky | Environment |

### 16.4. Upload, rerun, status và aggregation (BCI-49…BCI-64)

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **BCI-49** | Build/test step fail | Upload evidence vẫn được thử, job giữ FAIL | CI |
| **BCI-50** | Runner bị force-kill | Provider status & missing evidence, không PASS | CI |
| **BCI-51** | Upload API trả quota/error | UPLOAD_FAILED, gate blocked nếu bắt buộc | Storage |
| **BCI-52** | Upload path không match gì | MISSING_EXPECTED, không coi warning là đủ | Validation |
| **BCI-53** | File upload thành công nhưng corrupt | Download/hash/parse verification fail | Integrity |
| **BCI-54** | Run B attempt 1 iOS infra fail | Không ghi `120/120 PASS` cho attempt 1 | Reporting |
| **BCI-55** | Rerun B attempt 2 iOS pass | Record success attempt 2, giữ attempt 1 | Rerun |
| **BCI-56** | Rerun only failed job | Android attempt 2 ghi NOT_RUN, composite evidence policy rõ | Rerun |
| **BCI-57** | Rerun whole workflow | Android+iOS attempt 2 có job/result riêng | Rerun |
| **BCI-58** | Retry 3 failed cases sau 120-case suite | 120 unique, 123 executions khi 3 retry 1 lần | Flaky |
| **BCI-59** | Quarantined test có ticket hết hạn | Gate yêu cầu re-review, không âm thầm pass | Governance |
| **BCI-60** | Một test report duplicate upload | Dedupe theo identity/digest, không double-count | Aggregation |
| **BCI-61** | Report XML có 0 tests dù suite expected nonempty | Coverage invalid/blocked | Parser |
| **BCI-62** | Attempt A và B cùng artifact filename | Namespace giữ files riêng, không overwrite | Storage |
| **BCI-63** | Job bị skipped vì dependency fail | NOT_RUN/SKIPPED_BY_CI có lý do, không PASS | CI |
| **BCI-64** | CI tự đánh xanh do `continue-on-error` | Aggregator phát hiện required check FAIL | Gate |

### 16.5. Security, retention, provenance, release decisions (BCI-65…BCI-80)

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **BCI-65** | Build log chứa fake bearer marker | Redaction test pass, không upload actual credential | Security |
| **BCI-66** | PR fork cố đọc signing secrets | Runner/job không có quyền secrets production | CI security |
| **BCI-67** | Artifact digest bị thay sau upload | Validation fail, release blocked | Integrity |
| **BCI-68** | Manifest và binary cùng bị sửa | Trust boundary/attestation audit phát hiện hoặc residual gap ghi rõ | Provenance |
| **BCI-69** | Release job rebuild H2 thay H1 đã test | Ghi distinct binary và test scope, không giả tương đương | Release |
| **BCI-70** | PR A hoàn tất sau PR B | Không publish/đổi approved pointer về SHA A | Race/release |
| **BCI-71** | Artifact URL hết hạn | Logical ID/hash còn trong audit nếu retention policy yêu cầu | Storage |
| **BCI-72** | dSYM/mapping bị purge trước hết support | Retention audit phát hiện policy violation | Support |
| **BCI-73** | Report screenshot có ảnh thật | Restricted/remediated, không public artifact | Privacy |
| **BCI-74** | Scanner/SBOM step unavailable | UNKNOWN/BLOCKED, không “0 findings” | Security gate |
| **BCI-75** | Artifact `.p12`/keystore vô tình nằm trong upload glob | Allowlist/scrub gate chặn upload | Secret safety |
| **BCI-76** | Kho lưu artifact thiếu IAM phân quyền | Security approval fail | Access control |
| **BCI-77** | 25 synthetic bundles × 200 MiB | Tính 5,000 MiB ≈ 4.88 GiB, không coi đo thực | Capacity |
| **BCI-78** | Một commit chỉ có debug tests mà phát hành release | Gate ghi release evidence gap | Release |
| **BCI-79** | Incident cần biết exact released artifact | Có approved SHA, run/attempt, file hash và signing record | Audit |
| **BCI-80** | Hai commits A/B và B rerun theo fixture | Báo cáo không trộn commit/attempt/platform, nêu missing coverage | End-to-end |

### 16.6. Chạy ma trận thế nào?

Không cần chạy đồng thời cả 80 cases cho mọi PR. Cách phân tầng:

1. **Unit/contract nhanh:** schema validation, SHA/job/attempt selection, test result parser, flaky/retry counts, status mapping.
2. **Integration CI:** 1 job pass, 1 job fail, missing artifact path, upload fail, cancel, rerun, event PR merge.
3. **Android/iOS project job:** Gradle/Xcode actual output files, instrumentation/device metadata, dSYM mapping.
4. **Security drill:** fake bearer redaction, fork PR no secrets, artifact tamper/digest mismatch, restricted download.
5. **Release dry run:** chọn exact tested SHA, đủ evidence theo policy, promotion bằng immutable binary digest.

Một test `BCI-53` về file corrupt không cần cố làm hỏng production bucket; tạo artifact giả trong **test storage** và kiểm validator. Tương tự test `BCI-66` dùng sandbox permission/IAM assertions, không exfiltrate secret thật.

## 17. Bài thực hành tổng hợp: chứng minh commit B sẵn sàng review

### 17.1. Đề bài và quy tắc

Bạn nhận vai trò reviewer của ứng dụng **Nhật ký hiện trường**. Có **hai commits A/B**, một lần chạy A và hai attempts của B. Mã nguồn, số tests, IDs đều **synthetic**; không chạy CLI thật trong bài.

```text
Commit A (40-character synthetic SHA):
  aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  RUN-4101 / attempt 1
  Android qaDebug: 240 passed / 240 executed
  iOS simulator: 117 passed, 3 failed / 120 executed

Commit B (40-character synthetic SHA):
  bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  RUN-4102 / attempt 1
  Android qaDebug: 242 passed / 242 executed
  iOS simulator: simulator boot error, 0 tests executed

Commit B rerun:
  RUN-4102 / attempt 2
  iOS simulator: 120 passed / 120 executed
  Android: distinguish rerun-whole vs rerun-failed-only

Example retention footprint:
  APK 28 MiB + AAB 22 MiB + xcresult 146 MiB
  + logs 4 MiB = 200 MiB for a hypothetical evidence bundle.
```

**Hai nhánh rerun-whole và rerun-failed-only không xảy ra đồng thời trong cùng một giả định**. Ở từng bài giải, phải chọn **một** nhánh, không tự gán Android attempt 2 PASS nếu job thực tế không chạy. Không có dSYM/IPA hay instrumentation results được cung cấp, vì vậy **không được suy họ đã được kiểm**.

### 17.2. Nhiệm vụ A — xác định người kiểm đang hỏi commit nào

Kỹ sư mở link `mobile-verify/latest` và thấy dấu xanh. Hãy trả lời:

1. Tại sao link này chưa đủ chứng minh commit B?
2. Cần những field nào để truy ra đúng execution?
3. Nếu PR synthetic merge SHA khác B, trường `testedSha` lấy ở đâu?
4. Artifact names nào tránh collision khi có rerun?

**Tự đối chiếu:**

- Không dùng `latest` làm primary key.
- Kiểm `repository + full testedSha + workflow + runId + runAttempt + job + platform/variant`.
- Lấy tested SHA **sau checkout**; lưu PR head/source và base SHA riêng.
- Dùng immutable artifact IDs, tên chứa run/attempt, checksum. Nếu provider tạo artifact version mới, lưu provider ID.

### 17.3. Nhiệm vụ B — đánh giá kết quả commit A

Giả định A có Android 240/240 pass và iOS 117 pass/3 fail.

| Kiểm | Kết luận |
|---|---|
| Android unit tests | PASS trong scope đã chạy |
| iOS XCTest | FAIL vì 3 assertion failures |
| Tổng CI required checks | FAIL nếu iOS simulator là required |
| Android instrumentation/device | UNKNOWN/NOT_RUN nếu chưa cung cấp |
| Release IPA signed | UNKNOWN/NOT_RUN nếu chưa có evidence |

**Giải thích:** đừng cộng Android + iOS thành “357/360 pass nên release được”. Một **required failing test** không tự biến thành cảnh báo nhẹ khi aggregate percentages cao. Android unit pass không bù iOS fail.

### 17.4. Nhiệm vụ C — đánh giá B attempt 1

Giả định Android chạy 242/242 pass, nhưng iOS simulator không khởi tạo được nên **0 tests executed**.

```text
Correct:
  android: PASSED
  ios job: INFRA_FAILED
  ios test execution: NOT_EXECUTED
  ios result report: MISSING/PARTIAL with reason
  required gate: BLOCKED or FAIL according policy

Incorrect:
  android: PASSED
  ios: PASSED (0 failures)
  release: PASS
```

**Tự đối chiếu:** một lỗi runner không chứng minh app iOS có bug, cũng không chứng minh app đúng. Log xcodebuild và simulator metadata là bằng chứng cần thu. Nếu upload fail, ghi thêm `UPLOAD_FAILED`.

### 17.5. Nhiệm vụ D — B attempt 2: rerun chỉ job iOS

Giả định provider chỉ rerun job bị lỗi:

| Evidence | Commit | Attempt | Đánh giá |
|---|---|---|---|
| Android QA unit | B | 1 | 242/242 PASS |
| iOS Simulator XCTest | B | 1 | INFRA_FAILED, 0 executed |
| iOS Simulator XCTest | B | 2 | 120/120 PASS |
| Android QA unit | B | 2 | **NOT_RUN** |

**Câu hỏi:** có được coi B đạt required Android+iOS checks không?

**Tự đối chiếu:** nếu release policy cho phép **kết hợp evidence cùng tested SHA nhưng khác attempts**, có thể tổng hợp Android B/1 + iOS B/2 **kèm dấu vết iOS B/1 infra failure** và nêu policy. Nếu policy yêu cầu **tất cả required checks cùng attempt**, B/2 vẫn thiếu Android và cần rerun appropriate job/whole workflow. Không có một câu trả lời “luôn được” áp dụng mọi team.

### 17.6. Nhiệm vụ E — B attempt 2: rerun toàn workflow

Giả định **nhánh riêng**, cả Android và iOS đều được chạy lại ở B/2:

```text
RUN-4102 / attempt 2:
  Android QA: 242/242 PASSED, reports/artifact present.
  iOS simulator: 120/120 PASSED, xcresult present.
  Android instrumentation: NOT_RUN unless otherwise recorded.
  iOS real-device: NOT_RUN unless otherwise recorded.
  ProdRelease AAB / signed IPA: separate evidence requirements.
```

Nếu cả hai required checks của **QA gate** pass và upload/report valid, `qaGate=PASS` có thể hợp lý. Nhưng **store release gate** có thể tiếp tục `BLOCKED` nếu signed release, security scan, device smoke hoặc review còn thiếu. Phân biệt `QA gate` và `Release gate` theo tên.

### 17.7. Nhiệm vụ F — Artifact từ commit A đến muộn

Giả định:

```text
10:00 commit A -> RUN-4101 starts.
10:02 commit B -> RUN-4102 starts.
10:06 RUN-4102 attempt 2 completes.
10:10 RUN-4101 attempt 1 uploads Android APK.
```

**Tự đối chiếu:** artifact A vẫn có thể được lưu theo đúng SHA/attempt, nhưng **không được ghi đè “latest approved B” bằng A**. Mọi bước promotion phải kiểm selected SHA và digest against approved reference, không so timestamp upload.

### 17.8. Nhiệm vụ G — tính dung lượng giữ evidence

Dùng giả định một bundle đầy đủ có bốn nhóm:

\[
28+22+146+4=200\ \text{MiB}.
\]

Nếu **25 commits**, mỗi commit **đúng một** bundle như trên, không có reruns:

\[
25\times200=5{,}000\ \text{MiB}
\approx4.88\ \text{GiB}.
\]

Nếu chỉ **10 commits** nhưng có **hai bundle hoàn chỉnh cho mỗi commit**:

\[
10\times2\times200=4{,}000\ \text{MiB}
\approx3.91\ \text{GiB}.
\]

**Không cộng hai phép tính trên thành một scenario**: đó là hai giả định độc lập. Không tính dung lượng các bundle chưa tạo vì job fail/cancelled. Trong thực tế, archives, dSYM, emulator video và cache làm footprint thay đổi; đo bằng CI storage metrics.

### 17.9. Nhiệm vụ H — QA đã pass nhưng build release khác

Giả sử:

```text
Commit B QA APK SHA-256 = H_QA
Commit B ProdRelease AAB SHA-256 = H_PROD
H_QA != H_PROD (different bytes/variant)
Required release smoke for H_PROD = NOT_RUN
```

**Tự đối chiếu:** các QA tests **không trực tiếp chứng minh** H_PROD đã được kiểm runtime. Cần release artifact identity, relevant tests/review và signing/distribution policy. Cùng source SHA không làm binary H_QA = H_PROD.

### 17.10. Nhiệm vụ I — mất file report nhưng logs vẫn còn

Giả định iOS attempt 2 `xcodebuild` trả 0 và logs ghi 120 tests, nhưng artifact upload của `.xcresult` bị lỗi.

**Tự đối chiếu:**

- `testProcessExit=0` là một tín hiệu.
- `reportArtifactStatus=UPLOAD_FAILED` là một lỗi evidence.
- Nếu policy bắt buộc `.xcresult` parseable cho QA gate thì **BLOCKED/NEEDS_REVIEW**, không `PASSED_WITH_FULL_EVIDENCE`.
- Retry upload hoặc rerun có kiểm soát, ghi attempt mới nếu CI rerun; giữ provider log output phù hợp.
- Không tự điền giả `rawResultDigest` hay tạo empty file để gate xanh.

### 17.11. Nhiệm vụ J — giả định screenshot có thông tin nhạy cảm

Giả sử một UI test screenshot chứa email/ảnh người dùng thật và upload lên artifact đọc được bởi mọi người trong repo công khai.

**Tự đối chiếu:** đó là **privacy/security incident cần xử lý riêng**, không chỉ là QA attachment. Hạn chế phân phối/quyền, rà truy cập và retention, loại dữ liệu thật khỏi test fixtures, scrubber/anonymization trước upload, review nghĩa vụ thông báo/xóa theo policy. Không in ảnh hoặc token vào báo cáo của bài.

### 17.12. Bảng kết quả tổng hợp

| Nhánh | Điều có thể kết luận | Điều không được suy |
|---|---|---|
| A | Android unit pass, iOS XCTest fail | App cả hai nền tảng đều đạt |
| B attempt 1 | Android pass, iOS infra unavailable | iOS behavior pass hoặc fail |
| B attempt 2 (iOS-only) | iOS pass ở attempt 2 | Android attempt 2 đã chạy |
| B attempt 2 (whole rerun) | Cả hai QA checks pass nếu reports valid | ProdRelease binary đã được kiểm |
| A upload muộn | A artifact vẫn đúng A provenance | A là latest-approved B |
| 25 bundles × 200 MiB | 5,000 MiB ≈ 4.88 GiB synthetic | Đây là bill/storage đo được |
| QA APK vs AAB | Hai binaries có identity khác | QA test trực tiếp áp vào AAB |
| Report upload fail | Evidence chưa đầy đủ | Test logic fail hoặc pass chắc chắn |
| Private screenshot | Có rủi ro data exposure | Có thể công khai vì file nằm trong CI |

### 17.13. Phiếu bàn giao cho reviewer

```text
EVIDENCE REVIEW: <unique review ID>
Repository: [...]
Source commit: <full sha>
Tested revision: <full sha>
PR/merge context: [...]
CI provider + workflow: [...]
Run ID / run attempt / job: [...]
Platform / variant / scheme / destination: [...]
Toolchain + runner image: [...]

Build:
  command and exit code: [...]
  resulting binary type/version/hash: [...]
  signed/test/release scope: [...]

Tests:
  discovered/executed/passed/failed/skipped/retried: [...]
  original failures and rerun references: [...]
  report parser/tool versions: [...]
  raw JUnit/xcresult IDs/digests: [...]
  relevant test matrix missing: [...]

Evidence:
  artifact storage ID + expiry: [...]
  redacted logs / partial logs: [...]
  upload status: [...]
  download/hash verification: [...]
  symbols/coverage/security reports: [...]

Decision:
  QA_GATE: PASS / FAIL / BLOCKED / NEEDS_REVIEW
  RELEASE_GATE: PASS / FAIL / BLOCKED / NEEDS_REVIEW
  deviations/quarantine: <ticket + owner + expiry>
  reviewer: [...]
  residual risks: [...]
```

Trong bài, không điền PASS mặc định vào template. Chỉ dùng nhãn giả đã nêu và đánh `NOT_RUN` với những tầng không có evidence. Nếu một file test report được tìm thấy nhưng chưa xác minh parser/hash, trạng thái phải phản ánh **chưa kiểm**, không nói “đã lưu đầy đủ”.

## 18. Checklist triển khai và kiểm duyệt mỗi commit

### 18.1. Trước khi chạy job

- [ ] CI event và source/PR context được nhận diện đúng (push, pull request, merge queue).
- [ ] Checkout strategy được ghi, tested SHA lấy **sau checkout**.
- [ ] Full SHA + repository ID có trong metadata, không dùng branch/tag mutable làm key chính.
- [ ] Run ID, run attempt, job và matrix axis là một phần unique execution identity.
- [ ] Android flavor/build type và iOS scheme/configuration/destination được khai báo rõ.
- [ ] Runner image, Xcode/JDK/Gradle/toolchain versions được ghi theo allowlist.
- [ ] Workspace/report paths unique cho run/attempt và không chứa stale reports.
- [ ] Test fixtures là synthetic; không chạy trên production accounts/photos/notes.
- [ ] PR job không có release signing/production publish credentials.
- [ ] Expected output paths có contract, nếu tool version đổi phải review producer–consumer.

### 18.2. Trong Android job

- [ ] Gradle wrapper và tasks được dùng đúng variant.
- [ ] Build APK/AAB output ghi exact variant/digest.
- [ ] Unit test JUnit XML/HTML từ đúng `test…UnitTest` task có thể parse.
- [ ] Test counts xác định discovered/executed/pass/fail/skipped theo khả năng reporter.
- [ ] Lint/coverage/static analysis status và config/baseline được ghi riêng.
- [ ] Instrumentation nếu chạy ghi API/ABI/device model/test data.
- [ ] Gradle log được scrub, còn exit code đúng sau `tee`.
- [ ] Compile failure không bị hiểu thành `0 tests pass`.
- [ ] `mapping.txt`/native symbols thuộc **đúng release artifact** nếu có.
- [ ] Debug APK test khác ProdRelease AAB được phân biệt trong report.

### 18.3. Trong iOS job

- [ ] Workspace/project, scheme, configuration, test plan được xác minh.
- [ ] Simulator được cài và destination/UDID/version được ghi.
- [ ] `xcodebuild test` tạo unique `.xcresult` khi phase test thật sự bắt đầu.
- [ ] `.xcresult` valid, parser/tool version được ghi.
- [ ] Unit/UI tests/disabled/retries có outcome riêng, không bỏ original failures.
- [ ] `xcodebuild.log` đã scrub và giữ đúng exit status.
- [ ] Archive/IPA nếu có có metadata/digest, không đồng nhất với simulator build.
- [ ] dSYM UUID khớp archive/release binary; archive evidence có đúng scope.
- [ ] iOS test trên device thật (nếu policy yêu cầu) được báo riêng.
- [ ] Không tải full DerivedData hoặc Xcode signing credentials chỉ vì tiện debug.

### 18.4. Thu thập khi job fail/cancel

- [ ] Metadata được tạo trước compile/test khi khả thi.
- [ ] Upload evidence step chạy **best-effort khi test fail** theo provider semantics.
- [ ] Exit code của test/build không bị `continue-on-error`/`|| true` che.
- [ ] Nếu runner crash/timeout và upload không chạy, provider metadata ghi rõ gap.
- [ ] Missing report/file được phân biệt expected vs N/A do stage chưa chạy.
- [ ] Upload request có completion confirmation, không chỉ started event.
- [ ] Artifact names không overwrite giữa attempts/jobs/matrix/commits.
- [ ] Logs không chứa secrets/PII; attachments có quyền/retention phù hợp.
- [ ] Artifact corrupt/truncated được đánh `INVALID`, không dùng làm report đầy đủ.
- [ ] Dashboard hiện `NOT_RUN`/`INFRA_FAILED`/`CANCELLED` đúng sự kiện.

### 18.5. Tổng hợp, rerun và flaky

- [ ] Aggregator chỉ dùng expected evidence cùng **full tested SHA**.
- [ ] Rerun giữ run attempt cũ và report original failure.
- [ ] Rerun-only-failed-job không tạo giả kết quả cho jobs không được chạy lại.
- [ ] Chính sách composite evidence across attempts được ghi rõ nếu cho phép.
- [ ] Test-level retries không làm tăng unique test case count.
- [ ] Quarantined tests có ticket/owner/expiry, không mặc định coi là PASS.
- [ ] Test parser health và expected suite coverage nằm trong gate.
- [ ] CI required checks phân biệt QA/test gate với release/store gate.
- [ ] Một CI status xanh không thay thế integrity verification của binary.
- [ ] Commit A hoàn tất muộn không được thay đổi quyết định approved SHA của B.

### 18.6. Storage, security và release

- [ ] Các artifact cần giữ có SHA-256 digest và file size thật.
- [ ] Upload/download verification theo mức rủi ro và release policy.
- [ ] Kho lưu có IAM, immutable identities, retention và audit access.
- [ ] Short-term logs/screenshots và long-term signed binaries/dSYM được lưu theo policy khác nhau.
- [ ] Một link `latest` chỉ dẫn hướng; reviewer dùng immutable ID/digest.
- [ ] Artifact promotion tham chiếu **exact approved binary digest**, không mù quáng rebuild.
- [ ] SBOM/provenance/security scans nếu required có status và coverage rõ.
- [ ] Không upload keystores, `.p12`, private keys, CI tokens hoặc user photos.
- [ ] Store-upload/signing jobs tách khỏi untrusted PR context.
- [ ] Test logs/screenshots có synthetic data, quyền truy cập thích hợp.
- [ ] Expiry/backup/legal hold khi áp dụng được ghi với owner.
- [ ] Trước publish, xác minh artifact downloaded khớp approved identity/signature.

### 18.7. Checklist cho người duyệt PR hoặc release

Khi nhìn một kết quả `PASS`, reviewer có thể tự hỏi:

1. Tôi đang xem **tested SHA nào**, và nó có tương đương với commit chuẩn bị merge/release không?
2. Workflow này build/test **binary/variant nào** và trên OS/device nào?
3. Unit, integration, UI, device và security checks nào thật sự đã chạy?
4. Có test nào failed ở attempt trước nhưng được rerun sau đó không?
5. Có `NOT_EXECUTED`/`INFRA_FAILED`/missing report nào đang bị ẩn dưới tổng số pass?
6. Artifact ID/hash còn truy cập được và retention đủ để điều tra sau phát hành không?
7. Có secrets/PII trong logs/attachments hay không?
8. Bản ký/phát hành có đúng bytes được review/test hay cần evidence khác?

Nếu một câu quan trọng chưa trả lời, quyết định nên là **cần bổ sung evidence**, không “đoán là đã test”.

## 19. Những sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ đặt tên artifact `latest.apk` | File cũ có thể bị ghi đè, không truy nguồn | Full SHA/run/attempt/job/variant + digest |
| Dùng branch name thay tested SHA | Trộn các commits khi branch di chuyển | SHA lấy từ actual checkout |
| Gọi PR head SHA là merge-tested SHA | Report gắn nhầm nguồn | Lưu source/base/tested riêng |
| Upload only-on-success | Không có log khi test fail | Best-effort always upload + đúng exit code |
| Log Gradle qua `tee` nhưng không giữ exit code | CI có thể xanh khi Gradle fail | `pipefail`/exit capture đúng shell |
| Không phân biệt test 0 executed | Simulator lỗi nhưng dashboard “0 failures” | Infra failed / NOT_EXECUTED |
| Rerun ghi đè attempt 1 | Mất flaky/infra history | Immutable attempt identity |
| Counts cộng retry execution vào unique | Test coverage bị thổi phồng | Unique vs execution-level metrics |
| Chỉ giữ HTML mà bỏ XML/xcresult | Khó parse/triage/automate | Cả raw và machine-readable report |
| Upload toàn DerivedData | Tốn tiền, leak intermediates | Select outputs/attachments cần thiết |
| Giữ dSYM mapping sai version | Crash symbolication sai | Verify UUID/artifact digest |
| QA APK pass → coi release AAB đã test | Không kiểm minify/signing/feature flags | Separate release evidence/smoke |
| Copy artifact từ CI cũ | Release có thể sai commit | Promotion guarded by SHA/digest |
| Log toàn headers/env | Rò token/secret/PII | Allowlist, synthetic data, redaction |
| Dùng 14-day artifact link như audit vĩnh viễn | Không tra sau retention | Long-term release vault metadata |
| Scanner unavailable → 0 vulnerabilities | False “green” security gate | Report UNAVAILABLE/BLOCKED |
| Checksum nhưng manifest cũng editable bởi attacker | Không bảo vệ provenance | Trustworthy CI/attestation/immutable metadata |
| Chỉ một test report của simulator | Thiếu device/OS coverage | Matrix/real-device scope documented |

### 19.1. Vì sao một hệ thống quá nhiều artifacts cũng có thể kém tin cậy?

Nếu CI tải lên cả repository, caches, DerivedData và hàng trăm logs không có manifest:

- Kỹ sư không biết file nào thực sự quan trọng.
- Storage costs/retention tăng mạnh.
- Secrets hoặc PII dễ lọt vào archive.
- Dễ nhầm report cũ với kết quả mới.
- Quá trình download/parse chậm, mất tin tưởng vào dashboard.

**Thu thập “đủ” khác với “thu tất cả”.** Mỗi artifact phải có mục đích, producer, identity, privacy classification, checksum và retention. Cái thiếu phải hiện rõ; cái không cần không nên upload.

### 19.2. Tại sao artifact retention nên đi cùng hỗ trợ sự cố sau phát hành?

Một crash trên Android version đã phát hành sáu tháng trước có thể cần `mapping.txt` và native symbols **của chính binary đó**. Một crash iOS cần đúng dSYM UUID. Nếu chỉ giữ raw logs 14 ngày và không giữ release symbols/provenance ở kho dài hạn, team có thể không xác định được stack traces. Ngược lại, không phải mọi screenshot synthetic cần giữ sáu tháng. Thiết kế retention theo **giá trị điều tra và mức nhạy cảm**, không chỉ quota mặc định của nhà cung cấp CI.

## 20. Đối chiếu khi dùng Flutter, React Native hoặc Kotlin Multiplatform

### 20.1. Một commit có thể tạo nhiều artifacts thuộc các hệ sinh thái

Với ứng dụng đa nền tảng:

```text
One tested Git revision
  -> Flutter/Dart test outputs, pubspec.lock
  -> React Native JS/TypeScript test outputs, package lock
  -> Kotlin Multiplatform shared tests/Gradle dependencies
  -> Android native APK/AAB + Gradle/JUnit/instrumentation
  -> iOS native .xcresult/.xcarchive/IPA + Xcode
```

Một JavaScript/Dart shared unit test pass **không thay** kiểm Android permission/manifest, camera, network offline WorkManager hoặc iOS Keychain/background URLSession. CI manifest nên có **framework/shared tests** cùng **native platform builds**, artifact identities được tách rõ.

### 20.2. Bảng đối chiếu evidence

| Hệ | Framework/shared evidence | Native evidence vẫn phải thu |
|---|---|---|
| Flutter | `flutter test`, coverage, Dart/pub lock/Flutter SDK | Gradle Android APK/AAB, Xcode iOS xcresult/archive |
| React Native | Jest/JS test results, npm/yarn/pnpm lock, Metro build metadata | Android Gradle/Android instrumentation, Xcode XCTest |
| Kotlin Multiplatform | Common/unit tests và target-specific Gradle tasks | Android variants, iOS framework/archive/test destination |
| Native Android/iOS | Kotlin JVM/JUnit và Swift XCTest | Cả build artifact, device/OS, logs, signing/symbols |

Không gọi framework name là bảo đảm về reproducibility hoặc security. Plugin native có thể kéo SDK/permissions, sửa build scripts hoặc thay binary. Khi một plugin cập nhật, report phải cho biết **cả hai platform artifacts** có được tạo/test sau cùng revision hay không.

### 20.3. Phát hành hai store có thể lệch thời điểm

Một commit có thể sinh Android version 2.4.0 và iOS version 2.4.0, nhưng hai store review/rollout khác thời gian; iOS có thể quay về bản trước vì lỗi signing. Cần lưu:

- Store/app ID, version/build number, upload receipt.
- Exact artifact digest đã gửi tới từng store.
- Tested SHA và approver phù hợp từng platform.
- QA/status của build distributed thực và symbols tương ứng.
- Các device/OS versions được hỗ trợ và known limitations.

Không nói “commit B đã phát hành trên cả Android/iOS” chỉ vì một CI run xanh và Android AAB đã upload; đó là **hai quyết định phát hành độc lập**.

## 21. Câu hỏi tự kiểm tra

1. Vì sao tên file `latest.apk` không đủ xác định nguồn của binary?
2. Branch `main` và một full Git commit SHA khác nhau thế nào?
3. Vì sao `sourceSha` và `testedSha` có thể khác nhau ở PR?
4. Trong GitHub Actions `pull_request`, vì sao `GITHUB_SHA` không nhất thiết bằng HEAD SHA của tác giả?
5. Tại sao phải ghi `runId` và `runAttempt` ngoài commit SHA?
6. Một job Android `qaDebug` và `prodRelease` trên cùng SHA có thể tạo binary giống nhau không; cần kiểm gì?
7. Nếu hai jobs cùng upload `results.xml`, làm sao tránh mất kết quả?
8. Manifest tối thiểu phải ghi những trường nào để truy lại một JUnit report?
9. SHA-256 của artifact chứng minh điều gì và không chứng minh điều gì?
10. Vì sao promotion phải dùng approved binary digest thay vì tải file “mới nhất”?
11. Android JVM unit test có nghĩa APK đã chạy trên thiết bị Android không?
12. Gradle task `testQaDebugUnitTest` khác `connectedQaDebugAndroidTest` thế nào?
13. Android App Bundle `.aab` khác APK và split APK về kiểm thử như thế nào?
14. Vì sao phải lưu đúng R8 mapping/native symbols cho build release?
15. Khi Gradle compile fail và không có JUnit XML, kết quả test phải ghi gì?
16. Vì sao `0 failures` không tự tương đương `tests passed`?
17. Mẫu Bash ghi log qua `tee` cần điều gì để không mất Gradle exit code?
18. `.xcresult`, `.xcarchive` và `.ipa` khác nhau thế nào?
19. Vì sao `-resultBundlePath` nên unique/chưa tồn tại trước test?
20. Khi simulator boot fail nhưng Xcode không báo assertion failed, nên ghi status nào?
21. Một `.xcresult` upload thiếu files/metadata có thể làm parser lỗi ra sao?
22. Vì sao Xcode/toolchain version nên được lưu với test report?
23. Dùng dSYM từ cùng tên app nhưng UUID khác có an toàn không?
24. iOS simulator pass có chứng minh camera/background work trên iPhone thật pass không?
25. `if: always()` giúp gì và vì sao không cam kết thu được log khi runner bị force-kill?
26. Vì sao không nên dùng `continue-on-error: true` cho toàn bộ required tests?
27. `if-no-files-found: warn` có thể gây “green” giả khi report bắt buộc thiếu thế nào?
28. Điều gì phải phân biệt khi job `FAILED`, `INFRA_FAILED`, `CANCELLED` hoặc `NOT_EXECUTED`?
29. Rerun only failed job khác rerun whole workflow thế nào?
30. Commit B attempt 1 iOS 0 executed có được coi là PASS vì không có failing assertion không?
31. B attempt 2 chỉ có iOS 120/120 thì Android attempt 2 có được ghi 242/242 không?
32. Nếu QA policy cho phép kết hợp checks cùng SHA khác attempts, cần giữ evidence nào?
33. Vì sao phải giữ original failed test khi retry cuối cùng đã pass?
34. 120 unique tests, 3 tests retry một lần: tổng executions là bao nhiêu theo fixture?
35. Vì sao một commit A hoàn tất upload sau commit B không được đổi approved build?
36. Khi một APK bị thay sau upload, kiểm tra digest trước/sau giúp gì?
37. Nếu attacker sửa được cả artifact và manifest, cần trust control nào thêm ngoài checksum?
38. Vì sao PR fork không nên chạy với signing/publishing secrets?
39. Những loại dữ liệu nào trong `xcodebuild.log`, screenshots hoặc crash reports cần redact?
40. Một `retention-days: 14` có tự đáp ứng nhu cầu lưu dSYM/mapping trong toàn bộ vòng đời release không?
41. Với bundle 200 MiB/commit và 25 commits, footprint synthetic xấp xỉ bao nhiêu GiB?
42. Vì sao không nên cộng kết quả test của Android và iOS thành một tỉ lệ coverage không phân tầng?
43. QA APK H_QA pass có chứng minh ProdRelease AAB H_PROD đã được kiểm runtime không?
44. Nếu iOS `.xcresult` không upload được dù lệnh test exit 0, release gate nên ghi thế nào?
45. Một reviewer cần những bằng chứng nào để nói: “Đây đúng là artifact đã test và đã được chấp thuận cho phiên bản phát hành này”?

## 22. Kết luận: mỗi commit cần một chuỗi bằng chứng có thể truy ngược

Thu artifact, log và kết quả kiểm thử **cho từng commit** không có nghĩa chỉ tải lên thật nhiều file. Quy trình vững chắc bảo đảm **các mối liên kết**:

```text
SOURCE IDENTITY:
  full tested SHA + source/base SHA context
          |
          v
EXECUTION IDENTITY:
  workflow + run ID + attempt + job/matrix
          |
          v
BUILD/TEST CONTEXT:
  Android variant or iOS scheme/destination + toolchain
          |
          v
OUTPUT EVIDENCE:
  APK/AAB/xcresult/archive/IPA + logs/reports/symbols
  + file digests + upload/parse status
          |
          v
EVALUATION:
  pass / fail / infra failed / not run / quarantined
          |
          v
RELEASE DECISION:
  exact approved SHA + binary digest + reviewer
  + required coverage + retention and privacy controls
```

Trong ví dụ **Nhật ký hiện trường**, commit A có Android unit pass nhưng iOS có 3 tests fail, nên không đạt required QA gate nếu iOS là bắt buộc. Commit B attempt 1 không có iOS test result vì simulator không khởi tạo; đó là **INFRA_FAILED/NOT_EXECUTED**, không phải PASS. B attempt 2 có 120/120 iOS pass, nhưng **không được gán Android pass của attempt 2 nếu Android không rerun**. Artifact A upload muộn không được thay approved SHA B. Các con số 200 MiB, 4.88 GiB hay 120/120 đều là **fixture học thuật**, không phải phép đo hoặc build được tạo trong bài.

Với **Android**, lưu đúng Gradle task/variant, JUnit XML, lint, APK/AAB, mapping/native symbols và environment metadata. Với **iOS**, lưu đúng `xcodebuild` result bundle `.xcresult`, archive/IPA/dSYM khi có, test destination và Xcode version. Với framework **đa nền tảng**, còn phải ghép shared-language tests với các native artifacts riêng. Ở cả hai, upload khi lỗi phải là **best-effort** nhưng vẫn giữ failure exit code, retention phải đi cùng security/privacy, và bản phát hành phải tham chiếu **artifact bytes đã được duyệt** thay vì một link có thể đổi.

**Thông điệp cuối:** một pipeline CI/CD đáng tin có khả năng trả lời nhanh, có bằng chứng và không suy đoán: **“Chính xác commit nào, lần chạy nào, cấu hình nào đã tạo file này; test nào thực sự chạy; log và report nào chứng minh kết quả; còn thiếu gì; và binary nào được phép phát hành?”**










