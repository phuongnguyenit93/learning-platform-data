# Tách định nghĩa vật phẩm bằng ScriptableObject khỏi số lượng trong từng ô kho

Trong game Unity, người chơi có thể có **ba bình máu ở ô số 1** và **hai bình máu ở ô số 7**. Cả hai ô đều là cùng một loại vật phẩm, sử dụng cùng tên, icon, mô tả, trọng lượng quy ước và giới hạn xếp chồng. Nhưng **số lượng thuộc về từng ô**, không thuộc về asset định nghĩa bình máu. Nếu viết `ItemDefinition.quantity = 3` trên `ScriptableObject`, khi một hệ thống khác sửa thành 2, mọi nơi cùng tham chiếu asset ấy có thể nhìn thấy số lượng mới: kho người chơi, cửa hàng, phần thưởng và prefab nhặt đồ trở nên phụ thuộc sai vào nhau.

Bài thuộc chương **Mẫu gameplay Unity** của module **GAME_UNITY**: thiết kế game bằng scene, GameObject/prefab, C#/`MonoBehaviour`, hình ảnh, âm thanh, lưu tài nguyên và kiểm thử trên thiết bị đích. Ta sẽ dùng `ScriptableObject` làm **định nghĩa dùng chung**, giữ `itemId + quantity` trong **dữ liệu runtime của ô**, viết mô hình kho có thao tác thêm, chuyển, tách/gộp và tiêu hao có kiểm tra; sau đó kết nối UI, lưu game, xử lý multiplayer và kiểm thử NUnit. Ví dụ dựa trên Unity C# thông thường, không đòi một framework inventory bên ngoài.

## 1. Hai câu hỏi khác nhau: “Đây là vật phẩm gì?” và “Ô này có bao nhiêu?”

Hãy phân biệt **định nghĩa loại vật phẩm** với **trạng thái của một slot**:

| Thuộc tính | Thuộc đâu? | Ví dụ | Vì sao |
| --- | --- | --- | --- |
| ID loại vật phẩm ổn định | `ItemDefinition` (ScriptableObject) | `potion.health.small` | Cùng mọi bình máu nhỏ |
| Tên hiển thị/localization key | `ItemDefinition` | “Bình máu nhỏ” | Phục vụ tooltip/UI, không phải trạng thái từng ô |
| Sprite icon | `ItemDefinition` | Biểu tượng chai đỏ | Dùng chung texture/atlas, không copy vào mỗi ô |
| Loại vật phẩm, giới hạn stack | `ItemDefinition` | `maxStack = 5` | Quy tắc của loại vật phẩm |
| Số lượng đang có | `InventorySlotData` | Ô 1: 3, ô 7: 2 | Khác nhau theo container và thời điểm |
| Ô số mấy, thứ tự sắp xếp | Inventory/container | `slotIndex = 7` | Vị trí là cấu trúc kho, không thuộc asset |
| Chủ sở hữu/kho nào | Inventory owner | `player-01` | Mỗi người chơi/ruơng có trạng thái riêng |
| Độ bền/roll chỉ số riêng | Instance data (nếu cần) | Kiếm A: 73/100, kiếm B: 20/100 | Hai kiếm cùng loại chưa chắc được gộp |
| Trạng thái được lưu | Save DTO/backend | `itemId` và `quantity` | Không serialize cả asset vào save giao thức |

**Quy tắc chính:** `ItemDefinition` trả lời “vật này **là gì và có quy tắc gì**”; `InventorySlotData` trả lời “ô này **đang chứa gì và bao nhiêu**”. Một người có nhiều kho và hai người dùng cùng catalog thì các kho **không** chia sẻ quantity, dù các ô có thể dùng cùng reference đến một `ItemDefinition`.

```text
                   ASSET (project / dùng chung)
             ItemDefinition: potion.health.small
                  Icon = red_potion.png
                  MaxStack = 5
                          │
               catalog tra bằng ItemId
              ┌───────────┴───────────┐
              ▼                       ▼
     INVENTORY PLAYER A         INVENTORY PLAYER B
      Slot[0]: id, qty=3        Slot[0]: id, qty=1
      Slot[6]: id, qty=2        Slot[4]: id, qty=5
             │                         │
         UI / save A                 UI / save B
```

**Phản ví dụ:** trong `ItemDefinition` có field `public int Quantity` rồi `pickup.definition.Quantity++`. Tất cả pickup cùng asset sẽ đổi quantity cùng lúc, và giá trị có thể tồn tại không mong muốn trong phiên Editor do cách Unity quản lý asset/runtime. Đừng dùng ScriptableObject như một “biến global chứa số vật phẩm” nếu yêu cầu là kho của từng người chơi.

### 1.1. Những dữ liệu gần nhau nhưng không đồng nghĩa

- **Catalog**: danh mục các loại vật phẩm tồn tại trong bản game; không chứa hàng tồn của player.
- **Inventory**: tập hợp ô và số lượng thuộc một chủ sở hữu, rương, kho lưu trữ hoặc cửa hàng.
- **Stack**: số đơn vị cùng loại đang xếp vào một ô, tối đa `maxStack`.
- **Pickup**: thực thể ở scene với loại vật phẩm và số lượng có thể nhặt; không phải bản thân `ItemDefinition`.
- **Equipment**: vật phẩm đã trang bị, đôi khi cần định danh cá thể và chỉ số riêng, không thể biểu diễn đủ bằng item ID + quantity.
- **Currency**: có thể là tài nguyên ngoài kho (ví tiền/ledger) thay vì một ô; tùy game design.

Không ép mọi loại dữ liệu thành một danh sách `ScriptableObject` có `Quantity`. Hãy chọn mô hình tối thiểu đáp ứng hành vi gameplay, lưu trữ và mạng của sản phẩm.

## 2. Vì sao ScriptableObject phù hợp cho định nghĩa vật phẩm?

`ScriptableObject` là Unity asset giữ dữ liệu có thể dùng chung mà không cần tạo một `GameObject`/`MonoBehaviour` cho từng bản sao của loại vật phẩm. Khi nhiều prefab hoặc UI tham chiếu cùng một item asset, Unity dùng reference đến **cùng definition** thay vì tự nhân bản tên/icon/rule trong mỗi scene.

Ví dụ project:

```text
Assets/Game/Items/
  Definitions/
    Potion_HealthSmall.asset
    Potion_ManaSmall.asset
    Sword_Bronze.asset
  Catalog/
    MainItemCatalog.asset
  Runtime/
    InventoryModel.cs
    InventoryService.cs
    InventorySlotView.cs
  Prefabs/
    Pickup_HealthPotion.prefab
    InventorySlotUI.prefab
```

Đây là cấu trúc minh họa, không phải quy tắc bắt buộc. Ngay cả khi định nghĩa nằm trong Addressables, item ID trong save vẫn phải ổn định qua việc đổi tên file/di chuyển thư mục, và UI cần chính sách tải icon/tooltip khi asset chưa sẵn sàng.

### 2.1. File ItemDefinition.cs

Tạo ScriptableObject có những field **mang ý nghĩa của loại vật phẩm**; **không** có `Quantity`:

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "ItemDefinition",
    menuName = "Game/Inventory/Item Definition")]
public sealed class ItemDefinition : ScriptableObject
{
    [SerializeField] private string itemId;
    [SerializeField] private string displayName;
    [SerializeField] private Sprite icon;
    [SerializeField, Min(1)] private int maxStack = 1;

