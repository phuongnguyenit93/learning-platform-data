# Tự động hóa build, phát hành bản beta và xử lý phản hồi thực tế

## 1. Từ dự án Unity trên máy cá nhân đến bản beta có thể kiểm chứng

Một nhóm làm game Unity có thể chạy tốt trong Editor nhưng vẫn gặp lỗi khi đóng gói cho Android hoặc iOS: Scene bị thiếu trong build, Addressables catalog không cùng phiên bản, ký ứng dụng sai cấu hình, save cũ không tương thích, hoặc một thay đổi UI khiến người chơi không thể hoàn thành màn hướng dẫn. Khi build thủ công, nhóm khó biết chính xác binary nào được gửi cho tester và khó tái tạo lỗi từ phản hồi.

**Tự động hóa build và beta release** biến quá trình phát hành thành một chuỗi bước có thể lặp lại: lấy đúng source revision, kiểm tra cấu hình, chạy test, build Player, lưu artifact cùng metadata, phân phối cho một nhóm thử nghiệm, thu thập crash/feedback, phân loại vấn đề rồi quyết định tiếp tục, rollback hay phát hành hotfix.

Bài thuộc chương **Thực hành tổng hợp** của module `GAME_UNITY`: phát triển và phát hành game bằng Unity; tổ chức Scene, GameObject/Prefab; lập trình hành vi C# với MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Nội dung kết nối các công việc này thành một quy trình sản phẩm.

### Sau bài học, bạn có thể

1. Phân biệt build local, CI build, candidate build và bản beta đã phân phối.
2. Chuẩn hóa version, build number, application identifier, Scene list, Addressables content version và source revision.
3. Viết Editor build method có kiểm tra đầu vào, gọi `BuildPipeline.BuildPlayer` và báo lỗi rõ cho CI.
4. Thiết kế pipeline gồm validate, test, build, package, archive, distribute, monitor và triage.
5. Quản lý signing credentials, Unity license và CI secrets đúng cách.
6. Phân phối beta theo nhóm nhỏ, theo dõi crash-free sessions, startup, performance và nhiệm vụ cốt lõi.
7. Thu feedback có cấu trúc, gắn với build/device/scene và bảo vệ dữ liệu người thử.
8. Đưa ra quyết định tiếp tục rollout, dừng phân phối, rollback hoặc hotfix dựa trên release gates.
9. Duy trì khả năng tái tạo bản phát hành và điều tra sự cố sau khi tester cập nhật ứng dụng.

**Phạm vi phiên bản:** Unity Build Profiles, Player Settings, Addressables, Test Framework và cách phân phối beta thay đổi theo phiên bản Unity, package và nền tảng. Ví dụ dùng API Editor phổ biến; cần kiểm API thực tế trong project. Bài không giả định một CI provider, store hay dịch vụ telemetry cụ thể.

## 2. Vòng đời phát hành beta

Một beta release tốt có thể truy ngược từ phản hồi của tester tới binary, cấu hình, commit, test results và content catalog đã tạo ra nó.

```mermaid
flowchart TD
    Change[Code / scenes / assets / config] --> Validate[Validate project + dependencies]
    Validate --> Tests[EditMode / PlayMode / static checks]
    Tests --> Build[Build Player + content]
    Build --> Package[Package + symbols + manifest]
    Package --> Gate{Release gates}
    Gate -->|Fail| Fix[Fix source/config and rebuild]
    Fix --> Validate
    Gate -->|Pass| Beta[Distribute to internal beta cohort]
    Beta --> Monitor[Crash / performance / gameplay telemetry]
    Monitor --> Feedback[Tester feedback + reproduction]
    Feedback --> Triage[Classify severity and owner]
    Triage --> Decision{Release decision}
    Decision -->|Continue| Expand[Expand beta cohort]
    Decision -->|Stop| Hold[Pause rollout / disable feature]
    Decision -->|Fix| Hotfix[Build and verify hotfix]
    Expand --> Monitor
    Hotfix --> Validate
```

| Giai đoạn | Đầu vào | Đầu ra cần lưu |
| --- | --- | --- |
| **Validate** | Source revision, Unity version, project settings | Validation report, dependency/version manifest |
| **Test** | Candidate source + test data | EditMode/PlayMode/device test results |
| **Build** | Validated source, target, defines, signing config | Player binary, Addressables content, symbols |
| **Package** | Build output + metadata | Immutable artifact bundle + checksum |
| **Distribute** | Approved candidate | Beta channel, release notes, tester cohort |
| **Monitor** | Sessions, crashes, feedback | Dashboard, alerts, incident records |
| **Triage** | Evidence and reproduction | Severity, owner, fix/rollback decision |
| **Release** | Gates passed and approval | Expanded rollout or production candidate |

**Một lần build có một danh tính duy nhất.** Nếu tester báo lỗi ở build 105, nhóm phải biết build 105 được tạo từ commit nào, Unity version nào, content catalog nào và binary hash nào. Không ghi đè file `beta.apk` bằng binary mới mà vẫn giữ tên/version cũ.

## 3. Phân biệt version, build number và content version

Các trường này trả lời những câu hỏi khác nhau:

| Trường | Ví dụ | Vai trò |
| --- | --- | --- |
| **Product version** | `0.8.0-beta.3` | Nhãn người dùng/tester nhìn thấy, thể hiện dòng phát hành. |
| **Build number** | `105` | Số tăng đơn điệu cho từng artifact/target theo quy ước dự án. |
| **Source revision** | `a1b2c3d4` | Commit/tag tạo binary. |
| **Artifact hash** | SHA-256 | Xác định chính xác file đã được build/phân phối. |
| **Application identifier** | `com.studio.game` | Danh tính app trên nền tảng; phải nhất quán giữa signing/store/channel. |
| **Addressables content version** | `content-42` | Xác định catalog/bundles tương thích với Player và nội dung từ xa. |
| **Save schema version** | `3` | Phiên bản cấu trúc dữ liệu save, độc lập với version của app. |
| **Backend/API version** | `api-v7` | Tương thích với dịch vụ online nếu game có backend. |

**Không dùng một số build để thay thế mọi version.** Một Player binary có thể dùng content catalog mới hơn mà không đổi executable; save schema cũng có thể cần migration dù app version chỉ tăng patch.

### Quy tắc tăng số

- Product version theo chính sách sản phẩm: major/minor/patch hoặc beta label.
- Android `versionCode` phải tăng theo yêu cầu phân phối Android; iOS `CFBundleVersion`/build number phải theo quy tắc của pipeline/store.
- Build number cần duy nhất trong phạm vi app + platform/channel mà nhóm chọn.
- Content catalog phải có version/hash riêng và được publish theo thứ tự tương thích.
- Không tái sử dụng build number đã phát cho tester, kể cả khi artifact bị thu hồi.

### Manifest minh họa

```json
{
  "product": "WorldRunner",
  "productVersion": "0.8.0-beta.3",
  "buildNumber": 105,
  "channel": "internal-beta",
  "sourceRevision": "a1b2c3d4",
  "unityVersion": "2022.3.x",
  "target": "Android",
  "architecture": ["ARM64"],
  "scriptingBackend": "IL2CPP",
  "applicationIdentifier": "com.studio.worldrunner",
  "addressablesContentVersion": "content-42",
  "saveSchemaVersion": 3,
  "artifactSha256": "<computed-after-build>",
  "buildUtc": "2026-12-15T08:30:00Z"
}
```

Đây là schema ví dụ. `artifactSha256` phải được tính từ artifact cuối sau khi build, không điền bằng một giá trị dự kiến trước đó. Không đưa signing secrets, token, thông tin tài khoản hoặc dữ liệu cá nhân của tester vào manifest.

