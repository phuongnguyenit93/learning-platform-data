# Cấp bí mật ký qua môi trường CI và giới hạn quyền truy cập

Ứng dụng **Notes Offline** được phát triển bằng Kotlin và Jetpack Compose, dùng ViewModel/Flow cho màn hình, Room để lưu dữ liệu, WorkManager để đồng bộ khi offline và được phát hành bằng Android App Bundle (**AAB**) lên Google Play. Pipeline CI chạy lint, unit tests, instrumentation tests và dựng bản release. Nhóm có một tệp `upload-keystore.jks` và mật khẩu ký. Nếu đặt chúng trực tiếp vào `build.gradle.kts` hoặc commit lên Git, chỉ một pull request hoặc một dòng in môi trường build cũng có thể làm lộ quyền phát hành bản cập nhật ứng dụng.

Bài **“Cấp bí mật ký qua môi trường CI và giới hạn quyền truy cập”** trong chương **Tích hợp liên tục** giải quyết một câu hỏi cụ thể: **làm thế nào để CI ký đúng artifact, chỉ khi đã được cho phép, mà developer/PR/thư viện chưa tin cậy không có quyền đọc khóa?**

Không phải mọi pipeline đều nên giữ khóa. Quy tắc nền tảng:

- **PR / CI kiểm thử:** compile, lint, test, dựng debug hoặc artifact không dùng khóa production; không nhận bí mật ký.
- **Release / CI tin cậy:** chỉ chạy trên ref được cho phép, sau các phép kiểm và phê duyệt; lấy khóa **tạm thời** qua secret manager/environment; ký; xác minh; xóa bản sao tạm; giữ audit trail.
- **Google Play:** với Play App Signing, Google quản lý **app signing key** dùng ký APK đưa tới thiết bị, còn CI thường chỉ cần **upload key** để ký AAB đưa lên Play.
- **Quyền phát hành:** khác quyền lấy secrets và khác quyền build. Build thành công không đồng nghĩa được tự động upload/publish lên production track.

> **Bất biến bảo mật:** Một commit/PR chưa đáng tin không được đọc hoặc làm rò **upload keystore**, mật khẩu hoặc tài khoản xuất bản. Secret được cấp cho đúng job, đúng mục đích, đúng thời điểm và được loại bỏ khỏi runner sau khi dùng. Nếu secret không có hoặc sai, release **fail closed**, không chuyển sang debug key và không xuất artifact được dán nhãn “release đã ký”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **debug signing**, **upload key**, **app signing key**, **certificate** và quyền Play Console/Play Developer API.
2. Giải thích tại sao AAB upload lên Google Play phải được ký và Google Play có thể ký lại APK bằng app signing key.
3. Xác định những giá trị thật sự cần bảo vệ: keystore binary, store password, key password, credential phát hành, token tạm.
4. Hiểu `Base64` chỉ là encoding, **không mã hóa và không phải secret manager**.
5. Thiết kế trust boundary giữa PR/fork, branch main, tag release, protected environment, CI runner và Google Play.
6. Cấu hình **GitHub Actions environments**, environment secrets, allowed refs và reviewer approvals theo tính năng gói GitHub thực tế.
7. Phân biệt repository/organization/environment secrets và scope người có thể dùng chúng.
8. Giảm quyền `GITHUB_TOKEN` bằng `permissions: contents: read` ở job chỉ build/test.
9. Tránh cấp secrets cho `pull_request` hoặc `pull_request_target` có checkout mã chưa tin cậy.
10. Đặt yêu cầu CODEOWNERS/branch protection cho workflow, Gradle scripts, build logic và release pipeline.
11. Nạp keystore từ môi trường CI bằng file tạm ngoài source tree, hạn chế quyền tệp và cleanup.
12. Khai báo `signingConfigs` trong `build.gradle.kts` bằng environment variables/Gradle Providers thay vì hardcode mật khẩu.
13. Kiểm tra đủ bốn cấu phần keystore trước khi chạy `bundleRelease` và fail rõ ràng khi thiếu.
14. Biết `assembleRelease`, `bundleRelease`, `apksigner` và `jarsigner` áp dụng cho artifact nào.
15. Hiểu vì sao che password bằng log masking **không** đủ chống secret exfiltration.
16. Hạn chế nguy cơ leak qua shell history, command-line arguments, debug `set -x`, Gradle logs/build scans, artifact uploads/caches.
17. Phân biệt việc lưu secret lâu dài trong CI với việc dùng **OIDC** để nhận credential cloud ngắn hạn.
18. Thiết kế cloud secret manager/KMS theo trust policy hẹp, không cấp quyền mọi secrets hay mọi repository.
19. Lập quy trình ký, xác minh checksum/signature/certificate rồi upload artifact đúng phạm vi.
20. Phân biệt artifact **signed** với việc người có quyền đã **phê duyệt phát hành lên Play**.
21. Hiểu giới hạn runner hosted, self-hosted, ephemeral, persistent cache và third-party Actions.
22. Lập quy trình đổi upload key, yêu cầu reset qua Play Console và phản ứng khi nghi lộ.
23. Thiết kế ma trận test gồm PR fork, manual dispatch, tag giả, môi trường chưa duyệt, secret thiếu/sai và rò log.
24. Đọc các ca độc lập và suy luận chính xác **job nào được phép nhận bí mật, lúc nào, vì sao**.
25. Áp dụng nguyên tắc least privilege, separation of duties, audit và defense in depth cho CI/CD Android.

## 2. Câu chuyện xuyên suốt: app Notes Offline và release v1.8.0

Giả định ứng dụng có `applicationId = "com.example.notes"` và ba vai trò:

| Vai trò | Việc được làm | Không được mặc định có |
| --- | --- | --- |
| Developer | Gửi PR, chạy test, review code | Upload key production, quyền release Play |
| Release maintainer | Phê duyệt tag, bản release và bảo vệ workflow | Toàn bộ quyền quản trị cloud |
| CI release job | Nhận secret tạm thời, ký AAB được duyệt | Truy cập vô hạn mọi secret, push code |

Ba loại run:

| Run | Trigger | Code được chạy | Được đọc production signing secret? |
| --- | --- | --- | --- |
| `PR-246` | PR từ fork | Code chưa hợp nhất | **Không** |
| `CI-main-128` | Push main | Code đã qua review | **Không cần** cho lint/test |
| `Release-v1.8.0` | Tag `v1.8.0` / dispatch có kiểm soát | Commit đã duyệt, qua protected environment | **Có điều kiện**, chỉ trong signing job |

Ở ví dụ bài học, secrets được đặt trong GitHub Actions environment `android-production`, chỉ cho phép approved ref. Job release tạo AAB, dùng private **upload key** để ký, kiểm tra chữ ký và lưu **chỉ AAB đã ký** vào artifact có thời hạn. Một bước phát hành Play riêng phải có quyền phù hợp; bài này tập trung **bảo vệ việc cấp khóa ký**.

### 2.1. Các giá trị trong ví dụ đều là giả

```text
Repository:       acme-notes/android-app
Package:          com.example.notes
Environment:      android-production
Tag:              v1.8.0
Build artifact:   app-release.aab
Secret names:
  ANDROID_UPLOAD_JKS_B64
  ANDROID_UPLOAD_STORE_PASSWORD
  ANDROID_UPLOAD_KEY_ALIAS
  ANDROID_UPLOAD_KEY_PASSWORD
Optional publish:
  PLAY_PUBLISHER_IDENTITY / OIDC identity
```

**Không có mật khẩu, private key, token hay nội dung keystore thực** trong bài. Tên secret là metadata; nếu tổ chức có alias phải che theo chính sách thì cũng không đưa giá trị alias ra log.

## 3. Hiểu đúng Android signing và Play App Signing

Ứng dụng Android phải có chữ ký để cài đặt/cập nhật đúng security model. Khi phát hành qua Google Play bằng AAB và **Play App Signing**, quy trình thông thường:

```mermaid
flowchart LR
    D[Dev code đã review] --> B[CI build AAB]
    S[Protected signing environment] --> K[Upload keystore tạm]
    K --> B
    B --> U[AAB ký bằng upload key]
    U --> V[Verify + approved publishing]
    V --> P[Google Play]
    P --> A[Google quản lý app signing key]
    A --> R[APK splits ký gửi thiết bị]
```

### 3.1. Những loại khóa không được đánh đồng

| Loại | Sở hữu/được dùng bởi | Độ nhạy | Khi nào sử dụng |
| --- | --- | --- | --- |
| Debug key | Android Gradle Plugin/developer | Không dùng cho production | `assembleDebug` |
| **Upload key** | Nhà phát triển/CI | **Rất nhạy cảm** | Ký AAB upload lên Google Play |
| **App signing key** | Google Play khi bật Play App Signing | **Tối mật**, thường không có trên CI | Google ký APK đưa tới user |
| Public certificate | Có thể chia sẻ theo yêu cầu tích hợp | **Không phải private key** | Fingerprint SHA-256/SHA-1, xác minh, API binding |
| Play publishing credential | Service identity/Play Console | **Rất nhạy cảm** | Upload/publish, theo quyền Play |
| `GITHUB_TOKEN` | GitHub cấp từng workflow job | Scope phải giới hạn | Checkout/Actions API theo `permissions` |

**Không** tải app signing private key từ Play về CI nếu đã chọn để Google quản lý. Khi dùng Play App Signing, CI thông thường giữ **upload key riêng**, được phép reset nếu bị lộ/mất. Đối với app phát hành ngoài Play hoặc hệ thống signing cũ, chính sách có thể khác; không áp dụng kết luận “chỉ cần upload key” cho mọi cửa hàng hay APK trực tiếp.

### 3.2. Không thể thay upload key tùy ý mà Play vẫn nhận

Nếu CI ký AAB bằng một key mới chưa đăng ký, Play có thể từ chối upload. Khi mất/lộ upload key, phải làm thủ tục **reset upload key** trong Play Console theo tài liệu, không thay secret của CI rồi giả Google đã biết certificate mới.

### 3.3. Certificate fingerprint không phải bí mật

```bash
# Chạy trên máy/runner có keystore test,
# không gõ mật khẩu vào command line.
keytool -list -v -keystore upload-keystore.jks \
  -alias upload
```

`keytool` có thể yêu cầu password tương tác (không phù hợp CI không-interactive). Fingerprint/certificate có thể dùng đối chiếu ở Play Console, nhưng tuyệt đối không đăng log có command chứa mật khẩu hoặc in `-storepass <secret>` trên runner. Đừng đưa fingerprint **upload certificate** nhầm thành fingerprint **app signing certificate** khi đăng ký các API chỉ tin chữ ký APK phân phối trên Play.

## 4. Mô hình mối đe dọa: người nào có thể đọc bí mật?

Không chỉ sợ lộ secret trong repository. Khi job được cấp secret, **mọi đoạn code mà job thực thi** đều là một phần của vùng tin cậy: Gradle plugins, shell scripts, Actions, dependencies build logic, pre/post hooks, công cụ kiểm thử hay đoạn script PR.

### 4.1. Bốn nguồn lộ phổ biến

1. **Commit trực tiếp:** `upload.jks`, `keystore.properties`, token JSON hoặc mật khẩu trong `build.gradle.kts` đi vào Git history.
2. **CI log/artifacts:** `echo` môi trường, `set -x`, Gradle `--debug`, build scan, core dump, `upload-artifact path:.` vô tình đóng gói keystore.
3. **Untrusted code execution:** job có secret lại checkout mã PR/fork hoặc chạy `./gradlew` của commit chưa review; mã độc có thể đọc môi trường và gửi ra mạng.
4. **Quyền quá rộng:** CI có repository admin, permanent Play service account key và secret có hiệu lực ở mọi branch/runner thay vì chỉ job release.

### 4.2. Sơ đồ vùng tin cậy

```text
Untrusted zone:
  PR từ fork, branch thử nghiệm, user-submitted scripts,
  dependency/plugin chưa khóa phiên bản.
      |
      | lint/tests/debug build (NO signing secrets)
      v
Reviewed/protected repository main
      |
      | Release ref + environment protection + review
      v
Trusted release job (short-lived)
      |
      | release-only secret/env/OIDC
      v
Upload key usable for limited time
      |
      | signed AAB + verification
      v
Approved publisher -> Google Play
```

Cả khi code đã merge, Gradle plugin từ mạng hoặc third-party Action được chạy với release secrets vẫn có thể là nguy cơ supply chain. Đó là lý do **kiểm soát dependency và review build logic** là một phần của secret management, không phải bài toán tách rời.

## 5. Least privilege: “cần biết” + “cần dùng” + “đúng thời điểm”

Một job **không cần ký** thì không cần tải khóa ký. Một job **cần ký** không nhất thiết cần quyền Play Console. Một job **cần upload artifact** không nhất thiết cần `contents: write` vào repository.

| Phạm vi | Khuyến nghị | Tránh |
| --- | --- | --- |
| PR CI | `permissions: contents: read`, không secrets | Token write/production keys |
| Unit/lint/instrumentation | JDK/Android SDK + test data | Play publishing credential |
| Release signing | Protected environment + upload key | Quyền quản trị tổ chức/cloud |
| Publishing Play | Identity Play có track/app scope, approval riêng | Personal account token quyền rộng |
| Cloud secret retrieval | OIDC/short-lived identity và allowlist resource | Permanent JSON service account key mọi repo |
| Artifact | Signed AAB đúng build/ref, retention ngắn | Upload nguyên workspace/`RUNNER_TEMP` |
| Runner | Hosted ephemeral hoặc runner cô lập, cleanup | Shared persistent runner cho PR và production release |

**Không suy rằng environment secret bảo vệ khỏi code độc hại trong chính job release.** Nó chỉ giới hạn **khi nào/job nào** nhận secret; khi job đã được cấp, code chạy bên trong có thể đọc giá trị. Cần review workflow/Gradle/dependencies và giới hạn network egress/runners nếu threat model yêu cầu.

## 6. Repository, organization và environment secrets

GitHub Actions hỗ trợ nhiều mức secret:

| Mức | Phạm vi sử dụng | Dùng khi nào |
| --- | --- | --- |
| Repository secret | Những workflows trong repo có quyền truy cập | Token chỉ cần cho một repo, ít nhạy cảm hơn |
| Organization secret | Những repo được organization policy cho phép | Chia sẻ cấu hình nhiều repo, có allowlist |
| **Environment secret** | Jobs khai báo environment tương ứng và vượt protection rules | **Production signing key**/release credentials |

