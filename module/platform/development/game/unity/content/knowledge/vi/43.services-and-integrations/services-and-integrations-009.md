# Quản lý dữ liệu người dùng, lựa chọn đồng ý và yêu cầu của nền tảng

Một trò chơi Unity có thể dùng **Authentication** cho tài khoản, **Cloud Save** cho tiến trình, **Analytics** để cải thiện gameplay, **Ads** để kiếm doanh thu, cùng **Diagnostics** và plug-in bên ngoài để tìm lỗi. Người chơi chọn **“Không đồng ý thống kê”**, nhưng một SDK vẫn tải dữ liệu ngay khi app khởi động: màn hình Settings trông đúng, còn ứng dụng vẫn xử lý dữ liệu trái với lựa chọn được hiển thị. Tương tự, một nút **“Xóa tài khoản”** chỉ xóa `PlayerPrefs` hoặc chỉ xóa tài khoản Authentication **không tự xóa** dữ liệu trong Cloud Save, Analytics, leaderboard hay backend khác.

Bài thuộc chương **Dịch vụ và tích hợp** của **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject, Prefab, lập trình C#/MonoBehaviour, kết hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta thiết kế hệ **kiểm kê dữ liệu → quản lý lựa chọn theo mục đích → điều khiển SDK trước khi thu thập → tiếp nhận yêu cầu người chơi → rà yêu cầu cửa hàng**.

**Phạm vi:** Đây là kiến thức kỹ thuật và thực hành, **không phải ý kiến pháp lý**. Cơ sở pháp lý, thời hạn lưu giữ, yêu cầu theo độ tuổi/khu vực và chính sách của Apple, Google Play, Unity hoặc từng SDK phải được **đối chiếu tại thời điểm phát hành** với người phụ trách pháp lý và tài liệu phiên bản thực dùng.

> **Nguyên tắc:** “Có thể khởi tạo SDK”, “người chơi đã đồng ý”, “được phép thu thập”, “đã ngừng gửi” và “đã xóa dữ liệu cũ” là những điều kiện **khác nhau**. Không được lấy một điều kiện thay cho tất cả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập **data inventory** cho dữ liệu người chơi, dữ liệu thiết bị, sự kiện gameplay và thông tin do SDK bên thứ ba thu thập.
- Phân biệt dữ liệu **cần thiết để cung cấp dịch vụ**, dữ liệu **tùy chọn**, cơ sở xử lý, **lựa chọn đồng ý**, quyền của **hệ điều hành** và điều kiện theo **độ tuổi/khu vực**.
- Thiết kế các lựa chọn **Unasked / Granted / Denied / Revoked** riêng cho Analytics, quảng cáo cá nhân hóa và chẩn đoán tùy chọn.
- Đặt **fail-closed gate** để dịch vụ tùy chọn không hoạt động khi chưa đủ điều kiện, kể cả lựa chọn lưu từ lần chạy trước.
- Phân biệt **Unity 6.2+/Analytics 6.1+** dùng `EndUserConsent` với nhánh cũ dùng `StartDataCollection/StopDataCollection`.
- Hiểu **ATT** trên nền tảng Apple, **Privacy Nutrition Labels**, **privacy manifests**, **Google Play Data safety** và yêu cầu **xóa tài khoản**.
- Xây mã C# thử nghiệm có **ConsentManager**, **SDK adapter**, UI hành động người dùng và kiểm thử NUnit cho quy tắc gate.
- Phân biệt **rút lại đồng ý** với yêu cầu **truy cập, xuất hoặc xóa dữ liệu đã lưu**, thiết kế workflow backend có xác thực và retry.
- Kiểm thử **lần chạy đầu, offline, chuyển hồ sơ, người chưa đủ tuổi, OS permission denied, SDK auto-init và service API failure**.
- Kiểm tra privacy trên **Player build/thiết bị đích và network trace**, không chỉ quan sát Toggle trong Editor.

## 2. Kiểm kê dữ liệu: ai thu, để làm gì và ai xóa được?

Đừng bắt đầu bằng cách thêm một popup “Đồng ý tất cả”. Bắt đầu bằng **bản đồ dòng dữ liệu**: dữ liệu vào từ đâu, đi qua dịch vụ nào, được gắn ID gì, lưu bao lâu, được chia sẻ với ai, người chơi có thể điều khiển/xóa bằng cách nào.

| Nhóm dữ liệu | Ví dụ trong Unity | Mục đích | Trách nhiệm kỹ thuật |
| --- | --- | --- | --- |
| **Danh tính tài khoản** | Unity Authentication Player ID, ID liên kết Apple/Google, session token. | Đăng nhập, phục hồi game state. | Xác thực server-side; bảo vệ token; xóa đúng ID và các liên kết. |
| **Tiến trình chơi** | Level, inventory, cloud save, achievements. | Tiếp tục trên nhiều thiết bị. | Kiểm sở hữu dữ liệu, xuất/xóa qua từng store. |
| **Analytics events** | level_start, level_complete, tutorial_exit, session_length. | Cân bằng game và đo hiệu quả sản phẩm. | Data minimization, purpose gate, retention, vendor mapping. |
| **Quảng cáo/định danh thiết bị** | Ads SDK, mediation, IDFA hoặc dữ liệu đo quảng cáo. | Hiển thị hoặc đo lường quảng cáo. | Phân loại personalized/contextual, ATT khi áp dụng, CMP/vendor settings. |
| **Diagnostics/crash** | Stack trace, OS, hardware, thời điểm crash, app version. | Ổn định và chống lỗi. | Phân biệt dữ liệu cần cho dịch vụ và upload tùy chọn; kiểm project-level settings. |
| **Multiplayer/cộng đồng** | Lobby, Matchmaker, Friends, leaderboard, chat. | Chơi trực tuyến và tương tác. | Bảo vệ nội dung người dùng, moderation, lưu/xóa theo dịch vụ. |
| **Backend vận hành** | IP, request logs, authentication metadata. | Bảo mật, chống gian lận, vận hành. | Retention, access control, không xem IP tự động là ẩn danh. |
| **Hỗ trợ người chơi** | Ticket, ảnh chụp, log gửi thủ công. | Giải quyết yêu cầu. | Không tự đính kèm token, thông tin nhạy cảm, danh tính người khác. |

**“Chỉ có Player ID” vẫn có thể là dữ liệu cá nhân.** Một identifier giả danh vẫn có thể liên kết qua thời gian hoặc với tài khoản. Dữ liệu do nhà phát triển tự đưa vào Cloud Save cũng không tự nhiên trở thành ẩn danh chỉ vì không có email.

### 2.1. Mẫu một hàng data inventory

```yaml
data_key: level_complete_event
purpose: gameplay_analytics
fields:
  - level_id
  - result
  - duration_bucket_seconds
source: unity_gameplay
recipients:
  - reviewed_analytics_provider
identity_linkage: pseudonymous_player_reference
retention_policy: set_by_privacy_team
consent_gate: analytics
delete_owner: analytics_processor
privacy_notice_revision: privacy-v1
```

Đây là **mẫu cấu trúc tài liệu**, không phải file Unity tự đọc. `retention_policy` phải có **quy tắc thời hạn thực tế** trước release; không để “vô thời hạn” chỉ vì chưa thiết kế lịch xóa.

Không gửi cả đối tượng `PlayerProfile` vào một Analytics event bằng cách serialize JSON. Hãy **allowlist** những trường thật sự cần, tránh email, token, chat, vị trí chính xác hoặc dữ liệu người khác.

