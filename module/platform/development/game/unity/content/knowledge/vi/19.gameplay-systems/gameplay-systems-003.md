# Thiết kế vật phẩm, kho đồ và tài nguyên dựa trên dữ liệu trong Unity

## 1. Mục tiêu: thay nội dung game mà không sửa hàng loạt script

Giả sử game **MiniRunner** có gỗ, đá, bình hồi máu và kiếm. Người chơi có thể nhặt tài nguyên, xếp chồng các vật phẩm giống nhau, xem kho đồ, dùng nguyên liệu chế tạo kiếm và lưu tiến trình. Nếu mỗi prefab chứa code riêng như `if (itemName == "Wood") ...`, việc thêm loại tài nguyên mới sẽ buộc sửa pickup, UI, crafting và save.

**Thiết kế dựa trên dữ liệu (data-driven)** tách *vật phẩm là gì* khỏi *người chơi đang sở hữu bao nhiêu*. Đây là một phần của chương **Hệ thống gameplay** trong module **GAME_UNITY**, liên hệ trực tiếp đến ScriptableObject, prefab, GameObject, C#, MonoBehaviour, tài nguyên runtime và kiểm thử.

Sau bài học, bạn có thể:

- Dùng **ScriptableObject** làm định nghĩa dùng chung cho các loại vật phẩm.
- Phân biệt **Item Definition**, **Item Stack** và **Item Instance** có thuộc tính riêng.
- Thiết kế kho đồ theo số ô, giới hạn số lượng mỗi stack và khối lượng.
- Thực hiện nhặt, bỏ, chuyển ô và chế tạo mà không làm hỏng trạng thái khi thao tác thất bại.
- Dùng **stable ID** cho save/load, tách runtime state khỏi asset và UI.
- Kiểm thử quy tắc kho đồ bằng NUnit, sau đó kiểm tra prefab, collider và UI trong PlayMode.

## 2. Ba lớp dữ liệu cần phân biệt

| Loại dữ liệu | Ví dụ | Vòng đời / nơi lưu | Có nên sửa trực tiếp khi chơi? |
| --- | --- | --- | --- |
| **Item Definition** | Gỗ nặng 0,5 kg, xếp tối đa 20; icon, tên, category | Asset `ItemDefinition.asset`, dùng chung | **Không** để lưu trạng thái riêng của người chơi |
| **Item Stack** | Ô số 2 chứa 7 gỗ | Model kho đồ của một người chơi | **Có**, qua phương thức kiểm tra luật |
| **Item Instance** | Kiếm riêng có độ bền 42/100, enchant +2, instance ID | Runtime state của từng món, dữ liệu save riêng | **Có**, theo từng instance, không sửa definition |

Một item stack phù hợp với tài nguyên giống hệt nhau (gỗ, đá, đạn). Với kiếm có durability, ngọc gắn, người sở hữu hoặc seed ngẫu nhiên, nên tạo **instance ID riêng** và mặc định giới hạn stack = 1 (hoặc có chính sách stack theo thuộc tính rõ ràng).

```text
ItemDefinition (ScriptableObject)
  id="material.wood", maxStack=20, weight=500g, icon=...
                       │ lookup theo stable ID
                       ▼
ItemCatalog ───────► InventoryModel (runtime)
                           ├── slot[0]: wood × 12
                           ├── slot[1]: stone × 5
                           └── slot[2]: empty
                               │       │
                               ▼       ▼
                     HUD / Inventory UI   Save DTO

World Pickup ── Add(item ID, quantity) ──► InventoryModel
Recipe Asset ── Craft(requirements, output) ──► InventoryModel
```

**Hướng phụ thuộc:** ScriptableObject dùng để **author nội dung**; model C# thuần giữ luật kho; MonoBehaviour chỉ chuyển sự kiện Unity thành lệnh và trình bày kết quả. Dữ liệu save tham chiếu ID, không cố serialize `Sprite`, `GameObject`, `Transform` hoặc toàn bộ ScriptableObject asset.

## 3. Định nghĩa vật phẩm bằng ScriptableObject

Tạo file `ItemDefinition.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.Items
{
    public enum ItemCategory
    {
        Material,
        Consumable,
        Equipment,
        Quest
    }

    [CreateAssetMenu(
        fileName = "ITM_NewItem",
        menuName = "MiniRunner/Items/Item Definition")]
    public sealed class ItemDefinition : ScriptableObject
    {
        [SerializeField] private string _stableId;
        [SerializeField] private string _displayName;
        [SerializeField] private Sprite _icon;
        [SerializeField] private ItemCategory _category;
        [SerializeField, Min(1)] private int _maxStack = 20;
        [SerializeField, Min(0)] private int _unitWeightGrams = 100;

        public string StableId => _stableId;
        public string DisplayName => _displayName;
        public Sprite Icon => _icon;
        public ItemCategory Category => _category;
        public int MaxStack => Mathf.Max(1, _maxStack);
        public int UnitWeightGrams => Mathf.Max(0, _unitWeightGrams);
    }
}
```

Trong Project, tạo `Assets/_Game/Items/Definitions/ITM_Wood.asset`, `ITM_Stone.asset` và `ITM_Sword.asset`. Điền dữ liệu minh họa:

| Asset | Stable ID | Category | MaxStack | Khối lượng/đơn vị |
| --- | --- | --- | ---: | ---: |
| ITM_Wood | `material.wood` | Material | 20 | 500 g |
| ITM_Stone | `material.stone` | Material | 10 | 800 g |
| ITM_Sword | `weapon.iron_sword` | Equipment | 1 | 1.500 g |
| ITM_Potion | `consumable.heal_small` | Consumable | 5 | 250 g |

