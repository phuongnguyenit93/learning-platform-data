# Tối ưu cập nhật layout, rebuild và cấp phát từ giao diện

## Mục tiêu học tập

Một HUD trong Unity thường chỉ có thanh máu, số đạn, minimap và vài nút. Nhưng nếu mỗi `Update()` đều thay text, gọi rebuild hoặc tạo lại danh sách vật phẩm, giao diện có thể gây **CPU spike, GC Alloc và giật hình** dù scene gameplay không hề thay đổi. Tối ưu UI không phải chỉ giảm số GameObject; điều quan trọng là **khi nào dữ liệu thay đổi, thay đổi lan tới đâu và công việc nào được tái thực hiện**.

Bài thuộc chương **Giao diện người dùng** của module **GAME_UNITY**: phát triển trò chơi bằng Unity với scene, GameObject/prefab, C# và MonoBehaviour, tích hợp hình ảnh, âm thanh, vật lý, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm bài là **uGUI (Canvas/RectTransform/Graphic)**, sau đó đối chiếu cơ chế riêng của **UI Toolkit** trong Unity 6.

Sau bài học, bạn có thể:

1. Phân biệt **layout rebuild**, **graphic/mesh rebuild**, **Canvas batching** và **GPU overdraw**.
2. Phát hiện các thao tác khiến UI bị đánh dấu cần tính lại (*dirty*), đặc biệt khi có Layout Group lồng nhau.
3. Tách Canvas tĩnh và Canvas động đúng mức, cập nhật HUD theo event thay vì ghi dữ liệu giống nhau mỗi frame.
4. Tránh tạo chuỗi, delegate và UI GameObject không cần thiết ở đường xử lý nóng.
5. Pool các hàng danh sách đúng thứ tự, biết khi nào cần **virtualization** thay cho pool toàn bộ danh sách.
6. Dùng Unity Profiler, UI/UI Details, Frame Debugger và bộ đếm để kiểm tra tác dụng trước/sau.
7. Giữ nguyên tính đúng của tương tác, accessibility, layout đa màn và vòng đời scene sau tối ưu.

> **Nguyên tắc:** giảm **nguyên nhân phát sinh rebuild**, không liên tục gọi API “rebuild ngay” để chữa giao diện chậm. Mỗi phép tối ưu phải được đối chiếu với cả **chi phí frame** lẫn **giao diện hoạt động đúng**.

---

## 1. Một frame uGUI xử lý những công việc gì?

Với giao diện dùng `UnityEngine.UI`, ví dụ:

~~~text
Canvas_HUD
├── Panel_Background   (Image)
├── HealthPanel        (Image + Slider/Image Fill)
├── AmmoText           (TextMeshProUGUI)
├── InventoryPanel     (ScrollRect)
│   └── Content        (VerticalLayoutGroup)
│       ├── ItemRow_A
│       └── ItemRow_B
└── PauseButton        (Button)
~~~

Một lần đổi nội dung có thể dẫn tới nhiều loại công việc:

~~~mermaid
flowchart TD
    A["Gameplay/UI event<br/>HP, ammo, inventory thay đổi"] --> B["Sửa Text, Image, RectTransform<br/>hoặc hierarchy"]
    B --> C{"Đối tượng bị dirty loại nào?"}
    C --> D["Layout: tính kích thước/vị trí"]
    C --> E["Graphic: cập nhật mesh/vertices"]
    D --> E
    E --> F["Canvas: tổ chức lại batching<br/>và gửi geometry"]
    F --> G["GPU: draw/blend/overdraw"]
    B --> H["GraphicRaycaster/EventSystem<br/>khi xử lý input"]
~~~

**Không phải mọi thay đổi đều gây cùng một loại rebuild.** Đổi `Image.color` có thể cần cập nhật graphic mà không cần thay kích thước; đổi `RectTransform.sizeDelta` bên trong Layout Group có thể làm hệ layout tính lại; thêm/xóa một phần tử có thể khiến cả hierarchy và batching bị ảnh hưởng. Chi phí còn tùy phiên bản Unity, loại graphic, masking và cách chia Canvas.

### Ba nhóm chi phí phải phân biệt

| Nhóm | Việc xảy ra | Dấu hiệu trong Profiler |
| --- | --- | --- |
| **Layout rebuild** | Các `ILayoutElement`/Layout Group tính kích thước, vị trí, preferred size. | Layout markers/UI Layout, `LayoutRebuilder`, `Canvas.SendWillRenderCanvases` tùy phiên bản. |
| **Graphic/Canvas rebuild** | Đổi text/image, tạo lại mesh, tính lại batches/draw submission. | UI rendering, `Canvas.BuildBatch`, text mesh generation; tên marker tùy bản Editor. |
| **Rendering/overdraw** | GPU vẽ các lớp Image/text/Mask trong Canvas. | GPU/Rendering, Frame Debugger; không nhất thiết tăng GC. |

**GC Alloc là chỉ số thứ tư độc lập:** việc format chuỗi `$"HP {hp}"`, tạo list tạm, tạo delegate hoặc Instantiate có thể phân bổ managed memory. Một thao tác có thể làm tăng cả rebuild lẫn allocations, nhưng **zero GC** không đồng nghĩa zero rebuild, và ít draw calls không đồng nghĩa layout rẻ.