## 3. Cơ sở xử lý, thông báo và đồng ý: các lớp không thay nhau

Không phải mọi thao tác xử lý dữ liệu đều dùng **consent** làm cơ sở pháp lý. Tùy quốc gia và tính năng, có thể áp dụng thực hiện hợp đồng, nghĩa vụ pháp lý, lợi ích hợp pháp hoặc đồng ý, **với yêu cầu riêng**. Đội pháp lý/quyền riêng tư cần quyết định theo **mục đích và nơi phân phối**, không theo suy đoán của lập trình viên.

| Hoạt động | Cách nghĩ về kỹ thuật | Không được suy ra |
| --- | --- | --- |
| Đăng nhập / đồng bộ save do người chơi yêu cầu. | Thu tối thiểu để cung cấp tính năng; thông báo minh bạch. | “Đã đăng nhập” không có nghĩa đồng ý Ads/Analytics. |
| Analytics tùy chọn. | Chỉ bật khi purpose-specific policy cho phép; có cơ chế từ chối/rút lại. | SDK mặc định bật = đã được phép thu. |
| Personalized ads hoặc cross-app tracking. | Kiểm luật địa phương, consent/CMP/vendor, hạn chế tuổi và OS permission. | Nút consent trong game **không thay** Apple ATT. |
| Crash/diagnostics. | Phân biệt phần thiết yếu và phần tự chọn theo service/version. | UnityConsent tự quản lý mọi loại diagnostics. |
| Camera/microphone/location/notifications. | Xin OS permission khi tính năng cần; có fallback. | OS permission cho phép thu dữ liệu cho mọi mục đích khác. |
| Bảo mật và phòng gian lận. | Thu theo mục tiêu rõ, giới hạn truy cập và retention. | Mặc định được giữ mọi fingerprint hoặc token vô hạn. |

Một lựa chọn có giá trị phải gắn với **purpose rõ ràng**, tài liệu thông báo/version, danh sách bên xử lý và khả năng đổi ý. Tránh checkbox **tích sẵn**, nút “Từ chối” bị giấu, hoặc ép người chơi đồng ý tracking tùy chọn để được truy cập gameplay cốt lõi khi không có căn cứ phù hợp.

### 3.1. Ba câu hỏi khi thêm SDK

1. **SDK tự gửi gì trước khi ta gọi event?** Có auto-collect, device info, crash upload, session heartbeat hay identifier không?
2. **Quyền nào điều khiển nó?** App consent, SDK privacy API, Consent Management Platform (CMP), platform permission, project-level setting?
3. **Khi rút quyền/xóa tài khoản, xử lý queue và dữ liệu cũ ra sao?** SDK nào retry, lưu pending deletion, server nào xác nhận đã hoàn tất?

## 4. State machine: từ Unasked đến Revoked

Trong bài lab, mỗi mục đích có trạng thái độc lập. Đây là **mô hình kỹ thuật minh họa**; loại thông báo có cần opt-in hay opt-out phụ thuộc luật và cấu hình service thật.

| Trạng thái | Ý nghĩa | Quy tắc lab |
| --- | --- | --- |
| `Unasked` | Chưa có lựa chọn hợp lệ ở policy revision hiện tại. | **Tắt** hoạt động tùy chọn. |
| `Granted` | Người dùng đã chủ động cấp lựa chọn theo mục đích. | Chỉ **có thể bật** khi đủ tất cả gate khác. |
| `Denied` | Người dùng từ chối. | Không bật. |
| `Revoked` | Từng cho phép rồi rút lại. | Dừng phát sinh mới, xử lý queued events theo SDK. |

```mermaid
flowchart TD
    A["Start app<br/>default deny optional"]
    B["Load saved purpose choices"]
    C{"Policy revision<br/>and account match?"}
    U["Unasked"]
    D["Denied / Revoked"]
    G["Granted"]
    P{"Region / age / vendor policy<br/>+ platform permission?"}
    OFF["Optional SDK OFF<br/>inspect queued events"]
    ON["Enable allowed purpose only"]
    A --> B --> C
    C -->|"No"| U --> OFF
    C -->|"Yes, denied"| D --> OFF
    C -->|"Yes, granted"| G --> P
    P -->|"All conditions true"| ON
    P -->|"Any condition false"| OFF
    ON -->|"Revoke / account change"| OFF
```

Với một hoạt động tùy chọn `p`:

\[
\mathrm{Allowed}(p)=
(\mathrm{Choice}(p)=\mathrm{Granted})
\land \mathrm{PolicyEligible}(p)
\land \mathrm{PlatformAuthorized}(p)
\land \mathrm{SdkConfigured}(p).
\]

**Điểm quan trọng:** `Granted` là một **đầu vào**, không phải lệnh bypass mọi điều kiện. App cần kiểm lại vùng, độ tuổi, tài khoản, OS permission và policy revision khi thay đổi. Mặc định không được coi **Unasked** là “đồng ý ngầm” trong workflow thực hành.

### 4.1. Ba loại hành động khác nhau

| Hành động | Điều xảy ra ngay | Điều **không tự xảy ra** |
| --- | --- | --- |
| **Deny** | Không kích hoạt hoạt động tùy chọn tương ứng. | Không mặc định xóa event đã thu trước đó. |
| **Revoke** | Ngừng thu thập mới, áp signal SDK/vendor, kiểm queue. | Không đồng nghĩa account/cloud data đã bị xóa. |
| **Delete / Export request** | Khởi động quy trình có xác minh và request ID. | Không hoàn thành tức thì nếu có nhiều processor/bản sao lưu. |

`PlayerPrefs.DeleteAll()` **không xóa dữ liệu server**. Hơn nữa Unity Analytics có thể dùng PlayerPrefs để nhớ yêu cầu xóa đang chờ retry khi thiết bị offline; xóa toàn bộ PlayerPrefs giữa quy trình này có thể làm mất dấu pending deletion.

## 5. Yêu cầu khi phát hành trên App Store, Google Play và nền tảng khác

Bảng này là **checklist tìm tài liệu bắt buộc**, không phải chứng nhận app đã đạt chính sách.

| Nền tảng | Cần rà soát | Bằng chứng trước khi nộp build |
| --- | --- | --- |
| **Apple App Store Privacy Details** | App và SDK bên thứ ba thu dữ liệu gì, liên kết với người dùng không, dùng tracking không. | **Privacy Nutrition Labels** khớp network behavior và SDK inventory. |
| **Apple ATT** | Hoạt động tracking theo định nghĩa ATT/IDFA có quyền hệ thống hay không. | Trạng thái NotDetermined/Denied/Restricted/Authorized trên iOS device. |
| **Apple privacy manifests** | `PrivacyInfo.xcprivacy`, required-reason APIs và SDK privacy disclosures. | Xcode archive privacy report và SDK package check. |
| **Apple account deletion** | App hỗ trợ account creation phải có cách **khởi tạo xóa tài khoản trong app**; không chỉ vô hiệu hóa. | Account Settings > Delete, reauth/confirm, kết quả và retention notice. |
| **Google Play Data safety** | Khai thu thập/chia sẻ/bảo vệ dữ liệu, nhà cung cấp và deletion. | Form Play Console đúng với dữ liệu thật và version SDK. |
| **Google Play privacy policy** | Link store và trong app, loại dữ liệu, mục đích, bên nhận, retention, contact. | URL công khai còn hoạt động, nhất quán với game. |
| **Google Play account deletion** | App cho tạo tài khoản cần đường yêu cầu xóa **trong app và qua web** theo policy. | Nút trong app, web resource, thông tin trong Data safety. |
| **Console / PC / XR** | Quy tắc platform identity, user content, parental restrictions, camera/mic/location. | Checklist cho từng store/hardware và quyền OS cụ thể. |