**Điểm cần hiểu:** Repository secret thường không gắn chặt với một job release được phê duyệt. Nếu workflow trong repo bị sửa theo quyền cho phép, nó có thể dùng repo secret khi trigger tương ứng. Environment secret cộng thêm khả năng bảo vệ theo **approved environment** và phân tách nhiệm vụ.

### 6.1. Tên có thể công khai, giá trị thì không

```text
ANDROID_UPLOAD_STORE_PASSWORD     <- tên secret
ANDROID_UPLOAD_JKS_B64            <- tên secret
"..."                              <- giá trị phải được bảo vệ
```

Với GitHub, secret có thể được tham chiếu qua `secrets.ANDROID_UPLOAD_STORE_PASSWORD` trong job đúng scope. GitHub có masking nhưng **không bảo đảm che mọi biến thể mã hóa/chia tách của giá trị**. Một runner/script độc hại có thể cố tình exfiltrate, ngay cả khi log tự động ẩn được chuỗi nguyên gốc.

## 7. Protected environment: cánh cổng trước khi nạp secret

Trong GitHub repo (quyền quản lý phù hợp), tạo environment `android-production` và cấu hình các cơ chế được plan/repo hỗ trợ:

1. Chỉ cho phép **protected branch hoặc release tags** đã được quy định.
2. Bật **required reviewers** nếu entitlement cho phép; phân biệt người tạo release với người phê duyệt và bật **prevent self-review** nếu có.
3. Hạn chế/bỏ quyền bypass protection rules khi chính sách tổ chức yêu cầu.
4. Đặt bốn secret **chỉ trong environment** này.
5. Chỉ job `signed-release` tham chiếu `environment: android-production`.
6. Lưu audit người yêu cầu/duyệt/run/commit/artifact.
7. Quản lý tags/refs bằng branch/tag rules; **một tag tên đúng quy tắc không tự chứng minh commit đã được review**.

### 7.1. Hỗ trợ reviewer phụ thuộc gói GitHub

Tài liệu GitHub nêu các giới hạn theo plan và độ riêng tư của repository: environment secrets và **required reviewers** không luôn sẵn ở mọi loại repo/gói. Ví dụ, một số plan chỉ có required reviewers cho public repositories. **Trước khi thiết kế quy trình**, kiểm tra tính năng ở repository đang dùng; nếu không có, cần thêm một approval gate bên ngoài hoặc entitlement phù hợp, **không giả vờ đã có reviewer protection**.

### 7.2. Cách environment hoạt động

```text
Release job yêu cầu environment android-production
  |
  +-- Branch/tag rules không khớp -> job không được dùng secret
  |
  +-- Cần review, chưa duyệt -> WAITING, secrets chưa được cấp
  |
  +-- Được duyệt, đúng ref -> job được bắt đầu,
  |   environment secrets khả dụng trong job
  |
  +-- Mã độc đã lọt vào job -> vẫn có thể đọc env
      (vì thế cần review và runner isolation).
```

Approval không biến một workflow nguy hiểm thành an toàn. Reviewer phải nhìn **commit/ref, phạm vi thay đổi của Gradle/workflow, permissions, dependencies và artifact đích**, không chỉ nhìn tên `v1.8.0`.

## 8. Tách workflow CI kiểm thử khỏi workflow ký release

**Không nên:** chỉ một job áp dụng cho `pull_request`, `push` và có toàn bộ secrets ở job-level rồi dùng `if` tại vài steps để “ẩn” ký trên PR.

**Nên:** có hai workflow khác nhiệm vụ:

| Workflow | Trigger | Quyền | Keystore |
| --- | --- | --- | --- |
| `verify.yml` | PR, push main | `contents: read` | Không có |
| `release-sign.yml` | Release tag/manual ref được bảo vệ | `contents: read` + protected environment | Chỉ steps ký cần dùng |

Một workflow release riêng dễ audit hơn; bí mật không xuất hiện trong PR workflow dù người đóng góp sửa script test.

### 8.1. Vì sao không chạy Gradle của PR trong job có secret?

Một PR có thể sửa `build.gradle.kts`:

```kotlin
// PHẢN VÍ DỤ độc hại (KHÔNG triển khai):
tasks.register("someTask") {
    doLast {
        // Dữ liệu environment của release job
        // có thể bị đọc bởi bất kỳ build logic nào.
    }
}
```

Chỉ cần release job checkout PR branch rồi chạy `./gradlew`, secret ở môi trường có thể bị đánh cắp. Không phụ thuộc vào việc code test là “sạch” hay UI không hiển thị secret. **Code đã review** mới được phép chạy trong boundary signing.

## 9. Giao diện với GitHub Actions và giới hạn syntax

Trong các ví dụ workflow, sử dụng:

- GitHub-hosted Ubuntu runner.
- `./gradlew` từ repository Android thật.
- `actions/checkout` và `actions/setup-java` theo major tag để dễ đọc, **sản phẩm cần khóa dependencies bằng workflow dependency lockfile hoặc SHA đầy đủ đã xác minh**.
- `APP_ID` giả và đường dẫn output của Android Gradle Plugin thông dụng.
- Nếu repo có version khác, thay theo Gradle wrapper, AGP, Java/SDK version đã khóa trong dự án.

**GitHub Actions YAML sử dụng `on:`, `permissions:`, `jobs:` và expressions `${{ ... }}`.** Chỉ thay placeholder tên secrets/tên app, không điền giá trị private vào YAML.


## 10. Workflow CI kiểm thử PR hoàn toàn không cần khóa production

Ví dụ `.github/workflows/verify.yml` để minh họa cấu trúc. **Không tạo file này khi học lý thuyết**; đây là mẫu cần điều chỉnh cho repository và Gradle tasks thật.

```yaml
name: Android verify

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
    timeout-minutes: 30

    steps:
      - name: Checkout source
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Lint and local unit tests
        shell: bash
        run: |
          set -euo pipefail
          ./gradlew --no-daemon \
            :app:lintDebug \
            :app:testDebugUnitTest
```

Điều đúng trong mẫu:

- `pull_request` từ fork thường **không nhận repository/environment secrets**; chúng ta **không tham chiếu secrets** ở bất kỳ step nào của workflow này.
- `permissions: contents: read` giảm quyền của `GITHUB_TOKEN`. Nếu job chỉ checkout, không cần `contents: write`.
- `persist-credentials: false` tránh để checkout credential tồn tại trong Git config mà build scripts có thể đọc.
- Không gọi `bundleRelease` có ký, không đọc `ANDROID_UPLOAD_JKS_B64`, không đòi Play publisher credentials.
- Dùng test task theo variant thật của module; nếu dự án có flavors hoặc Kotlin/AGP/Java khác, điều chỉnh.
- `actions/checkout@v4` và `actions/setup-java@v4` là **nhãn ví dụ**; production cần dependency lockfile hoặc pin full SHA đã xác minh, theo chính sách supply-chain hiện hành.

### 10.1. Vì sao `pull_request` không phải giấy phép cấp secret?

Một PR có thể chứa sửa đổi script chạy trong test task; ngay cả PR của đồng nghiệp cũng phải coi code chưa review là **untrusted**. GitHub thường không chuyển secrets vào run từ fork, nhưng không dựa duy nhất vào mặc định nền tảng: **thiết kế PR workflow không sử dụng secret** và không bổ sung workflow khác trao secret vào run từ PR.

### 10.2. Không dùng `pull_request_target` với checkout PR code và secret

`pull_request_target` chạy trong ngữ cảnh base repository và có thể có quyền/secret cao hơn. Nếu workflow loại này checkout `github.event.pull_request.head.sha` rồi chạy Gradle/script từ PR, đó là **ranh giới bị phá vỡ**.

```yaml
# PHẢN VÍ DỤ NGUY HIỂM — không triển khai:
on: pull_request_target

jobs:
  bad:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: ./gradlew tasks
        env:
          RELEASE_PASSWORD: ${{ secrets.ANDROID_UPLOAD_STORE_PASSWORD }}
```

Đừng “vá” bằng cách ẩn dòng `env` khỏi log. Người gửi PR kiểm soát Gradle script được thực thi, có thể đọc biến môi trường. Khi dùng `pull_request_target` cho phân loại PR/đặt label, hạn chế token và **không chạy mã PR** trong job có quyền cao.

## 11. Chuẩn bị keystore để lưu như secret

Một keystore upload là **file binary**, có thể được lưu an toàn trong hệ thống secret manager hoặc được mã hóa/lưu bằng dịch vụ KMS. Khi phải dùng GitHub environment secret cho demo, có thể biểu diễn file dạng Base64 để đưa vào trường văn bản.

### 11.1. Chỉ dùng Base64 như phương pháp chuyển bytes

Trên máy kiểm soát bởi người có quyền giữ upload key:

```bash
# Ví dụ trên Linux/macOS, dùng keystore TEST/được ủy quyền.
base64 -w 0 upload-keystore.jks
```

`base64 -w 0` là cú pháp của GNU coreutils; trên macOS/Windows có biến thể khác. **Không dán output vào chat, issue, Git, terminal history chia sẻ hoặc CI logs.** Giá trị output chỉ đưa vào secret store qua kênh được phép. Base64 chỉ đổi bytes thành text — ai có chuỗi Base64 đều khôi phục được file.

### 11.2. Dữ liệu đặt vào GitHub environment

```text
Environment: android-production

Name                             Value (cấm in ra log)
-------------------------------------------------------
ANDROID_UPLOAD_JKS_B64           [Base64 của keystore binary]
ANDROID_UPLOAD_STORE_PASSWORD    [Mật khẩu mở keystore]
ANDROID_UPLOAD_KEY_ALIAS         [Alias upload key đã đăng ký]
ANDROID_UPLOAD_KEY_PASSWORD      [Mật khẩu private key]
```

**Không đặt bốn giá trị này trong**:

- `gradle.properties` committed, `local.properties` committed hoặc `build.gradle.kts`.
- Secrets có phạm vi toàn organization nhưng được mở cho mọi repository.
- GitHub Actions `vars` (configuration variables không có bảo vệ tương đương secrets).
- Workflow-level `env` của PR/CI test.
- `actions/cache`, ZIP toàn workspace hoặc build scan public.

GitHub Actions secrets có giới hạn kích thước (tham khảo tài liệu hiện hành, thông thường **48 KB/secret**). Nếu keystore Base64 vượt giới hạn, **không chia nhỏ vào hàng chục repo secrets để né policy**; dùng external secret manager, encrypted artifact có key tách biệt hoặc giải pháp quản lý khóa được đội bảo mật phê duyệt.

### 11.3. Backup và quyền đọc

Cần có bản sao dự phòng keystore upload ở **kho bảo mật** độc lập với CI, với access logging, kiểm soát recovery và ít nhất quy trình bàn giao hai người nếu tổ chức yêu cầu. Không dùng một thư mục Drive công khai hay gửi file keystore qua email/DM không được kiểm soát.

Keystore đã được mã hóa bằng mật khẩu vẫn là secret. Người có cả file và passwords có thể ký release; người có quyền sửa workflow/build scripts trong release job cũng là chủ thể rủi ro cao.

## 12. Gradle Kotlin DSL đọc signing values từ môi trường

Trong module ứng dụng Android `app/build.gradle.kts`, đọc biến môi trường qua **Gradle Provider API**. Điều quan trọng là không hardcode giá trị nhạy cảm hoặc tự tạo password file nằm trong source tree.

### 12.1. Mẫu signingConfigs tối thiểu

```kotlin
// app/build.gradle.kts
// Các plugin Android/Kotlin đã khai báo theo dự án.
// Những biến này chỉ lấy giá trị khi build được cấu hình.
val uploadKeyStorePath = providers
    .environmentVariable("ANDROID_UPLOAD_KEYSTORE")
    .orNull

val uploadStorePassword = providers
    .environmentVariable("ANDROID_UPLOAD_STORE_PASSWORD")
    .orNull

val uploadAlias = providers
    .environmentVariable("ANDROID_UPLOAD_KEY_ALIAS")
    .orNull

val uploadKeyPassword = providers
    .environmentVariable("ANDROID_UPLOAD_KEY_PASSWORD")
    .orNull

android {
    signingConfigs {
        create("uploadRelease") {
            if (
                !uploadKeyStorePath.isNullOrBlank() &&
                !uploadStorePassword.isNullOrBlank() &&
                !uploadAlias.isNullOrBlank() &&
                !uploadKeyPassword.isNullOrBlank()
            ) {
                storeFile = file(uploadKeyStorePath)
                storePassword = uploadStorePassword
                keyAlias = uploadAlias
                keyPassword = uploadKeyPassword
            }
        }
    }

    buildTypes {
        getByName("release") {
            signingConfig =
                signingConfigs.getByName("uploadRelease")
        }
    }
}
```

**Mục đích của điều kiện:** Debug/unit jobs không có signing secrets vẫn có thể cấu hình project; chỉ job release thật mới cần đầy đủ. Việc release fail closed cần **bước kiểm tra trước build** của CI (phần 15) và/hoặc một task/validation riêng có ràng buộc rõ.

Nếu build nhiều flavors, signing config phải gắn vào **đúng variant**; không bật upload key production cho `debug`, `internal` hoặc build từ PR. Đối với local release testing không có keystore, dùng một variant unsigned/không phát hành có chủ ý; không fallback ngầm sang debug key khi tạo AAB được gọi “production”.

### 12.2. Vì sao sử dụng Provider API?

Gradle có `providers.environmentVariable(...)` để truy cập biến môi trường có quản lý như một input cấu hình, hữu ích với configuration cache. `orNull` được đọc tại configuration trong ví dụ, phù hợp cách cấu hình Android signing DSL thường dùng; cần test trên Gradle/AGP version thật và không đưa provider password trực tiếp vào logs.

### 12.3. Không viết như thế này

```kotlin
// PHẢN VÍ DỤ: secret lộ vào source/history.
signingConfigs {
    create("release") {
        storeFile = file("my-upload-keystore.jks")
        storePassword = "actual-secret-password"
        keyAlias = "upload"
        keyPassword = "actual-key-password"
    }
}
```

