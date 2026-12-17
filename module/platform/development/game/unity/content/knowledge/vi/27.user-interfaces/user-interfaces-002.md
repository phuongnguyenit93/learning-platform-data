# Thiết kế canvas, panel và phân cấp giao diện trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: xây scene, tổ chức GameObject và prefab, viết hành vi với C# và `MonoBehaviour`, tích hợp hình ảnh, âm thanh, vật lý, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Giao diện người dùng (UI) là nơi người chơi nhìn thấy máu, nhiệm vụ, minimap, menu tạm dừng và kết quả trận đấu. UI phải **đúng bố cục, phản hồi đúng tương tác, thích ứng nhiều màn hình và đủ nhẹ để chạy cùng gameplay**.

Bài thuộc chương **Giao diện người dùng**, tập trung vào cách **thiết kế Canvas, Panel và phân cấp UI** bằng hệ **Unity UI (uGUI)**. Sau bài, bạn có thể:

1. Phân biệt Canvas, RectTransform, Panel, Graphic, Selectable và EventSystem.
2. Chọn đúng chế độ Canvas: Screen Space – Overlay, Screen Space – Camera hoặc World Space.
3. Thiết kế anchors, pivot, offsets và Canvas Scaler để UI không vỡ bố cục khi đổi độ phân giải.
4. Xây một cây UI dễ bảo trì: HUD, popup, pause menu, tooltip, notification.
5. Dùng Layout Groups, LayoutElement và Content Size Fitter đúng trách nhiệm, tránh vòng phụ thuộc layout.
6. Quản lý thứ tự vẽ, chặn raycast, focus và tương tác chuột/cảm ứng/gamepad.
7. Viết C# để mở/đóng pause panel và căn nội dung theo **safe area**.
8. Phát hiện và giảm các đợt **Canvas rebuild**, overdraw, raycast và chi phí layout.
9. Kiểm thử bố cục, điều khiển và chất lượng hình ảnh trên nhiều tỷ lệ màn hình và thiết bị đích.

## 1. Canvas là gì và Panel đóng vai trò nào?

Trong uGUI, **Canvas** là thành phần gốc xác định cách UI được dựng và đặt vào không gian hiển thị. Các phần tử UI thường nằm trong cây GameObject con của Canvas và sử dụng **RectTransform** để mô tả hình chữ nhật bố cục.

Một cấu trúc tối giản:

```text
GameplayScene
├── Player
├── Main Camera
├── UIRoot                         [Canvas + CanvasScaler + GraphicRaycaster]
│   ├── HUDPanel                   [RectTransform]
│   │   ├── HealthBar              [Image + fill]
│   │   ├── AmmoLabel              [TextMeshProUGUI]
│   │   └── MinimapFrame           [Image / RawImage]
│   ├── PauseOverlay               [Panel/Image + CanvasGroup]
│   │   ├── PauseTitle             [TextMeshProUGUI]
│   │   ├── ResumeButton           [Button]
│   │   └── QuitButton             [Button]
│   └── Notifications              [Container / layout]
└── EventSystem                    [Input Module]
```

**Canvas** mô tả không gian render và là ranh giới quan trọng của hệ UI. **Panel** là một vùng bố cục/nhóm thành phần, thường là GameObject có `RectTransform` và tùy chọn `Image` làm nền. Từ “Panel” trong Hierarchy là **vai trò thiết kế**, không phải một hệ thống cửa sổ độc lập với quyền điều khiển và vòng đời riêng.

### Các component liên quan

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| `Canvas` | Cho biết UI được vẽ ở đâu và theo chế độ nào | HUD overlay |
| `CanvasScaler` | Chính sách tỷ lệ kích thước UI | Reference 1920×1080 |
| `RectTransform` | Vị trí, kích thước, anchors, pivot và offsets | Căn health bar góc trái |
| `Image` / `RawImage` | Hiển thị sprite/texture | Nền panel, icon, minimap texture |
| `TextMeshProUGUI` | Hiển thị chữ trong uGUI khi có TextMeshPro | Nhãn nhiệm vụ, số đạn |
| `Button` / `Slider` / `Toggle` | UI tương tác; phát event và quản lý trạng thái | Resume, âm lượng |
| `CanvasGroup` | Điều khiển alpha, interactable và blocksRaycasts cho nhóm | Pause overlay |
| `GraphicRaycaster` | Tham gia truy vấn phần tử UI bị pointer nhắm tới | Các nút bấm |
| `EventSystem` + UI Input Module | Điều phối pointer, selection và navigation | Chuột, touch, gamepad |

Một `Canvas` không tự thực hiện logic pause. Một `Button` không tự biết phải đóng menu nào. **Hành vi gameplay** và **bố cục giao diện** nên nối nhau qua component điều phối hoặc event rõ ràng.

### uGUI và UI Toolkit không phải cùng một hệ bố cục

Unity còn có **UI Toolkit** với `UIDocument`, UXML và USS. Nó có cách tổ chức và styling riêng, **không** dùng `Canvas`/`RectTransform` cho visual tree của UI Toolkit như uGUI. Bài này sử dụng **uGUI** vì đề bài trực tiếp nói Canvas, Panel và phân cấp GameObject; không được trộn thuật ngữ Flex layout của UI Toolkit vào hướng dẫn Layout Group của uGUI.

## 2. Chọn Canvas Render Mode theo mục đích

Chọn GameObject chứa `Canvas` rồi xem **Render Mode** trong Inspector.

| Render Mode | Không gian và ứng dụng | Điểm phải kiểm tra |
| --- | --- | --- |
| **Screen Space – Overlay** | UI được đặt theo màn hình, thường dùng HUD và menu | Không cần render camera cho chính Canvas; thứ tự Canvas và sorting |
| **Screen Space – Camera** | UI gắn với một camera để vẽ trong không gian camera | **Render Camera**, Plane Distance, sorting, clipping và camera/pipeline |
| **World Space** | UI là một mặt phẳng/khối trong world, hợp với biển chỉ dẫn hoặc bảng điều khiển 3D | Transform, world size, camera, Event Camera và raycasting |

### Screen Space – Overlay

Phù hợp với HUD cơ bản:

- Thanh máu, số đạn, menu, bảng nhiệm vụ và nút cảm ứng có bố cục cố định tương đối trên màn hình.
- Dễ tư duy theo kích thước màn hình, anchors và Canvas Scaler.
- Không phụ thuộc FOV/độ sâu camera 3D cho vị trí HUD.

**Không đồng nghĩa mọi UI đều phải cùng một Canvas khổng lồ.** Khi phần HUD thay đổi thường xuyên còn menu gần như tĩnh, có thể chia thành các child canvases hoặc nhiều canvas phù hợp để cô lập việc rebuild. Cần kiểm tra thứ tự vẽ/interaction khi chia.

### Screen Space – Camera

Phù hợp khi giao diện cần được vẽ qua camera, muốn kết hợp với một số hiệu ứng/cấu hình compositing nhất định.

1. Chọn `Screen Space – Camera`.
2. Gán đúng **Render Camera**.
3. Cấu hình **Plane Distance** trong khoảng clip của camera.
4. Kiểm tra camera stacking, postprocessing, sorting và event camera theo pipeline.
5. Chạy thử trong player build; đừng mặc định kết quả giao diện và đường hậu xử lý tương tự Overlay ở mọi URP/HDRP version.

