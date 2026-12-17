# Kiểm tra yêu cầu ký, quyền truy cập và hướng dẫn của nền tảng đích

## Mục tiêu học tập

Một bản game Unity chạy ổn trong Editor chưa chắc đủ điều kiện để phân phối. APK có thể cài trên máy QA nhưng không thể **nâng cấp** bản từ Google Play vì khác khóa ký; bản iOS có thể chạy từ Xcode nhưng bị từ chối khi upload vì SDK hoặc quyền riêng tư chưa hợp lệ; một plugin voice chat có thể thêm `RECORD_AUDIO` dù game chưa thiết kế màn xin quyền; bản macOS tải từ website có thể bị Gatekeeper chặn nếu chưa được ký/notarize theo yêu cầu.

Bài thuộc chương **Phát hành và vận hành**, module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, quản lý scene/GameObject/prefab, lập trình C# và MonoBehaviour, tích hợp vật lý, đồ họa, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm không phải “bấm Build”, mà là **kiểm chứng artifact được ký đúng, xin quyền tối thiểu và tuân thủ hướng dẫn nền tảng trước khi phân phối**.

Sau bài học, bạn có thể:

1. Xác định **kênh phân phối**, nền tảng và bộ quy định tương ứng; không coi một bản test sideload là bản release store.
2. Phân biệt **Android app signing key**, **upload key**, APK/AAB và khả năng nâng cấp.
3. Kiểm **merged Android Manifest**, quyền bình thường/quyền nguy hiểm và luồng hỏi quyền đúng lúc.
4. Kiểm iOS **Bundle Identifier, Team, provisioning profile, entitlements, Info.plist** và privacy manifest.
5. Phân biệt **macOS Developer ID/notarization**, các lựa chọn Windows/Linux, WebGL và console.
6. Quản trị secrets, access control, SDK bên thứ ba, store disclosures và metadata theo **least privilege**.
7. Thực hiện một **release gate** có trạng thái PASS/FAIL/NOT RUN và chứng cứ cho từng target.
8. Kiểm lại chính sách nền tảng theo **ngày phát hành thực**, tránh dùng checklist cũ vĩnh viễn.
9. Tạo bài tập QA có lỗi cố ý, khoanh vùng **BLOCKER** và xác định bước khắc phục trước khi mở rộng phát hành.

> **Quy tắc:** **ký đúng + quyền đúng + khai báo đúng + kiểm thử trên bản build thật** là bốn cổng độc lập. Việc một APK chạy trên điện thoại hoặc một bản Xcode build thành công **không chứng minh** cả bốn cổng đã đạt.

---

## 1. Phân loại kênh phân phối trước khi xét yêu cầu

| Đích/kênh | Artifact thường gặp | Cơ chế xác thực/ký | Nơi kiểm chính sách |
| --- | --- | --- | --- |
| **Android — Google Play** | AAB; thiết bị nhận APK/split APK qua Play. | Upload key **khác vai trò** với app signing key của Play App Signing. | Google Play Console, Android Developers. |
| **Android — sideload/private test** | APK ký debug hoặc release theo luồng test. | APK phải có chữ ký hợp lệ; nâng cấp cần signer/lineage tương thích. | Android OS, package manager; không suy kết quả Play. |
| **iOS/iPadOS — App Store/TestFlight** | Xcode archive/IPA qua App Store Connect. | Apple Distribution, Team/App ID, provisioning/entitlements phù hợp. | App Store Connect, Apple Developer. |
| **iOS — thiết bị phát triển** | Build từ Xcode với development provisioning. | Development certificate + thiết bị được phép/automatic signing. | Apple Developer account, Xcode. |
| **macOS ngoài Mac App Store** | .app/.dmg/.pkg phân phối trực tiếp. | Developer ID signing + hardened runtime/notarization theo luồng. | Apple Developer, Gatekeeper. |
| **Windows desktop** | .exe/.msix/installer/Steam build tùy kênh. | Chứng thư/code-signing hoặc yêu cầu của kênh; **không khẳng định mọi .exe đều bắt buộc ký**. | Microsoft/Steam/tổ chức phân phối. |
| **Linux desktop** | Binary/AppImage/package/Steam. | Package repository signature và/hoặc công nghệ kênh phân phối. | Distro/store/phương thức cài. |
| **WebGL** | .html/.js/.wasm/.data và assets. | HTTPS/TLS của host, origin/CSP, response headers và cache; **không dùng iOS provisioning**. | Browser, web server/CDN, Unity Web Manual. |
| **Console** | Package đặc thù vendor/platform. | SDK, certificates, submission/certification của từng hãng. | Tài liệu vendor theo thỏa thuận; không tự suy từ mobile. |

Một project Unity có thể xuất **nhiều artifact** nhưng bộ yêu cầu **không trùng nhau**. Ví dụ Android Manifest không phải tài liệu xác thực microphone trên iOS; iOS provisioning không thay HTTPS/CORS của WebGL.

### Bốn lớp khác nhau

- **Platform build compatibility:** đúng architecture, SDK, scene và plugin; chạy được trên thiết bị hỗ trợ.
- **Cryptographic signing:** artifact đến từ nhà phát hành và đáp ứng cơ chế update/install.
- **Runtime authorization:** người chơi cho phép hoặc từ chối truy cập microphone/camera/notification.
- **Distribution compliance:** app metadata, age rating, data privacy, store review, policy cấp dịch vụ.

Bốn lớp được kiểm riêng; không dùng “đã ký” làm bằng chứng “đã được người chơi cho quyền microphone”.

## 2. Chính sách nền tảng là dữ liệu có ngày kiểm chứng

Yêu cầu store có thể đổi giữa lúc nhóm đang làm game. Vì vậy mỗi release ticket phải ghi **ngày tra cứu + URL chính thức + phạm vi áp dụng**.

### Mốc chính sách công khai được đối chiếu cho bài (15/12/2026)

| Quy định | Nội dung tại mốc kiểm | Phạm vi/giới hạn |
| --- | --- | --- |
| **Google Play target API** | Từ **31/08/2026**, app Android mới và bản cập nhật trên Google Play cần target **Android 16 / API 36+**. | Có ngoại lệ theo Wear OS, Android TV/XR, Automotive và nhóm app riêng; kiểm trang chính thức lúc submit. |
| **Existing app availability** | App Android hiện có nói chung cần target **API 35+** để duy trì khả năng hiện với người dùng mới trên OS mới theo chính sách từ 31/08/2026. | Không đồng nghĩa bản update mới được phép chỉ target 35. |
| **App Store Connect SDK** | Từ **28/04/2026**, upload cần **Xcode 26+** với SDK 26 tương ứng cho các nền tảng được liệt kê. | Không suy rằng mọi Unity Editor cũ đều build được qua toolchain đó. |
| **Android native 16 KB pages** | Thiết bị Android mới có thể dùng **16 KB page size**; native .so/plugins phải tương thích. Android Developers đã công bố mốc yêu cầu khi update **01/02/2027** đối với trường hợp được nêu. | Kiểm hướng dẫn và 16 KB alignment trên AAB/APK, không chỉ target SDK. |
| **Apple privacy manifests** | `PrivacyInfo.xcprivacy` và khai báo required-reason APIs/SDK thuộc diện yêu cầu phải hợp lệ. | Nghĩa vụ cụ thể phụ thuộc SDK, quyền/API và phiên bản chính sách; kiểm archive Xcode thực. |

**Tại thời điểm phát hành sau này**, các mốc trên chỉ là **snapshot học tập**; người phụ trách phải xem lại bản mới nhất. Đừng sao chép “API 36 là đủ vĩnh viễn” vào pipeline mà không có ngày rà soát.

