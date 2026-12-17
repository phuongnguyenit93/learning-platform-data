# Xác minh cùng một mã nguồn tạo ra bản thử có thể nhận diện

## Mục tiêu học tập

Bài thuộc chương **Tích hợp liên tục** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: viết ứng dụng Android bằng Kotlin/Jetpack Compose, tổ chức ViewModel và luồng dữ liệu, lưu ghi chú bằng Room, đồng bộ offline-first với WorkManager, kiểm thử và phát hành qua Google Play.

Chủ đề là **chứng minh bản thử Android cụ thể được tạo từ commit nào, ở lần CI nào, theo biến thể nào, và giúp QA nhận diện đúng bản đã cài**. Một pipeline chạy xanh nhưng phát sai APK không đáp ứng yêu cầu này.

Sau bài, người học có thể:

1. Phân biệt **source identity**, **build identity**, **artifact identity**, **installed-app identity** và **byte-for-byte reproducibility**.
2. Xác định Git HEAD/commit thực được build, kể cả trường hợp PR build từ **merge commit** khác PR head.
3. Kiểm tra checkout sạch/bẩn; hiểu cùng Git SHA chưa mô tả đủ toolchain/dependencies/flags.
4. Thiết kế identity gồm commit SHA, CI run ID + attempt, variant, `applicationId`, `versionName`, `versionCode`, APK SHA-256 và signer certificate.
5. Tách bản `internalDebug` khỏi `productionRelease` bằng Gradle product flavors.
6. Nhúng metadata nguồn và CI không nhạy cảm vào `BuildConfig` để QA đọc trong màn hình “Thông tin bản thử”.
7. Tạo GitHub Actions pipeline checkout → test/lint → assemble → tính checksum → tạo provenance → upload artifact.
8. Chứng minh checksum được tính **sau khi APK hoàn chỉnh**, không cố nhúng checksum của chính APK vào APK.
9. Kiểm tệp APK nhận được bằng SHA-256, kiểm package/version/signing và xử lý lỗi debug keystore khác nhau giữa runners.
10. Tách yêu cầu **cùng source** khỏi **cùng bytes APK** và giải thích vì sao hai lần build cùng commit có thể khác hash.
11. Không công khai signing secrets, API keys, backend tokens hay nội dung ghi chú trong BuildConfig, log hoặc provenance.
12. Kết hợp các test Kotlin/Compose/Room/WorkManager với cùng revision và báo lỗi QA có đủ dấu vết.
13. Xác minh artifact từ PR merge, build bị bẩn, cache nhầm, variant nhầm, thiếu file APK, retry run và artifact cũ.
14. Giải bài thực hành nhiều lần chạy CI, xây checklist nghiệm thu có đáp án.

**Thông điệp chính:** *“Cùng mã nguồn” là một khẳng định về checkout và tập đầu vào build; “cùng APK” là khẳng định về bytes; “đúng bản đang cài” cần thêm package/signing và identity hiển thị. Ba việc liên quan nhưng không đồng nhất.*

---

## 1. Vì sao tên app-debug.apk là không đủ?

### 1.1. Lỗi khó tái hiện của Sổ tay

~~~text
T0: Dev sửa bug Room outbox mất bản nháp sau timeout.
T1: Dev đẩy commit C1, CI xanh, upload app-debug.apk.
T2: QA cài file tên app-debug.apk rồi báo "vẫn mất draft".
T3: Dev nói "CI đã chạy từ commit mới".

Thiếu bằng chứng:
  - APK của QA có thực sự từ C1?
  - Có phải artifact của run cũ C0 được tải nhầm?
  - CI test PR head hay PR merge?
  - File thuộc flavor internal hay production?
  - Signer certificate có giống bản đang cài?
  - Hai file cùng tên có cùng SHA-256 không?
~~~

“CI xanh” chỉ chứng minh một tập lệnh đã hoàn thành trong môi trường CI. Nó **không tự chứng minh** QA đang dùng đúng artifact của run đó.

### 1.2. Năm dạng danh tính

| Dạng | Hỏi gì? | Bằng chứng |
|---|---|---|
| **Nguồn** | Code nào thực sự compile? | `git rev-parse HEAD`, clean tree |
| **Lần build** | Job nào, chạy lần thứ mấy? | CI run ID + attempt + workflow |
| **Biến thể** | Internal/debug/release và config? | Gradle variant, application ID |
| **Tệp** | Tập bytes APK/AAB nào? | SHA-256 artifact hoàn chỉnh |
| **Bản cài** | Trên thiết bị đang chạy bản nào? | About Build, package/version/certificate |

Nguồn và artifact phải được nối với nhau qua pipeline có thể kiểm tra, không thông qua lời nói hay tên file chung.

### 1.3. Traceability, rebuildability và reproducibility

- **Traceability:** biết bản thử đến từ revision nào, run nào, variant nào, với checksum và kết quả test nào. Đây là mục tiêu chính.
- **Rebuildability:** checkout nguồn + toolchain/dependency/flags được mô tả, có thể build lại bản chức năng tương đương.
- **Byte-for-byte reproducibility:** hai lượt build có **tệp bytes giống hoàn toàn**, tức SHA-256 giống, với mọi input/package/signing được kiểm soát. Đây là mục tiêu mạnh hơn.

~~~text
Cùng commit SHA:
  KHÔNG tự động có cùng APK SHA-256.

Cùng commit + CI run ID khác được nhúng vào BuildConfig:
  APK bytes khác theo chủ đích.

Hai APK có SHA-256 bằng nhau:
  Hai file có bytes giống nhau (khi hash tính đúng).

Cùng versionName/versionCode:
  KHÔNG đủ chứng minh cùng commit.
~~~

Bất kể hash có trùng, bản thử còn cần **đúng applicationId và certificate** để có thể cài/nâng cấp theo cơ chế Android.

### 1.4. Chuỗi truy vết

~~~mermaid
flowchart TD
    Checkout[Git checkout HEAD + clean tree] --> CI[CI run ID + attempt]
    CI --> Inputs[Gradle / AGP / JDK / deps / variant]
    Inputs --> Verify[Lint + Unit tests + tùy chọn device tests]
    Verify --> Build[assembleInternalDebug]
    Build --> APK[APK hoàn chỉnh]
    APK --> Hash[SHA-256 + provenance sidecar]
    APK --> Install[QA cài thử]
    Install --> Screen[About Build: SHA / run / appId / variant]
    Hash --> Ticket[Bug report có file hash]
    Screen --> Ticket
    Ticket --> Checkout
~~~

Không được để chuỗi này đứt ở bước “copy app-debug.apk vào thư mục chung rồi không biết bản nào”.

---

## 2. Xác định chính xác mã nguồn từ Git

### 2.1. Commit, tree, trạng thái sạch

~~~bash
git rev-parse HEAD
git status --porcelain
git show -s --format='%H %s' HEAD
~~~

- `git rev-parse HEAD` trả SHA của commit hiện đang checkout.
- `git status --porcelain` không có dòng nào: working tree/index sạch theo Git.
- `git show` cho phép đối chiếu tiêu đề và hash; branch name chỉ để hỗ trợ giao tiếp.

Nếu local có file code modified/untracked, cùng SHA HEAD **chưa đủ** định danh bản build local. Khi đó phải báo “local/dirty”, không giả rằng bản build chính thức từ commit sạch.

### 2.2. Pull request thường build merge commit

Với `pull_request` trên GitHub Actions, checkout mặc định thường dùng **merge ref** tổng hợp PR với nhánh base. Nó có thể khác `github.event.pull_request.head.sha` của nhánh PR.

~~~text
Base main:          B1
PR head:            P7
CI tested checkout: M = merge(B1, P7)

Nếu Gradle build từ M:
  SOURCE_REVISION = M (git rev-parse HEAD)
  PR_HEAD_SHA = P7 (metadata bổ sung, không thay M)
~~~

Nếu nhóm cố tình checkout PR head, ghi rõ chính sách và dùng HEAD thực. Không gắn nhãn commit PR head lên binary được tạo từ merge tree mà không chú thích.

### 2.3. Git SHA không bao gồm mọi build input

Các yếu tố còn lại:

- Gradle wrapper, AGP, Kotlin compiler, JDK/toolchain, Android SDK/compileSdk/build-tools/NDK.
- Dependencies (tránh dynamic `1.+`/SNAPSHOT không kiểm soát), Gradle plugins và code generation.
- Build variant, feature flags, API base URL, BuildConfig inputs và resources.
- Build timestamp, timezone, locale, file order, archive metadata.
- Signing certificate, keystore, R8/minification/shrinker config.
- Input sinh từ bên ngoài hay cache đã stale.

Dự án có thể cùng source commit nhưng **khác dependencies/signing/runtime flags**, vì vậy provenance cần lưu thêm những trường liên quan mà không làm lộ bí mật.

### 2.4. Local build phải tự nhận diện là local

~~~text
SOURCE_REVISION=LOCAL
CI_RUN_ID=local
CI_RUN_ATTEMPT=0
IS_CI_BUILD=false
~~~

Nếu muốn hiện full SHA khi build local, có thể đọc Git HEAD thật và đánh dấu `dirty` theo trạng thái làm việc. Nhưng khi không có dữ liệu CI đáng tin, **không bịa SHA 40 ký tự** rồi xem là verified build.

### 2.5. Tên branch không đủ cố định

Branch có thể force-push và trỏ commit mới; PR number không định danh tệp. Khi cần tái hiện bug, ưu tiên **full commit SHA + CI run ID/attempt + artifact checksum**. Tên branch, PR title và versionName chỉ là nhãn dễ đọc.

---

## 3. Hợp đồng nhận diện bản thử

### 3.1. Các trường cần ghi lại

| Trường | Nguồn | Nơi dùng | Chức năng |
|---|---|---|---|
| `SOURCE_REVISION` | Git HEAD tại lúc build | APK BuildConfig + sidecar | Truy đúng checkout |
| `CI_RUN_ID` | CI runner | APK + sidecar | Truy run |
| `CI_RUN_ATTEMPT` | CI runner | APK + sidecar | Phân biệt rerun |
| `BUILD_TYPE`/`FLAVOR` | Gradle | APK/UI | Debug/release/internal |
| `applicationId` | Android variant | APK manifest/UI | Package cần cài |
| `versionName` | Gradle | APK/UI | Phiên bản thân thiện |
| `versionCode` | Gradle | APK/UI | Android/Play update |
| `APK_SHA256` | Hash APK hoàn chỉnh | **Sidecar ngoài APK** | Kiểm bytes |
| `SIGNER_CERT` | Chữ ký APK | APK + sidecar nếu cần | Kiểm signer |
| `WORKFLOW_REF` và toolchain | CI | Sidecar | Đối chiếu build logs/tests |

**Không nhúng** token, keystore password, API key, private URL chứa credential, thông tin tài khoản hay nội dung note vào BuildConfig: người cài APK có thể đọc được.

### 3.2. Version không chứng minh commit

- `versionName`: nhãn ví dụ `1.4.0-internal`; nhiều run có thể giống nhau.
- `versionCode`: số nguyên Android cần quản lý theo chính sách cập nhật/phát hành. Không lấy GitHub run ID nguyên dạng làm versionCode.
- `applicationId`: `com.example.notes.internal` và `com.example.notes` là hai ứng dụng khác nhau đối với Android.
- Git revision + run ID + attempt: nhận diện nguồn/run; bản thử có thể có versionCode giống nhau mà revision khác.
- APK SHA-256: định danh chính xác **bytes của một file**, không tự chứng minh file ấy được build từ repo được tin tưởng nếu không có provenance.

