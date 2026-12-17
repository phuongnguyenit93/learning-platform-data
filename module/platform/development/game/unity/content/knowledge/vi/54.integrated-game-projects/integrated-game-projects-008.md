# Viết bộ kiểm thử cho gameplay, lưu dữ liệu và chuyển scene trong Unity

> **Chương:** Thực hành tổng hợp  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject/prefab, viết C#/MonoBehaviour, tích hợp vật lý, đồ họa, âm thanh, quản lý tài nguyên và đo trên thiết bị đích. Bài này kết hợp **Unity Test Framework, NUnit, EditMode, PlayMode và player smoke tests** để kiểm một luồng game hoàn chỉnh: nhặt vật phẩm, cập nhật checkpoint, lưu/đọc lại tiến độ và chuyển scene. Các đường dẫn, số liệu và tình huống đều là **ví dụ workshop**; mã chưa được chạy trên một Unity project thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết **hợp đồng và invariants** cho logic gameplay, save schema và scene flow trước khi viết test.
2. Phân bổ test đúng cấp: **EditMode** cho luật nghiệp vụ/I/O cô lập, **PlayMode** cho MonoBehaviour/coroutine/scene flow, và **player/device smoke** cho build thực.
3. Thiết kế gameplay state tách khỏi MonoBehaviour và kiểm được **idempotence**, dữ liệu biên, thứ tự sự kiện, bản sao state.
4. Lưu bằng JSON có **schema version, validation, temp file và backup**, rồi kiểm mất/corrupt file mà không ghi vào dữ liệu người dùng.
5. Dùng **fake store** và **fake scene gateway** để kiểm **save phải hoàn tất trước scene load**, chặn double-click, và không chuyển scene khi save lỗi.
6. Viết `[Test]`/`[TestCase]` NUnit, `[UnityTest]` coroutine và fixture tạo/hủy GameObject mà không phụ thuộc scene của developer.
7. Chuẩn bị scene test thật trong Build Settings/Build Profiles, kiểm API `SceneManager.LoadSceneAsync` và giới hạn không có cancel tổng quát.
8. Tạo ma trận lỗi, cấu hình CI chạy test và bài thực hành định lượng kèm bằng chứng tái hiện.

## 1. Vertical slice cần được chứng minh

Game mẫu tên **Beacon Mine** có ba scene: `Bootstrap` (dịch vụ tồn tại qua chuyển scene), `Hub` (điểm xuất phát) và `Mine` (khu mỏ). Trong Hub, người chơi nhặt chìa khóa `key-01`, đến checkpoint và yêu cầu vào Mine. Game phải lưu tiến độ trước khi thực sự rời Hub; sau khi mở lại ứng dụng, trạng thái đã lưu có thể được khôi phục.

```text
Player -> Collect("key-01") -> CampaignRules
                               |
                         CampaignState
                               |
                 Exit button / game flow
                               |
              CampaignTransitionCoordinator
                  |                    |
             Save store            Scene gateway
                  |                    |
             Validate/Write           LoadSceneAsync
                  |                    |
            saved progress         Mine activated
                  |                    |
        Temp + primary + backup    input/UI/scene ready
```

**Điểm phân biệt:** người chơi “đã nhặt key” là trạng thái gameplay; “đã ghi key xuống disk” là kết quả persistence; “đã thấy Mine” là scene activation. Ba kết quả có thể xảy ra ở các thời điểm khác nhau, nên một test duy nhất kiểm màu UI không đủ.

### 1.1. Hợp đồng có thể kiểm

| Nhóm | Hợp đồng | Cách quan sát |
| --- | --- | --- |
| **Gameplay** | Nhặt `key-01` hai lần chỉ được ghi nhận một lần. | `TryCollect` trả true rồi false; danh sách không trùng. |
| **Gameplay** | Sát thương không làm máu âm, hồi máu không vượt giới hạn. | Các case biên của `Damage`/`Heal`. |
| **Save** | Snapshot hợp lệ với `schemaVersion=1` và scene checkpoint có trong allowlist. | `CampaignValidator.IsValid`, `Save`/`Load`. |
| **Save** | Save hỏng/thiếu phải được phân loại; không tự ghi đè bằng dữ liệu rỗng. | `LoadStatus.NotFound/Failed/RecoveredBackup`. |
| **Transition** | Mỗi thời điểm chỉ một request được nhận, bất kể số nút/callback. | `TryCommitAndTravel` return và fake gateway call count. |
| **Transition** | Save thất bại ⇒ **0 lệnh load scene**. | Fake store ném lỗi; fake gateway counter = 0. |
| **Transition** | Save thành công ⇒ khi load bắt đầu, snapshot đã ghi là bản đúng. | Fake gateway kiểm store state trước khi tăng call count. |
| **Scene** | Built-in scene thật nằm trong build, hoạt động trên player. | `CanStreamedLevelBeLoaded`, `GetActiveScene` và smoke log. |
| **Release** | EditMode, PlayMode, build, smoke đều có report/owner riêng. | CI artifact manifest, test counts, device logs. |

### 1.2. Giữ checkpoint ổn định trong quá trình chuyển

Nếu game ghi `checkpointScene=Mine` **trước khi Mine load thành công**, một lần crash/loading failure có thể khiến ứng dụng khởi động thẳng vào nơi chưa chuẩn bị xong. Ở mẫu này, việc **Save trước khi chuyển scene** lưu **checkpoint ổn định cuối cùng** (ví dụ Hub và danh sách items đã nhặt); nó **không tự ghi checkpoint mới thành Mine**. Sau khi Mine activate và game services xác nhận “ready”, checkpoint owner có thể cập nhật sang Mine ở một transaction riêng.

Đây là **quyết định thiết kế**, không phải quy tắc cho mọi game. Với game có online inventory/host authority, transaction và phục hồi có thể khác; test phải mô tả đúng hợp đồng của trò chơi.

## 2. Tổ chức project và kiểm thử theo tầng

### 2.1. Cấu trúc gợi ý

```text
Assets/
├── Scripts/
│   ├── Domain/
│   │   ├── CampaignState.cs
│   │   └── CampaignRules.cs
│   ├── Persistence/
│   │   ├── ICampaignStore.cs
│   │   └── JsonFileCampaignStore.cs
│   └── Scenes/
│       ├── ISceneGateway.cs
│       ├── UnitySceneGateway.cs
│       └── CampaignTransitionCoordinator.cs
├── Scenes/
│   ├── Bootstrap.unity
│   ├── Hub.unity
│   └── Mine.unity
└── Tests/
    ├── EditMode/
    │   ├── CampaignRulesTests.cs
    │   └── JsonFileCampaignStoreTests.cs
    └── PlayMode/
        ├── CampaignTransitionTests.cs
        └── PlayerSceneSmokeTests.cs
```

Trong dự án có `asmdef`, nên tách **runtime assembly** (domain, persistence, scene gateway) và hai **test assemblies**. EditMode/PlayMode test assembly có NUnit/Unity Test Framework references, runtime assembly **không** tham chiếu trực tiếp `UnityEditor` hay NUnit. Các menu/tools dùng `UnityEditor` phải ở **Editor assembly** riêng.

### 2.2. Chọn tầng test đúng chi phí và rủi ro

| Tầng | Test cái gì | Không chứng minh |
| --- | --- | --- |
| **EditMode pure C#** | Collect/Damage/Heal/validation/copy. | MonoBehaviour lifecycle, collider và input thật. |
| **EditMode file I/O** | JSON round-trip, temp path, backup, corrupted file. | Android filesystem, app pause, lưu trên bộ nhớ yếu. |
| **PlayMode with fakes** | Coordinator state, coroutine, double-click, save-before-load. | Mine thật load được, runtime physics và UI đầy đủ. |
| **PlayMode real scene** | Load `Mine` trong môi trường Unity, GameObjects/scene initialized. | Player package được cài/launch trên target. |
| **Player smoke trên PC/Android** | Build scene list, boot, persistence path, load thật. | Toàn bộ gameplay/performance qua hàng giờ chơi. |

Mục đích không phải chạy **mọi test ở mọi tầng**. Test luật gameplay nhỏ nên chạy nhanh, ổn định ở EditMode; chỉ một số luồng tích hợp tiêu biểu cần PlayMode và build thật. Vẫn phải có ca “happy path” end-to-end để kiểm dây nối giữa chúng.

### 2.3. Nguyên tắc fixture cô lập

1. Mỗi test tự tạo input; không phụ thuộc test trước đã nhặt key, tạo scene hay ghi save.
2. Test file I/O dùng **temporary directory riêng**, không xóa `Application.persistentDataPath` thực của developer.
3. Fake có **counter và ghi dấu thứ tự**, không chỉ return thành công vô điều kiện.
4. Nếu tạo GameObject/scene trong PlayMode, hủy/unsubscribe sau test; không để `static` trạng thái rò sang test khác.
5. Test thất bại phải ghi **expected/actual, bước xảy ra, Unity version, commit/build và tên fixture**.
6. Không dùng sleep thực dài để “đợi hy vọng” một operation hoàn thành; chọn điều kiện/khoảng thời gian có lý do, có timeout.

## 3. Runtime domain: trạng thái chiến dịch và luật gameplay

### 3.1. `CampaignState.cs`

Một state serializable chỉ chứa dữ liệu cần lưu. Không nhét `GameObject`, `Transform`, `AudioSource`, network socket hoặc Addressables handles vào save JSON.

```csharp
using System;
using System.Collections.Generic;

[Serializable]
public sealed class CampaignState
{
    public int schemaVersion = 1;
    public string checkpointScene =
        "Assets/Scenes/Hub.unity";
    public int health = 100;
    public List<string> collectedItemIds =
        new List<string>();

    public CampaignState DeepCopy()
    {
        return new CampaignState
        {
            schemaVersion = schemaVersion,
            checkpointScene = checkpointScene,
            health = health,
            collectedItemIds = collectedItemIds != null
                ? new List<string>(collectedItemIds)
                : null
        };
    }
}
```

`DeepCopy` quan trọng: nếu store giả lưu **cùng reference** rồi gameplay sửa list sau đó, test có thể “pass” dù chưa ghi thêm lần nào. Fake store dùng copy để mô phỏng **snapshot tại thời điểm commit**.