    public string ItemId => itemId;
    public string DisplayName => displayName;
    public Sprite Icon => icon;
    public int MaxStack => maxStack;

#if UNITY_EDITOR
    private void OnValidate()
    {
        if (maxStack < 1)
            maxStack = 1;
    }
#endif
}
```

Trong Inspector, tạo `Potion_HealthSmall.asset` với:

```text
Item ID:      potion.health.small
Display Name: Bình máu nhỏ
Icon:         red_potion (Sprite)
Max Stack:    5
```

**Quan trọng:**

- `DisplayName` chỉ dùng minh họa; bản địa hóa thực tế nên dùng **Localization String Table key** hoặc reference phù hợp, **không** dùng tên hiển thị để xác định vật phẩm.
- `itemId` phải là **ID ổn định và duy nhất** trong catalog/game version, không phải tên asset hay `GetInstanceID()`. Đổi tên file `Potion_HealthSmall.asset` không nên thay ID save.
- `MaxStack` quy định cho loại item, nhưng việc từng ô có `Quantity` bao nhiêu chỉ nằm trong model runtime.
- `OnValidate` giúp giữ số stack hợp lệ khi chỉnh trong Editor; **không thay thế** kiểm tra catalog/runtime và không nên thực hiện migration save ở đây.
- Các property read-only giúp code gameplay tránh thao tác sửa asset thông thường; Unity vẫn có thể deserialize/edit asset. Cần **quy ước không thay definition tại runtime**, và kiểm soát việc sửa khi review.
- Nếu cần thay quy tắc stack từ 5 thành 3 sau một bản cập nhật, **save cũ có stack 5 có thể không hợp lệ**. Đó là migration dữ liệu, không phải lý do để tự cắt quantity khi load.

### 2.2. Những field không nên đưa vào ItemDefinition

```csharp
// PHẢN VÍ DỤ – không triển khai kiểu này.
public sealed class BadItemDefinition : ScriptableObject
{
    public string itemId;
    public Sprite icon;
    public int quantity;       // Sai: thuộc về inventory slot.
    public int equippedSlot;   // Sai: trạng thái player.
    public bool owned;         // Sai: mỗi player có quyền khác nhau.
}
```

Hãy tự hỏi: “Nếu hai người chơi cầm cùng một item, thuộc tính này **phải bằng nhau** hay **có thể khác nhau**?” Nếu có thể khác nhau, nhiều khả năng nó thuộc **runtime state/instance/owner** chứ không phải definition. Riêng độ bền, rarity roll, enchant và unique ID cần một `ItemInstanceState` khi mỗi bản sao là một cá thể khác biệt.

## 3. ItemCatalog: ID ổn định và một nơi kiểm quy tắc stack

Dùng item IDs cho save/network giúp dữ liệu độc lập với vị trí asset trong project. Nhưng string ID chỉ có ích khi có **catalog tra cứu và phát hiện trùng**. Một catalog có hai definition cùng `potion.health.small` sẽ khiến kết quả phục hồi phụ thuộc thứ tự asset, một lỗi rất khó điều tra.

### 3.1. Hợp đồng quy tắc thuần C#

Tạo `IItemRules.cs` và `ItemCatalog.cs`. Inventory model chỉ cần **ID và max stack**, không cần biết UI icon hay Unity lifecycle.

```csharp
public interface IItemRules
{
    bool TryGetMaxStack(string itemId, out int maxStack);
}
```

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[CreateAssetMenu(
    fileName = "ItemCatalog",
    menuName = "Game/Inventory/Item Catalog")]
public sealed class ItemCatalog : ScriptableObject, IItemRules
{
    [SerializeField] private List<ItemDefinition> definitions =
        new List<ItemDefinition>();

    private Dictionary<string, ItemDefinition> byId;

    private void OnEnable()
    {
        byId = null; // Rebuild sau deserialize/domain reload.
    }

#if UNITY_EDITOR
    private void OnValidate()
    {
        byId = null; // Tránh giữ cache cũ khi sửa Inspector.
    }
#endif

    private bool BuildIndexIfNeeded()
    {
        if (byId != null)
            return true;

        var index = new Dictionary<string, ItemDefinition>(
            StringComparer.Ordinal);

        foreach (ItemDefinition definition in definitions)
        {
            if (definition == null ||
                string.IsNullOrWhiteSpace(definition.ItemId) ||
                definition.MaxStack < 1)
            {
                Debug.LogError(
                    "ItemCatalog: invalid/null item definition.", this);
                return false;
            }

            if (index.ContainsKey(definition.ItemId))
            {
                Debug.LogError(
                    "ItemCatalog: duplicate ID " + definition.ItemId,
                    this);
                return false;
            }

            index.Add(definition.ItemId, definition);
        }

        byId = index;
        return true;
    }

    public bool TryGet(
        string itemId, out ItemDefinition definition)
    {
        definition = null;

        return !string.IsNullOrWhiteSpace(itemId) &&
               BuildIndexIfNeeded() &&
               byId.TryGetValue(itemId, out definition);
    }

    public bool TryGetMaxStack(
        string itemId, out int maxStack)
    {
        maxStack = 0;

        if (!TryGet(itemId, out ItemDefinition definition))
            return false;

        maxStack = definition.MaxStack;
        return true;
    }
}
```

**Thiết lập:** tạo `MainItemCatalog.asset`; kéo đúng các `ItemDefinition` được hỗ trợ vào danh sách. Trong production có thể dùng Addressables/registry hoặc build-time generated catalog, nhưng vẫn cần cơ chế **detect duplicate, missing ID và version change**. Không dựa vào `Resources.FindObjectsOfTypeAll<ItemDefinition>()` để xây danh mục tùy tiện: asset nào được load có thể khác giữa Editor và Player.

**Lưu ý cache:** ví dụ lưu dictionary trong ScriptableObject. Unity thường khởi tạo lại khi deserialize/domain reload; nếu game cho phép **hot-reload definitions tại runtime**, phải có đường rebuild/invalidating cache có kiểm soát. Không dùng catalog runtime như nơi sửa số lượng player. **Editor validation tốt hơn** là kiểm tra toàn catalog trong CI/AssetPostprocessor hoặc một Editor test, nhưng bài này giữ API nhỏ để tập trung vào ranh giới dữ liệu.

### 3.2. ID bị đổi, asset bị xóa hoặc catalog chưa sẵn sàng

| Trạng thái | Hệ quả nếu save chỉ có item ID | Chính sách nên chọn |
| --- | --- | --- |
| Đổi tên file asset, ID giữ nguyên | Save vẫn tra được | An toàn nếu references/cập nhật catalog đúng |
| Đổi `itemId` từ A sang B | Save cũ không nhận diện | Tạo migration mapping A → B có version |
| Xóa item định nghĩa khỏi catalog | Slot cũ trở thành unknown | Từ chối/đưa vào mục quarantine để hỗ trợ, không âm thầm xóa |
| Definition chưa tải vì Addressables | UI có thể chưa có icon | Giữ ID/quantity, load definition/fallback theo lifecycle |
| Hai asset trùng ID | Tra cứu mơ hồ | Fail-fast, không chọn “asset đầu tiên” |
| Giảm `maxStack` | Các stack cũ có thể vượt giới hạn mới | Migration phân bổ lại ô/vault, không cắt mất item |

Một key như `potion.health.small` là **định danh dữ liệu**, không được dịch theo locale. Name/description có thể đổi từ Việt sang Anh, còn save ID không thay đổi.

## 4. Thiết kế ô kho: dữ liệu runtime và save DTO

Một ô trống nên có **không ID, số lượng 0**. Một ô có item phải có **ID hợp lệ và số lượng trong khoảng 1..MaxStack**. Đừng dùng quantity = 0 nhưng vẫn giữ ItemId cũ vì UI, giao dịch kéo-thả và save sẽ hiểu khác nhau.

### 4.1. InventorySlotData.cs

