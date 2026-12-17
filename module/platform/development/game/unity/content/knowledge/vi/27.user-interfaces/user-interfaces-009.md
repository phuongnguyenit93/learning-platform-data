# Xử lý safe area, cảm ứng và thay đổi tỉ lệ màn hình

> **Chương:** Giao diện người dùng  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **safe area** là gì và phân biệt nó với độ phân giải, tỉ lệ màn hình, `Canvas Scaler` và **camera viewport**.
2. Chuyển `Screen.safeArea` từ tọa độ pixel màn hình thành **anchor chuẩn hóa** cho `RectTransform` trong Canvas toàn màn, không nhân sai hệ số scale.
3. Tổ chức **nền full-bleed** và **nội dung tương tác nằm trong safe area** bằng các container riêng, phù hợp màn hình có notch, camera cutout, góc bo hoặc thanh hệ thống.
4. Thiết kế UI responsive bằng anchors, layout groups, `Canvas Scaler` và một số breakpoint rõ ràng cho portrait/landscape.
5. Xử lý chạm, kéo, vuốt và nhiều ngón tay thông qua `EventSystem`, `GraphicRaycaster`, `PointerEventData`, biết cách chọn **Legacy Input Manager** hoặc **Input System** mới.
6. Viết C# để cập nhật safe area khi kích thước/hướng màn hình thay đổi, quản lý một gesture vuốt và xử lý vòng đời touch.
7. Kiểm thử layout, hit target, thao tác chạm, safe area và chi phí UI trên Device Simulator, Game View và bản build thiết bị đích.

## 1. Ba bài toán phải giải quyết đồng thời

Một HUD được thiết kế cho màn hình 16:9 có thể gặp ba lỗi khác nhau trên điện thoại: nút Pause bị che bởi camera cutout, thanh kỹ năng vượt khỏi màn hình dọc, và vùng chạm trên nút vẫn nhỏ dù hình đã được phóng lớn. Chúng cần những giải pháp **khác nhau**, không thể chỉ kéo to Canvas.

| Vấn đề | Đặc điểm | Cơ chế chính trong Unity |
| --- | --- | --- |
| **Safe area** | Một phần màn hình không an toàn cho nội dung quan trọng vì cutout, góc bo hoặc hệ thống UI. | `Screen.safeArea` và container `RectTransform` phù hợp. |
| **Aspect ratio/resolution** | Màn 20:9, 16:9, 4:3, portrait/landscape có vùng bố cục khác nhau. | `Canvas Scaler`, anchors, layout groups, breakpoint. |
| **Touch/input** | Người dùng chạm, kéo, nhấn giữ, vuốt; có thể chạm nhiều điểm cùng lúc. | `EventSystem`, UI Input Module, `GraphicRaycaster`, pointer events. |

```mermaid
flowchart TD
    S[Screen: pixel dimensions + safeArea] --> R[SafeAreaPanel: anchors]
    R --> L[Responsive layout: HUD / buttons]
    C[Canvas Scaler] --> L
    I[EventSystem + input module] --> P[PointerEventData]
    P --> U[Button / swipe area / ScrollRect]
    L --> V[UI hiển thị và có thể chạm]
    U --> G[Gameplay: yêu cầu pause / attack / inventory]
```

**Một nguồn sở hữu cho mỗi trách nhiệm:** container safe area quản lý anchors/offset của chính nó; layout groups quản lý kích thước/vị trí con; hệ input chuyển hành động người chơi; gameplay quyết định hậu quả. Tránh để một script camera, một script UI và một `LayoutGroup` cùng ghi vào một `RectTransform`.

### Khung ví dụ xuyên suốt

Giả sử game Unity 2D/3D có `Canvas` HUD, nút Pause ở phía trên, thanh máu bên trái, nút Attack/Jump ở góc dưới phải và một màn Inventory có thể vuốt đổi trang. Nền màn hình được phép kéo tới mép ngoài, còn **các nút phải nằm trong safe area**.

Mã bài học dùng **uGUI** (`UnityEngine.UI`, `EventSystem`). Nếu dự án dùng **UI Toolkit**, giao diện layout/event và cách xử lý safe area khác; vẫn áp dụng nguyên tắc về vùng an toàn, responsive và test thiết bị, nhưng không thể gắn nguyên script `RectTransform` lên `VisualElement`.

## 2. `Screen.safeArea` có hệ tọa độ nào?

Unity trả về `Screen.safeArea` dưới dạng `Rect` **theo pixel của vùng màn hình ứng dụng**, gốc tọa độ ở **góc dưới bên trái**. Các thành phần:

- `xMin`, `yMin`: mép trái và mép dưới an toàn.
- `xMax`, `yMax`: mép phải và mép trên an toàn.
- `Screen.width`, `Screen.height`: kích thước vùng hiển thị ứng dụng đang được render; **không dùng `Screen.currentResolution`** để suy safe area của cửa sổ Game View.

Với Canvas toàn màn và `RectTransform` có **parent phủ đúng màn hình**, chuyển sang anchors theo công thức:

\[
\begin{aligned}
anchorMin &= \left(\frac{xMin}{Screen.width},\frac{yMin}{Screen.height}\right)\\
anchorMax &= \left(\frac{xMax}{Screen.width},\frac{yMax}{Screen.height}\right)
\end{aligned}
\]

Đây là tỉ số **không đơn vị** trong đoạn 0–1; chúng **không phải pixel Canvas** hay đơn vị thế giới. Vì vậy không cần chia thêm `Canvas.scaleFactor` khi gán anchor cho container đang stretch trong full-screen parent.

### Hai ví dụ tính độc lập

| Màn hình giả định | `Screen.safeArea` (x, y, width, height), pixel | Anchor Min | Anchor Max |
| --- | --- | --- | --- |
| **Portrait 1080×2400** | `(0, 80, 1080, 2240)` | `(0, 0.0333)` | `(1, 0.9667)` |
| **Landscape 2400×1080** | `(60, 0, 2280, 1080)` | `(0.025, 0)` | `(0.975, 1)` |

Ở ví dụ portrait, inset dưới **80 px**, mép an toàn trên là `80 + 2240 = 2320`, nên inset trên cũng **80 px**. Ở landscape, vùng an toàn không bao phủ 60 px ở **mỗi bên**, nhưng không có inset theo chiều dọc.

**Những số này là dữ liệu bài tập, không phải thông số thật của mọi điện thoại.** Cutout có thể ở một phía, safe area có thể thay đổi khi xoay máy hoặc khi hiển thị/thay đổi thanh hệ thống. Không hard-code các giá trị inset cho từng tên thiết bị.

### Các giả định bắt buộc

