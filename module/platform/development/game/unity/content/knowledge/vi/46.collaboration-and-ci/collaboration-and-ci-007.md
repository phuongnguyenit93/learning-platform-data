# Lưu artifact, log và thông tin phiên bản phục vụ truy vết trong Unity CI

Một nhóm Unity nhận báo lỗi: “Bản 1.6.2 trên Android bị treo khi mở lại scene; bản Windows cùng số phiên bản không gặp.” Trong kho chia sẻ có ba tệp đều tên `game-release`, CI đã xóa Editor log và không ai biết bản QA đã cài đến từ commit nào. Ngay cả khi sửa đúng C#, nhóm vẫn có thể gửi nhầm file lên cửa hàng hoặc không giải thích được vì sao bug chỉ xuất hiện trên một nền tảng.

Vấn đề này thuộc **truy vết bản dựng**: mọi phiên bản cần có **artifact cụ thể**, **nhật ký ở từng công đoạn** và **metadata liên kết source–build–package–signing–QA–release**. Khi người chơi báo lỗi, đội phải biết chính xác binary, mã nguồn, Unity Editor và nội dung đã tạo ra nó.

Bài thuộc chương **Cộng tác và CI** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, lập trình hành vi bằng C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm ở đây không phải dạy lại cách bấm Build, mà là **chứng cứ cần lưu sau mỗi lần CI chạy**.

> Các ví dụ dùng Git, Unity Editor, C#, PowerShell và một kho artifact giả định. API và vị trí Unity Build Profiles/Player Settings thay đổi theo Editor version, còn signing/toolchain khác nhau trên Android, iOS, desktop và WebGL. Những đoạn mã là mẫu cần tích hợp, **không phải kết quả build, ký hoặc QA thực tế**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **build artifact**, **build manifest**, **CI log**, **test report**, **provenance** và **release record**.
2. Lần theo lỗi từ **thiết bị QA → build ID → artifact SHA-256 → CI run → commit/toolchain**.
3. Quản lý **version người dùng thấy**, **build number**, **build ID** và **hash byte** như các khái niệm riêng.
4. Ghi lại target/profile, Unity version, package lock, scenes, scripting backend, định danh sản phẩm và content catalog.
5. Đọc `BuildReport.summary.result` và xử lý thất bại thay vì tin một dòng `Build completed`.
6. Giữ đúng artifacts theo platform, bao gồm dữ liệu đi cùng executable.
7. Tạo SHA-256 **sau đúng công đoạn đóng gói hoặc ký**, không gán một hash cho nhiều biến thể.
8. Giữ Editor/Test/Gradle/Xcode/upload logs ngay cả khi pipeline FAIL.
9. Bảo vệ artifacts, signing evidence, crash symbols và bí mật CI.
10. Thiết kế release gate chỉ phê duyệt **đúng file đã được kiểm thử**.

## 2. Các loại chứng cứ phải tách riêng

| Loại | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Artifact** | Tệp nào thực sự được tạo/phân phối? | APK/AAB, IPA, Windows ZIP, WebGL files |
| **Build manifest** | Ai và công cụ nào tạo file từ source nào? | Commit SHA, Unity version, target, build options |
| **CI logs** | Pipeline làm gì và lỗi ở stage nào? | Unity Editor log, test results, Gradle/Xcode |
| **Test evidence** | Artifact nào đã được thử trên thiết bị nào? | Device ID, test case, result, hash |
| **Release record** | Ai cho phép đưa artifact nào lên track nào? | Approver, store track, upload ID |
| **Provenance** | Chuỗi thông tin và nguồn gốc tạo artifact có kiểm chứng ra sao? | CI run, builder identity, attestation nếu dùng |
| **SBOM** | Thành phần/phụ thuộc được cung cấp trong sản phẩm là gì? | Danh mục packages/plugins được xây theo schema nếu yêu cầu |

Một file `Game.apk` chưa có hash/commit là **artifact thiếu truy vết**. Một log build báo xanh nhưng artifact bị xóa là **chứng cứ không đủ để QA cài lại**. Một manifest ghi `PASS` nhưng không gắn vào kết quả test thực thì **chưa chứng minh chất lượng**.

### Khác biệt giữa checksum và chứng nhận nguồn gốc

- **SHA-256** chứng minh hai tệp có byte giống nhau với xác suất va chạm cực thấp; **không tự chứng minh file an toàn**.
- **Chữ ký số** có thể xác minh signing identity và tính toàn vẹn theo cơ chế nền tảng; kiểm tra đúng certificate/entitlement.
- **Provenance/attestation** có thể ràng buộc identity của builder và input; phải dựa trên nguồn dữ liệu tin cậy, không chỉ một file JSON do bất kỳ người nào tự sửa.

## 3. Sơ đồ truy vết hai chiều

~~~mermaid
flowchart TD
    A[Git commit và protected release ref] --> B[CI run / pinned toolchain]
    C[Unity Editor + package lock + SDK] --> B
    B --> D[Unity BuildReport + Editor log]
    D --> E[Raw Unity output]
    E --> F[Package / sign / export]
    F --> G[Final artifact + SHA-256]
    G --> H[QA install + runtime build identity]
    H --> I[Test report + review]
    I --> J[Release record + store track]
    J --> K[Crash/support report]
    K --> G
~~~

Truy vết **xuôi**: từ `git commit` tới CI run, artifact hash, track phát hành và thiết bị đã kiểm thử. Truy vết **ngược**: từ screenshot/crash có `build ID` về đúng artifact đã phân phối, symbols, logs và source.

### Sáu bất biến vận hành

1. **Mỗi CI run và biến thể build có ID riêng**, không dùng lại ID cũ.
2. **Artifact đã upload vào kho không được âm thầm ghi đè** trong thời hạn lưu.
3. Manifest chứa **hash của file cụ thể và stage cụ thể**, không chỉ tên.
4. Test report tham chiếu **build ID + artifact identity + platform/variant**.
5. Release approval tham chiếu **đúng artifact được QA thử**, không chỉ `1.6.2`.
6. Logs và symbols phải tìm lại được trong kỳ hỗ trợ đã công bố.

## 4. Version, build number, commit và hash không đồng nghĩa

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Release version** | `1.6.2` | Phiên bản sản phẩm người chơi thấy |
| **Android versionCode** | `16202` | Số build Android phục vụ quy tắc update/store |
| **iOS buildNumber** | `162.2` | Số build iOS theo policy Apple |
| **CI run ID** | `8942` | Định danh pipeline execution |
| **Build ID** | `ci-8942-android-prod` | Một biến thể output cụ thể |
| **Git commit** | `1111111111111111111111111111111111111111` | Source revision được checkout |
| **Artifact SHA-256** | `<64-hex-hash>` | Byte content của đúng tệp |
| **Release track** | `internal-testing`, `production` | Kênh phân phối |

