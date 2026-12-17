# Thiết lập camera, culling mask và các lớp hiển thị trong Unity

## 1. Bài toán và kết quả cần đạt

Trong một trò chơi Unity, camera chính cần thấy địa hình và nhân vật, camera vũ khí góc nhìn thứ nhất cần hiển thị riêng tay/súng, còn HUD phải hiện trên màn hình dù nhân vật đi vào hang tối. Với game 2D, nền, nhân vật, vật thể tiền cảnh và hiệu ứng phải chồng lên nhau theo thứ tự có chủ đích. Các trường hợp này thường được mô tả chung là “chia layer”, nhưng **Unity có nhiều loại layer với ý nghĩa khác nhau**.

Bài thuộc chương **Render pipeline** của module **GAME_UNITY**: từ scene, GameObject, prefab và component `Camera` tới việc kết xuất hình ảnh trên thiết bị đích. Trọng tâm là thiết lập **Camera**, **Culling Mask**, **Sorting Layer**, thứ tự hiển thị và cách kết hợp nhiều camera trong render pipeline phù hợp.

Sau bài học, bạn có thể:

- Phân biệt **GameObject Layer**, **Camera Culling Mask**, **Sorting Layer**, **Order in Layer** và **Rendering Layer Mask**.
- Thiết lập Camera để chỉ render các đối tượng phù hợp, nhưng không vô tình thay đổi luật physics hoặc bật/tắt GameObject.
- Tạo camera chính và camera overlay trong **URP với Universal Renderer**, hiểu Base/Overlay, Clear Depth và thứ tự render.
- Cấu hình bố cục 2D bằng `SpriteRenderer`, `SortingGroup`, `Canvas` thay vì tạo camera phụ không cần thiết.
- Kiểm tra clipping, projection, viewport và xử lý sự cố “Game view không thấy vật thể dù Scene view vẫn thấy”.
- Dùng C# để kiểm tra/chuyển culling mask an toàn, đo chi phí qua Frame Debugger và Profiler, thử trên nhiều tỉ lệ màn hình.

**Phạm vi phiên bản:** Tên một số mục trong Camera Inspector, cách sắp thứ tự camera và công cụ render pass có khác biệt giữa **Built-in Render Pipeline**, **URP** và **HDRP**; các thao tác thực hành bên dưới ưu tiên **Unity 6 + URP Universal Renderer**. Không sao chép nguyên cấu hình camera stacking sang URP 2D Renderer hoặc HDRP.

## 2. Camera nằm ở đâu trong render pipeline?

```text
Scene: GameObject + Transform + Renderer + Material
                          │
Camera: View / Projection / Culling Mask / Clipping
                          │
             Lọc đối tượng cần vẽ
                ├─ Frustum culling
                ├─ GameObject Layer (Culling Mask)
                └─ Occlusion culling (khi phù hợp)
                          │
            Render pipeline / Renderer
                ├─ Opaque và depth
                ├─ Transparent, sprites, effects
                ├─ Additional passes / post-processing
                └─ Kết hợp camera và UI
                          │
                Screen / Render Texture
```

**Camera không tự vẽ mọi GameObject.** Nó chỉ xét các đối tượng có thành phần rendering phù hợp, nằm trong vùng nhìn và vượt qua các bước lọc. Một GameObject vẫn có thể tồn tại, cập nhật `MonoBehaviour`, va chạm bằng Collider và nhận input dù **không được camera hiện tại vẽ**.

| Pipeline | Ngữ cảnh sử dụng | Cách tổ chức nhiều camera |
| --- | --- | --- |
| **Built-in** | Dự án cũ, shader và workflow Built-in | Camera riêng với `Depth`/`Clear Flags`; xử lý thứ tự cần xem mục tiêu render |
| **URP Universal Renderer** | Game 3D và nhiều dự án đa nền tảng | **Base + Overlay Camera Stack** hoặc các Base Camera độc lập |
| **URP 2D Renderer** | Sprite, 2D Light, Tilemap | Dùng một camera với Sorting Layer, 2D Renderer và Canvas; **không hỗ trợ URP Overlay Camera Stacking** theo workflow trên |
| **HDRP** | Dự án 3D chất lượng hình ảnh cao | Camera, Custom Pass và **HDRP Compositor** theo workflow HDRP; không dùng URP Camera Stack API |

Trước khi sửa Camera, hãy biết render pipeline hiện tại của project: xem **Project Settings → Graphics** và các thiết lập Quality đang áp dụng. Có `UniversalRenderPipelineAsset`/HDRP asset được gán hay không là một phần cấu hình quan trọng. Tên menu có thể khác giữa các bản Unity.

## 3. Ba loại “layer” thường bị nhầm

### 3.1. GameObject Layer và Camera Culling Mask

Mỗi GameObject có **một** `Layer`, thường đặt trong Inspector ở phần thông tin GameObject hoặc bằng `gameObject.layer`. Layer này được dùng bởi nhiều hệ thống: Camera culling, physics layer matrix, raycast/filter, light culling trong những workflow nhất định và logic tùy chỉnh.

`Camera.cullingMask` là **bitmask 32 bit** chọn các **GameObject Layer** camera được phép xét để render. Ví dụ:

```text
GameObject layers:
  Environment       (tường, sàn)
  Characters        (nhân vật, NPC)
  FirstPersonWeapon (tay/súng nhìn gần)

WorldCamera.cullingMask  = Environment | Characters
WeaponCamera.cullingMask = FirstPersonWeapon
```