## 4. Chuẩn hóa project trước khi bật CI

Một pipeline chỉ tự động hóa được những gì project đã định nghĩa rõ. Trước khi viết script, thống nhất:

- Unity Editor version chính xác và package dependencies đã khóa.
- Render Pipeline, scripting backend, API compatibility, managed stripping và graphics APIs theo target.
- Scene list và thứ tự Scene được build.
- Scripting defines cho Development/Beta/Release, không để QA flags lọt vào production.
- Addressables groups, profiles, remote load paths, catalog version và quy trình build content.
- Application identifier, display name, icons, orientation, permissions và platform capabilities.
- Save schema, migration policy và dữ liệu mặc định cho cài mới/nâng cấp.
- Test assemblies, test scenes, fixture data và device matrix.
- Signing identity/provisioning profile/keystore được quản lý ngoài source.

### Kiểm tra Scene list

Scene được mở trực tiếp trong Editor có thể không nằm trong danh sách build. Một smoke test nên kiểm tra **các Scene bắt buộc** có trong `EditorBuildSettings.scenes` và enabled. Nếu project dùng Build Profiles API ở Unity version mới hơn, đưa profile vào validation contract thay vì giả định `EditorBuildSettings` phản ánh toàn bộ cấu hình.

### Giữ cấu hình theo môi trường

| Cấu hình | Internal beta | External beta | Production |
| --- | --- | --- | --- |
| Logging | Có thể verbose, nhưng không log secrets | Hạn chế, có mã sự kiện | Tối thiểu và theo privacy policy |
| Debug menu | QA-only, gated | Tắt hoặc quyền tester cụ thể | Tắt |
| Backend | Staging/test account | Beta backend hoặc dữ liệu tách biệt | Production |
| Ads/IAP | Sandbox/test products | Sandbox hoặc test track | Store production |
| Feature flags | Có thể bật thử nghiệm | Cohort-based | Chỉ feature đã duyệt |
| Content | Test catalog | Beta catalog | Catalog production đã kiểm |

Không chỉ dựa vào `#if DEVELOPMENT_BUILD` để bảo vệ mọi tính năng QA. Cấu hình backend, entitlement và feature flags phải có kiểm soát ở server khi chức năng liên quan quyền lợi hoặc giao dịch.

## 5. Tự động hóa Player build bằng Editor script

Unity cung cấp `BuildPipeline.BuildPlayer` để tạo Player từ Editor process. Script build nên:

1. Đọc tham số build do CI truyền vào.
2. Kiểm tra target, output path, version và danh sách Scene.
3. Kiểm tra cấu hình app và các điều kiện bắt buộc.
4. Gọi build API và đọc `BuildReport`.
5. Thoát với lỗi nếu build thất bại hoặc có validation error.
6. In ra metadata cần cho CI archive.

### `Assets/Editor/BuildAutomation.cs`

```csharp
using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Studio.Build
{
    public static class BuildAutomation
    {
        private static string Arg(string name, string fallback = null)
        {
            string[] args = Environment.GetCommandLineArgs();
            string prefix = "-" + name + "=";
            string value = args.FirstOrDefault(
                x => x.StartsWith(prefix, StringComparison.Ordinal));
            return value == null ? fallback : value.Substring(prefix.Length);
        }

        public static void BuildAndroid()
        {
            Build(
                BuildTarget.Android,
                Arg("outputPath", "Build/Android/WorldRunner.apk"));
        }

        public static void BuildWindows64()
        {
            Build(
                BuildTarget.StandaloneWindows64,
                Arg("outputPath", "Build/Windows/WorldRunner.exe"));
        }

        public static void BuildIOS()
        {
            Build(
                BuildTarget.iOS,
                Arg("outputPath", "Build/iOS/WorldRunner-Xcode"));
        }

        private static void Build(BuildTarget target, string outputPath)
        {
            if (string.IsNullOrWhiteSpace(outputPath))
                throw new BuildFailedException("outputPath is required.");

            string[] scenes = EditorBuildSettings.scenes
                .Where(scene => scene.enabled)
                .Select(scene => scene.path)
                .ToArray();

            if (scenes.Length == 0)
                throw new BuildFailedException(
                    "No enabled scenes are configured for this build.");

            string projectRoot =
                Directory.GetParent(Application.dataPath).FullName;

            foreach (string scene in scenes)
            {
                string absoluteScenePath =
                    Path.GetFullPath(Path.Combine(projectRoot, scene));
                if (!File.Exists(absoluteScenePath))
                    throw new BuildFailedException(
                        "Build scene does not exist: " + scene);
            }

            string appId = PlayerSettings.applicationIdentifier;
            if (string.IsNullOrWhiteSpace(appId) ||
                appId.Contains("DefaultCompany") ||
                appId.Contains("ProductName"))
            {
                throw new BuildFailedException(
                    "Application Identifier is not release-ready.");
            }

            string version = Arg("productVersion", PlayerSettings.bundleVersion);
            if (string.IsNullOrWhiteSpace(version))
                throw new BuildFailedException("Product version is required.");

            PlayerSettings.bundleVersion = version;

            string combinedOutputPath = Path.IsPathRooted(outputPath)
                ? outputPath
                : Path.Combine(projectRoot, outputPath);
            string fullOutputPath = Path.GetFullPath(combinedOutputPath);
            string outputDirectory = Path.GetDirectoryName(fullOutputPath);
            if (string.IsNullOrEmpty(outputDirectory))
                throw new BuildFailedException("Invalid output directory.");

            Directory.CreateDirectory(outputDirectory);

            var options = new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = fullOutputPath,
                target = target,
                options = BuildOptions.None
            };

            Debug.Log(
                $"[BUILD] target={target}; version={version}; " +
                $"appId={appId}; sceneCount={scenes.Length}");

            BuildReport report = BuildPipeline.BuildPlayer(options);
            BuildSummary summary = report.summary;

            Debug.Log(
                $"[BUILD] result={summary.result}; " +
                $"size={summary.totalSize}; duration={summary.totalTime}; " +
                $"errors={summary.totalErrors}; warnings={summary.totalWarnings}");

            if (summary.result != BuildResult.Succeeded ||
                summary.totalErrors > 0)
            {
                throw new BuildFailedException(
                    $"Player build failed: {summary.result}");
            }

            bool outputExists = target == BuildTarget.iOS
                ? Directory.Exists(fullOutputPath)
                : File.Exists(fullOutputPath);
            if (!outputExists)
            {
                throw new BuildFailedException(
                    "Expected Player output was not created: " + fullOutputPath);
            }
        }
    }
}
```

### Những điều cần hoàn thiện theo project

- Ví dụ lấy Scene từ `EditorBuildSettings.scenes`. Với project dùng Build Profiles, cần chọn/validate profile chính xác theo Unity version và build target.
- `BuildTarget.iOS` thường tạo **thư mục Xcode project**, không phải một file `.ipa`; packaging/signing cuối cần bước Xcode phù hợp.
- Android APK và AAB có cấu hình khác nhau. Chọn `EditorUserBuildSettings.buildAppBundle` hoặc workflow tương ứng của Unity version trước khi gọi build, rồi kiểm đúng output artifact.
- Script mẫu chưa thiết lập versionCode/build number, signing, scripting backend, keystore hoặc Addressables profile. Các trường đó cần được set/validate ở project configuration và pipeline có kiểm soát.
- `PlayerSettings.bundleVersion` thay đổi trạng thái Editor trong build process. CI nên chạy trên checkout/build workspace riêng, không commit ngược thay đổi tự sinh.
- Nếu build thất bại, `BuildReport` cần được lưu cùng log và CI phải dừng; không phát hành file output cũ còn sót trong thư mục build.

