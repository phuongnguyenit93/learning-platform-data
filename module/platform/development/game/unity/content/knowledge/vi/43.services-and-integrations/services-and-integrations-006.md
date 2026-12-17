# Thiết kế remote configuration và cập nhật tham số có kiểm soát

## Mục tiêu học tập

Một game Unity đã phát hành cần giảm nhịp xuất hiện quái trong một sự kiện cuối tuần mà không muốn đẩy bản cập nhật mới qua cửa hàng. Nhóm LiveOps thay `spawnInterval` từ 4 giây xuống 2,5 giây. Nếu mọi `MonoBehaviour` tự đọc giá trị cloud ngay trong `Update()`, một wave có thể xuất hiện với **tốc độ cũ nhưng HP mới**; một client mất mạng vẫn dùng cache cũ; một giá trị nhập nhầm bằng 0 có thể tạo vòng spawn vô hạn và gây giật game.

**Remote configuration** giải quyết việc **gửi tham số và feature flags từ xa**; nhưng để cập nhật an toàn, game còn cần **hợp đồng cấu hình, mặc định cục bộ, validation, thời điểm áp dụng, phân vùng môi trường, giám sát và quy trình rollback**. SDK không tự đảm bảo tất cả những điều đó.

Bài thuộc chương **Dịch vụ và tích hợp** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject/prefab, viết C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Phân biệt **remote config**, **feature flag**, **Game Override/rollout**, **A/B assignment**, **cập nhật nội dung asset** và **server-authoritative gameplay**.
2. Thiết kế key, type, default, range, schema version và **quy tắc tương thích** trước khi tạo setting trên Dashboard.
3. Thiết lập Unity Gaming Services/Remote Config, môi trường dev–staging–production và các attributes theo mục đích.
4. Dùng `UnityServices.InitializeAsync()`, `AuthenticationService` và `RemoteConfigService.Instance.FetchConfigsAsync()` để nhận dữ liệu bất đồng bộ.
5. Đọc `ConfigOrigin.Default/Cached/Remote` và xử lý khi offline hoặc chưa có config.
6. Tạo **typed snapshot không thay đổi giữa chừng**, validate giá trị trước khi chuyển vào cấu hình đang dùng.
7. Áp các thay đổi tại **checkpoint hợp lệ**, ví dụ giữa hai wave thay vì giữa một lần combat.
8. Lập kế hoạch rollout theo nhóm, quan sát lỗi/frame time, rollback và giới hạn quyền LiveOps.
9. Kiểm thử dữ liệu sai, bản cache cũ, client sửa cấu hình, server authority và thiết bị đích.

> **Nguyên tắc:** dữ liệu từ remote là **đầu vào không được tin tuyệt đối**. Gameplay luôn có mặc định an toàn, kiểm tra giá trị, một phiên bản cấu hình nhất quán và quyền quyết định rõ ràng. Remote Config trên client **không phải công cụ bảo vệ bí mật hoặc chống gian lận**.

---

## 1. Những thứ remote configuration nên và không nên quyết định

| Nhu cầu | Có phù hợp Remote Config? | Chính sách bắt buộc |
| --- | --- | --- |
| Bật banner sự kiện hoặc hiệu ứng trang trí | **Có.** | UI có fallback khi chưa tải, không để tràn màn hình. |
| Giảm/nhân HP quái ở wave kế tiếp của game offline | **Có**, nếu luật cho phép. | Range validation và áp ở ranh giới wave. |
| Điều chỉnh chu kỳ spawn để cân bằng PvE | **Có**, nếu giới hạn và profile. | Không cho 0/NaN; giữ cấu hình ổn định trong wave. |
| Bật chức năng thử nghiệm cho 5% người chơi | **Có**, bằng Game Overrides/rollout. | Theo dõi assignment, tính tương thích và khả năng tắt. |
| Chỉnh text động của thông báo ngắn | **Có thể**, nhưng kiểm định dạng/bản địa hóa. | Không thay thế toàn bộ hệ Localization và kiểm soát nội dung. |
| Tải prefab, texture, âm thanh **chưa có trong bản build** | **Không chỉ bằng Remote Config.** | Cần Addressables/asset delivery và khả năng tương thích client. |
| Cấp vật phẩm premium, tính tiền thật, quyền mua | **Không được tin client config.** | Backend/server phải kiểm entitlement, giá và transaction. |
| Quyết định damage/HP trong PvP có server authority | **Không lấy bản client làm nguồn cuối.** | Server chọn và phát **cùng một revision** cho trận. |
| Giữ API secret/admin key | **Không.** | Không gửi bí mật tới SDK client; giữ trên dịch vụ server. |
| Thay đổi quy tắc save/schema không tương thích | **Không áp bằng một bool từ xa.** | Cần migration hoặc bản build có hỗ trợ mới. |

**Ba khái niệm khác nhau:**

- **Remote Config:** trả bộ key/value cho client hoặc hệ tích hợp; bản đã phát hành có thể lấy giá trị mới qua lần fetch tiếp theo.
- **Feature flag / kill switch:** một trường hợp sử dụng của config; dùng để bật/tắt hành vi **đã có sẵn trong mã**, không sửa code binary.
- **Remote content delivery:** tải asset mới; cần pipeline version, dependencies, cache và bộ nhớ riêng.

Nếu code game **chưa có** tính năng Bonus Wave, setting `feature.bonus_wave_enabled=true` không tự tạo hệ thống Bonus Wave. Nếu chương trình chưa hỗ trợ kiểu JSON mới, thay config server không thể khiến client cũ tự hiểu schema mới.

## 2. Luồng dữ liệu có cổng kiểm soát

~~~mermaid
flowchart TD
    A["Build Unity có local defaults"] --> B["Khởi tạo Unity Services & Auth"]
    B --> C["Fetch Remote Config bất đồng bộ"]
    C --> D{"Origin?"}
    D -- "Default / không tải được" --> E["Giữ local defaults"]
    D -- "Cached / Remote" --> F["Đọc typed keys + schema"]
    F --> G{"Validation PASS?"}
    G -- Không --> H["Reject; giữ cấu hình đã áp"]
    G -- Có --> I["Pending immutable snapshot"]
    I --> J{"Đến checkpoint an toàn?"}
    J -- Chưa --> K["Tiếp tục wave với Active cũ"]
    J -- Rồi --> L["Apply nguyên snapshot"]
    L --> M["Gameplay dùng Active trong wave mới"]
    L --> N["Ghi revision/origin, đo KPI"]
    N --> O["LiveOps quyết định giữ/rollback"]
~~~

**Không nối trực tiếp:** `RemoteConfigService.Instance.appConfig.GetFloat(...)` vào 20 systems bất kỳ. Các systems có thể đọc **khác thời điểm** (hoặc khác batch fetch) và vô tình sử dụng một bộ tham số không đồng nhất.

Thay vào đó, chia trách nhiệm:

1. **Config transport:** SDK tải và báo trạng thái, không tự quyết luật.
2. **Schema/validation:** dịch key/value thành một `GameTuning` có type/range rõ.
3. **Staging:** lưu snapshot hợp lệ dưới dạng `Pending`.
4. **Apply policy:** gameplay owner quyết định khi nào `Pending` thành `Active`.
5. **Consumers:** wave spawner, UI, VFX đọc **Active** hoặc snapshot chụp ở đầu vòng.
6. **Observability:** ghi revision/nguồn/môi trường và đo game có ổn định không.

Trong game multiplayer, **server là gameplay authority**: server chốt bộ config cho trận và đồng bộ kết quả/tick cần thiết, không lấy từng client assignment làm luật combat.

## 3. Thiết kế hợp đồng config trước khi tạo key

Ví dụ một game **2D Arena PvE** có wave quái, với 5 setting:

| Key trên Dashboard | Type | Default trong build | Giá trị thử | Quy tắc |
| --- | --- | ---: | ---: | --- |
| `tuning.schema_version` | int | 1 | 1 | Phải bằng schema mà build hỗ trợ. |
| `tuning.revision` | int | 0 | 104 | Số nhận diện để debug/so sánh; không tự quyết tính mới-cũ. |
| `combat.enemy_hp_multiplier` | float | 1,0 | 1,15 | Từ **0,75 đến 1,50**, hữu hạn. |
| `combat.wave_interval_seconds` | float | 4,0 s | 3,0 s | Từ **1,0 đến 8,0 s**, hữu hạn. |
| `feature.bonus_wave_enabled` | bool | false | true | Chỉ bật nếu build và game mode hỗ trợ. |

Những giá trị **min/max và cross-field rules** là **chính sách giả định của game trong bài**, không phải giới hạn cố định của Unity Remote Config.

### Quy tắc cho khóa và phiên bản

- Key có **namespace rõ**: `combat.*`, `feature.*`, `ui.*`, `tuning.*`.
- Ghi đúng type ngay từ đầu. `1` dạng int và `1.0` dạng float không nên hoán đổi tùy ý khi code dùng `GetInt`/`GetFloat`.
- Đặt **mặc định trong binary**. Cloud không nhất thiết hoạt động ở lần khởi động đầu.
- Thêm **schema version**; nếu build chỉ hiểu schema 1 thì **từ chối schema 2**, không đoán ý key.
- Số `revision` dùng theo dõi bản cấu hình/đợt triển khai; một **rollback** cố ý có thể đưa giá trị cũ trở lại, nên **không tự từ chối chỉ vì số revision thấp**.
- Giá trị liên quan phải được validate **cùng một snapshot**: nếu spawn interval rất thấp đồng thời HP quá cao, nguy cơ game không chơi được dù từng giá trị riêng lẻ nằm trong range.
- Có trường mô tả **owner, unit, min/max, checkpoint áp dụng và rủi ro** trong tài liệu vận hành. Không lưu thông số không có đơn vị: `spawnInterval=3` là giây hay frame?

### Ví dụ lỗi có thể xảy ra

| Sai sót | Nguy cơ | Xử lý |
| --- | --- | --- |
| `combat.wave_interval_seconds=0` | Spawn liên tục, CPU spike hoặc loop vô hạn. | Reject snapshot, giữ Active. |
| `combat.enemy_hp_multiplier=-5` | HP âm/bất khả thi. | Reject snapshot. |
| Nhầm float `0,5` thành 50 | Game mất cân bằng nghiêm trọng. | Range validation + staging preview. |
| Bảng chỉ có `feature.bonus_wave_enabled`, thiếu schema | Không biết tính tương thích. | Reject bảng thiếu required keys. |
| Đổi schema trong lúc trận đang chạy | Hai nhóm logic dùng giá trị khác nhau. | Chỉ áp tại checkpoint hoặc trận kế tiếp. |
| Dùng key mới client cũ chưa biết | Client bỏ qua hoặc fallback khác nhau. | Versioned rules/build segmentation. |
| Một người chỉnh production mà không review | Triển khai nhầm tới toàn bộ người chơi. | RBAC, approvals, audit và rollout nhỏ. |

## 4. Environments, Game Overrides và rollout

Unity Remote Config dùng **environments** và **Game Overrides** để trả cấu hình khác nhau cho nhóm người dùng. Có thể thiết lập trong **Unity Dashboard**, Remote Config window hoặc workflow Deployment/API được ủy quyền.

### 4.1. Tách môi trường

| Environment | Mục đích | Quy tắc |
| --- | --- | --- |
| **development** | Kỹ sư thử key mới, payload sai và test offline. | Không dùng người chơi production làm đối tượng. |
| **staging** | QA mô phỏng build candidate, phiên bản và thiết bị. | Kiểm schema, override priority, rollback, cache. |
| **production** | Cấu hình đang phục vụ người chơi thật. | Chỉ publish có review, rollout theo cohort, monitor. |

**Không chỉ đặt tên khác nhau ở code rồi cho cả ba build trỏ tới cùng environment.** Kiểm chính xác Unity Project ID, environment được chọn, quyền truy cập người sửa và điều kiện override.

Trong UGS, environment có thể được đặt qua **Unity Services InitializationOptions** hoặc `RemoteConfigService.Instance.SetEnvironmentID(...)` theo phiên bản SDK/configuration. Tài liệu Unity hướng dẫn nhiều cách; chọn **một chủ thể cấu hình môi trường**, tránh một script dùng “staging” trong khi script khác gọi SetEnvironmentID “production”.

**Môi trường trong client không phải ranh giới bảo mật tuyệt đối:** client có thể bị sửa, nên backend có giá trị bảo vệ phải tự xác thực và giữ quy tắc riêng.

### 4.2. Phân nhóm với Game Overrides

Có thể tạo override dựa trên **app version**, platform, nhóm người dùng, thời gian, game mode hoặc attributes hợp lệ, và áp dụng rollout theo tỷ lệ. Ví dụ:

~~~text
Default Settings (all players):
  hpMultiplier = 1.0
  waveIntervalSeconds = 4.0
  bonusWaveEnabled = false

Override "candidate_wave_tuning":
  Condition: build version nằm trong tập tương thích
  Rollout:   5% audience mục tiêu
  Values:    hpMultiplier = 1.15
             waveIntervalSeconds = 3.0
             bonusWaveEnabled = true
~~~

**5% là đối tượng được chọn theo quy tắc service**, không phải “cứ 20 request thì đúng một request” và không nên tự dùng random mỗi frame để chọn treatment. Cần xác minh cách **assignment/cohort stability** hoạt động trong SDK/thiết lập đang dùng.

### 4.3. Mức rollout tham khảo

~~~text
Internal QA → staging → 1% → 5% → 25% → 100%
                  ↘ rollback / disable override khi KPI xấu
~~~

Đây là **đề xuất quy trình**, không phải tốc độ rollout do Unity bắt buộc. Trước mỗi bước phải có số liệu đủ tin cậy, ngưỡng dừng và người phê duyệt. Nếu cơ sở người chơi nhỏ, rollout 1% có thể không đủ mẫu để phát hiện lỗi hiếm.