Nguồn: [Unity UI optimization tips](https://unity.com/how-to/unity-ui-optimization-tips), [UI and UI Details Profiler](https://docs.unity3d.com/Manual/ProfilerUI.html).

## 2. "Dirty" lan qua layout và Canvas như thế nào?

Một thành phần UI bị dirty khi giá trị ảnh hưởng tới mesh/layout thay đổi hoặc khi hierarchy/cấu hình biến động. Hệ thống uGUI thường **gom các yêu cầu** để rebuild ở lượt cập nhật Canvas thích hợp thay vì tính toàn bộ layout ngay trong từng setter.

### 2.1. Layout Group lồng nhau làm chi phí tăng

Ví dụ:

~~~text
Canvas
└── Root (VerticalLayoutGroup)
    └── ShopPanel (VerticalLayoutGroup)
        └── ListContainer (ContentSizeFitter)
            └── Content (VerticalLayoutGroup)
                └── Row_17 (HorizontalLayoutGroup)
                    ├── Icon
                    └── NameText
~~~

Khi `NameText` đổi kích thước mong muốn, uGUI cần tìm các Layout Group ở cha và lên lịch tính lại. Nhiều tầng Layout Group làm quá trình đánh dấu layout dirty có thể phải duyệt thêm component/Transform, rồi Layout Rebuilder tính lại kích thước và vị trí ở vùng bị ảnh hưởng. Đây là lý do **Layout Group lồng sâu** đặc biệt tốn chi phí khi hàng trăm phần tử thay đổi liên tục.

**Các hướng xử lý:**

- Với HUD cố định, ưu tiên **RectTransform anchors**, không cần mọi panel đều có Horizontal/Vertical Layout Group.
- Với danh sách động, giữ **một nhóm layout đơn giản** ở nơi thực sự cần; hạn chế lồng nhiều ContentSizeFitter/LayoutGroup.
- Với card có kích thước cố định, dùng `LayoutElement` khai báo preferred width/height hoặc GridLayoutGroup cấu hình cố định nếu hợp lý.
- Khi UI chỉ được dựng một lần, có thể tắt những layout component không còn cần thiết **sau khi đã xác nhận vị trí đúng**, nhưng việc đổi ngôn ngữ, font size hoặc resolution sau đó sẽ **không tự bố trí lại** như trước.

### 2.2. ContentSizeFitter không phải công cụ sửa mọi sai lệch

`ContentSizeFitter` hữu ích cho nội dung cần fit preferred size, nhưng kết hợp sai với Layout Group điều khiển cùng RectTransform có thể tạo **xung đột quyền điều khiển kích thước** hoặc các lượt tính bổ sung.

| Tình huống | Cách thường phù hợp |
| --- | --- |
| Thanh máu có chiều rộng cố định | RectTransform anchor + Image Fill; không ContentSizeFitter. |
| Nút tự giãn theo ngôn ngữ | LayoutElement/Text preferred size với hierarchy đơn giản. |
| Danh sách 20 item trong ScrollRect | VerticalLayoutGroup vừa đủ, cập nhật theo đợt. |
| Danh sách 10.000 item | Pool + **virtualization**, không gắn 10.000 RectTransforms trong Content. |
| HUD desktop/mobile responsive | CanvasScaler, anchors, Safe Area; không ép tính kích thước mỗi frame. |

**Lưu ý:** `LayoutElement` là dữ liệu cho layout; dùng nó không có nghĩa không còn layout rebuild. Mục tiêu là **giảm độ sâu và số lần cập nhật cần thiết**.

### 2.3. Đừng gọi rebuild ngay trong Update

~~~csharp
// Anti-pattern: ép tính layout mỗi frame.
private void Update()
{
    LayoutRebuilder.ForceRebuildLayoutImmediate(contentRoot);
    Canvas.ForceUpdateCanvases();
}
~~~

`LayoutRebuilder.MarkLayoutForRebuild(rect)` chỉ **lên lịch** cập nhật trong chu kỳ layout thích hợp; `ForceRebuildLayoutImmediate` ép cập nhật tức thời, thường không cần và có thể khiến cùng một layout phải tính nhiều lần. `Canvas.ForceUpdateCanvases()` cũng không phải công tắc “làm UI nhanh hơn”.

**Trường hợp ngoại lệ**: công cụ layout custom thực sự cần biết preferred size ngay ở thời điểm cụ thể (ví dụ trước khi chụp UI vào RenderTexture) có thể phải ép một lượt có chủ đích. Nhưng cần giới hạn vị trí gọi và đo xem liệu chờ đến cuối frame có đủ không.

Nguồn: [LayoutRebuilder.ForceRebuildLayoutImmediate](https://docs.unity3d.com/ScriptReference/UI.LayoutRebuilder.ForceRebuildLayoutImmediate.html).

## 3. Chia Canvas theo nhịp cập nhật, không chỉ theo màn hình

Unity UI gom và phát lệnh vẽ theo Canvas. Khi một thành phần thay đổi, công việc xây lại batch của Canvas chứa nó có thể rất tốn kém nếu Canvas ấy có quá nhiều graphic không liên quan.

### 3.1. Ví dụ Canvas HUD tối ưu

~~~text
UIRoot
├── Canvas_Static
│   ├── DecorativeFrame
│   ├── BackgroundPattern
│   └── StaticIcons
├── Canvas_DynamicHUD
│   ├── HPText, HPFill
│   ├── AmmoText
│   └── SkillCooldown
├── Canvas_Inventory
│   └── InventoryWindow (thường inactive)
└── Canvas_Overlay
    ├── PauseDialog
    └── CriticalMessage
~~~

**Lợi ích:** HP/Ammo thay đổi không buộc vùng trang trí lớn trong Canvas khác phải được gom batch lại vì nội dung đó.

**Đổi lại:** nhiều Canvas tạo thêm ranh giới batching, Canvas overhead, draw state và có thể ảnh hưởng sorting/raycast. **Không nên tạo một Canvas cho mỗi Text** nếu không có bằng chứng hiệu năng.

### 3.2. Chọn ranh giới Canvas thực tế

| Nội dung | Nhịp thay đổi | Cách tổ chức đề xuất |
| --- | --- | --- |
| Khung HUD, logo, icon trang trí | Hiếm | Canvas tĩnh. |
| HP/ammo/cooldown | Theo event hoặc animation ngắn | Canvas động vừa đủ. |
| Popup damage numbers | Nhiều lần/phút | Pool riêng, cân nhắc Canvas riêng nếu số graphic đủ lớn. |
| Inventory/Shop | Chỉ khi mở/đổi dữ liệu/scroll | Canvas riêng được bật theo nhu cầu. |
| Pause dialog | Ít, khi game pause | Canvas overlay; tắt tương tác nền khi mở. |

**Thử A/B**: gộp mọi thứ trong một Canvas (baseline) so với tách 3–4 Canvas có chủ đích. Đo **Layout, Canvas.BuildBatch, draw calls, GPU, memory**, không chỉ xem số Canvas. Canvas con cũng có thể chịu chi phí thay đổi kích thước/Transform cha; không coi phân tách là cách tuyệt đối cô lập mọi công việc.

### 3.3. Ẩn UI có ngữ nghĩa rõ ràng

- **`gameObject.SetActive(false)`:** đối tượng con không tiếp tục hoạt động, có chi phí khi kích hoạt lại và phải xử lý OnEnable/OnDisable.
- **`canvas.enabled = false`:** tắt render Canvas nhưng giữ GameObject và nhiều thành phần khác hoạt động; phù hợp nếu muốn giữ state.
- **`CanvasGroup.alpha = 0`:** làm UI trong suốt, **không tự loại mọi chi phí layout/raycast**; nếu muốn không nhận input, còn phải đặt `interactable = false` và `blocksRaycasts = false`.
- **`Graphic.raycastTarget = false`:** tắt nhận raycast của Image/TMP graphic không phải phần tử tương tác, giảm tập graphic xét khi xử lý input.
- **`CanvasRenderer.cull`:** không nên chỉnh tùy tiện như cơ chế quản lý màn hình; dùng phương thức hiển thị/ẩn công khai của UI phù hợp.

**Đừng tắt GraphicRaycaster của Canvas có nút đang hoạt động**, và đừng mặc định CanvasGroup.alpha = 0 sẽ tự làm nút không thể click.

## 4. Cập nhật theo event thay vì ghi text mỗi frame

Code kiểu này rất phổ biến:

~~~csharp
private void Update()
{
    hpText.text = "HP: " + playerHealth;
    ammoText.text = $"{currentAmmo}/{maxAmmo}";
    healthFill.fillAmount = (float)playerHealth / maxHealth;
}
~~~

Ba vấn đề:

1. Dữ liệu **không đổi** nhưng code vẫn ghi vào UI.
2. Format chuỗi có thể tạo **managed allocations** (phụ thuộc API/runtime), kéo theo GC.
3. Setter có thể khiến text/graphic bị đánh dấu dirty và Canvas phải xử lý lại.

**Giải pháp:** gameplay sở hữu state; UI lắng nghe sự kiện thay đổi state và chỉ cập nhật graphic cần thiết.

### 4.1. Ví dụ đầy đủ: HealthModel và HealthHudPresenter

Tạo file `HealthModel.cs`:

~~~csharp
using System;
using UnityEngine;

public sealed class HealthModel : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;
    [SerializeField] private int currentHealth = 100;

    public int MaxHealth => Mathf.Max(1, maxHealth);
    public int CurrentHealth =>
        Mathf.Clamp(currentHealth, 0, MaxHealth);

    public event Action<int, int> HealthChanged;

    private void Awake()
    {
        currentHealth = CurrentHealth;
    }

    public void SetHealth(int value)
    {
        int clamped = Mathf.Clamp(value, 0, MaxHealth);
        if (clamped == currentHealth)
            return;

        currentHealth = clamped;
        HealthChanged?.Invoke(currentHealth, MaxHealth);
    }

    public void Damage(int amount)
    {
        if (amount > 0)
            SetHealth(CurrentHealth - amount);
    }
}
~~~

Tạo `HealthHudPresenter.cs`:

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class HealthHudPresenter : MonoBehaviour
{
    [SerializeField] private HealthModel model;
    [SerializeField] private TMP_Text valueText;
    [SerializeField] private Image healthFill;

    private int lastValue = int.MinValue;
    private int lastMax = int.MinValue;

    private void OnEnable()
    {
        lastValue = int.MinValue;
        lastMax = int.MinValue;

        if (model == null)
        {
            Debug.LogWarning("Chưa gán HealthModel.", this);
            return;
        }

        model.HealthChanged += HandleHealthChanged;
        HandleHealthChanged(model.CurrentHealth, model.MaxHealth);
    }

    private void OnDisable()
    {
        if (model != null)
            model.HealthChanged -= HandleHealthChanged;
    }

    private void HandleHealthChanged(int current, int maximum)
    {
        if (current == lastValue && maximum == lastMax)
            return;

        lastValue = current;
        lastMax = maximum;

        if (valueText != null)
            // Dùng overload format của TMP, không tự tạo
            // chuỗi nội suy mỗi Update.
            valueText.SetText("HP: {0}", (float)current);

        if (healthFill != null)
        {
            float amount = maximum > 0
                ? Mathf.Clamp01((float)current / maximum)
                : 0f;

            if (!Mathf.Approximately(healthFill.fillAmount, amount))
                healthFill.fillAmount = amount;
        }
    }
}
~~~

**Cách nối:**

1. Gắn `HealthModel` vào Player prefab; gắn `HealthHudPresenter` vào HUD và kéo tham chiếu chính xác trong Inspector.
2. Đặt `healthFill.type = Image.Type.Filled` và chọn Fill Method phù hợp.
3. Khi combat xác nhận hit, gọi `model.Damage(damage)`. HUD đổi **một lần khi HP thật sự khác**, không cần chạy cập nhật trong `Update`.
4. Khi thay Player/respawn, presenter đang trỏ model cũ phải **hủy đăng ký rồi đăng ký model mới**. Ví dụ tối giản trên dùng model gán cố định; trong game thật có thể thêm `BindModel(HealthModel newModel)` hoặc một HUD owner thực hiện unbind/rebind.
5. Với thanh máu có animation mượt, logic có thể chỉ nhận **target fill** theo event rồi nội suy trong Update cho **khoảng thời gian ngắn khi đang chạy tween**. Đừng cập nhật mãi dù đã tới đích.

**Chi tiết allocations:** `TMP_Text.SetText(string, float)` có overload format số có thể giảm nhu cầu tạo chuỗi tạm so với nội suy C# theo frame, nhưng **không hứa zero-allocation tuyệt đối trên mọi phiên bản/package/build**. Lợi ích lớn và vững nhất là **không ghi vào UI khi dữ liệu không đổi**. Nếu cần hiển thị "HP: hiện tại/tối đa", xác định đúng overload của TMP hiện dùng hoặc cache chuỗi ở phía model/presenter khi có thay đổi.

### 4.2. Tính nhanh số lần cập nhật

Giả sử HUD được hiển thị **60 FPS trong 1 phút**, HP đổi trung bình **2 lần/giây**:

- Ghi HP mỗi frame: \(60 \times 60 = 3\,600\) lần ghi/phút.
- Ghi khi HP đổi: \(2 \times 60 = 120\) lần ghi/phút.
- Số lần ghi giảm \(3\,600/120 = 30\) lần.

**Đây chỉ là mô hình đếm lời gọi, không phải kết quả benchmark CPU nhanh hơn 30 lần.** Canvas/graphic có thể đã gom các thay đổi trong frame, và phần lớn chi phí UI còn đến từ layout, batching, raycasting, render hoặc hệ thống khác.

## 5. Giảm GC Alloc từ text, danh sách và callback

### Các nguồn cấp phát phổ biến

| Tình huống | Nguyên nhân có thể | Hướng khắc phục |
| --- | --- | --- |
| `text.text = $"Score: {score}"` trong Update | Format tạo chuỗi mới nhiều lần. | Chỉ update khi score đổi; dùng TMP SetText overload phù hợp. |
| `GetComponentsInChildren<T>()` gọi mỗi frame | Tạo mảng/đọc hierarchy lặp lại. | Cache tham chiếu trong Awake/Init, invalidation khi hierarchy đổi. |
| `new List<T>()`, `ToArray()` trong mỗi refresh | Tạo collection tạm. | Tái sử dụng list/buffer; chỉ refresh khi data đổi. |
| Tạo `new WaitForSeconds(...)` mỗi lần UI tick | Tạo object quản lý coroutine lặp lại. | Không polling UI nếu có event; cân nhắc cache yield instruction nếu đúng ngữ nghĩa. |
| `button.onClick.AddListener(() => Select(id))` khi rebind row | Có thể tạo closure/delegate mỗi lần và giữ ID cũ. | AddListener **một lần** cho method của row, lưu `itemId` trong field. |
| `Instantiate/Destroy` hàng loạt ItemRow khi mở cửa hàng | Tạo GameObject/component, layout dirty, allocations. | Pool row và virtualization với danh sách lớn. |
| Tạo tween mới cho mỗi frame update | Allocations/animation chồng nhau. | Một tween đang chạy/đối tượng, cancel hoặc retarget có chính sách. |

**Không nên tối ưu bằng các kết luận tuyệt đối** như “LINQ luôn xấu” hoặc “StringBuilder luôn zero GC”. `StringBuilder.ToString()` vẫn tạo chuỗi; `TMP SetText` có hành vi theo package/version; tạo một vài object lúc **mở menu** có thể hoàn toàn chấp nhận được. Điều cần đo là **GC Alloc/frame và spike GC trong đoạn gameplay quan trọng**.

### Khác biệt giữa giao diện tĩnh và động

- Menu Settings mở 1 lần/phút: cấu trúc layout rõ ràng và dễ dịch ngôn ngữ có thể quan trọng hơn micro-optimization.
- Đồng hồ, ammo, cooldown, combat log: tần suất biến động cao, nên dùng event/throttling/diff.
- Danh sách hàng nghìn vật phẩm: chi phí chính có thể là số RectTransform/layout/draw/raycast, cần giảm **số phần tử hiện diện** trước khi tối ưu chuỗi.

## 6. Cập nhật danh sách: pooling đúng thứ tự, virtualization khi cần

### 6.1. Pooling UI có thể gây rebuild nếu làm sai

Giả sử một hàng ItemRow đang ở `InventoryContent` và bạn muốn đưa nó về `PoolRoot`.

**Trình tự trả về pool tốt:**

~~~text
SetActive(false) → Unbind dữ liệu/callback → SetParent(PoolRoot)
~~~

**Trình tự lấy ra:**

~~~text
SetParent(InventoryContent) → Bind dữ liệu mới → SetActive(true)
~~~

Khi trả về, **disable trước rồi reparent** có thể tránh đánh dấu dirty thêm lần trên các Canvas/layout đang hoạt động. Khi lấy ra, **reparent và cập nhật dữ liệu trước khi enable** giúp hạn chế thay đổi layout lặp lại. Đây là hướng tối ưu từ Unity, nhưng các Canvas/layout cụ thể vẫn cần được đo.

### 6.2. Ví dụ C#: ItemRow đăng ký sự kiện click một lần

Tạo `InventoryRowView.cs`:

~~~csharp
using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class InventoryRowView : MonoBehaviour
{
    [SerializeField] private TMP_Text label;
    [SerializeField] private Button selectButton;

    private int itemId;
    private Action<int> onSelected;

    private void Awake()
    {
        if (selectButton != null)
            selectButton.onClick.AddListener(HandleClick);
    }

    public void Bind(int id, string title, Action<int> selected)
    {
        itemId = id;
        onSelected = selected;

        if (label != null && label.text != title)
            label.text = title;
    }

    public void Unbind()
    {
        onSelected = null;
        itemId = default;
    }

    private void HandleClick()
    {
        onSelected?.Invoke(itemId);
    }

    private void OnDestroy()
    {
        if (selectButton != null)
            selectButton.onClick.RemoveListener(HandleClick);
    }
}
~~~

**Điểm đáng chú ý:** `AddListener(HandleClick)` chỉ chạy trong Awake. `Bind` lưu ID/callback nhưng **không tạo lambda mới ở mỗi lần sử dụng**; tránh button tích tụ listener và việc click hàng A nhưng lại chọn item B đã đổi. Chỉ gọi `onSelected` khi còn dữ liệu hợp lệ; vì row inactive không nhận click, đây là hợp đồng vừa đủ cho mẫu.

### 6.3. Ví dụ C#: pool các hàng khi mở danh sách nhỏ

Tạo `InventoryListPresenter.cs`:

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class InventoryListPresenter : MonoBehaviour
{
    [Serializable]
    public struct ItemEntry
    {
        public int id;
        public string title;
    }

    [SerializeField] private InventoryRowView rowPrefab;
    [SerializeField] private RectTransform content;
    [SerializeField] private Transform inactiveRoot;
    [SerializeField] private List<ItemEntry> items =
        new List<ItemEntry>();

    private readonly Stack<InventoryRowView> idle =
        new Stack<InventoryRowView>();

    private readonly List<InventoryRowView> visible =
        new List<InventoryRowView>();

    public void ShowItems()
    {
        if (rowPrefab == null || content == null ||
            inactiveRoot == null)
        {
            Debug.LogWarning("Thiếu prefab/content/pool root.", this);
            return;
        }

        ReturnAllRows();

        foreach (ItemEntry data in items)
        {
            InventoryRowView row = idle.Count > 0
                ? idle.Pop()
                : CreateRow();

            // Trước khi enable, chuyển parent và bind dữ liệu.
            row.transform.SetParent(content, false);
            row.Bind(data.id, data.title, OnItemSelected);
            row.gameObject.SetActive(true);
            visible.Add(row);
        }
    }

    private InventoryRowView CreateRow()
    {
        InventoryRowView row = Instantiate(rowPrefab, inactiveRoot);
        row.gameObject.SetActive(false);
        return row;
    }

    private void ReturnAllRows()
    {
        foreach (InventoryRowView row in visible)
        {
            if (row == null)
                continue;

            // Tắt trước khi reparent.
            row.gameObject.SetActive(false);
            row.Unbind();
            row.transform.SetParent(inactiveRoot, false);
            idle.Push(row);
        }

        visible.Clear();
    }

    private void OnItemSelected(int itemId)
    {
        // Ở project thật: gửi event đến hệ thống Inventory.
        Debug.Log("Selected item ID = " + itemId, this);
    }

    private void OnDisable()
    {
        ReturnAllRows();
    }
}
~~~

**Sử dụng:** tạo `InventoryContent` có Layout Group phù hợp, `PoolRoot` nằm trong scene và không phải con của content đang bị layout; kéo row prefab (có Button, TMP Text) và hai tham chiếu vào Inspector. Gọi `ShowItems()` **khi mở danh sách hoặc dữ liệu danh sách đổi**, không gọi mỗi frame.

**Giới hạn có chủ ý:** script **trả và gắn lại toàn bộ hàng** khi `ShowItems()` được gọi. Với khoảng 10–30 item và refresh hiếm, nó đơn giản để học. Với danh sách 5.000 vật phẩm, pool 5.000 GameObject vẫn rất nặng; còn có thể tạo spike lớn ngay lần mở đầu tiên. Trong sản phẩm nên cập nhật **chỉ những hàng thay đổi** hoặc dùng virtualization.

### 6.4. Virtualization khác pooling

- **Pooling:** tái dùng instance đã tạo; **không bắt buộc** giảm số hàng đồng thời có trong Canvas.
- **Virtualization:** chỉ giữ số hàng cần để hiển thị viewport và vài hàng đệm, rồi **gắn dữ liệu mới** khi scroll.

Ví dụ danh sách **1.000 item**, viewport thấy **10 hàng**, thêm **2 hàng đệm mỗi phía**:

\[
N_{\text{row instances}} \approx 10 + 2 + 2 = 14.
\]

Đây là **mô hình giả định hàng cùng chiều cao**; thực tế cần xử lý chiều cao khác nhau, focus/selection, accessibility và scroll position chính xác. UI Toolkit có **ListView** hỗ trợ virtualization theo cơ chế built-in; với uGUI `ScrollRect` bạn phải dùng package/solution đã kiểm chứng hoặc viết hệ bố trí theo viewport.

**Không dùng pool làm mất thông tin input:** khi rebind một row đang được chọn bởi gamepad/keyboard, focus cần được chuyển tới item tương ứng; tránh thay row dưới con trỏ rồi click ra ID cũ. UI animation/tooltip/drag-and-drop phải unbind và cleanup trước khi row tái dùng.

## 7. GraphicRaycaster, overdraw và masking

UI có thể chậm ngay cả khi không rebuild layout.

### 7.1. Raycast target không phải mặc định cho mọi Image

`GraphicRaycaster` xác định graphic nào bị trỏ/click thông qua Canvas. Một Canvas có nhiều `Image` trang trí, `TextMeshProUGUI` và `RawImage` với **Raycast Target** bật có thể khiến hệ thống phải xem xét nhiều đối tượng không phải nút tương tác.

**Quy tắc:**

- **Button, Slider, ScrollRect vùng nhận input:** giữ graphic raycast target cần thiết.
- **Background, icon trang trí, chữ label không cần click:** tắt **Raycast Target** nếu không được dùng để nhận pointer event.
- Với Canvas hoàn toàn không tương tác, cân nhắc **không có GraphicRaycaster**.
- Kiểm tra **CanvasGroup.blocksRaycasts**/parent group trước khi kết luận click bị mất.

**Ngoại lệ:** trong một Button, Image nền thường là graphic target để click. Đừng tắt raycast target của tất cả graphic trong một nút rồi ngạc nhiên khi nó không còn nhận input.

### 7.2. Ít layout không có nghĩa ít GPU

| Vấn đề | Quan sát | Biện pháp |
| --- | --- | --- |
| Nhiều panel Image bán trong suốt chồng nhau | GPU overdraw cao. | Bỏ lớp vô ích, hạn chế vùng transparent phủ toàn màn. |
| Mask/RectMask2D lồng sâu | Batches hoặc chi phí clipping thay đổi. | Giữ một mức mask phù hợp, xem Frame Debugger. |
| Mỗi item dùng texture/material riêng | Batch bị tách. | Cân nhắc Sprite Atlas và vật liệu tương thích. |
| ScrollRect chứa 1.000 graphic ngoài viewport | CPU/layout/raycast/draw/clipping vẫn có thể tốn. | Virtualization. |
| Text đổi liên tục với auto-size | Text mesh và preferred size có thể bị tính lại. | Chỉ cập nhật khi cần, dùng vùng kích thước cố định khi phù hợp. |

**Đừng kết luận batching của uGUI chỉ phụ thuộc “cùng texture”**: material, render state, masking, thứ tự chồng, Canvas và các chi tiết khác cũng quyết định batch. Một số Image có thể bị clip khỏi khung nhưng layout/hierarchy vẫn phải quản lý chúng.

Nguồn: [Graphic Raycaster](https://docs.unity3d.com/Manual/script-GraphicRaycaster.html) và [Unity UI optimization tips](https://unity.com/how-to/unity-ui-optimization-tips).

## 8. UI Toolkit: cơ chế khác uGUI, cùng mục tiêu giảm thay đổi

Unity 6 có **UI Toolkit** với cây `VisualElement`, UXML, USS, PanelSettings và runtime data binding. Không áp trực tiếp `Canvas.BuildBatch`, `LayoutRebuilder` hay `GraphicRaycaster` lên cây UI Toolkit: chúng thuộc **uGUI**.

| Vấn đề | uGUI | UI Toolkit |
| --- | --- | --- |
| Hệ layout | RectTransform, LayoutGroup, ContentSizeFitter | Flexbox/USS style resolution và layout engine. |
| Đánh dấu cần cập nhật | Layout/Graphic dirty, Canvas batching | Style, layout, transform, vertex buffer và rendering state. |
| UI dynamic theo data | C# event, TMP/Image, các binding tự xây | Data binding, callbacks, tracking của VisualElement. |
| Danh sách rất lớn | ScrollRect + virtualization tự triển khai/package | `ListView`/`TreeView` có virtualization hỗ trợ. |
| Ẩn UI | SetActive, Canvas, CanvasGroup | `style.display = DisplayStyle.None` hoặc quy tắc visibility khác. |
| Animation | Animator, Tween, thay RectTransform | Ưu tiên `translate/scale/rotate` thay vì update `width/height/left/top` liên tục. |

### Ví dụ update UI Toolkit chỉ khi dữ liệu đổi

~~~csharp
// Đoạn minh họa trong component đã gán UIDocument,
// sử dụng UnityEngine.UIElements.
VisualElement root = uiDocument.rootVisualElement;
Label scoreLabel = root.Q<Label>("ScoreLabel");

// Chỉ gọi khi điểm số thay đổi, không trong Update().
scoreLabel.text = newScore.ToString();
~~~

Đoạn trên **có thể cấp phát một string** khi điểm số đổi; mục tiêu là không thực hiện mỗi frame nếu điểm không đổi. Có thể dùng binding/data model và format phù hợp theo phiên bản Unity. **ListView** dùng `makeItem`/`bindItem` để tái sử dụng visual elements; khi scroll phải unbind event/tooltip và tránh giữ dữ liệu của item trước.

Theo hướng dẫn Unity 6, thay đổi `style.width`, `height`, `left`, `top` hoặc flex có thể khiến layout cần tính lại; thay đổi `style.translate`/`scale`/`rotate` thường tránh layout reflow vì được xử lý ở transform/render stage. Với UI ẩn lâu, `DisplayStyle.None` loại nó khỏi layout/render, còn giảm `opacity = 0` chỉ làm vô hình và có thể vẫn tốn rendering.

**Đổi framework để tối ưu không phải bước đầu tiên.** Nếu dự án có HUD uGUI hoạt động ổn, hãy profile và sửa điểm nóng trước khi quyết định chuyển sang UI Toolkit; khác biệt về input, animation, text, platform và tool workflow có thể phát sinh chi phí chuyển đổi.

Nguồn: [UI Toolkit optimizing performance — Unity 6](https://docs.unity.com/en-us/engine/6000.3/manual/best-practice-guides/bpg-uiad-index/optimizing-performance), [Optimize moving elements](https://docs.unity.com/en-us/engine/6000.0/manual/uitoolkits/uielements/uie-support-for-runtime-ui/uie-performance-consideration-runtime/uie-use-usage-hints-to-reduce-draw-calls-and-geometry-regeneration).

## 9. Đo và đọc đúng kết quả bằng Profiler

### 9.1. Thiết lập benchmark có thể lặp

Trong Unity Editor:

1. Mở **Window > Analysis > Profiler** và tạo **Development Build** trên thiết bị mục tiêu.
2. Bật CPU Usage; xem `GC Alloc` và marker liên quan layout/Canvas/text. Bật module **UI/UI Details** nếu phiên bản hỗ trợ.
3. Chạy ba đoạn đo riêng: **Idle HUD**, **HP/Ammo liên tục thay đổi**, **Mở và scroll Inventory**.
4. Nếu UI có nhiều graphics, dùng **Frame Debugger** tìm batches, material/texture khác nhau và overdraw.
5. Giữ nguyên scene, resolution, CanvasScaler, device, framerate target và trạng thái game giữa A/B.
6. Dùng log tổng hợp cuối bài đo, không `Debug.Log` trong mỗi tick UI vì log cũng có allocations/CPU.

### 9.2. Các chỉ số cần ghi

| Chỉ số | Cách quan sát | Dùng để kết luận gì? |
| --- | --- | --- |
| **UI Layout ms/frame, p95** | Profiler UI/CPU markers, module UI nếu có. | Layout có bị tính lại quá thường xuyên? |
| **Canvas batch/rebuild ms/frame, p95** | `Canvas.BuildBatch`/UI Rendering tương ứng bản Unity. | Tách Canvas có giảm phạm vi xây lại? |
| **GC Alloc B/frame** | CPU Timeline/Hierarchy, tìm script/TMP/collection. | Format/hierarchy/Instantiate còn cấp phát nóng? |
| **Số text setter/phút** | Bộ đếm ở presenter/debug build. | Có đang ghi lại dữ liệu không đổi? |
| **Số GameObject UI active** | Hierarchy/counter, so trước/sau mở menu. | Pool/virtualization có giảm số hàng không? |
| **Batches/vertices/overdraw** | UI Details/Frame Debugger/GPU capture. | Chi phí rendering thay đổi ra sao? |
| **Input response và scroll latency** | Video + thời gian từ click đến UI xuất hiện. | Có “tối ưu” khiến giao diện phản hồi chậm? |
| **Frame time p95 CPU/GPU** | Profiler trên build thật. | Tối ưu UI có giúp game đạt frame budget không? |

**Một số marker thay đổi theo phiên bản Unity và render pipeline.** Tìm nhóm **Canvas**, **Layout**, **TextMeshPro**, **UI.Rendering** tương ứng thay vì coi một tên marker là duy nhất. Module UI/UI Details và Deep Profiling có overhead; số đo có thể khác bản release, nên cần kiểm tra bằng **Development Build và bản gần phát hành**.

### 9.3. Ví dụ bảng A/B — số liệu giả định

Giả sử cùng một thiết bị, scene và UI có 300 graphic, 30 row inventory:

| Thiết lập | UI layout p95 | Canvas/batching p95 | GC Alloc ở HUD idle | Phản hồi |
| --- | ---: | ---: | ---: | --- |
| **A: Update mọi frame, một Canvas** | 1,8 ms | 1,2 ms | 960 B/frame | Đúng nhưng tốn CPU. |
| **B: Event-driven, tách Canvas tĩnh/động** | 0,5 ms | 0,4 ms | 0–32 B/frame | Đúng. |
| **C: B + pool item rows, raycast tối giản** | 0,4 ms | 0,4 ms | 0–32 B/frame idle | Đúng, mở inventory cần đo riêng. |

**Những số ở bảng chỉ để luyện đọc benchmark, không phải số đo của Unity hoặc project này.** Bước mở Inventory có thể tạo spike ngay cả khi idle gần 0 GC; phải đo cả **chuyển trạng thái**, không chỉ lúc giao diện đứng yên.

## 10. Phân tích triệu chứng trước khi sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
| --- | --- | --- |
| Mỗi frame UI mất >1 ms dù HP không đổi | Ghi text/size/layout liên tục. | Tắt đoạn Update thử; Profiler Layout/Canvas. |
| Thay một chữ làm cả HUD giật | Một Canvas lớn với nhiều graphic, TextPreferredSize lan qua layout. | Tách Canvas động/tĩnh, giữ vùng text kích thước ổn định. |
| Inventory mở lên gây spike | Instantiate hàng loạt, layout group tính nhiều lần, load icon đồng thời. | Profile lúc mở menu, prewarm vừa đủ hoặc virtualization. |
| Scroll 500 item bị giật | Quá nhiều RectTransform/Graphic, rebind tạo closure, layout nested. | Kiểm số active rows, UI rebuild và GC Alloc. |
| Click vào nút phía sau popup | CanvasGroup alpha=0 nhưng blocksRaycasts vẫn true, hoặc sorting sai. | EventSystem debug, Raycast Target, CanvasGroup. |
| Button mất click sau tối ưu | Tắt raycastTarget của graphic nhận pointer hoặc tắt GraphicRaycaster. | Inspector của Button Image/Canvas. |
| Khi đổi ngôn ngữ text tràn màn | Đã disable layout sau lần đầu và không tái tính khi locale đổi. | Test bản dịch dài, font scale và màn hình nhỏ. |
| UI ít draw nhưng GPU vẫn chậm | Panel trong suốt chồng nhiều lớp/overdraw, hậu kỳ, GPU fill rate. | Frame Debugger + GPU timing. |
| GC vẫn tăng dù dùng TMP.SetText | Format/collection/tween/log ở code khác, TextMeshPro internals tùy build. | Allocation call stacks trong Profiler; so bản build. |
| Sau khi pool một row, click chọn item cũ | Listener/ID từ lần Bind trước chưa reset. | Kiểm Awake một lần, Unbind/Bind theo thứ tự. |
| Gamepad focus rơi khỏi danh sách khi scroll | Reuse hàng mà không gắn focus theo logical item. | Test keyboard/controller/assistive navigation. |
| UI Toolkit animation gây reflow | Animate width/height thay vì translate/scale. | So layout pass và transform animation. |

**Đừng sửa bằng cách tắt hết component Layout Group nếu UI cần responsive.** Tối ưu đúng phải giữ được thao tác, truy cập bằng bàn phím/gamepad, an toàn màn hình có cutout, locale dài và kích thước font do người chơi lựa chọn.

## 11. Bài thực hành: tối ưu HUD và cửa hàng 600 vật phẩm

### Bối cảnh

Một game 2D Unity dùng **uGUI** trên scene `SCN_CombatShop`. Màn hình có:

- **HUD:** HP, Ammo, Score, thanh cooldown, một khung trang trí cố định.
- **Cửa hàng:** danh sách **600 item** trong ScrollRect; viewport chỉ hiển thị khoảng **8 hàng** và 2 hàng đệm mỗi phía.
- **Mỗi ItemRow:** icon, tên TMP, giá TMP và Button chọn.
- **Hiện trạng A (giả định):** một Canvas chứa mọi thứ; HP/Ammo/Score được format mỗi `Update()`; Inventory tạo 600 row khi mở; nhiều Layout Group lồng nhau.
- **Sự kiện test:** HP đổi 2 lần/giây, Ammo đổi 5 lần/giây, Score đổi 1 lần mỗi 3 giây; UI chạy ở 60 FPS.
- **Thiết bị mục tiêu:** một máy tính và một thiết bị Android cấu hình thấp mà nhóm có sẵn. Không có số đo CPU/GPU/GC thực tế được cung cấp.

**Mục tiêu:** giữ hình ảnh/chức năng đúng, giảm thời gian layout/rebuild và allocations trên frame thường, tránh spike lớn khi mở/scroll cửa hàng.

### Nhiệm vụ

1. Dùng Profiler tạo **baseline A**: đo UI Layout p95, Canvas rebuild p95, GC Alloc/frame, số row hiện diện và frame time p95 ở Idle, Combat và Open/Scroll.
2. Tính số lần ghi text HP, Ammo và Score/phút khi dùng Update 60 FPS so với event. Lưu ý đây là **số lượt gọi**, không phải FPS cải thiện dự kiến.
3. Tách `Canvas_Static` và `Canvas_DynamicHUD`; kiểm tra có giảm Canvas batching khi HP thay đổi không.
4. Tạo `HealthModel` và `HealthHudPresenter`; chuyển Ammo/Score sang event-driven tương tự. Không dùng nội suy chuỗi trong Update khi giá trị không đổi.
5. Kiểm tra các Layout Group trong ShopPanel; giữ nhóm thực sự cần, dùng anchors/RectTransform cho phần tĩnh.
6. Thử `InventoryRowView` và `InventoryListPresenter` cho bộ **20 item** để hiểu vòng đời pool; xác nhận không trùng click listener và Return→Get làm row sạch.
7. Với **600 item**, không tạo đủ 600 row khi mở. Thiết kế virtualization chỉ giữ khoảng `8 + 2 + 2 = 12` hàng nếu mọi hàng cùng chiều cao và bố trí cho phép; dùng UI Toolkit ListView hoặc bộ virtualized ScrollRect đã kiểm chứng tùy framework của project.
8. Tắt Raycast Target của icon/text trang trí không nhận click; **giữ** Image của Button nhận pointer. Test click, drag, scroll và gamepad focus.
9. Thử mở/đóng Inventory 10 lần, thay dữ liệu giữa hai lần, đổi ngôn ngữ sang chuỗi dài và resize cửa sổ; xác nhận không mất layout, không giữ row/listener cũ.
10. Dùng Frame Debugger kiểm overdraw ở panel trong suốt và các nguyên nhân batch break (material/texture/mask), không đánh đổi mất tính đọc UI để lấy draw count thấp.
11. Tạo bảng **A/B/C** (A ban đầu, B HUD event+Canvas, C thêm virtualization/raycast) trên cùng thiết bị, ghi số đo thực và kết quả PASS/FAIL.
12. Xác minh Game view/Device Simulator và build Android: Safe Area, touch target đủ lớn, UI mở nhanh, không click nhầm và không tụt FPS khi combat.

### Tự đối chiếu định lượng

- Trong **60 giây** ở **60 FPS**, mỗi nhãn ghi theo Update **3.600 lần/phút**; ba nhãn là **10.800 lần ghi/phút**.
- Theo event: HP ~**120 lần/phút**, Ammo ~**300 lần/phút**, Score ~**20 lần/phút**. Tổng chỉ khoảng **440 lần/phút** nếu các dữ kiện giữ đúng.
- Giảm \(10\,800 / 440 \approx 24{,}55\) lần **số lượt ghi text**, **không có nghĩa thời gian CPU/GPU tự giảm 24,55 lần**.
- Với viewport 8 hàng và đệm 2 phía, mô hình cùng chiều cao cần khoảng **12 row instance**; đây không phải thuật toán cho layout biến chiều cao hoặc focus phức tạp.
- Pool 600 hàng không đạt mục tiêu **giảm số phần tử UI hiện diện** bằng virtualization.
- Chỉ kết luận “tối ưu thành công” khi **frame time, allocations và thao tác UI** cùng đạt tiêu chí của sản phẩm.

## 12. Checklist kỹ thuật trước khi phát hành

- [ ] Mỗi giá trị HUD có owner, sự kiện cập nhật và kiểm tra thay đổi.
- [ ] Không format chuỗi hoặc tạo collection mới mỗi frame khi dữ liệu không đổi.
- [ ] Layout Group/ContentSizeFitter được dùng đúng mức; tránh hierarchy lồng sâu.
- [ ] Không gọi `ForceRebuildLayoutImmediate`/`Canvas.ForceUpdateCanvases` trong Update vô điều kiện.
- [ ] Canvas tĩnh/động chia hợp lý và có số đo chứng minh lợi ích.
- [ ] Popup/Inventory ẩn và chặn raycast đúng khi đóng.
- [ ] Icon/label trang trí không tham gia raycast không cần thiết.
- [ ] ItemRow pool unbind/rebind, không cộng dồn listener, không click nhầm item.
- [ ] Danh sách dài dùng virtualization theo viewport, không render toàn bộ các hàng.
- [ ] Không có GC Alloc tăng không kiểm soát khi HUD idle/scroll.
- [ ] Đã đo cả thời điểm mở/đóng menu, không chỉ trạng thái UI đứng yên.
- [ ] UI Toolkit dùng style/transform và ListView đúng cơ chế riêng, không trộn API uGUI.
- [ ] Đổi ngôn ngữ, DPI/font size, aspect ratio, Safe Area, touch/gamepad vẫn hoạt động.
- [ ] Dữ liệu CPU/GPU/UI p95 lấy từ Development Build/thiết bị đích có mô tả điều kiện đo.

## 13. Ghi nhớ và nguồn tham khảo

Có ba câu hỏi nên đặt trước mỗi dòng code cập nhật UI:

1. **Có thật sự thay đổi dữ liệu không?** Nếu không, đừng chạm vào graphic/layout.
2. **Thay đổi ảnh hưởng vùng nào?** Một chữ HP không nên buộc toàn bộ Canvas trang trí phải rebuild nếu có thể tách hợp lý.
3. **Có đang cấp phát hay tạo lại cấu trúc không?** Nếu danh sách thay đổi, xử lý diff/pool/virtualize theo quy mô; nếu chỉ một giá trị đổi, cập nhật đúng một element.

**Tài liệu Unity chính thức:**

1. [Unity UI optimization tips](https://unity.com/how-to/unity-ui-optimization-tips) — tách Canvas, layout groups, pooling thứ tự disable/reparent, UI raycasting và batching.
2. [Optimize mobile game performance: UI](https://unity.com/blog/games/optimize-your-mobile-game-performance-get-expert-tips-on-physics-ui-and-audio-settings) — Canvas rebuild, UI trên thiết bị mobile.
3. [UI and UI Details Profiler](https://docs.unity3d.com/Manual/ProfilerUI.html) — layout/render, batches, vertex counts, batch breaking.
4. [LayoutRebuilder](https://docs.unity3d.com/ScriptReference/UI.LayoutRebuilder.html) và [ForceRebuildLayoutImmediate](https://docs.unity3d.com/ScriptReference/UI.LayoutRebuilder.ForceRebuildLayoutImmediate.html) — cập nhật deferred và immediate.
5. [Horizontal Layout Group](https://docs.unity3d.com/Manual/script-HorizontalLayoutGroup.html), [Vertical Layout Group](https://docs.unity3d.com/Manual/script-VerticalLayoutGroup.html) và [Content Size Fitter](https://docs.unity3d.com/Manual/script-ContentSizeFitter.html).
6. [GraphicRaycaster](https://docs.unity3d.com/ScriptReference/UI.GraphicRaycaster.html) và [Graphic.raycastTarget](https://docs.unity3d.com/ScriptReference/UI.Graphic-raycastTarget.html).
7. [CanvasGroup](https://docs.unity3d.com/ScriptReference/CanvasGroup.html) và [Canvas](https://docs.unity3d.com/ScriptReference/Canvas.html).
8. [TextMesh Pro TMP_Text.SetText](https://docs.unity3d.com/Packages/com.unity.textmeshpro%403.0/api/TMPro.TMP_Text.html) — overload cập nhật text, kiểm tra phiên bản package.
9. [Unity UI Toolkit: Optimizing performance](https://docs.unity.com/en-us/engine/6000.3/manual/best-practice-guides/bpg-uiad-index/optimizing-performance) — style/layout/vertex updates, ListView, allocations.
10. [Optimize moving elements at runtime](https://docs.unity.com/en-us/engine/6000.0/manual/uitoolkits/uielements/uie-support-for-runtime-ui/uie-performance-consideration-runtime/uie-use-usage-hints-to-reduce-draw-calls-and-geometry-regeneration) — translate vs thuộc tính layout.
11. [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html) và [Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html).

> Các ví dụ nhắm tới **Unity 6 + uGUI/TextMeshPro**; tên profiler markers, phiên bản UI Toolkit/TMP và hành vi tối ưu nội bộ có thể thay đổi. Mọi kết luận về allocations, thời gian rebuild và GPU phải được đo bằng bản build phù hợp; vòng Content QA chuyên môn sâu thuộc STEP 6.