```csharp
using System;

[Serializable]
public struct InventorySlotData
{
    // Hai field này dành cho save/runtime slot, KHÔNG phải
    // field của ScriptableObject.
    public string ItemId;
    public int Quantity;

    public bool IsEmpty =>
        string.IsNullOrEmpty(ItemId) && Quantity == 0;

    public static InventorySlotData Empty =>
        default(InventorySlotData);
}

[Serializable]
public sealed class InventorySnapshot
{
    public int SchemaVersion = 1;
    public System.Collections.Generic.List<InventorySlotData> Slots =
        new System.Collections.Generic.List<InventorySlotData>();
}
```

`InventorySlotData` là **struct**: `GetSlot()` trả về **bản sao**; UI không thể trực tiếp sửa kho bằng việc chỉnh quantity của bản sao. Dùng `[Serializable]` và **public fields** để phù hợp cách `JsonUtility` xử lý DTO đơn giản trong Unity. Với save phức tạp, có thể dùng serializer khác nhưng phải quản lý schema/version và bảo mật phù hợp.

**Bất biến của một ô**:

```text
Empty:
    ItemId = null / ""
    Quantity = 0

Occupied:
    ItemId thuộc catalog
    1 <= Quantity <= ItemDefinition.MaxStack

Invalid:
    ItemId rỗng, Quantity = 4
    ItemId có giá trị, Quantity = 0
    ItemId không tồn tại trong catalog
    Quantity < 0 hoặc vượt MaxStack
```

Do các field của DTO là public để serialize, **không đưa thẳng reference tới mảng nội bộ cho UI**. Một model giữ mảng private và trả value copy sẽ bảo vệ bất biến tốt hơn.

## 5. InventoryModel: thêm, gộp, tách, chuyển và tiêu hao an toàn

Dưới đây là một model thuần C#, không phụ thuộc `MonoBehaviour`. Nó nhận `IItemRules` để biết `maxStack`, lưu state của từng slot và cho phép gameplay/service quyết định khi nào phát event UI. Tất cả thao tác đều **all-or-nothing**: nếu không đủ chỗ hoặc dữ liệu sai, state giữ nguyên.

### 5.1. InventoryModel.cs

```csharp
using System;
using System.Collections.Generic;

public sealed class InventoryModel
{
    private readonly IItemRules rules;
    private readonly InventorySlotData[] slots;

    public int SlotCount => slots.Length;

    public InventoryModel(IItemRules itemRules, int slotCount)
    {
        if (itemRules == null)
            throw new ArgumentNullException(nameof(itemRules));

        if (slotCount <= 0)
            throw new ArgumentOutOfRangeException(nameof(slotCount));

        rules = itemRules;
        slots = new InventorySlotData[slotCount];
    }

    // Trả một bản sao của slot, không rò rỉ mảng private.
    public InventorySlotData GetSlot(int index)
    {
        if (!IsValidIndex(index))
            throw new ArgumentOutOfRangeException(nameof(index));

        return slots[index];
    }

    private bool IsValidIndex(int index)
    {
        return index >= 0 && index < slots.Length;
    }

    private bool GetRule(string id, out int maxStack)
    {
        maxStack = 0;

        return !string.IsNullOrWhiteSpace(id) &&
               rules.TryGetMaxStack(id, out maxStack) &&
               maxStack >= 1;
    }

    public bool TryAdd(string itemId, int amount)
    {
        if (amount <= 0 ||
            !GetRule(itemId, out int maxStack))
            return false;

        // Đo tổng dung lượng trống TRƯỚC khi thay đổi.
        // Dùng long để tránh overflow khi có nhiều slot.
        long freeCapacity = 0;
        foreach (InventorySlotData slot in slots)
        {
            if (slot.IsEmpty)
            {
                freeCapacity += maxStack;
            }
            else if (slot.ItemId == itemId)
            {
                freeCapacity += maxStack - slot.Quantity;
            }
        }

        if (freeCapacity < amount)
            return false; // Không cấp một nửa phần thưởng.

        int remaining = amount;

        // 1. Ưu tiên lấp các stack cùng loại.
        for (int i = 0; i < slots.Length && remaining > 0; i++)
        {
            InventorySlotData slot = slots[i];
            if (slot.ItemId != itemId)
                continue;

            int canTake = maxStack - slot.Quantity;
            int taken = Math.Min(remaining, canTake);

            slot.Quantity += taken;
            slots[i] = slot;
            remaining -= taken;
        }

        // 2. Tạo stack mới ở các slot trống.
        for (int i = 0; i < slots.Length && remaining > 0; i++)
        {
            if (!slots[i].IsEmpty)
                continue;

            int taken = Math.Min(remaining, maxStack);
            slots[i] = new InventorySlotData
            {
                ItemId = itemId,
                Quantity = taken
            };
            remaining -= taken;
        }

        return remaining == 0;
    }

    // Chuyển từ một ô sang ô trống hoặc ô cùng loại.
    // Không tự swap hai item khác loại.
    public bool TryMove(int fromIndex, int toIndex, int amount)
    {
        if (!IsValidIndex(fromIndex) ||
            !IsValidIndex(toIndex) ||
            fromIndex == toIndex || amount <= 0)
            return false;

        InventorySlotData source = slots[fromIndex];
        InventorySlotData target = slots[toIndex];

        if (source.IsEmpty ||
            amount > source.Quantity ||
            !GetRule(source.ItemId, out int maxStack))
            return false;

        if (!target.IsEmpty &&
            !string.Equals(target.ItemId, source.ItemId,
                StringComparison.Ordinal))
            return false;

        int targetQuantity = target.IsEmpty
            ? 0 : target.Quantity;

        if (targetQuantity > maxStack - amount)
            return false;

        // Hai thay đổi đều được xác nhận hợp lệ rồi mới commit.
        InventorySlotData nextSource = source;
        nextSource.Quantity -= amount;

        if (nextSource.Quantity == 0)
            nextSource = InventorySlotData.Empty;

        InventorySlotData nextTarget = new InventorySlotData
        {
            ItemId = source.ItemId,
            Quantity = targetQuantity + amount
        };

        slots[fromIndex] = nextSource;
        slots[toIndex] = nextTarget;
        return true;
    }

    public bool TryConsume(string itemId, int amount)
    {
        if (amount <= 0 || !GetRule(itemId, out int ignoredMax))
            return false;

        long available = 0;

        foreach (InventorySlotData slot in slots)
        {
            if (slot.ItemId == itemId)
                available += slot.Quantity;
        }

        if (available < amount)
            return false; // Không tiêu thụ nửa chừng.

        int remaining = amount;
        for (int i = slots.Length - 1;
             i >= 0 && remaining > 0; i--)
        {
            InventorySlotData slot = slots[i];
            if (slot.ItemId != itemId)
                continue;

            int consumed = Math.Min(slot.Quantity, remaining);
            slot.Quantity -= consumed;
            remaining -= consumed;

            slots[i] = slot.Quantity == 0
                ? InventorySlotData.Empty : slot;
        }

        return remaining == 0;
    }

    public InventorySnapshot Capture()
    {
        var snapshot = new InventorySnapshot
        {
            SchemaVersion = 1,
            Slots = new List<InventorySlotData>(slots)
        };

        return snapshot; // Clone, không lộ array nội bộ.
    }

    public bool TryRestore(InventorySnapshot snapshot)
    {
        if (snapshot == null ||
            snapshot.SchemaVersion != 1 ||
            snapshot.Slots == null ||
            snapshot.Slots.Count != slots.Length)
            return false;

        // Validate TOÀN BỘ rồi mới ghi dữ liệu.
        foreach (InventorySlotData slot in snapshot.Slots)
        {
            if (slot.IsEmpty)
                continue;

            if (string.IsNullOrWhiteSpace(slot.ItemId) ||
                slot.Quantity <= 0 ||
                !GetRule(slot.ItemId, out int maxStack) ||
                slot.Quantity > maxStack)
                return false;
        }

        for (int i = 0; i < slots.Length; i++)
            slots[i] = snapshot.Slots[i];

        return true;
    }
}
```