Nếu `FirstPersonWeapon` bị loại khỏi `WorldCamera.cullingMask`, camera chính không vẽ mesh tay/súng. **Mesh không biến mất khỏi scene**; collider và script vẫn có thể chạy nếu component/hierarchy còn active. Nếu muốn súng không chạm thế giới, phải giải quyết trong **Layer Collision Matrix/collider setup** riêng, không chỉ bằng Culling Mask.

### 3.2. Sorting Layer và Order in Layer

**Sorting Layer** là hệ thống sắp thứ tự vẽ đặc biệt hữu ích cho **SpriteRenderer**, **TilemapRenderer** và một số renderer/Canvas. Một SpriteRenderer có:

- `sortingLayerName` hoặc `sortingLayerID`: nhóm sắp xếp như `Background`, `Characters`, `Foreground`.
- `sortingOrder` (Order in Layer): số nguyên ưu tiên **trong cùng Sorting Layer**; thường số lớn được vẽ phía trước số nhỏ trong ngữ cảnh sprite/transparent sorting phù hợp.

Hai sprite có cùng GameObject Layer `Gameplay` vẫn có thể nằm trên **Sorting Layer khác nhau**. Ngược lại, chọn Sorting Layer `Foreground` **không làm camera bắt đầu vẽ** nếu GameObject Layer của sprite bị loại khỏi Culling Mask.

Với các sprite có cùng Sorting Layer/Order, Unity còn xét **sorting mode, khoảng cách tới camera và cấu hình rendering**. Không nên chỉ dựa vào thứ tự các GameObject trong Hierarchy để quyết định sprite nào ở trước.

### 3.3. Rendering Layer Mask

**Rendering Layer Mask** (ví dụ `Renderer.renderingLayerMask`) là một **mặt nạ khác** được dùng bởi các tính năng hỗ trợ rendering layers như lọc ánh sáng, hiệu ứng hoặc render pass tùy pipeline. Nó **không phải** `gameObject.layer` và **không thay Camera.cullingMask`.

Ví dụ một MeshRenderer có GameObject Layer `Characters` nhưng Rendering Layer Mask `CharacterLighting`; camera vẫn phải cho phép `Characters` để xem model. Việc ánh sáng nào tác động lên model cần cấu hình **Light/Rendering Layers** tương ứng và kiểm tra tính năng của pipeline.

| Thuộc tính | Nằm ở đâu? | Điều khiển chính | Không điều khiển |
| --- | --- | --- | --- |
| **GameObject Layer** | GameObject | Nhóm layer cho culling, physics, query... | Thứ tự sprite một cách trực tiếp |
| **Camera Culling Mask** | Camera | Camera xét render các GameObject Layer nào | Trạng thái active, Collider, luật gameplay |
| **Sorting Layer** | SpriteRenderer/TilemapRenderer/SortingGroup... | Nhóm thứ tự vẽ 2D | Camera culling theo GameObject Layer |
| **Order in Layer** | Renderer có sorting | Ưu tiên vẽ trong Sorting Layer | Vị trí world thực hoặc va chạm |
| **Rendering Layer Mask** | Renderer/Light hoặc pass liên quan | Lọc rendering/lighting theo pipeline | GameObject Layer hoặc Sorting Layer |

**Quy ước nhóm đề xuất:** tên GameObject Layer mô tả **ai cần nhìn hoặc tương tác** (`Environment`, `Characters`, `FirstPersonWeapon`); tên Sorting Layer mô tả **vị trí thị giác trong khung 2D** (`Background`, `Gameplay`, `Foreground`). Không dùng một hệ layer để giả làm hệ kia.

## 4. Thiết lập Camera quan trọng trước khi chia layer

Mở GameObject có component `Camera` trong Inspector. Một số nhãn khác nhau theo pipeline nhưng cần hiểu những tham số sau:

| Thuộc tính Camera | Câu hỏi cần trả lời | Sai thường gặp |
| --- | --- | --- |
| **Projection**: Perspective/Orthographic | Game 3D phối cảnh hay 2D không phối cảnh? | Dùng Perspective cho 2D rồi ngạc nhiên vì độ sâu làm sprite đổi kích thước |
| **Field of View / Orthographic Size** | Bao nhiêu nội dung nằm trong khung? | FOV quá hẹp hoặc ortho size sai khiến nhân vật ngoài màn hình |
| **Near / Far Clipping Planes** | Vật ở độ sâu nào được hiển thị? | Near quá lớn cắt vũ khí gần camera; Far quá nhỏ làm đối tượng xa biến mất |
| **Culling Mask** | Camera được render layer nào? | Vật có Renderer nhưng layer không thuộc mask |
| **Background / Clear** | Màu/depth buffer được khởi tạo thế nào? | Camera phụ vô tình xóa hình từ camera trước |
| **Viewport Rect / Target Texture** | Kết quả vẽ chiếm vùng màn hình hoặc RenderTexture nào? | Camera đang vẽ vào texture khác, viewport rỗng hoặc nằm ngoài khung |
| **Occlusion Culling** | Có bỏ qua vật đã bị hình học khác che không? | Nhầm với việc bỏ layer khỏi Culling Mask |
| **Rendering / Post-processing options** | Bóng, HDR, AA, volume nào được áp dụng? | Overlay camera áp hiệu ứng khác kỳ vọng |

### 4.1. Clipping không phải culling mask

`Camera.nearClipPlane` và `farClipPlane` giới hạn hình học theo độ sâu **trong hướng camera**. Nếu một vật nằm quá gần hoặc quá xa, thêm GameObject Layer của nó vào Culling Mask **không sửa được clipping**. Tương tự, vật nằm phía sau camera hoặc ngoài frustum không xuất hiện dù nằm trong mask.

Với camera Perspective, `fieldOfView` là góc nhìn dọc trong nhiều workflow Unity; với Orthographic, `orthographicSize` là **nửa chiều cao vùng nhìn theo world units**. Khi tỷ lệ màn hình đổi, chiều rộng thế giới nhìn thấy cũng thay đổi.

### 4.2. Occlusion Culling khác Culling Mask

**Frustum culling** loại đối tượng ngoài vùng nhìn. **Camera Culling Mask** loại layer không mong muốn. **Occlusion culling** có thể bỏ qua đối tượng bị môi trường che khi tính năng/cấu hình hỗ trợ. Bỏ Culling Mask đúng **không đảm bảo** hiệu năng tốt nếu còn quá nhiều đối tượng; ngược lại, bật occlusion culling không làm mọi object bị che tự động dừng script/physics.

### 4.3. Đích render và nhiều camera

Camera có thể vẽ ra màn hình hoặc `RenderTexture`. Camera minimap có thể render xuống texture hiển thị trên `RawImage`, và dùng mask khác Main Camera. Đây là **hai lượt render** có chi phí riêng; Camera phụ dù culling mask rỗng vẫn có thể phát sinh chi phí pipeline. Nếu minimap không cần cập nhật mỗi frame, cân nhắc giảm tần suất theo nhu cầu và profiler.

## 5. Ví dụ 3D: Base Camera + Overlay Camera trong URP

**Tình huống:** Game góc nhìn thứ nhất cần vẽ thế giới 3D và nhân vật ở camera chính, còn bàn tay/súng của người chơi được vẽ bằng camera phụ để điều chỉnh FOV riêng và tránh bị near clipping. Đây là một trường hợp camera stacking phổ biến.

### 5.1. Chuẩn bị layer và prefab

Trong **Edit → Project Settings → Tags and Layers**, tạo các GameObject Layer:

- `Environment`: tường, sàn, cửa, prop môi trường.
- `Characters`: NPC, model nhân vật thế giới.
- `FirstPersonWeapon`: mesh bàn tay/súng dùng riêng cho người chơi nhìn từ mắt.

Đặt `PFB_Player/FirstPersonVisual` và các mesh con vào `FirstPersonWeapon`. **Không tự động đổi layer toàn bộ prefab Player** nếu collider, raycast hoặc physics đang dựa vào layer `Player`. Camera layer nên phân loại đúng phần **visual**, còn layer gameplay/physics vẫn có thể cần giữ riêng theo cấu trúc prefab.

```text
PFB_Player
├── Motor / Collider (GameObject Layer: Player)
├── FirstPersonVisual (GameObject Layer: FirstPersonWeapon)
│   ├── Arms
│   └── Gun
├── WorldVisual (GameObject Layer: Characters)
└── CameraRig
    ├── WorldCamera  (URP Base)
    └── WeaponCamera (URP Overlay)
