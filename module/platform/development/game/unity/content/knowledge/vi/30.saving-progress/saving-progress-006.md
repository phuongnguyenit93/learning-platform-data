# Quản lý phiên bản và nâng cấp dữ liệu lưu cũ

> **Chương:** Lưu tiến trình  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phiên bản ứng dụng**, **phiên bản định dạng save** và **phiên bản nội dung/gameplay**; biết khi nào phải nâng cấp dữ liệu cũ.
2. Thiết kế dữ liệu lưu ổn định: có `version`, định danh scene/quest/vật phẩm bền vững, dữ liệu thuần thay vì tham chiếu trực tiếp `GameObject`.
3. Viết chuỗi **migration v1 → v2 → v3** bằng C# và `JsonUtility`, giữ dữ liệu có ý nghĩa, gán mặc định có chủ đích cho trường mới.
4. Kiểm tra schema và giá trị, từ chối save đến từ **phiên bản tương lai**, phân biệt dữ liệu lỗi với trường cũ chưa tồn tại.
5. Thiết kế quy trình nạp/ghi file có **hai save slot và file tạm** nhằm giảm rủi ro mất toàn bộ tiến trình khi ứng dụng dừng bất ngờ.
6. Xử lý tương thích scene, prefab, quest, inventory, Addressables, save cloud và khi phát hành bản cập nhật.
7. Kiểm thử migration bằng NUnit, thực hành khôi phục dữ liệu của người chơi cũ và xác minh trên build/thiết bị đích.

## 1. Vì sao nâng cấp game có thể làm save cũ hỏng?

Giả sử phiên bản đầu của game lưu **chỉ số scene**, HP và tiền vàng:

```json
{"version":1,"levelIndex":1,"health":70,"gold":12}
```

Ở bản tiếp theo, đội phát triển đổi thứ tự scene trong Build Settings, bổ sung giới hạn HP và bắt đầu lưu **định danh màn chơi**. Ở bản nữa, đổi tên `health` thành `currentHp`, `gold` thành `coins` và thêm tọa độ nhân vật. Nếu chỉ gọi `JsonUtility.FromJson<SaveV3>(jsonCu)`, Unity có thể bỏ qua các field không nhận diện và để **giá trị mặc định** cho field mới. Người chơi bỗng có HP bằng 0, mất tiền hoặc xuất hiện sai map.

**Migration** là phép chuyển một bản ghi theo schema cũ sang schema hiện hành, với quy tắc rõ ràng và có thể kiểm thử. Nó khác với **save/load** thông thường: load đọc trạng thái đã được lưu; migration giải thích **ý nghĩa của trạng thái được tạo từ những phiên bản cũ**.

| Thay đổi khi phát hành | Nguy cơ với save | Hướng xử lý |
| --- | --- | --- |
| Đổi tên `gold` → `coins` | JSON cũ không có `coins`; nhận 0. | Migration sao chép giá trị sang tên mới. |
| `levelIndex = 1` không còn là màn cũ | Load nhầm màn do thứ tự scene thay đổi. | Ánh xạ chỉ số lịch sử sang **scene ID ổn định**. |
| Bổ sung `maxHp` | Không có dữ liệu để kiểm tra HP hiện tại. | Quy tắc mặc định theo bản cũ, ví dụ 100; lưu rõ giả định. |
| Bổ sung vị trí nhân vật | Save cũ không có tọa độ. | Đánh dấu `hasPlayerPosition = false`, spawn tại checkpoint mặc định của màn. |
| Bỏ một quest/item/scene khỏi nội dung mới | ID trong save không còn được hệ thống biết tới. | Bảng thay thế/compensation hoặc báo không tương thích, không xóa tiến trình âm thầm. |
| Thêm class `MonoBehaviour`/thay cấu trúc prefab | Save cũ chỉ có dữ liệu, nhưng áp vào object mới phải đúng thứ tự. | Nạp scene/prefab mới trước, rồi chuyển data qua adapter sau migration. |

Một game phát hành trên nhiều thiết bị còn phải đối mặt với **người chơi bỏ qua nhiều bản cập nhật**: save từ v1 có thể được mở trực tiếp bởi binary v3. Migration không được dựa vào giả định “mọi người đều đã chạy v2 ít nhất một lần”.

## 2. Phân biệt các loại phiên bản và trách nhiệm

| Khái niệm | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| **App/build version** | `1.4.2` | Đây là bản thực thi nào? Gồm code, package, scene và cấu hình build nào? |
| **Save schema version** | `1`, `2`, `3` | Tệp dữ liệu được ghi theo cấu trúc nào? |
| **Content/catalog version** | `season-02`, `chapter-pack-3` | Nội dung nào có thể được tham chiếu từ save? |
| **Save revision/generation** | `17`, `18` | Đây là lần ghi hợp lệ thứ mấy để chọn giữa hai bản sao? |

Một lần nâng bản game không nhất thiết thay schema save; đổi giao diện HUD có thể vẫn giữ schema v3. Ngược lại, khi refactor inventory, **một bản app mới** có thể phải nâng schema dù nội dung chơi không đổi. **Revision** chỉ dùng chọn bản save mới hơn, không phải schema version.

### Mô hình xử lý chuẩn

```mermaid
flowchart TD
    A[Đọc file save] --> B{JSON và version hợp lệ?}
    B -->|Không| X[Quarantine / báo lỗi / thử bản dự phòng]
    B -->|Có| C{version so với CurrentVersion}
    C -->|Mới hơn| F[Không ghi đè: yêu cầu bản game phù hợp]
    C -->|Bằng| V[Validate Save hiện hành]
    C -->|Cũ hơn| M[Chạy v1→v2→v3 theo thứ tự]
    M --> V
    V -->|Đạt| D[Load scene và khôi phục gameplay]
    V -->|Không đạt| X
    D --> E[Save mới: chỉ ghi schema v3]
```

**Đường một chiều:** đọc được v1/v2 và nâng trong **bộ nhớ**; lần ghi tiếp theo chỉ ghi **v3**. Không cần và thường không nên lập tức ghi đè file cũ sau khi chỉ vừa đọc nó: trước hết phải xác minh scene/prefab/quest có thể khôi phục.