**ATT** cho iOS là quyền riêng của hệ điều hành khi hoạt động thuộc phạm vi tracking; **không có ATT Authorized** thì không được truy cập IDFA/tracking như đã được phép. **ATT Authorized không thay thế** cơ sở xử lý hoặc consent khác theo luật áp dụng. Privacy manifest là khai báo **dữ liệu và lý do dùng API**, không phải hộp thoại ATT. Fingerprinting không trở thành hợp lệ bằng cách thay IDFA bằng identifier bí mật.

### 5.1. Yêu cầu xóa account là việc của sản phẩm, không chỉ của SDK

Tài liệu Apple guideline 5.1.1(v) yêu cầu app hỗ trợ tạo account cho phép **khởi tạo xóa trong app**, bao gồm cả trường hợp app tự tạo account/guest account. Google Play có yêu cầu **đường trong app lẫn web resource** đối với app cho tạo tài khoản theo phạm vi policy. Nút chỉ **Deactivate** không thay thế **Delete**. Nếu có Sign in with Apple, subscription hoặc dữ liệu buộc giữ theo luật, cần quy trình riêng, giải thích rõ.

### 5.2. Trẻ em và người dùng chưa đủ tuổi

Quy định về **COPPA, Apple Kids Category, Google Play Families, địa phương/khu vực và parental consent** khác nhau. Một checkbox “Tôi trên 18” không tự bảo đảm đủ điều kiện. Thiết kế khuyến nghị:

- Khi tuổi/eligibility chưa được xác minh, **không bật tracking tùy chọn**.
- Chặn những SDK hoặc tính năng mà nhóm tuổi không được phép dùng; thiết kế onboarding/phụ huynh theo đúng pháp luật và store.
- Không ghi ngày sinh chính xác nếu không cần; giảm dữ liệu về age band/eligibility được xác minh khi phù hợp.
- Khi người chơi chuyển tài khoản, vùng hoặc phụ huynh rút quyền, **đánh giá lại từng purpose**, không tiếp tục dùng `Granted` cũ một cách mù quáng.
- Không tuyên bố “COPPA compliant” chỉ vì đã tắt một Toggle quảng cáo; cần đánh giá **toàn bộ SDK, lưu trữ và nội dung cộng đồng**.

## 6. Kiến trúc Unity: tách game logic, consent và SDK

**Một Toggle không đủ để ngăn network request.** Có SDK tự khởi tạo, gửi startup diagnostics, thu session, đẩy queue từ lần trước hoặc dùng native code trước khi Scene Settings xuất hiện.

```mermaid
flowchart LR
    UI["PrivacySettings UI"]
    CHOICES["Purpose choices<br/>revisioned"]
    TRUST["Trusted eligibility<br/>age / region / platform"]
    GATE["Effective purpose gate<br/>default false"]
    ADA["Service adapters"]
    S1["Unity Analytics"]
    S2["Ads / CMP / mediation"]
    S3["Optional diagnostics"]
    ESS["Essential Authentication / Cloud Save<br/>separate policy and lawful basis"]
    UI --> CHOICES --> GATE
    TRUST --> GATE
    GATE --> ADA
    ADA --> S1
    ADA --> S2
    ADA --> S3
    ESS -.->|"independent contract"| TRUST
```

**Thứ tự khởi động:**

1. Kiểm SDK nào được nhúng và **có thể tự gửi dữ liệu ngay sau launch**.
2. Thiết lập default privacy/SDK configuration **trước khi SDK có thể thu**, không đợi màn Settings.
3. Đọc lựa chọn đúng tài khoản, kiểm **notice revision** và độ tin cậy của local cache.
4. Đánh giá policy theo mục đích; ở iOS kiểm trạng thái ATT thật khi relevant.
5. Đồng bộ choice/gates vào từng **SDK-specific API** và thực hiện event dispatch qua adapter.
6. Khi người dùng đổi ý, dừng gửi **ngay** tại gate, xử lý pending queue và cập nhật processor.
7. Khi logout/chuyển account, reset các gate cần thiết và chỉ nạp lựa chọn của đúng profile.

**UnityServices.InitializeAsync()** có thể khởi tạo các UGS packages đã cài. **Không mặc định coi nó là thao tác không có dữ liệu mạng**. Kiểm Developer Data defaults, Diagnostics settings, Analytics package version và chính sách các SDK khác **trước khi gọi** ở môi trường production.

## 7. Bài thực hành: Scene và lựa chọn theo mục đích

Tạo Scene `PrivacySettingsLab`:

```text
PrivacySettingsLab
├── PrivacyServices
│   ├── PrivacyConsentManager        (mục 8)
│   └── PrivacyLocalProbe            (mục 9, không gửi mạng)
└── Canvas
    ├── NoticeSummary               (mục đích + policy link)
    ├── AnalyticsAllow / AnalyticsDeny
    ├── PersonalizedAdsAllow / PersonalizedAdsDeny
    ├── DiagnosticsAllow / DiagnosticsDeny
    ├── DeclineAll / RevokeAll
    ├── ContinueWithoutOptionalData
    ├── RequestExport                 (backend flow riêng)
    └── RequestAccountDeletion        (backend flow riêng)
```

**Hợp đồng giao diện:** người chơi phải **chủ động** bấm Allow/Deny; không gọi cấp quyền từ `Start` để làm checkbox sáng đẹp. Có đường đi tiếp khi từ chối hoạt động tùy chọn, link chính sách quyền riêng tư và nơi quay lại đổi lựa chọn. **Export/Delete** không được nối với code xóa PlayerPrefs rồi báo “Xong”.

Mục tiêu lab là **chứng minh gate logic**, chưa phải tích hợp pháp lý hoàn chỉnh. `PrivacyLocalProbe` ở mục 9 không dùng SDK, nên **không gửi dữ liệu ra mạng**.

## 8. Code 1 — Consent Manager và quy tắc gating

Tạo `Assets/Scripts/Privacy/PrivacyConsentManager.cs`. Script dùng những API Unity C# thông dụng để quản lý **cache lựa chọn local**. `IOptionalDataGate` là interface **tự định nghĩa trong bài**, không phải API của UGS. Mục `11` mới bàn cách nối SDK thực.

