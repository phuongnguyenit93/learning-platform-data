# Thiết kế UI trong không gian màn hình và trong thế giới

## 1. Bài toán: giao diện nên đi theo màn hình hay đi theo thế giới?

Trong một game Unity, thanh máu Player cần nằm ổn định ở góc màn hình; thanh máu của Enemy phải nổi phía trên đầu Enemy; một bảng điều khiển trên cánh cửa lại phải trông như một vật thật trong không gian 3D. Cả ba đều có thể được tạo bằng `Canvas` và các thành phần uGUI, nhưng chúng **không nên dùng chung một cấu hình Render Mode và quy tắc bố cục**.

Nếu chọn sai không gian, những lỗi dễ gặp là: UI bị méo khi đổi tỷ lệ màn hình, tên NPC nhấp nháy khi camera chuyển động, nút trên bảng điều khiển không nhận click, thanh máu lộ xuyên tường, hoặc có hàng trăm Canvas nhỏ làm tăng CPU UI rebuild.

Bài thuộc chương **Giao diện người dùng** của module `GAME_UNITY`: thiết kế Scene, GameObject/Prefab, lập trình C# với `MonoBehaviour`, tích hợp camera, gameplay, input và kiểm tra hiệu năng trên thiết bị đích.

Sau bài, bạn có thể:

1. Chọn giữa **Screen Space – Overlay**, **Screen Space – Camera** và **World Space** dựa trên yêu cầu người chơi.
2. Dùng `RectTransform`, anchor, `CanvasScaler` và safe area để bố cục thích ứng.
3. Tạo chỉ báo UI màn hình bám một đối tượng trong thế giới bằng phép chiếu camera.
4. Tạo thanh máu hoặc bảng tương tác dạng **World Space Canvas** có tỷ lệ, hướng và sự kiện input đúng.
5. Tổ chức Camera, Canvas, `GraphicRaycaster`, `EventSystem`, Sorting và occlusion không xung đột.
6. Thiết kế ma trận kiểm thử PC/mobile, độ phân giải, camera, Scene reload và hiệu năng UI.

**Nguyên tắc quan trọng:** vị trí trong **thế giới** (world position) và vị trí trong **giao diện màn hình** (screen position) là hai hệ tọa độ khác nhau. Chỉ số HP, nhiệm vụ hay khả năng bấm nút thuộc logic gameplay; cách vẽ chúng lên Canvas là một trách nhiệm riêng.

## 2. So sánh ba Render Mode của uGUI Canvas

| Render Mode | Đặc trưng | Trường hợp nên chọn | Sai lầm cần tránh |
| --- | --- | --- | --- |
| **Screen Space – Overlay** | Canvas được ghép vào màn hình mà không cần gán Render Camera | HUD, pause menu, inventory, thanh trạng thái, nút mobile | Mong UI bị tường 3D che hoặc tự thu nhỏ khi Camera đi xa. |
| **Screen Space – Camera** | Canvas được render theo một Camera được chỉ định và có khoảng cách mặt phẳng | UI gắn với một camera, phối UI với một số lớp render/camera theo thiết kế | Quên `Render Camera`, nhầm thứ tự camera/Canvas và clip plane. |
| **World Space** | Canvas là một mặt phẳng có vị trí, rotation, scale trong Scene | HP trên đầu NPC, bảng điều khiển, nhãn cửa, màn hình trong game | Để scale mặc định quá lớn, không gán Event Camera cho input hoặc không xét vật che. |

Đây là các mode của **uGUI Canvas**, không phải chế độ của `UI Toolkit`. Với UI Toolkit runtime, `UIDocument` và `PanelSettings` tổ chức một hệ panel riêng; khả năng đưa panel vào thế giới và phương án render-to-texture phụ thuộc phiên bản/pipeline. Khi cần bảng điều khiển 3D có tương tác và dùng workflow uGUI, **World Space Canvas** thường là lựa chọn đơn giản để bắt đầu.

### Trường hợp điển hình trong một màn chơi

```mermaid
flowchart TD
    Gameplay[Trạng thái gameplay: HP, mục tiêu, tương tác]
    Gameplay --> HUD[Canvas Overlay: HP Player, inventory, pause]
    Gameplay --> Marker[Canvas Overlay: chỉ báo bám target 3D]
    Gameplay --> Health[Canvas World Space: HP của Enemy]
    Gameplay --> Terminal[Canvas World Space: bảng điều khiển]
    Camera[Gameplay Camera] --> Marker
    Camera --> Health
    Camera --> Terminal
    Input[EventSystem + Input Module] --> HUD
    Input --> Terminal
    HUD --> Screen[Khung hình]
    Marker --> Screen
    Health --> Screen
    Terminal --> Screen
```

**Hai cách hiển thị HP Enemy cần phân biệt:** dùng một **World Space Canvas** gắn vào Enemy thì nó thực sự tồn tại trong thế giới; dùng một **Image trên Canvas Overlay** rồi cập nhật vị trí qua `Camera.WorldToScreenPoint` thì icon luôn vẽ ở hệ tọa độ màn hình và không tự bị hình học 3D che. Chọn theo ý đồ thiết kế, không theo thói quen Prefab.

## 3. Canvas, RectTransform và quy tắc bố cục

### 3.1. Anchor, pivot, anchored position

`RectTransform` có các thuộc tính:

- **Anchor Min/Max:** xác định điểm hoặc vùng mà phần tử UI bám vào trong hình chữ nhật cha.
- **Pivot:** điểm xoay và điểm chuẩn để đặt vị trí của chính phần tử.
- **Anchored Position:** độ lệch so với điểm tham chiếu anchor; ý nghĩa cụ thể phụ thuộc cách anchor/pivot được bố trí.
- **Size Delta:** thể hiện kích thước chênh so với vùng anchor; khi anchor stretch theo cả hai trục, không thể hiểu nó đơn giản là chiều rộng/cao tuyệt đối.

