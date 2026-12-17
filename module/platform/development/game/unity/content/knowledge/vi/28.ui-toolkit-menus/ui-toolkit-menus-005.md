# Hiển thị kho đồ bằng ListView và gỡ liên kết cũ khi tái sử dụng dòng trong Unity

## 1. Mục tiêu và tình huống thực tế

Trong một game nhập vai có **500–2.000 dòng vật phẩm**, giao diện kho đồ phải cuộn mượt, hiển thị đúng icon/tên/số lượng và cho phép chọn hoặc sử dụng vật phẩm. Nếu tạo sẵn 2.000 GameObject hoặc 2.000 `VisualElement` chỉ để hiển thị 12 dòng đang nằm trong cửa sổ, UI có thể tốn bộ nhớ và thời gian dựng layout không cần thiết.

**UI Toolkit `ListView`** giải quyết vấn đề bằng **virtualization**: tạo một số phần tử giao diện đủ để phủ vùng nhìn, sau đó **tái sử dụng chúng** khi người chơi cuộn. Tuy nhiên, chính hành vi tái sử dụng dễ gây lỗi: nút “Dùng” của dòng đang hiển thị **Đá** lại xử lý **Gỗ** ở dòng trước, hoặc mỗi lần cuộn về một dòng lại phát sự kiện thay đổi số lượng nhiều lần.

Bài thuộc chương **Menu với UI Toolkit** của module **GAME_UNITY**. Mục tiêu là viết giao diện kho đồ bằng **UXML, USS và C#**, nối với mô hình gameplay nhưng không để lớp UI nắm quyền quyết định số lượng vật phẩm. Các kỹ thuật này liên hệ trực tiếp đến MonoBehaviour, tài nguyên icon, prefab/scene, quản lý sự kiện và đo hiệu năng trên thiết bị đích.

Sau bài học, bạn sẽ:

- Giải thích chính xác vai trò `itemsSource`, `makeItem`, `bindItem`, `unbindItem` và `destroyItem`.
- Tạo `ListView` runtime có tên vật phẩm, số lượng, icon và nút **Dùng**.
- Gỡ callback của **bản ghi cũ** trước khi một `VisualElement` được bind sang bản ghi mới.
- Tránh closure giữ **index cũ**, tránh đăng ký lặp listener và phân biệt **ID item** với **ID slot/stack**.
- Chọn đúng `RefreshItem`, `RefreshItems` hay `Rebuild`.
- Kiểm tra bằng chuột, gamepad, màn hình nhỏ, bộ dữ liệu lớn và profiler.

**Phiên bản:** Ví dụ dùng API `UnityEngine.UIElements` của **Unity 6** và cơ chế dữ liệu C# điều khiển thủ công. Unity 6 còn có workflow data binding và `itemTemplate`/`bindingSourceSelectionMode`; đây là các lựa chọn khác, không nên trộn không chủ đích với ví dụ `makeItem/bindItem` bên dưới.

## 2. ListView ảo hóa khác ScrollView thường như thế nào?

Một `ScrollView` chứa 2.000 phần tử con có thể phải quản lý layout của phần lớn cây hiển thị ấy. `ListView` nhận **danh sách nguồn dữ liệu** và một mẫu để dựng dòng; nó tạo số dòng vật lý phù hợp với **viewport**, rồi gắn chúng lần lượt vào các item dữ liệu.

```text
itemsSource: 1.000 InventoryRecord
       [0] Gỗ ×7
       [1] Đá ×3
       [2] Bình máu ×2
       ...
       [999] Chìa khóa ×1
                       |
             ListView virtualization
                       |
           Viewport cao ~ 5 dòng
           + ít dòng dự phòng
                       |
    VisualElement A → bind index 0
    VisualElement B → bind index 1
    VisualElement C → bind index 2
    ...

Người chơi cuộn xuống:
    VisualElement A → unbind index 0
                    → bind index 8
    VisualElement B → unbind index 1
                    → bind index 9
```

Số dòng tạo thật phụ thuộc viewport, item height, virtualization method và phần tử dự phòng; **không có bảo đảm luôn đúng 5 hay 12 dòng**. `ListView` chỉ ảo hóa **view**, không tự tối ưu mọi phép truy vấn inventory, lọc, sort hoặc tải icon.

| Callback/API | Khi nào dùng? | Quy tắc sở hữu |
| --- | --- | --- |
| `itemsSource` | `IList` dữ liệu được `ListView` hiển thị | Gameplay/adapter sở hữu dữ liệu; UI giữ nguồn phù hợp |
| `makeItem` | Cần một **VisualElement mới** để đưa vào pool giao diện | Tạo cấu trúc dòng, đăng ký callback UI một lần |
| `bindItem(element, index)` | Một element được liên kết với item tại index | Gán nội dung hiện tại; thiết lập subscription tới item |
| `unbindItem(element, index)` | Element ngừng liên kết với item cũ trước khi được tái sử dụng | **Unsubscribe item cũ**, xóa reference/state dễ gây nhầm |
| `destroyItem(element)` | Element từ `makeItem` không còn cần và bị loại khỏi pool | Dọn listener tạo một lần và resource thuộc element |
| `RefreshItem(index)` | Dữ liệu của một index thay đổi | Rebind item đó **nếu đang hiện** |
| `RefreshItems()` | Dữ liệu nguồn thay đổi và view cần cập nhật | Rebind các item đang hiện; thường rẻ hơn Rebuild |
| `Rebuild()` | Cấu trúc/view template thay đổi đáng kể | Xóa/tạo lại các element đang hiện; tốn kém hơn refresh |

**Tâm điểm của bài:** `bindItem` có thể được gọi **nhiều lần trên cùng element**, nhưng mỗi lần chỉ được tồn tại **một liên kết dữ liệu đang hoạt động**. Đối xứng giữa `Bind` và `Unbind` là invariant quan trọng như việc ghép `Load` và `Release` khi quản lý tài nguyên.

## 3. Chuẩn bị UI Toolkit runtime: UIDocument, UXML và USS

### 3.1. Tạo scene và tài nguyên giao diện

