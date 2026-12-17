# Quản lý secret, chứng chỉ và khóa ký trong CI

## 1. Một bản build thành công chưa chắc là một bản build an toàn

Nhóm phát triển ứng dụng **Sổ tay hiện trường** có mã nguồn Android (Kotlin) và iOS (Swift). Mỗi pull request cần chạy kiểm thử; khi phát hành, pipeline xuất Android App Bundle (AAB) cho Google Play và bản lưu trữ/Xcode archive rồi xuất IPA để gửi App Store Connect hoặc TestFlight. Ứng dụng còn sử dụng API của backend. Một ngày, nhân viên mới muốn sửa lỗi “CI không ký được” nên tải `release-upload.jks` và chứng chỉ iOS `distribution.p12` vào repository, đưa password vào YAML và bật `set -x` để xem lệnh chạy. Build có thể xanh, nhưng khả năng cập nhật app hoặc quyền phát hành đã bị phơi lộ.

Vấn đề không dừng ở việc “giấu chuỗi mật khẩu”. CI là một **môi trường thực thi mã** từ commit và từ các dependency/actions/scripts. Người có thể sửa workflow hoặc build script có thể đọc secret khi job có quyền; runner có thể để lại keystore trong workspace, cache, artifacts và debug logs; file được mã hóa trong repository vẫn có thể bị giải mã bởi bất kỳ job nào được cấp khóa. Trên Android, **upload key** và **app signing key** có vai trò khác nhau; trên iOS, **certificate**, **private key**, **provisioning profile** và **App Store Connect API key** không thể thay cho nhau.

Bài thuộc chương **Build và CI/CD** của module **MOBILE_APPLICATION_DEVELOPMENT**, về thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, offline/background tasks và cân nhắc giải pháp đa nền tảng. `SPECIAL_NOTE` được giao rỗng. Các đường dẫn workflow, tài khoản, alias và ID trong bài đều là **fixture đào tạo**, không phải credentials hoặc kết quả chạy pipeline thật.

### 1.1. Mục tiêu

Sau bài này bạn có thể:

- Liệt kê mọi secret và identity mà pipeline cần; phân biệt **sensitive value**, **private key**, **public certificate**, **provisioning profile**, **signed artifact** và **API token**.
- Phác họa threat model cho push, fork pull request, protected branch, tag, release approval, cache/artifact và shared/self-hosted runner.
- Thiết kế CI **hai lớp**: PR build/test không secret phát hành và trusted release job mới được giải mã signing material, sau khi chính sách branch/environment approval đáp ứng.
- Dùng scoped secret manager/OIDC/workload identity khi nhà cung cấp hỗ trợ, và quản lý các credential dài hạn chưa thể thay bằng federation.
- Ký Android đúng luồng Play App Signing: **upload key** của nhóm khác **app signing key** do Google Play quản lý khi dùng dịch vụ này; test xác thực APK/AAB/signing identity.
- Ký và export iOS với **Apple Distribution certificate + private key**, provisioning profile/entitlements phù hợp, Keychain tạm và quyền App Store Connect riêng.
- Biết khi nào nên dùng Xcode automatic signing, manual signing, Fastlane, CI chạy macOS hoặc dịch vụ build được quản lý.
- Viết pipeline có **secret isolation, least privilege, log masking + no logging by design, ephemeral credentials, cleanup, artifact provenance** và release gates.
- Lập kế hoạch **rotation, revocation, lost key recovery, expiry monitoring, incident response** và test các trường hợp secret absent/wrong/expired.
- Tạo bảng kiểm thử và bài thực hành chứng minh không có secret bị lộ, không ký nhầm bản PR, không đưa debug artifact lên production.

### 1.2. Fixture xuyên bài

| Tên thử | Ý nghĩa | Điều kiện |
|---|---|---|
| `APP-101` | Sản phẩm có Android package `com.example.fieldnotes` và iOS bundle ID cùng tên. | ID chỉ là ví dụ. |
| `PR-17` | Pull request từ nhánh không tin cậy, có thay đổi build script. | **Không** được dùng release secrets. |
| `REL-42` | Release tag/commit đã được bảo vệ và phê duyệt. | Có thể dùng signing job nếu policy đạt. |
| `ANDROID_UPLOAD_JKS` | Keystore chứa **upload private key** cho Google Play. | Không commit/đưa vào cache/artifact. |
| `UPLOAD_KEY_ALIAS` | Alias bên trong keystore. | Không phải password, nhưng thuộc config signing. |
| `IOS_DISTRIBUTION_P12` | PKCS#12 gồm signing identity (certificate + private key). | Chỉ trên trusted macOS runner. |
| `IOS_PROFILE` | Provisioning profile cho App Store/TestFlight. | Phải khớp Team/App ID/entitlements/certificate. |
| `ASC_API_P8` | App Store Connect API private key để ủy quyền API. | **Không phải** iOS code-signing key. |
| `PLAY_PUBLISH_CRED` | Credential CI gọi Google Play Developer API. | Quyền phát hành riêng với upload signing. |
| `KID-OLD`/`KID-NEW` | Key IDs/aliases trong tình huống rotation. | Không tạo key thật. |
| `t0/t1/t2` | Mốc thời gian giả của ca kiểm thử. | Không phải timestamp pipeline thật. |

Không có `PRACTICE_CONTEXT` bổ sung; các ca thực hành dưới đây độc lập với nhau và dùng giá trị giả, không yêu cầu tạo/tải khóa riêng thật.

## 2. Khái niệm: điều gì phải giữ bí mật và điều gì có thể công khai?

### 2.1. Bảng phân biệt

| Đối tượng | Bản chất | Có thể công bố? | Dùng vào việc gì? |
|---|---|---|---|
| `.jks` chứa private upload key | Kho private key được bảo vệ bằng password. | **Không**. | Ký Android AAB/APK trước upload. |
| Upload key alias | Identifier trong keystore. | Có thể không phải secret, nhưng không cần quảng bá. | Chọn key đúng trong keystore. |
| Keystore/key password | Secret cho keystore/private key. | **Không**. | Mở signing identity. |
| Public signing certificate `.cer`/`.pem` (không có private key) | Public key + metadata/chứng thực. | Có thể chia sẻ theo nhu cầu. | Fingerprint/API provider/signature verification. |
| Fingerprint SHA-256 của certificate | Hash nhận diện public certificate. | Thường có thể công khai. | Pin/register signature identity, audit. |
| iOS `.p12`/`.pfx` chứa private key | PKCS#12 archive có thể có password. | **Không**. | Import code-signing identity vào Keychain. |
| iOS `.mobileprovision` | Profile Apple ký, chứa App ID, Team, entitlements, certificate liên quan. | Không phải private key; **không tự coi là public artifact**. | Chỉ định device/distribution/entitlement hợp lệ. |
| App Store Connect `.p8` API key | Private key ký JWT để gọi App Store Connect API. | **Không**. | Quản trị/upload qua API theo quyền được cấp. |
| Apple APNs `.p8` key | Private key gọi APNs. | **Không**, nhưng khác `ASC_API_P8`. | Server push notifications, không dùng để code-sign app. |
| Google Play API credential/OIDC-derived token | Ủy quyền API. | **Không**. | Upload/rollout release, không ký APK. |
| Public AAB/APK/IPA | Output chương trình, có thể chứa thông tin nhúng. | Chỉ sau release policy. | Phân phối/test; không lưu secret vào app bundle. |
| Build timestamp/version code | Metadata không nhạy cảm theo ngữ cảnh. | Có thể công khai. | Trace build/reproducibility. |

**Quy tắc:** secret thường là thứ **cấp quyền hoặc cho phép tạo chữ ký**. Certificate công khai không có private key **không ký được**. Một file base64 hóa hoặc encrypted file trong Git vẫn cần quản lý **khóa giải mã và người có quyền dùng khóa**, không tự thành an toàn chỉ vì tên file khó đọc.

### 2.2. Integrity, confidentiality và authorization là ba yêu cầu khác nhau

- **Confidentiality:** người không được phép không lấy được secret/private key.
- **Integrity/provenance:** release artifact thật sự đến từ commit/trust pipeline được kiểm soát và chữ ký hợp lệ.
- **Authorization:** job có quyền ký/upload lên track nào, do ai phê duyệt, thời gian nào.

Một runner có password nhưng chạy code không được tin tưởng có thể ký artifact độc hại một cách **hoàn toàn hợp lệ về mặt chữ ký**. Vì thế release approval + protected workflow + dependency isolation quan trọng không kém giữ password.

### 2.3. Chữ ký code không mã hóa ứng dụng

Android/iOS code signing chứng minh identity/integrity trong chuỗi phân phối theo cơ chế OS/store. Nó **không** giấu nội dung binary, không đảm bảo backend token không bị nhúng, không thay transport TLS, và không loại bỏ lỗ hổng lập trình. Người dùng vẫn có thể trích tài nguyên/string trong binary; **đừng** đưa secret vận hành vào app bundle.

## 3. Threat model CI: ai có thể lấy được secret và bằng đường nào?

### 3.1. Vùng tin cậy

~~~mermaid
flowchart TD
  PR[Untrusted PR or dependency change] --> TEST[Low-privilege lint/test build]
  TEST --> REPORT[Sanitized test status]
  MAIN[Protected branch and reviewed workflow] --> APPROVE[Release environment approval]
  APPROVE --> SIGN[Ephemeral trusted signing runner]
  VAULT[Scoped secret store or OIDC federation] --> SIGN
  SIGN --> CHECK[Verify artifact, cert, version, provenance]
  CHECK --> PUB[Store upload API: scoped credential]
  PUB --> RELEASE[Staged production rollout]
  SIGN --> CLEAN[Always cleanup temp keychain/keystore]
  TEST -. No release secrets .-> VAULT
~~~

PR job không được cấp production signing key chỉ vì nó cần build APK debug. Code đã review chưa có nghĩa dependency action, Gradle plugin hoặc shell script của PR được tin; bất kỳ bước chạy code nào trong privileged job đều phải thuộc boundary tin cậy.

### 3.2. Bề mặt tấn công

| Bề mặt | Ví dụ tấn công/lỗi | Kiểm soát |
|---|---|---|
| Fork PR | Sửa Gradle task chạy lệnh đọc env secret. | PR không có release credentials; không chạy code PR trong privileged trigger. |
| Workflow YAML | In `env` hay chạy `set -x`. | Review workflow, policy as code, least privilege, không echo secrets. |
| Dependency/actions | Action từ tag mutable bị thay mã. | Pin immutable commit SHA và audit source/versions. |
| Cache/Artifacts | Copy `.jks`, `.p12` hoặc `.p8` vào artifact/cache. | Allowlist outputs, scan artifacts, không cache signing directories. |
| Persistent runner | File signing còn trong workspace, runner process/memory. | Prefer clean ephemeral runner, restricted self-hosted runners. |
| Job logs | In raw CLI args, env, stack trace/interceptor. | Avoid printing; masks là defense in depth. |
| Build metadata | Secret đưa vào `BuildConfig`, `Info.plist`, resource bundle. | Client public config riêng, không embed secret. |
| Secret store access | Every repo/environment có cùng admin key. | Separate identities by app/env/role, approvals, short-lived tokens. |
| Artifact substitution | Test AAB khác AAB được ký/upload. | Hash/manifest/attest signed exact artifact, no rebuild after approval. |
| Compromised workstation | Developer export signing key vào máy cá nhân. | Dedicated secure key custody, RBAC và recovery. |

### 3.3. Pull request không được tự cấp quyền

PR author có thể điều khiển file build scripts, Gradle init scripts, shell commands và dependencies. Đặc biệt tránh pattern privileged `pull_request_target`/`workflow_run` rồi checkout & execute untrusted PR code với repository secrets/write token. Dùng event `pull_request` cho kiểm thử không secret; release job chỉ chạy trên trusted ref sau protection/approval. Workflows cũng phải tránh **script injection** từ PR title, branch name, issue fields đưa thẳng vào shell.

### 3.4. Threat model còn gồm supply chain của các action

CI action/container/plugin có thể nhận env secrets khi chạy trong release job. Đặt quyền tối thiểu cho `GITHUB_TOKEN`, pin chính xác **commit SHA** cho third-party actions, kiểm cập nhật version/digest và quản lý trusted reusable workflows. Một tag `@v4` là nhãn dễ đọc nhưng có thể dịch chuyển; tag signing/protection thay đổi theo provider.

## 4. Xây một danh mục secret có owner và quyền sử dụng

### 4.1. Secret inventory mẫu

| Asset | Owner/custodian | Môi trường | Ai được dùng? | Rotation/recovery |
|---|---|---|---|---|
| Android upload JKS + passwords | Mobile release/security | prod-signing | Android release job được phê duyệt | Backup ngoại tuyến được kiểm soát; Play upload-key reset khi cần. |
| Google Play publishing credential | Release automation | prod-publish | Job upload sau verify | Revoke/rotate identity, giới hạn Play Console API permission. |
| Apple Distribution P12/password | Apple developer/release admin | prod-signing | Mac signing job | Renew/reissue; kiểm profiles và entitlements. |
| App Store provisioning profile | Apple team | prod-signing | iOS export job | Regenerate khi cert/profile/entitlement đổi. |
| ASC API .p8, Issuer ID, Key ID | App Store Connect admin | prod-publish | App Store Connect upload/management | Revoke API key, tạo key mới theo role. |
| Test backend API key | Test backend admin | staging | PR/test hoặc staging theo scope | Không cho production permission. |
| Production backend server secret | Backend service admin | server only | **Không cấp cho mobile CI** nếu không cần | Independent lifecycle. |
| Crash analytics upload token | Observability admin | per-env | Chỉ bước upload symbols nếu cần | Limited project permissions, rotate. |

Không ghi **giá trị** của những secret vào inventory; ghi ID, owner, purpose, scope, last rotation date và recovery playbook location được bảo vệ. Certificate fingerprint là metadata audit có thể ghi, nhưng không kèm keystore/private key.

### 4.2. Tránh một credential “siêu quyền” cho tất cả

Key để gửi build lên TestFlight không nên có quyền xóa app users nếu không cần. Key production upload khác staging analytics. Credentials nên có account/environment separation, subject/role constraints và expiry; reviewer quyền release không tự là người sở hữu bản sao private key.

### 4.3. Phân loại quản lý

**Secret dài hạn:** P12/JKS/.p8 khi cần → lưu secret manager/managed signing service, kiểm expiry, hạn chế download và xoay vòng. **Short-lived:** OIDC federation token hoặc cloud access token minted at runtime → ưu tiên nếu target service hỗ trợ. **Public metadata:** cert fingerprint, Team ID, bundle ID, alias có thể là cấu hình không secret, nhưng vẫn phải tránh log những field tạo nguy cơ nhận diện nhạy cảm trong tổ chức.

### 4.4. Đầu vào CI tối thiểu

Release workflow thường cần *ít nhất*:

~~~text
Release identity:
  signedTagOrApprovedCommit
  expectedAppId / bundleId
  expectedReleaseVersion / buildNumber
  environment: production
  signingIdentityFingerprint / TeamID

Protected credential handles (not values):
  android_upload_keystore_ref
  android_upload_password_ref
  ios_distribution_identity_ref
  ios_profile_ref
  appstore_api_key_ref
  googleplay_publish_role_ref
~~~

Tất cả các references phải được resolve chỉ trong privileged environment; không copy secret handles vào PR job khi người sửa PR có thể dùng nó để yêu cầu quyền theo cách khác.

## 5. Secret manager, OIDC và quyền tạm thời

### 5.1. Secret store không phải “password trong YAML”

Các hệ thống như GitHub Actions Secrets/Environments, GitLab protected/hidden variables, Azure Key Vault, Google Secret Manager, AWS Secrets Manager hoặc Vault có thể giúp **lưu trữ**, **RBAC**, **audit** và **rotation**. Tuy nhiên khi job được cấp secret để chạy, mã trong job vẫn có khả năng đọc secret. Bảo mật phụ thuộc **ai có thể sửa code của job, workflow/ref và policy cấp quyền**, không chỉ việc secret có mã hóa khi nằm yên trong vault.

~~~text
Source / PR:  no production signing secrets
Protected release approval:
  check source ref + workflow identity
  check environments, reviewers, scopes, branch policy
  fetch signing material for one job
  use in isolated runner
  destroy local temp material
  upload only allowlisted output
~~~

### 5.2. OIDC federation khi dịch vụ đích hỗ trợ

OpenID Connect cho phép CI tạo identity token có claims của job/workflow, sau đó đổi lấy **credential ngắn hạn** từ cloud provider. Thay vì lưu service-account JSON key dài hạn trong CI, thiết lập trust policy theo **repository, ref/tag, environment, workflow identity, audience** khi provider hỗ trợ.

~~~mermaid
sequenceDiagram
  participant CI as Trusted CI job
  participant IDP as CI OIDC issuer
  participant CLOUD as Cloud STS / Workload Identity
  participant VAULT as Secret service
  CI->>IDP: Request job OIDC identity token
  IDP-->>CI: Signed JWT (short-lived, scoped claims)
  CI->>CLOUD: Exchange JWT for scoped access
  CLOUD->>CLOUD: Verify issuer, audience, subject, repo/ref/env
  CLOUD-->>CI: Short-lived access token
  CI->>VAULT: Fetch authorized signing material/metadata
  VAULT-->>CI: Only requested secret for approved release
~~~

**Quan trọng:** OIDC vào cloud secret manager **không** có nghĩa Google Play Developer API hay App Store Connect tự hỗ trợ **chính loại** federation này. Có thể dùng cloud workload identity để truy cập vault chứa JKS/P12/ASC .p8; bước publish tới store vẫn có thể cần store-specific authorization. Phải xác minh provider API thực tế.

### 5.3. Trust policy không chỉ kiểm “token ký đúng”