Công thức anchor ở trên đúng khi container safe area là **con trực tiếp hoặc thuộc một chuỗi parent có vùng phủ đúng toàn màn**, với tỉ lệ/toạ độ màn không bị thay bởi viewport nhỏ, offset hay scale tùy ý. Với **World Space Canvas**, split-screen camera, `RenderTexture`, hoặc một parent đã có margins/crop, không thể áp nguyên pixel màn hình vào anchors của parent ấy rồi mong đúng: phải đổi tọa độ vào hệ local của parent/camera hoặc thiết kế container toàn màn riêng.

## 3. Cấu trúc Canvas để nền vẫn phủ màn nhưng nút không bị che

Một hierarchy uGUI thông dụng:

```text
Canvas (Screen Space - Overlay, full screen)
├─ FullBleedBackground        ← nền có thể kéo dưới cutout
├─ SafeAreaPanel              ← RectTransform do SafeAreaFitter quản lý
│  ├─ TopBar                  ← Pause, tiền/vật phẩm, nhiệm vụ
│  ├─ HealthBar               ← thanh máu
│  ├─ ActionButtons           ← Attack, Jump, Skill
│  └─ InventoryPanel          ← nút/gesture chuyển trang
└─ OverlayEffects             ← hiệu ứng toàn màn, tùy thiết kế
```

**Thiết lập ban đầu:**

1. Đặt Canvas ở chế độ **Screen Space - Overlay** để kiểm thử đơn giản. Có thể dùng Screen Space - Camera nếu camera UI **phủ đúng toàn vùng màn**, nhưng phải kiểm tra camera viewport.
2. `FullBleedBackground` anchors stretch toàn màn `(0,0)` đến `(1,1)`, offsets bằng 0; không đưa hình nền vào `SafeAreaPanel` nếu muốn không xuất hiện khoảng hở màu nền tại cutout.
3. Đặt `SafeAreaPanel` dưới parent **full-stretch toàn màn**; gắn script ở mục 4. **Không thêm LayoutGroup hoặc ContentSizeFitter trực tiếp lên cùng RectTransform** vì chúng có thể tranh quyền kích thước với script safe area.
4. Đặt các nút HUD trong `SafeAreaPanel`; dùng anchors hoặc layout groups để nút thật sự nằm gọn trong panel, không đặt vị trí cố định bằng pixel tuyệt đối từ góc màn cũ.
5. Với vùng notch, chỉ **nội dung cần đọc/chạm** phải nằm trong safe area; hình nền, particle trang trí hoặc vignette có thể tràn ra toàn màn tùy yêu cầu nghệ thuật.

**Phân biệt Safe Area với Padding:** safe area tránh vùng hệ thống có thể che nội dung, còn padding 16–32 đơn vị Canvas cho nút khỏi sát viền là quyết định UX. Thông thường thêm padding bằng một container con hoặc LayoutGroup sau khi đã áp safe area; không cộng cùng một inset hai lần.

## 4. Mã C#: tự cập nhật safe area khi đổi hướng màn hình

Tách phép toán thuần dữ liệu khỏi MonoBehaviour giúp kiểm thử được ngay cả khi Editor đang chạy trên máy không có notch.

Tạo file **`UiSafeAreaMath.cs`**:

```csharp
using System;
using UnityEngine;

public static class UiSafeAreaMath
{
    public static void ToAnchors(
        Rect safePixels, int screenWidth, int screenHeight,
        out Vector2 minAnchor, out Vector2 maxAnchor)
    {
        if (screenWidth <= 0)
            throw new ArgumentOutOfRangeException(nameof(screenWidth));
        if (screenHeight <= 0)
            throw new ArgumentOutOfRangeException(nameof(screenHeight));

        minAnchor = new Vector2(
            Mathf.Clamp01(safePixels.xMin / screenWidth),
            Mathf.Clamp01(safePixels.yMin / screenHeight));
        maxAnchor = new Vector2(
            Mathf.Clamp01(safePixels.xMax / screenWidth),
            Mathf.Clamp01(safePixels.yMax / screenHeight));
    }
}
```

Tạo file **`SafeAreaFitter.cs`**, gắn vào **`SafeAreaPanel`** dưới Canvas toàn màn:

```csharp
using UnityEngine;

[RequireComponent(typeof(RectTransform))]
public sealed class SafeAreaFitter : MonoBehaviour
{
    [SerializeField] private bool applyHorizontal = true;
    [SerializeField] private bool applyVertical = true;

    private RectTransform panel;
    private Rect previousSafeArea;
    private int previousWidth = -1;
    private int previousHeight = -1;

    private void Awake()
    {
        panel = GetComponent<RectTransform>();
    }

    private void OnEnable()
    {
        // Luôn áp lại khi object được bật, kể cả khi safe area không đổi.
        previousWidth = -1;
        Refresh();
    }

    private void Update()
    {
        // Xử lý cả xoay màn, thay cửa sổ và system UI inset thay đổi.
        Refresh();
    }

    private void Refresh()
    {
        int width = Screen.width;
        int height = Screen.height;
        if (width <= 0 || height <= 0) return;

        Rect safe = Screen.safeArea;
        if (width == previousWidth &&
            height == previousHeight &&
            safe.Equals(previousSafeArea))
            return;

        UiSafeAreaMath.ToAnchors(
            safe, width, height, out Vector2 min, out Vector2 max);

        if (!applyHorizontal)
        {
            min.x = 0f;
            max.x = 1f;
        }
        if (!applyVertical)
        {
            min.y = 0f;
            max.y = 1f;
        }

        panel.anchorMin = min;
        panel.anchorMax = max;
        panel.offsetMin = Vector2.zero;
        panel.offsetMax = Vector2.zero;

        previousSafeArea = safe;
        previousWidth = width;
        previousHeight = height;
    }
}
```

### Cách dùng và những điều cần tránh

1. Trong `Canvas`, tạo `SafeAreaPanel` có **parent phủ toàn bộ màn**, anchors của parent stretch và offsets bằng 0.
2. Gắn `SafeAreaFitter` cho panel; để `Apply Horizontal` và `Apply Vertical` bật khi các vùng cutout có thể nằm ở cả bốn cạnh.
3. Chuyển `TopBar`, `ActionButtons` và những nút có tương tác vào panel này. Nền trang trí nằm ngoài panel.
4. Chạy Game View hoặc Device Simulator. Kiểm tra khi xoay máy, màn đổi kích thước hoặc thanh hệ thống thay đổi thì `SafeAreaPanel` tự cập nhật anchors.