## 6. Chạy build trong CI bằng batch mode

Một lời gọi mẫu cho Android:

```powershell
Unity.exe -batchmode -nographics -quit -projectPath "C:/agent/work/WorldRunner" -executeMethod Studio.Build.BuildAutomation.BuildAndroid -productVersion=0.8.0-beta.3 -outputPath="C:/agent/work/Build/Android/WorldRunner.apk" -logFile "C:/agent/logs/unity-build.log"
```

Trên Linux/macOS, executable và đường dẫn khác. CI cần kiểm exit code của Unity process và lưu log khi lỗi. `-quit`/`-batchmode` không thay cho việc kiểm `BuildReport`; `-nographics` chỉ dùng nếu workflow/package không cần graphics device trong Editor build step.

### Nguyên tắc agent build

- Dùng workspace tách biệt hoặc checkout sạch cho mỗi job.
- Cài đúng Unity Editor version và module Android/iOS/Windows tương ứng.
- Cài package qua lock file và cache có key theo Editor/package/target.
- Không cho hai job cùng sửa một thư mục `Library` hoặc cùng ghi output path.
- Giới hạn concurrency để không hết disk/RAM hoặc tranh license.
- Đặt timeout và lưu Editor log, test results, build report.
- Kiểm output mới được tạo trong job hiện tại; không nhặt binary từ lần chạy trước.

### iOS build cần môi trường phù hợp

Build iOS project có thể cần macOS/Xcode và bước archive/export riêng. Một Windows CI agent không thể thay thế toàn bộ bước ký và đóng gói iOS. Pipeline nên tách:

1. Unity build tạo Xcode project.
2. macOS agent kiểm Xcode version, signing identity và provisioning.
3. Xcode archive/export tạo `.ipa` theo cấu hình.
4. Kiểm bundle identifier, entitlements, provisioning và artifact.

## 7. Pipeline tổng quát: validate → test → build → archive

Một pipeline tối thiểu có thể viết theo YAML của CI provider bất kỳ; ví dụ dưới đây là **pseudocode**, không phải file cấu hình dùng trực tiếp:

```yaml
stages:
  - validate
  - test
  - build
  - package
  - distribute

validate:
  checkout:
    clean: true
  verify:
    - Unity editor version
    - package lock and required modules
    - scene list and application identifier
    - Addressables profile and content version
    - no unresolved merge markers

test:
  run:
    - edit mode tests
    - play mode tests
    - static content checks
    - target-specific smoke tests when available
  publish:
    - junit results
    - logs and test summary

build:
  run:
    - build addressables content when required
    - build player for one target
    - validate BuildReport and output
  publish:
    - player artifact
    - symbols
    - build manifest
    - checksums

package:
  verify:
    - application identifier and version
    - architecture and signing
    - content catalog compatibility
    - artifact hash

distribute:
  condition: approved beta candidate
  upload:
    - immutable artifact
    - release notes
    - tester instructions
```

### Tách job theo mục đích

| Job | Trigger | Mục tiêu |
| --- | --- | --- |
| **PR validation** | Mỗi pull request | Compile/validate, EditMode tests, content checks nhanh. |
| **Nightly** | Theo lịch | PlayMode tests, target builds, performance smoke và dependency audit. |
| **Beta candidate** | Merge/tag được duyệt | Build Release-like, archive artifacts, symbols và manifest. |
| **Distribution** | Approval/manual gate | Đưa đúng artifact đã duyệt vào beta channel. |
| **Release promotion** | Beta gates pass | Promote cùng artifact hoặc build lại theo release policy đã định. |

**Tách build khỏi distribute.** CI build thành công không tự động có nghĩa bản đó được gửi cho tester. Distribution phải kiểm channel, release notes, tester cohort, version và approval.

## 8. Test tự động trước khi tạo beta

Không phải mọi lỗi gameplay đều bắt được bằng unit test, nhưng một pipeline có thể loại nhiều lỗi rẻ trước khi tốn thời gian build:

| Nhóm kiểm tra | Ví dụ | Khi chạy |
| --- | --- | --- |
| **Static validation** | Scene bắt buộc tồn tại, prefab reference không null, application ID đúng, asset key hợp lệ | PR/CI validate |
| **EditMode tests** | Save serialization, inventory rules, level data parsing, pure C# systems | PR |
| **PlayMode tests** | Player spawn, pickup, scene transition, pause/resume, input actions | PR |
| **Content tests** | Addressables labels/keys, duplicate GUID, missing script, build profile | PR/Nightly |
| **Player smoke** | Cài và mở ứng dụng, vào menu, load level, hoàn tất một hành động | Target device |
| **Upgrade tests** | Cài build cũ có save, cập nhật build mới, kiểm migration | Beta candidate |
| **Performance tests** | Startup, frame pacing, memory, loading | Nightly/device lab |
| **Platform tests** | Permissions, keyboard/controller, audio focus, lifecycle | Device matrix |

### Test không được làm sai trạng thái dữ liệu

Một smoke test nhặt 10 pha lê cần reset save/test account trước mỗi lượt. Nếu test thứ hai kế thừa save của test thứ nhất, kết quả không còn độc lập. Tạo fixture rõ ràng và dọn test data bằng API được thiết kế cho QA; không xóa dữ liệu người dùng thật.

### Định dạng kết quả

- Tổng số test, pass/fail/skipped và thời gian.
- Test assembly, target, Player build ID và source revision.
- Stack trace/log đã lọc secrets.
- Ảnh/video khi cần tái hiện UI.
- Lý do skip, không xem skipped là pass.
- Thiết bị/OS/graphics API cho test trên thiết bị.

Pipeline phải **fail khi test bắt buộc fail**. Không chỉ upload XML rồi vẫn đánh dấu job xanh.

## 9. Addressables và content build phải đi cùng Player

Nếu game dùng Addressables, executable và content catalog có quan hệ version:

1. Chọn profile đúng cho internal beta, external beta hoặc production.
2. Build Addressables content bằng cùng revision/config với Player.
3. Ghi catalog hash/version, remote load path và build layout.
4. Upload content theo thứ tự được thiết kế để Player không thấy catalog mới nhưng bundles chưa sẵn sàng.
5. Build Player hoặc đóng gói content theo workflow đã khóa.
6. Smoke test từ đúng CDN/staging/local content path trên thiết bị.

### Tránh cập nhật catalog sai thứ tự

Nếu Player mới yêu cầu key `zone_c_v3` nhưng CDN chỉ có catalog/bundle cũ, tester có thể gặp lỗi tải Scene. Ngược lại, nếu catalog mới được publish trước khi mọi bundle sẵn sàng, một số tester nhận catalog trỏ tới file chưa tồn tại.

**Quy trình an toàn thường là** upload bundles immutable trước, xác minh chúng tải được, rồi publish catalog/remote manifest trỏ tới bundle đó. Nếu package/version hỗ trợ catalog hash và cache invalidation, kiểm tra chính xác cơ chế của nó.

### Player và content có tương thích lùi không?

Quy định rõ:

- Player build 105 có thể tải catalog 42 không?
- Player 104 còn phải tải catalog 41 không?
- Khi rollback binary 105→104, catalog có bị rollback cùng không?
- Save schema 3 có đọc được bởi binary 104 không?
- Người chơi offline có giữ được content local tương thích không?

Đừng ghi đè bundle cùng tên/đường dẫn với nội dung khác mà không có versioning/invalidation; cache cũ có thể làm tester thấy nội dung không nhất quán.