1. Tạo scene thử `InventoryListLab`.
2. Tạo **Panel Settings** asset và một **UXML** asset tên `InventoryMenu.uxml` bằng **UI Builder** hoặc trình soạn thảo UXML.
3. Tạo file stylesheet **USS** tên `InventoryMenu.uss` và gắn cho UXML trong UI Builder.
4. Tạo GameObject `InventoryUI` có component `UIDocument`; gán **Panel Settings** và **Source Asset = InventoryMenu.uxml**.
5. Thêm script C# `InventoryListViewPresenter` ở mục 6 lên **cùng GameObject**.
6. Trong Game view, UI phải xuất hiện khi UIDocument active; nhớ cấu hình **EventSystem/Input System UI** phù hợp thiết bị tương tác, nhất là gamepad và touch.

Đừng tạo **Canvas** chỉ để chứa `ListView`: `UIDocument` dùng runtime panel của **UI Toolkit**, không phải Canvas/uGUI hierarchy. Nếu dự án đã có uGUI HUD, bạn có thể dùng UI Toolkit cho menu nhưng phải kiểm tra thứ tự panel, focus và input để hai hệ không tranh quyền.

### 3.2. InventoryMenu.uxml — cấu trúc đơn giản

```xml
<ui:UXML xmlns:ui="UnityEngine.UIElements">
    <ui:VisualElement name="inventory-root" class="inventory-root">
        <ui:Label text="KHO ĐỒ" class="inventory-title" />
        <ui:Label name="item-count" text="Đang tải..." />

        <ui:ListView name="inventory-list" class="inventory-list" />

        <ui:VisualElement class="inventory-toolbar">
            <ui:Button name="add-demo" text="Thêm dòng demo" />
            <ui:Button name="change-demo" text="Tăng số lượng dòng đầu" />
        </ui:VisualElement>
    </ui:VisualElement>
</ui:UXML>
```

Tên `inventory-list`, `item-count`, `add-demo` và `change-demo` là **hợp đồng Query** với C#. Đổi tên trong UI Builder nhưng không sửa `root.Q<T>("name")` sẽ dẫn tới null reference.

### 3.3. InventoryMenu.uss — đặt kích thước theo vùng nhìn

```css
.inventory-root {
    flex-grow: 1;
    padding-left: 20px;
    padding-right: 20px;
    padding-top: 16px;
    padding-bottom: 16px;
}

.inventory-title {
    font-size: 24px;
    -unity-font-style: bold;
    margin-bottom: 8px;
}

.inventory-list {
    flex-grow: 1;
    min-height: 240px;
    margin-top: 8px;
    margin-bottom: 8px;
}

.inventory-row {
    height: 56px;
    flex-direction: row;
    align-items: center;
    padding-left: 8px;
    padding-right: 8px;
}

.inventory-icon {
    width: 36px;
    height: 36px;
    margin-right: 10px;
}

.inventory-name { flex-grow: 1; }
.inventory-quantity { min-width: 60px; }
.inventory-toolbar { flex-direction: row; }
```

Trong ví dụ dùng **Fixed Height virtualization**, `ListView.fixedItemHeight` sẽ là **56** để phù hợp chiều cao `.inventory-row`. Nếu USS đặt chiều cao thực khác giá trị C#, cuộn có thể nhảy vị trí, tạo khoảng trắng hoặc cắt dòng. UI Toolkit có layout flex; cần đảm bảo **ListView có chiều cao hữu hạn hoặc nhận diện được trong vùng parent**, không đặt một danh sách cao vô hạn rồi kỳ vọng virtualization tiết kiệm như khi cuộn trong viewport nhỏ.

## 4. Dữ liệu: ID item và ID của dòng đang được chọn

Mỗi dòng cần lưu thông tin để vẽ UI: tên, sprite, số lượng và **khóa slot/stack ổn định**. Không sử dụng tên hiển thị làm ID; cùng item `material.wood` có thể xuất hiện trong **hai stack khác nhau**.

Ví dụ:

| SlotKey | ItemId | Tên hiển thị | Số lượng |
| --- | --- | --- | ---: |
| `slot-001` | `material.wood` | Gỗ | 7 |
| `slot-002` | `material.wood` | Gỗ | 13 |
| `slot-003` | `material.stone` | Đá | 3 |

Nếu giao diện sort theo số lượng, **index màn hình** của `slot-002` sẽ thay đổi nhưng `SlotKey` vẫn xác định đúng vị trí/bản ghi theo hợp đồng với model. Trong game thực, controller phải **xác minh lại slot ID và trạng thái item** tại thời điểm xử lý lệnh, bởi slot có thể đã thay đổi trong lúc người chơi thao tác hoặc đang chờ server.

### 4.1. InventoryRecord.cs — bản ghi demo có sự kiện

```csharp
using System;
using UnityEngine;

namespace MiniRunner.UiToolkitInventory
{
    public sealed class InventoryRecord
    {
        public string SlotKey { get; }
        public string ItemId { get; }
        public string DisplayName { get; }
        public Sprite Icon { get; }
        public int Quantity { get; private set; }

        public event Action<InventoryRecord> Changed;

        public InventoryRecord(
            string slotKey,
            string itemId,
            string displayName,
            int quantity,
            Sprite icon = null)
        {
            if (string.IsNullOrWhiteSpace(slotKey) ||
                string.IsNullOrWhiteSpace(itemId))
            {
                throw new ArgumentException(
                    "SlotKey và ItemId không được rỗng.");
            }
            if (quantity < 0)
                throw new ArgumentOutOfRangeException(nameof(quantity));

            SlotKey = slotKey;
            ItemId = itemId;
            DisplayName = displayName ?? itemId;
            Quantity = quantity;
            Icon = icon;
        }

        public void SetQuantity(int value)
        {
            if (value < 0)
                throw new ArgumentOutOfRangeException(nameof(value));
            if (Quantity == value) return;

            Quantity = value;
            Changed?.Invoke(this);
        }
    }
}
```

**Đây là view model demo**, không phải inventory gameplay hoàn chỉnh. Production nên chuyển dữ liệu từ hệ thống kho đồ có luật max stack, khối lượng, chế tạo, lưu/load, transaction và quyền sở hữu sang snapshot/view model. Phương thức `SetQuantity` trong bài chỉ phục vụ **mô phỏng gameplay đã thay đổi số lượng**, không có nghĩa UI được phép tự tăng item để gian lận.