**Stable ID là hợp đồng dữ liệu:** không tự sinh từ `asset.name` hay `displayName` tại thời điểm load. Tên hiển thị có thể đổi ngôn ngữ, asset có thể được đổi tên hoặc di chuyển; save vẫn phải giải được ID cũ. Nên đặt ID theo quy ước ổn định, kiểm tra **duy nhất** trong catalog và có phương án migration nếu buộc đổi ID sau khi đã phát hành.

**Khối lượng:** mẫu dùng **gram nguyên** thay vì `float` để tránh sai số khi kiểm tra “vừa đúng giới hạn”. Có thể dùng đơn vị khác, nhưng phải thống nhất trong công thức, UI và save. Các field `Min` giúp Editor nhập liệu dễ hơn; model vẫn phải **validate** dữ liệu vì dữ liệu có thể đến từ file save, code hoặc import bên ngoài.

## 4. Catalog chuyển asset thành quy tắc C# thuần

Để model có thể test mà không cần tạo `GameObject` hoặc truy cập `AssetDatabase`, định nghĩa một hợp đồng dữ liệu. Tạo `ItemRules.cs`:

```csharp
namespace MiniRunner.Items
{
    public readonly struct ItemRules
    {
        public int MaxStack { get; }
        public int UnitWeightGrams { get; }

        public ItemRules(int maxStack, int unitWeightGrams)
        {
            MaxStack = maxStack;
            UnitWeightGrams = unitWeightGrams;
        }
    }

    public interface IItemRulesLookup
    {
        bool TryGetRules(string itemId, out ItemRules rules);
    }
}
```

Tạo `ItemCatalog.cs`:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

namespace MiniRunner.Items
{
    [CreateAssetMenu(menuName = "MiniRunner/Items/Catalog")]
    public sealed class ItemCatalog : ScriptableObject, IItemRulesLookup
    {
        [SerializeField] private ItemDefinition[] _items;
        private Dictionary<string, ItemDefinition> _index;

        private void OnEnable() => _index = null;

        private void EnsureIndex()
        {
            if (_index != null) return;

            _index = new Dictionary<string, ItemDefinition>(
                StringComparer.Ordinal);

            if (_items == null) return;

            foreach (ItemDefinition item in _items)
            {
                if (item == null ||
                    string.IsNullOrWhiteSpace(item.StableId))
                {
                    Debug.LogError("Item catalog có asset/ID rỗng.", this);
                    continue;
                }

                if (!_index.TryAdd(item.StableId, item))
                {
                    Debug.LogError(
                        "Stable ID bị trùng: " + item.StableId, this);
                }
            }
        }

        public bool TryFind(
            string itemId, out ItemDefinition definition)
        {
            EnsureIndex();
            return _index.TryGetValue(itemId ?? "", out definition);
        }

        public bool TryGetRules(string itemId, out ItemRules rules)
        {
            if (TryFind(itemId, out ItemDefinition item))
            {
                rules = new ItemRules(
                    item.MaxStack, item.UnitWeightGrams);
                return true;
            }

            rules = default;
            return false;
        }
    }
}
```

Tạo một `ItemCatalog.asset` và kéo toàn bộ item definition vào mảng `_items`. Khi game chạy, catalog cho phép UI lấy icon/tên theo ID, đồng thời cung cấp quy tắc maxStack/weight cho model. Cách làm này tránh `Resources.LoadAll` hoặc tìm asset theo tên mỗi lần nhặt vật phẩm. Nếu dự án dùng Addressables, có thể nạp nội dung theo quy trình của Addressables nhưng **luật kho và stable ID** không cần thay đổi.

**Lưu ý phiên bản:** `Dictionary.TryAdd` có trong các runtime C#/.NET hiện đại; nếu project Unity cũ không hỗ trợ, thay bằng `ContainsKey` rồi `Add`. Catalog mẫu chỉ ghi lỗi khi trùng ID và giữ bản đầu; pipeline nội dung production nên **chặn build** nếu ID trùng, thiếu icon quan trọng hoặc dữ liệu vượt giới hạn.

## 5. Model kho đồ: số ô, stack và khối lượng

Quy tắc của ví dụ:

1. Mỗi ô chứa **một loại item** với số lượng nguyên dương, hoặc rỗng.
2. Một stack không vượt `ItemRules.MaxStack`; nhiều ô có thể chứa cùng ID.
3. Tổng khối lượng không vượt giới hạn kho, tính bằng gram.
4. `Add` cho phép **nhặt một phần** nếu chỉ còn ít chỗ; nó trả số lượng đã chấp nhận.
5. `TryMove` chuyển từ một ô sang ô rỗng hoặc **gộp cùng ID**; không hoán đổi hai loại khác nhau.
6. `TryRestore` kiểm tra toàn bộ snapshot trước khi thay trạng thái để tránh nạp save lỗi.

Tạo file `InventoryModel.cs` (không kế thừa `MonoBehaviour`):

```csharp
using System;
using System.Collections.Generic;
using MiniRunner.Items;

namespace MiniRunner.Gameplay
{
    public readonly struct ItemSlot
    {
        public string ItemId { get; }
        public int Quantity { get; }
        public bool IsEmpty => Quantity == 0;

        public ItemSlot(string itemId, int quantity)
        {
            ItemId = itemId;
            Quantity = quantity;
        }
    }

    public readonly struct ItemAmount
    {
        public string ItemId { get; }
        public int Quantity { get; }

        public ItemAmount(string itemId, int quantity)
        {
            ItemId = itemId;
            Quantity = quantity;
        }
    }

    public sealed class InventoryModel
    {
        private readonly IItemRulesLookup _rules;
        private readonly ItemSlot[] _slots;
        private readonly long _maxWeightGrams;

        public event Action Changed;
        public int SlotCount => _slots.Length;
        public long MaxWeightGrams => _maxWeightGrams;