```

### 5.2. Cấu hình trong Inspector

1. Kiểm tra project đang dùng **URP Universal Renderer** (không phải **2D Renderer**).
2. Đặt `WorldCamera` thành **Render Type = Base**, Culling Mask chỉ gồm `Environment`, `Characters` và những layer 3D thật sự cần xem. **Bỏ `FirstPersonWeapon`**.
3. Đặt `WeaponCamera` thành **Render Type = Overlay**, Culling Mask chỉ gồm `FirstPersonWeapon`. Đặt vị trí/góc phù hợp với camera thế giới; FOV của overlay có thể khác nếu thiết kế viewmodel yêu cầu.
4. Trong Inspector của **WorldCamera**, mở **Camera Stack** và thêm `WeaponCamera`; thứ tự Overlay trong stack là thứ tự xử lý render.
5. Xem **Clear Depth** trên overlay: bật khi muốn vũ khí được vẽ vượt depth thế giới; tắt khi muốn nó bị che theo depth hiện có. Thử trực tiếp, vì thiết kế vũ khí và post-processing có thể yêu cầu kết quả khác nhau.
6. Nếu dùng HUD uGUI **Screen Space - Overlay**, UI có thể hiển thị sau kết xuất scene mà **không cần một camera riêng**.
7. Chạy game, quan sát khi sát tường và mở Frame Debugger để xác minh mỗi camera chỉ vẽ layer dự định.

**Hai cảnh báo quan trọng:**

- Một camera loại **Overlay** không nằm trong Camera Stack của Base **không tự render ra màn hình**. Trong Unity 6 URP, Camera Stacking chỉ được hỗ trợ với **Universal Renderer**; **URP 2D Renderer không chạy vòng render của Overlay Camera theo mô hình này**.
- **Camera Stack không phải công tắc miễn phí**: mỗi camera vẫn cần culling/render; dùng nhiều overlay có thể tăng overdraw, draw calls, post-processing và chi phí GPU. Chỉ thêm khi cần khác biệt thực sự về FOV, depth, render pass hoặc thứ tự.

### 5.3. Base Camera, Overlay Camera và thứ tự hiển thị

Với URP, **Base Camera** mở đầu kết xuất tới màn hình hoặc RenderTexture; những **Overlay Camera** được ghép theo thứ tự trong stack. Nếu scene có nhiều Base Camera độc lập, chúng được sắp xếp theo cấu hình **Priority** và mục tiêu render theo tài liệu URP của phiên bản đang dùng. **Đừng suy luận theo `Camera.depth` kiểu Built-in khi đang cấu hình URP.**

Không bật `WorldCamera.cullingMask` cho layer súng đồng thời `WeaponCamera` cũng vẽ layer súng, vì có thể dẫn tới mesh bị render hai lần. Nếu vũ khí bị xuyên tường hoặc quá to, còn phải kiểm tra **Clear Depth, near clip, FOV và vị trí camera**; thay culling mask không tự giải quyết các nguyên nhân này.

### 5.4. Nếu dự án dùng Built-in hoặc HDRP

Trong **Built-in**, nhiều Camera có thể dùng `Depth` và `Clear Flags` để ghép ảnh theo thứ tự; hãy kiểm tra tùy chọn xóa buffer để camera sau không ghi đè ảnh của camera trước.

Trong **HDRP**, dùng camera và các workflow HDRP như **Custom Pass** hoặc **Compositor** khi cần kết hợp hình; **không** tìm `Render Type = Overlay`/`Camera Stack` giống URP. Camera vẫn có **Culling Mask**, nhưng đường kết xuất và UI/lighting khác.

Nếu mục tiêu chỉ là “ẩn/hiện một loại object”, **một camera với Culling Mask phù hợp** thường đủ; không cần dựng camera stack.

## 6. 2D: Sorting Layer, Order in Layer và Sorting Group

Khi dựng game 2D dùng SpriteRenderer/TilemapRenderer, cấu hình gợi ý:

| Thành phần | Sorting Layer | Order in Layer | Kết quả mong muốn |
| --- | --- | ---: | --- |
| Bầu trời, phông cảnh | `Background` | 0 | Nằm sau vùng chơi |
| Tilemap mặt đất | `Gameplay` | -10 | Nằm sau nhân vật khi phù hợp |
| Sprite nhân vật | `Gameplay` | 0 | Trước mặt đất trong ví dụ |
| Hiệu ứng đánh trúng | `Gameplay` | 20 | Trước nhân vật |
| Cây che khuất một phần | `Foreground` | 0 | Nằm trước nhân vật |

Thứ tự **Sorting Layer** được xác định trong **Tags and Layers → Sorting Layers**; **Order in Layer** chỉ so sánh trong một Sorting Layer. Các số trên là **quy ước minh họa**, cần điều chỉnh theo phối cảnh level và cách Unity phân loại vật liệu transparent/opaque.

### 6.1. Sorting Group cho nhân vật gồm nhiều sprite

Một prefab nhân vật có nhiều SpriteRenderer: chân (`sortingOrder=-1`), thân (`0`), vũ khí (`1`). Nếu hai nhân vật đứng gần nhau mà không có `SortingGroup`, các bộ phận có thể bị **xen kẽ** giữa hai prefab tùy thứ tự render.

```text
PFB_Character (SortingGroup: Gameplay, Order=0)
├── BackArm  (SpriteRenderer, local order=-1)
├── Body     (SpriteRenderer, local order=0)
└── FrontArm (SpriteRenderer, local order=1)