Ví dụ thanh máu của Player ở góc trái trên: đặt anchor trên-trái, pivot trên-trái, rồi dùng `anchoredPosition` và margin. Nếu chỉ kéo thanh máu vào vị trí đẹp trên Game View 16:9 mà để anchor ở giữa, khi đổi sang 4:3 nó có thể trôi vào giữa màn hình.

| Thành phần | Anchor ban đầu nên thử | Lý do |
| --- | --- | --- |
| HP Player | Trên-trái | Ổn định với lề an toàn. |
| Minimap | Trên-phải | Không cần thay world position khi Camera di chuyển. |
| Crosshair | Giữa màn hình | Theo tâm viewport/camera gameplay; split-screen cần canvas theo viewport. |
| Thanh thao tác mobile | Dưới-trái hoặc dưới-phải trong safe area | Tránh mép bo tròn, thanh điều hướng hệ điều hành. |
| Popup/hộp thoại | Giữa hoặc stretch có margin | Dễ chứa nhiều ngôn ngữ và hỗ trợ màn hình hẹp. |
| HP Enemy World Space | Anchor nội bộ theo mặt phẳng canvas | Vị trí thế giới do Transform của Canvas quyết định. |

Không dùng hàng loạt tọa độ pixel cố định hoặc `transform.position` tùy tiện cho mọi UI. Bố cục responsive cần xét cả **hình chữ nhật cha, bố cục tự động và phạm vi an toàn**.

### 3.2. CanvasScaler và độ phân giải tham chiếu

Một thiết lập uGUI thông dụng cho HUD:

1. Trên Canvas, chọn **Canvas Scaler → UI Scale Mode = Scale With Screen Size**.
2. Đặt **Reference Resolution** theo bản thiết kế, ví dụ `1920 × 1080`.
3. Dùng **Screen Match Mode = Match Width Or Height** và một giá trị `Match` được thử trên màn hình ngang, dọc, hẹp, rộng.
4. Đặt anchor cho mỗi nhóm UI; tạo layout group/content size fitter khi nội dung động cần tự căn, nhưng tránh các bộ điều khiển layout tranh quyền với nhau.
5. Kiểm tra typography, icon, khoảng cách bấm và safe area trên điện thoại thật.

Tham số Match không phải chỉ số chất lượng hình ảnh: nó quyết định cách CanvasScaler hòa trộn tỷ lệ theo chiều ngang/dọc khi độ phân giải thực khác tỷ lệ tham chiếu. Khi đổi từ 16:9 sang 19,5:9, các phần tử neo theo lề có thể vẫn đúng, nhưng một panel cố định chiều rộng có thể che mất nội dung.

**World Space Canvas** không có cùng ý nghĩa “pixel trên màn hình” như HUD. `RectTransform` của Canvas có kích thước trong đơn vị UI; **Transform scale** và khoảng cách camera quyết định kích thước biểu kiến. Dùng CanvasScaler phù hợp World Space (ví dụ Constant Pixel Size/Reference Pixels Per Unit tùy cấu hình) nhưng vẫn phải kiểm tra vật thể trong thế giới thật sự rộng bao nhiêu unit.

### 3.3. Ví dụ đổi kích thước Canvas World Space

Giả sử một bảng có RectTransform `Width = 400`, `Height = 200` và root Canvas có uniform local scale `0.005` dưới một parent có scale 1. Khi đó kích thước hình học xấp xỉ:

```text
widthWorld  ≈ 400 × 0.005 = 2 world units
heightWorld ≈ 200 × 0.005 = 1 world unit
```

Đó là **kích thước vật thể trong world space**, không phải 400 × 200 pixel trên màn hình. Ở camera perspective, kích thước màn hình còn phụ thuộc khoảng cách và FOV; ở orthographic, phụ thuộc `Camera.orthographicSize` và kích thước viewport.

Nếu Canvas có parent scale không đồng nhất, quay lệch hoặc bị layout điều chỉnh, không lấy riêng `localScale` làm thước đo world size. Hãy kiểm tra `RectTransform.GetWorldCorners`/gizmo hoặc phép đo trên Scene.

## 4. Screen Space – Overlay: HUD rõ ràng, ít phụ thuộc Camera

HUD là phần người chơi cần đọc **bất kể ánh sáng môi trường, khoảng cách Camera và hình học 3D**. Vì vậy Overlay thường phù hợp:

1. Tạo một Canvas `HUDCanvas`, chọn **Screen Space – Overlay**.
2. Thêm `CanvasScaler`, `GraphicRaycaster` khi cần tương tác.
3. Đặt `PlayerHP` ở vùng trên-trái, `QuestHint` phía trên và `InventoryButton` gần phía dưới.
4. Tạo một nhóm `SafeAreaRoot` là con trực tiếp của Canvas, đặt các nội dung cần tránh tai thỏ/đường cong màn hình vào trong đó.
5. Với nội dung từ gameplay, sử dụng script view/update theo sự kiện HP thay đổi, không buộc UI phải truy vấn tất cả Enemy mỗi `Update`.

**Ưu điểm:** HUD không bị tường che, không thu nhỏ khi camera zoom 3D, dễ giữ kích thước bấm ổn định.

**Hạn chế:** không thể chỉ gán world position cho phần tử Overlay rồi mong Unity tự chiếu nó đúng góc Camera; phải chuyển tọa độ. Đối tượng Overlay cũng không có depth 3D tự nhiên để bị cửa hoặc núi che. Nếu yêu cầu che khuất, thiết kế một phép kiểm tra occlusion hoặc dùng World Space UI phù hợp.

### Canvas phụ và hiệu năng rebuild