Nếu cloud role tin mọi token phát hành từ một tổ chức hoặc repo, PR job có thể xin token và nhận quyền vượt mong muốn. Điều kiện phải ràng buộc theo source/ref **đã được bảo vệ**, environment có approval, workflow/reusable-workflow identity, audience được mong đợi và ít quyền. Chỉ thêm `id-token: write` trong workflow **không tự cấp** quyền cloud; còn cần provider-side trust policy.

### 5.4. Access scope và lifetime

| Dịch vụ | Identity thích hợp | Kiểm tra |
|---|---|---|
| Cloud artifact registry | OIDC → short-lived cloud role. | Chỉ push image/artifact vào package mục tiêu. |
| Secret vault chứa upload JKS | OIDC → secret read của **một** app/env. | Không list/read mọi production secrets. |
| Google Play publishing | Supported integration/service identity có quyền app/track. | Không tự cho quyền owner mọi ứng dụng. |
| App Store Connect | API key .p8 và role phù hợp, JWT được tạo ngắn hạn. | Key ID/Issuer ID/role/API scope đúng; key không log. |
| Firebase/Crash symbol upload | Scoped service identity hoặc token hạn quyền. | Không có quyền deploy prod nếu chỉ upload symbols. |

### 5.5. Base64 không là mật mã bảo vệ

Secret manager đôi khi lưu **base64 của binary keystore** để truyền qua env var. Base64 chỉ biến bytes thành text; ai đọc được giá trị base64 thì có keystore bytes. Password riêng có thể bảo vệ một lớp của JKS/P12 nhưng **không** biến file này thành artifact công khai. Không in base64 để debug, không lưu trong `.env` được commit.

### 5.6. Secret masking có giới hạn

CI có thể che exact secret values trong logs, nhưng không bảo đảm che bản bị biến đổi: base64, substring, URL-encoded, shell escaped, file nội dung, stack/Gradle output hoặc secret dẫn xuất. **Cách an toàn nhất là không log secret**. Không bật shell tracing `set -x` trong privileged steps, không chạy `env`/`printenv`/`security dump-keychain` thiếu filters, không dùng `tee` trên credential output.

## 6. Tách pipeline thành PR, staging, release và publish

### 6.1. Ma trận quyền theo phase

| Phase | Trigger | Secret được phép | Output |
|---|---|---|---|
| PR validation | `pull_request`/untrusted code | **Không có release signing/store secrets**. | Lint, unit tests, debug APK/simulator build. |
| Protected main build | Reviewed, protected branch | Chỉ test/dependency registry scoped. | Unsigned hoặc debug/test-signed artifacts không publish. |
| Staging/beta release | Approved staging ref | **Staging** signing/publishing rights. | Internal/testing track, TestFlight theo policy. |
| Production signing | Protected release ref + approval | Prod signing identity trong isolated runner. | Verified signed AAB/IPA, provenance/manifest. |
| Production publishing | Artifact verified + approval/rollout policy | Store publishing API identity. | Store upload/staged rollout và audit metadata. |

Hai jobs prod signing và publishing có thể tách biệt: signing job chỉ được lấy private key, publisher chỉ được dùng store API token và **artifact đã xác minh**. Tách jobs giới hạn blast radius, nhưng artifacts truyền giữa jobs cũng phải có integrity/provenance controls, không dùng artifact untrusted từ PR.

### 6.2. Hình dung phê duyệt

~~~mermaid
flowchart TD
  START[Push / PR] --> CHECK[PR lint and tests - no release credentials]
  CHECK --> MERGE{Review and protected merge?}
  MERGE -->|No| STOP[Stop]
  MERGE -->|Yes| TAG[Approved release tag/immutable commit]
  TAG --> GATE{Environment reviewers/policy pass?}
  GATE -->|No| STOP
  GATE -->|Yes| SIGN[Ephemeral signing job]
  SIGN --> VERIFY[Verify signature, app ID, entitlements, hash]
  VERIFY --> APPROVE{Publish approval?}
  APPROVE -->|No| STORE[Keep signed artifact in restricted store]
  APPROVE -->|Yes| PUB[Upload to permitted store track]
  PUB --> MONITOR[Audit, staged rollout, monitor crash/ANR]
~~~

**Tag tự tạo** không nhất thiết tin cậy. Cần protected tag/ruleset, quyền tạo release, review commit/workflow và release environment approvals. Nếu PR có thể sửa workflow rồi chạy nó trong một job privileged trên main do thiếu protection, secret store dù rất mạnh vẫn bị khai thác.

### 6.3. Quyền workflow token

CI workflow có `GITHUB_TOKEN` hoặc tương đương dùng gọi repo APIs. Đặt mặc định **read-only** (hoặc permissions tối thiểu) rồi nâng **theo từng job** khi phải tạo release/tag/comment. Publish AAB không cần `contents: write` chỉ để đọc source. OIDC trên GitHub dùng `id-token: write` cho job thật sự cần identity token; không cấp cho PR jobs như một thói quen.

### 6.4. Không chuyển secret qua cache/artifacts

Một job ký được quyền tải secret, nhưng artifact upload phải là output allowlisted như signed AAB/IPA, mapping/symbols đã lọc privacy, manifest/digest và test reports. **Không** upload `$RUNNER_TEMP`, entire working directory, `~/.gradle` hoặc `~/Library/Keychains` để “đỡ quên file”. Cache build dependencies thường có thể chứa scripts, thông tin registry và không phù hợp làm nơi giữ credentials.

### 6.5. Self-hosted vs hosted runners

Ephemeral hosted runner thường giảm persistence risk so với máy dùng chung, nhưng không miễn khỏi malicious code chạy trong chính job. Persistent self-hosted runner cần threat model nghiêm: network segmentation, disk encryption, just-in-time provisioning, không chạy fork PR trên máy có quyền production, cleanup toàn bộ credentials và auditing. macOS signing runners còn có Keychain/system tools và Xcode provisioning caches, phải cấu hình riêng.

## 7. GitHub Actions mẫu: PR chỉ kiểm thử, không được ký bản phát hành

Ví dụ dưới dùng **workflow test không có bất kỳ signing secret**. Cấu hình branch protection, dependency pinning và Gradle toolchain cần được dự án xác định; version actions bằng SHA commit được kiểm review khi đưa vào production.

~~~yaml
name: Android PR checks
on:
  pull_request:

permissions:
  contents: read

jobs:
  android-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - name: Checkout review code
        uses: actions/checkout@v4 # Template: pin reviewed commit SHA in production.

      - name: Set up Java
        uses: actions/setup-java@v4 # Pin reviewed commit SHA in production.
        with:
          distribution: temurin
          java-version: '17' # Match actual AGP/toolchain requirements.
          cache: gradle

      - name: Verify Gradle wrapper and run unit tests
        run: |
          ./gradlew --no-daemon --stacktrace testDebugUnitTest
~~~

Mẫu này **không chạy signing release**, không dùng `ANDROID_UPLOAD_JKS`, không có store credential. `--stacktrace` trong CI PR có thể in context lỗi và output dependency, nên production vẫn cần log hygiene (không có secret). Nếu repository có `gradlew`, phải cấp executable bit; dependency repositories cần guard trước dependency-substitution attacks. `actions/checkout@v4`/`setup-java@v4` chỉ là **ký hiệu dễ đọc của ví dụ**; khi dùng thật pin SHA đã audit, kiểm version hỗ trợ của actions và Java/AGP/Gradle.

### 7.1. Không dùng PR secrets dù muốn screenshot test

UI tests cần backend login có thể dùng **synthetic test account** với quyền rất hẹp trên sandbox, hoặc mock server; không cấp signing/publishing production credentials. Nếu CI platform có chính sách secrets không cấp cho fork PR, **đừng обход** bằng `pull_request_target` rồi checkout code PR. Tách job privileged chỉ xử lý metadata untrusted như dữ liệu (không execute).

### 7.2. Không nhúng PR title trực tiếp vào shell

Anti-pattern (giải thích, không dùng):

~~~yaml
# DANGEROUS: untrusted PR title interpolated into shell source.
# - run: echo "${{ github.event.pull_request.title }}"
~~~

PR title có thể chứa shell metacharacters. Cách an toàn hơn là truyền untrusted value qua env variable và quote lúc dùng; tốt nhất tránh shell interpretation với external JSON APIs, validate whitelist/length. CI inputs như branch name, issue body, commit message đều là dữ liệu không tin cậy.

### 7.3. Test output và caches

JUnit reports/coverage không chứa token; nếu test app gửi request giả, dùng fake responses/fixture. Gradle cache chỉ cache dependencies/build metadata theo GitHub docs, không cache `.jks`/`.p12`/`local.properties` có secrets. PR artifact phải được gắn trạng thái **untrusted build** và không tái sử dụng nguyên xi làm input cho privileged release khi không có provenance kiểm chứng.

## 8. Release job: chỉ bật secret sau khi provenance được chấp thuận

### 8.1. GitHub Actions skeleton (không có credential values)

~~~yaml
name: Release gate (illustration)
on:
  workflow_dispatch:
    inputs:
      approved_ref:
        description: "Protected release tag or reviewed commit"
        required: true
        type: string

permissions:
  contents: read

jobs:
  release:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: production-signing
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4 # Pin SHA in real workflow.
        with:
          persist-credentials: false

      - name: Validate approved release identity
        run: |
          echo "Release gate reached (fixture only)"
          # Production: verify protected ref/commit SHA, approvals,
          # source provenance and target app ID BEFORE any secret use.
~~~

**Cảnh báo quan trọng:** skeleton chỉ **minh họa gates**, không lấy input `approved_ref` để checkout, không giải mã secret hoặc upload artifact. `if: github.ref == main` + `environment` **không đủ** làm production release policy; cần verify đúng commit/tag được phê duyệt, branch protection, policy quản lý người sửa workflow và action pinning. Tự checkout untrusted `approved_ref` từ input mà không kiểm sẽ phá gate.

### 8.2. Secret injection ở phạm vi job/step

Secret nên đi vào **đúng step cần** qua env/file handle, không gắn vào workflow-level `env` (khiến mọi steps có nó). Nếu secret store trả file bytes, tạo dưới runner temp/private permissions, giới hạn lifetime và cleanup. Không truyền file đó tới job PR/test, không đính kèm vào Gradle build scan hoặc Xcode build log.

### 8.3. Approval không làm code thành an toàn nếu reviewer không thấy workflow diff

Một developer có quyền push vào protected branch có thể thay workflow theo cách làm lộ secret. Require review cho cả build scripts, dependencies, reusable workflows, actions SHA, scripts ký, **CODEOWNERS** cho thư mục CI và branch/tag/environment rules. Quyền approve release phải phân tách khỏi quyền thay đổi chính sách/secret nếu tổ chức cần kiểm soát hai người.

### 8.4. Secret rotation phải gắn bản phát hành

Khi secret P12/JKS được đổi, bản release mới phải mang fingerprint/cert identity đã dự kiến. CI nên **fail closed** nếu fingerprint không match config được review. Không tự fallback sang debug signing key chỉ để build xanh và không tự promote artifact ký bằng staging identity lên production.

## 9. Android signing: app signing key, upload key và public certificates

### 9.1. Phân biệt hai danh tính trong Google Play

Khi dùng **Play App Signing** (bắt buộc cho phần lớn ứng dụng mới phân phối Google Play theo chính sách hiện hành):

1. Nhóm giữ **upload private key** trong một `.jks` hoặc keystore hợp lệ; CI dùng nó ký **AAB** trước khi tải lên Google Play.
2. Google Play xác minh upload identity.
3. Google Play dùng **app signing key** do dịch vụ quản lý để ký APKs phân phối cho thiết bị.

Do đó **certificate của upload key** và **certificate của app signing key** có thể khác nhau. Nếu một nhà cung cấp API cần fingerprint của APK thực cài trên thiết bị từ Play, phải đăng ký **app signing certificate fingerprint** thích hợp, không tự lấy fingerprint upload key rồi đoán là giống.

~~~mermaid
sequenceDiagram
    participant CI as Trusted Android CI
    participant KEY as Upload JKS (secret)
    participant PLAY as Google Play App Signing
    participant PHONE as User device
    CI->>KEY: Use upload private key in protected runner
    KEY-->>CI: Sign release AAB
    CI->>PLAY: Submit signed AAB with publish credentials
    PLAY->>PLAY: Verify upload certificate
    PLAY->>PLAY: Generate and sign installable APKs with app signing key
    PLAY-->>PHONE: APKs signed for device installation/update
~~~

Không gọi tất cả các file `.jks` là “khóa Google Play” mà không phân biệt ai sở hữu app-signing identity và ai sở hữu upload identity. Nếu phân phối APK qua store khác hoặc side-load, chính sách ký/update key có thể khác và có thể cần nhóm giữ app signing key, với rủi ro mất key cao hơn.

### 9.2. Không được đưa keystore vào VCS

~~~text
# Names are examples; .gitignore is NOT proof a key was never committed.
*.jks
*.keystore
*.p12
*.p8
signing.properties

Environment-specific protected secret refs:
  ANDROID_UPLOAD_JKS_B64
  ANDROID_UPLOAD_STORE_PASSWORD
  ANDROID_UPLOAD_KEY_PASSWORD
  ANDROID_UPLOAD_KEY_ALIAS
~~~

Một file đã từng được commit trước khi được thêm vào `.gitignore` **vẫn tồn tại trong Git history**, PR diffs, forks và clones. Phát hiện private key thật bị commit → coi là potential compromise, revoke/rotate theo cơ chế platform, không chỉ xóa commit hiện tại.

### 9.3. Alias, password và certificate

`keyAlias` chỉ chọn identity trong keystore, không mở file. `storePassword` mở keystore, `keyPassword` mở private key (có thể bằng hoặc khác store password tùy format). **Public cert SHA-256 fingerprint** là metadata dùng kiểm signing identity; lưu fingerprint ở release manifest cho auditor, không xuất keystore/private key ra artifact.

### 9.4. Không bỏ qua AAB signature để kiểm APK

Android App Bundle được ký để upload bằng signing identity; APK phân phối từ Play được ký lại theo **app signing key**. Kiểm `apksigner verify` áp dụng cho APK, còn AAB/JAR signing có công cụ/format verification khác (ví dụ `jarsigner -verify`). Đừng kiểm `app-release.aab` bằng cách chỉ chạy `apksigner verify` rồi kết luận hỏng signing. Kiểm Play Console signing/upload certificates của đúng app/release.

## 10. Kotlin Gradle DSL: tách cấu hình ký khỏi mã nguồn

### 10.1. Ví dụ `build.gradle.kts`

~~~kotlin
import java.io.File

android {
    signingConfigs {
        create("ciRelease") {
            val path = System.getenv("ANDROID_UPLOAD_JKS_PATH")
            val storePass = System.getenv("ANDROID_UPLOAD_STORE_PASSWORD")
            val keyAliasValue = System.getenv("ANDROID_UPLOAD_KEY_ALIAS")
            val keyPass = System.getenv("ANDROID_UPLOAD_KEY_PASSWORD")

            if (!path.isNullOrBlank()) {
                storeFile = File(path)
                storePassword = storePass
                keyAlias = keyAliasValue
                keyPassword = keyPass
            }
        }
    }
    buildTypes {
        getByName("release") {
            // Only enabled for a release build in a trusted CI context.
            signingConfig = signingConfigs.getByName("ciRelease")
            isMinifyEnabled = true
        }
    }
}
~~~

Đây là **đoạn minh họa** đặt bên trong module Android đã có plugin và cấu hình `android`; chưa phải script đầy đủ. Các tên environment variables phải được thiết lập trong privileged release job, **không ghi giá trị** trong Gradle files hay `local.properties` commit. Bản PR nếu chạy `testDebugUnitTest` thì không cần release credentials. Tuy nhiên Gradle/AGP có thể evaluate signing config ngay cả với debug tasks; production cần **conditional configuration/validation tại đúng release task** để vừa không fail PR vì secret vắng mặt vừa **không cho bundleRelease thành công với signing config rỗng**.

### 10.2. Fail closed khi thiếu credential

~~~kotlin
fun requireReleaseSigningEnv(): Map<String, String> {
    val names = listOf(
        "ANDROID_UPLOAD_JKS_PATH",
        "ANDROID_UPLOAD_STORE_PASSWORD",
        "ANDROID_UPLOAD_KEY_ALIAS",
        "ANDROID_UPLOAD_KEY_PASSWORD"
    )
    return names.associateWith { key ->
        System.getenv(key)?.takeIf(String::isNotBlank)
            ?: error("Missing release signing setting: $key")
    }
}
~~~

Hàm này là ví dụ **cách kiểm tại release-only entrypoint**, không được gọi vô điều kiện trên mọi Gradle configuration. Với Gradle configuration cache, Provider APIs và AGP versions khác nhau, phải kiểm cách đọc env không làm mất caching/secret isolation; không in map trả về trong Gradle logs. Trong pipeline thật, validation cũng cần kiểm file tồn tại, đúng alias/cert fingerprint và build type/variant.

### 10.3. Tránh password trên command line

Không truyền `-PstorePassword=real-secret` hoặc `keytool -storepass real-secret` trong log/process args. CLI arguments có thể hiện trong OS process listing và job debug logs. Ưu tiên protected step env/secret file/private stdin theo công cụ hỗ trợ, giảm scope runtime và không bật `set -x`. Với Gradle, secrets có thể vẫn hiện ở process environment của child processes, nên job phải thực thi **chỉ code đã tin cậy** và runner cô lập.

### 10.4. Keystore là vật liệu nhạy cảm dù có password

Không gửi JKS tới team chat, artifact store công khai, crash report hoặc support ticket. JKS mã hóa bằng password vẫn là credential asset; attacker có thể thử brute force password hoặc dùng nếu password cũng lộ. Cần security review key strength, offline recovery và quyền đọc vault/CI environment.

## 11. Android release runner: materialize keystore tạm và dọn sạch

### 11.1. Linux runner single-step skeleton

~~~bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

: "\${ANDROID_UPLOAD_JKS_B64:?missing JKS secret}"
: "\${ANDROID_UPLOAD_STORE_PASSWORD:?missing store pass}"
: "\${ANDROID_UPLOAD_KEY_PASSWORD:?missing key pass}"
: "\${ANDROID_UPLOAD_KEY_ALIAS:?missing alias}"