Mẫu có sự kiện **trên từng bản ghi** để thấy rõ lý do phải unsubscribe khi tái sử dụng dòng. Nếu ứng dụng dùng model chỉ phát một sự kiện `InventoryChanged` tổng, bạn có thể bỏ subscriber per-row và để presenter gọi `RefreshItem/RefreshItems` khi nhận snapshot mới; nhưng vẫn cần xóa trạng thái UI cũ khi `unbindItem`.

## 5. InventoryRowElement.cs — một dòng có thể bind nhiều lần

Điểm then chốt là **hai nhóm sự kiện có vòng đời khác nhau**:

1. Nút `Button.clicked` thuộc **cấu trúc VisualElement**: đăng ký **một lần trong constructor** (tương đương `makeItem`), hủy khi `destroyItem`.
2. `InventoryRecord.Changed` thuộc **bản ghi dữ liệu hiện tại**: đăng ký mỗi lần `Bind(record)`, hủy trong `Unbind()` trước khi chuyển sang record khác.

Tạo file `InventoryRowElement.cs`:

```csharp
using System;
using UnityEngine.UIElements;

namespace MiniRunner.UiToolkitInventory
{
    public sealed class InventoryRowElement : VisualElement
    {
        private readonly Image _icon = new Image();
        private readonly Label _name = new Label();
        private readonly Label _quantity = new Label();
        private readonly Button _useButton = new Button();

        private InventoryRecord _bound;
        private bool _disposed;

        public event Action<string> UseRequested;

        public InventoryRowElement()
        {
            AddToClassList("inventory-row");
            _icon.AddToClassList("inventory-icon");
            _name.AddToClassList("inventory-name");
            _quantity.AddToClassList("inventory-quantity");

            _useButton.text = "Dùng";
            _useButton.clicked += HandleUseClicked; // MỘT lần.

            Add(_icon);
            Add(_name);
            Add(_quantity);
            Add(_useButton);
            ResetVisuals();
        }

        public void Bind(InventoryRecord record)
        {
            if (_disposed)
                throw new ObjectDisposedException(
                    nameof(InventoryRowElement));
            if (record == null)
                throw new ArgumentNullException(nameof(record));

            // Phòng cả trường hợp ListView gọi bind lặp
            // mà không có một lần unbind ngay trước đó.
            Unbind();

            _bound = record;
            _bound.Changed += HandleRecordChanged;
            RenderCurrent();
        }

        public void Unbind()
        {
            if (_bound != null)
                _bound.Changed -= HandleRecordChanged;

            _bound = null;
            ResetVisuals();
        }

        private void HandleRecordChanged(InventoryRecord changed)
        {
            // Callback từ item cũ không được cập nhật dòng mới.
            if (ReferenceEquals(changed, _bound))
                RenderCurrent();
        }

        private void RenderCurrent()
        {
            if (_bound == null) return;
            _icon.sprite = _bound.Icon;
            _name.text = _bound.DisplayName;
            _quantity.text = "×" + _bound.Quantity;
            _useButton.SetEnabled(_bound.Quantity > 0);
        }

        private void ResetVisuals()
        {
            _icon.sprite = null;
            _name.text = "";
            _quantity.text = "";
            _useButton.SetEnabled(false);
        }

        private void HandleUseClicked()
        {
            // KHÔNG giữ int index của lần bind trước.
            if (_bound != null && _bound.Quantity > 0)
                UseRequested?.Invoke(_bound.SlotKey);
        }

        public void Dispose()
        {
            if (_disposed) return;

            Unbind();
            _useButton.clicked -= HandleUseClicked;
            UseRequested = null;
            _disposed = true;
        }
    }
}
```

### 5.1. Vì sao `Unbind()` phải xóa cả dữ liệu hiển thị?

Sau khi một row được gỡ khỏi `slot-001`, bạn không muốn nó còn:

- `InventoryRecord` cũ trong field `_bound`.
- Listener `Changed` gắn lên bản ghi cũ.
- Icon/tên/số lượng của item cũ xuất hiện thoáng qua khi cuộn nhanh.
- Nút còn enabled khi row đang trống hoặc item đã bị xóa.

`ResetVisuals` đặt trạng thái trung tính ngay trong `Unbind`. Một row không được bind **không được đại diện cho item nào**. Nếu một icon được tải bất đồng bộ bằng Addressables, `Unbind` còn phải hủy quyền sở hữu/giảm lease phù hợp và kiểm tra **generation token** khi callback tải xong; không để icon của item cũ ghi đè lên item mới.

### 5.2. Vì sao nút không giữ `index` trong closure?

Một lỗi phổ biến:

```csharp
// SAI: đặt trong bindItem, chạy lại qua mỗi lần recycle.
button.clicked += () => UseSlot(index);
```

Nếu row lần lượt bind index 2, 20, 40, nó có thể giữ **ba delegate**. Click sẽ gọi cả index cũ lẫn mới; sau khi sort, ngay cả index 40 cũng có thể trỏ sang item khác. Mã đúng tạo listener một lần, và khi click nó đọc `_bound.SlotKey` **tại thời điểm click**. Trạng thái data vẫn phải được gameplay kiểm tra khi thực thi.

## 6. InventoryListViewPresenter.cs — lắp đầy đủ make/bind/unbind/destroy

Script dưới đây chủ động tạo **120 dòng dữ liệu demo** để người học cuộn thử. Nó không sửa gameplay thật khi nhấn nút “Dùng”; thay vào đó phát sự kiện `UseSlotRequested` để lớp điều phối gửi lệnh tới inventory model.