**Lỗi phổ biến:** Canvas không gán camera đúng, khiến UI không hiển thị hoặc sự kiện pointer không khớp khi bố cục chuyển thành Camera mode.

### World Space

Ví dụ tên NPC nổi trên đầu, thanh máu 3D, màn hình máy tính trong game hoặc bảng thông báo gắn trên tường:

- `RectTransform` có kích thước hình học ở world; toàn bộ UI có thể xoay/di chuyển như GameObject 3D.
- Cần quyết định **camera nào nhìn thấy**, khoảng cách, culling và tương tác bằng raycast phù hợp.
- Cỡ chữ/Canvas Scale cần thử nghiệm: kích thước 500×200 theo RectTransform không đồng nghĩa 500×200 pixel màn hình.
- UI World Space có thể chịu che khuất/độ sâu tùy render mode/material và cấu hình pipeline.

**Quy tắc chọn:** HUD cố định thường dùng Overlay; UI cần tích hợp vào camera dùng Camera; bảng thông tin như một vật thể 3D dùng World Space. Chỉ dùng World Space cho một pause menu toàn màn hình nếu bạn có lý do gameplay/thiết kế rõ ràng.

## 3. RectTransform: anchors, pivot, size và anchored position

Mỗi phần tử UI uGUI thường có `RectTransform` thay vì `Transform` thuần. Các thuộc tính quan trọng:

- **Anchors Min/Max:** định nghĩa mốc theo phần trăm hình chữ nhật của **parent RectTransform**.
- **Pivot:** điểm bên trong hình chữ nhật con dùng làm tâm đặt vị trí/scale/rotation.
- **Anchored Position:** vị trí của pivot tính từ điểm tham chiếu anchors; hành vi cụ thể phụ thuộc anchors có trùng nhau hay đang stretch.
- **Size Delta:** phần thay đổi kích thước so với vùng anchors; với anchors trùng nhau, thường trực quan như kích thước UI.
- **Offsets Left/Right/Top/Bottom:** xuất hiện khi anchors stretch và diễn đạt khoảng cách tới mép parent.

### Công thức tư duy đơn giản

Với parent kích thước `W×H`, điểm anchor tại `(a_x,a_y)` tương ứng vị trí tham chiếu trong parent theo hệ toạ độ của RectTransform. Khi **anchorMin = anchorMax** và pivot của child được đặt thích hợp, `anchoredPosition` là khoảng lệch của pivot so với điểm neo đó.

Với **anchors stretch** như `anchorMin=(0,0)`, `anchorMax=(1,1)`, child kéo theo toàn bộ kích thước parent, trừ các offsets bạn đặt.

### Ba tình huống thực tế

| UI | Anchors Min/Max | Pivot | Anchored Position / Offsets |
| --- | --- | --- | --- |
| Thanh máu góc trên-trái | (0,1) / (0,1) | (0,1) | (24, −24): cách trái 24, cách trên 24 đơn vị UI |
| Minimap góc trên-phải | (1,1) / (1,1) | (1,1) | (−24, −24) |
| Hộp Pause giữa màn hình | (0.5,0.5) / (0.5,0.5) | (0.5,0.5) | (0,0) |
| Lớp phủ toàn màn hình | (0,0) / (1,1) | Tùy | Left/Right/Top/Bottom = 0 |

**24 đơn vị UI không nhất thiết là 24 pixel vật lý.** Canvas Scaler có thể thay đổi tỷ lệ giữa đơn vị layout và pixel render.

### Anchor Presets và phím Alt/Shift

Các preset trong RectTransform Inspector giúp đặt anchors/pivot/position nhanh, nhưng tổ hợp phím tương tác và biểu hiện có thể khác theo Editor. Kiểm tra **kết quả giá trị anchors, pivot, offsets thực tế** sau khi chọn preset, thay vì chỉ tin biểu tượng trong Inspector.

### Anchor đúng vẫn có thể bị đè bởi Layout Group

Khi một RectTransform là con trực tiếp của **Horizontal/Vertical/Grid Layout Group**, hệ layout có thể điều khiển position/size của nó. Trong trường hợp này, sửa `anchoredPosition` thủ công trên child có thể không có hiệu quả lâu dài. Muốn điều chỉnh kích thước ưu tiên, dùng **LayoutElement** hoặc thay quy tắc parent Layout Group.

## 4. Canvas Scaler và thiết kế theo nhiều độ phân giải

Một menu nhìn đúng ở **1920×1080** có thể bị che khuất ở **1280×720**, bị kéo dài khi màn hình dọc hoặc rơi vào vùng camera cutout. `CanvasScaler` giúp chọn chính sách scale, nhưng **không tự giải quyết tất cả bài toán responsive layout**.

### Ba chế độ quen thuộc

| Canvas Scaler UI Scale Mode | Cách sử dụng | Hạn chế |
| --- | --- | --- |
| **Constant Pixel Size** | Kích thước tương đối cố định theo pixel với Scale Factor | Trên màn hình khác DPI, cảm giác kích thước vật lý có thể khác |
| **Scale With Screen Size** | Scale theo Reference Resolution và Screen Match Mode | Cần anchors/layout/safe area; aspect ratio khác vẫn làm vùng nội dung thay đổi |
| **Constant Physical Size** | Dùng đơn vị vật lý khi có dữ liệu DPI hợp lệ | DPI từ thiết bị có thể thiếu hoặc không chính xác; cần fallback |

Đối với HUD/menu 2D, một lựa chọn thực hành ban đầu:

```text
Canvas Scaler
  UI Scale Mode       = Scale With Screen Size
  Reference Resolution = 1920 × 1080
  Screen Match Mode   = Match Width Or Height
  Match               = 0.5
```

**Không dùng thông số đó như một preset bắt buộc cho mọi trò chơi.** Game portrait/mobile, pixel art và UI nhiều chữ có thể chọn tham chiếu/Match khác để bảo đảm nội dung nằm gọn.

### Ví dụ số liệu: Scale With Screen Size

Trong chế độ Match Width Or Height, về mặt tư duy, scale factor kết hợp tỷ lệ rộng/cao theo dạng log:

\[
s_w=\frac{W_\text{screen}}{W_\text{reference}},
\quad
s_h=\frac{H_\text{screen}}{H_\text{reference}}
\]

\[
s\approx s_w^{1-m}\,s_h^m
\]

Trong đó `m` là **Match** từ 0 (ưu tiên width) đến 1 (ưu tiên height). Công thức này mô tả cách kết hợp tỷ lệ đặc trưng của uGUI và giúp giải thích ý nghĩa setting; hành vi cuối còn phụ thuộc Canvas Scaler/camera và hệ thống UI của phiên bản dự án.

Với tham chiếu **1920×1080**, màn hình **1280×720** có `s_w=s_h=2/3`; bất kỳ Match nào cũng cho `s≈0.667`. Một panel 600 đơn vị tham chiếu có kích thước render lý tưởng khoảng **400 px**, nếu không bị layout khác làm thay đổi.

Với màn hình **1080×1920** (dọc) và Match = 0.5:

\[
s_w=1080/1920=0.5625,\quad
s_h=1920/1080\approx1.7778
\]

