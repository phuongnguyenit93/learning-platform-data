# Bảo đảm tương thích dữ liệu lưu và nội dung giữa các phiên bản Unity

Một trò chơi Unity đã phát hành nhiều bản. Người chơi lưu tiến trình gồm **3 màn đã mở, 20 pha lê và hai vật phẩm**. Phiên bản mới đổi cách biểu diễn màn chơi từ một con số thành danh sách ID, chuyển tên một vật phẩm và thêm tùy chọn giảm chuyển động. Bản mới có thể tải scene bình thường nhưng vẫn **làm mất pha lê, không tìm thấy item hoặc đưa người chơi về màn đầu** nếu dữ liệu lưu và catalog nội dung không được xử lý theo phiên bản.

Trong module **GAME_UNITY**, nơi phát triển và phát hành game bằng Unity, tổ chức scene, GameObject/prefab, viết C#/MonoBehaviour, tích hợp vật lý, đồ họa, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích, việc giữ dữ liệu qua các phiên bản là một phần của **phát hành và vận hành**, không chỉ là thao tác serialize một object.

Bài này thiết kế một hợp đồng rõ ràng giữa **save schema**, **game/content version**, **ID ổn định**, **migration**, **ghi file an toàn**, **cloud save** và **quy trình phát hành/rollback**. Mỗi người học cần có khả năng chứng minh phiên bản mới đọc được save cũ **mà không làm thay đổi trái phép tiến trình**, đồng thời biết phải làm gì khi bản cũ hoặc asset mới không còn tương thích.

> **Phạm vi:** Các ví dụ sử dụng `JsonUtility`, Unity Test Framework và khái niệm Addressables. API, đường lưu, filesystem, tính năng cloud và đường phát hành khác nhau theo Unity version, platform và dịch vụ bên ngoài. Đoạn mã C# là mẫu học tập cần đưa vào project và kiểm thử thật; không có Player build, migration dữ liệu thật hoặc upload nào được thực hiện khi biên soạn bài.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **phiên bản ứng dụng**, **save schema version**, **content/catalog revision** và **network/backend protocol version**.
2. Định nghĩa những **bất biến bảo toàn dữ liệu** khi nâng cấp, ví dụ số pha lê và số màn đã mở.
3. Thiết kế **save envelope** chứa metadata và payload có thể được nâng cấp.
4. Phân biệt **backward compatibility**, **forward compatibility**, **migration** và **downgrade/rollback**.
5. Viết các migration có thứ tự `V1 → V2 → V3` thay vì sửa dữ liệu theo phỏng đoán.
6. Dùng **ID nội dung ổn định** cho màn, item, quest và inventory, tránh tham chiếu chỉ số trong danh sách hoặc tên hiển thị.
7. Xử lý **item/prefab/Addressables key bị đổi tên hoặc bị loại bỏ** mà không âm thầm xóa tiến trình.
8. Ghi dữ liệu với **staging, validation, backup và recovery**, đồng thời hiểu giới hạn tính atomic của từng nền tảng.
9. Xác định **quy tắc hợp nhất cloud save và xung đột nhiều thiết bị** thay vì chọn file mới nhất một cách mù quáng.
10. Chạy test matrix **cài mới, nâng cấp, crash giữa migration, downgrade và content rollout** trên thiết bị đích.

## 2. Bốn loại phiên bản phải quản lý riêng

Một số phiên bản có thể tăng cùng lúc, nhưng chúng không phải cùng một giá trị.

| Loại | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **App/release version** | `2.4.0` | Bản Unity Player người chơi cài |
| **Save schema version** | `3` | Cấu trúc và ý nghĩa dữ liệu save được lưu |
| **Content revision/catalog ID** | `content-2027-s1-r2` | Tập level/item/quest/asset mà save tham chiếu |
| **Backend/protocol version** | `api-v2` | Hợp đồng client ↔ server/cloud/service |

### Tình huống minh họa

| Bản cài | Schema đọc/ghi | Content được đóng gói/tải | Điều cần kiểm tra |
| --- | --- | --- | --- |
| Game `2.3.0` | V1 | Content A | Save V1 và ID cũ hợp lệ |
| Game `2.4.0` | V1–V3, ghi V3 | Content B | Đọc save cũ, migrate và resolve item mới |
| Game `2.4.1` | V1–V3, ghi V3 | Content C | Fix content không làm mất dữ liệu V3 |
| Game `2.3.0` sau rollback | Chỉ V1 nếu không có chuẩn bị khác | Content A | **Không giả định đọc được save V3** |

**Tăng version người dùng thấy không tự tăng schema.** Ngược lại, một hotfix có thể cập nhật quy tắc đọc file nhưng vẫn duy trì một schema. Vì vậy, dùng `Application.version` để chọn parser save là một thiết kế dễ lỗi.

### Hai trục độc lập

~~~mermaid
flowchart LR
    A[Save schema V1] --> B[Save schema V2] --> C[Save schema V3]
    D[Content revision A] --> E[Content revision B] --> F[Content revision C]
    C --> G[Game runtime]
    F --> G
~~~

- **Schema migration** biến đổi cách dữ liệu được biểu diễn.
- **Content migration/resolution** đảm bảo ID trong dữ liệu đã lưu vẫn có nghĩa trong catalog hiện tại.

Một game có thể migrate `V1 → V3` thành công nhưng vẫn fail khi hiển thị inventory nếu `item.sword_old` không còn được resolver nhận diện.

## 3. Định nghĩa điều kiện “không mất tiến trình”

Nên nêu các bất biến trước khi sửa code. Nếu không có bất biến, một test “load không crash” vẫn có thể PASS dù dữ liệu sai.

| Nhóm | Bất biến ví dụ | Những thay đổi hợp lệ cần ghi rõ |
| --- | --- | --- |
| **Màn đã mở** | 3 màn trước nâng cấp vẫn có quyền truy cập sau nâng cấp | Reset mùa mới phải có policy riêng |
| **Tiền tệ** | 20 pha lê vẫn là 20 nếu không có giao dịch | Quy đổi kinh tế có migration có audit |
| **Vật phẩm** | 2 vật phẩm không biến mất; ID cũ phải map hoặc được giữ chờ xử lý | Item bị thay bằng compensation theo quyết định thiết kế |
| **Quest** | Quest completed không quay thành chưa hoàn thành | Story reset có quy tắc tường minh |
| **Checkpoint** | Không spawn vào scene không còn tồn tại | Chuyển sang checkpoint tương đương, không crash |
| **Cài đặt** | Setting cũ giữ được, setting mới có default đúng | Bổ sung giảm chuyển động không làm reset âm lượng |
| **Entitlement** | Quyền mua hàng phải lấy từ nguồn đáng tin | Không tin một cờ `hasPurchased` trong file local |
| **Cloud identity** | Save của account A không được gán cho account B | Account linking/unlink do auth system kiểm chứng |

### Bất biến không có nghĩa mọi giá trị luôn tăng

Không nên viết validator `crystalsNew >= crystalsOld` cho mọi lần chơi: người chơi có thể **tiêu pha lê hợp lệ**. Với bài test nâng cấp, phải **đóng băng baseline và không có gameplay transaction** giữa trước/sau. Nếu có giao dịch, kiểm tra theo **ledger/events** và luật nghiệp vụ.

**Mục tiêu nghiệm thu:** từ snapshot trước nâng cấp có giá trị đã biết, phiên bản mới phải khôi phục **đúng dữ liệu** hoặc áp một migration có thể giải thích, kiểm tra và đối chiếu được.

## 4. Backward, forward và rollback compatibility

| Thuật ngữ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Backward-compatible reader** | Client mới đọc được dữ liệu cũ không? | V3 đọc save V1 qua migrator |
| **Forward-compatible reader** | Client cũ đọc được dữ liệu mới không? | V1 gặp save V3; thường **không** |
| **Migration** | Biến đổi dữ liệu cũ sang định dạng mới thế nào? | V1 count → V2 level IDs |
| **Rollback** | Nếu thu hồi bản mới, dữ liệu đã được ghi lại ra sao? | V3 save có thể không đọc bởi app V1 |
| **Content compatibility** | ID trong save có tồn tại/được map vào catalog đang chạy không? | `item.health_small_old` → `item.health_small` |

### Ma trận reader × saved version