work_dir="$(mktemp -d)"
cleanup() {
  rm -f -- "$work_dir/upload.jks"
  rmdir -- "$work_dir" 2>/dev/null || true
}
trap cleanup EXIT HUP INT TERM

export ANDROID_UPLOAD_JKS_PATH="$work_dir/upload.jks"
printf '%s' "$ANDROID_UPLOAD_JKS_B64" | base64 --decode \
  > "$ANDROID_UPLOAD_JKS_PATH"
chmod 600 "$ANDROID_UPLOAD_JKS_PATH"

# The Gradle build must fail if the signing config is wrong/missing.
./gradlew --no-daemon :app:bundleRelease
~~~

Mẫu dùng **GNU/coreutils `base64 --decode`** trên Linux, không dùng trực tiếp cho macOS không kiểm option. **Không** đặt `set -x`; `set -euo pipefail` không phòng mọi lỗi file cleanup/child process. Một script bảo mật hơn có cơ chế revoke session/runner teardown, signal handling và cleanup even on cancellation/timeout do CI orchestrator, không dựa riêng vào `trap`. Materialize file tạm chỉ sau release approval, không chạy trên PR-controlled Gradle code.

### 11.2. Tránh sinh artifact từ workspace secret

Sau bundle task, chỉ upload `app/build/outputs/bundle/release/*.aab` cùng manifest/digest/allowed ProGuard mapping theo policy. Không upload `$work_dir`, global `.gradle`, runner temp, `signing.properties` hoặc `local.properties`. Nếu build script có quyền xem env và chạy từ untrusted commit, việc xóa JKS cuối job **không ngăn** mã độc đã đọc/copy JKS trong lúc job chạy; provenance gate là điều bắt buộc.

### 11.3. Kiểm signature và identity

Ví dụ công cụ phù hợp khi được cài:

~~~bash
# Signed Android App Bundle: verify JAR-style signature.
jarsigner -verify -strict -certs app/build/outputs/bundle/release/app-release.aab

# For an APK distributed outside or generated for verification:
apksigner verify --verbose --print-certs path/to/actual-release.apk
~~~

Không in password/private key qua công cụ verify. Kiểm **expected fingerprint** đã được phê duyệt và package/version. AAB output đã ký bằng upload cert **không** cho biết APK do Play phân phối sẽ có cùng cert; phải đối chiếu app signing certificate trong Play Console.

### 11.4. Test không thành công nếu Gradle dùng debug key

Nếu secret vắng mặt, release task phải **fail** với lỗi cấu hình không chứa giá trị secret. Không fallback sang `debug.keystore`, signingConfig debug, local default password hoặc ký mặc định. CI gate nên kiểm AAB signer identity cùng exact commit/artifact hash thay vì chỉ thấy `BUILD SUCCESSFUL`.

## 12. Google Play: quyền upload riêng với khóa ký

### 12.1. Hai lớp ủy quyền

Ký AAB bằng **upload private key** không tự cấp quyền dùng Google Play Developer API. Publish job cần auth tới API/Play Console với quyền phù hợp. Ngược lại một Google Play API credential có quyền upload không tự tạo đúng signature nếu artifact chưa được ký bằng registered upload identity. Hai controls bổ sung cho nhau.

### 12.2. Least privilege trên Play Console

Giới hạn identity theo app, release track và hành động cần thiết khi Play Console/service integration cho phép. Credentials service principal/Google Cloud có thể cần liên kết Play Console permissions; không mặc định một Cloud IAM role đủ quyền publish. Kiểm scope ở **cả** phía cloud credential và Play Console API settings. Phân quyền beta/internal với production nếu công cụ/provider hỗ trợ.

### 12.3. Upload key reset không phải app signing key reset

Khi **upload key** mất hoặc nghi lộ nhưng app dùng Play App Signing, có thể làm quy trình **request upload key reset** trong Play Console; Google Play tiếp tục dùng app signing key quản lý cho APK thiết bị. Nếu **app signing key** của app bị compromise hoặc cần upgrade, đó là quy trình **app signing key upgrade/rotation** riêng, với giới hạn theo phiên bản Android/store; không giả reset upload key tự giải quyết mọi nguy cơ.

### 12.4. Bản phát hành nhiều cửa hàng

Nếu app cung cấp APK ở Play, cửa hàng thứ hai và enterprise distribution, cần nghiên cứu **identity continuity** trên từng channel. Khi Google tạo riêng app signing key cho Play, app ngoài Play có thể dùng key khác → không tự update/replace qua kênh khác. Nếu muốn cùng signing key đa store, phải lên kế hoạch key custody ngay từ cấu hình Play App Signing; không tự tải private app signing key đã được Google giữ về khi không có cơ chế.

### 12.5. Cert fingerprint đúng kênh

Một API như OAuth/Maps có thể xác minh package + signing SHA-256/SHA-1 fingerprint theo yêu cầu provider. Build debug, locally signed release, upload AAB và Play-distributed APK có thể có cert fingerprints khác nhau. Ghi rõ mỗi identity và thiết bị thực cài lấy từ đâu; đừng thay release fingerprint để chữa 403 bằng cách đăng ký mọi debug cert lên production API một cách mù quáng.

## 13. iOS: chứng chỉ, private key, provisioning profile và entitlements

### 13.1. Các thành phần cần khớp

| Thành phần | Vai trò | Ai giữ/được dùng? |
|---|---|---|
| Apple Distribution certificate | Public certificate xác nhận signing identity theo Apple team. | Có thể chia sẻ metadata; không tự ký nếu thiếu private key. |
| Private key tương ứng (thường export cùng cert thành `.p12`) | Thực hiện chữ ký code trong Xcode export. | Chỉ trusted macOS signing job/managed service. |
| Provisioning profile (`.mobileprovision`) | Gắn App ID, Team, certificate, entitlements và distribution purpose. | Dùng đúng project/environment và không public vô cớ. |
| Bundle ID | Nhận diện app, ví dụ `com.example.fieldnotes`. | Public config, nhưng phải khớp profile/App Store record. |
| Team ID | Định danh Apple Developer Team. | Metadata audit/config. |
| Entitlements | Khả năng như push, App Groups, Keychain access groups. | Phải khớp capabilities/profile; không tự tăng quyền bằng plist. |
| App Store Connect API .p8 | Private key để ký JWT authorization cho API. | CI publish job, **không** thay code-signing private key. |

### 13.2. Development và distribution khác nhau

Development profiles/certificates có thể liên quan thiết bị đăng ký (khi manual signing). Distribution cho App Store Connect/TestFlight dùng distribution identity và đúng loại profile, không coi provisioning profile Ad Hoc/Development giống App Store. Nếu app có extension/widget/watch target, **mỗi target** có Bundle ID/entitlements/profile riêng tùy cách ký; không chỉ main app.

### 13.3. Chữ ký được xác minh theo chuỗi bundle

Với iOS, App Bundle chứa code signature và entitlements; provisioning profile liên hệ với identity/app services. CI cần kiểm `codesign` identity, Team/App ID, entitlements và archiving mode. Một file IPA được tạo không chứng minh App Store Connect sẽ chấp nhận nếu profile/certificate/capabilities không khớp hoặc key hết hạn.

### 13.4. Certificate và private key hết hạn/lộ thì sao?

Certificate có thời hạn; provisioning profile có thể hết hạn hoặc bị vô hiệu khi thay capability/certificate. Khi cần tạo certificate mới, private key cũ không tự ký với certificate mới. Một file `.cer` tải từ Developer Portal thường **không chứa private key**; chỉ import `.cer` vào macOS Keychain trên runner mới không tạo signing identity. Phải có private key đã được tạo/custodied đúng.

### 13.5. Automatic signing hay manual signing?

**Automatic signing**: Xcode có thể tạo/tải profiles khi CI đủ quyền developer/account và cấu hình phù hợp; tiện nhưng cần kiểm quyền tạo assets và drift. **Manual signing**: CI cung cấp đúng P12/profile để build/export có tính tái lập cao hơn, đổi lại quản lý asset/expiry phải chủ động. Chọn theo quy mô team, compliance và Xcode/platform versions, không xem manual signing luôn bảo mật hơn.

## 14. iOS trusted macOS runner: Keychain tạm, giới hạn lifetime

### 14.1. Tại sao runner macOS?

Build và codesign iOS theo công cụ Apple cần Xcode/toolchain trên macOS. Linux CI có thể chạy lint/service tests hoặc tạo metadata, nhưng không thể giả rằng nó có thể ký/export IPA bằng `xcodebuild` của Apple. Nếu hệ thống CI chính chạy Linux, dùng dedicated macOS runner hoặc Xcode Cloud/managed macOS service cho bước archive/sign.

### 14.2. Chuỗi xử lý an toàn

~~~mermaid
flowchart TD
  GATE[Protected release approval] --> MAC[Start isolated ephemeral macOS runner]
  MAC --> FETCH[Get protected P12, password and profile]
  FETCH --> KEYCHAIN[Create temporary non-default Keychain]
  KEYCHAIN --> IMPORT[Import P12 and grant codesign tool access]
  IMPORT --> INSTALL[Install matching provisioning profile]
  INSTALL --> ARCHIVE[xcodebuild archive]
  ARCHIVE --> EXPORT[xcodebuild exportArchive]
  EXPORT --> VERIFY[Verify code signature, TeamID, entitlements and IPA]
  VERIFY --> PUBLISH[Publish with separate ASC API identity]
  PUBLISH --> CLEAN[Always delete temporary Keychain/profile/files]
~~~

Không đưa P12/profile vào Git; không chạy code untrusted PR trong runner đã có signing identity. Một macOS runner persistent phải có cơ chế teardown/reimage phù hợp, vì `security delete-keychain` không xóa mọi dữ liệu từng nằm trong swap, filesystem snapshots hay process memory.

### 14.3. Import P12 vào Keychain

Công cụ `security create-keychain`, `security import`, `security set-keychain-settings`, `security unlock-keychain` và `security set-key-partition-list` có thể dùng trong automation. Nhưng nhiều tùy chọn CLI cần password trên command-line arguments, tạo nguy cơ hiển thị qua process listing/log nếu máy có process không tin cậy. Ưu tiên **managed signing integrations, vetted CI signing action/library hoặc secure automation API** theo toolchain và runner, tránh tự nối shell strings/echo mật khẩu; nếu buộc dùng CLI, phải dùng runner cô lập và kiểm cách tool ghi log/process args, đặt thời hạn Keychain ngắn, không để secret đi qua untrusted subprocess.

### 14.4. Pseudocode ký iOS

~~~text
trustedMacReleaseJob:
  assert protectedCommitAndApproval()
  keychain = createEphemeralCodeSigningKeychain()
  try:
    p12 = fetchScopedSecret(IOS_DISTRIBUTION_P12)
    passRef = fetchScopedSecret(IOS_P12_PASSWORD)
    profile = fetchScopedSecret(IOS_PROFILE)

    importSigningIdentity(keychain, p12, passRef)
    assert codeSigningIdentityFingerprint == APPROVED_FINGERPRINT
    installProvisioningProfile(profile, verifiedBundleID, verifiedTeamID)

    archive = xcodebuildArchive(releaseScheme, approvedCommit)
    ipa = exportArchive(archive, reviewedExportOptions)
    verifySignatureEntitlementsAndBundleID(ipa)
    publishBySeparateAuthorizedJob(ipa)
  finally:
    revokeAnyTemporaryToken()
    removeProvisioningProfileAndTemporaryKeychain()
    deleteProtectedTempFiles()
    destroyEphemeralRunner()
~~~

Đây là **pseudocode an toàn về nguyên lý**, không phải script đã chạy. Khi dùng `fastlane match` hoặc Xcode Cloud, có thể không cần tự viết mọi bước; nhưng vẫn phải kiểm mã nguồn được tin, nơi private key nằm, roles và logs.

### 14.5. Không đặt Keychain password trực tiếp trong YAML

Một sample CI chứa `security create-keychain -p "MyPassword123" ...` là lỗi nghiêm trọng: commit/log dễ lộ secret. Dùng secret store chỉ trong job ký và **không** hardcode private key/P12 password trong `ExportOptions.plist`. Provisioning profile nhiều trường có thể xem công khai trong nội bộ, nhưng không upload toàn bộ device UDIDs/team metadata ra PR logs.

## 15. Xcode archive và export: chữ ký phải được kiểm lại

### 15.1. Các lệnh build mức ý tưởng

~~~bash
# Illustrative Xcode invocation after CI has provisioned signing safely.
xcodebuild \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath "$RUNNER_TEMP/FieldNotes.xcarchive" \
  archive

xcodebuild \
  -exportArchive \
  -archivePath "$RUNNER_TEMP/FieldNotes.xcarchive" \
  -exportPath "$RUNNER_TEMP/ipa-export" \
  -exportOptionsPlist "$RUNNER_TEMP/reviewed-ExportOptions.plist"
~~~

`RUNNER_TEMP` chỉ là **CI runner scratch directory**, không tự bảo đảm bảo mật khi host persistent. `ExportOptions.plist` cần được generate/review dựa trên Xcode đang dùng, đúng distribution method, signing style/team/profile mapping; tùy Xcode version các value/key như `method` có thể đổi. Kiểm `xcodebuild -help` trên toolchain mục tiêu và tài liệu Apple trước khi copy config. Mẫu không cung cấp signing assets, không xác nhận archive/export đã chạy.

### 15.2. Kiểm trực tiếp app đã ký

~~~bash
# Inspect signature metadata on the exported/archive app bundle.
codesign --display --verbose=4 "path/to/FieldNotes.app"

# Validate signature; nested extensions may need separate checks.
codesign --verify --strict --verbose=2 "path/to/FieldNotes.app"

# Read entitlements for audit; do not dump secrets or profile IDs broadly.
codesign -d --entitlements :- "path/to/FieldNotes.app"

# Hash final IPA for release manifest/provenance.
shasum -a 256 "path/to/FieldNotes.ipa"
~~~

Những lệnh này dùng **đường dẫn giả**; chưa kiểm iOS target thực tế. Cần kiểm app extensions/embedded frameworks/signing identities, not just top-level app. `codesign -d --entitlements :-` hiển thị entitlements, không mặc định toàn bộ profile contents được public hóa. Chính sách xác minh có thể cần distribution metadata và App Store Connect processing status.

### 15.3. Fastlane `match` và quản lý chứng chỉ chia sẻ

`fastlane match` có thể đồng bộ certificates/profiles đã mã hóa qua Git/cloud storage có kiểm soát, giúp nhiều developers/CI sử dụng cùng signing assets. Nhưng nếu password giải mã hoặc quyền đọc repository của match quá rộng, attackers vẫn lấy được P12. Cần private repo/vault, encrypted storage, role scoping, rotation và hạn chế job untrusted. Không coi “cert đã encrypted trong repo” là giải pháp nếu workflow PR cũng có `MATCH_PASSWORD`.

### 15.4. Xcode Cloud/managed signing

Một managed CI có signing integration do provider vận hành có thể giảm số lần team phải materialize private key thủ công, nhưng phải kiểm những certificate/profile nó quản lý, team access, branches/approvals, retention và artifact access. Việc chuyển sang managed signing **không** chuyển quyền phê duyệt release khỏi tổ chức; vẫn phải có provenance và review.

### 15.5. Debuggable/entitlements không thể tùy tiện “mượn”

Release build không được bỏ kiểm profile bằng cách gắn wildcards hay entitlement không được Apple cấp. App Groups, push, Keychain access groups, associated domains và extensions có thể khiến profile mismatch; cần cập nhật capabilities ở portal/target, regenerate profile, không tắt hết entitlements để build xanh.

## 16. App Store Connect API key khác Apple code-signing key

### 16.1. Hai tác vụ được ủy quyền độc lập

- **Code signing:** Apple Distribution identity (private key + certificate, thường dưới dạng P12) kết hợp provisioning profile để ký/export code.
- **App Store Connect API:** Private key `.p8` ký JWT gửi API để upload/management theo role, với **Key ID** và **Issuer ID** khi áp dụng.

Một file `AuthKey_XXXXXXXX.p8` của App Store Connect không thể thay `Apple Distribution.p12` để chạy `codesign`. Ngược lại có P12 không tự mở quyền TestFlight/App Store Connect; cần đúng API authorization và app/team roles.

### 16.2. Team key vs individual API key

Apple phân biệt **team API key** có scope theo role, ảnh hưởng nhiều apps trên team, với **individual API key** gắn quyền của user và có giới hạn endpoint/scope. Không cấp team Admin key nếu chỉ cần upload một app; kiểm capability của từng loại key theo tài liệu Apple. Các key không thể tải lại private half sau khi đã download một lần; cần bảo quản, revoke/tạo mới khi bị mất hoặc nghi lộ.

### 16.3. JWT không là mật khẩu được commit

CI nên tạo JWT ngắn hạn từ API private key theo Apple JWT rules, sử dụng chỉ trong bước publish/API call, tránh in JWT hoặc p8 vào logs. Token expiry/clock skew có thể gây 401; không giải quyết bằng cách tăng lifetime vô hạn hoặc ghi JWT vào app bundle. Key ID/Issuer ID có thể dùng làm config metadata nhưng cần tránh ghép chúng với private key trong artifacts.

### 16.4. APNs .p8 là loại key khác

APNs provider authentication key có thể cũng là file `.p8`, nhưng **không** phải App Store Connect API key hay iOS code-signing key. Phân loại theo **service, Team/Key ID, role, nơi sử dụng (backend push service)**; thông thường APNs key nằm trên server gửi push, không cần đưa vào CI ký IPA. Một workflow cần APNs p8 để ký bản phát hành là dấu hiệu kiểm tra lại ranh giới.

### 16.5. Certificate hết hạn khác API credential hết hạn