## 10. Unity license, signing và CI secrets

CI agent cần có quyền sử dụng Unity Editor và công cụ platform. Các bước kích hoạt/license tùy gói Unity, loại tài khoản, CI provider và điều khoản hiện hành. **Không nhúng license file, password, keystore hay provisioning private key vào Git repository hoặc log.**

### Phân loại dữ liệu

| Dữ liệu | Nơi quản lý | Quy tắc |
| --- | --- | --- |
| Unity license credentials/activation | CI secret store hoặc cơ chế license chính thức | Chỉ agent build cần; không echo ra log. |
| Android keystore | Secret file store/secure signing service | File và password không commit; giới hạn quyền đọc. |
| iOS certificate/private key | Secure macOS keychain/signing service | Import tạm theo job, dọn sau build, không upload vào artifact công khai. |
| Provisioning profile | Secure signing configuration | Gắn đúng bundle ID/team/capabilities và expiration. |
| Store API token | Secret manager | Chỉ job distribute/release có quyền. |
| Backend beta credentials | Secret manager/config theo môi trường | Không đóng token staging nhạy cảm vào binary nếu có thể tránh. |
| Public application ID | Project config/manifest | Không phải secret, nhưng phải validate. |

### Least privilege

- PR từ fork hoặc contributor không tin cậy **không được nhận signing secrets**.
- Job test không cần quyền upload store; job upload không cần đọc toàn bộ source credentials.
- Secret chỉ được inject khi đúng branch/tag/approval và đúng environment.
- Tắt shell tracing/verbose env dump trong bước xử lý secret.
- Dùng CI masked variables nhưng không coi masking là bảo vệ tuyệt đối; một script độc hại vẫn có thể gửi secret ra ngoài.
- Rotate/revoke credentials nếu nghi ngờ bị lộ; ghi nhận incident và artifact bị ảnh hưởng.

### Signing không giống encryption của game data

Android keystore/iOS signing xác nhận danh tính và tính toàn vẹn gói ứng dụng theo nền tảng. **Không** dùng chúng như cách mã hóa save hoặc bảo vệ bí mật trong client. Bất kỳ dữ liệu nhúng trong Player đều có thể bị trích xuất bởi người có đủ quyền truy cập thiết bị/binary.

## 11. Đóng gói artifact bất biến và build provenance

Sau khi build pass, CI nên gom một thư mục artifact theo build ID:

```text
artifacts/
  android-arm64/
    WorldRunner-0.8.0-beta.3-105.apk
    WorldRunner-0.8.0-beta.3-105.apk.sha256
    build-manifest.json
    unity-editor.log
    build-report.json
    test-results.xml
    native-symbols/
  content/
    addressables-build-layout.json
    catalog/
    bundles/
  release-notes.md
```

Tên trên chỉ minh họa; iOS archive, dSYM, Android native symbols và Addressables bundles cần được lưu theo workflow tương ứng. **Symbols phải khớp chính xác binary** dùng trong crash report; không thay bằng symbols từ commit gần giống.

### Artifact immutable

1. Build output mới trong thư mục sạch.
2. Kiểm file/dir tồn tại, kích thước hợp lý, platform và app ID.
3. Tính SHA-256 sau khi build/sign theo đúng artifact sẽ phân phối.
4. Ghi source revision, Editor version, package lock, build target, backend, defines, content catalog hash.
5. Lưu Player, symbols, build logs, test reports và manifest cùng build ID.
6. Upload lên artifact store có versioning/retention policy.
7. Khi phân phối beta, tải **đúng artifact hash đã duyệt**; không build lại ngầm giữa approval và upload.

### Vì sao không nên build lại sau khi duyệt?

Một build mới có thể khác dù cùng source revision: timestamp, generated files, Addressables catalog, signing, Unity cache hoặc môi trường toolchain thay đổi. Nếu quy trình bắt buộc rebuild, phải xem đó là **candidate mới** và chạy lại gate; không tái dùng approval của binary cũ.

## 12. Beta channel và phân phối theo cohort

Beta không phải một nút upload duy nhất. Nhóm cần kiểm soát **ai nhận bản nào, ở thời điểm nào và có thể dừng ra sao**.

| Cohort | Quy mô minh họa | Mục đích | Điều kiện mở rộng |
| --- | ---: | --- | --- |
| **Internal QA** | 5–10 | Smoke, save upgrade, platform/device coverage | Không có blocker/crash nghiêm trọng |
| **Studio beta** | 20–50 | Gameplay, balance, session stability | Core journey hoàn tất, crash rate trong ngưỡng |
| **External opt-in** | 100–300 | Thiết bị đa dạng, UX, mạng và phản hồi thực tế | Không có regression P0/P1, telemetry đủ tin cậy |
| **Expanded beta** | Theo kế hoạch sản phẩm | Kiểm tải và độ ổn định rộng hơn | Có owner chấp thuận, rollback plan sẵn |

Số người chỉ là ví dụ; game có thể cần cohort nhỏ hơn hoặc lớn hơn. Mở rộng theo **tín hiệu chất lượng**, không chỉ theo lịch.

### Release note cho tester

Một thông báo beta hữu ích có:

- Version/build number, platform và ngày phát hành.
- Những tính năng/bug fixes tester nên tập trung.
- Những known issues chưa chặn thử nghiệm.
- Cách gửi feedback, kèm mã build và bước tái hiện.
- Cách cài/cập nhật/gỡ test build và cảnh báo về save nếu có.
- Thông tin rõ beta có thể reset progress hay dùng dữ liệu test.

Không hứa rằng tester giữ được tiến trình nếu beta có migration chưa được xác minh.

### Phân phối đúng nền tảng

- Android: internal testing track hoặc kênh phân phối APK/AAB bảo mật, đúng signing identity và version code.
- iOS: TestFlight hoặc workflow beta nội bộ phù hợp, đúng bundle ID, provisioning và build number.
- Desktop: installer/archive có checksum và hướng dẫn cập nhật/gỡ.
- Không gửi APK unsigned hoặc binary qua link công khai nếu chưa có chính sách phân phối/kiểm soát.

## 13. Staged rollout: tăng cohort có điều kiện

Một ví dụ rollout:

```text
Day 0: Internal QA (10 testers)
  -> 24h observation, core journey + upgrade test

Day 1: Studio beta (40 testers)
  -> 24-48h observation, crash/performance/feedback review

Day 3: External opt-in (200 testers)
  -> 48h observation, device/OS diversity, network conditions

After gates pass:
  -> expanded beta cohort
  -> release candidate review
```

Mỗi lần mở rộng cần:

1. Cohort trước đã có số session đủ theo kế hoạch hoặc có giải thích sample nhỏ.
2. Crash-free sessions và ANR/hang không vượt ngưỡng.
3. Core funnel (launch → menu → first level → checkpoint/save) không giảm bất thường.
4. Performance/memory trên thiết bị đại diện đạt budget.
5. Không có incident P0/P1 đang mở.
6. Support/feedback đã được triage và có owner.
7. Build/content versions trong cohort đã được ghi nhận.

### Dừng rollout ngay khi nào?

- Crash hoặc lỗi mất save tăng mạnh.
- Không thể đăng nhập, vào menu, tải Scene hoặc hoàn thành core loop.
- Có lỗi bảo mật/quyền riêng tư hoặc giao dịch.
- Content catalog làm một nhóm Player không tải được asset/Scene.
- Memory/performance vượt release gate trên một device tier quan trọng.