**Hai bản cùng release version không nhất thiết cùng binary.** Một release candidate bị lỗi và bản sửa của nó có thể cùng tên `1.6.2` nhưng khác commit, build ID và SHA.

### Ba bẫy thường gặp

- `main`, `release/1.6` là branch/ref **có thể thay đổi**, không thay được full commit SHA trong release record.
- Một commit SHA không đủ nếu Unity version, external content, packages hoặc build options không được khóa.
- Hash của **unsigned artifact** không mặc nhiên bằng hash của **signed artifact**; ký, zip và store processing có thể đổi byte.

## 5. Artifacts nào phải lưu theo nền tảng?

| Unity target | Output thường gặp | Nên giữ | Điều hay bị quên |
| --- | --- | --- | --- |
| **Windows** | `Game.exe`, `Game_Data`, DLL/plugins | Toàn bộ folder/ZIP hoặc installer | Chỉ lưu `.exe` làm game không chạy |
| **macOS** | `.app`, có thể `.dmg/.pkg` | Bundle đã ký, phân phối, notarization evidence nếu cần | Bundle ID, entitlements và signing stage |
| **Linux** | Executable, data, runtime libs | Bộ output/installer/package | Permission/architecture/dependency |
| **Android** | `.apk` hoặc `.aab` | Build output, final signed upload, signing/upload logs | AAB upload ≠ APK được Play phân phối |
| **iOS** | Xcode project rồi archive/IPA | Xcode output khi cần, signed IPA/archive, export logs | Unity export ≠ TestFlight upload |
| **WebGL** | HTML, loader JS, WASM, data, streaming assets | Toàn bộ deployment snapshot và hash từng file | Chỉ lưu `index.html`/không lưu CDN config |
| **Dedicated Server** | Server binary, config/container image | Binary, image digest, protocol/content version | Client-server compatibility không được ghi |

### Hai cấp artifact

- **Raw Unity output** phục vụ điều tra import/build và tái ký theo chính sách.
- **Final distributable artifact** phục vụ xác nhận người dùng/QA thực sự nhận tệp nào.

Một dự án có thể giữ **cả hai**. Chúng phải có identity và hash **riêng**. Đối với Android Play App Signing, Google Play có thể tạo các split APK và ký APK phân phối bằng **app-signing key** khác **upload key** của AAB; không so hai file đó như thể phải có cùng SHA.

### WebGL là một bộ file

Một Unity WebGL build còn phụ thuộc cách máy chủ trả `Content-Encoding`, `Content-Type`, CDN cache và URL assets. Vì thế release record của WebGL cần **file hashes, deployment location, release manifest và cấu hình serving**, không chỉ ZIP lưu ở CI.

## 6. Những metadata cần có trong build manifest

~~~yaml
# Ví dụ, không phải file được tạo trong module.
schemaVersion: 1
product: Lantern Harbor
releaseVersion: "1.6.2"
buildId: "ci-8942-android-production"
gitCommit: "1111111111111111111111111111111111111111"
gitRef: "refs/tags/v1.6.2"
gitDirty: false
unityVersion: "<actual-editor-version>"
buildTarget: Android
buildVariant: Production
buildOptions: ["Release"]
scriptingBackend: IL2CPP
applicationId: "com.example.lanternharbor"
androidVersionCode: 16202
environment: production
packageLockSha256: "<sha256-of-lock>"
enabledScenesSha256: "<sha256-of-scene-list>"
addressablesCatalogId: "<if-used>"
pipelineRunId: "8942"
createdUtc: "<ISO-8601-UTC>"
artifact:
  name: "LanternHarbor-1.6.2-android-ci8942.aab"
  sizeBytes: "<actual-bytes>"
  stage: "signed-upload"
  sha256: "<actual-sha256>"
signingCertificateFingerprint: "<public-cert-sha256>"
qaStatus: NOT_TESTED
~~~

Các IDs và hashes là **giá trị giả định/placeholder** để học cấu trúc, không phải tệp đã được tạo.

| Nhóm | Metadata | Tác dụng |
| --- | --- | --- |
| **Source** | Commit SHA đầy đủ, tag, dirty state | Xác nhận code đang build |
| **Toolchain** | Unity version, SDK/NDK/JDK/Xcode/runner image | Điều tra compiler/SDK khác |
| **Dependencies** | Package lock, submodule, LFS, native plugins | Tránh floating dependency |
| **Build config** | Platform, profile, Development/Release, IL2CPP, defines, architecture | Giải thích hành vi khác giữa targets |
| **Product identity** | Application ID, version, platform build number | Install/update và store |
| **Content** | Scenes, Addressables catalog/bundles, remote config version | Biết tập tài nguyên thực |
| **Artifact** | Tên, loại, size, SHA-256, raw/signed/delivered stage | Xác nhận byte |
| **CI** | Run ID, time UTC, stage status | Mở logs chính xác |
| **Quality** | Tests, test devices, known issues, approver | Quyết định phát hành |
| **Security** | Public cert fingerprint, signature verification result | Không lưu private key |

Manifest là **bản chỉ mục chứng cứ**, chưa tự bảo đảm các giá trị đúng. Phải xác nhận thực tế Git checkout, toolchain, artifact và QA report.

## 7. Chốt nguồn build: Git, Unity Editor và package lock

Một mã commit sạch vẫn không bảo đảm binary có thể tái tạo nếu:

- Unity Editor version hoặc platform module của runner đổi.
- Package `manifest.json` trỏ dependency không được khóa, registry trả phiên bản khác.
- Git LFS checkout thiếu texture/audio/video binary.
- Submodule đang checkout revision khác.
- SDK/NDK/JDK/Xcode được cập nhật ngoài dự kiến.
- Scripting backend/managed stripping/defines/graphics API bị sửa ở CI.
- Addressables remote catalogs hoặc backend config đổi theo thời gian.

### Kiểm tra trước khi build

~~~text
1. Checkout pinned commit / protected release tag
2. Kiểm tra working tree sạch
3. Xác minh Unity Editor và modules đúng version
4. Ghi hashes của Packages/manifest.json + packages-lock.json
5. Xác minh LFS/submodule/native plugin revisions
6. Đọc build profile, scenes, defines và platform metadata
7. Cấp build ID duy nhất
8. Chỉ sau đó mới bắt đầu Unity build
~~~

**Không ghi “Git clean” chỉ vì JSON đặt `gitDirty: false`.** Pipeline phải chạy Git status/check thực trên source checkout và ghi kết quả. Nếu team cần build từ một patch chưa commit, phải ghi patch hash/diff hoặc chặn release theo policy.

### Unity content có thể đổi mà C# không đổi