### 3.3. Sidecar thay vì tự nhúng checksum

~~~text
Bundle CI artifact: notes-internal-7812345678-1/
  notes-internal-debug.apk
  notes-internal-debug.apk.sha256
  provenance.txt

provenance.txt:
  source_revision=<full tested Git SHA>
  ci_run_id=7812345678
  ci_run_attempt=1
  variant=internalDebug
  application_id=com.example.notes.internal
  version_name=1.4.0-internal
  version_code=42
  apk_sha256=<SHA-256 after APK signed/packaged>
  test_result=PASS
~~~

Đây là sơ đồ minh họa, không phải artifact thật được tạo trong bài. **Không đặt hash của chính APK trong APK**: nếu sửa APK để chèn hash, bytes thay và hash đó hết đúng. Nhúng source/run metadata **trước** build, tính checksum **sau** build, để checksum ở ngoài.

### 3.4. Màn hình QA cần đọc được

~~~text
Sổ tay — Bản thử nội bộ
Version: 1.4.0-internal (42)
Variant: internalDebug
Source: 7a9c12e5b310 (rút gọn để hiển thị)
CI run: 7812345678 / 1
App ID: com.example.notes.internal

Bản QA có thể copy toàn bộ build identity để đính lỗi.
~~~

Short SHA giúp nhìn nhanh nhưng không thay full SHA trong sidecar/bug report. Bản **local** nên ghi rõ LOCAL, không giả dạng verified CI.

---

## 4. Gradle Kotlin DSL: flavor internal cho bản QA

### 4.1. Bốn biến thể ví dụ

~~~text
Flavors: internal, production
Build types: debug, release

internalDebug:       bản thử CI của bài
internalRelease:     chỉ dùng nếu có nhu cầu riêng
productionDebug:     debug với cấu hình production-like
productionRelease:   ứng viên phát hành Google Play
~~~

Sổ tay giả định application module `:app`. Một project đã có flavors cần **tích hợp** cấu hình tương ứng, không tạo flavor dimension trùng.

### 4.2. Nhận Git/CI properties

Đầu file `app/build.gradle.kts` (ngoài khối `android`):

~~~kotlin
val sourceRevision = providers
    .gradleProperty("ciGitSha")
    .orElse("LOCAL")
    .get()

val ciRunId = providers
    .gradleProperty("ciRunId")
    .orElse("local")
    .get()

val ciRunAttempt = providers
    .gradleProperty("ciRunAttempt")
    .orElse("0")
    .get()

require(
    sourceRevision == "LOCAL" ||
        sourceRevision.matches(Regex("[0-9a-fA-F]{40}"))
) {
    "ciGitSha must be 40 hexadecimal chars or LOCAL"
}

require(
    ciRunId == "local" ||
        ciRunId.all(Char::isDigit)
) {
    "ciRunId must be digits or local"
}
require(
    ciRunAttempt.isNotEmpty() &&
        ciRunAttempt.all(Char::isDigit)
) {
    "ciRunAttempt must contain digits"
}
~~~

CI truyền `-PciGitSha=<sha>` lấy từ `git rev-parse HEAD`. Sử dụng Gradle providers tránh chèn lệnh shell `git` vào nhiều điểm configuration và có thể quản lý inputs theo Gradle configuration cache.

### 4.3. Sinh BuildConfig cho ứng dụng

~~~kotlin
android {
    namespace = "com.example.notes"

    defaultConfig {
        applicationId = "com.example.notes"

        // Chỉ giá trị mẫu; Play release sẽ có
        // chính sách versionCode riêng.
        versionCode = 42
        versionName = "1.4.0"

        buildConfigField(
            "String",
            "SOURCE_REVISION",
            "\"$sourceRevision\""
        )
        buildConfigField(
            "String",
            "CI_RUN_ID",
            "\"$ciRunId\""
        )
        buildConfigField(
            "String",
            "CI_RUN_ATTEMPT",
            "\"$ciRunAttempt\""
        )
    }

    buildFeatures {
        buildConfig = true
    }

    flavorDimensions += "distribution"

    productFlavors {
        create("internal") {
            dimension = "distribution"
            applicationIdSuffix = ".internal"
            versionNameSuffix = "-internal"
        }
        create("production") {
            dimension = "distribution"
        }
    }

    buildTypes {
        getByName("debug") {
            isDebuggable = true
        }
        getByName("release") {
            isDebuggable = false
            // Cấu hình minify/signing/release riêng.
        }
    }
}
~~~

Đây là **phần cần tích hợp vào module**, không phải file Gradle hoàn chỉnh: còn `plugins{}`, `compileSdk`, `minSdk`, `targetSdk` và dependencies theo dự án. Đoạn này có ý nghĩa:

- `internalDebug` cài với application ID `com.example.notes.internal`, tách khỏi production `com.example.notes`.
- `BuildConfig.VERSION_NAME` ví dụ `1.4.0-internal`, version code `42`.
- `BuildConfig.SOURCE_REVISION` chứa full checkout SHA truyền qua CI; hai run cùng source nhưng CI run ID khác sẽ có APK bytes khác.
- `debug` mặc định có thể dùng debug keystore theo môi trường runner, không tương đương khóa ký Play release.
- Không tự tạo `versionCode` tăng trên mọi PR bằng run ID không được kiểm soát.
- `buildConfig = true` quan trọng với cấu hình AGP không tự sinh BuildConfig trong mọi module.

### 4.4. API base URL không phải secret

Nếu cần build internal trỏ môi trường test, có thể đặt:

~~~kotlin
// Gộp vào productFlavors.internal hiện có,
// không thêm một block productFlavors trùng.
getByName("internal") {
    buildConfigField(
        "String",
        "API_BASE_URL",
        "\"https://staging.example.invalid/\""
    )
}
~~~

Đây là **URL ví dụ không truy cập được**, không phải backend thật. Bất kỳ chuỗi nào trong APK có thể bị trích xuất, vì vậy **không đặt API token/credential bí mật** vào BuildConfig. Backend vẫn phải xác thực và phân quyền thực sự.

### 4.5. Nhận diện build local trung thực

~~~text
Build local không có -PciGitSha:
  SOURCE_REVISION=LOCAL
  CI_RUN_ID=local
  CI_RUN_ATTEMPT=0

Đây KHÔNG phải bằng chứng một CI job đã chạy.
~~~

Khi cần local revision thực, đọc Git SHA kèm dirty flag và ghi local environment; không “đóng dấu CI” cho build tự tạo.

---

## 5. Hiển thị identity trong màn About Build bằng Compose

### 5.1. Đọc BuildConfig đúng namespace

~~~kotlin
package com.example.notes

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun BuildIdentityScreen() {
    val shortSha = BuildConfig.SOURCE_REVISION.take(12)

    val runText =
        if (BuildConfig.CI_RUN_ID == "local") {
            "local"
        } else {
            "${BuildConfig.CI_RUN_ID}/" +
                BuildConfig.CI_RUN_ATTEMPT
        }

    val variant = BuildConfig.FLAVOR +
        BuildConfig.BUILD_TYPE.replaceFirstChar {
            it.uppercase()
        }

    Column {
        Text("Sổ tay — thông tin bản thử")
        Text(
            "Version: ${BuildConfig.VERSION_NAME} " +
                "(${BuildConfig.VERSION_CODE})"
        )
        Text("Variant: $variant")
        Text("Source: $shortSha")
        Text("CI run: $runText")
        Text("App ID: ${BuildConfig.APPLICATION_ID}")
    }
}
~~~

Trong multi-module, phải dùng **BuildConfig của app**, không của một library. Phần UI có thể mở cho QA bằng settings/debug drawer và thêm nút copy full identity.

### 5.2. Tạo chuỗi có thể copy, không kèm thông tin riêng tư

~~~kotlin
fun buildIdentityText(): String = buildString {
    appendLine("appId=${BuildConfig.APPLICATION_ID}")
    appendLine("version=${BuildConfig.VERSION_NAME}")
    appendLine("versionCode=${BuildConfig.VERSION_CODE}")
    appendLine("variant=${BuildConfig.FLAVOR}${BuildConfig.BUILD_TYPE}")
    appendLine("sourceRevision=${BuildConfig.SOURCE_REVISION}")
    appendLine("ciRunId=${BuildConfig.CI_RUN_ID}")
    appendLine("ciRunAttempt=${BuildConfig.CI_RUN_ATTEMPT}")
}
~~~

Không copy access token, email, nội dung ghi chú, receipt hoặc session cookie. Short SHA hiển thị trên màn hình không thay full SHA này. Metadata hiển thị **có thể bị một APK giả mạo chép lại**; để xác minh nguồn đáng tin cần đối chiếu checksum và kênh CI được quản lý, không chỉ tin chữ trong UI.

### 5.3. Kiểm installed package bằng adb

~~~bash
adb shell pm list packages com.example.notes.internal
adb shell pm path com.example.notes.internal
~~~

`pm path` giúp biết package có được cài; nó **không chứng minh commit hoặc checksum**. Nếu package production và internal cùng xuất hiện, QA phải mở đúng launcher/label. Muốn verify signer certificate, dùng `apksigner` trên APK tải, hoặc công cụ quản lý package hỗ trợ.

---

## 6. GitHub Actions: build, kiểm thử và đóng gói một bản có danh tính

### 6.1. Chuỗi công việc

~~~mermaid
flowchart TD
    Event[push / pull_request / manual] --> Checkout[Checkout đúng revision]
    Checkout --> Check[Kiểm working tree sạch và HEAD]
    Check --> Setup[JDK / Android SDK / Gradle]
    Setup --> Verify[Lint + JVM unit tests]
    Verify --> Build[assembleInternalDebug, inject SHA + run]
    Build --> Metadata[Đọc AGP output-metadata.json]
    Metadata --> APK[Copy đúng APK vào dist]
    APK --> Digest[Tính SHA-256 APK]
    Digest --> Provenance[Ghi revision + run + variant + hash]
    Provenance --> Upload[Upload artifact theo run + attempt]
~~~

Pipeline phải chạy test và assemble **trên cùng checkout**. Không mượn APK từ một job/nhánh khác rồi gắn nhãn commit hiện tại.

### 6.2. Workflow mẫu

Mã YAML sau là **ví dụ kiến thức**, không phải file mới được tạo trong repository. Giả định module `:app` có flavor `internal`, build type `debug` theo mục 4:

~~~yaml
name: Verify and package Android internal APK

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: internal-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  internal-apk:
    runs-on: ubuntu-latest
    timeout-minutes: 45
    env:
      PR_HEAD_SHA: ${{ github.event.pull_request.head.sha }}

    steps:
      - name: Checkout revision under test
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Set up Android SDK
        uses: android-actions/setup-android@v3

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Capture tested checkout SHA
        shell: bash
        run: |
          set -euo pipefail
          test -z "$(git status --porcelain)"
          source_revision="$(git rev-parse HEAD)"
          echo "SOURCE_REVISION=$source_revision" >> "$GITHUB_ENV"
          echo "Actual tested HEAD: $source_revision"

      - name: Verify and assemble internalDebug
        shell: bash
        run: |
          set -euo pipefail
          bash ./gradlew --no-daemon \
            "-PciGitSha=$SOURCE_REVISION" \
            "-PciRunId=$GITHUB_RUN_ID" \
            "-PciRunAttempt=$GITHUB_RUN_ATTEMPT" \
            :app:lintInternalDebug \
            :app:testInternalDebugUnitTest \
            :app:assembleInternalDebug

      - name: Extract validated APK and provenance
        shell: bash
        run: |
          set -euo pipefail
          command -v jq >/dev/null

          meta="app/build/outputs/apk/internal/debug/output-metadata.json"
          test -f "$meta"

          count="$(jq -r '.elements | length' "$meta")"
          test "$count" = "1"

          output="$(jq -r '.elements[0].outputFile' "$meta")"
          app_id="$(jq -r '.applicationId' "$meta")"
          variant="$(jq -r '.variantName' "$meta")"
          version_name="$(jq -r '.elements[0].versionName' "$meta")"
          version_code="$(jq -r '.elements[0].versionCode' "$meta")"

          test "$variant" = "internalDebug"
          test "$app_id" = "com.example.notes.internal"

          apk="app/build/outputs/apk/internal/debug/$output"
          test -f "$apk"

          mkdir -p dist
          cp "$apk" dist/notes-internal-debug.apk
          sha256sum dist/notes-internal-debug.apk \
            > dist/notes-internal-debug.apk.sha256
          apk_hash="$(sha256sum dist/notes-internal-debug.apk | awk '{print $1}')"

          cat > dist/provenance.txt <<EOF
          source_revision=$SOURCE_REVISION
          github_event_sha=$GITHUB_SHA
          pr_head_sha=${PR_HEAD_SHA:-none}
          ci_run_id=$GITHUB_RUN_ID
          ci_run_attempt=$GITHUB_RUN_ATTEMPT
          ci_workflow=$GITHUB_WORKFLOW
          ci_repository=$GITHUB_REPOSITORY
          ci_run_url=https://github.com/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID
          variant=$variant
          application_id=$app_id
          version_name=$version_name
          version_code=$version_code
          artifact_file=notes-internal-debug.apk
          artifact_sha256=$apk_hash
          test_status=PASS_UNIT_LINT_ASSEMBLE
          EOF

      - name: Verify APK signer
        shell: bash
        run: |
          set -euo pipefail
          tool="$(find "$ANDROID_HOME/build-tools" \
            -maxdepth 2 -type f -name apksigner | sort -V | tail -n 1)"
          test -n "$tool"
          "$tool" verify --print-certs \
            dist/notes-internal-debug.apk \
            > dist/signer-certificate.txt

      - name: Upload internal APK + evidence
        uses: actions/upload-artifact@v4
        with:
          name: notes-internal-${{ github.run_id }}-${{ github.run_attempt }}
          path: dist/
          if-no-files-found: error
          retention-days: 14
~~~

Mã minh họa phụ thuộc vào môi trường; khi tích hợp thực:

- Kiểm các bản action/AGP/Gradle/JDK và SDK/platform tương thích với project. JDK 17 chỉ là giá trị mẫu cho toolchain hỗ trợ.
- Với yêu cầu supply-chain cao, pin GitHub Actions theo **full commit SHA đã thẩm định**, không phụ thuộc hoàn toàn tag major.
- `jq` phải có trong runner; không có thì cài hoặc thay bằng JSON parser phù hợp.
- `output-metadata.json`, đường outputs và task names phụ thuộc AGP/application variant. Đừng copy workflow nếu module không phải `:app` hoặc flavor khác.
- Workflow cố ý fail khi metadata có **khác một APK**; nếu project bật ABI/density splits, phải thu thập đủ output và kiểm từng APK, không tùy tiện lấy file đầu.
- Build chỉ tạo debug APK; **không** gọi production signing, không upload Play và không tự chạy instrumentation trên emulator.
- Mặc dù ví dụ dùng `actions/checkout@v4`, `actions/setup-java@v4`, các major tags có thể thay đổi theo thời gian; xác minh action versions theo môi trường CI khi triển khai.

### 6.3. Đọc output metadata thay vì đoán version

Một file AGP `output-metadata.json` thường có các trường tương tự:

~~~json
{
  "applicationId": "com.example.notes.internal",
  "variantName": "internalDebug",
  "elements": [
    {
      "versionCode": 42,
      "versionName": "1.4.0-internal",
      "outputFile": "app-internal-debug.apk"
    }
  ]
}
~~~

Đây là JSON **rút gọn**, không đại diện đầy đủ mọi AGP version. Ưu điểm: sidecar lấy `applicationId/versionName/versionCode` từ kết quả build, không hardcode số rồi để sai khi Gradle thay đổi. Nếu metadata không tồn tại hoặc không nhận ra variant, job phải fail rõ ràng.

### 6.4. Pull request: SHA thực được build

~~~text
PR head = P7
Main base = B1
Default tested merge checkout = M9

git rev-parse HEAD = M9
BuildConfig.SOURCE_REVISION = M9
provenance.source_revision = M9
provenance.pr_head_sha = P7

Không ghi binary từ M9 là "được build từ P7" đơn độc.
~~~

`GITHUB_SHA` ở workflow event có semantics tùy event; `git rev-parse HEAD` sau checkout là bằng chứng trực tiếp của source đang compile. Khi CI chọn checkout PR head thay cho merge, ghi đúng thực tế đó. Nếu merge xung đột, không “ép build xanh” bằng cách gán source SHA khác.

### 6.5. Rerun cùng Git commit không đồng nghĩa cùng tệp

~~~text
Run 7812345678, attempt 1:
  source C1
  BuildConfig.CI_RUN_ATTEMPT = "1"
  artifact name notes-internal-7812345678-1

Run 7812345678, attempt 2:
  source C1
  BuildConfig.CI_RUN_ATTEMPT = "2"
  artifact name notes-internal-7812345678-2
~~~

Hai build cùng source nhưng bytes APK khác vì chứa metadata run attempt khác. Đây là **khác biệt có chủ đích**. Artifact upload nên có tên theo cả run và attempt để không ghi đè/va chạm khi rerun.

### 6.6. Gradle cache cần input đúng, không phải cần bị tắt hết

Gradle cache có thể reuse output hợp lệ nếu inputs không đổi. Không coi `FROM-CACHE` trong log là bằng chứng stale. Nhưng:

- Nếu task tạo BuildConfig từ env var mà Gradle không thấy env var là input, có nguy cơ stale output.
- Dùng Providers/khai báo inputs rõ cho tác vụ custom.
- Khi nghi build từ sai revision, đối chiếu checkout SHA, generated BuildConfig, output metadata và artifact trước khi xóa cache vô tội vạ.
- Nếu build/test được chạy ở revision khác với APK upload, không gắn `test_result=PASS` cho APK đó.
- Kiểm tập tin APK thật tồn tại trước khi upload, không chỉ tin `gradlew assemble` trả 0.

### 6.7. Các lỗ hổng quy trình phổ biến

| Lỗ hổng | Rủi ro | Biện pháp |
|---|---|---|
| Upload `app-debug.apk` vào folder chung | QA tải nhầm | Bundle theo run + attempt |
| PR checkout merge nhưng ghi PR head | Sai source identity | Đọc actual HEAD |
| Artifact có nhiều splits | Chỉ upload một APK không chạy được | Thu đủ splits/đúng output |
| Build script đọc file không khai input | Cache stale | Khai Gradle inputs |
| Test ở commit C0, upload APK C1 | PASS không áp dụng cho binary | Same checkout/job + provenance |
| Sidecar hardcode version 42 | Lệch khi Gradle tăng version | Đọc output metadata |
| Hash trước bước ký/đóng gói | Checksum không đúng APK cuối | Hash sau package/sign |
| Upload path không tồn tại | Artifact rỗng/sai | `if-no-files-found: error` |

---

## 7. Kiểm SHA-256 của APK: xác nhận đúng bytes

### 7.1. Tính hash **sau** khi đóng gói và ký

Workflow Linux dùng:

~~~bash
sha256sum dist/notes-internal-debug.apk \
  > dist/notes-internal-debug.apk.sha256
sha256sum -c dist/notes-internal-debug.apk.sha256
~~~

Khi verify, đứng ở **thư mục gốc** vì file `.sha256` được tạo với đường dẫn `dist/notes-internal-debug.apk`. Nếu QA tải artifact và giải nén ngay vào một thư mục khác, đường dẫn trong file checksum không tự thay; QA có thể so hash trực tiếp hoặc chạy từ đúng working directory.

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\notes-internal-debug.apk"
~~~

So giá trị `Hash` với `artifact_sha256` được tải qua **kênh CI đáng tin**. Không thay giá trị checksum cho khớp APK bị khác; mismatch có thể do tải sai run, file bị thay đổi/copy lỗi hoặc artifact đã bị can thiệp.

### 7.2. Băm APK, ZIP và AAB là ba việc khác nhau

~~~text
SHA256(notes-internal-debug.apk)
  → Identity của tệp APK.

SHA256(notes-internal-7812345678-1.zip)
  → Identity của ZIP mà hệ thống upload/download tạo.

SHA256(app-production-release.aab)
  → Identity của Android App Bundle.
~~~

Ba hash không thay thế nhau. Khi QA nhận ZIP artifact từ GitHub Actions, cần mở đúng APK và tính hash của **APK bên trong**, không nhầm digest upload archive với APK digest.

### 7.3. Hash đúng vẫn chưa chứng minh nguồn tin cậy tuyệt đối

Nếu bên thứ ba sửa APK rồi cũng sửa `provenance.txt` và `.sha256` trong một kho chia sẻ không được bảo vệ, ba file có thể “khớp nhau” nhưng vẫn bị giả mạo. Vì vậy:

- Tải artifact từ CI run có quyền truy cập và audit phù hợp.
- Hạn chế sửa/ghi đè artifact đã công bố.
- Pin/check third-party build actions, giữ `permissions: contents: read` nếu không cần write quyền.
- Kiểm signing certificate và nguồn provenance theo chính sách nhóm.
- Với yêu cầu tin cậy mạnh, dùng artifact attestation/chữ ký provenance từ hệ thống phát hành đáng tin; **checksum thuần túy không phải chữ ký số**.

### 7.4. Ghi kết quả verify vào bug report

~~~text
CI bundle: notes-internal-7812345678-1
APK: notes-internal-debug.apk
SHA-256 expected: <64 hex digits from CI>
SHA-256 observed: <64 hex digits computed by QA>
Match: YES/NO
Installed applicationId: com.example.notes.internal
About Build source SHA: <full commit>
About Build CI: 7812345678 / 1
~~~

Điều này giúp phân biệt **nhầm binary** với **bug chức năng thật**. Nếu hash mismatch, phải xử lý identity trước khi phân tích Room/WorkManager.

---

## 8. Signing certificate và cài bản thử

### 8.1. Debug signing theo từng runner

APK Android phải được ký. Nếu `internalDebug` dùng debug keystore mặc định:

~~~text
CI runner A dùng debug certificate F1.
CI runner B dùng debug certificate F2.

Cùng applicationId: com.example.notes.internal
Cùng versionName/versionCode và source commit

Khi "adb install -r" APK F2 lên app F1:
  có thể lỗi INSTALL_FAILED_UPDATE_INCOMPATIBLE.
~~~