```csharp
using System;
using UnityEngine;

public enum PrivacyPurpose
{
    Analytics,
    PersonalizedAds,
    OptionalDiagnostics
}

public enum PrivacyChoice
{
    Unasked = 0,
    Granted = 1,
    Denied = 2,
    Revoked = 3
}

public interface IOptionalDataGate
{
    // Production adapter: bật/tắt SDK collection,
    // vendor consent và xử lý hàng đợi.
    void Apply(bool analytics, bool ads, bool diagnostics);
}

public static class PrivacyRules
{
    public static bool CanEnable(
        PrivacyChoice choice,
        bool policyEligible,
        bool needsPlatformPermission,
        bool platformAuthorized)
    {
        return choice == PrivacyChoice.Granted &&
               policyEligible &&
               (!needsPlatformPermission || platformAuthorized);
    }
}

public sealed class PrivacyConsentManager : MonoBehaviour
{
    // Tăng revision khi notice/purpose thay đổi cần hỏi lại.
    private const string NoticeRevision = "privacy-v1";

    [SerializeField] private string localProfileKey = "lab-guest";
    [SerializeField] private MonoBehaviour gateComponent;

    private IOptionalDataGate gate;
    private PrivacyChoice analytics;
    private PrivacyChoice ads;
    private PrivacyChoice diagnostics;

    // Mặc định false đến khi verified qua trusted flow.
    private bool policyEligible;
    private bool trackingAuthorized;

    public event Action ChoicesChanged;

    private string Prefix =>
        "gameunity.privacy." + localProfileKey + ".";

    private void Awake()
    {
        gate = gateComponent as IOptionalDataGate;
        if (gateComponent != null && gate == null)
            Debug.LogError("Gate component không phù hợp.", this);

        ApplyGates(); // Fail closed ngay từ đầu.
        Load();
    }

    private void OnEnable()
    {
        ApplyGates();
    }

    public PrivacyChoice GetChoice(PrivacyPurpose purpose)
    {
        switch (purpose)
        {
            case PrivacyPurpose.Analytics: return analytics;
            case PrivacyPurpose.PersonalizedAds: return ads;
            case PrivacyPurpose.OptionalDiagnostics:
                return diagnostics;
            default: return PrivacyChoice.Unasked;
        }
    }

    public bool CanUse(PrivacyPurpose purpose)
    {
        bool needsAtt =
            purpose == PrivacyPurpose.PersonalizedAds &&
            Application.platform == RuntimePlatform.IPhonePlayer;

        return PrivacyRules.CanEnable(
            GetChoice(purpose),
            policyEligible,
            needsAtt,
            trackingAuthorized);
    }

    // Chỉ gọi do người chơi thật sự chọn ở UI.
    public void SetChoice(
        PrivacyPurpose purpose, PrivacyChoice choice)
    {
        if (choice == PrivacyChoice.Unasked)
            return;

        switch (purpose)
        {
            case PrivacyPurpose.Analytics:
                analytics = choice; break;
            case PrivacyPurpose.PersonalizedAds:
                ads = choice; break;
            case PrivacyPurpose.OptionalDiagnostics:
                diagnostics = choice; break;
            default: return;
        }

        ApplyGates(); // Dừng gửi trước khi lưu.
        Save();
        ChoicesChanged?.Invoke();
    }

    public void DeclineAll()
    {
        analytics = PrivacyChoice.Denied;
        ads = PrivacyChoice.Denied;
        diagnostics = PrivacyChoice.Denied;
        ApplyGates();
        Save();
        ChoicesChanged?.Invoke();
    }

    public void RevokeAll()
    {
        analytics = PrivacyChoice.Revoked;
        ads = PrivacyChoice.Revoked;
        diagnostics = PrivacyChoice.Revoked;
        ApplyGates();
        Save();
        ChoicesChanged?.Invoke();
    }

    // Chỉ gọi từ bộ kiểm region/age/vendor đáng tin.
    public void SetEligibilityFromTrustedFlow(bool eligible)
    {
        policyEligible = eligible;
        ApplyGates();
    }

    // Chỉ gọi sau khi hệ điều hành trả trạng thái.
    // Không tự gọi true từ một Toggle trong game.
    public void SetTrackingAuthorizationFromOs(bool authorized)
    {
        trackingAuthorized = authorized;
        ApplyGates();
    }

    public void Load()
    {
        string version = PlayerPrefs.GetString(
            Prefix + "noticeRevision", "");

        if (version != NoticeRevision)
        {
            // Không kế thừa Granted từ purpose text cũ.
            analytics = PrivacyChoice.Unasked;
            ads = PrivacyChoice.Unasked;
            diagnostics = PrivacyChoice.Unasked;
        }
        else
        {
            analytics = Read("analytics");
            ads = Read("ads");
            diagnostics = Read("diagnostics");
        }

        ApplyGates();
        ChoicesChanged?.Invoke();
    }

    private PrivacyChoice Read(string field)
    {
        int n = PlayerPrefs.GetInt(Prefix + field, 0);
        return n >= 0 && n <= 3
            ? (PrivacyChoice)n
            : PrivacyChoice.Unasked;
    }

    private void Save()
    {
        PlayerPrefs.SetString(
            Prefix + "noticeRevision", NoticeRevision);
        PlayerPrefs.SetInt(Prefix + "analytics", (int)analytics);
        PlayerPrefs.SetInt(Prefix + "ads", (int)ads);
        PlayerPrefs.SetInt(
            Prefix + "diagnostics", (int)diagnostics);
        PlayerPrefs.Save(); // Chỉ khi có thao tác, không mỗi frame.
    }

    private void ApplyGates()
    {
        gate?.Apply(
            CanUse(PrivacyPurpose.Analytics),
            CanUse(PrivacyPurpose.PersonalizedAds),
            CanUse(PrivacyPurpose.OptionalDiagnostics));
    }

    private void OnDisable()
    {
        gate?.Apply(false, false, false);
    }
}
```

### 8.1. Cách đọc đúng ví dụ

- `Unasked`, `Denied` và `Revoked` luôn trả false trong `PrivacyRules.CanEnable`.
- `Granted` **chưa đủ**: `policyEligible` khởi đầu false, chỉ cho phép khi **trusted policy evaluator** xác nhận.
- Với personalized tracking ads trên iOS, code mô phỏng thêm ATT gate. Trong sản phẩm, **eligibility phải theo từng purpose/vendor** và mapping ATT dựa vào **hoạt động tracking thực tế**, không đánh đồng mọi Ads.
- Tải `PlayerPrefs` sau khi chọn đúng profile; khi revision đổi, không tự tái cấp Granted. Đây là **chính sách lab**, thay đổi thông báo có cần hỏi lại hay không phải được duyệt.
- `OnDisable` cắt sender do adapter điều khiển. **Nó không ngăn** SDK native tự thu từ trước khi component tồn tại.
- `trackingAuthorized` **không được lưu làm bằng chứng ATT**; mỗi lần có yêu cầu tracking, phải tra trạng thái thật của OS và theo dõi khi OS permission thay đổi.

**Quan trọng:** `PlayerPrefs` không mã hóa và không chống chỉnh sửa. Nó chỉ là **local cache của lựa chọn**, không lưu password, refresh token, email, dữ liệu nhạy cảm hay bằng chứng pháp lý duy nhất. Backend khi cần nên lưu **consent receipt** có purpose, notice revision, thời điểm, nguồn lựa chọn, identity đã giảm thiểu và retention phù hợp.

## 9. Code 2 — Adapter thử nghiệm và nút Settings

### 9.1. `PrivacyLocalProbe.cs` — không dùng dịch vụ ngoài

```csharp
using UnityEngine;

public sealed class PrivacyLocalProbe :
    MonoBehaviour, IOptionalDataGate
{
    public bool AnalyticsEnabled { get; private set; }
    public bool AdsEnabled { get; private set; }
    public bool DiagnosticsEnabled { get; private set; }
    public int ApplyCount { get; private set; }

    public void Apply(bool analytics, bool ads, bool diagnostics)
    {
        AnalyticsEnabled = analytics;
        AdsEnabled = ads;
        DiagnosticsEnabled = diagnostics;
        ApplyCount++;

        // Lab: không có SDK/network.
        // Production: gọi đúng privacy API từng vendor,
        // stop collection và xử lý queued events.
    }
}
```

Gắn probe và manager lên GameObject `PrivacyServices`. Kéo `PrivacyLocalProbe` vào field `gateComponent` của Manager. Sau lần mở đầu, cả ba cờ của Probe false. Một test harness tin cậy có thể gọi `manager.SetEligibilityFromTrustedFlow(true)` **chỉ để thử logic**, không coi đó là kiểm chứng tuổi/pháp lý thật.