uGUI có thể rebuild Canvas khi những phần tử bên trong thay đổi layout/mesh/text thường xuyên. Tách **HUD tĩnh** khỏi **các chỉ báo cập nhật liên tục** bằng những Canvas có quyền sở hữu rõ có thể giảm phạm vi rebuild, nhưng mỗi Canvas cũng có chi phí và có thể phá batching. Không tạo Canvas cho mọi icon chỉ vì nghĩ càng chia nhỏ càng nhanh; đo CPU Canvas.BuildBatch, layout rebuild, draw calls và bộ nhớ trên build.

## 5. Screen Space – Camera: phối camera có chủ đích

Chế độ này đặt Canvas lên một mặt phẳng liên hệ với Camera. Một số bước kiểm tra:

1. Chọn **Screen Space – Camera**, gán `Render Camera` là camera thực sự render màn hình/viewport mong muốn.
2. Cấu hình **Plane Distance** hợp lệ trong khoảng near/far clipping của Camera và bảo đảm không bị mô hình 3D chen vào trái ý muốn.
3. Kiểm tra thứ tự Canvas, camera stack, culling/render layers và post-processing của Built-in/URP/HDRP cụ thể.
4. Nếu UI cần nhấn nút, xác minh `GraphicRaycaster`, `EventSystem` và camera dùng cho raycast đang tương ứng với Canvas.
5. Với chia màn hình local co-op, mỗi player có thể có Canvas gắn camera của player thay vì một HUD full-screen không phân biệt viewport.

Screen Space – Camera **không phải** World Space. Bạn vẫn thiết kế UI theo hình chữ nhật màn hình tham chiếu; vị trí vật thể trong Scene không tự ảnh hưởng vị trí một nút UI. Nó cũng không bảo đảm mọi UI chịu ánh sáng và bị occlude như một tấm biển đặt trong level.

Ở URP, Camera Stack Base/Overlay và hệ UI có các giới hạn phụ thuộc renderer. Đừng sao chép thứ tự camera từ Built-in (Depth/Clear Flags) rồi mặc định có cùng kết quả trong URP 2D hay HDRP.

## 6. World Space Canvas: bảng điều khiển, nhãn và HP trên đầu NPC

Một World Space Canvas có `Transform` thật: có thể quay, di chuyển, đặt phía trước cánh cửa hoặc gắn vào socket của NPC. Để tạo bảng `AccessTerminal`:

1. Tạo Canvas là con của `TerminalRoot`; đổi `Render Mode = World Space`.
2. Đặt RectTransform có kích thước rõ ràng, ví dụ 400 × 240 đơn vị UI, rồi scale root xuống phù hợp kích thước bảng trong thế giới.
3. Gắn `Image` làm nền, `TextMeshProUGUI` hiển thị trạng thái, `Button` chọn “Mở cửa”. Không dùng `TextMeshPro` 3D thay cho `TextMeshProUGUI` nếu muốn xử lý bố cục và raycast qua uGUI.
4. Gán **Event Camera/World Camera** trên Canvas khi cần tương tác 3D; đặt vị trí/rotation để mặt bảng hướng về Player/camera mục tiêu.
5. Giữ `GraphicRaycaster` trên Canvas và một `EventSystem` với input module phù hợp trong Scene; thử click, touch và gamepad theo thiết kế.
6. Kiểm tra khoảng cách đọc được, vật thể chắn bảng, cùng Sorting Layer/Sorting Order và shader depth behavior trên render pipeline đang dùng.

World Space Canvas có thể bị che bởi vật thể trong cảnh **khi đường render, vật liệu và depth test cho phép**. Một material UI có tùy chọn vẽ xuyên hoặc Sorting đặc biệt có thể làm bảng vẫn hiện qua tường; đừng coi “World Space” là bằng chứng occlusion đã đúng.

### 6.1. Billboard: thanh máu luôn hướng về Camera