Ngay cả khi file keystore đã có trong `.gitignore`, mật khẩu hardcoded vẫn lộ. Nếu `local.properties` chứa secrets, bảo đảm nó **không bị track trong Git**; đừng đặt các password trong Gradle CLI `-P...` của command line vì process args, build logs/audit có thể ghi lại.

## 13. Validate bốn bí mật trước khi nạp file

CI signing job phải kiểm tra **đủ cả bốn thành phần**: bytes keystore, store password, key alias, key password. Nếu bất kỳ mục nào trống, fail với **tên biến** chứ không in giá trị.

```bash
# Chạy trong signing step có env đã được cấp.
set -euo pipefail

for name in \
  ANDROID_UPLOAD_JKS_B64 \
  ANDROID_UPLOAD_STORE_PASSWORD \
  ANDROID_UPLOAD_KEY_ALIAS \
  ANDROID_UPLOAD_KEY_PASSWORD
do
  if [[ -z "${!name:-}" ]]; then
    echo "::error::Missing signing setting: $name"
    exit 1
  fi
done
```

Bash `${!name:-}` là **indirect expansion**, kiểm tra từng biến bằng tên. Không dùng `env | sort`, `printenv`, `set`, `echo "$ANDROID_UPLOAD_KEY_PASSWORD"` hoặc `set -x` để debug. Nếu cần kiểm tra keystore decode, chỉ in trạng thái **pass/fail** hoặc SHA-256 fingerprint public đã cho phép.

## 14. Nạp keystore vào thư mục tạm của runner

Khi job đã được duyệt và secrets thực sự được cấp:

```bash
set -euo pipefail
umask 077

printf '%s' "$ANDROID_UPLOAD_JKS_B64" |
  base64 --decode > "$RUNNER_TEMP/android-upload.jks"

test -s "$RUNNER_TEMP/android-upload.jks"
```

Giải thích:

- `$RUNNER_TEMP` là thư mục tạm dành cho workflow runner; **không nằm trong Git workspace**.
- `umask 077` tạo file với quyền mặc định chặt hơn trên hệ POSIX.
- `printf '%s'` tránh in bí mật ra log (trừ khi bật shell tracing).
- `base64 --decode` (GNU coreutils trên Ubuntu) khôi phục bytes keystore; **đó không phải giải mã cryptographic**.
- `test -s` xác nhận file có bytes; **không xác minh** key alias/password/đúng chứng thư.
- File tạm vẫn là private key material khi job chạy. Cleanup `rm -f` chỉ giảm thời gian tồn tại; trên runner persistent không thay thế encrypted storage, disk wiping hoặc reimage/cô lập runner.

### 14.1. Không truyền Base64 qua command-line argument

```bash
# PHẢN VÍ DỤ: bí mật có thể vào process args/log.
some-tool --password="$ANDROID_UPLOAD_STORE_PASSWORD"
```

Ưu tiên environment/stdin hoặc giao thức secret retrieval của công cụ. Trong Gradle Android signing DSL, password được truyền trong process qua environment variable → Gradle Provider → signing config; nó vẫn tồn tại trong memory của build process, do đó **chỉ thực thi mã được tin cậy**.

## 15. Mẫu GitHub Actions release ký AAB có điều kiện

Ví dụ `.github/workflows/release-sign.yml` tách biệt CI kiểm thử. Mẫu dành cho **ứng dụng giả định** và cần điều chỉnh protections, versions, artifact path. Các Actions để theo major version cho dễ đọc; production phải **dùng workflow dependency lockfile hoặc full commit SHA đã xác minh** trước khi áp dụng.

```yaml
name: Android sign approved AAB

on:
  push:
    tags: ["v*"]
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: android-release-${{ github.ref }}
  cancel-in-progress: false

jobs:
  signed-release:
    if: >-
      github.repository == 'acme-notes/android-app' &&
      (
        startsWith(github.ref, 'refs/tags/v') ||
        (
          github.event_name == 'workflow_dispatch' &&
          github.ref == 'refs/heads/main'
        )
      )
    runs-on: ubuntu-latest
    timeout-minutes: 40

    environment:
      name: android-production

    steps:
      - name: Checkout reviewed commit
        uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false

      - name: Confirm commit is on approved main history
        shell: bash
        run: |
          set -euo pipefail
          git fetch --no-tags origin \
            +refs/heads/main:refs/remotes/origin/main
          git merge-base --is-ancestor \
            "$GITHUB_SHA" refs/remotes/origin/main ||
            {
              echo "::error::Release ref not on main"
              exit 1
            }

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Verify reviewed source
        shell: bash
        run: |
          set -euo pipefail
          ./gradlew --no-daemon \
            :app:lintDebug :app:testDebugUnitTest

      - name: Restore protected upload keystore
        shell: bash
        env:
          ANDROID_UPLOAD_JKS_B64: ${{ secrets.ANDROID_UPLOAD_JKS_B64 }}
          ANDROID_UPLOAD_STORE_PASSWORD: ${{ secrets.ANDROID_UPLOAD_STORE_PASSWORD }}
          ANDROID_UPLOAD_KEY_ALIAS: ${{ secrets.ANDROID_UPLOAD_KEY_ALIAS }}
          ANDROID_UPLOAD_KEY_PASSWORD: ${{ secrets.ANDROID_UPLOAD_KEY_PASSWORD }}
        run: |
          set -euo pipefail
          for name in \
            ANDROID_UPLOAD_JKS_B64 \
            ANDROID_UPLOAD_STORE_PASSWORD \
            ANDROID_UPLOAD_KEY_ALIAS \
            ANDROID_UPLOAD_KEY_PASSWORD
          do
            if [[ -z "${!name:-}" ]]; then
              echo "::error::Missing required $name"
              exit 1
            fi
          done
          umask 077
          printf '%s' "$ANDROID_UPLOAD_JKS_B64" |
            base64 --decode \
              > "$RUNNER_TEMP/android-upload.jks"
          test -s "$RUNNER_TEMP/android-upload.jks"

      - name: Build signed app bundle
        shell: bash
        env:
          ANDROID_UPLOAD_KEYSTORE: ${{ runner.temp }}/android-upload.jks
          ANDROID_UPLOAD_STORE_PASSWORD: ${{ secrets.ANDROID_UPLOAD_STORE_PASSWORD }}
          ANDROID_UPLOAD_KEY_ALIAS: ${{ secrets.ANDROID_UPLOAD_KEY_ALIAS }}
          ANDROID_UPLOAD_KEY_PASSWORD: ${{ secrets.ANDROID_UPLOAD_KEY_PASSWORD }}
        run: |
          set -euo pipefail
          ./gradlew --no-daemon :app:bundleRelease

      - name: Verify AAB exists and is signed
        shell: bash
        run: |
          set -euo pipefail
          bundle="app/build/outputs/bundle/release/app-release.aab"
          test -s "$bundle"
          jarsigner -verify "$bundle"
          sha256sum "$bundle" \
            > "$RUNNER_TEMP/release-aab.sha256"

      - name: Retain only approved AAB
        uses: actions/upload-artifact@v4
        with:
          name: notes-aab-${{ github.run_id }}
          path: app/build/outputs/bundle/release/app-release.aab
          if-no-files-found: error
          retention-days: 7

      - name: Remove temporary keystore
        if: always()
        shell: bash
        run: |
          rm -f -- "$RUNNER_TEMP/android-upload.jks"
```

### 15.1. Những điều kiện phải cấu hình **ngoài** YAML

YAML không tự tạo người phê duyệt. Trước khi workflow được coi là an toàn:

- Environment `android-production` **đã tồn tại** với secrets và protection rules phù hợp quyền/gói GitHub thực tế.
- Allowed refs giới hạn chặt: approved main và release tags được bảo vệ; người không được duyệt **không thể tạo/chuyển tag release**.
- Branch `main` và các tệp workflows/Gradle/build logic có CODEOWNERS/required review.
- Workflow dependencies được khóa bằng lockfile hoặc commit SHAs (đặc biệt third-party Actions).
- Release job chỉ chạy trên **trusted source**, không sử dụng artifact/Gradle cache đến từ untrusted PR.
- Quản trị secrets, runner, Play Console và environment approvals thuộc những vai trò phân tách được.
- `GITHUB_SHA` là commit của run; kiểm tra tổ tiên của `origin/main` là **một lớp phòng vệ**, không chứng minh mọi release tag có policy đúng nếu quyền ghi tag/branch bị cấu hình rộng. Có thể bổ sung attestation/approval/changelog check.
- App thật phải có SDK/JDK/Gradle tương thích, đúng `bundleRelease` task và đường dẫn AAB output.

### 15.2. Hạn chế của ví dụ kiểm tra chữ ký

`jarsigner -verify` kiểm tra chữ ký JAR/AAB ở mức công cụ. Để **khẳng định đúng upload key**, cần kiểm chứng public certificate/fingerprint với certificate được Play Console đăng ký hoặc một allowlist certificate đáng tin (không tự lấy expected fingerprint từ chính keystore vừa decode rồi coi đã đúng key).

Với APK ký trực tiếp, dùng `apksigner verify --print-certs path/to/app.apk`; **không dùng `apksigner verify` cho AAB**. AAB được ký theo định dạng JAR, còn APK có cơ chế signing/verification riêng.

### 15.3. Signed artifact không phải lệnh publish

Ví dụ chỉ tạo artifact đã ký. Job **đăng lên Play** cần authentication/quyền app/track riêng, review thích hợp, versionCode/versionName nhất quán và policy staged rollout. Không dùng sự tồn tại của `app-release.aab` để tự chuyển lên production track mà không có phát hành được phê duyệt.

## 16. Tại sao không lưu keystore trong `actions/cache`?

Một số đội dùng cache Gradle để tăng tốc build. Nhưng **cache** không phải secret storage:

- Cache keys/prefix có thể cho các workflow khác reuse nếu policy quá rộng.
- Debug PR hoặc post-processing scripts có thể mở cache nếu cùng scope.
- Caching toàn bộ `$RUNNER_TEMP`, `.gradle` hoặc thư mục output có thể vô tình giữ private key/metadata nhạy cảm.
- Cache được thiết kế tối ưu tốc độ, không bảo đảm deletion/rotation/ACL của secrets.

**Không cache:** `upload-keystore.jks`, mật khẩu, `keystore.properties`, JSON service account, OIDC token hoặc file secret được giải mã. Chỉ cache dependencies/build cache theo cấu hình và scope đã review. Nếu release build cần cache, ưu tiên read-only cache từ protected branch/namespace và xác minh build inputs.

### 16.1. Bảo mật artifacts

```yaml
# NGUY HIỂM: không dùng path '.' cho release artifacts.
- uses: actions/upload-artifact@v4
  with:
    name: everything
    path: .
```

Nên upload đúng `app/build/outputs/bundle/release/app-release.aab` (hoặc thư mục có manifest allowlist đã xác minh). Với `artifact` chứa thông tin nội bộ, cấu hình quyền download và retention. Chữ ký AAB không che code/symbols hay dữ liệu khác trong artifact.

## 17. Lối đi tiếp theo: publish Play không cần service account key lâu dài

Ký AAB và upload lên Play là hai capability khác nhau:

| Capability | Secret/identity | Quyền |
| --- | --- | --- |
| Build debug | Không cần release key | Test |
| Sign AAB | Upload keystore + passwords | Ký upload artifact |
| Upload AAB tới Play | Play publisher credential / identity | Upload vào app/track được phép |
| Chuyển production rollout | Quyền release/publish và approval | Có thể tác động người dùng thật |
| Quản lý Play Console IAM | Owner/admin | **Không** cần cấp CI |

Tài khoản phát hành phải được giới hạn theo **app và track/chức năng cần dùng**, không dùng owner/admin credential nếu không bắt buộc. Ứng dụng có track internal/closed testing khác production; có thể tách publish jobs hoặc approvals.

### 17.1. Không log token Play

Đừng dùng `curl -v` với Authorization header, `echo$PLAY_SERVICE_ACCOUNT_JSON` hoặc upload toàn bộ config SDK. Dùng API integration chính thức/SDK cần thiết và kiểm tra cơ chế log masking. Service account JSON private key là secret có hạn sử dụng/rủi ro tương tự credential lâu dài, không lưu trong artifact.

## 18. OIDC: thay secrets lâu dài bằng identity ngắn hạn khi có thể

Với GitHub Actions và cloud provider hỗ trợ OpenID Connect (OIDC), job được phép xin **OIDC token** để đổi lấy **cloud credential ngắn hạn**, rồi truy cập đúng secret trong cloud Secret Manager/KMS.

### 18.1. Dòng tin cậy

```mermaid
sequenceDiagram
    participant GH as Approved GitHub release job
    participant IDP as GitHub OIDC issuer
    participant C as Cloud STS/Workload Identity
    participant SM as Secret Manager/KMS
    participant G as Gradle signing

    GH->>IDP: Request JWT for intended audience
    IDP-->>GH: Signed OIDC ID token
    GH->>C: Exchange token (claims checked)
    C-->>GH: Short-lived cloud credential
    GH->>SM: Read ONLY authorized upload key secret
    SM-->>GH: Secret bytes (or remote signer)
    GH->>G: Sign reviewed AAB
    GH->>GH: Cleanup temp material and publish audit
```

OIDC giúp **không phải lưu cloud service account JSON key** trong GitHub. Nhưng nếu cloud trả keystore/plaintext vào runner để Gradle ký, private upload key vẫn tồn tại tạm trong job memory/disk. **OIDC không tự bảo vệ khỏi Gradle/plugin độc hại trong job đã được duyệt**.

### 18.2. Quyền GitHub Actions cho OIDC

```yaml
# Chỉ trong job thực sự cần cloud identity:
permissions:
  contents: read
  id-token: write
```

`id-token: write` cho phép job **yêu cầu OIDC JWT**, **không tự cấp quyền ghi cloud**. Quyền cloud do **trust policy và IAM cloud** quyết định. Không cấp `id-token: write` cho mọi PR jobs chỉ vì CI dùng GitHub Actions.

### 18.3. Cloud trust policy cần hẹp

Một policy minh họa (tên claim cụ thể tùy cloud/provider):

```text
ISSUER     = https://token.actions.githubusercontent.com
AUDIENCE   = exact cloud workload identity audience
REPOSITORY = acme-notes/android-app
ENVIRONMENT= android-production
REF        = approved release tag / main
WORKFLOW   = approved release-sign.yml when supported
ROLE       = read only notes-upload-key secret
TTL        = short-lived as supported
```