Khi dừng, **giữ nguyên evidence và artifact**. Thu hồi link/phân phối thêm nếu cần, tắt feature flag an toàn nếu có, thông báo cho tester và mở incident. Đừng xóa build cũ hoặc ghi đè artifact vì cần tái hiện lỗi.

## 14. Telemetry beta: đo đúng phiên chơi, không chỉ đếm lượt cài

Telemetry nên trả lời câu hỏi sản phẩm: game có khởi động được không, người chơi có hoàn thành hành trình chính không, crash xảy ra ở đâu, và thay đổi build có làm trải nghiệm tệ đi không?

### Nhóm chỉ số

| Nhóm | Metric ví dụ | Đơn vị/cách tính |
| --- | --- | --- |
| **Adoption** | Install/active testers | Số thiết bị/tester opt-in đã cài hoặc hoạt động, không đồng nhất với session. |
| **Startup** | Time to interactive | Từ launch tới menu/gameplay có thể thao tác, ms hoặc s. |
| **Stability** | Crash-free sessions | Sessions không crash / tổng sessions đủ điều kiện ×100%. |
| **Hang/ANR** | Hang/ANR rate | Sessions có hang/ANR / sessions đủ điều kiện. |
| **Gameplay** | Tutorial completion, checkpoint reach | Hoàn thành / số session bắt đầu bước tương ứng. |
| **Performance** | P95 frame time, hitch count, memory peak | Theo device tier/build/scene. |
| **Loading** | Scene load duration, failure rate | Request → ready; tách cold/warm nếu cần. |
| **Online** | Login failure, request latency, disconnect | Theo region/backend version, không log token. |
| **Feedback** | Reports per 100 sessions, issue categories | Số report theo cohort và build; không xem là bug rate tuyệt đối. |

### Định nghĩa mẫu số

Ví dụ `crash-free sessions = 99,5%` chỉ có nghĩa khi:

- Session start/end được định nghĩa nhất quán.
- Crash từ OS/SDK có được nhận diện trong báo cáo không?
- Session bị force-stop/background có bị tính crash không?
- Có lọc test automation/QA accounts không?
- Bao nhiêu session/thiết bị tạo ra số liệu?
- Build version và device OS được phân nhóm.

Không so tỷ lệ của 20 session với 20.000 session mà không nêu sample size và độ bất định. Với cohort nhỏ, một crash có thể làm tỷ lệ thay đổi lớn.

### Không log mỗi frame

Ghi P95/frame sampling ở client hoặc profiler test build; không gửi từng `Update()` event lên backend. Telemetry runtime nên là sự kiện có ý nghĩa như `scene_load_failed`, `checkpoint_saved`, `tutorial_completed`, `app_crash` hoặc batch metrics có sampling. Gửi batch bất đồng bộ và không block main thread.

## 15. Event schema: gắn phản hồi với đúng build

Một event cơ bản:

```json
{
  "eventName": "scene_load_failed",
  "eventVersion": 1,
  "timestampUtc": "2026-12-15T09:12:33Z",
  "appVersion": "0.8.0-beta.3",
  "buildNumber": 105,
  "sourceRevision": "a1b2c3d4",
  "contentVersion": "content-42",
  "platform": "Android",
  "osVersion": "Android 15",
  "deviceTier": "mid",
  "sceneKey": "zone_c",
  "operation": "Addressables.LoadSceneAsync",
  "errorCode": "CONTENT_NOT_FOUND",
  "sessionId": "<pseudonymous-session-id>"
}
```

Schema là ví dụ; không gửi tên thật/email/phone, auth token, đường dẫn file cá nhân, GPS hoặc raw save data nếu không cần thiết. Session ID nên là mã giả danh có vòng đời và chính sách xóa phù hợp.

### Nguyên tắc thu thập dữ liệu

- Thu đúng mục đích đã thông báo và xin consent khi luật/chính sách yêu cầu.
- Thu tối thiểu trường cần để phân tích; tránh thu nội dung chat/voice thô nếu không cần.
- Có retention period, quyền truy cập, quy trình xóa và cách xử lý yêu cầu của tester.
- Không để log crash chứa token, password, private keys hoặc dữ liệu nhạy cảm.
- Kiểm quyền truy cập dashboard và export; tester beta không mặc định được xem dữ liệu của tester khác.
- Tách test identifiers khỏi dữ liệu tài khoản thật; không dùng dữ liệu production nếu không cần.

## 16. Thu phản hồi có cấu trúc từ tester

Một báo cáo “game bị lag” chưa đủ để tái hiện. Hướng dẫn tester gửi:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| Build number | 105 | Tìm đúng binary |
| Platform/device/OS | Android B / Android 15 | Phân loại môi trường |
| Scene/level | Zone_C / boss arena | Khoanh vùng |
| Bước tái hiện | Vào cổng C, mở inventory, xoay camera | Reproduce |
| Kết quả mong đợi | Inventory mở, camera không giật | Expected |
| Kết quả thực tế | UI đóng, frame khựng ~0,5 s | Actual |
| Tần suất | 3/3 lần | Xác định tính ổn định |
| Save state/test account | Beta account code hoặc fixture ID | Tái tạo dữ liệu |
| Ảnh/video/log | File đính kèm đã lọc thông tin nhạy cảm | Bằng chứng |
| Severity/impact | Không thể tiếp tục nhiệm vụ | Ưu tiên |

### Mẫu form phản hồi

```text
Title:
Build number:
Platform / device / OS:
Scene / level:
Steps to reproduce:
Expected result:
Actual result:
Frequency (x/y attempts):
Can continue playing?:
Screenshot/video/log (optional):
Data/privacy note:
```

**Không bắt tester tự thu log nhạy cảm.** Cung cấp nút “Send diagnostics” có preview/consent và lọc secret nếu app cần gửi logs. Nếu người thử không muốn gửi telemetry, cần cho phép gửi report thủ công theo chính sách beta.

## 17. Phân loại feedback thành bug, UX issue và feature request

| Loại | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Crash/technical bug** | App crash ở Scene C, mất audio sau resume | Reproduce, lấy logs/symbols, tìm root cause |
| **Gameplay bug** | Không nhặt được vật phẩm, checkpoint không lưu | Kiểm state machine, save, collision và test fixture |
| **Performance** | Hitch khi mở inventory, memory tăng qua các Scene | Profile trên target, so frame/memory evidence |
| **UX/accessibility** | Text khó đọc, nút sát mép, thao tác không rõ | Kiểm UI/scale/input, test với cohort phù hợp |
| **Content/localization** | Sai text, thiếu asset, audio không khớp | Kiểm key/content catalog/locale và build version |
| **Feature request** | Muốn thêm chế độ co-op | Product backlog; không tự coi là blocker |
| **Environment/setup** | Không cài được beta hoặc login staging fail | Kiểm hướng dẫn, store channel, backend/permissions |

### Severity và priority không giống nhau

- **Severity** mô tả mức độ ảnh hưởng: mất dữ liệu, crash, chặn gameplay, lỗi nhỏ.
- **Priority** là thứ tự nhóm sẽ xử lý dựa trên severity, số người bị ảnh hưởng, khả năng tái hiện, deadline và chi phí.
- Một lỗi nghiêm trọng nhưng chỉ ảnh hưởng một cấu hình ít dùng vẫn có thể cần xử lý trước nếu gây mất dữ liệu.
- Một yêu cầu tính năng phổ biến chưa chắc là blocker cho beta hiện tại.

## 18. Incident triage và SLA phản hồi

Một bảng triage:

| Mức | Ví dụ | Hành động ngay |
| --- | --- | --- |
| **P0 — Critical** | Mất save diện rộng, lộ dữ liệu, giao dịch sai, app không thể khởi động cho cohort chính | Dừng rollout, incident owner, bảo toàn evidence, thông báo stakeholder |
| **P1 — Blocker** | Crash ở core loop, không thể load level bắt buộc, lỗi khiến phần lớn tester không chơi tiếp | Dừng mở rộng, ưu tiên hotfix/rollback |
| **P2 — Major** | Performance kém trên một device tier, nhiệm vụ có workaround, UI/input lỗi đáng kể | Gán owner, fix trong beta window, theo dõi impact |
| **P3 — Minor** | Text/visual issue, lỗi nhỏ không chặn gameplay | Ghi backlog, đánh giá theo scope |
| **Feature request** | Thay đổi gameplay mới | Product review, không trộn với bug incident |

SLA phản hồi cần dựa vào khả năng nhóm; ví dụ P0 phải được xác nhận ngay trong giờ trực, P1 trong ngày làm việc, P2 theo sprint. Đây là chính sách nhóm, không phải cam kết mặc định của nền tảng.

### Triage ticket phải có

- Mã issue và severity.
- Build/source/content version.
- Device/OS/platform/graphics API.
- Reproduction steps và frequency.
- Logs/crash stack/Profiler evidence đã lọc.
- Expected/actual, user impact và số tester/session bị ảnh hưởng.
- Owner, trạng thái, fix version, regression test.
- Quyết định rollout: continue/hold/rollback/hotfix.

Không đóng ticket chỉ vì “không reproduce trên máy developer”. Nếu không tái hiện được, giữ trạng thái cần thêm evidence và kiểm device/OS/scene/content differences.

## 19. Crash reporting và symbol management

Crash report hữu ích cần khớp **symbols với chính build đã crash**. Với C# managed stack trace, giữ mapping/debug symbols phù hợp; với IL2CPP/native code, lưu symbols và build artifacts theo pipeline/platform để symbolicate. Không dùng symbols từ commit mới nhất nếu binary cũ hơn.

### Khi crash tăng

1. Xác định crash-free sessions/crash rate theo build, platform, OS và device tier.
2. Tìm top crash signatures và lần đầu xuất hiện.
3. So với commit/content/catalog changes giữa bản tốt và bản lỗi.
4. Lấy crash stack đã symbolicate, logs và bước tái hiện.
5. Xác định crash có ảnh hưởng core loop, save, online hoặc privacy không.
6. Dừng rollout nếu vượt gate hoặc có P0/P1.
7. Sửa, thêm regression test, build artifact mới và xác nhận trên thiết bị bị ảnh hưởng.

### Crash rate phải có denominator

Một dashboard nên hiển thị cả:

- số crash,
- số sessions,
- số active testers,
- crash-free session rate,
- nhóm device/OS/build,
- khoảng thời gian và confidence/sample size nếu phân tích thống kê.

Đừng chỉ hiển thị “12 crashes” mà không biết có 15 hay 15.000 sessions.

## 20. Xử lý phản hồi performance bằng dữ liệu

Tester nói “bản beta mới giật hơn”. Cần hỏi:

- Cùng Scene, route, quality, FPS cap và thiết bị không?
- Build cũ và mới có cùng content catalog không?
- Lỗi xảy ra khi load lần đầu hay warm cache?
- Worst frame, P95/P99, over-budget count là bao nhiêu?
- Main thread, render thread hay GPU đang chặn?
- GC Alloc/collections có tăng không?
- Memory peak/return drift thay đổi không?
- OS thermal state có bằng chứng không?

### Quy trình A/B

1. Cài build baseline và candidate theo cùng cách; ghi artifact hash.
2. Reset test state hoặc restore cùng save fixture.
3. Chạy cùng tuyến, camera, input/replay, quality và thời lượng.
4. Thu ít nhất ba lượt hợp lệ hoặc số lượng đã định trong test plan.
5. So distribution và worst event, không chỉ mean.
6. Xác nhận trên Release-like Player; dùng Development Profiler để chẩn đoán riêng.
7. Kiểm correctness để bảo đảm “tăng FPS” không phải do bỏ NPC/physics/content.

Nếu device bị background hoặc test chạy ở nhiệt độ khác ngoài protocol, gắn nhãn run và lặp lại; không xóa mẫu bất lợi mà không có quy tắc đã định trước.

## 21. Feature flags và rollback

Một số thay đổi có thể vô hiệu hóa từ xa mà không phát hành binary mới:

- New UI flow hoặc tutorial variant.
- Một nhóm VFX/quality setting.
- Remote content feature có versioning.
- Một tính năng gameplay không phá save schema khi tắt.

Nhưng feature flag **không thể thay thế rollback cho mọi lỗi**. Nếu binary crash ngay startup, flag chưa tải được; nếu save schema đã migrate theo hướng không tương thích, tắt flag có thể không phục hồi dữ liệu; nếu code thiếu symbol, server không thể thêm method vào binary cũ.

### Ba lựa chọn

| Hành động | Khi phù hợp | Điều kiện |
| --- | --- | --- |
| **Pause rollout** | Chưa biết mức độ, muốn ngăn thêm tester nhận bản | Giữ artifact/evidence, dừng upload |
| **Disable feature flag** | Lỗi nằm trong feature có kill switch an toàn | Flag có default safe, không làm hỏng save/content |
| **Rollback binary/content** | Candidate gây lỗi core, có bản trước tương thích | Binary/catalog/save schema tương thích lùi; giữ đúng artifacts cũ |
| **Hotfix** | Cần sửa lỗi trong code/config không thể rollback | Build mới, tăng build number, regression tests và beta verify |

### Rollback Addressables riêng

Nếu lỗi chỉ nằm trong content, có thể rollback catalog/content theo workflow đã thiết kế. Nhưng phải kiểm:

- Player version nào đọc catalog cũ/mới?
- Bundles cũ còn được lưu và có URL immutable không?
- Tester đã cache catalog mới chưa?
- Save data có tham chiếu ID/asset key mới không?
- Offline users sẽ dùng catalog nào khi mở app?

Không xóa bundle cũ khi còn Player cần nó; không publish catalog cũ nếu bundle dependencies đã bị dọn.

## 22. Hotfix: sửa nhanh nhưng vẫn có release gate

Hotfix không đồng nghĩa bỏ test. Một quy trình gọn:

1. Tạo branch từ commit/build đang phát hành hoặc nhánh release được quản lý.
2. Tái hiện issue và viết regression test tối thiểu.
3. Sửa nguyên nhân, không chỉ che symptom.
4. Chạy validate + EditMode/PlayMode + target smoke.
5. Build với build number mới và version/content compatibility rõ.
6. Tạo artifact hash, symbols, manifest và release notes.
7. Phát hành cho internal beta trước, xác nhận issue đã hết.
8. Mở rộng cohort theo gate, theo dõi crash/performance.
9. Đóng incident khi evidence cho thấy đã phục hồi.

Nếu hotfix sửa migration/save, phải có test **cài mới, nâng cấp từ bản cũ và rollback**. Không thử migration phá hủy trên save thật của tester.

## 23. Báo cáo beta tuần: từ feedback thành quyết định

Một báo cáo nên kết hợp:

| Nhóm | Câu hỏi cần trả lời |
| --- | --- |
| **Build inventory** | Build nào đang ở cohort nào? Artifact hash/content version là gì? |
| **Adoption** | Có bao nhiêu tester cài, mở và chơi? |
| **Stability** | Crash-free sessions, top crashes, ANR/hangs? |
| **Core gameplay** | Tutorial/checkpoint/save/load success có đạt không? |
| **Performance** | P95/worst frame/memory trên device tiers? |
| **Feedback** | Top issue categories, reproduction rate, severity? |
| **Risk** | P0/P1 còn mở? Save/content/backend compatibility? |
| **Decision** | Continue, expand, pause, rollback hay hotfix? Ai duyệt? |