### 3.2. `CampaignRules.cs`

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public static class CampaignRules
{
    public const int MaxHealth = 100;

    public static bool TryCollect(
        CampaignState state, string itemId)
    {
        if (state == null)
            throw new ArgumentNullException(nameof(state));

        if (string.IsNullOrWhiteSpace(itemId))
            return false;

        if (state.collectedItemIds == null)
            state.collectedItemIds = new List<string>();

        if (state.collectedItemIds.Contains(itemId))
            return false;

        state.collectedItemIds.Add(itemId);
        return true;
    }

    public static void ApplyDamage(
        CampaignState state, int amount)
    {
        if (state == null)
            throw new ArgumentNullException(nameof(state));

        // Số âm không tự biến thành hồi máu.
        int damage = Mathf.Max(0, amount);
        long afterDamage = (long)state.health - damage;
        state.health = (int)Math.Max(
            0L, Math.Min((long)MaxHealth, afterDamage));
    }

    public static void Heal(
        CampaignState state, int amount)
    {
        if (state == null)
            throw new ArgumentNullException(nameof(state));

        int healing = Mathf.Max(0, amount);
        state.health = (int)Math.Min(
            MaxHealth, (long)state.health + healing);
    }
}
```

Sử dụng phép tính `long` rồi giới hạn bằng `System.Math` giúp tránh overflow ở ca `int.MaxValue` và không phụ thuộc vào overload `Mathf.Clamp` cho kiểu số nguyên dài. Đây là luật ví dụ; khi gameplay có armor, shield hoặc cooldown, hãy thêm test riêng cho các quy tắc tương ứng.

### 3.3. Schema validation không thể chỉ dựa vào JSON parse

`JsonUtility.FromJson<CampaignState>` có thể tạo một object có field thiếu/mặc định nếu JSON không đủ cấu trúc. Vì vậy phải validate **schemaVersion, checkpoint allowlist, health, list và IDs**, kể cả khi JSON parse không ném exception.

```csharp
using System.Collections.Generic;

public static class CampaignValidator
{
    public static bool IsKnownScene(string scenePath)
    {
        return scenePath == "Assets/Scenes/Hub.unity"
            || scenePath == "Assets/Scenes/Mine.unity";
    }

    public static bool IsValid(CampaignState state)
    {
        if (state == null || state.schemaVersion != 1
            || !IsKnownScene(state.checkpointScene)
            || state.health < 0
            || state.health > CampaignRules.MaxHealth
            || state.collectedItemIds == null)
            return false;

        var seen = new HashSet<string>();
        foreach (string id in state.collectedItemIds)
        {
            if (string.IsNullOrWhiteSpace(id)
                || !seen.Add(id))
                return false;
        }

        return true;
    }
}
```

**Chốt điều kiện:** `IsKnownScene` là allowlist **theo thiết kế game mẫu**, chưa xác nhận scene nằm trong **Build Settings/Profiles**. Khi thực thi thực tế, cần kiểm thêm `Application.CanStreamedLevelBeLoaded` và build/player smoke.

## 4. EditMode: kiểm gameplay và snapshot

Tạo **EditMode test assembly**, tham chiếu runtime assembly chứa `CampaignState`/`CampaignRules`/`CampaignValidator`, rồi viết `CampaignRulesTests.cs`:

```csharp
using NUnit.Framework;

public sealed class CampaignRulesTests
{
    [Test]
    public void CollectSameIdTwice_IsIdempotent()
    {
        var state = new CampaignState();

        Assert.IsTrue(
            CampaignRules.TryCollect(state, "key-01"));
        Assert.IsFalse(
            CampaignRules.TryCollect(state, "key-01"));
        Assert.AreEqual(1, state.collectedItemIds.Count);
        Assert.AreEqual("key-01",
            state.collectedItemIds[0]);
    }

    [TestCase(100, 25, 75)]
    [TestCase(20, 50, 0)]
    [TestCase(40, -10, 40)]
    [TestCase(100, int.MaxValue, 0)]
    public void Damage_ClampsWithoutOverflow(
        int initial, int amount, int expected)
    {
        var state = new CampaignState
        {
            health = initial
        };

        CampaignRules.ApplyDamage(state, amount);
        Assert.AreEqual(expected, state.health);
    }

    [TestCase(75, 20, 95)]
    [TestCase(95, 20, 100)]
    [TestCase(50, -20, 50)]
    public void Heal_StaysInRange(
        int initial, int amount, int expected)
    {
        var state = new CampaignState
        {
            health = initial
        };

        CampaignRules.Heal(state, amount);
        Assert.AreEqual(expected, state.health);
    }

    [Test]
    public void DeepCopy_SeparatesListOwnership()
    {
        var source = new CampaignState();
        CampaignRules.TryCollect(source, "key-01");

        CampaignState snapshot = source.DeepCopy();
        CampaignRules.TryCollect(source, "gem-02");

        Assert.AreEqual(1, snapshot.collectedItemIds.Count);
        Assert.IsFalse(
            snapshot.collectedItemIds.Contains("gem-02"));
    }

    [Test]
    public void Validation_RejectsDuplicateItemIds()
    {
        var state = new CampaignState();
        state.collectedItemIds.Add("key-01");
        state.collectedItemIds.Add("key-01");

        Assert.IsFalse(CampaignValidator.IsValid(state));
    }

    [Test]
    public void Validation_RejectsUnknownCheckpoint()
    {
        var state = new CampaignState
        {
            checkpointScene = "Assets/Scenes/Secret.unity"
        };
        Assert.IsFalse(CampaignValidator.IsValid(state));
    }
}
```

**Cách đọc kết quả:** nếu `CollectSameIdTwice` fail, ta sửa **domain rules**, không sửa animation pickup. Nếu `DeepCopy_SeparatesListOwnership` fail, test save/transition có thể vô tình đọc state hiện tại thay vì state đã lưu — một lỗi khó phát hiện nếu chỉ kiểm HUD sau khi nhặt item.

### 4.1. Những trường hợp biên nên bổ sung

- Chuỗi item ID rỗng, whitespace, phân biệt chữ hoa/chữ thường theo chính sách sản phẩm.
- ID không tồn tại trong catalog vật phẩm: test validation liên hệ nguồn định nghĩa vật phẩm, không chỉ chuỗi bất kỳ.
- Máu ban đầu nằm ngoài miền do save cũ/hỏng: validator phải từ chối hoặc migration phải sửa theo schema.
- Reward/trạng thái được server xác nhận: retry event cùng transaction ID không được cộng thưởng lần hai.
- Dữ liệu version khác: load v2 bằng v1 validator phải fail hoặc đi qua **migration** có test riêng.

Không dùng một `static CampaignState` dùng chung giữa các EditMode tests: NUnit không hứa thứ tự thực thi. Mỗi test tạo dữ liệu mới, do đó kết quả ổn định khi chạy lẻ hoặc chạy toàn bộ suite.

## 5. Persistence: thiết kế hợp đồng có thể kiểm bằng I/O thật

### 5.1. Lưu dữ liệu khác lưu GameObject

Trong game thực, `Application.persistentDataPath` là vùng lưu dữ liệu của ứng dụng theo nền tảng. Tuy nhiên **test EditMode không được xóa hoặc sửa save của người dùng**. Vì thế repository nhận **đường dẫn thư mục qua constructor**; production mới truyền `Application.persistentDataPath`, còn test truyền một thư mục tạm độc lập.

```text
ICampaignStore
    |
    +-- FakeCampaignStore (in-memory cho test)
    |
    +-- JsonFileCampaignStore (file thực)
            |
            +-- campaign.json       (primary)
            +-- campaign.json.bak   (previous version)
            +-- campaign.json.tmp   (staging write)
```

Vòng ghi chuẩn: tạo snapshot hợp lệ → serialize → ghi file tạm **cùng filesystem** → thay primary và giữ backup khi platform hỗ trợ → báo thành công. Không ghi trực tiếp từng byte lên file primary đang dùng: nếu tiến trình bị kết thúc giữa thao tác, file có thể bị cắt cụt.

**Lưu ý an toàn:** `File.Replace` là cơ chế của .NET/OS có độ hỗ trợ và semantics theo nền tảng; dù có replace/backup, không được khẳng định “bảo đảm crash-safe 100%” trước mọi mất điện, filesystem và Android runtime. Không âm thầm fallback sang `File.Delete(primary); File.Move(temp, primary)` mà không nhìn khoảng hở dễ mất dữ liệu. Phải chạy test trên **thiết bị/OS mục tiêu**.

### 5.2. `ICampaignStore.cs`

```csharp
public enum SaveLoadStatus
{
    NotFound,
    Primary,
    RecoveredBackup,
    Failed
}