Một Scene bị loại khỏi Build Settings, một prefab UI đổi reference hoặc một texture bị import khác có thể làm game sai dù gameplay code giữ nguyên. Vì vậy giữ **scene list, Unity Editor version, import/settings và content hashes phù hợp**.

## 8. Build ID và tên artifacts không ghi đè

Đặt tên có thể đọc được, nhưng **không thay checksum bằng tên**:

~~~text
<game>-<version>-<target>-<variant>-<buildId>.<ext>

LanternHarbor-1.6.2-android-prod-ci8942.aab
LanternHarbor-1.6.2-win64-qa-ci8942.zip
LanternHarbor-1.6.2-webgl-prod-ci8942.zip
~~~

### Cấu trúc kho mẫu

~~~text
artifact-repository/
  LanternHarbor/
    1.6.2/
      ci-8942/
        manifest/
        logs/
        tests/
        android/
          raw/
          signed/
        win64/
          player/
          archive/
        webgl/
          deployment/
        checksums/
~~~

Cấu trúc trên chỉ minh họa **kho lưu CI**, không phải folder cần tạo trong module. Tệp artifact sau khi chốt phải được lưu dưới object name không tái sử dụng, có checksum và quyền upload/delete rõ ràng. Nếu dùng object storage, có thể bật **versioning/immutable retention** cho bản đã phát hành.

### Không phụ thuộc đường dẫn máy build

Tránh đưa đường dẫn như `C:\Users\Alice\Desktop\release` thành key chính trong manifest. Dùng **relative path trong artifact bundle hoặc URI của kho có quyền truy cập**. Nếu buộc lưu absolute path để debug, không dựa vào nó để tải lại sau vài tháng.

## 9. CI pipeline: mỗi stage phải trả kết quả riêng

~~~mermaid
flowchart TD
    A[Checkout commit và dependency] --> B[Validate metadata]
    B --> C[Unity Tests theo policy]
    C --> D[Unity Build]
    D --> E{BuildReport Succeeded?}
    E -- Không --> F[Giữ failure logs]
    E -- Có --> G[Package / Signing / Export]
    G --> H[Kiểm tra artifact metadata/signature]
    H --> I[Compute SHA-256 và upload immutable]
    I --> J[QA smoke đúng artifact]
    J --> K{Gates PASS?}
    K -- Không --> L[Issue / blocked]
    K -- Có --> M[Approve release track]
~~~

| Stage | Chứng cứ lưu | Kết quả |
| --- | --- | --- |
| Checkout | Full commit SHA, Git status, toolchain info | PASS/FAIL |
| Test | Unity Test Framework XML/JSON logs | Test counts, failed tests |
| Build | Editor log, BuildReport summary, output inventory | BuildResult và duration |
| Package | ZIP/APK/AAB/archive info | File/size/version/architecture |
| Sign | Signing verification result, certificate fingerprint công khai | PASS/FAIL/BLOCKED |
| Upload | Store track/project/upload receipt | Đã nhận hay bị từ chối |
| QA | Device/platform, case IDs, artifact hash, logs | PASS/FAIL/NOT_TESTED |
| Publish | Approval, timestamp, rollout/rollback plan | Release decision |

**BuildReport Succeeded không bằng Release PASS.** Đặc biệt Android signing, iOS Xcode export, WebGL serving/CDN và QA thiết bị đích là các giai đoạn riêng.

## 10. Dùng Unity BuildReport để ghi kết quả có cấu trúc

Unity `BuildPipeline.BuildPlayer` trả về `BuildReport` trong Unity Editor. `BuildReport.summary` có result, elapsed time, total size và output path. Ví dụ chỉ minh họa **Windows Standalone**; Android/iOS/WebGL có output và post-processing khác.

### Editor/CiBuildWindows.cs

~~~csharp
#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

public static class CiBuildWindows
{
    [Serializable]
    public sealed class BuildMetadata
    {
        public string buildId;
        public string sourceCommit;
        public string releaseVersion;
        public string unityVersion;
        public string target;
        public string options;
        public string outputPath;
        public string result;
        public string startedUtc;
        public string finishedUtc;
        public long reportedTotalSizeBytes;
        public double reportedDurationSeconds;
    }

    public static void Run()
    {
        string buildId =
            Environment.GetEnvironmentVariable("CI_BUILD_ID");
        string commit =
            Environment.GetEnvironmentVariable("CI_COMMIT_SHA");
        string root =
            Environment.GetEnvironmentVariable("CI_OUTPUT_ROOT");

        if (string.IsNullOrWhiteSpace(buildId) ||
            string.IsNullOrWhiteSpace(root) ||
            !Regex.IsMatch(commit ?? "", @"^[0-9a-fA-F]{40}$"))
        {
            throw new InvalidOperationException(
                "CI metadata environment chưa hợp lệ.");
        }

        if (EditorUserBuildSettings.activeBuildTarget !=
            BuildTarget.StandaloneWindows64)
        {
            throw new InvalidOperationException(
                "CI runner chưa chọn StandaloneWindows64.");
        }

        string[] scenes = EditorBuildSettings.scenes
            .Where(s => s.enabled)
            .Select(s => s.path)
            .ToArray();

        if (scenes.Length == 0)
            throw new InvalidOperationException(
                "Không có enabled scenes.");

        string playerPath =
            Path.Combine(root, "Player", "LanternHarbor.exe");

        Directory.CreateDirectory(
            Path.GetDirectoryName(playerPath));

        DateTime started = DateTime.UtcNow;

        var options = new BuildPlayerOptions
        {
            scenes = scenes,
            locationPathName = playerPath,
            target = BuildTarget.StandaloneWindows64,
            options = BuildOptions.None
        };

        BuildReport report =
            BuildPipeline.BuildPlayer(options);

        var summary = report.summary;

        var manifest = new BuildMetadata
        {
            buildId = buildId,
            sourceCommit = commit,
            releaseVersion = PlayerSettings.bundleVersion,
            unityVersion = Application.unityVersion,
            target = options.target.ToString(),
            options = options.options.ToString(),
            outputPath = summary.outputPath,
            result = summary.result.ToString(),
            startedUtc = started.ToString("O"),
            finishedUtc = DateTime.UtcNow.ToString("O"),
            reportedTotalSizeBytes = Convert.ToInt64(summary.totalSize),
            reportedDurationSeconds =
                summary.totalTime.TotalSeconds
        };

        string metaDir =
            Path.Combine(root, "Metadata");

        Directory.CreateDirectory(metaDir);

        File.WriteAllText(
            Path.Combine(metaDir, "unity-build-stage.json"),
            JsonUtility.ToJson(manifest, true));

        if (summary.result != BuildResult.Succeeded)
        {
            throw new InvalidOperationException(
                "Unity BuildReport failed: " + summary.result);
        }

        Debug.Log(
            "[CI_BUILD_OK] " + buildId +
            " commit=" + commit);
    }
}
#endif
~~~