| Reader | Save V1 | Save V2 | Save V3 |
| --- | --- | --- | --- |
| **Client cũ V1** | Đọc | Không bảo đảm | **Phải từ chối hoặc có cơ chế đặc biệt** |
| **Client V2** | Migrate V1→V2 | Đọc | Không bảo đảm |
| **Client V3** | Migrate V1→V2→V3 | Migrate V2→V3 | Đọc |

**Không để client cũ tải save V3 rồi ghi đè bằng cấu trúc V1**. Đây là lỗi downgrade mang tính phá hủy: các field mới biến mất sau lần save tiếp theo.

### Chính sách khi gặp phiên bản quá mới

1. **Không ghi đè** file lạ.
2. Giữ backup/copy để chẩn đoán và hỗ trợ.
3. Hiển thị thông báo phù hợp: “Dữ liệu đã được sử dụng bởi bản game mới hơn”.
4. Nếu có cloud, tạm ngừng sync từ client cũ để không ghi đè V3.
5. Cho người chơi cập nhật game hoặc dùng recovery flow đã được QA.
6. Chỉ chuyển đổi V3→V1 khi đã có **reverse migration được thiết kế và kiểm tra riêng**, không giả định bỏ field là an toàn.

## 5. Save envelope: metadata phải nằm trong file

Không thể chỉ dựa vào tên `save.json` hoặc phiên bản app đang chạy để biết format file. Một **envelope** nên có metadata và phần payload.

~~~json
{
  "schemaVersion": 3,
  "contentRevision": "content-b",
  "profileId": "local-profile-01",
  "createdUtc": "2026-12-01T09:00:00Z",
  "writtenUtc": "2026-12-15T09:00:00Z",
  "payload": {
    "unlockedLevelIds": [
      "level_intro",
      "level_docks",
      "level_forest"
    ],
    "crystals": 20,
    "inventory": [
      { "itemId": "item.health_small", "quantity": 2 }
    ],
    "reducedMotion": false
  }
}
~~~

Đây là **JSON minh họa**, không phải schema bắt buộc và không chứa dữ liệu người dùng thật.

### Những field nên cân nhắc

- **`schemaVersion`:** số nguyên hoặc phiên bản schema có khả năng so sánh, được parser đọc trước.
- **`contentRevision`:** snapshot/catalog mà save được ghi theo; không thay thế bảng map IDs.
- **`profileId`:** tách các profile local/account, không coi một chuỗi do client ghi là chứng thực mạng.
- **`createdUtc`/`writtenUtc`:** hỗ trợ điều tra, **không đủ một mình để giải xung đột cloud**.
- **`payload`:** progress, inventory, quests, checkpoint, settings.
- **`checksum`/integrity metadata:** hỗ trợ phát hiện file lỗi; không ngăn người chơi chỉnh save nếu không có nguồn đáng tin phía server.
- **`writerBuildId`:** truy vết bản đã ghi, nhưng phải xử lý privacy và không dùng thay schema version.

### Header không hợp lệ phải làm gì?

- Không có version/`schemaVersion = 0` không nên tự coi là V1, trừ khi dự án **đã định nghĩa rõ legacy unversioned format**.
- Version lớn hơn reader support phải trả **UnsupportedFutureVersion**, không tự parse theo cấu trúc hiện tại.
- JSON malformed và field thiếu không đồng nghĩa dữ liệu 0. Cần phân biệt **corrupt**, **unsupported**, **missing file** và **legitimate empty save**.

## 6. Stable ID: đừng lưu chỉ số mảng hay tên prefab

Một sai lầm phổ biến là lưu `unlockedLevelCount = 3` rồi phiên bản mới sắp xếp lại danh sách scene. Lúc đó “ba màn đầu” của content mới có thể không phải ba màn cũ.

### So sánh các cách lưu

| Cách lưu | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Index** | `itemIndex: 7` | Chèn item mới ở giữa đổi ý nghĩa |
| **Tên hiển thị** | `"Kiếm lửa"` | Localization/đổi copy làm mất lookup |
| **Asset path** | `Assets/Items/FireSword.asset` | Refactor folder/tên làm hỏng key |
| **Unity instance ID runtime** | `GetInstanceID()` | Không ổn định giữa phiên chạy |
| **Stable content ID** | `item.fire_sword` | Có thể map/giữ qua phiên bản nếu quản trị tốt |

### Quy tắc stable ID

1. Định nghĩa ID **theo ngữ nghĩa**, tách khỏi tên UI và prefab path.
2. Một khi ID được đưa vào save của người chơi, xem nó như **public compatibility contract**.
3. Đổi tên hiển thị hoặc sprite không đổi stable ID.
4. Nếu thay ý nghĩa item, phải quyết định **ID mới** hay migration rõ ràng.
5. Không tái sử dụng ID đã xóa cho item khác.
6. Một item bị xóa cần **tombstone/alias/compensation policy**, không chỉ gỡ khỏi catalog.
7. Có công cụ audit: every saved ID from supported old releases **resolves, maps hoặc có lỗi phục hồi rõ**.

### Bảng mapping ví dụ

| ID ở save cũ | ID mới | Policy |
| --- | --- | --- |
| `item.potion_small_old` | `item.health_small` | Rename đơn giản, giữ quantity |
| `item.key_red` | `item.key_red` | Stable, không đổi |
| `item.event_2024_token` | *Không có item mới trực tiếp* | Lưu tombstone và áp chính sách event |
| `quest.chapter1_finale` | `quest.chapter1_finale` | Quest stable |
| `level_03` | `level_forest` | Map theo nghĩa trong bản cũ |

**Không tự xóa unknown ID để “dọn dữ liệu”.** Trong trường hợp thiếu asset ở runtime, giữ dữ liệu gốc hoặc trạng thái unresolved để có thể sửa sau; nếu conversion sang vật phẩm mới, phải được designer/product chấp thuận.

## 7. Migration theo bậc: nhỏ, có thứ tự, dễ kiểm tra

Giả sử ta có ba schema:

- **V1**: lưu số màn đã mở, số pha lê, danh sách item ID (mỗi occurrence là một đơn vị).
- **V2**: lưu **stable level IDs** và inventory dưới dạng `itemId + quantity`.
- **V3**: bổ sung **reducedMotion** và **contentRevision**; không làm mất inventory/tiến trình.

~~~mermaid
flowchart TD
    A[Đọc JSON] --> B[Đọc schemaVersion]
    B --> C{Phiên bản?}
    C -- 1 --> D[Migrate V1 → V2]
    D --> E[Migrate V2 → V3]
    C -- 2 --> E
    C -- 3 --> F[Validate V3]
    C -- Future/Invalid --> G[Reject read-only; giữ file]
    E --> F
    F --> H[Resolve stable IDs với content hiện có]
    H --> I[Chạy game từ bản copy dữ liệu đã kiểm]
    I --> J[Chỉ commit save mới theo policy]
~~~

### Nguyên tắc migration

1. **Tăng từng bước đã biết**, không viết hàng chục `if(version<...)` làm xung đột.
2. Mỗi bước có **input/output version rõ** và test các invariant.
3. Migrations nên **pure/deterministic** khi có thể; đừng yêu cầu scene phải đang load.
4. Không tự ghi file trong hàm chuyển đổi JSON: tách **parse → migrate → validate → commit**.
5. Không gọi network/cloud/Addressables trong bước biến đổi schema thuần nếu tránh được.
6. Khi một bước không đủ dữ liệu để quyết định, dừng với **migration error**, không tự bịa default có thể gây mất item.
7. Chỉ trả dữ liệu mới khi **toàn bộ chain** thành công.
8. Giữ bản gốc ít nhất qua giai đoạn xác minh và phục hồi được.

## 8. C# mô hình dữ liệu V1, V2, V3 với JsonUtility

`JsonUtility` hỗ trợ các class/field được Unity serialize, nhưng **không serialize `Dictionary<TKey,TValue>` trực tiếp** theo cách JSON serializer tổng quát. Vì thế ví dụ dùng **arrays** và các class có `[Serializable]`.

### SaveModels.cs

~~~csharp
using System;

[Serializable]
public sealed class SaveHeader
{
    public int schemaVersion;
}

[Serializable]
public sealed class SaveV1
{
    public int schemaVersion;
    public int unlockedLevelCount;
    public int crystals;
    public string[] ownedItemIds;
}

[Serializable]
public sealed class ItemStack
{
    public string itemId;
    public int quantity;
}