public interface ICampaignStore
{
    void Save(CampaignState state);
    SaveLoadStatus Load(out CampaignState state);
}
```

Kết quả có **bốn trạng thái** để UI/telemetry biết khác nhau:

| Status | Diễn giải | UX hợp lý |
| --- | --- | --- |
| `NotFound` | Chưa có primary hoặc backup. | Cho tạo game mới nếu người chơi đồng ý. |
| `Primary` | Đọc và validate primary thành công. | Continue tại checkpoint hợp lệ. |
| `RecoveredBackup` | Primary hỏng/không đọc được nhưng backup hợp lệ. | Cảnh báo đã khôi phục bản trước; không âm thầm đè lên nó. |
| `Failed` | Có dấu hiệu dữ liệu save nhưng không đọc được bản hợp lệ nào. | Báo lỗi/khôi phục thủ công; **không tự reset tiến độ**. |

### 5.3. `JsonFileCampaignStore.cs`

```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class JsonFileCampaignStore : ICampaignStore
{
    private readonly string primary;
    private readonly string backup;
    private readonly string staging;

    public JsonFileCampaignStore(string directory)
    {
        if (string.IsNullOrWhiteSpace(directory))
            throw new ArgumentException("Invalid save directory.");

        primary = Path.Combine(directory, "campaign.json");
        backup = primary + ".bak";
        staging = primary + ".tmp";
    }

    public void Save(CampaignState state)
    {
        if (!CampaignValidator.IsValid(state))
            throw new ArgumentException(
                "Campaign state invalid.");

        // Mỗi call ghi một snapshot tách biệt.
        string json = JsonUtility.ToJson(
            state.DeepCopy(), prettyPrint: true);

        Directory.CreateDirectory(
            Path.GetDirectoryName(primary));

        File.WriteAllText(
            staging, json, new UTF8Encoding(false));

        if (File.Exists(primary))
        {
            // Trên OS hỗ trợ, thay primary và tạo
            // backup của trạng thái primary trước đó.
            File.Replace(staging, primary, backup);
        }
        else
        {
            File.Move(staging, primary);
        }
    }

    public SaveLoadStatus Load(out CampaignState state)
    {
        state = null;
        if (TryReadValid(primary, out state))
            return SaveLoadStatus.Primary;

        if (TryReadValid(backup, out state))
            return SaveLoadStatus.RecoveredBackup;

        state = null;

        // Lưu ý: File.Exists(false) cũng có thể do
        // quyền/IO theo một số tình huống; nếu có lỗi
        // permission, production nên log/diagnose.
        if (!File.Exists(primary) && !File.Exists(backup))
            return SaveLoadStatus.NotFound;

        return SaveLoadStatus.Failed;
    }

    private static bool TryReadValid(
        string path, out CampaignState state)
    {
        state = null;
        try
        {
            if (!File.Exists(path))
                return false;

            string json = File.ReadAllText(
                path, Encoding.UTF8);
            if (string.IsNullOrWhiteSpace(json))
                return false;

            CampaignState candidate =
                JsonUtility.FromJson<CampaignState>(json);

            if (!CampaignValidator.IsValid(candidate))
                return false;

            state = candidate;
            return true;
        }
        catch (IOException)
        {
            return false;
        }
        catch (UnauthorizedAccessException)
        {
            return false;
        }
        catch (ArgumentException)
        {
            // Một số phiên bản Unity/JsonUtility
            // báo JSON không hợp lệ bằng exception.
            return false;
        }
    }
}
```

### 5.4. Những giới hạn cần kiểm thêm ở production

- **Lần save đầu tiên:** `File.Move` cùng volume thường chuyển staging thành primary; chưa có backup cho lần đầu. Nếu primary đầu tiên hỏng, không thể “khôi phục” từ backup chưa tồn tại.
- **Sau lần save thứ hai:** backup là bản primary trước replace; nếu primary hỏng thì có thể phục hồi tiến độ trước đó, **không** nhất thiết là trạng thái cuối.
- **Nếu primary đã corrupt và người dùng Save tiếp:** thao tác replace có thể tạo `.bak` từ **primary corrupt**, ghi đè backup tốt. Vì thế khi `Load()` trả `RecoveredBackup`, cần flow recovery rõ ràng (giữ bản backup tốt và bảo toàn dữ liệu) **trước khi cho phép ghi lại**.
- **Staging còn lại:** sau crash có thể có `.tmp`. Mẫu không tự lấy `.tmp` làm file hợp lệ; production có thể chọn chiến lược recovery bổ sung sau validation/checksum.
- **Dung lượng và quyền:** kiểm disk full, insufficient space, permissions và path name trên từng nền tảng.
- **I/O main thread:** code ví dụ lưu snapshot nhỏ, gọi đồng bộ; save lớn nên serialize/buffer và điều phối thread/Jobs thích hợp, nhưng **không gọi Unity APIs không thread-safe** trên background thread.
- **Schema migration:** khi nâng `schemaVersion`, viết migrator có input version và test độc lập. Không sửa nội dung JSON bằng replace chuỗi không kiểm.
- **Không nhầm backup với bảo mật:** JSON/backup không tự chống sửa dữ liệu ác ý; checksum/signature/encryption cần threat model riêng và quản lý keys đúng.

Đặc biệt, **không chia sẻ cùng tên `campaign.json` giữa hai phiên chạy test song song**. Mỗi fixture có folder riêng; nếu application cho nhiều profile/slots, đường dẫn phải bao gồm slot ID đã sanitize.

## 6. EditMode: test file thật, backup và dữ liệu hỏng

### 6.1. Fixture tạm thời riêng

Test dùng `Path.GetTempPath()` cùng GUID để không ghi vào save của người chơi. Mỗi test có setup/teardown. Trước khi xóa, **chỉ xóa chính thư mục GUID mà test đã tạo**, không bao giờ đưa `Application.persistentDataPath` vào `Directory.Delete(..., true)`.

```csharp
using System;
using System.IO;
using System.Text;
using NUnit.Framework;

public sealed class JsonFileCampaignStoreTests
{
    private string tempDirectory;
    private JsonFileCampaignStore store;

    [SetUp]
    public void SetUp()
    {
        tempDirectory = Path.Combine(
            Path.GetTempPath(),
            "beacon-test-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(tempDirectory);
        store = new JsonFileCampaignStore(tempDirectory);
    }

    [TearDown]
    public void TearDown()
    {
        if (Directory.Exists(tempDirectory))
            Directory.Delete(tempDirectory, recursive: true);
    }

    [Test]
    public void FirstLaunch_ReturnsNotFound()
    {
        SaveLoadStatus result = store.Load(
            out CampaignState loaded);

        Assert.AreEqual(SaveLoadStatus.NotFound, result);
        Assert.IsNull(loaded);
    }

    [Test]
    public void SaveAndLoad_RoundTripsItemsAndCheckpoint()
    {
        var before = new CampaignState();
        CampaignRules.TryCollect(before, "key-01");
        before.health = 65;

        store.Save(before);
        SaveLoadStatus result = store.Load(
            out CampaignState after);

        Assert.AreEqual(SaveLoadStatus.Primary, result);
        Assert.IsNotNull(after);
        Assert.AreEqual(65, after.health);
        Assert.AreEqual("Assets/Scenes/Hub.unity",
            after.checkpointScene);
        CollectionAssert.AreEquivalent(
            new[] { "key-01" },
            after.collectedItemIds);
    }

    [Test]
    public void InvalidState_DoesNotCreateSave()
    {
        var invalid = new CampaignState
        {
            schemaVersion = -1
        };

        Assert.Throws<ArgumentException>(
            () => store.Save(invalid));
        Assert.IsFalse(File.Exists(Path.Combine(
            tempDirectory, "campaign.json")));
    }

    [Test]
    public void CorruptPrimary_RecoversPreviousBackup()
    {
        var first = new CampaignState { health = 80 };
        var second = new CampaignState { health = 40 };
        store.Save(first);
        store.Save(second); // phải tạo bản backup 80 HP

        File.WriteAllText(
            Path.Combine(tempDirectory, "campaign.json"),
            "not a valid save json",
            Encoding.UTF8);

        SaveLoadStatus result = store.Load(
            out CampaignState recovered);

        Assert.AreEqual(
            SaveLoadStatus.RecoveredBackup, result);
        Assert.AreEqual(80, recovered.health);
    }

    [Test]
    public void InvalidBothCopies_ReportsFailed()
    {
        store.Save(new CampaignState { health = 75 });
        store.Save(new CampaignState { health = 60 });

        File.WriteAllText(
            Path.Combine(tempDirectory, "campaign.json"),
            "{broken");
        File.WriteAllText(
            Path.Combine(tempDirectory, "campaign.json.bak"),
            "{broken");

        SaveLoadStatus result = store.Load(
            out CampaignState recovered);

        Assert.AreEqual(SaveLoadStatus.Failed, result);
        Assert.IsNull(recovered);
    }
}
```

**Điểm cần chú ý:** `File.Replace` không bảo đảm khả dụng trên mọi Unity runtime/filesystem. Nếu test `CorruptPrimary_RecoversPreviousBackup` fail trên target vì `File.Replace` không được hỗ trợ, đó là **lỗi khả năng tương thích storage cần giải quyết**, không phải lý do tắt test. Viết strategy thay thế có contract lưu an toàn và kiểm lại trên thiết bị trước khi phát hành.

### 6.2. Bổ sung các lỗi cần giả lập

| Lỗi được đưa vào | Test muốn chứng minh | Kết quả không được xảy ra |
| --- | --- | --- |
| Không có file từ đầu | `NotFound`. | Tự báo “save corrupt” hoặc xóa thư mục người dùng. |
| JSON chỉ có `{}` | Validator từ chối schema thiếu. | Coi `0 HP` là save hợp lệ. |
| `schemaVersion=2` | Lỗi version/migration rõ ràng. | Đọc câm như version 1. |
| Primary bị cắt cụt | Backup hợp lệ thì phục hồi. | Tự tạo state mới rồi ghi đè backup cũ. |
| Primary và backup đều lỗi | `Failed` và báo user. | Tự “Continue” tại Hub như không có vấn đề. |
| Save ghi giữa chừng do hết disk | Giữ bản primary gần nhất nếu hệ file hỗ trợ. | Báo Save Success khi chưa commit. |
| Path không có quyền ghi | Exception/error status. | Bắt mọi lỗi rồi báo “đã lưu”. |
| Hai profile cùng ghi | Slot isolation. | Save slot A ghi đè slot B. |

Đối với **crash giữa ghi**, unit test EditMode chỉ mô phỏng một số trạng thái file. Để chứng minh đúng trên Android/PC, cần **process-kill/integration test** với quyền kiểm soát cách kill và kiểm dữ liệu sau restart; không nên kill Unity Editor giữa suite chỉ để tự mô phỏng crash.

## 7. Scene flow: một điểm vào và hai cổng kiểm thử

### 7.1. Không để UI gọi thẳng hai API khác nhau

Một button Start trong Hub có thể gọi `CampaignRules`, `store.Save` rồi `SceneManager.LoadSceneAsync`. Nếu code bị tách rải rác trong ba event listeners, chúng có thể chạy **sai thứ tự**, đặc biệt khi keyboard và button cùng kích hoạt. Giải pháp: **một coordinator** sở hữu lệnh chuyển scene và đặt khóa **đồng bộ tại điểm nhận yêu cầu**, trước khi coroutine có cơ hội yield.

```text
HubExitButton / Input Action / Quest Completed
                        |
            TryCommitAndTravel(Mine)
                        |
              Gate: busy + valid scene
                        |
              IsBusy = true NGAY
                        |
              Snapshot + store.Save()
                  /            \
               Failed          Success
                 |                |
               No load       Scene gateway
                 |                |
              Show Retry      LoadSceneAsync
                 |                |
              Remain Hub     Scene activated
```

**Retry save** có thể dùng khi `Save` đã trả lỗi và **chưa bắt đầu scene operation**. Với `SceneManager.LoadSceneAsync` đã chạy, Unity không cung cấp API hủy tổng quát; không được cho người chơi nhấn Retry tạo **một scene operation thứ hai** trong lúc operation đầu còn tồn tại.

### 7.2. `ISceneGateway.cs` — cổng scene có thể fake

```csharp
using System;
using System.Collections;

public interface ISceneGateway
{
    bool CanLoad(string scenePath);