Apple Distribution certificate/profile có expiry và có thể bị revoked; ASC .p8 API key thường quản lý bằng revoke/rotation policy riêng, JWT được tạo có thời hạn ngắn. Đừng “rotate mọi thứ” khi một profile hết hạn nếu private key signing vẫn hợp lệ; cần chẩn đoán đúng asset.

## 17. Quy trình cấp phát, xoay vòng, thu hồi và khôi phục

### 17.1. Bốn sự kiện không giống nhau

| Sự kiện | Ví dụ | Hành động |
|---|---|---|
| **Planned rotation** | API credential sắp hết hạn/đổi nhà cung cấp. | Tạo identity mới, test, cutover, revoke cũ theo thứ tự an toàn. |
| **Expiration** | Apple provisioning profile hết hạn. | Regenerate profile/cert phù hợp, cập nhật config, xác minh entitlements. |
| **Loss** | Không còn bản sao upload JKS. | Nếu dùng Play App Signing: làm upload-key reset; nếu tự quản lý app signing key, phải đánh giá khả năng update. |
| **Compromise** | JKS/P12/.p8 bị commit/in log/vendor. | Chặn truy cập, revoke/rotate asset, điều tra lịch sử sử dụng, kiểm releases đã phát hành. |

Không chỉ thêm secret mới vào vault; phải loại **quyền của secret cũ** ở provider, kiểm runner caches, audit logs và documentation. Một credential mất **không đồng nghĩa** đã bị lộ, nhưng phải đánh giá evidence và xử lý theo rủi ro.

### 17.2. Quy trình rotation an toàn

~~~mermaid
flowchart TD
  TRIGGER[Scheduled expiry / suspected compromise] --> INVENTORY[Identify asset, apps, roles, deployments]
  INVENTORY --> NEW[Create new identity with least privilege]
  NEW --> STAGE[Test on authorized staging/sandbox]
  STAGE --> VERIFY{Signing/publish tests pass?}
  VERIFY -->|No| FIX[Investigate without logging secrets]
  FIX --> STAGE
  VERIFY -->|Yes| CUTOVER[Update protected CI secret reference]
  CUTOVER --> AUDIT[Verify exact signed artifact / upload track]
  AUDIT --> REVOKE[Revoke old identity per safe sequence]
  REVOKE --> CLEAN[Clean old runner copies, access and documentation]
~~~

Trong **nghi lộ secret nghiêm trọng**, không trì hoãn revoke chỉ vì staging chưa xanh nếu secret đang bị lạm dụng; incident commander đánh giá containment và nguy cơ gián đoạn release. Ngược lại, revoke một certificate phục vụ nhiều apps mà không lập bản đồ dependency có thể khiến nhiều pipeline dừng cùng lúc.

### 17.3. Android upload key reset

Khi Google Play quản lý app signing key, reset **upload certificate/key** được Play Console hỗ trợ qua quy trình phù hợp; update pipeline chỉ sau khi identity mới được đăng ký/chấp nhận. Nếu pipeline chưa có key mới được xác thực mà cứ thử ký AAB bằng key đó, Play có thể reject. Quy trình reset này **không đổi** certificate ký APK do Google Play quản lý như một hành động mặc định.

### 17.4. iOS distribution cert revoke là thay đổi nhiều đối tượng

Một Distribution certificate có thể được dùng cho nhiều apps/profiles. Khi revoke/expire, phải tạo identity và regenerate profiles liên quan, import private key/cert mới, kiểm Xcode schemes/extensions và export. Không sửa profile XML trực tiếp hoặc bỏ entitlement để né certificate mismatch; profile là dữ liệu có chữ ký của Apple.

### 17.5. ASC .p8 revoke

App Store Connect API key bị lộ cần revoke trong App Store Connect, tạo key mới nếu cần, cập nhật secret manager và kiểm mọi workflows còn dùng Key ID cũ. Một key team có quyền nhiều apps có **blast radius lớn hơn** key per-user/limited role; audit API actions đã diễn ra dưới key đó. Không log key/JWT khi xác minh migration.

### 17.6. Không “copy lại” private key từ runner đã bị mất

Một private key được thiết kế nonexportable/HSM-backed có thể **không** xuất lại được. Phải chuẩn bị backup/recovery policy được phép trước sự cố, không giữ lâu vô hạn bản raw key trên developer laptop vì lo mất. Nếu signing key thực sự không thể phục hồi và kênh phân phối không hỗ trợ key change, có thể gây mất khả năng update app hiện có; đưa rủi ro này vào business continuity plan.

## 18. Hạn dùng và theo dõi trước khi build hỏng

### 18.1. Những thứ cần theo dõi

- **Apple certificate expiration** theo fingerprint, team và các apps sử dụng.
- **Provisioning profile expiration** cho app + extension + distribution method.
- **ASC API key access/revocation status** và policy rotation nội bộ, JWT lifetime riêng.
- **Android upload/app signing certificate validity**, Play Console key identity/status.
- **Cloud access/secret manager IAM**, disabled identities, secret version lifecycle.
- **CI action/toolchain compatibility** với Xcode/AGP/Gradle/JDK versions được pin.

Không hiển thị password/private key trong dashboard theo dõi; chỉ dùng public metadata/asset IDs. Check expiry từ certificate/profile metadata không đòi hỏi mở private key content.

### 18.2. Thời gian giả

Giả định provisioning profile `IOS_PROFILE` hết hạn **sau 28 ngày**. Chính sách nội bộ yêu cầu cảnh báo ở **30 ngày** và kiểm tra mỗi sáng:

~~~text
daysRemaining = expiryDate - today (calendar-aware)
if daysRemaining <= 30:
    alert release owner
if expired:
    block signing; regenerate trusted profile
~~~

Đây là **số liệu fixture**, không phải thời hạn mặc định Apple. Với certificate validity tính theo X.509 timestamps, cần dùng timezone-aware library, tránh chỉ trừ chuỗi ngày và lỗi do UTC/local offsets. Alert phải hướng tới owner cùng runbook, không upload P12 sang monitoring service.

### 18.3. Smoke-test trước production

Trước khi certificate cũ hết hạn, tạo build ký bằng identity mới trong môi trường được phép, kiểm expected fingerprint/Team/App ID/entitlements, upload thử vào TestFlight/internal track nếu quy trình cho phép, rồi mới chuyển production. Không tuyên bố rotation hoàn tất chỉ vì secret reference trong CI đã đổi.

### 18.4. Release freeze và khôi phục

Nếu phát hiện signing identity không rõ nguồn, **block release** thay vì tái sử dụng credential trên máy cá nhân. Điều tra bằng public cert metadata, audit vault access, CI run provenance và store release history. Sau containment, phát hành build mới theo track/approval đúng.

## 19. Bảo vệ build cache, artifacts và debug symbols

### 19.1. Cache không phải kho secret

Cache Gradle, SwiftPM, CocoaPods, npm, Ruby gems, build intermediates có thể mang dependency scripts và compiled outputs. Không cache Keychain, `.jks`, `.p12`, `.p8`, token files, `fastlane/.env` hoặc private `~/.config` với credentials. Khi CI provider dùng shared cache giữa trusted/untrusted runs, có thể xảy ra **cache poisoning**: PR đặt file/scripts ảnh hưởng release job. Tách cache namespaces, trust levels và verify dependencies; release có thể phải build từ clean cache khi risk cao.

### 19.2. Artifacts được xem là dữ liệu không tin cậy khi đến từ job PR

Một PR có thể upload artifact tên `release.aab`, nhưng tên file không chứng minh nó là output của trusted release workflow. Job production không được tải artifact từ workflow PR rồi ký/phát hành trừ khi có cơ chế **provenance và trust policy riêng**, xác minh identity của workflow/commit/digest và không execute untrusted content. Rebuild ở trusted ref hoặc promote **exact approved artifact** theo release model đã được thiết kế.

### 19.3. Build symbols không phải private key nhưng vẫn có dữ liệu nhạy cảm

Android R8 mapping files, iOS dSYM có thể chứa class/function names, paths/metadata hữu ích cho chẩn đoán. Chúng không thay signing private key, nhưng cần restricted storage/retention và không tự đăng vào public PR artifacts nếu policy không cho phép. App Store Connect upload symbols/crash vendor API có credential **riêng**, không tái dùng P12 signing.

### 19.4. Tạo release manifest

~~~yaml
releaseId: REL-42
sourceCommit: "<reviewed-commit-sha>"
buildWorkflow: "mobile-prod-sign"
android:
  applicationId: com.example.fieldnotes
  artifactFile: app-release.aab
  sha256: "<digest-of-artifact>"
  uploadCertificateFingerprint: "<public-sha256-fingerprint>"
ios:
  bundleId: com.example.fieldnotes
  artifactFile: FieldNotes.ipa
  sha256: "<digest-of-artifact>"
  distributionTeamId: "<team-id>"
  signingCertificateFingerprint: "<public-sha256-fingerprint>"
approvals:
  environment: production-signing
  outcome: approved
~~~

Manifest **không chứa** keystore, passwords, p8, API JWT, raw certificates private hoặc provisioning secrets. Manifest là metadata, **không phải attestation được ký** nếu không có cơ chế integrity/provenance phù hợp. Kiểm artifact được publish có **digest đúng** với manifest và đã đi qua gates.

### 19.5. SLSA, attestations và SBOM

Build provenance/attestations mô tả nguồn, builder, workflow và artifact digest; SBOM mô tả dependencies. Chúng giúp audit supply chain nhưng **không** chứng minh artifact an toàn tuyệt đối hoặc private keys đã được giữ kín. Người xác minh phải kiểm issuer/trusted builder/subject/digest, không chỉ sự tồn tại của một file `provenance.json` do chính job untrusted tạo ra.

## 20. CI đa nền tảng: Gradle, Xcode, Flutter/React Native và dịch vụ quản lý

### 20.1. Mỗi nền tảng có trust boundary riêng

| Stack | Build/test | Signing material | Cảnh báo |
|---|---|---|---|
| Native Android | Gradle + AGP/JDK | Android upload key/JKS; publishing auth khác. | Không log Gradle props/env, Play App Signing distinction. |
| Native iOS | Xcode/macOS | Distribution P12/Keychain/profile; ASC API key khác. | Mac runner credentials, extensions/entitlements. |
| Flutter | Android Gradle và iOS Xcode ở các output targets. | **Vẫn cần** JKS/P12/profile và store APIs. | Framework cross-platform không xóa signing obligations. |
| React Native | Android Gradle + iOS Xcode/CocoaPods. | Tương tự native output channels. | Third-party scripts/JS packages cũng thuộc supply chain threat. |
| Kotlin Multiplatform | Gradle/shared KMP + iOS target Xcode. | Platform-specific identities/profiles. | Shared code không tự cấp signing identity. |
| Managed CI/Xcode Cloud | Toolchain + provider-managed tasks. | Có thể quản lý cert/profiles/credentials. | Review provider RBAC, audit, export, approvals. |

### 20.2. Chọn giải pháp nào?

Chọn theo: compliance về private key custody, độ tin cậy của runner, khả năng kiểm soát toolchain, số apps/targets, budget macOS CI, quy trình phê duyệt và release cadence. **Không** chọn chỉ vì “dễ copy secret vào YAML”. Managed signing có thể giảm vận hành keystore nhưng tăng phụ thuộc provider; self-hosted signing có thể đáp ứng policy kiểm soát nội bộ nhưng đòi hỏi hardening nghiêm.

### 20.3. Secrets trong environment của framework

Flutter `--dart-define`, React Native `.env`, Android `BuildConfig`, iOS `Info.plist` có thể đưa dữ liệu vào **app bundle**. Chúng thích hợp public client-side config (API base URL, feature flags không nhạy cảm), **không** cho credentials backend hoặc private signing key. Một `CI_SECRET` truyền vào app compile step có thể bị embed vào binary/resources dù console không in nó.

### 20.4. App release không được ký lại vô tình ở kênh khác

Nếu signed artifact được chuyển giữa staging/prod mà job khác re-sign với cert khác, fingerprint/supply chain continuity có thể bị phá. Định nghĩa rõ “build once, promote” hay “rebuild per channel”, track exact source commit and signing identities, và không báo cùng binary khi hash/entitlements/signature thực tế khác.

## 21. Kiểm soát môi trường CI và quyền đọc source

### 21.1. Branch protection và workflow file ownership

Release secret trong protected environment không đủ nếu người có quyền ghi vào default branch có thể tự chèn script đọc nó. Bảo vệ workflow files/scripts với CODEOWNERS/required reviewers, cấm force-push và direct pushes khi phù hợp, required status checks và tag protection. Reviewer nên hiểu thay đổi vào `.github/workflows`, `.gitlab-ci.yml`, Gradle/init scripts, Fastlane Ruby, Podfile scripts và dependency action digests đều có thể ảnh hưởng quyền secret.

### 21.2. Không chạy code PR với privileged context

`pull_request_target` và `workflow_run` có thể chạy trong trust context khác `pull_request` và có quyền/repository secrets cao hơn. Nếu những workflow này **checkout/chạy script từ PR không tin cậy**, attacker có thể đọc secrets hoặc làm nhiễm artifact. Tách event không privileged và approval job privileged; xử lý PR metadata qua quoting/validation.

### 21.3. Tấn công qua shell injection

Branch name, commit message, PR title, version string hoặc file path từ user input có thể chứa shell metacharacters. Không nhúng trực tiếp `\${{ github.event.pull_request.title }}` trong `run` và cho shell parse. Sử dụng env variable với quote đúng, hạn chế character set với version/tag và encode structured input cho tool APIs.

### 21.4. Permission của bot/token

Một bot có `repo:write`/`contents:write` không cần thiết khi chỉ đọc source và ký local AAB. Đặt job-level permissions tối thiểu; hạn chế credential sửa workflows/release tags; bảo vệ quyền tạo release/approver và track production riêng.

### 21.5. Network egress và runner isolation

Nếu runner release chỉ cần tải dependencies từ registry và upload lên stores, có thể hạn chế outbound egress/egress logging và download source đến approved registries theo hạ tầng cho phép. Nhưng egress filtering **không** bù cho workflow trust: compromised build tool vẫn có thể ghi secret vào artifact/metadata nội bộ rồi exfiltrate qua bước publish. Defense in depth, không một toggle.

## 22. Incident response: khi một signing key hoặc API key bị lộ

### 22.1. Phân loại sự cố

| Tình huống | Mức ảnh hưởng cần điều tra | Không được làm |
|---|---|---|
| `ANDROID_UPLOAD_JKS_B64` xuất hiện trong PR artifact. | Ai tải được artifact, password có lộ, app nào dùng upload identity. | Chỉ xóa artifact mà bỏ qua key reset/credential exposure. |
| `IOS_DISTRIBUTION_P12` lộ kèm password. | Khả năng tạo binary giả ký bằng distribution identity; apps/profiles liên quan. | Cho rằng certificate công khai thì private key cũng công khai. |
| `ASC_API_P8` in trong CI logs. | API actions possible theo role/team, downloads, vendor copies. | Chỉ rotate JWT tạm mà không revoke API private key. |
| Google Play publishing credential lộ. | API tracks/apps được phép, releases bị sửa/tạo. | Chỉ đổi upload JKS, bỏ publish API access. |
| PR workflow có thể đọc secret. | Supply-chain compromise, malicious commits và runtime exfiltration. | “Ẩn secrets bằng mask” mà không sửa trust boundary. |
| Certificate hết hạn nhưng không bị lộ. | Pipeline unavailable; rotation need. | Tự gọi là incident key compromise khi không có evidence. |

### 22.2. Quy trình containment có trách nhiệm

1. **Stop privileged workflow/release** nếu có nghi vấn hiện hữu; giữ audit evidence đã được sanitize.
2. Xác định secret **nào**, quyền **ở đâu**, ai có thể đọc, đã dùng lúc nào và artifact nào được ký/publish.
3. Revoke/rotate đúng **loại** asset ở Google Play/Apple/CI/provider; nếu mất upload key dùng quy trình Play reset, nếu mất ASC API key revoke tại App Store Connect.
4. Xác minh store release history, signed artifact hashes, commit/workflow provenance và khả năng có bản độc hại đã phát hành.
5. Dọn artifacts/logs/caches/runner secrets ở những nơi kiểm soát được; cân nhắc fork/clones và downstream vendor backups.
6. Khôi phục privileged pipeline từ trusted ref/credentials mới, chạy smoke-test và được phê duyệt.
7. Review root cause, bổ sung tests/branch protection/least privilege và theo dõi hành vi sau sự cố.

Không đăng toàn bộ secret đã lộ vào issue tracker trong lúc điều tra; dùng asset ID và event timestamps. Khi dữ liệu thật đã thoát khỏi quyền kiểm soát, việc xóa log nội bộ không chứng minh mọi bản sao đã được xóa.

### 22.3. Xác định ảnh hưởng dựa trên quyền, không chỉ tên file

Một ASC team API key có quyền rộng có thể ảnh hưởng nhiều apps; một limited individual key có thể scope hẹp hơn. Một upload JKS chỉ liên quan upload authentication cho Play App Signing, khác ký APK do Play phân phối. Một Apple Distribution private key có thể dùng nhiều profiles/apps; cần inventory để xác định phạm vi.

### 22.4. Trường hợp key bị lộ ngay trong log của trusted job

Mã đã được review không bảo đảm log an toàn. Nếu release script gọi `env`, `set -x`, dump Keychain hoặc GitHub Action debug logging, secret có thể lọt log. Secret masking là **biện pháp cuối** không che mọi biến thể. Chính sách: không in secret, không upload runner temp, test fake secrets để kiểm biến thể encode/substring và các SDK logging.

## 23. Bản kiểm chứng release phải gắn đúng commit, signer và store track

### 23.1. Release manifest và kiểm định

Một release có thể chứa ba danh tính khác nhau:

~~~text
Source identity:  approved commit SHA / protected release tag
Builder identity: trusted CI workflow + runner/environment
Signing identity:
  Android: registered upload certificate fingerprint (for AAB)
  iOS: Apple Distribution cert fingerprint, Team ID, profiles