### Ví dụ dashboard giả định

Các số sau **chỉ là dữ liệu mẫu để học cách ra quyết định**:

| Metric | Beta build 105 | Gate mẫu |
| --- | ---: | ---: |
| Internal testers active | 38 | ≥30 |
| Sessions | 1.240 | ≥500 |
| Crash-free sessions | 99,2% | ≥99,5% |
| Tutorial completion | 86% | ≥85% |
| Scene load failures | 0,8% | ≤0,2% |
| P95 frame interval trên tier B | 31,8 ms | ≤33,3 ms |
| OS memory peak tier B | 790 MB | ≤800 MB |
| P0/P1 open incidents | 1 P1 | 0 |

**Quyết định:** chưa mở rộng cohort. P95 và memory đạt gate mẫu, tutorial completion đạt, nhưng crash-free sessions thấp hơn 99,5%, Scene load failure vượt 0,2% và còn một P1. Cần điều tra, sửa/rollback và chạy beta lại trước khi expand. Không chọn chỉ số đẹp để bỏ qua gate lỗi nghiêm trọng.

## 24. Hướng dẫn tester và hỗ trợ sau khi cài beta

Trước mỗi đợt, gửi:

- Kênh cài đặt đúng platform và hướng dẫn update.
- Build number/version và release notes.
- Các tính năng cần thử, tuyến/kịch bản cần chạy.
- Known issues và workaround đã biết.
- Hướng dẫn gửi feedback/diagnostics và cách ẩn thông tin riêng tư.
- Cảnh báo nếu save có thể reset hoặc beta data không chuyển sang production.
- Người/nhóm tiếp nhận issue và thời gian hỗ trợ.

### Kiểm tra sau cài đặt

Tester nên xác nhận:

1. App cài và mở được.
2. Đúng version/build number hiển thị trong About/Diagnostics.
3. Đăng nhập vào beta backend (nếu có).
4. Menu và Scene đầu tải được.
5. Một core gameplay action hoàn tất.
6. Save/checkpoint được ghi và đọc lại.
7. Pause/resume/background không làm hỏng phiên.
8. Feedback channel gửi report thành công.

Không yêu cầu tester gửi toàn bộ device storage hoặc save file chứa thông tin cá nhân; cung cấp fixture/test account nếu cần tái hiện.

## 25. Ma trận QA trước khi mở rộng beta

| Mã | Kịch bản | Điều kiện PASS |
| --- | --- | --- |
| B01 | Checkout source revision sạch | Commit/hash và package lock được ghi, không có file local chưa kiểm soát. |
| B02 | Unity Editor version mismatch | CI dừng và báo version cần thiết. |
| B03 | Thiếu Android/iOS build module | Validate fail trước khi build dài. |
| B04 | Scene bắt buộc bị disable/thiếu | Build validation fail với tên Scene. |
| B05 | Application identifier còn placeholder | Build bị chặn. |
| B06 | Build Android ARM64 | Artifact đúng APK/AAB và architecture, cài được trên thiết bị. |
| B07 | Build iOS | Xcode project/archive/export đúng signing và bundle ID. |
| B08 | Build Windows x64 | Player khởi động và vào Scene đầu. |
| B09 | BuildReport báo failed | CI exit non-zero, không publish artifact cũ. |
| B10 | EditMode test fail | Test job fail, distribution không chạy. |
| B11 | PlayMode smoke fail | Candidate bị giữ, log/test report được lưu. |
| B12 | Addressables key thiếu | Content validation fail trước khi upload catalog. |
| B13 | Player/catalog version mismatch | Compatibility gate fail hoặc chọn catalog tương thích đã duyệt. |
| B14 | Content upload thiếu bundle | Catalog không được publish/promote. |
| B15 | Artifact hash khác với approved manifest | Distribution bị chặn. |
| B16 | Signing secret thiếu/sai | Job fail an toàn, không ghi secret vào log. |
| B17 | PR từ fork yêu cầu signing secret | Không cấp secret cho job không tin cậy. |
| B18 | Unity license hết hạn/không activate | Build fail có log đã lọc, không dùng binary cũ. |
| B19 | Tester cài internal beta | Đúng build number/channel, smoke test pass. |
| B20 | Upgrade từ build cũ có save | Save migration đúng, không mất progress. |
| B21 | Cài mới không có save | Tạo trạng thái mặc định hợp lệ. |
| B22 | Crash ngay startup | Alert/triage được kích hoạt, rollout dừng theo gate. |
| B23 | Scene load failure | Có scene key/error/build/content version để điều tra. |
| B24 | Tester gửi feedback không có build ID | Form nhắc bổ sung hoặc diagnostics tự đính kèm build metadata. |
| B25 | Telemetry event thiếu event version | Schema validator từ chối hoặc đánh dấu lỗi. |
| B26 | Log chứa token/secret trong test | Privacy/security scan fail, log được redact. |
| B27 | Crash symbolication | Stack trace khớp đúng artifact/symbols. |
| B28 | P95 đạt nhưng crash gate fail | Không expand beta. |
| B29 | P0/P1 incident còn mở | Pause rollout hoặc có quyết định exception được ghi nhận. |
| B30 | Feature flag rollback | Flag chuyển về safe state, save/content vẫn tương thích. |
| B31 | Binary rollback | VersionCode/build number và save/catalog compatibility được kiểm. |
| B32 | Addressables catalog rollback | Player cũ/new và offline cache xử lý đúng. |
| B33 | Hotfix | Build number mới, regression test và internal beta pass. |
| B34 | Thiếu một device tier test | UNVERIFIED, không dùng kết quả Editor thay thế. |
| B35 | Beta cohort mở rộng | Gate, owner approval, release note và artifact hash khớp. |
| B36 | Final production promotion | Đúng candidate đã beta-verify hoặc candidate mới đã chạy lại gate. |

## 26. Bài tập: quyết định có mở rộng beta build 105?

### Bối cảnh

Một game Unity đã hoàn thành build `0.8.0-beta.3`, build number `105`, Android ARM64, IL2CPP, source revision `a1b2c3d4`, Addressables content version `content-42`, save schema `3`. Artifact đã được ký, hash ghi vào manifest và gửi cho 38 tester nội bộ.

Sau 1.240 sessions, dashboard có:

| Metric | Quan sát | Gate nhóm đặt |
| --- | ---: | ---: |
| Active internal testers | 38 | ≥30 |
| Crash-free sessions | 99,2% | ≥99,5% |
| Tutorial completion | 86% | ≥85% |
| Scene load failure | 0,8% | ≤0,2% |
| P95 frame tier B | 31,8 ms | ≤33,3 ms |
| OS process peak tier B | 790 MB | ≤800 MB |
| P0/P1 open | 1 P1 | 0 |

P1 hiện tại: một nhóm tester nâng cấp từ build cũ, mở Scene `zone_c`, gặp lỗi load asset. Nhóm khác cài mới không tái hiện. Log cho thấy Player version 105 yêu cầu key `zone_c_v3`, nhưng một số thiết bị nhận catalog cũ `content-41` do cache. Tester gửi ảnh màn hình và report nhưng một report không có build number.

### Yêu cầu