Script chỉ thực hiện phép so sánh `Rect`/kích thước mỗi frame; **chỉ sửa RectTransform khi có thay đổi** nhằm tránh yêu cầu tái bố cục UI liên tục. Đó là lựa chọn đơn giản và ổn định hơn việc chỉ nghe `Screen.orientation`, vì auto-rotation và safe area có thể cập nhật ở thời điểm khác nhau.

**Giới hạn chủ ý:** hai cờ `applyHorizontal/applyVertical` là cấu hình Inspector lúc chạy/bật panel. Nếu thay chúng bằng code khi kích thước màn không đổi, cần chủ động gọi phương thức refresh hoặc bật lại component để tính lại; bản demo không cung cấp API thay cờ khi runtime. Với Canvas World Space, viewport không full-screen hoặc một parent đã bị co lại, dùng phép biến đổi tọa độ tương ứng thay vì áp trực tiếp công thức normalized screen anchors.

### Safe area chỉ mô tả một vùng chữ nhật

`Screen.safeArea` là **một `Rect`**, không phải danh sách chi tiết hình học của mọi camera cutout/góc bo. Nó thường đủ để đặt HUD tránh vùng che khuất, nhưng không biểu diễn mọi hình dạng bất quy tắc. Với thiết kế có những nội dung đặc biệt sát cạnh, phải kiểm tra thêm trên thiết bị thật hoặc dùng các API màn hình/cutout thích hợp với nền tảng và phiên bản nếu ứng dụng cần.

## 5. Canvas Scaler, anchors và breakpoint responsive

`SafeAreaFitter` chỉ nói **panel được phép chiếm vùng nào**; nó không tự bố trí nút trong panel. Ví dụ một cụm bốn nút sắp ngang trên điện thoại landscape có thể cần hai hàng ở portrait.

### Thiết lập Canvas Scaler

Với uGUI, điểm bắt đầu thường là:

- `Canvas Scaler > UI Scale Mode = Scale With Screen Size`.
- Chọn **Reference Resolution** phản ánh thiết kế mẫu. Ví dụ game ưu tiên portrait dùng `1080×1920`; game ưu tiên landscape dùng `1920×1080`.
- `Screen Match Mode = Match Width Or Height`: chọn thiên về chiều rộng hay chiều cao theo thiết kế, không mặc định `Match = 0.5` luôn tối ưu. Các cách `Expand`/`Shrink` có ý nghĩa riêng và phải kiểm tra bố cục thực.
- Dùng **anchors/pivot** cho nút Pause sát góc trên của SafeAreaPanel, thanh máu bám cạnh hợp lý và nút thao tác bám góc dưới; không đặt một `anchoredPosition` cố định tính từ gốc màn rồi dùng ở mọi aspect.
- Dùng **Horizontal/Vertical/Grid Layout Group** để kiểm soát khoảng cách, tự sắp xếp con; tránh đặt `Content Size Fitter` và một Layout Group tranh nhau kích thước **trên cùng đối tượng**.

**Không nhân inset hai lần:** `Screen.safeArea` ở pixel màn đã được đổi sang **anchor fraction**; khi `Canvas Scaler` phóng nội dung, layout chạy trong safe panel. Nếu lại lấy inset pixel chia `Canvas.scaleFactor` rồi cộng vào `anchoredPosition` của nút con, rất dễ tạo khoảng trống gấp đôi.

### Một breakpoint đơn giản cho cụm nút

Thay vì định vị riêng từng nút qua nhiều `if (Screen.width > ...)`, để `GridLayoutGroup` sở hữu vị trí con và chỉ đổi **số cột** khi vùng chứa hẹp theo tỉ lệ.

Tạo file **`ResponsiveActionGrid.cs`**, gắn vào GameObject có `GridLayoutGroup`:

```csharp
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(RectTransform))]
[RequireComponent(typeof(GridLayoutGroup))]
public sealed class ResponsiveActionGrid : MonoBehaviour
{
    [SerializeField, Min(1)] private int narrowColumns = 2;
    [SerializeField, Min(1)] private int wideColumns = 4;
    [SerializeField, Min(0.1f)] private float narrowAspectThreshold = 1f;

    private RectTransform rect;
    private GridLayoutGroup grid;

    private void Awake()
    {
        rect = GetComponent<RectTransform>();
        grid = GetComponent<GridLayoutGroup>();
    }

    private void OnEnable()
    {
        ApplyColumns();
    }

    private void OnRectTransformDimensionsChange()
    {
        // Callback có thể đến trong lúc component đang khởi tạo.
        if (!isActiveAndEnabled || rect == null || grid == null)
            return;

        ApplyColumns();
    }

    private void ApplyColumns()
    {
        Vector2 size = rect.rect.size;
        if (size.x <= 0f || size.y <= 0f) return;

        float aspect = size.x / size.y;
        int columns = aspect < narrowAspectThreshold
            ? narrowColumns : wideColumns;

        grid.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
        if (grid.constraintCount != columns)
            grid.constraintCount = columns;
    }
}
```

Ở ví dụ, một vùng `ActionGrid` có aspect **0.7** dùng **2 cột**, còn vùng có aspect **1.5** dùng **4 cột**. Đây là breakpoint **theo chính vùng chứa**, không nhất thiết trùng `Screen.width/Screen.height`; nếu vùng action chỉ chiếm một phần nhỏ của landscape, hãy điều chỉnh ngưỡng hoặc thiết kế hai layout variant.

**Grid không tự giải quyết mọi kích thước:** `GridLayoutGroup.cellSize`, `spacing`, `padding`, min/max width và số nút phải phù hợp với vùng chứa để không tràn. Nếu bố cục portrait và landscape khác cấu trúc đáng kể (thứ tự nút, cột thông tin, nhóm menu), nên dùng **hai prefab/variant layout** hoặc một bố cục có các container chuyên biệt thay vì cố ép mọi thứ vào một grid.

## 6. Nhận touch đúng cách: EventSystem và input backend

Trong uGUI, các thành phần như `Button`, `ScrollRect` hoặc một `MonoBehaviour` triển khai `IPointerDownHandler` nhận sự kiện thông qua **EventSystem** và bộ input UI. Điều này cho phép cùng logic tương tác hoạt động từ chuột trong Editor và touch trên mobile mà không cần tự kiểm tra `Input.touchCount` trong mỗi UI component.

```mermaid
flowchart LR
    T[Touch / Mouse / Pen] --> M[UI Input Module]
    M --> E[EventSystem]
    E --> R[GraphicRaycaster trên Canvas]
    R --> P[UI element được raycast]
    P --> D[PointerDown / Drag / PointerUp]
    D --> A[Gameplay command / UI page change]
```

### Thiết lập đầu vào theo project