### Giới hạn của đoạn code

1. Chỉ dành cho **Editor**, đặt trong Editor assembly/thư mục `Editor`.
2. CI chọn target **StandaloneWindows64** trước khi gọi `Run`; không đổi enum và vẫn dùng `.exe` cho Android/iOS.
3. `summary.totalSize` là số theo Unity BuildReport, **không nhất thiết là file ZIP sau ký/đóng gói**.
4. Chưa ghi đầy đủ app ID, scripting backend, package lock hoặc assets; cần bổ sung manifest ở tầng CI.
5. Biến môi trường `CI_COMMIT_SHA` có format đúng **không tự chứng minh checkout sạch**; CI phải so với Git.
6. Nếu Unity crash trước khi có `BuildReport`, JSON này có thể chưa tồn tại; cần **lưu Editor log ở bước cuối cùng kể cả khi fail**.
7. Code chưa kiểm soát quyền/sanitize `CI_OUTPUT_ROOT`; trong CI thực cần giới hạn thư mục output theo workspace đã được phê duyệt.
8. `BuildOptions.None` chỉ minh họa non-development build, không cam kết đã cấu hình stripping/IL2CPP/security đúng.

### PowerShell gọi Unity batchmode (một dòng, không phụ thuộc shell nối dòng)

~~~powershell
# CI đã cấp CI_BUILD_ID, CI_COMMIT_SHA, CI_OUTPUT_ROOT.
& $UnityEditor -batchmode -nographics -quit -projectPath $ProjectPath -buildTarget StandaloneWindows64 -executeMethod CiBuildWindows.Run -logFile $EditorLog

if ($LASTEXITCODE -ne 0) {
    throw "Unity process exited with code $LASTEXITCODE"
}
~~~

**Lưu ý:** `-executeMethod` chỉ chạy method khi script đã compile đúng. CI còn phải kiểm tra `BuildReport` và output thực; không chỉ nhìn exit code. Mỗi platform cần script/profile xuất file và post-process đúng hệ đó.


## 11. SHA-256: xác nhận tệp sau đúng giai đoạn

Hash SHA-256 giúp xác nhận **byte tệp không thay đổi** giữa nơi CI tạo ra, kho lưu trữ và máy QA tải về. Nó không chứng minh artifact an toàn, không xác nhận người ký và không thay thế test.

~~~text
Unity raw output
    ↓ (package / ZIP)
Packaged artifact + SHA-A
    ↓ (sign / export)
Signed artifact + SHA-B
    ↓ (store processing, nếu có)
Store-delivered artifact + identity/version/signing info
~~~

**SHA-A và SHA-B có thể khác nhau hợp lệ.** Với Android, AAB ký bằng upload key và APK Google Play phân phối có thể khác cả định dạng lẫn signing certificate. Với iOS, Unity Xcode output và IPA sau Xcode export cũng là hai giai đoạn khác.

### PowerShell: tính hash của artifact thực

~~~powershell
$artifact = 'D:\ci\output\LanternHarbor-1.6.2-android-ci8942.aab'

if (-not (Test-Path -LiteralPath $artifact -PathType Leaf)) {
    throw "Missing artifact: $artifact"
}

$fileInfo = Get-Item -LiteralPath $artifact
$checksum = Get-FileHash -Algorithm SHA256 -LiteralPath $artifact

[pscustomobject]@{
    File = $fileInfo.Name
    SizeBytes = $fileInfo.Length
    SHA256 = $checksum.Hash
}
~~~

Đây là **lệnh minh họa**, không được thực thi trong bài; đường `D:\ci\output` không phải artifact có thật ở workspace. Trong pipeline, lưu kết quả vào **checksums manifest** và so với file đã upload/tải lại, không chỉ in ra terminal.

### Vì sao không đặt hash của manifest ngay trong chính manifest?

Nếu tệp manifest chứa hash của **chính nó**, mỗi lần ghi hash làm byte nội dung đổi và tạo vấn đề tự tham chiếu. Quy trình đơn giản:

1. Đóng gói/ký xong và không sửa artifact nữa.
2. Tính hash của từng artifact cuối.
3. Tạo manifest chứa những hash đó.
4. Nếu cần bảo đảm integrity của manifest, **ký hoặc tạo hash riêng cho manifest** rồi lưu ở metadata bên ngoài.
5. Upload artifacts + manifest theo **release record không bị ghi đè**.

Không coi một hash giống nhau giữa hai bản là chứng minh **cả build environment giống nhau**; nó chỉ chứng minh byte artifact đã hash giống nhau.

## 12. Log nhiều nguồn: phân biệt stage để tìm đúng lỗi

| Log | Nơi phát sinh | Dùng để điều tra |
| --- | --- | --- |
| **CI job/runner** | Checkout, shell scripts, cache, upload | Exit codes, dependencies, lifecycle pipeline |
| **Unity Editor** | `-logFile`, import, compile, BuildPipeline | Script exceptions, asset import, player build |
| **Unity Test Framework** | EditMode/PlayMode | Test name, expected/actual, stack traces |
| **Unity BuildReport** | `BuildPipeline.BuildPlayer` | Build result, target, output, size/time |
| **Gradle/Android** | Android export, merge/signing | Gradle variant, manifest merge, APK/AAB |
| **Xcode/iOS** | Archive/export, signing/provisioning | IPA, entitlements, native compile |
| **Web/CDN deploy** | Server/object store/CDN | Asset upload, MIME/encoding, cache invalidation |
| **Device Player** | Android/iOS/PC/macOS/WebGL runtime | Crash, load, save, input, performance |
| **Store upload** | Play Console/App Store Connect/other | Track, app version, signing checks và upload receipt |

### Structured log event (minh họa)

~~~json
{
  "timestampUtc": "2026-12-15T08:00:00Z",
  "level": "ERROR",
  "buildId": "ci-8942-android-prod",
  "stage": "sign-android",
  "target": "Android",
  "category": "SIGNING_IDENTITY_MISMATCH",
  "artifact": "LanternHarbor-1.6.2-android-ci8942.aab",
  "message": "Certificate fingerprint does not match the approved upload identity"
}
~~~

Đây là **giả lập**, không có signing error thực. Nhật ký hữu ích có **stage, category, timestamp UTC, buildId và context đủ để mở đúng CI run**, nhưng không cần in credential hoặc dump toàn bộ môi trường.

### Bảy quy tắc để logs có giá trị