Một health bar trên đầu Enemy nên đi theo Enemy nhưng có thể cần luôn hướng về người chơi. Đoạn C# sau phù hợp với **Canvas World Space** được đặt làm object độc lập hoặc child của Enemy (để tránh ảnh hưởng rotation các Sprite/mesh khác):

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class WorldHealthBarView : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Camera viewerCamera;
    [SerializeField] private Vector3 worldOffset = new Vector3(0f, 2f, 0f);
    [SerializeField] private Slider slider;

    private void LateUpdate()
    {
        if (target == null || viewerCamera == null) return;

        transform.position = target.position + worldOffset;
        // Giữ mặt bảng song song với mặt phẳng ảnh của Camera.
        transform.rotation = viewerCamera.transform.rotation;
    }

    // Gọi khi HP thay đổi; không bắt buộc truy vấn mỗi frame.
    public void SetHealth(float current, float maximum)
    {
        if (slider == null) return;
        slider.value = maximum > 0f
            ? Mathf.Clamp01(current / maximum)
            : 0f;
    }
}
```

**Thiết lập:** gắn script lên root World Space Canvas của HP Enemy, gán `target` và `viewerCamera` là instance hiện tại. Đặt Slider ở chế độ khoảng 0–1; xử lý `Slider.interactable = false` và tắt raycast của các Graphics nếu thanh máu chỉ để quan sát. Khi Enemy nhận damage, controller gameplay gửi tỷ lệ HP qua `SetHealth()`.

**Các giới hạn:**

- `LateUpdate` cho phép đặt UI sau phần chuyển động bình thường của target, giúp giảm một số trường hợp lệch một frame. Nếu Camera của dự án còn di chuyển **sau** script này (ví dụ CameraController/Cinemachine khác execution order), cần kiểm tra thứ tự cập nhật; không có bảo đảm tuyệt đối từ tên hàm.
- `transform.rotation = viewerCamera.transform.rotation` cho bảng phẳng song song với camera. Với UI chỉ xoay quanh trục Y, hoặc game 2D side-scroller, cần thay quy tắc quay để không làm mất hướng trục nghệ thuật.
- Nếu Canvas là child dưới một parent có scale/rotation phức tạp, đặt world rotation mỗi frame có thể tạo kết quả hình ảnh khác mong muốn. Tách root UI khỏi xương/rig hoặc đặt một parent phù hợp.
- Có 100 Enemy không nhất thiết phải có 100 Canvas cập nhật mỗi frame. Có thể dùng **pool world health bar**, chỉ hiện Enemy đang bị thương/gần Camera hoặc gom chỉ báo vào một Screen Space Canvas.

### 6.2. Kích thước chữ khi Camera đi xa

World Space UI sẽ nhỏ dần theo khoảng cách trong camera perspective. Nếu chữ phải luôn đọc được, bạn có thể:

- Chỉ hiển thị khi Enemy nằm trong một khoảng cách và góc nhìn phù hợp.
- Tăng `Canvas` size/scale một cách có giới hạn theo khoảng cách (kiểm tra tránh pop).
- Dùng **một HUD marker Screen Space** có kích thước cố định thay vì World Space.
- Đối với UI hoàn toàn trong thế giới như bảng cửa, **không tự phóng to vô hạn** theo khoảng cách vì nó sẽ phá cảm giác tỷ lệ vật thể.

Kích thước màn hình gần đúng của một đoạn thẳng nằm ngang với camera perspective tỷ lệ nghịch với khoảng cách; với camera orthographic, thay đổi khoảng cách dọc trục nhìn không tự làm thay kích thước chiếu của đoạn thẳng. Tuy nhiên, góc nghiêng của bảng, phối cảnh và viewport vẫn có ảnh hưởng.

## 7. World-to-screen: chỉ báo trên HUD theo vị trí Enemy

Khi muốn một dấu mũi tên/HP luôn có **kích thước UI ổn định** nhưng di chuyển theo nhân vật trong thế giới, đừng dùng World Space Canvas: chuyển tọa độ từ thế giới sang màn hình.

### 7.1. Từ một điểm thế giới đến vị trí màn hình

`Camera.WorldToScreenPoint(worldPoint)` trả về tọa độ màn hình theo pixel và độ sâu so với camera. `Camera.WorldToViewportPoint(worldPoint)` cho tọa độ tương đối viewport (thường 0–1 khi ở trong khung hình).

Quy trình đúng:

1. Xác định vị trí world của target và offset phía trên đầu.
2. Chiếu qua **camera đang render target đó**, không mặc định `Camera.main` phù hợp split-screen/cutscene.
3. Nếu điểm ở **sau camera** hoặc ngoài viewport và thiết kế không cho marker ngoại màn hình, ẩn marker.
4. Chuyển điểm màn hình vào mặt phẳng/hệ tọa độ Canvas bằng `RectTransformUtility` để tránh lỗi khi CanvasScaler hoặc camera canvas khác cấu hình.

### 7.2. `ScreenTargetMarker.cs`

Script đặt trên một GameObject **không bị ẩn khi marker bị ẩn**; marker là một RectTransform con của Canvas. Mẫu hoạt động với **Screen Space – Overlay** hoặc **Screen Space – Camera**.

```csharp
using UnityEngine;

public sealed class ScreenTargetMarker : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector3 offset = new Vector3(0f, 2f, 0f);
    [SerializeField] private Camera worldCamera;
    [SerializeField] private Canvas screenCanvas;
    [SerializeField] private RectTransform marker;
    [SerializeField] private RectTransform markerParent;

    private void LateUpdate()
    {
        if (target == null || worldCamera == null ||
            screenCanvas == null || marker == null ||
            markerParent == null)
        {
            SetMarkerVisible(false);
            return;
        }

        // Viewport giúp kiểm tra sau camera và ngoài khung nhìn.
        Vector3 viewport = worldCamera.WorldToViewportPoint(
            target.position + offset);

        bool inside = viewport.z > 0f &&
                      viewport.x >= 0f && viewport.x <= 1f &&
                      viewport.y >= 0f && viewport.y <= 1f;
        if (!inside)
        {
            SetMarkerVisible(false);
            return;
        }

        Vector3 screenPoint = worldCamera.WorldToScreenPoint(
            target.position + offset);

        Camera uiCamera =
            screenCanvas.renderMode == RenderMode.ScreenSpaceOverlay
            ? null : screenCanvas.worldCamera;

        bool ok = RectTransformUtility
            .ScreenPointToWorldPointInRectangle(
                markerParent, screenPoint, uiCamera,
                out Vector3 canvasWorldPoint);

        SetMarkerVisible(ok);
        if (ok) marker.position = canvasWorldPoint;
    }

    private void SetMarkerVisible(bool visible)
    {
        if (marker != null && marker.gameObject.activeSelf != visible)
            marker.gameObject.SetActive(visible);
    }
}
```

**Thiết lập:** tạo Canvas full-screen, `MarkerParent` là RectTransform phủ đúng vùng màn hình và `Marker` là Image con trực tiếp của MarkerParent. Gán đúng camera gameplay và camera của Canvas nếu Canvas ở Screen Space – Camera. Marker không chứa chính script này: nếu ẩn marker bằng `SetActive(false)`, script trên marker cũng dừng chạy và không thể tự làm nó hiện lại.

**Lưu ý với split-screen hoặc UI layout đặc biệt:** ví dụ giả định Canvas/MarkerParent ánh xạ đúng vùng màn hình của `worldCamera`. Nếu mỗi người chơi chỉ có nửa màn hình, cần bố trí Canvas theo viewport của người chơi và kiểm tra `screenPoint` có thuộc vùng đó. Với camera render vào RenderTexture, không mặc định pixel screen của camera nguồn khớp tọa độ của HUD full-screen; phải xây phép ánh xạ từ texture/view trong UI.

Để **hiện mũi tên ở mép màn hình** thay vì ẩn marker ngoài viewport, có thể clamp tọa độ viewport về `[margin, 1 − margin]` rồi định hướng mũi tên theo vector tới target. Nhưng phải thiết kế riêng trường hợp điểm ở sau camera (z ≤ 0) để không nhảy qua phía đối diện.

## 8. Safe Area trên điện thoại: tránh tai thỏ và vùng thao tác hệ thống

`Screen.safeArea` cho biết vùng pixel màn hình được hệ điều hành coi là an toàn cho phần nội dung UI theo thiết bị/trạng thái. Trong game mobile, các nút quan trọng không nên nằm dưới notch, góc bo hoặc home indicator. Đây là nhiệm vụ của bố cục màn hình, không phải của World Space Canvas gắn trên cửa.

### `SafeAreaPanelFitter.cs`

Đoạn sau dành cho `RectTransform` là **con trực tiếp của một Canvas full-screen Screen Space – Overlay**, và parent của panel phải trải toàn bộ màn hình. Nó chuyển safe area (pixel) thành anchor chuẩn hóa, không tự ý dịch nội dung World Space:

```csharp
using UnityEngine;