[Serializable]
public sealed class SaveV2
{
    public int schemaVersion;
    public string[] unlockedLevelIds;
    public int crystals;
    public ItemStack[] inventory;
}

[Serializable]
public sealed class SaveV3
{
    public int schemaVersion;
    public string[] unlockedLevelIds;
    public int crystals;
    public ItemStack[] inventory;
    public bool reducedMotion;
    public string contentRevision;
}
~~~

**Ví dụ này đặt `schemaVersion` trong cùng object với payload để mã ngắn và dễ test**. Với save envelope tách header/payload như mục 5, dùng các DTO và parser tương ứng. Hai thiết kế khác cấu trúc JSON; **không dùng JSON envelope của mục 5 làm input trực tiếp cho `SaveV1` mẫu**.

### Tại sao không serialize GameObject/MonoBehaviour?

- `MonoBehaviour` và `GameObject` đang sống trong scene có vòng đời và reference thay đổi.
- Đọc/ghi whole scene object có thể đưa vào những field runtime không có nghĩa lâu dài.
- Khi prefab bị đổi hoặc scene unload, reference có thể mất dù dữ liệu gameplay vẫn hợp lệ.
- Save DTO nên chứa **dữ liệu có nghĩa nghiệp vụ**: stable IDs, số lượng, trạng thái quest, checkpoint, settings và revision.

**Không suy rằng Unity `JsonUtility` giữ nguyên mọi unknown fields**. Khi deserialize rồi serialize lại, field không có trong DTO có thể bị bỏ. Do đó, **future-version save phải bị từ chối ghi**, thay vì “cố đọc được gì thì đọc” rồi lưu đè.

## 9. C# migrator có thứ tự và kiểm tra bất biến

Mã bên dưới **không động chạm filesystem hay network**. Đầu vào là JSON thuộc schema V1, V2 hoặc V3; đầu ra là `SaveV3` đã được kiểm tra tối thiểu. Ví dụ giả định V1 có tối đa bốn level theo thứ tự cố định trong bản cũ.

### SaveMigrations.cs

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public static class SaveMigrations
{
    public const int LatestSchemaVersion = 3;

    // Thứ tự lịch sử của V1, KHÔNG phải scene order hiện tại.
    private static readonly string[] LegacyLevelOrder =
    {
        "level_intro",
        "level_docks",
        "level_forest",
        "level_boss"
    };

    public static SaveV3 UpgradeToV3(string json)
    {
        if (string.IsNullOrWhiteSpace(json))
            throw new FormatException("Save JSON empty.");

        SaveHeader header =
            JsonUtility.FromJson<SaveHeader>(json);

        if (header == null)
            throw new FormatException("No save header.");

        SaveV3 latest;

        switch (header.schemaVersion)
        {
            case 1:
                SaveV1 v1 = JsonUtility.FromJson<SaveV1>(json);
                latest = FromV2(ToV2(v1));
                break;

            case 2:
                SaveV2 v2 = JsonUtility.FromJson<SaveV2>(json);
                latest = FromV2(v2);
                break;

            case 3:
                latest = JsonUtility.FromJson<SaveV3>(json);
                break;

            default:
                // Gồm schema=0 hoặc schema tương lai.
                throw new NotSupportedException(
                    "Unsupported save schema: " +
                    header.schemaVersion);
        }

        Validate(latest);
        return latest;
    }

    private static SaveV2 ToV2(SaveV1 source)
    {
        if (source == null ||
            source.schemaVersion != 1 ||
            source.unlockedLevelCount < 0 ||
            source.unlockedLevelCount > LegacyLevelOrder.Length ||
            source.crystals < 0 ||
            source.ownedItemIds == null)
        {
            throw new FormatException("Invalid V1 fields.");
        }

        string[] levels =
            new string[source.unlockedLevelCount];

        Array.Copy(
            LegacyLevelOrder, levels, levels.Length);

        // Dictionary chỉ dùng trong migration, không phải
        // field JsonUtility cần serialize.
        var quantities = new Dictionary<string, int>(
            StringComparer.Ordinal);

        foreach (string itemId in source.ownedItemIds)
        {
            if (string.IsNullOrWhiteSpace(itemId))
                throw new FormatException("Blank item ID.");

            quantities.TryGetValue(itemId, out int current);
            quantities[itemId] = checked(current + 1);
        }

        var stacks = new List<ItemStack>();

        foreach (string itemId in source.ownedItemIds)
        {
            // Giữ thứ tự xuất hiện đầu tiên.
            if (!quantities.TryGetValue(
                itemId, out int quantity))
                continue;

            stacks.Add(new ItemStack
            {
                itemId = itemId,
                quantity = quantity
            });

            quantities.Remove(itemId);
        }

        return new SaveV2
        {
            schemaVersion = 2,
            unlockedLevelIds = levels,
            crystals = source.crystals,
            inventory = stacks.ToArray()
        };
    }

    private static SaveV3 FromV2(SaveV2 source)
    {
        if (source == null ||
            source.schemaVersion != 2 ||
            source.unlockedLevelIds == null ||
            source.inventory == null ||
            source.crystals < 0)
        {
            throw new FormatException("Invalid V2 fields.");
        }

        return new SaveV3
        {
            schemaVersion = 3,
            unlockedLevelIds = source.unlockedLevelIds,
            crystals = source.crystals,
            inventory = source.inventory,
            // Default có chủ đích của tính năng mới.
            reducedMotion = false,
            // Không giả vờ biết catalog thực của V2.
            contentRevision = "legacy-unrecorded"
        };
    }

    public static void Validate(SaveV3 value)
    {
        if (value == null ||
            value.schemaVersion != LatestSchemaVersion ||
            value.unlockedLevelIds == null ||
            value.inventory == null ||
            value.crystals < 0 ||
            string.IsNullOrWhiteSpace(value.contentRevision))
        {
            throw new FormatException("Invalid V3 save.");
        }

        var levelSet = new HashSet<string>(
            StringComparer.Ordinal);

        foreach (string levelId in value.unlockedLevelIds)
        {
            if (string.IsNullOrWhiteSpace(levelId) ||
                !levelSet.Add(levelId))
                throw new FormatException(
                    "Invalid or duplicated level ID.");
        }

        var itemSet = new HashSet<string>(
            StringComparer.Ordinal);

        foreach (ItemStack item in value.inventory)
        {
            if (item == null ||
                string.IsNullOrWhiteSpace(item.itemId) ||
                item.quantity <= 0 ||
                !itemSet.Add(item.itemId))
            {
                throw new FormatException(
                    "Invalid inventory stack.");
            }
        }
    }
}
~~~

### Những quyết định đã được viết rõ

- `LegacyLevelOrder` phải lấy từ **ngữ nghĩa của bản V1**, không đọc danh sách scene hiện tại. Nếu bản V1 từng dùng một thứ tự khác, cần lưu logic lịch sử ấy vào migration.
- `ToV2` gộp item ID lặp thành quantity, **không đổi giá trị pha lê**.
- `reducedMotion = false` là **một default có chủ ý**; sản phẩm thật nên xét cài đặt hệ điều hành và hướng dẫn accessibility trước khi chọn default.
- `contentRevision = "legacy-unrecorded"` nói rằng bản cũ **không ghi content revision**, không phải giả vờ người chơi dùng bản catalog hiện tại.
- `Validate` chỉ kiểm tra tính nhất quán cấu trúc; **chưa xác minh level/item IDs tồn tại trong content catalog**. Bước đó cần resolver riêng.
- `JsonUtility` có thể trả giá trị mặc định khi field bị thiếu; vì thế các kiểm tra null và schema version giúp không âm thầm thay missing data bằng zero. Trong sản phẩm cần schema validation đầy đủ hơn và giới hạn kích thước JSON.
- `checked(current + 1)` phát hiện overflow khi cộng số item, thay vì cho quantity âm.
- Code giả định việc thay đổi từ V2 sang V3 không cần sửa danh sách ID; **đổi tên nội dung là một bước khác**, không bị che trong schema migration.

### Không biến đổi hai lần rồi ghi đè

`UpgradeToV3` đưa ra **đối tượng mới** để runtime dùng. Nó **không tự ghi file**. Chỉ sau khi content IDs resolve và các bất biến được xác minh, service lưu mới mới được quyết định commit.

## 10. C# tests: kiểm tra V1 → V3 và dữ liệu không bị mất