\[
s=\sqrt{0.5625\times1.7778}=1
\]

**Nhưng scale = 1 không có nghĩa HUD ngang sẽ vừa màn hình dọc.** Không gian bố cục đã đổi tỷ lệ; các khối rộng có thể tràn ngoài màn hình. Phải dùng anchors, layout nhóm, panel chuyển hàng/cột, giới hạn chiều rộng hoặc thiết kế riêng cho portrait.

### Pixel Perfect và Text

Với pixel art, chọn filter và độ scale nguyên khi cần giữ nét pixel; Pixel Perfect và thiết lập Canvas Scaler có thể giúp tùy pipeline. Tuy nhiên, TextMeshPro/font rendering có logic riêng. Không lấy “chữ răng cưa” làm dấu hiệu Canvas Scaler hỏng nếu atlas font và font size chưa phù hợp.

## 5. Thiết kế phân cấp UI theo mục đích và tần suất cập nhật

Một hierarchy rõ là công cụ **thiết kế và tối ưu**, không chỉ để nhìn gọn Inspector.

```text
UIRoot
├── SafeArea                    [RectTransform, căn vùng hiển thị an toàn]
│   ├── HUDCanvas               [Child Canvas nếu cần cô lập rebuild]
│   │   ├── TopBar
│   │   │   ├── HealthGroup
│   │   │   └── ResourceGroup
│   │   ├── BottomBar
│   │   │   ├── SkillSlots       [HorizontalLayoutGroup]
│   │   │   └── ActionHint
│   │   └── MinimapFrame
│   ├── NotificationCanvas      [Thông báo thay đổi thường xuyên]
│   │   └── ToastContainer
│   └── PauseModalCanvas        [Panel + CanvasGroup]
│       ├── Backdrop
│       └── Dialog
│           ├── Title
│           ├── ButtonList
│           │   ├── ResumeButton
│           │   └── SettingsButton
│           └── Footer
└── BackgroundDecoration         [Có thể full-bleed ngoài SafeArea]
EventSystem
```

### Nguyên tắc đặt tên và quyền sở hữu

- Đặt tên theo **vai trò gameplay/UI**, ví dụ `HealthBar`, `PauseDialog`, không chỉ `Image (12)`.
- Một controller nên sở hữu việc mở/đóng **một vùng chức năng**, không sửa tùy ý các phần UI của hệ khác.
- Prefab hóa những khối lặp lại: `InventorySlot`, `SkillButton`, `QuestRow`.
- Tách dữ liệu UI khỏi đối tượng hiển thị khi phù hợp: hệ combat phát sự kiện máu đổi, HUD cập nhật fill; HUD không tự tính damage.
- Giữ reference qua `[SerializeField]` hoặc cơ chế DI hợp lý; tránh tìm GameObject bằng tên trên toàn scene mỗi frame.

### Tách HUD động khỏi UI tĩnh

Một thanh máu đổi liên tục, bộ đếm đạn đổi thường xuyên và minimap render texture có nhịp cập nhật riêng. Một nền panel tĩnh và khung trang trí ít thay đổi có thể được đặt ở một Canvas khác hoặc child Canvas thích hợp để **giảm ảnh hưởng rebuild**.

Tuy vậy, **càng nhiều Canvas không phải càng nhanh**: chúng có batching/sorting và overhead riêng. Chỉ chia khi profiler chứng minh cấu trúc lớn đang rebuild quá thường xuyên hoặc ownership UI cần tách.

## 6. Thứ tự vẽ, Panel, CanvasGroup và modal overlay

Trong một Canvas thông thường, **thứ tự siblings trong Hierarchy** ảnh hưởng thứ tự vẽ của uGUI. Những phần tử ở sau trong cùng một nhánh thường được vẽ lên trên phần tử trước, nhưng **Canvas lồng nhau, Override Sorting, Sorting Layer/Order và render mode** có thể thay đổi thứ tự tổng thể.

### Bố trí Pause modal

Một pause panel nên có:

- **Backdrop:** một Image tối mờ phủ khu vực cần che; bật Raycast Target nếu backdrop cần **chặn click xuyên xuống gameplay HUD**.
- **Dialog:** vùng chứa Title và các Button, căn giữa vùng safe area.
- **CanvasGroup:** điều khiển hiển thị/chặn pointer cho toàn nhóm.
- **Controller:** quyết định pause/resume, focus, input map và trạng thái hệ gameplay.
- **Thứ tự vẽ:** modal cần nằm **trên HUD**, đồng thời Tooltip/Confirmation dialog có thể nằm cao hơn modal.

**Không coi alpha = 0 là không tương tác.** `CanvasGroup.alpha = 0` làm nội dung trong suốt nhưng không tự ngăn mọi raycast. Khi ẩn bằng CanvasGroup, thường cần đặt đồng thời:

```csharp
group.alpha = 0f;
group.interactable = false;
group.blocksRaycasts = false;
```

Khi mở, khôi phục alpha, interactable và blocksRaycasts. Nhưng **CanvasGroup.blocksRaycasts** chủ yếu ảnh hưởng truy vấn UI Graphic Raycaster; nó không tự vô hiệu hóa các lệnh gameplay phát từ keyboard/gamepad hoặc script không đi qua UI raycast. Việc khóa gameplay input phải có **chủ sở hữu riêng**.

### SetActive và CanvasGroup có tradeoff khác nhau

| Cách ẩn | Ưu điểm | Giới hạn |
| --- | --- | --- |
| `panel.SetActive(false)` | Tắt component/logic trong panel theo vòng đời GameObject; không render UI từ nhánh đó | Chạy `OnDisable`, mất một số state, khi bật có thể phát sinh layout rebuild |
| `CanvasGroup.alpha=0` cùng flags tương tác false | Giữ GameObject/component đang active, thuận tiện fade | Script/update/layout có thể tiếp tục; cần chặn raycast/focus riêng |
| Tắt `Canvas` phụ/Renderer | Có thể ngừng vẽ một vùng có kiểm soát | Không tự tắt mọi script/input và không đồng nghĩa thu hồi bộ nhớ |

Chọn dựa theo **vòng đời mong muốn**. Menu pause cần giữ animation và state? CanvasGroup thuận tiện. Một panel hiếm mở, cấu trúc lớn, có thể dùng SetActive và chịu chi phí rebuild khi mở.

## 7. Layout Groups: phân cấp tự căn thay cho đặt từng pixel

`HorizontalLayoutGroup`, `VerticalLayoutGroup` và `GridLayoutGroup` hỗ trợ parent quyết định vị trí/kích thước con theo quy tắc.

### Ví dụ dãy nút kỹ năng

```text
SkillSlots                      [HorizontalLayoutGroup]
├── SkillSlot_1                [LayoutElement]
│   ├── Icon
│   └── CooldownLabel
├── SkillSlot_2                [LayoutElement]
└── SkillSlot_3                [LayoutElement]
```

Trong `HorizontalLayoutGroup`, bạn có thể đặt Padding, Spacing, Child Alignment và các cờ như Child Control Size/Force Expand tùy ý đồ. Mỗi `SkillSlot` có `LayoutElement` với Preferred Width/Height để giữ các nút đồng đều.