Không dùng policy `repository=*` hoặc `subject=repo:acme-notes/*` nếu chỉ một repository có quyền. Kiểm tra claim `sub` khi environment được dùng vì format có thể là `repo:OWNER/REPO:environment:NAME`; **không giả định ref luôn nằm trong `sub`**. Nếu cần ràng buộc cả ref và environment, sử dụng các claims/trust controls mà cloud thực sự hỗ trợ.

### 18.4. KMS/HSM vs tải keystore xuống CI

- **Secret Manager:** bảo quản và cấp **bytes keystore** cho CI trong thời gian ngắn; Gradle ký cục bộ.
- **KMS/HSM / remote signer:** private key có thể không xuất khỏi hệ thống quản lý khóa, nhưng Android/AGP tooling phải hỗ trợ **giao thức signer tích hợp**; không thể chỉ đổi biến môi trường và kỳ vọng `signingConfigs.storeFile` nhận một remote URI.
- **OIDC:** xác thực runner với cloud mà không cần long-lived cloud key; nó không tự thay thế upload key hoặc signer.


## 19. Khóa phụ thuộc Actions và Gradle: secret bị lộ qua supply chain thế nào?

Release job đã được approved vẫn chạy **mã** từ:

- Actions được chỉ định qua `uses:`.
- `gradlew` và Gradle wrapper.
- Android Gradle Plugin, Kotlin plugins, các custom Gradle plugins.
- `buildSrc`, convention plugins và scripts trong repository.
- Maven dependencies có khả năng thực thi code ở thời điểm build (annotation processors/KSP).
- Native binaries/toolchains và self-hosted runner tools.

Một Action được gọi bằng `uses: some/action@v1` có thể tham chiếu tới **tag mutable** nếu nhà cung cấp đổi tag. Nếu Action có malicious code, secrets được truyền vào Action/step có thể bị exfiltrate.

### 19.1. Khóa GitHub Actions dependencies

Theo GitHub security docs hiện hành:

1. Nếu tổ chức hỗ trợ **workflow dependency lockfile**, dùng nó để cố định **mã và danh tính repository** của Actions được phép (kể cả một số transitive dependencies) theo cơ chế của GitHub.
2. Nếu không dùng lockfile, pin Actions tới **full commit SHA** đã tự xác minh (không chỉ short SHA).
3. Review bản cập nhật pins/lockfile như source code, dùng Dependabot/automation có review.
4. Reusable workflow `jobs.<job_id>.uses` cần được pin riêng theo hướng dẫn, đừng giả lockfile bao mọi thứ.
5. Kiểm tra xem Action có đọc `GITHUB_TOKEN`, workspace, môi trường và file không.

```yaml
# Bản minh họa cấu trúc pin:
# Không copy một SHA chưa xác minh vào release workflow.
- uses: actions/checkout@FULL_VERIFIED_COMMIT_SHA
```

**Không** dán một SHA do tác giả tự bịa làm ví dụ “an toàn”. Một SHA cần được lấy từ release/commit chính xác và xác minh thuộc repository Action dự định. Cấu hình reference ở code mẫu dùng major tags để người học thấy luồng; bước hardening sản phẩm phải khóa theo phương án trên.

### 19.2. Gradle wrapper integrity

- Commit `gradle/wrapper/gradle-wrapper.properties` và wrapper JAR tương ứng đã kiểm tra integrity/nguồn.
- Dùng Gradle wrapper validation/checksum và khóa phiên bản AGP/Kotlin/plugins.
- Cân nhắc Gradle dependency verification cho artifact integrity.
- Chặn việc PR không review thay đổi `settings.gradle.kts`, `build.gradle.kts`, `buildSrc` hoặc version catalog làm thêm remote executable code.
- Không chạy script tải từ Internet bằng `curl ... | bash` trong job ký.

**Điểm cốt lõi:** Secrets đặt trong environment không làm Gradle từ một commit không tin cậy thành an toàn. Không có policy nào bảo vệ upload key nếu bạn cấp secret cho code có toàn quyền gọi mạng ngoài.

## 20. Quyền `GITHUB_TOKEN` và runner phải được giới hạn

### 20.1. `permissions: contents: read` là mức khởi đầu

```yaml
permissions:
  contents: read
```

Nếu release chỉ checkout và chạy Gradle rồi upload artifact bằng Actions, thường **không cần** `contents: write`, `pull-requests: write` hoặc `packages: write`. Nếu sau này tạo release GitHub, attestation hoặc publish package, cấp **đúng quyền riêng cho job đó**, không nâng toàn workflow.

GitHub có cấu hình default token permissions tại organization/repository. Cần kiểm tra chúng ở cả hai mức và giảm quyền từ workflow/job. Khi `permissions` được khai báo cụ thể, các quyền không nêu thường bị giới hạn theo GitHub semantics; kiểm tra chính sách hiện hành, đừng dựa vào mặc định cũ.

### 20.2. Hosted vs self-hosted

| Runner | Điểm mạnh | Rủi ro cần xử lý |
| --- | --- | --- |
| GitHub-hosted ephemeral | Môi trường job mới, vòng đời ngắn | Vẫn cần kiểm soát Actions, network/permissions |
| Self-hosted **ephemeral** isolated | Có thể đặt trong VPC/egress policy | Cần quản lý image, patching, teardown thật |
| Self-hosted **persistent** dùng chung | Caches/build nhanh | Workspace/secret leftover; PR có thể truy cập runner state của release |
| Máy cá nhân release | Dễ thử thủ công | Khó audit, keystore dễ rải rác, quyền rộng |

Với repository có PR từ người không tin cậy, **không** cho PR và production signing dùng chung self-hosted runner persistent. Một PR độc hại có thể để lại process/file/đường quan sát phục vụ đánh cắp bí mật từ job sau. Nếu buộc dùng self-hosted, yêu cầu **ephemeral, isolation và reimage/reset** được kiểm chứng.

### 20.3. Không tự tin vào `rm -f`

`rm -f` loại bỏ file theo filesystem interface sau job, **không bảo đảm cryptographic erase** của SSD, snapshots, backups hoặc image. Trên hosted ephemeral runner, cấp bí mật trong thời gian ngắn và job isolation là phòng vệ quan trọng; trên self-hosted, chính sách reset/volume encryption cần thiết.

## 21. Không để bước không cần ký thấy bí mật

Ngay trong job release, giới hạn injection theo step:

```yaml
- name: Tests without signing secrets
  run: ./gradlew :app:testDebugUnitTest

- name: Decode upload keystore
  env:
    ANDROID_UPLOAD_JKS_B64: ${{ secrets.ANDROID_UPLOAD_JKS_B64 }}
  run: |
    # Restore file under RUNNER_TEMP.
    # Other secrets passed only to steps that need them.
    true

- name: Sign Android AAB
  env:
    ANDROID_UPLOAD_STORE_PASSWORD: ${{ secrets.ANDROID_UPLOAD_STORE_PASSWORD }}
    ANDROID_UPLOAD_KEY_ALIAS: ${{ secrets.ANDROID_UPLOAD_KEY_ALIAS }}
    ANDROID_UPLOAD_KEY_PASSWORD: ${{ secrets.ANDROID_UPLOAD_KEY_PASSWORD }}
  run: ./gradlew :app:bundleRelease
```

**Đoạn này là sơ đồ injection theo bước, chưa phải workflow chạy riêng:** cần `ANDROID_UPLOAD_KEYSTORE` và restore thật từ phần 15. Logic chính là **không đặt secrets ở top-level workflow `env`**, cũng không cấp cho lint/test.

Tuy nhiên, nếu test đã chạy trong cùng job và tạo ra mã/file độc hại trên runner, một bước ký sau vẫn có thể bị ảnh hưởng. Đối với threat model cao, tách **test job** và **signing job trên runner mới**, chỉ checkout commit đã duyệt, không nhận artifacts/cache/script từ job untrusted.

## 22. Lỗi thường gặp khi nạp biến môi trường

| Lỗi | Triệu chứng | Cách xử lý |
| --- | --- | --- |
| Secret chưa tạo/đặt sai environment | Biến nhận giá trị trống | Fail với **tên** secret, không dump env |
| Environment chưa phê duyệt | Job WAITING | Người có quyền review, không bypass |
| Run từ ref không được allow | Job bị chặn | Xác minh tag/branch policy, không nới tùy tiện |
| Base64 bị cắt/vượt size | `base64 --decode` fail / keystore hỏng | Dùng external secret manager, không chép lại qua chat |
| Keystore sai alias | AGP ký thất bại | Đối chiếu alias được ủy quyền |
| Store password khác key password | `UnrecoverableKeyException`/build fail | Quản lý hai password đúng, không đoán |
| Keystore path sai | `file not found` | Dùng `RUNNER_TEMP`, không hardcode cwd |
| Sai key certificate | Play từ chối upload | So fingerprint upload cert với Play Console |
| JDK/AGP không tương thích | Gradle task fail trước signing | Khóa Gradle/JDK/AGP, test môi trường |
| PR workflow cố truy secrets | Không có secrets trên fork | Thiết kế PR **không phụ thuộc** bí mật |
| Thêm `--info/--debug` để sửa release | Log có thể chứa metadata/secret | Chỉ bật log chi tiết trong môi trường kiểm soát |
| Artifact upload toàn thư mục | Nguy cơ keystore lọt vào ZIP | Allowlist đường dẫn AAB |
| Cache dùng key quá rộng | State/outputs cũ ảnh hưởng release | Cache policy theo trust boundary |
| Token cloud lâu dài bị lộ | Khả năng truy cập kéo dài | Rotate/revoke, chuyển sang OIDC |
| Upload key bị mất | CI không ký cập nhật Play được | Làm quy trình reset upload key |
| Tag bị đổi sau review | Release sai commit | Protect tags, pin SHA, audit provenance |

### 22.1. Fail closed với secret thiếu

Không làm:

```bash
# PHẢN VÍ DỤ:
if [ -z "$ANDROID_UPLOAD_STORE_PASSWORD" ]; then
  echo "Missing key; using debug signing instead"
  ./gradlew assembleDebug
fi
```

Bản `debug` có thể vẫn build xanh, nhưng không được dán nhãn “release ký production” hay upload lên Play. Khi secret thiếu, **job ký phải fail**, người có quyền sửa secret/approval rồi rerun có audit.

## 23. Hiểu ranh giới log masking

GitHub tự động mask nhiều giá trị secrets trong workflow logs. Đây là **last line of defense**, không phải biện pháp duy nhất:

- Giá trị có thể bị đổi thành Base64/hex, tách thành nhiều mảnh hoặc biến đổi trước khi log.
- Một binary private key có thể bị ghi ra artifact thay vì log.
- Script có thể gửi dữ liệu ra host bên ngoài mà không in log.
- Các công cụ verbose có thể tạo stack traces, process args, build scans hoặc debug attachments.
- Giá trị lấy từ nguồn không phải GitHub secrets (OIDC/cloud secret runtime) có thể cần masking phù hợp.

### 23.1. `::add-mask::` sử dụng có giới hạn

Nếu secret được lấy từ cloud khi job chạy và công cụ có thể vô tình in nó, có thể đăng ký giá trị ngắn phù hợp để mask bằng GitHub workflow command `::add-mask::VALUE` theo tài liệu. **Không áp dụng mù** với keystore binary hoặc stream hàng MB, không log giá trị khi đang tạo mask và không tin mask bảo vệ khỏi network exfiltration.

Ưu tiên cách chắc chắn hơn: **không xuất secret ra stdout/stderr**, tránh biến đổi nó trong logs, giới hạn process có quyền đọc và chạy mã tin cậy.

### 23.2. Không dùng `echo` để chẩn đoán

Nếu cần biết keystore có đúng:

- Kiểm tra file tồn tại và có bytes: `test -s`.
- Kiểm tra signing operation pass/fail.
- Đối chiếu **fingerprint public certificate** với fingerprint đã xác nhận.
- Ghi build/ref/version và checksum của **AAB** vào release metadata.
- Không in mật khẩu, private key, nội dung `keystore.properties`, các biến cloud env.

## 24. Phân quyền phát hành không giống phân quyền xây dựng

Ứng dụng release có thể đi qua các bước riêng:

```text
PR reviewed/merged
    -> CI tests passed
    -> Release tag created (protected)
    -> Signing environment approved
    -> AAB signed and verified
    -> Publishing approval (separate gate)
    -> Upload to internal/closed/production track
    -> Rollout monitoring/rollback decision
```

**Separation of duties** bảo đảm một tài khoản bị chiếm quyền không dễ vừa sửa build logic, vừa duyệt môi trường, vừa phát hành production. Quy mô nhóm nhỏ có thể không có ba con người riêng biệt, nhưng vẫn nên dùng required reviews, audit logs và tracked approvals nơi khả thi.

### 24.1. Bảo vệ Play publishing identity

Play Developer API/service account nên có quyền **chỉ app và track/chức năng cần thiết**. Phân biệt:

- Upload bundle lên **internal testing**.
- Phát hành lên closed track.
- Promote sang production.
- Quản trị quyền developer account.

Nếu một upload job chỉ đẩy internal testing, đừng cấp quyền owner/admin để chỉnh mọi app. Nếu có OIDC với Google Cloud cho cloud secrets, không mặc nhiên suy nó đã thay cả cách Play Developer API xác thực — phải kiểm tra cơ chế tích hợp cụ thể.

## 25. Xác minh release đúng điều cần tin

### 25.1. Các mốc kiểm tra

| Mốc | Bằng chứng cần giữ | Không nên suy |
| --- | --- | --- |
| Source | Commit SHA/tag, review, CI checks | Tag tên v1.8 là code đúng |
| Environment | Job đã được approve, ref allowed | Approval bảo đảm scripts không độc |
| Secret | Đã cấp đúng secret scope, validation pass | Logs không chứa secret nên không leak |
| Build | Gradle `bundleRelease` pass | AAB ký bằng **đúng** certificate |
| Signature | AAB signature valid + upload cert fingerprint expected | Artifact đã được phát hành |
| Artifact | SHA-256 digest, run ID, retention policy | Digest chứng minh source trustworthy tự thân |
| Publish | Play API/Console operation và app/track approval | Workflows tự động publish được phép |
| Post-release | Play status, errors/crashes/rollout | CI xanh nghĩa mọi user không lỗi |