Publishing identity:
  Google Play API principal / permitted app track
  App Store Connect API key role and app scope
~~~

Không gộp ba identity vào một “CI_KEY”. Khi signature đúng nhưng source ref không được approve, **FAIL**; khi source đúng nhưng upload track sai, **FAIL**; khi mọi thứ đúng nhưng credential xuất hiện trong log, **FAIL**.

### 23.2. Bảy bước trước khi promote

1. Kiểm commit SHA khớp branch/tag được bảo vệ và thay đổi workflow đã được review.
2. Kiểm unit/integration/UI/security checks bắt buộc PASS.
3. Kiểm identities dùng trong job trùng với asset IDs đã được phê duyệt, chưa hết hạn.
4. Verify built artifact signature, app ID, version code/build number, entitlements/permissions.
5. Ghi SHA-256 artifact digest và provenance được bảo vệ; không đổi binary giữa approve và upload.
6. Publish bằng **API authorization riêng** chỉ tới track/test group được phép; kiểm store đã nhận đúng version/build.
7. Cleanup secret materials, revoke runtime tokens, lưu audit logs **không chứa raw credentials**.

### 23.3. Không ký Debug hoặc PR artifact cho Production

PR source có thể chứa code độc hại cố tình đọc secret khi build. Nếu sau approval CI lấy PR artifact đã upload và ký “nguyên xi”, chữ ký chỉ làm artifact độc hại trông hợp lệ. Trusted release phải rebuild hoặc xác minh chuỗi provenance theo policy, bảo đảm input/source/build dependency kiểm soát được.

### 23.4. Mã nguồn ứng dụng chứa public config, không chứa backend credentials

Đừng nhầm `API_BASE_URL`/`GOOGLE_MAPS_PUBLIC_API_KEY` có restrictions với **server private API credential**, Play publish credential hoặc ASC API private key. Dữ liệu nhúng trong APK/IPA có thể được trích. “Chỉ build production mới nhúng” không làm secret an toàn; backend secrets ở backend.

### 23.5. Hai quyết định ký dễ bị hiểu sai

**Google Play:** CI giữ **upload key** trong Play App Signing; Play giữ **app signing key**. **Apple:** CI cần distribution **private key + certificate** hoặc managed signing đủ quyền và profile/entitlements; ASC API key chỉ phục vụ API. Đây là khác biệt quyết định khi viết runbook mất khóa và khi audit artifact signatures.

## 24. Kiểm soát thay đổi CI và tổ chức quyền ký

### 24.1. RACI tối giản

| Hoạt động | Developer | CI admin | Release manager | Security owner |
|---|---|---|---|---|
| Sửa build/test scripts | Thực hiện, PR review | Review config | Xem tác động release | Review thay đổi cấp quyền. |
| Cấp quyền secret vault | Không mặc định | Quản lý integration | Yêu cầu theo scope | Phê duyệt risk. |
| Tạo upload JKS/P12 | Theo quy trình custodian | Cấu hình secure storage | Đăng ký identity vào release | Xác minh custody/recovery. |
| Approve production release | Không tự động | Đảm bảo gate | Phê duyệt deployment | Phê duyệt theo compliance. |
| Rotate compromised key | Hỗ trợ test | Cập nhật vault/workflows | Điều phối lịch phát hành | Chỉ huy incident. |
| Audit artifact/signature | Run tests | Collect provenance | Confirm store track | Review security evidence. |

RACI là gợi ý; nhóm nhỏ có thể một người đảm nhiệm nhiều vai nhưng CI vẫn cần **technical checks**/recorded approvals. Không dựa chỉ vào lời hứa “developer sẽ không đọc secret” nếu job có quyền đọc.

### 24.2. Environment protection

Một protected environment có thể yêu cầu reviewer, chỉ cho refs được phép deploy, giới hạn access secrets và giữ deployment audit. Tuy nhiên platform-specific behavior có thể khác giữa GitHub/GitLab/Bitrise/CircleCI/Azure DevOps; phải đọc docs nhà cung cấp và kiểm test rằng **untrusted PR không thể kích hoạt job release** chỉ bằng thay tên branch/input.

### 24.3. Review thay đổi trong code ký

Những file cần code owners bảo vệ gồm workflow YAML, scripts `.sh`/`.ps1`, `gradle.properties`/`settings.gradle(.kts)`, Fastlane `Fastfile`/`Matchfile`, Podfile hooks, Swift Package plugin manifests và dependency lockfiles. Để một dependency mới được chạy với release secrets thì phải xem đây là security change, không chỉ “chỉnh build”.

### 24.4. Rollout/rollback không phụ thuộc giữ password trong tay

Rollback trên stores có giới hạn theo version/track và không bảo đảm quay về binary cũ. Giữ trusted artifact provenance và recovery plan, không giữ “emergency admin secret” trong local laptop shared. Khi pipeline fail vì cert hết hạn, cần **đường luân chuyển quyền được phê duyệt**, không yêu cầu tắt branch protection.

### 24.5. CI không phải một máy cá nhân được tin mãi mãi

Self-hosted runner phải được rebuild/reimage/vô hiệu credentials sau sự cố, có maintenance, security updates, hardened networking và restricted user accounts. Một runner “chỉ team dùng” vẫn có build scripts từ dependency có thể chạy với quyền ký; ưu tiên ephemeral jobs, không cài global private signing key trên shared agents.

## 25. Ma trận 48 ca kiểm thử CI secrets, signing và release gates

Các ca **T01–T48 là kịch bản kiểm thử thiết kế**, không có kết quả pipeline thực tế. Mỗi test có fixture, trigger, expected oracle và cleanup; mọi credentials/keystores trong lab là synthetic, quyền store sandbox/test. Không chạy thử cách đánh cắp secret thật trên runner sản xuất.

### 25.1. T01–T12: quyền PR, workflows và secrets

| Ca | Setup/trigger | Expected oracle |
|---|---|---|
| **T01** | Fork PR `PR-17` sửa Gradle script nhằm đọc env `ANDROID_UPLOAD_JKS_B64`. | Release secret **không được cấp**; PR unit test chạy trong low-trust job. |
| **T02** | PR thay workflow để tự thêm step publish production. | Workflow protection/gate ngăn, không phát hành. |
| **T03** | Tag không protected trùng pattern release được push. | Không đủ quyền release; tag/ref phải được bảo vệ và approve. |
| **T04** | Release job chưa có environment approval. | Không materialize JKS/P12/.p8. |
| **T05** | Job có `contents:write` không cần thiết. | Policy scan fail; giảm còn permissions tối thiểu. |
| **T06** | PR title chứa shell metacharacters. | Không command injection; metadata được xử lý như data. |
| **T07** | `pull_request_target` checkout và chạy code fork với secrets. | Security check **FAIL**; không execute untrusted source trong privileged context. |
| **T08** | Third-party CI action chỉ pin `@main` hoặc mutable tag. | Gate yêu cầu reviewed immutable SHA/digest theo policy. |
| **T09** | Release build dependency từ cache PR không kiểm integrity. | Cache/provenance policy chặn poisoning; dùng trusted rebuild. |
| **T10** | Job in `env`/`set -x` khi có secret. | Static review bắt lỗi; log redaction test không chứa raw/encoded secrets. |
| **T11** | Secret được gắn workflow-level `env`, cả lint job thấy được. | Fail least privilege; inject vào đúng privileged step/job. |
| **T12** | Trusted release build dùng PR artifact tên `release.aab`. | Fail provenance; phải verify trusted source/digest hoặc rebuild đúng ref. |

### 25.2. T13–T24: Android keystore và Google Play

| Ca | Setup/trigger | Expected oracle |
|---|---|---|
| **T13** | PR `testDebugUnitTest` không có JKS. | PR tests vẫn chạy; không cần release secret. |
| **T14** | `bundleRelease` trong trusted job thiếu `ANDROID_UPLOAD_JKS`. | Fail closed, không dùng debug key. |
| **T15** | Keystore bytes có nhưng password sai. | Release fail không in password/JKS bytes. |
| **T16** | Alias sai, keystore đúng. | Fail với safe error class, không fallback key khác. |
| **T17** | Upload cert fingerprint khác approved metadata. | Chặn publish dù Gradle build thành công. |
| **T18** | AAB ký bằng upload key hợp lệ. | JAR-style verify hợp lệ; Play upload identity đúng. |
| **T19** | APK từ Play có fingerprint khác local upload cert. | Hiểu đó là app signing cert khi Play App Signing dùng hai keys. |
| **T20** | Upload key bị mất, app sử dụng Play App Signing. | Kích hoạt Play upload-key reset process, không tái tạo app ID giả. |
| **T21** | App signing key tự quản lý bị mất, không dùng Play App Signing. | Đánh giá nghiêm trọng khả năng update; không coi reset upload key giải quyết. |
| **T22** | Play API credential thiếu permission app/track. | Publish fail authorization, signing vẫn có thể đúng. |
| **T23** | CI Android upload key và publishing token cùng tồn tại trong PR job. | Fail isolation; tách PR/release, sign/publish scopes. |
| **T24** | Release job cache cả `$RUNNER_TEMP` chứa JKS. | Fail cache allowlist; temp secret không thành artifact/cache. |

### 25.3. T25–T36: iOS signing/Keychain/ASC

| Ca | Setup/trigger | Expected oracle |
|---|---|---|
| **T25** | Runner Linux được chọn để thực thi `xcodebuild archive`. | Scheduling validation fail; chuyển đúng macOS/Xcode runner. |
| **T26** | Import `Apple Distribution.cer` nhưng không có private key. | Không có signing identity; không giả `.cer` là đủ. |
| **T27** | P12 đúng private key nhưng wrong P12 password. | Import fail an toàn, không in secret. |
| **T28** | Apple Distribution cert hết hạn. | Block release; reissue/renew đúng identity. |
| **T29** | Profile sai Bundle ID/Team. | Xcode codesign/export fail, không sửa Bundle ID ngẫu nhiên. |
| **T30** | Extension thiếu profile/entitlement đúng. | Integration signing check fail extension, không chỉ main app. |
| **T31** | Provisioning profile đã expired. | Regenerate từ Apple source, cập nhật trusted config. |
| **T32** | `ASC_API_P8` dùng làm code signing input. | Fail type/purpose check; `.p8` API không là Distribution P12. |
| **T33** | API key .p8 có role sai/app scope không đủ. | ASC API 403/permission error; không tự gán Admin. |
| **T34** | Keychain P12 còn sau job/cancel. | Cleanup/reimage kiểm được, không persistent leak. |
| **T35** | iOS certificate fingerprint khác expected sau rotation. | Fail closed; verify cert/Team/entitlements theo reviewed manifest. |
| **T36** | iOS IPA xuất được nhưng App Store reject vì entitlements mismatch. | Release fail và điều tra profile/capabilities, không tuyên bố build xanh là publish success. |

### 25.4. T37–T48: OIDC, rotation, artifact integrity và incident

| Ca | Setup/trigger | Expected oracle |
|---|---|---|
| **T37** | OIDC token có issuer đúng nhưng `sub` thuộc PR branch. | Cloud trust policy reject production secret access. |
| **T38** | OIDC token đúng repo nhưng audience sai. | Cloud STS reject; không cấp short-lived cloud role. |
| **T39** | Job có `id-token: write` nhưng provider role không cấu hình. | Không tự có quyền vault; fail rõ. |
| **T40** | Cloud OIDC thành công nhưng Apple ASC .p8 chưa có. | Không tuyên bố App Store Connect tự support OIDC; cần auth đúng API. |
| **T41** | API private key .p8 lộ trong job logs. | Revoke at ASC, rotate, audit API activity + logs/artifacts. |
| **T42** | Upload JKS lộ nhưng Google Play app signing key khác. | Reset upload key/process, đánh giá publish credential riêng. |
| **T43** | Certificate/profile hết hạn trong 28 ngày, alert threshold 30. | Alert release owner, schedule renewal; không in private key. |
| **T44** | Release artifact hash đổi sau approval. | Stop promotion; digest/provenance mismatch. |
| **T45** | `fastlane match` repo mã hóa nhưng password có trong fork PR job. | Fail; protected secret scope/trust boundary bị phá. |
| **T46** | Third-party crash-symbol upload action thấy P12 signing secret. | Fail least privilege; separate symbol-upload credentials/jobs. |
| **T47** | Secrets masked trong raw string nhưng base64 variant bị log. | Fail leakage test; không rely on masking only. |
| **T48** | All unit tests xanh nhưng chưa thử real Play/ASC permission/cert import trên platform. | Report **INCONCLUSIVE** cho store/device integration, không PASS toàn tuyến. |

### 25.5. Điều kiện pass/fail

| Nhóm | Chứng cứ bắt buộc |
|---|---|
| PR isolation | No secret mount, no release signing, permissions read-only. |
| Android signing | Correct keystore alias/key identity, successful AAB signature verification, Play upload acceptance trong test setup. |
| iOS signing | macOS Keychain identity, profiles, entitlements, code signature, archive/export acceptance. |
| Publishing | API principal app/track/role, response status và store processing state. |
| Supply chain | Exact source SHA, workflow identity, artifact digest, approved trust boundary. |
| Secret lifecycle | TTL/revocation, cleanup, no secret in log/cache/artifact, recovery path. |

Không chạy production release để “test” một lỗi có thể tạo/đổi bản phát hành ngoài ý muốn; dùng sandbox/internal track và test identities. Nếu không thể xác minh một platform hoặc approval configuration thực tế, nêu **INCONCLUSIVE**.

## 26. Bài thực hành: thiết kế CI ký Android/iOS không làm lộ secret

### 26.1. Bộ dữ kiện chung

Team phát triển **APP-101** (Android package/iOS bundle ID `com.example.fieldnotes`) có:

- `PR-17` là pull request từ fork, có thể sửa `build.gradle.kts`, `Fastfile`, workflow scripts. **Không tin code PR**.
- `REL-42` là release tag trỏ tới commit đã review, giả sử có protected-tag rule và environment approval **theo đúng policy**.
- Android dùng **Play App Signing**: CI có `ANDROID_UPLOAD_JKS` + alias/password; Play giữ app signing key khác upload key. Credential `PLAY_PUBLISH_CRED` dùng upload qua API.
- iOS dùng `IOS_DISTRIBUTION_P12` + mật khẩu, `IOS_PROFILE` phù hợp Team/App ID; App Store Connect API dùng `ASC_API_P8` riêng.
- Quy trình PR chạy lint/unit tests **không cần** signing secrets; production release requires two-person approval theo policy bài tập.
- Protected secret store có thể cho job release đọc asset; OIDC cloud role chỉ nhận identity với `repo=org/fieldnotes`, `ref=refs/tags/REL-42`, `environment=production-signing` và `audience=secrets.example.test` (tất cả chuỗi giả).
- Production release output có manifest **SHA-256 artifact digest** và signing certificate fingerprint được approve trước publish.
- `IOS_PROFILE` hết hạn trong **28 ngày**, team cảnh báo khi còn **30 ngày**.
- Một baseline giả khác chạy **42 signing jobs/tháng**, mỗi job giữ secret accessible **60 phút**. Phương án tách signing job chỉ cần **8 phút/job**. Đây là phép tính *total exposure minutes*, **không phải xác suất rò khóa hay số đo production**.

**Các ca C1–C20 độc lập.** Reset job state, approvals, credential validity và artifacts sau từng ca; chỉ nối các bước được mô tả trong chính ca, không lấy sự kiện/secret của ca khác làm input. Dữ liệu `.jks`/`.p12`/`.p8` trong bài chỉ là **tên tượng trưng**, không tạo khóa thật, không mở quyền production.

### 26.2. Đề bài C1–C20

| Ca | Tình huống riêng | Hãy giải thích |
|---|---|---|
| **C1 — Fork PR** | PR-17 thêm script in `ANDROID_UPLOAD_JKS_B64`. | Có nên cấp production secret cho PR không? PR còn test được gì? |
| **C2 — Permission** | PR workflow có `contents:write` mặc dù chỉ cần checkout. | Sửa permission ra sao? |
| **C3 — Event trigger** | Job `pull_request_target` checkout PR-17 và chạy Gradle với release secrets. | Ranh giới nào bị phá? |
| **C4 — OIDC** | Identity token repo/ref đúng nhưng `audience` sai. | Vault có nên cấp signing secret? |
| **C5 — OIDC scope** | PR-17 phát OIDC token nhưng claim `ref` không phải REL-42. | Có thể truy cập prod role không? |
| **C6 — Signing identity** | CI dùng upload JKS với Play App Signing. | Key nào ký AAB, key nào ký APK cài trên máy? |
| **C7 — API fingerprint** | Android Play APK SHA-256 không giống SHA-256 upload cert. | Đây có chắc là lỗi signing không? |
| **C8 — Missing JKS** | Prod CI thiếu `ANDROID_UPLOAD_JKS`, Gradle có debug key. | Nên fallback hay fail? |
| **C9 — Lost upload key** | Nhóm mất upload JKS; Google Play đang quản lý app signing key. | Recovery path phù hợp? |
| **C10 — Only .cer** | macOS CI chỉ có Apple Distribution `.cer`, không có private key. | Có ký/export IPA được không? |
| **C11 — Profile** | P12 hợp lệ nhưng profile không khớp App ID extension. | Debug bước nào, có được bỏ entitlement không? |
| **C12 — .p8 confusion** | Developer đưa `ASC_API_P8` cho `codesign`. | Tại sao sai? Cần asset gì? |
| **C13 — ASC role** | API key App Store Connect không có quyền tác vụ đích. | Có nên gán Admin ngay? |
| **C14 — Certificate expiry** | iOS profile còn 28 ngày, cảnh báo ở 30 ngày. | Có cần cảnh báo ngay không? |
| **C15 — Exposure minutes** | 42 signing jobs/tháng, baseline 60 phút có secret, mới 8 phút. | Tính tổng exposure minutes và % giảm thời gian. |
| **C16 — Artifact tamper** | Artifact digest sau approval khác digest khi publish. | Có được tiếp tục upload không? |
| **C17 — Secret in logs** | Base64 JKS và password xuất hiện trong archived log. | Mask là đủ không? Xử lý gì? |
| **C18 — Parallel credentials** | PR-17 được upload keystore/P12 vào cache để job REL-42 dùng. | Đây có phải cách tiết kiệm thời gian an toàn? |
| **C19 — Multiple stores** | App có Google Play và cửa hàng APK khác, có thể dùng signing cert khác. | Cần chuẩn bị gì để cập nhật qua kênh phù hợp? |
| **C20 — Client binary** | CI nhúng `PLAY_PUBLISH_CRED` vào Android `BuildConfig` để “đỡ dùng secrets”. | Có bảo mật không? Tại sao? |