**Không** vừa điều khiển vị trí `SkillSlot_1.anchoredPosition` bằng script mỗi frame vừa để HorizontalLayoutGroup điều khiển cùng thuộc tính; layout sẽ ghi đè/dao động.

### Khi dùng Content Size Fitter?

`ContentSizeFitter` giúp một RectTransform tự điều chỉnh kích thước theo min/preferred size của nội dung. Nó có ích với:

- Một tooltip có chiều cao phụ thuộc số dòng chữ.
- Một item chứa text được localize dài hơn.
- Một container cần tự nở theo nội dung khi có quy tắc bố cục rõ.

Nhưng ContentSizeFitter có thể xung đột với **LayoutGroup đang điều khiển chính kích thước của RectTransform đó**, hoặc tạo vòng quan hệ parent–child gây rebuild liên tục. Trong các tình huống này:

1. Chọn rõ **ai điều khiển kích thước parent**.
2. Dùng `LayoutElement` cho kích thước mong muốn của child.
3. Dùng LayoutGroup ở container để bố trí children.
4. Chỉ thêm ContentSizeFitter tại cấp phù hợp khi không tạo hai hệ đồng thời ghi kích thước.
5. Kiểm tra **Layout Rebuild** trong Profiler và thử với text dài.

### Scroll View và Mask

Một `ScrollRect` thường có `Viewport` chứa `Mask`/`RectMask2D` và `Content` có LayoutGroup, children được tạo theo dữ liệu. Khi số item lớn:

- **Không tạo hàng nghìn UI rows cùng lúc** nếu chỉ vài chục item có thể nhìn thấy.
- Dùng virtualization/recycling với list dài.
- Cân nhắc hạn chế nested LayoutGroup và rebuild toàn cây khi cập nhật mỗi hàng.
- Tắt `Raycast Target` trên Graphic không cần pointer, ví dụ label trang trí.

Masking giúp ẩn nội dung ngoài viewport nhưng **không nhất thiết loại bỏ mọi chi phí layout, simulation hoặc batching**.

## 8. UI thích ứng safe area, màn hình dọc và localization

### Safe area là gì?

Một số thiết bị có camera cutout, notch, góc bo, thanh điều hướng hệ điều hành hoặc vùng không nên đặt nút bắt buộc. `Screen.safeArea` cung cấp một **Rect tính bằng pixel màn hình** theo vùng được hệ thống báo là an toàn để hiển thị nội dung chính.

Thực hành tốt:

- Nền/ảnh trang trí có thể **full-bleed** ra toàn màn hình.
- Nút, HUD và nội dung thiết yếu nằm trong **SafeArea RectTransform**.
- Chạy thử xoay màn hình nếu game hỗ trợ portrait/landscape.
- Không suy từ SafeArea rằng mọi thiết bị đã hết vấn đề: gamepad, overscan TV, OS overlay và UI scale accessibility có thể cần thêm margin.

### C# căn SafeArea dưới Canvas Overlay

Tạo `SafeAreaPanel.cs` và gắn lên GameObject `SafeArea`. Điều kiện đơn giản của ví dụ: nó là **con trực tiếp của một RectTransform full-screen** dưới **Screen Space – Overlay Canvas**; không có Layout Group trên parent đang điều khiển RectTransform này.

```csharp
using UnityEngine;

[RequireComponent(typeof(RectTransform))]
public sealed class SafeAreaPanel : MonoBehaviour
{
    private RectTransform rectTransform;
    private Rect previousSafeArea;
    private int previousWidth = -1;
    private int previousHeight = -1;

    private void Awake()
    {
        rectTransform = GetComponent<RectTransform>();
    }

    private void OnEnable()
    {
        ApplySafeArea();
    }

    private void Update()
    {
        // Chỉ áp lại khi độ phân giải/orientation/safe area đổi.
        if (Screen.width != previousWidth ||
            Screen.height != previousHeight ||
            !Screen.safeArea.Equals(previousSafeArea))
        {
            ApplySafeArea();
        }
    }

    private void ApplySafeArea()
    {
        if (rectTransform == null ||
            Screen.width <= 0 || Screen.height <= 0)
            return;

        Rect area = Screen.safeArea;

        Vector2 min = new Vector2(
            area.xMin / Screen.width,
            area.yMin / Screen.height);

        Vector2 max = new Vector2(
            area.xMax / Screen.width,
            area.yMax / Screen.height);

        rectTransform.anchorMin = min;
        rectTransform.anchorMax = max;
        rectTransform.offsetMin = Vector2.zero;
        rectTransform.offsetMax = Vector2.zero;

        previousSafeArea = area;
        previousWidth = Screen.width;
        previousHeight = Screen.height;
    }
}
```

**Giải thích:** Screen.safeArea được chuẩn hóa về anchors trong miền 0..1 của **toàn màn hình**. Child stretch theo vùng đó với offsets = 0. Với một Canvas Scaler thông thường, việc dùng **anchors tương đối** giúp tránh phải tự quy đổi từng pixel theo scaleFactor.

**Giới hạn:** ví dụ giả định parent trải toàn màn hình và không dùng viewport camera tùy biến. Nếu Canvas nằm trong `Screen Space – Camera` có viewport khác toàn màn hình, camera stacking hoặc UI World Space, phải chuyển tọa độ đúng sang không gian RectTransform tương ứng; không áp nguyên công thức Screen.safeArea/Screen.width cho mọi loại Canvas.

### Localization và layout chữ

Khi “Play” thành một chuỗi dài hơn bằng ngôn ngữ khác, nút cố định 100 đơn vị có thể cắt chữ. Để kiểm thử:

- Dùng TextMeshPro và font asset/fallback phù hợp với ngôn ngữ, gồm dấu tiếng Việt.
- Cho text wrap/truncate theo quy tắc thiết kế, đặt preferred width/height có chủ đích.
- Dùng LayoutGroup để nút/khoảng cách thích ứng, tránh tọa độ tuyệt đối của từng nhãn.
- Thử UI scale lớn hơn để phục vụ người có nhu cầu đọc chữ lớn.
- Bảo đảm nút cảm ứng đủ vùng nhấn so với kích thước hiển thị trên thiết bị; kiểm tra thật, không chỉ nhìn trên Game view.

## 9. EventSystem, raycast và keyboard/gamepad navigation

uGUI dùng **EventSystem** và Input Module để điều phối pointer clicks, selection, submit/cancel và navigation.

### Cấu hình cần đủ

1. Scene có **một EventSystem đang phục vụ luồng UI** theo thiết kế, tránh hai EventSystem tranh quyền.
2. Canvas có `GraphicRaycaster` khi muốn các `Graphic/Selectable` trong canvas nhận pointer input.
3. Input Module phải phù hợp với hệ input của dự án: **Standalone Input Module** thuộc workflow legacy, còn **Input System UI Input Module** dùng với **Input System package** và action mappings phù hợp.
4. Các `Button` đang active và interactable; nếu có CanvasGroup parent, kiểm tra `interactable` và `blocksRaycasts`.
5. Canvas World Space/Camera có event camera, raycasters và thiết lập tương ứng.
6. Với gamepad/keyboard, `Navigation` và **selected GameObject** phải hợp lý khi đổi panel.

**Không cài cả hai UI Input Modules lên một EventSystem rồi hy vọng chúng cùng xử lý ổn định.** Chọn một workflow phù hợp dự án, kiểm tra input action bindings và platform.