### 5.2. Bất biến và lý do hai vòng thêm đồ

Giả sử `maxStack = 5` và kho có 3 ô:

```text
Trước:  [Potion × 3] [Potion × 4] [Empty]

TryAdd("potion.health.small", 3)

Vòng 1 – lấp stack:
        [Potion × 5] [Potion × 5] [Empty]

Vòng 2 – không còn số lượng nên không dùng ô trống:
        [Potion × 5] [Potion × 5] [Empty]
```

Ở ví dụ này 3 đơn vị đã được lấp vào hai stack nên **ô trống vẫn trống**. Không tạo ô `Potion × 0`. Nếu yêu cầu **4 đơn vị**, kết quả đúng là:

```text
Trước:   [Potion × 3] [Potion × 4] [Empty]
Sau:     [Potion × 5] [Potion × 5] [Potion × 1]
```

Nếu yêu cầu **9 đơn vị**, chỉ còn `2 + 1 + 5 = 8` chỗ, nên trả `false` và **giữ nguyên mọi ô**. Đây là khác biệt giữa hợp đồng **all-or-nothing** và “thêm được bao nhiêu thì thêm”. Game có thể chọn partial-loot, nhưng lúc đó API phải trả **số đã thêm và số còn lại** thay vì dùng bool làm như toàn bộ đã nhận.

**Thứ tự:** model lấp stack đang có từ trái sang phải, dùng ô trống từ trái sang phải, và tiêu hao từ phải sang trái. Đây là quyết định có chủ đích để test được; một game muốn “tiêu stack ít trước” hoặc giữ vị trí hotbar có thể dùng chính sách khác, nhưng phải nêu rõ.

### 5.3. Tách và gộp một stack

`TryMove(from, to, amount)` có hai trường hợp:

- **Tách:** ô đích trống, ví dụ `[Potion × 5, Empty]` rồi chuyển 2 → `[Potion × 3, Potion × 2]`.
- **Gộp:** ô đích cùng item và đủ chỗ, ví dụ `[Potion × 3, Potion × 1]` rồi chuyển 2 → `[Potion × 1, Potion × 3]`.

Nếu ô đích đã đủ 5 hoặc là vật phẩm khác, hàm trả `false` và không sửa. **Không tự swap** đồ khác loại trong `TryMove`, bởi thao tác swap cần hợp đồng khác: nếu hai vật phẩm có kích thước/điều kiện ô khác nhau, việc đổi chỗ có thể không hợp lệ.

Trong code production, callback kéo-thả UI chỉ phát **ý định chuyển từ slot X sang slot Y với số lượng N**; model hoặc server kiểm quyền và bất biến. Đừng chỉnh `sourceText.text`, `destinationText.text` trước rồi hy vọng đó là trạng thái gameplay thật.

### 5.4. Một giới hạn có chủ ý

`TryAdd` và `TryConsume` ở model trên giả định mọi ô đang tuân thủ bất biến vì **constructor khởi tạo trống** và `TryRestore` kiểm hợp lệ. Không cho code ngoài mutate mảng private. Nếu mở API `SetSlotUnchecked` để debug hoặc deserialize trực tiếp vào array, phải kiểm dữ liệu lại trước mọi thao tác; nếu không, một slot có quantity vượt max có thể làm phép tính sức chứa sai.

Model cũng chưa xử lý **trọng lượng tổng, slot equipment chỉ nhận vũ khí, item binding, locked slots, quest item, two-handed equipment hoặc item instance có durability**. Bổ sung quy tắc khi game có nhu cầu, đừng kéo hết logic vào definition/MonoBehaviour một cách không phân lớp.

## 6. Kết nối model với scene và MonoBehaviour

Model thuần cần một owner trong Unity để các hệ thống gameplay gọi vào và phát sự kiện cho UI. `InventoryService` dưới đây sở hữu một instance của model; nếu có nhiều người chơi/kho, **mỗi owner có instance riêng**, cùng dùng chung catalog asset.

### 6.1. InventoryService.cs

```csharp
using System;
using UnityEngine;

public sealed class InventoryService : MonoBehaviour
{
    [SerializeField] private ItemCatalog catalog;
    [SerializeField, Min(1)] private int slotCount = 20;

    public InventoryModel Model { get; private set; }

    public event Action InventoryChanged;

    private void Awake()
    {
        if (catalog == null)
        {
            Debug.LogError("Missing item catalog.", this);
            enabled = false;
            return;
        }

        Model = new InventoryModel(catalog, slotCount);
    }

    public bool TryCollect(ItemDefinition definition, int amount)
    {
        if (Model == null || definition == null)
            return false;

        bool ok = Model.TryAdd(definition.ItemId, amount);
        if (ok)
            InventoryChanged?.Invoke();

        return ok;
    }

    public bool TryMove(int from, int to, int amount)
    {
        if (Model == null)
            return false;

        bool ok = Model.TryMove(from, to, amount);
        if (ok)
            InventoryChanged?.Invoke();

        return ok;
    }

    public bool TryUse(string itemId, int amount)
    {
        if (Model == null)
            return false;

        bool ok = Model.TryConsume(itemId, amount);
        if (ok)
            InventoryChanged?.Invoke();

        return ok;
    }

    public bool TryLoad(InventorySnapshot snapshot)
    {
        if (Model == null)
            return false;

        bool ok = Model.TryRestore(snapshot);
        if (ok)
            InventoryChanged?.Invoke();

        return ok;
    }
}
```

**Lắp trong scene:** tạo GameObject `PlayerInventory` hoặc game-level service được tạo cùng player data, gắn `InventoryService` và catalog. Với game single-player, service có thể sống qua scene; cần quyết định tạo mới/load save đúng một lần và tránh hai service cùng ghi một hồ sơ. Với multiplayer, **service có thẩm quyền đặt trên server/owner inventory state** (xem mục 9) chứ không tự tạo một kho độc lập trên mọi máy.

### 6.2. Pickup từ scene có quantity riêng

Một prefab pickup có thể tham chiếu chung `Potion_HealthSmall.asset`, nhưng **mỗi GameObject pickup có số lượng riêng**:

```csharp
using UnityEngine;

public sealed class ItemPickup : MonoBehaviour
{
    [SerializeField] private ItemDefinition definition;
    [SerializeField, Min(1)] private int amount = 1;
    [SerializeField] private InventoryService inventory;

    public void Collect()
    {
        if (definition == null || inventory == null)
            return;

        if (inventory.TryCollect(definition, amount))
        {
            // Chỉ xóa pickup khi toàn bộ số lượng đã được nhận.
            Destroy(gameObject);
        }
        else
        {
            // UI: kho đầy, không tiêu thụ pickup.
        }
    }
}
```

Prefab `ItemPickup` dùng chung định nghĩa vật phẩm và vẫn có field `amount` trên **instance**. Hai pickup có thể cùng `ItemDefinition` nhưng một cái `amount = 1`, một cái `amount = 4`. Khi người chơi nhặt, số trong kho đổi, **asset không đổi**.

**Bảo vệ nhặt trùng:** ví dụ này cho single-player; một collision có thể gọi nhiều lần trong frame hoặc hai client cùng gửi lệnh nhặt. Production cần kiểm **đã nhặt chưa**, quyền, khoảng cách, state pickup và xử lý duy nhất ở server/logic owner trước khi despawn. Không coi `Destroy(gameObject)` ở client là cơ chế chống gian lận.