PFB_Enemy (SortingGroup: Gameplay, Order=5)
├── Body
└── Weapon
```

`SortingGroup` giúp nhóm SpriteRenderer con được sắp xếp như một **đơn vị tương đối với nhóm khác**, trong khi thứ tự nội bộ vẫn được xử lý trong nhóm. Nếu dùng nhiều nhóm lồng nhau, kiểm tra thứ tự parent/child group theo nhu cầu; không mặc định chỉ thêm SortingGroup là mọi trường hợp sprite depth đều đúng.

### 6.2. Độ sâu, transparency sort và isometric

Trong 2D top-down/isometric, có thể muốn vật thể có **Y world thấp hơn** xuất hiện **trước** vật thể phía trên. Cần thiết kế **Transparency Sort Mode / Custom Axis** hoặc cập nhật sortingOrder theo quy ước rõ. Khi đã dùng Sorting Layer/Order, đừng đồng thời đặt Z của mỗi sprite rất xa nhau để “ép thứ tự” mà không kiểm soát clipping và camera.

Một phép gán `sortingOrder = -Mathf.RoundToInt(y * scale)` có thể phục vụ prototype isometric, nhưng cần xử lý **pivot đặt ở chân**, SortingGroup của prefab, giới hạn integer và giá trị scale. Đây là **thứ tự hiển thị**, không phải thay đổi vị trí thật của Collider2D.

## 7. Canvas và UI: khi nào Culling Mask có tác dụng?

| Canvas Render Mode | Cách vẽ | Quan hệ với Camera Culling Mask |
| --- | --- | --- |
| **Screen Space - Overlay** | UI được vẽ trong không gian màn hình, độc lập camera scene thông thường | **Không ẩn UI chỉ bằng cách bỏ layer UI khỏi camera culling mask** |
| **Screen Space - Camera** | UI dùng camera được gán ở `Render Camera` | Cần cấu hình camera, plane distance, sorting và pipeline theo mode |
| **World Space** | Canvas tồn tại như hình học trong world | Camera phải nhìn thấy nó theo GameObject Layer và vùng nhìn |

Với **Screen Space - Overlay**, điều khiển thứ tự nhiều Canvas qua `Sort Order`/`sortingOrder` và cấu trúc Canvas phù hợp; không dựng “UI Camera” chỉ để vẽ HUD cơ bản. Với **World Space UI**, kiểm tra layer, camera culling mask, khoảng cách, near/far clipping, Canvas sorting và liệu nó bị vật khác che như một đối tượng world hay không.

### 7.1. UI không giống SpriteRenderer

Một `Image` trong uGUI có thể hiển thị trước mọi sprite dù bạn đổi Sorting Layer của SpriteRenderer. Điều này không nhất thiết là lỗi: Canvas và SpriteRenderer **không phải lúc nào cũng có cùng cơ chế sort**.

Nếu muốn icon 3D xoay trong menu:

- **Cách A:** dùng camera riêng render prefab 3D vào `RenderTexture` rồi hiển thị texture qua `RawImage`.
- **Cách B:** với URP Universal Renderer, có thể dùng Camera Stack nếu cần phối hợp scene 3D và viewmodel theo workflow phù hợp.
- **Cách C:** dùng sprite/image đã render sẵn cho icon đơn giản, thường ít tốn tài nguyên hơn.

Chọn theo yêu cầu hình ảnh và chi phí GPU thực tế, không mặc định mọi UI đều cần Overlay Camera.

## 8. Ví dụ C#: đặt và kiểm tra Camera Culling Mask an toàn

Tạo các layer `Environment`, `Characters` và `FirstPersonWeapon` trong **Tags and Layers** trước khi chạy. Script sau đặt toàn bộ mask từ một danh sách tên layer **sau khi đã xác nhận chúng tồn tại**, tránh lỗi do `LayerMask.NameToLayer` trả về **-1**.

Tạo `CameraLayerMaskController.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.Rendering
{
    public sealed class CameraLayerMaskController : MonoBehaviour
    {
        [SerializeField] private Camera _camera;
        [SerializeField] private string[] _visibleLayers =
        {
            "Environment", "Characters"
        };

        [ContextMenu("Apply Visible Layers")]
        public void ApplyVisibleLayers()
        {
            if (_camera == null || _visibleLayers == null)
            {
                Debug.LogError("Thiếu Camera hoặc danh sách layer.", this);
                return;
            }

            int mask = 0;
            foreach (string layerName in _visibleLayers)
            {
                int index = LayerMask.NameToLayer(layerName);
                if (index < 0)
                {
                    Debug.LogError(
                        "Layer chưa tồn tại: " + layerName, this);
                    return; // Không ghi mask dở dang.
                }

                mask |= 1 << index;
            }

            _camera.cullingMask = mask;
            Debug.Log(
                "Camera mask: " + _camera.cullingMask, this);
        }

        public void SetLayerVisible(string layerName, bool visible)
        {
            if (_camera == null) return;

            int index = LayerMask.NameToLayer(layerName);
            if (index < 0)
            {
                Debug.LogWarning(
                    "Layer không tồn tại: " + layerName, this);
                return;
            }

            int bit = 1 << index;
            if (visible)
                _camera.cullingMask |= bit;
            else
                _camera.cullingMask &= ~bit;
        }
    }
}
```

**Cách dùng:** gắn script lên `CameraRig` hoặc chính camera, gán trường `_camera`, chọn `Apply Visible Layers` trong Context Menu của component. Với các nút debug/Settings, có thể gọi `SetLayerVisible("Characters", false)` để ẩn nhân vật **trên camera được gán**, rồi gọi `true` để hiển thị lại.

**Đọc bitmask:** `LayerMask.GetMask("Environment", "Characters")` cũng tạo mask từ tên layer, nhưng script dùng `NameToLayer` để **phát hiện tên sai** trước khi ghi camera. `LayerMask.NameToLayer("NoSuchLayer")` trả về `-1`; tuyệt đối không tự làm `1 << -1` để tạo mask.

Đây là code **thay Camera mask**, không đổi layer của prefab, không sửa collider và không dừng script. Đừng dùng nó làm giải pháp chống gian lận kiểu “ẩn enemy thì enemy không gây damage”; AI và physics vẫn hoạt động.

### 8.1. C# đọc các hệ layer để chẩn đoán

Tạo `RenderLayerAudit.cs`:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

namespace MiniRunner.Rendering
{
    public sealed class RenderLayerAudit : MonoBehaviour
    {
        [SerializeField] private Camera _camera;
        [SerializeField] private Renderer _renderer;
        [SerializeField] private SpriteRenderer _sprite;
        [SerializeField] private SortingGroup _sortingGroup;

        [ContextMenu("Audit Render Layers")]
        public void Audit()
        {
            if (_renderer != null)
            {
                int goLayer = _renderer.gameObject.layer;
                bool maskIncludesLayer = _camera != null &&
                    (_camera.cullingMask & (1 << goLayer)) != 0;

                Debug.Log(
                    "Renderer GameObject Layer=" +
                    LayerMask.LayerToName(goLayer) +
                    ", selected by Camera Culling Mask=" +
                    maskIncludesLayer +
                    ", Rendering Layer Mask=" +
                    _renderer.renderingLayerMask, this);
            }

            if (_sprite != null)
            {
                Debug.Log(
                    "Sprite Sorting Layer=" +
                    _sprite.sortingLayerName +
                    ", Order in Layer=" + _sprite.sortingOrder, this);
            }

            if (_sortingGroup != null)
            {
                Debug.Log(
                    "SortingGroup Layer ID=" +
                    _sortingGroup.sortingLayerID +
                    ", Order=" + _sortingGroup.sortingOrder, this);
            }
        }
    }
}
```