| Hệ nhập liệu | Thành phần thường dùng | Lưu ý |
| --- | --- | --- |
| **Input Manager (Old)** | `StandaloneInputModule` trên `EventSystem`, `Input` legacy cho gameplay cần thiết. | Dùng khi `Active Input Handling` cho phép Legacy Input Manager. |
| **Input System mới** | `InputSystemUIInputModule` và UI Actions phù hợp (`Point`, `Click`, `Move`, `Submit`, `Cancel`, v.v.). | Kiểm tra package `com.unity.inputsystem`, action bindings và EventSystem. |
| **Both** | Chọn **một hệ UI input module chủ đạo** để tránh một lần chạm kích hoạt hai lần. | Không đặt hai module đang xử lý cùng pointer trên một EventSystem mà không hiểu quy tắc. |

Đường dẫn thiết lập và action mặc định có thể khác theo phiên bản Unity/Input System. Trước khi thử touch, kiểm tra:

1. Scene chỉ có **EventSystem** đang được sử dụng theo thiết kế và **UI Input Module đúng backend**.
2. Canvas có **`GraphicRaycaster`**, còn UI Image/Button đích có **Raycast Target** thích hợp.
3. Không có panel trang trí trong suốt nhưng vẫn nhận raycast, vô tình chặn mọi nút phía dưới. `CanvasGroup.blocksRaycasts`/`interactable` của các panel cha cũng có thể ảnh hưởng.
4. `Button` và `ScrollRect` còn `interactable`; những nhóm bị disable không che vùng tương tác quan trọng.
5. Nếu game có UI **Screen Space - Camera** hoặc **World Space**, camera dùng để raycast và thứ tự sorting phải đúng với Canvas, không giả định luôn có camera giống Overlay.

**Không nhầm touch trên UI với chạm vào vật thể 2D.** `GraphicRaycaster` chủ yếu xử lý `Graphic` trong Canvas; chạm đối tượng có `Collider2D` cần đường Physics2D/camera raycasting riêng, ví dụ `Physics2DRaycaster` cho EventSystem phù hợp hoặc truy vấn Physics2D có kiểm tra UI đã nhận touch trước.

## 7. Xử lý chạm và vuốt bằng `PointerEventData`

Một thao tác vuốt khác nhấn nút ở **khoảng dịch chuyển** và **thời gian**. Với màn Inventory, ta có thể quy định: một lần chạm di chuyển ít nhất **8% cạnh ngắn màn hình** trong tối đa **0,6 giây** thì là swipe. Dùng `Time.unscaledTime` để vẫn đo đúng thời gian thao tác khi gameplay tạm dừng (`Time.timeScale = 0`).

Tạo file **`UiSwipeArea.cs`**, gắn lên một UI `Image`/Panel có bật **Raycast Target**. Đặt vùng này là **khu vực vuốt dành riêng**, không phủ lên các nút Attack, Pause hoặc nội dung ScrollRect cần kéo.

```csharp
using System;
using UnityEngine;
using UnityEngine.EventSystems;

public sealed class UiSwipeArea : MonoBehaviour,
    IPointerDownHandler, IPointerUpHandler, IDragHandler
{
    [SerializeField, Range(0.01f, 0.3f)]
    private float minDistanceFraction = 0.08f;
    [SerializeField, Min(0.05f)]
    private float maxSwipeSeconds = 0.6f;

    // Delta theo pixel màn: trái/phải/lên/xuống.
    public event Action<Vector2> Swiped;

    private bool tracking;
    private int trackedPointerId;
    private Vector2 startScreenPosition;
    private float startedAt;

    public void OnPointerDown(PointerEventData eventData)
    {
        // Chỉ theo dõi một pointer tại một thời điểm trong ví dụ này.
        if (tracking ||
            eventData.button != PointerEventData.InputButton.Left)
            return;

        tracking = true;
        trackedPointerId = eventData.pointerId;
        startScreenPosition = eventData.position;
        startedAt = Time.unscaledTime;
    }

    public void OnDrag(PointerEventData eventData)
    {
        // Nhận drag để UI module giữ luồng drag của khu vực này.
        // Không kích hoạt nhiều lần khi ngón tay vẫn đang di chuyển.
    }

    public void OnPointerUp(PointerEventData eventData)
    {
        if (!tracking || eventData.pointerId != trackedPointerId)
            return;

        tracking = false;

        float elapsed = Time.unscaledTime - startedAt;
        Vector2 delta = eventData.position - startScreenPosition;
        float threshold = minDistanceFraction *
            Mathf.Min(Screen.width, Screen.height);

        if (elapsed <= maxSwipeSeconds &&
            delta.sqrMagnitude >= threshold * threshold)
        {
            Swiped?.Invoke(delta);
        }
    }

    private void OnDisable()
    {
        tracking = false;
    }

    private void OnApplicationPause(bool paused)
    {
        if (paused) tracking = false;
    }
}
```

### Vì sao mẫu này không tự gây ra nhiều sự kiện?

- `trackedPointerId` xác định đúng **ngón tay/chuột đã bắt đầu**; `PointerUp` của một ngón thứ hai không kết thúc gesture của ngón đầu.
- `OnDrag` không phát gameplay action: **mỗi lượt vuốt hợp lệ chỉ phát một lần khi nhả**.
- `Time.unscaledTime` không dừng khi game pause; có thể vuốt UI Inventory mở trong menu tạm dừng.
- Khi UI disable hoặc ứng dụng bị pause, script bỏ trạng thái chạm đang dang dở; không giữ một pointer cũ sang màn khác.
- Ngưỡng `0.08 × min(width, height)` thay đổi theo kích thước màn; đây là **tỉ lệ hình học**, không phải kích thước vật lý cố định. Muốn UX chính xác trên nhiều mật độ màn, kiểm tra trên thiết bị và cân nhắc cơ chế chuyển đơn vị đáng tin thay vì mặc định `Screen.dpi` luôn đúng.

**Giới hạn:** ví dụ chỉ theo dõi **một pointer**, không xử lý pinch hai ngón, double tap, hold liên tục hoặc scroll inertia. Với multi-touch thực thụ, phải quản lý nhiều pointer ID/trạng thái độc lập, hoặc dùng Touch/EnhancedTouch của Input System phù hợp. Đồng thời cần giải quyết xung đột giữa swipe và `ScrollRect`/Button bằng vùng tương tác hoặc quy tắc ưu tiên rõ ràng.

### Ví dụ: vuốt để đổi trang Inventory

Tạo file **`InventorySwipePager.cs`**:

```csharp
using UnityEngine;

public sealed class InventorySwipePager : MonoBehaviour
{
    [SerializeField] private UiSwipeArea swipeArea;
    [SerializeField] private GameObject[] pages;
    private int pageIndex;

    private void OnEnable()
    {
        if (swipeArea != null) swipeArea.Swiped += OnSwiped;
        ShowPage();
    }

    private void OnDisable()
    {
        if (swipeArea != null) swipeArea.Swiped -= OnSwiped;
    }

    private void OnSwiped(Vector2 delta)
    {
        if (pages == null || pages.Length == 0) return;
        if (Mathf.Abs(delta.x) <= Mathf.Abs(delta.y)) return;

        int step = delta.x < 0f ? 1 : -1;
        pageIndex = Mathf.Clamp(
            pageIndex + step, 0, pages.Length - 1);
        ShowPage();
    }

    private void ShowPage()
    {
        if (pages == null) return;
        for (int i = 0; i < pages.Length; i++)
            if (pages[i] != null)
                pages[i].SetActive(i == pageIndex);
    }
}
```

Đặt `UiSwipeArea` **ngoài các `pages` bị bật/tắt**, để chuyển trang không vô tình disable chính nguồn gesture. Trượt trái (`delta.x < 0`) tới trang sau, trượt phải tới trang trước; các trang chỉ được bật một trang cùng lúc. Khi menu Inventory bị disable, event được unsubscribe; khi mở lại, `ShowPage` hiển thị đúng trang đang chọn.

**Lưu ý UX:** đừng đặt một Image trong suốt với `Raycast Target = true` phủ **mọi nút của Inventory** vì nó sẽ nhận hit thay các Button phía dưới. Vùng vuốt nên là phần nội dung trống/dành riêng hoặc dùng một bộ điều phối gesture tương thích với ScrollRect/GraphicRaycaster của màn.

## 8. Vùng chạm, tọa độ pointer và thao tác đa thiết bị

Hình hiển thị của một nút và **vùng có thể chạm** không nhất thiết bằng nhau. Một icon 24×24 đơn vị layout có thể cần một nút nền lớn hơn để người dùng chạm chính xác. Không có một con số **pixel Unity** cố định tương ứng kích thước vật lý giống nhau trên mọi điện thoại, vì DPI, scale và kích thước màn khác nhau.

### Các quy tắc UI cần giữ

- **Target đủ lớn:** tăng `RectTransform`/graphic nhận raycast hoặc khoảng chạm quanh icon thay vì chỉ phóng texture; kiểm tra bằng ngón tay thật, không chỉ chuột.
- **Khoảng cách giữa các nút:** tách Attack/Jump/Pause đủ xa để giảm bấm nhầm; kiểm tra khi thiết bị đang được cầm bằng hai tay.
- **Phản hồi:** khi pointer down, button có thể đổi trạng thái hình ảnh/âm thanh/haptic theo thiết kế; khi bị disable hoặc bị mất focus, trạng thái “đang nhấn” phải được kết thúc hợp lệ.
- **Đọc được và tiếp cận:** chữ ở HUD cần tương phản đủ, hỗ trợ font/localization dài hơn, kích thước phù hợp; gamepad/keyboard vẫn cần navigation/Submit/Cancel khi hỗ trợ.
- **Không khóa UX vào một hướng:** nếu ứng dụng cho phép đổi portrait/landscape, kiểm tra cả vùng chạm và khả năng đọc nội dung khi không gian thu hẹp.

### `PointerEventData.position` là screen position

`PointerEventData.position` mang vị trí pointer **theo tọa độ màn hình**; nó **không** tự trở thành vị trí local của một `RectTransform`. Khi cần thả vật phẩm vào một slot UI, có thể chuyển đổi bằng:

```csharp
// targetRect: RectTransform của vùng UI đích.
// eventData: PointerEventData được truyền tới callback.
if (RectTransformUtility.ScreenPointToLocalPointInRectangle(
    targetRect,
    eventData.position,
    eventData.pressEventCamera,
    out Vector2 localPoint))
{
    // localPoint ở hệ local của targetRect.
    // Muốn biết pointer nằm trong hình chữ nhật,
    // vẫn cần kiểm tra phạm vi / raycast phù hợp.
}
```

Trong **Screen Space - Overlay**, camera đối số thường là `null`; với UI **Screen Space - Camera** hoặc **World Space**, phải dùng camera do hệ UI/pointer cung cấp. Hàm chuyển lên mặt phẳng RectTransform không đồng nghĩa điểm luôn **nằm trong biên hình chữ nhật**; cần `RectangleContainsScreenPoint` hoặc kiểm tra local bounds nếu nghiệp vụ yêu cầu.

Với game world 2D, chạm lên Sprite có `Collider2D` phải được xử lý qua **camera world, Physics2D và chính sách chặn UI**. Nếu đang mở Inventory phủ màn, gameplay không nên đồng thời hiểu cú vuốt qua UI thành lệnh nhảy/bắn ở thế giới. Tránh chuyển tọa độ touch bằng cách cộng/trừ safe area thủ công khi hệ raycast UI đã xử lý đúng viewport và Canvas.

### Cảm ứng nhiều điểm

Một người chơi có thể vừa giữ **Joystick ảo** bên trái vừa chạm **Attack** bên phải. Nếu toàn bộ game dùng một biến toàn cục kiểu `isTouching`, ngón thứ hai dễ hủy lệnh của ngón đầu. Với UI, mỗi control cần lưu **pointerId sở hữu lượt chạm** hoặc dùng hệ input/action phù hợp để theo dõi nhiều touch.

Trong `UiSwipeArea`, chính sách là **chỉ nhận một ngón tay tại một thời điểm** vì một trang Inventory không cần pinch. Hệ joystick cần theo dõi pointer riêng của joystick; thao tác pinch zoom cần **hai vị trí pointer và thay đổi khoảng cách giữa chúng**, không thể dùng nguyên mẫu swipe đơn điểm.

**Không trộn backend thiếu kiểm soát:** nếu đã dùng `InputSystemUIInputModule`, `PointerEventData` được sinh theo cơ chế của module đó. Không nên vừa đọc `Input.GetTouch(i)` theo Legacy vừa tự coi pointer IDs từ Input System là cùng một giá trị; xác minh đúng API/module thực tế.

## 9. Đổi hướng màn hình, kích thước cửa sổ và vòng đời scene

**Orientation** không chỉ thay `Screen.width/height`: một số thiết bị xoay làm camera cutout đổi phía, system bars thay đổi, UI layout co lại và ngón tay đang kéo bị ngắt giữa chừng.

Một luồng xử lý phù hợp:

1. **Màn hình/OS thay đổi:** Unity cập nhật kích thước và safe area theo hệ thống.
2. **`SafeAreaFitter` phát hiện khác biệt:** tính anchors mới cho `SafeAreaPanel`, không tự scale từng nút bằng pixel màn.
3. **RectTransform/layout cập nhật:** `ResponsiveActionGrid` nhận kích thước container thay đổi và chuyển số cột phù hợp.
4. **Input tiếp tục theo UI module:** gesture đang bị hủy do app pause/disable không được giữ trạng thái cũ sang orientation mới.
5. **Kiểm tra camera và safe area riêng:** nếu scene game world có camera bị crop/letterbox, UI overlay và world có thể cần các phép căn chỉnh **khác nhau**.

### Những nguyên nhân làm layout vẫn sai

| Vấn đề | Vì sao xảy ra? | Cách xử lý |
| --- | --- | --- |
| Portrait có các nút chồng lên nhau | Layout vẫn giữ 4 cột và cellSize quá lớn. | Đổi breakpoint, cellSize, spacing, bố cục menu. |
| Landscape bị cắt phần sát cạnh | SafeAreaPanel không phủ đúng parent, inset ngang chưa áp. | Kiểm tra hierarchy, anchor và `Screen.safeArea`. |
| UI scale gấp đôi sau xoay | Có script nhân scaleFactor và Canvas Scaler cùng điều chỉnh. | Chỉ một cơ chế scale; safe area dùng normalized anchors. |
| Game World letterbox nhưng HUD phủ ra viền | Canvas overlay vẫn full display theo thiết kế. | Xác định HUD phải phủ full screen hay nằm trong gameplay viewport. |
| Gesture vuốt dính trạng thái sau chuyển màn | Không reset pointer khi disable/pause. | Dọn trạng thái khi screen/panel đóng hoặc app bị gián đoạn. |
| Device Simulator đúng nhưng điện thoại sai | Simulator không mô phỏng đủ system UI, scale, touch behavior. | Thử player build trên thiết bị thật và ghi lại cấu hình. |

**Đừng khóa một hướng màn hình bằng code chỉ để chữa bố cục sai** nếu yêu cầu sản phẩm là hỗ trợ cả hai hướng. Nếu game thật sự chỉ hỗ trợ landscape, cấu hình **Allowed Orientations** nhất quán trong Player Settings và vẫn kiểm tra safe area ở landscape có camera cutout trái/phải.

### Vòng đời scene và prefab

Với UI load qua **additive scenes**, Addressables hoặc prefab runtime, tránh tạo hai EventSystem xử lý cùng input nếu không cần. Khi chuyển scene, một Canvas/HUD mới có thể xuất hiện sau vài frame; `SafeAreaFitter.OnEnable` tự đọc safe area hiện tại, không phải lưu inset cũ. Event của `UiSwipeArea` được quản lý trong `OnEnable/OnDisable` ở listener để không giữ tham chiếu tới menu đã hủy.

## 10. Hiệu năng UI: cập nhật khi cần, đo trên bản build

UI có thể tốn CPU vì **layout rebuild**, **graphic rebuild**, raycasting, animation, dynamic font và overdraw. Xử lý safe area không nên trở thành nguyên nhân khiến cả Canvas phải tái bố cục liên tục.

| Hạng mục | Điều cần theo dõi | Cách giảm tải có kiểm chứng |
| --- | --- | --- |
| **SafeAreaFitter** | Bao nhiêu lần RectTransform bị đổi? | So sánh `Screen.safeArea` và kích thước màn trước khi gán anchors. |
| **LayoutGroup** | Số lần layout bị yêu cầu rebuild. | Chỉ đổi constraint/size khi breakpoint hoặc dữ liệu thật sự thay đổi. |
| **GraphicRaycaster** | Nhiều graphic nhận raycast trong cùng Canvas. | Tắt **Raycast Target** trên hình trang trí/text không tương tác khi phù hợp. |
| **ScrollRect/Inventory** | Số item, icon, nội dung được tạo khi mở trang. | Tái sử dụng item UI, cập nhật dữ liệu khi cần, cân nhắc virtualization cho danh sách dài. |
| **Canvas** | Thay một phần tử khiến toàn vùng UI phải rebuild. | Tách canvas động/tĩnh có chủ đích khi Profiler cho thấy chi phí đáng kể. |
| **Overdraw** | Nhiều ảnh full-screen trong suốt chồng nhau. | Giảm số lớp alpha/hiệu ứng phủ màn khi không cần. |
| **Thiết bị đích** | FPS/frame time, UI batching, touch latency. | Dùng Unity Profiler/Frame Debugger và thử build thực tế. |

**Không gọi `LayoutRebuilder.ForceRebuildLayoutImmediate` trong mỗi `Update` để “chắc chắn đúng”**: nó có thể tăng chi phí đáng kể và che khuất lỗi quyền sở hữu RectTransform. Thay vào đó, quan sát chu trình layout tự nhiên sau khi `SafeAreaPanel` đổi anchors hoặc sau khi breakpoint thực sự đổi.

Đo đủ cả **CPU UI**, **GPU overdraw**, bộ nhớ icon/atlas và độ trễ cảm ứng; một giao diện trông đúng ở Editor chưa đủ chứng minh nút có vùng chạm tốt trên điện thoại có notch.

## 11. Kiểm thử phép tính safe area bằng NUnit

Phần chuyển đổi từ pixel màn sang anchor là hàm C# tách khỏi scene, nên có thể kiểm thử bằng **Unity Test Framework — Edit Mode** ngay cả khi máy tính không có notch. Đặt file test trong assembly có tham chiếu mã gameplay:

Tạo **`UiSafeAreaMathTests.cs`**:

```csharp
using System;
using NUnit.Framework;
using UnityEngine;

public sealed class UiSafeAreaMathTests
{
    [Test]
    public void Portrait_InsetTopAndBottom()
    {
        var safe = new Rect(0f, 80f, 1080f, 2240f);
        UiSafeAreaMath.ToAnchors(
            safe, 1080, 2400, out Vector2 min, out Vector2 max);

        Assert.That(min.x, Is.EqualTo(0f).Within(0.0001f));
        Assert.That(min.y,
            Is.EqualTo(80f / 2400f).Within(0.0001f));
        Assert.That(max.x, Is.EqualTo(1f).Within(0.0001f));
        Assert.That(max.y,
            Is.EqualTo(2320f / 2400f).Within(0.0001f));
    }

    [Test]
    public void Landscape_InsetLeftAndRight()
    {
        var safe = new Rect(60f, 0f, 2280f, 1080f);
        UiSafeAreaMath.ToAnchors(
            safe, 2400, 1080, out Vector2 min, out Vector2 max);

        Assert.That(min.x, Is.EqualTo(0.025f).Within(0.0001f));
        Assert.That(max.x, Is.EqualTo(0.975f).Within(0.0001f));
        Assert.That(min.y, Is.EqualTo(0f).Within(0.0001f));
        Assert.That(max.y, Is.EqualTo(1f).Within(0.0001f));
    }

    [Test]
    public void InvalidScreenDimensions_AreRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            UiSafeAreaMath.ToAnchors(
                new Rect(0, 0, 100, 100), 0, 100,
                out _, out _));
    }
}
```

