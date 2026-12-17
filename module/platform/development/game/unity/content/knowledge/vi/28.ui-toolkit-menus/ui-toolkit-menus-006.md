# So sánh chi phí cập nhật cùng một danh sách vật phẩm bằng UI Toolkit và uGUI trên thiết bị đích

## 1. Bài toán và mục tiêu phép so sánh

Trong một game Unity có 1.000 vật phẩm, menu inventory cần hiển thị biểu tượng, tên và số lượng từng món. Khi nhặt đồ, số lượng thay đổi; khi kéo danh sách, các hàng liên tục xuất hiện hoặc biến mất khỏi vùng nhìn thấy. Một phiên bản được làm bằng **UI Toolkit** với `ListView`, phiên bản khác bằng **uGUI** với `Canvas`, `ScrollRect` và Prefab hàng. Cả hai đều có thể cho giao diện đúng, nhưng **chi phí cập nhật** phụ thuộc mạnh vào cách xây danh sách, không chỉ phụ thuộc tên công nghệ.

Nếu so một `ListView` có **virtualization** với uGUI tạo ngay 1.000 GameObject, kết quả có thể thiên lệch về UI Toolkit vì ta đang so **hai thuật toán quản lý hàng khác nhau**. Ngược lại, nếu đặt từng hàng UI Toolkit vào `ScrollView` và tái sử dụng hàng ở uGUI, có thể lại thiên lệch theo hướng khác.

Bài thuộc chương **Menu với UI Toolkit** của module `GAME_UNITY`, kết nối UI với Prefab, GameObject, C# và `MonoBehaviour`, quản lý asset và **đo CPU, GPU, bộ nhớ trên thiết bị đích**. Kết quả mong muốn không phải tuyên bố “UI Toolkit luôn nhanh hơn” hay “uGUI luôn nhẹ hơn”, mà là biết thiết kế một phép đo công bằng, lặp lại được và giải thích rõ nút thắt.

Sau bài học, bạn có thể:

1. Phân biệt chi phí **tạo danh sách**, **bind dữ liệu**, **thay một hàng**, **cuộn**, **layout/repaint** và **dọn UI**.
2. Tạo một `ListView` UI Toolkit dùng virtualized rows và một danh sách `ScrollRect` uGUI dùng pool hàng có cùng dữ liệu.
3. Chạy khối lượng cập nhật xác định bằng seed, đo chi phí trên **Player build** thay vì chỉ Editor.
4. Đọc CPU Profiler, GC allocation, GPU frame time, Canvas rebuild và các marker UI Toolkit phù hợp phiên bản.
5. Chỉ ra trade-off giữa khả năng bảo trì, batching, bộ nhớ thường trú, độ trễ tương tác và năng lực phần cứng.

## 2. Khác nhau ở kiến trúc render và cập nhật

| Khía cạnh | UI Toolkit runtime | uGUI |
| --- | --- | --- |
| Cấu trúc | Cây `VisualElement`, UXML/USS/C# và `UIDocument`/`PanelSettings` | GameObject/`RectTransform`, `Canvas`, `Graphic` và Prefab |
| Danh sách dài | `ListView` hỗ trợ tạo và tái dùng phần tử theo vùng nhìn thấy | `ScrollRect` tự nó **không** tự virtualize: cần pool/recycler hoặc thư viện phù hợp |
| Binding | `itemsSource` cùng `makeItem`/`bindItem`; refresh theo mức API hỗ trợ | Script cập nhật TextMeshPro, Image, trạng thái hàng theo data model |
| Layout | Hệ layout/style của UI Toolkit, có thể đánh dấu dirty và tính lại | RectTransform/LayoutGroup/Canvas rebuild khi cấu trúc hoặc Graphic thay đổi |
| Drawing | Panel UI Toolkit, các batch/mesh/tài nguyên do panel quản lý | Canvas batching, draw calls, material/texture atlas |
| Input | Pointer/keyboard/navigation qua hệ sự kiện UI Toolkit và cấu hình runtime tương ứng | `EventSystem`, Input Module, `GraphicRaycaster`, Selectable |
| Đo hiệu năng | CPU/GPU Profiler, UI Toolkit profiling/markers tùy Unity version | CPU/GPU Profiler, Canvas/Graphic rebuild, Frame Debugger |
| Đối tượng trong Scene | `UIDocument` là Component; các row không nhất thiết là GameObject | Mỗi hàng prefab thường gồm vài GameObject/Component |

**Không đồng nhất số VisualElement với số GameObject.** Chúng có vòng đời, bộ nhớ và cơ chế dựng hình khác nhau; một hàng uGUI còn chứa `Image`, `TMP_Text`, LayoutElement và các đối tượng con. Chỉ so **số hàng đang được tạo và chi phí thực tế**, không lấy số Component làm kết luận cuối.

```mermaid
flowchart TD
    Data[1.000 InventoryItem - cùng dữ liệu] --> Actions[Kịch bản cập nhật giống nhau]
    Actions --> UITK[UI Toolkit ListView - virtualized]
    Actions --> UGUI[uGUI ScrollRect - pooled rows]
    UITK --> TKCost[Bind + Layout + Repaint + Render]
    UGUI --> GUCost[Bind + Canvas Rebuild + Render]
    TKCost --> Profiler[Player Profiler / GPU / Memory / Input latency]
    GUCost --> Profiler
    Profiler --> Decision[So sánh theo kịch bản và thiết bị]
```

### So sánh ba phương án, không chỉ hai nhãn công nghệ

Nên đo **ba cấu hình**:

- **A — UI Toolkit `ListView` virtualized:** chỉ tạo lượng row gần số đang hiển thị.
- **B — uGUI `ScrollRect` cơ bản:** instantiate đủ 1.000 hàng với `VerticalLayoutGroup`/`ContentSizeFitter` nếu dự án đang dùng cách đó. Đây là **baseline hiện trạng**, không phải đối thủ tối ưu ngang bằng.
- **C — uGUI `ScrollRect` virtualized:** pool số hàng nhìn thấy và tái bind khi cuộn, hạn chế LayoutGroup tự động cho content dài.