1. Gắn **buildId/stage** vào các thông điệp quan trọng; nếu nhiều pipeline jobs song song, log còn cần **job ID và platform**.
2. Ghi **kết quả và duration mỗi stage**. Không chỉ thông báo `Done` khi bước ký/upload thực ra chưa chạy.
3. Phân biệt **warning**, **test failure**, **build failure**, **upload rejection**, **runtime failure**.
4. Giữ **full Editor log và test result files**, không chỉ 20 dòng cuối.
5. Đặt timezone thống nhất (ví dụ UTC ISO-8601) để so với request/store logs.
6. Dùng **redaction + access policy**: không log access tokens, API keys, passwords hoặc nội dung người chơi không cần thiết.
7. Với dữ liệu lớn, có thể nén và index; nhưng phải giữ đủ raw detail để truy tìm stack trace.

## 13. Giữ log ngay cả khi pipeline thất bại

Một trường hợp nguy hiểm: Unity crash trước khi trả `BuildReport`. Nếu CI chỉ upload log trong nhánh success, mọi bằng chứng sẽ biến mất.

### Luồng an toàn

~~~mermaid
flowchart TD
    A[CI start] --> B[Checkout / tests / Unity Build]
    B --> C{Stage succeeded?}
    C -- Không --> D[Capture error code + partial log]
    C -- Có --> E[Package / sign / upload]
    D --> F[Finally: lưu log + manifest status FAILED]
    E --> G[Finally: lưu log + artifact inventory]
    F --> H[Issue / diagnosis]
    G --> I[QA / release gate]
~~~

Một số CI providers có bước chạy **always/finally**, nhưng tên và semantics khác nhau. Khâu thu thập log nên chạy dù build stage lỗi, song vẫn **không được biến job thành success** chỉ vì upload log thành công.

### Các lỗi thiết kế phải tránh

- `catch (Exception)` rồi bỏ qua exception trong Editor build method.
- Dùng file output cũ từ working folder khi build mới FAIL.
- Chỉ archive `Editor.log` sau điều kiện success.
- Gắn kết quả `PASS` mặc định khi test report file không tồn tại.
- Xóa workspace trước khi log collector hoàn tất.
- Ghi đè nhiều log `Editor.log` của Android, Windows và WebGL vào cùng một object name.
- Dùng tên chung `artifact.zip` mà không có run ID, khiến bước cleanup xóa nhầm release đã phê duyệt.

### Cách phân loại incomplete build

| Trạng thái | Có thể lưu artifact? | Có được phát hành? |
| --- | --- | --- |
| `SUCCEEDED` | Có, nếu kiểm toàn vẹn | Chỉ sau QA/signing/approval |
| `FAILED` | Có, để chẩn đoán, ghi nhãn `FAILED` | **Không** |
| `CANCELLED` | Có thể lưu log/partial files | **Không** |
| `UNKNOWN/NO_REPORT` | Chỉ lưu để điều tra | **Không**, đến khi xác minh |
| `BLOCKED` | Có thể giữ artifact chưa được ký/QA | **Không** |

## 14. Báo cáo QA chỉ có hiệu lực cho đúng artifact

Hai lần build cùng `1.6.2` không có nghĩa file giống nhau. Một prefab UI sửa sau run 8942 tạo ra run 8943: **kết quả QA cũ không được sao chép sang build mới**.

| Test record | Build ID | Hash tượng trưng | Target | Status |
| --- | --- | --- | --- | --- |
| `QA-101` | `ci-8942` | `SHA-A` | Android low tier | PASS ở ca đã thử |
| `QA-102` | `ci-8942` | `SHA-A` | Android high tier | PASS |
| `QA-103` | `ci-8943` | `SHA-B` | Android low tier | **NOT_TESTED** |
| `QA-104` | `ci-8942` | `SHA-A` | Windows | Không thể dùng để duyệt `SHA-B` Android |

`SHA-A/SHA-B` là nhãn minh họa, không phải hash hợp lệ.

### Test report phải có gì?

- Build ID, release version, platform variant và artifact hash/identity.
- QA device ID, OS, hardware/graphics API, phiên bản Unity/runtime được ghi khi cần.
- Test case ID, steps, expected/actual, pass/fail, issue ID, tester/time.
- Điều kiện scene, input, network, FPS/frame time/memory metrics khi ca liên quan.
- Logs/screenshots/profiler captures an toàn về quyền riêng tư.
- Kết quả **fresh install** và **upgrade** riêng nếu bản phát hành cần bảo toàn dữ liệu.

**Không dùng raw unique device ID hoặc thông tin tài khoản riêng tư của người chơi làm mã thiết bị QA.** Dùng mã inventory được kiểm soát.

## 15. Một release gate có thể kiểm tra tự động

Cần chặn nhãn “Ready to publish” khi thiếu một trong các bằng chứng quan trọng. Ví dụ dùng **C# thuần** để kiểm tra metadata đã được hệ CI/QA đưa vào. Nó không tự ký hay chạy test.

### ReleaseEvidenceGate.cs

~~~csharp
using System;
using System.Text.RegularExpressions;

public enum ReleaseEvidenceStatus
{
    Ready,
    Failed,
    MissingEvidence
}

public sealed class ReleaseEvidence
{
    public string BuildId;
    public string GitCommit;
    public string ArtifactSha256;
    public string TestedArtifactSha256;

    public bool BuildSucceeded;
    public bool SigningVerified;
    public bool TestsExecuted;
    public bool TestsPassed;
    public bool ApprovalRecorded;
}

public static class ReleaseEvidenceGate
{
    private static readonly Regex Sha256Format =
        new Regex(@"^[0-9a-fA-F]{64}$");

    private static readonly Regex GitCommitFormat =
        new Regex(@"^[0-9a-fA-F]{40}$");

    public static ReleaseEvidenceStatus Evaluate(
        ReleaseEvidence evidence)
    {
        if (evidence == null)
            throw new ArgumentNullException(nameof(evidence));

        if (!evidence.BuildSucceeded ||
            (evidence.TestsExecuted && !evidence.TestsPassed))
            return ReleaseEvidenceStatus.Failed;

        if (string.IsNullOrWhiteSpace(evidence.BuildId) ||
            !GitCommitFormat.IsMatch(evidence.GitCommit ?? "") ||
            !Sha256Format.IsMatch(evidence.ArtifactSha256 ?? "") ||
            !Sha256Format.IsMatch(
                evidence.TestedArtifactSha256 ?? ""))
        {
            return ReleaseEvidenceStatus.MissingEvidence;
        }

        if (!string.Equals(
            evidence.ArtifactSha256,
            evidence.TestedArtifactSha256,
            StringComparison.OrdinalIgnoreCase))
        {
            return ReleaseEvidenceStatus.Failed;
        }

        if (!evidence.SigningVerified ||
            !evidence.TestsExecuted ||
            !evidence.ApprovalRecorded)
        {
            return ReleaseEvidenceStatus.MissingEvidence;
        }

        return ReleaseEvidenceStatus.Ready;
    }
}
~~~