        public InventoryModel(
            int slotCount, long maxWeightGrams, IItemRulesLookup rules)
        {
            if (slotCount < 1)
                throw new ArgumentOutOfRangeException(nameof(slotCount));
            if (maxWeightGrams < 0)
                throw new ArgumentOutOfRangeException(
                    nameof(maxWeightGrams));

            _rules = rules ?? throw new ArgumentNullException(nameof(rules));
            _slots = new ItemSlot[slotCount];
            _maxWeightGrams = maxWeightGrams;
        }

        public ItemSlot GetSlot(int index) => _slots[index];
        public ItemSlot[] Snapshot() => (ItemSlot[])_slots.Clone();

        public long UsedWeightGrams
        {
            get
            {
                long total = 0;
                foreach (ItemSlot slot in _slots)
                {
                    if (!slot.IsEmpty &&
                        _rules.TryGetRules(slot.ItemId, out var rule))
                    {
                        total += (long)slot.Quantity *
                                 rule.UnitWeightGrams;
                    }
                }
                return total;
            }
        }

        public int Count(string id)
        {
            int count = 0;
            foreach (ItemSlot slot in _slots)
            {
                if (!slot.IsEmpty && slot.ItemId == id)
                    count += slot.Quantity;
            }
            return count;
        }

        // Trả số lượng THỰC SỰ đã thêm; có thể nhỏ hơn requested.
        public int Add(string id, int requested)
        {
            if (requested <= 0 ||
                !_rules.TryGetRules(id, out var rule) ||
                rule.MaxStack < 1 || rule.UnitWeightGrams < 0)
                return 0;

            long weightAllowance = rule.UnitWeightGrams == 0
                ? requested
                : Math.Max(0L,
                    (_maxWeightGrams - UsedWeightGrams) /
                    rule.UnitWeightGrams);

            int allowed = (int)Math.Min(
                (long)requested, weightAllowance);
            int remaining = allowed;

            // Ưu tiên lấp các stack chưa đầy.
            for (int i = 0; i < _slots.Length && remaining > 0; i++)
            {
                ItemSlot slot = _slots[i];
                if (slot.IsEmpty || slot.ItemId != id) continue;

                int take = Math.Min(
                    remaining, rule.MaxStack - slot.Quantity);
                if (take <= 0) continue;

                _slots[i] = new ItemSlot(id, slot.Quantity + take);
                remaining -= take;
            }

            // Sau đó dùng các ô rỗng.
            for (int i = 0; i < _slots.Length && remaining > 0; i++)
            {
                if (!_slots[i].IsEmpty) continue;

                int take = Math.Min(remaining, rule.MaxStack);
                _slots[i] = new ItemSlot(id, take);
                remaining -= take;
            }

            int added = allowed - remaining;
            if (added > 0) Changed?.Invoke();
            return added;
        }

        public int Remove(string id, int requested)
        {
            if (requested <= 0 || string.IsNullOrEmpty(id)) return 0;

            int remaining = requested;
            for (int i = _slots.Length - 1;
                 i >= 0 && remaining > 0; i--)
            {
                ItemSlot slot = _slots[i];
                if (slot.IsEmpty || slot.ItemId != id) continue;

                int take = Math.Min(remaining, slot.Quantity);
                int after = slot.Quantity - take;
                _slots[i] = after == 0
                    ? default : new ItemSlot(id, after);
                remaining -= take;
            }

            int removed = requested - remaining;
            if (removed > 0) Changed?.Invoke();
            return removed;
        }

        public bool TryRemoveExact(string id, int requested)
        {
            if (requested <= 0 || Count(id) < requested) return false;
            return Remove(id, requested) == requested;
        }

        // Không swap hai item ID khác nhau trong ví dụ này.
        public bool TryMove(int from, int to, int quantity)
        {
            if (from < 0 || from >= SlotCount ||
                to < 0 || to >= SlotCount ||
                from == to || quantity <= 0)
                return false;

            ItemSlot source = _slots[from];
            ItemSlot dest = _slots[to];
            if (source.IsEmpty || source.Quantity < quantity ||
                (!dest.IsEmpty && dest.ItemId != source.ItemId) ||
                !_rules.TryGetRules(source.ItemId, out var rule))
                return false;

            if (quantity > rule.MaxStack - dest.Quantity)
                return false;

            int left = source.Quantity - quantity;
            _slots[from] = left == 0
                ? default : new ItemSlot(source.ItemId, left);
            _slots[to] = new ItemSlot(
                source.ItemId, dest.Quantity + quantity);
            Changed?.Invoke();
            return true;
        }

        // Dữ liệu save lỗi không được làm thay đổi kho hiện tại.
        public bool TryRestore(ItemSlot[] snapshot)
        {
            if (snapshot == null || snapshot.Length != SlotCount)
                return false;

            long weight = 0;
            foreach (ItemSlot slot in snapshot)
            {
                if (slot.Quantity < 0) return false;
                if (slot.IsEmpty)
                {
                    if (!string.IsNullOrEmpty(slot.ItemId)) return false;
                    continue;
                }

                if (string.IsNullOrEmpty(slot.ItemId) ||
                    !_rules.TryGetRules(slot.ItemId, out var rule) ||
                    rule.MaxStack < slot.Quantity ||
                    rule.UnitWeightGrams < 0)
                    return false;

                weight += (long)slot.Quantity * rule.UnitWeightGrams;
                if (weight > _maxWeightGrams) return false;
            }

            Array.Copy(snapshot, _slots, SlotCount);
            Changed?.Invoke();
            return true;
        }