## 3. Thiết kế dữ liệu lưu tránh phụ thuộc Unity scene

Dữ liệu lưu dài hạn nên là **DTO — Data Transfer Object** gồm những giá trị có ý nghĩa cho gameplay: chuỗi ID, số, cờ, danh sách dữ liệu thuần và tọa độ. Hạn chế lưu tham chiếu tới `GameObject`, `Transform`, `MonoBehaviour`, `UnityEngine.Object` trực tiếp như một lời hứa có thể khôi phục qua các bản build.

| Nên lưu | Vì sao | Không nên dựa vào |
| --- | --- | --- |
| `sceneId = "cave"` | ID logic ổn định khi reorder Build Settings. | `SceneManager.GetActiveScene().buildIndex` như khóa vĩnh viễn. |
| `itemId = "potion_small"` + số lượng | Inventory tái tạo từ catalog vật phẩm hiện tại. | Tên UI có thể dịch, đường dẫn asset hoặc index mảng tùy ý. |
| `questId = "open_north_gate"` + trạng thái | Quest manager biết cách khôi phục theo ID. | Thứ tự `Quest[]` hiện tại. |
| `currentHp`, `maxHp`, `coins` | Các con số đơn giản, dễ kiểm tra. | Trạng thái của UI Slider/Animator là nguồn sự thật. |
| `hasPlayerPosition` và `Vector3` | Phân biệt vị trí cũ có thật với mặc định `(0,0,0)`. | Dùng Vector3.zero để suy “không có vị trí”. |

**Đặc điểm quan trọng của `JsonUtility`:** serializes **fields** của các class/struct `[Serializable]` đáp ứng quy tắc serializer Unity; không phải JSON mapper tổng quát. Nó không serialize `Dictionary<TKey,TValue>` thông thường, property C# tự động hay cấu trúc polymorphic tùy ý như các thư viện JSON đầy đủ. Với inventory dạng dictionary, nên lưu danh sách các entry `{itemId, count}` rồi tạo lookup khi chạy.

Khi cần schema phức tạp, có thể chọn serializer khác theo yêu cầu dự án, nhưng vẫn cần **phiên bản, migration, validation, kiểm thử và chiến lược ghi file**. Đổi thư viện JSON không tự giải quyết tương thích dữ liệu.

## 4. Hợp đồng mẫu cho ba phiên bản

Trong bài, game có đúng ba màn lịch sử: `levelIndex = 0` là `forest`, `1` là `cave`, `2` là `boss`. Ánh xạ này **cố định theo v1**, không lấy từ Build Settings hiện tại. Ở v2 dùng `levelId`; v3 thống nhất thành `sceneId`, đổi tên các trường HP/tiền và thêm vị trí nhân vật.

Tạo **`SaveSchemas.cs`**:

```csharp
using System;
using UnityEngine;

// Giúp đọc version trước khi chọn schema.
[Serializable]
public sealed class SaveHeader
{
    public int version;
}

// File đã phát hành ở v1: không đổi field names ở đây.
[Serializable]
public sealed class SaveV1
{
    public int version;
    public int levelIndex;
    public int health;
    public int gold;
}

// File đã phát hành ở v2.
[Serializable]
public sealed class SaveV2
{
    public int version;
    public string levelId;
    public int health;
    public int maxHealth;
    public int gold;
}

// Mọi save mới do bản game hiện tại ghi ra.
[Serializable]
public sealed class SaveV3
{
    public int version = 3;
    public int revision;
    public string sceneId = "forest";
    public int currentHp = 100;
    public int maxHp = 100;
    public int coins;
    public bool hasPlayerPosition;
    public Vector3 playerPosition;
}
```

Vì các class đều có **field public**, `JsonUtility.ToJson` và `JsonUtility.FromJson<T>` có thể xử lý những trường này theo serializer Unity. Đừng kỳ vọng C# field initializer như `maxHp = 100` **luôn được chạy khi Deserialize JSON cũ**: hãy ghi giá trị mặc định vào **hàm migration** một cách tường minh.

### Hai bản JSON hợp lệ được dùng trong bài

**V1** — màn có index 1 (`cave`), HP 70, 12 đồng:

```json
{"version":1,"levelIndex":1,"health":70,"gold":12}
```

**V2** — đã đổi index sang ID và có maxHealth:

```json
{"version":2,"levelId":"cave","health":70,"maxHealth":120,"gold":12}
```

V1 khi nâng tới v3 có `maxHp = 100` do hợp đồng cũ; V2 khi nâng có `maxHp = 120` vì dữ liệu thật đã được lưu. Đây là **hai ca độc lập**, không phải cùng một save thay đổi maxHp từ 100 thành 120 trong khi nâng cấp.

## 5. Viết migration v1 → v2 → v3 không làm mất dữ liệu

Tạo **`SaveMigrator.cs`**. Hàm `ReadAndUpgrade` trước hết đọc version từ header rồi chọn class tương ứng; các phép nâng cấp được tách riêng để người học có thể test từng bước.