**Giới hạn audit:** `maskIncludesLayer = true` chỉ chứng minh camera **cho phép xét layer**; không chứng minh vật thật sự được vẽ. Vật còn có thể ở ngoài frustum, ngoài clipping planes, bị occlusion, renderer disabled, shader không tương thích hoặc bị vật khác che. Cả `Renderer.isVisible` cũng không phải “đang hiện trên Main Camera”: trong Editor hay khi có nhiều camera, nó có thể phản ánh khả năng nhìn thấy từ camera khác. Để biết draw call và pass thực, dùng **Frame Debugger**.

## 9. Render Objects và Rendering Layers trong URP

Khi muốn vẽ hiệu ứng outline/x-ray hoặc render một số vật bằng material thay thế, URP **Render Objects Renderer Feature** có thể lọc theo **GameObject Layer Mask**, render queue và shader pass rồi áp override ở một injection point của pipeline.

Một ví dụ kiến trúc:

```text
URP Universal Renderer
  ├─ Opaque Objects
  ├─ Transparent Objects
  └─ Render Objects Feature
       ├─ Event: AfterRenderingOpaques (tùy mục tiêu)
       ├─ Filter Layer Mask: Characters
       └─ Depth Test / Override Material: chỉ cho outline/x-ray
```

**Đừng nhầm:** trường **Layer Mask** trong Render Objects Feature thường lọc **GameObject Layer**; còn **Rendering Layer Mask** là cơ chế mask khác được các tính năng như lighting/filter pass sử dụng tùy cấu hình. Muốn kiểm soát chính xác, đọc **Inspector của feature đang dùng** thay vì suy đoán chỉ từ từ “Layer”.