    // Callback khi coroutine hoàn tất phải được gọi
    // đúng một lần: true/false.
    IEnumerator Load(
        string scenePath, Action<bool> completed);
}
```

Gateways nên có **hợp đồng hoàn tất rõ** và không tự phát lệnh từ callback ngoài luồng. Fake gateway không thực sự đổi scene, nhờ đó có thể kiểm **request count**, thứ tự save → load và kết quả failure mà không phá test scene.

### 7.3. `UnitySceneGateway.cs` — bộ chuyển scene built-in

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class UnitySceneGateway : ISceneGateway
{
    public bool CanLoad(string scenePath)
    {
        return !string.IsNullOrWhiteSpace(scenePath)
            && Application.CanStreamedLevelBeLoaded(scenePath);
    }

    public IEnumerator Load(
        string scenePath, Action<bool> completed)
    {
        if (!CanLoad(scenePath))
        {
            completed(false);
            yield break;
        }

        AsyncOperation operation = null;
        try
        {
            operation = SceneManager.LoadSceneAsync(
                scenePath, LoadSceneMode.Single);
        }
        catch (Exception error)
        {
            Debug.LogException(error);
            completed(false);
            yield break;
        }

        if (operation == null)
        {
            completed(false);
            yield break;
        }

        // Không có Cancel tổng quát cho AsyncOperation.
        // Đợi kết thúc, không tạo operation thứ hai.
        while (!operation.isDone)
            yield return null;

        completed(
            SceneManager.GetActiveScene().path == scenePath);
    }
}
```

**Giới hạn của adapter:** `AsyncOperation` từ `SceneManager` không có `Status/OperationException` giống Addressables handles. `completed(false)` ở đây chỉ phản ánh các lỗi bắt được trước/sau operation và active scene path không khớp; nó **không đảm bảo** bắt mọi lỗi native, Out Of Memory hoặc initialization failure của gameplay. Nếu cần load **Addressables scene** hoặc **Netcode scene**, phải triển khai gateway khác với handle/error/authority semantics đúng API.

### 7.4. `CampaignTransitionCoordinator.cs`

Đặt component trên GameObject gốc của `Bootstrap`. Object phải **sống qua `LoadSceneMode.Single`**. `Configure` được gọi từ bootstrap initialization với repository, loader và state của session; UI chỉ gọi `TryCommitAndTravel` khi hệ thống đã sẵn sàng.

```csharp
using System;
using System.Collections;
using UnityEngine;

public sealed class CampaignTransitionCoordinator : MonoBehaviour
{
    public static CampaignTransitionCoordinator Instance
        { get; private set; }

    public bool IsBusy { get; private set; }
    public string LastError { get; private set; }
    public bool LastTransitionSucceeded { get; private set; }
    public int StartedTransitions { get; private set; }
    public int RejectedWhileBusy { get; private set; }

    public event Action<bool> TransitionFinished;

    private ICampaignStore saveStore;
    private ISceneGateway sceneGateway;
    private CampaignState sessionState;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }

    public void Configure(
        ICampaignStore store,
        ISceneGateway gateway,
        CampaignState state)
    {
        if (IsBusy)
            throw new InvalidOperationException(
                "Cannot reconfigure during transition.");

        saveStore = store;
        sceneGateway = gateway;
        sessionState = state;
    }

    public bool TryCommitAndTravel(string targetScene)
    {
        if (IsBusy)
        {
            RejectedWhileBusy++;
            return false;
        }

        if (saveStore == null || sceneGateway == null
            || sessionState == null)
        {
            LastError = "Transition dependencies not ready.";
            return false;
        }

        // Kiểm built-in scene trước khi ghi save.
        if (!CampaignValidator.IsKnownScene(targetScene)
            || !sceneGateway.CanLoad(targetScene))
        {
            LastError = "Target scene unavailable.";
            return false;
        }

        // Khóa NGAY: các callback cùng frame sẽ bị chặn.
        IsBusy = true;
        LastError = null;
        LastTransitionSucceeded = false;

        try
        {
            if (!CampaignValidator.IsValid(sessionState))
                throw new InvalidOperationException(
                    "Invalid campaign state.");

            // Chỉ lưu checkpoint ổn định hiện tại,
            // KHÔNG tự đẩy sang targetScene trước load.
            saveStore.Save(sessionState.DeepCopy());
        }
        catch (Exception exception)
        {
            // Chưa gọi LoadSceneAsync; UI có thể
            // báo Save failed và cho Retry có điều kiện.
            LastError = "Save failed: " +
                exception.GetType().Name;
            IsBusy = false;
            return false;
        }

        StartedTransitions++;
        StartCoroutine(TravelRoutine(targetScene));
        return true;
    }

    private IEnumerator TravelRoutine(string targetScene)
    {
        bool didReply = false;
        bool loaded = false;

        // Gateway được yêu cầu luôn hoàn tất bằng
        // callback đúng một lần, không throw khi yield.
        yield return sceneGateway.Load(targetScene, success =>
        {
            didReply = true;
            loaded = success;
        });

        LastTransitionSucceeded = didReply && loaded;
        if (!LastTransitionSucceeded)
            LastError = "Scene load did not complete.";

        IsBusy = false;
        TransitionFinished?.Invoke(LastTransitionSucceeded);
    }
}
```

**Đọc đúng giới hạn:** coordinator này xử lý **save đồng bộ nhỏ trước scene load** và khóa input bằng `IsBusy`; nó chưa cung cấp **loading canvas**, watchdog, đợi player spawn/HUD ready, mạng multiplayer, queue transitions, pause/resume hay cancellation. `StartedTransitions` đếm **flow đã qua gate Save**, không chứng minh native `LoadSceneAsync` đã được gọi nếu gateway chưa bắt đầu. Dùng fake gateway call counter và player log để khẳng định operation thật.

### 7.5. Dây nối trong Bootstrap

Trong sản phẩm, cần một bootstrap owner tạo dependencies **sau khi đọc save thành công**:

```csharp
// Mảnh logic từ startup owner, không phải
// full MonoBehaviour/entrypoint.
var store = new JsonFileCampaignStore(
    Application.persistentDataPath);
SaveLoadStatus status = store.Load(
    out CampaignState loaded);

// Không tự xóa dữ liệu hỏng.
if (status == SaveLoadStatus.Failed)
{
    // Show recovery UI / support flow; không
    // Configure thành state mới rồi overwrite.
}
else if (status == SaveLoadStatus.RecoveredBackup)
{
    // Show recovered-warning flow, giữ backup an toàn.
}
else
{
    CampaignState state =
        status == SaveLoadStatus.NotFound
            ? new CampaignState()
            : loaded;

    CampaignTransitionCoordinator.Instance.Configure(
        store, new UnitySceneGateway(), state);
}
```

Không đặt đoạn logic này chạy lặp trên **mọi scene**. Chỉ bootstrap/load owner điều phối khởi tạo. Sau khi lưu/đọc thành công, nó có thể giữ session state và xử lý sửa game state theo một API riêng, tránh một scene giữ reference cũ.

### 7.6. Phân biệt “scene activated” và “level ready”

`AsyncOperation.isDone` cho biết Unity đã hoàn tất việc load scene ở mức engine; **không bảo đảm** network handshake, AI spawn, camera bind, input maps hay soundscape của Mine đã sẵn. Nếu game chỉ cho chơi sau những bước đó, cần một **post-activation readiness signal** có timeout chính sách và **chưa gỡ input lock** trước tín hiệu này.

Ở demo, `IsBusy=false` khi gateway callback thành công; coi đây là mốc **scene activation**, không tự gọi nó là “gameplay playable”. UI/QA phải kiểm readiness riêng trước khi kết luận toàn flow.

## 8. PlayMode: fake scene, fake store và kiểm thứ tự tích hợp

### 8.1. Vì sao dùng fakes?

Test `SceneManager.LoadSceneAsync` thật ở mỗi ca double-click sẽ tốn import/load, thay active scene và có thể phá fixture khác. Để kiểm logic nhận request và thứ tự Save/Load, tạo fake đáp ứng `ICampaignStore` và `ISceneGateway`. **Sau đó vẫn có vài test scene thật riêng** ở tầng tích hợp cao hơn.

Fake store giữ bản sao; fake scene gateway đếm số lần load và giả lập chờ vài frames.

```csharp
using System;
using System.Collections;
using System.IO;

public sealed class FakeCampaignStore : ICampaignStore
{
    public int Saves;
    public bool FailSave;
    public CampaignState LastSaved;

    public void Save(CampaignState state)
    {
        Saves++;
        if (FailSave)
            throw new IOException("Simulated disk-full error.");

        LastSaved = state.DeepCopy();
    }

    public SaveLoadStatus Load(out CampaignState state)
    {
        state = LastSaved?.DeepCopy();
        return state != null
            ? SaveLoadStatus.Primary
            : SaveLoadStatus.NotFound;
    }
}

public sealed class FakeSceneGateway : ISceneGateway
{
    public bool Available = true;
    public bool Success = true;
    public int WaitFrames = 2;
    public int Loads;
    public Action OnLoadStarted;

    public bool CanLoad(string path)
    {
        return Available;
    }

    public IEnumerator Load(
        string path, Action<bool> completed)
    {
        Loads++;
        OnLoadStarted?.Invoke();

        for (int i = 0; i < WaitFrames; i++)
            yield return null;

        completed(Success);
    }
}
```

Các fakes này nằm **trong test assembly**, không phải `Assets/Scripts` runtime của production. Tên `Saves` là số lần thử ghi, còn `LastSaved` là snapshot của lần ghi thành công. Test phải phân biệt **attempt count** và **commit success**.

### 8.2. `CampaignTransitionTests.cs`

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

public sealed class CampaignTransitionTests
{
    [UnityTest]
    public IEnumerator RapidRequests_LoadOnlyOnce()
    {
        var root = new GameObject("TestTransitionRoot");
        var coordinator =
            root.AddComponent<CampaignTransitionCoordinator>();
        var store = new FakeCampaignStore();
        var loader = new FakeSceneGateway
        {
            WaitFrames = 3
        };
        coordinator.Configure(
            store, loader, new CampaignState());

        const string Mine = "Assets/Scenes/Mine.unity";
        Assert.IsTrue(
            coordinator.TryCommitAndTravel(Mine));

        // Gọi lại cùng frame, trước bất kỳ yield nào.
        for (int i = 0; i < 4; i++)
            Assert.IsFalse(
                coordinator.TryCommitAndTravel(Mine));

        Assert.AreEqual(1, store.Saves);
        Assert.AreEqual(1, coordinator.StartedTransitions);
        Assert.AreEqual(4, coordinator.RejectedWhileBusy);

        for (int i = 0; i < 10 && coordinator.IsBusy; i++)
            yield return null;

        Assert.IsFalse(coordinator.IsBusy);
        Assert.AreEqual(1, loader.Loads);
        Assert.IsTrue(coordinator.LastTransitionSucceeded);

        Object.Destroy(root);
        yield return null;
    }

    [UnityTest]
    public IEnumerator SaveFailure_NeverStartsSceneLoad()
    {
        var root = new GameObject("TestTransitionRoot");
        var coordinator =
            root.AddComponent<CampaignTransitionCoordinator>();
        var store = new FakeCampaignStore
        {
            FailSave = true
        };
        var loader = new FakeSceneGateway();
        coordinator.Configure(
            store, loader, new CampaignState());

        bool accepted = coordinator.TryCommitAndTravel(
            "Assets/Scenes/Mine.unity");

        Assert.IsFalse(accepted);
        Assert.AreEqual(1, store.Saves);
        Assert.AreEqual(0, loader.Loads);
        Assert.AreEqual(0, coordinator.StartedTransitions);
        Assert.IsFalse(coordinator.IsBusy);
        StringAssert.StartsWith(
            "Save failed:", coordinator.LastError);

        Object.Destroy(root);
        yield return null;
    }