### 25.2. Fingerprint allowlist

Một phép xác minh đúng nên có **expected upload certificate SHA-256 fingerprint** được lấy từ nguồn kiểm soát độc lập (ví dụ Play Console app signing setup hoặc security-approved key inventory). So sánh fingerprint signing key được sử dụng với giá trị expected.

Fingerprint là **public information**, có thể dùng trong release logs nếu chính sách cho phép. Đừng lấy expected fingerprint bằng `keytool` từ file keystore vừa được CI decode, rồi tự so với chính nó — như vậy không phát hiện keystore bị thay.

### 25.3. AAB khác APK

```bash
# Dành cho AAB đã ký:
jarsigner -verify app-release.aab

# Dành cho APK đã ký:
apksigner verify --print-certs app-release.apk
```

`apksigner` kiểm tra APK signing schemes; `jarsigner` dùng cho AAB/JAR signatures. Ngoài command exit/result, kiểm tra đúng app ID, versionCode, signing certificate và artifact hash khi chuẩn bị upload.

## 26. Hệ quả của tag không bảo vệ

Giả sử `release-sign.yml` trigger `v*`. Một developer có thể push tag `v1.8.0-evil` trỏ tới commit ở branch thử nghiệm (đã sửa Gradle để đọc env). Nếu environment chỉ lọc **pattern tag v*** mà không yêu cầu tag từ reviewed main, job vẫn có thể nhận secrets sau approval dễ dãi.

Bảo vệ theo tầng:

1. Hạn chế quyền **create/update/delete tags** trong repository.
2. Ràng buộc environment allowed branches/tags.
3. Kiểm tra `GITHUB_SHA` là commit được chấp nhận trên main hoặc release branch đã review.
4. Yêu cầu required review/CODEOWNERS của workflows và build logic.
5. Approval chỉ sau khi xác minh ref SHA/commit diff.
6. Giữ release tag immutable theo governance; nếu tag bị thay đổi, phát hiện bằng log/provenance.

**Không** dựa duy nhất vào regex tag name hoặc `if: startsWith(github.ref,'refs/tags/v')` để xác định trust.

## 27. Reusable workflows và cơ chế chuyển secrets

Trong GitHub Actions, secrets **không tự động truyền** vào reusable workflows theo mặc định. Nếu có:

```yaml
jobs:
  signing:
    uses: acme-notes/android-ci/.github/workflows/sign.yml@v1
    secrets:
      # Chỉ truyền đúng secret được cho phép.
      upload_store_password: ${{ secrets.ANDROID_UPLOAD_STORE_PASSWORD }}
```

Bạn phải kiểm tra **quyền của reusable workflow**, ref pinning, `workflow_call.secrets`, branch policy, caller job permissions và liệu reusable workflow có thực sự cần secret hay không. `secrets: inherit` có thể quá rộng, đặc biệt khi caller có nhiều secrets. Với production signing, cân nhắc giữ workflow trong repo cùng chính sách review hoặc pin **full commit SHA** của reusable workflow.

### 27.1. Không dùng `workflow_run` để gián tiếp cấp quyền cho PR artifact chưa tin cậy

Một pattern nguy hiểm:

```text
Untrusted PR builds artifact/script
  -> Upload artifact
  -> Privileged workflow_run triggered
  -> Downloads untrusted artifact
  -> Executes its script under release secrets
```

Dù `workflow_run` ở base repo và có quyền, nó không làm artifact từ PR đáng tin. **Chỉ xử lý artifact PR như dữ liệu không thể tin**, không execute, không import config/Gradle scripts vào signing job. Tốt hơn: release job checkout trực tiếp SHA đã review và tự build lại, không ký binary mà một PR runner gửi lên.

## 28. Tách hiệu quả build cache khỏi bảo mật source

CI Android có thể tốn thời gian tải Gradle/Android SDK và build modules Kotlin/Compose. Có thể tối ưu bằng:

- Cache các dependency **đã pin/checksum**.
- Build cache giữa jobs trong cùng trust boundary theo chính sách.
- Remote build cache được kiểm soát quyền write và artifact integrity.
- SDK/JDK pinned, cập nhật có review.
- R8/Baseline Profiles/Compose compiler phù hợp variant.

Không được đánh đổi để tiết kiệm vài phút bằng cách:

- Restore cached `build.gradle.kts`/compiled init scripts chưa tin cậy rồi chạy với secret.
- Để shared self-hosted runner của PR và signing dùng cùng HOME/Gradle cache có quyền ghi.
- Upload `~/.gradle` nguyên trạng làm artifact để dùng ở job ký.
- Bật remote build cache có thể bị PR poisoning và tin mọi binary cache hits tuyệt đối.

**Performance CI và secret governance là hai tầng khác nhau**; tối ưu làm giảm build time, không tự cấp thêm quyền bí mật.

## 29. Rotation và vòng đời upload key

Cần phân biệt ba tình huống:

| Tình huống | Phản ứng | Lưu ý |
| --- | --- | --- |
| **Đổi mật khẩu** nhưng vẫn cùng private key | Cập nhật store/key passwords và secret record theo quy trình | Không tự đổi certificate/key |
| **Mất upload keystore** | Tạo upload key mới, yêu cầu **reset upload key** trên Play Console | Không thể chỉ đổi CI secret là xong |
| **Nghi upload key bị lộ** | Ngừng ký, điều tra, yêu cầu Play upload-key reset, vô hiệu secret cũ | Kiểm tra run/artifacts/permissions |
| **App signing key bị lộ** | Quy trình xử lý riêng qua Play app signing key upgrade/incident | Khác upload-key reset, ảnh hưởng update ngoài Play |
| **Play API credential lộ** | Revoke/disable identity, audit hoạt động và thay credential | Không cần tự động đổi Android upload key nếu không bị lộ |

### 29.1. Quy trình sự cố tối thiểu

1. **Tạm dừng signing/publishing jobs** và khóa quyền tiếp cận môi trường bị nghi ngờ.
2. Thu thập audit logs ở GitHub/runner/cloud/Play mà không làm phát tán thêm secrets.
3. Xác định loại bị lộ: upload keystore, passwords, service credential, OIDC trust policy hay public certificate.
4. Revoke/rotate credential tương ứng và rà các run từ thời điểm rủi ro.
5. Nếu upload private key có thể bị lộ, thực hiện quy trình **reset upload key** qua Play Console, chờ certificate mới được chấp nhận.
6. Review và thu hồi artifacts/caches/logs chứa secret; nếu secret đã commit, giả định nó **đã bị lộ** dù có xóa commit sau đó.
7. Kiểm tra release bundles và Play Console để phát hiện upload/track thay đổi trái phép.
8. Chạy lại một release có kiểm soát với **new trusted identity** và cập nhật tài liệu recovery.
9. Ghi root cause, lessons learned, owners/approvals và phòng ngừa tái diễn.

### 29.2. Một chi tiết quan trọng về Play App Signing

Khi bật Play App Signing và sử dụng upload key tách biệt, **reset upload key không thay đổi app signing key** mà Google dùng ký APK tới user. Đây là lợi ích của việc giữ upload key riêng; không phải lý do để xem upload key như thứ có thể công khai.

## 30. Chạy local release mà không làm lộ khóa

Developer cần dựng release candidate cục bộ để thử? Có thể dùng **non-production signing key** cho internal build variant hoặc một quy trình ký cục bộ có ủy quyền. Không yêu cầu mọi developer tải upload key production vào laptop.

Nếu thật sự cần sản xuất AAB đã ký bởi production upload key:

- Chỉ người/runner được cấp phép, thiết bị bảo mật và kho secret được audit.
- Không commit `keystore.properties` hay file .jks.
- Không đặt password trong command-line history, Gradle arguments hoặc issue.
- Kết quả AAB được xác minh certificate/fingerprint rồi chỉ gửi vào kênh artifact kiểm soát.
- Không chia sẻ private key qua chat/DM/email.
- Ưu tiên release CI protected environment để có logging/audit nhất quán.

### 30.1. Môi trường developer và môi trường CI khác nhau

`local.properties` là file dành cho Android SDK local setup, không phải một **nơi lưu mật khẩu production chuẩn của nhóm**. Dù `.gitignore` ngăn commit nhầm, developer laptop vẫn có nguy cơ malware/backup; CI secret manager và quyền truy cập theo job mang lại khả năng tập trung/quản trị tốt hơn.


## 31. Thiết kế kiểm thử cho đường ký release

Một hệ thống signing tốt cần **kiểm thử về quyền và ranh giới** chứ không chỉ kiểm tra Gradle build xanh. Các bước test có thể dùng **dummy keystore** và **sandbox environment** để tránh chạm production private key.

### 31.1. Những lớp kiểm thử riêng

| Lớp | Cách kiểm | Bằng chứng |
| --- | --- | --- |
| Static workflow review | Parse YAML, policy-as-code, CODEOWNERS | PR không dùng secrets; release ref gate |
| Unit/shell test | Fake/missing env, file decode giả | Fail closed, không dump giá trị |
| Gradle build integration | Dummy JKS + bundleRelease | AGP signing config đúng |
| Signed artifact verification | jarsigner + expected test cert | File có chữ ký đúng upload test key |
| GitHub environment test | Job sandbox có required review | WAITING/approved theo policy |
| OIDC cloud integration | Test identity, restricted IAM | Only allowlisted secret readable |
| Release smoke | Internal track/sandbox app, mock publisher | Version, upload acceptance |
| Supply-chain test | Dependency pins/lockfile & security scan | Không có action/Gradle script unreviewed |
| Incident drill | Rotate dummy key & revoke role | Old credential không dùng được |
| Audit test | Inspect runs/approvals | Who/what/when/ref/manifest |

### 31.2. Test bằng khóa giả

Dùng `test-upload.jks` tạo riêng cho CI test, không dùng cùng alias/private key với production. Lưu `test-upload.jks` trong test fixture được kiểm soát nếu chính sách cho phép, hoặc tạo mới trong sandbox. Mật khẩu test giả không có quyền ký production vẫn không nên làm quen thói quen đưa secrets thật vào Git.

```bash
# Ví dụ tương tác tạo JKS TEST trên máy phát triển:
keytool -genkeypair \
  -keystore test-upload.jks \
  -alias test-upload \
  -keyalg RSA \
  -keysize 3072 \
  -validity 365

# Keytool sẽ hỏi password theo chế độ tương tác.
# Không dùng output này thay upload key đã đăng ký Play.
```

Nếu chạy trên runner CI, cần một cơ chế **không tương tác** an toàn để cấp mật khẩu test; có thể lấy từ test environment secrets hoặc tạo ephemeral test credential ngẫu nhiên **không có quyền production**, không in giá trị ra logs. Không áp dụng nguyên mẫu prompt interactive vào automated workflow.

## 32. Kiểm thử chính sách refs và approvals

### 32.1. Bộ ca ref đơn giản

| Ref/trigger | Commit đã review? | Environment hợp lệ? | Kỳ vọng |
| --- | --- | --- | --- |
| PR fork `feature/foo` | Chưa | Không | Chỉ verify, không sign |
| Push `main` | Đã | Không gọi release | Lint/unit, không sign |
| Push tag `v1.8.0` trỏ main | Đã | Chờ reviewer | Release WAITING |
| Approved `v1.8.0` | Đã | Đã reviewer | Có thể lấy secrets để sign |
| Push tag `v1.8.0-evil` trỏ ngoài main | Không | Dù pattern hợp | Fail ancestry/protection |
| Manual dispatch từ branch feature | Không được phép | Không | Job skip/fail, không sign |
| Dependabot PR | Chưa | Không | Không cần secrets |
| Reusable workflow từ ref không pin | Chưa xác minh | Không đủ bằng chứng | Chặn/fix dependency policy |

### 32.2. “Approved” không phải “đã ký”

Khi environment được duyệt, điều đó chỉ có nghĩa **cho phép job bước vào vùng có secret**. Job sau đó có thể:

- Thiếu một trong bốn secret → fail.
- Decode sai Base64 → fail.
- Dùng sai alias/password → fail.
- Gradle lint/tests fail → không ký.
- Ký xong nhưng certificate sai → chặn upload.
- Bundle đúng nhưng Play publishing chưa được approve → artifact chờ.

Không dùng một boolean `releaseApproved` thay cho toàn bộ chuỗi bước có bằng chứng riêng.

## 33. Kiểm thử shell nạp keystore không rò log

Một bộ shell test chạy **không có bí mật production**, giả lập từng lỗi:

```text
Case K1: ANDROID_UPLOAD_JKS_B64="" -> exit nonzero.
Case K2: STORE_PASSWORD=""      -> exit nonzero.
Case K3: KEY_ALIAS=""           -> exit nonzero.
Case K4: KEY_PASSWORD=""        -> exit nonzero.
Case K5: Base64 không hợp lệ    -> exit nonzero.
Case K6: Base64 decode file 0 B -> exit nonzero.
Case K7: Đúng test JKS+password -> test signing pass.
Case K8: Sai test alias         -> signing fail.
Case K9: Sai test password      -> signing fail.
Case K10: Job build fail giữa chừng -> cleanup step vẫn chạy.
```

### 33.1. Cần assert gì?

- Exit code khác 0 cho mọi case thiếu/sai.
- Log chỉ có **tên biến và thông báo tổng quát**, không chứa giá trị bí mật.
- Không xuất hiện dòng `Using debug signing instead`.
- Không có `*.jks`, `*.keystore`, `keystore.properties`, service credentials trong artifacts/cache.
- Build task debug vẫn hoạt động dù signing vars vắng mặt.
- Release task chỉ pass với **đúng** keystore/certificate test đã được xác nhận.

### 33.2. Tránh test masking bằng cách in key thật

Không “thử GitHub có che secrets không” bằng `echo$ANDROID_UPLOAD_JKS_B64` trong workflow production. Một test masking cần dùng **giá trị giả tuyệt đối** và môi trường sandbox, không có khả năng phát hành.

## 34. Kiểm thử key và certificate

### 34.1. Test signed AAB

Khi có một AAB ký bằng **test upload key**:

1. Xác nhận output path có file và kích thước dương.
2. Chạy công cụ kiểm chữ ký cho AAB.
3. Lấy public certificate fingerprint của artifact.
4. So với expected test certificate fingerprint lưu trong policy test độc lập.
5. Assert **không dùng debug key**; certificate debug khác expected.
6. Xác minh `applicationId`/bundle metadata/versionCode của đúng variant.
7. Lưu checksum SHA-256 artifact và ref SHA/run ID cho truy vết.
8. Không upload test AAB lên Play production.