        // Giao dịch crafting: thao tác thử trên bản sao, chỉ commit
        // khi đủ nguyên liệu VÀ output đặt vào kho thành công.
        public bool TryCraft(
            IReadOnlyList<ItemAmount> ingredients,
            string outputId, int outputQuantity)
        {
            if (ingredients == null || ingredients.Count == 0 ||
                outputQuantity <= 0)
                return false;

            var draft = new InventoryModel(
                SlotCount, _maxWeightGrams, _rules);
            if (!draft.TryRestore(Snapshot())) return false;

            foreach (ItemAmount input in ingredients)
            {
                if (input.Quantity <= 0 ||
                    !draft.TryRemoveExact(
                        input.ItemId, input.Quantity))
                    return false;
            }

            if (draft.Add(outputId, outputQuantity) != outputQuantity)
                return false;

            Array.Copy(draft._slots, _slots, SlotCount);
            Changed?.Invoke();
            return true;
        }
    }
}
```

### 5.1. Đọc đúng quy tắc của model

`Add("material.wood", 30)` không cam kết thêm đủ 30: nếu giới hạn theo ô chứa/khối lượng chỉ cho phép 12, kết quả là **12**, và pickup ngoài thế giới phải giữ lại **18**. Đây là một **quy tắc partial pickup**, không phải lỗi; nếu game muốn “nhặt tất cả hoặc không nhặt gì”, cần thao tác `TryAddExact`/mô phỏng trước khi commit.

`TryMove` cho phép gộp/split stack nhưng **không swap** hai ID khác nhau; cần thêm một thao tác swap có kiểm tra nếu UI drag-and-drop hỗ trợ tính năng đó. `TryRestore` kiểm tra cấu trúc, item ID, maxStack và trọng lượng trước khi chép snapshot; model **không biết Sprite, UI, prefab hay scene**.

`TryCraft` sao chép kho, thử trừ nguyên liệu và thử thêm sản phẩm. Nếu sản phẩm không vừa, nguyên liệu ở kho gốc **không bị mất**. Để tránh việc một callback ngoài hệ thống thay kho giữa lúc thao tác, chỉ cho sửa model qua một luồng điều phối nhất quán (thông thường Unity main thread); mô hình trên **không thread-safe**.

**Giới hạn production:** `Count` dùng kiểu `int`; nếu game có lượng tài nguyên tổng cộng có thể vượt `int.MaxValue`, hãy thiết kế giới hạn hoặc chuyển bộ đếm sang `long`. Nếu catalog thay rules tại runtime hoặc game update cân nặng/stack size, cần cơ chế migration trạng thái đang lưu, không thay asset rồi giả định mọi kho cũ đều hợp lệ.

## 6. Recipe là dữ liệu; crafting là một transaction

Tạo file `RecipeDefinition.cs`:

```csharp
using System;
using MiniRunner.Gameplay;
using UnityEngine;

namespace MiniRunner.Items
{
    [Serializable]
    public sealed class RecipeIngredient
    {
        public ItemDefinition item;
        [Min(1)] public int quantity = 1;
    }

    [CreateAssetMenu(menuName = "MiniRunner/Items/Recipe")]
    public sealed class RecipeDefinition : ScriptableObject
    {
        [SerializeField] private RecipeIngredient[] _ingredients;
        [SerializeField] private ItemDefinition _output;
        [SerializeField, Min(1)] private int _outputQuantity = 1;

        public bool TryGetData(
            out ItemAmount[] required,
            out string outputId,
            out int outputQuantity)
        {
            required = null;
            outputId = null;
            outputQuantity = 0;

            if (_output == null || _outputQuantity <= 0 ||
                _ingredients == null || _ingredients.Length == 0)
                return false;

            var result = new ItemAmount[_ingredients.Length];
            for (int i = 0; i < result.Length; i++)
            {
                RecipeIngredient entry = _ingredients[i];
                if (entry == null || entry.item == null ||
                    entry.quantity <= 0 ||
                    string.IsNullOrWhiteSpace(entry.item.StableId))
                    return false;

                result[i] = new ItemAmount(
                    entry.item.StableId, entry.quantity);
            }

            required = result;
            outputId = _output.StableId;
            outputQuantity = _outputQuantity;
            return !string.IsNullOrWhiteSpace(outputId);
        }
    }
}
```

Ví dụ asset `REC_IronSword.asset` cần **3 đá + 2 gỗ → 1 kiếm**. Trong Inspector, kéo các ItemDefinition tương ứng; mã chế tạo không cần if/else theo tên recipe.

### 6.1. Vì sao phải thử trên bản sao?

Anti-pattern:

```csharp
// Không dùng cho crafting có thể thất bại.
inventory.Remove("material.stone", 3);
inventory.Remove("material.wood", 2);
inventory.Add("weapon.iron_sword", 1);
```

Nếu chỉ còn 1 đá hoặc output không vừa kho, trạng thái đã bị thay đổi một phần. Hơn nữa, `Remove`/`Add` của mẫu là các thao tác **có thể thực hiện một phần**. `TryCraft` dùng bản sao trạng thái và chỉ commit sau khi mọi điều kiện đều thành công.

Nếu nguyên liệu được phép lấy từ **nhiều kho**, crafting cần transaction trên **tất cả kho liên quan** hoặc một dịch vụ giao dịch có rollback rõ ràng; chỉ transaction trên một `InventoryModel` không đủ. Nếu recipe tiêu thụ tiền tệ, năng lượng, độ bền công cụ hoặc phụ thuộc network, những nguồn tài nguyên đó cũng phải được kiểm tra/cam kết theo cùng chính sách.

## 7. Nối model vào scene và prefab

### 7.1. Composition root cho một người chơi

Tạo `InventorySceneRoot.cs`:

```csharp
using MiniRunner.Gameplay;
using MiniRunner.Items;
using UnityEngine;

namespace MiniRunner.UnityAdapters
{
    public sealed class InventorySceneRoot : MonoBehaviour
    {
        [SerializeField] private ItemCatalog _catalog;
        [SerializeField, Min(1)] private int _slotCount = 8;
        [SerializeField, Min(0)] private int _maxWeightGrams = 10000;
        [SerializeField] private InventoryTextView _view;

        private InventoryModel _inventory;
        public InventoryModel Inventory => _inventory;