Nguồn: [Remote Config — Game Overrides and Settings](https://docs.unity.com/en-us/remote-config/game-overrides-and-settings), [Environments](https://docs.unity.com/en-us/remote-config/how-does-remote-config-work).

## 5. Chuẩn bị SDK Unity Gaming Services

### Cài đặt tối thiểu

1. Liên kết Unity project với **Unity Gaming Services Project ID** đúng organization.
2. Cài `com.unity.remote-config` từ **Package Manager**; sử dụng phiên bản tương thích với Editor, ví dụ nhánh **4.x** trên Unity 6 theo package registry.
3. Kiểm phụ thuộc **Unity Services Core**, **Authentication** và assembly references nếu dùng asmdef.
4. Trong Dashboard/Remote Config, tạo đủ 5 keys với type như bảng; **trước tiên dùng environment development**.
5. Cấu hình environment mặc định/test theo workflow đã chọn và ghi lại trong build metadata.
6. Tạo scene `SCN_ConfigurationLab`, GameObject `RemoteTuningService` với script service của bài.
7. Có local defaults cho mọi key. Tắt mạng lần đầu vẫn phải mở được game.

### Khởi tạo phải có kiểm soát

Unity hướng dẫn gọi:

~~~csharp
await UnityServices.InitializeAsync();

if (!AuthenticationService.Instance.IsSignedIn)
{
    await AuthenticationService.Instance.SignInAnonymouslyAsync();
}

// Sau khi init/auth mới fetch remote config:
await RemoteConfigService.Instance.FetchConfigsAsync(
    new UserAttributes(),
    new AppAttributes());
~~~

Đây là **snippet** nằm trong một `async Task`/lifecycle có `try/catch`, không phải script chạy độc lập. `SignInAnonymouslyAsync` tạo identity Unity Authentication để dùng service trong ví dụ; app production có đăng nhập khác cần dùng policy Auth tương ứng. **Không dùng anonymous player ID như bằng chứng quyền mua hàng**.

Gói Remote Config có thể thay đổi release theo bản Unity. Đoạn mã phía dưới dùng API `Unity.Services.RemoteConfig` và `Unity.Services.Authentication` giống tài liệu chính thức; khi dự án pin một version khác, hãy xác minh overload `FetchConfigsAsync`/typed getter trong SDK cài thực tế.

Nguồn: [Code integration — Unity Remote Config](https://docs.unity.com/en-us/remote-config/code-integration), [SDK API reference](https://docs.unity.com/en-us/remote-config/sdk-api), [Configuring your project](https://docs.unity.com/en-us/remote-config/configuring-your-project).

## 6. C# mẫu 1: typed snapshot có validation

Tạo `WaveTuning.cs`. Đây là **data model thuần C#**, không có network, UGS hoặc MonoBehaviour. Nó đại diện cho **một bộ tham số nhất quán** được phép áp cho một wave.

~~~csharp
using System;

public readonly struct WaveTuning
{
    public readonly int SchemaVersion;
    public readonly int Revision;
    public readonly float EnemyHpMultiplier;
    public readonly float WaveIntervalSeconds;
    public readonly bool BonusWaveEnabled;

    public WaveTuning(
        int schemaVersion,
        int revision,
        float enemyHpMultiplier,
        float waveIntervalSeconds,
        bool bonusWaveEnabled)
    {
        SchemaVersion = schemaVersion;
        Revision = revision;
        EnemyHpMultiplier = enemyHpMultiplier;
        WaveIntervalSeconds = waveIntervalSeconds;
        BonusWaveEnabled = bonusWaveEnabled;
    }

    public static WaveTuning LocalDefaults =>
        new WaveTuning(1, 0, 1f, 4f, false);

    public bool IsValid()
    {
        if (SchemaVersion != 1 ||
            Revision < 0 ||
            float.IsNaN(EnemyHpMultiplier) ||
            float.IsInfinity(EnemyHpMultiplier) ||
            float.IsNaN(WaveIntervalSeconds) ||
            float.IsInfinity(WaveIntervalSeconds))
            return false;

        if (EnemyHpMultiplier < 0.75f ||
            EnemyHpMultiplier > 1.50f)
            return false;

        if (WaveIntervalSeconds < 1f ||
            WaveIntervalSeconds > 8f)
            return false;

        // Cross-field policy riêng của game mẫu:
        // wave rất nhanh + HP quá cao không được áp.
        if (WaveIntervalSeconds < 2f &&
            EnemyHpMultiplier > 1.35f)
            return false;

        return true;
    }
}
~~~

### Vì sao không chỉ dùng Mathf.Clamp?

Giả sử người vận hành nhập nhầm **100 giây** thay vì **1,00 giây**. Nếu âm thầm clamp thành 8 giây, lỗi triển khai có thể bị che, người vận hành tưởng setting 100 đã được áp. Cách **reject toàn bộ snapshot** và báo revision/reason giúp phát hiện sai và rollback sớm.

Có thể chọn clamp cho **tham số trang trí** ít rủi ro, nhưng các tham số có quan hệ gameplay thường nên được validate như một bộ; lựa chọn phải được thống nhất và test trước.

### Vì sao readonly struct?

- `WaveTuning` chứa giá trị typed, không bị thay một field trong lúc consumer khác đang đọc.
- Có `LocalDefaults` rõ ràng; không cần mạng để chạy.
- Một lần commit đổi **toàn bộ snapshot** tại checkpoint, thay vì cập nhật mỗi `MonoBehaviour` riêng.
- Một game lớn có thể chuyển nó thành immutable class/config object; **readonly không có nghĩa tự động thread-safe** với mọi hệ thống job. Khi truyền từ main sang Jobs/Burst cần tuân thủ quyền sở hữu/job dependencies.

## 7. C# mẫu 2: tải remote, kiểm và đặt Pending

Tạo `RemoteWaveTuningService.cs` trên một GameObject ở bootstrap scene. GameObject sống qua scene nhờ `DontDestroyOnLoad`; **chỉ có một instance** làm chủ kết quả Remote Config cho gameplay mẫu.

~~~csharp
using System;
using System.Threading.Tasks;
using UnityEngine;
using Unity.Services.Authentication;
using Unity.Services.Core;
using Unity.Services.RemoteConfig;

public sealed class RemoteWaveTuningService : MonoBehaviour
{
    public struct UserAttributes
    {
        // Demo không cần custom user data.
    }

    public struct AppAttributes
    {
        public string appVersion;
    }

    public static RemoteWaveTuningService Instance
    {
        get;
        private set;
    }

    public WaveTuning Active { get; private set; } =
        WaveTuning.LocalDefaults;

    public WaveTuning? Pending { get; private set; }

    public ConfigOrigin LastOrigin { get; private set; } =
        ConfigOrigin.Default;

    public event Action<WaveTuning> Applied;

    private bool subscribed;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);

        // Chưa biết kết nối/cloud, game đã có giá trị tốt.
        Active = WaveTuning.LocalDefaults;
    }

    private async void Start()
    {
        if (Instance != this)
            return;

        await InitializeAndFetchAsync();
    }

    private async Task InitializeAndFetchAsync()
    {
        try
        {
            await UnityServices.InitializeAsync();

            // Tránh tiếp tục giữ/cập nhật MonoBehaviour
            // đã Destroy khi await hoàn thành muộn.
            if (this == null || Instance != this)
                return;

            if (!AuthenticationService.Instance.IsSignedIn)
            {
                await AuthenticationService.Instance
                    .SignInAnonymouslyAsync();
            }

            if (this == null || Instance != this)
                return;

            RemoteConfigService.Instance.FetchCompleted +=
                OnFetchCompleted;

            subscribed = true;

            // Không đòi lấy được config trước khi gameplay
            // bắt đầu; local defaults đã tồn tại.
            await RemoteConfigService.Instance
                .FetchConfigsAsync(
                    new UserAttributes(),
                    new AppAttributes
                    {
                        appVersion = Application.version
                    });
        }
        catch (Exception exception)
        {
            // Không để lỗi network/auth làm sập gameplay.
            // Chỉ log loại lỗi, không log token hoặc PII.
            if (this != null && Instance == this)
                Debug.LogWarning(
                    "Remote Config unavailable: " +
                    exception.GetType().Name);
        }
    }

    private void OnFetchCompleted(ConfigResponse response)
    {
        if (this == null || Instance != this)
            return;

        LastOrigin = response.requestOrigin;

        if (response.requestOrigin == ConfigOrigin.Default)
        {
            // Chưa có remote/cached config hợp lệ.
            // Chơi bằng Active mặc định hoặc đã áp trước.
            return;
        }

        var remote = RemoteConfigService.Instance.appConfig;

        // 5 key bắt buộc: không vô tình áp bản JSON
        // thiếu một nửa hoặc sai version/schema.
        if (!remote.HasKey("tuning.schema_version") ||
            !remote.HasKey("tuning.revision") ||
            !remote.HasKey("combat.enemy_hp_multiplier") ||
            !remote.HasKey("combat.wave_interval_seconds") ||
            !remote.HasKey("feature.bonus_wave_enabled"))
        {
            Debug.LogWarning(
                "Remote Config missing required tuning keys.");
            return;
        }

        WaveTuning candidate = new WaveTuning(
            remote.GetInt("tuning.schema_version", 1),
            remote.GetInt("tuning.revision", 0),
            remote.GetFloat(
                "combat.enemy_hp_multiplier", 1f),
            remote.GetFloat(
                "combat.wave_interval_seconds", 4f),

            // Quy tắc demo: cờ sự kiện chỉ được bật
            // khi có config Remote mới trong phiên.
            // Cache có thể đã quá hạn sau khi offline.
            response.requestOrigin == ConfigOrigin.Remote &&
            remote.GetBool("feature.bonus_wave_enabled", false));

        if (!candidate.IsValid())
        {
            Debug.LogWarning(
                "Rejected Remote Config revision=" +
                candidate.Revision);
            return;
        }

        // CHƯA sửa Active hoặc Wave đang chạy.
        Pending = candidate;
    }

    // Game chỉ gọi tại checkpoint giữa hai wave.
    public bool ApplyPendingAtWaveBoundary()
    {
        if (!Pending.HasValue)
            return false;

        WaveTuning approved = Pending.Value;
        Pending = null;

        Active = approved;
        Applied?.Invoke(Active);
        return true;
    }

    private void OnDestroy()
    {
        if (subscribed)
        {
            RemoteConfigService.Instance.FetchCompleted -=
                OnFetchCompleted;
            subscribed = false;
        }

        if (Instance == this)
            Instance = null;
    }
}
~~~