**Phạm vi kiểm thử:** các test chứng minh **toán chuẩn hóa**, không chứng minh Canvas hierarchy có parent full screen, UI được raycast đúng, layout có vùng chạm phù hợp hay hệ điều hành cung cấp safe area chính xác. Những phần này cần test trên **scene thật**, trong **Device Simulator** và trên thiết bị đích.

## 12. Bài thực hành: HUD mobile và Inventory có thể vuốt

**Tình huống:** tạo một scene Unity có HUD dùng được cả portrait và landscape. Nền có thể phủ toàn màn, nút Pause/Attack/Jump phải ở vùng an toàn, bốn action buttons tự đổi cách sắp xếp khi vùng chứa thu hẹp, và một Inventory đổi trang bằng swipe.

### Dữ kiện bài tập

| Ca thử **độc lập** | Kích thước màn | Safe area (x, y, w, h) |
| --- | --- | --- |
| **A — Portrait** | **1080×2400 px** | `(0, 80, 1080, 2240)` |
| **B — Landscape** | **2400×1080 px** | `(60, 0, 2280, 1080)` |
| **C — Desktop 16:9** | **1920×1080 px** | `(0, 0, 1920, 1080)` |
| **D — Tablet 4:3** | **2048×1536 px** | `(0, 0, 2048, 1536)` |

Đây là dữ kiện **giả lập để tính/test**, không coi là thông số thật của bất kỳ dòng điện thoại nào. Với gesture, dùng `minDistanceFraction = 0.08` và `maxSwipeSeconds = 0.6`. Với `ResponsiveActionGrid`, dùng `narrowColumns = 2`, `wideColumns = 4`, `narrowAspectThreshold = 1`.

### Phần A — Tạo HUD responsive

1. Tạo Canvas **Screen Space - Overlay** và EventSystem; chọn UI Input Module đúng backend của project. Đặt Canvas Scaler ở **Scale With Screen Size**, ví dụ `Reference Resolution = 1080×1920` nếu bản thiết kế ưu tiên portrait.
2. Tạo `FullBleedBackground` full-stretch với một Image nền. Bên cạnh nó, tạo `SafeAreaPanel` với parent full-stretch màn, gắn `SafeAreaFitter`.
3. Đưa `TopBar`, `PauseButton`, `HealthBar` và `ActionGrid` vào `SafeAreaPanel`. Đảm bảo TopBar neo vào góc **trên** của panel, ActionGrid neo góc **dưới**, chừa padding hợp lý.
4. Tạo bốn nút `Attack`, `Jump`, `Skill`, `Interact` bên trong `ActionGrid`; gắn `GridLayoutGroup` và `ResponsiveActionGrid`. Chọn `cellSize`, `spacing` và vùng chứa đủ lớn để không tràn.
5. Dùng Device Simulator hoặc Game View để quan sát cả bốn ca A/B/C/D. Nếu có thiết bị với cutout thật, thử trực tiếp và kiểm tra các góc.

### Phần B — Làm một màn Inventory có swipe

1. Tạo `InventoryPanel` trong SafeAreaPanel, có hai trang `Page1`, `Page2`. Đặt chúng trong danh sách `pages` của `InventorySwipePager`.
2. Đặt `UiSwipeArea` trên một vùng nội dung có raycast phù hợp, **không phủ lên Button/ScrollRect**. Gán nó cho `InventorySwipePager`.
3. Trên điện thoại, vuốt **trái** nhanh để sang `Page2`, vuốt **phải** nhanh để quay về `Page1`. Trên Editor, thao tác chuột trái kéo có thể dùng để thử luồng pointer sơ bộ.
4. Thử vuốt rất ngắn, vuốt quá chậm hoặc kéo dọc: hai trang không được chuyển ngoài ý muốn.
5. Thử hai ngón chạm gần nhau: vùng swipe mẫu chỉ theo dõi **một pointer**; ngón thứ hai không được hủy gesture của ngón đang sở hữu. Với gameplay joystick + attack, cần kiểm tra từng control sở hữu pointer riêng.
6. Tắt/bật Inventory hoặc đưa app về nền khi đang vuốt; không được giữ trạng thái chạm từ trước khi ứng dụng bị gián đoạn.

### Phần C — Đo và kiểm tra chất lượng

1. Khi đổi từ A sang B, ghi lại `Screen.width/height`, `Screen.safeArea`, `SafeAreaPanel.anchorMin/anchorMax` và kiểm tra nút nằm trong vùng an toàn. Phần nền vẫn phải phủ đủ màn.
2. Đặt vùng `ActionGrid` ở các tỉ lệ **0.7** và **1.5** bằng cách đổi kích thước vùng chứa trong Editor. Kiểm tra số cột đổi **2 ↔ 4**, không phải chỉ phụ thuộc tên orientation.
3. Dùng `EventSystem` và `GraphicRaycaster` để kiểm tra các nút Pause/Attack/Jump nhận touch đúng, không bị panel trong suốt chặn. Thử bấm sát góc dưới và gần mép notch.
4. Dùng Profiler/Frame Debugger quan sát số lần Layout Rebuild và raycast khi đổi màn, khi mở Inventory, khi chạm nhiều lần; không gọi force-rebuild mỗi frame để sửa lỗi.
5. Kiểm tra bản build trên điện thoại có safe area thực, độ nhạy nút với ngón tay và trạng thái khi xoay máy. Nếu dùng `World Space Canvas` hoặc split-screen, ghi nhận đây là bài toán tọa độ khác cần adapter riêng.

### Bảng tự đối chiếu số liệu