### Raycast Target trên Image/Text

Một `Image` trong suốt toàn màn hình vẫn có thể **chặn click** nếu `Raycast Target` được bật và nó nằm phía trên nút. Đây là lỗi điển hình: nhìn thấy ResumeButton nhưng nhấn không được.

Cách kiểm tra:

- Tạm tắt **Raycast Target** trên ảnh trang trí và label không cần tương tác.
- Giữ bật trên **Backdrop** nếu muốn modal chặn click vào HUD phía sau.
- Kiểm tra CanvasGroup flags của parent và thứ tự vẽ.
- Kiểm tra UI đang được một Graphic khác che, kể cả khi alpha=0.
- Nếu gameplay có raycast vật lý từ chuột/touch, không để nó xử lý click xuyên qua UI một cách vô ý; dùng API EventSystem phù hợp và pointer ID tương ứng với input system/touch đang dùng.

### Keyboard/gamepad focus

Menu có thể click bằng chuột nhưng không di chuyển lựa chọn bằng gamepad vì **không có phần tử nào được selected**. Khi mở modal:

1. Chọn nút đầu tiên, ví dụ ResumeButton, bằng `EventSystem.current.SetSelectedGameObject`.
2. Đặt Navigation Automatic/Explicit hợp lý, tránh vòng nhảy sang nút của panel đang ẩn.
3. Khi đóng, khôi phục selected item trước đó nếu còn hợp lệ.
4. Kiểm tra thao tác **Submit/Cancel** và trạng thái disabled button.
5. Nếu dùng nhiều player/local multiplayer, cần giải pháp input/UI phù hợp mỗi người chơi; một EventSystem toàn scene không tự hỗ trợ mọi trường hợp split-screen.

**Raycast và navigation là hai luồng tương tác liên quan nhưng không giống nhau.** `blocksRaycasts=false` không bảo đảm selected element đã được dọn hoặc không còn nhận Submit từ một hệ tùy biến.

## 10. Ví dụ C#: điều khiển Pause Panel không làm rối hierarchy

Ví dụ dưới đây đặt script trên **UIRoot hoặc UIManager luôn active**, còn panel Pause có `CanvasGroup` để ẩn/hiện. Nó:

- Giữ lại `Time.timeScale` trước khi pause, rồi đặt về 0.
- Tạm tắt một số script input gameplay do bạn chọn trong Inspector và **ghi nhớ trạng thái trước đó**.
- Mở modal, chặn raycast vào UI phía dưới và đặt focus cho nút Resume.
- Khi Resume, khôi phục input và scale; panel ẩn.
- Khi chính controller bị disable giữa lúc pause, dọn trạng thái.

Tạo `PausePanelController.cs`:

```csharp
using UnityEngine;
using UnityEngine.EventSystems;

public sealed class PausePanelController : MonoBehaviour
{
    [SerializeField] private CanvasGroup pauseGroup;
    [SerializeField] private GameObject resumeButton;
    [SerializeField] private Behaviour[] gameplayInputScripts =
        new Behaviour[0];

    private bool[] previousEnabled;
    private float previousTimeScale;
    private GameObject previousSelected;
    private bool isPaused;

    private void Awake()
    {
        SetPauseVisual(false);
    }

    public void OpenPause()
    {
        if (isPaused || pauseGroup == null)
            return;

        previousTimeScale = Time.timeScale;

        previousEnabled =
            new bool[gameplayInputScripts.Length];

        for (int i = 0; i < gameplayInputScripts.Length; i++)
        {
            Behaviour script = gameplayInputScripts[i];
            if (script == null) continue;

            previousEnabled[i] = script.enabled;
            script.enabled = false;
        }

        EventSystem events = EventSystem.current;
        previousSelected = events != null
            ? events.currentSelectedGameObject
            : null;

        isPaused = true;
        Time.timeScale = 0f;
        SetPauseVisual(true);

        if (events != null && resumeButton != null)
            events.SetSelectedGameObject(resumeButton);
    }

    public void ResumeGame()
    {
        if (!isPaused)
            return;

        // Demo có một chủ sở hữu pause/timeScale duy nhất.
        Time.timeScale = previousTimeScale;

        if (previousEnabled != null)
        {
            for (int i = 0; i < gameplayInputScripts.Length; i++)
            {
                Behaviour script = gameplayInputScripts[i];
                if (script != null)
                    script.enabled = previousEnabled[i];
            }
        }

        previousEnabled = null;
        isPaused = false;
        SetPauseVisual(false);

        EventSystem events = EventSystem.current;

        if (events != null)
        {
            if (previousSelected != null &&
                previousSelected.activeInHierarchy)
                events.SetSelectedGameObject(previousSelected);
            else
                events.SetSelectedGameObject(null);
        }

        previousSelected = null;
    }

    private void SetPauseVisual(bool visible)
    {
        if (pauseGroup == null) return;

        pauseGroup.alpha = visible ? 1f : 0f;
        pauseGroup.interactable = visible;
        pauseGroup.blocksRaycasts = visible;
    }

    private void OnDisable()
    {
        if (isPaused)
            ResumeGame();
    }
}
```

### Thiết lập trong Editor

1. Tạo `PauseOverlay` là child của vùng UI, stretch theo parent; thêm Image làm backdrop nếu cần chặn UI phía sau.
2. Gắn `CanvasGroup` vào `PauseOverlay`.
3. Tạo `PauseDialog` và `ResumeButton`; gán Button OnClick tới `PausePanelController.ResumeGame`.
4. Gắn `PausePanelController` lên GameObject **không bị tắt khi menu mở** (ví dụ `UIRoot`).
5. Kéo `PauseOverlay.CanvasGroup` vào `pauseGroup`, kéo `ResumeButton` vào `resumeButton`.
6. Trong `gameplayInputScripts` chỉ gán các script nhận input gameplay cần khóa; **không gán PausePanelController, EventSystem hoặc các UI Input Module** mà menu cần sử dụng.
7. Gọi `OpenPause()` từ hành động Pause của input/controller phù hợp. Khi menu đang mở, bảo đảm có cách gọi Resume từ UI hoặc input Cancel.
8. Chạy thử mouse và gamepad; xác minh click phía sau không xuyên vào gameplay.

### Những điều script cố ý chưa giải quyết

- `Time.timeScale = 0` thường dừng tiến trình vật lý FixedUpdate và các hệ dùng scaled time; **không tự dừng âm thanh, mọi animation dùng unscaled time hoặc mọi input**. Mỗi hệ cần policy pause riêng.
- Nếu game có nhiều nguồn pause (menu, dialog hệ thống, cutscene), **không** để mỗi controller tự đặt rồi khôi phục timeScale không phối hợp. Production nên có **PauseService** với token/owner/ref-count và cơ chế ưu tiên.
- Panel vẫn active khi alpha=0. Nếu script bên trong panel Update liên tục, vẫn tiêu tốn CPU; dùng `SetActive` hoặc cơ chế điều khiển lifecycle phù hợp khi cần.
- Nếu một GameObject trong `gameplayInputScripts` bị Destroy/replaced trong lúc pause, reference có thể không còn hợp lệ; cần ownership/scene transition rõ ràng.
- Khôi phục previousSelected không đồng nghĩa nó luôn còn interactable; với menu phức tạp, phải chọn focus hợp lệ hơn thay vì giữ reference cũ.
- Ví dụ không tự kích hoạt Button trong Pause với timeScale=0, nhưng EventSystem vẫn có thể xử lý UI input nếu cấu hình UI/Input System đúng. Animation mở panel nên dùng **unscaled time** nếu cần chạy trong lúc pause.
- Với thiết bị mobile không có keyboard, menu Pause phải có nút hoặc vùng thao tác **có thể chạm được**.