### 6.3. UI chỉ đọc model và resolve definition

Gắn `InventorySlotView` lên prefab ô UI. Ví dụ dùng `UnityEngine.UI.Image` và TextMeshPro:

```csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class InventorySlotView : MonoBehaviour
{
    [SerializeField] private Image iconImage;
    [SerializeField] private TMP_Text quantityText;

    public void Show(InventorySlotData slot, ItemCatalog catalog)
    {
        if (slot.IsEmpty)
        {
            if (iconImage != null)
            {
                iconImage.sprite = null;
                iconImage.enabled = false;
            }

            if (quantityText != null)
                quantityText.text = string.Empty;

            return;
        }

        ItemDefinition definition = null;
        bool found = catalog != null &&
            catalog.TryGet(slot.ItemId, out definition);

        if (iconImage != null)
        {
            iconImage.sprite = found ? definition.Icon : null;
            iconImage.enabled = found && definition.Icon != null;
        }

        if (quantityText != null)
        {
            quantityText.text = found
                ? (slot.Quantity > 1 ? slot.Quantity.ToString() : "")
                : "?";
        }
    }
}
```

Phần quantity text ở đây chỉ ẩn số 1 để UI gọn; nếu yêu cầu khả năng tiếp cận, tooltip/accessible label vẫn nên nói **“1 bình máu”**, và nếu localize số thì dùng locale/culture của game, không hard-code chuỗi display thành ID gameplay.

Tạo panel dùng một danh sách slot views đã gắn Inspector:

```csharp
using UnityEngine;

public sealed class InventoryPanel : MonoBehaviour
{
    [SerializeField] private InventoryService inventory;
    [SerializeField] private ItemCatalog catalog;
    [SerializeField] private InventorySlotView[] views;

    private void OnEnable()
    {
        if (inventory != null)
            inventory.InventoryChanged += Refresh;

        Refresh();
    }

    private void Start()
    {
        // Khi Awake của service chạy sau OnEnable của panel,
        // Start sẽ thử refresh thêm một lần sau Awake.
        Refresh();
    }

    private void OnDisable()
    {
        if (inventory != null)
            inventory.InventoryChanged -= Refresh;
    }

    private void Refresh()
    {
        if (inventory == null || inventory.Model == null ||
            views == null)
            return;

        int count = Mathf.Min(
            views.Length, inventory.Model.SlotCount);

        for (int i = 0; i < count; i++)
        {
            if (views[i] != null)
                views[i].Show(
                    inventory.Model.GetSlot(i), catalog);
        }
    }
}
```

**Ranh giới:** UI không có field riêng `quantity` làm source of truth, không tự cộng số khi click pickup. Thao tác thành công qua `InventoryService` sẽ phát `InventoryChanged`; panel nhận event và đọc snapshot từng ô. UI khác (HUD, tooltip, quickbar) có thể subscribe cùng sự kiện mà không làm sai state.

**Event lifecycle:** đăng ký ở `OnEnable`, hủy ở `OnDisable`, không giữ listener từ scene đã unload. Nếu panel hiển thị 100 ô và thay đổi liên tục, có thể dùng event `SlotChanged(index)`/batch changes để refresh ít hơn; trước tiên hãy đảm bảo đúng, rồi đo Canvas rebuild/GC trên thiết bị đích.

## 7. Save/load: ghi loại vật phẩm và số lượng, không ghi asset state

Một save đơn giản có thể chứa:

```json
{
  "SchemaVersion": 1,
  "Slots": [
    {"ItemId": "potion.health.small", "Quantity": 3},
    {"ItemId": "sword.bronze", "Quantity": 1},
    {"ItemId": null, "Quantity": 0}
  ]
}
```

**Không** lưu `ScriptableObject` bằng cách serialize toàn bộ `ItemDefinition` rồi restore thành asset mới mỗi lần. Nếu lưu trực tiếp reference asset trong Unity scene/prefab thì Unity có cơ chế tham chiếu serialized theo asset/GUID; đó là **quan hệ authoring trong build**, khác với **schema file save độc lập** sẽ tồn tại qua những lần update, đổi tên đường dẫn và dịch nội dung.

### 7.1. Capture và restore ở mức DTO

`InventoryModel.Capture()` tạo **bản sao dữ liệu**. Ví dụ nối với serialization có sẵn của Unity:

```csharp
// Ví dụ trong save service (không phải code lưu file hoàn chỉnh).
InventorySnapshot snapshot = inventory.Model.Capture();
string json = UnityEngine.JsonUtility.ToJson(snapshot);

// Lần sau, sau khi đã khởi tạo catalog + model:
InventorySnapshot restored =
    UnityEngine.JsonUtility.FromJson<InventorySnapshot>(json);

if (!inventory.TryLoad(restored))
{
    // Không sửa inventory khi snapshot lỗi.
    // Hiển thị lỗi / phục hồi bản sao / migration có kiểm soát.
}
```

`JsonUtility` xử lý được những DTO đơn giản sử dụng `[Serializable]` và public fields như trên. Trong save thật cần **schema version**, đường ghi an toàn (file tạm rồi commit theo khả năng platform), xử lý mất quyền/dung lượng, mã hóa hoặc integrity tùy threat model, và kiểm tính tương thích với cloud/account. Không đưa một `ItemCatalog.asset` vào JSON vì tên icon/display thay đổi theo version.

### 7.2. Thay đổi maxStack và dung lượng kho

Đây là tình huống migration quan trọng. Bản A có `maxStack = 5` và ba ô:

```text
[Potion × 5] [Potion × 4] [Empty]
```

Bản B giảm `maxStack = 3`, tổng số bình vẫn là **9**. Để bảo toàn tiến trình, một migration hợp lệ có thể phân phối lại:

```text
[Potion × 3] [Potion × 3] [Potion × 3]
```

Nếu chỉ có **hai ô**, tổng sức chứa mới là 6 và **3 bình còn dư**: game cần **overflow mailbox/vault, nâng cấp số ô, quy tắc trả lại hoặc chặn migration** theo thiết kế, không tự cắt 3 bình. `TryRestore` của bài **cố ý từ chối snapshot vượt max**, để bước migration/backup có cơ hội xử lý đúng thay vì mất item âm thầm.

Tương tự, nếu giảm slot count từ 20 còn 15, không thể `RemoveRange` dữ liệu từ ô 16–20 mà không biết đang chứa gì. Save migration phải giải bài toán **toàn bộ kho**, không chỉ mỗi ô.

### 7.3. Item ID thay đổi hoặc mất định nghĩa

Đổi `potion.health.small` thành `consumable.hp.small` cần một bảng mapping có version:

```text
Schema v1: potion.health.small
     │ migration do game định nghĩa, có kiểm thử
     ▼
Schema v2: consumable.hp.small
```

Phải xác nhận không có hai ID cũ được map nhầm cùng một vật phẩm với quantity cộng trùng, không làm mất phân biệt vật phẩm khác loại. Khi một ID hoàn toàn không còn tồn tại trong catalog mới, có thể lưu record **unknown/quarantine** để hỗ trợ chứ không tự thay thành vật phẩm giá trị cao khác hoặc loại bỏ im lặng.

**Đổi tên asset không phải đổi ID.** Giữ `ItemId` ổn định giúp save không phụ thuộc đường dẫn asset và cho phép localization name/icon đổi theo ngôn ngữ mà không thay số lượng.

## 8. NUnit tests: cùng definition, nhiều ô nhưng quantity độc lập