### 34.2. Test wrong upload key

Nếu `test-upload-2.jks` ký thành công về mặt mật mã nhưng **khác certificate C1 được cho phép**, signing command có thể vẫn exit 0. **Pipeline phải chặn ở bước xác minh fingerprint**, chứ không chờ Play từ chối rồi mới phát hiện. Điều này phân biệt **“chữ ký hợp lệ”** với **“chữ ký bởi đúng private key được tin cậy”**.

## 35. Kiểm thử OIDC theo nguyên tắc deny-by-default

Một trust policy cloud phải trả lời:

- Đúng issuer GitHub Actions?
- Đúng audience cho workload identity?
- Đúng repository **và danh tính repo** nơi có thể kiểm tra?
- Đúng environment `android-production`?
- Đúng ref/branch/tag policy **bằng claim có hỗ trợ**?
- Đúng role với quyền đọc **chỉ upload key secret**?
- TTL đủ ngắn?
- Có logs/audit không chứa JWT/secret?

### 35.1. Ma trận claim test

| Claims/request | Kỳ vọng |
| --- | --- |
| Approved repo + environment + audience | Cho role tối thiểu |
| PR fork repo khác | Deny |
| Branch feature trong cùng repo | Deny |
| Environment staging | Deny production secret |
| Audience lạ | Deny |
| Repo tên giống nhưng ID khác | Deny nếu trust hỗ trợ ID |
| Valid role xin secret khác app | Deny |
| Role đã hết hạn token | Deny |
| Admin cloud credential dài hạn đặt trong CI | Không chấp nhận nếu có OIDC thay thế được |

Đừng thử bằng production private key trong log. Dùng một `canary secret` không nhạy cảm ở sandbox để kiểm tra access policy trước khi bật quyền đọc upload key thật.

## 36. Kiểm thử runner và artifact isolation

### 36.1. Người nào có thể đọc file tạm?

Trên runner Linux, `umask 077` giảm quyền file cho các user khác, nhưng code của **cùng user/job** vẫn có thể đọc. Do đó:

- Chỉ chạy trusted code trong job có secret.
- Không nhận executable artifact từ PR.
- Không để untrusted code chạy sau khi secret được nạp.
- Trên self-hosted runner, dọn workspace/temp và reset runner isolation sau run.
- Không bật debug shell tracing hoặc lưu core dumps chứa memory bí mật.

### 36.2. Duyệt artifact contents

```text
Expected signed-release artifact:
  app-release.aab

Unexpected (FAIL):
  upload-keystore.jks
  keystore.properties
  service-account.json
  runner-env.txt
  gradle-debug.log có password
  full-workspace.zip
```

Một artifact **không có `.jks`** chưa chắc an toàn nếu password bị lưu trong `.properties`, JSON, log, crash dump. Kiểm tra allowlist path và scan content/metadata với fixture giả, chứ không dựa vào filename extension đơn lẻ.

## 37. Kế hoạch kiểm thử theo môi trường

| Môi trường | Công việc | Có production upload key? |
| --- | --- | --- |
| Local dev | Unit/Compose/UI debug tests | Không |
| PR CI | Lint, static analysis, JVM tests | Không |
| Instrumentation device farm | Room/WorkManager/Compose tests | Không |
| Staging signing | Test JKS, test certificate, app staging | Không |
| Protected production signing | Trusted AAB + production upload key | **Có điều kiện** |
| Protected publishing | Submit approved artifact đến đúng Play track | Có identity publish riêng |
| Incident response drill | Reset/revoke dummy creds | Không dùng production để diễn tập |

Android tests về Room, ViewModel, Jetpack Compose, WorkManager/Offline-first có thể chạy trước signing bằng test variants. Không gắn production upload key vào test jobs chỉ vì một instrumentation test cần cài APK: `debug signing`/test key là đủ.


## 38. Ma trận nghiệm thu bảo mật release signing

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| SG01 | PR từ fork không có secrets | Test vẫn chạy, không yêu cầu production key |
| SG02 | PR sửa `build.gradle.kts` | Không chạy trong job được cấp signing secret |
| SG03 | PR sửa workflow release | Cần CODEOWNERS/required review |
| SG04 | `pull_request_target` checkout PR | Không execute PR code với secret |
| SG05 | `workflow_run` nhận PR artifact | Không execute/copy build logic untrusted |
| SG06 | Push main | Test job chỉ có `contents: read` |
| SG07 | Manual dispatch từ feature | Không ký, dù người có write access bấm |
| SG08 | Tag pattern `v*` trỏ outside main | Ref validation fail |
| SG09 | Release tag đã được protect | Chỉ actor ủy quyền có thể tạo/đổi |
| SG10 | Environment chưa approve | Signing job WAITING, secrets chưa được cấp |
| SG11 | Reviewer tự approve bị cấm | Enforce prevent self-review nếu policy hỗ trợ |
| SG12 | Environment không hỗ trợ reviewer | Có approval gate thay thế, không giả có |
| SG13 | Wrong environment name | Secrets thiếu, release fail closed |
| SG14 | Secret `JKS_B64` trống | Fail, không sign bằng debug key |
| SG15 | Store password thiếu | Fail, không in biến |
| SG16 | Key alias thiếu | Fail, không đoán alias |
| SG17 | Key password thiếu | Fail, không in giá trị |
| SG18 | Keystore Base64 invalid | Decode fail, cleanup |
| SG19 | Binary file 0 B | Fail `test -s` |
| SG20 | Wrong alias/password | Signing fail với thông báo không leak |
| SG21 | Wrong but valid upload key | Fingerprint allowlist fail |
| SG22 | Secret Base64 committed | Treat as leak, rotate, purge exposure |
| SG23 | `.gitignore` thêm sau commit | Không coi đã loại lịch sử |
| SG24 | `GITHUB_TOKEN` write quá rộng | Giảm per-job permissions |
| SG25 | Repository secret được dùng ở mọi job | Chuyển vào protected environment |
| SG26 | Organization secret allowed all repositories | Giới hạn allowed repos |
| SG27 | Reusable workflow nhận `secrets: inherit` | Review scope, truyền explicit |
| SG28 | Third-party Action dùng mutable tag | Lockfile/full verified SHA |
| SG29 | Build plugin từ PR chưa review | Không chạy với signing secret |
| SG30 | Gradle wrapper không kiểm tra integrity | Validate source/checksum |
| SG31 | `set -x` khi ký | Cấm/tránh in secret |
| SG32 | Dùng `echo$PASSWORD` debug | Không log giá trị |
| SG33 | Secrets bị biến đổi qua Base64/hex | Không tin masking tự che |
| SG34 | `upload-artifact path: .` | Fail policy, chỉ allowlist AAB |
| SG35 | `actions/cache` chứa keystore | Fail policy, tách cache |
| SG36 | Self-hosted persistent shared runner | Tách hoặc ephemeral/reimage |
| SG37 | Cleanup chạy khi Gradle fail | `if: always()` và runner isolation |
| SG38 | GitHub-hosted runner ephemeral | Vẫn review Actions/Gradle và secrets |
| SG39 | OIDC job không có `id-token: write` | Không thể yêu cầu GitHub OIDC JWT |
| SG40 | OIDC trust policy wildcard repo | Deny/harden repository/environment |
| SG41 | OIDC audience không khớp | Cloud denies exchange |
| SG42 | Cloud role đọc tất cả secrets | Scope đúng upload key secret |
| SG43 | JWT/token hết hạn | Deny/re-auth, không cache vô hạn |
| SG44 | KMS/remote signer chưa tích hợp AGP | Không giả URI = keystore file |
| SG45 | AAB signed nhưng certificate sai | Chặn publish dù jarsigner pass |
| SG46 | `apksigner` dùng cho AAB | Thay bằng JAR/AAB verification |
| SG47 | Ký đúng AAB nhưng chưa publish | Job complete sign, publish gate riêng |
| SG48 | Play publisher có quyền owner | Thu hẹp app/track/action scope |
| SG49 | Mất upload key | Thực hiện upload-key reset qua Play Console |
| SG50 | Upload key nghi bị lộ | Stop, audit, reset, rotate và retest |

**Bài nghiệm thu hoàn thành khi** không có đường từ untrusted input tới release secret, code/signing policy được bảo vệ, artifact đúng certificate được xác minh, người không có quyền không thể bypass gate, và có quy trình revoke/recovery. Một job xanh nhưng vô tình in/upload private key vẫn **FAIL**.

## 39. Bài thực hành: ai được phép nhận khóa ký và khi nào?

### 39.1. Dữ kiện cho mỗi ca độc lập

Nhóm Notes Offline giả định có:

| Thuộc tính | Giá trị |
| --- | --- |
| GitHub repository | `acme-notes/android-app` |
| Protected main branch | `refs/heads/main` |
| Release tags | `refs/tags/v*` với tag rules hạn chế actor |
| Protected environment | `android-production` |
| Required reviewers | Một maintainer khác người tạo release (giả định plan hỗ trợ) |
| Signing secrets | Bốn tên `ANDROID_UPLOAD_...` ở phần 11 |
| Play App Signing | Đã bật, có **upload certificate C1** |
| Expected AAB | `app/build/outputs/bundle/release/app-release.aab` |
| CI PR | `verify.yml` không nhận signing secrets |
| CI release | `release-sign.yml`, có ref validation/approval |
| Credentials Cloud | OIDC role hẹp, khi ca đề cập |
| Ghi chú về thời gian | T0/T1 là thứ tự sự kiện trong test, không cần đồng hồ thật |

**Quy tắc chung:** Mỗi ca **A–M** độc lập và **bắt đầu lại từ cấu hình trên**. Các thay đổi trong ca F không được tự lan sang ca G, v.v. Không có bí mật thật nào được sử dụng trong đề. Khi ca không nhắc tới Play publishing, **chỉ** đang nói ký AAB, không tự suy rằng đã phát hành.

### 39.2. Ca A — pull request từ fork

```text
T0 Contributor gửi PR-246 từ fork.
   PR sửa NoteRow.kt và build.gradle.kts.
T1 GitHub chạy verify.yml: lintDebug/testDebugUnitTest.
T2 Contributor mở log PR, thử tìm ký production.
Không có release job được gọi.
```

**Hỏi:**

1. PR này có cần nhận `ANDROID_UPLOAD_JKS_B64` không?
2. Vì sao không được dùng production signing key ngay cả khi PR test cần build APK?
3. `permissions` tối thiểu của job chỉ checkout/test là gì?
4. Nếu PR sửa Gradle script, nguy cơ gì xảy ra nếu sau đó ký release trên chính code PR khi chưa review?

### 39.3. Ca B — tag tên đúng nhưng commit không hợp lệ

```text
T0 Actor tạo tag "v1.8.0-try" tại commit X.
T1 Commit X nằm trên feature branch,
   KHÔNG là ancestor của origin/main.
T2 Release workflow có push tags: ["v*"].
T3 Environment allowed pattern "v*".
T4 Job chạy ref validation trước decode secret.
```

**Hỏi:**

5. Chỉ nhìn `v*` đã đủ tin tưởng commit không?
6. Test `git merge-base --is-ancestor X origin/main` trả gì?
7. Bước đúng trước khi restore keystore là gì?
8. Phòng vệ nào phải có thêm ngoài kiểm tra ancestry tại workflow?

### 39.4. Ca C — environment đang chờ reviewer

```text
T0 Tag v1.8.0 trỏ commit approved main.
T1 Signing job yêu cầu environment android-production.
T2 Reviewer chưa approve (job WAITING).
T3 Reviewer hợp lệ approve, job mới bắt đầu.
T4 Gradle build/test pass, runner nạp keystore.
```

**Hỏi:**

9. Tại T2, runner job đã được nhận secrets chưa?
10. Sau T3, environment approval có đồng nghĩa artifact đã ký xong không?
11. Tại sao cần ngăn self-review nếu quy trình đòi hai người kiểm?
12. Cần audit những trường nào của lần release này?

### 39.5. Ca D — secret thiếu một thành phần

```text
Environment đã approve đúng ref.
ANDROID_UPLOAD_JKS_B64          = valid
ANDROID_UPLOAD_STORE_PASSWORD   = empty
ANDROID_UPLOAD_KEY_ALIAS        = "upload"
ANDROID_UPLOAD_KEY_PASSWORD     = valid
CI gặp script validate env trước base64 decode.
```

**Hỏi:**

13. Script phải exit thành công hay thất bại?
14. Log nên chứa gì và không được chứa gì?
15. Có được fallback sang debug signing để workflow xanh không?
16. Job PR verify.yml có cần thất bại vì secret production trống không?

### 39.6. Ca E — decode hợp lệ chưa chắc đúng upload key

```text
Subcase E1: JKS_B64 là chuỗi không hợp lệ.
Subcase E2: B64 decode được JKS nhưng alias sai.
Subcase E3: B64 decode được JKS, ký thành công,
            nhưng certificate C2 != C1 trong Play.
```

**Hỏi:**

17. E1 fail ở bước nào?
18. E2 fail ở bước nào?
19. E3 có thể `jarsigner -verify` pass không?
20. E3 phải bị chặn bằng kiểm tra nào trước publish?

### 39.7. Ca F — commit Base64 và thêm .gitignore

```text
T0 Một người commit upload-keystore.jks.b64
   và keystore.properties (có password) lên Git.
T1 Họ xóa file ở commit mới.
T2 Họ thêm .gitignore.
T3 Họ nói "đã sạch, không cần rotate".
```

**Hỏi:**

21. Base64 có bảo vệ private key không?
22. Thêm .gitignore có xóa Git history cũ không?
23. Đội cần xử lý incident như thế nào?
24. Vì sao xóa commit/bảo vệ log không thay thế rotation?

### 39.8. Ca G — `pull_request_target` checkout PR và chạy Gradle

```text
Base repository có workflow:
  on: pull_request_target
  checkout ref=PR.head.sha
  run ./gradlew tasks
  env: RELEASE_PASSWORD from GitHub secret
PR thay đổi build.gradle.kts của contributor.
```

**Hỏi:**