        private void Awake()
        {
            if (_catalog == null)
            {
                Debug.LogError("Chưa gán ItemCatalog.", this);
                enabled = false;
                return;
            }

            _inventory = new InventoryModel(
                _slotCount, _maxWeightGrams, _catalog);
            if (_view != null) _view.Bind(_inventory, _catalog);
        }

        public int AddItem(string stableId, int quantity)
        {
            return _inventory == null
                ? 0 : _inventory.Add(stableId, quantity);
        }

        public bool Craft(RecipeDefinition recipe)
        {
            if (_inventory == null || recipe == null ||
                !recipe.TryGetData(
                    out ItemAmount[] inputs,
                    out string outputId,
                    out int quantity))
                return false;

            return _inventory.TryCraft(inputs, outputId, quantity);
        }
    }
}
```

Tạo một GameObject `GameSystems` trong scene, gắn `InventorySceneRoot`, gán catalog, giới hạn ô/trọng lượng và UI. **Prefab asset ở Project thường không được lưu reference tới một GameObject trong scene**; nếu instantiate pickup từ prefab ở runtime, spawner phải truyền reference đến `InventorySceneRoot`/inventory của đúng người chơi.

### 7.2. World pickup chỉ chuyển yêu cầu vào kho

Tạo `WorldItemPickup.cs`:

```csharp
using MiniRunner.Items;
using UnityEngine;

namespace MiniRunner.UnityAdapters
{
    // Gắn một Collider 3D cụ thể và bật Is Trigger trong Inspector.
    public sealed class WorldItemPickup : MonoBehaviour
    {
        [SerializeField] private ItemDefinition _item;
        [SerializeField, Min(1)] private int _quantity = 5;
        [SerializeField] private InventorySceneRoot _owner;

        private bool _fullyCollected;

        public void Bind(InventorySceneRoot owner) => _owner = owner;

        private void OnTriggerEnter(Collider other)
        {
            if (_fullyCollected || _owner == null || _item == null ||
                !other.CompareTag("Player"))
                return;

            int accepted = _owner.AddItem(
                _item.StableId, _quantity);
            if (accepted <= 0) return;

            _quantity -= accepted;
            if (_quantity == 0)
            {
                _fullyCollected = true;
                gameObject.SetActive(false);
            }
            // Nhặt một phần: phần dư tiếp tục tồn tại ở thế giới.
        }

        // Spawner/pool gọi khi cấp lại instance cho lượt nhặt mới.
        public void ResetPickup(ItemDefinition item, int quantity)
        {
            _item = item;
            _quantity = Mathf.Max(1, quantity);
            _fullyCollected = false;
            gameObject.SetActive(true);
        }
    }
}
```

Đây là **Physics 3D**: pickup cần `Collider` bật **Is Trigger**, và ít nhất một bên trong cặp va chạm nên có Rigidbody với cấu hình phù hợp để Unity phát trigger callback. Với game 2D, đổi sang `Collider2D`, `Rigidbody2D` và `OnTriggerEnter2D`. Gắn tag **Player** đúng trong Editor; với local multiplayer phải xác định **đúng người chơi** thay vì chỉ một `_owner` toàn scene.

Nếu kho chỉ nhận được 2 trong số 5 viên đá, prefab vẫn còn 3. **Không tắt prefab ngay khi accepted > 0**, vì đó là lỗi mất tài nguyên. Trong bản có object pooling, phải reset số lượng/flag và bind lại owner khi tái dùng.

### 7.3. UI phản ánh trạng thái, không tự sửa dữ liệu

Tạo `InventoryTextView.cs` dùng uGUI `Text` làm HUD tối giản:

```csharp
using System.Text;
using MiniRunner.Gameplay;
using MiniRunner.Items;
using UnityEngine;
using UnityEngine.UI;

namespace MiniRunner.UnityAdapters
{
    public sealed class InventoryTextView : MonoBehaviour
    {
        [SerializeField] private Text _label;
        private InventoryModel _inventory;
        private ItemCatalog _catalog;

        public void Bind(InventoryModel inventory, ItemCatalog catalog)
        {
            if (isActiveAndEnabled && _inventory != null)
                _inventory.Changed -= Refresh;

            _inventory = inventory;
            _catalog = catalog;

            if (isActiveAndEnabled && _inventory != null)
                _inventory.Changed += Refresh;

            Refresh();
        }

        private void OnEnable()
        {
            if (_inventory != null)
                _inventory.Changed += Refresh;
            Refresh();
        }

        private void OnDisable()
        {
            if (_inventory != null)
                _inventory.Changed -= Refresh;
        }

        private void Refresh()
        {
            if (_inventory == null || _label == null) return;

            var text = new StringBuilder();
            for (int i = 0; i < _inventory.SlotCount; i++)
            {
                ItemSlot slot = _inventory.GetSlot(i);
                if (slot.IsEmpty) continue;

                string name = slot.ItemId;
                if (_catalog != null &&
                    _catalog.TryFind(slot.ItemId, out var item))
                {
                    name = item.DisplayName;
                }

                text.Append(i + 1).Append(". ")
                    .Append(name).Append(" x")
                    .Append(slot.Quantity).AppendLine();
            }

            text.Append("Weight: ")
                .Append(_inventory.UsedWeightGrams)
                .Append("/")
                .Append(_inventory.MaxWeightGrams)
                .Append(" g");

            _label.text = text.ToString();
        }
    }
}
```

View đăng ký `Changed` theo cặp `OnEnable/OnDisable`; `Bind` cũng xử lý trường hợp installer gọi **sau** `OnEnable`. Nếu đổi sang TextMeshPro, UI Toolkit, icon grid hoặc mobile touch, chỉ thay phần trình bày/adapter. Trong UI có nhiều slot, nên cập nhật **slot bị thay đổi** thay vì vẽ lại toàn bộ giao diện khi người chơi kéo một vật phẩm; `Changed` tổng quát ở đây phù hợp prototype.

## 8. Lưu và tải: chỉ serialize dữ liệu runtime

Không lưu `ItemDefinition` trực tiếp thành JSON để khôi phục sau khi build. Mỗi ô save chỉ cần **stable ID + quantity**, kèm phiên bản schema và metadata cần thiết.

```json
{
  "version": 1,
  "slots": [
    {"id": "material.wood", "quantity": 8},
    {"id": "material.stone", "quantity": 2},
    {"id": "", "quantity": 0}
  ]
}
```

Unity `JsonUtility` serialize **field** công khai hoặc field có `[SerializeField]` trong các lớp `[Serializable]`; nó không tự serialize mọi property của `InventoryModel`. Vì vậy tạo DTO riêng.

Tạo `InventoryFileStore.cs` (ví dụ file local đơn giản):

```csharp
using System;
using System.IO;
using MiniRunner.Gameplay;
using UnityEngine;