Tạo EditMode test assembly trong Unity Test Framework. Tests kiểm tra các giá trị của ví dụ có thể quan sát, không chỉ `Assert.NotNull`.

### SaveMigrationsTests.cs

~~~csharp
using System;
using NUnit.Framework;
using UnityEngine;

public sealed class SaveMigrationsTests
{
    [Test]
    public void V1_ThreeLevelsAndTwentyCrystals_ArePreserved()
    {
        var oldSave = new SaveV1
        {
            schemaVersion = 1,
            unlockedLevelCount = 3,
            crystals = 20,
            ownedItemIds = new[]
            {
                "item.potion_small_old",
                "item.potion_small_old"
            }
        };

        string json = JsonUtility.ToJson(oldSave);
        SaveV3 migrated = SaveMigrations.UpgradeToV3(json);

        Assert.AreEqual(3, migrated.schemaVersion);
        Assert.AreEqual(3, migrated.unlockedLevelIds.Length);
        Assert.AreEqual(
            "level_forest", migrated.unlockedLevelIds[2]);
        Assert.AreEqual(20, migrated.crystals);
        Assert.AreEqual(1, migrated.inventory.Length);
        Assert.AreEqual(
            "item.potion_small_old",
            migrated.inventory[0].itemId);
        Assert.AreEqual(2, migrated.inventory[0].quantity);
        Assert.IsFalse(migrated.reducedMotion);
    }

    [Test]
    public void V2_ToV3_AddsSettingWithoutResettingProgress()
    {
        var oldSave = new SaveV2
        {
            schemaVersion = 2,
            unlockedLevelIds = new[] { "level_intro" },
            crystals = 7,
            inventory = new[]
            {
                new ItemStack
                {
                    itemId = "item.key_red",
                    quantity = 1
                }
            }
        };

        SaveV3 migrated = SaveMigrations.UpgradeToV3(
            JsonUtility.ToJson(oldSave));

        Assert.AreEqual(7, migrated.crystals);
        Assert.AreEqual(
            "level_intro", migrated.unlockedLevelIds[0]);
        Assert.AreEqual(
            "item.key_red", migrated.inventory[0].itemId);
        Assert.AreEqual(
            "legacy-unrecorded", migrated.contentRevision);
    }

    [Test]
    public void UnsupportedFutureSchema_MustNotBeDowngraded()
    {
        var exception = Assert.Throws<NotSupportedException>(
            () => SaveMigrations.UpgradeToV3(
                "{\"schemaVersion\":99}"));

        StringAssert.Contains(
            "Unsupported", exception.Message);
    }

    [Test]
    public void MissingRequiredV1Fields_RejectsSave()
    {
        // ownedItemIds thiếu: không được âm thầm thành
        // kho đồ trống rồi overwrite file gốc.
        Assert.Throws<FormatException>(
            () => SaveMigrations.UpgradeToV3(
                "{\"schemaVersion\":1," +
                "\"unlockedLevelCount\":3," +
                "\"crystals\":20}"));
    }

    [Test]
    public void V3Roundtrip_IsStructurallyValid()
    {
        var latest = new SaveV3
        {
            schemaVersion = 3,
            unlockedLevelIds =
                new[] { "level_intro", "level_docks" },
            crystals = 42,
            inventory = new ItemStack[0],
            reducedMotion = true,
            contentRevision = "content-b"
        };

        SaveV3 read = SaveMigrations.UpgradeToV3(
            JsonUtility.ToJson(latest));

        Assert.AreEqual(42, read.crystals);
        Assert.IsTrue(read.reducedMotion);
        Assert.AreEqual(2, read.unlockedLevelIds.Length);
    }
}
~~~

### Các test còn thiếu ở bản production

- Save JSON bị cắt giữa chừng; file 0 byte; chuỗi quá lớn.
- V1 có `unlockedLevelCount > 4`, âm hoặc không hợp lệ.
- Một ID item null/blank, quantity âm, duplicate level IDs.
- Save V3 thiếu `contentRevision` hoặc một required field khác.
- **Mọi schema lịch sử từng phát hành**, không chỉ V1–V3.
- Migration lặp lại hoặc load-save-load **không làm drift dữ liệu**.
- 1000+ item stacks/quy mô lớn theo game thật, để kiểm tra memory/GC.
- Test native platform Player, không chỉ EditMode/Editor.
- Cloud conflict/reconnect, rollback và crash giữa file operations.

**EditMode PASS không chứng minh dữ liệu trên Android/iOS/WebGL đã sống sót qua kill app, suspend/resume hoặc mất điện.** Những ca đó cần kiểm thử trên thiết bị đích.

## 11. Ghi save an toàn: staging, backup, validation, commit

Migration có thể đúng về mặt chuyển đổi nhưng vẫn mất dữ liệu nếu game **ghi đè file save gốc trước khi xác minh**.

### Quy trình ưu tiên

~~~mermaid
flowchart TD
    A[Đọc file save hiện tại] --> B[Sao lưu bản gốc / giữ immutable snapshot]
    B --> C[Parse schema + migrate trong memory]
    C --> D[Validate structure + business invariants]
    D --> E[Resolve content IDs + prepare recovery]
    E --> F{PASS toàn bộ?}
    F -- Không --> G[Giữ save cũ; báo lỗi/phục hồi]
    F -- Có --> H[Write temporary file]
    H --> I[Reopen + validate bytes và schema]
    I --> J[Commit qua filesystem adapter]
    J --> K[Confirm + chỉ sau đó cleanup theo retention]
~~~

### Ví dụ C# file store cho nền tảng có hỗ trợ `File.Replace`

Mã sau chỉ dùng cho **platform/storage backend mà `File.Replace` đã được kiểm chứng**, chẳng hạn một môi trường desktop phù hợp. **Không mặc định portable** sang mọi mobile sandbox, WebGL/IndexedDB, cloud API hoặc filesystem. Khi không hỗ trợ, dùng **platform-specific adapter có cơ chế safe commit riêng**.

~~~csharp
using System;
using System.IO;
using System.Text;

public static class DesktopSaveStore
{
    public static void CommitV3WithBackup(
        string path, SaveV3 state)
    {
        if (string.IsNullOrWhiteSpace(path))
            throw new ArgumentException(nameof(path));

        SaveMigrations.Validate(state);

        string directory = Path.GetDirectoryName(path);

        if (string.IsNullOrEmpty(directory))
            throw new InvalidOperationException(
                "Save path must have a directory.");

        Directory.CreateDirectory(directory);

        string tempPath = path + ".pending";
        string backupPath = path + ".backup";

        string json = UnityEngine.JsonUtility.ToJson(
            state, true);

        try
        {
            File.WriteAllText(
                tempPath, json, Encoding.UTF8);

            string staged = File.ReadAllText(
                tempPath, Encoding.UTF8);

            SaveMigrations.UpgradeToV3(staged);

            // Commit chỉ sau khi validate temporary file.
            if (File.Exists(path))
            {
                File.Replace(
                    tempPath, path, backupPath);
            }
            else
            {
                File.Move(tempPath, path);
            }
        }
        finally
        {
            // Giữ backup phục vụ phục hồi; chỉ dọn temp.
            if (File.Exists(tempPath))
                File.Delete(tempPath);
        }
    }
}
~~~

### Giới hạn chính xác của ví dụ

1. `File.Replace` và semantics atomic/durability khác theo OS/filesystem; **phải kiểm tra trên target**. Nếu không được hỗ trợ, không “fallback” bằng cách xóa file gốc trước rồi move tệp mới.
2. Mã không dùng `fsync`/flush-to-disk, không đảm bảo sống sót trước **mất điện** trên mọi thiết bị.
3. File `.backup` có thể bị ghi đè ở lần lưu tiếp theo; production cần **backup rotation và retention**.
4. Trong ví dụ, `SaveMigrations.UpgradeToV3(staged)` xác minh cấu trúc, nhưng **không so đủ invariants/asset IDs**, chưa chống sửa save ác ý.
5. `Application.persistentDataPath` giúp lấy vùng lưu của Unity Player, nhưng khả năng truy cập/file APIs khác theo target, đặc biệt WebGL. Không dùng một path string cố định cho mọi hệ.
6. Khi cloud save, bước commit là **API có revision/ETag/conditional write**; không thể dùng `File.Replace` cho cloud.
7. Không gọi file I/O lớn đồng bộ trong một `Update()` hoặc lúc tải scene nhạy cảm; điều phối theo lifecycle và giữ main-thread Unity APIs ở thread phù hợp.
8. Nếu xác minh tệp mới thất bại, **không được xóa bản gốc/backup**, và cần báo trạng thái phục hồi thay vì tự tạo save trắng.