### 6.1. Controller runtime

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace MiniRunner.UiToolkitInventory
{
    [RequireComponent(typeof(UIDocument))]
    public sealed class InventoryListViewPresenter : MonoBehaviour
    {
        [SerializeField] private UIDocument _document;

        private readonly List<InventoryRecord> _items =
            new List<InventoryRecord>();
        private readonly HashSet<InventoryRowElement> _rows =
            new HashSet<InventoryRowElement>();

        private ListView _list;
        private Label _countLabel;
        private Button _addButton;
        private Button _changeButton;
        private int _nextSlotNumber;

        // Gameplay/controller sẽ subscribe để xử lý thao tác.
        public event Action<string> UseSlotRequested;

        private void Awake()
        {
            if (_document == null)
                _document = GetComponent<UIDocument>();

            // DỮ LIỆU MẪU để thử cuộn; không dùng làm save inventory.
            for (int i = 0; i < 120; i++)
            {
                string itemId = i % 2 == 0
                    ? "material.wood" : "material.stone";
                _items.Add(new InventoryRecord(
                    $"slot-{i:000}", itemId,
                    i % 2 == 0 ? "Gỗ" : "Đá",
                    (i % 20) + 1));
            }
            _nextSlotNumber = _items.Count;
        }

        private void OnEnable()
        {
            if (_document == null) return;

            VisualElement root = _document.rootVisualElement;
            _list = root?.Q<ListView>("inventory-list");
            _countLabel = root?.Q<Label>("item-count");
            _addButton = root?.Q<Button>("add-demo");
            _changeButton = root?.Q<Button>("change-demo");

            if (_list == null)
            {
                Debug.LogError(
                    "UXML thiếu ListView inventory-list.", this);
                return;
            }

            _list.selectionType = SelectionType.None;
            _list.virtualizationMethod =
                CollectionVirtualizationMethod.FixedHeight;
            _list.fixedItemHeight = 56f;

            _list.makeItem = MakeItem;
            _list.bindItem = BindItem;
            _list.unbindItem = UnbindItem;
            _list.destroyItem = DestroyItem;
            _list.itemsSource = _items;
            _list.Rebuild();

            if (_addButton != null)
                _addButton.clicked += AddDemoItem;
            if (_changeButton != null)
                _changeButton.clicked += ChangeFirstItem;

            UpdateCounter();
        }

        private VisualElement MakeItem()
        {
            var row = new InventoryRowElement();
            row.UseRequested += OnUseRequested; // Một lần/row.
            _rows.Add(row);
            return row;
        }

        private void BindItem(VisualElement element, int index)
        {
            var row = (InventoryRowElement)element;
            if (index >= 0 && index < _items.Count)
                row.Bind(_items[index]);
            else
                row.Unbind();
        }

        private void UnbindItem(VisualElement element, int index)
        {
            // index là index CŨ, không dùng để đọc dữ liệu mới.
            ((InventoryRowElement)element).Unbind();
        }

        private void DestroyItem(VisualElement element)
        {
            var row = (InventoryRowElement)element;
            row.UseRequested -= OnUseRequested;
            row.Dispose();
            _rows.Remove(row);
        }

        private void OnUseRequested(string slotKey)
        {
            UseSlotRequested?.Invoke(slotKey);
            Debug.Log("Yêu cầu dùng slot: " + slotKey, this);
        }

        private void AddDemoItem()
        {
            int i = _nextSlotNumber++;
            _items.Add(new InventoryRecord(
                $"slot-{i:000}", "consumable.potion",
                "Bình máu", 1));

            _list?.RefreshItems();
            UpdateCounter();
        }

        private void ChangeFirstItem()
        {
            if (_items.Count == 0) return;

            // Chỉ mô phỏng model vừa thay đổi;
            // row đang bind với bản ghi sẽ nhận Changed.
            InventoryRecord first = _items[0];
            first.SetQuantity(first.Quantity + 1);
        }

        private void UpdateCounter()
        {
            if (_countLabel != null)
                _countLabel.text = "Số dòng: " + _items.Count;
        }

        private void OnDisable()
        {
            if (_addButton != null)
                _addButton.clicked -= AddDemoItem;
            if (_changeButton != null)
                _changeButton.clicked -= ChangeFirstItem;

            if (_list != null)
            {
                // Cho ListView trả các row đang bind về pool trước
                // khi bỏ những callback điều khiển lifecycle.
                _list.itemsSource = null;
                _list.makeItem = null;
                _list.bindItem = null;
                _list.unbindItem = null;
                _list.destroyItem = null;
            }

            // Phòng trường hợp panel bị gỡ khi row còn được giữ:
            // cleanup là idempotent, không để listener mồ côi.
            foreach (InventoryRowElement row in _rows)
            {
                row.UseRequested -= OnUseRequested;
                row.Dispose();
            }
            _rows.Clear();

            _list = null;
            _countLabel = null;
            _addButton = null;
            _changeButton = null;
        }
    }
}
```

### 6.2. Ba vòng đời độc lập trong controller

**Vòng đời panel:** `OnEnable` lấy root của UIDocument và đăng ký callback; `OnDisable` tháo các nút demo, nguồn dữ liệu, callbacks của ListView và các row còn sống. Khi UIDocument bị disable/enable nhiều lần, không được có thêm subscriber từ một panel cũ giữ presenter sống vô tình.

**Vòng đời element:** `MakeItem` tạo `InventoryRowElement`, chỉ một lần đăng ký `UseRequested`; `DestroyItem` tháo listener và gọi `Dispose()`. Unity có thể gọi destroy khi `Rebuild` hoặc pool cần loại element.

**Vòng đời data-binding:** `BindItem` gắn row với `_items[index]`; `UnbindItem` hủy listener trên **record cũ**. Row vẫn có thể sống trong ListView để được dùng cho index tiếp theo mà **không tạo thêm Button hay listener**.

Trong dự án lớn, đừng lưu hết item definition hoặc texture vào từng row như một nguồn sở hữu lâu dài. Icon có thể được quản lý bởi một catalog/session cache có vòng đời rõ; row chỉ mượn trong khi nó đang hiển thị, hoặc có lease riêng nếu phải load bất đồng bộ.

### 6.3. Một chú ý về `Rebuild()`

Ở ví dụ này, `Rebuild()` được gọi khi **khởi tạo lại panel** để tránh tái sử dụng cây row đã bị `Dispose` trong một UIDocument được bật lại. Không được gọi `Rebuild()` **mỗi lần số lượng đổi** hoặc **mỗi frame**; bình thường `RefreshItems`/`RefreshItem` nhẹ hơn. Với dự án quản lý root visual tree ổn định xuyên suốt, có thể bỏ đoạn teardown/cấu trúc lại và giữ callbacks khi ẩn panel, miễn mọi subscription dữ liệu có vòng đời rõ.

## 7. Bốn kiểu lỗi do liên kết cũ và cách chứng minh đã sửa

### 7.1. Listener tăng dần sau nhiều lần cuộn

**Sai:**

```csharp
listView.bindItem = (element, i) =>
{
    Button use = element.Q<Button>("use");
    use.clicked += () => inventory.Use(i); // Thêm callback MỖI lần bind.
};
```

**Hậu quả:** giả sử cùng một row vật lý được bind **20 lần**, mỗi lần thêm một closure. Nếu không unsubscribe, có thể còn **20 callback**; một lần click gọi tới nhiều index cũ hoặc kích hoạt hành động nhiều lần. Đồng thời closure giữ reference tới inventory/controller cũ làm rò lifetime.

**Đúng:** đăng ký `Button.clicked` một lần trong constructor/makeItem; khi click, đọc bản ghi `_bound` hiện tại. Khi không còn cần element, `destroyItem` gọi `Dispose` để gỡ callback.

### 7.2. Thay text nhưng không gỡ event của data cũ

Giả sử row A bind `slot-001` rồi sau khi cuộn chuyển sang `slot-020`. Nếu row chưa hủy `slot-001.Changed`, khi gỗ ở slot 001 thay đổi, row A dù đang hiển thị slot 020 vẫn nhận callback. Một nhánh code cẩu thả có thể vẽ **Gỗ** trở lại hoặc gọi logic không mong muốn.

Mã `InventoryRowElement.Bind` **luôn gọi `Unbind` trước**, dù framework cũng có `unbindItem`. Đây là hai tầng bảo vệ: lifecycle chuẩn của ListView và invariant của row tự bảo vệ khi caller bind lặp.

### 7.3. Gỡ sai delegate

```csharp
// SAI: hai lambda nhìn giống nhau nhưng là hai delegate khác nhau.
button.clicked += () => UseSlot(id);
button.clicked -= () => UseSlot(id);
```

Để unsubscribe, phải giữ **cùng delegate instance** hoặc dùng **method group** như `_useButton.clicked += HandleUseClicked` và `-= HandleUseClicked`. Với record event cũng vậy: thêm/bớt đúng `HandleRecordChanged`.

### 7.4. Hủy row khi nó mới chỉ được unbind

`unbindItem` **không đồng nghĩa destroy**. Nếu trong unbind bạn xóa luôn Button, style hay VisualElement con, dòng được tái sử dụng sau đó sẽ thiếu cấu trúc UI. Đúng là:

- **Unbind:** hủy liên kết dữ liệu, đặt UI về trung tính.
- **Destroy:** hủy listener cấp element và những tài nguyên do element sở hữu.

Không gọi `Object.Destroy` lên `VisualElement`: nó không phải GameObject/MonoBehaviour. Cây UI Toolkit do panel/ListView quản lý, còn class row có thể cung cấp `Dispose` riêng để cleanup các callback thuần C#.

## 8. Chọn làm mới: RefreshItem, RefreshItems hay Rebuild?

| Tình huống | API/chiến lược | Giải thích |
| --- | --- | --- |
| Số lượng của record đã bind đổi | Row nhận `record.Changed`; hoặc `RefreshItem(index)` | Chỉ cập nhật dòng liên quan nếu đang hiện |
| Một loạt dữ liệu snapshot đổi giá trị | `RefreshItems()` | Rebind các dòng đang hiện, không cần xây lại toàn bộ |
| Thêm/xóa item trong `itemsSource` | `RefreshItems()` theo tài liệu phiên bản dùng | Cập nhật danh sách và row đang hiện; cần giữ index/selection nhất quán |
| Đổi loại dữ liệu nguồn hoặc cấu trúc template/callback tạo dòng | `Rebuild()` | Pool cần tạo/cấu trúc lại |
| Đổi độ cao theo từng item | Cân nhắc `DynamicHeight` | Layout phức tạp hơn; test khi nội dung dài/thay đổi |
| Đổi `itemsSource` sang list lọc/sort mới | Gán nguồn mới, sau đó refresh nếu cần | Không giữ callback có index nguồn cũ |

`RefreshItem(index)` chỉ tác động khi index tương ứng **đang hiển thị**; record nằm ngoài viewport được bind lại khi cuộn tới. `RefreshItems` thường ít tốn hơn `Rebuild`. Khi thay đổi **loại dữ liệu** hoặc `makeItem/destroyItem`, theo tài liệu Unity nên dùng `Rebuild`. <https://docs.unity3d.com/6000.0/Documentation/Manual/UIE-uxml-element-ListView.html>

### 8.1. FixedHeight và DynamicHeight

| Virtualization | Khi nên dùng | Rủi ro |
| --- | --- | --- |
| `CollectionVirtualizationMethod.FixedHeight` | Dòng inventory có bố cục nhất quán, icon + tên + số lượng | `fixedItemHeight` phải phù hợp độ cao dòng thực |
| `CollectionVirtualizationMethod.DynamicHeight` | Dòng chứa mô tả nhiều dòng, chiều cao phụ thuộc text | Layout/đo chiều cao có thể nặng hơn, cuộn thay đổi khi nội dung mới được đo |

Đối với menu kho đồ nhiều trăm dòng, **FixedHeight** thường đơn giản và dễ tối ưu. Đừng nhét mô tả item dài vào mỗi row; xem tooltip/details panel cho item đang chọn để giữ dòng gọn và tăng khả năng đọc.

### 8.2. Sort và filter: index không phải danh tính

Nếu có 100 item và người chơi lọc “chỉ Consumable”, dữ liệu ở index 5 của danh sách lọc **không còn là** index 5 của kho gốc. Một cách tổ chức là tạo `List<InventoryRecord> visibleItems` làm `itemsSource` sau filter, rồi **vẫn gửi SlotKey** khi người chơi click.

Nếu cần giữ selection sau sort, lưu một **stable SlotKey** trong controller và tìm index mới của nó. `ListView.selectedIndex` chỉ phản ánh vị trí trong danh sách hiện tại; khi danh sách reorder, phải chủ động khôi phục/chỉnh selection theo policy.

## 9. Kết nối với inventory gameplay và quản lý icon

### 9.1. Không biến UI thành hệ thống kho đồ thứ hai

Adapter dữ liệu có thể chuyển từ inventory model sang `InventoryRecord` hoặc snapshot tương đương:

```text
InventoryModel (gameplay)
   ├─ slotId / stable stack key
   ├─ itemDefinitionId
   ├─ quantity
   └─ Changed event
               │
       InventoryMenuAdapter
       lookup name/icon theo catalog
       dữ liệu phù hợp ListView.itemsSource
               │
               ▼
     InventoryListViewPresenter
               │
      UseSlotRequested(slotKey)
               │
               ▼
    Gameplay validates current slot
    (cooldown, ownership, quantity)