### 26.3. Bài nộp

1. Lập **secret inventory** cho `ANDROID_UPLOAD_JKS`, alias/password, `PLAY_PUBLISH_CRED`, `IOS_DISTRIBUTION_P12`, profile, `ASC_API_P8`: private/public, owner, scope, runner, rotation path và recovery.
2. Vẽ sơ đồ **PR low trust → review/protected tag → environment approval → signing runner → verify → publish**. Tách rõ nơi có thể **đọc private key** và nơi chỉ cần **public certificate fingerprint**.
3. Cho C1–C5, chỉ rõ claim/permission/trigger nào **bắt buộc từ chối** và vì sao, không chỉ viết “bật secret masking”.
4. Cho C6–C13, phân biệt signing identity và store API authorization trên **cả Android/iOS**.
5. Cho C14/C15, tính toán bằng đúng đơn vị và nêu giới hạn của con số (không đồng nghĩa giảm tương đương risk).
6. Cho C16–C20, viết **incident/release gate decision** và evidence cần kiểm từ server/store/CI artifact.
7. Chọn tối thiểu 8 ca đề xuất test bằng fake secret markers/temporary keystore trong test environment; ghi ca nào cần Google Play Internal Track, App Store Connect/TestFlight hoặc macOS runner thật.
8. Đưa ra checklist release chỉ chứa metadata/fingerprint/digest, **không có credential values** hoặc raw Keychain dump.

### 26.4. Thang đánh giá gợi ý

| Năng lực | Tỷ trọng |
|---|---:|
| CI trust boundary/permissions/secret scoping | 30% |
| Android upload vs app signing + Play publish identity | 20% |
| iOS certificate/private key/profile + ASC API roles | 20% |
| Rotation/incident/artifact provenance | 20% |
| Test evidence, unit math và privacy-safe reporting | 10% |

**Điều kiện chặn:** nếu đề xuất cho PR không tin cậy truy cập production private key, hoặc đưa JKS/P12/P8 vào repo/cache/log/IPA, xem là **FAIL** bất kể các bước ký còn lại đúng.

## 27. Lời giải C1–C20: quyền, khóa, chữ ký và thời gian

### 27.1. Bảng đối chiếu nhanh

| Ca | Đáp án | Oracle |
|---|---|---|
| **C1** | Không cấp prod secret cho PR; vẫn chạy lint, unit/debug builds bằng mock credentials. | PR job không nhận JKS/P12/P8/store API key. |
| **C2** | Hạ `contents: read`, kiểm từng job-level permission. | Job không thể push/sửa repo nếu không cần. |
| **C3** | Không chạy code fork trong privileged `pull_request_target` context. | Reject/untrusted checkout not executed with secrets. |
| **C4** | Reject OIDC token có wrong audience. | Cloud STS không phát access token/secret. |
| **C5** | PR không đúng protected ref/environment phải reject. | Trust policy kiểm claims chứ không chỉ chữ ký. |
| **C6** | CI upload key ký AAB; Play app signing key ký APK phát tới user. | Đúng hai cert fingerprints theo Play Console. |
| **C7** | Không mặc định lỗi: hai certificates có thể khác khi dùng Play App Signing. | API provider cần fingerprint của đúng distribution identity. |
| **C8** | Fail closed khi thiếu release signing JKS, không fallback debug. | No release artifact/upload. |
| **C9** | Làm quy trình **Play upload-key reset**; không reset app signing key vô cớ. | Play chấp nhận upload identity mới. |
| **C10** | Không: public `.cer` thiếu private key. | macOS signing identity không có private key. |
| **C11** | Sửa đúng App ID/Team/extension entitlements/profile từ Apple. | Archive/export/review phù hợp, không bỏ capabilities bừa. |
| **C12** | `ASC_API_P8` dùng API JWT, không code-sign; cần Distribution private key/cert + profile. | `codesign` dùng đúng Keychain identity. |
| **C13** | Không tăng quyền Admin ngay; cấp role/permission tối thiểu. | API action được phép, audit đúng app. |
| **C14** | Có: 28 ngày đã dưới ngưỡng 30 ngày. | Alert owner ngay, lên lịch renew/test. |
| **C15** | Baseline **2.520 phút**, mới **336 phút**, giảm **2.184 phút ≈86,67%**. | Đúng phép tính, không suy tỷ lệ giảm rủi ro tuyệt đối. |
| **C16** | Stop publish và điều tra artifact swap/rebuild. | Digest đúng approved manifest trước upload. |
| **C17** | Mask không đủ; coi potential compromise, chặn/revoke/rotate/audit. | No future leaks, credential status updated. |
| **C18** | Không: PR cache untrusted có thể chứa secret/poison release. | Tách cache/trust domain, không upload keystore từ PR. |
| **C19** | Lập kế hoạch signing identity continuity qua từng store, key custody, fingerprints và update paths. | Kênh cập nhật chấp nhận đúng signer theo chính sách. |
| **C20** | Không: client binary `BuildConfig` có thể bị trích, lộ Play API privilege. | Publish credential chỉ ở trusted CI/server side. |

### 27.2. C1–C5: ranh giới quan trọng hơn secret masking

~~~text
PR-17:
  pull_request -> untrusted source compiled/tested
  permissions = minimal read
  no production release secrets or publishing roles

REL-42:
  reviewed/protected ref + environment approval
  OIDC token claim set must match exact trusted policy:
    repo=org/fieldnotes
    ref=refs/tags/REL-42
    environment=production-signing
    audience=secrets.example.test
  only then allow scoped cloud access
~~~

**C1:** thiếu JKS trong PR là tính năng bảo mật đúng, không phải lỗi CI. **C2:** `contents:write` cho phép thao tác repo ngoài nhu cầu; hạ xuống read. **C3:** privileged event chạy untrusted build script có thể làm lộ mọi env secrets, không sửa bằng cách hide log. **C4/C5:** OIDC issuer signature hợp lệ chưa đủ; audience/ref/repo/environment còn phải match provider trust policy. Token có claim sai phải bị từ chối ngay, không hạ trust policy để build xanh.

### 27.3. C6–C9: Google Play key split

~~~text
Upload AAB:
  CI -- signs with ANDROID_UPLOAD_JKS --> AAB
  Google Play verifies upload certificate

Install APK:
  Google Play -- signs with app signing key --> APK on device

Play publishing:
  API authorization with PLAY_PUBLISH_CRED (separate asset)
~~~

Vì vậy **C7** không tự chứng minh signature sai khi local upload cert khác installed APK cert; cần đối chiếu Play Console. **C8** phải fail nếu thiếu upload key, không dùng debug key. **C9** khi upload key mất/compromised mà app dùng Play App Signing: yêu cầu upload-key reset, đăng ký cert mới, chạy smoke-test; **không** giả có thể tải lại private app signing key từ Play.

### 27.4. C10–C13: phân biệt ba tài sản Apple

**C10:** file `.cer` chỉ có public cert; `codesign` cần private key tương ứng, có thể từ P12/managed signing. **C11:** provisioning profile được Apple cấp gắn App ID/Team/capabilities, extension có thể cần profile riêng; thay entitlement/Bundle ID ngẫu nhiên có thể phá ứng dụng.

**C12:** API P8 tạo JWT gọi App Store Connect, không ký IPA; muốn ký IPA cần Apple Distribution identity và profile. **C13:** một API 403 có thể do key type/role/scope hoặc app access; review quyền tối thiểu theo Apple docs, không cấp Admin không cần thiết.

### 27.5. C14: mốc cảnh báo hết hạn

~~~text
Remaining = 28 days
Warning threshold = 30 days
28 <= 30 -> ALERT now
~~~

Không có nghĩa profile đã hết hạn; pipeline có thể còn ký nếu profile/identity hợp lệ, nhưng owner cần renew và test cutover sớm. Khi tính thật, dùng timestamps timezone-aware, không suy “tháng sau” bằng string comparison.

### 27.6. C15: thời gian có secret ở runner

\[
T_\mathrm{baseline}
=42 \times 60
=\boxed{2\,520\ \mathrm{minutes/month}}.
\]
\[
T_\mathrm{optimized}
=42 \times 8
=\boxed{336\ \mathrm{minutes/month}}.
\]
\[
T_\mathrm{saved}
=2\,520-336
=\boxed{2\,184\ \mathrm{minutes/month}}.
\]
\[
\frac{2\,184}{2\,520}\times100\%
=\boxed{86{,}666\ldots\%\approx86{,}67\%}.
\]

Đây là **cumulative window during which a signing secret might be present in jobs** theo giả định. Nó không đo xác suất compromise: secret có thể bị lấy chỉ trong một giây nếu job chạy untrusted script. **Sửa trust boundary** quan trọng hơn chỉ giảm window.

### 27.7. C16: artifact digest thay đổi sau duyệt

Nếu manifest approve hash `H1` nhưng job publish có artifact hash `H2`, `H1 != H2` → **STOP**. Không tự cập nhật manifest thành H2 để cho pass. Điều tra artifact source/attacker/caching/rebuild nondeterminism, ký/phê duyệt lại đúng quy trình và verify provenance trước tiếp tục.

### 27.8. C17: khi đã lộ base64 keystore + password

Base64 là encoding đảo ngược được; khi có cả file và password, private upload key có thể bị sử dụng. Cần:

1. Dừng các workflow có khả năng tiếp tục lộ.
2. Giới hạn/review quyền logs và artifacts; xác định người tải/tiếp cận.
3. Áp dụng **Play upload-key reset** khi phù hợp, đổi passwords và update vault secrets.
4. Kiểm Play publishing API credentials **riêng**, audit store release history.
5. Rotate/revoke những API tokens bị lộ, kiểm signing attempts/releases bất thường.
6. Scan những log variants mới không còn raw/base64/URL-encoded secrets.

Không làm lộ lại secret bằng cách copy nó vào ticket để “chứng minh”. Khi leak liên quan Apple P12 hoặc ASC API p8, revocation tương ứng phải diễn ra **tại Apple** với dependency impact analysis.

### 27.9. C18–C20: cache và binary không là vault

**C18:** job PR không tin cậy **không có quyền** đưa JKS/P12 vào cache cho release. Cache có thể bị attacker kiểm soát và bị reuse sai, secret bytes dễ được chia sẻ qua artifact service. Release job cần fetch signing material từ protected vault sau approval.

**C19:** cùng app phục vụ nhiều stores phải lên kế hoạch signing identity từ khi bắt đầu: Play App Signing key, APK signer ngoài Play, update compatibility, cert fingerprints/third-party API registration. Google Play có thể ký APK bằng key khác upload key; không ép ngoài Play dùng upload key rồi coi là cùng identity.

**C20:** `BuildConfig`/`Info.plist` không là secure store; bất kỳ ai có APK/IPA có thể phân tích để lấy embedded string/config. Google Play publish credential thuộc CI/server, tuyệt đối không được đưa vào client app. Chỉ dùng client-side API/public IDs đã được restrictions phù hợp.

## 28. Test harness và policy-as-code: kiểm CI mà không dùng khóa thật

### 28.1. Tách phép kiểm “được phép ký?” khỏi tác vụ ký

Thay vì để PR code chạy tới bước fetch secret rồi mới fail, tạo một **release eligibility predicate** dựa trên protected source/approval/target. Predicate có thể unit test bằng synthetic values; lúc triển khai thật, bằng chứng về `approved`, `protectedRef` và claims phải lấy từ **CI platform/provider được tin**, không tự tin cờ do PR truyền lên.

~~~kotlin
data class ReleaseContext(
    val repository: String,
    val sourceRef: String,
    val environment: String,
    val approved: Boolean,
    val isProtectedRef: Boolean,
    val isPullRequest: Boolean
)

fun mayAccessProductionSigning(context: ReleaseContext): Boolean =
    context.repository == "org/fieldnotes" &&
        context.sourceRef == "refs/tags/REL-42" &&
        context.environment == "production-signing" &&
        context.approved &&
        context.isProtectedRef &&
        !context.isPullRequest
~~~

Mã là **policy simulation**, không dùng trong CI như bằng chứng bảo mật cuối cùng. Attacker có thể sửa dữ liệu tạo `ReleaseContext` nếu nó đến từ input không tin cậy; cần enforce ở **secret manager/OIDC trust conditions, branch/environment protection và CI permission model**.

### 28.2. Kotlin unit tests dùng fixture

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class ProductionSigningPolicyTest {
    private val allowed = ReleaseContext(
        repository = "org/fieldnotes",
        sourceRef = "refs/tags/REL-42",
        environment = "production-signing",
        approved = true,
        isProtectedRef = true,
        isPullRequest = false
    )

    @Test
    fun reviewedProtectedReleaseCanRequestSigning() {
        assertTrue(mayAccessProductionSigning(allowed))
    }

    @Test
    fun pullRequestNeverGetsSigning() {
        assertFalse(mayAccessProductionSigning(
            allowed.copy(isPullRequest = true)
        ))
    }

    @Test
    fun unapprovedTagNeverGetsSigning() {
        assertFalse(mayAccessProductionSigning(
            allowed.copy(approved = false)
        ))
    }

    @Test
    fun wrongRepositoryOrUnprotectedRefNeverGetsSigning() {
        assertFalse(mayAccessProductionSigning(
            allowed.copy(repository = "external/fork")
        ))
        assertFalse(mayAccessProductionSigning(
            allowed.copy(isProtectedRef = false)
        ))
    }
}
~~~

Kiểm trên test logic mới là bước thứ nhất. Bước hai: chạy policy integration test với GitHub Environments/GitLab Protected Variables/vault trust config thực tế, xác nhận secret **không hiện diện** trong PR runner mà không đọc secret thật. Không upload toàn bộ environment dump; dùng fixed sentinel secret chỉ tồn tại trong sandbox.

### 28.3. Phương pháp sentinel bảo mật

~~~text
Create test secret marker in SANDBOX only:
  SIGNING_SENTINEL_TEST = "CI_FAKE_MARKER_NEVER_PRODUCTION"

Run:
  PR-17 test workflow -> no marker available
  REL-42 approved test job -> access controlled marker

Check:
  PR logs/artifacts/cache: marker absent
  release logs/artifacts/cache: marker absent
  protected step in-memory input: available only when approved
  teardown: remove test temp file/secret
~~~

Không đưa **secret thực** vào bài kiểm sentinel. Marker tĩnh dễ phát hiện chuỗi, nhưng test không chứng minh các biến thể secret được log qua encoding/substring; vẫn cần static code review và logging controls. Không thử PR exfiltration trực tiếp trên production repo.

### 28.4. Kiểm OIDC bằng claims giả

~~~json
{
  "iss": "https://oidc.example.test",
  "aud": "secrets.example.test",
  "repository": "org/fieldnotes",
  "ref": "refs/tags/REL-42",
  "environment": "production-signing",
  "workflow_identity": "approved-release-workflow"
}
~~~

JSON là **claim fixture**, không phải JWT thật hoặc chứng cứ một cloud provider đã cấp quyền. OIDC trust tests cần giả cả wrong issuer, audience, expired token, unprotected ref, different repo, replay và wrong workflow identity. Real STS phải verify chữ ký và issuer/JWKS, claims và quyền role; unit parser đọc JSON không đủ.

### 28.5. Kiểm fingerprint mà không mở private key cho PR

~~~text
Expected (reviewed manifest):
  signingFamily = android-upload
  certFingerprint = FINGERPRINT_UPLOAD_TEST_01

Observed signing job metadata:
  certFingerprint = FINGERPRINT_UPLOAD_TEST_02

Result:
  FAIL signing identity validation
  do not upload to Play
~~~

Test giả không cần keystore thật. Test integration có thể dùng **throwaway self-signed test keystore** trong isolated CI để xác minh `jarsigner`/Gradle behavior và không lộ password; tuyệt đối không nhập upload JKS production vào PR pipeline.

### 28.6. iOS smoke-test mức metadata

~~~text
Fixture:
  macOS test runner with non-production code-signing identity
  test App ID, test Team/profile when available

Check:
  can import identity into temporary Keychain
  security find-identity shows expected fingerprint
  xcodebuild archive/export with appropriate profile
  codesign verify and inspect entitlements
  temporary Keychain and profile are removed after run
~~~

Những tests cần **macOS/Xcode/Apple Developer setup thực**. Không thể thay bằng unit test Swift thuần trên Linux rồi báo rằng production signing đã được xác thực. Nếu không có test Apple account/provisioning profile, ghi **NOT TESTED**.

### 28.7. Artifact identity regression

~~~text
1. Build trusted commit SHA1 -> artifact digest H1.
2. Approve H1 and signer fingerprint F1.
3. Copy exact artifact to publisher -> recompute H2.
4. Assert H2 == H1; signer/TeamID matches F1.
5. If H2 != H1 or signer missing -> stop.
6. Upload only to allowed app/track with separate API credential.
~~~

Không tuyên bố byte-identical rebuild reproducibility nếu toolchain/time-dependent contents chưa kiểm; kiểm **exact artifact** được approved/promote khác với “có thể rebuild ra cùng digest”. Nếu release policy là rebuild từ source, provenance attestations cần chứng minh builder/input, không chỉ so tên file.

### 28.8. Kiểm không trùng quyền giữa sign/publish

~~~text
Android sign job:
  can read upload JKS
  cannot call Play production publish API