Đây là **khác signer**, không tự động là khác source hoặc lỗi cài Android chung. Runner tái sử dụng cùng debug keystore có thể giữ certificate ổn định; runner tạm thời thường tạo keystore khác nếu không cố định.

### 8.2. Xác minh với apksigner

Trong Android SDK Build Tools, công cụ `apksigner` hỗ trợ:

~~~bash
apksigner verify --print-certs notes-internal-debug.apk
~~~

Nếu tool không ở PATH, dùng đường dẫn tới Android SDK build-tools phiên bản đã cài, ví dụ `$ANDROID_HOME/build-tools/<installed-version>/apksigner`. **Certificate SHA-256 digest khác APK SHA-256 file hash**. Certificate không phải secret; private signing key/keystore password mới là bí mật.

Có thể thêm một bước vào workflow **trước upload** để lưu report từ Android SDK đã cài:

~~~bash
set -euo pipefail
tool="$(find "$ANDROID_HOME/build-tools" \
  -maxdepth 2 -type f -name apksigner | sort -V | tail -n 1)"
test -n "$tool"
"$tool" verify --print-certs \
  dist/notes-internal-debug.apk \
  > dist/signer-certificate.txt
~~~

Đoạn này cũng được dùng trong workflow ở mục 6 để ghi `dist/signer-certificate.txt` trước khi upload. Nó là ví dụ cho runner Linux với SDK build-tools đã cài. Nếu script không tìm thấy tool, nên fail hoặc bổ sung install build-tools rõ ràng, không tự khẳng định đã verify signer.

### 8.3. Nếu QA muốn kiểm migration trên chính dữ liệu Room cũ

Hai lựa chọn khác nhau:

| Cách cài | Dữ liệu app cũ | Điều kiện |
|---|---|---|
| Gỡ app internal cũ rồi cài APK mới | **Bị xóa** theo uninstall thông thường | Hợp smoke test sạch, không hợp migration |
| `adb install -r` cùng `applicationId` và signer hợp lệ | Có thể giữ dữ liệu ứng dụng | Hợp kiểm Room migration, còn cần version/upgrade policies |
| Cài `internal` cạnh `production` (khác app ID) | Mỗi app có sandbox riêng | Hợp thử tách biệt |
| Chuyển từ debug signer A sang B không cùng cert | Không update in-place theo cách thường | Cần kế hoạch signing/internal distribution |

Với **Room migration regression**, đừng bắt QA uninstall trước khi update rồi tuyên bố migration pass: uninstall đã xóa database mà test cần giữ. Giải pháp là **chuỗi bản thử ký bằng cùng identity kiểm soát** và source/version/schema chính xác, hoặc một fixture DB migration riêng.

### 8.4. Không dùng keystore production cho PR không tin cậy

- Không đưa private signing key/password vào PR builds từ fork không tin cậy.
- Không dùng event `pull_request_target` chạy code PR tùy tiện với secrets/write tokens.
- Production signing thuộc release workflow có quyền phê duyệt, environment bảo vệ và audit.
- Nếu cần signer ổn định để QA upgrade in-place, dùng khóa **internal test** tách riêng, quản lý qua secrets manager và permissions chặt.
- Luôn xác định loại artifact: debug APK nội bộ khác AAB/Play Internal Testing.

### 8.5. Play App Bundle khác APK debug

Với Google Play, CI có thể upload `.aab` và Play tạo/cung cấp split APKs theo thiết bị; Play App Signing còn có certificate management riêng. Không so SHA256 của tệp AAB upload với một split APK tải trên máy như thể chúng phải bằng nhau. Dùng Play Console release/version info, `applicationId`, signing certificate phù hợp và app build identity để truy ngược source.

---

## 9. Ổn định đầu vào để có thể tái hiện một bản thử

### 9.1. Ma trận input cần kiểm soát

| Đầu vào | Rủi ro nếu không pin | Gợi ý |
|---|---|---|
| Gradle wrapper | Mỗi máy chạy version khác | Commit wrapper files và checksum validation |
| Android Gradle Plugin | Khác codegen/packaging | Pin version qua plugin management/catalog |
| Kotlin compiler | Khác generated code | Pin plugin version |
| JDK/toolchain | Compile khác | Chọn JDK tương thích AGP |
| compileSdk/build-tools | Resource packaging khác | Pin theo policy dự án |
| Library dependencies | Dynamic update trong ngày | Pin versions, dependency locking/verification |
| NDK/CMake (nếu có) | Native binary khác | Pin NDK version |
| Build variants | Endpoint/config khác | Ghi internalDebug/productionRelease |
| Generated BuildConfig fields | Thay theo run | Ghi trong provenance và hiểu hash sẽ khác |
| Source tree dirty | Uncommitted changes | Fail ở CI checkout, ghi dirty local |
| Signing | APK bytes/certificate khác | Phân biệt debug/internal/production keys |
| ZIP timestamps/paths | Output hash khác | Xem reproducible build settings |
| Backend flags | Hành vi test khác dù APK giống | Ghi môi trường backend/feature flags trong issue |

Không phải mọi yếu tố cần nhúng trong APK; **sidecar provenance** hoặc logs CI lưu thông tin môi trường (không nhạy cảm) để giải thích rebuild khác bytes.

### 9.2. Pin dependencies và tránh dynamic version

Không nên:

~~~kotlin
dependencies {
    implementation("androidx.work:work-runtime-ktx:2.+")
    implementation("com.example:notes-sdk:latest.release")
}
~~~

Những chuỗi trên là **phản ví dụ**: build cùng commit ở ngày khác có thể resolve dependency khác. Nên chọn các version cụ thể qua Version Catalog cùng Gradle locking/dependency verification phù hợp:

~~~kotlin
dependencies {
    implementation(libs.androidx.work.runtime.ktx)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.compose.ui)
}
~~~

Alias trong catalog phải trỏ tới versions đã chốt; chỉ dùng alias không tự bảo đảm immutable nếu catalog vẫn dùng dynamic versions. Dependency verification/lock files và artifact repositories đáng tin giúp giảm supply-chain surprises.

### 9.3. Gradle wrapper phải có tính toàn vẹn

Lưu Gradle wrapper scripts/JAR/properties trong repo theo chính sách dự án, và xác minh distribution checksum nếu được cấu hình. CI nên dùng wrapper của checkout, không dùng một Gradle global version tình cờ có trên runner. Khi job cần run JDK/SDK, ghi version thực vào log/build report để QA phân tích mismatch. Đừng sửa file wrapper trong Worker bài kiến thức này.

### 9.4. Same source but differing APK bytes: ví dụ hợp lệ

~~~text
Build A:
  commit C1, CI run 7812345678/1
  JDK 17, internalDebug, source metadata C1
  debug signer F1
  APK SHA256 = H_A

Build B:
  commit C1, CI run 7812345678/2
  JDK 17, internalDebug, source metadata C1
  debug signer F2
  APK SHA256 = H_B

Dù cùng C1, có thể H_A ≠ H_B
do CI_RUN_ATTEMPT và signer.
~~~

`H_A/H_B` là **ký hiệu**, không phải hash 64 hex đã đo. Đừng tự suy một byte digest cụ thể khi chưa tính từ file thật.

### 9.5. Nếu yêu cầu byte-for-byte reproducibility

Thiết lập **một chế độ riêng** với:

1. Chính xác cùng source tree/commit và generated inputs.
2. Các versions Gradle, AGP, JDK, SDK, Kotlin, NDK/deps được cố định.
3. Không nhúng `GITHUB_RUN_ID`/current timestamp thay đổi trong binary; hoặc dùng một constant/test input giống nhau ở cả hai lượt.
4. Điều khiển signing key và các nguồn nondeterminism trong packaging/archives.
5. Build hai lần trong môi trường cô lập rồi so SHA-256 **APK cuối cùng**.
6. Nếu hash không khớp, dùng binary diff/artifact inspection để tìm phần khác, không lập tức gọi một bản là “sai nguồn”.

**Không** lấy workflow minh họa ở mục 6 (cố ý nhúng run ID khác mỗi lượt) để làm test byte-for-byte rồi đòi hash trùng: hai mục tiêu mâu thuẫn. Một bản có thể **traceable** nhưng không bit-for-bit reproducible.

---

## 10. Kiểm thử phải gắn với cùng revision và variant

### 10.1. Gating trước khi phát APK

Tối thiểu:

~~~text
Checkout actual HEAD SHA
  ├─ :app:lintInternalDebug
  ├─ :app:testInternalDebugUnitTest
  └─ :app:assembleInternalDebug
         ↓ tất cả thành công
     Generate signed APK + checksum + provenance
         ↓
     Upload QA artifact
~~~

Các task names là ví dụ cho flavor `internal` + build type `debug`. Nếu project không dùng flavors, điều chỉnh phù hợp. Đừng gắn `test_result=PASS` khi test có lỗi nhưng script dùng `|| true` hoặc step `continue-on-error` để vẫn upload bản “đạt”.

### 10.2. Unit tests theo tầng Android app

| Tầng | Ví dụ cần test | Lợi ích cho QA |
|---|---|---|
| Kotlin/domain | Validate note, outbox revision, retry policy | Bắt logic sai sớm |
| ViewModel/StateFlow | UI state không mất draft, loading/errors | Tránh regression màn hình |
| Room DAO/migration | Insert/update/query/migration, transaction | Dữ liệu nhất quán |
| WorkManager worker logic | Retry/idempotency, constraint policy | Mất mạng không mất draft |
| Compose UI | Hiển thị notes, recovery/error state | UX đúng khi đổi state |
| Networking | Contract/response, fake server | Tránh dùng backend thật trong unit tests |

JVM test command ở ví dụ workflow **chưa phải** là instrumented test trên emulator. Nếu cần chứng minh Room integration/Compose UI chạy trên thiết bị, phải thêm stage emulator/device test.

### 10.3. Device tests chạy trên cùng revision

Có thể tạo job riêng chạy emulator sau checkout cùng SHA và dùng:

~~~bash
bash ./gradlew --no-daemon \
  "-PciGitSha=$SOURCE_REVISION" \
  "-PciRunId=$GITHUB_RUN_ID" \
  "-PciRunAttempt=$GITHUB_RUN_ATTEMPT" \
  :app:connectedInternalDebugAndroidTest
~~~

Đoạn này **chỉ là lệnh cần môi trường emulator/adb đã khởi động**, không chạy được chỉ bằng một Ubuntu runner không có emulator. Cần setup emulator/AVD, API level, hardware acceleration hoặc host thích hợp, kiểm tra test task của AGP version. Để khẳng định test gắn với APK phát, dùng **cùng checkout SHA, build properties/variant và xác minh output**; nếu jobs build riêng, hash có thể khác do signer/metadata, cần nêu rõ artifact nào đã test.

### 10.4. Kiểm thử tệp chính xác còn mạnh hơn test nguồn giống nhau

Nếu quy trình yêu cầu **APK QA tải đã được cài và chạy test**, nên cho smoke/instrumented stage **tải chính artifact đã đóng gói**, kiểm SHA, `adb install` nó rồi chạy smoke tests tương thích. Không chỉ checkout cùng commit rồi build một APK khác và giả rằng chúng chắc chắn giống bytes.

### 10.5. Backend state không nằm trong Git commit

App Room/WorkManager đồng bộ tới API có thể còn chịu:

- Dữ liệu server, schema và endpoint đang triển khai.
- Feature flags.
- Tài khoản test/permission.
- Network conditions, retry/backoff, notification permissions.