    [UnityTest]
    public IEnumerator GatewaySeesCommittedSnapshot()
    {
        var root = new GameObject("TestTransitionRoot");
        var coordinator =
            root.AddComponent<CampaignTransitionCoordinator>();
        var store = new FakeCampaignStore();
        var loader = new FakeSceneGateway();
        var state = new CampaignState();
        CampaignRules.TryCollect(state, "key-01");
        state.health = 70;

        bool savedBeforeLoad = false;
        loader.OnLoadStarted = () =>
        {
            savedBeforeLoad = store.LastSaved != null
                && store.LastSaved.health == 70
                && store.LastSaved.collectedItemIds
                    .Contains("key-01")
                && store.LastSaved.checkpointScene ==
                    "Assets/Scenes/Hub.unity";
        };

        coordinator.Configure(store, loader, state);
        Assert.IsTrue(coordinator.TryCommitAndTravel(
            "Assets/Scenes/Mine.unity"));

        for (int i = 0; i < 10 && coordinator.IsBusy; i++)
            yield return null;

        Assert.IsTrue(savedBeforeLoad);
        Assert.IsTrue(coordinator.LastTransitionSucceeded);
        Assert.AreEqual(1, loader.Loads);
        Assert.AreEqual("Assets/Scenes/Hub.unity",
            store.LastSaved.checkpointScene);

        Object.Destroy(root);
        yield return null;
    }