Mô hình thuần C# dễ test mà không cần tạo ScriptableObject asset hay mở Unity scene. Dùng `FakeRules` để kiểm chính xác stack limits; test ItemCatalog/asset references riêng bằng Unity Edit Mode nếu cần.

### 8.1. InventoryModelTests.cs

```csharp
using System;
using System.Collections.Generic;
using NUnit.Framework;

public sealed class InventoryModelTests
{
    private sealed class FakeRules : IItemRules
    {
        private readonly Dictionary<string, int> maxStacks =
            new Dictionary<string, int>
            {
                { "potion.health.small", 5 },
                { "sword.bronze", 1 }
            };

        public bool TryGetMaxStack(string id, out int maxStack)
        {
            return maxStacks.TryGetValue(id, out maxStack);
        }
    }

    [Test]
    public void SameDefinition_CanOccupyDifferentSlots()
    {
        var inventory = new InventoryModel(new FakeRules(), 3);

        Assert.IsTrue(
            inventory.TryAdd("potion.health.small", 12));

        Assert.AreEqual(5, inventory.GetSlot(0).Quantity);
        Assert.AreEqual(5, inventory.GetSlot(1).Quantity);
        Assert.AreEqual(2, inventory.GetSlot(2).Quantity);

        // Chuyển 3 từ ô 0 sang ô 2; cùng ID nhưng quantity khác.
        Assert.IsTrue(inventory.TryMove(0, 2, 3));
        Assert.AreEqual(2, inventory.GetSlot(0).Quantity);
        Assert.AreEqual(5, inventory.GetSlot(2).Quantity);
    }

    [Test]
    public void NotEnoughCapacity_DoesNotPartiallyGrant()
    {
        var inventory = new InventoryModel(new FakeRules(), 2);
        Assert.IsTrue(
            inventory.TryAdd("potion.health.small", 8));

        InventorySnapshot before = inventory.Capture();

        Assert.IsFalse(
            inventory.TryAdd("potion.health.small", 3));

        Assert.AreEqual(
            before.Slots[0].Quantity,
            inventory.GetSlot(0).Quantity);
        Assert.AreEqual(
            before.Slots[1].Quantity,
            inventory.GetSlot(1).Quantity);
    }

    [Test]
    public void SplitIntoEmptySlot_AndConsumeExactAmount()
    {
        var inventory = new InventoryModel(new FakeRules(), 3);

        Assert.IsTrue(
            inventory.TryAdd("potion.health.small", 5));
        Assert.IsTrue(inventory.TryMove(0, 1, 2));

        Assert.AreEqual(3, inventory.GetSlot(0).Quantity);
        Assert.AreEqual(2, inventory.GetSlot(1).Quantity);

        Assert.IsTrue(
            inventory.TryConsume("potion.health.small", 4));

        int remaining =
            inventory.GetSlot(0).Quantity +
            inventory.GetSlot(1).Quantity;
        Assert.AreEqual(1, remaining);

        Assert.IsFalse(
            inventory.TryConsume("potion.health.small", 2));
        Assert.AreEqual(1, inventory.GetSlot(0).Quantity +
                           inventory.GetSlot(1).Quantity);
    }

    [Test]
    public void NonStackableItem_UsesOnePerSlot()
    {
        var inventory = new InventoryModel(new FakeRules(), 2);

        Assert.IsTrue(inventory.TryAdd("sword.bronze", 2));
        Assert.AreEqual(1, inventory.GetSlot(0).Quantity);
        Assert.AreEqual(1, inventory.GetSlot(1).Quantity);
        Assert.IsFalse(inventory.TryAdd("sword.bronze", 1));
    }

    [Test]
    public void InvalidRestore_LeavesCurrentStateUnchanged()
    {
        var inventory = new InventoryModel(new FakeRules(), 2);
        Assert.IsTrue(
            inventory.TryAdd("potion.health.small", 4));

        var invalid = new InventorySnapshot
        {
            SchemaVersion = 1,
            Slots = new List<InventorySlotData>
            {
                new InventorySlotData
                {
                    ItemId = "potion.health.small",
                    Quantity = 6 // MaxStack chỉ 5.
                },
                InventorySlotData.Empty
            }
        };

        Assert.IsFalse(inventory.TryRestore(invalid));
        Assert.AreEqual(4, inventory.GetSlot(0).Quantity);
        Assert.IsTrue(inventory.GetSlot(1).IsEmpty);
    }

    [Test]
    public void SnapshotIsACopy_NotLiveInventory()
    {
        var inventory = new InventoryModel(new FakeRules(), 2);
        inventory.TryAdd("potion.health.small", 3);

        InventorySnapshot copy = inventory.Capture();
        copy.Slots[0] = new InventorySlotData
        {
            ItemId = "sword.bronze",
            Quantity = 1
        };

        Assert.AreEqual(
            "potion.health.small",
            inventory.GetSlot(0).ItemId);
        Assert.AreEqual(3, inventory.GetSlot(0).Quantity);
    }
}
```

Đây là các **Edit Mode unit tests** cho stack logic. Chúng không chứng minh prefab, UI layout, serialization trên Android, multiplayer authority hay chất lượng icon. Cần kết hợp Play Mode và Player QA tương ứng.

**Một test quan trọng cần bổ sung khi mở rộng:** kéo stack từ ô A sang một ô B chứa **item khác loại** phải trả `false` và giữ hai ô nguyên vẹn. Nếu bổ sung swap, phải có test riêng cho slot restrictions; không lặng lẽ biến `TryMove` thành swap mà không đổi hợp đồng UI.

### 8.2. Kiểm tra Inspector/asset bằng Edit Mode

Bên cạnh model tests, lập kiểm thử kiểm:

- `MainItemCatalog` không có `null` definitions hoặc ID trùng, mỗi `MaxStack >= 1`.
- Các prefab pickup tham chiếu definition nằm trong catalog, `amount >= 1`.
- Nút UI cộng/trừ quantity gọi `InventoryService`, không ghi vào `ItemDefinition`.
- Thay asset icon hoặc displayName làm nhiều ô cập nhật UI **nhưng giữ đúng các quantity trước đó**.
- Save/restore trên bản sao dữ liệu với item ID không tồn tại hoặc stack vượt max phải thất bại an toàn.
- Nếu có Addressables, asset definitions và icon được load/released theo lifetime rõ; không cho UI hiển thị item mất icon rồi xóa state.

## 9. Những tình huống thực tế cần mở rộng mô hình

### 9.1. Vũ khí có độ bền hoặc chỉ số khác nhau

Hai thanh kiếm cùng loại `sword.bronze` có thể có độ bền khác nhau:

```text
Definition: sword.bronze
  displayName = "Kiếm đồng"
  maxStack = 1
  icon = bronze_sword

Instance A:
  instanceId = sword-inst-101
  durability = 73 / 100

Instance B:
  instanceId = sword-inst-102
  durability = 20 / 100
```

Khi đó một slot có thể chứa `itemInstanceId` liên kết với một **ItemInstanceState**, thay vì chỉ `ItemId` + `Quantity`. Không đặt durability chung trong ScriptableObject: một người sửa kiếm A sẽ không làm kiếm B tự mòn theo.

Vật phẩm có roll ngẫu nhiên, enchant, expiration hoặc binding theo account cũng cần identity và quy tắc **có được xếp chồng hay không**. Hai potion cùng ID nhưng khác hạn dùng có thể không được gộp tùy thiết kế; `maxStack` là giới hạn cần thiết nhưng **không đủ** để xác định stack compatibility của item instances có metadata.

### 9.2. Crafting và tiêu hao nhiều nguyên liệu