### 9.2. `PrivacySettingsActions.cs` — chỉ gọi từ lựa chọn UI chủ động

```csharp
using UnityEngine;

public sealed class PrivacySettingsActions : MonoBehaviour
{
    [SerializeField] private PrivacyConsentManager manager;

    public void AllowAnalytics() =>
        Choose(PrivacyPurpose.Analytics, PrivacyChoice.Granted);
    public void DenyAnalytics() =>
        Choose(PrivacyPurpose.Analytics, PrivacyChoice.Denied);

    public void AllowPersonalizedAds() =>
        Choose(PrivacyPurpose.PersonalizedAds, PrivacyChoice.Granted);
    public void DenyPersonalizedAds() =>
        Choose(PrivacyPurpose.PersonalizedAds, PrivacyChoice.Denied);

    public void AllowOptionalDiagnostics() =>
        Choose(PrivacyPurpose.OptionalDiagnostics, PrivacyChoice.Granted);
    public void DenyOptionalDiagnostics() =>
        Choose(PrivacyPurpose.OptionalDiagnostics, PrivacyChoice.Denied);

    public void DeclineAll()
    {
        if (manager != null) manager.DeclineAll();
    }

    public void RevokeAll()
    {
        if (manager != null) manager.RevokeAll();
    }

    private void Choose(
        PrivacyPurpose purpose, PrivacyChoice choice)
    {
        if (manager != null) manager.SetChoice(purpose, choice);
    }
}
```

Gắn mỗi Button.onClick vào method tương ứng. Các nút “Xuất dữ liệu”, “Xóa tài khoản” phải chuyển đến **flow có xác thực với backend**, không dùng `RevokeAll()` như thay thế cho xóa dữ liệu.

### 9.3. Mọi điểm phát sự kiện cũng cần kiểm

Đặt đoạn sau **bên trong MonoBehaviour gameplay** thực tế; không phải script độc lập:

```csharp
[SerializeField] private PrivacyConsentManager consent;

public void OnLevelCompleted(int levelIndex)
{
    if (consent == null ||
        !consent.CanUse(PrivacyPurpose.Analytics))
        return;

    // Chỉ tới đây mới nhờ adapter Analytics thật
    // phát event allowlisted "level_completed".
    // Không truyền email, token hoặc toàn PlayerProfile.
}
```

Kiểm ở gameplay caller là **phòng vệ thêm**, không thay **gate trong SDK adapter**. Nếu một plug-in tự phát event trong `Awake` hoặc khi nhận notification, nó vẫn cần chính sách startup/privacy riêng.

## 10. Unity Analytics và Developer Data: chọn đúng phiên bản SDK

Theo tài liệu Unity hiện hành, đường tích hợp khác nhau theo **bản Unity Editor và Analytics SDK**:

| Nhánh | API điều khiển Analytics | Cần kiểm |
| --- | --- | --- |
| **Unity 6.2+ với Analytics SDK 6.1+** | `UnityEngine.UnityConsent.EndUserConsent.SetConsentState`, `AnalyticsIntent`. | Developer Data framework, consent từ chính người dùng, Dashboard configuration. |
| **Unity 6.1 trở xuống hoặc Analytics SDK 6.0 trở xuống** | Khởi tạo `UnityServices.InitializeAsync`; sau khi đủ điều kiện dùng `AnalyticsService.Instance.StartDataCollection()` và `StopDataCollection()`. | Analytics version và hành vi dormant trước collection. |
| **Diagnostics** | Cấu hình riêng, gồm mức project-level theo Unity version. | Không giả định do cùng API `UnityConsent` quản lý. |
| **Ads/mediation** | Consent APIs riêng cho nhà cung cấp / CMP / privacy framework. | Không coi Analytics consent tự lan sang mạng quảng cáo khác. |

### 10.1. Ví dụ bridge cho Unity 6.2+ và package phù hợp

```csharp
// CHỈ dùng với engine/package có UnityConsent API.
using UnityEngine.UnityConsent;

public static class ModernUnityConsentBridge
{
    public static void Apply(
        bool analyticsAllowed, bool adsAllowed)
    {
        ConsentState state = EndUserConsent.GetConsentState();

        state.AnalyticsIntent = analyticsAllowed
            ? ConsentStatus.Granted
            : ConsentStatus.Denied;
        state.AdsIntent = adsAllowed
            ? ConsentStatus.Granted
            : ConsentStatus.Denied;

        EndUserConsent.SetConsentState(state);
    }
}
```

**Điều quan trọng:** `analyticsAllowed` và `adsAllowed` là **kết quả hiệu lực của tất cả gates**, không phải raw Toggle. Snippet cần biên dịch trong một assembly/conditional build dùng Unity 6.2+ và package có API; không copy vào project cũ. Nó **không xin ATT** và không quản lý tất cả các ad network độc lập. Các enum `Denied`/`Revoked` có semantics thay đổi theo nhánh/tài liệu; đối chiếu version trước khi gọi.

### 10.2. Ví dụ nhánh Analytics SDK trước đó

```csharp
// Chỉ dùng với Analytics SDK phiên bản cũ phù hợp.
using Unity.Services.Analytics;
using Unity.Services.Core;

public static class LegacyAnalyticsBridge
{
    public static async System.Threading.Tasks.Task
        InitializeAndSetAsync(bool allowed)
    {
        // Trước bước này phải kiểm SDK auto-collection
        // và privacy config của toàn bộ UGS project.
        await UnityServices.InitializeAsync();

        if (allowed)
            AnalyticsService.Instance.StartDataCollection();
        else
            AnalyticsService.Instance.StopDataCollection();
    }
}
```

**Không đưa cả hai nhánh bridge vào một project rồi hy vọng runtime tự chọn API**. Dùng package/version adapter, asmdef hoặc conditional compilation. Và không gọi `UnityServices.InitializeAsync` mỗi lần mở Settings hoặc mỗi lần bấm Toggle.

### 10.3. Xóa dữ liệu Analytics có điều kiện thứ tự

Trong nhánh Unity 6.2+, tài liệu Unity yêu cầu **đặt `AnalyticsIntent` sang Denied trước** khi `AnalyticsService.Instance.RequestDataDeletion()`; còn Granted có thể khiến SDK ném exception. Lệnh xóa cần xử lý khi offline, retry và kiểm trạng thái theo provider.

**RequestDataDeletion của Analytics không thay thế xóa Authentication, Cloud Save, Friends, Leaderboards, Lobby hoặc backend riêng.** Không gọi `PlayerPrefs.DeleteAll()` tùy tiện khi SDK đang dùng local storage để ghi nhớ/retry yêu cầu xóa.

## 11. Yêu cầu xem, xuất và xóa dữ liệu: workflow ở backend

Một nút **Xóa tài khoản** cần quy trình nhiều bước, không phải chỉ một lời gọi từ Unity Client.

```mermaid
flowchart TD
    A["User requests export / delete"]
    B["Verify identity and ownership"]
    C["Create request ID / audit record"]
    D["Stop new optional collection<br/>protect against recreation"]
    E["Dispatch to all processors"]
    F{"All results verified?"}
    G["Pending / retry / explain exceptions"]
    H["Completed / PartialWithLegalRetention"]
    I["Notify requester"]
    A --> B --> C --> D --> E --> F
    F -->|"No"| G --> E
    F -->|"Yes"| H --> I
```