Với URP custom pass và một số shader, **Render Queue**, depth test, transparent sorting và material cũng tác động thứ tự hiển thị. Đổi Sorting Layer không buộc mesh 3D opaque đi xuyên qua z-buffer; muốn hiệu ứng “luôn ở trên”, cần thiết kế render pass/depth policy tương ứng, đồng thời cân nhắc tính đúng của ánh sáng và performance.

## 10. Kiểm tra và sửa lỗi “vật không hiện trong Game view”

Đừng chỉnh ngẫu nhiên camera đến khi vật xuất hiện. Đi theo thứ tự:

1. **GameObject/Renderer còn active?** Kiểm tra `activeInHierarchy` và component renderer enabled; prefab instance có material/shader hợp lệ?
2. **Đúng Camera?** Có nhiều camera, Camera `enabled` chưa, Camera đang vẽ vào màn hình hay `RenderTexture`?
3. **GameObject Layer đúng?** Xem layer trên **GameObject chứa Renderer**, không chỉ root prefab.
4. **Culling Mask có layer ấy?** Kiểm tra bằng Inspector hoặc `RenderLayerAudit`.
5. **Trong frustum và clipping planes?** Kiểm tra camera position, rotation, FOV/ortho size, near/far và aspect.
6. **Có bị che hoặc alpha 0?** Xem geometry, depth test, material, render queue, sorting và occlusion culling.
7. **Đúng hệ pipeline?** Shader Built-in có thể không render như mong đợi trong URP/HDRP; Overlay Camera có thuộc Camera Stack hợp lệ?
8. **Với Sprite/UI:** kiểm tra Sorting Layer/Order, SortingGroup, Canvas Render Mode, render camera, Canvas sorting order.
9. **Dùng Frame Debugger và Profiler:** xác minh pass nào xử lý object, có draw call hay bị loại trước khi vẽ.

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| NPC có Collider nhưng không nhìn thấy | Camera bỏ layer của Renderer hoặc mesh disabled | GameObject Layer, Culling Mask, Renderer enabled |
| Súng góc nhìn thứ nhất được vẽ hai lần | Layer súng nằm trong cả Base và Overlay mask | Chia mask không chồng lên nhau ở các camera |
| WeaponCamera không render gì | Overlay chưa được thêm vào stack hoặc đang dùng 2D Renderer | Universal Renderer, Render Type, Camera Stack |
| Camera overlay làm súng phủ cả tường | Clear Depth đang bỏ qua depth thế giới | Kiểm tra Clear Depth / chính sách depth, vị trí súng |
| Sprite cây luôn ở sau nhân vật | Sorting Layer/Order hoặc distance sort không đúng | Xem SpriteRenderer/SortingGroup, transparency sort |
| Các bộ phận hai nhân vật xen kẽ | Thiếu SortingGroup trên prefab nhiều sprite | Gộp nhóm và cấu hình Order của từng nhóm |
| UI Overlay vẫn hiện sau khi tắt layer UI trên camera | UI là Screen Space - Overlay | Ẩn UI qua Canvas/visibility hoặc thay render mode phù hợp |
| Vật quá gần camera bị cắt | Near Clip Plane | Đổi khoảng camera/model, near clip trong giới hạn hợp lý |
| Một camera vẽ ra màn hình phụ/ô nhỏ | Viewport Rect, Target Texture hoặc Display sai | Kiểm tra output camera |
| Project đổi URP nhưng vật liệu hồng | Shader không tương thích pipeline | Chọn/chuyển đổi shader/material phù hợp |
| Bật nhiều camera khiến GPU chậm | Overdraw, culling/render bổ sung, post-processing | Frame Debugger, GPU Profiler, thiết bị đích |

## 11. Thực hành: tổ chức hình ảnh cho MiniRunner