```

Khi gameplay sửa số lượng một record đã được bind, UI chỉ cần cập nhật dòng đó. Khi thay đổi cấu trúc kho (xóa slot, sắp xếp, chuyển stack), adapter cập nhật `itemsSource` theo một chính sách ổn định và cho ListView refresh. **Không sửa `Label.text` để dùng làm dữ liệu save hoặc nguyên liệu crafting.**

`ItemId` xác định loại vật phẩm để tra catalog; `SlotKey` xác định **vị trí/stack hiện hành theo hợp đồng của inventory**. Hai stack gỗ cùng ItemId vẫn cần được phân biệt khi chọn và sử dụng. Với game mạng, client gửi yêu cầu có SlotKey/transaction ID và server (nếu authoritative) xác thực lại.

### 9.2. Icon Addressables và vấn đề callback đến muộn

Nếu dòng hiển thị icon bằng `Sprite` có sẵn từ catalog giữ qua session, row chỉ gán `Image.sprite`, không sở hữu handle. Nếu muốn **tải icon theo từng dòng** bằng Addressables:

1. `Bind` tạo một **generation token** hoặc tăng số phiên bản bind của row.
2. Bắt đầu load và lưu `AsyncOperationHandle<Sprite>` do row/scope sở hữu.
3. Khi load xong, chỉ gán icon nếu **row vẫn bind cùng SlotKey và cùng generation**.
4. `Unbind` đánh dấu request không còn cần, gỡ callback và **Release** handle theo workflow Addressables; không để callback của item cũ gán vào item mới.
5. Nếu icon dùng chung nhiều dòng, thường nên dùng **cache cấp catalog/menu** có ref-count/lifetime rõ để tránh load/release liên tục khi người chơi cuộn.

`VisualElement` được tái sử dụng không có nghĩa texture tự giải phóng hay operation Addressables tự bị hủy. **Tài nguyên và dữ liệu có hai vòng đời khác nhau**, phải quản lý cả hai.

### 9.3. Tương tác và khả năng tiếp cận

- Nút “Dùng” có nhãn rõ; với gamepad, kiểm tra focus/tab/submit và UI Toolkit Navigation Input.
- Dùng trạng thái disabled khi quantity = 0; có thể bổ sung tooltip giải thích.
- Không chỉ tô màu item hiếm: thêm nhãn/icon/shape.
- Kiểm tra độ dài tiếng Việt, font fallback, tên dài, safe area, màn hình 16:9/21:9/9:16.
- Nếu row có nút tương tác, **click nút không mặc định giống chọn dòng**. Ví dụ đặt `selectionType = None` và xử lý Button riêng. Với selectionType.Single, một số control con có thể chặn pointer event chọn row; cần test navigation và event propagation.

## 10. Đo hiệu năng và tìm leak listener

### 10.1. Những chỉ số cần tách riêng

| Chỉ số | Cách kiểm tra | Nhận xét |
| --- | --- | --- |
| **Số item dữ liệu** | `itemsSource.Count` | 120, 1.000, 10.000 record không đồng nghĩa số VisualElement tương ứng |
| **Số row được tạo** | Đếm `makeItem` / `destroyItem` khi debug | Phụ thuộc viewport và virtualization, không đòi đúng một số cố định |
| **Số lần bind/unbind** | Đếm callback ở mỗi lần cuộn | Có thể rất lớn dù số row nhỏ; phải giữ thao tác rẻ |
| **Số listener sống** | Instrument record Changed và row callback ở bản debug | Sau unbind, record cũ không được giữ row đang hiển thị item khác |
| **CPU/UI Layout** | Unity Profiler UI Toolkit / CPU Usage theo phiên bản | Tìm layout/style recalculation, garbage allocations |
| **Bộ nhớ texture/icon** | Memory Profiler, Addressables/Event Viewer nếu dùng | Cache icon có thể ảnh hưởng RAM nhiều hơn chính row |
| **Latency thao tác** | Thời gian click → gameplay đổi → UI refresh | Đừng chỉ đo FPS; UI có thể phản hồi chậm do gameplay/network |

Với 1.000 item và viewport đủ chỗ cho 8 dòng, hệ thống có thể chỉ cần **một nhóm nhỏ row vật lý**; **không khẳng định đúng 8 element** vì Unity còn tạo phần tử dự phòng. Thay `ScrollView` gồm 1.000 row bằng `ListView` có thể giảm nhiều công việc layout, nhưng không tự tối ưu texture, business logic hay sort/filter trên toàn dữ liệu.

### 10.2. Quy trình kiểm tra listener leak

1. Mở menu, quan sát item ở đầu danh sách; ghi `SlotKey`.
2. Cuộn xuống 100 item rồi trở về; lặp **20 lần**.
3. Mỗi lần click **một lần** vào “Dùng” ở một row, hệ thống gameplay/controller chỉ nhận **một yêu cầu** cho đúng `SlotKey` hiện tại.
4. Thay đổi quantity của item đang ngoài viewport; nó không được khiến row đang hiển thị item khác đổi text.
5. Disable/Enable `UIDocument` hoặc GameObject của presenter 10 lần; không có callback từ panel cũ.
6. Dùng Profiler xem memory và GC khi cuộn; số listener hoạt động **không tăng mãi** qua các chu kỳ.

Không lấy riêng “GC Alloc = 0” làm tiêu chí UI đã đúng; callback sai có thể không cấp phát nhiều nhưng vẫn gây dùng nhầm vật phẩm. Kiểm tra cả **đúng dữ liệu và hiệu năng**.

## 11. Thực hành: kho đồ MiniRunner với 1.000 dòng

### 11.1. Thiết lập

Tạo scene `InventoryListLab`, UIDocument dùng UXML/USS ở mục 3. Giữ một camera đơn giản hoặc scene UI trống. Dùng dữ liệu demo 120 record trước, sau đó trong `InventoryListViewPresenter.Awake` đổi vòng lặp thành **1.000** để stress test.

1. Chạy scene với 120 dòng và cuộn bằng con lăn chuột; kiểm tra icon mặc định trống không gây ngoại lệ.
2. Nhấn **Thêm dòng demo**: chỉ thêm một `InventoryRecord` mới vào `_items`, sau đó gọi `RefreshItems`; không tạo thêm `VisualElement` tương ứng bằng `root.Add`.
3. Nhấn **Tăng số lượng dòng đầu** khi đang đứng đầu danh sách: row 0 cập nhật quantity qua `Changed`.
4. Cuộn xuống sâu rồi nhấn tăng số lượng dòng đầu; row đang hiển thị ở vị trí khác **không đổi**. Cuộn lên, dòng đầu hiện quantity mới khi được bind lại.
5. Thử tạo hai stack khác nhau có cùng `ItemId = "material.wood"` nhưng khác `SlotKey`. Click “Dùng” trên từng dòng, log phải có hai slot key khác nhau.
6. Tắt/bật InventoryUI nhiều lần; không nhận exception do row đã dispose và không nhận callback trùng.
7. Thay danh sách bằng bản lọc chỉ gồm `material.wood`; khôi phục theo `SlotKey` nếu UX cần giữ lựa chọn, không lưu mỗi selected index.
8. Đổi viewport cao/thấp, tỉ lệ màn hình và font size; nếu chiều cao row không còn đúng 56px, sửa USS/fixedItemHeight tương ứng hoặc chọn `DynamicHeight` khi thật cần.
9. Mở Profiler/Frame Debugger, so thời gian cuộn với một demo `ScrollView` tạo toàn bộ 1.000 row **chỉ trong scene benchmark riêng**. Không tự tạo 1.000 object trong scene production để “đối chiếu”.
10. Nối event `UseSlotRequested` với controller gọi inventory model thật; test khi item bị dùng hết/đổi vị trí trong lúc menu đang hiển thị.

### 11.2. Ma trận kiểm thử

| Ca | Tác vụ | Kết quả đúng |
| --- | --- | --- |
| A | Khởi tạo 120 record | Hiển thị các dòng trong viewport, không tạo cố định 120 row |
| B | Cuộn từ index 0 xuống 100 rồi lên | Dữ liệu cập nhật đúng, không còn icon/name cũ |
| C | Một row được bind sang item khác | `Unbind` hủy subscriber từ record trước |
| D | Thay quantity của item cũ đã offscreen | Row hiện tại không bị callback của item cũ sửa |
| E | Click “Dùng” sau khi cuộn | Nhận đúng **SlotKey của bản ghi hiện tại**, đúng một lần |
| F | Hai stack cùng ItemId | Có thể chọn đúng hai SlotKey khác nhau |
| G | RefreshItem của item không visible | Không cần tạo một row mới; khi cuộn tới data vẫn đúng |
| H | RefreshItems sau thêm/xóa dữ liệu | View hiển thị danh sách mới và không giữ index cũ |
| I | Rebuild sau khi thay template/callback | Row cũ được cleanup, row mới có nút hoạt động |
| J | Disable/Enable UIDocument nhiều lần | Không nhân đôi listener/callback; panel dựng lại đúng |
| K | Gamepad Submit trên nút “Dùng” | Một lệnh cho đúng item, focus không nhảy bất ngờ |
| L | Thay ngôn ngữ và tỉ lệ 9:16 | Không cắt tên/quantity, nút vẫn thao tác được |
| M | Icon load chậm rồi row bị recycle | Callback cũ không gán icon vào item mới |
| N | 1.000 item và cuộn nhanh | CPU/UI memory ổn định tương đối; đo trên thiết bị đích |

### 11.3. Bài tập định lượng

**Bài 1:** Một inventory có **1.000 item**, viewport đủ hiển thị **8 row** và Unity cần thêm **4 row dự phòng** trong tình huống giả định. Có bao nhiêu row vật lý được tạo? Nếu mô hình không dùng virtualization tạo đủ 1.000 row, số row giảm khoảng bao nhiêu lần?

**Bài 2:** Một `Button` bị đăng ký `clicked += () => Use(index)` trong `bindItem` **25 lần** mà không hủy listener. Sau đó người chơi click một lần. Có thể có tối đa bao nhiêu callback được gọi? Thiết kế `InventoryRowElement` của bài giữ bao nhiêu listener `Button.clicked` cho mỗi row sống?

**Bài 3:** Hai stack **Gỗ ×7** và **Gỗ ×13** có cùng `ItemId = material.wood`, nhưng `SlotKey = slot-001` và `slot-002`. Sau sort số lượng giảm dần, dòng đầu màn hình tương ứng stack nào? Vì sao click phải gửi `SlotKey` thay vì dùng `ItemId` hoặc index cũ?

**Bài 4:** `InventoryRecord` của Gỗ được bind với row A; sau cuộn row A bind sang Đá. Nếu không gọi `-= HandleRecordChanged` trên Gỗ, điều gì có thể xảy ra khi gameplay tăng số Gỗ? Nêu **hai vị trí** trong code mẫu giúp bảo vệ lỗi này.

**Bài 5:** Mỗi row giả định cần **320 byte bộ nhớ chỉ để minh họa**, chưa tính VisualElement con, text, layout và icon. Hãy tính `1.000 × 320` byte so với `12 × 320` byte. Vì sao không được gọi kết quả là “VRAM thực của ListView”?

### 11.4. Tự đối chiếu

- Bài 1: **8 + 4 = 12** row trong giả định; `1.000 / 12 ≈ 83,33` lần ít row hơn, **không bảo đảm Unity luôn tạo 12**.
- Bài 2: có thể còn **25 callback** và làm 25 thao tác. Mẫu đăng ký **1 listener clicked/row** trong constructor, hủy khi `Dispose`.
- Bài 3: sau sort giảm dần, **Gỗ ×13** lên trước `Gỗ ×7`. Cần gửi `slot-002` cho stack ×13; ItemId trùng còn index đã đổi.
- Bài 4: row A có thể nhận callback cũ khi Đá đang hiển thị. `InventoryRowElement.Unbind()` hủy subscriber; `Bind()` **gọi Unbind trước** khi gán record mới.
- Bài 5: `320.000 byte` so với `3.840 byte`, chênh `316.160 byte` theo giả định đơn giản. Bộ nhớ thực còn gồm managed/native, internal UI elements, text layout, style, icon texture, GPU resources và GC nên **không thể suy ra VRAM** chỉ từ phép nhân.

## 12. Lỗi thường gặp và checklist trước khi merge

| Biểu hiện | Nguyên nhân phổ biến | Cách sửa |
| --- | --- | --- |
| Click “Dùng” một lần nhưng dùng nhiều item | Callback thêm trong `bindItem` mỗi lần recycle | Đăng ký một lần ở `makeItem`/constructor, cleanup `destroyItem` |
| Click dùng nhầm stack sau khi cuộn | Closure giữ `index` cũ | Đọc `_bound.SlotKey` tại thời điểm click, gameplay revalidate |
| Dòng Đá tự đổi thành Gỗ | Record cũ còn subscriber `Changed` | `Unbind` hủy event cũ, reset UI state |
| Cuộn nhanh thấy icon item trước | Bind không xóa sprite cũ hoặc icon async trả về muộn | Reset icon, generation token và release handle đúng |
| Dòng bỗng mất nút sau cuộn | Xóa cấu trúc UI trong `unbindItem` | Chỉ Unbind data; cleanup element ở `destroyItem` |
| Mở menu nhiều lần làm tăng callback | Không cleanup `OnDisable` hoặc đăng ký event lặp | Ghép subscribe/unsubscribe theo scope và Dispose idempotent |
| UI không cập nhật sau thay quantity | Dữ liệu thay đổi không phát event/không Refresh | Model event + RenderCurrent hoặc `RefreshItem` |
| Scroll bị cắt/chừa khoảng | `fixedItemHeight` khác chiều cao USS | Đồng bộ chiều cao hoặc chọn DynamicHeight |
| Thêm item không hiện | `itemsSource` và view không được refresh | `RefreshItems`/gán lại source theo lifecycle |
| Rebuild liên tục gây giật | Dùng `Rebuild` cho mọi thay đổi nhỏ | Dùng `RefreshItem/RefreshItems` và profile |
| Item khác nhau bị xem là cùng một stack | Chỉ dùng ItemId để phân biệt | Dùng SlotKey/stack instance key riêng |
| Nút hoạt động bằng chuột nhưng không bằng gamepad | Focus/navigation/input module chưa cấu hình | Test Submit/Cancel, focus và nút con trong row |
| Các icon làm RAM tăng dù số row ít | Cache/Addressables handles không có owner rõ | Tách lifetime icon, quản lý lease, profile bộ nhớ |
| Tên item dài bị cắt trên mobile | FixedHeight quá thấp, USS không responsive | Truncate/tooltip hợp lý, thử layout và DynamicHeight khi cần |

**Checklist tối thiểu:** (1) `itemsSource` rõ owner; (2) `makeItem` tạo một cấu trúc dòng gọn; (3) `bindItem` luôn đổi mọi field; (4) `unbindItem` xóa subscriber/data cũ; (5) `destroyItem` dọn listener cấp element; (6) click gửi **stable key hiện tại**; (7) dữ liệu đổi → refresh đúng phạm vi; (8) kiểm tra scroll nhanh, reopen panel và profiler.

## 13. Kết luận và tài liệu Unity chính thức

**Danh sách ảo hóa hiệu quả vì View được tái sử dụng; nó chỉ đúng khi mọi liên kết tới dữ liệu cũ được tháo ra trước khi bind dữ liệu mới.** Cần phân biệt ba loại sở hữu: **gameplay model sở hữu item**, **ListView sở hữu phần tử giao diện**, còn **presenter sở hữu callback để nối view với hành động**.

Trong runtime Unity, một pattern an toàn là:

1. `makeItem`: tạo row, đăng ký callback UI **một lần**.
2. `bindItem`: bind record mới, subscribe dữ liệu mới; không capture index trong listener dùng lâu dài.
3. `unbindItem`: unsubscribe dữ liệu cũ, xóa trạng thái hiển thị.
4. `destroyItem`: dispose event/listener riêng của row.
5. Khi data đổi, dùng `RefreshItem/RefreshItems`; chỉ `Rebuild` khi cần tạo lại cấu trúc view.
6. Với dữ liệu nhiều hoặc icon tải async, kiểm thử **stale callback** và thời điểm release, không chỉ nhìn FPS.

### Tài liệu Unity chính thức

- [Unity 6 — ListView Scripting API: virtualization và lifecycle](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/UIElements.ListView.html)
- [Unity 6 — ListView Manual: tạo, refresh, Fixed/Dynamic Height](https://docs.unity3d.com/6000.0/Documentation/Manual/UIE-uxml-element-ListView.html)
- [Unity 6 — ListView.makeItem](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/UIElements.ListView-makeItem.html)
- [Unity 6 — ListView.bindItem](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/UIElements.ListView-bindItem.html)
- [Unity 6 — ListView.unbindItem](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/UIElements.ListView-unbindItem.html)
- [Unity 6 — ListView.destroyItem](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/UIElements.ListView-destroyItem.html)
- [Unity 6 — BaseVerticalCollectionView.RefreshItems](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/UIElements.BaseVerticalCollectionView.RefreshItems.html)
- [Unity 6 — BaseVerticalCollectionView.Rebuild](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/UIElements.BaseVerticalCollectionView.Rebuild.html)
- [Unity 6 — UI Toolkit runtime UI](https://docs.unity3d.com/6000.0/Documentation/Manual/UIE-get-started-with-runtime-ui.html)