Khi QA thấy bug, build identity là **điểm bắt đầu**, không phải toàn bộ điều kiện tái hiện. Bug report cần thêm backend/environment ID, test user giả, dữ liệu giả, thiết bị/API và các bước cụ thể — nhưng không đưa dữ liệu nhạy cảm thật vào log.

---

## 11. Chẩn đoán sai lệch bản thử: từ triệu chứng tới bằng chứng

### 11.1. Cây quyết định khi QA báo “bản mới vẫn lỗi”

~~~mermaid
flowchart TD
    Bug[QA báo bug trên bản thử] --> Label[Thu About Build + bundle name]
    Label --> Exists{Run và artifact còn tồn tại?}
    Exists -->|Không| Missing[Không tự đoán: lưu lại/cấp bản có provenance]
    Exists -->|Có| Hash[Hash APK QA có khớp sidecar CI?]
    Hash -->|Không| WrongFile[Sai file/tải cũ/file biến đổi]
    Hash -->|Có| Source[Source SHA trong UI khớp CI checkout HEAD?]
    Source -->|Không| WrongBuild[BuildConfig/artifact mismatch]
    Source -->|Có| Variant{Đúng flavor/appId/signer?}
    Variant -->|Không| WrongVariant[Nhầm app hoặc lỗi cài/update]
    Variant -->|Có| Repro[Thu steps, device, DB/outbox, backend environment]
    Repro --> Investigate[Điều tra bug thực với source xác định]
~~~

Thứ tự rất quan trọng: **xác nhận bản** trước khi phân tích logic Room/WorkManager. Nếu không, nhóm có thể “sửa lại bug” dù QA đang chạy bản cũ.

### 11.2. Những triệu chứng phổ biến

| Triệu chứng | Giả thuyết đầu tiên | Xác minh |
|---|---|---|
| QA nói đã cài C1 nhưng About Build ghi C0 | Dùng APK cũ | So run/attempt và hash |
| SHA APK khác sidecar | Sai/download đổi bytes | Tính lại từ CI artifact tin cậy |
| About Build SHA đúng nhưng version không đúng | Build variant/metadata sai | Kiểm output-metadata.json và package |
| PR head là P7, màn About Build hiện M9 | CI build merge ref | Kiểm Git HEAD của checkout |
| `adb install -r` lỗi incompatible | Signing certificate khác | `apksigner` fingerprints |
| Cài thành công nhưng icon mở production | Sai launcher/package | `adb shell pm list packages` và labels |
| Hai runs cùng commit, hash khác | CI run metadata/signing/toolchain khác | So inputs, không kết luận wrong source |
| Test chạy xanh nhưng APK không có | Upload path sai/task khác variant | Fail nếu output/metadata thiếu |
| Artifact đã hết hạn retention | Không còn bản bytes đã test | Lưu provenance lâu dài và rebuild minh bạch |
| Gradle dùng cache nhưng source SHA cũ trong app | Generated input không được track hoặc artifact nhầm | Kiểm provider/task inputs/clean build |
| App cài được nhưng backend behavior khác | Test environment/feature flags khác | Ghi endpoint/test conditions |
| QA không giữ dữ liệu cũ sau cài | Đã uninstall hoặc appId đổi | Chọn stable signer/package cho migration test |

### 11.3. Case: bản thử cùng tên nhưng khác commit

~~~text
Downloads/
  app-debug.apk  ← bản cũ C0
Downloads/new/
  app-debug.apk  ← bản mới C1

Nếu chỉ báo filename "app-debug.apk":
  không biết QA cài file nào.

Nếu có:
  Bundle notes-internal-7812345678-1
  SHA-256 của APK trong bundle
  About Build source=full SHA C1
  → Có thể đối chiếu chính xác.
~~~

Không đổi tên file thành `app-C1.apk` bằng tay rồi cho rằng đã có provenance: tên file có thể bị đặt tùy ý. Cần checksum và kênh phát hành.

### 11.4. Case: PR tested merge và code thay đổi ở main

~~~text
PR head P1 không đổi.
Ngày 1 main B1 → merge M1.
Ngày 2 main B2 → merge M2.

Build PR sau khi base đổi:
  tested source M2 khác M1,
  dù PR head vẫn P1.
~~~

Nếu bug chỉ xảy ra ở M2, metadata `SOURCE_REVISION=M2` giúp tìm nguyên nhân do tích hợp với main. Chỉ lưu PR number/head SHA sẽ mất thông tin về base merge thay đổi.

### 11.5. Case: debug keystore thay đổi

Nếu internal debug cài bằng certificate K1 và lần CI sau build K2:

- `applicationId` giống nhau thì thường không update in-place do signature mismatch.
- Có thể gỡ bản internal cũ rồi cài (dữ liệu cũ bị mất), hợp smoke test sạch.
- Nếu cần test Room migration với dữ liệu giữ nguyên, dùng signer nội bộ ổn định qua các build thử, bảo vệ keystore, hoặc fixture migration DB riêng.
- **Không** đưa production keystore vào untrusted PR workflow để giải quyết sự tiện lợi này.

### 11.6. Case: server commit nhưng UI vẫn báo đồng bộ lỗi

Build provenance đã xác định đúng C1. Lúc đó mới debug nghiệp vụ:

~~~text
Room outbox:
  op-42 PENDING
  Client sent operation
  Backend stored op-42
  HTTP response lost
  WorkManager returned Result.retry
~~~

Kiểm idempotency, WorkInfo, backend ledger, account A/B và API contract. Đây là bug domain/runtime, không phải build identity. Có thể đính kết quả unit/instrumented tests của chính run C1 để xem phạm vi đã kiểm, nhưng **test xanh không chứng minh không có bug**.

---

## 12. Kiểm tra metadata tự động thay vì dựa vào ghi chép thủ công

### 12.1. Test Generated BuildConfig của variant internalDebug

Mã JUnit ví dụ trong application module:

~~~kotlin
package com.example.notes

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BuildIdentityTest {
    @Test
    fun identityHasConsistentFields() {
        assertEquals(
            "com.example.notes.internal",
            BuildConfig.APPLICATION_ID
        )

        assertEquals("debug", BuildConfig.BUILD_TYPE)
        assertEquals("internal", BuildConfig.FLAVOR)

        val revision = BuildConfig.SOURCE_REVISION
        val local = revision == "LOCAL"

        assertTrue(
            local || Regex("[0-9a-fA-F]{40}").matches(revision)
        )

        if (!local) {
            assertTrue(BuildConfig.CI_RUN_ID.all(Char::isDigit))
            assertTrue(
                BuildConfig.CI_RUN_ATTEMPT.all(Char::isDigit)
            )
        }
    }
}
~~~

**Lưu ý** test này chỉ hợp khi chạy trên `internalDebug`. Nếu cùng file test được chạy cho `productionDebug` hoặc `release`, các assertion về appId/flavor sẽ fail theo thiết kế. Đặt test trong source set riêng `src/testInternalDebug/java` hoặc tham số hóa expected variant khi cần; quy tắc source set cần kiểm theo AGP setup. Với CI task `testInternalDebugUnitTest`, code test chung `src/test` vẫn chạy trên variant đã chọn.

### 12.2. Kiểm property CI bắt buộc ở workflow phát bản thử

Mẫu `LOCAL` tiện cho local dev, nhưng **không nên được chấp nhận ở artifact CI**. Có thể kiểm ngay trong bash:

~~~bash
test -n "$SOURCE_REVISION"
test "$SOURCE_REVISION" != "LOCAL"
test "$GITHUB_RUN_ID" != ""
test "$GITHUB_RUN_ATTEMPT" != ""
~~~

Sau build, UI/internal smoke test xác minh `BuildConfig.SOURCE_REVISION` khớp SHA đã truyền. Nếu pipeline chỉ xét artifact file tồn tại nhưng BuildConfig vẫn `LOCAL`, bạn chưa đạt mục tiêu traceability.

### 12.3. Kiểm manifest của APK

Android SDK cung cấp công cụ như `apkanalyzer`/`aapt` để xem application ID và versions. Khi cài SDK build-tools tương thích, dùng `apkanalyzer manifest application-id <apk>` hoặc lệnh tương đương theo version.

Điều cần assert:

~~~text
applicationId == com.example.notes.internal
variant == internalDebug (từ output metadata/BuildConfig)
versionName == phiên bản variant thực
versionCode == giá trị đã build
APK file SHA-256 == provenance artifact_sha256
signer certificate phù hợp với kênh phân phối
~~~

Đừng lấy `namespace` thay `applicationId`: trong Gradle, `namespace` định danh package generated code/resource, còn `applicationId` là định danh package được cài và có thể thay bằng flavor suffix.

### 12.4. Sanity check APK download trước khi gửi QA

~~~text
[ ] Bundle name chứa run ID/attempt.
[ ] File APK và sidecar tồn tại, không rỗng.
[ ] APK SHA-256 tính lại khớp sidecar.
[ ] APK ký hợp lệ, signer phù hợp kênh.
[ ] AppId và variant lấy từ build output đúng internalDebug.
[ ] About Build hiện full commit và run tương ứng.
[ ] Unit tests/lint thành công ở cùng checkout.
[ ] Không có production signing secrets trong PR job.
[ ] Tester có hướng dẫn install/upgrade/uninstall tùy signer.
~~~

Nếu QA nhận tệp qua tin nhắn/ổ chia sẻ thay vì CI trực tiếp, checksum đáng tin càng quan trọng. Không báo “đã verify hash” chỉ vì **tệp .sha256 nằm cạnh APK** nhưng không thực sự chạy lệnh so sánh.

### 12.5. Nên tách bản debug và bản gửi qua Play

`internalDebug` có `isDebuggable=true`, phù hợp QA test có ADB/log. `productionRelease` có signing/proguard/versionCode/release policies khác. Một APK debug đã qua test **không thay thế** nghiệm thu release signed AAB. Khi gửi internal release qua Play, cần ghi thêm track, release ID và signing/app bundle provenance.

---

## 13. Bảo mật chuỗi CI và dữ liệu nhận diện

### 13.1. Quyền tối thiểu

Trong workflow mẫu:

~~~yaml
permissions:
  contents: read
~~~

Không cấp `contents: write`, `packages: write` hoặc production deployment credentials nếu job chỉ build APK thử. Không dùng untrusted PR code để mở signing secrets, dù mục đích chỉ là “cài giữ dữ liệu”.

### 13.2. Không rò secret qua BuildConfig hoặc provenance

~~~text
Có thể public trong bản QA:
  appId, versionName, sourceRevision, runId, variant.

Không an toàn để nhúng/ghi log:
  production keystore password/private key,
  bearer token, refresh token, PII,
  hardcoded payment secret, customer notes,
  Play Console credential hoặc file service-account JSON.
~~~

Tất cả nội dung `BuildConfig` có thể trích xuất từ APK bằng công cụ decompile. Một `BuildConfig.DEBUG=false` cũng không biến các chuỗi thành secret được bảo vệ.

### 13.3. Pull request và untrusted code

Workflow `pull_request` vẫn chạy Gradle scripts từ PR; Gradle task có thể thực thi code tùy ý của PR. Cần:

- Không expose production secrets trong PR jobs.
- Quyền token GitHub tối thiểu.
- Review thay đổi workflow/build scripts khi liên quan release.
- Pin third-party actions, đánh giá provenance/dependency supply chain.
- Tách PR validation khỏi signed release job với protected environments/approval.
- Không đổi event sang `pull_request_target` rồi checkout PR code và cấp write/secret access một cách tùy tiện.