So A–B để biết lợi ích chuyển khỏi kiến trúc uGUI hiện tại. So **A–C** để đánh giá hai framework khi cùng áp dụng chiến lược **virtualization**. Nếu B chậm, chưa đủ bằng chứng rằng mọi implementation uGUI đều chậm.

## 3. Chuẩn hóa dữ liệu, hình ảnh và hành vi

### Dữ liệu dùng chung

Mỗi phần tử có `Id`, `Name`, `Quantity` và một `Sprite` icon. Hai UI phải nhận **cùng danh sách đầu vào**, cùng thứ tự, cùng giá trị, cùng quy tắc format, cùng kích thước/độ phân giải hình.

Tạo lớp dữ liệu C# thường (không phải `MonoBehaviour`), ví dụ `InventoryItem.cs`:

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class InventoryItem
{
    public int Id;
    public string Name;
    public int Quantity;
    public Sprite Icon;
}

public static class InventorySampleData
{
    public static List<InventoryItem> Create(
        int count, Sprite sharedIcon)
    {
        var result = new List<InventoryItem>(count);
        for (int i = 0; i < count; i++)
        {
            result.Add(new InventoryItem
            {
                Id = i,
                Name = $"Vật phẩm {i:D4}",
                Quantity = i % 5,
                Icon = sharedIcon
            });
        }
        return result;
    }
}
```

Với phép đo cơ sở, tất cả icon có thể dùng chung **một Sprite** để loại biến về số texture và thời gian tải icon. Sau đó mới thử kịch bản thực tế với nhiều icon trong Sprite Atlas. **Không tạo lại `Name` hoặc Sprite trong từng lần bind**; tạo dữ liệu một lần, chỉ thay `Quantity` để cô lập chi phí cập nhật UI.

### Quy cách hình ảnh nên gần nhau

| Yếu tố | Thiết lập so sánh gợi ý |
| --- | --- |
| Số dữ liệu | 100 / 1.000 / 5.000 mục |
| Kích thước hàng | Cao 56 UI units, một icon 36 × 36, tên và số lượng |
| Vùng nhìn thấy | Cao khoảng 560 units, xấp xỉ 10 hàng |
| Bề mặt | Panel 480 × 650, cùng alpha/độ tương phản và màu nền |
| Font | Font và cỡ hiển thị tương đương, kiểm tra glyph tiếng Việt |
| Tương tác | Cuộn lên/xuống, có thể chọn hàng, số lượng thay đổi |
| Dữ liệu test | Cùng seed và cùng dãy chỉ số được cập nhật |

**Giới hạn công bằng:** uGUI thường dùng `TextMeshProUGUI` (SDF font), còn UI Toolkit `Label` dùng text renderer/font asset riêng theo phiên bản. Dù cỡ chữ giống nhau, kết cấu atlas và chi phí tạo glyph có thể khác. Cần **ghi chênh lệch đó như một biến**, làm nóng glyph trước khi đo cập nhật ổn định và không kết luận framework chậm chỉ vì một font bị tạo atlas lúc chạy.

## 4. Tạo `ListView` UI Toolkit có virtualization

Trong Scene thử, tạo `UIDocument` gắn với `PanelSettings` runtime. Tạo UXML chứa một `ListView` có **Name = `InventoryList`** nằm trong một container có chiều cao xác định. Dùng USS đặt bề rộng/cao, margin, màu, font; tránh thêm animation hoặc transition ở phép đo cơ sở.

**Điều kiện quan trọng:** `ListView` muốn virtualize hiệu quả cần chiều cao vùng nhìn thấy rõ ràng. Chế độ **FixedHeight** phù hợp khi mọi row cao 56 units; chế độ chiều cao động có chi phí đo và bố trí khác. Trong những phiên bản Unity hỗ trợ, thiết lập `fixedItemHeight` và `virtualizationMethod = FixedHeight` để kết quả dễ so.

### `InventoryToolkitList.cs`

Đặt script trên GameObject có `UIDocument`. Hàng được tạo bằng C# để ví dụ chạy mà không phụ thuộc một file UXML row template riêng:

```csharp
using System.Collections.Generic;
using Unity.Profiling;
using UnityEngine;
using UnityEngine.UIElements;

[RequireComponent(typeof(UIDocument))]
public sealed class InventoryToolkitList : MonoBehaviour
{
    private const float RowHeight = 56f;
    private static readonly ProfilerMarker BindMarker =
        new ProfilerMarker("Inventory.UITK.Bind");

    private UIDocument document;
    private ListView listView;
    private List<InventoryItem> items;

    private sealed class InventoryRowElement : VisualElement
    {
        public readonly Image Icon;
        public readonly Label Title;
        public readonly Label Quantity;

        public InventoryRowElement()
        {
            style.height = RowHeight;
            style.flexDirection = FlexDirection.Row;
            style.alignItems = Align.Center;

            Icon = new Image();
            Icon.style.width = 36;
            Icon.style.height = 36;
            Icon.scaleMode = ScaleMode.ScaleToFit;

            Title = new Label();
            Title.style.flexGrow = 1;
            Title.style.marginLeft = 8;
            Title.style.whiteSpace = WhiteSpace.NoWrap;

            Quantity = new Label();
            Quantity.style.width = 64;
            Quantity.style.unityTextAlign = TextAnchor.MiddleRight;

            Add(Icon);
            Add(Title);
            Add(Quantity);
        }
    }

    private void Awake()
    {
        document = GetComponent<UIDocument>();
    }

    private void OnEnable()
    {
        listView = document.rootVisualElement
            .Q<ListView>("InventoryList");

        if (listView == null)
        {
            Debug.LogError("Không thấy ListView InventoryList.", this);
            return;
        }

        listView.fixedItemHeight = RowHeight;
        listView.virtualizationMethod =
            CollectionVirtualizationMethod.FixedHeight;
        listView.selectionType = SelectionType.None;
        listView.makeItem = () => new InventoryRowElement();
        listView.bindItem = BindRow;

        if (items != null) listView.itemsSource = items;
    }