### 11.1. Thứ tự xóa ví dụ

1. **Xác minh người yêu cầu** qua session/re-authentication và kiểm quyền server-side. Không tin một `playerId` do Client tự truyền rồi xóa không kiểm.
2. Tạo **request ID**, ghi trạng thái Received → Verified → Processing và giải thích hậu quả về save, vật phẩm, multiplayer, subscriptions hoặc nội dung đã tạo.
3. **Chặn thu thập dữ liệu mới** không còn hợp lệ, quản lý session đang chạy và ngăn hệ thống tự tạo lại dữ liệu đang bị xóa.
4. Fan-out tới **Cloud Save / files**, **Analytics**, **Friends/leaderboards/multiplayer**, backend/game records, ad/crash providers tùy inventory thực tế.
5. Chỉ xóa **Authentication account** sau khi hoàn thành những bước cần Player ID/token để tra cứu. Tài liệu Unity nói `DeleteAccountAsync()` **chỉ xóa Authentication account**.
6. Theo dõi các processor còn pending/failed, retry có giới hạn, tách những thông tin cần giữ theo nghĩa vụ pháp lý/bảo mật nếu được xác nhận.
7. Chỉ ghi **Completed** khi có bằng chứng cho từng bước cần thiết. Nếu chưa xong, thông báo **đang xử lý** thay vì “đã xóa xong”.

Ví dụ hồ sơ yêu cầu **giả định** để minh họa kiến trúc (không phải API Unity):

```json
{
  "requestId": "test-request-042",
  "subjectKey": "pseudonymous-player-key",
  "kind": "delete_account",
  "status": "processing",
  "requestedAtUtc": "2026-12-01T10:00:00Z",
  "processors": [
    {"name": "cloud_save", "status": "completed"},
    {"name": "analytics", "status": "pending"},
    {"name": "authentication", "status": "pending"}
  ]
}
```

Mọi request thật cần kiểm quyền, xác minh danh tính, giới hạn ai xem record, retention và khả năng audit. **Không đặt server/admin API key vào Unity Player**; thao tác có quyền cao nằm trong backend được bảo vệ.

### 11.2. Xuất dữ liệu khác xóa dữ liệu

- **Access/Export:** trả thông tin thuộc phạm vi hợp pháp của **đúng người yêu cầu**, có giới hạn, định dạng dễ hiểu và đường tải an toàn với thời hạn.
- **Correction:** cho sửa nickname/profile khi phù hợp, không sửa log an ninh theo cách phá bằng chứng.
- **Delete:** xử lý data stores/processor và bản sao hợp lý theo policy; retention exceptions phải rõ ràng.
- **Unity Player Accounts** khác với **game-specific Unity Authentication Player ID**: một loại tài khoản do người dùng có quan hệ trực tiếp với nhà cung cấp, một loại được trò chơi dùng làm ID. Không gửi mọi request tới cùng một API.

## 12. Thiết kế bảo mật và giới hạn dữ liệu từ đầu

| Nhu cầu | Không nên | Giải pháp cần cân nhắc |
| --- | --- | --- |
| Đo level completion | Gửi PlayerProfile, email, vị trí từng giây. | Event `level_id`, `result` và duration bucket theo purpose đã được duyệt. |
| Chẩn đoán crash | Đính kèm refresh token và toàn bộ save file. | Stack trace/build info đã lọc dữ liệu nhạy cảm. |
| Lưu tiến trình | Ghi tên thật/IP trên mọi record. | Player ID nội bộ và trạng thái game cần thiết. |
| Chống gian lận | Lưu fingerprint thiết bị vô hạn. | Threat model, dữ liệu tối thiểu, retention và lawful basis cụ thể. |
| Export dữ liệu | Cho Client A đọc record chỉ vì biết ID của B. | Server authentication và ownership authorization. |
| Thu thập từ ad SDK | Giả định chỉ có quảng cáo contextual là không thu gì. | Xem traffic, IP/ID, vendor policy và store disclosures. |

**Lưu trữ và truyền dữ liệu:**

- Dùng **TLS**, không đưa token vào URL/query string hoặc Unity Console logs.
- Token/secret cần secure storage đúng platform; **không lưu vào PlayerPrefs**.
- Hạn chế access vào cloud/analytics, tạo account riêng cho tác vụ hỗ trợ và audit.
- Xem xét backup/restore/retention và cơ chế xóa; xóa primary database không tự xóa mọi backup lập tức.
- Mỗi bản cập nhật SDK/native plugin cần rà lại **transitive data recipients**, privacy manifest/Data safety.
- Ngắt mạng không có nghĩa “người chơi đã đồng ý”: offline đầu tiên vẫn là Unasked và optional SDK phải theo chính sách.
- Với game có người chơi trẻ em, hạn chế đặc biệt áp dụng cả data analytics, chat, UGC, quảng cáo và SDK ngoài.

## 13. Ma trận kiểm thử chức năng và chính sách

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| P01 | Cài game lần đầu, chưa có lựa chọn. | Optional gates off; không có outbound optional traffic. |
| P02 | Chỉ Analytics Granted, các mục khác Unasked. | Chỉ Analytics có thể bật **nếu** eligibility đủ. |
| P03 | Analytics Granted nhưng `policyEligible=false`. | Vẫn không bật SDK collection. |
| P04 | Bấm Decline All. | Không bật optional events; gameplay cơ bản theo thiết kế vẫn hoạt động. |
| P05 | Analytics đang gửi, người chơi rút đồng ý. | Ngừng gửi mới, xử lý queue/vendor state. |
| P06 | Thiết bị offline khi rút đồng ý hoặc request xóa. | Yêu cầu ở trạng thái chờ, không báo server đã xóa. |
| P07 | Restart app, cùng profile và notice revision. | Khôi phục choice, **đánh giá lại** OS/policy. |
| P08 | Notice revision đổi đáng kể. | Không tự kế thừa Granted cũ; yêu cầu lựa chọn lại theo policy. |
| P09 | Trên máy chung chuyển Player A → Player B. | B không nhận choices/token của A. |
| P10 | iOS ATT Denied, consent Ads Granted. | Không bật tracking thuộc ATT. |
| P11 | iOS ATT Authorized, consent Ads Denied. | Không bật cá nhân hóa/tracking tùy chọn. |
| P12 | Unknown age / child-restricted profile. | Không bật dịch vụ bị hạn chế. |
| P13 | Unity Analytics SDK cũ. | Dùng Start/Stop API của phiên bản đó, không gọi API engine không có. |
| P14 | Unity Analytics SDK 6.1+ với Unity 6.2+. | Sử dụng Developer Data consent state đúng. |
| P15 | SDK tự gửi data trong `Awake` trước UI. | Network test phát hiện, cấu hình startup lại. |
| P16 | Player A yêu cầu export. | Không xuất dữ liệu Player B; link/receipt an toàn. |
| P17 | Cloud Save deletion trả lỗi 503. | Request vẫn Pending/Retry, không báo Completed. |
| P18 | Client xóa Authentication trước khi biết các data processors. | Test phát hiện thiếu ID để dọn, sửa trình tự backend. |
| P19 | App tạo tài khoản nộp App Store/Google Play. | In-app deletion path, Android web link và policy disclosures. |
| P20 | Analytics SDK còn Granted khi gọi deletion. | Test phát hiện lỗi order, chuyển Denied trước. |
| P21 | Nâng version, thay quảng cáo SDK. | Data inventory/Privacy manifest/Data safety cập nhật. |
| P22 | Bật/tắt lựa chọn 30 lần. | Không tạo nhiều sender/listener hoặc duplicate event. |
| P23 | Diagnostics tùy chọn Denied. | Chỉ hoạt động thực sự thiết yếu được phép theo riêng service. |
| P24 | Personalized ads Denied nhưng app chạy contextual ads. | Chỉ hoạt động nếu vendor/region/age policy cho phép và disclosure chính xác. |