**Ý nghĩa chính sách minh họa:**

- Build thất bại hoặc tests đã chạy và FAIL → **Failed**.
- Thiếu metadata có format hợp lệ hoặc thiếu chứng cứ signing/tests/approval → **MissingEvidence**.
- QA hash khác artifact dự kiến phát hành → **Failed**, vì đang phê duyệt sai file.
- Chỉ khi tất cả điều kiện mẫu có bằng chứng mới → **Ready**.

**Giới hạn:** Booleans `SigningVerified`, `TestsPassed` và `ApprovalRecorded` cần được ràng buộc tới **nguồn tin cậy** và đúng artifact; mã này không tự chứng minh chứng chỉ ký hợp lệ. Một game WebGL không áp signing mobile phải có **policy theo target**, không đơn giản đặt `SigningVerified = true` mà không có quyết định chính thức.

### NUnit test chống phê duyệt nhầm artifact

~~~csharp
using NUnit.Framework;

public sealed class ReleaseEvidenceGateTests
{
    private static ReleaseEvidence ValidEvidence()
    {
        const string sha =
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" +
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";

        return new ReleaseEvidence
        {
            BuildId = "ci-8943-android-prod",
            GitCommit =
                "1111111111111111111111111111111111111111",
            ArtifactSha256 = sha,
            TestedArtifactSha256 = sha,
            BuildSucceeded = true,
            SigningVerified = true,
            TestsExecuted = true,
            TestsPassed = true,
            ApprovalRecorded = true
        };
    }

    [Test]
    public void CompleteEvidence_IsReady()
    {
        Assert.AreEqual(
            ReleaseEvidenceStatus.Ready,
            ReleaseEvidenceGate.Evaluate(ValidEvidence()));
    }

    [Test]
    public void TestedDifferentArtifact_IsFailed()
    {
        var e = ValidEvidence();
        e.TestedArtifactSha256 =
            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb" +
            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";

        Assert.AreEqual(
            ReleaseEvidenceStatus.Failed,
            ReleaseEvidenceGate.Evaluate(e));
    }

    [Test]
    public void NoTests_IsMissingEvidence()
    {
        var e = ValidEvidence();
        e.TestsExecuted = false;

        Assert.AreEqual(
            ReleaseEvidenceStatus.MissingEvidence,
            ReleaseEvidenceGate.Evaluate(e));
    }

    [Test]
    public void BuildFailure_IsFailed()
    {
        var e = ValidEvidence();
        e.BuildSucceeded = false;

        Assert.AreEqual(
            ReleaseEvidenceStatus.Failed,
            ReleaseEvidenceGate.Evaluate(e));
    }
}
~~~

Các hash `aaaa...` và `bbbb...` chỉ là **test fixtures có cú pháp 64 hex**, không phải hash thực. Tests chứng minh **policy kiểm tra dữ liệu**, không chứng minh Unity Player, Android/iOS signing hay QA trên thiết bị đã được thực hiện.

## 16. Runtime build identity: nối bug report tới artifact

Người chơi không gửi kèm file AAB/IPA. Hãy hiển thị hoặc ghi **metadata không nhạy cảm** để support xác định đúng release.

### RuntimeBuildIdentity.cs

~~~csharp
using System;
using UnityEngine;

[Serializable]
public sealed class RuntimeBuildIdentity
{
    public string appVersion;
    public string releaseBuildId;
    public string sourceCommit;
    public string unityVersion;
    public string platform;
    public string appIdentifier;
    public string graphicsApi;
}

public sealed class RuntimeBuildIdentityReporter : MonoBehaviour
{
    [SerializeField]
    private string buildId = "<set-by-CI>";

    [SerializeField]
    private string commit = "<set-by-CI>";

    public RuntimeBuildIdentity Capture()
    {
        return new RuntimeBuildIdentity
        {
            appVersion = Application.version,
            releaseBuildId = buildId,
            sourceCommit = commit,
            unityVersion = Application.unityVersion,
            platform = Application.platform.ToString(),
            appIdentifier = Application.identifier,
            graphicsApi =
                SystemInfo.graphicsDeviceType.ToString()
        };
    }

    private void Start()
    {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        Debug.Log(
            "[BUILD_IDENTITY] " +
            JsonUtility.ToJson(Capture()));
#endif
    }
}
~~~

### Điều cần bổ sung khi tích hợp

1. `buildId`/`commit` phải được **CI inject vào asset/config trước build**; giữ nguyên `<set-by-CI>` phải là lỗi preflight.
2. Một commit có thể cho ra nhiều variants, nên build ID phải phân biệt **target và môi trường**.
3. `Application.version`/`Application.identifier` không chứng minh **artifact SHA hoặc signer**; cần tra release manifest bên CI.
4. Đối với content tải động (Addressables), nên ghi thêm **active catalog/content version** nếu nó ảnh hưởng bug.
5. Không ghi deviceUniqueIdentifier, access token, email, save content riêng tư hoặc dữ liệu không cần thiết.
6. Nếu có support screen trong production, chỉ hiển thị metadata được duyệt, không đưa bí mật từ CI sang client.

## 17. Addressables, scene list, IL2CPP và plugin version cũng phải truy vết

Một project Unity có thể thay đổi khi code C# vẫn cùng commit:

| Thành phần | Vì sao thay đổi kết quả build? | Metadata nên giữ |
| --- | --- | --- |
| **Scene Build Settings** | Sai thứ tự/thiếu scene ảnh hưởng load/boot | Enabled scene list và hash |
| **Unity Editor/importer** | Import mesh/texture/shader khác | Full Editor version |
| **Packages** | Input System, URP, Netcode, Localization thay API/runtime | `manifest.json`/`packages-lock.json` hashes |
| **Scripting backend** | Mono/IL2CPP, AOT/reflection, stripping | Backend, architecture, defines |
| **Native plugin** | Android/iOS/PC load/ABI/signing khác | Plugin versions + target enablement |
| **Addressables** | Remote catalog/bundles có thể đổi mà binary không đổi | Catalog ID, bundle hashes, deployment time |
| **Quality/render** | Shader variants, graphics API, memory/perf | Build profile, render settings |
| **Save schema** | Upgrade làm mất dữ liệu dù scene đúng | Schema/version migration report |

### Với Addressables

Khi game tải bundle từ CDN, **APK hash không đủ** để tái hiện lỗi nếu catalog remote đã thay. Release record cần ghi **đúng content state** đã phân phối, và support report nên biết client dùng catalog nào khi lỗi xảy ra. Không ghi đè những content URLs bất biến mà không tăng version/hash phù hợp.

### Với WebGL