### 13.4. Debugging logs cũng cần bảo vệ

Không in toàn bộ env bằng `env`/`printenv` để “bắt SHA”, vì runner có thể chứa dữ liệu nhạy cảm. Chỉ log các trường **đã duyệt** như `SOURCE_REVISION`/run/variant/toolchain version. Artifact CI có retention hữu hạn; nếu issue cần tái hiện lâu dài, lưu records theo chính sách lưu trữ/bảo mật của tổ chức.

### 13.5. Provenance đáng tin cần bằng chứng ngoài văn bản

Một `provenance.txt` do một job không được bảo vệ sinh ra chỉ là **khai báo**. Tin cậy cao hơn cần:

- CI run có audit access và logs.
- Artifact được lưu immutable hoặc versioned, không bị sửa mà vẫn giữ tên.
- Hash được kiểm lại từ tệp thực.
- Signing identity/attestation theo chính sách phát hành.
- Review và giới hạn quyền workflow/runner.

Không nói “có file provenance” đồng nghĩa “bảo đảm phần mềm không bị giả mạo”.

---

## 14. Mẫu báo cáo lỗi QA có thể tái hiện

### 14.1. Thông tin một issue

~~~text
Tiêu đề:
  Outbox note-17 bị treo PENDING sau mất phản hồi server

Build identity:
  applicationId: com.example.notes.internal
  versionName: 1.4.0-internal
  versionCode: 42
  variant: internalDebug
  sourceRevision: <full SHA từ About Build>
  ciRunId: 7812345678
  ciRunAttempt: 1
  artifactBundle: notes-internal-7812345678-1
  apkSha256: <hash kiểm từ APK QA cài>
  signerCert: <fingerprint nếu có>

Environment:
  Device/API level/locale:
  Backend environment:
  Network mode:
  Room schema version:
  Initial outbox state (dữ liệu giả):

Reproduction:
  1. Lưu note với operationId giả op-42 khi offline.
  2. Cho WorkManager chạy khi mạng có.
  3. Giả lập server commit nhưng HTTP reply bị mất.
  4. Mở lại màn hình và quan sát outbox.

Expected:
  Retry idempotent, ghi chú không mất, UI hiển thị đúng.

Observed:
  Ghi trạng thái đo thực (không đoán).

Test evidence:
  Unit/Room/Worker tests của CI run tương ứng.
  Log redacted; không kèm token/nội dung note thật.
~~~

### 14.2. Tại sao cần đủ source, run, artifact, thiết bị?

| Thiếu | Điều gì khó xác định? |
|---|---|
| Source SHA | Dev không biết mã nào chạy |
| CI run/attempt | Không tìm đúng log/config |
| APK hash | Không biết tệp có bị thay hoặc tải nhầm |
| applicationId | Có thể đang mở production app |
| Signer certificate | Không giải thích lỗi nâng cấp |
| Device/API | Có thể lỗi tương thích |
| Backend/test account | Có thể hành vi phụ thuộc server/session |
| Room data/state | Không tái hiện offline-first logic |

Không cần thu thập PII để đủ bằng chứng. Dùng dữ liệu giả/ẩn danh và IDs chỉ có ý nghĩa trong test.

### 14.3. Mẫu phản hồi khi không có bằng chứng build

Nếu QA chỉ gửi screenshot mà không có run/commit:

> “Ảnh chụp hiện chưa có build ID. Hãy mở mục Thông tin bản thử và gửi chuỗi build identity, cùng tên bundle và checksum nếu còn APK. Trước khi xác định đúng bản, chưa thể kết luận lỗi còn tồn tại trên commit mới.”

Đây không phải từ chối phân tích; đó là tách việc **xác minh bản** khỏi việc **chẩn đoán bug** để tránh kết luận sai.

---

## 15. Ma trận nghiệm thu 60 tình huống

Các ca trong ma trận dùng một repo Android có `internalDebug` và pipeline tương tự mục 6. Không phải mọi ca đều chạy bằng JUnit: một số là kiểm soát quy trình CI, Gradle, artifact, bảo mật hoặc thiết bị.

| Mã | Điều kiện/diễn biến | Kết quả cần chứng minh |
|---|---|---|
| CI-01 | Checkout Git HEAD hợp lệ | Ghi full tested revision |
| CI-02 | `git status --porcelain` rỗng | CI checkout sạch trước build |
| CI-03 | Source bị sửa trong working tree | Fail hoặc ghi rõ dirty, không giả commit sạch |
| CI-04 | PR checkout merge ref | `SOURCE_REVISION` bằng merge HEAD thật |
| CI-05 | PR head khác merge SHA | Lưu cả hai với đúng vai trò |
| CI-06 | Base main đổi, PR head không đổi | Tested merge SHA có thể đổi |
| CI-07 | Build từ local không truyền CI inputs | UI ghi LOCAL/local/0 |
| CI-08 | CI artifact nhưng SOURCE_REVISION=LOCAL | Fail release artifact validation |
| CI-09 | Git branch force-push | Không dùng branch làm ID duy nhất |
| CI-10 | Hai commits cùng versionName | Vẫn phân biệt bằng SHA/run |
| CI-11 | Hai runs cùng commit | Phân biệt bằng run ID |
| CI-12 | Rerun cùng workflow run ID | Phân biệt bằng attempt |
| CI-13 | Run attempt 1 và 2 có metadata khác | Hash APK có thể khác |
| CI-14 | Variant `internalDebug` | Đúng applicationId suffix |
| CI-15 | Variant `productionRelease` | Không được phát nhầm làm internal |
| CI-16 | `namespace` khác `applicationId` | Kiểm đúng appId được cài |
| CI-17 | VersionName giống nhau ở hai runs | Không dùng làm provenance duy nhất |
| CI-18 | VersionCode giống nhau ở hai APK debug | Không kết luận cùng source |
| CI-19 | VersionCode dự định phát Play | Kiểm giới hạn/chính sách tăng |
| CI-20 | BuildConfig tự thêm source/run fields | Có `buildConfig=true` đúng module |
| CI-21 | App import nhầm Library BuildConfig | Sửa thành application BuildConfig |
| CI-22 | CI properties không phải 40 hex | Từ chối theo contract Git SHA-1 mẫu |
| CI-23 | CI run ID thiếu | Không phát nhãn “đã truy vết” |
| CI-24 | About Build hiển thị short SHA | Có đường copy full SHA |
| CI-25 | About Build có account token | Không được phép, loại bỏ secret |
| CI-26 | `lintInternalDebug` fail | Không upload APK PASS |
| CI-27 | `testInternalDebugUnitTest` fail | Không đánh nhãn bản đạt |
| CI-28 | Chỉ chạy JVM tests | Không nói đã test UI trên thiết bị |
| CI-29 | Emulator test ở checkout khác | Không gộp PASS cho APK hiện tại |
| CI-30 | Job assemble đúng `internalDebug` | APK variant đúng |
| CI-31 | Output metadata thiếu | Fail, không đoán file |
| CI-32 | Metadata có application ID production | Fail internal artifact |
| CI-33 | Metadata có nhiều APK splits | Thu đủ/tách chiến lược, không chọn bừa |
| CI-34 | Metadata version khác hardcode sidecar | Dùng metadata thực |
| CI-35 | APK output không tồn tại | Không upload artifact rỗng |
| CI-36 | APK hash tính trước bước ký | Sai; tính sau signing/package |
| CI-37 | APK và sidecar có hash khớp | Kiểm byte identity |
| CI-38 | APK/sidecar mismatch | Dừng cài/điều tra nguồn file |
| CI-39 | Hash ZIP artifact khác hash APK | Biết băm đúng đối tượng |
| CI-40 | Hash AAB khác APK Play-generated | Không coi khác source |
| CI-41 | Sửa APK rồi sửa sidecar trong kho không tin cậy | Không chứng minh authenticity |
| CI-42 | Signing certificate F1/F2 khác | Không update cùng appId bình thường |
| CI-43 | `adb install -r` lỗi UPDATE_INCOMPATIBLE | Kiểm signer trước |
| CI-44 | QA uninstall internal trước cài | Không gọi Room migration PASS |
| CI-45 | QA cần giữ dữ liệu Room qua update | Signer internal ổn định hoặc fixture |
| CI-46 | Internal và production cùng cài | Hai app IDs tách biệt |
| CI-47 | PR build được cấp production keystore | **Không được phép** |
| CI-48 | Workflow token có write permission không cần | Giảm quyền |
| CI-49 | Build actions không được pin/check | Cần kiểm supply-chain |
| CI-50 | Dynamic dependency `1.+` | Khó tái lập, pin/lock deps |
| CI-51 | JDK/Gradle/AGP khác | Ghi toolchain, so inputs |
| CI-52 | Gradle cache trả stale BuildConfig | Sửa khai inputs, không đổi nhãn |
| CI-53 | Rerun artifact name trùng | Đưa attempt vào tên |
| CI-54 | CI artifact hết hạn | Lưu provenance và retention hợp lý |
| CI-55 | Cùng source nhưng hash khác do run metadata | Hợp lý; không kết luận sai source |
| CI-56 | Mục tiêu byte-for-byte reproducible | Không nhúng run timestamp ngẫu nhiên |
| CI-57 | QA gửi screenshot không có identity | Yêu cầu đủ build evidence |
| CI-58 | QA có identity và hash khớp | Có thể debug runtime/reproduction |
| CI-59 | Report chứa PII/nội dung note thật | Redact, dùng dữ liệu giả |
| CI-60 | Kết thúc workflow | Đúng SHA/run/variant/hash/test status, QA nhận diện được |

**Tiêu chí PASS tổng thể:** một APK thử cụ thể có thể truy ngược tới **Git checkout thực**, **lần CI thực**, **Gradle variant**, **tệp đã xác minh hash**, **signer/package**, **kết quả test** và **identity hiển thị trong app**. Không chỉ cần build thành công; người nhận phải **phân biệt và kiểm đúng artifact**.

---

## 16. Bài thực hành: nhiều bản thử, cùng hoặc khác nguồn

### 16.1. Quy định chung

Đây là **kịch bản giả định**. Các SHA ngắn và hash `H1/H2` dùng làm **ký hiệu**, không phải hash thực được tính. Khi triển khai thực, SHA Git được ghi bằng full 40 hex (theo contract ví dụ) và SHA-256 APK là 64 hex.

Mỗi biến thể A–F **độc lập** nếu không nói rõ liên quan. Không cộng/đếm các run riêng thành một dòng timeline chung hoặc tự suy APK bytes trùng chỉ vì source SHA giống.

Quy tắc:

~~~text
Một "bản thử có thể nhận diện" cần:
  1. sourceRevision từ checkout HEAD thực tế,
  2. CI run ID / attempt,
  3. Gradle variant + app ID,
  4. artifact SHA-256 sau build,
  5. signing certificate khi cần upgrade,
  6. thông tin trong About Build khớp sidecar.
~~~

### 16.2. Kịch bản A — Hai CI runs cùng commit

~~~text
Source checkout: commit C1 (cùng source sạch)
Variant: internalDebug
App ID: com.example.notes.internal
Version: 1.4.0-internal (42)