Ví dụ công thức cần `2 Herb + 1 Bottle`. Nếu gọi `TryConsume(Herb, 2)` trước rồi `TryConsume(Bottle, 1)` thất bại vì thiếu Bottle, game đã mất Herb. Đây là vấn đề **transaction nhiều item**.

Cách đúng: tính tổng nguyên liệu/điều kiện output capacity trước, tạo kế hoạch thay đổi, **commit toàn bộ hoặc không gì cả**. Ở single-player có thể thực hiện trên bản sao model rồi commit; ở multiplayer/server cần transaction hoặc thao tác tuần tự có lock/version check phù hợp với backend.

Bài model hiện tại cung cấp **atomic cho từng lần TryAdd/TryConsume** nhưng **chưa cung cấp atomic cho nhiều thao tác crafting**. Đừng mô tả nó như transaction trên nhiều item/slot thay đổi liên tiếp nếu chưa có API hỗ trợ.

### 9.3. Kho nhiều người và authoritative state

Trong game offline, một `InventoryService` sống theo player là đủ. Với co-op online:

```text
Client G02: yêu cầu nhặt pickup X
             │ RequestPickup(pickupNetworkId)
             ▼
Server: xác minh tồn tại, khoảng cách, quyền, inventory capacity
             │
             ├─ Fail → không đổi pickup/inventory
             └─ Success → cập nhật inventory owner và despawn pickup
                              │
                     gửi snapshot/delta có revision
                              ▼
Client G02: cập nhật InventorySlotData và UI
```

**Server là nguồn sự thật đối với shared/valuable inventory.** Client không gửi `ItemId = "legendary.sword", Quantity = 999` rồi server tin đó là phần thưởng; server resolve item từ pickup/quest/crafting được xác nhận. `ScriptableObject` tồn tại trên mỗi process như **dữ liệu định nghĩa cục bộ**, không phải network state tự đồng bộ; metadata/rules phải tương thích version, còn slot quantity/server inventory phải được replicate qua cơ chế được thiết kế.

Nếu dùng Netcode for GameObjects, `NetworkVariable` hoặc RPC cần loại dữ liệu được serializer NGO hỗ trợ và chiến lược ownership. `string` item ID có thể cần encode/serializer tối ưu; đừng assume mọi custom `InventorySnapshot`/`List` có thể đưa nguyên vào `NetworkVariable`. Khi late-join/reconnect, client cần baseline đầy đủ và revision/session generation để bỏ qua delta đến muộn.

### 9.4. Gameplay object, UI và pooling

Một pickup bị `Destroy` hoặc trả pool không được giữ reference đến inventory cũ của người chơi khác. Khi lấy lại object từ pool, cần reset `definition`/`amount` theo spawn data; không lấy số lượng từ ScriptableObject để thay thế. Tooltip UI có thể được tái dùng, nhưng data binding phải cập nhật theo slot index hiện hành.

Dùng icon chung từ Sprite Atlas/Addressables có lợi cho bộ nhớ, nhưng không nên clone Sprite/texture mỗi lần slot đổi. Một UI có 100 ô không cần 100 `ItemDefinition` instances; chỉ cần 100 **slot states** và catalog chung. Sau khi đã đúng logic, đo bằng Unity Profiler để đánh giá Canvas rebuild, GC allocation, UI batching và số event bị phát thừa.

## 10. Những lỗi phổ biến khi áp dụng pattern

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Nhặt đồ ở kho A làm kho B tăng số | `Quantity` nằm trên ScriptableObject chung | Chuyển quantity về slot/owner state |
| Số lượng UI đổi nhưng save không đổi | UI đang giữ số riêng ngoài model | UI đọc `InventoryModel`, thay qua service |
| Nhặt 9 bình nhưng kho chỉ nhận 8 và pickup biến mất | Add partial không rõ hợp đồng | All-or-nothing hoặc API trả amountAdded/leftover |
| Kéo 2 bình sang ô đã đầy vẫn cộng | Thiếu kiểm `maxStack` trước commit | Kiểm capacity và giữ nguyên nếu fail |
| Save load ra vật phẩm sai sau đổi tên | Dùng displayName/path/index làm key | Dùng stable ID + schema migration |
| Hai asset cùng ID làm icon lúc đúng lúc sai | Catalog không check duplicate | Fail-fast khi build index/CI |
| Đổi `maxStack` khiến mất item | Restore tự clamp | Migration với overflow và bảo toàn tổng |
| Chỉ số kiếm A đổi làm kiếm B cũng đổi | Instance durability nằm trong definition | Tách `ItemInstanceState` |
| Client tự nhặt 999 vật phẩm | Tin request chứa item ID/quantity tùy ý | Server xác minh từ pickup authoritative |
| UI tăng số hai lần sau đổi scene | Subscribe event trùng, không unsubscribe | OnEnable/OnDisable và một service owner |
| Kéo kho thì giật UI | Refresh toàn Canvas quá thường xuyên | Gửi thay đổi có index/batch, Profile trước |
| Item icon null sau remote load | Definition/Addressables chưa sẵn sàng | Placeholder và load lifecycle; không xóa quantity |
| Inventory bị reset khi mở Lobby | Tạo lại service không restore state | Xác định lifetime và save/account owner |
| Item trống nhưng vẫn có ID | DTO invalid (qty = 0, ID còn) | Chuẩn hóa empty và validate khi restore |

**Mấu chốt:** asset là **cấu hình dùng chung**, còn inventory là **trạng thái sống**. Hai thứ liên hệ bằng ID/catalog, nhưng không thay thế nhau.

## 11. Bài thực hành: kho co-op trong Unity

### 11.1. Dữ kiện

Game `HerbQuest` có hai người chơi **G01** và **G02**, dùng cùng `MainItemCatalog.asset`. Tại thời điểm bắt đầu:

- `potion.health.small` có icon bình đỏ và `maxStack = 5`.
- `sword.bronze` có icon kiếm đồng và `maxStack = 1`.
- Kho của **mỗi người** có **3 ô**, đánh chỉ số từ **0** đến **2**.
- G01 đang có: `[Potion × 3, Potion × 4, Empty]`.
- G02 đang có: `[Potion × 1, Empty, Sword × 1]`.
- Các thao tác `TryAdd` dùng **all-or-nothing**, ưu tiên lấp stack cũ từ trái sang phải, sau đó dùng slot trống từ trái sang phải. `TryMove` chỉ chuyển vào ô trống hoặc ô cùng loại đủ chỗ, **không swap**. Các ca bên dưới được đánh giá **riêng từ trạng thái ban đầu** nếu không nói rõ thao tác kế tiếp.

**Ca độc lập:**

| Ca | Yêu cầu | Điều cần xác định |
| --- | --- | --- |
| **I1** | G01 nhặt thêm **3 Potion** | Có đủ sức chứa? Ba ô sau thao tác là gì? |
| **I2** | G01 nhặt thêm **9 Potion** | All-or-nothing xử lý thế nào? Có làm mất pickup không? |
| **I3** | G01 chuyển **2 Potion** từ ô 1 sang ô 2 (đang trống) | Kết quả từng ô; vì sao definition không đổi? |
| **I4** | G02 nhặt thêm **6 Potion** | Kho G02 có đủ chỗ không khi ô 2 là Sword? |
| **I5** | G02 muốn gộp Potion ở ô 0 vào ô 2 đang là Sword | Có được gộp hoặc tự swap không? |
| **I6** | Bản update giảm maxStack Potion từ 5 xuống 3, save G01 cũ là 3 + 4 | Phải làm gì để không mất tổng số **7 Potion**? |

Ngoài các ca độc lập, nhóm muốn lưu JSON, kiểm UI sau khi đổi icon, bổ sung một loại kiếm có độ bền riêng và chuyển sang co-op online.