[RequireComponent(typeof(RectTransform))]
public sealed class SafeAreaPanelFitter : MonoBehaviour
{
    private RectTransform panel;
    private Rect previousSafeArea;
    private Vector2Int previousResolution;

    private void Awake()
    {
        panel = GetComponent<RectTransform>();
    }

    private void OnEnable()
    {
        ApplySafeArea();
    }

    private void Update()
    {
        Vector2Int currentResolution =
            new Vector2Int(Screen.width, Screen.height);
        if (Screen.safeArea != previousSafeArea ||
            currentResolution != previousResolution)
            ApplySafeArea();
    }

    private void ApplySafeArea()
    {
        if (panel == null || Screen.width <= 0 || Screen.height <= 0)
            return;

        Rect safe = Screen.safeArea;
        panel.anchorMin = new Vector2(
            safe.xMin / Screen.width,
            safe.yMin / Screen.height);
        panel.anchorMax = new Vector2(
            safe.xMax / Screen.width,
            safe.yMax / Screen.height);
        panel.offsetMin = Vector2.zero;
        panel.offsetMax = Vector2.zero;

        previousSafeArea = safe;
        previousResolution =
            new Vector2Int(Screen.width, Screen.height);
    }
}
```

Gắn lên `SafeAreaRoot`, chuyển các nút và chỉ số cần an toàn vào trong root đó. Chạy thử **portrait, landscape, notch trái/phải, màn hình có vùng bo**. Một menu có hình nền full-bleed có thể cố tình vẽ **ra ngoài safe area**, còn nút Back/Confirm và chữ quan trọng nên nằm bên trong.

**Giới hạn:** công thức chia cho `Screen.width/height` đúng cho parent full-screen tương ứng. Nếu Canvas nằm trong một viewport con, được render ra texture hoặc đã có một root được giới hạn safe area khác, cần chuyển tọa độ theo parent thay vì áp trực tiếp công thức này lần nữa. Thay anchor trên đối tượng đang bị Layout Group điều khiển có thể khiến bố cục tranh quyền; chọn một owner của vị trí.

## 9. World Space UI có tương tác: raycast và input phải nối đủ

Một nút `Button` trên bảng cửa có thể sáng lên khi nhìn nhưng không bấm được. Hãy kiểm tra theo **đường đi của sự kiện**:

```mermaid
flowchart LR
    Mouse[Mouse / Touch / Gamepad / XR Pointer]
    Mouse --> Module[Input Module của EventSystem]
    Module --> Raycaster[GraphicRaycaster trên Canvas]
    Raycaster --> Graphic[Image/Text raycast target]
    Graphic --> Button[Button.OnClick]
    Button --> Gameplay[DoorController / Interaction logic]