| Câu hỏi | Kết quả kỳ vọng |
| --- | --- |
| Ca A: SafeAreaPanel có bao nhiêu pixel an toàn? | **1080×2240**, inset **80 px** trên và dưới. |
| Ca A: `anchorMin.y` | `80/2400 =` **0.0333** (xấp xỉ). |
| Ca A: `anchorMax.y` | `2320/2400 =` **0.9667** (xấp xỉ). |
| Ca B: `anchorMin.x` và `anchorMax.x` | **0.025** và **0.975**. |
| Ca C/D: safe area phủ toàn màn | Anchors **(0,0)** đến **(1,1)**. |
| Vùng ActionGrid có aspect 0.7 | **2 cột**, theo breakpoint mẫu. |
| Vùng ActionGrid có aspect 1.5 | **4 cột**, theo breakpoint mẫu. |
| Ca A: ngưỡng swipe theo cạnh ngắn | `1080 × 0.08 =` **86.4 px**. |
| Ca B: ngưỡng swipe theo cạnh ngắn | `1080 × 0.08 =` **86.4 px**. |
| Vuốt ngang 120 px trong 0.4 s | Đủ điều kiện distance/time để phát `Swiped` **nếu** pointer bắt đầu và kết thúc đúng vùng nhận sự kiện. |
| Vuốt ngang 50 px trong 0.4 s | **Không phát** `Swiped`, dưới ngưỡng 86.4 px. |

**Tách biệt các ca thử:** ca A và B có safe area giả định riêng, không dùng inset portrait để áp vào landscape; test 0.7/1.5 là **aspect của vùng ActionGrid**, không phải mặc định aspect toàn màn. Các kết quả swipe còn phụ thuộc UI module/raycast và ngón tay có được nhận từ đầu hay không.

### Câu hỏi tự kiểm tra

1. `Screen.safeArea` trả về hệ tọa độ nào? Vì sao phải chia cho `Screen.width/height` trước khi gán anchors?
2. Vì sao hình nền được phép nằm ngoài safe area nhưng nút Pause không nên như vậy?
3. `Canvas Scaler` có thay thế `SafeAreaFitter` không? Vì sao?
4. Vì sao `SafeAreaPanel` cần parent full-screen khi dùng công thức normalized anchors?
5. Cảm ứng trên UI được xử lý bởi những thành phần nào trong EventSystem?
6. Vì sao không nên đặt `InputSystemUIInputModule` và `StandaloneInputModule` cùng xử lý một lượt pointer?
7. `PointerEventData.pointerId` giúp ngăn lỗi gì khi nhiều ngón tay chạm cùng lúc?
8. Tại sao ngưỡng vuốt nên dùng cả **khoảng cách** và **thời gian**?
9. Vì sao một Image alpha = 0 vẫn có thể chặn Button bên dưới?
10. Tại sao `ScreenPointToLocalPointInRectangle` không tự bảo đảm vị trí nằm bên trong RectTransform?
11. Khi đổi portrait ↔ landscape, vì sao không nên rebuild toàn bộ Canvas mỗi frame?
12. Nếu UI màn hình đúng trên Device Simulator nhưng trên điện thoại vẫn bị che, nên kiểm tra thêm gì?

**Đáp án định hướng:** (1) Pixel màn, gốc dưới trái; anchors cần tỉ số 0–1. (2) Nền là trang trí, nút là nội dung tương tác quan trọng. (3) Không; Scaler quyết định tỷ lệ UI, safe area quyết định vùng an toàn. (4) Anchors được tính theo kích thước parent. (5) Input Module → EventSystem → GraphicRaycaster → handler. (6) Có thể xử lý trùng pointer. (7) Giữ quyền sở hữu từng lượt chạm. (8) Phân biệt tap/drag dài/swipe nhanh. (9) Raycast Target độc lập alpha nhìn thấy. (10) Hàm chủ yếu đổi sang mặt phẳng local, cần kiểm tra bounds riêng. (11) Tốn CPU/layout rebuild không cần thiết. (12) Safe area thực, system UI, input backend, scale, vùng raycast và build log.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Pause nằm dưới notch. | Neo vào toàn màn thay vì SafeAreaPanel hoặc thiếu inset trên. | Đặt nút vào panel an toàn; kiểm tra safe rect và anchors. |
| Nền xuất hiện viền đen quanh cutout. | Đưa background vào SafeAreaPanel. | Cho nền full-bleed ở sibling phủ màn. |
| Khoảng trống safe area bị gấp đôi. | Vừa gán anchors chuẩn hóa vừa cộng inset pixel đã scale. | Chỉ một phương pháp tính offset, phân biệt padding UX. |
| UI bị lệch trên World Space Canvas. | Áp tọa độ pixel màn vào anchors của parent không phủ màn. | Chuyển đổi theo local canvas/camera hoặc thiết kế layer UI riêng. |
| Xoay máy nhưng nút chưa cập nhật. | Chỉ tính safe area trong Start, không theo dõi đổi kích thước/inset. | Refresh khi kích thước hoặc `Screen.safeArea` thay đổi. |
| Portrait các nút đè nhau. | CellSize/spacing vẫn thiết kế cho landscape, không có breakpoint. | Sắp xếp lại grid hoặc dùng portrait layout variant. |
| Chạm nút không phản hồi. | EventSystem/Input Module sai, thiếu GraphicRaycaster, Raycast Target tắt. | Kiểm tra backend input và Raycast Result. |
| Vùng trang trí trong suốt chặn mọi nút. | Image alpha 0 vẫn có Raycast Target. | Tắt raycast cho trang trí hoặc sắp đúng hierarchy. |
| Swipe đổi trang nhiều lần trong một cử chỉ. | Xử lý mọi Drag như một swipe. | Chỉ xác nhận khi Up hoặc có bộ nhận dạng gesture đầy đủ. |
| Ngón tay thứ hai hủy thao tác của ngón đầu. | Không theo dõi `pointerId` hoặc dùng một bool chung. | Mỗi control giữ pointer owner/trạng thái phù hợp. |
| Kéo ScrollRect cũng đổi trang ngoài ý muốn. | Hai hệ gesture cùng nhận vùng kéo. | Phân vùng tương tác/ưu tiên drag, kiểm tra event routing. |
| Bản build giật khi đổi orientation. | Rebuild layout liên tục hoặc nhiều Canvas/Graphic raycast quá lớn. | Profile UI rebuild và cập nhật chỉ khi thay đổi thật. |

## Kết luận

Để UI Unity hoạt động tốt trên điện thoại và máy tính bảng, cần giải quyết **safe area**, **bố cục responsive** và **cảm ứng** như ba vấn đề có liên quan nhưng không đồng nhất. `Screen.safeArea` xác định vùng màn an toàn; `SafeAreaFitter` đổi vùng đó thành anchors khi Canvas có parent full-screen; `Canvas Scaler`, anchors và layout groups kiểm soát nội dung theo aspect. `EventSystem` cùng bộ UI Input Module chuyển touch thành pointer events, còn các component như `UiSwipeArea` xử lý cử chỉ theo `pointerId`, khoảng cách và thời gian. Kết quả chỉ đáng tin khi kiểm tra cả portrait/landscape, touch thực, safe area của thiết bị, lifecycle UI và chi phí layout/raycast trên bản build đích.