Lưu toàn bộ `index.html`, loader, WASM, JS, data, file hashes và cấu hình serving. Đường triển khai có thể trả Brotli sai `Content-Encoding` hoặc cache HTML từ bản trước: QA cần so **response public và active build marker**, không chỉ ZIP trong CI.

## 18. Signing evidence, crash symbols và kiểm soát quyền

### Khác nhau giữa signing metadata và secret

| Có thể lưu làm metadata | Không lưu trong manifest/log thông thường |
| --- | --- |
| Certificate fingerprint công khai | Private key / `.p12` password |
| Android signing scheme/verification result | Keystore password/key password |
| App ID, iOS Team ID, entitlement list khi phù hợp | Apple private API key/token |
| Store track và upload receipt | OAuth refresh token, session cookie |
| CI secret reference name có kiểm soát | Giá trị secret được inject |
| Signing job ID/approver | Dữ liệu user/account cá nhân không cần thiết |

Nếu CI log lộ secret, không chỉ xóa dòng log rồi tiếp tục: cần xử lý theo **incident/rotation/access revocation policy**. Cấp quyền tối thiểu cho runner, tách PR jobs và production signing jobs.

### Symbols để điều tra crash

Với IL2CPP/native crash, symbols/dSYM/mapping tương ứng build giúp symbolicate stack trace. Giữ đúng **build ID, architecture, symbol identity và raw/signed output stage**. Không dùng symbol file build 8943 để phân tích crash của build 8942 chỉ vì cùng version `1.6.2`.

### Retention và quyền truy cập

| Nhóm | Gợi ý ưu tiên |
| --- | --- |
| Published release + symbols + signing evidence | Giữ dài theo kỳ hỗ trợ và policy |
| Release candidate được QA duyệt | Giữ đủ cho rollout/rollback |
| Failed build logs | TTL ngắn hơn nhưng đủ điều tra |
| Nightly/PR artifacts | TTL tối ưu chi phí |
| Debug logs có dữ liệu nhạy cảm | Quyền hạn chế, retention thích hợp |

Không có một số ngày retention bắt buộc cho mọi game. Với production artifacts, cân nhắc **object versioning/immutability, encryption, audit logs và backup**. Quyền đọc test build của studio có thể khác quyền xem public store release; không dùng public bucket mặc định.

## 19. Bài thực hành: hai CI runs có cùng version 1.6.2

**Bối cảnh:** game Unity có `MainMenu → Arena → Results` và nút Pause. Bản QA đầu tiên bị lỗi sau khi chuyển scene. Nhóm sửa prefab reference rồi build lại. Cả hai đều hiển thị version `1.6.2`, nên cần thiết lập chuỗi chứng cứ để không phát hành nhầm bản cũ.

### Dữ kiện đã cho

| Thuộc tính | Run A | Run B |
| --- | --- | --- |
| CI run | **8942** | **8943** |
| Build ID gốc | `ci-8942` | `ci-8943` |
| Version | `1.6.2` | `1.6.2` |
| Commit minh họa | `1111111111111111111111111111111111111111` | `2222222222222222222222222222222222222222` |
| Thay đổi | Pause lỗi sau scene reload | Đã sửa reference prefab Pause |
| Windows QA | **FAIL** | **NOT_TESTED** ban đầu |
| Android QA | **FAIL** | **NOT_TESTED** ban đầu |
| WebGL QA | NOT_TESTED | NOT_TESTED |
| Artifact SHA | Phải đo từ file A | Phải đo từ file B |
| Signing | Theo environment được phép | Chưa có chứng cứ |
| Trạng thái phát hành | BLOCKED | NOT_TESTED cho đến khi retest |

Những giá trị trên là **dữ liệu bài tập**, không phải source commit/CI artifacts có thật trong workspace. Không tự điền một SHA tưởng tượng rồi công bố artifact verified.

### Phần A — Manifest và build identity

1. Với mỗi run và target, tạo một **build ID riêng**, chẳng hạn `ci-8943-win64-qa` và `ci-8943-android-qa`.
2. Ghi commit SHA đầy đủ, Git clean state, Unity Editor version, toolchain, package lock hash.
3. Ghi Build Profile, scripting backend, scene list, defines, product ID/version và environment.
4. Xác định nơi CI sẽ xuất Editor logs, BuildReport summary và tests.
5. Đặt tên artifact không overwrite theo run/target/variant.

### Phần B — Sinh và kiểm tra artifacts

6. Trong một Unity project thử được cấp phép, tích hợp `CiBuildWindows.Run`; CI chọn đúng `StandaloneWindows64`.
7. Kiểm tra Unity exit code **và** `BuildReport.summary.result`; nếu FAIL lưu logs và dừng release.
8. Lưu **exe + data/plugins** trong Windows ZIP; với Android lưu AAB/APK theo target và signing stage.
9. Với WebGL, lưu HTML/JS/WASM/data và manifest file hashes; ghi deployment/caching config.
10. Tính SHA-256 sau đúng stage package/sign, ghi size và artifact URI.
11. Thử tải lại artifact từ kho, tính lại hash và so. Đường dẫn upload phải không ghi đè.
12. Giữ Editor log, test results, signing/upload logs và metadata ở thư mục/hệ object storage cùng run ID.

### Phần C — QA và release decision

13. Chạy run A, tái hiện lỗi Pause, lưu build ID/hashes, test steps và log.
14. **Không chuyển PASS** chỉ vì code run B đã có bản sửa.
15. Cài đúng artifact của run B, xem runtime identity rồi chạy lại Pause/scene transition.
16. Test Android/iOS/WebGL trên thiết bị/trình duyệt đích nếu scope phát hành yêu cầu; đừng lấy Windows QA làm bằng chứng cho Android.
17. Nếu WebGL dùng Addressables hoặc CDN, xác nhận đúng content catalog và không trộn assets của 8942/8943.
18. Ghi signing certificate fingerprint/store upload identity khi có, không log private secrets.
19. Tạo release approval record tham chiếu **đúng artifact đã QA**, gồm known issues và người duyệt.
20. Thử giả lập một support ticket chỉ ghi “v1.6.2”: yêu cầu thêm **build ID/platform/installed identity** để xác định thuộc run A hay B.

### Bảng báo cáo cần điền

| Gate | Run A | Run B | Nguồn chứng cứ |
| --- | --- | --- | --- |
| Source SHA và Git sạch | … | … | Checkout log |
| Unity/toolchain/package lock | … | … | Manifest |
| BuildReport `Succeeded` | … | … | Unity build-stage JSON |
| Artifact SHA-256 | … | … | Checksum |
| Signing/upload verified | … | … | Signing/store logs |
| QA đúng artifact | … | … | Test report + hash |
| Pause sau reload scene | **FAIL** | **NOT_TESTED ban đầu** | Reproduction |
| WebGL asset hashes | NOT_TESTED | NOT_TESTED | Deployment record |
| Release decision | **BLOCKED** | **NOT_TESTED ban đầu** | Approval record |