```

| Thành phần | Trách nhiệm | Kiểm tra |
| --- | --- | --- |
| `EventSystem` | Điều phối chọn đối tượng và sự kiện UI | Có EventSystem phù hợp, tránh nhiều hệ cùng điều khiển gây xung đột. |
| `InputSystemUIInputModule` hoặc `StandaloneInputModule` | Chuyển thiết bị nhập thành sự kiện UI | Dùng module tương thích với Input System/legacy input đã chọn. |
| `GraphicRaycaster` | Tìm `Graphic` có thể nhận raycast trên Canvas | World Space Canvas phải có raycaster; camera sự kiện và trạng thái Graphic phù hợp. |
| Canvas `worldCamera` | Camera dùng cho sự kiện/chiếu Canvas khi cần | Không để thiếu hoặc gán nhầm camera khác viewport. |
| `Graphic.raycastTarget` | Quyết định Graphic có chặn/nhận raycast không | Ảnh nền trang trí không nên cướp click của nút phía sau. |
| `CanvasGroup` | Hỗ trợ bật/tắt tương tác/raycast và alpha theo nhóm | `blocksRaycasts`, `interactable`, `alpha` phải đúng state. |
| `PhysicsRaycaster` | Raycast tới Collider 3D ở EventSystem khi cần tương tác vật lý | **Không thay** GraphicRaycaster cho Button uGUI; dùng khi muốn sự kiện vào Collider. |

### Cấu hình một bảng cửa có Button

1. Trong World Space Canvas, tạo panel và `Button`. Gán Camera đang nhìn vào bảng ở `Canvas.worldCamera`.
2. Bảo đảm có `GraphicRaycaster` trên Canvas và `EventSystem` với module tương thích input project.
3. Kiểm tra Button `interactable = true`, Graphic chính được bật raycast; các lớp ảnh trang trí phủ lên nút không cướp raycast trái ý muốn.
4. Nếu muốn tường che raycast UI, kiểm tra tùy chọn **Blocking Objects/Blocking Mask** trên GraphicRaycaster và các Collider/layer có liên quan. Kết quả occlusion còn phụ thuộc shader/depth render; hiển thị và nhận click phải được test riêng.
5. Truyền sự kiện OnClick tới một **controller gameplay** có kiểm tra điều kiện gần cửa, trạng thái khóa và cooldown; không cho Button trực tiếp quyết định cửa được mở chỉ vì UI đang hiển thị.

**Tại sao cần kiểm tra khoảng cách?** Một người chơi có thể click vào bảng nhìn thấy từ rất xa bằng chuột hoặc thông qua camera ngắm. Nếu gameplay chỉ cho dùng bảng khi cách dưới 2 m, điều kiện đó phải ở `InteractionController`/`DoorController`, không nằm duy nhất trong trạng thái `Button.interactable`.

### Input System và gameplay tránh tranh input

Khi mở bảng terminal, hệ input gameplay có thể đang dùng phím `E` để tấn công/nhặt đồ, trong khi UI cũng dùng phím xác nhận. Dự án cần một chính sách chuyển trạng thái, ví dụ:

- Khi vào màn hình terminal, kích hoạt **UI Action Map** và hạn chế gameplay input theo thiết kế.
- Khi đóng terminal/Scene bị unload, khôi phục trạng thái trước đó; đừng bật gameplay nếu menu Pause vẫn đang giữ input.
- Với gamepad, đặt selected Button đầu tiên và kiểm tra Navigation Up/Down/Left/Right; chỉ có OnClick bằng chuột chưa đủ.
- Với touch, kiểm tra diện tích bấm, thao tác đa điểm, camera sự kiện và overlay có chặn input không.

Tổ chức input bằng một manager hoặc khóa theo token nếu game có nhiều lớp menu/cutscene; tránh mỗi popup tự bật lại toàn bộ PlayerInput khi đóng.

## 10. Sorting, depth, che khuất và điểm sáng khó thấy

### 10.1. UI trên màn hình và UI trong thế giới không giống nhau khi bị che

| Hiện tượng mong muốn | Hướng thiết kế |
| --- | --- |
| HP Player luôn thấy trước nền game | Screen Space – Overlay. |
| Thanh máu Enemy biến mất khi Enemy đứng sau tường | World Space Canvas có material/depth đúng, hoặc overlay marker dùng kiểm tra occlusion riêng. |
| Tên NPC luôn thấy kể cả bị che để hỗ trợ người chơi | Screen Space indicator và quy tắc ẩn/hiện riêng; không giả vờ đó là occlusion vật lý. |
| Bảng terminal bị tường che và không thể click xuyên tường | World Space UI + depth/GraphicRaycaster blocking + kiểm tra gameplay interaction. |
| Chữ trong thế giới luôn hướng Camera nhưng giữ đúng độ lớn | Billboard World Space hoặc chuyển sang Overlay marker tùy yêu cầu. |

Với overlay marker, phép chiếu `WorldToScreenPoint` **không kiểm tra tường**. Để ẩn marker khi có vật cản, có thể raycast vật lý từ camera tới target bằng layer mask phù hợp, nhưng cần xét Collider, vật thể xuyên suốt, camera perspective/orthographic và ngân sách CPU. Không raycast toàn bộ hàng trăm Enemy mỗi frame nếu chỉ cần hiện marker của vài mục tiêu.

### 10.2. Sorting và z-fighting

- Trên Canvas, thứ tự phần tử uGUI có thể phụ thuộc **thứ tự sibling, Canvas sorting và overrideSorting** của Canvas lồng nhau.
- `Sorting Layer` của SpriteRenderer không nhất thiết quyết định thứ tự của mọi Canvas Overlay hoặc World Space Canvas như cùng một dãy Sprite.
- Hai World Space Canvas hoặc hai mặt phẳng UI trùng vị trí có thể gây **z-fighting** hoặc vấn đề transparent sorting. Tách mặt phẳng một khoảng nhỏ có chủ đích, kiểm tra camera và material.
- Với Material UI không tôn trọng depth như dự kiến, UI có thể xuyên vật cản; với depth test quá chặt, nút có thể biến mất dù raycast vẫn nhận. Hiển thị và tương tác phải nhất quán.

### 10.3. RenderTexture và UI trên màn hình 3D

Một màn hình TV trong thế giới có thể hiển thị nội dung qua `RenderTexture` gắn vào Material của Mesh. **Một RawImage vẽ lên RenderTexture không tự làm cho các Button trên bề mặt đó có thể click bằng EventSystem như một World Space Canvas.** Nếu chỉ cần video/feed, RenderTexture thích hợp; nếu cần nút bấm tương tác trên bảng, World Space Canvas thường dễ triển khai hơn.

Khi thật sự muốn tương tác với UI được vẽ vào texture, cần ánh xạ **điểm hit trên mesh → UV của texture → tọa độ panel/input**, dựa trên giải pháp UI/framework được chọn. Đây là bài toán bổ sung, không giải quyết bằng cách chỉ thêm `PhysicsRaycaster`.

## 11. Vòng đời Prefab và Scene: UI không được giữ đối tượng đã mất

Trong game có Scene gameplay tải additive, Enemy sinh/hủy, Camera thay đổi vì cutscene, hoặc HUD sống qua Scene, rất dễ tạo lỗi `MissingReferenceException` hay marker đứng nguyên ở vị trí cũ.

| Trường hợp | Quy tắc quản lý |
| --- | --- |
| Enemy bị Destroy | HP view/marker nhận thông báo hoặc phát hiện target Unity null, ẩn và trả về pool. |
| Enemy respawn | Bind **Transform và HP model của instance mới**, không giữ tham chiếu tới object cũ. |
| Scene chứa Enemy bị unload | Hủy/dọn các World Space Canvas thuộc Scene; UI persistent bỏ binding cũ. |
| Camera gameplay bị đổi | Marker và billboard dùng **camera có quyền sở hữu hiện tại**, không luôn đọc Camera.main trong mọi Update. |
| Inventory đóng/mở | Tắt tương tác và hủy đăng ký sự kiện đúng vòng đời `OnEnable/OnDisable`; không nhân đôi callback. |
| Menu Pause chồng lên terminal | Input manager xác định quyền ưu tiên; đóng terminal không tự mở khóa toàn bộ gameplay. |
| Thay localization | UI layout phản ứng khi chữ dài hơn; không dùng chiều rộng khóa cứng chỉ cho tiếng Việt. |

**Kiến trúc gợi ý:** một `HUDPresenter` nhận sự kiện trạng thái Player và cập nhật Canvas; một `WorldUIManager` cấp phát/thu hồi các nhãn Enemy; hệ gameplay vẫn sở hữu HP, cửa và nhiệm vụ. Không gắn logic sát thương vào `Image.fillAmount` hay coi Canvas là nguồn sự thật của dữ liệu.

## 12. Hiệu năng: World Space Canvas có thể đắt như HUD

UI thường có ít tam giác nhưng vẫn tốn chi phí ở **Canvas rebuild, layout, text mesh, batching, overdraw và input raycast**.

| Nút thắt | Biểu hiện | Hướng khắc phục có kiểm chứng |
| --- | --- | --- |
| Nhiều Canvas mỗi Enemy | CPU UI rebuild và draw calls tăng khi spawn đông | Pool UI; chỉ hiện target cần thiết; cân nhắc Canvas chung cho chỉ báo screen-space. |
| Cập nhật text/HP mọi frame | CPU layout/mesh rebuild dù dữ liệu không đổi | Cập nhật khi HP hoặc giá trị thật sự thay đổi; giới hạn tần suất cho dữ liệu không quan trọng. |
| Layout Group + Content Size Fitter tranh quyền | UI nhảy kích thước, cảnh báo hoặc rebuild liên tục | Thiết kế một nơi quyết định kích thước/vị trí; tách nhóm tĩnh/động. |
| Nhiều Image trong suốt chồng nhau | GPU overdraw tăng trên mobile | Giảm vùng phủ, số lớp, shader blur và hình nền bán trong suốt. |
| RaycastTarget bật trên mọi Graphic | GraphicRaycaster phải xét nhiều mục không cần | Tắt Raycast Target trên icon/text/trang trí không tương tác. |
| TextMeshPro tạo font atlas động lúc combat | Spike, chữ mất glyph hoặc cần thêm bộ nhớ texture | Chuẩn bị font asset/fallback, kiểm tra localization và glyph cần dùng. |
| World Canvas rất lớn nhưng scale rất nhỏ | Cấu hình khó đọc, khoảng bấm và sampling không hợp lý | Chuẩn hóa world size và độ phân giải UI, đo kích thước theo Camera. |
| UI trong RenderTexture độ phân giải cao | GPU memory/bandwidth tăng | Dùng RT tương xứng kích thước hiển thị, tránh render thừa. |

**Không tự kết luận** rằng một Canvas cho toàn bộ UI luôn tốt nhất: tách Canvas giúp hạn chế rebuild nhưng tăng số draw calls/batching boundary. Quyết định cuối cần dựa trên một Scene thực có đủ số Enemy, HUD, menu, camera và trạng thái gameplay.

### Chỉ số quan trọng

Theo dõi **CPU frame time**, các marker liên quan Canvas/layout/GraphicRaycaster/TextMeshPro khi có trong Profiler, **SetPass/draw calls**, **GPU frame time**, overdraw và memory. Trong Unity **Frame Debugger**, kiểm tra những đợt vẽ UI và material/texture khiến batch tách ra.

Với game nhắm **60 FPS**, một frame có ngân sách tổng khoảng `16,67 ms`; với **30 FPS** là `33,33 ms`. Đây là ngân sách cho **toàn bộ CPU/GPU frame**, không phải ngân sách riêng UI. Test trên Player build, bởi Editor Game View và Scene View có overhead khác và có thể ảnh hưởng quan sát.

## 13. Ma trận kiểm thử giao diện theo không gian

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| A | HUD Overlay 1920 × 1080 | HP, nút, minimap ở đúng anchor và dễ đọc. |
| B | Đổi sang 1280 × 720 và 4:3 | UI không trôi khỏi màn hình, panel không tràn sai. |
| C | Mobile có notch, portrait/landscape | Nút quan trọng nằm trong safe area; nền vẫn có thể full-bleed. |
| D | Camera gameplay zoom/đổi FOV | Overlay HUD giữ kích thước ổn; world UI đổi kích thước theo phối cảnh. |
| E | Enemy di chuyển rồi ra sau camera | Screen marker ẩn đúng khi ngoài viewport/sau camera. |
| F | Enemy đứng sau tường | World Canvas và overlay marker tuân theo chính sách occlusion đã chọn. |
| G | Player tiến sát/rời xa terminal | Nút World Space đọc/bấm được trong vùng tương tác; khoảng cách được kiểm tra. |
| H | Click, touch, gamepad trên terminal | EventSystem, GraphicRaycaster, selected state và action map hoạt động. |
| I | ScrollRect + Mask trên UI | Vùng cắt, raycast và thứ tự Canvas đúng; không click vào mục bị che. |
| J | 50/100 Enemy cùng hiển thị HP | CPU Canvas rebuild, draw calls, GPU overdraw được đo theo mật độ. |
| K | Enemy chết, respawn và Scene reload | Không còn marker/HP view giữ reference đã Destroy; listener không nhân đôi. |
| L | Camera thứ hai/split-screen | Marker/World Canvas dùng đúng camera và viewport của từng người chơi. |
| M | Tạm dừng game mở terminal/menu | Không có input gameplay xuyên UI; đóng menu khôi phục trạng thái đúng. |
| N | Bản build Android/iOS/PC | Chữ, font, touch hit area, safe area và hiệu năng đúng trên thiết bị đích. |

Mỗi ca nên ghi **độ phân giải, tỷ lệ màn hình, Canvas mode, Camera, EventSystem module, điều kiện qua/không qua và ảnh hoặc video**. Với test hiệu năng, giữ cùng đường di chuyển camera, số Enemy và cấu hình chất lượng; so baseline HUD không marker với 25/50/100 marker để hiểu chi phí.

## 14. Bài tập thực hành: dungeon có HUD, HP Enemy và bảng cửa

**Bối cảnh:** game Unity 3D dùng URP, camera third-person theo Player. Game cần:

- HUD gồm HP Player, minimap và nút Pause, luôn rõ ràng trên PC/mobile.
- Thanh HP trên đầu tối đa **60 Enemy**; người chơi chỉ cần thấy HP của Enemy trong phạm vi quan sát.
- Một bảng `Open Gate` đặt trên cửa, cách Player tối đa **2,5 world units** mới được dùng.
- Một chỉ báo `Quest Target` muốn giữ kích thước trên màn hình, chỉ hiện khi mục tiêu nằm trong viewport.
- UI phải dùng được trên màn hình **1920 × 1080**, mobile **2400 × 1080** có notch và màn hình 4:3.
- Ngân sách toàn frame hướng tới **30 FPS** trên thiết bị thấp.

### Yêu cầu

1. Chọn Render Mode cho **HUD, HP Enemy, bảng cửa và Quest Target**, giải thích tại sao Quest Target không cần World Space Canvas.
2. Tạo hierarchy Canvas, Camera và EventSystem, nêu các Component và camera sự kiện cần cho bảng cửa.
3. Thiết lập CanvasScaler và safe area, mô tả cách kiểm tra notch/mobile orientation.
4. Nêu cách WorldHealthBarView có thể giảm số lượng Canvas cần cập nhật khi 60 Enemy cùng tồn tại.
5. Đề xuất chính sách occlusion cho HP Enemy và Quest Target, làm rõ phương án dùng vật lý so với depth rendering.
6. Giải thích tại sao Button trên bảng cửa không được quyết định khoảng cách tương tác chỉ qua `Button.interactable`.
7. Lập ít nhất sáu ca kiểm thử chức năng và hai ca hiệu năng, trong đó có camera chuyển sang cutscene, Enemy Destroy, split-screen và input Pause.

### Tự đối chiếu

- HUD dùng **Screen Space – Overlay** (hoặc Screen Space – Camera khi có lý do phối camera rõ); Quest Target có thể là **Overlay marker** dùng `WorldToScreenPoint`. HP Enemy và bảng cửa phù hợp **World Space Canvas** nếu cần có tỷ lệ/occlusion theo cảnh.
- CanvasScaler dùng Reference Resolution và anchor; safe area xử lý nút/text quan trọng. Full-bleed background có thể nằm ngoài vùng an toàn.
- World Space Canvas cần `GraphicRaycaster`/`EventSystem` và Event Camera phù hợp khi có Button; hệ tương tác phải kiểm tra khoảng cách ≤ 2,5 unit và điều kiện gameplay.
- Với 60 Enemy, chỉ tạo/hiện bar cho Enemy đủ gần/quan trọng và update HP qua sự kiện, cân nhắc pool hoặc một Overlay Canvas chung.
- World UI bị che tùy đường render và shader; Overlay marker không bị tường che nếu không bổ sung một phép kiểm tra occlusion.
- Khi Camera hoặc Enemy đổi instance, UI phải bind lại, hủy reference cũ; đóng menu không tự bật gameplay khi Pause vẫn đang hoạt động.

## 15. Checklist bàn giao UI

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Mỗi phần tử có đúng không gian hiển thị không? | HUD, world label và bảng tương tác dùng Render Mode có lý do rõ. |
| Anchor, CanvasScaler, safe area đã được kiểm chứng chưa? | Không tràn/chạm vùng cấm ở độ phân giải và thiết bị mục tiêu. |
| World-space UI có scale, hướng và occlusion đúng không? | Dễ đọc ở khoảng cách cần thiết; không xuyên tường trái ý muốn. |
| Chỉ báo bám target có chuyển tọa độ đúng không? | Camera, viewport, phía sau camera và Canvas render mode xử lý rõ. |
| Nút World Space nhận input có chủ đích không? | GraphicRaycaster, EventSystem, Event Camera và quyền tương tác được kiểm tra. |
| UI có dọn theo Prefab/Scene không? | Không còn reference, event listener hay Canvas dư sau unload/respawn. |
| Đã đo bố cục và hiệu năng trên build thật chưa? | Có ma trận màn hình, input và Profiler CPU/GPU/overdraw. |

**Ghi nhớ:** UI gắn màn hình và UI tồn tại trong thế giới giải quyết **hai nhu cầu khác nhau**. Hãy dùng Screen Space để giữ HUD ổn định, dùng World Space khi giao diện là một phần của Scene, dùng phép chiếu tọa độ khi chỉ báo màn hình cần bám mục tiêu, và kiểm soát input/occlusion/vòng đời rõ ràng. Một thiết kế UI tốt phải vừa dễ đọc, đúng thao tác, vừa không phá ngân sách hiệu năng và cấu trúc gameplay của Unity.