```csharp
using System;
using System.IO;
using UnityEngine;

public static class SaveMigrator
{
    public const int CurrentVersion = 3;

    public static SaveV3 ReadAndUpgrade(string json)
    {
        if (string.IsNullOrWhiteSpace(json) ||
            json.Length > 1_000_000 ||
            !json.TrimStart().StartsWith("{"))
            throw new InvalidDataException("JSON save rỗng hoặc không hợp lệ.");

        SaveHeader header;
        try
        {
            header = JsonUtility.FromJson<SaveHeader>(json);
        }
        catch (Exception ex)
        {
            throw new InvalidDataException("Không parse được save header.", ex);
        }

        if (header == null || header.version <= 0)
            throw new InvalidDataException(
                "Thiếu version hợp lệ; cần importer legacy riêng.");

        // Không được âm thầm biến save của game mới thành v3.
        if (header.version > CurrentVersion)
            throw new NotSupportedException(
                $"Save v{header.version} cần bản game mới hơn.");

        SaveV3 result;
        switch (header.version)
        {
            case 1:
                SaveV1 oldV1 = JsonUtility.FromJson<SaveV1>(json);
                result = UpgradeV2ToV3(UpgradeV1ToV2(oldV1));
                break;

            case 2:
                SaveV2 oldV2 = JsonUtility.FromJson<SaveV2>(json);
                result = UpgradeV2ToV3(oldV2);
                break;

            case 3:
                result = JsonUtility.FromJson<SaveV3>(json);
                break;

            default:
                throw new InvalidDataException("Phiên bản không hỗ trợ.");
        }

        ValidateCurrent(result);
        return result;
    }

    public static SaveV2 UpgradeV1ToV2(SaveV1 old)
    {
        if (old == null || old.version != 1 ||
            old.health < 0 || old.health > 100 ||
            old.gold < 0)
            throw new InvalidDataException("Save v1 không hợp lệ.");

        return new SaveV2
        {
            version = 2,
            // Chỉ số theo danh sách scene của v1, không phải buildIndex mới.
            levelId = HistoricalSceneId(old.levelIndex),
            health = old.health,
            maxHealth = 100, // Hợp đồng game v1: HP tối đa cố định 100.
            gold = old.gold
        };
    }

    public static SaveV3 UpgradeV2ToV3(SaveV2 old)
    {
        if (old == null || old.version != 2)
            throw new InvalidDataException("Save v2 không hợp lệ.");

        var result = new SaveV3
        {
            version = CurrentVersion,
            revision = 0, // Schema v1/v2 chưa có thứ tự ghi hai slot.
            sceneId = old.levelId,
            currentHp = old.health,
            maxHp = old.maxHealth,
            coins = old.gold,
            hasPlayerPosition = false,
            playerPosition = Vector3.zero
        };
        ValidateCurrent(result);
        return result;
    }

    public static void ValidateCurrent(SaveV3 save)
    {
        if (save == null || save.version != CurrentVersion)
            throw new InvalidDataException("Sai schema v3.");

        if (!KnownSceneId(save.sceneId))
            throw new InvalidDataException("Scene ID không được hỗ trợ.");

        if (save.revision < 0 ||
            save.maxHp < 1 || save.maxHp > 10000 ||
            save.currentHp < 0 || save.currentHp > save.maxHp ||
            save.coins < 0 || save.coins > 100000000)
            throw new InvalidDataException("Giá trị tiến trình nằm ngoài giới hạn.");

        if (save.hasPlayerPosition &&
            (!IsFinite(save.playerPosition.x) ||
             !IsFinite(save.playerPosition.y) ||
             !IsFinite(save.playerPosition.z)))
            throw new InvalidDataException("Vị trí nhân vật không hợp lệ.");
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value) && !float.IsInfinity(value);
    }

    private static string HistoricalSceneId(int index)
    {
        switch (index)
        {
            case 0: return "forest";
            case 1: return "cave";
            case 2: return "boss";
            default:
                throw new InvalidDataException(
                    $"Không biết scene index cũ: {index}.");
        }
    }

    private static bool KnownSceneId(string id)
    {
        return id == "forest" || id == "cave" || id == "boss";
    }
}
```

### Điểm quan trọng của thiết kế

- **Không parse luôn vào SaveV3:** chỉ dùng `SaveHeader` để chọn đúng lớp đọc JSON v1/v2/v3. Nếu file không có version (`0` hoặc thiếu), yêu cầu **một importer legacy được xác định riêng** thay vì phỏng đoán cấu trúc.
- **Không bỏ qua phiên bản tương lai:** `NotSupportedException` phân biệt dữ liệu của client mới với file hỏng. Đây là tín hiệu để UI **khóa ghi và yêu cầu cập nhật game**, không phải tự reset save.
- **Không suy scene từ thứ tự hiện tại:** `HistoricalSceneId` cố ý chứa ánh xạ **của bản v1**. Trong game lớn, thay nó bằng bảng migration có ID lịch sử được lưu dưới dạng dữ liệu ổn định, không tham chiếu danh sách scene trong phiên bản mới.
- **Không ngầm hồi sinh hoặc sửa HP:** người chơi có `currentHp = 0` có thể đang chết theo hợp đồng gameplay; migration giữ 0, không thay bằng 100. Các giá trị sai phạm vi bị từ chối và chuyển sang luồng phục hồi.
- **Không tự chọn vị trí (0,0,0):** `hasPlayerPosition = false` nghĩa là loader sau này phải dùng **spawn/checkpoint hợp lệ của scene**, dù `playerPosition` được gán zero để DTO có giá trị xác định.
- **Idempotence:** đọc file v3 hợp lệ trả lại dữ liệu v3, không tiếp tục nhân giá trị hay trao vật phẩm. Migration v1/v2 là phép biến đổi thuần trong bộ nhớ, không phát sự kiện gameplay hoặc ghi file ngay lập tức.

**Mẫu có giới hạn cố định để kiểm thử:** danh sách chỉ ba scene và `maxHp <= 10000`, `coins <= 100000000` là **hợp đồng demo**. Khi game thêm chapter hoặc thay giới hạn hợp lệ, phải cập nhật validation và mapping theo nội dung phát hành, không loại bỏ các giá trị hợp lệ chỉ vì ví dụ này quá hẹp.

## 6. Nạp dữ liệu không phải áp dụng trực tiếp vào scene

Sau khi `ReadAndUpgrade` trả `SaveV3`, vẫn còn bước khôi phục gameplay. Không nên để converter tự gọi `SceneManager.LoadScene`, tìm Player, tạo Prefab hay gửi event `QuestCompleted`: chúng là **side effect**, làm migration khó kiểm thử và có thể trao thưởng hai lần.

Một luồng nạp hợp lý:

1. **Đọc** các slot save, chọn bản có revision hợp lệ cao nhất và nâng về DTO v3 **trong bộ nhớ**.
2. **Xác minh** `sceneId` có trong **catalog scene của bản game hiện tại**, đã được build/Addressables cung cấp và có quyền truy cập phù hợp.
3. **Load scene** hoặc level thích hợp bằng SceneManager/Addressables; chỉ áp dữ liệu sau khi scene và các hệ thống liên quan đã sẵn sàng.
4. **Spawn Player đúng checkpoint** nếu `hasPlayerPosition == false`; nếu true, kiểm tra vị trí được phép, không nằm trong vật cản/ngoài map và tương thích với scene mới.
5. **Áp HP/inventory/quest** qua API có thẩm quyền của gameplay component. Tách thao tác khôi phục trạng thái khỏi hành động “nhặt vật phẩm”, “hoàn thành nhiệm vụ”, tránh phát phần thưởng hai lần.
6. **Đồng bộ UI/Animator/AI** sau khi các hệ thống đã có trạng thái. Khi mọi dữ liệu đã khôi phục thành công, game mới nên cho phép ghi lại save mới v3.

```mermaid
flowchart LR
    A[SaveV3 đã validate] --> B[Kiểm tra sceneId]
    B --> C[Load Scene / Addressables]
    C --> D[Khởi tạo Player và service]
    D --> E[Restore game state]
    E --> F[Refresh HUD / UI / AI]
    F --> G[Cho phép autosave v3]
```

**Không lưu tham chiếu prefab trực tiếp như định danh tiến trình.** Khi prefab đổi GUID, AssetReference hoặc group Addressables giữa các bản, hãy lưu một **stable gameplay ID** rồi tra vào catalog của bản hiện tại. Nếu nội dung bị xóa, cần quy tắc thay thế/quy đổi hoặc thông báo lỗi có thể phục hồi; không coi asset load failure là lý do tự động đặt inventory về rỗng.

## 7. Ghi an toàn hơn: hai slot, revision và file tạm

Một lần `File.WriteAllText(save.json, json)` ghi đè trực tiếp tệp duy nhất có thể để lại nội dung rỗng/cụt nếu ứng dụng dừng hoặc bộ nhớ thiết bị đầy giữa quá trình. Ví dụ dưới đây dùng **hai slot**:

```text
Application.persistentDataPath/Saves/
├─ progress_a.json      ← bản hợp lệ gần nhất hoặc trước đó
├─ progress_b.json      ← bản hợp lệ còn lại
├─ progress_a.json.tmp  ← có thể tồn tại nếu lần ghi bị ngắt
└─ save.json            ← tệp cũ v1/v2, được giữ nguyên để nhập
```

Khi có bản hợp lệ A, lần ghi mới được chuẩn bị ở **file tạm của B**. Sau khi kiểm tra file tạm đọc lại được, chương trình thay B bằng bản mới và giữ nguyên A. Lần sau lại ghi A. Nếu ghi B lỗi giữa chừng, **A vẫn có thể được sử dụng**.

**Phạm vi bảo đảm:** đây là mẫu tăng khả năng khôi phục, **không phải giao dịch ACID tuyệt đối** và không đảm bảo mất điện không làm hỏng dữ liệu do cache/thiết bị/OS. `File.Move` và việc flush dữ liệu còn chịu hành vi hệ thống file/nền tảng; bản sản phẩm cần test power-loss/fault-injection, backup/cloud phù hợp và cân nhắc API thay thế file nguyên tử khi được hỗ trợ.

### Mã C# quản lý hai slot

Tạo **`TwoSlotSaveStore.cs`**:

```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class TwoSlotSaveStore
{
    private const int MaxSaveBytes = 1024 * 1024;
    private static readonly Encoding StrictUtf8 =
        new UTF8Encoding(false, true);

    private readonly string pathA;
    private readonly string pathB;
    private readonly string legacyPath;

    private bool initialized;
    private bool mayWrite;
    private bool newerVersionFound;
    private string activePath;
    private SaveV3 last;

    public bool CanWrite => initialized && mayWrite;

    public TwoSlotSaveStore(string folder)
    {
        if (string.IsNullOrWhiteSpace(folder))
            throw new ArgumentException("Thiếu đường dẫn save.", nameof(folder));

        pathA = Path.Combine(folder, "progress_a.json");
        pathB = Path.Combine(folder, "progress_b.json");
        legacyPath = Path.Combine(folder, "save.json");
    }

    public bool TryLoad(out SaveV3 loaded)
    {
        initialized = true;
        last = null;
        activePath = null;
        newerVersionFound = false;
        bool anyExistingFile = false;

        Inspect(pathA, ref anyExistingFile);
        Inspect(pathB, ref anyExistingFile);
        Inspect(legacyPath, ref anyExistingFile);

        // Không ghi đè save tương lai, hoặc save cũ bị lỗi
        // khi không còn bất kỳ bản hợp lệ nào để phục hồi.
        mayWrite = !newerVersionFound &&
            (last != null || !anyExistingFile);

        if (newerVersionFound)
        {
            loaded = null;
            Debug.LogError(
                "Có save phiên bản mới hơn: khóa ghi, hãy cập nhật game.");
            return false;
        }

        loaded = last == null ? null : Copy(last);
        return loaded != null;
    }

    private void Inspect(string path, ref bool anyExistingFile)
    {
        if (!File.Exists(path)) return;
        anyExistingFile = true;

        try
        {
            long length = new FileInfo(path).Length;
            if (length == 0 || length > MaxSaveBytes)
                throw new InvalidDataException("Kích thước save bất thường.");

            string json = File.ReadAllText(path, StrictUtf8);
            SaveV3 candidate = SaveMigrator.ReadAndUpgrade(json);

            if (last == null || candidate.revision > last.revision)
            {
                last = candidate;
                activePath = path;
            }
        }
        catch (NotSupportedException ex)
        {
            newerVersionFound = true;
            Debug.LogError($"Save mới hơn ở {path}: {ex.Message}");
        }
        catch (Exception ex)
        {
            Debug.LogWarning(
                $"Không thể đọc {path}; thử bản khác. {ex.Message}");
        }
    }

    public void Write(SaveV3 state)
    {
        if (!initialized)
            throw new InvalidOperationException(
                "Cần TryLoad khi khởi động, trước khi cho phép ghi.");
        if (!mayWrite)
            throw new InvalidOperationException(
                "Đang khóa ghi để bảo toàn save hiện hữu.");

        // Không tin revision/version do gameplay hoặc UI truyền vào.
        SaveV3 next = Copy(state);
        next.version = SaveMigrator.CurrentVersion;
        next.revision = last == null
            ? 1 : checked(last.revision + 1);
        SaveMigrator.ValidateCurrent(next);

        // Luôn ghi sang slot KHÁC slot tốt nhất hiện tại.
        string target = activePath == pathA ? pathB : pathA;
        string temporary = target + ".tmp";

        string json = JsonUtility.ToJson(next, true);
        if (StrictUtf8.GetByteCount(json) > MaxSaveBytes)
            throw new InvalidDataException("Save vượt giới hạn 1 MiB.");

        Directory.CreateDirectory(Path.GetDirectoryName(target));
        File.WriteAllText(temporary, json, new UTF8Encoding(false));

        // Chỉ chuyển slot sau khi file tạm đọc lại đúng được.
        SaveV3 verified = SaveMigrator.ReadAndUpgrade(
            File.ReadAllText(temporary, StrictUtf8));
        if (verified.revision != next.revision)
            throw new InvalidDataException("Revision file tạm không khớp.");

        if (File.Exists(target))
            File.Delete(target);
        File.Move(temporary, target);

        activePath = target;
        last = next;
    }

    private static SaveV3 Copy(SaveV3 s)
    {
        if (s == null)
            throw new ArgumentNullException(nameof(s));
        return new SaveV3
        {
            version = s.version,
            revision = s.revision,
            sceneId = s.sceneId,
            currentHp = s.currentHp,
            maxHp = s.maxHp,
            coins = s.coins,
            hasPlayerPosition = s.hasPlayerPosition,
            playerPosition = s.playerPosition
        };
    }
}
```