## 12. Loading và recovery: thiếu, lỗi, mới hơn là ba trạng thái

Một hệ thống save không nên chỉ trả `null` rồi game tự tạo profile mới trong mọi tình huống.

| Trạng thái | Ví dụ | Xử lý đề xuất |
| --- | --- | --- |
| **NoSave** | Người chơi lần đầu, chưa có file | Tạo profile mới theo tutorial |
| **LoadOk** | Schema hỗ trợ, validate PASS | Tiếp tục |
| **MigratedInMemory** | V1 được chuyển sang V3, chưa commit | Đợi content validation và save policy |
| **Corrupt** | JSON bị cắt / trường bắt buộc lỗi | Thử backup, hỏi người chơi trước khi reset |
| **FutureVersion** | Save V4 nhưng app chỉ hiểu V3 | Chặn overwrite, hướng cập nhật app |
| **UnknownContent** | Save có item ID không còn trong catalog | Preserve unresolved IDs, dùng alias/tombstone |
| **WrongProfile** | Save thuộc tài khoản khác | Cô lập, không merge tự động |
| **CloudConflict** | Local và remote cùng sửa | Chính sách conflict rõ, không tự chọn một bản theo timestamp |
| **Permission/StorageError** | Disk full, sandbox, bị khóa quyền | Không xác nhận “Saved” khi chưa commit |

### Tránh lỗi mất dữ liệu khi startup

~~~text
SAI:
Load failed → GenerateNewSave() → AutoSave()
→ Dữ liệu cũ có thể đã bị ghi đè.

ĐÚNG:
Load failed → classify error
  ├── NoSave → new profile có chủ đích
  ├── Corrupt → read backup / recovery UI
  ├── FutureVersion → read-only / prompt update
  └── UnknownContent → preserve and diagnose
~~~

**Không đổi `Corrupt` thành `NoSave`** để game “khởi động được” rồi báo QA là PASS. Đây là cách phổ biến khiến lỗi data loss bị che đi.

## 13. Tương thích nội dung: asset ID, scene và prefab

Ngay cả khi JSON đã migrate, runtime cần đảm bảo những ID được tham chiếu còn giải được.

### Các loại reference thường gặp

| Dữ liệu lưu | Nên lưu | Tránh lưu |
| --- | --- | --- |
| **Level** | Stable `level_forest` ID | Build scene index hiện tại |
| **Checkpoint** | `level_forest/checkpoint_bridge` | World position duy nhất khi map có thể đổi |
| **Item** | `item.health_small` + quantity | Prefab `GetInstanceID()` |
| **Quest** | `quest.chapter1_escape` + state | Tên hiển thị “Thoát khỏi rừng” |
| **Cosmetic** | Stable cosmetic entitlement + selected ID | Material instance runtime |
| **World entities** | Persistent GUID do game quản lý và scope theo scene | NetworkObjectId làm khóa xuyên session |
| **Dialogue** | Story state/stable node IDs | Row index trong script localization |

### Các trường hợp cần chiến lược

- **Rename:** ID cũ được map sang ID mới.
- **Move asset folder:** nếu dùng stable game ID, không cần đổi save.
- **Split item:** một ID cũ thành nhiều ID mới; cần rule rõ về quantity/giá trị.
- **Merge item:** nhiều ID thành một, cần cộng quantity theo chính sách và tránh overflow.
- **Remove limited event item:** giữ tombstone hoặc chuyển đổi được phê duyệt; không âm thầm xóa.
- **Delete level/checkpoint:** đưa tới một checkpoint an toàn theo bảng mapping được kiểm thử; giữ quest completion.
- **Localization change:** thay đổi bản dịch tên item không được ảnh hưởng stable ID.

**ID ổn định là hợp đồng gameplay**, còn `Addressables address`, asset path và Unity GUID là những cơ chế asset reference với semantics riêng. Có thể map stable game ID → Addressables AssetReference, thay vì lưu trực tiếp chuỗi address làm tiến trình lâu dài.

## 14. C# resolver: đổi tên ID có kiểm soát, không xóa unknown

Một resolver đơn giản cho phép giữ nguyên unknown ID để nhân viên QA/đội LiveOps có thể phục hồi, thay vì lọc item khỏi inventory.

### ContentIdResolver.cs

~~~csharp
using System;
using System.Collections.Generic;

public static class ContentIdResolver
{
    // Bảng alias có version, được duyệt bởi content owner.
    private static readonly Dictionary<string, string>
        ItemAliases = new Dictionary<string, string>(
            StringComparer.Ordinal)
        {
            ["item.potion_small_old"] = "item.health_small",
            ["item.red_key_old"] = "item.key_red"
        };

    // Tập ID được runtime/catalog hiện tại công nhận.
    // Trong sản phẩm, lấy từ content manifest có kiểm soát.
    private static readonly HashSet<string> ActiveItemIds =
        new HashSet<string>(StringComparer.Ordinal)
        {
            "item.health_small",
            "item.key_red",
            "item.fire_sword"
        };

    public static bool TryResolveItem(
        string savedId,
        out string currentId)
    {
        currentId = null;

        if (string.IsNullOrWhiteSpace(savedId))
            return false;

        string candidate = ItemAliases.TryGetValue(
            savedId, out string mapped)
            ? mapped : savedId;

        if (!ActiveItemIds.Contains(candidate))
            return false;

        currentId = candidate;
        return true;
    }
}
~~~

### Không bỏ dữ liệu khi resolver trả false

~~~csharp
// Demo: inventory trong SaveV3 vẫn giữ itemId gốc.
// Nếu chưa resolve, UI có thể dùng biểu tượng "Chưa tải".
foreach (ItemStack stack in save.inventory)
{
    if (ContentIdResolver.TryResolveItem(
        stack.itemId, out string currentId))
    {
        // Dùng currentId để tải asset/khởi tạo UI.
    }
    else
    {
        // Báo diagnostic, giữ stack trong save.
// KHÔNG xóa stack khỏi danh sách gốc.
    }
}
~~~

**Lưu ý:** alias map có thể tạo **hai stacks cùng current ID** khi save chứa cả tên cũ và tên mới. Nếu thật sự chuyển inventory sang ID mới, cần bước **merge có kiểm tra overflow**, deterministic và có test. Ví dụ resolver chỉ phục vụ **tra cứu runtime**, không âm thầm sửa save.

### Khi nào dùng tombstone?

Nếu một item đã ngừng tồn tại vĩnh viễn nhưng người chơi từng sở hữu, tombstone có thể ghi `oldId`, quantity và lý do để hiển thị compensation flow hoặc xử lý hỗ trợ. **Không coi “unknown item” là một khoản hoàn tiền tự động**; cần chính sách nghiệp vụ và chống trao thưởng lặp.

## 15. Addressables và catalog: một content update cũng là phiên bản

Unity Addressables có thể nạp assets theo catalog và bundles bên ngoài Player. Khi binary giữ nguyên nhưng remote catalog thay đổi, **game vẫn có thể hiển thị gameplay khác**.

~~~mermaid
flowchart TD
    A[Player binary v2.4.0] --> B[Saved contentRevision = A]
    A --> C[Active catalog revision B]
    B --> D[Content ID resolver / migration table]
    C --> D
    D --> E{Tất cả references resolve?}
    E -- Có --> F[Load assets B]
    E -- Không --> G[Keep unresolved data, report, recovery]
~~~

### Những lỗi cần tránh

- Xóa Addressables key/asset trong bản B trong khi save A vẫn tham chiếu tới nó.
- Rebuild remote bundles và **ghi đè tại cùng URL đã cache lâu** khiến client lấy nội dung không đồng bộ.
- Release new catalog trước khi upload đủ bundles cần thiết.
- Cho player tải content của mùa sau khi client vẫn dùng code không hiểu nội dung ấy.
- Quên migrate gameplay item IDs sau khi asset path/prefab đổi.
- Quên giữ catalog/bundles cũ khi còn client hợp lệ đang sử dụng.

### Quy trình triển khai an toàn