Run A:
  github.run_id = 7812345678
  github.run_attempt = 1
  BuildConfig.CI_RUN_ID = "7812345678"
  BuildConfig.CI_RUN_ATTEMPT = "1"
  signer fingerprint = F1
  APK hash = H1

Run B:
  github.run_id = 7812345678
  github.run_attempt = 2
  BuildConfig.CI_RUN_ID = "7812345678"
  BuildConfig.CI_RUN_ATTEMPT = "2"
  signer fingerprint = F1 (giả định cùng signer)
  APK hash = H2 (giả định khác H1)
~~~

**Câu hỏi A:**

1. Hai APK có cùng source không?
2. Có phải cùng CI attempt không?
3. Vì sao H1 và H2 khác dù cùng source và signer?
4. Có được tuyên bố “build chưa reproducible” chỉ từ H1 ≠ H2 không?
5. Đặt tên hai bundle thế nào để không va chạm?
6. Nếu QA gửi issue chỉ ghi `versionName=1.4.0-internal`, còn thiếu gì?

### 16.3. Kịch bản B — PR head khác merge checkout

~~~text
PR #120 head: P7
Main base: B9
Checkout mà workflow thực sự build: M9 = merge(B9,P7)
CI run: 7812345800 / 1
BuildConfig.SOURCE_REVISION = M9
provenance.pr_head_sha = P7
~~~

**Câu hỏi B:**

1. Source revision chính của APK nên là P7 hay M9?
2. Vì sao nên lưu thêm P7?
3. Nếu QA báo SHA M9 “không trùng PR head” thì có phải build sai không?
4. Main base đổi sang B10 trong khi PR head giữ P7, merge checkout M10 có phải cùng source tree với M9 không?

### 16.4. Kịch bản C — Cùng appId nhưng signer khác

~~~text
QA đã cài:
  com.example.notes.internal
  signed by F1
  có Room database với note-17

Bản thử mới:
  com.example.notes.internal
  signed by F2
  same versionCode 42
  source C2 (bản sửa migration)
  
Lệnh: adb install -r notes-internal-debug.apk
Kết quả: UPDATE_INCOMPATIBLE / signature mismatch
~~~

**Câu hỏi C:**

1. Lỗi do `versionCode=42` trùng, do source C2 hay do signer?
2. Nếu QA uninstall rồi cài lại, có kiểm chứng migration database từ bản trước không?
3. Để giữ dữ liệu và test migration, cần thay đổi điều gì trong quy trình build?
4. Dùng keystore production trong PR workflow có phù hợp không?

### 16.5. Kịch bản D — Artifact nhầm và checksum lệch

~~~text
CI bundle chính thức:
  notes-internal-7812346000-1
  source=C3
  expected APK SHA256=H3

QA tải một file tên app-debug.apk từ thư mục chung.
QA tính SHA256=H0, H0 != H3.
About Build trong APK đang cài ghi source=C0.

C3 chứa sửa lỗi Room/WorkManager.
C0 chưa có sửa.
~~~

**Câu hỏi D:**

1. Có thể kết luận bug vẫn tồn tại ở C3 không?
2. Hành động ưu tiên là sửa code hay xác minh bản thử?
3. Cần làm gì để QA lấy đúng APK?
4. Có nên đổi tên file cũ thành `app-C3.apk` và sửa checksum cho giống không?

### 16.6. Kịch bản E — Cùng commit, thay toolchain

~~~text
Build A và B:
  Git SHA C4
  Variant internalDebug
  Cùng CI_RUN_ID giả lập cố định
  Cùng signing certificate F1

A: JDK/JVM toolchain J1, AGP G1
B: JDK/JVM toolchain J2, AGP G2

APK SHA-256 A = HA
APK SHA-256 B = HB, HA != HB
~~~

**Câu hỏi E:**

1. Hai build có cùng Git source SHA không?
2. Có đủ chứng cứ để nói HA phải bằng HB không?
3. Muốn bit-for-bit reproducibility cần cố định thêm gì?
4. Nếu APK cùng chức năng nhưng byte hash khác, có còn traceable không?

### 16.7. Kịch bản F — Build metadata đúng nhưng binary không tin cậy

~~~text
Một người tải APK từ nguồn không phải CI của nhóm.
Trong About Build APK có:
  sourceRevision=C5
  ciRunId=7812347000

Tệp có sha256 X, file provenance đi kèm cũng ghi X.
Không có quyền truy cập run CI gốc, không rõ signer.
~~~

**Câu hỏi F:**

1. Có đủ chứng minh APK chắc chắn được build từ C5 không?
2. Vì sao hash APK khớp file provenance tự kèm vẫn chưa đủ?
3. Cần xác minh qua kênh và bằng chứng nào trước khi tin bản này?
4. Màn About Build đóng vai trò gì và **không** đóng vai trò gì?

---

## 17. Đáp án bài thực hành

### 17.1. Đáp án A — Cùng commit, khác CI attempt

1. **Cùng source theo giả định bài:** cả hai build cùng checkout sạch C1. Thông tin này không tự chứng minh mọi input/toolchain giống, nhưng xác định revision nguồn bằng nhau.
2. **Không cùng attempt:** A là run `7812345678/1`, B là `7812345678/2`. `run_id` có thể giữ nguyên khi rerun còn `run_attempt` tăng.
3. APK chứa `CI_RUN_ATTEMPT` khác nhau; nên ngay cả khi cùng signing identity F1 và cùng mã Kotlin nghiệp vụ, bytes được đóng gói có thể khác, phù hợp dữ kiện H1 ≠ H2.
4. **Không.** Một phép thử byte-for-byte reproducibility phải cố định cả đầu vào run metadata, signing, toolchain, timestamps và các nguồn nondeterminism. Hai runs A/B cố ý nhúng attempt khác nên không phải thí nghiệm giữ mọi input giống nhau.
5. Tên bundle hợp lệ: `notes-internal-7812345678-1` và `notes-internal-7812345678-2`. Trong mỗi bundle có APK và checksum riêng; không trộn hai sidecars.
6. VersionName chưa đủ: cần full source SHA, CI run/attempt, variant/appId, hash APK và signer khi phân tích update. Nếu QA chỉ có versionName, chưa biết đang chạy A hay B.

**Kết luận A:** hai bản **cùng revision** nhưng **khác lần xây dựng** và **khác bytes**, vẫn là hai bản thử có thể truy vết rõ ràng.

### 17.2. Đáp án B — PR head khác tested merge

1. **M9** là sourceRevision của APK vì nó là checkout mà Gradle thực sự compile.
2. **P7** được lưu để ánh xạ run về PR head và giúp review diff, nhưng không thay thế M9.
3. **Không mặc định sai.** CI default pull_request checkout có thể dùng merge ref; kiểm `git rev-parse HEAD` trong logs và `provenance.source_revision`. Nếu cùng M9, metadata nhất quán.
4. **Không được giả định cùng source tree.** Base B10 khác B9, merge M10 có thể mang các thay đổi mới từ main dù PR head P7 giữ nguyên; ít nhất commit identity khác và cần so tree/content nếu muốn kết luận mã ứng dụng tương đương.

**Kết luận B:** “cùng PR head” không đồng nghĩa “cùng checkout đã test” khi base branch thay đổi.

### 17.3. Đáp án C — Update signature mismatch

1. Theo dữ kiện, nguyên nhân lỗi **là certificate F2 khác F1** của cùng application ID. Source C2 và versionCode 42 không giải quyết được signature mismatch.
2. **Không.** Uninstall xóa dữ liệu ứng dụng thông thường, nên test Room migration từ database của bản trước **không còn trạng thái đầu vào**.
3. Cần một **signer nội bộ ổn định** cho chuỗi APK dùng để kiểm update/migration, cùng `applicationId`, version/update rules phù hợp; hoặc test migration bằng database fixture chuyên biệt. Khóa được bảo vệ theo CI permissions, không công khai.
4. **Không phù hợp** dùng production keystore trong untrusted PR job. Tách release signing khỏi PR validation.

**Kết luận C:** muốn test migration trên dữ liệu giữ nguyên, phải kiểm danh tính cài đặt/signing trước khi kiểm schema migration.

### 17.4. Đáp án D — APK cũ, checksum lệch

1. **Không thể kết luận bug còn ở C3**: QA đang chạy C0, hash H0 khác hash chính thức H3.
2. Ưu tiên **xác minh bản thử**. Trước hết tải chính artifact của run C3 từ CI đáng tin, tính lại SHA-256 và kiểm màn About Build.
3. Dùng bundle `notes-internal-7812346000-1`, tải APK cùng sidecar, kiểm hash H3, cài đúng appId/signing rồi chụp identity. Nếu không thể nâng cấp do certificate, giải quyết signer/đường cài theo nhu cầu dữ liệu thử.
4. **Không được.** Đổi tên file không thay bytes và sửa checksum cho “giống” là làm mất bằng chứng kiểm chứng. Hash phải được tính từ file thực.

**Kết luận D:** đây là **wrong artifact** chứ chưa phải bằng chứng regression trong mã C3.

### 17.5. Đáp án E — Cùng commit, toolchain khác

1. **Có**, cùng Git source SHA C4 theo đề.
2. **Không đủ** để yêu cầu HA = HB: JDK/AGP khác có thể tạo generated code/packaging khác. Ngay cả khi JDK/AGP giống, còn signing, dependencies, timestamps, metadata và OS inputs cần kiểm soát.
3. Muốn test reproducibility: dùng cùng source tree, khóa Gradle wrapper/AGP/Kotlin/JDK/SDK/dependencies/flags, signing key, deterministic archiving, không nhúng timestamp/run metadata thay đổi; xây hai lần trong môi trường tương đương và so SHA của APK cuối.
4. **Có thể vẫn traceable** nếu cả HA/HB được lưu riêng cùng C4, run/attempt, build environment và signing metadata; truy nguồn không đòi bytes trùng khi inputs khác.

**Kết luận E:** “cùng commit” mạnh hơn “cùng branch”, nhưng yếu hơn “cùng toàn bộ inputs và bit-for-bit output”.

### 17.6. Đáp án F — Metadata tự khai không chứng thực nguồn

1. **Chưa đủ.** Một APK bên ngoài có thể tự nhúng chuỗi C5 và run ID giả, kể cả khi không do CI chính thức tạo.
2. File provenance tự kèm có thể bị cùng một tác nhân sửa lại; hash khớp chỉ chứng minh hai **khai báo bytes** nhất quán, không chứng minh nguồn tin cậy.
3. Cần truy CI run thực trong repository/workflow đáng tin, kiểm SHA APK theo hồ sơ CI đã công bố, quyền artifact/immutability, signing certificate và provenance/attestation hợp lệ nếu áp dụng.
4. Màn About Build hữu ích cho **nhận diện/bug triage**, nhưng **không phải chữ ký số chống giả mạo**. Tin cậy có được nhờ chuỗi phát hành, xác minh hash và signer.

**Kết luận F:** nhận diện ≠ xác thực xuất xứ. Hash phải được đối chiếu từ một **nguồn độc lập đáng tin**, không chỉ từ một file đi kèm không rõ tác giả.

### 17.7. Bảng tổng hợp không trộn các ca