### Phân tích mã

**1. Khởi động không phụ thuộc mạng.** `Active` luôn bắt đầu bằng `LocalDefaults`. `InitializeAndFetchAsync` chỉ giúp cung cấp một ứng viên mới. Nếu không có kết nối, đăng nhập Unity Services thất bại hoặc fetch không hoàn thành, game vẫn có thể chạy với giá trị cục bộ.

**2. Đọc config kiểu rõ ràng.** `GetInt/GetFloat/GetBool` nhận default làm đối số; code cũng yêu cầu **đủ 5 key**. SDK không thay việc kiểm kiểu/range/logic xuyên nhiều key của dự án. Nếu Dashboard cấu hình sai type nhưng SDK trả fallback, **QA schema/contract vẫn phải bắt lỗi**, không coi mọi trường hợp tự động được nhận diện.

**3. Không áp trực tiếp trong callback mạng.** `OnFetchCompleted` chỉ tạo `Pending`. Wave cũ tiếp tục với snapshot cũ. Khi wave controller xác nhận checkpoint, nó gọi `ApplyPendingAtWaveBoundary`.

**4. Cờ sự kiện khi cache cũ.** Ví dụ chủ động đặt `BonusWaveEnabled=false` nếu response đến từ `Cached`. Đây là **policy an toàn của game mẫu** để tránh sự kiện giới hạn thời gian tồn tại offline; Unity không bắt buộc policy này. Với sự kiện có thưởng/giá trị giao dịch, **backend cần là nguồn quyết định**, không chỉ dựa vào origin.

**5. Vòng đời async.** `Start()` là `async void` vì Unity lifecycle method; phần thực hiện thật nằm trong `Task` có `try/catch`. Code kiểm object đã bị Destroy trước khi subscribe. `OnDestroy` hủy listener. Một production service cần thêm **retry/backoff/cancellation/token/timeout theo SDK** nếu liên tục fetch, và phải tránh nhiều request đồng thời.

**6. Phạm vi ví dụ.** Code giả định các callbacks được xử lý trong vòng đời Unity main thread theo SDK. Nếu tích hợp thêm thread/background task của riêng nhóm, **đưa kết quả về main thread** trước khi cập nhật state của MonoBehaviour và GameObject; không đọc/ghi UnityEngine Object tùy ý trong worker.

**7. Không lưu environment secrets trong client.** Code mẫu không gọi `SetEnvironmentID`. Chọn development/staging/production bằng thiết lập dịch vụ đúng và xác minh build đang trỏ đến nơi nào; không copy admin token vào GameObject/Inspector.

**8. Fetch nhiều lần.** SDK có `FetchConfigsAsync`, nhưng ví dụ trên **chỉ fetch một lần sau initialization**. Nếu muốn reload thủ công/định kỳ, cần thiết kế rõ vòng đời và kiểm trạng thái đang fetch, policy cache age và checkpoint áp dụng; **không fetch trong `Update()`**.

**9. Không tự coi cache là dữ liệu mới.** `ConfigOrigin.Cached` là kết quả cached từ lần trước, có thể stale. Ví dụ cho phép dùng **HP/interval** cache nếu hợp lệ; event flag chỉ bật khi origin Remote.