**Scene thực hành:** `RenderLayersLab` có nền 3D, ba NPC, một viewmodel súng góc nhìn thứ nhất và một HUD uGUI. Project dùng **Unity 6 + URP Universal Renderer**. Có thêm hai SpriteRenderer mô phỏng nền/tiền cảnh để thực hành Sorting Layer; không cần biến scene thành game 2D hoàn chỉnh.

### 11.1. Nhiệm vụ

1. Tạo GameObject Layer `Environment`, `Characters` và `FirstPersonWeapon`. Đặt đúng từng Renderer trong prefab; giữ layer physics/gameplay của root nếu luật va chạm đang phụ thuộc nó.
2. Tạo `WorldCamera` (Base) với Culling Mask = `Environment | Characters`. Tạo `WeaponCamera` (Overlay) với Culling Mask = `FirstPersonWeapon`, thêm Overlay vào Camera Stack của Base.
3. Đặt tay/súng ở sát camera, thử **Clear Depth** bật và tắt. Ghi lại tác động khi súng đi vào cạnh tường; không coi mọi trường hợp “vẽ súng trước tường” là lỗi render pipeline.
4. Tạo Canvas HUD `Screen Space - Overlay` với thanh HP và nút Pause; thử loại layer `UI` khỏi Culling Mask và quan sát tại sao HUD vẫn hiển thị.
5. Tạo Sorting Layers `Background`, `Gameplay`, `Foreground`. Đặt hai SpriteRenderer vào các lớp khác nhau; thay `Order in Layer` để xác nhận thứ tự.
6. Tạo prefab nhân vật 2D gồm ba sprite (tay sau, thân, tay trước), cho hai bản sao chồng gần nhau; thêm `SortingGroup` lên prefab để loại hiện tượng bộ phận trộn giữa hai nhân vật.
7. Gắn `CameraLayerMaskController` và `RenderLayerAudit` vào GameObject debug. Kiểm tra lớp đang được render và thử ẩn/hiện riêng `Characters`.
8. Chạy ở màn hình `16:9`, `21:9`, `9:16` và khi thay near/far clip. Kiểm tra vật bị che/cắt là do frustum, clipping hay layer.
9. Dùng **Window → Analysis → Frame Debugger** và **Profiler** để so sánh số lượt render khi bật/tắt WeaponCamera; thử trên build của thiết bị mục tiêu nếu có.

### 11.2. Ma trận kiểm thử tối thiểu

| Ca | Thay đổi | Kết quả mong đợi |
| --- | --- | --- |
| A | Chỉ bật WorldCamera | Thấy môi trường + NPC, không thấy mesh FirstPersonWeapon |
| B | Bật WeaponCamera đúng Camera Stack | Thấy thêm viewmodel súng; không nhân đôi NPC |
| C | Bỏ `Characters` khỏi WorldCamera | NPC biến khỏi camera đó, logic/Collider vẫn tồn tại |
| D | Bỏ `FirstPersonWeapon` khỏi WeaponCamera | Súng không được camera overlay vẽ, môi trường vẫn bình thường |
| E | Overlay Render Type nhưng không nằm trong stack | Overlay không render lên màn hình |
| F | Chuyển URP sang 2D Renderer (chỉ trong scene dự phòng) | Workflow Overlay Camera Stacking không được hỗ trợ |
| G | Đổi Sorting Layer/Order của sprite | Thứ tự hai sprite thay đổi, không cần đổi GameObject Layer |
| H | Bật SortingGroup cho prefab ba sprite | Các bộ phận mỗi prefab được sắp thứ tự như một nhóm |
| I | Tắt layer UI của Camera nhưng HUD Screen Space - Overlay còn active | HUD vẫn được vẽ theo Canvas, không phải Culling Mask |
| J | Đặt vật ngoài near/far | Không thấy vật dù Camera Culling Mask cho phép layer |
| K | Tăng số Overlay Camera | Profiler/Frame Debugger có thêm chi phí culling/render, nhất là vùng phủ lớn |

### 11.3. Bài tập tính và tự đối chiếu

**Đề bài:** WorldCamera render `Environment` và `Characters`; WeaponCamera render `FirstPersonWeapon`; HUD là Screen Space - Overlay. Tại một thời điểm có 10 NPC: 7 đang nằm trong frustum của WorldCamera, 3 ở phía sau camera; trong 7 NPC đó, 2 bị che hoàn toàn bởi tường. Giả định không có các hình thức culling đặc biệt khác.

1. Nếu WorldCamera bỏ `Characters` khỏi Culling Mask, có bao nhiêu NPC thuộc layer ấy được WorldCamera **xét render**? Chuyện gì xảy ra với `Update` và Collider của 10 NPC?
2. Nếu WorldCamera cho phép `Characters`, **frustum culling** sẽ loại bao nhiêu NPC trong tình huống? Khi **occlusion culling** thích hợp đã hoạt động đúng cho hai NPC bị che, còn bao nhiêu NPC tiềm năng cần vẽ?
3. Bật WeaponCamera có giúp WorldCamera tìm đường đến Player hoặc giải quyết va chạm của súng không? Vì sao?
4. Khi WorldCamera bỏ layer `UI` nhưng HUD Screen Space - Overlay vẫn còn, vì sao HUD vẫn xuất hiện?
5. Với SpriteRenderer A/B cùng Sorting Layer `Gameplay` có `sortingOrder=2` và `sortingOrder=8`, sprite nào được ưu tiên vẽ trước trong tình huống sort sprite thông thường? Nếu Sprite B nằm trên GameObject Layer bị camera loại, việc tăng `sortingOrder` có giúp nó xuất hiện không?

**Tự đối chiếu:**