1. Khóa **content revision** và manifest IDs/tombstones cho mỗi release.
2. Tạo catalog/bundles tương thích với phạm vi client được hỗ trợ.
3. Upload **toàn bộ assets** tới URLs versioned/immutable khi có thể.
4. Validate integrity, hash và availability trước khi publish entry/catalog pointer.
5. Kiểm tra **Client A + Catalog A** đang chạy, **Client B + Catalog B** chạy và trường hợp client A nhìn thấy update pointer.
6. Không cho client cũ tải catalog mới **không tương thích**; dùng minimum client version/content compatibility policy.
7. Giữ content cũ tới hết thời gian hỗ trợ/rollback; không purge trước khi chắc chắn.
8. Ghi active catalog/version vào telemetry nếu cần truy vết, không chỉ app version.

**Phát hành Addressables content update và phát hành Unity binary là hai trục độc lập.** Một test “APK không đổi” không chứng minh dữ liệu content không đổi.

## 16. Cloud save và nhiều thiết bị: đồng bộ không phải copy file mới nhất

Ví dụ một tài khoản chơi trên hai máy:

~~~text
Device A: save revision 11, crystals=20
Device B: tải revision 11, đi chơi và crystals=25
Device A: offline tiêu 5 crystals, state=15
Device B: upload revision 12, state=25
Device A: kết nối lại với local state=15
~~~

Chọn “timestamp mới nhất” hoặc “crystals lớn hơn” **không đủ**. Bên A đã chi tiêu, B đã kiếm thêm; hợp nhất cần **quy tắc tài khoản, giao dịch, progression và xung đột**.

### Hợp đồng cloud save tối thiểu

| Khái niệm | Mục đích |
| --- | --- |
| **Authenticated profile** | Không gán dữ liệu A cho người B |
| **Server revision/ETag** | Conditional write, phát hiện client dùng base revision cũ |
| **Operation/event IDs** | Hạn chế ghi trùng giao dịch khi retry |
| **Conflict policy** | Player chọn, merge có luật hoặc authoritative server |
| **Schema version** | Server/client biết cách đọc biến thể dữ liệu |
| **Content revision** | Xác định ID/asset/quest state cần resolve |
| **Backup/revision history** | Có đường khôi phục khi migrate lỗi |

### Khi nào merge được?

- **Cài đặt UI như âm lượng:** có thể dùng lựa chọn theo profile/time nếu policy cho phép.
- **Progression monotonic** (level unlocked): có thể hợp nhất bằng union **nếu thật sự chỉ tăng và không có điều kiện reset**.
- **Tiền tệ/inventory tiêu hao:** không union/max tùy tiện. Dùng ledger/transactions hoặc yêu cầu giải quyết conflict.
- **Purchase entitlement:** xác minh từ store/backend, không hợp nhất dựa trên cờ local.

### Điều kiện retry an toàn

Khi cloud API timeout sau khi server nhận request, retry phải dùng **revision/operation ID phù hợp**, tránh tạo giao dịch lặp. Không tự gửi ghi đè toàn bộ cloud document từ client cũ nếu server revision đã thay đổi.

## 17. Rollback và staged rollout: client cũ chưa chắc đọc được save mới

Một rollback tưởng đơn giản: phát hiện bug trên bản 2.4.0, gỡ bản đó và cho người chơi cài lại 2.3.0. Nhưng người chơi 2.4.0 đã ghi save V3, trong khi 2.3.0 chỉ đọc V1.

### Chiến lược có thể chọn

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Forward-only schema** | Migration đơn giản, chỉ nâng cấp | Không thể rollback client trực tiếp nếu đã ghi V3 |
| **Dual-read, delayed-write** | Client mới đọc V1 nhưng tạm tiếp tục ghi V1 | Giới hạn feature data mới, tăng phức tạp |
| **Compatibility window** | Server hỗ trợ nhiều schema/protocol có thời hạn | Cần test ma trận client × server × content |
| **Read-only downgrade** | Không phá file tương lai | Người chơi bản cũ tạm không lưu được |
| **Reverse migration được xác minh** | Có thể hỗ trợ rollback dữ liệu | Rủi ro mất field mới; chi phí test lớn |
| **Server-side restore** | Cloud có revision history có thể khôi phục | Cần quyền và quy trình, không tự undo giao dịch |

**Không nên hứa “có nút rollback trong store nên dữ liệu luôn an toàn”.** Khả năng downgrade có thể bị store/OS giới hạn; quan trọng hơn, **save format mới có thể không đọc được ở bản cũ**.

### Staged rollout với mixed versions

- Một tỷ lệ người chơi dùng binary mới, còn nhiều người vẫn dùng binary cũ.
- Backend/remote content phải công bố **minimum supported client version** và policy phù hợp.
- Migration cloud ở server cần tương thích với tất cả clients còn được hỗ trợ.
- Nếu không bảo đảm dual-write/read, giữ dữ liệu mới ở vùng riêng hoặc chặn client cũ ghi đè.
- Rollout phải có **stop criteria**: tăng load failures, rollback requests, lost currency, unknown content IDs.
- Kiểm tra **account chơi luân phiên hai thiết bị dùng hai phiên bản khác nhau**, không chỉ nâng cấp một chiều.

## 18. Lưu dữ liệu khi game đang chạy: thời điểm và ownership

Unity không bảo đảm scene unload, app pause, quit và process kill theo cùng một thứ tự trên mọi nền tảng.

### Những lúc thường cần checkpoint save

1. Khi hoàn thành màn hoặc checkpoint được server/game logic xác nhận.
2. Khi nhận/tiêu currency và thay đổi inventory quan trọng.
3. Khi người chơi thay đổi setting cần nhớ.
4. Trước khi chuyển scene quan trọng, nhưng không chặn gameplay vô thời hạn.
5. Khi app pause/background nếu còn thời gian xử lý; không coi đây là cơ hội duy nhất để lưu.
6. Khi có autosave định kỳ, phải đảm bảo không ghi chồng khi đang migration/commit.

### Cần phân biệt

- **Snapshot in-memory** được gameplay xác nhận.
- **Save write pending** đang được ghi.
- **Save durable/committed** đã nhận kết quả từ storage adapter.
- **Cloud sync pending/complete** là trạng thái khác.

**Không hiển thị “Đã đồng bộ đám mây” chỉ vì lưu local thành công.** UI có thể hiển thị trạng thái local save và cloud sync tách biệt.

### Unity lifecycle và thread safety

- Lấy state Unity objects trên main thread/owner hợp lệ, rồi chuyển thành DTO ổn định.
- Thao tác file lớn có thể chạy async/worker context phù hợp, nhưng không gọi tùy tiện UnityEngine API từ thread pool.
- Tránh dùng `OnDestroy()` làm nơi lưu duy nhất: process kill/crash không đảm bảo callback.
- Khi autosave trùng với migration/cloud upload, dùng **serialization of writes** và revision token, không để file save bị ghi đè ngoài thứ tự.

## 19. Telemetry và hỗ trợ khi migration thất bại

Khi bản mới ra production, cần đo **số người được migrate thành công và số người bị chặn**, không chỉ crash rate.

| Metric/log | Dùng để phát hiện |
| --- | --- |
| `save_read_success_rate` | Tỷ lệ load được dữ liệu |
| `migration_attempts_by_schema` | Có người chơi dùng schema lịch sử nào |
| `migration_failures_by_step` | V1→V2 hay V2→V3 lỗi |
| `future_schema_rejections` | Client cũ đang gặp save mới |
| `unresolved_content_ids` | Catalog/alias thiếu |
| `backup_restore_count` | Lỗi write/corruption |
| `cloud_conflict_rate` | Multi-device merge sai hoặc không tương thích |
| `progress_integrity_failures` | Mất inventory/currency/quest so với baseline |
| `active_catalog_revision` | Binary và content có đang khớp không |
| `save_write_duration_p95` | Save có gây giật gameplay hay không |

### Log một sự kiện thất bại an toàn

~~~json
{
  "event": "SAVE_MIGRATION_FAILED",
  "buildId": "release-2.4.0-qa3",
  "platform": "Android",
  "sourceSchema": 1,
  "targetSchema": 3,
  "step": "V1_TO_V2",
  "errorCode": "LEGACY_LEVEL_COUNT_OUT_OF_RANGE",
  "contentRevision": "content-b",
  "profileReference": "pseudonymous-session-token"
}
~~~

**Đây là event ví dụ, không phải log thật.** Không gửi toàn bộ file save, tiền tệ, tên thật, account ID, token auth hoặc thông tin thanh toán vào telemetry nếu không cần. Pseudonymous IDs cũng cần privacy policy và thời gian lưu phù hợp.