### Kết nối vào trò chơi

Đường dẫn phù hợp để bắt đầu là `Application.persistentDataPath`, **không ghi vào `Assets/` hoặc `StreamingAssets/`** như nơi lưu thay đổi của người chơi:

```csharp
using System.IO;
using UnityEngine;

// Trích trong bootstrap MonoBehaviour của ứng dụng.
string folder = Path.Combine(Application.persistentDataPath, "Saves");
var store = new TwoSlotSaveStore(folder);

if (store.TryLoad(out SaveV3 save))
{
    // Khởi tạo màn save.sceneId rồi khôi phục HP/coins/vị trí.
    // Chỉ sau khi restore thành công mới bật autosave.
}
else
{
    if (!store.CanWrite)
    {
        // Đang có dữ liệu lỗi hoặc save từ client mới hơn:
        // báo người chơi, không tự động tạo save thay thế.
    }
    else
    {
        // Chưa có file save: có thể bắt đầu New Game.
    }
}

// Khi gameplay đã tạo DTO hợp lệ:
// store.Write(stateFromGameplay);
```

**Đây là đoạn kết nối minh họa**, không phải một file `.cs` độc lập. `TwoSlotSaveStore` không tự load scene hoặc tạo Player. Gọi `TryLoad` trả false **không đủ** để kết luận chắc chắn “chưa có save”: hãy kiểm tra thêm `CanWrite`. Nếu false, dữ liệu lỗi/tương lai đang **khóa ghi**; chỉ mở luồng khôi phục hoặc quyết định New Game/xóa save sau khi người chơi được thông báo và dữ liệu cũ đã được sao lưu có chủ đích.

### Những quyết định kỹ thuật phải hiểu

- **Hai slot khác nhau:** chọn `revision` cao nhất trong những file **đã parse và validate**; revision không tin từ UI hoặc C# gameplay. Nếu một slot hỏng, có thể trở lại slot còn tốt.
- **Legacy `save.json` không bị sửa:** sau khi đọc v1/v2, lần ghi v3 đầu tiên vào slot mới; tệp cũ vẫn còn để phục hồi thủ công. Dự án thật cần chính sách dọn file cũ **sau khi** khôi phục v3 được xác minh.
- **Tệp `.tmp` bị bỏ qua lúc đọc:** nếu app dừng trước lúc commit, không coi file tạm là save hợp lệ dù JSON trông đúng. Người chơi có thể dùng slot trước đó.
- **Khóa ghi với save tương lai:** ngay cả khi slot khác còn dữ liệu cũ, phát hiện file schema v4 khiến mẫu từ chối ghi, tránh ghi đè tiến trình mà bản game v3 không hiểu.
- **Giới hạn kích thước và UTF-8:** không đọc vô hạn tệp ngoài dự kiến; decoder dùng strict UTF-8. Mốc 1 MiB là chính sách **demo** và cần điều chỉnh theo game thật.
- **Không ghi đồng thời:** mẫu thiết kế cho một chủ sở hữu ghi tuần tự. Hai tác vụ autosave song song có thể cùng chọn target và gây mất dữ liệu; cần queue/lock cho service production.
- **Không chuyển Unity API sang background thread bừa bãi:** tạo bản sao dữ liệu gameplay trên main thread trước khi xử lý file. Không truy cập `Transform`, `GameObject`, Unity objects hoặc tùy tiện gọi mọi Unity API từ worker thread. Với save lớn, cân nhắc worker I/O và chiến lược serialize được kiểm chứng theo runtime đang dùng.

## 8. Kiểm thử migration, phục hồi slot và phiên bản tương lai

Chạy **Unity Test Framework — Edit Mode** với test assembly tham chiếu các lớp DTO, migrator và store. Các test không cần scene, Camera hay Player; chúng kiểm tra **quy tắc dữ liệu**, sau đó mới cần test tích hợp gameplay.

Tạo file **`SaveMigrationTests.cs`** trong test assembly:

```csharp
using System;
using System.IO;
using NUnit.Framework;
using UnityEngine;

public sealed class SaveMigrationTests
{
    [Test]
    public void V1_UpgradesThroughV2_WithoutLosingGoldOrHp()
    {
        const string oldJson =
            "{\"version\":1,\"levelIndex\":1,\"health\":70,\"gold\":12}";

        SaveV3 save = SaveMigrator.ReadAndUpgrade(oldJson);

        Assert.AreEqual(3, save.version);
        Assert.AreEqual("cave", save.sceneId);
        Assert.AreEqual(70, save.currentHp);
        Assert.AreEqual(100, save.maxHp);
        Assert.AreEqual(12, save.coins);
        Assert.IsFalse(save.hasPlayerPosition);
        Assert.AreEqual(0, save.revision);
    }

    [Test]
    public void V2_PreservesItsOwnMaxHealth()
    {
        const string oldJson =
            "{\"version\":2,\"levelId\":\"cave\",\"health\":70,"
            + "\"maxHealth\":120,\"gold\":12}";

        SaveV3 save = SaveMigrator.ReadAndUpgrade(oldJson);
        Assert.AreEqual(120, save.maxHp);
        Assert.AreEqual(70, save.currentHp);
        Assert.AreEqual(12, save.coins);
    }

    [Test]
    public void V3_CanBeReadAgainWithoutDuplicatingRewards()
    {
        var original = new SaveV3
        {
            sceneId = "forest",
            currentHp = 50,
            maxHp = 100,
            coins = 27,
            revision = 8,
            hasPlayerPosition = true,
            playerPosition = new Vector3(2f, 3f, 0f)
        };

        var read = SaveMigrator.ReadAndUpgrade(
            JsonUtility.ToJson(original));
        Assert.AreEqual(27, read.coins);
        Assert.AreEqual(8, read.revision);
        Assert.AreEqual(new Vector3(2f, 3f, 0f),
            read.playerPosition);
    }

    [Test]
    public void FutureVersion_IsNotSilentlyDowngraded()
    {
        Assert.Throws<NotSupportedException>(() =>
            SaveMigrator.ReadAndUpgrade(
                "{\"version\":4,\"sceneId\":\"forest\"}"));
    }

    [Test]
    public void UnknownOldScene_AndInvalidHp_AreRejected()
    {
        Assert.Throws<InvalidDataException>(() =>
            SaveMigrator.ReadAndUpgrade(
                "{\"version\":1,\"levelIndex\":99,"
                + "\"health\":70,\"gold\":12}"));

        Assert.Throws<InvalidDataException>(() =>
            SaveMigrator.ReadAndUpgrade(
                "{\"version\":2,\"levelId\":\"cave\","
                + "\"health\":130,\"maxHealth\":120,\"gold\":12}"));
    }

    [Test]
    public void TwoSlots_KeepPreviousValidSaveOnCorruption()
    {
        string folder = Path.Combine(
            Path.GetTempPath(), "SaveTest_" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(folder);

        try
        {
            var store = new TwoSlotSaveStore(folder);
            Assert.IsFalse(store.TryLoad(out _)); // Chưa có file.

            store.Write(new SaveV3 { coins = 12 });
            store.Write(new SaveV3 { coins = 20 });

            // B đã là slot mới hơn; mô phỏng dữ liệu B bị lỗi.
            File.WriteAllText(
                Path.Combine(folder, "progress_b.json"), "{invalid");

            var reopened = new TwoSlotSaveStore(folder);
            Assert.IsTrue(reopened.TryLoad(out SaveV3 recovered));
            Assert.AreEqual(12, recovered.coins);
            Assert.AreEqual(1, recovered.revision);
        }
        finally
        {
            Directory.Delete(folder, true);
        }
    }
}
```

**Chú ý test:** `TwoSlots_KeepPreviousValidSaveOnCorruption` chỉ tạo/thay file trong **thư mục tạm riêng của test**, dọn nó khi hoàn tất. Đây là thử nghiệm **file bị hỏng một slot**, không mô phỏng đầy đủ thời điểm mất điện, cache disk/OS, quyền truy cập hay lỗi lưu trữ thiết bị di động.

Thêm một ca tích hợp quan trọng cho **save tương lai**: tạo `progress_a.json` là v3 hợp lệ và `progress_b.json` chứa `{"version":4}`; `TryLoad` phải từ chối nạp, và `Write` phải phát `InvalidOperationException` thay vì ghi đè B. Tạo ca **cả hai slot không hợp lệ** để xác nhận ứng dụng báo yêu cầu khôi phục, không tự autosave sạch lên dữ liệu chưa được người chơi chấp thuận xóa.

## 9. Quy tắc phát hành, cloud save và bảo vệ tiến trình

### Khả năng tương thích khi người chơi bỏ qua bản cập nhật

Giả sử lộ trình phát hành:

| Bản game đang chạy | Schema có thể ghi | File cũ cần đọc được |
| --- | --- | --- |
| App `1.0` | v1 | v1 |
| App `1.2` | v2 | v1, v2 |
| App `2.0` | v3 | v1, v2, v3 |
| App `1.2` chạy lại sau khi đã chơi App `2.0` | Chỉ hiểu v2 | **Phải từ chối ghi đè v3** và hướng dẫn cập nhật. |

**Vì vậy:** mỗi bản app mới cần test đọc **toàn bộ các schema đang được hỗ trợ**, không chỉ bản ngay trước. Nếu cần ngừng hỗ trợ rất cũ, phải có thông báo/chính sách chuyển đổi rõ ràng và không xóa dữ liệu người dùng một cách âm thầm.

### Save cloud không thể chỉ so revision cục bộ

Hai thiết bị có thể đều ghi `revision = 12` nhưng chứa tiến trình khác nhau vì mỗi máy có lịch sử slot riêng. Do đó revision trong `TwoSlotSaveStore` chỉ chọn **bản gần nhất trên cùng một thiết bị/nhánh lưu**, không chứng minh bản cloud nào mới hơn.

Một cloud save thực tế có thể cần:

- **Save ID / player ID / slot ID** và metadata nguồn thiết bị.
- **Server revision/ETag**, thời điểm do server xác nhận hoặc cơ chế optimistic concurrency; không chỉ tin giờ đồng hồ của điện thoại.
- Chiến lược xử lý conflict: **cho người chơi chọn**, ưu tiên bản được xác thực mới hơn, hoặc merge **chỉ những trường có quy tắc merge rõ ràng**.
- Chạy migration/validation cho từng bản **trước khi** so sánh nội dung có nghĩa. Không cộng tiền vàng của hai bản save rồi coi là merge hợp lệ; có thể gây nhân đôi thưởng.
- Không đồng bộ/ghi đè bản cloud chỉ vì parse JSON thất bại hoặc một slot địa phương lỗi.

### Dữ liệu lưu không phải nguồn dữ liệu tin cậy tuyệt đối

Tệp trên thiết bị có thể bị sửa, bị cắt, chứa dữ liệu thiếu hoặc không hợp lệ. Hệ thống cần giới hạn **kích thước, ID, số lượng item, vị trí và schema**; khi game có phần thưởng cạnh tranh hoặc giao dịch, máy chủ nên có quyền xác nhận. Một checksum có thể giúp phát hiện hỏng file vô tình nhưng **không phải chữ ký chống sửa đổi**; mã hóa cũng không thay cho xác thực dữ liệu.

**Không lưu mật khẩu, token xác thực hay thông tin nhạy cảm trong JSON save thông thường**. Xử lý dữ liệu cá nhân theo mục tiêu ứng dụng và yêu cầu phát hành, tách khỏi progress gameplay khi có thể.

### Tương thích với hệ phân phối tài nguyên

Nếu trò chơi sử dụng **Addressables**, save nên giữ `itemId`, `sceneId` hoặc `contentId` ổn định chứ không lưu đường dẫn AssetBundle/remote URL như khóa tiến trình. Khi catalog thay đổi, bước restore sẽ ánh xạ ID lịch sử sang asset hiện hành. Nếu content update xóa một vật phẩm mà save cũ vẫn cần, cần quy tắc **replacement, compensation hoặc hỗ trợ tải nội dung cũ**, không để game load thiếu rồi tự ghi save đã mất vật phẩm.

## 10. Bài thực hành: nâng cấp tiến trình từ v1 và v2

**Tình huống:** bạn phát hành một game Unity có ba scene `forest`, `cave`, `boss`. Người chơi A đã dừng từ schema v1 và có save với `levelIndex = 1`, HP 70, gold 12. Người chơi B có save v2 ở `cave`, HP 70/120, gold 12. App hiện tại dùng v3 và lưu vị trí nhân vật khi có thể.

### Dữ kiện

| Ca **độc lập** | JSON nguồn | Quy tắc nâng cấp |
| --- | --- | --- |
| **A — V1** | `{"version":1,"levelIndex":1,"health":70,"gold":12}` | v1→v2→v3, map index 1→`cave`, maxHp mặc định **100**. |
| **B — V2** | `{"version":2,"levelId":"cave","health":70,"maxHealth":120,"gold":12}` | v2→v3, giữ maxHp **120**. |
| **C — Future** | `{"version":4,"sceneId":"forest"}` | App v3 **không được đọc rồi ghi đè**. |
| **D — Corruption** | `{"version":2,"levelId":"cave","health":150,"maxHealth":120,"gold":12}` | Từ chối vì HP vượt maxHp. |

### Phần A — Dựng mã và kiểm tra dữ liệu

1. Tạo các class **`SaveSchemas.cs`** và **`SaveMigrator.cs`** như mục 4–5 trong Unity project. Không đổi tên các trường đã phát hành trong `SaveV1`/`SaveV2`.
2. Chạy `SaveMigrator.ReadAndUpgrade` riêng cho ca A và B; ghi lại `sceneId`, `currentHp`, `maxHp`, `coins`, `hasPlayerPosition`, `revision`.
3. Chạy ca C, bắt **`NotSupportedException`**; đảm bảo hệ thống không gọi autosave lên file mới hơn. Chạy ca D, bắt **`InvalidDataException`** và xem luồng đề nghị khôi phục.
4. Viết test NUnit cho cả bốn ca, sau đó thêm test với **index v1 không có trong bảng** và `version = 0`.
5. Thử serialize một `SaveV3` hợp lệ bằng `JsonUtility.ToJson`, đọc lại và so dữ liệu. Kiểm tra `hasPlayerPosition` phân biệt vị trí bằng zero với vị trí chưa có.

### Phần B — Khôi phục và ghi với hai slot

1. Dùng **`TwoSlotSaveStore`** trong thư mục thử nghiệm riêng (không đụng save thật của người chơi). Khi không có tệp nào, gọi `TryLoad` trước khi lần đầu `Write`.
2. Tạo `SaveV3` ở `forest`, HP 100/100, coins 12, lưu lần đầu. Theo ví dụ, `progress_a.json` có **revision 1**.
3. Thêm 8 coins qua **API gameplay** rồi lưu lần hai; `progress_b.json` có **revision 2**, coins **20**.
4. Mô phỏng B bị hỏng trong **thư mục test**, mở store mới và nạp: phải trở về A, revision 1, coins 12. Mất một lần lưu gần nhất là đánh đổi chấp nhận được trong tình huống này; không được tự hợp nhất 12 và 20 thành 32.
5. Thêm một file v4 vào slot B và thử `TryLoad`/`Write`: hệ thống phải **khóa ghi**, không coi v4 là file hỏng có thể bị thay thế bằng v3.
6. Kiểm tra quy trình gameplay: nạp scene phù hợp, tạo Player, phục hồi HP/vị trí/checkpoint rồi mới bật autosave. Không để HUD/quest tự cộng thưởng khi chỉ đang restore.

### Bảng tự đối chiếu

| Điều kiện độc lập | Kết quả cần đạt |
| --- | --- |
| Ca A đọc lên v3 | `version=3`, `sceneId="cave"`, `currentHp=70`, `maxHp=100`, `coins=12`, `hasPlayerPosition=false`. |
| Ca B đọc lên v3 | `version=3`, `sceneId="cave"`, `currentHp=70`, `maxHp=120`, `coins=12`. |
| Ca A/B chưa từng ghi theo store hai slot | `revision=0` trong bản DTO sau migration. |
| `Write` lần đầu khi chưa có slot | Revision **1**, thường vào slot A. |
| `Write` lần hai khi lần đầu thành công | Revision **2**, sang slot B. |
| Slot B bị hỏng, slot A hợp lệ | Load slot A với **coins=12**, revision **1**. |
| Schema tương lai v4 | Báo cần bản game phù hợp và **từ chối ghi đè**. |
| Save v2 có `health=150`, `maxHealth=120` | **Lỗi validation**, không clamp và ghi lại âm thầm. |
| V1 có `levelIndex=99` | Lỗi mapping lịch sử, không tự suy từ Build Settings hiện tại. |