    public void SetItems(List<InventoryItem> data)
    {
        items = data;
        if (listView == null) return;
        listView.itemsSource = items;
        listView.Rebuild(); // Khi thay toàn bộ tập dữ liệu.
    }

    private void BindRow(VisualElement element, int index)
    {
        using (BindMarker.Auto())
        {
            var row = (InventoryRowElement)element;
            InventoryItem item = items[index];
            row.Icon.sprite = item.Icon;
            row.Title.text = item.Name;
            row.Quantity.text = item.Quantity.ToString();
        }
    }

    public void RefreshIndex(int index)
    {
        if (items == null || listView == null ||
            index < 0 || index >= items.Count) return;

        // Chỉ một record đổi; tránh Rebuild cả ListView.
        listView.RefreshItem(index);
    }

    private void OnDisable()
    {
        if (listView == null) return;
        listView.itemsSource = null;
        listView.makeItem = null;
        listView.bindItem = null;
        listView = null;
    }
}
```

**Điểm cần hiểu:**

- `makeItem` tạo **cấu trúc của một hàng**. `bindItem` cấp dữ liệu theo index khi hàng được dùng/tái dùng; không giữ `index` hoặc một `InventoryItem` cố định trong event callback của row vì index có thể đổi sau khi cuộn/lọc/sắp xếp.
- `RefreshItem(index)` là yêu cầu cập nhật một item theo API của các phiên bản hỗ trợ. Các phiên bản cũ hơn có thể chỉ cung cấp `RefreshItems()` hoặc cách làm mới khác; nếu đổi sang refresh toàn bộ, **phải ghi đó là kịch bản khác**, vì chi phí không tương đương.
- `Rebuild()` làm mới cấu trúc danh sách, phù hợp khi thay toàn bộ datasource hoặc cấu hình. Không gọi nó cho mỗi thay đổi số lượng.
- UI Toolkit có thể trì hoãn một phần layout/repaint tới giai đoạn xử lý panel. **Thời gian thực thi `RefreshItem()` trong C# không đo toàn bộ chi phí hiển thị lên màn hình**.
- Nếu cần chọn hàng, thêm callback và quản lý đăng ký/hủy callback; ví dụ này tắt selection để cô lập chi phí vẽ/binding.

## 5. uGUI: từ danh sách 1.000 Prefab tới pool hàng hiển thị

### Baseline uGUI chưa tối ưu

Cấu hình quen thuộc: `Canvas → ScrollRect → Viewport → Content`, thêm `VerticalLayoutGroup` + `ContentSizeFitter` và instantiate 1.000 `InventoryRow.prefab` làm con của Content. Cách này rất dễ dựng menu nhưng giữ một lượng lớn `RectTransform`, `Image` và `TMP_Text` đang tồn tại; update, layout rebuild và Canvas batching có thể tốn nhiều chi phí.

Đây vẫn là **cấu hình đúng chức năng**, chỉ không phải đối chứng tối ưu. Đo nó để biết “chi phí của implementation hiện tại”, rồi mới so các phiên bản đã virtualize.

### Phiên bản uGUI có virtualization thủ công

Tạo Canvas có `ScrollRect`, `Viewport` với mask thích hợp, `Content` là `RectTransform` có **anchor top và pivot Y = 1**; không đặt `VerticalLayoutGroup` hoặc `ContentSizeFitter` lên Content trong biến thể pool. Prefab hàng cần:

- Root `RectTransform` có chiều cao chuẩn 56.
- `Image` icon, hai `TMP_Text` cho tên và số lượng; cùng kích cỡ/diện tích tương tự UI Toolkit.
- Component `InventoryRowUGUI` giữ sẵn reference, thay vì tìm con bằng `GetComponentInChildren` mỗi bind.

#### `InventoryRowUGUI.cs`

```csharp
using TMPro;
using Unity.Profiling;
using UnityEngine;
using UnityEngine.UI;

public sealed class InventoryRowUGUI : MonoBehaviour
{
    private static readonly ProfilerMarker BindMarker =
        new ProfilerMarker("Inventory.UGUI.Bind");

    [SerializeField] private Image icon;
    [SerializeField] private TMP_Text title;
    [SerializeField] private TMP_Text quantity;