**Dấu “…” là thông tin chưa được cung cấp**, không tự coi là PASS. Khi chưa có quyền ký/store, ghi **BLOCKED**, không tạo fake signing evidence.

### Tự đối chiếu

- Run **8942** bị chặn vì đã có lỗi Pause được tái hiện.
- Run **8943** có commit khác nhưng **chưa được phê duyệt** trước khi có QA trên đúng artifacts.
- Version giống nhau không chứng minh file giống nhau; cần **build ID + checksum + target**.
- Windows ZIP, Android AAB và WebGL ZIP là ba artifacts khác, cần ba hashes khác.
- Nếu Crash Report đến từ run A, phải dùng symbols/logs **run A** để chẩn đoán.
- Release approval phải trỏ tới tệp thật đã thử, không tới branch `release/1.6` có thể dịch chuyển.

### Tiêu chí nghiệm thu bài thực hành

1. Có chuỗi hai chiều **commit ↔ CI run ↔ artifact ↔ QA record**.
2. Mỗi biến thể build có ID riêng và artifact path không bị ghi đè.
3. Manifest ghi Unity/toolchain, dependencies, target/profile, scenes và version.
4. SHA-256 đúng **tệp đã lưu ở stage tương ứng**.
5. Logs/test reports còn lại khi stage FAIL.
6. QA result chỉ có hiệu lực cho đúng hash/target/build.
7. Signing secrets không xuất hiện trong logs/manifests.
8. Có thể tìm lại symbols/Player logs theo build ID.
9. Không biến **NOT_TESTED/BLOCKED** thành PASS.
10. Có release approval và retention/access policy rõ.

## 20. Chẩn đoán lỗi qua chuỗi chứng cứ

| Triệu chứng | Kiểm tra đầu tiên | Bằng chứng cần xem |
| --- | --- | --- |
| QA báo “v1.6.2 lỗi” | Hỏi build ID, platform, app identity | Runtime identity + QA test |
| CI xanh nhưng artifact thiếu | BuildReport, output folder, upload stage | Editor log + artifact inventory |
| Windows game không chạy | ZIP đủ `Game_Data`/DLL/plugins chưa? | Hash + ZIP structure |
| Android bản store không login | Signing fingerprint, app ID, store track | Upload/store record |
| iOS signing sai | Team/certificate/entitlements | Xcode archive/export logs |
| WebGL hiện scene cũ | Cache/CDN/index/loader content | Asset hashes và HAR |
| Crash thiếu symbol | Symbols có khớp build/architecture không? | Symbol archive |
| Tests chạy trên A nhưng release B | QA artifact hash không khớp | Release record vs test report |
| Cùng SHA nhưng build khác | Unity version, package lock, dirty tree | Toolchain manifest |
| CI log lộ token | Pipeline logging/permissions | Incident response log |
| Addressables content thay đổi | Active catalog khác | Content version/deployment |
| Hai CI runs ghi đè output | Object key không có run ID | Storage audit/versioning |

**Nguyên tắc xử lý:** khi có production bug, **đừng xóa hoặc rebuild đè artifact cũ trước khi xác định build người chơi đã cài**. Khóa được artifact identity, giữ logs/symbols rồi mới tạo hotfix với build ID mới.

## 21. Câu hỏi ôn tập

1. Artifact, manifest, log và release record khác nhau thế nào?
2. Vì sao `Application.version` không đủ để xác định một binary duy nhất?
3. Hai lần build cùng Git SHA vẫn có thể khác byte vì những yếu tố nào?
4. Tại sao cần package lock và Unity Editor version?
5. Vì sao Windows build không thể chỉ lưu `.exe`?
6. Unity `BuildReport.summary.result` chứng minh điều gì và chưa chứng minh điều gì?
7. Vì sao phải giữ Editor log ngay cả khi Unity crash?
8. Tại sao branch name không thay full Git commit SHA?
9. `gitDirty: false` trong manifest có tự chứng minh source sạch không?
10. Vì sao nên tính SHA-256 sau signing/packaging?
11. Hash AAB upload có phải hash APK Play phân phối không?
12. Tại sao không nhúng hash của chính manifest trong manifest một cách trực tiếp?
13. Một release approval cần gắn với thông tin nào của artifact?
14. Vì sao QA PASS run A không tự áp dụng cho run B?
15. Khi nào cần giữ cả raw và signed artifact?
16. Vì sao crash IL2CPP cần symbols đúng build?
17. Những bí mật nào không được đưa vào logs?
18. Nếu build thất bại, CI vẫn phải giữ dữ liệu gì?
19. Addressables catalog thay đổi có thể làm binary cũ chạy khác đi như thế nào?
20. Retention policy cần phân biệt production và PR/nightly artifacts ra sao?
21. Vì sao WebGL cần hash content và deployment headers bên cạnh ZIP?
22. Khi support ticket chỉ ghi “v1.6.2”, cần hỏi thêm dữ liệu nào?

## 22. Nguồn tham khảo và điểm cần xác minh

Đối với API, chọn **tài liệu khớp Unity Editor version thật**:

- [Unity BuildPipeline.BuildPlayer](https://docs.unity3d.com/ScriptReference/BuildPipeline.BuildPlayer.html) — quy trình build từ Editor script.
- [Unity BuildReport](https://docs.unity3d.com/ScriptReference/Build.Reporting.BuildReport.html) — kết quả và thống kê build.
- [Unity BuildSummary](https://docs.unity3d.com/ScriptReference/Build.Reporting.BuildSummary.html) — `result`, `totalTime`, `totalSize` và `outputPath`.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@latest) — kết quả EditMode/PlayMode và CI integration.
- [Git reference](https://git-scm.com/docs) — commit SHA, clean tree, tags và provenance.

Các yêu cầu signing/upload của **Android, Apple, desktop stores và consoles** phải được đối chiếu với platform SDK/toolchain chính thức tại thời điểm phát hành; không giả định một mẫu CI Windows áp dụng cho mọi hệ.

**Kết luận:** CI tạo được tệp chạy chưa đủ để một dự án Unity có khả năng phát hành và hỗ trợ lâu dài. Mỗi artifact cần **source commit, Unity/toolchain/dependency metadata, build ID, BuildReport, logs, SHA-256 và release record**. Lưu tài nguyên ở đường không ghi đè, bảo vệ secrets và symbols, giữ logs kể cả khi FAIL, đồng thời chỉ cấp PASS cho **đúng artifact đã QA**. Khi một người chơi báo lỗi, nhóm phải tìm được **đúng binary, content catalog và CI run** mà người đó sử dụng, thay vì phỏng đoán từ số phiên bản hiển thị.