**Đo từ thời điểm app launch**, không chỉ sau khi Consent UI xuất hiện. Dùng **test tenant/account** và network recorder, không dùng dữ liệu người chơi thật. Unit test chỉ kiểm Boolean; **integration test trên Player build** mới có thể phát hiện SDK auto-init, native uploads và background retry.

### 13.1. Unit test cho PrivacyRules

Tạo Edit Mode test sử dụng NUnit:

```csharp
using NUnit.Framework;

public sealed class PrivacyRulesTests
{
    [Test]
    public void UnknownDeniedRevoked_AreAlwaysOff()
    {
        Assert.IsFalse(PrivacyRules.CanEnable(
            PrivacyChoice.Unasked, true, false, true));
        Assert.IsFalse(PrivacyRules.CanEnable(
            PrivacyChoice.Denied, true, false, true));
        Assert.IsFalse(PrivacyRules.CanEnable(
            PrivacyChoice.Revoked, true, false, true));
    }

    [Test]
    public void Granted_NeedsPolicyAndRequiredPlatformPermission()
    {
        Assert.IsFalse(PrivacyRules.CanEnable(
            PrivacyChoice.Granted, false, false, true));
        Assert.IsFalse(PrivacyRules.CanEnable(
            PrivacyChoice.Granted, true, true, false));
        Assert.IsTrue(PrivacyRules.CanEnable(
            PrivacyChoice.Granted, true, true, true));
    }

    [Test]
    public void NoExtraPlatformGate_StillNeedsPolicy()
    {
        Assert.IsTrue(PrivacyRules.CanEnable(
            PrivacyChoice.Granted, true, false, false));
    }
}
```

**Giới hạn:** test ở trên không chứng minh server đã xóa dữ liệu hoặc SDK không gửi request. Chạy thêm Play Mode test cho UI/profile/revision, mock SDK adapter và kiểm lưu/đọc; rồi chạy thiết bị thật với proxy/traffic inspection theo quy định của môi trường test.

## 14. Troubleshooting: xác định lỗi ở tầng nào

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
| --- | --- | --- |
| Analytics gửi trước Consent UI. | SDK auto-init/event queue/startup collection. | Network trace từ launch, privacy config trước Initialize. |
| Denied Ads nhưng vẫn thấy advertising ID. | CMP/Ads SDK/ATT không nhận signal. | Tách 3 lớp app/OS/vendor, kiểm traffic. |
| Analytics đã tắt nhưng Ads vẫn thu. | Analytics/Ads dùng API privacy khác nhau. | Gọi từng provider adapter, không chia sẻ một bool mù quáng. |
| User Granted mà Analytics không thu. | Policy gate/SDK initialization/consent state chưa đủ. | Xem hiệu lực của từng gate và version. |
| Người chơi B nhận choice của A. | Chung PlayerPrefs key/static singleton. | Profile isolation + logout reset. |
| Bản cập nhật cứ hỏi consent lại. | NoticeRevision tăng vô cớ hoặc profile load sai. | Version theo thay đổi nội dung có ý nghĩa, test migration. |
| `RequestDataDeletion` báo lỗi. | AnalyticsIntent chưa Denied hoặc SDK chưa sẵn sàng. | Kiểm đúng nhánh/version, order và retry. |
| Xóa Auth nhưng Cloud Save còn. | Chỉ gọi `DeleteAccountAsync`. | Backend orchestrator cho mọi service. |
| Offline delete request bị mất sau khi reset. | `DeleteAll` phá trạng thái retry của SDK. | Không xóa hết PlayerPrefs, dùng quy trình có receipt. |
| SDK dùng required-reason API bị App Store cảnh báo. | Privacy manifest/reasons chưa đúng. | Xcode archive report + SDK manifests. |
| Google Play Data safety không khớp. | Plugin mới thu thêm dữ liệu. | Inventory/network capture/store form diff. |
| Người chưa đủ tuổi vẫn nhận personalized Ads. | Eligibility/child mode/vendor config sai. | Test trusted policy evaluation và SDK-specific restrictions. |
| Decline Analytics làm gameplay không chạy. | Gộp gameplay essential với telemetry optional. | Tách service/mục đích và dependencies. |
| Diagnostics gửi dù toggle Denied. | Dữ liệu project-level essential hoặc không thuộc consent API đó. | Đọc Unity Diagnostics và cấu hình thật. |
| UI báo “Xóa thành công” ngay sau click. | Không kiểm processor completion. | Request ID, Pending/Completed, server receipts. |
| Admin key nằm trong Unity build. | Client gọi đặc quyền trực tiếp. | Di chuyển logic sang backend; rotate keys đã lộ. |
| Player A xuất được record B. | Backend chỉ tin `playerId` do client truyền. | AuthN/AuthZ và record ownership check. |
| Cửa hàng hiển thị “không thu dữ liệu” nhưng log có IP. | Bỏ sót gateway/SDK mặc định. | Data map đầy đủ, sửa disclosure. |
| Consent popup chỉ có “Đồng ý”. | UX không có đường từ chối rõ. | Thiết kế lại theo luật/policy áp dụng. |

**Trình tự debug:** inventory → cơ sở/mục đích → choice & eligibility → SDK startup/queue → network evidence → store form → backend request lifecycle. Đừng chỉnh màu Toggle để che một SDK đang gửi sai mục đích.

## 15. Bài tập tự kiểm tra

Các bài **độc lập**. Tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Bản đồ dữ liệu

Game dùng Authentication để đồng bộ save, Analytics đếm Level, Ads để hiển thị quảng cáo cá nhân hóa. Có thể coi tất cả là một mục đích “vận hành game” và lấy một consent không phân biệt không? Vì sao?

### Bài 2 — Cold start

Lần đầu cài app, người chơi chưa chạm màn consent nhưng SDK đã gửi một số event. Thiết kế cần sửa ở đâu, không chỉ trong Canvas?

### Bài 3 — Quy tắc gate

`choice=Granted`, `policyEligible=true`, hoạt động cần platform permission, `platformAuthorized=false`. `PrivacyRules.CanEnable` trả giá trị nào?

### Bài 4 — Revoked

Người chơi từng bật Analytics, nay chọn Revoked. Chỉ ngừng gọi event ở `OnLevelComplete` đã đủ chưa? Cần kiểm những nơi nào khác?

### Bài 5 — ATT

In-app consent Personalized Ads là Granted, iOS ATT Denied. Có được tracking/IDFA như ATT Authorized không? Nếu ATT được cấp, có tự miễn mọi yêu cầu đồng ý khác không?

### Bài 6 — SDK version

Project Unity 6.1/Analytics SDK 6.0 dùng code `EndUserConsent.SetConsentState` từ Unity 6.2. Vì sao sai? Chọn nhánh nào?

### Bài 7 — Account deletion

Game dùng Authentication, Cloud Save, Analytics và leaderboard. Người chơi yêu cầu xóa; Client chỉ gọi `DeleteAccountAsync`. Hệ đang thiếu gì?

### Bài 8 — Google Play

App Android có tạo tài khoản, đã có nút xóa trong app nhưng **không có web resource** để yêu cầu xóa. Đã đáp ứng Google Play account deletion requirement chưa?