### Điều cần làm khi tỷ lệ lỗi tăng

1. Chặn rollout hoặc remote catalog update nếu vượt ngưỡng release gate.
2. Đóng băng artifact/catalog hiện tại để giữ chứng cứ.
3. Lưu sample lỗi đã loại dữ liệu nhạy cảm, build ID và schema.
4. Tái hiện trên bản sao save **không phải profile production trực tiếp**.
5. Phát hành fix mới với migration/recovery; **không xóa save lỗi** để giảm crash metric.
6. Tách một lỗi do schema khỏi lỗi do content alias/cloud permissions.

## 20. Ma trận kiểm thử tương thích nhiều phiên bản

| Test ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| **M01** | Fresh install bản mới | Tạo schema hiện tại; chơi và save/load |
| **M02** | Nâng cấp save V1→V3 | Giữ level, crystals, item quantity |
| **M03** | Nâng cấp save V2→V3 | Cài setting mới, không reset progress |
| **M04** | Save V3 load/save/load | Không drift field quan trọng |
| **M05** | Missing/corrupt JSON | Có recovery; không overwrite save gốc |
| **M06** | Save schema V99 | Reject + read-only, không ghi đè |
| **M07** | Item ID rename | Alias đúng, giữ quantity |
| **M08** | Item bị loại/không resolve | Preserve unresolved, không mất item |
| **M09** | Scene/checkpoint bị đổi | Spawn ở checkpoint an toàn, giữ quest |
| **M10** | Addressables catalog B và save content A | Resolve hoặc báo lỗi rõ |
| **M11** | Remote content đang update | Không trộn bundles cũ/mới |
| **M12** | Kill app giữa ghi file | Backup/recovery theo platform |
| **M13** | Disk full/permission denied | Không báo Saved; không mất bản cũ |
| **M14** | Hai thiết bị cùng sửa cloud save | Conflict phát hiện, không overwrite mù |
| **M15** | Client cũ nhìn thấy save mới | Không phá V3 data |
| **M16** | Rollback staged rollout | Có đường recover, hoặc BLOCKED rõ |
| **M17** | Account switch/reconnect | Không trộn save của hai tài khoản |
| **M18** | Settings/reducedMotion mới | Default đúng, reload giữ lựa chọn |
| **M19** | Android/iOS suspend-resume | Không mất checkpoint/setting |
| **M20** | WebGL reload / browser storage | Save behavior đúng policy, không nhầm cache |
| **M21** | Migration nhiều bản liên tiếp | V1→V2→V3 lặp an toàn |
| **M22** | Dữ liệu lớn/long session | Không gây spike CPU/GC/memory bất thường |

### Tách cấp kiểm thử

- **Unit/EditMode:** migration functions, validators, content aliases, invariant checks.
- **PlayMode:** SaveCoordinator, scene transitions, prefab resolution và UI error states.
- **Player/device:** Android/iOS/PC/WebGL storage, app kill, suspend/resume, cài mới/nâng cấp.
- **Cloud staging:** account identity, conditional writes, conflicts, rollback.
- **Release candidate:** kiểm bằng **cùng artifact hash/content revision** dự định phát hành.

**Bản build trong Editor không thay thế bài test update trên thiết bị.** Dù SaveMigrationsTests PASS, Android storage/Google Play update và iOS sandbox/file paths vẫn cần thử thật.

## 21. Bài thực hành: giữ ba màn, hai mươi pha lê và item sau nâng cấp

### Bối cảnh

Game Unity giả định có `MainMenu`, `LevelIntro`, `Docks`, `Forest` và `Boss`. Phiên bản cũ lưu V1 dưới dạng số level đã mở và mảng item IDs. Bản mới lưu V3, đưa stable IDs và quantity inventory, thêm tùy chọn **reducedMotion**, đồng thời đổi tên một item.

### Dữ kiện xuất phát

| Trường | Giá trị trước nâng cấp |
| --- | --- |
| App cũ | `2.3.0` |
| App mới | `2.4.0` |
| Save schema cũ | V1 |
| Save schema mới | V3 |
| `unlockedLevelCount` | **3** |
| `crystals` | **20** |
| `ownedItemIds` | Hai lần `item.potion_small_old` |
| Màn V1 theo thứ tự lịch sử | `level_intro`, `level_docks`, `level_forest`, `level_boss` |
| Item alias | `item.potion_small_old → item.health_small` |
| New setting | `reducedMotion`, default của ví dụ = false |
| Content cũ | `content-a` |
| Content mới | `content-b` |
| Kỳ vọng | Không mất màn, crystals hoặc item quantity |

### Phần A — Unit migration

1. Tạo các DTO `SaveV1`, `SaveV2`, `SaveV3` với field giống ví dụ.
2. Chạy `UpgradeToV3` trên dữ liệu V1, xác nhận ba IDs: Intro, Docks, Forest.
3. Xác nhận `crystals == 20`.
4. Xác nhận inventory sau gộp gồm một stack có **quantity = 2**.
5. Xác nhận `reducedMotion == false` theo default đã định nghĩa.
6. Thử JSON thiếu `ownedItemIds` và `schemaVersion = 99`; kết quả phải **reject**, không ghi V3 trống.
7. Serialize V3 rồi load lại, so các field quan trọng.
8. Tạo test item ID không được resolve; giữ stack unresolved để phục hồi.

### Phần B — Content migration và scene

9. Cấu hình `ContentIdResolver` để map `item.potion_small_old` sang `item.health_small`.
10. Thử item prefab có asset path mới; game vẫn hiển thị đúng item và quantity.
11. Chuyển Scene từ Intro sang Docks, load lại save, xác nhận màn Forest vẫn mở.
12. Kiểm tra checkpoint ID nếu một scene đã thay bố cục.
13. Thêm item event không còn trong catalog: **không xóa quantity** khi load.
14. Với Addressables, xác nhận content B đã upload đúng, ID và catalog phù hợp build mới.
15. Thử nhận JSON V3 khi chạy client chỉ hiểu V1: phải **từ chối ghi**, không chuyển thành save V1 im lặng.

### Phần C — File, cloud và vận hành

16. Sao chép save V1 **trước khi thử**. Không sửa trực tiếp hồ sơ gốc trong môi trường thử nghiệm.
17. Thực hiện một tuyến **fresh install** với profile mới; ghi kết quả riêng.
18. Thực hiện một tuyến **upgrade** từ save V1 đã chốt, không uninstall giữa hai bản nếu test là nâng cấp app.
19. Giả lập crash/disk full khi staging write; chứng minh backup/recovery theo platform policy.
20. Nếu game có cloud, dùng hai test accounts/devices thử conditional write và xung đột.
21. Thử chuyển app về background khi load scene rồi khôi phục; kiểm tra save trạng thái.
22. Ghi build ID, contentRevision, device/OS, Unity version, output logs và kết quả đã đo.

### Bảng ghi kết quả

| Ca | Trước cập nhật | Sau cập nhật kỳ vọng | Kết quả đo |
| --- | --- | --- | --- |
| Màn mở | 3 | **3 IDs đúng** | … |
| Pha lê | 20 | **20** | … |
| Potion stack | 2 IDs V1 | **1 stack quantity 2** | … |
| Potion asset | ID cũ | Render item `item.health_small` | … |
| Reduced motion | Không có | Default false | … |
| V3 roundtrip | Chưa áp dụng | Data không đổi | … |
| Future schema | `99` | Reject, giữ file | … |
| Unknown content ID | ID không có | Preserve, báo diagnostics | … |
| Crash giữa ghi | Save V1 hợp lệ | Có recovery, không mất dữ liệu | … |
| Cloud conflict | Hai thay đổi cùng revision | Conflict được phát hiện | … |
| Rollback | Client cũ chỉ đọc V1 | Không overwrite V3 | … |

Dấu “…” là **chưa được thực nghiệm**, không phải PASS. Các giá trị kỳ vọng được suy từ dữ kiện và các phép chuyển đổi đã thiết kế; trên thiết bị thật phải có log/readback trước và sau.

### Tự đối chiếu