## 11. Tổ chức HUD dựa trên dữ liệu, không cập nhật mọi thứ mỗi frame

Một HUD thường cần hiển thị số máu, đạn, cooldown và nhiệm vụ. Nếu mỗi label dùng `Update()` để truy vấn toàn bộ gameplay state và gán `text` lại mỗi frame, bạn có thể tạo những thay đổi UI không cần thiết.

**Mô hình phù hợp:**

```mermaid
flowchart LR
    G["Gameplay Health / Inventory / Quest"] -->|"State changed event"| P["UI Presenter / HUD Controller"]
    P --> H["HealthBar fill"]
    P --> A["Ammo Text"]
    P --> Q["Quest Label"]
    I["Input UI"] -->|"Intent: Resume / Select"| C["Gameplay Controller"]
```

Ví dụ một thanh máu chỉ cập nhật khi health thay đổi:

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class HealthBarView : MonoBehaviour
{
    [SerializeField] private Image fillImage;

    public void SetHealth(float current, float maximum)
    {
        if (fillImage == null)
            return;

        float ratio = maximum > 0f
            ? Mathf.Clamp01(current / maximum)
            : 0f;

        fillImage.fillAmount = ratio;
    }
}
```

Trong Inspector, đặt Image Type của `fillImage` thành **Filled** và cấu hình Fill Method/hướng phù hợp. Hệ gameplay hoặc presenter gọi `SetHealth` khi có sự kiện health change. View không tự biết ai gây damage; nó nhận một giá trị đã chuẩn hóa.

**Lưu ý:** mỗi lần đổi `fillAmount` có thể làm UI cần cập nhật geometry/batching của Canvas; vẫn tốt hơn tạo ra các thay đổi không cần thiết trên mọi widget mỗi frame. Cooldown có thể cần cập nhật theo thời gian, nhưng không nhất thiết cần làm trùng nhiệm vụ với hàng chục presenter độc lập.

## 12. Hiệu năng UI: Canvas rebuild, layout và overdraw

### Canvas rebuild là gì?

Khi UI hierarchy, layout, text, mesh hoặc một số thuộc tính đồ họa thay đổi, Unity có thể phải **tính lại layout, geometry và batching** cho Canvas hoặc các phần liên quan. Điều này có thể tốn CPU, đặc biệt khi một Canvas rất lớn chứa nhiều thành phần thay đổi thường xuyên.

Các nguồn thường gặp:

- Thay `RectTransform`/layout của nhiều phần tử.
- Text thay đổi kích thước/nội dung liên tục.
- Thêm/xóa hàng trăm item trong ScrollRect.
- Lồng nhiều LayoutGroup/ContentSizeFitter tạo chuỗi cập nhật.
- Bật/tắt nhóm UI lớn theo khung hình.
- Canvas có nhiều Graphic, ảnh trong suốt phủ lớn và nhiều material.

### Những cách tối ưu theo tác dụng thực tế

| Biện pháp | Mục tiêu | Không nên hiểu lầm |
| --- | --- | --- |
| Tách Canvas tĩnh/động | Cô lập phạm vi rebuild/batching | Nhiều Canvas hơn luôn tốt hơn |
| Chỉ đổi text/size khi giá trị đổi | Giảm cập nhật UI không cần thiết | Mọi Update UI đều bị cấm |
| Dùng LayoutGroup đúng cấp | Giảm code căn thủ công, tránh cạnh tranh | LayoutGroup luôn rẻ hơn anchor đơn giản |
| Tắt Raycast Target cho ảnh/text trang trí | Giảm công việc GraphicRaycaster | Tắt raycast trên mọi Graphic, kể cả nút |
| Giảm Image alpha phủ toàn màn hình | Giảm overdraw GPU | Alpha=0 tự làm mọi script ngừng |
| Virtualize danh sách dài | Giảm số phần tử/lượt layout | ScrollRect tự ảo hóa mọi item |
| Dùng sprite atlas khi phù hợp | Giảm đổi texture/material và batching overhead | Atlas lớn luôn tiết kiệm bộ nhớ |
| Reuse prefab item/pool UI | Giảm Instantiate/Destroy khi cập nhật list | Pool tự reset event listeners/text/state |
| Giảm nested layout không cần thiết | Giảm số phép layout | Không được dùng layout group nào |
| Profile trên thiết bị đích | Tìm đúng CPU/GPU bottleneck | Editor FPS đủ thay build profiling |

### Batching và sibling order

Các UI Graphics trong cùng Canvas có thể batch khi material/texture/state và thứ tự vẽ cho phép. Một Image đè lên các phần tử khác có thể ngăn batching hoặc gây nhiều lớp alpha overdraw. **Không thay sibling order chỉ để giảm draw calls** nếu làm modal bị che hoặc làm người dùng không thấy nội dung quan trọng.

Với UI dùng TextMeshPro, sự thay đổi font atlas/material cũng có thể ảnh hưởng batching. Quan sát **Profiler**, **Frame Debugger** và UI Profiler module (nếu phiên bản có) trên scene đo cụ thể trước khi đổi cấu trúc.

### Quy tắc thực tế

Một health bar thay mỗi khi nhận damage không cần đổi cả hierarchy. Một popup xuất hiện vài lần/phút không cần bị giữ trong một hệ update chạy liên tục. Một minimap đang render mỗi frame có chi phí GPU khác với một khung Image trang trí tĩnh. **Tách theo tần suất và trách nhiệm**, không chỉ theo tên “HUD” hay “Panel”.

## 13. Quy trình xây dựng một UI gameplay có thể mở rộng

### Bước 1 — Quy định màn hình mục tiêu và trạng thái UI

Ví dụ game hành động chạy landscape với baseline **1920×1080**, hỗ trợ **1280×720**, **2560×1440** và một màn hình điện thoại có cutout. UI có các trạng thái:

- **Gameplay:** HUD hiển thị, Pause ẩn.
- **Paused:** HUD có thể vẫn nhìn thấy, PauseOverlay chặn click và chọn ResumeButton.
- **Victory/Defeat:** panel kết quả xuất hiện thay modal Pause theo quyền điều phối UI.
- **Dialogue:** vùng chữ có thể dài, phải thích nghi localization.

### Bước 2 — Tạo UIRoot và SafeArea

1. Tạo **GameObject > UI > Canvas** hoặc menu tương ứng của Unity; khi tạo uGUI UI, Editor có thể tự thêm EventSystem nếu scene chưa có.
2. Chọn **Screen Space – Overlay** cho HUD.
3. Thêm `CanvasScaler`, dùng **Scale With Screen Size**, Reference 1920×1080, Match 0.5 cho thí nghiệm đầu.
4. Thêm `GraphicRaycaster` nếu chưa có.
5. Tạo `SafeArea` stretch toàn màn hình dưới Canvas và gắn `SafeAreaPanel`.
6. Giữ background trang trí full-screen ngoài SafeArea nếu muốn; đặt các nút và text thiết yếu trong SafeArea.

### Bước 3 — Căn các panel

1. Tạo `TopBar`, anchor ở top stretch theo chiều ngang, đặt padding trái/phải.
2. Gắn `HealthGroup` vào top-left và `MinimapFrame` vào top-right bằng anchors/pivot hợp lý.
3. Tạo `BottomBar` và `SkillSlots`; dùng HorizontalLayoutGroup cùng LayoutElement cho các slot.
4. Tạo `PauseOverlay` stretch SafeArea, thêm backdrop và dialog căn giữa.
5. Kiểm tra thứ tự vẽ để Pause nằm trên HUD và tương tác bên dưới bị chặn.
6. Đặt `TextMeshProUGUI` cho chữ, kiểm tra tiếng Việt và trường hợp text dài.

### Bước 4 — Gắn hành vi

1. `PausePanelController` chạy trên manager luôn active; Pause button/input gọi `OpenPause`.
2. ResumeButton OnClick gọi `ResumeGame`.
3. `HealthBarView` nhận cập nhật từ hệ health qua event/presenter; tránh truy vấn lặp.
4. Kiểm tra cả chuột, touch (nếu mobile) và gamepad/keyboard; khi mở Pause cần chọn focus.
5. Nếu có UI input action maps riêng, chuyển input mode có chủ đích thay vì chỉ đặt Time.timeScale.

### Bước 5 — Xác minh và tối ưu

1. Đổi Game view Aspect/Resolution qua nhiều giá trị; kiểm tra anchors/layout.
2. Thử safe area simulator hoặc build trên thiết bị có cutout.
3. Thử text dài, font size lớn, nhiều quest notifications.
4. Profile một cảnh đang chơi và mở/đóng Pause nhiều lần.
5. Chỉ chia Canvas thành nhiều nhóm khi profiler cho thấy một vùng UI gây rebuild đáng kể.

## 14. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Health bar lệch khỏi góc khi đổi độ phân giải | Anchors đặt ở Center, dùng tọa độ tuyệt đối | Kiểm tra anchorMin/Max, pivot và offsets |
| Panel không phủ hết màn hình | Anchors không stretch hoặc có offsets dư | Đặt min=(0,0), max=(1,1), offsets=0 |
| UI quá nhỏ trên điện thoại | CanvasScaler không phù hợp DPI/reference | Thử Scale With Screen Size, text size và density |
| HUD tràn ở portrait | Chỉ scale mà không thiết kế lại bố cục | Reflow nhóm UI/thiết kế layout portrait |
| Nút không click được dù nhìn thấy | Image vô hình ở trên raycast, CanvasGroup flags, thiếu GraphicRaycaster | Kiểm tra hierarchy, raycastTarget và EventSystem |
| Gamepad không chọn được nút | Không SetSelectedGameObject hoặc navigation sai | Chọn ResumeButton khi modal mở |
| Pause panel ẩn nhưng vẫn bắt input | Alpha=0, blocksRaycasts còn true | Đặt đồng thời alpha/interactable/blocksRaycasts |
| Click menu làm nhân vật bắn | Input gameplay không bị khóa và raycast lọt | Tách input mode, dùng EventSystem/UI checks |
| Nội dung bị notch che | Không có safe area container | Căn controls trong Screen.safeArea |
| UI mất chữ khi đổi ngôn ngữ | Font fallback thiếu, container fixed size | Kiểm tra TMP font, wrap, LayoutElement |
| Scroll View giật với nhiều rows | Instantiate ồ ạt, nested layouts/rebuild | Virtualization/recycling, profile layout |
| Panel mở/đóng gây spike | Tái tạo nhiều UI objects/layout lớn | Reuse, phân tách Canvas có đo |
| UI World Space khó nhấn | Event Camera/raycaster/input setup sai | Kiểm tra event camera và các Collider/raycaster cần thiết |
| Background che HUD | Sorting canvas hoặc sibling order không phù hợp | Kiểm tra sorting layer/order và nested Canvas |
| Anim pause không chạy khi timeScale=0 | Animator/animation dùng scaled time | Dùng unscaled time policy cho UI |
| Hai Canvas cùng hiển thị không đúng thứ tự | Override Sorting hoặc render mode khác | Xem sorting của từng Canvas và camera |
| UI quá đắt GPU | Nhiều Image alpha/blur/fullscreen, overdraw | Frame Debugger/GPU profiler |
| Text cập nhật mỗi frame gây rebuild | Presenter gán text dù không đổi | Update theo event hoặc khi giá trị khác |

**Trình tự debug:** xác định Canvas Render Mode → RectTransform anchors/pivot → Canvas Scaler → phân cấp/sorting → EventSystem/raycast → layout ownership → render/performance. Đừng đổi Camera FOV để chữa một nút HUD sai anchors trên Overlay Canvas.

## 15. Ma trận kiểm thử UI

Dùng scene `UIHierarchyLab` có UIRoot, HUD, PauseOverlay, Scroll View thử nghiệm và các nút chức năng. Thực hiện trên cùng phiên bản Unity/pipeline được dự án dùng.

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| UI-01 | Chạy 1920×1080 | HUD đúng vùng, Pause căn giữa |
| UI-02 | Chuyển 1280×720 | CanvasScaler scale, UI không tràn/cắt |
| UI-03 | Chuyển 2560×1440 | UI giữ tỷ lệ đọc được |
| UI-04 | Chạy màn hình portrait nếu sản phẩm hỗ trợ | Bố cục không bị đè/chồng; có reflow khi cần |
| UI-05 | Mô phỏng safe area/cutout | Nút bắt buộc ở vùng an toàn |
| UI-06 | Health đổi từ 100 xuống 50 | Fill thay đúng, không rebuild cả HUD vô cớ |
| UI-07 | Bấm Pause | Panel hiện, input gameplay được khóa |
| UI-08 | Bấm Resume | timeScale/input trở về trạng thái trước |
| UI-09 | Click vùng ngoài dialog khi paused | Không click xuyên xuống nút HUD/gameplay |
| UI-10 | Dùng gamepad/keyboard | Focus chuyển hợp lý, Resume dùng Submit được |
| UI-11 | Pause ẩn bằng CanvasGroup | Không có GraphicRaycast bất ngờ tới menu ẩn |
| UI-12 | Text được localize dài hơn 2× | Không cắt chữ quan trọng, layout mở rộng hợp lý |
| UI-13 | Tạo 100 quest items thử nghiệm | Layout vẫn đúng; đo CPU/rebuild |
| UI-14 | Chuyển Overlay sang Screen Space – Camera trong bản thử | Có Render Camera và raycast/sorting đúng |
| UI-15 | World Space UI trên một bảng tương tác | Chọn được control với event camera phù hợp |
| UI-16 | Chia static/dynamic subcanvas trong bản thử | Đo rebuild/draw calls trước–sau, không chỉ số Canvas |
| UI-17 | Mở/đóng Pause 50 lần | Không mất focus, không bị kẹt timeScale=0 |
| UI-18 | Player build trên thiết bị đích | Hiển thị, input, safe area và frame time đạt yêu cầu |

**Không ghi PASS chỉ vì giao diện đẹp trong Game view.** Với UI-18, cần thử input thực, các vùng tương tác, DPI/độ phân giải, trình đọc chữ và hiệu năng của player build.

## 16. Bài tập tổng hợp: HUD và Pause menu thích ứng

**Bối cảnh:** bạn phát triển một arena 3D trong **GAME_UNITY**. Game có thanh máu góc trên-trái, minimap góc trên-phải, ba nút kỹ năng ở cạnh dưới và một pause menu ở giữa. Màn hình tham chiếu **1920×1080**; thiết bị thử có **1280×720** và một màn hình có safe area. Cấu hình CanvasScaler ban đầu là Scale With Screen Size, Match Width Or Height = 0.5.

### Dữ kiện

| Thành phần | Quy tắc |
| --- | --- |
| HealthBar | Anchor top-left, pivot top-left, margin 24 đơn vị UI |
| MinimapFrame | Anchor top-right, pivot top-right, margin 24 |
| SkillSlots | Anchor bottom-center; HorizontalLayoutGroup, 3 slot |
| PauseOverlay | Stretch theo SafeArea; backdrop chặn click xuyên |
| ResumeButton | Nút được focus khi Pause mở |
| Game input | Phải tạm khóa trong lúc paused, không làm tắt EventSystem |
| UI scale tham chiếu | 1920×1080, Match = 0.5 |
| Màn hình thử A | 1280×720 |
| Màn hình thử B | 1080×1920, chỉ khi dự án hỗ trợ portrait |
| Safe area | Controls quan trọng luôn nằm trong vùng an toàn |

### Phần thực hành

1. Tạo cây UI như mục 5; chia rõ HUD, notifications, Pause và SafeArea.
2. Đặt đúng anchors/pivot/offsets cho HealthBar, MinimapFrame và PauseOverlay.
3. Gắn CanvasScaler với dữ liệu trên; tính scale factor cho màn hình 1280×720 theo công thức tư duy.
4. Nếu thử portrait 1080×1920, giải thích vì sao scale factor có thể bằng 1 ở Match 0.5 nhưng bố cục vẫn cần thay đổi.
5. Tạo SkillSlots bằng HorizontalLayoutGroup và LayoutElement; đổi từ 3 lên 5 nút để kiểm tra layout.
6. Gắn `SafeAreaPanel` và kiểm tra mọi nút thiết yếu không nằm dưới cutout/navigation bar.
7. Tạo `PausePanelController`, gán ResumeButton và thử chuột + gamepad; bảo đảm Pause không chặn chính UI input.
8. Thêm `HealthBarView` và kết nối sự kiện health thay đổi. Tránh đặt `fillAmount` giống hệt mỗi frame mà không có lý do.
9. Cố ý bật Raycast Target cho một ảnh trong suốt phủ dialog rồi debug vì sao ResumeButton không nhấn được.
10. Đo Layout/Canvas rebuild khi mở Pause 50 lần và cập nhật nhiều quest rows; cân nhắc tách Canvas chỉ khi có bằng chứng.
11. Chạy bản build trên một thiết bị thực; ghi ảnh các độ phân giải, thời gian frame CPU/GPU và kết quả tương tác.

### Tự đối chiếu

**1. Thanh máu góc trên-trái cần đặt anchor và pivot ra sao?**

`anchorMin = anchorMax = (0,1)`, `pivot = (0,1)`, `anchoredPosition = (24,−24)` là cấu hình trực quan khi muốn giữ margin 24 đơn vị layout.

**2. Scale factor lý tưởng cho 1280×720 so với 1920×1080 là bao nhiêu?**

Cả width và height đều bằng **2/3** tham chiếu, nên `s≈0.667`. Panel rộng 600 đơn vị layout tương đương khoảng **400 px** render trong mô hình đơn giản.

**3. Màn hình portrait 1080×1920, Match 0.5 có scale factor bao nhiêu?**

`s_w=0.5625`, `s_h≈1.7778`, nên `s≈√(0.5625×1.7778)=1`. Dù scale xấp xỉ 1, **aspect ratio đã đổi** và cần bố cục responsive, không chỉ scale UI.

**4. Đặt CanvasGroup.alpha = 0 có đủ để ẩn Pause khỏi raycast không?**

Không. Cần tắt `blocksRaycasts` và `interactable`; cũng dọn UI focus nếu đang trỏ vào control ẩn. Nếu muốn ngừng các script bên trong, có thể cần SetActive/lifecycle policy khác.

**5. Vì sao Button nhìn thấy nhưng không click được?**

Một `Graphic` trong suốt hoặc panel ở layer vẽ cao hơn vẫn có thể có `Raycast Target` và chặn click. Kiểm tra GraphicRaycaster, CanvasGroup, EventSystem và sibling/sorting order.

**6. Vì sao không tạo một Canvas riêng cho mỗi nhãn chữ?**

Mỗi Canvas có overhead và tổ chức batching/sorting riêng. Chỉ nên tách những nhóm thay đổi khác nhịp hoặc cần sorting độc lập **sau khi có số liệu Profiler**.

**7. Khi timeScale=0, gameplay có luôn dừng hoàn toàn không?**

Không. Vật lý FixedUpdate và các hệ dùng scaled time thường dừng tiến độ, nhưng UI input, script và audio có thể còn chạy theo cơ chế riêng. Phải có một chính sách pause nhất quán và không tắt EventSystem khi vẫn cần Resume.

## 17. Ghi nhớ

- **Canvas** là nền tảng render UI trong uGUI; **Panel** là nhóm/khung bố cục, không tự tạo logic gameplay.
- **RectTransform anchors/pivot** quyết định UI bám vào vùng nào; **CanvasScaler** quyết định tỷ lệ, không tự sửa bố cục ở mọi aspect ratio.
- **Hierarchy tốt** tách HUD, modal, notification và những khối thường thay đổi; prefab hóa phần lặp để dễ bảo trì.
- **Layout Groups/LayoutElement** nên sở hữu vị trí/kích thước theo quy tắc; tránh nhiều hệ ghi vào cùng RectTransform.
- **CanvasGroup, sibling sorting và GraphicRaycaster** quyết định khả năng nhìn thấy/nhận pointer; **EventSystem** quản lý selection và navigation.
- **Safe area** bảo vệ UI quan trọng khỏi notch/cutout; nền trang trí có thể tiếp tục full-bleed.
- **Pause UI** cần điều phối input, focus và timeScale; không chỉ bật/tắt một panel.
- **Hiệu năng** phụ thuộc Canvas rebuild, số Graphic, layout, text, draw calls và overdraw; tối ưu theo Profiler, không theo số lượng Canvas cảm tính.
- **Kiểm thử trên thiết bị đích** xác nhận layout, touch/gamepad, độ rõ chữ và frame time thực tế.

Khi thiết kế một giao diện Unity, hãy hỏi: **“Ai chịu trách nhiệm về bố cục, ai có quyền tương tác, thành phần nào phải thích ứng với màn hình và nhóm nào thường xuyên thay đổi?”** Trả lời rõ bốn câu hỏi đó giúp hệ UI của **GAME_UNITY** nhất quán, dễ mở rộng và không làm gián đoạn trải nghiệm gameplay trên các thiết bị khác nhau.