| Kịch bản | Cùng source? | Bytes APK bắt buộc trùng? | Vấn đề chính |
|---|---|---|---|
| A | Cùng C1 | **Không**; attempt nhúng khác | Trace hai reruns |
| B | Build từ M9, PR head P7 | Không đặt giả định so bytes | Phân biệt tested merge và head |
| C | Bản mới C2 so với bản cũ | Không | Certificate mismatch, migration |
| D | QA dùng C0 thay C3 | **Không**; hash sai | Wrong artifact |
| E | Cùng C4 | **Không**, toolchain khác | Rebuild inputs |
| F | Chỉ có claim C5, chưa xác thực | Không thể kết luận | Trust/provenance |

Không cộng `H1/H2/H3`, không suy một hash cụ thể từ các ký hiệu, và không dùng dữ kiện signer của C để giải thích artifact D nếu đề không nói chúng cùng kênh.

### 17.8. Bài tập tự kiểm tra thêm

1. Viết lệnh/đoạn script kiểm artifact metadata có đúng `variantName=internalDebug` và `applicationId=com.example.notes.internal` trước upload.
2. Với source SHA 40 hex của một PR merge, viết một dòng build identity ngắn cho UI và một bản đầy đủ cho bug report.
3. Mô tả bước nào tính checksum; vì sao không được tính trước khi APK được ký?
4. Phân biệt `sha256sum apk` với `apksigner verify --print-certs apk`.
5. Thiết kế cách kiểm thử Room migration **không uninstall** app cũ, đồng thời giữ một signer internal ổn định.
6. Nếu QA chỉ có APK và sidecar tải từ nguồn lạ, hãy liệt kê bước bổ sung để xác thực provenance.
7. Nêu ba đầu vào có thể làm hash APK khác dù `git rev-parse HEAD` giống nhau.
8. Nêu khác biệt giữa test JVM `:app:testInternalDebugUnitTest` và test emulator `:app:connectedInternalDebugAndroidTest`.
9. Nếu workflow build hai variants trong cùng run, cần thêm yếu tố nào để phân biệt hai APK? (*Gợi ý: variant, appId, filename, hashes riêng.*)
10. Nếu artifact hết retention nhưng issue vẫn tồn tại, những bằng chứng nào phải được giữ trước khi hết hạn? (*Gợi ý: hash, full source SHA, run record, version, signing, logs/attestation theo policy.*)

---

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ gọi APK là `app-debug.apk` | Nhầm tệp giữa các runs | Bundle ID run/attempt + checksum |
| Chỉ dùng branch name để nhận diện | Branch di chuyển/force-push | Full tested SHA |
| Gắn nhãn PR head cho build merge | Sai source | `git rev-parse HEAD` |
| Không kiểm working tree sạch | Binary gồm uncommitted code | Fail/mark dirty |
| Hardcode sourceRevision vào app code | App hiển thị SHA cũ | Inject từ CI checkout |
| Giả tạo 40 hex khi build local | QA tưởng CI verified | Nhãn LOCAL/dirty rõ |
| Dùng versionName làm source identity | Nhiều commits có cùng version | Git revision + CI run |
| Dùng Git SHA cho versionCode | Không đúng kiểu/range | Release versioning policy |
| Nhúng APK SHA-256 vào chính APK | Vòng tự tham chiếu | Sidecar sau packaging |
| Tính checksum trên APK trước signing | Hash không khớp artifact cuối | Hash sau ký/đóng gói |
| Hash ZIP rồi so với APK | Sai đối tượng | Hash đúng file |
| Hash AAB rồi so split APK Play | Sai hình thức phân phối | Track Play AAB/PKG riêng |
| Dùng `BuildConfig` chứa secrets | Lộ credential khi decompile | Quản lý secrets ở server/CI |
| Tin BuildConfig là chữ ký số | APK giả có thể chép metadata | CI provenance/signing |
| Hardcode version trong sidecar | Metadata drift | Đọc output-metadata.json |
| Quên verify applicationId | QA cài nhầm production/internal | Validate variant+appId |
| Quên check output existence | Upload artifact rỗng | Fail trước upload |
| Lấy APK đầu tiên trong thư mục nhiều splits | Không cài được hoặc thiếu splits | Chọn/đóng gói bộ đầy đủ |
| Rerun trùng tên bundle | Ghi đè/va chạm artifact | Run ID + attempt |
| `continue-on-error` cho tests rồi upload PASS | False green | Bắt buộc gating thực |
| Tách build APK từ test commit khác | Không chứng minh APK đã test | Same checkout hoặc test exact APK |
| Nói đã test device vì JVM tests pass | Quá phạm vi | Thêm emulator tests riêng |
| Debug keystore runner khác nhau | Update không được | Ký internal ổn định khi cần |
| Uninstall để vượt signer lỗi rồi test migration | DB đã bị xóa | Upgrade cùng signer/fixture |
| Dùng production keystore cho untrusted PR | Nguy cơ khóa ký bị lộ | Protected release pipeline |
| Dùng `pull_request_target` chạy mã PR và có secrets | Nguy cơ supply-chain | Quyền tối thiểu/không chạy untrusted |
| Build với dynamic dependency versions | Hai lần resolve khác | Pin/lock/verify dependencies |
| Không ghi toolchain | Khó giải thích hash khác | Pin JDK/AGP/Gradle/SDK |
| Coi `FROM-CACHE` là sai tự động | Tắt cache vô ích | Kiểm task inputs |
| Nhúng run ID khác rồi đòi APK bytes giống | Reproducibility test sai thiết kế | Cố định metadata cho phép so bit |
| Không kiểm signer khi `adb install -r` lỗi | Debug sai nguyên nhân | apksigner certificate |
| APK file hash khớp sidecar không tin cậy | Không chứng minh authenticity | Đối chiếu kênh CI tin cậy |
| Không lưu identity trước artifact expiry | Không tìm lại được bản QA | Retention/hồ sơ provenance |
| Bug report chỉ screenshot giao diện | Không phân biệt mã đã fix chưa | About Build copy metadata |
| Đưa note thật/token vào bug report | Lộ dữ liệu nhạy cảm | Fake/Redact dữ liệu |

---

## 19. Checklist nghiệm thu

### Source và build inputs

- [ ] Có đúng một checkout/revision Git xác định cho test và assemble.
- [ ] `SOURCE_REVISION` lấy từ `git rev-parse HEAD` thực sau checkout.
- [ ] Phân biệt PR tested merge SHA và PR head SHA.
- [ ] CI checkout sạch; build local dirty được dán nhãn trung thực.
- [ ] Gradle wrapper, AGP, Kotlin, JDK, SDK và dependencies có chính sách pin/record.
- [ ] Không dùng dynamic dependency không kiểm soát trong bản thử cần truy vết.
- [ ] Không dùng build timestamp/run ID làm bằng chứng byte-for-byte reproducibility.
- [ ] Không sửa source hoặc variant lén giữa test và assemble.

### Gradle variant và identity

- [ ] Bản QA được tạo từ đúng `internalDebug`.
- [ ] `applicationId` internal khác production để tránh cài đè nhầm.
- [ ] `versionName`/`versionCode` lấy đúng output build.
- [ ] `BuildConfig.SOURCE_REVISION`/`CI_RUN_ID`/`CI_RUN_ATTEMPT` được sinh từ CI inputs.
- [ ] `BuildConfig` của application module không nhầm với library.
- [ ] Màn About Build hiển thị đủ variant, appId, version và short SHA.
- [ ] Có đường copy full SHA và run/attempt cho bug report.
- [ ] Không nhúng secret/token/PII vào `BuildConfig` hay provenance.

### Workflow và artifact

- [ ] Lint/unit tests chạy thành công trước khi bản được đánh nhãn PASS.
- [ ] Emulator/instrumented tests được ghi rõ trạng thái nếu có, không giả vờ đã chạy.
- [ ] CI kiểm `output-metadata.json`, đúng variant, appId và số output files.
- [ ] APK thực tồn tại trước upload.
- [ ] SHA-256 được tính trên **APK hoàn chỉnh sau signing**.
- [ ] `.sha256` và `provenance.txt` upload cùng APK.
- [ ] Bundle name có CI run ID và attempt, không va chạm rerun.
- [ ] Nếu tạo nhiều APK/AAB/splits, metadata/hash được phân biệt từng file.
- [ ] Artifact có retention/audit phù hợp nhu cầu tái hiện lâu dài.
- [ ] Workflow có permissions tối thiểu và dependency/action supply-chain controls.

### Cài đặt, signing và QA

- [ ] QA kiểm SHA-256 của file APK tải từ kênh CI đáng tin.
- [ ] QA so About Build với provenance, không chỉ tên file.
- [ ] `applicationId` và signer certificate phù hợp bản đang cài.
- [ ] Nếu test nâng cấp giữ dữ liệu, dùng signing identity ổn định.
- [ ] Không gỡ app rồi tuyên bố Room migration từ DB cũ đã pass.
- [ ] Không so AAB hash với split APK trên thiết bị Play như cùng một file.
- [ ] Bug report có build identity, device/API, môi trường backend và reproduction steps.
- [ ] Không đưa dữ liệu ghi chú thật, credential hay receipt vào logs/issue.
- [ ] Khi hash mismatch, dừng phân tích bug code cho tới khi nhận đúng artifact.
- [ ] Khi identity khớp, mới truy vấn test results/Room/WorkManager runtime behavior.

**Kết luận:** Một quy trình CI tốt không chỉ trả “BUILD SUCCESSFUL”. Nó nối **source commit/checkout sạch → variant/inputs xác định → lint/tests → APK đã ký → SHA-256/provenance → package đúng → About Build trên thiết bị**. Hai lượt build có thể xuất phát từ cùng nguồn nhưng có hash APK khác vì run metadata/signing/toolchain. Điều quan trọng với bản thử là **dấu vết rõ và kiểm chứng được**, không suy diễn bytes hay chức năng chỉ từ tên file hoặc versionName.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Configure build variants](https://developer.android.com/build/build-variants)
- [Android Developers — Configure the app module](https://developer.android.com/build/configure-app-module)
- [Android Developers — Build your app from the command line](https://developer.android.com/build/building-cmdline)
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing)
- [Android Developers — Build and run your app](https://developer.android.com/studio/run)
- [Android Developers — APK Analyzer](https://developer.android.com/studio/build/apk-analyzer)
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner)
- [Android Developers — apkanalyzer](https://developer.android.com/tools/apkanalyzer)
- [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle)
- [Android Developers — Set up continuous integration](https://developer.android.com/build/ci)
- [Android Developers — Test apps on Android](https://developer.android.com/training/testing)
- [Android Developers — Instrumented tests](https://developer.android.com/training/testing/instrumented-tests)
- [Android Developers — Room database migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [Android Developers — Test WorkManager integration](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing)
- [Android Developers — Jetpack Compose testing](https://developer.android.com/develop/ui/compose/testing)
- [GitHub Docs — Variables in Actions workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/variables)
- [GitHub Docs — Contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts)
- [GitHub Docs — Events that trigger workflows](https://docs.github.com/en/actions/reference/events-that-trigger-workflows)
- [GitHub Docs — Store and share data with workflow artifacts](https://docs.github.com/en/actions/using-workflows/storing-workflow-data-as-artifacts)
- [GitHub Docs — Security hardening for GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)
- [GitHub Actions — upload-artifact](https://github.com/actions/upload-artifact)
- [Gradle — Dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle — Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
- [Google Play — App signing](https://support.google.com/googleplay/android-developer/answer/9844279)
- [Git — rev-parse](https://git-scm.com/docs/git-rev-parse)
- [Git — status porcelain format](https://git-scm.com/docs/git-status)