### Bài 9 — Apple privacy manifest

Một bản update thêm ad SDK dùng required-reason API và thu dữ liệu thiết bị. Không cập nhật privacy manifest hoặc Privacy Nutrition Labels sẽ tạo hai nguy cơ gì?

### Bài 10 — Shared device

PlayerPrefs lưu `analytics=1` của người chơi A dưới một key chung. B đăng nhập trên máy đó và được dùng lựa chọn của A. Lỗi thiết kế là gì; sửa ra sao?

### Tự đối chiếu

1. **Bài 1:** Không. Chức năng tài khoản, phân tích hành vi và tracking Ads có mục đích/điều kiện khác nhau. Phải có data inventory, policy và lựa chọn phù hợp từng purpose.
2. **Bài 2:** Sửa **startup SDK config**, default deny, event queues và thời điểm initialize; đo outbound traffic từ app launch.
3. **Bài 3:** **false**: platform permission cần nhưng chưa được cấp.
4. **Bài 4:** Chưa. Kiểm auto-events từ SDK, queued uploads, background retries và API consent/vendor; cân nhắc quyền xóa dữ liệu cũ.
5. **Bài 5:** Không tracking thuộc ATT khi Denied. ATT Authorized cũng **không thay** cơ sở xử lý/consent khác theo luật hoặc vendor policy.
6. **Bài 6:** API phân nhánh theo version. Dùng `UnityServices.InitializeAsync` và `AnalyticsService.Instance.StartDataCollection/StopDataCollection` với SDK cũ tương thích.
7. **Bài 7:** Cần backend fan-out xóa Cloud Save, Analytics, leaderboard, dữ liệu khác; dùng Auth ID trong thời gian cleanup và xác nhận Completed theo processor.
8. **Bài 8:** **Chưa**. Google Play yêu cầu đường **trong app và trên web** theo policy với app tạo tài khoản.
9. **Bài 9:** Có thể bị từ chối vì **required-reason API/PrivacyInfo.xcprivacy** và khai App Store Privacy Details sai với SDK/data flows.
10. **Bài 10:** Thiếu profile isolation, session reset/identity check. Dùng profile-scoped choice, kiểm revision/eligibility/OS lại, audit server riêng khi cần.

## 16. Checklist bàn giao

- [ ] Đã kiểm kê **Unity code, UGS, native plug-ins, Ads, Analytics, Diagnostics, backend** và cả startup traffic.
- [ ] Mỗi dữ liệu có purpose, recipient, legal review, retention và data deletion owner.
- [ ] Không coi Player ID, IP hoặc pseudonymous ID là vô danh chỉ vì không chứa email.
- [ ] Optional purposes có Unasked/Granted/Denied/Revoked; default an toàn khi chưa chọn.
- [ ] Consent **không thay** region/age/OS/vendor eligibility; iOS ATT được xử lý riêng khi relevant.
- [ ] SDK được cấu hình trước collection; không có unapproved event từ `Awake`/queue/native SDK.
- [ ] Unity Analytics dùng API đúng **Editor + Analytics SDK version**.
- [ ] Ads/CMP, Analytics và Diagnostics có các cơ chế privacy riêng theo tài liệu.
- [ ] Settings có mục đích cụ thể, đường Từ chối/Rút lại và thông báo bản địa hóa.
- [ ] Lựa chọn được lưu theo **đúng profile** và policy revision; không lưu secret trong PlayerPrefs.
- [ ] Privacy Notice / Privacy Policy và điều kiện thu dữ liệu khớp network behavior thật.
- [ ] Apple: App Privacy Details, ATT, privacy manifest/required-reason APIs và account deletion.
- [ ] Google Play: Data safety, privacy policy, in-app + web account deletion khi áp dụng.
- [ ] Kiểm đặc biệt điều kiện trẻ em, parental controls và các SDK thu dữ liệu.
- [ ] Quy trình **export/delete** có authentication, authorization, request ID, retry và kết quả đã xác minh.
- [ ] Không tưởng một SDK's RequestDataDeletion xóa thay mọi UGS services và backend.
- [ ] Có network trace trên Player build cho lần chạy đầu, từ chối, rút quyền, thay account và offline.
- [ ] Có test **API failures, policy updates, age restrictions, ATT Denied** và queue restoration.
- [ ] Chỉ sử dụng admin/service account keys trong backend an toàn, không nhúng vào Unity Client.
- [ ] Rà chính sách/platform/SDK **tại ngày chuẩn bị release**, không giữ giả định từ ví dụ lab.

## 17. Tài liệu chính thức và tổng kết

### Unity

- [Developer Data — Manage user consent](https://docs.unity.com/en-us/cloud/developer-data/user-consent): `EndUserConsent` và consent signals; Diagnostics có cơ chế riêng.
- [Unity Analytics — Get started](https://docs.unity.com/en-us/analytics/get-started/get-started): nhánh Unity 6.2+/Analytics 6.1+ và SDK cũ.
- [Unity Analytics — Manage data privacy](https://docs.unity.com/en-us/analytics/privacy-and-consent/manage-data-privacy): data collection, revoke, deletion.
- [Unity Gaming Services — Get started](https://docs.unity.com/en-us/services/getting-started): `UnityServices.InitializeAsync` và dependencies.
- [Unity Authentication — Delete accounts](https://docs.unity.com/en-us/authentication/delete-accounts): `DeleteAccountAsync` chỉ xóa Authentication account.
- [Unity Cloud Save — Privacy overview](https://docs.unity.com/en-us/cloud-save/privacy-and-consent/overview): dữ liệu Cloud Save, access và deletion APIs.
- [Unity Multiplayer Services — Privacy overview](https://docs.unity.com/en-us/mps-sdk/privacy/privacy-overview-mps-sdk): các dịch vụ Lobby/Relay/Matchmaker phải xử lý riêng.

### Apple và Google Play

- [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/): ATT, App Privacy, privacy manifests.
- [Apple — App privacy details](https://developer.apple.com/app-store/app-privacy-details/): disclosures gồm SDK bên thứ ba.
- [Apple — Account deletion](https://developer.apple.com/help/app-review/guideline-reference/5-1-1-account-deletion/): App Store Review Guideline 5.1.1(v).
- [Apple — Required reason APIs](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api): `PrivacyInfo.xcprivacy` và lý do sử dụng API.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): privacy policy, user data disclosures.
- [Google Play — Account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111): trong app và web.
- [Google Play — Data safety form](https://support.google.com/googleplay/android-developer/answer/10787469): thu thập/chia sẻ và khai báo store.

**Ghi nhớ:** **Consent** là một lựa chọn theo **mục đích**, **platform permission** là điều kiện riêng của hệ điều hành/cửa hàng, còn **access/delete request** là quy trình quản lý **dữ liệu đã lưu trên nhiều dịch vụ**. Không được thay lớp nào bằng một Toggle đơn lẻ.

Trong **GAME_UNITY**, quy trình đáng tin là **kiểm kê → review mục đích/cơ sở → cài gate trước SDK collection → nhận lựa chọn rõ ràng → kiểm network traffic trên thiết bị → xây workflow export/delete có server receipts → rà đúng App Store, Google Play và phiên bản Unity SDK**. Một hệ quyền riêng tư chỉ thực sự hữu ích khi **lựa chọn thay đổi hành vi thu thập** và **yêu cầu người chơi được xử lý tới từng nhà cung cấp liên quan**, không chỉ khi màn Settings có nút “Đã đồng ý”.