- Khi bỏ `Characters`, **0 NPC của layer đó** được camera ấy xét render. `Update` và Collider vẫn chạy bình thường nếu GameObject/component còn active; Culling Mask không thay luật gameplay.
- Khi layer được cho phép, **3 NPC phía sau camera** bị loại bởi frustum. Còn 7 ứng viên; nếu occlusion culling được cấu hình và phát hiện hoàn toàn hai NPC bị che, còn **5** NPC có thể cần được vẽ. Đây là mô hình số lượng đối tượng, **không** phải bảo đảm số draw calls thực tế vì skinned meshes, submeshes, LOD và batching.
- WeaponCamera là hệ kết xuất; không tự điều khiển AI/Physics.
- HUD `Screen Space - Overlay` không phụ thuộc camera culling mask của world camera.
- Trong sorting sprite thông thường, `Order=2` được vẽ trước `Order=8`. Nhưng nếu B bị Camera Culling Mask loại, tăng Order không khiến B xuất hiện.

## 12. Hiệu năng và quy tắc cho dự án có nhiều camera

Khi thiết kế render pipeline cho mobile/PC/console, cần phân biệt **đúng về hình ảnh** và **đủ nhanh trên GPU**:

- **Mỗi camera là một lượt xử lý:** culling và render thêm; một camera không vẽ gì vẫn có thể có overhead. Đừng dùng một camera cho mỗi icon hoặc mỗi sprite nếu Sorting Layer/Canvas đã giải quyết được.
- **Hạn chế overdraw:** nhiều camera vẽ chồng cùng vùng màn hình, transparent sprites hoặc UI toàn màn hình có thể vẽ lại cùng pixel; đo bằng Frame Debugger/Rendering Debugger.
- **Không dùng layer vô tổ chức:** GameObject Layer có giới hạn số bit và còn được physics, camera, raycast chia sẻ. Thống nhất quy ước với gameplay/physics trước khi tạo hàng loạt layer.
- **Camera và GPU target:** thay tỉ lệ màn hình, Render Scale, MSAA, HDR, post-processing và depth texture có thể ảnh hưởng frame time nhiều hơn vài câu lệnh chỉnh mask.
- **Không suy luận từ số GameObject:** một GameObject có nhiều Renderer/material/submesh có thể phát sinh nhiều draw calls; SRP Batcher, instancing và render passes ảnh hưởng kết quả thực.
- **Tách visual layer khỏi gameplay layer có chủ đích:** với prefab phức tạp, chỉ đổi layer visual child cần camera phụ; đừng làm hỏng collision matrix hoặc raycast của root.

Một bản thiết kế nên ghi rõ: **camera nào**, **layer nào**, **pipeline/render target nào**, **phạm vi sống của camera**, **chi phí dự kiến**. Sau khi hợp nhất scene, mở Frame Debugger trên render thật và Profiler trên thiết bị đích; không đánh giá hiệu năng chỉ bằng Scene view trong Editor.

## 13. Ghi nhớ và nguồn chính thức

Trong Unity, thiết lập hiển thị có **ba quyết định độc lập**:

1. **Camera được phép xét đối tượng nào?** → **GameObject Layer + Camera Culling Mask**, cùng frustum/clipping/occlusion.
2. **Những đối tượng được phép vẽ xếp lên nhau ra sao?** → **Sorting Layer, Order in Layer, Sorting Group**, depth, material và render queue tùy trường hợp.
3. **Kết quả từ nhiều camera/UI được ghép ra sao?** → workflow **Built-in, URP Base/Overlay Camera Stack, HDRP**, Canvas Render Mode và render target phù hợp.

Đừng sửa một lỗi Camera Culling Mask bằng cách thay Sorting Layer hoặc ngược lại. Đừng dùng URP Overlay Camera khi project thực tế chạy **2D Renderer**. Bắt đầu từ một camera đúng, chỉ thêm camera phụ khi có nhu cầu riêng về FOV, depth hoặc render pass, và đo chi phí trên thiết bị đích.

### Tài liệu Unity chính thức

- [Unity 6 — Camera Inspector reference for URP](https://docs.unity.cn/6000.5/Documentation/Manual/urp/camera-component-reference.html)
- [Unity 6 — Introduction to camera render types in URP](https://docs.unity.com/en-us/engine/6000.3/manual/cameras/urp/camera-types-and-render-type/introduction)
- [Unity 6 — Set up a camera stack in URP](https://docs.unity.com/en-us/engine/6000.0/manual/cameras/urp/multiple/camera-stacking)
- [Unity 6 — Camera render order in URP](https://docs.unity.com/en-us/engine/6000.3/manual/cameras/urp/advanced)
- [Unity 6 — Render Objects Renderer Feature reference](https://docs.unity.com/en-us/engine/6000.5/manual/render-pipelines/universal-render-pipeline/customizing-urp/urp-renderer-feature/renderer-feature-render-objects)
- [Unity 6 — Prevent 2D GameObjects mixing in sorting layers](https://docs.unity.com/en-us/engine/6000.3/manual/unity2d/sprite/sort-sprites/use-sorting-groups)
- [Unity 6 — Canvas RenderMode scripting API](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/rendermode)
- [Unity Scripting API — Camera.cullingMask](https://docs.unity3d.com/ScriptReference/Camera-cullingMask.html)
- [Unity 6 — Render pipeline feature comparison](https://docs.unity.com/en-us/engine/6000.3/manual/render-pipelines/choose-a-render-pipeline/feature-comparison)