- V1 có `unlockedLevelCount = 3` theo `LegacyLevelOrder` → V3 có `level_intro`, `level_docks`, `level_forest`.
- **20 pha lê phải vẫn là 20** khi không có giao dịch nào trong lúc update.
- Hai occurrence `item.potion_small_old` → một stack quantity **2**; resolver tra sang `item.health_small` mà không làm mất quantity.
- Bản 2.4.0 thêm reducedMotion; default của code ví dụ là **false** và có thể thay theo policy accessibility.
- `contentRevision = legacy-unrecorded` ở save sau migration thể hiện **không biết chính xác revision nguồn**; runtime phải reconcile với catalog B trước khi commit metadata cuối.
- Save schema `99` được từ chối; không downgrade.
- Bản cũ đọc V3 không an toàn trừ khi có compatibility plan đã kiểm chứng.
- Kết quả EditMode PASS **chưa đủ** để đánh dấu file write/upgrade/cloud Player PASS.

### Điều kiện nghiệm thu

1. Toàn bộ schema từng được phát hành nằm trong **supported reader/migration matrix**.
2. V1→V3 giữ chính xác progress/items/currency theo bất biến.
3. Stable ID và content migration được xử lý riêng, không âm thầm xóa unknown IDs.
4. Save mới chỉ được commit sau parse/migration/content validation.
5. Có backup/recovery; không reset thành profile trắng vì lỗi đọc file.
6. Cloud sync không overwrite khi revision/profile không khớp.
7. Rollback có policy rõ, không cho client cũ phá file tương lai.
8. Có tests cả **fresh install và update**, trên thiết bị/target cần hỗ trợ.
9. Có logging/schema/content revision/build ID nhưng không lộ dữ liệu riêng tư.
10. Chưa có bằng chứng là **NOT_TESTED/BLOCKED**, không tự công bố PASS.

## 22. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra |
| --- | --- | --- |
| Cập nhật xong về Level 1 | Đổi scene order; không migrate count→IDs | So legacy map và save readback |
| Tiền tệ trở về 0 | Missing field thành default, save đè lên file cũ | Kiểm schema/backup và migration logs |
| Inventory có số lượng sai | Gộp duplicate IDs sai hoặc merge 2 lần | Test quantity và idempotence |
| Item hiển thị icon trống | Content ID resolve nhưng Addressables asset chưa có | Catalog/asset availability và alias |
| Item biến mất | Unknown ID bị lọc khỏi inventory | Kiểm logic resolver, restore backup |
| App cũ xóa field mới | Future schema bị deserialize rồi save lại | Read-only reject / version gate |
| Cloud save A đè B | Không conditional write theo revision | Server ETag/revision và conflict policy |
| Save bị cắt do kill app | Ghi trực tiếp file gốc | Staging/backup/platform storage |
| Save vừa ghi nhưng UI nói chưa đồng bộ | Local commit xong, cloud pending | Tách local/cloud status |
| Test Editor PASS, mobile FAIL | Filesystem/lifecycle khác | Player/device upgrade tests |
| Cùng app version nhưng catalog khác | Remote content update | Log content revision/hash |
| Rollback không load | Save writer mới hơn reader cũ | Compatibility matrix/delayed-write |
| User đổi account bị mất tiến trình | Save namespace/profile bị trộn | Identity verification và account scope |
| Quest mất sau bản vá | Quest ID đổi/removed | Stable IDs/tombstones |
| Game crash khi item prefab bị xóa | Runtime cho rằng content ID luôn tồn tại | Resolver error path/fallback UI |

### Thứ tự chẩn đoán

1. Xác nhận **build ID, app version, save schema, content revision**.
2. Giữ **bản sao file gốc và backup**; không ghi đè để “test nhanh”.
3. Tìm migration step thất bại: parse/schema, V1→V2, V2→V3, validate.
4. Nếu cấu trúc PASS, kiểm **content ID resolution**, Addressables catalog và scene reference.
5. Nếu chỉ xảy ra qua cloud, kiểm profile/auth/revision/conflict.
6. Nếu chỉ xảy ra trên target, kiểm file path, storage API, lifecycle và kill/restart.
7. So snapshot trước và sau theo **bất biến nghiệp vụ**, không chỉ crash-free.
8. Chỉ sau khi xác định lỗi mới triển khai fix/hotfix với test hồi quy và staged rollout.

## 23. Câu hỏi ôn tập

1. Vì sao `Application.version` không nên dùng thay `schemaVersion`?
2. Save schema và content revision khác nhau ở trách nhiệm nào?
3. Vì sao game có thể migrate JSON thành công nhưng vẫn làm mất inventory?
4. Backward và forward compatibility khác nhau thế nào?
5. Nếu client V1 đọc save V3, vì sao không nên deserialize rồi ghi lại?
6. Những field nào hữu ích trong save envelope?
7. Tại sao không lưu `GetInstanceID()` hoặc scene index làm reference lâu dài?
8. Khi item được đổi tên, tại sao nên dùng stable ID/alias thay vì tên hiển thị?
9. Vì sao unknown item ID không nên bị loại tự động?
10. Tại sao cần tách migration schema và content resolution?
11. Cách `V1 unlockedLevelCount` có thể làm sai tiến trình sau đổi scene order?
12. Khi nào migration phải reject thay vì tự dùng giá trị 0?
13. Vì sao hàm migration nên tránh tự ghi file hoặc gọi network?
14. Trong ví dụ V1, hai item ID giống nhau được biến đổi thành gì?
15. Mã `UpgradeToV3` sẽ làm gì khi gặp schema version 99?
16. Vì sao EditMode test không chứng minh crash-safe save trên Android/iOS?
17. Chép temp file lên file gốc có chắc atomic trên mọi nền tảng không?
18. Tại sao cần backup/validation trước commit?
19. `File.Replace` có phù hợp mọi Unity build targets, nhất là WebGL, không?
20. Cloud revision/ETag giúp tránh loại ghi đè nào?
21. Khi một thiết bị kiếm và một thiết bị tiêu pha lê, vì sao không lấy giá trị lớn hơn?
22. Tại sao không tin entitlement mua hàng từ một cờ local?
23. Khi Addressables catalog đổi mà binary không đổi, cần ghi dấu vết gì?
24. Rollback bản game có tự rollback save schema không?
25. Cần hai tuyến fresh-install và upgrade vì sao?
26. Nếu P95 thời gian save tăng sau bản vá, cần đo trên hệ nào trước khi kết luận lỗi?
27. Khi migration fail ở production, vì sao không nên reset save để giảm crash metric?
28. Điều kiện tối thiểu nào cho phép đánh dấu một phiên bản **giữ dữ liệu thành công**?

## 24. Tài liệu để đối chiếu trên Unity và nền tảng đích

- [Unity Manual — JSON Serialization](https://docs.unity3d.com/Manual/JSONSerialization.html): giới hạn và hành vi `JsonUtility`, field serialization và JSON workflow.
- [Unity Scripting API — Application.persistentDataPath](https://docs.unity3d.com/ScriptReference/Application-persistentDataPath.html): nơi lưu persistent data theo platform, cần xác minh trên Player.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@latest): EditMode/PlayMode và kiểm thử migration có thể lặp lại.
- [Unity Addressables documentation](https://docs.unity3d.com/Packages/com.unity.addressables@latest): catalog, remote assets, content update và lifecycle references.
- [Unity Scripting API — JsonUtility](https://docs.unity3d.com/ScriptReference/JsonUtility.html): `ToJson`/`FromJson` và những loại dữ liệu được hỗ trợ.

Khi dùng cloud save, PlayFab, Steam Cloud, UGS, nền tảng console hoặc backend tự viết, cần đối chiếu **revision/conditional-write semantics và chính sách account** của đúng SDK hiện hành. Không áp `File.Replace` ở local file cho cloud và coi đó là giao dịch tương đương.

**Kết luận:** Bảo đảm tương thích qua nhiều phiên bản Unity là bài toán **bảo toàn ý nghĩa dữ liệu**, không chỉ giữ file JSON đọc được. Hãy **đặt phiên bản schema riêng**, migrate qua các bước nhỏ có test, sử dụng **stable content IDs và alias/tombstones** khi đổi tài nguyên, rồi **validate/backup trước commit**. Với Addressables, cloud save và staged rollout, phải biết client nào dùng content revision nào và ngăn client cũ ghi đè schema mới. Chỉ coi bản phát hành an toàn khi **đúng tiến trình, số lượng vật phẩm, currency, quest và cài đặt** còn nguyên qua các tuyến nâng cấp được kiểm thử trên **Player/thiết bị đích**.