    [UnityTest]
    public IEnumerator UnknownScene_DoesNotSaveOrLoad()
    {
        var root = new GameObject("TestTransitionRoot");
        var coordinator =
            root.AddComponent<CampaignTransitionCoordinator>();
        var store = new FakeCampaignStore();
        var loader = new FakeSceneGateway();
        coordinator.Configure(
            store, loader, new CampaignState());

        Assert.IsFalse(coordinator.TryCommitAndTravel(
            "Assets/Scenes/Secret.unity"));
        Assert.AreEqual(0, store.Saves);
        Assert.AreEqual(0, loader.Loads);

        Object.Destroy(root);
        yield return null;
    }
}
```

### 8.3. Giới hạn của fixture PlayMode

- Mỗi test tạo root mới, phải hủy root và chờ một frame để `Instance`/subscriptions được dọn; nếu một test ném exception trước phần cleanup, fixture có thể còn tồn tại. **Trong production test suite**, dùng `[UnityTearDown]`/fixture owner để dọn trong mọi đường fail, thay vì chỉ `Object.Destroy` ở cuối happy path.
- `FakeSceneGateway` trả success nhưng **không gọi Unity SceneManager**; các tests này chỉ chứng minh behavior của coordinator.
- Đường save đồng bộ có thể chặn main thread nếu file lớn; bài chỉ dùng state nhỏ. Để test save async, cần state `Saving` và completion gate riêng; không thay Save bằng `async void` không có ownership.
- Không đặt `yield return new WaitForSeconds(5)` vô lý cho mỗi test. Giới hạn chờ **10 frames** trong ví dụ tránh treo, còn suite thực cần timeout báo lý do rõ.
- Nếu một gateway ném exception từ bên trong iterator hoặc **không bao giờ gọi callback**, coordinator mẫu có thể bị giữ `IsBusy`. Hợp đồng của gateway phải được củng cố bằng adapter bắt lỗi, watchdog và integration tests cho những tình huống đó trước sản xuất.
- Không trộn fake tests với test **scene thật** trong cùng fixture có statics không được reset. Chạy nhóm thật trên scene/test run riêng.

### 8.4. Một test giả lập scene gateway fail

Khi gateway trả `Success=false` sau khi đã bắt đầu coroutine, coordinator ghi `LastTransitionSucceeded=false` và `IsBusy=false`. **Không** tự chạy lại gateway ngay trong callback; `UnitySceneGateway` không thể bảo đảm một scene operation đã từng chạy có thể được hủy an toàn. Cho phép điều tra/fatal recovery theo chính sách ứng dụng, và chỉ cho Retry khi nguyên nhân/phase chứng minh operation đầu **chưa từng bắt đầu**.

## 9. Kiểm scene thật và vertical slice ngoài fakes

### 9.1. Build list là đầu vào của test

Trong **File > Build Settings** (hoặc **Build Profiles** tùy Unity version), bảo đảm có các scene:

```text
0: Assets/Scenes/Bootstrap.unity
1: Assets/Scenes/Hub.unity
2: Assets/Scenes/Mine.unity
```

Trong `Bootstrap`, tạo root `AppServices` chứa coordinator và initialization owner; giữ root đúng một instance. `Hub` có nút vào Mine, `Mine` có một marker để smoke test xác nhận scene và player initialization.

**Lưu ý:** `Application.CanStreamedLevelBeLoaded` kiểm liệu Unity có thể tìm built-in scene theo cấu hình build hiện hành. Trong Editor, điều kiện khác với player build đã đóng gói; luôn thử artifact cuối cùng. Nó không tự load Addressables remote scene theo address và không kiểm tính đúng của các component trong scene.

### 9.2. Một PlayMode test thật, chạy riêng

Khi muốn kiểm rằng `Mine` có thể được Unity tải và active, dùng một **isolated PlayMode suite** với scene nằm trong Build Settings. Test này **thay scene thực**, nên không trộn trong fixture giả lập có object không được persistent hoặc kỳ vọng state scene nguồn vẫn còn.

```csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class RealSceneLoadTests
{
    private const string Mine =
        "Assets/Scenes/Mine.unity";

    [UnityTest]
    public IEnumerator Mine_IsIncludedAndActivates()
    {
        Assert.IsTrue(
            Application.CanStreamedLevelBeLoaded(Mine),
            "Mine must be in the built-in scenes list.");

        AsyncOperation operation =
            SceneManager.LoadSceneAsync(
                Mine, LoadSceneMode.Single);

        Assert.IsNotNull(operation);

        // Scene activation không đồng nghĩa toàn bộ
        // AI/HUD/online services đã 'game ready'.
        while (!operation.isDone)
            yield return null;

        Assert.AreEqual(
            Mine, SceneManager.GetActiveScene().path);
    }
}
```

**Giới hạn:** tùy cấu hình Unity Test Framework và scene test runner, chuyển scene `Single` có thể hủy fixture chứa coroutine hoặc object phục vụ test. Khi triển khai, dùng runner/test fixture hỗ trợ scene transitions và điều phối teardown về scene test gốc; nếu không, chuyển ca này sang **player smoke harness** persistent và ghi kết quả riêng. Đừng coi `CanStreamedLevelBeLoaded=true` trong Editor là bằng chứng đầy đủ cho player.

### 9.3. Tình huống end-to-end đề xuất trên player

Từ **ứng dụng cài mới**:

1. Khởi động tại Bootstrap; repository `Load` báo `NotFound`, game hiển thị tùy chọn New Game.
2. Người chơi New Game, vào Hub, bắt đầu với 100 HP và chưa nhặt vật phẩm.
3. Nhặt `key-01`, xác nhận chỉ một bản ghi khi trigger/collider được gọi lặp.
4. Đến checkpoint ổn định, yêu cầu vào Mine. Trước khi bắt đầu scene operation phải save thành công.
5. Load scene Mine; đọc **active scene path** và readiness markers, xác minh player có UI/input đúng sau transition.
6. Tắt/khởi động lại ứng dụng bằng phương pháp kiểm thử phù hợp. `Load` phải khôi phục `key-01` và checkpoint được thiết kế.
7. Thử khi storage hết hoặc game không có quyền ghi; yêu cầu vào Mine phải bị chặn **trước** khi load nếu save là prerequisite bắt buộc.
8. Thử primary corrupt nhưng backup hợp lệ trong môi trường QA riêng; người dùng được thông báo phục hồi, không bị tự reset về game mới.

Test này chạm **gameplay prefab, collisions/triggers, UI, disk I/O, bootstrap, scene activation và platform build**, nên thuộc lớp chậm hơn. Nên chạy ít nhất trong release candidate và trên thiết bị đích; EditMode/PlayMode fake vẫn chạy thường xuyên trong PR để giữ tốc độ.

### 9.4. Phân biệt “scene activated” với “toàn bộ gameplay ready”

Sau `SceneManager.LoadSceneAsync` hoàn tất, Mine có thể vẫn đang:

- Instantiate player/Enemy prefabs.
- Load local/remote Addressables dependencies.
- Gắn Cinemachine camera, HUD, AudioMixer, input maps.
- Tính NavMesh/pathfinding dữ liệu lúc runtime.
- Đợi server/host xác nhận session multiplayer.

Nếu game chỉ cho điều khiển sau các bước này, thêm **readiness gate** và test mốc `Ready`, không mở khóa input chỉ vì `AsyncOperation.isDone`. Coordinator minh họa ở phần 7 chưa có readiness gate: đây là điểm cần mở rộng trong bài tích hợp sản xuất.

## 10. Fault injection: kiểm nhánh hỏng mà không phá save thật

### 10.1. Chuỗi lỗi bắt buộc

| Fault | Cách đưa lỗi vào môi trường test | Expected behavior |
| --- | --- | --- |
| Pickup trigger phát hai lần | Gọi `TryCollect` hai lần với cùng ID. | Một ID duy nhất, không cộng thưởng lặp. |
| Giá trị damage cực lớn | Test `int.MaxValue`. | Health clamp về 0, không overflow. |
| JSON thiếu trường bắt buộc | Ghi vào thư mục test `{}`. | Validator từ chối, không lặng lẽ khởi tạo checkpoint mặc định. |
| JSON sai version | `schemaVersion=99`. | Fail hoặc migration có kiểm; không đọc sai kiểu. |
| Primary corrupt, backup tốt | Save hai lần rồi phá primary test. | `RecoveredBackup`, báo phục hồi và bảo vệ backup. |
| Primary/backup cùng corrupt | Phá cả hai trong temp directory. | `Failed`, không overwrite. |
| Disk full/permission | Fake store ném `IOException`, hoặc chạy controlled device test. | Không gọi scene load, giữ Hub và báo lỗi. |
| Scene path không tồn tại | `Assets/Scenes/Secret.unity`. | Gate từ chối trước Save và trước scene load. |
| UI + gamepad cùng callback | Gọi 2 request cùng frame. | Một flow, một Save, một scene load. |
| Scene gateway trả lỗi | Fake callback `false`. | Coordinator ghi failure, không âm thầm coi pass. |
| Gateway không callback | Fake cố ý treo (isolated test). | Watchdog của production phải phát hiện; mẫu hiện tại chưa có. |
| Player bị background khi tải | Android Home/Resume test thật. | Không tự tạo operation thứ hai, state vẫn được kiểm. |
| App bị kill khi ghi | Kiểm thử process-kill có kiểm soát ngoài Editor suite. | Primary/backup recovery theo storage policy. |
| Scene load xong, HUD chưa sẵn | Readiness marker trì hoãn. | Không cho chơi trước ready nếu product contract yêu cầu. |
| Player scene thiếu trong build | Build profile thử thiếu Mine. | Build smoke/test chặn release, log scene path. |
| Addressables dependency mất mạng | Mock CDN/HTTP hoặc staging network fault. | Không vào scene phụ thuộc asset chưa sẵn; Retry riêng. |

**Không dùng test giả làm bằng chứng cho lỗi native thật.** Fake `IOException` chứng minh điều phối save → load phản ứng đúng, nhưng không chứng minh OS Android xử lý `File.Replace` sau power loss đúng trên mọi thiết bị.

### 10.2. Crash consistency và recovery phải có mốc

Để kiểm khôi phục sau crash:

```text
Checkpoint C1: primary hợp lệ -> save thành công
Checkpoint C2: primary mới, backup=C1
Inject crash/corruption theo test harness
Restart app
Load() -> Primary / RecoveredBackup / Failed
Hiển thị user-facing recovery status
Không ghi đè bản tốt trước khi user/flow xác nhận
```

Nếu app bị kill **trước khi save hoàn tất**, nó có thể chỉ khôi phục C1. Nếu save đã commit ổn định, có thể khôi phục C2. Quan trọng là **không có state “trông có vẻ thành công” nhưng dữ liệu thực không còn dùng được** mà bị che giấu. Thực nghiệm cuối phải dùng điều kiện filesystem/device thật, không chỉ một test mock.

### 10.3. Retry đúng pha, không chồng scene operations

```text
Idle -> Save attempt
          |
          +-- Error (no scene operation) -> retry Save
          |
          +-- OK -> LoadSceneAsync started
                        |
                        +-- Wait until done
                        |
                        +-- Finished -> scene readiness

Không có đường:
  LoadSceneAsync in progress -> Start another LoadSceneAsync
```

Để biết có thể Retry, đo riêng **`save committed?`** và **`native scene operation started?`**. Với `SceneManager`, không có `Cancel()` tổng quát; `StopCoroutine` chỉ ngừng đoạn code chờ, không chứng minh engine đã hủy việc tải scene. Một retry tự động sai có thể dẫn đến double activation/scene mismatch.

## 11. Tích hợp Unity Test Framework vào CI

### 11.1. Phân nhóm theo mức chi phí

| Sự kiện CI | Suite nên chạy | Gate |
| --- | --- | --- |
| **Pull request** | Domain EditMode, JSON temp I/O EditMode, coordinator fake PlayMode chọn lọc. | Không compile error; XML có tests và `failed=0`. |
| **Merge main** | Đầy đủ EditMode + PlayMode, built-in scene availability, desktop player build. | Tests hợp lệ, artifact tồn tại. |
| **Nightly** | Repeated transitions, controlled disk/network faults, memory/runtime scene tests. | Báo cáo failure trends và crash logs. |
| **Release candidate** | PC/Android builds, install/boot, save/restart/recovery smoke, scene flow. | Phê duyệt QA; không publish nếu thiết bị mục tiêu chưa được xác minh. |

CI cần **Unity Editor đúng version từ `ProjectVersion.txt`, package/test assemblies và license**, Android SDK/NDK/JDK nếu build mobile. Cache `Library` chỉ là tối ưu; chạy clean import theo chu kỳ để phát hiện phụ thuộc chưa commit.

### 11.2. Các lệnh batch chạy test

Ví dụ PowerShell trên runner có `UNITY_EDITOR_PATH` hợp lệ và working directory là project root; cấu hình cụ thể tùy Unity Editor/Test Framework version:

```powershell
$unity = $env:UNITY_EDITOR_PATH
$project = (Get-Location).Path
$reportDir = Join-Path $project "Artifacts/TestResults"

New-Item -ItemType Directory -Force -Path $reportDir |
    Out-Null

& $unity -batchmode `
    -projectPath $project `
    -runTests -testPlatform editmode `
    -testResults "$reportDir/editmode.xml" `
    -logFile "$reportDir/editmode.log"
if ($LASTEXITCODE -ne 0) {
    throw "EditMode runner failed."
}

& $unity -batchmode `
    -projectPath $project `
    -runTests -testPlatform playmode `
    -testResults "$reportDir/playmode.xml" `
    -logFile "$reportDir/playmode.log"
if ($LASTEXITCODE -ne 0) {
    throw "PlayMode runner failed."
}
```

**Tại sao không đặt `-nographics` cho mọi test?** Domain EditMode thường chạy không cần GPU, nhưng PlayMode scene/material/UI tests có thể cần graphics device. Chọn runner/headless options theo suite. Kiểm log thực tế, license, test assembly discovery và target; tránh giả định chỉ vì process thoát thành công thì test đã chạy.

### 11.3. Fail nếu XML report thiếu hoặc không có test

Với schema `<test-run>` của NUnit/Unity Test Framework hỗ trợ trong project, tạo điều kiện gate:

```powershell
function Assert-TestResult([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Missing test XML: $path"
    }

    [xml]$xml = Get-Content -LiteralPath $path -Raw
    $root = $xml.SelectSingleNode("/test-run")
    if ($null -eq $root) {
        throw "Unexpected test report format: $path"
    }

    $total = [int]$root.GetAttribute("total")
    $failed = [int]$root.GetAttribute("failed")
    if ($total -lt 1 -or $failed -ne 0) {
        throw "Tests missing or failed: $path"
    }
}

Assert-TestResult "$reportDir/editmode.xml"
Assert-TestResult "$reportDir/playmode.xml"
```

Ngoài `total` và `failed`, pipeline release nên kiểm `result`, `skipped/inconclusive`, minimum required tests và danh sách test names để tránh cả suite bị skip. XML format/flags có thể khác theo package, nên xác minh bằng **report thật của Unity version đang dùng** và cập nhật parser. Không đánh dấu **Pass** khi báo cáo thiếu hoặc chạy **0 tests**.

### 11.4. Artifact của một lần chạy

```text
Artifacts/TestResults/
├── editmode.xml
├── editmode.log
├── playmode.xml
├── playmode.log
├── player-smoke-windows.json
├── player-smoke-android.json
└── test-manifest.json
```

Manifest nên ghi **commit SHA, build ID, Unity Editor version, platform, package versions, suite counts, thời điểm UTC và các scene được test**. Không upload `Application.persistentDataPath` của người dùng hoặc file chứa thông tin cá nhân vào CI artifacts. Với Android device farm, nếu thu screenshot/logcat, phải kiểm redaction và quyền truy cập.

## 12. Phát hiện flaky tests, leak và thiếu khả năng tái hiện

### 12.1. Flaky test không phải feature hợp lệ

Nguyên nhân hay gặp:

- Dựa `Time.deltaTime`/`WaitForSeconds` quá chính xác thay vì state hoàn tất.
- Test PlayMode nhận event từ game object của test trước do listener không unsubscribe.
- Test dùng một file save cố định và bị chạy song song.
- Một coroutine vẫn còn chạy khi test tiếp theo bắt đầu.
- Test scene load làm thay active scene của test khác.
- Device storage/network cache còn dữ liệu của lần trước.

Giải pháp:

1. **Test chờ điều kiện** có timeout, không chờ một thời gian bất kỳ rồi đoán kết quả.
2. Fixture tạo/dọn object, temp directory và fake riêng; tránh static singleton rò.
3. Dùng deterministic seed/clock khi kiểm gameplay random hoặc cooldown.
4. Chạy từng suite cả **độc lập** và **toàn bộ theo thứ tự ngẫu nhiên** để tìm phụ thuộc.
5. Retry vì lỗi hạ tầng phải ghi lại lần fail/owner; không “chạy lại đến xanh” rồi xóa bằng chứng.
6. Test có nguy cơ thay scene hoặc kill process chạy ở harness riêng, tránh làm hỏng các tests không liên quan.

### 12.2. Kiểm memory/scene leak

Sau **10–20 lần** Hub → Mine → Hub:

- Chỉ còn **một coordinator root** và số listener ổn định.
- Không tăng đều số GameObjects cũ từ Hub/Mine.
- Không còn `AsyncOperationHandle`/Addressables instances của scene đã unload nếu game dùng remote assets.
- Không có `GC.Alloc` tăng theo mỗi request do test/event hooks.
- Graphics/native memory ổn định sau warmup; phân biệt cache pooling với leak theo chu kỳ.
- Save folder không mọc vô hạn file `.tmp` do thao tác ghi hỏng lặp.

Tầng kiểm này khác với test domain: **logic đúng** không chứng minh không rò bộ nhớ hay có frame pacing tốt ở Android.

### 12.3. Thời gian kiểm thử cũng cần ngân sách

Đo **duration p50/p95** cho EditMode, PlayMode và player smoke, tỷ lệ fail theo nguồn:

| Nguồn lỗi | Dấu hiệu | Chủ sở hữu xử lý |
| --- | --- | --- |
| **Product/gameplay** | Assertion số item/máu/save result sai. | Gameplay developer. |
| **Serialization/storage** | JSON invalid/migration/File.Replace/permission. | Save system owner + platform QA. |
| **Scene flow** | Duplicate load/callback hoặc scene not in build. | App/scene architecture owner. |
| **Infrastructure** | Unity license timeout, CI runner thiếu SDK/disk, artifact upload lỗi. | CI/release owner. |
| **Flaky fixture** | Pass/fail tùy thứ tự/frame timing, temp folder conflict. | Test owner; không tắt gate vô thời hạn. |

Mỗi báo cáo nên phân biệt **test assertion failed** với **runner không tạo XML**, và **player boot failed** với **scene load logic failed**. Phân loại đúng giúp sửa tại điểm gần nguyên nhân, thay vì đổi code gameplay chỉ vì CI runner hết dung lượng đĩa.

## 13. Ma trận 26 ca kiểm thử tổng hợp

Ma trận này là **kế hoạch test**, không phải báo cáo rằng chúng đã được chạy trên một dự án Unity thật. Mỗi ca nêu tầng phù hợp và điều kiện pass/fail; chọn ít nhất một ca end-to-end trên build phát hành trước khi tuyên bố luồng save/scene hoạt động với người chơi.

| Mã | Tầng | Điều kiện/đầu vào | Kỳ vọng |
| --- | --- | --- | --- |
| **G01** | EditMode | Nhặt `key-01` một lần. | `TryCollect=true`; đúng một ID. |
| **G02** | EditMode | Nhặt cùng `key-01` hai lần. | Lần 2 trả false; không duplicate/reward lặp. |
| **G03** | EditMode | ID rỗng/whitespace. | Không thêm item. |
| **G04** | EditMode | Damage lớn hơn health. | Health = 0, không âm. |
| **G05** | EditMode | Damage = `int.MaxValue`. | Không overflow. |
| **G06** | EditMode | Heal khi health gần max. | Health ≤ 100. |
| **G07** | EditMode | DeepCopy rồi sửa danh sách gốc. | Snapshot không bị thay theo. |
| **G08** | EditMode | Checkpoint ngoài allowlist. | Validator từ chối. |
| **S01** | EditMode | Không có save file. | `NotFound` và state null. |
| **S02** | EditMode | JSON hợp lệ có key, health, checkpoint. | Round-trip `Primary` giữ dữ liệu. |
| **S03** | EditMode | Schema version 99. | Load/validation từ chối hoặc migration có test. |
| **S04** | EditMode | Primary corrupt, backup hợp lệ. | `RecoveredBackup` giữ state trước đó. |
| **S05** | EditMode | Cả primary/backup corrupt. | `Failed`; không reset save âm thầm. |
| **S06** | EditMode | Không có quyền ghi/disk full. | Save báo lỗi; primary cũ còn theo chính sách. |
| **S07** | EditMode | Hai test folders/slots riêng. | Không chồng chéo dữ liệu. |
| **T01** | PlayMode fake | 5 request cùng frame. | Một Save, một scene gateway Load, bốn bị từ chối. |
| **T02** | PlayMode fake | Save ném `IOException`. | Không gọi loader, trạng thái Busy được gỡ. |
| **T03** | PlayMode fake | Fake gateway ghi nhận store snapshot khi Load. | Save có trước Load; đúng key/health/checkpoint. |
| **T04** | PlayMode fake | Scene không nằm trong allowlist. | Không Save, không Load. |
| **T05** | PlayMode fake | Gateway callback false. | `LastTransitionSucceeded=false`, không coi scene ready. |
| **T06** | PlayMode fake | Request mới khi Busy=true. | Request sau không ghi lại save/khởi động loader. |
| **T07** | PlayMode isolated | Mine có trong built-in build list. | `CanStreamedLevelBeLoaded=true` và active scene đúng khi load xong. |
| **P01** | Player smoke | Cài mới, pickup, save, restart app. | Dữ liệu phục hồi, scene/bootstrap và input đúng. |
| **P02** | Player smoke | Android app pause/resume giữa load. | Không duplicate scene; trạng thái nhất quán. |
| **P03** | Player smoke | Lặp Hub → Mine → Hub 20 lượt. | Không duplicate singleton/listeners, không leak tăng đều. |
| **P04** | Player smoke | Release artifact Android thiếu scene/invalid storage. | Không phát hành; ghi bằng chứng lỗi đúng platform. |

### 13.1. Một test case phải có chủ sở hữu

Với mỗi mã, quy định:

- **Input fixture:** item ID, scene path, save JSON hoặc fake outcome chính xác.
- **Assertion:** số lần gọi, giá trị state và status/error code; không chỉ nhìn màn hình “có vẻ đúng”.
- **Teardown:** hủy GameObjects/subscriptions, dọn temp directory, reset static state và cache kiểm thử theo policy.
- **Evidence:** XML test result/stack trace/log, Unity version, build ID và platform.
- **Owner & priority:** test nào là merge gate, nightly hay release gate; ai sửa khi nó fail.

### 13.2. Kiểm độ phủ thực chất thay vì đếm số test

Một suite có 200 assertions chỉ kiểm `CampaignRules.TryCollect` vẫn không bao phủ **save corrupt** hoặc **scene transition race**. Dùng **bảng liên hệ requirement → test case → tầng → artifact evidence**; xem cả những điều **không thể kiểm bằng unit test** như Android storage lifecycle, app background và shader/scene readiness.

## 14. Bài thực hành: viết và đánh giá bộ test cho Beacon Mine

**Bối cảnh giả định:** nhóm phát triển game Unity `Beacon Mine` cho Windows và Android. Người chơi ở Hub, nhặt `key-01` và `gem-02`, đi đến Mine qua `CampaignTransitionCoordinator`. Hai scene nằm trong player build; phiên bản save schema là **1**, health giới hạn **0–100**. Chỉ sử dụng các dữ kiện dưới đây, không suy thêm số liệu từ dự án thật.

### 14.1. Dữ liệu các ca độc lập

| Ca | Dữ kiện |
| --- | --- |
| **A — Gameplay** | State mới có health **80**, chưa có item. Nhặt `key-01` **2 lần**, `gem-02` **1 lần**; sau đó nhận damage **35** và heal **20**. |
| **B — Snapshot ownership** | Sau A, tạo `DeepCopy` rồi sửa health của **state gốc** thành **10**, đồng thời thêm `bonus-03` vào list gốc. |
| **C — Backup** | Hai lần Save riêng: bản C1 health **80**, item {`key-01`}; bản C2 health **50**, items {`key-01`, `gem-02`}. Cả hai checkpoint là Hub. Sau C2, primary bị làm hỏng; backup vẫn hợp lệ. |
| **D — Burst transition** | Trên coordinator chưa Busy, **6 request** cùng frame muốn vào Mine; fake store thành công, fake loader mất **4 frames** rồi trả success. |
| **E — Save failure / Retry** | Lần thử đầu FakeCampaignStore ném `IOException`. Sau khi thay backend thành công, người dùng thử lại **một lần** trước scene operation; fake gateway trả success. |
| **F — CI report** | EditMode phát hiện **31 tests**: 30 passed, 1 failed. PlayMode phát hiện **14 tests**: 14 passed. Windows và Android test builds giả định đều tạo được file. |
| **G — CI duration** | Setup/checkout/import cho test job: **10 phút**; EditMode **4 phút**; PlayMode **7 phút**; Windows build **13 phút**, Android build **19 phút**. |
| **H — Build resources** | Có **hai runner build độc lập** và đủ license. Thời gian 13/19 phút **đã bao gồm** overhead import/setup riêng của build jobs; sau test gate có thể chạy hai build jobs đồng thời. |
| **I — Storage peak** | Theo phép tính mô phỏng: primary 12 KiB, backup 12 KiB, staging đang ghi tối đa 12 KiB. Bỏ qua filesystem overhead, journaling và cache. |
| **J — Checkpoint** | Save ở Hub phải giữ `checkpointScene=Assets/Scenes/Hub.unity` cho tới khi Mine đã xác nhận readiness và checkpoint owner commit checkpoint mới. |

**Độc lập:** A/B thuộc cùng chuỗi trạng thái gameplay, nhưng C là **một lịch sử save độc lập**, D/E là **hai run transition độc lập**, F là báo cáo CI giả định, G/H là phép tính lịch chạy, I là mô hình dung lượng. Không cộng counters của D với E, không lấy backup C làm kết quả từ A.

### 14.2. Yêu cầu người học

1. Viết test NUnit cho A. Sau 3 pickup attempts, có bao nhiêu item IDs khác nhau? Health cuối là bao nhiêu? Kiểm behavior khi nhặt trùng.
2. Với B, state đã snapshot có health và list gì? Làm sao test phát hiện fake store lưu **tham chiếu** thay vì bản sao?
3. Với C, `Load(out state)` nên trả `SaveLoadStatus` nào? Health và danh sách items khôi phục là gì? Có được tự Save đè ngay sau phục hồi không?
4. Với D, có bao nhiêu requests được nhận, bao nhiêu bị chặn, bao nhiêu Save/Load được thực hiện? Khi fake loader chưa callback, `IsBusy` là gì?
5. Với E, nêu thứ tự events và kết quả của lần đầu/lần Retry; có được gọi `LoadSceneAsync` ở lần Save lỗi không?
6. Với J, tại sao `checkpointScene` chưa tự chuyển sang Mine ngay khi bấm nút? Nếu Mine load xong nhưng HUD/Player chưa sẵn, có nên commit checkpoint mới?
7. Với F, có tổng bao nhiêu tests, bao nhiêu pass/fail? Có được đánh `release gate PASS` vì cả hai builds đã tạo artifact và PlayMode xanh không?
8. Với G/H, tính thời gian **tuần tự** nếu chạy setup+EditMode+PlayMode+Windows+Android, và thời gian nếu sau gate hai build jobs chạy **song song**. Tiết kiệm bao nhiêu phút, bao nhiêu phần trăm so với tuần tự?
9. Với I, tính số KiB tồn tại ở đỉnh khi cả primary, backup và staging cùng có mặt. Nó có phải dung lượng thực trên Android không?
10. Chọn **ít nhất 10 cases** trong ma trận phần 13 để lập PR gate, main gate và release gate; giải thích tại sao có ít nhất một smoke test không thể thay bằng fake.
11. Thiết kế test báo lỗi “Save failed but scene loaded” với **expected, actual, fake trace, stack/log và build ID**. Nó thuộc tầng nào?
12. Nêu quy trình xử lý khi CI không xuất `editmode.xml` mặc dù command trả exit code 0. Có nên tự ghi `total=0, failed=0, PASS` không?

### 14.3. Đáp án tự đối chiếu

**A — Gameplay.** Chỉ **2 item IDs duy nhất**: `key-01` và `gem-02`; lần nhặt `key-01` thứ hai trả false. Health: `80−35+20=65`, nằm trong 0–100. Một test tốt kiểm cả giá trị trả về và số entries, không chỉ health.

**B — Snapshot ownership.** Snapshot trước khi sửa vẫn có health **65**, items {`key-01`, `gem-02`}. State gốc mới là health **10**, items có thêm `bonus-03`. Test `DeepCopy_SeparatesListOwnership`/fake store `LastSaved` phải phát hiện khi snapshot list bị đổi theo state gốc.

**C — Backup.** Với primary C2 đã bị corrupt và backup là C1 hợp lệ, `Load` trả **`RecoveredBackup`**; health **80**, items chỉ có `key-01`, checkpoint Hub. Không tự Save khi chưa có recovery policy vì có thể **ghi đè bản backup tốt** bằng bản primary hỏng.

**D — Burst.** Có **1 request accepted**, **5 rejected**, **1 Save** thành công và **1 fake gateway Load**. Trong lúc fake gateway chờ 4 frames, `IsBusy=true`; sau callback success, `IsBusy=false`. Không có căn cứ nói native Unity đã load scene thật vì đây là fake.

**E — Save retry.** Lần đầu: khóa → store.Save ném IOException → trả false → gỡ Busy → **0 scene loads**. Lần tiếp: khóa → Save thành công → gateway.Load một lần → callback success. **Không cộng** số Save/Load ở D vào E.

**J — Checkpoint.** Hub còn là checkpoint bền vững khi di chuyển đang diễn ra. Chỉ khi Mine đã qua activation **và** các readiness requirements bắt buộc (nếu có), checkpoint owner mới cân nhắc commit checkpoint Mine, với test cho transaction tương ứng.

**F — Release.** Tổng `31+14=45 tests`, **44 pass, 1 fail**. **Release gate FAIL**, dù Windows/Android build artifact tồn tại và PlayMode 14/14 pass. Cần xem test failure, sửa và chạy lại đúng commit; nếu thiếu báo cáo, đó còn là lỗi bằng chứng.

**G/H — Thời gian.** Chạy tuần tự:

\[
T_{\mathrm{serial}}=10+4+7+13+19=53\ \mathrm{phút}.
\]

Sau gate chạy hai builds song song:

\[
T_{\mathrm{parallel}}=10+4+7+\max(13,19)=40\ \mathrm{phút}.
\]

Tiết kiệm **`53−40=13 phút`**, khoảng **`13/53×100≈24,5%`**. Đây là thời gian theo **giả định hai runner và hai build durations đã tính setup**, không phải benchmark hoặc cam kết tốc độ CI thực.

**I — Storage.** Mô hình `12+12+12=36 KiB` ở đỉnh, bỏ qua extra file system/cache. Nó **không** là mức RAM/VRAM, cũng không chứng minh điện thoại cần chính xác 36 KiB disk trong điều kiện write/replace/crash thực tế.

**Câu 10–12.** Một bộ PR gate nên bao gồm G01–G08, S01–S05 và T01–T04 hoặc tập tương đương; release gate cần P01/P02/P04 và smoke thật. “Save failed but scene loaded” thuộc **PlayMode integration** với fake store và fake gateway, theo dõi **`Save attempted -> IOException -> Loader.Load count = 0`**. Không có XML hoặc `total=0` thì **test evidence missing → FAIL**, tuyệt đối không tự sinh một report giả xanh.

## 15. Lỗi thường gặp khi viết bộ kiểm thử tích hợp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Một test pass khi chạy lẻ, fail khi chạy suite | Static state/listener, fake hoặc save path dùng chung. | Per-test fixtures, teardown và tách temp directory. |
| EditMode test báo MissingReference | Test giữ `GameObject` đã destroy hoặc dùng Unity Editor API ở runtime assembly. | Tách domain thuần và test references đúng. |
| Save test xóa nhầm dữ liệu thật | Dùng `persistentDataPath` chung hoặc cleanup path suy đoán. | GUID temp directory riêng, kiểm đường dẫn trước delete. |
| JSON parse thành object nhưng state vô lý | Không validate schema/required fields. | `CampaignValidator` sau mọi deserialization. |
| Save hỏng bị coi là New Game | Không phân biệt `NotFound` với `Failed`. | Trả enum trạng thái, UI xử lý riêng. |
| Backup hợp lệ bị mất sau một lần Save mới | Save tiếp khi primary corrupt, backup bị overwrite. | Recovery flow bảo vệ backup trước khi resume writes. |
| Test File.Replace fail trên thiết bị | API/filesystem/permission không hỗ trợ theo giả định. | Platform-specific storage strategy và device tests. |
| Test save “pass” dù state đã thay sau ghi | Fake store giữ reference, không copy snapshot. | DeepCopy khi Save/Load; test mutation sau commit. |
| Đổi scene hai lần do Start/Submit | State guard đặt sau coroutine/yield hoặc mỗi button tự load. | Lock đồng bộ ở một coordinator, test burst requests. |
| Save thất bại nhưng game vẫn vào Mine | Scene load chạy từ callback khác ngoài transaction. | Tất cả routes qua `TryCommitAndTravel`, assert load count=0. |
| Scene path load được Editor, lỗi trong build | Không đưa vào Build Settings/Profiles hoặc sai path. | Kiểm build list và player smoke trên artifact. |
| PlayMode tests tự hủy fixture | `LoadSceneMode.Single` unload root không persistent. | Test scene riêng/persistent harness, isolate real scene suite. |
| Test coroutine treo ở CI | Gateway không callback, thiếu timeout/watchdog. | Adapter contract rõ, watchdog và bounded waits. |
| Nút Retry khiến tải scene hai lần | Tưởng `StopCoroutine` là cancel native operation. | Retry chỉ khi chưa bắt đầu scene load. |
| Scene active nhưng game chưa chơi được | Spawn/HUD/Addressables chưa ready. | Post-activation readiness gate và test markers. |
| Test phủ ít nhưng báo coverage cao | Chỉ test gameplay rules, bỏ storage/scene/platform. | Requirement-to-test matrix theo tầng. |
| XML thiếu nhưng CI vẫn xanh | Chỉ kiểm process exit hoặc bỏ `-testResults`. | Bắt buộc report tồn tại, `total>0`, status phù hợp. |
| Android save/restart khác Editor | Permission, lifecycle, storage filesystem khác. | Smoke trên thiết bị và kiểm restore theo app version. |
| RAM tăng sau test transitions | Singleton/listeners/Addressables handles chưa dọn. | Repeat tests + Memory Profiler, teardown/lifetime ownership. |
| Test time quá lâu do chạy mọi case qua scene thật | Thiếu phân tầng unit/fake/integration. | Chuyển logic vào EditMode, fake flow ở PlayMode, ít smoke thật. |

## 16. Checklist nghiệm thu bộ kiểm thử

### Kiến trúc và domain

- [ ] Gameplay state là dữ liệu serializable có schema và copy contract rõ; không phụ thuộc GameObject nếu không cần.
- [ ] Collect/Damage/Heal/validation có test idempotence, boundary, null/invalid inputs và version.
- [ ] Không có test dùng chung mutable static state hoặc reliance vào thứ tự chạy NUnit.
- [ ] Game save checkpoint ổn định, không tự ghi target scene thành checkpoint trước readiness.

### Save và phục hồi

- [ ] Repository nhận storage path qua injection; test dùng temp dir GUID, không chạm save người dùng.
- [ ] Có test first launch, round-trip, invalid schema, corrupt primary, recovered backup và both corrupt.
- [ ] Không đồng nhất `NotFound` với `Failed`; recovery flow không tự ghi đè backup tốt.
- [ ] Save có temp+backup policy kiểm trên OS mục tiêu; không tuyên bố crash-safe khi chưa thử process-kill/device.
- [ ] Fake store ghi snapshot copy và có thể ném lỗi kiểm flow.

### Chuyển scene

- [ ] Tất cả routes trong vertical slice qua một coordinator; đặt `IsBusy=true` trước coroutine/yield.
- [ ] Save phải thành công mới tạo scene operation; có test assert counter/gọi theo thứ tự.
- [ ] Fake scene gateway kiểm double-click, unavailable scene, success/failure callback và không thay scene thật.
- [ ] Scene thực có trong build, kiểm trên player build thay vì chỉ trong Editor.
- [ ] Không retry native `LoadSceneAsync` khi operation đầu chưa xác định đã hoàn tất.
- [ ] Có teardown/singleton ownership, UI/input lock và post-activation readiness contract khi game cần.

### Chạy test và phát hành

- [ ] EditMode/PlayMode assemblies được cấu hình đúng, test runner nhận ra tests.
- [ ] CI có XML reports, minimum test count, fail conditions, Unity logs và build metadata.
- [ ] Có fault injection cho save/scene và ít nhất một player smoke về pickup → save → scene → restart.
- [ ] Có Android/Windows validation về storage, pause/resume, scene list và performance/frame/memory.
- [ ] Rerun test flakiness được ghi lại, không dùng retry để giấu assertion fail.
- [ ] Không coi `COMPLETED` của việc soạn tài liệu, test fake pass hay build output hiện diện là bằng chứng production đã QA.

**Kết luận:** bộ kiểm thử tốt không chỉ hỏi *“code có chạy không?”* mà hỏi **“nếu dữ liệu hoặc một bước trong chuỗi gặp lỗi, game có giữ đúng hợp đồng không?”**. Tách luật gameplay để kiểm nhanh, dùng repository injectable để kiểm file thật mà không làm hại dữ liệu, dùng fake gateway để chứng minh save-before-load và chống chuyển cảnh trùng; cuối cùng kiểm scene và lưu/khôi phục trên **player build ở thiết bị đích**.

## Tài liệu tham khảo chính thức

- [Unity Test Framework — Manual](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/index.html): EditMode, PlayMode, NUnit và `UnityTest`.
- [Unity Test Framework — Command Line](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/reference-command-line.html): `-runTests`, `-testPlatform`, `-testResults` theo package version.
- [Unity Scripting API — JsonUtility](https://docs.unity3d.com/ScriptReference/JsonUtility.html): serialization JSON cho các type được Unity hỗ trợ.
- [Unity Scripting API — Application.persistentDataPath](https://docs.unity3d.com/ScriptReference/Application-persistentDataPath.html): nơi lưu dữ liệu ứng dụng theo nền tảng.
- [Unity Scripting API — SceneManager.LoadSceneAsync](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.LoadSceneAsync.html): tải scene bất đồng bộ và mode.
- [Unity Scripting API — AsyncOperation](https://docs.unity3d.com/ScriptReference/AsyncOperation.html): `isDone`, `progress`, `allowSceneActivation`.
- [Unity Scripting API — Application.CanStreamedLevelBeLoaded](https://docs.unity3d.com/ScriptReference/Application.CanStreamedLevelBeLoaded.html): xác nhận built-in scene availability.
- [Unity Scripting API — Object.DontDestroyOnLoad](https://docs.unity3d.com/ScriptReference/Object.DontDestroyOnLoad.html): giữ bootstrap services qua scene load.
- [Unity Manual — Script compilation / Assembly Definition Files](https://docs.unity3d.com/Manual/ScriptCompilationAssemblyDefinitionFiles.html): tách assemblies/runtime/test.
- [Unity Manual — Command-line arguments](https://docs.unity3d.com/Manual/EditorCommandLineArguments.html): chạy Editor ở batch mode và log.
- [Unity Manual — Build Settings](https://docs.unity3d.com/Manual/BuildSettings.html): cấu hình các scene trong player build.
- [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html): CPU, GC, memory và frame spikes trong build thật.
- [NUnit Documentation](https://docs.nunit.org/): attributes `Test`, `TestCase`, `SetUp`, `TearDown` và assertions.

> **Lưu ý kỹ thuật:** đoạn C# là mẫu kiến trúc để học và kiểm thử, **chưa được compile hoặc chạy với một Unity project cụ thể**. `File.Replace`, Unity Test Framework XML schema/CLI options, Build Profiles và scene runner lifecycle có thể khác theo Unity Editor, package, OS và thiết bị. Khi đưa vào production, bổ sung teardown bảo đảm, watchdog/gateway exception safety, readiness gate, storage recovery policy, migration tests và kiểm đúng trên player build trước khi phát hành.