    public void Bind(InventoryItem item)
    {
        using (BindMarker.Auto())
        {
            icon.sprite = item.Icon;
            icon.enabled = item.Icon != null;
            title.text = item.Name;
            quantity.text = item.Quantity.ToString();
        }
    }
}
```

#### `InventoryUGUIPooledList.cs`

Script dưới quản lý **số row xấp xỉ vùng viewport**, thay đổi vị trí theo `Content.anchoredPosition.y`. Đây là mẫu cho **chiều cao hàng cố định, cuộn dọc và không có layout group can thiệp**.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public sealed class InventoryUGUIPooledList : MonoBehaviour
{
    [SerializeField] private ScrollRect scrollRect;
    [SerializeField] private RectTransform content;
    [SerializeField] private InventoryRowUGUI rowPrefab;
    [SerializeField, Min(1f)] private float rowHeight = 56f;

    private readonly List<InventoryRowUGUI> pool =
        new List<InventoryRowUGUI>();
    private List<InventoryItem> items;
    private int firstVisible = -1;

    private void OnEnable()
    {
        if (scrollRect != null)
            scrollRect.onValueChanged.AddListener(OnScroll);
    }

    private void OnDisable()
    {
        if (scrollRect != null)
            scrollRect.onValueChanged.RemoveListener(OnScroll);
    }

    public void SetItems(List<InventoryItem> data)
    {
        if (scrollRect == null || scrollRect.viewport == null ||
            content == null || rowPrefab == null) return;

        items = data;
        // Chỉ dùng ở lúc khởi tạo; ghi nhận chi phí này riêng.
        Canvas.ForceUpdateCanvases();

        content.sizeDelta = new Vector2(
            content.sizeDelta.x, items.Count * rowHeight);

        int visibleCount = Mathf.CeilToInt(
            scrollRect.viewport.rect.height / rowHeight) + 2;
        visibleCount = Mathf.Clamp(
            visibleCount, 1, Mathf.Max(1, items.Count));

        while (pool.Count < visibleCount)
        {
            InventoryRowUGUI row = Instantiate(rowPrefab, content);
            RectTransform rect =
                (RectTransform)row.transform;
            rect.anchorMin = new Vector2(0f, 1f);
            rect.anchorMax = new Vector2(1f, 1f);
            rect.pivot = new Vector2(0.5f, 1f);
            rect.sizeDelta = new Vector2(0f, rowHeight);
            row.gameObject.SetActive(false);
            pool.Add(row);
        }

        scrollRect.verticalNormalizedPosition = 1f;
        firstVisible = -1;
        UpdateVisibleRows();
    }

    private void OnScroll(Vector2 _)
    {
        UpdateVisibleRows();
    }

    private void UpdateVisibleRows()
    {
        if (items == null || pool.Count == 0) return;

        int first = Mathf.FloorToInt(
            Mathf.Max(0f, content.anchoredPosition.y) / rowHeight);
        first = Mathf.Clamp(
            first, 0, Mathf.Max(0, items.Count - pool.Count));

        if (first == firstVisible) return;
        firstVisible = first;

        for (int i = 0; i < pool.Count; i++)
        {
            int dataIndex = first + i;
            InventoryRowUGUI row = pool[i];
            bool valid = dataIndex < items.Count;
            row.gameObject.SetActive(valid);
            if (!valid) continue;

            RectTransform rect = (RectTransform)row.transform;
            rect.anchoredPosition =
                new Vector2(0f, -dataIndex * rowHeight);
            row.Bind(items[dataIndex]);
        }
    }

    public void RefreshIndex(int index)
    {
        if (items == null || firstVisible < 0) return;
        int offset = index - firstVisible;
        if (offset < 0 || offset >= pool.Count) return;

        pool[offset].Bind(items[index]);
    }
}
```

**Vì sao đây là một biến thể “cùng cấp”?** Cả `ListView` và `ScrollRect` trên chỉ giữ **xấp xỉ 10–12 hàng** khi có 1.000 vật phẩm; thay đổi dữ liệu ngoài màn hình không phải tạo/đổi 1.000 GameObject hoặc 1.000 VisualElement. Khi cuộn, chúng **tái bind** nội dung của các hàng được dùng lại.

**Giới hạn:** đây là mã mẫu để học và benchmark, không phải recycler tổng quát. Nó giả định chiều cao row luôn cố định, root Content có anchor/pivot phía trên, không có layout group, ScrollRect không thêm offset/margin không xét đến. Nếu có ô lọc, nhóm/cột, chiều cao động, reordering, scroll elasticity hoặc thay đổi viewport, cần mở rộng logic và kiểm thử. `SetItems()` ở ví dụ không chủ động shrink/destroy pool khi dữ liệu giảm mạnh; một màn hình thay đổi nhiều loại dataset cần chính sách resize/cleanup riêng.

### Chi phí ẩn trong hai cách bind

Ở cả hai mẫu, mỗi lần bind có thể tạo string ngắn từ `Quantity.ToString()`, gán texture và text; điều này là **khối lượng công việc giống nhau về mục tiêu**, nhưng hai framework có cơ chế text mesh/atlas khác nhau. Trong thử nghiệm đầu, dùng giá trị số có độ dài tương đối ổn định (ví dụ 0–99), vì thay số từ 9 sang 10 có thể ảnh hưởng layout và độ rộng. Sau đó mới thử tên vật phẩm dài, chuyển ngôn ngữ và icon khác atlas.

## 6. Tạo chuỗi thao tác cập nhật tái lập

Nếu một người thử UI Toolkit bằng thao tác lướt nhẹ, rồi thử uGUI bằng cuộn liên tục 60 giây, phép so sánh không hợp lệ. Cần cùng **thứ tự index cập nhật**, cùng tần suất, cùng số lượng và trạng thái cuộn.

### `InventoryUpdateScenario.cs`