Nguồn: [Google Play target API](https://support.google.com/googleplay/android-developer/answer/11926878), [Android target SDK guide](https://developer.android.com/google/play/requirements/target-sdk), [Apple upcoming requirements](https://developer.apple.com/support/upcoming-requirements/), [Android 16 KB pages](https://developer.android.com/guide/practices/page-sizes), [Apple privacy manifest](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files).

## 3. Release contract: một artifact phải xác định được danh tính

Trước khi gửi QA/đưa lên store, ghi **release manifest nội bộ** (không phải AndroidManifest):

~~~yaml
releaseId: arena-2.3.0-candidate
channel: google-play-internal
platform: Android
unityEditor: "ghi chính xác bản patch"
bundleVersion: "2.3.0"
buildNumber: 208
packageId: "com.example.arenalab"
buildProfile: "Android_ReleaseCandidate"
scriptingBackend: IL2CPP
targetArchitecture: ARM64
targetApiLevel: "ghi API thực"
artifactFormat: AAB
artifactSha256: "sha256 từ file AAB thực"
signatureCertificateSha256: "fingerprint công khai, KHÔNG phải private key"
signingRole: upload-key
environment: "staging hoặc production, ghi thực tế"
policyCheckedAt: "2026-12-15 (mốc bài học; làm mới khi release)"
evidenceRefs:
  - "BuildReport/Android"
  - "Gradle/merged-manifest"
  - "PlayConsole/policy-check"
  - "QA/device-install"
~~~

`packageId` và `buildNumber` là **giá trị giả định của bài thực hành**, không phải thông tin từ repository thật. Release manifest này để đối chiếu, không thay final metadata của artifact.

### Những thứ không được nhầm

- `Application.version` là version hiển thị của Unity; Android `versionCode`/bundle version code là số riêng.
- `Application Identifier` ở Unity tạo package identifier Android hoặc bundle identifier Apple tùy target.
- **Signing certificate fingerprint** có thể dùng làm chứng cứ/đăng ký API; **private keystore, mật khẩu, API token không được ghi** vào checklist hay screenshot.
- **AAB upload** và **APK được cài sau Play App Signing** có thể có **certificate khác nhau về vai trò**.
- “Đúng file tên `release.apk`” chưa đủ: cần **SHA-256 artifact + variant + store track**.

Một build QA được đổi tên file nhưng không đổi bytes vẫn có cùng hash; một build khác có cùng tên file nhưng hash khác phải được nhận diện là artifact khác.

## 4. Android: xác minh chuỗi ký và nâng cấp

### 4.1. Play App Signing có hai vai trò khóa

~~~text
Nhà phát triển / CI
  → Build .aab
  → Sign bằng UPLOAD KEY
  → Upload Play Console (xác minh upload certificate)
  → Google Play App Signing
  → Sign APK/split APK phân phối bằng APP SIGNING KEY
  → Cài trên thiết bị người chơi
~~~

| Thành phần | Ai giữ/được dùng | Ý nghĩa |
| --- | --- | --- |
| **Upload key** | Nhà phát triển/CI bảo vệ. | Xác thực gói được phép upload lên Play. |
| **App signing key** | Google Play quản lý theo Play App Signing hoặc quy trình tương ứng. | Chữ ký của APK người chơi nhận qua Play. |
| **Signing certificate public fingerprint** | Có thể đối chiếu và chia sẻ theo chính sách. | Đăng ký với API providers, đối chứng phiên bản/certificate. |
| **Keystore/private key/password** | Chỉ người/quy trình phát hành được cấp quyền. | Tuyệt đối không nằm trong source, Markdown hay log QA. |

Với app Play App Signing, **đổi/reset upload key** có quy trình riêng; điều đó **không đồng nghĩa app signing key đã đổi**. Ngược lại, sideload APK ký bằng upload key lên máy đang có APK ký bởi Play app signing key có thể gặp `INSTALL_FAILED_UPDATE_INCOMPATIBLE`. Không giải quyết lỗi nâng cấp bằng **uninstall** rồi tuyên bố giữ dữ liệu thành công.

### 4.2. Quy tắc cài đè

Để nâng cấp cùng một app Android, kiểm:

1. **Package/application ID** đúng.
2. **Signature compatibility/lineage** đúng với bản đã cài.
3. **Version code** hợp lệ và tăng theo yêu cầu store; không lén dùng downgrade.
4. ABI/Min SDK phù hợp thiết bị.
5. Save path/account/migration không bị vô tình đổi.
6. Nếu đang test luồng Play, dùng **internal testing track** và installer thực từ Play khi cần chứng minh chữ ký phân phối.

Ví dụ CLI **chỉ để người kiểm thử chạy trong môi trường được cấp quyền**, không phải lệnh đã chạy trong bài:

~~~bash
# Kiểm chữ ký và chứng thư công khai của APK:
apksigner verify --verbose --print-certs game-release.apk

# Chỉ dùng trên máy/profile QA có baseline có thể phục hồi:
adb -s DEVICE_TEST install -r game-release.apk

# Xem log cài/chạy sau lần nâng cấp:
adb -s DEVICE_TEST logcat -d -v time
~~~

Không dán serial thật của thiết bị, mật khẩu hoặc command chứa secret vào báo cáo công khai. `apksigner` kiểm APK cài được; khi dùng AAB từ Play, còn phải đối chiếu **App Signing page và artifact được Play phân phối**. `adb install -r` không thay kiểm thử store track.

Nguồn: [Android signing](https://developer.android.com/studio/publish/app-signing), [Android adb](https://developer.android.com/tools/adb).

## 5. Android: phải kiểm merged Manifest của đúng biến thể

Một plugin Unity có thể mang theo manifest riêng. Kết quả cuối là **merged manifest** sau quá trình Gradle xử lý module `launcher`, `unityLibrary`, các .aar, flavor và build type.

### 5.1. Kiểm phần nào?

| Nhóm | Dấu hiệu cần kiểm |
| --- | --- |
| **Application identity** | `applicationId`, versionCode/versionName cuối cùng và installer target. |
| **SDK levels** | min/target SDK; các thay đổi edge-to-edge, permission behavior theo API. |
| **Components** | Main Activity, intent filters, `android:exported`, deep links. |
| **Permissions** | `INTERNET`, `RECORD_AUDIO`, camera, notifications, storage/media, advertising SDK. |
| **Features** | `uses-feature` required/optional để tránh loại thiết bị ngoài ý muốn. |
| **Security** | `android:debuggable` trên release, network security config, cleartext, backup rules. |
| **Third-party SDKs** | Plugin nào thêm permission/receiver/service/provider và lý do. |
| **Native libraries** | `lib/*.so`/ABI và 16 KB page alignment khi áp dụng. |

**Không chỉ đọc template** `Assets/Plugins/Android/AndroidManifest.xml`. Mở **Android Studio Merged Manifest** cho đúng Gradle variant hoặc kết quả manifest merger trên CI; ghi lý do của từng permission.

### 5.2. Kiểm quyền không cần thiết

Ví dụ một game `ArenaLab` chỉ có online leaderboard và voice chat **tùy chọn**:

| Android permission | Tại sao có thể có? | Quyết định |
| --- | --- | --- |
| `android.permission.INTERNET` | UGS/cloud/leaderboard. | Normal permission, không yêu cầu hộp thoại dangerous runtime. |
| `android.permission.RECORD_AUDIO` | Voice chat dùng microphone. | Cần chỉ khi voice enabled và có UI hỏi quyền đúng lúc. |
| `android.permission.CAMERA` | Game **không** dùng AR/camera. | Nếu SDK thêm trái ý, truy nguồn và loại/cấu hình lại. |
| `android.permission.ACCESS_FINE_LOCATION` | Game **không** cần định vị. | Không xin để phục vụ leaderboard đơn thuần. |
| `android.permission.POST_NOTIFICATIONS` | Chỉ nếu dự án thực sự gửi thông báo. | Android 13+ có luồng runtime khi áp dụng; cần opt-out. |

Không có nghĩa tất cả game Unity phải có năm permission này. Permission phụ thuộc **thực tế tính năng và plugin**, không dựa vào danh sách “cứ thêm cho đủ”. Quyền nguy hiểm yêu cầu **manifest declaration + runtime request/consent** trên các OS liên quan; nếu denied, game cần đường sử dụng tiếp không bị ép.

### 5.3. XML minh họa, không phải merged manifest

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <!-- Chỉ khi game thực sự dùng tính năng dưới đây. -->
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
</manifest>
~~~

Đây là mảnh XML để giảng giải, **không đủ để thay thế final AndroidManifest của một Unity project** và không nên chép vào mọi app. Quan sát output sau Gradle merge để biết những SDK nào đã thêm permission.

### 5.4. Android 16 KB page sizes

Unity dùng native libraries/IL2CPP và nhiều game còn có .so bên thứ ba. Vì vậy cần:

- Kiểm Unity Editor/IL2CPP/Android SDK/NDK versions có hỗ trợ 16 KB phù hợp.
- Phân tích các .so trong APK/AAB bằng Android Studio APK Analyzer.
- Kiểm ELF/ZIP alignment của native libs, không chỉ kích thước asset.
- Test trên Android 15+ device/emulator cấu hình 16 KB nếu phát hành tới tập máy này.
- Kiểm riêng **SDK quảng cáo, voice chat, analytics** đóng gói native code; engine hợp lệ không đảm bảo mọi plugin hợp lệ.
- Ghi evidence từ tool (ví dụ `zipalign -c -P 16 -v 4 ...apk` khi môi trường hỗ trợ), tránh gọi “đã hỗ trợ” từ tên Unity version.

Nguồn: [Unity Android Player settings](https://docs.unity3d.com/6000.0/Documentation/Manual/class-PlayerSettingsAndroid.html), [Android 16 KB compatibility](https://developer.android.com/guide/practices/page-sizes).

## 6. Hỏi quyền runtime: vừa đúng kỹ thuật vừa đúng trải nghiệm

**Không tự xin microphone ngay khi game mở** nếu voice chat chỉ được dùng trong phòng co-op. Người dùng cần hiểu ý nghĩa và có thể chơi tiếp mà không cấp quyền.

### Luồng mong muốn

~~~mermaid
flowchart TD
    A["Player mở menu Voice Chat"] --> B{"Đã có quyền mic?"}
    B -- Có --> C["Bật voice capture"]
    B -- Chưa --> D["Giải thích ngắn: mic chỉ dùng khi voice bật"]
    D --> E{"Người chơi chọn"}
    E -- "Không, cảm ơn" --> F["Text chat / mute / tiếp tục game"]
    E -- "Bật mic" --> G["Yêu cầu quyền qua OS"]
    G -- Granted --> C
    G -- Denied / dismissed --> F
    F --> H["Có thể mở Settings hoặc thử lại đúng policy"]
~~~

Bảng phân biệt:

| Trường hợp | Cần làm |
| --- | --- |
| Người dùng chưa từng hỏi | Chỉ hỏi **sau thao tác có ngữ cảnh**. |
| Granted | Bật capture và chỉ thu âm trong luồng voice người dùng chủ động tham gia. |
| Denied | Giữ game hoạt động, hiển thị chat text / chơi mute. |
| “Don't ask again”/permanent denial | Giải thích đường mở OS Settings, không spam hộp thoại. |
| User rút quyền trong Settings | Khi app focus lại, kiểm `HasUserAuthorizedPermission` trước khi dùng. |
| iOS/WebGL | Cần **luồng API/permission riêng**, không dùng `UnityEngine.Android.Permission`. |

### 6.1. C# mẫu Unity 6: Android microphone permission

Tạo `OptionalVoicePermissionGate.cs`. Một nút UI `Enable Voice` gọi `RequestForVoiceChat()` **sau khi màn giải thích xuất hiện**.

~~~csharp
using System;
using UnityEngine;

#if UNITY_ANDROID
using UnityEngine.Android;
#endif

public sealed class OptionalVoicePermissionGate : MonoBehaviour
{
    public enum AccessState
    {
        NotRequested,
        Granted,
        Denied,
        Unsupported
    }

    public AccessState Current { get; private set; } =
        AccessState.NotRequested;

    public event Action<AccessState> StateChanged;

#if UNITY_ANDROID && !UNITY_EDITOR
    private PermissionCallbacks callbacks;
    private bool requestPending;
#endif

    private void Start()
    {
        RefreshPermission();
    }

    // Gọi khi player nhấn Enable Voice SAU khi xem
    // lời giải thích. Không gọi tự động ở Start.
    public void RequestForVoiceChat()
    {
#if UNITY_ANDROID && !UNITY_EDITOR
        if (requestPending)
            return;

        if (Permission.HasUserAuthorizedPermission(
                Permission.Microphone))
        {
            SetState(AccessState.Granted);
            return;
        }

        requestPending = true;
        callbacks = new PermissionCallbacks();
        callbacks.PermissionGranted += OnGranted;
        callbacks.PermissionDenied += OnDenied;
        callbacks.PermissionRequestDismissed += OnDismissed;

        // Nếu không subscribe DeniedAndDontAskAgain,
        // Unity sẽ fallback về PermissionDenied theo API.
        Permission.RequestUserPermission(
            Permission.Microphone, callbacks);
#else
        SetState(AccessState.Unsupported);
#endif
    }

#if UNITY_ANDROID && !UNITY_EDITOR
    private void OnGranted(string permission)
    {
        FinishRequest();
        RefreshPermission();
    }

    private void OnDenied(string permission)
    {
        FinishRequest();
        SetState(AccessState.Denied);
    }

    private void OnDismissed(string permission)
    {
        FinishRequest();
        SetState(AccessState.Denied);
    }

    private void FinishRequest()
    {
        requestPending = false;

        if (callbacks == null)
            return;

        callbacks.PermissionGranted -= OnGranted;
        callbacks.PermissionDenied -= OnDenied;
        callbacks.PermissionRequestDismissed -= OnDismissed;
        callbacks = null;
    }
#endif

    private void OnApplicationFocus(bool hasFocus)
    {
        if (hasFocus)
            RefreshPermission();
    }

    private void RefreshPermission()
    {
#if UNITY_ANDROID && !UNITY_EDITOR
        if (requestPending)
            return;

        bool allowed = Permission.HasUserAuthorizedPermission(
            Permission.Microphone);

        if (allowed)
            SetState(AccessState.Granted);
        else if (Current == AccessState.Granted)
            SetState(AccessState.Denied);
#else
        SetState(AccessState.Unsupported);
#endif
    }

    private void SetState(AccessState next)
    {
        if (Current == next)
            return;

        Current = next;
        StateChanged?.Invoke(next);
    }

    private void OnDisable()
    {
#if UNITY_ANDROID && !UNITY_EDITOR
        if (callbacks != null)
        {
            callbacks.PermissionGranted -= OnGranted;
            callbacks.PermissionDenied -= OnDenied;
            callbacks.PermissionRequestDismissed -= OnDismissed;
            callbacks = null;
        }

        requestPending = false;
#endif
    }
}
~~~

### Giải thích và giới hạn

1. Script **chỉ quản lý quyền**, chưa gọi `Microphone.Start()` hay dịch vụ voice chat. Component khác chỉ được bật capture khi `Current == Granted`.
2. `OnApplicationFocus` kiểm lại vì quyền có thể bị thu hồi ngoài app; **một lần Granted không có giá trị vĩnh viễn**.
3. Nếu user chọn “Không, cảm ơn” trước OS prompt, code không gọi `RequestForVoiceChat`.
4. Khi `PermissionDeniedAndDontAskAgain` xảy ra, Unity có thể gửi fallback vào `PermissionDenied` nếu không đăng ký handler riêng; behavior khác theo Android version. UI phải cung cấp thông tin Settings khi user chủ động muốn cấp lại.
5. Không log tên thiết bị, sample microphone hoặc token; log tối đa mã kết quả không nhạy cảm.
6. `OnDisable` bỏ listeners; nếu prompt chưa hoàn tất khi object bị disable, không dựa vào callback sau đó để bật mic. Khi quay lại, yêu cầu kiểm hệ điều hành.
7. Vẫn cần **RECORD_AUDIO trong merged Manifest** và kiểm hành vi Unity/Android auto permission request theo bản Editor/Player Settings. Script không tự chứng minh toàn bộ manifest.
8. Trong Editor, kết quả **Unsupported** là có chủ ý; không giả lập `Granted` rồi coi test QA đạt.
9. Android có thể thay đổi UI/giới hạn permissions theo target API; **test thật** cả Allow, Deny, dismiss và thu hồi quyền.

Nguồn: [Unity Android.PermissionCallbacks](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Android.PermissionCallbacks.html), [Android runtime permission request](https://developer.android.com/training/permissions/requesting).

## 7. Google Play Console: khai báo và chính sách dữ liệu

**Một bản có chữ ký đúng vẫn có thể bị chặn** nếu metadata, quyền riêng tư hoặc chính sách store không đáp ứng.

### Những trường cần chủ sở hữu

| Hạng mục | Phải kiểm |
| --- | --- |
| **App name, listing, screenshots** | Phản ánh đúng nội dung game đã build; không quảng cáo tính năng chưa có. |
| **Content rating/age audience** | Đúng nội dung, quảng cáo, tương tác online, user-generated content. |
| **Data safety** | Các loại dữ liệu app và **SDK bên thứ ba** thu thập/chia sẻ, mục đích, security/retention theo form hiện hành. |
| **Privacy policy** | Link hoạt động, mô tả đúng analytics/voice/cloud/account/delete policy. |
| **Permissions declarations** | Chỉ khai báo quyền cần thiết, với mô tả chính xác khi Play yêu cầu review/đơn khai riêng. |
| **Monetization** | IAP/ads phù hợp store và từng thị trường; server xác minh entitlement. |
| **Account deletion** | Nếu app cho tạo tài khoản, rà yêu cầu xóa account/dữ liệu theo chính sách đang áp dụng. |
| **Target API + native compatibility** | Đúng deadline, ABI/native libs/page size và runtime behavior. |
| **Testing track** | Internal/closed/open/production, người thử được quyền, release notes đúng, rollout có rollback policy. |

**Data safety form không phải tự động sinh chỉ từ Manifest.** Một plugin analytics có thể gửi event/device data qua network mà không yêu cầu Android dangerous permission; vẫn phải kiểm data collection và khai báo theo chính sách.

Nếu game sử dụng **voice chat**, cần xác định nhà cung cấp lưu audio/transcript/metadata như thế nào, thời hạn lưu, moderation và cơ chế người chơi mute/report. Đừng ghi “không thu thập dữ liệu” chỉ vì Unity script không lưu file microphone vào `persistentDataPath`.

### Kiểm chính sách theo kênh

Một file APK sideload qua QA có thể không đi qua Play policy submission, nhưng vẫn phải đáp ứng **quy định hệ điều hành, luật bảo vệ dữ liệu và nguyên tắc an toàn**. Ngược lại, việc sideload thành công không chứng minh Play sẽ chấp nhận AAB hoặc Data safety declarations.

Nguồn: [Google Play Developer Policy Center](https://play.google.com/about/developer-content-policy/), [Target API](https://support.google.com/googleplay/android-developer/answer/11926878).

## 8. iOS: ký, provisioning và entitlements phải khớp nhau

Unity tạo **Xcode project**, sau đó quy trình Xcode/archive/export phân phối là một bước riêng. Đừng coi việc Unity build Xcode project thành công là đã có IPA dùng được cho App Store.

### 8.1. Các thực thể cần phân biệt

| Thành phần | Nghĩa | Ví dụ sai phổ biến |
| --- | --- | --- |
| **Bundle Identifier** | Định danh app trên Apple platform. | Vô tình đổi ID, tạo app khác và không nâng cấp dữ liệu cũ. |
| **Apple Developer Team** | Tổ chức/nhóm ký và phân quyền. | Dùng tài khoản cá nhân thay Team sản phẩm. |
| **Development certificate/profile** | Dùng chạy test trên thiết bị/luồng phát triển được phép. | Cố upload archive development signed lên App Store Connect. |
| **Distribution certificate/profile** | Ký/phân phối theo kênh App Store/TestFlight. | Profile không khớp App ID/capabilities. |
| **Entitlements** | Những khả năng đặc biệt app được cấp và ký vào binary. | Bật push/iCloud/Game Center ở Unity nhưng Xcode entitlement/profile chưa khớp. |
| **Info.plist usage descriptions** | Lời giải thích lý do dùng camera/mic/photo, v.v. | App truy cập mic nhưng thiếu `NSMicrophoneUsageDescription`. |
| **PrivacyInfo.xcprivacy** | Privacy manifest cho app/SDK và required-reason APIs. | SDK thuộc diện yêu cầu không có manifest hợp lệ. |

**Các mục này phải kiểm trong archive cuối cùng**, không chỉ Unity Player Settings. Một CocoaPod/plugin hoặc postprocess script có thể đổi `Info.plist`/entitlements/embedded frameworks sau khi Unity xuất Xcode.

### 8.2. Ví dụ microphone trên iOS

Nếu game có voice chat tùy chọn, app cần mô tả mục đích sử dụng microphone bằng `NSMicrophoneUsageDescription` phù hợp:

~~~xml
<key>NSMicrophoneUsageDescription</key>
<string>Cho phép trò chuyện thoại với đồng đội khi bạn bật voice chat.</string>
~~~

Đoạn này chỉ minh họa **giá trị hiển thị cho người chơi**, không phải file Info.plist đầy đủ. Dù đã có usage description, app vẫn cần xin quyền **qua API iOS phù hợp khi người chơi bật tính năng**, kiểm denied/OS Settings và ngừng capture khi không được phép. Không dùng script `UnityEngine.Android.Permission` cho iOS.

### 8.3. Kiểm archive

1. Ghi Unity Editor version và Xcode version thực.
2. Đối chiếu `CFBundleIdentifier` với App ID/App Store Connect record.
3. Kiểm `CFBundleShortVersionString` và `CFBundleVersion` đúng release/build.
4. Kiểm Signing & Capabilities, Team, provisioning profile và entitlement cuối.
5. Kiểm `Info.plist` và privacy manifests từ app + plugins/SDK.
6. Archive/export bằng cấu hình đúng kênh; thử qua TestFlight/thiết bị khi cần.
7. Giữ startup/crash logs và thông tin build; **không chia sẻ private .p12/certificate key hoặc provisioning secrets**.
8. Kiểm SDK minimum requirements và App Review Guidelines tại ngày upload, không chỉ khi project bắt đầu.

Tài liệu: [Apple provisioning](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/), [Apple upcoming requirements](https://developer.apple.com/support/upcoming-requirements/).

## 9. App Store Review, ATT và privacy manifest

### 9.1. Privacy không chỉ là một hộp thoại

Apple App Review Guidelines yêu cầu app có metadata chính xác, chính sách riêng tư có thể truy cập và thông tin/data use phù hợp; trách nhiệm cũng bao gồm **third-party analytics/ads SDK**.

- `PrivacyInfo.xcprivacy` mô tả loại dữ liệu, tracking và required-reason APIs theo quy định.
- Với tracking thuộc diện **App Tracking Transparency**, phải dùng cơ chế ATT và được cho phép theo policy; **không tự coi consent banner tự thiết kế thay thế ATT**.
- Cần mục đích sử dụng trong Info.plist cho các API nhạy cảm (ví dụ camera, microphone) phù hợp trường hợp thực tế.
- Nếu người chơi không cấp quyền không thiết yếu, app nên có cách sử dụng khác; không buộc họ cấp microphone để chơi offline.
- Nếu có tài khoản, online multiplayer/chat, IAP hoặc nội dung người dùng, kiểm cả chính sách moderation, report/block, account management, parental/age requirements.
- Phải cung cấp đường đi review hợp lệ (tài khoản demo/test mode khi cần) mà không để credentials production trong build public.

### 9.2. Third-party SDK audit

Một Unity package có thể bổ sung native frameworks và privacy manifest. Audit gồm:

| Câu hỏi | Cách chứng minh |
| --- | --- |
| SDK có thu event/device info? | Vendor privacy guide + network runtime trace + tính năng thật. |
| Có dùng tracking? | Xác minh SDK behavior, ATT policy và App Privacy disclosures. |
| Có required-reason APIs? | Inspect `PrivacyInfo.xcprivacy` sau Xcode export/archive. |
| Có quyền/capability thừa? | Audit `Info.plist`, entitlements và app archive. |
| SDK cập nhật thay policy? | Re-run kiểm after package bump, không reuse QA của bản cũ. |

**Không chấp nhận “Unity asset được ký từ store nên chắc chắn privacy đúng”.** Nội dung SDK phải được kiểm theo phiên bản và luồng chạy thực.

Nguồn: [Apple App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/), [Privacy manifests](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files), [User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/).

## 10. macOS, Windows, Linux và console: đường phát hành khác mobile

### 10.1. macOS phân phối trực tiếp

Nếu game macOS được tải **ngoài Mac App Store**, đường phân phối thông thường cần:

1. Ký với **Developer ID Application** phù hợp, không dùng nhầm Apple Development/Mac App Distribution.
2. Bật **Hardened Runtime** và entitlements cần thiết, hạn chế ngoại lệ.
3. Submit artifact bằng **notarytool** hoặc Xcode notarization flow, lưu result/log.
4. **Staple ticket** khi phù hợp để tăng khả năng kiểm khi máy offline.
5. Kiểm Gatekeeper trên máy sạch và hành vi update.
6. Khi dùng plugin native, bảo đảm mọi executable/library lồng bên trong được ký đúng.

Notarization **không phải App Review**; cũng **không yêu cầu notarize theo cùng cách** một bản qua Mac App Store vì store có luồng kiểm riêng. Không nên dùng `altool` cũ để submit notarization; Apple đã thay bằng `notarytool`.

### 10.2. Windows

Windows cho phép nhiều đường phát hành. Yêu cầu ký có thể phụ thuộc:

- Microsoft Store/MSIX packaging và publisher identity.
- Windows Authenticode cho installer/executable, mức độ tin cậy SmartScreen và reputation.
- Steam/Epic/nhà phân phối khác: SDK, artifact layout, depots, launch options, achievements/IAP policy.
- Windows ARM64/x64, VC++ runtime, dependencies và antivirus false positives.

**Không nói “mọi Windows .exe bắt buộc có certificate”** nếu game phát hành qua kênh khác; hãy đọc yêu cầu của **đúng kênh** và kiểm quyền/metadata/trusted installer. Không phát hành bản debug với service key trong cùng thư mục game.

### 10.3. Linux và console

- Linux: kiểm library dependencies, sandbox/permissions của AppImage/Flatpak/Steam package; signing/verification theo repository/installer nếu có.
- Console: chứng nhận và build signing thuộc hệ vendor, SDK/điều khoản khác nhau; **không đoán ID, secret hay submission requirements không công khai**. Khi nhóm đã được cấp quyền, dùng tài liệu dev portal của đúng target/version.

Nguồn: [Apple notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/).

## 11. WebGL: quyền của browser khác quyền native

Unity WebGL không có `AndroidManifest.xml` hoặc iOS entitlements cho **người chơi trên browser**. Nó chịu chính sách:

| Hạng mục | Kiểm gì? |
| --- | --- |
| **HTTPS/TLS** | Origin an toàn, chứng thư server hợp lệ, mixed content không chặn asset. |
| **CORS** | Nếu tải asset/API cross-origin, response phải cho phép origin/header/method phù hợp; không bật `*` với credentials bừa bãi. |
| **Content-Encoding/MIME** | Unity .wasm/.js/.data nén đúng gzip/Brotli/không nén theo bytes thật. |
| **COOP/COEP** | Nếu dùng features yêu cầu cross-origin isolation/threads, kiểm cấu hình header cùng các resource nhúng. |
| **Browser microphone/camera** | User gesture + browser permission + HTTPS/context và API tương thích. |
| **Autoplay/audio** | AudioContext thường cần thao tác đầu tiên của người dùng. |
| **Cache/service worker** | Versioned assets, không phục vụ loader/bundle cũ sau publish. |
| **Cookies/analytics** | Chính sách consent/privacy, browser restrictions và tracking disclosures. |

Một popup xin microphone của Chrome không thay Google Play Data safety hoặc iOS `NSMicrophoneUsageDescription`. Ngược lại, WebGL có thể hoàn toàn **không hỗ trợ một plugin native voice chat** nên phải có fallback và test browser thật.

### Tình huống lỗi điển hình

Server đang phục vụ file `game.wasm.br` là Brotli, nhưng không gắn `Content-Encoding: br`. Nếu Unity WebGL **Decompression Fallback** tắt, browser có thể nhận bytes nén thay vì wasm và boot thất bại. Cần so **response header với bytes thật** và MIME `application/wasm`, không kết luận chỉ vì status HTTP 200.

Tất cả release gates cho WebGL phải có **test trình duyệt thật với cache sạch và reload sau đổi phiên bản**, ngoài unit tests Editor.

Nguồn: [Unity WebGL deploy](https://docs.unity3d.com/6000.0/Documentation/Manual/webgl-deploying.html), [MDN Secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts).

## 12. Quyền truy cập dịch vụ và bảo vệ secrets trong CI

Có **hai loại quyền dễ bị gọi chung**:

1. **Runtime permissions:** người dùng cho app dùng microphone, camera, location hoặc notifications.
2. **Developer/service access permissions:** CI/nhân viên được ký release, deploy cloud config, gửi store build, xem số liệu, quản lý IAP.

Chúng phải được quản lý bởi **những hệ thống khác nhau**.

### Ma trận least privilege mẫu

| Vai trò | Quyền hợp lý | Không nên có |
| --- | --- | --- |
| **Game programmer** | Chỉnh source/Unity project, build không ký production, test environment. | Private release signing key, Play production release approval. |
| **QA tester** | Tải bản internal, xem logs/anonymized results, dùng test accounts. | App Store account owner credentials, server production token. |
| **Release engineer/CI** | Quy trình ký/upload theo vault/service account đã phân quyền. | Secret plaintext commit vào Git/Player Settings export. |
| **LiveOps** | Đổi Remote Config theo approvals, rollout environment được phép. | Ký binary, admin cloud payments không liên quan. |
| **Store admin** | Review metadata, release track, certificate/status, cấp quyền. | Build code access không cần thiết, chia sẻ một tài khoản cá nhân. |
| **Backend operator** | Dịch vụ server/leaderboard economy theo role cần thiết. | Đưa service credentials vào Unity client. |

**Quy tắc an toàn:**
- Private keys/passwords/tokens ở **secret vault hoặc dịch vụ ký bảo vệ**, không trong code, log, chat, screenshots hay asset bundle.
- CI có thể lấy secret trong runtime với **quyền ngắn hạn/role có phạm vi hẹp**; xoay/thu hồi khi rò rỉ.
- Log phải **redact secrets**; giữ public fingerprints/hash cho chứng cứ.
- Tách **dev/staging/production** ở Unity Gaming Services và các provider; kiểm mỗi build trỏ đúng environment.
- App client không bao giờ là nơi cất **server authority/admin secrets**, kể cả được “mã hóa” trong binary.
- Nếu upload key Android thất lạc, theo **quy trình reset upload key** của Play; không tự tạo một app ký khác và coi nâng cấp hợp lệ.
- Nếu secret bị lộ, xử lý incident: revoke/rotate, kiểm audit, dựng lại artifact đáng tin và đánh giá ảnh hưởng phân phối.

### Đừng coi signed app là chống gian lận hoàn chỉnh

Ký app giúp kiểm danh tính/phân phối/update, **không làm client không thể bị sửa trong runtime**, cũng không đảm bảo các báo cáo score/coins từ client trung thực. Server phải xác minh giao dịch có giá trị; các cơ chế attestation/Play Integrity nếu dùng là **tín hiệu rủi ro bổ sung**, không thay server authorization.

## 13. Quy trình release gate có bằng chứng

~~~mermaid
flowchart TD
    A["Freeze source + package versions"] --> B["Build reproducible candidate"]
    B --> C["Verify artifact/hash/signing"]
    C --> D["Inspect merged Manifest / entitlements / web headers"]
    D --> E["Audit runtime permissions + privacy disclosures"]
    E --> F["QA on real target + install/upgrade"]
    F --> G["Store policy and metadata review"]
    G --> H{"All required checks PASS?"}
    H -- Không --> I["BLOCK release: assign owner and retest"]
    H -- Có --> J["Internal track / staged rollout"]
    J --> K["Monitor crash, permission-denied, support"]
    K --> L{"Regression?"}
    L -- Có --> M["Pause rollout, rollback where possible"]
    L -- Không --> N["Expand with approval"]
~~~

### Mẫu phiếu kiểm chứng (không ghi mật khẩu)

~~~yaml
releaseId: arena-2.3.0-candidate
target: AndroidPlay
artifactSha256: "HASH-OF-ACTUAL-AAB"
storeTrack: "internal"
policyCheckedAt: "2026-12-15"
checks:
  signing: "NOT_RUN"
  updatePath: "NOT_RUN"
  mergedManifest: "NOT_RUN"
  targetApi: "NOT_RUN"
  nativeLibCompatibility: "NOT_RUN"
  runtimePermissionDenial: "NOT_RUN"
  privacyDisclosure: "NOT_RUN"
  storeMetadata: "NOT_RUN"
  deviceSmokeTest: "NOT_RUN"
owner: "release-engineer"
decision: "BLOCKED_PENDING_EVIDENCE"
~~~

**NOT_RUN không được chuyển tự động thành PASS** chỉ vì file AAB được tạo. Reviewer cần **đường dẫn bằng chứng, phiên bản artifact, người kiểm, thời điểm và phán định**. Build A và Build B khác SHA-256 không dùng chung evidence một cách máy móc.

## 14. C# mẫu 2: release gate tách chứng cứ khỏi phán quyết

Tạo `ReleaseEvidenceGate.cs` dưới dạng **C# thuần** để làm unit test hoặc chạy trong pipeline. Đây là lớp **đánh giá báo cáo do người/CI điền**, **không tự đọc keystore, Xcode archive, Manifest hay Play Console**.

~~~csharp
using System;
using System.Collections.Generic;

public enum ReleaseTarget
{
    AndroidPlay,
    IOSAppStore,
    WebGL,
    MacDirect
}

public enum EvidenceState
{
    NotRun,
    Passed,
    Failed,
    NotApplicable
}

public sealed class ReleaseEvidence
{
    // Cổng chung: mỗi artifact cần đủ chứng cứ.
    public EvidenceState ArtifactIdentity;
    public EvidenceState RuntimeSmoke;
    public EvidenceState PrivacyReview;
    public EvidenceState PlatformPolicyReview;

    // Android Play
    public EvidenceState AppSigning;
    public EvidenceState UpgradePath;
    public EvidenceState MergedManifest;
    public EvidenceState TargetApi;
    public EvidenceState PermissionDenial;
    public EvidenceState NativeLibCompatibility;

    // iOS App Store
    public EvidenceState AppleDistributionSigning;
    public EvidenceState BundleIdAndEntitlements;
    public EvidenceState InfoPlistAndPrivacyManifest;

    // WebGL
    public EvidenceState HttpsAndResponseHeaders;
    public EvidenceState BrowserPermissionAndCache;

    // macOS direct
    public EvidenceState DeveloperIdSigning;
    public EvidenceState NotarizationAndGatekeeper;
}

public static class ReleaseEvidenceGate
{
    public static List<string> BlockingReasons(
        ReleaseTarget target,
        ReleaseEvidence evidence)
    {
        var issues = new List<string>();

        if (evidence == null)
        {
            issues.Add("Evidence object is missing");
            return issues;
        }

        Require(issues, "Artifact identity",
            evidence.ArtifactIdentity);
        Require(issues, "Runtime smoke test",
            evidence.RuntimeSmoke);
        Require(issues, "Privacy review",
            evidence.PrivacyReview);
        Require(issues, "Current platform policy review",
            evidence.PlatformPolicyReview);

        switch (target)
        {
            case ReleaseTarget.AndroidPlay:
                Require(issues, "Android app signing",
                    evidence.AppSigning);
                Require(issues, "Upgrade path",
                    evidence.UpgradePath);
                Require(issues, "Merged Manifest",
                    evidence.MergedManifest);
                Require(issues, "Target API",
                    evidence.TargetApi);
                Require(issues, "Permission denied path",
                    evidence.PermissionDenial);
                Require(issues, "Native libraries compatibility",
                    evidence.NativeLibCompatibility);
                break;

            case ReleaseTarget.IOSAppStore:
                Require(issues, "Apple distribution signing",
                    evidence.AppleDistributionSigning);
                Require(issues, "Bundle ID and entitlements",
                    evidence.BundleIdAndEntitlements);
                Require(issues, "Info.plist and privacy manifest",
                    evidence.InfoPlistAndPrivacyManifest);
                break;

            case ReleaseTarget.WebGL:
                Require(issues, "HTTPS and response headers",
                    evidence.HttpsAndResponseHeaders);
                Require(issues, "Browser permission and cache",
                    evidence.BrowserPermissionAndCache);
                break;

            case ReleaseTarget.MacDirect:
                Require(issues, "Developer ID signing",
                    evidence.DeveloperIdSigning);
                Require(issues, "Notarization and Gatekeeper",
                    evidence.NotarizationAndGatekeeper);
                break;

            default:
                issues.Add("Unsupported release target");
                break;
        }

        return issues;
    }

    private static void Require(
        List<string> issues,
        string name,
        EvidenceState state)
    {
        if (state != EvidenceState.Passed)
            issues.Add(name + " = " + state);
    }
}
~~~

### Cách sử dụng

~~~csharp
var evidence = new ReleaseEvidence
{
    ArtifactIdentity = EvidenceState.Passed,
    RuntimeSmoke = EvidenceState.Passed,
    PrivacyReview = EvidenceState.Passed,
    PlatformPolicyReview = EvidenceState.Passed,
    AppSigning = EvidenceState.Passed,
    UpgradePath = EvidenceState.Passed,
    MergedManifest = EvidenceState.Passed,
    TargetApi = EvidenceState.Passed,
    PermissionDenial = EvidenceState.NotRun,
    NativeLibCompatibility = EvidenceState.Passed
};

var blockers = ReleaseEvidenceGate.BlockingReasons(
    ReleaseTarget.AndroidPlay, evidence);

// blockers.Count == 1
// blocker: "Permission denied path = NotRun"
~~~

Tại đây **không release**, dù chín mục khác đã PASS. Một quyền microphone chưa có test denied path có thể gây lỗi ngay khi người dùng từ chối.

**Giới hạn:** chứng cứ được điền tay/CI vào object, nên một người cố ý nhập `Passed` giả vẫn qua mô hình. Pipeline production phải **gắn mỗi PASS với artifact hash và evidence URL kiểm chứng**, kiểm role/approvals, không chỉ serialize một bool. Các mục `NotApplicable` phải được **review có lý do** và không được gắn vào cổng bắt buộc một cách tùy ý. Game không có microphone có thể bỏ test voice permission, nhưng phải chứng minh **Manifest không có quyền thừa**; khi đó tạo rule theo **feature inventory** thay vì đánh pass giả.

## 15. Thử nghiệm chức năng quyền truy cập trên Player thực

| Case | Setup | Kết quả cần thấy |
| --- | --- | --- |
| **R01** | Fresh install Android, chưa cho microphone. | Mở game không tự hỏi mic nếu voice là tùy chọn; chơi offline được. |
| **R02** | Player vào voice menu, chọn Enable Voice. | Có giải thích trước OS prompt, xin đúng `RECORD_AUDIO`. |
| **R03** | Player Allow mic. | Capture chỉ bật khi granted; mute/tắt voice dừng capture. |
| **R04** | Player Deny mic. | Voice disabled nhưng gameplay/menu vẫn dùng được. |
| **R05** | Deny nhiều lần/Don't ask again. | Không spam prompt, có đường Settings phù hợp. |
| **R06** | Thu hồi quyền mic trong OS Settings rồi quay lại game. | App phát hiện/reconcile, không crash hoặc tiếp tục thu âm trái ý. |
| **R07** | Plugin add camera permission vô tình. | Merged Manifest audit phát hiện; fix trước release. |
| **R08** | Android Play update cài đè bản cũ. | Package và app signing lineage đúng; save giữ nguyên. |
| **R09** | 16 KB device/plugin .so. | APK/AAB/native libs tương thích, không crash install/load. |
| **R10** | iOS mic chưa được cho quyền. | Usage description hiển thị, Deny không phá game. |
| **R11** | iOS archive dùng wrong Team/Bundle ID. | Gate chặn, không đăng TestFlight/Store. |
| **R12** | iOS SDK thiếu privacy manifest required. | Detect trong Xcode archive/SDK audit, block. |
| **R13** | Mac direct build chưa notarized. | Block phát hành, kiểm Gatekeeper với artifact đã được notarize. |
| **R14** | WebGL microphone ở browser chưa cấp quyền. | Có user gesture, HTTPS, prompt/denial hợp lý hoặc fallback. |
| **R15** | WebGL .wasm.br thiếu Content-Encoding. | Block deploy; sửa response metadata đúng bytes. |
| **R16** | WebGL cache sau đổi version. | Hai browser tải đúng artifact mới, không stale loader. |
| **R17** | Game có UGS auth/analytics nhưng privacy info chưa audit. | Block disclosure, đối chiếu SDK behavior. |
| **R18** | Signing secret vô tình in build log. | Incident/revoke/rotate và block artifact; logs được redact. |
| **R19** | Target API trong Play build không đáp ứng mốc. | Block upload, nâng toolchain và kiểm lại runtime. |
| **R20** | Bản cũ chạy, bản mới upgrade khiến save reset. | Block release; sửa migration/update identity. |
| **R21** | Store metadata nói có tính năng chưa hiện trong build. | Block submission đến khi listing và game khớp. |
| **R22** | Reviewer không vào được phần online/login. | Cung cấp test path hợp lệ; không dùng production admin credentials. |

Không gọi `R10` PASS từ Android Editor; không gọi `R16` PASS từ `localhost` nếu deployment thật qua CDN. **Tất cả kiểm tra platform phải có artifact, OS/device hoặc browser version và log thực tế.**

## 16. Bài thực hành: ArenaLab chuẩn bị ba kênh phát hành

### 16.1. Dữ kiện giả định

Nhóm có game **ArenaLab**, xây bằng Unity 6, bản candidate `2.3.0`/build `208`, hỗ trợ:

- **Android Google Play**, package `com.example.arenalab`, phát hành AAB.
- **iOS App Store/TestFlight**, Bundle ID `com.example.arenalab`, qua Xcode.
- **WebGL** tại origin HTTPS của dự án; asset `.wasm.br`, `.js.br`, `.data.br`.
- Tính năng **voice chat tùy chọn**, chỉ bật khi người chơi chọn Enable Voice.
- **Leaderboard online** và analytics có SDK bên thứ ba; privacy/data safety phải được kiểm.
- Gameplay vẫn cho phép vào phần chơi không cần microphone.
- Nhánh macOS direct là **bài tập mở rộng tùy chọn**, không bắt buộc ba kênh trên.

Trong bản kiểm thử có **sáu vấn đề chủ động cài**:

1. Android AAB đã ký bằng **upload key hợp lệ**, nhưng QA dùng APK ký upload key để thử cài đè app đang được Play ký và gặp signature mismatch.
2. Merged Android Manifest có `CAMERA` dù game không có tính năng camera.
3. Voice chat Android xin `RECORD_AUDIO` ngay lúc boot và khiến người chơi Deny không thể qua menu.
4. Bản iOS xuất Xcode có `NSMicrophoneUsageDescription` nhưng **còn một SDK quảng cáo thiếu privacy manifest bắt buộc**; chưa có evidence Xcode archive cuối.
5. Trên WebGL, `game.wasm.br` là Brotli thật nhưng response **không có `Content-Encoding: br`** và không bật Decompression Fallback.
6. Store privacy disclosure chưa cập nhật sau khi thêm analytics SDK.

**Tất cả lỗi là tình huống giả lập để tập đánh giá**, không phải báo cáo từ project thực hay test đã được chạy.

### 16.2. Nhiệm vụ

1. Lập **release contract** cho ba kênh, không trộn package ID, versionCode, build number, Team, certificate hoặc store track.
2. Xác định bằng chứng cần kiểm theo **Android Play App Signing**; giải thích vì sao upload-key APK không tự đại diện cho APK người chơi nhận từ Play.
3. Đề xuất test nâng cấp Android đúng đường **internal testing** hoặc artifact được ký bởi app signing key hợp lệ; không uninstall profile rồi gọi là upgrade PASS.
4. Mở final merged Manifest theo variant; chỉ rõ `CAMERA` đến từ plugin nào và cách loại/cấu hình lại. Kiểm `RECORD_AUDIO` còn hợp lý.
5. Viết luồng UI voice như mục 6, dùng `OptionalVoicePermissionGate` làm ví dụ; test Allow, Deny, Settings, background/resume.
6. Rà target API **theo mốc chính sách đang áp dụng**, kiểm ABI/native libs 16 KB và test build trên device phù hợp.
7. Trong Xcode, đối chiếu Team, Bundle ID, provisioning, entitlements, Info.plist và **PrivacyInfo.xcprivacy** cho SDK bị thiếu; không công khai private .p12/credentials.
8. Đối chiếu Data safety/app privacy với hành vi thật của leaderboard, analytics và voice SDK, nhất là thông tin được thu tự động qua mạng.
9. Sửa server WebGL bằng `Content-Encoding: br` và MIME phù hợp **bytes thật**, rồi thử cache sạch và reload qua hai trình duyệt.
10. Điền `ReleaseEvidence` cho Android, iOS, WebGL. Với mục thiếu evidence, dùng `NotRun`/`Failed`; ghi lý do từng blocker.
11. Ghi **đúng kênh phân phối, artifact hash, thời điểm tra policy, QA owner và evidence link**.
12. Chạy R01–R22 trên thiết bị/trình duyệt thật nếu môi trường cho phép; phần chưa test ghi BLOCKED/NOT RUN.
13. Viết quyết định mở rộng phát hành và danh sách sửa theo thứ tự rủi ro.

### 16.3. Tự đối chiếu

- **Android:** ký AAB bằng upload key là đúng luồng upload, nhưng phải kiểm **Play app signing certificate** của APK phân phối khi thử nâng cấp. Không dùng uninstall để che signature mismatch.
- **CAMERA** không có lý do trong game: kiểm manifest merger/plugins, loại permission không cần thiết, build lại và verify.
- **Voice** phải hỏi đúng lúc, và Deny **không được khóa gameplay** nếu voice là tùy chọn.
- **iOS:** có `NSMicrophoneUsageDescription` vẫn **không bù cho privacy manifest thiếu ở SDK thuộc diện bắt buộc**. Phải audit archive cuối.
- **WebGL:** thiếu `Content-Encoding: br` cho bytes Brotli khi fallback tắt là lỗi server/hosting cần sửa. Browser permission không thay headers.
- **Analytics:** phải cập nhật App Privacy/Data Safety theo dữ liệu thực, không chỉ theo tên package.
- **Kết luận:** **NO-GO** cho ba kênh ở trạng thái ban đầu. Chỉ mở rộng sau khi từng blocker có **bằng chứng PASS trên artifact mới**; các yêu cầu chính sách lại được rà theo ngày upload thực.

## 17. Chẩn đoán lỗi theo lớp thay vì sửa mò

| Triệu chứng | Lớp lỗi có thể | Kiểm đầu tiên |
| --- | --- | --- |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Ký/package/update lineage. | Package ID, app signing certificate vs upload cert, kênh phân phối. |
| Android build lên Play báo target thấp | Chính sách/API/toolchain. | final targetSdkVersion và Play requirement tại ngày submit. |
| Android mic không có popup | Manifest/runtime/auto permission/settings. | Merged Manifest, `HasUserAuthorizedPermission`, OS version và UX trigger. |
| iOS app crash khi dùng mic | Usage description/permission/plugin. | `NSMicrophoneUsageDescription`, device logs, luồng prompt. |
| iOS upload bị reject vì privacy manifest | SDK/privacy. | Xcode archive, invalid/missing `PrivacyInfo.xcprivacy` và SDK version. |
| iOS capability không hoạt động | Signing/entitlement/profile. | App ID, Team và entitlements trên archive. |
| macOS tải về bị chặn | Code signing, notarization, Gatekeeper. | Developer ID, hardened runtime, notary result/ticket. |
| WebGL wasm lỗi định dạng | Header/nén/MIME/CORS/cache. | Response bytes, `Content-Encoding` và `Content-Type`. |
| Game tải được nhưng store cảnh báo privacy | Metadata/disclosure/SDK behavior. | Runtime data inventory và các khai báo store. |
| CI build ổn nhưng thiết bị Release khác QA | Variant, linker, native plugins, signature, remote env. | Artifact hash, Build Profile, OS/ABI, log và environment. |
| Bản mới mất save | Update identity/container/schema/cloud conflict. | Không clear data; compare baseline/update path và migration logs. |

Mục tiêu là **điều tra có bằng chứng**. Không thay bừa `targetSdkVersion`, xóa quyền từ Manifest hay bật/tắt signing option mà không kiểm tác động trên plugin và thiết bị.

## 18. Checklist vận hành trước submit

- [ ] Xác định rõ **nền tảng/kênh** và phân biệt test sideload với store track.
- [ ] Ghi chính xác Unity Editor, package versions, artifact hash, Build Profile, variant.
- [ ] Chính sách store được tra lại theo **ngày**, có link chính thức.
- [ ] Android AAB/APK ký đúng vai trò (upload/app signing), giữ đường nâng cấp.
- [ ] Chỉ dùng secret vault/role CI cho private keys; logs không lộ passwords.
- [ ] Android `versionCode`/`applicationId`/target SDK/ABI phù hợp yêu cầu.
- [ ] Merged Manifest được inspect theo **đúng Gradle variant**, không chỉ template.
- [ ] Permissions không cần thiết từ SDK/manifest đã được loại hoặc giải trình.
- [ ] Runtime dangerous permissions được xin khi người dùng cần và có đường Deny.
- [ ] Native .so/16 KB page support đã được test khi applicable.
- [ ] Google Play Data Safety, privacy policy, age rating, IAP và metadata cập nhật.
- [ ] iOS Bundle ID/Team/distribution signing/provisioning/entitlements đã đối chiếu.
- [ ] Xcode, SDK, Info.plist và PrivacyInfo.xcprivacy đáp ứng chính sách hiện hành.
- [ ] App Review có demo/review path phù hợp, không cần admin production keys.
- [ ] macOS direct build có Developer ID/hardened runtime/notarization nếu phát hành.
- [ ] WebGL có HTTPS, CORS, MIME, compression headers, permission và cache policy đúng.
- [ ] Windows/Linux/console dùng checklist chính xác của **kênh thực tế**.
- [ ] Plugin analytics/ads/voice có inventory, privacy audit và owner.
- [ ] Release gate lưu bằng chứng Pass/Fail/NotRun, không tự suy từ build success.
- [ ] Player/device/browser thật đã thử Allow/Deny, install/upgrade và chức năng cơ bản.
- [ ] Có rollback/pause rollout, giám sát crash, privacy incidents và quy trình revoke key.
- [ ] Không gọi bài viết/code mẫu là chứng nhận đã qua Store Review.

## 19. Kết luận và nguồn chính thức

**Phát hành game Unity là quá trình xác minh nhiều biên giới tin cậy.** Chữ ký chứng minh danh tính artifact và đường cập nhật; permission/consent giới hạn dữ liệu thiết bị người chơi; entitlements xác định capabilities của Apple; store policy yêu cầu metadata và xử lý dữ liệu đúng; còn runtime QA chứng minh game thực sự chạy khi quyền được cấp hoặc từ chối. Người phụ trách release phải kiểm **artifact cuối** và **đúng kênh**, không chỉ các setting ở Editor.

**Nguồn chính thức, dùng để kiểm lại khi phát hành:**

1. [Google Play target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878): deadline/phạm vi Android app và update.
2. [Android target SDK migration](https://developer.android.com/google/play/requirements/target-sdk): hành vi Android tương ứng target.
3. [Android — Sign your app](https://developer.android.com/studio/publish/app-signing): Play App Signing, upload key, app signing key.
4. [Android runtime permissions](https://developer.android.com/training/permissions/requesting): check/rationale/request/deny.
5. [Android 16 KB page sizes](https://developer.android.com/guide/practices/page-sizes): native libraries, alignment và testing.
6. [Unity 6 Android Player settings](https://docs.unity3d.com/6000.0/Documentation/Manual/class-PlayerSettingsAndroid.html): application identifier, Manifest, Build/Publishing.
7. [Unity 6 Android PermissionCallbacks](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Android.PermissionCallbacks.html): callback từ runtime permission request.
8. [Apple — Upcoming submission requirements](https://developer.apple.com/support/upcoming-requirements/): Xcode/SDK và policy theo thời điểm.
9. [Apple — App Store provisioning profile](https://developer.apple.com/help/account/provisioning-profiles/create-an-app-store-provisioning-profile/): App ID và distribution signing.
10. [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): metadata, privacy, permissions và review.
11. [Apple — Privacy manifests](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files): `PrivacyInfo.xcprivacy`, required-reason APIs, SDKs.
12. [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/): ATT, dữ liệu/SDK và trách nhiệm công bố.
13. [Apple — macOS notarization](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/): Developer ID, hardened runtime, notarytool.
14. [Unity 6 — Deploy WebGL builds](https://docs.unity3d.com/6000.0/Documentation/Manual/webgl-deploying.html): compression headers, cache và hosting.
15. [Unity 6 — Gradle project structure](https://docs.unity3d.com/6000.0/Documentation/Manual/android-gradle-project-structure.html): launcher/unityLibrary và output.
16. [Google Play Policy Center](https://play.google.com/about/developer-content-policy/): disclosures, permissions, app content và policy cập nhật.

> **Phạm vi:** ví dụ thiết kế cho Unity 6, Android Google Play, Apple App Store/TestFlight và WebGL; macOS/Windows/Linux/console được phân biệt theo kênh. Mốc chính sách là snapshot kiểm ngày 15/12/2026; phải kiểm lại khi nộp bản mới. Các ID, artifact, log, permission paths, release tickets và lỗi `ArenaLab` đều là **tình huống giả lập**. Chưa ký artifact, truy cập store account, build Xcode/Gradle, chạy APK, deploy WebGL hay thử thiết bị trong bước viết tài liệu. Content QA chuyên môn thuộc STEP 6.