**Không cộng dồn ca A/B/C/D:** đó là các đầu vào độc lập. Phép tính “coins 20” trong thử hai slot chỉ xuất hiện sau khi người chơi nhận **8 coins trong gameplay** và thực hiện lần lưu thứ hai; migration của ca A/B **không tự thưởng 8 coins**.

### Câu hỏi tự kiểm tra

1. Vì sao `Save schema version` khác app version và revision?
2. Tại sao không lưu `buildIndex` như định danh màn chơi vĩnh viễn?
3. Vì sao `JsonUtility.FromJson<SaveV3>` trực tiếp trên JSON v1 có thể làm mất tiền/HP?
4. Tại sao v1 cần được nâng v1→v2→v3 ngay cả khi người chơi không từng chạy game v2?
5. Vì sao `hasPlayerPosition=false` khác với `playerPosition=(0,0,0)`?
6. Khi gặp save v4 trong game chỉ hiểu v3, hành động an toàn là gì?
7. Vì sao migration không nên instantiate prefab hoặc trao thưởng?
8. Tại sao ghi ra file tạm và chọn slot khác giúp giảm rủi ro mất toàn bộ tiến trình?
9. Vì sao `revision=12` trên hai thiết bị không đủ để merge cloud save?
10. Vì sao save đã chuyển schema thành công vẫn cần kiểm tra scene/quest/item khi khôi phục?

**Gợi ý:** (1) Ba loại phiên bản phục vụ ba mục đích. (2) Thứ tự scene thay đổi khi build. (3) Field cũ bị bỏ qua, field mới nhận mặc định. (4) Người chơi có thể bỏ qua bản phát hành. (5) Zero là một tọa độ hợp lệ. (6) Không downgrade/không autosave; thông báo cập nhật. (7) Để migration thuần, không phát phần thưởng hai lần. (8) Giữ slot tốt nhất trước khi chuyển slot mới. (9) Revision chỉ có nghĩa trong một lịch sử cục bộ. (10) ID và dữ liệu gameplay có thể không còn tương thích với nội dung hiện tại.

## 11. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Mở save cũ thấy 0 HP/0 coins | Deserialize thẳng schema mới, field bị đổi tên. | Dùng DTO lịch sử và migration. |
| Player xuất hiện sai scene | Lưu scene index thay vì ID ổn định. | Ánh xạ lịch sử; tra sceneId trong catalog hiện tại. |
| Save v3 vô tình bị đổi thành v2 khi mở bản game cũ | Client cũ không nhận diện save tương lai và ghi đè. | Chặn ghi trên future schema, thử downgrade trước release. |
| Migration trao lại quà quest | Gọi gameplay reward khi đang restore. | Gán trạng thái thuần; không phát action/event “complete quest” như lượt chơi mới. |
| Bật autosave sau khi load lỗi khiến mất dữ liệu | Mặc định tạo game mới và ghi file. | Tách “không có save” khỏi “save lỗi/tương lai”; yêu cầu luồng phục hồi. |
| File save chỉ còn một phần JSON | Ghi đè trực tiếp rồi app bị ngắt hoặc disk full. | Hai slot, file tạm, kiểm tra trước commit, fallback. |
| JSON parse được nhưng item/scene sai | JsonUtility bỏ qua field thiếu; ID không tồn tại; số ngoài giới hạn. | Validate schema/giá trị, tra catalog, kiểm tra trường bắt buộc bằng serializer phù hợp. |
| Player mất vị trí khi nâng từ v1 | Save v1 chưa từng lưu tọa độ. | `hasPlayerPosition=false`; dùng checkpoint/spawn mặc định hợp lệ. |
| Đồng bộ cloud làm mất tiến trình mới | Chọn theo revision local hoặc giờ máy thiếu tin cậy. | Server version/ETag và chính sách giải quyết xung đột. |
| Ghi save thường xuyên gây giật hình | Serialize/I/O lớn đồng bộ trên main thread. | Ghi theo checkpoint, gom thao tác, profile; chuyển I/O sang worker có thiết kế thread-safe. |
| Tưởng PlayerPrefs là hệ save có migration | PlayerPrefs phù hợp thiết lập nhỏ, không tự quản lý schema/backup. | Dùng save service có version/validation/backup cho tiến trình phức tạp. |
| Bản Editor load được nhưng mobile không | Sai đường dẫn, quyền truy cập, cơ chế persistent storage khác. | Dùng `Application.persistentDataPath`, thử build và quy trình lưu/phục hồi thực tế. |

## Kết luận

Quản lý phiên bản save trong Unity là **cam kết giữ tiến trình người chơi qua nhiều lần phát hành**. Một hệ thống đáng tin cậy không chỉ thêm trường `version`, mà còn giữ **hợp đồng dữ liệu lịch sử**, chuyển đổi từng bước, dùng **ID gameplay ổn định**, kiểm tra giá trị và **từ chối ghi đè phiên bản tương lai**. Các bản save nên được đọc, nâng cấp trong bộ nhớ rồi mới áp vào scene/prefab đã sẵn sàng; quá trình khôi phục không được phát lại phần thưởng. Ghi theo **hai slot và file tạm** có thể giảm nguy cơ mất toàn bộ dữ liệu, nhưng vẫn cần kiểm thử corruption, mất điện, cloud conflict, lưu trữ trên thiết bị và dữ liệu nội dung qua các bản cập nhật. Khi có test tự động lẫn kiểm thử player build, nhóm phát triển có thể mở rộng game mà không buộc người chơi đánh đổi tiến trình cũ.