namespace MiniRunner.Persistence
{
    [Serializable]
    public sealed class SavedSlot
    {
        public string id;
        public int quantity;
    }

    [Serializable]
    public sealed class InventorySaveData
    {
        public int version = 1;
        public SavedSlot[] slots;
    }

    public static class InventoryFileStore
    {
        private static string FilePath =>
            Path.Combine(
                Application.persistentDataPath, "inventory.v1.json");

        public static bool Save(InventoryModel inventory)
        {
            if (inventory == null) return false;

            var data = new InventorySaveData
            {
                slots = new SavedSlot[inventory.SlotCount]
            };

            for (int i = 0; i < inventory.SlotCount; i++)
            {
                ItemSlot slot = inventory.GetSlot(i);
                data.slots[i] = new SavedSlot
                {
                    id = slot.ItemId ?? "",
                    quantity = slot.Quantity
                };
            }

            try
            {
                File.WriteAllText(FilePath, JsonUtility.ToJson(data));
                return true;
            }
            catch (Exception exception)
            {
                Debug.LogWarning("Không lưu được inventory: " +
                                 exception.Message);
                return false;
            }
        }

        public static bool TryLoad(InventoryModel inventory)
        {
            if (inventory == null) return false;

            try
            {
                if (!File.Exists(FilePath)) return false;
                InventorySaveData data =
                    JsonUtility.FromJson<InventorySaveData>(
                        File.ReadAllText(FilePath));

                if (data == null || data.version != 1 ||
                    data.slots == null ||
                    data.slots.Length != inventory.SlotCount)
                    return false;

                var snapshot = new ItemSlot[data.slots.Length];
                for (int i = 0; i < snapshot.Length; i++)
                {
                    SavedSlot slot = data.slots[i];
                    if (slot == null) return false;
                    snapshot[i] = new ItemSlot(
                        string.IsNullOrEmpty(slot.id)
                            ? null : slot.id,
                        slot.quantity);
                }

                return inventory.TryRestore(snapshot);
            }
            catch (Exception exception)
            {
                Debug.LogWarning("Không tải được inventory: " +
                                 exception.Message);
                return false;
            }
        }
    }
}
```

Gọi `InventoryFileStore.TryLoad(root.Inventory)` **sau khi** `InventorySceneRoot.Awake` đã tạo model và trước khi người chơi tương tác; gọi `Save` tại checkpoint, nút Save hoặc sự kiện lưu đã xác định. Không coi việc lưu trong `OnApplicationQuit` là bảo đảm tuyệt đối trên mobile.

**Giới hạn của demo:** `File.WriteAllText` ghi trực tiếp và đồng bộ, có thể gây I/O spike hoặc file dang dở khi ứng dụng tắt đột ngột. Production nên dùng **file tạm + cơ chế thay thế/backup phù hợp nền tảng**, version migration, kiểm tra dữ liệu hỏng, xử lý bất đồng bộ hợp lệ, và không lưu bí mật/giá trị kinh tế tin cậy chỉ ở client. Nếu số ô thay đổi sau update, `TryLoad` mẫu sẽ từ chối; một migration riêng có thể chuyển dữ liệu cũ vào kho mới theo policy.

## 9. Kiểm thử logic kho bằng NUnit

Tạo **EditMode test assembly** tham chiếu assembly chứa `MiniRunner.Gameplay` và `MiniRunner.Items`. Fake catalog chỉ cung cấp quy tắc và không tạo ScriptableObject:

```csharp
using System.Collections.Generic;
using MiniRunner.Gameplay;
using MiniRunner.Items;
using NUnit.Framework;

public sealed class InventoryModelTests
{
    private sealed class FakeCatalog : IItemRulesLookup
    {
        private readonly Dictionary<string, ItemRules> _rules =
            new Dictionary<string, ItemRules>
            {
                ["wood"] = new ItemRules(5, 500),
                ["stone"] = new ItemRules(10, 100),
                ["sword"] = new ItemRules(1, 1500),
                ["anvil"] = new ItemRules(1, 5000)
            };

        public bool TryGetRules(
            string id, out ItemRules rules)
        {
            return _rules.TryGetValue(id ?? "", out rules);
        }
    }

    [Test]
    public void Add_RespectsWeightAndStackCapacity()
    {
        var inventory = new InventoryModel(
            slotCount: 2, maxWeightGrams: 2500,
            rules: new FakeCatalog());

        Assert.That(inventory.Add("wood", 10), Is.EqualTo(5));
        Assert.That(inventory.Count("wood"), Is.EqualTo(5));
        Assert.That(inventory.UsedWeightGrams, Is.EqualTo(2500));
        Assert.That(inventory.Add("wood", 1), Is.Zero);
    }

    [Test]
    public void Craft_FailureDoesNotConsumeMaterials()
    {
        var inventory = new InventoryModel(
            2, 2000, new FakeCatalog());
        Assert.That(inventory.Add("wood", 4), Is.EqualTo(4));

        bool crafted = inventory.TryCraft(
            new[] { new ItemAmount("wood", 3) },
            outputId: "anvil", outputQuantity: 1);

        Assert.That(crafted, Is.False);
        Assert.That(inventory.Count("wood"), Is.EqualTo(4));
        Assert.That(inventory.Count("anvil"), Is.Zero);
    }