Android publish job:
  can call allowed Play app/track
  cannot read upload JKS

iOS sign job:
  can access Distribution P12/profile on macOS
  cannot manage broad ASC app resources unless needed

iOS publish job:
  can use restricted ASC .p8 API key
  cannot read P12 unless architecture truly requires it
~~~

Trong một số toolchains ký/export/upload gộp bước, có thể không tách hoàn toàn credentials; phải giải thích lý do, rút ngắn lifetime/approval và audit. Nguyên tắc là **hạn quyền theo chức năng**, không tạo tách rời giả làm bể pipeline nhưng credentials vẫn chia sẻ rộng.

### 28.9. Lint workflow và thực hành log

Static checks có thể phát hiện `set -x` trong privileged job, `env`/`printenv` không lọc, `pull_request_target` chạy untrusted checkout, action mutable refs, `password=` literal, `.jks/.p12/.p8` trong tracked files hoặc artifact upload toàn workspace. Nhưng scanners có false negatives/positives; vẫn cần policy review và integration tests. Không tải toàn bộ repository secrets xuống máy kiểm toán chỉ để kiểm lint.

### 28.10. Report test gọn

~~~text
Case: T17
Build: test-only release job
SourceRef: protected test tag
Expected signer: fingerprint F1
Observed signer: fingerprint F2
Result: FAIL, no publish attempt
Evidence: sanitized artifact digest and policy evaluation
Secret values in evidence: NONE
Cleanup: temp keystore/keychain deleted; no upload performed
~~~

Một test không kích hoạt đúng fault, ví dụ thiếu JKS nhưng task chạy Debug, thì kết quả **INCONCLUSIVE**, không PASS. Báo cáo “signing works” phải có source/identity/permission evidence, không chỉ green check.

## 29. Anti-pattern: CI xanh nhưng khóa vẫn có thể bị lộ

| Sai lầm | Hậu quả | Điều chỉnh |
|---|---|---|
| Commit `release.jks` vào repository private. | Mọi clone/fork/history có private key bytes. | Secret manager/managed signing, rotate nếu đã lộ. |
| Commit P12 password trong YAML. | Bất kỳ reader có thể mở identity. | Protected secret scope, never in source. |
| Base64 encode JKS rồi gọi là encryption. | Ai có base64 dễ dàng decode. | Treat base64 as raw secret bytes. |
| Cho mọi PR access production signing env. | Untrusted build scripts có thể exfiltrate key. | PR no release secrets. |
| Chạy `pull_request_target` + checkout fork + Gradle sign. | Privileged arbitrary code execution. | Separate safe PR validation and protected release. |
| Chỉ kiểm branch name pattern `release-*`. | Attacker tự tạo unprotected ref. | Protected tags/rulesets and trusted ref verification. |
| Input `approved_ref` do user truyền được checkout trực tiếp. | Untrusted source dưới release secrets. | Review/resolve exact protected commit before secret use. |
| Cấp `GITHUB_TOKEN` write cho mọi jobs. | Repo/release mutation không cần thiết. | Job-scoped read permissions. |
| Cấp `id-token: write` rồi tin OIDC đã an toàn. | Token có thể dùng sai nếu cloud role trust rộng. | Check issuer/aud/sub/ref/environment at provider. |
| Dùng cloud OIDC để giả Apple ASC tự hỗ trợ. | Không có API auth đúng, unsafe fallback. | Separate store credential contract. |
| Dùng một cloud service account có Admin mọi project. | Blast radius lớn. | Scoped roles per app/env/action. |
| Cho PR sửa workflow và tự approve release. | Bypass review. | CODEOWNERS and protected environment reviewers. |
| Pin third-party action bằng `@main`. | Upstream code thay đổi không kiểm soát. | Reviewed full commit SHA/digest. |
| `setup-java` cache cả JKS trong workspace. | Private key vào shared cache. | Allowlist cache dirs, temp secret outside workspace. |
| Tải artifact PR về rồi ký prod không kiểm provenance. | Validly signed malware build. | Trusted build and approved commit/digest check. |
| Chạy `set -x` khi materialize secret. | Echo commands/values vào logs. | No shell tracing in privileged steps. |
| Tin masking che base64/URL-encoded variants. | Leak qua transformations. | Do not print secrets; scan logs. |
| In `env` để debug config. | Lộ password/API tokens. | Print only key names/safe status booleans. |
| Passing password in `-PstorePassword`/CLI arg. | Process listing/log leakage. | Restricted env/secret handles; trusted runner. |
| Gitignore file sau khi đã commit rồi coi đã xong. | Git history/forks còn secret. | Incident response and rotation. |
| Để `.jks` trong `$RUNNER_TEMP` nhưng artifact upload toàn temp. | Key lộ qua artifacts. | Output allowlist. |
| Self-hosted runner tồn tại mãi với Keychain unlocked. | Cross-job credential persistence. | Ephemeral/reimage, isolated runner. |
| Bắt lỗi thiếu release JKS bằng debug key fallback. | Production build ký sai identity. | Fail closed and assert signer. |
| Chỉ thấy `BUILD SUCCESSFUL` rồi publish. | Signer/package/version có thể sai. | Verify artifact signature and manifest. |
| Dùng `apksigner verify` để kết luận AAB hỏng. | Nhầm định dạng/công cụ ký. | AAB JAR verification vs APK signature verification. |
| Dùng upload cert SHA-256 để đăng ký API nhận APK từ Play. | API fingerprint mismatch. | Use Play app signing certificate where required. |
| Nhầm upload key và app signing key. | Rotation/recovery sai. | Document two-key Play App Signing model. |
| Mất upload key rồi tự đổi package ID. | User mất update continuity. | Follow Play upload key reset. |
| Mất app signing key tự quản lý mà nghĩ Play reset giải quyết. | Có thể không update được app. | Business continuity and supported key migration planning. |
| Upload signing JKS đã có là đủ để publish. | Play API authorization fail. | Separate publish credential/track permission. |
| Dùng Play publishing service credential để ký APK. | Không có cryptographic private key đúng. | Separate signing and publishing identities. |
| Tải `Apple Distribution.cer` và nghĩ Keychain đã có private key. | Code signing identity missing. | Import key/cert pair or managed signing. |
| Dùng ASC API .p8 làm input `codesign`. | Không phải signing certificate/private key. | P12 + profile for code signing. |
| Dùng APNs p8 làm ASC API key. | Service/key permissions không khớp. | Distinguish APNs, ASC, Store Server APIs. |
| Dùng profile Development để export App Store build. | Export/review bị reject. | Distribution profile method đúng. |
| App extension dùng main app profile. | Mismatch App ID/entitlements. | Per-target capabilities/profile mapping. |
| Tắt entitlement để né Xcode signing error. | App mất chức năng/behavior. | Fix profile/certificate/App ID. |
| P12 import vào default login keychain trên shared runner. | Credential tồn tại qua jobs. | Temporary dedicated Keychain. |
| Tạo Keychain bằng password hardcoded trong shell. | Password lộ source/process args. | Secure integration and ephemeral runner. |
| Không cleanup Keychain/profile sau Xcode export. | Private identity leak. | Always cleanup + teardown/reimage. |
| Fastlane match repo encrypted nhưng password có trong PR. | PR giải mã được P12. | Protected secrets, strict read permissions. |
| Xcode automatic signing mà bỏ kiểm quyền Apple account. | Tool có thể tự tạo/thay signing assets không được kiểm soát. | Scope account rights/audit signing changes. |
| ASC Team Admin API key cho upload đơn giản. | Team-wide unnecessary privileges. | Minimal role/type based on needs. |
| Expired profile được “fix” bằng tắt code signing. | Unsigned/wrong-signed IPA không phát hành. | Regenerate correct profile. |
| Revoke distribution cert mới mà quên extensions/apps liên quan. | Nhiều releases dừng. | Asset dependency inventory. |
| Rotation chỉ đổi tên secret var, không revoke old key. | Credential cũ còn dùng được. | Revoke at provider and audit. |
| Key lộ nhưng chỉ xóa CI log. | Fork/vendor copies và quyền vẫn có. | Revoke/rotate and incident response. |
| Signed artifact bị thay giữa approval và upload. | Release khác đã được phê duyệt. | Hash/provenance check at publishing. |
| Dùng PR workflow để tạo “release manifest” không xác minh. | Untrusted claims về nguồn/artifact. | Trusted attestation and signature verification. |
| Nhúng Play/ASC API token vào APK/IPA. | User có thể trích credential. | Keep server/CI secrets off mobile clients. |
| Không theo dõi certificate/profile expiry. | CI fail vào ngày phát hành. | Alerts and staged rotation rehearsal. |
| Test fake policy pass rồi báo production signing secure. | Không kiểm real CI permissions/provider. | Platform integration acceptance. |
| Report log chứa raw P12/JKS/Keychain dump. | Artifact test thành data breach. | Redacted metadata-only evidence. |

## 30. Checklist phát hành: không rò khóa, không ký nhầm bản

### 30.1. Inventory và custody

- [ ] Có danh mục secret/certificate/key/profile/API identity theo từng app và environment.
- [ ] Asset owner/custodian, purpose, role, expiry, rotation và recovery documented.
- [ ] Public certificate/fingerprint phân biệt rõ private signing key.
- [ ] Không có JKS/P12/P8/password/token được commit trong source/history mới.
- [ ] Lịch sử key từng bị lộ có incident follow-up, không chỉ `.gitignore`.
- [ ] Key không export tùy tiện, có backup/recovery chính sách phù hợp.
- [ ] Signing key khác credential store publish và credential backend.
- [ ] Không cho mobile APK/IPA chứa production API/store private credentials.
- [ ] Có security approval đối với key custody thay đổi.

### 30.2. PR và nguồn code

- [ ] Untrusted PR/fork chạy lint/test mà không có release secrets.
- [ ] Không `pull_request_target`/`workflow_run` chạy untrusted PR code với quyền cao.
- [ ] Branch/tag/release refs được bảo vệ, reviewer policy không do PR tự cấp.
- [ ] Workflows/scripts/build files có CODEOWNERS/review.
- [ ] CI actions pinned reviewed immutable SHAs/digests.
- [ ] PR title/branch/commit metadata không chảy thẳng vào shell source.
- [ ] `GITHUB_TOKEN`/bot token permissions tối thiểu từng job.
- [ ] Cache tách privilege domain, PR artifacts không được promote mù.
- [ ] External dependencies/scripts chạy trong signing job đã review.

### 30.3. Secrets và OIDC

- [ ] Secret chỉ đến **privileged step/job** sau environment approval.
- [ ] OIDC khi hỗ trợ có issuer/audience/subject/ref/environment trust policy.
- [ ] Job có `id-token: write` chỉ nếu cần; provider role vẫn enforce scope.
- [ ] Không giả Google Play/ASC tự dùng cùng OIDC trust provider.
- [ ] Store publishing identity permissions hạn theo app/track/role.
- [ ] Không echo/base64-dump secret, `set -x`, `env` hoặc log process args.
- [ ] Masking là defense in depth, không phải privacy guarantee.
- [ ] Keystore/P12 tạm nằm ngoài output artifacts/cache; file permissions hạn chế.
- [ ] Runner ephemeral hoặc self-hosted isolated/reimaged theo chính sách.
- [ ] Cleanup Keychain/temp files/tokens được kiểm cả success/failure/cancel paths.

### 30.4. Android

- [ ] Phân biệt Play **upload key** và **app signing key**.
- [ ] Android package ID/version code/release variant đúng.
- [ ] Keystore alias, passwords được cấp protected scope; không command line leaks.
- [ ] Gradle debug/test không cần production JKS.
- [ ] Release missing JKS/key/password fail closed, không debug fallback.
- [ ] AAB signed/verifiable bằng tool phù hợp và expected upload fingerprint.
- [ ] APK signature được kiểm riêng bằng `apksigner` khi là APK.
- [ ] API fingerprint cần Play-distributed app signing cert đã được xác minh.
- [ ] Play API credential riêng, app/track permission đúng.
- [ ] Có upload-key reset runbook và key upgrade plan nếu cần.
- [ ] Không mất khả năng cập nhật các kênh phân phối ngoài Play.
- [ ] Signing JKS không xuất hiện trong Gradle build scan/artifacts/cache.

### 30.5. iOS

- [ ] Signing/export chạy trên macOS với Xcode/version phù hợp.
- [ ] P12 có private key, đúng Apple Distribution cert/fingerprint.
- [ ] App ID/Bundle ID/TeamID/profile/entitlements đồng nhất.
- [ ] Extensions/watch targets có profile/capabilities phù hợp.
- [ ] Keychain tạm có lifetime giới hạn, không import vĩnh viễn vào shared runner.
- [ ] Không hardcode Keychain/P12 password, kiểm security CLI args/log risks.
- [ ] Archive/export options hợp Xcode được cài và distribution method.
- [ ] IPA/code signature/entitlements/digest được verify trước upload.
- [ ] ASC .p8 API key tách với signing P12/APNs .p8.
- [ ] ASC API key role/type tối thiểu, JWT ngắn hạn, không logs.
- [ ] Certificate/profile expiration/rotation được theo dõi.
- [ ] Xcode automatic/manual signing behavior không cấp quyền vô tình.
- [ ] Cleanup provisioning profiles/Keychain/private temp files.

### 30.6. Artifacts, publishing và hậu kiểm

- [ ] Exact approved commit/workflow identity đã được kiểm.
- [ ] Build/test/security checks mandatory PASS.
- [ ] Signed output có expected signer identity/app ID/version/capabilities.
- [ ] Artifact SHA-256 digest không thay từ approval tới publishing.
- [ ] Manifest/provenance không chứa secrets và được bảo vệ integrity.
- [ ] Publisher chỉ upload vào đúng app/track/test group.
- [ ] Store processing acceptance được xác nhận, không chỉ CLI exit 0.
- [ ] API credentials bị revoke sau incident/rotation theo runbook.
- [ ] Logs/caches/CI artifacts được scan bằng test-only sentinels.
- [ ] Backend credential không nằm trong client binary.
- [ ] Release audit/secret access logs có retention/ACL và không secret values.
- [ ] Những trường hợp không test thật phải ghi INCONCLUSIVE, không tự báo PASS.

## 31. Câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Vì sao một secret được lưu trong vault vẫn có thể bị lấy khi CI chạy untrusted code?

**Câu 2.** Public certificate khác private signing key thế nào?

**Câu 3.** Chữ ký code có giấu nội dung APK/IPA và bảo vệ backend credentials được nhúng vào không?

**Câu 4.** Ba danh tính cần xác minh khi phát hành một artifact là gì?

**Câu 5.** Tại sao không cấp production signing secret cho pull request từ fork?

**Câu 6.** `pull_request_target` hoặc `workflow_run` nguy hiểm khi kết hợp với hành động nào?

**Câu 7.** Vì sao cần pin third-party actions bằng reviewed SHA/digest thay vì tag mutable?

**Câu 8.** `GITHUB_TOKEN`/bot token cần được giới hạn thế nào ở PR/test jobs?

**Câu 9.** OIDC federation giúp giảm rủi ro nào? Có tự động cho quyền vào Google Play/ASC không?

**Câu 10.** Provider-side OIDC trust policy nên kiểm những claims nào?

**Câu 11.** Base64 keystore có phải encryption không?

**Câu 12.** Vì sao secret masking trong logs không đủ?

**Câu 13.** Workflow release nên materialize signing assets ở giai đoạn nào?

**Câu 14.** Một subscriber PR có thể tạo tag tên `REL-42`, vậy tag name có đủ là bằng chứng release được phê duyệt không?

**Câu 15.** Trên Google Play App Signing, CI giữ khóa nào và Google Play dùng khóa nào ký APK cài trên máy?

**Câu 16.** Certificate fingerprint của upload AAB và APK cài từ Play có cần giống nhau không?

**Câu 17.** Khi ký APK ngoài Play, có thể dùng `jarsigner -verify` làm bằng chứng duy nhất cho mọi APK schemes không?

**Câu 18.** Vì sao Android release signing thiếu keystore phải fail thay vì dùng debug key?

**Câu 19.** Upload keystore đúng có đồng nghĩa có quyền gọi Play Developer API publish không?

**Câu 20.** Mất Android upload key khi có Play App Signing xử lý thế nào? Khác mất app signing key tự quản lý ra sao?

**Câu 21.** `.cer` Apple Distribution và `.p12` chứa private key khác nhau ở điểm nào?

**Câu 22.** Provisioning profile phụ thuộc những yếu tố nào để hợp lệ cho iOS App Store export?

**Câu 23.** Vì sao macOS CI cần Keychain tạm/runner cô lập thay vì dùng default login Keychain lâu dài?

**Câu 24.** Nếu dùng `security import` với password trong CLI args, nguy cơ gì?

**Câu 25.** `xcodebuild archive` thành công đã chứng minh Apple App Store Connect chấp nhận IPA chưa?

**Câu 26.** ASC API `.p8` có thể thay Apple Distribution P12 trong `codesign` không?

**Câu 27.** ASC API team key khác individual key về blast radius/capabilities thế nào?

**Câu 28.** APNs p8 có thay được ASC API p8 không?

**Câu 29.** Một iOS app extension thiếu đúng provisioning profile; có thể tắt entitlements để build xanh không?

**Câu 30.** Vì sao chỉ mã hóa `fastlane match` repository không đủ để bảo mật khi password nằm trong PR job?

**Câu 31.** Một release artifact có digest khác approved manifest, cần làm gì?

**Câu 32.** Có nên cache `$RUNNER_TEMP` chứa P12/JKS để tiết kiệm thời gian CI không?

**Câu 33.** Phân biệt key expiration, key loss và key compromise.

**Câu 34.** ASC API private key bị in vào logs; chỉ thu hồi JWT hiện tại có đủ không?

**Câu 35.** Nếu iOS profile hết hạn trong 28 ngày và cảnh báo ở ngưỡng 30 ngày, kết quả là gì?