Ví dụ này chạy **một backend ở một lượt**, dùng seed cố định, 1.000 mục, 10 thay đổi mỗi tick và 300 tick. Nó chỉ là **bộ tạo workload**; đo chi phí frame bằng Profiler riêng.

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class InventoryUpdateScenario : MonoBehaviour
{
    public enum Backend { Toolkit, UGUI }

    [SerializeField] private Backend backend;
    [SerializeField] private InventoryToolkitList toolkitView;
    [SerializeField] private InventoryUGUIPooledList uguiView;
    [SerializeField] private Sprite sharedIcon;
    [SerializeField, Min(1)] private int itemCount = 1000;
    [SerializeField, Min(1)] private int changesPerTick = 10;
    [SerializeField, Min(0.02f)] private float tickInterval = 0.1f;
    [SerializeField, Min(1)] private int totalTicks = 300;
    [SerializeField] private bool updateTopTwelveOnly;

    private List<InventoryItem> data;
    private System.Random random;
    private float nextTick;
    private int completedTicks;
    private double startTime;

    private void Start()
    {
        data = InventorySampleData.Create(itemCount, sharedIcon);
        random = new System.Random(1042);

        if (backend == Backend.Toolkit)
            toolkitView.SetItems(data);
        else
            uguiView.SetItems(data);

        nextTick = Time.unscaledTime + tickInterval;
        startTime = Time.realtimeSinceStartupAsDouble;
    }

    private void Update()
    {
        if (data == null || completedTicks >= totalTicks ||
            Time.unscaledTime < nextTick) return;

        // Tối đa một tick/frame: ghi số tick đã thực hiện.
        nextTick += tickInterval;
        if (nextTick < Time.unscaledTime)
            nextTick = Time.unscaledTime + tickInterval;

        int range = updateTopTwelveOnly
            ? Mathf.Min(12, data.Count) : data.Count;
        for (int i = 0; i < changesPerTick; i++)
        {
            int index = random.Next(range);
            data[index].Quantity++;

            if (backend == Backend.Toolkit)
                toolkitView.RefreshIndex(index);
            else
                uguiView.RefreshIndex(index);
        }

        completedTicks++;
        if (completedTicks == totalTicks)
        {
            double seconds =
                Time.realtimeSinceStartupAsDouble - startTime;
            Debug.Log(
                $"Benchmark {backend}: {completedTicks} ticks, " +
                $"{completedTicks * changesPerTick} updates, " +
                $"{seconds:F2} s elapsed");
        }
    }
}
```

**Cách vận hành công bằng:** mỗi lượt chỉ có **một UI backend đang hiển thị**. Dùng hai Scene test gần như giống nhau hoặc bật/tắt hoàn toàn hệ UI còn lại trước khi đo. Đảm bảo `InventoryUpdateScenario` chạy sau khi view đã khởi tạo; điền reference `UIDocument`/`ListView` hoặc `ScrollRect`/prefab chính xác.

Hai lựa chọn `updateTopTwelveOnly` tạo **hai tình huống khác nhau**:

- **False – thay dữ liệu rải đều:** phần lớn thay đổi xảy ra ở các hàng ngoài vùng nhìn thấy, hữu ích để đo chi phí thông báo thay đổi trên danh sách lớn.
- **True – thay các hàng đầu:** khi đang cuộn ở đầu danh sách và viewport thấy khoảng 12 hàng, nhiều thay đổi tác động đến nội dung **đang vẽ**, nên có nhiều bind/layout/text update hơn.

Không được cộng dồn số liệu của hai tình huống rồi báo một “chi phí trung bình” chung. Nếu viewport chỉ nhìn 10 hàng, chế độ top 12 vẫn có vài update ngoài vùng nhìn; ghi rõ số hàng nhìn thấy thực.

**Giới hạn của driver:** vì mỗi frame làm nhiều nhất một tick, khi thiết bị chậm nó có thể thực hiện ít hơn tần suất kỳ vọng theo giây; số tick cuối cùng vẫn bằng `totalTicks` nhưng thời gian thực hiện khác. Báo cả **số thao tác đã hoàn tất, thời gian, FPS/frame time** để không nhận xét sai rằng thiết bị chậm “nhẹ hơn” chỉ vì phát ít cập nhật hơn mỗi giây.

## 7. Sáu phép đo cần tách riêng

| Phép đo | Bắt đầu và kết thúc | Ý nghĩa |
| --- | --- | --- |
| **Tạo menu lần đầu** | Bật menu → hàng nhìn thấy và UI tương tác được | Bao gồm dựng Visual Tree hoặc Prefab, layout, atlas/glyph đầu tiên. |
| **Thay một item đang thấy** | Model đổi quantity → UI trình bày số mới trong frame | Xem bind và phần xử lý panel/Canvas tiếp theo, không chỉ thời gian gọi API. |
| **Thay item ngoài màn hình** | Model đổi item offscreen → hệ thống nhận thay đổi | Kiểm tra framework có làm việc thừa không cần thiết. |
| **Cuộn danh sách** | Bắt đầu cuộn → kết thúc cùng hành trình | Đo số hàng tái bind, layout, scroll hitch và latency. |
| **Thay toàn bộ dataset** | Chọn túi đồ khác/sắp xếp/filter → UI phản ánh tập mới | Có thể cần rebuild/rebind lớn; khác cập nhật một item. |
| **Đóng/mở và dọn Scene** | Đóng menu, unload Scene, tạo lại UI | Đo memory retention, delegate/listener, số object còn sống. |

Nên kiểm tra thêm **click/select response** nếu menu cần tương tác. Một hệ thống cuộn mượt nhưng click vào item sai vì row pool giữ index cũ là **không đạt chức năng**, dù CPU thấp.

### Những metric cần ghi trong báo cáo

- **CPU main-thread frame time** và các sample liên quan UI Toolkit/uGUI; xem cả `Scripts`, layout, batch generation/repaint.
- **GPU frame time**, overdraw, draw calls, SetPass/batch break ở kích thước menu thực tế.
- **GC Alloc per frame** và số lần collection; phân biệt string formatting với allocation của layout/visual tree/Prefab.
- **Managed/native memory** trước menu, khi mở, lúc scroll, sau khi đóng, và sau nhiều lần mở/đóng.
- **Frame pacing**: P50, P95/P99 và khung hình xấu nhất ở cảnh có tải đủ lớn, không chỉ FPS trung bình.
- **Workload thực hiện**: số item, số hàng visible, tick, update/giây, lần bind, số lần tạo object và độ dài chuỗi.

**Không lấy số `Stopwatch` quanh `RefreshIndex()` làm toàn bộ UI update time.** Những hệ thống UI thường trì hoãn layout, tạo mesh và render tới giai đoạn khác của Player Loop. Đo cả frame bằng Profiler; marker `Inventory.UITK.Bind` và `Inventory.UGUI.Bind` trong mã giúp xem riêng **một phần binding C#**.

## 8. Đo trên thiết bị đích với công cụ phù hợp

### 8.1. Thiết lập build

Chọn thiết bị đại diện: ít nhất một **Android/iOS cấu hình thấp** (nếu game nhắm mobile), một thiết bị trung bình và PC nếu có bản desktop. Ghi Unity version, UI Toolkit/uGUI/TextMeshPro version nếu có, URP/Built-in pipeline, graphics API, resolution/render scale, OS, RAM, mức nhiệt, chế độ năng lượng và build type.

Làm hai loại build:

1. **Development Build, Profiler kết nối Player:** dùng để tìm hotspot CPU/GC/Rendering và phân tích timeline.
2. **Build tương đương phát hành:** dùng để xác nhận frame time, input responsiveness, peak memory và hiện tượng giật. Profiler/Deep Profiling và log dày có thể làm lệch kết quả.

Không bật **Deep Profiling** khi chỉ cần so tổng frame time cho nhiều lượt benchmark; overhead có thể lớn, nên bật có chủ đích khi điều tra chi tiết.

### 8.2. Profiler và snapshot

| Công cụ | Dữ liệu hữu ích | Giới hạn |
| --- | --- | --- |
| **Unity Profiler CPU Usage/Timeline** | Script, UI layout/rebuild, bind markers, GC, main thread | Tên sample UI thay đổi theo phiên bản; không có một marker cố định cho mọi Unity. |
| **Rendering/Frame Debugger** | Draw calls, batches, material/atlas, thứ tự vẽ | Một draw call không tương đương số pixel overdraw; Frame Debugger dùng cho điều tra. |
| **GPU Profiler/công cụ GPU thiết bị** | Frame GPU, fill rate, texture/upload | Không phải thiết bị/API nào cũng hỗ trợ đầy đủ bộ đếm. |
| **Memory Profiler snapshot** | Visual tree/Unity objects, native/managed heap, texture/font references | Snapshot có overhead; không dùng thời gian chụp làm thời gian mở menu. |
| **Android Studio / Xcode Instruments** | Process footprint, allocation, CPU/GPU theo OS | Số liệu bộ nhớ tiến trình và Unity reserved/allocated không cùng định nghĩa. |

Đo ở ít nhất bốn mốc: **menu đóng (baseline)**, **menu mở/ổn định**, **đang cuộn/cập nhật**, **đã đóng và giải phóng theo thiết kế**. Chụp sau 10–20 vòng mở/đóng để xem memory có tăng vô hạn hay dừng ở mức cache/pool ổn định.

### 8.3. Hiệu ứng của tải nhiệt và build lần đầu

Lượt đầu có thể gồm tạo font atlas, shader warm-up, texture upload, khởi tạo panel/canvas và dữ liệu quản lý. Tách **cold opening** khỏi **warm opening**. Trên mobile, nhiệt độ tăng sau vài phút có thể giảm xung CPU/GPU, nên đảo thứ tự A/C giữa các lần thử và để thiết bị về điều kiện đo tương đương; không luôn thử UI Toolkit trước rồi uGUI sau khi máy đã nóng.

Với số liệu thời gian, lặp nhiều lần, báo **median/P95** kèm số mẫu. P95 từ 3 lượt đo ít có ý nghĩa thống kê; với bài thử dài, lấy phân phối **frame times** từ hàng trăm frame thay vì suy đoán từ một lần bấm.

## 9. Ma trận benchmark: phải có đúng hành vi và cùng tải

| Ca | Dữ liệu / thao tác | Cần ghi |
| --- | --- | --- |
| **A** | Mở inventory 100 mục cold, cùng icon/font | Time-to-interactive, object count, initial allocations. |
| **B** | Mở 1.000 mục cold | Thời gian khởi tạo, peak memory, row thực sự được tạo. |
| **C** | Mở 5.000 mục cold | Scaling theo size dataset, số row pooled/virtualized, peak. |
| **D** | 1.000 mục, 10 quantity update/tick rải đều | Chi phí offscreen update, frame time và số bind. |
| **E** | 1.000 mục, 10 update/tick trên 12 hàng đầu | Bind + text/layout/repaint của các row nhìn thấy. |
| **F** | Cuộn từ đầu xuống cuối trong 10 giây bằng cùng hành trình | Jank, số lần rebind, FPS, input latency. |
| **G** | Đổi 1.000 tên hoặc filter/sort toàn bộ | Chi phí refresh/rebuild, layout, GC và correctness. |
| **H** | Icon từ một atlas → icon nhiều atlas | Draw calls, texture memory và batching. |
| **I** | Tên vật phẩm dài và tiếng Việt có dấu | Text glyph/font atlas, ellipsis/wrapping, layout. |
| **J** | Mở/đóng menu 20 lần | Bộ nhớ giữ lại, listeners, VisualElement/GameObject còn sống. |
| **K** | 30 NPC + Scene gameplay vẫn render phía sau | GPU/CPU tổng thể khi UI chồng lên nội dung thật. |
| **L** | Nút chọn/scroll touch, gamepad và bàn phím | Đúng item, focus, accessibility và độ trễ tương tác. |
| **M** | Android màn hẹp/notch, PC 16:9, mobile nhiều DPI | Kích thước click, ScrollRect/ListView, scaling đúng. |
| **N** | Player build nhiệt cao và cấu hình thấp | P95/P99 frame time, memory, sự ổn định sau nhiều lượt. |

Mỗi ca A–N nên đo **UI Toolkit A**, **uGUI naive B** nếu là baseline thực tế, và **uGUI pooled C** khi cần so công bằng. Chạy từng backend riêng để không trả giá cho cả hai UI trong một Scene. Không cộng chi phí các ca khác nhau thành một tổng và kết luận backend thắng; cần xác định workload nào quan trọng với game.

## 10. Đọc kết quả: ví dụ số liệu giả định

Giả sử một nhóm đo 1.000 mục trên **cùng thiết bị Android, cùng Scene và build**, lấy các kết quả **minh họa** sau. Đây không phải benchmark thật, không phải số liệu được Unity bảo đảm:

| Chỉ số (minh họa) | UI Toolkit ListView | uGUI 1.000 hàng | uGUI pooled 12 hàng |
| --- | ---: | ---: | ---: |
| Số row/UI đơn vị được tạo cho list lúc mở | 14 VisualElements | 1.000 GameObject hàng | 12 GameObject hàng |
| Thời gian mở menu cold | 27 ms | 145 ms | 35 ms |
| Frame time P95 khi cập nhật các hàng visible | 15,8 ms | 23,5 ms | 16,3 ms |
| Peak Unity-tracked memory tăng so baseline | 4,0 MiB | 21,0 MiB | 5,0 MiB |
| Số GC Alloc mỗi tick benchmark | 0,6 KiB | 3,8 KiB | 0,7 KiB |

**Phân tích đúng:**

- So `UI Toolkit` với `uGUI 1.000 hàng`: chênh lệch lớn có thể chủ yếu do **virtualization và số đối tượng**. Không thể quy hết cho UI Toolkit “render nhanh hơn”.
- So `UI Toolkit` với `uGUI pooled`: kết quả gần nhau hơn. Cần xem font, batching, chi phí scroll, số lần bind, input và tính năng game thực tế trước khi chọn.
- Thời gian `27/145/35 ms` là **cold-open tổng**, không phải một frame GPU; nó có thể trải trên nhiều frame tùy cách ghi mốc và thời điểm UI sẵn sàng.
- `P95 15,8 ms` là frame time của **cả game** trong tình huống thử, không phải riêng UI Toolkit tiêu thụ 15,8 ms. Muốn biết phần UI, xem marker và A/B với menu đóng.
- Mức tăng memory từ baseline không tự nói có leak. Pool/cache/allocator có thể giữ data có chủ đích; phải so snapshot/reference sau nhiều vòng.

### Công thức báo cáo chênh lệch

Để so một metric càng thấp càng tốt:

```text
ImprovementPercent = (Baseline - Candidate) / Baseline × 100%
```

Ví dụ cold-open từ **145 ms** xuống **35 ms** thì giảm thời gian khoảng `(145 − 35)/145 × 100% = 75,9%`. Nhưng phát biểu chính xác là “**bản uGUI dùng pool giảm ~75,9% thời gian mở so với bản uGUI tạo 1.000 hàng trong bài đo giả định**”, không phải “uGUI luôn nhanh hơn UI Toolkit 75,9%”.

## 11. Tại sao cùng một thay đổi dữ liệu vẫn có chi phí rất khác?

### 11.1. UI Toolkit: phân biệt rebind và rebuild

Khi `Quantity` của một item đổi, nếu danh sách đã có row, hãy cập nhật **item đó** theo API hỗ trợ (`RefreshItem`). Thay đổi datasource, sort/filter hoặc chiều cao row có thể cần refresh lớn hơn hoặc rebuild; đó là chi phí khác và phải đo riêng.

Các nguyên nhân tăng chi phí:

- Gọi `Rebuild()` sau mỗi lần tăng quantity.
- Dùng `ScrollView` với 1.000 VisualElement thay vì `ListView` có virtualization khi không có nhu cầu đặc biệt.
- Tạo mới `VisualElement`, `Texture` hoặc subscribe callback bên trong `bindItem` ở mỗi lần cuộn.
- Thay nhiều thuộc tính USS làm panel phải tính lại style/layout không cần thiết.
- Danh sách có chiều cao hàng động: chi phí đo kích thước và thay đổi vùng scroll khác mẫu FixedHeight.

Nếu một row có Button, đăng ký callback **một lần lúc makeItem**, và lấy item hiện tại từ dữ liệu được cập nhật khi bind (hoặc cập nhật context per-row). Không capture chỉ số index cũ trong listener khi row được virtualize.

### 11.2. uGUI: phân biệt text update, layout và Canvas rebuild

Khi một `TMP_Text` đổi nội dung, hệ UI có thể phải cập nhật mesh/geometry; nếu text nằm trong `HorizontalLayoutGroup`/`ContentSizeFitter`, việc tính bố cục có thể lan tới các phần khác. Với list đã pool:

- Cache reference các Component, không `GetComponent` liên tục khi cuộn.
- Cố định kích thước hàng, tránh layout dài trên toàn bộ 1.000 mục.
- Tắt raycast trên Image/Text không tương tác; chỉ để graphic nào cần click nhận input.
- Chỉ cập nhật text khi giá trị **thực sự thay đổi**. Nếu số lượng không đổi, không bind lại row cho cùng data.
- Tách UI luôn tĩnh và UI cập nhật dày khi Profiler cho thấy Canvas rebuild lớn; không chia Canvas không kiểm soát.

**Tránh việc “tối ưu” làm sai UI:** nếu lọc/sort danh sách rồi row pool dùng index cũ để gửi OnClick, người chơi có thể bán nhầm vật phẩm. Những lỗi về tính đúng phải được phát hiện trước khi chấp nhận mức FPS đẹp.

### 11.3. Chi phí GPU và overdraw không phụ thuộc hoàn toàn vào virtualization

Dù có 5.000 vật phẩm trong datasource, chỉ khoảng 10–14 hàng được vẽ cùng lúc nếu virtualize đúng. GPU cost có thể chủ yếu đến từ **diện tích menu, background blur, 5 lớp panel transparent, icon shader, font và chất lượng render target** thay vì số mục không nhìn thấy.

Nếu cuộn mượt nhưng mở menu làm GPU tụt, kiểm tra một lớp UI full-screen bán trong suốt, blur shader hoặc camera feed nền; giảm item count ngoài vùng nhìn thấy có thể không giúp nhiều. Đo GPU/overdraw và các pass thực tế, không suy luận từ CPU bind.

## 12. Những lỗi khiến benchmark không hợp lệ

| Sai lệch | Vì sao làm kết quả lệch | Cách phòng tránh |
| --- | --- | --- |
| UI Toolkit virtualized, uGUI instantiate mọi hàng | So thuật toán quản lý row khác nhau | Ghi cả baseline uGUI naive và biến thể pool. |
| UI Toolkit text-only, uGUI icon + 3 labels | Khối lượng vẽ khác nhau | Khớp số icon, text, alpha và kích cỡ row. |
| Một bên có animation/layout group, bên kia không | Rebuild/style thay đổi khác nhau | Tắt effect phụ ở benchmark cơ sở. |
| Một bên dùng 2 atlas, bên kia dùng 30 texture | Draw calls/upload và memory khác nhau | Dùng cùng Sprite/icon và ghi cấu hình font. |
| Đo trong Editor, rồi kết luận cho mobile | Editor overhead và GPU khác | Đo Player build trên thiết bị thật. |
| Có hai backend cùng active | Cả hai cùng tiêu thụ CPU/GPU | Mỗi lượt chạy một UI, reset state. |
| Dữ liệu tạo mới mỗi tick | Đo cấp phát data/string thay vì UI | Precompute data, chỉ thay quantity. |
| Dùng `Rebuild` cho một item | Đo full rebuild thay vì cập nhật cục bộ | Gọi đúng API update theo phiên bản. |
| Chỉ đo thời gian gọi C# | Bỏ sót layout/repaint/render ở giai đoạn sau | Kết hợp custom markers với frame time Profiler. |
| Chạy một lượt, không kiểm soát cache/thermal | Shader/font warm-up và xung thiết bị khác | Lặp nhiều lần, đảo thứ tự và ghi điều kiện. |
| Không thử scroll/select | Performance tốt nhưng chọn sai item/khựng khi cuộn | Test input và dữ liệu bind sau recycle. |
| Đóng menu nhưng listener còn sống | Tăng memory/callback sau mỗi lần mở | Audit OnEnable/OnDisable, snapshot sau nhiều chu kỳ. |

## 13. Bài tập: inventory 2.000 vật phẩm trên điện thoại

**Tình huống:** nhóm làm game Unity trên Android có inventory **2.000 vật phẩm**, panel chiếm khoảng `480 × 600 UI units`, row cao **60 units**, khoảng **10 hàng nhìn thấy**. Một phần tử gồm icon, tên và quantity. Khi chơi, hệ thống thay số lượng **20 lần mỗi 0,2 giây**; trong một kịch bản, update rải đều, kịch bản khác chỉ thay 10 hàng trên cùng. Người chơi có thể cuộn nhanh, chọn vật phẩm và đóng/mở menu. Game cần đạt **30 FPS** trên thiết bị cấu hình thấp.

Nhóm đang có ba ứng viên:

1. **A:** UI Toolkit ListView FixedHeight với row được virtualize.
2. **B:** uGUI ScrollRect tạo đủ 2.000 Prefab hàng và dùng VerticalLayoutGroup.
3. **C:** uGUI ScrollRect với khoảng 12–14 hàng pool cố định.

### Yêu cầu

1. Nêu lý do **A–B không đủ** để kết luận framework nào nhanh hơn khi cùng được tối ưu; giải thích cần đo A–C.
2. Với 20 thay đổi mỗi 0,2 giây, tính **số lần thay đổi dữ liệu trung bình trên giây**; giải thích tại sao chỉ update các hàng đang nhìn thấy cho kết quả khác update rải đều.
3. Lập kế hoạch đo cold-open, warm-open, thay item visible/offscreen, scroll, sort/filter, đóng/mở 20 lần và tương tác chọn hàng.
4. Chỉ ra ít nhất **sáu metric** phải ghi trên Player build và nguồn công cụ đo tương ứng.
5. Nêu cách thiết kế event click/selection để hàng được recycle vẫn tham chiếu **Id vật phẩm hiện tại**.
6. Nếu bản B tụt FPS khi load nhưng bản C cuộn giật, hãy đề xuất cách dùng Profiler xác định **Instantiate/Layout** so với **Bind/Scroll**.
7. Thiết kế biện pháp kiểm soát thiết bị nóng, cache font atlas và thứ tự benchmark A/C.

### Tự đối chiếu

- Tần suất thay đổi dữ liệu là `20 / 0,2 = 100 update/giây`, **không phải 100 hàng được render lại mỗi giây**; item offscreen có thể không làm row visible đổi.
- B có tới 2.000 hàng hiện diện, trong khi A/C thường giữ số row gần vùng viewport. So A/C phản ánh framework tốt hơn khi đã chọn cùng chính sách virtualization.
- Đo **frame time CPU/GPU (P50/P95)**, GC Alloc, time-to-interactive, số row được tạo, số bind, memory peak/post-close, draw calls và input latency.
- Row được tái dùng phải cập nhật Id/current context khi bind; callback không giữ index/InventoryItem của lần bind trước.
- Nếu B mở chậm, kiểm tra Instantiate/GameObject/Canvas layout; nếu C cuộn giật, kiểm tra Rebind, TMP glyph generation, onScroll, Content geometry và Canvas rebuild.
- So cold/warm tách biệt, chạy nhiều lượt, đảo thứ tự A–C, giữ thiết bị/độ phân giải/quality/asset/input như nhau.

## 14. Checklist triển khai và kết luận

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Hai UI có cùng dữ liệu/visual/workload không? | Cùng icon, số text, chiều cao row, seed và update count. |
| Có so chiến lược virtualization tương đương không? | UI Toolkit ListView và uGUI pooled được đo; uGUI naive chỉ là baseline riêng. |
| Đã tách cold/warm, visible/offscreen và scroll chưa? | Kịch bản độc lập, không trộn số liệu. |
| Có đo toàn frame thay vì chỉ lời gọi API không? | CPU/GPU, layout/repaint, GC, draw calls và memory đều có. |
| Đã kiểm thử đúng item khi recycle chưa? | Sort/filter/scroll/click không chọn sai Id. |
| Đã đo trên build thiết bị đích chưa? | Có thiết bị, OS, đồ họa, nhiệt độ, phiên bản, số lượt đo. |
| Đã xem tác động font/atlas/canvas không? | Ghi rõ font/text và texture, không suy diễn từ số GameObject. |
| Có quản lý đóng/mở/Scene unload không? | Không còn callback, object hoặc tài nguyên giữ sai owner. |

**Ghi nhớ:** điều cần so sánh không phải một nhãn **UI Toolkit hay uGUI** trong điều kiện thiếu kiểm soát, mà là **chi phí làm cùng một công việc với cùng mức tối ưu và chất lượng hình ảnh**. UI Toolkit `ListView` cung cấp virtualization thuận tiện; uGUI `ScrollRect` cần cơ chế pool nếu danh sách rất dài. Quyết định cuối cùng nên dựa trên **Profiler của Player build, chi phí cập nhật thực tế, trải nghiệm cuộn/chọn và khả năng bảo trì của dự án**, không chỉ FPS trung bình trong Editor.