    [Test]
    public void Craft_SuccessCommitsInputsAndOutput()
    {
        var inventory = new InventoryModel(
            2, 2000, new FakeCatalog());
        Assert.That(inventory.Add("wood", 3), Is.EqualTo(3));

        bool crafted = inventory.TryCraft(
            new[] { new ItemAmount("wood", 3) },
            outputId: "sword", outputQuantity: 1);

        Assert.That(crafted, Is.True);
        Assert.That(inventory.Count("wood"), Is.Zero);
        Assert.That(inventory.Count("sword"), Is.EqualTo(1));
    }

    [Test]
    public void Restore_InvalidItemIdLeavesInventoryUnchanged()
    {
        var inventory = new InventoryModel(
            2, 2000, new FakeCatalog());
        inventory.Add("stone", 2);

        bool loaded = inventory.TryRestore(new[]
        {
            new ItemSlot("missing-id", 1),
            default(ItemSlot)
        });

        Assert.That(loaded, Is.False);
        Assert.That(inventory.Count("stone"), Is.EqualTo(2));
    }
}
```

Test xác minh các invariant quan trọng: kho không vượt cân nặng, không sinh stack vượt giới hạn, craft thất bại không mất nguyên liệu và restore từ chối ID lạ. Nếu dự án dùng `.asmdef` tách Domain với ScriptableObject, thêm reference phù hợp cho test assembly và bật tham chiếu tới NUnit/Test Framework theo cấu hình Unity.

**PlayMode vẫn cần:** test trigger pickup, component bị thiếu trên prefab, UI bị enable/disable, save path thực, object pool, nhiều collider cùng chạm pickup và thay scene. Unit test trên class thuần không chứng minh collider/Inspector đã được cấu hình đúng.

## 10. Quy tắc thiết kế cho dự án lớn

### 10.1. Định nghĩa tĩnh và trạng thái có thể thay đổi

- Không tăng `quantity` hoặc giảm `durability` trực tiếp trên **ItemDefinition.asset**: đó là data dùng chung cho toàn bộ bản sao. Với kiếm riêng, tạo `ItemInstance` chứa instance ID, definition ID, durability và modifiers; giữ nó trong kho và DTO save.
- Chỉ lưu **reference tới ScriptableObject** ở nơi cấu hình như prefab, recipe, catalog. Trạng thái runtime cần model/instance riêng.
- Không lưu ID theo tên địa phương hóa. Có thể dịch displayName/icon/tooltip mà không sửa save.
- Khi đổi maxStack/weight trong bản update, phải định nghĩa cách xử lý save cũ vi phạm quy tắc mới: chia stack, chuyển vào mailbox, giữ bản backup hoặc từ chối có thông báo. Không tự xóa vật phẩm.

### 10.2. Tài nguyên không chỉ là item

Gỗ/đá/đạn thường là **item count** trong inventory; HP, mana, stamina hay tiền vàng có thể là **resource meter/wallet** với quy tắc riêng. Đừng ép HP vào một slot “mỗi điểm máu là một vật phẩm” chỉ vì cùng là số nguyên.

| Dạng tài nguyên | Mô hình nên cân nhắc | Vấn đề quan trọng |
| --- | --- | --- |
| Gỗ, đá, vật liệu chế tạo | Item stacks trong InventoryModel | MaxStack, slot, weight, recipe |
| Vàng, XP, điểm kỹ năng | Wallet/progression state | Giới hạn min/max, transaction, chống gian lận |
| HP, mana, stamina | Resource meter trong gameplay model | Regeneration, damage, buff/debuff |
| Vũ khí có độ bền/affix | Unique item instance | Instance ID, durability, modifiers |
| Vật phẩm nhiệm vụ | Quest state hoặc kho có policy riêng | Không cho xóa, không thể chuyển tùy ý |

### 10.3. Hiệu năng và quyền sở hữu

Đừng làm `FindObjectsOfType` hoặc tìm asset theo tên ở mỗi lần nhặt. Tạo catalog index một lần, truyền reference rõ từ composition root; dùng sự kiện `Changed` để cập nhật UI **khi có biến đổi**, không dựng lại toàn bộ danh sách mỗi frame. Với kho có hàng nghìn vật phẩm, có thể thay quét tuyến tính bằng index theo item ID và làm mới chỉ những slot thay đổi, nhưng **đo bằng Profiler trước khi tối ưu**.

Khi dùng mạng/co-op, client không nên tự tuyên bố đã sở hữu một item hiếm và tự cập nhật authoritative inventory. Server hoặc authoritative gameplay service phải xác minh pickup, crafting, trade, currency, chống trùng request và ghi dữ liệu; ScriptableObject chỉ là mô tả nội dung.

## 11. Thực hành: thu thập và chế tạo trong MiniRunner

**Bối cảnh:** Người chơi có kho **3 ô**, sức chứa **5.000 g**. Gỗ có maxStack **20**, nặng **500 g/đơn vị**; đá có maxStack **10**, nặng **800 g/đơn vị**; kiếm có maxStack **1**, nặng **1.500 g**. Công thức chế tạo `1 kiếm = 2 gỗ + 2 đá`. Tại điểm xuất phát kho rỗng, có pickup 8 gỗ và 4 đá.

### 11.1. Yêu cầu

1. Tạo `ItemDefinition` cho gỗ/đá/kiếm, gán ID ổn định và thêm vào `ItemCatalog`. Tạo `RecipeDefinition` dùng 2 gỗ + 2 đá → 1 kiếm.
2. Lắp `InventorySceneRoot` với 3 ô, 5.000 g, gắn `InventoryTextView` lên Canvas và bind catalog.
3. Tạo hai prefab pickup có Trigger Collider; khi Player chạm, gọi `AddItem` và chỉ ẩn pickup nếu nhận đủ số lượng.
4. Tính số gỗ nhặt được từ pickup 8 gỗ vào kho rỗng; tiếp tục thử nhặt 4 đá. Phần còn lại của pickup đá là bao nhiêu? Vì sao?
5. Từ kho thu được, thử chế tạo kiếm. Xác định xem có đủ nguyên liệu không và output có vừa sau khi tiêu thụ không. Nếu thất bại, chứng minh kho gốc không đổi.
6. Dùng thao tác `Remove` hoặc `TryMove` để sắp xếp, làm trống chỗ khi cần; thử craft lại. Kiểm tra HUD cập nhật khi model phát `Changed`.
7. Lưu JSON, chạy lại session và load bằng stable ID. Thử sửa save thành một ID không tồn tại hoặc số lượng vượt maxStack; hệ thống phải từ chối thay kho.
8. Dùng Unity Test Runner chạy bốn unit test ở mục 9; trong PlayMode test pickup bị chạm hai lần nhanh và một prefab được tái sử dụng từ object pool.

### 11.2. Tự đối chiếu số liệu

- Nhặt **8 gỗ** cần `8 × 500 = 4.000 g`, vừa kho; còn **1.000 g**.
- Với 4 đá nặng 800 g/viên, kho chỉ nhận được **1 đá** (`800 g`), tổng sau nhặt **4.800 g**; pickup đá còn **3 đá**.
- Recipe cần **2 đá** nhưng kho chỉ có **1**: `TryCraft` phải trả **false**, không trừ gỗ hay đá.
- Nếu bỏ bớt gỗ để có sức chứa rồi nhặt thêm **1 đá**, kho có đủ 2 đá và ít nhất 2 gỗ để craft. Sau khi tiêu thụ 2 gỗ (1.000 g) + 2 đá (1.600 g) và thêm kiếm (1.500 g), khối lượng mới giảm tổng **1.100 g** so với trạng thái ngay trước chế tạo. Phải kiểm tra cả ô trống/stack để xác nhận output đặt được.
- `TryMove` chỉ chuyển/gộp cùng ID; việc đổi hai ID khác nhau cần thao tác swap riêng có kiểm tra.

**Câu hỏi suy luận:** Nếu kiếm có độ bền ngẫu nhiên, vì sao không dùng một stack “kiếm × 10”? Nếu giảm maxStack của gỗ từ 20 xuống 5 sau một bản update, save đang có stack 8 gỗ cần được xử lý thế nào? Nếu hai người chơi nhặt cùng một rương trong game mạng, ai quyết định người nhận và số lượng cuối cùng?

## 12. Lỗi thường gặp và kết luận

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Sửa số lượng vật phẩm của Player A khiến Player B thay đổi | Ghi runtime quantity vào asset ScriptableObject dùng chung | Chuyển quantity/durability sang model hoặc ItemInstance riêng |
| Đổi tên asset khiến load không tìm thấy item | Save dựa vào asset name/displayName | Dùng stable ID + catalog + migration |
| Một loại vật phẩm có hai cấu hình khác nhau không rõ | Stable ID trùng trong catalog | Validate và chặn build khi ID trùng |
| Nhặt một phần nhưng pickup biến mất | Tắt object khi `accepted > 0` | Giảm phần còn lại, chỉ tắt khi quantity bằng 0 |
| Craft thiếu nguyên liệu nhưng kho vẫn bị trừ | Gọi Remove trước khi kiểm tra đủ mọi điều kiện | Thử trên snapshot và commit nguyên tử |
| Stack vượt maxStack hoặc save làm kho hỏng | Không kiểm tra số lượng, weight, slot khi load | Validate toàn bộ snapshot trước khi commit |
| UI không đổi sau khi nhặt | View không subscribe event hoặc Bind sai lifecycle | `OnEnable/OnDisable`, cập nhật khi `Changed` |
| Prefab spawn không biết InventorySceneRoot | Prefab asset không giữ được reference tới GameObject của scene | Bind dependency từ spawner/installer runtime |
| Vật phẩm rơi chạm Player mà không nhận | Thiếu Trigger/Rigidbody/Tag hoặc layer collision | Kiểm tra setup Physics 2D/3D và PlayMode test |
| Load chậm/giật hoặc mất file save | Ghi file đồng bộ mỗi pickup và không có file tạm/backup | Lưu theo checkpoint, thiết kế atomic replace và phục hồi |

**Ghi nhớ:** **Asset định nghĩa nội dung**, **model giữ trạng thái**, **application điều phối giao dịch**, còn **MonoBehaviour kết nối Unity và UI**. Khi thêm một item hoặc recipe, lý tưởng là author thêm dữ liệu thay vì sửa hàng chục câu lệnh theo tên vật phẩm. Tính đúng của gameplay đến từ các invariant: **ID hợp lệ, stack không vượt giới hạn, không âm, không vượt khối lượng, và thao tác nhiều bước phải nguyên tử**.

### Tài liệu Unity chính thức

- [Unity Manual — ScriptableObject](https://docs.unity3d.com/Manual/class-ScriptableObject.html)
- [Unity Scripting API — CreateAssetMenuAttribute](https://docs.unity3d.com/ScriptReference/CreateAssetMenuAttribute.html)
- [Unity Scripting API — JsonUtility](https://docs.unity3d.com/ScriptReference/JsonUtility.html)
- [Unity Scripting API — Application.persistentDataPath](https://docs.unity3d.com/ScriptReference/Application-persistentDataPath.html)
- [Unity Scripting API — MonoBehaviour.OnTriggerEnter](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnTriggerEnter.html)
- [Unity Test Framework package](https://docs.unity3d.com/Packages/com.unity.test-framework@latest)