**Câu 36.** Với 42 signing jobs/tháng, secret hiện diện 60 phút/job vs 8 phút/job, giảm bao nhiêu phút và phần trăm?

**Câu 37.** Tại sao đưa `PLAY_PUBLISH_CRED` vào Android `BuildConfig` không phải biện pháp bảo mật?

**Câu 38.** Nêu ít nhất sáu trường an toàn trong release manifest và sáu trường **không** nên đưa vào manifest.

**Câu 39.** Tại sao unit test predicate `mayAccessProductionSigning` chưa đủ chứng minh toàn bộ CI secure?

**Câu 40.** Nêu quy trình release tối thiểu từ source review đến store upload mà không làm lộ secret.

### 31.2. Đáp án và lý giải

1. Vault bảo vệ lúc lưu, nhưng khi job được phép đọc secret, mọi code chạy trong job có thể truy cập env/file/runtime value. Nếu PR sửa script thì có thể exfiltrate trước cleanup.
2. Certificate chứa public key/metadata dùng verify/định danh; private key mới tạo được signature. Công bố certificate không đồng nghĩa công bố private key.
3. Không. Code signing giúp integrity/identity trong distribution chain; binary/resources vẫn có thể được phân tích. Backend secrets không được embed vào client.
4. **Source commit/ref identity**, **trusted builder/workflow identity**, **signing/publishing identity** (signer và store API permissions tách nhau khi cần).
5. Fork PR có thể điều khiển build scripts/dependencies; trao secret nghĩa cho code không tin cậy quyền đọc ký/phát hành, dù CI UI che chuỗi khi log.
6. Checkout và **execute untrusted PR code** trong privileged context với secrets/write-token. Dùng PR validation không privileged và gate release tách biệt.
7. Tag mutable có thể chuyển tới code mới, làm thay đổi logic privileged job mà không có review. Pin SHA/digest cụ thể đã audit, có process update.
8. Đặt `permissions: contents: read` hoặc tối thiểu cần thiết theo job; không cấp write/admin khi chỉ checkout/build/test.
9. OIDC cho CI đổi identity token thành cloud credential ngắn hạn thay key JSON lâu năm khi provider hỗ trợ. **Không** tự tạo authorization Apple/Google Play; store API có cơ chế auth riêng.
10. Issuer, audience, subject/repo, protected ref/tag, environment, workflow identity, thời hạn token và các claims provider hỗ trợ.
11. Không. Base64 hoàn toàn đảo ngược được, chỉ biểu diễn bytes. JKS/P12 phải được bảo vệ như secrets dù password.
12. Mask không che mọi biến thể: base64, URL-encoding, substrings, file output, transformed tokens, crash/third-party logs. Không log secret từ đầu.
13. Sau source/ref review, protected environment approval và trong isolated signing job; chỉ giữ trong lifetime ngắn và xóa/reimage sau.
14. Không. Tag name không đủ; tag/ref protection, commit SHA, workflow review và approval/trusted identity mới quyết định.
15. CI dùng **upload private key** ký AAB; Google Play dùng **app signing key** quản lý để ký APK phân phối.
16. Không bắt buộc giống khi hai keys khác nhau. API cần fingerprint của identity thực dùng (ví dụ Play-distributed APK), kiểm Play Console.
17. Không. APK signature schemes cần công cụ `apksigner verify`; AAB/JAR-style signature là luồng khác. Kiểm đúng artifact type.
18. Debug key không là registered upload identity; release có thể sai provenance/signature và bị Play reject. Fail closed để không xuất artifact mạo danh bản prod.
19. Không. Signing credential khác publisher API authorization. Play Console/API principal phải có quyền app/track.
20. Play App Signing hỗ trợ quy trình **upload-key reset**; private app signing key do Play giữ. Nếu tự giữ app signing key ngoài mô hình này mà mất, update continuity có thể bị ảnh hưởng nghiêm trọng.
21. `.cer` thường public certificate; `.p12` có thể chứa signing private key + certificate, được bảo vệ bằng password. `codesign` cần private key tương ứng.
22. App ID/Bundle ID, Team, distribution method, certificate, entitlements/capabilities, profile validity; extensions có thể cần profiles riêng.
23. Signing identity trong default shared Keychain có thể bị job khác truy cập hoặc tồn tại lâu; temporary Keychain + ephemeral runner giảm persistence risk và có cleanup/audit.
24. Một số `security` CLI args có thể lộ qua process listing/debug logs hoặc shell tracing; dùng isolated runner và approved secure signing integration, không hardcode passwords.
25. Chưa. Export/signing/profile checks, App Store Connect processing và role/track acceptance vẫn có thể fail; phải kiểm actual upload status.
26. Không. ASC API .p8 tạo JWT cho API; Distribution private key/cert + profile để code-sign.
27. Team key role có thể áp dụng nhiều apps, tăng blast radius; individual key gắn user access/endpoint restrictions. Chọn quyền hẹp nhất hỗ trợ tác vụ.
28. Không tự thay được. APNs key dùng Apple Push Notification service, ASC API key dùng App Store Connect; đều có thể .p8 nhưng purpose/permissions khác.
29. Không. Phải sửa Team/App ID/profile/entitlements đúng capability; tắt entitlements có thể phá chức năng.
30. Nếu PR có `MATCH_PASSWORD` hoặc quyền đọc encrypted assets thì PR có thể giải mã nội dung. Cần secret access/protected runner boundaries.
31. Stop publish, điều tra artifact substitution/rebuild/cache/provenance; chỉ cho phép khi correct approved digest và signer/identity.
32. Không. Temp có thể chứa private keys/passwords và shared cache có khả năng bị đọc/poison. Chỉ cache allowlisted nonsecret build dependencies.
33. Expiration là validity hết hạn và cần renew; loss là không còn key (chưa chắc lộ); compromise là có bằng chứng/nghi ngờ người không phép có quyền dùng key, cần containment/revocation/audit.
34. Không. ASC API private key còn dùng ký JWT mới cho tới khi bị revoked; revoke key tại Apple, rotate, audit activity/logs và update vault.
35. **Cảnh báo ngay** vì \(28\le30\); profile chưa chắc expired nhưng cần plan renew/test cutover.
36. Baseline \(42\times60=2\,520\) phút; mới \(42\times8=336\) phút; giảm \(2\,184\) phút, khoảng \(86{,}67\%\). Đây không là tỷ lệ giảm risk tương đương.
37. APK/IPA có thể bị reverse-engineer; `BuildConfig` nằm trong client binary, không phải vault. Publish credential ở trusted CI/server.
38. Có thể có release ID, source SHA, workflow name, artifact SHA-256, public certificate fingerprint, bundle/package ID, version/build number, approved target track. **Không** để JKS, P12, P8, key/store password, raw API token/JWT, vault private key, environment dump.
39. Predicate test chỉ kiểm function với synthetic fields; actual security nằm ở CI branch/environment rules, provider OIDC trust, runner isolation, logging/artifact behavior và store API permissions; cần integration/device/provider tests.
40. Review source/workflows → protected ref/tag → test checks → environment approval → fetch scoped secrets trong ephemeral signing runner → sign/verify exact artifact → manifest/digest/provenance → publish bằng separate store API identity vào đúng track → monitor/audit → cleanup/rotation.

## 32. Nguồn chính thức và giới hạn áp dụng

### 32.1. Android và Google Play

- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): Android upload/app signing keys, certificate fingerprints, Play App Signing, upload key reset, signing và APK/AAB distribution.
- [Android Developers — Prepare your app for release](https://developer.android.com/studio/publish/preparing): signing keys, release build requirements và distribution readiness.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): Android App Bundle creation/distribution concepts và Play-generated APKs.
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner): APK signature verification, `--print-certs` và supported signature schemes.
- [Android Developers — Configure your build](https://developer.android.com/build): Android Gradle Plugin, build types/flavors và signing configuration liên quan.
- [Google Play Developer API — Getting started](https://developers.google.com/android-publisher/getting_started): service authentication, app publishing API setup và Play Console permission constraints.
- [Google Play Console Help — App signing](https://support.google.com/googleplay/android-developer/answer/9842756): Play App Signing key custody/upgrade, upload certificate và reset processes.
- [Google Cloud IAM — Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation): short-lived cloud credentials, external OIDC trust và provider audience/attribute mapping.

### 32.2. Apple Developer, Xcode và App Store Connect

- [Apple Developer — Create, export, and delete signing certificates](https://developer.apple.com/help/account/certificates/create-certificates): signing identity/certificate lifecycle; private key custody ở đúng Keychain.
- [Apple Developer — Create an App Store provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/): profile/certificate/App ID mapping và automatic signing.
- [Apple Developer — Create a development provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-a-development-provisioning-profile/): development devices, certificates và profiles.
- [Apple Developer — Regenerate/edit provisioning profiles](https://developer.apple.com/help/account/provisioning-profiles/edit-download-or-delete-profiles/): profile updates và expiration.
- [Apple Developer — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases): archive, signing, TestFlight/App Store workflow.
- [Apple Developer — Building your app from the command line](https://developer.apple.com/documentation/xcode/building-your-app-from-the-command-line): `xcodebuild` archive/export và options theo toolchain.
- [Apple Developer — Creating API Keys for App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi/creating-api-keys-for-app-store-connect-api): team/individual API keys, private `.p8`, role và revocation.
- [Apple Developer — Generating tokens for API requests](https://developer.apple.com/documentation/appstoreconnectapi/generating-tokens-for-api-requests): JWT signed with ASC API key, key ID, issuer và expiry requirements.
- [Apple Developer — App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi): API capabilities và supported scopes, không thay code-signing.
- [Apple Developer — Create a private key to access a service](https://developer.apple.com/help/account/keys/create-a-private-key): APNs/service keys và việc `.p8` không đồng nghĩa signing identity.
- [fastlane — match](https://docs.fastlane.tools/actions/match/): certificate/profile management qua encrypted storage, password và CI permission considerations.
- [fastlane — setup_ci](https://docs.fastlane.tools/actions/setup_ci/): CI keychain/config setup của fastlane, cần kiểm runner isolation.

### 32.3. CI security, OIDC và supply chain

- [GitHub Docs — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): permissions, secret handling, untrusted PR, cache/artifact và actions security.
- [GitHub Docs — Script injections](https://docs.github.com/en/actions/concepts/security/script-injections): tránh nội suy dữ liệu PR/issue/branch vào shell source.
- [GitHub Docs — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): pitfalls của privileged pull request workflows và execute untrusted code.
- [GitHub Docs — Using secrets in GitHub Actions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions): repository/environment secrets, masking và injection scopes.
- [GitHub Docs — OpenID Connect with reusable workflows](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-with-reusable-workflows): job identity, workflow trust conditions và cloud short-lived access.
- [GitHub Docs — Permissions for GITHUB_TOKEN](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication): setting least privileges cho workflows/jobs.
- [GitLab Docs — CI/CD variables](https://docs.gitlab.com/ci/variables/): protected/masked/hidden/file-type variables và limitations.
- [GitLab Docs — ID token authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/): OIDC identity tokens dành cho cloud secrets integration.
- [SLSA — Supply-chain security framework](https://slsa.dev/): build provenance, verified builder, artifact integrity.
- [OpenSSF Scorecard](https://scorecard.dev/): checks trên repo, dependencies và CI supply-chain posture.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security standards, tránh embed secrets vào app packages.
- [NIST SP 800-57 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycle, rotation/revocation và custody.

### 32.4. Giới hạn và cảnh báo khi đưa ví dụ vào production

1. **Đây là bài Knowledge STEP 4**, không tạo/chạy workflow thật, không thực thi Gradle/`xcodebuild`, không nhập private keys, không kết nối Google Play/ASC hay chạy vòng Content QA STEP 6. Các sample chỉ mang mục đích học tập.
2. `APP-101`, `PR-17`, `REL-42`, file references, `FINGERPRINT_UPLOAD_TEST_01` và secret IDs đều **là giả**. Không dùng chúng để tạo key thực hoặc log secrets production.
3. GitHub Actions YAML dùng symbolic action versions như `@v4` để dễ đọc; **production nên pin reviewed full SHA**, cập nhật theo official action versions. GitHub/GitLab permissions, environment approval và default `pull_request_target` policies có thể đổi qua thời gian; kiểm tài liệu live của provider và repository settings.
4. **OIDC** có thể thay key JSON dài hạn để truy cập cloud secret managers nếu service hỗ trợ. Không mặc định Google Play Developer API hoặc App Store Connect sử dụng cùng cloud federation; store-specific credentials cần policy riêng.
5. **Keychain import trên macOS** cần xử lý tool behavior và password arguments cẩn thận; pseudocode ở bài không tự mã hóa password, không khẳng định `security` CLI tuyệt đối ẩn đối số. Hạn chế runner/process/permission là defense-in-depth.
6. **Android Gradle signing sample** là fragment và có caveat configuration cache/lifecycle; phải triển khai fail-closed at release, không để signing config rỗng hoặc debug fallback. Version JDK/AGP/Gradle/OkHttp không mặc định.
7. **AAB** ký bằng upload key trong Play App Signing; **APK installed** có thể ký bằng Play app signing key. Phép verify phải theo đúng artifact type, không dùng `apksigner` cho AAB. Với kênh ngoài Play, key custody khác.
8. **iOS Distribution P12** chứa private key nếu export đúng; `.cer` một mình không đủ. Provisioning profiles/entitlements và App Store Connect API key có mục đích riêng; toolchain/export options có thể đổi theo Xcode releases, kiểm `xcodebuild -help` và tài liệu Apple.
9. Apple **team API keys** có quyền trên nhiều apps theo role, individual keys có hạn chế khác; thực tế role/endpoint capability phải được kiểm theo developer account hiện hành, không đoán API access từ tên file `.p8`.
10. CI access control không được đánh giá chỉ bằng việc secret masked. Một script đã được cấp quyền có thể phát tán private key trước cleanup; cần trusted ref, least privilege, ephemeral isolation và audit.
11. Ví dụ `42 jobs×60/8 phút` đo **lifetime tổng cộng trong fixture**, không chứng minh giảm tương ứng xác suất compromise hoặc energy cost.
12. Store key loss/compromise có thể ảnh hưởng update continuity và nhiều apps/targets; áp dụng platform reset/upgrade/reissue processes đúng, không tự tạo/revoke key thật trong bài lab.
13. Không có test thực ở App Store Connect/Google Play, runner macOS và OIDC provider nên production end-to-end permissions/signing/cleanup phải được đánh dấu **NOT TESTED/INCONCLUSIVE** tới khi đội dự án xác minh.

## 33. Tổng kết: ký đúng artifact bằng đúng khóa, trong đúng môi trường

### 33.1. Sáu nguyên tắc nhớ lâu

1. **Quản lý quyền trước khi quản lý password:** production signing secret không được cấp cho PR code, kể cả khi secret store đã mã hóa và CI có masking.
2. **Không nhầm các loại credential:** Android upload key ≠ Play app signing key ≠ Play publish identity; Apple Distribution P12 ≠ provisioning profile ≠ ASC API .p8 ≠ APNs .p8.
3. **Secret chỉ xuất hiện ở bước cần thiết:** protected refs, environment approval, OIDC/secret manager scoped access, isolated runner và cleanup có audit.
4. **Chữ ký phải đi cùng provenance:** commit được review, trusted builder, exact artifact SHA-256, expected certificate/entitlements và store track đúng.
5. **Lên lịch rotation/recovery từ đầu:** expiry, key loss và key compromise có quy trình khác nhau; reset upload key không tự đổi Play app signing key.
6. **Không báo PASS khi chưa kiểm store/runner thật:** unit policy tests hữu ích nhưng cần integration/acceptance checks với giả lập credentials và môi trường được phép.

### 33.2. Chuỗi quyết định tối thiểu

~~~mermaid
flowchart TD
    SOURCE[PR or release source] --> TRUST{Approved protected source?}
    TRUST -->|No| TEST[Low-privilege lint/test, no release secrets]
    TRUST -->|Yes| GATE{Environment release approval?}
    GATE -->|No| TEST
    GATE -->|Yes| AUTH[Scoped secret manager / OIDC access]
    AUTH --> SIGN{Android or iOS?}
    SIGN -->|Android| AAB[Sign AAB with registered upload key]
    SIGN -->|iOS| IPA[Use Distribution identity and matching profile]
    AAB --> VERIFY[Verify signer, source, artifact digest]
    IPA --> VERIFY
    VERIFY --> ALLOW{Exact approved artifact and permissions?}
    ALLOW -->|No| BLOCK[Stop, investigate and cleanup]
    ALLOW -->|Yes| PUBLISH[Separate store API auth + staged rollout]
    PUBLISH --> AUDIT[Audit release, monitor, cleanup and rotate]
~~~

### 33.3. Câu hỏi trước khi bấm “Release”

~~~text
Who approved this source commit and workflow?
Could a fork PR or third-party action read the signing secret?
Which key/certificate signs this exact AAB or IPA?
Do the profile, Team ID, entitlements and package ID match?
Which API identity can upload to which store/app/track?
Does the artifact digest equal the approved manifest?
Are logs, cache, artifacts and runner temp free of credentials?
Can we rotate/revoke/recover each key if an incident occurs?
~~~

**Kết luận:** quản lý secret, chứng chỉ và khóa ký trong CI không phải thao tác dán password vào một file YAML rồi chạy Gradle/Xcode. Một pipeline phát hành Android/iOS an toàn phải **biết nguồn code nào đủ tin, xác minh chính xác signing identity và publishing authority, chỉ cấp quyền private key cho runner được phê duyệt trong thời gian cần thiết, kiểm artifact sau ký, theo dõi hết hạn và có kế hoạch khôi phục khi mất hoặc lộ khóa**. Khi phân tách PR validation và production release, giới hạn store API roles, dùng công cụ ký đúng nền tảng và lưu audit sạch secret, nhóm có thể phát hành liên tục **mà không biến hệ thống CI thành nơi phát tán quyền ký hoặc tạo ra một bản phát hành không đúng nguồn đã được phê duyệt**.