**Yêu cầu:**

1. Liệt kê field thuộc `ItemDefinition` và field thuộc `InventorySlotData`, giải thích một definition có thể phục vụ nhiều slot/người chơi.
2. Tính kết quả I1–I5, phân biệt capacity của slot trống với slot đã có item khác.
3. Với I6, đề xuất một migration bảo toàn tổng số lượng, đồng thời kiểm số ô cần thiết khi maxStack = 3.
4. Viết cách dùng `InventoryModel` và `InventoryService` để **Pickup chỉ biến mất khi TryCollect thành công**.
5. Nêu schema save tối thiểu, cách xử lý unknown item ID và thay đổi item ID sau phát hành.
6. Giải thích vì sao hai `Sword` có durability khác nhau không thể lưu chỉ bằng `ItemId + Quantity` nếu cần bảo toàn chỉ số từng cá thể.
7. Trong multiplayer, bên nào xác minh nhặt đồ và quyết định số lượng được cấp? ItemDefinition asset có được dùng làm nguồn đồng bộ quantity không?
8. Đề xuất tối thiểu tám phép kiểm Edit Mode/Play Mode/Player cho lỗi stack, overflow, drag/drop, scene reload, UI icon, save, owner và hiệu năng.
9. Nêu một điểm mà ScriptableObject giúp giảm trùng dữ liệu và một điểm mà nó có thể gây lỗi nếu bị sử dụng như global mutable state.

### 11.2. Tự đối chiếu

**Câu 1.** Definition giữ `itemId, displayName/localization key, icon, maxStack`; slot giữ `ItemId, Quantity` và thuộc về một inventory owner. G01 và G02 cùng trỏ tới `Potion_HealthSmall.asset` nhưng không chia sẻ số lượng; số lượng là các bản ghi runtime độc lập.

**I1.** G01 `[Potion × 3, Potion × 4, Empty]` còn `2 + 1 + 5 = 8` chỗ cho Potion. Thêm 3 thành `[Potion × 5, Potion × 5, Empty]`; **đủ**. Không tạo `Potion × 0` ở ô trống.

**I2.** G01 chỉ còn 8 chỗ nhưng yêu cầu thêm 9; `TryAdd` trả `false`, trạng thái **vẫn [3, 4, Empty]** và pickup phải còn trong scene. Nếu game thiết kế nhặt từng phần, phải đổi contract, không được vừa trả false vừa phá pickup.

**I3.** Chuyển 2 từ ô 1 (`Potion × 4`) sang ô 2 trống → `[Potion × 3, Potion × 2, Potion × 2]`. Slot index 0 vẫn 3, index 1 còn 2, index 2 là 2. `Potion_HealthSmall.asset.MaxStack` vẫn 5 và không có field quantity để bị thay đổi.

**I4.** G02 `[Potion × 1, Empty, Sword × 1]`: ô Potion còn 4 chỗ, ô trống có 5 chỗ, tổng **9** chỗ cho Potion. Thêm 6 → `[Potion × 5, Potion × 2, Sword × 1]`; **đủ**. Ô Sword không được dùng để đựng Potion.

**I5.** Ô đích số 2 có Sword khác loại. `TryMove` trả `false` và giữ nguyên `[Potion × 1, Empty, Sword × 1]`. Không tự swap vì API chưa có quy tắc đó.

**I6.** G01 có tổng `3 + 4 = 7 Potion`. Với `maxStack = 3`, tối thiểu `ceil(7/3) = 3` ô; kho có 3 ô nên migration có thể sắp lại `[Potion × 3, Potion × 3, Potion × 1]`. Nếu kho chỉ có 2 ô, cần nơi lưu overflow hoặc cách xử lý có bảo toàn tổng, không xóa bớt một bình. Trước migration, `TryRestore` phải từ chối stack ×4 vì vượt MaxStack mới.

**Câu 4.** `ItemPickup` giữ reference definition và `amount` riêng. Chỉ khi `inventory.TryCollect(definition, amount)` trả true mới `Destroy(gameObject)` (single-player). Khi false, giữ pickup và báo kho đầy. Multiplayer cần server xác minh pickup/slot capacity và despawn authoritative.

**Câu 5.** Save có `SchemaVersion`, mảng slots lưu `ItemId/Quantity`; catalog tra ID khi restore. Unknown ID phải có chính sách giữ/quarantine/thông báo thay vì tự xóa; đổi ID cần migration mapping có kiểm thử. Không serialize object graph ScriptableObject như save player.

**Câu 6.** Hai Sword có cùng definition nhưng durability khác nhau, cần `instanceId` + `ItemInstanceState` mỗi bản; một bool/quantity trong definition làm sai tất cả kiếm. Không tự gộp các bản có metadata khác nhau.

**Câu 7.** Với kho có giá trị trong co-op, server kiểm quyền, khoảng cách, pickup còn tồn tại, lượng cố định từ gameplay source và slot capacity; server cập nhật và gửi snapshot/delta cho client đúng owner. Client không tự khai số lượng rồi coi là authoritative. ScriptableObject chỉ là config/catalog trên mỗi process, không replicate quantity.

**Câu 8.** Ví dụ: (a) cùng ID nhiều ô có lượng khác nhau; (b) TryAdd khi thiếu chỗ không ghi nửa; (c) TryMove vào ô khác loại thất bại; (d) chuyển/tách stack giữ tổng; (e) TryConsume không cho âm số; (f) duplicate catalog IDs fail; (g) save/restore reject invalid/unknown ID và migration maxStack; (h) đổi icon không đổi số; (i) scene reload không reset service ngoài ý muốn; (j) Input/touch/gamepad kéo thả UI; (k) server ngăn client cấp item bất hợp lệ; (l) Unity Profiler đo GC/Canvas rebuild sau refresh kho.

**Câu 9.** Một definition asset chia sẻ name/icon/maxStack cho nhiều item references, giảm dữ liệu trùng và giúp cân bằng gameplay bằng một chỗ cấu hình. Ngược lại, nếu lưu `Quantity` trên asset mutable, việc nhặt đồ trong G01 có thể làm G02/UI/shop cùng nhìn số khác: lỗi global state và lưu dữ liệu sai chủ sở hữu.

### 11.3. Tiêu chí hoàn thành

- Biết tách **item type definition** (`ScriptableObject`) khỏi **inventory state** (`ItemId/Quantity` theo từng slot và owner).
- Xây catalog với stable item IDs, phát hiện missing/duplicate IDs và giữ field definition dùng chung.
- Viết logic add/merge/split/move/consume có kiểm capacity, không sinh quantity âm hoặc vượt `maxStack` và không cấp một nửa quà khi hợp đồng all-or-nothing.
- UI subscribe model changes và resolve icon/name qua catalog, không lưu số lượng riêng làm nguồn sự thật.
- Save/load snapshot có schema version, validation và migration khi item ID/maxStack/slot capacity thay đổi; không làm mất tiến trình âm thầm.
- Phân biệt item type với item instance chứa durability/roll/binding, và phân biệt single-player với server-authoritative multiplayer.
- Kiểm thử Edit Mode, Play Mode, Player build, scene lifecycle và hiệu năng UI theo thiết bị đích.

**Kết quả cần đạt:** người học tổ chức được một hệ thống kho đồ Unity mà ScriptableObject chỉ mô tả **loại vật phẩm dùng chung**, còn số lượng được lưu **độc lập ở từng ô và từng chủ sở hữu**; triển khai thao tác stack an toàn, cập nhật UI, lưu–phục hồi dữ liệu theo stable ID, phát hiện lỗi khi thay đổi quy tắc sau phát hành và mở rộng đúng cách sang vật phẩm cá thể hoặc multiplayer.