25. Ranh giới trust nào bị phá?
26. Có cần in password ra Logcat/GitHub log mới là bị lộ không?
27. Pattern an toàn cho workflow nhận PR từ fork là gì?
28. Nếu cần `pull_request_target` để gắn label, nên hạn chế chức năng thế nào?

### 39.9. Ca H — shared self-hosted runner

```text
Runner R là self-hosted persistent.
T0 PR untrusted chạy trên R, có quyền ghi workspace.
T1 Release approved chạy trên chính R, restore JKS.
T2 Job release gọi rm -f khi xong.
CI cache cũng bao gồm toàn thư mục workspace.
```

**Hỏi:**

29. Vì sao dù release có reviewer vẫn có nguy cơ?
30. `rm -f` có chứng minh đã xóa sạch mọi bản sao không?
31. Nên thay đổi runner isolation và cache ra sao?
32. Có thể chỉ dùng `umask 077` là đủ chống PR độc hại không?

### 39.10. Ca I — OIDC policy quá rộng

```text
Cloud trust policy:
  issuer đúng GitHub,
  audience đúng,
  repository pattern = acme-notes/*,
  environment/ref không kiểm tra.
Cloud role có quyền đọc tất cả secrets.
PR trên một repo khác được phép xin OIDC token.
```

**Hỏi:**

33. `id-token: write` tự cấp quyền đọc cloud secret không?
34. Những claim/policy nào cần thu hẹp?
35. IAM trên Secret Manager phải thu hẹp đến mức nào?
36. OIDC có bảo đảm Gradle job độc hại không exfiltrate JKS không?

### 39.11. Ca J — mất upload key

```text
App dùng Play App Signing:
  Google quản lý app signing key AS1.
  CI dùng upload key U1, cert C1.
T0 Keystore U1 bị mất hoặc nghi bị lộ.
T1 Team tạo U2 và cập nhật ngay GitHub secrets.
T2 Chưa hề đăng ký certificate U2 với Play.
```

**Hỏi:**

37. AAB ký U2 có đương nhiên được Play chấp nhận không?
38. Cần thực hiện thủ tục gì ở Play Console?
39. Reset upload key có tự đổi app signing key AS1 không?
40. Nếu chỉ Play publishing token bị lộ (không phải U1), có phải reset U1 ngay không?

### 39.12. Ca K — ký đúng định dạng và kiểm tra đúng certificate

```text
CI tạo:
  app-release.aab (AAB ký bằng key U2)
  app-release.apk (APK ký bằng debug key D1)

C1 là upload certificate kỳ vọng đã đăng ký Play.
C2 là certificate U2, khác C1.
CI chỉ chạy jarsigner -verify app-release.aab.
```

**Hỏi:**

41. `jarsigner -verify` pass có chứng minh C2 == C1 không?
42. Dùng công cụ gì kiểm chữ ký APK?
43. Muốn xác nhận ký đúng upload key, cần phép so nào?
44. Checksum SHA-256 của AAB có tự chứng minh đúng certificate không?

### 39.13. Ca L — ký AAB và Play publish là hai quyền khác

```text
T0 Release job đã tạo AAB ký C1.
T1 QA muốn upload internal testing track.
T2 Một developer không có Play release quyền
   muốn tự chuyển sang production rollout.
T3 Token publisher hiện đang có quyền owner
   trên tất cả apps trong Play developer account.
```

**Hỏi:**

45. Việc ký xong đã cho phép production rollout chưa?
46. Nên giới hạn Play publishing identity thế nào?
47. Vì sao cần tách gate internal upload và production promotion?
48. Những bằng chứng release/audit nào cần giữ?

### 39.14. Ca M — Actions tag và Gradle plugin không được khóa

```text
Release tag đúng, reviewer đã approve.
Workflow dùng actions/some-action@v1 (mutable tag).
build.gradle.kts tải plugin từ nguồn mới,
không có dependency verification/pin.
Bước test vẫn pass.
```

**Hỏi:**

49. Khi environment đã approve, code từ Action/plugin có thể làm gì với secret trong job?
50. Khóa Actions dependencies theo cách nào?
51. Ngoài Actions, nhóm cần review/khóa những build inputs nào?
52. Chỉ có test pass và không in password có đủ kết luận an toàn không?


## 40. Đáp án chi tiết cho bài thực hành

<details>
<summary>Xem lời giải cho 13 tình huống độc lập và 52 câu hỏi</summary>

**1.** Không. PR fork chỉ cần chạy lint, unit tests, debug build. Nó **không** cần `ANDROID_UPLOAD_JKS_B64` hoặc mật khẩu production.

**2.** Test APK có thể ký bằng **debug/test key**; production upload key là capability phát hành không liên quan tới kiểm thử. Cho mọi PR key sẽ trao quyền nhạy cảm cho mã chưa review.

**3.** `permissions: contents: read` cho checkout (và các quyền bổ sung đúng mức nếu job thực sự dùng). Không cấp `contents: write`/`id-token: write` cho verify mặc định.

**4.** PR có thể thay `build.gradle.kts`/plugins/scripts để đọc biến môi trường, file keystore, token và gửi tới endpoint ngoài. Mã độc không cần hiện lên UI/log.

**5.** Không. Pattern tag `v*` chỉ lọc **tên ref**; không chứng minh commit đã review hoặc người tạo tag có quyền.

**6.** Trả **exit code khác 0** vì X không là ancestor của `origin/main`. Trong shell sample, release job phải fail trước restore/bundle.

**7.** Chặn run nếu ref không thuộc lịch sử được chấp thuận, không khởi chạy Gradle từ commit đó dưới secret. Validate trước khi decode keystore; **environment/allowed refs** cũng phải ngăn ref không đáng tin tiếp cận job.

**8.** Protect tag creation/update/delete, branch protection/CODEOWNERS, environment allowed branches/tags, reviewer kiểm commit SHA và action/build script changes. Ancestry là **defense in depth**, không thay governance.

**9.** Chưa. Khi protected environment đang chờ reviewer, job chưa vượt gate và environment secrets chưa cấp cho job.

**10.** Không. T3 chỉ **cho phép bắt đầu job** có quyền nhận secret. Sau đó validation, Gradle build, signing và certificate verification vẫn có thể fail.

**11.** Khi cần quy tắc hai người, self-review làm mất separation of duties. Bật `prevent self-review` theo plan hỗ trợ để người yêu cầu không tự duyệt.

**12.** Ghi repository, workflow/commit SHA, tag/ref, actor trigger, reviewer/approval time, environment, build/run ID, artifact checksum, certificate fingerprint và publish decision/track; **không ghi secret value**.

**13.** Phải **fail**: store password trống, không đủ keystore credentials. GitHub secret không có có thể được nội suy thành chuỗi rỗng; bước validation bắt lỗi đó.

**14.** Log có thể ghi `Missing signing setting: ANDROID_UPLOAD_STORE_PASSWORD` và exit code; **không** in mật khẩu, Base64 keystore, toàn bộ `env` hay stack debug chứa secret.

**15.** Không. Fallback sang debug key tạo artifact không phải production release. Job phải fail closed và cho người có quyền sửa config/retry.

**16.** Không. `verify.yml` đã được thiết kế không cần production secret; nó phải chạy được lint/tests cho PR dù release environment chưa cấu hình.

**17.** E1 fail ở `base64 --decode` hoặc file validation do input không hợp lệ. Pipeline phải không tiếp tục Gradle signing.

**18.** E2 có thể qua `test -s` nhưng fail khi Gradle/JDK signing tìm alias/private key không đúng. Không cố đoán alias hoặc in password.

**19.** Có thể. `jarsigner -verify` chứng minh chữ ký đúng định dạng/cryptographic verification, không tự chứng minh signer C2 là **expected upload certificate C1**.

**20.** So fingerprint public certificate của artifact/key signer với **expected C1 từ nguồn tin cậy độc lập** (ví dụ Play Console/approved inventory), fail nếu khác trước bước publish.

**21.** Không. Base64 chỉ **encoding**, mọi người có chuỗi có thể decode private keystore; thêm password trong Git còn nghiêm trọng hơn.

**22.** Không. `.gitignore` ngăn Git track file **mới/chưa track** theo rule, không xóa commits/tags/cache/forks có file trong lịch sử.

**23.** Tạm dừng signing, điều tra phạm vi lộ, disable/revoke liên quan, yêu cầu reset upload key khi cần, rotate passwords/credential, rà artifacts/logs/history, kiểm Play Console, ghi incident report và sửa workflow/policy.

**24.** Bí mật từng xuất hiện ở nơi không tin cậy có thể đã bị copy. Xóa commit và che log chỉ giảm lộ tiếp; **không làm private key bị lộ trở nên bí mật lại**.

**25.** Workflow `pull_request_target` có quyền/ngữ cảnh base nhưng chạy **Gradle script từ PR head** trong job được cấp secret. Đó là untrusted code execution inside privileged job.

**26.** Không. Mã Gradle có thể gửi secret qua HTTP/network, tạo artifact riêng, hoặc khai thác credential; không cần in password ở GitHub logs.

**27.** Dùng `pull_request` với `permissions: contents: read`, no release secrets và debug/test variants; protected release workflow checkout SHA reviewed riêng.

**28.** Nếu dùng `pull_request_target` chỉ để gắn label/comment, tránh checkout/execution mã PR, chỉ dùng metadata được xử lý như untrusted input, giới hạn token quyền cần thiết và không truyền release secrets.

**29.** PR untrusted có thể để lại process/file/cached script/monitor trên **runner persistent** rồi quan sát/đọc private key khi release job sau chạy, dù release có reviewer.

**30.** Không. `rm -f` xóa path hiện tại, không bảo đảm snapshots/backups/caches/disk remnants đã mất. Runner persistent cần reset/reimage và isolation.

**31.** Tách PR khỏi runner ký production; ưu tiên ephemeral hosted hoặc ephemeral self-hosted isolated, chính sách reimage/egress; không cache toàn workspace/temp/secret và khóa phạm vi cache.

**32.** Không. `umask 077` hạn chế user khác đọc file mới, nhưng code chạy **cùng user**/process có thể đọc; attacker trước đó trên runner có thể có nhiều cách tồn tại/quan sát.

**33.** Không. `id-token: write` cho phép yêu cầu OIDC JWT của GitHub. Cloud STS/IAM **vẫn quyết định** có cấp role hay cho đọc secret không.

**34.** Thu hẹp issuer, audience, repository chính xác (và repo ID nếu hỗ trợ), environment `android-production`, approved ref/workflow claims theo provider, hạn chế subject không wildcard, enforce allowed branches/tags.

**35.** Cho role đúng quyền **read một upload key secret của app Notes**, không có `secrets.*`, không có quyền admin/rotate/mọi project; TTL ngắn, audit requests.

**36.** Không. OIDC tránh lưu service account JSON dài hạn nhưng **không** bảo vệ private key sau khi nó được cấp cho job và code Gradle độc hại đọc/đẩy nó ra mạng. Cần trusted source/runner/egress controls.

**37.** Không. Play đang kỳ vọng upload certificate C1; U2 khác nên có thể bị từ chối dù bundle được ký hợp lệ bằng U2.

**38.** Tạo/register upload key mới qua quy trình **reset upload key trong Play Console**, chờ thay đổi được chấp nhận, cập nhật secret của môi trường protected rồi verify fingerprint/submit.

**39.** Không. **Upload-key reset** không tự đổi app signing key AS1 Google dùng ký APK phân phối, khi cấu hình Play App Signing như đề.

**40.** Không mặc định. Nếu chỉ publisher token lộ, revoke/rotate token, audit upload/track operations và giảm quyền. Chỉ reset U1 khi private upload key hoặc passwords thật sự có nguy cơ bị lộ, hoặc policy incident của tổ chức yêu cầu.

**41.** Không. `jarsigner -verify` có thể pass chữ ký C2; vẫn cần đối chiếu C2 với expected C1.

**42.** Dùng `apksigner verify --print-certs app-release.apk` cho APK. AAB dùng JAR signature verification (ví dụ `jarsigner`), không dùng `apksigner` trực tiếp cho AAB.

**43.** Lấy signer certificate fingerprint của AAB/keystore được CI dùng và so **expected C1 được xác nhận độc lập**; kiểm package/version và policy artifact.

**44.** Không. SHA-256 digest giúp xác định file có bị thay sau khi đo và truy vết run, **không tự nói ai ký file hoặc certificate nào được phép**. Một AAB sai key cũng có digest.

**45.** Chưa. Ký AAB chỉ hoàn thành capability signing; upload internal/production và rollout phải theo quyền/policy/gate riêng.

**46.** Giới hạn Play identity theo **app, track, operations cần thiết**. Không dùng quyền owner/admin trên mọi apps để đăng internal track nếu không bắt buộc.

**47.** Internal testing có đối tượng/rủi ro khác production. Tách gate để QA smoke/validate trước, reviewer/maintainer riêng phê duyệt production rollout và tránh một lỗi workflow lan tới mọi user.

**48.** Ghi run ID, source SHA/tag, reviewer, môi trường, artifact digest, signer upload cert, versionCode/versionName, Play app/track, người/identity publish, thời điểm, staged rollout, lỗi và tình trạng release.

**49.** Actions/Gradle code chạy trong privileged job có thể truy cập những secrets được inject vào step/process, file keystore đã decode, GITHUB_TOKEN/quyền job, và gửi dữ liệu ra mạng. Reviewer gate không tự kiểm Action/plugin bị thay ở tag mutable.

**50.** Dùng **workflow dependency lockfile** theo GitHub hoặc **full verified commit SHA pins**; review cập nhật. Với reusable workflows, pin ref riêng theo hướng dẫn.

**51.** Review/khóa Gradle wrapper JAR/distribution, AGP/Kotlin plugins, `settings.gradle.kts`, `build.gradle.kts`, `buildSrc`/convention plugins, dependency verification và source của third-party code được chạy trong build.

**52.** Không. Test pass không bảo đảm build chain không exfiltrate secret; không in password cũng không ngăn HTTP exfil. Cần lock/review dependency, runner isolation, least privilege, artifact inspection, approval và certificate verification.

</details>

## 41. Áp dụng nguyên tắc vào GitLab CI, Jenkins và hệ thống khác

Ví dụ chi tiết dùng GitHub Actions để giải thích rõ. Những nguyên lý **không phụ thuộc nhà cung cấp**:

| Yêu cầu | GitHub Actions | GitLab CI | Jenkins |
| --- | --- | --- | --- |
| Protected release context | Environments + branch/tag rules | Protected branches/tags/environments | Protected pipeline/job approval/role permissions |
| Secrets | Environment secrets | Protected/masked variables hoặc external secret manager | Credentials store, folder/job-scoped credentials |
| Runner isolation | Hosted ephemeral / self-hosted ephemeral | Dedicated/protected runners, ephemeral executors | Isolated agents, short-lived pods/VMs |
| Token scope | `GITHUB_TOKEN permissions` | Job token permissions/allowlists | Service account/credentials bindings |
| Approval | Required reviewers (nếu plan hỗ trợ) | Protected environments/deployment approvals theo edition | Input gate/approval policies |
| Cloud short-lived identity | GitHub OIDC | GitLab OIDC JWT/job identity | Workload identity plugin/mTLS/OIDC theo setup |
| Artifact | Upload approved AAB only | Artifact paths/retention | ArchiveArtifacts allowlist |
| Audit | Run/environment/deployment logs | Pipeline/job/deploy audit | Build/credentials/deploy audit |

**Không được copy cú pháp GitHub `secrets.FOO` sang GitLab/Jenkins.** Mỗi nền tảng có cách nạp credentials và boundary khác nhau. Mức bảo vệ và tính năng tùy gói/phiên bản/thiết lập; cần kiểm tra tài liệu nhà cung cấp trước khi bật production.

### 41.1. Những điểm cốt lõi luôn giữ

1. Untrusted PR/test job **không** được nhận signing secrets.
2. Release phải được allowlist ref + review.
3. File keystore không nằm trong source/caches/artifacts.
4. Secrets chỉ cấp cho job/step cần dùng và tối thiểu.
5. Private key không có mặt trong logs hoặc command-line arguments.
6. Mã chạy cùng secret (build scripts/dependencies) phải được review/pin.
7. AAB phải ký bằng **đúng upload certificate**, không chỉ “ký thành công”.
8. Publishing quyền riêng và có approval, rotation/revoke/audit.

## 42. Checklist bảo mật trước khi bật release CI

### 42.1. Khóa và secret storage

- [ ] Xác định Play App Signing đã bật và upload key riêng với app signing key.
- [ ] Không có private key trong repository, history, issue/chat hoặc test fixtures công khai.
- [ ] Không có store/key password trong `build.gradle.kts`, `gradle.properties` committed.
- [ ] Bốn secret riêng được lưu trong protected environment hoặc secret manager được duyệt.
- [ ] Nếu dùng JKS Base64, hiểu rõ Base64 không mã hóa; kích thước trong giới hạn.
- [ ] Keystore backup/recovery được audit và giới hạn người đọc.
- [ ] Có expected upload certificate SHA-256 fingerprint từ nguồn tin cậy độc lập.
- [ ] Người quản trị secrets không đồng thời dễ dàng sửa/bypass mọi workflow/publish gates nếu chính sách yêu cầu separation of duties.
- [ ] Access log của secret manager được bật, retention và alert phù hợp.
- [ ] Có quy trình rotate/revoke khi nhân sự rời nhóm hoặc credential bị lộ.

### 42.2. CI triggers và permissions

- [ ] PR workflow không tham chiếu production signing secrets.
- [ ] PR from forks/Dependabot chạy được không cần signing vars.
- [ ] Không dùng `pull_request_target` để checkout/execute PR code với quyền cao.
- [ ] Không execute artifacts/scripts từ PR qua privileged `workflow_run`.
- [ ] `permissions: contents: read` là mặc định cho verify/sign jobs chỉ đọc.
- [ ] Chỉ job cần OIDC mới được `id-token: write`.
- [ ] Release ref có branch/tag allowlist; tag creation/update được bảo vệ.
- [ ] Commit SHA được kiểm tra thuộc ref/source được review.
- [ ] Release environment thực sự tồn tại, giới hạn refs.
- [ ] Required reviewers/prevent self-review có thật theo gói repo, hoặc có gate khác.
- [ ] Workflow, `build.gradle.kts`, `settings.gradle.kts`, `buildSrc` có CODEOWNERS/review policy.
- [ ] Actions dùng lockfile hoặc full verified SHA pins.
- [ ] Gradle wrapper, AGP, Kotlin/plugins/dependencies được pin/validate nguồn.
- [ ] Không tăng token scopes chỉ để “build chạy cho được”.

### 42.3. Runner và thực thi secrets

- [ ] Production signing không cùng persistent runner với PR untrusted.
- [ ] Runner ephemeral/isolation/reimage policy được kiểm chứng.
- [ ] No `set -x`, `printenv`, debug dumps hoặc build scans chứa secrets.
- [ ] Mọi missing secret fail closed, không fallback debug key.
- [ ] Keystore restore vào `RUNNER_TEMP` ngoài source tree.
- [ ] File permissions chặt; file JKS không có trong Git/caches.
- [ ] Secrets env chỉ vào steps thực sự cần.
- [ ] Cleanup chạy cả khi build fail; không xem cleanup là bảo vệ duy nhất.
- [ ] Không dùng shared cache/artifact chứa plaintext signing material.
- [ ] Bất kỳ external secret retrieval đều qua TLS/identity/policy hợp lệ.
- [ ] Nếu dùng OIDC, cloud policy giới hạn issuer/audience/repo/env/ref như provider hỗ trợ.
- [ ] Cloud role chỉ đọc tài nguyên upload key được ủy quyền, TTL ngắn.
- [ ] No long-lived cloud service account JSON trong repo nếu OIDC đáp ứng nhu cầu.

### 42.4. Artifact, verify và publishing

- [ ] Build đúng `bundleRelease`, package/versionCode/versionName.
- [ ] AAB output tồn tại, không rỗng và được ký thành công.
- [ ] Chữ ký/certificate đối chiếu expected upload certificate.
- [ ] `jarsigner` dùng cho AAB, `apksigner` cho APK.
- [ ] SHA-256 digest + source SHA + run ID được ghi vào release record.
- [ ] Artifact allowlist chỉ AAB/metadata public được phép, không upload full workspace.
- [ ] Artifact retention/đối tượng download được hạn chế.
- [ ] Việc publish Play dùng identity riêng với app/track permissions tối thiểu.
- [ ] Production rollout có approval riêng khi policy yêu cầu.
- [ ] Có smoke tests Android (Room, WorkManager, Compose, offline) trước signing/publishing.
- [ ] Nếu kỳ vọng phát hành không thành công, CI không tự động tiếp tục sang track khác.

### 42.5. QA và ứng phó sự cố

- [ ] Có test missing/sai bốn signing vars.
- [ ] Có test Base64 invalid, zero-byte và keystore wrong alias/password.
- [ ] Có test đúng certificate C1, sai certificate C2.
- [ ] Có test PR fork, manual dispatch feature, tag ngoài main, environment pending.
- [ ] Có test OIDC denied cho repo khác/audience sai.
- [ ] Có kiểm tra artifacts/caches không chứa keystore/password/token.
- [ ] Có test cleanup khi Gradle job fail.
- [ ] Có kiểm tra current Actions/dependency lockfiles trước mỗi release.
- [ ] Có runbook tạm dừng release, revoke, audit và Play upload-key reset.
- [ ] Người phê duyệt có quy trình kiểm SHA/diff/release summary.
- [ ] Không in secret thật để “test GitHub log masking”.
- [ ] Không tự nhận pipeline thành công đồng nghĩa đã hoàn tất Content QA, đã publish hoặc mọi user an toàn.


## 43. Tài liệu tham khảo chính thức và phạm vi áp dụng

### 43.1. Android signing và Gradle

- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): app signing key vs upload key, Play App Signing, certificates, reset upload key.
- [Android Developers — Gradle tips and recipes](https://developer.android.com/build/gradle-tips): signing configuration, đưa dữ liệu ký ra khỏi build scripts, dùng keystore properties.
- [Android Developers — Build from the command line](https://developer.android.com/build/building-cmdline): `assembleRelease`/`bundleRelease` và cấu hình `signingConfigs` cho build variants.
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner): verify chữ ký APK và certificate; khác chữ ký JAR/AAB.
- [Android Developers — App Bundle](https://developer.android.com/guide/app-bundle): cấu trúc AAB, chuyển thành APK splits qua Google Play.
- [Gradle — Working with environment variables](https://docs.gradle.org/current/userguide/build_environment.html): dùng biến môi trường và Gradle Providers đúng cách.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): kiểm tra integrity của Gradle dependencies.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): kiểm soát wrapper và distribution.

### 43.2. GitHub Actions secrets, environments và bảo mật workflow

- [GitHub Docs — Secrets](https://docs.github.com/en/actions/concepts/security/secrets): các loại secret, phạm vi và giới hạn masking.
- [GitHub Docs — Using secrets in workflows](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): `secrets` context, fork/Dependabot, command-line secrets và OIDC.
- [GitHub Docs — Understanding secret types](https://docs.github.com/en/code-security/reference/secret-security/secret-types): repository/organization/environment secrets và quyền.
- [GitHub Docs — Manage environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments): allowed branches/tags, required reviewers, prevent self-review, plan restrictions.
- [GitHub Docs — Review deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments): môi trường WAITING, duyệt/từ chối, quyền sau approval.
- [GitHub Docs — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): untrusted input, pin actions, token scope, secret exfiltration/supply chain.
- [GitHub Docs — Workflow dependency lockfiles](https://docs.github.com/en/actions/concepts/security/workflow-dependency-lockfiles): khóa Actions và transitive dependencies theo verified commits.
- [GitHub Docs — GITHUB_TOKEN permissions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication): `permissions`, giảm quyền workflow/job.
- [GitHub Docs — Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows): `pull_request`, `pull_request_target`, `push`/tags, `workflow_dispatch`, `workflow_run`.
- [GitHub Docs — Reuse workflows](https://docs.github.com/en/actions/how-tos/sharing-automations/reuse-workflows): `workflow_call`, truyền secrets explicit, permissions và trust boundaries.

### 43.3. OIDC và secret manager

- [GitHub Docs — OIDC in cloud providers](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-cloud-providers): trao đổi OIDC token lấy cloud short-lived credentials.
- [GitHub Docs — OIDC reference](https://docs.github.com/en/actions/reference/security/oidc): `id-token: write`, claims, audience, subject, trust policy.
- [GitHub Docs — OIDC in Google Cloud](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-google-cloud-platform): Workload Identity Federation setup với GitHub.
- [Google Cloud — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation): trao identity CI lấy quyền ngắn hạn theo policy.
- [Google Cloud — Secret Manager access control](https://cloud.google.com/secret-manager/docs/access-control): quyền theo secret/resource và audit.
- [Google Cloud — Key Management Service](https://cloud.google.com/kms/docs): quản lý signing keys, khác việc xuất file JKS cho AGP.

### 43.4. Hệ thống CI khác và bối cảnh sản phẩm

- [GitLab Docs — CI/CD variables](https://docs.gitlab.com/ci/variables/): protected variables, masked variables, scope và external secrets.
- [GitLab Docs — Protected environments](https://docs.gitlab.com/ci/environments/protected_environments/): kiểm soát quyền deploy.
- [Jenkins — Credentials Binding](https://www.jenkins.io/doc/pipeline/steps/credentials-binding/): nạp credentials vào pipeline và rủi ro môi trường/script.
- [Google Play Android Developer API](https://developers.google.com/android-publisher): API tracks, edits, app publishing.
- [Android Developers — Test your app](https://developer.android.com/training/testing): unit/instrumented tests, liên kết CI quality gates.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background sync ở ứng dụng phát hành; không phải nơi chứa release signing key.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): dữ liệu cục bộ/outbox phải được kiểm thử trước khi ship.

**Lưu ý về phiên bản:** Tính năng environment reviewers, workflow dependency lockfiles, các cơ chế OIDC và giới hạn secret phụ thuộc **nhà cung cấp, gói tài khoản, phiên bản và cấu hình**. Khi áp dụng vào dự án thật, kiểm tra tài liệu hiện hành và policy tổ chức thay vì coi workflow minh họa là một cấu hình đã sẵn production-ready.

## 44. Tổng kết: bí mật chỉ nên đi qua một cửa có kiểm soát

Trong Android CI/CD, **khả năng ký ứng dụng** là quyền nhạy cảm tương đương việc tạo ra artifact mà cửa hàng có thể chấp nhận làm bản cập nhật. Để giữ quyền này an toàn:

1. **Phân biệt đúng khóa:** Play App Signing dùng app signing key của Google và upload key do nhà phát triển/CI quản lý. Đừng đưa private app signing key vào CI nếu không có lý do/phạm vi đặc biệt.
2. **Tách kiểm thử khỏi ký:** PR/fork chạy lint/unit/Compose/Room/WorkManager tests không có production secrets. Release chỉ build từ code được review.
3. **Dùng protected environment:** secrets có scope job, allowed refs, reviewer/approval và governance theo gói thực tế; tag pattern không thay branch/tag protection.
4. **Cấp đúng lúc, đúng chỗ:** JKS/credential chỉ vào runner signing được cô lập, biến môi trường/secret manager; không vào source, Gradle logs, caches hoặc artifacts.
5. **Giảm quyền:** `GITHUB_TOKEN` thường chỉ `contents: read`, OIDC chỉ ở job cần cloud, cloud role chỉ đọc key đúng app, Play publisher không có quyền owner khi không cần.
6. **Chỉ chạy code tin cậy:** Actions/Gradle/wrapper/dependencies được review và khóa; không thực thi PR head hoặc untrusted artifacts trong job có private key.
7. **Xác minh đúng đầu ra:** `bundleRelease` pass là chưa đủ; cần chữ ký hợp lệ **và đúng upload certificate**, đúng app/version, checksum/ref/run ID và publish approval riêng.
8. **Có đường phục hồi:** thiếu secret thì fail closed; nghi lộ thì pause/audit/revoke/rotate; mất upload key thì theo quy trình reset trong Play Console, không đơn thuần đổi tệp CI.

**Một release pipeline đáng tin không phải pipeline “biết tất cả secrets và build thành công”. Đó là pipeline mà những người, commit và job không được phép không thể lấy bí mật; còn job đã được cho phép chỉ nhận quyền tối thiểu trong thời gian cần thiết, ký đúng artifact, cung cấp bằng chứng kiểm chứng và dừng an toàn khi bất kỳ điều kiện nào không đạt.**