1. Tính mức thiếu so với crash-free sessions gate (điểm phần trăm) và mức vượt Scene load failure gate.
2. Chỉ số nào đạt, chỉ số nào fail? Vì sao P95 và memory đạt không đủ để mở rộng beta?
3. Xác định các trường manifest cần đối chiếu giữa Player 105, catalog 41 và catalog 42.
4. Đề xuất thứ tự xử lý để tránh publish catalog trước khi bundles `zone_c_v3` có sẵn.
5. Nêu cách kiểm tra tester bị cache catalog cũ và cách tái hiện bằng clean install/upgrade.
6. Có nên rollback Player binary ngay không? Khi nào rollback catalog hoặc hotfix phù hợp hơn?
7. Đưa ra schema tối thiểu cho event `scene_load_failed` để gắn report với đúng build/content version mà không thu dữ liệu cá nhân thừa.
8. Nếu một tester gửi report thiếu build number, nhóm phải làm gì trước khi gán root cause?
9. Đề xuất ít nhất sáu regression tests trước khi build 106.
10. Đưa ra quyết định rollout hiện tại và điều kiện để mở lại external beta.

### Gợi ý tính toán

```text
Crash-free gap (percentage points)
  = observed - threshold

Scene load failure overrun (percentage points)
  = observed - allowed

Không so phần trăm với số session mà thiếu denominator.
```

### Tự đối chiếu

- Crash-free gap: `99,2% − 99,5% = −0,3` điểm phần trăm, **FAIL**.
- Scene load failure: `0,8% − 0,2% = +0,6` điểm phần trăm, **FAIL**, bằng 4 lần ngưỡng.
- Active testers, tutorial completion, P95 và memory **đạt** gate mẫu; một P1 đang mở và hai gate stability/content **không đạt**.
- Không mở rộng beta. P1 liên quan content compatibility/cache, cần tái hiện và sửa trước.
- Đối chiếu Player source revision, app/build number, Addressables catalog hash/version, bundle hash/location, profile/load path, cache invalidation policy và save schema. Kiểm chính xác thiết bị nào còn catalog 41.
- Trước khi publish catalog 42, upload bundles bất biến cần thiết, kiểm URL/hash/download, thử load trên thiết bị, rồi mới publish catalog/manifest. Không xóa content 41 khi Player 104 hoặc tester offline còn cần nó.
- Chạy clean install với catalog 42 và upgrade từ build 104 đã cache 41; xác nhận update catalog, tải `zone_c_v3`, mở Scene và save/checkpoint.
- Không rollback Player vội nếu lỗi chỉ do catalog/cache và binary 105 tương thích catalog đã sửa. Rollback catalog chỉ khi catalog 41 còn tương thích với Player cohort; nếu Player 105 yêu cầu key mới, rollback catalog có thể khiến lỗi nặng hơn. Nếu cần sửa logic cache trong binary, build hotfix 106.
- Event cần: event name/version, timestamp, app/build, source revision, content catalog version/hash, platform/OS/device tier, scene key, operation, error code, pseudonymous session ID. Không log token, email hoặc raw save.
- Report thiếu build number: hỏi tester hoặc dùng diagnostics/build About screen; đối chiếu timestamp/session ID/log có consent. Đánh dấu chưa xác minh, không đoán theo ngày gửi.
- Regression tests: clean install 105 + catalog 42; upgrade 104/cache 41 → 105; catalog update offline/online; missing bundle; hash mismatch; Scene load success/failure; save migration; cache rollback; test trên device tier B.
- Chỉ mở external beta khi Scene load failure ≤0,2%, crash-free sessions ≥99,5% theo sample window đã định, P1 đóng, cohort có đủ sessions và build/content hashes được xác minh.

## 27. Những hiểu nhầm thường gặp khi tự động hóa beta

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Build thành công nghĩa là phát hành được.” | Còn test, signing, packaging, content compatibility và release approval. |
| “Cùng source commit là cùng binary.” | Toolchain, content, settings, signing và generated files có thể làm artifact khác. |
| “Build number và product version là một.” | Product version là nhãn; build number là định danh tăng theo artifact. |
| “Chỉ cần lưu APK là đủ.” | Cần manifest, hash, logs, test results, symbols và content version. |
| “Unity license/keystore có thể commit để CI dễ dùng.” | Secrets phải ở secret store, quyền tối thiểu và không vào log. |
| “Build Profiles luôn giống EditorBuildSettings.” | API/cấu hình phụ thuộc Unity version; validate profile đang dùng. |
| “Build Android APK và AAB giống nhau.” | Output, signing/distribution và build config có khác biệt. |
| “Build iOS có thể ký hoàn toàn trên Windows.” | Workflow iOS thường cần macOS/Xcode và signing phù hợp. |
| “Addressables catalog publish trước cũng được.” | Player có thể thấy key trỏ tới bundle chưa upload. |
| “Tester report không có build number vẫn tái hiện dễ.” | Phải gắn report với build/content/device/session trước khi suy root cause. |
| “Một crash là tỷ lệ crash.” | Cần denominator sessions/users và phân nhóm build/device. |
| “P95 đạt là rollout đạt.” | Crash, load failure, save integrity, P0/P1 và privacy cũng là gates. |
| “Rollback binary luôn an toàn.” | Save schema/catalog/backend có thể không tương thích lùi. |
| “Feature flag sửa được mọi lỗi.” | Không cứu được binary crash trước khi flag load hoặc native/ABI lỗi. |
| “Hotfix có thể bỏ test vì gấp.” | Cần regression test, artifact mới, beta verify và rollout gate. |
| “Telemetry càng nhiều càng tốt.” | Chỉ thu dữ liệu cần thiết, có mục đích, quyền truy cập và retention. |

## 28. Checklist bàn giao beta release

| Hạng mục | Điều kiện hoàn thành |
| --- | --- |
| Source và toolchain | Commit, Unity version, package lock và CI image được ghi. |
| Project validation | Scene, application ID, defines, platform settings và dependencies đúng. |
| Test | EditMode/PlayMode/content/device tests có kết quả; fail bắt buộc chặn pipeline. |
| Player build | BuildReport pass, đúng target/architecture/backend và output mới. |
| Addressables | Profile, catalog, bundles, load paths và version tương thích. |
| Signing | Credential trong secret store, đúng identity, không lộ log. |
| Artifact | Player/content/symbols/logs/manifest/checksum bất biến và truy vết được. |
| Distribution | Cohort/channel/release notes/tester instructions được duyệt. |
| Telemetry | Event schema, sample denominator, privacy/consent/retention đã xác định. |
| Feedback | Report có build/device/scene/steps/expected/actual và evidence. |
| Triage | Severity, owner, issue state, reproduction và release decision rõ. |
| Rollback | Binary/content/save compatibility và feature flag safe state đã thử. |
| Hotfix | Build number mới, regression tests, internal beta và artifact hash mới. |
| Promotion | Stability, gameplay, performance, content và privacy gates đều pass. |

**Ghi nhớ:** beta release đáng tin cậy bắt đầu từ một build **có thể tái tạo và truy vết**, không phải một file APK/IPA được gửi đi. CI phải validate cấu hình, test, build, lưu artifact/symbols/manifest và kiểm hash trước khi phân phối. Sau khi tester cài, nhóm cần gắn crash và feedback với đúng build/content/device, phân loại severity, đo crash-free sessions cùng gameplay/performance, rồi chỉ mở rộng cohort khi mọi gate bắt buộc đạt. Khi có sự cố, giữ evidence và chọn đúng hành động: pause, disable feature an toàn, rollback tương thích hoặc hotfix có regression tests. Một quy trình tự động tốt giúp nhóm **biết chính xác đã phát hành gì, ai đang dùng nó, lỗi xảy ra ở đâu và bằng chứng nào cho phép tiếp tục**.