Nguồn API: [Code integration](https://docs.unity.com/en-us/remote-config/code-integration), [SDK API](https://docs.unity.com/en-us/remote-config/sdk-api).

## 8. C# mẫu 3: WaveController áp đúng một snapshot ở checkpoint

Để thấy khác biệt giữa **Pending** và **Active**, tạo một controller demo chỉ phát tín hiệu bắt đầu wave mới. Hệ spawn/AI thực sẽ nhận `WaveTuning` từ controller, không hỏi Remote Config trực tiếp. 

Tạo `DemoWaveController.cs`:

~~~csharp
using UnityEngine;

public sealed class DemoWaveController : MonoBehaviour
{
    [SerializeField, Min(1)]
    private int enemiesPerWave = 8;

    [SerializeField, Min(1)]
    private int baseEnemyHp = 100;

    private WaveTuning currentWave;
    private int waveIndex;

    private void Start()
    {
        // Đây là một lần chuyển sang wave đầu tiên.
        BeginNextWave();
    }

    public void BeginNextWave()
    {
        RemoteWaveTuningService service =
            RemoteWaveTuningService.Instance;

        // Chỉ đổi Active tại ranh giới wave,
        // KHÔNG sửa HP quái đang tồn tại giữa wave.
        if (service != null)
            service.ApplyPendingAtWaveBoundary();

        // Chụp snapshot để toàn bộ logic wave mới
        // dùng CÙNG revision và tham số.
        currentWave = service != null
            ? service.Active
            : WaveTuning.LocalDefaults;

        waveIndex++;

        int enemyHp = Mathf.RoundToInt(
            baseEnemyHp *
            currentWave.EnemyHpMultiplier);

        float interval =
            currentWave.WaveIntervalSeconds;

        // Giao các giá trị này cho wave/spawn system
        // thực của game; demo chỉ báo thông số.
        Debug.Log(
            "Wave=" + waveIndex +
            ", enemies=" + enemiesPerWave +
            ", hp=" + enemyHp +
            ", intervalSeconds=" + interval +
            ", bonus=" + currentWave.BonusWaveEnabled +
            ", revision=" + currentWave.Revision);
    }
}
~~~

**Không đặt `BeginNextWave()` ở `Update()`**: nó được gọi **một lần khi có sự kiện chuyển wave hợp lệ**, sau khi xử lý wave trước. Script chỉ là controller báo tham số; chưa có wave timer, spawn prefab, object pooling hay enemy combat logic.

**Giữ snapshot đến hết wave:** nếu Enemy Prefab/AI cần tốc độ spawn hoặc HP, controller cấp `currentWave` hoặc giá trị dẫn xuất cho hệ owner. Mỗi enemy có thể lưu HP được tạo **tại lúc spawn**, không đọc `RemoteConfigService.Instance.appConfig` mỗi lần bị đánh.

Nếu sản phẩm cho phép một số setting **cập nhật tức thời** (ví dụ banner trang trí), hãy tạo **policy riêng per-key**. Không áp toàn bộ bộ combat tuning theo cùng logic nóng chỉ vì một flag UI có thể đổi ngay.

### Quy tắc cập nhật theo loại tham số

| Loại tham số | Thời điểm áp dụng hợp lý |
| --- | --- |
| Nội dung banner không ảnh hưởng gameplay | Sau khi UI binding sẵn sàng; rollback hiển thị nếu lỗi. |
| Volume/music cosmetic | Có thể chuyển mềm theo thời gian nếu player settings không bị override vô cớ. |
| Spawn interval, Enemy HP | Đầu wave / round / level mới. |
| Difficulty curve, loot table offline | Đầu run mới để không đổi luật giữa lần chơi. |
| Matchmaking/ranked rule | Server chốt lúc tạo match, giữ revision tới khi match kết thúc. |
| Shop price, premium entitlement | Backend authoritative, giao dịch có snapshot/quote riêng. |
| Save schema/prefab variant chưa có trong build | Yêu cầu build/content version tương thích; không bật bằng remote flag đơn lẻ. |

## 9. Default, Cached, Remote và thời gian tải

Unity cung cấp `ConfigOrigin` để phân biệt nguồn dữ liệu khi SDK có kết quả fetch:

| Origin | Nghĩa trong SDK | Điều game nên làm |
| --- | --- | --- |
| **Default** | Chưa có settings mới hay cache phù hợp trong phiên. | Giữ local defaults hoặc Active cũ, không crash. |
| **Cached** | SDK dùng giá trị đã lưu từ phiên trước. | Xét stale/expiry policy và validation trước khi stage. |
| **Remote** | Dữ liệu mới từ dịch vụ đã được nhận. | Validate và stage; không apply giữa combat. |

**Remote Config không phải push channel đảm bảo “nhấn Save trên Dashboard là mọi client đổi ngay”.** Các máy lấy cấu hình theo session/fetch. Tài liệu Unity mô tả làm mới khi mở app hoặc trở lại sau một thời gian chạy nền, nhưng một game đã online nhiều giờ **không nên giả định có hot-update tự động theo từng giây**.

Nếu cần kill switch phản ứng nhanh, thiết kế **cơ chế fetch khi resume/đầu round/đúng cadence**, và với tính năng có rủi ro lớn hãy có **server-side enforcement**. Thậm chí khi Dashboard rollback, client mất mạng có thể vẫn đọc cache cũ cho đến khi kết nối và fetch lại.

### Ngoại tuyến không phải lỗi gameplay

~~~text
Lần chạy 1: chưa có cache, offline
    → LocalDefaults: hp×1,00 / 4,0 s / bonus=false.

Lần chạy 2: trước đó đã fetch hp×1,15 / 3,0 s,
             hiện offline và có cached config
    → Validate cache → Pending, bonus=false trong policy demo.
    → Áp ở đầu wave kế tiếp, không giữa wave.

Lần chạy 3: mạng trở lại, remote hp×1,10 / 3,5 s
    → Fetch → Validate → Pending.
    → Áp ở checkpoint tiếp theo.
~~~

Ở một số nền tảng, cơ chế cache trên đĩa bị giới hạn/khác vì quyền hệ thống file. Không giả định cache luôn tồn tại trên mọi console/platform; **defaults là đường cứu hộ bắt buộc**. Xem [Unity Remote Config caching mechanism](https://docs.unity.com/en-us/remote-config/caching-mechanism).

**Lưu ý về Auth và offline trong code mẫu:** nếu `SignInAnonymouslyAsync()` thất bại **trước khi** chương trình gọi `FetchConfigsAsync()`, callback Cached có thể không đến dù thiết bị từng có dữ liệu cache. Trường hợp đó, ví dụ này **giữ LocalDefaults/Active**, không cố đọc file cache thủ công. Chỉ xem cached candidate là đã sẵn sàng khi SDK thực sự trả `ConfigOrigin.Cached`; kiểm hành vi Auth/SDK trên platform cụ thể.

## 10. Cấu hình client không phải security boundary

Remote Config client là dữ liệu mà tiến trình game có thể đọc; **máy do người chơi kiểm soát có thể bị sửa hoặc giả mạo**. Vì vậy:

- Không lưu **API secret, signing key, private endpoints/admin tokens** trong remote config gửi tới client.
- Không coi `feature_premium_unlocked=true` trên client là bằng chứng người chơi đã mua.
- Không dùng `coins_per_kill` của client để quyết định thưởng kinh tế online.
- Không tin các **userAttributes/appAttributes do client tự cung cấp** để xác nhận quyền truy cập trả phí, tuổi hoặc thông tin có giá trị bảo mật.
- Với multiplayer authoritative, server chốt `tuningRevision` cho match và truyền state/tác động, không để mỗi client dùng HP/damage riêng để xác nhận hit.
- Với sự kiện giới hạn thời gian, server kiểm **thời điểm và eligibility**, không chỉ `DateTime.Now` hoặc flag cached trên máy người chơi.
- Analytics/cohort thuộc dữ liệu quan sát, không thay authentication/authorization. Hạn chế gửi PII trong attributes, xem chính sách consent và privacy.

### Một ví dụ sai

~~~csharp
// SAI: client tự quyết premium reward.
if (RemoteConfigService.Instance.appConfig
    .GetBool("unlock_premium", false))
{
    AddPremiumCurrency(500);
}
~~~

**Đúng hướng:** Remote Config có thể bật **nút giới thiệu gói premium**; backend kiểm giao dịch và entitlement, rồi server cấp reward sau khi xác minh. Cấu hình được hiển thị trên client **không được dùng làm chứng cứ thanh toán**.

## 11. Phát hành có kiểm soát, rollback và kill switch

### 11.1. Một vòng phát hành đề xuất

| Giai đoạn | Việc cần làm | Quy tắc thoát |
| --- | --- | --- |
| **Soạn** | Owner đề xuất key/value, lý do, đơn vị, schema và mục tiêu. | Peer review; không có bí mật trong config. |
| **Dev test** | Dữ liệu đúng/sai type, offline/no cache, rollback; kiểm exceptions. | Unit validation tests PASS. |
| **Staging** | Test build candidate trên PC/mobile với đúng environment. | Đúng apply checkpoint, không có state nửa cũ nửa mới. |
| **1% rollout** | Tập nhỏ đủ theo dõi, log origin/revision. | Không vượt ngưỡng crash/hitch/error. |
| **5% → 25%** | So KPI treatment với control; kiểm phân đoạn. | Có bằng chứng cải thiện hoặc không giảm chất lượng. |
| **100%** | Triển khai rộng khi qua review. | Giữ rollback path và bộ số liệu theo dõi. |
| **Rollback** | Tắt override hoặc khôi phục setting an toàn. | Client fetch được cập nhật; backend xử lý chức năng cấp bách. |

Mỗi bước cần **người được phân quyền**, thay đổi được lưu lịch sử, ngưỡng dừng được xác định trước và cách trở về config an toàn. Một lỗi “chỉ 0,5% player bị crash” vẫn có thể rất nghiêm trọng ở game đông người.

### 11.2. Kill switch có giới hạn

**Ví dụ:** `feature.bonus_wave_enabled=false` sẽ tắt **việc tạo wave thưởng mới** kể từ checkpoint kế tiếp. Nó **không tự** xóa các wave thưởng đã spawn hoặc hoàn tác transaction đã commit. Nếu có economy online, server phải có cơ chế disable thực sự. Do SDK client không push tức thì và có cache, không dùng remote flag client như cơ chế khẩn cấp duy nhất cho gian lận/hệ thống thanh toán.

### 11.3. Rollback không chắc tức thì

Dashboard sửa lại hp×1,0 có nghĩa **bản remote mới sẵn có cho lần fetch tiếp theo**, chứ không đảm bảo mọi client đang offline nhận ngay. Trong game cần:

- **Thời điểm refresh có quy tắc:** khi vào menu, bắt đầu match mới, sau reconnect/resume.
- **Ràng buộc thời gian:** bản cache cũ có thể được chấp nhận cho cân bằng PvE offline, nhưng không dùng cho event thưởng hết hạn.
- **Graceful degradation:** nếu không lấy được config, dùng defaults hoặc state hợp lệ cuối cùng theo policy.
- **Rollback telemetry:** phân biệt “Dashboard đã rollback” với “client đã fetch và commit revision an toàn”.

## 12. Theo dõi cấu hình và đo hiệu quả

Không chỉ log “Fetch success”. Phải trả lời: **người chơi nào đang dùng bản nào và từ khi nào, ảnh hưởng gameplay ra sao**?

### Các trường telemetry hữu ích

| Trường | Mục đích |
| --- | --- |
| Build/platform/Unity/package version | Tách khác biệt client và SDK. |
| Environment | Phát hiện build staging trỏ nhầm production. |
| `tuning.schema_version`, `tuning.revision` | Phân biệt hợp đồng và thay đổi nội dung. |
| `ConfigOrigin` | Default/Cached/Remote, mức tin cậy và tình trạng offline. |
| Fetch status/latency/error class | Biết lỗi kết nối, dịch vụ, timeout; không log token. |
| Pending/Active revision | Đã tải nhưng **chưa áp** hay đã áp tại checkpoint. |
| Applied checkpoint | Wave/round ID, thời điểm game áp. |
| Assignment/hash metadata khi có | Gắn treatment với thử nghiệm qua công cụ analytics hỗ trợ. |
| Frame time p50/p95/p99, GC Alloc, crash | Kiểm trải nghiệm và hiệu năng thực. |
| Completion rate, retention, fail rate | Phát hiện tăng độ khó quá mức. |

**Đừng log đầy đủ custom user attributes hoặc player credential**. Chỉ dùng dữ liệu tối thiểu, và áp chính sách consent/retention của dự án. Assignment ID phục vụ phân tích, không phải một thông tin xác thực.

### KPI trước khi rollout

Ví dụ một giả thuyết: giảm wave interval từ 4s xuống 3s có thể tăng cảm giác hành động. Ngưỡng dừng giả định:

- Crash-free sessions không thấp hơn baseline ngoài biên đã phê duyệt.
- p95 frame time trên mobile không vượt budget của target.
- Số lần fail wave và thời lượng session không giảm mạnh ngoài mục tiêu.
- Error/fetch rejection rate ổn định theo phiên bản và môi trường.
- Không có config schema mismatch ở các bản build đang hỗ trợ.

Đây là **ngưỡng phân tích cần đo**, không phải con số được Unity tự cung cấp. Phải bảo đảm control/treatment được định nghĩa nhất quán trước khi kết luận.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng | Hướng kiểm |
| --- | --- | --- |
| Offline lần đầu game crash | Code chờ config rồi mới có defaults. | Tạo `WaveTuning.LocalDefaults` từ đầu. |
| Fetch thành công nhưng quái không thay đổi | Chỉ có Pending; controller chưa tới checkpoint. | Theo dõi Active/Pending/revision/wave ID. |
| Quái đổi HP giữa combat | Nhiều systems đọc `appConfig` trực tiếp. | Chụp snapshot và freeze theo wave. |
| Device A nhận khác B | Game Overrides/attributes/cohort/env khác nhau. | Log environment, condition, assignment metadata. |
| Player build trỏ nhầm dev config | Environment selection sai. | Check UGS Project ID, config env, build config. |
| Config 0/NaN tạo vòng spawn | Không validate range/isfinite. | Reject cả snapshot. |
| Không thấy Remote change ngay | Client chưa fetch hoặc đang offline/cached. | Check origin và thời điểm fetch. |
| Bonus Wave vẫn bật offline | Cache giữ flag cũ quá lâu. | Policy stale TTL/event off, backend enforce. |
| Client cũ dùng key v2 | Schema không tương thích. | Versioned config, rollout theo build. |
| Mỗi lần enable scene gọi fetch lại | Duplicated service/listeners. | Singleton bootstrap + OnDestroy unsubscribe. |
| UI frame hitch lúc fetch | Gọi sync loading/deserialize ở gameplay hot path. | Async fetch + stage + defer heavy apply. |
| Crash khi callback về sau scene unload | Service/view bị Destroy nhưng async callback còn giữ. | Check lifecycle, cancellation/subscription ownership. |
| Nhầm 1% rollout thành random mỗi frame | Assignment không được giữ đúng. | Tôn trọng Game Overrides assignment, không tự random. |
| Client sửa config để mua vật phẩm | Client config đang là gameplay authority. | Server/backend validate. |
| Rollback trên Dashboard nhưng lỗi còn | Client cache/offline/chưa fetch. | Check revision trên client, có kill switch server. |
| Cấu hình tăng spawn gây drop FPS | Không profile trên thiết bị đích. | CPU/GPU/GC + gameplay QA trước mở rộng rollout. |

## 14. Ma trận kiểm thử cập nhật tham số

| ID | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| **R01** | Chưa từng online, không có cache. | Game chạy bằng 1,0×HP / 4s / bonus off. |
| **R02** | Có cache hợp lệ nhưng không có mạng. | Nếu SDK trả Cached thì stage với bonus off; nếu Auth thất bại trước fetch thì giữ defaults và ghi nguyên nhân. |
| **R03** | Fetch Remote đủ 5 keys và schema=1. | Pending đúng typed data, Active chưa đổi. |
| **R04** | Remote `wave_interval_seconds=0`. | Reject snapshot, Active không đổi. |
| **R05** | Remote HP multiplier=NaN/Infinity hoặc vượt range. | Reject trước apply; không corrupt runtime. |
| **R06** | Remote schema=2 trên client schema=1. | Reject với reason code, giữ Active. |
| **R07** | Thiếu một required key. | Reject toàn snapshot. |
| **R08** | Interval=1,5s và HP×1,45. | Reject theo cross-field policy. |
| **R09** | Config cập nhật khi wave đang chạy. | Current wave không đổi; next wave nhận revision mới. |
| **R10** | Fetch nhiều lần liên tiếp. | Không tạo nhiều service/listener; production dedupe/timeout policy. |
| **R11** | UnityServices init/auth thất bại. | Có log loại lỗi; game vẫn dùng defaults. |
| **R12** | Device mất mạng sau khi nhận config. | Active giữ nguyên; không reset đột ngột. |
| **R13** | Client resume sau chạy nền. | Refresh đúng policy, không giả định auto-push. |
| **R14** | Dev/staging/prod có giá trị khác. | Build nhận đúng environment, không nhầm project ID. |
| **R15** | Rollout 5% theo segment/build version. | Assignment được ghi/so sánh đúng; không tự random trong Update. |
| **R16** | Rollback từ revision 104 về bản an toàn. | Sau fetch/checkpoint client áp giá trị an toàn, đo lag. |
| **R17** | Kill switch bật/tắt khi offline. | Không coi client flag cached là bảo đảm server. |
| **R18** | Client tự sửa attribute/config cục bộ. | Không thể tự cấp entitlement/currency online. |
| **R19** | Multiplayer hai client assignment khác nhau. | Server quyết combat rules và revision cho cả match. |
| **R20** | Android/PC Player build, 60 FPS wave stress. | Đo p95/p99, GC/CPU/GPU trước-sau; không crash/hitch vượt mục tiêu. |

**Không tự gắn PASS** chỉ vì source code có check. Nếu không có service access, Device Build hoặc backend, ghi `BLOCKED`/`NOT APPLICABLE` cùng nguyên nhân. Đối với rollback, phải xác định **client thật đã fetch revision mới**, không chỉ thấy Dashboard đã Save.

## 15. Bài thực hành: điều chỉnh một đợt Arena PvE

### Bối cảnh

Game Unity 6 tên `ArenaLab` có:

- Scene `SCN_ArenaLab` với 8 quái mỗi wave.
- Mỗi quái có base HP **100**.
- Một wave mới bắt đầu mỗi **4,0 giây** ở local defaults.
- Cấu hình remote development **revision 104**: `enemy_hp_multiplier=1,15`, `wave_interval_seconds=3,0`, `bonus_wave_enabled=true`.
- Schema version game hỗ trợ **1**.
- Quy tắc hợp lệ: HP multiplier **0,75–1,50**, wave interval **1–8 giây**, và nếu interval dưới 2 giây thì HP multiplier không được vượt 1,35.
- Chỉ áp cấu hình mới **trước khi tạo wave**, không thay quái của wave đang chạy.
- Game chạy **60 FPS** trên thiết bị mục tiêu, frame budget lý thuyết **16,67 ms**; chưa có benchmark thực tế.
- Một phiên khác nhận **Cached** revision 104 khi offline; policy mẫu **tắt bonus event** với nguồn Cached.
- Một revision sai có `wave_interval_seconds=0,1` phải bị từ chối.
- Không có item premium hay combat multiplayer trong demo; không giả định config client là server authority.

### Nhiệm vụ

1. Lập bảng 5 keys trong `development`, đúng types/defaults/unit và kiểm rằng mọi setting thực sự có trong Dashboard.
2. Thiết lập Unity Services, Authentication và Remote Config package.
3. Thêm `WaveTuning.cs` và tạo unit tests cho `IsValid()`: mặc định, 1,15/3,0, interval=0,1, HP=2,0, schema=2, cross-field 1,5/1,45.
4. Tạo `RemoteWaveTuningService` và test offline/no cache; game vẫn khởi động.
5. Fetch revision 104, quan sát `Pending`; kiểm `Active` không đổi cho tới checkpoint.
6. Cho `DemoWaveController.BeginNextWave()` chạy tại ranh giới, kiểm revision=104 và enemy HP **115**.
7. Trigger một lần fetch mới giữa wave với HP=1,10/interval=3,5; đảm bảo wave đang chạy giữ HP 115 và thời gian 3,0 s nếu đã chốt snapshot trước đó.
8. Test config interval=0,1; kiểm Active vẫn giữ revision hợp lệ.
9. Bật/tắt mạng và xóa cache bằng quy trình test phù hợp; phân biệt Default, Cached, Remote, kể cả trường hợp Auth thất bại trước fetch nên game giữ defaults.
10. Tạo override cho appVersion tương thích và cohort test 5%; đo assignment đúng, không dùng userAttributes giả làm bằng chứng thanh toán.
11. Thử rollback về setting an toàn, theo dõi fetch→Pending→Active và mức độ trễ giữa các bước.
12. Thiết kế giám sát gồm origin, revision, fetch status, Active checkpoint, frame p95/p99, completion rate.
13. Chạy Player trên PC và Android nếu có; thử khi resume, mạng yếu, mất mạng và app load scene.
14. Hoàn thành R01–R20 với PASS/FAIL/BLOCKED và ghi thiếu tính năng nào nếu không thử được.

### Bài toán tính tay

Nếu **mỗi wave bắt đầu tại t=0, 4, 8, ...** và quan sát thời gian \([0,60)\) giây:

- Với **4 giây/wave**, có \(60/4=15\) wave, mỗi wave 8 quái ⇒ **120 quái**.
- Với **3 giây/wave**, có \(60/3=20\) wave, mỗi wave 8 quái ⇒ **160 quái**.
- Số quái được tạo tăng \((160-120)/120\times100\%=33{,}33\%\).
- HP quái `100×1,15=115` ở config mới.
- **Cả HP lẫn nhịp wave** tăng độ khó; dù các field nằm trong range, vẫn phải đo gameplay completion và CPU/GPU/GC trước rollout.

**Giả định:** chỉ có một wave scheduler, không có delay, không có hủy wave vì player chết, không tính thời gian xử lý spawn; đây **không phải** benchmark Unity Player. Nếu lịch thực dùng countdown từ lúc wave trước kết thúc, công thức phải đổi.

### Tự đối chiếu

- Config trong binary phải đủ để game chạy **không có mạng**.
- Fetch hợp lệ tạo `Pending`, **không** tự sửa `Active` trong wave đang chơi.
- `IsValid` từ chối 0,1 giây hoặc schema 2.
- Chỉ tại `BeginNextWave` mới commit snapshot; current wave không dùng lẫn HP revision 103 và interval revision 104.
- `Cached` có thể dùng cho tham số PvE đã validate, nhưng cờ sự kiện bị tắt theo policy ví dụ.
- Rollback server-side không đến tất cả client tức thì; phải có fetch và checkpoint.
- Remote config gửi tới client không phải chỗ giữ secret hoặc quyền premium; server/backend làm thẩm quyền cho giao dịch.
- 4s/wave → 15 wave/phút; 3s/wave → 20 wave/phút theo giả định, cần profile riêng chi phí Instantiate/render/physics.

## 16. Checklist trước khi triển khai production

- [ ] Dùng Remote Config đúng mục đích; không thay server authority, content delivery hay secret storage.
- [ ] Mọi key có type, default, unit, range, schema và chủ sở hữu.
- [ ] Cấu hình build được kiểm version và environment chính xác.
- [ ] Không phụ thuộc fetch hoàn tất mới cho chạy gameplay.
- [ ] Có xử lý `Default/Cached/Remote` và stale/offline/console cache limitations.
- [ ] Code kiểm schema, missing key, numeric bounds, NaN/Infinity và cross-field policy.
- [ ] Mọi tham số cùng revision được áp **nguyên snapshot** ở checkpoint hợp lệ.
- [ ] Gameplay không đọc trực tiếp `appConfig` liên tục trong `Update()`.
- [ ] Có chính sách key nào áp ngay, key nào chờ wave/level/match.
- [ ] Fetch lifecycle, auth, callbacks, retry và cancellation có owner rõ.
- [ ] Các cohorts/overrides có test với appVersion/target platform.
- [ ] Không dùng client-provided attributes để xác thực entitlement/economy.
- [ ] Có phân quyền Dashboard, peer review, lịch sử thay đổi, rollback/kill switch.
- [ ] Không giả định SDK push instant; có cadence fetch và cache expiry policy.
- [ ] Analytics đủ quan sát Active revision, origin, assignment mà không lộ PII/token.
- [ ] Đã stress test spawn/render/physics và frame time trên thiết bị đích.
- [ ] Có test dev/staging/prod, offline/no-cache, sai schema, replay, resume và rollout.
- [ ] Không tuyên bố rollout/QA PASS nếu chưa có dữ liệu/Player Build.

## 17. Kết luận và tài liệu tham khảo

**Remote configuration chỉ trở nên an toàn khi có vòng kiểm soát từ dữ liệu đến runtime.** Unity Remote Config cung cấp **key/value, Game Overrides, environments, phân nhóm và khả năng fetch/caching**. Game cần tự giữ **local defaults**, giải mã thành **typed snapshot**, kiểm schema/range, áp **đúng checkpoint**, đo tác động và có cách quay lại giá trị lành. Với multiplayer/economy, server/backend vẫn là nguồn quyết định; dữ liệu config trên client chỉ phục vụ hành vi được phép trong bản build.

**Tài liệu chính thức của Unity:**

1. [Unity Remote Config — Overview](https://docs.unity.com/en-us/remote-config/how-does-remote-config-work): cơ chế cập nhật cấu hình và môi trường.
2. [Configure your project](https://docs.unity.com/en-us/remote-config/configuring-your-project): package, dependencies, project, Auth/Core.
3. [Remote Config code integration](https://docs.unity.com/en-us/remote-config/code-integration): `FetchConfigsAsync`, `FetchCompleted`, `ConfigResponse` và `ConfigOrigin`.
4. [Remote Config SDK API](https://docs.unity.com/en-us/remote-config/sdk-api): `GetInt/GetFloat/GetBool`, `HasKey`, `GetConfig`, metadata.
5. [Game Overrides and Settings](https://docs.unity.com/en-us/remote-config/game-overrides-and-settings): key types, targeting, conditions, rollout, priority.
6. [Remote Config caching](https://docs.unity.com/en-us/remote-config/caching-mechanism): cache và offline behavior; kiểm platform limitations.
7. [UGS Get started](https://docs.unity.com/en-us/services/getting-started): `UnityServices.InitializeAsync()` và lifecycle.
8. [Remote Config package for Unity 6](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/packages-all/pack-safe/com-unity-remote-config): package versions theo Editor.
9. [Unity Remote Config package 4.1 — configuring](https://docs.unity.cn/Packages/com.unity.remote-config%404.1/manual/ConfiguringYourProject.html): assembly/Authentication requirements.
10. [Remote Config — Unity Editor integration](https://docs.unity.com/en-us/remote-config/write-configuration/unity-editor): tạo Settings bằng Editor/Deployment.

> **Phạm vi:** ví dụ hướng đến Unity 6 và nhánh Remote Config 4.x, với `Unity.Services.Core`, `Unity.Services.Authentication` và `Unity.Services.RemoteConfig`. Code minh họa chưa được biên dịch/chạy Player hoặc kết nối tới một Unity Dashboard thực trong bước soạn bài. Các ngưỡng và số liệu wave là **giả định có khai báo**, không phải kết quả đo hiệu năng. API/behavior cụ thể có thể khác theo bản package, platform và dịch vụ. Content QA học thuật chuyên sâu thuộc STEP 6.
